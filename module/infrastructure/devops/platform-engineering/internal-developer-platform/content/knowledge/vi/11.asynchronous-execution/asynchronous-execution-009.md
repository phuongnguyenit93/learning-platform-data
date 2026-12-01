# Khôi phục công việc sau khi worker hoặc dịch vụ điều phối khởi động lại

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên, đăng ký service catalog và triển khai qua những lộ trình chuẩn. Người dùng có thể chỉ nhìn thấy một yêu cầu **Create service**; bên dưới, nền tảng thực hiện nhiều bước bất đồng bộ qua worker, scheduler hoặc workflow engine, kết nối với Git provider, CI, Kubernetes và cloud API.

Vấn đề quan trọng xuất hiện khi một thành phần đang xử lý bị khởi động lại: Pod worker bị thay thế trong rollout, máy chủ hết bộ nhớ, scheduler mất leader, broker giao lại message, hoặc toàn bộ control plane phải cập nhật phiên bản. Một hệ thống đáng tin phải trả lời được:

- **Yêu cầu đã được tiếp nhận bền vững chưa?**
- **Bước nào đã hoàn thành, bước nào đang chờ, bước nào chỉ mới gửi thao tác ra ngoài?**
- **Sau restart, ai được phép chạy tiếp và có thể làm lại mà không tạo tài nguyên trùng không?**
- **Nếu callback hoặc approval đến trong lúc dịch vụ dừng, sự kiện đó có bị mất không?**
- **Làm sao không để worker cũ còn sống ghi đè kết quả của worker mới?**
- **Developer cần nhìn thấy gì trên portal trong thời gian phục hồi?**

Đó là bài toán **durable execution** và **recovery sau restart** trong chương **Thực thi bất đồng bộ** của mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Bài viết xem IDP như **một sản phẩm nội bộ**: service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và trải nghiệm developer đều phải nhất quán khi quá trình xử lý bị ngắt.

Mục tiêu là thiết kế khả năng **khởi động lại, tiếp tục và đối soát**. Restart không được làm mất ý định đã commit, bỏ qua policy, phát lại side effect mù quáng hoặc báo thành công khi tài nguyên chưa thực sự dùng được.

## 1. Điều kiện để một công việc thực sự có thể phục hồi

Một hệ thống có thể gọi là *resumable* khi sau khi worker, scheduler và API pod đều ngừng rồi chạy lại, nền tảng vẫn có thể tái tạo quyết định tiếp theo từ **trạng thái bền vững**.

Một công việc tạo dịch vụ mẫu:

| Bước | Hoạt động | Trạng thái trước restart | Điều cần biết khi chạy lại |
| --- | --- | --- | --- |
| `A` | Xác thực yêu cầu, template, chính sách | `SUCCEEDED` | Quyết định đã ghi và điều kiện nào cần kiểm tra lại |
| `B` | Tạo repository từ template | `SUCCEEDED` | Repo ID/URL, owner, template version |
| `C` | Đăng ký service catalog | `SUCCEEDED` | Entity ID, revision và chủ sở hữu |
| `D` | Cấp namespace và quota | `RUNNING` | Có thể đã gửi create/patch chưa? Namespace hiện có không? |
| `E` | Cấu hình pipeline | `RETRY_WAIT` | Mốc retry, số attempts, lỗi đã phân loại |
| `F` | Chờ deployment `Ready` | `BLOCKED` | Phụ thuộc nào còn thiếu |
| `G` | Công bố kết quả | `BLOCKED` | Khi nào được phép báo onboarding hoàn tất |

~~~mermaid
flowchart LR
    A["A. Validate"] --> B["B. Git repository"]
    A --> D["D. Namespace/quota"]
    B --> C["C. Service catalog"]
    B --> E["E. CI pipeline"]
    C --> F["F. Deployment Ready"]
    D --> F
    E --> F
    F --> G["G. Complete onboarding"]
    R["Worker hoặc scheduler restart"] -.-> REC["Recovery từ durable store"]
    REC -.-> D
    REC -.-> E
~~~

Nếu một worker chỉ giữ biến `currentStep = D` trong RAM, trạng thái biến mất khi tiến trình bị kill. Nếu worker đã gọi Kubernetes nhưng chưa ghi kết quả, việc tự chạy lại lệnh create có thể gặp trùng tên hoặc tác động ngoài ý muốn. Vì vậy cần phân biệt:

1. **Trạng thái ý định:** người dùng muốn tài nguyên gì, cho tenant/service/môi trường nào, trên phiên bản workflow/template nào.
2. **Trạng thái điều phối:** mỗi bước và quan hệ phụ thuộc, attempts, retry time, lease, deadline, approval.
3. **Trạng thái tác động thực tế:** đã gửi yêu cầu cho provider chưa, có resource ID không, observed state là gì.
4. **Trạng thái thông tin đến:** callback, event, signal hoặc approval đã nhận và xử lý đến đâu.
5. **Trạng thái giao diện và audit:** thông điệp cho developer, người chịu trách nhiệm và lịch sử khôi phục.

**Bất biến:** không chuyển một bước thành `SUCCEEDED` chỉ vì tiến trình chạy xong một đoạn mã; phải có điều kiện thành công được xác minh và ghi bền vững.

## 2. Durable execution không đồng nghĩa “worker chạy mãi”

Một mô hình dễ mắc lỗi là để một worker giữ toàn bộ quy trình trong một hàm:

~~~python
# Phản ví dụ: trạng thái chủ yếu ở trong RAM.
def create_service(request):
    repo = git.create_repo(request.service)
    pipeline = ci.create_pipeline(repo)
    namespace = kube.create_namespace(request.service)
    wait_until_deployment_ready(namespace)
    return {"repository": repo.url}
~~~

Nếu Pod restart giữa `create_pipeline` và `create_namespace`, chương trình không có thông tin đáng tin để tiếp tục. Gọi lại `create_service` có thể tạo repo hoặc pipeline mới. Giữ worker sống lâu cũng lãng phí tài nguyên khi đợi provider/approval.

Kiến trúc phù hợp hơn:

~~~mermaid
flowchart LR
    U["Developer / CLI"] --> API["Self-service API"]
    API --> DB[("Durable job, step, effect store")]
    DB --> O[("Transactional outbox")]
    O --> RELAY["Outbox relay"]
    RELAY --> Q[("Queue / broker")]
    Q --> W["Stateless worker pool"]
    W --> EXT["Git / CI / Kubernetes / cloud"]
    EXT --> OBS["Observe / callback"]
    OBS --> DB
    S["Scheduler / recovery reconciler"] <--> DB
    S --> O
    DB --> UI["Operation status API / portal"]
~~~

**Stateless worker** ở đây nghĩa là worker không phải nơi lưu **nguồn chân lý** của tiến trình. Nó vẫn có thể giữ cache hoặc dữ liệu attempt tạm thời, nhưng mọi quyết định cần thiết để phục hồi phải được ghi trong database/workflow history và tra cứu lại được.

Những thành phần nền cần tồn tại qua restart:

- **Job store**: request snapshot, idempotency key, workflow version, status, người yêu cầu, tenant và hạn.
- **Step store**: DAG dependency, input/output references, state, attempt, lease, fencing token, next run time.
- **Effect journal**: operation key, resource identity, trạng thái gửi/quan sát side effect.
- **Inbox/signal store**: callback và approval đã nhận, chống trùng và gắn correlation.
- **Outbox**: sự kiện cần phát đến queue sau khi trạng thái được commit.
- **Audit log**: thay đổi và quyết định có thể giải thích, có giới hạn retention/bảo mật.

Nếu dùng workflow engine có persistent execution history, engine có thể cung cấp nhiều khả năng trên. Nhưng vẫn phải thiết kế rõ dữ liệu nào nằm trong engine và dữ liệu nào là nguồn chân lý ở IDP/resource provider.

## 3. Biên giới ghi bền vững: commit, publish và ACK

Khởi động lại khó nhất ở **khoảng trống giữa các thao tác không nằm trong một transaction**. Ví dụ API trả `202 Accepted` trước khi thực sự ghi job; ngay sau đó API restart và request bị mất. Hoặc worker ghi bước thành công rồi crash trước khi publish message cho bước kế tiếp.

Một giao thức tiếp nhận hợp lý:

1. Kiểm tra authentication, authorization, schema và policy ở mức tiếp nhận.
2. Đặt `operationId`, chuẩn hóa input, kiểm tra `Idempotency-Key` theo người gọi/tenant và hash payload.
3. Trong **một transaction**, ghi job, danh sách bước/dependencies và event outbox yêu cầu bắt đầu.
4. Commit thành công **trước khi** trả `202 Accepted` và đường dẫn theo dõi.
5. Outbox relay publish event. Nếu bị restart giữa publish và ghi mốc đã publish, relay có thể phát lại; consumer phải chấp nhận giao trùng.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant DB as Durable store
    participant R as Outbox relay
    participant Q as Broker
    participant W as Worker

    Dev->>API: POST CreateService (idempotency key)
    API->>DB: Begin transaction: job + steps + outbox
    DB-->>API: Commit OK
    API-->>Dev: 202 Accepted + operationId
    R->>DB: Lấy outbox chưa publish
    R->>Q: Publish StepReady
    Note over R,Q: R có thể restart trước khi ghi published_at
    R->>Q: Publish lại cùng event ID
    Q->>W: Delivery/Redelivery
    W->>DB: Conditional claim theo status + lease
~~~

**Nguyên tắc ACK:** sau khi xử lý message, worker chỉ ACK khi kết quả, kế hoạch retry, quyết định bỏ qua hoặc chuyển trạng thái phù hợp đã được ghi bền vững. Nếu crash trước ACK, message có thể bị giao lại nhưng việc claim có điều kiện sẽ xác định nó đã xử lý đến đâu.

Một broker giao **at-least-once** là phù hợp nếu handler xử lý trùng an toàn. Không nên hứa exactly-once cho mọi tác động tới Git/cloud chỉ dựa vào broker.

## 4. Ma trận điểm crash: chuyện gì có thể xảy ra?

Hãy kiểm thử có chủ đích tại từng ranh giới:

| Điểm bị kill/restart | Điều có thể tồn tại | Recovery phải làm |
| --- | --- | --- |
| API chết **trước** transaction tạo job commit | Không có job bền vững | Client tra cứu bằng idempotency key, rồi gửi lại khi xác nhận chưa tiếp nhận |
| API chết **sau** commit nhưng trước response | Job đã tồn tại, client không nhận ID | Request cùng key/payload trả lại job cũ; không tạo job thứ hai |
| Relay chết sau publish trước ghi `published_at` | Message đã có trong broker, outbox còn “pending” | Publish lại; consumer dedup/claim có điều kiện |
| Worker chết trước claim | Message chưa được xử lý | Broker giao lại hoặc scheduler phát lại |
| Worker chết sau claim trước side effect | Step đang `RUNNING` có lease | Lease hết hạn; xác minh effect journal rồi claim/tiếp tục |
| Worker chết **sau side effect**, trước commit success | Provider có thể đã tạo resource, DB chưa biết | Đối soát provider bằng operation key/UID; ghi bằng chứng rồi tiếp tục |
| Worker commit `SUCCEEDED` trước ACK | DB đã hoàn tất bước | Redelivery không áp lại, ACK an toàn |
| Worker ghi `RETRY_WAIT` rồi chết | `nextRunAt` đã lưu | Scheduler đánh thức khi đến hạn, không retry sớm |
| Scheduler chết sau chuyển `BLOCKED → READY` trước publish | Step `READY` nhưng có thể thiếu message | Quét `READY` và outbox để phát lại |
| Scheduler chết lúc chờ approval | Job `WAITING_EXTERNAL`; callback có thể tới | Signal ingress ghi bền vững, scheduler resume sau restart |
| Callback đến trong lúc workflow executor không chạy | Provider có thể retry hoặc event ingress đã lưu | Xử lý từ inbox/signal store khi có worker; không làm mất tín hiệu |
| Hai scheduler cùng chạy trong failover | Cả hai có thể chọn một step | Transaction/CAS/unique event chống mở khóa và claim hai lần |
| Restart sau deploy image nhưng trước `Ready` | Desired config đã áp dụng, readiness chưa xác nhận | Quan sát đúng generation/image; không patch lại mù |
| Restore DB từ backup cũ | Có thể mất trạng thái commit mới hơn backup | Cần đánh giá RPO, reconciliation với provider và idempotency; không tuyên bố không mất dữ liệu |

Ma trận này cho thấy **không có một lệnh “restart job” chung** an toàn cho mọi trạng thái. Tùy điểm crash, có thể cần phát lại message, thử lại activity, chờ callback hoặc đối soát side effect.

## 5. Mô hình trạng thái job và step có thể tái dựng

Nên định nghĩa state machine bền vững cho từng bước:

~~~mermaid
stateDiagram-v2
    [*] --> BLOCKED
    BLOCKED --> READY: Đủ phụ thuộc
    READY --> RUNNING: Claim lease + fencing
    RUNNING --> SUCCEEDED: Verify result + commit
    RUNNING --> RETRY_WAIT: Lỗi tạm thời, còn ngân sách
    RETRY_WAIT --> READY: Đến nextRunAt
    RUNNING --> VERIFYING: Outcome chưa chắc chắn
    VERIFYING --> SUCCEEDED: Provider xác nhận đúng effect
    VERIFYING --> RETRY_WAIT: Xác nhận an toàn thử lại
    RUNNING --> WAITING_EXTERNAL: Chờ approval/callback/Ready
    WAITING_EXTERNAL --> READY: Signal hợp lệ
    WAITING_EXTERNAL --> SUCCEEDED: Điều kiện hoàn thành được xác minh
    RUNNING --> FAILED: Lỗi cuối
    RUNNING --> CANCEL_PENDING: Nhận yêu cầu hủy
    CANCEL_PENDING --> CANCELED: Đã xử lý tác động còn lại
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
~~~

Các trạng thái có ý nghĩa khác nhau khi restart:

| State | Có thể tự động làm gì sau restart? | Điều không được làm |
| --- | --- | --- |
| `BLOCKED` | Kiểm tra dependencies, mở khóa khi đủ | Chạy trước dependency |
| `READY` | Requeue/claim lại với concurrency guard | Phát side effect không qua claim |
| `RUNNING` | Chờ lease hợp lệ; khi hết lease, phân loại và recover | Cho worker thứ hai tự ghi khi worker cũ còn token |
| `RETRY_WAIT` | So `nextRunAt` với deadline, đánh thức đúng thời điểm | Retry ngay chỉ vì scheduler vừa restart |
| `VERIFYING` | Đọc provider/resource theo operation key | Gửi lệnh ghi mới khi effect cũ chưa rõ |
| `WAITING_EXTERNAL` | Đọc inbox/signal, deadline, revalidate policy | Giữ worker ngủ trong RAM hoặc tạo approval giả |
| `SUCCEEDED` | Ghi nhận kết quả và mở successor nếu chưa phát | Chạy lại bước thành công vì message trùng |
| `FAILED` / `CANCELED` | Giữ terminal state, audit/cleanup theo operation riêng | Chuyển ngầm về RUNNING khi chưa có revision/re-drive hợp lệ |

Trạng thái job tổng thể có thể `ACCEPTED`, `RUNNING`, `WAITING_APPROVAL`, `PARTIAL_ACTION_REQUIRED`, `SUCCEEDED`, `FAILED`, `CANCEL_REQUESTED` hoặc `CANCELED`. Một workflow có nhiều bước thành công **không đồng nghĩa** job đã thành công; job chỉ hoàn tất khi đủ điều kiện nghiệp vụ và tài nguyên đạt trạng thái được hứa.

## 6. Một schema bền vững tối thiểu

Có thể xây coordinator trên PostgreSQL hoặc dùng engine đã hỗ trợ lưu execution history. Ví dụ schema quan hệ rút gọn nhằm chỉ ra những thông tin **không được nằm riêng trong RAM**:

~~~sql
CREATE TABLE platform_jobs (
    id                 UUID PRIMARY KEY,
    tenant_id          TEXT NOT NULL,
    requester_subject  TEXT NOT NULL,
    idempotency_key    TEXT NOT NULL,
    request_hash       TEXT NOT NULL,
    workflow_version   INTEGER NOT NULL,
    status             TEXT NOT NULL,
    request_snapshot   JSONB NOT NULL,
    deadline_at        TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, requester_subject, idempotency_key)
);

