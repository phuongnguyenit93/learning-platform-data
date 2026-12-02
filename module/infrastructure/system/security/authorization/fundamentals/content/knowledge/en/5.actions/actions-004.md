# Delete action — Phân quyền cho thao tác xóa tài nguyên

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định cấp quyền luôn liên hệ bốn yếu tố: **principal**, **action**, **resource** và **context**. Bài thuộc chương **Action (bổ sung 2)** này tập trung vào **delete action**: thao tác có thể làm mất khả năng truy cập hoặc loại bỏ dữ liệu, đôi khi không thể khôi phục.

Sau bài học, bạn có thể:

1. Mô tả ý nghĩa của `delete` trong chính sách phân quyền và phân biệt xóa mềm, xóa vĩnh viễn, xóa theo lô, xóa cây tài nguyên và thu hồi quyền.
2. Phân biệt **xác thực người gọi** với **cấp quyền xóa chính tài nguyên được chọn**; xây dựng chính sách dựa trên RBAC, ABAC, quyền cấp đối tượng và tenant.
3. Kiểm tra quyền xóa tại server, xử lý đồng thời và ràng buộc nghiệp vụ như *legal hold*, thời gian lưu giữ, trạng thái đối tượng và phụ thuộc tài nguyên.
4. Thiết kế API xóa, phản hồi lỗi, nhật ký audit và cơ chế xử lý bất đồng bộ sao cho không làm lộ hoặc xóa nhầm dữ liệu.
5. Viết ma trận kiểm thử chống BOLA/IDOR, xóa xuyên tenant, leo thang quyền từ `read`/`update`, xóa hàng loạt và lỗi kiểm tra trước khi thực thi (*TOCTOU*).

## 1. Delete là một hành động cần quyền độc lập

Trong phân quyền, **action** là thao tác mà principal yêu cầu thực hiện trên một resource. `document.delete`, `project.delete` hay `user.deactivate` là những action khác nhau, dù cùng xuất hiện trong nhóm thao tác mang tính hủy bỏ. **Tên endpoint hoặc phương thức HTTP không quyết định toàn bộ ngữ nghĩa quyền**: một request `POST /documents/{id}/trash` cũng có thể là hành động xóa.

Ví dụ người dùng An muốn xóa tài liệu `doc-814`:

| Thành phần | Ví dụ | Câu hỏi cần giải quyết |
| --- | --- | --- |
| **Principal** | User `usr-12` | Ai đang yêu cầu xóa? Danh tính đã xác thực chưa? |
| **Action** | `document.delete` | Người gọi được phép thực hiện chính thao tác xóa không? |
| **Resource** | Tài liệu `doc-814` | Tài liệu thực thuộc ai, tenant nào, trạng thái gì? |
| **Context** | Tenant `org-a`, chính sách lưu giữ, phiên bản tài liệu | Có ràng buộc nào ngăn thao tác lúc này? |

```text
authorize(principal, "document.delete", document, context)
    -> ALLOW | DENY
```

An đăng nhập thành công chỉ chứng minh có thể nhận diện An theo cơ chế xác thực của hệ thống. Điều đó **không cấp quyền xóa**. Quyền đọc một tài liệu cũng không tự kéo theo quyền sửa hay xóa nó. Người được chia sẻ tài liệu để xem thường không được phép xóa bản gốc trừ khi chính sách cấp rõ hành động tương ứng.

> **Nguyên tắc:** Quyền xóa phải được kiểm tra độc lập cho **đúng action, đúng resource, đúng tenant và đúng thời điểm thực thi**. Nếu không tìm thấy quy tắc cho phép rõ ràng, áp dụng **deny by default**.

## 2. “Xóa” có nhiều ngữ nghĩa nghiệp vụ

Trước khi cấp permission, nhóm phát triển cần định nghĩa **xóa thực sự có tác dụng gì**. Nếu các thao tác có hậu quả khác nhau nhưng dùng chung permission `delete`, người được phép bỏ tài liệu vào thùng rác có thể vô tình được phép hủy dữ liệu vĩnh viễn.

