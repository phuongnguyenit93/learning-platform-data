# Tiêu chí khảo sát công cụ theo bài toán và môi trường

Hệ sinh thái dataflow có nhiều loại công cụ: thư viện xử lý luồng trong ứng dụng, framework mô tả pipeline, distributed processing engine, nền tảng tích hợp dữ liệu, bộ điều phối workflow và công cụ trực quan. Chúng có thể cùng xuất hiện trong một hệ thống nhưng giải quyết những lớp vấn đề khác nhau. So sánh chúng chỉ bằng số lượng connector, tốc độ benchmark hoặc mức độ phổ biến thường dẫn tới lựa chọn sai.

Một công cụ phù hợp phải đáp ứng đồng thời **bài toán dữ liệu**, **semantics xử lý**, **kiến trúc hệ thống**, **môi trường triển khai** và **năng lực vận hành**. Chẳng hạn, một thư viện reactive có thể rất phù hợp để xử lý bất đồng bộ trong một JVM nhưng không cung cấp checkpoint phân tán; một engine phân tán có thể xử lý dữ liệu lớn nhưng chi phí vận hành quá cao cho một service nhỏ; một workflow orchestrator có thể lập lịch job tốt nhưng không phải runtime streaming event-by-event.

Bài học thuộc chương **Công cụ và hệ sinh thái** của module **DATAFLOW_PROGRAMMING**. Mục tiêu là xây dựng quy trình khảo sát và lựa chọn công cụ theo yêu cầu thực tế, từ thu thập tiêu chí, lập shortlist, chạy proof of concept (PoC), chấm điểm đến đánh giá rủi ro và tổng chi phí sở hữu.

Trong mô hình dataflow, tác vụ thực thi khi dữ liệu đi qua các node và quan hệ phụ thuộc được biểu diễn thành graph. Vì vậy, khảo sát phải xem công cụ có hỗ trợ thiết kế/composition pipeline, scheduling, backpressure và thực thi phân tán ở mức cần thiết hay không. Với ứng dụng Java, cần phân biệt API composition như CompletableFuture hoặc Reactive Streams với runtime chịu trách nhiệm lưu state, phân phối task và phục hồi trên nhiều node.

## 1. Bắt đầu từ bài toán, không bắt đầu từ tên công cụ

Trước khi tìm kiếm sản phẩm hoặc framework, hãy mô tả công việc dữ liệu cần hoàn thành:

- Dữ liệu đến từ đâu, ở dạng nào và với tốc độ bao nhiêu?
- Pipeline cần biến đổi, kết hợp, tổng hợp hoặc làm giàu dữ liệu ra sao?
- Kết quả cần xuất hiện sau bao lâu?
- Dữ liệu có thể đến trễ, trùng lặp, sai thứ tự hoặc được phát lại không?
- Cần xử lý state, window, join, feedback hay incremental update không?
- Khi một stage lỗi, hệ thống cần retry, bỏ record, dừng job hay khôi phục từ checkpoint?
- Ai triển khai, giám sát, nâng cấp và trực ca cho hệ thống?

Không có câu trả lời cho các câu hỏi này thì chưa có cơ sở để kết luận công cụ nào phù hợp.

### Mô tả workload bằng một bản tóm tắt

Một bản mô tả ban đầu nên có ít nhất các trường:

| Trường | Nội dung cần ghi |
| --- | --- |
| Business outcome | Kết quả nghiệp vụ mà pipeline tạo ra |
| Source | Database, file, API, broker, application event hoặc thiết bị |
| Data shape | Record, table, event, graph, image, log hoặc binary |
| Arrival pattern | Batch, liên tục, burst, periodic hoặc on-demand |
| Volume | Số record/byte mỗi giây, mỗi giờ, mỗi ngày và peak |
| Transformation | Map, filter, join, aggregate, enrich, route hoặc feedback |
| Output | Database, lake, warehouse, API, notification hoặc broker |
| Latency target | Batch completion, event-to-result hoặc end-to-end SLA |
| Correctness | Ordering, duplicate handling, delivery, replay và consistency |
| State | Stateless, keyed state, window, cache hoặc durable state |
| Environment | JVM/service, container, Kubernetes, cloud, on-premises hoặc edge |
| Ownership | Team phát triển, platform team, security và operator |

### Ví dụ: xử lý telemetry

Một hệ thống nhận telemetry từ nhiều gateway, chuẩn hóa payload, kiểm tra schema, tổng hợp theo thiết bị trong cửa sổ thời gian và ghi kết quả vào time-series database. Dashboard cần dữ liệu gần thời gian thực; báo cáo ngày có thể chạy batch.

Hai nhánh này có thể dùng chung quy tắc chuẩn hóa, nhưng không nhất thiết phải dùng chung runtime. Nhánh realtime cần event-time/window, xử lý dữ liệu đến trễ và giới hạn backpressure; nhánh báo cáo ngày có thể ưu tiên throughput, chi phí và khả năng chạy lại batch.

## 2. Phân loại đúng nhóm công cụ trước khi so sánh

Tên gọi trong hệ sinh thái thường chồng lấn. Hãy xác định công cụ đang được đánh giá thuộc lớp nào:

| Nhóm | Trách nhiệm chính | Ví dụ đại diện |
| --- | --- | --- |
| Dataflow/stream API | Mô tả và ghép các bước xử lý trong ứng dụng | Java Flow, Reactive Streams, Reactor, RxJava |
| Stream processing framework/engine | Thực thi pipeline stream, state, window và phân phối công việc | Apache Flink, Kafka Streams, Spark Structured Streaming |
| Unified batch/stream programming model | Mô tả pipeline chạy trên nhiều runner/runtime | Apache Beam |
| Data integration/flow platform | Kết nối nguồn/đích, route, transform và quản lý luồng tích hợp | Apache NiFi |
| Workflow orchestrator | Lập lịch và điều phối job/task theo dependency | Apache Airflow và các workflow scheduler |
| Visual/data science workflow tool | Xây pipeline bằng node/edge và hỗ trợ phân tích | KNIME, Orange, LabVIEW trong miền phù hợp |
| Message broker/event log | Lưu, phân phối, replay event giữa producer và consumer | Apache Kafka và các broker tương đương |

