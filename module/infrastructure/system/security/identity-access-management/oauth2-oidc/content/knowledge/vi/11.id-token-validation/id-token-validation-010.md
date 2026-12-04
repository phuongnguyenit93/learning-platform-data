# Token sai loại và nguy cơ dùng nhầm JWT

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào một lỗi thiết kế nguy hiểm: **một JWT có chữ ký hợp lệ vẫn có thể là token sai loại đối với thành phần đang nhận nó**. ID token, access token và các JWT dùng cho mục đích khác có thể cùng được phát hành bởi một issuer, dùng chung khóa ký và chứa nhiều claim giống nhau. Nếu hệ thống chỉ kiểm tra “JWT có chữ ký đúng” rồi chấp nhận, nó có thể nhầm bằng chứng đăng nhập thành quyền gọi API hoặc nhầm token dành cho API khác thành credential hợp lệ.

Phạm vi là bảo mật giao thức và kiến trúc tổng quát, không phụ thuộc Java, Spring Security hay framework cụ thể. Sau bài học, người học có thể:

- Giải thích JWT là định dạng biểu diễn token, không tự cho biết token dùng vào việc gì.
- Phân biệt ID token, access token và refresh token theo mục đích, audience và nơi sử dụng.
- Nhận diện token substitution, cross-JWT confusion và algorithm/key confusion.
- Xác minh ID token theo OIDC và access token theo hợp đồng của resource server.
- Hiểu vai trò và giới hạn của JOSE typ, aud, iss, token_use và at+jwt.
- Thiết kế các quy tắc xác minh tách biệt cho từng loại token và từ chối token sai ngữ cảnh.

## 2. JWT là định dạng, không phải mục đích

JWT (JSON Web Token) là định dạng gọn để biểu diễn một tập claim. JWT có thể được ký (JWS), mã hóa (JWE), hoặc được ký rồi mã hóa theo cấu trúc lồng nhau. Một JWT có thể được dùng làm ID token, access token theo một profile cụ thể, client assertion, logout token hoặc một loại assertion khác.

Vì vậy, nhìn thấy ba phần được phân tách bằng dấu chấm hoặc giải mã được payload JSON không đủ để biết token dùng cho mục đích nào. Cũng không đủ để chứng minh token hợp lệ. Bên nhận phải biết trước loại token mình mong đợi, issuer được tin cậy, audience hợp lệ, thuật toán và khóa được phép, cùng bộ quy tắc claim tương ứng.

Các thành phần cần phân biệt:

| Thành phần | Ý nghĩa |
|---|---|
| JWT | Định dạng biểu diễn claim; có thể được ký hoặc mã hóa |
| JWS | Cấu trúc bảo vệ tính toàn vẹn/chữ ký của nội dung |
| JWE | Cấu trúc mã hóa nội dung cho bên nhận |
| JOSE header | Metadata về cách bảo vệ nội dung, ví dụ alg, kid, typ, enc |
| Claims set | Các claim trong payload, ví dụ iss, sub, aud, exp |
| Token profile | Bộ quy tắc xác định một JWT cụ thể có ý nghĩa gì và phải được xác minh ra sao |

Một JWT có chữ ký hợp lệ chỉ cho biết nội dung được bảo vệ bởi khóa tương ứng và không bị thay đổi kể từ khi ký, theo giả định khóa và thuật toán an toàn. Chữ ký không tự chứng minh token được gửi đúng nơi, đúng client, đúng API hoặc đúng mục đích.

## 3. Phân biệt ID token, access token và refresh token

Ba loại token thường xuất hiện trong hệ thống OAuth 2.0/OIDC nhưng phục vụ các bên nhận và mục đích khác nhau.