| Thao tác | Tác động | Permission gợi ý |
| --- | --- | --- |
| **Soft delete / move to trash** | Đánh dấu đối tượng đã xóa, ẩn khỏi luồng truy cập bình thường; dữ liệu vẫn được lưu | `document.trash` hoặc `document.delete` nếu đã định nghĩa như xóa mềm |
| **Restore** | Khôi phục tài nguyên khỏi trạng thái đã xóa | `document.restore` |
| **Hard delete / purge** | Xóa dữ liệu lưu trữ chính theo chính sách, có thể không khôi phục | `document.purge` |
| **Bulk delete** | Xóa nhiều đối tượng trong một yêu cầu | `document.delete` trên **từng** đối tượng và điều kiện cấp phép cho thao tác lô nếu cần |
| **Cascade / subtree delete** | Xóa cha và các tài nguyên phụ thuộc/con | `project.delete` cùng chính sách rõ ràng cho toàn bộ phạm vi bị ảnh hưởng |
| **Deactivate / revoke** | Vô hiệu hóa tài khoản hoặc thu hồi quyền, không nhất thiết xóa dữ liệu | `user.deactivate`, `membership.revoke` hoặc permission tương ứng |
| **Archive** | Chuyển tài nguyên sang trạng thái lưu trữ hoặc ít sử dụng | `document.archive` nếu hành động khác xóa theo chính sách nghiệp vụ |

Tên permission trên đây là **quy ước minh họa**, không phải bộ permission chuẩn áp dụng cho mọi framework. Hệ thống có thể chọn tên khác, nhưng cần mô tả nhất quán hành động, hậu quả, phạm vi và cách kiểm tra quyền.

### 2.1. Xóa mềm không có nghĩa dữ liệu biến mất ngay

Ví dụ, soft delete có thể ghi `deleted_at`, `deleted_by`, `status='trashed'`. Các API đọc bình thường không trả tài liệu đã xóa; API dành cho người có quyền phục hồi vẫn có thể truy cập bản ghi đó. Muốn soft delete an toàn, cần kiểm soát quyền **liệt kê thùng rác**, **xem dữ liệu đã xóa**, **khôi phục**, **xóa vĩnh viễn** và **thời hạn lưu giữ**.

Thêm `deleted_at` không tự bảo đảm mọi truy vấn đều ẩn dữ liệu: các truy vấn trực tiếp, báo cáo, search index, cache và API xuất dữ liệu cũng phải tuân thủ trạng thái. Soft delete thường là một trạng thái dữ liệu, không phải cơ chế bảo mật hoàn chỉnh.

### 2.2. Hard delete cần quyền và quy trình chặt chẽ hơn

Xóa khỏi bảng chính không nhất thiết xóa ngay các bản sao, bản sao lưu, tệp trong object storage, bản ghi audit và dữ liệu ở hệ thống thứ ba. Cần định nghĩa phạm vi xóa, vòng đời dữ liệu, lưu giữ bắt buộc và cách xác nhận hoàn tất. Không cho phép một người có quyền `document.trash` tự động gọi API `document.purge` nếu quyền hủy vĩnh viễn chưa được cấp riêng.

## 3. Xây dựng chính sách quyền xóa

Một chính sách `delete` thường gồm nhiều điều kiện đồng thời, không chỉ một phép so sánh role:

```mermaid
flowchart TD
    A["Yêu cầu xóa tài nguyên"] --> B["Xác thực principal tại server"]
    B -->|Thất bại| U["401 Unauthorized"]
    B -->|Thành công| C["Tải resource thực và tenant"]
    C --> D["Kiểm tra membership, role, quan hệ đối tượng"]
    D --> E["Kiểm tra ràng buộc ABAC và trạng thái"]
    E --> F["Kiểm tra quyền delete đối với phạm vi ảnh hưởng"]
    F -->|DENY| X["Từ chối và audit"]
    F -->|ALLOW| G["Thực thi thay đổi có kiểm soát"]
    G --> H["Ghi audit / phát sự kiện nhất quán"]
```

Trong sơ đồ, các bước kiểm tra có thể nằm chung một transaction hoặc được hiện thực bằng câu lệnh có điều kiện; nếu bất kỳ điều kiện nào không đạt thì không được thực hiện xóa.

### 3.1. RBAC: role gắn với permission và phạm vi

Ví dụ chính sách của một nền tảng quản lý tài liệu:

| Role tại tenant | `document.read` | `document.update` | `document.delete` | `document.purge` |
| --- | --- | --- | --- | --- |
| `viewer` | Có | Không | Không | Không |
| `editor` | Có | Có | Chỉ tài liệu mình sở hữu, nếu chính sách cho phép | Không |
| `tenant_admin` | Có | Có | Có, trong tenant và còn thỏa các điều kiện khác | Không theo mặc định |
| `retention_officer` | Theo grant riêng | Theo grant riêng | Theo grant riêng | Chỉ khi chính sách hủy vĩnh viễn cho phép |

Điểm quan trọng: một role có tên `admin` **không mặc nhiên vượt qua mọi quy tắc**. Quyền quản trị ở tenant A không chuyển sang tenant B; quyền quản lý nội dung cũng không mặc nhiên được bỏ qua ràng buộc lưu giữ hoặc pháp lý.