Các ví dụ trên minh họa vai trò phổ biến, không phải bảng xếp hạng. Khả năng cụ thể còn phụ thuộc phiên bản, connector, deployment mode và cách cấu hình.

### Định hướng shortlist theo bài toán

| Bài toán | Nhóm nên khảo sát đầu tiên | Ví dụ để lập shortlist | Điểm cần xác minh sớm |
| --- | --- | --- | --- |
| Async composition trong một JVM | Reactive library/API | Java Flow, Reactor, RxJava | Demand, cancellation, scheduler và integration |
| Stream processing gắn với Kafka | Kafka-native stream framework | Kafka Streams | State store, repartition, exactly-once scope và deployment model |
| Stateful distributed event processing | Distributed stream engine | Apache Flink | Event time, watermark, checkpoint, rescale và sink semantics |
| Batch và stream với programming model chung | Unified processing model | Apache Beam với runner phù hợp | Runner capability, portability và operational ownership |
| Structured data processing theo batch/micro-batch | Distributed data processing engine | Apache Spark Structured Streaming | Trigger mode, latency, state store và recovery |
| Data movement/integration giữa hệ thống | Data integration platform | Apache NiFi | Connector, provenance, queue/backpressure và governance |
| Lập lịch job phụ thuộc nhau | Workflow orchestrator | Apache Airflow | Scheduler, retry, backfill và task execution boundary |

Bảng này chỉ giúp xác định nhóm ứng viên ban đầu. Ví dụ Apache Beam không phải một runtime độc lập trong mọi deployment; phải chọn và đánh giá runner. Kafka Streams gắn chặt với Kafka ecosystem. Mỗi lựa chọn cần được kiểm tra theo semantics và môi trường cụ thể.

### Không so sánh những thứ ở hai lớp khác nhau như thể thay thế trực tiếp

- Reactive Streams định nghĩa protocol demand/backpressure; nó không tự cung cấp cluster manager hay distributed checkpoint.
- Reactor và RxJava là thư viện reactive trong ứng dụng; chúng không tự thay thế broker hoặc distributed stream engine.
- Apache Flink là runtime phân tán có stateful stream processing; nó không chỉ là một API map/filter trong JVM.
- Apache Beam cung cấp programming model và runner abstraction; khả năng thực thi phụ thuộc runner được chọn.
- Apache Airflow điều phối workflow/job; nó không được thiết kế để thay thế stream processor xử lý từng event liên tục.
- Apache NiFi tập trung vào dataflow integration và provenance/flow management; workload analytics stateful có thể cần engine chuyên dụng.
- Kafka là event log/broker; có thể kết hợp với stream processing framework nhưng bản thân broker không tự thực hiện mọi phép biến đổi nghiệp vụ.

Một kiến trúc thực tế có thể dùng nhiều lớp: broker nhận và lưu event, stream engine xử lý, workflow orchestrator điều phối batch/backfill, còn service Java dùng Flow API cho xử lý nội bộ.

## 3. Phân tích hình dạng và nhịp dữ liệu

Hình dạng dữ liệu và cách dữ liệu đến quyết định nhiều yêu cầu kỹ thuật hơn tên công cụ.

### Batch, micro-batch và streaming

| Workload | Đặc điểm | Tiêu chí cần khảo sát |
| --- | --- | --- |
| Batch | Tập dữ liệu hữu hạn, xử lý theo đợt | Throughput, partitioning, retry, checkpoint/job restart, file format |
| Micro-batch | Gom dữ liệu thành các lô nhỏ theo chu kỳ | Batch interval, latency, state consistency, duplicate handling |
| Event streaming | Event đến liên tục, xử lý từng record hoặc theo operator | Backpressure, event time, watermark, state, ordering và recovery |
| Request/response | Xử lý theo yêu cầu của caller | Deadline, concurrency, cancellation và tail latency |
| Incremental computation | Chỉ tính phần thay đổi | Change capture, dependency invalidation, state và recomputation |
| Graph/feedback processing | Có dependency graph hoặc vòng lặp | Cycle semantics, termination, iteration và deadlock handling |

Một framework hỗ trợ batch không đương nhiên đáp ứng yêu cầu streaming latency thấp. Tương tự, thư viện reactive trong một process không đương nhiên có khả năng khôi phục state sau khi cả cluster mất điện.

### Xác định kích thước và tốc độ

Không chỉ ghi tổng số record. Cần thu thập:

- Average, peak và burst arrival rate;
- Payload size trung bình, p95 và giới hạn lớn nhất;
- Số partition/key và phân bố dữ liệu theo key;
- Tốc độ tăng trưởng theo tháng/quý;
- Tỷ lệ record lỗi, duplicate, late và out-of-order;
- Số consumer, số nhánh fan-out và tỷ lệ subscriber chậm;
- Tỷ lệ dữ liệu cần replay hoặc backfill.

### Phân bố key và data skew

Nếu 40% event thuộc một customer hoặc tenant, partition theo key có thể tạo hot partition. Công cụ cần hỗ trợ cách quan sát skew, tăng parallelism, salting hoặc chiến lược xử lý key nóng. Benchmark với dữ liệu phân bố đều sẽ không bộc lộ vấn đề này.

## 4. Khảo sát semantics và yêu cầu đúng đắn

Throughput cao không bù được kết quả sai. Hãy chuyển yêu cầu nghiệp vụ thành semantics kỹ thuật có thể kiểm chứng.

| Semantics | Câu hỏi phải trả lời |
| --- | --- |
| Ordering | Có cần giữ thứ tự toàn cục, theo partition hay theo key? |
| Delivery | At-most-once, at-least-once hay yêu cầu hiệu ứng exactly-once? |
| Duplicate | Có idempotency key, dedup window hoặc upsert không? |
| Event time | Xử lý theo thời điểm event hay processing time? |
| Late data | Cho phép trễ bao lâu; cập nhật kết quả hay đưa vào nhánh riêng? |
| State | State nằm ở memory, local disk, remote store hay checkpoint backend? |
| Recovery | Khôi phục từ checkpoint, offset, snapshot hay chạy lại toàn bộ? |
| Consistency | Kết quả cần nhất quán theo key, partition, transaction hay eventual? |
| Schema evolution | Thêm/xóa/đổi field có tương thích với consumer và state cũ không? |
| Side effect | Ghi sink có idempotent, transactional hoặc outbox không? |

