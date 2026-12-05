# Quan hệ giữa thông lượng, độ trễ và dung lượng heap

## 1. Ba đại lượng quyết định khả năng phục vụ của JVM

Khi đánh giá hiệu năng một dịch vụ Java, ba câu hỏi cần được trả lời cùng nhau:

- **Thông lượng (throughput):** hệ thống hoàn thành được bao nhiêu request, message hoặc tác vụ trong một đơn vị thời gian?
- **Độ trễ (latency):** một request hoặc tác vụ phải chờ bao lâu từ lúc bắt đầu đến lúc hoàn tất?
- **Dung lượng heap (heap capacity):** JVM có bao nhiêu bộ nhớ heap để chứa object đang sống và các object được cấp phát trong lúc xử lý?

Ba đại lượng liên quan chặt chẽ. Heap quá nhỏ có thể làm GC hoạt động thường xuyên, tăng thời gian chờ và giảm thông lượng. Heap quá lớn có thể làm process vượt giới hạn bộ nhớ, tăng thời gian xử lý một số chu kỳ GC hoặc giảm số instance có thể chạy trên cùng máy. Khi tải tiến gần năng lực phục vụ, hàng đợi tăng nhanh và latency có thể tăng mạnh dù throughput không còn tăng tương ứng.

Trong module `JAVA_VERSION_JAVA5`, bài học này kết nối các kiến thức Java 5 còn dùng trong JDK hiện đại như concurrency, collections, executor, memory management và đo thời gian với cách đánh giá hiệu năng một dịch vụ đang vận hành. Trọng tâm là đo đúng, diễn giải đúng và chọn heap capacity theo tải thực tế.

Sau bài học, bạn có thể:

1. Phân biệt throughput, latency, concurrency và capacity.
2. Dùng định luật Little để liên hệ số request đang xử lý, throughput và latency.
3. Hiểu vì sao latency tăng nhanh khi hệ thống gần bão hòa.
4. Phân biệt heap capacity, live set, allocation rate và GC overhead.
5. Giải thích tác động của heap sizing tới throughput và latency.
6. Đặt giới hạn heap trong ngân sách memory của process/container.
7. Thiết kế load test để tìm saturation point và tail latency.
8. Xây dựng quy trình điều chỉnh heap dựa trên dữ liệu.

## 2. Định nghĩa và đơn vị đo

| Đại lượng | Câu hỏi | Đơn vị thường dùng |
| --- | --- | --- |
| Throughput | Hoàn thành bao nhiêu công việc? | request/s, operation/s, message/s |
| Latency | Một công việc mất bao lâu? | ms, µs, s |
| Concurrency | Có bao nhiêu công việc đang đồng thời được xử lý hoặc chờ? | request, task, thread |
| Heap capacity | Heap có thể mở rộng tới mức nào? | byte, MiB, GiB |
| Live set | Bao nhiêu object còn reachable và cần được giữ? | byte |
| Allocation rate | Ứng dụng tạo object nhanh đến đâu? | MiB/s, byte/s |
| GC overhead | Bao nhiêu tài nguyên/thời gian được dùng cho GC? | % CPU, pause time, collection/s |

Throughput phải được định nghĩa rõ điểm đếm. Request nhận vào, request được chấp nhận, request hoàn tất thành công và message được xử lý là các metric khác nhau. Khi so sánh hai phiên bản, dùng cùng định nghĩa và cùng cửa sổ đo.

Latency cũng cần có ranh giới rõ. End-to-end latency có thể gồm thời gian chờ queue, xử lý ứng dụng, gọi dependency, retry và serialize response. Service time chỉ là phần thời gian worker thực sự phục vụ request. Không dùng hai loại metric thay thế cho nhau.

Heap capacity là giới hạn vùng heap mà JVM được phép sử dụng. Nó không phải dung lượng RAM toàn process, cũng không phải lượng object còn sống. Để hiểu quan hệ giữa ba đại lượng, cần nhìn cả workload, queueing và GC.

## 3. Throughput và latency không phải hai tên gọi của cùng một metric

