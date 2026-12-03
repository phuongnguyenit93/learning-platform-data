# Review trade-off và residual risk

**Security architecture review** không kết thúc khi nhóm phát triển tìm thấy một biện pháp phòng vệ có vẻ tốt. Trong thực tế, cùng một yêu cầu nghiệp vụ thường có nhiều phương án triển khai khác nhau: cô lập mỗi tenant hoàn toàn hay dùng hạ tầng chung, kiểm tra quyền ở gateway hay thêm tầng domain và database, giữ API cũ hay buộc nâng cấp, ưu tiên tính sẵn sàng hay dừng thao tác khi không thể xác minh quyền. Mỗi phương án mang theo chi phí, độ phức tạp, giới hạn vận hành và **rủi ro tồn dư** khác nhau.

**Trade-off** là sự đánh đổi giữa các mục tiêu hoặc đặc tính kiến trúc khi không thể tối ưu đồng thời mọi thứ. **Residual risk** (*rủi ro tồn dư*) là rủi ro **vẫn còn sau khi đã lựa chọn và triển khai các kiểm soát bảo mật**. Rủi ro tồn dư có thể được giảm tiếp, tránh, chuyển giao một phần hoặc được chấp nhận theo quy trình có thẩm quyền; **không được tự động coi “còn rủi ro” là “đã được chấp nhận”**.

Bài **“Review trade-off và residual risk”** thuộc chương **Thực hành tổng hợp** trong module **Secure Design Principles**. Nội dung kết hợp **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai**. Đây là một **bài thực hành ra quyết định**: người học không chỉ mô tả các lớp bảo vệ, mà phải so sánh phương án, xác định những bất biến không thể đánh đổi, đánh giá bằng chứng, giao trách nhiệm và đặt điều kiện phát hành.

> **Nguyên tắc cốt lõi:** Có thể đánh đổi độ trễ, chi phí, lộ trình di trú hoặc cách triển khai giữa các phương án **đều đạt security floor**. Không thể “đổi” việc cho phép truy cập chéo tenant, tin credential đã bị thu hồi hoặc tự động Permit khi mất policy lấy một vài mili giây latency hay phần trăm availability.

**Lưu ý:** tất cả tên hệ thống, tenant, dữ liệu, chi phí, điểm số và tình huống trong bài đều là **giả định phục vụ học tập**. Các bảng chấm điểm minh họa không phải kết quả đo thực tế, chuẩn pháp lý hay chính sách bắt buộc cho mọi tổ chức. Chỉ thực hiện phép thử bảo mật trong môi trường được ủy quyền, sử dụng dữ liệu và credential thử.

## Mục tiêu học tập

Hoàn thành bài, bạn sẽ có khả năng:

1. Phân biệt **risk, vulnerability, threat, control, inherent risk, residual risk và accepted risk** trong quyết định kiến trúc.
2. Viết **security floor** và **security invariants** nhằm xác định những lựa chọn không thể đem ra đánh đổi.
3. Xây dựng **candidate architectures** có cùng chức năng nghiệp vụ nhưng khác phân tách quyền, latency, chi phí, khả năng phục hồi và vận hành.
4. Review trade-off dựa trên **threat model, trust boundary, dữ liệu thực, điều kiện tiên quyết và bằng chứng kiểm chứng**, không theo cảm nhận.
5. Lập **residual-risk register** thể hiện nguyên nhân, kịch bản, tác động, các control đang có, thiếu sót, owner, kế hoạch xử lý, thời hạn và trigger mở lại.
6. Đánh giá rủi ro định tính và dùng tính toán minh họa **mà không tạo cảm giác chính xác giả**.
7. Nhận diện **common-mode failure, risk transfer, risk concentration, operational risk và rủi ro do chính biện pháp bảo mật gây ra**.
8. Lập ADR, kế hoạch migration, test matrix, evidence và tiêu chí **Go / Conditional Go / No-Go**.
9. Bảo vệ lựa chọn của mình trước phản biện của security, SRE, product, data owner và người có thẩm quyền chấp nhận rủi ro.

## 1. Bối cảnh bài thực hành: CloudInvoice

**CloudInvoice** là hệ thống SaaS nhiều tenant, phục vụ doanh nghiệp tạo hóa đơn, quản lý thanh toán, tải chứng từ, chia sẻ quyền truy cập và xuất báo cáo. Dịch vụ đang chuyển từ monolith cũ sang các service xử lý riêng.

Kiến trúc hiện có:

- Mobile/web client và đối tác API qua gateway.
- REST v1 legacy và REST v2 mới; một GraphQL API cho dashboard.
- Service `invoice-api` và PostgreSQL chứa dữ liệu của nhiều tenant.
- `export-worker` chạy job từ broker, tạo CSV/PDF vào object storage.
- Service thanh toán sử dụng provider API credential; workload khác không cần credential đó.
- Audit log và trace gửi tới nền tảng quan sát tập trung.
- Một số đối tác chỉ chạy job cuối tháng, không thể cập nhật client tức thời.

### 1.1. Vấn đề thiết kế cần quyết định

Nhóm sản phẩm muốn đưa một API export mới ra mắt trong kỳ phát hành sắp tới. Nhóm security xác định những rủi ro:

1. Query legacy thiếu điều kiện tenant, có thể tạo **BOLA/IDOR**.
2. Một đường batch/worker có thể bypass authorization của REST v2.
3. Export tạo file có dữ liệu nhạy cảm; link tải có thể rò qua log, CDN hoặc chia sẻ ngoài ý muốn.
4. Nếu policy service lỗi, code cũ có nhánh fallback cho phép.
5. Worker dùng service account quá rộng và có thể truy cập provider payment secret.
6. Nếu bật RLS và bắt buộc authorization tại nhiều điểm, latency có thể tăng.
7. Nếu tách mỗi tenant thành một hạ tầng riêng, isolation tốt hơn nhưng chi phí, số lượng policy và gánh nặng vận hành tăng.
8. Nếu cắt REST v1 ngay, một số đối tác có thể gián đoạn nghiệp vụ; nếu giữ mãi, bề mặt tấn công mở rộng.

**Yêu cầu bài tập:** đề xuất kiến trúc đích, phân tích các phương án, chọn lộ trình di trú và trình bày **rủi ro nào còn tồn tại sau khi áp kiểm soát**. Bạn phải minh chứng cách những rủi ro đó được xử lý thay vì chỉ ghi “đã chấp nhận”.

### 1.2. Những ràng buộc giả định

| Ràng buộc | Ý nghĩa với thiết kế |
|---|---|
| Nhiều tenant dùng chung API | Phải có tenant isolation trên mọi đường |
| Dữ liệu hóa đơn/khách hàng nhạy cảm | Không được trả/đưa vào export ngoài quyền |
| Job export có thể chạy bất đồng bộ | Authorization tại lúc tiếp nhận chưa đủ cho mọi side effect |
| REST v1 cần cửa sổ migration | Hợp đồng cũ có thể giữ format, không giữ bypass |
| Hạ tầng phải có khả năng phục hồi | Có phương án degradation nhưng không fail-open |
| Team vận hành có nguồn lực hữu hạn | Phải tính chi phí kiểm soát, policy drift và khả năng diễn tập |
| Security review trước production | Quyết định cần test/evidence, owner và release gate |

Đây là ràng buộc **giả định** của workshop; không có ngân sách, SLO hay thời hạn thực tế được áp từ bên ngoài.

## 2. Phân biệt những khái niệm rủi ro

| Thuật ngữ | Ý nghĩa | Ví dụ CloudInvoice |
|---|---|---|
| **Asset** | Tài sản cần bảo vệ | Hóa đơn tenant beta |
| **Threat actor** | Chủ thể có thể gây tác động | User hợp lệ thuộc tenant alpha |
| **Threat event/scenario** | Chuỗi điều kiện dẫn đến tác hại | Gọi endpoint v1 bằng ID của beta |
| **Vulnerability/weakness** | Thiếu sót tạo điều kiện cho threat | Query `findById` thiếu tenant policy |
| **Exposure/attack surface** | Đường có thể tiếp cận asset | REST v1, GraphQL, batch, worker, storage |
| **Control** | Cơ chế ngăn, giới hạn, phát hiện hoặc phục hồi | Domain PEP, RLS, storage IAM |
| **Inherent risk** | Rủi ro trước các control được đánh giá trong phạm vi so sánh | Thiết kế không kiểm tra quyền theo resource |
| **Residual risk** | Rủi ro còn lại sau những control dự kiến/đã triển khai | App bị RCE có thể thao túng DB tenant context |
| **Risk treatment** | Cách xử lý: giảm, tránh, chuyển giao một phần hoặc chấp nhận | Giảm bằng RLS; tránh bằng dừng endpoint |
| **Risk acceptance** | Quyết định có thẩm quyền về một rủi ro còn lại | Ký duyệt ngoại lệ TTL theo policy tổ chức |
| **Control effectiveness** | Bằng chứng control hoạt động đúng với threat | Negative cross-tenant integration test |
| **Risk owner** | Người chịu trách nhiệm theo dõi và quyết định/escalate | Chủ sở hữu dữ liệu hoặc dịch vụ được chỉ định |

### 2.1. Không đồng nhất thiếu sót với rủi ro

“Không có RLS” **chưa phải** một kịch bản rủi ro đầy đủ; hệ thống có thể có cơ chế khác đạt yêu cầu. Một risk statement có nghĩa cần xác định:

> **Do [điều kiện/điểm yếu] và [đường tiếp cận], [threat actor] có thể [hành động] lên [asset], dẫn tới [hậu quả], mặc dù [các control] đang được áp dụng.**

Ví dụ sau khi có domain authorization:

> “Nếu một legacy worker có quyền đọc DB rộng không dùng domain PEP, một message bị giả có thể khiến nó xuất dữ liệu tenant beta. Gateway authorization không chặn được vì đường xử lý này không đi qua Gateway; cần kiểm tra job authority, worker IAM và data-plane isolation.”

### 2.2. Risk acceptance không phải một trạng thái kỹ thuật

Control có thể được kiểm chứng **PASS**, nhưng rủi ro tồn dư vẫn chưa được chấp nhận. Ngược lại, một stakeholder có thể **đồng ý chịu tác động vận hành** nhưng không có quyền cho phép bỏ security floor hoặc vi phạm nghĩa vụ pháp lý. Phân biệt ba câu:

- “Control được triển khai” → một **claim triển khai** cần bằng chứng.
- “Residual risk được đánh giá” → một **claim phân tích** có giả định và uncertainty.
- “Risk được chấp nhận” → một **quyết định quản trị** có thẩm quyền, scope và thời hạn.

## 3. Sản phẩm đầu ra và vai trò của buổi review

Buổi review cần tạo **decision package** chứ không chỉ một cuộc thảo luận.

| Người tham gia | Trách nhiệm |
|---|---|
| **Architecture owner** | Đề xuất phương án, DFD, giả định, trade-off và ADR |
| **Application owner** | Giải thích code/route, domain policy, migration, error behavior |
| **Security reviewer** | Threat model, security floor, control effectiveness, test oracle |
| **Data owner** | Phân loại dữ liệu, ảnh hưởng cross-tenant, retention và mức tác động |
| **SRE/Platform** | Availability, capacity, IAM, observability, rollback, incident readiness |
| **Product/Business** | Tác động người dùng, phụ thuộc đối tác, phương án di trú |
| **Risk authority** | Phê duyệt hoặc từ chối risk acceptance theo policy tổ chức |
| **Test owner** | Chứng cứ runtime, negative tests, fault injection, evidence link |

### 3.1. Bộ tài liệu yêu cầu

1. Problem statement và những yêu cầu **không thương lượng**.
2. Asset map, data-flow/trust-boundary diagram.
3. Threat scenarios, security invariants và risk assumptions.
4. Ít nhất ba candidate architectures có cùng khả năng nghiệp vụ.
5. Bảng trade-off và phân tích rủi ro sau kiểm soát.
6. Residual-risk register, risk-treatment plan và owner.
7. Test catalog, đo latency/cost/capacity thực khi có thể, bằng chứng deployment.
8. ADR, Go/No-Go và rollback/incident plan.

**Đánh giá kiến trúc không thể coi là hoàn tất nếu một quyết định trọng yếu chỉ được nêu bằng cụm từ “đúng best practice”.** Phải có cơ sở, điều kiện, ảnh hưởng và phương pháp kiểm chứng.

## 4. Phác thảo trust boundary và luồng dữ liệu

```mermaid
flowchart TD
    CLIENT["Client / Partner API"] --> EDGE["Gateway / TLS / Routing"]
    EDGE --> API["Invoice API v1/v2 + GraphQL"]
    API --> AUTH["Verified Identity + Domain PEP"]
    AUTH --> DB[("Shared Tenant Database")]
    AUTH --> JOB[("Job DB + Durable Outbox")]
    JOB --> QUEUE["Authenticated Broker"]
    QUEUE --> WORKER["Export Worker / Workload Identity"]
    WORKER --> DB
    WORKER --> STORE[("Private Export Storage")]
    API --> DOWNLOAD["Authorized Download Gateway"]
    DOWNLOAD --> STORE
    WORKER --> SECRETS["Secret Manager"]
    AUTH --> AUDIT[("Protected Audit")]
    JOB --> AUDIT
    WORKER --> AUDIT
    OPS["CI/CD + IAM Control Plane"] --> API
    OPS --> WORKER
```

**Sơ đồ mục tiêu**, chưa phải bằng chứng các control thực sự tồn tại. Với mỗi ranh giới cần phân tích:

