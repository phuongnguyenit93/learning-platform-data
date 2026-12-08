# Lập quy trình xử lý sự cố, trách nhiệm vận hành và bằng chứng cần lưu

Jaeger v2 là một mắt xích trong hệ thống quan sát phân tán: ứng dụng tạo span, OpenTelemetry SDK hoặc agent export OTLP, Collector pipeline tiếp nhận và xử lý dữ liệu, exporter ghi vào storage, còn Query và UI phục vụ tìm kiếm. Sự cố ở bất kỳ tầng nào cũng có thể khiến trace bị thiếu, đến chậm, không truy vấn được hoặc hiển thị sai quan hệ giữa các service. Một quy trình vận hành tốt cần giúp đội trực xác định nhanh phạm vi ảnh hưởng, phân công đúng người xử lý, bảo toàn bằng chứng và xác minh phục hồi bằng dữ liệu có thể kiểm chứng.

Quy trình này không chỉ áp dụng khi Jaeger ngừng hoạt động hoàn toàn. Nó còn bao gồm các tình huống ingestion suy giảm, sampling hoặc processor loại span ngoài dự kiến, Kafka consumer lag tăng, storage từ chối bulk request, Query chậm, credential hết hạn, dữ liệu lẫn tenant và nâng cấp gây thay đổi hành vi. Mỗi sự cố cần một người điều phối, một nguồn sự thật chung, các mốc thời gian rõ ràng và quyết định được ghi lại.

## 1. Mục tiêu và phạm vi của quy trình

Mục tiêu là khôi phục khả năng tiếp nhận và truy vấn trace trong giới hạn RTO/RPO đã thống nhất, đồng thời giữ đủ bằng chứng để giải thích điều gì đã xảy ra. Quy trình bao phủ các thành phần trực tiếp liên quan tới tracing:
- Ứng dụng, SDK và auto-instrumentation tạo span, inject/extract trace context và export OTLP.
- Collector/Jaeger v2 receiver, processors, exporters, extensions và queue.
- Kafka hoặc message buffer trung gian nếu kiến trúc sử dụng.
- Ingester/consumer ghi trace vào storage khi có Kafka.
- OpenSearch/Elasticsearch hoặc backend storage khác được triển khai.
- Jaeger Query, UI, ingress, gateway, authentication và authorization.
- Kubernetes Deployment, Service, ConfigMap, Secret, NetworkPolicy, node và volume.
- Dashboard, alert, log, trace mẫu, change record và backup/snapshot liên quan.

Phạm vi cần ghi rõ hệ thống nào thuộc đội nào quản lý. Một sự cố có thể liên quan nhiều đội, nhưng mỗi hành động cần có một người chịu trách nhiệm thực hiện và một người điều phối thống nhất.

## 2. Phân loại sự cố và mức độ nghiêm trọng

Phân loại theo tác động tới người dùng và dữ liệu, không chỉ theo số pod lỗi. Jaeger UI vẫn mở được nhưng ingestion mất trace trên diện rộng có thể nghiêm trọng hơn một pod Query restart trong khi replica khác vẫn phục vụ bình thường.

| Mức độ | Tác động tham khảo | Ví dụ |
|---|---|---|
| SEV-1 | Mất hoặc suy giảm nghiêm trọng khả năng quan sát trên diện rộng; ảnh hưởng điều tra sự cố production hoặc có nguy cơ mất dữ liệu lớn | Collector không nhận trace ở nhiều namespace; storage không ghi và backlog sắp hết retention; dữ liệu nhạy cảm bị lộ |
| SEV-2 | Một phần quan trọng của tracing không hoạt động hoặc trace bị thiếu/chậm vượt mục tiêu | Một nhóm service không export được; Kafka lag tăng liên tục; Query không truy vấn được một vùng dữ liệu |
| SEV-3 | Ảnh hưởng giới hạn, có workaround và chưa vượt ngưỡng mất dữ liệu | Một Query replica lỗi; dashboard một tenant chậm; alert sai ngưỡng |
| SEV-4 | Bất thường nhỏ hoặc yêu cầu vận hành không gây ảnh hưởng đáng kể | Cảnh báo cấu hình, log warning đơn lẻ, dung lượng còn xa ngưỡng |

