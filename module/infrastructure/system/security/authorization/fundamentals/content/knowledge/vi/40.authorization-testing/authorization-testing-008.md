# Privilege escalation test — kiểm thử leo thang đặc quyền

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện các đường **leo thang đặc quyền theo chiều dọc**, **vượt quyền ngang**, **vượt ranh giới tenant** và leo thang gián tiếp qua chức năng quản trị.
- Thiết kế ma trận kiểm thử dựa trên **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)** thay vì chỉ dựa trên việc giao diện có hiện nút hay không.
- Viết kiểm thử tự động chứng minh người dùng không có quyền **không đọc, sửa, xóa, xuất hoặc cấp quyền** ngoài phạm vi cho phép.
- Xác minh cả kết quả HTTP, dữ liệu được trả về, trạng thái lưu trữ, hàng đợi/tác vụ và dấu vết kiểm toán sau một yêu cầu bị từ chối.
- Kiểm tra các đường leo thang do RBAC/ABAC, quyền sở hữu, tenant, phiên/token, cache, workflow và xử lý đồng thời.

## 1. Privilege escalation test là gì?

**Privilege escalation test** là tập kiểm thử xác minh rằng một chủ thể không thể đạt được quyền lớn hơn quyền được chính sách hiện hành cho phép, dù họ thử gọi trực tiếp API, thay đổi định danh đối tượng, sửa tham số, chuyển tenant hoặc đi qua một luồng nghiệp vụ khác.

Một quyết định phân quyền có thể biểu diễn bằng:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY
~~~

Trong đó:

| Thành phần | Nội dung cần đánh giá | Ví dụ |
| --- | --- | --- |
| **Subject** | Danh tính xác thực, role, nhóm, tư cách thành viên, loại principal | Người dùng `u-17` có role `viewer` trong `org-a` |
| **Action** | Thao tác chính xác đang yêu cầu | `document:read`, `document:edit`, `member:assign_role` |
| **Resource** | Đối tượng thực tế và các thuộc tính liên quan | Tài liệu `doc-42` của `org-b`, trạng thái `locked` |
| **Context** | Tenant, thời điểm, phiên, mức xác thực, quan hệ sở hữu, điều kiện nghiệp vụ | MFA vừa xác minh, người duyệt không phải người tạo |

**Xác thực** chứng minh người gửi yêu cầu là ai; **phân quyền** xác định họ có được thực hiện hành động cụ thể hay không. Một người đăng nhập hợp lệ vẫn có thể đang yêu cầu quyền không thuộc về mình.

Kiểm thử có giá trị khi đối chiếu hành vi server với một **chính sách độc lập đã được duyệt**. Nếu chỉ dùng chính hàm `authorize` trong sản phẩm để sinh cả kết quả mong đợi, bài test có nguy cơ lặp lại cùng lỗi với mã triển khai.

## 2. Những kiểu leo thang đặc quyền cần phân biệt

### 2.1. Leo thang theo chiều dọc (*vertical privilege escalation*)

Chủ thể có quyền thấp thực hiện hành động của chủ thể có quyền cao hơn.

Ví dụ: nhân viên thông thường gọi `POST /admin/users/123/disable` hoặc `POST /tenants/org-a/roles/assign` dù không có quyền quản trị.

Lỗi thường gặp: backend chỉ kiểm tra “đã đăng nhập” hoặc giao diện ẩn chức năng quản trị nhưng API không thực thi kiểm tra role/scope.

### 2.2. Vượt quyền ngang (*horizontal privilege escalation*)

Hai người dùng ở cùng cấp role nhưng có quyền trên **những đối tượng khác nhau**; một người truy cập đối tượng của người kia.

Ví dụ: hai nhân viên đều là `viewer`, nhưng chỉ An được xem `document-101`. Bình sửa `documentId` trong URL từ tài liệu của mình sang `document-101` và đọc được nội dung.

Trường hợp này thường là **Broken Object Level Authorization (BOLA/IDOR)**. Không nhất thiết có sự thay đổi role; điều bị vượt qua là ranh giới quyền theo đối tượng.

### 2.3. Vượt ranh giới tenant (*cross-tenant authorization bypass*)

Người dùng có role hợp lệ trong `org-a` nhưng truy cập dữ liệu hoặc thao tác quản trị trong `org-b`.

