# CPU, bộ nhớ, garbage collection và goroutine của tiến trình Jaeger

Jaeger v2 được xây dựng trên nền OpenTelemetry Collector và chạy bằng Go. Vì vậy, khi giám sát tiến trình Jaeger, cần theo dõi đồng thời tài nguyên ở cấp container/host và hoạt động của Go runtime. CPU tăng có thể đến từ ingest, batch, serialization, storage exporter hoặc garbage collection. Bộ nhớ tăng có thể do lượng span đang chờ xử lý, queue, cache, batch lớn hoặc heap giữ lại sau khi workload giảm. Số goroutine cao có thể phản ánh concurrency bình thường, nhưng xu hướng tăng liên tục cũng có thể báo hiệu tác vụ bị kẹt hoặc rò rỉ tài nguyên.

Các chỉ số này cần được đọc cùng lưu lượng trace, số span, queue utilization, exporter latency, storage latency và trạng thái Pod. Một con số CPU hoặc heap đơn lẻ hiếm khi đủ để kết luận nguyên nhân. Hãy so sánh theo thời gian, theo vai trò tiến trình và theo tải thực tế.

## Jaeger v2 và Go runtime

Jaeger v2 dùng một binary có thể chạy các thành phần như OTLP receiver, processors, storage exporter, Query Extension và các extension khác. Tùy cách triển khai, một tiến trình có thể đảm nhiệm nhiều vai trò hoặc các vai trò được tách thành deployment riêng.

Các thành phần trong cùng tiến trình dùng chung CPU, heap, garbage collector và goroutine scheduler. Ví dụ, một đợt ingest lớn có thể làm tăng heap và GC, đồng thời khiến Query Service trong cùng tiến trình phản hồi chậm hơn. Khi cần cô lập tài nguyên, có thể tách ingest và query thành các deployment riêng với cấu hình và giới hạn CPU/memory phù hợp.

~~~mermaid
flowchart TD
    A["OTLP receiver"] --> B["Processors / batch / queue"]
    B --> C["Storage exporter"]
    C --> D[("Trace storage")]
    E["Jaeger Query Extension"] --> D
    F["Go runtime"] --> G["CPU scheduler"]
    F --> H["Heap và garbage collector"]
    F --> I["Goroutines"]
    G -. "thực thi receiver, processor, exporter, query" .-> A
    H -. "cấp phát và thu hồi object" .-> B
    I -. "concurrency và I/O" .-> C
~~~

Go runtime quản lý:

- **CPU scheduling**: phân phối goroutine lên các OS thread và CPU được phép sử dụng.
- **Heap**: vùng bộ nhớ chứa các object được cấp phát động.
- **Garbage collection (GC)**: tìm và thu hồi object không còn được tham chiếu.
- **Goroutines**: các đơn vị thực thi nhẹ của Go, thường dùng cho request, worker, background task và I/O.
- **Stacks**: mỗi goroutine có stack riêng, có thể tăng/giảm theo nhu cầu.

Ngoài heap, tiến trình còn dùng stack, metadata runtime, buffer, memory mapping, thư viện native và các vùng bộ nhớ khác. Do đó, heap không bằng RSS và RSS không bằng giới hạn memory của container.

## Đo CPU ở cấp container và tiến trình

CPU usage cho biết thời gian xử lý mà tiến trình hoặc container tiêu thụ. Trong Kubernetes, có thể quan sát CPU usage qua metrics của container, dashboard cluster hoặc cgroup. Cần so sánh với CPU request/limit và số core được cấp.

Một số cách diễn giải:

