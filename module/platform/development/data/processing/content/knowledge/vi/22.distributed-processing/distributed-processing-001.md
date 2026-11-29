# Khi nào cần vượt phạm vi một tiến trình

> **Chương:** Xử lý phân tán  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; sử dụng Java Collections và Stream API, phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **giới hạn của một tiến trình (process)**, **một JVM**, **một máy (node)** và **một cụm nhiều máy**, không nhầm đa luồng với phân tán.
2. Phân biệt yêu cầu **xử lý dữ liệu lớn hơn heap** với yêu cầu **năng lực xử lý vượt quá một máy**; biết khi nào streaming I/O, external sort hoặc nâng cấp cấu hình máy đã đủ.
3. Xây dựng **tiêu chí định lượng** để quyết định vượt phạm vi một tiến trình dựa trên throughput, thời hạn hoàn thành, state cardinality, bộ nhớ, độ trễ, khả năng phục hồi và chi phí.
4. Trình bày **partitioning, shuffle, local combine, merge, data locality, hot key và skew** trong group-by, join, sort, Top-K và tổng hợp cửa sổ.
5. Dùng **Java 17 Collections/Stream API** xây một phép tổng hợp tuần tự làm oracle và mô phỏng **partial aggregation → merge**; giải thích phần gì cần hệ thống phân tán thật.
6. Nhận diện những rủi ro về **duplicate delivery, nguồn không nhất quán, UPDATE/DELETE, checkpoint, rebalancing và sink idempotency** khi chạy qua nhiều tiến trình.
7. Thiết kế **batch/micro-batch/streaming** có state và backpressure, phân biệt đơn vị xử lý, partition và cửa sổ event time.
8. Lập kế hoạch benchmark/rollout theo từng giai đoạn và kiểm chứng **count, sum, key, version, nguồn và kết quả đầu ra** trước khi kết luận cần scale-out.

## 2. Bài toán nền: một tiến trình có thực sự không đủ?

Giả sử hệ DATA_PROCESSING xử lý một snapshot gồm các bản ghi sự kiện thanh toán. Công việc:

- Validate schema, chuẩn hóa thời gian và mã tiền tệ.
- Lọc những sự kiện `CAPTURED` hợp lệ.
- Dedup theo `eventId` hoặc business key/version đã chốt trong hợp đồng.
- Tính `count`/`sum(amountVnd)` theo tài khoản và phút xảy ra sự kiện.
- Join thông tin tham chiếu theo phiên bản xác định, ghi báo cáo có thể đối soát.
- Công bố kết quả sau khi xử lý xong hoặc cập nhật theo cửa sổ streaming.

Một ngày dữ liệu có thể lên tới **120 GiB** trong khi JVM có heap **512 MiB**. Từ hai con số này **chưa thể kết luận phải xây cụm máy**.

Nếu chỉ lọc và ghi lại từng bản ghi:

~~~text
BufferedReader -> validate -> map/filter -> BufferedWriter
~~~

ta có thể xử lý tập dữ liệu **lớn hơn heap nhiều lần** chỉ bằng một tiến trình, miễn là giới hạn độ dài record, queue, buffer và các trạng thái khác. Nếu cần tổng theo 100 khóa đã biết, map tích lũy có thể vẫn rất nhỏ. Nếu cần sort một file 120 GiB, có thể dùng **external merge sort** với chunk trên đĩa, chứ không cần nạp tất cả vào RAM.

Ngược lại, một nguồn chỉ vài GiB cũng có thể cần nhiều worker khi:

- Độ trễ yêu cầu quá thấp so với năng lực một node.
- CPU/IOPS/network của một máy không đáp ứng throughput đỉnh.
- Phải duy trì dịch vụ khi một máy mất điện hoặc cập nhật.
- Số lượng keyed state, timer và join buffers vượt khả năng một node.
- Dữ liệu đến ở nhiều vùng hoặc có yêu cầu cô lập tài nguyên/lưu trú dữ liệu.

**Câu hỏi thiết kế đúng không phải “file to hay nhỏ?”, mà là: “Năng lực và rủi ro của một tiến trình/máy có đủ cho hợp đồng và SLA tại tải thực, kể cả khi lỗi và phục hồi hay không?”**

## 3. Phân biệt một tiến trình, đa luồng, nhiều tiến trình và nhiều máy

### 3.1. Các cấp độ thực thi

| Kiểu triển khai | Bộ nhớ và trạng thái | Lợi ích | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Một JVM, một luồng** | Một heap/state trong tiến trình | Đơn giản, thứ tự rõ | Một luồng không dùng hết CPU |
| **Một JVM, nhiều luồng** | Nhiều luồng chung heap | Tận dụng nhiều core, chồng lấp I/O | Race, contention, GC, RAM máy |
| **Nhiều JVM cùng máy** | Heap riêng, giao tiếp qua IPC/file/network | Cô lập lỗi tiến trình, chia vai trò | Cùng chia CPU/RAM/disk/network máy |
| **Nhiều máy / distributed cluster** | Bộ nhớ riêng từng máy, trao đổi qua mạng | Mở rộng tổng tài nguyên và miền lỗi | Shuffle, serialization, failure, consistency |
| **Dịch vụ managed phân tán** | State/compute do nền tảng quản lý | Bớt vận hành hạ tầng | Ràng buộc engine/chi phí/SLA, không tự bảo đảm ngữ nghĩa |

**Tiến trình (process)** có không gian địa chỉ riêng. Các thread trong cùng JVM có thể thấy chung object, nên cần đồng bộ khi sửa state. Hai JVM không thể trực tiếp dùng chung một `HashMap` trong heap như hai thread; chúng cần giao thức IPC/network hoặc kho dữ liệu chung.

**Phân tán** không chỉ là `parallelStream()`. Java Stream API là API xử lý trong một JVM, dù nó có thể sử dụng ForkJoinPool trên nhiều core. Nó không tự cung cấp **source partition ownership, network shuffle, checkpoint bền vững, watermark, service discovery, rebalancing hoặc transactional sink**.

### 3.2. Ba loại ranh giới cần tách

1. **Ranh giới tính toán:** một phép transform/aggregate chạy trong một task, thread hoặc process.
2. **Ranh giới dữ liệu:** partition, shard, file chunk hoặc một tập khóa do worker sở hữu.
3. **Ranh giới commit nghiệp vụ:** snapshot/run, checkpoint/epoch hoặc transaction mà consumer được phép coi là hoàn thành.

Ba ranh giới này **không bắt buộc trùng nhau**. Một file đầu vào có thể được chia thành 100 partitions, xử lý trên 8 worker, rồi kết quả chỉ được công bố sau khi **toàn bộ 100 partitions** hoàn thành và đối soát.

### 3.3. Một node có thể vẫn đủ trong nhiều bài toán lớn

- Chỉ lọc/map/projection: đọc tuần tự và ghi tuần tự, bộ nhớ gần theo kích thước buffer/record.
- Count/sum toàn tập: accumulator `O(1)` ngoài I/O.
- Group-by có ít khóa: `Map<Key,Summary>` với bộ nhớ tăng theo số khóa `K`, không theo số dòng `N`.
- Group-by có nhiều khóa nhưng nguồn đã sort: quét nhóm và flush khi khóa đổi.
- Sort không vừa heap: **external merge sort** với spill và merge theo run.
- Distinct lớn: sort/partition theo ID hoặc dùng store trên đĩa khi cần exact result.
- Batch SLA không gấp: chấp nhận chạy lâu hơn để tránh complexity phân tán.

Một thuật toán không giữ toàn bộ input **không có nghĩa mọi loại state của nó đều nhỏ**. Exact distinct qua hàng tỷ ID, hai phía join lớn hoặc nhiều session-window chưa chốt vẫn có thể cần bộ nhớ/disk đáng kể.

## 4. Trước khi scale-out: tối ưu một tiến trình có bằng chứng

### 4.1. Đặt oracle và hợp đồng dữ liệu

Một baseline tuần tự nên xác định:

- **Grain:** một bản ghi là một sự kiện, một payment hay một revision?
- **Bộ lọc:** CAPTURED/FAILED, currency, quality policy, row errors.
- **Khóa tổng hợp:** `(tenantId, accountId, minuteStartUtc)` hay `accountId`; khóa quyết định **kết quả nghiệp vụ**, không chỉ việc chia worker.
- **Số học:** VND nguyên và `Math.addExact`; nhiều currency phải tách theo currency hoặc chuẩn hóa có rate/version.
- **Dedup:** `eventId` hoặc `paymentId+revision`, phạm vi uniqueness/horizon.
- **Thời gian:** event time/UTC, processing time, window/late policy.
- **Output:** delta, upsert total hay snapshot replacement; version/cut rõ ràng.
- **Kiểm chứng:** count/sum theo từng khóa và toàn bộ, input/output checksums khi phù hợp.

Nếu baseline còn sai, tăng worker làm lỗi khó tái hiện hơn và có thể nhân tác động sai.

### 4.2. Tìm bottleneck thực trước

| Tín hiệu | Điều cần kiểm tra trước khi scale-out |
| --- | --- |
| Heap OOM khi đọc file | Có gọi `Files.readAllLines`, `toList` hoặc `groupingBy` giữ toàn record không? |
| Heap tăng theo thời gian | Số khóa, ID dedup, session state, queue và cache có TTL/spill không? |
| CPU một core 100% | Có thể pipeline task/parallelize tính toán thuần trong cùng JVM không? |
| Disk đọc chậm | Throughput vật lý, nén, small-file overhead, pattern đọc, external sort |
| DB/API chậm | Throttle, batch I/O, connection pool, cache, số lookup và sink SLA |
| GC pause lớn | Object churn, chunk size, queue, string parsing, heap sizing |
| Một key quá nóng | Cardinality/skew; chia worker có giúp không hay chỉ dời bottleneck? |
| Chạy lỗi khi retry | Input snapshot/offset, checkpoint, output staging/idempotency |
| Muốn chịu lỗi máy | Một node không thể tự sống sót khi host mất; xem HA/multi-node |
| Độ trễ đỉnh vượt SLA | Queueing, event rate burst, p95/p99 sink/network, backpressure |

