# Tránh buộc mọi ứng dụng dùng chung một kiến trúc hoặc công nghệ

## Mục tiêu bài học

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được xây dựng như **một sản phẩm nội bộ**. Developer có thể tự tạo dịch vụ, cấp tài nguyên, kiểm thử, triển khai và vận hành theo những **lộ trình chuẩn (golden paths)**, được hỗ trợ bởi service catalog, template, self-service API, chính sách bảo vệ và cơ chế đo trải nghiệm nhà phát triển.

Một sai lầm dễ mắc là biến golden path thành **một kiến trúc hoặc một bộ công nghệ duy nhất cho mọi nhu cầu**: mọi thành phần đều phải là microservice, mọi job đều phải chạy Kubernetes, mọi hệ thống đều phải dùng cùng ngôn ngữ hay cùng loại database. Điều này giúp đội nền tảng giảm số mẫu ban đầu nhưng có thể ép ứng dụng vào mô hình không phù hợp, tăng độ phức tạp và tạo ra các “đường vòng” không được hỗ trợ.

**Thông điệp cốt lõi:** Chuẩn hóa **hợp đồng và kết quả** mà tổ chức cần bảo đảm; cho phép sự khác biệt **có lý do, có ranh giới và có hỗ trợ** trong kiến trúc và công nghệ.

Sau bài này, bạn có thể:

1. Phân biệt **chuẩn hóa năng lực nền tảng** với **bắt buộc một stack triển khai**.
2. Chọn golden path dựa trên workload, đặc điểm dữ liệu, yêu cầu tin cậy, đội ngũ và vòng đời thay vì sở thích công cụ.
3. Thiết kế một danh mục các golden path và capability dùng chung, tránh trùng lặp nhưng không tạo một “template vạn năng”.
4. Xác định **invariants** bắt buộc về sở hữu, bảo mật, artifact, chính sách và quan sát mà mọi công nghệ đều phải đáp ứng.
5. Thiết kế hợp đồng self-service, template và các adapter có phiên bản để hỗ trợ nhiều kiểu workload.
6. Đánh giá chi phí của đa dạng công nghệ: học tập, kiểm thử, nâng cấp, vận hành, hỗ trợ và khả năng thoát khỏi công nghệ.
7. Đặt quy trình chọn đường chuẩn, ngoại lệ và phản hồi sản phẩm dựa trên bằng chứng thực tế.

**Tình huống xuyên suốt:** Một doanh nghiệp có ba nhu cầu: **inventory-api** phục vụ yêu cầu đồng bộ, **notification-worker** xử lý sự kiện từ hàng đợi và **daily-settlement-job** đối soát theo lịch. Cả ba cùng cần ownership, quyền, CI, truy vết deployment và telemetry, nhưng **không nên mặc nhiên có cùng topology, giao thức, chiến lược mở rộng hay chế độ phục hồi**.

## 1. Phân biệt chuẩn hóa với đồng nhất kiến trúc

### 1.1. Golden path là “con đường được lát sẵn”, không phải khuôn duy nhất

Golden path cung cấp một cách làm có khả năng tái sử dụng, đã được kiểm chứng và dễ bắt đầu cho một **nhóm trường hợp sử dụng**. Đội nền tảng thực hiện sẵn những việc lặp lại: tạo repository, chọn profile tài nguyên, cấu hình identity, build và triển khai có kiểm soát, đưa metadata vào catalog, tạo log/metric/trace, sinh tài liệu và runbook.

Golden path tốt giảm những quyết định kỹ thuật không tạo khác biệt nghiệp vụ. Nó **không được ngầm áp đặt** rằng mọi ứng dụng đều có cùng:

- Cách phân chia thành phần: modular monolith, microservice, worker, pipeline dữ liệu.
- Mô hình giao tiếp: đồng bộ, bất đồng bộ, event-driven hoặc batch.
- Mô hình trạng thái: stateless, stateful, externalized state, checkpoint.
- Ngôn ngữ và framework: được chọn theo yêu cầu kỹ thuật và năng lực hỗ trợ.
- Hệ chạy: container, serverless, job scheduler, managed service hoặc môi trường chuyên biệt.
- Loại dữ liệu: quan hệ, tài liệu, key-value, object storage, stream, cache.
- Chiến lược triển khai: rolling, canary, replace-job, blue/green, migration có state.
- SLI/SLO: HTTP latency, queue lag, thời gian hoàn tất job, độ tươi dữ liệu hoặc phục hồi checkpoint.

Các khác biệt này có thể **là đặc điểm cốt lõi của bài toán**, không phải tùy biến mang tính sở thích.

### 1.2. Ba lớp thường bị nhầm

| Lớp | Câu hỏi cần trả lời | Ví dụ | Có cần thống nhất toàn tổ chức? |
|---|---|---|---|
| **Nguyên tắc và tiêu chuẩn bắt buộc** | Chúng ta cần bảo đảm điều gì? | Owner, identity, access policy, audit, provenance, telemetry cơ bản | Thường cần nhất quán ở cấp hợp đồng |
| **Kiến trúc giải pháp** | Các thành phần cộng tác, giữ state và thất bại thế nào? | Modular monolith, event consumer, batch, CQRS, stream processor | Không; phải phù hợp use case |
| **Công nghệ thực hiện** | Dùng công cụ/runtime nào để triển khai kiến trúc? | Java, Go, Node.js, container, managed queue | Có tập được hỗ trợ, không nhất thiết chỉ một |

Ví dụ **được yêu cầu có authentication, version và deployment audit** là tiêu chuẩn. **Buộc mọi chức năng thành microservice** là lựa chọn kiến trúc. **Buộc mọi microservice phải dùng một framework cụ thể** là quyết định công nghệ. Ba việc có tính chất và chi phí khác nhau.

### 1.3. Vì sao monoculture kỹ thuật có thể nguy hiểm?

- **Sai độ phù hợp:** batch job phải vận hành như web API dẫn đến những health check, scaling và retry không có ý nghĩa.
- **Chi phí phân tán:** chia monolith đơn giản thành nhiều service tăng giao tiếp mạng, dependency và công việc vận hành.
- **Khả năng phục hồi kém:** dùng chiến lược rollout stateless cho stream processor đang giữ state có thể phá checkpoint hoặc gây xử lý trùng.
- **Mở rộng sai chiều:** tăng replicas không giúp giảm một bottleneck do giới hạn license, lock database hoặc xử lý tuần tự.
- **Phụ thuộc nền tảng:** đội phải biết chi tiết về Kubernetes, controller và YAML dù nhu cầu chỉ là chạy một job theo lịch.
- **Shadow platform:** khi path cứng nhắc, team sẽ tự làm pipeline/hạ tầng khác mà không đăng ký trong catalog.
- **Rủi ro tập trung:** một lỗi toolchain, runtime hay dependency dùng chung có thể tác động đến nhiều ứng dụng; đồng nhất không bảo đảm đơn giản trong vận hành.

Mặt khác, **đa dạng vô hạn** cũng tạo gánh nặng: mọi framework đều cần cập nhật, image scanning, tài liệu, CI, support và người có kỹ năng. Mục tiêu không phải “ai cũng chọn bất cứ thứ gì”, mà là **ít lựa chọn được hỗ trợ, có đủ độ phủ nhu cầu và có cơ chế mở rộng có kiểm soát**.

## 2. Chọn kiến trúc từ đặc điểm workload, không từ công cụ quen tay

### 2.1. Những chiều cần khảo sát

Trước khi quyết định dùng một path, hãy trả lời:

1. **Tương tác:** người dùng chờ phản hồi ngay, xử lý sự kiện sau, hay chạy theo lịch?
2. **Tính trạng thái:** workload có cần lưu state trong bộ nhớ/đĩa giữa các lần xử lý, hay có thể chạy lại hoàn toàn?
3. **Dữ liệu:** kích thước, độ nhạy, vùng lưu trữ, giao dịch, nhất quán và yêu cầu recovery?
4. **Khả năng mở rộng:** tăng request rate, số worker song song, kích thước batch, dung lượng state hay throughput của stream?
5. **Độ trễ:** điều gì cần đáp ứng trong mili giây; điều gì được phép xử lý sau vài phút/giờ?
6. **Độ tin cậy:** khi thất bại thì retry, replay, bù trừ, rollback hay restore checkpoint?
7. **Tần suất thay đổi:** code nghiệp vụ được cập nhật thường xuyên hay job ổn định, ít lần chạy?
8. **Mô hình đội ngũ:** có ai hiểu stack này, trực production, nâng version, xử lý security advisories?
9. **Nhu cầu tích hợp:** các hệ thống nội bộ cần API đồng bộ, event schema hay output file?
10. **Giới hạn nền tảng:** quota, compliance, vùng, runtime, catalog và capability đã có?

Chỉ sau khi xác định những yêu cầu này, nhóm mới nên chọn topology và stack được hỗ trợ. “Dùng microservices vì công ty theo microservices” không phải phân tích nghiệp vụ hay vận hành.

### 2.2. Các archetype phổ biến

