# Kiểm tra token rỗng khi xác thực OAuth 2.0

Trong một **Resource Server** (RS) bảo vệ API bằng OAuth 2.0, bước kiểm tra đơn giản nhưng bắt buộc là xác định request **có access token để xác minh hay không**. Client có thể không gửi header `Authorization`, gửi `Authorization: Bearer` nhưng bỏ trống giá trị, chỉ gửi dấu cách, hoặc để lỗi lập trình biến token thành chuỗi `null`, `undefined`. Nếu RS bỏ qua tình huống thiếu/rỗng rồi vẫn tiếp tục xử lý, cơ chế phân quyền có thể bị vượt qua hoặc việc xác minh gây lỗi không cần thiết.

Bài thuộc chương **Token validation** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, với chủ đề **Kiểm tra token rỗng**. Mục tiêu là thiết kế lớp kiểm tra đầu vào của access token trước khi dùng **introspection** cho opaque token; biết phân biệt thiếu token với token không hợp lệ, trả lỗi HTTP thích hợp, bảo vệ scope/audience và xử lý cả caching, thu hồi, độ sẵn sàng của Authorization Server (AS).

**Phân biệt ngay từ đầu:**

- **Opaque token** là token *không tự mô tả đối với RS*. Một opaque access token hợp lệ thường có giá trị **không rỗng** và cần được xác minh qua AS hoặc cơ chế tin cậy tương đương.
- **Token rỗng** là **không có giá trị access token để xác minh**: header thiếu, phần credential trống hoặc chỉ chứa whitespace. Đây là lỗi đầu vào, không phải một định dạng access token.
- **Token có giá trị nhưng không hợp lệ** là trường hợp khác: ví dụ `Bearer abc123` chứa chuỗi không rỗng nhưng AS không công nhận, token đã hết hạn, bị thu hồi hoặc không dành cho API này.

> **Nguyên tắc cốt lõi:** Với endpoint yêu cầu xác thực, **không có access token hợp lệ thì không được cấp quyền**. Chặn token rỗng ngay tại biên, **trước khi gọi introspection, trước cache lookup và trước khi thực hiện nghiệp vụ**.

## 1. “Token rỗng” gồm những trạng thái nào?

Từ góc nhìn HTTP và ứng dụng, cần phân biệt các đầu vào sau:

| Đầu vào request | Phân loại | Hướng xử lý |
|---|---|---|
| Không có `Authorization` header | **Thiếu token** | Không xác thực được; yêu cầu client cung cấp bearer credential |
| `Authorization: Bearer` | **Thiếu phần credential** | Không gọi AS; từ chối ở lớp parser |
| `Authorization: Bearer   ` | **Credential trống/toàn whitespace** | Không coi là opaque token; từ chối |
| `Authorization: ` | **Header rỗng** | Không có credential hợp lệ; từ chối |
| `Authorization: Basic abc` | **Scheme không được endpoint chấp nhận** | Không tự diễn giải `abc` thành Bearer token |
| `Authorization: Bearer abc123` | **Có giá trị token** | Kiểm tra cú pháp, sau đó xác minh token |
| `Authorization: Bearer null` | **Chuỗi thực `null`** | Không rỗng theo nghĩa cú pháp; phải xử lý theo hợp đồng, thường không hợp lệ khi xác minh |
| `Authorization: Bearer undefined` | **Chuỗi thực `undefined`** | Không rỗng theo nghĩa cú pháp; không suy đoán thành quyền truy cập |
| Nhiều header `Authorization` hoặc nhiều phương thức mang token | **Không rõ ràng/không hợp lệ theo chính sách** | Từ chối thay vì tự chọn đại một giá trị |

Hai trường hợp `Bearer null` và `Bearer undefined` thường xuất hiện do client nội suy giá trị chưa khởi tạo. Chúng **khác token rỗng**: chuỗi đã có ký tự. Không nên khẳng định mọi chuỗi có từ “null” chắc chắn không thể là opaque token theo chuẩn; AS/hợp đồng phát hành vẫn là nguồn quyết định trạng thái token. Trong ứng dụng có hợp đồng đặt giá trị placeholder rõ ràng, có thể chủ động phát hiện lỗi client nhưng không được chuyển thành truy cập ẩn danh trên endpoint bảo vệ.

### Tại sao cần phân loại riêng?

Việc xử lý khác nhau giúp RS và client phát hiện đúng lỗi:

- **Thiếu token:** client chưa đính kèm bearer credential; có thể cần lấy access token hoặc cấu hình middleware.
- **Token rỗng:** client có ý gửi header nhưng không có giá trị; thường là lỗi tích hợp hoặc trạng thái ứng dụng.
- **Token không hợp lệ:** đã có một giá trị cần xác minh, nhưng không vượt qua tiêu chí từ AS hoặc RS.
- **AS không khả dụng:** RS chưa có kết luận về token, không thể biến thành “token rỗng” hoặc “token bị thu hồi”.

Tách các trường hợp này giúp tránh gọi introspection vô ích với chuỗi trống, giảm tải AS và không che giấu lỗi lập trình.

## 2. Vị trí của bước kiểm tra trong pipeline Resource Server

Resource Server nên kiểm tra sự hiện diện và cấu trúc của bearer credential ở **điểm vào** của mỗi endpoint yêu cầu OAuth access token.

```mermaid
flowchart TD
    A["Client gọi endpoint được bảo vệ"] --> B{"Có đúng một nguồn Bearer credential?"}
    B -- "Không có" --> X["401 + WWW-Authenticate: Bearer"]
    B -- "Mơ hồ/sai định dạng" --> Y["Từ chối malformed request"]
    B -- "Có" --> C{"Token rỗng hoặc chỉ whitespace?"}
    C -- "Có" --> Y
    C -- "Không" --> D{"Cú pháp token được chấp nhận?"}
    D -- "Không" --> Y
    D -- "Có" --> E["Kiểm tra cache/AS introspection"]
    E --> F{"Token hoạt động trong ngữ cảnh tin cậy?"}
    F -- "Không" --> Z["Từ chối token"]
    F -- "Có" --> G["Kiểm tra issuer, audience, scope, thời hạn"]
    G --> H["Kiểm tra quyền trên tài nguyên cụ thể"]
    H --> I["Cho phép hoặc từ chối theo chính sách"]
```

