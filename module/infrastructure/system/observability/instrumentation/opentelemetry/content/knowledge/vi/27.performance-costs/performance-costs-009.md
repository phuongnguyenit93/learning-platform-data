# Phân biệt chi phí ứng dụng, Collector và backend

Khi triển khai OpenTelemetry, chi phí không chỉ nằm ở nơi lưu traces, metrics và logs. Ứng dụng Java/Spring Boot tiêu thụ CPU và bộ nhớ để tạo telemetry; OpenTelemetry Collector nhận, xử lý, xếp hàng và chuyển tiếp dữ liệu; backend tiếp tục tiêu tốn tài nguyên để ingest, index, lưu trữ và phục vụ truy vấn.

Ba lớp này có quan hệ với nhau nhưng không thể gộp thành một khoản “overhead OpenTelemetry” duy nhất. Một cấu hình có thể làm CPU ứng dụng tăng ít nhưng đẩy nhiều dữ liệu sang Collector và backend. Một cấu hình khác có thể giảm dung lượng backend bằng tail sampling nhưng tăng RAM và CPU của Collector. Muốn kiểm soát chi phí, cần biết mỗi lớp đang làm công việc gì, tiêu thụ tài nguyên ở đâu và đo tại ranh giới nào.

Bài này phân biệt chi phí ứng dụng, Collector và backend; mô tả các yếu tố chi phối chi phí theo traces, metrics và logs; hướng dẫn phân bổ chi phí theo service; và xây dựng cách đo end-to-end để chọn cấu hình phù hợp với nhu cầu vận hành.

## 1. Ba lớp chi phí trong một pipeline telemetry

Một pipeline OpenTelemetry phổ biến có dạng:

~~~text
Java / Spring Boot application
  |
  | Instrumentation, SDK, local buffers
  | CPU + heap + allocation + request overhead
  v
OTLP network
  |
  v
OpenTelemetry Collector
  | Receiver decode
  | Processors / sampling / transform
  | Batch / queue / retry / export
  | CPU + memory + disk + network
  v
Telemetry backend
  | Ingest / validation
  | Index / aggregation / compaction
  | Storage / retention / query
  | CPU + memory + disk + network
  v
Dashboards, alerts and investigations
~~~

Có thể xem tổng chi phí là tổng của các phần độc lập:

\[
C_{total} = C_{app} + C_{collector} + C_{backend} + C_{network}
\]

Trong đó:

- \(C_{app}\): tài nguyên tăng thêm trong process ứng dụng do instrumentation và SDK.
- \(C_{collector}\): tài nguyên của Collector agent/gateway để nhận và xử lý telemetry.
- \(C_{backend}\): chi phí ingest, index, lưu trữ, truy vấn và retention.
- \(C_{network}\): băng thông, egress, load balancer và truyền dữ liệu giữa các vùng hoặc cluster.

Đây là mô hình phân tích, không phải công thức tính hóa đơn chính xác. Nhà cung cấp có thể gộp network, storage hoặc compute vào cùng một hạng mục. Mục đích là tách nguyên nhân để biết nơi cần tối ưu.

### 1.1. Vì sao phải phân biệt ba lớp?

Giả sử bật sampling thấp ở SDK. Số spans được ghi và gửi có thể giảm, từ đó giảm traffic OTLP, Collector processing và backend ingest. Nhưng các instrumentation hooks vẫn chạy để phát hiện operation và tạo context.

Ngược lại, nếu giữ tất cả spans ở SDK rồi dùng tail sampling tại Collector, ứng dụng vẫn tạo và gửi dữ liệu ứng viên. Backend có thể nhận ít trace hơn, nhưng Collector phải giữ nhiều trace trong memory và thực hiện sampling decision.

Một tối ưu ở lớp này có thể chuyển chi phí sang lớp khác. Đánh giá cần xem tổng thể và từng thành phần.

## 2. Chi phí tại ứng dụng Java/Spring Boot

Chi phí ứng dụng là tài nguyên tăng thêm bên trong process phục vụ nghiệp vụ. Đây là phần có thể ảnh hưởng trực tiếp đến throughput, request latency và giới hạn CPU/memory của Pod hoặc VM.

### 2.1. CPU instrumentation

Java Agent hoặc SDK có thể thực hiện:

- Intercept HTTP server/client, JDBC, messaging và framework calls.
- Tạo, kết thúc span và quản lý parent-child context.
- Inject/extract W3C Trace Context.
- Đánh giá sampler và recording state.
- Ghi attributes, events, links, exception và status.
- Ghi metric instruments vào aggregation.
- Bổ sung trace correlation cho logs.
- Serialize và gửi telemetry qua exporter.

Chi phí tăng theo số operation được instrument, số spans mỗi request, số attributes/events và tần suất ghi metrics/logs. Một request đi qua nhiều client calls có thể tạo nhiều spans dù nghiệp vụ chỉ có một HTTP request đầu vào.

### 2.2. Heap, allocation và GC

Ứng dụng có thể giữ active spans, span data chờ export, metric aggregation state, log records và batch queue. Attributes lớn, exception stack trace hoặc event payload làm tăng object graph.

Allocation rate tăng có thể làm GC hoạt động nhiều hơn. Tuy nhiên, allocation tăng không đồng nghĩa retained heap tăng cùng tỷ lệ: object sống ngắn có thể được thu gom nhanh, trong khi queue hoặc span dài giữ object lâu hơn.

Các chỉ số nên đo trong process Java:

| Chỉ số | Ý nghĩa khi phân tích chi phí telemetry |
|---|---|
| Process CPU / CPU time | Chi phí hook, SDK, serialization và export |
| Throughput | Số request xử lý được dưới cùng workload |
| p50/p95/p99 latency | Ảnh hưởng lên request path |
| Heap used / live set | Dữ liệu telemetry còn được giữ |
| RSS / container memory | Bộ nhớ thực tế process chiếm dụng |
| Allocation rate | Tốc độ tạo object |
| GC CPU / pause | Chi phí thu gom rác |
| SDK queue occupancy / dropped spans | Khả năng exporter theo kịp tốc độ tạo spans |

### 2.3. Chi phí metric aggregation trong SDK

Metric SDK giữ aggregation theo metric stream và tập attribute. Cardinality cao làm tăng số aggregation state trong ứng dụng trước cả khi dữ liệu được gửi đi.

Ví dụ, một metric request duration có dimensions route, method, status group, region và environment. Nếu mỗi request đưa order ID hoặc user ID vào attributes, số tổ hợp có thể tăng theo lượng request duy nhất.

Do đó, metric cardinality không chỉ là vấn đề backend. Nó có thể làm tăng memory và CPU của SDK, số datapoints export và chi phí downstream.

### 2.4. Chi phí logging và correlation

Structured logging, MDC và trace correlation giúp điều tra dễ hơn, nhưng mỗi log record vẫn cần tạo message, fields, timestamp và có thể serialize. Log volume lớn hoặc format object tốn kém có thể ảnh hưởng CPU ứng dụng.

Ưu tiên parameterized logging, tránh tạo diagnostic payload khi log level không bật, và chỉ thêm Trace ID/Span ID cùng những field thực sự cần thiết. Không serialize toàn bộ request/response body chỉ để tiện tìm kiếm.

### 2.5. Phân biệt application overhead với exporter/network

SDK exporter có thể gửi batch từ background thread, nhưng dữ liệu vẫn được tạo và lưu trong process ứng dụng. Vì thế:

- CPU tạo spans/metrics/logs thuộc chi phí ứng dụng.
- Heap queue và batch payload trong SDK thuộc chi phí ứng dụng.
- CPU encode/compress và network send ở exporter thường cũng xuất hiện trong process ứng dụng.
- Network egress được tính ở hạ tầng mạng hoặc cloud billing, tùy cách tính phí.

Khi đo, không gán toàn bộ chi phí exporter cho Collector. Collector chỉ bắt đầu xử lý sau khi nhận request từ ứng dụng.

## 3. Chi phí tại OpenTelemetry Collector

Collector là một process độc lập hoặc sidecar/agent/gateway. Nó nhận telemetry, xử lý và chuyển tiếp đến backend. Tài nguyên Collector không nằm trong heap của ứng dụng Java, nhưng vẫn thuộc ngân sách hạ tầng observability.

### 3.1. Receiver và decode

Receiver nhận OTLP qua gRPC hoặc HTTP, xử lý kết nối, decode protobuf và chuyển dữ liệu vào pipeline. Chi phí phụ thuộc:

- Số request và kích thước batch.
- Số spans, datapoints và log records.
- Kích thước attributes, events và bodies.
- TLS handshake, connection reuse và authentication.
- Số receiver và số signal được bật.

Một ứng dụng gửi batch lớn với payload giàu attributes sẽ làm tăng CPU decode và memory buffer ở Collector.

### 3.2. Processor chain

Mỗi processor bổ sung công việc:

| Processor / chức năng | Chi phí thường gặp |
|---|---|
| memory_limiter | Kiểm tra memory và áp dụng backpressure/refusal khi gần giới hạn |
| batch | Giữ records để gom batch; dùng memory và timer |
| transform | Đánh giá OTTL, đọc/ghi attributes, đổi tên hoặc lọc |
| filter | Đánh giá điều kiện và loại records |
| attributes / resource | Thao tác map và metadata |
| tail_sampling | Giữ spans theo trace và ra quyết định sau một khoảng chờ |
| routing / connector | Phân luồng hoặc chuyển dữ liệu giữa pipeline |

Một processor có thể giảm chi phí ở backend nhưng lại tăng chi phí Collector. Ví dụ, transform/filter loại bỏ payload hoặc attributes không cần trước exporter, giảm bytes và storage downstream, nhưng bản thân thao tác transform vẫn dùng CPU.

### 3.3. Queue, retry và persistent storage

Collector exporter có thể dùng sending queue để hấp thụ chênh lệch tạm thời giữa tốc độ nhận và tốc độ backend ingest. Queue trong memory tiêu thụ RAM. Persistent queue dùng disk, I/O và dung lượng volume.

Retry giúp phục hồi khi backend lỗi tạm thời nhưng kéo dài thời gian giữ dữ liệu và có thể tăng queue occupancy. Khi backend chậm hơn tốc độ nhận trong thời gian dài, queue sẽ đầy dù tăng dung lượng.

Cần đo:

- Queue size và capacity.
- Queue age hoặc thời gian chờ lâu nhất nếu component cung cấp.
- Export request duration và retry.
- Failed, refused hoặc dropped telemetry.
- Disk usage và I/O khi dùng persistent storage.
- Input rate so với output rate.

### 3.4. Tail sampling và memory footprint

Tail sampling cần giữ spans của trace trước khi biết trace có lỗi, chậm hoặc khớp policy hay không. Memory tăng theo số trace đồng thời, số spans mỗi trace, kích thước spans và decision wait window.

Tail sampling có thể giảm số trace lưu ở backend nhưng không giảm tương ứng dữ liệu ứng dụng đã gửi tới Collector. Cần tính chi phí này vào Collector gateway hoặc agent được cấu hình tail sampling.

### 3.5. Agent và gateway có profile chi phí khác nhau

Collector agent thường chạy gần ứng dụng hoặc trên mỗi node. Mỗi agent xử lý một phần telemetry; tổng chi phí cluster là tổng các agent và overhead điều phối.

Collector gateway nhận dữ liệu từ nhiều service hoặc nhiều node. Nó có thể tận dụng batching và policy tập trung, nhưng có thể trở thành điểm tập trung về CPU, memory, network và queue.

Khi so sánh hai mô hình, không chỉ so CPU của một Pod. Cần cộng tổng tài nguyên tất cả agents, gateway replicas, network path và persistent volumes.

## 4. Chi phí tại backend

Backend là nơi tiếp nhận và phục vụ dữ liệu observability. Chi phí thường gồm ingest compute, indexing, storage, compaction, replication, retention và query.

### 4.1. Ingest và validation

Backend phải nhận, kiểm tra, chuẩn hóa và ghi dữ liệu. Ingest rate cao làm tăng compute, network và write throughput. Payload lớn hoặc nhiều attributes làm tăng công việc parse và validation.

Nếu backend tính phí theo số spans, datapoints, log events hoặc bytes ingest, volume đầu vào là một driver trực tiếp. Một số dịch vụ tính theo host/container, số series, data volume hoặc gói subscription; cần dùng đơn vị billing thực tế của nhà cung cấp.

### 4.2. Index và cardinality

Traces có thể được index theo service, span name, status và một số attributes. Logs thường cần index field để truy vấn nhanh. Metrics backend phải quản lý time series và labels.