CREATE TABLE platform_steps (
    id                 UUID PRIMARY KEY,
    job_id             UUID NOT NULL REFERENCES platform_jobs(id),
    step_key           TEXT NOT NULL,
    status             TEXT NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_owner        TEXT,
    lease_until        TIMESTAMPTZ,
    fencing_token      BIGINT NOT NULL DEFAULT 0,
    next_run_at        TIMESTAMPTZ,
    deadline_at        TIMESTAMPTZ,
    external_op_key    TEXT NOT NULL,
    effect_status      TEXT NOT NULL DEFAULT 'NOT_SUBMITTED',
    input_snapshot     JSONB NOT NULL,
    output_snapshot    JSONB,
    resource_ref       TEXT,
    last_error_code    TEXT,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (job_id, step_key),
    UNIQUE (job_id, external_op_key)
);

CREATE TABLE step_dependencies (
    step_id            UUID NOT NULL REFERENCES platform_steps(id),
    predecessor_id     UUID NOT NULL REFERENCES platform_steps(id),
    PRIMARY KEY (step_id, predecessor_id),
    CHECK (step_id <> predecessor_id)
);

CREATE TABLE outbox_events (
    id                 UUID PRIMARY KEY,
    job_id             UUID NOT NULL REFERENCES platform_jobs(id),
    event_type         TEXT NOT NULL,
    payload            JSONB NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at       TIMESTAMPTZ
);

CREATE TABLE external_signals (
    source             TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    job_id             UUID NOT NULL REFERENCES platform_jobs(id),
    step_key           TEXT NOT NULL,
    provider_request_id TEXT,
    payload            JSONB NOT NULL,
    received_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at       TIMESTAMPTZ,
    PRIMARY KEY (source, event_id)
);
~~~

Schema trên là **minh họa**, không phải migration hoàn chỉnh để chạy production. Cần thêm indexes theo `status/next_run_at/lease_until`, checks cho trạng thái, khóa đồng bộ `step_dependencies` cùng job, partitioning/retention, version cho optimistic CAS, audit/attempt history và row-level permission hoặc cơ chế cách ly tenant tương ứng.

Các nguyên tắc trường dữ liệu:

- `request_snapshot` và `workflow_version` giữ ý định và semantics khi job được tạo; không đọc lại template mặc định mới rồi âm thầm đổi hành vi job cũ.
- `external_op_key` phải **ổn định xuyên attempts** cho cùng một side effect để truy cứu sau crash.
- `effect_status` phân biệt `NOT_SUBMITTED`, `SUBMITTED`, `VERIFYING` và `CONFIRMED`; không coi timeout là “chưa tạo gì”.
- `output_snapshot` chỉ lưu dữ liệu đủ để các bước sau dùng lại; secret/token nên là reference từ secret manager.
- `external_signals` giữ callback đến khi executor dừng; xử lý trùng bằng `source/event_id` nhưng vẫn cần version/attempt checks.
- `fencing_token` tăng khi chuyển quyền sở hữu, dùng trong mọi ghi state liên quan.
- `next_run_at` và `deadline_at` bền vững giúp scheduler khôi phục lịch mà không dùng timer trong RAM.

## 7. Claim an toàn với lease và fencing khi worker restart

Broker có thể giao lại cùng message cho worker mới khi worker cũ bị pause hoặc mất kết nối. Để chỉ một attempt có quyền ghi trạng thái, worker cần **claim có điều kiện** từ nguồn chân lý.

~~~sql
-- Minh họa PostgreSQL: chỉ claim bước READY, ghi token mới.
UPDATE platform_steps
SET status = 'RUNNING',
    attempt_count = attempt_count + 1,
    lease_owner = :worker_id,
    lease_until = now() + interval '90 seconds',
    fencing_token = fencing_token + 1,
    updated_at = now()
WHERE id = :step_id
  AND status = 'READY'
  AND (next_run_at IS NULL OR next_run_at <= now())
RETURNING job_id, step_key, external_op_key,
          attempt_count, fencing_token, lease_until;
~~~

Nếu không có dòng trả về, message có thể trùng, bước chưa đến hạn hoặc đã được claim. Worker phải **không** gọi provider khi không có claim hợp lệ.

Khi hoàn tất:

~~~sql
UPDATE platform_steps
SET status = 'SUCCEEDED',
    effect_status = 'CONFIRMED',
    output_snapshot = :verified_output,
    resource_ref = :resource_ref,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE id = :step_id
  AND status = 'RUNNING'
  AND lease_owner = :worker_id
  AND fencing_token = :issued_fence
  AND lease_until > now()
RETURNING id;
~~~

Trong transaction thật cần kiểm tra số dòng cập nhật, mở khóa dependencies và ghi outbox cùng transaction. `lease_until > now()` từ chối commit khi lease hết hạn; nếu cần cho phép lease renewal hoặc commit có khoảng đệm, phải thiết kế policy nhất quán thay vì bỏ điều kiện vô ý.

### Restart không luôn có nghĩa worker cũ đã chết

Trong một network partition, worker A có thể tạm mất liên lạc với DB, nhưng **tiếp tục gửi API** tới cloud provider. Scheduler tưởng lease A đã hết và cấp cho worker B. Khi A kết nối lại, nó có thể thử commit với fence cũ.

Fencing token tăng đơn điệu giúp chặn A ghi **job store**. Nhưng nếu provider không kiểm fencing, A vẫn có thể thực thi side effect bên ngoài. Cần thêm idempotency key, resource version/precondition, serialized resource writer hoặc controller duy nhất hội tụ về desired state hiện tại.

**Lease bảo vệ quyền xử lý theo thời gian; fencing bảo vệ thứ tự thế hệ chủ sở hữu; idempotency/reconciliation bảo vệ tác động thực tế.** Cả ba bổ sung cho nhau.

## 8. Khôi phục một bước RUNNING: không tự động chuyển về READY

Một sai lầm nguy hiểm là scheduler khởi động lại rồi chạy:

~~~sql
-- PHẢN VÍ DỤ: có thể nhân đôi side effect.
UPDATE platform_steps SET status = 'READY'
WHERE status = 'RUNNING';
~~~

Lệnh này xem tất cả bước `RUNNING` như chưa từng thực thi, dù một số worker còn sống, và một số đã gửi tạo database/repository.

Recovery đúng cần ít nhất **lease timeout + trạng thái side effect + kiểm tra quyền**:

~~~mermaid
flowchart TD
    A["Phát hiện step RUNNING sau restart"] --> L{"Lease còn hiệu lực?"}
    L -->|Còn| W["Không claim; đợi gia hạn/hết lease"]
    L -->|Hết| S{"Evidence về side effect?"}
    S -->|Chưa từng gửi, xác minh được| R["READY nếu còn deadline/policy"]
    S -->|Đã gửi hoặc kết quả không rõ| V["VERIFYING: đối soát provider"]
    S -->|Đã xác minh thành công| C["Commit SUCCEEDED theo transition được phép"]
    V --> E{"Kết quả provider"}
    E -->|Đúng tài nguyên/intent| C
    E -->|Chắc chắn chưa áp, retry an toàn| R
    E -->|Không rõ hoặc unsafe| M["NEEDS_PLATFORM_ACTION / giữ trạng thái"]
~~~

Một ví dụ:

- Bước tạo repo có `external_op_key=op71:repo`, trạng thái `SUBMITTED`.
- Worker restart, response từ Git provider bị mất.
- Recovery gọi `FindRepository(serviceId)`, đối chiếu owner/template/version.
- Nếu đúng repo đã tồn tại, ghi output `repositoryId` và hoàn thành bước.
- Nếu provider trả `AlreadyExists` nhưng owner sai, **không** coi là thành công; báo conflict và điều tra.
- Nếu provider có eventual consistency, một kết quả `404` quá sớm chưa chắc chứng minh repo chưa tồn tại; phải tuân theo contract provider trước retry.

Một request được **gửi thành công** không đồng nghĩa resource đã `Ready`. Với database hoặc Kubernetes Deployment, recovery cần kiểm tra cả trạng thái resource/condition theo tiêu chí step, có thể chuyển sang `WAITING_EXTERNAL` để quan sát tiếp.

## 9. Thuật toán recovery cho scheduler đa instance

Scheduler thường có ít nhất hai nhiệm vụ:

1. **Tạo việc:** chọn bước `READY`, timer đến hạn và successor đủ phụ thuộc, đưa tín hiệu vào outbox.
2. **Sửa trạng thái kẹt:** phát hiện lease quá hạn, job orphan, event chưa publish hoặc callback chưa xử lý.

