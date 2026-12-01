# Đối chiếu kết quả công việc với trạng thái thực của tài nguyên đã tạo

Trong **Internal Developer Platform (IDP)**, một developer có thể bấm **Create service**, **Provision database**, **Deploy** hoặc **Create preview environment** trên portal. API tiếp nhận yêu cầu rồi chuyển qua queue, worker, workflow engine, service catalog, Kubernetes, Git provider và cloud API. Khi worker nhận HTTP `200` hoặc `202` từ một provider, rất dễ ghi `job.status = SUCCEEDED`. Tuy nhiên, phản hồi đó có thể mới chứng minh **yêu cầu đã được nhận**, chưa chứng minh **tài nguyên đã được tạo đúng, đạt trạng thái sẵn sàng hoặc còn thuộc quyền quản lý của job**.

Chẳng hạn worker gọi `CreateDatabase`, provider trả ID của operation bất đồng bộ. Job được đánh dấu thành công, nhưng database vẫn ở trạng thái `CREATING`, sau đó `FAILED` vì thiếu quota. Hoặc worker patch Kubernetes Deployment thành công, nhưng Pod không `Ready` vì image không tồn tại. Một trường hợp khác: repository đã tạo đúng, nhưng service catalog trỏ đến repository cũ nên developer nhìn thấy một dịch vụ “đã tạo” nhưng không biết quản lý ở đâu.

Muốn self-service đáng tin cậy, **kết quả công việc phải được đối chiếu với trạng thái thực tế tại nguồn chân lý**. Nền tảng phải xác minh đủ điều kiện mà hợp đồng sản phẩm đã hứa: tài nguyên đúng danh tính, đúng chủ sở hữu, đúng cấu hình/phiên bản, có các dependency cần thiết và sẵn sàng ở mức tương ứng.

Bài thuộc chương **Thực thi bất đồng bộ** của mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Mục tiêu là thiết kế **Internal Developer Platform như một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn, với service catalog, template, self-service API, guardrail, quy trình vận hành và phép đo trải nghiệm developer luôn dựa trên **bằng chứng trạng thái có thể kiểm tra**.

## 1. Ba lớp sự thật: ý định, kết quả thao tác và trạng thái tài nguyên

Một operation có ít nhất ba lớp thông tin; gộp tất cả vào một cờ `success` sẽ làm mất khả năng điều tra.

| Lớp | Câu hỏi | Ví dụ deploy `orders-api` |
| --- | --- | --- |
| **Desired state / intent** | Developer đã yêu cầu và được phê duyệt điều gì? | `orders-api/dev` phải dùng image digest `sha256:...`, 3 replicas |
| **Execution outcome** | Worker/engine đã thực hiện lệnh nào và nhận kết quả gì? | Kubernetes API đã chấp nhận update Deployment |
| **Observed resource state** | Hệ thống thực tế hiện có gì và điều kiện nghiệp vụ đã đạt chưa? | Deployment quan sát generation mới; Pod của revision đó Ready |
| **Inventory/catalog projection** | IDP đang ghi nhận tài nguyên, owner và quan hệ nào? | Catalog trỏ đúng cluster/namespace/Deployment và URL |
| **Developer-visible result** | Người dùng đã có khả năng sử dụng dịch vụ theo cam kết chưa? | Endpoint có thể truy cập theo tiêu chí readiness của lộ trình |

Lệnh `kubectl apply` hoặc một SDK call trả thành công thường chỉ là tín hiệu rằng **hệ thống đích chấp nhận thao tác**. Nó không đồng nghĩa mọi controller đã hội tụ và ứng dụng đã sẵn sàng. Ngược lại, một worker nhận timeout có thể không biết provider đã tạo tài nguyên thành công; trạng thái `UNKNOWN_OUTCOME` cần được xác minh, không mặc định thất bại.

**Bất biến:** chỉ chuyển operation/step sang `SUCCEEDED` khi đạt **điều kiện hoàn thành đã công bố**. Nếu contract chỉ hứa “yêu cầu được gửi tới provider”, có thể hoàn thành ở mốc `SUBMITTED`; nếu contract hứa “database sẵn sàng kết nối”, phải kiểm tra readiness thực sự.

### Ba cấp độ hoàn thành không được đánh đồng

- **Accepted:** IDP hoặc provider ghi nhận yêu cầu.
- **Applied/Provisioned:** cấu hình/tài nguyên đã tồn tại với danh tính và thuộc tính mong muốn.
- **Ready/Usable:** tài nguyên vượt qua điều kiện sử dụng mà lộ trình công bố.

Một preview environment có thể `Applied` nhưng chưa `Ready` do DNS hoặc certificate chưa phát hành. API và UI phải nói rõ cấp độ nào đã đạt, thay vì dùng cùng một từ “Done” cho mọi trường hợp.

## 2. Tình huống xuyên suốt: tạo dịch vụ qua nhiều nguồn chân lý

Giả sử developer tạo service `billing-api` từ template chuẩn:

| Bước | Hệ thống | Điều kiện không đủ | Bằng chứng cần có |
| --- | --- | --- | --- |
| `CreateRepository` | Git provider | HTTP create trả 201 nhưng repo owner sai | Repo ID, owner/team, template commit và URL thật |
| `ConfigurePipeline` | CI provider | API trả thành công nhưng pipeline disabled | Pipeline ID, config revision, trigger/trạng thái |
| `RegisterService` | Service catalog | Bản ghi đã insert nhưng trỏ nhầm repo | Catalog entity ID, owner, repository association đúng |
| `EnsureNamespace` | Kubernetes | Request gửi thành công nhưng namespace đang `Terminating` | Namespace UID, status, labels/owner, quota và mapping |
| `ProvisionDatabase` | Cloud provider | Provider nhận request nhưng DB đang `CREATING` | Resource ID, account/region/tier, state `AVAILABLE`, owner |
| `DeployApplication` | GitOps/Kubernetes | Patch thành công nhưng rollout chưa hoàn tất | Desired revision/image, observed generation, rollout readiness |
| `PublishEndpoint` | DNS/Ingress | DNS record đã cập nhật nhưng route chưa dùng được | Đích tuyến, TLS/health check theo hợp đồng |
| `CompleteOnboarding` | IDP API/portal | Các callback báo xong nhưng resource inventory chưa thống nhất | Tập điều kiện bắt buộc đạt và snapshot evidence |

~~~mermaid
flowchart TD
    A["Developer gửi Create service"] --> B[("Desired intent / job store")]
    B --> C["Git repository + CI"]
    B --> D["Service catalog"]
    B --> E["Namespace + quota"]
    C --> F["Cloud database + deploy"]
    D --> F
    E --> F
    F --> G["Endpoint và readiness"]
    C --> OBS["Observe resource facts"]
    D --> OBS
    E --> OBS
    F --> OBS
    G --> OBS
    OBS --> V{"Đủ điều kiện completion?"}
    V -->|Có| S["SUCCEEDED + evidence"]
    V -->|Chưa| W["WAITING / VERIFYING / DEGRADED"]
    W --> R["Reconcile bằng nguồn chân lý"]
    R --> OBS
~~~

Một operation có thể đã tạo đủ repository, pipeline và database nhưng Deployment chưa Ready. **Kết quả từng bước** cần được giữ, để recovery không tạo lại tài nguyên và portal có thể thông báo “Dịch vụ đang chờ rollout” thay vì “Không có gì được tạo”.

## 3. Xác định nguồn chân lý cho từng trường dữ liệu

Không phải mọi hệ thống đều đáng tin như nhau với mọi câu hỏi. Service catalog có thể là nguồn chân lý cho **owner và định danh service**, nhưng không phải nguồn chân lý cho trạng thái Pod đang chạy. Provider cloud biết database hiện ở trạng thái gì, nhưng không tự biết database có thuộc workflow IDP hợp lệ hay không nếu không có mapping/ownership của nền tảng.

| Câu hỏi | Nguồn xác minh ưu tiên | Điều nên tránh |
| --- | --- | --- |
| Ai sở hữu service? | Identity và service catalog được quản trị | Tin owner do callback tự khai |
| Intent deploy hiện hành? | Desired state/Git/CRD/IDP state có version | Lấy image từ kết quả job cũ |
| Deployment đã áp revision nào? | Kubernetes API/status và revision/UID | Chỉ nhìn log “kubectl apply succeeded” |
| Pod có Ready? | Kubernetes Pods/ReplicaSets và conditions tương ứng | Chỉ nhìn HTTP 200 của lệnh patch |
| Database tồn tại và thuộc account/region nào? | Cloud provider resource API + IDP inventory | Tin chuỗi `databaseId` trong queue payload |
| Repo đã được tạo đúng template và owner? | Git provider API và metadata đáng tin | Tin callback không xác thực |
| Approval còn hiệu lực? | Policy/approval system hiện hành | Tin quyết định cũ mãi mãi |
| Endpoint có thể sử dụng? | DNS/Ingress/TLS/health probe theo contract | Chỉ thấy Deployment Available |
| Resource còn được phép dọn? | Ownership, policy, retention và trạng thái provider | Dựa vào TTL hoặc nhãn tên đơn thuần |

