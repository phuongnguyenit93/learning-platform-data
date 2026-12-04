# 401, 403 và WWW-Authenticate

Khi một client gọi API được bảo vệ bằng OAuth 2.0, **Resource Server (RS)** phải xác định access token có hợp lệ hay không và token có đủ quyền cho tài nguyên/hành động được yêu cầu hay không. Hai câu hỏi này tương ứng với hai lớp kiểm tra khác nhau: xác thực credential và ủy quyền truy cập. HTTP định nghĩa các mã trạng thái **401 Unauthorized** và **403 Forbidden** để biểu đạt những tình huống khác nhau; OAuth Bearer Token Usage bổ sung cách Resource Server gửi challenge qua header **`WWW-Authenticate`** và các mã lỗi như `invalid_token`, `invalid_request`, `insufficient_scope`.

Quy tắc thực tế quan trọng là: thiếu credential hoặc access token không hợp lệ thường dẫn đến `401`; token hợp lệ nhưng không đủ quyền thường dẫn đến `403`. Với Bearer token, `WWW-Authenticate` cho client biết phương thức xác thực được yêu cầu và, khi phù hợp, loại lỗi OAuth. Client cần đọc status code và challenge để quyết định đăng nhập/refresh, xin thêm quyền hay dừng yêu cầu. Không nên dùng refresh token để xử lý lỗi thiếu scope, cũng không nên retry vô hạn khi token bị từ chối.

Chủ đề này thuộc phạm vi OAuth 2.0/OIDC tổng quát cho web server, SPA, native app, API gateway và dịch vụ; không phụ thuộc Java, Spring hoặc framework cụ thể.

## 1. Hai lớp kiểm tra tại Resource Server

Một request đến API có thể qua hai bước khái quát:

1. **Xác thực access token:** RS kiểm tra token có được phát hành bởi issuer tin cậy, dành cho API này, còn hiệu lực và đáp ứng profile token được chấp nhận hay không.
2. **Ủy quyền:** nếu token hợp lệ, RS kiểm tra scope, quyền, vai trò, chủ sở hữu tài nguyên và policy nghiệp vụ có cho phép hành động hay không.

```mermaid
flowchart TD
    A[Client gọi API] --> B{Có thông tin xác thực?}
    B -- Không --> C[401 + WWW-Authenticate challenge]
    B -- Có --> D[Kiểm tra access token]
    D --> E{Token hợp lệ?}
    E -- Không --> F[401 + Bearer error invalid_token]
    E -- Có --> G[Kiểm tra scope và policy tài nguyên]
    G --> H{Được phép?}
    H -- Không --> I[403 Forbidden]
    H -- Có --> J[Thực hiện request]
```

Đây là mô hình phổ biến cho API được bảo vệ bằng Bearer access token. Một số hệ thống có thêm kiểm tra mạng, tenant, risk, trạng thái tài khoản hoặc quyền ở tầng nghiệp vụ. Các kiểm tra đó không thay thế xác minh token.

### 1.1. Xác thực token không đồng nghĩa với quyền truy cập

Một access token có chữ ký hợp lệ vẫn có thể không được phép gọi một endpoint cụ thể. Ví dụ token dành cho API đơn hàng nhưng client gọi API thanh toán; hoặc token có scope `orders.read` nhưng request yêu cầu hủy đơn. RS cần kiểm tra cả audience/resource lẫn quyền hành động.

Ngược lại, nếu token hết hạn hoặc chữ ký sai, RS chưa có căn cứ tin cậy về chủ thể và quyền trong token. Không nên xử lý trường hợp đó như một lỗi nghiệp vụ `403` chỉ vì endpoint yêu cầu một role cụ thể.

### 1.2. `401 Unauthorized` và `403 Forbidden`

