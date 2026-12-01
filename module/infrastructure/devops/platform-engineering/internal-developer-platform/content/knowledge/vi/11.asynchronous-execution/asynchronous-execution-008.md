# Xử lý thành công một phần và thao tác bù giữa nhiều hệ thống

Một nút **Create service** trong **Internal Developer Platform (IDP)** có thể kích hoạt nhiều hệ thống độc lập: tạo repository từ template ở Git provider, cấu hình CI/CD, đăng ký service catalog, cấp namespace và quota trên Kubernetes, tạo database ở cloud provider rồi triển khai ứng dụng. Mỗi hệ thống có trạng thái, quyền truy cập, độ trễ và chính sách retry riêng. **Không có một transaction ACID bao trùm tất cả** để chắc chắn hoặc mọi hệ thống đều thay đổi, hoặc không hệ thống nào thay đổi.

Giả sử repository và pipeline đã được tạo, namespace đã cấp xong, nhưng database bị chính sách từ chối hoặc Deployment không đạt `Ready`. IDP phải trả lời: *những gì đã tạo còn dùng được không; tiếp tục sửa lỗi hay dọn dẹp; tài nguyên nào được phép xóa; ai chịu trách nhiệm; và người dùng sẽ nhìn thấy trạng thái nào?*

Đây là bài toán **thành công một phần (partial success)** và **thao tác bù (compensation)** trong thực thi bất đồng bộ. Với mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, mục tiêu là thiết kế nền tảng như **một sản phẩm nội bộ**: developer được tự tạo dịch vụ, cấp tài nguyên và triển khai theo lộ trình chuẩn; service catalog, template, self-service API và policy guardrail phải duy trì được tính đúng đắn ngay cả khi một quy trình đa hệ thống chỉ hoàn thành một phần.

Bài học trình bày cách mô hình hóa kết quả từng bước, chọn giữa **forward recovery** và **compensation**, xây dựng Saga có lưu trạng thái bền vững, bảo vệ dữ liệu/quyền, giải quyết lỗi khi chính thao tác bù thất bại và đưa ra trải nghiệm rõ ràng cho người dùng.

## 1. Thành công một phần xảy ra ở đâu?

Xét lộ trình tạo dịch vụ `billing-api` cho nhóm `team-billing`:

| Mã bước | Hệ thống | Tác động | Kết quả trong tình huống |
| --- | --- | --- | --- |
| `A` | Self-service API / policy | Kiểm tra người yêu cầu và template | `SUCCEEDED` |
| `B` | Git provider | Tạo repository từ template | `SUCCEEDED` |
| `C` | CI provider | Cấu hình pipeline | `SUCCEEDED` |
| `D` | Service catalog | Đăng ký entity và owner | `SUCCEEDED` |
| `E` | Kubernetes | Cấp namespace và quota | `SUCCEEDED` |
| `F` | Cloud database provider | Yêu cầu cấp DB và kiểm tra `Ready` | `FAILED` do region không được phép |
| `G` | Kubernetes / GitOps | Deploy ứng dụng | `BLOCKED` vì phụ thuộc `F` |
| `H` | Portal | Công bố kết quả onboarding | Chưa hoàn thành |

~~~mermaid
flowchart TD
    A["A. Validate & policy"] --> B["B. Repository"]
    B --> C["C. CI pipeline"]
    B --> D["D. Service catalog"]
    A --> E["E. Namespace & quota"]
    C --> F["F. Provision DB"]
    D --> F
    E --> F
    F -->|Thành công| G["G. Deploy & await Ready"]
    G --> H["H. Onboarding complete"]
    F -->|Thất bại| X{"Quyết định khôi phục?"}
    X -->|Sửa rồi tiếp tục| R["Giữ tài nguyên hợp lệ, sửa region"]
    X -->|Dọn phần có thể hoàn tác| K["Chạy kế hoạch compensation"]
    X -->|Chưa thể tự động quyết định| M["PARTIAL_NEEDS_ACTION"]
~~~

Nếu IDP chỉ ghi một cờ `job.status=FAILED`, thông tin quan trọng bị mất: repository, pipeline, catalog entry và namespace **đã tồn tại**. Developer có thể bấm Create lần nữa và gây xung đột tên hoặc tạo nhiều tài nguyên. Đội platform cũng khó biết phần nào cần dọn và phần nào phải giữ để sửa tiếp.

**Nguyên tắc:** trạng thái công việc tổng thể và trạng thái tác động từng hệ thống phải được quản lý riêng. `FAILED` của bước cấp DB không biến những tác động đã thành công thành “chưa hề xảy ra”.

## 2. Transaction cục bộ khác giao dịch đa hệ thống

Một transaction trong PostgreSQL có thể cùng lúc cập nhật job state, step state và outbox event. Nhưng nó **không** thể tự động rollback một repository đã tạo trên Git provider hoặc một database do cloud API cấp phát.

| Tầng | Có thể có atomic transaction? | Giới hạn |
| --- | --- | --- |
| Một database của IDP | Có, với transaction và isolation phù hợp | Chỉ áp dụng dữ liệu thuộc cùng transaction |
| Job state + outbox cùng database | Có | Relay có thể publish lặp, consumer phải idempotent |
| Git provider và Kubernetes | Không có một transaction ACID chung trong thiết kế thông thường | Mỗi bên commit độc lập |
| Cloud database và service catalog | Không có rollback nguyên tử xuyên provider | Xóa DB có thể mất dữ liệu, catalog update có thể đã được đọc |
| Approval và thao tác cấp quyền | Không phải một transaction đơn giản | Quyền/policy có thể thay đổi theo thời gian |
| Notification đã gửi | Thường không thể “rút lại” điều người nhận đã thấy | Chỉ có thể gửi thông báo đính chính khi phù hợp |

Vì thế **compensation không phải database rollback**. Nó là *một hoạt động nghiệp vụ mới* nhằm giảm thiểu hoặc xử lý tác động của một bước đã hoàn tất.

Ví dụ, để “bù” bước tạo repository, có thể:
- Xóa repository **nếu** chưa có dữ liệu người dùng và chính sách cho phép;
- Archive hoặc khóa repository nếu đã có commit quan trọng;
- Giữ repository và đánh dấu `onboarding-incomplete` nếu developer cần sửa rồi tiếp tục.

Cả ba đều có thể là lựa chọn hợp lệ. “Đảo ngược chính xác” không phải lúc nào cũng khả thi hoặc an toàn.

## 3. Phân loại side effect trước khi thiết kế bù

Không nên mặc định mọi bước đều có hàm `undo()`. Đánh giá rủi ro và ownership của từng hiệu ứng:

| Tác động | Có thể bù như thế nào? | Điều kiện an toàn |
| --- | --- | --- |
| Tạo repository | Delete hoặc archive/quarantine | Kiểm đúng owner, dấu `createdByOperation`, chưa có dữ liệu phải giữ |
| Tạo pipeline | Disable/delete pipeline do IDP quản lý | Không vô tình xóa pipeline đã được team tiếp quản |
| Đăng ký catalog entry | Đánh dấu `ProvisioningFailed` hoặc xóa entity tạm | Không xóa entity của service đã tồn tại trước job |
| Tạo namespace | Xóa namespace hoặc giữ theo TTL | Phải kiểm owner, PVC, workload và finalizer; dữ liệu cần bảo vệ |
| Reserve quota | Release đúng reservation ID | Không giải phóng quota của job khác |
| Cấp database | Deprovision nếu thực sự rỗng và được phép; có thể chọn giữ/quarantine | Data retention, backup, cost, tenant ownership, approval |
| Tạo secret/credential | Revoke/rotate credential đã cấp | Cần xác minh không làm gián đoạn workload khác |
| Deploy image | Đặt desired revision mới hoặc rollback có kiểm soát | Dùng expected version, không ghi đè hotfix mới |
| Gửi email/notification | Gửi đính chính khi cần | Không thể thu hồi thông báo đã đọc |
| Gọi webhook của hệ thống thứ ba | Có thể gửi sự kiện bù nếu contract hỗ trợ | Không chắc hệ thống nhận sẽ xử lý như rollback |

