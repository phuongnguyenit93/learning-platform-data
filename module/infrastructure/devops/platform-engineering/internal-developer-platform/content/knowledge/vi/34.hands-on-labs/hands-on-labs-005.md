# Cấp môi trường và tài nguyên phụ trợ bằng công việc có trạng thái bền vững

## 1. Mục tiêu của lab

Trong lab này, bạn sẽ thiết kế và triển khai một workflow cấp môi trường staging cho một service. Request được tiếp nhận qua self-service API, lưu trạng thái bền vững, đưa vào hàng đợi, thực thi qua worker và provider adapters, rồi trả kết quả có thể tra cứu cho developer.

Một environment có thể gồm namespace, quota, network policy, workload identity, database/schema, queue/topic, secret references, DNS và cấu hình observability. Việc tạo các tài nguyên này có thể mất vài giây đến vài phút, phụ thuộc nhiều provider và có thể thất bại một phần. Vì vậy, API không nên giữ kết nối HTTP mở cho tới khi mọi bước hoàn tất. API nhận yêu cầu, tạo operation record bền vững và trả operation ID; worker thực thi độc lập và cập nhật tiến độ.

Lab sử dụng một kiến trúc minh họa với PostgreSQL làm durable operation store, một message broker hoặc queue, workflow workers và provider adapters. Bạn có thể thay broker bằng dịch vụ queue hiện có của tổ chức. Để thử nghiệm an toàn, bắt đầu bằng mock provider hoặc tài khoản sandbox có quota và quyền giới hạn.

Sau lab, bạn có thể:

1. Thiết kế API bất đồng bộ trả về operation ID.
2. Xây state machine có trạng thái, transition và audit rõ.
3. Bảo đảm idempotency khi client gửi lại request.
4. Dùng transactional outbox để không mất job giữa database và queue.
5. Xây worker có lease, heartbeat và recovery sau restart.
6. Tạo tài nguyên qua provider adapters với least privilege.
7. Xử lý retry, timeout, partial failure và compensation.
8. Áp policy, quota, approval và ownership trước side effects.
9. Theo dõi operation bằng correlation ID, logs, metrics và events.
10. Kiểm thử failure scenarios và chứng minh workflow có thể phục hồi.

**Kết quả cuối lab:** một developer có thể request môi trường staging, nhận operation ID ngay, theo dõi từng bước cấp tài nguyên, nhận thông tin endpoint/resource references khi hoàn tất và tra cứu được nguyên nhân cùng next action khi workflow thất bại.

## 2. Bối cảnh và bài toán

Một team muốn tạo môi trường staging cho service checkout-api. Quy trình thủ công hiện tại yêu cầu mở nhiều ticket:

- Platform team tạo namespace.
- Security/platform identity cấp workload identity.
- Data platform tạo database/schema.
- Messaging team tạo queue.
- Network team áp network policy.
- Developer tự cấu hình CI/CD và tìm endpoint.
- Operator cập nhật trạng thái trong ticket.

Các bước phụ thuộc nhau. Database có thể được tạo trước namespace; identity provider có thể timeout; queue API có thể trả rate limit. Nếu người dùng gửi lại request vì không thấy phản hồi, hệ thống có thể tạo duplicate resource.

Mục tiêu là biến chuỗi công việc này thành một operation có trạng thái và ownership rõ ràng.

### 2.1. User story

“Là developer thuộc team đã được cấp quyền, tôi muốn request một staging environment cho service của mình để nhận namespace, identity, database và queue theo profile được hỗ trợ mà không phải mở nhiều ticket riêng.”

### 2.2. Definition of done

Operation chỉ được đánh dấu SUCCEEDED khi:
- Service/team/owner đã được xác minh.
- Policy và quota đã được kiểm tra.
- Namespace và quota đã sẵn sàng.
- Workload identity được cấp theo scope.
- Database/schema và queue đã được provision.
- Secret references được tạo hoặc liên kết.
- Network policy và required labels đã áp dụng.
- Catalog có resource references và owner.
- Developer nhận endpoint/reference và hướng dẫn tiếp theo.
- Audit, telemetry và cleanup metadata được lưu.

Nếu một capability chưa thuộc scope lab, ghi rõ limitation và không giả vờ rằng environment đã hoàn chỉnh.

### 2.3. Phạm vi không thuộc lab

Lab không triển khai production migration, không tạo quyền admin toàn cloud account, không lưu secret values trong operation record và không dùng resource production. Không cần xây portal đầy đủ; API và CLI/test client là đủ để chứng minh workflow.

## 3. Kiến trúc cần xây

Một request đi qua API, durable store, outbox, queue, worker và adapters. Operation state được lưu trong database; queue chỉ đánh thức worker. Nếu message bị mất hoặc trùng, outbox dispatcher và reconciler có thể khôi phục.

~~~mermaid
flowchart TD
    Dev["Developer / CLI / Portal"] --> API["Self-service API"]
    API --> Auth["Identity, authorization, policy"]
    Auth --> DB["PostgreSQL: operations and outbox"]
    DB --> Dispatcher["Outbox dispatcher"]
    Dispatcher --> Queue["Durable queue"]
    Queue --> Worker["Workflow worker"]
    Worker --> Store["Operation state and event log"]
    Worker --> NS["Namespace adapter"]
    Worker --> Identity["Workload identity adapter"]
    Worker --> Data["Database adapter"]
    Worker --> MQ["Queue/topic adapter"]
    Worker --> Secrets["Secret reference adapter"]
    NS --> Providers["Cloud / Kubernetes / managed services"]
    Identity --> Providers
    Data --> Providers
    MQ --> Providers
    Secrets --> Providers
    Store --> Status["Status API / event stream"]
    Status --> Dev
    Reconciler["Recovery and reconciliation loop"] --> Store
    Reconciler --> Queue
~~~

### 3.1. Trách nhiệm từng thành phần

| Thành phần | Trách nhiệm |
| --- | --- |
| Self-service API | AuthN/AuthZ, validate input, idempotency, tạo operation |
| Policy evaluator | Kiểm tra eligibility, quota, region, profile và approvals |
| Operation store | Lưu trạng thái, request snapshot, step results và audit |
| Transactional outbox | Ghi message cùng transaction với operation |
| Dispatcher | Publish outbox records sang queue |
| Queue | Phân phối command; có thể deliver ít nhất một lần |
| Workflow worker | Thực hiện state transitions và step orchestration |
| Provider adapter | Gọi API provider với scope và contract chuẩn |
| Status API | Trả state/timeline/next action |
| Reconciler | Tìm operation kẹt, message thiếu và provider drift |

### 3.2. Queue không phải source of truth

Message có thể được redeliver, delayed hoặc xử lý sau restart. Database giữ trạng thái chuẩn. Message chỉ chứa operation ID, event/command ID và metadata tối thiểu để worker lấy operation hiện hành.

