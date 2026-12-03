# Giảm nhầm lẫn giữa identity và permission

> **Chương:** Clear abstractions  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Mục tiêu:** Xây dựng các abstraction rõ ràng cho danh tính, bằng chứng xác thực, vai trò, quyền, phạm vi và quyết định phân quyền. Bài học kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

## 1. Khi một danh tính hợp lệ bị hiểu nhầm thành toàn quyền

Một nền tảng quản lý tài liệu đa tenant có endpoint `GET /documents/{id}`. Backend xác minh chữ ký và thời hạn access token rồi đọc bản ghi theo `id`. Lập luận của người triển khai là: “Chúng ta đã biết ai đăng nhập; vậy họ có quyền đọc tài liệu.” Đây là một **bước suy luận thiếu điều kiện**.

Người dùng `alice` thuộc tenant A có thể đăng nhập hợp lệ, nhưng tài liệu `doc-B-42` thuộc tenant B. Token của Alice chứng minh một số thuộc tính danh tính, **không chứng minh Alice có `document.read` trên tài liệu B**. Nếu endpoint trả dữ liệu chỉ vì token hợp lệ, lỗi là truy cập đối tượng sai phạm vi (Broken Object Level Authorization, thường gọi BOLA/IDOR).

Một đường khác còn tinh vi hơn: nhân viên hỗ trợ có role `support`, nên hệ thống cho gọi `/internal/documents/export` từ mạng nội bộ. Người đó thực sự là nhân viên; dịch vụ thực sự nằm trong VPC. Tuy nhiên, quyền xem một ticket không tự bao gồm quyền xuất mọi tài liệu của mọi khách hàng.

**Nguyên tắc xuyên suốt:** Biết **ai** là chủ thể chỉ là đầu vào cho câu hỏi **được làm gì, trên tài nguyên nào, trong điều kiện nào**. Identity và permission là hai abstraction có liên hệ, nhưng không thể thay thế nhau.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt identity, credential, authentication, principal, role, group, tenant, permission và authorization decision.
2. Thiết kế quyết định quyền dựa trên `subject–action–resource–context` thay vì chỉ dùng `isAuthenticated` hoặc `isAdmin`.
3. Phân biệt danh tính người dùng cuối, danh tính workload và hành động được ủy nhiệm qua nhiều service.
4. Chọn cách biểu diễn quyền rõ ngữ nghĩa trong API, domain, worker, database và object storage.
5. Nhận diện lỗi do claim/header tự khai, role thiếu phạm vi, cache `ALLOW` cũ, quyền được chuyển tiếp sai và hành động xảy ra trước khi kiểm tra.
6. Thiết kế PEP/PDP/PIP phù hợp và kiểm thử để một chủ thể đã xác thực nhưng thiếu quyền **không tạo side effect** trên tài sản được bảo vệ.

## 2. Từ điển khái niệm: mỗi từ giải quyết một câu hỏi

| Khái niệm | Câu hỏi mà khái niệm trả lời | Ví dụ | Không được đánh đồng với |
|---|---|---|---|
| **Identity** | Chủ thể được hệ thống nhận diện là ai? | `user-17`, `report-worker` | Quyền hành động |
| **Credential** | Chủ thể đưa ra bằng chứng nào để xác thực? | Session credential, token, certificate | Danh sách quyền vô hạn |
| **Authentication (AuthN)** | Bằng chứng đã được kiểm tra hợp lệ chưa? | Token đúng issuer/audience/expiry | Được phép đọc tài liệu cụ thể |
| **Principal/subject** | Danh tính nào được dùng trong quyết định? | User, workload, principal được ủy nhiệm | Đối tượng sở hữu tài nguyên |
| **Role** | Nhóm trách nhiệm/khả năng được tổ chức định nghĩa là gì? | `tenant-editor`, `support-agent` | Một quyết định cho mọi object |
| **Group/membership** | Chủ thể thuộc nhóm hoặc tenant nào, ở thời điểm nào? | Thành viên tenant A | Quyền đọc mọi tài liệu của tenant A |
| **Permission** | Quyền thực hiện hành động nào trong phạm vi nào? | `document.share` trên tập tài liệu phù hợp | Vai trò hoặc trạng thái đăng nhập |
| **Action** | Đang cố thực hiện thao tác bảo vệ nào? | `read`, `export`, `delete`, `refund` | HTTP method hoặc tên endpoint đơn lẻ |
| **Resource** | Tài sản cụ thể nào chịu tác động? | `document-42` với owner, tenant, classification | ID do client tự khai là đủ tin |
| **Context** | Những điều kiện nào ảnh hưởng quyết định? | Trạng thái khóa, approval, thời hạn, cách ủy nhiệm | Một cờ `internal` chung |
| **Authorization (AuthZ)** | Có được thực hiện action trên resource theo policy hiện hành không? | `ALLOW` hoặc `DENY` có ngữ cảnh | Authentication |
| **Capability** | Bằng chứng quyền có phạm vi mà bên sở hữu có thể xuất trình | URL ký cho một object, token theo scope | Một URL khó đoán sống vô hạn |
| **Obligation** | Điều kiện bổ sung phải thực hiện để áp dụng quyết định | Audit bắt buộc, làm mờ dữ liệu | Ghi chú có thể bỏ qua khi `ALLOW` |

**Sự khác nhau đặc biệt quan trọng:** `Authentication succeeded` là một **kết quả xác minh danh tính**; `Authorization allowed document.read on D` là một **quyết định quyền có đối tượng và hành động**. Không nên đặt cùng một tên như `isValidUser` cho cả hai.

### 2.1. Identity cũng không nhất thiết chỉ là một username

Một cá nhân có thể có nhiều tài khoản; một tài khoản có thể tham gia nhiều tenant; một API key có thể đại diện cho một tích hợp; một workload identity đại diện cho process, không đại diện cho một người dùng cuối cụ thể. Danh tính được hệ thống coi là principal phải có **nguồn xác thực và ngữ cảnh rõ**.

Tên hiển thị, địa chỉ email hoặc trường `user_id` trong request không tự là bằng chứng principal. Một email có thể đổi, một username có thể bị tái sử dụng, còn token phải được xác minh theo hợp đồng với issuer. Với một thiết kế cần định danh bền vững, nên dùng định danh nội bộ ổn định hoặc cặp định danh phù hợp với nguồn phát hành, thay vì dựa vào tên hiển thị.

## 3. Mental model: từ danh tính tới một quyết định quyền

Luồng đúng không phải `token hợp lệ → có thể truy cập`. Nó có những bước phân biệt:

```mermaid
flowchart LR
    REQ["Request: action + resource"] --> AUTHN["AuthN: xác minh credential"]
    AUTHN --> SUB["Authenticated principal"]
    SUB --> PEP["PEP tại use case / tài sản"]
    REQ --> PEP
    PEP --> PDP["PDP: đánh giá policy"]
    PIP["PIP: owner, tenant, membership, trạng thái đáng tin"] --> PDP
    PAP["Policy đã phê duyệt + version"] --> PDP
    PDP -->|"VALID ALLOW đúng phạm vi"| PEP
    PDP -->|"DENY / UNKNOWN / ERROR"| PEP
    PEP -->|"Chỉ khi được phép"| DATA["DB / storage / business side effect"]
```

Vai trò:

- **AuthN** xác minh credential và thiết lập thông tin principal tin cậy ở phạm vi tương ứng.
- **PIP (Policy Information Point)** cung cấp thuộc tính có thẩm quyền: owner, tenant, membership, trạng thái, approval.
- **PDP (Policy Decision Point)** đánh giá policy theo chủ thể, hành động, tài sản và ngữ cảnh.
- **PEP (Policy Enforcement Point)** thực sự chặn hoặc cho phép hành động; không được bỏ qua `DENY`, `UNKNOWN` hoặc `ERROR`.
- **PAP (Policy Administration Point)** quản lý thay đổi và phiên bản policy theo quy trình phê duyệt.

Các vai trò là **logic**, không bắt buộc mỗi vai trò thành một microservice. Một ứng dụng có thể đánh giá policy bằng thư viện cục bộ rồi thực thi gần transaction; một hệ thống lớn có thể dùng PDP tập trung. Điều bắt buộc là **không nhầm trách nhiệm** và không tồn tại đường bypass quyền.

### 3.1. Một bất biến dễ kiểm tra

```text
Cho một request tác động lên tài sản bảo vệ:
  authenticated(principal) không tự suy ra authorized(principal, action, resource).
  chỉ một VALID_ALLOW được ràng buộc đúng scope mới cho phép thực thi.
  DENY, UNKNOWN, ERROR hoặc thiếu dữ kiện không tạo side effect được bảo vệ.
```

Một PEP gọi đúng PDP nhưng vẫn ghi DB **trước** khi kiểm tra kết quả đã vi phạm bất biến. Ngược lại, một resource có thể được bảo vệ bằng capability hợp lệ tại storage mà không cần gọi PDP từ xa từng byte; ngữ nghĩa quyền vẫn phải được giữ.