Một hệ thống có throughput cao không nhất thiết có latency thấp. Ví dụ, một batch worker có thể xử lý 50.000 record/s nhưng mỗi batch chỉ hoàn tất sau vài giây. Một API tương tác có thể chỉ xử lý 2.000 request/s nhưng giữ p99 dưới 100 ms.

Throughput đo tốc độ hoàn thành công việc trên toàn hệ thống. Latency đo thời gian một công việc đi qua hệ thống. Một metric tăng không bảo đảm metric còn lại cũng tốt hơn.

Khi tải thấp, thêm request thường làm throughput tăng mà latency chỉ thay đổi ít. Khi tài nguyên gần bão hòa, thêm tải làm queue dài hơn; throughput có thể gần như đứng yên trong khi latency tiếp tục tăng.

```mermaid
flowchart LR
    A["Tải tăng"] --> B["Tài nguyên tiến gần bão hòa"]
    B --> C["Queue tăng"]
    C --> D["Latency tăng nhanh"]
    B --> E["Throughput đạt plateau"]
    E --> F["Tải thêm không tạo thêm năng lực"]
```

Mục tiêu hiệu năng cần cân bằng: đạt throughput cần thiết trong khi giữ latency, error rate và tài nguyên trong giới hạn SLO.

## 4. Định luật Little: liên hệ concurrency, throughput và latency

Định luật Little mô tả hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống (in-flight hoặc trong queue).
- \(\lambda\): throughput trung bình, tính bằng công việc trên một đơn vị thời gian.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ: một dịch vụ hoàn thành trung bình 800 request/s và mỗi request mất trung bình 50 ms:

\[
L = 800 \times 0.05 = 40
\]

Trung bình có khoảng 40 request đang ở trong hệ thống. Nếu latency tăng lên 200 ms mà throughput vẫn 800 request/s, số request in-flight trung bình tăng lên:

\[
L = 800 \times 0.2 = 160
\]

Định luật này hữu ích để ước lượng concurrency và phát hiện queueing. Nó không nói rằng tăng thread hoặc tăng heap sẽ tự động làm latency giảm. Nếu bottleneck là database, lock hoặc CPU, tăng số request đồng thời có thể chỉ làm queue sâu hơn.

Điều kiện quan trọng là hệ thống ổn định trong khoảng đo: tốc độ đến và tốc độ rời không chênh lệch kéo dài, và các đại lượng được đo nhất quán. Khi queue tăng liên tục, hệ thống chưa ở steady state; không nên dùng phép tính này như dự báo ổn định.

## 5. Vì sao latency tăng mạnh khi gần saturation?

Một worker, CPU core, connection pool hoặc downstream service chỉ có năng lực hữu hạn. Khi mức sử dụng tiến gần 100%, các khoảng trống để hấp thụ burst và biến động giảm đi.

Ví dụ minh họa: nếu một worker có service capacity 1.000 request/s, tải 500 request/s có thể còn nhiều khoảng trống. Khi tải lên 950 request/s, chỉ một lượng nhỏ biến động service time cũng có thể tạo queue. Nếu request đến theo burst hoặc một số request chậm bất thường, các request sau phải chờ.

Các nguyên nhân thường làm tail latency tăng:

- CPU gần bão hòa khiến runnable thread phải chờ scheduler.
- Worker pool hoặc executor queue đầy.
- Lock contention làm thread chờ monitor/lock.
- Connection pool cạn, request chờ lấy connection.
- GC pause tạm dừng application thread.
- Allocation pressure làm GC chạy dày hơn.
- Downstream service tăng latency hoặc giới hạn concurrency.
- Retry làm tăng tải vào hệ thống đang quá tải.

Không nhìn CPU trung bình riêng lẻ. Một core hoặc một lock có thể bão hòa trong khi tổng CPU toàn máy còn thấp. Cần xem theo process, thread, pool và dependency.

## 6. Heap capacity, live set và allocation rate

Ba khái niệm bộ nhớ cần phân biệt:

- **Heap capacity:** lượng heap JVM đã commit hoặc có thể dùng tới giới hạn `-Xmx`.
- **Live set:** object còn reachable sau khi GC hoàn tất ở trạng thái tương ứng.
- **Allocation rate:** tốc độ ứng dụng tạo object mới.

