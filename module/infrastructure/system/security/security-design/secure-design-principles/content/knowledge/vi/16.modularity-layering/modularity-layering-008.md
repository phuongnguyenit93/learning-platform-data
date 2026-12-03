# Tách policy khỏi mechanism

> **Chương:** Modularity và layering  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Thiết kế hệ thống bảo mật theo các module và lớp có trách nhiệm rõ ràng, tách **policy (quy tắc quyết định điều gì được phép)** khỏi **mechanism (cách thực thi và bảo đảm quyết định đó)**. Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, ranh giới tin cậy và giảm bề mặt tấn công để đánh giá kiến trúc trước khi triển khai.

## 1. Khi thay một quy tắc nghiệp vụ lại phải sửa nhiều lớp hạ tầng

Một nền tảng SaaS quản lý tài liệu có hai yêu cầu:

- Người dùng được đọc tài liệu trong tenant của mình khi có quan hệ quyền phù hợp.
- Chỉ chủ sở hữu hoặc người được ủy quyền đặc biệt được chia sẻ tài liệu ra ngoài tenant.

Ở phiên bản đầu, gateway chứa một danh sách role, Document API kiểm tra `owner_id`, worker xuất dữ liệu dùng một hàm `isAdmin()` riêng, còn database chỉ lọc `tenant_id`. Khi sản phẩm bổ sung quyền chia sẻ tạm thời, nhóm phải chỉnh gateway, API, worker và một loạt tác vụ nền. Không có nơi nào mô tả **quy tắc đầy đủ**; mỗi nơi hiểu khác nhau và một đường đọc trực tiếp từ kho tệp vẫn có thể bỏ qua chúng.

Lỗi thiết kế cốt lõi không nhất thiết là thiếu kiểm tra bảo mật. Đó là **policy bị phân tán và trộn với mã thực thi**, khiến khó thay đổi, khó kiểm chứng và dễ sinh các quyết định mâu thuẫn. Một cơ chế kiểm tra token hoặc chặn câu lệnh SQL không nên tự quyết định người dùng nào được duyệt chia sẻ tài liệu trong mọi trường hợp.

Nguyên tắc **modularity và layering** giúp tách các trách nhiệm:

1. **Policy:** quy định điều kiện cho phép hoặc từ chối một hành động trong bối cảnh cụ thể.
2. **Decision:** đánh giá một yêu cầu theo policy và nguồn dữ kiện có thẩm quyền.
3. **Enforcement:** ngăn hoặc thực hiện hành động dựa trên quyết định hợp lệ.
4. **Mechanism nền tảng:** xác thực danh tính, giới hạn quyền OS/DB/storage, bảo vệ kênh, kiểm soát giao dịch, ghi audit và xử lý lỗi.

Mục tiêu không phải làm policy “chỉ nằm ở một máy chủ”, mà là **ngữ nghĩa của quy tắc đủ rõ, có chủ sở hữu và được thực thi nhất quán** ở các điểm có thể gây tác động.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt policy với mechanism, và phân biệt nguồn quyết định với điểm thực thi.
2. Thiết kế các lớp xác thực, lấy thuộc tính, đánh giá chính sách, thực thi và truy cập dữ liệu mà không trao quyền ngầm giữa chúng.
3. Mô hình hóa quyết định theo **subject–action–resource–context**, bao gồm phiên bản policy, dữ liệu nguồn và thời hạn hiệu lực.
4. Lựa chọn chính sách cục bộ hoặc tập trung theo độ trễ, tính nhất quán, khả dụng và phạm vi ảnh hưởng.
5. Xử lý lỗi `DENY/UNKNOWN/ERROR`, cache, thu hồi quyền, tác vụ bất đồng bộ và TOCTOU mà không tạo bypass.
6. Xây dựng kiểm thử policy, mechanism và tích hợp để chứng minh việc thay policy không vô tình mở rộng quyền hoặc đánh mất complete mediation.

## 2. Policy và mechanism: câu hỏi khác nhau, trách nhiệm khác nhau

**Policy** nêu điều kiện bảo mật và quyết định cần đạt. **Mechanism** là các năng lực, thành phần và thao tác thực thi để đáp ứng điều kiện đó.

| Bối cảnh | Policy — *được phép khi nào?* | Mechanism — *kiểm soát bằng cách nào?* |
|---|---|---|
| Đọc tài liệu | Chỉ người được cấp quyền `document.read` trên đúng tài liệu, trong ngữ cảnh hợp lệ | API PEP, PDP hoặc thư viện policy, truy vấn có điều kiện, DB role và storage ACL |
| Đăng nhập | Người dùng phải đáp ứng mức xác thực quy định cho thao tác | IdP, xác minh token/phiên, MFA, xác minh `issuer/audience/expiry` |
| Xuất dữ liệu | Chỉ người có quyền xuất tập tài liệu hợp lệ được tạo và tải kết quả | Quyền job, queue ACL, worker identity, kiểm tra khi chạy và khi tải |
| Truy cập khóa | Workload được phép chỉ sử dụng khóa phục vụ nhiệm vụ đã cấp | KMS IAM/key policy, workload identity, giới hạn scope và audit |
| Quản trị production | Hành động đổi policy nhạy cảm cần vai trò, điều kiện hoặc phê duyệt phù hợp | IAM, workflow phê duyệt, SoD, JIT, audit bất biến |
| Khi nguồn phân quyền lỗi | Chưa có quyết định hợp lệ thì không giải phóng dữ liệu bảo vệ | PEP mặc định từ chối, timeout, circuit breaker, cache hợp lệ theo chính sách |

Ví dụ câu “chỉ chủ sở hữu mới được xóa tài liệu chưa khóa” là **policy**. Việc dùng một truy vấn `DELETE` có ràng buộc ID, owner, trạng thái và phiên bản là một phần **mechanism thực thi**. Kiểm tra riêng tại API cũng có thể cần thiết để xét những điều kiện khác, như quyền ủy nhiệm hoặc thời gian.

### 2.1. Tách trách nhiệm không đồng nghĩa tách thành các microservice

Một ứng dụng nhỏ có thể đặt policy evaluator và PEP trong cùng process nhưng qua **interface rõ**. Một hệ thống lớn có thể dùng engine tập trung hoặc phân phối bundle policy cho mỗi service. Cả hai đều có thể thực hiện nguyên tắc này nếu quyết định và thực thi được mô tả, kiểm thử, quản lý phiên bản và không có đường bỏ qua.

Điều cần tránh là **policy bị gắn cứng với chi tiết truyền tải hoặc lưu trữ**: ví dụ một HTTP middleware tự suy quyền chỉ từ phương thức `GET`, một repository tự mặc định người có DB connection là admin, hoặc một worker coi topic nội bộ là đủ giấy phép xuất dữ liệu.

### 2.2. Những trường hợp “tách” chỉ có hình thức

- Viết `PolicyService.isAllowed()` nhưng mỗi endpoint vẫn tự hard-code thêm role trái nhau mà không có hợp đồng.
- Đưa mọi quyết định vào gateway dù gateway không biết metadata tài liệu hoặc tình trạng quyền hiện hành.
- Một PDP nói `DENY`, nhưng service có đường gọi DB trực tiếp vẫn trả dữ liệu.
- Tập trung policy ở một file nhưng bất kỳ worker nào có thể sửa file đó bằng credential runtime.
- Bỏ mọi quy tắc giới hạn ở DB/storage với lý do “đã có PDP”, trong khi đường export/backup vẫn tồn tại.

Tách policy khỏi mechanism chỉ tạo giá trị khi **có sự phân định thẩm quyền và giao diện** có thể kiểm chứng.

## 3. Bốn vai trò logic trong kiến trúc phân quyền

Một mô hình hữu ích có bốn vai trò chính:

| Vai trò | Trách nhiệm | Dữ liệu có thẩm quyền | Sai lầm điển hình |
|---|---|---|---|
| **Policy Administration Point (PAP)** | Tạo, xem xét, phát hành và thu hồi policy | Chính sách đã được phê duyệt, phiên bản và nguồn gốc thay đổi | Runtime service tự sửa policy để tăng quyền |
| **Policy Information Point (PIP)** | Cung cấp các thuộc tính cần cho đánh giá | Membership, tenant, sở hữu, nhãn phân loại, trạng thái đối tượng | Tin `tenantId` hoặc `isAdmin` do client tự gửi |
| **Policy Decision Point (PDP)** | Đánh giá yêu cầu theo policy và thuộc tính hợp lệ | Policy hiện hành, ngữ cảnh được xác minh | Chỉ kiểm tra role mà bỏ qua action/resource |
| **Policy Enforcement Point (PEP)** | Chặn hoặc thực thi thao tác trên tài sản | Kết quả quyết định đã kiểm tra nguồn/phạm vi/hiệu lực | Gọi PDP nhưng tạo side effect trước khi nhận quyết định |

