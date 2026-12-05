# Thuật ngữ cốt lõi về opaque access token

## 1. Bức tranh tổng thể

Trong **OAuth 2.0**, ứng dụng gọi API thường gửi một **access token** để chứng minh rằng nó đã được cấp quyền truy cập một tài nguyên nhất định. Với **opaque access token**, chuỗi token không mang một cấu trúc mà ứng dụng hoặc API có thể tự đọc để lấy thông tin quyền hạn. API thường phải hỏi **Authorization Server** qua **token introspection** để biết token còn hiệu lực hay không và được phép sử dụng trong phạm vi nào.

Ví dụ, một ứng dụng quản lý công việc nhận token `opq_R4x8...` rồi gọi `GET /v1/tasks`. API không suy luận quyền hạn từ các ký tự `R4x8`; API xác minh token, kiểm tra quyền `tasks:read` và chỉ sau đó mới trả dữ liệu.

Điểm cần phân biệt ngay từ đầu:

- **Opaque** mô tả cách chuỗi token được nhìn nhận: bên nhận không giải mã hay diễn giải nội dung token để tự quyết định quyền truy cập.
- **Bearer** mô tả cách sử dụng token: ai sở hữu token có thể trình token để truy cập, trong giới hạn các chính sách áp dụng. Một opaque token thường là bearer token, nhưng hai khái niệm không đồng nghĩa.
- **JWT** là định dạng token có cấu trúc claims. JWT access token có thể được API xác minh cục bộ nếu có đủ thông tin và chính sách phù hợp; opaque access token thường cần một cơ chế xác minh phía máy chủ cấp token.

## 2. Những chủ thể tham gia OAuth 2.0

| Thuật ngữ | Ý nghĩa | Ví dụ trong hệ thống quản lý công việc |
|---|---|---|
| **Resource Owner** (chủ sở hữu tài nguyên) | Chủ thể có quyền cho phép truy cập tài nguyên được bảo vệ; thường là người dùng, nhưng không phải mọi luồng OAuth đều có người dùng trực tiếp. | Người dùng sở hữu danh sách công việc. |
| **Client** (ứng dụng khách) | Ứng dụng yêu cầu quyền và sử dụng access token để gọi tài nguyên. Từ “client” trong OAuth nói về vai trò, không nhất thiết là trình duyệt. | Ứng dụng web hoặc dịch vụ backend. |
| **Authorization Server (AS)** | Máy chủ xác thực/cấp quyền theo luồng phù hợp, phát hành token và có thể cung cấp introspection, revocation. | `https://auth.example.com`. |
| **Resource Server (RS)** | Máy chủ lưu tài nguyên và kiểm tra access token trước khi phục vụ yêu cầu. | API `https://api.example.com`. |
| **Protected Resource** | Dữ liệu hay chức năng yêu cầu quyền hợp lệ để truy cập. | `GET /v1/tasks`, `POST /v1/tasks`. |

Một hệ thống có thể gộp AS và RS trong cùng sản phẩm, nhưng **trách nhiệm cấp token** và **trách nhiệm bảo vệ API** vẫn khác nhau. Trong luồng `client_credentials`, client có thể yêu cầu token để đại diện cho chính ứng dụng; khi đó không nên mặc định `sub` luôn là mã người dùng cuối.

## 3. Thuật ngữ về token và cách cấp token