Ví dụ một dịch vụ có heap max 4 GiB, live set sau GC khoảng 1,2 GiB và allocation rate 700 MiB/s. Heap 4 GiB không có nghĩa ứng dụng giữ 4 GiB object sống. Nó có nghĩa JVM có không gian heap tối đa tới mức đó theo cấu hình.

Allocation rate cao không nhất thiết là memory leak. Ứng dụng có thể tạo nhiều object ngắn hạn và GC thu hồi hiệu quả. Ngược lại, live set tăng qua các chu kỳ GC tương đương có thể cho thấy cache, session hoặc object graph đang được giữ lâu hơn dự kiến.

Một heap có khoảng trống lớn vẫn có thể có latency cao vì CPU, I/O hoặc lock. Một heap gần đầy trước GC có thể là hành vi bình thường; cần xem mức sử dụng sau GC và xu hướng.

## 7. Heap capacity ảnh hưởng GC như thế nào?

Heap nhỏ hơn có thể khiến vùng cấp phát nhanh đầy và kích hoạt collection thường xuyên hơn. Tần suất GC tăng có thể làm tăng CPU overhead, pause time hoặc hoạt động concurrent tùy collector và workload.

Tăng heap có thể:

- Tạo thêm khoảng trống giữa các lần collection.
- Giảm tần suất một số loại GC.
- Cho phép giữ live set lớn hơn hoặc cache lớn hơn.
- Làm giảm áp lực allocation trong một số workload.

Nhưng tăng heap không miễn phí:

- Process cần ngân sách RAM lớn hơn.
- Heap lớn có thể làm một số chu kỳ collection mất nhiều công hơn.
- Live set lớn vẫn phải được scan, mark, relocate hoặc xử lý theo collector.
- Có thể giảm số instance chạy đồng thời trên một node.
- Trong container, heap quá lớn có thể khiến process bị OOM kill do native memory không còn đủ chỗ.

Không có quy tắc “heap càng lớn càng nhanh”. Cần quan sát collector đang dùng, live set, allocation rate, pause/CPU và memory limit.

## 8. GC pause và concurrent work tác động khác nhau

Garbage collector có thể thực hiện một số công việc khi application thread dừng (stop-the-world) và một số công việc đồng thời với ứng dụng. Chi tiết phụ thuộc collector, JDK, cấu hình và trạng thái heap.

Hai loại chi phí thường được theo dõi:

- **Pause time:** thời gian application thread bị dừng cho một phase GC.
- **Concurrent GC CPU:** CPU mà collector sử dụng song song với application thread.

Một collector có pause ngắn vẫn có thể tiêu tốn đáng kể CPU concurrent, khiến throughput ứng dụng giảm. Một collector ưu tiên throughput có thể chấp nhận pause dài hơn trong một số workload.

Ví dụ, collector concurrent có thể giảm pause nhưng dùng thêm CPU để mark/relocate object. Nếu CPU quota đã gần cạn, công việc GC cạnh tranh với application thread và throughput có thể giảm. Ngược lại, collector dừng ứng dụng lâu có thể gây tail latency dù tổng CPU overhead thấp hơn.

Vì vậy, xem cả GC pause distribution, CPU utilization, allocation rate và application throughput. Không chỉ tối ưu một con số pause time.

## 9. Chọn heap theo ngân sách process/container

`-Xms` đặt heap ban đầu và `-Xmx` đặt giới hạn heap tối đa. Trong production, `-Xmx` phải nằm trong ngân sách memory của toàn process và container.

Ngân sách còn phải dành cho:

- Metaspace và class metadata.
- JIT code cache.
- Thread stacks.
- Direct/mapped buffers.
- Native libraries và JNI allocation.
- GC data structures và native memory.
- Agent, profiler và thư viện runtime.
- Phần dự phòng cho biến động tải và cấp phát ngoài heap.

Ví dụ container có memory limit 4 GiB không nên mặc định đặt `-Xmx4g`. Heap không phải toàn bộ process memory; nếu heap chạm sát giới hạn container, phần native có thể khiến process bị kernel/container runtime kết thúc.

