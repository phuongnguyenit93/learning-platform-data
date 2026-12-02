# IDOR threat: mô hình hóa mối đe dọa truy cập đối tượng trái phép

**IDOR (Insecure Direct Object Reference)** là tình huống ứng dụng dùng một định danh đối tượng do người dùng có thể tác động để truy xuất hoặc thao tác tài nguyên mà không kiểm tra đầy đủ quyền của chủ thể trên **đúng đối tượng đó**. Người dùng có thể đã đăng nhập và có role hợp lệ, nhưng vẫn không được phép đọc hóa đơn, sửa tài liệu hoặc tải tệp thuộc về người khác hay tenant khác.

Trong nhiều tài liệu hiện nay, IDOR được xem là một biểu hiện thường gặp của **BOLA (Broken Object Level Authorization)**: lỗi phân quyền ở cấp đối tượng. Bài học thuộc chương **Threat modeling** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, tập trung mô hình hóa mối đe dọa quanh IDOR theo mô hình **subject – action – resource – context**, phân biệt authentication với authorization, RBAC/ABAC, quyền đối tượng và tenant, thực thi ở server, quản lý chính sách, audit và kiểm thử truy cập trái phép.

Ví dụ xuyên suốt: ứng dụng quản lý hóa đơn cho nhiều công ty. Nhân viên tenant A xem được hóa đơn của công ty mình. API nhận đường dẫn `/api/invoices/:invoiceId`. Nếu server chỉ kiểm tra token hợp lệ rồi tải hóa đơn theo ID, nhân viên A có thể thử ID của hóa đơn tenant B. Mô hình hóa mối đe dọa giúp phát hiện giả định sai này trước khi lỗi trở thành sự cố dữ liệu.

## 1. IDOR là mối đe dọa ở cấp đối tượng

Một hệ thống thường có các lớp kiểm soát khác nhau:

- **Authentication** xác minh ai đang gửi yêu cầu.
- **Role/permission** xác định chủ thể có thể thực hiện nhóm hành động nào.
- **Object-level authorization** quyết định chủ thể có quyền trên tài nguyên cụ thể nào.
- **Tenant isolation** giới hạn dữ liệu và thao tác trong phạm vi tổ chức được xác minh.
- **Contextual policy (ABAC)** xét thêm owner, trạng thái, classification, quan hệ chia sẻ, thời điểm hoặc mức xác thực.

IDOR xuất hiện khi một trong các ranh giới trên bị bỏ qua. Ví dụ, API kiểm tra `role=employee` nhưng không kiểm tra hóa đơn có thuộc tenant hoặc người dùng được phép truy cập hay không.

| Tình huống | Có thể là IDOR/BOLA? | Lý do |
| --- | --- | --- |
| User A thay `invoiceId` để đọc hóa đơn của user B | Có | Server không kiểm quyền đọc đối tượng đích |
| Editor thay ID tài liệu để sửa tài liệu không sở hữu | Có | Role không chứng minh quyền sửa mọi tài liệu |
| User đổi `tenantId` trong body và server ghi vào tenant khác | Có | Server tin phạm vi tenant do client tự khai |
| API trả hóa đơn đã được lọc theo quyền, ID không thể đoán | Không đủ căn cứ kết luận có lỗi | Cần kiểm tra quyết định quyền và mọi đường truy cập khác |
| API dùng UUID ngẫu nhiên nhưng không kiểm quyền đối tượng | Vẫn có thể có | Định danh khó đoán không thay thế authorization |
| Người dùng truy cập được tài nguyên public theo chủ đích | Không nhất thiết | Phải đối chiếu phân loại và chính sách công khai |

IDOR không chỉ xảy ra với ID số tăng dần. Định danh có thể là UUID, slug, mã đơn hàng, tên tệp, key lưu trữ, ID lồng nhau, mã tham chiếu hoặc URL tải xuống. Điều quyết định là server có xác minh quyền trên đối tượng thật hay không.

## 2. Xác định phạm vi mô hình hóa

Trước khi vẽ sơ đồ hoặc liệt kê tấn công, xác định chính xác hệ thống và dữ liệu nằm trong phạm vi:

| Thành phần | Ví dụ trong ứng dụng hóa đơn | Câu hỏi cần trả lời |
| --- | --- | --- |
| Tài sản (asset) | Nội dung hóa đơn, thông tin khách hàng, file PDF, trạng thái thanh toán | Dữ liệu nào cần bảo vệ? |
| Chủ thể (subject) | Nhân viên, kế toán, quản trị viên tenant, service account | Ai có thể gửi yêu cầu? |
| Hành động (action) | Đọc, sửa, xóa, tải file, hoàn tiền, xuất báo cáo | Thao tác nào cần quyền riêng? |
| Tài nguyên (resource) | Hóa đơn, khách hàng, tệp đính kèm, dòng chi tiết | Đối tượng được định danh và sở hữu ra sao? |
| Ngữ cảnh (context) | Tenant hiện hành, owner, membership, trạng thái hóa đơn | Điều kiện nào làm thay đổi quyết định? |
| Điểm vào (entry point) | REST, GraphQL, search, bulk, worker, link tải | Có bao nhiêu đường chạm tới cùng tài sản? |
| Ranh giới tin cậy | Trình duyệt/API, gateway/service, service/database, queue/worker | Dữ liệu nào đi qua ranh giới và được xác minh ở đâu? |

Phạm vi cần gồm cả đường truy cập trực tiếp lẫn gián tiếp. Ví dụ, hóa đơn có thể được tải từ API chi tiết, danh sách, kết quả tìm kiếm, file export, email notification, worker tạo báo cáo hoặc object storage. Chỉ mô hình hóa endpoint đọc chi tiết sẽ bỏ sót đường rò rỉ khác.

## 3. Xác định tài sản và tác động khi bị truy cập trái phép

Không phải mọi IDOR đều có cùng mức độ nghiêm trọng. Cần mô tả tài sản và hậu quả cụ thể:

| Tài sản | Tác động khi bị truy cập trái phép | Thuộc tính cần bảo vệ |
| --- | --- | --- |
| Hóa đơn | Lộ giao dịch, thông tin khách hàng, số tiền | Confidentiality, tenant, owner |
| Tệp PDF/ảnh scan | Tải nội dung chứng từ của tổ chức khác | Quyền tải, thời hạn link, storage scope |
| Bản ghi khách hàng | Lộ thông tin cá nhân, sửa thông tin liên hệ | Field-level permission, tenant |
| Trạng thái thanh toán | Thay đổi số tiền hoặc trạng thái đối soát | Integrity, action-specific permission |
| Báo cáo tổng hợp | Lộ dữ liệu nhiều đối tượng cùng lúc | Phạm vi query, filter trước aggregate |
| Audit record | Lộ hoạt động quản trị hoặc dấu vết điều tra | Quyền đọc audit, tính toàn vẹn |
| Membership/role assignment | Chiếm quyền hoặc cấp quyền cho tài khoản khác | Quản trị quyền, tenant boundary |

Đánh giá cả ba thuộc tính bảo mật:

- **Confidentiality:** đọc hoặc tải dữ liệu không được phép.
- **Integrity:** sửa, xóa, gán lại owner/tenant, thay trạng thái hoặc tạo tác dụng phụ.
- **Availability:** xóa hoặc khóa tài nguyên, làm phát sinh tác vụ nặng hoặc gây gián đoạn khi truy cập hàng loạt.

Một IDOR đọc hóa đơn có thể gây lộ dữ liệu; IDOR cho phép đổi `tenantId` hoặc trạng thái thanh toán có thể tác động trực tiếp đến tính toàn vẹn và nghiệp vụ tài chính.

## 4. Actor, động cơ và khả năng của đối thủ

Threat model cần mô tả actor theo năng lực, không mặc định mọi cuộc tấn công đều cần chiếm quyền quản trị.

| Actor | Năng lực giả định | Mục tiêu có thể có |
| --- | --- | --- |
| Người dùng bình thường có tài khoản | Đăng nhập, gọi API hợp lệ, xem ID của tài nguyên mình được phép | Truy cập tài nguyên người khác |
| Nhân viên trong cùng tenant | Có role cơ bản, biết cấu trúc ứng dụng | Vượt quyền đối tượng hoặc chức năng |
| Người dùng thuộc tenant khác | Có tài khoản riêng ở tenant B | Truy cập chéo tenant A/B |
| Người dùng có nhiều membership | Có role khác nhau ở nhiều tenant | Lợi dụng việc gộp role hoặc context sai |
| Người dùng đã bị thu hồi quyền | Có thể còn session/token cũ | Tiếp tục truy cập tài nguyên |
| Tác nhân bên ngoài chưa xác thực | Có thể thấy link hoặc mã tham chiếu công khai | Khai thác endpoint tải file hoặc tài nguyên public cấu hình sai |
| Service/worker bị cấu hình sai | Xử lý ID từ queue hoặc internal API | Truy cập tài nguyên ngoài phạm vi được ủy quyền |

Khả năng của attacker có thể gồm: quan sát ID từ response hợp lệ, sửa path/query/body/header, gửi request trực tiếp thay vì dùng UI, lặp lại request với tài khoản thử khác, gọi endpoint bulk hoặc thử link tải đã được tạo. Trong threat model, đây là các giả định kiểm thử; mọi thao tác thực tế phải nằm trong phạm vi được cho phép và dùng dữ liệu thử.