Ngưỡng cụ thể phải được tổ chức định nghĩa bằng SLO, RTO, RPO, số service bị ảnh hưởng, tỷ lệ span bị từ chối, tuổi backlog và mức nhạy cảm dữ liệu. Không dùng bảng này thay cho chính sách phân loại sự cố chính thức của tổ chức.

Khi chưa rõ mức độ, chọn mức tạm thời bảo vệ dữ liệu và huy động đúng đội. Hạ mức chỉ khi đã có bằng chứng về phạm vi và tác động. Nếu nghi ngờ truy cập trái phép hoặc rò rỉ trace, kích hoạt quy trình security incident song song, giới hạn quyền truy cập và giữ nguyên bằng chứng.

## 3. Vai trò và trách nhiệm vận hành

Một incident cần có người điều phối và các owner kỹ thuật. Với sự cố nhỏ, một người có thể kiêm nhiều vai trò; với SEV-1/SEV-2, nên phân công rõ để tránh người sửa hệ thống đồng thời phải điều phối và ghi chép.

| Vai trò | Trách nhiệm | Bằng chứng hoặc kết quả bàn giao |
|---|---|---|
| Incident Commander (IC) | Xác nhận mức độ, điều phối, ưu tiên hành động, quyết định escalation và cập nhật trạng thái | Timeline, quyết định, owner và thời điểm cập nhật tiếp theo |
| Observability on-call | Triage OTLP, Collector pipeline, sampling, exporter, Query và trace mẫu | Log/metric, trace ID kiểm thử, giả thuyết và kết quả xác minh |
| Application owner | Kiểm tra instrumentation, propagation, SDK, service version và lỗi ứng dụng | Request mẫu, trace context, pod/version, log tương ứng |
| Kubernetes/platform owner | Kiểm tra pod, node, Service, DNS, NetworkPolicy, resource và rollout | Pod events, deployment revision, endpoint và thay đổi cluster |
| Storage owner | Kiểm tra cluster health, shard, disk, bulk rejection, mapping, snapshot và restore | Backend health, error response, snapshot/restore record |
| Security/privacy owner | Xử lý credential, authorization, tenant isolation và dữ liệu nhạy cảm | Audit trail, phạm vi truy cập, containment và quyết định bảo toàn dữ liệu |
| Scribe/communications | Ghi timeline, triệu chứng, quyết định, thông báo và action item | Incident log và bản cập nhật cho stakeholder |

IC chịu trách nhiệm điều phối chứ không nhất thiết tự đưa ra mọi quyết định kỹ thuật. Owner thành phần phải báo cáo dữ kiện, rủi ro và kết quả kiểm tra. Mọi thay đổi có tác động production cần tuân thủ quyền hạn và quy trình change/incident của tổ chức.

## 4. Chuẩn bị trước khi có sự cố

Quy trình chỉ hiệu quả nếu thông tin vận hành đã sẵn sàng. Trước production, chuẩn bị:
- Sơ đồ luồng OTLP, Collector, Kafka nếu có, Ingester, storage, Query và UI.
- Danh sách service owner, on-call contact, storage/platform/security escalation.
- SLO và mục tiêu RPO/RTO, retention của Kafka và storage.
- Dashboard ingestion, refused spans, exporter failures, queue age, consumer lag, bulk rejection, Query latency và storage health.
- Runbook cho lỗi OTLP, propagation, sampling, storage, Kafka, Query, certificate và capacity.
- Phiên bản Jaeger v2, Collector components, SDK/agent, chart/manifests và backend.
- Quy trình truy cập khẩn cấp, credential rotation, snapshot và restore.
- Một synthetic request hoặc trace ID kiểm thử an toàn, có thể tái tạo.
- Vị trí lưu incident record và quy tắc phân loại dữ liệu nhạy cảm.

Đảm bảo dashboard và log có timestamp đồng bộ, timezone thống nhất và retention đủ cho thời gian phát hiện sự cố. Nếu không có baseline, đội trực khó phân biệt lưu lượng giảm tự nhiên với ingestion bị lỗi.

## 5. Quy trình xử lý sự cố từ lúc phát hiện đến đóng