| Quan sát | Ý nghĩa có thể có | Cần đối chiếu |
| --- | --- | --- |
| CPU tăng cùng span/giây | Tải ingest tăng | Receiver rate, batch size, exporter throughput |
| CPU cao nhưng span/giây ổn định | Chi phí xử lý mỗi span tăng | Attributes, serialization, sampling, GC |
| CPU chạm limit và throttling tăng | Container bị giới hạn CPU | CPU limit, throttled time, latency |
| CPU tăng cùng GC cycles | GC tiêu thụ một phần CPU | Heap allocation rate, GC pause/CPU |
| CPU thấp nhưng queue lag tăng | Có thể bị chặn bởi I/O hoặc backend | Exporter latency, network, storage rejection |
| CPU tăng chủ yếu ở Query | Truy vấn nặng hoặc backend phản hồi chậm làm tăng concurrency | Query rate, query latency, storage metrics |

Không nên chỉ nhìn phần trăm CPU của host. Trong container, 100% CPU có thể biểu thị một core được dùng hết; cách hiển thị phần trăm giữa các hệ thống dashboard có thể khác nhau. Hãy xác nhận đơn vị và cách chuẩn hóa theo CPU limit.

### CPU throttling

Khi container chạm CPU limit, cgroup có thể throttle tiến trình trong một phần thời gian của chu kỳ quota. CPU usage trung bình đôi khi không thể hiện đầy đủ việc tiến trình bị trì hoãn do throttling. Hãy xem thêm throttled periods, throttled seconds và latency.

Nếu Jaeger bị throttle:

1. So sánh CPU usage với CPU limit.
2. Kiểm tra throttled time và request latency.
3. Xác định thành phần nào đang tạo tải: ingest, query, exporter hoặc GC.
4. Thử tăng CPU limit trong staging hoặc tách role để đo tác động.
5. Kiểm tra throughput và latency sau thay đổi.

Tăng CPU limit không giải quyết được backend chậm, lock contention hoặc queue bị nghẽn. Cần xác định nơi tiêu thụ CPU trước khi thay đổi resource.

## Đo bộ nhớ: heap, RSS và memory limit

Khi điều tra memory, cần phân biệt các lớp:

| Chỉ số | Diễn giải |
| --- | --- |
| Heap allocated / heap alloc | Bộ nhớ heap hiện được các object cấp phát sử dụng |
| Heap in-use | Các span heap mà runtime xem là đang được sử dụng |
| Heap sys / heap reserved | Bộ nhớ heap runtime đã lấy từ hệ điều hành |
| Stack in-use | Bộ nhớ stack đang được goroutine sử dụng |
| RSS / working set | Bộ nhớ resident của tiến trình/container trong RAM |
| Container memory usage | Bộ nhớ container đang tính theo cgroup/runtime |
| Container memory limit | Giới hạn cứng mà cgroup/container runtime áp dụng |

Heap có thể giảm sau GC nhưng RSS không giảm ngay vì Go runtime có thể giữ lại vùng nhớ để tái sử dụng. Đây không tự động là memory leak. Ngược lại, RSS tăng trong khi heap ổn định có thể đến từ stack, native allocation, mmap hoặc các vùng không được phản ánh trong heap metric.

### Đọc xu hướng thay vì một mẫu đơn

Hãy xem heap sau các chu kỳ GC và so sánh qua nhiều giai đoạn tải:

- Heap tăng khi traffic tăng rồi ổn định: có thể là hành vi bình thường.
- Heap sau GC tăng liên tục dù traffic ổn định: có thể có object còn được giữ tham chiếu, cache không giới hạn hoặc backlog.
- Heap dao động lớn cùng GC thường xuyên: allocation rate cao hoặc batch/queue thay đổi mạnh.
- RSS tăng nhưng heap sau GC ổn định: kiểm tra stack, native memory, mmap và runtime memory retention.
- RSS tiến sát container limit: nguy cơ OOMKill, kể cả khi heap chưa chạm giới hạn.

Trong Jaeger, các nguồn memory phổ biến gồm:

- Span đang nằm trong receiver, batch processor hoặc exporter queue.
- Queue tăng khi storage backend chậm.
- Batch lớn hoặc payload span có nhiều attributes/events.
- Cache và index metadata trong backend client.
- Query đồng thời nhiều trace hoặc time range rộng.
- Goroutine bị kẹt giữ tham chiếu đến request, batch hoặc buffer.
- Object được giữ bởi cấu trúc dữ liệu, metric labels hoặc cache có cardinality cao.

## Garbage collection trong Go

Go sử dụng garbage collector đồng thời (concurrent) để thu hồi object không còn được tham chiếu. GC giúp quản lý heap tự động, nhưng vẫn tiêu thụ CPU và có thể tạo các khoảng pause ngắn. Tần suất và công việc GC phụ thuộc allocation rate, heap size, mục tiêu GC và memory limit.

Các khái niệm cần theo dõi:

- **Allocation rate**: tốc độ cấp phát object mới, thường biểu diễn byte/giây.
- **Heap live**: lượng object còn sống sau khi GC hoàn tất.
- **GC cycle count**: số chu kỳ GC đã chạy.
- **GC pause**: thời gian runtime tạm dừng một số hoạt động để thực hiện công việc GC.
- **GC CPU cost**: lượng CPU runtime tiêu thụ cho GC.

GC pause thấp không có nghĩa GC miễn phí. GC chạy đồng thời vẫn dùng CPU và có thể làm giảm năng lực xử lý request khi allocation rate cao.

### Dấu hiệu GC gây áp lực

| Dấu hiệu | Cách diễn giải |
| --- | --- |
| GC cycle tăng nhanh | Heap được cấp phát nhanh hoặc mục tiêu heap nhỏ |
| Allocation rate cao | Nhiều object/buffer được tạo trong mỗi request hoặc batch |
| Heap live sau GC tăng | Nhiều object còn được giữ tham chiếu |
| GC CPU tăng, throughput không tăng | Runtime dành nhiều CPU cho thu hồi bộ nhớ |
| Pause tăng cùng latency | GC hoặc memory pressure có thể góp phần vào latency |
| Heap thấp nhưng RSS cao | Cần kiểm tra memory ngoài heap và runtime retention |

Không kết luận GC là nguyên nhân duy nhất chỉ từ việc GC count cao. Hãy đối chiếu CPU profile, allocation profile, heap profile, request rate và storage latency.

## Điều chỉnh GOGC và GOMEMLIMIT

Go cung cấp các biến môi trường để điều chỉnh hành vi GC và memory limit:

- **GOGC** điều chỉnh mục tiêu tăng trưởng heap giữa các chu kỳ GC. Giá trị thấp thường khiến GC chạy thường xuyên hơn và giảm heap growth; giá trị cao thường giảm tần suất GC nhưng cho phép heap tăng lớn hơn.
- **GOMEMLIMIT** đặt soft memory limit cho phần bộ nhớ runtime Go quản lý. Runtime có thể tăng cường GC để cố gắng nằm trong giới hạn.

Ví dụ đặt biến môi trường:

~~~yaml
env:
  - name: GOGC
    value: "100"
  - name: GOMEMLIMIT
    value: "1800MiB"
~~~

Đây là ví dụ cú pháp Kubernetes Pod env, không phải giá trị khuyến nghị cho mọi Jaeger deployment. Chọn giá trị dựa trên memory limit thực tế, RSS baseline, heap profile và tải cao điểm.

### GOMEMLIMIT không phải container memory limit

GOMEMLIMIT là soft limit dành cho Go runtime, không phải giới hạn cứng của cgroup. Tiến trình vẫn có thể vượt container memory limit do stack, native memory, mmap, runtime overhead hoặc các thành phần ngoài phạm vi quản lý của Go heap. Nếu đặt GOMEMLIMIT bằng toàn bộ container limit, tiến trình có thể không còn đủ headroom cho các vùng memory khác.

Một điểm bắt đầu thận trọng là đặt GOMEMLIMIT thấp hơn giới hạn container và chừa headroom cho stack, buffers, runtime metadata và biến động tải. Tỷ lệ cụ thể cần được đo trong môi trường thực tế, không dùng một phần trăm cố định như quy tắc tuyệt đối.

