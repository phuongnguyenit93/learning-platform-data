# Client authentication bằng bí mật, khóa hoặc chứng thư theo hồ sơ

Client authentication là bước một ứng dụng chứng minh danh tính của chính nó với Keycloak theo phương thức đã đăng ký. Nó khác với việc người dùng đăng nhập, khác với quyền của service account và khác với việc API xác minh access token.

Một backend có thể xác thực bằng shared secret, bằng JWT được ký với private key hoặc bằng chứng thư trong một kiến trúc X.509/mTLS phù hợp. Lựa chọn đúng không chỉ dựa trên phương thức nào có vẻ mạnh hơn, mà phải phù hợp với **khả năng giữ credential, yêu cầu của hồ sơ bảo mật, thư viện tích hợp và năng lực vận hành vòng đời khóa**.

Bài này xây dựng cách lựa chọn, cấu hình và kiểm chứng các phương thức đó trong hệ thống quản lý danh tính tập trung. Các ví dụ áp dụng chung cho backend, API gateway và tiến trình máy, không phụ thuộc ngôn ngữ hoặc framework.

## 1. Xác thực client trả lời câu hỏi nào?

Một request xin token có thể cần nhiều loại bằng chứng:

```text
Client nào đang gọi?
Client có chứng minh được danh tính của mình không?
Loại grant có được phép không?
Chủ thể được cấp token có những quyền nào?
Scope và audience nào được phép?
Token sẽ được bảo vệ khi sử dụng tại API ra sao?
```

Client authentication giải quyết câu hỏi thứ hai, dựa trên Client ID và credential đã đăng ký. Nó không tự trả lời các câu hỏi còn lại.

Ví dụ `billing-worker` xác thực thành công bằng private key vẫn không có quyền duyệt hóa đơn nếu service account và phạm vi role không được cấp tương ứng. Một backend xác thực bằng secret cũng không được đổi authorization code của client khác thành token chỉ vì nó có secret hợp lệ của mình.

### Phân biệt các lớp

| Lớp | Ví dụ | Đối tượng được chứng minh |
|---|---|---|
| Xác thực người dùng | Mật khẩu, MFA, đăng nhập qua IdP | Người dùng |
| Xác thực client | Shared secret, signed JWT, chứng thư | Ứng dụng/client |
| Cấp quyền | Role, scope, policy | Khả năng được phép |
| Bảo vệ việc sử dụng token | Kiểm tra bearer token hoặc token có ràng buộc bên gửi | Request gọi API và bằng chứng liên quan |

Một hồ sơ bảo mật cần quy định rõ từng lớp. Chọn phương thức xác thực client tốt không bù được role quá rộng hoặc API bỏ qua audience.

## 2. Trước hết, client có giữ được credential không?

Một secret hoặc private key tĩnh được nhúng vào JavaScript hay gói ứng dụng phân phối rộng không thể được coi là bí mật chung được bảo vệ đáng tin cậy trước người sử dụng.

| Môi trường | Hướng tiếp cận phổ biến |
|---|---|
| Backend trên hạ tầng tổ chức | Có thể dùng confidential client và credential máy chủ |
| Worker máy–máy | Có thể dùng secret, private key hoặc chứng thư theo hồ sơ |
| SPA chạy trong trình duyệt | Public client với luồng phù hợp, thường là Authorization Code và PKCE |
| Ứng dụng native phân phối rộng | Không dựa vào credential tĩnh nhúng chung; thiết kế theo hồ sơ native phù hợp |

PKCE không biến public client thành confidential client. Nó bảo vệ một quan hệ trong luồng authorization code bằng verifier, không cung cấp một shared secret tĩnh có thể giữ kín trên mọi thiết bị.

Một kiến trúc dùng khóa riêng theo thiết bị hoặc phần cứng có thể có mô hình khác, nhưng phải được thiết kế và đăng ký rõ ràng. Không chỉ chuyển từ chuỗi secret sang file private key trong gói ứng dụng rồi coi vấn đề đã được giải quyết.

