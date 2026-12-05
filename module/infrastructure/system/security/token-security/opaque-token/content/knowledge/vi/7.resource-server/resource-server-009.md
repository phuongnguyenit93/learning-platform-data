# Từ chối truy cập tại Resource Server khi dùng opaque access token

> **Chương:** Resource Server  
> **Bài học:** Từ chối truy cập  
> **Bối cảnh:** OAuth 2.0 sử dụng opaque access token; Resource Server (RS) kiểm tra trạng thái token qua introspection tại Authorization Server (AS).  
> **Mục tiêu:** Phân biệt lỗi xác thực, lỗi thiếu quyền và lỗi hạ tầng; lựa chọn mã HTTP cùng `WWW-Authenticate` phù hợp; triển khai từ chối truy cập an toàn, nhất quán và dễ vận hành.

## 1. Tại sao từ chối truy cập là một phần của thiết kế bảo mật?

Một Resource Server bảo vệ các API như `GET /orders/123` hoặc `POST /payments/refunds`. Mỗi request cần đi qua ít nhất hai câu hỏi:

1. **Request được xác thực bằng một access token hợp lệ cho RS này không?**
2. **Chủ thể được token đại diện có đủ quyền thực hiện hành động trên tài nguyên cụ thể không?**

Nếu một câu trả lời là “không”, RS **không được thực hiện hành động được bảo vệ**. Nếu RS **không thể xác minh** do introspection timeout, phản hồi hỏng hoặc dịch vụ phụ thuộc lỗi, nó cũng không có bằng chứng để cho request đi qua. Tuy vậy, cần phân biệt lý do từ chối để client xử lý đúng, hệ thống vận hành dễ điều tra và không tiết lộ thông tin nhạy cảm.

Ví dụ cùng một yêu cầu `GET /orders/123` có thể bị từ chối vì những nguyên nhân khác nhau:

| Nguyên nhân | Ví dụ cụ thể | Nhóm quyết định |
| --- | --- | --- |
| Thiếu credential | Không có header `Authorization` | Chưa xác thực |
| Access token không hợp lệ | Token không tồn tại, hết hạn hoặc đã bị thu hồi | Xác thực thất bại |
| Token dành cho API khác | `aud` chỉ có Payments API, request đến Orders API | Không chấp nhận token tại RS này |
| Token thiếu scope | Chỉ có `orders:read`, nhưng request cần `orders:write` | Thiếu quyền theo phạm vi cấp |
| Không có quyền trên tài nguyên | Token đúng scope nhưng đơn hàng thuộc tenant khác | Phân quyền nghiệp vụ thất bại |
| Không xác minh được token | AS không phản hồi introspection; RS không có cache hợp lệ | Lỗi hạ tầng xác minh |

Hai quyết định đầu là **authentication/token validation**, những quyết định sau liên quan **authorization**. Khái niệm này giúp RS dùng mã lỗi rõ ràng: thiếu hoặc sai credential thường là `401`; token hợp lệ nhưng không đủ scope hoặc quyền thường là `403`; lỗi hệ thống xác minh thường là `503`. Với tài nguyên nhạy cảm, RS có thể chủ động trả `404` thay cho `403` để tránh tiết lộ tài nguyên tồn tại, nếu chính sách API chọn cách này.

## 2. Đường đi của một quyết định từ chối

Opaque access token thường là một chuỗi bí mật khó đoán. RS **không tự giải mã** để biết chủ thể, scope, audience hoặc thời hạn. Nó dùng một nguồn trạng thái đáng tin cậy, phổ biến là **OAuth 2.0 Token Introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html).

```mermaid
flowchart TD
    A[Request đến Resource Server] --> B{Bearer credential hợp lệ về cú pháp?}
    B -->|Không có| C[401 Unauthorized]
    B -->|Sai cú pháp/nhập nhằng| D[400 invalid_request]
    B -->|Có| E[Tra introspection hoặc cache hợp lệ]
    E --> F{Có kết quả trạng thái đáng tin?}
    F -->|Không: timeout/5xx/schema lỗi| G[503 hoặc lỗi nội bộ phù hợp; fail closed]
    F -->|Có| H{active chính xác là true?}
    H -->|Không| I[401 invalid_token]
    H -->|Có| J{Issuer/audience/hạn/binding đúng?}
    J -->|Không| I
    J -->|Có| K{Scope đủ?}
    K -->|Không| L[403 insufficient_scope]
    K -->|Có| M{Có quyền trên đối tượng?}
    M -->|Không| N[403 hoặc 404 theo chính sách]
    M -->|Có| O[Cho phép xử lý request]
```

Sơ đồ dùng các mã phổ biến, không áp đặt một lựa chọn duy nhất cho mọi lỗi ứng dụng. Chẳng hạn hệ thống có thể trả `500` nếu lỗi cấu hình cục bộ không thể xử lý; lỗi cú pháp yêu cầu bảo mật không giống lỗi xác thực. Điều **bắt buộc về mặt nguyên tắc** là không biến trường hợp thiếu bằng chứng xác minh thành cho phép.

### Ba tầng xác minh cần tách biệt

- **Tầng 1 – Token còn hoạt động:** `active: true` từ AS tin cậy, chưa quá hạn theo hợp đồng hệ thống và không vi phạm ràng buộc token.
- **Tầng 2 – Token được dùng ở đây:** đúng issuer, audience; có scope hoặc quyền sử dụng endpoint theo chính sách RS.
- **Tầng 3 – Chủ thể có quyền với tài nguyên này:** kiểm tra owner, tenant, quan hệ thành viên, trạng thái đối tượng và các yêu cầu bảo mật nghiệp vụ.

`active: true` chỉ giải quyết một phần tầng đầu. Ngược lại, một user có quyền trong database cũng không thể bỏ qua việc trình access token hợp lệ.

## 3. Phân biệt HTTP 400, 401, 403, 404 và 503