Phân nhóm hành động:

- **Reversible:** có thao tác đảo hợp lệ và điều kiện kiểm chứng rõ, ví dụ release một quota reservation còn thuộc job.
- **Conditionally reversible:** có thể dọn **khi chưa phát sinh dữ liệu/chuyển giao ownership**, ví dụ xóa namespace mới và rỗng.
- **Non-reversible:** không thể hoặc không được phép đảo hoàn toàn, ví dụ email đã gửi hoặc dữ liệu đã bị xóa.
- **Compensable by another business action:** không trả về trạng thái cũ hoàn toàn, nhưng có hành động thích hợp, ví dụ revoke token, archive repo hoặc tạo một request hoàn tiền hợp lệ.

**Chú ý:** quyền “có API delete” không đồng nghĩa “được phép delete”. Lưu trạng thái kết quả, tính nhạy cảm của dữ liệu và quyết định policy trong mỗi kế hoạch compensation.

## 4. Chọn forward recovery, compensation hay giữ nguyên để can thiệp

Khi một bước thất bại, có ba hướng chính:

| Hướng | Mô tả | Nên chọn khi |
| --- | --- | --- |
| **Forward recovery** | Khắc phục nguyên nhân rồi tiếp tục các bước chưa hoàn thành, tận dụng tài nguyên đã tạo | Đầu ra còn dùng được, idempotency tốt, dữ liệu cần giữ, developer có thể sửa input |
| **Compensation** | Thực hiện những thao tác bù phù hợp để xử lý tác động đã tạo | Không thể tiếp tục theo policy, tài nguyên tạm không cần giữ, cleanup an toàn và được phép |
| **Manual decision / partial state** | Giữ nguyên, cô lập/quarantine và yêu cầu chủ thể có quyền quyết định | Kết quả bên ngoài chưa rõ, có dữ liệu nhạy cảm, thiếu quyền cleanup, tác động không thể hoàn tác |

~~~mermaid
flowchart TD
    F["Một bước thất bại"] --> C{"Lỗi có thể phục hồi với cùng ý định?"}
    C -->|Có| R["Retry có giới hạn / tiếp tục bước"]
    C -->|Không| D{"Ý định có thể sửa mà giữ kết quả trước?"}
    D -->|Có| FR["Forward recovery: revision mới + validate"]
    D -->|Không| X{"Các side effect còn lại có được phép dọn?"}
    X -->|Tất cả an toàn theo policy| CP["Compensate theo thứ tự phụ thuộc"]
    X -->|Một phần hoặc chưa rõ| M["PARTIAL_NEEDS_ACTION"]
    CP --> V{"Compensation đã xác minh?"}
    V -->|Có| CC["COMPENSATED / terminal"]
    V -->|Không| M
    M --> H["Owner xử lý, audit và runbook"]
~~~

**Forward recovery** thường là lựa chọn tốt hơn khi thành quả đã tạo có giá trị cho developer và việc xóa có rủi ro. Ví dụ DB production đã được cấp và có dữ liệu, deploy lỗi vì cấu hình image: sửa image và deploy lại thay vì tự động xóa database.

**Compensation** thường phù hợp với tài nguyên tạm/không chứa dữ liệu, như preview environment chưa được bàn giao, nếu chính sách cleanup đã được định nghĩa.

Không để hệ thống tự động chọn “xóa tất cả để sạch” chỉ vì job tổng thể thất bại. Quyết định phải dựa trên **loại tài nguyên, môi trường, dữ liệu, owner, trạng thái chuyển giao và chính sách hiện tại**.

## 5. Saga: chuỗi transaction cục bộ và hành động bù

**Saga** là một cách tổ chức quy trình nhiều bước trong đó mỗi bước thực hiện một thay đổi cục bộ/side effect, và khi cần có thể kích hoạt các **compensating actions** được thiết kế trước. Saga không tạo ra tính nguyên tử toàn cục; nó tạo ra **quy trình xử lý thất bại rõ ràng**.

Ví dụ tuần tự:

~~~text
T1: EnsureRepository      C1: ArchiveOrDeleteRepositoryIfSafe
T2: EnsurePipeline        C2: DisableOrDeletePipelineIfSafe
T3: RegisterCatalog       C3: MarkFailedOrRemoveTransientCatalogEntry
T4: ReserveNamespace      C4: CleanupNamespaceIfSafe
T5: ProvisionDatabase     C5: DeprovisionOrQuarantineDatabaseIfAllowed
T6: DeployService         C6: RestoreSafeDesiredRevision / stop rollout
~~~

Khi `T5` thất bại, cần xem `T5` đã tạo side effect hay chưa; sau đó đánh giá khả năng bù `T4, T3, T2, T1`. Nếu dependency tuần tự và mỗi compensation phụ thuộc vào kết quả bước sau đã được giải quyết, thường chạy **theo thứ tự ngược**.

Tuy nhiên, đối với DAG có nhánh song song, **không đơn giản đảo danh sách theo thứ tự commit**. Cần quan hệ phụ thuộc, ranh giới ownership và khả năng dọn độc lập: ví dụ catalog entry có thể tham chiếu repo, pipeline tham chiếu repo; phải giải quyết phụ thuộc trước khi xóa repo.

~~~mermaid
flowchart LR
    A["Create repo"] --> B["Create CI"]
    A --> C["Register catalog"]
    A --> D["Create namespace"]
    B --> E["Provision DB / deploy"]
    C --> E
    D --> E
    E -->|Không thể tiếp tục| X["Compensation plan"]
    X --> CB["Disable CI"]
    X --> CC["Mark catalog failed"]
    X --> CD["Cleanup namespace khi an toàn"]
    CB --> CA["Archive repo sau khi kiểm các tham chiếu"]
    CC --> CA
    CD --> CA
~~~

Mỗi bước bù cũng là **một bước bất đồng bộ có thể thất bại**, có retry/deadline/idempotency và có thể phải chờ quyết định từ con người.

## 6. Saga orchestration và choreography

Có hai cách phối hợp Saga thường gặp:

| Phương án | Cách vận hành | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Orchestration** | Một workflow coordinator quyết định bước tiếp theo, lỗi và kế hoạch bù | Dễ theo dõi trạng thái, deadline, approval, thứ tự phụ thuộc | Coordinator/history cần độ bền và versioning |
| **Choreography** | Các dịch vụ trao đổi sự kiện; mỗi dịch vụ phản ứng và phát sự kiện tiếp | Các hệ thống tương đối độc lập, ít điều phối tập trung | Khó thấy tổng quan, dễ vòng lặp và sai thứ tự, khó bù khi quy trình phức tạp |