| Thuật ngữ | Định nghĩa và điều cần nhớ |
|---|---|
| **Access Token** | Thông tin ủy quyền mà client xuất trình cho RS. Nó có thể giới hạn theo thời gian, phạm vi quyền, tài nguyên đích và các chính sách khác. |
| **Opaque Token** | Token có nội dung/định dạng không được bên sử dụng diễn giải. Có thể là chuỗi ngẫu nhiên dùng để tra cứu bản ghi phía AS hoặc định dạng riêng mà AS hiểu. **Không có nghĩa mặc định token được mã hóa**. |
| **Reference Token** | Một cách triển khai opaque token: chuỗi token đóng vai trò khóa tham chiếu đến trạng thái và metadata do hệ thống cấp token giữ. Không phải mọi opaque token đều bắt buộc được triển khai bằng bảng lưu reference token. |
| **Bearer Token** | Token mà việc xuất trình token đủ làm bằng chứng sở hữu theo cơ chế Bearer (RFC 6750). Vì vậy phải chống đánh cắp, lộ trong log và gửi qua kênh không an toàn. |
| **JWT (JSON Web Token)** | Định dạng claims JSON được bảo vệ bằng chữ ký hoặc mã hóa theo cấu hình. JWT ký theo dạng JWS thường có ba phần phân cách bởi dấu chấm; việc có ba phần không tự bảo đảm token hợp lệ. |
| **ID Token** | Token của OpenID Connect thể hiện thông tin về sự kiện xác thực và người dùng đối với client. **Không dùng ID token thay access token để gọi API**. |
| **Refresh Token** | Token được client sử dụng tại AS để xin access token mới khi được cho phép. Không gửi refresh token đến RS như access token. |
| **Authorization Grant** | Cơ chế mà client dùng để nhận access token, ví dụ Authorization Code kèm PKCE hoặc Client Credentials. Grant quyết định *cách xin token*, không quyết định token phải là opaque hay JWT. |
| **Token Endpoint** | Điểm cuối của AS nhận yêu cầu cấp/đổi token, thường theo `POST` và yêu cầu xác thực client nếu phù hợp loại client và luồng. |
| **Token Lifetime / TTL** | Khoảng thời gian token có thể được chấp nhận. Token hết hạn không còn hợp lệ, nhưng token **có thể bị thu hồi trước khi hết hạn**. |

**Hai trục độc lập:** opaque/JWT nói về **định dạng và khả năng diễn giải**; bearer/sender-constrained nói về **cách chứng minh quyền sở hữu token**. Vì vậy có thể gặp cả JWT bearer token, opaque bearer token và token bị ràng buộc với client, chẳng hạn bằng mTLS hoặc DPoP.

## 4. Introspection: hỏi AS về trạng thái token

**Token introspection** (RFC 7662) là giao diện để RS hoặc bên được AS cho phép gửi token đến AS và nhận metadata về token. Đây là cách xác minh phổ biến với opaque access token.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Introspection Endpoint** | API của AS nhận token cần kiểm tra, chẳng hạn `POST /oauth2/introspect`. |
| **Introspection Request** | Yêu cầu chứa tham số `token`; có thể gửi `token_type_hint` để gợi ý loại token. Gợi ý này không thay việc AS kiểm tra thực tế. |
| **Introspection Client Authentication** | Cơ chế xác thực RS/bên gọi introspection với AS, ví dụ Basic authentication bằng credential riêng, mTLS hoặc phương thức được AS hỗ trợ. Credential này **khác access token của người dùng**. |
| **Introspection Response** | Dữ liệu JSON do AS trả về, ít nhất có thuộc tính `active`. Các metadata khác tùy AS và chính sách tiết lộ thông tin. |
| **`active`** | Boolean cho biết AS đánh giá token đang hoạt động tại thời điểm kiểm tra. `false` thường bao gồm token không biết, hết hạn, bị thu hồi hoặc không được chấp nhận theo chính sách AS. |

Ví dụ minh họa, dùng địa chỉ và giá trị giả:

```http
GET /v1/tasks HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_R4x8_example
```

RS gọi AS qua kết nối HTTPS và tự xác thực với introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_R4x8_example&token_type_hint=access_token
```

Nếu token đang hoạt động, AS *có thể* trả về:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "iat": 1893452400
}
```

Nếu token không hoạt động, phản hồi điển hình là:

```json
{
  "active": false
}
```

