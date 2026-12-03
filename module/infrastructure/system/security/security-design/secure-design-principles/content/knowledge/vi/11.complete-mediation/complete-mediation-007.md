# Kiểm tra ở service và repository

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **complete mediation**: mọi lần truy cập tài nguyên nhạy cảm phải đi qua quyết định kiểm soát quyền phù hợp, không chỉ được kiểm tra tại lúc đăng nhập hoặc ở một endpoint đầu tiên.
2. Phân biệt trách nhiệm của **HTTP/API layer**, **service/application layer**, **repository/data access layer** và **cơ sở dữ liệu** khi thực thi xác thực và phân quyền.
3. Thiết kế các API đọc, sửa, xóa, tìm kiếm và xử lý hàng loạt sao cho quyền trên **hành động, tài nguyên, tenant và trạng thái hiện tại** được kiểm tra đầy đủ.
4. Nhận diện đường bỏ qua kiểm soát: gọi repository trực tiếp, background worker, cache, export, signed URL, endpoint quản trị, truy vấn không lọc tenant và lỗi **TOCTOU**.
5. Áp dụng truy vấn có điều kiện, scope theo tenant, ràng buộc ở database khi phù hợp và kiểm thử âm tính để giảm lỗi phân quyền.
6. Đánh giá đánh đổi giữa nhiều lớp kiểm tra với hiệu năng, tính nhất quán và khả năng phục hồi, đồng thời ghi lại quyết định kiến trúc.

## 1. Vấn đề: kiểm tra một lần chưa đủ cho mọi lần truy cập

Một ứng dụng quản lý tài liệu có API `GET /documents/:id`. Gateway xác thực token người dùng và chuyển request đến Document Service. Nếu service lấy bản ghi bằng `documentId` mà không kiểm tra **người gọi có quyền đọc tài liệu đó hay không**, người dùng đã đăng nhập vẫn có thể đoán ID tài liệu của tổ chức khác và xem dữ liệu ngoài quyền.

Tình huống khác: một endpoint cập nhật tài liệu có kiểm tra quyền đầy đủ. Nhưng khi nhóm bổ sung tính năng xuất hàng loạt, worker chạy truy vấn `SELECT * FROM documents` bằng một tài khoản database có quyền rộng. Đường xuất mới bỏ qua toàn bộ logic phân quyền đã được thực hiện ở endpoint cũ.

Nguyên tắc **complete mediation** nhắc rằng hệ thống không nên suy ra “đã kiểm tra trước đó thì các truy cập sau mặc nhiên được phép”. **Mỗi đường truy cập và mỗi thao tác quan trọng** phải được kiểm soát theo ngữ cảnh và tài nguyên mà nó thật sự sử dụng.

> **Câu hỏi cốt lõi:** Dù request đi qua API chính, job nền, admin tool, cache hay repository, có đường nào lấy hoặc thay đổi tài nguyên nhạy cảm mà không được thực thi chính sách quyền tương ứng không?

Một hệ thống thực tế không nhất thiết phải gọi **một dịch vụ phân quyền từ xa cho từng câu lệnh SQL**. Điều cần đạt là mọi truy cập bảo mật đều chịu **cơ chế thực thi có hiệu lực**: có thể kết hợp kiểm tra ở service với truy vấn ràng buộc tài nguyên/tenant, chính sách tại database, quyền của credential và kiểm tra ở điểm phân phối dữ liệu.

## 2. Complete mediation là gì, và không phải là gì?

**Complete mediation** là nguyên tắc mọi hành động truy cập đối tượng được bảo vệ đều phải được một cơ chế kiểm soát quyền có thẩm quyền đánh giá. Không được cho phép một lần kiểm tra cũ trở thành **vé thông hành vô thời hạn** cho những hành động hoặc tài nguyên khác.

Trong kiến trúc nhiều tầng, complete mediation gắn chặt với:

- **Least privilege:** chỉ cho hành động và tài nguyên thực sự cần.
- **Fail securely:** thiếu bằng chứng hoặc không quyết định được quyền thì không cấp quyền mới.
- **Secure defaults:** tài nguyên mới mặc định riêng tư; endpoint mới không tự nhận chế độ public.
- **Defense in depth:** lỗi một kiểm tra trong service không dễ biến thành truy vấn dữ liệu ngoài phạm vi.
- **Trust boundaries:** mỗi nơi tiếp nhận dữ liệu hoặc yêu cầu từ vùng kém tin cậy phải xác thực, hạn chế quyền thích hợp.
- **Separation of duties:** workload đọc dữ liệu không tự sửa được chính sách cấp quyền hoặc tài khoản database của mình.

### 2.1. Các trường hợp dễ bị hiểu sai

| Quan niệm | Vấn đề | Thiết kế tốt hơn |
| --- | --- | --- |
| “Gateway đã xác thực, nên service chỉ cần tin user ID.” | Xác thực không quyết định quyền trên tài liệu | Service xác minh ngữ cảnh danh tính đáng tin và đánh giá quyền đối tượng |
| “Chỉ cần ẩn nút sửa khỏi UI.” | Client có thể gọi API trực tiếp | Quyền được cưỡng chế tại API/service và tầng dữ liệu |
| “Đã kiểm tra quyền khi enqueue job.” | Quyền hoặc trạng thái tài liệu có thể đổi trước lúc worker chạy | Xác định chính sách kiểm tra lại và grant theo job/tài nguyên ở thời điểm thực thi |
| “Có điều kiện `tenantId` trong một endpoint là đủ.” | Endpoint khác, export hoặc query mới có thể quên điều kiện | Tạo data-access API nhận scope bắt buộc và kiểm thử mọi đường |
| “RLS luôn chặn được mọi truy cập.” | Role bypass/owner, context sai hoặc direct DB credential có thể làm suy yếu RLS | Cấu hình role, context và các quyền thực tế; kiểm chứng trong DB |
| “Cache lấy dữ liệu từ API đã kiểm tra nên lần sau khỏi kiểm.” | Cache key, ACL, tenant và quyền có thể thay đổi | Kiểm soát quyền khi truy xuất và phân phối; chiến lược invalidation |

## 3. Trách nhiệm của từng tầng

Với API quản lý tài liệu nhiều tenant, các tầng có vai trò khác nhau:

