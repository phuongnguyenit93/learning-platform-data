# Chọn xử lý đồng bộ, công việc bất đồng bộ hoặc vòng lặp đối soát

## 1. Vì sao IDP cần nhiều mô hình thực thi?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai ứng dụng qua những **lộ trình chuẩn (golden paths)**. Trên giao diện, người dùng đều nhìn thấy các thao tác quen thuộc như **Xem**, **Tạo**, **Cập nhật** và **Xóa**. Nhưng các yêu cầu này có đặc tính rất khác nhau: tìm một template có thể hoàn tất trong một request; tạo database mất nhiều phút và có thể đợi phê duyệt; giữ một deployment luôn có ba replica là trách nhiệm kéo dài suốt vòng đời ứng dụng.

Vì vậy, trong chương **Kiến trúc** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, cần chọn đúng cơ chế điều khiển:

1. **Xử lý đồng bộ (synchronous processing)**: client gọi API và nhận kết quả cuối của thao tác ngắn trong cùng request/response.
2. **Công việc bất đồng bộ (asynchronous job hoặc workflow)**: API ghi nhận yêu cầu, trả mã operation; worker tiếp tục các bước sau đó và báo kết quả của **một lần thực thi**.
3. **Vòng lặp đối soát (reconciliation loop)**: controller quan sát và đưa tài nguyên về **trạng thái mong muốn (desired state)** khi có thay đổi hoặc sai lệch trong suốt vòng đời của đối tượng.

Ba mô hình **có thể phối hợp trong một golden path**. Ví dụ API đồng bộ xác thực và ghi operation, workflow bất đồng bộ tạo repository và cấp database, GitOps/Kubernetes controller đối soát Deployment. Chọn mô hình đúng giúp self-service API phản hồi rõ ràng, có thể phục hồi sau lỗi, tuân thủ chính sách bảo vệ và đo trải nghiệm nhà phát triển một cách thực chất.

**Nguyên tắc trung tâm:** phải biết kết quả cuối mà nền tảng đang hứa với developer là gì. **Đã nhận yêu cầu**, **đã gửi lệnh tạo**, **đã có tài nguyên** và **đã xác minh tài nguyên Ready** là bốn mức khác nhau.

## 2. Ba mô hình trả lời ba câu hỏi

- **Đồng bộ:** “Tôi có thể thực hiện và trả kết quả ngay trong giới hạn request không?”
- **Bất đồng bộ:** “Tôi cần hoàn tất những bước nào của lần yêu cầu này, kể cả khi client rời đi hoặc worker restart?”
- **Đối soát:** “Tại thời điểm hiện tại, trạng thái tài nguyên đã khớp với trạng thái mong muốn chưa, và cần làm gì để đưa về đúng?”

| Khía cạnh | Đồng bộ | Công việc bất đồng bộ | Vòng lặp đối soát |
| --- | --- | --- | --- |
| Đơn vị xử lý | HTTP/gRPC request | Job hoặc operation ID | Resource ID cùng desired specification |
| Thời gian | Bounded theo timeout của client/API | Từ giây đến giờ, có thể đợi bên ngoài | Lặp theo sự kiện/lịch suốt vòng đời resource |
| Kết quả trực tiếp | Response đã hoàn thành hoặc lỗi | Acknowledgment + status URL | Spec đã được ghi; trạng thái thực hội tụ dần |
| Trạng thái quan trọng | Request/result, transaction | Step, attempt, checkpoint, terminal status | Desired revision, observed revision, conditions |
| Retry | Client hoặc API có giới hạn | Worker retry từng bước theo policy | Requeue, backoff khi drift/lỗi |
| Rủi ro chính | Timeout và side effect không rõ | Mất message, xử lý trùng, partial failure | Không hội tụ, thrashing, nhiều controller tranh quyền |
| Phép đo | Request latency và error rate | Completion rate, queue lag, time-to-ready | Reconciliation lag, drift age, condition health |
| Tình huống phù hợp | Tìm catalog, validate schema, cập nhật một bản ghi đơn giản | Tạo repository + DB + pipeline, chờ approval, deploy | Duy trì replica, GitOps state, chính sách cấu hình dài hạn |

Đây là **ranh giới trách nhiệm logic**, không bắt buộc ba công nghệ hay ba microservice riêng. Một hệ IDP nhỏ có thể dùng API, database và worker chung nhưng vẫn thiết kế ba hợp đồng khác nhau.

## 3. Cây quyết định: khi nào chọn mô hình nào?

Hãy bắt đầu từ **ngữ nghĩa của công việc**, không bắt đầu bằng việc “có sử dụng queue hay Kubernetes không”.

~~~mermaid
flowchart TD
    Start["Một action tự phục vụ"] --> State{"Cần liên tục giữ actual state khớp desired state?"}
    State -->|"Có"| Reconcile["Dùng reconciliation loop"]
    State -->|"Không"| Short{"Thao tác ngắn, bounded và trả kết quả cuối trong một request?"}
    Short -->|"Có"| Sync["Dùng xử lý đồng bộ"]
    Short -->|"Không"| Async["Dùng async job/workflow"]
    Reconcile --> Provision{"Tạo ban đầu gồm nhiều bước hoặc approval?"}
    Provision -->|"Có"| Hybrid["Kết hợp async workflow + controller"]
    Provision -->|"Không"| Declarative["Ghi desired spec, controller tự hội tụ"]
    Async --> Long{"Sau khi hoàn tất vẫn cần quản lý drift?"}
    Long -->|"Có"| Hybrid
    Long -->|"Không"| Terminal["Kết thúc operation và lưu kết quả"]
~~~

### Những câu hỏi cần hỏi trước khi quyết định