```mermaid
flowchart TD
    A["Alert / báo cáo người dùng"] --> B["Mở incident và xác định phạm vi"]
    B --> C["Chọn mức độ, chỉ định IC và owner"]
    C --> D["Bảo toàn bằng chứng ban đầu"]
    D --> E["Triage theo luồng ứng dụng → Collector → buffer → storage → Query"]
    E --> F{"Đã xác định nguyên nhân và biện pháp?"}
    F -->|Chưa| G["Thu thập thêm dữ kiện / escalation"]
    G --> E
    F -->|Rồi| H["Khắc phục có kiểm soát"]
    H --> I["Xác minh ingestion, lưu trữ và truy vấn"]
    I --> J{"Đạt điều kiện phục hồi?"}
    J -->|Chưa| E
    J -->|Đạt| K["Theo dõi ổn định, cập nhật stakeholder"]
    K --> L["Đóng incident và post-incident review"]
```

Các bước vận hành:
1. Ghi nhận alert hoặc báo cáo, thời điểm bắt đầu và người phát hiện.
2. Mở incident record, chỉ định IC và mức độ tạm thời.
3. Ghi lại triệu chứng, phạm vi service/namespace/tenant và ảnh hưởng tới dữ liệu.
4. Chụp bằng chứng ban đầu trước khi restart, rollout, reset offset hoặc thay cấu hình.
5. Triage theo đường đi của trace từ ứng dụng tới Query.
6. Xác định giả thuyết, owner và phép kiểm tra tiếp theo; tránh nhiều thay đổi đồng thời.
7. Chọn biện pháp giảm tác động và ghi lại rủi ro mất dữ liệu.
8. Thực hiện thay đổi theo quyền hạn, có rollback plan.
9. Xác minh dữ liệu mới được tiếp nhận, ghi và truy vấn.
10. Theo dõi backlog, retry và lỗi sau phục hồi.
11. Ghi quyết định đóng, tác động cuối cùng và action item.

## 6. Triage theo luồng trace

Đi từ nguồn tới đích để xác định chính xác tầng dữ liệu bị mất:

| Tầng | Câu hỏi ban đầu | Bằng chứng nên lấy |
|---|---|---|
| Ứng dụng/SDK | Request có đi qua code được instrument? SDK có export? | Service version, SDK config, exporter log, trace context |
| Network/Service | Pod có resolve và kết nối Collector? Header có qua proxy? | DNS/connectivity, Service endpoints, NetworkPolicy, traceparent |
| OTLP receiver | Collector có nhận request và xác thực caller? | Receiver metrics/logs, HTTP/gRPC status, auth failure |
| Processor | Batch, filter, memory limiter hoặc sampling có loại span? | Pipeline config, processor metrics, sampled/refused counts |
| Exporter/queue | Batch có được gửi? Queue có tăng hoặc đầy? | Queue utilization/age, retry, timeout, exporter logs |
| Kafka/Ingester | Producer ghi được? Consumer lag có tăng? | Broker health, partition, offsets, lag, consumer errors |
| Storage | Backend có nhận bulk và ghi item? | Cluster health, bulk item errors, disk, shard, mapping |
| Query/UI | Query đọc đúng backend và time range? | Query logs, status, index prefix, trace ID, refresh delay |

Khi trace không xuất hiện, đừng bắt đầu bằng việc restart toàn bộ Jaeger. Restart có thể xóa queue trong RAM, làm mất bằng chứng và tạo thêm khoảng trống dữ liệu. Xác định tầng lỗi và bảo toàn state trước khi hành động.

## 7. Runbook: OTLP không tới Collector

Triệu chứng: ứng dụng log export error, OTLP request timeout hoặc Collector không có accepted spans.

1. Xác định service, namespace, pod, SDK/agent version và thời điểm bắt đầu.
2. Kiểm tra endpoint, protocol, port, TLS/mTLS, token và certificate expiry.
3. Kiểm tra DNS từ pod nguồn và Service/EndpointSlice của Collector.
4. Kiểm tra NetworkPolicy, service mesh authorization, ingress và proxy header behavior.
5. So sánh một pod lỗi với pod khỏe cùng deployment revision.
6. Gửi synthetic OTLP request trong môi trường được phép và ghi lại response status.
7. Khắc phục endpoint, credential hoặc policy; rollout theo phạm vi nhỏ.
8. Xác minh Collector accepted spans và trace ID test đi tới Query.