| Tầng | Trách nhiệm chính | Điều không nên mặc nhiên tin |
| --- | --- | --- |
| **Gateway / authentication** | Xác minh bằng chứng danh tính, loại request không hợp lệ, giới hạn nguồn/truy cập | Token hợp lệ không đồng nghĩa có quyền trên mọi tài liệu |
| **Controller / API handler** | Validate input, định tuyến, lấy principal từ nguồn đã xác minh | Không lấy `userId`, `role`, `tenantId` do client gửi làm quyền |
| **Service / use case** | Ra quyết định nghiệp vụ trên hành động, tài nguyên, trạng thái và actor; phối hợp thay đổi | Không cho phép chỉ vì repository trả được dữ liệu |
| **Repository / data access** | Cưỡng chế scope dữ liệu trong truy vấn; không cung cấp hàm truy cập toàn cục cho đường thông thường | Không dùng `findById(id)` không tenant trong ngữ cảnh đa tenant |
| **Database / storage** | Quyền tài khoản, transaction, constraints, RLS hoặc phân đoạn dữ liệu khi phù hợp | Không mặc định tài khoản ứng dụng có mọi quyền |
| **Background job / integration** | Dùng danh tính riêng, scope công việc và kiểm tra quyền/điều kiện tại thời điểm xử lý | Không coi metadata của queue là bằng chứng quyền tự thân |

Hai kiểm tra ở service và repository có **mục đích bổ trợ**, không nhất thiết trùng lặp từng biểu thức:

- **Service** hiểu *ai có quyền thực hiện hành động nào trong tình huống nghiệp vụ nào*. Ví dụ, chỉ chủ sở hữu hoặc biên tập viên có quyền phù hợp mới được xuất tài liệu chưa phát hành.
- **Repository** giới hạn *những bản ghi nào có thể đọc hoặc thay đổi* theo tenant, ID và điều kiện đã xác định; giảm nguy cơ một query quên ràng buộc làm lộ cả tổ chức khác.

Nếu cả service và repository chạy cùng một tiến trình có credential DB toàn quyền, hai lớp đó đặc biệt hữu ích trước **lỗi lập trình thông thường**, nhưng **không độc lập hoàn toàn trước kẻ tấn công đã có khả năng thực thi mã tùy ý trong tiến trình**. Với threat model mạnh hơn, cần thêm ranh giới DB role, RLS được cấu hình đúng, phân vùng dữ liệu hoặc dịch vụ truy cập dữ liệu riêng.

## 4. Luồng request và nơi ra quyết định

```mermaid
flowchart LR
    U["Người dùng / Client<br/>không đáng tin"]
    G["Gateway<br/>AuthN, rate limit"]
    C["API Controller<br/>validate input"]
    S["Document Service<br/>policy theo hành động / tài nguyên"]
    R["Document Repository<br/>tenant/resource scoped query"]
    DB[("Database<br/>role, RLS/constraints khi dùng")]
    A[("Audit<br/>quyền riêng")]
    U --> G --> C --> S --> R --> DB
    S -. "Sự kiện quyết định quyền" .-> A
    DB -. "Thay đổi có kiểm soát" .-> A
```

Một quy trình đọc tài liệu có thể là:

1. Gateway hoặc API xác thực request theo phương thức đã chọn; principal **được tạo từ bằng chứng xác minh phía server**.
2. Controller kiểm tra định dạng `documentId`, không nhận `tenantId` hoặc quyền do client tự quyết.
3. Service lấy dữ liệu trong **phạm vi tenant của principal**, áp dụng chính sách sở hữu, chia sẻ, trạng thái và hành động `document:read`.
4. Repository buộc mọi truy vấn dữ liệu của use case đi qua scope đã xác minh; database thực thi quyền của account và các ràng buộc còn lại.
5. Chỉ sau khi được phép, dữ liệu mới được đưa vào response; log/audit không chứa nội dung hoặc credential không cần thiết.

Không nên cho phép controller tùy ý bypass service rồi gọi repository tổng quát để “tối ưu” một endpoint mới.

### 4.1. Tìm đúng ranh giới tài nguyên

Ranh giới không chỉ là **HTTP request**. Cần xem cả:

- File đính kèm nằm trong object store.
- Kết quả search hoặc danh sách nhiều tài liệu.
- Dữ liệu xuất CSV/PDF và signed URL tải bản xuất.
- Dòng dữ liệu gửi qua WebSocket hoặc SSE.
- Một job worker đang đọc tài liệu sau thời gian xếp hàng.
- Bản sao cache có thể trả nhầm tenant.
- Admin endpoint, CLI bảo trì, batch migration, scheduled job và hệ thống tích hợp.

Tất cả có thể chạm vào **cùng tài sản** nhưng qua những đường kỹ thuật khác nhau.

## 5. Cơ sở thiết kế: principal và scope phải đáng tin

Để tránh mỗi hàm tự tái xây cơ chế nhận diện, hệ thống có thể tạo một đối tượng `VerifiedPrincipal` duy nhất tại ranh giới xác thực, rồi truyền xuống service và repository.

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  roles: ReadonlyArray<string>;
};

type DocumentAction = "document:read" | "document:edit" | "document:delete";

// Chỉ authentication middleware đáng tin tạo VerifiedPrincipal.
// Không khởi tạo principal từ req.body hoặc query string.
```

Đây là **kiểu dữ liệu mô tả**, không phải bảo đảm mật mã. Trong TypeScript, client hoặc mã ứng dụng vẫn có thể tạo object trông giống `VerifiedPrincipal`. Sự tin cậy đến từ **đường tạo principal và biên giới runtime**, không đến từ tên type.

Nếu service khác gọi API, phải xác minh **danh tính workload** hoặc bằng chứng ủy nhiệm đã được thiết kế; không tin trực tiếp header `X-User-Id` hoặc `X-Tenant-Id` do bất kỳ client nào gửi. Đặt header chỉ có giá trị khi một gateway đáng tin loại bỏ header do client tự gửi, đặt lại từ bằng chứng đã xác thực và kết nối tới backend được bảo vệ.

### 5.1. Đừng trộn định danh với quyền

Một principal có thể thuộc tenant A nhưng không mặc nhiên được đọc mọi dữ liệu tenant A. Ngược lại, người dùng có thể được chia sẻ một tài liệu thuộc tenant khác qua quy trình hợp lệ. Chính sách chia sẻ đó phải được biểu diễn **rõ ràng**, không giải quyết bằng cách bỏ toàn bộ bộ lọc tenant.

Tách thành:

- **Phạm vi sở hữu:** tài liệu thuộc tenant nào, phiên bản nào?
- **Chủ thể:** người dùng/dịch vụ được xác minh là ai?
- **Hành động:** đọc, sửa, xóa, xuất, chia sẻ hay quản trị?
- **Quan hệ/quy tắc:** chủ sở hữu, thành viên dự án, share grant, thời hạn và trạng thái?
- **Ngữ cảnh:** tổ chức, thời gian, yêu cầu xác thực bổ sung hoặc điều kiện pháp lý?

## 6. Ví dụ TypeScript: service policy kết hợp repository có scope

Giả sử tài liệu thuộc đúng một tenant và yêu cầu hiện tại không hỗ trợ chia sẻ chéo tenant. Repository được thiết kế để **không có phương thức đọc theo ID trần** dành cho use case thông thường.

```ts
type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  visibility: "private" | "tenant";
  status: "draft" | "published";
  content: string;
};