AS có quyền hạn chế thông tin trả về. RS không được giả định mọi trường trong ví dụ luôn tồn tại hoặc có cùng dạng dữ liệu ở mọi nhà cung cấp; cần căn cứ hợp đồng tích hợp với AS. Trong thực tế, các yêu cầu introspection phải được bảo vệ bằng TLS, RS phải được cấp quyền gọi endpoint và nội dung token/credential không được đưa vào log công khai.

## 5. Giải mã ý nghĩa các metadata cốt lõi

| Trường / thuật ngữ | Cách hiểu và sử dụng đúng |
|---|---|
| **`active`** | Trạng thái token được AS xác nhận. `true` là điều kiện cần cho API dùng introspection, **chưa phải quyết định cho phép mọi thao tác**. |
| **`scope`** | Danh sách phạm vi quyền được cấp; trong OAuth thường là chuỗi các mục cách nhau bằng dấu cách, ví dụ `tasks:read tasks:write`. Tên scope do hệ thống quy ước. |
| **`aud` / Audience** | Tài nguyên hoặc nhóm tài nguyên mà token hướng tới; có thể là chuỗi hoặc mảng tùy AS. RS phải kiểm tra token được cấp cho API của mình nếu chính sách tích hợp sử dụng audience. |
| **`iss` / Issuer** | Định danh AS phát hành token. Hữu ích khi hệ thống kết nối nhiều AS hoặc yêu cầu đối chiếu issuer đáng tin cậy. |
| **`sub` / Subject** | Định danh chủ thể liên quan đến token. Có thể đại diện người dùng hoặc chủ thể khác; tránh suy đoán chỉ từ chuỗi định danh. |
| **`client_id`** | Định danh OAuth client được cấp token; không đồng nghĩa `sub`. Có thể dùng cho logging theo định danh an toàn và chính sách dành cho ứng dụng. |
| **`token_type`** | Kiểu token được AS thông báo, thường là `Bearer`. Hệ thống cần xử lý theo kiểu token đã hỗ trợ. |
| **`exp`** | Thời điểm hết hạn theo Unix time tính bằng **giây**, không phải mili-giây. Giới hạn hiệu lực của token và thường là trần cho thời gian cache kết quả introspection. |
| **`iat`** | Thời điểm phát hành (issued at), cũng thường dùng Unix time tính bằng giây. |
| **`nbf`** | Thời điểm token bắt đầu được chấp nhận (not before), khi AS cung cấp metadata này. |
| **`jti`** | Định danh token nếu AS cung cấp; không được giả định token nào cũng có `jti` hoặc `jti` chính là chuỗi opaque token. |

**Scope khác Role/Permission:** `tasks:write` là nhãn phạm vi được cấp cho OAuth client trong ngữ cảnh token. `admin` có thể là vai trò của một người dùng trong ứng dụng. Khi API bảo vệ một bản ghi cụ thể, RS có thể cần kiểm tra thêm **quyền sở hữu và chính sách nghiệp vụ**: có `tasks:read` chưa chắc được đọc công việc của người khác.

**Audience khác Scope:** `scope=tasks:read` cho biết *hành động/phạm vi* được cấp; `aud=https://api.example.com` cho biết *API nào* token hướng đến. API thanh toán không nên chấp nhận token chỉ dành cho API công việc, ngay cả khi một tên scope trùng khớp.

## 6. Các khái niệm về vòng đời và an toàn