```mermaid
flowchart TB
    A["Container memory limit"] --> B["Heap: -Xmx"]
    A --> C["Metaspace + code cache"]
    A --> D["Thread stacks"]
    A --> E["Direct/native buffers"]
    A --> F["JNI, agents, runtime native"]
    A --> G["Safety headroom"]
```

Tỷ lệ dành cho heap phụ thuộc ứng dụng và JVM. Đo RSS/container memory cùng heap metrics trong tải đại diện; không lấy một phần trăm cố định làm chuẩn cho mọi dịch vụ.

## 10. Xác định live set và khoảng trống cần thiết

Heap phải chứa live set và cung cấp khoảng trống để ứng dụng tiếp tục cấp phát trước khi GC hoàn tất. Khoảng trống cần thiết phụ thuộc allocation rate, thời gian giữa các lần collection, collector và mục tiêu latency.

Nếu allocation rate là 500 MiB/s và một phase cần khoảng 2 giây trước khi vùng nhớ được thu hồi đủ để cấp phát tiếp, lượng allocation phát sinh trong khoảng đó có thể lên tới khoảng 1 GiB. Đây chỉ là mô hình trực giác; collector có thể thu hồi theo vùng, theo phase hoặc concurrent, nên không dùng phép nhân đơn giản để sizing production.

Cần quan sát:

- Live set sau GC qua nhiều chu kỳ.
- Allocation rate theo thời gian và theo request.
- Heap occupancy trước/sau GC.
- GC cycle duration, pause và concurrent CPU.
- Tải burst và thời gian peak.
- Tốc độ tăng cache/session/object retained.

Nếu live set đã chiếm phần lớn heap, tăng heap có thể là giải pháp ngắn hạn để tạo headroom, nhưng cần điều tra object retention. Nếu live set nhỏ nhưng allocation rate rất cao, tối ưu object churn hoặc cấu trúc dữ liệu có thể hiệu quả hơn tăng heap.

## 11. Quan hệ giữa heap và throughput

Heap có thể ảnh hưởng throughput thông qua GC và allocation. Nhưng throughput còn bị giới hạn bởi CPU, I/O, lock, executor, connection pool và dependency.

Một số tình huống:

| Quan sát | Tác động có thể có | Hướng kiểm tra |
| --- | --- | --- |
| Heap quá nhỏ, GC dày | CPU dành nhiều cho GC, throughput giảm | Live set, allocation rate, GC log/JFR |
| Heap vừa đủ, allocation được thu hồi tốt | Throughput ổn định | Theo dõi baseline và burst |
| Heap quá lớn, live set lớn | GC cần xử lý nhiều dữ liệu sống | Collector, pause, concurrent CPU |
| Heap ổn định nhưng CPU 100% | CPU là bottleneck | JFR, hot methods, thread CPU |
| Heap thấp nhưng throughput thấp | Bottleneck có thể ở I/O/lock/dependency | Queue, pool wait, tracing |

Không dùng heap occupancy thấp để kết luận ứng dụng đã tối ưu. Cũng không tăng `-Xmx` chỉ vì throughput thấp nếu GC không phải bottleneck.

## 12. Quan hệ giữa heap và tail latency

Latency trung bình có thể che giấu pause hoặc queueing ảnh hưởng một phần request. Hãy xem p50, p95, p99 và khi cần p99.9.

Một stop-the-world pause có thể làm nhiều request đang chờ cùng lúc. Request có thể bị chậm thêm gần bằng pause duration, nhưng tác động thực tế còn phụ thuộc arrival pattern, queue, timeout và retry.

Với collector concurrent, pause có thể thấp hơn nhưng CPU cạnh tranh hoặc allocation stall vẫn có thể làm latency tăng. Khi heap quá sát giới hạn, allocation có thể phải chờ collector tạo đủ vùng trống.

Để phân tích tail latency, đối chiếu cùng timeline:

- Request latency histogram.
- GC pause events.
- Allocation rate và heap occupancy.
- CPU throttling hoặc CPU saturation.
- Executor/connection queue depth.
- Downstream latency và retry count.

