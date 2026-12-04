# Opaque token và token tự chứa như JWT

OAuth 2.0 quy định cách client nhận và sử dụng access token, nhưng không bắt buộc access token phải có một định dạng duy nhất. Authorization Server có thể phát hành **opaque token** (token tham chiếu, nội dung không có ý nghĩa đối với bên nhận) hoặc **token tự chứa** như JSON Web Token (JWT), trong đó token mang các claim để resource server có thể xác minh. Hai cách biểu diễn này dẫn đến khác biệt về cách kiểm tra token, thu hồi quyền, cache, vận hành khóa và mở rộng hệ thống.

Với hệ thống quản lý danh tính và truy cập, lựa chọn cần dựa trên yêu cầu thực tế: API có cần xác minh token cục bộ hay cần hỏi Authorization Server về trạng thái mới nhất? Quyền có thay đổi thường xuyên không? Hệ thống có cần thu hồi gần như tức thời không? Các API có phân tán ở nhiều dịch vụ và vùng mạng không? Cả opaque token và JWT đều có thể bảo vệ API nếu được phát hành, truyền tải, xác minh và quản lý đúng cách.

## 1. Token tham chiếu và token tự chứa khác nhau thế nào?

**Opaque token** là một chuỗi ký tự được thiết kế để client và resource server không thể tự suy ra nội dung hoặc quyền từ chính chuỗi đó. Authorization Server giữ thông tin tương ứng ở phía máy chủ, chẳng hạn client nào được cấp token, chủ thể nào được ủy quyền, scope nào được cấp, token hết hạn lúc nào và token còn hiệu lực hay đã bị thu hồi. Khi cần biết trạng thái, resource server thường gọi introspection endpoint.

**JWT (JSON Web Token)** là một định dạng biểu diễn claim. Một access token JWT tự chứa các thông tin như issuer, audience, thời hạn, client hoặc chủ thể và quyền được cấp. Nếu token được ký theo một profile phù hợp, resource server có thể xác minh chữ ký bằng khóa xác minh tin cậy theo profile (thường là khóa công khai với chữ ký bất đối xứng) rồi kiểm tra claim mà không cần gọi Authorization Server trong từng yêu cầu.

| Tiêu chí | Opaque token (token tham chiếu) | JWT tự chứa |
|---|---|---|
| Nội dung | Chuỗi tham chiếu, không tự mang claim có thể diễn giải bởi API. | Mang header và payload chứa claim; có thể ký hoặc mã hóa. |
| Nơi giữ trạng thái | Chủ yếu ở Authorization Server hoặc kho dữ liệu phía máy chủ. | Claim được đóng gói trong token; trạng thái thu hồi có thể cần cơ chế bổ sung. |
| Cách API xác minh thường gặp | Gọi introspection endpoint hoặc tra cứu trạng thái qua cơ chế nội bộ. | Xác minh chữ ký và claim tại chỗ bằng khóa tin cậy. |
| Thu hồi | Có thể có hiệu lực nhanh khi API hỏi trạng thái mới; cache có thể tạo độ trễ. | Token đã phát hành thường vẫn xác minh được đến `exp`, trừ khi có danh sách chặn, introspection hoặc kiểm tra trạng thái bổ sung. |
| Phụ thuộc mạng | API thường phụ thuộc kết nối đến dịch vụ introspection/trạng thái. | Có thể xác minh cục bộ sau khi đã có khóa; cần cập nhật khóa và chính sách. |
| Dữ liệu lộ khi token bị đọc | Chuỗi token không cho biết trực tiếp claim. | Payload JWT ký thông thường có thể đọc được; chữ ký không che giấu dữ liệu. |

Opaque không có nghĩa là token được mã hóa. Nó chỉ có nghĩa bên nhận không được dựa vào nội dung của chuỗi token để diễn giải quyền. JWT cũng không đồng nghĩa với access token: JWT là định dạng có thể dùng cho nhiều mục đích. OAuth 2.0 không bắt buộc mọi access token phải là JWT. Ngược lại, OIDC quy định ID token là JWT; access token trong một luồng OIDC vẫn có thể là opaque hoặc JWT tùy Authorization Server và profile được sử dụng.

