# API xác minh chữ ký, issuer, audience và thời hạn

## 1. Token hợp lệ phải đúng cả nguồn phát hành lẫn đích sử dụng

Một API nhận được JWT không thể chỉ giải mã payload rồi đọc role. Caller có thể tự tạo một chuỗi có cấu trúc tương tự, dùng token từ realm khác, gửi ID token thay access token hoặc gửi một access token hợp lệ nhưng dành cho API khác.

Với API tích hợp Keycloak, việc xác thực access token cần trả lời tối thiểu bốn câu hỏi:

1. Token có chữ ký hợp lệ bằng khóa được tin cậy không?
2. `iss` có đúng authorization server hoặc realm được chấp nhận không?
3. `aud` có cho phép dùng token tại API này không?
4. Token có nằm trong khoảng thời gian được chấp nhận không?

Bốn nhóm kiểm tra phải đi cùng nhau. Chữ ký đúng không bù cho sai audience; audience đúng trong một token chưa được xác minh cũng không có giá trị bảo mật.

Sau xác thực token, API vẫn phải kiểm tra quyền trên hành động và dữ liệu cụ thể. Một token hợp lệ chưa tự cấp quyền xóa mọi tài nguyên.

## 2. JWT có cấu trúc, nhưng giải mã chưa phải xác minh

JWT ký thường có ba phần, ngăn bằng dấu chấm:

```text
base64url(header).base64url(payload).base64url(signature)
```

Ví dụ header:

```json
{
  "alg": "RS256",
  "kid": "<key-id>",
  "typ": "JWT"
}
```

Ví dụ payload rút gọn:

```json
{
  "iss": "https://sso.example.com/realms/company",
  "sub": "<subject-id>",
  "aud": ["invoice-api"],
  "azp": "portal-web",
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000300,
  "resource_access": {
    "invoice-api": {
      "roles": ["reader"]
    }
  }
}
```

Các mốc thời gian chỉ để minh họa cấu trúc NumericDate, không phải token thực để kiểm thử hiện tại. Token thật phải được xác minh theo thời gian của máy chủ.

Trước khi xác minh, header và payload đều là dữ liệu do bên gửi cung cấp. Việc nhìn thấy `alg`, `iss` hoặc `roles` trong JSON chưa chứng minh chúng đáng tin.

Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành theo mô hình khóa được tin cậy. Nó không mã hóa nội dung JWT. Không đặt dữ liệu mà mọi người giữ token đều không được phép nhìn vào một JWT chỉ vì token có chữ ký.

Nếu token có định dạng khác, như token opaque hoặc token mã hóa trong một thiết kế được hỗ trợ, API phải dùng cách xử lý đã thống nhất. Không cố tách mọi access token thành ba phần rồi bỏ qua kiểm tra khi không đọc được.

## 3. Xác định cấu hình tin cậy trước khi nhận request

API nên có một hợp đồng rõ ràng, ví dụ về mặt ý tưởng:

```yaml
trustedIssuer: https://sso.example.com/realms/company
expectedAudience: invoice-api
allowedAlgorithms:
  - RS256
requireExpiration: true
clockToleranceSeconds: 30
```

Đây là cấu hình minh họa, không phải tên tham số của một thư viện cụ thể. Thuật toán và độ lệch thời gian phải phù hợp với triển khai thực tế. Nếu Keycloak được cấu hình dùng thuật toán khác, cần thống nhất và kiểm chứng thay vì mở mọi thuật toán.

Những dữ liệu không được lấy tùy ý từ request gồm:

- Danh sách issuer được tin cậy.
- URL tải khóa.
- Audience mà API sẽ chấp nhận.
- Danh sách thuật toán cho phép.
- Quy tắc bỏ qua thời hạn hoặc chữ ký.

Trong hệ thống nhiều realm, có thể chọn một cấu hình trong tập đã đăng ký dựa trên ngữ cảnh được kiểm soát. Không dùng `iss` do token khai để tự động tải metadata từ bất kỳ hostname nào trên Internet hoặc mạng nội bộ.