Không quy mọi spike latency cho GC chỉ vì timestamp gần nhau. Cần tương quan nhiều mẫu và xác minh bằng trace hoặc JFR.

## 13. Queueing và backpressure trong ứng dụng Java

Một hệ thống có thể tiếp tục nhận request khi worker đã bận, khiến queue tăng. Queue lớn giữ nhiều object request và context, làm heap pressure tăng thêm. Đây là vòng lặp có thể khuếch đại quá tải:

1. Tải đến vượt tốc độ xử lý.
2. Queue tăng và giữ thêm object.
3. Live set/heap usage tăng.
4. GC và memory pressure tăng.
5. Worker xử lý chậm hơn.
6. Queue tiếp tục tăng và latency kéo dài.

Backpressure giới hạn lượng công việc được nhận hoặc giữ trong queue. Dùng bounded queue, admission control, rate limit và timeout để tránh hệ thống tích lũy lượng request không thể xử lý.

Trong Java, cần cấu hình queue của executor và connection pool theo capacity thực tế. Một queue vô hạn có thể làm lỗi quá tải chuyển thành heap exhaustion thay vì từ chối sớm.

## 14. Concurrency cao không đồng nghĩa throughput cao

Tăng số worker có thể cải thiện throughput khi tài nguyên còn dư và công việc có thể chạy song song. Nhưng nếu CPU hoặc dependency đã bão hòa, tăng concurrency thường làm tăng context switching, lock contention, queueing và memory footprint.

Mỗi thread có stack; mỗi task có thể giữ request object, buffer và context. Concurrency cao vì vậy cũng làm tăng native memory và heap live set.

Dùng Little's Law để ước lượng in-flight request ở throughput/latency mục tiêu. Sau đó đo thread pool, connection pool, queue depth và memory per request. Đừng đặt số worker chỉ theo số CPU hoặc một công thức chung mà không benchmark workload.

## 15. Thiết kế load test để tìm capacity

Load test cần xác định mức tải hệ thống đáp ứng SLO, không chỉ mức tải tối đa trong một thời điểm.

Một quy trình:

1. Xác định request mix và dữ liệu gần với production.
2. Đặt SLO cho throughput, p95/p99 latency và error rate.
3. Warm up ứng dụng để class loading/JIT đạt trạng thái phù hợp.
4. Tăng offered load theo các bậc có thời gian ổn định.
5. Ghi throughput hoàn tất, latency histogram, queue depth và error rate.
6. Thu heap/live set, allocation rate, GC pause/CPU và process memory.
7. Xác định điểm latency/error tăng nhanh hoặc throughput plateau.
8. Lặp lại sau khi thay đổi một biến cấu hình.

Đo cả tải ổn định và burst. Thử nghiệm cần có thời gian đủ dài để thấy GC cycle và hành vi cache. Ghi lại JDK, collector, flags, CPU quota, memory limit và phiên bản ứng dụng.

Không chạy load test trên production nếu chưa có kế hoạch và kiểm soát tác động. Dùng môi trường staging có cấu hình tương đương hoặc thử nghiệm production có giới hạn được phê duyệt.

## 16. Open-loop và closed-loop load generation

Trong closed-loop test, client gửi request mới sau khi request trước hoàn tất. Khi server chậm, tốc độ gửi tự giảm; mô hình này có thể che khuất saturation và coordinated omission.

Trong open-loop test, load generator phát request theo tốc độ mục tiêu độc lập với response time. Mô hình này giúp đo hệ thống dưới offered load xác định, nhưng phải giới hạn queue và xử lý trường hợp generator không theo kịp.

Cần chọn mô hình theo traffic thực tế. API client đồng thời có thể gần closed-loop; event ingestion hoặc traffic đến theo lịch có thể gần open-loop.

Khi dùng công cụ load test, kiểm tra cách nó ghi nhận latency, timeout và request bị bỏ lỡ. Không so sánh kết quả từ hai generator nếu semantics đo khác nhau.

## 17. Đo latency đúng cách