Với **IDP có lộ trình chuẩn**, orchestration thường dễ cung cấp trải nghiệm nhất quán hơn: portal có operation ID, từng step, trạng thái compensation, owner và đường xử lý. Choreography vẫn hợp lý cho các hoạt động ít phụ thuộc, chẳng hạn sau khi service tạo xong thì nhiều hệ thống nhận event để cập nhật catalog search, analytics hoặc thông báo.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant WF as Saga orchestrator
    participant Git as Git provider
    participant K8s as Kubernetes
    participant Cloud as DB provider
    participant Store as Durable saga state

    Dev->>API: Create billing-api
    API->>WF: Start saga (operationId)
    WF->>Store: Ghi intent/version
    WF->>Git: Ensure repository
    Git-->>WF: repoId
    WF->>Store: Commit T1 SUCCEEDED + output
    WF->>K8s: Ensure namespace
    K8s-->>WF: namespace Ready
    WF->>Store: Commit T2 SUCCEEDED + output
    WF->>Cloud: Provision database
    Cloud-->>WF: Region not allowed
    WF->>Store: T3 FAILED, chọn recovery plan
    alt Forward recovery
        WF-->>API: PARTIAL_ACTION_REQUIRED: sửa region
    else Compensation được duyệt
        WF->>K8s: Cleanup namespace nếu an toàn
        WF->>Git: Archive repository nếu an toàn
        WF->>Store: Ghi kết quả từng compensation
    end
    API-->>Dev: Operation status và hành động tiếp theo
~~~

Nếu chọn workflow engine, engine có thể lưu lịch sử và hỗ trợ retry/timer; **không suy ra** engine bảo đảm side effect đúng một lần hoặc tự biết bù thế nào. Logic compensation vẫn phải được thiết kế rõ cho từng provider và policy.

## 7. Action journal: biết chính xác đã làm gì và có thể bù gì

Trước khi thực hiện từng tác động, IDP nên ghi một bản ghi **ý định và định danh thao tác ổn định**. Sau đó ghi evidence kết quả và quyết định bù. Có thể gọi đây là *action journal*, *step ledger* hoặc *effect registry*.

Một bản ghi bước cần ít nhất:

| Trường | Vai trò |
| --- | --- |
| `operationId` / `stepKey` | Biết hành động thuộc job nào |
| `intentVersion` / `workflowVersion` | Khóa semantics và phiên bản quy trình |
| `resourceKey` / `tenantId` | Xác định đúng tài nguyên, phạm vi owner |
| `operationKey` | Idempotency key ổn định cho side effect |
| `effectStatus` | `NOT_STARTED, SUBMITTED, VERIFYING, CONFIRMED, UNKNOWN` |
| `resourceRef` / `providerRequestId` | Tra cứu tác động ở hệ thống đích |
| `createdByOperation` / ownership evidence | Phân biệt resource mới tạo với resource đã tồn tại |
| `compensationPolicy` / `compensatorType` | Có được phép bù không, và bù bằng gì |
| `compensationStatus` | `NOT_NEEDED, PLANNED, RUNNING, SUCCEEDED, BLOCKED, FAILED` |
| `currentAttempt` / `fencingToken` | Tránh worker cũ ghi kết quả lỗi thời |
| `requestedBy, approvedBy, policyDecisionRef` | Kiểm toán và phân quyền |
| `lastErrorCode` / `updatedAt` | Điều tra và khôi phục |

Một action journal có thể lưu dưới dạng bảng trong job store:

~~~sql
-- PostgreSQL minh họa, cần bổ sung constraint/index khi triển khai.
CREATE TABLE saga_effects (
    operation_id         UUID NOT NULL,
    step_key             TEXT NOT NULL,
    tenant_id            TEXT NOT NULL,
    resource_key         TEXT NOT NULL,
    operation_key        TEXT NOT NULL,
    effect_status        TEXT NOT NULL,
    resource_ref         TEXT,
    provider_request_id  TEXT,
    created_by_operation BOOLEAN,
    compensation_policy  TEXT NOT NULL,
    compensation_status  TEXT NOT NULL DEFAULT 'NOT_NEEDED',
    attempt_no           INTEGER NOT NULL DEFAULT 0,
    fence                BIGINT NOT NULL DEFAULT 0,
    last_error_code      TEXT,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation_id, step_key),
    UNIQUE (tenant_id, operation_key)
);
~~~

**Không lưu credential/secret** trong ledger hoặc workflow history. Chỉ lưu tham chiếu không nhạy cảm, thông tin đủ để truy vấn lại và kiểm chứng owner. Trường `created_by_operation` chỉ là một chứng cứ hỗ trợ, không đủ để tự động cho phép xóa: trạng thái ownership có thể thay đổi theo thời gian.

### Tại sao cần ghi trước và sau side effect?

Nếu worker tạo namespace thành công rồi chết trước khi ghi `resource_ref`, lần chạy lại thấy `NOT_STARTED` nếu không có ý định bền vững và có thể tạo namespace khác. Ghi `operation_key` trước khi gọi provider cho phép tra cứu bằng tên/nhãn/idempotency key ổn định sau restart.

Nhưng ngay cả bản ghi `SUBMITTED` cũng chưa chứng minh provider đã thực thi. Cần phân biệt **“đã gửi yêu cầu”** và **“đã xác minh tác động thực sự xảy ra”**.

## 8. Mẫu state machine cho forward step và compensation

Một workflow có thể đi vào nhiều trạng thái trung gian khác nhau; đừng nén tất cả thành `RUNNING/FAILED`.

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING: Start
    RUNNING --> SUCCEEDED: Tất cả bước bắt buộc hoàn thành
    RUNNING --> RETRY_WAIT: Lỗi tạm thời còn retry budget
    RETRY_WAIT --> RUNNING: Retry hợp lệ
    RUNNING --> VERIFYING: Side effect kết quả chưa rõ
    VERIFYING --> RUNNING: Đã xác minh, có thể tiếp tục
    RUNNING --> PARTIAL_ACTION_REQUIRED: Cần sửa/approval/giữ phần đã tạo
    RUNNING --> COMPENSATION_PLANNING: Không tiếp tục và chọn dọn
    VERIFYING --> PARTIAL_ACTION_REQUIRED: Không xác minh được an toàn
    COMPENSATION_PLANNING --> COMPENSATING: Đã có kế hoạch bù hợp lệ
    COMPENSATING --> COMPENSATED: Các bước bù cần thiết được xác minh
    COMPENSATING --> COMPENSATION_BLOCKED: Một bước bù lỗi/cần quyết định
    COMPENSATION_BLOCKED --> COMPENSATING: Can thiệp và resume
    PARTIAL_ACTION_REQUIRED --> RUNNING: Revision tiếp tục hợp lệ
    PARTIAL_ACTION_REQUIRED --> COMPENSATION_PLANNING: Chọn dọn theo quyền
    SUCCEEDED --> [*]
    COMPENSATED --> [*]
~~~

Ở đây `COMPENSATED` **không có nghĩa chưa từng tồn tại side effect**. Nó nghĩa là những thao tác bù được yêu cầu theo kế hoạch đã hoàn tất và kết quả được xác minh. Ví dụ một thông báo đã gửi không thể thu hồi; workflow có thể ghi `notificationCorrectionSent` thay vì khẳng định “undo thành công”.

Với những trường hợp không thể phục hồi hoàn toàn, trạng thái cuối có thể là `PARTIALLY_COMPENSATED` hoặc `CLOSED_WITH_RETAINED_RESOURCES`, luôn kèm inventory và quyết định phê duyệt. Tên trạng thái cụ thể tùy hợp đồng sản phẩm; **ngữ nghĩa phải nhất quán và kiểm chứng được**.

### State machine của từng compensating action

~~~text
NOT_NEEDED
   -> PLANNED
   -> READY
   -> RUNNING
   -> SUCCEEDED       (đã xác minh kết quả bù)
   -> RETRY_WAIT      (lỗi tạm thời)
   -> VERIFYING       (kết quả bù chưa rõ sau timeout)
   -> BLOCKED_POLICY  (quyền, dữ liệu hoặc policy không còn cho phép)
   -> FAILED_FINAL    (hết retry hoặc lỗi vĩnh viễn)
   -> SKIPPED_SAFE    (bằng chứng cho thấy không cần bù)
~~~