| Workload / kiến trúc | Ví dụ | Đường chuẩn phù hợp | Bằng chứng sức khỏe cần đo |
|---|---|---|---|
| **HTTP/gRPC API stateless** | inventory-api, pricing-api | API service có readiness/traffic routing | Request success, latency, error rate, saturation |
| **Queue consumer / worker** | notification-worker | Background worker có queue identity, retry policy | Message processed, queue lag, failure, dead-letter |
| **Scheduled batch** | daily-settlement-job | Scheduled job với trigger, quota, logs, output | Job completion, duration, output correctness |
| **Event-driven integration** | Nhận business event, gọi downstream | Event consumer/producer path có schema contract | Event delivery, idempotency, lag và trace |
| **Stateful stream processing** | Aggregate sự kiện theo thời gian | Stream processor path hoặc capability chuyên biệt | Checkpoint, watermark/lag, restore, state size |
| **Frontend static hoặc edge app** | Customer web portal | Frontend path có build/publish và CDN/edge policy | Build deploy, HTTP delivery, client errors |
| **Data pipeline / ETL** | Nạp dữ liệu vào warehouse | Data orchestration path với quality contract | Freshness, completeness, data quality, lineage |
| **Managed database/cache/queue** | Phụ thuộc của service | Capability self-service, không phải template web | Resource ready, auth, backup, connection test |
| **GPU/inference** | Model serving hoặc training job | Workload đặc thù với accelerator profile | Inference/processing time, GPU use, model/version |
| **Modular monolith** | Ứng dụng nghiệp vụ nhiều module nội bộ | App path hỗ trợ một deployable, module boundaries | Build/test, response health, dependency metrics |

Bảng là **gợi ý thiết kế**. Một workload thực tế có thể gồm nhiều archetype và vẫn không cần microservice riêng cho mỗi chức năng. Ví dụ API có thể enqueue việc nặng vào worker, dùng database managed và frontend path cùng một domain sản phẩm.

### 2.3. Dùng “fit check” trước khi scaffold

Thay vì hiển thị một danh sách dài tên template, portal có thể hỏi ít câu hỏi chức năng:

- Dịch vụ nhận yêu cầu trực tiếp hay chủ yếu tiêu thụ message?
- Có phải xử lý lặp theo lịch hay xử lý liên tục?
- Cần giữ state giữa các lần xử lý không?
- Có yêu cầu latency/throughput hoặc thiết bị chuyên biệt không?
- Dữ liệu thuộc mức phân loại nào và môi trường nào?
- Yêu cầu có nằm trong phạm vi một golden path đang hỗ trợ không?

**Không tự suy công nghệ từ vài câu hỏi rồi quyết định thay developer.** Portal nên đưa ra một hoặc vài lựa chọn, lý do khuyến nghị, điều kiện và đường tiếp tục khi nhu cầu chưa được hỗ trợ.

## 3. Chuẩn hóa “hợp đồng ngoài”, cho phép “kiến trúc bên trong”

Một mô hình hữu ích là tách **platform envelope** (hợp đồng bao quanh dịch vụ) và **implementation choices** (lựa chọn thực hiện của đội ứng dụng).

### 3.1. Platform envelope

Bất kể service chạy bằng Java hay Go, container hay managed job, nền tảng có thể yêu cầu:

- Có **service ID**, owner, environment, lifecycle và kênh hỗ trợ trong catalog.
- Identity và authorization theo nguyên tắc quyền tối thiểu.
- Secret được quản lý qua cơ chế hỗ trợ, không xuất plaintext ra Git hoặc logs.
- Artifact và deployment có provenance, source commit, version/digest và audit.
- Guardrails về dữ liệu, network exposure, tài nguyên, policy và compliance.
- Có tín hiệu health/observability **phù hợp loại workload**.
- Có runbook, escalation, cách khôi phục hoặc kết thúc công việc.
- Có chính sách phiên bản và phạm vi hỗ trợ được công bố.

Đây là **đặc tính muốn bảo đảm**, không nhất thiết là **cách cài đặt bắt buộc**. Một serverless function và một container service có thể thực hiện kiểm soát identity khác nhau nhưng đều chứng minh quyền giới hạn, audit và khả năng thu hồi.

### 3.2. Các điểm biến thiên có kiểm soát

| Quyết định | Nền tảng chuẩn hóa | Đội ứng dụng/capability có thể chọn |
|---|---|---|
| Service identity | ID/owner và access contract | SDK/adapter tương thích với runtime |
| Source/build | Artifact traceability và gate | Ngôn ngữ, build tool nằm trong support matrix |
| Deployment | Record, policy, khả năng xác minh kết quả | Rolling, job run, stream upgrade hoặc cách khác được hỗ trợ |
| Storage | Quyền, backup, phân loại dữ liệu và connection contract | Loại database phù hợp semantics/queries |
| Networking | Nguyên tắc exposure và auth | HTTP, event, gRPC, internal-only theo use case |
| Observability | Tên service/env/version, privacy/retention, signal tối thiểu | Metrics/health phù hợp API, worker, batch, stream |
| Resilience | Recovery expectations, trách nhiệm và evidence | Retry/idempotency, rollback, checkpoint, reconciliation |
| Support | Phiên bản, owner, trạng thái vòng đời | Phạm vi công nghệ được hỗ trợ hoặc off-ramp |

**Invariant không có nghĩa phải giống chính xác một file YAML**. Nếu platform dùng admission controller cho container và một policy service cho managed resource thì các cơ chế có thể khác nhau, nhưng chúng phải chứng minh cùng mục tiêu kiểm soát.

### 3.3. Sơ đồ kiến trúc logic

~~~mermaid
flowchart TD
  Dev["Developer / Team"] --> Portal["Developer portal + Service catalog"]
  Portal --> Intent["Self-service API / Intent contract"]
  Intent --> Policy["Validation + policy / ownership"]
  Policy --> Select{"Workload / capability phù hợp"}
  Select --> API["API app path"]
  Select --> Worker["Queue worker path"]
  Select --> Batch["Batch job path"]
  Select --> Stream["Streaming capability / managed off-ramp"]
  API --> Adapter["Runtime / provisioning adapters"]
  Worker --> Adapter
  Batch --> Adapter
  Stream --> Adapter
  Adapter --> Registry["Artifact, deployment record, audit"]
  Adapter --> Telemetry["Telemetry + service metadata"]
  Registry --> Catalog["Catalog / operability links"]
  Telemetry --> Catalog
~~~

Đây là kiến trúc **logic**. Tổ chức không nhất thiết phải xây một orchestration service phức tạp hoặc một portal duy nhất cho mọi thao tác. Quan trọng hơn số microservice bên trong IDP là **hành trình self-service nhất quán và các contract dùng chung**.

## 4. Thiết kế nhiều golden path mà không tạo một “template vạn năng”

### 4.1. Khi nào nên tách một golden path riêng?

Một path mới đáng cân nhắc khi nhóm workload có **nhiều bước hoặc contract khác nhau**, ví dụ:

- Định nghĩa health và completion khác nhau.
- Cách provision dependency và cấp quyền khác đáng kể.
- Build/package/deploy theo lifecycle riêng.
- Policy, SLO và support model khác.
- Có nhu cầu đủ thường xuyên hoặc đủ giá trị để duy trì sản phẩm.
- Có thể xác định rõ owner, roadmap, quickstart, test và thời hạn hỗ trợ.

Ngược lại, chỉ khác một giá trị CPU hoặc một runtime version trong cùng contract có thể là **profile của path hiện có**, không cần tạo thêm path.

### 4.2. Taxonomy hai tầng: workload path và capability

Để tránh chồng chéo, nên tổ chức:

1. **Workload path** hướng dẫn toàn bộ vòng đời của một ứng dụng: HTTP API, background worker, scheduled batch, frontend, stateful stream.
2. **Shared capability** cấp một tài nguyên hoặc chức năng tái dùng: managed database, queue, cache, secrets, identity, artifact registry, telemetry, feature flags.

Một HTTP API và worker có thể cùng dùng **managed database capability**, nhưng không cần cùng pipeline rollout hay cùng health contract. Nền tảng có thể tái sử dụng adapter policy/identity và metadata thay vì copy toàn bộ template cho từng công nghệ.

### 4.3. Mô hình catalog dễ khám phá

Ví dụ catalog path nội bộ:

| Path / capability | Mô tả theo nhu cầu | Trạng thái | Điều kiện nổi bật |
|---|---|---|---|
| **HTTP API** | Phục vụ request đồng bộ, stateless | Supported | Runtime, traffic exposure và SLO được hỗ trợ |
| **Queue Worker** | Xử lý message bất đồng bộ | Supported | Queue contract, idempotency, retry, DLQ |
| **Scheduled Job** | Xử lý theo lịch, có đầu ra rõ | Supported | Timeouts, concurrency, job completion |
| **Static Frontend** | Phát hành web artifact | Supported | Build/deploy/CDN policy, auth/exposure |
| **Stateful Stream** | Xử lý liên tục có checkpoint | Preview hoặc Supported nếu đủ năng lực | Recovery/state compatibility, owner rõ |
| **Managed Database** | Cấp database dùng trong ứng dụng | Capability được hỗ trợ | Dữ liệu, auth, backup, version |
| **GPU Workload** | Inference/training cần accelerator | Preview hoặc off-ramp nếu chưa hỗ trợ | Quota, registry, policy, cost |

Những trạng thái trong bảng là **minh họa**, không phải thông tin sản phẩm thực tế của tổ chức. Không được đánh nhãn “Supported” cho path chỉ có template chưa kiểm tra hoặc chưa có đội nhận hỗ trợ.

### 4.4. Một path nên có hợp đồng sản phẩm

Mỗi path công bố rõ:

- **Jobs-to-be-done và non-goals:** làm được việc nào, không dành cho việc nào.
- **Điều kiện tiên quyết:** quyền, quota, loại dữ liệu, runtime, kỹ năng cần thiết.
- **Default và supported choices:** những profile/framework nào được kiểm thử.
- **Definition of Done:** kết quả người dùng đạt được, không chỉ repository được tạo.
- **Guardrails:** policy và lỗi có thể hành động.
- **Support contract/version:** phạm vi, owner, vòng đời và đường nâng.
- **Quickstart và troubleshooting:** từ đầu tới kết quả có kiểm chứng.
- **Off-ramp/alternatives:** khi workload khác biệt, đi tiếp bằng cách nào.

