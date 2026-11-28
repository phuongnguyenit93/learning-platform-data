# Không tiết lộ resource tồn tại khi xử lý lỗi phân quyền

## Mục tiêu bài học

Trong chương **Error handling** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, chúng ta học cách thiết kế phản hồi lỗi sao cho người không có quyền **không suy ra được một tài nguyên cụ thể có tồn tại hay không**. Đây là một phần của phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**, đặc biệt quan trọng với quyền cấp đối tượng (object-level authorization) và cô lập tenant.

Sau bài này, bạn có thể:

- Giải thích vì sao phản hồi lỗi khác nhau có thể làm lộ hóa đơn, hồ sơ, đơn hàng hoặc tài khoản của người khác.
- Lựa chọn có chủ đích giữa **401**, **403** và **404** khi người gọi không được xem sự tồn tại của tài nguyên.
- Tổ chức truy vấn và điểm thực thi phân quyền ở server để kiểm tra quyền **trước khi để lộ thông tin về đối tượng**.
- Nhận diện kênh rò rỉ qua nội dung lỗi, HTTP headers, thời gian đáp ứng, cache, danh sách, API khác và thao tác ghi.
- Thiết kế kiểm thử an toàn cho các trường hợp tài nguyên tồn tại nhưng bị cấm và tài nguyên thực sự không tồn tại.

## 1. Vì sao sự tồn tại của resource cũng là thông tin cần bảo vệ?

Giả sử hệ thống có endpoint:

```http
GET /tenants/tenant-a/invoices/INV-1002
Authorization: Bearer <access-token>
```

Alice có quyền xem hóa đơn `INV-1001` của mình nhưng không được xem hóa đơn `INV-1002` của Bob. Nếu API trả về:

- `404 Not Found` cho một ID không có trong hệ thống;
- `403 Forbidden` cho `INV-1002` do Bob sở hữu;

thì Alice có thể thử nhiều ID và phân biệt được **ID nào thực sự tồn tại**. Dù không đọc được nội dung hóa đơn, Alice vẫn biết một hóa đơn, dự án, tài khoản, bản ghi y tế hoặc đơn hàng nhất định đã được tạo.

Đây là một dạng **rò rỉ thông tin qua sự khác biệt trong phản hồi** (*resource existence disclosure*), thường trở thành tín hiệu hỗ trợ **IDOR/BOLA** (Broken Object Level Authorization), liệt kê đối tượng và suy đoán hoạt động của người khác.

Đối với những tài nguyên mà **sự tồn tại cũng phải được bảo mật**, người gọi không có quyền cần nhìn thấy cùng một kết quả quan sát được cho hai trường hợp:

1. Tài nguyên không tồn tại.
2. Tài nguyên tồn tại nhưng người gọi không được phép biết tới nó.

Ví dụ phản hồi công khai cho cả hai:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: private, no-store