Chức năng **xác thực danh tính (authentication)** cung cấp bằng chứng chủ thể; nó không thay thế việc quyết định **chủ thể có được làm hành động cụ thể hay không (authorization)**.

```mermaid
flowchart LR
    U["Caller + yêu cầu"] --> AUTH["Xác thực danh tính / workload"]
    AUTH --> PEP["PEP: chặn hành động thực tế"]
    PEP -->|"subject, action, resource, context"| PDP["PDP: đánh giá policy"]
    PIP["PIP: thuộc tính đáng tin"] --> PDP
    PAP["PAP: policy version được duyệt"] --> PDP
    PDP -->|"Decision có phạm vi"| PEP
    PEP -->|"VALID ALLOW"| EXEC["Cơ chế dữ liệu: DB / storage / service"]
    PEP -->|"DENY / UNKNOWN / ERROR"| STOP["Không thực hiện thao tác bảo vệ"]
    EXEC --> AUDIT["Audit tối thiểu cần thiết"]
```

Sơ đồ là **phân tách trách nhiệm**, không quy định số process, máy chủ hoặc lần gọi mạng. Một thư viện cục bộ có thể là PDP, một DB policy có thể thực thi một bất biến ở tầng dữ liệu, và nhiều PEP có thể cùng áp dụng một ngữ nghĩa policy.

### 3.1. Ai quyết định, ai có quyền thực thi?

Một ứng dụng đọc báo cáo của khách hàng có thể dùng:

- Gateway: xác thực credential của client và hạn lưu lượng.
- Report API: PEP theo `report.read` trên đúng bản báo cáo.
- Policy engine: PDP đánh giá quan hệ chủ thể–báo cáo.
- Trusted metadata source: cung cấp tenant, người sở hữu, nhãn và trạng thái.
- DB/storage: chỉ phục vụ dữ liệu trong phạm vi account và truy vấn được cấp.

Nếu người dùng biết object key và có đường tải trực tiếp qua storage, storage cần cơ chế bảo vệ riêng hoặc capability được cấp theo policy. Không thể gọi kiến trúc “đã tách lớp” nếu một đường thực tế vẫn đi vòng PEP.

## 4. Nguyên tắc thiết kế module: một interface, nhiều cách triển khai

Một thiết kế hữu ích tách **business operation**, **authorization port**, **policy evaluator** và **data adapter** theo một hợp đồng cụ thể.

```text
application/
  use_case/
    ReadDocument
    ShareDocument
    ExportReport
  ports/
    AuthorizeAction(subject, action, resource, context) -> Decision
    DocumentRepository
    AuditSink

security/
  policy/
    policy_rules
    policy_evaluator
    attribute_resolver
  enforcement/
    authorized_operation_guard
    decision_validation

adapters/
  web/
    route_handlers
  data/
    database_adapter
    storage_adapter
  transport/
    queue_consumer
```

Đây là bố cục **minh họa trách nhiệm**, không áp đặt tên folder hay framework. Dù tổ chức code theo hexagonal architecture, clean architecture hoặc module truyền thống, cần bảo đảm:

1. Use case định nghĩa **hành động nghiệp vụ** cần được bảo vệ.
2. Policy mô tả điều kiện được phép, không chứa SQL cụ thể hay logic parse HTTP token.
3. PEP kiểm tra quyết định cho đúng action/resource và **không trả kết quả** khi quyết định không hợp lệ.
4. Data adapter không tự xem một kết nối DB là giấy phép đọc mọi tài sản; có điều kiện và role phù hợp.
5. Mọi entry point tới cùng hành động được bảo vệ đều đi qua cơ chế thực thi tương ứng.

### 4.1. Interface tốt không trả một boolean trống ngữ cảnh

Hợp đồng `isAllowed(user): boolean` quá mơ hồ: được phép **làm gì**, trên **tài nguyên nào**, vào **thời điểm nào**? Kết quả có thể bị dùng nhầm giữa các hành động.

Một hợp đồng giàu ngữ nghĩa hơn:

```text
AuthorizationRequest:
  subject: verified user/workload/delegated actor
  action: explicit action, e.g. "document.share"
  resource: trusted resource identity + attributes
  context: verified tenant, operation state, time or other needed facts

Decision:
  outcome: ALLOW | DENY | UNKNOWN | ERROR
  policy_version: version identifier
  evaluated_subject_action_resource: binding information
  validity: expiry/invalidation conditions if reusable
  obligations: explicit steps needed for valid enforcement, if any
```

`obligations` chỉ có nghĩa khi policy và PEP thống nhất cách áp dụng. Chẳng hạn nếu `ALLOW` yêu cầu **ghi audit trước khi hoàn tất**, nhưng PEP bỏ qua điều kiện đó, quyết định không còn được thực thi đầy đủ. Với hệ thống không hỗ trợ obligations, hãy thể hiện kiểm soát bắt buộc bằng hợp đồng thao tác rõ thay vì thêm một trường sẽ bị bỏ qua.

## 5. Đừng để policy bị hard-code vào các route và repository

### 5.1. Ví dụ anti-pattern

```text
GET /documents/{id}:
    if request.claims.role == "editor":
        return db.findById(id)

POST /documents/{id}/share:
    if request.headers["X-Is-Admin"] == "true":
        return db.shareWithAnyone(id)

worker.exportDocument(job):
    if job.authorized == true:
        return storage.read(job.documentId)
```

Vấn đề không phải cú pháp mà là **ba nơi tự quyết định quyền dựa vào ba dữ kiện không tương đương**:

- `role=editor` không chứng minh quyền xem **tài liệu cụ thể** hoặc đúng tenant.
- `X-Is-Admin` nếu caller kiểm soát có thể bị giả mạo.
- `job.authorized` trong một message có thể bị sửa, phát lại hoặc trở nên lỗi thời.

Khi một quy tắc thay đổi, nhóm không thể biết các đường đã đồng nhất chưa, đặc biệt khi một số thao tác đi qua API khác hoặc không đi qua HTTP.

### 5.2. Tách ra một bất biến nghiệp vụ rõ ràng

Ví dụ:

```text
Policy document.share:
    allow when
      subject is VERIFIED
      AND subject has share permission for this document
      AND document belongs to allowed tenant context
      AND document is not locked against sharing
      AND recipient satisfies the sharing policy
    otherwise deny
```

Sau đó PEP ở `ShareDocument` thực thi kết quả cho đúng resource và recipient, bất kể lời gọi đi qua REST, gRPC hay một tác vụ hỗ trợ hợp lệ. Các lớp thấp hơn vẫn có thể kiểm soát quyền DB/storage để giới hạn hậu quả nếu một use case có bug.

**Không tách policy thành file rồi để caller tự quyết định có gọi hay không.** Hợp đồng thực thi phải được đặt tại ranh giới không thể dễ dàng đi vòng, hoặc các đường phụ phải có một PEP tương đương.

## 6. Tình huống xuyên suốt: thay đổi quy tắc chia sẻ tài liệu đa tenant

Một nền tảng quản lý tài liệu cần hỗ trợ:

- Thành viên có quyền `document.read` được xem nội dung đúng tài liệu.
- Chủ sở hữu hoặc người có quyền `document.share` được chia sẻ trong tenant.
- Chia sẻ **ra ngoài tenant** chỉ được phép nếu tài liệu không thuộc nhóm cấm chia sẻ, người nhận hợp lệ và đã có phê duyệt khi chính sách yêu cầu.
- Người có quyền quản trị tenant không tự được truy cập mọi tài liệu có giới hạn riêng.
- Khi quyền bị thu hồi hoặc tài liệu bị khóa, việc chia sẻ mới không được tiếp tục trái chính sách.

### 6.1. Luồng phân lớp