Nếu cùng một API nhận token từ nhiều issuer, cache khóa và ánh xạ danh tính phải giữ ngữ cảnh issuer. `kid` hoặc `sub` giống nhau ở hai realm không tự có cùng ý nghĩa.

## 4. Kiểm tra chữ ký bằng JWKS tin cậy

Keycloak cung cấp metadata OIDC ở đường dẫn realm phù hợp:

```http
GET /realms/company/.well-known/openid-configuration HTTP/1.1
Host: sso.example.com
```

Metadata có `jwks_uri` để tải tập khóa công khai. Trong cấu trúc Keycloak thông thường, endpoint khóa có thể có dạng:

```text
https://sso.example.com/realms/company/protocol/openid-connect/certs
```

Hostname hoặc tiền tố đường dẫn có thể khác theo triển khai. Khám phá phải bắt đầu từ issuer đã tin cậy và metadata phải phù hợp với cấu hình đó.

Quy trình khái quát:

```mermaid
flowchart LR
    T[Access token] --> H[Đọc header như dữ liệu chưa tin cậy]
    H --> K[Chọn khóa từ JWKS của issuer đã tin cậy]
    K --> A[Kiểm tra thuật toán và tính phù hợp của khóa]
    A --> S[Xác minh chữ ký bằng thư viện]
    S --> C[Kiểm tra issuer, audience, thời gian và loại token]
    C --> P[Principal đã xác thực]
```

### `kid` chỉ là gợi ý chọn khóa

`kid` giúp tìm khóa trong tập khóa được tin cậy. Nó không cấp quyền tải một khóa tùy ý, không làm khóa đó đáng tin chỉ vì trùng tên và không được dùng như đường dẫn file.

Không tin một `jku`, `x5u` hoặc địa chỉ khóa khác do token tự khai nếu chúng nằm ngoài hợp đồng tin cậy. Không để thư viện tự mở rộng nguồn khóa mà chưa kiểm soát.

Nếu không xác định được khóa phù hợp theo cấu hình, không bỏ qua chữ ký. Thư viện cần xử lý việc chọn khóa và kiểm tra tương thích giữa thuật toán, loại khóa và mục đích sử dụng khóa.

### Thuật toán phải nằm trong allowlist

Không lấy `alg` của token làm quyết định duy nhất về cách xác minh. API phải giới hạn những thuật toán được chấp nhận và dùng đúng loại khóa.

Không chấp nhận token không ký như một access token hợp lệ trong cấu hình yêu cầu chữ ký. Cũng không chuyển sang dùng khóa hoặc secret khác chỉ để một thuật toán do caller chọn có thể chạy.

Dùng thư viện JWT/OIDC phù hợp, đã xử lý các quy tắc mật mã và lỗi định dạng. Không tự so sánh chuỗi chữ ký hoặc tự ghép lại dữ liệu bằng mã xử lý JSON thông thường.

## 5. Xoay khóa và cache JWKS

Xác minh cục bộ thường cần cache khóa để tránh gọi Keycloak cho mọi request. Cache phải hỗ trợ xoay khóa và có chính sách làm mới rõ ràng.

Một mô hình điển hình:

1. Dùng khóa phù hợp trong cache còn được chấp nhận.
2. Khi gặp `kid` chưa biết, làm mới từ JWKS tin cậy theo giới hạn đã cấu hình.
3. Kiểm tra lại một lần theo cơ chế của thư viện.
4. Nếu vẫn không có khóa phù hợp hoặc xác minh thất bại, từ chối token.

Không tải JWKS không giới hạn cho từng token có `kid` ngẫu nhiên. Cần timeout, giới hạn tần suất hoặc cơ chế chống nhiều request cùng làm mới để tránh tạo tải ngoài ý muốn.

Khi xoay khóa, authorization server có thể cần duy trì khóa công khai cũ đủ lâu để xác minh token chưa hết hạn, theo chính sách triển khai. Kiểm thử cả token được ký trước và sau lần xoay.