| Mã trạng thái | Ý nghĩa HTTP | Cách hiểu thường gặp trong API OAuth |
| --- | --- | --- |
| `401 Unauthorized` | Request thiếu thông tin xác thực hợp lệ cho tài nguyên; server gửi challenge xác thực. | Không có access token, token sai định dạng, hết hạn, bị thu hồi, sai chữ ký, sai issuer/audience hoặc không được chấp nhận. |
| `403 Forbidden` | Server hiểu request nhưng từ chối thực hiện. | Token đã được chấp nhận nhưng scope/quyền/policy không cho phép hành động. |

Tên `Unauthorized` của 401 dễ gây hiểu nhầm: trong ngữ cảnh này, nó thường biểu thị client chưa cung cấp credential được chấp nhận. `403` thường được dùng sau khi token hợp lệ nhưng quyền không đủ. Tuy nhiên, theo ngữ nghĩa HTTP tổng quát, `403` không chứng minh chắc chắn rằng người dùng đã được xác thực; server có thể từ chối vì policy khác. Hãy dựa vào hợp đồng API và challenge để diễn giải chính xác.

## 2. Khi nào trả về 401?

RS thường trả `401 Unauthorized` khi request đến tài nguyên được bảo vệ mà không có credential hợp lệ.

Các tình huống thường gặp:

- Không gửi header `Authorization` dù endpoint yêu cầu access token.
- Header có scheme không được endpoint hỗ trợ hoặc sai cấu trúc.
- Access token hết hạn (`exp` đã qua).
- Token bị thu hồi hoặc không còn active theo cơ chế introspection/trạng thái.
- JWT có chữ ký không hợp lệ, thuật toán không được phép hoặc khóa không thuộc issuer tin cậy.
- `iss` không khớp issuer được cấu hình.
- `aud` không chứa định danh API/resource server này.
- Token chưa có hiệu lực (`nbf` ở tương lai ngoài clock skew cho phép) hoặc claim thời gian không hợp lệ.
- Token không thuộc loại access token mà API chấp nhận.
- Bearer token bị gửi đến sai môi trường hoặc sai resource server.

Nếu không có credential, RS gửi challenge cho client biết cần scheme nào. Nếu client đã gửi Bearer token nhưng token không hợp lệ, RS có thể thêm `error="invalid_token"` vào challenge theo RFC 6750.

### 2.1. Ví dụ request không có token

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Authentication required",
  "status": 401
}
```

Challenge `Bearer` cho biết endpoint chấp nhận xác thực bằng Bearer token. Khi request không gửi thông tin xác thực, không cần đưa `error="invalid_token"` vì client chưa gửi token nào để đánh giá. Body chỉ là ví dụ; API có thể dùng định dạng lỗi khác.

### 2.2. Ví dụ access token không hợp lệ

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...invalid-or-expired...
Accept: application/json
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Invalid access token",
  "status": 401
}
```

Không cần tiết lộ token sai chữ ký, khóa nào không khớp, token bị thu hồi vì lý do nào hoặc tài khoản có tồn tại hay không. Thông tin chi tiết nên được ghi trong log nội bộ đã bảo vệ bằng mã lỗi và correlation ID, không trả cho caller không tin cậy.

## 3. Khi nào trả về 403?

RS thường trả `403 Forbidden` khi access token đã được chấp nhận nhưng request không đáp ứng yêu cầu ủy quyền.

Ví dụ:

- Token chỉ có `orders.read`, nhưng endpoint yêu cầu `orders.write`.
- Người dùng có thể xem đơn hàng nhưng không được hủy đơn.
- Workload được phép đọc dữ liệu trong tenant A nhưng request nhắm tới tenant B.
- Người dùng không phải chủ sở hữu tài nguyên và không có quyền quản trị.
- Policy từ chối hành động do trạng thái nghiệp vụ, thời gian, risk hoặc quy tắc phân tách nhiệm vụ.

Với lỗi scope, RFC 6750 quy định Bearer challenge có thể dùng `error="insufficient_scope"` và tham số `scope` để chỉ ra scope cần thiết. Đây là thông tin giúp client hiểu rằng token hiện tại không đủ quyền. RS vẫn phải kiểm tra quyền nghiệp vụ ngoài scope nếu API cần.