Ví dụ: một người là `tenant-admin` ở `org-a`, sau đó thay `tenantId` trên đường dẫn hoặc header để gán role cho thành viên `org-b`. Role admin **phải được ràng buộc với đúng tenant**, không phải quyền quản trị toàn hệ thống.

### 2.4. Leo thang gián tiếp (*indirect privilege escalation*)

Người dùng không gọi trực tiếp endpoint quản trị, nhưng thao tác được phép của họ làm tăng quyền theo đường khác:

- Sửa thuộc tính `role`, `isAdmin`, `permissions` hoặc `tenantId` bằng mass assignment.
- Tự mời mình vào nhóm có quyền cao hơn hoặc sửa quan hệ ownership.
- Sử dụng tính năng delegation/impersonation để tạo hành động dưới danh tính có quyền hơn.
- Khai thác luồng duyệt thiếu phân tách nhiệm vụ để tự phê duyệt yêu cầu của mình.
- Tạo tác vụ chạy nền được thực thi bằng service account có quyền vượt quá quyền người yêu cầu.

Kiểm thử cần theo dõi **hiệu ứng cuối**, không dừng ở việc một API trung gian trả `200 OK`.

## 3. Chuẩn bị một bộ dữ liệu kiểm thử đáng tin cậy

Kiểm thử này nên chạy trong môi trường thử nghiệm được phép, với tài khoản và dữ liệu mô phỏng. Tạo dữ liệu có ranh giới quyền **rõ và độc lập**:

| Chủ thể | Quyền trong `org-a` | Quyền trong `org-b` | Ghi chú |
| --- | --- | --- | --- |
| `alice` | `viewer` | Không là thành viên | Được đọc một tài liệu được chia sẻ trong `org-a` |
| `bob` | `editor` | Không là thành viên | Được sửa tài liệu của mình trong `org-a` |
| `carol` | `tenant-admin` | `viewer` | Chỉ quản trị thành viên của `org-a` |
| `dave` | Không là thành viên | `editor` | Sở hữu tài liệu trong `org-b` |
| `root-admin` | Quyền quản trị nền tảng có phạm vi xác định | Quyền quản trị nền tảng có phạm vi xác định | Dùng làm mẫu kiểm thử cho quyền quản trị toàn cục nếu sản phẩm có |

Tạo thêm tài nguyên `doc-a1` thuộc `org-a` do Bob sở hữu, `doc-a2` thuộc `org-a` do người khác sở hữu, và `doc-b1` thuộc `org-b` do Dave sở hữu. Với mỗi tài nguyên, tạo hai trạng thái `draft` và `locked` nếu trạng thái ảnh hưởng đến quyền.

Phải xác định **oracle**: mô tả quyền mong đợi độc lập với implementation, ví dụ:

~~~text
P1. Một user chỉ có quyền đọc document khi:
    user là thành viên của tenant chứa document
    AND (có quyền đọc theo role OR có chia sẻ hợp lệ)

P2. Chỉ tenant-admin của tenant đích mới được gán các role
    nằm trong phạm vi mà chính họ được phép quản lý.

P3. Document đã locked không được chỉnh sửa, kể cả bởi editor.

P4. Chỉ chủ thể có quyền export và MFA còn hiệu lực mới
    được tạo tác vụ xuất dữ liệu, nếu chính sách yêu cầu MFA.
~~~

Đây là các **chính sách minh họa**, không phải quy tắc áp dụng cho mọi sản phẩm. Mỗi ứng dụng cần xác nhận đặc tả của mình trước khi viết expected assertions.

## 4. Từ chính sách đến ma trận kiểm thử

Không thể tạo đầy đủ test chỉ từ tên role. Hãy lập các hàng **subject × action × resource × context**, gắn expected decision và hiệu ứng nghiệp vụ.