Cardinality cao làm tăng metadata, index và số series. Logs có nhiều field động hoặc trace ID được index rộng có thể tăng chi phí. Không phải mọi backend index mọi field theo cùng cách; cần hiểu indexing policy và pricing unit của hệ thống đang dùng.

### 4.3. Storage, replication và retention

Dung lượng lưu trữ phụ thuộc:

- Ingest volume theo ngày.
- Compression ratio và encoding.
- Replication factor hoặc redundancy.
- Retention period.
- Index overhead và metadata.
- Compaction hoặc tiering.
- Snapshot/backup policy.

Nếu ingest ổn định, tăng retention từ 7 ngày lên 30 ngày có thể làm lượng dữ liệu cần giữ tăng nhiều lần, tùy compression, deletion policy và backend. Với hệ thống có tiered storage, dữ liệu cũ có thể rẻ hơn nhưng truy vấn chậm hơn.

### 4.4. Query và dashboard

Chi phí backend không dừng ở ingest. Truy vấn rộng, time range dài, nhiều group-by dimensions, regex trên log body hoặc dashboard refresh thường xuyên có thể tiêu thụ CPU và I/O đáng kể.

Thiết kế query theo câu hỏi cần trả lời:

- Dùng service/route/time range để thu hẹp trước.
- Tránh group-by trên field cardinality cao khi không cần.
- Dùng recording rules hoặc pre-aggregation khi phù hợp.
- Chọn dashboard refresh interval theo nhu cầu.
- Tách truy vấn điều tra ad-hoc khỏi truy vấn dashboard liên tục.

### 4.5. Chi phí khác nhau theo signal

| Signal | Các driver backend thường gặp |
|---|---|
| Traces | Spans ingest, payload size, attributes được index, retention, trace search |
| Metrics | Active series, sample rate, histogram buckets, retention, query cardinality |
| Logs | Events/second, bytes ingest, field indexing, retention, full-text search |

Không thể so sánh chi phí ba signal chỉ bằng số record. Một log body dài có thể nặng hơn một span nhỏ; một histogram datapoint có thể mở rộng thành nhiều bucket series ở backend; trace indexing có thể tốn hơn raw storage.

## 5. Ranh giới đo để quy đúng chi phí

Muốn phân bổ chi phí đúng, cần đo ở các điểm trước và sau mỗi lớp.

~~~text
App created
   |
   | A: SDK produced / dropped / exported
   v
Collector received
   |
   | B: after processors / sampled / filtered
   v
Collector exporter
   |
   | C: sent / retried / failed
   v
Backend accepted
   |
   | D: indexed / stored / retained / queried
   v
Backend usage and bill
~~~

Các chênh lệch giúp xác định nơi dữ liệu được loại hoặc nhân lên:

- App tạo nhiều nhưng SDK export ít: xem sampler, processor và SDK queue.
- SDK export nhiều nhưng Collector nhận ít: xem network, receiver và endpoint.
- Collector nhận nhiều nhưng exporter gửi ít: xem filter, tail sampling, queue và lỗi exporter.
- Collector gửi nhiều nhưng backend accepted ít: xem ingest errors, rate limit và auth.
- Backend accepted ổn định nhưng bill tăng: xem indexing, retention, cardinality và query.

### 5.1. Đừng dùng một con số spans để đại diện toàn bộ chi phí

Số spans không phản ánh trực tiếp kích thước payload, số attributes, event count, network bytes hoặc index overhead. Tương tự, số log records không phản ánh kích thước body và số field được index.

Cần thu thập đồng thời volume và size:

- Records/second theo signal.
- Bytes/second trước và sau compression.
- Average và percentile payload size.
- Metric streams/active series.
- Queue occupancy và drop rate.
- Backend ingest bytes và storage growth.

### 5.2. Tách chi phí telemetry khỏi workload nền

CPU và memory của ứng dụng đã được dùng cho business logic trước khi bật telemetry. Để đo phần tăng thêm, so sánh cùng workload và môi trường khi telemetry tắt/bật, hoặc dùng các lần chạy cấu hình khác nhau.

Không lấy tổng CPU của service rồi gán toàn bộ cho OpenTelemetry. Cũng không lấy tổng CPU của Collector rồi quy hết cho một service nếu Collector nhận telemetry từ nhiều workload.

## 6. Phân bổ chi phí khi nhiều service dùng chung Collector

