# Lưu bằng chứng — Ghi nhận và bảo toàn căn cứ trong vòng đời phân quyền

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mỗi yêu cầu truy cập có thể được mô tả bằng **subject – action – resource – context**. Hệ thống xác thực chủ thể, thu thập thuộc tính, đánh giá RBAC/ABAC hoặc quyền theo đối tượng, rồi **thực thi** quyết định tại server. Để kiểm toán, điều tra sự cố, chứng minh việc thu hồi quyền và cải thiện chính sách, hệ thống cần **lưu bằng chứng** về những bước quan trọng của vòng đời này.

**Lưu bằng chứng** không đồng nghĩa với việc ghi toàn bộ request vào log. Bằng chứng cần **đủ để tái dựng câu chuyện quyền truy cập**, có nguồn gốc và thời điểm rõ ràng, được bảo vệ khỏi sửa đổi trái phép, nhưng không tiết lộ thêm token, dữ liệu khách hàng hay thuộc tính nhạy cảm. Một dòng log “access allowed” không đủ để biết quyền được cấp theo chính sách nào, trên tài nguyên nào, ở tenant nào và thao tác thực tế đã thành công hay chưa.

## 1. Bằng chứng phân quyền là gì?

Trong ngữ cảnh authorization, **bằng chứng** là tập hợp những dữ liệu và dấu vết đáng tin được giữ lại để hỗ trợ các câu hỏi:

- **Ai** đã đưa ra yêu cầu? Principal đã được xác thực bằng nguồn nào, actor có hành động thay mặt ai không?
- **Yêu cầu gì?** Action cụ thể là `document:read`, `invoice:approve` hay `member:grant-role`?
- **Đối tượng nào?** Resource và tenant thực tế được server xác định là gì?
- **Căn cứ nào dẫn tới kết quả?** Policy version, loại quyền/quan hệ, dữ liệu ngữ cảnh quan trọng hoặc mã lý do.
- **PDP quyết định gì?** `Permit`, `Deny`, `NotApplicable` hay `Indeterminate`?
- **PEP đã làm gì?** Chặn, cho đi tiếp, áp dụng nghĩa vụ hay kết thúc với lỗi?
- **Nghiệp vụ thực tế ra sao?** Dữ liệu có được đọc, grant có được ghi, giao dịch có commit hay bị rollback?
- **Có thể kiểm tra lại không?** Sự kiện có tương quan, có thứ tự hợp lý, được lưu đầy đủ và khó bị sửa/xóa không?

Các câu trả lời này giúp **giải trình**, nhưng không tự bảo đảm “hành động chắc chắn hợp pháp” hoặc “quyết định chắc chắn đúng”. Audit log do chính thành phần bị xâm nhập tạo ra có thể sai hoặc bị bỏ qua; vì vậy độ tin cậy của bằng chứng phụ thuộc cả kiến trúc ghi nhận, kiểm soát truy cập và cơ chế bảo vệ tính toàn vẹn.

### Phân biệt bốn lớp dữ liệu

| Lớp | Ví dụ | Mục tiêu | Giới hạn |
| --- | --- | --- | --- |
| **Dấu vết xác thực** | Phiên/token đã được kiểm tra; principal ID; mức xác thực | Biết nguồn danh tính | Token hợp lệ chưa chứng minh có quyền |
| **Bằng chứng quyết định** | Action, resource ID, policy version, `Permit`/`Deny`, reason code | Giải thích quyết định của PDP | `Permit` chưa chứng minh thao tác đã thực hiện |
| **Bằng chứng thực thi** | PEP cho qua hay chặn; nghĩa vụ có được đáp ứng | Chứng minh hệ thống thực thi chính sách | Cho qua chưa đồng nghĩa giao dịch hoàn tất |
| **Bằng chứng nghiệp vụ** | Grant được tạo, hóa đơn được duyệt, bản ghi có version mới | Đối chiếu tác động thực tế | Không thay thế bản ghi quyết định phân quyền |

Một yêu cầu có thể nhận `Permit`, sau đó thất bại vì điều kiện giao dịch thay đổi. Nếu chỉ lưu “Permit”, người điều tra có thể kết luận sai rằng hóa đơn đã được duyệt. Ngược lại, có giao dịch thành công nhưng không tìm thấy dấu vết PEP là dấu hiệu cần kiểm tra, không thể mặc định “authorization đã diễn ra”.

## 2. Bằng chứng đi theo vòng đời authorization thế nào?

Một chuỗi xử lý minh họa:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as PEP / API
    participant I as PIP / Kho thuộc tính
    participant D as PDP
    participant B as Nghiệp vụ / DB
    participant L as Audit pipeline
    C->>P: Request + session/token
    P->>P: Xác thực, cấp requestId
    P->>I: Tải subject, resource, tenant, context
    I-->>P: Thuộc tính và version
    P->>D: Authorization request
    D-->>P: Effect, reason, policy version
    P->>L: Decision event
    alt Deny / Indeterminate / NotApplicable
        P->>L: Enforcement denied event
        P-->>C: Response không cấp quyền
    else Permit
        P->>B: Thực hiện có guard / transaction
        B-->>P: Committed hoặc rolled back
        P->>L: Outcome event
        P-->>C: Response tương ứng
    end