Không cho một retry cũ chuyển `SUCCEEDED` về `RUNNING`. Nếu kết quả mới mâu thuẫn với trạng thái đã lưu, ghi evidence và mở reconciliation, không “last response wins”.

## 9. Xây kế hoạch bù dựa trên dependency và ownership

Bước tạo một resource có thể được nhiều bước khác tham chiếu. Chỉ nên xóa tài nguyên sau khi xác minh các dependency không còn cần nó.

Một kế hoạch bù cần:

1. **Inventory:** liệt kê chính xác resource đã tạo, cập nhật hoặc dùng lại; phân biệt `created` và `adopted/existing`.
2. **Dependency graph:** xác định thứ tự an toàn; pipeline có thể tham chiếu repo, workload có thể dùng secret/database.
3. **Data classification:** resource có dữ liệu người dùng, backup, retention, legal hold hay trạng thái bàn giao chưa?
4. **Compensation policy:** delete, archive, disable, revoke, release, retain/quarantine hay manual approval.
5. **Preconditions:** expected generation/version, owner/tag, operation key, resource status.
6. **Execution and verification:** ghi planned action, gọi thao tác idempotent, quan sát kết quả cuối, cập nhật ledger.
7. **Handoff:** nếu không thể bù, giữ inventory, owner và hành động còn lại trên portal/runbook.

Ví dụ kế hoạch bù được ghi bền vững:

~~~json
{
  "operationId": "op_create_billing_71",
  "reason": "DATABASE_REGION_NOT_ALLOWED",
  "planVersion": 3,
  "mode": "COMPENSATE_WHEN_SAFE",
  "actions": [
    {
      "step": "disable_pipeline",
      "resourceRef": "ci/pipeline-204",
      "dependsOn": [],
      "policy": "AUTO_IF_OWNED",
      "status": "PLANNED"
    },
    {
      "step": "mark_catalog_incomplete",
      "resourceRef": "catalog/billing-api",
      "dependsOn": [],
      "policy": "SAFE_STATUS_UPDATE",
      "status": "PLANNED"
    },
    {
      "step": "cleanup_namespace",
      "resourceRef": "k8s/team-billing-dev",
      "dependsOn": ["disable_pipeline"],
      "policy": "ONLY_IF_EMPTY_AND_OWNED",
      "status": "PLANNED"
    },
    {
      "step": "archive_repository",
      "resourceRef": "git/billing-api",
      "dependsOn": ["disable_pipeline", "mark_catalog_incomplete"],
      "policy": "MANUAL_IF_USER_COMMITS",
      "status": "PLANNED"
    }
  ]
}
~~~

Các định danh và policy trong JSON là **ví dụ**, không phải cấu hình sẵn của một công cụ. Kế hoạch thực tế phải xét liệu catalog update, CI và namespace còn được tài nguyên khác dùng hay không. Nếu `archive_repository` bị chặn vì có commit mới, các bước bù trước đó vẫn có thể được ghi `SUCCEEDED`; toàn bộ operation phải phản ánh tình trạng **bù một phần**.

## 10. Đừng xóa tài nguyên đã tồn tại từ trước hoặc đã được tiếp quản

Ví dụ `EnsureRepository` có thể gặp repository `billing-api` đã tồn tại do một operation trước tạo. Bước này trả `SUCCEEDED` vì repository đúng owner, nhưng **không có nghĩa operation hiện tại sở hữu quyền xóa nó** khi các bước sau thất bại.

Tương tự, namespace có thể ban đầu được tạo để dùng chung cho nhiều service, rồi job mới chỉ cấu hình thêm quota. Khi job thất bại, bù đúng có thể là **khôi phục phần quota reservation** của job, không xóa cả namespace.

~~~python
async def compensate_repository(effect, policy):
    repo = await git_provider.get(effect.resource_ref)

    if repo is None:
        return "SUCCEEDED_ALREADY_ABSENT"

    if not await policy.can_compensate(
        tenant=effect.tenant,
        requester=effect.requester,
        resource=repo,
        action="ARCHIVE_OR_DELETE",
    ):
        return "BLOCKED_POLICY"

    if not ownership_matches(repo, effect.operation_id):
        return "SKIPPED_NOT_OWNED"

    if has_user_commits_or_external_consumers(repo):
        await git_provider.disable_auto_changes_if_allowed(repo)
        return "MANUAL_DECISION_REQUIRED"

    await git_provider.archive_if_version_matches(
        repo, expected_version=effect.expected_resource_version
    )
    return await verify_repository_archived(repo.id)
~~~

Đây là **mã giả**. Trong thực tế cần kiểm tra tính nguyên tử của phiên bản/owner tại API đích, xử lý race và dùng thao tác được provider hỗ trợ. Lưu owner tag khi tạo tài nguyên là cần thiết nhưng có thể chưa đủ nếu tài nguyên đã được bàn giao cho nhóm hoặc thay đổi mục đích sau đó.

**Bất biến quan trọng:** compensation chỉ được phép làm giảm tác động của **đúng operation và đúng tài nguyên được kiểm soát**, không được xóa dữ liệu hay thay đổi cấu hình ngoài phạm vi vì muốn “dọn nhanh”.

## 11. Độ bền: ghi bước và quyết định bù theo transaction

Giả sử worker đang thực hiện bù `DisablePipeline`. Nó gọi CI provider thành công rồi chết trước khi ghi trạng thái. Khi khởi động lại, bộ điều phối phải biết **đang bù cái gì và bằng operation key nào**, không bắt đầu lại toàn bộ Saga từ đầu.

Một transaction cục bộ có thể ghi trạng thái bước bù và outbox event cho bước tiếp theo:

~~~sql
BEGIN;

UPDATE saga_compensation_actions
SET status = 'SUCCEEDED',
    evidence_ref = :verified_resource_ref,
    updated_at = now()
WHERE operation_id = :operation_id
  AND action_key = :action_key
  AND status = 'RUNNING'
  AND current_attempt = :attempt_id
  AND fencing_token = :fence;

-- Chỉ sau khi UPDATE được xác nhận đã đổi đúng một dòng:
-- kiểm tra dependency của các action tiếp theo, chuyển PLANNED -> READY.
-- Ghi các event CompensationActionReady trong outbox cùng transaction.

COMMIT;
~~~

Đây là SQL phác thảo. Triển khai thật cần kiểm tra số dòng cập nhật, transaction isolation và bảo đảm mở khóa các action kế tiếp nguyên tử. Outbox relay có thể publish lại; consumer phải claim theo trạng thái, attempt và fence.

Quy trình khôi phục phải quét:
- `RUNNING` với lease hết hạn;
- `RETRY_WAIT` đến `nextRunAt`;
- `VERIFYING` quá deadline kiểm tra;
- `READY` nhưng tín hiệu queue bị mất;
- `BLOCKED_POLICY` đã có quyết định mới hoặc cần nhắc người xử lý;
- operation có status `COMPENSATING` nhưng không còn bước chạy/chờ hợp lệ.

**Không** tạo một cron dọn tài nguyên bằng quyền admin bỏ qua action journal/policy. Recovery phải đi qua cùng state machine, quyền tối thiểu và audit với luồng bình thường.

## 12. Thao tác bù phải idempotent, nhưng “delete lại” không luôn an toàn

Do broker có thể giao message lại và worker có thể chết sau side effect, một compensator cần chạy lại an toàn theo **ngữ nghĩa của chính nó**.

Ví dụ `ReleaseQuotaReservation(reservationId)`:

~~~python
async def release_quota_reservation(reservation_id, operation_id):
    reservation = await quota_store.get(reservation_id)

    if reservation is None:
        return "SUCCEEDED_ALREADY_RELEASED"

    if reservation.operation_id != operation_id:
        return "BLOCKED_WRONG_OWNER"

    return await quota_store.release_once(
        reservation_id=reservation_id,
        expected_status="ACTIVE",
    )
