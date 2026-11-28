# 401 so với 403: phân biệt lỗi xác thực và lỗi phân quyền

Một API quản lý tài liệu nhận yêu cầu đọc tài liệu từ người dùng. Khi yêu cầu không thành công, server cần trả **401 Unauthorized**, **403 Forbidden** hay một trạng thái khác? Nếu chọn sai, client có thể liên tục yêu cầu đăng nhập lại dù người dùng đã có danh tính hợp lệ, che mất lỗi phân quyền, hoặc vô tình tiết lộ rằng một tài liệu riêng tư đang tồn tại.

Trong chương **Error handling** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài học này giải thích cách chọn và xử lý hai mã HTTP dựa trên **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Ví dụ áp dụng RBAC, ABAC, quyền theo đối tượng và tenant, thực thi ở server, kiểm toán và kiểm thử truy cập trái phép.

## 1. Sự khác nhau cốt lõi

| Mã HTTP | Ý nghĩa theo giao thức | Tình huống thường gặp trong API có xác thực |
|---|---|---|
| **401 Unauthorized** | Yêu cầu thiếu thông tin xác thực hợp lệ cho tài nguyên được bảo vệ; server đưa ra thử thách xác thực (*authentication challenge*) | Chưa gửi access token; token sai, hết hạn, bị thu hồi hoặc không thể xác thực |
| **403 Forbidden** | Server đã hiểu yêu cầu nhưng từ chối thực hiện | Danh tính đã xác thực, nhưng chủ thể không đủ quyền thực hiện action trên tài nguyên/ngữ cảnh hiện tại |
| **404 Not Found** | Không tìm thấy biểu diễn của tài nguyên, hoặc server không muốn tiết lộ sự tồn tại | Đối tượng không tồn tại; hoặc chính sách chọn che giấu đối tượng riêng tư khỏi người gọi không có quyền |

**Công thức thực hành cho một API bảo vệ bằng Bearer token:**

- Chưa thể xác thực danh tính bằng thông tin hợp lệ → **401**.
- Danh tính hợp lệ nhưng quyết định cấp quyền là *deny* → **403**, hoặc **404** khi cần không tiết lộ sự tồn tại của tài nguyên.
- Danh tính và quyền đều hợp lệ → tiếp tục xử lý; kết quả nghiệp vụ sau đó vẫn có thể là 400, 404, 409 hoặc lỗi khác.

Tên **“401 Unauthorized”** có tính lịch sử, dễ gây hiểu nhầm: trong cách dùng phổ biến ngày nay, nó diễn đạt vấn đề **authentication**; còn **403 Forbidden** thường biểu thị vấn đề **authorization**. Tuy vậy, theo HTTP, 403 là từ chối thực hiện yêu cầu nói chung và không nhất thiết chỉ áp dụng khi một người dùng đã đăng nhập. Quy tắc “401 khi thiếu xác thực, 403 khi thiếu quyền” là **quy ước thực tiễn phù hợp cho API có xác thực**, không phải định nghĩa duy nhất của mọi tình huống 403.

## 2. Xác thực trước, phân quyền sau

Một quyết định truy cập cần các thông tin sau:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Subject** | Ai đang thực hiện? | `user-17`, tài khoản dịch vụ, trạng thái phiên |
| **Action** | Hành động nào được yêu cầu? | `document:read`, `document:delete` |
| **Resource** | Đối tượng nào bị tác động? | Tài liệu `doc-42`, có `owner_id`, `tenant_id` |
| **Context** | Điều kiện nào đang áp dụng? | Tenant hiện hành, membership active, môi trường, mức xác thực |

Authentication phải xác định chủ thể từ bằng chứng tin cậy: session cookie hợp lệ, Bearer token đã xác minh chữ ký/issuer/audience/hạn dùng, hoặc cơ chế được hệ thống hỗ trợ. **Không coi `userId`, `role` hay `tenantId` được gửi từ body hoặc header tự do là bằng chứng xác thực.**

Sau đó, authorization xét quyền trên **hành động và tài nguyên cụ thể**. Ví dụ, người A đã đăng nhập và có vai trò editor ở tenant X chưa chắc được xóa tài liệu của người B tại tenant X; họ càng không tự có quyền ở tenant Y. Đây là nơi chính sách RBAC/ABAC, quyền sở hữu, ranh giới tenant và trạng thái bản ghi được đánh giá.

