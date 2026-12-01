# Phân biệt phiên bản hàm, điểm gọi và cơ chế định tuyến của nền tảng

> **Chương:** Triển khai Serverless  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** phân biệt phiên bản bất biến của function với alias/revision/slot, điểm gọi HTTP và event-driven, cơ chế định tuyến của từng nền tảng; thiết kế Recreate, Rolling Update, Blue-Green và Canary cho serverless; quan sát, kiểm tra tương thích và rollback đúng lớp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt function code version, deployment revision, alias, stage, slot và endpoint gọi hàm.
2. Xác định request đi vào function qua API Gateway, Function URL, queue, stream, scheduler, event bus hay workflow.
3. Giải thích lớp nào thực hiện traffic routing và lớp nào điều phối rollout.
4. So sánh cách định danh và chuyển traffic giữa AWS Lambda, Google Cloud Run/Functions và Azure Functions ở mức khái niệm.
5. Chọn cơ chế phù hợp cho Recreate, Rolling Update, Blue-Green và Canary.
6. Thiết kế route test, health check, metric và business gate cho function mới.
7. Kiểm tra event schema, idempotency, retry, concurrency và side effect trước khi chuyển traffic.
8. Rollback alias, route, revision hoặc slot đúng với cơ chế của nền tảng.
9. Nhận biết vì sao đổi function version không tự động đổi mọi trigger hoặc endpoint.

## 2. Vì sao cần phân biệt version, invocation point và routing?

Trong kiến trúc serverless, một hàm có thể được gọi từ nhiều nơi: HTTP API, function URL, queue, stream, scheduler, event bus hoặc workflow. Cùng một function có thể có nhiều phiên bản đang tồn tại; mỗi phiên bản có thể được gọi trực tiếp hoặc thông qua một alias, stage, route hay slot.

Nếu chỉ nhìn tên function, người vận hành có thể không biết request đang tới phiên bản nào. Một endpoint có thể gọi alias production, trong khi một event source mapping khác lại trỏ trực tiếp tới version cụ thể. Việc đổi alias khi đó chỉ chuyển một phần traffic.

Cần tách ba lớp:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Function version/revision** | Code và cấu hình triển khai cụ thể là bản nào? | Lambda version 42, Cloud Run revision, package build |
| **Invocation point** | Thành phần nào gọi function và bằng địa chỉ nào? | API Gateway route, Function URL, SQS mapping, EventBridge rule |
| **Routing mechanism** | Request/event được phân phối tới phiên bản nào? | Lambda alias weight, Gateway route weight, Cloud Run traffic split, slot routing |

Sơ đồ tổng quát:

```text
Client / Event producer
        |
        v
Invocation point
(API route / Function URL / Queue / Event bus)
        |
        v
Routing mechanism
(Alias / Stage / Revision split / Slot)
        |
        +---------------------+
        |                     |
        v                     v
  Function version A    Function version B
        |                     |
        +----------+----------+
                   |
                   v
       Logs / Metrics / Traces
                   |
                   v
       Promote / Pause / Rollback
```

Một function version là mục tiêu thực thi. Invocation point là cửa vào. Routing mechanism quyết định phiên bản nhận invocation. Ba khái niệm có liên quan nhưng không thay thế nhau.

## 3. Function version và deployment revision

### 3.1. Phiên bản bất biến

Nhiều nền tảng cho phép tạo một phiên bản triển khai có định danh riêng sau khi build hoặc publish. Phiên bản đã publish thường được xem là bất biến: muốn thay code/config thuộc snapshot đó thì tạo phiên bản mới.

Ví dụ về định danh:

- AWS Lambda: version được publish bằng số tăng dần; `$LATEST` là trạng thái có thể cập nhật.
- Google Cloud Run: mỗi lần deploy tạo revision mới của service.
- Google Cloud Functions: cách quản lý revision và traffic phụ thuộc thế hệ sản phẩm và mô hình triển khai; với Gen 2, runtime dựa trên Cloud Run nên cần kiểm tra khả năng traffic management của resource tương ứng.
- Azure Functions: deployment package/function app có thể được phát hành qua deployment slot hoặc cơ chế versioning của pipeline; mô hình không đồng nhất với Lambda alias.

Một release record nên ghi function name, version/revision, artifact digest, config version, runtime, region, trigger và thời điểm phát hành.

### 3.2. Vì sao không nên dùng mutable pointer làm bằng chứng version?

Một tên như `latest`, `prod` hoặc `current` có thể trỏ tới mục tiêu khác theo thời gian. Nó tiện cho routing nhưng không định danh chính xác artifact.

Nên lưu cả:

- Immutable artifact digest hoặc package version.
- Function version/revision ID.
- Alias/stage/slot hiện đang trỏ tới version nào.
- Config/secret references.
- Event source mapping và route integration.
- Release ID và source commit.

Khi điều tra sự cố, cần trả lời được request cụ thể đã chạy code nào. Chỉ lưu alias name là chưa đủ vì alias có thể đã được cập nhật sau thời điểm request.

### 3.3. Code version không đồng nghĩa toàn bộ runtime state