```mermaid
sequenceDiagram
    participant U as Client
    participant API as ShareDocument PEP
    participant ATTR as Trusted attributes
    participant PDP as PDP/policy
    participant DB as DB transaction
    participant AUD as Audit
    U->>API: Share document D to recipient R
    API->>API: Xác thực chủ thể và validate input
    API->>ATTR: Lấy owner, tenant, state, classification
    ATTR-->>API: Metadata đáng tin + version
    API->>PDP: subject, document.share, D, recipient/context
    PDP-->>API: ALLOW hoặc DENY/UNKNOWN/ERROR
    alt ALLOW hợp lệ, điều kiện còn đúng
        API->>DB: Tạo grant với điều kiện version/state
        DB-->>API: Thành công hoặc conflict
        API->>AUD: Ghi kết quả theo yêu cầu policy
        API-->>U: Kết quả được phép
    else Không có ALLOW hợp lệ
        API-->>U: Không thực hiện chia sẻ
    end
```

Điểm đánh giá:

1. Đầu vào `documentId`, `recipient` từ client là **đề nghị**, không là bằng chứng quyền.
2. Nguồn thuộc tính tài liệu phải có thẩm quyền và đúng phiên bản; `tenantId` không được tin chỉ vì nằm trong header.
3. PDP quyết định **có được chia sẻ không**. Nó không cần biết câu SQL cụ thể hay framework HTTP.
4. PEP kiểm tra `ALLOW` có gắn đúng chủ thể, action, document, recipient và thời hạn.
5. Thao tác ghi phải xử lý **TOCTOU** khi tài liệu hoặc quyền thay đổi giữa check và use.
6. DB role và điều kiện dữ liệu là lớp bổ sung để một lỗi không tự cấp khả năng ghi toàn bộ tài nguyên.

### 6.2. Đoạn mã giả use case

```text
function shareDocument(request):
    actor = authentication.verify(request.credentials)
    if actor is not VERIFIED:
        return REJECT

    document = metadata.loadTrusted(request.documentId)
    recipient = recipientService.resolve(request.recipientId)
    if document is UNKNOWN or recipient is UNKNOWN:
        return REJECT

    decision = authorization.evaluate(
        subject=actor,
        action="document.share",
        resource=document,
        context={
            recipient: recipient,
            tenant: verifiedTenantFor(actor),
            operation: "create_share_grant"
        }
    )

    if not decision.validAllowFor(actor, "document.share", document, recipient):
        audit.recordRejection(actor, document.id, decision.outcome)
        return REJECT_OR_CONTROLLED_ERROR

    changed = repository.createShareGrantIfStillValid(
        documentId=document.id,
        documentVersion=document.version,
        actor=actor.id,
        recipient=recipient.id,
        grantScope=decision.approvedScope
    )
    if not changed:
        return CONFLICT_REEVALUATE

    audit.recordShare(actor, document.id, recipient.id)
    return SUCCESS
```

**Mã giả chỉ giải thích trách nhiệm**. Nếu chính sách bắt buộc audit phải ghi bền vững **trước khi cấp quyền**, không được tạo grant rồi ghi audit theo kiểu có thể thất bại mà vẫn báo thành công. Cần một thiết kế giao dịch, outbox hoặc cơ chế ghi bền vững đáp ứng hợp đồng nghiệp vụ. Quyết định quyền cũng phải xét thay đổi thuộc tính trong khoảng thời gian giữa đánh giá và cập nhật, không chỉ version tài liệu nếu quyền membership có thể đổi.

## 7. Policy-as-code và policy data: tách nhưng phải kiểm chứng ngữ nghĩa

Một cách tách policy là lưu quy tắc ở dạng dữ liệu hoặc ngôn ngữ policy chuyên dụng thay vì chèn điều kiện vào mọi handler. Ưu điểm là dễ quản lý thay đổi và thử cùng một tập trường hợp. Tuy nhiên, **policy-as-code không tự bảo đảm bảo mật**: dữ liệu đầu vào sai, rule không đầy đủ hoặc engine cấu hình sai vẫn tạo quyết định sai.

### 7.1. Ví dụ policy dạng khai báo khái niệm

```yaml
# Ví dụ DSL minh họa; không phải cú pháp của một engine cụ thể.
policy_id: document-share-v2
version: 2026-01
action: document.share
default: DENY
rules:
  - effect: ALLOW
    when:
      subject_authenticated: true
      subject_has_permission: document.share
      resource_tenant_matches_authorized_scope: true
      resource_share_locked: false
      recipient_meets_rules: true
      required_approval_valid: true
```

Trong hệ thống thực tế, các trường điều kiện phải được định nghĩa **một cách chính xác**:

- `subject_has_permission` dựa trên nguồn quyền nào? Quyền delegation có thể bị thu hồi ra sao?
- `resource_tenant_matches_authorized_scope` lấy tenant từ metadata đáng tin hay từ caller?
- `required_approval_valid` xử lý chính sách “không cần phê duyệt” và “phê duyệt bắt buộc” thế nào?
- Policy kết hợp các rule `ALLOW/DENY` theo ngữ nghĩa nào? Khi hai rule xung đột có kết quả gì?
- Nếu thuộc tính thiếu, stale hoặc nguồn PIP không sẵn sàng, engine trả `UNKNOWN/ERROR` hay `ALLOW`?

**Không thể lấy một YAML đẹp làm bằng chứng.** Policy evaluator phải có ngữ nghĩa được mô tả, test đúng trường hợp giao nhau, policy version và hành vi mặc định an toàn.

### 7.2. Không nhận rule từ request như một phần quyền

Không cho phép client gửi:

```json
{
  "resource_id": "document-42",
  "policy": "allow if subject == admin",
  "subject_role": "admin"
}
```

rồi dùng trực tiếp nội dung này làm chính sách có thẩm quyền. Caller có thể yêu cầu **hành động và đối tượng**, không được tự định nghĩa điều kiện cho phép. Policy, role mapping và nguồn thuộc tính cần có quy trình quản trị tin cậy, phân quyền thay đổi và audit.

## 8. Policy nào nên nằm ở lớp nào?

Không phải mọi quy tắc cần chuyển vào một PDP chung. Có những **bất biến nền tảng** nên được thực thi gần tài sản hoặc hạ tầng, ngay cả khi policy nghiệp vụ được quản lý ở lớp khác.

| Lớp | Trách nhiệm nên giữ | Tránh làm |
|---|---|---|
| **Client/UI** | Hiển thị khả năng thao tác và phản hồi phù hợp với quyền đã biết | Coi ẩn nút hoặc JavaScript check là kiểm soát cuối |
| **Gateway/ingress** | Xác thực đầu vào bên ngoài, kiểm tra route/kênh, hạn lưu lượng | Tự suy quyền trên từng bản ghi khi không có dữ kiện |
| **Application/use case** | PEP theo thao tác và tài sản, điều kiện nghiệp vụ, kiểm soát side effect | Tự viết rule mâu thuẫn ở từng endpoint; gọi PDP nhưng bỏ qua kết quả |
| **Policy evaluator** | Ngữ nghĩa rule, thứ tự kết hợp, lý do và kết quả quyền | Thực thi SQL/update hoặc gửi file như một tác dụng phụ ẩn |
| **Attribute source** | Cung cấp owner/tenant/group/classification và version tin cậy | Tin header tự khai hoặc ghi đè thuộc tính theo input chưa xác minh |
| **Data adapter/DB** | Ràng buộc truy vấn/transaction, role ít quyền, RLS nếu phù hợp | Cấp DB owner toàn quyền cho runtime chỉ vì policy đã ở API |
| **Storage/KMS** | Kiểm tra quyền object/key, bí mật, thời hạn capability | Public bucket hoặc key policy cho mọi service giải mã mọi dữ liệu |
| **Control plane** | Quản trị thay đổi, cấp policy, IAM, khóa, rollout và audit | Cho runtime tự sửa policy hoặc tắt enforcement |

Mục tiêu là **mỗi lớp giữ một trách nhiệm có thể kiểm chứng**. Ví dụ policy nghiệp vụ có thể cho user A đọc tài liệu cụ thể, còn storage policy vẫn ngăn worker dùng credential của mình sửa bucket policy hoặc đọc secret không thuộc nhiệm vụ. Đây là phòng vệ chiều sâu, không phải policy logic bị trùng lặp vô nghĩa.

### 8.1. Ba phương án enforcement