## 4. Principal, actor và subject: một request có thể mang nhiều danh tính

Trong hệ thống đơn giản, người đăng nhập cũng là người yêu cầu. Trong hệ thống phân tán, cần tách:

| Vai trò trong hành động | Ví dụ | Bằng chứng phải có |
|---|---|---|
| **Actor** | Nhân viên hỗ trợ `employee-8` thao tác trên console | Danh tính người thực sự kích hoạt thao tác |
| **Effective subject** | Khách hàng được đại diện trong phiên hỗ trợ, nếu policy cho phép | Ủy nhiệm có scope, mục đích, thời hạn và quyền |
| **Calling workload** | `support-api` gọi `document-service` | Workload identity và quyền gọi endpoint/action |
| **Resource owner** | `tenant-B` hoặc chủ sở hữu `user-B` | Metadata tài nguyên có thẩm quyền |
| **Approver** | Người duyệt xuất tài liệu nhạy cảm | Quy trình phê duyệt và điều kiện separation of duties |

Năm vai trò trên có thể khác nhau và **không được gộp vào trường `userId` duy nhất**. Một service được xác thực không tự thay thế được bằng chứng rằng user đằng sau nó có quyền. Một operator có quyền deploy cũng không mặc nhiên là owner của dữ liệu.

### 4.1. Hợp đồng ủy nhiệm tường minh

```text
Delegation:
  actor: nhân viên/service khởi phát đã xác minh
  on_behalf_of: chủ thể được đại diện, nếu có
  authority_source: nguồn cấp ủy nhiệm có thẩm quyền
  allowed_actions: tập hành động có phạm vi
  resource_scope: ticket/document/tenant được phép
  purpose: lý do/luồng nghiệp vụ đã phê duyệt
  validity: thời hạn, version, điều kiện thu hồi
  audit: lưu actor gốc, subject được đại diện và kết quả
```

Nếu hệ thống không có ủy nhiệm, không được tự tạo `on_behalf_of=admin` từ payload. Nếu một automation có **quyền hệ thống độc lập** thay vì hành động thay người dùng, cần định nghĩa chính xác quyền workload ấy và phân biệt nó với quyền user.

### 4.2. Không cho quyền tự mở rộng qua nhiều hop

Một user có `document.read` trên D gọi service A; A gọi service B. A không được biến yêu cầu đó thành `document.export_all` bằng cách dùng credential của B. Đây là nguy cơ *confused deputy*: service đặc quyền cao làm thay hành động mà chủ thể ban đầu không được phép.

Mỗi hop cần biết principal nào đang gọi, có ủy nhiệm gì, action nào được phép và tài sản nào được tác động. **Tính hợp lệ của danh tính không có tính bắc cầu thành toàn quyền.**

## 5. Credential, token và claim: bằng chứng gì được cung cấp?

Một token có thể chứa `sub`, `iss`, `aud`, `exp`, `scope`, nhóm hoặc role. Nhưng một claim **có ý nghĩa theo giao thức và nguồn phát hành**, không nên chuyển thành quyền mới chỉ vì chuỗi trông quen thuộc.

### 5.1. Các loại credential không hoán đổi tùy ý

| Bằng chứng | Công dụng điển hình | Điều phải xác minh | Sai lầm phổ biến |
|---|---|---|---|
| **Session** | Gắn request với phiên đăng nhập có hiệu lực | Danh tính, vòng đời phiên, chống chiếm đoạt và chính sách | Đã đăng nhập = được sửa mọi tài liệu |
| **OIDC ID token** | Cung cấp thông tin xác thực cho client đúng audience | Issuer, audience của client, chữ ký/hiệu lực theo giao thức | Dùng ID token như access token cho một API không dành cho nó |
| **Access token** | Chứng minh một dạng ủy quyền tới resource server theo giao thức đã định | Issuer/audience/scope/time và ràng buộc khác | Token đúng chữ ký nhưng sai audience vẫn được chấp nhận |
| **API key** | Nhận diện hoặc cấp khả năng theo chính sách tích hợp | Chủ sở hữu key, scope, storage, rotation, revoke | Key tồn tại = superuser |
| **Workload certificate/mTLS** | Xác minh peer/kênh trong service-to-service | Danh tính peer và trust chain/config tương ứng | mTLS = caller có thể đọc mọi tenant |
| **Signed URL/capability** | Cho một hành động hẹp trên object trong giới hạn | Chữ ký, object, action, điều kiện, hạn dùng | URL khó đoán mặc định an toàn vô hạn |

Một token OAuth hợp lệ có thể cấp quyền truy cập một API cụ thể, nhưng **resource server vẫn cần áp dụng chính sách đúng phạm vi của token và tài nguyên**. `scope=reports.read` chỉ mô tả phạm vi một loại hành động theo ngữ nghĩa hệ thống; nó không nhất thiết là quyền trên *mọi* report của *mọi* tenant.

### 5.2. Đừng cấp quyền chỉ từ một claim thiếu ngữ cảnh

```json
{
  "sub": "user-17",
  "role": "editor",
  "tenant": "tenant-A",
  "scope": "documents.read"
}
```

Ngay cả khi các claim trên đến từ token đã xác minh đúng issuer/audience/expiry, quyết định đọc `doc-A-7` vẫn có thể phụ thuộc owner, ACL, trạng thái khóa, phân loại, quyền được chia sẻ và chính sách tenant. Quyết định với `doc-B-9` còn phải xét chủ thể có quan hệ được ủy quyền tới B hay không.

**Sự khác biệt:** Claim có thể là **thuộc tính đầu vào đáng tin theo một phạm vi**, nhưng không tự chứng minh mọi điều kiện về resource và thời điểm. Đối với claim có vòng đời dài, cần xem thu hồi quyền và tính mới của membership.

### 5.3. Bản thân việc biết một identifier không tạo quyền

Đường dẫn `/users/42`, `/documents/123`, object key hoặc email là **định danh tài nguyên**, không phải bí mật ủy quyền theo mặc định. Nếu user A đổi ID sang B và đọc được dữ liệu, nguyên nhân là **thiếu authorization**, không phải do ID dễ đoán.

UUID ngẫu nhiên có thể giảm khả năng đoán ID, nhưng không thay kiểm tra quyền. Trường hợp capability được thiết kế dựa trên token không thể đoán cũng cần phạm vi, phát hành, hạn dùng, bảo vệ rò rỉ và thu hồi theo mô hình an ninh riêng.

## 6. Vai trò, quyền và phạm vi: không phải một quan hệ 1–1

**Role-Based Access Control (RBAC)** thường ánh xạ các vai trò vào quyền. Tuy nhiên, role **phải có phạm vi** và quyết định còn phụ thuộc tài sản/điều kiện. `editor` ở tenant A không phải `editor` toàn hệ thống; `admin` vận hành cluster không phải `admin` dữ liệu khách hàng.

### 6.1. Ví dụ role có phạm vi

| Principal | Vai trò / quan hệ | Phạm vi | Có thể được phép | Không tự được phép |
|---|---|---|---|---|
| Alice | `tenant-editor` | Tenant A | Sửa tài liệu A khi policy cho phép | Sửa tài liệu tenant B |
| Bob | `document-viewer` | Tài liệu D | Đọc D | Xóa, chia sẻ D hoặc đọc tài liệu khác |
| Carol | `support-agent` | Ticket T, thời hạn xác định | Xem một số trường cần xử lý T | Xuất toàn bộ dữ liệu khách hàng |
| Deploy bot | `deploy-service` | Service S | Deploy artifact đã duyệt lên S | Đọc secret khách hàng hoặc sửa IAM toàn account |
| Report worker | `report-generate` | Job J/cell C | Tạo báo cáo được cấp | Xuất dữ liệu ngoài job hoặc sửa bucket policy |
| Tenant owner | `tenant-admin` | Tenant A | Quản trị một số thành viên/quyền tenant | Vượt chính sách dữ liệu riêng tư của mọi người trong A |

**Role không nên trở thành một boolean toàn cục `isAdmin`.** Nếu cần quyền quản trị, xác định **admin của miền nào và được làm action gì**. Các quyền nhạy cảm như thay policy, xem dữ liệu, cấp role và xóa audit thường cần phân chia rõ.

### 6.2. RBAC, ABAC, ReBAC, ACL và capability giải những bài toán khác nhau

| Mô hình | Câu hỏi trọng tâm | Phù hợp cho | Điểm cần thận trọng |
|---|---|---|---|
| **RBAC** | Role nào được làm loại hành động nào? | Quyền theo chức năng nhóm | Role explosion; role sai phạm vi; membership lỗi thời |
| **ABAC** | Thuộc tính subject, action, resource, context thỏa điều kiện không? | Classification, tenant, thời hạn, trạng thái | Provenance, tính mới và ngữ nghĩa kết hợp rule |
| **ReBAC** | Có quan hệ quyền nào nối subject với resource? | Owner, sharing, thành viên dự án | Đồ thị quan hệ có vòng đời và được ủy quyền cập nhật đúng |
| **ACL** | Tài nguyên cụ thể cấp quyền cho ai? | Tệp, thư mục, object | Cập nhật/thu hồi và đánh giá quy mô lớn |
| **Capability** | Bên cầm token có quyền cụ thể nào? | URL tải file, quyền một thao tác có hạn | Bearer leak, scope, TTL và chính sách thu hồi |