{"error":"NOT_FOUND","message":"Không tìm thấy tài nguyên"}
```

Phản hồi giống nhau **không thay thế việc kiểm tra quyền**. Server vẫn phải xác thực chủ thể, kiểm tra action, tenant và quyền trên đối tượng trước khi trả dữ liệu hoặc thực hiện thay đổi.

## 2. Chọn 401, 403 hay 404 cho đúng ngữ cảnh

| HTTP status | Ý nghĩa chung | Khi nào nên dùng trong API có phân quyền |
| --- | --- | --- |
| **401 Unauthorized** | Thiếu thông tin xác thực hợp lệ cho tài nguyên được bảo vệ | Chưa đăng nhập, access token hết hạn/sai chữ ký/sai audience; yêu cầu có thể được xác thực lại |
| **403 Forbidden** | Đã xác thực nhưng không có quyền thực hiện hành động | Người gọi **được phép biết tài nguyên tồn tại**, song không được sửa, xóa hoặc dùng một chức năng cụ thể |
| **404 Not Found** | Server không tìm thấy tài nguyên, hoặc chủ ý không tiết lộ tài nguyên bị cấm | Không có tài nguyên **hoặc** tài nguyên bị che giấu khỏi người gọi theo chính sách |
| **200/204** | Thao tác được chấp nhận và xử lý thành công | Chỉ sau khi toàn bộ điều kiện phân quyền phù hợp đã đạt |

Trong HTTP, server **có thể trả 404 thay cho 403** nếu muốn che giấu sự tồn tại của tài nguyên bị cấm. Đây là **lựa chọn chính sách**, không phải quy tắc “luôn biến mọi lỗi phân quyền thành 404”.

Hai ví dụ cho thấy cần phân biệt:

- **Hồ sơ cá nhân của Bob:** Alice không được biết hồ sơ có tồn tại. `GET /profiles/bob-private` nên cho cùng một `404` như hồ sơ không tồn tại.
- **Dự án công khai mà Alice có quyền xem:** Alice thấy dự án nhưng không có quyền chỉnh sửa. `PATCH /projects/public-42` có thể trả `403` vì sự tồn tại của dự án đã được công khai; phản hồi `403` giúp client hiểu mình thiếu quyền chỉnh sửa.

Với endpoint cần xác thực, yêu cầu **chưa được xác thực** thường được trả `401` trước khi truy cập metadata của tài nguyên; điều này phải nhất quán cho các ID. Nếu mỗi ID đưa ra một mã lỗi khác nhau trước khi xác thực, API đã tạo kênh dò tồn tại. Kiểm tra authentication phải độc lập với việc ID có tồn tại hay không.

**Nguyên tắc thiết kế:** xác định rõ **ai được biết tài nguyên tồn tại**, trước khi chọn mã lỗi. Không để framework, ORM hoặc mã nguồn vô tình quyết định hộ chính sách này.

## 3. Định nghĩa chính sách che giấu theo chủ thể và tài nguyên

Đầu vào của một quyết định phân quyền gồm:

| Thành phần | Ví dụ | Điều kiện cần đánh giá |
| --- | --- | --- |
| **Subject** | Alice trong tenant A, hoặc service đang gọi thay Alice | Chủ thể đã được xác thực? Có membership và quyền hợp lệ? |
| **Action** | `invoice:read`, `invoice:update`, `invoice:export` | Được phép thực hiện hành động nào? |
| **Resource** | Hóa đơn `INV-1002` thuộc tenant A, owner Bob | Có được xem sự tồn tại, nội dung và những trường cụ thể không? |
| **Context** | Tenant đang hoạt động, trạng thái hóa đơn, quan hệ owner, thời gian | Có điều kiện nghiệp vụ hoặc giới hạn ABAC nào áp dụng? |

Một chính sách thực tế có thể quy định:

1. Người dùng ngoài tenant: không được biết tài nguyên thuộc tenant đó tồn tại → **404**.
2. Người dùng trong tenant nhưng không có quyền xem hóa đơn của Bob: không được biết hóa đơn riêng tư của Bob tồn tại → **404**.
3. Người dùng được chia sẻ quyền đọc, nhưng thiếu quyền cập nhật: có thể biết hóa đơn tồn tại → **403** khi cập nhật.
4. Quản trị viên được cấp quyền kiểm tra hoặc hỗ trợ: có thể nhận thông tin lỗi cụ thể hơn trong **kênh có kiểm soát**, theo chính sách và nhu cầu kiểm toán.

**RBAC** xác định quyền theo vai trò (ví dụ `billing-admin`); **ABAC** kiểm tra thuộc tính tenant, trạng thái, phòng ban; **object-level authorization** xác định quyền đối với từng hóa đơn. Các cơ chế phải cùng áp dụng trên **đúng đối tượng**, không chỉ dựa vào quyền truy cập route.

### Cây quyết định cho một lần đọc tài nguyên riêng tư

```mermaid
flowchart TD
    A[Nhận GET theo resource ID] --> B{Credential hợp lệ?}
    B -- Không --> U[401 nhất quán]
    B -- Có --> C[Xác định chủ thể và tenant đáng tin]
    C --> D{Có thể xem tài nguyên trong phạm vi này?}
    D -- Không --> N[404 chung]
    D -- Có --> E[Truy vấn đã giới hạn tenant và quyền đối tượng]
    E --> F{Có bản ghi được phép xem?}
    F -- Không --> N
    F -- Có --> G[200 với các trường được phép]
```

Phạm vi “được phép xem” có thể được quyết định bằng lọc truy vấn, policy engine (PDP), membership và quan hệ sở hữu. Phần quan trọng là chỉ tiết lộ dữ liệu khi **Policy Enforcement Point (PEP)** tại server đã xác nhận quyền. Hệ thống thiếu thông tin đáng tin cậy để quyết định phải **từ chối mặc định** (*fail closed*).

## 4. Sai lầm thường gặp: lấy tài nguyên trước rồi để lộ lý do

Đoạn pseudocode sau tạo một oracle giúp người dùng dò ID:

```typescript
// KHÔNG NÊN: trả mã lỗi khác nhau theo trạng thái tồn tại.
const invoice = await db.invoices.findById(request.params.invoiceId);
if (!invoice) {
  return response.status(404).json({ error: "NOT_FOUND" });
}