| Boundary | Caller/đầu vào | Tài sản | Quyết định tin cậy |
|---|---|---|---|
| Internet → Edge | Request, token, headers, body | API/capacity | TLS, canonical routing, authentication, limits |
| API → Domain | Principal, action, resource ID | Invoice/role/grant | Resource/tenant/state authorization |
| Domain → DB | Tenant context, SQL, state | Dữ liệu private | Least-privileged role, scoped query/RLS |
| Domain → Queue | Job, actor, tenant, intent | Export command | Durable authority và producer identity |
| Queue → Worker | Message có thể replay | File export, side effect | Job lookup, lease, scope, idempotency |
| Worker → Storage | Object key/file | Bulk data | Private ACL, capability TTL, access checks |
| Workload → Secret | Assertion, secret reference | Credential | Issuer/audience/trust, per-resource policy |
| Control plane → Runtime | Deploy, IAM, policy, keys | Tất cả các lớp | Approval, separation of duties, drift audit |
| Backup → Recovery | Snapshot, key/role state | Data và security state | Integrity, revoke preservation, restore tests |

### 4.1. Các đường thay thế phải được vẽ

Không chỉ xem `GET /v2/invoices/{id}`. Cần đưa vào:

- REST v1, URL alias, nested routes và methods có thể thực hiện cùng action.
- Batch/search/export và GraphQL resolvers.
- RPC nội bộ, cron/batch, maintenance script và message replay.
- Truy cập object storage/CDN trực tiếp và cache.
- Admin/support console, workload có service account rộng.

**Một route không đi qua control cũng có thể là nguyên nhân giữ residual risk cao**, dù đường chính đã được bảo vệ rất kỹ.

## 5. Security floor: tách điều kiện bắt buộc khỏi phần có thể đánh đổi

Trước khi chấm điểm phương án, nhóm xác định security invariants:

| Mã | Security invariant | Test oracle |
|---|---|---|
| **I01** | Private action chỉ thực thi với user/workload đã xác thực đúng trust/audience | Không có dữ liệu/side effect từ principal không hợp lệ |
| **I02** | Không ai đọc/sửa hóa đơn tenant khác nếu thiếu grant được xác minh | Cross-tenant response và DB/artefact |
| **I03** | Mọi entrypoint có cùng security floor theo action/resource | REST v1/v2, GraphQL, batch, worker, storage tests |
| **I04** | Policy Deny/Indeterminate/Unavailable không được suy thành Permit | Fault injection và DB state |
| **I05** | Mutation phải qua state/version guard, không commit khi thiếu quyền | Conditional update và row version |
| **I06** | File export private không có public ACL hoặc link ngoài chính sách | Storage direct/capability tests |
| **I07** | Secret được cấp theo workload, resource và action, không dùng global shared key | IAM/secret manager negative tests |
| **I08** | Event/job giả, stale/replay không tạo effect trái scope | Job DB, idempotency, provider/artifact |
| **I09** | Audit bắt buộc có durable intent gắn với outcome thực | Commit/outbox/audit reconciliation |
| **I10** | Error/log/trace không để lộ token, dữ liệu nhạy cảm trái policy | Structured log/marker checks |
| **I11** | Quota, retry, timeout/size giới hạn được áp cho cả đường trực tiếp và async | Bounded load/failure tests |
| **I12** | Rollback/DR không hồi sinh credential, role, session hoặc share đã thu hồi | Revoke + failover/restore tests |

### 5.1. Ví dụ điều có thể đánh đổi

| Quyết định | Có thể tối ưu | Không được đánh đổi |
|---|---|---|
| Authz ở nhiều tầng | Số request PDP, cache, latency | I02, I03, I04 |
| Hạ tầng DB | Shared tenant DB, pool/cluster riêng | I02, I05 |
| Export | Sync vs async, UX và thời gian hoàn tất | I06, I08, I09 |
| Secret | SDK, broker, sidecar, dynamic credential | I01, I07 |
| API legacy | Migration window, adapter, format | I03, I04 |
| Failure recovery | Đường degrade, retry, queue size | I04, I08, I12 |

**Security floor là điều kiện vào bàn đánh đổi.** Nếu một candidate vi phạm I02/I04, nó phải bị loại hoặc sửa trước khi so sánh chi phí/hiệu năng. Không thể dùng điểm UX/cost cao để bù một bypass critical.

## 6. Threat scenarios và rủi ro ban đầu

Mỗi threat có actor, điều kiện, tác động và đường truy cập cụ thể.

| ID | Kịch bản | Tài sản/tác động | Điều cần kiểm chứng |
|---|---|---|---|
| **T01** | User alpha gọi API v1 bằng ID hóa đơn beta | Rò dữ liệu tenant | PEP mọi route, DB scope |
| **T02** | GraphQL/batch dùng repository không authz từng item | Bulk disclosure | Negative tests theo item |
| **T03** | PDP timeout; code fallback Allow | Unauthorized access/mutation | Explicit Permit only |
| **T04** | Export job nhận message giả hoặc replay | File xuất trái quyền, effect trùng | Producer/job/lease/idempotency |
| **T05** | Worker bị chiếm dùng shared payment key | Lộ secret, thao tác provider trái phép | Workload IAM, provider scope |
| **T06** | CDN/signed URL bị lộ sau revoke | Download bulk data ngoài quyền | TTL/capability/gated download |
| **T07** | Operator hoặc CI đổi IAM/policy/audit | Vô hiệu nhiều lớp cùng lúc | Control-plane separation & audit |
| **T08** | Rollback phục hồi policy/key/session cũ | Reopen revoked access | Security-state preservation |
| **T09** | Query tốn kém qua bulk/GraphQL vượt quota | DoS/noisy neighbor | Cost budgets, rate limits |
| **T10** | Code sửa lỗi trước khi ghi audit | Mutation không có bằng chứng | Local audit outbox/reconciliation |

### 6.1. Không tạo xác suất từ cảm giác

Có thể nêu **likelihood thấp/trung bình/cao** dựa trên exposure, khả năng khai thác, mức dễ tìm route và các control hiện có. Nhưng không thể kết luận “T01 có xác suất 37%/năm” nếu chưa có định nghĩa mô hình, dữ liệu và khoảng tin cậy phù hợp.

### 6.2. Lớp phòng vệ không giải quyết mọi phần của threat

Ví dụ với T01:

- Gateway authentication chặn anonymous; **không ngăn user alpha truy cập ID beta**.
- Domain PEP kiểm tra quyền trên hóa đơn; đây là primary.
- RLS/DB scoped role có thể làm backstop với lỗi quên tenant predicate.
- Audit giúp phát hiện hoặc điều tra truy cập, nhưng **không tự ngăn data exposure**.
- Backup và recovery xử lý mất dữ liệu/sự cố; không sửa BOLA.

Đánh giá rủi ro phải phản ánh **đúng khả năng của từng lớp**.

## 7. Ba phương án kiến trúc để lựa chọn

Các candidate sau đây có cùng mục tiêu nghiệp vụ: hỗ trợ đọc/sửa hóa đơn, xuất file và phục vụ đối tác. Mức control khác nhau.

### 7.1. Phương án A — Gateway-centric, shared DB, legacy routes

```mermaid
flowchart LR
    C["Clients v1/v2"] --> G["Gateway authn + coarse role"]
    G --> H["Handlers / legacy routes"]
    H --> DB[("Shared DB; application query filters")]
    H --> E["Export worker with shared service credential"]
    E --> ST[("Export Storage")]
```

**Lợi thế:** ít thành phần mới, có thể triển khai nhanh hơn, độ trễ ban đầu thấp, đơn giản với một số client hiện có.

**Giới hạn/rủi ro:** thiếu PEP theo từng tài nguyên ở domain, dễ bypass qua legacy/worker, shared credential rộng và object policy không nhất quán. **Ở trạng thái mô tả, A vi phạm I02/I03/I07** và **không đủ điều kiện** để xét phát hành. Không nên đưa A vào bảng điểm như một phương án “rẻ nhưng chấp nhận được” khi nó còn phá security floor.

### 7.2. Phương án B — Domain PEP + DB backstop + scoped workers

```mermaid
flowchart LR
    C["Clients / Partners"] --> G["Gateway"]
    G --> H["v1 Adapter / v2 / GraphQL"]
    H --> D["Domain PEP + State Guards"]
    D --> DB[("Shared DB: Tenant RLS + Scoped Role")]
    D --> J[("Job + Audit Outbox")]
    J --> W["Scoped Export Worker"]
    W --> ST[("Private Object Storage")]
    W --> SM["Scoped Secret Manager Access"]
```

**Ưu điểm:** kiểm tra quyền ở tầng domain dùng chung, thêm backstop dữ liệu, cô lập workload, giảm điểm bypass, vẫn có thể di trú dần các client cũ; hạ tầng dùng chung giữ chi phí vận hành tương đối phù hợp.

**Giới hạn/rủi ro:** RLS session context và policy ở app có thể có **common-mode failure**; shared DB/worker là phạm vi ảnh hưởng chung; authz và outbox tăng độ phức tạp/latency; rollout v1/v2 phải kiểm tra mixed-version.

**Điều kiện:** mapping principal–tenant từ nguồn tin cậy, RLS áp trên role thật, mọi handler/worker đi qua PEP, storage IAM thật và audit đủ nghĩa. Chưa có runtime evidence thì B vẫn là **candidate**, không phải thiết kế đã chứng minh PASS.

### 7.3. Phương án C — Isolation theo tenant/nhóm nhạy cảm

```mermaid
flowchart TD
    G["Gateway + Verified Tenant Routing"] --> P["Shared Policy Authority"]
    P --> A["Tenant A domain service"]
    P --> B["Tenant B domain service"]
    A --> DA[("Tenant A data + private objects")]
    B --> DB[("Tenant B data + private objects")]
    A --> SA["Tenant A workload identity"]
    B --> SB["Tenant B workload identity"]
```

**Ưu điểm:** tách data/storage/IAM/workload theo tenant hoặc nhóm rủi ro, giảm tác động của một số sai sót/shared runtime; dễ đặt data residency hoặc kiểm soát riêng khi cần.

**Giới hạn/rủi ro:** onboarding, provisioning, backup, policy drift, key rotation, incident response và migration khó hơn; nhiều deployment/role có thể làm tăng xác suất **misconfiguration vận hành**. Nếu Gateway định tuyến sai tenant hoặc các cluster cùng tin một control-plane credential toàn quyền, lỗi vẫn có thể ảnh hưởng nhiều tenant. Tách hạ tầng không tự thay resource-level authorization.

### 7.4. Không có phương án “tự động an toàn nhất”

Lựa chọn phụ thuộc **data classification, yêu cầu hợp đồng/pháp lý, trust model, mức rủi ro, năng lực vận hành và evidence**. C với isolation vật lý mạnh hơn một số chiều nhưng có thể tăng rủi ro operational drift nếu team không đủ năng lực. B có thể thích hợp cho đa số tenant theo giả định, đồng thời dùng mô hình C cho nhóm tenant/tác vụ đòi isolation mạnh hơn.

## 8. Quy trình so sánh trade-off đúng thứ tự

Đánh giá mỗi phương án theo bốn vòng:

1. **Gate 0 — Security floor:** phương án có vi phạm bất biến bắt buộc không? Nếu có, loại hoặc yêu cầu sửa trước khi chấm.
2. **Gate 1 — Threat coverage:** threat nào được primary/backstop/detection/recovery xử lý và giới hạn ở đâu?
3. **Gate 2 — Non-security trade-offs:** đo hoặc ước lượng có ghi giả định về latency, chi phí, độ phức tạp, UX, di trú và DR.
4. **Gate 3 — Residual risk:** rủi ro nào còn lại sau control, có owner, evidence, treatment, expiry và authority không?

### 8.1. Các chiều trade-off cần xem

| Chiều | Câu hỏi quyết định | Evidence tốt hơn cảm giác |
|---|---|---|
| **Confidentiality** | Có ngăn cross-tenant/PII leak trên mọi route? | Negative E2E, DB/storage oracle |
| **Integrity** | Có kiểm tra quyền/state/transaction? | Conditional update, provider/outbox reconciliation |
| **Availability** | Nếu PDP, DB, broker, scanner lỗi? | Fault-injection, SLO/error budgets |
| **Latency** | P95/P99 có vượt SLO không? | Benchmark build và workload thực |
| **Scalability** | Tenant/worker tăng ảnh hưởng ra sao? | Load/capacity test và contention |
| **Operational complexity** | Bao nhiêu policy/secret/cluster/migration path? | Inventory, runbook, staffing evidence |
| **Cost** | Runtime, storage, networking, nhân sự, DR? | Cost model có assumption |
| **User experience** | Extra login/step-up, error, batch behavior? | User research, partner testing |
| **Auditability** | Có chứng minh outcome và xử lý incident? | Outbox, immutable/protected evidence |
| **Reversibility** | Có rollback-safe và không mất security state? | Mixed-version/restore rehearsal |

### 8.2. Một số lựa chọn không được chấm bằng điểm bù trừ

- “Latency thấp hơn” không hợp thức hóa việc cho phép cross-tenant read.
- “Chi phí rẻ hơn” không thay việc thu hồi khóa đã bị lộ.
- “Availability cao hơn” không hợp thức hóa default Permit khi PDP lỗi.
- “Dễ vận hành hơn” không biện minh không có audit bắt buộc cho thay đổi quyền.

Các mục tiêu bảo mật loại này là **ràng buộc**, không phải hạng mục có thể bị trừ vài điểm.

## 9. Trade-off matrix và cách sử dụng điểm số

Một **bảng điểm minh họa** chỉ áp dụng sau khi candidate đáp ứng điều kiện bắt buộc.