Việc này giảm áp lực thêm hàng trăm tham số vào một form tạo dịch vụ chung.

## 5. Self-service API thiết kế theo ý định, không theo chi tiết vendor

Một API trung tâm không nhất thiết phải có **một schema đồng nhất tuyệt đối cho mọi loại workload**. Có thể dùng **metadata chung** và các schema chi tiết theo workload/capability.

### 5.1. Metadata chung

~~~yaml
# Cấu trúc ý định ví dụ do IDP định nghĩa, không phải CRD Kubernetes sẵn có.
apiVersion: platform.example/v1
kind: WorkloadRequest
metadata:
  name: inventory-api
  owner: team-inventory
  environment: dev
spec:
  path:
    id: http-api
    version: "2.1"
  classification:
    data: internal
  workload:
    type: http-service
    runtimeProfile: java-lts
    resourceProfile: small
    networkExposure: internal
  capabilities:
    telemetry: standard
    database: managed-relational
~~~

Developer khai báo **ý định**. Backend áp validation, auth, quota, policy, version và ánh xạ vào việc triển khai. Như vậy có thể thay đổi hạ tầng mà không bắt người dùng biết mọi chi tiết node, subnet hoặc controller.

### 5.2. Worker có schema phù hợp riêng

~~~yaml
apiVersion: platform.example/v1
kind: WorkloadRequest
metadata:
  name: notification-worker
  owner: team-notification
  environment: dev
spec:
  path:
    id: queue-worker
    version: "1.8"
  classification:
    data: internal
  workload:
    type: queue-consumer
    runtimeProfile: node-lts
    concurrencyProfile: standard
  messaging:
    queueCapabilityRef: notifications-queue-dev
    retryProfile: bounded-backoff
    deadLetter: enabled
  capabilities:
    telemetry: worker-standard
~~~

Với worker, những tham số có giá trị là queue, concurrency, backoff, dead-letter, **không phải public ingress hay HTTP readiness mặc định**. Cấu hình retry phải tôn trọng semantics nghiệp vụ; tránh hứa “exactly once” chỉ bằng một flag khi hạ tầng và handler không bảo đảm điều đó.

### 5.3. Batch có contract completion khác

~~~yaml
apiVersion: platform.example/v1
kind: WorkloadRequest
metadata:
  name: daily-settlement-job
  owner: team-finance
  environment: staging
spec:
  path:
    id: scheduled-job
    version: "1.4"
  classification:
    data: confidential
  workload:
    type: batch
    runtimeProfile: python-supported
    resourceProfile: medium
  schedule:
    expression: "0 2 * * *"
    timeZone: "Asia/Ho_Chi_Minh"
    concurrencyPolicy: forbid-overlap
    deadlineSeconds: 7200
  capabilities:
    telemetry: job-standard
    outputStorage: managed-object-store
~~~

Đây là schema **minh họa của IDP**, không bảo đảm tương ứng trực tiếp với cron scheduler nào. Lịch theo múi giờ phải tính cả semantics của hệ điều phối và chính sách xử lý job bị lỡ; nếu backend không hỗ trợ múi giờ, không nên âm thầm chuyển đổi gây lệch giờ. Dữ liệu confidential có thể kéo theo review bổ sung tùy chính sách.

### 5.4. Phần chung và phần chuyên biệt

Nên dùng:

- **Common envelope:** service ID, owner, environment, path ID/version, phân loại dữ liệu, labels, trạng thái operation.
- **Typed workload spec:** HTTP, worker, batch, stream, database capability có schema riêng.
- **Capability references:** tham chiếu tài nguyên quản lý thay vì hardcode endpoint/credentials.
- **Resolved configuration preview:** developer nhìn thấy giá trị mặc định và các hệ quả policy trước khi tạo.
- **Versioned response/errors:** trạng thái và mã lỗi rõ, tương thích với CLI/portal.
- **Post-provision evidence:** repo, catalog entry, artifact, deployment, health, dashboard và runbook.

Một schema có hàng trăm trường tùy chọn cho mọi loại workload thường cho phép nhiều tổ hợp vô nghĩa. **Discriminated union theo workload type** hoặc các endpoint/capability contracts riêng có thể giúp validation rõ hơn.

## 6. Chọn kiến trúc theo các câu hỏi khó nhất

### 6.1. Modular monolith hay microservices?

**Modular monolith** có thể là lựa chọn tốt khi:

- Nhóm còn nhỏ, ranh giới domain đang thay đổi.
- Nhiều quy trình nghiệp vụ cần giao dịch nội bộ rõ ràng.
- Muốn đơn giản hóa deploy, tracing giữa thành phần và vận hành.
- Có khả năng kiểm soát module boundaries bằng code ownership và test.

**Microservices** có thể phù hợp khi:

- Có bounded contexts và ownership độc lập tương đối ổn định.
- Các nhóm thực sự cần phát hành/mở rộng độc lập.
- Chi phí network, distributed tracing, versioned contracts và điều phối dữ liệu được chấp nhận.
- Có năng lực vận hành nhiều deployable, SLO và incident response.

**Không chọn microservices chỉ vì IDP cung cấp template microservice.** Một ứng dụng đơn khối nhưng có module rõ và được chạy trên nền tảng có chính sách vẫn có thể là “paved road” tốt. Ngược lại, một hệ thống đã có nhiều bounded context có thể được phục vụ bằng nhiều workload path, không cần một monolith bắt buộc.

### 6.2. Gọi đồng bộ hay xử lý bất đồng bộ?

| Tiêu chí | Đồng bộ API | Hàng đợi / event-driven |
|---|---|---|
| Người gọi cần kết quả ngay | Thường phù hợp | Cần kết quả gián tiếp hoặc callback |
| Spikes tải | Phải kiểm soát concurrency và downstream | Queue có thể hấp thụ burst, nhưng phát sinh lag |
| Retry | Timeout và idempotency của API | Delivery semantics, retry/DLQ và duplicate handling |
| Tính nhất quán | Dễ hình dung theo request hơn; giao dịch liên service vẫn khó | Thường eventual consistency, cần reconciliation |
| Vận hành | Latency/errors và availability | Queue lag, poison message, consumer health |
| Failure mode | Timeout, fan-out, cascading failure | Backlog, retries storms, duplicate/out-of-order |

Có trường hợp cần kết hợp: HTTP API ghi một yêu cầu, trả mã theo contract, worker xử lý phần nặng. Cần xác định giao dịch, trạng thái workflow và độ bền dữ liệu phù hợp, không mặc định event-driven luôn tốt hơn.

### 6.3. Database không phải một tham số đơn giản

**Managed relational database** phù hợp khi cần ràng buộc giao dịch, truy vấn có quan hệ và mô hình dữ liệu hợp lý. Object store có ưu điểm cho blob, dữ liệu lớn, batch input/output; key-value có thể phù hợp lookup truy cập theo key; warehouse phục vụ analytics; stream có đặc trưng riêng.

Không ép mọi domain dùng cùng database chỉ vì provisioning đơn giản. Nhưng cũng không thêm mọi database phổ biến nếu đội nền tảng không bảo đảm backup, version, security, observability, support hoặc migration. **Mở capability theo nhu cầu có chứng cứ và trách nhiệm vận hành thực tế.**

### 6.4. Runtime: container không đồng nghĩa với kiến trúc

Container chỉ là một cách đóng gói/chạy ứng dụng. Một API, worker và job đều có thể chạy container nhưng có lifecycle và SLI khác nhau. Một nền tảng có thể chọn container để tái sử dụng một phần quản lý mà vẫn cung cấp **các path khác nhau**, hoặc cấp managed/serverless runtime khi phù hợp.

Developer không nên phải biết Kubernetes Deployment/Job/StatefulSet để yêu cầu “chạy API”, “xử lý message”, “chạy job theo lịch” nếu self-service API có thể diễn đạt nhu cầu. Tuy nhiên, các ranh giới như startup behavior, resource limit và storage semantics vẫn phải được công bố khi ảnh hưởng đến mã ứng dụng.

## 7. Khung quyết định chọn golden path và công nghệ

Một decision framework không nên thay con người bằng bộ câu hỏi trắc nghiệm rồi **áp một kiến trúc tự động**. Nó giúp làm rõ nhu cầu, lọc các lựa chọn không phù hợp và cung cấp bằng chứng để chọn đúng **con đường được hỗ trợ**.

### 7.1. Cây quyết định định hướng workload

~~~mermaid
flowchart TD
    Need["Nhu cầu nghiệp vụ / vận hành"] --> Data{"Có xử lý dữ liệu/state đặc thù?"}
    Data -- "Có: stream/stateful" --> Stream{"IDP có streaming path được hỗ trợ?"}
    Stream -- "Có" --> SPath["Chọn streaming path và hợp đồng checkpoint"]
    Stream -- "Không" --> Off["Đánh giá capability mới / managed off-ramp"]
    Data -- "Không hoặc thông thường" --> Mode{"Cách ứng dụng được kích hoạt?"}
    Mode -- "Request đồng bộ" --> API["HTTP/gRPC API path"]
    Mode -- "Message/event" --> Worker["Queue worker / event path"]
    Mode -- "Theo lịch / batch" --> Batch["Scheduled job / data pipeline path"]
    Mode -- "Build frontend" --> Front["Frontend path"]
    API --> Fit["Kiểm tra rủi ro, quota, quyền và support matrix"]
    Worker --> Fit
    Batch --> Fit
    Front --> Fit
    SPath --> Fit
    Off --> Fit
    Fit --> Decision{"Đáp ứng contract và DoD?"}
    Decision -- "Có" --> Select["Chọn path/profile, xem effective config"]
    Decision -- "Không" --> Alternative["Chọn alternative/extension/off-ramp có review"]