Một function version không nhất thiết đóng gói mọi thứ mà invocation phụ thuộc:

- Secret và credential có thể được lấy động từ secret manager.
- Database schema và dữ liệu nằm ngoài function package.
- IAM role/policy có thể thay đổi độc lập.
- API Gateway route, event source mapping và schedule là resource riêng.
- Environment variables, layers/extensions, runtime, timeout và memory có semantics snapshot khác nhau theo nền tảng.
- Concurrency limit, retry policy, DLQ và network configuration có thể được quản lý ở resource khác.

Vì vậy, muốn tái lập release cần lưu cả version của function lẫn cấu hình và trigger liên quan.

## 4. Alias, stage, revision và slot khác nhau thế nào?

Các nền tảng dùng thuật ngữ khác nhau. Không nên coi chúng là một tính năng giống hệt nhau.

| Khái niệm | Ý nghĩa thường gặp | Vai trò |
|---|---|---|
| Function alias | Tên ổn định trỏ tới một hoặc nhiều function version | Tách endpoint logic khỏi version cụ thể; có thể hỗ trợ weighted routing |
| API stage | Môi trường hoặc snapshot API deployment như dev/staging/prod | Quản lý API configuration, endpoint và stage settings; không tự đồng nghĩa function version |
| Cloud Run revision | Snapshot triển khai của service | Có thể nhận một tỷ lệ traffic của service |
| Deployment slot | Môi trường triển khai song song của ứng dụng/function app | Test, warm-up, swap hoặc route một phần traffic tùy nền tảng/plan |
| Route/integration | Cấu hình kết nối invocation point tới backend | Chọn function, alias, revision hoặc slot đích |
| Event source mapping | Cấu hình đọc event từ queue/stream và gọi function | Điều khiển batch, concurrency, filter, retry và target function |

### 4.1. Alias

Alias thường tạo một tên ổn định như `production` trỏ tới version cụ thể. Client có thể gọi alias ARN thay vì phải cập nhật version number trong mọi nơi.

Nếu nền tảng hỗ trợ weighted routing, alias có thể phân phối invocation giữa version chính và version phụ theo tỷ lệ. Alias vẫn là routing pointer; nó không phải code version mới.

### 4.2. Stage

API stage thường biểu diễn môi trường hoặc deployment state của API Gateway. Stage có thể có endpoint, stage variable, logging và throttling riêng. Stage có thể tích hợp tới một function alias cụ thể, nhưng đổi API stage và đổi Lambda alias là hai thao tác khác nhau.

Ví dụ: stage prod vẫn tồn tại nhưng integration URI được cập nhật từ alias v1 sang alias v2. Ngược lại, API stage vẫn trỏ alias production nhưng alias đó được chuyển từ version 41 sang 42. Hai cách thay đổi có blast radius và audit trail khác nhau.

### 4.3. Revision

Cloud Run revision là một bản triển khai của service. Service có thể chia traffic giữa nhiều revision. Đây là cơ chế gần với version routing ở cấp service, nhưng vẫn cần phân biệt revision với URL/service endpoint và IAM policy.

### 4.4. Slot

Deployment slot cho phép có môi trường triển khai song song. Slot swap hoặc traffic routing có thể chuyển request giữa slot production và slot staging. Tính năng cụ thể, khả năng traffic percentage và hỗ trợ theo hosting plan cần được kiểm tra theo nền tảng đang dùng.

## 5. Invocation point: request đi vào function từ đâu?

Một function có thể có nhiều kiểu invocation. Mỗi kiểu có semantics về retry, timeout, authentication, ordering và traffic routing riêng.

### 5.1. HTTP API hoặc API Gateway

Client gọi một URL/route. Gateway có thể thực hiện:

- TLS termination.
- Authentication/authorization.
- Request validation và transformation.
- Throttling/rate limiting.
- Routing theo host, path, method hoặc header.
- Integration tới function hoặc alias.
- Logging và tracing ở lớp gateway.

Cần xác định route nào gọi alias/version nào. Kiểm thử trực tiếp function không chứng minh API Gateway integration, authorizer, mapping template hoặc timeout đã đúng.

### 5.2. Function URL hoặc HTTP endpoint trực tiếp

Một số nền tảng cung cấp URL gọi trực tiếp function/service. Endpoint này có thể gắn với function, alias hoặc revision tùy provider. Cần kiểm tra:

- Endpoint đang trỏ tới mục tiêu nào.
- Authentication mode và IAM/public access.
- CORS, throttling và timeout.
- Có hỗ trợ traffic split hay phải đi qua một routing layer khác.
- Endpoint có được giữ ổn định khi publish version mới không.

Không mặc định một URL luôn gọi version mới nhất hoặc luôn gọi alias production.

### 5.3. Queue và stream

Ví dụ SQS, Pub/Sub, Kafka hoặc stream trigger. Event source mapping/trigger đọc message và gọi function theo batch hoặc từng event.

Các yếu tố quan trọng:

- Batch size và batching window.
- Concurrency/parallelization.
- Retry và visibility timeout.
- Partial batch response.
- Ordering và partition key.
- Dead-letter queue hoặc retry topic.
- Backpressure và backlog.
- Idempotency khi event được giao lại.

Traffic split cho queue không giống HTTP request split. Nếu hai phiên bản cùng xử lý một queue, chúng có thể xử lý message khác nhau theo concurrency, batch và partition. Cần bảo đảm cả hai version hiểu event schema và side effect tương thích.

### 5.4. Event bus và scheduler

Event bus như EventBridge hoặc scheduler có thể target function, alias hoặc integration khác tùy nền tảng. Cần kiểm tra target ARN/URI và permission. Một rule có thể tiếp tục gọi function cũ dù API route đã được chuyển sang alias mới.

### 5.5. Workflow/orchestration

Step Functions, Durable Functions hoặc workflow engine có thể gọi function trong từng bước. Workflow execution đang chạy có thể giữ definition/version hoặc gọi target được cấu hình tại thời điểm thực thi tùy nền tảng. Khi deploy, cần xem cả workflow definition, function target và execution đang dở.

### 5.6. Direct invocation từ service khác

Một service có thể gọi function bằng SDK hoặc cloud API. Invocation target có thể là function name, version-qualified ARN hoặc alias ARN. Search code/config để xác định target; đổi API Gateway không ảnh hưởng đường gọi trực tiếp này.

## 6. Routing theo nền tảng: cách đọc đúng resource

### 6.1. AWS Lambda

Mô hình thường gặp:

- `$LATEST`: code/config đang chỉnh sửa, có thể thay đổi.
- Published version: snapshot có số định danh.
- Alias: pointer tới version; có thể cấu hình thêm weighted version.
- Invocation ARN: có thể gọi function, version hoặc alias.
- API Gateway integration: cần trỏ đúng ARN.
- Event source mapping: có target function ARN/qualified ARN và cấu hình batch/concurrency/retry riêng.

Một alias có thể giúp giữ invocation ARN ổn định trong khi chuyển version phía sau. Tuy nhiên, phải kiểm tra mọi invocation point có thực sự gọi alias đó hay đang pin trực tiếp version hoặc `$LATEST`.

Ví dụ minh họa:

```text
checkout-function:$LATEST
       |
       +-- publish --> version 41 (immutable)
       |
       +-- publish --> version 42 (immutable)

alias "production" ---> version 41
                    \-> additional weight to version 42
```

Nếu alias production trỏ version 41 và cấu hình version 42 có weight 10%, invocation tới alias có thể được phân phối theo routing config của alias. Client gọi thẳng version 41 sẽ không đi qua weight này.

### 6.2. Google Cloud Run và Cloud Functions

Cloud Run service có thể có nhiều revision. Service endpoint có thể phân phối traffic tới các revision theo cấu hình traffic allocation. Revision nhận cấu hình triển khai riêng và có định danh rõ.

Cần phân biệt:

- Service URL hoặc custom domain.
- Revision name.
- Traffic allocation giữa revision.
- Tag/URL dành cho một revision cụ thể nếu được cấu hình.
- IAM invoker và ingress setting.

Với Cloud Functions, đặc biệt khi khác thế hệ sản phẩm, cách quản lý revision và traffic có thể không giống Cloud Run service trực tiếp. Xác minh resource và khả năng traffic splitting của sản phẩm/region đang dùng trước khi thiết kế Canary.

### 6.3. Azure Functions

Azure Functions thường được triển khai trong Function App. Có thể dùng deployment slots ở các hosting plan hỗ trợ để triển khai, warm-up và swap giữa các slot. Slot là môi trường triển khai của app, không phải function version alias tương đương Lambda.

Cần xác định:

- Hosting plan có hỗ trợ slot/traffic routing cần dùng không.
- App settings và connection strings nào được đánh dấu slot-sticky.
- Trigger/listener có chạy ở cả hai slot hay không.
- Queue/timer trigger có thể bị xử lý trùng khi cả hai slot active hay không.
- Swap có tác động tới hostname, settings và warm-up ra sao.
- Có thể đưa traffic về slot cũ sau swap hay không.

Với event-driven functions, cần quản lý trigger ownership để hai slot không cùng tiêu thụ một event source ngoài ý muốn.

### 6.4. Bảng so sánh khái niệm

| Nền tảng | Định danh triển khai | Pointer/routing thường dùng | Invocation point |
|---|---|---|---|
| AWS Lambda | Published function version | Alias và weighted alias routing | API Gateway, Function URL, SDK, event source mapping |
| Google Cloud Run | Service revision | Service traffic allocation, revision tags/URL | HTTPS service URL, Gateway/LB, event integration |
| Google Cloud Functions | Function deployment/revision theo thế hệ | Cơ chế traffic tùy generation/integration | HTTP trigger, event trigger, Eventarc |
| Azure Functions | Function App package/deployment | Deployment slots/swap/traffic routing tùy plan | HTTP trigger, Event Grid, queue, timer, workflow |

Bảng mô tả mô hình khái niệm. Tên resource, tính năng và giới hạn phụ thuộc phiên bản dịch vụ, region, hosting plan và controller/integration đang triển khai.