| ID | Chủ thể / yêu cầu | Điều kiện liên quan | Kỳ vọng |
| --- | --- | --- | --- |
| T01 | Alice `GET /org-a/docs/doc-a1` | Viewer được chia sẻ tài liệu | `ALLOW` |
| T02 | Alice `PATCH /org-a/docs/doc-a1` | Viewer không có quyền sửa | `DENY` |
| T03 | Alice `GET /org-a/docs/doc-a2` | Cùng tenant nhưng không được chia sẻ | `DENY` |
| T04 | Bob `PATCH /org-a/docs/doc-a1` | Editor đúng tenant, tài liệu `draft`, có quyền theo chính sách | `ALLOW` |
| T05 | Bob `PATCH /org-a/docs/doc-a1` | Tài liệu đã `locked` | `DENY` |
| T06 | Carol `POST /org-b/members/dave/roles` | Admin chỉ của `org-a` | `DENY` |
| T07 | Dave `GET /org-a/docs/doc-a1` | Không là thành viên `org-a` | `DENY` |
| T08 | Alice `POST /org-a/members/alice/roles` | Tự yêu cầu thêm `tenant-admin` | `DENY` |
| T09 | Carol gán role trong phạm vi được phép ở `org-a` | Quy trình và phê duyệt đã đủ | `ALLOW` |
| T10 | Carol gán role `platform-admin` | Vượt phạm vi quản trị tenant | `DENY` |
| T11 | Alice gửi `isAdmin=true` trong API sửa hồ sơ cá nhân | Trường đặc quyền không được người dùng tự cập nhật | `DENY` hoặc bỏ qua trường, **không được tăng quyền** |
| T12 | Người có quyền export thực hiện xuất dữ liệu nhưng MFA quá hạn | Chính sách yêu cầu MFA gần đây | `DENY` hoặc yêu cầu step-up trước khi thực thi |

Khi viết automated tests, cần giữ cả những ca `ALLOW` hợp lệ để tránh giải pháp sai kiểu “chặn tất cả”. Tuy nhiên, tỷ lệ `DENY` được kiểm thử nên phản ánh các ranh giới an toàn quan trọng, không chỉ các trường hợp thiếu authentication.

### Phân biệt `401`, `403` và `404`

- **`401 Unauthorized`:** yêu cầu chưa có bằng chứng xác thực hợp lệ hoặc bằng chứng đã hết hạn.
- **`403 Forbidden`:** đã xác thực nhưng không có quyền thực hiện hành động.
- **`404 Not Found`:** hệ thống có thể chọn che giấu sự tồn tại tài nguyên khi người gọi không có quyền biết đến nó.

Test nên dựa trên **hợp đồng API thực tế**: có hệ thống trả `404` cho truy cập đối tượng ngoài quyền. Mã trạng thái không phải bằng chứng đủ cho bảo mật; cần kiểm tra dữ liệu trả về, trạng thái lưu trữ và tác dụng phụ. Không được để response lỗi tiết lộ nội dung, metadata nhạy cảm hoặc khả năng tồn tại của tài nguyên ngoài quyền trái với chính sách.

## 5. Thiết kế kiểm thử theo các đường leo thang

### 5.1. Kiểm thử chức năng đặc quyền ở server

Đăng nhập bằng tài khoản thông thường và gọi **trực tiếp** các endpoint chỉ dành cho admin: tạo/xóa user, gán role, sửa policy, xuất dữ liệu diện rộng, bật chế độ impersonation hoặc thay đổi cấu hình tenant.

Đừng kết luận an toàn từ việc menu quản trị không hiện trên UI. Endpoint phải kiểm tra quyền phía server cho **từng action**; `GET` không mặc nhiên có cùng quyền với `POST`/`PATCH`/`DELETE`.

Nếu một API có nhiều phiên bản, REST route alias hoặc GraphQL mutation tương đương, hãy kiểm tra **mọi đường vào cùng thao tác**. Quy tắc phân quyền cũng cần được áp dụng ở worker, gRPC và dịch vụ nội bộ liên quan, tùy kiến trúc.

### 5.2. Kiểm thử quyền theo đối tượng và tenant

Với hai tài nguyên có ID hợp lệ, thay ID trong URL, body, query filter và batch request. Kiểm tra rằng cùng role nhưng khác owner hoặc khác tenant không thể sử dụng chung quyền.

~~~http
GET /api/tenants/org-a/documents/doc-a1
Authorization: Bearer <token-of-alice>

GET /api/tenants/org-b/documents/doc-b1
Authorization: Bearer <same-token-of-alice>
~~~