### 3.2. ABAC: thuộc tính và điều kiện ngữ cảnh

Các điều kiện thường gặp với delete action:

- `resource.tenantId == principal.activeTenantId`: tài nguyên thuộc phạm vi tenant hợp lệ.
- `resource.ownerUserId == principal.id`: người gọi là chủ sở hữu, nếu chính sách hỗ trợ xóa tài liệu của mình.
- `resource.legalHold == false`: tài nguyên không bị yêu cầu giữ lại.
- `now >= resource.retentionUntil`: đã đến thời điểm được phép hủy bỏ theo chính sách lưu giữ; ngày tháng phải được lấy từ nguồn tin cậy.
- `resource.status` thuộc những trạng thái cho phép xóa; ví dụ dữ liệu đang được chốt sổ có thể bị chặn.
- Mức xác thực đủ mạnh cho thao tác nhạy cảm, nếu chính sách yêu cầu xác thực lại hoặc MFA.

Đây là ví dụ điều kiện chính sách; không phải hệ thống nào cũng bắt buộc có tất cả. **Dữ liệu ABAC phải có nguồn có thẩm quyền**. Trường `legalHold:false` hoặc `ownerUserId` do client tự gửi không được phép làm thay đổi kết quả phân quyền.

### 3.3. Quyền cấp đối tượng và tenant

Nếu `usr-12` được phép xóa `doc-814`, điều đó không suy ra `usr-12` được xóa `doc-815` của người khác. Phải đối chiếu quyền trên **đúng object ID** mà server tải. Trong hệ thống nhiều tenant, cần kiểm tra cả **membership trong tenant** và **tenant thực tế của resource**. Việc sửa `X-Tenant-Id` hoặc đường dẫn URL không được làm thay đổi quyền hiệu lực nếu không có membership/grant hợp lệ.

```http
DELETE /api/tenants/org-a/documents/doc-814 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "version-7"
```

Server xác định principal từ token đã được xác minh; đọc tenant và phiên bản của `doc-814` từ kho dữ liệu; đánh giá `document.delete`; sau đó mới tác động lên bản ghi. `If-Match` có thể được dùng để ngăn xóa dựa trên một phiên bản đã cũ, nhưng **ETag là điều kiện đồng thời, không phải bằng chứng quyền xóa**.

## 4. Thiết kế API delete an toàn

### 4.1. HTTP DELETE và ngữ nghĩa idempotent

Phương thức HTTP `DELETE` được định nghĩa là **idempotent về hiệu ứng mong muốn**: gửi cùng yêu cầu nhiều lần nhằm đưa tài nguyên về trạng thái đã xóa không phải thực hiện thêm các lần xóa khác nhau. Điều đó **không có nghĩa phản hồi các lần phải giống nhau**. Ví dụ, lần đầu có thể trả `204 No Content`, lần sau trả `404 Not Found` mà vẫn phù hợp với tính idempotent.

Ứng dụng cũng có thể dùng `POST /documents/{id}/trash` cho một quy trình chuyển trạng thái phức tạp. Dù dùng phương thức nào, server phải ánh xạ request sang **action nghiệp vụ chính xác** rồi kiểm tra permission tương ứng. Không nên đồng nhất mọi `DELETE` với `purge`, cũng không bỏ kiểm tra quyền cho hành động xóa chỉ vì endpoint dùng `POST`.

| Trạng thái HTTP minh họa | Ý nghĩa trong luồng xóa |
| --- | --- |
| `204 No Content` | Đã hoàn tất thao tác xóa theo ngữ nghĩa API, không có body trả về |
| `202 Accepted` | Yêu cầu xóa bất đồng bộ đã được chấp nhận, chưa nhất thiết hoàn tất |
| `401 Unauthorized` | Chưa có bằng chứng xác thực hợp lệ |
| `403 Forbidden` | Principal đã xác thực nhưng không có quyền thực hiện thao tác |
| `404 Not Found` | Không tìm thấy tài nguyên hoặc cố ý che giấu sự tồn tại theo chính sách |
| `409 Conflict` | Trạng thái hoặc quan hệ phụ thuộc khiến yêu cầu chưa thể thực hiện |
| `412 Precondition Failed` | Điều kiện như `If-Match` không còn phù hợp |

Mã lỗi cần được sử dụng nhất quán. Trong API cần bảo vệ sự tồn tại của đối tượng, có thể trả `404` thay cho `403` để tránh lộ ID tài nguyên; tuy nhiên **không được trả dữ liệu trái phép** dưới bất kỳ dạng nào.

### 4.2. Đừng tin vào danh tính hoặc quyền do client khai

Request sau có thể là một nỗ lực tăng quyền:

```http
DELETE /api/tenants/org-a/documents/doc-814 HTTP/1.1
Authorization: Bearer <access-token>
X-User-Id: usr_admin
X-Tenant-Id: org-a
Content-Type: application/json

{"role":"tenant_admin","ownerUserId":"usr_admin","force":true}
```

Các trường `X-User-Id`, `role`, `ownerUserId` và `force` trong request **không chứng minh** principal có quyền. Server phải tự xác định người gọi, quyền hiện hành, tenant thực, chủ sở hữu, trạng thái và các ràng buộc không thể ghi đè. Nếu ứng dụng có chức năng “force delete”, đó là một **permission riêng** hoặc một quy trình nâng quyền có kiểm soát, không phải một boolean tự khai.

## 5. Ví dụ TypeScript: đánh giá quyền xóa tài liệu

Giả sử chính sách nghiệp vụ của một ứng dụng tài liệu là:

- User phải có tài khoản và membership đang hoạt động trong tenant của tài liệu.
- `tenant_admin` được xóa mềm tài liệu trong tenant; `editor` chỉ được xóa mềm tài liệu do chính mình sở hữu.
- `viewer` không được xóa. Chia sẻ quyền `read` không cấp quyền `delete`.
- Không ai được xóa tài liệu khi còn *legal hold* hoặc thời gian lưu giữ bắt buộc chưa hết, kể cả `tenant_admin`.
- Thao tác trong đoạn mã này **chỉ xóa mềm**, không bao gồm `purge` hay xóa cây tài nguyên.

```ts
type TenantRole = "viewer" | "editor" | "tenant_admin";

type Principal = {
  kind: "user";
  id: string;
  accountActive: boolean;
  activeTenantId: string;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  deletedAt: Date | null;
  legalHold: boolean;
  retentionUntil: Date | null;
};

type Decision =
  | { allowed: true; reason: "delete_permitted" }
  | { allowed: false; reason: string };

function authorizeSoftDelete(
  principal: Principal,
  membership: Membership | null,
  document: Document,
  now: Date
): Decision {
  if (!principal.accountActive) {
    return { allowed: false, reason: "inactive_account" };
  }
  if (!membership?.active || membership.userId !== principal.id) {
    return { allowed: false, reason: "missing_membership" };
  }
  if (
    principal.activeTenantId !== document.tenantId ||
    membership.tenantId !== document.tenantId
  ) {
    return { allowed: false, reason: "tenant_mismatch" };
  }
  if (document.deletedAt !== null) {
    return { allowed: false, reason: "already_deleted" };
  }
  if (document.legalHold) {
    return { allowed: false, reason: "legal_hold" };
  }
  if (document.retentionUntil !== null && now < document.retentionUntil) {
    return { allowed: false, reason: "retention_not_expired" };
  }

  const isTenantAdmin = membership.role === "tenant_admin";
  const isOwnerEditor =
    membership.role === "editor" && document.ownerUserId === principal.id;

  if (!isTenantAdmin && !isOwnerEditor) {
    return { allowed: false, reason: "delete_permission_missing" };
  }
  return { allowed: true, reason: "delete_permitted" };
}
```

Đây là **hàm chính sách**, chưa phải endpoint hoàn chỉnh. Server phải tạo `principal` từ bằng chứng xác thực đã được xác minh; tra membership, tài liệu và dữ liệu lưu giữ từ nguồn có thẩm quyền. Không truyền đối tượng `principal`, `membership` hoặc `document` do client tự dựng trực tiếp vào hàm rồi coi là đáng tin.

Hàm không cấp quyền xóa mọi tài liệu cho `editor`, không cấp quyền xuyên tenant cho `tenant_admin`, và không bỏ qua điều kiện ABAC khi role hợp lệ. Muốn bổ sung service principal cho job dọn dẹp, cần một **nhánh chính sách rõ ràng** với grant, scope, thời hạn và loại action riêng; không ép danh tính dịch vụ vào user có role quản trị.

### 5.1. Đưa quyết định vào đường thực thi

Luồng endpoint nên được xây dựng như sau:

```text
1. Server xác thực session/access token; ánh xạ ra principal đáng tin.
2. Chuẩn hóa action thành document.delete theo chính sách đã định nghĩa.
3. Tải document theo id, xác nhận tenant thực và trạng thái hiện hành.
4. Tải membership/grant, thuộc tính ABAC và điều kiện lưu giữ hiện hành.
5. Đánh giá authorization, bao gồm quyền của đúng object.
6. Thực thi UPDATE/DELETE có điều kiện trong cơ chế nhất quán thích hợp.
7. Ghi audit và thông báo thay đổi/cache invalidation phù hợp.
```