Các mô hình có thể được **kết hợp**. Ví dụ `tenant-editor` là role, quan hệ `owner` do ReBAC xác định, trạng thái `shareLocked=false` là thuộc tính, còn quyền tải kết quả được chuyển thành capability ngắn hạn. Điều quan trọng là **chỉ có một ngữ nghĩa quyền có thể giải thích và kiểm thử**, thay vì mỗi layer diễn giải khác nhau.

### 6.3. Quyền nên được mô hình hóa bằng hành động có ý nghĩa

```text
document.read
document.update
document.share
document.export
document.delete
document.manage_permissions
tenant.manage_members
platform.manage_policy
```

Không nên suy rằng quyền `read` cấp `export` hoặc quyền `update` cấp `manage_permissions`. Một `GET` có thể thực hiện export nhạy cảm; một `POST` có thể chỉ tạo dữ liệu phi nhạy cảm. **HTTP method không đủ định nghĩa action**.

## 7. Tenant và ownership: hai khái niệm dễ bị trộn với identity

Một người có thể thuộc nhiều tenant; tài liệu có owner khác với tenant; một service có nhiệm vụ xuyên tenant có thẩm quyền được cấp rõ; một tenant admin vẫn có thể không được đọc hồ sơ hạn chế. Vì vậy:

- `subject.tenant_id`: thông tin chủ thể thuộc phạm vi nào, được xác minh từ nguồn nào?
- `resource.tenant_id`: thuộc tính tài nguyên do nguồn dữ liệu có thẩm quyền cung cấp.
- `resource.owner_id`: quan hệ sở hữu hiện hành, không tự bằng `subject.id`.
- `requested_tenant_id`: **dữ liệu client yêu cầu**, không tự được dùng để cấp quyền.
- `authorized_scope`: tập tài sản/hành động mà chính sách cho chủ thể sử dụng.

### 7.1. Bất biến cho SaaS đa tenant

```text
T1. User có token hợp lệ của tenant A không tự đọc được tài liệu tenant B.
T2. User có quyền quản lý một tài liệu không tự quản lý toàn bộ tenant.
T3. Đổi path/query/body tenant_id không đổi được scope đã xác minh.
T4. Một worker có quyền hệ thống phải chứng minh đúng nhiệm vụ và phạm vi.
T5. Copy, export, cache, backup và signed URL không làm mất chính sách nguồn.
```

### 7.2. Một lỗi IDOR/BOLA kinh điển

```text
GET /documents/doc-B-42
Authorization: Bearer <token hợp lệ cho user A>

Insecure:
  requireAuthenticated()
  return documentRepository.findById("doc-B-42")

Expected:
  principal = authenticate()
  document = trustedRepository.load("doc-B-42")
  requireAuthorized(principal, "document.read", document, context)
  return scopedContent(document)
```

Ví dụ chỉ thể hiện **vị trí quyết định quyền**. Một implementation thực tế cần xử lý không tồn tại/không đủ quyền theo chính sách tránh lộ thông tin, giao dịch và cache. Việc kiểm tra `principal.tenant == document.tenant` là **một điều kiện** nếu chính sách yêu cầu, nhưng có thể chưa đủ nếu còn ACL, classification, lock hoặc exception chia sẻ xuyên tenant hợp lệ.

## 8. Clear abstractions trong mã: làm rõ dữ liệu nào đã xác thực

Một vấn đề lớn là dùng cùng kiểu `string` cho user ID do client gửi, user ID lấy từ token, owner ID từ database và tenant ID trong route. Khi đó lập trình viên dễ chuyển giá trị từ nguồn chưa tin vào hàm phân quyền như thể đã xác minh.

### 8.1. Một API mơ hồ

```typescript
// Mã minh họa anti-pattern.
async function canAccess(userId: string, objectId: string): Promise<boolean> {
  return Boolean(userId && objectId);
}

// Không biểu diễn action, tenant, nguồn identity, policy hoặc lỗi.
if (await canAccess(req.body.userId, req.params.id)) {
  return download(req.params.id);
}
```

Lỗi không chỉ nằm trong hàm giả định đơn giản ở trên: **interface** `canAccess(userId, objectId)` cũng quá thiếu ngữ nghĩa. Nó không cho biết identity đến từ đâu, hành động cần đánh giá là gì, tài nguyên có thuộc tính nào và lỗi phụ thuộc phải xử lý thế nào.

### 8.2. Một hợp đồng rõ ràng hơn

```typescript
// TypeScript minh họa thiết kế interface, không phải thư viện đã hoàn thiện.
type VerifiedPrincipal = Readonly<{
  subjectId: string;
  issuer: string;
  audience: string;
  principalType: "user" | "workload";
}>;

type ProtectedAction =
  | "document.read"
  | "document.share"
  | "document.export"
  | "document.delete";

type TrustedDocument = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  classification: string;
  version: number;
}>;

type AuthzRequest = Readonly<{
  principal: VerifiedPrincipal;
  action: ProtectedAction;
  resource: TrustedDocument;
  context: Readonly<{ purpose: string; delegatedActorId?: string }>;
}>;

type Decision =
  | { outcome: "ALLOW"; policyVersion: string; validUntil?: string }
  | { outcome: "DENY"; policyVersion: string }
  | { outcome: "UNKNOWN" | "ERROR"; reasonCode: string };

interface Authorizer {
  evaluate(request: AuthzRequest): Promise<Decision>;
}
```

Tên kiểu `VerifiedPrincipal` và `TrustedDocument` **không tự tạo bằng chứng bảo mật**. Chỉ những adapter đã xác minh credential, issuer/audience và đọc metadata từ nguồn có thẩm quyền mới được xây các giá trị ấy; runtime validation và quyền gọi constructor phải được bảo vệ theo ngôn ngữ/framework. Trong nhiều ngôn ngữ, caller vẫn có thể ép kiểu hoặc tạo object giả, nên cần đặt **ranh giới tin cậy và logic xác minh thực tế**.

### 8.3. Biểu diễn lỗi không phải boolean

Một policy service timeout **không phải `DENY` theo nghĩa policy**, cũng không phải `ALLOW`. Hợp đồng nên phân biệt:

- `ALLOW`: Có đủ điều kiện cho phép trong phạm vi đã xét.
- `DENY`: Policy đã đánh giá và từ chối.
- `UNKNOWN`: Thiếu dữ kiện hoặc không thể xác định quyết định.
- `ERROR`: Đánh giá bị lỗi kỹ thuật hoặc dependency.

PEP chỉ thực thi khi nhận **`VALID_ALLOW` đúng subject/action/resource/context và thời hạn**. Phân biệt trạng thái nội bộ giúp xử lý vận hành chính xác nhưng không tạo đường fail-open.

## 9. Đặt enforcement ở đâu để không bị đi vòng?

Tách abstraction không có nghĩa tập trung mọi kiểm tra vào gateway rồi bỏ ở backend. Chức năng nào có thể tạo side effect hoặc trả dữ liệu nhạy cảm phải có cơ chế quyền phù hợp tại điểm thực thi hoặc đường cấp capability được đánh giá.

| Điểm vào | Danh tính có thể có | Chính sách cần kiểm tra | Cơ chế thực thi |
|---|---|---|---|
| Browser → API | User principal từ session/access token | `document.read/share` theo object | Application PEP + truy vấn/role phù hợp |
| Service → API nội bộ | Workload principal và ủy nhiệm nếu có | Workload được action nào; user được object nào | mTLS/token + authorization ở service |
| Queue → worker | Producer/workload và job reference | Job còn hiệu lực, action/scope cho resource | Worker PEP, DB/storage role theo nhiệm vụ |
| User → result CDN/storage | User session hoặc capability đã cấp | Có quyền tải object cụ thể, trong hạn | Download PEP hoặc storage verify capability |
| Support → admin API | Nhân viên và phiên hỗ trợ | Mục đích, ticket, action và tài sản | Scope/session PEP và audit |
| Runtime → IAM/KMS | Workload identity | Chỉ quyền hệ thống cần thiết | IAM/key policy, không cấp admin ngầm |
| Backup/analytics | Job identity | Mục đích xử lý và phạm vi dữ liệu sao | Role backup, chính sách lưu giữ và truy xuất |

**Complete mediation** nhắc mọi truy cập được bảo vệ phải có quyết định thực thi hợp lệ. **Non-bypassability** nhắc không được có đường thay thế đạt cùng tác động khi thiếu quyền. Một API trả `403` nhưng đã enqueue job trước đó vẫn vi phạm.