interface DocumentRepository {
  findInTenant(tenantId: string, documentId: string):
    Promise<DocumentRecord | null>;
}

interface DocumentPolicy {
  canRead(principal: VerifiedPrincipal, doc: DocumentRecord):
    Promise<boolean>;
}

async function readDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  repository: DocumentRepository,
  policy: DocumentPolicy
): Promise<DocumentRecord> {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  const doc = await repository.findInTenant(
    principal.tenantId,
    documentId
  );
  if (!doc) {
    throw new NotFoundError();
  }

  if (!(await policy.canRead(principal, doc))) {
    // Có thể dùng NotFound để hạn chế tiết lộ sự tồn tại tài nguyên;
    // chọn hành vi phản hồi nhất quán với chính sách API.
    throw new NotFoundError();
  }

  return doc;
}
```

**Tính chất của ví dụ:**

- Truy vấn ràng buộc `tenantId` và `documentId`; người dùng tenant A không thể lấy bản ghi tenant B chỉ bằng cách đổi ID.
- Policy ở service kiểm tra các quy tắc mà `tenantId` không thể biểu diễn đầy đủ: sở hữu, trạng thái, quyền được chia sẻ, hành động.
- Không có nhánh `catch` chuyển lỗi policy thành `ALLOW`.
- Nếu mô hình nghiệp vụ hỗ trợ chia sẻ chéo tenant, cần xây dựng truy vấn/grant rõ ràng cho tài liệu được chia sẻ; không nới phương thức chung thành `findById` toàn cục.

**Giới hạn:** Hai hàm repository và policy trong cùng process không phải hai ranh giới độc lập tuyệt đối. Khi ứng dụng bị chiếm quyền thực thi mã và credential DB có quyền quá rộng, kẻ tấn công có thể gọi DB trực tiếp. Cần đánh giá mức độ cô lập dữ liệu và quyền DB thực tế.

### 6.1. Truy vấn tại repository phải bao gồm scope

Ví dụ SQL minh họa (tham số được bind an toàn qua database driver, không ghép chuỗi từ input):

```sql
SELECT id, tenant_id, owner_user_id, visibility, status, content
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
LIMIT 1;
```

Hai tham số không được có cùng nguồn tin cậy:

- `:document_id` đến từ request và chỉ là **định danh tài nguyên được yêu cầu**.
- `:verified_tenant_id` đến từ ngữ cảnh danh tính đã xác minh, không phải trường `tenantId` do client tự khai.

Đưa `tenant_id` vào truy vấn giúp tránh việc lấy tài liệu ngoài phạm vi trước khi service áp dụng chính sách. Nó cũng giảm khả năng làm lộ sự tồn tại của đối tượng trong các nhánh lỗi.

## 7. Kiểm tra cả quyền sửa và điều kiện dữ liệu hiện tại

Đọc dữ liệu không giống sửa dữ liệu. Với thao tác cập nhật, một vấn đề phổ biến là:

1. Service đọc tài liệu.
2. Service kiểm tra người gọi được phép sửa.
3. Một request khác thu hồi quyền hoặc chuyển tài liệu sang trạng thái khóa.
4. Request đầu vẫn cập nhật bản ghi vì sử dụng **quyết định quyền cũ**.

Đây là một dạng **time-of-check to time-of-use (TOCTOU)**. Complete mediation cần xét sự nhất quán giữa **lúc quyết định quyền và lúc thực hiện thay đổi**.

### 7.1. Dùng điều kiện trong thao tác cập nhật

Ví dụ minh họa thao tác cập nhật chỉ dành cho chủ sở hữu bản ghi `draft` thuộc đúng tenant:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_user_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
```

Truy vấn ràng buộc nhiều điều kiện **tại thời điểm ghi**, không chỉ dựa vào kiểm tra ban đầu. Nếu không có bản ghi trả về, service không được suy ra cập nhật thành công; có thể đó là tài liệu không tồn tại, đã đổi trạng thái, phiên bản cũ hoặc không đủ quyền.

Ví dụ có giả định đơn giản “chủ sở hữu được sửa bản nháp”. Trong hệ thống thực tế, chính sách có thể liên quan tới membership, grant, tenant status và nhiều bảng. Khi đó cần một transaction hoặc cơ chế dữ liệu thích hợp để giữ tính nhất quán giữa đọc điều kiện quyền và cập nhật; **chỉ thêm điều kiện tenant vào UPDATE chưa giải quyết mọi TOCTOU**.

### 7.2. Khi nào dùng transaction hoặc lock?

| Tình huống | Nguy cơ | Phương án cân nhắc |
| --- | --- | --- |
| Sửa title dựa trên phiên bản bản ghi | Ghi đè thay đổi đồng thời | Optimistic locking với `version` |
| Quyền phụ thuộc một membership có thể bị thu hồi | Membership đổi sau lúc kiểm tra | Transaction và mức cô lập phù hợp; policy cưỡng chế trong thao tác |
| Chuyển tài sản giữa hai tenant | Đọc/sửa không nhất quán | Transaction, constraint và phê duyệt hành động chuyển |
| Trừ số dư hoặc giới hạn quota | Hai request vượt giới hạn do race | Atomic update/lock và invariant tại DB |
| Ghi file ngoài DB sau kiểm tra quyền | Quyền đổi hoặc thao tác ngoài transaction | Grant có scope/thời hạn, kiểm tra ở object store, xử lý tính nhất quán |

**Lưu ý:** Transaction không tự động tạo phân quyền. Nó cung cấp công cụ kiểm soát tính nhất quán; quy tắc **ai được làm gì** vẫn phải được viết đúng và được cưỡng chế ở những điểm sử dụng.

## 8. Repository không được trở thành “đường sau” không có kiểm soát

Một service có thể có các phương thức:

```text
GET /documents/:id          → DocumentService.read()
PUT /documents/:id          → DocumentService.update()
POST /documents/export      → ExportService.export()
POST /admin/reindex         → MaintenanceService.reindex()
Queue: generate-preview     → PreviewWorker.run()
```

Nếu `DocumentService.read()` kiểm tra quyền nhưng `ExportService.export()` hoặc `PreviewWorker.run()` truy cập trực tiếp phương thức repository “find all” bằng credential rộng, complete mediation bị phá vỡ.

### 8.1. Thiết kế giao diện repository hạn chế

Thay vì cung cấp khắp ứng dụng các phương thức tổng quát `findAll()`, `findById()`, `deleteById()`, hãy cân nhắc giao diện thể hiện **phạm vi sử dụng**:

- `findInTenant(verifiedTenantId, documentId)`
- `listVisibleInTenant(verifiedTenantId, filters, page)`
- `updateDraftIfOwned(principalScope, documentId, expectedVersion, patch)`
- `deleteIfAuthorizedScope(scope, documentId)`
- `findForApprovedExport(exportGrant, pagination)`

Giao diện có thể dùng object `TenantScope` hoặc `ExportScope` để giảm việc truyền nhầm các string, nhưng object đó phải được tạo qua đường kiểm tra đáng tin; **đổi tên kiểu không thay thế xác thực**.

### 8.2. Tách đường bảo trì có quyền cao

Một số thao tác hợp lệ cần phạm vi toàn hệ thống, ví dụ migration dữ liệu, khôi phục hoặc phát hiện dữ liệu lỗi. Chúng không nên chia sẻ tùy tiện cùng interface và credential với request người dùng.

Hãy dùng danh tính công việc và đường thực thi riêng, có kiểm soát **ai có thể kích hoạt, tài nguyên bị ảnh hưởng, thời hạn, phạm vi batch và audit**. Quyền bảo trì toàn cục phải là ngoại lệ được quản lý, không trở thành default của repository.

## 9. Database Row-Level Security: lớp phòng vệ hữu ích nhưng có điều kiện

Trong hệ quản trị dữ liệu có hỗ trợ, **Row-Level Security (RLS)** có thể ngăn ứng dụng vô tình truy cập hàng dữ liệu khác tenant nếu chính sách và danh tính được cấu hình đúng.

Ví dụ PostgreSQL ở mức minh họa, giả sử mỗi request có tenant context đáng tin được đặt trong transaction:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_documents_policy
ON documents
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

Ví dụ trên giả định `tenant_id` là cột dạng text và context `app.tenant_id` được hệ thống set đúng trước khi truy vấn; cần điều chỉnh kiểu dữ liệu, role, quyền và policy cho hệ thống cụ thể. Khi không có setting tương ứng, biểu thức so sánh với `NULL` không thành `TRUE`, dẫn tới không cho hàng phù hợp theo policy.

**Không được hiểu ví dụ này như một hệ thống cô lập tenant hoàn chỉnh.** Đặc biệt:

1. PostgreSQL có những role đặc biệt như superuser, role có quyền bypass RLS và chủ sở hữu bảng có thể không chịu RLS theo cách thông thường. Cần kiểm tra account dùng bởi ứng dụng, quyền sở hữu và yêu cầu `FORCE ROW LEVEL SECURITY` nếu phù hợp.
2. Nếu một tiến trình ứng dụng có thể tự đặt `app.tenant_id` thành giá trị bất kỳ và chạy SQL tùy ý, kẻ tấn công đã chiếm tiến trình có thể thay tenant context. RLS này đặc biệt bảo vệ trước **bỏ sót bộ lọc trong code**, không mặc nhiên bảo vệ khỏi mọi trường hợp RCE.
3. Khi dùng connection pool, tenant context phải được đặt theo **transaction/request scope** tin cậy và không rò sang request khác. Không để một kết nối tiếp tục mang tenant của người dùng trước.
4. Chính sách cần bao quát SELECT, INSERT, UPDATE, DELETE, hành vi mặc định, constraint và quyền của những đường bảo trì.
5. Các query hoặc role đặc quyền dùng cho migration phải được quản lý riêng và kiểm toán.

Nếu threat model đòi hỏi cách ly mạnh hơn trước service bị chiếm, cân nhắc database role/credential theo tenant, phân vùng dữ liệu, dịch vụ dữ liệu có policy độc lập hoặc các ranh giới khác. Đánh đổi về độ phức tạp và hiệu năng cần được đánh giá.

## 10. Danh sách, search, export và bulk operations

Kiểm tra quyền trên từng tài liệu khi xem chi tiết nhưng không lọc quyền ở danh sách và search là lỗi kiến trúc thường gặp.

### 10.1. Danh sách và tìm kiếm

Search có thể làm lộ tiêu đề, metadata, snippet hoặc số lượng bản ghi, ngay cả khi API xem chi tiết không cho đọc nội dung. Cần ràng buộc phạm vi và chính sách quyền ở **tầng truy vấn hoặc dịch vụ search** trước khi trả kết quả.

Ví dụ sai:

```ts
// Sai: tìm kiếm toàn cục rồi trả thẳng dữ liệu.
async function unsafeSearch(term: string) {
  return searchIndex.search({ term });
}
```

Hướng thiết kế:

```ts
async function searchDocuments(
  principal: VerifiedPrincipal,
  term: string,
  search: ScopedSearchIndex
) {
  if (!principal.tenantId || !principal.userId) {
    throw new UnauthorizedError();
  }

  // Search layer phải kiểm tra scope hiệu lực;
  // filter này không phải một chuỗi do client tự định nghĩa.
  return search.searchVisibleTo({
    tenantId: principal.tenantId,
    userId: principal.userId,
    term,
    limit: 50
  });
}
```

Đây là **mã giả**: `searchVisibleTo` phải thực sự cưỡng chế chính sách ở index hoặc ở một lớp dữ liệu đáng tin. Nếu một user có quyền xem một phần tài liệu trong tenant, lọc tenant thôi **chưa đủ**. Index còn có thể chậm cập nhật sau khi quyền đổi; phải định nghĩa cách làm mới, kiểm tra lại quyền tại điểm phân phối hoặc giới hạn độ trễ phù hợp.

### 10.2. Bulk operations

Một request có thể chứa 100 `documentId`. Không nên kiểm tra quyền trên bản ghi đầu tiên rồi mặc định cho phép thao tác cả danh sách.

Các lựa chọn nghiệp vụ gồm:

- **All-or-nothing:** chỉ thực hiện nếu toàn bộ item đều được phép và đáp ứng điều kiện; tránh cập nhật một phần ngoài dự kiến.
- **Partial success:** xử lý những item hợp lệ, trả kết quả riêng từng item mà không tiết lộ dữ liệu của tài nguyên không được phép.

Cho dù chọn mô hình nào, phải kiểm tra **từng đối tượng hoặc phạm vi được cưỡng chế tương đương**, áp dụng tenant scope trong query và xử lý tình trạng thay đổi quyền/trạng thái trong quá trình chạy.

### 10.3. Export và bản tải

Xuất dữ liệu thường là một đường nguy hiểm hơn xem một bản ghi vì có thể đọc số lượng lớn. Cần kiểm tra:

- Ai được phép tạo job export, phạm vi và số lượng tối đa?
- Job có kiểm tra lại quyền khi bắt đầu và khi đọc từng lô không?
- Bản export có chứa dữ liệu của tenant/tài liệu ngoài scope không?
- Ai được tải kết quả, trong bao lâu; link tải có thể bị lộ không?
- Khi quyền hoặc job bị thu hồi, hệ thống có ngừng phát hành dữ liệu mới không?

Một URL ký chỉ bảo vệ theo **scope/TTL của URL**; nó không tự cập nhật khi quyền người dùng bị thu hồi. Nếu yêu cầu thu hồi nhanh, cần kiểm tra tại điểm phân phối hoặc cơ chế vô hiệu hóa phù hợp. Dữ liệu đã tải về không thể được “thu hồi” bằng việc khóa URL trong tương lai.

## 11. Job nền và message queue: kiểm tra ở nơi thực hiện thao tác

Một job có thể được đưa vào hàng đợi khi người dùng còn quyền nhưng được xử lý vài giờ sau khi vai trò thay đổi. Hoặc một worker có credential đọc toàn bộ dữ liệu, dù payload chỉ ghi một `tenantId`.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Document API
    participant Q as Queue
    participant W as Export Worker
    participant AUTH as Policy / Grant Service
    participant DB as Scoped Data Store

    U->>API: Yêu cầu export tài liệu
    API->>API: Xác thực và kiểm tra quyền tạo job
    API->>Q: Job ID + phạm vi đã ghi nhận
    W->>Q: Nhận job bằng workload identity
    W->>AUTH: Kiểm tra job và xin grant theo phạm vi
    AUTH->>AUTH: Kiểm tra trạng thái job/quyền/chính sách
    AUTH-->>W: Grant theo đối tượng, hành động và TTL
    W->>DB: Đọc dữ liệu bằng grant/scope
    DB->>DB: Thực thi phạm vi và trạng thái quyền
    DB-->>W: Dữ liệu được phép hoặc từ chối
```

**Điểm cần quyết định rõ trong kiến trúc:**

1. Quyền được “chốt” tại lúc enqueue hay phải được đánh giá lại tại lúc xử lý? Chọn theo tính chất nghiệp vụ và độ nhạy cảm, không ngầm định.
2. Worker có được quyền đọc tất cả tài liệu nếu job hợp lệ chỉ yêu cầu một số ít không?
3. Khi job bị hủy, có thể ngăn cấp grant mới và vô hiệu grant hiện tại trong thời gian chấp nhận được không?
4. Nếu job chạy lâu và membership đổi, cần checkpoint hay grant theo lô không?
5. Nếu policy service không khả dụng, worker có được phép tiếp tục thao tác nhạy cảm không?

Một job được ủy quyền hợp lệ không nhất thiết phải bị hủy chỉ vì phiên trình duyệt kết thúc; có thể có **quyền nghiệp vụ riêng cho job**. Tuy nhiên, quyền này phải có phạm vi, thời hạn, điều kiện và audit rõ ràng, không phải sao chép nguyên credential người dùng vào queue rồi dùng vô hạn.

## 12. Cache, session và quyết định quyền đã cũ

Complete mediation không có nghĩa “không được cache”, mà nghĩa cache không được biến quyết định cũ thành quyền mới không có giới hạn.

### 12.1. Những lớp cache cần xét

| Cache | Nguy cơ | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| **Cache dữ liệu** | Cache key chỉ theo `documentId` khiến tenant A nhận dữ liệu tenant B | Key/scope theo tenant và đối tượng phù hợp; AuthZ trước khi trả |
| **Cache kết quả policy** | ACL bị thu hồi nhưng kết quả `ALLOW` còn hiệu lực | TTL ngắn, invalidation, policy version, giới hạn độ trễ |
| **Search index** | Index vẫn chứa dữ liệu cũ sau thay đổi quyền | Scope tại query và/hoặc kiểm tra lại trước khi phân phối |
| **CDN / reverse proxy** | Response riêng tư bị cache công khai | Cache-Control phù hợp, key theo ngữ cảnh, không cache nhầm |
| **Session/token** | Role cũ tiếp tục có hiệu lực sau thay đổi | Revocation/refresh và kiểm tra chính sách cần thiết |
| **Signed URL** | Link còn hiệu lực sau khi quyền tạo link bị mất | TTL, phạm vi và khả năng vô hiệu hóa theo nhu cầu |

### 12.2. Ví dụ cache key thiếu tenant

```ts
// Sai: cùng documentId có thể gây nhầm trong mô hình định danh không toàn cục;
// hoặc một response được ủy quyền bị dùng lại cho actor không được phép.
const unsafeKey = "document:" + documentId;