~~~

**Cách dùng:** nếu workload là một API có tác vụ batch định kỳ, đội có thể cần **API path cho service chính và scheduled job path cho job phụ**, không ép cả hai vào cùng một deployment. Cây quyết định là điểm khởi đầu, không thay việc phân tích dependency, bảo mật và giao dịch.

### 7.2. Architecture Decision Record (ADR) ngắn

Đội phát triển nên có một bản ghi ngắn cho những quyết định làm thay đổi đáng kể mô hình vận hành:

~~~markdown
# ADR-017: Dùng queue worker để gửi thông báo bất đồng bộ

## Bối cảnh
Tác vụ gửi thông báo có độ trễ biến thiên và phụ thuộc nhà cung cấp.
API nhận yêu cầu cần phản hồi nhanh, không chờ nhà cung cấp gửi xong.

## Phương án
A. Gửi đồng bộ trong HTTP request.
B. Đẩy message vào queue và xử lý qua worker được quản lý.
C. Tự vận hành scheduler riêng.

## Quyết định
Chọn B, sử dụng golden path "queue-worker" được hỗ trợ.

## Lý do
Giảm coupling về thời gian; có retry có giới hạn, DLQ, quản lý identity
và observability phù hợp. Chi phí vận hành thấp hơn tự làm scheduler.

## Đánh đổi
Eventual consistency; cần idempotency, theo dõi lag và reconciliation.
API phải thể hiện trạng thái tác vụ theo contract thay vì hứa gửi ngay.

## Kiểm chứng
Xử lý message thử, thử lỗi downstream và duplicate delivery;
đo processing delay; kiểm tra quyền và dead-letter routing.

## Owner / Review
team-notification; xem lại khi workload hoặc yêu cầu latency thay đổi.
~~~

ADR giải thích **vì sao lựa chọn phù hợp trong bối cảnh**, không biến nó thành “mọi đội đều phải dùng queue”. Những quyết định nhỏ chỉ chọn profile resource trong danh mục hỗ trợ có thể không cần ADR riêng, tránh tăng thủ tục không cần thiết.

### 7.3. Thang đánh giá lựa chọn

Khi có nhiều phương án, có thể so sánh định tính:

| Tiêu chí | Trọng số theo bối cảnh | Câu hỏi |
|---|---|---|
| **Fit với job** | Rất cao | Path có đạt DoD thực tế của người dùng không? |
| **Security/data** | Điều kiện bắt buộc | Có thỏa các policy, dữ liệu và quyền không? |
| **Operational readiness** | Cao nếu production | Có telemetry, recovery và on-call phù hợp không? |
| **Supported lifecycle** | Cao | Runtime/capability còn support, có nâng cấp được không? |
| **Complexity** | Tùy mức độ | Có thêm network, distributed state, coordination vô ích không? |
| **Developer capability** | Quan trọng | Team đủ kỹ năng và có tài liệu/hỗ trợ chưa? |
| **Cost** | Có tính dài hạn | Hạ tầng, build, support, migration, license thế nào? |
| **Reversibility** | Cao với công nghệ mới | Có đường rút lui/migration không? |

Những trường như bảo mật hay quy định dữ liệu là **hard constraint**, không thể lấy điểm cao ở cost để bù một vi phạm nghiêm trọng. Các tiêu chí còn lại có thể thảo luận theo nhu cầu, không cần một “điểm tổng” khiến kiến trúc bị chọn máy móc.

### 7.4. Dấu hiệu cần review kiến trúc sâu hơn

- Workload chứa dữ liệu được điều chỉnh đặc biệt hoặc chịu residency nghiêm ngặt.
- Có yêu cầu độ trễ cực thấp, consistency hoặc recovery không phổ biến.
- Dùng runtime/toolchain không có support owner và kế hoạch patch.
- Yêu cầu cấp quyền admin, network công khai hoặc cross-account bất thường.
- Tạo dependency liên service khó giải quyết và khó kiểm thử giao dịch.
- Muốn thay artifact provenance, policy gates hoặc audit của nền tảng.
- Chi phí dự kiến ảnh hưởng đáng kể tới quota/ngân sách hoặc nhiều đội.
- Không có đường rollback/recovery rõ khi cần chuyển đổi trạng thái dữ liệu.

Review nên nhằm **làm sáng tỏ rủi ro và xác định con đường hợp lệ**, không mặc định chặn mọi lựa chọn khác chuẩn.

## 8. Guardrails xuyên công nghệ: kiểm soát cùng mục tiêu ở các lớp khác nhau

Nếu IDP hỗ trợ nhiều runtime, không thể chỉ copy một Kubernetes policy vào mọi môi trường rồi kết luận an toàn. Cần mô tả **mục tiêu bắt buộc** và cơ chế thực thi tương ứng.

### 8.1. Bảng yêu cầu chung và cách chứng minh

| Invariant | Container service | Serverless/managed job | Tính đúng cần kiểm chứng |
|---|---|---|---|
| Workload identity | Service account/RBAC theo runtime | Role/service identity của provider | Quyền giới hạn, không dùng credential chia sẻ không kiểm soát |
| Secret delivery | Secret reference/CSI hoặc cơ chế được hỗ trợ | Managed secret integration | Không rò plaintext, có rotation/thu hồi |
| Network exposure | Ingress/egress policy và auth | Provider network configuration, IAM | Không public ngoài ý định; quyền gọi được kiểm soát |
| Artifact integrity | Registry digest/provenance, gate | Immutable package/release reference | Biết chính xác artifact và source được chạy |
| Policy enforcement | CI/admission/IaC | Provider policy/CI/API gate | Yêu cầu sai bị chặn ở nơi thực thi |
| Resource limits | Requests/limits/quota | Concurrency/memory/duration quota | Không tự tạo blast radius/chi phí quá giới hạn |
| Observability | Log/metric/trace và labels | Provider telemetry adapter | Có service/env/version, signal theo workload |
| Recovery | Rollout/rollback, backup tùy dữ liệu | Redeploy/retry/restore theo capability | Phục hồi được hành vi theo mục tiêu đã công bố |
| Ownership | Labels/catalog | Tags/catalog metadata | Có owner và cách tìm liên hệ |

Với database managed, cần thêm các yêu cầu chuyên biệt như backup/restore, data retention, encryption, version engine và access auditing. **Bảo vệ cùng kết quả không đồng nghĩa chọn cùng biện pháp thực hiện.**

### 8.2. Kiểm tra tại nơi có quyền thực thi

Một luồng kiểm tra nên hoạt động theo nhiều lớp:

1. **Portal:** lọc những tùy chọn không hợp lệ và giải thích lý do.
2. **API:** xác thực danh tính, quyền owner, schema, quota, môi trường và cross-field constraints.
3. **Provisioning:** dùng policy-as-code/IaC validation để cấp đúng loại tài nguyên.
4. **CI/CD:** test, scan, provenance và gate cho artifact được deploy.
5. **Runtime/admission/provider:** kiểm tra cấu hình có hiệu lực, không tin hoàn toàn giá trị từ portal.
6. **Vận hành:** kiểm tra drift và evidence của controls quan trọng.

Với ngôn ngữ hoặc runtime mới, nếu chưa có cách kiểm tra một policy bắt buộc thì **chưa được gọi path đó là supported**. Có thể thử nghiệm trong sandbox theo quyền và giới hạn riêng, nhưng không chuyển thẳng thành lựa chọn production mặc định.

### 8.3. Chuẩn hóa thông báo lỗi thay vì thống nhất stack

Ví dụ một team sử dụng job scheduler và team khác dùng container cluster. Cả hai gặp lỗi quota. IDP có thể dùng một **mô hình lỗi chung**:

~~~json
{
  "code": "RESOURCE_QUOTA_EXCEEDED",
  "serviceId": "daily-settlement-job",
  "environment": "staging",
  "resourceType": "scheduled-job",
  "requestedProfile": "medium",
  "allowedProfiles": ["small"],
  "reason": "Requested resources exceed remaining team quota",
  "resolution": "Choose a smaller profile or request a quota review",
  "documentationRef": "/docs/platform/quotas"
}
~~~

API trả lỗi có thể hành động, còn chi tiết quota trong Kubernetes hay managed scheduler do adapter xử lý. **Không giấu lỗi provider một cách nguy hiểm:** nếu vấn đề là thiếu quyền hoặc capability không hỗ trợ, phải thể hiện rõ loại lỗi, không gộp mọi thứ vào “Internal Server Error”.

## 9. CI/CD và observability có contract chung nhưng DoD khác nhau

### 9.1. Phần pipeline nên dùng chung

Mọi path có thể cùng cam kết:

- Source code có owner và review phù hợp.
- Build/test được chạy trên môi trường kiểm soát và có report.
- Artifact/phiên bản có thể truy vết tới commit và build.
- Security checks theo chính sách, không để người dùng tùy ý bypass.
- Deploy/provisioning có operation ID, environment, actor, trạng thái và audit.
- Có bước xác minh đầu ra trước khi đánh dấu **healthy/complete**.
- Khi lỗi, developer tìm được nguyên nhân, quyền cần có và đường khôi phục.

Nhưng **test và deployment semantics** khác nhau: API cần readiness/smoke, worker cần xử lý message, batch cần kết thúc job và kiểm tra output, stream cần checkpoint và recovery.

### 9.2. So sánh Definition of Done