**Cảnh báo về TOCTOU:** Nếu kiểm tra `legalHold=false` trong request A rồi một request khác bật `legalHold=true` trước khi A thực sự xóa, dữ liệu có thể bị xóa sai. Cần gắn điều kiện quyền và điều kiện trạng thái với câu lệnh cập nhật, hoặc dùng giao dịch và cơ chế khóa/isolation phù hợp để bảo toàn chính sách khi có thao tác đồng thời. Kiểm tra quyền ở middleware rồi mặc nhiên tin suốt vòng đời request là chưa đủ với thao tác nhạy cảm.

## 6. Ví dụ PostgreSQL: soft delete có điều kiện ngay tại bước ghi

Giả sử các bảng `documents` và `tenant_memberships` đã tồn tại, và server đã xác minh `principal.id`. Ví dụ PostgreSQL dưới đây **đồng thời kiểm tra các điều kiện chính yếu và cập nhật tài liệu trong một câu lệnh**. Các tham số `$1..$4` được server truyền có kiểu phù hợp, không được dùng chuỗi SQL nối từ request.

```sql
-- $1: principal_id từ xác thực server
-- $2: document_id do request chọn (chỉ là đối tượng cần xem xét)
-- $3: tenant_id đã xác minh principal được phép sử dụng
-- $4: expected_version (giá trị điều kiện cập nhật của client)

UPDATE documents AS d
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = $1,
    version = d.version + 1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.version = $4
  AND d.deleted_at IS NULL
  AND d.legal_hold = FALSE
  AND (d.retention_until IS NULL OR d.retention_until <= CURRENT_TIMESTAMP)
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = $1
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND (
        m.role = 'tenant_admin'
        OR (m.role = 'editor' AND d.owner_user_id = $1)
      )
  )
RETURNING d.id, d.tenant_id, d.version, d.deleted_at;
```

Nếu không có hàng nào được cập nhật, server **không được mặc định** rằng tài liệu không tồn tại: nó có thể đã bị xóa, sai tenant, sai phiên bản hoặc thiếu quyền. Phản hồi `404`, `403`, `409` hay `412` phải tuân theo chính sách phát lộ thông tin và quy tắc API đã công bố.

Câu lệnh duy nhất giúp tránh khoảng trống giữa việc đọc trạng thái **của chính hàng tài liệu** và thao tác ghi. Tuy nhiên, khi membership hoặc grant thay đổi đồng thời, hệ thống cần xác định rõ **thứ tự hiệu lực của việc thu hồi quyền** và dùng transaction/isolation/locking hoặc cơ chế quản lý phiên bản quyền thích hợp. Một `EXISTS` đọc membership trong statement không tự giải quyết mọi trường hợp xung đột với việc thu hồi quyền trên transaction khác.

Để có audit đáng tin cậy và gửi sự kiện xóa, có thể ghi **bản ghi audit và outbox event trong cùng transaction với thay đổi dữ liệu**. Consumer xử lý sự kiện cần có cơ chế chống xử lý trùng, nhất là khi đồng bộ sang search index hoặc object storage.

## 7. Xóa tập hợp và tài nguyên phân cấp

### 7.1. Bulk delete: kiểm tra từng đối tượng

Giả sử API nhận:

```json
{
  "documentIds": ["doc-814", "doc-815", "doc-920"]
}
```

Không nên kiểm tra quyền trên `doc-814` rồi suy ra cả ba tài liệu đều được xóa. Mỗi ID có thể thuộc chủ sở hữu, tenant, trạng thái lưu giữ hoặc nhánh tài nguyên khác nhau.

Trước khi thực thi, xác định chính sách **atomic all-or-nothing** (nếu một đối tượng bị từ chối thì không xóa đối tượng nào) hay **partial success** (chỉ xóa đối tượng đủ quyền và báo rõ kết quả trong phạm vi cho phép). Hai mô hình đều có thể hợp lệ nhưng phải rõ ràng, kiểm thử được và tránh làm lộ sự tồn tại của đối tượng ngoài quyền. Đặt giới hạn số lượng ID, kiểm soát timeout và đánh giá tải hệ thống để tránh lạm dụng endpoint xóa hàng loạt.

### 7.2. Xóa cha và cascade

Một project có thể chứa folder, document, task, comment và attachment. Xóa project có thể kéo theo việc xóa nhiều tài nguyên con nếu cấu trúc dữ liệu dùng `ON DELETE CASCADE` hoặc code nghiệp vụ triển khai cascade.

```mermaid
flowchart TD
    P["Project: Apollo"] --> F["Folder: Design"]
    F --> D["Document: spec.md"]
    D --> A["Attachment: diagram.png"]
    P --> T["Task: Deploy"]
```