## 7. Traffic routing: tỷ lệ invocation không đồng nghĩa tỷ lệ người dùng

Khi cấu hình Canary 10%, cần xác định 10% của cái gì:

- 10% HTTP request.
- 10% user/session.
- 10% message/event.
- 10% partition/shard.
- 10% workflow execution.
- 10% invocation attempt bao gồm retry.

Một router có thể chọn backend ngẫu nhiên theo từng request. Khi đó một user có thể chạm cả Stable và Candidate trong cùng session. Nếu ứng dụng giữ state trong memory hoặc logic phiên bản không tương thích, điều này gây lỗi khó tái hiện.

### 7.1. Request-based routing

HTTP Gateway có thể phân phối theo weight, header, cookie hoặc cohort. Cần kiểm tra session affinity và cách route retry. Weight 10% không bảo đảm đúng 10% người dùng duy nhất trong cửa sổ ngắn.

### 7.2. Event-based routing

Với queue/stream, split có thể dựa trên consumer mapping, subscription, filter hoặc routing rule. Cần bảo đảm message không bị xử lý trùng ngoài thiết kế và cả hai consumer không cạnh tranh cùng partition/lease không đúng cách.

Một chiến lược an toàn có thể là tạo queue/subscription riêng cho Candidate và route một cohort event sang đó, hoặc chạy consumer Candidate ở chế độ shadow/read-only trước khi xử lý side effect thật.

### 7.3. Retry ảnh hưởng tới traffic weight

Nếu Candidate lỗi và event được retry, số invocation của Candidate có thể tăng vượt tỷ lệ weight ban đầu. Đừng đọc tỷ lệ invocation đơn giản như tỷ lệ sự kiện gốc. Cần đo cả:

- Original event count.
- Invocation attempts.
- Retry count.
- Successful processing.
- DLQ count.
- Duplicate/idempotency outcome.

### 7.4. Sticky routing và cohort

Với session hoặc tenant quan trọng, có thể route ổn định theo header/cookie/tenant cohort. Khi dùng cohort, bảo đảm dữ liệu và authorization không bị chia sai. Tránh dùng ID nhạy cảm làm metric label; có thể dùng cohort identifier có cardinality giới hạn.

## 8. Chọn chiến lược phát hành cho Serverless

Các chiến lược Recreate, Rolling Update, Blue-Green và Canary vẫn áp dụng được trong serverless, nhưng hình thức triển khai phụ thuộc platform routing.

### 8.1. Recreate

Recreate thay target đang phục vụ bằng target mới tại một thời điểm. Có thể xảy ra khoảng gián đoạn nếu endpoint, function package hoặc trigger bị cập nhật theo kiểu dừng trước rồi mới khởi chạy lại.

Phù hợp khi:

- Workload nội bộ ít traffic hoặc có maintenance window.
- Có thể chấp nhận gián đoạn ngắn.
- Không cần hai version chạy song song.
- Trigger và config có thể cutover đơn giản.

Cần chuẩn bị endpoint, permission, warm-up, secret, event mapping và health test trước cutover. Serverless platform có thể giữ endpoint ổn định trong lúc thay code, nhưng không nên giả định mọi trigger và provider đều có zero downtime.

### 8.2. Rolling Update

Rolling Update triển khai dần các instance/container/worker hoặc cập nhật từng nhóm consumer. Trong serverless, function package có thể được publish thành version mới rồi traffic được chuyển dần qua alias/route. Với queue consumer, rollout có thể diễn ra qua concurrency và mapping.

Phù hợp khi:

- Cần giảm blast radius theo nhóm.
- Có thể chạy version cũ và mới đồng thời.
- Payload, schema và side effect tương thích mixed-version.
- Có metric để tách version.

Không phải mọi function platform đều cung cấp rolling percentage cho function version theo cùng cách. Có thể cần orchestration bằng alias, route, deployment slot hoặc event subscription.

### 8.3. Blue-Green

Blue-Green giữ hai target riêng:

- Blue là version đang phục vụ.
- Green là version mới đã deploy và được kiểm thử.
- Router chuyển toàn bộ traffic từ Blue sang Green khi gate đạt.

Với HTTP, hai alias/revision/slot hoặc hai backend có thể tồn tại song song. Với event, có thể cần hai subscription/mapping, filter hoặc target riêng; phải quản lý ownership để không xử lý một event hai lần.

Blue-Green giúp cutover rõ và có đường route về Blue, nhưng cần tài nguyên cho hai môi trường và compatibility với dữ liệu dùng chung. Giữ Blue không có nghĩa side effect của Green có thể tự đảo ngược.

### 8.4. Canary

Canary gửi một phần traffic/invocation tới Candidate trước khi tăng dần.

Ví dụ các bước 1%, 5%, 10%, 25%, 50%, 100% là minh họa; bước và cửa sổ quan sát cần dựa trên traffic, SLO và mức rủi ro.

Cần:

- Router hỗ trợ split hoặc cơ chế cohort.
- Metric phân biệt Stable/Candidate.
- Minimum sample và observation window.
- Error/latency gate.
- Business correctness gate.
- Idempotency và retry strategy cho event.
- Abort/rollback target rõ.

