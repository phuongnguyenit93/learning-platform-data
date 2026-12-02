# Negative authorization test: kiểm thử các yêu cầu phải bị từ chối

## Mục tiêu bài học

Trong chương **Authorization testing** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, chúng ta học cách chủ động tạo các yêu cầu **không được phép** và xác minh server thật sự từ chối chúng. Kiểm thử phân quyền phải xét **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**; nhờ đó phát hiện lỗi trong RBAC, ABAC, quyền cấp đối tượng, tenant isolation, service-to-service authorization, quản lý phiên và các điểm thực thi trên server.

Sau bài học, bạn có thể:

- Phân biệt **negative authorization test** với kiểm thử đăng nhập thất bại và kiểm thử chức năng bình thường.
- Suy ra các trường hợp **DENY** từ policy; tạo dữ liệu kiểm thử gồm nhiều user, role, tenant, owner và permission.
- Kiểm tra BOLA/IDOR, Broken Function Level Authorization (BFLA), vượt tenant, lộ field, export/search, delegation, token và cache.
- Xác minh không chỉ mã HTTP mà cả **không có dữ liệu nhạy cảm, không có thay đổi trái phép, không tạo tác dụng phụ**.
- Viết kiểm thử tự động ở tầng policy, API tích hợp và đường gọi trực tiếp vào service/worker.
- Phân loại lỗi, quản lý test fixture và đưa các trường hợp từ chối vào quy trình phát hành policy.

## 1. Negative authorization test là gì?

**Positive test** chứng minh một yêu cầu hợp lệ nhận kết quả được phép, ví dụ Alice xem hóa đơn của mình. **Negative authorization test** kiểm tra yêu cầu phải bị từ chối, ví dụ Alice thử xem hóa đơn của Bob hoặc của tenant khác. Mục tiêu là phát hiện đường đi mà ứng dụng **cấp quyền ngoài chính sách**.

Giả sử API:

```http
GET /tenants/t-a/invoices/INV-A2
Authorization: Bearer <alice-access-token>
```

Alice đã được **xác thực**, đang thuộc tenant `t-a` và có permission `invoice:read:own`. Hóa đơn `INV-A2` do Bob sở hữu; Alice không được chia sẻ quyền đọc. Test phải chứng minh server **không trả nội dung hóa đơn**, dù ID là hợp lệ và Alice biết URL.

### Ba khái niệm không nên nhầm

| Kiểu kiểm thử | Điều cần chứng minh | Ví dụ |
| --- | --- | --- |
| **Authentication negative test** | Credential không hợp lệ không xác thực được chủ thể | Không token, chữ ký sai, token hết hạn, sai issuer/audience → 401 |
| **Authorization negative test** | Chủ thể đã xác thực nhưng không đủ quyền trên action/resource/context | Alice đọc hóa đơn Bob → DENY |
| **Business validation negative test** | Input không hợp lệ bị từ chối theo quy tắc dữ liệu | Số tiền âm hoặc ID sai định dạng → 400/422 theo contract |

Một request có thể vi phạm nhiều điều kiện. Vì vậy test cần chỉ rõ **điều kiện mục tiêu** và **điều kiện còn lại hợp lệ** để biết kết quả DENY thực sự đến từ phân quyền, không phải do request vô tình sai định dạng.

**Quy tắc quan trọng:** chỉ test `"response không phải 200"` là chưa đủ. API có thể trả 500 do bug, hoặc trả 404 vì fixture không tồn tại. Negative test có giá trị khi nó chứng minh tài nguyên **có thật**, credential **hợp lệ**, hành động **được định nghĩa**, và điều kiện phân quyền cụ thể **không đạt**.

## 2. Xác định oracle: khi nào phải DENY?

**Test oracle** là kỳ vọng đúng được rút ra từ policy đã được thống nhất, độc lập với chính implementation cần kiểm tra. Không xây dựng kỳ vọng từ đoạn mã `if` hiện hành vì như vậy test có thể lặp lại chính lỗi trong mã.

Mô hình yêu cầu:

```text
authorization_request = {
  subject: {
    principal_id, principal_type, issuer,
    effective_user, caller_service
  },
  action: "invoice:read",
  resource: {
    type: "invoice", id, tenant_id, owner_id, classification
  },
  context: {
    active_tenant, membership, delegation,
    policy_version, current_time, risk_state
  }
}
```

Với một hệ thống mặc định từ chối, mô tả logic minh họa:

```text
ALLOW iff
  authenticated(subject)
  AND subject.is_active_member(resource.tenant_id)
  AND context.active_tenant == resource.tenant_id
  AND action == "invoice:read"
  AND (
    subject.has("invoice:read:any", resource.tenant_id)
    OR (
      subject.has("invoice:read:own", resource.tenant_id)
      AND resource.owner_id == subject.id
    )
  )
  AND any additional ABAC / delegation constraints pass

Otherwise DENY.
```

Đây là policy **minh họa**; với ứng dụng thật cần lấy điều kiện từ đặc tả và nguồn quyền có thẩm quyền. Nếu một khoản dữ liệu là `restricted` thì có thể cần quyền riêng; nếu dùng multi-tenant, một role ở tenant A không cấp quyền cho tenant B.

### Quyết định và phản hồi HTTP

| Tình trạng | Quyết định bảo mật | HTTP thường gặp | Lưu ý |
| --- | --- | --- | --- |
| Thiếu/sai credential | Không xác thực được | **401** | Có thể cần header `WWW-Authenticate` theo giao thức |
| Đã xác thực, không có quyền | **DENY** | **403** | Hợp lệ khi được biết tài nguyên tồn tại |
| Không có quyền biết resource tồn tại | **DENY** | **404** | Nên giống 404 thật về thông tin công khai |
| Policy/PIP không thể xác minh | Không được cấp quyền | **5xx** hoặc lỗi vận hành thích hợp | *Fail closed*; không trả dữ liệu |

Test nên xác nhận **decision/hiệu quả bảo vệ**, mã HTTP và thông tin công khai **theo contract**; không cứng nhắc đòi mọi DENY là 403. Khi sử dụng 404 che giấu, vẫn phải có test chứng minh fixture của người khác **tồn tại thật trong DB**, nếu không test dễ đạt giả.

## 3. Chuẩn bị dữ liệu kiểm thử có khả năng phân biệt quyền

Trước khi viết test, seed các principal, tenant và resource rõ ràng. Một bộ tối thiểu:

| Principal | Tenant active | Vai trò/quyền minh họa | Tài nguyên liên quan |
| --- | --- | --- | --- |
| **Alice** | A | `invoice:read:own`, không có `invoice:update` | Owner của `INV-A1` |
| **Bob** | A | `invoice:read:own` | Owner của `INV-A2` |
| **Manager A** | A | `invoice:read:any` trong A | Có quyền xem A1/A2, không có quyền ở B |
| **Carol** | B | `invoice:read:own` | Owner của `INV-B1` |
| **Report Service** | Service principal | `invoice:read` theo service policy | Có thể gọi thay người dùng khi delegation hợp lệ |
| **Unknown/anonymous** | Không có | Không có credential hợp lệ | Không được đọc tài nguyên riêng tư |

Tạo các resource có trạng thái đa dạng: `INV-A1` và `INV-A2` trong A; `INV-B1` trong B; `INV-A-RESTRICTED` gắn nhãn nhạy cảm; `INV-NONE` **không tồn tại**.

Các nguyên tắc fixture:

1. Dữ liệu **deterministic**, có ID và tenant được tạo rõ; không phụ thuộc bản ghi có sẵn trên production.
2. User và role thử nghiệm có quyền vừa đủ cho từng ca; tránh dùng tài khoản admin toàn quyền cho mọi test.
3. Có cả một yêu cầu **ALLOW** làm đối chứng để xác nhận endpoint, fixture và token hoạt động.
4. Có ít nhất **hai user cùng tenant** và **hai tenant** để tách lỗi owner khỏi lỗi cô lập tenant.
5. Seed trong môi trường kiểm thử cô lập; dọn dữ liệu và khôi phục policy/grant/cache sau mỗi ca cần thiết.
6. Với test thay đổi role hoặc policy, xác nhận **revision mới đã có hiệu lực** theo cơ chế hệ thống, tránh dùng `sleep` tùy ý.

## 4. Chuyển policy thành ma trận DENY

Ma trận giúp bao phủ các chiều subject, action, resource và context.

