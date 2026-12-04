# Không suy đoán định dạng access token khi client không có hợp đồng

OAuth 2.0 xác định cách client nhận và sử dụng access token, nhưng không bắt buộc mọi access token phải có cùng một định dạng nội bộ. Một access token có thể là chuỗi opaque, JWT hoặc một định dạng khác theo thỏa thuận giữa authorization server và resource server. Vì vậy, khi client không có hợp đồng kỹ thuật nói rõ định dạng và cách diễn giải token, client phải xem access token là một credential không thể tự diễn giải.

Nguyên tắc này bảo vệ ranh giới giữa client và authorization server. Client cần biết token được cấp để gọi resource server nào, thời hạn và scope nào đã được cấp theo phản hồi giao thức, cùng cách gửi token đã được quy định. Client không cần và không nên tự giải mã token để đoán danh tính, quyền, thời hạn hoặc cấu trúc bên trong. Việc xác minh token và quyết định có cho phép truy cập thuộc về resource server theo hợp đồng tin cậy với authorization server.

## OAuth 2.0 không quy định access token phải là JWT

Trong OAuth 2.0, access token được mô tả như một chuỗi đại diện cho quyền truy cập. Giao thức không yêu cầu client phải biết token được tạo từ cấu trúc nào. Hai dạng triển khai phổ biến là:

| Dạng | Đặc điểm | Thành phần thường diễn giải |
|---|---|---|
| Opaque token | Chuỗi khó đoán, không có cấu trúc claim công khai mà client cần đọc | Authorization server và resource server qua tra cứu trạng thái hoặc introspection |
| JWT access token | Token có cấu trúc claim, thường được ký và có thể xác minh cục bộ | Resource server đã biết issuer, profile, khóa và quy tắc xác minh |

Một token nhìn giống JWT vì có ba đoạn ngăn cách bằng dấu chấm vẫn chưa đủ để kết luận đó là JWT access token hợp lệ. Nó có thể là dữ liệu giả, token sai mục đích, token được mã hóa, token từ issuer không đáng tin hoặc một chuỗi tùy biến. Ngược lại, một token không có dấu chấm vẫn có thể là access token hợp lệ nếu authorization server cấp theo cấu hình opaque. Hình dạng chuỗi không chứng minh nguồn phát hành, audience, scope hoặc trạng thái hiệu lực.

OIDC thường dùng ID token ở định dạng JWT, nhưng điều đó không có nghĩa access token được cấp cùng phản hồi cũng phải là JWT. ID token và access token có mục đích khác nhau: ID token dành cho OIDC client để xác minh kết quả xác thực; access token dành cho resource server để kiểm soát truy cập API. Client không được suy ra định dạng của access token từ định dạng ID token.

## Hợp đồng định dạng là gì và ai cần nó?

Hợp đồng định dạng là tài liệu hoặc cấu hình đáng tin cậy xác định cách một loại token được phát hành và xác minh. Hợp đồng có thể nêu issuer, loại token, audience, claim, thuật toán ký, khóa công khai, cách lấy JWKS, thời hạn, scope và cách kiểm tra trạng thái. Một profile tiêu chuẩn như JWT Profile for OAuth 2.0 Access Tokens (RFC 9068) có thể cung cấp quy tắc chung nếu authorization server và resource server tuyên bố hỗ trợ profile đó.

Hợp đồng này chủ yếu cần thiết cho thành phần xác minh token, đặc biệt là resource server. Client thông thường chỉ cần xử lý access token như chuỗi, gửi đến resource server theo phương thức được quy định và bảo vệ nó như bí mật. Client không nên tự tạo hợp đồng bằng cách quan sát vài token mẫu hoặc dựa vào cách một nhà cung cấp hiện đang triển khai.

| Thành phần | Điều cần biết | Điều không nên tự suy đoán |
|---|---|---|
| Client | Token nhận được từ token endpoint; token type; thời hạn trong phản hồi; scope được cấp nếu được trả về; resource đích và cách gửi | Cấu trúc JWT, claim riêng, thuật toán ký, issuer hoặc quyền chỉ dựa vào chuỗi token |
| Resource server | Issuer được tin cậy, audience, profile/định dạng token, khóa hoặc introspection, claim và chính sách quyền | Chấp nhận token chỉ vì chuỗi có hình dạng giống JWT hoặc chứa claim mong muốn |
| Authorization server | Quy tắc phát hành, scope, audience, thời hạn, phương thức xác thực client và cơ chế thu hồi | Giả định mọi resource server hoặc client tự hiểu được định dạng nội bộ |

Nếu client cần một thông tin để vận hành, trước tiên hãy tìm thông tin đó trong giao thức, metadata đã xác minh hoặc hợp đồng API. Ví dụ, thời hạn access token thường được cung cấp qua `expires_in` trong token response. Client không cần giải mã token để đọc `exp`. Scope được cấp có thể được trả trong trường `scope`; client có thể dùng thông tin này để điều chỉnh giao diện, nhưng resource server vẫn là nơi thực thi quyền. Nếu response hoặc hợp đồng không cung cấp một thông tin, client không nên đoán từ payload.