**Thứ tự rất quan trọng.** Không nên tính cache key, gửi token tới AS hay truy vấn dữ liệu đơn hàng khi credential vẫn chưa được phân tích hợp lệ. Đặc biệt, trường hợp token rỗng phải được kết thúc **trước introspection** để tránh gửi những request không cần thiết và tránh lỗi khi mã phía AS nhận token trống.

### Hai ranh giới cần nhớ

1. **Input validation** kiểm tra request có chứa một credential đủ cấu trúc để bắt đầu xác minh không. Nó không thể chứng minh chuỗi đó là token do AS phát hành.
2. **Token validation và authorization** xác minh token từ nguồn đáng tin cậy rồi kiểm tra audience, scope, tenant, chủ thể và quyền nghiệp vụ.

Một chuỗi ngẫu nhiên có cú pháp hợp lệ chỉ **được phép đi tới bước 2**, chưa được dùng để gọi tài nguyên.

## 3. Cú pháp Bearer và những dạng rỗng thường gặp

Theo **RFC 6750**, cách truyền bearer access token phổ biến nhất là:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_Q7rN4aWz1...
Accept: application/json
```

Phần `Bearer` là **authentication scheme**. Scheme trong HTTP được so khớp không phân biệt chữ hoa/chữ thường. Vì thế `Bearer` và `bearer` đều nên được parser HTTP auth nhận diện theo chuẩn; không dùng so khớp case-sensitive khiến token hợp lệ bị từ chối không cần thiết.

Phần giá trị phía sau là bearer credential. RFC 6750 mô tả cú pháp `b64token`, cho phép các ký tự chữ, số, `-`, `.`, `_`, `~`, `+`, `/` và dấu `=` ở phần cuối theo quy tắc. Tên `b64token` **không yêu cầu RS giải mã base64 token**, và opaque token không nhất thiết có ba đoạn như JWT.

### Một tập request để phân tích

**A. Header thiếu:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
```

Không có credential. Với endpoint bắt buộc OAuth, RS không được tự đặt principal ẩn danh rồi trả dữ liệu bảo vệ.

**B. Có scheme nhưng credential bị bỏ trống:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer
```

Header không mang token để xác minh; xử lý cục bộ như malformed credential. Không gửi chuỗi rỗng đến introspection.

**C. Chỉ có khoảng trắng sau scheme:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer   
```

Một số proxy/framework có thể **chuẩn hóa khoảng trắng cuối**, khiến ứng dụng chỉ còn nhìn thấy `Bearer`. Cả hai tình huống đều phải từ chối vì không có credential.

**D. Sai scheme:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Basic dGVzdA==
```

Nếu endpoint yêu cầu Bearer, RS không diễn giải giá trị Basic thành opaque access token.

**E. Có credential:**

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: bearer opq_Q7rN4aWz1...
```

Có giá trị token; parser cần kiểm tra cú pháp và chuyển tới bước xác minh. **Đừng kết luận hợp lệ chỉ vì không rỗng.**

### Không dùng logic “có header là đã đăng nhập”

Đoạn điều kiện này **sai**:

```text
if request.headers["Authorization"] exists:
    allow_access()
```

Ngay cả `Authorization: Bearer` cũng thỏa điều kiện “header tồn tại”, nhưng **không có token**.

Đoạn sau vẫn **chưa đủ**:

```text
token = extract_after_bearer(request)
if token is not empty:
    allow_access()
```

Nó chỉ kiểm tra không rỗng, chưa xác minh hiệu lực, issuer, audience, scope và quyền nghiệp vụ. Đúng hơn, kết quả không rỗng chỉ có nghĩa **được tiếp tục quy trình xác minh**.

## 4. Cách thiết kế parser cho token thiếu hoặc rỗng

Bước parser nên có kết quả rõ ràng, ví dụ:

- `MISSING_CREDENTIAL`: request không gửi credential.
- `EMPTY_CREDENTIAL`: header có scheme Bearer nhưng phần token trống.
- `MALFORMED_CREDENTIAL`: cú pháp header hoặc token sai, có nhiều nguồn gây mơ hồ.
- `PRESENT_CREDENTIAL(token)`: có token đã vượt qua kiểm tra cú pháp ban đầu.

Pseudocode dưới đây minh họa parser ở lớp HTTP, **không phụ thuộc framework cụ thể**:

```text
parse_bearer_credential(request):
    values = get_all_authorization_header_values(request)

    if values.count == 0:
        return MISSING_CREDENTIAL

    if values.count != 1:
        return MALFORMED_CREDENTIAL

    value = values[0]

    if value is null or value is empty after HTTP-header normalization:
        return EMPTY_CREDENTIAL

    if not has_http_auth_scheme(value, "Bearer"):
        return MALFORMED_CREDENTIAL

    token = read_bearer_credentials_according_to_http_grammar(value)

    if token is absent or token contains only whitespace:
        return EMPTY_CREDENTIAL

    if token contains internal whitespace, control chars,
       illegal token characters or exceeds the configured header limit:
        return MALFORMED_CREDENTIAL

    if request also uses another bearer-token transport mechanism:
        return MALFORMED_CREDENTIAL

    return PRESENT_CREDENTIAL(token)
```

**Một số lưu ý kỹ thuật:**