| Workload | Tín hiệu tạo thành DoD | Lỗi phải phát hiện |
|---|---|---|
| **HTTP API** | Artifact đúng digest, readiness thành công, smoke request pass, logs/metrics đúng service | Ingress sai, readiness false, lỗi mã HTTP |
| **Queue worker** | Consumer hoạt động, xử lý message thử, ack theo contract, DLQ/retry có thể kiểm tra | Queue lag tăng, poison message, duplicate handling lỗi |
| **Scheduled batch** | Trigger đúng lịch/thủ công, job hoàn tất, output và exit code hợp lệ | Job bị lỡ lịch, chạy trùng, timeout, output không đúng |
| **Stream processor** | Checkpoint thực hiện được, xử lý tập dữ liệu thử, restore đạt điều kiện | State corruption, backpressure, lag, checkpoint fail |
| **Frontend static** | Artifact publish thành công, test URL/content phù hợp, headers/auth kiểm tra | Cache stale, routing lỗi, CSP/auth sai |
| **Managed database** | Resource ready, kết nối với identity hợp lệ, backup profile theo contract | Quyền truy cập sai, encryption/backup config không đạt |

Nếu platform gắn nhãn mọi workload là **HEALTHY** ngay khi controller báo “resource created”, báo cáo có thể xanh nhưng user outcome thất bại. Hãy định nghĩa **health contract theo archetype**.

### 9.3. Tham chiếu telemetry thống nhất

Hệ quan sát nên dùng metadata như **service.name, deployment.environment.name, service.version** hoặc các thuộc tính tương đương theo quy ước được hỗ trợ; cần thống nhất với service catalog và kiểm soát cardinality, retention, dữ liệu nhạy cảm.

**Metrics chuyên biệt:**

- API: request rate, error rate, latency, saturation; health và downstream.
- Worker: message throughput, queue lag, retry/failed delivery, DLQ, processing time.
- Batch: thời gian bắt đầu/kết thúc, success/failure, runtime, freshness/output validation.
- Stream: input lag, watermark, checkpoint duration/failures, state size, recovery.
- Managed database: connection errors, saturation, query latency, backup/recovery evidence.

Với tracing, event-driven cần propagation phù hợp qua message context nếu kiến trúc có hỗ trợ; không được giả định mọi job có trace HTTP end-to-end. Mục tiêu là **có thể điều tra sự cố**, không phải mọi runtime đều xuất cùng số metric.

### 9.4. Bộ kiểm thử tự động theo từng path

Một đường chuẩn chỉ đáng tin khi **tạo mới rồi hoạt động được** trong môi trường kiểm thử đại diện.

| Test | API path | Worker path | Batch path |
|---|---|---|---|
| Scaffold | Tạo repo/API mẫu | Tạo repo/consumer mẫu | Tạo repo/job mẫu |
| Build/test | Build, unit/contract test | Handler/queue contract test | Dataset/output validation test |
| Policy | Identity, network, image | Queue permission, secret, image | Scheduler scope, dữ liệu/quota |
| End-to-end | Deploy + HTTP smoke | Deploy + gửi/nhận message thử | Trigger + chờ hoàn tất job |
| Negative | Readiness fail, public exposure sai | Duplicate/retry, queue denied | Timeout, job overlap, output sai |
| Observability | Request log/metric/trace | Lag/processing signal | Completion/failure/freshness signal |
| Recovery | Rollout/rollback nếu phù hợp | Consumer restart + replay/idempotency | Re-run có kiểm soát hoặc bù trừ |

Cần tránh **test vỏ ngoài mà không test contract thật**: kiểm tra một file YAML tồn tại không chứng minh worker đọc được queue; kiểm tra pod Running không chứng minh batch hoàn tất đúng dữ liệu.

## 10. Giới hạn đa dạng công nghệ bằng một danh mục được hỗ trợ

Không có sự đối lập tuyệt đối giữa **tự do chọn công nghệ** và **khả năng hỗ trợ**. Có thể cung cấp lựa chọn theo nhiều mức, với minh chứng tương ứng.

### 10.1. Cấp hỗ trợ cho stack/runtime

| Mức | Ý nghĩa | Yêu cầu kiểm chứng | Trách nhiệm |
|---|---|---|---|
| **Supported/GA** | Được khuyến nghị cho use case đã công bố | Quickstart, template/API, end-to-end tests, on-call, lifecycle | Platform hỗ trợ trong phạm vi hợp đồng |
| **Supported with conditions** | Chạy được nếu môi trường/profile/giới hạn phù hợp | Constraint rõ, test và runbook theo điều kiện | Chia trách nhiệm theo contract |
| **Preview/experimental** | Đang thử nghiệm, chưa đủ cam kết rộng | Sandbox, quyền, quota, giới hạn, feedback | Hỗ trợ theo phạm vi thử nghiệm |
| **Managed off-ramp** | Stack riêng nhưng giữ shared capabilities | Security/telemetry/catalog contract, review và evidence | Platform hỗ trợ adapter; team sở hữu phần riêng |
| **Unsupported** | Chưa có cam kết support | Có thể dùng ngoài path nếu policy cho phép | Team tự nhận trách nhiệm; platform không bảo đảm stack |
| **Prohibited** | Trái chính sách bắt buộc | Phải bị từ chối ở lớp enforcement | Không có lựa chọn “tự chịu rủi ro” để bypass |

Một hệ có thể hỗ trợ **Java và Node.js cho HTTP API**, chỉ hỗ trợ **Go trong worker path**, và cho **Python trong batch path**. Không cần tuyên bố “hỗ trợ Python” cho mọi trường hợp chỉ vì có một Python template.

### 10.2. Compatibility matrix theo tổ hợp có nghĩa

~~~yaml
# Ví dụ cấu hình hỗ trợ do đội nền tảng quản lý, chỉ mang tính minh họa.
goldenPaths:
  - id: http-api
    version: "2.1"
    status: SUPPORTED
    workloads: ["stateless-http"]
    runtimeProfiles: ["java-lts", "node-lts"]
    deploymentProfiles: ["rolling"]
    capabilities: ["managed-db", "managed-queue"]
    telemetryContract: "service-telemetry-v2"
    supportOwner: team-platform-apps

  - id: queue-worker
    version: "1.8"
    status: SUPPORTED
    workloads: ["queue-consumer"]
    runtimeProfiles: ["node-lts", "go-supported"]
    deploymentProfiles: ["worker-managed"]
    capabilities: ["managed-queue"]
    telemetryContract: "worker-telemetry-v1"
    supportOwner: team-platform-workers

  - id: streaming-engine
    version: "0.4"
    status: PREVIEW
    workloads: ["stateful-stream"]
    environments: ["sandbox", "staging"]
    constraints:
      productionAvailable: false
    supportOwner: team-platform-data
~~~

Đây **không phải dữ liệu thực** về khả năng của bất kỳ tổ chức nào. Trong ứng dụng thật, cần bổ sung phiên bản cụ thể, thời hạn hỗ trợ và các ràng buộc kết hợp: runtime A có thể không tương thích với deployment strategy B trên environment C.

### 10.3. Sự đa dạng có chi phí cần được tính trước

Mở thêm một ngôn ngữ hoặc framework trong path có thể tạo ra:

- Template và sample repository cần duy trì.
- Dependency version, runtime/base image và scanning.
- Build runner/cache, thời gian CI, artifact metadata.
- Instrumentation, log/metric/trace SDK và troubleshooting.
- Chính sách vận hành, SLO, on-call và kiến thức hỗ trợ.
- Migration khi runtime/plugin hết vòng đời.
- Test matrix giữa các environment/profile/capability.
- Documentation, quickstart và user support cho người mới.

Không đưa stack thành **Supported** chỉ vì chạy demo thành công. Nên yêu cầu một **product owner**, support owner, test, vận hành và kế hoạch lifecycle có khả năng tài trợ lâu dài.

### 10.4. Tránh cả hai thái cực

**Một stack bắt buộc:** dễ duy trì trước mắt nhưng không phù hợp mọi workload, đẩy độ phức tạp xuống ứng dụng.

**Tự do mọi stack:** tạo hàng trăm tổ hợp, mất khả năng nâng cấp, kiểm chứng và hỗ trợ nhất quán.

**Tập lựa chọn có chủ đích:** duy trì một số path/profile được hỗ trợ theo nhu cầu, có shared capabilities, contract và off-ramp rõ ràng. Đây thường là điểm cân bằng thực dụng.

## 11. Ví dụ thiết kế hệ thống gồm ba loại ứng dụng

### 11.1. Bài toán nghiệp vụ giả định

Một hệ thống quản lý tồn kho và giao dịch có các yêu cầu:

1. **inventory-api:** người dùng cần xem hoặc điều chỉnh tồn kho qua HTTP, có phản hồi nhanh.
2. **notification-worker:** khi có giao dịch hoặc thay đổi quan trọng, gửi thông báo theo queue; dịch vụ downstream có thể chậm hoặc lỗi.
3. **daily-settlement-job:** mỗi ngày đối soát số liệu, xử lý tập dữ liệu lớn và tạo báo cáo.

Nếu bắt tất cả thành HTTP microservice 24/7, job đối soát phải tự dựng scheduler/endpoint điều khiển, worker phải giả lập readiness kiểu API và các team mất khả năng theo dõi đặc trưng của từng loại workload.

### 11.2. Thiết kế kiến trúc phù hợp

~~~mermaid
flowchart LR
    Client["Client / internal systems"] --> API["inventory-api<br/>HTTP API path"]
    API --> DB[("Managed relational DB")]
    API --> Outbox["Event publication / outbox nếu cần"]
    Outbox --> Queue["Managed queue / broker"]
    Queue --> Worker["notification-worker<br/>Queue worker path"]
    Worker --> Notifier["Notification provider"]
    DB --> Batch["daily-settlement-job<br/>Scheduled batch path"]
    Batch --> Report["Managed report/object storage"]
    Portal["IDP / Service catalog"] --> API
    Portal --> Worker
    Portal --> Batch
    Platform["Identity + policy + CI/CD + telemetry"] --> API
    Platform --> Worker
    Platform --> Batch