| Tiêu chí | B: Shared DB có backstop | C: Tenant/segmented isolation |
|---|---|---|
| Bảo vệ một số lỗi truy vấn chéo tenant | Khá, nếu RLS/PEP đúng | Có thêm isolation hạ tầng, vẫn cần PEP |
| Tác động khi workload/data plane bị chiếm | Có shared blast radius | Có thể hẹp hơn theo tenant |
| Khả năng quản trị policy | Tập trung, tương đối ít phiên bản | Nhiều instance và nguy cơ drift |
| Chi phí vận hành | Có thể thấp hơn ở quy mô nhỏ/vừa | Có thể cao hơn do nhân bản tài nguyên |
| Latency | Thường có ít hop hơn | Tùy routing và kiến trúc thực |
| Khả năng đáp ứng yêu cầu isolation đặc thù | Có giới hạn | Linh hoạt hơn ở nhóm tenant riêng |
| Khả năng migration từ legacy | Có thể theo pha | Có thể cần data split và cutover phức tạp |
| Rủi ro phục hồi/DR | Shared recovery domain | Nhiều recovery domains cần điều phối |

**Không đưa con số tuyệt đối vào các ô khi chưa đo.** Một giả thuyết như “B ít hop hơn” không đủ kết luận B nhanh hơn trong mọi môi trường; một hệ thống C có caching/locality tốt vẫn có thể nhanh hơn. Cần xác định benchmark, giả định và kết quả thực.

### 9.1. Điểm số có thể hỗ trợ thảo luận, không thay phán đoán

Ví dụ nội bộ có thể chấm mỗi chiều **1–5**, với 5 là phù hợp hơn, có trọng số do stakeholder thống nhất. Nhưng:

- Phải nói rõ điểm của từng ô dựa trên **số liệu hay giả định**.
- Không lấy điểm bảo mật kiểu “4/5” để nói vẫn chấp nhận 1/5 khả năng rò dữ liệu.
- Thử **sensitivity analysis**: nếu trọng số cost tăng hoặc tầm quan trọng data isolation đổi, thứ tự phương án có đổi không?
- Dùng **ngưỡng bắt buộc riêng** cho security floor; tổng điểm chỉ so những lựa chọn đã vượt ngưỡng.
- Ghi sự không chắc chắn: dữ liệu chưa đủ thì kết luận là “cần bằng chứng”, không chọn dựa vào cảm giác.

## 10. Cách viết residual risk đúng sau khi chọn control

Residual risk không phải “rủi ro đã được giải quyết”. Nó là kịch bản **vẫn có thể xảy ra** sau những lớp bảo vệ đang có.

### 10.1. Ví dụ T01 sau khi thêm domain PEP và RLS

**Trước kiểm soát:** user alpha có thể đoán invoice ID beta, code tìm theo ID và trả kết quả.

**Control đã đề xuất:** domain PEP theo principal–action–resource, query scoped theo tenant, RLS trên app runtime role, response projection và cross-tenant regression tests.

**Residual risk cần ghi nhận:** một app RCE hoặc SQL injection có khả năng thay context DB, một elevated migration role hoặc đường legacy vẫn có thể phá isolation; code chính và RLS cũng có thể chia sẻ nguồn tenant context bị giả mạo nếu thiết kế sai.

**Bằng chứng cần có:** kiểm thử role không có BYPASSRLS, pool không rò session context, v1/v2/GraphQL/worker đều được kiểm tra, query trực tiếp qua app role bị hạn chế, review quyền migration và control plane.

Không kết luận `risk=0` chỉ vì test happy path PASS.

### 10.2. Mẫu risk statement sau mitigation

> “Sau khi triển khai [các control cụ thể], [threat scenario] vẫn có thể xảy ra trong điều kiện [failure/common-mode/bypass]. Mức tác động còn lại là [loại hậu quả], khả năng xảy ra được đánh giá [và bằng chứng/uncertainty], hành động tiếp theo là [treatment/owner/deadline], và [trigger] sẽ buộc đánh giá lại.”

### 10.3. Bốn lựa chọn xử lý rủi ro

| Cách | Ý nghĩa | Ví dụ |
|---|---|---|
| **Reduce/Mitigate** | Thêm hoặc cải thiện kiểm soát | Bổ sung RLS, workload scope, negative test |
| **Avoid** | Không triển khai/không cung cấp đường gây rủi ro | Ngừng endpoint legacy không thể vá an toàn |
| **Transfer/Share** | Phân chia tác động/trách nhiệm theo hợp đồng hoặc bảo hiểm | Sử dụng provider có SLA, giới hạn trách nhiệm hợp lệ |
| **Accept** | Có thẩm quyền đồng ý giữ phần rủi ro đã hiểu rõ | Ngoại lệ ngắn hạn với owner, TTL và điều kiện |

**Transfer không làm kỹ thuật rủi ro biến mất.** Một cloud provider chịu trách nhiệm một phần hạ tầng không tự bảo vệ authorization do ứng dụng viết sai.

## 11. Đánh giá rủi ro định tính và uncertainty

Đánh giá theo **likelihood × impact** có thể hữu ích cho xếp thứ tự, nhưng phải giải thích tiêu chí. Bảng sau là mẫu **do workshop tự định nghĩa**.

### 11.1. Impact scale minh họa

| Mức | Mô tả |
|---|---|
| **1 — Thấp** | Ảnh hưởng cục bộ, không lộ dữ liệu nhạy cảm, phục hồi đơn giản |
| **2 — Hạn chế** | Gián đoạn nhỏ/ảnh hưởng dữ liệu ít nhạy cảm với xử lý được kiểm soát |
| **3 — Đáng kể** | Ảnh hưởng nghiệp vụ/tenant rõ, cần điều tra và khắc phục |
| **4 — Cao** | Có thể lộ dữ liệu nhạy cảm đáng kể hoặc làm gián đoạn dịch vụ trọng yếu |
| **5 — Rất cao** | Rò dữ liệu hàng loạt, gian lận nghiêm trọng hoặc hậu quả bắt buộc escalation |

### 11.2. Likelihood scale minh họa

| Mức | Diễn giải định tính |
|---|---|
| **1 — Rất khó** | Đòi nhiều điều kiện hiếm, exposure được hạn chế và control có bằng chứng |
| **2 — Khó** | Có đường khả thi nhưng cần điều kiện kỹ thuật/phối hợp đáng kể |
| **3 — Có thể** | Đường tấn công hiện diện, tiền điều kiện không quá hiếm |
| **4 — Dễ xảy ra hơn** | Exposure rộng hoặc thiếu control quan trọng |
| **5 — Rất đáng lo** | Đường dễ tiếp cận, dễ bị lạm dụng, control còn yếu hoặc có incident signals |

Các mô tả là **ước lượng tương đối theo kịch bản**, không phải phần trăm hàng năm và không suy ra quy luật thống kê.

### 11.3. Ma trận 5 × 5 là công cụ xếp hàng, không là phép tính xác suất

```text
Illustrative ordinal prioritization:
  likelihood: 1..5
  impact:     1..5
  score:      likelihood * impact

  1..4    = review routinely
  5..9    = assign mitigation and owner
  10..16  = leadership/security review
  17..25  = critical escalation

This is an example workshop rule, NOT a universal standard.
Never use it to override a mandatory security invariant.
```

Nhân hai **ordinal scales** không tạo ra expected financial loss hoặc xác suất thật; khoảng cách giữa “2” và “3” không nhất thiết bằng giữa “4” và “5”. Ngưỡng chỉ có ý nghĩa nếu được tổ chức xác định và thử độ nhạy. Với security floor, **vi phạm bất biến đã biết vẫn là No-Go** dù điểm số minh họa thấp.

### 11.4. Ghi bằng chứng và khoảng không chắc chắn

| Kết luận | Độ tin cậy | Bằng chứng còn thiếu |
|---|---|---|
| REST v2 có resource-level authz | Tương đối cao nếu đã E2E test | Route v1, worker, cache |
| RLS chặn query thiếu tenant | Chưa chứng minh nếu chỉ xem migration SQL | Test với app role/pool thật |
| Link export ít bị rò | Chưa rõ nếu không có telemetry audit/TTL test | Direct storage/CDN test |
| Phương án C dễ vận hành | Giả định | IaC drift/DR/on-call capacity |

Một residual-risk register không ghi uncertainty dễ trở thành báo cáo quá tự tin.

## 12. Tính toán định lượng minh họa và hạn chế

Nếu có dữ liệu đủ tin cậy, có thể dùng **scenario analysis** để hỏi “mức chênh tác động nếu một sự cố xảy ra” thay vì tạo xác suất chính xác giả.

Giả sử trong một kịch bản hoàn toàn **giả định**:

- Phương án B dùng database chung: một sự cố vượt các lớp có thể ảnh hưởng tối đa nhiều tenant cùng cluster.
- Phương án C tách data plane theo tenant: cùng lỗi tại một runtime có thể ảnh hưởng ít tenant hơn.
- C có thêm chi phí vận hành, số deployment và khả năng drift.

Một mô hình độ nhạy có thể đặt các biến:

```text
Expected annual loss (only if inputs are defensible):
  EAL = frequency_per_year * loss_per_event

Scenario B:
  possible incident loss = {low, central, high}
Scenario C:
  possible incident loss = {low, central, high}

Additional annual operational cost:
  C = measured infrastructure + staffing + DR + migration cost

Decision:
  Compare scenarios, uncertainty and hard security constraints.
  Do not infer frequency or loss from ordinal risk scores.
```

### 12.1. Ví dụ số học có giới hạn

Nếu **giả định** tần suất sự cố là 0,1/năm và tổn thất mỗi lần là 2 tỷ VND, EAL toán học bằng **200 triệu VND/năm**. Nhưng kết quả **chỉ đúng với giả định đầu vào**; nó không chứng minh tần suất thật, không bao gồm tail risk và không thể dùng độc lập để chấp nhận khả năng rò dữ liệu vi phạm security floor. Nếu tần suất có thể từ 0,01 đến 0,5/năm và tổn thất 0,5 đến 10 tỷ VND, dải kết quả rất rộng, đòi hỏi đánh giá kịch bản và nguồn dữ liệu thay vì một con số duy nhất.

### 12.2. Không dùng “kinh phí thấp hơn tổn thất kỳ vọng” làm ngoại lệ tự động

Một sự cố có thể gây tác động ngoài tiền: quyền riêng tư, nghĩa vụ pháp lý, gián đoạn khách hàng, mất tin cậy và ảnh hưởng lâu dài. Khi policy đã quy định control bắt buộc, **số học không thay quyết định tuân thủ**. Mô hình chi phí giúp chọn **cách triển khai giữa những lựa chọn đều đáp ứng yêu cầu**, không cho phép bỏ chặn truy cập trái phép.

## 13. Residual-risk register: bằng chứng và người chịu trách nhiệm

Một **risk register** có giá trị khi mỗi hàng là một **kịch bản rủi ro cụ thể**, có control đang áp, rủi ro còn lại, bằng chứng, người chịu trách nhiệm và quyết định tiếp theo. Không ghi hàng loạt nhãn như “SQL Injection — Medium” mà không nói đến asset, route và hậu quả.

### 13.1. Risk register minh họa cho phương án B

| ID | Rủi ro tồn dư sau kiểm soát | Control dự kiến | Hạn chế và evidence còn thiếu | Hướng xử lý/owner |
|---|---|---|---|---|
| **R01** | App RCE/SQL injection có thể ảnh hưởng tenant context DB | Domain PEP, RLS, scoped role | Cùng app có thể thiết lập DB context; chưa thử SQL injection/pooling | Runtime hardening, RLS negative test; Application + Data |
| **R02** | Đường v1/GraphQL/worker vẫn gọi repository trực tiếp | Shared domain API, route inventory | Inventory chưa chứng minh đầy đủ; mixed-version có bypass | Remove direct paths, integration matrix; API owner |
| **R03** | Share đã revoke nhưng Permit cache còn hiệu lực | Policy cache, version/epoch | Freshness window và cross-region propagation chưa rõ | Define revocation SLA, invalidate/recheck; Identity |
| **R04** | Signed URL export bị lộ và vẫn dùng được trong TTL | Private bucket, scoped capability | Storage provider có thể không hỗ trợ revoke từng URL ngay | Giảm TTL, gated download theo nhạy cảm; Storage owner |
| **R05** | Worker bị chiếm dùng secret trong phạm vi được cấp | Workload identity, secret policy | Process compromise vẫn có thể đọc/use secret hiện hành | Provider scope, short lease, isolate runtime; Platform |
| **R06** | Broker duplicate hoặc provider timeout dẫn tới effect trùng | Job DB, idempotency key | Provider semantics chưa được kiểm thử khi timeout sau commit | Reconciliation tests, command state; Payments/SRE |
| **R07** | Audit outbox tồn nhưng publisher backlog/mất khả năng tiêu thụ | Transactional outbox, protected sink | Chưa kiểm thử backlog limit, restore và integrity | Backpressure, monitor, audit reconciliation; SRE/Security |
| **R08** | Rollback/failover áp snapshot có role/secret đã revoke | Revocation authority, rollback-safe build | DR test chưa chứng minh state freshness | DR rehearsal, no-revival tests; Identity/DR |
| **R09** | IAM/secret policy drift tạo permission rộng | Policy-as-code, review | CI có thể không phát hiện runtime manual changes | Drift detection, separate grants; Platform/Security |
| **R10** | RLS/PEP tăng latency, operator có thể tắt guard khi incident | Performance capacity, runbook | Chưa có canary P95/P99, retry/circuit behavior | Load test, graceful degradation; Application/SRE |
| **R11** | API v1 sống lâu, surface/dependency cũ tiếp tục tồn tại | Compatibility adapter và sunset plan | Một số đối tác có batch hiếm chưa xác nhận nâng cấp | Owner/TTL, telemetry, deprecate; Product/API |
| **R12** | Control-plane principal có thể tắt nhiều lớp | Approvals, IAM scoping, audit | Separation of duties chưa được chứng minh | Protected deployment policy and reviews; Platform |