Các mã này truyền đạt các tình huống khác nhau. Trong OAuth Bearer Token Usage, [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) xác định một số giá trị lỗi chuẩn có thể đặt trong header `WWW-Authenticate`.

| HTTP | Khi nào nên dùng | Bearer error nếu phù hợp | Client nên làm gì? |
| --- | --- | --- | --- |
| **400 Bad Request** | Yêu cầu chứa tham số bearer sai cú pháp, lặp cách truyền token hoặc lỗi request kiểu `invalid_request` | `invalid_request` | Sửa cấu trúc request; không giải quyết bằng refresh mù quáng |
| **401 Unauthorized** | Endpoint yêu cầu access token nhưng thiếu token; hoặc token đã được trình không hợp lệ | Thiếu token: thường không kèm `error`; token sai: `invalid_token` | Cung cấp token đúng hoặc thực hiện refresh/đăng nhập theo luồng hợp lệ |
| **403 Forbidden** | Token hợp lệ nhưng thiếu scope; hoặc principal không được phép thực hiện thao tác | Thiếu scope: `insufficient_scope`; các lỗi ACL có thể không dùng mã Bearer | Không tự retry bằng cùng token; cần quyền phù hợp |
| **404 Not Found** | Không có tài nguyên; hoặc chính sách cố ý không tiết lộ tài nguyên bị cấm | Thường không cần lỗi Bearer riêng | Không suy luận chắc chắn đối tượng tồn tại hay không |
| **503 Service Unavailable** | AS hoặc hạ tầng introspection không sẵn sàng, thiếu kết quả xác thực đáng tin cậy | Không dùng `invalid_token` nếu chưa xác minh token | Retry có kiểm soát, tôn trọng `Retry-After` khi được cung cấp |

`401` có tên “Unauthorized” trong HTTP nhưng thường biểu thị **chưa xác thực hợp lệ**; `403` biểu thị server **đã hiểu request nhưng từ chối thực hiện**. Với request token thiếu hoặc không hợp lệ, một resource server bảo vệ bằng Bearer thường gửi header `WWW-Authenticate: Bearer ...` theo quy ước của RFC 6750.

**Lưu ý:** Trường hợp API có nhiều cơ chế xác thực, lỗi về hạ tầng, ràng buộc đặc biệt hoặc chính sách che giấu tài nguyên có thể yêu cầu kết hợp status/header phù hợp hơn. Không biến bảng thành quy tắc “cứ mọi lỗi khác 200 đều là `401`”.

## 4. Không có token hoặc cách gửi token không hợp lệ

Một client gọi API bảo vệ mà không gửi credential:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Phản hồi có thể là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Khi **hoàn toàn không có thông tin xác thực**, RFC 6750 khuyến nghị không đưa mã `error` hoặc thông tin lỗi bổ sung vào challenge. Vì vậy không nhất thiết trả `invalid_token` nếu client còn chưa trình token.

Nếu client gửi header sai cú pháp hoặc gây nhập nhằng cách lấy token, xử lý ở lớp parse:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer
```

Ví dụ này không có giá trị token; RS có thể trả lỗi `invalid_request` theo hợp đồng API:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
```

Các nguyên tắc:

- Chỉ nhận access token từ phương thức được cấu hình, ưu tiên `Authorization: Bearer <token>`; không tự tìm token trong query string hoặc body khi API không cho phép.
- Nếu request có nhiều phương thức truyền bearer token hoặc các header `Authorization` mâu thuẫn, từ chối; **không tự chọn một giá trị để bỏ qua phần còn lại**.
- Giới hạn độ dài header và token trước khi cấp phát bộ nhớ/tra cứu. Trả lỗi an toàn, không phản chiếu nội dung token thô.
- Không cho phép client tự khai `X-Authenticated-User`, `X-Scope` hoặc `X-Token-Active` để bỏ qua lớp kiểm token.
- Không coi các ký tự của opaque token là JWT payload, không suy luận quyền từ tiền tố hoặc độ dài của token.
- Bảo đảm HTTPS; client không nên đưa bearer token vào URL, log, trình duyệt history hoặc telemetry.

Các request CORS preflight (`OPTIONS`) của trình duyệt cần được xử lý theo chính sách CORS tin cậy, không hiểu việc preflight không mang Bearer token là một lỗi token của request nghiệp vụ kế tiếp. Điều này không có nghĩa bất kỳ origin nào cũng được phép gọi API hoặc được cấp quyền; phản hồi CORS phải nằm trong danh sách nguồn và phương thức được cho phép.

## 5. Introspection trả `active: false`: từ chối token không hoạt động

Trong mô hình opaque reference token, RS thường gửi token qua HTTPS đến introspection endpoint do AS cấu hình, với chính **credential của RS**, ví dụ:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Điểm quan trọng: **HTTP 200 ở introspection là trạng thái của yêu cầu tra cứu**, không có nghĩa access token hợp lệ. RS phải kiểm thuộc tính JSON `active` có giá trị boolean `true` thực sự hay không.

Nếu `active: false`, RS thường từ chối request gốc với:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

AS có thể trả `active: false` trong nhiều trường hợp: token không tồn tại, hết hạn, đã bị thu hồi, hoặc RS không được quyền biết trạng thái của token. **Không nên tiết lộ cho client lý do chi tiết** chỉ từ một phản hồi `active: false`. Ví dụ, thông báo “token của user-42 vừa bị quản trị viên A thu hồi lúc ...” vừa không cần thiết cho client vừa tăng rủi ro lộ thông tin.

### Khi introspection trả `active: true`