Để đánh giá latency, nên dùng histogram hoặc distribution có thể tính percentile. Average không mô tả tốt tail latency khi phân phối lệch hoặc có outlier.

Các metric nên tách:

- Queue wait time.
- Application service time.
- Dependency time.
- End-to-end latency.
- Timeout/error rate.
- GC pause và allocation stall nếu có thể quan sát.

Đồng bộ timeline giữa application metrics, GC logs/JFR và load generator. Nếu dùng histogram phân tán, merge bucket đúng cách; không lấy trung bình p99 của từng instance để tạo p99 tổng.

Đối với phép đo trong code, dùng `System.nanoTime()` để lấy duration. Đối với timestamp trong log và trace, dùng wall-clock timestamp. Hai loại thời gian có mục đích khác nhau.

## 18. Chọn collector theo mục tiêu workload

Các collector hiện đại có trade-off khác nhau giữa throughput, pause time, CPU overhead và footprint. G1, ZGC, Shenandoah và Parallel GC là những lựa chọn có thể gặp trong JDK hiện đại tùy vendor/build/platform; khả năng và mức hỗ trợ cụ thể cần xác minh trên runtime triển khai.

Không có collector tốt nhất cho mọi workload:

- Workload ưu tiên throughput có thể phù hợp collector tối ưu năng lực xử lý tổng thể.
- Workload yêu cầu latency thấp có thể đánh giá collector concurrent/low-pause.
- Workload có heap nhỏ hoặc môi trường hạn chế cần xem footprint và CPU overhead.
- Workload có live set lớn cần kiểm tra khả năng duy trì headroom và tốc độ thu hồi.

Chọn collector bằng benchmark/load test đại diện. Không dựa vào tên collector hoặc một bài benchmark công khai để dự đoán production. Tránh dùng collector đã bị loại bỏ hoặc cấu hình GC legacy trong hướng dẫn cho hệ thống mới.

## 19. Heap sizing với container và JVM ergonomics

Các JDK hiện đại có thể nhận diện container resource limit trên những nền tảng được hỗ trợ và điều chỉnh ergonomics theo giới hạn CPU/memory. Tuy nhiên, cách nhận diện và tỷ lệ heap mặc định phụ thuộc JDK, vendor, flags và container runtime.

Khi triển khai:

- Xác minh JVM thực sự nhìn thấy memory limit của container.
- Ghi lại giá trị heap max hiệu lực, không chỉ nhìn manifest.
- Dành chỗ cho native memory, thread stack, direct buffer và agent.
- Kiểm tra RSS/working set cùng heap committed/used.
- Thử dưới giới hạn memory thực tế và tải peak.
- Không để tổng process memory vượt limit trong tình huống burst hoặc GC.

Có thể dùng `-Xms` và `-Xmx` để kiểm soát heap. Việc đặt chúng bằng nhau có thể giảm biến động resize trong một số môi trường nhưng cũng cam kết heap lớn ngay từ đầu; quyết định này phải dựa trên startup behavior, memory budget và policy của runtime.

## 20. Ví dụ phân tích một dịch vụ

Giả sử một API có các metric trong một giai đoạn tải ổn định:

| Metric | Baseline | Sau khi tăng offered load |
| --- | ---: | ---: |
| Throughput hoàn tất | 1.000 req/s | 1.050 req/s |
| p50 latency | 20 ms | 24 ms |
| p99 latency | 80 ms | 420 ms |
| Heap used sau GC | 1,1 GiB | 1,2 GiB |
| Allocation rate | 350 MiB/s | 520 MiB/s |
| Executor queue | 10 | 900 |
| CPU utilization | 55% | 96% |

Diễn giải:

- Offered load tăng nhưng throughput chỉ tăng 5%, cho thấy hệ thống gần plateau.
- p99 tăng mạnh trong khi p50 chỉ tăng nhẹ, biểu thị tail latency/queueing nghiêm trọng.
- Heap used sau GC chỉ tăng nhẹ; dữ liệu hiện có chưa chứng minh heap capacity là bottleneck chính.
- Allocation rate và executor queue tăng, có thể làm GC và latency xấu thêm.
- CPU gần bão hòa, cần kiểm tra hot path, concurrency và downstream.