```

**PEP (Policy Enforcement Point)** chịu trách nhiệm dừng hành động nếu không có `Permit` hợp lệ; **PDP (Policy Decision Point)** đánh giá policy; **PIP (Policy Information Point)** cung cấp thuộc tính và quan hệ từ nguồn tin cậy; **PAP (Policy Administration Point)** quản lý chính sách và phiên bản. Audit pipeline nhận các sự kiện và bảo vệ chúng theo yêu cầu của hệ thống.

Không bắt buộc triển khai mỗi hộp trong sơ đồ thành một service riêng. Điều bắt buộc là **ranh giới trách nhiệm có thể quan sát**, và không để một log từ PDP thay thế hoàn toàn bằng chứng rằng PEP đã chặn/thực thi hành động.

### Một ví dụ theo thời gian

Giả sử Alice gọi API duyệt hóa đơn `invoice_27` thuộc tenant `org_a`:

1. 09:00:00 — Server xác minh phiên, gắn `actorId=usr_alice` và `requestId=req_501`.
2. 09:00:00 — PIP lấy role approver, tenant, trạng thái hóa đơn, số tiền, hạn mức và người tạo từ nguồn có thẩm quyền.
3. 09:00:01 — PDP trả `Permit` theo `invoice-approve-policy@v7` với mã lý do `APPROVAL_WITHIN_LIMIT`.
4. 09:00:01 — PEP chuẩn bị cập nhật với điều kiện hóa đơn vẫn là `submitted`, tenant đúng và version chưa đổi.
5. 09:00:01 — DB commit thay trạng thái sang `approved` và ghi event `INVOICE_APPROVAL_COMMITTED`.

Ba sự kiện có quan hệ nhưng khác nhau: **yêu cầu**, **quyết định** và **kết quả thực thi**. Nếu ở bước 4 có người khác đã duyệt hóa đơn trước, outcome phải là `CONFLICT/ROLLED_BACK` dù quyết định `Permit` ban đầu không sai tại thời điểm đánh giá.

## 3. Nên lưu những trường nào?

Một **audit event schema** nên được thiết kế theo mức độ cần thiết, ổn định giữa các service và có version. Những nhóm trường thường hữu ích:

| Nhóm | Trường minh họa | Giá trị khi điều tra |
| --- | --- | --- |
| Định danh sự kiện | `eventId`, `schemaVersion`, `eventType` | Chống nhầm lẫn bản ghi và phân biệt phiên bản schema |
| Tương quan | `requestId`, `traceId`, `operationId` | Nối quyết định với thực thi/DB ở nhiều service |
| Thời gian | `occurredAt`, `recordedAt` | Biết thời điểm hành động và thời điểm hệ thống nhận log |
| Chủ thể | `actorId`, `principalType`, `delegatedSubjectId` nếu có | Phân biệt người gọi, service account và ủy quyền |
| Yêu cầu | `action`, `resourceType`, `resourceId` | Truy ra hành động cụ thể trên đối tượng cụ thể |
| Phạm vi | `resourceTenantId`, `authorizationScope` | Phát hiện sai phạm vi tenant/project |
| Quyết định | `decisionEffect`, `reasonCode` | Xác định `Permit`, `Deny`, `Indeterminate`... |
| Chính sách | `policyId`, `policyVersion` hoặc digest | Truy ra tập quy tắc được dùng tại thời điểm đó |
| Thuộc tính liên quan | Tên nguồn, version/etag, vài mệnh đề đã xác minh | Biết căn cứ đủ mới hay không mà không lưu toàn bộ dữ liệu |
| Thực thi | `enforcement`, `outcome`, `resourceVersionAfter` | Phân biệt được phép, bị chặn và giao dịch đã commit |
| Môi trường | `service`, `instanceId` nếu cần, `environment` | Xác định đường xử lý và phạm vi ảnh hưởng của sự cố |

Không phải mọi trường đều bắt buộc cho mọi loại event. Ví dụ sự kiện `UNAUTHENTICATED` có thể chưa có principal ID; `NOT_FOUND` có thể chưa có resourceTenantId. **Không được bịa giá trị thay thế** hoặc ghi thông tin caller không được phép biết vào phản hồi chỉ để đủ schema.

### Hành động, phạm vi và quyết định phải là dữ liệu từ server

Một log chứa `role=admin` do client gửi không chứng minh actor là admin. Bằng chứng chỉ có ý nghĩa khi trường quyền được truy xuất từ nguồn có thẩm quyền, sau khi xác thực. `tenantId` dùng trong audit nên là tenant **thực tế của resource**, không đơn thuần là tenant caller truyền trong query parameter.

Để điều tra việc chia sẻ, cần phân biệt **người cấp quyền (actor)**, **người nhận quyền (grantee)** và **tài nguyên**. Với service-to-service/delegation, có thể cần cả workload identity, actor khởi tạo và subject được đại diện theo mô hình ủy quyền đã phê duyệt.

## 4. Ví dụ audit event: quyết định và kết quả là hai bản ghi

Giả sử ứng dụng nhận yêu cầu `document:share` từ owner của tài liệu trong tenant A. **Ví dụ JSON sau chỉ mang dữ liệu minh họa**, không phải sự kiện thực:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_1001",
  "eventType": "AUTHORIZATION_DECIDED",
  "requestId": "req_501",
  "occurredAt": "2026-11-28T09:00:01Z",
  "actorId": "usr_alice",
  "principalType": "user",
  "action": "document:share",
  "resourceType": "document",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "decisionEffect": "Permit",
  "reasonCode": "OWNER_ALLOWED_TO_SHARE_VIEW",
  "policyId": "document-share",
  "policyVersion": "v4",
  "attributeVersions": {
    "actorMembership": 12,
    "documentAuthorization": 8
  },
  "decisionSource": "PDP",
  "fromCache": false
}
```