### 3.1. Ví dụ token thiếu scope

Client gửi access token hợp lệ nhưng chỉ có `orders.read`:

```http
POST /v1/orders/123/cancel HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_WITH_ORDERS_READ
Content-Type: application/json
```

Response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.cancel"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Insufficient permission",
  "status": 403
}
```

Client không nên tự động lặp request với cùng token. Nếu ứng dụng hỗ trợ xin thêm quyền, client có thể khởi tạo authorization request mới với scope phù hợp và để người dùng/AS quyết định cấp quyền. Nếu quyền bị từ chối bởi policy chủ sở hữu hoặc tenant, xin thêm scope cũng không nhất thiết giải quyết được.

### 3.2. Scope không phải toàn bộ authorization policy

Scope thường thể hiện quyền mà client được cấp trong ngữ cảnh API, chẳng hạn `orders.read` hoặc `orders.write`. Nhưng scope không nhất thiết diễn tả mọi điều kiện nghiệp vụ:

- Người dùng có thể đọc đơn hàng nhưng chỉ trong tenant của họ.
- Người dùng có thể cập nhật đơn hàng khi trạng thái đơn còn cho phép.
- Nhân viên có quyền xem dữ liệu nhưng không được phê duyệt giao dịch của chính mình.
- Workload có scope `reports.read` nhưng chỉ được truy cập báo cáo thuộc nhóm tài nguyên đã gán.

Vì vậy, RS cần kiểm tra subject, client, tenant, resource owner và policy bổ sung. Không cấp quyền chỉ vì token chứa một claim có tên `role` nếu issuer, audience và nguồn claim không được tin cậy.

## 4. `WWW-Authenticate` là gì?

`WWW-Authenticate` là response header HTTP dùng để gửi một hoặc nhiều **authentication challenge**. Header này cho client biết server yêu cầu hoặc chấp nhận scheme xác thực nào và có thể kèm các tham số mô tả challenge.

Với OAuth Bearer token, scheme thường là `Bearer`. RFC 6750 định nghĩa các tham số challenge như:

| Tham số | Ý nghĩa |
| --- | --- |
| `realm` | Phạm vi bảo vệ hoặc tên vùng xác thực do server đặt. |
| `error` | Mã lỗi Bearer token, ví dụ `invalid_token` hoặc `insufficient_scope`. |
| `error_description` | Mô tả ngắn cho lỗi; không nên chứa chi tiết nhạy cảm. |
| `error_uri` | URI tham chiếu tài liệu giải thích lỗi nếu server cung cấp. |
| `scope` | Scope cần thiết hoặc phạm vi liên quan trong trường hợp `insufficient_scope`. |

Ví dụ challenge không có token:

```http
WWW-Authenticate: Bearer realm="payments-api"
```

Ví dụ token không hợp lệ:

```http
WWW-Authenticate: Bearer realm="payments-api", error="invalid_token"
```

Ví dụ thiếu scope:

```http
WWW-Authenticate: Bearer realm="payments-api", error="insufficient_scope", scope="payments.read payments.approve"
```

Các giá trị `realm`, `scope` và mô tả phải được serialize đúng cú pháp HTTP authentication challenge. Giá trị có khoảng trắng hoặc ký tự đặc biệt cần được đặt trong dấu ngoặc kép và escape đúng quy tắc. Client không nên tự parse header bằng cách tách chuỗi đơn giản theo dấu phẩy, vì một header có thể chứa nhiều challenge và tham số quoted.

### 4.1. Challenge không phải token response

`WWW-Authenticate` không cấp access token, không chứa refresh token và không phải nơi client gửi credential. Client gửi credential trong request header `Authorization`; RS trả challenge trong `WWW-Authenticate` khi cần.

| Header | Hướng truyền | Vai trò |
| --- | --- | --- |
| `Authorization: Bearer ...` | Client → RS | Gửi access token để truy cập API. |
| `WWW-Authenticate: Bearer ...` | RS → Client | Thông báo scheme/challenge và lỗi Bearer liên quan. |
| `Authorization: Basic ...` | Client → server | Ví dụ scheme xác thực HTTP khác, không đồng nghĩa OAuth Bearer. |
| Token endpoint response | AS → Client | Trả access token, refresh token, ID token hoặc lỗi OAuth trong luồng token. |

## 5. Các lỗi Bearer token và status code

RFC 6750 mô tả các mã lỗi Bearer token. Resource Server cần chọn status code tương ứng, thay vì gom mọi lỗi thành `401` hoặc `403`.

| OAuth Bearer error | Tình huống | Status thường dùng | Hành động của client |
| --- | --- | --- | --- |
| Không có `error` | Request không gửi thông tin xác thực. | `401` | Bắt đầu quy trình xác thực/cấp token phù hợp. |
| `invalid_request` | Request có nhiều cách truyền token, tham số không hợp lệ hoặc cấu trúc xác thực sai. | `400` | Sửa request; không retry y nguyên. |
| `invalid_token` | Token hết hạn, bị thu hồi, sai định dạng hoặc không hợp lệ. | `401` | Có thể refresh hoặc xác thực lại theo chính sách. |
| `insufficient_scope` | Token hợp lệ nhưng không đủ scope cho tài nguyên/hành động. | `403` | Xin quyền phù hợp qua authorization/consent nếu nghiệp vụ cho phép. |

### 5.1. `invalid_request` thường là 400

Một request có thể sai vì gửi access token theo nhiều cách cùng lúc, tham số bị lặp hoặc header Authorization không tuân theo định dạng. Với lỗi request, RS có thể trả `400 Bad Request` và challenge mô tả `invalid_request` theo RFC 6750.

Không trả `invalid_token` chỉ vì header bị parse sai nếu vấn đề thực tế là cấu trúc request. Phân loại chính xác giúp client sửa lỗi thay vì refresh token vô ích.

### 5.2. `invalid_token` thường là 401

Các nguyên nhân có thể gồm token hết hạn, chữ ký không hợp lệ, issuer/audience sai, token bị thu hồi hoặc token không được chấp nhận bởi API. RS không nên trả chi tiết nội bộ như tên khóa, trạng thái tài khoản hoặc chính sách chống gian lận trong challenge công khai.

### 5.3. `insufficient_scope` thường là 403

Token đã được chấp nhận nhưng không chứa scope cần thiết. RS có thể chỉ rõ scope yêu cầu trong challenge. Không dùng `401` chỉ vì client thiếu quyền hành động; điều đó khiến client nghĩ credential bị lỗi và có thể lặp lại quy trình đăng nhập không cần thiết.

## 6. Xác minh access token trước khi chọn status

RS phải xác định token được phép dùng cho API của mình. Nếu access token là JWT, kiểm tra thường bao gồm:

- Chữ ký theo thuật toán được cho phép và khóa thuộc issuer tin cậy.
- `iss` khớp issuer đã cấu hình.
- `aud` chứa resource/API này.
- `exp`, `nbf` và `iat` hợp lệ theo chính sách thời gian/clock skew.
- Token type/profile phù hợp; không chấp nhận ID token như access token.
- Scope và các claim ủy quyền đúng định dạng, đúng nguồn.
- Các ràng buộc sender-constrained như DPoP hoặc mTLS nếu token yêu cầu.
- Trạng thái token/grant nếu kiến trúc dùng introspection hoặc kiểm tra trạng thái.

Nếu bất kỳ kiểm tra xác thực token bắt buộc nào thất bại, request không có credential được chấp nhận và thường trả `401`. Chỉ sau khi token hợp lệ, RS mới đánh giá quyền hành động và quyết định `403` nếu bị từ chối.

### 6.1. Không dùng ID token để gọi API

ID token được phát hành cho OIDC client để truyền thông tin xác thực người dùng. Access token được phát hành để Resource Server kiểm tra quyền truy cập API. Hai loại token có mục đích và audience khác nhau. Nếu client gửi ID token đến API, RS nên từ chối vì token không dành cho tài nguyên đó; không cố diễn giải claim `sub` hoặc `aud` của ID token thành quyền API.

### 6.2. JWT và opaque access token

Nếu access token là JWT, RS có thể xác minh cục bộ theo metadata/JWKS đã tin cậy. Nếu token opaque, RS thường cần introspection hoặc cơ chế kiểm tra trạng thái được AS cung cấp. Dù cách xác minh khác nhau, kết quả logic vẫn giống nhau: token không hợp lệ dẫn đến `401`; token hợp lệ nhưng không đủ quyền dẫn đến `403`.

Không đoán token là JWT chỉ bằng cách thấy có dấu chấm. Không giải mã payload rồi tin claim mà bỏ qua chữ ký, issuer, audience và thời hạn.

## 7. Client nên xử lý 401 như thế nào?

Client cần phân biệt request không gửi token với request có token bị từ chối.

Một quy trình thường dùng:

1. Đọc status code và `WWW-Authenticate`.
2. Nếu không có credential, chuyển người dùng đến quy trình đăng nhập hoặc lấy token phù hợp.
3. Nếu Bearer challenge báo `invalid_token`, kiểm tra access token có thể đã hết hạn/bị thu hồi.
4. Nếu có refresh token hợp lệ, thực hiện tối đa một luồng refresh được đồng bộ cho phiên tương ứng.
5. Nếu refresh thành công, cập nhật token và chỉ retry request gốc khi việc retry an toàn.
6. Nếu refresh thất bại hoặc không có refresh token, xóa trạng thái credential không còn hợp lệ và yêu cầu xác thực lại.
7. Ghi log bằng request ID và error category; không ghi token.

### 7.1. Tránh retry vòng lặp

Không tự động refresh cho mọi `401` bất kể nguyên nhân. Ví dụ header Authorization sai định dạng hoặc client gửi ID token đến API sẽ không được sửa bằng refresh. Nếu API trả `401` sau khi token mới vừa được cấp, cần kiểm tra issuer, audience, clock skew, token profile và cấu hình RS.

Chỉ retry request gốc sau refresh nếu có thể bảo đảm không gây side effect trùng. Với `POST` tạo giao dịch, chuyển tiền hoặc hành động không idempotent, cần idempotency key hoặc cơ chế xác nhận trạng thái trước khi gửi lại. Không retry request vô hạn khi liên tục nhận `401`.

### 7.2. Refresh không sửa được 403

Nếu RS trả `403 insufficient_scope`, refresh cùng grant thường tạo token có cùng phạm vi quyền. Client cần một authorization request mới với scope bổ sung nếu người dùng và chính sách cho phép. Nếu policy từ chối theo tenant, owner hoặc trạng thái nghiệp vụ, yêu cầu scope mới không giải quyết được.

## 8. Client nên xử lý 403 như thế nào?

`403` thường là kết quả cuối cho request hiện tại. Client nên:

- Hiển thị thông báo quyền không đủ hoặc hành động không được phép.
- Không lặp request với cùng access token.
- Không tự refresh token chỉ để thử lại.
- Nếu challenge có `insufficient_scope`, kiểm tra ứng dụng có luồng xin thêm scope hợp lệ hay không.
- Nếu policy nghiệp vụ từ chối, hướng dẫn người dùng liên hệ chủ sở hữu tài nguyên/quản trị viên theo quy trình.
- Không hiển thị thông tin tài nguyên mà người dùng không được phép biết.

Ví dụ, người dùng có quyền đọc đơn hàng nhưng không có quyền hủy. UI có thể ẩn nút hủy để cải thiện trải nghiệm, nhưng RS vẫn phải kiểm tra quyền ở server. Không dựa vào việc client đã ẩn nút để bảo vệ API.

## 9. `WWW-Authenticate` với nhiều scheme

HTTP cho phép server gửi nhiều challenge nếu endpoint hỗ trợ nhiều scheme. Ví dụ API có thể hỗ trợ Bearer và một scheme khác:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
WWW-Authenticate: Basic realm="legacy-integration"
```