if (invoice.tenantId !== currentUser.tenantId ||
    invoice.ownerId !== currentUser.id) {
  return response.status(403).json({ error: "INVOICE_ACCESS_DENIED" });
}
```

Người gọi biết ID hợp lệ vì `403` chỉ xuất hiện khi có bản ghi. Việc trả thêm `ownerId`, tên tenant, tên người dùng hay thông điệp như “Bạn không phải người sở hữu hóa đơn này” làm tình hình nghiêm trọng hơn.

Một hướng tốt hơn là **lọc ngay trong truy vấn** theo cả tenant và quyền đối tượng. Với quyền đọc hóa đơn do mình sở hữu:

```sql
SELECT id, amount, status
FROM invoices
WHERE id = $1
  AND tenant_id = $2
  AND owner_id = $3;
```

Nếu không có hàng nào, handler không cần phân biệt “ID không tồn tại”, “thuộc tenant khác” hay “thuộc người khác”. Chỉ cần trả `404` chung. Các tham số tenant và user phải đến từ **ngữ cảnh được xác thực và ủy quyền**, không tin trực tiếp header hoặc field do client tự khai.

## 5. Ví dụ triển khai API an toàn

Ví dụ TypeScript dưới đây minh họa một API đọc hóa đơn có hai quyền: `invoice:read:any` cho phép xem các hóa đơn trong tenant và `invoice:read:own` chỉ cho phép xem hóa đơn do chính người dùng sở hữu. Hàm `requireAuthenticatedUser` là middleware/thư viện đã kiểm tra token hợp lệ (issuer, audience, chữ ký và thời hạn) và trả lại `userId` đáng tin cậy.

```typescript
type UserIdentity = { userId: string };
type Permission = "invoice:read:any" | "invoice:read:own";

function hiddenNotFound(res: HttpResponse) {
  return res.status(404)
    .set("Cache-Control", "private, no-store")
    .json({
      error: "NOT_FOUND",
      message: "Không tìm thấy tài nguyên"
    });
}