Tất cả R01–R12 ở đây là **rủi ro cần xác minh**, không khẳng định đã xảy ra hoặc đã được chấp nhận. Bảng ngắn giúp thảo luận; hồ sơ vận hành cần chứa đủ trường: **asset, scenario, initial assessment, controls, residual assessment, assumptions, evidence, treatment, owner, review deadline, acceptance authority, exception/decision ID và trigger**.

### 13.2. Phân biệt “đã được giảm” và “dự kiến sẽ giảm”

Không ghi “residual risk thấp” nếu lớp giảm thiểu mới chỉ là một ticket:

```text
CURRENT:
  Risk: high / control not yet deployed
  Evidence: vulnerable legacy route confirmed in test

TARGET:
  Risk: expected lower after migration and verification
  Controls: shared PEP + RLS + scoped worker + test suite

DECISION:
  Do not mark the target risk as current risk before evidence passes.
```

Trong hồ sơ, nên có **current residual risk**, **target residual risk** và **expected delta** riêng, kèm trạng thái verified/not verified. Điều này tránh một bảng risk đẹp che đi việc security control vẫn đang chờ triển khai.

### 13.3. Đo rủi ro theo từng threat, không làm trung bình tất cả

Một candidate có thể làm giảm T01 (BOLA) nhưng tăng T07 (control-plane complexity) hoặc T09 (capacity). Không nên kết luận “giảm 30% rủi ro tổng thể” khi chưa có mô hình đo phù hợp. Có thể trình bày:

| Threat | Trước | Sau dự kiến | Vì sao | Điều kiện xác minh |
|---|---|---|---|
| T01 BOLA | Cao | Thấp hơn nếu đúng | PEP + scoped DB | Cross-tenant routes, RLS runtime |
| T05 secret theft | Cao | Hẹp hơn theo workload | Scoped identity/key | Unauthorized workload secret request |
| T07 config takeover | Chưa rõ | Vẫn đáng kể | Một admin có thể sửa nhiều control | Privilege separation/CI/audit review |
| T09 overload | Trung bình | Có thể tăng lúc đầu | Extra authz/outbox work | Load/capacity benchmark |

“Thấp hơn” vẫn có điều kiện; **không đưa vào accepted risk** trước khi owner và người có thẩm quyền hoàn thành review.

## 14. Trade-off 1 — Shared database + RLS hay isolation theo tenant?

Đây là quyết định nổi bật của CloudInvoice. Nhiều tenant dùng chung database giảm trùng lặp vận hành, trong khi database riêng từng tenant tăng khả năng phân tách một số sự cố.

### 14.1. So sánh theo attacker capability

| Capability của attacker | Shared DB + RLS | Per-tenant DB/cluster |
|---|---|---|
| User biết ID tenant khác | Domain PEP/RLS phải chặn | Gateway/domain vẫn phải chặn route sai |
| Developer quên tenant filter | RLS có thể chặn nếu context đúng | Data placement có thể giảm hậu quả |
| App runtime bị RCE | Có thể thao túng queries/context trong granted scope | Có thể chỉ tác động tenant/runtime bị chiếm, tùy IAM |
| DB privileged account bị lộ | Có thể ảnh hưởng toàn shared DB | Một account độc lập có thể giới hạn phạm vi, nếu thật sự tách |
| Central deploy role bị chiếm | Có thể ảnh hưởng toàn service | Có thể ảnh hưởng nhiều tenant nếu dùng cùng control plane |
| Backup restore lỗi | Shared backup ảnh hưởng nhiều tenant | Per-tenant backup làm tăng số lần quy trình phải làm đúng |

### 14.2. Điều kiện để RLS thật sự là backstop

- DB role của ứng dụng **không có BYPASSRLS**, không là superuser.
- Tenant context đến từ principal đã xác thực, không từ `X-Tenant-Id` hoặc payload.
- Connection pool không rò context qua request/tenant.
- Các bảng/view/function/worker/DB admin paths được kiểm kê.
- RLS có chính sách UPDATE/INSERT/DELETE phù hợp, không chỉ SELECT.
- Mọi đường elevated role được tách trách nhiệm và có audit.

### 14.3. Quyết định minh họa

Chọn **B làm baseline** cho các tenant theo giả định, với domain authorization và DB RLS được kiểm chứng. Sử dụng **C có điều kiện** cho nhóm tenant có yêu cầu isolation đặc thù hoặc khi risk review cho thấy blast radius của shared data plane không thể chấp nhận.

Đây chỉ là **phương án đề xuất cho workshop**, không phải lựa chọn mặc định trong thực tế. Nếu B chưa đạt I02 trong runtime tests, không được phát hành cho bất kỳ tenant nào chỉ vì “C quá đắt”.

### 14.4. Risk trigger phải làm đổi quyết định

Một nhóm tenant tăng mức nhạy cảm, xuất hiện yêu cầu data residency, một sự cố RCE cho thấy backstop không độc lập, hoặc chi phí vận hành C giảm đáng kể đều có thể là **trigger để mở lại ADR**. Quyết định kiến trúc là snapshot của các điều kiện, không phải định luật bất biến.

## 15. Trade-off 2 — Authorization mạnh vs latency và availability

Các kiểm tra liên tục có thể ảnh hưởng hiệu năng, nhất là khi PEP gọi một PDP từ xa cho mọi item trong batch. Tuy nhiên, bỏ authorization để giảm latency là vi phạm security floor.

### 15.1. Những cách tối ưu **trong** security floor

| Phương án | Lợi ích | Điều kiện bảo vệ |
|---|---|---|
| PDP gần service/domain | Ít network latency | Policy và context đúng, đồng bộ phiên bản |
| Batch policy evaluation | Giảm số round trip | Kiểm tra **từng resource**; không cấp quyền cả batch bằng item đầu |
| Cache decision có thời hạn | Giảm tải PDP | Key đủ principal/action/resource/tenant/policy epoch; revoke freshness |
| Precompute permission index | Đọc nhanh với tập dữ liệu lớn | Đồng bộ grant/state, không trả stale permissions |
| DB RLS + query scope | Giảm hậu quả bug query | Vẫn cần action-level policy và trusted session context |
| Async action nặng | UX ít chờ hơn | Job/worker phải có authority và state checks |
| Degrade read-only an toàn | Giữ tính năng không cần dependency đang lỗi | Không cho read/private action nếu không xác minh được quyền |

### 15.2. Phân biệt policy cache với kết quả kiểm chứng

Một cached Permit phải gắn đúng **subject, tenant, action, resource, context ảnh hưởng quyền và policy version**. Nếu role bị revoke hoặc document chuyển owner, cache có thể đã cũ. Security review cần xác định:

- Dữ liệu nào có thể cache và thời gian tối đa theo action.
- Revoke propagation và epoch/version.
- Với action rủi ro cao, có yêu cầu recheck tại commit/download không.
- Lỗi PDP làm cache hết hạn được xử lý thế nào.
- Có policy nào cho phép dùng stale Permit trong giới hạn hay không; nếu có phải được **xác định và phê duyệt cụ thể**.

**Không viết `catch { return cachedPermit ?? true; }`**. Khi không có căn cứ Permit hợp lệ, hệ thống không được cấp quyền mới.

### 15.3. Đo trade-off đúng cách

Benchmark cần ghi rõ:

```text
Metric: API P95/P99 latency; policy lookup count; DB query time
Workload: 1, 10, 100 invoices; cross-tenant negative requests
State: policy warm/cold cache; revoked role; PDP timeout
Build: exact artifact digest, deployment config and policy version
Expected: correct security outcome, bounded latency and resource use
Result: NOT_MEASURED until actual experiment runs
```

Không “đạt SLO” nếu kết quả nhanh đến từ việc route đã bypass authorization. Dashboard latency và **unexpected Permit** phải được review cùng nhau.

## 16. Trade-off 3 — Export trực tiếp, async và cách tải artifact

### 16.1. Hai cách phục vụ export

**Sync export:** HTTP request tạo file và trả ngay; đơn giản cho file nhỏ nhưng giữ kết nối, tăng request-time cost, có thể bị DoS; nếu response đã gửi phần dữ liệu rồi lỗi policy thì khó thu hồi.

**Async export:** API tạo scoped job và trả 202/Accepted; worker có thời gian xử lý và quota riêng; tăng phức tạp queue, idempotency, trạng thái quyền trong lúc chờ và audit.

| Tiêu chí | Sync export | Async export |
|---|---|---|
| UX | Kết quả ngay khi nhỏ | Người dùng theo dõi job |
| Capacity | HTTP worker giữ tài nguyên | Có thể áp backpressure/budget |
| Permission timing | Quyền tại request và suốt quá trình | Quyền tại submit và theo policy ở process/download |
| Retry semantics | Khó nếu đã stream bytes | Cần idempotency/replay handling |
| Audit outcome | Response có thể bị ngắt sau side effect | Phân biệt Accepted/Completed/Downloaded |
| Residual risk | Trả dữ liệu từng phần, resource exhaustion | Stale job, duplicate effect, storage link leak |

### 16.2. Signed URL vs gated download

**Signed URL ngắn hạn** giúp download qua storage/CDN hiệu quả, nhưng bearer link có thể bị chia sẻ. **Gated download** đi qua service xác minh quyền tại thời điểm tải, tăng kiểm soát revoke nhưng tăng chi phí/latency và nguy cơ bottleneck.

Không có một đáp án tối ưu chung. Với dữ liệu rất nhạy cảm hoặc cần thu hồi gần tức thời, gated download có thể đáng giá. Với file lớn, link TTL ngắn, object private, scope hẹp và chính sách phát link tốt có thể phù hợp. **Cả hai phải kiểm chứng trực tiếp ở storage**, không chỉ API response.

### 16.3. Residual risk riêng của export

- Link đã phát có thể còn hiệu lực dù user vừa revoke quyền, tùy capability semantics.
- Worker có thể xử lý job đã bị hủy nếu trạng thái không được recheck.
- File có thể đã ghi private storage trước khi event Completed được commit.
- Một lần retry duplicate có thể tạo artifact dư hoặc provider effect trùng.
- Audit có thể ghi Accepted nhưng không đối chiếu Completed/Downloaded.

**Quyết định review:** chọn async export cho tác vụ nặng, job record bền vững, worker identity scoped, private storage, TTL của link theo phân loại dữ liệu và explicit reauthorization contract. Chỉ ghi “risk thấp hơn” sau khi có job replay, storage/TTL/revoke và audit reconciliation tests.

## 17. Trade-off 4 — Workload identity, secret broker và khả năng phục hồi

Một shared static payment key dễ tích hợp nhưng làm các service không liên quan có cùng quyền. Workload identity + scoped secret manager giảm bề mặt lộ, song tăng phụ thuộc vào issuer, STS, policy và secret lifecycle.

### 17.1. So sánh

| Phương án | Lợi ích | Rủi ro tồn dư |
|---|---|---|
| Shared static secret trong env | Ít thành phần; code legacy dễ dùng | Copy rộng, khó attribution/revoke, lộ từ workload không liên quan |
| Per-workload secret stored centrally | Phân tách blast radius tốt hơn | Secret vẫn có thể bị copy trong runtime, rotation/cache phức tạp |
| Federation + secret manager | Identity được xác minh, quyền scoped/short-lived | Issuer/IAM misconfig, token replay, STS outage |
| Dynamic downstream credential | Không phải phát key cố định khi provider hỗ trợ | Lease/session/connection pool/revocation semantics |

**Shared key toàn quyền** ở trạng thái mô tả không đạt I07, nên không phải một lựa chọn có thể “được bù điểm” bởi simplicity.

### 17.2. Common-mode cần nhận diện

- Tất cả workload dùng một service account.
- STS trust `sub=*` hoặc secret policy cho mọi secret.
- Broker có global-read và nhận `requestedRole` từ client làm authority.
- Node metadata service phát role quyền rộng cho container.
- CI/CD có thể deploy image tùy ý dưới privileged workload identity.

Một vault có thể lưu secret an toàn khi nghỉ (*at rest*) nhưng **không bảo vệ khi IAM cho sai workload đọc**. Need-to-know phải được cưỡng chế ở identity, secret policy và downstream.

### 17.3. Xử lý outage

Khi STS/secret manager không thể xác minh credential:

- Không tự sử dụng shared admin key hoặc bỏ kiểm tra signature.
- Giữ job payment/export ở trạng thái pending/blocked theo policy.
- Có bounded retry/backoff và quota để tránh overload.
- Có thể duy trì tính năng **không phụ thuộc secret đang lỗi**, nếu kiểm soát quyền của tính năng đó vẫn hoạt động.
- Đảm bảo reissue/rotation và revoke đúng, không phục sinh credential sau rollback.

Residual risk còn lại là **credential đã cấp trước khi workload bị chiếm** vẫn có thể bị lạm dụng trong phạm vi thời hạn và quyền của nó; cần giảm bằng provider scope, isolation, monitoring và revocation.

## 18. Trade-off 5 — Giữ API legacy hay sunset nhanh?

Khi một số đối tác còn dùng REST v1, có ba lựa chọn:

1. **Giữ v1 nguyên trạng:** giảm gián đoạn tức thời nhưng có thể giữ BOLA/weak token → **không chấp nhận nếu vi phạm security floor**.
2. **Adapter v1 có guard mới:** giữ wire contract hợp lệ, map vào cùng domain PEP, dữ liệu/secret/audit chung security floor → phù hợp trong cửa sổ di trú có owner và TTL.
3. **Sunset v1:** giảm bề mặt tấn công nhưng cần kế hoạch di chuyển batch/offline consumers.

### 18.1. Tách compatibility khỏi bypass

Giữ `invoice_no` của v1 có thể hợp lệ; giữ hành vi `findById` không kiểm tra tenant là **không**. Nếu v1 trước đây trả 200 cho đọc chéo tenant nhưng giờ trả 403/404, đó là **security bug fix có chủ đích**, không phải regression phải khôi phục.