1. **Đọc đúng dữ liệu HTTP mà framework cung cấp.** Framework/proxy có thể gộp nhiều header, bỏ whitespace ở đầu/cuối hoặc loại header không hợp lệ trước khi mã ứng dụng chạy. Cần xác định chính sách ngay tại ingress/gateway và kiểm thử thực tế qua toàn bộ đường truyền.
2. **Không chấp nhận credential trống** do phép `split(" ")` tạo ra. Ví dụ `"Bearer "` có thể cho phần tử thứ hai rỗng.
3. **Không đơn giản hóa bằng `startsWith("Bearer")`**: chuỗi `BearerXYZ` không có scheme Bearer hợp lệ với dấu phân tách.
4. **Không cho token có whitespace nội bộ** hoặc ký tự điều khiển đi tiếp như một token duy nhất.
5. **Đừng tự thêm tiền tố, giải mã token hoặc sửa ký tự** trong token. Credential là giá trị cần giữ nguyên để AS xác minh; chuẩn hóa giá trị sai cách có thể đổi token.
6. **Giới hạn kích thước header theo hệ thống.** Ngưỡng phải cho phép token hợp lệ, kể cả hệ thống hỗ trợ JWT tương đối dài, nhưng chặn request quá lớn gây tốn tài nguyên. OAuth không quy định một giới hạn byte cố định áp dụng cho mọi triển khai.
7. **Từ chối nhiều nguồn credential mâu thuẫn.** Theo RFC 6750, client không nên sử dụng hơn một phương thức truyền bearer token trong cùng request; không tự ưu tiên query/body nếu header sai.

### Ví dụ TypeScript thuần cho lớp parser

Đây là ví dụ tối giản nhận các giá trị `Authorization` đã được HTTP server/gateway đọc, không bao gồm bước introspection hay phân quyền. Nó hữu ích để minh họa cách không nhầm token rỗng với token đang có giá trị.

```typescript
type ParseResult =
  | { kind: "missing" }
  | { kind: "empty" }
  | { kind: "malformed" }
  | { kind: "present"; token: string };

function parseBearerHeaders(values: string[]): ParseResult {
  if (values.length === 0) return { kind: "missing" };
  if (values.length !== 1) return { kind: "malformed" };

  const value = values[0];
  if (value.length === 0) return { kind: "empty" };

  // HTTP authentication scheme is case-insensitive.
  // This regex expects one or more SP after "Bearer" when a token exists.
  const match = /^Bearer(?: +(.+))?$/i.exec(value);
  if (!match) return { kind: "malformed" };

  const token = match[1] ?? "";
  if (token.length === 0 || token.trim().length === 0) {
    return { kind: "empty" };
  }

  // RFC 6750 b64token syntax. No embedded whitespace.
  const bearerSyntax = /^[A-Za-z0-9\-._~+/]+={0,}$/;
  if (!bearerSyntax.test(token)) return { kind: "malformed" };

  return { kind: "present", token };
}
```

**Giới hạn của ví dụ:** Hàm trên giả định lớp HTTP đã tách header đúng cách, có thể bị parser HTTP từ chối hoặc chuẩn hóa giá trị trước đó; nó chưa phát hiện mọi trường hợp nhiều nguồn token hay áp dụng giới hạn độ dài do sản phẩm quy định. Khi tích hợp với Express, Spring Security, ASP.NET hay gateway, nên dùng **bộ phân tích xác thực chuẩn và đã được kiểm thử** thay vì tự thay thế toàn bộ xử lý HTTP auth bằng đoạn mẫu.

Ví dụ kiểm tra nhanh:

| Input truyền vào `parseBearerHeaders` | Kết quả dự kiến |
|---|---|
| `[]` | `missing` |
| `[""]` | `empty` |
| `["Bearer"]` | `empty` |
| `["Bearer   "]` | `empty` |
| `["Bearer abc123"]` | `present` |
| `["bearer abc123"]` | `present` |
| `["Basic abc123"]` | `malformed` |
| `["Bearer one two"]` | `malformed` |
| `["Bearer abc123", "Bearer xyz"]` | `malformed` |

Kết quả `present` **không phải `active: true`**; token vẫn phải được xác minh.

## 5. Trả HTTP status và Bearer challenge như thế nào?

Theo RFC 6750, Resource Server dùng **`WWW-Authenticate: Bearer`** để thể hiện cơ chế xác thực khi từ chối truy cập. Cần phân biệt **không có token** và **request mang credential sai định dạng**.

### Không có thông tin xác thực

Ví dụ client không gửi header:

```http
GET /orders HTTP/1.1
Host: api.example.com
```

Phản hồi thường phù hợp:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store

{"error":"authentication_required"}
```

Khi request **không có bất kỳ thông tin xác thực nào**, RFC 6750 khuyến nghị không gắn thêm thông tin `error` chi tiết vào Bearer challenge. Nội dung JSON trong ví dụ là quy ước API, không phải body bắt buộc của OAuth.

### Credential rỗng hoặc request malformed

Ví dụ `Authorization: Bearer` không mang token. Đây là **request sai định dạng** thay vì một token đang hoạt động nhưng không đủ quyền. Một API có thể áp dụng:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Cache-Control: no-store

{"error":"invalid_request"}
```

RFC 6750 mô tả `invalid_request` cho request thiếu tham số bắt buộc, cú pháp không hợp lệ, nhiều phương thức mang access token và một số tình huống tương đương; **HTTP 400** là mã thường dùng. Thực tế framework cũng có thể chuẩn hóa trường hợp Bearer trống thành **không có credential** và trả **401** cùng challenge. Điều quan trọng là **từ chối nhất quán, không gọi introspection và không thực hiện nghiệp vụ**; thiết kế API cần công bố lựa chọn mã lỗi rõ ràng.

### Có token nhưng đã xác minh không hợp lệ

Khi client gửi một token không rỗng, nhưng AS/RS xác định token đã hết hạn, bị thu hồi hoặc không thể chấp nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store

{"error":"invalid_token"}
```

Phải **phân biệt** trường hợp này với lỗi mạng hoặc lỗi credential giữa RS và AS; AS timeout không chứng minh access token của client là invalid.

### Token hợp lệ nhưng thiếu quyền

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
Cache-Control: no-store

{"error":"insufficient_scope"}
```