### Khi nào điều chỉnh GOGC?

Nếu allocation rate cao và GC tiêu thụ nhiều CPU, tăng GOGC có thể giảm tần suất GC nhưng sẽ tăng lượng heap runtime cho phép giữ. Chỉ thử khi container còn headroom memory.

Nếu heap tăng sát giới hạn và OOM risk cao, giảm GOGC có thể khiến GC chạy sớm hơn, nhưng sẽ tăng CPU cost. Hãy kiểm tra liệu memory đang bị giữ bởi object sống hay queue trước khi giảm GOGC; GC không thể thu hồi object còn được tham chiếu.

Không thay đổi GOGC và GOMEMLIMIT cùng lúc trong một lần thử nếu cần xác định tác động. Thay một biến, đo throughput/latency/heap/GC, rồi mới quyết định bước tiếp theo.

## Goroutine: concurrency của tiến trình

Goroutine là đơn vị thực thi nhẹ do Go runtime quản lý. Jaeger và OpenTelemetry Collector dùng goroutine cho nhận request, xử lý batch, gửi dữ liệu, retry, truy vấn backend, background maintenance và nhiều tác vụ khác.

Số goroutine cao không nhất thiết là lỗi. Một tiến trình nhận nhiều kết nối đồng thời có thể cần nhiều goroutine. Điều quan trọng là xu hướng, mức ổn định sau khi tải giảm và trạng thái stack của các goroutine.

### Các mẫu bất thường

- Goroutine tăng liên tục theo thời gian dù request rate không tăng.
- Số goroutine không giảm sau khi burst traffic kết thúc.
- Nhiều goroutine chờ cùng một channel, mutex hoặc network operation.
- Goroutine bị giữ lâu trong retry hoặc exporter call.
- Goroutine tăng đồng thời với heap và RSS.

Nguyên nhân có thể gồm:

- Consumer/worker không kết thúc khi request hoặc context bị hủy.
- Backend chậm khiến nhiều tác vụ chờ I/O.
- Queue không giới hạn hoặc concurrency quá cao.
- Retry không có timeout/backoff phù hợp.
- Deadlock hoặc lock contention.
- Goroutine leak do code extension/custom processor.

### Số lượng goroutine cần được đọc cùng stack

Metric goroutine count cho biết tổng số goroutine, nhưng không cho biết chúng đang làm gì. Khi số lượng tăng bất thường, lấy goroutine profile để nhóm theo stack trace. Nếu hàng nghìn goroutine cùng chờ ở một hàm network read, có thể backend hoặc connection pool đang bị nghẽn. Nếu nhiều goroutine chờ cùng channel/mutex, cần kiểm tra đồng bộ và back-pressure.

Không dùng một ngưỡng goroutine chung cho mọi deployment. Baseline phụ thuộc số kết nối, ingest rate, query concurrency, batch size và component được bật.

## Metrics nội bộ và endpoint quan sát

Jaeger v2 dựa trên OpenTelemetry Collector nên có thể expose telemetry nội bộ của tiến trình qua metrics reader/exporter được cấu hình. Các metric và tên cụ thể phụ thuộc Jaeger version, Collector version, telemetry configuration và distribution.

Khi thiết kế dashboard, tìm các nhóm tín hiệu sau:

| Nhóm | Tín hiệu cần có | Câu hỏi trả lời |
| --- | --- | --- |
| Process | CPU, RSS/working set, uptime, restart | Tiến trình có bị quá tải hoặc khởi động lại? |
| Go runtime | Heap, allocation, GC count/pause/CPU, goroutine count | Runtime đang chịu áp lực ở đâu? |
| Pipeline | Accepted/refused spans, batch size, queue size, dropped items | Dữ liệu đang bị giữ hoặc loại ở chặng nào? |
| Exporter | Send latency, failures, retries | Backend có làm pipeline chậm lại? |
| Query | Request rate, latency, errors | Truy vấn có cạnh tranh tài nguyên với ingest? |
| Container | CPU throttling, memory limit, OOMKilled | Kubernetes/cgroup có giới hạn tiến trình? |