async function getInvoice(req: HttpRequest, res: HttpResponse) {
  // Thiếu hoặc sai credential -> 401; không tra ID trước bước này.
  const user: UserIdentity = await requireAuthenticatedUser(req);
  const { tenantId, invoiceId } = req.params;

  // Xác minh membership từ nguồn có thẩm quyền.
  const membership = await memberships.findActive(user.userId, tenantId);
  if (!membership) return hiddenNotFound(res);

  const permissions: ReadonlySet<Permission> = membership.permissions;
  const canReadAny = permissions.has("invoice:read:any");
  const canReadOwn = permissions.has("invoice:read:own");
  if (!canReadAny && !canReadOwn) return hiddenNotFound(res);

  // Lọc theo tenant VÀ phạm vi quyền ngay tại tầng truy vấn.
  const invoice = await db.oneOrNone(
    `SELECT id, amount, status
     FROM invoices
     WHERE id = $1 AND tenant_id = $2
       AND ($3::boolean OR ($4::boolean AND owner_id = $5))`,
    [invoiceId, tenantId, canReadAny, canReadOwn, user.userId]
  );

  // Không thể phân biệt ID vắng mặt với ID tồn tại nhưng bị che giấu.
  if (!invoice) return hiddenNotFound(res);

  return res.status(200)
    .set("Cache-Control", "private, no-store")
    .json({
      id: invoice.id,
      amount: invoice.amount,
      status: invoice.status
    });
}
```

Các điểm then chốt:

- **Authentication trước:** endpoint yêu cầu đăng nhập không xác thực token dựa trên việc có bản ghi hay không.
- **Tenant membership đáng tin:** việc client đưa `tenantId` vào URL không có nghĩa người dùng là thành viên tenant đó.
- **Phân quyền gắn với truy vấn:** kết quả rỗng đồng nhất cho trường hợp không tồn tại, sai tenant, sai owner.
- **Field-level control:** chỉ chọn và trả các trường được phép hiển thị.
- **Phản hồi thống nhất:** cùng status/body và chính sách cache cho các trường hợp bị che giấu.

Ví dụ trên sử dụng quyền của người dùng trực tiếp. Với kiến trúc nhiều service, service sở hữu dữ liệu còn phải xác thực **caller workload**, audience của service token, scope hành động và ngữ cảnh **on-behalf-of** trước khi cho đọc. Không được cho một service dùng đặc quyền hệ thống để vượt quyền của người dùng mà service đó phục vụ.

**Giới hạn:** “cùng mã 404 và cùng body” chưa bảo đảm chống mọi kênh suy luận. Độ trễ, cache, hành vi API khác hoặc dữ liệu được lọc không thống nhất vẫn có thể làm lộ sự tồn tại.

## 6. Những kênh tiết lộ cần kiểm soát

### 6.1. Nội dung lỗi và HTTP headers

Hai trường hợp cùng trả `404` nhưng payload khác nhau vẫn là rò rỉ:

```json
{"error":"RESOURCE_MISSING"}
{"error":"RESOURCE_FORBIDDEN","resourceType":"invoice"}
```

Cần đồng nhất nội dung công khai, HTTP status, cấu trúc lỗi và header liên quan cho các trường hợp **được quy định phải che giấu**. Tránh đưa vào body các giá trị `ownerId`, `tenantId`, trạng thái nội bộ hoặc ID thực của bản ghi.

Kiểm tra các header có thể vô tình khác nhau: `Content-Length`, `ETag`, `Last-Modified`, `Location`, `Allow`, `WWW-Authenticate` và cache headers. Không phải header nào cũng phải xuất hiện trên mọi status: chẳng hạn `WWW-Authenticate` thuộc đường xử lý `401`; điều quan trọng là **cùng một loại lỗi che giấu** không có dấu hiệu phân biệt ẩn.

### 6.2. Thời gian phản hồi

Nếu ID không tồn tại trả `404` trong 5 ms, nhưng ID tồn tại mà bị cấm chạy thêm nhiều bước rồi mới trả `404` trong 200 ms, kẻ tấn công có thể đo lặp lại để suy đoán.

Các biện pháp hợp lý gồm thống nhất luồng xử lý khi có thể; dùng truy vấn đã giới hạn quyền; tránh gọi dịch vụ phụ chỉ khi tồn tại; đo độ trễ theo nhiều mẫu trong điều kiện phù hợp. **Không thể bảo đảm mọi request mất thời gian chính xác như nhau**, và không nên chèn sleep cố định như một biện pháp bảo mật chính.

### 6.3. Cache và CDN

`404` là loại phản hồi có thể bị cache trong một số cấu hình. Nếu cache dùng chung không phân biệt user/tenant, một đáp ứng hoặc metadata có thể được phục vụ sai phạm vi.

Đối với API chứa dữ liệu riêng tư và quyết định phân quyền theo user/tenant, sử dụng chính sách cache phù hợp, ví dụ `Cache-Control: private, no-store`, và cấu hình CDN không cache các phản hồi cá nhân hóa ngoài ý muốn. Nếu có cache có kiểm soát, khóa cache phải xét đúng phạm vi user/tenant/policy; phải xử lý quyền thay đổi và làm mất hiệu lực dữ liệu.

### 6.4. Các HTTP method và API liên quan

Không chỉ kiểm tra `GET`:

| Bề mặt | Ví dụ rò rỉ | Điều cần bảo đảm |
| --- | --- | --- |
| `HEAD` | Header khác giữa ID tồn tại bị cấm và ID không tồn tại | Quy tắc che giấu tương ứng với `GET` |
| `PATCH` / `PUT` / `DELETE` | “Không có quyền sửa bản ghi hiện có” khác với “Không tìm thấy” | Chính sách response nhất quán; kiểm quyền trước thay đổi dữ liệu |
| API tìm kiếm hoặc danh sách | `totalCount` chứa cả hóa đơn không có quyền xem | Lọc quyền trước khi tính count, phân trang và trả danh sách |
| API bulk/export | Trả riêng ID “tồn tại nhưng cấm” | Không tiết lộ từng ID ngoài phạm vi được phép |
| GraphQL | Trường `errors[].extensions.code` phân biệt forbidden/not found | Chuẩn hóa lỗi và dữ liệu theo chính sách API |
| gRPC | `PERMISSION_DENIED` khi tồn tại, `NOT_FOUND` khi vắng mặt | Chọn status nhất quán nếu sự tồn tại phải được giấu |
| WebSocket / message consumer | Ack/Nack hoặc sự kiện tiết lộ record tồn tại | Áp dụng chính sách tương tự tại mỗi điểm vào |

Với thao tác ghi, không được “giấu bằng 404” **sau khi đã sửa dữ liệu**. Hãy bảo đảm điều kiện phân quyền được kiểm tra trong transaction hoặc cập nhật có điều kiện, ví dụ `UPDATE ... WHERE id = ? AND tenant_id = ? AND owner_id = ? RETURNING id`, để tránh lỗi đua giữa kiểm tra và thao tác.

### 6.5. Không nhất quán giữa các endpoint

`GET /invoices/INV-1002` có thể trả `404` đúng cách, nhưng `GET /invoices?search=INV-1002` trả kết quả đếm bằng 1; hoặc `GET /users/bob/invoices` liệt kê ID tương ứng. Một hệ thống chỉ bảo vệ một endpoint vẫn có nguy cơ rò rỉ qua endpoint còn lại.

Chính sách quyền xem tồn tại nên được áp dụng nhất quán qua REST, GraphQL, export, tìm kiếm, báo cáo, cache, background job và giao diện quản trị. Những dữ liệu công khai hoặc dữ liệu đã được tổng hợp theo quyền hợp lệ cần có quy tắc rõ ràng riêng.

## 7. Thiết kế log, audit và khả năng hỗ trợ vận hành

Người dùng nhận phản hồi chung, nhưng người vận hành cần đủ dữ liệu để tìm nguyên nhân:

```text
Public response:
  404 {"error":"NOT_FOUND","message":"Không tìm thấy tài nguyên"}

