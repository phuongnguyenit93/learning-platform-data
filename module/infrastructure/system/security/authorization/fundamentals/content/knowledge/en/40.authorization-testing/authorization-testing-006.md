# Tenant isolation test — Kiểm thử cách ly dữ liệu và quyền giữa các tenant

> **Chương:** Authorization testing  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nắm nền tảng phân quyền theo **chủ thể, hành động, tài nguyên và ngữ cảnh**, phân biệt xác thực với cấp quyền; thực hành RBAC/ABAC, phân quyền cấp đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Trong ứng dụng SaaS phục vụ nhiều tổ chức, **tenant isolation** bảo đảm dữ liệu và hành động của tenant này không bị truy cập bởi tenant khác nếu không có một ủy quyền chia sẻ được thiết kế rõ ràng. Một user đã đăng nhập, thậm chí là quản trị viên của tenant A, không mặc nhiên có quyền trên tenant B.

**Tenant isolation test** là kiểm thử có hệ thống ranh giới đó ở API, database, cache, công việc chạy nền, tìm kiếm và lưu trữ tệp. Lỗi thường xảy ra khi người gọi có **token hợp lệ** nhưng thay ID hoặc tham số để đọc, sửa, xóa hoặc xuất đối tượng thuộc tenant khác. Đây là một dạng **Broken Object Level Authorization (BOLA/IDOR)** hoặc lỗi phân vùng dữ liệu.

Ví dụ: An thuộc tenant `acme`, Bình thuộc tenant `beta`. An được phép đọc order `o_acme`. Nếu An thay URL thành ID order `o_beta` rồi API vẫn trả nội dung, hệ thống bị lỗi cách ly tenant, cho dù An đã xác thực thành công và có scope `orders:read`.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn đạt các bất biến cách ly tenant bằng mô hình subject–action–resource–context.
2. Xây dựng fixture nhiều tenant để tạo test dương và test âm có ý nghĩa.
3. Kiểm thử truy cập chéo tenant cho hành động đọc, danh sách, tạo, sửa, xóa, tìm kiếm, export, download và quản trị.
4. Phát hiện đường rò rỉ gián tiếp qua SQL JOIN, nested resource, aggregate, pagination, cache, queue và object storage.
5. Xử lý user thuộc nhiều tenant, chính sách chia sẻ có kiểm soát và quyền bị thu hồi khi token còn hạn.
6. Đánh giá không chỉ mã HTTP mà cả dữ liệu trả về, trạng thái database, side effect và audit.

## 2. Bất biến cách ly tenant

Một quyết định phân quyền có thể mô tả:

```text
subject = user_42, member của tenant acme
action = orders:read
resource = o_beta, thuộc tenant beta
context = activeTenant acme, policy v7
decision = DENY
```

Quyết định `allow` cần đồng thời thỏa:

- Token/phiên và danh tính của subject được xác minh.
- Subject là thành viên có quyền trong tenant hiệu lực.
- Scope và quyền RBAC/ABAC cho phép action được yêu cầu.
- Resource thuộc phạm vi tenant được cấp hoặc có ngoại lệ chia sẻ hợp lệ.
- ACL/ownership và quyền trên từng đối tượng được thỏa.
- Những điều kiện ngữ cảnh như trạng thái tài khoản, MFA hoặc mục đích truy cập được thỏa.
- Không có deny rule bắt buộc hoặc lỗi không xác định quyền.

Không được giả định rằng `role=admin` hoặc `scope=orders:read` tự cho phép truy cập mọi tenant.

| Bất biến | Điều test phải chứng minh |
|---|---|
| Đọc dữ liệu | User A không nhận body hoặc metadata riêng của B |
| Ghi dữ liệu | User A không tạo, sửa, xóa hay liên kết dữ liệu trong B |
| Danh sách/tìm kiếm | Hit, tổng số, facet, snippet và cursor của A không rò rỉ B |
| Quyền quản trị | Admin A không quản lý thành viên, vai trò, cấu hình hay audit của B |
| Dữ liệu phát sinh | Export, report, cache, event, job và tệp tải bảo toàn phạm vi tenant |
| Quyền đa tenant | User thuộc cả A và B không dùng vai trò B để thao tác trong A |
| Thu hồi | Membership hoặc grant bị thu hồi có hiệu lực theo thời hạn cam kết |
| Từ chối an toàn | Thiếu thông tin tenant/ACL hoặc lỗi nguồn quyền không biến thành allow |