Bằng chứng cần lưu: endpoint đã che secret, pod/deployment revision, lỗi gRPC/HTTP, DNS result, Service endpoints, NetworkPolicy liên quan, thời điểm và kết quả synthetic test. Không lưu token, private key hoặc toàn bộ authorization header vào incident record.

## 8. Runbook: trace bị chia hoặc thiếu span

Triệu chứng: request nghiệp vụ thành công nhưng Jaeger hiển thị nhiều trace ID, thiếu span downstream hoặc parent relationship không đúng.

1. Chọn một request có thể tái tạo và ghi request ID nghiệp vụ cùng thời gian.
2. Lấy trace ID ở service nguồn và kiểm tra header/metadata trace context tại ranh giới service.
3. So sánh propagator, instrumentation và SDK version giữa hai service.
4. Kiểm tra ingress, gateway, service mesh và message broker có giữ carrier không.
5. Xác nhận service đích tạo span server với trace ID phù hợp.
6. Kiểm tra sampling ở SDK và tail sampling ở Collector; xác minh mọi span của trace tới đúng sampler khi cần.
7. Đối chiếu service.name, service.version, pod và namespace để tránh nhầm instance.
8. Sửa instrumentation hoặc propagation trong một phạm vi nhỏ rồi chạy lại synthetic request.

Bằng chứng cần lưu: trace ID đã được bảo vệ, span ID/parent span ID cần thiết, service version, header đã redact, thời gian và kết quả test. Nếu trace chứa dữ liệu cá nhân hoặc bí mật, không đưa payload span đầy đủ vào ticket.

## 9. Runbook: queue tăng, exporter lỗi hoặc storage từ chối

Triệu chứng: exporter retry/timeout tăng, queue utilization và oldest item age tăng, backend trả 429/5xx hoặc bulk item failure.

1. Kiểm tra storage cluster health, disk watermark, heap, indexing pressure và write latency.
2. Phân biệt request-level failure với item-level failure trong bulk response.
3. Phân loại lỗi tạm thời như timeout/429/5xx với lỗi vĩnh viễn như mapping, permission hoặc TLS.
4. Kiểm tra queue capacity, arrival rate, drain rate, retry duration và số exporter consumer.
5. Nếu backend quá tải, giảm concurrency/replay load và dùng backoff; không tăng worker vô hạn.
6. Nếu mapping hoặc quyền sai, sửa nguyên nhân trước khi replay batch lỗi.
7. Đánh giá queue có persistent hay chỉ nằm trong RAM; ghi lại nguy cơ mất dữ liệu khi restart.
8. Khi backend phục hồi, theo dõi queue drain và xác minh trace ID mẫu trong Query.

Không commit offset Kafka hoặc xác nhận batch thành công chỉ dựa trên HTTP 2xx nếu bulk response có item thất bại. Ghi rõ exporter/component version vì semantics retry và partial failure phụ thuộc implementation.

## 10. Runbook: Kafka consumer lag và replay

Triệu chứng: Collector vẫn produce được nhưng Kafka consumer lag tăng, trace xuất hiện chậm hoặc storage không nhận dữ liệu mới.

1. Xác định topic, partition, consumer group và lag theo từng partition.
2. Kiểm tra broker health, ISR, disk, replication và producer errors.
3. Kiểm tra ingester logs, rebalance, processing time, commit offset và storage write errors.
4. Xác định bottleneck là số partition, consumer capacity hay storage throughput.
5. Trước khi reset/replay offset, lưu committed offsets và xác định khoảng cần đọc.
6. Kiểm tra retention còn đủ thời gian và không có replay range chồng lấp ngoài dự kiến.
7. Xác minh storage sink có xử lý idempotent hoặc có biện pháp duplicate.
8. Replay theo phạm vi nhỏ, giới hạn tốc độ và theo dõi live traffic.
9. Đối chiếu trace ID mẫu, số item xử lý và lag sau replay.

Không tua offset hoặc xóa topic khi chưa có phê duyệt và bằng chứng backup phù hợp. Reset offset có thể làm message được xử lý lại; commit sai thứ tự có thể làm mất dữ liệu. Ghi rõ người thực hiện, lệnh/operation, partition, offset trước/sau và thời điểm.