| Thuật ngữ | Mục đích / lưu ý |
|---|---|
| **Expiration / Expiry** | Token tự hết hạn theo thời gian. AS thường phản ánh điều này qua `active=false` khi introspection sau hạn. |
| **Token Revocation** | Hành động làm token không còn được chấp nhận trước hạn, thường qua cơ chế thu hồi được AS hỗ trợ (tham khảo RFC 7009). Hiệu lực tại RS có thể bị trễ nếu RS cache kết quả trước đó. |
| **Introspection Cache** | RS lưu tạm kết quả xác minh để giảm độ trễ và tải lên AS. Cache `active=true` quá lâu sẽ kéo dài thời gian RS tiếp tục tin token vừa bị thu hồi. |
| **Cache TTL** | Thời gian tồn tại của kết quả cache. Nên ngắn, giới hạn bởi thời gian token còn hiệu lực và yêu cầu cập nhật quyền/thu hồi của hệ thống. |
| **Fail Closed** | Khi RS không thể xác minh token và không có kết quả cache còn đáng tin cậy, RS từ chối xử lý yêu cầu được bảo vệ. Đây là hành vi an toàn mặc định cho API nhạy cảm. |
| **Availability / Khả năng chịu lỗi** | Mức độ API còn hoạt động khi AS/introspection có độ trễ hoặc lỗi. Giảm tải bằng cache có giới hạn, timeout, circuit breaker và dự phòng AS; không tự ý xem token là hợp lệ chỉ vì AS lỗi. |
| **Replay / Token Theft** | Kẻ tấn công lấy được bearer token có thể thử dùng lại trước khi token hết hiệu lực. HTTPS, hạn chế log, token ngắn hạn, audience/scope tối thiểu và token ràng buộc người gửi giúp giảm rủi ro. |

Khi dùng cache, có thể giới hạn thời gian lưu bản ghi đang hoạt động theo ý tưởng:

```text
TTL_hieu_luc = min(TTL_chinh_sach_RS, exp - thoi_diem_hien_tai)
```

Công thức chỉ áp dụng khi `exp` có mặt và là thời điểm hợp lệ. Nếu AS không trả `exp`, RS phải có chính sách riêng đủ thận trọng; không được mặc định cache vô hạn. Cần thống nhất cách xử lý cache âm (`active=false`), thay đổi scope, thu hồi token và sai lệch đồng hồ.

## 7. Nối các thuật ngữ vào một yêu cầu API

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Xin access token theo grant được hỗ trợ
    AS-->>C: opaque access token
    C->>RS: GET /v1/tasks + Bearer token
    RS->>AS: POST introspection (RS xác thực)
    AS-->>RS: active, scope, aud, exp, ...
    RS->>RS: Kiểm tra trạng thái và chính sách API
    alt Token hợp lệ và đủ quyền
        RS-->>C: 200 OK + dữ liệu
    else Token không hợp lệ hoặc thiếu quyền
        RS-->>C: 401 hoặc 403 phù hợp
    end