Sau khi PEP kiểm tra điều kiện ghi trong transaction, một event khác phản ánh kết quả:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_1002",
  "eventType": "AUTHORIZATION_ENFORCED",
  "requestId": "req_501",
  "occurredAt": "2026-11-28T09:00:02Z",
  "actorId": "usr_alice",
  "action": "document:share",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "enforcement": "EXECUTED",
  "outcome": "COMMITTED",
  "granteeId": "usr_bob",
  "grantedPermission": "view",
  "grantId": "grant_93",
  "resourceAuthorizationVersionAfter": 9
}
```

**Vì sao không chỉ ghi `"success": true`?** Vì `Permit`, `EXECUTED`, `COMMITTED` và HTTP `2xx` biểu đạt các lớp khác nhau. Một bản ghi có thể cho biết PDP `Permit` nhưng PEP từ chối do nghĩa vụ bắt buộc chưa đáp ứng; hoặc PEP cho vào transaction nhưng DB rollback. Tách event giúp tái dựng chính xác.

**Mã lý do nội bộ** nên là các giá trị chuẩn hóa (ví dụ `TENANT_MISMATCH`, `MISSING_SHARE_PERMISSION`, `PIP_UNAVAILABLE`). Không ghi nguyên biểu thức chính sách chứa secret/PII vào event; nếu cần đối chiếu chính xác nội dung policy, lưu **version/digest** và giữ artifact chính sách trong kho được kiểm soát.

## 5. Lưu bằng chứng thuộc tính mà không lưu quá nhiều dữ liệu

Với **ABAC** và **ReBAC**, quyết định có thể phụ thuộc dữ liệu thay đổi: role, membership, ACL, owner, phân loại, đường quan hệ từ tài liệu đến project, MFA hoặc thời điểm. Có hai nguy cơ đối lập:

1. **Lưu quá ít:** Không thể giải thích vì sao quyết định được `Permit`.
2. **Lưu quá nhiều:** Log trở thành kho chứa token, thông tin cá nhân, bí mật doanh nghiệp và dữ liệu đa tenant.

Chọn mức lưu theo chính sách kiểm toán:

| Thông tin cần đối chiếu | Cách lưu thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| Vai trò đã xét | Role code và **scope/assignment version** nếu được phép | Dump toàn bộ tài khoản, nhóm và quyền không liên quan |
| Ranh giới tenant | ID tenant thực tế + source/version | Ghi tất cả tenant mà subject tham gia |
| Chủ sở hữu resource | `ownerMatched=true/false`, hoặc owner ID khi cần và được phép | Lộ owner trong response cho caller không được biết |
| ACL / quan hệ | `aclVersion`, `relationshipRevision`, mã loại quan hệ đã áp dụng | Dump mọi ACL của dự án vào mỗi request |
| Xác thực tăng cường | `mfaSatisfied=true`, assurance level, thời điểm hết hạn nếu cần | Access token, OTP, recovery code hoặc session secret |
| Điều kiện thời gian | Dấu thời gian server, chính sách và time-window ID | Dùng thời gian client tự khai làm nguồn sự thật |
| Hạn mức phê duyệt | Mã lý do và phiên bản hạn mức; số tiền nếu thật sự cần và được phân loại | Ghi chi tiết tài chính nhạy cảm đại trà |

**Chỉ lưu ID/version không phải lúc nào đủ để tái dựng quyết định.** Nếu bản ghi nguồn bị thay đổi hoặc xóa, ID và version không còn truy được snapshot cũ. Với action rủi ro cao, hãy cân nhắc giữ **ảnh chụp tối thiểu đã được ẩn/redact**, bản ghi lịch sử bất biến có kiểm soát, hoặc dấu băm gắn với artifact được bảo toàn riêng. Cần xác định rõ mức tái hiện mong muốn, chi phí và giới hạn quyền riêng tư.

### Gắn provenance (nguồn gốc) vào dữ liệu quyết định

Một attribute đáng tin không chỉ có giá trị mà còn có **nguồn** và **độ tươi**. Ví dụ:

```text
membership.role = "approver"
membership.source = "membership-db"
membership.revision = 42
membership.fetchedAt = 09:00:00.400Z
resource.tenantId = "org_a"
resource.source = "invoice-repository"
resource.revision = 7
```

Log không nhất thiết phải chứa tất cả các giá trị này, nhưng hệ thống cần một cách đáng tin để biết policy đã dùng **nguồn nào**, bản ghi mới đến đâu và có bị cache/đồng bộ chậm không. Đặc biệt với quyết định `Permit` sau khi quyền bị thu hồi, `fromCache` và phiên bản thuộc tính có thể là dấu vết điều tra trọng yếu.

## 6. Tính toàn vẹn của bằng chứng: không chỉ là append một dòng log

Một bằng chứng kiểm toán chỉ có giá trị khi bảo vệ được trước **sửa, xóa, giả mạo và mất sự kiện** trong mô hình đe dọa của hệ thống.

Các kiểm soát nên cân nhắc:

- **Append-only/WORM:** giới hạn khả năng sửa hoặc xóa bản ghi đã ghi; WORM (write once, read many) là một lớp kiểm soát, không phải cam kết không thể bị thay đổi trong mọi tình huống.
- **Tách quyền:** API nghiệp vụ được **ghi sự kiện**, nhưng không mặc nhiên có quyền sửa lịch sử hoặc thay chính sách lưu giữ. Tài khoản vận hành và người xem log cũng cần least privilege.
- **Mã hóa và kiểm soát truy cập:** bảo vệ dữ liệu khi truyền và khi lưu, hạn chế quyền xem theo vai trò/tenant.
- **Dấu băm, chữ ký hoặc hash chain:** hỗ trợ phát hiện sửa đổi sau khi đã ghi; cần quản lý khóa, điểm neo tin cậy và kiểm tra định kỳ.
- **Sao lưu/phục hồi và chống mất dữ liệu:** lưu ở nơi có độ bền phù hợp, giám sát hàng đợi, retry có idempotency và cảnh báo khi event không vào được kho.
- **Đồng bộ thời gian:** dùng đồng hồ server được quản lý, lưu cả `occurredAt` và `recordedAt` khi cần; không coi chỉ timestamp là bảo đảm thứ tự tuyệt đối.
- **Schema version:** parser và quy trình kiểm toán phải biết cách đọc event cũ khi schema thay đổi.

### Hash chain có chứng minh “log không bị giả” không?

Một chuỗi `hash_i = H(hash_(i-1) || canonical(event_i))` có thể giúp **phát hiện thay đổi chuỗi** khi hash gốc/điểm neo đã được giữ ở nơi độc lập, thứ tự ghi là xác định và thuật toán canonicalization nhất quán. Tuy nhiên:

- Nếu kẻ tấn công có quyền **ghi lại toàn bộ chuỗi và điểm neo**, họ có thể tính chuỗi mới.
- Nếu sự kiện **chưa từng được sinh ra**, một hash chain vẫn có thể nhất quán dù thiếu sự kiện đó.
- Nếu đồng hồ bị sai hoặc producer giả mạo actor, hash không tự xác minh thông tin là đúng.

Vì vậy, hash, chữ ký, WORM, vận hành tách quyền, quan sát sự kiện mất, và kiểm tra chéo với DB/outbox là **các lớp bổ trợ**, không thay thế nhau.

## 7. Quyền riêng tư, phạm vi tenant và thời gian lưu

Audit log thường chứa **thông tin định danh và dấu vết hành vi**, đôi khi còn nhạy cảm hơn một bản ghi nghiệp vụ đơn lẻ vì có khả năng tổng hợp nhiều hoạt động.

### Lưu tối thiểu theo mục đích

Không ghi nguyên:

- Access token, refresh token, API key, session cookie, mật khẩu, OTP, secret hay bearer link chia sẻ.
- Toàn bộ request/response body chứa tài liệu, dữ liệu khách hàng, ghi chú nội bộ hoặc dữ liệu nhạy cảm.
- Payload policy/phần chi tiết ACL không cần thiết chỉ để giải thích một `Deny`.
- Thông tin người nhận hoặc IP/thiết bị ở mức độ chi tiết vượt nhu cầu đã được phê duyệt.

Thay bằng **ID nội bộ, mã loại, phiên bản, kết quả kiểm tra, dữ liệu đã che bớt**, hoặc giữ chứng cứ chi tiết trong kho phân quyền bảo vệ riêng khi thật sự cần.

### Không để audit vượt ranh giới tenant

Nếu hệ thống phục vụ nhiều tenant, việc một người dùng ở tenant A được xem log của tenant B cũng là **lỗ hổng phân quyền**. Hãy kiểm tra quyền của **người đọc audit** tương tự mọi resource khác, bao gồm scope, action, mục đích truy cập và chính sách hỗ trợ vận hành.

Ngay cả khi lưu trữ tập trung, API tìm kiếm audit không được nhận `tenantId` từ client làm bằng chứng được xem tenant đó. Khi một admin bị thu hồi quyền, các truy vấn audit qua session/cache cũng phải phản ánh thay đổi.

### Retention và xóa dữ liệu

Không có một thời hạn lưu bằng chứng phù hợp cho mọi sản phẩm. Chính sách lưu giữ cần xác định theo **mục đích kiểm toán, mức rủi ro, yêu cầu pháp lý/hợp đồng được xác nhận, quyền riêng tư và chi phí**. Nên mô tả:

1. Loại sự kiện nào phải giữ và ở mức chi tiết nào.
2. Thời hạn lưu, nơi lưu, vùng địa lý và quyền truy cập.
3. Cơ chế lưu giữ đặc biệt khi đang điều tra theo quy trình hợp lệ.
4. Cách xóa/hủy an toàn khi hết hạn, kể cả bản sao và index, theo chính sách áp dụng.
5. Cách kiểm tra rằng dữ liệu đã xóa không còn được tìm thấy qua bản sao phân tích không được quản lý.

Một kho WORM hoặc cơ chế giữ bằng chứng không mặc nhiên cho phép bỏ qua nghĩa vụ bảo vệ dữ liệu; xung đột giữa yêu cầu lưu giữ và xóa cần được giải quyết trong thiết kế và chính sách vận hành.

## 8. Độ tin cậy khi ghi sự kiện: audit thành công hay thất bại?

**Bằng chứng có thể bị mất** nếu producer crash, message broker tạm lỗi hoặc hệ thống ghi log quá tải. Không nên chỉ gọi hàm ghi log không chờ kết quả rồi mặc định đã có bằng chứng.

| Cách ghi | Ưu điểm | Rủi ro / cách xử lý |
| --- | --- | --- |
| Ghi đồng bộ trước khi thực thi | Dễ biết đã nhận event ở mức xác định | Có thể làm tăng latency; vẫn cần đảm bảo bền vững và outcome sau commit |
| Ghi async sau response | Tăng thông lượng | Crash có thể mất event; cần retry, queue bền vững và giám sát |
| Transactional outbox | Event được ghi cùng transaction nghiệp vụ trong DB | Cần consumer xuất event, idempotency, xử lý gửi trùng và theo dõi backlog |
| Audit pipeline tập trung | Chính sách truy cập/retention thống nhất | Không tự bảo đảm producer luôn sinh đủ event |

### Chọn hành vi fail-safe theo mức rủi ro

Với `document:read` thông thường, hệ thống có thể cho phép theo `Permit` rồi ghi audit qua hàng đợi bền vững theo chính sách, nếu yêu cầu audit cho phép. Với action cực kỳ nhạy cảm như `policy:edit`, `member:grant-admin` hoặc `payment:approve`, một chính sách có thể yêu cầu **bằng chứng tối thiểu đã được ghi bền vững hoặc nhận bởi hệ thống tin cậy trước khi tiếp tục**; nếu không bảo đảm, từ chối/trả lỗi an toàn.

Không có quy tắc “mọi lỗi audit đều bắt buộc chặn toàn hệ thống” cho mọi use case. Nhưng **không được tuyên bố đã ghi audit** khi thư viện chỉ nhận event trong bộ nhớ hoặc gửi best-effort chưa xác nhận.

Nếu event được đưa vào outbox trong giao dịch, cần phân biệt thời điểm **bản ghi outbox đã commit** với thời điểm **event đã xuất tới kho audit**. Khi retry, `eventId` ổn định và consumer idempotent giúp tránh đếm sai nhiều bản ghi là nhiều hành động.

## 9. Ví dụ TypeScript: tạo evidence tối thiểu tại PEP

Ví dụ dưới đây dùng API `invoice:approve` theo **chính sách giả định**: actor phải là approver của đúng tenant, hóa đơn `submitted`, không được tự duyệt hóa đơn do mình tạo, số tiền không vượt hạn mức và MFA đủ mới nếu chính sách yêu cầu. Phần kiểm tra RBAC/ABAC được thực hiện bởi PDP; PEP chỉ tiếp tục nếu nhận `Permit` hợp lệ.

### Định nghĩa event có kiểu và không nhận field đặc quyền từ client

```ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";
type Enforcement = "BLOCKED" | "EXECUTED";
type Outcome = "COMMITTED" | "ROLLED_BACK" | "NOT_EXECUTED";