Thay một `List` toàn tập bằng **đọc tăng dần** hoặc đổi `groupingBy(key)` giữ `List<Event>` thành `groupingBy(key, counting())` có thể giảm nhiều RAM mà chưa cần thêm máy. Nhưng nếu cardinality `K` vẫn lớn hơn khả năng bộ nhớ, cần **external sort, hash partition/spill hoặc state store**.

### 4.3. Scale-up khác scale-out

- **Scale-up:** thêm RAM/CPU/SSD hoặc nâng cấp cấu hình một node. Đơn giản hơn nếu workload phù hợp, nhưng có giới hạn phần cứng và vẫn là một miền lỗi.
- **Scale-out:** thêm node/worker để phân phối input, state và compute. Có thể mở rộng năng lực tổng, nhưng tạo thêm network shuffle, coordination và failure modes.

Cần so **giá/hiệu năng/sự phức tạp**, không suy scale-out luôn tiết kiệm hơn. Có workload được xử lý nhanh hơn trên một máy có NVMe và đủ RAM so với một cluster phải liên tục truyền dữ liệu qua mạng.

### 4.4. Khi nào nhiều thread là đủ?

Một JVM có thể xử lý nhiều file chunks hoặc partition độc lập bằng `ExecutorService`, `ForkJoinPool` hoặc pipeline có bounded queues. Khi dùng nhiều thread:

- Không cho các worker cùng sửa `HashMap` mutable thiếu đồng bộ.
- Ưu tiên **local accumulator rồi merge** khi phép toán kết hợp được.
- Nếu shared state cần atomic per-key, dùng `ConcurrentHashMap.merge/compute` hoặc keyed owner.
- Giới hạn số task, chunk và queue in-flight.
- Benchmark **heap/RSS/GC/lock contention** khi tăng parallelism.

Nhiều thread vẫn **chia chung heap và CPU/RAM/disk của một node**; nó không tạo HA khi host chết.

## 5. Những tín hiệu thật sự thúc đẩy việc vượt phạm vi một tiến trình

### 5.1. Năng lực xử lý không đạt thời hạn

Với batch hữu hạn, định lượng:

\[
R_\text{required}=
\frac{D_\text{input}}{T_\text{budget}},
\]

trong đó \(D_\text{input}\) là lượng dữ liệu cần quét/xử lý và \(T_\text{budget}\) là **thời hạn tối đa**.

Nếu một máy đã tối ưu, khi chạy đủ tải chỉ đạt \(R_\text{single}\), và:

\[
R_\text{single}<R_\text{required},
\]

thì cần xem tăng tài nguyên, đổi thuật toán hoặc phân tán. Nhưng trước khi tăng worker phải xác định **bottleneck nào có thể song song hóa**: CPU parse, I/O nguồn, shuffle, state backend hay sink.

### 5.2. Dữ liệu và state vượt tài nguyên khả dụng

Có ít nhất ba kiểu áp lực:

1. **Dataset lớn** nhưng xử lý tuyến tính theo từng record: thường có thể streaming I/O.
2. **State lớn** như exact distinct, map theo hàng chục triệu khóa, window/join/dedup horizon: cần spill/state store hoặc nhiều node.
3. **In-flight quá lớn** vì queue, fan-out, nhiều tasks/partitions: cần backpressure, giới hạn concurrency và tối ưu memory, không mặc định cần thêm node.

Một dataset **2 TiB** có thể chạy batch trên một máy nếu thời hạn rộng, I/O cho phép và thuật toán/đĩa đủ. Ngược lại một state có **hàng chục GiB cập nhật ngẫu nhiên với SLA rất thấp** có thể buộc phân phối state dù dữ liệu nguồn của một giờ không lớn.

### 5.3. Cần chịu lỗi máy, không chỉ lỗi task

Một process có thể restart khi lỗi, đọc lại immutable source và ghi output version mới. Nhưng nếu chỉ có **một máy**, lỗi host, disk hoặc mạng có thể làm dịch vụ ngừng tới khi máy được phục hồi.

Cụm nhiều máy có thể hỗ trợ HA/failover, song **không tự đồng nghĩa không mất dữ liệu**. Cần replicated source/log, checkpoint durable bên ngoài node, coordinator/leader election, ownership fencing và khả năng khôi phục worker.

Tách nhiều JVM trên **cùng máy** giúp cô lập crash process nhưng không bảo vệ khi máy vật lý không còn hoạt động.

### 5.4. Nguồn hoặc nơi dùng kết quả đã phân tán

Khi dữ liệu ở nhiều partitions/brokers/địa điểm, tính toán gần nơi dữ liệu nằm có thể giảm việc tập trung toàn bộ bytes về một máy. Nhưng phân tán theo địa lý cũng làm tăng **network latency/cost**, đòi hỏi chính sách quyền truy cập, vùng dữ liệu và đồng nhất version.

Một hệ thống có **source partitioned** không bắt buộc phải có một worker cho mỗi partition; workers có thể xử lý nhiều partition. Quy hoạch theo **throughput, state, skew và failure domain**, không theo số partition đơn thuần.

### 5.5. Nguồn streaming cần đáp ứng đỉnh và phục hồi backlog

Nếu event stream đến **liên tục** và SLA yêu cầu độ trễ p99 thấp, một worker duy nhất phải đồng thời:

- Theo kịp lưu lượng trung bình và **peak burst**.
- Duy trì keyed/window state.
- Commit nguồn và sink.
- Phục hồi backlog sau một sự cố mà không trễ vô hạn.

Khi tốc độ đến bền vững cao hơn tốc độ phục vụ, hàng đợi tăng theo thời gian; nếu state/compute có thể chia theo khóa và sink chịu được tải, nhiều worker có thể cải thiện năng lực.

Nếu bottleneck là một **hot key**, một DB row bị lock hoặc endpoint có QPS cố định, thêm node có thể không giúp.

### 5.6. Cần cô lập tài nguyên và tổ chức vận hành

Một tiến trình chạy nhiều pipeline có thể có **GC pause**, crash hoặc memory leak làm ảnh hưởng tất cả. Tách thành nhiều process hoặc dịch vụ giúp cô lập một phần, dù chưa cần cluster. Mở rộng thành nhiều node có thể cần khi tải và failure isolation yêu cầu, với đổi lại là vận hành, quan sát và giao thức phối hợp phức tạp.

## 6. Định lượng sơ bộ: bao nhiêu máy mới đủ?

### 6.1. Ví dụ giả định về throughput

Một batch **600 GiB** phải hoàn tất trong **30 phút**, chỉ xét lưu lượng đọc/quét nguồn để thấy giới hạn dưới.

\[
R_\text{required}
=\frac{600\times1024\ \mathrm{MiB}}{1800\ \mathrm{s}}
\approx341.3\ \mathrm{MiB/s}.
\]

Giả sử benchmark cho thấy **một worker** xử lý bền vững ở **80 MiB/s** sau khi bao gồm parse/filter/aggregate nhưng chưa cộng phần chi phí shuffle phát sinh khi phân tán. Nếu chạy một worker:

\[
T_\text{single}
=\frac{600\times1024}{80}
=7680\ \mathrm{s}=128\ \mathrm{phút}.
\]

Về **năng lực thô**, số worker tối thiểu ước tính:

\[
P_\text{ideal}=
\left\lceil\frac{341.3}{80}\right\rceil=5.
\]

Nhưng lấy đúng **5 worker** là con số ở điều kiện lý tưởng, **không phải dự báo đảm bảo 30 phút**. Năm worker có tổng năng lực lý thuyết 400 MiB/s, phần dư cho coordination, skew, shuffle và sink có thể không đủ.

Sáu worker đạt lý thuyết \(6\times80=480\) MiB/s, thời gian đọc/compute lý tưởng:

\[
T_\text{ideal,6}
=\frac{600\times1024}{480}
=1280\ \mathrm{s}\approx21.3\ \mathrm{phút}.
\]

Thực tế vẫn có thể vượt **30 phút** nếu mạng, shuffle, nguồn, sink hoặc stragglers chậm. Các số này đều là **giả định minh họa**, không phải benchmark của hạ tầng cụ thể.

### 6.2. Amdahl và phần việc tuần tự

Nếu tỷ lệ công việc có thể song song là \(p\), giới hạn tăng tốc lý tưởng theo luật Amdahl:

\[
S(P)=\frac{1}{(1-p)+p/P}.
\]

Với \(p=0.9\) và \(P=8\), mức tăng tốc lý tưởng chỉ:

\[
S(8)=\frac{1}{0.1+0.9/8}\approx4.71,
\]

trước khi tính thêm network/shuffle và scheduling. Công thức này là **mô hình** để nhắc rằng nhiều node không làm công việc tuần tự, sink đơn lẻ hoặc transaction commit chạy nhanh vô hạn.

Một nghẽn **giữ trên coordinator** hoặc một hot key bắt buộc xử lý tuần tự có thể khiến throughput thực tăng ít hơn nhiều.

### 6.3. Khi nguồn và sink có giới hạn chung

Nếu object storage, DB hoặc endpoint chỉ cấp tổng băng thông nhất định, thêm 20 worker không tự vượt giới hạn **tài nguyên chung** đó. Thậm chí tăng worker có thể:

- Tạo thêm request/throttle/429/timeout.
- Tăng disk seek và random I/O.
- Gây lock contention trên hàng kết quả.
- Đẩy dữ liệu qua network shuffle nhiều lần.
- Tăng retry và áp lực checkpoint.