**401** có nghĩa không có credential hợp lệ cho tài nguyên; **403** có thể dùng khi đã có token hợp lệ nhưng quyền không đủ. Quyền theo bản ghi có thể dùng 403 hoặc 404 theo chính sách tránh rò rỉ sự tồn tại tài nguyên.

| Tình huống | Mã HTTP thường phù hợp | `WWW-Authenticate` |
|---|---|---|
| Không có bearer credential | `401` | Bearer challenge; thường không kèm `error` |
| Có Bearer scheme nhưng token rỗng/sai cú pháp | `400 invalid_request` hoặc 401 nếu coi là thiếu credential theo parser/framework | Challenge theo chính sách API |
| Token có giá trị nhưng không hợp lệ | `401 invalid_token` | Bearer challenge với lỗi thích hợp |
| Token hợp lệ nhưng thiếu scope | `403 insufficient_scope` | Bearer challenge thể hiện scope cần thiết |
| Lỗi AS/introspection, cache hết hạn | `503` hoặc lỗi dịch vụ phù hợp | Không gán nhầm `invalid_token` cho người dùng |

Không để những mô tả lỗi tiết lộ raw token, ID nội bộ không cần thiết, thông tin tài khoản hoặc credential introspection.

## 6. Với opaque token: chỉ gọi introspection sau khi kiểm tra không rỗng

Khi parser trả `PRESENT_CREDENTIAL(token)`, RS mới có thể tiến tới bước xác minh opaque token. Request introspection minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_Q7rN4aWz1...&token_type_hint=access_token
```

AS xác thực và cấp quyền cho RS đang hỏi. Một phản hồi ví dụ:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**RFC 7662** yêu cầu trường `active`; các metadata khác như `aud`, `scope`, `exp`, `sub` là tùy chọn theo chính sách AS và hợp đồng với RS. Do đó, `active: true` **chưa đủ** để cho phép truy cập vào tất cả tài nguyên.

### Không gọi introspection với `token=` rỗng

Một request như:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=
```

không thể chứng minh có access token hợp lệ để đánh giá. AS có thể coi đây là request không đáp ứng tham số bắt buộc/hợp lệ và trả lỗi theo hợp đồng. **RS nên chặn tại biên** thay vì dựa vào hành vi cụ thể của AS với chuỗi rỗng. Cũng không nên cố diễn giải `token_type_hint=access_token` thành bằng chứng token tồn tại.

Một vấn đề tương tự là **cache key rỗng**. Nếu một implementation tạo cache key từ chuỗi token mà quên kiểm tra đầu vào, nhiều request thiếu token có thể cùng dùng một key `""`; lỗi này có thể gây ghi nhầm hoặc đọc lại trạng thái sai. Luồng xác minh an toàn **không thực hiện cache lookup cho empty credential**.

### Sau introspection, Resource Server kiểm tra những gì?

1. `active` phải là **boolean true**. Các giá trị `"true"` hoặc `1` không đủ.
2. Nguồn kết quả phải là AS tin cậy đã được cấu hình qua TLS; RS có credential/ủy quyền introspection phù hợp.
3. Issuer/tenant nếu áp dụng phải thuộc miền tin cậy; không dùng kết quả từ AS khác.
4. Audience `aud` phải cho phép **API hiện tại**; token của Billing API không được dùng cho Orders API.
5. Scope `scope` phải đáp ứng chính xác yêu cầu endpoint, ví dụ `orders:read` cho `GET /orders/{id}`.
6. Token phải đáp ứng thời hạn và ràng buộc thời gian theo hợp đồng.
7. Principal hoặc client phải có quyền trên **đối tượng nghiệp vụ cụ thể**, ví dụ chủ sở hữu đơn hàng hoặc người được chia sẻ.

Nếu trường bắt buộc cho quyết định cấp quyền bị thiếu, RS không tự bổ sung giá trị mặc định cho phép. Phải có bằng chứng tương đương từ nguồn tin cậy hoặc từ chối.

## 7. Phân biệt token rỗng với lỗi xác minh của Authorization Server

Token rỗng là vấn đề **đầu vào**; lỗi introspection là vấn đề **phụ thuộc xác minh**. Trộn hai lớp gây sai logic nghiệp vụ và khiến hệ thống khó chẩn đoán.

| Trường hợp | RS đã có token không rỗng? | Có kết quả AS đáng tin cậy? | Quyết định |
|---|---:|---:|---|
| Không có header Bearer | Không | Không cần gọi AS | 401, yêu cầu xác thực |
| `Bearer` không có credential | Không | Không cần gọi AS | Từ chối malformed/empty |
| `Bearer abc123`, AS trả `active: false` | Có | Có: token không hoạt động | 401 invalid_token |
| `Bearer abc123`, AS trả `active: true` | Có | Có: trạng thái hoạt động | Kiểm tra tiếp audience/scope/ACL |
| `Bearer abc123`, AS timeout | Có | Không có trạng thái mới | Fail closed nếu không có cache còn hạn |
| `Bearer abc123`, AS trả HTTP 401 cho RS | Có | Không: credential RS–AS sai | Không cấp quyền, báo lỗi cấu hình/phụ thuộc |
| `Bearer abc123`, cache hết TTL, AS trả 5xx | Có | Không còn bằng chứng xác minh còn hạn | Không cấp quyền, trả lỗi dịch vụ phù hợp |

Nguyên tắc **fail closed** ở đây nghĩa là **không thực hiện hành động bảo vệ nếu thiếu bằng chứng hợp lệ**. Nó không có nghĩa mọi lỗi AS phải trả `invalid_token`. Dùng mã lỗi thích hợp giúp người dùng không bị yêu cầu đăng nhập lại chỉ vì AS tạm thời quá tải.

### Không khắc phục AS lỗi bằng cách tự tạo principal “guest”

Một mẫu xử lý sai:

```text
try:
    auth = introspect(token)
except NetworkError:
    auth = {"active": true, "sub": "guest"}
```

Đoạn này biến lỗi hạ tầng thành quyền truy cập, đặc biệt nguy hiểm nếu mã nghiệp vụ không phân biệt đúng quyền guest. Với endpoint công khai có hỗ trợ anonymous, cần **nhánh công khai được thiết kế riêng**, không phải fallback ngầm sau thất bại xác minh một bearer credential trên endpoint bảo vệ.

## 8. Caching, TTL và thu hồi: những việc kiểm tra không rỗng chưa giải quyết

Kiểm tra token rỗng giúp **chặn đầu vào sai**, nhưng token không rỗng vẫn có thể hết hạn hoặc bị thu hồi. Khi RS cache kết quả introspection `active: true`, một lệnh thu hồi vừa xảy ra tại AS chưa chắc được RS thấy ngay.

Ví dụ:

```text
10:00:00  RS introspect token T -> active: true, cache 30 giây
10:00:08  AS thu hồi token T
10:00:20  RS có thể tiếp tục dùng kết quả cache còn hạn
10:00:30  Cache hết TTL
10:00:31  RS introspect lại -> active: false
```

Ở đây độ trễ phát hiện thu hồi có thể khoảng **23 giây**, chưa tính AS đồng bộ nhiều vùng. Kiểm tra token không rỗng **không ảnh hưởng** tới độ trễ này; đó là trách nhiệm của thiết kế cache và cơ chế xác minh trạng thái.

### Nguyên tắc cache an toàn

- **Không cache hoặc tìm cache với token rỗng.** Parser phải từ chối trước mọi thao tác tra cứu.
- **Cache key đúng ngữ cảnh:** phân biệt AS/issuer, tenant, RS/caller và các tham số ảnh hưởng quyết định introspection. Có thể dùng fingerprint/HMAC của token để tránh lưu giá trị gốc ở log/metric.
- **Giới hạn TTL dương:** khi `exp` có sẵn, không dùng metadata đã cache qua hạn token. Ví dụ `TTL = max(0, min(TTL_policy, exp - now))` sau khi áp dụng margin thời gian phù hợp.
- **Cache âm có chủ đích:** kết quả `active: false` có thể cache rất ngắn; **không cache timeout, lỗi 5xx hay sai credential RS–AS như trạng thái âm**.
- **Cân nhắc thu hồi:** TTL dài tạo cửa sổ chấp nhận token đã thu hồi; dùng TTL thấp hoặc invalidation tin cậy nếu yêu cầu thu hồi nhanh.
- **Không dùng stale mặc định khi AS lỗi:** khi cache hết TTL, RS không có bằng chứng mới; chỉ dùng stale nếu có chính sách chấp nhận rủi ro riêng.
- **Không cache quyền trên bản ghi cùng token:** ownership và ACL cần chính sách dữ liệu độc lập với trạng thái token.

Nếu hệ thống có nhiều Resource Server, kết quả introspection của token dành cho Orders API không tự cấp quyền cho Billing API. Cache chia sẻ phải ràng buộc audience và ngữ cảnh caller phù hợp.

## 9. Trình duyệt, frontend và proxy thường tạo token rỗng như thế nào?

Nhiều lỗi xuất phát **trước khi request đến RS**:

### 9.1. Client lấy token bất đồng bộ

Ứng dụng tải token từ cache/phiên trong lúc request đã được gửi:

```javascript
// Ví dụ sai: accessToken có thể chưa được khởi tạo.
fetch("/api/orders", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
```

Nếu `accessToken` là chuỗi rỗng, header thành `Bearer `; nếu là `undefined` hoặc `null` ở JavaScript, nội suy có thể tạo literal `Bearer undefined`/`Bearer null`. Những chuỗi literal đó **không phải bằng chứng token hợp lệ**.

Một luồng phía client phù hợp hơn:

```javascript
async function loadOrders(getValidAccessToken) {
  const token = await getValidAccessToken();

  if (typeof token !== "string" || token.trim().length === 0) {
    throw new Error("No access token available");
  }

  return fetch("/api/orders", {
    headers: { Authorization: "Bearer " + token }
  });
}
```

Đây là ví dụ minh họa. Hàm `getValidAccessToken` phải được thiết kế để thực sự trả token đã được cấp từ nguồn thích hợp; kiểm tra chuỗi phía client chỉ tránh gửi request sai, **không thay thế xác minh tại RS**.

### 9.2. API gateway loại bỏ Authorization header

Một reverse proxy có thể không chuyển tiếp header hoặc cấu hình route sai. Từ góc nhìn RS, request **thiếu token** dù browser đã gửi token. Cần kiểm thử đường đi:

```text
Browser/Client
    -> CDN/WAF
    -> API Gateway/Reverse Proxy
    -> Authentication middleware
    -> Resource Server business handler
```

Với mỗi lớp, xác nhận header có được chuyển tiếp theo chính sách mà **không log raw token**. Nếu gateway đã xác minh và chuyển identity thay vì token, backend chỉ được tin ngữ cảnh này qua kênh xác thực và chống header spoofing; phải có một mô hình tin cậy rõ ràng.

### 9.3. Gửi token trên request không cần xác thực

CORS preflight `OPTIONS` có thể được browser gửi **không kèm Authorization**. Nếu gateway bắt access token cho mọi request kể cả preflight, trình duyệt có thể chặn request trước khi gửi API call thực. Hãy định nghĩa rõ endpoint/phương thức nào cần auth, cách xử lý OPTIONS và CORS theo chính sách.

**Lưu ý:** Bỏ qua auth cho preflight không có nghĩa bỏ qua auth cho `GET`, `POST` hoặc các request nghiệp vụ được bảo vệ.

### 9.4. Kết thúc phiên và logout