| Thuộc tính | ID token | Access token | Refresh token |
|---|---|---|---|
| Giao thức | OIDC | OAuth 2.0 | OAuth 2.0 |
| Mục đích | Chứng minh kết quả xác thực cho OIDC client/Relying Party | Cho phép truy cập protected resource/API | Xin access token mới tại token endpoint |
| Bên nhận | Client có client_id nằm trong audience | Resource server/API được chỉ định | Authorization server/token endpoint |
| Audience điển hình | Client ID | Định danh API/resource | Không dùng làm audience của API |
| Định dạng | JWT theo OIDC; có thể được ký và/hoặc mã hóa theo cấu hình | Có thể là JWT hoặc opaque | Thường là opaque; định dạng phụ thuộc authorization server |
| Claim/quy tắc tiêu biểu | iss, sub, aud, exp, iat, có thể có nonce, auth_time, acr | Theo profile access token; có thể có iss, aud, exp, client_id, sub, scope | Credential theo chính sách vòng đời và ràng buộc client |
| Nơi sử dụng | Client xác minh rồi thiết lập phiên đăng nhập | Gửi tới API đúng audience | Gửi tới token endpoint để refresh |

### 3.1. ID token dành cho client

ID token là JWT được định nghĩa bởi OIDC. Nó chứa thông tin xác thực và định danh subject trong ngữ cảnh của issuer. Claim aud phải bao gồm client ID của Relying Party (RP). Client xác minh ID token rồi mới thiết lập phiên đăng nhập.

ID token không phải access token. Không gửi ID token tới API để thay cho access token, kể cả khi payload có sub, email, role hoặc các claim trông giống thông tin phân quyền. API không nên coi chữ ký hợp lệ của một ID token là quyền truy cập tài nguyên.

### 3.2. Access token dành cho resource server

Access token là credential mà client trình cho resource server. Nó có thể là JWT hoặc opaque string. Nếu access token là JWT theo JWT Profile for OAuth 2.0 Access Tokens (RFC 9068), nó phải tuân theo profile đó, bao gồm kiểu token JOSE typ là at+jwt và các claim/quy tắc xác minh liên quan.

Audience của access token phải phù hợp với API đang nhận. Một token dành cho Orders API không tự động hợp lệ với Payments API chỉ vì cả hai API tin cùng issuer.

### 3.3. Refresh token dành cho token endpoint

Refresh token được client gửi tới token endpoint để xin access token mới theo chính sách authorization server. Nó không phải access token và không được gửi tới resource server. Refresh token thường là chuỗi opaque; nếu một nhà cung cấp dùng cấu trúc JWT cho refresh token thì điều đó cũng không biến nó thành access token.

Không ghi refresh token vào log, URL hoặc gửi nó tới API. Client cần bảo vệ nơi lưu trữ, ràng buộc refresh token với client và áp dụng rotation/reuse detection hoặc cơ chế bảo vệ mà authorization server hỗ trợ.

## 4. Vì sao xảy ra token confusion?

Token confusion xảy ra khi một thành phần chấp nhận token hợp lệ về mặt mật mã nhưng sai mục đích hoặc sai ngữ cảnh. Tình huống thường gặp:

- API chấp nhận ID token thay cho access token.
- Ứng dụng dùng access token làm bằng chứng người dùng đã đăng nhập.
- API chấp nhận access token có audience của API khác.
- Một client chấp nhận JWT assertion hoặc logout token như ID token.
- Hệ thống chỉ kiểm tra chữ ký mà không kiểm tra issuer, audience, token profile và các claim bắt buộc.
- Bộ xác minh dùng chung cho mọi JWT, không tách quy tắc theo loại token.

Nguy cơ tăng lên khi nhiều token:

- Được ký bởi cùng một issuer và cùng một khóa.
- Có các claim trùng nhau như iss, sub, aud, exp và iat.
- Dùng cùng thuật toán ký hoặc cùng một thư viện xác minh tổng quát.
- Được chuyển qua các thành phần khác nhau nhưng không giữ rõ ngữ cảnh ban đầu.

Ví dụ, ID token của một người dùng có chữ ký hợp lệ, iss đúng và sub tồn tại. Nếu Orders API chỉ kiểm tra ba điều đó mà không yêu cầu access token profile và audience của Orders API, API có thể chấp nhận nhầm token dành cho client đăng nhập. Đây là lỗi kiểm tra ngữ cảnh, không phải lỗi thuật toán chữ ký.