Restricted audit event:
  action=invoice:read
  decision=DENY
  reason=OBJECT_PERMISSION_DENIED
  actor=user-17
  tenant=tenant-a
  resource_ref=INV-1002
  correlation_id=req-7f2
  policy_version=2026-11
```

Chi tiết kiểm toán chỉ phục vụ **kênh tin cậy được kiểm soát truy cập**. Không đưa `reason` nội bộ vào lỗi công khai; không log access token, secret hoặc nội dung tài nguyên nhạy cảm khi không cần thiết. Có thể sử dụng mã tham chiếu, giới hạn quyền xem log, chính sách lưu trữ và che dữ liệu theo yêu cầu bảo mật.

Khi chính sách hoặc dịch vụ kiểm tra membership không sẵn sàng, không được mặc định cho phép truy cập. API có thể trả lỗi dịch vụ thích hợp (`5xx`) và ghi rõ sự cố kiểm tra quyền trong log nội bộ. Việc trả cùng `404` cho mọi lỗi vận hành có thể che khuất sự cố và khiến client không thể xử lý đúng.

## 8. Ma trận kiểm thử để phát hiện rò rỉ tồn tại

Chuẩn bị ba hóa đơn:

- `INV-A`: tồn tại trong tenant A, do Alice sở hữu.
- `INV-B`: tồn tại trong tenant A, do Bob sở hữu và không chia sẻ cho Alice.
- `INV-C`: tồn tại trong tenant B, không thuộc tenant A.
- `INV-NONE`: ID không tồn tại.

| Tình huống | Kết quả kỳ vọng khi kiểm tra với Alice |
| --- | --- |
| Alice yêu cầu `INV-A` trong tenant A | `200`, chỉ các trường được phép |
| Alice yêu cầu `INV-B` trong tenant A | `404` chung nếu Bob không cho xem sự tồn tại |
| Alice yêu cầu `INV-C` từ ngữ cảnh tenant A | `404` chung |
| Alice yêu cầu `INV-NONE` trong tenant A | `404` có body và headers công khai tương ứng với hai trường hợp bị che giấu |
| Alice thử `HEAD` cùng các ID | Không có header/status làm lộ ID bị che giấu |
| Alice tìm kiếm hoặc liệt kê hóa đơn | Chỉ trả đối tượng được phép; count không tính đối tượng bị cấm |
| Alice thử export/bulk với `INV-B` và `INV-NONE` | Không có lỗi theo ID giúp phân biệt hai trường hợp |
| Request không có token hoặc token không hợp lệ | `401` nhất quán, không phụ thuộc ID |
| Bob được cấp quyền đọc `INV-B` | `200` khi đầy đủ điều kiện hợp lệ |
| Alice có quyền đọc dự án công khai nhưng không có quyền sửa | `403` có thể hợp lệ cho thao tác sửa nếu sự tồn tại là thông tin được công khai |
| Policy service lỗi hoặc không xác minh được quyền | Không trả dữ liệu; sự cố được ghi nhận để điều tra |

### Ví dụ kiểm thử tích hợp (pseudocode)

```typescript
const hiddenTargets = [
  "INV-B",     // Có thật, khác owner
  "INV-C",     // Có thật, khác tenant
  "INV-NONE"   // Không tồn tại
];