Ví dụ metadata:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893492900
}
```

Theo RFC 7662, **`active` là trường bắt buộc; metadata khác là tùy chọn theo chuẩn**. Một RS có thể thiết lập hợp đồng chặt hơn yêu cầu AS phải trả `aud`, `iss`, `exp` để kiểm token. Nếu hợp đồng yêu cầu mà phản hồi thiếu các trường này, **không tự cho qua**. Tách trường hợp đó thành lỗi xác minh hoặc lỗi cấu hình/tính toàn vẹn upstream phù hợp; tuyệt đối không coi metadata thiếu là bằng chứng quyền hợp lệ.

Đối với hợp đồng sử dụng metadata được chỉ định trong bài học:

- `iss` phải trùng issuer tin cậy đã cấu hình.
- `aud` phải chứa định danh Resource Server hiện tại.
- `exp` phải là số giây Unix time hợp lệ và lớn hơn thời gian hiện tại; `nbf` nếu có cần được xét.
- `scope` được phân tách bằng khoảng trắng, so khớp từng scope chính xác.
- Nếu token sender-constrained (mTLS, DPoP), RS cần kiểm thêm bằng chứng sở hữu khóa/chứng chỉ theo chuẩn tương ứng.

Lỗi issuer, audience, expiry hoặc sender binding có thể được xử lý như **token không chấp nhận được tại RS này**, thường trả `401 invalid_token`. Quyết định này khác trường hợp token hợp lệ nhưng thiếu scope, được xử lý ở bước tiếp theo.

## 6. Đúng token nhưng thiếu scope: `403 insufficient_scope`

Giả sử `Orders API` yêu cầu:

```text
GET  /orders/123    => orders:read
POST /orders        => orders:write
DELETE /orders/123  => orders:delete
```

Client trình token có `scope: "orders:read"` để gọi `POST /orders`. Token có thể đang hoạt động, đúng issuer, đúng audience và chưa hết hạn; **nhưng thiếu quyền cho hành động ghi**.

Phản hồi thường gặp:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

Trong [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html), `insufficient_scope` là lỗi Bearer dành cho request không có đủ scope; server **có thể** bao gồm thuộc tính `scope` để cho biết phạm vi cần thiết. Việc đưa danh sách scope vào response phải cân nhắc mức độ nhạy cảm của API: với thao tác quản trị hoặc thông tin phân quyền nội bộ, có thể trả thông điệp ít chi tiết hơn.

Ba sai lầm thường gặp:

1. **So khớp tiền tố:** `orders:read-all` không tự động bằng `orders:read`; hai scope chỉ liên hệ nếu chính sách được định nghĩa tường minh.
2. **Quên audience:** `orders:write` trong token dành cho Payments API vẫn không được sử dụng để gọi Orders API.
3. **Lấy scope làm quyền sở hữu:** `orders:read` không có nghĩa mọi chủ thể được xem mọi đơn hàng; RS còn kiểm owner/tenant/ACL.

Không nên dùng `401 invalid_token` cho token đã xác minh hợp lệ **chỉ vì thiếu scope**, vì client có thể hiểu sai và làm mới một token vẫn không có quyền tương ứng. Phía client cần hiểu cần grant hoặc scope phù hợp thay vì retry liên tục bằng cùng token.

## 7. Token hợp lệ và đủ scope nhưng không có quyền trên tài nguyên

Phân quyền **đối tượng** là nơi nhiều lỗ hổng nghiêm trọng xuất hiện. Ví dụ:

```text
Token:
  active   = true
  sub      = customer-42
  scope    = orders:read
  audience = Orders API

Resource:
  order_id = 123
  owner_id = customer-99
```

Mặc dù token hợp lệ và có `orders:read`, chủ thể `customer-42` không được tự động đọc đơn của `customer-99`. Tại RS, kiểm owner/tenant hoặc quan hệ ACL phải **từ chối**.

Hai cách đáp ứng phổ biến:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

Hoặc, nếu sản phẩm chọn chính sách che giấu sự tồn tại của tài nguyên:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

[RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) cho phép server cố ý dùng `404` thay cho `403` để tránh tiết lộ sự tồn tại của tài nguyên bị cấm. Điều quan trọng là **giữ chính sách nhất quán** với cả kết quả kiểm tra đường dẫn, danh sách, chi tiết, log và lỗi phụ thuộc.

Ví dụ nếu `GET /orders/123` trả 404 cho tài nguyên người dùng không sở hữu nhưng `DELETE /orders/123` trả 403 kèm tên chủ sở hữu, kẻ tấn công vẫn có thể suy ra tài nguyên tồn tại. Chính sách che giấu không thể chỉ áp dụng ở một endpoint.

### Mô hình nhiều tenant

Đối với SaaS nhiều khách hàng, chỉ kiểm `sub` hoặc owner chưa đủ. Thao tác có thể cần:

```text
principal.tenant_id == resource.tenant_id
AND principal.permission includes required_action
AND resource.status allows operation
AND principal has object-level access
```

Một số điều kiện có thể được đặt trong database query để tránh đọc nhầm tài nguyên, ví dụ truy vấn theo **cả `order_id` và `tenant_id` tin cậy**. Không lấy `tenant_id` do client tùy ý gửi làm nguồn sự thật, và không dùng `client_id` từ introspection làm bằng chứng quyền sở hữu nếu hệ thống chưa định nghĩa rõ quan hệ.

## 8. Khi không thể introspect: từ chối an toàn và phân loại lỗi

Một tình huống khác với `active: false` là **RS không nhận được một kết quả introspection đáng tin cậy**:

- AS bị timeout hoặc không kết nối được.
- AS trả HTTP `5xx`, TLS certificate lỗi hoặc response không parse được.
- RS dùng credential sai, AS trả `401` cho **chính lời gọi introspection**.
- Response thiếu trường bắt buộc trong hợp đồng kiểm token.
- Cache RS đã hết TTL, hoặc token hết `exp`, không thể sử dụng dữ liệu cũ.

Trong các trường hợp này, RS **không được suy ra `active: true` từ việc token có vẻ đúng định dạng**. Chính sách cơ bản là *fail closed*: không thực hiện hành động bảo vệ khi chưa đủ bằng chứng.

Một response phù hợp cho lỗi upstream tạm thời:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{"type":"about:blank","title":"Service Unavailable","status":503}
```