Nếu JWKS tạm thời không truy cập được, khóa cache còn hợp lệ có thể tiếp tục được dùng theo chính sách. Không biến lỗi mạng thành chấp nhận token không xác minh được, và cũng không giữ mọi khóa cache vô thời hạn mà không có quy trình quản lý.

Khóa cũ bị loại bỏ khẩn cấp có thể làm token còn hạn không xác minh được; đây là khác biệt giữa vận hành xoay khóa thông thường với ứng phó khi khóa bị nghi ngờ lộ. API cần hành vi đã được kiểm chứng cho cả hai tình huống.

## 6. `iss`: realm nào đã phát hành token?

Issuer của một realm có thể có dạng:

```text
https://sso.example.com/realms/company
```

API phải kiểm tra issuer đúng theo cấu hình và quy tắc của thư viện. Không dùng phép kiểm tra chứa chuỗi như:

```text
iss contains "example.com"
```

Một hostname có chứa chuỗi đó hoặc một realm khác trên cùng máy chủ không tự trở thành nguồn phát hành được tin cậy.

Sai issuer có thể xuất hiện khi:

- Dùng token của môi trường phát triển gọi API sản xuất.
- Dùng realm khác trên cùng Keycloak.
- Cấu hình URL công khai không nhất quán sau reverse proxy.
- Nhầm URL nội bộ của node với issuer mà token thật sự sử dụng.

Không tắt issuer validation để sửa một cấu hình hostname chưa đúng. Cần thống nhất issuer được công bố, metadata và cấu hình các thành phần nhận token.

Với nhiều issuer hợp lệ, mỗi issuer phải có cấu hình khóa và quy tắc ánh xạ được kiểm soát. Không chỉ kiểm tra chữ ký bằng một kho khóa chung rồi bỏ qua nguồn phát hành.

## 7. `aud`: API nào được dùng token này?

Audience xác định đích mà token được phát hành để sử dụng. Một token hợp lệ cho `profile-api` không tự có giá trị tại `invoice-api`, dù cùng issuer và cùng người dùng.

`aud` có thể là một chuỗi hoặc một danh sách theo hợp đồng token. API cần kiểm tra có đúng audience được chấp nhận, bằng phép so khớp chính xác phù hợp với thư viện.

```text
API mong đợi: invoice-api

Token aud = [invoice-api]               -> đáp ứng kiểm tra audience
Token aud = [profile-api, invoice-api]  -> có thể đáp ứng theo hợp đồng
Token aud = [profile-api]               -> không đáp ứng
Token không có aud cần thiết           -> không đáp ứng
```

Không kiểm tra tiền tố hoặc chuỗi con. `invoice-api-admin` không tự bằng `invoice-api`.

### `azp` không thay `aud`

Một token có thể có:

```json
{
  "azp": "portal-web",
  "aud": ["invoice-api"]
}
```

`azp` giúp nhận diện authorized party trong định dạng token này; nó không có cùng vai trò với đích nhận của token. API không nên dùng điều kiện `azp=portal-web` để bỏ qua việc thiếu audience của chính nó.

Nếu chính sách còn giới hạn những client nào được phép gọi, đó là một kiểm tra bổ sung theo hợp đồng đã thống nhất. Nó không thay thế audience validation.

### Cấu hình audience tại Keycloak

Không giả định client ID đã xin token luôn tự xuất hiện dưới dạng audience của API mong muốn. Audience phụ thuộc mapper, client scope, role và cấu hình liên quan.

Có thể cần cấu hình audience mapper hoặc cơ chế tương ứng để token có đích nhận `invoice-api`. Nếu dùng client scope tùy chọn, phải kiểm tra luồng yêu cầu scope và token thực tế.

Không giải quyết lỗi thiếu audience bằng cách để API chấp nhận mọi token trong realm. Cũng không thêm hàng loạt audience không cần thiết chỉ để mọi tích hợp đều gọi được mọi API.

## 8. `exp`, `nbf`, `iat` và đồng hồ máy chủ