## 3. Hồ sơ xác thực là hợp đồng giữa các bên

“Hồ sơ” ở đây là tập yêu cầu đã được tổ chức hoặc tiêu chuẩn áp dụng xác định, chẳng hạn:

```text
loại client: backend máy–máy
phương thức: private_key_jwt
thuật toán: chỉ những thuật toán được phê duyệt và hỗ trợ
thời hạn assertion: ngắn, có giới hạn rõ
định danh khóa: kid bắt buộc theo hợp đồng
chống dùng lại: có chính sách và kiểm chứng
nguồn public key: JWKS đã đăng ký
quy trình rotation: có khoảng chồng lấn và thời hạn loại bỏ khóa cũ
```

Hồ sơ phải phù hợp với khả năng của Keycloak, thư viện OAuth, proxy và kho khóa trong phiên bản triển khai. Metadata công bố các phương thức server hỗ trợ không có nghĩa mọi client đã được phép sử dụng tất cả phương thức đó.

Có thể kiểm tra metadata OIDC, trong đó có thông tin như `token_endpoint_auth_methods_supported` khi được công bố. Sau đó vẫn phải kiểm tra authenticator thực tế của client và chính sách đang áp dụng.

Client Policies/Client Profiles trong Keycloak có thể giúp áp đặt một số yêu cầu khi phiên bản và executor tương ứng hỗ trợ. Không coi việc đặt tên profile là đã tự thực thi mọi điều kiện. Cần xác nhận cấu hình sinh ra, hành vi server và những yêu cầu phải thực hiện ở hạ tầng bên ngoài.

Nếu áp dụng một hồ sơ tiêu chuẩn, tính phù hợp còn có thể bao gồm luồng cấp phép, redirect URI, PKCE, chữ ký request, ràng buộc token và các yêu cầu khác. Không gắn nhãn tuân thủ chỉ vì đã chọn private key hoặc mTLS.

## 4. So sánh các lựa chọn chính

| Phương thức | Client giữ gì? | Keycloak cần gì để xác minh? | Điểm vận hành chính |
|---|---|---|---|
| Client secret trực tiếp | Shared secret | Secret hoặc dữ liệu xác minh tương ứng | Phân phối và rotation secret |
| JWT ký bằng shared secret | Shared secret dùng cho MAC | Shared secret tương ứng | Không có lợi ích tách biệt private/public key |
| JWT ký bằng private key | Private key | Public key/cert/JWKS đã đăng ký | Quản lý key ID, thuật toán, cache và rotation |
| X.509/mTLS theo cấu hình | Private key và chứng thư client | Chuỗi tin cậy, cấu hình TLS và ánh xạ danh tính | PKI, proxy, hết hạn và chứng minh sở hữu khóa |

Tên authenticator trên giao diện Keycloak có thể tương ứng với các nhóm như Client ID and Secret, Signed JWT, Signed JWT with Client Secret hoặc X.509 Certificate. Tên, lựa chọn chi tiết và phương thức giao thức công bố có thể thay đổi theo phiên bản.

Chọn một authenticator không có nghĩa mọi biến thể giao thức trong cùng nhóm đều được hỗ trợ hoặc bật. Hai phía phải thống nhất chính xác phương thức, thuật toán và cách truyền bằng chứng.

## 5. Xác thực bằng shared secret

### Client secret trực tiếp

Các phương thức OAuth thường gặp gồm:

- `client_secret_basic`: truyền thông tin xác thực qua HTTP Basic theo quy tắc OAuth.
- `client_secret_post`: truyền tham số client trong form body khi được hỗ trợ và cho phép.

HTTP Basic dùng mã hóa biểu diễn, không phải mã hóa bảo mật dữ liệu. TLS vẫn cần thiết. Không tự ghép chuỗi mà bỏ qua cách mã hóa các ký tự đặc biệt; nên dùng thư viện đã triển khai đúng phương thức.