~~~mermaid
flowchart TD
    A[Nhận request] --> B{Thông tin xác thực hợp lệ?}
    B -->|Không| C[401 + authentication challenge]
    B -->|Có| D[Áp dụng chính sách action / resource / context]
    D -->|Cho phép| E[Thực hiện nghiệp vụ]
    D -->|Từ chối| F{Cần che sự tồn tại của đối tượng?}
    F -->|Có| G[404 Not Found]
    F -->|Không| H[403 Forbidden]
~~~

Sơ đồ này là quy tắc phân loại lỗi truy cập, không phải lý do để luôn trả 200 khi được cấp quyền: tài nguyên vẫn có thể không tồn tại, dữ liệu đầu vào có thể sai, hoặc trạng thái nghiệp vụ có xung đột.

## 3. Khi nào trả 401 Unauthorized?

### 3.1. Các trường hợp phổ biến

API yêu cầu Bearer token có thể trả 401 khi:

1. Không có header `Authorization` cho tài nguyên yêu cầu xác thực.
2. Token không hợp lệ, sai chữ ký, bị chỉnh sửa, hết hạn hoặc chưa đến thời điểm được dùng.
3. Token có issuer hoặc audience không đúng với API.
4. Token bị thu hồi theo cơ chế kiểm tra thu hồi của hệ thống.
5. Thông tin xác thực được cung cấp không được server chấp nhận cho tài nguyên yêu cầu.

Ví dụ **không gửi thông tin xác thực**:

~~~http
GET /api/v1/documents
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required."
}
~~~

Trong HTTP, phản hồi **401 phải có header `WWW-Authenticate`** chứa ít nhất một challenge có thể áp dụng cho tài nguyên được yêu cầu. Với Bearer, `Bearer realm="documents-api"` thông báo phương thức xác thực mà client có thể sử dụng. `Content-Type: application/problem+json` ở đây là một định dạng thân lỗi tùy chọn theo chuẩn Problem Details; việc dùng định dạng này không thay thế yêu cầu về header HTTP.

Ví dụ **token đã gửi nhưng không còn hợp lệ**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Cache-Control: no-store
~~~

Với cơ chế Bearer theo RFC 6750, `invalid_token` giúp client hiểu vấn đề ở **tính hợp lệ của token**. Tùy chính sách, nên tránh đưa chi tiết nội bộ vào `error_description`, ví dụ thuật toán xác minh, cấu trúc token hoặc dữ liệu định danh nhạy cảm. Khi request **không có thông tin xác thực nào**, không cần thêm `error="invalid_token"` một cách máy móc.

### 3.2. 401 không có nghĩa chỉ cần “nhấn đăng nhập lại”

Client có thể xử lý 401 bằng cách:

- Đưa người dùng tới luồng đăng nhập nếu chưa có phiên.
- Nếu access token hết hạn và có refresh token hợp lệ, thử refresh **một lần theo chính sách**, rồi gửi lại request phù hợp.
- Nếu refresh thất bại, yêu cầu xác thực lại thay vì lặp vô hạn.

Đối với request gây thay đổi dữ liệu, việc tự động gửi lại sau refresh phải bảo đảm an toàn trước trùng lặp, ví dụ sử dụng idempotency key khi thích hợp. **401 không mặc định cho phép client retry vô hạn.**

Với ứng dụng sử dụng session cookie, 401 vẫn thường được dùng khi phiên không hợp lệ. Tuy nhiên cần xem xét cách thể hiện authentication challenge tương thích với HTTP và kiến trúc xác thực của ứng dụng; nhiều ứng dụng web truyền thống dùng redirect đến trang đăng nhập. Đối với API trả JSON, không nên vô tình thay phản hồi 401 bằng trang HTML đăng nhập có HTTP 200 khiến client xử lý sai.

## 4. Khi nào trả 403 Forbidden?

403 phù hợp khi server đã xác định người gọi và **chính sách từ chối hành động**. Một số ví dụ:

| Chủ thể và hành động | Lý do từ chối | Kết quả thường dùng |
|---|---|---|
| Reader gọi API xuất toàn bộ dữ liệu, cần role admin | RBAC không đủ quyền | 403 |
| Editor cố xóa tài liệu đã khóa không cho xóa | ABAC/trạng thái không đáp ứng | 403, hoặc 409 nếu đó là xung đột trạng thái nghiệp vụ có thể công khai |
| Nhân viên chỉ có `invoice:read` gọi `invoice:approve` | Thiếu scope/action permission | 403 |
| Thành viên đã bị thu hồi quyền tenant nhưng session vẫn hợp lệ | Không còn membership/role cần thiết | 403 hoặc 404 tùy chính sách che giấu tài nguyên |
| Người dùng đã đăng nhập cố truy cập phần cấu hình quản trị của tổ chức | Không có quyền vào chức năng | 403 |

Phản hồi 403 ví dụ:

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "You do not have permission to perform this action."
}
~~~

Không nên chuyển mọi 403 thành 401 chỉ để client hiển thị cửa sổ đăng nhập: đăng nhập lại bằng **cùng danh tính và quyền** không làm cho một hành động bị cấm trở thành hợp lệ. Nếu chính sách cho phép người dùng yêu cầu thêm quyền, UI có thể hướng dẫn họ liên hệ người quản trị hoặc thực hiện quy trình xin quyền.

### 4.1. Bearer `insufficient_scope`

Khi Bearer token đã hợp lệ nhưng thiếu scope cho endpoint, RFC 6750 quy định trường lỗi **`insufficient_scope`** và thường dùng 403. Tùy trường hợp, server có thể gửi:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="documents-api", error="insufficient_scope"
Cache-Control: no-store
~~~

Challenge trên 403 có thể giúp một OAuth client hiểu cần xin quyền bổ sung. Tham số `scope` trong phản hồi là tùy chọn; **không tiết lộ danh sách quyền nhạy cảm** nếu việc công bố nó giúp suy đoán tài nguyên hoặc chính sách nội bộ. Không trộn `invalid_token` với `insufficient_scope`: một cái nói về token không hợp lệ, cái còn lại nói về quyền hạn của token hợp lệ.

### 4.2. Kiểm tra quyền phải diễn ra tại server

Che nút “Xóa”, chặn route ở frontend hoặc giấu tên tài nguyên khỏi UI chỉ là hỗ trợ trải nghiệm. Người dùng vẫn có thể tự gọi API. Mọi hành động cần kiểm tra permission ở tầng backend/service/repository hoặc một cơ chế thực thi quyền tương đương đã được kiểm soát.

Ví dụ, một role `editor` có thể sửa tài liệu của chính mình nhưng không sửa tài liệu của người khác. Khi trả 403, kết quả phải xuất phát từ **chính sách cấp quyền thực tế**, không phải so sánh tên role trong mã frontend.

## 5. Vì sao đôi khi 404 tốt hơn 403?

Một API trả về **403** cho ID tài liệu tồn tại và **404** cho ID không tồn tại có thể trở thành **oracle kiểm tra sự tồn tại**: kẻ tấn công thử các ID và suy ra đâu là bản ghi có thật dù không xem được nội dung.

HTTP cho phép server trả **404** thay cho 403 khi muốn giấu sự tồn tại của tài nguyên bị cấm. Ví dụ:

- `GET /tenants/t-a/documents/doc-private` với tài liệu bí mật ở tenant khác → **404**.
- ID tài liệu thật sự không tồn tại → **404**.
- User đã xác thực nhưng thiếu quyền vào **chức năng** báo cáo quản trị chung, không liên quan sự tồn tại của bản ghi bí mật → **403** có thể rõ nghĩa hơn.

Điều cần lưu ý là **404 không cấp quyền** và không sửa được lỗ hổng IDOR/BOLA. Nó chỉ che chi tiết từ kết quả trả về. Query vẫn phải giới hạn bằng tenant, membership, ownership, policy và trạng thái. Cần tránh rò rỉ qua response body, độ trễ khác biệt có thể khai thác, phân trang, count, audit hiển thị cho khách hoặc cache.

Chọn quy ước 403/404 dựa trên mô hình dữ liệu và mức nhạy cảm, áp dụng nhất quán ở các endpoint. Đừng trả 404 một cách tùy tiện cho mọi lỗi quyền nếu người dùng cần biết rằng chức năng yêu cầu một role nhất định.