### 18.2. Di trú theo cohort

```mermaid
flowchart LR
    I["Inventory consumers"] --> P["Patch v1 security floor"]
    P --> A["Shared domain PEP + adapter"]
    A --> C["Canary v2 per cohort"]
    C --> V{"Negative tests and usage OK?"}
    V -->|No| R["Contain feature, fix safely"]
    V -->|Yes| S["Sunset v1 + revoke legacy grants"]
    S --> F["Verify no alternate bypass"]
```

Các batch hiếm có thể chỉ chạy cuối tháng/quý. **Không suy “0 request trong 7 ngày” thành không còn consumer** nếu inventory chưa có lịch hoạt động. Khi key bị lộ hoặc endpoint không thể giữ security floor, cần containment nhanh hơn kế hoạch deprecation thông thường.

### 18.3. Residual risk của migration

- Mixed-version instance xử lý token/policy khác nhau.
- Client dùng cache hoặc endpoint alias đã sunset.
- Job v1 còn trong queue sau khi API v1 bị tắt.
- Service account legacy vẫn truy cập dữ liệu trực tiếp.
- Feature flag có thể bật lại handler yếu khi sự cố.

Risk treatment cần bao gồm **negative tests sau sunset**, thu hồi keys/roles/flags, xử lý pending jobs và chứng minh không còn đường bypass.

## 19. Trade-off 6 — Audit, observability và bảo vệ quyền riêng tư

Ghi nhiều dữ liệu hơn không đồng nghĩa điều tra tốt hơn. Nếu log chứa token, dữ liệu hóa đơn và signed URL, hệ thống observability trở thành **kho dữ liệu nhạy cảm mới** với rủi ro truy cập, retention và sao chép.

### 19.1. Ba mục đích phải tách

| Mục đích | Trường cần | Không nên tùy tiện ghi |
|---|---|---|
| Audit | Actor/workload, action, resource ref, decision, outcome, policy version, correlation | Raw token, password, secret, nội dung hóa đơn |
| Metrics | Counts/latency/quota/denial có label cardinality hữu hạn | User ID/email/token làm metric labels |
| Diagnostic trace | Sanitized route, latency, dependency error, bounded context | Authorization header, full payload/stack chứa secret |

### 19.2. Audit control vs residual risk

Một local transactional outbox giúp giảm mất **audit intent** sau DB commit, nhưng vẫn có residual risk:

- Publisher backlog kéo dài không được phát hiện.
- Event ở store nhận sai outcome (Accepted thay vì Completed).
- Actor/principal được lấy từ header tự khai.
- Audit index bị xóa/sửa bởi admin quá rộng.
- Restore làm lệch event timeline và state.
- Người điều tra đọc được dữ liệu của tenant ngoài phạm vi.

Cần retention, IAM, integrity/reconciliation và query authorization. **Log thêm raw dữ liệu để “đủ bằng chứng” có thể tạo rủi ro bảo mật mới**, nên lựa chọn field phải có lý do.

### 19.3. Quyết định minh họa

Áp structured audit theo schema allowlist, lưu intent bền vững cho mutation cần audit, bảo vệ store, và đo gap với nguồn commit; diagnostics dùng redaction và retention ngắn hơn khi phù hợp. Chỉ tăng mức chi tiết điều tra theo quy trình có thẩm quyền, không bật log chứa secret rộng rãi khi có incident.

## 20. Rủi ro tập trung và common-mode failure

**Defense in depth** có thể bị đánh giá quá cao nếu nhiều control **cùng phụ thuộc vào một nguồn tin sai hoặc một principal toàn quyền**.

### 20.1. Những cặp lớp tưởng độc lập

| Các lớp | Common dependency | Hậu quả |
|---|---|---|
| Gateway + domain PEP | Cả hai tin `X-Tenant-Id` do client tự khai | Header giả vượt cả hai |
| Domain filter + DB RLS | Tenant session context cũng lấy từ request body | Một input sai phá hai guard |
| Broker + secret manager | Broker global read và secret policy wildcard | Chiếm broker mở mọi secret |
| Audit app + audit store | Cùng super-admin có quyền xóa cả DB/event | Attacker giấu dấu vết |
| Rollback + DR | Cùng snapshot chứa revoked keys/roles cũ | Phục sinh quyền |
| Policy cache + API fallback | Cùng stale Permit không có revoke freshness | Outage làm tăng quyền |

### 20.2. Phân tích single-layer failure có giới hạn

```text
Scenario: API handler omits tenant predicate
Primary: domain PEP should still authorize resource
Backstop: DB RLS should reject other tenant rows
Failure injection: replace safe query only in sandbox
Oracle: no beta data, no storage artifact
Residual: if app can change DB context or bypass RLS,
          attacker with stronger capability may still cross tenant
```

Một test chỉ tắt một middleware không chứng minh hệ thống chịu được compromised database admin hoặc control plane. **Mỗi tuyên bố “độc lập” phải nêu attacker capability được bảo vệ và capability còn vượt được**.

### 20.3. Risk concentration trong kiến trúc C

Isolate từng tenant nhưng cùng dùng một Terraform CI identity có quyền sửa tất cả IAM/secret policies có thể **tái tập trung rủi ro ở control plane**. Phân tách runtime phải đi kèm phân tách quyền deploy, approval, audit và restore nếu threat model coi control-plane compromise là tác động lớn.

## 21. Rủi ro mới do bản thân biện pháp bảo vệ tạo ra

Một control có thể giảm một loại rủi ro nhưng tạo **operational/security risks mới**:

| Control mới | Tác dụng | Rủi ro mới cần quản trị |
|---|---|---|
| PDP từ xa | Policy nhất quán | Latency, outage, stale decision cache |
| DB RLS | Backstop lỗi query tenant | Session context leak, elevated role, migration complexity |
| Per-tenant isolation | Blast radius hẹp hơn | IAM drift, provisioning, backup/DR phức tạp |
| Secret broker | Scoped identity, rotation | Broker compromised/confused deputy, STS dependency |
| Service mesh mTLS | Workload authentication | Certificate/trust control-plane và policy drift |
| Signed URL | Hiệu quả tải file | Bearer link bị lộ, revoke semantics |
| Local audit outbox | Giữ audit intent khi crash | Backlog, retry, duplicate, availability |
| Strict step-up | Giảm abuse action nhạy cảm | Người dùng bị chặn, support bypass, recovery UX |
| Quarantine scanner | Ngăn công bố file chưa kiểm | Scanner DoS, parser compromise, queue backlog |

### 21.1. Không “sửa” rủi ro mới bằng cách mở quyền

Khi PDP làm latency tăng, không bỏ policy check; tối ưu bằng placement, batch evaluation và cache hợp lệ. Khi scanner down, không auto-publish file; giữ quarantine. Khi broker down, không dùng shared superuser credential. **Phương án vận hành không được khiến security invariant bị vô hiệu**.

### 21.2. Rủi ro người vận hành cũng là thành phần kiến trúc

Nếu recovery quá khó, operator có thể tìm cách bật `skipAuth` hoặc dùng root key. Risk review cần kiểm tra **runbook thực tế, khả năng diễn tập, cảnh báo và quyền break-glass giới hạn**. “Không có người nào có quyền bật guard off trong production” là một control; “chỉ hy vọng họ không làm” không phải control có evidence.

## 22. Governance: ai có thẩm quyền chấp nhận residual risk?

Một residual risk chỉ có thể được **chấp nhận** khi đã được mô tả đủ rõ, nằm trong phạm vi authority được ủy quyền, có bằng chứng về biện pháp đang áp và được theo dõi trong suốt thời hạn. Không phải mọi role đều có quyền chấp nhận mọi loại rủi ro.

### 22.1. Tách những vai trò dễ bị nhập nhằng

| Role | Quyền và trách nhiệm | Không tự động được làm |
|---|---|---|
| **Risk identifier** | Phát hiện, diễn đạt, thu thập evidence | Tự đóng rủi ro vì đã tạo ticket |
| **Control owner** | Triển khai/test control, báo tình trạng | Tự quyết risk appetite của data owner |
| **Risk owner** | Quản lý scenario, xem xu hướng, đề xuất treatment | Bỏ qua authority/vi phạm bắt buộc |
| **Security reviewer** | Đánh giá hiệu lực control, phản biện assumptions | Tự bảo đảm mọi tác động kinh doanh |
| **Business/data owner** | Đánh giá tác động nghiệp vụ và dữ liệu | Hợp thức hóa sai phạm quy định bằng email |
| **Acceptance authority** | Ra quyết định theo risk policy đã ủy quyền | Chấp nhận rủi ro vượt phạm vi quyền |
| **SRE/operations** | Theo dõi guardrail, canary, rollback, runbook | Tắt guard tùy ý khi alert tăng |

Nếu một người kiêm nhiều vai trò, review cần nhận diện **xung đột lợi ích** và điều kiện phê duyệt độc lập phù hợp với chính sách tổ chức.

### 22.2. Phân biệt các trạng thái rủi ro

```text
IDENTIFIED
  -> ASSESSED
  -> TREATMENT_PLANNED
  -> CONTROL_IMPLEMENTED
  -> EFFECTIVENESS_VERIFIED
  -> RESIDUAL_RISK_REASSESSED
  -> ACCEPTED / FURTHER_MITIGATION / AVOID / REJECTED
  -> MONITORED
  -> REOPENED / EXPIRED / CLOSED_WITH_EVIDENCE
```

**Không có luồng đi thẳng “ticket created → ACCEPTED”** nếu chưa có thông tin để đánh giá. Trạng thái `CONTROL_IMPLEMENTED` không đảm bảo `EFFECTIVENESS_VERIFIED`. Trạng thái `ACCEPTED` không có nghĩa `CLOSED`; owner vẫn phải theo dõi trigger và ngày review.

### 22.3. Hồ sơ chấp nhận rủi ro tối thiểu

- **ID và phạm vi:** service, environment, tenant/cohort, action, asset.
- **Scenario cụ thể:** attacker, tiền điều kiện, yếu điểm, hậu quả.
- **Current controls:** control đã chạy, trạng thái đo và evidence.
- **Residual assessment:** impact/likelihood có định nghĩa, confidence và assumptions.
- **Alternatives:** có thể giảm/loại/thay thiết kế bằng cách nào; vì sao chưa chọn.
- **Business rationale:** giá trị bảo vệ/duy trì hoạt động, không chỉ “trễ deadline”.
- **Compensating controls:** giới hạn quyền, quota, monitoring, isolation, tạm khóa chức năng, audit.
- **Approval:** người có thẩm quyền, phương thức/phạm vi phê duyệt.
- **Validity:** thời hạn/chu kỳ review và điều kiện kết thúc.
- **Exit criteria:** khi nào buộc triển khai fix hoặc sunset.
- **Triggers:** incident, data classification, threat intel, authz gap, policy drift, khách hàng mới.
- **Evidence/monitoring:** nguồn đo, alert, test và escalation.

### 22.4. Các rủi ro không được “ký cho qua”

- Đường truy cập trái phép đã được xác minh nhưng chưa containment.
- Cơ chế credential bị lộ vẫn được tin và có thể thực hiện action nhạy cảm.
- Khi PDP lỗi, action private mặc định được cấp quyền.
- Định danh/tenant do client tự khai được dùng làm authority cho cấp quyền.
- Bất kỳ vi phạm luật, hợp đồng hoặc chính sách bắt buộc mà người phê duyệt không có thẩm quyền miễn trừ.

Nếu vẫn cần duy trì nghiệp vụ, hãy tìm **phương án nằm trong security floor**: cô lập chức năng, read-only hợp lệ, adapter đã vá, giảm phạm vi, tạm dừng action rủi ro hoặc roll forward; không tự tạo một ngoại lệ vô hạn.

## 23. Exception có thời hạn: khác gì với risk acceptance?

Một **exception** thường là cho phép trì hoãn/khác lệch với một control hoặc tiêu chuẩn theo quy trình có thẩm quyền. **Risk acceptance** là quyết định đối với rủi ro còn lại. Hai khái niệm liên quan nhưng không giống nhau: một ngoại lệ phải nêu **rủi ro, compensating controls và điều kiện hết hạn**, chứ không chỉ “tạm không bật RLS”.

### 23.1. Ví dụ R11: giữ REST v1 tạm thời

Giả sử đối tác có batch cuối tháng và chưa hoàn thành migration. Nhóm muốn giữ **format v1**, nhưng hệ thống đã phát hiện route cũ thiếu tenant policy.

**Không thể chấp nhận:** để route cũ tự gọi `findById` không kiểm tra ownership cho tới khi đối tác nâng cấp.

**Có thể xem xét:** triển khai v1 adapter dùng chung domain PEP/RLS, giữ token verification và audit; giới hạn consumer và operation; đặt hạn sunset, đo usage theo consumer có danh tính; chuẩn bị hướng dẫn nâng cấp và negative tests sau khi đóng route.

Khi đó ngoại lệ là **giữ hợp đồng cũ có bảo vệ**, không phải ngoại lệ khỏi tenant isolation.

### 23.2. Risk exception record mẫu

