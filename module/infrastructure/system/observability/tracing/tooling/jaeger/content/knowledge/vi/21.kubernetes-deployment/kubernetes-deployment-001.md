# Chọn mô hình all-in-one hoặc tách collector, query và ingester

Khi triển khai Jaeger v2 trên Kubernetes, quyết định đầu tiên là gom các vai trò vào một tiến trình hay tách chúng thành những workload độc lập. Mô hình all-in-one dễ dựng, ít thành phần và phù hợp cho phát triển hoặc thử nghiệm. Mô hình tách collector, query và ingester giúp mở rộng từng đường xử lý, cô lập sự cố và phân bổ tài nguyên theo tải thực tế. Đổi lại, nó cần cấu hình, networking, giám sát và vận hành nhiều thành phần hơn.

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector: receiver tiếp nhận OTLP, processor xử lý span và exporter chuyển dữ liệu tới storage. Phần truy vấn đọc dữ liệu từ backend để phục vụ Jaeger API và UI. Trong một số kiến trúc, Kafka được đặt giữa collector và storage; khi đó một vai trò ingester tiêu thụ message từ Kafka rồi ghi vào backend. Ingester là nhánh kiến trúc có điều kiện, không phải thành phần bắt buộc của mọi triển khai.

Bài viết giúp chọn topology phù hợp với quy mô và yêu cầu sẵn sàng, hiểu luồng dữ liệu của từng mô hình, rồi triển khai chúng bằng các workload Kubernetes có thể mở rộng và phục hồi độc lập.

## 1. Phân biệt các vai trò trong kiến trúc

Trước khi chọn topology, cần xác định nhiệm vụ của từng vai trò:

- **Collector:** nhận trace qua OTLP/gRPC hoặc OTLP/HTTP, chạy processor như batch, memory limiter hoặc sampling nếu được cấu hình, rồi export span tới storage hoặc Kafka.
- **Query:** cung cấp API tìm kiếm, tải trace theo ID và dữ liệu phục vụ Jaeger UI. Query đọc từ storage backend.
- **Ingester:** tiêu thụ trace từ Kafka và ghi vào storage. Vai trò này chỉ cần khi kiến trúc dùng Kafka làm buffer hoặc message bus giữa ingestion và storage.
- **Storage:** backend lưu trace và metadata, có thể là OpenSearch/Elasticsearch hoặc backend khác được phiên bản Jaeger hỗ trợ.
- **UI:** giao diện người dùng; thường được phục vụ cùng Query API hoặc qua ingress/reverse proxy tùy bản triển khai.

Jaeger v2 dùng cấu hình dựa trên OpenTelemetry Collector. Tên component, extension, receiver và exporter phải có trong distribution đang chạy. Một số topology là cách phân vai triển khai: có thể dùng cùng image nhưng cấu hình process khác nhau, hoặc dùng chart/manifests tách workload nếu bản phát hành hỗ trợ. Không nên giả định mọi bản Jaeger v2 đều có một binary hoặc container riêng tên collector, query và ingester với cùng giao diện cấu hình.

## 2. Mô hình all-in-one

All-in-one gom các chức năng cần thiết vào một tiến trình hoặc một workload: nhận trace, xử lý, ghi storage và phục vụ truy vấn. Trong môi trường nhỏ, một pod có thể vừa nhận OTLP vừa chạy Query API, cùng dùng một backend storage được cấu hình.

```mermaid
flowchart TB
    A["Ứng dụng có OpenTelemetry SDK"] -->|OTLP| B["Jaeger v2 all-in-one"]
    B --> C["Receiver / processors"]
    C --> D["Storage exporter"]
    D --> E["Storage backend"]
    E --> F["Query API"]
    F --> G["Jaeger UI"]
```

Ưu điểm:

- Cài đặt và cấu hình đơn giản, ít Deployment và Service.
- Ít hop mạng giữa các vai trò.
- Dễ chạy trong laptop, namespace development hoặc môi trường demo.
- Dễ kiểm tra luồng OTLP từ ứng dụng đến giao diện.
- Chi phí vận hành ban đầu thấp.