~~~

Sơ đồ **mang tính định hướng**: cách phát event từ database phải bảo đảm tính nhất quán theo nhu cầu. Nếu dùng outbox, phải có cơ chế publish/retry/dedup tương ứng; không mặc nhiên đảm bảo exactly-once. Luồng đối soát có thể cần snapshot hoặc dữ liệu đã được phê duyệt; không nên chỉ để batch query trực tiếp production DB nặng mà không đánh giá tải và quyền.

### 11.3. Quyết định theo path

| Đặc tính | inventory-api | notification-worker | daily-settlement-job |
|---|---|---|---|
| Kích hoạt | HTTP request | Queue message | Trigger theo lịch/được ủy quyền |
| Trạng thái | Stateless runtime, state ở DB | Message xử lý ngắn, idempotency | Có tiến độ job, checkpoint nếu cần |
| Tài nguyên | Replicas theo traffic | Consumer concurrency theo queue | Parallelism/memory theo batch |
| Lỗi chính | Request timeout/downstream latency | Poison message/retry/DLQ | Job timeout, chạy trùng, output sai |
| Scaling | Request rate, latency/saturation | Queue lag, throughput | Kích thước dữ liệu, thời gian hoàn tất |
| DoD | HTTP smoke + readiness | Xử lý message thử | Hoàn tất job và xác minh report |
| Release | Rolling/canary tùy hỗ trợ | Graceful stop/drain phù hợp | Versioned job spec và replay an toàn |
| Telemetry | API latency/errors | Lag/retries/DLQ | Completion/duration/freshness |
| Ownership | team-inventory | team-notification | team-finance |
| Platform chung | Catalog, auth, artifact, audit | Catalog, auth, artifact, audit | Catalog, auth, artifact, audit |

**Đây là tiêu chuẩn hóa đúng ranh giới:** ba ứng dụng khác nhau về cách xử lý, nhưng cùng khai báo owner, được kiểm tra policy, có artifact/deployment record và telemetry đúng nghĩa.

### 11.4. Luồng tạo và xác minh từng path

**Với inventory-api:**

1. Developer chọn HTTP API path, owner và profile phù hợp.
2. Template tạo repo và pipeline có test; API cấp quyền/managed database theo yêu cầu.
3. CI tạo artifact có provenance; CD deploy bản bất biến.
4. DoD: request thử thành công, readiness/smoke pass, log/metric link tới catalog.
5. Nhóm có thể debug/rollback trong ranh giới hỗ trợ mà không sửa hạ tầng tay.

**Với notification-worker:**

1. Developer chọn queue worker path và tham chiếu queue capability.
2. API kiểm tra quyền consumer, concurrency, retry/DLQ policy và quota.
3. Template có handler idempotency minh họa và integration test với queue test.
4. DoD: message thử được xử lý, trạng thái retry/DLQ quan sát được, telemetry phản ánh lag.
5. Khi provider thông báo lỗi, worker có retry có giới hạn; không gửi trùng vô kiểm soát.

**Với daily-settlement-job:**

1. Developer chọn scheduled job path, lịch chạy, deadline, loại dữ liệu và output capability.
2. API kiểm tra lịch, quyền storage, quota và chính sách môi trường.
3. Pipeline build/test với fixture dữ liệu thử.
4. DoD: job thử kết thúc, output đúng schema/tính nhất quán, runbook chỉ cách rerun có kiểm soát.
5. Đội tài chính quyết định chính sách dữ liệu, đối soát và xử lý sai lệch nghiệp vụ; đội nền tảng hỗ trợ scheduler và capability theo hợp đồng.

### 11.5. Điều gì không cần nhân bản?

Ba path không cần tự xây ba hệ:

- SSO/identity và cơ chế quyền người dùng.
- Service ID, team owner và catalog lifecycle.
- Artifact registry hoặc quy tắc provenance tương đương.
- Chính sách audit/secret/quota.
- Cổng self-service và operation status contract.
- Hạ tầng telemetry ingestion/truy vấn theo định danh.
- Luồng hỗ trợ, versioning, deprecation và feedback.

Các **shared capabilities** được tái dùng; chỉ phần chuyên biệt của từng workload cần adapter, template, health definition và tài liệu riêng.

## 12. Khi một ứng dụng vượt phạm vi các path hiện có

Không có path cho mọi công nghệ là chuyện bình thường. Điều quan trọng là **có một quá trình xử lý nhu cầu khác biệt** thay vì ép dùng path gần giống nhất hoặc bỏ mặc ứng dụng.

### 12.1. Các lựa chọn theo mức rủi ro

1. **Dùng supported profile:** nếu chỉ khác resource/replica/deployment strategy trong giới hạn.
2. **Dùng extension point:** nếu cần custom test, metric, workflow hook nhưng vẫn giữ hợp đồng lõi.
3. **Chuyển alternative supported path:** ví dụ từ HTTP service sang queue worker.
4. **Pilot capability/path mới:** nếu nhu cầu lặp lại, có thể sản phẩm hóa, có chủ sở hữu.
5. **Managed off-ramp:** team dùng runtime riêng nhưng vẫn giữ identity, catalog, artifact, policy và telemetry.
6. **Self-managed solution có phê duyệt:** khi cần stack riêng trong phạm vi policy, team chấp nhận trách nhiệm rõ.
7. **Từ chối yêu cầu:** nếu vi phạm hard constraints không có phương án hợp lệ.

**Unsupported và prohibited khác nhau.** Một công nghệ chưa được nền tảng hỗ trợ có thể được cho phép trong phạm vi tự vận hành; một cấu hình bị cấm vì quyền/dữ liệu không trở thành hợp lệ chỉ vì team nhận tự chịu trách nhiệm.

### 12.2. Hợp đồng off-ramp tối thiểu

Một bản đánh giá nên có:

| Nội dung | Câu hỏi |
|---|---|
| Need/evidence | Vì sao path hiện tại không đáp ứng? Đã thử các lựa chọn nào? |
| Scope | Service, owner, environment, data classification, network |
| Runtime/architecture | Stack mới, phụ thuộc, version, nơi triển khai |
| Shared capabilities | ID, secret store, registry, audit, telemetry sẽ dùng chung ra sao? |
| Risk/guardrails | Chính sách bắt buộc, quota, quyền, recovery |
| Support boundary | Ai vận hành runtime, ai hỗ trợ API/adapter? |
| Verification | DoD/test và bằng chứng tích hợp |
| Review/exit | Khi nào xem lại, nâng cấp, quay về path hoặc retire? |

Cần nhớ: **off-ramp không nhất thiết là ngoại lệ bảo mật**. Nếu stack riêng vẫn đáp ứng đầy đủ policy, review tập trung vào support, năng lực vận hành và khả năng truy vết. Nếu yêu cầu khác chính sách, phải theo cơ chế phê duyệt rủi ro tương ứng và không mặc định bỏ qua quy tắc bắt buộc.

### 12.3. Khi nào nên biến nhu cầu lặp lại thành path mới?

Một tín hiệu có giá trị là nhiều team phải dùng cùng workaround cho cùng một loại workload. Ví dụ ba đội xử lý luồng đều tự dựng checkpoint, runner và telemetry adapter. Đội nền tảng có thể cân nhắc **managed streaming capability/path** nếu:

- Có job chung có thể mô tả rõ, khác biệt đủ lớn so với worker path.
- Đội nền tảng có thể cung cấp support, SLO/capacity và recovery phù hợp.
- Một API/contract ổn định phục vụ được nhiều team, tránh chỉ copy triển khai của một nhóm.
- Có cơ chế migration từ những off-ramp cũ.
- Chi phí platform hóa hợp lý so với nhu cầu và rủi ro hiện tại.

Ngược lại, nếu chỉ một workload nghiên cứu với nhu cầu thay đổi nhanh, một off-ramp có timebox và support boundary rõ có thể hợp lý hơn mở path GA mới.

## 13. Quản lý phiên bản, thay đổi công nghệ và nợ hỗ trợ

Khi một path hỗ trợ nhiều runtime, không nên dùng một cờ **SUPPORTED=true** cho tất cả tổ hợp mà không theo dõi.

### 13.1. Version cần quản lý độc lập

- **Golden path contract:** jobs, DoD, API/profile, support window.
- **Scaffolding template:** cấu trúc repo, mã mẫu, pipeline khởi tạo.
- **Runtime/toolchain:** language version, base image, build runner, SDK.
- **Capability API:** database, queue, telemetry, identity.
- **Delivery contract:** artifact, policy, deploy, release record.
- **Extension interface:** schema và hành vi custom hook.
- **Application version:** nghiệp vụ do team sở hữu.

Một repo được tạo từ template cũ vẫn có thể đạt contract mới sau migration; một repo tạo từ template mới có thể bị đổi cấu hình làm lệch chuẩn. Cần kiểm tra **effective configuration và conformance**, không chỉ metadata “createdFrom”.

### 13.2. Compatibility matrix và vòng đời

| Hợp đồng | Ví dụ tương thích | Bằng chứng cần có |
|---|---|---|
| HTTP API path v2 + Java LTS profile A | Supported nếu tổ hợp đã test | Build, deploy, smoke, telemetry |
| HTTP API path v2 + Node LTS profile B | Supported nếu có CI/runtime adapter | End-to-end test, security gate |
| Worker path v1 + Go profile C | Có điều kiện theo queue adapter | Queue contract, retry/DLQ, policy |
| Batch path v1 + Python profile D | Supported với scheduler/storage profile đã công bố | Job completion, output, permission |
| Stream path preview + custom engine | Chỉ sandbox/staging theo review | Checkpoint, recovery, support boundary |