type DecisionEvidence = {
  schemaVersion: 1;
  eventId: string;
  eventType: "AUTHORIZATION_DECIDED";
  requestId: string;
  occurredAt: string;
  actorId: string;
  action: "invoice:approve";
  resourceId: string;
  resourceTenantId: string;
  effect: Effect;
  reasonCode: string;
  policyVersion: string | null;
  inputVersion: number | null;
};

type EnforcementEvidence = {
  schemaVersion: 1;
  eventId: string;
  eventType: "AUTHORIZATION_ENFORCED";
  requestId: string;
  occurredAt: string;
  actorId: string;
  action: "invoice:approve";
  resourceId: string;
  resourceTenantId: string;
  enforcement: Enforcement;
  outcome: Outcome;
  resourceVersionAfter: number | null;
};

interface EvidenceStore {
  append(
    event: DecisionEvidence | EnforcementEvidence
  ): Promise<void>;
}

function decisionEvent(
  requestId: string,
  actorId: string,
  invoice: { id: string; tenantId: string; authzVersion: number },
  d: { effect: Effect; reasonCode: string; policyVersion?: string }
): DecisionEvidence {
  return {
    schemaVersion: 1,
    eventId: cryptoRandomEventId(), // CSPRNG / định danh server
    eventType: "AUTHORIZATION_DECIDED",
    requestId,
    occurredAt: new Date().toISOString(), // đồng hồ server
    actorId,
    action: "invoice:approve",
    resourceId: invoice.id,
    resourceTenantId: invoice.tenantId,
    effect: d.effect,
    reasonCode: d.reasonCode,
    policyVersion: d.policyVersion ?? null,
    inputVersion: invoice.authzVersion,
  };
}
```

`cryptoRandomEventId` là một hàm **minh họa**, không phải hàm TypeScript chuẩn. Trong sản phẩm thật, sự kiện có thể có thêm `traceId`, source revision và identity của service. Bản ghi phải có schema validation khi ghi; hệ thống không được cho client tự gắn `effect: "Permit"` hoặc `actorId` vào bằng chứng.

### Quy trình endpoint và bảo đảm không làm sai lịch sử

Giả mã tích hợp:

```ts
// Các hàm request, repo, PDP, audit và transaction là điểm tích hợp.
const principal = await requireAuthenticatedPrincipal(request);
if (!principal) {
  return safeNoAccessResponse();
}
const invoice = await invoiceRepository.loadFromTrustedStore(
  request.params.invoiceId
);
if (!invoice) {
  return safeNoAccessResponse();
}