## 6. Ví dụ API nhiều tenant: kết hợp 401, 403 và 404

Giả sử mỗi tài liệu có `tenantId`, `ownerId`, `visibility`; bảng membership lưu role và trạng thái active. Chính sách ví dụ:

- Truy cập API phải có Bearer token hợp lệ.
- Đọc tài liệu yêu cầu token có scope `documents:read`.
- Chủ thể phải là thành viên **active** của tenant chứa tài liệu.
- Admin tenant đọc được tài liệu chưa xóa trong tenant.
- Chủ sở hữu đọc được tài liệu riêng tư của mình.
- Thành viên active đọc được tài liệu có `visibility = tenant`.
- Một document ID thuộc tenant khác phải không xuất hiện với người gọi.

Hãy tách ba lớp xử lý:

~~~typescript
type Principal = {
  userId: string;
  scopes: string[]; // Được xác minh từ token/authorization server
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  title: string;
};

interface DocumentRepository {
  findReadable(args: {
    userId: string;
    tenantId: string;
    documentId: string;
  }): Promise<Document | null>;
}

// Hàm minh họa: authenticateBearer xác minh chữ ký,
// issuer, audience, expiry và cơ chế thu hồi nếu được áp dụng.
async function getDocument(
  bearerToken: string | null,
  requestedTenantId: string,
  requestedDocumentId: string,
  repo: DocumentRepository
) {
  const principal: Principal | null =
    await authenticateBearer(bearerToken);

  if (!principal) {
    return {
      status: 401,
      headers: {
        "WWW-Authenticate": 'Bearer realm="documents-api"',
        "Cache-Control": "no-store"
      },
      body: { code: "AUTH_REQUIRED" }
    };
  }

  if (!principal.scopes.includes("documents:read")) {
    return {
      status: 403,
      headers: { "Cache-Control": "no-store" },
      body: { code: "INSUFFICIENT_PERMISSION" }
    };
  }

  const document = await repo.findReadable({
    userId: principal.userId,
    tenantId: requestedTenantId,
    documentId: requestedDocumentId
  });

  if (!document) {
    // Bao gồm: không tồn tại, khác tenant, hết quyền, ẩn/xóa.
    // Không phân biệt các trường hợp này trong phản hồi công khai.
    return { status: 404, body: { code: "NOT_FOUND" } };
  }

  return { status: 200, body: document };
}
~~~

**Quan trọng:** `requestedTenantId` lấy từ URL là **giá trị do client lựa chọn**, không tự trở thành quyền truy cập. Repository phải thực sự xác minh người gọi có membership active trong tenant đó và tài liệu thuộc chính tenant đó. Hàm `findReadable` sau đây minh họa điều kiện cần có:

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.title, d.visibility
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND (
    m.role = 'admin'
    OR d.owner_id = m.user_id
    OR d.visibility = 'tenant'
  );
~~~

Tham số `$1` là `principal.userId` lấy từ thông tin xác thực, `$2` là documentId, `$3` là tenantId đang yêu cầu. Truy vấn phải sử dụng parameter binding, không ghép chuỗi SQL với input.

Cơ chế này phù hợp với **deny by default**: nếu không tìm thấy bản ghi thỏa chính sách, repository trả null và API có thể chọn 404. Trong hệ thống có policy bổ sung, chẳng hạn ABAC theo phân loại dữ liệu, thời gian hoặc mức step-up, hãy đưa điều kiện phù hợp vào policy/repository và kiểm tra lại tại thời điểm truy cập.

Đừng dùng ví dụ như một bộ thư viện có thể copy chạy nguyên vẹn: `authenticateBearer` và repository là các thành phần giả định cần triển khai theo công nghệ cụ thể. Nó minh họa **vị trí quyết định 401 và 403** cùng cách che đối tượng bằng 404.

## 7. Các trường hợp biên phải phân tích rõ

### 7.1. Token hợp lệ, role bị thu hồi