### 3.3. Worker không phụ thuộc browser session

Khi API trả 202 Accepted, client có thể đóng terminal hoặc browser. Workflow tiếp tục độc lập với session người dùng.

## 4. Prerequisites và môi trường thử nghiệm

Chuẩn bị một môi trường tách biệt có thể reset. Chọn implementation phù hợp với toolchain của tổ chức.

### 4.1. Thành phần tối thiểu

- PostgreSQL hoặc database hỗ trợ transaction và unique constraints.
- Durable queue hoặc broker có acknowledgement.
- Một API service.
- Một worker process.
- Mock provider hoặc sandbox provider APIs.
- Identity test principal và team fixture.
- Structured logging và metrics endpoint.
- Test client để submit và poll operation.

### 4.2. Provider lựa chọn

Có thể dùng Kubernetes namespace trong cluster sandbox, cloud resource APIs trong sandbox account hoặc mock adapters. Không cần dùng nhiều cloud providers. Một adapter giả lập có thể inject delay, timeout, duplicate response và partial failure để kiểm tra workflow.

### 4.3. Quyền truy cập

Tạo test principal chỉ có quyền request một profile staging trong một tenant. Worker identity cần quyền tối thiểu trên sandbox namespace/project. Không dùng personal admin credentials hoặc chia sẻ token qua chat.

### 4.4. Chuẩn bị fixtures

Tạo:
- Team: payments-dev.
- Service: checkout-api.
- Environment: staging.
- Profile: standard-staging.
- Quota: giới hạn namespace, CPU, memory và database size.
- Resource TTL: ví dụ 72 giờ cho môi trường lab.
- Approver: nếu profile yêu cầu approval.

### 4.5. Ghi lại baseline

Ghi latency request API, thời gian từng provider step, số retry, queue wait và số manual intervention. Bạn sẽ dùng các số liệu này khi kiểm thử failure scenarios.

## 5. Thiết kế request contract

API cần mô tả intent của developer, không cho client tự quyết định các quyền hoặc provider identifiers nhạy cảm.

### 5.1. Request mẫu

~~~http
POST /v1/environments HTTP/1.1
Authorization: Bearer <test-token>
Idempotency-Key: payments-dev-checkout-staging-001
Content-Type: application/json

{
  "serviceId": "payments/checkout-api",
  "environment": "staging",
  "profile": "standard-staging",
  "region": "ap-southeast-1",
  "resources": {
    "database": {
      "class": "small"
    },
    "queue": {
      "class": "standard"
    }
  },
  "requestedTtlHours": 72
}
~~~

Token chỉ là placeholder. Client không được tự gửi ownerTeamId, tenantId, privilegedRole hoặc cloud account credentials để backend tin cậy. Backend resolve những thông tin đó từ identity và registry.

### 5.2. Validation rules

- serviceId tồn tại và caller có quyền request.
- Environment thuộc tập được hỗ trợ.
- Profile được publish và chưa deprecated.
- Region nằm trong allowlist.
- Resource class được profile cho phép.
- TTL nằm trong policy bounds.
- Quota còn đủ hoặc có approval path.
- Resource names được chuẩn hóa và không xung đột.
- Input không chứa secret values.

### 5.3. Response 202 Accepted

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-01JQ8M7V
Content-Type: application/json

{
  "operationId": "op-01JQ8M7V",
  "status": "QUEUED",
  "serviceId": "payments/checkout-api",
  "environment": "staging",
  "statusUrl": "/v1/operations/op-01JQ8M7V",
  "submittedAt": "2026-12-01T09:00:00Z"
}
~~~

202 có nghĩa request đã được chấp nhận và operation record đã được lưu bền vững. Nó không có nghĩa tài nguyên đã được tạo hoặc service đã sẵn sàng.

### 5.4. Status endpoint

~~~http
GET /v1/operations/op-01JQ8M7V HTTP/1.1
Authorization: Bearer <test-token>
~~~

Response có thể gồm status, currentStep, progress summary, timestamps, retryability, safe error details, resource references, nextAction và links tới docs/runbook. Chỉ caller có quyền với tenant/service được xem operation.

## 6. Thiết kế operation state machine

State machine là hợp đồng giữa API, worker, status UI, operator và support. Mỗi transition phải có điều kiện, actor và timestamp.

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> AWAITING_APPROVAL
    VALIDATING --> QUEUED
    AWAITING_APPROVAL --> REJECTED
    AWAITING_APPROVAL --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    RUNNING --> COMPENSATING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> CANCELLING
    CANCELLING --> CANCELLED
    COMPENSATING --> FAILED
    COMPENSATING --> PARTIAL
    FAILED --> [*]
    REJECTED --> [*]
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    PARTIAL --> [*]
~~~

### 6.1. Ý nghĩa trạng thái

| State | Ý nghĩa |
| --- | --- |
| ACCEPTED | Operation record đã được lưu |
| VALIDATING | Đang kiểm tra input, identity và policy |
| AWAITING_APPROVAL | Chờ approval có thẩm quyền |
| QUEUED | Sẵn sàng được worker nhận |
| RUNNING | Worker đang thực hiện step |
| RETRY_WAIT | Step có thể retry sau backoff |
| CANCELLING | Đang dừng hoặc cleanup theo policy |
| COMPENSATING | Đang undo/reconcile các side effects |
| SUCCEEDED | Definition of done đã đạt |
| FAILED | Kết thúc thất bại, không tự retry |
| REJECTED | Bị từ chối trước khi thực thi |
| CANCELLED | Đã dừng theo semantics đã định nghĩa |
| PARTIAL | Còn tài nguyên hoặc side effects cần xử lý |

### 6.2. Phân biệt FAILED và PARTIAL

Nếu namespace đã tạo nhưng database provisioning thất bại và cleanup không hoàn tất, operation không nên báo FAILED như thể không có side effects. Dùng PARTIAL hoặc trạng thái tương đương có remediation owner.

### 6.3. Transition có guard

Ví dụ RUNNING → SUCCEEDED chỉ hợp lệ khi tất cả required steps đạt definition of done. Worker phải kiểm tra current state/version trước khi ghi transition để tránh stale worker ghi đè kết quả mới.

### 6.4. State version

Mỗi update tăng version hoặc dùng optimistic concurrency. Worker chỉ update khi version hiện tại khớp version đã đọc; conflict cần reload và quyết định lại.

### 6.5. Terminal state

SUCCEEDED, FAILED, REJECTED, CANCELLED và PARTIAL có semantics khác nhau. PARTIAL có thể cần remediation workflow riêng; không xóa operation history khi kết thúc.

## 7. Thiết kế durable data model

Operation record cần đủ thông tin để worker tiếp tục sau restart mà không phụ thuộc memory process.

### 7.1. Bảng operations

