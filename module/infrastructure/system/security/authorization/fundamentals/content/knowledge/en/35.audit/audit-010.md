# Bảo vệ audit record: Tính toàn vẹn, bí mật và khả năng truy vết của bằng chứng phân quyền

## 1. Audit record cần được bảo vệ như thế nào?

Trong chương **Audit** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **audit record** là bản ghi có cấu trúc phản ánh một sự kiện đáng kiểm toán: ai yêu cầu hành động nào, trên tài nguyên nào, trong tenant và ngữ cảnh nào, hệ thống đã cho phép hay từ chối, và tác động thực tế có xảy ra hay không.

Ví dụ, Alice là quản trị viên tenant A yêu cầu cấp vai trò Billing Admin cho Bob. Để điều tra về sau, hệ thống cần bằng chứng về danh tính Alice, quyền cấp vai trò, chính sách được áp dụng, kết quả xác thực mạnh/phê duyệt nếu có, thay đổi đã commit và thời điểm. Tuy nhiên, nếu chính Alice hoặc người có quyền database có thể âm thầm sửa/xóa bản ghi, bằng chứng đó khó có giá trị. Nếu audit record chứa mật khẩu, token hoặc dữ liệu khách hàng rồi được chia sẻ rộng, việc ghi audit lại tạo ra một lỗ hổng mới.

**Bảo vệ audit record** vì vậy không chỉ là gọi một hàm ghi log. Đó là việc thiết kế toàn bộ vòng đời bản ghi để bảo đảm:

- **Toàn vẹn (integrity):** phát hiện thay đổi trái phép đối với nội dung, thứ tự và liên kết sự kiện theo mức bảo đảm đã cam kết.
- **Nguồn gốc tin cậy (authenticity/provenance):** nhận biết thành phần nào tạo sự kiện và cơ sở nào khiến dữ liệu đáng tin.
- **Đầy đủ trong phạm vi cam kết (completeness):** phát hiện sự kiện bị bỏ sót, mất trên đường chuyển hoặc đường thực thi không được instrument.
- **Bí mật và quyền riêng tư (confidentiality):** chỉ đúng người và dịch vụ được xem, tìm kiếm, xuất hoặc quản lý dữ liệu audit.
- **Sẵn có và lưu giữ (availability/retention):** có thể truy xuất bằng chứng khi cần điều tra, kể cả khi hệ thống gặp lỗi hoặc phục hồi.
- **Khả năng truy vết (traceability):** liên kết quyết định phân quyền, hành động, phê duyệt và kết quả thực thi.

Đây là bài học về **bảo vệ bằng chứng**, không phải chỉ về cách ghi sự kiện. Nó bám sát mục tiêu module: phân biệt authentication với authorization, thực thi RBAC/ABAC, quyền cấp đối tượng và tenant ở server, quản lý chính sách và kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nhận diện các mối đe dọa đối với audit record từ người dùng thường, quản trị viên, dịch vụ và hạ tầng.
2. Thiết kế sơ đồ bảo vệ từ tạo sự kiện, lưu bền vững, vận chuyển, kiểm chứng, đọc, lưu giữ đến xóa theo chính sách.
3. Áp dụng append-only, phân tách trách nhiệm, mã hóa, chữ ký/HMAC, hash chain và checkpoint có hiểu biết về giới hạn.
4. Bảo đảm audit bắt buộc không bị mất âm thầm khi thao tác nghiệp vụ commit hoặc khi message được gửi lại.
5. Thiết kế authorization riêng cho API tra cứu, export và quản trị audit theo tenant/đối tượng.
6. Kiểm thử tính toàn vẹn, mất sự kiện, thay đổi trái phép, phân tách tenant, redaction, sự cố và khôi phục.

## 2. Audit record khác operational log và authorization decision

Trong nhiều sản phẩm, các dòng log được xem như cùng một loại dữ liệu, dẫn tới chọn sai cách bảo vệ.

| Loại dữ liệu | Mục tiêu chính | Ví dụ | Yêu cầu bảo vệ điển hình |
| --- | --- | --- | --- |
| **Operational log** | Chẩn đoán lỗi, hiệu năng và quan sát | Database timeout, request latency | Lọc bí mật, truy cập hạn chế, có thể tổng hợp/sampling |
| **Authorization decision log** | Tái dựng quyết định policy | PERMIT/DENY/INDETERMINATE cho report:export | Actor, tenant, action, resource, policy version, reason, scope |
| **Admin/action audit record** | Chứng minh hành động và tác động đã xảy ra | Role của Bob đổi từ Viewer sang Billing Admin | Bằng chứng gắn với giao dịch, lưu bền vững, chống sửa và truy vết |
| **Security alert** | Thông báo tình huống cần điều tra | Nhiều yêu cầu cấp quyền bất thường | Liên kết bằng chứng, giảm báo động giả, không thay bản ghi gốc |

Một **PERMIT** là quyết định được cho phép tại thời điểm đánh giá, không phải chứng cứ thao tác đã commit. Cần ghi các sự kiện khác nhau hoặc các trạng thái liên kết với nhau:

~~~text
ADMIN_ACTION_REQUESTED   operation=op-41
AUTHORIZATION_DECISION  PERMIT  decision=dec-17  policy=v12
STEP_UP_VERIFIED         challenge=ch-8
ADMIN_ACTION_APPROVED    approval=ap-5
ADMIN_ACTION_COMMITTED   operation=op-41  version=6
~~~

Chính sách có thể không yêu cầu mọi loại sự kiện trong mọi trường hợp. Điều quan trọng là không ghi **COMMITTED** khi chỉ mới kiểm tra quyền, và không bỏ dấu vết của hành động nhạy cảm chỉ vì API trả HTTP 200.

## 3. Threat model: Ai hoặc điều gì có thể làm hỏng bằng chứng?

Muốn bảo vệ audit record, cần biết đối thủ có thể kiểm soát phần nào.

| Nguồn nguy cơ | Khả năng tác động | Hậu quả |
| --- | --- | --- |
| Người dùng ngoài tenant | Đoán audit ID, gọi API đọc/export | Rò rỉ hoạt động của tenant khác |
| Quản trị viên ứng dụng | Thay quyền, tắt chức năng ghi audit | Che giấu hành động đặc quyền |
| DBA hoặc người có quyền storage | Sửa, xóa, thay thứ tự, rollback database | Làm sai lệch lịch sử |
| Dịch vụ ứng dụng bị xâm nhập | Gửi event giả, bỏ event, sửa actor/resource | Bằng chứng có nguồn nhưng không còn trung thực |
| Hạ tầng message/log pipeline | Drop, duplicate, reorder hoặc trì hoãn event | Thiếu, trùng hoặc sai trật tự |
| Công cụ quan sát/log viewer | Lộ token, truy cập quá rộng | Audit trở thành nơi rò rỉ dữ liệu |
| Sự cố máy chủ/đĩa/mạng | Mất event chưa commit, restore bản sao cũ | Đứt quãng hoặc thất lạc bằng chứng |
| Thay đổi quy trình và schema | Event không còn được sinh ở API mới | Có khoảng trống trong độ bao phủ |
| Hết hạn retention hoặc lỗi tác vụ xóa | Xóa quá sớm hoặc giữ dữ liệu quá lâu | Không đáp ứng yêu cầu kiểm toán/riêng tư |