~~~

Với quota, thao tác release theo **reservation ID** tốt hơn “trừ 2 CPU khỏi tổng đã sử dụng” không có khóa, vì callback trùng có thể trừ hai lần.

Với database, `DeleteDatabase(dbName)` chạy lại có thể nguy hiểm nếu giữa hai lần, tên database đã được tái sử dụng cho tài nguyên **khác UID/owner**. Vì vậy kiểm tra cả **resource UID, owner, expected generation** và dữ liệu hiện tại. Không lấy “trả `404`” làm chứng cứ duy nhất rằng tất cả backup/snapshot/billing đã được dọn đúng policy.

### Idempotency keys của forward và compensation khác nhau

Một forward step có key `op71:provision-db`. Compensation tương ứng cần key riêng, ví dụ `op71:compensate-db`, được giữ ổn định qua retry. **Không** thay key theo attempt; nhưng cũng không tái dùng forward key cho lệnh đảo hành động khác loại.

Nếu provider hỗ trợ idempotency key, hiểu phạm vi, TTL và quy tắc payload không đổi. Nếu không, dùng resource identity, lookup và preconditions phù hợp.

## 13. Timeout, kết quả không rõ và nguy cơ “bù nhầm”

Một trường hợp đặc biệt nguy hiểm:

1. Worker gửi `CreateDatabase`.
2. Provider chấp nhận và bắt đầu provision.
3. Client timeout; worker không nhận `databaseId`.
4. Saga coi bước này thất bại, định compensating những tài nguyên trước đó.
5. Provider hoàn tất tạo DB **sau khi** IDP đã dọn namespace và pipeline.

Kết quả có thể là **database mồ côi** có chi phí phát sinh, hoặc một quy trình mới dùng lại tên và bị thao tác cleanup cũ xóa nhầm.

~~~mermaid
flowchart TD
    S["CreateDB đã gửi, response timeout"] --> U["EFFECT_UNKNOWN / VERIFYING"]
    U --> Q["Tra provider theo operation key và owner"]
    Q --> R{"Kết quả đã được xác minh?"}
    R -->|DB tồn tại đúng intent| C["CONFIRMED: ghi resourceRef"]
    R -->|Provider xác nhận không có side effect| N["NOT_APPLIED: có thể chọn forward retry hoặc bù bước trước"]
    R -->|Chưa rõ| W["Chờ có giới hạn, callback/resync"]
    W --> D{"Hết deadline xác minh?"}
    D -->|Chưa| Q
    D -->|Có| M["PARTIAL_NEEDS_ACTION; bảo toàn inventory"]
    C --> P{"Policy hiện tại cho phép giữ hay deprovision?"}
    P -->|Giữ| K["Retain/quarantine, tiếp tục hoặc can thiệp"]
    P -->|Được phép dọn| X["Chạy compensator với UID/version/owner"]
~~~

**Không suy diễn timeout là “chưa thực hiện”.** Cần operation key ổn định, tra cứu provider, webhook correlation, idempotency và thời hạn xác minh. Kết quả không rõ có thể buộc nền tảng giữ trạng thái `PARTIAL_NEEDS_ACTION`, thay vì bù tự động một chuỗi có rủi ro.

### Late success sau khi compensation bắt đầu

Nếu callback `ProvisionSucceeded` đến muộn, callback handler cần:

- Xác thực nguồn và provider request ID.
- Liên kết đến đúng operation, step và attempt.
- Không tự ý chuyển operation `COMPENSATING` trở lại `SUCCEEDED`.
- Ghi evidence resource đã tạo, kiểm tra owner và reconcile inventory.
- Đánh giá xem có cần **thêm một compensation action** mới cho side effect xuất hiện muộn hoặc giữ tài nguyên để xử lý thủ công.
- Không gọi lệnh xóa dựa trên callback nếu thiếu policy/ownership/generation hiện hành.

Mỗi kết quả đến muộn phải được đối chiếu với **trạng thái hiện tại**, không lấy thời điểm nhận callback làm thứ tự nghiệp vụ.

## 14. Bù cũng có thể thất bại: xử lý “lỗi khi khắc phục lỗi”

Giả sử `DisablePipeline` thành công, nhưng `DeleteNamespace` bị lỗi vì PVC còn gắn với dữ liệu hoặc Kubernetes finalizer chưa hoàn tất. Saga không thể tuyên bố đã rollback sạch.

| Lỗi compensator | Phân loại | Hành động phù hợp |
| --- | --- | --- |
| Kubernetes API `503` ngắn hạn | `TRANSIENT` | Retry có backoff, jitter, deadline |
| RBAC worker không có quyền delete trong namespace được giao | `PLATFORM_DEFECT` hoặc policy chặn đúng | Kiểm tra quyền dự kiến; không tự nâng thành cluster-admin |
| Namespace có PVC còn dữ liệu | `UNSAFE_TO_DELETE` | Giữ, báo chủ sở hữu và runbook |
| Repository đã được developer push commit | `OWNERSHIP_CHANGED` | Archive/disable hoặc yêu cầu quyết định, không xóa tự động |
| Delete request timeout | `UNKNOWN_OUTCOME` | Observe resource UID, trạng thái deletion/finalizer |
| Provider rate limit | `TRANSIENT` | Tôn trọng `Retry-After`, quota và retry budget |
| Backup/retention yêu cầu giữ DB | `POLICY_DENIED` cho delete | Quarantine/retain theo chính sách |
| Callback đối nghịch với dữ liệu đã lưu | `CONFLICTING_EVIDENCE` | Tạm dừng, đối soát provider và audit |

**Đừng rollback compensation bằng cách chạy lại forward step một cách mù quáng.** Nếu thao tác bù thất bại, ưu tiên hoàn tất đúng action đang bù, chuyển can thiệp hoặc ghi trạng thái bù một phần. Tạo lại những gì đã xóa có thể sinh resource mới, mất dữ liệu hay phá ownership.

### Tiêu chí hoàn tất một compensation

Có hai mốc khác nhau:

- **Submitted:** lệnh xóa/disable/revoke đã được provider chấp nhận.
- **Verified:** hệ thống đích đã đạt điều kiện bù được định nghĩa; ví dụ pipeline đã disabled, quota reservation đã release, resource UID đã biến mất hoặc được archive đúng version.

Với Kubernetes, delete có thể kéo dài vì finalizer hoặc garbage collection. HTTP `200/202` từ thao tác delete không nhất thiết là bằng chứng resource và phụ thuộc đã bị dọn hoàn toàn. Nếu policy cho phép **best-effort cleanup**, hợp đồng phải ghi rõ những gì vẫn tồn tại.

## 15. Bảo vệ dữ liệu, quyền và chính sách khi compensation

Thao tác bù thường đòi quyền **nguy hiểm hơn** thao tác forward: một worker tạo namespace có thể bị cấm xóa PVC; một workflow tạo credential có thể cần quyền revoke. Không vì khó dọn mà trao cluster-admin hoặc cloud admin cho toàn bộ worker.

Các kiểm soát cần có:

1. **Danh tính workload riêng hoặc quyền tối thiểu:** worker cấp resource và worker cleanup có thể dùng vai trò khác nhau; mỗi vai trò được giới hạn namespace/account và loại thao tác.
2. **Recheck policy ngay trước khi bù:** một resource từng là tạm thời có thể đã được bàn giao; quyền hiện tại quyết định khả năng xóa.
3. **Kiểm tenant/owner bằng nguồn tin cậy:** không tin resourceRef hoặc `createdByOperation=true` do client tự khai.
4. **Data classification và retention:** DB, PVC, backup, log hoặc artifact có thể yêu cầu giữ theo chính sách.
5. **Human approval khi nguy cơ mất dữ liệu:** chọn giữ/quarantine hoặc xin phê duyệt phá hủy, thay vì mặc định xóa.
6. **Expected version/UID:** ngăn compensator cũ thay đổi tài nguyên đã được operation khác tiếp quản.
7. **Audit tách biệt:** ai yêu cầu, ai phê duyệt, tại sao bù, policy version, resource/evidence và thời gian.
8. **Không lộ secret:** ledger/log/status chỉ chứa tham chiếu an toàn và mã lỗi đã chuẩn hóa.

