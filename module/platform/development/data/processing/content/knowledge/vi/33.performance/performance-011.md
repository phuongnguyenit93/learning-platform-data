# Kiểm tra độ trễ đuôi và tài nguyên dự phòng khi tải tăng

## 1. Vì sao độ trễ đuôi quyết định chất lượng pipeline?

Trong module **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc engine xử lý batch, streaming và phân tán. Cùng một pipeline có thể xử lý hầu hết bản ghi trong vài mili-giây nhưng một tỷ lệ nhỏ phải chờ hàng đợi, khóa, truy vấn dữ liệu hoặc checkpoint lâu hơn nhiều. Đó là **độ trễ đuôi** (*tail latency*).

Nếu chỉ đo thời gian trung bình hoặc throughput, các bản ghi chậm có thể bị che khuất. Ví dụ, một dịch vụ tính báo cáo tồn kho xử lý 99% yêu cầu trong 100 ms nhưng 1% phải chờ 4 giây. Người dùng hoặc hệ thống downstream nhận những kết quả muộn vẫn gặp sự cố dù “trung bình nhanh”.

Khi lưu lượng tăng, nhu cầu tài nguyên có thể tiến gần giới hạn: thread pool đầy, queue dài, bộ nhớ tăng, GC kéo dài, database hết connection hoặc broker có partition nóng. Vì vậy cần kiểm tra đồng thời:

- **Độ trễ đuôi:** p95, p99 và p99.9 của khoảng thời gian từ sự kiện hoặc yêu cầu đầu vào đến khi kết quả sẵn dùng.
- **Tài nguyên dự phòng (*headroom*):** mức năng lực còn có thể phục vụ khi lưu lượng tăng, tài nguyên suy giảm hoặc một node mất kết nối.
- **Độ đúng và khả năng phục hồi:** không mất/trùng bản ghi ngoài hợp đồng, không sai tổng hợp, không bỏ qua late event, không vượt giới hạn retry hay checkpoint.
- **Điểm gãy:** mức tải và điều kiện mà hệ thống bắt đầu không đáp ứng SLO, backlog không phục hồi hoặc lỗi tăng nhanh.

Mục tiêu bài học là thiết kế phép thử có thể lặp lại, tìm được nút thắt thực sự và đưa ra quyết định triển khai có bằng chứng.

## 2. Định nghĩa độ trễ trước khi đặt ngưỡng

Một pipeline có nhiều đồng hồ và nhiều thời điểm kết thúc. Hãy xác định rõ ranh giới đo:

```mermaid
flowchart LR
    A["Producer phát sự kiện"] --> B["Input queue"]
    B --> C["Đọc / Normalize / Filter"]
    C --> D["Transform / Join"]
    D --> E["Group / Aggregate"]
    E --> F["Output queue / Sink"]
    F --> G["Commit / Kết quả khả dụng"]
```

| Chỉ số | Bắt đầu | Kết thúc | Ý nghĩa |
| --- | --- | --- | --- |
| **Source-to-visible** | Sự kiện được phát sinh ở nguồn | Kết quả đã commit và được downstream sử dụng | Độ trễ đầu cuối theo trải nghiệm nghiệp vụ; có thể bao gồm chờ nguồn và broker. |
| **Ingest-to-commit** | Pipeline nhận một bản ghi | Sink xác nhận commit theo hợp đồng | Độ trễ vận hành của pipeline; vẫn gồm queue và retry bên trong. |
| **Queue wait** | Bản ghi được enqueue | Worker lấy bản ghi để xử lý | Phản ánh backlog/điều tiết tải. |
| **Stage service time** | Worker bắt đầu một công đoạn | Công đoạn hoàn thành | Chi phí tính toán, I/O và chờ nội bộ của công đoạn đó. |
| **Batch job duration** | Job thực sự bắt đầu | Toàn bộ kết quả đã hoàn thành/commit | Phù hợp với batch; không phản ánh thời gian chờ lịch chạy nếu không đo riêng. |
| **Window finalization latency** | Mốc dữ liệu theo quy định của cửa sổ | Kết quả cuối đã chốt và khả dụng | Quan trọng với streaming event-time và watermark. |

Ví dụ: một sự kiện có 20 ms thực thi Java nhưng phải chờ 500 ms trong queue, đợi 200 ms khi ghi sink. Nếu ranh giới từ enqueue đến sink commit thì độ trễ khoảng 720 ms, chưa tính phần overhead khác. Việc giảm công đoạn Java từ 20 ms xuống 10 ms không thể tự giải quyết chờ 700 ms.

Các phép đo **trong cùng JVM** nên dùng hiệu của `System.nanoTime()`. Khi tính source-to-visible trên nhiều process hoặc host, dùng timestamp thời gian thực đã xác định nguồn và đánh giá clock skew; không lấy hiệu hai giá trị `System.nanoTime()` từ các máy khác nhau. `eventTime` của bản ghi backfill có thể rất cũ và không đồng nghĩa với thời gian chương trình thực thi.

Với bản ghi bị lọc hợp lệ, không có output để commit; cần định nghĩa một outcome “đã xử lý và bị loại theo quy tắc”, với mốc kết thúc thích hợp. Với bản ghi lỗi, timeout hoặc bị từ chối vì quá tải, phải ghi nhận số lượng và kết quả riêng. Không được chỉ tính latency của những trường hợp thành công rồi bỏ qua bản ghi chậm đã thất bại.

## 3. Hiểu p50, p95, p99, p99.9 và histogram