`Retry-After` là ví dụ khi server có cơ sở đề nghị thời gian retry; nếu không biết, có thể bỏ header này. Lỗi cấu hình cố định trong RS có thể được phản ánh thành `500` theo thiết kế vận hành; không nhất thiết mọi lỗi nội bộ đều là `503`.

### Vì sao không trả `401 invalid_token` cho lỗi introspection?

Nếu AS trả `401` cho **RS** vì sai client secret, đó là lỗi của mối quan hệ RS–AS. Chưa có bằng chứng nào rằng **access token của người dùng** không hợp lệ. Nếu RS trả `401 invalid_token` cho client cuối, client có thể liên tục refresh/đăng nhập lại mà vẫn không giải quyết được sự cố.

Ngược lại, nếu AS trả **HTTP `200` với `{"active": false}`**, đó mới là kết quả xác minh trạng thái token, và RS có căn cứ trả `401 invalid_token`.

| Kết quả gọi AS | Ý nghĩa | Hành động của RS |
| --- | --- | --- |
| `200 {"active": true, ...}` | Token active theo AS; còn phải kiểm điều kiện RS | Tiếp tục xác minh audience/scope/expiry/quyền |
| `200 {"active": false}` | Token không active hoặc không được AS tiết lộ trạng thái | Từ chối, thường `401 invalid_token` |
| `401` hoặc `403` tại endpoint introspection | Credential/quyền **của RS** có vấn đề | Từ chối request cuối, báo lỗi nội bộ, không tự gắn `invalid_token` |
| `429`, `5xx`, timeout, TLS lỗi | Hạ tầng hoặc giới hạn tải | Giới hạn retry, circuit breaker, fail closed |
| `200` nhưng JSON/schema không hợp lệ | Không đủ dữ kiện để tin kết quả | Từ chối và giám sát lỗi tích hợp |

Nếu một hợp đồng cụ thể cho phép dùng **cache introspection còn hiệu lực** khi AS lỗi, RS có thể áp dụng chính sách đó cho các endpoint được chỉ định. Cache đã quá hạn không được “hồi sinh” token; với lệnh thanh toán hoặc thay đổi quyền, có thể yêu cầu trạng thái mới ở mỗi request theo yêu cầu rủi ro.

## 9. Cache introspection và cửa sổ thu hồi

Opaque token có thể bị AS thu hồi trước `exp`, nhưng RS có thể vẫn giữ phản hồi `active: true` trước đó trong cache. Vì vậy, ngay cả một RS tuân thủ luồng kiểm tra vẫn có thể **chưa nhìn thấy lệnh thu hồi** nếu TTL dài.

```text
10:00:00  RS introspect access token A -> active=true.
          Cache A trong 30 giây.
10:00:05  AS thu hồi A.
10:00:10  RS dùng cache cũ -> A có thể vẫn được chấp nhận.
10:00:30  Cache hết hạn -> RS introspect lại -> active=false.
          Những request sau bị từ chối với invalid_token.
```

Đây là **một cửa sổ độ cũ của trạng thái**, không phải AS chưa thu hồi. Để đáp ứng mục tiêu thu hồi, RS cần phối hợp với AS về TTL, invalidation và nhất quán của token store.

Ví dụ giới hạn cache khi có `exp`:

```text
remaining = exp - now - safety_margin
cache_ttl = max(0, min(configured_max_ttl, remaining))
```

`exp` và `now` đều tính bằng giây Unix time. **Không cache `active: true` vượt quá `exp`**; ngay cả khi cache hit, RS cần kiểm tra thời hạn hiện tại. Với API cần audience, issuer hoặc expiry bắt buộc, AS phải cung cấp metadata đó theo hợp đồng; không tự suy đoán thông tin thiếu.

Khi sử dụng cache:

- Key phải tránh lộ token thô; cân nhắc HMAC của token, kèm issuer và ngữ cảnh RS nếu có nhiều bên hỏi.
- Không cache lỗi `5xx`, timeout hoặc lỗi parse thành kết quả `active: true`.
- Nếu cache `active: false`, chọn TTL ngắn và cân nhắc chống lạm dụng; các thay đổi cấu hình/luồng cấp token có thể làm dữ liệu cũ không còn phù hợp.
- Khi AS gửi sự kiện thu hồi, cần cơ chế **invalidation đáng tin cậy**; nhưng vẫn phải có TTL hữu hạn phòng sự kiện đến trễ hoặc mất.
- Dữ liệu cache có thể gồm thông tin cá nhân (`sub`, `client_id`, scope), nên giới hạn quyền truy cập, retention và log.

Không đánh đồng **cache xác minh token** với **cache quyết định phân quyền đối tượng**. ACL, owner và tenant có thể thay đổi mà token không thay đổi; lớp authorization phải có chính sách độ mới riêng.

## 10. Từ chối khi token ràng buộc người trình không thỏa điều kiện

Hệ thống có thể dùng **sender-constrained access token** để giảm nguy cơ token bị đánh cắp rồi phát lại, ví dụ:

- **mTLS-bound token:** token được ràng buộc với chứng chỉ client theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html).
- **DPoP-bound token:** client trình bằng chứng sở hữu khóa theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html).

Với loại token này, RS không thể chỉ kiểm `active: true`, scope và audience. Nó còn cần kiểm rằng request hiện tại thực sự đến từ bên chứng minh được quyền sở hữu khóa/chứng chỉ hợp lệ.

Các trường hợp từ chối gồm:

- Thiếu bằng chứng DPoP khi endpoint bắt buộc DPoP.
- Chữ ký hoặc claim của DPoP proof không hợp lệ; `htu`/`htm` không khớp request; proof bị phát lại trong cửa sổ chống replay.
- Chứng chỉ mTLS của client không phù hợp ràng buộc với access token.
- Client cố trình token bound theo một cơ chế như bearer token thông thường ở endpoint không hỗ trợ cách này.