Hoặc nhiều challenge có thể được biểu diễn trong cùng một field line theo cú pháp HTTP. Client phải dùng parser tương thích HTTP authentication grammar; không nên giả định chỉ có một scheme hoặc một challenge.

Một API OAuth mới thường nên công bố scheme được hỗ trợ rõ ràng và tránh bật các phương thức yếu không cần thiết. Không gửi challenge Basic nếu endpoint không thực sự hỗ trợ Basic authentication.

### 9.1. Header có thể bị proxy/gateway thay đổi

API gateway, reverse proxy hoặc WAF có thể tự trả `401`/`403` trước khi request đến ứng dụng. Khi điều tra, cần xác định lớp nào tạo response và header nào bị giữ lại, ghi đè hoặc loại bỏ. Nếu gateway trả `401` nhưng không có challenge phù hợp, client có thể không biết cách xử lý.

Hãy thống nhất hợp đồng lỗi giữa gateway và service, bao gồm status code, `WWW-Authenticate`, body error, correlation ID và chính sách che giấu thông tin. Không để backend trả `403` nhưng gateway đổi thành `401` chỉ để đồng nhất giao diện nếu điều đó làm sai ngữ nghĩa.

## 10. Bảo mật thông tin lỗi

Challenge hữu ích cho client nhưng không nên trở thành kênh tiết lộ chi tiết bảo mật.