Token có thể chưa hết hạn nhưng membership trong tenant đã đổi từ editor sang reader hoặc bị khóa. Authentication vẫn thành công; nhưng authorization hiện tại từ chối action. Kết quả thông thường là **403** hoặc **404 nếu cần che tài nguyên**. Nếu hệ thống chủ động thu hồi cả token/phiên, token không còn hợp lệ và kết quả có thể là **401**. Phân biệt trạng thái của **credential** và trạng thái của **permission**.

### 7.2. Người dùng hợp lệ nhưng cần step-up authentication

Ví dụ, thao tác xóa tenant yêu cầu xác thực lại gần đây. Điều này khác với thiếu role. API cần định nghĩa cách biểu diễn trạng thái “cần xác thực mạnh hơn” phù hợp phương thức sử dụng: có thể dùng authentication challenge liên quan trong quy trình hỗ trợ, hoặc dùng mã lỗi ứng dụng như `STEP_UP_REQUIRED` kèm status đã chọn và hướng dẫn an toàn. Không tự động kết luận **mọi** thiếu MFA là 401 hay mọi 403 có thể giải quyết bằng MFA.

Kể cả sau step-up, vẫn phải kiểm tra quyền hiện tại và liên kết bằng chứng xác nhận với hành động nhạy cảm nếu policy yêu cầu. Làm MFA không tự cấp quyền tenant hoặc quyền đối tượng.

### 7.3. Cookie phiên và CSRF

Nếu một request sử dụng cookie session hợp lệ nhưng thiếu hoặc sai CSRF token bắt buộc, server có thể trả **403** vì request bị từ chối bởi chính sách bảo vệ, dù người dùng đã đăng nhập. Nếu session cookie đã hết hạn, nên xử lý theo lỗi xác thực tương ứng (thường là 401 cho API). Kiểm tra CSRF **không thay thế** authorization theo tài nguyên.

### 7.4. Tài nguyên không tồn tại hoặc dữ liệu nghiệp vụ không hợp lệ

Không dùng 403 để thay cho mọi lỗi. Ví dụ:

| Tình huống | Trạng thái nên xem xét |
|---|---|
| JSON sai cú pháp, field không hợp lệ | 400 Bad Request hoặc 422 Unprocessable Content tùy lỗi và hợp đồng API |
| Người đã có quyền sửa nhưng bản ghi không tồn tại | 404 Not Found |
| Người đã có quyền thao tác nhưng phiên bản tài nguyên đã thay đổi | 409 Conflict hoặc 412 Precondition Failed tùy cơ chế concurrency |
| API method không hỗ trợ cho tài nguyên | 405 Method Not Allowed, kèm `Allow` theo HTTP |
| Request bị giới hạn tốc độ | 429 Too Many Requests |
| Lỗi hệ thống hoặc phụ thuộc hạ tầng | 5xx phù hợp, kèm kiểm soát thông tin lỗi |

Một điểm khác biệt: **407 Proxy Authentication Required** là mã cho xác thực proxy, không dùng thay 401 của ứng dụng.

### 7.5. Chưa biết tài nguyên có tồn tại thì kiểm tra quyền thế nào?

Nhiều policy cần đọc metadata của đối tượng trước khi có thể quyết định 403/404. Việc đọc nội bộ đó phải chạy qua query scope, hoặc qua một phần dữ liệu bảo mật được phép dùng **chỉ cho kiểm tra policy**; không đưa nội dung bản ghi ra response, log công khai hoặc thông báo lỗi. Không dùng lệnh `findById` mở rồi trả chi tiết tồn tại ngay cả khi policy từ chối.

## 8. Thiết kế JSON lỗi và UI/API xử lý đúng

Nên có **mã lỗi ứng dụng ổn định** bên cạnh status HTTP để client quyết định cách hiển thị, chẳng hạn `AUTH_REQUIRED`, `TOKEN_INVALID`, `ACCESS_DENIED`, `NOT_FOUND`, `STEP_UP_REQUIRED`. Status HTTP là nguồn biểu đạt chính; mã nội bộ bổ trợ cho hành vi ứng dụng.

Một cấu trúc lỗi có thể là:

~~~json
{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Forbidden",
  "status": 403,
  "code": "ACCESS_DENIED",
  "detail": "You do not have permission to perform this action.",
  "requestId": "req_8c1"
}
~~~