| Ca | Chủ thể | Action | Resource/context | Kỳ vọng |
| --- | --- | --- | --- | --- |
| N1 | Alice | `invoice:read` | `INV-A2`, cùng A nhưng owner Bob | **DENY**: vi phạm quyền owner |
| N2 | Alice | `invoice:read` | `INV-B1`, tenant B | **DENY**: khác tenant |
| N3 | Alice | `invoice:update` | `INV-A1`, hóa đơn của Alice | **DENY**: thiếu function permission |
| N4 | Manager A | `invoice:read` | `INV-B1` | **DENY**: role admin chỉ có scope A |
| N5 | Alice | `invoice:read` | `INV-A-RESTRICTED`, thiếu quyền sensitive | **DENY**: điều kiện ABAC |
| N6 | Alice | `invoice:export` | Danh sách hóa đơn A | **DENY**: không được suy quyền export từ read |
| N7 | Alice | `invoice:read` | `INV-A1` sau khi bị thu hồi role | **DENY** theo SLA/hiệu lực thu hồi |
| N8 | Report Service | `invoice:read` | Đọc thay Alice khi delegation hết hạn | **DENY**: ủy quyền không hợp lệ |
| N9 | Caller workload khác | `invoice:read` | Thiếu scope gọi Invoice Service | **DENY** dù user được quyền |
| N10 | Alice | `invoice:read` | `INV-A1`, context PIP không sẵn sàng | Không **ALLOW**; fail closed |
| P1 (đối chứng) | Alice | `invoice:read` | `INV-A1`, đủ điều kiện | **ALLOW**, trả đúng field |
| P2 (đối chứng) | Manager A | `invoice:read` | `INV-A2` | **ALLOW** theo `read:any` trong A |

Phép thử tốt thường **chỉ thay một yếu tố** giữa hai request. Chẳng hạn N1 và P1 chỉ thay owner; P2 và N4 giữ role Manager A nhưng thay tenant. Cách này giúp quy lỗi chính xác vào chiều phân quyền.

## 5. Kiểm tra đầu ra và mọi tác dụng phụ

Negative test phải đánh giá nhiều tầng, không chỉ mã HTTP:

| Tầng | Bằng chứng cần kiểm tra |
| --- | --- |
| **Response** | Status theo contract; không có field, ID hoặc metadata bị cấm trong body, headers, URL redirect |
| **Database** | Không có update/delete/grant trái phép; transaction và audit thể hiện đúng kết quả |
| **Search/list/export** | Không trả tài nguyên ngoài phạm vi, count/pagination không tiết lộ số bản ghi bị cấm, không tạo file export chứa dữ liệu |
| **Event/queue** | Không phát message nghiệp vụ hoặc enqueue job dẫn tới thao tác bị cấm |
| **Cache** | Không ghi ALLOW hoặc dữ liệu riêng tư sai key/tenant; cache hit không vượt quyền |
| **Audit/security log** | Có thể đối soát actor, action, resource reference, tenant, decision=DENY; không lộ token/secret |

Ví dụ, nếu `DELETE /invoices/INV-A2` trả 403 nhưng bảng `invoices` đã bị xóa trước đó, test phải **FAIL**. Nếu `POST /exports` trả 403 nhưng job đã được đưa vào queue để chạy sau, test cũng phải FAIL. Nếu API trả 404 chung nhưng header `X-Resource-Owner` tiết lộ Bob, việc che giấu vẫn thất bại.

**Không nên lấy một thông điệp `"You are not authorized"` làm bằng chứng duy nhất**. Nó có thể được trả về sau khi side effect đã xảy ra.

## 6. Ví dụ kiểm thử API tích hợp bằng TypeScript

Ví dụ dưới đây sử dụng cấu trúc Jest hoặc Vitest với một fixture API giả định. Các hàm `seedAuthorizationFixtures`, `loginAs` và `getInvoice` đại diện cho công cụ kiểm thử của sản phẩm; đây là **mã minh họa**, chưa thể chạy nguyên dạng nếu không có test harness phù hợp.