**Quy tắc:** mỗi loại thông tin có một **authoritative source** hoặc một quan hệ đối chiếu được định nghĩa. IDP có thể lưu projection/cached inventory để truy vấn nhanh, nhưng projection phải kèm **thời điểm quan sát, phiên bản và khả năng truy nguyên**. Khi nguồn không thể truy cập, không biến cache cũ thành bằng chứng mới.

### Đừng nhầm “desired” là “observed”

Trong GitOps, Git manifest thường là nguồn chân lý cho **điều cần có**, không cho **điều đang chạy**. Kubernetes API mô tả tài nguyên đã được lưu và trạng thái controller quan sát; để hứa endpoint truy cập được còn cần health/ingress phù hợp.

~~~mermaid
flowchart LR
    USER["Developer / API"] --> DS[("Desired state + version")]
    DS --> CTRL["Controller/GitOps"]
    CTRL --> INF["Kubernetes/Cloud/Git"]
    INF --> OBS[("Observed facts + timestamps")]
    OBS --> REC["Reconciler"]
    DS --> REC
    REC --> DEC{"Đã hội tụ?"}
    DEC -->|Có| DONE["Verified result"]
    DEC -->|Không| ACTION["Wait / repair / escalate"]
    ACTION --> CTRL
~~~

Reconciliation là quá trình **so sánh desired state với observed state và quyết định bước tiếp theo**, chứ không phải chạy lại command cũ mỗi lần polling.

## 4. Định danh tài nguyên và ràng buộc quyền trước khi tin kết quả

Tên có thể trùng hoặc được tái sử dụng. Một namespace `billing-dev` tồn tại không chứng minh đó là namespace do operation `op-71` tạo; một database cùng tên có thể thuộc team khác. Để đối chiếu an toàn, cần mang theo những định danh sau:

| Trường | Vai trò |
| --- | --- |
| `operationId` và `stepKey` | Gắn hành động với công việc và bước |
| `tenantId` / `serviceId` / `environment` | Giới hạn phạm vi sở hữu |
| `resourceKey` | Định danh logic ổn định trong IDP |
| `providerRequestId` | Tra request bất đồng bộ của provider |
| `resourceUid` / resource ARN/ID | Nhận dạng tài nguyên cụ thể, tránh nhầm tên tái sử dụng |
| `desiredGeneration` / `expectedVersion` | Tránh so kết quả của phiên bản cũ với ý định mới |
| `operationKey` | Idempotency key dùng qua các attempts của cùng side effect |
| `createdByOperation` / managed owner marker | Dữ kiện tham chiếu khi quyết định retention/cleanup |
| `lastObservedAt` và `sourceVersion` | Đánh giá độ mới, khả năng kiểm tra lại |
| `policyDecisionRef` | Giải thích vì sao tác động được phép tại một thời điểm |

Ví dụ resource record minh họa:

~~~json
{
  "resourceKey": "tenant-a/billing-api/dev/database",
  "provider": "cloud-provider",
  "providerAccount": "dev-account-a",
  "region": "region-1",
  "resourceId": "db-13",
  "operationId": "op-71",
  "stepKey": "provision_database",
  "providerRequestId": "req-8a",
  "ownerTenant": "tenant-a",
  "desired": {
    "engine": "postgres",
    "tier": "small",
    "generation": 4
  },
  "observed": {
    "state": "CREATING",
    "generation": 4,
    "observedAt": "2026-12-01T09:10:00Z"
  },
  "verification": {
    "state": "PENDING",
    "reasonCode": "RESOURCE_NOT_READY"
  }
}
~~~

Schema này mang tính giáo dục. Không phải mọi cloud provider có trường `generation`; nếu API không hỗ trợ version, IDP cần quản lý desired generation tại nguồn chân lý của mình và đối chiếu bằng các thuộc tính/provider request ID đủ mạnh.

**Không dùng cùng tên resource làm bằng chứng duy nhất**, đặc biệt trước thao tác xóa hoặc nhận ownership. Việc resource hiện có đúng tên nhưng UID/owner khác phải được xem là conflict/needs investigation, không là thành công.

## 5. Định nghĩa một “verification contract” cho từng bước

Một bước chỉ có thể được xác minh nếu từ đầu đã biết **điều kiện thành công**. Đừng để mỗi worker tự suy diễn từ HTTP status hoặc một chuỗi log.

| Step type | Điều kiện tối thiểu | Điều kiện nghiệp vụ bổ sung |
| --- | --- | --- |
| `EnsureRepository` | Repo đúng ID/owner và template | Branch, protection, permission/team mapping |
| `RegisterCatalogEntity` | Entity tồn tại đúng revision/owner | Liên kết repo, component type và lifecycle hợp lệ |
| `EnsureNamespace` | Namespace đúng UID/owner, không đang terminating | Quota/RoleBinding theo policy |
| `ProvisionDatabase` | Provider resource ID đúng account/region/tier, state khả dụng | Connectivity/secret binding nếu lộ trình hứa sử dụng được |
| `ApplyDeployment` | Desired image/manifest đã commit | Controller đã nhận generation được yêu cầu |
| `AwaitDeploymentReady` | Observed generation phù hợp; replicas/conditions đạt | Readiness của đúng revision, endpoint nếu contract yêu cầu |
| `PublishEndpoint` | DNS/Ingress/certificate cấu hình đúng | Probe từ đường truy cập được công bố, TLS và health |
| `ArchiveResource` | Resource archived/disabled như policy định nghĩa | Không còn consumer hoạt động hoặc approval cần thiết |
| `DeleteResource` | Resource ID/UID tương ứng không còn theo contract | Backup/retention/cost cleanup được xử lý |

Một contract có thể được lưu cùng workflow/template version:

~~~yaml
# Cấu hình minh họa, không phải định dạng chuẩn của framework cụ thể.
step:
  key: provision_database
  sideEffect: ENSURE_DATABASE
  provider: cloud-db
  completionPolicy: READY_FOR_CONNECTION
  requiredEvidence:
    - providerResourceId
    - expectedAccountAndRegion
    - expectedOwner
    - expectedTier
    - providerStateAvailable
    - credentialBindingReady
  verification:
    interval: 10s
    backoff: capped_exponential_with_jitter
    deadline: 12m
    maxTransientReadFailures: 8
  onMismatch: NEEDS_PLATFORM_ACTION
  onUnknownOutcome: VERIFY_BEFORE_RETRY
~~~

**Điều kiện tùy lộ trình:** một bước chỉ yêu cầu database đã `AVAILABLE` có thể hoàn thành ở trạng thái provider; bước khác hứa “ứng dụng kết nối DB thành công” phải cần test theo cách bảo mật và có quyền thích hợp. Không thêm health probe đặc quyền hoặc truy cập dữ liệu người dùng chỉ vì muốn xác minh nhiều hơn.

## 6. State machine: tách gửi lệnh, xác minh và hoàn tất

Một job không nên chuyển trực tiếp `RUNNING → SUCCEEDED` chỉ vì lệnh external API trả 2xx. Nên có các trạng thái thể hiện rõ tiến trình quan sát:

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> RUNNING: Worker claim hợp lệ
    RUNNING --> SUBMITTED: Provider nhận thao tác
    RUNNING --> VERIFYING: Timeout, kết quả chưa chắc chắn
    SUBMITTED --> VERIFYING: Cần quan sát điều kiện
    VERIFYING --> WAITING_CONVERGENCE: Đã thấy resource, chưa Ready
    WAITING_CONVERGENCE --> VERIFYING: Đến lịch poll/event
    VERIFYING --> SUCCEEDED: Evidence đúng và đủ
    WAITING_CONVERGENCE --> SUCCEEDED: Đạt điều kiện đã định
    VERIFYING --> RETRY_WAIT: Chắc chắn chưa áp, thử lại an toàn
    RETRY_WAIT --> READY: Đến thời điểm retry
    VERIFYING --> NEEDS_PLATFORM_ACTION: Owner/UID/config mismatch
    WAITING_CONVERGENCE --> FAILED: Hết deadline hoặc lỗi cuối
    RUNNING --> BLOCKED_POLICY: Guardrail không cho thực thi
    SUCCEEDED --> [*]
    FAILED --> [*]
    NEEDS_PLATFORM_ACTION --> [*]
    BLOCKED_POLICY --> [*]