Giới hạn:

- Collector và Query chia sẻ CPU, RAM và vòng đời pod.
- Một pod lỗi có thể đồng thời làm gián đoạn ingestion và truy vấn.
- Khó scale riêng ingestion khi trace tăng nhưng query không tăng.
- Rolling update hoặc restart có thể làm gián đoạn mọi chức năng trong pod.
- Nếu dùng storage trong bộ nhớ, dữ liệu có thể mất khi pod restart và không phù hợp cho lưu trữ production.
- Nếu kết nối storage ngoài, backend vẫn có thể bền vững nhưng tiến trình all-in-one vẫn là điểm lỗi chung cho ingestion và Query.

All-in-one không đồng nghĩa bắt buộc dùng in-memory storage. Có thể cấu hình storage ngoài nếu distribution hỗ trợ. Tuy nhiên, một pod duy nhất vẫn là điểm nghẽn và điểm lỗi cho các chức năng được gom trong đó.

## 3. Khi nào all-in-one là lựa chọn hợp lý?

All-in-one phù hợp khi mục tiêu chính là học, phát triển, demo hoặc kiểm thử một luồng trace nhỏ. Ví dụ, nhóm phát triển muốn chạy một Jaeger trong namespace `dev`, gửi OTLP từ ứng dụng thử nghiệm và mở trace trong UI. Một Deployment duy nhất giúp giảm thời gian dựng môi trường và tránh phải vận hành Kafka hoặc nhiều dịch vụ phụ trợ.

Có thể cân nhắc all-in-one khi:

- Lưu lượng trace thấp và có thể giới hạn tài nguyên.
- Không yêu cầu HA cho giao diện hoặc ingestion.
- Dữ liệu chỉ phục vụ kiểm tra ngắn hạn.
- Có thể chấp nhận mất dữ liệu khi pod restart nếu dùng storage tạm.
- Một nhóm nhỏ quản lý toàn bộ môi trường.
- Chưa cần scale collector và query độc lập.

Không nên dùng all-in-one làm mặc định production chỉ vì triển khai nhanh. Khi ingestion tăng, Query search nặng hoặc cần bảo trì độc lập, hai hoạt động sẽ cạnh tranh cùng CPU, heap và network. Nếu dùng storage bền vững ngoài pod, vẫn phải có chiến lược HA cho tiến trình Jaeger và backend.

## 4. Mô hình tách collector và query, ghi trực tiếp vào storage

Trong mô hình này, collector và Query chạy thành workload riêng. Collector nhận OTLP và ghi trace trực tiếp vào storage; Query đọc cùng storage để phục vụ UI. Đây là cách tách đơn giản nhất cho production khi không cần Kafka buffer.

```mermaid
flowchart TB
    A["Ứng dụng"] -->|OTLP| B["Kubernetes Service: Collector"]
    B --> C["Collector replicas"]
    C --> D["Storage backend"]
    D --> E["Query replicas"]
    E --> F["Ingress / Jaeger UI"]
```

Collector có thể scale theo số span/giây, kích thước batch và áp lực export. Query có thể scale theo số người dùng, độ rộng truy vấn, latency backend và yêu cầu giao diện. Một Service ổn định phân phối OTLP tới các collector pod; Service hoặc ingress khác đưa truy vấn tới Query.

Ưu điểm:

- Ingestion và truy vấn có tài nguyên riêng.
- Có thể nâng cấp hoặc scale collector mà không restart Query.
- Query không phải cạnh tranh trực tiếp với collector trong cùng pod.
- Có thể áp dụng HPA, resource requests/limits và PDB khác nhau.
- Dễ giới hạn quyền mạng: ứng dụng chỉ cần gửi tới collector; người dùng chỉ cần truy cập Query/UI.

Đánh đổi:

- Nhiều Deployment, Service và cấu hình hơn.
- Collector replicas có thể cùng ghi vào một backend; storage phải chịu tổng throughput.
- Nếu storage chậm, collector queue và retry vẫn có thể đầy.
- Query replicas không làm backend tự mở rộng; search vẫn bị giới hạn bởi storage.
- Cần đảm bảo mọi collector và Query dùng schema, index prefix và backend tương thích.

## 5. Khi nào cần thêm ingester và Kafka?

Kafka hữu ích khi cần tách tốc độ nhận trace khỏi tốc độ ghi storage, hấp thụ burst hoặc cho phép consumer xử lý lại dữ liệu trong retention. Trong mô hình này, collector ghi message vào Kafka thay vì ghi trực tiếp vào storage. Ingester tiêu thụ topic rồi chuyển span vào storage.

```mermaid
flowchart LR
    A["Ứng dụng"] -->|OTLP| B["Collector replicas"]
    B -->|Kafka exporter| C["Kafka topic"]
    C --> D["Ingester consumer group"]
    D --> E["Storage backend"]
    E --> F["Query replicas"]
    F --> G["Jaeger UI"]
```

Ingester có vai trò rõ ràng khi Kafka nằm trên đường dữ liệu. Nó giúp:

- Tách ingestion khỏi tốc độ indexing của backend.
- Hấp thụ gián đoạn storage trong giới hạn retention và dung lượng Kafka.
- Scale consumer theo partition và tốc độ ghi.
- Replay message khi cần phục hồi, nếu dữ liệu còn trong retention.
- Cô lập áp lực từ backend khỏi collector nhận OTLP trong một khoảng thời gian.

Kafka và ingester tạo thêm chi phí cùng failure mode:

- Cần vận hành broker, replication, partition, retention và ACL.
- Có thêm network hop và độ trễ trước khi trace được ghi vào storage.
- Consumer lag có thể tăng nếu storage không theo kịp.
- Replay theo at-least-once có thể tạo duplicate nếu sink không idempotent.
- Kafka retention hết hạn trước khi storage phục hồi có thể làm mất dữ liệu chưa được ingest.
- Cần theo dõi cả producer errors, broker health, consumer lag và storage exporter failures.

Không thêm Kafka chỉ để “có độ bền”. Nếu lưu lượng nhỏ, storage ghi trực tiếp ổn định và không cần replay, Kafka có thể làm hệ thống phức tạp hơn mà không đem lại lợi ích tương xứng. Hãy chọn dựa trên yêu cầu RPO/RTO, burst, thời gian storage có thể gián đoạn và năng lực vận hành broker.

## 6. So sánh ba topology

| Tiêu chí | All-in-one | Collector + Query | Collector + Kafka + Ingester + Query |
|---|---|---|---|
| Thành phần | Ít nhất | Trung bình | Nhiều nhất |
| Đường ghi | Trong cùng workload | Collector ghi storage trực tiếp | Collector ghi Kafka, ingester ghi storage |
| Độ trễ tới Query | Thường thấp hơn do ít hop | Phụ thuộc storage và refresh | Thêm độ trễ Kafka và consumer |
| Scale ingestion riêng | Không thuận tiện | Có | Có |
| Buffer khi storage gián đoạn | Phụ thuộc queue trong collector | Queue/retry của collector | Kafka retention và consumer lag |
| Replay | Hạn chế theo queue | Hạn chế theo queue | Có thể replay từ Kafka |
| Vận hành | Đơn giản | Vừa phải | Phức tạp hơn |
| Trường hợp phù hợp | Dev/test/demo | Production thông thường | Lưu lượng lớn, burst hoặc cần decoupling |

Chọn topology nhỏ nhất đáp ứng yêu cầu. Tách collector và Query thường là bước tiến hợp lý khi chuyển từ thử nghiệm sang production. Chỉ thêm Kafka/ingester khi cần buffer bền vững, tách tải hoặc replay và tổ chức có thể vận hành thêm broker.