Không đưa vào `error_description` hoặc body công khai:

- Token đầy đủ hoặc một phần token đủ để nhận diện/khôi phục credential.
- Chi tiết chữ ký sai, tên private key, cấu trúc JWKS nội bộ hoặc thuật toán bị cấu hình sai.
- Tài khoản có tồn tại hay không, trạng thái khóa hoặc lý do chống gian lận nhạy cảm.
- Thông tin tài nguyên thuộc tenant/người dùng khác.
- Stack trace, câu lệnh SQL, đường dẫn file hoặc thông tin hạ tầng nội bộ.

Thông báo công khai nên ngắn gọn và nhất quán. Log nội bộ có thể chứa category chi tiết hơn, nhưng phải giới hạn quyền đọc, có retention và không chứa access token/refresh token thô.

### 10.1. Khi cần che giấu sự tồn tại của tài nguyên

Một số API có thể trả `404 Not Found` thay cho `403` để không tiết lộ tài nguyên có tồn tại hay không, ví dụ đơn hàng của người dùng khác hoặc hồ sơ thuộc tenant khác. Đây là quyết định thiết kế quyền riêng tư và threat model, không phải cách thay thế mặc định cho mọi lỗi authorization.

Nếu dùng 404 để che giấu, cần áp dụng nhất quán và không tạo side channel qua thời gian phản hồi, body hoặc log công khai. Khi token không hợp lệ, vẫn cần xử lý xác thực theo challenge phù hợp; che giấu tài nguyên không biến token lỗi thành token hợp lệ.