Percentile biểu diễn vị trí trong **phân bố các quan sát**, không phải đặc điểm của một bản ghi tiêu biểu. Theo cách tính *nearest-rank*, sau khi sắp xếp `n` mẫu từ thấp đến cao, p99 lấy phần tử ở vị trí `ceil(0,99 × n)` (đếm từ 1).

| Thống kê | Đọc kết quả | Điều dễ hiểu sai |
| --- | --- | --- |
| **Trung bình** | Tổng thời gian / số mẫu | Có thể che khuất đuôi dài hoặc bị chi phối bởi một ít giá trị cực lớn. |
| **p50** | 50% mẫu không vượt ngưỡng đó | Không thể đại diện cho bản ghi chịu queue lâu. |
| **p95** | 95% mẫu không vượt ngưỡng đó | Có thể bỏ sót nhóm 5% chậm nhất. |
| **p99** | 99% mẫu không vượt ngưỡng đó | Cần đủ mẫu; 1% còn lại vẫn có thể cực chậm. |
| **p99.9** | 99,9% mẫu không vượt ngưỡng đó | Cần nhiều mẫu hơn, dễ bị nhiễu nếu cửa sổ ngắn. |
| **Max** | Quan sát lớn nhất | Hữu ích điều tra outlier, nhưng một lần lỗi đơn lẻ có thể làm biến động mạnh. |

Nếu có 10.000 kết quả, khoảng 100 quan sát nằm ở phần đuôi phía trên p99 theo cách diễn giải đơn giản. Không có nghĩa tất cả 100 quan sát ấy đều đúng bằng p99, cũng không có nghĩa mỗi khoảng 100 request đều có đúng một request chậm.

Giả sử 9.900 bản ghi mất 20 ms và 100 bản ghi mất 2.000 ms. Với nearest-rank, p99 là 20 ms nhưng p99.9 là 2.000 ms. Khi chỉ đọc p99, nhóm 1% chậm có thể vẫn không được nhìn thấy. Hãy dùng histogram để thấy phần đuôi và luôn báo số lượng mẫu, khoảng thời gian lấy mẫu, outcome, đơn vị đo cùng cách tính quantile.

**Không cộng p99 của các stage** rồi coi là p99 toàn luồng. Các stage có thể chậm trên những bản ghi khác nhau, chạy song song hoặc chờ lẫn nhau. Cần ghi nhận E2E ở đúng ranh giới và tính percentile trực tiếp từ tập mẫu E2E.

Không tính p99 chung bằng trung bình các p99 theo node/partition. Nếu một worker nhận 100.000 record và worker khác nhận 10 record, trung bình hai p99 làm sai trọng số. Muốn tổng hợp, dùng histogram tương thích được gộp đúng cách hoặc tính từ những quan sát có ranh giới và đơn vị giống nhau.

## 4. Độ trễ đuôi tăng khi hệ thống gần bão hòa

Trong tải thấp, worker nhận việc gần như ngay lập tức. Khi tốc độ đến tiến sát tốc độ xử lý, những đợt dồn tải nhỏ có thể gây queue dài; queue lại làm tăng thời gian đáp ứng ngay cả khi thời gian xử lý từng record gần như không đổi.

Mô hình hàng đợi M/M/1 đơn giản, với tốc độ xử lý trung bình `μ` và tốc độ đến `λ < μ`, có **thời gian trung bình trong hệ thống** là:

```text
W = 1 / (μ - λ)
```

Ví dụ giả định một server có `μ = 1.000 yêu cầu/giây`:

| Tốc độ đến | Mức sử dụng trung bình | W trung bình theo mô hình M/M/1 |
| --- | ---: | ---: |
| 600/s | 60% | 2,5 ms |
| 900/s | 90% | 10 ms |
| 950/s | 95% | 20 ms |
| 990/s | 99% | 100 ms |

Bảng minh họa **sự tăng phi tuyến của độ trễ trung bình**, không đưa ra công thức chính xác cho p99 của pipeline thực. M/M/1 giả định arrivals Poisson, thời gian phục vụ phân bố mũ, một server và điều kiện ổn định. Batch, streaming, thread pool, nhiều partition, dữ liệu lệch khóa, autoscaling và retry có đặc điểm khác. Dùng mô hình để hiểu tại sao cần headroom, rồi đo thực tế trên workload phù hợp.

Tác động tới đuôi còn mạnh hơn khi có:

- GC pause và cấp phát bộ nhớ bất thường do `groupingBy` tạo map lớn hoặc join sinh nhiều đối tượng.
- Partition/skew: một khóa quá nóng khiến một worker bị nghẽn dù CPU trung bình toàn cụm thấp.
- Truy vấn database có p99 cao khi pool connection đầy, mất cache hoặc chờ lock.
- Checkpoint/state backend chậm; spill, shuffle hoặc network nhiều biến động.
- Retry đồng thời sau lỗi downstream làm tăng tải thứ cấp (*retry storm*).
- Fan-out: một request phải đợi nhiều nhánh, nên chỉ cần một nhánh chậm cũng kéo dài E2E.

Ví dụ, nếu một kết quả phải đợi **10 RPC độc lập** và mỗi RPC có xác suất 99% hoàn thành trước ngưỡng riêng của nó, xác suất cả 10 RPC cùng hoàn thành trước ngưỡng ấy là `0,99^10 ≈ 90,4%`. Trong tình huống giả định này khoảng 9,6% yêu cầu có ít nhất một nhánh vượt ngưỡng, cho thấy rủi ro của fan-out. Thực tế các RPC không luôn độc lập, nên cần đo critical path bằng distributed tracing.