**Phương án 1 — PEP tại API:** phù hợp với quyền theo action/resource nơi API hiểu rõ tài nguyên. Bổ sung quyền DB/storage để hạn tác động nếu API có bug.

**Phương án 2 — PEP tại DB:** thích hợp với một số bất biến theo hàng/cột hoặc role. Chú ý quyền owner, role bypass, biến session do ứng dụng đặt và các đường truy cập dữ liệu sao.

**Phương án 3 — PEP tại storage/gateway chuyên dụng:** thích hợp khi người dùng tải trực tiếp object qua capability có phạm vi/hạn dùng; cần cơ chế phát hành, xác minh và thu hồi theo yêu cầu.

Chọn điểm thực thi theo **khả năng chặn hành động**, **dữ kiện có sẵn** và **các đường truy cập thực tế**, không chỉ theo mong muốn “dồn mọi bảo mật vào một middleware”.

## 9. Phân tách policy và mechanism cho hệ thống bất đồng bộ

Một API cấp quyền tạo báo cáo tại 09:00, nhưng worker chạy lúc 10:00. Trong khoảng đó, người dùng có thể bị thu hồi quyền hoặc dữ liệu bị đổi phân loại. Nếu message chứa `authorized:true` và worker xem đó là một lệnh vô hạn, **policy mới không còn được áp dụng** khi tác vụ thực thi.

```mermaid
flowchart TD
    U["User yêu cầu export"] --> API["Report API: PEP khi tạo job"]
    API --> PDP["Policy evaluator"]
    PDP -->|"ALLOW hợp lệ"| Q["Queue: job scope + object ref"]
    Q --> W["Worker: PEP lúc thực thi"]
    W --> P["Xác minh quyền/chính sách cho execution"]
    P -->|"ALLOW theo hợp đồng"| S["Scoped DB + private result"]
    P -->|"DENY / UNKNOWN / ERROR"| HOLD["Không xuất dữ liệu; xử lý chờ/lỗi"]
    U --> DL["Download PEP: quyền tải kết quả"]
    DL --> S
```

Các thao tác **create job**, **execute job** và **download result** có thể là ba action khác nhau với các điều kiện quyền riêng:

| Thời điểm | Policy cần trả lời | Mechanism thực thi |
|---|---|---|
| **Enqueue** | Chủ thể có được yêu cầu xuất loại báo cáo này cho tập tài sản đó không? | API PEP, token/phiên, xác minh resource, quyền broker producer |
| **Execute** | Job có nguồn, scope và điều kiện hiệu lực đúng? Quyền cần xét lại ở thời điểm chạy không? | Worker PEP, job state, workload identity, DB/storage scope |
| **Publish** | Kết quả nào được lưu/được chia sẻ, người nhận có được cấp quyền không? | Kho riêng, metadata kết quả, quyền ghi và audit |
| **Download** | Người tải hiện được xem kết quả hoặc có capability hợp lệ theo chính sách không? | Download API PEP hoặc storage/CDN xác minh capability |

**Có trường hợp quyền được cấp cho tác vụ một lần** với phạm vi và thời hạn rõ, cho phép chạy dù phiên người dùng đã kết thúc. Đây là policy hợp lệ **nếu có quyết định ủy nhiệm có thẩm quyền**, cách thu hồi và nơi nhận kết quả rõ. Không được suy diễn quyền ấy từ việc job đang nằm trong queue.

### 9.1. Tránh hai nguồn chính sách khác nhau

API và worker không nên tự định nghĩa `canExport` theo hai tập role riêng. Chúng có thể kiểm tra ở hai thời điểm với **cùng mô hình policy** nhưng khác action và context, hoặc sử dụng một hợp đồng ủy nhiệm rõ. Việc áp dụng nhiều PEP không có nghĩa phải có nhiều cách hiểu quyền mâu thuẫn.

## 10. Kết quả policy phải gắn với ngữ cảnh và phiên bản

Một boolean `ALLOW` đơn lẻ dễ bị tái sử dụng sai khi:

- Người dùng có quyền đọc tài liệu A nhưng yêu cầu tải tài liệu B.
- Người dùng thuộc tenant A nhưng request chọn tenant B.
- Quyền `document.read` bị dùng cho `document.delete`.
- Tài liệu vừa đổi owner, classification hoặc trạng thái khóa.
- Membership bị thu hồi, policy được cập nhật hoặc token hết hạn.

Do đó cần **binding** kết quả với thuộc tính quan trọng và một chính sách về hiệu lực.

```text
DecisionCacheKey = (
    verified_subject,
    action,
    resource_id,
    relevant_tenant_and_context,
    policy_version,
    resource_or_membership_version_if_relevant
)
```

Cấu trúc trên là mô hình tư duy; tùy hệ thống, policy có thể phụ thuộc nhiều thuộc tính khác như địa điểm, hình thức xác thực, mức rủi ro hoặc quan hệ giữa các người dùng. Không nhất thiết đưa mọi thuộc tính vào chuỗi khóa nếu có **cơ chế invalidation có thể chứng minh**; nhưng phải rõ khi nào một quyết định còn được tái dùng.

### 10.1. Cache quyết định có phải đi ngược complete mediation?

Không, nếu một quyết định được phép tái sử dụng **đúng phạm vi, đúng độ tươi và đúng chính sách thu hồi**. Complete mediation yêu cầu truy cập được kiểm soát hợp lệ, không bắt buộc mỗi byte hoặc mỗi request phải tạo một lần gọi PDP qua mạng.

| Câu hỏi | Yêu cầu thiết kế |
|---|---|
| Ai có quyền tạo quyết định trong cache? | Chỉ PDP/evaluator hoặc thành phần được ủy quyền có nguồn được xác thực |
| Quyết định gắn với tài nguyên nào? | Đúng action/resource/context, không chỉ `userId` |
| TTL và invalidation ra sao? | Theo hậu quả của quyền cũ, trạng thái policy và độ tươi thuộc tính |
| Nếu PDP timeout? | Dùng cache `ALLOW` chỉ khi policy cho phép và đủ điều kiện; còn lại không thực thi thao tác |
| Nếu quyền bị thu hồi? | Cơ chế invalidation/version hoặc giới hạn thời gian thu hồi đã công bố |
| Nếu cache bị đầu độc? | ACL và identity theo nhiệm vụ, không tin cache như nguồn cấp quyền không thể kiểm chứng |

Lưu policy bundle trên nhiều service còn tạo bài toán **version skew**: các service áp dụng phiên bản khác nhau trong quá trình rollout. Với thao tác nhạy cảm xuyên nhiều dịch vụ, cần thiết kế cách đồng bộ, gắn version cho quyết định hoặc từ chối khi trạng thái không tương thích.

## 11. TOCTOU: tách lớp không được kéo giãn kiểm tra với sử dụng

**Time-of-check/time-of-use (TOCTOU)** xảy ra khi quyết định được đánh giá lúc `t1`, nhưng hành động xảy ra lúc `t2` sau khi dữ liệu, thuộc tính hoặc quyền có thể đổi.

Ví dụ: PDP cho phép `document.share` khi tài liệu chưa khóa. Trước khi repository tạo grant, tài liệu bị chuyển sang trạng thái không được chia sẻ.

Nếu PEP vẫn thực thi một câu lệnh update không kiểm tra điều kiện hiện tại, quyết định đúng ở `t1` không bảo vệ được hành động ở `t2`.

Một thiết kế phù hợp có thể dùng:

- Transaction và mức cô lập phù hợp khi điều kiện và thao tác nằm trong cùng DB.
- Optimistic concurrency/version để phát hiện tài nguyên đã thay đổi.
- Ràng buộc `UPDATE ... WHERE id = ... AND state = ... AND version = ...` rồi kiểm tra số hàng bị tác động.
- Chính sách DB hoặc các constraint giúp giữ bất biến ở điểm ghi, khi có thể biểu diễn.
- Kiểm tra lại quyền khi tác vụ chạy muộn hoặc trước khi công bố dữ liệu có yêu cầu thu hồi.

```sql
-- Minh họa một phần kiểm soát điều kiện dữ liệu tại thời điểm ghi.
-- Các tham số phải đến từ ngữ cảnh đã xác minh, không phải giá trị tự khai.
UPDATE documents
SET sharing_state = :new_state,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant
  AND sharing_state = :expected_state
  AND version = :expected_version;
```