## 11. CORS và `WWW-Authenticate` trong trình duyệt

Với SPA gọi API cross-origin, trình duyệt có thể không cho JavaScript đọc mọi response header theo mặc định. Nếu client cần đọc `WWW-Authenticate`, API có thể cấu hình `Access-Control-Expose-Headers: WWW-Authenticate` cùng CORS policy phù hợp.

Ví dụ:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
```

Chỉ cho phép origin cần thiết; không phản chiếu origin tùy ý. Nếu dùng cookie/session credentials, cấu hình `Access-Control-Allow-Credentials` và `SameSite` theo đúng mô hình, không dùng wildcard origin với credentialed requests.

Preflight `OPTIONS` là request kiểm tra CORS của trình duyệt, không phải request nghiệp vụ cần access token trong mọi kiến trúc. Gateway cần xử lý preflight đúng cách để không trả `401` trước khi browser có thể gửi request thực tế. Tuy vậy, bỏ qua xác thực cho preflight không có nghĩa bỏ xác thực cho API thật.

## 12. Ví dụ end-to-end: đọc và hủy đơn hàng

Một ứng dụng có hai endpoint:

- `GET /v1/orders/123` yêu cầu `orders.read` và quyền xem đơn thuộc tenant của người dùng.
- `POST /v1/orders/123/cancel` yêu cầu `orders.cancel`, đồng thời đơn phải ở trạng thái cho phép hủy.

| Tình huống | Kết quả | Lý do |
| --- | --- | --- |
| Không gửi access token đến endpoint đọc | `401` + Bearer challenge | Chưa có credential được chấp nhận. |
| Gửi token hết hạn | `401` + `invalid_token` | Access token không còn hiệu lực. |
| Gửi ID token thay access token | `401` hoặc lỗi token tương ứng | Sai loại token/audience cho API. |
| Gửi access token hợp lệ có `orders.read` để đọc đơn thuộc tenant của mình | `200` | Token và policy đều cho phép. |
| Gửi access token chỉ có `orders.read` để hủy đơn | `403` + `insufficient_scope` | Thiếu scope cho hành động hủy. |
| Token có `orders.cancel` nhưng đơn thuộc tenant khác | `403` hoặc `404` theo chính sách | Scope không vượt qua kiểm tra tenant/ownership. |
| Token có scope nhưng đơn đã được giao và policy cấm hủy | `403` hoặc mã lỗi nghiệp vụ đã quy định | Hành động không còn hợp lệ theo trạng thái tài nguyên. |

Ví dụ cho thấy scope chỉ là một phần của authorization. RS vẫn phải áp dụng policy cho tài nguyên và trạng thái nghiệp vụ.

## 13. Kiểm thử status code và challenge

Kiểm thử nên xác nhận cả status code, header và hành vi client. Không chỉ kiểm tra body JSON.

| # | Request/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Endpoint bảo vệ được gọi không có Authorization header. | `401`; có `WWW-Authenticate: Bearer` challenge; không gắn `invalid_token` nếu chưa gửi token. |
| 2 | Access token hết hạn. | `401`; Bearer challenge có `error="invalid_token"`. |
| 3 | Chữ ký token sai hoặc issuer không tin cậy. | `401`; không lộ chi tiết khóa/chữ ký trong response. |
| 4 | Audience không dành cho API này. | `401`; không chấp nhận token chỉ vì chữ ký hợp lệ. |
| 5 | Token hợp lệ nhưng thiếu scope. | `403`; challenge có thể nêu `insufficient_scope` và scope cần thiết. |
| 6 | Token hợp lệ, scope đủ nhưng tenant không khớp. | Từ chối theo policy (`403` hoặc `404` nếu cần che giấu). |
| 7 | Authorization header có định dạng sai hoặc truyền token nhiều cách. | `400`/`invalid_request` theo RFC 6750 khi áp dụng. |
| 8 | Client nhận `401 invalid_token`, refresh thành công. | Cập nhật token; chỉ retry request gốc khi an toàn/idempotent. |
| 9 | Client nhận `403 insufficient_scope`. | Không refresh vô hạn; chỉ xin scope mới qua authorization nếu được phép. |
| 10 | API hỗ trợ nhiều challenge. | Client parser xử lý đúng nhiều scheme/parameter. |
| 11 | SPA gọi API cross-origin cần đọc challenge. | CORS expose header đúng origin; preflight không bị chặn sai. |
| 12 | Gateway tự trả `401` hoặc `403`. | Header/body/status phù hợp hợp đồng chung và có correlation ID. |

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng 401 cho mọi trường hợp bị từ chối | Client có thể refresh hoặc đăng nhập lại dù token hợp lệ và chỉ thiếu quyền. | Phân biệt token invalid với authorization denied. |
| Dùng 403 cho token hết hạn | Client không biết credential cần được làm mới. | Trả `401` và Bearer challenge `invalid_token` khi phù hợp. |
| Không gửi `WWW-Authenticate` cùng 401 | Client không có authentication challenge theo ngữ nghĩa HTTP. | Gửi challenge scheme được hỗ trợ. |
| Gửi `invalid_token` khi request không có token | Mô tả sai tình huống và làm client xử lý nhầm. | Với request thiếu credential, chỉ gửi challenge scheme phù hợp. |
| Trả `403 insufficient_scope` cho lỗi chữ ký | Nhầm xác thực token với quyền truy cập. | Token invalid phải bị từ chối ở bước xác thực, thường là 401. |
| Refresh token khi nhận 403 | Tạo tải và không bổ sung quyền đã thiếu. | Xin scope mới qua authorization hoặc báo người dùng không có quyền. |
| Retry vô hạn sau 401 | Tạo vòng lặp token request và request API. | Giới hạn refresh/retry; chuyển sang đăng nhập lại khi cần. |
| Đưa chi tiết token vào `error_description` | Tiết lộ trạng thái nội bộ và thông tin hữu ích cho attacker. | Dùng mô tả chung; log chi tiết an toàn ở server. |
| Client parse `WWW-Authenticate` bằng split dấu phẩy | Parse sai nhiều challenge hoặc quoted parameter. | Dùng HTTP authentication parser đúng grammar. |
| Gateway và service trả status không nhất quán | Client khó phân biệt lỗi và retry sai. | Chuẩn hóa hợp đồng status/header/body giữa các tầng. |
| Tin scope mà bỏ qua tenant/ownership | Người dùng có thể truy cập tài nguyên ngoài phạm vi. | Kiểm tra policy ở cấp resource/action. |
| Dùng ID token gọi API | Sai loại token và sai audience. | Dùng access token dành cho Resource Server. |

## 15. Checklist cho Resource Server và client

**Resource Server**

- [ ] Phân tách bước xác minh access token và bước authorization.
- [ ] Xác minh issuer, audience, chữ ký, thời hạn và token profile.
- [ ] Không chấp nhận ID token thay cho access token.
- [ ] Trả `401` khi không có credential được chấp nhận và gửi `WWW-Authenticate` challenge.
- [ ] Trả `401`/`invalid_token` khi Bearer access token không hợp lệ theo RFC 6750.
- [ ] Trả `403` cho token hợp lệ nhưng thiếu scope/quyền/policy.
- [ ] Dùng `insufficient_scope` và `scope` trong challenge khi phù hợp.
- [ ] Trả `400`/`invalid_request` cho request xác thực Bearer sai cấu trúc khi áp dụng.
- [ ] Không tiết lộ token, trạng thái tài khoản hoặc chi tiết xác minh nội bộ trong response.
- [ ] Kiểm tra tenant, ownership và trạng thái nghiệp vụ ngoài scope.
- [ ] Chuẩn hóa status/header/body giữa gateway và backend.

**Client**

- [ ] Đọc status code và `WWW-Authenticate` theo đúng HTTP grammar.
- [ ] Chỉ refresh khi có dấu hiệu access token không hợp lệ/hết hạn và refresh token còn hợp lệ.
- [ ] Không refresh vô hạn hoặc retry vô hạn sau `401`.
- [ ] Không refresh chỉ vì nhận `403 insufficient_scope`.
- [ ] Xin scope bổ sung qua authorization/consent mới nếu được phép.
- [ ] Chỉ retry request gốc khi an toàn hoặc có idempotency protection.
- [ ] Không log access token, refresh token hoặc header Authorization.
- [ ] Với SPA, expose `WWW-Authenticate` qua CORS khi thực sự cần đọc header.

`401`, `403` và `WWW-Authenticate` tạo thành hợp đồng rõ ràng giữa Resource Server và client. Hãy dùng `401` khi client chưa cung cấp access token được chấp nhận, dùng `403` khi token hợp lệ nhưng hành động bị policy từ chối, và gửi Bearer challenge phù hợp để client hiểu cách xử lý. Việc phân biệt chính xác giúp tránh refresh vô ích, tránh lộ thông tin và giữ đúng ranh giới giữa xác thực token với ủy quyền tài nguyên.