## 5. Tài nguyên dự phòng là gì và tính thế nào?

**Capacity** cần được đo theo tốc độ xử lý **bền vững khi còn đáp ứng điều kiện đúng dữ liệu và SLO**, không chỉ lấy số record/s tối đa đo được trước khi crash.

Với cùng một đơn vị tải:

```text
C = thông lượng hệ thống có thể duy trì ở mức chất lượng yêu cầu
λ = tốc độ đến dự kiến trong giai đoạn cần bảo vệ

Utilization ρ = λ / C
Headroom theo phần công suất = (C - λ) / C = 1 - ρ
Tỷ lệ tăng tải có thể chịu so với tải hiện tại = (C - λ) / λ
```

Hai tỷ lệ cuối có mẫu số khác nhau. Ví dụ, pipeline được kiểm chứng bền vững ở 30.000 record/s và dự báo đỉnh 18.000 record/s:

- Sử dụng công suất: 18.000 / 30.000 = **60%**.
- Headroom theo công suất: 12.000 / 30.000 = **40%**.
- Dư địa tăng so với tải đỉnh hiện tại: 12.000 / 18.000 ≈ **66,7%**.

Các con số giả định chỉ đúng nếu profile bản ghi, tỷ lệ join, partitioning, phiên bản runtime và giới hạn downstream tương đương phép thử. Không thể tuyên bố headroom toàn hệ thống là 40% khi database, broker hoặc mạng đã bão hòa trước.

### Dùng mục tiêu utilization để lập kế hoạch

Nếu dự báo tải đỉnh `λ_peak = 18.000 record/s` và muốn vận hành tối đa 70% công suất đã kiểm chứng:

```text
C_required = λ_peak / 0,70
           ≈ 25.715 record/s
```

Đó là **ước lượng sơ bộ** để chọn cấu hình thử tải; không phải chứng minh đủ capacity. Còn phải thử burst, skew, thời gian scale, mất node, retry và hiệu quả thực tế của hệ thống phụ thuộc.

Một quy tắc thực hành: tính headroom dựa trên **nút thắt hữu hiệu**, không dựa riêng tổng CPU. Nếu throughput tối đa của CPU là 40.000 record/s nhưng sink database chỉ commit bền vững được 22.000 record/s, capacity E2E chịu tác động của sink, trừ khi pipeline có một kiến trúc đệm hoặc phương án ghi khác được kiểm chứng.

## 6. Headroom cần được kiểm tra ở từng loại tài nguyên

| Tài nguyên | Metric và giới hạn cần thu thập | Khi đuôi latency xấu |
| --- | --- | --- |
| **CPU** | Sử dụng theo node/worker, throttling, runnable queue, CPU quota | Worker thiếu thời gian CPU, JIT/serialization/aggregation chậm; quota container gây throttling. |
| **Heap và GC** | Used heap, allocation rate, GC pause, live set, old gen | Stop-the-world, cấp phát map/list lớn, tần suất GC tăng. |
| **Off-heap/native** | Direct buffer, native memory, RSS, mmap, giới hạn pod | OOMKilled dù heap còn chỗ; tăng spill hoặc I/O. |
| **Thread/executor** | Active threads, queue length, rejection, task waiting | Queue đầy, starvation, blocking I/O chiếm worker. |
| **Connection pool** | Active/idle/pending, acquire latency, timeout | Join/JDBC chờ connection, p99 DB tăng. |
| **Broker/partition** | Consumer lag theo partition, throughput, rebalance, throttling | Một số partition lùi xa, toàn hệ thống mất cân bằng. |
| **State/checkpoint** | State size, checkpoint duration/failure, restore time | Chậm khi snapshot state, không bắt kịp sau restart. |
| **Disk/shuffle/network** | IOPS, bytes/s, p99 I/O, packet loss, spill, bandwidth | Join/sort/shuffle hoặc sink trở thành đường găng. |
| **Dịch vụ downstream** | Số request đồng thời, 429/5xx, p99, quota | Retry làm hệ thống tắc nghẽn lan truyền. |

Tài nguyên dự phòng thực tế là một **vector các giới hạn**, không phải một số phần trăm duy nhất. Ví dụ CPU còn 50% nhưng connection pool đã dùng 98%, thì tăng thread có thể làm latency xấu hơn. Ngược lại, CPU trung bình 45% không bảo đảm mỗi partition đều có headroom, vì một partition nóng có thể đã chạy gần 100% công suất worker tương ứng.

Đặt giới hạn heap phải tính cả native memory và headroom của JVM/container. Tăng heap có thể giảm một dạng GC nhưng cũng có thể tăng độ dài pause trong cấu hình khác; cần đo và đánh giá bằng dữ liệu thực, không chỉ tăng kích thước bộ nhớ theo cảm tính.

## 7. Dự phòng khi mất node: nguyên tắc N-1

Tài nguyên dự phòng phải đủ để chịu tình huống suy giảm mà sản phẩm yêu cầu, chẳng hạn **mất một worker**, node restart hoặc một availability zone bị lỗi.

Giả sử có ba node cùng năng lực, tải được phân bổ đều và mỗi node đang chạy ở mức 60% công suất. Nếu một node mất và cùng tổng tải phải chia cho hai node còn lại:

```text
Utilization còn lại = (3 × 60%) / 2 = 90%
```