## Những suy đoán sai thường gặp

**Thấy ba đoạn thì coi là JWT.** Một chuỗi có dấu chấm có thể không phải JWT hợp lệ. Kể cả parse được header và payload, client vẫn chưa xác minh chữ ký, issuer, audience, thời hạn hoặc mục đích token.

**Giải mã payload rồi dùng claim để quyết định quyền.** Base64url decoding không phải xác minh chữ ký. Client không thể quyết định người dùng được truy cập dữ liệu chỉ từ một claim chưa được xác minh và không thuộc hợp đồng. Quyết định quyền phải được resource server thực thi.

**Mặc định có claim `scope`, `sub` hoặc `exp`.** Token opaque không có các claim này ở dạng client có thể đọc. Ngay cả với JWT, tên claim và cách biểu diễn có thể khác theo profile hoặc hợp đồng. OAuth không buộc mọi access token có cùng tập claim.

**Dùng `exp` tự đọc để làm mới token.** Nếu client không có hợp đồng JWT, việc tìm `exp` bằng cách parse token là không đáng tin. Dùng `expires_in` từ token response và chính sách refresh đã được tài liệu hóa. Nếu không có thời hạn trong phản hồi, dùng quy tắc được authorization server cung cấp; không tự đặt thời hạn dựa trên chuỗi token.

**Coi access token giống ID token.** ID token xác nhận kết quả xác thực cho client; access token mang quyền truy cập API. Một token có chữ ký hợp lệ vẫn có thể sai audience hoặc sai mục đích đối với API.

**Coi access token là dữ liệu để hiển thị hoặc lưu lâu dài.** Token là credential có thể cấp quyền cho người nắm giữ. Không đưa token lên URL, log, analytics, giao diện hoặc kho lưu trữ không bảo vệ.

## Client nên xử lý access token như thế nào?

Một client an toàn có thể áp dụng quy trình đơn giản sau:

1. Nhận `access_token` từ token endpoint qua kênh TLS và xử lý phản hồi theo giao thức OAuth.
2. Giữ nguyên chuỗi token như giá trị opaque; không sửa, cắt, nối, decode hoặc tái định dạng token.
3. Đọc `token_type`, `expires_in` và `scope` từ token response nếu có; chỉ dựa vào trường và ngữ nghĩa được giao thức hoặc hợp đồng quy định.
4. Gửi token đến resource server đúng đích bằng phương thức được hỗ trợ. Với Bearer token, cách phổ biến là header `Authorization: Bearer` qua TLS.
5. Nếu API trả lỗi xác thực, xử lý theo hợp đồng API; khi phù hợp, xin token mới qua authorization server. Không tự nâng quyền hoặc thử token ở những API không thuộc audience.
6. Bảo vệ token khi lưu trữ và xóa hoặc thay thế token khi hết hạn, bị thu hồi hoặc không còn cần thiết theo chính sách ứng dụng.

Ví dụ phản hồi token tối giản:

```json
{
  "access_token": "opaque-or-otherwise-uninterpreted-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "calendar.events.read"
}
```

Client không cần biết chuỗi `access_token` bên trong là opaque hay JWT để gửi nó theo scheme Bearer. `expires_in` cho biết thời gian sống do authorization server công bố; `scope` mô tả quyền được cấp trong phạm vi phản hồi. API vẫn kiểm tra token và quyền ở phía server.

Ví dụ gọi API:

```http
GET /v1/calendars/me/events HTTP/1.1
Host: api.example.com
Authorization: Bearer opaque-or-otherwise-uninterpreted-value
Accept: application/json
```

Client không cần decode token trước khi gọi. Nếu resource server yêu cầu một loại token hoặc cách gửi khác, client phải tuân theo hợp đồng API đã được công bố và cấu hình đáng tin cậy.

## Resource server xác minh token theo hợp đồng

Việc client coi token là opaque không có nghĩa resource server cũng phải coi token là chuỗi không thể kiểm tra. Resource server phải biết token được phát hành theo profile nào và xác minh bằng cơ chế tương ứng. Hai cách triển khai phổ biến:

**JWT access token:** resource server đã cấu hình issuer và profile tin cậy sẽ xác minh chữ ký bằng khóa công khai từ JWKS, kiểm tra thuật toán được phép, `iss`, `aud`, `exp`, `nbf` nếu có, loại token và claim quyền theo hợp đồng. Nếu profile RFC 9068 được sử dụng, resource server phải áp dụng đầy đủ các yêu cầu của profile đó. Không lấy `jwks_uri` từ token hoặc từ URL do người gọi kiểm soát.