Đây không phải biểu diễn đầy đủ policy chia sẻ; nó chỉ giúp cơ chế **không thực hiện thao tác trên phiên bản/trạng thái khác với giả định**. Nếu quyền membership có thể đổi độc lập với tài liệu, cần thêm cách bảo đảm quyền còn hợp lệ theo mức nhất quán yêu cầu.

**Tách policy khỏi mechanism không cho phép bỏ qua kiểm tra ở điểm sử dụng**. Policy nêu quy tắc; mechanism cần thực thi quy tắc đó trong điều kiện chạy thực tế.

## 12. Fail secure: xác định hợp đồng lỗi giữa các lớp

Một trong những ưu điểm của kiến trúc phân lớp là có thể quy định rõ **mỗi lỗi bị xử lý ở đâu**. Một trong những rủi ro là mỗi lớp lại tự diễn giải lỗi khác nhau.

| Tình huống | Anti-pattern | Hợp đồng phù hợp |
|---|---|---|
| PDP trả `DENY` | PEP gọi endpoint khác bỏ kiểm tra | Không thực hiện hành động; audit theo chính sách |
| PIP thiếu metadata tài nguyên | Dùng `tenantId` từ request như sự thật | `UNKNOWN` hoặc lỗi có kiểm soát; không cấp quyền |
| Policy bundle không tải được | Dùng bản allow-all để hệ thống “chạy được” | Chỉ dùng bản cache hợp lệ nếu có chính sách duyệt; nếu không thì dừng thao tác nhạy cảm |
| PDP timeout | Coi “không thấy DENY” là `ALLOW` | Không thực thi khi thiếu `VALID_ALLOW`; phát trạng thái vận hành phù hợp |
| Kênh PDP bị giả hoặc response sai schema | Tin `ALLOW` trong JSON bất kỳ | Xác thực nguồn/kênh và validate response |
| DB/storage không sẵn sàng | Báo thành công dù side effect chưa xác nhận | Phân biệt đã thực thi, thất bại và không biết kết quả; đối soát trước retry |
| Cache quyền hết hạn | Dùng mãi quyết định cũ | Hết hiệu lực → đánh giá lại hoặc từ chối |
| Audit bắt buộc lỗi | Thực thi nhưng mất dấu vết dù policy cấm | Cơ chế ghi bền vững/transaction phù hợp hoặc không thực thi |
| API bị lỗi policy mapping | Mặc định mở quyền route chưa cấu hình | Mặc định từ chối đối với hành động được bảo vệ |

### 12.1. Không đồng nhất `DENY`, `UNKNOWN` và `ERROR`

Cả ba đều **không phải giấy phép thực thi**, nhưng ý nghĩa vận hành khác:

- `DENY`: policy đã đánh giá và từ chối.
- `UNKNOWN`: không đủ dữ kiện hoặc không xác định được kết quả.
- `ERROR`: lỗi trong việc đánh giá hoặc giao tiếp với thành phần phụ thuộc.

PDP có thể dùng mô hình trạng thái riêng, nhưng PEP phải có một quy tắc **chỉ chấp nhận quyết định cho phép hợp lệ**. Mã HTTP cho client cần cân nhắc hạn chế lộ thông tin và tình huống lỗi; log/metric nội bộ nên đủ phân biệt lỗi policy với lỗi hạ tầng.

### 12.2. Một fallback khả dụng không được thay policy

Nếu PDP tập trung không sẵn sàng, kiến trúc có thể cho phép **bản policy đã xác minh và còn hiệu lực** được đánh giá tại service, hoặc cache quyết định có hạn trong điều kiện đã duyệt. Đây vẫn là thực thi policy, không phải bỏ qua. Các thao tác quản trị, xóa hoặc công bố dữ liệu nhạy cảm có thể yêu cầu tính mới nghiêm ngặt hơn các thao tác rủi ro thấp.

## 13. Local policy hay central PDP? Đánh đổi kiến trúc

Không có một topology duy nhất bảo đảm tách policy tốt nhất. Có thể giữ ngữ nghĩa policy thống nhất bằng nhiều cách.

| Phương án | Ưu điểm | Rủi ro/đánh đổi | Phù hợp khi |
|---|---|---|---|
| **Policy evaluator trong cùng process** | Ít network hop, dễ thực thi gần tác vụ, giảm phụ thuộc runtime | Cần quản lý version, audit và sự nhất quán giữa phiên bản service | Ứng dụng nhỏ/vừa hoặc chính sách ổn định, bundle kiểm soát |
| **Thư viện policy chung được versioned** | Chuẩn hóa rule, tái sử dụng test, dễ tích hợp | Thư viện cũ ở một số service, bug chung, lệch config | Nhiều service cùng mô hình quyền và có quy trình rollout |
| **PDP qua dịch vụ tập trung** | Một nguồn quyết định, dễ thay chính sách và quan sát | Độ trễ, single dependency, vận hành dự phòng và timeout | Quy tắc động, nhiều nơi tiêu thụ, chính sách nhất quán theo thời gian |
| **Bundle policy phân phối, đánh giá cục bộ** | Giảm độ trễ và phụ thuộc online; kiểm soát version bundle | Phân phối, thu hồi, version skew, không nhất quán tạm thời | Yêu cầu hiệu năng cao nhưng policy có thể phân phối/đồng bộ |
| **Ràng buộc một phần ở DB/storage** | Chặn gần dữ liệu, giảm một số bypass | Không bao phủ mọi quy tắc nghiệp vụ, rủi ro role bypass hoặc policy khác nguồn | Các bất biến theo hàng/object có thể thực thi hiệu quả |

**Cách chọn:** Bắt đầu từ ranh giới tin cậy và mục tiêu bảo vệ; đo tải, độ trễ, số service, yêu cầu độ tươi và khả năng phục hồi. Đừng chọn PDP tập trung chỉ vì muốn “một chỗ quản lý mọi thứ”, hoặc chọn policy cục bộ vì muốn tránh mọi network call. Cả hai phải chứng minh PEP không bị bỏ qua và quyết định có hiệu lực.

### 13.1. Chú ý common-mode failure

Một thư viện policy chung có bug có thể khiến mọi service ra quyết định sai giống nhau. Một PDP tập trung bị cấp quyền quá rộng hoặc cấu hình sai có thể ảnh hưởng nhiều tenant. Phòng vệ chiều sâu nên dùng các ràng buộc **bổ sung về nguyên lý**: DB role, object ACL, hạn quyền workload, điều kiện dữ liệu và phân chia quyền quản trị, không chỉ chạy lại cùng rule lỗi ở ba lớp.

### 13.2. Hiệu năng và khả dụng phải đo, không đoán

Khi review, có thể theo dõi latency p95/p99 của quyết định, số truy vấn thuộc tính, tỷ lệ cache hit theo ngữ cảnh, timeout rate, thời gian thu hồi quyền và khả năng xử lý khi PDP lỗi. Nếu một PEP cần nhiều thuộc tính rời rạc, việc tăng số network hop không cần thiết cũng có thể làm quyết định trở nên khó chịu lỗi hơn.

Đừng tự phát minh con số như “PDP trung tâm luôn chậm hơn 10 ms”. Các giá trị phụ thuộc môi trường và phải đo dưới tải đại diện.

## 14. Policy thay đổi như thế nào mà vẫn an toàn?

Khi policy được tách khỏi mechanism, nhóm có thể thay quy tắc mà không sửa code xử lý request trong mọi nơi. Nhưng chính vì vậy **đường cập nhật policy trở thành một control plane nhạy cảm**.

### 14.1. Vòng đời policy có kiểm soát

```mermaid
flowchart TD
    REQ["Đề xuất thay đổi policy"] --> REVIEW["Review nghiệp vụ + bảo mật"]
    REVIEW --> TEST["Unit / property / regression tests"]
    TEST --> SIGN["Phê duyệt, version và bảo vệ artifact"]
    SIGN --> ROLL["Phân phối/rollout có kiểm soát"]
    ROLL --> OBS["Giám sát quyết định và access outcome"]
    OBS --> CHECK{"Bất biến còn đúng?"}
    CHECK -->|"Có"| DONE["Lưu hồ sơ thay đổi"]
    CHECK -->|"Không"| RBACK["Rollback về phiên bản hợp lệ, đối soát tác động"]
    RBACK --> TEST
```

Một pipeline thực tế cần:

- **Owner:** Người có thẩm quyền quyết định policy thuộc chức năng nào, ai triển khai và ai kiểm tra.
- **Version/provenance:** Rule, thuộc tính, engine, cấu hình kết hợp và artifact phát hành có thể truy vết.
- **Least privilege:** Runtime service không tự chỉnh policy cấp quyền hoặc sửa role quản trị.
- **SoD khi phù hợp:** Những thay đổi nhạy cảm có phê duyệt độc lập, không để một account tạo, duyệt và che audit.
- **Kiểm thử tác động:** Case hợp lệ và trái quyền, thay đổi giữa phiên bản cũ–mới, tài sản nhiều tenant và quyền ủy nhiệm.
- **Rollout an toàn:** Có thể canary hoặc shadow evaluation khi bảo đảm không dùng shadow `ALLOW` để cấp quyền ngoài policy hiện hành.
- **Rollback và thu hồi:** Biết phiên bản nào được chạy, cách xử lý quyết định cache sau đổi policy và ảnh hưởng tới quyền vừa bị thu hồi.

### 14.2. Shadow policy không được âm thầm mở quyền

Một hệ thống có thể đánh giá bản policy mới song song để đo khác biệt. Trong giai đoạn thử, **chỉ policy được chỉ định là enforcement** mới được phép điều khiển tác động; kết quả shadow dùng cho so sánh và audit có kiểm soát. Nếu một nhánh code dùng `shadowAllow || currentAllow`, policy thử nghiệm đã trở thành một đường cấp quyền mà không qua quy trình phê duyệt.

### 14.3. Đánh giá ảnh hưởng thay đổi

Ví dụ chuyển từ “chủ sở hữu được chia sẻ” sang “chủ sở hữu hoặc người có grant đặc biệt được chia sẻ”, cần kiểm tra:

1. Grant đặc biệt được tạo bởi ai, phạm vi và hạn dùng là gì?
2. Có được dùng để chia sẻ tài liệu có nhãn cấm không?
3. Quyền trên tài liệu A có bị dùng trên B hoặc qua tenant khác không?
4. Khi grant bị thu hồi, cache và job đang chờ xử lý thế nào?
5. Các API nội bộ và worker có dùng cùng ngữ nghĩa policy không?

Thay đổi policy không nên yêu cầu sửa thủ công nhiều `if role == ...` ở các adapter; nhưng phải cập nhật **các bất biến, dữ kiện, hợp đồng và kiểm thử** khi policy thực sự đổi.

## 15. Trách nhiệm dữ liệu thuộc tính: PIP không là nơi người dùng tự cấp quyền

Tách policy khỏi mechanism chỉ tốt khi các thuộc tính đưa vào policy **có nguồn đáng tin**:

| Thuộc tính | Nguồn thường được chấp nhận | Rủi ro nếu tin sai nguồn |
|---|---|---|
| `subject_id` | Danh tính từ token/phiên đã xác minh, dịch vụ danh tính | Header client tự khai có thể giả danh |
| `tenant_id` | Tenant gắn với chủ thể/tài nguyên theo metadata đáng tin | Caller chọn tenant khác để đọc chéo |
| `resource_owner` | Metadata tài nguyên có thẩm quyền | User tự khai mình là owner |
| `group_membership` | Nguồn membership có vòng đời/quyền quản trị rõ | Role cũ hoặc nguồn thay đổi không kiểm soát |
| `classification` | Quy trình phân loại/phê duyệt và nhãn được bảo vệ | User hạ nhãn dữ liệu để chia sẻ |
| `approval` | Hệ thống phê duyệt với actor, phạm vi, thời hạn, trạng thái | Boolean từ request hoặc job message |
| `policy_version` | Artifact chính sách đã được xác minh/triển khai | Caller chọn bản policy cũ để được quyền rộng hơn |

Tách **input người dùng yêu cầu** khỏi **thuộc tính hệ thống xác nhận**. Ví dụ `recipientId` do caller gửi là đối tượng muốn chia sẻ; thông tin recipient thuộc tổ chức nào và có được nhận tài liệu đó hay không cần lấy từ nguồn xác thực.

### 15.1. Xử lý thuộc tính thiếu và bất đồng nhất

Nếu role service A và role service B không cùng nghĩa, việc dùng một tên `admin` chung có thể gây quyền quá rộng. Policy phải có định nghĩa phạm vi rõ: `tenant_admin`, `document_owner`, `platform_operator` không tự tương đương.

Nếu PIP không sẵn sàng hoặc trạng thái tài nguyên chưa xác định, **không suy ra quyền từ giá trị mặc định thuận tiện**. Các thuộc tính cần thiết phải có cách xác định độ tươi, xác minh nguồn và hành vi lỗi.

## 16. Kiểm thử: policy correctness khác mechanism correctness

Cần tách các cấp kiểm thử để phát hiện đúng loại sai:

1. **Policy unit tests:** Cho bộ subject/action/resource/context đã xác định, policy trả đúng kết quả.
2. **Policy property/invariant tests:** Các quy tắc không cho phép đọc chéo tenant, dùng quyền đọc để xóa, hoặc vượt hạn dùng.
3. **Contract tests:** PEP/PDP thống nhất schema, cách truyền ngữ cảnh, kết quả lỗi, phiên bản và nghĩa của obligations.
4. **Mechanism integration tests:** Middleware, DB, storage, queue, KMS thực sự từ chối hành động trái quyền.
5. **End-to-end bypass tests:** Các đường trực tiếp, worker, URL tải, admin, legacy và backup không mở kết quả được bảo vệ.
6. **Failure/rollout tests:** Timeout, cache quá hạn, policy version lệch, data race, rollback, replay và quyền thu hồi.

### 16.1. Ma trận ví dụ

| Ca thử | Chủ thể/hành động | Quyết định policy mong đợi | Kiểm tra mechanism |
|---|---|---|---|
| Đọc tài liệu của mình | User A, `document.read`, tài liệu A có quyền | `ALLOW` | API trả đúng tài liệu; storage chỉ phục vụ dữ liệu hợp lệ |
| Đọc sai tenant | User A đọc tài liệu tenant B | `DENY` | Không có dữ liệu B ở response, cache, job hoặc URL |
| Có quyền đọc nhưng muốn chia sẻ | User chỉ có `read` gọi `share` | `DENY` | Không tạo bản ghi grant hay thông báo cho người nhận |
| Tài liệu khóa chia sẻ | Owner muốn share tài liệu đang khóa | `DENY` | DB không có grant mới |
| Thuộc tính owner không xác minh được | PIP không trả metadata hợp lệ | `UNKNOWN/ERROR` | Không tạo grant; có tín hiệu lỗi |
| Giả header admin | Request đặt `X-Is-Admin: true` | Không thay đổi chủ thể hợp lệ | Gateway/API không cho quyền mới |
| Token sai audience | Token dành cho service X gửi vào Y | Không chấp nhận chủ thể | Y từ chối trước hành động |
| PDP timeout | Tác vụ share cần quyết định mới | Không có `VALID_ALLOW` | Không thực hiện thao tác |
| Cache stale | Membership bị thu hồi, cache cũ còn tồn tại | Theo chính sách thu hồi | Không dùng `ALLOW` quá hạn hoặc ngoài ngữ cảnh |
| Policy version skew | API và worker chạy phiên bản không tương thích | Không có quyết định vượt chính sách | Job chờ/từ chối hoặc tương thích có chứng minh |
| Side effect trước PEP | Request bị từ chối sau khi đi vào handler | `DENY` | Không có thay đổi DB/queue/storage |
| Worker trực tiếp | Producer không có quyền tạo job export | `DENY` | Broker/consumer không tạo xuất dữ liệu |
| URL tải bị lộ | Chủ thể không có quyền/capability hợp lệ | `DENY` tại điểm tải | Storage/CDN không trả object |
| TOCTOU | Đổi trạng thái trong lúc share | `ALLOW` cũ không còn đủ | Transaction/version chặn ghi sai |
| Runtime sửa policy | Service identity thử thay artifact/IAM | Không có quyền quản trị | Control plane từ chối; audit có dấu vết |

**Kiểm tra tác động cuối, không chỉ HTTP status.** Một request trả `403` nhưng đã enqueue job hoặc ghi DB trước khi đánh giá vẫn không đạt yêu cầu. Kết quả phải được đối chiếu ở DB, object storage, queue, IAM và audit theo hành động kiểm thử.