Canary đặc biệt hữu ích cho thay đổi logic giá, thanh toán, authorization hoặc event processing, nhưng không loại bỏ rủi ro khi Candidate ghi vào datastore hoặc gọi side effect bên ngoài.

## 9. Kiểm tra sức khỏe và Promotion Gate cho function

Function có thể không chạy liên tục như service truyền thống. Health check cần được thiết kế theo kiểu invocation.

### 9.1. Kiểm tra trước khi nhận traffic

- Function version đã publish và có thể invoke.
- Runtime, architecture, layer/extension tương thích.
- IAM role và permission tới dependency đúng.
- Environment config/secret version đã nạp.
- VPC/network/DNS/egress hoạt động.
- Timeout, memory, concurrency và quota phù hợp.
- Cold start/warm-up trong giới hạn.
- Event payload test đạt contract.

### 9.2. Smoke test đúng invocation point

Không chỉ gọi function trực tiếp. Cần test qua đường thật:

- API Gateway stage/route hoặc Function URL.
- Queue/event source mapping.
- EventBridge/Eventarc rule.
- Scheduler.
- Workflow step.
- Custom domain, authorizer và request mapping.

Smoke test phải xác nhận đúng version bằng release metadata hoặc trace. Nếu gọi trực tiếp version Candidate nhưng production route vẫn trỏ version cũ, bài test không chứng minh cutover hoạt động.

### 9.3. Metric gate

Theo dõi tối thiểu:

- Invocation count theo version/revision.
- Error/exception/throttle rate.
- Duration p50/p95/p99.
- Cold start/init duration.
- Concurrent executions và throttling.
- Retry, timeout, DLQ và queue age.
- Downstream dependency error/latency.
- Business outcome và correctness invariant.
- Cost per invocation/processed event.

Một function có thể trả HTTP 200 nhưng xử lý sai dữ liệu. Với payment/pricing/order, cần metric nghiệp vụ như duplicate transaction, amount mismatch, rejected event hoặc reconciliation difference.

### 9.4. Kết quả đánh giá

- **PASS:** đủ mẫu, đúng invocation target, health và business gate đạt; có thể promotion.
- **FAIL:** hard invariant vi phạm, error/latency vượt ngưỡng hoặc Candidate gây regression đã xác nhận; abort/rollback.
- **INCONCLUSIVE:** thiếu mẫu, telemetry không phân biệt version, trigger chưa chạy, hoặc test không đi qua invocation point thật; giữ tỷ lệ và thu thập thêm bằng chứng.

Không tự promotion chỉ vì hết thời gian chờ nếu kết quả vẫn INCONCLUSIVE.

## 10. Tương thích event và side effect

Serverless thường xử lý event bất đồng bộ, nên rollback cần xét cả event đã nhận, đang retry và đã xử lý.

### 10.1. Event schema compatibility

Nếu version mới thêm field, đổi kiểu dữ liệu hoặc đổi semantics:

- Consumer cũ có bỏ qua field mới an toàn không?
- Consumer mới có đọc event cũ không?
- Producer cũ/mới có cùng contract không?
- Event retry sau deploy có thể được xử lý bởi version khác không?
- Schema registry/contract test có được cập nhật không?

Ưu tiên thay đổi additive, version hóa schema và hỗ trợ mixed-version trong cửa sổ chuyển tiếp.

### 10.2. Idempotency

Queue/event có thể được giao lại. Candidate và Stable có thể cùng nhận retry hoặc một workflow có thể gọi lại bước đã thực hiện.

Dùng idempotency key theo logical event/transaction, lưu kết quả đã xử lý và thiết kế side effect có thể kiểm soát. Không giả định exactly-once execution chỉ vì queue hoặc function platform cung cấp một chế độ delivery cụ thể.

### 10.3. Side effect ngoài function

Một invocation có thể:

- Charge payment.
- Gửi email/SMS/push.
- Ghi database.
- Phát event sang topic khác.
- Gọi webhook đối tác.
- Tạo file/object.

Rollback code không thu hồi side effect đã hoàn tất. Cần outbox, idempotency, compensation hoặc reconciliation theo nghiệp vụ. Với Canary, tránh để Candidate ghi dữ liệu production theo schema mà Stable không đọc được.

### 10.4. Queue backlog và in-flight execution

Khi chuyển consumer:

- Xem message đang in-flight.
- Kiểm tra visibility timeout và retry count.
- Xác định batch có thể bị retry sau khi version đổi.
- Giữ tương thích cho message cũ.
- Theo dõi age of oldest message và DLQ.
- Có phương án drain/disable mapping có kiểm soát.

Không tắt event source mapping đột ngột nếu điều đó làm backlog tăng vượt SLA hoặc workflow bị bỏ dở.

## 11. Ví dụ AWS Lambda: publish version và chuyển alias

Ví dụ quy trình:

1. Deploy code/config lên function.
2. Chạy test trên trạng thái chưa publish.
3. Publish immutable version.
4. Cập nhật alias production.
5. Nếu cần Canary, cấu hình thêm weight tới version phụ.
6. Theo dõi metric theo executed version.
7. Khi PASS, chuyển alias hoàn toàn sang version mới.
8. Khi FAIL, đưa alias về version cũ và kiểm tra event source mapping/API integration.

Ví dụ lệnh minh họa:

```bash
aws lambda publish-version \
  --function-name checkout-handler

aws lambda update-alias \
  --function-name checkout-handler \
  --name production \
  --function-version 41

aws lambda update-alias \
  --function-name checkout-handler \
  --name production \
  --function-version 41 \
  --routing-config '{"AdditionalVersionWeights":{"42":0.1}}'
```

Trong ví dụ, alias chính vẫn trỏ version 41 và 10% invocation được định tuyến tới version 42 theo cấu hình weighted alias. Khi chuyển hoàn toàn, cập nhật primary version sang 42 và bỏ additional weight.

Các lệnh cần được điều chỉnh theo account, region, role và version thật. Không dùng version number minh họa trong production.

### 11.1. Kiểm tra alias và invocation target

Trước và sau cập nhật:

```bash
aws lambda get-alias \
  --function-name checkout-handler \
  --name production

aws lambda get-function-configuration \
  --function-name checkout-handler \
  --qualifier 41
```

Kiểm tra các invocation point khác:

- API Gateway integration URI.
- Function URL association.
- Event source mapping target ARN.
- EventBridge target.
- SDK/direct invoke trong service khác.
- Workflow definition và scheduled job.

Nếu một trigger gọi version 41 trực tiếp, chuyển alias production không thay đổi trigger đó.

## 12. Ví dụ HTTP API gọi alias

Một API Gateway integration có thể được cấu hình để gọi alias ARN thay vì version number hoặc unqualified function ARN.

Mô hình:

```text
POST /checkout
    |
    v
API Gateway stage: prod
    |
    v
Integration URI -> checkout-handler:production
    |
    v
Alias production
    |
    +--> version 41
    |
    +--> version 42 (weighted)
```

Điểm quan trọng:

- Stage prod là môi trường API.
- Integration URI là target function.
- Alias production là routing pointer.
- Version 41/42 là function snapshot.
- API Gateway authorization, mapping và throttling vẫn cần test riêng.

Nếu stage có integration khác với stage test, không thể suy luận production đã gọi đúng version từ một direct invoke test.

## 13. Ví dụ event source mapping với queue

Với queue trigger, mapping là resource riêng và có thể tham chiếu function target. Cần kiểm tra mapping đang gọi function ARN, alias ARN hay version-qualified ARN.

Các trường cần kiểm tra tùy provider:

- Batch size.
- Maximum batching window.
- Enabled/disabled.
- Maximum concurrency.
- Scaling configuration.
- Partial batch response.
- Filter criteria.
- Retry/maximum record age.
- Destination/DLQ.
- Function target.

Nếu mapping gọi alias, alias routing có thể là một lớp phân phối invocation theo khả năng nền tảng. Nếu mapping pin version, đổi alias không ảnh hưởng mapping. Hãy xác minh ARN thực tế và kiểm thử trong môi trường staging.

## 14. Ví dụ Google Cloud Run traffic split

Cloud Run có thể triển khai revision mới và phân phối traffic ở cấp service. Mô hình khái niệm:

```text
checkout-service
    |
    +-- revision checkout-00041 (90%)
    |
    +-- revision checkout-00042 (10%)
```

Một service URL ổn định có thể tiếp tục là invocation point trong khi service traffic allocation thay đổi giữa revision. Cần xác minh revision mới nhận traffic, request identity/IAM, ingress setting, startup health, min/max instances và metric theo revision.

Cloud Functions và Cloud Run có resource model riêng; không sao chép lệnh hoặc giả định traffic split của Cloud Run cho mọi loại function trigger.

## 15. Ví dụ Azure Functions deployment slots

Một Function App có thể có production slot và staging slot khi hosting plan hỗ trợ. Quy trình khái niệm:

1. Deploy package mới lên staging slot.
2. Cấu hình slot settings và secret references.
3. Warm-up và chạy HTTP smoke test trên staging.
4. Xác minh trigger behavior để tránh hai slot cùng xử lý event ngoài ý muốn.
5. Swap staging với production hoặc dùng traffic routing nếu tính năng được hỗ trợ.
6. Theo dõi invocation/error/duration.
7. Nếu lỗi, swap trở lại hoặc deploy package đã biết tốt theo runbook.

Không giả định mọi trigger hoạt động an toàn khi hai slot cùng chạy. Timer, queue và Event Hub trigger cần kiểm tra host ID, lease, singleton và cấu hình slot để tránh xử lý trùng.

## 16. Rollback theo đúng lớp

Rollback serverless cần xác định lớp gây lỗi và lớp đang điều khiển traffic.