Mã HTTP và `WWW-Authenticate` cụ thể phải theo **cơ chế xác thực đang được cấu hình** và đặc tả tương ứng, không tự động dùng đúng chuỗi challenge của Bearer cho mọi lỗi DPoP/mTLS. Nguyên tắc không đổi: **nếu ràng buộc token không được xác minh, không cho truy cập**.

## 11. Thiết kế response từ chối dễ dùng nhưng không tiết lộ bí mật

Một response từ chối thường phục vụ hai đối tượng: **client** cần biết nên xin token mới, sửa request hay ngừng thao tác; **vận hành** cần biết loại lỗi để điều tra. Không nên đẩy dữ liệu nhạy cảm từ nội bộ AS/RS ra response công khai.

Mẫu body JSON dùng [RFC 9457 Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html):

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"

{
  "type": "https://api.example.com/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this operation."
}
```

Đường dẫn `type` trong ví dụ là địa chỉ minh họa; nếu hệ thống dùng problem type riêng, phải có tài liệu phù hợp. Body lỗi không bắt buộc phải có mọi trường, nhưng các trường công khai nên ổn định để client xử lý nhất quán. Với lỗi Bearer, **header `WWW-Authenticate` vẫn là kênh theo chuẩn**; body JSON chỉ bổ sung thông tin cho API.

### Nên và không nên trả ra ngoài

| Nên | Không nên |
| --- | --- |
| Mã HTTP đúng loại, error code ổn định | Token thô, refresh token, client secret, cookie phiên |
| Thông điệp đủ giúp sửa request | Nội dung đầy đủ của introspection response với `sub`, scope, audience nhạy cảm |
| Correlation/request ID không chứa bí mật | SQL query, stack trace, khóa ký, tên bảng, dữ liệu tenant khác |
| `scope` thiếu khi thực sự hữu ích và không nhạy cảm | Thông tin chi tiết “ai thu hồi token”, tài khoản/thiết bị của người khác |
| `Cache-Control: no-store` cho phản hồi nhạy cảm | Trạng thái token có thể bị cache công khai không kiểm soát |

Tránh dùng chính nội dung token làm correlation ID. Có thể tạo request ID ngẫu nhiên; nếu cần phân tích theo token, dùng định danh nội bộ hoặc mã băm/HMAC được bảo vệ với quy trình retention phù hợp.

### CORS, cache và proxy

- Trình duyệt chỉ đọc được response qua CORS khi API cho phép origin tương ứng; CORS **không thay thế xác thực và phân quyền**.
- Gateway hoặc proxy cần giữ nguyên ý nghĩa `401`/`403` và các header xác thực được phép; không tự chuyển tất cả `403` thành `401` gây lỗi refresh vô tận.
- Với dữ liệu nhạy cảm, phản hồi lỗi và thành công nên có chính sách cache phù hợp; việc dùng `Cache-Control: no-store` là một biện pháp đơn giản cho response cá nhân hóa.
- Hạn chế hiển thị khác biệt về thời gian/metadata giữa “không tồn tại” và “không có quyền” khi chọn chiến lược che giấu tài nguyên.

## 12. Pseudocode: bộ quyết định từ chối của Orders API

Ví dụ JavaScript dưới đây tập trung vào **logic quyết định**. Các hàm `introspectWithTimeout` và `fetchOrderForAuthorization` được giả định đã xác thực/kết nối tới nguồn tin cậy. Đây là mã minh họa để hiểu luồng, chưa phải middleware production hoàn chỉnh.

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

function reject(status, code, challenge) {
  return { allowed: false, status, code, challenge };
}

function parseBearerAuthorization(headerValues) {
  // Framework cần trả đủ các giá trị header Authorization.
  // Nhiều header hoặc nhiều phương pháp truyền token bị từ chối.
  if (!Array.isArray(headerValues) || headerValues.length === 0) {
    return { error: "missing" };
  }
  if (headerValues.length !== 1) return { error: "malformed" };

  const header = headerValues[0];
  if (typeof header !== "string" || header.length > 8192) {
    return { error: "malformed" };
  }

  // Bearer auth scheme không phân biệt hoa/thường.
  const match = /^Bearer +([A-Za-z0-9._~+\/-]+=*)$/i.exec(header);
  return match ? { token: match[1] } : { error: "malformed" };
}

async function decideReadOrder({ authorizationHeaders, orderId }) {
  const parsed = parseBearerAuthorization(authorizationHeaders);
  if (parsed.error === "missing") {
    return reject(401, "missing_token", 'Bearer realm="orders-api"');
  }
  if (parsed.error) {
    return reject(
      400, "invalid_request",
      'Bearer realm="orders-api", error="invalid_request"'
    );
  }

  let info;
  try {
    // Introspection qua HTTPS, RS có credential riêng, timeout hữu hạn.
    // Throw nếu network/TLS/HTTP upstream/schema có lỗi.
    info = await introspectWithTimeout(parsed.token);
  } catch {
    // Không thể xác minh khác với token đã được xác minh là inactive.
    return reject(503, "verification_unavailable");
  }

  if (info.active !== true) {
    return reject(
      401, "invalid_token",
      'Bearer realm="orders-api", error="invalid_token"'
    );
  }

  const now = Math.floor(Date.now() / 1000);
  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];
  const validContext =
    info.iss === EXPECTED_ISSUER &&
    audiences.includes(ORDERS_AUDIENCE) &&
    Number.isSafeInteger(info.exp) &&
    info.exp > now &&
    (info.nbf == null ||
      (Number.isSafeInteger(info.nbf) && info.nbf <= now));

  if (!validContext) {
    return reject(
      401, "invalid_token",
      'Bearer realm="orders-api", error="invalid_token"'
    );
  }

  // Đúng theo RFC 7662: scope là chuỗi phân cách bằng dấu cách.
  if (typeof info.scope !== "string") {
    return reject(503, "invalid_introspection_contract");
  }
  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return reject(
      403, "insufficient_scope",
      'Bearer realm="orders-api", error="insufficient_scope"'
    );
  }

  let order;
  try {
    // Truy vấn bao gồm tenant/ACL phù hợp với mô hình nghiệp vụ.
    order = await fetchOrderForAuthorization(orderId);
  } catch {
    return reject(503, "resource_lookup_unavailable");
  }

  if (!order || order.customerId !== info.sub) {
    // Chính sách API này chọn 404 để che giấu đơn hàng không có quyền xem.
    return reject(404, "not_found");
  }

  return { allowed: true, principal: info.sub, order };
}
```