~~~sql
CREATE TABLE operations (
    operation_id        text PRIMARY KEY,
    tenant_id           text NOT NULL,
    service_id          text NOT NULL,
    requester_id        text NOT NULL,
    operation_type      text NOT NULL,
    idempotency_key     text NOT NULL,
    request_hash        text NOT NULL,
    request_json        jsonb NOT NULL,
    status              text NOT NULL,
    current_step        text,
    state_version       bigint NOT NULL DEFAULT 1,
    attempt_count       integer NOT NULL DEFAULT 0,
    submitted_at        timestamptz NOT NULL DEFAULT now(),
    started_at          timestamptz,
    completed_at        timestamptz,
    next_attempt_at     timestamptz,
    lease_owner         text,
    lease_expires_at    timestamptz,
    last_error_code     text,
    last_error_safe     text,
    correlation_id      text NOT NULL,
    expires_at          timestamptz,
    UNIQUE (tenant_id, requester_id, operation_type, idempotency_key)
);
~~~

### 7.2. Bảng operation_steps

~~~sql
CREATE TABLE operation_steps (
    operation_id       text NOT NULL REFERENCES operations(operation_id),
    step_name          text NOT NULL,
    step_order         integer NOT NULL,
    status             text NOT NULL,
    attempt_count      integer NOT NULL DEFAULT 0,
    provider           text,
    external_ref       text,
    input_hash         text,
    result_json        jsonb,
    started_at         timestamptz,
    completed_at       timestamptz,
    last_error_code    text,
    PRIMARY KEY (operation_id, step_name)
);
~~~

Không lưu secret values trong result_json. Lưu secret reference hoặc provider handle có quyền truy cập giới hạn.

### 7.3. Bảng operation_events

~~~sql
CREATE TABLE operation_events (
    event_id          bigserial PRIMARY KEY,
    operation_id      text NOT NULL REFERENCES operations(operation_id),
    event_type        text NOT NULL,
    from_state        text,
    to_state          text,
    actor_type        text NOT NULL,
    actor_id          text,
    event_json        jsonb NOT NULL DEFAULT '{}',
    occurred_at       timestamptz NOT NULL DEFAULT now()
);
~~~

Event log giúp dựng timeline và audit. Không sửa lịch sử event; correction nên là event mới.

### 7.4. Bảng outbox

~~~sql
CREATE TABLE outbox (
    outbox_id         bigserial PRIMARY KEY,
    message_id        text NOT NULL UNIQUE,
    aggregate_id      text NOT NULL,
    event_type        text NOT NULL,
    payload_json      jsonb NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    published_at      timestamptz,
    publish_attempts  integer NOT NULL DEFAULT 0
);
~~~

### 7.5. Index và retention

Tạo index cho status/next_attempt_at, lease_expires_at, tenant/service và outbox published_at. Retention phải theo audit, privacy và operational policy. Không xóa operation còn partial resources hoặc remediation chưa xong.

## 8. Idempotency: chống duplicate request và duplicate side effects

Client có thể timeout sau khi server đã lưu operation. Khi gửi lại request, server cần nhận ra đây là cùng một ý định.

### 8.1. Idempotency key

Key được scope theo tenant, requester, operation type và endpoint/action. Không dùng một key toàn cục cho mọi user.

### 8.2. Request hash

Tính hash từ canonicalized request body và context được phép. Nếu cùng key nhưng payload hash khác, trả CONFLICT; không âm thầm dùng payload mới.

### 8.3. Behavior mong đợi

| Trường hợp | Kết quả |
| --- | --- |
| Key mới | Tạo operation |
| Cùng key, cùng payload | Trả lại operation ID cũ |
| Cùng key, payload khác | 409 Conflict |
| Request đầu đang chạy | Trả operation hiện tại |
| Request đầu đã thành công | Trả kết quả operation cũ |
| Key hết retention window | Theo policy, có thể xem là request mới |

### 8.4. Provider-level idempotency

Idempotency ở API không đủ nếu worker gọi provider hai lần. Mỗi step cần deterministic resource name hoặc provider idempotency token, external reference và reconciliation logic.

### 8.5. Ambiguous timeout

Nếu provider tạo resource nhưng response bị mất, worker không được kết luận chắc chắn rằng create thất bại. Trước retry, query provider theo deterministic tag/name/operation reference để tìm resource đã được tạo.

## 9. Transactional outbox: không để mất job

Một lỗi phổ biến là commit operation vào database rồi publish queue message; nếu process chết giữa hai thao tác, operation bị kẹt ở QUEUED mà không có message.

### 9.1. Atomic write

Trong một transaction:
1. Insert operation.
2. Insert initial event.
3. Insert outbox message.
4. Commit.

Nếu transaction rollback, cả operation và outbox đều không tồn tại.

### 9.2. API pseudocode

~~~python
def submit_environment(request, principal):
    context = authorize_and_resolve_context(request, principal)
    normalized = validate_and_normalize(request, context)
    key = require_idempotency_key()
    request_hash = stable_hash(normalized)

    with database.transaction():
        existing = find_by_idempotency_scope(
            context.tenant_id, principal.id, key
        )
        if existing:
            if existing.request_hash != request_hash:
                raise Conflict("IDEMPOTENCY_KEY_REUSED")
            return existing

        operation = create_operation(
            context=context,
            request=normalized,
            request_hash=request_hash,
            status="ACCEPTED"
        )
        append_event(operation, "OPERATION_ACCEPTED")
        insert_outbox(
            message_id=operation.operation_id + ":start",
            aggregate_id=operation.operation_id,
            event_type="START_ENVIRONMENT",
            payload={"operationId": operation.operation_id}
        )
    return operation
~~~

Pseudocode minh họa transaction boundary. Việc xử lý unique constraint race phải dựa trên database constraint và retry/read existing record sau conflict.

### 9.3. Dispatcher

Dispatcher đọc outbox record chưa publish, publish message, rồi đánh dấu published. Nếu crash sau publish nhưng trước khi đánh dấu, message có thể được gửi lại; consumer vẫn phải idempotent.

### 9.4. Queue semantics

Thiết kế theo at-least-once delivery. Không dựa vào giả định message chỉ được giao đúng một lần. Deduplicate bằng message ID/operation state và step idempotency.

### 9.5. Outbox monitoring

Theo dõi oldest unpublished record, publish attempts, queue lag và poison messages. Outbox backlog tăng liên tục là dấu hiệu workflow không còn nhận request đúng SLA.

## 10. Worker lifecycle: lease, heartbeat và recovery

Worker có thể crash, bị deploy lại hoặc mất kết nối provider. Lease giúp worker khác tiếp quản operation sau khi lease hết hạn.

### 10.1. Claim operation

Worker atomically claim một operation QUEUED/RETRY_WAIT đủ điều kiện, gán lease_owner và lease_expires_at. Không để hai worker cùng sở hữu một operation tại cùng thời điểm nếu chưa có concurrency guard.

### 10.2. Heartbeat

