# Kiểm thử tải, lập kế hoạch dung lượng và kiểm tra nâng cấp

Một triển khai Jaeger v2 có thể hoạt động tốt ở tải thấp nhưng bắt đầu mất trace, tăng độ trễ truy vấn hoặc tích tụ queue khi lưu lượng tăng. Việc tăng replica hoặc CPU theo cảm tính không giải quyết được mọi bottleneck: receiver có thể bị giới hạn bởi network, processor có thể thiếu CPU, exporter có thể chờ storage, còn Query service có thể bị ảnh hưởng bởi index và shard của backend.

Bài thực hành này kết hợp ba hoạt động: kiểm thử tải có kiểm soát, lập kế hoạch dung lượng theo tốc độ sinh span và thời gian lưu trữ, và diễn tập nâng cấp Jaeger v2. Mục tiêu là xác định giới hạn của pipeline, dự báo tài nguyên cần thiết, phát hiện điểm suy giảm trước khi production gặp sự cố và chứng minh bản nâng cấp vẫn ingest/query được dữ liệu theo tiêu chí đã thống nhất.

Các con số, port, tên metric và cấu hình trong bài là ví dụ. Hãy xác minh schema của Jaeger v2 distribution, OpenTelemetry Collector components, storage backend và hạ tầng thực tế trước khi áp dụng.

## 1. Mục tiêu và phạm vi bài lab

Sau bài thực hành, người học có thể:

- Xây dựng workload đại diện cho trace traffic của hệ thống.
- Đo spans/second, traces/second, bytes/second và kích thước trace.
- Kiểm tra ingest, processing, exporter queue, storage và Query service.
- Thiết kế ramp, steady-state, burst, soak và failure tests.
- Ước lượng dung lượng storage theo sampling, retention và replication.
- Xác định CPU, memory, network, disk và backend capacity.
- Phân biệt giới hạn ingest với giới hạn truy vấn.
- Diễn tập nâng cấp trên môi trường staging có dữ liệu mẫu.
- Đặt điều kiện dừng, rollback và tiêu chí nghiệm thu.

Phạm vi bao gồm Jaeger v2 receiver/pipeline, Query service và trace storage. Nếu hệ thống dùng OpenTelemetry Collector gateway, Kafka, OpenSearch/Elasticsearch hoặc object storage, đưa các thành phần đó vào sơ đồ và đo riêng. Không coi Jaeger là một tiến trình độc lập nếu đường đi thực tế còn phụ thuộc vào các dịch vụ trung gian.

## 2. Vẽ kiến trúc và xác định điểm đo

Trước khi tạo tải, ghi lại đường đi của trace và các điểm có thể đo:

~~~text
Application / SDK
      |
      | OTLP gRPC or HTTP
      v
Collector gateway (optional)
      |
      v
Jaeger v2 receiver
      |
      v
Processors / sampling / batch
      |
      v
Exporter queue / workers
      |
      v
Trace storage
      |
      v
Jaeger Query service
      |
      v
UI / Query API

Prometheus or monitoring system
      |
      +---- receiver / processor / exporter metrics
      +---- process and Kubernetes metrics
      +---- storage backend metrics
      +---- Query latency and error metrics
~~~

Với mỗi thành phần, ghi:

| Thành phần | Điểm cần đo | Câu hỏi |
|---|---|---|
| Application/SDK | Export rate, retry, dropped spans | Ứng dụng tạo và gửi được bao nhiêu span? |
| OTLP receiver | Accepted/refused requests và spans | Receiver có tiếp nhận đủ tải không? |
| Processor | Processing errors, memory, latency nếu có | Có filter hoặc xử lý làm nghẽn pipeline không? |
| Exporter | Sent/failed spans, queue, retry | Storage có theo kịp ingest không? |
| Storage | Write latency, rejection, disk, heap, shard health | Backend có đủ throughput và dung lượng không? |
| Query | Search/get latency, errors, concurrency | Người dùng có tìm trace đúng ngân sách không? |
| Kubernetes | CPU throttling, memory, restarts, network | Pod có bị giới hạn bởi tài nguyên hoặc scheduling không? |