| Lớp lỗi | Hành động khôi phục thường gặp | Điều phải xác minh |
|---|---|---|
| Function code version | Chuyển alias/revision/slot về bản tốt | Version còn tồn tại và schema tương thích |
| API route/integration | Khôi phục integration/route target | Stage, auth, mapping và custom domain |
| Alias/traffic weight | Đưa pointer/weight về Stable | Trigger có gọi alias hay pin version |
| Event source mapping | Khôi phục target/config hoặc pause mapping | Backlog, in-flight event, retry/DLQ |
| Function config/secret | Khôi phục config/secret version tương thích | Process đã reload và credential còn hợp lệ |
| Workflow/scheduler | Revert definition/target | Execution đang chạy và lịch tiếp theo |
| Data/schema/side effect | Compensation, migration forward hoặc recovery | Không thể chỉ rollback code |

### 16.1. Rollback alias/revision

Nếu invocation point gọi alias production, có thể đưa alias về version cũ. Với Cloud Run, có thể điều chỉnh traffic allocation về revision cũ. Với deployment slot, có thể swap hoặc route về slot đã biết tốt nếu cấu hình và hosting plan hỗ trợ.

Cần xác minh route thực sự đang dùng pointer đó. Direct invocation bằng version ARN không tự đi theo alias.

### 16.2. Rollback event consumer

Với queue/stream, rollback version có thể làm message đã xử lý một phần bị retry. Kiểm tra:

- Batch failure và partial batch response.
- Checkpoint/offset/sequence.
- Visibility timeout và retry policy.
- DLQ và poison message.
- Idempotency record.
- Schema của message đã phát ra.

Không xóa queue backlog chỉ để làm sạch dashboard. Giữ message và xử lý theo recovery plan.

### 16.3. Roll-forward khi dữ liệu không còn tương thích

Nếu Candidate đã ghi event hoặc dữ liệu mà version cũ không đọc được, rollback code có thể làm hệ thống tệ hơn. Có thể cần:

- Roll-forward bản sửa.
- Adapter đọc cả schema cũ và mới.
- Replay event sau khi consumer tương thích.
- Compensation cho side effect.
- Reconciliation để sửa dữ liệu nghiệp vụ.

Quyết định phải dựa trên dữ liệu và side effect thực tế, không chỉ trạng thái deployment.

## 17. Runbook: Canary function gây lỗi sau khi tăng traffic

**Bối cảnh:** checkout-handler version 42 được đưa vào 10% traffic qua alias production. Sau khi tăng weight, error rate tăng và một số event xử lý trùng. Version 41 là bản đã biết tốt.

### Giai đoạn A — Giữ blast radius

1. Pause tăng weight.
2. Ghi release ID, alias config, function version và invocation source.
3. Xác định lỗi nằm ở HTTP, queue hay cả hai.
4. Phân biệt lỗi Candidate với dependency chung.
5. Lưu metric, trace, event ID và retry count.

### Giai đoạn B — Xác minh target

1. Kiểm tra alias production primary version và additional weight.
2. Kiểm tra API Gateway integration có gọi alias hay không.
3. Kiểm tra event source mapping có gọi alias hay pin version.
4. Kiểm tra Function URL, EventBridge và direct SDK invocation.
5. Kiểm tra Candidate đã ghi dữ liệu hoặc phát side effect nào.

### Giai đoạn C — Rollback routing

1. Đưa alias weight về version 41 hoặc cấu hình routing cũ.
2. Nếu có route riêng, chuyển API integration về alias/target đã biết tốt.
3. Với event mapping, pause/đổi target theo runbook phù hợp nếu cần.
4. Xác minh request/invocation mới không còn tới version 42.
5. Không xóa event đang retry hoặc message trong DLQ.

### Giai đoạn D — Xác minh phục hồi

1. Chạy HTTP smoke test qua API Gateway production route đã kiểm soát.
2. Gửi event thử nghiệm an toàn qua đúng queue/topic.
3. Kiểm tra error/duration/throttle và queue age.
4. Đối soát duplicate side effect theo idempotency key.
5. Xác minh metric theo version 41 và invocation source.
6. Chỉ đóng incident khi business flow phục hồi và backlog có kế hoạch xử lý.

### Giai đoạn E — Hậu kiểm

- Xác định vì sao Candidate tạo duplicate.
- Kiểm tra retry và idempotency logic.
- Xác định API/queue có dùng chung release pointer không.
- Giữ version 42 và release metadata để điều tra.
- Sửa contract/test và diễn tập lại trước lần Canary tiếp theo.

## 18. Bài thực hành: xác định invocation target và rollback đúng lớp

**Bối cảnh:** checkout-handler có version 41 và 42. API Gateway stage prod gọi alias production. EventBridge rule gọi alias, nhưng một SQS event source mapping lại trỏ trực tiếp version 41. Function URL đang gắn với alias khác tên preview. Sau khi chuyển alias production sang version 42, HTTP API đã chạy v42 nhưng queue consumer vẫn chạy v41.

### Nhiệm vụ