Tên metric Go runtime có thể khác giữa các bản build. Một số distribution xuất metric theo dạng OpenTelemetry semantic conventions, bản khác có prefix riêng hoặc chỉ bật một tập metric mặc định. Trước khi tạo alert, kiểm tra endpoint metrics thực tế của Jaeger và xác nhận metric name, unit, type và label.

### Kiểm tra endpoint metrics

Nếu Jaeger được cấu hình expose Prometheus metrics trên cổng nội bộ, có thể kiểm tra từ môi trường được phép truy cập:

~~~bash
curl --fail --silent http://jaeger:8888/metrics
~~~

Địa chỉ và cổng trong ví dụ cần khớp cấu hình telemetry của deployment. Không expose metrics endpoint công khai; giới hạn truy cập bằng NetworkPolicy, listener nội bộ hoặc gateway giám sát.

Khi đọc metrics:

- Dùng counter rate thay vì tổng counter để xem tốc độ tăng.
- Dùng gauge để quan sát giá trị tại thời điểm lấy mẫu.
- Với histogram, xem quantile hoặc bucket phù hợp để nhận diện tail latency.
- Giữ label cardinality thấp; không thêm trace ID hoặc request ID vào metric labels.

## Profiling bằng Go pprof

Metrics cho biết triệu chứng tổng thể. Profiling giúp tìm hàm hoặc đường gọi đang tiêu thụ CPU, heap hoặc giữ goroutine. OpenTelemetry Collector có pprof extension trong các distribution hỗ trợ component này. Jaeger v2 binary phải được build với extension tương ứng thì cấu hình mới hoạt động.

Ví dụ cấu hình extension:

~~~yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [pprof]
~~~

Đây là cấu hình minh họa; ghép pprof vào danh sách extensions hiện có của service thay vì ghi đè các extension khác. Bind loopback để chỉ truy cập từ cùng Pod/host hoặc qua một tunnel được kiểm soát. Không bind pprof ra mọi interface trong mạng không tin cậy vì profile có thể tiết lộ stack, tên hàm và thông tin nhạy cảm trong bộ nhớ.

### CPU profile

Lấy CPU profile trong 30 giây:

~~~bash
curl --fail --output cpu.pprof \
  "http://127.0.0.1:1777/debug/pprof/profile?seconds=30"
~~~

Phân tích bằng Go tool:

~~~bash
go tool pprof cpu.pprof
~~~

Trong pprof interactive mode, dùng top để xem hàm tiêu thụ CPU nhiều và web nếu môi trường có công cụ render graph. Profile cần được lấy trong giai đoạn tái hiện tải bất thường; profile lúc hệ thống nhàn rỗi có thể không cho thấy bottleneck.

### Heap profile

Lấy heap profile:

~~~bash
curl --fail --output heap.pprof \
  "http://127.0.0.1:1777/debug/pprof/heap"
~~~

Phân tích:

~~~bash
go tool pprof heap.pprof
~~~

Heap profile giúp xác định allocation còn sống và call stack tạo object. So sánh nhiều profile theo thời gian có thể cho thấy loại object hoặc call path tăng dần. Một profile đơn lẻ không đủ kết luận memory leak.

### Goroutine profile

Lấy stack của các goroutine:

~~~bash
curl --fail --output goroutine.txt \
  "http://127.0.0.1:1777/debug/pprof/goroutine?debug=2"
~~~

Đọc và nhóm các stack lặp lại. Tìm các goroutine chờ channel, mutex, timer, network read hoặc exporter call trong thời gian dài. Cần đối chiếu với log và trace nội bộ của tiến trình nếu có.