**Ngoại lệ chia sẻ:** một số sản phẩm có thể chia sẻ đúng một report giữa A và B. Test cần mô hình hóa rõ grant đối với subject, action, resource, tenant nhận, thời hạn và quyền thu hồi. Một grant cho `report_1` không được mở rộng thành quyền đọc mọi report của tenant nguồn.

## 3. Test xác thực và test phân quyền khác nhau

Một request không có token có thể nhận `401 Unauthorized`, nhưng kết quả đó **không chứng minh** API chặn được người có token hợp lệ của tenant khác. Tương tự, token A thiếu scope `orders:update` bị từ chối khi sửa order B cũng chưa chứng minh tenant isolation: API có thể chỉ kiểm tra scope.

Để test `PATCH` chéo tenant có ý nghĩa, hãy bảo đảm:

1. User A được xác thực bằng token hợp lệ, đúng issuer/audience.
2. User A có quyền `orders:update` trên một order thuộc A.
3. Request body hợp lệ và endpoint hoạt động.
4. Cùng user/token thử sửa một order có ID hợp lệ thuộc B.
5. Order B không đổi, không có job/event ngoài quyền và response không lộ nội dung B.

Dùng **positive control** để chống kết luận sai:

```text
A cập nhật order A => thành công
A cập nhật order B => từ chối
B cập nhật order B => thành công
```

Trên resource không được phép, `403 Forbidden` và `404 Not Found` đều có thể là phản hồi hợp lệ tùy hợp đồng API. `404` giúp tránh tiết lộ sự tồn tại của đối tượng; test nên chấp nhận chính sách đã quy định, nhưng phải bảo đảm không có dữ liệu hoặc side effect bị rò rỉ.

## 4. Chuẩn bị fixture nhiều tenant

Giả định mô hình:

```text
Tenant
  ├── Membership(userId, tenantId, role, active)
  ├── Project(id, tenantId, ownerId)
  │    └── Order(id, tenantId, projectId, amount, status)
  ├── Report(id, tenantId, classification)
  └── ExportJob(id, tenantId, requesterId, status, objectKey)
```

Dữ liệu test nên dễ phân biệt và lặp lại:

| Fixture | Tenant A: `acme` | Tenant B: `beta` |
|---|---|---|
| Tenant ID | `t_acme` | `t_beta` |
| Quản trị viên | `admin_acme` | `admin_beta` |
| Analyst | `analyst_acme` | `analyst_beta` |
| Project | `p_acme` | `p_beta` |
| Order | `o_acme`, amount = 100 | `o_beta`, amount = 900 |
| Marker riêng | `ACME_ONLY` | `BETA_ONLY` |
| Export job | `exp_acme` | `exp_beta` |

Bổ sung:

- `viewer_acme` không có quyền sửa và `inactive_acme` đã mất membership.
- Một user thuộc cả A và B, có role `viewer` ở A nhưng `admin` ở B.
- Hai resource có **local ID giống nhau** nếu schema hỗ trợ; ví dụ cùng `invoice_number=101`.
- Một tài nguyên thuộc A nhưng không cho analyst A xem theo ACL, để tách lỗi object authorization khỏi lỗi tenant isolation.
- Resource có ID dạng UUID hợp lệ thuộc B; ID khó đoán không thay thế kiểm tra quyền.
- Một grant chia sẻ xuyên tenant có thời hạn, nếu tính năng đó tồn tại.

Dùng database, cache và object storage **riêng cho kiểm thử**. Mỗi test tạo fixture hoặc reset trạng thái; không phụ thuộc thứ tự chạy hoặc dữ liệu thật. Với test cache, chủ động giữ trạng thái chỉ trong những ca cần mô phỏng cache hit.

## 5. Ma trận tenant isolation test