### Không biến compensation thành lối tắt vượt guardrail

Nếu tạo production DB bị từ chối vì policy, Saga có thể dọn các tài nguyên tạm đã tạo. Nhưng nó **không** được dùng quyền cleanup để xóa một production database thuộc tenant khác hoặc sửa chính sách để tiếp tục provisioning.

Nếu tài nguyên đã được một workflow khác dùng, cần kiểm tra active references và trạng thái ownership; không chỉ dựa vào tuổi tài nguyên hay tên có tiền tố giống nhau.

## 16. Cạnh tranh giữa workflow mới và compensation cũ

Giả sử:

- `op-A` tạo `billing-api/dev` rồi thất bại, bắt đầu bù.
- Developer sửa cấu hình và tạo `op-B` để tiếp tục.
- `op-B` đã provision thành công namespace cùng tên.
- Compensator của `op-A` chạy muộn và định xóa namespace đó.

Đây là **race giữa forward recovery và cleanup**. Cần tránh bằng:

- Resource key/UID và desired generation tăng đơn điệu.
- Quyền owner/lease/fencing của từng compensation action.
- Policy “đã chuyển giao ownership thì không tự động xóa”.
- Điều kiện tại API đích, ví dụ resourceVersion/precondition, hoặc single-writer reconciler.
- Không để hai workflow vừa provision vừa cleanup cùng tài nguyên khi chưa có quyết định handoff.
- Tài nguyên có tên có thể tái sử dụng phải được nhận diện theo **UID ổn định**, không chỉ `namespace/name`.

~~~mermaid
sequenceDiagram
    participant A as Saga A compensator
    participant Store as Resource/operation store
    participant B as Saga B
    participant K as Kubernetes

    A->>Store: Planned cleanup namespace UID-1
    B->>Store: Nhận quyền tiếp quản, generation 12
    B->>K: Ensure namespace/desired generation12
    A->>Store: Kiểm tra owner + expected UID/generation
    Store-->>A: Ownership/generation changed
    A->>Store: SKIPPED_TRANSFERRED / NEEDS_REVIEW
    Note over A,K: A không xóa resource của B
~~~

Một lock trong job store có thể giảm tranh chấp, nhưng **không tự bảo đảm** lệnh delete đã gửi trước khi lock hết hạn sẽ không tác động sau đó. Khi thao tác phá hủy không có precondition/transaction phù hợp, ưu tiên manual gate, serialization rõ và chính sách không tái sử dụng tên/UID quá sớm.

## 17. Chọn giữa workflow và reconciliation cho tài nguyên sống lâu

Saga giỏi quản lý **trình tự cấp phát** và quyết định nghiệp vụ. Reconciliation controller giỏi **duy trì trạng thái mong muốn** của tài nguyên sống lâu. Kết hợp hai mô hình cần ranh giới ownership:

~~~mermaid
flowchart LR
    DEV["Developer/Portal"] --> WF["Onboarding Saga"]
    WF --> P["Approval + policy"]
    P --> DS[("Desired state / CRD / Git")]
    DS --> CTRL["Controller / GitOps reconciler"]
    CTRL --> INF["Kubernetes / Cloud"]
    INF --> OBS["Observed state"]
    OBS --> CTRL
    OBS --> WF
    WF -->|Onboarding thất bại| PLAN["Recovery decision"]
    PLAN -->|Giữ / sửa| DS
    PLAN -->|Dọn được duyệt| DEL["Thay desired state / deletion intent"]
    DEL --> CTRL
~~~

Nếu controller sở hữu Deployment/namespace, Saga **không nên patch/xóa trực tiếp trường thuộc controller** trong lúc controller vẫn duy trì desired state đối nghịch. Thay vào đó, Saga ghi **ý định thay đổi hoặc xóa đã được duyệt** vào nguồn chân lý rồi chờ controller xác minh cleanup.

Khi xóa CRD có finalizer, controller có thể thực hiện cleanup theo policy. Saga quan sát trạng thái `Deleting/Removed` hoặc condition tương đương; không coi việc gửi lệnh xóa là cleanup hoàn tất.

### Phân biệt xóa tài nguyên với bỏ quản lý tài nguyên

- **Delete:** yêu cầu xóa resource và dữ liệu theo policy.
- **Orphan/retain:** giữ resource nhưng ngừng quản lý bằng một workflow cụ thể.
- **Transfer ownership:** tài nguyên được service/team khác tiếp quản một cách chính thức.
- **Quarantine:** cô lập network/access và chờ quyết định, có thể vẫn phát sinh chi phí.

Các trạng thái này phải hiển thị rõ trong inventory và service catalog. Xóa catalog entry trong khi database vẫn tồn tại có thể làm mất đường quản lý/billing; thay vì xóa sạch metadata, nên giữ tombstone hoặc resource record đủ để truy tìm.

## 18. Thiết kế hợp đồng API và UX cho partial success

Developer không cần biết thuật toán Saga bên trong, nhưng phải hiểu những gì đã tạo ra và điều gì cần hành động.

Ví dụ nhận yêu cầu:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-token>
Idempotency-Key: create-billing-dev-71
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_create_billing_71
Content-Type: application/json

{"operationId":"op_create_billing_71","status":"ACCEPTED"}
~~~

`202 Accepted` chỉ có nghĩa **đã ghi nhận yêu cầu bền vững**, chưa phải tất cả resource đã tồn tại. Nếu HTTP response mất, cùng idempotency key và cùng payload trong phạm vi đã định phải trả về operation cũ, không tạo Saga mới.

Khi thành công một phần, trả trạng thái rõ ràng:

~~~json
{
  "operationId": "op_create_billing_71",
  "type": "CREATE_SERVICE",
  "status": "PARTIAL_ACTION_REQUIRED",
  "phase": "Database provisioning",
  "failure": {
    "code": "DATABASE_REGION_NOT_ALLOWED",
    "category": "POLICY_DENIED",
    "message": "Vùng triển khai database không được phép cho môi trường này.",
    "action": "EDIT_REQUEST"
  },
  "resources": [
    {
      "kind": "Repository",
      "ref": "git/billing-api",
      "state": "RETAINED",
      "ownership": "CREATED_BY_OPERATION"
    },
    {
      "kind": "Pipeline",
      "ref": "ci/pipeline-204",
      "state": "READY",
      "ownership": "CREATED_BY_OPERATION"
    },
    {
      "kind": "Namespace",
      "ref": "k8s/team-billing-dev",
      "state": "READY",
      "ownership": "CREATED_BY_OPERATION"
    }
  ],
  "availableActions": [
    "EDIT_AND_CONTINUE",
    "REQUEST_SAFE_CLEANUP"
  ],
  "links": {
    "self": "/v1/operations/op_create_billing_71"
  }
}
~~~

Đây là schema minh họa, không phải contract chung của một sản phẩm. API phải kiểm tra quyền theo tenant/team/resource, không tiết lộ resourceRef của tenant khác. Những action hiển thị phải dựa trên chính sách thật: `REQUEST_SAFE_CLEANUP` không có nghĩa thao tác xóa luôn được chấp thuận.

### Các trạng thái nên phân biệt trên portal