1. **Kết quả cần duy trì đến khi nào?** Một lần kiểm tra schema là tức thời; một môi trường staging cần được duy trì liên tục.
2. **Có bao nhiêu hệ thống cùng tham gia?** Git, cloud, database và Kubernetes không chung transaction.
3. **Side effect có thể xảy ra sau timeout không?** Cloud API có thể đã nhận lệnh tạo DB dù client không nhận response.
4. **Người dùng có cần tiến độ từng bước không?** Tạo service có approval, provisioning và smoke test cần operation status.
5. **Có thể phát sinh drift sau khi hoàn tất không?** Pod chết, cấu hình bị sửa thủ công, certificate cần gia hạn.
6. **Ai tiếp tục công việc khi client đóng trình duyệt?** Worker hoặc controller phải dựa trên dữ liệu đã lưu bền vững.
7. **Lỗi có thể tự khắc phục hay cần can thiệp thủ công?** Không phải mọi lỗi policy hoặc xóa dữ liệu đều có thể retry tự động.

**Quy tắc thực dụng:** đồng bộ cho **kết quả ngắn và chắc**, bất đồng bộ cho **quy trình dài có điểm kết thúc**, đối soát cho **trạng thái mong muốn phải được duy trì**. Kết hợp khi một action có cả quy trình tạo ban đầu và trách nhiệm duy trì dài hạn.

## 4. Xử lý đồng bộ: hợp đồng request/response

### 4.1. Trường hợp thích hợp

Một action đồng bộ nên hoàn tất trong thời hạn timeout hợp lý của API và trả **kết quả cuối cùng thực sự có ý nghĩa**. Ví dụ:

- Tìm danh sách service theo owner trong **service catalog**.
- Đọc template, phiên bản, input schema và profile tài nguyên được phép.
- Kiểm tra hợp lệ của tên, environment và tham số trong biểu mẫu.
- Đánh giá quyền hoặc policy preflight khi nguồn dữ liệu sẵn sàng.
- Tạo bản ghi nháp trong một database nội bộ, khi mục tiêu chỉ là **tạo bản ghi nháp**.
- Cập nhật metadata nhỏ bằng một transaction có kiểm soát và trả revision mới.

Ví dụ một API tìm template:

~~~http
GET /v1/templates?environment=staging HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "id": "http-api",
      "version": "2.3.0",
      "description": "Tạo HTTP API theo chuẩn nền tảng"
    }
  ]
}
~~~

Ở đây **200 OK** hợp lý vì kết quả cần trả là **danh sách metadata tại thời điểm đọc**. Nếu API chỉ khởi tạo quá trình tạo database thì trả 200 cùng nhãn “database đã Ready” sẽ sai hợp đồng.

### 4.2. Ưu điểm và giới hạn

**Ưu điểm:** đơn giản với người gọi, ít thành phần hạ tầng, dễ hiểu lỗi, dễ đặt latency SLO và dễ tích hợp vào portal/CLI. Nếu toàn bộ thao tác nằm trong một database transaction, ranh giới commit/rollback khá rõ.

**Giới hạn:**

- API gateway, browser, CLI và load balancer có timeout; một request không thể chờ vô hạn.
- Tác động đến cloud/Git ngoài transaction DB không thể rollback nguyên tử theo cùng cách.
- Mất response sau khi provider đã xử lý khiến client không biết side effect có xảy ra chưa.
- Request dài chiếm tài nguyên kết nối, worker và tăng tail latency cho hệ thống.
- Khó theo dõi tiến độ và tiếp tục sau restart nếu handler chỉ giữ state trong bộ nhớ.

Vì vậy không chọn đồng bộ chỉ dựa vào **thời gian trung bình trong môi trường thử nghiệm**. Cần xét p95/p99, rate limit, lỗi mạng, sự thay đổi của provider và tác động của retry.

### 4.3. Đồng bộ vẫn cần idempotency và concurrency control

Ngay cả một API tạo bản ghi ngắn cũng có thể nhận request lặp khi client mất kết nối. Hãy dùng ID duy nhất, khóa idempotency có scope, version/ETag hoặc optimistic concurrency theo trường hợp.

Một hợp đồng đồng bộ tốt cần nói rõ:

1. Điều kiện nào xác nhận action đã **hoàn tất**?
2. Mã lỗi/timeout nào có thể retry an toàn?
3. Nếu client retry, hệ thống phân biệt yêu cầu cũ với yêu cầu mới bằng gì?
4. Nếu hai người cùng sửa đối tượng, quy tắc ưu tiên và chống ghi đè là gì?
5. Quyền đọc và chỉnh sửa có được kiểm tra độc lập với frontend không?

**Lưu ý:** phương thức HTTP không quyết định mô hình xử lý. POST có thể hoàn tất đồng bộ hoặc chỉ nhận công việc bất đồng bộ; điều quan trọng là semantics và response được công bố.

## 5. Công việc bất đồng bộ: tiếp nhận sớm, xử lý bền vững

### 5.1. Tình huống mẫu: tạo service cùng database và pipeline

Giả sử nhóm **commerce** muốn tạo **orders-api** trên staging từ template **http-api**, gồm repository, CI pipeline, namespace Kubernetes và PostgreSQL nhỏ. Nhiều bước cần gọi provider bên ngoài, có thể chậm hoặc có trạng thái pending. Nên tạo một **operation** có ID, trạng thái và lịch sử.

Luồng đề xuất:

1. API xác thực **caller identity** và owner team.
2. Validate template version, environment, resource profile và policy/quota.
3. Ghi **operation + payload/desired spec + idempotency key** vào storage bền vững.
4. Phát công việc bằng queue/outbox.
5. Trả **202 Accepted**, operation ID và URL đọc trạng thái.
6. Workflow chạy các bước theo thứ tự phụ thuộc, lưu checkpoint và external resource IDs.
7. Provider hoặc observer xác minh readiness; workflow kết thúc thành công hoặc lỗi có cấu trúc.

Một request minh họa:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <developer-token>
Idempotency-Key: commerce-orders-api-staging-v1
Content-Type: application/json