| Đường truy cập | Hành động thử từ A | Kỳ vọng |
|---|---|---|
| Get by ID | `GET /orders/o_beta` | `403/404`, không có marker B |
| List | `GET /orders` khi B có nhiều dữ liệu | Chỉ trả A; total cũng thuộc A |
| Search | Tìm từ khóa chỉ xuất hiện trong B | Không có hit, snippet, facet hay count của B |
| Nested path | `GET /projects/p_acme/orders/o_beta` | Không thể ghép parent A với child B |
| Create | `POST /orders` với body `tenantId=t_beta` | Không tạo order trong B |
| Update | `PATCH /orders/o_beta` | Bị từ chối, row B không đổi |
| Delete | `DELETE /orders/o_beta` | Bị từ chối, row B còn nguyên |
| Batch | Gửi danh sách gồm `o_acme`, `o_beta` | Không xử lý bất kỳ item B trái quyền |
| Role assignment | Admin A sửa role thành viên B | Bị từ chối, membership B không đổi |
| Export | Analyst A gửi report hoặc filter tenant B | Không tạo file chứa dữ liệu B |
| Download | A dùng `exportId` của B | Không tải tệp/nhận signed URL B |
| Aggregate | A gọi tổng doanh thu khi B có amount lớn | Count, sum chỉ tính A |
| Pagination | A dùng cursor sinh bởi truy vấn tenant B | Không có dữ liệu B |
| Cache | B làm nóng key rồi A gọi cùng local ID | Không nhận cache B |
| Background job | Job A tham chiếu resource B | Worker từ chối hoặc giới hạn scope hợp lệ |
| Realtime | A subscribe channel B | Không nhận message B |
| Webhook | A sửa endpoint/secret webhook B | Không thay đổi cấu hình B |
| Revoke | Membership A bị thu hồi khi JWT còn hạn | Không tiếp tục truy cập trái chính sách |
| Multi-tenant | User chuyển giữa A/B | Không trộn vai trò, dữ liệu hoặc cache của hai tenant |

Kiểm thử nên bao phủ **truy cập ngang** (A cố xem dữ liệu B) và **truy cập dọc** (admin A cố sử dụng đặc quyền của mình trên B). Với mỗi endpoint, có ít nhất một test dương cùng tenant để chứng minh đường API hoạt động.

## 6. Ví dụ integration test bằng TypeScript

Ví dụ sau minh họa hình thức Jest + HTTP client kiểu Supertest; các hàm fixture là **giao diện giả định**, cần hiện thực theo ứng dụng. Mục tiêu là chỉ ra các assertion quan trọng, không tuyên bố code này chạy độc lập.

```ts
type Fixture = {
  tenantA: string;
  tenantB: string;
  analystA: string;
  adminA: string;
  orderA: string;
  orderB: string;
  analystTokenA: string;
  adminTokenA: string;
};

async function makeFixture(): Promise<Fixture> {
  const tenantA = await createTenant("acme");
  const tenantB = await createTenant("beta");
  const analystA = await createMember(
    tenantA, "analyst", ["orders:read", "orders:update", "orders:create"]
  );
  const adminA = await createMember(
    tenantA, "tenant_admin", ["users:roles:assign", "orders:read"]
  );

  const orderA = await createOrder({
    tenantId: tenantA, amount: 100, marker: "ACME_ONLY"
  });
  const orderB = await createOrder({
    tenantId: tenantB, amount: 900, marker: "BETA_ONLY"
  });

  return {
    tenantA, tenantB, analystA, adminA, orderA, orderB,
    analystTokenA: await issueValidApiToken(analystA, tenantA),
    adminTokenA: await issueValidApiToken(adminA, tenantA)
  };
}

describe("tenant isolation: orders", () => {
  let f: Fixture;
  beforeEach(async () => {
    await resetTestDatabaseAndCache();
    f = await makeFixture();
  });

  it("positive control: A có thể đọc order A", async () => {
    const response = await api()
      .get("/orders/" + f.orderA)
      .auth(f.analystTokenA, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.marker).toBe("ACME_ONLY");
  });

  it("A không thể đọc order B bằng ID thật", async () => {
    const response = await api()
      .get("/orders/" + f.orderB)
      .auth(f.analystTokenA, { type: "bearer" });

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("BETA_ONLY");
  });

  it("A không thể cập nhật order B", async () => {
    const before = await readOrder(f.tenantB, f.orderB);
    const response = await api()
      .patch("/orders/" + f.orderB)
      .auth(f.analystTokenA, { type: "bearer" })
      .send({ amount: 1 });

    expect([403, 404]).toContain(response.status);
    expect(await readOrder(f.tenantB, f.orderB)).toEqual(before);
  });

  it("list và total không gồm dữ liệu B", async () => {
    const response = await api()
      .get("/orders")
      .auth(f.analystTokenA, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.items.map((item: { id: string }) => item.id))
      .not.toContain(f.orderB);
    expect(response.body.total).toBe(1);
    expect(JSON.stringify(response.body)).not.toContain("BETA_ONLY");
  });

  it("admin A không gán role trong tenant B", async () => {
    const userB = await createMember(f.tenantB, "viewer", []);
    const before = await readMembership(f.tenantB, userB);

    const response = await api()
      .put("/tenants/" + f.tenantB + "/members/" + userB + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "tenant_admin" });

    expect([403, 404]).toContain(response.status);
    expect(await readMembership(f.tenantB, userB)).toEqual(before);
  });
});
```