### Phân biệt guarantee của framework và guarantee của ứng dụng

Một runtime có thể khôi phục operator state và source offset nhất quán, nhưng sink bên ngoài vẫn có thể nhận duplicate nếu transaction boundary không bao phủ sink. Tương tự, một publisher in-process có thể giữ demand nhưng không bảo đảm event đã được lưu bền vững.

Khi khảo sát, hãy ghi rõ:

1. Guarantee nào được runtime cung cấp;
2. Guarantee nào phụ thuộc connector;
3. Guarantee nào ứng dụng phải tự xây;
4. Guarantee nào không thể đạt được trong kiến trúc hiện tại.

### Xử lý lỗi và phục hồi

Kiểm tra công cụ có hỗ trợ hoặc cho phép triển khai:

- Retry theo loại lỗi, backoff và deadline;
- Dead-letter queue hoặc nhánh quarantine;
- Checkpoint/snapshot và restore;
- Replay theo offset/time range;
- Idempotent sink hoặc transactional sink;
- Schema migration và state migration;
- Throttling khi dependency bị quá tải;
- Quan sát record bị drop, reject hoặc xử lý lại.

Không chấp nhận một mô tả chung như “có retry” nếu không biết retry ở cấp record, task, partition hay toàn job; cũng cần biết retry có thể lặp side effect hay không.

## 5. Kiến trúc và khả năng mở rộng

Khảo sát kiến trúc cần trả lời công cụ chạy ở đâu, mở rộng theo chiều nào và dependency nào trở thành bottleneck.

### Mô hình thực thi

| Mô hình | Đặc điểm | Câu hỏi đánh giá |
| --- | --- | --- |
| In-process | Pipeline chạy trong một ứng dụng/JVM | Thread safety, memory, lifecycle, isolation |
| Single-node runtime | Một process quản lý nhiều worker | Parallelism, local state, restart behavior |
| Distributed runtime | Nhiều worker/node phối hợp | Scheduling, partitioning, network shuffle, checkpoint, rescale |
| Managed service | Nhà cung cấp quản lý control plane/runtime | SLA, quota, data residency, portability và chi phí |
| Edge/on-premises | Chạy gần nguồn dữ liệu hoặc trong mạng riêng | Resource footprint, offline mode, upgrade và remote management |

Không chọn distributed engine chỉ vì dữ liệu có thể tăng trong tương lai xa. Hãy cân nhắc chi phí cluster, kỹ năng vận hành và độ phức tạp so với workload hiện tại cùng tốc độ tăng trưởng có cơ sở.

### Parallelism và partitioning

Kiểm tra:

- Có thể điều chỉnh parallelism theo operator hay chỉ toàn job?
- Partition theo key, range, hash hoặc source partition được hỗ trợ thế nào?
- Có rebalance, rescale hoặc dynamic scaling không?
- State được phân phối và di chuyển khi thay đổi parallelism ra sao?
- Có xử lý skew/hot key và backpressure giữa các stage không?
- Network shuffle có thể quan sát, giới hạn và tối ưu không?

Một công cụ có thể scale tốt ở map/filter nhưng join stateful hoặc global aggregation lại trở thành bottleneck. PoC phải bao gồm operator có chi phí cao nhất của workload thật.

### State và checkpoint

Đối với stateful dataflow, khảo sát:

- Loại state primitive và state backend;
- State TTL, cleanup và size limit;
- Checkpoint interval, timeout, retention và storage;
- Incremental checkpoint hoặc snapshot optimization nếu có;
- Restore time và khả năng rescale;
- State schema compatibility khi nâng cấp;
- Tác động checkpoint lên throughput và latency.

Hãy đo thời gian phục hồi từ một checkpoint có kích thước gần production. Chỉ kiểm tra job có thể restart thành công là chưa đủ.

### Resource isolation và multi-tenancy

Nếu nhiều pipeline dùng chung cluster, cần kiểm tra quota CPU/memory, network, slot/task, priority, noisy-neighbor isolation và quyền truy cập. Một job burst không nên làm các job quan trọng khác mất SLA.

## 6. Tích hợp với hệ thống hiện có

Một công cụ tốt về mặt lý thuyết có thể không phù hợp nếu tích hợp với hệ thống hiện tại quá tốn kém.

### Source và sink connectors

Đánh giá connector theo:

- Có sẵn cho hệ thống cần dùng hay phải tự viết?
- Connector có được duy trì cùng phiên bản runtime không?
- Hỗ trợ authentication, TLS, proxy và private network không?
- Có batching, compression, pagination và rate limit không?
- Có offset/ack, transaction hoặc checkpoint integration không?
- Có retry và phân loại lỗi đúng semantics của nguồn/đích không?
- Connector có hỗ trợ schema registry hoặc schema evolution không?

Đừng chỉ đếm số connector. Một connector được quảng cáo hỗ trợ nhưng không có commit semantics, không xử lý rate limit hoặc đã lỗi thời có thể không dùng được trong production.

### Tích hợp với Java và hệ sinh thái ứng dụng

Với module DATAFLOW_PROGRAMMING, cần kiểm tra:

- Java version tối thiểu và compatibility với JDK đang vận hành;
- API đồng bộ/bất đồng bộ, CompletionStage, Flow hoặc Reactive Streams;
- Tương thích với Spring, Jakarta, logging, metrics và tracing stack hiện tại;
- Dependency tree, transitive libraries và xung đột version;
- Khả năng đóng gói bằng Maven/Gradle và xây image;
- Threading model, executor ownership và shutdown hooks;
- Native library, JNI hoặc yêu cầu hệ điều hành đặc thù;
- Tài liệu migration khi nâng major version.