Vẽ rõ replica, Service, endpoint, protocol, port, namespace và network path. Nếu Query và ingest chạy trong cùng process/pod, ghi nhận điều đó vì CPU hoặc memory pressure của một vai trò có thể ảnh hưởng vai trò còn lại.

## 3. Xây dựng workload model

Không nên chỉ đặt một con số requests/second làm đại diện cho tải tracing. Một request có thể tạo một span hoặc hàng chục span, và kích thước span thay đổi theo attributes, events, links và resource metadata.

Các đại lượng cần xác định:

- R: số request nghiệp vụ mỗi giây.
- S: số span trung bình trên mỗi request.
- P: tỷ lệ trace được giữ sau sampling, từ 0 đến 1.
- B: kích thước trung bình của một span sau serialization, tính bằng byte.
- T: thời gian retention, tính bằng ngày.
- F: hệ số overhead thực tế của storage, index, metadata và replica.

Ước lượng spans/second:

~~~text
spans_per_second = R * S * P
~~~

Ước lượng tốc độ dữ liệu thô:

~~~text
raw_bytes_per_second = spans_per_second * B
~~~

Ước lượng dung lượng thô theo ngày:

~~~text
raw_bytes_per_day = raw_bytes_per_second * 86400
~~~

Dung lượng storage sơ bộ:

~~~text
storage_estimate = raw_bytes_per_day * T * F
~~~

Đây là mô hình khởi đầu. F không phải hằng số phổ quát; phải đo trên backend thực tế vì compression, index structures, shard replicas, segment merges, metadata và retention có thể làm dung lượng khác đáng kể so với payload OTLP.

## 4. Ví dụ tính tải và dung lượng

Giả sử hệ thống thử nghiệm có:

| Tham số | Giá trị minh họa |
|---|---:|
| Request rate R | 1.000 request/giây |
| Span trung bình S | 4 span/request |
| Sampling P | 25% |
| Kích thước span B | 1.500 byte |
| Retention T | 7 ngày |

Tốc độ span sau sampling:

~~~text
1.000 * 4 * 0,25 = 1.000 spans/second
~~~

Tốc độ payload thô:

~~~text
1.000 * 1.500 = 1.500.000 bytes/second
~~~

Dung lượng thô mỗi ngày:

~~~text
1.500.000 * 86.400 = 129.600.000.000 bytes
                         ~= 129,6 GB/day
~~~

Trong 7 ngày, payload thô khoảng 907,2 GB theo đơn vị thập phân. Storage thực tế có thể cao hơn do index, metadata, replica và overhead backend. Hãy đo hệ số F bằng dữ liệu đại diện thay vì tự chọn một hệ số chung.

Cần tính thêm burst traffic, thời gian backend mất khả năng ghi, queue backlog và khoảng thời gian cần giữ dữ liệu trong quá trình migration. Nếu backend có replication factor lớn hơn một, dung lượng vật lý sẽ tăng theo topology replica và cơ chế lưu trữ của engine.

## 5. Đo kích thước span bằng dữ liệu thật

Kích thước span phụ thuộc vào:

- Số lượng attributes.
- Độ dài string values.
- Số events và attributes của event.
- Số links.
- Resource attributes và instrumentation scope.
- Encoding và protocol.
- Compression trên network hoặc storage.

Tạo một tập trace đại diện với span đơn giản, span nhiều attributes, span có events và trace nhiều service. Gửi qua cùng OTLP path như production rồi đo byte rate ở sender, receiver hoặc exporter. Không chỉ đo một span tối giản nếu workload thật có nhiều metadata.

Tránh đưa payload nhạy cảm hoặc dữ liệu cá nhân vào workload test. Dùng dữ liệu tổng hợp có phân phối kích thước gần thực tế. Ghi rõ phép đo tính theo byte trên wire, byte sau giải nén hay byte được backend lưu; ba đại lượng này không giống nhau.

## 6. Thiết kế các profile kiểm thử tải

Một bài load test nên có nhiều profile vì mỗi profile phát hiện một loại vấn đề.