Nếu hệ thống muốn giữ dưới 75% khi mất một node, mỗi node ban đầu chỉ nên ở mức tối đa:

```text
3 × u / 2 ≤ 75%
u ≤ 50%
```

Đây là phép tính **giả định chia tải tuyến tính và cân bằng hoàn hảo**. Thực tế phải test partition remapping, state restore, consumer rebalance, warm-up, giới hạn sink và mất capacity trong lúc phục hồi. Một cụm có CPU đủ vẫn có thể thiếu throughput vì key nóng không thể phân chia hoặc nguồn/sink giới hạn kết nối.

Cần ghi rõ chính sách dự phòng muốn chống được sự cố nào: mất một pod, một máy, một vùng mạng, hay tải tăng 2 lần trong 30 giây. Mục tiêu khác nhau đòi hỏi mức headroom và chiến lược autoscaling khác nhau.

## 8. Tạo workload đại diện cho dữ liệu thực

Benchmark “1 triệu record có cấu trúc giống nhau” thường không phản ánh pipeline thực. Khi dùng Java Collections/Stream API, hiệu năng `filter`, `groupingBy` hoặc `Collectors.toMap` phụ thuộc dữ liệu: số lượng khóa, tỷ lệ null, skew, kích thước object và cardinality join.

| Thuộc tính workload | Câu hỏi trước khi chạy |
| --- | --- |
| Kích thước payload | Trung bình và p99 bytes/record là bao nhiêu? Có payload rất lớn không? |
| Tỷ lệ qua filter | Bao nhiêu bản ghi được giữ hoặc bị loại? |
| Phân bố khóa | Đều hay có hot keys? Có một khách hàng tạo phần lớn sự kiện không? |
| Join | 1:1, 1:N hay N:M? Bao nhiêu lookup cần I/O? Tỷ lệ cache miss? |
| Aggregate/state | Số nhóm, cửa sổ thời gian, TTL, độ lớn state, lượng late event? |
| Input | Batch, streaming, replay, backfill, burst, retry; có partition skew? |
| Output | Sink commit, transaction, index, retry, batch size, quota? |
| Môi trường | JDK, CPU quota, RAM, GC, container, broker, DB, network và topology? |

Cần chuẩn bị **golden dataset** có kết quả chuẩn: count, total, key set, join cardinality, giá trị tổng hợp và số record lỗi/rejected. Nếu tối ưu cho throughput bằng cách bỏ dữ liệu hoặc trả kết quả trước khi sink commit, kết quả latency sẽ không còn hợp lệ.

Giữ cùng commit, phiên bản JDK/framework/connector, config, dataset và quy ước clock giữa các lần so sánh. Ghi lại cache warm/cold, JIT warm-up, số partition, giới hạn memory, cấu hình GC, kích thước queue và giới hạn connection pool. Đặc biệt tránh so cluster nhỏ ở 100% CPU với cluster lớn ở 20% CPU rồi suy ra nguyên nhân chỉ từ số worker.

## 9. Phát tải mở và tránh sai lệch phép đo

Có hai kiểu phát tải thường gặp:

- **Closed-loop:** một client gửi yêu cầu mới sau khi yêu cầu trước hoàn thành. Khi server chậm, chính client tự giảm tốc độ phát, làm giảm áp lực lên hệ thống. Phù hợp mô phỏng một số mô hình người dùng giới hạn số request đang thực thi, nhưng dễ che giấu quá tải.
- **Open-loop / arrival-rate:** yêu cầu được lên lịch theo tốc độ đến độc lập với thời gian phản hồi của request trước. Phù hợp kiểm thử `λ` mục tiêu, burst, backlog và khả năng vượt công suất, nếu bộ phát tải đủ khả năng giữ lịch.

Nếu bộ phát tải chỉ đo những request thực sự được gửi khi server đã sẵn sàng, nó có thể bỏ sót quãng thời gian mọi request bị trì hoãn. Hiện tượng **coordinated omission** khiến p99 thấp giả tạo. Với arrival-rate test, lưu mốc **đáng lẽ yêu cầu phải đến** và đo thời gian tới completion hoặc mô hình tương đương được công cụ kiểm thử hỗ trợ. Đồng thời đo khả năng chính bộ phát tải trễ lịch, bị CPU throttling hoặc mất request.

Báo cáo phải tách ít nhất: `offered_rate` (dự kiến), `actual_sent_rate`, `accepted_rate`, `completed_rate`, `error/rejection/timeout_rate` và backlog. Nếu 20% request bị từ chối, p99 của 80% request được nhận không đủ để kết luận SLO đạt.

Không mặc định số lượng mẫu ít đã đủ ước lượng p99.9. Với 1.000 mẫu, 0,1% tương ứng khoảng một mẫu ở đuôi; để so p99.9 đáng tin cần nhiều mẫu, thời gian thử dài hơn và quan sát độ biến thiên giữa các lần chạy. Hãy công bố cả count, phương pháp lấy mẫu và cửa sổ đo.

## 10. Ma trận thử tải tăng và phục hồi