~~~

Đây là một state machine minh họa; khi áp vào product phải định nghĩa rõ đâu là **state của step**, đâu là **state của operation**, trạng thái nào terminal và trạng thái nào có thể tiếp tục bằng revision. Một bước `SUCCEEDED` trong workflow tạo dịch vụ không bắt buộc toàn operation cũng `SUCCEEDED`.

### Những điều cần lưu riêng

- **Execution attempt:** đã bắt đầu lúc nào, với lease/fence nào, lệnh gì đã gửi.
- **Effect status:** `NOT_SUBMITTED`, `SUBMITTED`, `UNKNOWN`, `CONFIRMED`.
- **Verification status:** `NOT_STARTED`, `PENDING`, `MATCHED`, `MISMATCHED`, `TIMED_OUT`.
- **Resource lifecycle:** `CREATING`, `READY`, `DEGRADED`, `DELETING`, `REMOVED`.
- **Operation status:** tình trạng chung của request, gồm các bước và phụ thuộc.

Không dùng một enum “FAILED” chung để biểu diễn đồng thời input sai, policy từ chối, tài nguyên không Ready và provider không trả kết quả. Các tình huống có **owner và hành động tiếp theo khác nhau**.

## 7. Read-after-write và eventual consistency

Sau khi lệnh tạo resource được chấp nhận, thao tác đọc ngay lập tức có thể trả `404` hoặc trạng thái cũ. Một số provider có **eventual consistency**, cache, asynchronous reconciler hoặc nhiều control plane; việc chưa nhìn thấy resource ngay không đủ kết luận lệnh trước đã thất bại.

Ví dụ:

~~~text
09:00:00 Worker gửi CreateDatabase(opKey=op71:db)
09:00:01 Provider trả requestId=req-8a, trạng thái accepted
09:00:02 GET /databases/db-13 -> 404 (chưa có trong read view)
09:00:10 GET /operations/req-8a -> RUNNING
09:00:30 GET /databases/db-13 -> CREATING
09:01:20 GET /databases/db-13 -> AVAILABLE
09:01:25 IDP kiểm owner/account/tier/secret binding -> MATCHED
~~~

Nếu IDP coi `404` lúc 09:00:02 là “chưa tạo” rồi gửi `CreateDatabase` mới với resource name khác, có thể tạo **hai DB**. Phải dựa vào contract provider: có API truy vấn request/status không, khoảng trễ quan sát có giới hạn không, idempotency key tồn tại bao lâu và trạng thái nào là terminal.

Một chính sách xác minh nên bao gồm:

1. **Read retry có giới hạn:** đọc lại theo interval/backoff/jitter, không polling liên tục.
2. **Deadline xác minh:** một bước không chờ vô thời hạn.
3. **Thứ tự nguồn thông tin:** request-status API, resource API, event/callback, audit/inventory.
4. **Bằng chứng âm tính đáng tin:** chưa thấy resource không luôn có nghĩa resource không tồn tại; chỉ xác nhận không áp khi provider contract cho phép.
5. **Phân biệt lỗi đọc:** `503` khi đọc là lỗi dependency tạm thời, không phải lỗi của resource.
6. **Tôn trọng rate/permission:** verification không được chiếm hết quota provider hoặc tự nâng quyền để đọc.
7. **Lưu lần quan sát cuối:** timestamp, source, version, trạng thái và lý do, để restart có thể tiếp tục.

### Đừng biến monitoring thành mutation loop

Một reconciler nên **quan sát trước**, rồi mới quyết định có cần đảm bảo desired state. Đọc `NOT_READY` không phải lý do liên tục gửi lại `Create` hoặc `Patch`. Với deployment đang rollout đúng generation, điều hợp lý thường là **tiếp tục chờ** hoặc báo điều kiện lỗi, không gửi lại manifest mỗi lần poll.

## 8. Thiết kế vòng đối soát có thể phục hồi sau restart

Một bước xác minh nên được điều phối bền vững thay vì worker `sleep` trong RAM:

~~~mermaid
sequenceDiagram
    participant W as Execution worker
    participant DB as Durable job/effect store
    participant P as Provider / Kubernetes
    participant S as Verification scheduler
    participant V as Verifier

    W->>DB: Commit intent + operationKey
    W->>P: Ensure resource
    P-->>W: Accepted/requestId
    W->>DB: SUBMITTED/VERIFYING + nextVerifyAt
    Note over W: Worker có thể restart
    S->>DB: Scan bước đến hạn
    S->>V: Claim verification attempt
    V->>P: Describe resource + request status
    P-->>V: CREATING
    V->>DB: Evidence + WAITING_CONVERGENCE + nextVerifyAt
    S->>V: Claim verification tiếp
    V->>P: Describe resource
    P-->>V: AVAILABLE
    V->>DB: Commit MATCHED + SUCCEEDED + outbox
~~~

Khi scheduler khởi động lại, nó đọc `nextVerifyAt` và trạng thái từ database. Outbox relay có thể phát trùng, worker phải claim theo lease/fence và version. **Việc xác minh cũng là một activity bất đồng bộ** với deadline, retry policy và quotas riêng.

### Bảng SQL minh họa cho verification ledger

~~~sql
CREATE TABLE resource_verifications (
    operation_id       UUID NOT NULL,
    step_key           TEXT NOT NULL,
    resource_key       TEXT NOT NULL,
    provider           TEXT NOT NULL,
    provider_resource_id TEXT,
    provider_request_id TEXT,
    expected_generation BIGINT,
    expected_owner     TEXT NOT NULL,
    desired_hash       TEXT NOT NULL,
    status             TEXT NOT NULL,
    attempt_no         INTEGER NOT NULL DEFAULT 0,
    next_verify_at     TIMESTAMPTZ,
    deadline_at        TIMESTAMPTZ,
    observed_at        TIMESTAMPTZ,
    observed_version   TEXT,
    evidence_ref       TEXT,
    reason_code        TEXT,
    fence              BIGINT NOT NULL DEFAULT 0,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation_id, step_key)
);

CREATE INDEX resource_verifications_due
ON resource_verifications(status, next_verify_at);
~~~

Đây là schema rút gọn, cần bổ sung tenant isolation, audit, unique resource ownership constraints, historical observations, hạn chế JSON/secrets và transaction controls. Không dùng `observed_at` do client tự khai làm bằng chứng tin cậy. Với tài nguyên có nhiều revisions, `expected_generation` phải là số/định danh thật được nguồn điều phối cấp, không phải tự lấy từ đồng hồ.

### Pseudocode cho verification worker

~~~python
async def verify_step(message):
    claim = await store.claim_verification_if_due(message)
    if claim is None:
        return  # duplicate, chưa đến hạn, hoặc state đã đổi

    intent = claim.intent
    try:
        # Truy vấn chỉ những resource được phép, theo tenant/account đã lưu.
        observation = await adapter.observe(
            provider_request_id=intent.provider_request_id,
            resource_id=intent.provider_resource_id,
            resource_key=intent.resource_key,
            timeout=claim.read_timeout,
        )

        decision = evaluate_contract(
            desired=intent.desired,
            observed=observation,
            required_evidence=intent.completion_policy,
        )

        if decision.kind == "MATCHED":
            await store.complete_if_current(
                claim, evidence=decision.evidence
            )
        elif decision.kind == "NOT_YET_READY":
            await store.schedule_next_verification_if_current(
                claim, observation, bounded_backoff(claim)
            )
        elif decision.kind == "UNKNOWN_OUTCOME":
            await store.keep_verifying_if_current(
                claim, reason=decision.reason
            )
        else:
            await store.raise_reconciliation_issue_if_current(
                claim, decision.safe_code
            )

    except TemporaryReadFailure as error:
        await store.schedule_bounded_read_retry_if_current(
            claim, safe_code=error.code
        )
~~~

Mã giả này **không phải API thư viện cụ thể**. Trong production, cần kiểm deadline, cancellation, policy/authorization, lease/fencing, retries và việc ghi evidence cùng transition/outbox một cách nguyên tử. Các cuộc gọi provider nên ở **ngoài DB transaction**; sau đó dùng compare-and-set với attempt/version hiện hành để commit kết quả.

## 9. Mã kết quả chuẩn hóa và quyết định tiếp theo

Một lần quan sát có thể đưa ra các kết quả khác nhau:

| Verification outcome | Ý nghĩa | Hành động |
| --- | --- | --- |
| `MATCHED_READY` | Resource đúng owner/spec và đạt tiêu chí sử dụng | Hoàn thành step, ghi evidence |
| `MATCHED_NOT_READY` | Resource đúng nhưng còn `CREATING`/rollout | Chờ có giới hạn, nhận event hoặc poll |
| `NOT_FOUND_PENDING` | Chưa thấy, nhưng provider có thể đồng bộ chậm | Tiếp tục xác minh trong deadline |
| `CONFIRMED_NOT_APPLIED` | Provider xác nhận lệnh chưa áp và retry an toàn | Cho phép retry activity theo budget/policy |
| `OWNERSHIP_MISMATCH` | Cùng tên nhưng owner/UID khác | Chặn nhận nhầm; điều tra, không overwrite |
| `CONFIG_MISMATCH` | Tồn tại nhưng spec/image/tier khác intent | Kiểm drift/version, policy và khả năng reconcile |
| `STALE_GENERATION` | Evidence thuộc desired revision cũ | Không hoàn tất revision mới; theo dõi revision hiện hành |
| `PROVIDER_FAILED` | Provider báo trạng thái cuối lỗi | Ghi nguyên nhân, forward recovery hoặc compensation |
| `OBSERVATION_UNAVAILABLE` | Lỗi đọc tạm thời, không biết resource thật | Retry chỉ thao tác đọc, không tạo resource mới |
| `VERIFICATION_DEADLINE_EXCEEDED` | Không xác minh được trong thời gian cho phép | Dừng tự chờ, giữ inventory và owner xử lý |
| `POLICY_BLOCKED` | Không có quyền quan sát/chỉnh trong phạm vi hiện tại | Báo owner phù hợp; không bypass policy |

**Không coi `NOT_FOUND_PENDING` và `CONFIRMED_NOT_APPLIED` là một.** Lỗi thiếu bằng chứng hiện tại không phải bằng chứng provider chưa tạo tài nguyên. Đây là khác biệt quan trọng nhất để tránh tạo duplicate sau timeout.

### Retry đọc khác retry ghi

- **Đọc lại trạng thái** thường có thể retry khi `429/503` trong giới hạn rate, deadline và quyền.
- **Gửi lại lệnh tạo/sửa/xóa** cần idempotency, expected version/owner và xác minh side effect cũ trước.
- **Sửa desired state** là một quyết định nghiệp vụ mới, có thể cần approval và generation mới; không tự “tối ưu” bằng cách patch mọi khác biệt quan sát được.

## 10. Đối chiếu Kubernetes: generation, revision và readiness

Kubernetes là ví dụ dễ thấy về khác biệt giữa một lệnh được chấp nhận và trạng thái runtime.

Giả sử IDP muốn deploy image `sha256:abc...` cho Deployment `orders-api`. Sau khi update, cần xác minh:

1. Deployment tồn tại trong đúng cluster và namespace đã được catalog/policy ánh xạ.
2. UID/owner labels hoặc cơ chế ownership phù hợp; không nhận nhầm resource cùng tên vừa được tái tạo.
3. `spec.template` chứa đúng image digest và cấu hình được duyệt.
4. Controller đã quan sát phiên bản mới: `status.observedGeneration >= metadata.generation` của bản mong muốn, với điều kiện không có một intent mới hơn chiếm quyền.
5. Các chỉ số rollout như `updatedReplicas`, `readyReplicas`, `availableReplicas` và conditions phản ánh revision mong muốn theo tiêu chí sử dụng; kiểm tra đúng semantics của Deployment strategy.
6. Nếu có Service/Ingress, xác minh selector/endpoints/TLS hoặc health probe bổ sung khi contract công bố URL dùng được.
7. Trong trường hợp IDP dùng GitOps, đối chiếu cả **Git revision/desired version** với trạng thái đồng bộ của controller và resource runtime.

~~~yaml
# Minh họa các trường thường gặp, không phải output đầy đủ của Kubernetes.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: team-orders-dev
  generation: 12
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders@sha256:<digest>
status:
  observedGeneration: 12
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
~~~

Các chỉ số trên chỉ đủ khi đúng bối cảnh: có thể còn replica cũ đang chạy, Service selector sai, Pod chưa sử dụng secret mới hoặc ứng dụng không thể phục vụ request thật. **`readyReplicas=3` không tự chứng minh endpoint công khai hoạt động.** Điều kiện hoàn thành phải phản ánh lời hứa của lộ trình; không thêm probe làm lộ dữ liệu hoặc tiêu tốn tải không cần thiết.

### Kiểm tra đúng revision của request

Khi op-A yêu cầu image A rồi op-B đổi desired image thành B, callback `Ready` của A đến muộn không được hoàn tất B. IDP cần mapping `operationId → desiredGeneration/revision` và so với **desired hiện hành**. Nếu A đã bị supersede, portal phải hiển thị như vậy, không ghi “deploy A hiện là phiên bản đang chạy”.

### Ví dụ pseudocode

~~~python
def evaluate_deployment(deployment, expected):
    if deployment is None:
        return "NOT_FOUND_PENDING"

    if deployment.metadata.uid != expected.resource_uid:
        return "OWNERSHIP_MISMATCH"

    if not expected_owner_matches(deployment, expected):
        return "OWNERSHIP_MISMATCH"

    if observed_image(deployment.spec, expected.container) != expected.image:
        return "CONFIG_MISMATCH"

    if deployment.metadata.generation != expected.generation:
        return "STALE_OR_SUPERSEDED_INTENT"

    if deployment.status.observed_generation < expected.generation:
        return "MATCHED_NOT_READY"

    if not rollout_conditions_satisfied(deployment, expected):
        return "MATCHED_NOT_READY"

    return "MATCHED_READY"
~~~

Đây là **mã giả**; thư viện Kubernetes thực tế có cách truy cập đối tượng và điều kiện cụ thể. Với các update/rollout liên tiếp, có thể cần kiểm ReplicaSet hoặc revision annotation để tránh ghép điều kiện của bản triển khai không cùng ý định. Bất kỳ quyết định sửa spec nào sau quan sát cũng phải kiểm expected generation, quyền và field ownership.

## 11. Đối chiếu cloud database: trạng thái provider và khả năng sử dụng

Nhiều cloud database API hoạt động bất đồng bộ:

~~~text
CreateDatabase -> HTTP 202 + providerRequestId
Provider request -> PENDING -> RUNNING -> COMPLETED
Database resource -> CREATING -> AVAILABLE
Network/secret binding -> PENDING -> READY
Ứng dụng thử kết nối -> có thể thất bại vì routing/ACL
~~~

Trong hợp đồng `PROVISION_DATABASE_READY`, việc provider request hoàn tất **chưa đủ** nếu database chưa có state/endpoint như yêu cầu. IDP cần quyết định những thành phần nào thuộc trách nhiệm của lộ trình:

| Điều kiện | Nguồn đọc | Ghi chú |
| --- | --- | --- |
| Provider request được hoàn tất | Operation/status API | Có thể trả resource ID |
| DB đúng account, region và tier | Resource describe API | Đối chiếu intent và scope |
| DB có state khả dụng | Provider resource status | Không nhất thiết đồng nghĩa app kết nối được |
| Credential secret đã tạo/binding đúng | Secret manager/reference metadata | Không log hoặc trả raw secret |
| Network access đã được policy cho phép | Network/security config | Không tự mở firewall rộng để “test thành công” |
| Connectivity từ workload được duyệt | Probe tối thiểu/health endpoint | Chỉ nếu contract có yêu cầu; tôn trọng bảo mật |
| Backup/retention được cấu hình | Provider config | Có thể là điều kiện bắt buộc với production |

### Timeouts và xử lý mơ hồ

Nếu worker gửi `CreateDatabase` rồi timeout, đánh dấu `UNKNOWN_OUTCOME` và truy theo request ID hoặc định danh tài nguyên ổn định. Không tạo database thứ hai để “chắc ăn”. Nếu provider trả `AlreadyExists`, không tự coi là hoàn thành: phải đối chiếu account, owner, tier và intent. Nếu conflict, đưa job sang `NEEDS_PLATFORM_ACTION` hoặc sửa theo quy trình, không nhận resource của tenant khác.

## 12. Đối chiếu Git, CI và service catalog

Một onboarding service thành công không chỉ có hạ tầng. Developer cần repository, pipeline và entity catalog được ánh xạ chính xác.

### Repository và template