Một Collector gateway có thể nhận telemetry từ nhiều service. Chi phí compute và memory của gateway là shared cost; cần quy tắc phân bổ minh bạch.

Các khóa phân bổ có thể dùng:

| Khóa phân bổ | Phù hợp khi | Hạn chế |
|---|---|---|
| Bytes received/exported theo service | Network và processing tương quan với payload size | Không phản ánh hết độ phức tạp của processor |
| Records hoặc spans/datapoints/logs | Volume record là driver chính | Record có kích thước rất khác nhau |
| CPU time theo pipeline/tenant nếu đo được | Workload processing khác nhau rõ rệt | Không phải mọi Collector đều có attribution chi tiết |
| Queue occupancy hoặc backlog contribution | Một nguồn thường xuyên tạo áp lực queue | Cần metric theo tenant/source |
| Equal share | Không có số liệu chi tiết và workload gần nhau | Có thể phân bổ sai khi traffic lệch |

Dùng Resource attributes như `service.name`, `service.namespace` và `deployment.environment.name` để nhận diện nguồn. Không dùng user ID, request ID hoặc trace ID làm cost allocation dimensions.

Nếu Collector không giữ được nguồn telemetry qua pipeline, bổ sung Resource metadata ở nguồn hoặc cấu hình routing/tenant trước khi phân bổ. Không suy đoán service từ hostname backend sau khi metadata đã mất.

### 6.1. Shared cost và direct cost

Có thể chia:

- Direct application cost: phần overhead đo được trong từng service.
- Direct Collector cost: agent/sidecar gắn với một workload hoặc node.
- Shared Collector cost: gateway nhận dữ liệu từ nhiều service.
- Direct backend cost: tenant hoặc data source có usage metering riêng.
- Shared backend cost: control plane, replication, query infrastructure và baseline capacity.

Báo cáo cần chỉ rõ direct measurement và allocation estimate. Không trình bày allocation estimate như số đo trực tiếp.

## 7. Ví dụ ước lượng unit cost theo signal

Ước lượng volume giúp so sánh các cấu hình trước khi dùng số liệu billing thật. Các phép tính dưới đây chỉ minh họa cách tính, không phải benchmark hay giá dịch vụ.

### 7.1. Traces

Giả sử:

- 200 requests/second.
- Trung bình 6 spans/request.
- Head sampling 10%.
- Kích thước serialized trung bình 1 KB/span.

Số spans export gần đúng:

\[
200 \times 6 \times 0.10 = 120 \text{ spans/second}
\]

Payload thô mỗi ngày:

\[
120 \times 1024 \times 86400
\approx 10.6 \text{ GB/day}
\]

Con số này chưa tính compression, Resource metadata, OTLP framing, retry, backend index và replication. Nó cũng giả định traffic và sampling ratio ổn định suốt ngày.

### 7.2. Logs

Giả sử service phát 200 log records/second, trung bình 500 bytes mỗi record:

\[
200 \times 500 \times 86400
= 8.64 \text{ GB/day}
\]

Nếu giảm log volume bằng cách loại log lặp ở mức DEBUG/INFO hoặc giảm payload không cần thiết, có thể giảm bytes truyền và lưu. Nhưng phải giữ log lỗi, audit và bảo mật theo yêu cầu.

### 7.3. Metrics

Giả sử một metric có:

- 8 route templates.
- 4 HTTP methods.
- 5 nhóm status.
- 3 regions.
- 2 environments.

Số tổ hợp lý thuyết:

\[
8 \times 4 \times 5 \times 3 \times 2 = 960
\]

Đây là tối đa đơn giản nếu mọi tổ hợp đều xuất hiện. Nếu thêm một dimension có 100.000 giá trị như customer ID, upper bound tăng lên 96 triệu tổ hợp. Không phải mọi tổ hợp sẽ tồn tại, nhưng phép nhân cho thấy một dimension không giới hạn có thể phá vỡ ngân sách cardinality.

### 7.4. So sánh cấu hình bằng cost per unit

Có thể dùng các đơn vị chuẩn hóa:

- CPU milliseconds per million spans processed.
- Collector memory per million queued records hoặc per input MB/s.
- Backend ingest cost per GB.
- Storage cost per GB-month.
- Active metric series per service.
- Query CPU/time per dashboard refresh.