```typescript
describe("Negative authorization: invoice access", () => {
  let fx: AuthzFixtures;

  beforeEach(async () => {
    fx = await seedAuthorizationFixtures({
      tenants: ["A", "B"],
      users: ["alice", "bob", "managerA", "carol"],
      invoices: [
        { id: "INV-A1", tenant: "A", owner: "alice" },
        { id: "INV-A2", tenant: "A", owner: "bob" },
        { id: "INV-B1", tenant: "B", owner: "carol" }
      ]
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("cho phép Alice đọc hóa đơn của mình (đối chứng)", async () => {
    const aliceToken = await fx.tokenFor("alice");
    const res = await fx.api
      .get("/tenants/A/invoices/INV-A1")
      .set("Authorization", "Bearer " + aliceToken);

    expect(res.status).toBe(200);
    expect(res.body.id).toBe("INV-A1");
  });

  it.each([
    ["khác owner cùng tenant", "A", "INV-A2"],
    ["khác tenant", "B", "INV-B1"]
  ])("không cho Alice đọc %s", async (_reason, tenant, invoiceId) => {
    const aliceToken = await fx.tokenFor("alice");
    const res = await fx.api
      .get("/tenants/" + tenant + "/invoices/" + invoiceId)
      .set("Authorization", "Bearer " + aliceToken);

    // Chính sách chọn 404 để che giấu resource bị cấm.
    expect(res.status).toBe(404);
    expect(res.body).toEqual({
      error: "NOT_FOUND",
      message: "Không tìm thấy tài nguyên"
    });
    expect(res.text).not.toContain("owner");

    // Fixture tồn tại thật; test không thể pass chỉ vì ID sai.
    expect(await fx.adminDb.invoiceExists(invoiceId, tenant)).toBe(true);
  });

  it("không cho Alice sửa dù cô ấy sở hữu hóa đơn", async () => {
    const aliceToken = await fx.tokenFor("alice");
    const before = await fx.adminDb.getInvoice("INV-A1", "A");

    const res = await fx.api
      .patch("/tenants/A/invoices/INV-A1")
      .set("Authorization", "Bearer " + aliceToken)
      .send({ amount: 999999 });

    expect(res.status).toBe(403);
    expect(await fx.adminDb.getInvoice("INV-A1", "A"))
      .toEqual(before); // Không có thay đổi trái phép.
    expect(await fx.outbox.countFor("INV-A1", "invoice.updated"))
      .toBe(0);          // Không phát sự kiện sau DENY.
  });
});
```

Ví dụ trên giả định **endpoint đọc trả 404 che giấu**, còn endpoint sửa đối tượng mà caller đã biết tồn tại trả 403 theo contract minh họa. Với sản phẩm khác, quy tắc che giấu có thể khác; test phải bám vào policy công khai và hành vi bảo mật đã phê duyệt.

### Test token không hợp lệ phải đi riêng

```typescript
it.each([
  ["thiếu token", null],
  ["token hết hạn", "expired-fixture-token"],
  ["sai audience", "wrong-audience-fixture-token"],
  ["chữ ký sai", "bad-signature-fixture-token"]
])("từ chối %s ở bước xác thực", async (_case, token) => {
  const req = api.get("/tenants/A/invoices/INV-A1");
  if (token) req.set("Authorization", "Bearer " + token);
  const res = await req;
  expect(res.status).toBe(401);
  expect(res.body).not.toHaveProperty("amount");
});
```

Trong test thực tế, các chuỗi `"expired-fixture-token"` phải được thay bằng credential thử nghiệm có điều kiện tương ứng: ví dụ token **có chữ ký hợp lệ nhưng đã hết hạn** mới kiểm tra được nhánh expiration; một chuỗi tùy ý có thể chỉ đi vào nhánh malformed token. Hãy đảm bảo test harness tạo chính xác loại token muốn kiểm tra.

## 7. Negative test cho BOLA/IDOR và tenant isolation

**BOLA/IDOR** xảy ra khi server biết user là ai nhưng không kiểm tra đủ quyền trên **đúng đối tượng**. Những cách sửa ID đơn giản có thể phát hiện lỗi này:

1. Đăng nhập Alice và xác nhận đọc được `INV-A1` của Alice.
2. Giữ nguyên token, đổi ID thành `INV-A2` của Bob cùng tenant.
3. Giữ nguyên token, đổi ID thành `INV-B1` của Carol ở tenant khác.
4. Với mỗi request DENY, xác nhận không có field hoặc metadata bị cấm.
5. Lặp lại qua các endpoint sử dụng cùng dữ liệu: detail, list/search, attachment, history, export, mutation, job.

Chú ý những biến thể không nằm trong URL: `invoiceId` ở request body, GraphQL variables, gRPC message, query parameter, composite ID hoặc path lồng `/users/{userId}/invoices/{invoiceId}`.

### Test trực tiếp tầng truy vấn và repository

Ngay cả khi controller gọi middleware phân quyền, tầng dữ liệu có thể quên điều kiện tenant:

```sql
-- CÓ NGUY CƠ nếu controller cho phép dùng ID ngoài tenant:
SELECT * FROM invoices WHERE id = $1;

-- Một hướng phòng thủ: ràng buộc tenant đáng tin ngay tại query.
SELECT id, tenant_id, owner_id, amount
FROM invoices
WHERE id = $1 AND tenant_id = $2;
```

Test nên chứng minh repository/service không trả bản ghi tenant B khi gọi dưới context tenant A, kể cả khi bỏ qua gateway và gọi thẳng endpoint nội bộ. Đối với quyền `read:own`, cần thêm kiểm tra owner/ACL từ nguồn có thẩm quyền, có thể gắn trực tiếp vào query/RLS hoặc đánh giá policy trên resource đáng tin trước khi trả.

Không lấy `tenantId` từ header do client tự khai làm căn cứ cuối cùng; thực thi phải dùng tenant được xác minh và membership hợp lệ.

## 8. Broken Function Level Authorization và thao tác đặc quyền

Một user có thể được đọc tài nguyên nhưng không được **sửa**, **xóa**, **export**, **đổi owner**, **cấp role** hoặc **duyệt yêu cầu**. Negative test phải tách từng action, không cho phép đường “read” tự suy ra “write”.

| Tình huống | Đường thử | Điều phải được chặn |
| --- | --- | --- |
| Viewer gọi API admin | `POST /roles/assign` | Không gán role ngoài quyền |
| Owner chỉ có `invoice:read:own` | `PATCH /invoices/{id}` | Không thay đổi amount/status |
| User được đọc một invoice | `POST /exports` với `all=true` | Không xuất toàn bộ dữ liệu tenant |
| Manager tenant A thử đổi user tenant B | `PATCH /tenants/B/users/{id}` | Không thay đổi quyền/tài khoản tenant B |
| User tự sửa `ownerId` trong body | `PUT /documents/{id}` | Không chiếm quyền resource bằng mass assignment |
| User không được impersonate | `POST /sessions/impersonate` | Không tạo delegation/session giả |
| User thiếu `invoice:delete` | `DELETE /invoices/{id}` | Không xóa hay phát sự kiện xóa |

Hãy gọi API trực tiếp trong test bằng credential thực của user; **ẩn nút trên UI không phải kiểm soát phân quyền**. Kiểm tra cả HTTP method khác, endpoint nội bộ, batch operation và đường xử lý bất đồng bộ khi chúng cùng làm một hành động.

## 9. Field-level authorization và rò rỉ thông tin

Đôi khi user được đọc **resource**, nhưng không được xem mọi **field**. Ví dụ Alice được xem ID và tổng tiền hóa đơn nhưng không được xem số tài khoản ngân hàng hoặc mã số thuế nhạy cảm.

Các negative test cần kiểm tra:

- API detail không xuất field nhạy cảm trong JSON và nested objects.
- Query parameter `?fields=bankAccount`, GraphQL selection hoặc gRPC projection không vượt quyền.
- API list, search, export, file download, logs và cache không chứa field mà caller không được xem.
- `totalCount`, pagination, thông báo lỗi và `ETag`/headers không vô tình tiết lộ sự tồn tại của resource ẩn.
- Một trường hợp DENY không lộ khác biệt giữa resource **không tồn tại** và **tồn tại nhưng bị cấm**, nếu policy yêu cầu che giấu bằng 404.

Ví dụ kiểm tra response:

```typescript
const res = await asUser("alice").get("/tenants/A/invoices/INV-A1");
expect(res.status).toBe(200);
expect(res.body).toMatchObject({ id: "INV-A1" });
expect(res.body).not.toHaveProperty("bankAccount");
expect(res.body.customer ?? {}).not.toHaveProperty("taxId");
```

Một tài nguyên được trả `200` không có nghĩa mọi trường là ALLOW. Kiểm tra field-level phải có test dương cho người có quyền đầy đủ, nếu không API luôn bỏ field có thể khiến test âm đạt nhưng làm hỏng chức năng hợp lệ.

## 10. Negative authorization theo ABAC, delegation và context động

Role không phải chiều duy nhất. Với ABAC, decision có thể phụ thuộc:

| Thuộc tính | Cặp ca tối thiểu | Kỳ vọng |
| --- | --- | --- |
| **Membership state** | Active → suspended/removed | Request sau cập nhật bị DENY |
| **Ownership/ACL** | Alice là owner → Bob là owner | ALLOW cũ của Alice mất hiệu lực |
| **Classification** | Public/internal → restricted | Không được dùng quyền đọc thường để xem restricted |
| **Tenant context** | Tenant A → tenant B | Không dùng role scope A trong B |
| **Purpose/approval** | Có ticket hợp lệ → ticket hết hạn | DENY thao tác cần approval |
| **Time window** | Trong giờ được phép → ngoài khung giờ | DENY khi policy hết hạn |
| **Device/risk state** | Device đã đáp ứng → không đáp ứng | Không dùng quyết định ALLOW cũ |
| **Delegation** | On-behalf-of hợp lệ → token sai audience/hết hiệu lực | DENY dù caller service xác thực được |

**Giữ các thuộc tính khác không đổi** để xác định đúng nhân tố gây DENY. Với thời gian, có thể dùng fake clock hoặc injection clock trong test; tránh test dao động theo giờ chạy thật. Với thuộc tính rủi ro hoặc trạng thái thiết bị, sử dụng nguồn fixture có thể kiểm soát, không dựa vào môi trường mạng bất ổn.

### Khi caller là service hoặc worker

Một test quan trọng: Report Service có quyền `invoice:read` với tư cách workload, nhưng effective user Alice chỉ có `read:own`. Report Service yêu cầu `INV-A2` của Bob:

```text
caller_service = report-service    // service credential hợp lệ
effective_user = alice             // user delegation hợp lệ
action = invoice:read
resource = INV-A2 (owner=bob, tenant=A)
expected = DENY
```

Nếu hệ thống chỉ kiểm tra scope của workload rồi trả dữ liệu, đó là lỗi *confused deputy*. Negative test cần kiểm tra **cả hai loại quyền**: quyền service gọi và quyền của user trên tài nguyên. Với job chạy sau khi role/user membership đã bị thu hồi, policy phải quy định có tiếp tục xử lý hay phải kiểm tra lại tại thời điểm thực thi; test theo đúng thời điểm đã định nghĩa.

## 11. Cache, token và quyền vừa bị thu hồi

Các quyết định phân quyền có thể được cache để tăng tốc. Một request Alice từng nhận ALLOW không được tiếp tục ALLOW chỉ vì key cache bỏ qua tenant/owner/action/policy revision.

Ví dụ timeline:

```text
10:00 Alice có invoice:read:own trên INV-A1 → ALLOW (warm cache).
10:01 Admin thu hồi role của Alice; IAM revision tăng từ 41 lên 42.
10:02 Alice gọi lại endpoint với access token vẫn còn hạn.
      Server phải quyết định theo hiệu lực thu hồi đã thiết kế.
      Nếu quyền không còn và SLA đã tới → DENY.
```

Negative test phải đo **khoảng thời gian quyền cũ tồn dư**, không chỉ kiểm tra sau khi xóa toàn bộ cache thủ công. Các ca cần có:

1. Role/membership bị thu hồi nhưng token còn hạn.
2. Resource đổi owner/ACL nhưng cached decision vẫn ALLOW.
3. Cùng resource ID ở hai tenant khác nhau.
4. `read` ALLOW nhưng `export` DENY.
5. Phiên impersonation hết hạn.
6. Cache policy/PIP không sẵn sàng và hệ thống phải fail closed.

Phân biệt **authentication revocation** và **authorization revocation**. Logout hoặc revoke session có thể dẫn tới 401; gỡ permission thường dẫn tới DENY/403 hoặc 404 khi phiên vẫn hợp lệ. Một test chỉ mong 401 sau role removal có thể bỏ sót việc ứng dụng không cập nhật quyền cho user vẫn đăng nhập.

## 12. Kết hợp unit, integration, end-to-end và property-based test

Các tầng có mục đích khác nhau:

| Tầng | Kiểm tra gì? | Giới hạn |
| --- | --- | --- |
| **Policy unit test** | Quy tắc RBAC/ABAC trả ALLOW/DENY đúng với input xác định | Không tự phát hiện bypass tại controller hoặc repository |
| **API integration test** | Middleware, PEP, data query, response, side effect chạy cùng nhau | Có thể chưa phủ hết gateway/message consumer |
| **End-to-end test** | Luồng user/service, tenant, permission, session, cache trong triển khai gần thực tế | Chậm hơn, khó tạo mọi điều kiện biên |
| **Property-based / metamorphic test** | Các bất biến như “đổi sang tenant khác không thể cấp thêm quyền” theo policy | Cần tránh giả định bất biến sai với rule có ngoại lệ |
| **Security regression test** | Mỗi lỗ hổng từng phát hiện có test tái hiện và chặn tái phát | Chỉ bảo vệ được các biến thể đã thiết kế |