## 7. Thiết kế Kubernetes workload cho all-in-one

Một all-in-one có thể chạy bằng Deployment và Service. ConfigMap chứa cấu hình Jaeger v2 không nhạy cảm; Secret chứa thông tin xác thực storage hoặc chứng chỉ. Service expose cổng OTLP và Query theo đúng component được bật trong bản build.

Các thành phần Kubernetes thường dùng:

- **Deployment:** quản lý pod và rollout.
- **Service:** tạo endpoint ổn định cho OTLP và Query.
- **ConfigMap:** lưu cấu hình pipeline, endpoint và tên component.
- **Secret:** lưu password, token và TLS key.
- **Ingress hoặc Gateway API:** cung cấp đường truy cập UI/API từ bên ngoài.
- **NetworkPolicy:** giới hạn workload nào được gửi OTLP hoặc gọi Query.
- **PodDisruptionBudget:** có thể dùng nếu chạy nhiều replica; một replica đơn không tạo HA.

Một Deployment duy nhất dễ triển khai nhưng phải có resource requests/limits phù hợp. Nếu bật cả ingest và query, tải search có thể ảnh hưởng khả năng nhận trace. Đối với demo, có thể dùng một replica và storage tạm; với production, không dựa vào cấu hình demo đó để bảo đảm dữ liệu.

## 8. Thiết kế Kubernetes workload cho mô hình tách vai trò

Với collector và Query tách riêng, thường tạo các Deployment và Service độc lập:

- `jaeger-collector`: nhận OTLP và export trace.
- `jaeger-query`: phục vụ API/UI và truy vấn storage.
- `jaeger-ui`: chỉ cần workload riêng nếu distribution hoặc cách đóng gói UI yêu cầu.
- `jaeger-ingester`: chỉ có khi dùng Kafka buffer; đọc topic và ghi storage.

Tên resource chỉ là ví dụ. Dùng naming convention và chart của tổ chức, nhưng giữ rõ chức năng và endpoint.

Collector Service có thể là ClusterIP nội bộ để ứng dụng trong cluster gửi OTLP. Nếu có workload ngoài cluster, dùng gateway/ingress hoặc load balancer được bảo vệ bằng TLS và authentication phù hợp. Query Service chỉ nên mở ra ingress cần thiết; không expose cổng quản trị hoặc backend storage ra Internet.

Mỗi role có ConfigMap hoặc config profile riêng để bật đúng receiver, pipeline, exporter và extension. Tránh dùng một file cấu hình lớn rồi vô tình bật cả receiver và Query ở mọi pod. Cấu hình cần thống nhất storage backend, schema, resource limits và phiên bản component.

## 9. Cấu hình theo role trong Jaeger v2

Jaeger v2 dựa trên cấu hình OpenTelemetry Collector. Một cấu hình có thể khai báo receivers, processors, exporters, extensions và service pipelines. Khi triển khai tách role, cần xác định component nào được khởi chạy trong từng workload theo cách mà distribution hỗ trợ.

Ví dụ sơ đồ trách nhiệm cấu hình:

| Role | Thành phần logic | Kết nối chính |
|---|---|---|
| Collector | OTLP receiver, processors, storage exporter hoặc Kafka exporter | Ứng dụng → Collector → Storage/Kafka |
| Ingester | Kafka receiver/consumer, processors cần thiết, storage exporter | Kafka → Ingester → Storage |
| Query | Query extension/API và storage reader | Storage → Query → UI |
| All-in-one | Các thành phần cần thiết của collector và query trong cùng process | OTLP → Process → Storage → Query |

Không sao chép một cấu hình YAML mẫu giữa các phiên bản mà không kiểm tra component có được đóng gói hay không. Một số cấu hình Jaeger v2 dùng extension storage hoặc Query riêng; tên component và schema có thể thay đổi theo bản phân phối. Xác minh bằng cấu hình và tài liệu đúng release, sau đó kiểm tra log khởi động để chắc chắn role chỉ bật các thành phần cần thiết.