Cần xác nhận repository được tạo đúng organization/project, owner/team, template revision, default branch, quyền truy cập và thuộc tính bắt buộc. Tạo repo đúng tên nhưng từ **template version khác** có thể gây sai lộ trình chuẩn. Repo có commit của người dùng sau khi tạo thì **không** được tùy ý reset về template cũ khi reconcile.

### CI pipeline

Một pipeline entity tồn tại nhưng không được trigger vì thiếu permission/webhook là tài nguyên chưa đạt công dụng được hứa. Nếu contract yêu cầu pipeline **đã cấu hình**, kiểm settings và triggers; nếu hứa “build đầu tiên thành công”, phải theo dõi build/job cụ thể và artifact digest.

### Service catalog

Catalog projection nên có liên kết tới repository ID/URL, CI pipeline, namespace/resource, owner, lifecycle và operation ID. Nếu một provider callback đến muộn và ghi URL cũ, projection có thể bị lùi phiên bản. Dùng version/revision hoặc đọc lại nguồn chân lý trước update. Nếu resource thật tồn tại nhưng catalog chưa đồng bộ, đây là **partial success**: không xóa tài nguyên chỉ vì catalog chưa phản ánh kịp.

Ví dụ điều kiện hoàn thành:

~~~yaml
onboardingCompletion:
  repository:
    ownerMatchesCatalog: true
    templateRevisionVerified: true
  pipeline:
    configured: true
    enabled: true
  catalog:
    entityExists: true
    repositoryLinked: true
    resourceInventoryLinked: true
  infrastructure:
    namespaceOwnerVerified: true
    databaseReady: true
    deploymentReady: true
  endpoint:
    requiredForThisTemplate: true
    healthCheckPassed: true
~~~

Lược đồ chỉ minh họa. Một template dành cho library hoặc batch job có thể không cần HTTP endpoint; tiêu chí thành công phải theo **loại sản phẩm/lộ trình**, không áp một checklist web service cho mọi service.

## 13. Drift: khi trạng thái thực lệch với trạng thái mong muốn

**Drift** là chênh lệch giữa desired state mà IDP quản lý và observed state của tài nguyên. Drift có thể xuất hiện vì:

- Ai đó sửa trực tiếp trên console cloud hoặc `kubectl edit`.
- GitOps controller và một worker cùng ghi một trường.
- Provider tự thay đổi thuộc tính hoặc thay resource trong quá trình bảo trì.
- Resource bị xóa ngoài IDP.
- Callback cũ áp vào catalog projection sau khi phiên bản mới được chấp nhận.
- Một workflow khác hợp lệ cập nhật desired state và job cũ vẫn dùng snapshot trước đó.
- Secret, network policy, quota hoặc resource ownership đã thay đổi.

Không phải mọi drift đều là sự cố. Có những thành phần **được phép tự điều chỉnh** (ví dụ autoscaler sở hữu số replicas) hoặc được quản lý bởi một hệ thống khác. Verification phải biết **field ownership** và phạm vi mà IDP chịu trách nhiệm, không gọi mọi khác biệt là lỗi.

### Phân loại drift và phản ứng

| Loại drift | Ví dụ | Hành động |
| --- | --- | --- |
| **Expected transient drift** | Controller đang rollout generation mới | Chờ convergence trong deadline |
| **Managed drift có thể sửa an toàn** | Một annotation do IDP sở hữu bị mất | Reconcile theo policy/version |
| **Foreign-owned change** | HPA thay replicas, một công cụ khác sở hữu field | Tôn trọng ownership, không giằng co |
| **Conflicting intent** | Job cũ cố deploy A trong khi desired B | Chặn stale writer, đánh dấu superseded |
| **Security drift** | Firewall mở rộng ngoài policy | Cảnh báo/khắc phục theo policy có quyền và audit |
| **Unknown resource/orphan** | DB tồn tại nhưng không còn owner trong inventory | Quarantine/triage, không tự xóa |
| **Destructive/resource loss** | Resource bị xóa ngoài dự kiến | Đánh giá có nên khôi phục hay cần can thiệp; không tự tạo lại dữ liệu quan trọng mà không hiểu hậu quả |

### Phát hiện không đồng nghĩa được phép sửa

Một verifier có thể có quyền **read-only**. Khi phát hiện drift, nó phát event hoặc tạo reconciliation plan. Worker thực thi sửa đổi phải có quyền, admission và precondition riêng. Với production và thao tác phá hủy, có thể cần phê duyệt. Không dùng quyền của một reconciler toàn cục để tự sửa mọi resource mà không kiểm tenant/owner.

## 14. Reconciliation loop idempotent và có backoff

Một reconciler lý tưởng có tính chất: chạy lại với cùng desired và observed state **không sinh thêm tác động không cần thiết**. Nó tìm delta cần áp, không phát lệnh create/patch/delete theo một lịch cố định bất kể trạng thái.

~~~mermaid
flowchart TD
    A["Reconcile(resourceKey)"] --> D["Đọc desired state + version"]
    D --> O["Observe provider resource + owner"]
    O --> C{"Đối chiếu theo contract"}
    C -->|Matched & Ready| S["Ghi verified evidence, không mutate"]
    C -->|Đang hội tụ| W["Schedule verify sau"]
    C -->|Drift sửa được và policy cho phép| P["Prepare guarded change"]
    P --> M["Apply với expected version/idempotency"]
    M --> W
    C -->|Không rõ kết quả hoặc owner| V["VERIFYING / NEEDS_PLATFORM_ACTION"]
    C -->|Policy từ chối| B["BLOCKED_POLICY"]
    W --> A
~~~

### Mã giả reconciliation

~~~python
async def reconcile_service_resource(resource_key):
    desired = await desired_store.get_latest(resource_key)
    if desired is None:
        return "NO_MANAGED_INTENT"

    observed = await provider.observe(
        resource_id=desired.provider_resource_id,
        resource_key=resource_key,
    )
    diff = compare_owned_fields(desired, observed)

    if diff.owner_mismatch:
        return await report_issue("OWNERSHIP_MISMATCH", desired, observed)

    if diff.is_ready_match:
        return await record_verified_if_generation_current(
            desired, observed
        )

    if diff.is_expected_convergence:
        return await schedule_verification(desired, observed)

    if not diff.mutation_is_allowed:
        return await report_issue("MANUAL_OR_POLICY_ACTION", desired, observed)

    # Không áp một kế hoạch stale: kiểm lại policy/version ngay trước ghi.
    if not await policy.can_apply(desired, diff):
        return await report_issue("POLICY_DENIED", desired, observed)

    return await guarded_ensure_effect(
        resource_key=resource_key,
        desired_version=desired.version,
        expected_resource_version=observed.resource_version,
        operation_key=desired.operation_key,
        change=diff.safe_mutation,
    )
~~~

Đây là **mã giả**. Để tránh race, so version lần cuối và điều kiện tại hệ thống đích phải nhất quán; một kiểm tra trước API call không đủ nếu desired state thay đổi giữa lúc gửi và lúc provider áp dụng. Với Kubernetes có thể dùng compare-and-set qua `resourceVersion`/field ownership, hoặc một controller duy nhất giữ quyền ghi trạng thái mong muốn.

### Giới hạn vòng đối soát

- Rate limit cho provider, backoff + jitter và retry budget.
- Giới hạn concurrency theo tenant/account/resource.
- Chỉ quét tài nguyên thuộc phạm vi quản lý; có pagination và checkpoint.
- Một lỗi provider kéo dài không được gây retry storm.
- Đến deadline, chuyển sang trạng thái cần can thiệp/điều tra thay vì loop vô hạn.
- Drift nghiêm trọng hoặc dữ liệu nhạy cảm có thể yêu cầu human gate.
- Event chỉ là tín hiệu đánh thức; resync định kỳ giúp phát hiện event bị mất.

## 15. Event-driven và polling: phối hợp thay vì chọn một cực đoan

Event/callback giúp cập nhật nhanh nhưng có thể bị giao lặp, đến sai thứ tự hoặc mất. Polling có thể phát hiện thiếu event nhưng nếu tần suất quá cao sẽ vượt rate limit. Một thiết kế thực tế kết hợp:

| Cơ chế | Vai trò | Rủi ro |
| --- | --- | --- |
| Provider webhook | Báo tiến trình gần thời gian thực | Signature/replay, callback muộn hoặc duplicate |
| Kubernetes watch | Nhận thay đổi resource hiệu quả | Watch bị ngắt, cần relist/resync theo resourceVersion |
| Durable timer | Đánh thức verification vào mốc đã lưu | Phải khôi phục sau scheduler restart |
| Periodic resync | Kiểm tra drift và sự kiện bị bỏ lỡ | Tải provider, eventual consistency |
| Manual resync | Operator yêu cầu kiểm chứng có audit | Không được bypass authorization |
| Full inventory reconciliation | Phát hiện orphan/cost ngoài job store | Phải phân trang, phân quyền và tránh action phá hủy mù |