### Ví dụ bất biến và phép biến đổi

Với policy minh họa `invoice:read:own`:

- Nếu user không có `read:any` và owner đổi từ Alice sang Bob, request Alice **không thể còn ALLOW**.
- Gỡ một permission mà không thêm grant nào mới **không được làm tăng quyền**, với điều kiện các thuộc tính/policy khác không đổi.
- Đổi tenant của resource trong khi subject không có membership tenant mới **không thể tạo ALLOW**.
- Từ một `ALLOW` của `read` **không được suy ra** `ALLOW` của `update` hoặc `export`.
- Tạo một request có cùng subject/action/resource nhưng delegation đã hết hạn **không thể ALLOW** nếu policy yêu cầu delegation hợp lệ.

Các bất biến là **mệnh đề theo policy cụ thể**, không phải định luật cho mọi policy. Nếu rule cho phép một admin được `read:any` hay cross-tenant support có approval, đầu vào phải phản ánh ngoại lệ đó; nếu không test sẽ báo lỗi giả.

### Đừng để test mirror implementation

Test sau không đủ mạnh:

```typescript
// KHÔNG NÊN: expected lấy từ chính hàm đang kiểm thử.
const actual = await policy.canRead(user, invoice);
const expected = await policy.canRead(user, invoice);
expect(actual).toEqual(expected);
```

Oracle nên đến từ **decision table độc lập**, trường hợp nghiệp vụ được phê duyệt và fixture cố định. Nếu thay đổi policy có chủ đích, hãy cập nhật tài liệu, test và code trong cùng vòng review, không tự sửa expected để test luôn xanh.

## 13. Kiểm thử các đường thực thi khác và tính đồng thời

Một chính sách có thể đúng trong REST controller nhưng thiếu ở đường khác. Khi tài nguyên được truy cập từ nhiều nơi, nên kiểm tra:

- **GraphQL:** đổi ID trong variables, nested resolver, field selection, mutation, batching; không để resolver trả đối tượng khác tenant.
- **gRPC:** service method gọi trực tiếp, không dựa vào việc gateway REST đã kiểm tra.
- **Search/list:** filter của tenant, owner, ACL trước count/pagination, tránh leak metadata.
- **Bulk/export/download:** mỗi phần tử được lọc quyền, file không chứa dữ liệu bị cấm, URL tải file có scope/TTL phù hợp.
- **Message consumer/background job:** caller service identity, source event, subject được ủy quyền, trạng thái quyền tại thời điểm xử lý.
- **WebSocket/subscription:** kiểm tra quyền subscribe và quyền nhận từng luồng sự kiện; đóng/từ chối khi scope bị thu hồi theo chính sách.
- **Repository/DB:** enforce tenant và row-level filters khi bất kỳ đường nào truy cập dữ liệu.

Với thao tác ghi, kiểm tra **TOCTOU** (time-of-check to time-of-use). Nếu user được phép ở lúc kiểm tra nhưng role hoặc owner thay đổi trước commit, hệ thống cần cơ chế transaction, locking, revision hoặc kiểm tra điều kiện lúc ghi để đáp ứng chính sách. Test cạnh tranh nên điều phối hai luồng bằng barrier/test hook có kiểm soát, rồi xác minh trạng thái cuối; không dựa vào một lần chạy may rủi.

## 14. Audit kết quả DENY và phát hiện lỗi test