Trong lúc chạy step dài, worker gia hạn lease. Nếu không heartbeat trước lease expiry, operation có thể được worker khác claim. Step side effects vẫn cần idempotency vì lease không bảo đảm worker cũ đã dừng ngay lập tức.

### 10.3. Checkpoint

Sau mỗi step:
- Ghi step status.
- Ghi external reference.
- Ghi output metadata an toàn.
- Append event.
- Cập nhật current_step/state_version.

Khi restart, worker đọc checkpoint và tiếp tục từ step chưa hoàn tất.

### 10.4. Worker pseudocode

~~~python
def process_operation(operation_id, worker_id):
    operation = claim_with_lease(operation_id, worker_id)
    if operation is None:
        return

    try:
        for step in ordered_steps(operation):
            current = reload_operation(operation_id)
            if current.status in TERMINAL_STATES:
                return
            if step_already_succeeded(operation_id, step.name):
                continue

            renew_lease(operation_id, worker_id)
            mark_step_running(operation_id, step.name)

            result = execute_idempotently(
                operation=current,
                step=step,
                provider_key=step_key(operation_id, step.name)
            )
            persist_step_result(operation_id, step.name, result)
            append_step_event(operation_id, step.name, "STEP_SUCCEEDED")

        verify_definition_of_done(operation_id)
        transition(operation_id, "SUCCEEDED")
    except RetryableError as error:
        schedule_retry(operation_id, classify(error))
    except PartialFailure as error:
        begin_compensation_or_mark_partial(operation_id, error)
    except Exception as error:
        fail_safely(operation_id, error)
    finally:
        release_lease_if_owned(operation_id, worker_id)
~~~

Code chỉ là pseudocode: cần transaction và concurrency control quanh claim, transition, checkpoint và lease.

### 10.5. Stale worker

Worker cũ có thể tiếp tục sau khi lease hết hạn do network partition. Mỗi write phải kiểm tra lease owner/version; provider action cần idempotency và fencing token nếu provider hỗ trợ.

## 11. Chia workflow thành các provisioning steps

Tách một environment thành các bước nhỏ có dependency rõ ràng. Không tạo một script dài không có checkpoint.

### 11.1. Step plan mẫu

| Order | Step | Dependency | Kết quả |
| ---: | --- | --- | --- |
| 1 | Validate service and owner | None | Verified identity |
| 2 | Evaluate policy and quota | Step 1 | Approved plan |
| 3 | Create namespace/project | Step 2 | Namespace reference |
| 4 | Apply quota and network policy | Step 3 | Guardrails ready |
| 5 | Create workload identity | Step 3 | Identity reference |
| 6 | Create database/schema | Step 2 | Database reference |
| 7 | Create queue/topic | Step 2 | Queue reference |
| 8 | Create secret references | Steps 5-7 | Secret handles |
| 9 | Register catalog resources | Steps 3-8 | Catalog links |
| 10 | Verify and publish result | Step 9 | Environment ready |

### 11.2. Dependency graph

~~~mermaid
flowchart TD
    Validate["Validate service and owner"] --> Policy["Policy and quota"]
    Policy --> Namespace["Create namespace"]
    Namespace --> Guardrails["Apply quota and network policy"]
    Namespace --> Identity["Create workload identity"]
    Policy --> Database["Create database/schema"]
    Policy --> Queue["Create queue/topic"]
    Identity --> SecretRefs["Create secret references"]
    Database --> SecretRefs
    Queue --> SecretRefs
    Guardrails --> Catalog["Register resource references"]
    SecretRefs --> Catalog
    Catalog --> Verify["Verify environment"]
~~~

### 11.3. Parallelism có giới hạn

Database và queue có thể được provision song song sau policy approval. Nhưng concurrency phải giới hạn theo tenant, provider quota và rate limits. Không chạy tất cả step đồng thời nếu có dependency hoặc capacity constraints.

### 11.4. Step contract

Mỗi step định nghĩa:
- Input/output schema.
- Preconditions.
- Provider identity/scope.
- Idempotency key.
- Timeout.
- Retry classification.
- Compensation behavior.
- Audit event.
- Verification query.

### 11.5. Deterministic resource naming

Resource name/tag nên chứa stable service ID, environment và resource kind, không chứa secret hoặc thông tin cá nhân. Naming phải tránh collision và tuân thủ provider limits.

## 12. Provider adapters và resource contracts

Workflow không nên phụ thuộc trực tiếp vào chi tiết từng cloud API. Adapter chuẩn hóa behavior nhưng giữ lại semantics cần thiết.

### 12.1. Adapter interface minh họa

~~~typescript
type ProvisionRequest = {
  tenantId: string;
  serviceId: string;
  environment: string;
  operationId: string;
  idempotencyKey: string;
  profile: string;
};

type ProvisionResult = {
  externalId: string;
  resourceName: string;
  status: "READY" | "PENDING";
  observedAt: string;
};

interface NamespaceProvider {
  ensureNamespace(input: ProvisionRequest): Promise<ProvisionResult>;
  getNamespace(externalId: string): Promise<ProvisionResult>;
  deleteNamespace(externalId: string, requestId: string): Promise<void>;
}
~~~

Interface này minh họa contract; production adapter cần typed errors, timeout/cancellation, authorization context, audit và provider-specific reconciliation.

### 12.2. Ensure semantics

Ưu tiên thao tác ensure desired resource state thay vì create blindly. Nếu resource đã tồn tại và ownership tags khớp, adapter có thể trả reference hiện tại. Nếu resource tồn tại nhưng owner khác, trả conflict và không takeover.

### 12.3. Ownership tags

Gắn stable service ID, tenant, environment, operation ID và managed-by marker nếu provider hỗ trợ. Tags giúp reconcile và cleanup, nhưng không thay authorization.

### 12.4. External references

Lưu provider type, account/project, region, external ID và observedAt. Không trả credentials hoặc raw provider payload nhạy cảm cho client.

### 12.5. Adapter conformance tests

Mỗi adapter cần test cùng contract suite: create/ensure, duplicate request, timeout ambiguity, not found, permission denied, rate limit, partial result và cleanup.

## 13. Retry, backoff và error classification

Retry chỉ phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn.

### 13.1. Error categories

| Category | Ví dụ | Behavior |
| --- | --- | --- |
| Validation | Input sai | Không retry; REJECTED |
| Authorization | Không đủ quyền | Không retry; cần owner/access action |
| Policy denial | Region/profile không được phép | Không retry; giải thích policy |
| Quota | Hết quota | Chờ quota/approval hoặc fail theo policy |
| Rate limit | Provider 429 | Retry theo Retry-After/backoff |
| Timeout | Không rõ provider đã tạo resource chưa | Reconcile trước khi retry |
| Dependency unavailable | Provider 5xx/network | Retry bounded |
| Conflict | Resource name thuộc owner khác | Dừng và cần remediation |
| Permanent provider error | API không hỗ trợ capability | FAILED hoặc PARTIAL |