Nếu scheduler restart, một thành phần recovery có thể chạy **định kỳ và tại startup**. Nhưng đừng cho startup của 20 Pod quét và xử lý toàn bộ bảng theo cách không đồng bộ.

### Phân phối scan có điều kiện

Một lựa chọn là dùng PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` để nhiều instance phân chia hàng. Ví dụ minh họa:

~~~sql
BEGIN;

SELECT id, job_id, status, lease_until, next_run_at,
       effect_status, external_op_key
FROM platform_steps
WHERE
      (status = 'RUNNING' AND lease_until < now())
   OR (status = 'RETRY_WAIT' AND next_run_at <= now())
   OR (status = 'READY')
ORDER BY updated_at, id
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Với từng hàng: đánh giá eligibility, deadline, effect status,
-- job status, policy, resource concurrency; dùng conditional update,
-- ghi outbox hoặc chuyển VERIFYING trong transaction.

COMMIT;
~~~

Đây là **SQL phác thảo**, không nên copy nguyên vào production: điều kiện `OR` có thể quét nhiều dữ liệu, cần index, chia batch và transaction ngắn. Không gọi API provider **trong** transaction DB hoặc giữ row lock khi đợi mạng.

Đối với bước `RUNNING` quá hạn, transaction chỉ nên **giành quyền recovery/chuyển trạng thái**; sau đó việc xác minh provider được thực hiện như một activity có lease/fence riêng. Nếu hai scheduler thấy cùng step sau failover, conditional update và token mới phải bảo đảm chỉ một recovery claimant được phép commit.

### Pseudocode cho vòng phục hồi

~~~python
async def recovery_tick():
    # Hàm adapter minh họa; các bước dưới cần transaction/CAS.
    candidates = await store.claim_recovery_batch(
        max_items=100,
        lease_duration_seconds=60,
    )

    for item in candidates:
        if item.job.is_terminal:
            await store.record_noop_if_current(item)
            continue

        if item.status == "RETRY_WAIT":
            if item.next_run_at <= utc_now() and not item.deadline_expired:
                await store.make_ready_with_outbox_if_current(item)
            continue

        if item.status == "READY":
            await store.ensure_dispatch_outbox_if_current(item)
            continue

        if item.status == "RUNNING" and item.lease_expired:
            if item.effect_status == "NOT_SUBMITTED":
                await store.make_ready_if_safe_and_current(item)
            else:
                await store.mark_verifying_if_current(item)
                await store.schedule_effect_reconciliation(item)
            continue

    await outbox_relay.publish_pending_batch()
~~~

`claim_recovery_batch` phải ngăn hai scheduler sở hữu cùng candidate khi thực thi, hoặc mỗi phương thức `*_if_current` phải kiểm tra version/fence tại commit. Trong thực tế cần xử lý thêm `WAITING_EXTERNAL`, approval deadlines, signal inbox, job orphan, cancellation, policy recheck và giới hạn tải.

**Leader election là tối ưu, không phải nguồn bảo đảm duy nhất.** Nếu split brain khiến hai scheduler tưởng mình là leader, DB transaction/CAS và idempotency phải giữ tính đúng đắn. Tránh phụ thuộc hoàn toàn vào một flag leader trong RAM.

## 10. Retry, timer và deadline phải sống lâu hơn process

Giả sử worker gặp registry `503` lúc `09:00`, ghi retry sau 20 giây. Nếu scheduler bị restart lúc `09:05`, nó không nên coi đây là **lần thử mới từ đầu** hoặc đưa tất cả steps vào queue ngay lập tức.

Cần lưu:

- `attempt_count` — số attempt đã **bắt đầu** theo quy tắc được định nghĩa.
- `next_run_at` — thời điểm retry được phép.
- `deadline_at` của step và operation.
- `last_error_code`, retry policy/version, provider `Retry-After` nếu có.
- `effect_status` để tránh retry ghi mù.
- `jitter/backoff` đã tính hoặc đủ dữ liệu để xác định lại lịch một cách nhất quán.

Ví dụ trạng thái:

~~~json
{
  "operationId": "op_719",
  "step": "resolve_image",
  "status": "RETRY_WAIT",
  "attemptsStarted": 2,
  "maxAttempts": 5,
  "nextRunAt": "2026-12-01T09:00:20Z",
  "stepDeadlineAt": "2026-12-01T09:02:00Z",
  "lastError": "REGISTRY_UNAVAILABLE"
}
~~~

Nếu thời gian thực hiện đã vượt quá `nextRunAt` khi scheduler khởi động lại, đó là **bước đủ điều kiện thử** chứ không có nghĩa phải thực hiện đồng loạt và bỏ qua giới hạn hệ thống. Cần batch, concurrency cap, rate limit và kiểm tra deadline. Nếu deadline đã hết, chuyển sang trạng thái thất bại/needs action, không mở một attempt quá hạn.

### Lỗi đồng hồ và deadline

Trong cùng process nên dùng **monotonic clock** để đo duration và timeout cục bộ; với thời hạn bền vững cần lưu mốc UTC trong database. Khi nhiều node tính thời điểm, cần đồng bộ đồng hồ và tránh phụ thuộc vào timestamp do client cung cấp. SQL dựa trên `now()` của DB có thể giảm một số khác biệt giữa worker, nhưng cũng cần hiểu transaction semantics của DB.

Không dùng `sleep(86400)` trong worker để chờ approval một ngày. Lưu `WAITING_EXTERNAL + deadlineAt` và đánh thức từ durable timer hoặc signal. Worker được trả lại pool trong lúc chờ.

## 11. Callback và approval đến trong lúc executor ngừng chạy

Một workflow cấp production database có thể chờ phê duyệt. Trong lúc workflow executor restart, người có quyền nhấn Approve, hoặc provider gửi webhook `DatabaseReady`. Nếu signal được gửi thẳng vào địa chỉ Pod cũ rồi biến mất, job có thể chờ mãi.

Thiết kế ingress bền vững:

~~~mermaid
sequenceDiagram
    actor Approver as Người phê duyệt / Provider
    participant Ingress as API/Webhook ingress
    participant DB as Signal inbox + job store
    participant WF as Workflow executor
    participant Worker as Step worker

    Approver->>Ingress: Approval/callback kèm correlation
    Ingress->>Ingress: Xác thực, phân quyền/chữ ký, schema
    Ingress->>DB: Commit eventId, jobId, payload an toàn
    DB-->>Ingress: Durable commit
    Ingress-->>Approver: ACK theo contract
    Note over WF: Executor có thể đang restart
    WF->>DB: Sau restart: đọc pending signals
    WF->>DB: Validate state/version/attempt, mark processed
    WF->>Worker: Đánh thức bước đúng điều kiện
~~~

Các quy tắc:

1. **Tín hiệu đến sớm:** callback có thể đến trước khi workflow chuyển sang `WAITING_EXTERNAL`. Lưu event có correlation, áp khi trạng thái đã sẵn sàng.
2. **Tín hiệu lặp:** dùng `source + eventId` để dedup cùng callback. Với approval, dùng quyết định có version và danh tính người phê duyệt.
3. **Tín hiệu muộn:** attempt/generation cũ không được trực tiếp kết thúc attempt hiện hành; cần ghi evidence và đối soát side effect nếu cần.
4. **Callback giả mạo:** xác minh HMAC/mTLS/token theo contract, khớp provider request đã lưu và tenant; không tin job ID tự khai.
5. **Policy thay đổi:** approval cũ không phải giấy phép vĩnh viễn; recheck quyền trước side effect đặc quyền.
6. **Không ACK trước commit:** nếu ingress trả ACK khi chưa ghi bền vững, provider có thể không gửi lại và tín hiệu bị mất.
7. **Không giữ payload nhạy cảm:** lưu reference và dữ liệu tối thiểu; kiểm soát retention/access của workflow history.

Một event được **tiếp nhận thành công** chưa nhất thiết có nghĩa chuyển bước đã được áp dụng. Nếu ingress và executor tách rời, cần trạng thái `RECEIVED → PROCESSED/IGNORED` và recovery cho signal đang xử lý.

## 12. Reconciliation sau restart: đối chiếu side effect bên ngoài

Một hệ thống chỉ phục hồi dựa trên job store có thể vẫn sai khi provider đã hoàn thành thao tác mà worker chưa commit. Cần **effect reconciliation** như một phần của recovery.

Ví dụ với Kubernetes Deployment:

- IDP ghi desired generation và image digest được duyệt.
- Worker gửi patch hoặc controller áp desired state.
- Worker restart khi đang đợi `Ready`.
- Recovery đọc `metadata.generation`, `status.observedGeneration`, image mong muốn và điều kiện rollout của tài nguyên.
- Chỉ khi **đúng generation/image và điều kiện readiness** được xác minh mới kết thúc bước; nếu còn chờ, tiếp tục quan sát thay vì patch lặp.

Với Git provider hoặc cloud DB:

| Loại side effect | Dấu hiệu cần đối soát | Không nên làm |
| --- | --- | --- |
| Repository | ID/tên ổn định, owner/team, template commit, trạng thái tồn tại | Tạo repo mới với tên ngẫu nhiên chỉ vì timeout |
| CI pipeline | Pipeline/project ID, config revision, status enabled | Tạo nhiều pipeline nếu request trước đã thành công |
| Namespace/quota | Namespace UID, labels owner, quota/resource version | Xóa/ghi đè namespace cùng tên nhưng thuộc owner khác |
| Database | Provider request ID, resource UID, tenant/account/region, trạng thái `Ready` | Tự động tạo DB thứ hai khi response mất |
| Deployment | Desired image/generation và observed readiness | Báo success từ condition của generation cũ |
| Credential/secret | Reference và quyền được cấp, hiệu lực, owner | Lưu raw secret trong event/job history để “tiện resume” |
| Service catalog | Entity ID, owner, revision và liên kết repo/resource | Ghi đè snapshot cũ lên metadata mới |

### Mã giả cho một bước ghi có thể phục hồi

~~~python
async def ensure_namespace(intent, external_op_key):
    current = await kube.find_namespace(
        cluster=intent.cluster,
        namespace=intent.namespace,
    )

    if current is not None:
        require_matching_owner(current, intent.tenant, intent.service)
        require_compatible_configuration(current, intent)
        return {
            "namespace_uid": current.uid,
            "status": "CONFIRMED",
        }

    # API tạo phải có tên/owner ổn định; race sẽ xử lý qua conflict.
    try:
        created = await kube.create_namespace(
            name=intent.namespace,
            labels=owner_labels(intent),
            operation_key=external_op_key,
        )
        return {"namespace_uid": created.uid, "status": "CONFIRMED"}
    except AlreadyExists:
        current = await kube.find_namespace(
            cluster=intent.cluster,
            namespace=intent.namespace,
        )
        require_matching_owner(current, intent.tenant, intent.service)
        return {"namespace_uid": current.uid, "status": "CONFIRMED"}
    except AmbiguousWriteTimeout:
        return {"status": "VERIFYING"}
~~~

Mã giả chỉ minh họa. Không phải mọi Kubernetes API nhận `operation_key`; khi triển khai cần dùng metadata/labels/annotations, field ownership và semantics thực tế của API. Kiểm tra-đến-tạo không nguyên tử, nên cần unique name/precondition, serialization hoặc reconciler có logic chống xung đột.

**Reconciliation không phải chạy lại mọi thao tác.** Nó bắt đầu bằng **quan sát** nguồn chân lý và chỉ thay đổi khi xác minh được ý định vẫn hợp lệ, quyền còn hiệu lực và side effect được lặp an toàn.

## 13. Failover của scheduler và tránh “recovery storm”

Khi một scheduler restart, backlog có thể gồm hàng nghìn job `READY`, timers đến hạn và leases quá hạn. Một vòng scan không có giới hạn có thể làm queue tăng đột biến, provider quá tải và làm sự cố mới xuất hiện ngay khi dịch vụ hồi phục.

Các giới hạn thực tế:

| Cơ chế | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| Batch scan có giới hạn | Không giữ DB lock quá lâu | 100 candidates mỗi vòng |
| Rate limit theo provider | Tôn trọng quota cloud/Git/CI | Token bucket theo account |
| Per-tenant fairness | Không để một team chiếm toàn bộ worker | Giới hạn concurrency theo tenant |
| Jitter khi catch-up | Dàn thời điểm retry sau downtime | Tránh đồng bộ hóa tại startup |
| Global concurrency cap | Bảo vệ worker pool, DB và provider | Chỉ một lượng effect reconciliation đồng thời |
| Deadline check | Bỏ qua attempt quá hạn | Job hết SLA không tự replay vô tận |
| Priority | Xử lý bước theo ảnh hưởng và hạn | Không làm starvation job ít ưu tiên |
| Circuit breaker | Giảm tải khi dependency chưa hồi phục | Tạm hoãn callback/poll đến provider lỗi |
| Backpressure | Tạm giảm tốc nhận việc mới khi backlog quá lớn | API vẫn trả trạng thái rõ và giới hạn theo policy |

**Không tự động “thử lại tất cả”** khi control plane lên lại. Phân loại job trước: `READY` có thể dispatch; `RETRY_WAIT` đến hạn; `RUNNING` lease cũ phải đối soát; `WAITING_EXTERNAL` cần signal hoặc deadline; `SUCCEEDED` không chạy lại.

### Một lịch recovery có thể dự đoán

Giả sử hệ thống dừng 10 phút. Khi phục hồi:

1. Kiểm tra schema/database, khả năng đọc/ghi và compatibility với phiên bản workflow.
2. Khởi động relay/outbox để phát các sự kiện đã commit chưa publish.
3. Bắt đầu scan có giới hạn, ưu tiên bước cần xác minh side effect và những deadline quan trọng.
4. Dàn job đến hạn qua queue theo quota và provider health.
5. Hồi phục các callback/timer/approval đã lưu.
6. Reconcile trạng thái resource, rồi mới cập nhật trạng thái job cho developer.
7. Theo dõi backlog, orphan jobs và độ trễ phục hồi; không đóng incident chỉ vì Pod đã `Running`.

Thứ tự chính xác có thể thay đổi theo kiến trúc, nhưng **DB/schema compatibility và các ràng buộc an toàn phải có trước khi bắt đầu side effect mới**.

## 14. Graceful shutdown là tối ưu, durable recovery là bảo đảm

Khi rollout Kubernetes, Pod thường nhận tín hiệu kết thúc và có một khoảng `terminationGracePeriodSeconds`. Một worker nên:

- Ngừng nhận claim mới.
- Cho các attempt ngắn đang chạy hoàn tất nếu còn thời gian.
- Gia hạn hoặc nhả lease **theo transaction hợp lệ**, ghi checkpoint/`VERIFYING` nếu không rõ side effect.
- Flush những cập nhật cần thiết mà không hứa đạt tuyệt đối trong mọi trường hợp.
- Đóng kết nối an toàn; không để mất ack sau khi đã commit khi có thể tránh.

Ví dụ Deployment rút gọn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: idp-worker
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
  selector:
    matchLabels:
      app: idp-worker
  template:
    metadata:
      labels:
        app: idp-worker
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: worker
          image: registry.example.internal/idp-worker:<version>
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
~~~

Manifest là ví dụ kiến trúc, chưa đủ resource requests, security context, NetworkPolicy, ServiceAccount, PDB và cấu hình liveness thực tế cho production.

**Đừng coi graceful shutdown là điều kiện cần cho tính đúng đắn.** Pod vẫn có thể bị `SIGKILL`, node có thể mất điện, container có thể OOM mà không kịp chạy cleanup hook. Nếu sau `kill -9` job bị mất, kiến trúc chưa thực sự durable.

### Readiness và liveness khác nhau

- **Readiness** có thể ngừng nhận việc mới khi worker đang drain hoặc phụ thuộc nền tảng chưa sẵn sàng.
- **Liveness** dùng để khởi động lại khi tiến trình bị kẹt, nhưng đặt quá nhạy có thể gây restart loop và làm gián đoạn job.
- **Startup probe** có thể hữu ích nếu worker khởi tạo chậm.
- Health check thành công không tự chứng minh queue/DB recovery đã hoàn thành.

Có thể tách **worker** và **scheduler/recovery** thành deployment riêng với quota, quyền và scaling policy khác nhau để không trộn thực thi tài nguyên với nhiệm vụ điều phối toàn cục.

## 15. Scheduler leader election và split brain

Một số hệ thống chọn một scheduler leader để tránh phát cùng tác vụ nhiều lần. Khi leader mất mạng hoặc restart, instance khác được bầu. Vấn đề là **hai instance có thể tin mình là leader** trong một khoảng thời gian, đặc biệt khi hệ thống coordination bị partition.

Mô hình an toàn:

- Leader election xác định instance **nên** làm việc, giúp giảm tranh chấp.
- Mọi chuyển trạng thái quan trọng vẫn dùng **transaction/CAS/unique constraint/fencing**.
- Một step có `READY` chỉ cho phép một claim hợp lệ.
- Outbox event có ID ổn định và consumer chịu được duplicate.
- Resource-level side effect vẫn yêu cầu idempotency và kiểm version.

Không dùng biến `isLeader=true` trong bộ nhớ làm cơ chế duy nhất để bảo vệ dữ liệu. Nếu phối hợp qua lock có TTL, cần hiểu stale-owner hazard và token tăng đơn điệu.

### Kiểm soát concurrent scheduler khi mở successor

Giả sử hai bước độc lập `CreateRepo` và `CreateNamespace` hoàn thành cùng lúc, cả hai scheduler kiểm tra bước `Deploy`. Phải bảo đảm `Deploy` chỉ chuyển từ `BLOCKED` sang `READY` **khi tất cả dependencies đều SUCCEEDED**, và outbox event mở khóa không dẫn đến hai side effect.

Trong PostgreSQL, có thể lock job/successor row hoặc dùng conditional update trong transaction phù hợp. Nếu cả hai scheduler publish `StepReady`, worker claim có điều kiện vẫn phải ngăn tác động trùng. Đừng đánh giá dependencies ở một process rồi ghi trạng thái ở process khác không có version guard.

## 16. Khôi phục giữa lúc nâng cấp workflow, template hoặc schema

Một job có thể bắt đầu từ hôm qua bằng workflow version 3, đang chờ phê duyệt, trong khi đội platform triển khai version 4. Nếu coordinator mới chỉ hiểu tên step và output của version 4, job cũ có thể bị kẹt hoặc bị chạy sai.

Các loại phiên bản nên lưu:

| Phiên bản/tham chiếu | Lý do phải giữ | Rủi ro nếu không giữ |
| --- | --- | --- |
| `workflow_version` | DAG, điều kiện chuyển bước, loại activity | Handler cũ bị xóa làm job không resume |
| `template_commit` / `template_version` | Repository hoặc manifest cần tái lập | Restart tạo ra service với template khác |
| `step_input_schema_version` | Giải mã input cũ | Worker mới parse sai hoặc mất trường |
| `output_schema_version` | Đọc kết quả step cũ | Successor không hiểu output |
| `event_schema_version` | Nhận callback/outbox phát từ bản cũ | Consumer mới bỏ/hỏng message |
| `policy_decision_ref` | Giữ giải thích/audit khi job được tiếp nhận | Không biết vì sao operation từng được cho phép |
| **Policy hiện hành** | Kiểm tra lại quyền khi thực thi | Tiếp tục làm tác động đã bị cấm |

Có hai nhiệm vụ đồng thời:

1. **Giữ ý định và dữ liệu lịch sử** đúng như đã commit để có thể tái dựng.
2. **Áp kiểm tra an toàn hiện tại** trước side effect đặc quyền vì quyền và chính sách có thể thay đổi khi job đang chờ.

Với workflow engine có deterministic replay, thay đổi thứ tự nhánh hoặc activity có thể làm replay history cũ không còn tương thích. Cần versioning/patching/migration theo khả năng engine; không được tùy tiện thay mã orchestration đang gắn với job cũ. Với bộ điều phối tự xây, cần giữ handler cũ hoặc migration có kiểm tra cho các `step_type` đang tồn tại.

### Lược đồ nâng cấp không được làm mất job cũ

Một triển khai rolling upgrade có thể tồn tại worker cũ và worker mới cùng lúc. Schema database phải có giai đoạn **expand → migrate → contract** hoặc cách tương thích đã kiểm chứng. Chỉ xóa field/handler sau khi không còn job cũ phụ thuộc, hoặc có migration/revision và điều kiện kiểm toán rõ.

## 17. Bảo mật khi worker được phục hồi bằng quyền mới

Một job đã được tiếp nhận dưới quyền người dùng hôm qua không nên có quyền mặc định hôm nay chỉ vì workflow còn trong database. Khi restart, worker mới có workload identity và quyền thực thi khác. Phải kiểm tra:

- **Tenant/service owner hiện tại** từ catalog/nguồn tin cậy.
- **Policy/environment hiện tại** với production, registry, quota và cloud account.
- **Approval** còn thời hạn, đúng scope và người phê duyệt.
- **Resource mapping** có còn thuộc cùng cluster/namespace/account hay đã đổi.
- **Worker identity** chỉ có quyền tối thiểu phù hợp loại activity.
- **Secret references** được lấy lại từ secret manager; không lưu token vào workflow history.
- **Re-drive** một job cũ chỉ sau authorization và kiểm tra side effect hiện trạng.

Nếu policy engine không phản hồi, worker không được tự suy ra `ALLOW` chỉ vì job đã tồn tại. Hợp đồng platform có thể chọn fail-closed và retry có giới hạn cho chính bước kiểm policy; với tác động đặc quyền phải giữ ranh giới an toàn.

### Tenant isolation qua mọi lần restore/replay

Một callback hoặc queue message đến muộn có thể mang `jobId` hợp lệ nhưng trỏ tới resource đã chuyển owner. Worker không tin dữ liệu tenant do message tự khai; đối chiếu job store, catalog và provider request correlation. Mọi API đọc operation cũng phải phân quyền; biết ID không đủ để xem log, secret reference hoặc thông tin resource của tenant khác.

## 18. Phân biệt worker recovery, scheduler recovery và disaster recovery

Các loại sự cố có phạm vi và bảo đảm khác nhau:

| Cấp sự cố | Điều có thể vẫn còn | Phương án xử lý |
| --- | --- | --- |
| **Worker process restart** | DB, broker, scheduler và provider hoạt động | Lease expiry/reclaim, đối soát side effect, tiếp tục attempt |
| **Scheduler restart/leader failover** | Worker và DB có thể vẫn chạy | Reconcile trạng thái `READY/RETRY_WAIT`, outbox, orphan jobs, leader fencing |
| **Broker restart/outage** | DB vẫn chứa job/outbox | Phục hồi relay/dispatch, chấp nhận redelivery, kiểm queue backlog |
| **API/control plane restart** | Job store bền vững | Tiếp nhận lại từ idempotency key, load operation state, tiếp tục scheduler |
| **DB failover ngắn** | Dữ liệu đã commit tùy cấu hình replication | Retry transaction có kiểm soát, tránh đoán commit có thất bại hay không |
| **DB mất dữ liệu phải restore backup** | Có thể thiếu một phần commit mới | Dùng RPO/RTO thực tế, reconcile provider inventory, đối chiếu outbox/inbox và xử lý resource mồ côi |
| **Region/cluster outage** | Có thể mất cả broker/DB hoặc hệ thống đích | Kế hoạch DR, replication, runbook, kiểm thứ tự khôi phục và ownership |

**Restart recovery không đồng nghĩa disaster recovery.** Nếu database bị mất dữ liệu đã commit, không thể hứa job trạng thái “không mất” chỉ bằng cách khởi động lại worker. Cần backup, replica, khả năng restore, đối soát với provider và cam kết Recovery Point Objective (RPO) rõ.

Hai chỉ tiêu tham khảo:

- **RTO (Recovery Time Objective):** thời gian mục tiêu để dịch vụ/khả năng điều phối hoạt động lại sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu/thời gian commit có thể mất chấp nhận được khi phục hồi từ backup/replica.

Một IDP có thể đặt **mục tiêu** recovery scheduler trong vài phút và RPO thấp cho job store, nhưng con số phải dựa vào yêu cầu tổ chức, cơ chế replication và các bài thử thực tế; đây không phải cam kết mặc định.

## 19. Trạng thái hiển thị cho developer khi có restart

Người dùng không nên nhận thông báo “Create service failed” chỉ vì worker Pod restart. Một API trạng thái nên cho biết công việc vẫn được ghi nhận bền vững và đang tiếp tục ở bước nào.

Ví dụ tiếp nhận:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-71
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_billing_71
Content-Type: application/json

{"operationId":"op_billing_71","status":"ACCEPTED"}
~~~

Khi service restart, operation có thể có phản hồi:

~~~json
{
  "operationId": "op_billing_71",
  "status": "RUNNING",
  "phase": "Verifying namespace provisioning",
  "currentStep": "ensure_namespace",
  "recovery": {
    "inProgress": true,
    "reasonCode": "WORKER_RESTARTED",
    "userAction": "NONE"
  },
  "resources": [
    {
      "type": "Repository",
      "ref": "git/billing-api",
      "status": "CONFIRMED"
    }
  ],
  "links": {"self": "/v1/operations/op_billing_71"}
}
~~~

Đây là **contract minh họa**, không phải một chuẩn bắt buộc. Không nhất thiết hiển thị chi tiết kỹ thuật như `fencing_token` cho developer; nhưng cần cho biết **đang xác minh, tự retry hay cần người dùng/đội platform hành động**.

### Ngữ nghĩa các trạng thái hữu ích

| Trạng thái công khai | Ý nghĩa | Điều developer nên làm |
| --- | --- | --- |
| `ACCEPTED` | Yêu cầu đã được commit | Theo dõi operation ID |
| `QUEUED` | Đang chờ worker/slot | Không gửi lại yêu cầu mới |
| `RUNNING` | Một bước đang thực thi hợp lệ | Xem bước hiện tại |
| `RECOVERING` / `VERIFYING` | Đang đối chiếu trạng thái sau gián đoạn | Theo dõi, tránh tạo tài nguyên trùng |
| `RETRY_WAIT` | Đã ghi thời điểm retry tạm thời | Xem `nextRetryAt` |
| `WAITING_APPROVAL` | Đang chờ quyết định hợp lệ | Người có quyền approve theo quy trình |
| `PARTIAL_ACTION_REQUIRED` | Có side effect nhưng phải sửa/quyết định | Xem inventory và hướng dẫn |
| `NEEDS_PLATFORM_ACTION` | Hết đường tự phục hồi hoặc kết quả không rõ | Theo dõi mã điều tra/runbook |
| `SUCCEEDED` | Đã đạt điều kiện cuối được hứa | Dùng repository/service/URL tương ứng |

Đừng hiển thị “99% hoàn thành” chỉ vì nhiều bước đã xong; một bước provisioning có thể kéo dài hơn tất cả bước trước. Đừng chuyển operation `SUCCEEDED` về `RUNNING` vì một callback cũ đến sau restart; xử lý event/attempt/version có điều kiện.

## 20. Observability và cảnh báo dành riêng cho recovery

Một nền tảng có thể restart nhiều lần mà không mất job, nhưng nếu mất hàng giờ mới tiếp tục thì trải nghiệm vẫn kém. Cần đo **thời gian và chất lượng phục hồi**, không chỉ đếm số Pod đã Ready.

| Chỉ số | Câu hỏi vận hành | Dấu hiệu bất thường |
| --- | --- | --- |
| `worker_restarts_total` | Worker có restart thường xuyên không? | OOM, liveness loop |
| `recovery_candidates_total{state}` | Có bao nhiêu step cần phục hồi theo state? | Backlog tăng sau sự cố |
| `expired_leases_total` | Bao nhiêu attempt bị mất quyền giữa chừng? | Worker chậm, pause/network partition |
| `lease_takeover_total` | Có bao nhiêu lần worker mới takeover? | Pod churn hoặc timeout cấu hình quá ngắn |
| `stale_results_rejected_total` | Bao nhiêu kết quả từ fence/attempt cũ bị chặn? | Race và hồi đáp muộn |
| `outbox_publish_lag_seconds` | Commit rồi bao lâu event mới vào broker? | Relay ngừng hoặc broker nghẽn |
| `ready_step_age_seconds` | Bước READY chờ bao lâu? | Scheduler thiếu năng lực |
| `retry_due_age_seconds` | Timer đến hạn nhưng chưa xử lý bao lâu? | Recovery queue chậm |
| `orphan_jobs_detected_total` | Job RUNNING nhưng không step tiến triển | Quên tín hiệu, logic kẹt |
| `ambiguous_side_effects_total` | Bao nhiêu effect đang VERIFYING? | Rủi ro tài nguyên trùng/mồ côi |
| `signal_inbox_age_seconds` | Callback/approval đã nhận nhưng chưa áp lâu bao nhiêu? | Executor dừng hoặc incompatibility |
| `workflow_recovery_duration_seconds` | Từ sự cố đến lúc job tiếp tục mất bao lâu? | Không đạt recovery SLO |
| `time_to_first_deploy_seconds` | Developer nhận kết quả dùng được khi nào? | Tác động sản phẩm |

Metric labels nên có cardinality thấp (`step_type`, `source`, `environment`, `error_code`), không đặt `jobId`, `operationId` hoặc tên người dùng làm label. ID chi tiết phù hợp với trace/log có phân quyền.

Log có cấu trúc nên lưu `correlationId`, `jobId`, `stepKey`, `attemptId`, `fence`, `previousState`, `newState`, `recoveryReason`, `resourceRef`, `policyDecisionRef` và mốc thời gian. Không log token, kubeconfig, credentials hay dữ liệu nhạy cảm trong payload.

### Alert phải phản ánh job kẹt thật

Một Pod restart đơn lẻ không cần tự động tạo incident nếu job resume đúng và thời gian nằm trong SLO. Các tín hiệu đáng cảnh báo hơn gồm:

- Job `RUNNING` lâu nhưng không có lease hợp lệ, step chờ hoặc kế hoạch recovery.
- Step `READY`/`RETRY_WAIT` đến hạn lâu nhưng chưa dispatch.
- Signal inbox tồn đọng khi executor có vẻ khỏe.
- `VERIFYING` kéo dài với side effect có nguy cơ tốn tiền hoặc mở rộng quyền.
- Outbox lag kéo dài và nhiều job ngừng tiến triển.
- Mismatch giữa job store và resource inventory.

Đây là cách ưu tiên **khả năng hoàn tất self-service** thay vì chỉ theo dõi trạng thái container.

## 21. Runbook kiểm tra sau một lần restart có sự cố

Một runbook thực tế nên bắt đầu bằng **đọc trạng thái và bằng chứng**, không phải “retry all”.

### Bước 1: Xác nhận phạm vi gián đoạn

Xác định worker restart đơn lẻ, leader scheduler failover, broker outage hay DB failover. Kiểm tra số job bị ảnh hưởng và tuổi backlog, tránh giả định mọi job đều chết.

### Bước 2: Xác minh nguồn chân lý

Kiểm tra database/workflow history có thể đọc/ghi và schema tương thích. Với một operation cụ thể, lấy request snapshot, version, job status, step status, attempt/lease và `external_op_key`.

### Bước 3: Phân loại step theo state

- `SUCCEEDED`: giữ kết quả, không chạy lại.
- `READY`: dispatch qua claim có điều kiện.
- `RETRY_WAIT`: xử lý khi đến hạn và còn policy/budget.
- `RUNNING` lease còn hiệu lực: tránh takeover sớm.
- `RUNNING` lease quá hạn: bắt đầu recovery và đối soát.
- `WAITING_EXTERNAL`: tìm pending signal/approval/timeout.
- `VERIFYING`: tra provider, không tạo lại mù.
- `FAILED` hoặc `PARTIAL`: chỉ re-drive với quyết định nghiệp vụ hợp lệ.

### Bước 4: Kiểm tra side effect và quyền

Đọc resource ID, owner, generation, trạng thái thật của Git/CI/cloud/Kubernetes. Xác minh tenant, approval hiện tại, quota và ranh giới quyền. Với resource có dữ liệu, không xóa chỉ để “dọn job kẹt”.

### Bước 5: Resume có kiểm soát

Dùng scheduler/inbox/outbox chính thức, không gửi thẳng command đặc quyền bỏ qua authorization. Chỉ xử lý bước đủ điều kiện, giới hạn batch/rate và lưu kết quả bằng fencing.

### Bước 6: Xác minh từ góc nhìn developer

Operation API hiển thị bước hiện tại, lý do chờ và hành động tiếp theo. Nếu đã `SUCCEEDED`, xác minh URL/resource thực sự dùng được theo contract. Nếu phải can thiệp, cung cấp resource inventory, correlation ID và owner điều tra.

### Bước 7: Ghi lại học được

Đánh giá nguyên nhân restart, số job được khôi phục, những callback muộn, thời gian hồi phục, rủi ro idempotency và thay đổi cần thiết trong runbook/chaos tests.

## 22. Kiểm thử chaos và fault injection ở đúng điểm ranh giới

Để khẳng định hệ thống có thể phục hồi, cần **chủ động tạo sự cố** trong môi trường kiểm thử an toàn. Không chỉ chạy happy path.

| Tình huống thử | Kết quả bắt buộc |
| --- | --- |
| Kill API ngay trước transaction commit | Không nhận job giả thành công; client xử lý idempotency đúng |
| Kill API ngay sau commit trước HTTP response | Gửi lại cùng key/payload trả operation cũ |
| Kill relay sau publish trước `published_at` | Event bị phát lại nhưng không chạy trùng side effect |
| Kill worker sau claim trước provider call | Lease hết hạn và bước được khôi phục an toàn |
| Kill worker sau tạo repository trước commit result | Recovery tra repo hiện có, không tạo thêm repo |
| Kill worker sau commit `SUCCEEDED` trước ACK | Broker redelivery không chạy lại bước |
| Kill worker khi bước `RETRY_WAIT` | Retry không xảy ra trước `nextRunAt` |
| Kill scheduler khi vừa mở successor `READY` | Outbox/scan khôi phục dispatch |
| Tắt toàn bộ worker và scheduler, giữ DB/broker | Bật lại tiếp tục đúng bước từ durable state |
| Provider gửi approval trong lúc executor dừng | Event được lưu và áp sau restart, không bị mất |
| Callback đến trước khi step chuyển `WAITING_EXTERNAL` | Ingress lưu bền và áp khi đủ điều kiện |
| Callback duplicate/late attempt | Inbox/version chặn ghi sai; evidence được giữ |
| Lease A hết nhưng A vẫn sống, B takeover | A không ghi job store bằng fence cũ; side effect được bảo vệ/đối soát |
| Kubernetes patch thành công nhưng response timeout | Recovery quan sát đúng generation, không patch mù |
| DB restart/failover khi outbox transaction commit | Phân biệt commit đã/ chưa xảy ra, không phát intent trùng nghiệp vụ |
| Scheduler có hai leader trong thời gian ngắn | Conditional transitions/unique keys giữ tính đúng |
| Workflow code nâng cấp khi job cũ đang chờ | Job cũ resume bằng handler/schema tương thích |
| Policy bị thu hồi trước khi worker resume | Không thực hiện side effect đặc quyền dù job cũ còn |
| Queue backlog lớn sau restart | Recovery dàn tải; provider không bị retry storm |
| Cancel giữa recovery | Không phát hoạt động mới trái cancellation; effects cũ được reconcile |
| Backup restore làm mất một phần job state | Phát hiện khoảng RPO, đối chiếu resource inventory, không tuyên bố zero data loss |

**Tiêu chí PASS** phải dựa trên trạng thái job và provider thật, không chỉ “Pod lên lại” hoặc “không có exception”. Mỗi kịch bản cần kiểm tra số resource được tạo, version/owner, event đã xử lý, audit và UX của operation.

### Tự đánh giá

**Câu hỏi 1.** Worker đã commit `step=SUCCEEDED` nhưng chết trước ACK message. Khi broker giao lại, có được chạy lại step không?  
**Đáp án:** Không. Consumer kiểm tra trạng thái bền vững/inbox; nếu step đã thành công đúng intent thì ACK message trùng, không phát lại side effect.

**Câu hỏi 2.** Một worker bị mất mạng sau khi gửi `CreateDatabase`. Lease hết hạn, worker mới nhận việc. Có nên gọi `CreateDatabase` ngay?  
**Đáp án:** Không. Kết quả có thể chưa rõ. Dùng operation key/provider request ID để đối soát; chỉ retry nếu an toàn hoặc provider có idempotency phù hợp.

**Câu hỏi 3.** Scheduler restart sau 10 phút downtime; 5.000 bước `RETRY_WAIT` đều đến hạn. Có nên phát ngay 5.000 lần retry?  
**Đáp án:** Không. Cần giới hạn batch, per-provider rate, per-tenant fairness, jitter, deadline và health của dependency; job quá hạn phải được xử lý đúng thay vì retry mù.

**Câu hỏi 4.** Người dùng approve trong khi workflow executor đang không hoạt động. Làm gì để không mất approval?  
**Đáp án:** Ingress xác thực/phân quyền và commit signal vào durable inbox trước ACK; executor xử lý lại sau khi restart, có chống trùng/version/approval checks.

**Câu hỏi 5.** Tại sao leader election chưa đủ để bảo đảm chỉ một scheduler xử lý job?  
**Đáp án:** Có thể split brain hoặc failover chồng lấn; cần transaction/CAS/fencing trên dữ liệu và idempotency của downstream.

**Câu hỏi 6.** DB được restore từ backup cũ nhưng cloud provider đã tạo nhiều resource sau thời điểm backup. Restart worker có tự giải quyết được không?  
**Đáp án:** Không bảo đảm. Đây là vấn đề disaster recovery/RPO; cần đối chiếu provider inventory và operation keys, xác định missing commits và tài nguyên mồ côi trước khi tiếp tục.

## 23. Checklist đưa cơ chế recovery vào vận hành

1. **Tiếp nhận bền vững:** chỉ trả `202` sau commit job và outbox; idempotency key chống client gửi lại.
2. **Lưu tất cả quyết định cần resume:** request snapshot, workflow version, DAG, step status, attempts, lease/fence, deadlines, retry time, effect key và outputs.
3. **Không dựa vào RAM:** worker không giữ trạng thái duy nhất; timer, approval/callback và retry đều có lưu trữ bền vững.
4. **Claim có điều kiện:** trạng thái và lease/fencing quyết định worker nào được ghi; redelivery không đồng nghĩa tạo attempt mới.
5. **Phân loại side effect sau crash:** gửi chưa, chắc đã áp, chưa rõ; `UNKNOWN_OUTCOME` cần đối soát trước retry.
6. **Ghi transaction/outbox đúng ranh giới:** commit step state cùng quyết định mở successor; relay/consumer chịu được duplicate.
7. **Inbox và signal recovery:** chấp nhận callback sớm/trùng/muộn, đúng correlation/tenant/attempt/version.
8. **Scheduler reconciliation:** scan `READY, RETRY_WAIT, RUNNING expired, WAITING_EXTERNAL, VERIFYING`, phát hiện orphan và xử lý batch.
9. **Giới hạn catch-up:** quota, rate, backoff, jitter, deadline và circuit breaker để restart không gây sự cố mới.
10. **HA không đánh đổi correctness:** leader election bổ trợ, không thay thế DB CAS/unique constraints và fencing.
11. **Graceful shutdown nhưng chịu được crash đột ngột:** drain là tối ưu; mất process bất ngờ phải vẫn resume được.
12. **Versioning và migration:** workflow/template/input/output/event schemas tương thích với job đang chạy.
13. **Recheck policy khi resume:** quyền, approval, resource mapping và tenant isolation được xác minh trước side effect đặc quyền.
14. **Quan sát recovery:** lag, lease takeover, stale writes, orphan jobs, ambiguous effects, RTO/RPO và time-to-ready.
15. **Chaos tests định kỳ:** kill tại mọi điểm commit/ACK/provider call, callback during downtime, split brain, restart storm, DB failover.

## Ghi nhớ

**Khôi phục không phải “chạy lại từ đầu”.** Một IDP có thể tiếp tục sau khi worker hoặc dịch vụ điều phối restart nếu ý định, trạng thái bước, lịch retry, tín hiệu chờ và bằng chứng side effect đều được lưu bền vững. Sau sự cố, scheduler xác định bước đủ điều kiện; worker claim có lease/fencing; activity đối soát provider khi kết quả không rõ; outbox/inbox giúp phát và nhận tín hiệu không mất việc; policy và phiên bản ý định được kiểm tra lại trước tác động đặc quyền.

Thiết kế tốt không hứa mọi thông điệp chỉ được giao một lần hay mọi tiến trình sẽ luôn shutdown êm. Nó bảo đảm **có thể xác minh đã làm đến đâu, tiếp tục đúng việc, không tạo tài nguyên trùng ngoài kiểm soát, và giải thích tiến trình cho developer**. Đó là nền tảng để các lộ trình self-service của Internal Developer Platform vừa bền bỉ trước sự cố vừa an toàn trong vận hành.