Một access token được gửi dưới dạng bearer credential có thể bị bên khác sử dụng nếu bị đánh cắp, dù đó là opaque token hay JWT. Việc token khó đọc không tự làm nó an toàn hơn trước hành vi phát lại. Cả hai cần được truyền qua TLS, bảo vệ khi lưu trữ, giới hạn scope và thời hạn, đồng thời tránh xuất hiện trong URL hoặc log.

## 2. Opaque token hoạt động như thế nào?

Khi client đổi authorization code hoặc dùng một grant hợp lệ khác, Authorization Server phát hành một chuỗi token. Máy chủ lưu ánh xạ từ token đến trạng thái và quyền được cấp. Resource server nhận token trong yêu cầu API, sau đó gửi token đến introspection endpoint để hỏi Authorization Server.

Một quy trình phổ biến:

1. Client nhận opaque access token từ token endpoint.
2. Client gửi access token đến API trong header `Authorization: Bearer` qua TLS.
3. Resource server xác thực chính nó với introspection endpoint theo cấu hình đã được cấp quyền.
4. Authorization Server tra cứu token và trả kết quả, thường có trường `active` cho biết token có đang được xem là hợp lệ hay không.
5. Resource server kiểm tra các thuộc tính trả về như issuer, audience, thời hạn, scope và chủ thể theo hợp đồng của hệ thống.
6. Nếu token còn hiệu lực và có quyền phù hợp với thao tác, API mới xử lý yêu cầu.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Đổi code / grant hợp lệ
    AS-->>C: Opaque access token
    C->>API: API request + Bearer token
    API->>AS: Introspection(token)
    AS-->>API: active + scope + aud + exp + subject...
    API->>API: Kiểm tra trạng thái và quyền
    API-->>C: Kết quả được phép hoặc từ chối