Đặt câu hỏi rõ ràng:

1. Người có quyền **sửa dữ liệu nghiệp vụ** có được quyền sửa audit về thay đổi đó không?
2. Kẻ có quyền **quản trị database** có thể âm thầm xóa cả bản ghi và bằng chứng toàn vẹn không?
3. Nếu ứng dụng tạo **sự kiện giả có chữ ký hợp lệ**, ai xác minh được dữ liệu nghiệp vụ tương ứng?
4. Nếu **không có sự kiện nào được tạo ra**, cơ chế hash có thể phát hiện khoảng trống bằng cách nào?
5. Nếu audit collector mất mạng hoặc worker retry, điều gì bảo đảm không mất/trùng event?
6. Có thể xem hoặc xuất audit của tenant khác chỉ bằng cách thay tenantId trong URL không?

Không có một kỹ thuật đơn lẻ giải quyết tất cả các nguy cơ. **Chữ ký giúp xác minh nguồn và nội dung**, **append-only/WORM giúp hạn chế thay đổi**, **outbox giúp kết nối với transaction**, **reconciliation giúp tìm lỗ hổng về độ đầy đủ**, còn **authorization giúp bảo vệ khi đọc và quản trị**.

## 4. Vòng đời audit record và ranh giới tin cậy

~~~mermaid
flowchart TD
    A[API, worker hoặc service có hành động nhạy cảm] --> B[Principal và tenant được xác thực]
    B --> C[Policy/PEP kiểm tra quyền và nghĩa vụ]
    C --> D[Chuẩn hóa event từ dữ liệu đáng tin cậy]
    D --> E[Commit nghiệp vụ và audit outbox nếu bắt buộc]
    E --> F[Publisher có retry, dedupe]
    F --> G[Ingestion xác minh schema, nguồn, eventId]
    G --> H[Kho audit bảo vệ, append-only/immutable]
    H --> I[Integrity checkpoint, backup, giám sát]
    I --> J[API tra cứu có authorization]
    J --> K[Auditor/đội điều tra trong đúng scope]
    H --> L[Retention / legal hold / xóa có kiểm soát]
~~~

Ở mỗi ranh giới có một dạng kiểm soát:

- **Nguồn tạo:** danh tính actor/tenant không lấy từ body do client tự khai; action, resource và outcome lấy từ tầng server thực sự biết.
- **Trước khi ghi:** schema cố định, dữ liệu tối thiểu, không log token/secret, chuẩn hóa trường không tin cậy.
- **Lưu sự kiện:** transaction/outbox hoặc cơ chế lưu bền vững phù hợp với độ quan trọng.
- **Vận chuyển:** xác minh workload identity, kênh được bảo vệ, eventId, retry, kiểm soát trùng và độ trễ.
- **Lưu dài hạn:** quyền ghi tách quyền quản trị, immutable retention khi cần, mã hóa và kiểm chứng toàn vẹn.
- **Đọc/export:** authorization theo subject–action–resource–context, giới hạn tenant và phân loại dữ liệu.
- **Hết vòng đời:** retention, legal hold, tiêu hủy hoặc ẩn dữ liệu nhạy cảm theo quy định, kèm audit cho chính thao tác này.

**Audit record không bao giờ tự chứng minh một cách tuyệt đối rằng sự kiện gốc là đúng.** Một bản ghi hợp lệ về mặt mật mã vẫn có thể chứa nội dung sai nếu chính dịch vụ phát sinh bị chiếm quyền. Bảo vệ cần phối hợp kiểm tra ở tầng nghiệp vụ và đối soát với trạng thái tài nguyên.

## 5. Schema an toàn: Nguồn gốc, nội dung và khả năng truy vết

Để bảo vệ được record, trước tiên cần có cấu trúc ổn định.

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| eventId, eventType, schemaVersion | Định danh và loại sự kiện | Tạo ở server, tránh trùng, có phiên bản schema |
| occurredAt, ingestedAt | Thời điểm nguồn phát và kho nhận | Dùng đồng hồ server, theo dõi sự kiện đến trễ |
| requestId, decisionId, operationId | Liên kết request, quyết định, ý định nghiệp vụ | Không coi ID là bằng chứng quyền |
| actorId, effectiveSubjectId, principalType | Người thực sự thao tác, người có quyền được xét | Cần phân biệt trong delegation/impersonation |
| tenantId, resourceTenantId | Tenant của actor và tài nguyên | Chỉ ghi dữ liệu đã xác minh |
| action, resourceType, resourceRef | Hành động/đối tượng được bảo vệ | Dùng mã tham chiếu an toàn nếu ID nhạy cảm |
| decision, reasonCode | Quyết định và lý do đã chuẩn hóa | Phân biệt PERMIT/DENY/INDETERMINATE |
| policyId, policyVersion | Phiên bản quy tắc ra quyết định | Truy vết thay đổi policy |
| approvalRef, stepUpRef | Bằng chứng bổ sung | Không lưu OTP, cookie, raw challenge |
| resourceVersionBefore/After | Trạng thái được thay đổi | Tránh ghi nguyên snapshot nhạy cảm |
| result, failureStage | COMMITTED/FAILED/REJECTED/UNKNOWN | Không gán COMMITTED khi mới gửi lệnh qua mạng |
| sourceService, sourceInstance | Thành phần phát sự kiện | Từ service identity đã xác minh |
| integrityVersion, keyId, recordDigest | Metadata kiểm chứng record | Không công khai khóa ký/HMAC |

### Ví dụ audit record tối giản

~~~json
{
  "eventType": "ADMIN_ACTION_COMMITTED",
  "schemaVersion": 1,
  "eventId": "evt-a921",
  "operationId": "op-41",
  "decisionId": "dec-17",
  "occurredAt": "2026-11-28T09:20:00Z",
  "sourceService": "admin-api",
  "actorId": "user-alice",
  "effectiveSubjectId": "user-alice",
  "tenantId": "tenant-a",
  "action": "user:grant-role",
  "resourceType": "user",
  "resourceRef": "user-bob",
  "decision": "PERMIT",
  "reasonCode": "ROLE_GRANT_APPROVED",
  "policyId": "role-management",
  "policyVersion": "v12",
  "approvalRef": "approval-5",
  "stepUpRef": "stepup-8",
  "resourceVersionBefore": 5,
  "resourceVersionAfter": 6,
  "result": "COMMITTED"
}
~~~

Record trên cố tình **không có** mật khẩu, API key, secret, toàn bộ user profile hay access token. Khi cần before/after, nên chọn các trường được phép theo **allowlist** (ví dụ role cũ/mới, policy version cũ/mới), không stringify toàn bộ database row.

### Không tin dữ liệu do caller tự khai