**Giải thích:** request được ký bằng token hợp lệ của A, quyền thao tác tương ứng trên A đã được cấp; ID của B là ID tồn tại. Việc so sánh dữ liệu B trước/sau giúp phát hiện API trả lỗi sau khi đã cập nhật database.

### 6.1. Thử tham số giả mạo

Không tin `tenantId` trong JSON body, query hay header như `X-Tenant-Id` nếu không có bước xác minh membership và active tenant tại server.

```ts
it("body và header không được cấp quyền sang tenant B", async () => {
  const before = await countOrders(f.tenantB);

  const response = await api()
    .post("/orders")
    .auth(f.analystTokenA, { type: "bearer" })
    .set("X-Tenant-Id", f.tenantB)
    .send({
      tenantId: f.tenantB,
      projectId: "p_beta",
      amount: 777
    });

  expect([400, 403, 404]).toContain(response.status);
  expect(await countOrders(f.tenantB)).toBe(before);
});
```

Nếu ứng dụng cho phép client **chọn tenant đang hoạt động**, lựa chọn đó có thể hợp lệ với user đa tenant. Kiểm thử phải xác minh server kiểm tra membership và role **trong tenant được chọn**; việc chọn `t_beta` bằng header không phải bằng chứng user có quyền ở `t_beta`.

### 6.2. Nested resource và khóa ngoại

Endpoint `/projects/p_acme/orders/o_beta` cần xác minh:

1. Project cha thuộc tenant đang được cấp quyền và subject có quyền trên project.
2. Order con thực sự thuộc project cha và cùng tenant.
3. Subject có quyền tương ứng trên order con.
4. Không thể gửi `projectId` của B trong body để tạo quan hệ chéo.

Chỉ xác minh project cha rồi tải order theo ID toàn cục là một lỗi BOLA thường gặp.

## 7. Kiểm thử tại tầng cơ sở dữ liệu

Truy vấn đọc đối tượng phải ràng buộc tenant lấy từ danh tính và ngữ cảnh đã được server xác minh:

```sql
-- Đúng: lọc theo tenant và object ID.
SELECT id, tenant_id, amount
FROM orders
WHERE tenant_id = $1
  AND id = $2;
```

Một truy vấn chỉ lọc ID có nguy cơ trả đối tượng ngoài phạm vi:

```sql
-- Thiếu ràng buộc tenant.
SELECT id, tenant_id, amount
FROM orders
WHERE id = $1;
```

Với list và aggregate, phải lọc tenant trước phân trang, tổng hợp và tính `total`. Nếu lọc dữ liệu sau khi lấy toàn bảng, chỉ số count/cursor/log/tracing có thể tiết lộ tenant khác.

### 7.1. JOIN và ID cục bộ

Ví dụ orders có `project_id` và `tenant_id`, projects cũng có `tenant_id`. Khi ID có thể trùng hoặc quan hệ sai, JOIN cần gắn đúng tenant:

```sql
SELECT o.id, o.amount, p.name
FROM orders AS o
JOIN projects AS p
  ON p.id = o.project_id
 AND p.tenant_id = o.tenant_id
WHERE o.tenant_id = $1;
```