```

Introspection được chuẩn hóa trong RFC 7662. Resource server phải được Authorization Server cho phép gọi endpoint này; endpoint không nên mở công khai để bất kỳ bên nào cũng có thể kiểm tra token. Yêu cầu introspection thường được xác thực bằng thông tin xác thực của resource server. Phản hồi có thể chứa `active`, `scope`, `client_id`, `username`, `sub`, `aud`, `iss`, `exp`, `iat`, `jti` hoặc các thuộc tính khác tùy profile và chính sách.

Trường `active` là tín hiệu trạng thái do Authorization Server xác định. Khi `active` là `false`, API phải từ chối token. Khi `active` là `true`, API vẫn cần kiểm tra audience, scope, chủ thể, thời hạn và điều kiện riêng của tài nguyên. Token đang hoạt động không đồng nghĩa token có quyền gọi mọi endpoint.

### Ưu điểm của opaque token

- Authorization Server giữ quyền kiểm soát trạng thái tập trung. Khi token bị thu hồi, introspection mới có thể trả về `active: false`.
- Claim và thông tin quyền không nằm trực tiếp trong chuỗi token mà client đang cầm, giúp giảm khả năng lộ dữ liệu khi token bị đọc.
- Có thể thay đổi thông tin trạng thái hoặc quyền ở phía máy chủ mà không phải phát hành lại một token chứa claim cũ trong mọi trường hợp, tùy cách hệ thống thiết kế.
- Resource server không cần tự quản lý bộ khóa ký token của issuer nếu mọi quyết định trạng thái được thực hiện qua introspection.

### Chi phí và giới hạn

- Introspection thêm một lượt mạng và độ trễ vào đường xử lý API, trừ khi có cache hoặc cơ chế trạng thái nội bộ.
- Resource server phụ thuộc tính sẵn sàng, năng lực và khả năng kết nối của Authorization Server/introspection service.
- Nếu cache kết quả `active: true` quá lâu, API có thể tiếp tục chấp nhận token sau khi token đã bị thu hồi.
- Hệ thống introspection phải được mở rộng, giám sát và bảo vệ vì nó nằm trên đường xử lý của nhiều yêu cầu API.

Opaque token thường phù hợp khi kiểm soát trạng thái tập trung và thu hồi nhanh là yêu cầu quan trọng, hoặc khi tổ chức muốn giữ cấu trúc claim phía máy chủ. Tuy nhiên, lợi ích thu hồi nhanh chỉ đạt được khi API kiểm tra trạng thái đủ thường xuyên và cache được giới hạn hợp lý.

## 3. JWT tự chứa hoạt động như thế nào?

JWT là một định dạng token dựa trên JSON. Trong dạng compact phổ biến, JWT ký bằng JWS có ba phần được nối bằng dấu chấm: header, payload và signature. Các phần header và payload được mã hóa Base64URL để biểu diễn dữ liệu, không phải để giữ bí mật.

Ví dụ cấu trúc rút gọn của một JWT ký (giá trị minh họa, không phải token dùng thật):

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Header có thể chứa:

- `alg`: thuật toán dùng để tạo chữ ký.
- `kid`: định danh khóa để bên xác minh tìm khóa phù hợp trong JWKS đã tin cậy.
- `typ`: loại token hoặc profile, nếu được quy định, ví dụ `at+jwt` trong JWT Access Token Profile.

Payload chứa các claim. Những claim thường gặp gồm:

| Claim | Ý nghĩa | Lưu ý khi xác minh |
|---|---|---|
| `iss` | Issuer phát hành token. | Phải khớp issuer tin cậy đã cấu hình. |
| `sub` | Chủ thể mà token nói đến. | Có thể là người dùng hoặc chủ thể khác tùy profile; không tự suy luận chỉ từ tên claim. |
| `aud` | Đối tượng nhận token. | Phải bao gồm đúng API/resource server đang xử lý. |
| `exp` | Thời điểm token hết hạn. | Từ chối token đã hết hạn, có thể cho phép sai lệch đồng hồ nhỏ theo chính sách. |
| `iat` | Thời điểm token được phát hành. | Kiểm tra tính hợp lý theo profile và chính sách. |
| `nbf` | Thời điểm trước đó token chưa có hiệu lực. | Từ chối nếu thời điểm hiện tại chưa đạt `nbf`. |
| `jti` | Định danh token. | Có thể dùng trong audit hoặc danh sách chặn nếu hệ thống triển khai. |
| `client_id` | Định danh client đã yêu cầu token trong profile access token tương ứng. | Dùng để áp dụng chính sách client khi profile quy định. |
| `scope` | Phạm vi quyền được cấp. | API kiểm tra scope cần thiết cho thao tác, theo quy ước của issuer. |

Một JWT có chữ ký hợp lệ cho phép bên nhận kiểm tra rằng nội dung không bị sửa kể từ khi ký và được ký bởi bên nắm giữ khóa tương ứng. Nó không tự chứng minh người đang cầm token là người đã đăng nhập, không tự giới hạn token vào một thiết bị và không làm token chống phát lại. Nếu token là bearer token, ai có token vẫn có thể thử sử dụng nó trong thời hạn và phạm vi quyền được cấp.

### Ký khác với mã hóa

JWS cung cấp chữ ký hoặc MAC để bảo vệ tính toàn vẹn và xác thực nguồn theo khóa tin cậy. Với JWT ký bằng JWS, người có token thường có thể giải mã Base64URL và đọc payload. Không đưa mật khẩu, client secret, refresh token hoặc dữ liệu cá nhân nhạy cảm vào claim với giả định rằng chữ ký sẽ giữ kín chúng.

JWE cung cấp cơ chế mã hóa nội dung để chỉ bên có khóa phù hợp mới đọc được. Một hệ thống có thể dùng JWE trực tiếp hoặc kết hợp ký và mã hóa theo profile. Dù dùng JWE, bên nhận vẫn phải xác minh các điều kiện về nguồn, đối tượng nhận, thời hạn và mục đích theo giao thức. Mã hóa không thay thế kiểm tra quyền.

JWT ký compact thường có ba phần; JWT mã hóa compact thường có năm phần. Không nên chỉ đếm số dấu chấm để quyết định token đáng tin cậy hay không. Phải biết profile được chấp nhận và dùng thư viện xác minh phù hợp.

## 4. Xác minh JWT access token tại Resource Server

Resource server cần biết rõ issuer nào phát hành token, API nào được phép nhận token và profile token nào được chấp nhận. Việc chỉ giải mã payload rồi đọc `sub` hoặc `scope` không phải là xác minh. Một quy trình cơ bản gồm:

1. **Chọn profile token được chấp nhận.** Xác định API nhận JWT access token theo hợp đồng nào; không chấp nhận tùy tiện mọi JWT.
2. **Lấy khóa từ nguồn tin cậy.** Sử dụng `jwks_uri` trong metadata của issuer đã được xác minh. Không lấy khóa từ URL tùy ý trong header JWT như `jku` hoặc `x5u`.
3. **Kiểm tra thuật toán.** Áp dụng allowlist thuật toán theo cấu hình và profile; từ chối thuật toán không mong đợi, yếu hoặc không được hỗ trợ. Không để header token tự quyết định chính sách xác minh.
4. **Xác minh chữ ký.** Chọn khóa phù hợp với `kid`, loại khóa, mục đích và thuật toán; xác minh chữ ký trên đúng nội dung token.
5. **Kiểm tra issuer và audience.** `iss` phải là issuer tin cậy; `aud` phải dành cho resource server/API đang xử lý.
6. **Kiểm tra thời gian.** Kiểm tra `exp`, `nbf` nếu có, và `iat` theo profile. Chỉ chấp nhận sai lệch đồng hồ nhỏ trong giới hạn được quy định.
7. **Kiểm tra loại token và claim quyền.** Dùng `typ` hoặc dấu hiệu profile khi được yêu cầu; kiểm tra scope, role hoặc permission cần thiết cho thao tác.
8. **Áp dụng chính sách bổ sung.** Kiểm tra trạng thái tài khoản, tenant, mức độ nhạy cảm của thao tác, ràng buộc người gửi hoặc trạng thái thu hồi nếu kiến trúc yêu cầu.

RFC 9068 mô tả profile JWT cho OAuth 2.0 access token, bao gồm cách dùng loại token `at+jwt` và các claim liên quan. Không phải mọi JWT được phát hành trong mọi hệ thống đều tuân theo RFC 9068; API phải biết profile mà Authorization Server đã cam kết và kiểm tra theo đúng profile đó.

Không dùng ID token OIDC để gọi API chỉ vì ID token cũng là JWT và có chữ ký hợp lệ. ID token được phát hành cho client OIDC; access token được phát hành cho resource server. API phải kiểm tra audience và mục đích để từ chối token dành cho client đăng nhập.

## 5. Introspection và xác minh JWT cục bộ

Opaque token thường cần introspection để API biết trạng thái; JWT access token có thể được xác minh cục bộ nếu API có khóa tin cậy và profile rõ ràng. Đây là khác biệt về cách đưa ra quyết định, không phải quy tắc rằng JWT tuyệt đối không được introspect hoặc opaque token không thể có cơ chế tra cứu nội bộ.

| Vấn đề | Introspection (thường với opaque token) | Xác minh JWT cục bộ |
|---|---|---|
| Trạng thái token | Hỏi Authorization Server; có thể phản ánh thu hồi mới nhất. | Dựa trên chữ ký và claim tại thời điểm xác minh; không tự biết trạng thái thu hồi mới. |
| Độ trễ | Có thêm mạng nếu không cache. | Thường thấp sau khi đã có khóa. |
| Khả năng hoạt động khi AS gián đoạn | Có thể bị ảnh hưởng nếu API không có kết quả cache hợp lệ. | Có thể tiếp tục xác minh bằng khóa đã cache cho đến khi cần cập nhật hoặc kiểm tra trạng thái khác. |
| Thay đổi quyền | Có thể phản ánh thay đổi sau lần introspection tiếp theo. | Claim trong token đã phát hành không tự thay đổi; token mới hoặc cơ chế trạng thái bổ sung mới phản ánh thay đổi. |
| Vận hành khóa | Không cần API tự xác minh chữ ký access token opaque. | Cần quản lý JWKS, cache và luân chuyển khóa an toàn. |
| Điểm rủi ro | Cache quá lâu làm chậm hiệu lực thu hồi; endpoint là thành phần quan trọng cần bảo vệ. | Token có thể tiếp tục hợp lệ đến `exp`; lỗi xác minh hoặc quản lý khóa có thể ảnh hưởng nhiều API. |

Một hệ thống cũng có thể introspect JWT access token nếu muốn hỏi trạng thái tập trung hoặc áp dụng chính sách thu hồi. Ngược lại, opaque token có thể được kiểm tra qua một kho dữ liệu nội bộ thay vì gọi endpoint HTTP riêng. Điều quyết định là hợp đồng giữa Authorization Server và resource server, không phải tên gọi token.

### Cache kết quả introspection

Để giảm độ trễ, resource server có thể cache kết quả introspection. Cache cần có TTL ngắn và phù hợp với mức rủi ro của API. Với thao tác nhạy cảm, có thể cần kiểm tra trạng thái mới hơn hoặc bỏ qua cache. Khi Authorization Server thu hồi token, API chỉ nhận biết ở lần introspection tiếp theo sau khi cache hết hạn hoặc được vô hiệu hóa.

Nếu cache kết quả `active: false`, cũng cần TTL phù hợp để tránh giữ trạng thái từ chối quá lâu sau một sự cố hoặc nhầm lẫn. Cache key phải được bảo vệ; không ghi nguyên token vào log hoặc hệ thống quan sát. Resource server nên dùng kết nối bảo mật và xác thực riêng khi gọi introspection endpoint.

## 6. Thu hồi token và thay đổi quyền

### Opaque token

Authorization Server có thể đánh dấu token là không còn hiệu lực trong kho trạng thái. Resource server hỏi introspection sẽ nhận `active: false` sau khi thay đổi có hiệu lực. Đây là lợi thế khi cần thu hồi tập trung, nhưng thời điểm API thực sự dừng chấp nhận token còn phụ thuộc cache, độ trễ đồng bộ và khả năng truy cập dịch vụ trạng thái.

### JWT tự chứa

JWT đã ký không thể bị thay đổi claim sau khi phát hành mà vẫn giữ chữ ký hợp lệ. Nếu người dùng bị khóa, scope bị giảm hoặc phiên bị thu hồi, các API xác minh chữ ký cục bộ vẫn có thể chấp nhận JWT cho đến khi token hết hạn, trừ khi kiến trúc có thêm cơ chế kiểm tra trạng thái.

Các cách giảm khoảng thời gian này gồm:

- Phát hành access token có thời hạn ngắn và dùng refresh token để xin token mới khi phiên vẫn hợp lệ.
- Duy trì denylist theo `jti` hoặc định danh token cho những trường hợp cần chặn sớm; resource server phải kiểm tra danh sách này.
- Kiểm tra trạng thái phiên, tài khoản hoặc phiên bản quyền ở kho dữ liệu tập trung đối với thao tác nhạy cảm.
- Dùng introspection hoặc một cơ chế sự kiện/thu hồi được các resource server đồng bộ khi yêu cầu thu hồi nhanh.
- Luân chuyển hoặc thu hồi khóa trong sự cố khóa bị lộ theo quy trình khẩn cấp; việc này có thể ảnh hưởng nhiều token và cần phối hợp vận hành.

Không nên thu hồi toàn bộ khóa ký chỉ để đăng xuất một người dùng thông thường. Khóa ký thường được dùng cho nhiều token và nhiều phiên; thay khóa là thao tác ở phạm vi rộng. Hãy thiết kế cơ chế thu hồi theo từng token, phiên hoặc chủ thể, và dành thu hồi khóa cho tình huống quản lý khóa hoặc xâm phạm phù hợp.

RFC 7009 mô tả OAuth 2.0 Token Revocation. Client gửi token đến revocation endpoint được công bố, theo cách xác thực và quy tắc của máy chủ. Việc endpoint xác nhận yêu cầu thu hồi không có nghĩa mọi resource server đã ngừng chấp nhận ngay lập tức; hiệu lực phụ thuộc loại token và cơ chế kiểm tra trạng thái của API.

### Refresh token không phải access token

Refresh token được client gửi đến token endpoint để xin access token mới. Resource server không dùng refresh token để gọi API và không nên nhận refresh token như bearer access token. Refresh token có thể là chuỗi opaque hoặc định dạng nội bộ của nhà cung cấp; client nên coi nó là bí mật và chỉ sử dụng theo hợp đồng với Authorization Server.

Với public client, refresh token rotation hoặc phát hiện tái sử dụng giúp giảm nguy cơ khi refresh token bị sao chép. Khi refresh token bị thu hồi, client không thể tiếp tục làm mới access token bằng token đó. Access token đã phát hành có thể vẫn được chấp nhận đến khi hết hạn nếu API không có kiểm tra trạng thái bổ sung.

## 7. Bảo vệ token trước rò rỉ và phát lại

Opaque token và JWT đều có thể là bearer token. Kẻ tấn công lấy được token có thể sử dụng token trong phạm vi quyền và thời hạn cho phép. Các biện pháp bảo vệ chính:

- Chỉ truyền token qua TLS; không đặt access token, refresh token hoặc authorization code trong URL, query string hay fragment có thể bị ghi lại.
- Không ghi token đầy đủ vào log, trace, analytics, báo cáo lỗi hoặc ticket hỗ trợ. Nếu cần đối chiếu, dùng dấu vết đã rút gọn hoặc mã định danh không thể dùng lại làm credential.
- Lưu token theo mô hình ứng dụng: backend giữ token ở phía máy chủ; mobile dùng kho lưu trữ an toàn của hệ điều hành; trình duyệt cân nhắc BFF và cookie `Secure`, `HttpOnly`, `SameSite` phù hợp.
- Giới hạn scope, audience và thời hạn; không phát hành quyền rộng hơn tác vụ cần thiết.
- Bảo vệ refresh token chặt hơn vì nó có thể tạo access token mới; áp dụng rotation và thu hồi khi nghi ngờ bị lộ.
- Với hệ thống có yêu cầu bảo đảm cao, cân nhắc sender-constrained token như mTLS hoặc DPoP nếu client, Authorization Server và API cùng hỗ trợ.
- Kiểm tra token theo đúng loại và mục đích; không chấp nhận ID token thay access token.

### Những lỗi xác minh JWT thường gặp

| Lỗi | Hậu quả | Biện pháp |
|---|---|---|
| Chỉ decode payload, không xác minh chữ ký | Claim có thể bị sửa hoặc token giả được chấp nhận. | Dùng thư viện JWT đáng tin cậy và xác minh chữ ký trước khi dùng claim. |
| Chấp nhận thuật toán tùy theo header token | Có thể dẫn đến thuật toán yếu hoặc nhầm lẫn khóa/thuật toán. | Cấu hình allowlist thuật toán và loại khóa ở phía API. |
| Không kiểm tra `iss` | Chấp nhận token từ issuer khác hoặc tenant khác. | So khớp issuer chính xác với cấu hình tin cậy. |
| Không kiểm tra `aud` | Token dành cho API khác hoặc client khác được dùng sai nơi. | Bắt buộc audience chứa định danh API hiện tại. |
| Bỏ qua `exp`/`nbf` | Token hết hạn hoặc chưa có hiệu lực vẫn được chấp nhận. | Kiểm tra claim thời gian và giới hạn clock skew. |
| Lấy khóa từ `jku`/`x5u` do token chỉ định | Kẻ tấn công có thể hướng API đến khóa do họ kiểm soát hoặc gây SSRF. | Chỉ lấy khóa từ JWKS URI tin cậy trong metadata issuer. |
| Coi mọi JWT là access token | ID token hoặc JWT cho mục đích khác có thể được dùng gọi API. | Kiểm tra profile, `typ`, audience và mục đích theo hợp đồng. |
| Đặt dữ liệu nhạy cảm trong payload ký | Người có token đọc được claim dù không thể sửa. | Chỉ đưa claim cần thiết; dùng JWE nếu thật sự cần bảo mật nội dung và profile hỗ trợ. |

## 8. Chọn opaque token hay JWT cho hệ thống

Không có định dạng nào tốt hơn trong mọi trường hợp. Hãy chọn theo cách hệ thống cần kiểm soát trạng thái, quy mô API và yêu cầu vận hành.

| Yêu cầu | Opaque token thường phù hợp khi | JWT tự chứa thường phù hợp khi |
|---|---|---|
| Thu hồi sớm | API có thể introspect thường xuyên hoặc dùng trạng thái tập trung. | Có thêm denylist, introspection hoặc kiểm tra phiên; nếu không, cần chấp nhận cửa sổ đến khi hết hạn. |
| Nhiều API phân tán | Có dịch vụ introspection sẵn sàng cao và chấp nhận độ trễ tra cứu. | API cần xác minh cục bộ ở nhiều vùng và có thể phân phối khóa công khai an toàn. |
| Quyền thay đổi thường xuyên | Máy chủ có thể phản ánh quyền mới qua introspection. | Token cũ giữ claim cũ; cần token ngắn hạn hoặc trạng thái bổ sung. |
| Giảm dữ liệu claim trong token | Token tham chiếu không phơi bày trực tiếp claim cho client. | Cần giới hạn claim và hiểu rằng payload ký có thể đọc được; có thể dùng mã hóa khi profile cho phép. |
| Độ sẵn sàng khi AS gián đoạn | Phụ thuộc cache và dịch vụ introspection. | Có thể tiếp tục xác minh bằng khóa đã cache trong giới hạn chính sách. |
| Quản lý khóa | Không yêu cầu resource server tự xác minh chữ ký opaque token. | Cần JWKS, cache, rotation và quy trình xử lý khóa bị lộ. |

Một số kiến trúc dùng opaque access token cho API bên ngoài để có kiểm soát tập trung, nhưng dùng JWT nội bộ giữa các dịch vụ tin cậy. Cách kết hợp này chỉ an toàn khi có ranh giới phát hành rõ ràng, audience riêng, chính sách ánh xạ quyền và quy trình xác minh độc lập. Không biến một token dành cho API công khai thành token nội bộ chỉ bằng cách chuyển tiếp nó qua dịch vụ trung gian.

### Ví dụ lựa chọn

**Dịch vụ thanh toán cần thu hồi quyền nhanh:** nếu token bị nghi ngờ lộ, hệ thống muốn chặn token ngay khi có yêu cầu thu hồi. Opaque token kết hợp introspection không cache hoặc cache rất ngắn có thể phù hợp. Resource server cần kết nối ổn định đến introspection service và có kế hoạch khi dịch vụ này gián đoạn.

**Nhiều API ở các vùng mạng khác nhau:** các API cần xác minh token với độ trễ thấp và không muốn gọi Authorization Server trên mỗi yêu cầu. JWT access token với thời hạn ngắn, audience riêng, JWKS được cache và quy trình rotation có thể phù hợp. Nếu yêu cầu thu hồi tức thời, cần bổ sung kiểm tra trạng thái hoặc cơ chế đồng bộ thu hồi.

**Ứng dụng web/mobile cho người dùng:** client nhận access token theo hợp đồng của OP/AS. Client không nên phụ thuộc vào cấu trúc nội bộ của access token để quyết định quyền; API/resource server mới là bên xác minh token và thực thi authorization. ID token OIDC được client xác minh để thiết lập danh tính người dùng, không dùng thay access token.

## 9. Ví dụ luồng xác minh cho hai kiểu token

Giả sử một ứng dụng quản lý hồ sơ nhận access token từ Authorization Server. API hồ sơ chỉ chấp nhận token dành cho audience `https://api.example.net/profiles` và có quyền `profiles.read`.