Ví dụ, một thư viện reactive trong service Java có thể ghép tốt với CompletionStage và HTTP client hiện tại. Nhưng nếu yêu cầu có keyed state phân tán, event-time window và checkpoint qua nhiều node, cần đánh giá stream processing engine thay vì cố mở rộng một thư viện trong-process.

### Data contracts và schema

Kiểm tra hỗ trợ Avro, Protobuf, JSON Schema, relational schema hoặc contract nội bộ; khả năng validate ở ingress; tương thích backward/forward; versioning; và hành vi khi gặp field mới hoặc dữ liệu malformed.

Một pipeline kết nối được database nhưng không có cách quản lý schema thay đổi vẫn có nguy cơ dừng khi hệ thống upstream deploy phiên bản mới.

## 7. Môi trường triển khai và ràng buộc nền tảng

Đánh giá công cụ trong môi trường mà nó thực sự sẽ chạy.

| Môi trường | Tiêu chí |
| --- | --- |
| JVM service/container | Startup time, heap, GC, thread, image size, graceful shutdown |
| Kubernetes | Operator/Helm support, probes, resource requests/limits, autoscaling, disruption |
| Public cloud | Managed integration, IAM, network, quota, region và data residency |
| On-premises | Installation, upgrade, firewall, storage, certificate và support |
| Edge/IoT | CPU/RAM nhỏ, offline, intermittent connection, local buffering |
| Air-gapped | Artifact mirror, license activation, patch delivery và telemetry policy |
| Hybrid/multi-cloud | Network egress, identity federation, portability và data transfer cost |

### Deployment topology

Hãy vẽ nơi chạy từng thành phần:

```mermaid
flowchart LR
    G["Gateway / source"] --> B["Broker or durable log"]
    B --> E["Dataflow runtime"]
    E --> S["Database / lake / API sink"]
    O["Orchestrator"] --> E
    M["Metrics and logs"] <-- E
```

Sơ đồ phải thể hiện network boundary, trust zone, nơi lưu state/checkpoint, vị trí secret và đường đi của telemetry. Đặc biệt, network egress và data transfer giữa region có thể ảnh hưởng lớn tới chi phí.

### Resource budget

Ước lượng cho mỗi job/service:

- CPU request/limit và peak utilization;
- Heap, off-heap, direct buffer và native memory;
- Disk/local state và checkpoint storage;
- Network ingress/egress và shuffle;
- Số connection, thread và file descriptor;
- Startup/restore time;
- Headroom khi node mất hoặc rescale.

Đừng chỉ đo heap. Một pipeline có thể OOM do direct memory, native buffer hoặc container memory limit dù heap vẫn còn.

## 8. Vận hành, quan sát và khả năng hỗ trợ

Khả năng vận hành phải được xem như tiêu chí chức năng. Nếu không thể phát hiện lag, tìm node lỗi và phục hồi có kiểm soát, công cụ sẽ khó dùng trong production.

### Observability

Kiểm tra công cụ cung cấp:

- Metrics throughput, latency, lag, queue, backpressure và utilization;
- Dashboard theo job, operator, task, partition và source/sink;
- Structured logs có correlation/trace ID;
- Distributed tracing hoặc hook để tích hợp tracing;
- Execution graph, plan visualization và task state;
- Checkpoint/restore duration và failure reason;
- Data lineage/provenance khi cần audit;
- Alert rule và integration với hệ thống giám sát hiện có.

Metric cần cho biết stage nào chậm và dữ liệu đang chờ ở đâu. Một dashboard chỉ báo job RUNNING nhưng không hiển thị consumer lag hoặc checkpoint failure là chưa đủ.

### Day-2 operations

Hãy thực hiện thử các thao tác:

1. Deploy một pipeline mới;
2. Thay config không làm mất dữ liệu;
3. Scale worker hoặc parallelism;
4. Restart một worker/node;
5. Khôi phục từ checkpoint;
6. Pause/resume source;
7. Drain và shutdown graceful;
8. Nâng cấp phiên bản runtime;
9. Rollback khi release lỗi;
10. Xử lý backlog sau outage.

Ghi lại số bước thủ công, quyền cần thiết, thời gian thực hiện và điều kiện có thể gây data loss.

### Hỗ trợ và maturity

Đánh giá:

- Tài liệu chính thức và ví dụ production;
- Release cadence, security patch và end-of-life policy;
- Issue tracker, mức độ phản hồi và cộng đồng;
- Compatibility matrix giữa runtime, connector và JDK;
- Commercial support hoặc SLA nếu cần;
- Số lượng người trong tổ chức có thể vận hành;
- Khả năng tuyển dụng và đào tạo;
- Roadmap và mức độ phụ thuộc vào một vendor/maintainer.

Độ phổ biến là tín hiệu tham khảo, không phải bằng chứng công cụ phù hợp với workload.

## 9. Bảo mật, quyền riêng tư và quản trị dữ liệu

Dataflow thường đọc dữ liệu từ nhiều hệ thống rồi chuyển qua nhiều boundary. Cần khảo sát bảo mật từ source tới sink.

### Identity và access control

- Authentication cho source, sink, control plane và operator;
- Role-based access control hoặc policy tương đương;
- Least privilege cho service account;
- Secret manager và rotation;
- TLS/mTLS, certificate lifecycle và trust store;
- Audit log cho deploy, config change và data access.

### Data protection

- Encryption at rest và in transit;
- Masking/tokenization khi dữ liệu đi qua môi trường test;
- Field-level filtering hoặc policy theo classification;
- Retention, deletion và data residency;
- Backup/checkpoint encryption;
- Không ghi secret hoặc payload nhạy cảm vào log/metric.

### Supply chain và dependency security

Kiểm tra:

- SBOM và nguồn artifact;
- Chữ ký artifact/container image;
- CVE scanning và quy trình patch;
- Transitive dependency và license compatibility;
- Plugin/connector bên thứ ba;
- Quyền thực thi script hoặc custom code;
- Quy trình review và phê duyệt extension.