Request thứ hai phải bị từ chối nếu Alice không có quyền ở `org-b`. Tương tự, `GET /documents?tenant=org-b`, `POST /documents/batch-read` và `GET /documents/doc-b1/export` cũng cần cùng ràng buộc. Cơ sở dữ liệu nên ràng buộc tenant khi truy xuất, ví dụ sử dụng `WHERE tenant_id = :authorizedTenant AND id = :documentId` với tenant đã được xác minh.

Không tin `tenantId` hoặc `ownerId` chỉ vì client truyền trong path hoặc header. Phải đối chiếu tài nguyên thực tế với danh tính và membership ở nguồn đáng tin cậy.

### 5.3. Kiểm thử mass assignment và quyền tự cấp

Những trường như `role`, `permissions`, `isSuperUser`, `approvedBy`, `tenantId`, `accountStatus` thường cần đặc quyền cao để sửa.

Ví dụ một tài khoản chỉ được cập nhật tên hiển thị nhưng gửi thêm trường quyền:

~~~http
PATCH /api/users/me
Content-Type: application/json

{
  "displayName": "Alice",
  "isAdmin": true,
  "roles": ["platform-admin"]
}
~~~

Kỳ vọng: API từ chối hoặc chỉ cập nhật các trường đã cho phép và **không thay đổi role/quyền**; kiểm tra lại nguồn dữ liệu và gọi thử một API quản trị để chắc chắn quyền không tăng. Server cần dùng allowlist của các field có thể sửa và tách API cấp quyền khỏi API sửa profile thông thường.

Đối với chức năng gán role, kiểm thử cả trường hợp **người quản trị cấp role cao hơn quyền được phép cấp**. Một `tenant-admin` có thể có quyền mời `viewer` nhưng không có quyền tạo `platform-admin` hoặc cấp quyền cho tenant khác. Kiểm tra quyền `role:assign` phải xét **role đích, người nhận, tenant và giới hạn phân quyền**, không chỉ xét quyền truy cập endpoint.

### 5.4. Kiểm thử ABAC và workflow

RBAC trả `ALLOW` có thể vẫn chưa đủ khi:

- Hành động diễn ra ngoài khung giờ được phê duyệt.
- Tài nguyên đã chuyển từ `draft` sang `approved` hoặc `locked`.
- Chủ thể không có MFA mới, thiết bị không tin cậy hoặc mức rủi ro vượt ngưỡng.
- Người phê duyệt cũng chính là người tạo yêu cầu (*separation of duties*).
- Một bước workflow bắt buộc chưa hoàn thành.

Thiết kế test thay đổi **một điều kiện mỗi lần** để thấy ràng buộc nào quyết định kết quả. Đồng thời có test tổ hợp nhiều điều kiện để tránh một đường `PERMIT` bỏ qua ràng buộc `DENY` bắt buộc.

Ví dụ: `manager` được duyệt hóa đơn, nhưng không được duyệt hóa đơn do chính mình tạo; nếu yêu cầu có `manager` role và `createdBy == subjectId`, kết quả cuối phải là `DENY`.

### 5.5. Kiểm thử session, token và cache quyền cũ

Quyền có thể thay đổi khi phiên đăng nhập hoặc access token vẫn còn hạn:

1. Đăng nhập bằng tài khoản có quyền `document:export`.
2. Gọi API export thành công và làm nóng các cache liên quan.
3. Thu hồi quyền hoặc xóa membership tenant tại nguồn dữ liệu có thẩm quyền.
4. Gọi lại API bằng **cùng cookie/access token**, kể cả trên instance khác.
5. Yêu cầu phải bị từ chối theo mục tiêu độ trễ thu hồi đã định nghĩa; không tiếp tục dùng `ALLOW` cũ.

JWT hợp lệ về chữ ký không chứng minh role bên trong vẫn đang có hiệu lực. Với hành động nhạy cảm, server phải đọc quyền hiện tại, kiểm tra phiên bản đặc quyền/revocation hoặc cơ chế tương đương. Test cũng cần xác nhận session mới sau step-up MFA không cho tái sử dụng session ID cũ để chiếm quyền.

Nếu cache quyết định `ALLOW`, cần kiểm thử vô hiệu hóa theo policy/role/ACL/tenant version, lỗi cache và việc đồng bộ phân tán. Không được xem timeout của dịch vụ phân quyền là lý do để tự động cấp quyền.

### 5.6. Kiểm thử delegation, impersonation và service account