**Opaque access token:** resource server gọi introspection endpoint của authorization server qua kênh server-to-server được bảo vệ và xác thực chính resource server. Phản hồi có thể cho biết token có đang active hay không và cung cấp scope, audience, thời hạn hoặc thông tin chủ thể theo chính sách. Resource server kiểm tra các thông tin này trước khi xử lý request. Cần cân nhắc thời gian cache introspection vì cache lâu có thể làm chậm hiệu lực thu hồi.

Sau khi xác minh token, resource server vẫn phải kiểm tra quyền trên từng endpoint và đối tượng. Scope `calendar.events.read` có thể cho phép đọc sự kiện theo chức năng, nhưng không tự động cho phép đọc lịch thuộc mọi người dùng hoặc mọi workspace. API phải kiểm tra quan hệ của subject/client với tài nguyên, tenant, trạng thái tài khoản và các điều kiện nghiệp vụ để tránh BOLA/IDOR.

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: API request + access token (giữ nguyên chuỗi)
    alt Resource server có hợp đồng JWT
        RS->>RS: Xác minh chữ ký và claim theo profile
    else Resource server dùng opaque token
        RS->>AS: Introspection đã xác thực
        AS-->>RS: active và thông tin token
    end
    RS->>RS: Kiểm tra scope và quyền tài nguyên
    RS-->>C: Dữ liệu hoặc lỗi phù hợp
```

Không phải client nào cũng được phép hoặc cần gọi introspection. Introspection là cơ chế server-side để resource server hỏi authorization server về trạng thái token; không nên biến nó thành cách để client đọc nội dung token tùy ý. Client nên dùng các thông tin token response và API contract mà mình được cung cấp.

## Khi cần thay đổi hoặc nâng cấp định dạng token

Nếu hệ thống muốn chuyển từ opaque token sang JWT hoặc ngược lại, đó là thay đổi hợp đồng giữa authorization server và resource server. Các bên cần xác định profile, issuer, audience, claim, thuật toán, khóa, thời hạn, cách xoay khóa, introspection và chiến lược thu hồi. Resource server cần triển khai hỗ trợ và xác minh trước khi authorization server phát hành định dạng mới.

Client không nên phải thay đổi chỉ vì định dạng nội bộ token đổi, nếu hợp đồng client-facing vẫn giữ nguyên: nhận một chuỗi access token, dùng đúng token type, áp dụng thời hạn và scope trong token response, rồi gửi token đến API. Thiết kế này giảm phụ thuộc vào nhà cung cấp và giúp hệ thống thay đổi cách phát hành token mà không làm lộ chi tiết nội bộ cho ứng dụng.

Nếu API thực sự yêu cầu client hiểu một claim hoặc một loại token cụ thể, yêu cầu đó phải được ghi rõ trong tài liệu và versioning của API. Khi không có hợp đồng, cách xử lý an toàn là giữ token nguyên vẹn và để resource server chịu trách nhiệm diễn giải.

## Bảo vệ token trong suốt vòng đời

- Chỉ truyền token qua TLS và đến resource server đã được xác định.
- Không ghi token vào log, URL, analytics, crash report hoặc thông báo lỗi.
- Không lưu access token trong nơi có thể bị đọc tùy tiện; chọn cơ chế lưu trữ phù hợp với web, SPA, mobile hoặc backend service.
- Giới hạn scope và thời hạn theo nhu cầu; không yêu cầu quyền rộng hơn chức năng cần dùng.
- Dùng refresh token chỉ tại token endpoint và bảo vệ nó riêng biệt; không gửi refresh token đến resource server.
- Khi access token hết hạn, bị thu hồi hoặc không còn cần thiết, xử lý theo chính sách đã công bố; không tự kéo dài thời hạn bằng cách parse token.
- Không dùng nội dung token để hiển thị thông tin cá nhân hoặc đưa ra quyết định ủy quyền ở client.

Các nguyên tắc này áp dụng cho ứng dụng web, SPA, mobile và dịch vụ. Cách lưu trữ credential khác nhau theo nền tảng, nhưng client vẫn giữ access token như một giá trị không diễn giải khi không có hợp đồng định dạng; resource server xác minh token và thực thi quyền trước khi truy cập dữ liệu.

## Tự kiểm tra

1. Vì sao OAuth 2.0 không cho phép client mặc định rằng access token là JWT?
2. Một chuỗi có ba phần ngăn cách bằng dấu chấm có chứng minh đó là access token hợp lệ không? Vì sao?
3. Nếu client cần biết thời hạn access token, nên dùng trường nào trong token response thay vì tự đọc `exp`?
4. Ai cần hợp đồng định dạng JWT hoặc opaque token để xác minh token? Client có cần introspection trong mọi trường hợp không?
5. Vì sao resource server vẫn phải kiểm tra quyền trên đối tượng sau khi token đã được xác minh?

Người học nắm vững bài này khi có thể giải thích vì sao client cần xử lý access token như một chuỗi opaque khi không có hợp đồng, phân biệt trách nhiệm diễn giải token của resource server và chỉ ra cách thay đổi định dạng token mà không làm client phụ thuộc vào chi tiết nội bộ.