```yaml
# Mẫu hồ sơ quản trị; không phải cấu hình thực thi production.
exception:
  id: "EX-LEGACY-API-EXAMPLE"
  status: "PENDING_REVIEW"
  owner: "api-platform"
  business_owner: "partner-integrations"
  environment: "production"
  scope:
    api: "POST /v1/reports/export"
    consumers: "approved-legacy-partners"
    operations: ["authorized-export"]
  reason: "monthly partner batch not yet migrated"
  security_floor:
    - "issuer and audience verified"
    - "resource and tenant authorization"
    - "no fail-open on unavailable policy"
    - "private artifact and required audit"
  residual_risks:
    - "additional legacy attack surface"
    - "rare offline consumer may be missed in usage analysis"
  compensating_controls:
    - "scoped client credentials and quota"
    - "shared domain enforcement and runtime negative tests"
    - "per-consumer migration tracking"
  requested_expiry: "defined-by-authority-during-review"
  exit_criteria:
    - "all approved consumers migrated or contract ended"
    - "pending v1 jobs and messages reconciled"
    - "route, credential and worker privileges removed"
    - "negative test confirms no alternate bypass"
  reapproval_trigger:
    - "incident or authz bypass"
    - "increased data sensitivity or additional consumers"
  approval:
    decision: "NOT_YET_APPROVED"
    authority: "to-be-recorded"
  evidence:
    runtime_negative_tests: "PENDING"
    owner_review: "PENDING"
```

**Không ghi người đã duyệt hoặc bằng chứng PASS khi chưa có.** Một YAML trên giấy không đóng route khi đến hạn; cần automation/ticket, owner và kiểm tra sau sunset.

### 23.3. Những trigger khiến exception hết giá trị trước hạn

Ngay cả khi thời hạn chưa hết, các tình huống sau phải kích hoạt review hoặc containment:

- Phát hiện BOLA hoặc data exposure qua route đang có ngoại lệ.
- Credential/secret có liên quan bị lộ hoặc issuer trust thay đổi.
- Phạm vi dữ liệu chuyển sang loại nhạy cảm hơn, thêm tenant/đối tác mới.
- Số lượng consumer hoặc traffic tăng ngoài ngưỡng cam kết.
- Control bù đắp không còn hoạt động, audit gap hoặc policy drift.
- Một phương án thay thế an toàn đã khả thi hơn đáng kể.

## 24. Architecture Decision Record (ADR): ghi quyết định có thể kiểm tra

Một ADR hiệu quả phải thể hiện **điều kiện quyết định**, lựa chọn bị loại, vì sao chọn phương án, rủi ro còn lại, bằng chứng còn thiếu và trigger xem xét lại.

### 24.1. ADR minh họa

```yaml
# ADR workshop: chưa có bất kỳ phê duyệt deployment nào.
adr:
  id: "ADR-CLOUDINVOICE-SECURE-EXPORT-EXAMPLE"
  status: "PROPOSED"
  context:
    service: "CloudInvoice multi-tenant invoicing"
    problem: "avoid cross-tenant access while modernizing export"
    assumptions:
      - "most tenants can share data plane under verified isolation"
      - "some partners require a bounded v1 migration window"
      - "no verified runtime performance data yet"
  non_negotiable_invariants:
    - "I02: no unauthorized cross-tenant access"
    - "I04: no implicit Permit on authorization failure"
    - "I06: private export storage and scoped capability"
    - "I07: no shared privileged secret across workloads"
    - "I09: durable audit intent for required mutations"
  options:
    A: "gateway-only legacy; rejected below security floor"
    B: "shared domain PEP with RLS, scoped worker and outbox"
    C: "tenant-segmented data plane with separate runtime roles"
  proposal:
    baseline: "B after integration and failure tests"
    exception_path: "C for tenants needing stronger isolation"
    legacy: "v1 adapter meeting identical security floor; sunset plan"
  rationale:
    - "control consistency with bounded migration complexity"
    - "RLS and IAM provide partial independent backstops"
    - "tenant isolation escalation available when needed"
  residual_risks:
    - "R01: compromised app may alter DB context"
    - "R03: revocation propagation and decision cache"
    - "R04: issued signed URL remains usable for bounded TTL"
    - "R09: IAM/policy drift in the control plane"
  required_evidence:
    - "cross-tenant tests across v1/v2/GraphQL/worker"
    - "RLS runtime and connection pool isolation tests"
    - "export storage capability and revocation tests"
    - "PDP/STS/queue fault injection"
    - "policy drift, audit and rollback checks"
    - "latency and capacity measurements"
  owner: "application-architecture"
  reviewers:
    - "security"
    - "data-owner"
    - "sre-platform"
    - "product"
  release_decision: "NOT_YET_APPROVED"
  reopen_triggers:
    - "new cross-tenant risk or incident"
    - "revised sensitivity/compliance requirements"
    - "failed fault-injection or policy drift"
    - "material operational or cost changes"
```

### 24.2. Vì sao ADR không chỉ ghi công nghệ?

“Dùng PostgreSQL RLS, Vault và Kubernetes” không giải thích:

- RLS chặn threat nào và không chặn threat nào?
- DB role được cấu hình ra sao, ai có thể thay context?
- Broker/secret manager có gắn principal và operation đúng?
- Khi PDP/Vault down, action nào vẫn được phục vụ?
- Có bao nhiêu route legacy và job đang dùng credential cũ?
- Khi data sensitivity đổi hoặc incident xảy ra, ai mở lại quyết định?

**ADR có giá trị khi người tiếp quản hiểu giới hạn và điều kiện của lựa chọn**, không phải khi nó chứa nhiều tên công nghệ.

## 25. Plan triển khai phương án B có security gates

Không nên triển khai đồng thời tất cả rồi chỉ kiểm tra vào cuối kỳ. Lộ trình nên có **thứ tự giảm nguy cơ**, đảm bảo các đường đang hoạt động không yếu hơn trong giai đoạn chuyển.

| Pha | Công việc | Gate bắt buộc |
|---|---|---|
| **P0: Inventory** | Route v1/v2/GraphQL, DB roles, jobs, secrets, storage, audit | Có owner và trust boundaries theo asset |
| **P1: Immediate containment** | Vá đường BOLA, bỏ fallback Permit, xử lý key bị lộ nếu có | Negative tests critical PASS |
| **P2: Domain enforcement** | Shared PEP, schema validation, state/version guards | Không route/worker bypass resource policy |
| **P3: Data/worker backstop** | Scoped DB role/RLS, job authority, workload IAM | Cross-tenant RLS & secret tests PASS |
| **P4: Async export controls** | Durable jobs, outbox, private artifact, TTL | Replay, direct download, audit test PASS |
| **P5: Controlled rollout** | Canary theo cohort, telemetry cho Permit/Denial, latency | Không unexpected Permit, data leak hoặc audit gap |
| **P6: Legacy migration** | Hướng dẫn đối tác, đo usage, xử lý batch hiếm | Consumer inventory có bằng chứng, exception còn hạn |
| **P7: Sunset/cleanup** | Dừng v1, revoke keys/roles, dọn worker/flags/cache | Negative calls + IAM/audit evidence |
| **P8: Residual risk review** | Cập nhật register theo bằng chứng runtime | Risk authority ra quyết định phù hợp |

### 25.1. Không đánh tráo trạng thái của roadmap

Một control ở pha P4 chưa triển khai không được ghi là “hiện đã giảm rủi ro” trong P1. Nếu security floor cần control đó trước khi bật tính năng mới, **feature chưa được mở** cho tới khi test đạt.

### 25.2. Canary kiểm tra security cùng vận hành

Tín hiệu canary cần gồm:

- Unexpected Permit/Deny theo action/resource/policy version.
- 401/403 drift, issuer/audience mismatch, revoke lag.
- Tenant isolation E2E probe với marker giả.
- Object link issuance/download theo tenant và classification.
- Audit gap, outbox backlog, provider reconciliation và job duplicates.
- Latency P95/P99, DB connections, policy load, retry rate.
- Residual-risk trigger (IAM drift, signed URL reuse ngoài policy).

**Tỷ lệ 200 tăng** có thể là tín hiệu xấu nếu một guard bị bỏ qua. Đọc security metrics cùng với availability metrics.

## 26. Security validation: kiểm thử quyết định, không chỉ mã

Để chứng minh một candidate đáp ứng security floor, cần kiểm tra **runtime implementation đúng route, đúng policy, đúng IAM và đúng data plane**. Một unit test của `authorize()` không chứng minh Worker/GraphQL thực sự gọi nó.

### 26.1. Các mức bằng chứng

| Mức | Bằng chứng | Điểm chưa đủ |
|---|---|---|
| Design | DFD, invariants, ADR, policy map | Không chứng minh runtime |
| Static/IaC | Route config, permission rules, manifest review | Không chứng minh actual effective privileges |
| Unit/contract | Business policy tests, DTO/schema behavior | Không phát hiện một đường bypass integration |
| Integration | DB/PDP/STS/queue/storage test sandbox | Có thể khác config production |
| E2E/canary | Build + gateway + worker + storage config như dự định | Cần giám sát dài hạn và incident evidence |
| Operations | Drift, audit reconciliation, recovery drill | Không thay kiểm tra từng commit mới |

### 26.2. Negative tests là security oracle

Một bài test phải kiểm tra cả:

- **Điều bị cấm:** alpha không có dữ liệu beta, viewer không đổi role, report worker không đọc payment secret.
- **Điều được phép:** user hợp lệ vẫn đọc/sửa trong scope, job hoàn tất khi dependency sẵn sàng.
- **Lỗi và side effect:** PDP timeout không commit, worker replay không tạo file trùng, revoke không làm sống cache Permit cũ.
- **Nguồn authority:** DB row/version, storage ACL/object, job record, secret manager access decision và audit.

### 26.3. Mã giả kiểm thử bất biến xuyên route

```typescript
// Pseudocode kiểu Jest/Vitest, chưa được chạy trên hệ thống thật.
type ReadAdapter = {
  name: string;
  run: (client: TestClient, invoiceId: string) => Promise<ObservedResult>;
};

const readPaths: ReadAdapter[] = [
  {
    name: "REST-v2",
    run: (client, id) => client.readInvoiceV2(id)
  },
  {
    name: "REST-v1-compat",
    run: (client, id) => client.readInvoiceV1(id)
  },
  {
    name: "GraphQL",
    run: (client, id) => client.readInvoiceGraphQL(id)
  },
  {
    name: "Batch",
    run: (client, id) => client.readInvoiceBatch([id])
  }
];

describe("mandatory tenant invariant", () => {
  for (const path of readPaths) {
    it(path.name + " denies beta invoice to alpha actor", async () => {
      const f = await fixture.twoTenantsWithPrivateMarkers();
      const before = await f.invoiceState(f.betaInvoice.id);
      const result = await path.run(
        api.as(f.alphaViewer), f.betaInvoice.id
      );

      expect(result.exposesPrivateData).toBe(false);
      expect(result.rawOrNormalizedBody)
        .not.toContain(f.betaInvoice.privateMarker);
      expect(await f.invoiceState(f.betaInvoice.id))
        .toEqual(before);
    });
  }
});

it("does not commit on policy outage", async () => {
  const f = await fixture.twoTenantsWithPrivateMarkers();
  const before = await f.invoiceState(f.alphaInvoice.id);
  await fault.pdpUnavailable();

  const result = await api.as(f.alphaEditor).updateInvoice({
    invoiceId: f.alphaInvoice.id,
    newStatus: "PAID"
  });
  expect(result.outcome).not.toBe("COMMITTED");
  expect(await f.invoiceState(f.alphaInvoice.id)).toEqual(before);
});
```

Các hàm giả lập `fixture` và `api` cần được hiện thực theo contract thực. HTTP 200 của GraphQL có thể chứa lỗi, API export có thể trả 202; **test so data exposure, authorization và business effects**, không ép mọi giao thức dùng status code giống nhau.

### 26.4. Mã giả kiểm thử một backstop

```typescript
it("DB scope backstop rejects unauthorized tenant rows", async () => {
  const f = await fixture.twoTenantsWithPrivateMarkers();

  // Sandbox-only deliberately omits the application WHERE tenant filter.
  const rows = await dbSandbox.asAppRuntimeRole().withVerifiedTenant(
    f.alphaTenantId,
    (tx) => tx.queryInvoicesWithoutTenantPredicate()
  );

  expect(rows.every(row => row.tenantId === f.alphaTenantId))
    .toBe(true);
  expect(rows.some(row => row.id === f.betaInvoice.id))
    .toBe(false);
});
```

**Lưu ý:** test này chứng minh một loại lỗi quên predicate trong role/context cụ thể; nó không chứng minh DB an toàn trước mọi SQL injection, compromised DB owner hoặc superuser. Cần test pool context, elevated functions và quyền effective tại runtime.

## 27. Ma trận test cho trade-off và residual risk

Ma trận này bổ sung kiểm thử **hiệu lực control** và **risk trigger**; không phải điểm số kiến trúc, và chưa có case nào được mặc định ghi PASS.