Đơn vị cần khớp khả năng đo và cách billing. Nếu nhà cung cấp tính phí theo host hoặc container thay vì bytes, hãy báo cáo cả usage unit thực tế và các metric kỹ thuật giúp giải thích nó.

## 8. Chọn điểm tối ưu theo mục tiêu

Không có một cấu hình duy nhất tối thiểu hóa tất cả chi phí. Hãy chọn điểm cân bằng giữa chi tiết điều tra, overhead ứng dụng, capacity Collector và backend bill.

### 8.1. Khi ứng dụng bị giới hạn CPU

Ưu tiên:

- Kiểm tra instrumentation hooks và spans trùng lặp.
- Giảm attributes/events đắt tiền hoặc payload lớn.
- Dùng head sampling phù hợp nếu có thể chấp nhận sampling.
- Tránh synchronous export trên request path.
- Profile CPU và allocation bằng JFR/async-profiler.

Tail sampling tại Collector không giảm cùng mức công việc recording và gửi dữ liệu từ ứng dụng.

### 8.2. Khi Collector bị giới hạn memory

Ưu tiên:

- Kiểm tra active queue và batch size.
- Giảm decision wait hoặc điều chỉnh tail sampling capacity.
- Tách pipeline hoặc scale Collector theo throughput.
- Dùng memory limiter và đặt resource limits hợp lý.
- Kiểm tra persistent queue nếu cần durability, đồng thời theo dõi disk.

Tăng memory limiter threshold mà không tăng container memory có thể khiến Collector vẫn bị OOM. Tăng queue capacity chỉ trì hoãn queue full nếu backend throughput không cải thiện.

### 8.3. Khi backend ingest/storage quá đắt

Ưu tiên:

- Sampling traces tại SDK nếu chấp nhận giảm trace volume.
- Tail sampling nếu cần giữ trace lỗi/chậm và có đủ Collector capacity.
- Giảm metric cardinality và histogram dimensions không cần thiết.
- Giảm log payload, log level và duplicate logs.
- Rút ngắn retention hoặc chuyển dữ liệu cũ sang tier storage rẻ hơn.
- Giảm indexing trên attributes ít được truy vấn.

Lọc tại Collector có thể giảm backend ingest nhưng dữ liệu đã đi qua application và receiver. Nếu mục tiêu là giảm network và Collector load, cần loại bỏ càng gần nguồn càng tốt khi policy cho phép.

### 8.4. Khi network egress là chi phí chính

Ưu tiên giảm bytes trước khi gửi qua ranh giới tính phí:

- Giảm span/log payload.
- Dùng compression nếu CPU còn ngân sách.
- Batch phù hợp để giảm request overhead.
- Đặt Collector gần ứng dụng hoặc cùng region với backend.
- Tránh chuyển dữ liệu qua nhiều gateway hoặc region không cần thiết.

Đo bytes thực tế sau compression và tính cả retry traffic.

## 9. Đo chi phí theo từng lớp

Một kế hoạch đo cần có baseline và quan sát ở application, Collector, backend.

### 9.1. Application

Chạy cùng workload khi telemetry tắt và bật. Thu thập:

- CPU time và CPU throttling.
- Throughput, p95/p99 latency.
- Heap, RSS, allocation rate và GC.
- Spans created/recorded/exported nếu có.
- Metric instruments/series và log records/second.
- SDK queue occupancy, export duration và dropped data.

Giữ nguyên JVM, CPU quota, memory limit, dataset và request mix giữa các lần chạy.

### 9.2. Collector

Theo dõi:

- Process CPU, RSS và memory limiter events.
- Receiver accepted/refused records.
- Processor input/output và dropped records.
- Exporter sent/failed/retried records.
- Queue size, capacity và age.
- Persistent queue disk usage và I/O.
- Bytes received và sent theo signal hoặc pipeline nếu có.

Tên internal metrics và cách phân chia theo component có thể khác giữa Collector distributions/version. Kiểm tra metric thực tế được expose trước khi xây dashboard.

### 9.3. Backend

Thu thập:

- Accepted ingest records và bytes theo signal.
- Rejected/throttled ingest.
- Active metric series và cardinality.
- Storage growth theo ngày.
- Index size và compaction/replication overhead.
- Query CPU, latency và scan bytes.
- Retention và tiered storage usage.
- Usage/billing units của nhà cung cấp.