Client có thể gửi các field như actorId=admin, tenantId=tenant-b hoặc decision=PERMIT. Những giá trị này không có giá trị làm bằng chứng; server phải lấy actor/tenant từ principal đã xác thực, resource/owner từ truy vấn có kiểm soát và decision từ bộ máy phân quyền tin cậy. Nếu log reason chứa văn bản do người dùng nhập, cần tách **businessJustification** khỏi **policyReasonCode**.

## 6. Bảo vệ record ngay từ lúc tạo: Chuẩn hóa và giảm dữ liệu

### 6.1. Structured logging và chống log injection

Không tạo audit bằng cách nối chuỗi tự do từ URL, tên tài nguyên hoặc mô tả do người dùng nhập:

~~~typescript
// Không nên: userText có thể chứa newline, bí mật hoặc
// chuỗi giả một sự kiện audit mới.
logger.info("ADMIN_ACTION " + req.body.description);
~~~

Thay bằng schema có kiểm soát:

~~~typescript
await auditSink.append({
  eventType: "ADMIN_ACTION_REQUESTED",
  requestId: requestContext.requestId,
  actorId: principal.userId,
  tenantId: principal.tenantId,
  action: "policy:update",
  resourceRef: policy.id,
  businessJustificationRef:
    await justificationStore.saveFiltered(req.body.description)
});
~~~

Một record không được phép chứa những trường bất ngờ mà client tự thêm vào. Cần kiểm tra kiểu dữ liệu, giới hạn độ dài, normalize/escape ký tự điều khiển, tách raw input khỏi nội dung audit và bảo vệ sink chống **log injection**. Với JSON, logging library phù hợp vẫn cần cấu hình bảo đảm không tự chuyển object thành text thiếu an toàn.

### 6.2. Data minimization

| Dữ liệu | Nên ghi gì? | Tránh gì? |
| --- | --- | --- |
| API key được tạo | Key ID, owner, scope, hạn dùng, action | Giá trị key hoặc token |
| Đổi mật khẩu/MFA | User ID, loại thay đổi, người thao tác, outcome | Mật khẩu, seed TOTP, mã khôi phục |
| Chuyển quyền sở hữu | Tài nguyên, chủ cũ/mới theo ID bảo vệ | Toàn bộ hồ sơ của hai người |
| Export dữ liệu | Dataset, phạm vi, số bản ghi nếu được phép, export ID | Nội dung tệp export |
| Phê duyệt | Approval ID, approver ID, quyết định, thời gian | OTP, raw proof, nội dung bí mật không cần thiết |
| Sửa policy | Policy ID/version, diff đã lọc, phạm vi | Toàn bộ policy trace chứa dữ liệu nhạy cảm |

Giữ ít dữ liệu giúp giảm hậu quả khi kho audit bị lộ. Mã hóa ở trạng thái nghỉ không thay thế nguyên tắc **không ghi secret không cần thiết**.

## 7. Đảm bảo lưu bền vững: Commit nghiệp vụ và audit cùng nhau

Với hành động nhạy cảm, một lỗi thường gặp là ghi nghiệp vụ xong mới phát audit:

~~~typescript
await userRepo.grantRole(targetUserId, "BillingAdmin");
await externalAuditService.send(event);
// Nếu send thất bại, quyền đã được cấp nhưng không có
// bằng chứng audit được lưu bền vững.
~~~

**Transactional outbox** là một thiết kế hữu ích khi cập nhật nghiệp vụ và event outbox nằm trong cùng database:

1. Kiểm tra subject, action, resource, tenant và nghĩa vụ step-up/approval.
2. Bắt đầu transaction, đọc/khóa hoặc kiểm tra version của các dữ liệu liên quan.
3. **Tái kiểm tra quyền cần thiết ngay trước commit** theo mức nhất quán phù hợp.
4. Ghi thay đổi nghiệp vụ và **append audit outbox event** trong cùng transaction.
5. Nếu bất kỳ bước nào lỗi, **rollback cả thay đổi lẫn event**.
6. Sau commit, worker chuyển event tới kho audit, retry an toàn và khử trùng lặp theo eventId.

~~~mermaid
sequenceDiagram
    participant S as Admin service
    participant DB as Business DB
    participant O as Outbox publisher
    participant A as Audit store

    S->>DB: BEGIN, lock/version-check
    S->>DB: Update role + INSERT audit outbox
    alt Transaction lỗi
        DB-->>S: ROLLBACK
    else Transaction thành công
        DB-->>S: COMMIT
        O->>DB: Read undelivered event
        O->>A: Send event with stable eventId
        A-->>O: Acknowledge
        O->>DB: Mark delivery status
    end
~~~

Outbox giúp chống **mất sự kiện ở ranh giới cập nhật dữ liệu và phát thông điệp**, nhưng **không tự bảo đảm** audit store đã nhận ngay sau commit. Cần theo dõi backlog, độ trễ, retry, dead-letter và khả năng khôi phục. Nếu chính sách bắt buộc phải có **xác nhận từ audit store trước khi tác động có hiệu lực**, transactional outbox đơn giản chưa đủ; phải xây dựng giao thức/điểm chặn riêng đáp ứng yêu cầu đó.

### Không quên sự kiện bị từ chối

Một lần DENY xảy ra trước transaction thay đổi thường không có outbox gắn với nghiệp vụ. Nếu cần audit các lần bị từ chối, hệ thống phải có **đường ghi attempt** riêng. Khi đường ghi này lỗi, vẫn không được cho phép hành động bị DENY; đồng thời phải phát cảnh báo qua kênh khác còn hoạt động.

## 8. Append-only và immutable storage

**Append-only** nghĩa là client hoặc service thông thường chỉ có thể thêm record, không sửa/xóa nội dung cũ thông qua giao diện được cấp. **Immutable/WORM (write once, read many)** cung cấp khả năng ngăn sửa/xóa theo chính sách lưu giữ ở tầng storage khi được cấu hình và vận hành đúng.

Các biện pháp bổ sung:

- Tài khoản ứng dụng chỉ được **append**, không được tự ý UPDATE/DELETE audit record.
- Phân tách quyền của admin ứng dụng, DBA, người vận hành kho audit và người quản trị khóa.
- Dùng storage retention lock hoặc cơ chế immutable phù hợp với threat model.
- Có bản sao/backup ngoài phạm vi của người quản trị hệ thống nguồn.
- Kiểm soát và audit thao tác thay đổi cấu hình storage, retention và policy bảo vệ audit.
- Giới hạn quyền xóa key mã hóa/ký để tránh một người làm mất khả năng đọc/kiểm chứng toàn bộ lịch sử.

**Không nên coi append-only ở code là chống sửa tuyệt đối.** Một DBA hoặc cloud administrator với đặc quyền cao có thể tác động đến storage bên dưới, nếu không có kiểm soát tầng hạ tầng và tổ chức tương ứng.

**WORM không bảo đảm sự kiện đầu vào là đúng hoặc đầy đủ.** Một event giả có thể bị giữ nguyên vĩnh viễn, còn một event không bao giờ được tạo thì không thể tự xuất hiện trong kho. Vì vậy phải có kiểm tra provenance, đối soát và giám sát đường ghi.

## 9. Hash, HMAC, chữ ký số và hash chain