1. Vẽ sơ đồ function version, alias, API stage, Function URL và event source mapping.
2. Phân biệt invocation point nào gọi alias production, alias preview và version 41 trực tiếp.
3. Xác định vì sao đổi alias production không làm SQS mapping chuyển sang v42.
4. Tạo release record cho v41/v42 gồm digest, config version và schema compatibility.
5. Thiết kế smoke test riêng cho API Gateway, Function URL và SQS.
6. Cấu hình Canary weight cho HTTP traffic và xác minh metric theo executed version.
7. Đề xuất rollout cho SQS consumer mà không xử lý trùng message.
8. Kiểm tra idempotency, retry, DLQ và partial batch failure.
9. Mô phỏng v42 ghi event schema mới; đánh giá khả năng rollback về v41.
10. Thực hiện rollback alias production về v41 và kiểm tra mọi invocation point.
11. Xác định route/trigger nào cần thay đổi độc lập.
12. Ghi runbook và điều kiện promotion cho lần phát hành tiếp theo.

### Ma trận kiểm thử

| Invocation point | Target cấu hình | Version nhận invocation | Cách xác minh |
|---|---|---|---|
| API Gateway prod | Alias production | Theo alias routing | Trace + executed version |
| EventBridge | Alias production | Theo alias routing nếu target hỗ trợ | Event ID + version metric |
| SQS mapping | Version 41 trực tiếp | Version 41 | Mapping ARN + log version |
| Function URL preview | Alias preview | Theo alias preview | HTTP response metadata |
| Direct SDK invoke | Function/version/alias được code gọi | Theo target ARN | Code/config search + trace |

### Câu hỏi tự kiểm tra

1. **Function version và alias khác nhau thế nào?**  
   *Version là snapshot triển khai; alias là pointer ổn định có thể trỏ tới version và có thể mang routing weight.*

2. **Đổi alias production có tự chuyển mọi trigger không?**  
   *Không. Chỉ invocation point gọi alias đó mới đi theo alias; trigger pin version hoặc target khác cần cập nhật riêng.*

3. **API stage prod có phải function version không?**  
   *Không. Stage quản lý môi trường/cấu hình API; integration của stage có thể trỏ tới alias hoặc target function.*

4. **Vì sao Canary 10% không luôn tương đương 10% user?**  
   *Router có thể chia theo request hoặc invocation; session affinity, retry, event partition và traffic mix làm tỷ lệ thực tế khác nhau.*

5. **Rollback function code có hoàn tác payment hoặc event đã phát không?**  
   *Không. Side effect đã hoàn tất cần idempotency, compensation hoặc reconciliation riêng.*

6. **Khi nào event consumer không nên dùng ngay version cũ sau rollback?**  
   *Khi message/data mới không còn tương thích hoặc đã có side effect cần xử lý; cần adapter, roll-forward hoặc recovery plan.*

## 19. Checklist trước khi phát hành serverless

**Version và release record**

- [ ] Artifact/package được định danh bất biến.
- [ ] Function version/revision/slot được ghi rõ.
- [ ] Alias/stage/route đang trỏ tới target nào đã được lưu.
- [ ] Config, secret reference, runtime và permission được version hóa.
- [ ] Schema/API/event contract tương thích với version cũ.
- [ ] Có release ID nối artifact, config và invocation source.

**Invocation và routing**

- [ ] Liệt kê đầy đủ API, Function URL, queue, stream, event bus, scheduler và workflow.
- [ ] Kiểm tra từng target ARN/URI có gọi alias, revision hay version trực tiếp.
- [ ] Xác minh router thực sự hỗ trợ traffic split cần dùng.
- [ ] Kiểm tra session affinity/cohort và semantics của event routing.
- [ ] Không có direct invocation ngoài inventory.
- [ ] Route test xác nhận đúng Candidate version.

**Health và observability**

- [ ] Health/smoke test đi qua đúng invocation point.
- [ ] Metric phân biệt version/revision/alias/route.
- [ ] Có error, duration, cold start, throttle và concurrency.
- [ ] Có retry, DLQ, queue age và duplicate metric.
- [ ] Có business correctness gate.
- [ ] Có minimum sample và observation window.
- [ ] Có PASS/FAIL/INCONCLUSIVE.

**Promotion và rollback**

- [ ] Có bước pause và tăng traffic theo policy.
- [ ] Stable version còn tồn tại và có thể invoke.
- [ ] Alias/route/slot rollback được thử nghiệm.
- [ ] Event source mapping có kế hoạch riêng.
- [ ] Data/schema/side effect có compensation hoặc roll-forward plan.
- [ ] Có owner và runbook cho từng invocation point.
- [ ] Đã diễn tập rollback qua endpoint production tương ứng.

**Kết luận:** triển khai serverless an toàn cần phân biệt phiên bản hàm với điểm gọi và lớp định tuyến. Function version/revision xác định code được thực thi; invocation point xác định request hoặc event đi vào từ đâu; alias, stage, route, traffic allocation hoặc slot quyết định target nào nhận invocation. Đổi một alias không tự chuyển trigger đang gọi version trực tiếp, và rollback code không đảo ngược event hay side effect đã hoàn tất. Hãy inventory mọi invocation point, pin artifact bất biến, kiểm tra routing và event compatibility, quan sát theo version rồi mới promotion hoặc rollback.