Cần lập **bottleneck budget** cho cả nguồn, compute, mạng, state backend và sink. Throughput toàn pipeline bị giới hạn bởi **nút thắt chậm nhất** trong điều kiện có queue/backpressure ổn định.

### 6.4. Không dùng duy nhất tốc độ trung bình

Với streaming, ngoài `records/s` trung bình còn cần:

- Peak/burst, backlog catch-up time.
- p95/p99 **event-to-output latency**.
- Queue depth và số request in-flight.
- Watermark lag, late events và state retention.
- Recovery time khi mất node và khả năng vẫn đáp ứng SLA.
- Hot-key rate, partition skew và tốc độ sink.

Một hệ đạt throughput trung bình nhưng p99 latency cao hoặc mất kết quả khi restart **chưa đạt** hợp đồng xử lý dữ liệu.

## 7. Chi phí mới khi phân tán: không còn bộ nhớ chung

### 7.1. Từ vòng lặp trong JVM thành đường dữ liệu liên node

~~~mermaid
flowchart LR
    S["Nguồn có snapshot/offset"] --> R["Đọc và chuẩn hóa"]
    R --> P["Partition + local combine"]
    P --> X["Shuffle / exchange qua mạng"]
    X --> K["Keyed reduce / join / windows"]
    K --> V["Đối soát theo key và source cut"]
    V --> O["Sink versioned / commit"]
    K -. "Checkpoint state" .-> C["Durable state store"]
~~~

Nếu tính tổng theo account trên một JVM, cập nhật `Map` thường chỉ thao tác trong heap. Khi dữ liệu nằm ở các worker khác nhau, các đóng góp cùng key phải:

1. Được **định tuyến** về cùng nơi để tổng hợp; hoặc
2. Được tính **partial summaries** rồi truyền qua mạng tới bước merge cuối.

Đây là **data exchange/shuffle**. Nó có chi phí encode/serialize, truyền mạng, ghi/đọc spill, sắp xếp, quản lý buffer, retry và checkpoint.

### 7.2. Partitioning theo khóa

Một quy tắc đơn giản về mặt khái niệm:

\[
partition(key)=\operatorname{floorMod}(hash(key),P).
\]

Ưu điểm của **hash partition**: các event cùng key thường đến cùng partition, thuận lợi cho keyed state. Nhưng:

- Phải dùng **hash/serialization/partitioner version nhất quán**, không tạo kết quả khác nhau ở các worker.
- Thay \(P\) có thể đổi partition owner của nhiều key; cần cơ chế **state rescaling**.
- Hash partition không bảo đảm **số event đồng đều**, nhất là khi một key rất nóng.
- Với join, hai phía phải có **khóa join tương thích**, hoặc cần shuffle/broadcast/lookup theo kế hoạch.

Nếu key là `(tenantId,accountId,minuteStartUtc)`, thì partitioner theo **accountId đơn lẻ** vẫn có thể giữ mọi phút của một account cùng nơi, nhưng làm tăng hot-key risk. Ngược lại partition theo **window** mà quên tenant có thể gây sai ngữ nghĩa khi join/state.

### 7.3. Key skew và hot key

Ví dụ có 100 workers nhưng 80% event thuộc tài khoản A. Nếu tất cả event A phải đến **một owner duy nhất**, tối đa một worker chịu phần lớn công việc, 99 worker còn lại có thể nhàn.

Khắc phục có điều kiện:

- **Local combine** các `count/sum` trước khi shuffle, giảm số message A.
- **Two-stage aggregation:** tạm chia A thành subkeys/shards rồi merge cuối.
- **Batch I/O** khi sink là bottleneck.
- Đo `recordsPerPartition`, max/median load, latency và kích thước state.
- Với join/dedup/UPDATE, kiểm tra tính đúng khi chia một khóa thành nhiều nhánh.

Cần tránh “salting” tùy ý nếu nó khiến eventId xuất hiện ở hai nhánh và bị cộng đôi hoặc khiến business revision mất thứ tự.

### 7.4. Local combine không phải final output

Giả sử ba source partitions có:

~~~text
Partition 0: A (count=2, sum=140000)
Partition 1: A (count=1, sum=50000)
Partition 2: B (count=3, sum=100000)
~~~

Nếu A là cùng một account, output cuối phải **gộp A=(3,190000)**. Không được phát hai partial A như hai dòng “tổng tài khoản” rồi để consumer cộng cả hai cùng một bản tổng thay thế.

Tổng bộ phận là **partial state**; nó chỉ thành **kết quả cuối** sau merge theo khóa và đối soát nguồn, phù hợp output mode.

### 7.5. Mạng không miễn phí; data locality quan trọng

Các câu hỏi cần định lượng:

- Mỗi event phải truyền bao nhiêu byte qua mạng, sau nén/serialization?
- Có thể **filter, project, pre-aggregate** ngay tại source partition trước khi shuffle?
- Có phải broadcast dimension lớn tới mọi worker không?
- Join hai dataset lớn có thể co-partition theo cùng key không?
- Có phải shuffle lại sau từng phép join/sort/group-by không?
- Disk spill và network bandwidth giới hạn ra sao?

Đôi khi đặt **compute gần data** và dùng local combine mang lại lợi ích lớn hơn tăng CPU cores. Một join sai thiết kế có thể biến job phân tán thành bài toán truyền hàng trăm GiB qua mạng không cần thiết.

## 8. Phép toán nào dễ hay khó phân tán?

| Công đoạn | Có thể tách độc lập? | Điều kiện/đánh đổi |
| --- | --- | --- |
| Parse, validate, normalize | Thường có | Schema/rule version nhất quán ở mọi worker |
| Filter/map/projection | Thường có | Chú ý side effect, clock/timezone, error policy |
| Sum/count toàn tập | Có | Local combine rồi merge với phép toán phù hợp |
| Sum/count theo key | Có | Shuffle/co-partition, xử lý hot key |
| Average | Có | Merge **(sum,count)**; không trung bình các average |
| Min/max append-only | Có | Combine min/max, xử lý tie policy nếu có metadata |
| Exact distinct | Có thể | Partition/sort theo ID hoặc state bền vững; cross-partition duplicate |
| Sort toàn cục | Không chỉ sort từng worker | Range partition, external sort, k-way merge và global order |
| Top-K | Có thể local shortlist | Cần global merge, tie-boundary có thể vượt K |
| Join fact lớn/dimension nhỏ | Có | Broadcast dimension nếu vừa bộ nhớ và version thống nhất |
| Join hai dataset lớn | Có thể | Shuffle/sort-merge/hash join, skew, key cardinality |
| Stream–stream join | Stateful | Giữ state hai phía, event time/window/TTL, checkpoint |
| Session window | Stateful | Phiên có thể merge do late event, output retract/upsert |
| UPDATE/DELETE aggregate | Stateful | Before/after, retract, chuyển khóa, revision ordering |
| Dedup chính xác | Stateful | ID uniqueness, retention và source replay horizon |
| File ghi kết quả | Có thể xuất nhiều parts | Manifest/publish atomically theo run, không công bố part dở |

**Khả năng phân tán phụ thuộc vào đại số của phép tính và trạng thái cần giữ**, không chỉ việc pipeline có nhiều `map` hay một `Stream`.

### 8.1. Associative combiner và phép bình quân

Với `Summary(count,sum)`:

\[
(c_1,s_1)\oplus(c_2,s_2)=(c_1+c_2,s_1+s_2).
\]

Đây là phép merge phù hợp cho các partition có đóng góp **không trùng**, cùng tiền tệ/rule version và không overflow.

Với average, ví dụ:

~~~text
Worker 1: (sum=300, count=2) -> avg=150
Worker 2: (sum=100, count=1) -> avg=100

Sai: (150+100)/2=125
Đúng: (300+100)/(2+1)=133.333...
~~~

Phải merge `(sum,count)` trước rồi mới chia. Với phép số thực, thứ tự merge có thể thay đổi sai số; nếu yêu cầu kết quả tái lập **bit-for-bit**, cần hợp đồng số học và thứ tự/giao thức gộp phù hợp.

### 8.2. Global sort khác local sort

Nếu một worker sort các số `[9,1]` thành `[1,9]` và worker khác sort `[8,2]` thành `[2,8]`, nối hai output thành `[1,9,2,8]` **không được sắp tăng toàn cục**. Cần k-way merge sau khi local sorting, hoặc range partitioning bảo đảm các partition có thứ tự không chồng nhau rồi ghép theo range.

Nếu output phân trang cần thứ tự ổn định, comparator phải có **tie-breaker xác định**; nếu không, cùng một bản ghi có thể đổi vị trí khi worker/retry thay đổi.

## 9. Java 17: oracle tuần tự và mô phỏng phân hoạch–gộp

### 9.1. Phạm vi chương trình

Đây là ví dụ **Java 17 chạy trong một JVM** để dạy phép phân rã kết quả:

1. Validate input.
2. Bỏ sự kiện `FAILED`.
3. Dedup CAPTURED theo `eventId` **duy nhất toàn nguồn**.
4. Tính `count/sum` tuần tự làm oracle.
5. Chia các CAPTURED canonical thành **ba source partitions** theo vị trí mô phỏng; tính local summaries, merge về kết quả cuối.
6. Chia theo **owner của `accountId`** bằng phép hash ổn định trong cùng chương trình; mỗi owner giữ summary riêng.
7. So mọi kết quả với oracle và bảng kỳ vọng.

**Đây không phải framework phân tán:** không có network, host khác, broker offsets, checkpoint hay fault tolerance. Danh sách hữu hạn và dedup in-memory chỉ phục vụ demo; production phải xử lý source snapshot, dedup state, partition ownership và output commit bằng hạ tầng phù hợp.

### 9.2. Input và kết quả dự kiến

Tập gồm 11 deliveries:

~~~text
E01 A CAPTURED 100000
E02 B CAPTURED  60000
E03 A CAPTURED  40000
E04 C CAPTURED  90000
E05 B CAPTURED  30000
E06 C CAPTURED  20000
E07 A CAPTURED  50000
E08 B CAPTURED  10000
E09 C CAPTURED  10000
E03 A CAPTURED  40000  <- delivery lặp
E10 A FAILED    20000  <- không tính KPI
~~~

Tổng hợp đúng:

| Account | count | totalVnd |
| --- | ---: | ---: |
| A | 3 | 190000 |
| B | 3 | 100000 |
| C | 3 | 120000 |
| **Tổng** | **9** | **410000** |

Với `11` deliveries, có `1` FAILED, `1` duplicate và `9` CAPTURED phân biệt. Nếu cùng eventId nhưng payload khác, ví dụ **fail** thay vì tự xem đó là UPDATE hợp lệ.

### 9.3. Chương trình Java 17 hoàn chỉnh

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class DistributedDecisionExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || kind == null || occurredAt == null
                    || amountVnd < 0
                    || (kind == Kind.CAPTURED && amountVnd == 0)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record Summary(long count, long sumVnd) {
        static Summary one(Event event) {
            return new Summary(1L, event.amountVnd());
        }

        static Summary merge(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.sumVnd(), b.sumVnd())
            );
        }
    }

    static List<Event> canonicalCaptured(
        List<Event> deliveries
    ) {
        // Oracle hữu hạn: state toàn bộ ID nằm trong một JVM.
        Map<String, Event> unique = new LinkedHashMap<>();

        for (Event event : deliveries) {
            if (event.kind() == Kind.FAILED) {
                continue;
            }

            Event before = unique.putIfAbsent(
                event.eventId(), event
            );
            if (before != null && !before.equals(event)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId()
                );
            }
        }

        return new ArrayList<>(unique.values());
    }

    static Map<String, Summary> sequential(
        List<Event> canonical
    ) {
        Map<String, Summary> result = new HashMap<>();
        for (Event event : canonical) {
            result.merge(
                event.accountId(),
                Summary.one(event),
                Summary::merge
            );
        }
        return Map.copyOf(result);
    }

    // Source partitions: mỗi worker có map cục bộ.
    // Cùng account có thể thuộc NHIỀU partition.
    static Map<String, Summary> localCombineThenMerge(
        List<Event> canonical, int partitionCount
    ) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException(
                "partitionCount must be positive"
            );
        }

        List<Map<String, Summary>> localMaps =
            new ArrayList<>();

        for (int p = 0; p < partitionCount; p++) {
            localMaps.add(new HashMap<>());
        }

        for (int i = 0; i < canonical.size(); i++) {
            Event event = canonical.get(i);

            // Minh họa source partition theo vị trí.
            int sourcePartition = i % partitionCount;
            localMaps.get(sourcePartition).merge(
                event.accountId(),
                Summary.one(event),
                Summary::merge
            );
        }

        // Trong cluster thật, bước này cần shuffle/exchange.
        Map<String, Summary> finalTotals = new HashMap<>();
        for (Map<String, Summary> local : localMaps) {
            for (var entry : local.entrySet()) {
                finalTotals.merge(
                    entry.getKey(),
                    entry.getValue(),
                    Summary::merge
                );
            }
        }
        return Map.copyOf(finalTotals);
    }

    // Mô phỏng keyed owners: mọi event của cùng account
    // vào cùng owner (nhưng tất cả vẫn ở một JVM demo).
    static Map<String, Summary> keyedOwners(
        List<Event> canonical, int ownerCount
    ) {
        if (ownerCount <= 0) {
            throw new IllegalArgumentException(
                "ownerCount must be positive"
            );
        }

        List<Map<String, Summary>> owners =
            new ArrayList<>();
        for (int p = 0; p < ownerCount; p++) {
            owners.add(new HashMap<>());
        }

        for (Event event : canonical) {
            int owner = Math.floorMod(
                event.accountId().hashCode(), ownerCount
            );
            owners.get(owner).merge(
                event.accountId(),
                Summary.one(event),
                Summary::merge
            );
        }

        Map<String, Summary> result = new HashMap<>();
        for (Map<String, Summary> oneOwner : owners) {
            for (var entry : oneOwner.entrySet()) {
                // Các owner không trùng logical account.
                if (result.putIfAbsent(
                        entry.getKey(), entry.getValue()
                    ) != null) {
                    throw new IllegalStateException(
                        "Key has multiple owners"
                    );
                }
            }
        }
        return Map.copyOf(result);
    }

    static List<Event> sample() {
        return List.of(
            new Event("E01", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:00Z"), 100_000),
            new Event("E02", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 60_000),
            new Event("E03", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:00Z"), 40_000),
            new Event("E04", "C", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:10Z"), 90_000),
            new Event("E05", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:02:00Z"), 30_000),
            new Event("E06", "C", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:02:10Z"), 20_000),
            new Event("E07", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:03:00Z"), 50_000),
            new Event("E08", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:03:05Z"), 10_000),
            new Event("E09", "C", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:03:10Z"), 10_000),
            // Bản giao lặp: cùng eventId và payload.
            new Event("E03", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:00Z"), 40_000),
            new Event("E10", "A", Kind.FAILED,
                Instant.parse("2026-11-29T10:04:00Z"), 20_000)
        );
    }

    public static void main(String[] args) {
        List<Event> deliveries = sample();
        List<Event> accepted = canonicalCaptured(deliveries);

        long filtered = deliveries.stream()
            .filter(e -> e.kind() == Kind.FAILED)
            .count();

        long duplicateDeliveries = deliveries.size()
            - filtered - accepted.size();

        Map<String, Summary> expected = Map.of(
            "A", new Summary(3L, 190_000L),
            "B", new Summary(3L, 100_000L),
            "C", new Summary(3L, 120_000L)
        );

        Map<String, Summary> oracle = sequential(accepted);
        Map<String, Summary> partial =
            localCombineThenMerge(accepted, 3);
        Map<String, Summary> byOwner =
            keyedOwners(accepted, 3);

        if (!expected.equals(oracle)
                || !expected.equals(partial)
                || !expected.equals(byOwner)) {
            throw new AssertionError(
                "Sequential/partitioned results differ"
            );
        }

        System.out.printf(
            "deliveries=%d filtered=%d duplicate=%d accepted=%d%n",
            deliveries.size(), filtered,
            duplicateDeliveries, accepted.size()
        );

        for (var entry : oracle.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .toList()) {
            System.out.printf(
                "%s count=%d totalVnd=%d%n",
                entry.getKey(),
                entry.getValue().count(),
                entry.getValue().sumVnd()
            );
        }

        Summary grand = oracle.values().stream()
            .reduce(
                new Summary(0L, 0L),
                Summary::merge
            );
        System.out.printf(
            "count=%d totalVnd=%d%n",
            grand.count(), grand.sumVnd()
        );
        System.out.println(
            "ORACLE=PASS PARTIAL_MERGE=PASS KEY_OWNER=PASS"
        );
    }
}
~~~

Chạy sau khi lưu thành `DistributedDecisionExample.java`:

~~~text
javac DistributedDecisionExample.java
java DistributedDecisionExample
~~~

Kết quả kỳ vọng:

~~~text
deliveries=11 filtered=1 duplicate=1 accepted=9
A count=3 totalVnd=190000
B count=3 totalVnd=100000
C count=3 totalVnd=120000
count=9 totalVnd=410000
ORACLE=PASS PARTIAL_MERGE=PASS KEY_OWNER=PASS
~~~

### 9.4. Ba phép tính đang chứng minh điều gì?

- `sequential`: oracle với `Map` trên một JVM, tính theo cùng canonical events.
- `localCombineThenMerge`: nguồn chia vào ba vùng xử lý giả lập; vì cùng account có thể ở **nhiều vùng**, phải merge partial summaries theo key. Trong cluster thật đây là **shuffle/network exchange**.
- `keyedOwners`: chuyển mỗi event sang đúng một owner của account; owner cập nhật state của key đó. Trong cluster thật cần định tuyến, checkpoint, rescaling, fencing và xử lý lỗi.
- `Summary.merge`: count/sum cộng chính xác trên những đóng góp **không trùng** và **cùng contract**.
- Ba phương án cùng ra A/B/C và grand total vì dữ liệu đã được chuẩn hóa/dedup **trước khi mô phỏng phân phối**.

`List<Event>` và `LinkedHashMap` chứa toàn bộ input ở ví dụ vì đây là **tập nhỏ để học**. Không được kéo chúng vào một consumer vô hạn rồi gọi đó là giải pháp memory-bounded/distributed.

### 9.5. Mô phỏng không chứng minh tốc độ hoặc chịu lỗi

Ví dụ không thực sự chạy song song, không tạo máy phụ, không truyền bytes qua mạng, không khôi phục khi process crash. Vì vậy nó chỉ chứng minh **phép phân rã/hợp nhất về mặt logic**. Muốn đánh giá một hệ phân tán thật phải đo nguồn/sink/network, state size, failure recovery, partition skew và thông lượng khi thay đổi số worker.

Đặc biệt, dedup toàn cục bằng `LinkedHashMap<eventId,Event>` trong ví dụ **không có cận bộ nhớ** khi số ID tăng không giới hạn. Production có thể dedup tại nguồn/state store hoặc phân vùng theo định danh phù hợp, đồng thời xử lý business revision và replay horizon.


## 10. Từ mô phỏng tới một hệ phân tán có khả năng vận hành

### 10.1. Những thành phần vượt khỏi Java Collections

~~~mermaid
flowchart LR
    I["Nguồn / broker / snapshot"] --> D["Source partitions"]
    D --> M["Workers: parse/filter/map + local combine"]
    M --> S["Shuffle / keyed ownership"]
    S --> A["Workers: aggregate/join/window"]
    A --> V["Đối soát + versioned sink"]
    A -. "Checkpoint" .-> C["Durable state store"]
    D -. "Source progress" .-> C
~~~

Một hệ xử lý phân tán thường cần các thành phần:

- **Source snapshot/offset:** định danh chính xác tập dữ liệu và tiến trình đọc.
- **Partition plan:** quy tắc chia theo offset/file hoặc key, phiên bản hash và chính sách skew.
- **Scheduler/coordinator:** giao task, theo dõi worker, retry và chọn attempt được commit.
- **Compute workers:** chạy parse/filter/map/aggregation trên các vùng dữ liệu.
- **Exchange/shuffle:** đưa partial data cùng khóa về nơi hợp nhất, có network buffer và spill.
- **Durable state/checkpoint:** cần cho dedup/window/join, event time và rescaling.
- **Sink protocol:** chỉ publish output đã hoàn tất hoặc upsert/retract đúng version.
- **Monitoring:** đo tốc độ, tài nguyên, lag, lỗi và đối soát.

Không phải mọi job đều cần đủ mọi thành phần. Một batch stateless map-only có thể dùng các task độc lập ghi file partition và một manifest cuối. Stateful streaming join/window đòi hỏi keyed state, timer và checkpoint nhiều hơn.

### 10.2. Shared-nothing không có nghĩa không cần nhất quán

Workers có heap riêng nhưng phải thống nhất:

1. Cùng **source cut** và xác nhận đầy đủ source partitions.
2. Cùng schema, normalize/filter policy, currency, event-time và rule version.
3. Cùng dedup/business revision semantics.
4. Chỉ merge các partial summaries **không chứa đóng góp trùng** và thuộc cùng hợp đồng.
5. Một source partition có retry chỉ được chấp nhận **một committed attempt**.
6. Output có version/manifest rõ ràng để consumer không đọc lẫn dữ liệu chưa commit.

Không nên chuyển một `HashMap` dùng chung thành một hàng database dùng chung được mọi worker cộng tiền không transaction; đó chỉ dời race condition từ JVM sang DB.

### 10.3. Batch map-only và commit marker

~~~text
snapshot S100:
  part 000 -> worker A -> staging/R42/part-000.tmp
  part 001 -> worker B -> staging/R42/part-001.tmp
  part 002 -> worker C -> staging/R42/part-002.tmp

Coordinator:
  verify source partitions, row counts, rule version, checksums
  choose one committed attempt per partition
  publish manifest R42 referencing all 3 parts
~~~

Nếu worker B fail sau khi ghi tệp nhưng trước khi nhận ACK, retry không được khiến manifest tham chiếu **cả output cũ và mới** của cùng source partition. Cần attempt/epoch key, kiểm tra content và điều kiện publish.

Rename nguyên tử **một file** không tự bảo đảm transaction của ba files hoặc giữa file và database. Manifest/commit marker là cơ chế phổ biến để consumer chỉ thấy **một tập file hoàn chỉnh**; chi tiết phụ thuộc hệ thống lưu trữ.

### 10.4. Với reduce, partial state không phải output cuối

~~~text
Worker 0: A=(count=2, sum=140000), C=(1,90000)
Worker 1: A=(1,50000), B=(1,60000)
Worker 2: B=(2,40000), C=(2,30000)

Merge theo account:
  A=(3,190000)
  B=(3,100000)
  C=(3,120000)
~~~

Mỗi partial result cần gắn đúng source partition, attempt, snapshot/rule version. Nếu một worker gửi lại partial của cùng nguồn, merge cả hai sẽ **nhân bản tiền**. Giai đoạn reduce phải biết cái nào là partial và cái nào là final.

### 10.5. Giao thức đầu ra ảnh hưởng tính đúng

| Kiểu output | Ý nghĩa | Bảo vệ cần thiết |
| --- | --- | --- |
| Partition files | Tệp kết quả bất biến | Manifest đủ part, checksum, attempt |
| Snapshot replacement | Toàn bộ báo cáo phiên bản mới | Chỉ hiện một phiên bản hoàn chỉnh |
| Keyed upsert | `key → (count,sum,revision)` | Không ghi đè bằng stale revision |
| Delta/changelog | `changeId → +amount` | Không áp dụng cùng delta lần hai |
| DB transaction | Nhiều ghi cùng commit | Isolation/atomicity đúng phạm vi |
| HTTP/API sink | Side effect ngoài hệ thống | Idempotency key và timeout policy |

Với report tiền thu, consumer **không được cộng hai lần tổng thay thế** như thể đó là hai khoản thu. Nếu dùng delta, phải có ID bền vững cho mỗi thay đổi.

## 11. Phép xử lý nào thực sự dễ chia trên nhiều máy?

### 11.1. Stateless map/filter: thường dễ phân hoạch

Parse, validate, normalize, filter và projection từng bản ghi có thể xử lý ở các source partitions độc lập. Dù vậy cần:

- Pin cùng **schema/rule/timezone**.
- Không dựa vào `System.currentTimeMillis()` thay cho event time khi tính KPI lịch sử.
- Giới hạn record size, số record sai và quarantine policy.
- Tránh side effect không có idempotency ở API/sink.
- Nếu tra reference dữ liệu, pin snapshot version hoặc dùng temporal/as-of join.

Một hàm Java tên `map` vẫn có thể **stateful** nếu nó cập nhật cache dùng chung hoặc gọi lookup latest luôn thay đổi.

### 11.2. Group-by: có thể phân hoạch, nhưng state phụ thuộc cardinality

Nếu cần tính `(count,sum)` cho mỗi `GroupKey`:

- **Local combine** các dòng cùng khóa trước khi shuffle.
- **Keyed owner** nhận mọi đóng góp có key đó để gộp.
- Với dataset lớn, bộ nhớ một worker phụ thuộc số khóa/window còn mở của worker, không chỉ số input rows.
- Nếu một khóa chiếm 80% records, hash partition chưa chắc cân bằng tải.
- Với nguồn đã sort theo khóa, quét một lượt và flush có thể dùng ít state hơn hash map; quá trình sort có thể cần external memory.

Hệ phân tán có thể chia state giữa nhiều nodes, nhưng tổng metadata, replication, checkpoint và network exchange lại lớn hơn một JVM tối ưu.

### 11.3. Join lớn: broadcast hay shuffle?

Với **fact lớn, dimension nhỏ**, có thể broadcast dimension đã pin version tới các workers rồi stream fact. Nhưng broadcast có chi phí bộ nhớ xấp xỉ `P × size(dimension)` trên P workers.

Với **hai dataset lớn**, cân nhắc hash-partition theo join key hoặc sort-merge join. Điều kiện:

1. Các bên dùng cùng canonical key và normalization.
2. Không nhân bản fact do dimension có nhiều hàng matching ngoài hợp đồng.
3. Với temporal join, dùng `effectiveFrom/effectiveTo` hoặc as-of version đúng event time.
4. Mọi partition giữ đủ dữ liệu chờ trong join window/TTL nếu xử lý streaming.
5. Có chính sách unmatched/late events và độ trễ phát kết quả.

Một join hoàn toàn thread-safe vẫn có thể **nhân đôi tổng tiền** nếu dimension không bảo đảm quan hệ 1:1 tại thời điểm cần tra.

### 11.4. Exact distinct không thể cộng số distinct cục bộ

~~~text
Partition 0 IDs: {E1,E2} -> countDistinct=2
Partition 1 IDs: {E2,E3} -> countDistinct=2

Sai: 2+2=4
Đúng: distinct global {E1,E2,E3}=3
~~~

Cần dedup/global aggregation theo eventId, external sort, partition theo ID hoặc state store bền vững. Approximate distinct như HyperLogLog chỉ phù hợp khi nghiệp vụ **chấp nhận sai số**. Bloom filter có false positive và không thể tùy tiện dùng để loại khoản thu hợp lệ đòi chính xác tuyệt đối.

Nếu eventId lặp với payload khác, có thể đó là conflict hoặc revision. Không được xem mọi ID lặp là bản duplicate giống hệt.

### 11.5. Sort và Top-K phải có bước toàn cục

Nếu worker 1 sort `[9,1]` thành `[1,9]` và worker 2 sort `[8,2]` thành `[2,8]`, chỉ nối hai list cho `[1,9,2,8]` — **chưa phải sorted toàn cục**. Cần k-way merge hoặc range partition đủ điều kiện.

Với Top-K đúng K hàng và comparator toàn phần, local Top-K rồi global merge có thể đúng cho bài toán append-only. Nhưng nếu cần **mọi hàng đồng điểm tại ngưỡng K**, số output có thể lớn hơn K; nếu có UPDATE/DELETE, chỉ giữ heap K có thể không đủ tìm ứng viên thay thế.

Phép merge cũng phải giữ đúng tie-breaker, source revision và phạm vi ranking. Không suy một local sort/Top-K là final nếu chưa hợp nhất toàn nguồn.

## 12. Streaming phân tán: event time và keyed state

### 12.1. Batch hữu hạn khác stream chưa có điểm kết thúc

Batch snapshot có danh tính nguồn và mốc hết rõ ràng. Stream event liên tục cần:

- Offset của từng source partition.
- Dedup IDs và event/business revisions.
- Keyed aggregate/join/window state.
- Watermark, timer và late-event policy.
- Checkpoint state cùng source progress.
- Sink có idempotent output/transaction phù hợp.
- Rebalance khi workers/nodes thay đổi.

`parallelStream` không cung cấp những thứ đó, dù có thể xử lý một nguồn trong cùng JVM bằng nhiều core.

### 12.2. Event time không phải giờ task chạy

Payment xảy ra `10:00:55Z` nhưng nhận ở worker lúc 10:03 vẫn thuộc phút **10:00 UTC** nếu KPI tính theo thời điểm nghiệp vụ. Rebalance, retry hoặc network lag **không được** chuyển nó sang phút 10:03.

Nếu KPI cần đo “consumer xử lý bao nhiêu record trong phút này”, processing time có thể phù hợp. Mỗi hợp đồng phải nói rõ clock được dùng, không chuyển đổi ngầm.

### 12.3. Watermark và state retention

Watermark biểu thị tiến triển event time theo chính sách của engine; nó giúp kích hoạt timer/window và dọn state. Nhưng watermark **không chứng minh tuyệt đối** không còn event cũ đến.

Cần làm rõ:

- Lateness horizon và retention của keyed/window state.
- Dedup retention so với replay horizon.
- Window output là **early**, **on-time**, **late correction** hay final-only.
- Khi state đã evict, event đến sau được correction/backfill/quarantine hay từ chối theo hợp đồng.
- Idle source partitions có ảnh hưởng watermark toàn hệ không.
- Timers và state được restore như thế nào sau worker crash.

Kết thúc một **micro-batch** không có nghĩa cửa sổ event-time đã đóng. Một micro-batch có thể chứa events thuộc nhiều phút; một window có thể nhận dữ liệu từ nhiều micro-batches.

### 12.4. Session window có thể gộp hai phiên cũ

Với session inactivity gap 5 phút và quy tắc bài toán tách phiên khi khoảng cách **bằng hoặc lớn hơn** 5 phút:

~~~text
A: 10:00 -> 10:03       (phiên A1)
A: 10:08 -> 10:11       (phiên A2)
~~~

Nếu event muộn A/10:06 tới sau:

~~~text
A: 10:00 -> 10:03 -> 10:06 -> 10:08 -> 10:11
                => một phiên hợp nhất
~~~

Streaming engine cần mergeable session state. Nếu A1/A2 đã được xuất bản tạm, phải **retract/supersede** hai phiên cũ và upsert phiên mới. Một local `SUM` độc lập mỗi worker không tự xử lý session IDs, timer và output revision.

Quy tắc **đúng bằng gap** có thể khác giữa các hệ thống; phải chốt bằng contract và test của engine đang sử dụng.

### 12.5. Rescaling phải chuyển state cùng ownership

Khi tăng từ 4 lên 12 workers, hash owner có thể thay đổi. Cần:

1. Chốt source/state tại một checkpoint/epoch hợp lệ.
2. Chuyển/khôi phục keyed state, timers và dedup metadata.
3. Gắn ownership epoch/fencing token để writer cũ không tiếp tục publish.
4. Tiếp tục từ source progress tương thích state.
5. Đối soát output theo key và revision sau rebalance.

Nếu router chỉ gửi event mới tới worker mới với state rỗng, một key có thể **bị tách thành hai accumulator**, gây thiếu/nhân kết quả.

## 13. Chịu lỗi: thêm node chưa tự bảo đảm HA

### 13.1. Failure modes

| Sự cố | Tình huống | Nguy cơ |
| --- | --- | --- |
| Worker crash | Chết giữa chunk | Mất partial hoặc retry trùng |
| Host failure | Cả node/disk biến mất | Local state không còn |
| Network partition | Mất liên lạc coordinator | Split-brain, hai owners cùng ghi |
| Straggler | Một partition chậm bất thường | Cả run bị kéo dài |
| Duplicate attempt | Retry cũ và mới đều ghi output | Double-count |
| State/offset mismatch | State cũ, offset mới | Mất sự kiện |
| Sink timeout sau commit | Client tưởng thất bại | Replay tạo double effect |
| Reference drift | Workers dùng dimension versions khác | Báo cáo không tái lập |
| Partial publish | Chỉ 9/10 partitions hoàn tất | Consumer thấy snapshot thiếu |

Một cụm có nhiều worker không tự bảo vệ dữ liệu. Cần replicated source/log, checkpoint nằm ở durable storage ngoài node, coordinator/ownership recovery và sink có commit protocol.

### 13.2. Ba phạm vi cần khôi phục nhất quán

~~~text
SOURCE:
  topic/partition/offset hoặc snapshot/position

PROCESSING STATE:
  dedup marker, payment revision, keyed count/sum,
  join/window state, timers, rule/reference version

SINK:
  outputKey, revision/epoch, transaction/manifest
~~~

Nếu sau khi cộng E01 và ghi output mà worker crash trước khi commit offset, broker có thể giao lại E01. Nếu sink chỉ nhận lệnh “cộng thêm” mà không có idempotency, sẽ cộng hai lần.

Ngược lại, nếu ghi marker đã thấy E01 trước khi cộng, crash rồi replay có thể bỏ E01 và **mất đóng góp**. Chỉ checkpoint một biến tổng trong heap không đủ giải quyết hai hướng lỗi này.

### 13.3. Exactly-once phải chỉ rõ phạm vi

| Thuật ngữ | Ý nghĩa trong thiết kế |
| --- | --- |
| At-most-once | Có thể mất event khi lỗi |
| At-least-once | Có thể nhận/áp dụng lại event, phải dedup/idempotent |
| Exactly-once state processing | State và source progress được khôi phục nhất quán theo cơ chế engine |
| Exactly-once effect ở sink | Consumer chỉ thấy hiệu ứng được phép một lần theo giao thức output |

Không được suy **exactly-once end-to-end** chỉ vì một engine có checkpoint, một database có `UPSERT` hoặc Java có `ConcurrentHashMap.merge`.

### 13.4. Retry và commit winner

~~~text
runId=R42, sourceSnapshot=S100, ruleVersion=v7

attempt-1 của part-002:
  ghi staging/R42/part-002-attempt1
  mất kết nối trước commit

attempt-2 của part-002:
  xử lý lại cùng source partition
  ghi staging/R42/part-002-attempt2

coordinator:
  chỉ chấp nhận một committed attempt cho part-002
  verify row count, digest, version
  publish manifest R42 sau khi đủ mọi part
~~~

Nếu attempt cũ hoàn thành muộn, cần **fencing/commit winner** để nó không thay output mới đã chốt. Log “worker xử lý xong” chưa phải bằng chứng sink đã commit bền vững.

### 13.5. UPDATE/DELETE là bài toán nhiều state

Một payment P1 trước ở **A/10:00, 100000 VND**, sau correction chuyển sang **B/10:01, 80000 VND**:

~~~text
Retract A/10:00:
    count -= 1
    sum   -= 100000

Apply B/10:01:
    count += 1
    sum   += 80000
~~~

Nếu hai keyed owners khác nhau thực hiện hai lệnh, chúng không mặc nhiên là **một giao dịch**. Phải có before/after, revision ordering, state/changelog/transaction và output publish bảo vệ khỏi trạng thái nửa cập nhật.

Phân tán làm bài toán consistency **rõ ràng và khó hơn**; nó không tự giải quyết business correction.

## 14. Backpressure và giới hạn tài nguyên toàn cụm

### 14.1. Tăng worker không làm mất nghẽn sink

Nguồn tạo bền vững **12000 events/giây**, sink chỉ xử lý **9000 events/giây**. Backlog tăng:

\[
12000-9000=3000\ \text{events/giây}.
\]

Sau một phút, backlog thêm **180000 events** nếu không điều tiết. Thêm worker chỉ giúp nếu nút thắt **có thể song song hóa**; một sink QPS giới hạn vẫn là bottleneck.

### 14.2. Ngân sách memory trên mỗi worker

Một worker có thể giữ:

- Input/shuffle queues và network buffers.
- Chunk đang parse/transform, output fan-out.
- Local partial maps hoặc keyed/window state.
- Dedup IDs, join buffers và timers.
- Sink client retries, serialization và checkpoint.

Mô hình:

\[
M_\text{worker}\approx M_\text{runtime}
+M_\text{inflight}+M_\text{keyed state}
+M_\text{network buffers}+M_\text{checkpoint}.
\]

Cần đo **heap, RSS, off-heap và disk spill** trên từng worker. Tổng state cluster có thể lớn hơn một tiến trình vì replication, metadata và nhiều output buffers.

Queue giới hạn **số bản ghi** không giới hạn byte nếu payload không có cận kích thước. Cần thêm byte quota, per-record limit và in-flight policy.

### 14.3. Kỹ thuật điều tiết

- Dùng **bounded queues** và pull/pause nguồn khi downstream chậm.
- Giới hạn **in-flight chunks/micro-batches**, network requests và DB connections.
- Đưa backlog sang **broker/spool bền vững** khi producer không thể dừng.
- Retry với backoff và dead-letter/quarantine theo hợp đồng, không retry vô hạn.
- Dùng local combine để giảm shuffle khi phép tính cho phép.
- Theo dõi input/output rate, source lag, p99, queue/state bytes, checkpoint latency và hot keys.
- Không âm thầm bỏ event CAPTURED hợp lệ để giữ RAM dưới ngưỡng.

### 14.4. Stragglers và skew

Một job có 20 partitions, 19 partitions xong sau một phút còn partition cuối mất 30 phút. Tổng job có thể bị **kẹt 30 phút**, dù nhiều worker khác nhàn.

Hãy đo:

- Rows/bytes theo partition và max/median ratio.
- Key skew/hot-key load.
- Stage duration, retry attempts, spill và GC.
- Network shuffle, disk read/write, sink throttling.

Nếu partition cuối bị nghẽn bởi một key tuần tự hoặc một lookup sink chậm, chỉ thêm node compute có thể không giúp.


## 15. Chi phí và vận hành: một cụm nhanh hơn chưa chắc là lựa chọn tốt hơn

### 15.1. Chi phí của việc vượt phạm vi một node

Một cụm có thể đáp ứng SLA nhưng phát sinh thêm:

- CPU, RAM, disk và số worker/nodes.
- Network shuffle, cross-zone/cross-region transfer và egress.
- Disk spill, checkpoint, replicated state và retention.
- Scheduler/coordinator, service discovery và giám sát.
- Retry, backfill và chạy lại khi lỗi.
- Công sức phát triển, bảo trì, on-call, nâng version và điều tra sự cố.

Nên so **chi phí mỗi GiB hoặc triệu event xử lý đúng**, **chi phí mỗi report được đối soát** và **SLA thực sự đạt được**. Không chỉ so số node hoặc peak throughput của một stage.

Nếu một JVM trên một máy có NVMe và nhiều RAM xử lý batch 40 phút trong khi SLA là 3 giờ, một cluster 20 node chạy 8 phút có thể **tốn chi phí và độ phức tạp cao hơn mà không tạo giá trị cần thiết**.

### 15.2. Bảo mật khi dữ liệu đi qua nhiều worker

DATA_PROCESSING có thể xử lý dữ liệu tài chính và định danh người dùng. Khi phân tán:

- Mỗi worker được cấp **quyền tối thiểu** vào source/sink/state.
- **Shuffle và spill** có thể chứa payload, before image hoặc ID; cần access control, mã hóa và retention.
- Logs/metrics không mặc định lưu nguyên payload hoặc định danh nhạy cảm.
- Partition key và source routing phải giữ đúng **tenant/namespace**.
- State/checkpoint có thể chứa ID dedup và lịch sử; phải bảo vệ như dữ liệu nghiệp vụ.
- Chuyển dữ liệu giữa vùng địa lý phải theo chính sách **data residency** và giới hạn chi phí.
- Worker bị thu hồi quyền hoặc mất ownership không được tiếp tục công bố output cũ.

Khi mở rộng cluster, **bề mặt truy cập và số bản sao trung gian** thường tăng. Đưa yêu cầu bảo vệ dữ liệu vào capacity/architecture review, không đợi đến lúc triển khai.

### 15.3. Các metric nên có trước scale-out

| Nhóm | Chỉ số | Câu hỏi trả lời |
| --- | --- | --- |
| Input | Snapshot/offset, bytes, records | Có xử lý đủ nguồn không? |
| Throughput | Records/s, MiB/s từng stage | Giai đoạn nào đang nghẽn? |
| Compute | CPU %, task duration, GC | Một node đã tận dụng đúng tài nguyên chưa? |
| Memory | Peak heap, RSS, state bytes | Điều gì tăng theo N, K, window? |
| Shuffle | Bytes read/write, spill, retries | Chi phí phân tán lớn không? |
| Skew | Max/median partition load, hot keys | Tải có cân bằng không? |
| Sink | Commit latency, QPS, throttle, errors | Sink có là bottleneck chung không? |
| Latency | p50/p95/p99 event-to-output | Có đáp ứng SLA tail không? |
| Stream | Watermark lag, late/too-late rate | Event-time completeness thế nào? |
| Backpressure | Queue depth, in-flight bytes, source lag | Backlog có tăng mãi không? |
| Recovery | Checkpoint duration/size, RTO, failed attempts | Có phục hồi khi node mất không? |
| Correctness | Count/sum by key, dedup, mismatch | Tăng tốc có làm sai KPI không? |
| Version | Source cut, rule/schema/ref, output revision | Có thể tái lập không? |

Nếu tăng từ 2 lên 8 workers mà `sinkThrottle` tăng, `p99Latency` xấu đi và `reconciliationMismatch` không về 0, chưa thể gọi đó là scale-out thành công.

## 16. Quyết định kiến trúc theo bằng chứng

### 16.1. Cây quyết định

~~~mermaid
flowchart TB
    A["Chốt hợp đồng + đo workload/SLA"] --> B{"Một process có đúng kết quả?"}
    B -->|Không| C["Sửa contract/dedup/oracle"]
    B -->|Có| D{"Đạt throughput, latency, RTO/HA?"}
    D -->|Có| E["Giữ process đơn; monitoring + headroom"]
    D -->|Không| F{"Cải thiện được trong một node?"}
    F -->|Có| G["Streaming I/O, external sort, tune/scale-up"]
    F -->|Không| H{"State/compute có thể partition đúng?"}
    H -->|Không| I["Đổi thuật toán, sink hoặc SLA"]
    H -->|Có| J["POC distributed + fault tests"]
    G --> D
    J --> K{"Correctness + SLA + cost đạt?"}
    K -->|Không| I
    K -->|Có| L["Rollout theo giai đoạn, có đối soát"]
~~~

Cây này là **khung xem xét**, không thay thế việc lựa chọn nền tảng. Nếu bắt buộc có HA qua lỗi host, một process dù đủ nhanh có thể vẫn không đáp ứng RTO; cần đa miền lỗi và durable state/source thực.

### 16.2. Ma trận lựa chọn

| Tình huống | Ưu tiên đánh giá | Khi nào mở rộng |
| --- | --- | --- |
| File lớn hơn heap, transform stateless | Streaming I/O một process | CPU/I/O/SLA không đạt |
| Count/sum ít group keys | Accumulator trên JVM | State/throughput vượt budget |
| Sort lớn hơn RAM, batch SLA rộng | External merge sort | Disk/I/O/finish time quá mức |
| Một core cao, các core khác nhàn | Multi-thread/local combine | Cần nhiều tài nguyên hơn một host |
| Một service crash làm ảnh hưởng service khác | Tách process/service | Nếu lỗi host cũng phải chịu |
| HA chống host failure bắt buộc | Nhiều nodes + replicated source/state | Cần failover và fencing tests |
| Streaming keyed state lớn | Distributed keyed-state engine | State, source lag và latency cần chia |
| Join hai tập dữ liệu lớn | Co-partition/sort-merge/hash join | Network shuffle/metadata phải được tính |
| Sink QPS thấp/tuần tự | Tối ưu sink và backpressure | Thêm compute không xử lý bottleneck |
| Một account chiếm 80% event | Local combine, hai tầng merge có điều kiện | Chỉ shard nếu giữ đúng semantics |
| Nhiều vùng dữ liệu | Data locality + residency | Scale-out giữa vùng phải được phê duyệt |

### 16.3. Quy trình thử nghiệm theo giai đoạn

1. **Chốt input và kết quả đúng.** Dùng source snapshot/manifest cố định, định nghĩa dedup, event time, join/reference version, output mode.
2. **Viết oracle một process.** Đối soát `count/sum` theo từng khóa và toàn tập; kiểm tra overflow và bản dữ liệu lỗi.
3. **Benchmark tuần tự.** Đo records/s, MiB/s, CPU, heap/RSS, GC, source/sink I/O và thời gian hoàn tất.
4. **Tối ưu thuật toán cục bộ.** Dùng streaming I/O, giới hạn buffer, external sort, pre-aggregation, bounded queue, batch writer.
5. **Thử nhiều thread trong một host.** Local maps/collector có combiner đúng, benchmark 1/2/4/8 threads và memory peak.
6. **Tính capacity gap.** So năng lực thực với deadline, streaming peak, RTO, HA và headroom.
7. **POC nhiều workers** ở stage có thể chia đúng theo input/key; đo network shuffle, spill, skew và sink throttling.
8. **Tiêm lỗi:** crash, mất host, task duplicate, network partition, sink timeout, rebalancing và late/correction event.
9. **So kết quả với oracle** trên cùng source cut và rule version, kiểm tra đầy đủ partitions/revisions.
10. **Rollout có khả năng rollback**, metric cảnh báo và kế hoạch backfill/recompute.

**Go/no-go không nên chỉ dựa vào thời gian chạy:** tính đúng, SLA, khả năng phục hồi và chi phí vận hành phải đồng thời thỏa thuận.

## 17. Kiểm thử và đối soát

### 17.1. Các bất biến quan trọng

**Bất biến 1 — Không mất/nhân đầu vào.** Mỗi input hợp lệ sau dedup phải đóng góp đúng một lần vào tập kết quả cuối, theo event/business contract.

**Bất biến 2 — Count của tập mẫu.**

\[
11\ \text{deliveries}
=1\ \text{FAILED}
+1\ \text{duplicate}
+9\ \text{CAPTURED phân biệt}.
\]

**Bất biến 3 — Tổng của tập mẫu.**

\[
\sum_{\text{accepted}}amountVnd
=\sum_{\text{final groups}}totalVnd
=410000.
\]

**Bất biến 4 — Đúng theo từng tài khoản.** A=(3,190000), B=(3,100000), C=(3,120000). Chỉ so tổng 410000 **không phát hiện** lỗi chuyển đóng góp giữa A và B.

**Bất biến 5 — Không phụ thuộc số workers/partitions.** Với cùng source cut và phép combine chính xác, `P=1,2,3,7` phải cho cùng logical map. Nếu một số phép xử lý phụ thuộc order thì phải có comparator/serialization/ordering contract.

**Bất biến 6 — Partial và final không trộn.** Một local sum của account không được công bố như final nếu cùng account còn ở các source partitions khác.

**Bất biến 7 — Chỉ một committed attempt mỗi input partition.** Retry task không làm nhân bản đóng góp ở merge.

**Bất biến 8 — Cùng schema/rule/reference version.** Một report không trộn các normalization và reference versions khác nhau ngoài temporal policy đã chốt.

**Bất biến 9 — Source/state/sink recovery nhất quán.** Crash rồi replay không làm mất hoặc cộng lại event.

**Bất biến 10 — Đúng event time/window.** Worker nào xử lý, micro-batch nào nhận không được tự chuyển event sang window khác.

**Bất biến 11 — Một owner hợp lệ sau rebalancing.** Không có hai writers cùng công bố final state cho cùng key/epoch trừ khi protocol giải quyết đúng.

**Bất biến 12 — Bảo toàn tài nguyên/SLA.** Peak memory, shuffle/spill, queue/state bytes, lag và recovery time nằm trong ngân sách vận hành đã chốt.

### 17.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần bắt |
| --- | --- | --- |
| 11 deliveries của ví dụ | 9 accepted, 1 duplicate, 1 FAILED | Đếm sai |
| A/B/C trong ví dụ | A=190000, B=100000, C=120000 | Sai group key |
| Partition count 1,2,3,7 | Cùng kết quả oracle | Merge/partition sai |
| Cùng account ở nhiều source partitions | Một total cuối theo key | Hai partial cùng được coi final |
| Cùng eventId qua nhiều partitions | Dedup đúng phạm vi | Dedup chỉ local |
| EventId lặp nhưng payload khác | Conflict/revision policy | Im lặng bỏ hoặc cộng sai |
| Worker crash trước commit | Retry đúng một partition | Mất output |
| Hai attempts hoàn tất cùng task | Chỉ một attempt thắng | Double-count |
| Sink timeout sau khi commit | Retry idempotent | Double-apply |
| Một worker quá chậm | Phát hiện straggler/skew | Chờ mãi không rõ lý do |
| Account nóng chiếm 80% | Giới hạn state/latency | Tưởng hash chia đều |
| Rebalance khi còn keyed state | Restore/migrate đúng | Reset state |
| Network split gây hai owners | Fencing hoặc commit protocol | Hai final writers |
| Input snapshot thay đổi giữa run | Pin source/fail rõ | Trộn hai source cuts |
| Dimension có hai hàng cùng key | Validate hoặc temporal join đúng | Fan-out nhân tiền |
| UPDATE đổi account/window | Rút cũ, thêm mới và revision | Nửa cập nhật |
| Late event sau window đã công bố | Correction/backfill đúng policy | Gán sai processing minute |
| Producer nhanh hơn sink | Backpressure và lag theo dõi | Queue tăng vô hạn |
| Nhiều tệp đầu ra | Manifest đầy đủ parts/checksums | Publish tệp dở |
| Tổng `long` vượt miền | Fail/kiểu số đúng | Wrap tiền |
| POC nhanh hơn nhưng sum sai | Không go-live | Tối ưu không đúng |

### 17.3. Đối soát số liệu minh họa

~~~text
INPUT:
    11 deliveries
     1 FAILED (E10)
     1 duplicate CAPTURED (E03)
     9 accepted CAPTURED

REFERENCE:
    A: count=3, total=190000
    B: count=3, total=100000
    C: count=3, total=120000

GRAND TOTAL:
    count=9
    totalVnd=410000

PARTIAL_MERGE:
    same per-account map as reference

KEY_OWNER:
    same per-account map as reference
~~~

**Đối soát theo group** quan trọng hơn chỉ kiểm tra grand total. Nếu hệ gửi thiếu 10000 cho A và thừa 10000 cho B, tổng tiền toàn tập vẫn đúng nhưng báo cáo khách hàng sai.

### 17.4. Kiểm thử chịu lỗi có thứ tự cụ thể

Một bài test end-to-end để đánh giá POC cluster:

1. Dùng **source snapshot S1** bất biến và một phiên bản quy tắc v1.
2. Tạo baseline tuần tự với `count/sum` theo từng key.
3. Chạy cluster P workers, output vào staging theo run/epoch.
4. Giết worker **sau khi ghi partial** nhưng trước khi coordinator nhận commit; cho retry và xác minh chỉ một attempt được chấp nhận.
5. Giả lập sink timeout **sau commit**; replay không nhân hiệu ứng.
6. Rebalance keyed state khi còn windows/session chưa chốt; kiểm tra timers và watermark/late policy.
7. Gửi UPDATE đổi account và một event muộn; kiểm tra retract/upsert revisions.
8. So toàn bộ final map với baseline trên cùng source cut.
9. Chỉ publish manifest khi đủ partitions và kiểm tra checksum/count.
10. Đo completion time, restore time, shuffle bytes, peak RSS và chi phí; lặp với P khác.

Test chỉ chạy trên vài dòng đẹp và kiểm tra “job finished” **không đủ** để kết luận cluster xử lý tài chính an toàn.

## 18. Bài tập vận dụng

**Bài 1 — File lớn hơn heap.** Tệp 120 GiB cần lọc CAPTURED rồi ghi ra tệp mới, heap 512 MiB. Có bắt buộc phân tán?

**Đáp án:** Không. Nếu phép xử lý stateless, có thể đọc/ghi từng bản ghi hoặc chunk giới hạn bộ nhớ. Chỉ phân tán khi throughput, latency, fault tolerance hoặc yêu cầu khác thực sự không đạt.

**Bài 2 — Thời gian đọc lý tưởng.** Batch 600 GiB, một worker benchmark bền vững 80 MiB/s. Một worker mất khoảng bao nhiêu phút, giả sử các yếu tố khác không đổi?

**Đáp án:** \(600\times1024/80=7680\) giây, tức **128 phút**.

**Bài 3 — Deadline.** Batch đó phải hoàn tất trong 30 phút. Throughput tối thiểu theo dữ liệu đầu vào là bao nhiêu?

**Đáp án:** \(\frac{600\times1024}{1800}\approx341.3\) MiB/s. Đây chưa cộng shuffle/network/sink overhead.

**Bài 4 — Tăng worker.** Nguồn 12000 events/s nhưng sink tối đa 9000 events/s. Thêm 20 compute workers có đủ để không tích backlog không?

**Đáp án:** Không nếu sink không tăng năng lực. Backlog vẫn tăng khoảng **3000 events/s**; cần điều tiết và giải quyết sink bottleneck.

**Bài 5 — Partial A.** P0 cho A=(2,140000), P1 cho A=(1,50000). Kết quả cuối?

**Đáp án:** A=(3,190000), giả sử đóng góp không trùng và cùng source cut/contract.

**Bài 6 — Distinct phân tán.** P0 có ID {E1,E2}, P1 có {E2,E3}. Vì sao 2+2 không là global distinct?

**Đáp án:** E2 xuất hiện ở hai partition. Global distinct là **3**, phải dedup/merge theo ID.

**Bài 7 — Bốn JVM trên một host.** Có chịu được việc host chết hoàn toàn không?

**Đáp án:** Không. Nhiều process trên một máy có thể cô lập lỗi process nhưng vẫn cùng một failure domain của host.

**Bài 8 — Parallel Stream.** `payments.parallelStream().collect(...)` có đồng nghĩa job chạy qua nhiều máy?

**Đáp án:** Không. Java Stream API chạy trong JVM hiện tại; không tự có network shuffle, checkpoint hoặc distributed state.

**Bài 9 — Hot key.** 80% event cùng một account, hash theo account qua 100 workers. Vì sao vẫn có thể chậm?

**Đáp án:** Cùng account được định tuyến tới một worker, tạo điểm nóng. Có thể dùng local combine/two-stage aggregation khi phép toán cho phép, nhưng phải bảo vệ dedup và kết quả cuối.

**Bài 10 — Global sort.** Hai worker trả [1,9] và [2,8]. Ghép nối có là thứ tự toàn cục không?

**Đáp án:** Không. [1,9,2,8] chưa sort toàn cục; cần k-way merge hoặc range partition với bảo đảm thứ tự.

**Bài 11 — Trung bình.** Worker 1 có sum=300, count=2; worker 2 sum=100, count=1. Trung bình đúng?

**Đáp án:** \(400/3\approx133.33\), không lấy trung bình hai average địa phương.

**Bài 12 — Retry.** Worker ghi partial output thành công nhưng crash trước commit. Retry phải tránh gì?

**Đáp án:** Tránh chấp nhận **cả hai attempts** cho cùng partition. Cần attempt/epoch ownership, idempotency và commit winner.

**Bài 13 — Event muộn.** Payment xảy ra 10:00 nhưng tới worker 10:03. KPI tính theo phút phát sinh thuộc nhóm nào?

**Đáp án:** **10:00 UTC** theo event time, nếu sự kiện hợp lệ và late policy cho phép.

**Bài 14 — CDC đổi khóa.** P1 từ A/10:00 100000 sang B/10:01 80000. Chỉ thêm 80000 vào B đã đúng chưa?

**Đáp án:** Chưa. Phải rút 100000/count khỏi A, thêm 80000/count vào B, có revision/commit nhất quán.

**Bài 15 — Shuffle tốn kém.** CPU workers nhàn nhưng network và disk spill đều cao. Có nên tăng node CPU vô hạn?

**Đáp án:** Không. Cần xem local combine, giảm payload trước shuffle, co-partition join, skew và băng thông mạng/đĩa.

**Bài 16 — Khi nào không cần cluster?** Một JVM hoàn tất job trong 10 phút, SLA cho phép 60 phút, có immutable snapshot để chạy lại và RTO cho phép. Có bằng chứng bắt buộc scale-out chưa?

**Đáp án:** Chưa. Có thể giữ một JVM nếu fault model, RTO, tài nguyên và chi phí đều đáp ứng; theo dõi tăng trưởng để quyết định sau.

**Bài 17 — Oracle.** Tập mẫu có 11 deliveries, một FAILED, một CAPTURED trùng. Nêu count/sum đúng.

**Đáp án:** **9** CAPTURED phân biệt, A=(3,190000), B=(3,100000), C=(3,120000), grand total **410000 VND**.

---

**Ghi nhớ:** **Vượt phạm vi một tiến trình** là quyết định dựa trên **khả năng đáp ứng SLA, tài nguyên, chịu lỗi và chi phí**, không phải phản xạ khi tệp lớn hơn heap. Hãy làm cho phép xử lý **đúng trên một JVM** trước; thử streaming I/O, external sort, local combine, bounded state/queue hoặc scale-up nếu đủ. Chỉ scale-out khi có bằng chứng rằng cần phân phối compute/state hoặc nhiều failure domains, và phép tính có thể phân hoạch/gộp **mà không mất, nhân hoặc đổi nghĩa dữ liệu**. Khi triển khai nhiều node, cần quản lý **source cut, partition ownership, shuffle, hot key, watermark/state, checkpoint, replay, sink idempotency, đối soát và publish** xuyên toàn pipeline.