**Giới hạn và yêu cầu triển khai thật:**

- Đoạn mã nhận token đã được framework trích từ **header**, và giả định middleware đã từ chối các cách truyền token khác (query/body) và các header trùng bị proxy gộp. Nếu framework chỉ cung cấp chuỗi header đã bị gộp, cần phát hiện trường hợp nhập nhằng tại tầng HTTP/gateway.
- `introspectWithTimeout` phải chứng thực AS, giới hạn nội dung response, xác thực schema và phân biệt `active: false` với lỗi hạ tầng. Các trường như `aud`, `iss`, `exp` là bắt buộc **theo hợp đồng của ví dụ**, mặc dù RFC 7662 định nghĩa chúng là tùy chọn.
- `scope` thiếu có thể được hệ thống quy định là token không có scope, hoặc vi phạm hợp đồng introspection. Ví dụ chọn **lỗi hợp đồng** để tránh xử lý mơ hồ; API cụ thể phải quy định rõ.
- Hàm minh họa chỉ xử lý loại principal là khách hàng. Với client credentials, dịch vụ nội bộ và tenant phức tạp cần các nhánh phân quyền riêng; không dùng so sánh owner này cho mọi loại token.
- Nếu dùng mTLS/DPoP, phải kiểm bằng chứng trước khi cho phép. Middleware còn phải kiểm rate limit, audit, CORS, bảo vệ response và đường lỗi.
- Đối với request thanh toán có tác động, cần áp dụng idempotency/concurrency control ở tầng nghiệp vụ; lỗi xác thực không phải lý do cho phép request đã bị từ chối chạy một phần.

## 13. API Gateway và nhiều Resource Server: từ chối tại đâu?

Một hệ thống có thể đặt introspection ở **API Gateway**, sidecar hoặc middleware chung. Khi đó nhiều lớp tham gia quyết định:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant R as Orders Resource Server
    participant DB as Orders Data
    C->>G: GET /orders/123 + Bearer token
    G->>AS: Introspect bằng credential tin cậy
    AS-->>G: active=true + aud + scope + sub
    G->>G: Kiểm token và quyền truy cập tuyến
    alt Token hoặc scope không được phép
        G-->>C: 401 hoặc 403
    else Token hợp lệ cho tuyến
        G->>R: Chuyển principal được bảo vệ
        R->>DB: Kiểm owner/tenant của đơn
        alt Không có quyền với đơn
            R-->>G: 404 hoặc 403 theo chính sách
            G-->>C: Phản hồi từ chối
        else Có quyền
            R-->>G: Dữ liệu đơn
            G-->>C: 200 OK
        end
    end