| Phép thử | Cách thực hiện | Phải quan sát |
| --- | --- | --- |
| **Baseline/warm-up** | Chạy tải thấp ổn định, làm nóng JVM/cache; sau đó bắt đầu cửa sổ đo | p50/p95/p99, throughput, CPU/GC, correctness. |
| **Ramp** | Tăng tải từng bậc, giữ đủ lâu để hệ thống ổn định ở từng bậc | Ngưỡng p99 tăng, queue bắt đầu tích lũy, điểm bão hòa. |
| **Step/spike** | Từ mức bình thường nhảy lên tải cao trong thời gian ngắn | p99 trong burst, rejection, backlog peak, khả năng hấp thụ burst. |
| **Sustained peak** | Giữ tải dự báo đỉnh trong khoảng đủ dài | Throughput bền vững, memory/GC, sink, checkpoint, p99 theo thời gian. |
| **Soak** | Giữ tải trung bình/cao trong thời gian dài | Rò bộ nhớ, state growth, disk fill, connection leak, drift latency. |
| **Stress/breakpoint** | Tăng quá đỉnh dự báo tới khi vi phạm ngưỡng | Điểm gãy, chính sách backpressure/rejection, khả năng quay về bình thường. |
| **Recovery** | Giảm input rate sau đợt quá tải | Thời gian xóa backlog, hồi phục p99 và data freshness. |
| **Degraded/N-1** | Kill/restart một worker/node hoặc tạm ngừng sink có kiểm soát | Failover, rebalance, state restore, độ trễ đuôi và dữ liệu sau replay. |
| **Autoscaling** | Thử burst vượt ngưỡng scale rồi giảm tải | Thời gian quyết định scale, thời gian khởi động, hiệu quả thực của node mới. |

Mỗi phép thử cần giới hạn thời gian, mức tải và điều kiện kết thúc/rollback rõ ràng để tránh ảnh hưởng ngoài môi trường thử nghiệm. Với stress test, việc hệ thống **từ chối có kiểm soát** có thể tốt hơn việc nhận mọi bản ghi rồi sụp đổ, nhưng vẫn phải đếm đủ lỗi và xác định bảo đảm giao hàng.

Thiết kế đủ thời gian để backlog và checkpoint thể hiện xu hướng: 30 giây test có thể không phát hiện bộ nhớ tăng đều trong vài giờ. Tách pha warm-up và đo để so sánh; đồng thời lưu trace/metric đúng thời điểm burst.

## 11. Ví dụ Java 17: mô phỏng tải mở và quan sát p99

Đoạn Java độc lập dưới đây dùng `ThreadPoolExecutor` cố định 4 worker và queue có giới hạn 128 việc. Mỗi nhiệm vụ mô phỏng xử lý 4 ms, cứ 100 nhiệm vụ có một lần 25 ms. Bộ phát đặt lịch theo tốc độ đến cho trước, không đợi một nhiệm vụ hoàn thành mới gửi nhiệm vụ tiếp theo. Nó ghi:

- `plannedAt → finishedAt`: độ trễ theo lịch phát để nhìn thấy cả chờ và việc generator trễ lịch.
- `queuedAt → workerStart`: thời gian chờ executor queue trong cùng JVM.
- `workerStart → finishedAt`: service time.
- Số request bị từ chối vì queue/worker bão hòa.

Tạo file Java riêng trong bài thực hành để chạy thử (đây là **mã minh họa**, bài STEP 4 chỉ ghi nội dung Markdown):

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;
import java.util.stream.IntStream;

public class TailLatencyCapacityDemo {
    private static final int REQUESTS = 2_000;
    private static final long NANOS_PER_SECOND = 1_000_000_000L;

    // Nearest-rank; input đã được sắp tăng.
    private static double percentileMs(long[] sorted, double percentile) {
        if (sorted.length == 0) {
            return Double.NaN;
        }
        int index = (int) Math.ceil(percentile * sorted.length) - 1;
        return sorted[Math.max(0, index)] / 1_000_000.0;
    }

    private static void runTrial(int ratePerSecond) throws InterruptedException {
        long[] endToEnd = new long[REQUESTS];
        long[] queueWait = new long[REQUESTS];
        long[] service = new long[REQUESTS];
        Arrays.fill(endToEnd, -1L); // -1 nghĩa là chưa hoàn thành.

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                4, 4,
                0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.AbortPolicy());

        int rejected = 0;
        long trialStart = System.nanoTime();