## 11. Runbook: Query/UI không tìm thấy trace

Triệu chứng: ingestion có vẻ thành công nhưng người dùng không tìm thấy trace.

1. Xác minh Query đang dùng đúng storage endpoint, tenant và index prefix.
2. Tìm bằng trace ID test trong khoảng thời gian rộng hơn một chút, kiểm tra timezone.
3. Kiểm tra storage refresh/indexing delay và bulk item failures.
4. Kiểm tra Query logs, HTTP status, timeout và quyền đọc index.
5. Xác minh UI gọi đúng Query API, không bị ingress/auth proxy rewrite sai path.
6. Kiểm tra sampling/filter và thời điểm span được tạo.
7. Nếu storage có dữ liệu nhưng Query không đọc được, chuyển cho storage/query owner với index và lỗi cụ thể.

Phân biệt “đã được exporter chấp nhận”, “đã được backend ghi” và “đã có thể tìm kiếm”. Không kết luận mất trace chỉ từ việc UI chưa hiển thị ngay sau OTLP ACK.

## 12. Bằng chứng cần lưu cho mọi incident

Mỗi incident nên có một evidence bundle tối thiểu, được lưu ở nơi có quyền truy cập, retention và audit phù hợp:

| Nhóm bằng chứng | Nội dung | Mục đích |
|---|---|---|
| Nhận diện incident | ID, severity, IC, owner, thời điểm phát hiện | Liên kết các hoạt động và trách nhiệm |
| Phạm vi | Service, namespace, environment, tenant, region/cluster | Xác định ai và dữ liệu nào bị ảnh hưởng |
| Phiên bản | Jaeger v2 image, Collector component, SDK/agent, chart, config revision | Tái tạo trạng thái hệ thống |
| Timeline | Alert, bắt đầu lỗi, thay đổi, restart, phục hồi, xác minh | Dựng lại trình tự sự kiện |
| Metrics | Accepted/refused spans, queue age, retries, lag, bulk errors, Query latency | Đo tác động và diễn biến |
| Logs | Collector, app, ingester, storage, Query, Kubernetes events | Tìm nguyên nhân và lỗi cụ thể |
| Trace mẫu | Trace ID, span ID, parent relationship, timestamp đã redact | Kiểm tra propagation và completeness |
| Backend | Cluster health, shard, disk, mapping, bulk item result, snapshot ID | Xác định trạng thái storage |
| Thay đổi | Commit/config diff, rollout revision, command/operation và người thực hiện | Liên hệ sự cố với change |
| Phục hồi | Test request, trace ID mới, queue drain, Query result, snapshot/restore status | Chứng minh dịch vụ đã phục hồi |

Không cần thu thập toàn bộ dữ liệu thô nếu metadata và một mẫu đã redact đủ trả lời câu hỏi. Evidence phải tương xứng với mức độ sự cố và chính sách dữ liệu.

## 13. Timeline, tính toàn vẹn và bảo vệ bằng chứng

Ghi timestamp theo UTC hoặc một chuẩn thống nhất, kèm timezone nếu hệ thống hiển thị local time. Đồng bộ clock giữa node, pod, broker và backend bằng cơ chế thời gian của hạ tầng. Clock skew có thể làm trace timeline trông sai thứ tự và khiến việc đối chiếu log khó khăn.

Để giữ tính toàn vẹn:
- Lưu bản gốc log/export/metrics trong hệ thống có access control và retention phù hợp.
- Ghi người thu thập, thời điểm, nguồn và cách trích xuất.
- Không chỉnh sửa bản gốc; nếu redact hoặc chuyển đổi, lưu bản dẫn xuất và ghi rõ thao tác.
- Dùng checksum hoặc immutable storage nếu chính sách evidence yêu cầu.
- Giới hạn quyền đọc evidence theo incident role.
- Không gửi payload trace hoặc credential qua kênh chat/ticket công khai.
- Ghi lại mọi lần truy cập hoặc chia sẻ evidence nhạy cảm.

Trace có thể chứa URL, query string, user identifier, email, token vô tình được capture, thông tin giao dịch hoặc stack trace. Trước khi đính kèm, kiểm tra và redact dữ liệu nhạy cảm. Không thu thập header Authorization, cookie, private key hoặc secret. Nếu nghi ngờ đã ghi dữ liệu nhạy cảm vào trace, xử lý như một vấn đề privacy/security và áp dụng quy trình retention/deletion được phê duyệt.