Ví dụ sử dụng URL tài liệu lỗi của ứng dụng; nếu chưa có trang định nghĩa tương ứng, có thể dùng `about:blank`. `requestId` hỗ trợ tra cứu log mà không phơi bày policy nội bộ. Với dữ liệu nhạy cảm, tránh những thông báo như “Tài liệu của phòng tài chính tồn tại nhưng bạn không thuộc nhóm được phép” khi người gọi không có quyền biết nó tồn tại.

Ứng dụng frontend có thể xử lý theo hướng:

| Status / code | Hành vi phù hợp |
|---|---|
| 401, không có phiên hợp lệ | Đăng nhập hoặc refresh theo chính sách; dừng retry khi không thể xác thực |
| 403, access denied | Hiển thị “Không đủ quyền”, hướng dẫn xin quyền nếu có; không tự đăng nhập lại liên tục |
| 403 hoặc trạng thái chuyên biệt, `STEP_UP_REQUIRED` | Chỉ mở luồng step-up đã được server hỗ trợ; sau đó kiểm tra lại action |
| 404 cho tài nguyên | Hiển thị “Không tìm thấy hoặc bạn không có quyền xem” nếu đó là thông điệp phù hợp |
| 409 hoặc 412 | Tải trạng thái mới và cho người dùng quyết định gửi lại thay đổi |

Đối với ứng dụng SPA hoặc mobile, cần cẩn thận với **302 redirect sang HTML login** từ endpoint JSON. Trình duyệt hoặc HTTP client có thể theo redirect và nhận HTML có status 200; lúc đó ứng dụng nhầm rằng API thành công. Cấu hình ranh giới giữa web-page route và API route một cách rõ ràng.

Tại các endpoint chứa dữ liệu riêng tư hoặc phản hồi lỗi nhạy cảm, dùng thiết lập cache phù hợp như `Cache-Control: no-store` khi cần. Một phản hồi 403/404 không đồng nghĩa an toàn nếu shared cache trộn dữ liệu giữa các principal.

## 9. Kiểm toán và an toàn thông tin lỗi

Ghi log có cấu trúc để điều tra lý do bị từ chối mà không vô tình làm lộ thông tin cho caller. Các trường hữu ích gồm: thời gian, request ID, tenant đã xác minh, actorId hoặc service principal (nếu có), action, resourceId khi được phép ghi, HTTP status, mã lý do chuẩn hóa và policy version nếu hệ thống sử dụng.

Một số quy tắc:

- Không ghi access token, refresh token, session cookie, OTP hoặc header `Authorization` vào log.
- Phân biệt **authentication failure** (`credential_missing`, `token_invalid`) với **authorization deny** (`role_insufficient`, `tenant_mismatch`, `ownership_required`) trong log có quyền truy cập được kiểm soát.
- Không gửi lý do nội bộ có thể tiết lộ tài nguyên hoặc chính sách vào body client; dùng requestId để liên hệ sự kiện khi cần.
- Giới hạn quyền xem audit log và thời gian lưu. Kiểm tra cả log của API gateway, reverse proxy, tracing và error monitoring.
- Đo lường tỷ lệ 401/403/404 theo endpoint hoặc hành vi bất thường; nhiều 401 có thể do cấu hình token lỗi, nhiều yêu cầu từ chối khác tenant có thể là dấu hiệu thăm dò ID.

**Đừng dựa vào mã HTTP để quyết định cấp quyền:** status là **kết quả** của việc thực thi chính sách, không phải chính sách. Phần authorization vẫn cần dùng dữ liệu đáng tin cậy phía server và đánh giá cả RBAC, ABAC, đối tượng, tenant tại mỗi điểm truy cập liên quan.

## 10. Ma trận kiểm thử 401 so với 403

Giả định hệ thống có hai tenant A/B và quy tắc đọc tài liệu ở mục 6. API cho phép owner, admin hoặc tài liệu chia sẻ nội bộ trong tenant; scope `documents:read` là điều kiện dùng endpoint.