```

Ở đây, gateway **không được tin** header `X-User-Id`, `X-Scope`, `X-Principal` do client gửi. Nó phải loại bỏ/ghi đè các header này, đồng thời dùng kết nối nội bộ được xác thực để backend chỉ chấp nhận thông tin principal từ gateway đáng tin cậy.

Các điểm cần thiết kế:

- **Chính sách thống nhất:** Gateway kiểm token, nhưng RS vẫn kiểm owner/tenant và các quy tắc nghiệp vụ.
- **Không bỏ qua xác thực bằng tuyến phụ:** Backend không bị lộ trực tiếp ra Internet nếu nó chỉ dựa vào xác minh tại gateway; cần mạng nội bộ hoặc mTLS/định danh workload đáng tin cậy.
- **Lỗi nhất quán:** Gateway không chuyển timeout introspection thành `401 invalid_token`; RS không trả `200` rồi nhét `"error": "forbidden"` trong body.
- **Audience đúng RS:** Token chỉ dành cho Orders API không được gateway dùng để gọi Payments API; nếu cần gọi downstream khác, phải thiết kế cơ chế ủy quyền/token exchange phù hợp.
- **Log có liên kết:** Gateway và RS nên dùng request ID tương quan, nhưng không gửi bearer token thô trong trace.

## 14. Những tình huống thực tế cần quyết định

Giả sử hệ thống có:

```text
Authorization Server: https://auth.example.com
Orders API audience: https://api.example.com/orders
Payments API audience: https://api.example.com/payments
Scope GET /orders/{id}: orders:read
Scope POST /orders:    orders:write
```

Bảng sau giả định client gọi Orders API, RS đã cấu hình yêu cầu `iss`, `aud`, `exp` trong introspection và chính sách `404` cho đơn hàng không thuộc chủ thể:

| Trường hợp | Kết quả mong đợi | Điểm kiểm tra |
| --- | --- | --- |
| Không gửi `Authorization` | `401`, Bearer challenge không cần error | Thiếu credential |
| Header `Authorization: Bearer` không có token | `400 invalid_request` theo hợp đồng ví dụ | Sai cú pháp |
| Access token bị AS thu hồi | `401 invalid_token` | `active: false` |
| Token còn active nhưng `exp` đã qua | `401 invalid_token` | Thời hạn |
| Token có audience Payments API | `401 invalid_token` | Token không dành cho Orders API |
| Token đúng Orders audience, chỉ có `orders:read`, gọi `POST /orders` | `403 insufficient_scope` | Thiếu scope |
| Token đủ `orders:read`, đọc đơn người khác | `404` theo chính sách che giấu | Không có quyền tài nguyên |
| AS trả HTTP 200, body `{"active": false}` | `401 invalid_token` | Không nhầm HTTP 200 với `active` |
| AS trả HTTP 401 vì RS sai credential | `503` hoặc lỗi hạ tầng phù hợp | Không gán sai lỗi cho token client |
| AS timeout, cache không có hoặc đã quá hạn | `503`, fail closed | Thiếu bằng chứng xác minh |
| AS timeout, cache `active: true` vẫn còn TTL và token chưa `exp` | Theo chính sách cache của endpoint | Chỉ dùng dữ liệu còn hiệu lực |
| Token active, scope đúng, đủ quyền owner | Xử lý request | Đã qua đủ ba tầng |
| Client gửi Bearer token bằng query string trái chính sách | Từ chối, thường `400 invalid_request` | Không tự fallback sang kênh truyền không an toàn |

Các mã trên là **kết quả mong đợi của hợp đồng API minh họa**, không phải mọi hệ thống đều phải chọn cùng chính sách `404`, `503` hay cùng cách bắt lỗi cú pháp. Việc quan trọng là một nguyên nhân phải có hành vi ổn định và tương thích với tiêu chuẩn liên quan.

## 15. Audit, log và quan sát các quyết định từ chối

Một API an toàn vẫn cần đủ dữ liệu vận hành để giải thích “vì sao tỷ lệ từ chối tăng?”. Không nên giải quyết bằng cách in bearer token hoặc response introspection đầy đủ ra log.

Mẫu sự kiện audit **minh họa**:

```json
{
  "event": "resource_access_denied",
  "request_id": "req-8e2a",
  "resource_server": "orders-api",
  "operation": "orders.read",
  "result_http_status": 403,
  "reason_code": "insufficient_scope",
  "issuer_id": "auth-primary",
  "principal_ref": "internal-principal-reference",
  "timestamp": "2030-01-01T10:00:00Z"
}
```

Chỉ ghi principal khi nó đã được xác minh và việc ghi được chính sách bảo mật cho phép; nếu token không hợp lệ, không đoán hoặc log danh tính từ token thô. Không log `access_token`, `refresh_token`, `Authorization` header, session cookie hoặc nội dung body nhạy cảm.

Các chỉ báo nên theo dõi:

- Tỷ lệ `401` do thiếu token, token inactive, issuer/audience/time không hợp lệ.
- Tỷ lệ `403` do thiếu scope hoặc ACL; `404` bảo vệ tài nguyên theo chính sách.
- Tỷ lệ introspection `active: false`, lỗi upstream `401`/`429`/`5xx`, timeout và latency p95/p99.
- Tỷ lệ cache hit, TTL còn lại, lỗi invalidation và thời gian thu hồi thực sự áp dụng ở RS.
- Các dấu hiệu dò token, quét `resource_id`, gửi header sai lặp lại hoặc tăng bất thường lỗi xác thực.
- Mức độ lệch giữa gateway và backend nếu có hai tầng xác minh/phân quyền.

Mã `403` tăng có thể do thay đổi policy hợp lệ, bug mapping scope hoặc hành vi tấn công; cần đối chiếu release/configuration trước khi kết luận. Mục tiêu của audit là hiểu nguyên nhân mà **không biến log thành kho credential thứ hai**.

## 16. Kiểm thử để chắc chắn RS thật sự từ chối

Ngoài kiểm thử luồng thành công, bộ kiểm thử tích hợp cần bao gồm các đường từ chối có ý nghĩa:

| Ca kiểm thử | Điều cần xác nhận |
| --- | --- |
| Request không có Bearer header | `401`, challenge phù hợp, không thực thi nghiệp vụ |
| Bearer header sai cú pháp, nhiều credential hoặc token đặt sai kênh | Từ chối trước introspection hoặc theo policy; không chọn token nhập nhằng |
| AS trả `active: false` | `401 invalid_token`; không rò lý do thu hồi |
| AS trả `active: true` nhưng thiếu `aud`/`exp` bắt buộc | Từ chối theo hợp đồng, không mặc định chấp nhận |
| Token sai audience hoặc issuer | Không gọi logic nghiệp vụ được bảo vệ |
| Token có `scope=orders:read-all`, endpoint cần `orders:read` | Không coi chuỗi gần giống là đủ quyền nếu policy chưa định nghĩa |
| Scope thiếu nhưng token active | `403 insufficient_scope`, có/không có `scope` theo chính sách |
| Token đủ scope nhưng sai tenant/owner | `403` hoặc `404` đồng nhất ở các endpoint liên quan |
| AS introspection trả `401`, `5xx` hoặc timeout | Fail closed; phân biệt với `active: false`, không refresh vô hạn |
| Token hết hạn trong lúc cache vẫn còn | Token bị từ chối theo thời gian hiện tại |
| Token bị thu hồi trong cửa sổ cache | Đo độ trễ áp dụng thu hồi, đối chiếu mục tiêu đã định |
| DPoP/mTLS token thiếu bằng chứng hoặc chứng chỉ sai | Bị từ chối dù introspection trả `active: true` |
| Client gửi `X-User-Id` giả vào gateway | Header bị loại bỏ/ghi đè; backend không tin client |
| Hai tenant dùng cùng `order_id` cục bộ | Truy vấn và phân quyền luôn gắn tenant tin cậy |
| Quyền bị đổi giữa kiểm token và truy cập dữ liệu | Giao dịch/kiểm tra quyền tại thời điểm phù hợp, không cấp quyền dựa trên dữ kiện đã cũ |

Với request ghi có tác động tài chính, cần xác nhận **không có tác dụng phụ** trước khi quyết định xác thực/phân quyền hoàn tất. Đặt middleware kiểm token trước handler nghiệp vụ, và dùng transaction/idempotency phù hợp để tránh trạng thái không nhất quán do retry hoặc lỗi mạng.

## 17. Checklist trước khi vận hành

### Lớp giao thức và token

- [ ] Nhận Bearer token từ đúng kênh được cấu hình; từ chối request có nhiều credential nhập nhằng.
- [ ] Dùng introspection qua HTTPS, với xác thực của RS, timeout và giới hạn kích thước response.
- [ ] Phân biệt `active: false` với lỗi HTTP/TLS/timeout/schema tại endpoint introspection.
- [ ] Kiểm `iss`, `aud`, `exp`, `nbf` và ràng buộc sender theo hợp đồng triển khai.
- [ ] Không chấp nhận token chỉ dựa vào việc chuỗi có đúng định dạng hoặc request trước từng thành công.

### Lớp phân quyền và response

- [ ] Mapping scope đến endpoint/thao tác rõ ràng, so khớp chính xác.
- [ ] Kiểm owner, tenant, ACL và trạng thái tài nguyên độc lập với scope.
- [ ] `401` cho thiếu/sai token; `403` khi thiếu scope/quyền; `404` khi cần che giấu tài nguyên; `503` khi không thể xác minh.
- [ ] Dùng `WWW-Authenticate: Bearer` phù hợp RFC 6750; không tiết lộ bí mật trong challenge/body.
- [ ] Không cho request bị từ chối thực hiện tác dụng phụ.
- [ ] Gateway/backend không tin header danh tính do client tự gửi.

### Lớp vận hành

- [ ] Cache introspection có TTL hữu hạn, không vượt expiry; không fail open khi cache quá hạn.
- [ ] Thu hồi token và thay đổi quyền có thời gian áp dụng được đo và có SLA phù hợp.
- [ ] Có rate limit, audit, correlation ID và metric theo nhóm nguyên nhân từ chối.
- [ ] Không log bearer token, refresh token, session cookie hay metadata nhạy cảm không cần thiết.
- [ ] Kiểm thử trạng thái mất kết nối AS, lỗi credential introspection, đa vùng, cache cũ và phân quyền xuyên tenant.

## 18. Tự kiểm tra kiến thức

**Câu 1.** RS gọi AS introspection và nhận `HTTP 200` với body `{"active": false}`. RS nên trả gì?

**Trả lời:** Thường trả `401 Unauthorized` cùng Bearer `invalid_token`. HTTP 200 chỉ nói yêu cầu introspection được xử lý thành công, còn token không active.

**Câu 2.** AS trả `HTTP 401` cho RS vì credential introspection bị hết hạn. Có nên trả `401 invalid_token` cho client không?

**Trả lời:** Không. Đó là lỗi xác thực giữa RS và AS. RS phải từ chối thực hiện request nhưng báo lỗi hạ tầng/cấu hình phù hợp, thường là `503`, thay vì khẳng định token client sai.

**Câu 3.** Token active, đúng audience và chưa hết hạn nhưng thiếu `orders:write` cho `POST /orders`. Trạng thái nào phù hợp?

**Trả lời:** `403 Forbidden`, kèm `insufficient_scope` theo RFC 6750 khi API dùng Bearer. Cùng token được gửi lại không tự tạo thêm quyền.

**Câu 4.** Token đủ scope `orders:read`, nhưng `GET /orders/123` truy cập đơn của tenant khác. Tại sao không thể trả `200`?

**Trả lời:** Scope chỉ là phạm vi quyền cấp cho token; RS còn phải kiểm quyền tài nguyên. RS trả `403` hoặc `404` nếu chính sách muốn che giấu tồn tại của đơn hàng.

**Câu 5.** Token bị thu hồi ngay lúc 10:00:05 nhưng RS cache `active: true` đến 10:00:30. Có chắc 10:00:06 RS sẽ trả `401` không?

**Trả lời:** Không. Nếu không có invalidation và cache còn hiệu lực, RS có thể chưa quan sát được lệnh thu hồi. Cần thiết kế cache theo giới hạn thu hồi tối đa.

**Câu 6.** Nếu introspection timeout và RS không có cache hợp lệ, có thể tạm chấp nhận token để API không gián đoạn không?

**Trả lời:** Không. Fail closed: không cho phép hành động khi không có bằng chứng xác minh. Trả lỗi tạm thời phù hợp để client áp dụng retry có giới hạn.

**Câu 7.** Khi RS trả `404` để che giấu một đơn hàng, điều gì cần được giữ nhất quán?

**Trả lời:** Endpoint danh sách/chi tiết/ghi, thời gian và body lỗi nên không vô tình tiết lộ sự tồn tại hay owner của đơn hàng. Log nội bộ có thể giữ lý do từ chối an toàn, nhưng không được làm lộ cho client.

**Câu 8.** Một token DPoP-bound được introspect và trả `active: true`. Client không cung cấp DPoP proof hợp lệ. RS có được cho qua không?

**Trả lời:** Không. Token ràng buộc sender phải đáp ứng cả điều kiện trạng thái và bằng chứng sở hữu khóa ở request hiện tại.

## 19. Tài liệu chuẩn để đối chiếu

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò AS/RS/client, access token, grant và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách trình token, `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): trường `active`, metadata, phản hồi với token không hoạt động và yêu cầu bảo mật introspection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token và ảnh hưởng tới grant.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): xác định Resource Server/audience mục tiêu.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ngữ nghĩa `400`, `401`, `403`, `404`, `503` và header xác thực.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): định dạng phản hồi lỗi HTTP có thể mở rộng.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): ràng buộc access token với sender.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): khuyến nghị bảo mật OAuth 2.0 hiện đại.

> **Ghi nhớ:** Resource Server phải từ chối request khi token không hợp lệ, không dành cho RS, không đủ scope, không có quyền với tài nguyên, hoặc không thể xác minh an toàn. **`401`, `403`, `404`, `400` và `503` truyền đạt những nhóm nguyên nhân khác nhau.** Xử lý đúng các nhánh từ chối giúp bảo vệ dữ liệu, hỗ trợ client khắc phục hợp lệ và giữ hệ thống vận hành nhất quán mà không tiết lộ bí mật.