Nếu token là opaque, API gửi token đến introspection endpoint bằng danh tính của resource server. Authorization Server trả `active: true`, audience và scope phù hợp. API kiểm tra thêm thời hạn và chính sách tài nguyên rồi mới trả hồ sơ. Nếu token đã bị thu hồi, introspection trả `active: false` và API từ chối.

Nếu token là JWT access token, API lấy JWKS từ issuer đã cấu hình, xác minh chữ ký bằng khóa đúng, kiểm tra `iss`, `aud`, `exp`, loại token và scope. Khi mọi điều kiện đều đạt, API mới xử lý yêu cầu. Nếu token vẫn có chữ ký hợp lệ nhưng quyền của người dùng vừa bị thu hồi, API chỉ biết điều đó nếu kiến trúc có denylist, introspection, kiểm tra phiên hoặc cơ chế cập nhật trạng thái khác; nếu không, token có thể còn hợp lệ đến `exp`.

Hai trường hợp đều cần kiểm tra quyền tại API. Khác biệt là opaque token thường hỏi trạng thái hiện tại từ Authorization Server, còn JWT tự chứa cho phép kiểm tra phần lớn thông tin ngay tại API bằng khóa và claim đã tin cậy.

## 10. Nguyên tắc cần ghi nhớ

1. OAuth 2.0 không bắt buộc access token có định dạng JWT; token có thể là opaque hoặc tự chứa.
2. Opaque token là tham chiếu đến trạng thái phía máy chủ; JWT là định dạng mang claim và có thể được xác minh bằng chữ ký/khóa tin cậy.
3. JWT ký không che giấu payload. Base64URL không phải mã hóa; không đưa bí mật hoặc dữ liệu nhạy cảm vào claim không được bảo vệ bằng mã hóa phù hợp.
4. Introspection cho biết trạng thái token theo Authorization Server; API vẫn phải kiểm tra audience, scope và quyền của thao tác.
5. Xác minh JWT phải kiểm tra chữ ký, thuật toán, issuer, audience, thời hạn, loại token và claim quyền theo profile đã thống nhất.
6. JWT tự chứa không tự thu hồi tức thời; cần token ngắn hạn hoặc cơ chế trạng thái bổ sung nếu yêu cầu chặn sớm.
7. Opaque token có thể thu hồi tập trung, nhưng cache introspection quá lâu cũng làm chậm hiệu lực thu hồi.
8. Access token dành cho resource server; ID token dành cho client OIDC; refresh token chỉ dùng tại token endpoint.
9. Cả opaque token và JWT đều cần được bảo vệ như bearer credential nếu không có cơ chế ràng buộc người gửi.

Khi lựa chọn định dạng token, hãy xác định ai xác minh token, API cần biết trạng thái mới đến mức nào, quyền thay đổi thường xuyên ra sao, hệ thống có thể vận hành introspection hay phân phối khóa tốt hơn, và thời gian chấp nhận token sau thu hồi có thể dài bao lâu. Những câu trả lời đó sẽ dẫn đến quyết định phù hợp giữa token tham chiếu, JWT tự chứa hoặc kiến trúc kết hợp.