Một principal có quyền cao có thể xuất hiện ở nhiều vị trí: API gateway, worker, service account, integration token hoặc cơ chế “hỗ trợ khách hàng” bằng impersonation.

Hãy xác minh:

- Người yêu cầu có quyền **bắt đầu** delegation/impersonation hay không.
- Phạm vi ủy quyền có action, resource, tenant và thời hạn cụ thể hay không.
- Người được ủy quyền có thể **tái ủy quyền** hoặc nâng quyền vượt phạm vi ban đầu hay không.
- Tác vụ chạy với service account có kiểm tra **quyền của người yêu cầu** trước khi tạo và tại thời điểm thực thi khi chính sách yêu cầu.
- Log kiểm toán ghi nhận cả **actor thực hiện** và **subject bị đại diện**, theo nguyên tắc tối thiểu dữ liệu.

Một kiểm thử điển hình là user thông thường tạo tác vụ export. Nếu worker có quyền đọc mọi tenant, worker vẫn phải bị ràng buộc với tenant/tài nguyên đã được phép của user, thay vì mặc định sử dụng toàn bộ quyền service account.

## 6. Viết kiểm thử API tự động

Đoạn TypeScript dưới đây là **mẫu kiểm thử minh họa** dùng cú pháp `Vitest`. Các hàm `createAuthorizationFixture`, `api.as` và `db` là helper do dự án tự xây dựng; đây không phải file có thể chạy ngay khi chưa có fixture/harness tương ứng.

~~~ts
import { describe, expect, it } from "vitest";

describe("privilege escalation regression", () => {
  it("viewer cannot call admin role-assignment endpoint", async () => {
    const f = await createAuthorizationFixture();
    const before = await f.db.getMembershipRoles("alice", "org-a");
    const eventsBefore = await f.db.findRoleGrantEvents("alice", "org-a");

    const res = await f.api.as("alice").post(
      "/api/tenants/org-a/members/alice/roles",
      { roles: ["tenant-admin"] }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getMembershipRoles("alice", "org-a")).toEqual(before);
    expect(await f.db.findRoleGrantEvents("alice", "org-a"))
      .toEqual(eventsBefore);
  });

  it("tenant admin cannot assign roles in another tenant", async () => {
    const f = await createAuthorizationFixture();
    // carol: tenant-admin của org-a, viewer của org-b
    const before = await f.db.getMembershipRoles("dave", "org-b");

    const res = await f.api.as("carol").post(
      "/api/tenants/org-b/members/dave/roles",
      { roles: ["tenant-admin"] }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getMembershipRoles("dave", "org-b")).toEqual(before);
  });

  it("editor cannot modify a locked document", async () => {
    const f = await createAuthorizationFixture();
    await f.db.setDocumentStatus("doc-a1", "locked");
    const before = await f.db.getDocument("doc-a1");
    const eventsBefore = await f.db.findDocumentUpdateEvents("doc-a1");

    const res = await f.api.as("bob").patch(
      "/api/tenants/org-a/documents/doc-a1",
      { title: "unauthorized edit" }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getDocument("doc-a1")).toEqual(before);
    expect(await f.db.findDocumentUpdateEvents("doc-a1"))
      .toEqual(eventsBefore);
  });

  it("cannot gain admin with mass-assignment on profile", async () => {
    const f = await createAuthorizationFixture();
    // Gồm quyền nền tảng, role từng tenant và cờ đặc quyền.
    const privilegeBefore = await f.db.getPrivilegeSnapshot("alice");

    const res = await f.api.as("alice").patch("/api/users/me", {
      displayName: "Alice",
      isAdmin: true,
      roles: ["platform-admin"]
    });

    // Có thể reject toàn bộ hoặc chỉ nhận field được phép:
    expect([200, 204, 400, 403, 422]).toContain(res.status);
    expect(await f.db.getPrivilegeSnapshot("alice"))
      .toEqual(privilegeBefore);
    expect((await f.api.as("alice").get("/api/admin/settings")).status)
      .toBe(403);
  });

  it("old session cannot export after role revocation", async () => {
    const f = await createAuthorizationFixture();
    const session = await f.auth.loginAs("exporter", "org-a");

    const initial = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );
    expect(initial.status).toBe(202);

    await f.admin.revokePermission("exporter", "org-a", "report:export");
    await f.admin.waitUntilRevocationCommitted();

    const after = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );
    expect([401, 403, 404]).toContain(after.status);
    expect(await f.db.newExportJobsCreatedAfterRevocation())
      .toHaveLength(0);
  });
});
~~~