Mục tiêu của cơ chế mật mã là giúp phát hiện record bị sửa hoặc có nguồn không hợp lệ. Các cơ chế không có cùng tính chất:

| Cơ chế | Bảo vệ được gì? | Điều không bảo đảm |
| --- | --- | --- |
| **Hash SHA-256 của record** | Phát hiện thay đổi nếu digest gốc ở nơi tin cậy | Ai có thể sửa cả record và digest cũng có thể tính lại |
| **HMAC với khóa bí mật** | Xác minh record do bên giữ khóa phù hợp tạo/chứng thực | Bên giữ hoặc đánh cắp khóa có thể tạo MAC giả |
| **Digital signature** | Bên có public key có thể xác minh chữ ký từ private key | Không tự chứng minh nội dung thực tế là đúng, không ngăn omission |
| **Hash chain** | Liên kết thứ tự record, giúp phát hiện sửa/chèn/xóa giữa chuỗi khi có anchor tin cậy | Không tự phát hiện cắt phần đuôi hoặc tạo lại cả chuỗi nếu anchor/khóa bị kiểm soát |
| **External checkpoint/anchor** | Ghi nhận digest/sequence ở hệ thống độc lập để chống viết lại lịch sử đã được neo | Không chứng minh những event chưa từng được tạo |
| **Immutable storage** | Hạn chế hoặc ngăn sửa/xóa bản ghi sau khi lưu theo chính sách | Không bảo đảm tính đúng và đầy đủ khi tạo |

### 9.1. Canonicalization trước khi băm/ký

Nếu cùng record được serialize thành nhiều dạng JSON khác nhau (thứ tự field, Unicode, kiểu số, timezone), hai bên có thể tính digest khác nhau dù thông tin được coi tương đương. Cần quy định **biểu diễn canonical** có version:

- Danh sách field tham gia chứng thực, thứ tự và kiểu dữ liệu.
- Cách mã hóa UTF-8, Unicode, null, số nguyên, số thập phân và timestamp.
- Cách xử lý field optional, giá trị mặc định và thứ tự mảng.
- Giới hạn kích thước, schema version, domain separation giữa loại sự kiện.
- Cấm dữ liệu không xác định hoặc serialization ngẫu nhiên ở bước ký.

**Không dùng JSON.stringify của object không được chuẩn hóa như một định dạng ký tùy tiện** nếu hệ thống cần kiểm chứng lâu dài hoặc có nhiều ngôn ngữ triển khai.

### 9.2. Ví dụ hash chain đơn giản

Với mỗi record đã chuẩn hóa trong một luồng thứ tự, tính:

~~~text
recordHash[i] = SHA-256(canonicalRecord[i])
chainHash[i]  = SHA-256(
  "AUDIT-CHAIN-V1" ||
  streamId ||
  sequenceNumber[i] ||
  chainHash[i-1] ||
  recordHash[i]
)
~~~

**Ký hoặc HMAC checkpoint** có thể chứa streamId, sequence number, chainHash cuối, thời gian và keyId. Chỉ có một digest cuối nằm **cùng database có thể bị sửa** thì chưa đủ để chống người có khả năng viết lại cả database; cần đặt checkpoint ở **trust boundary độc lập** hoặc hệ thống không thể bị sửa bởi cùng nhóm quyền.

Đối với dữ liệu phân tán, một hash chain toàn cục thường tạo nút thắt tuần tự. Có thể dùng **chuỗi theo partition/tenant/source**, sequence number riêng và các checkpoint có cơ chế tổng hợp/đối soát. Không khẳng định thứ tự tuyệt đối xuyên mọi microservice chỉ từ timestamp.

### 9.3. Ví dụ TypeScript minh họa kiểm chứng chuỗi

~~~typescript
type AuditChainEntry = {
  streamId: string;
  sequence: number;
  previousHash: string;
  recordHash: string;
  chainHash: string;
};

async function verifyAuditChain(
  entries: AuditChainEntry[],
  trustedCheckpoint: {
    streamId: string;
    fromSequence: number;
    expectedPreviousHash: string;
    toSequence: number;
    expectedFinalHash: string;
  }
) {
  let previousHash = trustedCheckpoint.expectedPreviousHash;
  let expectedSequence = trustedCheckpoint.fromSequence;

  for (const entry of entries) {
    if (entry.streamId !== trustedCheckpoint.streamId) {
      throw new Error("WRONG_AUDIT_STREAM");
    }
    if (entry.sequence !== expectedSequence) {
      throw new Error("MISSING_OR_REORDERED_EVENT");
    }
    if (entry.previousHash !== previousHash) {
      throw new Error("BROKEN_AUDIT_CHAIN");
    }
    if (entry.recordHash !==
        await recomputeCanonicalRecordHash(entry)) {
      throw new Error("CHANGED_AUDIT_RECORD");
    }
    const calculated = await computeChainHash(entry);
    if (!constantTimeDigestMatch(calculated, entry.chainHash)) {
      throw new Error("INVALID_CHAIN_HASH");
    }
    previousHash = entry.chainHash;
    expectedSequence += 1;
  }

  if (expectedSequence - 1 !== trustedCheckpoint.toSequence ||
      !constantTimeDigestMatch(
        previousHash, trustedCheckpoint.expectedFinalHash
      )) {
    throw new Error("CHECKPOINT_MISMATCH");
  }
}
~~~

Đây là **pseudocode**; ở bản triển khai, hàm recomputeCanonicalRecordHash phải có **nội dung record gốc** và canonicalization đã version hóa, không chỉ các digest trong AuditChainEntry. Checkpoint phải được xác thực chữ ký/HMAC và lấy từ nơi tin cậy trước khi dùng. Việc kiểm chứng chuỗi không chứng minh event được ghi nhận đầy đủ nếu nguồn phát bỏ qua một hành động; cần đối soát độc lập.

### 9.4. Quản lý khóa

Khóa mã hóa, HMAC và chữ ký cần quy trình quản lý riêng: tạo trong KMS/HSM hoặc kho bí mật tương đương theo yêu cầu, phân quyền tối thiểu, rotation, theo dõi keyId và thuật toán/version, xử lý khi khóa bị lộ, giữ khóa xác minh cần thiết cho dữ liệu chưa hết hạn. Không ghi private key hoặc shared secret vào code, audit record hay log.

Đối với chữ ký số, việc giữ **verification key** lịch sử giúp kiểm chứng bản ghi cũ sau rotation. Đối với HMAC, cần phương án giữ/khôi phục khóa xác minh có kiểm soát; xóa khóa trước hạn có thể làm mất khả năng kiểm chứng. Key compromise cần đánh giá phạm vi các bản ghi có thể bị giả mạo và cách neo checkpoint đáng tin cậy.

## 10. Phát hiện sửa/xóa, mất hoặc chèn sự kiện

Ba loại hư hỏng thường bị trộn lẫn:

1. **Tampering:** nội dung record bị đổi sau khi lưu.
2. **Omission/loss:** hành động đã xảy ra nhưng record chưa bao giờ được phát hoặc bị rơi trên pipeline.
3. **Duplication/reordering:** một record được gửi lại, hoặc đến không đúng thứ tự phát sinh.