Các claim thời gian JWT thường dùng NumericDate: số giây kể từ Unix epoch theo UTC.

| Claim | Ý nghĩa | Điều API cần làm |
| --- | --- | --- |
| `exp` | Thời điểm token hết hạn | Từ chối khi vượt giới hạn được chấp nhận; hợp đồng access token nên yêu cầu claim này |
| `nbf` | Thời điểm token bắt đầu được dùng | Nếu có, chưa được chấp nhận trước thời điểm này ngoài dung sai đã chọn |
| `iat` | Thời điểm token được phát hành | Kiểm tra theo profile hoặc chính sách; không tự thay cho `exp` |

JWT nói chung không bắt buộc mọi claim trong mọi trường hợp. API phải đặt rõ yêu cầu của profile token nó chấp nhận, ví dụ yêu cầu `exp` và từ chối token thiếu nó.

Không lấy `iat + một khoảng tự đoán` để thay thế một `exp` bị thiếu mà hợp đồng không cho phép. Nếu có giới hạn tuổi token riêng, đó là chính sách bổ sung cần được cấu hình rõ.

### Clock tolerance phải nhỏ và có lý do

Hai máy chủ có thể lệch đồng hồ. Một dung sai nhỏ giúp tránh lỗi biên không cần thiết, nhưng cũng làm rộng khoảng chấp nhận token.

Về mặt khái niệm, với dung sai `L`:

```text
Token chưa quá hạn nếu thời điểm hiện tại vẫn trước exp + L
Token không quá sớm nếu thời điểm hiện tại + L đạt nbf
```

Thư viện có thể quy định cách xử lý biên cụ thể; cần dùng nhất quán và kiểm thử. Ví dụ dung sai 30 giây không phải yêu cầu bắt buộc hay giá trị phù hợp với mọi hệ thống.

Không đặt dung sai hàng giờ để che lỗi NTP hoặc nhầm mili giây với giây. Đồng bộ thời gian trên các node API, Keycloak và hạ tầng liên quan.

Không dùng giờ do trình duyệt hoặc thiết bị caller báo để quyết định token có hết hạn hay không. Cũng không so sánh chuỗi giờ địa phương theo múi giờ của giao diện.

`iat` không chứng minh người dùng vừa nhập mật khẩu. Nếu nghiệp vụ yêu cầu xác thực mới, cần cơ chế OIDC và dữ liệu phù hợp như ngữ cảnh hoặc thời điểm xác thực đã được xác minh theo thiết kế.

## 9. Ngăn dùng nhầm loại token

Cùng một issuer có thể phát hành nhiều loại token với mục đích khác nhau. API cần chấp nhận đúng access token theo profile tích hợp.

| Bằng chứng | Mục đích chính | Có dùng thay access token API không? |
| --- | --- | --- |
| Authorization code | Đổi lấy token trong giao dịch đăng nhập | Không |
| ID token | Truyền kết quả xác thực cho OIDC client | Không |
| Refresh token | Xin access token mới theo quyền được cấp | Không |
| Access token phù hợp | Truy cập resource server | Có, sau khi xác minh và kiểm tra quyền |
| Logout token | Thông điệp logout theo giao thức | Không |

Header `typ=JWT` chỉ mô tả dạng token, không tự chứng minh đây là access token dành cho API. Những giá trị type hoặc claim phân loại có thể phụ thuộc phiên bản và cấu hình; không yêu cầu một giá trị cụ thể mà chưa đối chiếu token profile.

Cách phòng vệ gồm tách rõ luồng, kiểm tra issuer, audience, loại token theo thư viện và profile, đồng thời kiểm tra các claim bắt buộc. Không chấp nhận một token chỉ vì chữ ký đúng và có `sub`.

Nếu một ứng dụng vừa là OIDC client vừa cung cấp API, vẫn phải tách xử lý ID token của callback khỏi xác thực access token của endpoint nghiệp vụ.

## 10. Mẫu quy trình xác thực tại API

Mã giả sau thể hiện trách nhiệm, không phải API của một thư viện cụ thể:

```text
function authenticateRequest(request):
    bearer = readSingleBearerToken(request)
    require bearer is present and within accepted size limits

    config = selectTrustedApiConfiguration(request.route)

    verified = trustedTokenLibrary.validateAccessToken(
        token = bearer,
        issuer = config.issuer,
        audience = config.apiAudience,
        allowedAlgorithms = config.allowedAlgorithms,
        keySource = config.trustedJwksSource,
        requireExpiration = true,
        clockTolerance = config.clockTolerance,
        tokenProfile = config.acceptedAccessTokenProfile
    )

    require verified subject and required claim structures are valid

    return Identity(
        issuer = verified.issuer,
        subject = verified.subject,
        claims = verified.claims
    )
```

Sau bước này, endpoint tiếp tục phân quyền:

```text
identity = authenticateRequest(request)
resource = resolveResourceWithinAuthorizedTenant(identity, request.resourceId)
require identity is allowed to perform required action on resource
perform operation
```

Không xây principal từ claim chưa xác minh rồi chỉ đặt một cờ “sẽ kiểm tra chữ ký sau”. Không để một nhánh xử lý exception trả lại token đã giải mã như danh tính hợp lệ.

Thư viện và middleware cần được cấu hình để thực hiện đủ các kiểm tra, thay vì giả định một lệnh tên `verify` luôn tự bật issuer và audience validation theo ý muốn.

## 11. Xác thực token không phải đánh giá quyền mới nhất

Xác minh JWT cục bộ trả lời rằng token hợp lệ theo chữ ký, claim và thời hạn được kiểm tra. Nó không tự hỏi Keycloak ở mỗi request rằng người dùng vừa bị khóa, role vừa bị xóa hay phiên vừa bị logout hay chưa.

Ví dụ:

```text
10:00 -> Access token được cấp, exp ở 10:05
10:01 -> Quản trị viên thay đổi quyền người dùng
10:02 -> API nhận lại token đã cấp lúc 10:00
```

Nếu API chỉ xác minh token cục bộ, các claim có thể vẫn phản ánh thời điểm 10:00. Hiệu lực thực tế phụ thuộc cơ chế thu hồi, not-before, kiểm tra bổ sung và thiết kế của bên nhận token.

Cần xác định mức trễ chấp nhận được và biện pháp phù hợp, chẳng hạn thời hạn token, đánh giá quyền trực tuyến, introspection hoặc kiểm tra trạng thái nghiệp vụ. Không mô tả introspection như một bảo đảm tự động rằng mọi policy nghiệp vụ được đánh giá lại.

Đồng thời, token bearer hợp lệ có thể bị sử dụng bởi người đã lấy được token. Chữ ký không chứng minh người đang gửi request là người duy nhất từng sở hữu token. Bảo vệ kênh HTTPS, lưu trữ và logging vẫn cần thiết.

## 12. Introspection và những token không xác minh JWT cục bộ

Nếu hợp đồng dùng introspection, API gọi endpoint tin cậy của authorization server bằng cơ chế xác thực được cấu hình. Không nhận một JSON `active=true` do caller gửi rồi coi đó là phản hồi của Keycloak.

Cần kiểm tra trạng thái token và các thông tin cần thiết theo hợp đồng, gồm đích sử dụng, thời hạn, chủ thể và quyền liên quan. `active=true` không tự cấp mọi scope, role hoặc quyền trên mọi resource.

Nếu endpoint hoặc profile không cung cấp thông tin cần thiết cho một quyết định, phải giải quyết trong thiết kế tích hợp; không tự bỏ yêu cầu audience hoặc ranh giới tài nguyên.

Không dùng introspection làm nhánh dự phòng tùy tiện để một JWT đã sai chữ ký vẫn được chấp nhận bằng quy tắc dễ dãi hơn. Mỗi loại token và cách xác thực phải có hợp đồng rõ ràng.

Lỗi mạng khi cần một kết quả mới không được tự chuyển thành cho phép. Nếu có cache kết quả introspection, thời hạn và điều kiện sử dụng cache phải phù hợp với yêu cầu thu hồi.