Với nền tảng visual/no-code, cần khảo sát ai được phép tạo flow, cài processor/plugin, truy cập credential và export dữ liệu. Giao diện kéo thả không loại bỏ rủi ro code execution hoặc data exfiltration.

### Governance và compliance

Nếu dữ liệu có yêu cầu pháp lý hoặc hợp đồng, xác định nơi lưu, thời gian giữ, quyền truy cập, lineage, audit, deletion và khả năng chứng minh quy trình xử lý. Không giả định một công cụ “enterprise-ready” tự động đáp ứng mọi policy nội bộ.

## 10. Chi phí và tổng chi phí sở hữu (TCO)

Giá license hoặc chi phí compute là một phần của tổng chi phí.

| Thành phần | Câu hỏi cần ước lượng |
| --- | --- |
| License/subscription | Community, commercial, per-node, per-core, per-job hay usage-based? |
| Compute | CPU, memory, worker, coordinator và idle capacity |
| Storage | State, checkpoint, retention, log và backup |
| Network | Egress, cross-region, shuffle và broker transfer |
| Operations | On-call, upgrade, patch, monitoring và incident |
| Development | Connector, adapter, custom operator và migration |
| Training | Đào tạo developer, operator và platform team |
| Support | Support plan, SLA, consulting và escalation |
| Migration | Chuyển pipeline, dữ liệu, state và vận hành |
| Risk | Lock-in, end-of-life, license change và thiếu nhân lực |

### Ước lượng theo workload, không theo demo

Tính chi phí ở mức average, peak và growth:

\[
TCO_{period} =
license + compute + storage + network +
operations + development + support + migration
\]

Cần so sánh cùng một khoảng thời gian và cùng giả định workload. Nếu một giải pháp managed có chi phí compute cao hơn nhưng giảm đáng kể on-call và vận hành cluster, tổng chi phí có thể thấp hơn. Ngược lại, mức phí theo throughput có thể tăng nhanh khi volume tăng.

### Chi phí ẩn

- Dữ liệu phải copy nhiều lần giữa hệ thống;
- Cluster phải chạy idle để đáp ứng peak;
- Connector thiếu tính năng nên phải tự phát triển;
- Nâng cấp gây downtime hoặc cần migration thủ công;
- Kỹ năng hiếm làm tăng chi phí tuyển dụng;
- Vendor-specific API làm tăng chi phí rời nền tảng;
- Hạn mức service hoặc network làm phát sinh kiến trúc trung gian.

## 11. Khả năng di chuyển và rủi ro lock-in

Không phải mọi lock-in đều xấu. Một dịch vụ managed có thể giảm đáng kể công sức vận hành. Điều cần làm là hiểu phần nào phụ thuộc vendor và chi phí rời đi.

### Những lớp dễ tạo lock-in

- API transformation hoặc state model đặc thù;
- Managed connector chỉ tồn tại trong một nền tảng;
- Query language hoặc visual flow definition độc quyền;
- Checkpoint/state format không thể export;
- IAM, secret và scheduler gắn chặt vào cloud provider;
- Observability, lineage hoặc catalog không có export phù hợp.

### Chiến lược giảm lock-in có chọn lọc

- Giữ business rules trong module có test độc lập;
- Dùng schema/event contract có version;
- Tách source/sink adapter khỏi transformation;
- Export pipeline definition và deployment configuration;
- Lưu tài liệu về state migration và replay;
- Dùng abstraction chung khi thực sự có nhiều implementation;
- Kiểm thử một đường export/replay hoặc migration nhỏ định kỳ.

Không tạo abstraction quá sớm chỉ để có vẻ portable. Một abstraction yếu có thể che mất capability quan trọng như event-time, state, checkpoint hoặc transaction. Chấp nhận lock-in có chủ đích khi lợi ích rõ và có kế hoạch thoát phù hợp.

## 12. Xây dựng scorecard có trọng số

Sau khi thu thập yêu cầu, hãy chuyển chúng thành tiêu chí có thể chấm điểm. Scorecard giúp nhiều người đánh giá cùng một bộ câu hỏi và ghi rõ lý do lựa chọn.

### Ví dụ trọng số khởi đầu

| Nhóm tiêu chí | Trọng số minh họa | Nội dung |
| --- | ---: | --- |
| Workload fit và semantics | 25% | Batch/stream, event time, state, ordering, recovery |
| Performance và scalability | 15% | Throughput, latency, peak, skew, resource efficiency |
| Integration và ecosystem | 15% | Source/sink, Java/JDK, schema, connector maturity |
| Operations và reliability | 15% | Observability, checkpoint, upgrade, recovery, support |
| Deployment và security | 10% | Cloud/on-prem, IAM, network, data residency |
| Cost/TCO | 10% | License, compute, storage, operations và support |
| Portability và exit risk | 5% | Export, migration, lock-in |
| Developer experience | 5% | API, documentation, testing, learning curve |

Trọng số chỉ là ví dụ. Nếu hệ thống có yêu cầu compliance nghiêm ngặt, tăng trọng số security; nếu workload là low-latency trading, tăng trọng số latency/correctness; nếu đội ngũ nhỏ, tăng trọng số vận hành và support.

### Thang điểm

| Điểm | Ý nghĩa |
| ---: | --- |
| 0 | Không đáp ứng hoặc không có bằng chứng |
| 1 | Đáp ứng rất hạn chế, cần workaround lớn |
| 2 | Đáp ứng một phần, có rủi ro đáng kể |
| 3 | Đáp ứng yêu cầu chính với cấu hình hợp lý |
| 4 | Đáp ứng tốt, có bằng chứng và vận hành rõ |
| 5 | Đáp ứng rất tốt, đã kiểm chứng trong điều kiện tương đương production |

Điểm không có bằng chứng không nên tự động nhận điểm trung bình. Ghi là “chưa xác minh” và đưa vào danh sách PoC hoặc câu hỏi cho vendor/community.

### Công thức điểm tổng

\[
Score = \sum_{i=1}^{n} weight_i \times rating_i
\]