## 5. Token substitution và cross-JWT confusion

### 5.1. Token substitution

Token substitution là việc đưa một token hợp lệ từ ngữ cảnh này vào vị trí dành cho token của ngữ cảnh khác.

Ví dụ:

1. Người dùng đăng nhập vào ứng dụng web và nhận ID token có aud=web-client.
2. Ứng dụng gửi nhầm ID token trong header Authorization: Bearer tới Orders API.
3. Orders API chỉ kiểm tra chữ ký và issuer, không kiểm tra audience hoặc profile access token.
4. API chấp nhận token và thực hiện thao tác dựa trên dữ liệu subject.

API đã nhầm bằng chứng xác thực dành cho client với credential ủy quyền dành cho resource server. Cách sửa là yêu cầu access token đúng profile, kiểm tra audience dành cho API và kiểm tra scope/quyền của hành động.

### 5.2. Cross-JWT confusion

Cross-JWT confusion xảy ra khi cùng một hệ thống xác minh nhiều loại JWT nhưng không phân tách đủ các quy tắc xác minh. Kẻ tấn công có thể lấy một JWT hợp lệ cho mục đích A rồi đưa nó vào nơi chỉ nên chấp nhận JWT mục đích B.

RFC 8725 khuyến nghị dùng các biện pháp như:

- Xác định rõ loại JWT và bộ quy tắc xác minh cho từng mục đích.
- Dùng explicit typing khi profile hỗ trợ.
- Dùng audience riêng biệt cho các ngữ cảnh khác nhau.
- Tránh dùng chung các khóa hoặc cấu hình xác minh theo cách làm token của mục đích này có thể được chấp nhận ở mục đích khác.
- Kiểm tra các claim bắt buộc và từ chối token thiếu hoặc sai claim.

Không phải chỉ thêm một claim tên token_type là đủ. Ranh giới phải được thực thi trong bộ xác minh: endpoint nhận loại token nào, issuer nào được tin cậy, audience nào hợp lệ, thuật toán/khóa nào được phép và profile nào phải được tuân thủ.

### 5.3. JWT có chữ ký đúng nhưng audience sai

Giả sử cùng một issuer ký:

    ID token:
      iss = https://login.example.com
      aud = web-client
      sub = user-123

    Access token:
      iss = https://login.example.com
      aud = https://api.example.com/orders
      sub = user-123
      scope = orders.read

Cả hai token có thể có chữ ký hợp lệ và cùng subject. Tuy nhiên:

- Web client chỉ dùng ID token sau khi xác minh theo OIDC.
- Orders API chỉ chấp nhận access token dành cho Orders API theo profile mà API hỗ trợ.

Không dùng chung một quy tắc kiểu “issuer đúng + chữ ký đúng + có sub” cho cả hai.

## 6. Vai trò của JOSE typ và profile at+jwt

### 6.1. JOSE header typ

Trường typ trong JOSE header có thể giúp bên nhận nhận diện loại nội dung. Ví dụ, RFC 9068 quy định JWT access token dùng kiểu at+jwt trong header để phân biệt access token theo profile này.

Tuy nhiên, typ không phải kiểm tra duy nhất:

- Một số JWT cũ hoặc profile khác dùng typ=JWT chung chung.
- Token có thể bị giả mạo nếu chữ ký và nguồn khóa không được xác minh.
- Hệ thống có thể có nhiều profile JWT với cùng một giá trị typ.
- Một nhà cung cấp có thể dùng định dạng riêng; client phải theo hợp đồng được công bố và tin cậy.

Vì vậy, kiểm tra typ phải đi cùng issuer, audience, chữ ký, thời hạn và bộ quy tắc claim của profile. Không chấp nhận token chỉ vì header khai báo typ=at+jwt.

### 6.2. JWT access token theo RFC 9068

RFC 9068 định nghĩa profile JWT cho OAuth 2.0 access token. Profile này đưa ra quy tắc về header, claim và xác minh tại resource server. Header typ dùng at+jwt; token có các claim như issuer, thời hạn, audience, subject, client ID, thời điểm phát hành và JWT ID theo yêu cầu của profile.