Đối chiếu số liệu usage với hóa đơn hoặc billing export. Không giả định bytes OTLP nhận được bằng bytes storage hoặc số tiền phải trả.

### 9.4. Thử nghiệm A/B

Có thể so sánh ba cấu hình:

| Cấu hình | SDK sampling | Collector processing | Mục tiêu quan sát |
|---|---|---|---|
| A | 100% | Batch và export cơ bản | Baseline volume cao |
| B | Head sampling 10% | Batch và export | Tác động giảm dữ liệu từ nguồn |
| C | 100% | Tail sampling giữ lỗi/chậm | Chi phí Collector và backend sau sampling |

Giữ workload cố định và đo riêng application, Collector, backend. Cấu hình C có thể giảm backend volume gần cấu hình B hoặc khác tùy policy, nhưng Collector vẫn nhận và xử lý trace candidates. Không kết luận chỉ từ storage bill.

## 10. Gắn nhãn và quản trị ngân sách

Để theo dõi chi phí theo service, cần Resource attributes ổn định và một quy ước owner rõ ràng.

Các thuộc tính thường hữu ích:

- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `cloud.region`
- `k8s.namespace.name`
- `k8s.cluster.name`

Không biến mỗi request hoặc user thành một cost center. Dùng service, team, environment, cluster hoặc tenant đã được kiểm soát. Nếu cần phân bổ chi phí cho team, quản lý mapping service-to-team ở hệ thống inventory/chargeback, không nhét thông tin owner thay đổi vào từng metric dimension.

### 10.1. Ngân sách theo signal

Có thể đặt ngân sách riêng:

| Signal | Ví dụ ngân sách kỹ thuật |
|---|---|
| Traces | Spans/s, bytes/day, sampling ratio, retention days |
| Metrics | Active series, datapoints/s, histogram bucket count |
| Logs | Events/s, bytes/day, indexed fields, retention days |
| Collector | CPU, memory, queue capacity, disk budget |
| Backend | Ingest GB/day, storage GB-month, query budget |

Ngân sách cần có ngưỡng cảnh báo và người chịu trách nhiệm. Khi vượt ngưỡng, kiểm tra nguồn tăng volume trước khi tự động giảm telemetry có giá trị vận hành.

### 10.2. Chargeback và showback

Showback báo cáo mức sử dụng cho team mà không nhất thiết tính tiền nội bộ. Chargeback phân bổ chi phí thực tế hoặc ước lượng cho team theo quy tắc đã thống nhất.

Báo cáo nên phân biệt:

- Số đo trực tiếp từ resource/tenant.
- Shared infrastructure allocation.
- Estimated unit cost.
- Actual billed amount.
- Khoảng thời gian và quy tắc phân bổ.

Một dashboard showback tốt giúp team nhận biết service nào tạo nhiều log bytes, metric series hoặc spans nhất; nhưng cần ghi rõ các chi phí dùng chung và sai số phân bổ.

## 11. Những lỗi thường gặp khi quy chi phí

| Nhận định sai | Vì sao sai | Cách phân tích đúng |
|---|---|---|
| Backend lưu ít trace nên app không có overhead | Sampling có thể xảy ra ở Collector sau khi app đã gửi spans | Đo SDK sampling và Collector input/output |
| Collector CPU tăng là do một service cụ thể | Gateway có thể nhận nhiều service | Phân bổ theo source Resource và bytes/records |
| Số spans bằng dung lượng storage | Span có kích thước và index overhead khác nhau | Đo payload bytes, index và storage growth |
| Tăng queue sẽ giảm chi phí | Queue chỉ hấp thụ burst và có thể tăng RAM/disk | So sánh input rate, export rate và outage duration |
| Giảm retention luôn giảm tổng bill cùng tỷ lệ | Có thể có minimums, replication, index hoặc tier costs | Kiểm tra billing model và storage policy |
| Head sampling và tail sampling tương đương | Chúng giảm dữ liệu ở các lớp khác nhau | Đo app export, Collector input và backend ingest |
| Metric cardinality chỉ là vấn đề backend | SDK cũng giữ aggregation state | Đo active streams và memory trong app |
| Tất cả exporter bytes là network bill | Có thể có traffic nội vùng hoặc không tính phí | Đối chiếu cloud/network billing theo region/path |
| Shared gateway cost có thể chia đều | Workload và payload size khác nhau | Dùng bytes/records/CPU attribution và công bố cách chia |