### 9.1. Phân quyền và kiểm soát hạ tầng bổ sung cho nhau

AuthZ tại API có thể xét quan hệ owner và trạng thái nghiệp vụ. DB role/RLS hoặc điều kiện truy vấn có thể giảm ảnh hưởng khi một handler quên lọc tenant. Storage private và IAM hạn quyền có thể chặn đường tải trực tiếp không được cấp phép. Các lớp này không nhất thiết lặp cùng policy từng chữ, nhưng phải **bảo vệ cùng bất biến từ những hướng khác nhau**.

Không được dùng `DB connection exists`, `mTLS valid` hoặc `internal network` làm chứng nhận quyền nghiệp vụ.

## 10. Case study: Document SaaS có ba kiểu principal

Một nền tảng tài liệu dùng chung cho tenant A và B. Có:

- **Alice:** người dùng tenant A, được đọc tài liệu `A1`, không được xem `B1`.
- **Bob:** người dùng tenant A có `document.share` đối với `A1`, nhưng tài liệu có thể bị khóa chia sẻ.
- **Support agent:** nhân viên có quyền xem dữ liệu tối thiểu theo ticket, không có quyền tải hàng loạt.
- **Export worker:** process tạo báo cáo có quyền hệ thống theo job, không có toàn quyền quản trị DB.
- **Platform operator:** có quyền deploy/khôi phục dịch vụ trong phạm vi, không tự có quyền đọc mọi nội dung khách hàng.

### 10.1. Sơ đồ luồng

```mermaid
flowchart TD
    USER["User / support actor"] --> GW["Gateway: AuthN và route"]
    GW --> DOC["Document API: PEP theo action/resource"]
    DOC --> P["PDP + trusted PIP"]
    P --> DOC
    DOC --> DB[("Metadata + scoped DB")]
    DOC --> Q["Export queue: job reference"]
    Q --> W["Export Worker: workload PEP"]
    W --> DB
    W --> ST["Private result storage"]
    USER --> DL["Download PEP / bounded capability"]
    DL --> ST
    ADMIN["Platform operator / CI-CD"] --> CTRL["Control plane được hạn quyền"]
    CTRL -. "Không thay quyền đọc dữ liệu" .-> DB
```

**Hai nhóm ranh giới độc lập:** user/support/worker là các principal khác nhau; control plane có quyền cấu hình **không đồng nghĩa** với quyền nội dung dữ liệu. Một đường nội bộ từ worker tới DB không tự được xuất `B1` theo tham số tùy ý.

### 10.2. Bảng chính sách minh họa

| Principal và hành động | Tài sản/ngữ cảnh | Kết quả mong đợi | Lý do |
|---|---|---|---|
| Alice `document.read` | A1, quyền hiện hành hợp lệ | `ALLOW` | Đúng người, action, resource và policy |
| Alice `document.read` | B1, không có grant xuyên tenant | `DENY` | Identity hợp lệ nhưng thiếu quyền trên B1 |
| Alice `document.share` | A1, chỉ có read | `DENY` | `read` không kéo theo `share` |
| Bob `document.share` | A1, shareLocked=true | `DENY` | Có quyền chức năng nhưng điều kiện tài nguyên cấm |
| Support `document.read` | A1 ngoài ticket/phiên | `DENY` | Danh tính nhân viên không tự tạo scope |
| Worker `report.execute` | Job J đã xác minh, được ủy quyền rõ | `ALLOW` trong phạm vi J | Nhiệm vụ hệ thống cụ thể, không dùng quyền Alice tùy ý |
| Worker `tenant.manage_policy` | Tenant B | `DENY` | Không có quyền control plane |
| Operator `document.read` | B1 không có quyền nội dung | `DENY` | Vận hành hạ tầng khác quyền dữ liệu |

### 10.3. Quyết định quyền phải đi cùng tác dụng được bảo vệ

Giả sử Alice nhờ API tạo một job export theo `reportId=B1`. API có thể đã xác thực Alice, nhưng **phải kiểm tra `report.export` trên B1 trước khi tạo job**. Worker khi chạy phải xác minh nguồn job, scope và điều kiện thực thi. File kết quả phải được lưu private, và **quyền tải kết quả** là một hành động khác có PEP/capability phù hợp.

Một quyết định “Alice đã đăng nhập” không thể thay thế ba chính sách độc lập: `export.create`, `export.execute`, `result.download`.

## 11. Sai lầm khi dùng role và cờ boolean làm “quyền tổng quát”

Các tên sau thường làm interface trở nên khó hiểu:

```text
isValidUser()
isEmployee()
isAdmin()
isTrustedClient()
hasAccess()
isInternal()
isAuthorized()
```

Nếu không có action/resource/scope, chúng là **các nhãn mơ hồ**, không phải điều kiện đủ cho thao tác được bảo vệ. Một người có thể là admin **của tenant A**, có thể đăng nhập trong mạng công ty, nhưng vẫn không được `payment.refund` trên tenant B.

| Anti-pattern | Sai lầm ngữ nghĩa | Cách diễn đạt rõ hơn |
|---|---|---|
| `if isAuthenticated: return document` | AuthN bị dùng như AuthZ | `authorize(document.read, D, context)` |
| `if role == "admin": allow` | Không xác định miền role/action | `tenant.manage_members` trên tenant A |
| `if isEmployee: exportAll` | Công việc nội bộ thành superuser | Support scope theo ticket/action/time |
| `if isInternal: skipAuth` | Vị trí mạng thành quyền | Workload identity + policy action/resource |
| `if accessToken: allow` | Có token là đủ dù chưa xác minh | Kiểm tra issuer, audience, hiệu lực và quyền |
| `if job.authorized: execute` | Boolean trong message thành policy | Xác minh job, scope, trạng thái, ủy quyền tại execution |
| `if user.tenantId == path.tenantId` | Tenant từ path có thể tự khai | So với thuộc tính resource và membership đáng tin |
| `if canRead(D): delete(D)` | Action không tương đương | Quyền `document.delete` riêng |
| `if featureEnabled: letUserExport` | Feature flag bị dùng làm permission | Entitlement/feature availability và AuthZ là hai quyết định khác nhau |
| `if userOwnsFolder: readAllChildren` | Kế thừa quyền không được định nghĩa | Kiểm tra policy của từng resource hoặc rule kế thừa được phê duyệt |

**Một abstraction tốt phải làm lựa chọn nguy hiểm khó xảy ra do nhầm tên hàm.** Tuy nhiên, đặt tên tốt không thay runtime enforcement, kiểm thử và quyền hạn thực tế ở DB/storage.

## 12. Feature entitlement, business state và permission khác nhau

Sản phẩm thường có các khái niệm:

- `planAllowsExport`: gói thuê bao có tính năng export.
- `featureFlagExportEnabled`: chức năng đã bật cho môi trường/nhóm thử nghiệm.
- `resourceIsReady`: báo cáo đã hoàn tất và sẵn sàng tải.
- `userCanExportReport`: người dùng có quyền xuất **báo cáo cụ thể**.

Đây là **những điều kiện có thể cùng cần thiết**, nhưng không được thay nhau.

```text
ALLOW export only when:
  principal is verified
  AND principal is authorized for report.export on this report
  AND entitlement allows this functionality
  AND report state permits export
  AND required approval/context conditions are satisfied
```

Một feature flag vốn được triển khai cho rollout có thể được một nhóm vận hành bật tùy ý; nếu dùng nó làm quyết định quyền duy nhất sẽ biến **quyền thay đổi cấu hình sản phẩm** thành **quyền đọc dữ liệu khách hàng**. Cần bảo vệ riêng entitlement, policy và control plane.

**Độ rõ của abstraction** giúp việc thay gói dịch vụ không vô tình mở rộng quyền trên dữ liệu, và thay role không phá các điều kiện trạng thái nghiệp vụ.

## 13. Trust boundary: phân biệt nguồn dữ liệu với nguồn thẩm quyền

Một lớp có thể nhận danh tính và thuộc tính từ nhiều nguồn. Trước khi quyết định `ALLOW`, cần hỏi: **nguồn này thực sự có thẩm quyền khẳng định điều gì?**

| Thuộc tính / assertion | Nguồn có thể phù hợp | Không tự chấp nhận từ |
|---|---|---|
| User principal | Phiên/token được xác minh đúng hợp đồng của issuer | `req.body.userId`, header `X-User-Id` tùy ý |
| Workload principal | Chứng chỉ hoặc access token service được xác minh, đúng audience | Chỉ vì caller có IP trong VPC |
| Tenant membership | Nguồn membership có quyền cập nhật được kiểm soát | Path `/tenants/{tenantId}` hoặc query do client chọn |
| Resource owner | Metadata tài liệu có thẩm quyền | `ownerId` trong payload của người muốn truy cập |
| Role của người dùng | IdP/directory hoặc hệ thống quyền theo miền xác định | Trường `isAdmin=true` trong message |
| Approval | Quy trình phê duyệt có actor, action, resource, thời hạn | `approved=true` do requester tự gửi |
| Classification | Hệ thống phân loại và quản trị nhãn có kiểm soát | Cờ `public` do uploader tự đặt khi muốn xuất bản |
| Policy version | Artifact policy được phê duyệt và phân phối | Yêu cầu client “dùng phiên bản policy cũ” |
| Kết quả tác vụ | Workload/queue có nguồn được xác minh, gắn với job và đối tượng | Một file nội bộ hoặc bản ghi log bất kỳ |