## 13. Phản hồi lỗi và thông tin quan sát

Các lỗi thiếu hoặc không hợp lệ về thông tin xác thực thường dẫn tới `401`; một danh tính hợp lệ nhưng không đủ quyền thường dẫn tới `403`, theo hợp đồng API và cơ chế xác thực đang dùng.

Không trả chi tiết khóa, token hoặc toàn bộ claim trong phản hồi lỗi. Có thể ghi lý do nội bộ như:

```text
signature_validation_failed
issuer_not_allowed
audience_not_accepted
token_expired
token_not_yet_valid
required_claim_missing
```

Log nên có mã liên kết request và thông tin chẩn đoán tối thiểu đã được giới hạn. Không ghi raw token, Authorization header hoặc dữ liệu người dùng không cần thiết.

Các giá trị lấy từ token chưa xác minh vẫn là dữ liệu không tin cậy, kể cả khi dùng để ghi log. Tránh biến chúng thành danh tính đã xác thực trong báo cáo hoặc cho phép chèn nội dung tùy ý vào log.

Không nhận token trong query string để tiện gọi API nếu hợp đồng không thiết kế cách đó. URL dễ xuất hiện trong lịch sử, access log và công cụ theo dõi. Dùng cơ chế truyền bearer token phù hợp qua HTTPS.

## 14. Ma trận kiểm thử xác thực access token

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Token hợp lệ đúng issuer, audience và thời gian | Vượt qua xác thực, tiếp tục phân quyền |
| Sửa một claim nhưng giữ chữ ký cũ | Bị từ chối |
| Token không ký hoặc thuật toán ngoài allowlist | Bị từ chối |
| Khóa của issuer khác nhưng có `kid` trùng | Không được tin chỉ vì trùng `kid` |
| `kid` chưa biết, JWKS làm mới vẫn không có khóa | Bị từ chối |
| Khóa xoay thông thường | Token trước và sau xoay được xử lý đúng chính sách |
| Token của realm hoặc môi trường khác | Bị từ chối nếu ngoài cấu hình tin cậy |
| Token đúng chữ ký nhưng audience chỉ có API khác | Bị từ chối |
| `azp` đúng nhưng thiếu audience API | Bị từ chối |
| Audience dạng danh sách chứa đúng API | Được xử lý theo hợp đồng đã chọn |
| Token hết hạn, trước `nbf` hoặc thiếu `exp` bắt buộc | Bị từ chối theo quy tắc thời gian |
| Đồng hồ lệch quanh biên dung sai | Kết quả đúng và nhất quán giữa các node |
| ID token, refresh token hoặc logout token gửi vào API | Không được chấp nhận như access token |
| JWT lỗi định dạng hoặc kích thước vượt giới hạn | Bị từ chối có kiểm soát |
| JWKS hoặc introspection không sẵn sàng | Không bỏ kiểm tra; cache chỉ được dùng theo chính sách |
| Token xác thực hợp lệ nhưng thiếu quyền nghiệp vụ | Không được thực hiện hành động ngoài quyền |

Dùng token và khóa kiểm thử phù hợp cho các ca mật mã, cùng issuer thử nghiệm đã kiểm soát. Không sửa một token rồi đổi cấu hình sản xuất để nó được chấp nhận.

Khi thay mapper, client scope, audience, thuật toán ký, hostname hoặc cấu hình proxy của Keycloak, chạy lại các ca liên quan. Những thay đổi này có thể ảnh hưởng trực tiếp tới hợp đồng giữa bên phát hành và API.

Một API xác thực đúng không chỉ chứng minh token có chữ ký. Nó chứng minh token đến từ nguồn được tin cậy, được phát hành để sử dụng tại chính API đó, còn trong khoảng thời gian cho phép và thuộc đúng loại bằng chứng mà endpoint chấp nhận. Chỉ sau bước đó, claim mới trở thành đầu vào đáng tin cho phân quyền.