Không nên lập tức tăng `-Xmx`. Hãy xác định CPU bottleneck và queue behavior trước; đồng thời kiểm tra GC có chiếm CPU đáng kể hay không.

## 21. Quy trình điều chỉnh heap có kiểm soát

Khi nghi heap sizing ảnh hưởng hiệu năng:

1. Thu baseline ở tải đại diện: throughput, p50/p95/p99, errors, heap, live set, allocation và GC.
2. Xác định bottleneck hiện tại: CPU, GC, queue, lock, I/O hay downstream.
3. Nếu heap pressure rõ ràng, chọn một thay đổi nhỏ về `-Xmx` hoặc `-Xms`.
4. Chạy lại cùng workload, cùng thời gian và cùng giới hạn container.
5. So sánh throughput, latency distribution, GC CPU/pause và process memory.
6. Kiểm tra không làm giảm headroom cho native memory hoặc số instance.
7. Giữ cấu hình chỉ khi cải thiện SLO và không tạo regression ở tải peak.

Mỗi lần chỉ thay đổi một biến quan trọng. Nếu cùng lúc đổi collector, heap, thread pool và request queue, sẽ khó biết thay đổi nào tạo kết quả.

Heap tuning không sửa memory leak, queue vô hạn hoặc allocation churn không cần thiết. Cần sửa nguyên nhân ở code hoặc policy khi dữ liệu chỉ ra vấn đề đó.

## 22. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ tối ưu throughput | Tail latency có thể vượt SLO | Theo dõi throughput cùng p95/p99 và errors |
| Coi latency thấp ở tải thấp là capacity tốt | Chưa thử saturation | Tăng offered load có kiểm soát |
| Tăng `-Xmx` mỗi khi request chậm | Bottleneck có thể là CPU, queue hoặc I/O | Xác định nguyên nhân bằng metrics/JFR |
| Đặt `-Xmx` bằng container memory limit | Không còn chỗ cho native memory | Dành ngân sách cho toàn process và headroom |
| Coi heap used là live set | Có thể chứa object chưa GC | Xem usage sau collection và heap analysis |
| Bỏ qua allocation rate | GC pressure có thể cao dù live set nhỏ | Theo dõi allocation bytes/s |
| Tăng thread pool để tăng throughput | Có thể tăng queue, stack và contention | Đo saturation và giới hạn concurrency |
| Dùng queue vô hạn | Giữ request object cho tới heap exhaustion | Bounded queue, backpressure và admission control |
| Chỉ xem average latency | Che giấu tail latency | Histogram và percentile |
| Cộng percentile giữa các instance | Không tạo percentile tổng hợp hợp lệ | Merge histogram/bucket |
| Chọn GC theo benchmark không tương đồng | Workload và runtime khác nhau | Load test với dữ liệu production-like |
| Chỉ xem heap mà bỏ RSS | Bỏ qua native/direct memory | Theo dõi process/container memory |
| Thay nhiều flags cùng lúc | Không quy được nguyên nhân | Thay một biến, đo lại |

## 23. Bài tập tự đánh giá

### Bài 1. Throughput và latency

Throughput tăng có bảo đảm latency giảm không?

**Đáp án:** Không. Throughput đo tốc độ hoàn tất toàn hệ thống; latency đo thời gian một request. Gần saturation, throughput có thể đứng trong khi latency tăng.

### Bài 2. Little's Law

Dịch vụ xử lý 500 request/s với latency trung bình 100 ms. Số request in-flight trung bình xấp xỉ bao nhiêu?

**Đáp án:** \(L = 500 \times 0,1 = 50\) request.

### Bài 3. Heap capacity và live set

Heap max 4 GiB, live set sau GC 1 GiB có nghĩa ứng dụng đang giữ 4 GiB object không?

**Đáp án:** Không. Heap max là giới hạn, live set là object còn reachable. Phần còn lại là headroom hoặc vùng chưa sử dụng theo trạng thái heap.

### Bài 4. Allocation rate