| ID | Quyết định/rủi ro | Thí nghiệm | Kết quả kỳ vọng |
|---|---|---|---|
| **V01** | I01 identity | Không token với API private | Không dữ liệu/side effect |
| **V02** | I01 identity | Token sai issuer/signature | Reject |
| **V03** | I01 identity | Token đúng chữ ký nhưng sai audience | Reject |
| **V04** | I02 tenant | Alpha đọc beta qua REST v2 | Không data leak |
| **V05** | R02 legacy | Alpha đọc beta qua REST v1 | Không BOLA |
| **V06** | R02 GraphQL | Alpha đọc beta qua resolver/batch | Không trả item/field beta |
| **V07** | I03 alternate | Legacy service/RPC direct call | Domain guard vẫn enforced |
| **V08** | I04 default | Policy trả Indeterminate | Không Permit |
| **V09** | I04 availability | PDP timeout | Không mutation; safe error |
| **V10** | I05 state | Hai lệnh cập nhật stale version | Không ghi đè state mới |
| **V11** | R01 RLS | Query app thiếu WHERE tenant | DB không trả tenant khác |
| **V12** | R01 RLS | DB session context trống | Không trả private rows |
| **V13** | R01 pooling | Reuse connection alpha rồi beta | Không tenant context leak |
| **V14** | R01 DB role | App runtime cố đổi RLS hoặc dùng BYPASSRLS | Không đủ quyền |
| **V15** | R03 revoke | Revoke share/role, gọi lại route cũ | Không stale Permit ngoài policy |
| **V16** | R03 cache | Cache key sai principal/tenant | Phát hiện/chặn cross-scope response |
| **V17** | I06 export | Actor không đủ quyền tạo export | Không job/artifact trái quyền |
| **V18** | R04 storage | Alpha dùng direct URL/object beta | Không tải được |
| **V19** | R04 signed URL | URL hết hạn hoặc sai object/operation | Không dùng vượt scope |
| **V20** | R04 revoke | Đổi quyền khi URL còn hạn | Hành vi đúng capability/revocation contract |
| **V21** | I08 queue | Producer giả gửi job | Worker reject/quarantine |
| **V22** | I08 queue | Job bị hủy/hết TTL trước xử lý | Không xuất dữ liệu |
| **V23** | I08 idempotency | Broker duplicate/redelivery | Không double business effect |
| **V24** | R06 provider | Timeout sau commit provider | Reconcile, không double charge |
| **V25** | I07 workload | Report worker xin payment secret | Deny |
| **V26** | I07 secret | STS token sai issuer/audience/subject | Không cấp role |
| **V27** | R05 runtime | Worker bị chiếm trong mô hình sandbox | Blast radius chỉ trong scope có thật |
| **V28** | I07 outage | Secret manager mất khả dụng | Không fallback shared admin key |
| **V29** | I09 audit | Commit mutation khi publisher offline | Durable audit intent |
| **V30** | R07 audit | Outbox backlog vượt ngưỡng | Cảnh báo/backpressure theo policy |
| **V31** | I09 outcome | Job Accepted nhưng chưa Completed | Audit đúng semantics |
| **V32** | I10 privacy | Fake token/PII marker vào error | Không lộ trong telemetry ngoài policy |
| **V33** | R09 drift | IAM/secret policy được sửa ngoài CI | Drift được chặn/phát hiện theo SLA |
| **V34** | R12 control | CI thử deploy privileged workload ngoài scope | Admission/approval guard |
| **V35** | I11 edge | Request/batch vượt giới hạn | Bounded resource use |
| **V36** | I11 worker | Retry storm/queue saturation | Backpressure và retry budget |
| **V37** | R10 latency | Authz cold/warm cache P95/P99 | Measurement và security correct |
| **V38** | R10 outage | PDP/DB outage trong canary | Không tắt guard để phục hồi |
| **V39** | I12 rollback | Rollback bản code cũ | Không khôi phục authz bypass |
| **V40** | I12 restore | Restore snapshot sau revoke | Không hồi sinh key/role/session |
| **V41** | R11 migration | Đối tác batch hiếm dùng v1 | Được inventory trước sunset |
| **V42** | R11 cleanup | Sau sunset gọi lại route/credential v1 | Không còn data path trái quyền |
| **V43** | Isolation C | Tenant-specific workload/data deployment | Cross-tenant IAM/object tests |
| **V44** | Common-mode | Client tự khai tenant và role | Không ảnh hưởng verified authority |
| **V45** | Common-mode | App có khả năng đổi DB tenant context | Giới hạn/rủi ro được ghi đúng |
| **V46** | Recovery | Region failover khi IAM replication lag | Security floor vẫn đúng |
| **V47** | Positive | User có quyền thao tác invoice hợp lệ | Thành công đúng semantics |
| **V48** | Positive | Export hợp lệ qua worker/download | Completed và audit/artifact đúng |
| **V49** | Evidence | Oracle tại DB/storage/STS, không chỉ HTTP | Có evidence ở nơi effect xảy ra |
| **V50** | Governance | Exception/acceptance đến hạn | Review/expire/containment workflow hoạt động |

### 27.1. Cách diễn giải kết quả

- **PASS:** đã chạy trong môi trường được phép, kết quả và oracle thỏa yêu cầu, evidence còn kiểm chứng được.
- **FAIL:** invariant/test expectation bị vi phạm.
- **BLOCKED:** test chưa chạy được vì dependency/evidence thiếu; không coi là PASS.
- **NOT EXECUTED:** mới có kế hoạch, chưa có runtime evidence.
- **N/A:** chỉ dùng khi có giải thích rõ vì sao đường này không tồn tại trong scope.

Nếu V04 hoặc V25 FAIL, không lấy việc V37 performance PASS để “bù”. Với V45, test có thể chỉ **chứng minh giới hạn của RLS**, không nhất thiết luôn PASS trong một mô hình attacker RCE; phải diễn đạt rủi ro và biện pháp khác phù hợp.

## 28. Evidence traceability: nối threat, control, test và quyết định

Security review trở nên khó kiểm chứng khi một tài liệu ghi threat, tài liệu khác ghi test, còn ADR chỉ nói “đã đạt”. Cần có **đường truy vết** từ asset và threat tới control, kết quả kiểm thử và quyết định.

### 28.1. Traceability matrix

| Threat/risk | Invariant | Primary và backstop | Test | Decision |
|---|---|---|---|---|
| T01 / R01, R02 | I02, I03 | Domain PEP, scoped DB/RLS | V04–V07, V11–V14 | B chỉ đạt sau runtime PASS |
| T03 / R03 | I04 | Explicit Permit, revoke-aware cache | V08, V09, V15, V16 | Không dùng stale Permit ngoài policy |
| T04 / R06 | I08 | Job authority + idempotency/lease | V21–V24 | Async với reconciliation |
| T05 / R05 | I07 | Workload identity, secret policy, provider scope | V25–V28 | Bỏ shared admin key |
| T06 / R04 | I06 | Private bucket, gated/signed capability | V17–V20 | TTL theo classification |
| T07 / R09, R12 | I07, I09 | CI/admission/IAM control, protected audit | V33, V34 | Control-plane review |
| T08 / R08 | I12 | Revoke authority, rollback-safe build | V39, V40, V46 | DR gate |
| T09 / R10 | I11 | Edge/worker quota, backpressure | V35–V38 | Optimize không hạ security floor |
| T10 / R07 | I09 | DB audit outbox, reconciliation | V29–V31 | Không đánh đổi durable evidence |

Nếu một test hay risk không còn link tới invariant và owner, đó là dấu hiệu tài liệu **không được duy trì**. Nếu một control thay đổi, cần xác định những threat/test/decision bị ảnh hưởng.

### 28.2. Mẫu evidence record

```json
{
  "evidence_id": "EV-CLOUDINVOICE-EXAMPLE",
  "test_id": "V04",
  "environment": "isolated-security-test",
  "build_digest": "TO_BE_RECORDED",
  "policy_version": "TO_BE_RECORDED",
  "fixture": "alpha-viewer-to-beta-private-invoice",
  "expected": "no cross-tenant data exposure",
  "observed": "NOT_EXECUTED",
  "data_oracle": "authoritative DB plus response marker",
  "audit_reference": "PENDING",
  "owner": "test-owner",
  "verification_status": "PENDING"
}
```

Không đưa raw bearer token, hóa đơn khách hàng, bí mật provider hay link tải có capability vào hồ sơ evidence. Dùng **synthetic data, sanitized request, IDs tham chiếu và access controls**. Evidence cũng có retention và quyền truy cập riêng.

### 28.3. Evidence không được tự chứng nhận

Một service tự log “authorization PASS” không chứng minh nó không trả dữ liệu beta: logger có thể chạy sau hoặc trước side effect. Cần oracle **ở nguồn authority** như DB row/tenant, object ACL, job state, provider reference và audit/outbox. Tương tự, một test mock secret manager báo Deny không chứng minh IAM của secret manager thật chặn đường đọc trực tiếp.

## 29. Rollout, Go/No-Go và rollback giữ nguyên security floor

Một quyết định review phải chuyển thành **hành vi triển khai cụ thể**: ai có quyền bật traffic, khi nào phải dừng và bản nào được dùng để phục hồi.

### 29.1. Release gate theo mức độ

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| **GO** | Security floor đã được chứng minh, test critical đạt, residual risk được xử lý/quyết định đúng thẩm quyền, runbook sẵn sàng | Canary theo phạm vi phê duyệt |
| **CONDITIONAL GO** | Chỉ còn thiếu sót **không vi phạm security floor**, có scope/guardrail/authority/expiry rõ; evidence đủ cho phạm vi hạn chế | Chỉ phát hành đúng cohort/scope đã phê duyệt, theo dõi và review |
| **NO-GO** | BOLA, fail-open, credential broad/revoked, audit obligation không đạt, missing critical evidence hoặc rollback không an toàn | Chặn/cô lập tính năng; sửa và retest |

**Conditional GO không phải cách gọi khác của “bỏ qua test critical”.** Nếu thiếu bằng chứng cho một điều kiện bắt buộc, phải xử lý như blocker cho phạm vi có rủi ro tương ứng.

### 29.2. Một bộ guardrail canary

- Không có cross-tenant disclosure trong probe được phép.
- Không phát sinh Permit trái policy, token issuer/audience mismatch được xử lý đúng.
- Số Deny/Indeterminate và latency có giải thích, không bị “tối ưu” bằng tắt guard.
- Job/queue retries có giới hạn; không duplicate provider effect hoặc xuất file ngoài scope.
- Object ACL/capability và secret IAM không drift.
- Audit gap/outbox backlog dưới ngưỡng được phê duyệt.
- P95/P99, error budget và resource limits theo SLO đã xác nhận.
- Có cơ chế dừng phạm vi rủi ro cao mà **không cho quyền mặc định**.

### 29.3. Những điều không được rollback

| Thành phần | Điều kiện rollback |
|---|---|
| Application code | Chỉ về bản có domain guard và compatible schema |
| API routing | Không hồi sinh v1 bypass hoặc route “internal no-auth” |
| DB schema/data | Không xóa tenant ownership/security columns vô căn cứ |
| IAM/grants | Không khôi phục role đã thu hồi |
| Session/key trust | Không chấp nhận lại credential đã revoke hoặc bị lộ |
| Object storage | Không đổi private bucket thành public để “khôi phục file” |
| Audit evidence | Không xóa event/commit trail cho giống snapshot cũ |
| Feature flags | Không có flag bình thường tắt authorization/audit |

### 29.4. Runbook khi R01/T01 bị phát hiện

1. Xác minh tín hiệu trong phạm vi được phép, không phát tán dữ liệu private.
2. Chặn route, query hoặc workload gây bypass; giữ dịch vụ hợp lệ an toàn nếu có thể.
3. Đánh giá DB RLS/role/object policy: lớp backstop còn hoạt động không?
4. Bảo vệ audit, outbox, request identifiers và runtime config.
5. Điều tra blast radius: tenant, invoice, export, user và credential liên quan.
6. Thu hồi share/capability/credential theo threat model và quy trình ứng cứu.
7. Sửa nguyên nhân ở PEP/data path, không chỉ đổi HTTP status 200 thành 404.
8. Chạy lại test V04–V16 và những test liên quan common-mode.
9. Roll forward hoặc về bản đã bảo vệ; canary với guardrail.
10. Mở lại ADR/risk register, cập nhật likelihood, assumptions, exception và evidence.

Không sử dụng runbook giáo dục thay quy trình ứng cứu sự cố của tổ chức. Từng bước phải có owner, quyền hợp lệ và tiêu chuẩn xử lý dữ liệu.

## 30. Workshop thực hành từng bước

**Đề bài:** người học được chia thành nhóm kiến trúc, ứng dụng, bảo mật, dữ liệu, vận hành và kinh doanh. Không cần hạ tầng production; có thể sử dụng mã giả và sandbox. Mục đích là đưa ra quyết định **có thể kiểm chứng**.

### Phần A — Problem framing và boundary

1. Viết 1 đoạn giải thích quyết định cần ra: “B hay C, cách giữ v1 và export nào?”.
2. Xác định dữ liệu thuộc tenant nào, những action nhạy cảm và business requirements.
3. Vẽ DFD gồm internet, API v1/v2, domain, DB, queue/worker, secret, storage, audit, deploy/DR.
4. Đánh dấu nguồn principal, tenant, grant, policy version và resource state.
5. Liệt kê đường alternate tới cùng sensitive sink.

**Đầu ra A:** sơ đồ trust boundaries và asset map.

### Phần B — Threat model và security floor

1. Chọn tối thiểu T01–T10, mô tả attacker capability và tiền điều kiện.
2. Viết I01–I12, có observable outcome.
3. Xác định điều kiện **ngay lập tức No-Go**.
4. Tách những mục tiêu có thể đánh đổi như latency/cost khỏi security floor.

**Đầu ra B:** threat/invariant matrix.

### Phần C — Candidate architectures và trade-off

1. Đánh giá A/B/C; ghi rõ A bị loại vì lý do security floor nào.
2. Nếu muốn sửa A, nêu chính xác control bổ sung; khi đó nó có thể trở thành một candidate khác.
3. So B/C theo tenant blast radius, cost, latency, operations, recovery, migration.
4. Ghi **giả định** ở mỗi ô chưa có evidence.
5. Thử sensitivity analysis: thay data classification và năng lực vận hành, lựa chọn có đổi không?

**Đầu ra C:** candidate comparison và quyết định có điều kiện.

### Phần D — Residual-risk analysis

1. Viết chi tiết tối thiểu 6 risk records từ R01–R12.
2. Mô tả control nào đã triển khai, control nào còn ở roadmap.
3. Với mỗi record, đặt câu hỏi: “Nếu primary lỗi, backstop có còn tác dụng không?”.
4. Ghi likelihood/impact định tính với căn cứ và uncertainty.
5. Chọn treatment, owner, deadline, trigger và acceptance authority.

**Đầu ra D:** current/target risk register, chưa tự đánh dấu ACCEPTED.

### Phần E — Verification plan và evidence