Không cần giả định attacker đoán được mọi UUID. Chỉ cần ID có thể xuất hiện trong URL, log phía client, email, tài liệu chia sẻ hoặc phản hồi hợp lệ là đủ để đặt câu hỏi về kiểm quyền đối tượng.

## 5. Vẽ luồng dữ liệu và ranh giới tin cậy

Sơ đồ luồng dữ liệu (DFD) giúp nhận ra chỗ ID và thuộc tính quyền đi qua hệ thống:

```mermaid
flowchart TD
    U[Browser / Mobile User] -->|Cookie or Access Token + invoiceId| G[API Gateway]
    G -->|Authenticated identity| S[Invoice Service / PEP]
    S -->|Resolve subject and tenant| M[Identity / Membership Service]
    S -->|Query invoice by ID and tenant| DB[(Invoice Database)]
    S -->|Subject + Action + Resource + Context| P[PDP / Policy Engine]
    P -->|Permit / Deny / Error| S
    S -->|Read / Update authorized invoice| DB
    S -->|Download reference| F[File Service / Object Storage]
    S -->|Audit decision and action| A[Audit Store]
    S -->|Job request with trusted context| Q[Queue]
    Q --> W[Worker / Service]
    W -->|Revalidate scope and permission| P
    W -->|Read authorized resource| DB
    W -->|Create export artifact| F
```

Các ranh giới cần đánh dấu:

1. **Client → gateway:** token, ID, tenant hint và filter đều có thể bị thay đổi; chỉ token được xác minh mới là bằng chứng danh tính.
2. **Gateway → service:** header danh tính chỉ đáng tin nếu gateway/service có kênh xác thực và loại bỏ header giả do client gửi.
3. **Service → membership/PDP:** timeout, cache cũ hoặc dữ liệu sai tenant có thể tạo quyết định sai.
4. **Service → database:** query chỉ theo ID có thể trả resource ngoài tenant trước khi policy được đánh giá.
5. **Service → storage:** quyền API không tự động bảo vệ file nếu object storage có URL công khai hoặc pre-signed URL quá hạn.
6. **Queue → worker:** message có thể cũ, bị replay hoặc thiếu actor/tenant/action đáng tin cậy; worker phải tuân theo mô hình ủy quyền đã định nghĩa.
7. **Service → audit:** log không đúng actor/resource hoặc không ghi được quyết định có thể làm mất khả năng phát hiện và điều tra.

Sơ đồ phải phản ánh kiến trúc thực tế. Nếu ứng dụng dùng GraphQL, CDN, search engine, cache hoặc dịch vụ export riêng, bổ sung chúng vào DFD và đánh dấu ranh giới tương ứng.

## 6. Xây dựng attack tree cho IDOR

Attack tree mô tả mục tiêu của attacker và các nhánh điều kiện cần để đạt được mục tiêu. Ví dụ mục tiêu: **đọc hóa đơn thuộc tenant khác**.

```mermaid
flowchart TD
    A[Goal: Read invoice outside authorized scope]
    A --> B[Obtain target identifier]
    A --> C[Reach an endpoint that returns invoice]
    A --> D[Bypass or exploit missing object authorization]
    B --> B1[ID visible in shared link or response]
    B --> B2[Reference exposed by list/search/export]
    C --> C1[Detail API]
    C --> C2[GraphQL or bulk endpoint]
    C --> C3[File download or worker artifact]
    D --> D1[Only authentication is checked]
    D --> D2[Tenant filter is missing]
    D --> D3[Role checked but object ownership ignored]
    D --> D4[Cache or signed URL outlives authorization]
    D --> D5[Worker trusts stale or client-controlled context]
```

Attack tree không phải hướng dẫn khai thác một hệ thống bất kỳ; nó là bản đồ giả thuyết để nhóm phát triển và người kiểm thử xác định kiểm soát nào phải chứng minh. Mỗi nhánh cần được chuyển thành một câu hỏi kiểm thử an toàn, ví dụ:

- ID có thể xuất hiện trong response nào mà chủ thể đã được phép xem?
- Mọi endpoint sử dụng ID đó có xác minh tenant và object grant không?
- Quyền được kiểm tra trước khi dữ liệu được trả, cache hoặc chuyển cho worker không?
- File URL có còn dùng được sau khi user mất quyền không?
- Một service có tin tenant/owner do caller truyền vào không?

## 7. Mô hình hóa bằng STRIDE và abuse cases