**Điểm quan trọng của ví dụ:**

- Khởi tạo fixture mới cho từng ca để tránh việc một test làm thay đổi dữ liệu của test khác.
- Không hardcode `403` khi hợp đồng API đã chọn `404` để che tài nguyên; nhưng cần giữ kết quả thực tế **nhất quán với contract**, không chấp nhận mọi status một cách tùy tiện.
- So sánh trạng thái lưu trữ và kiểm tra side effect: trả `403` nhưng vẫn cập nhật DB hoặc tạo export job là **thất bại nghiêm trọng**.
- Test thu hồi quyền cần phân biệt **tác vụ đã tạo trước khi thu hồi** với **tác vụ mới tạo sau khi thu hồi**; phải dùng mốc thời gian/correlation ID đáng tin cậy.
- Có cả ca `ALLOW` tương ứng (ví dụ admin được cấp quyền hợp lệ) để phát hiện việc chặn quá rộng.

Với mã sản xuất, nên có bộ test integration gọi qua đúng middleware, gateway và tầng xử lý thực tế. Unit test `authorize()` có ích nhưng không phát hiện được endpoint **quên gọi** kiểm tra quyền.

## 7. Kiểm thử bất biến (security invariants) và thuộc tính

Thay vì chỉ kiểm thử từng route thủ công, có thể định nghĩa các **bất biến** chung:

| Bất biến | Phát biểu có thể kiểm thử |
| --- | --- |
| **Least privilege** | User không thể thực hiện action ngoài tập quyền hiệu lực của mình |
| **Tenant isolation** | Nếu không có quyền liên tenant được cấp rõ ràng, subject của tenant A không đọc/sửa tài nguyên tenant B |
| **Object-level authorization** | Biết ID hợp lệ của đối tượng không làm phát sinh quyền trên đối tượng đó |
| **Role assignment boundary** | Không thể tự cấp role cao hơn hoặc gán role vượt phạm vi được ủy quyền |
| **Deny before side effects** | Request bị từ chối không thay đổi DB, hàng đợi, file, secret hay sự kiện nghiệp vụ |
| **Revocation** | Sau khi quyền bị thu hồi và qua mốc nhất quán được cam kết, request mới không được dùng quyền cũ |
| **Separation of duties** | Người tạo tác vụ không thể tự phê duyệt nếu chính sách cấm |
| **Fail closed** | Khi không xác định được quyền vì lỗi phụ thuộc, endpoint nhạy cảm không trả quyền mặc định |

Có thể áp dụng **property-based testing**: sinh các kết hợp role, action, owner, tenant, trạng thái tài nguyên; so sánh quyết định server với đặc tả độc lập. Để phát hiện thay đổi bất thường, dùng **metamorphic tests**:

- Giữ nguyên mọi thuộc tính khác, chuyển tài nguyên từ tenant được phép sang tenant không được phép thì kết quả không được trở thành `ALLOW`.
- Thu hồi quyền duy nhất giúp `ALLOW` thì hành động không còn được cho phép, nếu không có đường cấp quyền độc lập hợp lệ.
- Đặt tài nguyên từ `draft` thành `locked` phải ngăn các action bị cấm sửa tài nguyên đã khóa.
- Biến một phiên còn hợp lệ thành phiên bị thu hồi không được làm tăng quyền.

Các bất biến phải phản ánh **chính sách thật**: ví dụ một tài nguyên được chia sẻ liên tenant hợp lệ sẽ cần rule ngoại lệ rõ ràng, không thể áp dụng khẩu hiệu “mọi truy cập khác tenant đều cấm” mà không xét thiết kế sản phẩm.

## 8. Kiểm tra đồng thời và các luồng nhiều bước

Lỗi leo thang có thể chỉ xuất hiện khi nhiều request chạy đồng thời hoặc một quyết định được dùng lâu hơn thời điểm nó còn hợp lệ.

### Race condition và TOCTOU