Không mặc định môi trường và version nào cũng tương thích. Một path preview có thể chạy staging nhưng **chưa được production hỗ trợ**. Cần công bố deprecation/EOS cụ thể theo từng contract/runtime và cung cấp migration guide.

### 13.3. Di chuyển công nghệ có kiểm soát

Khi một team chuyển từ API đồng bộ sang worker bất đồng bộ, đây là **thay đổi kiến trúc**, không chỉ nâng template. Cần xem lại:

- Hợp đồng giao tiếp, mã trạng thái hoặc job ID trả cho caller.
- Tính nhất quán dữ liệu và transaction/outbox nếu cần.
- Idempotency, retry, duplicate/out-of-order message.
- Ownership của queue, broker, event schema và DLQ.
- Monitoring và alert theo lag thay vì chỉ HTTP latency.
- Cách chuyển traffic, bảo đảm xử lý message không mất/trùng vượt ngưỡng chấp nhận.
- Kế hoạch rollback logic và dữ liệu nếu semantics thay đổi.

Nền tảng có thể cung cấp **hai golden path được hỗ trợ và công cụ migration**, nhưng đội ứng dụng phải xác nhận tính đúng nghiệp vụ khi thay đổi mô hình xử lý.

## 14. Đo hiệu quả của danh mục path bằng kết quả người dùng

Đội nền tảng không nên đo thành công bằng **số lượng công nghệ được hỗ trợ** hoặc **số template có trong catalog**. Cần đánh giá mức phù hợp với job thực.

### 14.1. Bộ chỉ số gợi ý

| Chỉ số | Ý nghĩa | Câu hỏi sản phẩm |
|---|---|---|
| **Eligible adoption** | Tỷ lệ workload thực sự phù hợp chọn path tương ứng | Developer có tìm và tin lựa chọn đúng không? |
| **Task completion rate** | Tỷ lệ journey đạt DoD theo workload | Người dùng có làm xong việc không? |
| **Time to first useful result** | Thời gian từ yêu cầu hợp lệ tới API healthy/message processed/job complete | Path nào đang gây chậm ở bước nào? |
| **Self-service completion** | Tỷ lệ hoàn tất không cần operator thao tác thay trong phạm vi tự phục vụ | Nền tảng giảm phụ thuộc thủ công chứ? |
| **Path fit mismatch** | Trường hợp phải đổi path hoặc dùng workaround vì kiến trúc sai | Catalog/fit check có đang tư vấn đúng không? |
| **Off-ramp rate by reason** | Nhu cầu không được path hiện có đáp ứng | Cần capability mới hay cải thiện tài liệu? |
| **Support load by combination** | Ticket/sự cố theo path/runtime/version/profile | Stack nào quá khó duy trì? |
| **Policy conformance** | Tỷ lệ yêu cầu/workload đạt baseline và thời gian sửa drift | Đa dạng công nghệ có giữ an toàn không? |
| **Upgrade lag** | Khoảng cách giữa version được hỗ trợ và version dùng thật | Nợ migration ở đâu? |
| **Operational usability** | Tìm log, deployment, runbook, owner và recovery được không? | Contract quan sát có hoạt động mọi path không? |
| **Developer satisfaction** | Phỏng vấn/khảo sát theo job và trải nghiệm cụ thể | Người dùng có hiểu lựa chọn và tradeoff? |
| **Total support cost** | Chi phí bảo trì runtime/template/test/docs/on-call | Độ đa dạng có đáng giá không? |

Các chỉ số cần **phân nhóm theo workload và độ quan trọng**. HTTP API không nên bị so trực tiếp với job đối soát theo thời gian hoàn tất nếu DoD khác nhau.

### 14.2. Ví dụ đọc số liệu đúng

Giả sử có 100 yêu cầu hợp lệ:

- 45 HTTP API, 35 queue worker và 20 scheduled job.
- Một template HTTP “vạn năng” tạo thành công repo cho cả 100.
- Chỉ 40 API, 18 worker và 7 job hoàn tất được DoD thực tế sau khi team tự sửa nhiều thứ.

Nếu chỉ đo **repository created**, số liệu đẹp **100%**. Nếu đo **outcome**, ta có:

| Nhóm | Đạt DoD | Tổng yêu cầu | Completion rate |
|---|---:|---:|---:|
| HTTP API | 40 | 45 | 88,9% |
| Queue worker | 18 | 35 | 51,4% |
| Scheduled job | 7 | 20 | 35,0% |
| **Tổng** | **65** | **100** | **65,0%** |

Đây là **dữ liệu giả định**. Nó gợi ý rằng một template chung phù hợp API nhưng có thể đang ép worker và batch vào những vòng sửa tay. Chưa thể kết luận nguyên nhân chỉ từ bảng; cần đối chiếu ticket, telemetry và quan sát task để biết đúng là kiến trúc không phù hợp hay vấn đề khác như tài liệu/permissions.

Nếu tách worker/batch path giúp completion tăng nhưng chi phí nền tảng cũng tăng, product owner cần so **giá trị gia tăng và total cost of ownership**, không chỉ chăm chăm số path.

### 14.3. Tránh biến “đa dạng công nghệ” thành KPI

Số lượng ngôn ngữ được hỗ trợ tăng từ 3 lên 8 không nhất thiết tốt hơn. Nếu năm ngôn ngữ mới ít người dùng, khó patch và thiếu on-call, nền tảng đang nhận nợ hỗ trợ. Cũng không nên đặt mục tiêu “giảm xuống 1 runtime” nếu nó không đáp ứng nhu cầu thực.

**North-star hợp lý hơn:** tỷ lệ những nhu cầu thuộc phạm vi được phục vụ bằng path phù hợp, hoàn thành DoD với guardrails đạt và nỗ lực hỗ trợ chấp nhận được.

## 15. Governance: giữ định hướng mà không thành “hội đồng cấm đoán”

### 15.1. Phân quyền quyết định rõ ràng

| Quyết định | Owner chính | Vai trò hỗ trợ |
|---|---|---|
| Chính sách bảo mật/data/identity bắt buộc | Chủ sở hữu policy được ủy quyền | Platform, application teams |
| Danh mục golden path và support status | Platform product owner | Architecture/DevEx, vận hành |
| Runtime/profile nào có trong support matrix | Capability/runtime owner | Security, SRE, service teams |
| Kiến trúc nghiệp vụ và domain boundary | Application/service owner | Architecture review khi rủi ro lớn |
| Cấu hình vượt path nhưng không trái policy | Team đề xuất và owner phê duyệt theo scope | Platform, risk/ops |
| Off-ramp có điều kiện | Chủ sở hữu quy trình phê duyệt, theo rủi ro | Platform và app owner |
| Migration/deprecation | Golden path owner cùng owner các dịch vụ chịu ảnh hưởng | Runtime, support, security |

Kiến trúc là trách nhiệm phối hợp. Đội nền tảng có thể phản đối một lựa chọn vì **không đáp ứng cam kết hỗ trợ** hoặc vi phạm policy, nhưng không nên đưa ra quy tắc “mọi đội phải dùng microservice/framework X” mà không có bằng chứng về giá trị và giới hạn.

### 15.2. Danh mục quyết định công nghệ

Một technology catalog hoặc technology radar nội bộ có thể phân loại công nghệ theo mức độ đánh giá như **adopt, trial, assess, hold** (tên nhãn do tổ chức quy định). Tuy nhiên, **đánh giá tốt một công nghệ không đồng nghĩa có golden path GA**.

Ví dụ một framework được khuyến khích nghiên cứu có thể chưa có template, kiểm thử, patch lifecycle và support contract. Portal cần tránh trộn **“đáng thử nghiệm”** với **“được platform hỗ trợ vận hành production”**.

### 15.3. Vòng phản hồi sản phẩm

Một nhịp review hiệu quả:

1. Thu bằng chứng nhu cầu, adoption, failure, off-ramp, ticket và DX.
2. Xác định chỗ nào do path không phù hợp, chỗ nào chỉ thiếu tài liệu.
3. Thiết kế profile, extension, capability hoặc path mới với **non-goals** rõ.
4. Chạy thử bằng reference service và negative tests.
5. Công bố support matrix, version, docs, telemetry và owner.
6. Chuyển dần nhu cầu hợp lệ sang path hỗ trợ; không chuyển ép các ứng dụng chưa tương thích.
7. Theo dõi kết quả, sunset lựa chọn ít giá trị theo vòng đời có thông báo.

**Chuẩn hóa là công việc tiến hóa**, không phải một đợt lựa chọn công nghệ cố định cho mọi năm.