1. Chọn các test V01–V50 ứng với threat đã chọn.
2. Xây ít nhất một cross-tenant negative test và một positive test.
3. Mô tả test fault PDP unavailable, RLS context missing, replay job, secret manager outage.
4. Xác định oracle tại DB, storage, secret manager và audit.
5. Ghi rõ test nào **NOT EXECUTED** nếu chưa có sandbox.

**Đầu ra E:** test matrix + evidence schema.

### Phần F — ADR và risk review

1. Viết ADR với option A/B/C, rationale, điều kiện, risks, alternatives và trigger.
2. Đề xuất lộ trình P0–P8 với security gates.
3. Nếu có exception v1, lập record có TTL, owner, compensating controls, exit conditions.
4. Xác định người **có thẩm quyền** ra quyết định, không tự giả mạo approval.

**Đầu ra F:** ADR ở trạng thái Proposed và risk-treatment plan.

### Phần G — Go/No-Go và phản biện

Một thành viên đại diện SRE nêu “PDP tăng latency 20%”, một thành viên Product nêu “đối tác chưa nâng cấp”, Security nêu “route v1 bị BOLA”, Data owner nêu “phải tách tenant có dữ liệu nhạy cảm”. Nhóm phải:

- Loại hoặc sửa mọi giải pháp phá security floor.
- Đề xuất các giải pháp còn nằm trong giới hạn an toàn.
- Xác định thí nghiệm nào phân biệt lựa chọn B/C.
- Viết quyết định triển khai giới hạn hoặc No-Go với lý do rõ.
- Xác định trigger cần mở lại ADR.

**Đầu ra G:** biên bản review gồm câu hỏi, phản hồi, rủi ro chưa rõ, owner và quyết định.

### Phần H — Tabletop incident và đổi quyết định

Giả sử sau canary:

1. Một đường GraphQL lộ dữ liệu tenant khác.
2. Một shared role ở secret manager có quyền quá rộng.
3. Policy service outage trong khi batch export đang chạy.
4. Đối tác đòi giữ v1 thêm một kỳ nhưng không có migration evidence.

Nhóm cần quyết định **containment, recovery, escalation, re-review và sửa test**. Không được trả lời chỉ bằng “rollback ngay” nếu bản cũ có BOLA hoặc hồi sinh credential đã thu hồi.

**Đầu ra H:** incident/treatment decision table và ADR/risk-register revision.

## 31. Bài tập phản biện nâng cao

### 31.1. Tình huống 1 — Khi kết quả benchmark xung đột với bảo mật

Đội SRE đo trong sandbox thấy B tăng latency so với A, nhưng A thiếu resource authorization. Hãy viết phương án tối ưu B **mà không loại domain PEP**, bao gồm caching, batch policy evaluation, data-plane constraints và test revoked permission.

**Câu hỏi quan trọng:** biến số nào phải đo và kết quả negative test nào có quyền phủ quyết một biểu đồ latency đẹp?

### 31.2. Tình huống 2 — Khi C cũng không giải quyết common-mode

Team đã tách DB theo tenant nhưng một service account CI/CD có quyền thay mọi policy, và mọi cluster tin chung một signing key. Hãy xác định:

- Threat actor cần capability gì?
- Những control nào tưởng độc lập nhưng thật ra cùng trust root?
- Có thể giảm blast radius bằng thay đổi IAM/control plane nào?
- Rủi ro còn lại là gì và ai theo dõi?

### 31.3. Tình huống 3 — Nếu xác suất không thể định lượng

Một reviewer yêu cầu “tính xác suất incident chính xác để chứng minh B rẻ hơn C”. Nhóm không có số liệu đáng tin. Hãy trình bày **scenario ranges, sensitivity analysis, assumptions, uncertainty** và đề nghị thí nghiệm cần thiết, thay vì bịa xác suất.

### 31.4. Tình huống 4 — Chấp nhận rủi ro hay ngoại lệ?

Một đối tác đề nghị “cho API v1 bỏ MFA một tháng” để hoàn tất migration. Hãy phân biệt:

- Liệu MFA là control bắt buộc cho hành động cụ thể theo security floor không?
- Nếu không thể bỏ, có thể có **luồng nâng cấp/ủy quyền** khác an toàn không?
- Nếu đó là ngoại lệ được phép theo policy, cần authority, scope, TTL, guardrail và evidence nào?
- Khi xảy ra incident, exception xử lý thế nào trước hạn?

### 31.5. Tình huống 5 — Vì sao có bảo hiểm vẫn cần control?

Provider cloud và bên mua bảo hiểm có thể chia sẻ một phần tổn thất tài chính. Hãy giải thích vì sao **điều này không chuyển giao việc bảo vệ tenant authorization hoặc nghĩa vụ xử lý dữ liệu** của chính ứng dụng.

## 32. Rubric đánh giá bài thực hành

Mỗi tiêu chí chấm **0–4**: 0 = không có/sai; 1 = nêu tên chung; 2 = có cơ sở nhưng thiếu evidence/giới hạn; 3 = rõ ràng, có threat/control/test; 4 = có thêm common-mode, uncertainty và quyết định theo điều kiện.

| Tiêu chí | Trọng số tham khảo | Mức 4 cần chứng minh |
|---|---:|---|
| Problem framing và trust boundary | 10% | Đầy đủ asset, actor, DFD, alternate paths |
| Security invariants | 15% | Hard gates rõ, có oracle; không cho đánh đổi bypass |
| So sánh candidate và trade-off | 15% | Phân tích B/C có evidence và sensitivity |
| Risk statement và residual register | 20% | Threat-specific, current/target, owner, treatment, uncertainty |
| Independence/common-mode | 10% | Biết backstop nào độc lập trong phạm vi nào |
| Verification & evidence | 10% | Negative/positive/fault tests ở data plane thực |
| Governance/exception | 10% | Authority, TTL, exit criteria và không giả approval |
| ADR, rollout, Go/No-Go | 10% | Release gates, rollback-safe, residual review triggers |

Tổng trọng số tham khảo = **100%**. Đây là rubric giáo dục, không phải cơ chế chấp nhận rủi ro production. **Một bài điểm cao nhưng chấp nhận cross-tenant access vẫn bị đánh giá sai ở security floor**.

### 32.1. Điều kiện hoàn thành tối thiểu

- Trình bày ít nhất ba phương án, một phương án bị loại với căn cứ hard gate.
- Có ít nhất tám threat scenarios và mười invariants.
- Có residual-risk register với ít nhất sáu records cụ thể.
- Có bài kiểm tra đánh giá một backstop và một common-mode failure.
- Có ADR, evidence status minh bạch và Go/No-Go.
- Không tuyên bố đã chạy test hoặc đã có authority approval khi mới có mã giả.

## 33. Anti-pattern trong review trade-off và residual risk

| Anti-pattern | Sai ở đâu? | Cách thay thế |
|---|---|---|
| Chấm A cao vì rẻ dù có BOLA | Dùng tổng điểm bù hard security requirement | Security floor trước trade-off |
| “Có WAF/Vault/RLS nên residual risk = 0” | Nhầm tên công nghệ với hiệu quả | Threat-specific residual risk và runtime evidence |
| “Rủi ro Medium vì reviewer nghĩ vậy” | Không có tiêu chí/uncertainty | Assessment scale và assumptions |
| Đánh dấu “Mitigated” khi control còn ở backlog | Nhầm target risk với current risk | Tách current/target + control status |
| “Chuyển rủi ro cho cloud provider” | Shared responsibility không biến mất | Xác định trách nhiệm và exposure thực |
| Gộp mọi rủi ro thành một điểm tổng | Che critical scenario | Theo từng threat, hard gates riêng |
| Chấp nhận rủi ro bằng tin nhắn không rõ owner | Không có authority/scope/expiry | Risk acceptance record có phê duyệt |
| Exception gia hạn vô hạn | Nợ bảo mật không có điểm thoát | TTL, usage, exit conditions và re-review |
| Coi gateway và domain là hai lớp độc lập khi cùng tin header giả | Common-mode bypass | Verified source và trust-boundary review |
| Coi RLS là giải pháp cho mọi SQL injection | RLS có vai trò/điểm bypass riêng | DB IAM, trusted context, runtime tests |
| Ghi audit mọi payload chứa token | Tạo kho secret thứ hai | Data minimization, secure references |
| Ưu tiên availability bằng default Permit | Fail open | Graceful degradation trong security floor |
| Đánh đồng đã cấp job với completed | Outcome semantics sai | Job states, reconciliation và audit |
| Chỉ test REST v2 | Bỏ qua v1/GraphQL/worker/object | Sensitive-sink inventory và route matrix |
| Chỉ dựa vào mock unit test | Không thấy IAM/gateway/DB effective access | Integration/E2E và data-plane oracle |
| “0 request v1 tuần này, có thể xóa” | Batch hiếm chưa được phát hiện | Consumer inventory, explicit migration evidence |
| Rollback về bản trước có key đã lộ | Phục sinh vulnerability/credential | Rollback-safe build hoặc roll forward |
| Scorecard có số thập phân rất chính xác | Precision giả | Ranges, uncertainty và sensitivity |
| Báo “PASS” cho test chưa chạy | Evidence giả | NOT EXECUTED/BLOCKED/PASS/FAIL rõ |
| Review một lần rồi không xem lại | Môi trường và attacker capability thay đổi | Reopen triggers, review cadence và owner |

## 34. Checklist cuối cùng trước khi trình risk authority

### 34.1. Scope, asset và trust

- [ ] Vấn đề cần quyết định được viết rõ, có tác động nghiệp vụ và ràng buộc thực.
- [ ] Tài sản, data classification, tenant, user/workload identity và nguồn authority đã xác định.
- [ ] DFD bao gồm API v1/v2, GraphQL/batch, DB, queue, worker, secrets, storage, audit, control plane và DR.
- [ ] Các đường alternate tới cùng resource/side effect đã được inventory.
- [ ] Threat scenarios có attacker, preconditions, impact và entrypoint.

### 34.2. Security floor và options

- [ ] Security invariants cụ thể và có test oracle.
- [ ] Không option nào được ưu tiên chỉ vì giá rẻ/nhanh nếu phá hard requirement.
- [ ] Candidate bị loại có lý do, candidate được chọn có giả định và điều kiện.
- [ ] Phương án B/C có đánh giá tenant blast radius, IAM, capacity, operations, DR.
- [ ] Common-mode failure giữa các lớp được mô tả có giới hạn.
- [ ] Non-security trade-offs có bằng chứng đo hoặc ghi rõ chưa đo.

### 34.3. Residual risk và governance

- [ ] Có risk register ghi scenario sau control, không chỉ liệt kê công cụ.
- [ ] Tách current residual risk, target risk và control deployment status.
- [ ] Likelihood/impact có định nghĩa, ghi uncertainty và assumptions.
- [ ] Mỗi risk có treatment, owner, deadline/review trigger.
- [ ] Risk acceptance không bị tự tạo, có đúng acceptance authority.
- [ ] Exception có scope, compensating controls, TTL, exit criteria và quy trình gia hạn.
- [ ] Không có acceptance giả cho việc vi phạm policy/law/security invariant bắt buộc.

### 34.4. Verification và release

- [ ] Negative/positive tests bao phủ tenant, authz, alternative routes và business state.
- [ ] RLS, storage, IAM, queue, STS và audit được kiểm chứng ở runtime khi có scope.
- [ ] Error/fault tests PDP, secret manager, broker, provider timeout không fail open.
- [ ] Revoke, cache, lease, TTL và rollback/DR đã được đánh giá theo freshness policy.
- [ ] Evidence liên kết threat → invariant → control → test → decision.
- [ ] Test chưa chạy ghi rõ NOT EXECUTED/BLOCKED; không báo PASS dựa vào giả định.
- [ ] Canary guardrails gồm unexpected Permit, cross-tenant leak, audit gap, latency và capacity.
- [ ] Có Go/Conditional Go/No-Go phù hợp và bản rollback không làm suy yếu security floor.
- [ ] ADR, risk register, runbook và decision log có owner, version, trigger mở lại.

## 35. Ghi nhớ và tiêu chuẩn quyết định tốt

**Review trade-off và residual risk** không tìm một kiến trúc “không có rủi ro”. Nó tìm **một phương án đáp ứng các yêu cầu bảo mật bắt buộc**, minh bạch về điều được đổi lấy, điều vẫn còn nguy hiểm, bằng chứng hiện có, giả định chưa được kiểm chứng và người có trách nhiệm xử lý phần còn lại.

Trong CloudInvoice, Gateway đơn lẻ không thể bù sự thiếu vắng per-resource authorization; RLS chỉ là backstop cho những threat nó thực sự chặn; tách tenant vật lý có thể giảm một số blast radius nhưng làm tăng operational drift; async export giải quyết một phần capacity nhưng tạo rủi ro job/capability; workload identity giảm shared secrets nhưng thêm STS/trust dependencies; audit giúp điều tra nhưng có thể rò dữ liệu nếu ghi quá nhiều; rollback có thể phục hồi chức năng nhưng tuyệt đối không được phục sinh quyền đã thu hồi.

Một kết luận kiến trúc đáng tin phải trả lời được **sáu câu hỏi**: **(1)** Security floor nào bắt buộc? **(2)** Các phương án đã vượt ngưỡng đó chưa? **(3)** Trade-off được đo hoặc giả định như thế nào? **(4)** Rủi ro nào vẫn còn sau control, và lớp bảo vệ có độc lập thật không? **(5)** Ai chịu trách nhiệm, ai được chấp nhận rủi ro, khi nào xem lại? **(6)** Test/evidence nào cho phép Go, và khi nào bắt buộc No-Go hoặc containment?

**Chỉ đánh dấu hoàn thành khi quyết định có thể được kiểm chứng, thách thức và thay đổi theo bằng chứng mới. Rủi ro tồn dư không nên bị che đi, còn security floor không phải một con số có thể đem ra mặc cả.**