**Quyền `project.delete` phải được định nghĩa kèm hậu quả với toàn bộ subtree**. Có ít nhất hai cách thiết kế:

- Xác định xóa project là quyền quản trị có hiệu lực trên toàn bộ tài nguyên con, chỉ cấp cho principal đủ đặc quyền và sau khi đã kiểm tra ràng buộc riêng ở con.
- Yêu cầu principal có quyền xóa từng tài nguyên con; từ chối toàn bộ nếu còn đối tượng không được xóa.

Không có quy tắc mặc định đúng cho mọi sản phẩm. Dù chọn cách nào, điều kiện như *legal hold*, tenant boundary, tài liệu bị khóa hoặc retention policy phải tiếp tục có hiệu lực. Nếu xóa cha có thể vô tình vượt qua kiểm tra quyền đối tượng con, **phải đặt kiểm tra trước tác động cascade**. Đừng để ràng buộc `ON DELETE CASCADE` biến một quyền xóa nút cha thành lỗ hổng xóa dữ liệu nhạy cảm.

### 7.3. Xóa bất đồng bộ và dữ liệu ngoài cơ sở dữ liệu

Với hàng triệu bản ghi hoặc tệp trong object storage, thao tác có thể chạy thành job và API trả `202 Accepted`. Khi đó cần:

1. Xác thực và kiểm tra quyền được phép **khởi tạo** job, ghi nhận phạm vi được cấp.
2. Ràng buộc job với `actorPrincipalId`, tenant, action, danh sách hoặc bộ lọc đối tượng đã được xác định an toàn, thời hạn và chính sách hiệu lực.
3. Xác định khi worker chạy sẽ **kiểm tra lại quyền/trạng thái** hay sử dụng một ủy quyền đã được chốt và ký hợp lệ; chọn cách nào phải có quy tắc thu hồi rõ ràng.
4. Kiểm tra ràng buộc lưu giữ và quan hệ đối tượng tại thời điểm xóa thực tế; job không được tự động có đặc quyền rộng hơn yêu cầu đã được chấp nhận.
5. Ghi trạng thái `requested`, `running`, `completed`, `failed`, hỗ trợ retry an toàn và truy vết từng đối tượng theo phạm vi được phép.

Nếu DB được cập nhật thành công nhưng xóa file trong object storage thất bại, cần quy trình retry/reconciliation; không nên báo “đã xóa vĩnh viễn mọi nơi” khi các bản sao vẫn còn. Bản sao lưu và dữ liệu lưu giữ theo quy định có thể có vòng đời khác so với bản ghi chính.

## 8. Service principal và delete action

Các job tự động như `retention-cleaner` có thể cần quyền xóa dữ liệu đã hết hạn. Chúng phải có **service principal riêng**, được xác thực bằng workload identity, token hoặc chứng chỉ phù hợp, và chỉ được cấp **đúng action, resource scope và tenant** cần thiết.

Ví dụ grant có thể giới hạn `retention-cleaner` vào `document.purge` cho tài liệu đã soft delete quá 90 ngày tại tenant được đăng ký và không có legal hold. Con số 90 ngày chỉ là **giả định trong ví dụ**, không phải quy tắc áp dụng chung cho dữ liệu thực tế.

Nếu worker thay mặt người dùng thực hiện thao tác xóa, cần phân biệt:

- **Actor:** dịch vụ thực sự gửi request hoặc thi hành job.
- **Effective user principal:** người dùng mà dịch vụ đại diện, nếu có cơ chế ủy quyền hợp lệ.
- **Delegated scope:** các action và tài nguyên mà dịch vụ được phép thực hiện thay mặt người dùng.

Một dịch vụ có quyền kỹ thuật rộng không nên được dùng như “đường vòng” để người dùng không có quyền `document.delete` xóa dữ liệu. Hệ thống phải kiểm tra quyền của user, quyền của service và phạm vi ủy quyền theo chính sách; nếu chỉ dựa vào quyền cao của worker có thể tạo lỗ hổng **confused deputy**.

## 9. Audit và kiểm toán các quyết định xóa

Vì xóa có thể gây mất dữ liệu, audit cần giải thích **ai yêu cầu, ai thực thi, tài nguyên nào bị tác động và theo chính sách nào**. Một bản ghi tối thiểu nên có:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `timestamp`, `requestId` | Thời điểm, `req-991` | Xác định thời điểm và tương quan request |
| `actorPrincipalId` | `usr-12` hoặc `svc-retention` | Chủ thể thực sự thực hiện |
| `effectivePrincipalId` | `usr-12` nếu worker đại diện | Chủ thể được sử dụng để xét quyền khi khác actor |
| `tenantId`, `resourceType`, `resourceId` | `org-a`, `document`, `doc-814` | Phạm vi và đối tượng |
| `action` | `document.delete` | Phân biệt trash, restore, purge và cascade |
| `decision`, `reason` | `DENY`, `legal_hold` | Giải thích kết quả quyền |
| `policyVersion` | `policy-v15` | Truy vết phiên bản chính sách |
| `outcome` | `soft_deleted`, `queued`, `failed` | Phân biệt **được cấp quyền** với **xóa thành công** |