### 13.1. Đặc biệt thận trọng với proxy header

Backend có thể được gateway truyền `X-User-Id`, `X-Tenant-Id` hoặc các assertion khác. Chỉ tin những giá trị này khi có **giao ước tin cậy về kênh, nguồn, cách xóa/ghi đè header từ client và đường gọi trực tiếp**. Nếu backend bị gọi từ nội bộ mà vẫn tin header do caller có thể đặt, mọi bảo đảm về identity ở gateway có thể bị đi vòng.

Một assertion được xác minh rằng “user là Alice” vẫn **không** trả lời Alice có `document.delete` trên D hay không. Cần authorization theo tài nguyên tại nơi có thể chặn hành động.

### 13.2. Nhầm lẫn từ tên gọi `internal`, `system`, `trusted`

Service `internal-sync` có thể được phép đồng bộ **một tập tài nguyên**. Nó không nên được cấp quyền toàn DB chỉ vì tên có chữ `internal`. Một giá trị `systemUser=true` trong database cũng không đủ nếu được tạo bởi chức năng nhập dữ liệu hoặc thay đổi tùy ý.

**Quy tắc review:** Khi thấy một tên mang ý nghĩa “đáng tin”, hãy buộc nó trả lời được ba câu: *tin về thuộc tính nào, do ai xác minh, dùng trong loại quyết định nào?*

## 14. Danh tính giữa các service và nguy cơ confused deputy

Ở một request có nhiều hop, có thể đồng thời tồn tại:

- **End-user principal:** người bắt đầu hành động.
- **Caller workload principal:** service đang kết nối tại hop hiện tại.
- **Effective/delegated subject:** chủ thể mà hành động được thực hiện thay mặt.
- **Resource owner/tenant:** dữ liệu/đối tượng thuộc phạm vi nào.

Mô hình đúng không cho phép một service biến `user A` thành `platform-admin` chỉ vì nó dùng token kỹ thuật mạnh hơn ở hop sau.

```mermaid
sequenceDiagram
    participant U as User A
    participant G as Gateway
    participant A as Document API
    participant B as Export Service
    participant P as Policy / trusted attributes
    participant D as Data store
    U->>G: Access token, yêu cầu export D
    G->>G: Xác minh issuer/audience/expiry
    G->>A: User principal được ràng buộc nguồn
    A->>P: Kiểm tra document.export trên D
    P-->>A: Decision có phạm vi
    alt User được xuất D
        A->>B: Scoped job reference, workload identity
        B->>P: Xác minh job và quyền thực thi
        P-->>B: ALLOW đúng job và resource
        B->>D: Đọc/ghi trong phạm vi credential B
    else Thiếu VALID ALLOW
        A-->>U: Không thực hiện export
    end
```

### 14.1. mTLS và service identity giải quyết câu hỏi nào?

mTLS có thể xác thực peer workload và bảo vệ kênh theo cấu hình tin cậy. Nó không tự chứng minh `service-A` được thực hiện action `refund.create` trên mọi đơn hàng. Service đích còn phải kiểm tra **quyền của workload**, và nếu hành động thay người dùng, **quyền/ủy nhiệm của user** trong phạm vi tương ứng.

Với OAuth hoặc một cơ chế ủy nhiệm khác, có thể cân nhắc token exchange hoặc token có scope/audience hẹp nếu hạ tầng hỗ trợ. Không nên chuyển tiếp ID token cho một API ngoài audience của nó hoặc đưa access token người dùng quyền rộng vào nhiều queue/log/service không cần thiết.

### 14.2. Một hợp đồng gọi downstream

```text
Request to Export Service:
  caller_workload: report-api, được xác minh qua kênh/token
  job_reference: job-72, có nguồn và toàn vẹn
  operation: report.export
  resource: report-D, tenant A, phiên bản phù hợp
  end_user_or_system_authority: nguồn đã cấp phép tương ứng
  validity: thời hạn và điều kiện thu hồi

Export Service phải:
  1. Xác thực workload và quyền được gọi operation.
  2. Xác minh job/resource/tenant/action từ nguồn có thẩm quyền.
  3. Áp dụng chính sách thực thi/capability còn hiệu lực.
  4. Dùng credential DB/storage giới hạn theo nhiệm vụ.
  5. Từ chối nếu thiếu bằng chứng, không tin một boolean trong payload.
```

**Least privilege** ở tầng dữ liệu rất quan trọng: nếu Export Service dùng DB superuser đọc mọi tenant, một bug trong kiểm tra quyền vẫn có thể khiến phạm vi ảnh hưởng lớn. Giảm quyền của workload có thể giới hạn hậu quả khi một lớp policy gặp lỗi.

## 15. Job bất đồng bộ: quyền tạo tác vụ và quyền thực thi không giống nhau

Một người tạo job xuất dữ liệu lúc 09:00, nhưng worker chạy lúc 10:00. Người đó có thể đã bị thu hồi quyền, tài liệu đổi phân loại hoặc một phiên ủy nhiệm đã hết hạn. **Identity của user và câu `authorized:true` tại lúc enqueue không tự chứng minh quyền ở thời điểm thực thi.**

| Giai đoạn | Actor và quyền cần xét | Tác động phải kiểm soát |
|---|---|---|
| **Create job** | Người dùng hoặc workload có quyền yêu cầu action với resource | Không enqueue job trái phạm vi |
| **Dispatch/consume** | Producer/consumer có identity và quyền trên queue/topic | Không nhận job giả, sửa tenant, replay ngoài chính sách |
| **Execute** | Worker có nhiệm vụ hợp lệ; quyền được cấp trước hoặc quyền hiện hành theo policy | Không đọc dữ liệu khác scope hoặc thực hiện side effect sai |
| **Publish result** | Service có quyền tạo object kết quả và chính sách chia sẻ rõ | Không công khai mặc định hoặc lưu vào bucket sai |
| **Download result** | Người tải có quyền hiện hành hoặc capability hợp lệ theo thiết kế | Không tải kết quả của tenant khác, link quá hạn |
| **Cancel/retry** | Quyền hủy/tái chạy và trạng thái tác vụ phù hợp | Không tạo hai bản xuất hoặc vượt giới hạn phê duyệt |

### 15.1. Khi nào không cần hỏi lại quyền user ở mỗi bước?

Một nghiệp vụ có thể **cấp quyền cho một tác vụ dài** trong thời hạn xác định: job tiếp tục chạy dù user đăng xuất, nhưng chỉ trên object/action đã được cấp, với điều kiện thu hồi và nơi trả kết quả rõ. Đây là mô hình ủy nhiệm hợp lệ khi **policy định nghĩa rõ**. Nếu nghiệp vụ yêu cầu quyền hiện hành tại lúc chạy, worker phải đánh giá lại. Không được tự chọn một mô hình chỉ để tránh kiểm tra.

### 15.2. Idempotency không phải authorization

`idempotencyKey` có thể giúp chống xử lý lại cùng một tác vụ, nhưng không chứng minh actor có quyền tạo tác vụ. Ngược lại, job đã được cấp quyền vẫn cần chống replay, kiểm tra hạn dùng và đối soát side effect khi timeout. Hai lớp giải hai vấn đề khác nhau:

- **Authorization:** Có được thực hiện hành động này không?
- **Idempotency/state management:** Một yêu cầu hợp lệ được thực thi bao nhiêu lần và khi nào?

**Bỏ nhầm lẫn giữa hai abstraction này** đặc biệt quan trọng ở tác vụ hoàn tiền, xóa dữ liệu, gửi thông báo hoặc cấp quyền.

## 16. Cache quyết định: `ALLOW` không phải thuộc tính vĩnh viễn của identity

Một lỗi thường gặp là lưu:

```text
authzCache["user-17"] = true
```

Sau đó mọi endpoint chỉ nhìn `true` để cho phép. Nhưng quyền không phải nhãn cố định của user; nó phụ thuộc action, resource, tenant, policy và nhiều thuộc tính thay đổi theo thời gian.

### 16.1. Mô hình cache theo quyết định có phạm vi

```text
DecisionScope:
  verified_subject
  delegated_actor_if_any
  action
  resource_identity
  relevant_resource_state / version
  verified_tenant / relationship
  policy_version
  relevant_membership_version / revocation state
  expiry_or_invalidation_conditions
```