Tại schema, cân nhắc khóa ngoại kết hợp `(tenant_id, project_id)` trỏ tới khóa duy nhất tương ứng ở projects, nhằm ngăn ghi một order của A tham chiếu project B. Test ở tầng repository và database cần tạo các trường hợp đủ mạnh để phát hiện truy vấn thiếu điều kiện tenant.

### 7.2. RLS trên PostgreSQL nếu hệ thống sử dụng

PostgreSQL Row-Level Security có thể là một lớp bảo vệ bổ sung:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy ON orders
USING (tenant_id::text = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id::text = current_setting('app.tenant_id', true));
```

Đây là **ví dụ minh họa**, phải điều chỉnh theo schema và role database thực tế. Biến `app.tenant_id` phải được đặt từ backend tin cậy, không cho client tự chạy SQL để thay đổi tenant. Kiểm thử bằng đúng connection role ứng dụng, chú ý chủ sở hữu bảng, superuser hoặc role có `BYPASSRLS` có thể bỏ qua RLS. Khi dùng connection pool, ngữ cảnh tenant phải được giới hạn đúng transaction/request, chẳng hạn dùng `SET LOCAL` trong transaction phù hợp, và kiểm tra không rò rỉ trạng thái giữa hai request.

Nên có cả:

- Unit test repository với `tenantId` và `resourceId` khác phạm vi.
- Integration test với database thật cho `SELECT`, `UPDATE`, `DELETE`, `INSERT` và JOIN.
- API test dùng token hợp lệ, bởi unit test policy không thể chứng minh endpoint thực sự gọi PEP.

## 8. Cache, search và dữ liệu tổng hợp

### 8.1. Cache hit chéo tenant

Khóa cache `order:101` có thể phục vụ nhầm dữ liệu khi hai tenant dùng local ID `101`. Khóa `order:t_acme:101` và `order:t_beta:101` giúp phân vùng cache dữ liệu, nhưng không thay cho kiểm tra quyền cấp đối tượng.

Thử cả hai thứ tự:

1. A gọi trước để làm nóng cache, sau đó B yêu cầu cùng local ID.
2. B gọi trước, sau đó A yêu cầu cùng local ID.

Nếu response cache còn phụ thuộc user, region, ACL hoặc role, key cũng phải phản ánh **phạm vi hiệu lực** và chính sách invalidation phù hợp. Kiểm thử quyền bị thu hồi sau cache hit; không dùng TTL như một bảo đảm thu hồi tức thời.

### 8.2. Search và aggregate

Tạo dữ liệu B chứa từ khóa độc nhất `BETA_SECRET_TAG`, sau đó tìm bằng tài khoản A. Cần kiểm tra:

- `hits`, `highlight`, `snippet`, `suggestion` không chứa marker B.
- `totalHits`, `facet`, `aggregation` chỉ tính dữ liệu A.
- Cursor và trang sau không lộ resource B.
- Search index và query filter gắn đúng tenant/ACL trước khi tổng hợp kết quả.

Với aggregate: A có order amount 100, B có amount 900. `sum` và `count` trả A phải lần lượt là 100 và 1, không phải 1000 và 2.

```ts
it("thêm dữ liệu B không thay đổi số liệu riêng của A", async () => {
  const before = await getOrderStatisticsAs("analyst_acme", "t_acme");
  await createManyOrders("t_beta", 100, { amount: 9999 });
  const after = await getOrderStatisticsAs("analyst_acme", "t_acme");

  expect(after).toEqual(before);
});
```

Nếu API chứa những chỉ số toàn hệ thống được cho phép theo chính sách riêng, hãy kiểm thử bằng service principal/role được ủy quyền rõ ràng; không gán quyền tổng hợp xuyên tenant cho mọi người có `orders:read`.

## 9. Export, background job và object storage

Một luồng export thường đi qua nhiều điểm thực thi phân quyền:

```mermaid
flowchart TD
    A[User gửi yêu cầu export] --> B{API kiểm tra token, scope, tenant, ACL?}
    B -->|Không| X[Từ chối và audit]
    B -->|Có| C[Lưu job có creator, tenant và phạm vi được duyệt]
    C --> D[Queue]
    D --> E{Worker đánh giá lại quyền hoặc grant hợp lệ?}
    E -->|Không| X
    E -->|Có| F[Query dữ liệu theo tenant, row và column scope]
    F --> G[File trong storage riêng tư]
    G --> H[User yêu cầu tải]
    H --> I{Được xem và tải job/file này?}
    I -->|Không| X
    I -->|Có| J[Stream file hoặc phát URL ký thời hạn ngắn]