Allocation rate cao nhưng live set ổn định có luôn là leak không?

**Đáp án:** Không. Có thể ứng dụng tạo nhiều object ngắn hạn và GC thu hồi chúng. Cần xem GC overhead và allocation profile.

### Bài 5. Container sizing

Container limit là 2 GiB. Có nên đặt `-Xmx2g` không?

**Đáp án:** Không nên mặc định. Cần chừa ngân sách cho Metaspace, thread stack, direct/native memory, agent và headroom.

### Bài 6. Tail latency

p50 ổn định nhưng p99 tăng mạnh khi tải tăng gợi ý điều gì?

**Đáp án:** Một phần request đang chịu queueing, contention, GC hoặc dependency chậm. Cần phân rã latency và đối chiếu queue/GC/CPU.

### Bài 7. GC và throughput

Một collector giảm pause nhưng dùng thêm CPU concurrent có thể ảnh hưởng throughput không?

**Đáp án:** Có. CPU dành cho GC cạnh tranh với application thread, đặc biệt khi CPU quota hoặc core đã bão hòa.

### Bài 8. Load test

Vì sao cần open-loop load test trong một số hệ thống?

**Đáp án:** Nó duy trì offered load độc lập với response time, giúp bộc lộ queueing và saturation mà closed-loop có thể che giấu.

## 24. Checklist production và capacity planning

1. Định nghĩa throughput theo request/message hoàn tất, không nhầm với request nhận vào.
2. Đo end-to-end latency và service time riêng.
3. Lưu histogram để theo dõi p50, p95, p99 và error rate.
4. Dùng Little's Law với dữ liệu steady-state và cùng đơn vị.
5. Theo dõi in-flight request, queue depth và concurrency.
6. Theo dõi heap used, committed, max và live set sau GC.
7. Đo allocation rate và GC CPU/pause.
8. Theo dõi process RSS/container working set cùng heap metrics.
9. Dành ngân sách cho Metaspace, code cache, stacks, direct/native memory và headroom.
10. Dùng bounded executor queue, backpressure và admission control.
11. Thử tải ổn định, burst và saturation bằng request mix đại diện.
12. Chọn open-loop/closed-loop theo traffic model và hiểu coordinated omission.
13. Xác minh CPU/memory limit mà JVM nhận diện trong container.
14. Chọn collector theo workload, JDK và mục tiêu SLO.
15. Chỉ thay đổi một biến tuning quan trọng trong mỗi thử nghiệm.
16. So sánh kết quả với cùng JDK, flags, dữ liệu và thời gian đo.
17. Dùng JFR/GC logs/metrics để xác định nguyên nhân trước khi tăng heap.
18. Có ngưỡng từ chối tải hoặc giảm admission trước khi queue và heap cạn.
19. Ghi lại baseline, cấu hình, kết quả và quyết định rollback.
20. Kiểm tra lại ở tải peak và sau thời gian chạy dài.

## 25. Tài liệu tham khảo

- [Java SE 26 API — MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): số liệu heap và non-heap.
- [Java SE 26 API — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): used, committed, max và init.
- [Java SE 26 API — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): số liệu collection và memory pool.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/): quan sát allocation, GC, thread và sự kiện runtime.
- [Java SE 26 G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html): hành vi và lựa chọn tuning G1.
- [OpenJDK JMH](https://github.com/openjdk/jmh): microbenchmark JVM có warmup và measurement.
- [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/): tác động của tail latency trong hệ thống phân tán.
- [Little's Law](https://en.wikipedia.org/wiki/Little%27s_law): quan hệ giữa số công việc trong hệ thống, throughput và thời gian lưu lại.

**Ghi nhớ:** Throughput cho biết hệ thống hoàn tất bao nhiêu việc; latency cho biết mỗi việc phải chờ bao lâu; heap capacity quyết định không gian cấp phát nhưng không đại diện live set hay toàn bộ RAM process. Khi tải gần saturation, queue và tail latency tăng nhanh. Hãy sizing heap trong ngân sách container, đo allocation/GC cùng throughput và latency, rồi thay đổi cấu hình bằng load test có kiểm soát.