| Trạng thái | Ý nghĩa cho developer | Hành động |
| --- | --- | --- |
| `RUNNING` | Đang thực thi các bước chuẩn | Xem tiến trình |
| `RETRY_WAIT` | Lỗi tạm thời, hệ thống lên lịch thử lại | Theo dõi, không tạo request trùng |
| `VERIFYING` | Đang xác minh side effect có thể đã xảy ra | Không gửi lại lệnh tạo tài nguyên |
| `PARTIAL_ACTION_REQUIRED` | Đã tạo một phần; cần sửa input/phê duyệt/quyết định giữ | Xem inventory và hành động hợp lệ |
| `COMPENSATION_PLANNING` | Đang kiểm tra chính sách và lập kế hoạch dọn | Xem kế hoạch, phê duyệt nếu cần |
| `COMPENSATING` | Đang chạy các thao tác bù | Xem action và trạng thái xác minh |
| `COMPENSATION_BLOCKED` | Bù chưa xong vì dữ liệu/quyền/lỗi hạ tầng | Chuyển owner phù hợp, không tuyên bố sạch |
| `COMPENSATED` | Những hành động bù bắt buộc đã xác minh | Xem audit và tài nguyên được giữ lại hợp lệ |
| `SUCCEEDED` | Lộ trình đạt tiêu chí hoàn tất | Sử dụng service |

Nếu policy chọn **forward recovery**, nên có nút `Continue with corrected configuration` và giữ liên kết operation/revision. Nếu cleanup bị chặn do có dữ liệu, thông điệp phải nói rõ **tài nguyên nào vẫn tồn tại**, vì sao không xóa được và ai có quyền quyết định.

Không nên hiển thị “Rollback complete” chỉ vì scheduler đã enqueue 4 tác vụ cleanup.

## 19. Retry, deadline và khả năng khôi phục của compensation

Compensation là một workload bất đồng bộ. Nó cũng cần:

- Retry **chỉ lỗi tạm thời**; không retry vô hạn policy denial, dữ liệu cần retention hoặc owner mismatch.
- Exponential backoff, jitter, `Retry-After` và concurrency limit của provider.
- Attempt timeout, action deadline, toàn bộ compensation deadline và giới hạn tuổi operation.
- `nextRunAt` bền vững để worker không phải giữ slot trong lúc chờ.
- Claim có điều kiện, lease/fencing và idempotency để không xử lý trùng.
- Trạng thái `VERIFYING` sau timeout của lệnh delete/revoke.
- Cảnh báo và runbook khi vượt deadline mà tài nguyên vẫn tồn tại.

Mã giả điều phối:

~~~python
async def run_compensation_action(message):
    claim = await store.claim_compensation_if_ready(
        message.operation_id, message.action_key
    )
    if claim is None:
        return  # Message trùng hoặc action đã chuyển trạng thái.

    action = claim.action
    try:
        # Không tin policy/owner từng hợp lệ ở thời điểm forward step.
        ownership = await inventory.resolve_current_owner(action.resource_ref)
        decision = await policy.authorize_compensation(
            operation=claim.operation,
            action=action,
            current_owner=ownership,
        )

        if not decision.allowed:
            await store.block_compensation_if_fenced(
                claim, "CURRENT_POLICY_OR_OWNERSHIP_DENIED"
            )
            return

        effect = await provider.ensure_compensated(
            action=action.kind,
            resource_ref=action.resource_ref,
            expected_uid=action.expected_uid,
            operation_key=action.compensation_key,
            timeout=action.attempt_timeout,
        )
        verified = await provider.verify_compensation(effect, action)
        if not verified:
            await store.mark_verifying_if_fenced(claim)
            return

        await store.complete_compensation_if_fenced(claim, effect.evidence)
    except AmbiguousWriteTimeout:
        await store.mark_verifying_if_fenced(claim)
    except TransientDependencyFailure as exc:
        await store.schedule_bounded_retry_if_fenced(
            claim, safe_error_code=exc.code
        )
    except UnsafeToCompensate as exc:
        await store.block_compensation_if_fenced(
            claim, safe_error_code=exc.code
        )
~~~

Các hàm trên là **mã giả**. Tên `ensure_compensated` không bảo đảm thật sự idempotent; adapter phải tuân thủ precondition và contract API đích. Hàm `verify_compensation` chỉ xác nhận điều kiện do policy định nghĩa, không suy ra toàn hệ thống đã về nguyên trạng trước Saga.

**Không giữ transaction database trong lúc chờ HTTP/provider chậm.** Lưu intent và attempt/lease trước, thực hiện external call, rồi commit kết quả bằng compare-and-set/fencing. Nếu process chết giữa hai giai đoạn, recovery lấy dữ liệu bền vững và đối soát.

## 20. Metrics, audit và trách nhiệm vận hành

Một tỷ lệ “Create service success” có thể che giấu chi phí partial success: có nhiều namespace rác, DB bị cấp trùng hoặc ticket cleanup tăng. Nên quan sát cả **quá trình tiến về phía trước** và **quá trình khắc phục**.

| Chỉ số | Câu hỏi | Hướng phân tích |
| --- | --- | --- |
| `idp_saga_partial_success_total{operation}` | Bao nhiêu quy trình không hoàn tất nhưng đã có side effect? | Chất lượng template/dependency |
| `idp_compensation_started_total{resource_type}` | Bao nhiêu lần phải bù? | Các bước dễ lỗi |
| `idp_compensation_succeeded_total` | Tỷ lệ action bù được xác minh? | Độ tin cậy cleanup |
| `idp_compensation_blocked_total{reason}` | Bao nhiêu action bị chặn bởi policy/data/owner? | Cải thiện guardrail và runbook |
| `idp_compensation_age_seconds` | Tài nguyên chờ dọn bao lâu? | Nguy cơ chi phí và bảo mật |
| `idp_orphan_resources_detected` | Bao nhiêu tài nguyên provider không còn operation owner hợp lệ? | Reconciliation/inventory |
| `idp_recovery_forward_total` | Bao nhiêu case sửa rồi tiếp tục thay vì dọn? | Trải nghiệm developer |
| `idp_unknown_effect_jobs` | Side effect còn chưa xác minh bao nhiêu? | Nguy cơ duplicate/cleanup nhầm |
| `idp_manual_intervention_total{reason}` | Bao nhiêu lần cần người có quyền quyết định? | Ma sát vận hành |
| `idp_time_to_first_service_seconds` | Developer mất bao lâu để có service dùng được? | Chỉ số giá trị sản phẩm |

Không dùng `operationId`, resource UID hoặc user ID làm metric label cardinality cao; đưa chúng vào log/trace với phân quyền thích hợp. Audit phải gắn với `correlationId` và ghi **decision**, **precondition**, **kết quả xác minh**, **người phê duyệt** và **resourceRef**.

### Runbook khi compensation kẹt

1. Xác minh operation và resource inventory; không bắt đầu bằng lệnh xóa thủ công.
2. Kiểm tra Saga hiện ở forward, verifying, compensating hay manual state.
3. Đọc action journal và evidence/provider request; tránh thực thi lại side effect đã xảy ra.
4. Kiểm owner, dữ liệu, retention, generation và policy.
5. Xác định đường hợp lệ: retry có giới hạn, sửa input và forward recovery, archive/quarantine, approval để cleanup hoặc bàn giao owner.
6. Ghi hành động can thiệp và kết quả vào cùng operation/audit.
7. Xác minh trạng thái cuối ở provider; không đóng ticket chỉ vì delete request đã gửi.

## 21. Kiểm thử hỏng hóc ở ranh giới hệ thống

Không thể chứng minh Saga an toàn chỉ bằng bài test “mọi bước đều thành công”. Cần thử **một bước thành công, bước sau thất bại** và các thời điểm crash quanh side effect.