const responses = [];
for (const invoiceId of hiddenTargets) {
  responses.push(await apiAsAlice.get(
    `/tenants/tenant-a/invoices/${invoiceId}`
  ));
}

for (const response of responses) {
  expect(response.status).toBe(404);
  expect(response.body).toEqual({
    error: "NOT_FOUND",
    message: "Không tìm thấy tài nguyên"
  });
  expect(response.headers["cache-control"])
    .toBe("private, no-store");
}

// So sánh các header liên quan, endpoint HEAD, search và export
// trong các kiểm thử riêng. Đo latency nhiều mẫu nếu có threat model.
```

Khi kiểm thử thời gian, cần đo nhiều lần với cùng môi trường để nhận diện **chênh lệch có hệ thống**, không đưa ra kết luận từ một phép đo vì nhiễu mạng và tải hệ thống. Tập trung vào những điểm khiến người không có quyền suy ra trạng thái nội bộ.

## 9. Những giới hạn và biện pháp bổ trợ

**Che giấu sự tồn tại** là một phần của phân quyền, không bảo đảm có thể che mọi dữ kiện khi hệ thống vốn công khai metadata. Ví dụ ID được xuất hiện trong URL công khai, thông báo email được gửi đến nhiều người hoặc thống kê công khai có thể bộc lộ sự tồn tại bằng kênh khác. Cần xác định rõ dữ liệu nào thực sự bí mật và các bề mặt nào cần che giấu.

Các biện pháp hỗ trợ gồm:

- **ID khó đoán**, rate limiting và giám sát hành vi liệt kê để giảm khả năng thử hàng loạt; chúng **không thay thế** kiểm quyền từng đối tượng.
- **Ràng buộc tenant và object** trong mọi truy vấn, đặc biệt với data export, phân trang, count và background job.
- **Quyền tối thiểu và cập nhật quyền kịp thời:** không dựa mãi vào cache permission khi membership bị thu hồi.
- **Thông điệp lỗi nhất quán** với từng chính sách tiết lộ; thông tin chẩn đoán chi tiết chỉ đi vào audit bị giới hạn quyền.
- **Kiểm tra đa đường truy cập:** REST, GraphQL, gRPC, công cụ nội bộ và các API quản trị có cùng dữ liệu.

## 10. Bài tập vận dụng

Một hệ thống lưu hồ sơ tuyển dụng có API `GET /applications/{id}`. Nhà tuyển dụng chỉ được xem hồ sơ thuộc các vị trí mình phụ trách. Hiện tại, API trả `404` cho ID không tồn tại, `403` cho hồ sơ vị trí khác, còn tìm kiếm `/applications?query={id}` lại trả `total=1` khi tìm đúng ID.

Hãy thiết kế lại theo các bước:

1. Xác định subject, action, resource, context và mức độ cần bảo vệ sự tồn tại hồ sơ.
2. Quy định khi nào trả `401`, `403`, `404` cho endpoint.
3. Đề xuất điều kiện lọc truy vấn theo recruiter, vị trí và tenant trước khi đếm kết quả.
4. Chỉ ra các dữ liệu trong body/header/search/latency có thể gây rò rỉ.
5. Lập các ca kiểm thử so sánh ID tồn tại bị cấm và ID thực sự không tồn tại.

**Kết luận cần nhớ:** Khi người gọi không có quyền **biết** một resource tồn tại, cả tình huống **không tồn tại** và **tồn tại nhưng bị che giấu** phải được xử lý thống nhất ở mọi bề mặt có thể quan sát. Sự an toàn đến từ **phân quyền đúng ở server theo subject–action–resource–context**, lọc dữ liệu theo tenant/đối tượng, phản hồi lỗi có chủ đích và kiểm thử các kênh rò rỉ phụ.