**Authorization `ALLOW` không đồng nghĩa thao tác đã hoàn tất.** Sau `ALLOW`, câu lệnh ghi vẫn có thể thất bại vì xung đột phiên bản, lỗi lưu trữ hoặc ràng buộc dữ liệu. Audit nên phân biệt kết quả quyết định quyền với kết quả thực thi. Không ghi access token, private key, mật khẩu hoặc nội dung tài liệu nhạy cảm vào log.

## 10. Lỗi bảo mật thường gặp

| Lỗi | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ kiểm tra đăng nhập | Mọi user đã xác thực có thể xóa tài nguyên | Kiểm tra `document.delete` trên đúng tài nguyên |
| Đồng nhất quyền `read`, `update` và `delete` | Quyền nhẹ biến thành quyền phá hủy | Ma trận permission riêng cho từng action |
| Tin `userId`, `tenantId` hoặc `isAdmin` trong body | Giả mạo quyền, xóa chéo tenant | Xác minh principal và membership từ phía server |
| BOLA/IDOR | Đổi ID trên URL để xóa tài liệu người khác | Kiểm tra owner/grant trên **mỗi object** |
| Chỉ kiểm tra object đầu tiên trong bulk delete | Xóa ngoài phạm vi quyền | Đánh giá từng đối tượng, chọn atomic/partial rõ ràng |
| Cho phép cascade mà không xét nút con | Xóa nhầm tài liệu nhạy cảm | Định nghĩa quyền subtree và kiểm tra ràng buộc con |
| Bỏ qua legal hold/retention | Hủy dữ liệu khi chưa đủ điều kiện | Kiểm tra ABAC và điều kiện khi ghi, không chỉ trước đó |
| TOCTOU giữa kiểm tra và DELETE | Xóa sau khi quyền/trạng thái thay đổi | Dùng ghi có điều kiện, transaction/locking phù hợp |
| Dùng service principal quản trị chung | Job bị lợi dụng để xóa dữ liệu diện rộng | Cấp least privilege theo workload, tenant, action |
| Chỉ ẩn nút “Delete” trên UI | API vẫn cho xóa trực tiếp | Kiểm tra quyền ở backend cho mọi đường truy cập |
| Không tách `trash` và `purge` | Người có quyền xóa mềm có thể hủy vĩnh viễn | Dùng permission và quy trình riêng |

Khi thiếu thuộc tính hoặc không xác minh được trạng thái cần thiết, áp dụng **fail closed**: từ chối thay vì suy đoán. Khi API cố ý dùng `404` để che giấu đối tượng, audit nội bộ vẫn cần phân biệt lý do từ chối khi phù hợp mà không rò rỉ dữ liệu cho caller.

## 11. Ma trận kiểm thử quyền xóa

Giả sử có hai tenant `org-a`, `org-b`; tài liệu `doc-814` thuộc `org-a`, do `usr-12` sở hữu; tài liệu `doc-915` thuộc `org-b`, do `usr-30` sở hữu. `usr-12` là `editor` tại `org-a` và `viewer` tại `org-b`. Chính sách TypeScript ở mục 5 được áp dụng.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `usr-12` xóa mềm `doc-814`, không legal hold, hết thời hạn lưu giữ | `ALLOW` nếu membership và phiên bản còn hợp lệ |
| `usr-12` xóa `doc-915` của tenant `org-b` | `DENY`: viewer không có quyền xóa, dù là thành viên tenant |
| `usr-12` dùng URL `org-a` nhưng resource thực thuộc `org-b` | `DENY`: tenant resource không khớp |
| Người chỉ có quyền `document.read` gọi DELETE | `DENY`: quyền đọc không cấp quyền xóa |
| Principal đổi `X-User-Id`, `role` trong request thành admin | Không tăng quyền; server dùng dữ liệu đã xác minh |
| Tài liệu bị đánh dấu `legalHold=true` | `DENY`, kể cả principal có role `tenant_admin` trong ví dụ |
| Thời hạn lưu giữ chưa hết | `DENY` theo chính sách ví dụ |
| `If-Match` dùng phiên bản cũ | Không thay đổi dữ liệu; trả phản hồi về precondition theo API |
| Bulk delete gồm một tài liệu ngoài quyền | Không xóa tài liệu ngoài quyền; tuân theo quy tắc atomic/partial đã định |
| Job xóa tài liệu đã bị thu hồi grant trước khi thực thi | Hành vi phải tuân theo chính sách thu hồi và ủy quyền job đã định nghĩa |
| Gửi lại DELETE sau khi tài liệu đã được xóa | Không gây thêm hành động xóa ngoài mong muốn; phản hồi theo API |
| Worker có `document.trash` thử `document.purge` | `DENY`: thiếu quyền hủy vĩnh viễn |