**Event không phải nguồn chân lý chỉ vì nó đến gần thời điểm thực.** Callback `ResourceReady` phải gắn với provider request, resource UID, attempt/generation và nguồn được xác thực; khi mâu thuẫn cần đọc lại trạng thái authoritative trước khi ghi terminal state.

### Idempotency khi event lặp

Nếu callback gửi hai lần, verifier không được mở successor hai lần hoặc gửi thêm lệnh tạo. Dùng event ID/inbox, step transition có điều kiện và outbox cho event tiếp theo. Nếu callback của generation cũ đến sau callback mới, không ghi projection trở lại phiên bản cũ.

## 16. Bằng chứng xác minh: lưu gì để điều tra và audit?

Một job báo `SUCCEEDED` mà không ghi bằng chứng có thể khó giải thích khi resource sau đó bị xóa hoặc thay đổi. Nên lưu **verification evidence** mức tối thiểu, đủ để biết đã quan sát điều gì, ở đâu và khi nào.

~~~json
{
  "operationId": "op-71",
  "stepKey": "await_deployment_ready",
  "verificationId": "ver-29",
  "completionPolicy": "DEPLOYMENT_READY_V2",
  "resource": {
    "cluster": "dev-cluster-a",
    "namespace": "team-billing-dev",
    "name": "billing-api",
    "uid": "deployment-uid-1"
  },
  "expected": {
    "generation": 12,
    "imageDigest": "sha256:<digest>"
  },
  "observed": {
    "generation": 12,
    "updatedReplicas": 3,
    "readyReplicas": 3,
    "availableReplicas": 3
  },
  "source": "kubernetes-api",
  "observedAt": "2026-12-01T09:12:30Z",
  "verifiedAt": "2026-12-01T09:12:31Z",
  "decision": "MATCHED_READY",
  "correlationId": "corr-71"
}
~~~

Những gì **không** nên lưu trong evidence công khai: raw token, kubeconfig, secret values, database password, toàn bộ manifest có secret hoặc response chứa thông tin nhạy cảm. Nếu phải lưu artifact phục vụ điều tra, dùng secret-safe storage với retention/access control và reference từ job.

### Evidence là snapshot, không phải lời hứa vĩnh viễn

Một bước được xác minh lúc 09:12 có thể bị drift hoặc resource xóa lúc 09:30. Khi đó **operation đã hoàn tất lúc 09:12** và **trạng thái resource hiện tại lúc 09:30** là hai sự thật khác nhau. Đừng sửa lịch sử kết quả thành “chưa từng thành công”; hãy ghi thêm sự kiện lifecycle/degraded/drift với mốc thời gian. UI nên phân biệt **last verified** và **current observed**.

## 17. Transactional update: không phát successor trước khi evidence được commit

Khi verification thành công, cần cập nhật step và phát sự kiện cho bước phụ thuộc trong cùng một ranh giới commit:

~~~sql
BEGIN;

-- Commit chỉ nếu bước, attempt và phiên bản đang đúng.
UPDATE platform_steps
SET status = 'SUCCEEDED',
    verified_at = now(),
    evidence_ref = :evidence_ref,
    version = version + 1
WHERE operation_id = :operation_id
  AND step_key = :step_key
  AND status IN ('VERIFYING', 'WAITING_CONVERGENCE')
  AND current_attempt = :attempt_id
  AND version = :expected_version
RETURNING id;

-- Chỉ nếu UPDATE trả về đúng một dòng:
-- ghi verification record, audit và mở successor
-- khi tất cả dependencies của successor đã SUCCEEDED.
-- Ghi outbox StepReady trong CÙNG transaction.

COMMIT;
~~~

Đây là **SQL minh họa**, không phải transaction production hoàn chỉnh: cần constraints, transaction isolation/locking thích hợp, checks đúng generation hiện hành, tránh duplicate outbox và xử lý lỗi lưu evidence. Nếu update trả 0 dòng, cần xác định event trùng, attempt cũ, canceled job hay revision đã bị superseded trước khi ACK.

**Ghi kết quả xác minh và phát successor là một quyết định nguyên tử tại DB IDP**, còn provider vẫn nằm ngoài transaction. Điều này giúp khôi phục sau crash mà không chạy tiếp workflow khi evidence chưa tồn tại.

## 18. Trạng thái thực mâu thuẫn với trạng thái job đã lưu

Một job `SUCCEEDED` nhưng provider hiện báo resource `FAILED` có thể đến từ nhiều nguyên nhân:

1. Đã xác minh đúng tại thời điểm hoàn tất, nhưng resource suy giảm về sau.
2. Đã chỉ ghi `SUCCEEDED` từ HTTP 2xx mà chưa quan sát readiness.
3. Evidence thuộc generation/UID cũ, resource đã được thay thế.
4. Provider callback đến sai thứ tự hoặc projection cập nhật trễ.
5. Resource bị sửa thủ công hoặc automation khác ghi đè.
6. Catalog mapping/owner sai khiến IDP đang kiểm một resource khác.
7. Đã có yêu cầu xóa/cancel hợp lệ sau khi job hoàn tất.

Phải phân biệt **historical job outcome** với **current resource health**. Một quy trình điều tra:

~~~mermaid
flowchart TD
    A["Job SUCCEEDED nhưng resource không khớp"] --> B["Đọc evidence và mốc verifiedAt"]
    B --> C["Đối chiếu UID/owner/generation"]
    C --> D{"Cùng resource và cùng version?"}
    D -->|Không| M["STALE_PROJECTION / SUPERSEDED / OWNERSHIP_MISMATCH"]
    D -->|Có| E{"Đã Ready rồi mới suy giảm?"}
    E -->|Có| DR["LIFECYCLE_DEGRADED + incident/reconcile"]
    E -->|Không / chưa có evidence| Q["INVALID_COMPLETION / cần điều tra"]
    M --> R["Sửa projection hoặc điều tra mapping"]
    DR --> F["Đánh giá repair policy và bảo vệ dữ liệu"]
    Q --> F
    F --> V["Quan sát lại + commit kết quả mới có audit"]
~~~

Nếu hợp đồng sản phẩm chỉ kết thúc provisioning rồi bàn giao tài nguyên cho team, sự cố runtime sau đó có thể thuộc hệ thống vận hành và không phải “job ban đầu thất bại”. Nếu IDP hứa managed lifecycle, reconciler phải tiếp tục theo dõi và xử lý drift theo policy. Cần nói rõ trách nhiệm này trên portal.

## 19. Phát hiện tài nguyên mồ côi và inventory reconciliation

Thao tác ghi có thể thành công ở provider nhưng worker chết trước commit. Sau một sự cố database hoặc thay đổi workflow, IDP có thể có resource tồn tại ngoài inventory, gây chi phí và rủi ro quyền.

Một **full inventory reconciliation** đối chiếu hai tập:

- **Expected managed resources:** desired state, resource registry, operation/effect journal.
- **Observed provider resources:** liệt kê theo account/region/cluster/tenant scope và owner marker có kiểm tra.

Có thể chia kết quả:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `MATCHED` | Resource mong đợi tồn tại đúng owner/spec | Cập nhật last observed |
| `MISSING_EXPECTED` | Inventory có nhưng provider không còn resource | Kiểm eventual consistency/deletion; khôi phục hay báo lỗi |
| `UNTRACKED_OBSERVED` | Provider có resource chưa ánh xạ inventory | Tìm operation key/owner, quarantine/triage |
| `DUPLICATE_BUSINESS_KEY` | Nhiều resource cho cùng ý định nghiệp vụ | Điều tra, không xóa tự động nếu có dữ liệu |
| `OWNERSHIP_CONFLICT` | Resource trùng name nhưng owner khác | Chặn adoption, security review |
| `DRIFTED_CONFIG` | Có resource nhưng khác desired fields | Phân loại trước sửa |
| `PENDING_DELETION` | Đã yêu cầu delete nhưng chưa hoàn tất | Theo dõi finalizer/retention/provider state |

**Untracked không đồng nghĩa được phép xóa.** Một database không có inventory có thể đã có dữ liệu quan trọng hoặc thuộc workflow khác. Automation cleanup phải có giới hạn phạm vi, kiểm owner/UID, dữ liệu/retention, approval và audit trước bất kỳ thao tác phá hủy nào.

### Quy tắc ownership của nguồn inventory