### Block và mutex profile

Block profile giúp phát hiện thời gian goroutine chờ synchronization; mutex profile giúp tìm lock contention. Các profile này có thể cần cấu hình sampling fraction và tạo overhead. Chỉ bật mức lấy mẫu cao trong thời gian điều tra có kiểm soát, sau đó khôi phục cấu hình phù hợp.

## Kết hợp metrics và profile để chẩn đoán

Một quy trình điều tra hiệu quả:

1. Xác định thời điểm CPU, memory hoặc goroutine bắt đầu bất thường.
2. Đối chiếu ingest rate, query rate, queue size và exporter latency.
3. Kiểm tra container throttling, RSS, memory limit và restart/OOM events.
4. Xem heap và allocation rate trước/sau GC.
5. Lấy CPU profile nếu CPU cao.
6. Lấy heap profile nếu heap live tăng.
7. Lấy goroutine profile nếu goroutine count tăng hoặc tác vụ bị kẹt.
8. So sánh với một giai đoạn bình thường có workload tương đương.
9. Thử một thay đổi có kiểm soát và đo lại cùng tập chỉ số.

### Ví dụ: CPU cao và GC tăng

Giả sử CPU tăng cùng số span/giây, GC count tăng nhanh và exporter latency vẫn thấp. Khả năng là ingest tạo nhiều object hoặc serialization/batch đang tiêu thụ CPU.

Hướng kiểm tra:

- So sánh allocation rate với span rate.
- Xem batch size và số attributes/events trung bình.
- Lấy CPU profile để tìm hàm encode, transform hoặc allocation nóng.
- Xem heap live sau GC có tăng hay chỉ dao động theo traffic.
- Thử giảm payload/batch hoặc tăng CPU trong staging rồi đo lại.

### Ví dụ: RSS tăng và Pod bị OOMKilled

Nếu RSS tiến gần memory limit và Pod restart với reason OOMKilled:

- Kiểm tra heap live sau GC.
- Kiểm tra queue và batch có tăng do storage chậm không.
- Kiểm tra goroutine count và profile xem tác vụ nào giữ object.
- So sánh RSS với heap để tìm phần memory ngoài heap.
- Đối chiếu GOMEMLIMIT với container limit và headroom.
- Kiểm tra memory limiter processor có được cấu hình và đặt đúng vị trí không.

Không chỉ tăng memory limit mà không xác định nguồn giữ bộ nhớ. Nếu queue tăng do backend không theo kịp, tăng limit chỉ trì hoãn thời điểm OOM.

### Ví dụ: goroutine tăng nhưng CPU thấp

CPU thấp trong khi goroutine tăng thường gợi ý nhiều tác vụ đang chờ I/O, channel, mutex hoặc retry thay vì tính toán liên tục.

- Lấy goroutine profile.
- Nhóm stack theo hàm chờ.
- Kiểm tra exporter timeout, connection pool và backend response time.
- Kiểm tra queue capacity, retry policy và context cancellation.
- Xem goroutine có giảm sau khi backend phục hồi hoặc traffic dừng không.

## Memory limiter và giới hạn queue

OpenTelemetry Collector có memory limiter processor trong các distribution hỗ trợ component này. Processor kiểm tra memory usage và có thể từ chối dữ liệu khi tiến trình vượt ngưỡng cấu hình để giảm nguy cơ OOM. Nó không thay thế giới hạn container, queue capacity hoặc capacity planning.

Ví dụ:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1800
    spike_limit_mib: 300

  batch:
    timeout: 5s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Giá trị chỉ minh họa cho container có memory limit lớn hơn các ngưỡng này và cần headroom phù hợp. Đặt memory limiter sớm trong pipeline để nó có thể bảo vệ các processor phía sau. Cấu hình component phải khớp phiên bản Collector/Jaeger và storage exporter đang dùng.