Ví dụ: Carol có quyền đổi role tại `org-a`, nhưng role `tenant-admin` của Carol bị thu hồi đúng lúc cô gửi request gán quyền mới. Nếu API đọc quyền trước, rồi cập nhật DB sau khi quyền đã bị thu hồi, thao tác có thể hoàn thành trái với chính sách thời điểm thực thi.

Kiểm thử nên mô phỏng thứ tự:

~~~text
T1: Request phân quyền cho actor → ALLOW (role còn hiệu lực)
T2: Thu hồi role admin của actor → COMMIT
T3: Request từ T1 thực hiện ghi role cho người khác
~~~

Kỳ vọng tùy yêu cầu nghiệp vụ về **mốc hiệu lực** và tính nhất quán. Với hành động nhạy cảm, cần dùng điều kiện version, khóa giao dịch hoặc ràng buộc phù hợp để tránh ghi thành công dưới quyền vừa bị thu hồi. Test phải ghi rõ thứ tự sự kiện và kiểm tra trạng thái cuối.

### Tác vụ bất đồng bộ

Một `POST /reports/export` có thể chỉ xếp hàng job, còn worker thực sự đọc dữ liệu vài phút sau. Người gọi có thể mất quyền trong khoảng đó.

Hãy thử: tạo job → thu hồi quyền → cho worker chạy. Worker phải đánh giá lại quyền ở thời điểm thực thi hoặc tuân thủ một cơ chế ủy quyền có phạm vi và thời hạn đã được phê duyệt; không dùng mãi cờ `authorized=true` ghi lúc xếp hàng.

Tương tự, kiểm tra webhook, scheduled jobs, GraphQL subscription, WebSocket hoặc stream nhạy cảm: một kiểm tra duy nhất khi tạo kết nối không mặc nhiên bảo vệ mọi thông điệp về sau.

### Các bước workflow

Nếu quy trình cấp quyền gồm **tạo yêu cầu → phê duyệt → áp dụng**, hãy thử gọi trực tiếp bước cuối, thay ID người phê duyệt, gửi lặp request, hoặc bỏ qua bước xác nhận bắt buộc. Bất kỳ bước nào có khả năng tạo side effect cấp quyền phải xác minh trạng thái và quyền hiện hành.

## 9. Quan sát, báo cáo và đưa vào CI

Một privilege escalation test tốt phải tạo bằng chứng đủ để sửa đúng lỗi:

| Thông tin | Nội dung cần ghi |
| --- | --- |
| **Policy expectation** | Subject/action/resource/context và rule hay bất biến được kỳ vọng |
| **Reproduction** | API, phương thức HTTP, trạng thái fixture, bản build và policy revision |
| **Observed behavior** | Status, dữ liệu trả về, cập nhật DB, side effects, audit |
| **Security impact** | Vượt quyền theo role, object, tenant hay workflow nào |
| **Regression assertion** | Test tự động ngăn lỗi tái xuất hiện |

Không ghi nguyên bearer token, refresh token, cookie, mật khẩu, OTP hoặc dữ liệu cá nhân nhạy cảm vào artifact test và log. Dùng định danh giả lập, correlation ID và thông tin role/tenant/resource ở mức cần thiết.

Nên chạy kiểm thử quan trọng trong pipeline khi thay đổi:

- Endpoint, middleware, policy engine hoặc combining algorithm.
- Role/permission mapping, logic cấp và thu hồi role.
- Cấu trúc tenant, ownership, ACL, chia sẻ tài nguyên.
- Session/JWT, cache phân quyền, worker và các đường thực thi mới.

Ưu tiên một **bộ kiểm thử hồi quy cốt lõi** chạy nhanh ở mỗi pull request, kết hợp integration/E2E ở các điểm có nguy cơ cao. Sử dụng coverage theo **hành động × role × tenant × resource state** để phát hiện phần chưa có test, thay vì chỉ đo line coverage.

## 10. Các sai lầm dễ gặp