| Kịch bản | Kết quả phải đạt |
| --- | --- |
| Tạo repo và pipeline thành công, DB bị policy từ chối | Operation báo `PARTIAL`, giữ inventory và hành động sửa/dọn hợp lệ |
| Repo tồn tại từ trước khi job bắt đầu | Compensator không xóa repo không do job sở hữu |
| Developer push commit sau khi repo được tạo | Delete bị chặn hoặc chuyển archive/manual theo policy |
| Namespace có PVC chứa dữ liệu | Không auto-delete; hiển thị lý do giữ |
| Reservation quota được release rồi callback duplicate | Không release lần hai hoặc làm quota âm |
| Worker tạo DB thành công rồi chết trước khi lưu result | Recovery tra theo key/owner; không tạo thêm DB |
| Lệnh DeleteNamespace timeout | Trạng thái `VERIFYING`; không suy đoán đã xóa |
| Provider tạo DB sau khi Saga chuyển sang bù | Callback muộn ghi inventory và có lộ trình bù/giữ riêng |
| Worker bù cũ hết lease, worker mới takeover | Fencing chặn ghi state cũ, side effect có precondition |
| Job B đã tiếp quản resource của job A | Compensator A không xóa resource B |
| Outbox compensation event bị publish hai lần | Consumer claim/idempotency chặn bù trùng |
| Queue mất message bù | Scheduler khôi phục từ ledger và `nextRunAt` |
| Cleanup cần phê duyệt nhưng approval hết hạn | Worker recheck và chặn thao tác phá hủy |
| Compensation thành công một phần rồi lỗi vĩnh viễn | Operation phản ánh `COMPENSATION_BLOCKED`, không báo rollback hoàn tất |
| Rollback image cũ đến sau hotfix mới | Expected generation chặn ghi đè hotfix |
| GitOps controller và Saga cùng quản lý namespace | Một nguồn desired state/owner; không giằng co |
| Worker thiếu RBAC delete | Báo lỗi platform/policy tương ứng, không tự nâng quyền |
| Hết thời hạn cleanup nhưng còn resource | Alert/runbook có owner và inventory |
| Người dùng tạo lại operation bằng idempotency key cũ | Không tạo Saga mới âm thầm |
| Tenant A biết operation ID của tenant B | Không đọc/xóa/compensate tài nguyên khác tenant |

### Bài tập tình huống

**Bài tập 1 — Repository có dữ liệu mới.** IDP tạo repo và CI xong rồi provisioning database thất bại. Trong lúc đó developer đã push code lên repo. Có nên tự động xóa repo để “rollback toàn bộ”?

**Gợi ý:** Không. Đây là side effect đã được người dùng tiếp quản. Chọn giữ/archive/disable nếu được phép; báo partial success và cho phép sửa cấu hình DB để forward recovery, hoặc yêu cầu quyết định có quyền trước khi xóa.

**Bài tập 2 — Timeout cấp DB.** Cloud API trả timeout khi `CreateDatabase`, sau đó Saga bắt đầu bù các bước trước. Một phút sau provider gửi `DatabaseReady`. Thiết kế nào tránh DB mồ côi?

**Gợi ý:** Lưu operation key trước khi gọi provider; đánh dấu `VERIFYING` thay vì coi timeout là fail xác định; callback gắn với operation/attempt, cập nhật inventory, tra owner và chọn giữ/deprovision theo chính sách.

**Bài tập 3 — Release quota lặp.** Broker giao `ReleaseReservation` ba lần. Nếu handler thực hiện `usedCpu -= 2` mỗi lần thì điều gì xảy ra?

**Gợi ý:** Quota bị giảm ba lần, vượt giới hạn logic. Dùng reservation ID, transaction với status `ACTIVE → RELEASED` có điều kiện và inbox/idempotency.

**Bài tập 4 — Compensation lỗi vì retention.** DB được tạo nhưng có yêu cầu lưu backup. Khi deploy fail, worker cleanup nhận `POLICY_DENIED`. Nên retry không?

**Gợi ý:** Không retry tự động cùng thao tác phá hủy. Giữ/quarantine resource, đánh dấu `COMPENSATION_BLOCKED` hoặc `PARTIAL_NEEDS_ACTION`, chuyển owner và audit; chỉ thực hiện cleanup khi có phê duyệt/phạm vi mới hợp lệ.

**Bài tập 5 — Song song và thứ tự bù.** Repo được tạo trước; CI và catalog đăng ký song song; sau đó cấp namespace. Deploy fail. Có thể xóa repo ngay vì repo được tạo đầu tiên không?

**Gợi ý:** Không. Cần kiểm tra CI/catalog còn tham chiếu repo, action dependencies và ownership. Khi các tham chiếu được xử lý an toàn, mới archive/delete repo nếu policy cho phép.

## 22. Checklist thiết kế Saga cho Internal Developer Platform

1. **Định nghĩa success của mỗi bước:** `submitted`, `created` và `Ready` không đồng nghĩa.
2. **Lưu từng side effect bền vững:** intent, operation key, result/evidence, owner, status và compensation policy.
3. **Phân biệt retry, forward recovery và compensation:** retry cùng ý định khi an toàn; sửa request bằng revision được audit; bù chỉ khi hợp lệ.
4. **Có bảng phân loại reversibility:** tài nguyên có thể xóa, chỉ xóa có điều kiện, phải giữ hoặc không thể đảo.
5. **Lập compensation DAG:** thứ tự theo phụ thuộc/ownership, không giả định chỉ cần đảo thứ tự callback.
6. **Idempotent cả hai chiều:** forward và compensator có key riêng ổn định, state transition có điều kiện.
7. **Đối soát kết quả không rõ:** timeout sau side effect phải vào `VERIFYING` trước khi retry hay bù.
8. **Kiểm quyền ở thời điểm thực thi bù:** không dùng approval cũ như quyền xóa vô hạn.
9. **Bảo vệ dữ liệu và resource đã tiếp quản:** UID/version/owner check, retention/backup/secret policies.
10. **Một owner cho desired state:** workflow quản lý nghiệp vụ, controller/GitOps duy trì/xóa tài nguyên theo intent.
11. **Bù có deadline và đường thoát:** retry có giới hạn, `COMPENSATION_BLOCKED`, operator/approver và runbook.
12. **UX thể hiện thành công một phần:** resource inventory, điều kiện giữ/dọn, action hợp lệ, trạng thái từng compensator.
13. **Chống cạnh tranh và callback muộn:** generation, fencing, idempotency, reconciliation và audit.
14. **Đo chi phí phục hồi:** số orphan, thời gian bù, tỷ lệ can thiệp thủ công, time-to-ready.
15. **Thử lỗi ở mọi ranh giới:** provider thành công rồi worker chết, retry trùng, policy thay đổi, cleanup timeout và resource đổi owner.

## Ghi nhớ

**Thành công một phần không phải là trạng thái có thể xóa đi bằng một lệnh rollback.** Trong IDP, nhiều hệ thống commit độc lập nên cần nhận diện chính xác từng side effect, chọn **tiếp tục tiến lên (forward recovery)**, **thực hiện thao tác bù (compensation)** hoặc **giữ tài nguyên để quyết định có kiểm soát**.

Saga giúp điều phối những quyết định đó, nhưng không thay thế **idempotency, durable state, policy, owner checks, expected version, reconciliation và bảo vệ dữ liệu**. Một thiết kế tốt luôn trả lời được: *đã làm gì, còn tài nguyên nào, bù được đến đâu, ai cần hành động và điều kiện nào chứng minh đã hoàn tất*. Đó là nền tảng để self-service vừa thuận tiện cho developer, vừa an toàn và có thể vận hành ở quy mô lớn.