Chuẩn hóa trọng số thành phần thập phân và rating theo thang 0–5. Có thể quy đổi về 100 điểm để dễ trình bày. Tuy nhiên, điểm tổng không được phép che khuất một tiêu chí bắt buộc bị fail.

### Hard gate trước khi chấm tổng

Một số điều kiện phải đạt trước:

- Hỗ trợ semantics correctness bắt buộc;
- Có connector hoặc phương án tích hợp khả thi cho source/sink quan trọng;
- Chạy được trên môi trường và JDK được phép;
- Đáp ứng security/data residency;
- Có cách phục hồi trong RTO/RPO yêu cầu;
- Chi phí nằm trong ngân sách được duyệt;
- Có owner và năng lực vận hành.

Nếu một công cụ fail hard gate, không nên để điểm tốt ở documentation hoặc developer experience bù lại.

### Ví dụ scorecard đã chuẩn hóa

Giả sử ba lựa chọn A, B, C đã qua hard gate:

| Nhóm | Weight | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Workload fit | 0.25 | 5 | 4 | 3 |
| Performance | 0.15 | 4 | 5 | 3 |
| Integration | 0.15 | 3 | 4 | 5 |
| Operations | 0.15 | 3 | 4 | 4 |
| Deployment/security | 0.10 | 4 | 4 | 3 |
| TCO | 0.10 | 3 | 4 | 5 |
| Portability | 0.05 | 4 | 3 | 4 |
| Developer experience | 0.05 | 4 | 4 | 5 |
| **Tổng / 5** | **1.00** | **3.85** | **4.10** | **3.80** |

Điểm này chỉ minh họa cách tính, không đại diện cho sản phẩm thật. Cần đính kèm bằng chứng cho từng điểm, ví dụ benchmark, PoC, tài liệu chính thức, support response hoặc ước lượng TCO.

### Confidence và risk riêng với score

Ngoài điểm, ghi confidence:

- High: đã kiểm thử trên workload gần production;
- Medium: có tài liệu và PoC nhỏ;
- Low: chỉ có claim hoặc chưa xác minh.

Một công cụ 4,2 điểm với confidence thấp có thể là lựa chọn rủi ro hơn công cụ 4,0 điểm đã được kiểm chứng.

## 13. Thiết kế PoC có thể so sánh công bằng

PoC phải kiểm chứng các giả thuyết quan trọng nhất, không chỉ chạy một demo thành công.

### Chọn workload đại diện

PoC nên có:

- Source và sink giống production hoặc adapter tương đương;
- Payload size và schema gần thực tế;
- Transformation có join/aggregate/state nếu workload cần;
- Phân bố key và burst giống thực tế;
- Lỗi, duplicate, late event và retry;
- Mục tiêu throughput, latency, recovery và resource budget;
- Số subscriber/consumer và fan-out nếu có.

### Giữ điều kiện benchmark tương đương

Khi so sánh hai công cụ, cố định:

1. Dataset và data distribution;
2. CPU/memory/network quota;
3. Parallelism và số node;
4. Source/sink và vị trí network;
5. Semantics correctness;
6. Warm-up, thời gian chạy và số lần lặp;
7. Logging/metrics overhead;
8. Phiên bản runtime và connector;
9. Cách tính latency/throughput;
10. Chi phí hạ tầng được tính vào kết quả.

Không so sánh một giải pháp chạy trên cluster lớn với giải pháp khác chạy trên một máy nhỏ rồi kết luận dựa trên throughput thô.

### Ma trận kiểm thử PoC

| Test | Mục tiêu | Kết quả cần lưu |
| --- | --- | --- |
| Functional | Output đúng với input chuẩn | Record count, checksum, assertion |
| Peak throughput | Xử lý tải đỉnh | Records/s, bytes/s, CPU/memory |
| Tail latency | Kiểm tra p95/p99 | End-to-end latency và queue wait |
| Burst | Hấp thụ burst ngắn | Buffer growth, pause, drop, drain time |
| Slow consumer | Kiểm tra backpressure | Lag, demand, rejection, memory |
| Data skew | Kiểm tra hot key | Per-partition throughput và max lag |
| Failure injection | Node/source/sink lỗi | Recovery time, duplicate/loss |
| Checkpoint restore | Khôi phục state | Restore time, state correctness |
| Replay/backfill | Chạy lại dữ liệu | Idempotency, cost, output consistency |
| Upgrade/rollback | Vận hành phiên bản | Downtime, migration và rollback path |
| Security | Xác minh policy | Auth, secret, TLS, audit |
| Cost | Tính chi phí tương đương | Cost per million events hoặc per workload period |

### Không để PoC trở thành sản phẩm thu nhỏ

PoC chỉ nên kiểm tra các giả thuyết có ảnh hưởng đến quyết định. Không cần xây toàn bộ dashboard hoặc automation nếu câu hỏi chính là engine có đáp ứng event-time và checkpoint không. Nhưng các rủi ro hard gate phải được kiểm chứng trước khi quyết định.

## 14. Ví dụ chọn công cụ theo các tình huống

Các tình huống dưới đây minh họa cách dùng tiêu chí. Đây không phải khuyến nghị tuyệt đối; lựa chọn cuối phụ thuộc quy mô, semantics, kỹ năng và môi trường cụ thể.

### Tình huống A: xử lý bất đồng bộ trong một service Java

Yêu cầu: một service nhận request, gọi nhiều API song song, ghép kết quả, áp dụng timeout và giới hạn concurrency. Không cần state phân tán, replay hoặc event-time window.

Hướng khảo sát:

- `CompletableFuture` nếu cần composition bất đồng bộ trong JDK;
- `Flow`/Reactive Streams hoặc Reactor/RxJava nếu cần demand và operator composition;
- Executor có queue bounded, timeout, cancellation và bulkhead;
- Observability và integration với HTTP client hiện có.

Một distributed stream engine có thể quá nặng cho phạm vi này. Nhưng nếu sau đó xuất hiện yêu cầu durable stream processing, stateful window hoặc multi-node recovery, cần đánh giá lại kiến trúc.

### Tình huống B: xử lý event stateful trên nhiều node