- Không nhận một resource vào tenant A chỉ vì nó có tag `team=A` do client có thể tự sửa.
- So sánh account/project, resource UID, operation key, creator identity và catalog owner khi có.
- Resource được bàn giao hoặc nhập vào quản lý cần quy trình **adoption/transfer ownership** rõ, không chỉ thay một nhãn.
- Lịch sử resource đã xóa có thể cần tombstone để callback muộn không nhận tên mới làm resource cũ.

## 20. Giới hạn phạm vi ảnh hưởng của reconciliation

Một reconciler có quyền sửa drift thường nguy hiểm hơn một verifier read-only. Nếu nó dùng quyền cluster-admin hoặc cloud admin và sửa mọi resource có tên gần giống, một bug có thể ảnh hưởng diện rộng.

Các lớp bảo vệ:

1. **Phân tách quyền:** verifier chỉ đọc; mutating reconciler sử dụng workload identity theo tenant/environment/provider.
2. **Resource scope:** kiểm cluster/account/namespace, resource UID và owner từ nguồn tin cậy.
3. **Expected version:** CAS/ETag/resourceVersion khi provider hỗ trợ; dùng single-writer desired state khi phù hợp.
4. **Allowed mutation:** chỉ sửa trường/loại tài nguyên mà IDP sở hữu.
5. **Policy check:** production, secrets, quota, network và deletes có quyết định riêng.
6. **Max affected resources:** mỗi run hoặc batch có giới hạn và dry-run khi cần.
7. **Rate/concurrency:** per-tenant/provider/cluster limits, retry budget và circuit breaker.
8. **Escalation:** mismatch owner, resource chứa dữ liệu hoặc side effect không rõ thì dừng.
9. **Audit:** ghi before/after evidence, quyết định policy và chủ thể thực thi.
10. **Kill switch:** có thể tạm dừng mutation mà vẫn cho phép quan sát và kiểm kê.

Một **vòng đối soát** không có giới hạn cũng có thể gây retry storm vào provider đang quá tải. Tách polling/read budget khỏi mutate/write budget; chỉ tăng số worker khi có bằng chứng dependency và quota đáp ứng.

## 21. API và UX: hiển thị “đã gửi”, “đang xác minh” và “sẵn sàng”

Một self-service API có thể trả `202 Accepted` khi đã commit operation:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-71
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-71
Content-Type: application/json

{"operationId":"op-71","status":"ACCEPTED"}
~~~

Sau khi tạo resource nhưng chưa Ready:

~~~json
{
  "operationId": "op-71",
  "status": "VERIFYING",
  "currentStep": "provision_database",
  "message": "Database đã được nhà cung cấp nhận yêu cầu; đang xác minh khả năng sử dụng.",
  "resource": {
    "kind": "Database",
    "displayName": "billing-api-dev-db",
    "observedState": "CREATING",
    "lastObservedAt": "2026-12-01T09:10:00Z"
  },
  "verification": {
    "result": "MATCHED_NOT_READY",
    "nextCheckAt": "2026-12-01T09:10:15Z",
    "deadlineAt": "2026-12-01T09:20:00Z"
  },
  "actionRequired": false,
  "links": {"self": "/v1/operations/op-71"}
}
~~~

Đây là contract minh họa. UI cần giải thích vì sao đang chờ, thời điểm quan sát và hành động tiếp theo. Không hiển thị raw credentials/provider exception hoặc resource của tenant khác. Một resource đã được tạo nhưng chưa Ready không nên bị ẩn; developer cần thấy inventory phù hợp quyền, để không gửi lại yêu cầu tạo trùng.

### Tách trạng thái operation và resource

| Operation status | Resource status | Ý nghĩa người dùng |
| --- | --- | --- |
| `ACCEPTED` | Chưa có | Yêu cầu đã ghi nhận, chưa thực thi |
| `SUBMITTED` | `CREATING` | Provider đã nhận, chưa sẵn sàng |
| `VERIFYING` | `CREATING/UNKNOWN` | IDP đang đối chiếu, không nên tạo lại |
| `WAITING_CONVERGENCE` | Có resource nhưng chưa Ready | Đang rollout/provision |
| `SUCCEEDED` | `READY` tại mốc hoàn tất | Đã đạt contract tại thời điểm xác minh |
| `SUCCEEDED` | `DEGRADED` về sau | Job lịch sử thành công; tài nguyên đang suy giảm |
| `PARTIAL_ACTION_REQUIRED` | Một số resource READY, một số lỗi | Cần sửa và tiếp tục hoặc cleanup có kiểm soát |
| `NEEDS_PLATFORM_ACTION` | Mismatch owner/unknown outcome | Đội platform điều tra, không tự mutate |

**Không đồng nhất “status hiện tại của tài nguyên” với “kết quả một lần onboarding trong lịch sử”.** Portal có thể hiển thị hai trường cạnh nhau, kèm `lastVerifiedAt`.

## 22. SLO, metrics và cảnh báo theo mức độ hội tụ

Muốn đo developer experience, cần biết thời gian từ lúc gửi yêu cầu đến khi **thật sự có resource dùng được**, không chỉ latency của HTTP API.

| Metric | Điều đo | Ý nghĩa |
| --- | --- | --- |
| `idp_operation_accepted_total` | Số yêu cầu đã commit | Nhu cầu self-service |
| `idp_resource_verification_total{result,kind}` | Outcome của các lần verify | Tỷ lệ mismatch/not-ready |
| `idp_time_to_verified_ready_seconds{template}` | Thời gian tới khi đạt contract | Giá trị thực cho developer |
| `idp_verification_wait_seconds{kind}` | Thời gian chờ provider hội tụ | Tối ưu polling/deadline |
| `idp_unknown_outcome_steps` | Side effect chưa rõ | Rủi ro duplicate/orphan |
| `idp_resource_drift_detected_total{kind,reason}` | Mismatch sau khi tạo | Chất lượng quản trị/lifecycle |
| `idp_reconciliation_repairs_total{action}` | Số sửa drift được phép | Hiệu quả controller |
| `idp_reconciliation_blocked_total{reason}` | Lỗi owner/policy/data | Guardrail và runbook |
| `idp_inventory_orphan_resources` | Resource provider chưa ánh xạ | Chi phí và bảo mật |
| `idp_resource_observation_age_seconds` | Độ cũ của quan sát | Cache/projection stale |
| `idp_provider_observation_errors_total{provider}` | Lỗi đọc provider | Dependency health |
| `idp_verification_deadline_exceeded_total` | Không xác minh kịp | Tác động SLO |
| `idp_catalog_link_mismatches_total` | Liên kết catalog/resource sai | Self-service discoverability |

Dùng labels cardinality thấp như `kind`, `environment`, `reason`. Không đưa `operationId`, resource UID hoặc tên người dùng làm metric label. Các ID chi tiết nên ở log/trace/audit có phân quyền. Đừng ghi raw secret, kubeconfig hoặc database password trong evidence.

### SLO ví dụ

Một lộ trình deploy dev có thể đặt **mục tiêu** “95% deploy hợp lệ đạt điều kiện Ready của revision mong muốn trong 5 phút, khi hệ thống phụ thuộc nằm trong điều kiện hoạt động được xác định”. Đây chỉ là ví dụ; cần xác định scope và thời gian dừng/chờ approval có được tính hay không, rồi đo từ sự kiện `acceptedAt` đến `verifiedReadyAt`.

SLO phải mô tả kết quả **có ý nghĩa với developer**, không phải “95% worker đã gửi xong lệnh patch”.

## 23. Runbook khi job và resource không khớp

Khi portal báo tạo DB thành công nhưng provider hiện không có DB, hoặc Deployment báo Ready nhưng endpoint 502, cần điều tra theo một thứ tự giảm rủi ro:

1. **Xác nhận operation**: lấy operation ID, request snapshot, người yêu cầu/tenant, template/workflow version.
2. **Đọc evidence**: provider request ID, resource UID, desired generation, verifiedAt, source và completion policy đã dùng.
3. **Tra nguồn chân lý**: kiểm resource thực ở account/cluster/namespace đúng, không tin cache/catalog projection cũ.
4. **So sánh version và ownership**: resource có được thay thế, chuyển owner, xóa hoặc có desired revision mới hơn không?
5. **Xác định thời điểm**: đã từng đúng rồi suy giảm, hay chưa bao giờ có evidence đạt điều kiện?
6. **Phân loại sai lệch**: eventual consistency, not-ready, config mismatch, owner conflict, provider outage, lost event, stale callback hoặc resource deletion.
7. **Chọn đường xử lý**: chờ có giới hạn, re-read/reconcile, forward recovery, sửa desired state có version, compensation hoặc manual review.
8. **Kiểm policy và blast radius** trước mutation, đặc biệt với prod, secrets, network và deletes.
9. **Ghi audit/evidence mới** và cập nhật portal; không xóa lịch sử đã được xác minh tại thời điểm trước.
10. **Đánh giá lỗ hổng completion contract**: vì sao IDP báo thành công khi điều kiện thực tế chưa đạt?