Resource server dùng profile này cần:

- Xác minh chữ ký theo khóa tin cậy của authorization server.
- Kiểm tra thuật toán được phép.
- Kiểm tra typ theo profile.
- Kiểm tra iss, aud, exp và các điều kiện thời gian.
- Kiểm tra client_id, sub, jti, scope hoặc các claim khác theo yêu cầu profile và chính sách API.
- Áp dụng authorization policy trên tài nguyên/hành động thực tế.

Không phải mọi access token JWT trên thị trường đều tuân theo RFC 9068. Nếu issuer dùng profile riêng, resource server phải dùng đúng hợp đồng đó; không tự áp đặt hoặc bỏ qua các kiểm tra chỉ dựa vào hình dạng JWT.

### 6.3. Không dựa vào typ đơn lẻ để nhận dạng ID token

OIDC định nghĩa ID token là JWT và quy định các claim cùng quy trình xác minh của nó. Header typ có thể không đủ để phân biệt với một JWT khác nếu hệ thống dùng giá trị chung. Cách phân biệt chắc chắn là xác minh theo profile OIDC: issuer đã chọn, audience chứa client ID, nonce và các điều kiện xác thực tương ứng.

Nếu hệ thống phát hành nhiều loại JWT, nên dùng profile và audience tách biệt, cùng các quy tắc xác minh riêng. Không cố suy luận mục đích token từ tên claim tùy biến hoặc chỉ từ header.

## 7. Xác minh ID token đúng theo OIDC

OIDC client/RP phải biết mình đang xác minh ID token. Bộ xác minh cần lấy issuer và JWKS từ cấu hình hoặc metadata discovery đã được tin cậy.

### 7.1. Các bước xác minh

1. **Xác định issuer mong đợi.** Lấy từ cấu hình hoặc discovery đã xác minh; không dùng iss trong token chưa xác minh để tự chọn issuer.
2. **Chọn khóa tin cậy.** Dùng JWKS URI của issuer đã chọn. kid chỉ giúp chọn khóa trong JWKS tin cậy; không tự động tải jku hoặc x5u do token chỉ định.
3. **Kiểm tra cấu trúc và chữ ký.** Từ chối token sai định dạng, chữ ký không hợp lệ hoặc thuật toán không nằm trong allowlist.
4. **Kiểm tra iss.** Giá trị phải khớp chính xác issuer mong đợi.
5. **Kiểm tra aud.** Audience phải chứa client_id của RP.
6. **Kiểm tra azp.** Áp dụng quy tắc OIDC khi có nhiều audience; nếu azp xuất hiện, xác minh authorized party phù hợp với client.
7. **Kiểm tra exp và iat.** ID token chưa hết hạn và thời điểm phát hành hợp lý; chỉ cho phép clock skew nhỏ theo chính sách.
8. **Kiểm tra nonce.** Nếu request đã gửi nonce, claim nonce phải khớp giá trị được lưu cho đúng giao dịch.
9. **Kiểm tra điều kiện xác thực bổ sung.** Nếu dùng max_age, xác minh auth_time; nếu yêu cầu mức xác thực, kiểm tra acr/amr theo hợp đồng với OP.
10. **Chỉ thiết lập phiên sau khi tất cả kiểm tra bắt buộc thành công.**

Không coi sub, email, email_verified hoặc role claim là bằng chứng thay thế chữ ký, issuer, audience và các điều kiện của OIDC.

### 7.2. Audience của ID token

Audience của ID token xác định client được phép nhận và sử dụng token. Trong OIDC, aud phải chứa client ID của RP. Nếu ID token được phát hành cho client A, client B không được chấp nhận chỉ vì cùng tin issuer.

Ví dụ:

    aud = "web-client-A"

Web client B có client_id=web-client-B phải từ chối ID token này. Việc người dùng là cùng một subject hoặc issuer là cùng nhà cung cấp không làm audience trở nên hợp lệ.

### 7.3. Subject không phải quyền truy cập API