| Cơ chế | Tampering | Omission/loss | Duplicate/reorder |
| --- | --- | --- | --- |
| Chữ ký/HMAC record | Phát hiện khi khóa và dữ liệu gốc còn đáng tin | Không tự phát hiện | Không tự đủ |
| Hash chain + checkpoint độc lập | Phát hiện thay đổi đã neo | Phát hiện mất giữa chuỗi đã neo; không chắc biết event chưa tạo | Phát hiện thay đổi thứ tự trong chuỗi |
| Sequence number + watermark | Có thể hỗ trợ | Tìm khoảng trống đã phát theo số thứ tự | Phát hiện lặp/đến muộn |
| Transactional outbox | Hạn chế mất event sau commit cùng database | Có, trong phạm vi transaction được instrument | Publisher vẫn có thể gửi lại |
| Unique eventId + idempotent consumer | Không tự chứng minh nội dung | Không tự đủ | Khử trùng lặp |
| Đối soát với dữ liệu nghiệp vụ | Phát hiện trạng thái khác lịch sử | Tìm thay đổi không có audit | Đối soát số hiệu ứng thực tế |

Đối soát ví dụ: so sánh các lần thay đổi role trong bảng grant/version với event ADMIN_ACTION_COMMITTED, kiểm tra operationId, resourceVersion và tenant. Tất nhiên, nếu cùng một kẻ tấn công kiểm soát cả dữ liệu nghiệp vụ lẫn audit, cần có checkpoint/backup hoặc nguồn đối soát độc lập.

### Chống replay ở audit ingestion

Message broker thường có **at-least-once delivery**, nên một event có thể xuất hiện nhiều lần. Đối với mỗi **(trustedSourceId, eventId)**, ingestion nên lưu một bản và giữ kết quả xử lý. Nếu cùng eventId nhưng payload khác, phải cảnh báo/xử lý xung đột, không âm thầm chọn bản đến sau.

~~~sql
CREATE TABLE audit_ingest_index (
  source_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  payload_digest TEXT NOT NULL,
  ingested_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (source_id, event_id)
);
~~~

Ví dụ chỉ biểu diễn **deduplication key**. Cần lưu nội dung audit thực tế trong kho bảo vệ, với transaction/consistency phù hợp giữa việc nhận event và ghi chỉ mục, nếu không có thể phát sinh tình huống đã ghi dedupe marker nhưng chưa lưu record.

## 11. Tính bí mật: Mã hóa, phân quyền đọc và cách ly tenant

Audit record chứa thông tin về người dùng, quyền, hoạt động của tenant và những thao tác đặc quyền. **Đọc log cũng là một hành động cần phân quyền.**

### RBAC, ABAC và object-level access cho audit

Ví dụ:

| Chủ thể | Được phép | Không được phép |
| --- | --- | --- |
| Tenant Auditor của tenant A | Xem audit đã lọc của tenant A | Xem tenant B, xem secret |
| Security Analyst thuộc bộ phận kiểm toán | Xem một tập audit phù hợp phạm vi công việc | Sửa/xóa record gốc |
| Application Service | Append sự kiện theo source identity | Truy vấn toàn bộ audit ngoài nhu cầu |
| Audit Pipeline | Ingest, verify, xử lý retry | Tự nâng quyền quản trị tenant |
| Platform Security Admin | Xem/cấu hình theo policy đặc quyền có kiểm soát | Tự vô hiệu hóa toàn bộ kiểm toán mà không có dấu vết |

Một API đọc cần đánh giá **subject, action=audit:read, resource=record hoặc tập bản ghi, context=tenant, sensitivity, purpose**. Export audit là action riêng, có thể cần step-up/phê duyệt nếu số lượng hoặc độ nhạy lớn. **Không lấy tenantId từ query string làm căn cứ quyền**; phải xác minh actor có quyền trên tenant đó.

### Kiểm tra scope ngay ở tầng dữ liệu

~~~sql
SELECT event_id, occurred_at, actor_id, action,
       resource_type, resource_ref, decision, result
FROM audit_records
WHERE tenant_id = $1
  AND occurred_at >= $2
  AND occurred_at < $3
ORDER BY occurred_at, event_id
LIMIT $4;
~~~

Tenant từ principal/policy đã kiểm tra, không nhận trực tiếp từ client. Với hệ thống có auditor xem được nhiều tenant, cần tính danh sách tenant được phép từ policy và đưa vào truy vấn; không bỏ điều kiện tenant khi danh sách scope rỗng. Nếu dùng row-level security trong database, phải quản lý tenant context an toàn qua pooling/transaction và kiểm thử riêng.

### Encryption và các bản sao dữ liệu

- Mã hóa dữ liệu khi truyền (TLS/mTLS khi phù hợp) và khi lưu (disk/object/database encryption).
- Quyền đọc key tách khỏi quyền ghi/đọc object khi threat model yêu cầu.
- Cân nhắc phân tách khóa theo tenant hoặc nhóm dữ liệu đối với hệ thống có yêu cầu cô lập cao.
- Mã hóa cả backup, snapshot, file export và dữ liệu ở công cụ tìm kiếm/log analytics; không chỉ bảng gốc.
- Không trả record có trường vượt quyền; ứng dụng có thể redaction theo field hoặc dùng view riêng cho khách hàng.

Mã hóa không giúp ích nếu cùng một tài khoản bị xâm nhập có cả quyền đọc bản mã và quyền giải mã. Phải phối hợp authorization, quản lý khóa, monitoring và giới hạn bề mặt xuất dữ liệu.

## 12. Bảo vệ API tìm kiếm, export và quản lý audit

Rủi ro thường nằm ở **các đường truy cập thứ cấp**:

- API xem detail kiểm tra tenant nhưng endpoint search lại lọc sai.
- Export hàng loạt dùng service account có quyền rộng và bỏ qua scope người yêu cầu.
- Admin console cho phép tải toàn bộ raw event, kể cả token vô tình được log.
- Endpoint delete/retention không yêu cầu approval hoặc không tự audit.
- Job gửi email báo cáo audit tới người nhận không còn quyền.
- Link tải audit đặt trong object storage tồn tại lâu và không ràng buộc người/tenant.

Các API nên có phân tách action rõ:

| Action | Đối tượng | Điều kiện ví dụ |
| --- | --- | --- |
| audit:list | Tập record trong phạm vi | Tenant scope, thời gian, field filtering |
| audit:read | Một record cụ thể | Quyền theo tenant và mức phân loại |
| audit:export | Tập record/file kết quả | Quyền export riêng, giới hạn khối lượng, step-up khi cần |
| audit:verify | Checkpoint, hash chain, chữ ký | Quyền chạy/nhận kết quả xác minh |
| audit:configure | Retention, sink, key policy | Quyền quản trị đặc biệt, approval độc lập |
| audit:hold | Legal hold và release hold | Quyền pháp chế/kiểm toán có thẩm quyền |
| audit:purge | Xóa theo retention/policy | Điều kiện nghiêm ngặt, không được vượt hold |