## 14. Bằng chứng và trách nhiệm theo từng vai trò

| Owner | Bằng chứng phải cung cấp | Quyết định không tự ý thực hiện |
|---|---|---|
| Application owner | SDK config, service version, propagation test, request correlation | Không đổi sampling toàn cục hoặc tắt instrumentation diện rộng nếu chưa phối hợp |
| Observability on-call | Pipeline config, receiver/exporter metrics, queue, trace test | Không xóa queue hoặc reset state trước khi ghi nhận evidence |
| Platform owner | Pod events, Service/EndpointSlice, node/resource, rollout diff | Không restart hàng loạt hoặc thay NetworkPolicy ngoài phạm vi được duyệt |
| Storage owner | Cluster health, bulk response, shard, disk, mapping, backup | Không xóa index, thay mapping lớn hoặc restore đè dữ liệu khi chưa có phê duyệt |
| Security/privacy | Audit, identity, access scope, credential status, data exposure | Quyết định containment, credential revoke và evidence handling theo chính sách |
| Incident Commander | Severity, impact, timeline, owner, quyết định và stakeholder updates | Không để nhiều nhóm thay đổi cùng một tầng mà không điều phối |

Bảng này là phân công tham khảo. Tổ chức cần gắn từng vai trò với nhóm/on-call cụ thể, quyền production và người thay thế khi owner chính không sẵn sàng.

## 15. Khắc phục, rollback và xác minh phục hồi

Chọn thay đổi nhỏ nhất có thể kiểm chứng. Trước khi thay cấu hình, ghi lại revision hiện tại, tác động dự kiến, người thực hiện, điều kiện dừng và phương án rollback. Với thay đổi storage hoặc offset, xác định rõ nguy cơ mất dữ liệu và duplicate.

Điều kiện phục hồi nên gồm:
1. Synthetic request mới đi qua các service dự kiến.
2. Trace ID mới được tạo và propagation qua HTTP/gRPC/message hoạt động.
3. Collector nhận span, processor không loại ngoài policy và exporter không có lỗi tăng.
4. Queue utilization và oldest item age giảm về vùng vận hành bình thường.
5. Kafka lag giảm nếu kiến trúc sử dụng Kafka.
6. Storage cluster khỏe, shard được phân bổ và bulk rejection trở về ngưỡng chấp nhận.
7. Jaeger Query tìm được trace test và span count/parent relationship hợp lý.
8. Reader/writer authorization vẫn đúng sau thay đổi.
9. Không có alert mới hoặc retry storm sau khi tải production trở lại.
10. Người trực theo dõi ổn định đủ thời gian theo severity policy trước khi đóng.

Rollback nếu thay đổi làm tăng lỗi, gây mất trace, mở rộng quyền ngoài dự kiến hoặc khiến backend không ổn định. Không xóa evidence khi rollback; lưu cả trạng thái trước/sau và lý do quyết định.

## 16. Giao tiếp trong thời gian xử lý

Thông báo nên ngắn, nhất quán và dựa trên dữ kiện. Mỗi cập nhật cần nêu:
- Mức độ và phạm vi ảnh hưởng đã xác nhận.
- Triệu chứng người dùng thấy, ví dụ trace mới bị trễ hoặc một nhóm service thiếu span.
- Thành phần đang điều tra và owner chịu trách nhiệm.
- Biện pháp giảm tác động đã thực hiện, nếu có.
- Rủi ro dữ liệu hoặc thời gian truy vấn còn tồn tại.
- Thời điểm cập nhật tiếp theo.

Phân biệt dữ kiện với giả thuyết. Ví dụ: “Kafka consumer lag tăng ở ba partition” là dữ kiện; “storage quá tải là nguyên nhân” chỉ là giả thuyết cho tới khi có backend metrics hoặc log xác nhận. Không tuyên bố dữ liệu đã phục hồi chỉ vì pod Ready; cần trace test qua Query.

## 17. Post-incident review và action items