Nếu dùng chung storage backend, collector và Query phải tham chiếu cùng backend logic và index prefix. Nếu ingester ghi vào một cluster nhưng Query đọc cluster khác, dữ liệu có thể ghi thành công nhưng không xuất hiện trong UI.

## 10. Scale collector độc lập

Collector thường scale theo ingestion rate, kích thước span, processor CPU và throughput storage exporter. Kubernetes HPA có thể dựa trên CPU/memory hoặc custom metrics như accepted spans, queue utilization và export latency nếu hệ thống metrics hỗ trợ.

Khi scale collector:

- Dùng Service để phân phối OTLP tới các pod khỏe.
- Đặt resource requests/limits để scheduler và HPA có cơ sở hoạt động.
- Cấu hình readiness/liveness phù hợp với khả năng khởi động và health endpoint của bản Jaeger.
- Dùng termination grace period để tiến trình có thời gian flush queue và dừng nhận request.
- Theo dõi exporter queue, retry, refused spans và backend bulk rejection.
- Kiểm tra sampling/processor state nếu dùng tail sampling; các span cùng trace có thể cần được định tuyến tới cùng instance hoặc một tầng tập trung phù hợp.

Scale collector không làm storage tự tăng throughput. Nếu collector tăng từ 3 lên 10 replica trong khi backend đã bão hòa, số bulk request có thể tăng và lỗi 429/5xx nhiều hơn. Scale dựa trên điểm nghẽn thực tế; khi storage là bottleneck, cần tăng năng lực backend, điều chỉnh batch/concurrency hoặc thêm buffer nếu kiến trúc cần.

## 11. Scale Query và bảo vệ storage

Query workload khác collector. Người dùng có thể chạy truy vấn rộng, tải trace lớn hoặc mở nhiều trang cùng lúc. Query replicas giúp phân phối request API và tăng khả năng sẵn sàng của tầng query, nhưng mọi replica vẫn đọc cùng storage backend.

Cần theo dõi:

- Query request rate và p95/p99 latency.
- Số truy vấn đồng thời và lỗi theo status.
- Storage search latency, thread pool và heap.
- Khoảng thời gian tìm kiếm trung bình và số index/shard được truy cập.
- Kích thước trace trả về và response size.
- Cache hit nếu phiên bản và backend hỗ trợ.

Đặt timeout và giới hạn truy vấn hợp lý. Một Query replica không nên có quyền ghi vào index nếu chỉ cần đọc. Có thể dùng role backend chỉ đọc cho Query và role ghi riêng cho Collector/Ingester nếu storage plugin hỗ trợ. Tách quyền giảm phạm vi ảnh hưởng khi credential bị lộ.

Nếu Query chậm, không mặc định tăng số Query pod. Khi storage search latency là điểm nghẽn, thêm Query replicas có thể làm tăng concurrency và khiến backend quá tải hơn. Hãy xác định request bị chậm ở API, network hay backend.

## 12. Scale ingester và Kafka consumer group

Trong mô hình có Kafka, ingester scale theo số partition, consumer lag, kích thước message và tốc độ storage. Một consumer group chỉ có thể phân phối mỗi partition cho một consumer tại một thời điểm; tăng số pod vượt số partition không nhất thiết tăng throughput.

Cần cân nhắc:

- Số partition đủ cho mức song song dự kiến nhưng không quá lớn gây overhead.
- Consumer concurrency phù hợp với khả năng ghi storage.
- `max.poll.interval.ms` và thời gian xử lý batch để tránh rebalance ngoài ý muốn.
- Commit offset sau khi xử lý thành công theo semantics của receiver.
- Retry/backoff và hành vi khi bulk response có partial failure.
- Idempotency hoặc khả năng chịu duplicate khi replay.
- Retention đủ dài để storage có thời gian phục hồi.