### 16.2. Ví dụ test policy độc lập

```text
test "read permission does not imply share permission":
    policy = documentSharingPolicy(version="v2")
    subject = verifiedUser(
        id="u-17",
        permissions=["document.read"]
    )
    resource = trustedDocument(
        id="d-42",
        owner="u-18",
        tenant="A",
        shareLocked=false
    )

    result = policy.evaluate(
        subject=subject,
        action="document.share",
        resource=resource,
        context={recipient:"u-19", tenant:"A"}
    )
    assert result == DENY
```

Sau đó một integration test phải chứng minh **ShareDocument thực sự dùng đúng evaluator** và không có adapter nào tự tạo grant khi kết quả `DENY`.

## 17. Những anti-pattern trong modularity và layering

| Anti-pattern | Vì sao nguy hiểm? | Cách sửa theo trách nhiệm |
|---|---|---|
| **Policy rải trong route, SQL và worker** | Mỗi nơi dùng rule khác nhau và khó thay đồng bộ | Một mô hình policy được version, hợp đồng quyết định và các PEP rõ |
| **PDP quyết định và tự ghi DB** | Trộn đánh giá với side effect, khó test và replay | PDP trả quyết định; PEP/use case kiểm soát hành động |
| **PEP chỉ gọi PDP cho có** | Có log kiểm tra nhưng kết quả bị bỏ qua | Chỉ thực thi khi `VALID_ALLOW` đúng scope |
| **Gateway là nơi kiểm quyền duy nhất** | Worker, nội bộ hoặc đường tải trực tiếp bỏ qua | PEP tại điểm có thể chặn hành động và lớp dữ liệu bổ sung |
| **Role “admin” không có phạm vi** | Platform admin, tenant admin, resource owner bị đánh đồng | Chuẩn hóa danh tính và quyền theo hành động/đối tượng |
| **Caller tự gửi tenant/policy version** | Dữ liệu không đáng tin bị dùng như nguồn cấp quyền | Xác minh từ metadata/identity/policy source có thẩm quyền |
| **Cache `ALLOW` vô hạn** | Không xử lý thu hồi và tài nguyên đổi | TTL/version/invalidation và chính sách độ tươi |
| **Policy engine có credential admin DB** | Một lỗi ở PDP có thể sửa mọi dữ liệu | Tách quyền engine/thuộc tính/PEP/DB, nguyên tắc ít quyền |
| **Shadow policy dùng để cấp quyền** | Policy chưa duyệt vô tình tăng quyền | Chỉ enforcement version chính thức quyết định |
| **Fail-open khi PDP lỗi** | Sự cố hạ tầng thành bỏ bảo mật | `UNKNOWN/ERROR` không là `ALLOW` |
| **Sao chép cơ chế authz tùy ý** | Logic phiên bản lệch, policy drift | Thư viện/contract test chung, phiên bản và phân phối có kiểm soát |
| **Chỉ kiểm thử PDP** | Đường bỏ qua vẫn truy cập tài sản | Test mechanism và end-to-end, bao gồm control plane |

Một lỗi thường bị bỏ qua là **đẩy quá nhiều ngữ nghĩa nghiệp vụ vào layer hạ tầng**: ví dụ database trigger tự gọi dịch vụ mạng để quyết định quyền, hoặc gateway truy vấn nhiều nguồn không có thẩm quyền rồi tự suy trạng thái phê duyệt. Những cách này tăng coupling và làm đường lỗi khó dự đoán. Lớp nào gần dữ kiện và tác động nhất nên chịu trách nhiệm tương ứng, đồng thời giới hạn quyền của các lớp.

## 18. Architecture review: tìm chỗ policy và mechanism dính chặt

Một quy trình review có thể thực hiện theo các bước sau:

1. **Chọn tài sản và bất biến:** Ai được đọc, ghi, chia sẻ, xóa hoặc giải mã tài nguyên nào?
2. **Vẽ các entry point:** HTTP/gRPC, worker, queue, storage, admin, backup, CLI và tích hợp đối tác.
3. **Xác định nơi có policy:** Hỏi rule đến từ đâu, ai sửa được, ngữ nghĩa role/action/resource là gì.
4. **Xác định nơi có mechanism:** Gateway, API, DB, storage, KMS, IAM và mỗi PEP có chặn được tác động thật không.
5. **Rà soát nguồn thuộc tính:** Có header hoặc message tự khai được dùng làm owner/tenant/approval không?
6. **Tìm policy trùng và lệch:** Hai service quyết định khác nhau cho cùng chủ thể/hành động/tài nguyên vì lý do gì?
7. **Thử lỗi và thay đổi:** PDP timeout, policy mới, cache cũ, token sai audience, job chạy muộn, dữ liệu đổi version.
8. **Đánh giá coupling:** Thay rule có phải sửa DB adapter hoặc route ở nhiều nơi? Có logic business nằm trong driver/gateway không?
9. **Đề xuất phân tách:** Giao diện policy rõ, PEP không thể bỏ qua, nguồn thuộc tính tin cậy, quyền tầng dữ liệu hẹp.
10. **Ghi ADR và test:** Phương án, đánh đổi hiệu năng/khả dụng, phiên bản, owner, ca thử và rủi ro còn lại.

### 18.1. Ma trận review

| Thao tác | Policy owner / decision | Mechanism enforcement | Đường vòng cần kiểm tra | Test |
|---|---|---|---|---|
| Đọc tài liệu | Rule theo user/action/resource | Document API PEP + DB/storage guard | API nội bộ, cache, object URL | Sai tenant, role sai, URL bị lộ |
| Chia sẻ | Rule theo owner, classification, recipient | Share use case + DB transaction | Admin/support endpoint, batch job | Share tài liệu khóa, TOCTOU |
| Xuất báo cáo | Rule create/execute/download rõ | API + worker + result store | Queue producer, đường tải trực tiếp | Job giả, thu hồi quyền, stale policy |
| Đổi quyền | Policy quản trị và phê duyệt | IAM/PAP/control-plane PEP | CLI, pipeline, break-glass | Runtime role không sửa policy |
| Truy cập secret | Rule workload/key/scope | KMS/secret store | Backup, node credential, debug | Worker sai nhiệm vụ không giải mã |
| Khôi phục dữ liệu | Điều kiện restore và tenant | Backup/restore mechanism, approval | Account quản trị dùng chung | Không restore nhầm tenant |

Ma trận có giá trị khi **mỗi hàng có owner, nguồn dữ kiện, lớp thực thi, đường lỗi và bằng chứng**, chứ không chỉ ghi tên sản phẩm bảo mật.

## 19. ADR mẫu: thống nhất policy nhưng giữ enforcement gần tài sản

**Bối cảnh:** Một SaaS nhiều tenant có gateway, Document API, Report Worker và storage. Chính sách đọc/chia sẻ/xuất đang được hard-code thành các điều kiện khác nhau. Một số worker có credential rộng; cập nhật quyền không vô hiệu hóa cache cũ.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Tài liệu theo tenant, quyền chia sẻ, báo cáo xuất, credential workload |
| **Vấn đề** | Rule không nhất quán giữa route/worker; các đường trực tiếp có thể bỏ PEP; `ALLOW` cache quá hạn |
| **Mục tiêu** | Một ngữ nghĩa policy, quyền theo subject–action–resource, enforcement đầy đủ ở các đường thực thi |
| **Phương án A** | Giữ rule trong từng service, bổ sung comment và review thủ công |
| **Phương án B** | Policy versioned có hợp đồng thống nhất, evaluator dùng chung; PEP theo use case và worker; DB/storage hạn quyền |
| **Phương án C** | Một PDP tập trung phục vụ mọi PEP, giữ DB/storage guard và cache được duyệt |
| **Quyết định minh họa** | Chọn B trước; xem xét C nếu có nhu cầu cập nhật policy động và đủ khả năng vận hành PDP |
| **Rationale** | Giảm policy drift mà không thêm phụ thuộc online ở mọi request; không gom quyền thực thi về một service siêu quyền |
| **Đánh đổi** | Quản lý version bundle, triển khai theo thứ tự, contract test và xử lý cache/thu hồi |
| **Bất biến** | Không đọc chéo tenant; `read` không cho `share`; `UNKNOWN/ERROR` không tạo quyền; runtime không tự sửa policy |
| **Bằng chứng** | Unit policy, contract, integration, bypass, version skew, PDP error, stale cache, job chạy muộn |
| **Rủi ro còn lại** | Bug chung trong evaluator, quyền DB/storage sai, policy metadata stale, global admin và đường backup |
| **Theo dõi** | Version policy theo service, tỷ lệ quyết định, lỗi/timeout, thời gian thu hồi, bypass được phát hiện, p95/p99 |
| **Owner** | Product/policy owner, API/worker team, IAM/security, nền tảng và vận hành |