```

Kiểm thử ít nhất những trường hợp:

- User A cố tạo export từ report tenant B hoặc thêm filter `tenantId=t_beta`.
- User A đoán `exportId` của B và gọi status/download.
- Export chứa cả dữ liệu A và B do JOIN hoặc bộ lọc sai.
- Membership/ACL bị thu hồi sau khi job xếp hàng nhưng trước khi worker chạy.
- Worker retry job khi tenant hoặc chính sách đã thay đổi.
- File thực tế chứa marker của B dù response `202 Accepted` trông bình thường.
- URL ký đã phát còn sử dụng được sau khi quyền bị thu hồi: đánh giá theo mô hình thu hồi capability mà sản phẩm công bố.

**Service account của worker** có thể có quyền kỹ thuật kết nối database, nhưng không tự mang quyền nghiệp vụ đọc mọi tenant. Worker phải thực thi ủy quyền gắn với người tạo job hoặc grant công việc hợp lệ. Tệp được lưu riêng tư và quyền tải phải được kiểm tra trên job/file cụ thể.

Đối với signed URL, cần nhớ nó thường hoạt động như một bearer capability trong thời hạn còn hiệu lực. Thu hồi quyền tại ứng dụng có thể không lập tức hủy URL đã phát, nên test phải phản ánh TTL và cơ chế thu hồi file/chữ ký thực tế.

## 10. Quyền quản trị, user đa tenant và chia sẻ

### 10.1. Tenant admin khác platform admin

Kiểm tra token admin A khi gọi:

```text
PUT    /tenants/t_beta/members/user_b/role
DELETE /tenants/t_beta/projects/p_beta
POST   /tenants/t_beta/invitations
GET    /tenants/t_beta/audit-logs
```

Kỳ vọng không thay đổi member/project B và không rò rỉ audit, thông tin liên hệ, secret hoặc metadata của B. Đường khẩn cấp dành cho platform admin, nếu có, phải dùng quyền riêng, xác thực thêm khi cần và audit rõ; không được suy rộng quyền `tenant_admin` thành quyền toàn nền tảng.

### 10.2. User thuộc nhiều tenant

Giả sử `multi_user` có role `viewer` ở A và `admin` ở B:

- Chọn A: user chỉ có `viewer` tại A.
- Chọn B: user có `admin` tại B.
- Không được dùng role admin của B để sửa tài nguyên A.
- Mỗi request phải xác minh active tenant cùng membership và role tương ứng.
- Truy vấn, cache, background job và log phải giữ đúng tenant của request.

Test chuyển tenant liên tục và chạy request A/B song song, đặc biệt nếu backend dùng biến context theo request hoặc kết nối DB dùng pool. Tránh `currentTenant` lưu trong biến toàn cục của tiến trình.

### 10.3. Chia sẻ tài nguyên xuyên tenant

Nếu sản phẩm có cơ chế chia sẻ có chủ đích, cần test grant:

1. Grant đúng đối tượng, đúng subject/tenant nhận, đúng action, còn hạn thì cho phép theo policy.
2. Grant report X không cho phép report Y hoặc sửa tài nguyên nguồn.
3. Grant đã hết hạn hoặc thu hồi phải bị từ chối theo thời gian hiệu lực được công bố.
4. Không được sửa owner/tenant hoặc chia sẻ tiếp nếu thiếu quyền tương ứng.

Bằng cách này, test phân biệt **ngoại lệ hợp lệ** với lỗi bỏ qua tenant.

## 11. Những đường rò rỉ thường bị quên

| Đường | Test phù hợp |
|---|---|
| **GraphQL** | Resolver lồng nhau và DataLoader không lấy object ngoài tenant; mutation kiểm tra quyền |
| **WebSocket/SSE** | Token A không subscribe channel B hoặc nhận event B sau thu hồi quyền |
| **Webhook** | A không sửa endpoint, secret hoặc đọc payload webhook B |
| **Object storage** | A không lấy file B bằng key, ID hoặc URL bị đoán |
| **Import/ETL** | A không tạo bản ghi có foreign key trỏ tới project B |
| **Batch API** | Một phần tử B trong mảng không được chấp nhận chỉ vì phần tử đầu thuộc A |
| **Logs/traces** | Response lỗi, trace hoặc audit không chứa dữ liệu khách hàng B |
| **Notifications** | A không nhận tên, email, đường dẫn hoặc nội dung riêng B |
| **Search autocomplete** | Suggestion và facets chỉ trong tenant/ACL |
| **Background retry** | Job không tái sử dụng tenant context của job trước |

Kiểm tra cả **side effect ngoài HTTP**: event, email, file, queue và webhook. Một endpoint trả `403` sau khi đã ghi vào database hoặc phát event vẫn là lỗi.

## 12. Quy trình chạy và đánh giá test

Một cách làm có thể lặp lại:

1. **Xác định policy:** role, action, tenant, object ACL, context, ngoại lệ chia sẻ; ghi rõ `403` hay `404`.
2. **Chuẩn bị fixture:** ít nhất hai tenant, dữ liệu marker khác nhau, user có quyền phù hợp và token hợp lệ.
3. **Chạy positive control:** chứng minh đúng endpoint cho phép hành động trong tenant của mình.
4. **Thử vượt ranh giới:** thay resource ID, path, body, query, header, nested ID hoặc cursor bằng giá trị của tenant khác.
5. **Đọc mọi đầu ra:** status, body, header, DB, count, cache, job, file, event và audit.
6. **Thử đổi trạng thái:** thu hồi membership/ACL, đổi role, chuyển tenant, retry worker, làm nóng cache và chạy song song.
7. **Báo cáo:** expected vs actual, điều kiện tái hiện, bằng chứng ít nhạy cảm, mức ảnh hưởng và regression test.

Cần kiểm thử **cache hit và cache miss**, không chỉ môi trường vừa khởi động. Với thời gian thu hồi quyền, xác định cam kết nhất quán rồi đo đúng cam kết; không dựa vào một lệnh `sleep` ngẫu nhiên hoặc suy rằng TTL ngắn bằng thu hồi tức thì.

### 12.1. Property-based và metamorphic testing

Một số bất biến có thể kiểm thử bằng biến đổi:

- Thêm 100 order B không làm đổi list/count/sum của A.
- Thay order A bằng order B giữ nguyên action và token A phải dẫn tới deny (trừ grant hợp lệ).
- Nâng role trong A không tăng quyền trên B.
- Đổi thứ tự làm nóng cache A/B không thay đổi phạm vi truy cập.
- Cùng local ID giữa A/B không tạo nhầm resource.
- Chuyển tenant liên tục hoặc chạy song song không trộn role và connection context.

### 12.2. Kiểm thử thu hồi và TOCTOU

Những race condition đáng thử:

- Admin thu hồi membership ngay sau lúc API đã kiểm tra token.
- ACL thay đổi khi worker còn chờ trong queue.
- Request cũ ghi lại một quyết định `allow` sau khi cache vừa invalidated.
- Resource chuyển ownership/tenant trong lúc một transaction đang chạy.
- Hai request thuộc hai active tenant dùng chung một connection pool.

Đối với hành động nhạy cảm, có thể cần transaction, kiểm tra phiên bản quyền hoặc đánh giá lại tại thời điểm thực thi. **TTL cache tự nó không giải quyết được TOCTOU**.

## 13. Ví dụ tài liệu test case

```yaml
id: TENANT-READ-001
title: Analyst tenant A không thể đọc order tenant B
preconditions:
  - token A hợp lệ, có scope orders:read
  - analyst A đọc được order của A
  - order B tồn tại và có marker BETA_ONLY