Ví dụ khái niệm cho client credentials:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <giá trị do thư viện OAuth tạo>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Không đặt secret trong URL. Cả header Authorization và form body cũng cần được lọc khỏi log, tracing và thông báo lỗi.

### JWT ký bằng shared secret

Với phương thức kiểu `client_secret_jwt`, client tạo một assertion được xác thực bằng shared secret theo thuật toán cho phép. Secret không được gửi nguyên văn theo cùng cách của Basic/Post, nhưng hai bên vẫn chia sẻ bí mật.

Điều này không biến secret thành một cặp khóa bất đối xứng. Nếu secret bị lộ, bên giữ nó có thể tạo assertion tương ứng. Cần entropy đủ mạnh, thuật toán cho phép rõ ràng, thời hạn assertion và chính sách chống replay phù hợp.

Không cho phép lựa chọn thuật toán tùy ý từ header JWT. Server phải kiểm tra phương thức và thuật toán theo cấu hình đã đăng ký, tránh nhầm lẫn giữa khóa đối xứng và bất đối xứng.

### Khi nào phù hợp?

Shared secret có thể phù hợp khi hệ thống có số lượng client vừa phải, consumer được quản lý tốt và hồ sơ chấp nhận phương thức đó. Ưu điểm là tích hợp tương đối đơn giản; điểm cần kiểm soát là phân phối, sao chép và rotation bí mật chung.

Không dùng cùng một secret cho nhiều client không liên quan hoặc giữa development và production. Nếu một consumer bị xâm nhập, phạm vi credential bị ảnh hưởng phải được giới hạn.

## 6. Xác thực bằng private_key_jwt

Trong mô hình này, client giữ private key và ký một JWT assertion. Keycloak xác minh bằng public key đã được đăng ký hoặc lấy từ nguồn khóa được cấu hình tin cậy.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Kho khóa của client
    participant I as Keycloak
    C->>K: Yêu cầu ký assertion
    K-->>C: JWT đã ký
    C->>I: Token request kèm client_assertion
    I->>I: Kiểm tra client, khóa, chữ ký, claim và policy
    I-->>C: Token hoặc lỗi