Việc gọi endpoint với audit record ID đoán được không được thay thế kiểm tra **tenant + object-level authorization**. Các thao tác đọc, tìm kiếm và export audit cũng có thể cần tạo **sự kiện audit riêng về truy cập bằng chứng**, đặc biệt khi tài liệu nhạy cảm được xem hoặc xuất.

## 13. Retention, legal hold, xóa và quyền riêng tư

Không tồn tại một thời gian lưu duy nhất phù hợp mọi tổ chức. Cần xác định retention dựa trên yêu cầu pháp lý, hợp đồng, loại sự kiện, thời gian phát hiện sự cố và nhu cầu điều tra.

**Vòng đời tiêu biểu:**

1. Gán data classification, mục đích xử lý và retention category khi tạo record.
2. Lưu trong hot storage cho tìm kiếm vận hành trong giai đoạn cần thiết.
3. Chuyển sang cold/immutable storage có kiểm soát nếu chính sách yêu cầu.
4. Khi đến hạn, kiểm tra có **legal hold**, yêu cầu điều tra hoặc ngoại lệ đã được cấp quyền không.
5. Nếu được phép, thực hiện purge hoặc xóa/ẩn dữ liệu theo chính sách; lưu dấu vết quy trình ở phạm vi phù hợp.
6. Kiểm chứng backup, index, export và bản sao ngoài hệ thống cũng tuân thủ chính sách.

**Legal hold không đơn giản là một cờ do người dùng tự bật.** Người tạo, phê duyệt và gỡ hold phải có thẩm quyền; mọi thay đổi hold cần được audit. Tránh cho người đang bị điều tra tự gỡ hold hoặc sửa retention để xóa lịch sử.

### Redaction và tính toàn vẹn

Sửa trực tiếp trường nhạy cảm trong bản ghi đã ký/hash sẽ làm thay đổi digest. Cách thiết kế tùy yêu cầu:

- Giữ **record gốc được bảo vệ**, tạo view đã redacted cho nhóm ít quyền.
- Thay nội dung nhạy cảm bằng **tham chiếu mã hóa**; thực thi quyền riêng khi giải tham chiếu.
- Nếu cần xóa theo quy định, dùng một **sự kiện redaction/tombstone có kiểm toán** và thiết kế lại cách kiểm chứng, không âm thầm sửa record gốc rồi khẳng định chain vẫn nguyên vẹn.
- Khi dùng **cryptographic erasure** (hủy khóa mã hóa dữ liệu), phải hiểu rằng bản mã vẫn tồn tại và sự kiện lịch sử có thể cần metadata không định danh để giải trình; việc xóa khóa có thể phá khả năng đọc/kiểm chứng nếu thiết kế không tách khóa đúng.

Retention và quyền riêng tư cần được đánh giá theo luật/quy định thực sự áp dụng; bài học đưa ra nguyên tắc kỹ thuật, không xác định một nghĩa vụ pháp lý cụ thể.

## 14. Fail closed và khả năng phục hồi khi audit lỗi

Lỗi ghi audit không được biến thành **quyền truy cập**. Đồng thời cần phân biệt:

1. **Quyết định authorization:** người dùng có được thực hiện không?
2. **Điều kiện ghi audit:** chính sách có cho phép thực thi khi không thể lưu bằng chứng bắt buộc không?

| Sự cố | Hành vi đề xuất |
| --- | --- |
| PDP không phản hồi | Không thực thi hành động nhạy cảm; đánh dấu INDETERMINATE/UNAVAILABLE |
| Không thể ghi audit outbox trong transaction cấp role | Rollback role change |
| Publisher trễ nhưng event đã lưu bền vững trong outbox | Theo policy có thể tiếp tục, cần cảnh báo, retry và đối soát |
| Audit store không phản hồi nhưng policy yêu cầu xác nhận trực tiếp | Không đánh dấu hoàn tất nếu chưa đáp ứng điều kiện |
| Ingestion thấy cùng eventId nhưng payload khác | Cách ly/quarantine sự kiện, báo động xung đột |
| Integrity verification thất bại | Giữ bằng chứng, cảnh báo, điều tra, không tự sửa chain |
| Checkpoint ký sai hoặc key không xác minh được | Không coi record là đã được xác minh; điều tra khóa/cấu hình |
| Policy retention gây xóa vượt legal hold | Chặn purge, audit thất bại và cảnh báo |
| Backup/restore làm mất các event mới hơn | Đối soát watermark/checkpoint, khôi phục từ nguồn độc lập nếu có |

Đối với thao tác quản trị đặc quyền, có thể yêu cầu **audit durable trước khi commit**. Với hoạt động đọc ít rủi ro, operational logging có thể được gửi bất đồng bộ theo policy. Đừng áp dụng một quy tắc fail closed duy nhất cho mọi log thông thường rồi làm toàn bộ sản phẩm ngừng hoạt động do mất một metric; cũng không hạ yêu cầu audit bắt buộc chỉ để giữ endpoint hoạt động.

### Recovery và RPO/RTO

Thiết kế cần mô tả:

- **RPO:** có thể mất tối đa bao nhiêu sự kiện theo loại audit? Với thay đổi đặc quyền bắt buộc, mục tiêu thường phải ngăn thay đổi đã commit nhưng thiếu sự kiện audit bền vững.
- **RTO:** mất bao lâu để khôi phục khả năng ghi và tra cứu audit ở mức chấp nhận được?
- **Backlog:** có bao nhiêu event outbox chưa chuyển, tuổi event lâu nhất, có dead-letter hay không?
- **Checkpoint:** snapshot/backup có đồng bộ với sequence và digest đã neo không?
- **Reconciliation:** làm sao xác nhận tài nguyên hiện tại tương ứng với lịch sử sau restore?

Không được tự động gắn trạng thái **DELIVERED** khi chỉ mới xếp hàng gửi; và không tự tạo event COMMITTED khi tác động nghiệp vụ ngoài database chưa rõ kết quả.

## 15. Ví dụ thực hành: thay đổi role với audit bền vững

Giả sử hệ thống SaaS có **tenant A**, Alice là Tenant Admin được phép cấp Billing Admin nhưng không được cấp Tenant Owner. Bob là người nhận quyền. Thao tác bắt buộc step-up và phê duyệt độc lập. Audit phải lưu bền vững trước khi trả kết quả thay đổi thành công.

### Luồng mẫu TypeScript

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type GrantRoleRequest = {
  targetId: string;
  targetRole: string;
  expectedVersion: number;
  operationId: string;
};