// Chỉ minh họa một phần: thêm tenant giúp giảm va chạm,
// nhưng vẫn cần kiểm tra quyền xem tài liệu tại lúc trả kết quả.
const scopedKey = "tenant:" + principal.tenantId + ":document:" + documentId;
```

Nếu quyền trong cùng tenant còn phụ thuộc người dùng, một cache theo tenant vẫn **không đủ** để tự trả nội dung cho bất kỳ người dùng nào. Nên cache dữ liệu rồi áp dụng phân quyền khi lấy ra, hoặc dùng cơ chế cache có scope và invalidation được chứng minh đúng.

## 13. Thông báo lỗi, audit và tránh rò rỉ thông tin

Phân quyền bị từ chối cũng là một hành vi nhạy cảm:

- **401 Unauthorized** thường biểu thị thiếu hoặc không hợp lệ bằng chứng xác thực, theo quy tắc giao thức/API.
- **403 Forbidden** biểu thị đã xác định request nhưng không được phép thực hiện hành động.
- **404 Not Found** đôi khi được dùng để không tiết lộ tài nguyên có tồn tại hay không.

Chọn chiến lược phản hồi **nhất quán** theo yêu cầu sản phẩm, không thay đổi ngẫu nhiên giữa service và repository khiến người gọi suy ra tài liệu của tenant khác đang tồn tại.

Log/audit có thể chứa `subjectId`, `tenantId`, hành động, tài nguyên, kết quả, lý do tổng quát, correlation ID và thời điểm. Không ghi access token, password, raw secret hoặc nội dung tài liệu. Đối với sự kiện nhạy cảm, tài khoản ứng dụng không nên có quyền xóa toàn bộ log của chính nó.

Không phải mọi request bị từ chối đều cần lưu toàn bộ dữ liệu payload; ghi quá nhiều dữ liệu cũng làm tăng bề mặt lộ thông tin.

## 14. Fail securely: khi policy hoặc repository trả lỗi

| Tình huống | Hành vi an toàn cho thao tác nhạy cảm | Lỗi thiết kế phổ biến |
| --- | --- | --- |
| Thiếu principal đã xác minh | Từ chối trước khi đọc dữ liệu | Tạo user `anonymous-admin` mặc định |
| Không xác định tenant hoặc tài nguyên | Từ chối / trả lỗi phù hợp | Bỏ điều kiện tenant để query chạy được |
| Policy service không phản hồi | Không cấp quyền mới khi không xác minh được | `catch { return true; }` |
| Repository báo lỗi | Không trả dữ liệu hoặc xác nhận cập nhật thành công | Fallback sang query `findAll()` không scope |
| Membership vừa bị thu hồi | Đánh giá trạng thái tại điểm thực hiện theo chính sách | Tin quyết định từ nhiều giờ trước |
| Cache thiếu / hết hạn | Kiểm tra quyền và lấy lại dữ liệu qua đường chính thức | Trả bản cache toàn cục không có AuthZ |
| Worker nhận job không hợp lệ | Dừng xử lý, ghi sự kiện, không dùng credential toàn quyền | Cứ đọc dữ liệu vì job ở queue nội bộ |
| Batch có một item trái quyền | Áp dụng all-or-nothing hoặc partial success đã thiết kế | Kiểm tra item đầu, sửa cả danh sách |
| Dữ liệu đổi trạng thái trong transaction | Không xác nhận hành động trái invariant | Bỏ điều kiện cập nhật để tránh conflict |

**Không nhất thiết phải dừng toàn bộ hệ thống** khi dịch vụ quyền lỗi. Tài nguyên công khai hoặc chức năng không phụ thuộc chính sách đó có thể tiếp tục hoạt động. Nhưng không được mở rộng quyền trên dữ liệu nhạy cảm để “giữ tính sẵn sàng”.

## 15. Đánh giá độ độc lập của lớp bảo vệ và giới hạn quyền

Kết hợp service và repository là quan trọng, nhưng cần biết **điều gì xảy ra khi service bị chiếm quyền thực thi mã**.

| Ranh giới | Bảo vệ tốt trước | Chưa tự giải quyết |
| --- | --- | --- |
| Controller chỉ truyền `VerifiedPrincipal` | Client giả mạo trường `userId`/`tenantId` | Tiến trình server bị chiếm và tự tạo principal |
| Service policy | Endpoint quên kiểm tra trạng thái/sở hữu nếu đường use case được thiết kế đúng | Truy vấn ngoài service hoặc mã độc bỏ qua policy |
| Repository có tenant scope | Lỗi query quên bộ lọc tenant | Kẻ tấn công dùng DB credential rộng để query trực tiếp |
| DB role giới hạn | Service vô tình truy cập bảng/hành động không cần | Truy cập dữ liệu nằm trong phạm vi DB role |
| RLS cấu hình đúng | SQL thường bỏ sót predicate theo tenant | RLS bypass role hoặc context do service bị chiếm tự đặt |
| Phân vùng/identity theo tenant | Giảm phạm vi khi một credential bị lộ | Quản lý khóa, migration, ops và quyền điều khiển tập trung |
| Audit riêng | Phát hiện truy cập trái quyền và thay đổi đáng ngờ | Không ngăn thao tác tức thời nếu không có enforcement |

Một tài khoản database có quyền toàn hệ thống là **điểm tập trung rủi ro**. Phải cân nhắc đặc quyền tối thiểu theo chức năng, tài nguyên, thời gian và phân tách trách nhiệm. Đừng nhầm hai lời gọi kiểm tra trong cùng process với hai cơ chế độc lập hoàn toàn.

## 16. Kiểm thử âm tính: quyền phải bị từ chối tại từng đường

Để chứng minh complete mediation, cần một ma trận kiểm thử dựa trên **tài nguyên, hành động và đường vào**.

| Đường truy cập | Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| `GET /documents/:id` | User tenant A dùng ID tài liệu tenant B | Không trả nội dung/metadata trái phép |
| `PUT /documents/:id` | User có quyền đọc nhưng không có quyền sửa | Không thay đổi bản ghi |
| `DELETE /documents/:id` | User khác chủ sở hữu gửi request xóa | Bị từ chối theo chính sách |
| `GET /documents` | Search/lọc ra tài liệu private của user khác | Không xuất hiện trong kết quả hay count nhạy cảm |
| Export hàng loạt | Danh sách gồm 1 tài liệu không có quyền | Không đưa tài liệu trái quyền vào bản export |
| Worker | Job bị hủy hoặc tenant không khớp | Không đọc/ghi tài nguyên ngoài grant |
| Cache | User B yêu cầu dữ liệu từng được cache cho user A | Không trả dữ liệu trái quyền |
| Signed URL | Link hết hạn hoặc bị thu hồi theo thiết kế | Storage/gateway từ chối |
| RLS/DB | Dùng app DB role thử đọc tenant khác | Bị chính sách DB từ chối theo mô hình đã đặt |
| Admin endpoint | User thường gọi đường quản trị trực tiếp | Bị từ chối; không tự nâng quyền |
| Policy outage | Tắt policy service trong môi trường thử nghiệm | Không có truy cập nhạy cảm mới được cấp |
| TOCTOU | Thu hồi quyền/đổi trạng thái khi update đang chờ | Update không vi phạm điều kiện đã định |

### 16.1. Kiểm thử service và repository độc lập

Ở **service test**, dùng fake repository trả dữ liệu và kiểm tra policy từ chối đúng những hành động không hợp lệ. Ở **repository integration test**, dùng database thật hoặc môi trường tương thích, tạo hai tenant và nhiều loại quyền để kiểm chứng các phương thức không trả dữ liệu ngoài scope, kể cả khi caller biết ID.

Ở **end-to-end test**, gọi từ các entry point thực: REST, admin, queue, export, search, signed URL. Một unit test chỉ khẳng định `canRead()` trả `false` chưa chứng minh endpoint mới có thật sự **gọi** hàm đó.

### 16.2. Test property và mutation

Một tính chất có thể kiểm tra:

> Với mọi tài liệu của tenant B và mọi principal thuộc tenant A không có grant chia sẻ hợp lệ, những đường đọc/xuất thông thường không được trả bất kỳ dữ liệu tài liệu B nào.

Để chắc bài test phát hiện lỗi, có thể cố ý bỏ predicate `tenant_id` hoặc bỏ policy check trong một nhánh trên môi trường thử nghiệm và xác nhận test **bị thất bại**. Đây là cách phát hiện bộ kiểm thử xanh giả do chỉ kiểm tra “happy path”.

Không thực hiện thử thâm nhập hoặc gây thay đổi trái quyền trên môi trường ngoài phạm vi được cho phép.

## 17. Quy trình review khi thêm chức năng truy cập dữ liệu

Một pull request thêm API `POST /documents/bulk-export` nên được đánh giá theo các bước:

1. **Tài sản:** tài liệu, metadata, file đính kèm, dữ liệu tenant nào có thể bị đọc hoặc sửa?
2. **Entry point:** request đi từ client, scheduler, job, CLI hay integration?
3. **Danh tính:** principal/service identity được xác minh ở đâu? Có thông tin do client tự khai bị dùng làm quyền không?
4. **Hành động:** đọc, sửa, xóa, xuất hoặc chia sẻ có chính sách riêng không?
5. **Service:** use case kiểm tra điều kiện nghiệp vụ và trạng thái dữ liệu nào?
6. **Repository:** mọi query có scope theo tài nguyên/tenant/điều kiện cần thiết không?
7. **Thay đổi đồng thời:** có TOCTOU, optimistic locking, transaction hoặc checkpoint cần thiết không?
8. **Đường phụ:** search, cache, export, webhook, signed URL hoặc worker có bypass không?
9. **Hành vi lỗi:** khi policy, DB, cache hoặc dependency lỗi, có thành `ALLOW` không?
10. **Bằng chứng:** có test dương/âm tính ở service, repository và API thật không?

### 17.1. Security invariants cho review

- Không được đọc dữ liệu ngoài phạm vi tenant/grant đã được xác minh.
- Không được thực hiện hành động sửa/xóa nếu service policy không cho phép.
- Không có entry point thông thường nào được bypass data-access scope.
- Không được suy ra quyền từ client-supplied `role` hoặc `tenantId`.
- Khi điều kiện quyền hoặc dữ liệu không thể xác minh, thao tác nhạy cảm bị từ chối.
- Thao tác quan trọng phải được kiểm tra tại thời điểm sử dụng, với chính sách nhất quán theo transaction/job.

## 18. Bài thực hành: tìm đường bỏ qua service policy

### Hệ thống giả định

Nền tảng quản lý báo cáo có:

```text
HTTP:
  GET /reports/:id
    -> ReportService.read(principal, reportId)
    -> ReportRepository.findByTenantAndId(tenantId, reportId)

  POST /reports/export
    -> ExportService.createJob(principal, reportIds)
    -> Queue: { tenantId, reportIds }