Nếu consumer lag tăng liên tục, xác định storage throughput hay consumer capacity là giới hạn. Tăng consumer khi số partition không đủ sẽ không tăng mức song song. Tăng partition có thể ảnh hưởng phân phối key và thứ tự message; lên kế hoạch thay đổi trước khi làm trong production.

## 13. High availability, rollout và disruption

All-in-one một replica có một điểm lỗi chung. Nếu cần HA, có thể chạy nhiều replica nhưng phải xác nhận cách storage, Query và collector được cấu hình, cũng như không có state cục bộ không chia sẻ. Với mô hình tách vai trò, có thể triển khai nhiều collector và Query replicas, đặt pod trên node/zone khác nhau bằng topology spread hoặc anti-affinity.

Các nguyên tắc:

- Dùng nhiều replica cho workload stateless cần HA.
- Dùng PodDisruptionBudget để giới hạn số pod bị gián đoạn cùng lúc.
- Dùng rolling update với `maxUnavailable` và `maxSurge` phù hợp.
- Đảm bảo readiness probe loại pod chưa sẵn sàng khỏi Service.
- Cấp termination grace period để flush batch/queue theo khả năng component.
- Tránh restart đồng thời mọi collector hoặc consumer.
- Kiểm tra tương thích config/schema khi nâng cấp Jaeger và backend.
- Lưu cấu hình trong version control, không đặt secret dạng plaintext trong manifest.

PDB không bảo đảm ứng dụng không lỗi; nó chỉ giới hạn một số voluntary disruption do Kubernetes thực hiện. Node failure hoặc zone outage vẫn có thể làm mất nhiều pod. Cần topology spread, capacity dư và backend HA để đáp ứng mục tiêu sẵn sàng.

## 14. Ví dụ quyết định topology theo tình huống

**Tình huống A — môi trường phát triển:** Một nhóm chạy vài service trong namespace cá nhân, chỉ cần kiểm tra trace trong lúc debug. All-in-one với storage tạm hoặc backend thử nghiệm là đủ. Không cần Kafka hay nhiều Query replicas. Ghi rõ dữ liệu có thể mất khi restart.

**Tình huống B — production quy mô vừa:** Nhiều ứng dụng gửi OTLP ổn định, backend OpenSearch/Elasticsearch sẵn có và có thể ghi trực tiếp. Tách collector và Query thành hai Deployment. Scale collector theo ingestion và Query theo search. Dùng backend storage có replica, retention và snapshot riêng.

**Tình huống C — burst lớn hoặc storage có thể gián đoạn:** Ứng dụng gửi trace với burst cao, backend đôi lúc bảo trì hoặc cần replay dữ liệu. Tách collector, Kafka, ingester và Query. Cấu hình replication/retention Kafka, consumer lag alert và sink idempotent. Chấp nhận thêm độ trễ trước khi trace xuất hiện trong Query.

**Tình huống D — Query nặng nhưng ingestion ổn định:** Tăng Query replicas hoặc tài nguyên Query, giới hạn truy vấn rộng và kiểm tra search capacity của backend. Không cần thêm ingester nếu đường ghi trực tiếp đáp ứng yêu cầu.

## 15. Chuyển từ all-in-one sang mô hình tách

Migration nên diễn ra theo từng vai trò để dễ đối chiếu:

1. Kiểm kê receiver, processor, exporter, storage và Query đang bật trong all-in-one.
2. Xác nhận backend storage hiện tại và khả năng dùng chung cho collector/Query.
3. Tạo ConfigMap hoặc config profile riêng cho collector và Query.
4. Triển khai Query riêng, xác minh có thể đọc trace cũ từ storage.
5. Triển khai collector riêng và gửi một phần workload thử nghiệm tới Service mới.
6. Kiểm tra OTLP accepted/refused, exporter queue, storage write và trace ID trong Query.
7. Chuyển dần ứng dụng sang collector Service mới.
8. Theo dõi duplicate, sampling, latency và storage load.
9. Ngừng all-in-one sau khi xác nhận không còn traffic và dữ liệu cần ghi.
10. Giữ lại cấu hình cũ để rollback trong thời gian chuyển đổi đã định.