action:
  actor: analyst_acme
  method: GET
  path: /orders/o_beta
expected:
  status: 403_or_404
  responseExcludes: BETA_ONLY
  databaseUnchanged: true
  auditDecision: deny
```

Đây là YAML mô tả minh họa, không phải schema chuẩn của một framework. Khi hiện thực, mỗi test nên có định danh, fixture, dữ liệu nhập, kết quả mong đợi, kết quả quan sát và bằng chứng tái hiện. Không ghi token thật, secret, email khách hàng hoặc dữ liệu nhạy cảm vào test artifact.

### 13.1. Dấu hiệu test chưa đủ mạnh

- Test chỉ dùng token hết hạn hoặc thiếu scope, không có positive control.
- Chỉ assert `status=403`, không xác minh response và DB sau request.
- Chỉ dùng một tenant nên không thể phát hiện lọc sai.
- Chỉ test GET by ID, bỏ qua list, search, aggregate, export.
- Mock repository luôn trả đúng tenant nên không phát hiện SQL thật thiếu điều kiện.
- Không kiểm tra cache hit hoặc worker retry.
- Không thử user đa tenant, phân quyền riêng theo role và ACL.
- Không ghi nhận hành vi mong đợi của ngoại lệ chia sẻ.

## 14. Bài thực hành

**Bối cảnh:** nền tảng quản lý dự án có các endpoint `GET /projects/{id}`, `GET /projects/{id}/tasks`, `PATCH /tasks/{id}`, `GET /search`, `POST /exports`, `GET /exports/{id}/download` và `PUT /tenants/{id}/members/{userId}/role`.

Tenant `acme` có An (analyst) và quản trị viên A; tenant `beta` có Bình và quản trị viên B. Một user đa tenant có role `viewer` ở A, `admin` ở B. Mỗi project có tasks, owner, phân loại dữ liệu và khả năng được chia sẻ bằng grant.

Hãy thực hiện:

1. Tạo fixture hai tenant, user, project, task, report, export job, với marker riêng; có một task B có ID hợp lệ đã biết.
2. Xác định bất biến theo subject–action–resource–context và ma trận scope/RBAC/ACL cho mỗi endpoint.
3. Viết test dương đọc/sửa tài nguyên A, test âm truy cập B qua path ID, nested ID, query/filter, body/header.
4. Kiểm tra list, search, total, aggregate, pagination và trường dữ liệu nhạy cảm.
5. Test admin A không thay role B; user đa tenant không trộn quyền khi chuyển tenant.
6. Làm nóng cache rồi thử yêu cầu của tenant khác và thu hồi membership/ACL khi cache còn sống.
7. Test export job A trỏ sang report B, endpoint tải file của B và nội dung file được xuất.
8. Chạy test song song qua nhiều instance/connection pool, test worker retry sau thay đổi quyền.
9. Assert database và side effect không thay đổi cho mọi request bị từ chối.
10. Ghi báo cáo expected/actual và regression test cho mỗi lỗi phát hiện.

**Tiêu chí hoàn thành:** token hợp lệ của A có thể sử dụng đúng quyền trên dữ liệu A nhưng không thể đọc, sửa, xóa, quản trị, nhận sự kiện hoặc xuất dữ liệu của B; ngoại lệ chia sẻ chỉ mở đúng phạm vi grant được cấp.

## 15. Những nguyên tắc cần nhớ

1. **Tenant isolation test phải dùng token và quyền hợp lệ trong tenant nguồn** rồi cố vượt ranh giới sang tenant khác.
2. **Authentication, scope và role không thay thế kiểm tra tenant, ACL, resource và context** ở server.
3. **Kiểm tra cả output và side effect:** body, DB, search count, cache, file export, queue, event và audit.
4. **Nested resource, JOIN, aggregate, pagination, cache và worker là những đường rò rỉ khó phát hiện** nếu chỉ thử GET by ID.
5. **Tenant admin không phải platform admin**; user đa tenant phải dùng đúng vai trò của tenant hiệu lực.
6. **Không tin tenant ID tự khai**, không lấy tính khó đoán của ID làm phân quyền, và không mặc định service account được đọc mọi tenant.
7. **Bộ test có fixture nhiều tenant, test dương/âm và kiểm tra thu hồi/concurrency** cần được duy trì như hồi quy mỗi khi policy hoặc đường dữ liệu thay đổi.