WORKER:
  ExportWorker.process(job)
    -> ReportRepository.findByIds(reportIds)
    -> ghi CSV lên object storage
    -> trả signed URL tồn tại 7 ngày

DATABASE:
  app_user có quyền SELECT/UPDATE mọi report của mọi tenant

CACHE:
  key = "report:" + reportId
  không gắn với kiểm tra quyền khi đọc cache
```

**Nhiệm vụ:**

1. Chỉ ra ít nhất **bốn lỗi hoặc điểm chưa được chứng minh an toàn** liên quan tới complete mediation.
2. Vẽ lại luồng kiểm tra quyền cho endpoint đọc, job export, repository, cache và đường tải kết quả.
3. Đề xuất phương thức repository an toàn hơn `findByIds(reportIds)` cho một job thuộc tenant cụ thể; giải thích scope của tham số.
4. Xác định khi nào cần kiểm tra lại quyền nếu job nằm trong hàng đợi 12 giờ và người dùng bị thu hồi quyền sau khi enqueue.
5. Viết ít nhất ba kiểm thử âm tính, một kiểm thử TOCTOU và một kiểm thử dương tính chứng minh chức năng còn hoạt động.
6. Nêu giới hạn còn lại nếu app_user vẫn có quyền đọc mọi tenant dù toàn bộ code đã kiểm tra đúng.

### Hướng giải

**Các điểm rủi ro:** worker dùng `findByIds` không tenant scope; queue payload chứa `tenantId` nhưng chưa chứng minh nguồn/ủy quyền; quyền người tạo job có thể đổi trước lúc xử lý; signed URL có thể sống lâu hơn quyền tải; cache chỉ theo report ID và không kiểm tra quyền; app DB role có quyền rộng làm tăng blast radius nếu service/worker bị chiếm.

**Thiết kế thay thế:** tại enqueue, API xác thực principal và kiểm tra quyền tạo job; hệ thống lưu bản ghi job cùng scope và chủ thể đã xác minh. Tại execution, worker dùng workload identity, xác minh job còn hợp lệ và xin grant có phạm vi/TTL phù hợp. Repository chỉ truy xuất bằng điều kiện tenant/tài nguyên, áp dụng policy ở điểm cần thiết. Cache kiểm tra quyền khi phân phối và không trộn dữ liệu giữa tenant. Link tải bản export có thời hạn/người nhận/phạm vi, cùng chiến lược thu hồi theo độ nhạy cảm.

**Test ví dụ:** user tenant A yêu cầu export ID tenant B phải bị từ chối hoặc không có dữ liệu ngoài scope; job bị hủy trước khi worker chạy không được đọc tài liệu; cache của user A không trả dữ liệu cho user B; update không được thành công khi trạng thái tài liệu đổi sau check; yêu cầu hợp lệ từ người có quyền vẫn tạo và tải báo cáo đúng phạm vi.

Chỉ giảm quyền database hoặc áp dụng RLS mà không kiểm tra service policy cũng chưa đủ khi người dùng trong cùng tenant có các quyền khác nhau. **Hai lớp giải quyết những phần khác nhau của cùng bài toán**.

## 19. Ví dụ Architecture Decision Record

```text
ADR-046: Complete mediation ở Document Service và Data Access