Sau logout hoặc khi access token đã bị xóa khỏi client, request đang chạy có thể gửi token rỗng. Client nên hủy hoặc chặn request mới đến endpoint bảo vệ; RS vẫn phải từ chối mọi request không có credential. Việc client xóa token **không bảo đảm access token đã phát hành bị AS thu hồi**; cần chính sách revocation riêng nếu yêu cầu chấm dứt hiệu lực sớm.

## 10. Bảo mật: token rỗng không được trở thành lỗ hổng bypass

Các thiết kế sai thường có dạng “nếu thiếu token thì bỏ qua middleware”. Trong một API có cả route công khai và route bảo vệ, **bỏ qua middleware** phải là một phần của chính sách route, không phụ thuộc vào việc attacker có gửi token hay không.

### Các chống mẫu dễ gặp

**Chống mẫu A — Fallback sang anonymous trên endpoint bảo vệ:**

```text
if token == "":
    principal = anonymous
    next()
```

Nếu handler phía sau lỡ không phân biệt quyền, người gọi có thể truy cập dữ liệu bảo vệ. Thay vào đó, endpoint bảo vệ phải trả 401/challenge.

**Chống mẫu B — Chỉ kiểm tra `Authorization` có tồn tại:**

```text
if authorization_header != null:
    allow()
```

`Authorization: Bearer` trống vẫn vượt qua. Trường hợp header bị gộp hoặc có scheme khác cũng dễ bị xử lý sai.

**Chống mẫu C — Token rỗng trúng cache key mặc định:**

```text
cache.get(token || "default")
```

Giá trị `default` có thể chia sẻ giữa nhiều request không liên quan, dẫn đến hành vi bất ngờ hoặc lỗi phân quyền nếu cache không được thiết kế chắc chắn. **Đừng đưa token rỗng vào bộ nhớ đệm xác thực**.

**Chống mẫu D — Khi introspection lỗi, coi token hợp lệ:**

```text
if introspection_failed:
    return authenticated_user
```

Không có bằng chứng nghĩa là không được cấp quyền mới; phải tách lỗi phụ thuộc khỏi trạng thái token.

### Những lớp phòng vệ cần phối hợp

| Lớp | Việc làm đúng |
|---|---|
| HTTP ingress | Chặn header sai cấu trúc, quá dài, nhiều giá trị mơ hồ |
| Authentication middleware | Xác định thiếu/rỗng/malformed trước introspection |
| Introspection client | Chỉ gửi token đủ cú pháp, dùng TLS và credential RS an toàn |
| Authorization policy | Kiểm tra audience, scope, principal, tenant, quyền dữ liệu |
| Cache | Không có key rỗng, TTL/ngữ cảnh đúng, không lưu sai lỗi |
| Monitoring | Theo dõi thống kê lỗi, không log raw bearer token |
| Client | Không gửi request trước khi nhận token; refresh/reauth theo luồng phù hợp |

**Opaque token khó đọc không đồng nghĩa an toàn khi bị lộ.** Với bearer token, người có được chuỗi token hợp lệ có thể thử phát lại. TLS, bảo vệ lưu trữ, hạn sử dụng và sender-constrained token (nếu triển khai) giải quyết các nguy cơ khác, độc lập với kiểm tra rỗng.

## 11. Kiểm thử các trường hợp token rỗng và malformed

Bài kiểm thử cần bao gồm cả **unit test parser** lẫn **integration test qua gateway/RS**. Việc gọi trực tiếp handler mà bỏ qua proxy có thể không phát hiện tình huống header bị gộp, thay đổi khoảng trắng hoặc CORS preflight.

| # | Request đầu vào | Kết quả mong đợi |
|---:|---|---|
| 1 | Không có `Authorization`, route bắt buộc auth | 401/challenge, không gọi introspection |
| 2 | `Authorization: ` | Từ chối vì thiếu credential |
| 3 | `Authorization: Bearer` | Từ chối credential rỗng |
| 4 | `Authorization: Bearer   ` | Từ chối, dù proxy có trim |
| 5 | `Authorization: bearer` | Từ chối credential rỗng, scheme không phân biệt case |
| 6 | `Authorization: Basic abc` | Không chấp nhận như Bearer |
| 7 | `Authorization: Bearerabc` | Không coi là Bearer scheme hợp lệ |
| 8 | `Authorization: Bearer abc def` | Từ chối do whitespace nội bộ |
| 9 | `Authorization: Bearer abc123` | Parser cho qua; tiếp tục xác minh thực tế |
| 10 | `Authorization: bearer abc123` | Tương tự trường hợp 9 |
| 11 | `Authorization: Bearer null` | Có chuỗi `null`; không cấp quyền nếu xác minh không hợp lệ |
| 12 | `Authorization: Bearer undefined` | Có chuỗi `undefined`; không chấp nhận chỉ vì không rỗng |
| 13 | Hai header `Authorization` | Từ chối mơ hồ theo chính sách |
| 14 | Bearer token trong header và query cùng lúc | Từ chối sử dụng nhiều phương thức |
| 15 | Token dài vượt giới hạn ingress đã cấu hình | Chặn request trước xác minh |
| 16 | Token có ký tự điều khiển hoặc dòng xuống | HTTP parser/gateway chặn; không tới nghiệp vụ |
| 17 | Token có giá trị, AS trả `active: false` | 401 `invalid_token`, không trả dữ liệu |
| 18 | Token có giá trị, AS trả `active: true` nhưng sai audience | Từ chối |
| 19 | Token có giá trị, AS trả `active: true` nhưng thiếu scope | 403 hoặc từ chối theo chính sách |
| 20 | Token có giá trị, đúng scope nhưng khác tenant/ACL | Từ chối ở tầng dữ liệu |
| 21 | Token có giá trị, AS timeout và cache miss | Fail closed, lỗi dịch vụ phù hợp |
| 22 | Token có giá trị, cache còn hạn, AS tạm lỗi | Tuân thủ chính sách cache, kiểm tra đủ quyền |
| 23 | Token có giá trị, đã thu hồi tại AS | RS ngừng chấp nhận sau khi thấy trạng thái mới |
| 24 | Preflight OPTIONS không có Bearer | Xử lý CORS theo chính sách, không mở quyền cho request nghiệp vụ |
| 25 | Request không có token, nhiều lần liên tiếp | Không tạo introspection RPS, không sinh cache key rỗng |