### 13.2. Exponential backoff với jitter

Một cách tính minh họa:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Có thể dùng full jitter trong khoảng từ 0 đến exponential cap để tránh workers retry đồng loạt. Tôn trọng Retry-After nếu provider trả về.

### 13.3. Retry budget

Giới hạn số lần retry, tổng thời gian và concurrency. Khi hết budget, chuyển FAILED hoặc chờ operator tùy classification. Không retry vô hạn khiến queue backlog tăng và provider bị quá tải.

### 13.4. Poison messages

Message không parse được hoặc operation không tồn tại cần được đưa vào dead-letter/quarantine với alert và quy trình điều tra. Không drop im lặng.

### 13.5. Retry chỉ sau khi reconcile ambiguous outcome

Timeout sau create có thể là success không nhận được response. Query provider theo operation tag/external reference trước khi gọi create lần nữa.

## 14. Partial failure và compensation

Provisioning nhiều resources là một distributed transaction. Không thể giả định mọi provider cùng hỗ trợ rollback nguyên tử.

### 14.1. Ví dụ partial failure

Namespace, quota và identity đã tạo thành công; database thành công; queue provider thất bại vĩnh viễn. Environment chưa đạt definition of done.

### 14.2. Chọn compensation policy

Có ba lựa chọn:
- **Compensate all:** xóa các resources đã tạo nếu an toàn và policy yêu cầu.
- **Keep partial:** giữ resources, đánh dấu PARTIAL, giao remediation cho owner.
- **Forward recovery:** sửa dependency rồi tiếp tục các steps còn lại.

Chọn theo data/state, cost, reversibility và business impact.

### 14.3. Compensation không phải rollback database transaction

Xóa resource cloud là side effect độc lập, có thể thất bại. Compensation cũng cần idempotency, retries, audit và trạng thái riêng.

### 14.4. Không xóa dữ liệu không thể phục hồi

Nếu database đã chứa dữ liệu hoặc resource được dùng ngoài workflow, không tự xóa. Dừng ở PARTIAL và yêu cầu owner/operator quyết định.

### 14.5. Partial resource inventory

Operation phải lưu mọi external resource đã tạo, owner, creation time và cleanup status. Reconciler cần biết tài nguyên nào được phép cleanup và tài nguyên nào cần giữ.


## 15. Security, identity, approval và quota

Workflow provisioning có quyền tạo resource nên cần enforce security ở API, worker và provider boundary.

### 15.1. Resolve caller context

Từ verified token, backend resolve:
- Principal ID.
- Team membership.
- Tenant.
- Service ownership.
- Allowed environment/profile.
- Requested action.
- Approval requirements.

Không tin các trường này nếu client tự gửi trong request body.

### 15.2. Separate identities

Dùng identity riêng cho API, dispatcher và từng provider worker khi có thể. API nhận user request không cần quyền trực tiếp tạo cloud resources. Worker chỉ có scope cần cho profile và environment được hỗ trợ.

### 15.3. Policy decision trước side effects

Policy kiểm tra:
- Caller có quyền với service/team?
- Profile có được phép ở tenant/region?
- Resource class và TTL trong bounds?
- Quota có đủ?
- Data classification có yêu cầu approval?
- Required tags/owner có hợp lệ?
- Environment có đang frozen hoặc incident mode?

Persist policy version, decision, evidence và approver reference vào operation event.

### 15.4. Quota reservation

Nếu nhiều request cùng lúc, chỉ kiểm tra quota rồi provision có thể vượt giới hạn do race. Dùng quota reservation hoặc atomic accounting:
1. Tính capacity hiện tại.
2. Reserve mức cần thiết trong transaction.
3. Provision.
4. Commit actual usage hoặc release reservation khi thất bại.
5. Reconcile reservation bị kẹt sau crash.

### 15.5. Approval

Approval là state rõ ràng trong workflow. Ghi approver, decision, reason, timestamp và expiry. Khi approval hết hạn hoặc request thay đổi payload, yêu cầu đánh giá lại theo policy.

### 15.6. Secrets

Operation record chỉ chứa secret references/handles. Không ghi secret value vào request_json, result_json, event payload, logs hoặc error message. Redact provider errors trước khi trả client.

### 15.7. Cancellation authorization

Chỉ requester, service owner hoặc operator có quyền mới được cancel. Cancellation phải kiểm tra current state và step đã thực hiện; không giả định dừng worker là cleanup xong.

## 16. Audit, observability và developer status

Một workflow bền vững cần trả lời được ai yêu cầu, chuyện gì đã xảy ra, tài nguyên nào được tạo và vì sao operation đang chờ hoặc thất bại.

### 16.1. Correlation model

Dùng các IDs riêng:
- operationId: một yêu cầu cấp môi trường.
- correlationId: nối logs/events xuyên service.
- stepId: một bước trong workflow.
- providerRequestId: request ID do provider trả.
- externalResourceId: tài nguyên ở provider.
- idempotencyKey: nhận diện retry cùng ý định.

Không dùng một ID cho mọi mục đích.

### 16.2. Structured logs

Log các field:
- timestamp.
- severity.
- service/component.
- operationId/correlationId.
- tenantId/serviceId.
- stepName/attempt.
- provider.
- duration.
- errorCode.
- workerId.

Không log access tokens, secret values, raw request headers hoặc payload nhạy cảm.

### 16.3. Metrics

Theo dõi:
- Request acceptance rate và latency.
- Queue depth/oldest message age.
- Outbox backlog.
- Operation duration p50/p95/p99.
- Step duration và retry count.
- Operation success/failure/partial rate.
- Lease expiry/stale worker count.
- Provider error/rate-limit/timeout.
- Compensation/cleanup failures.
- Manual remediation backlog.
- Quota reservation age.

### 16.4. Status timeline

Developer nên thấy:
- Request accepted.
- Validation passed.
- Approval pending/approved.
- Namespace ready.
- Identity ready.
- Database ready.
- Queue ready.
- Catalog updated.
- Environment verification.
- Completed/failed/partial.

Không hiển thị internal stack trace hoặc secret/provider diagnostics ngoài quyền.

### 16.5. Next action

Status API có thể trả:
- WAIT_FOR_APPROVAL.
- RETRY_AFTER.
- CONTACT_SERVICE_OWNER.
- OPEN_SUPPORT_CASE.
- REVIEW_POLICY_DENIAL.
- OPERATOR_REMEDIATION_REQUIRED.

Next action phải khớp state và authorization. Không khuyên user retry nếu operation đang có side effects chưa reconcile.

### 16.6. Alerting

Alert cho queue backlog, outbox age, stuck operations, expired leases, repeated provider failures, dead-letter growth, cleanup failures và operation partials quá SLA. Route theo capability owner.

## 17. Step-by-step lab: tạo operation API