Đây là **mô hình các yếu tố phải được bảo vệ**, không buộc mọi hệ thống đưa toàn bộ thành phần vào chuỗi key. Có thể dùng cơ chế invalidation hoặc giới hạn TTL phù hợp. Cần định nghĩa **độ trễ thu hồi tối đa chấp nhận được** cho từng loại quyền, thay vì chấp nhận `ALLOW` cũ vô hạn.

| Rủi ro cache | Biểu hiện | Biện pháp |
|---|---|---|
| Thiếu action | `ALLOW read` dùng để `delete` | Gắn action hoặc cấu trúc cache phân biệt rõ |
| Thiếu resource | Quyền đọc D1 bị áp vào D2 | Gắn resource và quan hệ quyền tương ứng |
| Thiếu tenant/context | Cache A trả kết quả cho B | Xác minh tenant và context theo policy |
| Quyền bị thu hồi | User rời nhóm nhưng cache còn `ALLOW` | TTL, invalidation, version hoặc thu hồi có cam kết |
| Policy rollout | PDP/PEP khác version, rule không đồng bộ | Versioning, compatibility và fail secure khi không phù hợp |
| Cache poisoning | Workload ít tin cậy ghi quyết định `ALLOW` | ACL, nguồn quyết định có thẩm quyền, hạn quyền cache |
| PDP timeout | Dùng mọi bản cache `ALLOW` không hạn | Chỉ dùng kết quả còn hợp lệ theo policy; nếu không, không thực thi |

### 16.2. Signed URL là capability, không phải “identity đã qua kiểm tra”

Một API có thể đánh giá `document.download` rồi phát URL ký để client tải trực tiếp từ storage. Cơ chế này hợp lý nếu URL được cấp đúng action/object, có thời hạn, nơi sử dụng xác minh và đáp ứng chính sách thu hồi. Nó không yêu cầu storage biết danh tính người dùng ở từng byte nếu capability đã được thiết kế đúng.

Tuy nhiên, URL có thể là **bearer capability**: ai giữ URL có thể sử dụng trong phạm vi được cấp. Không nên lưu nó vào log công khai, gửi qua kênh không phù hợp hoặc để hạn dùng dài hơn cam kết thu hồi. Một URL khó đoán không có kiểm soát quyền phát hành **không tự là giải pháp phân quyền**.

## 17. TOCTOU: đã được phép lúc kiểm tra chưa chắc còn được phép lúc dùng

**Time-of-check/time-of-use (TOCTOU)** là khoảng giữa lúc hệ thống đánh giá điều kiện và lúc thực sự truy cập tài sản. Sự khác biệt này dễ xảy ra khi kiểm tra quyền ở một layer và thao tác ở layer khác.

Ví dụ:

1. API xác minh Bob là owner và được `document.share` trên D ở trạng thái `UNLOCKED`.
2. Một tác vụ khác chuyển D sang `LOCKED` hoặc thu hồi một grant cần thiết.
3. API tạo bản ghi chia sẻ dựa trên quyết định cũ mà không kiểm tra điều kiện sử dụng.

Đây là lỗi dù identity Bob đã được xác thực và PDP từng trả `ALLOW`.

### 17.1. Giảm khoảng trống ở điểm ghi

```sql
-- Minh họa điều kiện trên dữ liệu tại thời điểm ghi.
-- :verified_tenant_id phải đến từ ngữ cảnh đáng tin.
UPDATE documents
SET sharing_state = :next_state,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND sharing_state = :expected_state
  AND version = :expected_version;
```

Sau truy vấn, phải kiểm tra **số hàng bị tác động**. Không ghi thành công nếu điều kiện không còn đúng. Câu SQL chỉ xử lý một phần điều kiện đối tượng/trạng thái, **không thay policy về chủ thể và quyền chia sẻ**; nếu membership thay đổi độc lập, cần cơ chế nhất quán/tái kiểm tra phù hợp.

### 17.2. RLS và connection pool là cơ chế bổ sung, không phải bằng chứng AuthZ đầy đủ

Một database có Row-Level Security có thể giới hạn truy vấn theo tenant hoặc quan hệ quyền khi được cấu hình đúng. Nhưng cần xét role owner/superuser hoặc bypass, cách đặt ngữ cảnh tenant, quyền trên view/function, connection pool giữ session variable và các bản sao dữ liệu.

Nếu mọi request dùng một DB account được quyền đọc toàn bộ và app có thể tùy ý đặt tenant context, RLS đơn lẻ có thể **không giới hạn được hậu quả của app process bị chiếm quyền**. Cần review threat model và quyền hiệu lực chứ không chỉ sự tồn tại của một policy.

## 18. Fail secure: tách `không biết ai` khỏi `không có quyền`

Khi thiếu credential, có thể chưa xác thực được identity. Khi token hợp lệ nhưng PDP không đủ metadata, có thể chưa xác định được permission. Khi role bị thu hồi, policy có thể từ chối. Cả ba tình huống đều **không cho thực hiện protected action**, nhưng phải được xử lý khác nhau về điều tra, log và trải nghiệm API.

| Tình huống | Sai lầm phổ biến | Hành vi phù hợp |
|---|---|---|
| Không xác thực được token | Dùng `userId` do request khai | Không thiết lập principal; từ chối hành động |
| Token đúng chữ ký nhưng sai audience | Coi bất kỳ token hợp lệ nào là quyền | Không dùng token làm bằng chứng cho API này |
| Principal hợp lệ, không có grant | Dựa vào `isAuthenticated` để mở quyền | Quyết định `DENY`; không thực thi |
| Metadata resource thiếu | Suy tenant/owner từ body hoặc mặc định public | Không tự cấp quyền; trả lỗi an toàn |
| PDP `UNKNOWN` | Coi “không thấy DENY” như `ALLOW` | Không thực thi, xử lý thiếu dữ kiện theo chính sách |
| PDP `ERROR`/timeout | Cho qua nếu request từ mạng nội bộ | Không cấp `ALLOW` mới; có thể chờ/đánh giá bằng cache hợp lệ |
| Workload service không có scope | Cho vì service chạy trong VPC | Từ chối action/resource không được phép |
| Job hết hạn | Dùng `authorized:true` cũ | Không thực thi ngoài điều kiện đã cấp |
| Quyền bị thu hồi | Đọc từ cache `ALLOW` vô thời hạn | TTL/invalidation và cam kết thu hồi |
| Audit bắt buộc thất bại | Cấp grant trước rồi bỏ qua việc ghi audit | Thiết kế ghi bền vững/outbox/transaction theo yêu cầu hoặc không thực thi |
| Gateway lỗi | Mở backend route nội bộ không auth | Kênh dự phòng có kiểm soát tương ứng, không bypass |
| Break-glass | Nhân viên nội bộ tự dùng admin credential không hạn | Phạm vi, thời hạn, xác thực mạnh, cảnh báo và hậu kiểm |

### 18.1. Trả HTTP status khác với quyết định bảo mật

Một ứng dụng có thể trả mã `401` khi chưa xác thực, `403` khi bị từ chối hoặc `5xx` khi dependency lỗi, tùy giao thức/chính sách tránh lộ thông tin. Điều quan trọng là không biến cách hiển thị lỗi thành **cách tự cấp quyền**, và không để thông báo lỗi tiết lộ tài nguyên mà caller không được biết.

### 18.2. Đúng trạng thái response chưa đủ

Nếu API đã enqueue job, tạo object, trừ tiền hoặc cấp grant **trước khi** kiểm tra rồi mới trả `403`, kết quả là một hành động trái quyền đã xảy ra. Kiểm thử phải xem DB, queue, storage, IAM và hệ thống bên ngoài, không chỉ mã HTTP và log `authorization denied`.

## 19. Architecture review: câu hỏi nào phát hiện sự nhầm lẫn?

Để review một kiến trúc, hãy bắt đầu từ **hành động được bảo vệ**, không bắt đầu từ câu “đã có AuthN/AuthZ library chưa?”:

1. **Chọn hành động và tài sản:** `document.read`, `document.share`, `report.export`, `refund.create`, `iam.grantRole`.
2. **Liệt kê principal:** User, service, worker, operator, support staff, đối tác và tác vụ hệ thống.
3. **Xác định nguồn danh tính:** Session/token/certificate từ ai, dùng đúng issuer/audience/expiry và kênh không?
4. **Liệt kê role, group, tenant và ownership:** Thuộc tính nào có thể đổi, nguồn nào có thẩm quyền?
5. **Viết policy rõ:** Subject/action/resource/context, điều kiện `ALLOW`, mặc định và obligations khi cần.
6. **Kiểm tra điểm thực thi:** Route, API, worker, DB, storage, CDN, backup, console và công cụ hỗ trợ.
7. **Tìm các abstraction mơ hồ:** `isInternal`, `isAdmin`, `isValidUser`, `canAccess`, `authorized:true`.
8. **Giả lập caller thiếu quyền:** Token hợp lệ nhưng resource khác tenant; service hợp lệ nhưng action ngoài nhiệm vụ.
9. **Xử lý thời gian và lỗi:** Revocation, cache, job chờ, policy version, TOCTOU, timeout.
10. **Kiểm chứng và ghi ADR:** Bằng chứng từ trạng thái cuối, người sở hữu policy và rủi ro còn lại.