| Profile | Mục tiêu | Đặc điểm |
|---|---|---|
| Baseline | Xác định trạng thái tải thấp | Traffic ổn định, ít concurrency |
| Ramp-up | Tìm vùng bắt đầu suy giảm | Tăng dần spans/s theo từng bước |
| Steady-state | Xác minh tải mục tiêu | Giữ tải ổn định đủ lâu |
| Burst | Kiểm tra khả năng hấp thụ đột biến | Tăng nhanh rồi giảm về baseline |
| Soak | Phát hiện leak và tích tụ backlog | Chạy nhiều giờ ở tải đại diện |
| Failure | Kiểm tra retry và phục hồi | Làm chậm hoặc tạm ngắt dependency trong staging |
| Query load | Đo trải nghiệm tìm kiếm | Search và get-by-ID đồng thời với ingest |

Mỗi profile cần ghi tốc độ gửi, số trace, số span, duration, sampling, concurrency, thời gian chạy và điều kiện dừng. Chạy lại cùng profile sau thay đổi cấu hình để so sánh trên cùng cơ sở.

## 7. Chuẩn bị môi trường kiểm thử an toàn

Ưu tiên staging hoặc cluster kiểm thử có storage riêng. Không chạy thử nghiệm tìm giới hạn bằng cách cố tình làm đầy backend production.

Trước khi chạy:

1. Ghi phiên bản Jaeger v2, Collector components và storage backend.
2. Ghi cấu hình replica, CPU/memory requests và limits.
3. Xác nhận OTLP endpoint, TLS/auth và network policy.
4. Tạo namespace hoặc tenant thử nghiệm riêng.
5. Chuẩn bị dashboard và alert theo từng component.
6. Xác nhận storage có đủ dung lượng cho test và retention.
7. Đặt giới hạn tải tối đa và thời gian chạy.
8. Chuẩn bị cách dừng generator và xóa dữ liệu thử theo policy.

Nếu staging dùng chung storage với workload khác, xác định quota và giới hạn concurrency. Load test có thể làm ảnh hưởng người dùng khác ngay cả khi Jaeger chạy ở namespace riêng.

## 8. Tạo dữ liệu tải có tính đại diện

Một workload generator cần tạo trace có cấu trúc tương tự hệ thống thật:

- Phân phối số span trên mỗi trace.
- Tỷ lệ server/client/internal spans.
- Phân phối thời lượng span.
- Tỷ lệ lỗi.
- Attributes và events.
- Số lượng service và operation.
- Tỷ lệ trace được sample.
- Kích thước resource metadata.

Dùng trace ID mới theo từng trace để tránh ghi đè hoặc nhầm kết quả nếu storage adapter sử dụng định danh để xác định document. Gắn marker thử nghiệm như workload profile và run ID bằng attributes có cardinality được kiểm soát.

Nếu dùng công cụ tạo OTLP, xác minh phiên bản, protocol, endpoint và các tùy chọn generator bằng tài liệu hoặc lệnh trợ giúp của chính binary đó. Không giả định một công cụ generator cụ thể có sẵn trong Jaeger v2 distribution.

## 9. Chạy baseline và ramp-up

Bắt đầu với tải thấp để xác minh generator và đường ingest hoạt động. Sau đó tăng tải theo các bước, ví dụ 10%, 25%, 50%, 75%, 100% tải mục tiêu. Giữ mỗi bước đủ lâu để batch, queue và storage thể hiện trạng thái ổn định.

Ở mỗi mức, ghi:

- Offered spans/s từ generator.
- Accepted spans/s tại receiver.
- Exported/s và failed spans/s.
- Queue occupancy và xu hướng tăng/giảm.
- Storage write latency và rejection.
- CPU, memory, network và disk.
- Query p95/p99 nếu có query load đồng thời.

Dừng tăng tải khi queue tăng liên tục, lỗi export vượt ngưỡng, backend từ chối write hoặc tài nguyên chạm giới hạn an toàn. Không chờ đến khi queue đầy hoặc pod OOM mới dừng.

Tải tối đa có thể tiếp nhận trong một thời gian ngắn không phải capacity vận hành bền vững. Capacity nên có headroom để xử lý burst, restart, node failure và backend maintenance.

## 10. Kiểm tra steady-state và soak

Steady-state xác minh Jaeger có thể duy trì tải mục tiêu mà không tích tụ backlog. Soak test kéo dài hơn để tìm memory leak, disk growth bất thường, shard imbalance, queue drift hoặc degradation theo thời gian.