Bắt đầu bằng một API nhận request, xác minh caller và ghi operation/outbox trong một transaction.

### 17.1. Bước 1 — Tạo schema

Tạo các bảng operations, operation_steps, operation_events và outbox theo mẫu ở phần 7. Bổ sung:
- Foreign keys và unique constraints.
- Index cho polling/recovery.
- Check constraints cho status nếu schema dùng enum/text validation.
- Migration version.
- Retention policy.

### 17.2. Bước 2 — Implement authentication/authorization

Tạo test principal thuộc payments-dev. Xác minh serviceId và environment theo registry/policy. Viết test cho:
- Caller hợp lệ.
- Caller không thuộc team.
- Service không tồn tại.
- Profile không được phép.
- Region không nằm allowlist.
- Quota vượt ngưỡng.

### 17.3. Bước 3 — Implement idempotency

Gửi request với một key. Gửi lại cùng payload và key; response phải trả cùng operation ID. Gửi payload khác cùng key; API phải trả conflict.

### 17.4. Bước 4 — Atomic operation + outbox

Trong một database transaction, insert operation, event ACCEPTED và outbox message. Inject database failure trước commit và xác minh không có operation nửa vời.

### 17.5. Bước 5 — Return 202

Chỉ trả 202 sau khi transaction commit. Nếu database không khả dụng hoặc không ghi được operation, trả lỗi server thích hợp; không trả 202 cho một request chưa được lưu bền vững.

### 17.6. Acceptance checkpoint A

- Operation có stable ID.
- Request hash và idempotency scope được lưu.
- Operation và outbox cùng commit/rollback.
- Caller chỉ xem operation thuộc scope.
- Response có status URL và correlation ID.
- Không có secret values trong persisted request.

## 18. Step-by-step lab: dispatcher và queue

Dispatcher chuyển outbox records thành messages. Thiết kế để publish có thể lặp lại.

### 18.1. Bước 1 — Claim outbox rows

Dùng transaction/locking phù hợp để nhiều dispatcher không xử lý cùng một row đồng thời. Có thể dùng SKIP LOCKED nếu database hỗ trợ. Giới hạn batch size.

### 18.2. Bước 2 — Publish message

Message payload tối thiểu:

~~~json
{
  "messageId": "op-01JQ8M7V:start",
  "eventType": "START_ENVIRONMENT",
  "operationId": "op-01JQ8M7V",
  "schemaVersion": 1,
  "createdAt": "2026-12-01T09:00:00Z"
}
~~~

Không đưa toàn bộ request, secrets hoặc authorization token vào queue nếu worker có thể đọc operation từ store.

### 18.3. Bước 3 — Mark published

Sau khi broker xác nhận publish, cập nhật published_at và attempts. Nếu dispatcher crash sau publish trước khi update, message có thể được gửi lại. Worker phải deduplicate bằng operation state.

### 18.4. Bước 4 — Consumer acknowledgement

Consumer chỉ acknowledge message sau khi đã claim/persist trạng thái xử lý. Nếu worker crash trước khi ack, broker redeliver. Không ack ngay khi nhận message rồi mới xử lý trong memory.

### 18.5. Acceptance checkpoint B

- Outbox dispatcher publish pending records.
- Duplicate message không tạo duplicate operation.
- Broker outage không làm mất accepted operation.
- Outbox backlog có metric/alert.
- Message payload không chứa secret hoặc dữ liệu thừa.

## 19. Step-by-step lab: worker và provider adapters

Worker claim operation, kiểm tra state, chạy steps và lưu checkpoint.

### 19.1. Bước 1 — Implement lease

Dùng atomic update/transaction để claim operation đủ điều kiện. Lease có expiry và worker ID. Test hai workers cùng cố claim một operation.

### 19.2. Bước 2 — Implement step runner

Mỗi step đọc trạng thái trước khi chạy. Nếu step đã SUCCEEDED và external reference còn hợp lệ, skip. Nếu state chưa rõ, reconcile provider trước khi lặp lại side effect.

### 19.3. Bước 3 — Implement mock adapters

Bắt đầu với các adapters:
- Namespace provider.
- Workload identity provider.
- Database provider.
- Queue provider.
- Secret reference provider.

Mock adapter nên hỗ trợ cấu hình delay, timeout, rate limit, permanent error, success-after-timeout và partial success.

### 19.4. Bước 4 — Persist checkpoints

Sau mỗi step, ghi result metadata và external reference. Nếu worker restart, worker mới phải tiếp tục từ step đầu tiên chưa hoàn tất.

### 19.5. Bước 5 — Verify final state

Kiểm tra resource tồn tại, owner tags đúng, quota/network policy áp dụng, identity scope hợp lệ, database/queue reachable theo test connection và catalog references đúng.

### 19.6. Acceptance checkpoint C

- Hai workers không cùng thực thi step độc quyền.
- Restart worker không mất progress.
- Retry không tạo duplicate resources.
- Provider timeout được reconcile.
- Mỗi step có audit event và external reference.
- Final success dựa trên verification, không chỉ provider create response.

## 20. Thiết kế compensation và cleanup

Environment có TTL cần lifecycle workflow riêng. Cleanup cũng phải có state, authorization và audit.

### 20.1. Resource manifest

Mỗi operation giữ manifest:
- Logical resource ID.
- Provider/account/region.
- External resource ID.
- Owner/service/environment.
- Creation operation.
- Dependency order.
- Cleanup policy.
- Retention/expiry.
- Current observed state.

### 20.2. Cleanup order

Thông thường cleanup theo dependency reverse order:
1. Ngừng hoặc detach consumers.
2. Thu hồi secret references/credentials theo policy.
3. Xóa queue/topic sau khi xác minh retention.
4. Xóa database/schema sau backup/retention approval.
5. Xóa workload identity bindings.
6. Xóa namespace/resource group.
7. Gỡ catalog references và đánh dấu lifecycle.
8. Release quota reservation.

Thứ tự thực tế phụ thuộc dependency và data retention; không tự động xóa stateful resources nếu chưa có approval.

### 20.3. TTL controller

Reconciler tìm environment hết hạn, thông báo owner, kiểm tra active usage/exception và tạo cleanup operation. TTL không phải quyền xóa vô điều kiện.

### 20.4. Cleanup idempotency

Cleanup có thể chạy lại sau timeout. Nếu resource đã xóa, adapter trả success-equivalent; nếu resource thuộc owner khác, cleanup dừng và tạo conflict.

### 20.5. Retention và audit

Giữ operation/event/audit records theo policy ngay cả khi environment đã xóa. Không xóa history cùng resource.

## 21. Test strategy cho durable workflow

Test cần chứng minh cả happy path và khả năng phục hồi. Một workflow chỉ pass khi state, provider và developer status nhất quán.

### 21.1. Unit tests

- State transition guards.
- Policy validation.
- Request canonicalization/hash.
- Idempotency scope.
- Retry classification/backoff.
- Resource naming.
- Compensation ordering.