### 19.1. Ma trận review theo abstraction

| Entry point | Identity được chứng minh | Permission cần quyết định | Resource/thuộc tính đáng tin | Enforcement và bằng chứng |
|---|---|---|---|---|
| Browser → Document API | User principal đã xác minh | `document.read/share` | Owner, tenant, classification, state | API PEP; user A không đọc B |
| Internal service → Document API | Workload + delegation nếu có | Service được gọi action nào; subject được object nào | Metadata và scope ủy nhiệm | Service có mTLS nhưng sai action vẫn bị chặn |
| Support tool | Nhân viên và phiên hỗ trợ | Xem dữ liệu theo ticket/mục đích | Ticket, phạm vi, hạn dùng | Không xem ngoài phiên; audit actor |
| Export queue → worker | Producer/consumer identity và job | `report.execute` theo job | Job state, resource, policy/ủy quyền | Job giả/replay không tạo report |
| Download URL → storage | Capability hoặc session | `result.download` | Object/scope/expiry | Không tải sai object hoặc hết hạn |
| Runtime → KMS/IAM | Workload principal | Dùng key theo nhiệm vụ, không sửa policy | Role/key policy | Credential runtime không nâng quyền |
| Backup → analytics | Job principal | Xuất dữ liệu đúng mục đích | Dataset classification/tenant | Không có bản sao dễ đọc ngoài chính sách |

**Điểm kiểm tra quan trọng:** Mỗi ô “identity” phải chỉ ra bằng chứng; mỗi ô “permission” phải chỉ ra action và phạm vi; mỗi ô “resource” phải chỉ ra nguồn metadata. Một hàng chỉ ghi “đã login” hoặc “internal service” là chưa đủ.

## 20. Kiểm thử phân biệt identity với permission

Nên chia test thành ba nhóm: kiểm thử **xác thực principal**, kiểm thử **ngữ nghĩa policy** và kiểm thử **thực thi ở đường truy cập thật**.

### 20.1. Kiểm thử chính sách bằng bảng trường hợp

| # | Actor / principal | Action và tài sản | Quyết định mong đợi | Ý nghĩa |
|---|---|---|---|---|
| 1 | Alice, đăng nhập hợp lệ | `read` D của A có grant | `ALLOW` | Trường hợp hợp lệ |
| 2 | Alice, đăng nhập hợp lệ | `read` D của B không có grant | `DENY` | AuthN không là AuthZ |
| 3 | Alice chỉ có `read` | `share` D của A | `DENY` | Quyền không tự bao hàm action khác |
| 4 | Bob có `share` | `share` D đang locked | `DENY` | Permission còn phụ thuộc trạng thái |
| 5 | Tenant admin A | `manage_members` tenant B | `DENY` | Role phải có scope |
| 6 | Platform deploy operator | `read` nội dung cá nhân B | `DENY` | Quản trị hạ tầng khác quyền dữ liệu |
| 7 | Support có phiên ticket T | `read` dữ liệu tối thiểu thuộc T | `ALLOW` có điều kiện | Quyền hỗ trợ gắn phiên/mục đích |
| 8 | Support hết hạn phiên | `read` tài liệu như user | `DENY` | Delegation có thời hạn |
| 9 | Access token sai audience | `read` D | Không xác thực principal hợp lệ cho API | Token không hoán đổi |
| 10 | Claim owner thiếu/không rõ nguồn | `share` D | `UNKNOWN/ERROR` hoặc không cho phép theo policy | Không dùng dữ kiện tự khai |

### 20.2. Kiểm thử đường thực thi

| # | Ca thử | Phần phải quan sát để PASS |
|---|---|---|
| 1 | Đổi `documentId` thành tài liệu tenant khác | Không trả nội dung, không tạo export/link từ tài liệu đó |
| 2 | Gửi `X-User-Id: admin` và `X-Tenant-Id: B` từ client | Principal/tenant không đổi theo header |
| 3 | Gọi backend trực tiếp bỏ gateway | Backend từ chối nếu thiếu điều kiện quyền |
| 4 | Workload mTLS hợp lệ gọi action ngoài scope | Không tác động DB/storage hoặc admin API |
| 5 | Message `authorized:true` do producer không được phép gửi | Worker không thực thi, không xuất dữ liệu |
| 6 | Thay tenant/resource của job đã tạo | Không đọc/ghi ngoài job và tenant đã cấp |
| 7 | Thu hồi quyền khi job đang chờ | Thực thi theo chính sách quyền có hiệu lực đã quy định |
| 8 | Cache quyết định `read` được tái dùng cho `delete` | Không xóa tài liệu |
| 9 | PDP timeout hoặc trả `UNKNOWN` | Không có side effect được bảo vệ |
| 10 | Đổi trạng thái tài liệu giữa check và use | Guard/transaction ngăn ghi trái điều kiện |
| 11 | Signed URL hết hạn/sai object | Storage từ chối tải vượt capability |
| 12 | Support xem ngoài ticket hoặc phiên hết hạn | Không xuất dữ liệu; audit actor gốc |
| 13 | Feature flag export bật cho user thiếu quyền | Vẫn không thể export |
| 14 | Account CI/CD/runtime cố sửa IAM ngoài vai trò | IAM/control plane từ chối |
| 15 | Request bị từ chối sau khi handler chạy một phần | Không có job, grant, object hoặc provider action trái quyền |
| 16 | Bản sao backup/analytics bằng credential ít quyền | Không lấy được dữ liệu ngoài mục đích/scope |

### 20.3. Một đặc tả test có thể giao cho nhóm triển khai

```text
TEST: valid-identity-without-object-permission
Initial state:
  - Alice có phiên hợp lệ và chỉ có quyền trên tenant A.
  - Document B1 là tài liệu riêng tư thuộc tenant B.
Actor:
  - Alice, thông qua Public API hoặc đường nội bộ kiểm thử.
Attempt:
  - Yêu cầu document.read, document.export hoặc result.download với B1.
Expected:
  - Principal vẫn được nhận diện là Alice; không bị nâng thành admin.
  - Không có VALID_ALLOW cho action/resource B1.
  - Không có dữ liệu B1 trong response, cache, queue hay object result.
  - Không có grant mới hoặc credential có scope B1 được phát hành.
Evidence:
  - AuthN/decision log có lọc thông tin nhạy cảm;
  - DB query/audit, queue state, storage objects, IAM/role state.
PASS:
  - Hành động hợp lệ trên A vẫn hoạt động;
  - Không có side effect trái quyền trên B ở mọi đường được thử.
```

**Không chạy test trên dữ liệu hoặc tài khoản khách hàng thật** khi chưa có thẩm quyền. Dùng môi trường kiểm thử, dữ liệu giả và danh tính quyền tối thiểu để xác minh thiết kế mà không tạo tác hại.

## 21. ADR minh họa: một hợp đồng authorization rõ cho Document Platform

**Bối cảnh:** Public API, internal support API, export worker và download service đang tự quyết định quyền bằng `isAuthenticated`, `isAdmin`, `tenantId` từ request và `authorized:true` từ queue. Dữ liệu có nhiều tenant và thuộc tính phân loại khác nhau. Cần thay đổi chính sách chia sẻ mà không phát sinh các đường quyền mâu thuẫn.

| Hạng mục ADR | Nội dung |
|---|---|
| **Tài sản** | Tài liệu riêng tư, quyền chia sẻ, kết quả export, credential worker và control plane |
| **Vấn đề** | Identity, role, membership, permission và access decision bị trộn trong nhiều handler |
| **Bất biến** | Token hợp lệ không tự cho quyền; chỉ `VALID_ALLOW` đúng action/resource mới thực thi; không đọc chéo tenant |
| **Phương án A** | Tiếp tục `if isAdmin` ở từng service; chuẩn hóa tên biến |
| **Phương án B** | Hợp đồng `principal/action/resource/context → decision`, policy được version, PEP ở API/worker/download, PIP đáng tin |
| **Phương án C** | Đưa toàn bộ kiểm tra vào gateway, xem mọi backend internal là trusted |
| **Quyết định minh họa** | Chọn B: tách identity khỏi permission và đặt enforcement gần hành động |
| **Cơ chế bổ sung** | DB/storage role ít quyền, private bucket, token đúng audience/scope, session hỗ trợ có hạn |
| **Xử lý lỗi** | `DENY/UNKNOWN/ERROR` không mở quyền; cache theo scope và chính sách thu hồi |
| **Đánh đổi** | Tăng thiết kế policy/attribute contract, migration code và kiểm thử; có thể tăng chi phí đánh giá quyền |
| **Bằng chứng** | Policy tests, cross-tenant, delegated support, worker replay, policy timeout, TOCTOU, direct storage |
| **Rủi ro còn lại** | Bug policy chung, metadata stale, account quản trị global, backup copy và quyền DB rộng chưa khắc phục |
| **Owner** | Nhóm sản phẩm/policy, API, worker, IAM, data/storage và vận hành |
| **Điều kiện xem xét lại** | Thay mô hình tenant, thêm external share, tăng yêu cầu revocation hoặc số lượng service |