## 16. Những sai lầm thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Mọi thứ phải là microservice | Overhead triển khai, mạng và vận hành tăng | Cho phép modular monolith khi phù hợp |
| Mọi workload phải là HTTP server | Worker/batch có health và scaling giả | Path riêng theo kích hoạt và DoD |
| Một ngôn ngữ/framework cho tất cả | Không tối ưu workload đặc thù, xuất hiện workaround | Danh mục runtime theo path/support matrix |
| Mở mọi công nghệ ngay | Không đủ nguồn lực test/patch/incident | Tập lựa chọn được hỗ trợ có chủ đích |
| Chọn công nghệ từ sở thích trước job | Lệch bài toán, tăng chi phí migration | Fit check, ADR và benchmark khi cần |
| Bắt developer viết raw infrastructure config | Tăng ma sát, dễ vi phạm chính sách | Self-service API theo ý định và capability references |
| “Dùng chung” nghĩa là copy template mọi nơi | Trùng lặp, drift, khó nâng | Shared capabilities và versioned contracts |
| API schema chung có quá nhiều trường optional | Tổ hợp vô nghĩa, validation yếu | Metadata chung + typed workload contracts |
| Đánh dấu READY khi tài nguyên được tạo | Developer không biết ứng dụng có chạy đúng không | DoD theo API/worker/batch/stream |
| Chỉ áp guardrail ở portal | CLI và pipeline tùy biến có thể lách | Policy ở API, provisioning, CI/runtime |
| Tùy biến được hỗ trợ mà không có version | Thay đổi làm gãy adapter/plugin | Compatibility matrix và lifecycle |
| Tự chọn database cho mọi domain | Query/transaction sai hoặc chi phí cao | Phân loại data access và managed capability |
| Xem unsupported như bị cấm | Ngăn workload hợp lệ | Off-ramp có owner, policy và support boundary |
| Cho quyền admin làm đường thoát | Bỏ kiểm soát, khó truy vết | Ranh giới quyền và review theo rủi ro |
| Đo số repo thay vì outcome | KPI xanh, người dùng vẫn mắc kẹt | Task completion/TTFHD/operability theo path |
| Không lưu owner/runbook cho app ngoài chuẩn | Sự cố production không ai tiếp nhận | Catalog metadata và support contract tối thiểu |

## 17. Checklist thiết kế danh mục golden path không áp đặt một kiến trúc

### Khám phá nhu cầu

- [ ] Đã định nghĩa các nhóm job-to-be-done và loại workload thực tế.
- [ ] Có dữ liệu từ developer, sự cố, ticket hoặc những yêu cầu lặp lại.
- [ ] Mỗi path nêu rõ scope và non-goals, không quảng bá là dùng cho mọi ứng dụng.
- [ ] Portal có hướng dẫn chọn path theo nhu cầu thay vì tên công nghệ.
- [ ] Có alternative path và cách xử lý nhu cầu ngoài phạm vi.

### Hợp đồng và khả năng hỗ trợ

- [ ] Invariant về service ID, owner, identity, security, artifact, telemetry và lifecycle được công bố.
- [ ] Có shared capabilities để tránh nhân bản nền tảng không cần thiết.
- [ ] Workload spec có schema đúng loại, không có trường vô nghĩa.
- [ ] Có resolved configuration/preview và giải thích policy.
- [ ] Mỗi runtime/profile được hỗ trợ có test, owner, quickstart, support window.
- [ ] Có thể phân biệt supported, conditional, preview, unsupported và prohibited.
- [ ] Có extension points/off-ramp với phạm vi và trách nhiệm rõ.
- [ ] Sử dụng CI/CD, provisioning và policy enforcement phù hợp kiến trúc thực.

### Kiểm chứng và vận hành

- [ ] DoD theo workload có kết quả thật: HTTP smoke, message, job completion hoặc checkpoint.
- [ ] Có reference service chạy end-to-end cho các path được hỗ trợ.
- [ ] Có negative tests về quyền, quota, secret, error/recovery phù hợp.
- [ ] Logs/metrics/traces và deployment events gắn metadata catalog nhất quán.
- [ ] Có runbook, escalation và ranh giới hỗ trợ theo capability/path.
- [ ] Có kế hoạch version, deprecation, migration và điều kiện retire.
- [ ] Đo task completion, self-service, fit mismatch, support load và chi phí duy trì.
- [ ] Mọi quyết định mở rộng danh mục path có bằng chứng và owner.

## 18. Bài tập thực hành

### Bài tập A — Chọn path thay vì ép một framework

Một tổ chức đã có template Java HTTP API và muốn đưa mọi ứng dụng lên template đó. Có bốn yêu cầu mới:

1. API tra cứu sản phẩm với latency thấp, chủ yếu truy vấn dữ liệu.
2. Worker xử lý ảnh theo queue, có tác vụ kéo dài và cần giới hạn concurrency.
3. Job xuất báo cáo tài chính chạy lúc 02:00 và cần kiểm tra output/khả năng rerun.
4. Stream processor tổng hợp sự kiện theo cửa sổ thời gian, cần checkpoint có trạng thái.

Hãy chọn path hoặc off-ramp phù hợp cho từng yêu cầu, giải thích **vì sao không nên ép cùng một HTTP service**, nêu DoD, tín hiệu quan sát, chiến lược phục hồi và policy tối thiểu.

**Tiêu chí đạt:** phân loại theo workload/semantics, chỉ rõ điều gì dùng chung của IDP và điều gì khác nhau.

### Bài tập B — Thiết kế hợp đồng cho hai runtime của HTTP API

Đội nền tảng muốn hỗ trợ **Java LTS** và **Node.js LTS** cho HTTP API golden path. Hãy lập:

- Common envelope gồm service ID, owner, môi trường, classification, artifact và telemetry.
- Hai runtime profiles có version và build/test contract riêng.
- Một policy giống nhau về secret/identity/exposure nhưng cách kiểm chứng phù hợp với từng runtime.
- Reference-service end-to-end test cho Java và Node.js.
- Support matrix, owner, quy tắc ngừng hỗ trợ và migration guide.
- Phương án xử lý khi Java runtime cần native library trong khi Node.js không cần.

Không được chỉ trả lời “cài cùng một Dockerfile” hoặc “dùng một CI job cho cả hai”. Phải chỉ ra **đầu ra nhất quán và chi tiết triển khai khác nhau**.

### Bài tập C — Quyết định modular monolith hay microservices

Một nhóm gồm sáu developer xây một ứng dụng quản lý đơn hàng, kho và giá. Domain boundaries thay đổi thường xuyên, các nghiệp vụ có giao dịch chặt, lưu lượng chưa cao. Ban quản lý yêu cầu “mọi module phải là một microservice vì công ty có IDP”.

Hãy viết một ADR gồm:

1. Nhu cầu thực, ràng buộc và tiêu chí đánh giá.
2. Hai hoặc ba phương án kiến trúc khả thi.
3. Đánh đổi của modular monolith và microservices về giao dịch, scaling, release và on-call.
4. Cách dùng golden path và guardrails của IDP cho phương án được chọn.
5. Những tín hiệu tương lai có thể khiến quyết định cần xem lại.

**Không cần mặc định modular monolith luôn thắng.** Cần lập luận từ bối cảnh, kiểm chứng được và có đường thay đổi nếu điều kiện thực sự đổi.

### Bài tập D — Tìm vấn đề trong KPI

Một đội platform báo “100 dịch vụ tạo từ template HTTP chung; tỷ lệ scaffold thành công 100%”. Điều tra phát hiện chỉ 65 dịch vụ đạt DoD theo nhu cầu (API, worker, batch).

Hãy:

- Phân biệt output và outcome trong báo cáo.
- Tính tỷ lệ hoàn tất chung và theo loại workload từ bảng ví dụ ở mục 14.
- Đề xuất sự kiện nào cần đo để phân biệt “tạo repo” với “first useful result”.
- Viết một giả thuyết có thể kiểm chứng về việc bổ sung worker/batch path.
- Nêu guardrails và phương án so sánh trước/sau không gây nhầm lẫn bởi cơ cấu workload.
- Đề xuất cách đánh giá chi phí bảo trì hai path mới trước khi triển khai rộng.

### Câu hỏi tự kiểm tra

1. Tại sao golden path là **đường được hỗ trợ cho một use case** chứ không phải kiến trúc bắt buộc cho mọi ứng dụng?
2. Phân biệt tiêu chuẩn **identity/ownership** với quyết định **microservice hay monolith**.
3. Vì sao worker không nên chỉ dùng HTTP readiness để xác nhận hoàn tất?
4. Một platform API theo ý định khác với việc cho developer sửa trực tiếp tài nguyên Kubernetes ở điểm nào?
5. Khi nào profile nên nằm trong path hiện có, khi nào cần path mới?
6. Vì sao một database capability không đồng nghĩa lựa chọn một database duy nhất cho toàn công ty?
7. Những rủi ro nào tăng khi mở thêm runtime/framework vào support matrix?
8. Làm sao một app ngoài golden path vẫn hiển thị trong catalog và tuân thủ guardrails?
9. Việc có nhiều template chứng minh nền tảng đã tạo giá trị cho người dùng chưa?
10. Khi nào microservice có ích, và khi nào modular monolith là lựa chọn hợp lý hơn?
11. Làm sao giữ policy chung trên các hệ chạy có cách enforcement khác nhau?
12. Khi nhu cầu mới lặp lại ở nhiều team, dữ liệu nào giúp quyết định phát triển managed capability?

**Tiêu chí hoàn thành:** câu trả lời phải gắn **bài toán thực → architecture choice → supported path → platform invariants → DoD có bằng chứng → trách nhiệm hỗ trợ và vòng đời**.

## Kết luận

**Tránh buộc mọi ứng dụng dùng chung một kiến trúc hoặc công nghệ** không có nghĩa bỏ chuẩn. Đó là cách **chuẩn hóa ở đúng lớp**. Internal Developer Platform nên chuẩn hóa service identity, ownership, quyền, artifact, chính sách bảo vệ, observability, support và đường tự phục vụ; đồng thời cung cấp **những golden path khác nhau theo workload và ngữ nghĩa vận hành thực tế**.

Một HTTP API, queue worker, scheduled batch hay stream processor có thể sử dụng cùng service catalog và shared capabilities, nhưng cần các hợp đồng health, scaling, dữ liệu và recovery khác nhau. Danh mục path phải được quản lý như sản phẩm có owner, version, tài liệu, kiểm thử và dữ liệu trải nghiệm. Lựa chọn có chủ đích, support boundary rõ và cơ chế off-ramp giúp tổ chức **giữ tính nhất quán mà không hy sinh sự phù hợp, an toàn và khả năng phát triển lâu dài**.