async function grantRoleSafely(
  actor: Principal,
  request: GrantRoleRequest,
  requestId: string
) {
  validateCommand(request);

  // Các việc trong transaction phải sử dụng database/storage
  // nhất quán; version/lock bảo vệ quyền và đối tượng thay đổi.
  return database.transaction(async tx => {
    const target = await tx.users.findForUpdate(
      request.targetId, actor.tenantId
    );
    if (!target) throw new Error("RESOURCE_NOT_VISIBLE");
    if (target.version !== request.expectedVersion) {
      throw new Error("RESOURCE_VERSION_CONFLICT");
    }

    const decision = await authz.assertCanGrantRole({
      actor, target, role: request.targetRole, transaction: tx
    });
    await obligations.assertStepUpAndApproval({
      actor, target,
      role: request.targetRole,
      operationId: request.operationId,
      transaction: tx
    });

    const before = auditSafeRoleSummary(target);
    const updated = await tx.users.grantRoleVersionChecked({
      target,
      role: request.targetRole,
      expectedVersion: target.version
    });
    const after = auditSafeRoleSummary(updated);

    const event = makeValidatedAuditEvent({
      eventType: "ADMIN_ACTION_COMMITTED",
      operationId: request.operationId,
      requestId,
      actorId: actor.userId,
      tenantId: actor.tenantId,
      action: "user:grant-role",
      resourceType: "user",
      resourceRef: target.id,
      decision: "PERMIT",
      policyVersion: decision.policyVersion,
      beforeSummary: before,
      afterSummary: after,
      result: "COMMITTED"
    });

    // INSERT có UNIQUE(eventId) và ràng buộc operation intent.
    // Thất bại phải rollback cả role change.
    await tx.auditOutbox.insertUnique(event);
    return {
      operationId: request.operationId,
      resourceVersion: updated.version
    };
  });
}
~~~

**Giới hạn của ví dụ:** các hàm mô tả hợp đồng, không phải bản triển khai độc lập. Cần giữ consistency của policy/grants liên quan, xác minh nghĩa vụ với giao dịch cụ thể, kiểm soát retry cùng operationId và payload, ghi nguồn thời gian tin cậy. Nếu audit sink đòi xác nhận trực tiếp, outbox alone chưa đáp ứng điều kiện đó. Không biến việc một record đã ghi thành bằng chứng authorization: **PEP phải kiểm tra quyền trước khi thực hiện**.

### Pipeline ingestion có xác minh

~~~typescript
async function ingestAuditEvent(
  sourceIdentity: VerifiedServiceIdentity,
  rawEvent: unknown
) {
  const event = parseAndValidateAuditSchema(rawEvent);
  assertSourceMayEmitEvent(sourceIdentity, event.eventType);
  assertSourceTenantScope(sourceIdentity, event.tenantId);
  assertEventTimeWithinAcceptedPolicy(event);

  // Source identity, event ID và payload digest được gắn
  // trong một transaction với record đã lưu.
  return auditDatabase.transaction(async tx => {
    const digest = digestCanonicalAuditEvent(event);
    const prior = await tx.events.findBySourceAndEventId(
      sourceIdentity.id, event.eventId
    );

    if (prior) {
      if (prior.payloadDigest !== digest) {
        throw new Error("DUPLICATE_ID_DIFFERENT_CONTENT");
      }
      return { status: "ALREADY_STORED" };
    }

    await tx.events.append({
      ...event,
      sourceId: sourceIdentity.id,
      payloadDigest: digest
    });
    await tx.integrityQueue.enqueueCheckpointWork(event.eventId);
    return { status: "STORED" };
  });
}
~~~

Ở hệ thống thật, cần có unique constraint **(sourceId, eventId)** để hai ingest song song không tạo bản ghi trùng. Khi integrity chain tính bất đồng bộ, một event mới lưu chưa chắc đã được neo; trạng thái **STORED** khác **INTEGRITY_VERIFIED**. Chỉ các record đã được kiểm chứng với checkpoint đáng tin cậy mới được tuyên bố đạt mức bảo đảm tương ứng.

## 16. Quan sát và phát hiện bất thường về audit integrity

Theo dõi không chỉ số lượng event mà cả **sức khỏe của hệ thống bằng chứng**:

| Chỉ số/kiểm tra | Ý nghĩa |
| --- | --- |
| Audit outbox backlog và oldest event age | Nguy cơ sự kiện chưa chuyển tới sink |
| Tỉ lệ event bị từ chối vì schema/source invalid | Có lỗi tích hợp hoặc hành vi giả mạo |
| Duplicated eventId cùng/different digest | Phân biệt retry bình thường và xung đột nội dung |
| Sequence gap theo stream và checkpoint | Dấu hiệu mất/thiếu sự kiện trong phạm vi đã phát |
| Signature/HMAC/hash chain verification failures | Nghi ngờ chỉnh sửa, sai khóa hoặc lỗi canonicalization |
| Tần suất audit:export, audit:configure, audit:purge | Theo dõi hành động nhạy cảm trên kho audit |
| Tỉ lệ thay đổi role không có event tương ứng | Phát hiện lỗ hổng instrument hoặc mất audit |
| Độ trễ từ occurredAt tới ingestedAt | Nhận biết sự cố pipeline và event đến muộn |
| Legal-hold violation attempts | Phát hiện thao tác xóa trái quy định |
| Restore/backup mismatch với trusted checkpoint | Phát hiện quay ngược lịch sử hoặc backup lỗi |

**Alert cần gắn với quy trình xử lý**: ai điều tra, ngưỡng nào cần cô lập writer, khi nào chặn hành động nhạy cảm và cách bảo toàn bằng chứng. Không tự xóa event có digest sai để làm chỉ số “xanh” lại. Cần giữ bản ghi nghi ngờ ở kho cách ly phù hợp và tạo sự kiện điều tra.

## 17. Bài tập tình huống: kiểm toán cấp quyền quản trị

Hệ thống có hai tenant **T-A** và **T-B**. Alice là Tenant Admin của T-A; Bob thuộc T-A; Carol là Security Approver của T-A; Dave là Tenant Admin của T-B. Chính sách cho phép Alice đề xuất cấp Billing Admin cho Bob sau step-up và phê duyệt của Carol. Audit sử dụng transactional outbox, ingestion có eventId dedupe và kho immutable retention.

**Yêu cầu:** giải thích tính an toàn của từng tình huống.

1. Alice cấp quyền cho Bob. Database đổi role thành công nhưng chèn audit outbox thất bại trong cùng transaction.
2. Outbox gửi lại event E100 ba lần do network timeout.
3. Hai event cùng eventId=E100 nhưng phần **afterSummary** khác nhau.
4. Dave đoán được audit record ID của T-A và gọi API audit:read.
5. Người quản trị database thay nội dung event cũ rồi tính lại hash trong cùng bảng.
6. Hệ thống lưu hash chain nhưng không có checkpoint độc lập và bị cắt bỏ toàn bộ phần đuôi.
7. Một API CLI cũ thay đổi role mà không tạo audit event; record hiện có đều có chữ ký hợp lệ.
8. Một audit record chứa token do logger vô tình ghi nguyên request body.
9. Người vận hành cố purge lịch sử trong thời gian legal hold.
10. Policy engine mất kết nối lúc Alice yêu cầu cấp Tenant Owner.

### Gợi ý đáp án