Yêu cầu: event liên tục từ broker, keyed aggregation, event-time window, late data, checkpoint và recovery sau node failure.

Hướng khảo sát:

- Stream processing engine có stateful operator, event-time, watermark và checkpoint;
- Connector source/sink có offset/transaction semantics;
- Rescaling và state migration;
- Backpressure, skew, savepoint/checkpoint và restore test;
- Operational model của cluster hoặc managed service.

Không dùng một thư viện reactive trong-process làm giải pháp duy nhất nếu yêu cầu phân tán và phục hồi state nằm ngoài khả năng của nó.

### Tình huống C: đồng bộ dữ liệu giữa nhiều hệ thống

Yêu cầu: lấy dữ liệu từ database/API/file, route, transform nhẹ, theo dõi provenance và quản lý flow qua giao diện.

Hướng khảo sát:

- Data integration platform như Apache NiFi;
- Connector coverage, credential management và provenance;
- Backpressure/queue per connection, prioritization và retry;
- Version control/deployment của flow;
- Quyền tạo processor và giới hạn custom code.

Nếu logic cần join stateful phức tạp hoặc analytics event-time, có thể kết hợp integration platform với stream engine.

### Tình huống D: điều phối pipeline batch nhiều bước

Yêu cầu: mỗi ngày chạy extract, validate, transform, publish; phụ thuộc giữa job, retry, lịch chạy, alert và backfill.

Hướng khảo sát:

- Workflow orchestrator như Apache Airflow hoặc scheduler tương đương;
- Dependency graph, retry, SLA, backfill, secret và audit;
- Idempotency của task;
- Log/artifact retention và tích hợp data catalog;
- Cách task thực thi: container, Spark job, Beam runner hoặc service khác.

Orchestrator điều phối job; không nên nhầm nó với engine xử lý event liên tục.

### Tình huống E: pipeline edge với mạng không ổn định

Yêu cầu: gateway có CPU/RAM hạn chế, có thể mất kết nối cloud, cần buffer cục bộ và đồng bộ lại khi online.

Hướng khảo sát:

- Runtime footprint và dependency;
- Durable local spool, disk budget và retention;
- Retry/backoff khi reconnect;
- Schema/version compatibility;
- Remote update, certificate rotation và quản trị thiết bị;
- Data loss khi mất điện hoặc storage đầy.

Một engine phân tán đầy đủ có thể không phù hợp trên edge; cần cân nhắc agent nhẹ và broker trung tâm.

## 15. Quy trình khảo sát từ đầu đến quyết định

Một quy trình có thể lặp lại cho mỗi dự án:

```mermaid
flowchart TD
    A["1. Describe workload and constraints"] --> B["2. Define semantics and hard gates"]
    B --> C["3. Classify tool categories"]
    C --> D["4. Build shortlist"]
    D --> E["5. Review docs, support and risks"]
    E --> F["6. Run representative PoC"]
    F --> G["7. Scorecard and TCO"]
    G --> H{"Hard gates pass?"}
    H -->|No| I["Reject or redesign requirements"]
    H -->|Yes| J["Architecture decision record"]
    J --> K["Pilot and production readiness"]
```

### Bước 1: xác định yêu cầu và giả định

Ghi workload, SLA, data semantics, môi trường, security và người sở hữu. Đánh dấu giả định chưa xác minh.

### Bước 2: xác định hard gates

Ví dụ: phải chạy on-premises, Java 17, không gửi dữ liệu ra ngoài region, hỗ trợ checkpoint và restore dưới 5 phút.

### Bước 3: chọn đúng category

Quyết định đang tìm API trong process, stream engine, integration platform, broker hay orchestrator. Có thể cần một tổ hợp thay vì một công cụ duy nhất.

### Bước 4: tạo shortlist nhỏ

Chọn 2–4 lựa chọn có khả năng đáp ứng hard gates. Ghi rõ vì sao mỗi lựa chọn nằm trong shortlist và điểm nào còn chưa chắc chắn.

### Bước 5: nghiên cứu tài liệu và support

Kiểm tra compatibility, connector, deployment, license, upgrade path, issue history và support. Phân biệt tính năng đã phát hành với roadmap hoặc plugin thử nghiệm.

### Bước 6: chạy PoC

Chạy đúng workload đại diện và test failure/recovery. Lưu code, config, dataset, command, metrics và kết quả để người khác lặp lại.

### Bước 7: chấm scorecard và TCO

Chỉ chấm điểm dựa trên evidence. Tính chi phí cùng kỳ, cùng workload và nêu confidence/risk.

### Bước 8: ghi quyết định kiến trúc

Ghi lựa chọn, phương án thay thế, lý do, giả định, trade-off, risk owner và trigger cần đánh giá lại.

## 16. Architecture Decision Record cho lựa chọn công cụ

Một ADR ngắn nên lưu:

| Mục | Nội dung |
| --- | --- |
| Context | Bài toán, workload, constraints và lý do phải chọn |
| Decision | Công cụ/phiên bản/category được chọn và phạm vi sử dụng |
| Alternatives | Các lựa chọn đã khảo sát |
| Evidence | PoC, benchmark, tài liệu, support và TCO |
| Trade-offs | Điều được cải thiện và điều phải đánh đổi |
| Risks | Lock-in, skills, security, capacity, recovery |
| Mitigations | Biện pháp giảm rủi ro và owner |
| Revisit triggers | Điều kiện phải đánh giá lại |

Ví dụ trigger:

- Volume vượt gấp đôi capacity dự kiến;
- RTO/RPO thay đổi;
- Connector quan trọng bị ngừng hỗ trợ;
- JDK hoặc platform bắt buộc nâng major version;
- License hoặc support policy thay đổi;
- Team không còn duy trì được runtime;
- Workload chuyển từ batch sang low-latency streaming.

ADR giúp tổ chức tránh khảo sát lại từ đầu và làm rõ vì sao một trade-off được chấp nhận.