Những bài kiểm thử bảo mật này nên có **assertion phủ định**: không gọi database nghiệp vụ, không thực hiện thao tác ghi và không trả tài nguyên bảo vệ với token thiếu/rỗng. Đừng chỉ kiểm tra status code rồi bỏ qua khả năng side effect đã xảy ra trước khi auth thất bại.

### Test case mẫu theo hướng bảng quyết định

```text
Given: GET /orders/ord-42 requires orders:read
When:  Authorization header is "Bearer   "
Then:  request is rejected before introspection
And:   business handler is not invoked
And:   no order data is returned
And:   no raw Authorization header is written to logs
```

Đối với token có giá trị nhưng `active: false`, assertion sẽ khác: introspection **được phép chạy** và kết quả xác minh phải khiến RS từ chối.

## 12. Metrics, log và xử lý sự cố

Đội vận hành cần nhận biết lỗi token rỗng có tăng đột biến do một bản phát hành frontend hoặc cấu hình gateway sai hay không. Những tín hiệu hữu ích:

| Metric / event | Ý nghĩa |
|---|---|
| `auth_missing_credential_total` | Client gửi request bảo vệ mà không có token |
| `auth_empty_credential_total` | Có Bearer scheme nhưng token rỗng |
| `auth_malformed_credential_total` | Sai cấu trúc header hoặc nhiều nguồn token |
| `auth_invalid_token_total` | Token có giá trị nhưng không vượt xác minh |
| `introspection_requests_total` | Số request thực sự tới AS |
| `introspection_failures_total` | Timeout/5xx/schema/auth failure của AS |
| `introspection_cache_hit_ratio` | Tỷ lệ dùng cache hợp lệ |
| `auth_insufficient_scope_total` | Token hợp lệ nhưng thiếu scope |
| `auth_wrong_audience_total` | Token không dành cho RS |
| `revocation_detection_delay` | Thời gian từ thu hồi tại AS đến lúc RS từ chối |

Không đặt token gốc, toàn bộ header `Authorization` hoặc secret AS vào log, trace hay metric label. Với lỗi rỗng chỉ cần phân loại lỗi, route, client version (nếu biết an toàn), request ID và timestamp. Dùng correlation ID để theo dõi request xuyên gateway/RS.

### Hướng tìm nguyên nhân khi `auth_empty_credential_total` tăng

1. Kiểm tra bản phát hành client gần đây: có thay đổi cách lấy access token hoặc xử lý trạng thái đăng nhập không?
2. Kiểm tra interceptor: có gửi `"Bearer " + token` khi token chưa sẵn sàng không?
3. Kiểm tra proxy/gateway: có strip hoặc normalize header khác kỳ vọng không?
4. Kiểm tra request CORS/OPTIONS bị tính nhầm thành request bảo vệ không?
5. Kiểm tra middleware: có thay đổi parser `Authorization`, split chuỗi hoặc xử lý nhiều header không?
6. Kiểm tra AS/introspection riêng nếu parser đã cho ra **token có giá trị**; đừng chẩn đoán lỗi AS từ các request bị chặn vì token rỗng.

**Tách metric token rỗng khỏi tỷ lệ `active: false`**: hai chỉ số phản ánh các lớp lỗi hoàn toàn khác nhau.

## 13. Liên hệ opaque và JWT: điểm giống, điểm khác

Bước **kiểm tra không có/rỗng bearer credential** không phụ thuộc định dạng token. Cả opaque và JWT access token đều phải được gửi đúng cách và **không được bỏ qua parser**.

| Kiểm tra | Opaque access token | JWT access token |
|---|---|---|
| Thiếu header hoặc `Bearer` rỗng | Từ chối trước xác minh | Từ chối trước xác minh |
| Chuỗi token có giá trị | Gọi AS/introspection hoặc cache hợp lệ | Xác minh chữ ký, issuer, audience, thời hạn theo profile; có thể kết hợp trạng thái |
| Có thể tin metadata chỉ từ việc chuỗi không rỗng? | **Không** | **Không** |
| Rủi ro token bị đánh cắp | Có nếu bearer token còn hoạt động | Có nếu bearer token còn hoạt động |
| Phạm vi truy cập | RS kiểm tra audience, scope, ACL | RS vẫn kiểm tra audience, scope, ACL |
| Thu hồi sớm | AS có thể trả `active: false` khi RS kiểm tra lại | Chữ ký JWT hợp lệ không tự biết đã thu hồi |
| Lỗi nguồn xác minh | RS cần chính sách khi AS không khả dụng | RS cần chính sách khi khóa/cấu hình/kiểm tra trạng thái không sẵn sàng |

JWT có thể chứa các đoạn `header.payload.signature`, còn opaque thường là một chuỗi không tự mô tả đối với RS. **Đừng dùng cấu trúc có dấu chấm hay độ dài token để suy ra tính hợp lệ**. Quy trình xác minh phải phù hợp đúng loại token mà AS đã phát hành và RS chấp nhận.

## 14. Tình huống tổng hợp: Orders API và token rỗng

Giả sử API yêu cầu scope `orders:read` và audience `https://api.example.com/orders`.

**Tình huống A — Frontend chưa có token.** Nó gửi `Authorization: Bearer `. RS xác định credential rỗng, trả lỗi theo chính sách, không gọi AS và không đọc đơn hàng. Frontend hiển thị trạng thái cần đăng nhập/khôi phục token theo logic sản phẩm, không gửi lại vô hạn cùng request sai.