```

Sơ đồ chỉ tóm tắt giai đoạn cấp token và gọi API; các bước xác thực người dùng, chuyển hướng trình duyệt và PKCE trong Authorization Code flow được lược bỏ.

Với yêu cầu `GET /v1/tasks`, RS có thể ra quyết định theo thứ tự:

1. Nhận access token theo cơ chế hỗ trợ, thường từ header `Authorization: Bearer ...`. Không chấp nhận token chỉ vì nó trông giống một chuỗi ngẫu nhiên.
2. Lấy kết quả introspection đáng tin cậy, từ AS hoặc cache còn hiệu lực và phù hợp chính sách.
3. Yêu cầu `active=true`; đối chiếu issuer, audience, loại token và thời hạn theo hợp đồng bảo mật của API.
4. Kiểm tra có scope `tasks:read`; nếu truy cập dữ liệu của người khác, tiếp tục kiểm tra quyền trên bản ghi.
5. Chỉ trả dữ liệu sau khi mọi điều kiện cần thiết đã đạt.

**Phân biệt lỗi HTTP thường gặp:**

- `401 Unauthorized`: thiếu token hoặc token không được chấp nhận; API Bearer nên cung cấp header `WWW-Authenticate` phù hợp, ví dụ `Bearer error="invalid_token"` cho token sai/hết hạn.
- `403 Forbidden`: token đã được chấp nhận nhưng thiếu quyền cho thao tác, ví dụ thiếu `tasks:write`; với Bearer có thể dùng lỗi `insufficient_scope`.
- `503 Service Unavailable`: một lựa chọn hợp lý khi RS tạm thời không thể kiểm tra token vì dịch vụ introspection lỗi; không diễn giải lỗi hạ tầng thành kết quả `active=false`. Hành vi cụ thể phụ thuộc chính sách API.

## 8. Những nhầm lẫn cần loại bỏ

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Opaque token là token đã mã hóa.” | Opaque nói về khả năng diễn giải đối với bên nhận; chuỗi có thể chỉ là giá trị ngẫu nhiên tham chiếu đến trạng thái phía AS. |
| “Token opaque luôn phải lưu trong database.” | Lưu reference token là một kiểu triển khai phổ biến, không phải điều kiện bắt buộc của định nghĩa opaque. |
| “`active=true` đồng nghĩa được vào mọi API.” | RS còn phải kiểm tra audience, scope và chính sách truy cập tài nguyên. |
| “Có scope là chắc chắn có quyền đọc mọi dữ liệu.” | Scope chỉ là một lớp ủy quyền; chính sách nghiệp vụ và quyền trên từng tài nguyên vẫn cần được kiểm tra. |
| “Access token giống ID token.” | Access token dành cho truy cập tài nguyên; ID token của OpenID Connect phục vụ client nhận thông tin xác thực. |
| “Opaque token an toàn dù bị lộ.” | Opaque bearer token bị đánh cắp vẫn có thể bị sử dụng lại khi còn hiệu lực. |
| “Thu hồi token thì mọi API chặn ngay lập tức.” | Cache introspection tại RS có thể tạo khoảng trễ; cần quy định TTL và cơ chế vô hiệu hóa phù hợp. |
| “JWT không bao giờ cần gọi AS, opaque luôn bắt buộc gọi AS mỗi request.” | Cơ chế kiểm tra phụ thuộc thiết kế hệ thống; JWT có thể cần tra cứu trạng thái bổ sung và opaque có thể dùng cache kết quả introspection có kiểm soát. |

## 9. Tự kiểm tra hiểu biết

**Tình huống A.** RS nhận token opaque, introspection trả `active=true` và `scope="tasks:read"` nhưng `aud` dành cho API hóa đơn. RS có nên cho gọi `GET /v1/tasks` không? **Không**, nếu chính sách yêu cầu audience cho API công việc: token đang hoạt động không đủ để sử dụng sai tài nguyên đích.

**Tình huống B.** Token cấp quyền `tasks:read` nhưng người dùng cố gọi `POST /v1/tasks` cần `tasks:write`. Kết quả hợp lý là gì? **403 Forbidden** với thông tin thiếu quyền phù hợp, sau khi đã xác định token hợp lệ.

**Tình huống C.** AS vừa thu hồi token, nhưng RS đã cache kết quả `active=true` trong vài phút. Điều gì có thể xảy ra? RS vẫn có thể chấp nhận token cho đến khi cache hết hạn hoặc được vô hiệu hóa. Vì vậy TTL cache là một phần của yêu cầu an toàn và khả năng chịu lỗi.

**Tình huống D.** AS introspection không phản hồi, RS chưa từng thấy token. Có nên tự cho qua để tránh gián đoạn không? **Không** đối với tài nguyên được bảo vệ: cần từ chối/xử lý lỗi tạm thời và áp dụng cơ chế phục hồi theo thiết kế.

## 10. Tài liệu chuẩn để tra cứu tiếp

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): các vai trò, authorization grant và access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách trình Bearer token và xử lý lỗi.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection endpoint và metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): yêu cầu thu hồi token.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): một cách biểu diễn access token bằng JWT để đối chiếu với opaque.

**Điểm cần nhớ:** Khi dùng opaque access token, RS phải xác minh trạng thái token qua nguồn đáng tin cậy, rồi tự quyết định quyền truy cập dựa trên **scope, audience và chính sách nghiệp vụ**. Trạng thái, quyền hạn, thời hạn, thu hồi và caching là các khái niệm liên quan chặt chẽ nhưng có trách nhiệm khác nhau.