Theo dõi:

- Queue có dao động quanh một mức ổn định hay tăng không ngừng?
- Export failures có tăng sau một khoảng thời gian?
- Memory có tăng liên tục dù traffic ổn định?
- CPU throttling có xuất hiện?
- Storage disk và shard có tăng theo dự báo?
- Query latency có suy giảm khi index/segment tăng?
- Restart có làm mất dữ liệu đang chờ không?

Không kết luận soak test đạt chỉ vì không có pod restart. Queue có thể tăng âm thầm trong nhiều giờ trước khi chạm capacity. Đánh giá slope của queue, disk và memory theo thời gian.

## 11. Kiểm tra burst và backpressure

Burst test mô phỏng đợt traffic tăng nhanh. Mục tiêu là xác định queue và backend có hấp thụ được đỉnh tải, sau đó trở lại trạng thái bình thường trong thời gian chấp nhận được hay không.

Đo:

- Queue peak và thời gian drain.
- Export retry và retry exhaustion.
- Receiver refused hoặc throttling.
- Storage latency và rejection.
- CPU/memory peak.
- Thời gian Query service phục hồi.

Nếu queue tăng trong burst nhưng giảm dần sau khi tải trở về baseline, pipeline có thể đang hấp thụ đột biến như dự kiến. Nếu queue không giảm, exporter throughput hoặc backend capacity thấp hơn tốc độ ingest nền.

Không tăng queue capacity vô hạn để làm đẹp biểu đồ. Queue lớn hơn có thể đổi lỗi tức thời thành backlog kéo dài và tăng nguy cơ mất dữ liệu khi restart nếu queue không persistent.

## 12. Đo riêng ingest và query

Ingest và query có bottleneck khác nhau. Một cấu hình nhận trace nhanh không nhất thiết tìm trace nhanh; storage có thể tối ưu write nhưng search chậm.

Thiết kế hai nhóm phép đo:

**Ingest test**

- Gửi trace qua OTLP.
- Đo accepted/refused.
- Đo exporter success/failure và queue.
- Đo storage write latency.
- Kiểm tra trace ID đã biết có thể lấy lại.

**Query test**

- Search theo service và time range.
- Search theo operation hoặc attribute được index.
- Get trace theo ID.
- Đo p50/p95/p99 và error rate.
- Chạy query đồng thời ở các mức concurrency khác nhau.

Thực hiện query load đồng thời với ingest để đánh giá ảnh hưởng qua lại. Nếu Query và ingest dùng chung backend, search workload có thể làm tăng write latency hoặc ngược lại. Ghi rõ workload query, filter và time range vì một search rộng có chi phí khác get-by-ID.

## 13. Đọc metric và log trong khi tải

Tên metric phụ thuộc phiên bản và distribution, nhưng các nhóm cần quan sát gồm:

| Nhóm | Tín hiệu |
|---|---|
| Receiver | Accepted/refused spans, request errors |
| Processor | Accepted/refused, processing errors, memory limiter |
| Exporter | Sent/failed spans, retries, export latency |
| Queue | Size, capacity, enqueue failures |
| Process | CPU, memory, goroutines/runtime, restarts |
| Kubernetes | CPU throttling, OOMKilled, pending pods, network |
| Storage | Write/search latency, rejected requests, disk, heap, shard health |
| Query | Request rate, error rate, p95/p99 latency |

Kiểm tra metric names thực tế từ endpoint của binary. Không sao chép dashboard của một bản Collector khác rồi giả định metric labels và semantics giống nhau.

Ghép metric với structured logs. Ví dụ exporter failures tăng cùng HTTP 403 chỉ ra vấn đề quyền backend; queue tăng cùng timeout và storage latency có thể cho thấy backend chậm. Một con số tổng hợp đơn lẻ không đủ để xác định nguyên nhân.

## 14. Ước lượng capacity cho storage và retention

Từ raw bytes/second, tính dữ liệu thô mỗi ngày và nhân retention. Sau đó dùng hệ số đo thực tế cho index, metadata, replica và overhead.

Cần phân biệt:

- Logical data: dung lượng dữ liệu trace theo góc nhìn ứng dụng.
- Primary storage: dung lượng shard chính.
- Replicated storage: dung lượng các replica.
- Filesystem capacity: dung lượng vật lý cần dự phòng cho segment merge, recovery và vận hành.
- Snapshot/archive: dung lượng backup và lưu trữ dài hạn.

Không nhân replication factor một cách máy móc nếu backend đã báo dung lượng bao gồm replica. Đọc rõ metric dung lượng của backend đang dùng để tránh tính trùng.

Tính headroom cho tăng trưởng traffic, retention extension, burst và rebuild shard. Không vận hành disk sát 100%; backend có thể thay đổi hành vi khi chạm watermark hoặc thiếu dung lượng cho merge/recovery.

## 15. Ước lượng CPU và memory

CPU phụ thuộc vào tốc độ spans/s, số processor, transform, sampling, compression, serialization và exporter workers. Memory phụ thuộc batch size, queue, in-flight requests, resource attributes, cache và runtime.

Cách lập kế hoạch:

1. Đo baseline CPU/memory khi không có tải.
2. Tăng spans/s theo các bước đã định.
3. Ghi mức sử dụng tài nguyên ở mỗi bước.
4. Xác định điểm CPU throttling hoặc memory tăng không ổn định.
5. Lặp lại với batch/queue settings khác nhau.
6. Chọn cấu hình có headroom và không tạo backlog.

Không chỉ tăng memory limit để xử lý queue lớn. Nếu backend không theo kịp, memory tăng có thể chỉ trì hoãn OOM. Cần điều chỉnh throughput exporter, backend capacity hoặc ingest rate dựa trên bằng chứng.

Trong Kubernetes, requests ảnh hưởng scheduling và QoS; limits có thể gây CPU throttling hoặc OOM kill. Ghi cả requests, limits và actual usage khi so sánh kết quả giữa các lần thử.

## 16. Lập kế hoạch replica và scaling

Scaling Jaeger v2 cần xem component nào là bottleneck. Tăng receiver replicas không giúp nếu storage đã quá tải. Tăng Query replicas không cải thiện latency nếu backend search thread pool đã bão hòa.

Đánh giá riêng:

- Receiver/ingest workload.
- Processor và exporter workers.
- Query service.
- Kafka hoặc queue nếu có.
- Storage data nodes, shards và replicas.
- Prometheus/monitoring pipeline.

Xác minh component có thể scale ngang và storage adapter hỗ trợ topology đó. Một số stateful component cần volume, identity hoặc partitioning riêng. Tránh tăng replica mà không kiểm tra duplicate ingestion, load balancing, sticky sessions hoặc consistency semantics.

Sau mỗi lần scale, chạy lại workload profile và so sánh throughput, latency, queue và lỗi. Ghi lại chi phí tài nguyên trên mỗi 1.000 spans/s để dự báo tăng trưởng.

## 17. Thiết kế bài kiểm thử nâng cấp

Nâng cấp Jaeger v2 hoặc Collector components có thể thay đổi schema config, component availability, defaults, metric names, pipeline behavior hoặc storage compatibility. Thử nâng cấp trong môi trường staging với snapshot/dữ liệu đại diện trước khi production.

Checklist trước nâng cấp:

- Ghi Jaeger v2 version hiện tại và phiên bản đích.
- Kiểm tra release notes và breaking changes.
- Xác minh component receiver/processor/exporter có trong binary đích.
- Validate cấu hình bằng đúng binary/version đích.
- Kiểm tra storage adapter và schema/index compatibility.
- Backup cấu hình, secret references và storage.
- Ghi baseline ingest/query performance.
- Chuẩn bị golden traces và synthetic workload.
- Xác định downtime, rollout strategy và rollback owner.

Không giả định cấu hình của một bản v2 có thể dùng nguyên trạng ở bản v2 khác. Kiểm tra schema và component registry của chính phiên bản đích.

## 18. Rehearsal nâng cấp trong staging

Một rehearsal nên lặp lại gần nhất có thể quy trình production:

1. Khôi phục snapshot hoặc tạo dữ liệu đại diện.
2. Triển khai bản Jaeger v2 đích trong môi trường cô lập.
3. Áp dụng cấu hình đã validate.
4. Chạy smoke test OTLP ingest.
5. Query các trace ID lịch sử đã biết.
6. Search theo service/time và filters quan trọng.
7. Chạy load profile baseline và steady-state.
8. Kiểm tra exporter queue, storage health và Query latency.
9. Restart hoặc rollout một replica để kiểm tra recovery.
10. Ghi thời gian nâng cấp, lỗi và các bước thủ công.

Nếu storage schema cần migration, thử trên bản sao và xác minh khả năng rollback. Không chạy thao tác schema destructive trên dữ liệu duy nhất mà không có backup và restore đã kiểm chứng.

## 19. Kiểm tra dữ liệu cũ và dữ liệu mới sau nâng cấp

Một upgrade test cần hai loại fixture:

- Historical traces: trace đã được ghi trước nâng cấp.
- New traces: trace được gửi sau khi bản mới hoạt động.

Với historical traces, kiểm tra get-by-ID, span count, parent relationships, timestamps, status, attributes, events và links. Với new traces, kiểm tra receiver, processor, exporter và Query path.

Ngoài get-by-ID, kiểm tra search theo service/operation/time. Trace detail có thể đọc được trong khi service metadata hoặc search index bị lỗi. Nếu query filter thay đổi semantics, ghi rõ khác biệt và đánh giá ảnh hưởng tới dashboard hoặc runbook.

Đảm bảo sampling và retention không làm kết quả so sánh sai. Trace lịch sử có thể đã bị retention xóa hợp lệ; trace mới có thể bị sampling loại. Chỉ so fixture nằm trong phạm vi được kỳ vọng giữ.

## 20. Kiểm tra rollout, restart và rollback

Nếu dùng rolling update, xác minh:

- Readiness/liveness probes phù hợp với component.
- Pod mới có thể khởi động và load config.
- Pod cũ được drain hoặc shutdown đúng cách.
- In-flight batches được flush theo hành vi được hỗ trợ.
- Queue persistent được recovery nếu có.
- Load balancer không gửi traffic đến pod chưa sẵn sàng.
- Replica cũ/mới không ghi dữ liệu không tương thích vào cùng storage ngoài chủ đích.

Định nghĩa rollback trigger, ví dụ receiver refused tăng, exporter failures vượt ngưỡng, queue không drain, historical query thất bại hoặc p95 query latency vượt ngân sách. Điều kiện integrity hoặc security nghiêm trọng có thể cần dừng ngay.

Rollback image/config không tự hoàn tác schema hoặc dữ liệu đã ghi. Nếu phiên bản mới thay đổi storage schema, cần phương án restore hoặc tương thích ngược đã diễn tập. Giữ snapshot và bản cấu hình cũ trong rollback window.

## 21. Ví dụ bảng kết quả load test

Ghi kết quả theo từng profile thay vì chỉ lưu một con số throughput cực đại:

| Profile | Offered spans/s | Accepted | Export failures | Queue trend | Query p95 | Kết luận |
|---|---:|---:|---:|---|---:|---|
| Baseline | 200 | Ổn định | Gần 0 | Phẳng | 120 ms | Đạt |
| Steady target | 1.000 | Ổn định | Trong ngưỡng | Phẳng | 180 ms | Đạt |
| Burst | 2.500 | Có backpressure ngắn | Có retry | Tăng rồi drain | 420 ms | Đạt nếu drain đúng SLA |
| Overload probe | 4.000 | Refused tăng | Vượt ngưỡng | Tăng liên tục | 1,8 s | Dừng test |

Các con số trên chỉ minh họa cách ghi kết quả, không phải benchmark hoặc capacity cam kết của Jaeger. Trong báo cáo thật, ghi version, node size, replica, backend, sampling, span size, duration và query mix để người khác có thể lặp lại.

## 22. Điều kiện dừng và tiêu chí nghiệm thu

Đặt stop conditions trước khi chạy:

- Storage disk hoặc heap vượt ngưỡng an toàn.
- Exporter failure/drop vượt SLO.
- Queue tăng liên tục và không drain.
- Receiver refused tăng vượt ngưỡng.
- Pod OOMKilled hoặc CPU throttling kéo dài.
- Query p95/p99 vượt ngân sách.
- Backend shard health hoặc write rejection không đạt.
- Synthetic trace không đọc lại được.
- Có dấu hiệu truy cập sai tenant hoặc dữ liệu nhạy cảm bị lộ.