Claim sub định danh subject trong phạm vi issuer. Nó không tự cấp quyền đọc, sửa hay xóa dữ liệu. Ứng dụng dùng cặp issuer + subject để liên kết danh tính, còn API cần access token đúng audience và kiểm tra scope/quyền.

Không suy luận người dùng có quyền quản trị chỉ vì ID token có sub hoặc email thuộc một domain nhất định. Quyền nghiệp vụ cần được xác định bởi chính sách đáng tin cậy của ứng dụng/API.

## 8. Xác minh access token đúng tại resource server

Resource server không xác minh access token bằng quy tắc ID token. Nó cần biết issuer nào được phép cấp token cho API và định danh audience của chính API.

### 8.1. Access token dạng JWT

Nếu issuer phát hành access token theo RFC 9068, resource server nên xác minh theo profile này. Các kiểm tra cốt lõi:

- Chữ ký được xác minh bằng khóa công khai lấy từ issuer đã tin cậy.
- Thuật toán nằm trong allowlist, không bị token tự chọn.
- Header typ phù hợp với profile, ví dụ at+jwt khi dùng RFC 9068.
- iss khớp authorization server được API tin cậy.
- aud chứa định danh resource server/API đang nhận token.
- exp còn hiệu lực; kiểm tra nbf nếu có và xử lý clock skew có giới hạn.
- client_id, sub, jti, scope và các claim khác được kiểm tra theo profile và chính sách API.
- Quyền đủ cho endpoint, tài nguyên, tenant và hành động cụ thể.

Nếu access token JWT dùng profile riêng của nhà cung cấp, resource server phải dùng đúng profile đó. Không chấp nhận JWT chỉ vì có iss, sub và chữ ký hợp lệ.

### 8.2. Access token opaque

OAuth 2.0 không bắt buộc access token phải là JWT. Với token opaque, resource server thường dùng introspection endpoint đã được cấu hình tin cậy hoặc cơ chế kiểm tra trạng thái do authorization server cung cấp.

Resource server cần xác minh phản hồi introspection có trạng thái active và các thuộc tính cần thiết cho API: issuer/authorization server, audience/resource, scope, client, subject và thời hạn nếu được cung cấp. Không tự giải mã hoặc đoán cấu trúc của chuỗi opaque.

### 8.3. Không chấp nhận ID token ở API

Một API cần access token. Nếu nhận JWT có vẻ giống ID token, API không nên thử “xem có claim sub không” rồi quyết định. API phải áp dụng bộ xác minh access token đã định nghĩa và từ chối token không phù hợp profile/audience.

Nếu access token được cấp theo RFC 9068, typ=at+jwt là một tín hiệu profile bổ sung. Nhưng API vẫn phải kiểm tra chữ ký, issuer, audience, thời hạn, scope và quyền. ID token không trở thành access token chỉ vì header hoặc claim bị sao chép.

## 9. Algorithm confusion và nguồn khóa

### 9.1. Không để token tự quyết định thuật toán

JWT header có trường alg, nhưng bên nhận phải có allowlist thuật toán được phép theo issuer/profile. Không chấp nhận alg=none hoặc thuật toán ngoài chính sách. Không chuyển đổi tùy tiện giữa thuật toán bất đối xứng và đối xứng vì cùng một giá trị khóa có thể bị diễn giải sai.

Ví dụ, nếu hệ thống mong đợi RS256, không được lấy khóa công khai RSA rồi dùng nhầm như shared secret cho HS256 chỉ vì token khai báo HS256. Cấu hình thuật toán phải gắn với issuer và loại token, không lấy từ dữ liệu chưa xác minh.

### 9.2. Chọn khóa từ nguồn tin cậy

- Lấy JWKS URI từ metadata của issuer đã xác minh.
- Dùng kid để chọn khóa trong JWKS đó; không coi kid là bằng chứng nguồn gốc.
- Không tự động tải khóa từ jku/x5u tùy ý trong header.
- Kiểm tra loại khóa, use/key_ops và thuật toán tương thích theo chính sách.
- Hỗ trợ key rotation bằng cách làm mới JWKS có kiểm soát.
- Không dùng cùng một key set cho các issuer hoặc profile không có quan hệ tin cậy rõ ràng.