Sau khi đóng incident, tổ chức review tập trung vào hệ thống và quy trình, không đổ lỗi cá nhân. Báo cáo nên trả lời:
1. Điều gì đã xảy ra và ảnh hưởng tới dịch vụ/dữ liệu nào?
2. Sự cố bắt đầu và kết thúc khi nào?
3. Người dùng hoặc đội ứng dụng nhận thấy triệu chứng gì?
4. Nguyên nhân trực tiếp và các yếu tố góp phần là gì?
5. Alert phát hiện có đủ nhanh và chính xác không?
6. Runbook và phân vai có giúp xử lý hiệu quả không?
7. Bằng chứng nào xác nhận nguyên nhân và phục hồi?
8. Có dữ liệu bị mất, trùng, chậm hoặc lộ ngoài phạm vi không?
9. Điều gì nên được tự động hóa hoặc kiểm thử trước lần sau?
10. Ai sở hữu từng action item và hạn hoàn thành là khi nào?

Action item nên cụ thể và đo được, ví dụ bổ sung alert queue age, kiểm thử storage outage, thêm synthetic trace qua ba service, giảm quyền writer, hoặc kiểm thử restore snapshot. Ghi owner, priority, due date và tiêu chí hoàn thành. Không chỉ ghi “cải thiện monitoring” mà không chỉ ra metric, ngưỡng và người chịu trách nhiệm.

## 18. Mẫu incident record

Mẫu dưới đây có thể dùng trong hệ thống ticket hoặc incident management của tổ chức. Không lưu secret hoặc trace payload chưa redact vào biểu mẫu:

```text
Incident ID:
Severity / status:
Incident Commander:
Technical owner(s):
First detected (UTC):
Mitigated / recovered / closed (UTC):
Environment / cluster / namespace:
Affected services / tenants:
User-visible impact:
RPO / RTO target and observed impact:
Jaeger v2 / Collector / SDK versions:
Last known good config or deployment revision:
Symptoms and alert links:
Trace ID sample(s) - redacted or access-controlled:
Metrics / logs / storage evidence links:
Timeline of observations and changes:
Root cause / contributing factors:
Mitigation and rollback details:
Recovery verification and trace test result:
Data loss / duplicate / privacy assessment:
Follow-up actions, owners and due dates:
```

Biểu mẫu nên liên kết tới evidence ở nơi có quyền truy cập phù hợp, không sao chép dữ liệu nhạy cảm vào ticket. Với incident security, dùng kho evidence và quy trình chain-of-custody riêng nếu chính sách yêu cầu.

## 19. Checklist vận hành trước và trong sự cố

- Có sơ đồ luồng từ SDK/OTLP tới Collector, buffer, storage và Query.
- Có severity criteria gắn với SLO, RPO và RTO.
- Có Incident Commander, component owner và escalation path.
- Có dashboard ingestion, queue, retry, consumer lag, storage và Query.
- Có synthetic trace xuyên service và trace ID kiểm thử.
- Ghi nhận phiên bản Jaeger v2, Collector components, SDK và config revision.
- Bảo toàn logs, metrics, trace mẫu, Kubernetes events và storage state trước thay đổi.
- Dùng UTC/timezone nhất quán và ghi người thu thập evidence.
- Redact token, cookie, PII và payload nhạy cảm.
- Không restart hàng loạt, reset offset hoặc xóa index trước khi đánh giá rủi ro và lưu bằng chứng.
- Xác minh phục hồi bằng trace mới qua Query, không chỉ bằng pod Ready.
- Ghi action item có owner, thời hạn và tiêu chí hoàn thành sau post-incident review.

Quy trình xử lý sự cố cho Jaeger v2 cần kết nối ba việc: khôi phục đường đi của trace, phân công rõ trách nhiệm và bảo toàn bằng chứng đủ để giải thích kết quả. Triage từ ứng dụng qua OTLP, Collector, queue/Kafka, storage tới Query giúp khoanh vùng nơi span bị mất hoặc chậm. Timeline, log, metrics, trace mẫu, phiên bản và change record giúp tái dựng sự kiện; quyền truy cập, redact và retention bảo vệ dữ liệu trong quá trình điều tra. Chỉ đóng incident khi trace test mới đi xuyên hệ thống, backlog ổn định và các owner đã xác nhận điều kiện phục hồi.