1. **Rollback transaction:** role không được cấp nếu audit outbox bắt buộc không ghi bền vững.
2. **Khử trùng lặp theo (sourceId, eventId)** và digest; ghi một event nhưng theo dõi retry/độ trễ.
3. **Cảnh báo xung đột, cách ly hoặc từ chối**, không âm thầm ghi đè bản cũ.
4. **DENY** ở API audit vì khác tenant/không có quyền; biết ID không có nghĩa được đọc.
5. Hash cùng storage không đủ. Cần checkpoint/khóa/trust boundary độc lập để phát hiện việc viết lại.
6. Có thể không phát hiện mất đuôi nếu không có sequence/watermark hoặc digest đã neo bên ngoài.
7. **Chữ ký hợp lệ không chứng minh completeness**; cần đối soát với trạng thái role và kiểm thử bao phủ mọi entry point.
8. Cần ngăn ngay từ nguồn, đánh giá lộ bí mật, thu hồi/rotate token theo quy trình và xử lý bản ghi theo retention/redaction hợp lệ, không âm thầm sửa lịch sử rồi tuyên bố toàn vẹn.
9. **Chặn purge** và audit attempt, chỉ người có thẩm quyền mới được thay đổi legal hold.
10. **Fail closed** và không cấp role. Không biến lỗi PDP thành quyền đặc biệt.

## 18. Ma trận kiểm thử bảo vệ audit record

| Kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| App service cố UPDATE/DELETE record đã lưu | Bị từ chối theo quyền storage |
| DBA có đặc quyền thay bản ghi đã được neo | Kiểm chứng với checkpoint độc lập phát hiện sai khác |
| Thay một byte trong record đã ký/HMAC | Kiểm chứng thất bại |
| Đổi thứ tự hoặc bỏ record giữa hash chain | Sequence/hash-chain check phát hiện |
| Cắt đuôi chuỗi trước checkpoint cuối | Trusted checkpoint/watermark phát hiện thiếu |
| Hai ingest đồng thời cùng eventId | Chỉ một record được lưu; payload trùng được idempotent |
| Cùng eventId nhưng payload khác | Quarantine/alert, không ghi đè âm thầm |
| Publisher crash trước acknowledge | Redelivery không tạo nhiều record |
| Outbox insert lỗi trong cấp role | Mutation rollback |
| Ingestion mất kết nối tạm thời | Outbox giữ event, retry và phát cảnh báo backlog |
| Một route bulk/migration bỏ qua audit | Reconciliation/integration test phát hiện khoảng trống |
| Người dùng tenant B tìm/search/export audit tenant A | Bị từ chối và không lộ metadata |
| Audit viewer có quyền xem một số field | Trường vượt quyền bị redacted và query được scope |
| API ghi log nhận chuỗi có newline giả sự kiện | Không xảy ra log injection |
| API key, OTP hoặc token xuất hiện trong request | Không xuất hiện trong audit record đã lọc |
| User thiếu quyền gọi audit:purge/audit:configure | DENY và ghi attempt phù hợp |
| Purge khi legal hold còn hiệu lực | Không xóa record |
| Rotate key ký/chữ ký | Record cũ vẫn kiểm chứng bằng metadata/key hợp lệ |
| Restore backup cũ | Phát hiện lệch với checkpoint/watermark, đối soát |
| Thời gian nguồn phát và ingest lệch lớn | Gắn cờ sự kiện đến muộn/clock skew, không làm sai thứ tự logic |
| Dịch vụ bị chiếm quyền gửi event giả hợp chữ ký | Kiểm soát provenance và đối soát nghiệp vụ; không kết luận chữ ký tự chứng minh sự thật |

### Ví dụ integration test

~~~typescript
it("rolls back a privileged mutation if audit outbox insert fails", async () => {
  const grant = await fixture.approvedBillingAdminGrant({
    tenantId: "tenant-a",
    actorId: "alice",
    targetId: "bob"
  });
  await fixture.failNextAuditOutboxInsert();

  await expect(
    api.commitGrantAs("alice", grant.operationId)
  ).rejects.toBeDefined();

  const bob = await fixture.loadUser("bob");
  expect(bob.roles).not.toContain("BillingAdmin");
});

it("detects a changed event against an independent checkpoint", async () => {
  const stream = await fixture.appendSeveralAuditRecords();
  const checkpoint = await trustedCheckpointStore.get(stream.id);
  await fixture.simulateUnauthorizedRecordMutation(stream.id, 2);

  await expect(
    integrityVerifier.verify(stream.id, checkpoint)
  ).rejects.toThrow();
});

it("does not expose tenant A audit records to tenant B", async () => {
  const event = await fixture.auditRecord({ tenantId: "tenant-a" });
  const response = await api.readAuditAs("dave-from-tenant-b", event.id);

  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(event.actorId);
});
~~~

Các đoạn test là mã minh họa; helper cần được triển khai với storage/transaction có semantics như production. Test cuối phải kiểm tra thêm việc không lộ metadata qua list, search, export và lỗi API, không chỉ endpoint detail. Test integrity cần chắc rằng checkpoint được lấy từ **nơi tin cậy trước khi gây sửa đổi**.

## 19. Checklist thiết kế và vận hành

- [ ] Phân loại audit record theo mức độ rủi ro, mục đích, retention và yêu cầu về độ bền.
- [ ] Ghi actor/effective subject, action, resource, tenant, policy, decision và outcome từ nguồn đã được server xác minh.
- [ ] Dùng schema/version rõ ràng và kiểm soát field, chống log injection, không ghi secret/raw body.
- [ ] Thao tác đặc quyền có audit bắt buộc: ghi mutation và audit outbox cùng transaction hoặc cơ chế bảo đảm tương đương.
- [ ] Cơ chế ingest xác thực source identity, kiểm tra schema, eventId, digest và bảo vệ trùng/replay.
- [ ] Audit storage có quyền append/read/admin tách biệt, immutable retention khi cần.
- [ ] Có phương thức kiểm chứng tính toàn vẹn (HMAC/signature/hash chain) với key management và trusted checkpoint phù hợp.
- [ ] Không nhầm cryptographic integrity với tính đúng và tính đầy đủ của sự kiện; phải có reconciliation.
- [ ] API đọc/list/search/export audit có authorization riêng theo tenant, dữ liệu nhạy cảm và phạm vi.
- [ ] Mã hóa đường truyền, storage, backup, export và key protection phù hợp threat model.
- [ ] Có retention, legal hold, redaction/purge có kiểm toán và chính sách riêng tư rõ ràng.
- [ ] Theo dõi backlog, sequence gap, integrity failure, sự kiện trùng, sự kiện thiếu và truy cập audit bất thường.
- [ ] Có kế hoạch phục hồi, đối soát checkpoint/backup, xử lý trường hợp UNKNOWN_OUTCOME.
- [ ] Kiểm thử cả đường cấp quyền hợp lệ, DENY, cross-tenant, race/retry, storage failure, tampering, restore và legal hold.

**Ghi nhớ:** Một audit record có giá trị khi **được tạo từ sự kiện đáng tin, lưu bền vững, bảo vệ khỏi sửa/xóa trái phép, chỉ được đọc theo đúng quyền và có thể kiểm chứng/đối soát**. Chữ ký hay WORM không tự chứng minh mọi sự kiện đã được ghi; mã hóa cũng không thay thế cách ly tenant. Bảo vệ audit là một chuỗi kiểm soát từ authorization ở server đến lưu trữ, kiểm chứng, truy cập, lưu giữ và điều tra.