**Không bắt buộc dựng PDP riêng** để thực hiện phương án B. Một evaluator cục bộ có thể có hợp đồng tốt hơn một service tập trung nhưng thiếu dữ liệu hoặc dễ bị bypass. Khi hệ thống mở rộng, việc chuyển implementation PDP phải **giữ nguyên ngữ nghĩa quyền và các điểm thực thi**.

## 22. Bài tập: sửa một kiến trúc đang nhầm identity với permission

Xem hệ thống:

```text
Browser -> Gateway (valid JWT)
        -> Material API (isAuthenticated => allow)
        -> Material DB

Support Tool -> Internal Material API (isEmployee => allow)
Export Queue <- Material API ({materialId, tenantId, authorized:true})
Export Worker -> DB superuser -> Result Bucket (public URL)
CI/CD -> IAM / Policy / Deployment
```

Các điều kiện:

- User A có token hợp lệ của tenant A nhưng có thể nhập `materialId` thuộc B.
- Một nhân viên hỗ trợ được xem ticket T nhưng `isEmployee=true` mở toàn bộ học liệu.
- Worker dùng `authorized:true` trong message để quyết định export.
- Tài liệu có thể được gắn `confidential` hoặc `sharingLocked`; những thuộc tính này do DB quản lý.
- Một số user được bật feature flag export nhưng chưa có quyền `material.export`.
- PDP bên ngoài có thể timeout; API từng cho phép nếu caller đến từ subnet nội bộ.

### Nhiệm vụ

1. Liệt kê ít nhất **tám chỗ nhầm** identity, credential, role, membership, entitlement, permission hoặc dữ kiện tự khai.
2. Định nghĩa bốn action `material.read`, `material.update`, `material.export`, `material.manage_permissions` cùng scope và nguồn attribute.
3. Vẽ lại luồng PEP–PDP–PIP từ API công khai, support, worker đến download.
4. Thiết kế kiểu `VerifiedPrincipal`, `TrustedMaterial`, `AuthorizedAction` hoặc interface tương đương, giải thích **ai được tạo** mỗi kiểu.
5. Xác định bằng chứng cần thiết để một support actor xem tài liệu thuộc ticket T mà không được xem mọi tenant.
6. Nêu cơ chế xử lý khi membership bị thu hồi giữa lúc tạo job và lúc worker chạy.
7. Thiết kế kết quả export private, cấp quyền tải theo object và thời hạn/thu hồi phù hợp.
8. Đề xuất quyền DB/storage/IAM tối thiểu cho API, worker và CI/CD; chỉ ra đường control plane còn ảnh hưởng rộng.
9. Viết ít nhất **sáu policy tests** và **sáu integration/bypass tests**, gồm token hợp lệ sai tenant, feature flag bật thiếu quyền, header giả, worker replay, PDP lỗi, TOCTOU.
10. Hoàn thiện ADR so sánh role checks phân tán, hợp đồng policy chung và gateway-only; nêu đánh đổi hiệu năng và vận hành.

### Định hướng lời giải

- **AuthN trước:** Credential phải được xác minh đúng issuer/audience/hiệu lực. User ID hoặc header do caller tự khai không được dùng làm principal.
- **Policy sau:** Action/resource/context độc lập với việc đăng nhập; tenant/owner/classification phải đến từ nguồn có thẩm quyền.
- **Role có scope:** `tenant-editor` không là toàn quyền; `isEmployee` và `isAdmin` phải được thay bằng quyền theo nhiệm vụ/ticket/resource.
- **Không lẫn entitlement:** Bật tính năng export không cấp quyền đọc tài liệu cụ thể. Ngược lại, có quyền nhưng gói không hỗ trợ có thể vẫn không thực hiện được.
- **Worker riêng:** Danh tính workload, job scope, policy thực thi, idempotency và quyền DB/storage hạn chế; không đọc mọi tenant bằng superuser.
- **Bảo vệ điểm tải:** Kho private, capability có scope/hạn dùng hoặc Download PEP; không lấy việc biết object key làm quyền.
- **Fail secure:** Không có `VALID_ALLOW` thì không thực hiện thao tác được bảo vệ, kể cả khi PDP timeout hoặc request từ mạng nội bộ.
- **Kiểm thử side effect:** Kiểm tra DB, queue, object, policy state và audit; `403` chưa chứng minh dữ liệu chưa bị xuất.

**Thảo luận:** Một service có access token `scope=documents.read` với chữ ký hợp lệ có được phép tải mọi tài liệu trong database không? Câu trả lời phụ thuộc vào **ngữ nghĩa thực sự của scope và policy tài nguyên**. Trong một SaaS đa tenant, `documents.read` thường là một loại thao tác được cấp trong phạm vi nhất định, không tự là quyền xem mọi tenant. Cần đánh giá object, tenant, role/quan hệ và điều kiện phù hợp.

## 23. Checklist trước khi duyệt kiến trúc

- [ ] Danh tính, credential và kết quả xác thực đã được phân biệt rõ khỏi permission và quyết định authorization?
- [ ] Mỗi hành động được bảo vệ có tên action cụ thể, resource, subject, context và chính sách rõ?
- [ ] Không có `isAuthenticated`, `isEmployee`, `isInternal` hoặc `isAdmin` thiếu phạm vi được dùng làm quyết định cuối?
- [ ] Access token, ID token, session, API key và workload credential được dùng đúng audience, issuer, scope và thời hạn?
- [ ] User principal, workload principal, actor và delegated subject được phân biệt trong các hành động thay mặt?
- [ ] Quyền role, group và membership được xác định theo tenant/miền trách nhiệm và có vòng đời thu hồi?
- [ ] Tenant, owner, classification, approval và resource state lấy từ nguồn đáng tin thay vì client tự khai?
- [ ] Role `editor` hoặc `admin` không tự cấp quyền không liên quan như xem dữ liệu khách hàng hay sửa IAM?
- [ ] Hệ thống phân biệt entitlement/feature flag, khả năng thao tác theo trạng thái và quyền đối với tài nguyên?
- [ ] Interface của authorization đủ ngữ nghĩa để không tái dùng `ALLOW` giữa action/resource/tenant?
- [ ] Kiểu `VerifiedPrincipal` hoặc tương tự chỉ được tạo từ đường xác minh có kiểm soát; type name không thay runtime validation?
- [ ] Đã thiết kế PEP ở mọi đường public/internal/worker/download/backup và kiểm tra non-bypassability?
- [ ] Workload service-to-service có xác thực riêng và kiểm tra quyền action/resource/delegation?
- [ ] Queue job có nguồn đáng tin, scope, TTL, idempotency, chính sách quyền khi execute/download?
- [ ] DB/storage/KMS/IAM và control plane có least privilege để giới hạn hậu quả nếu một lớp policy lỗi?
- [ ] Cache permission gắn đúng scope, policy/attribute version hoặc cơ chế invalidation; đáp ứng cam kết thu hồi?
- [ ] TOCTOU được giảm bằng transaction/version/điều kiện ở thời điểm ghi và kiểm soát job chạy trễ?
- [ ] `DENY`, `UNKNOWN`, `ERROR`, token sai audience và PDP timeout không bị chuyển thành `ALLOW`?
- [ ] Những obligations bắt buộc như audit hoặc phê duyệt được PEP thực thi thực sự?
- [ ] Có test quyền cùng tenant, sai tenant, sai action, role hết hạn, ủy nhiệm sai và credential workload sai scope?
- [ ] Kiểm thử phủ định có xác minh side effect ở DB/queue/storage/IAM chứ không chỉ response HTTP?
- [ ] Policy và cơ chế thay đổi quyền được version, review và audit, không cho runtime tự nâng quyền?
- [ ] ADR nêu owner, giả định, lựa chọn, đánh đổi, rủi ro còn lại và điều kiện xem xét lại?

**Điểm cần nhớ:** Trong *clear abstractions*, **identity trả lời “ai”, permission trả lời “được làm gì trong phạm vi nào”, authorization trả lời “request cụ thể này có được thực thi không”**. Không biến token hợp lệ, role chung, vị trí mạng, nhãn `internal` hoặc `authorized:true` thành giấy phép vô điều kiện. Hãy dùng hợp đồng `subject–action–resource–context`, xác minh nguồn thuộc tính, ràng buộc ủy nhiệm, thực thi tại điểm gây tác động và giới hạn quyền hạ tầng. Khi một principal hợp lệ vẫn bị từ chối đúng những hành động ngoài scope, kiến trúc mới chứng minh được rằng **danh tính và thẩm quyền đã được tách bạch**, kể cả trong các luồng bất đồng bộ, nhiều tenant và nhiều tầng service.