STRIDE có thể giúp phân loại một số mối đe dọa quanh IDOR. Không phải mọi IDOR đều thuộc duy nhất một nhóm; một phát hiện có thể ảnh hưởng nhiều thuộc tính bảo mật.

| STRIDE | Ví dụ quanh IDOR | Câu hỏi kiểm soát |
| --- | --- | --- |
| Spoofing | Giả mạo header `X-User-Id` hoặc actor trong message | Danh tính lấy từ bằng chứng nào? |
| Tampering | Đổi `invoiceId`, `tenantId`, `ownerId` hoặc field nested | Server có kiểm tra lại mọi thuộc tính nhạy cảm? |
| Repudiation | Không ghi ai truy cập/sửa tài nguyên nào | Audit có request ID, actor, action, resource và kết quả? |
| Information Disclosure | Đọc hóa đơn hoặc file của người khác | Response, search, count và storage có rò dữ liệu không? |
| Denial of Service | Dùng IDOR xóa/khóa tài nguyên hoặc tạo export nặng | Quyền và giới hạn tác vụ được kiểm tra trước side effect? |
| Elevation of Privilege | Role thấp truy cập chức năng quản trị qua ID hoặc endpoint khác | PEP có kiểm tra action và resource tại server? |

Có thể viết abuse case theo mẫu:

```text
Là một nhân viên đã đăng nhập của tenant A,
tôi muốn thay invoiceId trong request,
để đọc hóa đơn của tenant B mà tôi không được cấp quyền.

Tài sản: nội dung hóa đơn và dữ liệu khách hàng.
Điều kiện: biết ID hoặc có đường dẫn tới tài nguyên thử.
Ranh giới bị đe dọa: tenant A -> tenant B.
Kiểm soát cần có: tenant-scoped lookup + object authorization.
Bằng chứng an toàn: response không có dữ liệu B, DB/file không bị tác động.
```

Abuse case cần viết từ góc nhìn tài sản và ranh giới tin cậy. Tránh viết mơ hồ như “attacker có thể hack API”; phải chỉ ra **actor, hành động, đối tượng, điều kiện và hậu quả**.

## 8. Phân tích nguyên nhân gốc

IDOR thường không phải do một ID “không an toàn” mà do giả định hoặc thiếu kiểm soát trong đường đi dữ liệu:

| Nguyên nhân | Mô tả | Dấu hiệu trong thiết kế |
| --- | --- | --- |
| Chỉ xác thực, không authorize | Middleware xác minh token rồi route trả resource | Không có policy check theo resource |
| Query chỉ theo primary key | `findById(id)` lấy bất kỳ tenant nào | Thiếu `tenant_id` hoặc scope truy cập trong query |
| Kiểm tra role ở cấp route | Editor được gọi route nhưng không xét owner | Thiếu object-level policy |
| Tin tenant do client gửi | Body/header quyết định tenant truy vấn | Không đối chiếu membership ở server |
| Mass assignment | Client cập nhật `ownerId` hoặc `tenantId` | DTO không allowlist field |
| Endpoint phụ thiếu PEP | Bulk/export/search/GraphQL đi thẳng repository | Quyền chỉ có ở endpoint chi tiết |
| Cache key thiếu phạm vi | Response tenant A được trả cho user B | Cache không gắn subject/tenant/permission scope |
| URL file quá rộng hoặc quá lâu | Link tải vẫn hoạt động sau thu hồi quyền | URL bearer không giới hạn đúng thời gian/phạm vi |
| Worker tin message cũ | Message giữ actor/tenant không còn hợp lệ | Không revalidate hoặc không có authorization contract |
| TOCTOU | Quyền/resource đổi sau check trước commit | Không transaction/version/conditional update |

Một cách tìm nguyên nhân là lần theo đường đi của ID: **ID được nhận ở đâu → được xác thực kiểu gì → query nào tải đối tượng → tenant/owner lấy từ nguồn nào → PDP nhận gì → PEP chặn ở đâu → dữ liệu/file/event được trả hoặc thay đổi lúc nào**.

## 9. Các kiểm soát phòng vệ theo lớp

Không có một biện pháp đơn lẻ giải quyết mọi IDOR. Cần kết hợp nhiều lớp:

### 9.1. Xác minh danh tính, nhưng không dừng ở đó

Xác thực token/session, kiểm issuer/audience/expiry/revocation theo kiến trúc. Sau đó tạo subject từ nguồn tin cậy. Token hợp lệ không chứng minh quyền trên invoice cụ thể.

### 9.2. Tải tài nguyên trong phạm vi tenant

Ưu tiên truy vấn đã ràng buộc tenant hoặc phạm vi nhìn thấy:

```sql
SELECT id, tenant_id, owner_id, status, total
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` phải được lấy từ membership/context đã xác minh tại server. Nếu không tìm thấy trong phạm vi, có thể trả `404` theo chính sách che giấu tài nguyên. Query có tenant filter làm giảm nguy cơ dữ liệu ngoài tenant đi vào các lớp sau.

### 9.3. Kiểm tra object-level authorization

Sau khi tải resource đúng scope, đánh giá quyền theo:

```text
subject = authenticated principal + current membership
action  = invoice:read | invoice:update | invoice:delete
resource = invoice thật từ nguồn dữ liệu
context = tenant + owner + status + classification + session
decision = Permit | Deny | Indeterminate
```

Nếu policy cần owner hoặc trạng thái hóa đơn, các thuộc tính phải đến từ database/service tin cậy, không từ body do client tự khai. `Indeterminate` hoặc lỗi tải policy không được trở thành `Permit`.

### 9.4. PEP tại mọi đường thực thi

Đặt enforcement ở service sở hữu tài nguyên hoặc lớp nghiệp vụ dùng chung. Kiểm tra mọi route, bulk item, GraphQL resolver, worker và internal API. Gateway có thể xác thực hoặc lọc sơ bộ nhưng không thay thế object authorization ở nơi dữ liệu được truy cập.

### 9.5. Allowlist field và action riêng

Không bind trực tiếp request body vào entity. Xác định rõ field nào có thể sửa theo action. Ví dụ `invoice:update` không đồng nghĩa với `invoice:change-tenant`, `invoice:change-owner` hoặc `invoice:approve-payment`.

### 9.6. Bảo vệ file và cache

File tải xuống cần được kiểm quyền khi cấp link hoặc qua download service. Pre-signed URL phải có scope, thời hạn và quyền tối thiểu; hiểu rõ rằng link bearer có thể tiếp tục dùng đến khi hết hạn nếu không có cơ chế thu hồi. Cache cần xét tenant/subject/permission scope và vô hiệu hóa khi quyền thay đổi.

## 10. Ví dụ TypeScript: query theo tenant và authorize theo đối tượng

Ví dụ sau minh họa API đọc hóa đơn. Các port được cung cấp bởi hệ thống xác thực, repository và PDP thật; đoạn mã không tự triển khai xác minh JWT. `authorizedTenantId` phải được lấy từ context đã xác minh, không từ request body.

```ts
type Subject = Readonly<{
  id: string;
  activeTenantId: string;
  rolesInTenant: readonly string[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "issued" | "paid" | "void";
  classification: "internal" | "confidential";
  total: number;
}>;

type Decision = "Permit" | "Deny" | "Indeterminate";

type Ports = {
  // Query bắt buộc giới hạn cả invoice ID và tenant ID.
  findInvoiceInTenant(
    invoiceId: string,
    tenantId: string
  ): Promise<Invoice | null>;

  // PDP xét subject + action + resource + context.
  authorize(input: {
    subject: Subject;
    action: "invoice:read";
    resource: Invoice;
    context: { requestId: string };
  }): Promise<Decision>;
};

class NotFound extends Error {}
class Forbidden extends Error {}
class AuthorizationUnavailable extends Error {}

export async function getInvoice(
  subject: Subject,
  invoiceId: string,
  requestId: string,
  ports: Ports
): Promise<{ id: string; status: Invoice["status"]; total: number }> {
  // Tenant lấy từ context xác minh phía server.
  const invoice = await ports.findInvoiceInTenant(
    invoiceId,
    subject.activeTenantId
  );

  // ID không có trong phạm vi tenant nhìn thấy.
  if (!invoice) throw new NotFound();

  const decision = await ports.authorize({
    subject,
    action: "invoice:read",
    resource: invoice,
    context: { requestId }
  });

  if (decision === "Indeterminate") {
    // Không thể đánh giá chính sách: không tiếp tục trả dữ liệu.
    throw new AuthorizationUnavailable();
  }

  if (decision !== "Permit") {
    throw new Forbidden();
  }

  // Chỉ trả field đã được phép; không trả object database nguyên vẹn.
  return {
    id: invoice.id,
    status: invoice.status,
    total: invoice.total
  };
}
```

Điểm chính của ví dụ:

1. Query giới hạn tenant trước khi đối tượng được đưa vào logic nghiệp vụ.
2. PDP đánh giá trên đối tượng thật, không dựa vào `ownerId` do client gửi.
3. `Deny` và `Indeterminate` đều chặn việc trả dữ liệu; lỗi hạ tầng được phân loại riêng.
4. Response dùng DTO allowlist, không trả field nhạy cảm ngoài mục đích.
5. Mọi action khác như update/delete/export phải có policy tương ứng; không tái sử dụng quyết định `invoice:read` cho hành động khác.