Không dùng lệnh kiểu “delete và tạo lại tất cả” để sửa mismatch chưa rõ. Với resource có dữ liệu, cần bảo vệ retention, backup, ownership và phê duyệt phù hợp.

## 24. Kiểm thử hỏng hóc và đối chiếu trạng thái thực tế

Các bài test cần kiểm tra **provider state thực hoặc mock có mô hình bất đồng bộ đáng tin**, không chỉ kết quả hàm worker.

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Provider trả `202` nhưng resource vẫn `CREATING` | Job/step không báo Ready sớm |
| Database được tạo rồi provider báo `FAILED` | IDP ghi nguyên nhân, inventory và partial state đúng |
| CreateDB timeout sau khi provider đã tạo | `VERIFYING`, tra operation/resource ID, không tạo trùng |
| Read-after-write trả `404` do eventual consistency | Không coi ngay là `CONFIRMED_NOT_APPLIED` |
| Provider status API trả `503` | Retry đọc có giới hạn, không tạo DB mới |
| Repo đúng tên nhưng owner khác | `OWNERSHIP_MISMATCH`, chặn adoption |
| Resource cùng tên bị xóa/tạo lại với UID khác | Không nhận UID mới như kết quả của job cũ |
| Pipeline tồn tại nhưng disabled | Không báo pipeline Ready nếu contract yêu cầu enabled |
| Catalog trỏ đến repo revision cũ | Phát hiện mismatch và sửa projection có version |
| Kubernetes patch thành công nhưng Pod CrashLoopBackOff | Step deploy không đạt Ready, cung cấp lý do |
| Deployment Ready cho generation cũ | Không hoàn tất generation mới |
| Image desired đổi trong lúc worker đang verify | CAS/version chặn ghi kết quả stale |
| Controller GitOps và workflow cùng patch một field | Phát hiện ownership conflict, chọn nguồn chân lý |
| Hai verifier cùng xử lý callback Ready | Chỉ một transition/outbox có hiệu lực |
| Callback Ready đến muộn sau operation bị cancel | Không hồi sinh job; ghi evidence và đối soát |
| Event Ready mất nhưng provider đã hội tụ | Periodic resync phát hiện và hoàn tất |
| Scheduler/worker restart giữa hai lần poll | `nextVerifyAt` và evidence được phục hồi |
| Full inventory thấy DB không có operation trong ledger | Quarantine/triage, không auto-delete |
| Cleanup resource nhận HTTP thành công nhưng finalizer còn | Không báo resource removed sớm |
| Policy revoke trước khi reconciler sửa drift | Không mutate vượt quyền |
| Resource `READY` lúc 09:00 nhưng `DEGRADED` lúc 09:30 | Lịch sử success giữ nguyên, lifecycle health cập nhật |
| Hệ thống quan sát quá tải do polling | Backoff/rate limits giữ provider ổn định |
| Resource có dữ liệu nhưng mismatch cấu hình | Không reset/xóa mù; yêu cầu review hợp lệ |
| Tenant A đoán operation ID tenant B | Không xem evidence/resource hoặc kích hoạt reconcile của tenant khác |

### Bài tập 1: Job thành công, tài nguyên chưa sẵn sàng

Worker tạo database và nhận `HTTP 202`. Portal ngay lập tức hiển thị `SUCCEEDED`, nhưng developer không kết nối được. Thiết kế nào sai?

**Gợi ý:** hệ thống đã coi `Accepted` là `Ready`. Cần verification contract, theo dõi resource state đến `AVAILABLE` và các điều kiện kết nối mà lộ trình đã hứa, deadline và evidence.

### Bài tập 2: `404` ngay sau lệnh tạo

Provider đã chấp nhận request nhưng GET resource trả `404` trong 10 giây đầu. Có nên gọi Create lần nữa?

**Gợi ý:** chưa đủ bằng chứng. Tra provider request ID/idempotency key, tôn trọng eventual consistency, retry **đọc** trong deadline và chỉ gửi lại lệnh tạo khi an toàn.

### Bài tập 3: Callback của phiên bản cũ

Op-A deploy image A; op-B deploy image B rồi đạt Ready. Callback của op-A đến muộn. Kết quả nào phải ghi?

**Gợi ý:** callback A là evidence thuộc generation cũ. Không ghi image A thành current desired hoặc hoàn tất B; giữ lịch sử A và đối chiếu thế hệ đang quản lý.

### Bài tập 4: Resource mồ côi có dữ liệu

Full inventory phát hiện một DB không được ghi trong job store nhưng có dữ liệu. Nên tự động xóa vì “không nằm trong desired state” không?

**Gợi ý:** không. Xác minh account/owner, operation key, retention, backup và mức độ sử dụng; quarantine/manual triage trước bất kỳ quyết định phá hủy.

### Bài tập 5: Kiểm tra Ready có đủ không?

Deployment báo ba replicas Ready, nhưng Ingress 502. Lộ trình deploy của IDP đã hứa “URL có thể dùng được”. Có được báo operation thành công?

**Gợi ý:** chưa đạt completion contract. Cần xác minh route/TLS/health từ điểm quan sát thích hợp, tách readiness của Deployment khỏi khả năng truy cập endpoint.

## 25. Checklist triển khai verified outcomes trong IDP

1. **Định nghĩa completion contract theo từng step/template:** accepted, applied hay ready/usable, không dùng HTTP 2xx làm chuẩn chung.
2. **Định nghĩa nguồn chân lý:** desired state, provider observed state, catalog ownership và policy có phạm vi riêng.
3. **Mang theo danh tính đủ mạnh:** operation ID, provider request ID, resource UID, owner/tenant, desired version, stable operation key.
4. **Lưu evidence bền vững:** observedAt, source, version, condition, verification result và lý do; không lưu secret.
5. **Tách execution và verification states:** `SUBMITTED`, `VERIFYING`, `WAITING_CONVERGENCE`, `MATCHED`, `MISMATCHED`.
6. **Chịu được eventual consistency:** `NOT_FOUND_PENDING` khác `CONFIRMED_NOT_APPLIED`; không retry write mù.
7. **Có scheduler và timer bền vững:** `nextVerifyAt`, deadline, retry budget, crash recovery và resync.
8. **Chống event lặp/muộn:** inbox, attempt/version checks và transactional outbox cho successor.
9. **Kiểm đúng Kubernetes/cloud semantics:** generation, revision, readiness/availability, provider status và owner.
10. **Đối soát catalog và inventory:** đúng link giữa service/repo/pipeline/namespace/database, phát hiện orphan.
11. **Phân loại drift:** transient vs managed vs foreign-owned; không sửa field không thuộc IDP.
12. **Giảm blast radius:** read-only verifier khi có thể, mutation riêng với RBAC/policy, UID/version và giới hạn batch.
13. **Tách historical outcome với current health:** giữ lastVerifiedAt và lifecycle status hiện tại.
14. **UX minh bạch:** developer thấy resource đã tạo, điều kiện còn thiếu, hành động tiếp theo và thời gian chờ.
15. **Đo time-to-verified-ready:** SLO và metric phản ánh tài nguyên sử dụng được, không chỉ thời gian worker return.
16. **Kiểm thử fault injection:** provider 202/404/503, callback lặp/muộn, rollout sai generation, resource thay owner, restart và cleanup chưa hoàn tất.

## Ghi nhớ

**Hoàn tất một lời gọi API không đồng nghĩa hoàn tất một công việc nghiệp vụ.** Trong IDP, mỗi step cần điều kiện thành công có thể kiểm chứng bằng nguồn chân lý và bằng chứng đủ mới: đúng tài nguyên, đúng chủ sở hữu, đúng phiên bản, đúng cấu hình và đạt mức sẵn sàng đã hứa.

Đối soát là cầu nối giữa **ý định được chấp nhận**, **lệnh đã gửi** và **thực tế ở Git, CI, Kubernetes, cloud hoặc service catalog**. Khi kết hợp durable verification, chống lặp, policy guardrails, resource inventory và trải nghiệm trạng thái rõ ràng trên portal, nền tảng có thể phục hồi sau timeout/restart, phát hiện drift và tránh đánh dấu thành công sai. Đó là điều kiện để self-service có thể tin cậy và vận hành lâu dài.