Memory limiter có thể tạo back-pressure hoặc từ chối telemetry. Hãy theo dõi refused spans và exporter errors để phân biệt bảo vệ tiến trình với mất dữ liệu. Kết hợp nó với bounded queue, retry và persistent queue khi cần độ bền; không tăng queue vô hạn vì queue cũng tiêu thụ memory.

## Tách role để kiểm soát tài nguyên

Nếu một Jaeger process vừa nhận OTLP, xử lý batch, ghi storage vừa phục vụ Query API, các role sẽ cạnh tranh CPU, heap và goroutine. Khi tải ingest tăng đột biến, Query latency có thể tăng dù storage vẫn khỏe.

Có thể tách deployment:

| Role | Tải chính | Chỉ số cần ưu tiên |
| --- | --- | --- |
| Collector/ingest | Receiver, processor, exporter, queue | CPU, allocation rate, queue, exporter latency |
| Query | Search trace, service/operation lookup | CPU, heap, goroutine, query latency |
| Storage backend | Index/write/read | CPU, memory, disk, shard/compaction, request latency |

Tách role giúp đặt CPU/memory requests/limits riêng và scale theo loại tải. Tuy nhiên, nó làm tăng số deployment, endpoint và cấu hình cần vận hành. Chỉ tách khi metrics cho thấy contention hoặc có yêu cầu scale độc lập.

## Cảnh báo và ngưỡng vận hành

Không dùng một ngưỡng cố định cho mọi môi trường. Tạo baseline theo từng role và workload, sau đó cảnh báo dựa trên cả mức độ lẫn thời gian kéo dài.

Các cảnh báo thường hữu ích:

- CPU gần limit hoặc throttling kéo dài.
- RSS/working set tiến sát container memory limit.
- OOMKilled hoặc restart count tăng.
- Heap live sau GC tăng liên tục qua nhiều chu kỳ.
- GC CPU hoặc pause tăng đồng thời với latency.
- Goroutine count tăng không trở lại baseline sau burst.
- Queue utilization cao, refused spans hoặc dropped spans tăng.
- Exporter latency/retry tăng cùng consumer backlog.
- Query latency tăng khi ingest rate không đổi.

Nên kết hợp điều kiện như memory trên 85% limit trong 10 phút với OOM risk và queue growth thay vì cảnh báo trên một mẫu ngắn. Con số phần trăm và thời gian cần hiệu chỉnh theo baseline và mục tiêu SLO.

## Thực hành tốt

- Theo dõi CPU, throttling, RSS, heap, GC và goroutine cùng pipeline metrics.
- Phân biệt heap với RSS và container memory limit.
- Đọc heap sau GC để phân biệt allocation burst với object sống tăng dần.
- Theo dõi allocation rate và GC CPU, không chỉ GC pause.
- Đọc goroutine profile khi số goroutine tăng kéo dài.
- Kiểm tra queue, batch và exporter latency trước khi kết luận memory leak.
- Dùng GOGC và GOMEMLIMIT có kiểm soát; chừa headroom dưới container memory limit.
- Cấu hình memory limiter và queue capacity phù hợp với memory budget.
- Dùng pprof chỉ trong phạm vi mạng quản trị, ưu tiên loopback/tunnel và tắt hoặc hạn chế sau điều tra.
- Lấy profile trong thời điểm sự cố và so sánh với baseline tương đương.
- Tách ingest và query khi có bằng chứng chúng cạnh tranh tài nguyên.
- Đặt CPU/memory requests và limits dựa trên tải đo được, không chỉ theo mặc định.
- Kiểm thử burst ingest, storage outage, query load và Pod restart trong staging.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry Collector – Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector – Memory limiter processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/memorylimiterprocessor)
- [Go – A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide)
- [Go runtime – Environment variables](https://pkg.go.dev/runtime#hdr-Environment_Variables)
- [Go pprof package](https://pkg.go.dev/net/http/pprof)
- [Kubernetes – Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