Ngoài API xóa trực tiếp, cần kiểm thử các đường xóa gián tiếp: xóa qua parent, tác vụ nền, đồng bộ dữ liệu, công cụ import/export, quản trị hàng loạt, khôi phục và hủy vĩnh viễn. Kiểm thử cả trường hợp **thu hồi quyền cùng lúc với request**, **đổi trạng thái legal hold trước khi ghi**, và **thay đổi tenant/quan hệ sở hữu** nếu nghiệp vụ cho phép.

## 12. Bài tập tình huống: xóa tài liệu trong SaaS

**Bối cảnh:** Hệ thống có tenant `north` và `south`. Mai (`usr-100`) là `editor` tại `north`, là `viewer` tại `south`. Tại `north`, Mai sở hữu `contract-1`; trưởng nhóm sở hữu `contract-2`. Tài liệu `contract-3` do Mai sở hữu nhưng đang có legal hold. Dịch vụ `cleanup-worker` được cấp quyền xóa vĩnh viễn những tài liệu đã ở thùng rác đủ thời hạn và thuộc job được phê duyệt.

Hãy phân tích các yêu cầu:

1. Mai gửi `DELETE /tenants/north/documents/contract-1`. Điều kiện nào cần thỏa để xóa mềm thành công?
2. Mai gửi `DELETE /tenants/north/documents/contract-2`. Việc là `editor` trong cùng tenant đã đủ quyền chưa?
3. Mai gửi `DELETE /tenants/north/documents/contract-3` kèm `{"force":true}`. Server có nên bỏ qua legal hold không?
4. Mai đổi đường dẫn sang tenant `south` rồi thử xóa tài liệu ở đó. Phải kiểm tra gì?
5. `cleanup-worker` nhận job gồm `contract-1`, một tài liệu chưa quá hạn lưu giữ và một tài liệu ở tenant khác. Có thể xóa cả ba vì job đã được xếp lịch không?
6. Nếu request xóa đã được cấp quyền nhưng object storage chưa xóa xong file đính kèm, hệ thống nên ghi nhận kết quả như thế nào?

**Gợi ý đáp án:**

1. Mai có danh tính được xác thực, membership `north` còn hoạt động, chính sách cho `editor` xóa tài liệu mình sở hữu, tài liệu không có legal hold, đã hết điều kiện lưu giữ, chưa bị xóa và phiên bản ghi phù hợp.
2. Chưa. Theo chính sách ví dụ, `editor` chỉ được xóa tài liệu do chính họ sở hữu; cần quyền riêng để xóa `contract-2`.
3. Không. `force` tự khai từ client không cấp quyền bỏ qua legal hold; chính sách phải từ chối hoặc yêu cầu một quy trình được kiểm soát riêng.
4. Xác minh membership thực tế của Mai ở `south`, role đang có, tenant thật của document và quyền cấp đối tượng; `viewer` không có quyền xóa theo chính sách.
5. Không. Worker phải kiểm tra grant, tenant, tập đối tượng được cấp trong job, thời hạn và trạng thái từng tài liệu; từ chối các tài liệu không đủ điều kiện.
6. Phân biệt `ALLOW` với việc hoàn tất xóa. Ghi trạng thái tiến trình có thể là `pending_cleanup` và retry có kiểm soát, chỉ xác nhận `completed` khi các bước theo hợp đồng API thực sự hoàn tất.

## Ghi nhớ

**Delete action là một quyền có hậu quả riêng, cần được định nghĩa và kiểm tra độc lập.** Một request xóa an toàn xác thực principal trước, sau đó đánh giá `action`, `resource` và `context` bằng dữ liệu đáng tin cậy ở server. RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant phải được thực thi ngay tại thao tác ghi; các quy tắc về retention, legal hold, cascade và bulk delete không được bị bỏ qua. Khi dữ liệu hoặc quyền thay đổi đồng thời, cần cơ chế nhất quán phù hợp; khi xóa chạy bất đồng bộ, cần theo dõi trạng thái và ghi audit phân biệt **quyết định cho phép** với **kết quả thực thi**.