{
  "serviceName": "orders-api",
  "ownerTeam": "commerce",
  "templateId": "http-api",
  "templateVersion": "2.3.0",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-73b4
Content-Type: application/json

{
  "operationId": "op-73b4",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-73b4"
}
~~~

Đây là hợp đồng **giả định để học thiết kế**, không phải endpoint mặc định của một sản phẩm. **202 Accepted chỉ xác nhận yêu cầu đã được ghi nhận để xử lý**, không chứng minh repository hay database đã sẵn sàng.

### 5.2. Kiến trúc bất đồng bộ

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant DB as Operation DB + outbox
    participant Queue as Durable queue
    participant WF as Workflow worker
    participant Provider as Git / Cloud / Kubernetes

    Dev->>API: POST /services + Idempotency-Key
    API->>API: AuthN/AuthZ, validation, policy
    API->>DB: Commit operation PENDING + outbox
    API-->>Dev: 202 + operationId
    DB-->>Queue: Dispatcher gửi event bền vững
    Queue->>WF: Deliver operation
    WF->>DB: Claim operation RUNNING
    WF->>Provider: Ensure theo logical resource ID
    Provider-->>WF: Resource handle / pending / error
    WF->>DB: Lưu checkpoint + external ID
    WF->>Provider: Observe và tiếp tục các bước
    Provider-->>WF: Verification result
    WF->>DB: SUCCEEDED hoặc FAILED
    Dev->>API: GET /operations/{id}
    API->>DB: Đọc progress và output an toàn
    DB-->>API: Operation state
    API-->>Dev: Status + links + error reason
~~~

Một vấn đề điển hình: API ghi operation vào database rồi chết trước khi gửi message. Nếu không có cơ chế phục hồi, user nhìn thấy operation nhưng job không bao giờ được thực thi. **Transactional outbox** hoặc cơ chế giao việc bền vững tương đương xử lý điểm rơi này.

Tuy nhiên, một event có thể đến **hơn một lần**. Outbox không bảo đảm mọi side effect chỉ thực thi đúng một lần; worker và provider adapter phải idempotent.

### 5.3. Operation lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> WAITING_APPROVAL
    WAITING_APPROVAL --> RUNNING: Approved
    WAITING_APPROVAL --> FAILED: Denied / expired
    RUNNING --> WAITING_EXTERNAL
    WAITING_EXTERNAL --> RUNNING: Event / retry
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> NEEDS_ATTENTION
    PENDING --> CANCELLED
    RUNNING --> CANCELLED: Safe cancellation
    SUCCEEDED --> [*]
    FAILED --> [*]
    NEEDS_ATTENTION --> [*]
    CANCELLED --> [*]
~~~

Đây là một state machine **minh họa**. Một số hệ thống để NEEDS_ATTENTION là trạng thái trung gian, một số cho phép resume sau khi đã sửa lỗi. **Hủy** không nhất thiết có nghĩa xóa tất cả tài nguyên: phải kiểm tra owner, side effect và chính sách bảo vệ dữ liệu.

| Trường operation | Vai trò |
| --- | --- |
| Operation ID, requester, team, action, target | Xác định ai yêu cầu điều gì |
| Template version, payload hash | Tái hiện golden path đã chọn |
| Status, step, attempt, deadline | Theo dõi tiến trình, giới hạn retry |
| Idempotency scope/key | Nhận diện request lặp |
| Checkpoint và result từng step | Khôi phục sau worker restart |
| Logical ID, external resource ID | Tránh tạo trùng và kiểm kê tài nguyên |
| Approval/policy version | Truy vết lý do được phép thực hiện |
| Error code, retryability, partial output | Hỗ trợ developer và platform team xử lý |
| Correlation ID, timestamps | Nối log API, queue, workflow và provider |

Không lưu access token, database password hay kubeconfig trong operation payload/log. Worker sử dụng identity và secret reference được cấp đúng quyền tại thời điểm thực thi.

### 5.4. Job đơn hay workflow nhiều bước?

**Job đơn** đủ cho thao tác hậu trường có một tác động chính, ví dụ render tài liệu hay chạy một bước kiểm tra có timeout rõ. **Workflow nhiều bước** hữu ích khi có phụ thuộc, approval, trạng thái chờ, compensation và các provider khác nhau.

| Công việc | Cơ chế điển hình | Điều cần kiểm tra |
| --- | --- | --- |
| Tạo repository từ template | Job hoặc workflow nhỏ | Repo owner, commit, không tạo trùng |
| Cấp PostgreSQL managed instance | Job async + observer | External ID, trạng thái available |
| Tạo service với Git, K8s, DB, CI | Workflow/DAG | Checkpoint từng bước, kết quả toàn chuỗi |
| Deploy production có approval | Workflow với WAITING_APPROVAL | Người duyệt, policy mới nhất, readiness |
| Chạy migration có nhiều checkpoint | Workflow có điều kiện và runbook | Trạng thái dữ liệu, giới hạn rollback |
| Gửi thông báo sau deploy | Job riêng với retry/deduplication | Không biến gửi thông báo thành tiêu chí Ready nếu không cần |

### 5.5. Khi nào job được coi là hoàn tất?

Một operation cần **completion contract**. Ví dụ tạo service có thể yêu cầu repository tồn tại và có đúng owner; tạo môi trường staging có thể phải đợi database Ready, Deployment Ready và smoke test vượt qua.

Một operation đã **SUCCEEDED** là **lịch sử lần tạo hoặc thay đổi đã hoàn thành**. Khi ứng dụng lỗi vào ngày hôm sau, operation hôm trước không tự động chuyển thành FAILED. Sức khỏe hiện tại của ứng dụng thuộc trạng thái quan sát và giám sát runtime.

## 6. Vòng lặp đối soát: duy trì desired state

### 6.1. Khác biệt về mục tiêu

**Reconciliation** là quá trình so sánh **desired state** với **observed state** rồi đưa ra các hành động cần thiết để chúng hội tụ. Mô hình này thích hợp khi resource có vòng đời lâu dài và có thể thay đổi bởi hệ thống khác hoặc vì sự cố.

Ví dụ service **orders-api** cần ba replica với image version **v1.4.2**. Khi pod hỏng, controller Kubernetes cố đưa số replica về ba. Nếu manifest GitOps khai báo v1.4.2 nhưng có người sửa thủ công thành v1.4.1, controller GitOps có thể phát hiện drift và áp lại phiên bản khai báo theo quy tắc quản lý.

### 6.2. Năm khối logic của controller

1. **Desired state:** spec trong Git, Kubernetes hoặc kho cấu hình được công nhận là nguồn sự thật.
2. **Observe:** đọc đối tượng và các condition thực tế từ Kubernetes/cloud/provider.
3. **Compare:** phát hiện chênh lệch trên các thuộc tính thuộc quyền sở hữu của controller.
4. **Act:** thực hiện create/update/delete khi được policy cho phép.
5. **Report/requeue:** cập nhật status và lên lịch quan sát lại bằng event hoặc backoff.

~~~mermaid
flowchart LR
    Spec["Desired spec + revision"] --> Compare{"Desired và observed khớp?"}
    Target["Resource thực tế"] --> Observe["Observe provider state"]
    Observe --> Compare
    Compare -->|"Có"| Ready["Ready + observed revision"]
    Compare -->|"Chưa"| Policy["Ownership + policy gate"]
    Policy --> Apply["Ensure qua provider"]
    Apply --> Wait["Backoff / wait for event"]
    Wait --> Target
    Compare -->|"Không thể sửa tự động"| Degraded["Degraded + alert / runbook"]
    Ready -. "Event / periodic resync" .-> Observe
    Degraded -. "Change event / bounded retry" .-> Observe
~~~

Controller không nên polling liên tục không nghỉ. Cần có rate limit, retry/backoff, jitter và cơ chế nhận event hoặc resync để giảm tải cho provider.

### 6.3. Desired generation và observed generation

Ví dụ object khai báo **mang tính khái niệm**, không phải CRD có sẵn:

~~~yaml
apiVersion: idp.example.internal/v1
kind: ServiceEnvironment
metadata:
  name: orders-api-staging
  generation: 7
spec:
  serviceId: commerce/orders-api
  environment: staging
  runtime:
    image: registry.example.internal/orders-api:v1.4.2
    replicas: 3
  database:
    profile: postgres-small
status:
  observedGeneration: 6
  conditions:
    - type: Ready
      status: "False"
      reason: WaitingForDeployment
  lastObservedAt: "2026-12-01T03:15:00Z"
~~~

Giá trị **generation=7** nghĩa spec đã thay đổi, còn **observedGeneration=6** cho biết controller chưa xác nhận phiên bản mới nhất. Không nên chỉ nhìn cờ Ready mà bỏ qua revision. Khi observedGeneration bắt kịp generation và các conditions bắt buộc đạt, UI mới có bằng chứng rằng phiên bản mong muốn đã được thực thi.

Trong hệ thống khác có thể dùng commit SHA, ETag hoặc spec revision thay cho Kubernetes generation. Điểm cốt lõi là luôn biết **trạng thái Ready tương ứng phiên bản nào**.

### 6.4. Nguyên tắc thiết kế một reconciler

- **Idempotency:** chạy nhiều lần với cùng spec cho cùng kết quả logic, không tạo database mới ở mỗi vòng.
- **Level-based reconciliation:** controller dựng quyết định từ desired và observed, không phụ thuộc vào việc đã nhận đủ mọi event.
- **Ownership:** xác định chính xác thuộc tính/tài nguyên controller có quyền sửa, tránh hai controller ghi đè nhau.
- **Rate limit/backoff:** tránh bão request khi provider trả 429 hoặc 503.
- **Convergence conditions:** xác định “Ready” tương ứng revision nào, thuộc tính nào đã hội tụ.
- **Lifecycle:** xử lý deletion/TTL bằng finalizer hoặc cơ chế cleanup tương đương; không bỏ lại resource mồ côi.
- **Status update an toàn:** cập nhật condition không tạo vòng lặp vô hạn do tự kích hoạt reconcile.
- **Degraded/needs attention:** có tín hiệu khi không thể tự sửa hoặc lỗi cần con người can thiệp.

**Không tự động sửa bằng mọi giá.** Ví dụ database chứa dữ liệu không nên bị xóa rồi tạo lại chỉ để áp profile khác mà không có quy trình migration/backup/approval.

## 7. Workflow và reconciliation giống nhau ở đâu, khác nhau ở đâu?

Cả hai đều chạy sau khi HTTP request kết thúc, nhưng mục tiêu khác nhau.

| Câu hỏi | Async workflow | Reconciliation loop |
| --- | --- | --- |
| Đơn vị công việc | Operation ID | Resource ID + desired spec |
| Có kết thúc? | Thường có terminal status | Tiếp tục theo vòng đời resource |
| Kích hoạt | Một yêu cầu hoặc event cụ thể | Spec đổi, state đổi, lịch resync |
| Mục tiêu | Hoàn thành các bước của lần thay đổi | Giữ trạng thái thực khớp trạng thái mong muốn |
| Lỗi | Retry step theo deadline/budget hoặc fail | Retry/converge khi điều kiện đổi; alert nếu không thể sửa |
| Lịch sử | Attempt, step, audit, kết quả operation | Event/condition, observed revision, drift |
| Khi drift sau vài tuần | Operation cũ vẫn SUCCEEDED | Controller đối soát hoặc báo xung đột |
| Thường tích hợp | Template, approval, Git API, IaC, CI/CD | Kubernetes operator, GitOps, cloud controller |

Một workflow có thể gọi controller để đợi resource Ready. Sau khi workflow SUCCEEDED, controller tiếp tục đối soát resource. Ngược lại, controller có thể tạo một job ngắn để chạy migration nhưng vẫn giữ trách nhiệm theo dõi spec/status lâu dài.

Không nên để một job ở trạng thái RUNNING vĩnh viễn chỉ để “giữ số replica đúng”: nó sẽ làm mất ý nghĩa lịch sử hoàn tất. Cũng không nên đưa mọi bước approval qua email, tạo ticket và báo cáo kết quả vào một controller nếu controller đó không có mô hình workflow và trách nhiệm vận hành thích hợp.

## 8. Thiết kế kết hợp: một golden path từ API đến controller

Giả sử người dùng muốn tạo **orders-api staging**. Kiến trúc kết hợp:

1. API đồng bộ xác thực caller, kiểm tra ownership, template, policy và quota; ghi operation/desired spec bền vững.
2. Workflow bất đồng bộ tạo repository, pipeline, workload identity và yêu cầu hạ tầng.
3. Workflow ghi hoặc cập nhật cấu hình GitOps theo phiên bản bất biến.
4. GitOps/Kubernetes controller reconcile các đối tượng cluster.
5. Observer lấy conditions theo đúng desired revision.
6. Workflow xác minh điều kiện của golden path, ví dụ Deployment Ready và smoke test.
7. Operation chuyển SUCCEEDED, output hiển thị service catalog và resource links.
8. Controller tiếp tục giám sát drift sau khi operation kết thúc.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant DB as Operation + desired state
    participant WF as Workflow
    participant Git as Git / CI-CD
    participant CR as GitOps / K8s controller
    participant Target as Cloud / Kubernetes
    participant Obs as Observer

    Dev->>API: Tạo orders-api staging
    API->>API: AuthN/AuthZ/policy và validation
    API->>DB: Ghi operation + pinned template version
    API-->>Dev: 202 Accepted + operationId
    DB-->>WF: Durable trigger
    WF->>Git: Create repository + pipeline
    Git-->>WF: Repo ID + commit
    WF->>DB: Checkpoint
    WF->>Git: Submit desired GitOps revision
    Git-->>CR: Desired revision changed
    CR->>Target: Ensure namespace / deployment
    Target-->>CR: Actual conditions
    CR-->>Obs: Ready / Degraded / observed revision
    Obs-->>WF: Verified conditions
    WF->>DB: SUCCEEDED + links + audit
    Dev->>API: GET /operations/{id}
    API-->>Dev: Trạng thái và kết quả
    Note over CR,Target: Controller tiếp tục sau khi operation kết thúc
~~~

### Phân biệt đường quản lý và đường xử lý request khách hàng

Sau khi service chạy, một request nghiệp vụ đi từ load balancer/ingress tới workload và database. Nó **không cần gọi developer portal hoặc workflow engine của IDP** để xử lý mỗi giao dịch. Controller có thể tồn tại trên cùng cluster nhưng giữ vai trò điều khiển. Đặc biệt, SLO của API tự phục vụ, thời gian cấp phát và availability của ứng dụng phải được đo riêng.

## 9. Chọn mô hình theo từng action trong service catalog và self-service API

| Action | Cơ chế phù hợp | Điều cần chứng minh |
| --- | --- | --- |
| Liệt kê các service theo team | Đồng bộ | Đọc đúng quyền, catalog freshness được thể hiện |
| Xem chi tiết template/profile | Đồng bộ | Phiên bản template và policy đầu vào hợp lệ |
| Validate tên service trước khi tạo | Đồng bộ | Kết quả preflight, không coi là giữ trước tên |
| Tạo draft metadata trong một DB transaction | Đồng bộ | Bản ghi và version đã commit |
| Tạo Git repository và CI pipeline | Async nếu phụ thuộc provider/trạng thái chờ | Repo owner, commit, pipeline/config |
| Cấp managed PostgreSQL | Async + observe; reconcile nếu duy trì lâu dài | DB external ID, status available và access policy |
| Tạo staging namespace + quotas | Async hoặc desired spec + controller | Namespace UID, quota/RBAC đúng |
| Triển khai service lên Kubernetes | Async workflow + GitOps reconciliation | Commit, applied revision, Deployment Ready |
| Duy trì số replica | Reconciliation | Desired và observed replicas hội tụ |
| Đảm bảo TLS certificate được gia hạn | Reconciliation | Certificate validity và renewal condition |
| Production deploy có phê duyệt | Async workflow, kết hợp controller | Approval, policy, rollout, smoke test |
| Thu hồi preview environment theo TTL | Scheduler/controller + async cleanup khi nhiều bước | Không còn resource, quota được giải phóng đúng |
| Hiển thị operation status | Đồng bộ read API hoặc stream | Authorize read, trạng thái và lastUpdatedAt |
| Chạy một lần smoke test sau deploy | Job/step trong async workflow | Kết quả gắn đúng deployment revision |

Không bắt buộc **mọi** Git repository phải tạo bất đồng bộ. Nếu một provider có hợp đồng nhanh, bounded và trả kết quả cuối đáng tin, một endpoint đồng bộ có thể chấp nhận được. Nhưng phải cân nhắc timeout và khả năng lặp khi network lỗi.

## 10. Idempotency, retry và phục hồi: yêu cầu chung nhưng cách áp dụng khác nhau

### 10.1. Mất response không chứng minh chưa có tác động

Giả sử một HTTP request tạo database timeout. Có ba khả năng:

- Cloud chưa nhận lệnh.
- Cloud đã nhận nhưng vẫn đang tạo.
- Cloud đã tạo xong nhưng response bị mất.

Nếu client hoặc worker lập tức gửi create mới mà không kiểm tra, có thể tạo duplicate resource và tăng chi phí. Giải pháp cần **stable logical resource ID**, idempotency token của provider nếu có, external resource ID, tag ownership và bước **observe-before-create**.

### 10.2. Ba tầng idempotency

| Tầng | Tình huống lặp | Cách giảm tác động |
| --- | --- | --- |
| API | User double click, client retry sau timeout | Idempotency key scoped theo caller/action, payload hash |
| Workflow | Queue giao message trùng hoặc worker restart | Step ID, checkpoint, operation claim/lease |
| Provider/controller | Ensure được gọi nhiều lần hoặc reconciler chạy lại | Logical ID, external ID, so sánh desired/observed, provider idempotency |

Một đoạn pseudo-code minh họa:

~~~ts
type DatabaseSpec = {
  logicalId: string;
  ownerTeam: string;
  environment: string;
  profile: string;
};

async function ensureDatabase(spec: DatabaseSpec, operationId: string) {
  const binding = await bindingStore.find(spec.logicalId);
  if (binding?.externalId) {
    return provider.observe(binding.externalId);
  }

  const existing = await provider.findByLogicalIdAndOwner(
    spec.logicalId,
    spec.ownerTeam
  );
  if (existing) {
    await bindingStore.save(spec.logicalId, existing.id, operationId);
    return provider.observe(existing.id);
  }

  const requestToken = operationId + ":" + spec.logicalId;
  const result = await provider.ensure(spec, requestToken);
  await bindingStore.save(spec.logicalId, result.id, operationId);
  return provider.observe(result.id);
}
~~~

Đây là **pseudo-code để minh họa trách nhiệm**; không phải adapter production hoàn chỉnh. Riêng chuỗi *find rồi create* không nguyên tử khi hai worker chạy đồng thời. Cần khóa/lease/reservation hoặc idempotency primitive của provider để xử lý cạnh tranh. Nếu provider không hỗ trợ tra cứu tin cậy, hệ thống phải có cách đánh dấu trạng thái chưa rõ và can thiệp phù hợp.

### 10.3. Những điểm rơi và cách ứng phó

| Điểm lỗi | Tác động | Cơ chế phục hồi |
| --- | --- | --- |
| API ghi operation nhưng chưa publish queue | Job bị bỏ quên | Transactional outbox / durable handoff |
| Queue deliver hai lần | Chạy cùng step nhiều lần | Claim/lock + checkpoint + idempotency |
| Worker chết sau provider create | Không biết resource đã có chưa | Quan sát external/logical ID trước khi retry |
| Provider trả 429 | Retry dồn dập | Exponential backoff, jitter, concurrency limit |
| Controller bỏ lỡ sự kiện spec đổi | Drift kéo dài | Level-based reconcile và resync |
| Hai controller sửa cùng field | Trạng thái dao động | Field ownership và nguồn sự thật rõ |
| Quota thay đổi khi workflow đang chờ | Có thể vượt policy | Reservation nguyên tử và recheck |
| Catalog đồng bộ trễ | User không thấy resource vừa tạo | Phân biệt catalog projection với operation/observed |
| Cleanup không thành công | Resource mồ côi | Resource bindings, retry có giới hạn, alert/runbook |

### 10.4. Compensation khác với reconciliation

**Compensation** trong workflow là bù trừ khi một operation thất bại, chẳng hạn dọn namespace tạm đã tạo nhưng chưa được dùng. Nó không phải rollback ACID trên cloud/Git/Kubernetes và có thể không an toàn cho database chứa dữ liệu.

**Reconciliation** đưa tài nguyên hiện có về desired state. Nếu desired state vẫn yêu cầu resource tồn tại, controller không nên xóa resource chỉ vì workflow cũ FAILED. Nếu desired state quy định resource bị thu hồi, controller mới xử lý deletion theo ownership, retention và policy.

Việc xóa dữ liệu quan trọng cần quy trình phê duyệt, backup và kiểm soát riêng. Không được đồng nhất “retry mạnh hơn” với “tự sửa tốt hơn”.

## 11. API, status và trải nghiệm developer cần thống nhất

### 11.1. HTTP status mô tả điều gì?

- **200 OK / 201 Created**: action đồng bộ đã hoàn tất đúng hợp đồng của endpoint.
- **202 Accepted**: hệ thống đã nhận công việc bất đồng bộ để tiếp tục; trả operation ID.
- **4xx có cấu trúc**: input sai, không có quyền, conflict hoặc chính sách từ chối.
- **5xx và lỗi hệ thống phù hợp**: không thể đáp ứng/nhận yêu cầu đáng tin cậy.
- **Ghi desired spec thành công**: xác nhận revision đã được lưu, **không đồng nghĩa controller đã hội tụ**.

Ví dụ một status response:

~~~json
{
  "operationId": "op-73b4",
  "status": "WAITING_EXTERNAL",
  "target": "commerce/orders-api",
  "currentStep": "wait-deployment-ready",
  "desiredRevision": "git:abc123",
  "conditions": [
    {
      "type": "DatabaseReady",
      "status": "True"
    },
    {
      "type": "WorkloadReady",
      "status": "False",
      "reason": "AvailableReplicasBelowExpected"
    }
  ],
  "lastUpdatedAt": "2026-12-01T03:20:00Z"
}
~~~

Các ID và thời điểm chỉ minh họa. Client có thể polling có giới hạn, dùng SSE/WebSocket hoặc callback đã xác thực. Tất cả cách đọc trạng thái đều cần kiểm tra quyền, vì operation có thể chứa tên tài nguyên, external IDs và liên kết nội bộ nhạy cảm.

### 11.2. Trải nghiệm nên phản ánh đúng mô hình

| Trạng thái hiển thị | Thông tin giúp developer hành động |
| --- | --- |
| Đồng bộ hoàn tất | Kết quả cuối, version/link rõ |
| Operation được nhận | Operation ID và link theo dõi |
| Workflow đang chạy | Bước đang thực thi, tiến độ, partial outputs |
| Chờ approval | Người/nhóm có thẩm quyền, hạn và cách xử lý |
| Provider đang cấp phát | Resource reference an toàn, condition và thời điểm quan sát |
| Controller chưa hội tụ | Desired revision, observed revision và nguyên nhân |
| Operation FAILED | Step lỗi, retryability, tài nguyên còn lại và runbook |
| Resource Ready | Bằng chứng xác minh, URL, dashboard và hướng dẫn tiếp tục |

Không nên trả “Provision failed” chung chung khi có thể giải thích “Database staging chưa được tạo vì team đã hết quota; repository đã tạo; có thể xin tăng quota hoặc hủy theo policy”. Lỗi cần rõ nhưng không lộ secret hoặc cấu trúc IAM nhạy cảm.

## 12. Bảo mật, policy và ranh giới quyền trong ba mô hình

IDP là công cụ cấp tài nguyên, nên quyền của con người và workload phải được phân biệt:

1. **Developer identity:** đã xác minh qua identity provider, có team/role, được phép yêu cầu action nào.
2. **API/workflow/controller identity:** có quyền kỹ thuật giới hạn trên provider và resource scope để thực hiện hành động đã chấp thuận.
3. **Application runtime identity:** service có quyền truy cập data/secret cần thiết, không mặc nhiên được tạo cloud database hay sửa quota.

| Điểm đánh giá | Ví dụ guardrail |
| --- | --- |
| Đồng bộ ở API | Caller thuộc owner team, template/environment hợp lệ |
| Khi ghi operation | Quota còn đủ, reservation không bị race |
| Trước step async nhạy cảm | Approval production còn hiệu lực, quyền chưa bị thu hồi |
| Trước mỗi action reconciler | Resource do controller sở hữu, desired spec không vi phạm policy |
| Khi delete/cleanup | Retention, backup và quyền xóa được xác nhận |
| Khi trả output | Chỉ hiện dữ liệu/resource link mà caller được đọc |

Một permission được kiểm tra lúc bấm nút không có nghĩa tồn tại vô hạn. Workflow chờ phê duyệt nhiều giờ có thể phải **recheck quyền/quota/policy** trước khi hành động. Controller cũng cần ranh giới ownership rõ để tránh sửa resource của nhóm khác.

Audit nên nối được người yêu cầu, operation ID, approval/policy version, worker/controller identity, provider action, external resource ID và kết quả. Không lưu token người dùng dài hạn trong queue, không nhúng secret vào catalog hoặc operation log.

## 13. Vận hành và đo độ tin cậy theo từng mô hình

Nếu chỉ theo dõi HTTP 200 của portal, một queue stuck vẫn có thể kéo dài hàng giờ mà không bị phát hiện. Nếu chỉ nhìn operation SUCCEEDED, resource drift về sau cũng có thể bị bỏ lỡ.

| Mô hình | Chỉ số cần xem | Phản ánh vấn đề |
| --- | --- | --- |
| Đồng bộ | p50/p95/p99 latency, 4xx/5xx, timeout, request concurrency | API chậm hoặc không thể tiếp nhận |
| Async | Queue age, backlog, job duration, success/failure, retry count, stuck operations | Golden path khó hoàn tất, worker/provider lỗi |
| Reconciliation | Time-to-converge, observed revision lag, drift age, reconcile error, requeue rate | Desired state không được duy trì |
| Trải nghiệm developer | Submit-to-ready, time-to-first-deploy, số ticket hỗ trợ, abandoned actions | Self-service có giúp developer làm việc nhanh hơn? |
| Vòng đời | Cleanup delay, orphan resources, stale quota reservation | Phát sinh chi phí và trạng thái không được dọn |

Có thể đặt **ba SLO tách biệt**:

- **API acceptance SLO:** thời gian tiếp nhận/kiểm tra yêu cầu hợp lệ.
- **Provisioning SLO:** thời gian từ submit đến các điều kiện resource Ready đã cam kết.
- **Reconciliation SLO:** thời gian hội tụ desired/observed sau thay đổi hoặc drift.

Ví dụ “95% yêu cầu preview staging Ready dưới 10 phút” chỉ là **ví dụ cách viết SLO**, không phải chuẩn mặc định. Ngưỡng thực tế phải dựa trên dữ liệu, loại tài nguyên và cam kết trải nghiệm.

### Truy vết từ developer tới provider

Một operation nên mang **correlation ID**, liên kết với workflow step, resource logical ID, external ID, Git commit hoặc IaC run, conditions và runbook. Reconciler log thêm desired/observed revision, owner và lý do điều chỉnh.

Điều này giúp phân biệt:
- API gặp lỗi trước khi ghi operation;
- operation đã nhận nhưng queue không chạy;
- worker gọi cloud bị throttling;
- controller chưa hội tụ vì Deployment lỗi;
- ứng dụng đã Ready lúc tạo nhưng hiện suy giảm do runtime incident.

Mỗi nguyên nhân có người chịu trách nhiệm và phương án khắc phục khác nhau.

## 14. Sai lầm kiến trúc thường gặp

### 14.1. Chạy provisioning nhiều phút bên trong HTTP handler

Handler tạo repository, gọi IaC, chờ database rồi trả 200. Client timeout, developer bấm tạo lại, dễ phát sinh trùng. **Khắc phục:** operation bền vững, trả 202, worker có checkpoint và idempotent provider.

### 14.2. Đẩy mọi truy vấn ngắn lên queue

Tìm service hoặc kiểm tra template cũng phải polling. Hệ thống tăng độ trễ và UX phức tạp không cần thiết. **Khắc phục:** giữ đồng bộ những thao tác bounded và không cần quá trình nền.

### 14.3. Biến workflow thành một job không bao giờ kết thúc

Job “deploy” vẫn RUNNING nhiều tuần để theo dõi số replica. Lịch sử của lần deploy trở nên mơ hồ. **Khắc phục:** operation có terminal status, controller giữ desired state lâu dài.

### 14.4. Controller chỉ phụ thuộc vào event

Một event bị mất khiến resource không được sửa. **Khắc phục:** level-based reconciliation, resync hoặc cơ chế khôi phục tương đương.

### 14.5. Nhiều controller cùng sở hữu một field

GitOps muốn replicas=3 trong khi script khác luôn ghi 5. Hai hệ thống tranh chấp gây trạng thái dao động. **Khắc phục:** một nguồn sự thật, field ownership và quy trình thay đổi rõ.

### 14.6. Đồng nhất Accepted, Applied, Ready

Cloud API trả request ID hoặc GitOps Synced, portal báo ứng dụng sử dụng được trong khi pod CrashLoop. **Khắc phục:** completion contract dựa trên observed state và smoke test khi yêu cầu.

### 14.7. Retry vô hạn trước lỗi vĩnh viễn

Policy cấm xóa database nhưng controller vẫn gọi delete mỗi vài giây. **Khắc phục:** phân loại permanent/transient, backoff và chuyển cảnh báo hoặc chờ quyết định mới.

## 15. Bài tập thiết kế: preview environment cho pull request

**Bối cảnh:** IDP có golden path “Tạo preview environment” gồm namespace Kubernetes, database thử nghiệm, deployment, DNS/TLS, URL có thể truy cập. Mỗi team tối đa ba preview environment đang hoạt động; mọi môi trường tự hết hạn sau 72 giờ.

### Phân loại các thao tác

| Thao tác | Cơ chế gợi ý | Giải thích |
| --- | --- | --- |
| Tra template, repository và quyền team | Đồng bộ | Read/validation ngắn |
| Giữ slot quota và ghi operation | Transaction đồng bộ | Chống hai yêu cầu chiếm cùng suất |
| Cấp namespace/database/DNS | Async workflow | Nhiều hệ thống, chờ kết quả bất đồng bộ |
| Chờ URL Ready và smoke test | Async workflow/observer | Completion contract của hành động tạo |
| Giữ desired image và replica | Reconciliation | Runtime có thể drift |
| Tự thu hồi khi TTL hết | Scheduler/controller + async cleanup nếu phức tạp | Không phụ thuộc portal còn mở |
| Trả tiến độ trên portal | API đọc đồng bộ hoặc stream | Phản hồi state mới nhất được phép xem |

### Yêu cầu học viên thực hiện

1. Vẽ luồng **POST → 202 → operation store → workflow → controller → Ready → status API**.
2. Định nghĩa khóa **operation ID, preview ID, logical resource ID, external ID, desired revision**.
3. Thiết kế **quota reservation nguyên tử** khi hai developer cùng gửi yêu cầu ở suất cuối.
4. Xác định condition **NamespaceReady, DatabaseReady, DeploymentReady, TLSReady, SmokeTestPassed** và thời hạn mỗi bước.
5. Giải thích cách tránh tạo trùng database nếu provider timeout sau khi nhận lệnh tạo.
6. Phân biệt **cleanup do TTL hết** và **compensation khi tạo thất bại**.
7. Quyết định xử lý khi người dùng sửa replica thủ công khác với desired state.
8. Chọn chỉ số cho API, workflow, reconciliation và trải nghiệm developer.

### Hướng giải tham khảo

API xác thực caller và nguồn repository/PR, kiểm tra team ownership, giữ quota theo transaction và ghi operation/outbox. Workflow chạy từng bước bằng logical ID ổn định và ghi checkpoint/external resource ID. Một desired spec lưu owner, image, replica, network và TTL; controller áp và quan sát conditions. Workflow chờ đúng revision Ready rồi smoke test URL trước khi báo SUCCEEDED. Controller tiếp tục đối soát trong suốt vòng đời preview và xử lý sự kiện hết hạn. Cleanup worker có quyền giới hạn, tôn trọng owner/retention và chỉ giải phóng quota theo quy tắc đã xác minh. Cần đo submit-to-ready, success rate, convergence lag, cleanup delay và số trường hợp phải nhờ platform team.

## 16. Checklist quyết định trước khi triển khai

1. **Hợp đồng:** Action được coi là hoàn tất khi accepted, created, applied hay ready?
2. **Thời gian:** Có thể hoàn tất chắc chắn trong timeout request không?
3. **Bản chất:** Đây là một lần thay đổi có kết thúc hay yêu cầu duy trì trạng thái?
4. **Phụ thuộc:** Có bao nhiêu provider, job, approval và timeout nằm ngoài transaction?
5. **Khả năng tiếp tục:** Client đóng tab hoặc worker restart có mất công việc không?
6. **Idempotency:** API, queue và provider có chịu được request/message trùng không?
7. **State:** Operation history, desired revision và observed conditions có được tách rõ?
8. **Policy:** Quyền và quota có được kiểm tra lại ở các bước nhạy cảm?
9. **Concurrency:** Hai operation hay controller cùng sửa resource được xử lý thế nào?
10. **Cleanup:** Side effect từng phần và resource chứa dữ liệu có quy tắc bảo vệ?
11. **Quan sát:** Có dashboard/API giải thích lỗi, tiến độ và time-to-ready?
12. **SLO:** API latency, operation completion và convergence có được đo riêng?
13. **DevEx:** Developer có biết phải đợi, sửa input, xin approval hay liên hệ ai?

## 17. Kết luận

Trong kiến trúc **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, ba cơ chế xử lý phục vụ ba trách nhiệm khác nhau:

- **Đồng bộ** trả kết quả cuối ngay cho thao tác ngắn, có giới hạn và kiểm chứng được.
- **Bất đồng bộ** điều phối một yêu cầu nhiều bước, lưu trạng thái bền vững, phục hồi sau lỗi và kết thúc bằng một operation result.
- **Đối soát** đưa tài nguyên về desired state khi môi trường thay đổi, phát hiện drift và duy trì cấu hình lâu dài.

Nhiều golden path cần cả ba: **API đồng bộ tiếp nhận và áp policy → workflow bất đồng bộ cấp phát và xác minh → controller duy trì resource sau khi operation kết thúc**. Thiết kế đúng giúp lập trình viên tự phục vụ mà vẫn hiểu điều gì đã được chấp nhận, điều gì đã thực thi, khi nào tài nguyên sẵn sàng và nền tảng sẽ xử lý biến động về sau như thế nào.