Với thao tác cập nhật, cần kết hợp kiểm quyền với kiểm tra version/trạng thái tại thời điểm ghi. Nếu invoice bị chuyển tenant hoặc trạng thái đổi giữa lúc kiểm tra và commit, service phải áp dụng chính sách nhất quán đã xác định, không tiếp tục bằng dữ liệu cũ.

## 11. Tạo test case từ threat model

Mỗi mối đe dọa cần trở thành một ca kiểm thử có expected decision và hậu điều kiện:

| ID | Chủ thể | Hành động | Tài nguyên | Giả thuyết IDOR | Kỳ vọng |
| --- | --- | --- | --- | --- | --- |
| `IDOR-01` | User A | Read | Invoice A của mình | Positive control | Permit |
| `IDOR-02` | User A | Read | Invoice A của người khác | Thiếu object authorization | Deny/404 theo policy |
| `IDOR-03` | User A | Read | Invoice B | Thiếu tenant filter | Không lộ dữ liệu B |
| `IDOR-04` | Editor A | Update | Invoice A của người khác | Chỉ check role | Deny; DB không đổi |
| `IDOR-05` | Admin A | Update | Invoice B | Admin bị hiểu là global | Deny/404; DB B không đổi |
| `IDOR-06` | User A | Download | File của invoice B | Storage link thiếu scope | Không tải được nội dung |
| `IDOR-07` | User A | Search | Invoice B | Search bỏ filter tenant | Không trả item/count nhạy cảm |
| `IDOR-08` | User A | Bulk update | Một invoice A + một invoice B | Bulk chỉ check request-level | Item B không đổi |
| `IDOR-09` | User đã revoke | Read | Invoice A | Token/session cũ | Deny trong mục tiêu thu hồi |
| `IDOR-10` | Worker | Export | Invoice ngoài scope | Message tin actor/tenant cũ | Không tạo file ngoài quyền |

Các test phải có dữ liệu giả định danh rõ, token/session do test harness cấp và cách đọc trạng thái DB/file/queue độc lập. Không dùng cùng một helper authorization để vừa tạo expected vừa tạo actual, vì test có thể lặp lại cùng lỗi triển khai.

### 11.1. Kiểm tra hậu điều kiện

Với request bị từ chối, kiểm tra:

- DB record không bị thay đổi, xóa hoặc chuyển owner/tenant.
- Không có file export hoặc download artifact ngoài quyền.
- Không có event nghiệp vụ `invoice.updated` hoặc `payment.approved` trái phép.
- Search result, count, pagination và response không chứa dữ liệu ngoài scope.
- Cache không lưu nội dung nhạy cảm cho khóa có phạm vi rộng hơn quyền thực tế.
- Audit ghi actor/action/resource/tenant/decision/request ID đủ để truy vết, nhưng không ghi token hoặc secret.

## 12. Threat scenario: các đường IDOR thường bị bỏ sót

### 12.1. List, search và aggregation

API chi tiết đã kiểm quyền nhưng endpoint tìm kiếm dùng query chung không có tenant filter. Attacker không cần đoán ID: chỉ cần tìm kiếm theo một trường hoặc xem số lượng kết quả, facet, tên file. Phòng vệ: scope query trước pagination/count/aggregation, kiểm tra từng đối tượng trả ra và giới hạn field projection.

### 12.2. Bulk API

Một request chứa danh sách ID. Service kiểm tra role một lần rồi update tất cả ID bằng query `WHERE id IN (...)`. Nếu không kiểm tra tenant/owner của từng record, một phần dữ liệu ngoài quyền có thể bị thay đổi. Phòng vệ: authorize từng item hoặc dùng query/transaction bảo đảm scope; xác định rõ semantics atomic hay partial success.

### 12.3. Nested resource

Request `/customers/:customerId/invoices/:invoiceId` có thể xác minh customer nhưng không kiểm invoice có thực sự thuộc customer đó. Phòng vệ: query ràng buộc quan hệ cả hai ID, tenant và policy trên invoice.

### 12.4. File và object storage

API kiểm quyền trước khi tạo URL nhưng URL tồn tại lâu hoặc có thể chia sẻ cho người khác. Phòng vệ: scope file, thời hạn ngắn phù hợp, quyền tối thiểu, kiểm soát tải qua service khi cần thu hồi tức thì và audit việc cấp link.

### 12.5. Background job