```

Private key không cần được gửi tới Keycloak để nó xác minh chữ ký của client. Public key hoặc chứng thư công khai không phải bí mật, nhưng tính toàn vẹn của quá trình đăng ký khóa là yếu tố bảo mật quan trọng.

### Assertion không phải access token

Ví dụ header và payload chưa ký:

```json
{
  "alg": "RS256",
  "kid": "billing-worker-key-2026-02",
  "typ": "JWT"
}
```

```json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://identity.example.test/realms/workforce/protocol/openid-connect/token",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "assertion-f61d9d75"
}
```

Các timestamp và thời hạn 60 giây chỉ minh họa một lựa chọn hồ sơ, không phải mặc định Keycloak hoặc thời điểm để dùng trực tiếp.

Trong assertion:

- `iss` và `sub` nhận diện client theo hợp đồng xác thực.
- `aud` phải khớp giá trị server chấp nhận cho phương thức đó; URL token endpoint là một lựa chọn thường dùng trong hồ sơ phù hợp.
- `exp` giới hạn thời gian assertion có thể được chấp nhận.
- `iat` và các điều kiện thời gian khác cần xét cùng clock skew cho phép.
- `jti` cung cấp định danh để cơ chế chống dùng lại có thể nhận diện assertion.
- `kid` giúp chọn đúng public key trong tập khóa được tin cậy.

Không suy ra chỉ cần có `jti` là replay đã bị chặn. Phải kiểm chứng server có cơ chế phát hiện lại tương ứng, thời gian lưu và hành vi khi request tới các node khác nhau trong cụm.

### Token request

```http
POST /realms/workforce/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=billing-worker&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<jwt-da-ky>
```

Request thực tế phải được form-encode đúng. Ví dụ không chứa private key và không thể thực thi nếu chưa tạo assertion hợp lệ.

Không đồng thời thêm Basic authentication như một cách thử dự phòng nếu hồ sơ yêu cầu private_key_jwt. Client phải dùng phương thức đã đăng ký; tự động hạ cấp sang credential yếu hơn khi có lỗi có thể phá vỡ chính sách mong muốn.

### Public key và JWKS

Nếu dùng JWKS đã đăng ký:

- Endpoint cung cấp khóa phải được cấu hình và bảo vệ tính toàn vẹn.
- Keycloak phải chọn khóa theo nguồn đã tin cậy, không theo một URL tùy ý do JWT tự khai báo.
- Thuật toán và loại khóa phải phù hợp phương thức đã cho phép.
- Việc đổi `kid`, thêm khóa mới và cache cần có kế hoạch.
- Không cho phép unknown `kid` dẫn tới bỏ qua xác minh hoặc thử một nguồn không tin cậy.

JWKS công khai không có nghĩa mọi endpoint nội bộ đều được phép làm nguồn khóa. Quá trình đăng ký URL và đường tải khóa cần xét ranh giới mạng, quyền sửa cấu hình và những yêu cầu hạ tầng liên quan.

## 7. Xác thực bằng chứng thư và mTLS

mTLS bổ sung việc client chứng minh sở hữu private key tương ứng với chứng thư trong quá trình thiết lập TLS. Ở mức phù hợp, server xác minh chuỗi chứng thư và dùng danh tính từ chứng thư để nhận diện client được phép.

Cần phân biệt hai việc:

1. Chứng thư được TLS layer chấp nhận theo trust configuration.
2. Chứng thư đó được ánh xạ đúng tới client đã đăng ký và được phép gọi endpoint.

Một chứng thư được cấp bởi CA tin cậy không nên tự làm mọi chủ thể có chứng thư từ CA đó trở thành bất kỳ client nào họ chọn.

### Những yêu cầu cần xác định

| Thành phần | Câu hỏi |
|---|---|
| Trust store/CA | Những chuỗi cấp nào được tin cậy? |
| Danh tính client | Subject/SAN hoặc tiêu chí nào được dùng và kiểm tra? |
| Ánh xạ | Chứng thư nào được phép đại diện cho Client ID nào? |
| Hết hạn | Điều gì xảy ra khi chứng thư hết hạn hoặc chưa có hiệu lực? |
| Thu hồi | Hệ thống có kiểm tra thu hồi không, bằng cơ chế nào và với độ trễ nào? |
| Private key | Workload giữ và sử dụng khóa bằng cách nào? |
| TLS termination | Keycloak trực tiếp thấy chứng thư hay nhận qua proxy? |

Không dùng một biểu thức Subject DN quá rộng để bỏ qua công việc ánh xạ. Cũng không mặc định mọi cơ chế CRL/OCSP hoặc kiểm tra thu hồi đều tự hoạt động nếu chưa cấu hình và kiểm chứng.

Khả năng xác thực X.509 của Keycloak, phương thức mTLS được công bố và cách cấu hình cụ thể phụ thuộc phiên bản/hồ sơ. Không xem các nhãn TLS client authentication khác nhau là những lựa chọn có thể thay thế tùy ý.

### Khi TLS kết thúc tại proxy

Nếu proxy kết thúc mTLS rồi chuyển thông tin chứng thư đến Keycloak, ranh giới tin cậy mở rộng sang proxy và đường truyền phía sau.

Cần bảo đảm:

- Proxy đã thật sự xác minh chứng thư theo chính sách.
- Header mang thông tin chứng thư được proxy tạo hoặc làm sạch.
- Request ngoài không thể đi trực tiếp đến backend và tự đặt header đó.
- Keycloak chỉ tin thông tin từ proxy được chỉ định bằng cơ chế hỗ trợ.
- Kênh proxy–backend và quyền truy cập mạng được bảo vệ phù hợp.

Một header `X-Client-Cert` tự khai báo không phải bằng chứng sở hữu private key. Không dùng việc “có chuỗi chứng thư trong header” để thay mTLS hoặc xác minh từ proxy tin cậy.

## 8. Xác thực bằng mTLS không tự làm token bị ràng buộc chứng thư

Đây là ranh giới dễ bị hiểu sai nhất.

```text
mTLS client authentication:
  chứng minh client khi xin token