        for (int i = 0; i < REQUESTS; i++) {
            long plannedAt = trialStart
                    + ((long) i * NANOS_PER_SECOND) / ratePerSecond;

            long remaining;
            while ((remaining = plannedAt - System.nanoTime()) > 0) {
                LockSupport.parkNanos(Math.min(remaining, 1_000_000L));
            }

            final int index = i;
            final long scheduled = plannedAt;
            final long queued = System.nanoTime();

            try {
                executor.execute(() -> {
                    long started = System.nanoTime();
                    queueWait[index] = started - queued;

                    // Giả lập một công đoạn I/O chậm theo chu kỳ.
                    long workMs = (index % 100 == 0) ? 25 : 4;
                    LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(workMs));

                    long finished = System.nanoTime();
                    service[index] = finished - started;
                    endToEnd[index] = finished - scheduled;
                });
            } catch (RejectedExecutionException ex) {
                rejected++;
            }
        }

        executor.shutdown();
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            throw new IllegalStateException("Trial chưa hoàn thành");
        }

        long[] completed = Arrays.stream(endToEnd)
                .filter(v -> v >= 0L).sorted().toArray();
        long[] waits = IntStream.range(0, REQUESTS)
                .filter(i -> endToEnd[i] >= 0L)
                .mapToLong(i -> queueWait[i]).sorted().toArray();
        long[] serviceTimes = IntStream.range(0, REQUESTS)
                .filter(i -> endToEnd[i] >= 0L)
                .mapToLong(i -> service[i]).sorted().toArray();

        System.out.printf(Locale.ROOT,
                "rate=%d/s completed=%d rejected=%d "
                + "e2e p50=%.2f ms p95=%.2f ms p99=%.2f ms "
                + "queue p99=%.2f ms service p99=%.2f ms%n",
                ratePerSecond, completed.length, rejected,
                percentileMs(completed, 0.50),
                percentileMs(completed, 0.95),
                percentileMs(completed, 0.99),
                percentileMs(waits, 0.99),
                percentileMs(serviceTimes, 0.99));
    }

    public static void main(String[] args) throws InterruptedException {
        runTrial(300);
        runTrial(1_200);
    }
}
```

Chạy bằng JDK 17+ nếu đã lưu thành `TailLatencyCapacityDemo.java`:

```bash
javac TailLatencyCapacityDemo.java
java TailLatencyCapacityDemo
```

Không có kết quả thời gian cố định. `LockSupport.parkNanos` chỉ mô phỏng thời gian chờ và có thể bị đánh thức sớm hoặc trễ; OS scheduling, JIT và CPU sẽ làm số đo thay đổi. Chương trình là ví dụ cơ chế quan sát queue và rejection, **không phải công cụ benchmark production**. Nó chưa đo CPU utilization, GC, downstream, durability, checkpoint hoặc data correctness.

Lưu ý hai điều quan trọng:

1. Percentile chỉ tính trên **request hoàn thành**; số `rejected` luôn được báo riêng. Nếu tỷ lệ reject cao, không được công bố “p99 tốt” mà bỏ kết quả lỗi. Với một SLO request end-to-end, cần tính cả thời gian của timeout và tỷ lệ request không hoàn thành theo quy ước đã chọn.
2. Mốc `plannedAt` giúp quan sát trễ lịch của generator; thời gian `queued` phản ánh lúc gửi thật vào executor. Generator không nên trở thành bottleneck khi benchmark thật. Cần chạy load generator đủ mạnh, bên ngoài service và kiểm tra `actual_sent_rate` so với `planned_rate`.

Nếu muốn đo thực tế pipeline normalize/filter/join/aggregate, thay công việc mô phỏng bằng logic dữ liệu thực, ghi metric cho từng công đoạn và thêm đối soát output. Với Stream API lazy, phải đo quanh terminal operation (`collect`, `toList`, `reduce`...), không chỉ đo lúc xây dựng stream.

## 12. Đọc biểu đồ theo thời gian, tránh bị trung bình hóa

Dữ liệu nên được chia theo cửa sổ thời gian (ví dụ từng 1 phút, hoặc ngắn hơn trong burst) và lưu cả **count**. Các biểu đồ cần đặt cạnh nhau:

```mermaid
flowchart TB
    L["Offered load / input rate"] --> Q["Queue depth và wait time"]
    Q --> P["p95 / p99 E2E"]
    L --> R["CPU, GC, DB pool, partition lag"]
    R --> P
    P --> E["SLO violation, error, timeout"]
    R --> D["Sink commit / data freshness"]