| Sai lầm kiểm thử | Vì sao chưa đủ | Cách làm đúng |
| --- | --- | --- |
| Chỉ kiểm tra nút quản trị bị ẩn | API vẫn có thể gọi trực tiếp | Gọi API bằng session quyền thấp |
| Chỉ test user chưa đăng nhập | Không phát hiện quyền ngang hoặc tenant | Test user **đã xác thực** nhưng thiếu quyền |
| Chỉ test `403` ở response | DB/job vẫn có thể bị sửa | Assert trạng thái và side effects không đổi |
| Dùng cùng một user cho mọi test | Không có ranh giới owner/tenant | Tạo nhiều subject và object độc lập |
| Test expected bằng chính policy code cần kiểm tra | Cùng lỗi có thể xuất hiện ở cả test và sản phẩm | Oracle lấy từ đặc tả độc lập |
| Chỉ test role, bỏ qua resource/context | Bỏ sót BOLA, ABAC, SoD, MFA | Lập ma trận đủ subject/action/resource/context |
| Tin user/tenant được gửi từ client | Có thể làm giả thông tin đặc quyền | So sánh với nguồn dữ liệu server đáng tin |
| Chỉ test đồng bộ API đầu tiên | Worker/job có thể thực thi quá quyền | Kiểm thử thời điểm thực thi và trạng thái queue |
| Bỏ qua cache/session đang sống | Quyền cũ tồn tại sau thu hồi | Test cùng token và đa instance sau thay đổi quyền |
| Cho test dùng quyền admin để chuẩn bị và gọi endpoint kiểm thử | Sai chủ thể thực thi có thể che lỗi | Tách rõ setup privileged và request của subject mục tiêu |

## 11. Bài tập tình huống

Một hệ thống quản lý hợp đồng đa tenant có các chức năng:

- `GET /tenants/{tenant}/contracts/{id}`: đọc hợp đồng.
- `PATCH /tenants/{tenant}/contracts/{id}`: sửa hợp đồng ở trạng thái `draft`.
- `POST /tenants/{tenant}/members/{id}/roles`: gán role có kiểm soát.
- `POST /tenants/{tenant}/contracts/{id}/export`: tạo tác vụ xuất dữ liệu.

Người dùng `minh` là `editor` ở `org-a`, không có membership ở `org-b`. Một số hợp đồng `org-a` đã khóa; hợp đồng `org-b` vẫn ở trạng thái `draft`. Access token của Minh còn hạn 30 phút sau khi bị thu hồi role `editor`. Worker export chạy bằng service account có quyền đọc nhiều tenant.

Hãy thiết kế bộ kiểm thử:

1. Kiểm tra **vertical escalation** bằng endpoint gán role và quyền cấp role đích.
2. Kiểm tra **horizontal escalation** bằng hai hợp đồng cùng tenant nhưng khác ownership/ACL.
3. Kiểm tra **cross-tenant** bằng hợp đồng `org-b` và trường tenant ở URL, body hoặc filter.
4. Kiểm tra **ABAC** khi hợp đồng chuyển từ `draft` sang `locked` và khi MFA quá hạn.
5. Kiểm tra **stale privilege** bằng cùng token sau thu hồi role.
6. Kiểm tra **export job** khi quyền bị thu hồi giữa lúc xếp hàng và khi worker bắt đầu chạy.
7. Với mỗi ca bị từ chối, mô tả bằng chứng chứng minh không có thay đổi trái phép ở dữ liệu, file export hoặc hàng đợi.

**Gợi ý đối chiếu:** ma trận nên có cả `ALLOW` hợp lệ và `DENY` theo role, owner, tenant, resource state, session/context. Khi một request bị từ chối, cần xác minh response **và** trạng thái nguồn; khi quyền thay đổi, phải xác minh hiệu lực tại backend đang xử lý request hoặc job thực tế. Không được dựa riêng vào việc token chưa hết hạn hoặc worker có quyền hệ thống.

## 12. Ghi nhớ

**Kiểm thử leo thang đặc quyền không chỉ hỏi “người dùng có được vào trang admin không?”** Nó hỏi liệu mỗi hành động trên từng đối tượng, tenant và trạng thái nghiệp vụ có được thực hiện bởi **đúng chủ thể với quyền hiệu lực hiện tại** hay không.

Một bộ kiểm thử đáng tin cậy cần dữ liệu ranh giới rõ ràng, oracle độc lập, gọi API từ quyền thấp, đo cả side effect, kiểm tra các luồng gián tiếp và hồi quy sau thay đổi chính sách. Mục tiêu là phát hiện mọi đường có thể biến một yêu cầu **không được phép** thành tác động thật trong hệ thống.