const requestId = trustedRequestId(request);
const decision = await pdp.evaluate({
  subjectId: principal.id,
  action: "invoice:approve",
  resourceId: invoice.id,
  resourceTenantId: invoice.tenantId,
  context: serverVerifiedContext(request),
});

await evidenceStore.append(
  decisionEvent(requestId, principal.id, invoice, decision)
);

if (decision.effect !== "Permit") {
  await evidenceStore.append({
    schemaVersion: 1,
    eventId: cryptoRandomEventId(),
    eventType: "AUTHORIZATION_ENFORCED",
    requestId,
    occurredAt: new Date().toISOString(),
    actorId: principal.id,
    action: "invoice:approve",
    resourceId: invoice.id,
    resourceTenantId: invoice.tenantId,
    enforcement: "BLOCKED",
    outcome: "NOT_EXECUTED",
    resourceVersionAfter: null,
  });
  return safeDeniedResponse(decision.effect);
}

// Nghiệp vụ ghi phải có guard kiểm tra đúng tenant, role đang hiệu lực,
// trạng thái hóa đơn và version; cần transaction/outbox theo thiết kế.
const result = await approveInvoiceWithGuardAndOutbox({
  actorId: principal.id,
  invoiceId: invoice.id,
  tenantId: invoice.tenantId,
  expectedVersion: invoice.authzVersion,
  requestId,
});