```

Ví dụ khảo sát:

| Khoảng tải | Offered rate | p99 E2E | Queue depth cuối khoảng | CPU | Lỗi |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0–5 phút (baseline) | 8.000/s | 180 ms | 0 | 45% | 0% |
| 5–10 phút (ramp) | 12.000/s | 330 ms | 300 | 67% | 0% |
| 10–15 phút (peak) | 16.000/s | 950 ms | 40.000 | 82% | 0,3% |
| 15–20 phút (recovery) | 8.000/s | 610 ms | 9.000 | 55% | 0% |
| 20–25 phút (hồi phục) | 8.000/s | 190 ms | 0 | 45% | 0% |

Đây là **số liệu giả định**. Nó minh họa việc p99 ở pha phục hồi vẫn cao dù input rate đã giảm: backlog cũ chưa được xử lý hết. Không thể đánh giá hệ thống đã hồi phục chỉ từ CPU hoặc tốc độ input.

Một biểu đồ trung bình toàn bộ 25 phút sẽ che mất việc hệ thống vi phạm trong cửa sổ peak và phục hồi. Cần đối chiếu SLO ở cửa sổ phù hợp, đếm lỗi, đo backlog peak và thời gian drain. Đặc biệt với streaming, khi dữ liệu tồn đọng rồi đến muộn, cần xem watermark và độ mới của output.

## 13. Đo headroom khi autoscaling và retry xuất hiện

Autoscaling giúp thêm worker, nhưng cần thời gian phát hiện tải, cấp phát pod/node, khởi động JVM, warm-up cache, phân lại partition và restore state. Nếu burst kéo dài 30 giây mà scale hoàn tất sau 2 phút, chỉ dựa vào autoscaling không thể bảo vệ p99 của đợt burst đó.

Khi thử tải hãy ghi:

- Thời điểm input tăng, metric scale vượt ngưỡng, quyết định scale và worker mới thật sự xử lý được bản ghi.
- Tốc độ drain backlog sau scale và thời gian phục hồi p99.
- Hiệu quả trên một worker mới khi có giới hạn số partition hoặc hot key.
- Có phát sinh thêm connection, network và tải lên database/sink khiến nút thắt chuyển sang hệ khác không.
- Tải giảm: scale-in có gây rebalance, checkpoint hoặc đuôi latency bất thường không.

Retry cũng tiêu tốn headroom. Ví dụ 10.000 request/s đi vào một downstream, 20% lần đầu bị lỗi và retry một lần thì số attempt có thể tăng gần 12.000/s, chưa kể retry tiếp hoặc timeout chồng lấp. Đây là ước lượng đơn giản cho một lần retry và không áp cho mọi policy. Với retry nhiều lần, hãy đặt giới hạn attempts, exponential backoff có jitter, timeout budget và circuit breaker/bulkhead phù hợp; test tình huống downstream chậm để tránh retry storm.

Backpressure hợp lý làm giảm tốc độ nhận hoặc trả về tín hiệu quá tải thay vì tích lũy queue vô hạn. Tuy nhiên giảm tốc độ ingress có thể làm source-to-visible latency hoặc consumer lag tăng; SLO phải tính đúng phần hệ thống mà người dùng quan tâm.

## 14. Độ đúng dữ liệu luôn đi kèm phép thử hiệu năng

Trong module DATA_PROCESSING, tối ưu không hợp lệ nếu làm sai chuẩn hóa, lọc, join, window hoặc tổng hợp. Ví dụ tăng concurrency cho bước `groupingBy` nhưng dùng một `HashMap` chia sẻ không đồng bộ có thể giảm thời gian ở một run và làm mất cập nhật ở run khác. Hãy đo đồng thời **latency và correctness**:

| Trường hợp | Kiểm tra kết quả dữ liệu |
| --- | --- |
| Burst tạo duplicate/retry | Dedup đúng theo `eventId` và hợp đồng idempotency; không cộng tiền/số lượng hai lần. |
| Event sai thứ tự | Snapshot không bị ghi đè bởi version cũ; event-time window xử lý late data theo quy tắc. |
| Join khi tải tăng | Cardinality, số hàng bị nhân, count và tổng sau join đúng hợp đồng. |
| Checkpoint/restart | Sau restore và replay không mất dữ liệu hoặc ghi lặp ngoài bảo đảm đã công bố. |
| Timeout hoặc rejection | Mỗi input có outcome và lý do; không âm thầm bỏ record khỏi phép đối soát. |
| Thay batch size/partition | Kết quả nghiệp vụ tương đương trong phạm vi tính giao hoán/xác định được bảo đảm. |

Golden dataset cần có input, expected output và invariant như tổng tiền, tập khóa, số bản ghi accepted/rejected, checkpoint offset và version state. Đừng dùng mỗi `output_count == input_count` vì filter và aggregation hợp lệ có thể thay đổi số lượng. Chọn invariant phù hợp từng phép biến đổi.

Đối với windowing streaming, dữ liệu đến muộn có thể tạo cập nhật thêm sau khi kết quả tạm thời đã phát; phân biệt độ trễ của kết quả **đầu tiên** và kết quả **cuối cùng** được chốt khi watermark cho phép.

## 15. Tiêu chí PASS/FAIL trước khi triển khai

Một hợp đồng phát hành ví dụ cho streaming (các ngưỡng dưới đây là **giả định** để minh họa, không phải chuẩn chung):

- Tải đỉnh thiết kế: 18.000 record/s với profile payload và skew đã định nghĩa.
- Trong phép thử đỉnh bền vững 30 phút: `p99 ingest-to-commit ≤ 800 ms`; timeout + rejection ≤ 0,1% tổng đầu vào theo cách đếm đã công bố.
- Trong spike 1,5 lần tải đỉnh trong 60 giây: hệ thống có thể backpressure/reject theo chính sách, không crash; backlog phục hồi về ngưỡng bình thường trong 3 phút sau spike và dữ liệu phải đối soát được.
- Khi mất một worker: p99 và lỗi được theo dõi ở pha failover, khôi phục về mục tiêu sau khoảng phục hồi cho phép; checkpoint và state không bị mất.
- Không có sai khác ngoài hợp đồng về kết quả chuẩn hóa, join, aggregation, dedup và output commit.

| Cổng kiểm tra | Đủ bằng chứng để PASS | Lý do phải chặn |
| --- | --- | --- |
| **Ranh giới và thống kê** | E2E định nghĩa rõ; sample count, histogram, p95/p99, outcome đầy đủ | Chỉ có average hoặc đo bỏ timeout/rejection. |
| **Đỉnh bền vững** | Đạt p99, throughput và error budget suốt cửa sổ thử | Queue liên tục tăng, p99 vi phạm hoặc sink không đáp ứng. |
| **Dự phòng tài nguyên** | Mỗi bottleneck có số đo sử dụng và capacity đủ cho peak/failure scenario | DB pool, partition nóng, memory hoặc network đã bão hòa. |
| **Burst/recovery** | Đo backlog peak, p99 burst và thời gian drain thực tế | Hết burst nhưng backlog không thể hồi phục đúng yêu cầu. |
| **Suy giảm & scale** | N-1, autoscaling, restart/restore có báo cáo đo | Scale không kịp, rebalance lâu, replay làm trùng dữ liệu. |
| **Đúng dữ liệu** | Golden dataset/invariant và chất lượng data PASS | Bỏ record, sai join, sai tổng hoặc mất checkpoint. |
| **Tái lập được** | Build, dữ liệu, cấu hình, load generator, seed và thời gian được lưu | Không xác định được điều kiện sinh ra kết quả. |

Không biến một ngưỡng CPU cố định thành chân lý cho mọi workload. Một pipeline có thể đạt p99 với CPU 80% khi I/O và tail được kiểm soát, hoặc vi phạm ở CPU 35% vì queue tại downstream. SLO và thử suy giảm thực tế quyết định liệu headroom có đủ hay không.

### Mẫu biên bản đo

```text
build_id / commit:
JDK / GC / container limits:
framework / connector / broker / database versions:
dataset profile (size, skew, join cardinality, event lateness):
planned rate / actual sent / accepted / completed:
test phases + duration + warm-up:
p50 / p95 / p99 / p99.9 E2E + sample count:
stage histograms + queue wait + checkpoint:
timeout / rejection / retry / error:
CPU / heap / native / GC / pool / network / partitions:
peak backlog / recovery time / N-1:
golden output & invariants:
PASS / FAIL / chưa xác minh:
```

## 16. Bài thực hành: tính dự phòng và quyết định mở rộng

Một pipeline aggregate theo `customerId` chạy trên ba worker cùng năng lực, mỗi worker xử lý bền vững 8.000 record/s ở cấu hình đã thử; giả sử năng lực cộng gần tuyến tính và sink không giới hạn trước trong phép tính này. Tải đỉnh dự kiến là 15.000 record/s.

1. Tính capacity danh nghĩa, utilization và headroom ở đỉnh.
2. Khi mất một worker và tải giữ nguyên, utilization của hai worker còn lại là bao nhiêu? Kết luận nếu mục tiêu là không quá 75% sử dụng trong tình huống N-1.
3. Mỗi worker thêm tối đa 8.000 record/s có chắc giảm p99 không nếu 60% record mang cùng `customerId` và bị đưa vào một partition duy nhất?
4. Một phép thử cho p99 E2E = 700 ms, nhưng 2% input bị reject và không được đưa vào histogram. Có được coi là PASS với error budget 0,1% không?
5. Tại tải 15.000/s, sau burst, input giảm còn 7.000/s nhưng backlog vẫn 1 triệu record. Cần quan sát những metric nào để xác nhận thời gian phục hồi?
6. Khi tăng worker lên 4, p99 CPU stage giảm nhưng p99 database commit tăng. Nêu cách xác định nút thắt mới.

**Gợi ý kiểm tra phép tính:**

```text
C = 3 × 8.000 = 24.000 record/s
Utilization = 15.000 / 24.000 = 62,5%
Headroom theo công suất = (24.000 - 15.000) / 24.000 = 37,5%