### 21.2. Integration tests

- Database transaction/outbox.
- Broker publish/ack/redelivery.
- Worker lease and heartbeat.
- Provider adapter contract.
- Operation status API.
- Authorization/tenant isolation.

### 21.3. End-to-end tests

Tạo một environment hoàn chỉnh trong sandbox, xác minh resource manifest, catalog, identity, endpoint và cleanup.

### 21.4. Concurrency tests

Gửi nhiều request đồng thời cùng idempotency key và khác key. Xác minh một operation cho cùng key, quota không vượt và provider không tạo duplicate.

### 21.5. Restart tests

Kill/restart API, dispatcher và worker ở các điểm:
- Trước commit.
- Sau commit trước publish.
- Sau publish trước mark-published.
- Sau provider create trước persist result.
- Sau checkpoint trước next step.
- Trong lúc lease hết hạn.

### 21.6. Security tests

- Cross-tenant status access.
- Caller không có service permission.
- Worker scope quá rộng.
- Secret leakage trong logs/events.
- Approval bypass.
- Cleanup resource không thuộc operation.

## 22. Failure injection và game day

Thực hiện trong sandbox/mock provider. Mỗi lần inject failure cần biết operation nào bị ảnh hưởng và cách khôi phục.

### 22.1. Failure matrix

| Failure | Injection | Expected behavior |
| --- | --- | --- |
| API crash before commit | Dừng API trong transaction | Không có accepted operation |
| API crash after commit | Dừng trước response | Client retry nhận operation cũ |
| Broker unavailable | Chặn publish | Outbox giữ pending |
| Duplicate message | Publish lại cùng message ID | Worker không tạo duplicate |
| Worker crash | Kill giữa hai steps | Lease expiry và resume |
| Provider timeout after create | Drop response | Reconcile resource trước retry |
| Rate limit | Trả 429/Retry-After | Bounded backoff |
| Permanent denial | Provider trả 403 | Không retry vô hạn |
| Database outage | Chặn writes | Không ack/không báo success |
| Compensation failure | Cleanup adapter lỗi | PARTIAL + remediation owner |
| Approval expired | Hết hạn approval | Không tiếp tục privileged step |
| Quota race | Nhiều request đồng thời | Reservation ngăn oversubscription |

### 22.2. Game day flow

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant API as Self-service API
    participant DB as Operation store
    participant Worker as Worker
    participant Provider as Mock provider
    Dev->>API: Submit request + idempotency key
    API->>DB: Commit operation and outbox
    API-->>Dev: 202 + operation ID
    Worker->>DB: Claim operation and step
    Worker->>Provider: Ensure namespace
    Provider-->>Worker: Created resource
    Note over Worker,Provider: Simulate worker crash before checkpoint
    Worker->>DB: Lease expires without step completion
    Worker->>Provider: Reconcile by operation tag
    Provider-->>Worker: Existing resource found
    Worker->>DB: Persist external reference and continue
    Dev->>API: Get operation status
    API-->>Dev: Current step and safe next action
~~~

### 22.3. Điều cần quan sát

- Có duplicate resource không?
- Operation có bị stuck không?
- Lease có được giải phóng/expire?
- Worker mới có reconcile trước retry?
- Event log có timeline chính xác?
- Status API có hiển thị pending/partial đúng?
- Có alert khi operation vượt SLA?
- Manual remediation có owner?

### 22.4. Stop conditions

Dừng game day nếu có side effect ngoài sandbox, cross-tenant access, secret exposure, resource deletion ngoài manifest hoặc queue backlog ảnh hưởng shared service.

## 23. Troubleshooting và runbook

Runbook cần hướng dẫn operator tìm operation, xác định state và phục hồi an toàn.

### 23.1. Operation bị kẹt QUEUED

Kiểm tra:
- Outbox record đã publish chưa?
- Queue có backlog hoặc consumer lag?
- Message có vào dead-letter queue?
- Worker có capacity?
- Operation có bị lease cũ giữ?

Không tạo operation mới chỉ để “thử lại”.

### 23.2. Operation bị kẹt RUNNING

Kiểm tra:
- lease_owner và lease_expires_at.
- worker heartbeat.
- current_step và step attempts.
- provider request status.
- stale worker logs.
- provider resource state.

Chỉ reclaim sau khi xác minh worker cũ không còn thực thi hoặc có fencing/concurrency protection.

### 23.3. Provider timeout

Query provider theo deterministic name/tag/external reference. Nếu resource tồn tại và ownership khớp, persist reference và tiếp tục. Nếu không thể xác định outcome, chuyển NEEDS_RECONCILIATION hoặc trạng thái tương đương.

### 23.4. PARTIAL operation

Liệt kê resources đã tạo, step thất bại, cleanup status và owner. Quyết định retry, forward recovery hoặc compensation. Ghi remediation event và không xóa operation history.

### 23.5. Retry thủ công

Manual retry phải:
- Xác thực operator.
- Kiểm tra error retryable.
- Reconcile provider state.
- Giữ idempotency keys.
- Ghi actor/reason.
- Tạo audit event.
- Giới hạn attempts.

### 23.6. Support evidence

Cung cấp operation ID, correlation ID, current step, error code, timestamps, provider request IDs và safe diagnostics. Không đính kèm token/secret values.

## 24. Security và operational hardening

Trước khi chuyển từ lab sang pilot nội bộ, cần harden các thành phần.

### 24.1. API hardening

- Authentication/authorization cho mọi endpoint.
- Request size/schema limits.
- Rate limiting theo principal/tenant.
- Idempotency key validation.
- CSRF/CORS nếu có browser client.
- Input sanitization.
- Safe error responses.
- Audit và abuse detection.

### 24.2. Worker hardening

- Workload identity riêng.
- Least-privilege provider scopes.
- Network egress restrictions.
- Queue message validation.
- Secret retrieval qua secret manager.
- Concurrency/resource limits.
- Graceful shutdown và lease handling.
- Dependency patching.

### 24.3. Database/broker hardening

- Encryption in transit/at rest.
- Backup/restore.
- Least privilege database roles.
- Retention and partition strategy.
- Broker auth/ACL.
- Dead-letter retention.
- Disaster recovery.
- Connection pool limits.

### 24.4. SLO và capacity

Định nghĩa:
- API acceptance availability.
- Queue wait time.
- Operation completion latency.
- Provider step success.
- Recovery time.
- Partial operation rate.
- Cleanup success.
- Backlog age.

Không cam kết operation completion SLA độc lập với provider dependency nếu chưa có dependency budget và degraded behavior.

### 24.5. Release safety

Deploy API/worker version tương thích với message schema. Version message, backward-compatible changes, canary worker, drain old messages và rollback. Không deploy worker mới đọc sai payload đang nằm trong queue.

## 25. Acceptance criteria tổng thể