return result.committed
  ? safeApprovedResponse()
  : safeConflictResponse();
```

Trong giả mã, `approveInvoiceWithGuardAndOutbox` **phải tự ghi bằng chứng outcome cùng transaction hoặc một cơ chế có bảo đảm tương đương**; nếu chỉ ghi `Permit` rồi trả thành công, ví dụ sẽ không ghi nhận được trạng thái thực thi khi transaction thất bại. Với một thao tác bị từ chối, nếu yêu cầu kiểm toán bắt buộc ghi bền vững trước khi trả response, cần xử lý lỗi `evidenceStore.append` theo đúng chính sách.

Đoạn code **không phải endpoint có thể chạy độc lập**: các hàm, thư viện, kiểu dữ liệu `request` và cơ chế transaction chưa được định nghĩa. Việc xử lý exception của PDP/PIP cũng phải chuyển thành `Indeterminate` hoặc lỗi an toàn, **không để một exception làm nhánh thực thi mặc định thành Permit**.

### Nên đặt bằng chứng ở đâu trong giao dịch?

Giả sử cập nhật trạng thái hóa đơn và event outcome sử dụng cùng DB:

```text
BEGIN TRANSACTION
  1. Kiểm tra điều kiện role/tenant và trạng thái hiện tại với guard đáng tin
  2. UPDATE invoice SET status = approved, version = version + 1
     WHERE tenant_id = ? AND id = ? AND status = submitted AND version = ?
  3. Nếu số dòng cập nhật != 1: ROLLBACK, không báo COMMITTED
  4. INSERT audit_outbox(eventId, requestId, outcome=COMMITTED, ...)
COMMIT

Sau commit:
  Worker xuất outbox -> audit store, retry idempotent theo eventId