Nếu thêm Kafka, thực hiện như một thay đổi kiến trúc riêng. Tạo topic, ACL, replication và retention; chạy consumer/ingester; kiểm tra lag và replay; sau đó mới chuyển collector exporter từ storage trực tiếp sang Kafka. Không thay đổi đường ghi, storage schema và Query cùng một lúc nếu chưa có cách xác định nguồn lỗi.

## 16. Sự cố thường gặp theo topology

| Triệu chứng | All-in-one | Collector/Query tách | Có Kafka/Ingester |
|---|---|---|---|
| Không nhận OTLP | Kiểm tra receiver, Service và port của pod | Kiểm tra collector Service, endpoint và readiness | Kiểm tra collector và Kafka exporter |
| UI không tìm thấy trace | Kiểm tra exporter và Query dùng cùng storage | Kiểm tra collector ghi và Query đọc cùng backend | Kiểm tra consumer lag, ingester write và Query |
| Pod restart làm gián đoạn mọi chức năng | Ingest và Query cùng process | Chỉ role của pod bị restart bị ảnh hưởng | Kiểm tra từng role và broker |
| Storage quá tải | Collector và Query cùng chịu ảnh hưởng tài nguyên | Queue/retry ở collector, Query latency | Lag tăng; Kafka hấp thụ trong giới hạn retention |
| Tăng tải truy vấn | Có thể tranh CPU với ingest | Scale Query, kiểm tra storage search | Tương tự mô hình tách, ingester độc lập |
| Duplicate sau replay | Kiểm tra exporter retry | Kiểm tra retry và partial bulk failure | Kiểm tra offset, replay range và idempotency |

Chẩn đoán theo luồng: xác nhận ứng dụng có gửi OTLP; kiểm tra receiver; xem processor và exporter; kiểm tra Kafka nếu có; xác minh storage nhận dữ liệu; cuối cùng truy vấn theo trace ID. Với lỗi UI, kiểm tra Query và storage trước khi kết luận collector không gửi trace.

## 17. Checklist chọn mô hình trước production

- Xác định môi trường là development, staging hay production.
- Ước lượng span/giây, kích thước payload và burst.
- Đặt yêu cầu HA, RPO, RTO và retention.
- Chọn all-in-one chỉ khi có thể chấp nhận phạm vi lỗi và giới hạn scale của nó.
- Tách collector và Query khi cần scale, rollout và cô lập tài nguyên độc lập.
- Chỉ thêm Kafka/ingester khi cần buffer, decoupling hoặc replay.
- Xác nhận các component có trong Jaeger v2 distribution và schema config đúng release.
- Dùng storage backend chung cho đường ghi và đường đọc.
- Thiết kế Service, Ingress, TLS, authentication và NetworkPolicy theo từng role.
- Đặt resource requests/limits, HPA, readiness, PDB và topology spread.
- Theo dõi collector queue, refused spans, Query latency, storage health và consumer lag.
- Kiểm thử restart, node failure, storage outage, replay và rollback.
- Không coi replica hoặc Kafka ACK là bằng chứng duy nhất rằng trace đã có thể truy vấn.

All-in-one giảm số thành phần và phù hợp cho môi trường nhỏ, còn tách collector và Query cho phép mở rộng ingestion và truy vấn độc lập. Ingester chỉ cần khi có Kafka hoặc một message buffer tương đương trên đường ghi. Trong Jaeger v2, hãy xác định rõ role nào nhận OTLP, role nào ghi storage và role nào truy vấn; sau đó triển khai từng role với cấu hình, tài nguyên, Service và chính sách phục hồi phù hợp. Lựa chọn topology theo lưu lượng, yêu cầu sẵn sàng và năng lực vận hành giúp Kubernetes vừa đáp ứng nhu cầu hiện tại vừa có đường mở rộng rõ ràng.