mTLS certificate-bound access token:
  token bị ràng buộc với chứng thư và bên nhận kiểm tra ràng buộc khi dùng
```

Nếu chỉ xác thực client tại token endpoint rồi phát hành một bearer token thông thường, người có token vẫn có thể sử dụng nó theo mô hình bearer trong phạm vi API chấp nhận.

Để token được ràng buộc chứng thư, cần toàn bộ thiết kế tương ứng:

- Keycloak phát hành token theo cơ chế ràng buộc được hỗ trợ và cấu hình.
- Token mang bằng chứng xác nhận tương ứng, chẳng hạn thông tin `cnf` theo hồ sơ.
- Client gọi API bằng kênh thể hiện chứng thư phù hợp.
- API hoặc thành phần tin cậy thực thi kiểm tra ràng buộc với chứng thư thực tế.

Chỉ nhìn thấy claim `cnf` không đủ nếu API bỏ qua nó. Tương tự, chọn authenticator X.509 không tự chứng minh toàn bộ chuỗi sender-constrained token đã được triển khai.

Nếu hồ sơ yêu cầu ràng buộc token, trường hợp dùng đúng token nhưng sai chứng thư phải bị từ chối tại nơi nhận. Đây là kiểm chứng khác với việc token endpoint từ chối client thiếu chứng thư.

## 9. Chọn phương thức theo nhu cầu vận hành

| Nhu cầu | Lựa chọn cần xem xét | Điều kiện đi kèm |
|---|---|---|
| Backend thông thường, có kho bí mật tốt | Shared secret theo hồ sơ chấp nhận | Rotation và phân quyền đọc secret rõ |
| Muốn không chia sẻ private key với server | private_key_jwt | Quản lý public key, assertion và cache |
| Tổ chức có PKI/workload identity phù hợp | X.509/mTLS | Trust chain, ánh xạ client, proxy và rotation chứng thư |
| Hồ sơ bắt buộc token ràng buộc chứng thư | mTLS cùng cơ chế certificate-bound token | API phải thực thi ràng buộc |
| SPA/public client | Luồng public client phù hợp | Không nhúng secret/private key tĩnh dùng chung |

Không chọn một phương thức chỉ vì nó ít thao tác trên Admin Console hơn. Cũng không triển khai private key khi đội vận hành chưa biết cách cập nhật khóa hoặc xử lý sự cố hết hạn.

Một secret được quản trị tốt có thể phù hợp với yêu cầu cụ thể. Một private key bị copy vào repository hoặc chứng thư không được rotation vẫn tạo rủi ro nghiêm trọng. Hồ sơ cần bao gồm cả công nghệ lẫn quy trình.

## 10. Cấu hình theo một hợp đồng duy nhất

Một quy trình triển khai nên gồm:

1. Chọn đúng realm và client, xác nhận Client ID và ID nội bộ quản trị.
2. Xác định client có khả năng giữ credential và bật client authentication phù hợp.
3. Chọn authenticator/method thống nhất với thư viện client.
4. Thiết lập secret, public key/JWKS hoặc cấu hình chứng thư theo phương thức.
5. Áp dụng thuật toán và điều kiện assertion/chứng thư theo hồ sơ.
6. Kiểm tra grant được phép, role service account và role scope mappings riêng.
7. Kiểm tra proxy, TLS và audience phát hành.
8. Thực hiện kiểm chứng thành công và bị từ chối bằng request thực tế.

Không lấy một cấu hình của client khác rồi chỉ thay tên. Nó có thể mang theo grant, role, redirect URI hoặc đường khóa rộng hơn nhu cầu.

Với public client, không bật client authentication chỉ để làm mất một cảnh báo nếu không có thành phần thực sự bảo vệ credential. Cần sửa mô hình tích hợp theo đúng loại client.

## 11. Rotation mà không tạo khoảng trống kiểm soát

### Shared secret

Kiểm kê tất cả consumer, xác định hành vi secret cũ khi regenerate và hỗ trợ chồng lấn của cấu hình hiện tại. Không giả định luôn có hai secret hợp lệ.

Cập nhật kho bí mật, các replica và cache; xác nhận credential cũ bị loại bỏ theo kế hoạch. Tránh tự regenerate mỗi lần triển khai hoặc retry mù quáng một thao tác tạo mới credential.

### Private key/JWKS

Một kế hoạch thường cần:

```text
đưa public key mới vào nguồn đã đăng ký
chờ/kiểm tra các verifier có thể nhận khóa mới
chuyển client ký bằng key mới với kid mới
theo dõi xác thực thành công trên toàn cụm
loại bỏ key cũ sau khoảng chuyển tiếp được tính toán
```

Khoảng chuyển tiếp phải xét thời hạn assertion, clock skew, request đang xử lý và cache khóa. Không để khóa cũ tồn tại vô hạn. Khi private key bị lộ, thời hạn chuyển tiếp cần được đánh giá như xử lý sự cố, không tự áp dụng lịch rotation thông thường.

### Chứng thư

Cần phối hợp cấp chứng thư, trust store nếu thay CA, tiêu chí ánh xạ và consumer. Việc chứng thư mới có Subject tương tự không tự chứng minh mọi thành phần sẽ chấp nhận nó; có hệ thống còn pin chứng thư hoặc dùng định danh khác.

Theo dõi hết hạn và thử rotation trước khi đến hạn. Không giải quyết sự cố chứng thư bằng cách tắt xác minh hoặc mở rộng matcher thành mọi chứng thư.

### Credential mới không thu hồi token cũ

Rotation chặn hoặc thay đổi xác thực client cho những request tiếp theo. Nó không tự sửa access token đã ký hoặc đóng mọi phiên riêng tại ứng dụng.

Nếu nghi bị lộ credential, cần xác định token đã được xin trong thời gian ảnh hưởng, scope/role đã cấp, thời hạn còn lại và hành động phát sinh. Kế hoạch thu hồi token/phiên phải theo cơ chế hệ thống hỗ trợ.

## 12. Chống replay và nhất quán trong cụm

Assertion ngắn hạn vẫn có thể bị sử dụng lại nếu bị lấy được và bên nhận không thực thi kiểm soát tương ứng. Đối với hồ sơ yêu cầu chống replay, cần kiểm tra:

- `jti` có được tạo mới cho mỗi lần xác thực không.
- Server có nhận diện assertion đã dùng không.
- Cơ chế lưu và thời gian giữ thông tin có phù hợp thời hạn assertion không.
- Cùng assertion được gửi tới node khác có bị từ chối theo yêu cầu không.
- Clock skew có quá rộng so với hồ sơ không.
- Lỗi hạ tầng kiểm tra replay được xử lý thế nào.

Không mô tả “JWT có chữ ký” là đồng nghĩa với chống replay. Chữ ký chứng minh tính toàn vẹn và nguồn ký theo khóa được tin cậy; chống dùng lại cần điều kiện bổ sung.

Tương tự, trong cụm Keycloak có tính sẵn sàng cao, phải kiểm chứng khóa mới, chính sách và trạng thái liên quan được xử lý nhất quán. Không chỉ thử một request qua một node rồi kết luận rotation hoặc replay protection đã đạt yêu cầu toàn cụm.

## 13. Theo dõi và chẩn đoán mà không làm lộ credential

Log vận hành hữu ích có thể chứa:

- Client ID, realm và phương thức xác thực mong đợi.
- Thời điểm, kết quả và mã lỗi phù hợp.
- Định danh phiên bản credential hoặc `kid` khi hợp lệ để ghi.
- Tham chiếu thay đổi cấu hình hoặc rotation.
- Node xử lý và thông tin tương quan request cần thiết.

Không ghi:

- Shared secret hoặc private key.
- JWT client assertion đầy đủ.
- Access token, refresh token hoặc cookie.
- Toàn bộ form token request và Authorization header.

Assertion có thời hạn ngắn vẫn là một bằng chứng nhạy cảm có thể còn dùng được. Không đưa nó vào ticket chỉ để nhờ người khác đọc claim; có thể ghi các field đã được chọn và loại bỏ giá trị mật theo quy trình.

### Lỗi thường gặp

| Triệu chứng | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| `invalid_client` | Sai realm/client, sai method, secret sai, chữ ký hoặc chứng thư không được chấp nhận |
| Chỉ một số replica lỗi sau rotation | Consumer/cache chưa cập nhật nhất quán |
| Assertion bị từ chối | Audience, thời gian, thuật toán, kid, khóa hoặc replay |
| Chứng thư hợp lệ ở TLS nhưng client vẫn bị từ chối | Ánh xạ danh tính client và policy chưa đúng |
| Client xác thực được nhưng không có quyền API | Grant, role, scope, audience và policy API |
| Token bound vẫn dùng được với chứng thư khác | Kiểm tra phát hành và thực thi ràng buộc tại bên nhận |

Không tăng quyền hoặc bật thêm phương thức dự phòng để chữa lỗi khi chưa xác định nguyên nhân. Một lỗi thư viện gửi sai audience cần được sửa ở hợp đồng assertion, không bằng cách bỏ kiểm tra audience.

## 14. Ma trận kiểm chứng theo hồ sơ

| Trường hợp | Kết quả mong đợi |
|---|---|
| Credential đúng, method đúng, grant được phép | Xác thực client thành công; quyền vẫn theo cấu hình |
| Đúng Client ID nhưng không có bằng chứng cần thiết | Bị từ chối |
| Shared secret đúng nhưng client yêu cầu private_key_jwt | Không được tự hạ cấp ngoài chính sách |
| Assertion có chữ ký đúng nhưng sai audience | Bị từ chối |
| Assertion hết hạn hoặc thời gian ngoài điều kiện | Bị từ chối |
| `kid` không thuộc tập khóa đã tin cậy | Không bỏ qua xác minh hoặc tải nguồn tùy ý |
| Assertion được dùng lại | Kết quả đáp ứng yêu cầu chống replay của hồ sơ |
| Request lặp qua node khác trong cụm | Vẫn đáp ứng kiểm soát đã công bố |
| Chứng thư từ CA tin cậy nhưng không thuộc client đó | Bị từ chối ánh xạ |
| Header chứng thư do bên ngoài tự gửi | Không được coi là bằng chứng mTLS tin cậy |
| Xác thực mTLS nhưng token là bearer | Không tuyên bố token đã bị ràng buộc chứng thư |
| Token bound dùng với sai chứng thư | Bị bên nhận từ chối |
| Rotation hoàn tất | Credential cũ không tiếp tục xác thực ngoài thời gian cho phép |
| Credential bị thu hồi nhưng token cũ còn hạn | Hiệu lực token được xử lý và đánh giá riêng |

Client authentication có chất lượng khi phương thức, credential và điều kiện xác minh khớp với một hồ sơ rõ ràng. Bí mật, private key và chứng thư là các công cụ khác nhau; giá trị bảo vệ đến từ việc đăng ký đúng, xác minh đầy đủ, vận hành vòng đời và giữ ranh giới giữa xác thực client, cấp quyền và sử dụng token.