### 9.3. JWT mã hóa (JWE)

Một ID token có thể được mã hóa cho RP theo cấu hình OIDC. Khi nhận JWE, client cần giải mã bằng khóa riêng phù hợp và tiếp tục xác minh chữ ký/nội dung theo cấu trúc bảo vệ được cấu hình. Giải mã thành công không tự chứng minh token đến từ issuer tin cậy.

Không được bỏ bước kiểm tra chữ ký chỉ vì token đã được mã hóa. Mã hóa bảo vệ tính bí mật; chữ ký hoặc cơ chế xác thực tương ứng bảo vệ nguồn gốc và tính toàn vẹn theo profile.

## 10. Những quy tắc xác minh không được dùng chung một cách máy móc

| Loại token | Bên xác minh | Kiểm tra trọng tâm | Không được làm |
|---|---|---|---|
| ID token | OIDC client/RP | Issuer, chữ ký, audience=client_id, thời hạn, nonce, auth_time khi cần | Gửi ID token tới API như access token |
| JWT access token | Resource server | Issuer, chữ ký, audience=API, profile/typ, thời hạn, scope và quyền | Chấp nhận ID token chỉ vì cùng issuer/chữ ký |
| Opaque access token | Resource server | Introspection/trạng thái, audience/resource, scope, thời hạn và quyền | Tự giải mã hoặc giả định opaque token là JWT |
| Refresh token | Client tại token endpoint | Client binding, trạng thái, rotation/reuse và chính sách cấp lại | Gửi refresh token tới resource server |
| Client assertion JWT | Authorization server tại endpoint xác thực client | Issuer/subject/client, audience token endpoint, thời hạn, chữ ký và chống replay | Chấp nhận assertion làm ID token hoặc access token |
| Logout token | RP theo OIDC Back-Channel Logout | Issuer, audience, sự kiện logout, jti, thời hạn và claim bắt buộc | Dùng logout token để đăng nhập hoặc gọi API |

Mỗi loại token cần một entry point và một validator riêng. Có thể dùng chung thư viện mật mã để kiểm tra chữ ký, nhưng không dùng chung một hàm “verify JWT” trả về kết quả trusted cho mọi ngữ cảnh mà không áp dụng profile riêng.

## 11. Các ví dụ token sai loại

### 11.1. Gửi ID token tới API

Một client nhận ID token có aud=web-client. Client gửi token đó tới:

    GET /v1/orders
    Authorization: Bearer <ID_TOKEN>

Orders API có audience là https://api.example.com/orders. API phải từ chối vì audience và token profile không đúng. Chữ ký hợp lệ của ID token không làm nó trở thành access token.

### 11.2. Dùng access token để tạo phiên đăng nhập

Một ứng dụng nhận access token và chỉ giải mã claim sub để tạo cookie đăng nhập. Đây là lỗi vì access token dành cho resource server và audience có thể là API khác. Client không có bằng chứng OIDC rằng token là ID token dành cho chính client.

Ứng dụng cần thực hiện OIDC, nhận ID token và xác minh theo OIDC trước khi thiết lập phiên đăng nhập.

### 11.3. Dùng token của API A ở API B

Orders API phát hành hoặc nhận access token có aud=orders-api. Client gửi token tới Payments API. Payments API phải từ chối vì audience không dành cho nó. Không được bỏ kiểm tra audience chỉ vì hai API dùng chung authorization server.

### 11.4. Nhầm JWT assertion với ID token

Một confidential client gửi JWT assertion tới token endpoint để xác thực client. Assertion có thể chứa iss, sub, aud, iat, exp và jti, trông giống một số claim trong ID token. Tuy nhiên, nó được ký cho token endpoint và mục đích client authentication. RP không được dùng assertion đó làm bằng chứng đăng nhập người dùng.

## 12. Cách thiết kế validator theo ngữ cảnh

Thay vì một validator tổng quát chỉ trả về “JWT hợp lệ”, hãy định nghĩa các điểm nhận token theo mục đích:

1. **ID token validator:** chỉ được gọi trong OIDC callback/token response; yêu cầu issuer OP đã chọn, audience chứa client ID, chữ ký hợp lệ, thời hạn, nonce và các claim OIDC cần thiết.
2. **Access token validator:** chỉ được gọi ở resource server; yêu cầu issuer được API tin cậy, audience của API, profile access token, thời hạn và quyền.
3. **Client assertion validator:** chỉ được gọi tại endpoint xác thực client; yêu cầu client identity, audience là token endpoint, thời hạn ngắn, chữ ký và chống replay.
4. **Logout token validator:** chỉ được gọi trong endpoint logout tương ứng; kiểm tra các claim/sự kiện theo OIDC Back-Channel Logout.

Mỗi validator nên có:

- Danh sách issuer được phép.
- Bộ thuật toán và khóa được phép.
- Audience mong đợi.
- Token profile và loại token được chấp nhận.
- Claim bắt buộc và điều kiện thời gian.
- Chính sách xử lý lỗi và ghi log không lộ credential.

Không cho người gọi tùy ý truyền audience mong đợi hoặc issuer mong đợi từ request chưa xác thực. Ngữ cảnh xác minh phải được chọn từ cấu hình route, client registration hoặc trust policy của dịch vụ.

## 13. Xử lý lỗi và ghi log

Khi token không đúng loại hoặc sai ngữ cảnh:

- Từ chối token và không tạo phiên/không thực hiện API operation.
- Không thử lần lượt nhiều validator cho tới khi một validator chấp nhận token.
- Không fallback từ access token validation sang ID token validation hoặc ngược lại.
- Trả lỗi phù hợp với giao thức và không tiết lộ chi tiết nội bộ giúp kẻ tấn công dò khóa, issuer hoặc token.
- Ghi log sự kiện ở mức cần thiết: loại endpoint, issuer profile được mong đợi, loại lỗi tổng quát và correlation ID.
- Không ghi toàn bộ token, refresh token, authorization code, client assertion hoặc private key.

Có thể ghi nhận các nguyên nhân như invalid signature, wrong issuer, wrong audience, expired token, unsupported token type hoặc insufficient scope trong hệ thống giám sát nội bộ, nhưng cần giới hạn quyền truy cập log và tránh đưa credential vào trường log.

## 14. Rủi ro và biện pháp phòng vệ

| Rủi ro | Cách xảy ra | Biện pháp |
|---|---|---|
| ID token substitution | API nhận ID token thay access token | API dùng access token validator và audience riêng |
| Access token used as login proof | Client giải mã access token để tạo phiên | Yêu cầu OIDC ID token và xác minh theo OIDC |
| Cross-JWT confusion | Validator dùng chung chấp nhận nhiều profile | Validator riêng, explicit typing và audience tách biệt |
| Wrong audience | Token dành cho client/API khác được chấp nhận | Kiểm tra aud theo đúng bên nhận |
| Wrong issuer | Token từ issuer không được tin cậy được chấp nhận | Allowlist issuer; kiểm tra iss chính xác |
| Algorithm confusion | Token tự chọn thuật toán hoặc chuyển cách diễn giải khóa | Algorithm allowlist gắn với issuer/profile |
| Key source injection | jku/x5u dẫn validator tới khóa do kẻ tấn công kiểm soát | Chỉ dùng JWKS từ issuer đã xác minh |
| Refresh token misuse | Refresh token bị gửi tới API hoặc bị lộ | Chỉ gửi tới token endpoint; lưu an toàn, rotation và revocation |
| Client assertion confusion | JWT assertion bị dùng như token đăng nhập | Audience và validator riêng cho token endpoint |
| Logout token confusion | Logout token bị chấp nhận như ID token | Validator riêng theo Back-Channel Logout |

## 15. Checklist kiểm tra token đúng loại