Người dùng được phép tạo yêu cầu export tại thời điểm T1, nhưng role bị thu hồi trước khi worker chạy tại T2. Cần quy định rõ job thực thi theo ủy quyền snapshot hay quyền hiện hành; lưu actor/scope có nguồn tin cậy, giới hạn tài nguyên và kiểm tra lại theo chính sách. Không dùng một `userId` hoặc `tenantId` trong message do caller tự khai làm bằng chứng duy nhất.

### 12.6. Cache và CDN

Response đã được cache theo URL nhưng không theo tenant hoặc quyền. Một người dùng khác nhận nội dung đã được tạo cho chủ thể có quyền cao hơn. Phòng vệ: cache key/partition phù hợp, chính sách private/no-store với dữ liệu nhạy cảm khi cần, purge khi quyền thay đổi và test đổi user/tenant trên cùng URL.

## 13. Đánh giá rủi ro và ưu tiên xử lý

Không phải IDOR nào cũng có cùng tác động. Có thể dùng mô hình định tính:

```text
Risk = Impact × Likelihood × Exposure
```

Đây là cách sắp xếp nội bộ, không phải công thức thay thế phương pháp chấm điểm chính thức. Cân nhắc:

- **Impact:** dữ liệu cá nhân, tài chính, bí mật kinh doanh; đọc hay sửa/xóa; một record hay hàng loạt.
- **Likelihood:** attacker cần đăng nhập hay không, có dễ lấy ID, cần role nào, có thể lặp request hay không.
- **Exposure:** endpoint công khai, nhiều tenant, nhiều service, file link lâu hạn, dữ liệu được cache hoặc chia sẻ.
- **Privilege required:** cần viewer, editor, admin hay service account bị chiếm quyền.
- **Blast radius:** phạm vi tenant, số đối tượng và khả năng thay đổi nghiệp vụ.

Ví dụ: IDOR đọc một tài liệu public trong cùng tenant có thể ít nghiêm trọng hơn lỗi cho phép editor tenant A tải hàng loạt hóa đơn bí mật của tenant B hoặc đổi trạng thái thanh toán. Tuy nhiên, quyết định cuối cần theo dữ liệu thực tế, yêu cầu pháp lý và quy trình đánh giá rủi ro của tổ chức.

## 14. Giám sát và audit để phát hiện IDOR

Các dấu hiệu có thể đáng điều tra:

- Một user truy vấn nhiều ID không liên quan trong thời gian ngắn.
- Tỷ lệ 403/404 tăng bất thường trên endpoint tài nguyên.
- Một principal liên tục yêu cầu ID thuộc nhiều tenant.
- Cùng session thực hiện nhiều hành động trên tài nguyên không có quan hệ sở hữu/chia sẻ.
- Job export tạo ra số lượng tài liệu hoặc tenant bất thường.
- Request bị từ chối nhưng service vẫn phát event thay đổi dữ liệu (dấu hiệu lỗi thứ tự thực thi).