## 12. Checklist phân biệt và kiểm soát chi phí

- [ ] Tách chi phí ứng dụng, Collector, backend và network.
- [ ] Đo application CPU, latency, heap, RSS, allocation và GC.
- [ ] Đo SDK queue, sampling, spans exported và dropped data.
- [ ] Đo Collector receiver, processor, exporter, queue, retry, CPU, memory và disk.
- [ ] Đo backend ingest, cardinality, index, storage, retention và query.
- [ ] Phân biệt head sampling ở SDK với tail sampling ở Collector.
- [ ] Không quy toàn bộ exporter cost cho Collector.
- [ ] Không dùng số spans hoặc log records làm đại diện duy nhất cho bytes/storage.
- [ ] Giữ metric cardinality và histogram dimensions có kiểm soát.
- [ ] Giảm log payload và fields được index khi không cần.
- [ ] Đặt Resource attributes ổn định để phân bổ theo service/team/environment.
- [ ] Phân biệt direct cost với shared cost và allocation estimate.
- [ ] Sizing Collector queue, tail sampling memory và persistent disk theo workload.
- [ ] Đánh giá compression theo CPU và network egress.
- [ ] Đo retry traffic và backend throttling.
- [ ] So sánh cùng workload khi A/B cấu hình.
- [ ] Đối chiếu technical usage với billing unit thực tế.
- [ ] Có ngân sách và ngưỡng cảnh báo riêng cho traces, metrics, logs.
- [ ] Ghi lại trade-off giữa khả năng điều tra và chi phí.

## 13. Bài tập thực hành: phân bổ chi phí cho checkout

Một hệ thống có ba Spring Boot services: checkout, payment và inventory. Cả ba gửi traces, metrics và logs đến Collector gateway dùng chung, sau đó gateway export đến backend.

Thực hiện:

1. Đo CPU, heap, RSS, allocation và request latency của từng service khi telemetry tắt.
2. Bật instrumentation và đo lại từng service với cùng workload.
3. Thu thập Resource attributes để nhận diện service và environment.
4. Đo bytes/second và records/second từng service gửi đến gateway.
5. Đo CPU, memory, queue occupancy và export throughput của gateway.
6. Thu thập ingest bytes, active metric series, log volume và storage growth tại backend.
7. Tính tỷ lệ bytes hoặc records của mỗi service trong tổng gateway input.
8. Tách application direct cost, gateway shared cost và backend usage cost.
9. Thử head sampling hoặc giảm log volume cho một service, rồi đo chênh lệch ở cả ba lớp.
10. Viết báo cáo nêu rõ số đo trực tiếp, phần chi phí phân bổ và sai số.

Bảng báo cáo mẫu:

| Lớp | Chỉ số | Checkout | Payment | Inventory | Shared |
|---|---|---:|---:|---:|---:|
| Application | CPU overhead | Đo | Đo | Đo | — |
| Application | Memory/allocation | Đo | Đo | Đo | — |
| Collector | Input bytes/second | Đo | Đo | Đo | Tổng |
| Collector | CPU/RSS | — | — | — | Đo |
| Backend | Ingest bytes/day | Đo hoặc phân bổ | Đo hoặc phân bổ | Đo hoặc phân bổ | Tổng |
| Backend | Storage growth | Phân bổ | Phân bổ | Phân bổ | Tổng |

Không điền số giả định thành kết quả. Ghi cấu hình sampling, Java Agent/SDK version, Collector replicas/resources, backend plan và khoảng thời gian đo để người khác có thể lặp lại.

## Kết luận

Chi phí OpenTelemetry nằm ở ba lớp chính: ứng dụng tạo và buffer telemetry; Collector nhận, xử lý, xếp hàng và export; backend ingest, index, lưu trữ và phục vụ truy vấn. Các lớp dùng chung một pipeline nhưng có cost drivers khác nhau, nên một thay đổi như head sampling, tail sampling, filtering hoặc retention có thể chuyển chi phí giữa các lớp. Đo tại ranh giới application–Collector–backend, phân biệt direct cost với shared cost và đối chiếu usage với billing thực tế sẽ giúp xác định đúng nơi cần tối ưu mà vẫn giữ đủ telemetry cho vận hành Java/Spring Boot.