Đây là lựa chọn **minh họa**. Nếu hệ thống yêu cầu thay policy tức thời ở rất nhiều entry point, một PDP tập trung với thiết kế chịu lỗi phù hợp có thể hợp lý hơn. Nếu mọi policy rất đơn giản và chỉ có một ứng dụng, thêm service chính sách riêng có thể làm kiến trúc khó vận hành mà ít lợi ích.

## 20. Bài tập thực hành: refactor policy khỏi cơ chế

Một nền tảng quản lý học liệu có các đường:

```text
Browser -> API Gateway -> Learning API -> Material DB
                              |
                              +--> Export Queue -> Export Worker -> Result Storage
Support Tool -> Internal Learning API
CI/CD -> Policy Config + IAM
```

Trạng thái hiện tại:

- Gateway cho mọi tài khoản có role `editor` đi vào `/materials/*`.
- Learning API chỉ kiểm tra `tenantId` lấy từ header người dùng.
- Worker export tin `authorized:true` trong message; dùng DB account có quyền đọc mọi tenant.
- Support Tool gọi API nội bộ dựa vào private network; không có session scope rõ.
- Result Storage có URL tải dài hạn; ai giữ link có thể tải.
- Policy được hard-code ở các handler; khi policy service thử nghiệm timeout, hệ thống chuyển sang một giá trị `ALLOW` mặc định.
- Pipeline có thể đổi file policy và IAM bằng cùng một credential quyền rộng.

### Yêu cầu

1. Chỉ ra tối thiểu **tám vấn đề** do policy trộn mechanism, nguồn thuộc tính không tin cậy, quyền quá rộng hoặc bypass.
2. Định nghĩa policy rõ cho `material.read`, `material.export` và `material.publish`, phân biệt subject/action/resource/context và điều kiện tenant.
3. Đề xuất các interface: `AuthorizeAction`, `TrustedAttributes`, `Repository`, `Audit`; giải thích trách nhiệm và quyền của từng lớp.
4. Vẽ sơ đồ PAP/PIP/PDP/PEP ở các đường HTTP, worker, download và quản trị.
5. Nêu cách xử lý nếu membership bị thu hồi khi job đang ở queue, hoặc policy được cập nhật trong lúc nhiều service chưa rollout xong.
6. Thiết kế cơ chế tải nhanh bằng capability hoặc Download PEP mà vẫn đáp ứng chính sách thu hồi đã định.
7. Xây ít nhất **sáu test policy**, **sáu test mechanism/bypass** và tiêu chí PASS/FAIL từ trạng thái DB/queue/storage/IAM.
8. So sánh evaluator cục bộ, thư viện policy versioned và PDP tập trung về quyền, latency, khả dụng, vận hành, policy drift.
9. Ghi ADR về phương án phù hợp, rủi ro còn lại và quyền quản trị policy.

### Định hướng phân tích

- **Role editor không tự cấp quyền mọi đối tượng.** Policy cần kiểm tra hành động cụ thể, quan hệ chủ thể–tài nguyên và tenant dựa trên nguồn tin cậy.
- **Header tenant và `authorized:true` không có thẩm quyền.** PIP và job source phải được xác minh; worker kiểm tra điều kiện theo chính sách thực thi.
- **PEP phải ở điểm gây tác động.** API, worker và đường tải có kiểm soát tương ứng; không dựa duy nhất vào gateway hoặc private network.
- **Mechanism giữ quyền tối thiểu.** DB/storage role giới hạn, runtime không đổi IAM/PAP policy; đường hỗ trợ phải có danh tính, phạm vi và audit.
- **Fail secure và policy version.** `UNKNOWN/ERROR` không tự thành `ALLOW`; cache có ngữ cảnh/TTL; rollout không làm phiên bản mới cấp quyền ngoài ý muốn.
- **Kiểm chứng đầy đủ.** Một phản hồi HTTP bị từ chối không đủ nếu đã enqueue job, tạo grant hoặc phát link tải; cần đối soát side effect.

**Câu hỏi mở:** Nếu chuyển toàn bộ rule vào PDP mà vẫn để worker giữ DB superuser, liệu đã tách policy khỏi mechanism an toàn chưa? Hãy giải thích việc **PDP có thể quyết định đúng nhưng một cơ chế thực thi quyền rộng vẫn tạo đường đi vòng**, và đề xuất biện pháp bổ sung ở worker/DB/storage.

## 21. Checklist trước khi duyệt thiết kế

- [ ] Đã tách rõ **policy nói điều kiện được phép** và **mechanism thực thi/chặn hành động**?
- [ ] Đã xác định tài sản, chủ thể, action, resource, context và trust boundary cho từng use case quan trọng?
- [ ] Các role, tenant, owner, classification, approval đều đến từ nguồn có thẩm quyền, không tin header tự khai?
- [ ] PAP/nguồn policy có quyền quản trị riêng, version và cơ chế phê duyệt phù hợp?
- [ ] PDP/evaluator có ngữ nghĩa kết hợp rule, mặc định và kết quả lỗi được mô tả rõ?
- [ ] PEP kiểm tra `VALID_ALLOW` đúng chủ thể, hành động, tài nguyên, ngữ cảnh và hiệu lực trước thao tác?
- [ ] UI/gateway không được coi là kiểm soát cuối cho quyền nghiệp vụ theo đối tượng?
- [ ] Mọi đường API, gRPC, worker, queue, storage, admin, backup và download đều có enforcement hoặc capability thích hợp?
- [ ] DB/storage/KMS/IAM dùng quyền tối thiểu để một lỗi use case không mặc nhiên thành toàn quyền?
- [ ] Policy evaluator không tự sinh tác dụng phụ trái hợp đồng; PEP không bỏ qua obligations bắt buộc?
- [ ] Một action `read` không tự được tái sử dụng thành `share`, `export`, `delete`?
- [ ] Cache quyết định được gắn với policy version, resource/action/context hoặc có invalidation đúng; thu hồi quyền được xác định?
- [ ] Tác vụ bất đồng bộ phân biệt quyền tạo, thực thi và tải, không tin cờ `authorized` cũ?
- [ ] TOCTOU được xử lý bằng phiên bản, transaction, kiểm tra tại điểm ghi hoặc cơ chế thích hợp?
- [ ] `DENY`, `UNKNOWN`, `ERROR`, timeout và policy bundle không hợp lệ không mở đường cho thao tác nhạy cảm?
- [ ] Các service có cách xử lý version skew và rollout/rollback policy an toàn?
- [ ] Thay đổi policy có owner, review, test, artifact version, audit và SoD khi cần?
- [ ] Shadow policy chỉ quan sát, không tự tham gia cấp quyền khi chưa phê duyệt?
- [ ] Có test độc lập cho policy, contract, mechanism, integration và đường bypass đầu cuối?
- [ ] Đã đo performance/availability và xem common-mode failure khi nhiều lớp dùng chung evaluator?
- [ ] ADR ghi lựa chọn, đánh đổi, rủi ro còn lại, chủ sở hữu và điều kiện xem xét lại?

**Điểm cần nhớ:** Trong *modularity và layering*, **tách policy khỏi mechanism** không phải chỉ chuyển các câu `if` sang một file hoặc dựng một PDP riêng. Đó là phân biệt **ai định nghĩa quy tắc, ai cung cấp dữ kiện, ai quyết định và ai thực sự có thể ngăn hành động**. Hãy giữ các quy tắc đủ rõ để kiểm thử và thay đổi, nhưng đồng thời đặt enforcement ở mọi đường đi thực tế, bảo vệ nguồn thuộc tính, giới hạn quyền hạ tầng và xử lý lỗi theo hướng an toàn. Một kiến trúc tốt cho phép **đổi chính sách mà không phá cơ chế thực thi**, và thay cơ chế hạ tầng mà không âm thầm đổi ý nghĩa của quyền truy cập.