## 17. Các sai lầm thường gặp khi khảo sát

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chọn công cụ trước khi mô tả workload | Chọn sai category | Viết workload profile và hard gates trước |
| So sánh API với distributed engine | Kết luận sai về capability/chi phí | Phân loại theo layer |
| Chỉ xem benchmark marketing | Không phản ánh data shape và semantics thật | PoC với dataset, skew và failure đại diện |
| Chỉ đo throughput | Bỏ qua p99, queueing và correctness | Đo throughput, latency, recovery và cost |
| Bỏ qua connector maturity | Tự phát triển adapter và gánh maintenance | Test connector và release compatibility |
| Tin claim exactly-once chung chung | Có thể duplicate ở sink hoặc side effect | Kiểm tra end-to-end transaction boundary |
| Không test restore/rescale | Rủi ro khi production failure | Đo checkpoint, restore và state migration |
| Chỉ tính license | Đánh giá thấp TCO | Tính compute, ops, support, migration |
| Bỏ qua kỹ năng đội ngũ | Khó trực ca và nâng cấp | Đánh giá skills, training và support |
| Cố portable mọi thứ | Mất capability và tăng abstraction | Chấp nhận lock-in có chủ đích, có exit plan |
| Dùng score tổng để che hard gate fail | Chọn giải pháp không khả thi | Hard gate trước weighted score |
| Không ghi lại giả định | Quyết định khó xem xét lại | Lưu ADR và revisit triggers |

## 18. Checklist trước khi đề xuất công cụ

### Bài toán và semantics

- [ ] Workload profile có volume, peak, burst và payload size.
- [ ] Batch/stream/request/incremental đã được xác định.
- [ ] Ordering, event time, late data và duplicate policy rõ ràng.
- [ ] State, checkpoint, replay và recovery requirements được ghi.
- [ ] Side effect, idempotency và sink guarantee được xác định.

### Kiến trúc và tích hợp

- [ ] Đã phân loại đúng category công cụ.
- [ ] Source/sink connectors đã được kiểm tra bằng PoC.
- [ ] JDK, framework và dependency compatibility đã xác minh.
- [ ] Parallelism, partitioning, skew và state migration được xem xét.
- [ ] Topology và network boundary đã được vẽ.

### Môi trường và vận hành

- [ ] Deployment model phù hợp cloud/on-prem/edge.
- [ ] Resource budget gồm heap, off-heap, disk và network.
- [ ] Metrics, logs, tracing, lag và backpressure có thể quan sát.
- [ ] Deploy, upgrade, rollback, shutdown và recovery đã thử.
- [ ] Có owner, support và năng lực trực ca.

### Security, cost và quyết định

- [ ] IAM, secrets, TLS, audit và data residency được xác minh.
- [ ] Dependency/license/supply-chain risk được xem xét.
- [ ] TCO tính đủ license, compute, storage, network và operations.
- [ ] Lock-in, export/migration và exit plan được ghi.
- [ ] Scorecard có evidence, confidence và hard gates.
- [ ] ADR lưu alternatives, trade-offs và revisit triggers.

## 19. Bài tập tự kiểm tra

**Câu 1.** Vì sao không nên so sánh trực tiếp một thư viện Reactive Streams với Apache Flink chỉ bằng throughput?

*Đáp án:* Chúng thuộc các lớp khác nhau. Thư viện reactive thường cung cấp composition/backpressure trong ứng dụng; Flink là runtime phân tán có stateful processing và recovery. Cần so sánh theo category và capability cần thiết.

**Câu 2.** Một pipeline chỉ cần xử lý request bất đồng bộ trong một JVM, không cần replay hay state phân tán. Những tiêu chí nào nên ưu tiên?

*Đáp án:* API composition, executor/concurrency control, deadline/cancellation, integration với client hiện có, memory/latency, observability và khả năng vận hành đơn giản.

**Câu 3.** Vì sao benchmark với key phân bố đều có thể gây hiểu lầm?

*Đáp án:* Production có thể có hot key/data skew khiến một partition chậm hơn nhiều. Cần dùng phân bố dữ liệu thực tế hoặc worst-case đại diện.

**Câu 4.** Công cụ có claim exactly-once. Cần kiểm tra gì trước khi tin claim đó?

*Đáp án:* Xác định phạm vi guarantee, source offset, operator state, checkpoint, sink transaction/idempotency và side effect bên ngoài.

**Câu 5.** Tại sao TCO cần bao gồm vận hành và kỹ năng đội ngũ?

*Đáp án:* Cluster/license chỉ là một phần. On-call, upgrade, incident, training, connector maintenance và support có thể chiếm phần lớn chi phí vòng đời.

**Câu 6.** Khi nào một lựa chọn có điểm score tổng cao vẫn phải bị loại?

*Đáp án:* Khi fail hard gate như security, data residency, correctness, recovery SLA, compatibility hoặc ngân sách bắt buộc.

**Câu 7.** PoC cho stream engine cần có những failure test nào?

*Đáp án:* Source/sink failure, worker/node restart, checkpoint restore, late/duplicate event, backpressure, slow consumer, skew và replay.

**Câu 8.** Vì sao ADR cần ghi revisit trigger?

*Đáp án:* Giúp biết khi nào giả định ban đầu không còn đúng, chẳng hạn volume, SLA, license, JDK hoặc connector thay đổi.

## Ghi nhớ

Khảo sát công cụ dataflow bắt đầu bằng workload và semantics, sau đó phân loại đúng nhóm công cụ trước khi so sánh. Hãy kiểm tra khả năng xử lý, state/recovery, connector, môi trường triển khai, vận hành, bảo mật, kỹ năng và TCO. Dùng hard gates để loại lựa chọn không khả thi, scorecard để so sánh trade-off và PoC để xác minh những giả thuyết có rủi ro cao.

Không có một công cụ tốt nhất cho mọi bài toán. Một service Java nhỏ, một pipeline event-time phân tán, một nền tảng tích hợp dữ liệu và một workflow batch có thể cần các lớp công cụ khác nhau. Quyết định tốt là quyết định có evidence, có người chịu trách nhiệm, có trade-off được chấp nhận và có trigger để đánh giá lại khi workload hoặc môi trường thay đổi.