Bối cảnh:
- SaaS có nhiều tenant, sử dụng REST, search, export và worker nền.
- Các endpoint truy cập cùng tài liệu qua nhiều đường khác nhau.
- Một query không tenant scope có thể làm lộ dữ liệu ngoài tổ chức.

Quyết định:
- Controller không tự coi role/tenant do client gửi là đáng tin.
- Service kiểm tra quyền theo hành động, tài nguyên và trạng thái.
- Repository có API scope bắt buộc; đường truy vấn toàn cục
  không được dùng bởi request thông thường.
- Mutation quan trọng giữ điều kiện tenant/quyền/trạng thái tại lúc ghi
  bằng transaction/atomic update phù hợp.
- Job nền có định danh workload, scope và quy tắc kiểm tra lại quyền.
- Search/cache/export/signed URL đều có kiểm soát tại điểm phân phối.
- DB role/RLS/partition được đánh giá nhằm giới hạn blast radius.
- Lỗi policy hoặc dữ liệu không dẫn tới mặc định cho phép.

Đánh đổi:
- Có thêm logic scope, test và xử lý quyền thay đổi giữa các bước.
- Một số truy vấn và job phải thiết kế lại để kiểm tra đúng mà vẫn nhanh.

Kiểm chứng:
- Mọi endpoint và job từ chối truy cập ngoài tenant/ngoài quyền.
- Repository integration test chứng minh tenant scope không bị bỏ qua.
- Không thể sửa dữ liệu khi quyền/trạng thái đổi trước lúc ghi.
- Cache, search và bản export không rò dữ liệu giữa các tenant.
- Lỗi policy/DB không làm phát dữ liệu nhạy cảm.

Rủi ro còn lại:
- Các check nằm trong cùng tiến trình có thể bị bypass nếu tiến trình
  bị chiếm quyền thực thi mã và DB account quá rộng.
- Cần giới hạn thêm quyền DB, danh tính worker, mạng và auditing.
```

## 20. Checklist trước triển khai

- [ ] Đã liệt kê mọi entry point có thể đọc/ghi tài nguyên: API, search, export, cache, worker, admin, integration.
- [ ] Principal được tạo từ danh tính đã xác minh, không từ dữ liệu client tự khai.
- [ ] Service quyết định quyền theo chủ thể, hành động, tài nguyên và trạng thái nghiệp vụ.
- [ ] Repository nhận scope được xác minh; các query thông thường luôn có điều kiện tenant và tài nguyên.
- [ ] Những tài liệu được chia sẻ chéo tenant đi qua grant/quy tắc riêng, không bypass bộ lọc chung.
- [ ] Mutation dùng điều kiện tại lúc ghi hoặc transaction/lock phù hợp để tránh TOCTOU.
- [ ] Kiểm tra quyền đối với từng item hoặc phạm vi được cưỡng chế tương đương khi bulk operations.
- [ ] Search index, count, snippet, metadata và danh sách không lộ tài nguyên ngoài quyền.
- [ ] Cache key/invalidation và kiểm tra quyền khi phân phối không trộn dữ liệu giữa user/tenant.
- [ ] Background job có policy enqueue/execution rõ, quyền theo job và giới hạn thời gian.
- [ ] Signed URL/đường tải có scope, thời hạn và chiến lược thu hồi theo yêu cầu.
- [ ] Quyền database/role/RLS được kiểm tra theo threat model, không chỉ dựa vào tên role.
- [ ] Tài khoản bảo trì đặc quyền tách khỏi đường user request và có audit.
- [ ] Khi policy, DB hoặc dependency lỗi, không fallback sang query toàn cục hoặc `ALLOW`.
- [ ] Log/audit ghi quyết định quan trọng mà không lộ token, secret hoặc dữ liệu nhạy cảm.
- [ ] Đã chạy test âm tính ở controller, service, repository và end-to-end qua các entry point.
- [ ] Có kiểm thử race/TOCTOU, lỗi cache, quyền bị thu hồi và dữ liệu đổi trạng thái.
- [ ] Đã ghi ranh giới bảo vệ, đánh đổi và rủi ro còn lại trong ADR.

## 21. Câu hỏi tự đánh giá

1. Vì sao token hợp lệ ở Gateway chưa chứng minh user được đọc một tài liệu cụ thể?
2. Kiểm tra policy ở service và scope ở repository khác nhau thế nào?
3. Một repository chỉ có `findById(id)` gây nguy cơ gì trong hệ thống đa tenant?
4. Vì sao phải xét TOCTOU khi quyền hoặc trạng thái tài liệu có thể đổi giữa đọc và ghi?
5. Khi nào transaction hoặc cập nhật có điều kiện giúp bảo vệ invariant?
6. RLS có luôn ngăn được tiến trình ứng dụng bị chiếm quyền truy cập tenant khác không? Vì sao?
7. Tại sao search index và số lượng kết quả vẫn có thể làm lộ dữ liệu nếu chỉ API xem chi tiết kiểm tra quyền?
8. Khi worker chạy job nhiều giờ sau enqueue, cần quyết định chính sách quyền ở những thời điểm nào?
9. Vì sao cache theo tenant chưa chắc đã bảo vệ tài liệu private trong cùng tenant?
10. Nếu user có quyền xuất một tài liệu nhưng không có quyền xuất tài liệu khác, bulk export phải xử lý thế nào?
11. Tại sao một signed URL còn hạn có thể trở thành đường bypass sau khi quyền của user bị thu hồi?
12. Bạn sẽ dùng bài kiểm thử nào để chứng minh một endpoint mới thực sự gọi policy chứ không chỉ tồn tại một hàm `canRead` trong mã?

**Ghi nhớ:** **Complete mediation yêu cầu mọi đường truy cập tài nguyên nhạy cảm phải đi qua kiểm soát quyền có hiệu lực.** Service hiểu chính sách nghiệp vụ trên chủ thể–hành động–tài nguyên; repository hạn chế phạm vi dữ liệu ở truy vấn; database, cache, job và object storage cần những ranh giới bổ sung tương ứng. Đánh giá quyền tại lúc sử dụng, xử lý thay đổi đồng thời, từ chối an toàn khi thiếu bằng chứng và kiểm thử các đường truy cập ngoài dự kiến là cách tránh việc một endpoint hoặc một truy vấn mới vô tình phá toàn bộ thiết kế bảo mật.