Tiêu chí nghiệm thu nên bao gồm:

| Hạng mục | Bằng chứng |
|---|---|
| Ingest | Offered và accepted rate được đối chiếu |
| Data integrity | Golden trace và span relationships được giữ |
| Export | Failure/retry/drop trong ngưỡng |
| Queue | Không tích tụ vô hạn, drain theo SLA |
| Storage | Capacity, disk, shard và retention đạt |
| Query | p95/p99 và error rate đạt ngân sách |
| Scale | Replica tăng giúp throughput hoặc availability theo mục tiêu |
| Upgrade | Config validation, historical query và new ingest đạt |
| Recovery | Restart/rollout/rollback đã được rehearsal |
| Operations | Dashboard, alert, runbook và owner sẵn sàng |

## 23. Runbook thực hiện bài lab

1. Ghi phiên bản Jaeger, Collector components, storage và Kubernetes.
2. Vẽ pipeline và xác định điểm đo.
3. Thu baseline traffic, spans/s, bytes/s và query mix.
4. Tạo synthetic workload có phân phối span giống thực tế.
5. Chạy baseline và ramp-up.
6. Chạy steady-state, burst và soak.
7. Chạy query load đồng thời với ingest.
8. Đo storage growth và tính retention capacity.
9. Kiểm tra CPU, memory, network, disk và queue.
10. Xác định bottleneck đầu tiên và thử scaling có kiểm soát.
11. Backup staging và rehearsal nâng cấp.
12. Kiểm tra historical traces và gửi new traces.
13. Thử restart/rollout và xác minh recovery.
14. Kiểm tra rollback criteria và diễn tập quay lui.
15. Lưu kết quả, cấu hình, dashboard và quyết định capacity.

Mỗi lần chạy cần có run ID, timestamp UTC, workload profile và phiên bản phần mềm. Gắn marker có cardinality được kiểm soát để lọc dữ liệu thử nghiệm, sau đó xóa hoặc để hết retention theo chính sách.

## 24. Thực hành tốt

- Dùng spans/s và bytes/s thay vì chỉ requests/s để mô tả tải tracing.
- Đo kích thước span từ dữ liệu đại diện.
- Tách ingest capacity khỏi query capacity.
- Chạy ramp, steady, burst, soak và failure tests trong môi trường được kiểm soát.
- Theo dõi receiver, processor, exporter, queue, storage, Query và Kubernetes.
- Dùng metric names theo đúng Jaeger v2/Collector distribution.
- Tính storage từ sampling, retention, index overhead và replica dựa trên phép đo.
- Giữ headroom cho burst, recovery và shard maintenance.
- Scale đúng component bottleneck và kiểm tra lại bằng workload tương đương.
- Validate config và component availability bằng binary của phiên bản đích.
- Backup và rehearsal storage migration trước production upgrade.
- Kiểm tra cả historical traces và new traces sau nâng cấp.
- Định nghĩa stop conditions, rollback owner và cách xử lý schema/data trước cutover.
- Lưu đầy đủ thông số để lần kiểm thử sau có thể so sánh.

## 25. Tóm tắt

Kiểm thử tải Jaeger v2 cần đo số span, byte rate, queue, exporter, storage và Query latency trong các profile baseline, ramp, steady, burst và soak. Capacity planning bắt đầu từ request rate, spans/request, sampling, span size và retention, sau đó hiệu chỉnh bằng overhead đo được của backend. Scaling phải nhắm đúng bottleneck và giữ headroom cho burst cùng recovery.

Kiểm tra nâng cấp cần chạy trên staging với cấu hình đã validate, golden traces và dữ liệu lịch sử đại diện. Sau nâng cấp, xác minh cả trace cũ lẫn trace mới bằng get-by-ID và search, đồng thời đo lại performance. Chỉ cutover khi ingest, data integrity, storage, query, recovery và rollback đều đạt tiêu chí đã định; pod Ready đơn thuần không chứng minh hệ thống đủ capacity hoặc nâng cấp an toàn.