Lab được xem là hoàn tất khi chứng minh được behavior dưới đây.

| Area | Acceptance criteria |
| --- | --- |
| API | Trả 202 sau durable commit; có status URL |
| AuthZ | Caller chỉ request và xem operation trong scope |
| Idempotency | Retry cùng key/payload trả operation cũ |
| Conflict | Cùng key, payload khác trả 409 |
| Outbox | Operation và outbox cùng transaction |
| Queue | Duplicate delivery được xử lý an toàn |
| Worker | Lease, heartbeat và checkpoint hoạt động |
| Recovery | Restart worker tiếp tục từ step chưa xong |
| Provider | Ensure/reconcile tránh duplicate resource |
| State machine | Transition hợp lệ, terminal state không bị ghi đè |
| Partial failure | PARTIAL/compensation có resource manifest |
| Security | Không lưu/log secret values |
| Policy | Quota, ownership, region/profile được enforce |
| Audit | Actor, operation, step và provider references có event |
| Observability | Correlation ID nối API/queue/worker/provider |
| UX | Status và next action phản ánh state thật |
| Cleanup | TTL/cleanup có approval, idempotency và audit |

### 25.1. Evidence cần lưu

- API request/response đã sanitize.
- Operation timeline.
- Database records cho operation/outbox/events.
- Worker logs theo correlation ID.
- Provider resource manifest.
- Test outputs.
- Failure injection observations.
- Cleanup confirmation.
- Known limitations và next actions.

### 25.2. Definition of done

Developer có thể request, theo dõi và nhận kết quả; operator có thể chẩn đoán và phục hồi; platform owner có thể chứng minh idempotency, audit, security và cleanup.

## 26. Bài tập mở rộng

Sau khi hoàn thành core lab, chọn một hoặc nhiều bài mở rộng.

### 26.1. Approval workflow

Thêm AWAITING_APPROVAL với approver groups, expiry, reject reason và audit. Test approval hết hạn và approver không thuộc scope.

### 26.2. Quota reservation

Xây atomic reservation cho CPU/memory/database units. Test 20 requests đồng thời khi quota chỉ đủ cho 5.

### 26.3. Multi-region

Mở rộng profile cho hai regions với region-specific quotas, provider adapters và placement policy. Xử lý khi một region unavailable.

### 26.4. Resource update

Thêm operation update profile/scale. Phân biệt desired state, observed state, drift và concurrent update.

### 26.5. Environment extension

Cho phép gia hạn TTL. Kiểm tra owner permission, max TTL, cost impact và cleanup schedule.

### 26.6. Manual remediation

Xây operator action để resume/compensate PARTIAL operation. Yêu cầu reason, approval và audit.

### 26.7. Event stream

Expose operation events qua SSE/webhook. Xử lý reconnect, duplicate events, cursor và authorization.

## 27. Anti-pattern thường gặp

### 27.1. Giữ HTTP request mở tới khi provision xong

Request dễ timeout và phụ thuộc browser. **Trả 202 sau durable commit và cung cấp status API**.

### 27.2. Ghi database rồi publish queue riêng rẽ

Crash giữa hai bước làm mất job. **Dùng transactional outbox**.

### 27.3. Giả định queue exactly-once

Duplicate delivery vẫn có thể xảy ra. **Thiết kế consumer và provider steps idempotent**.

### 27.4. Chỉ lưu status cuối

Không biết operation dừng ở đâu. **Lưu step checkpoints và event history**.

### 27.5. Worker giữ state trong memory

Restart làm mất progress. **Persist operation/step state và lease**.

### 27.6. Retry mọi lỗi

403, validation và conflict không tự hết khi retry. **Classify retryable/permanent errors**.

### 27.7. Retry create sau timeout mà không reconcile

Có thể tạo duplicate resource. **Query provider theo deterministic reference trước**.

### 27.8. Xóa tất cả khi một step thất bại

Có thể xóa resource đã có dữ liệu hoặc shared. **Chọn compensation policy theo reversibility và ownership**.

### 27.9. Gọi PARTIAL là FAILED

Che giấu resource còn tồn tại. **Hiển thị partial resources và remediation owner**.

### 27.10. Tin tenant ID từ frontend

Có thể dẫn tới cross-tenant provisioning. **Resolve tenant từ verified identity và enforce ở backend/provider**.

### 27.11. Log toàn bộ provider response

Có thể làm lộ secret hoặc dữ liệu nhạy cảm. **Redact và lưu safe diagnostic fields**.

### 27.12. Cleanup theo tên mà không xác minh owner

Có thể xóa resource của service khác. **Dùng manifest, owner tags và authorization**.

## 28. Checklist vận hành trước pilot

1. API acceptance chỉ sau durable commit?
2. Idempotency scope và request hash rõ?
3. Unique constraints chống concurrent duplicate?
4. Outbox dispatcher có recovery?
5. Queue có DLQ và monitoring?
6. Worker có lease/heartbeat/fencing?
7. Step checkpoints và event history có?
8. Provider adapters có ensure/reconcile?
9. Retry budget/backoff/jitter có?
10. Partial failure/compensation có?
11. Quota reservation tránh race?
12. Approval có expiry/actor/reason?
13. Least privilege cho API/worker/adapters?
14. Secrets chỉ là references?
15. Tenant isolation được test?
16. Audit/correlation xuyên hệ thống?
17. SLO/alerts cho stuck operations?
18. Runbook retry/reconcile/cleanup có?
19. Backup/restore database và broker có?
20. Message schema compatibility được quản lý?
21. TTL/cleanup có owner và approval?
22. Pilot cohort và resource budget rõ?
23. Stop conditions và rollback có?
24. Support/on-call capacity sẵn sàng?

## 29. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, cấp môi trường và tài nguyên phụ trợ là workflow dài, nhiều dependency và có side effects. Một API trả về success sớm hoặc một script chạy tuần tự không đủ để bảo đảm độ tin cậy. Hệ thống cần operation store bền vững, state machine, transactional outbox, durable queue, workers có lease/checkpoint, provider adapters idempotent, retry có giới hạn, reconciliation và compensation có audit.

Luồng triển khai tham khảo là **authenticate/authorize → validate/policy/quota → persist operation + outbox → dispatch command → claim lease → execute/checkpoint từng step → verify resources → publish status → reconcile/cleanup theo lifecycle**. Portal hoặc CLI chỉ là client; database giữ operation state, provider giữ resource state và policy engine giữ decision evidence. Khi có timeout, duplicate message hoặc worker restart, workflow phải có thể tiếp tục mà không tạo tài nguyên trùng hoặc báo thành công giả.

Lab hoàn tất khi developer theo dõi được operation tới outcome, operator xử lý được partial failure, và platform owner chứng minh được security, idempotency, audit, recovery và cleanup. Những nguyên tắc này tạo nền tảng cho self-service provisioning có thể mở rộng và vận hành được trong IDP.