**Tình huống B — Frontend có token nhưng đã bị thu hồi.** Nó gửi `Authorization: Bearer opq_XY7...`. Parser cho qua; RS introspect, nhận `active: false`. RS trả 401 `invalid_token`, không thực hiện nghiệp vụ.

**Tình huống C — Token hợp lệ nhưng dành cho Billing API.** RS nhận `active: true` nhưng audience không khớp. Nó từ chối; `active` không đủ để truy cập.

**Tình huống D — Token hợp lệ, scope đúng, nhưng user không sở hữu đơn hàng.** RS kiểm tra ACL/tenant và từ chối dù đã xác minh token.

**Tình huống E — AS timeout.** Token không rỗng, RS không có cache còn hạn. RS không đoán token hợp lệ, trả lỗi phụ thuộc phù hợp, ghi metric `introspection_failures_total` thay vì tăng `auth_empty_credential_total`.

Từng tình huống tương ứng **một lớp kiểm tra khác nhau**. Tách lớp giúp hệ thống bảo mật tốt hơn và dễ sửa lỗi hơn.

## 15. Checklist triển khai

- [ ] Phân biệt `missing`, `empty`, `malformed` và `present` trong parser Bearer.
- [ ] Với route bảo vệ, request thiếu/rỗng bị từ chối **trước introspection và trước handler nghiệp vụ**.
- [ ] Parser dùng ngữ nghĩa HTTP authentication scheme đúng, không phân biệt chữ hoa/thường ở `Bearer`.
- [ ] Không dùng `startsWith("Bearer")` hoặc chỉ kiểm tra header tồn tại để quyết định đã xác thực.
- [ ] Kiểm tra credential rỗng/whitespace, dấu phân tách, ký tự không hợp lệ, nhiều header và nhiều phương thức truyền token.
- [ ] Có giới hạn độ dài header hợp lý, kiểm thử qua gateway/proxy thực tế.
- [ ] Không lưu raw access token, header Authorization hay credential introspection vào log.
- [ ] Không tạo key cache hoặc gọi AS bằng token rỗng; phân biệt lỗi AS với token không hoạt động.
- [ ] Với token không rỗng, kiểm tra `active`, issuer/tenant, audience, scope, thời hạn, quyền theo tài nguyên.
- [ ] Có chính sách TTL cache và phát hiện thu hồi; không dùng `active: true` sau khi hết hiệu lực.
- [ ] Khi AS lỗi và cache miss, không tự chuyển sang anonymous hoặc cho phép request bảo vệ.
- [ ] Không yêu cầu bearer token trên các request công khai/CORS preflight nếu chính sách route không cần.
- [ ] Test mọi trường hợp thiếu/rỗng/malformed, cùng side effect và phản hồi HTTP tương ứng.
- [ ] Theo dõi các loại lỗi riêng biệt để phân biệt lỗi client, gateway, AS và phân quyền nghiệp vụ.

## 16. Câu hỏi tự kiểm tra

**1. Vì sao `Authorization: Bearer` và `Authorization: Bearer abc123` không thể được xử lý giống nhau?**

Bởi trường hợp đầu không có giá trị credential; phải từ chối ở parser. Trường hợp thứ hai có chuỗi token, có thể đưa tới xác minh dù chưa biết hợp lệ hay không.

**2. Một đoạn code kiểm tra `if (authorizationHeader)` rồi cho phép request có an toàn không?**

Không. Nó chỉ biết header tồn tại, không biết token có rỗng, đúng scheme, đã được AS xác minh và đủ quyền hay chưa.

**3. Có nên gọi introspection khi token rỗng để AS trả `active: false` không?**

Không nên. RS đã biết không có token để xác minh; chặn tại biên giúp giảm tải, tránh lỗi giao thức và không tạo cache key rỗng.

**4. Vì sao `Bearer null` không hoàn toàn giống `Bearer` trống?**

`null` là một chuỗi không rỗng được gửi qua HTTP. Nó có thể do lỗi client, nhưng RS không tự biến nó thành quyền; phải xử lý theo cú pháp/hợp đồng và xác minh nếu phù hợp.

**5. Khi AS timeout với token có giá trị, vì sao không nên trả `invalid_token` mặc định?**

Vì AS timeout là lỗi phụ thuộc xác minh, không phải bằng chứng token hết hiệu lực. RS phải fail closed khi không có cache còn hạn và sử dụng mã lỗi dịch vụ phù hợp.

**6. Token không rỗng, introspection trả `active: true`; user có `orders:read` nhưng cố đọc đơn hàng của người khác. RS có thể cho phép không?**

Không. Scope và trạng thái token không thay thế kiểm tra quyền trên đối tượng, tenant và ownership.

**7. Client gửi Bearer token hợp lệ ở request nghiệp vụ nhưng preflight OPTIONS không có Authorization. Có nên coi preflight là token rỗng và chặn toàn bộ CORS không?**

Không máy móc. CORS preflight cần xử lý theo chính sách của route/gateway; request nghiệp vụ thật vẫn bắt buộc kiểm tra access token.

## Ghi nhớ

**Kiểm tra token rỗng là cổng đầu tiên của token validation**, không phải toàn bộ quá trình xác minh token. Với các endpoint yêu cầu OAuth 2.0 Bearer access token, cần phát hiện sớm **thiếu header, thiếu credential, whitespace và cú pháp sai**, từ chối không cấp quyền và **không gửi token rỗng đến introspection**. Chỉ khi có một giá trị phù hợp để xác minh, Resource Server mới kiểm tra trạng thái qua AS, rồi áp dụng audience, scope, thời hạn và quyền nghiệp vụ trên tài nguyên cụ thể.

Hệ thống an toàn phải **phân biệt token rỗng, token không hợp lệ và lỗi Authorization Server**; cache không giữ trạng thái sai; khi không có bằng chứng hợp lệ thì **fail closed**. Dù access token là opaque hay JWT, **một chuỗi không rỗng chưa bao giờ tự đủ để cấp quyền**.

**Tài liệu tham khảo:** [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