N-1: C_remaining = 2 × 8.000 = 16.000 record/s
Utilization còn lại = 15.000 / 16.000 = 93,75%
```

Kết quả **không đạt** mục tiêu N-1 dưới 75%. Chưa tính mất capacity khi state restore hoặc rebalance. Với hot key, thêm worker có thể không giúp vì một partition trở thành bottleneck; phải đánh giá tính kết hợp/giao hoán của phép aggregation trước khi đề xuất chia khóa và gộp nhiều tầng. Ca có 2% rejection đương nhiên không đạt error budget 0,1%, dù p99 của các request thành công thấp.

Khi backlog còn 1 triệu record, cần đo completed throughput, input rate, queue depth theo thời gian, consumer lag, p99 E2E, throughput sink và thời gian drain; nếu tốc độ xử lý ròng là `completed_rate - input_rate` dương và ổn định, có thể **ước lượng** thời gian rút backlog là `backlog / tốc độ rút ròng`. Chỉ sử dụng ước lượng trong điều kiện tải, batch và bottleneck đủ ổn định; không thay cho đo trực tiếp recovery.

## 17. Checklist triển khai phép thử đáng tin

Trước khi báo cáo kết quả thử độ trễ đuôi, tự kiểm tra:

1. Đã có định nghĩa rõ `source-to-visible` hay `ingest-to-commit` và kết thúc thế nào cho filtered, failed, timed-out, retried?
2. Percentile và histogram có số lượng mẫu, đơn vị, ranh giới, cửa sổ thời gian; có phân biệt p99 với p99.9?
3. Load generator có thực sự đạt arrival-rate đã thiết kế, có nhận diện coordinated omission và theo dõi request bị reject?
4. Dataset có phản ánh payload lớn, hot key, phân bố join, trạng thái, late event và tỷ lệ retry thực tế?
5. Headroom có được kiểm tra theo cả CPU, memory, GC, thread pool, connection pool, broker partition, disk/network, sink và state?
6. Test đã gồm baseline, ramp, spike, sustained peak, soak, stress, recovery, N-1 và autoscaling phù hợp phạm vi hệ thống?
7. Có đo p99 theo thời gian tại peak và recovery, thay vì chỉ dùng trung bình tổng thời gian kiểm thử?
8. Có trace để tìm critical path và xác minh stage/queue nào kéo dài E2E?
9. Có đối soát golden output, mất/trùng record, window/checkpoint/replay và side effect từ sink?
10. Có lưu commit/build, JDK/config, seed, dữ liệu, điều kiện môi trường và kết luận PASS/FAIL rõ ràng?

## 18. Ghi nhớ

Với **DATA_PROCESSING**, độ trễ đuôi biểu diễn những trường hợp chậm mà trung bình dễ bỏ sót; tài nguyên dự phòng biểu diễn khả năng còn đáp ứng được khi tải tăng hoặc hệ thống suy giảm. Đo p95/p99/p99.9 trên **độ trễ đầu cuối** có ranh giới rõ ràng, ghi cả lỗi và request bị từ chối, thử tải theo profile dữ liệu thật và quan sát queue, GC, skew, sink, checkpoint. Chỉ kết luận pipeline đủ headroom khi đã kiểm tra nút thắt thực tế, cả pha tăng tải lẫn phục hồi và kết quả dữ liệu vẫn chính xác.