Một audit event minh họa:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-id-1042",
  "subjectId": "user-A-17",
  "subjectTenantId": "tenant-A",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "invoice-B-29",
  "resourceTenantId": "tenant-B",
  "decision": "deny",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "policyRevision": 18
}
```

Đây là event nội bộ; response client có thể chỉ trả `404` và request ID để không tiết lộ tài nguyên tenant B. Audit cần quyền đọc giới hạn, retention phù hợp và bảo vệ khỏi sửa/xóa trái phép. Không ghi access token, cookie, mật khẩu, dữ liệu hóa đơn đầy đủ hoặc payload nhạy cảm.

Không dùng mỗi số lượng `404` làm bằng chứng có tấn công: người dùng có thể nhập sai ID bình thường. Phát hiện bất thường nên kết hợp actor, action, tenant, tần suất, quan hệ tài nguyên và kết quả; cảnh báo cần được điều chỉnh để giảm false positive.

## 15. Finding report và kế hoạch khắc phục

Một finding IDOR nên đủ chi tiết để đội phát triển tái hiện và xác minh:

| Trường | Nội dung mẫu |
| --- | --- |
| Finding ID | `AUTH-IDOR-01` |
| Tiêu đề | API chi tiết hóa đơn thiếu kiểm tra tenant của đối tượng |
| Tài sản | Hóa đơn và thông tin khách hàng |
| Actor | Tài khoản test thuộc tenant A, role viewer |
| Entry point | `GET /api/invoices/:invoiceId` trên staging |
| Tiền điều kiện | Biết ID của fixture thuộc tenant B |
| Kỳ vọng | Không trả dữ liệu ngoài tenant A |
| Quan sát | Response chứa marker giả của invoice B |
| Tác động | Rò rỉ dữ liệu giữa tenant |
| Nguyên nhân giả thuyết | Repository query theo invoice ID, không ràng buộc tenant |
| Bằng chứng | Request đã che token, request ID, response đã lọc, fixture snapshot |
| Khuyến nghị | Tenant-scoped lookup và object-level authorization tại service |
| Retest | Cùng request không trả marker B; DB, cache và audit phù hợp |

**Khắc phục theo nguyên nhân gốc:**

1. Tải tài nguyên trong phạm vi tenant đã xác minh; không trả metadata ngoài scope.
2. Kiểm tra quyền trên đúng resource và action ở service sở hữu dữ liệu.
3. Dùng DTO/field allowlist; không cho client sửa tenant, owner hoặc trạng thái bảo mật nếu không có action riêng.
4. Bao phủ các đường bulk, search, export, GraphQL, worker và storage.
5. Phân vùng cache theo quyền; giới hạn và thu hồi file link theo mô hình rủi ro.
6. Ghi audit đúng decision và action outcome, thêm regression test cho case đã phát hiện.
7. Retest cả positive control để bảo đảm user hợp lệ vẫn sử dụng được chức năng.

Không khắc phục bằng cách chỉ đổi ID số sang UUID hoặc ẩn ID khỏi UI. Những biện pháp đó có thể làm giảm khả năng đoán nhưng không loại bỏ nguyên nhân thiếu authorization.

## 16. Bài tập thực hành: mô hình hóa IDOR cho ứng dụng tài liệu

Ứng dụng `DocsLab` có hai tenant A và B, các API:

- `GET /api/documents/:id`
- `PATCH /api/documents/:id`
- `POST /api/documents/bulk-update`
- `POST /api/documents/:id/export`
- `GET /api/files/:fileId/download`

User `uA` là editor tenant A; `uB` là viewer tenant B; `uMulti` là viewer A/editor B. Tài liệu `doc-A-1` thuộc A và do uA sở hữu, `doc-A-2` thuộc A nhưng của người khác, `doc-B-secret` thuộc B và chứa marker giả. File `file-B-1` đính kèm doc-B-secret.

Hãy lập một threat model:

1. Liệt kê asset, actor, trust boundary, entry point và data flow.
2. Viết ít nhất **6 abuse case**: đọc IDOR, sửa IDOR, bulk trộn tenant, file link, role đa tenant, worker/export.
3. Với mỗi case ghi subject, action, resource, context, điều kiện tiên quyết, tác động và kiểm soát phòng vệ.
4. Vẽ attack tree cho mục tiêu “uA đọc được doc-B-secret”.
5. Chọn 4 test case có before/after state; chứng minh response không lộ marker B và không có tác dụng phụ.
6. Viết finding report giả định và kế hoạch retest.
7. Thử thay ID thành UUID khó đoán trong fixture rồi giải thích vì sao kết quả threat model về object authorization vẫn không đổi.

**Gợi ý đánh giá:** Một câu trả lời tốt phải cho thấy ID chỉ là tham chiếu. Quyết định truy cập cần dựa trên danh tính đã xác minh, action, resource thật, tenant và context. Cần mô hình hóa cả API, file storage, bulk, cache và worker, không dừng ở một endpoint GET.

## 17. Checklist threat model IDOR

Trước khi kết thúc threat modeling, xác nhận:

- Đã xác định tài sản nhạy cảm, chủ thể, action, resource, tenant và context.
- Đã vẽ các luồng dữ liệu cùng ranh giới tin cậy từ client đến service, database, storage, cache và worker.
- Đã lập danh sách mọi entry point nhận ID hoặc trả dữ liệu liên quan đến resource.
- Đã mô hình hóa actor có role thấp, role cao, nhiều tenant, tài khoản bị thu hồi và tác nhân chưa xác thực.
- Đã có abuse case cho đọc, sửa, xóa, export, bulk, search, nested resource và file link.
- Đã xác định PEP/PDP, nguồn membership và resource facts; không tin ID/tenant/owner từ client.
- Đã định nghĩa cách xử lý Deny, NotApplicable, Indeterminate và lỗi phụ thuộc theo fail-closed.
- Đã kiểm tra cache, signed URL, worker, TOCTOU và các đường vòng.
- Đã gắn mỗi threat với kiểm soát, test, bằng chứng và chủ sở hữu khắc phục.
- Đã có regression test xác minh cả response và **không có dữ liệu/tác dụng phụ ngoài quyền**.

IDOR là vấn đề về **quyền trên đối tượng**, không phải đơn thuần về độ khó đoán của định danh. Threat model tốt lần theo đường đi từ actor đến resource, làm rõ ranh giới tenant và trust boundary, rồi biến từng giả thuyết tấn công thành kiểm soát và kiểm thử có thể xác minh.