| Trường hợp | Kỳ vọng | Điều cần xác minh |
|---|---|---|
| Không gửi Bearer token | **401** | Có `WWW-Authenticate`; không trả tài liệu |
| Gửi token hết hạn | **401** | Token bị từ chối; không truy vấn tài liệu theo chủ thể không xác thực |
| Gửi token sai chữ ký/audience | **401** | Không tin các claim role/scope trong token sai |
| Token hợp lệ nhưng thiếu `documents:read` | **403** | Không trả nội dung; Bearer có thể báo `insufficient_scope` |
| Reader active của tenant A đọc tài liệu `tenant` ở A | **200** | Query có tenant và membership active |
| Reader active của A đọc tài liệu private của người khác ở A | **404** theo chính sách che giấu | Không phân biệt với ID không tồn tại |
| Chủ sở hữu tài liệu private ở A đọc chính tài liệu đó | **200** | Quyền sở hữu được kiểm tra từ database |
| Admin tenant A đọc tài liệu ở B | **404** theo chính sách che giấu | Không vượt tenant khi thay ID/URL |
| Token hợp lệ, membership đã bị thu hồi | **403/404** tùy chính sách | Không dùng membership cache cũ để cấp quyền |
| Người dùng có quyền đọc nhưng thiếu quyền xóa | **403** | Phân quyền theo action, không suy từ quyền read |
| Đọc một ID chưa từng tồn tại | **404** | Không rò rỉ dữ liệu hay khác biệt thông báo |
| Phiên cookie hết hạn | **401** với hợp đồng API tương ứng | Client không bị chuyển nhầm sang HTML 200 |
| Cookie hợp lệ, CSRF token sai | **403** theo cơ chế đã chọn | Không thực thi thao tác thay đổi dữ liệu |

Ngoài từng trường hợp, nên kiểm tra tự động:

1. **Không lộ sự tồn tại:** tài nguyên khác tenant, tài nguyên private và tài nguyên không tồn tại có cấu trúc phản hồi nhất quán theo chính sách.
2. **Không bị bypass:** API trực tiếp, bulk/export/search, GraphQL resolver, background job hoặc repository khác vẫn đánh giá cùng quyền.
3. **Dữ liệu thay đổi:** đổi role, thu hồi membership, di chuyển trạng thái tài liệu ngay trước request phải có tác động phù hợp lên kết quả 403/404.
4. **Header và contract:** 401 phải có challenge đúng scheme; Bearer `invalid_token` / `insufficient_scope` dùng đúng ngữ cảnh; body và Content-Type phù hợp.
5. **Frontend:** 401 có hành vi đăng nhập/refresh có giới hạn; 403 không gây vòng lặp refresh; 404 không hiển thị metadata nhạy cảm.
6. **Log và cache:** không lộ token, dữ liệu vượt quyền hoặc nội dung nội bộ; response của chủ thể này không bị phục vụ cho chủ thể khác.

### Tự kiểm tra

1. Vì sao một người dùng đã đăng nhập nhưng thiếu vai trò `admin` thường phải nhận 403 thay vì 401?
2. Token hợp lệ nhưng thành viên bị xóa khỏi tenant có còn được coi là đã xác thực không? Kết quả truy cập đối tượng sẽ thay đổi như thế nào?
3. Vì sao đôi khi 404 phù hợp hơn 403 đối với tài liệu riêng tư, và 404 có thay thế authorization được không?
4. `WWW-Authenticate` có vai trò gì trong phản hồi 401? `invalid_token` khác `insufficient_scope` ở đâu?
5. Nếu API trả 401 khi thiếu quyền, hành vi refresh token tự động ở frontend có thể dẫn đến lỗi gì?

## 11. Ghi nhớ khi triển khai

**401: cần thông tin xác thực hợp lệ và challenge phù hợp. 403: yêu cầu bị từ chối, thường vì không đủ quyền sau khi xác thực. 404: có thể dùng để che sự tồn tại của đối tượng bị cấm.** Cách chọn status phải đi sau quyết định xác thực và phân quyền dựa trên chủ thể, hành động, tài nguyên, tenant và ngữ cảnh đáng tin cậy.

Chọn mã lỗi nhất quán giúp client xử lý đúng, nhưng **năng lực bảo vệ thực sự** nằm ở kiểm tra quyền phía server, bộ lọc truy vấn theo đối tượng/tenant, chống rò rỉ qua phản hồi và các bài kiểm thử phủ mọi đường truy cập.