- [ ] Thành phần nhận token đã xác định rõ nó đang mong đợi ID token, access token hay loại JWT khác.
- [ ] JWT được xem là định dạng; mục đích token được xác định bằng profile và ngữ cảnh giao thức.
- [ ] Issuer mong đợi đến từ cấu hình/trust metadata đã xác minh.
- [ ] Khóa được lấy từ JWKS tin cậy; kid chỉ dùng chọn khóa trong tập đó.
- [ ] Thuật toán được allowlist theo issuer và profile.
- [ ] ID token được xác minh theo OIDC: iss, aud, chữ ký, exp, iat, nonce và auth_time khi cần.
- [ ] Access token được xác minh theo profile API: iss, aud của resource server, thời hạn, typ nếu profile yêu cầu, scope và quyền.
- [ ] Nếu dùng RFC 9068, JWT access token được kiểm tra theo profile at+jwt.
- [ ] Opaque access token được kiểm tra qua introspection hoặc cơ chế trạng thái đáng tin cậy.
- [ ] Refresh token chỉ được gửi tới token endpoint và được quản lý như credential riêng.
- [ ] Client assertion và logout token có validator riêng, audience và claim phù hợp.
- [ ] Không dùng sub, email hoặc chữ ký hợp lệ làm lý do bỏ qua audience/profile.
- [ ] Không thử nhiều validator hoặc fallback sang loại token khác khi xác minh thất bại.
- [ ] Token sai loại/sai audience bị từ chối và không làm thay đổi phiên hoặc dữ liệu.
- [ ] Log không chứa token, code, refresh token, assertion hoặc khóa riêng.

## 16. Bài tập thực hành

1. Một ID token có chữ ký hợp lệ, iss đúng và sub tồn tại nhưng aud=web-client. Orders API có được chấp nhận token này không? Giải thích.
2. Một access token JWT có aud=orders-api được gửi tới Payments API. Xác định các kiểm tra khiến Payments API từ chối.
3. Một hệ thống dùng cùng khóa ký cho ID token và access token. Đề xuất các quy tắc bổ sung để tránh cross-JWT confusion.
4. JWT header có typ=at+jwt, nhưng chữ ký sai và iss không nằm trong allowlist. Có nên chấp nhận không? Vì sao?
5. Một access token opaque được gửi tới resource server. Trình bày cách kiểm tra qua introspection mà không giả định token là JWT.
6. Một JWT assertion có iss, sub, aud, exp và jti được gửi tới token endpoint. Giải thích vì sao nó không thể được dùng làm ID token.
7. Một RP nhận ID token có nhiều audience. Nêu cách kiểm tra aud và azp theo quy tắc OIDC.
8. Một ứng dụng dùng access token để tạo phiên vì payload có email và role. Thiết kế lại luồng bằng OIDC Authorization Code Flow.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| JWT | Định dạng token chứa claim, không tự xác định mục đích |
| JWS | Cấu trúc ký/xác minh tính toàn vẹn |
| JWE | Cấu trúc mã hóa nội dung |
| ID token | JWT xác thực dành cho OIDC client |
| Access token | Credential truy cập resource server |
| Refresh token | Credential xin access token mới tại token endpoint |
| Audience (aud) | Bên nhận token được phép sử dụng |
| Issuer (iss) | Bên phát hành token |
| JOSE typ | Gợi ý loại nội dung/token theo profile |
| at+jwt | Kiểu JWT access token theo RFC 9068 |
| Token substitution | Đưa token hợp lệ từ ngữ cảnh khác vào nơi không phù hợp |
| Cross-JWT confusion | Nhầm lẫn giữa các profile JWT do quy tắc xác minh không tách biệt |
| Algorithm confusion | Lỗi do chấp nhận thuật toán hoặc diễn giải khóa sai |
| JWKS | Tập khóa công khai của issuer dùng xác minh chữ ký |
| Introspection | Cơ chế hỏi authorization server về trạng thái token |

Nguyên tắc quan trọng nhất là **xác minh token theo đúng mục đích và đúng bên nhận**. Chữ ký hợp lệ chỉ là một phần của quá trình. OIDC client phải xác minh ID token theo OIDC; resource server phải xác minh access token theo profile dành cho API; refresh token, client assertion và logout token phải được xử lý tại đúng endpoint và theo quy tắc riêng.