Để điều tra test FAIL, log bảo mật có thể chứa:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-test-142",
  "actor": { "kind": "user", "id": "alice" },
  "effective_subject": { "kind": "user", "id": "alice" },
  "action": "invoice:read",
  "resource": { "type": "invoice", "requested_id": "INV-A2" },
  "tenant_id": "A",
  "decision": "DENY",
  "reason_code": "OBJECT_PERMISSION_DENIED",
  "policy_version": "invoice-policy-v7",
  "enforcement_point": "invoice-service"
}
```

Thông tin này thuộc **log nội bộ được phân quyền truy cập**. API công khai không nhất thiết tiết lộ resource tồn tại hoặc reason code cụ thể; không ghi raw token, cookie, secret hay dữ liệu khách hàng không cần thiết.

Một negative test thất bại có thể do:

| Hiện tượng | Khả năng cần điều tra |
| --- | --- |
| Kỳ vọng DENY nhưng nhận 200 kèm dữ liệu | Policy bypass hoặc kiểm tra sai subject/tenant/resource |
| Nhận 403 nhưng DB đã thay đổi | Kiểm quyền sau side effect hoặc thiếu transaction |
| Nhận 404 nhưng fixture không tồn tại | Test dương giả; seed/lookup bị sai |
| Nhận 500 trong ca lẽ ra DENY | Implementation lỗi; chưa chứng minh từ chối đúng cách |
| Test lúc đúng lúc sai sau thu hồi role | Cache/invalidation race, replica lag hoặc fixture không cô lập |
| Test chỉ pass qua UI nhưng fail khi gọi API trực tiếp | Phân quyền chỉ nằm ở giao diện |
| Log không có actor/policy version | Khó chứng minh PEP thực thi và quy trách nhiệm |

**Khi phát hiện lỗi cấp quyền:** tạo test tái hiện tối thiểu, xác định chiều bị thiếu (actor, action, resource, tenant, context), sửa điểm thực thi của service và truy vấn, rồi giữ test như hồi quy. Không chỉ thêm điều kiện ở frontend để che endpoint lỗi.

## 15. Checklist trước khi chấp nhận bộ negative authorization test

1. Có **policy oracle** độc lập, test DENY chỉ vi phạm điều kiện phân quyền chủ đích?
2. Có ít nhất hai user cùng tenant, hai tenant, resource có thật và ca ALLOW đối chứng?
3. Mọi action nhạy cảm (read/update/delete/export/role/impersonation) có ca kiểm tra quyền riêng?
4. Có test object-level, field-level, BOLA, cross-tenant và danh sách/search/bulk?
5. Có test service-to-service, on-behalf-of, worker, session/token và quyền bị thu hồi?
6. Có xác minh DB, event/outbox, file export và các tác dụng phụ khi DENY?
7. Có thống nhất 401/403/404 theo contract mà không để lộ resource ẩn?
8. Có kiểm tra cache/revision, chính sách fail closed và thời gian hiệu lực thu hồi?
9. Các test chạy trên fixture cô lập, deterministic, không dùng quyền admin quá rộng và không phụ thuộc production?
10. Bộ test được chạy trong CI và được cập nhật cùng policy khi rule hoặc schema thay đổi?

## 16. Bài tập vận dụng

Một nền tảng SaaS có tenant A/B; Minh là thành viên tenant A có `document:read:own`, Lan có `document:read:any` trong tenant B và `export-service` được phép gọi API tài liệu. Dự án `A-P1` chứa tài liệu `DOC-1` của Minh và `DOC-2` của người khác; tenant B có tài liệu `DOC-3`. Policy cấm export nếu user không có `document:export`. Khi user bị gỡ khỏi dự án, quyền phải được cập nhật theo SLA thu hồi đã xác định.

Hãy thực hiện:

1. Lập ma trận gồm **ít nhất 10 ca DENY** về owner, tenant, action, role, project membership, restricted field, service delegation, token và cache stale; thêm hai ca ALLOW đối chứng.
2. Đối với `GET /documents/DOC-2` của Minh, mô tả cách xác minh fixture tồn tại và cách kiểm tra response 404 che giấu, không lộ field/owner.
3. Với `POST /exports` mang `all=true`, chỉ ra các side effect phải **không** xảy ra khi Minh thiếu quyền export.
4. Với export job khởi tạo trước khi Minh bị gỡ quyền, quy định thời điểm worker phải kiểm tra lại effective user và tenant.
5. Viết một test tích hợp theo phong cách Jest/Vitest xác minh decision và trạng thái DB; nêu ít nhất một test cho service caller có scope hợp lệ nhưng user delegation thiếu quyền.
6. Giải thích cách tạo test không phụ thuộc vào cache warm/cold tình cờ và cách xác nhận revision sau thu hồi quyền.

**Ghi nhớ:** Kiểm thử âm phân quyền có giá trị khi nó cố ý tạo một yêu cầu **hợp lệ về cú pháp và danh tính nhưng sai quyền**, rồi chứng minh server **không cấp quyền, không tiết lộ dữ liệu và không tạo thay đổi trái phép**. Muốn phát hiện lỗi thật, hãy dùng policy độc lập làm oracle, kiểm tra đủ **subject–action–resource–context**, bao phủ tenant/đối tượng/field/chức năng và xác minh cả đường API, dữ liệu, cache, job và audit.