```

Đây là **khung ý tưởng**, chưa phải SQL hoàn chỉnh. Guard phải kiểm tra **mọi điều kiện bảo mật có thể thay đổi đồng thời**; điều kiện `status/version` đơn thuần không đủ nếu role bị thu hồi trong lúc ghi. Có thể cần khóa/đọc quyền phù hợp, phiên bản grant hoặc một cơ chế bảo đảm tính nhất quán của quyền và tài nguyên.

## 10. Bằng chứng khi Deny, Indeterminate và cache quyết định

### Khi `Deny` hoặc `NotApplicable`

PEP không thực thi action. Bản ghi nên chứa effect, action, resource/scope có thể ghi an toàn và mã lý do nội bộ. **Không** tiết lộ ACL, owner, danh sách role hoặc tenant khác trong response của người gọi không đủ quyền.

### Khi `Indeterminate` hoặc thiếu thuộc tính

Nếu không tải được ACL, membership, classification hay policy, PDP có thể trả `Indeterminate`. Lưu `reasonCode` như `PIP_TIMEOUT`, `REQUIRED_ATTRIBUTE_MISSING` hoặc `POLICY_EVALUATION_ERROR`, kèm nguồn lỗi và policy version nếu biết. Không đặt `Deny` như một nhãn kỹ thuật duy nhất nếu tổ chức cần phân biệt **bị từ chối hợp lệ** với **không thể đánh giá**; nhưng tại PEP vẫn **không thực thi** cả hai.

### Khi quyết định đến từ cache

Một `Permit` lấy từ decision cache vẫn phải được **gắn với request thực tế** và thời điểm hiện tại. Bản ghi có thể thêm `fromCache=true`, cache key digest an toàn, thời điểm hết hạn và version chính sách/dữ liệu mà cache đại diện, nếu thực sự giúp điều tra. Không ghi token hay khóa chứa thông tin nhạy cảm nguyên dạng.

Một `Permit` từng hợp lệ không thể biện minh cho truy cập sau khi đã thu hồi quyền. Nếu cache chưa được vô hiệu hóa hoặc metadata nguồn không đủ mới, audit có thể giúp **phát hiện**, nhưng không thể “hợp thức hóa” một quyết định sai. Thiết kế cache vẫn phải bảo đảm TTL/version/invalidation theo độ trễ thu hồi đã cam kết.

## 11. Đối chiếu bằng chứng theo sự kiện, không chỉ theo lời ghi

Khi điều tra một lần thay role, các nguồn cần đối chiếu có thể bao gồm:

1. Audit `AUTHORIZATION_DECIDED` của `member:grant-role`.
2. Audit `AUTHORIZATION_ENFORCED` và event thay assignment.
3. Bản ghi lịch sử role/membership (hoặc version) trước và sau.
4. Phiên bản policy đã áp dụng và dấu vết thay đổi chính sách qua PAP.
5. Dữ liệu outbox, thời gian chuyển qua queue và sự kiện commit thực tế.

Nếu audit tuyên bố `COMMITTED` nhưng DB không có thay đổi tương ứng, cần kiểm tra event trùng, rollback, lỗi đồng bộ hoặc log giả mạo. Nếu DB có thay đổi nhưng thiếu mọi event PEP/PDP, cũng cần kiểm tra đường gọi chưa được instrument, sửa DB trực tiếp hoặc pipeline mất sự kiện.

**Tương quan không đồng nghĩa thứ tự tuyệt đối:** event từ nhiều service có thể đến không theo thứ tự timestamp. `requestId`, `eventId`, `operationId`, version của đối tượng và thông tin transaction thường đáng tin hơn việc sắp xếp chỉ bằng timestamp; nếu cần trật tự toàn cục, phải có cơ chế thứ tự được thiết kế riêng.

## 12. Ma trận kiểm thử việc lưu bằng chứng

Kiểm thử không chỉ hỏi “có log hay không” mà còn đánh giá **độ đúng, độ đầy đủ, độ bền và giới hạn rò rỉ**:

| Tình huống | Kỳ vọng |
| --- | --- |
| `viewer` đọc tài liệu được phép | Có dấu vết quyết định phù hợp, đúng subject/action/resource |
| `viewer` cố `document:share` | `Deny` được lưu, không có event `COMMITTED` và không có ACL mới |
| User tenant A yêu cầu tài nguyên tenant B | Không cấp quyền; audit xác định phạm vi thực tế khi được phép ghi; response không lộ tenant B |
| Token hợp lệ nhưng user không có role | Không biến xác thực thành quyền; reasonCode phản ánh thiếu quyền |
| PIP timeout hoặc thuộc tính quan trọng thiếu | `Indeterminate`/mã lỗi phù hợp, không `Permit`, có thông tin nguồn lỗi tối thiểu |
| PDP `Permit` nhưng transaction rollback | Có thể đối chiếu `Permit` với `ROLLED_BACK`/không có commit |
| Role bị thu hồi trong lúc ghi | Guard ngăn update trái quyền; outcome không báo `COMMITTED` sai |
| Đã lưu `Permit` ở cache trước khi thu hồi | Audit phản ánh nguồn cache/version và hệ thống không vượt độ trễ thu hồi được phép |
| Policy thay từ v3 sang v4 | Event mới gắn policy version mới; artifact version cũ có thể đối chiếu |
| Actor là service được ủy quyền | Phân biệt workload, actor và subject được đại diện khi policy yêu cầu |
| Queue gửi trùng một event | Consumer idempotent; không diễn giải thành hai thao tác nghiệp vụ |
| Queue/audit store bị lỗi tạm | Có retry/durable outbox hoặc hành vi fail-safe theo policy; cảnh báo sự kiện tồn đọng |
| Event bị sửa trong kho hoặc thiếu một đoạn chuỗi | Kiểm soát toàn vẹn và đối chiếu phát hiện trong phạm vi đe dọa đã định |
| Request chứa access token/PII trong payload | Không xuất token và dữ liệu nhạy cảm sang audit |
| Admin tenant A tìm audit tenant B | Từ chối trừ quyền đặc biệt được phê duyệt; không trả kết quả chéo tenant |
| Log được đọc qua API export | Endpoint audit/export kiểm tra quyền riêng, không bypass bằng ID |
| Schema audit nâng từ v1 lên v2 | Có thể đọc event cũ và mới; nhận biết trường thiếu thay vì đoán |
| Hết hạn retention | Xử lý lưu giữ/xóa đúng chính sách; không còn bản sao ngoài kiểm soát |

### Bài tập tình huống

**Tình huống A.** Một dịch vụ trả `200 OK` sau khi ghi event `AUTHORIZATION_DECIDED: Permit`. Nhưng transaction đổi role thất bại. Log hiện tại có đủ để nói role đã được thay không?

**Trả lời:** Không. `Permit` là quyết định, không phải kết quả commit. Phải có bằng chứng outcome riêng và đối chiếu DB/outbox; response thành công cũng phải bám trạng thái giao dịch thực tế.

**Tình huống B.** Hệ thống lưu `actorId` và `action`, nhưng không lưu tenant hay resource ID. Việc điều tra quyền tenant A bị dùng ở tenant B gặp vấn đề gì?

**Trả lời:** Không xác định được quyết định áp dụng lên đối tượng/phạm vi nào. Cần resource ID, tenant thực tế và policy/version phù hợp, với quyền truy cập audit được kiểm soát.

**Tình huống C.** Developer ghi nguyên JWT và full HTTP body vào log “để đủ bằng chứng”. Đúng không?

**Trả lời:** Không. Điều đó làm tăng rủi ro lộ credential và dữ liệu nhạy cảm. Nên lưu định danh/nguồn đã xác minh, mã lý do, thuộc tính hoặc phiên bản tối thiểu theo mục đích; không ghi secret.

**Tình huống D.** Dùng hash chain cho audit nhưng cùng service có quyền sửa/xóa log và thay điểm neo hash. Có thể bảo đảm phát hiện mọi thay đổi không?

**Trả lời:** Không. Nếu kẻ tấn công kiểm soát cả chuỗi và điểm neo, họ có thể tạo chuỗi mới. Cần tách quyền, giữ điểm neo độc lập, kiểm soát lưu trữ và quan sát mất sự kiện.

**Tình huống E.** Audit service lỗi, nhưng API cấp `platform_admin` tiếp tục chạy và chỉ ghi log debug trong RAM. Có vấn đề gì?

**Trả lời:** Có thể vi phạm yêu cầu bằng chứng cho hành động đặc quyền cao. Chính sách cần quyết định rõ bằng chứng tối thiểu phải được ghi bền vững trước khi cấp quyền; nếu không đáp ứng thì chặn/trả lỗi an toàn.

## 13. Checklist triển khai

- [ ] Đã xác định **mục tiêu bằng chứng**: kiểm toán, điều tra, giải trình, thời hạn lưu?
- [ ] Phân biệt log **yêu cầu**, **quyết định PDP**, **thực thi PEP** và **outcome nghiệp vụ**?
- [ ] Có `requestId`/`eventId` và version schema để nối sự kiện?
- [ ] Ghi đúng subject, action, resource, tenant và policy version bằng dữ liệu server đáng tin?
- [ ] Phân biệt `Deny`, `NotApplicable`, `Indeterminate` và lỗi phụ thuộc?
- [ ] Có provenance/version của thuộc tính quan trọng và dấu vết decision cache khi cần?
- [ ] Không log secret, token, body nhạy cảm, toàn bộ ACL hoặc thông tin ngoài mục đích?
- [ ] Kho audit có access control theo tenant, tách quyền, mã hóa và bảo vệ tính toàn vẹn?
- [ ] Có giám sát event bị mất, queue backlog, retry/idempotency và tính bền vững của outbox?
- [ ] Action nhạy cảm có hành vi fail-safe khi không ghi được bằng chứng bắt buộc?
- [ ] Thời hạn lưu/xóa và quy trình điều tra có chính sách phê duyệt?
- [ ] Kiểm thử đối chiếu quyết định với transaction commit/rollback và đường gọi không qua PEP?

## 14. Kết luận

**Lưu bằng chứng là lưu dấu vết đáng tin về cách một quyết định phân quyền được đưa ra và được thực thi, không phải lưu tràn lan mọi dữ liệu của request.** Một bằng chứng hữu ích cần cho biết ai yêu cầu action gì trên resource/tenant nào, theo policy và thuộc tính hiệu lực nào, PDP quyết định ra sao, PEP đã chặn hay cho đi tiếp, và giao dịch nghiệp vụ cuối cùng có thành công hay không.

Để hệ thống phân quyền an toàn và có thể kiểm toán, hãy thiết kế schema sự kiện rõ ràng, tách `Permit` khỏi `COMMITTED`, dùng correlation ID và nguồn dữ liệu đáng tin, giới hạn dữ liệu nhạy cảm, bảo vệ kho bằng chứng khỏi sửa/xóa trái phép và kiểm thử cả những trường hợp audit bị mất hoặc lỗi. Kết hợp bằng chứng với kiểm tra quyền tại **server**, RBAC/ABAC, ranh giới tenant, cơ chế thu hồi và quản lý phiên bản chính sách sẽ giúp nhận diện chính xác lỗ hổng và giải trình các quyết định trong suốt **authorization lifecycle**.
