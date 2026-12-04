# Thử Device Authorization cho ứng dụng dòng lệnh

## 1. Mục tiêu và bối cảnh

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này thực hành **Device Authorization Grant** theo RFC 8628 cho một ứng dụng dòng lệnh (CLI). CLI khởi tạo yêu cầu tại authorization server, hiển thị một mã ngắn để người dùng nhập trên browser hoặc thiết bị khác, sau đó polling token endpoint theo chu kỳ được server cho phép. Người dùng hoàn tất đăng nhập và chấp thuận quyền trên browser; CLI nhận token khi authorization server xác nhận giao dịch.

Flow này phù hợp khi thiết bị hoặc môi trường CLI khó nhập thông tin đăng nhập hoặc khó mở giao diện xác thực đầy đủ. CLI có thể mở browser hệ thống nếu có, nhưng người dùng vẫn có thể dùng một thiết bị khác để truy cập verification URI và nhập user code.

Sau bài học, người học có thể:

- Giải thích vai trò của device_code, user_code, verification_uri và verification_uri_complete.
- Tìm endpoint Device Authorization từ metadata đáng tin cậy của authorization server.
- Gửi Device Authorization Request và đọc response.
- Hiển thị mã người dùng an toàn, hướng dẫn mở browser và chờ xác thực.
- Poll token endpoint bằng đúng Device Authorization Grant URN.
- Xử lý authorization_pending, slow_down, access_denied và expired_token.
- Tuân thủ polling interval và dừng đúng lúc.
- Bảo vệ CLI trước phishing, brute force, rò rỉ device code và polling abuse.
- Kiểm thử thành công, từ chối, hết hạn, lỗi mạng và các tình huống đồng thời.

Phạm vi là giao thức OAuth/OIDC tổng quát, không phụ thuộc ngôn ngữ hoặc framework. Ví dụ dùng HTTP và pseudocode để có thể áp dụng cho CLI viết bằng bất kỳ công nghệ nào. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Device Authorization Grant giải quyết vấn đề gì?

Một CLI hoặc thiết bị nhập liệu hạn chế thường không nên yêu cầu người dùng nhập mật khẩu tài khoản trực tiếp vào terminal. Làm như vậy khiến ứng dụng phải xử lý thông tin xác thực của người dùng, khó hỗ trợ MFA/passkey và dễ tạo giao diện giả mạo.

Device Authorization Grant tách hai vai trò:

- **Thiết bị/CLI:** yêu cầu authorization, hiển thị mã, polling token endpoint.
- **Browser hoặc thiết bị có giao diện:** người dùng đăng nhập tại authorization server, nhập mã và xem thông tin client/quyền trước khi chấp thuận.

CLI không nhận mật khẩu người dùng. Authorization server ràng buộc thao tác chấp thuận trên browser với giao dịch đã được CLI khởi tạo.

Ví dụ: một công cụ triển khai chạy trong terminal cần truy cập tài nguyên cloud của người dùng. CLI hiển thị địa chỉ xác minh và mã ngắn. Người dùng mở browser đã đăng nhập tài khoản cloud, xác nhận đúng ứng dụng và quyền được yêu cầu. CLI nhận token sau khi authorization server hoàn tất.

Device Authorization Grant không phải cách thay thế mặc định cho Authorization Code Flow. Nếu ứng dụng có thể sử dụng browser-based Authorization Code Flow với external user-agent và PKCE một cách phù hợp, hãy cân nhắc flow đó. Device flow dành cho trường hợp thiết bị hoặc trải nghiệm nhập liệu có giới hạn.

## 3. Các thành phần và thuật ngữ

| Thành phần | Vai trò |
|---|---|
| Device/client | CLI hoặc thiết bị khởi tạo authorization request |
| Authorization Server (AS) | Sinh mã, xác thực người dùng, xử lý consent và cấp token |
| Verification URI | Địa chỉ HTTPS để người dùng mở browser và nhập mã |
| User code | Mã ngắn, dễ nhập, liên kết giao dịch của thiết bị với thao tác trên browser |
| Device code | Credential dài và khó đoán hơn, dùng để polling token endpoint |
| Token endpoint | Nhận Device Authorization Grant request và trả token khi được chấp thuận |
| Resource Server | API nhận access token và kiểm tra quyền |

Hai mã có mục đích khác nhau:

- user_code được hiển thị cho người dùng và nhập trên verification page. Nó không phải access token.
- device_code được CLI giữ kín và gửi tới token endpoint. Không hiển thị, ghi log hoặc chia sẻ mã này.

Không hoán đổi hai giá trị. Nếu CLI gửi user code tới token endpoint hoặc hiển thị device code trong terminal, thiết kế đã sai.

## 4. Sơ đồ tổng thể

    CLI / Device                 Authorization Server
         |                                |
         | 1. Device Authorization Request
         |-------------------------------->
         |                                |
         | 2. device_code, user_code,     |
         |    verification_uri, expiry   |
         |<--------------------------------
         |
         | 3. Hiển thị URI + user_code
         |    (có thể mở browser)
         v
       User ----------------------> Browser
                                      |
                                      | 4. Mở verification_uri,
                                      |    nhập user_code
                                      v
                              Authorization Server
                                      |
                                      | 5. Login, consent,
                                      |    approve/deny
                                      |
         CLI                              |
          |                               |
          | 6. Poll token endpoint        |
          |    bằng device_code           |
          |------------------------------>|
          |                               |
          | 7. authorization_pending       |
          |<------------------------------|
          |                               |
          | ... polling đúng interval ... |
          |                               |
          | 8. access_token (+ refresh)   |
          |<------------------------------|
          |
          | 9. Gọi Resource Server bằng access token
          v
     Resource Server

CLI không cần biết mật khẩu, OTP hoặc passkey của người dùng. Browser giao tiếp trực tiếp với authorization server.

## 5. Điều kiện trước khi thực hành

Chuẩn bị một authorization server thử nghiệm có hỗ trợ Device Authorization Grant và một client registration dành cho CLI.

Thông tin cần có:

- Issuer đã được xác minh và cấu hình tin cậy.
- Device Authorization endpoint.
- Token endpoint.
- Client ID.
- Scope được phép yêu cầu.
- Client authentication method nếu client là confidential.
- Resource/audience nếu authorization server yêu cầu.
- Redirect/verification URI theo cấu hình của provider.

Với CLI phân phối cho người dùng cuối, client thường là **public client** vì không thể giữ bí mật một client secret dùng chung trong binary. Không nhúng client secret vào file thực thi, package, image hoặc script cài đặt.

Nếu CLI chạy trong môi trường server được kiểm soát và có khả năng giữ credential an toàn, authorization server có thể đăng ký nó như confidential client với phương thức xác thực phù hợp. Hãy tuân theo registration thực tế, không tự giả định loại client.

### 5.1. Discovery và endpoint

Nếu authorization server công bố metadata OAuth Authorization Server hoặc OpenID Provider Configuration, kiểm tra trường device_authorization_endpoint và token_endpoint.

Trước khi sử dụng:

1. Lấy metadata từ issuer đã cấu hình sẵn và được tin cậy.
2. Xác minh issuer trong metadata khớp issuer mong đợi.
3. Kiểm tra endpoint dùng HTTPS.
4. Kiểm tra metadata được lấy qua kết nối xác thực và không bị thay thế.
5. Không lấy issuer hoặc endpoint từ nội dung do người dùng nhập trong quá trình xác minh.

Không suy ra endpoint bằng cách nối chuỗi URL hoặc hard-code một path chung cho mọi nhà cung cấp.

## 6. Bước 1 — Gửi Device Authorization Request

CLI gửi HTTP POST tới device_authorization_endpoint. Request thường có client_id và scope cần thiết. Nếu authorization server yêu cầu resource hoặc tham số mở rộng, client gửi theo tài liệu và policy của provider.

Ví dụ:

    POST /oauth2/device_authorization HTTP/1.1
    Host: as.example.test
    Content-Type: application/x-www-form-urlencoded

    client_id=cli-example
    &scope=openid%20profile%20projects.read

Đây là request minh họa. Endpoint, tham số resource, client authentication và scope cụ thể phụ thuộc authorization server.

### 6.1. Nguyên tắc chọn scope

Chỉ yêu cầu quyền cần cho thao tác mà người dùng đang thực hiện:

- openid nếu CLI cần xác thực người dùng theo OIDC.
- profile nếu cần claims hồ sơ được provider hỗ trợ.
- projects.read nếu CLI cần đọc project.
- Không yêu cầu quyền ghi hoặc quản trị nếu thao tác hiện tại chỉ cần đọc.
- Không yêu cầu offline_access nếu CLI không cần tiếp tục truy cập khi người dùng không hiện diện và provider có thể cấp refresh token theo scope này.

Device flow không tự tạo ra quyền. Người dùng và policy của authorization server vẫn quyết định scope thực tế được cấp.

### 6.2. Client authentication

Public client gửi client ID theo yêu cầu của giao thức và không dùng client secret nhúng trong CLI. Confidential client xác thực theo phương thức đã đăng ký tại endpoint.

Không thử lần lượt nhiều client secret hoặc authentication method khi request thất bại. Kiểm tra cấu hình client và metadata đã được cấp.

## 7. Bước 2 — Đọc Device Authorization Response

Response thành công thường là JSON có các trường:

| Trường | Ý nghĩa |
|---|---|
| device_code | Mã bí mật, khó đoán, dùng ở token request |
| user_code | Mã ngắn để người dùng nhập trên verification page |
| verification_uri | URI người dùng cần mở |
| verification_uri_complete | URI tùy chọn đã chứa thông tin mã xác minh để giảm thao tác nhập |
| expires_in | Thời gian hiệu lực của giao dịch, tính bằng giây |
| interval | Khoảng thời gian tối thiểu giữa các lần polling, tính bằng giây |

Ví dụ response minh họa:

    {
      "device_code": "DEVICE_CODE_SECRET_VALUE",
      "user_code": "ABCD-EFGH",
      "verification_uri": "https://login.example.test/device",
      "verification_uri_complete": "https://login.example.test/device?user_code=ABCD-EFGH",
      "expires_in": 600,
      "interval": 5
    }

Không dùng các giá trị minh họa này làm credential thật. Trong thực tế, client phải đọc JSON từ response, kiểm tra kiểu dữ liệu và xử lý lỗi trước khi tiếp tục.

### 7.1. Xử lý interval

Nếu response có interval, CLI phải chờ ít nhất khoảng thời gian đó trước mỗi lần polling theo quy tắc của RFC 8628. Nếu server không trả interval, client dùng mặc định 5 giây.

Không polling ngay lập tức liên tục để “xem người dùng đã xong chưa”. Polling quá nhanh gây tải cho authorization server và có thể khiến server trả slow_down.

### 7.2. Tính thời hạn

Tính thời điểm hết hạn dựa trên thời gian nhận response cộng expires_in. Dùng monotonic clock cho bộ đếm thời gian trong process nếu nền tảng hỗ trợ, tránh đồng hồ hệ thống bị chỉnh lùi/lên làm giao dịch kéo dài ngoài dự kiến.

Nếu hết hạn, CLI phải dừng polling và yêu cầu người dùng bắt đầu một giao dịch mới. Không tái sử dụng device code cũ.

## 8. Bước 3 — Hiển thị hướng dẫn cho người dùng

CLI cần hiển thị tối thiểu:

    Mở trình duyệt tại:
      https://login.example.test/device

    Nhập mã:
      ABCD-EFGH

    Đang chờ bạn xác nhận...

Thông tin cần dễ đọc, dễ sao chép nhưng không để mã bị gửi vào log hoặc telemetry. Nếu có thể, CLI có thể mở browser mặc định và đưa người dùng tới verification URI.

### 8.1. verification_uri_complete

Nếu server trả verification_uri_complete, client có thể cung cấp nút mở browser hoặc QR code chứa URI hoàn chỉnh. Điều này giảm lỗi nhập user code, nhưng URI có thể chứa mã xác minh nhạy cảm.

Khi hiển thị QR hoặc mở URI hoàn chỉnh:

- Chỉ dùng URI HTTPS đúng từ authorization server tin cậy.
- Không gửi URI có user code tới analytics, telemetry hoặc URL shortener.
- Không ghi toàn bộ URI vào log.
- Vẫn hiển thị tên miền rõ ràng để người dùng nhận biết nơi đăng nhập.
- Không tự thay domain hoặc ghép thêm query parameter không được server cung cấp.

Nếu không có verification_uri_complete, hiển thị verification_uri và user_code riêng.

### 8.2. Không hiển thị device_code

device_code là giá trị dành cho client và token endpoint. Nếu người dùng, log hoặc process khác lấy được nó, họ có thể thử hoàn tất giao dịch thay cho CLI.

Giữ device code trong bộ nhớ hoặc kho tạm bảo vệ cần thiết. Xóa nó sau khi hoàn tất, từ chối, hết hạn hoặc hủy giao dịch.

## 9. Bước 4 — Người dùng xác minh và chấp thuận trên browser

Người dùng mở verification URI trên browser hoặc thiết bị có khả năng đăng nhập an toàn, nhập user code nếu được yêu cầu, rồi thực hiện các bước tại authorization server:

1. Xác minh domain và kết nối HTTPS.
2. Đăng nhập bằng phương thức mà authorization server hỗ trợ.
3. Hoàn thành MFA/passkey hoặc step-up nếu policy yêu cầu.
4. Kiểm tra tên ứng dụng/client đang xin quyền.
5. Đọc scope và mô tả quyền.
6. Chấp thuận hoặc từ chối.

Authorization server liên kết user code với device authorization transaction. Khi người dùng chấp thuận, server đánh dấu giao dịch đã được phê duyệt để CLI có thể nhận token ở lần polling tiếp theo.

Người dùng không nên nhập mật khẩu vào terminal hoặc gửi mã OTP/passkey cho CLI. Nếu một CLI yêu cầu các thông tin này, dừng thao tác và xác minh lại ứng dụng.

## 10. Bước 5 — Poll Token Endpoint

CLI gửi request tới token endpoint với grant type Device Authorization Grant:

urn:ietf:params:oauth:grant-type:device_code

Ví dụ:

    POST /oauth2/token HTTP/1.1
    Host: as.example.test
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code
    &device_code=DEVICE_CODE_SECRET_VALUE
    &client_id=cli-example

Đây là token request. Không gửi user_code ở đây. Với public client, gửi client ID theo yêu cầu của RFC/provider. Confidential client xác thực theo phương thức đã đăng ký.

CLI bắt đầu polling sau khoảng interval đã nhận (hoặc 5 giây nếu response không có interval). Mỗi lần polling phải tuân thủ interval hiện tại và deadline expires_in.

### 10.1. Polling loop

Pseudocode:

    response = request_device_authorization()
    device_code = response.device_code
    user_code = response.user_code
    interval = response.interval ?? 5 seconds
    deadline = monotonic_now() + response.expires_in

    display(response.verification_uri, user_code)
    optionally_open_browser(response.verification_uri_complete)

    while monotonic_now() < deadline:
        wait(interval)

        result = poll_token_endpoint(device_code)

        if result is success:
            store_tokens_securely(result)
            erase(device_code)
            break

        if result.error == "authorization_pending":
            continue

        if result.error == "slow_down":
            interval = interval + 5 seconds
            continue

        if result.error == "access_denied":
            stop_and_report_denied()
            erase(device_code)
            break

        if result.error == "expired_token":
            stop_and_request_new_device_flow()
            erase(device_code)
            break

        handle_other_error_with_bounded_retry()

Không dùng vòng lặp polling không có giới hạn. Không chạy nhiều polling loop cho cùng một device code.

## 11. Xử lý các polling error bắt buộc

Device Authorization Grant định nghĩa các lỗi đặc thù mà client phải hiểu:

| Error | Ý nghĩa | Hành vi của CLI |
|---|---|---|
| authorization_pending | Người dùng chưa hoàn tất authorization | Chờ interval rồi polling lại |
| slow_down | Client polling quá nhanh hoặc cần giảm tần suất | Tăng interval thêm ít nhất 5 giây cho các lần tiếp theo |
| access_denied | Người dùng hoặc authorization server từ chối | Dừng ngay, xóa device code và báo bị từ chối |
| expired_token | Device code đã hết hạn | Dừng, xóa device code và bắt đầu flow mới nếu người dùng yêu cầu |

### 11.1. authorization_pending

Đây là trạng thái chờ bình thường, không phải lỗi nghiêm trọng. Người dùng có thể đang nhập mã, đăng nhập, hoàn tất MFA hoặc xem consent.

CLI không nên hiển thị cảnh báo lỗi mỗi lần nhận authorization_pending. Có thể hiển thị trạng thái “Đang chờ xác nhận” và cập nhật thời gian còn lại.

### 11.2. slow_down

Khi nhận slow_down, tăng interval hiện tại thêm ít nhất 5 giây và áp dụng khoảng mới cho mọi lần polling tiếp theo trong giao dịch đó.

Ví dụ interval ban đầu là 5 giây. Sau slow_down, interval trở thành ít nhất 10 giây; nếu nhận slow_down lần nữa, tăng tiếp ít nhất 5 giây.

Không giảm interval trở lại giá trị ban đầu trong cùng giao dịch. Không tạo polling request song song để bù thời gian chờ.

### 11.3. access_denied

Dừng polling. Không hỏi người dùng nhập lại user code cũ, không tự động khởi tạo một giao dịch mới liên tục và không diễn giải việc từ chối như lỗi mạng.

Nếu người dùng muốn thử lại, bắt đầu một Device Authorization Request mới và hiển thị mã mới.

### 11.4. expired_token

Giao dịch đã hết thời hạn. Dừng polling ngay cả khi CLI vẫn còn process hoạt động. Xóa device code và user code khỏi state tạm; nếu người dùng vẫn muốn tiếp tục, khởi tạo giao dịch mới.

### 11.5. Lỗi OAuth khác và lỗi mạng

Các lỗi như invalid_client, unauthorized_client, unsupported_grant_type, invalid_scope hoặc invalid_request thường chỉ ra cấu hình hoặc request không hợp lệ. Không xử lý chúng như authorization_pending.

Với timeout, mất kết nối hoặc 5xx, áp dụng retry có giới hạn và backoff cho lỗi tạm thời. Vẫn phải tôn trọng polling interval, deadline và không tạo nhiều request đồng thời. Nếu không biết server đã xử lý request hay chưa, không được tăng tần suất polling để bù.

## 12. Bước 6 — Xử lý Token Response

Khi người dùng chấp thuận và authorization server hoàn tất giao dịch, token endpoint trả token response theo OAuth.

Có thể gồm:

- access_token: dùng gọi resource server.
- token_type: thường là Bearer nếu provider cấp loại token này.
- expires_in: thời gian sống của access token.
- refresh_token: tùy client, scope và policy.
- scope: scope thực tế được cấp nếu được trả.
- id_token: có thể xuất hiện khi client thực hiện OIDC request với openid và flow/provider hỗ trợ.

Không giả định mọi response đều có refresh token hoặc ID token. Kiểm tra response theo profile và policy thực tế.

### 12.1. Lưu token an toàn

CLI nên:

- Chỉ lưu token nếu chức năng cần sử dụng sau khi process kết thúc.
- Ưu tiên secure storage của hệ điều hành hoặc secret store phù hợp.
- Hạn chế quyền đọc file credential nếu buộc phải lưu file.
- Mã hóa dữ liệu lưu trữ bằng khóa được bảo vệ phù hợp.
- Không lưu token trong source code, shell history, command-line argument, environment dump hoặc log.
- Xóa credential khi logout hoặc khi người dùng ngắt kết nối.

Nếu CLI chỉ thực hiện một tác vụ ngắn, giữ access token trong memory và kết thúc process sau khi hoàn tất có thể giảm lượng credential lưu lâu dài.

### 12.2. Phân biệt access token và ID token

Access token dành cho resource server và được gửi trong Authorization header theo token type.

ID token là assertion xác thực OIDC dành cho client. Nếu CLI dùng OIDC để đăng nhập người dùng, phải xác minh ID token theo issuer, audience, chữ ký, thời gian và nonce khi flow/profile yêu cầu. Không gửi ID token tới API như access token.

## 13. Gọi Resource Server sau khi nhận token

Ví dụ request:

    GET /api/projects HTTP/1.1
    Host: api.example.test
    Authorization: Bearer ACCESS_TOKEN

Resource server cần xác minh token theo loại token và profile được sử dụng:

- Chữ ký/issuer/audience/thời hạn nếu là JWT access token.
- Introspection hoặc cơ chế xác minh trạng thái nếu là opaque token.
- Scope hoặc quyền tương ứng với thao tác.
- Quyền nghiệp vụ của subject đối với resource cụ thể.

Không giả định user code đã được nhập có nghĩa CLI được toàn quyền truy cập. Quyền cuối cùng phụ thuộc token thực tế được cấp và authorization policy của API.

## 14. Bảo vệ chống phishing và nhầm ứng dụng

Device flow có rủi ro phishing đặc thù: attacker có thể thuyết phục người dùng nhập user code do attacker tạo vào trang xác minh thật. Khi người dùng chấp thuận, attacker có thể hoàn tất giao dịch của mình.

Biện pháp:

- CLI hiển thị domain chính xác của verification URI.
- Browser chỉ đăng nhập trên domain authorization server đã tin cậy.
- Trang xác minh hiển thị tên client/publisher và quyền được yêu cầu.
- Người dùng kiểm tra ứng dụng có đúng là CLI họ vừa khởi chạy không.
- Không yêu cầu người dùng đọc mã cho người hỗ trợ qua chat/điện thoại.
- Không yêu cầu nhập mã vào website không thuộc authorization server.
- Có cảnh báo không chấp thuận yêu cầu mà người dùng không tự khởi tạo.
- Authorization server áp dụng rate limit, mã có entropy phù hợp và giới hạn thời gian.

Nếu user code xuất hiện trong một tin nhắn hoặc cuộc gọi từ người lạ, người dùng không nên nhập mã đó. Hãy tự khởi chạy CLI và chỉ sử dụng mã do phiên CLI hiện tại hiển thị.

## 15. Bảo vệ user code và device code

Hai loại code cần được bảo vệ khác nhau:

| Mã | Ai cần biết? | Bảo vệ |
|---|---|---|
| user_code | Người dùng và authorization server | Chỉ hiển thị trong thời gian cần thiết; không ghi log; không tái sử dụng sau expiry |
| device_code | CLI và authorization server | Giữ bí mật; không hiển thị; không ghi log; xóa sau khi kết thúc |

Authorization server nên bảo vệ verification endpoint trước brute force bằng rate limit, thời hạn ngắn, code khó đoán đủ mức, giới hạn số lần thử và phát hiện hành vi bất thường.

Client không thể thay thế các biện pháp server-side này, nhưng cần tránh gửi user code tới nhiều nơi và tránh để device code rò rỉ khỏi process.

## 16. Polling abuse và tải hệ thống

Polling tạo ra request lặp lại tới token endpoint. Nếu hàng nghìn CLI polling quá nhanh, authorization server có thể bị quá tải.

Client cần:

- Tuân thủ interval hoặc mặc định 5 giây.
- Tăng interval khi nhận slow_down.
- Chỉ có một request polling đang chờ cho mỗi device code.
- Dừng đúng deadline.
- Dừng ngay khi có kết quả terminal.
- Dùng backoff có giới hạn cho lỗi mạng tạm thời.
- Không tự khởi động lại flow vô hạn khi server từ chối.

Authorization server cần:

- Rate limit theo client, device transaction và nguồn phù hợp.
- Giới hạn số device authorization transaction đồng thời.
- Expire code và dọn state cũ.
- Theo dõi tỷ lệ polling và lỗi.
- Phát hiện client vi phạm interval.

Không dùng polling interval ngắn như cơ chế giảm latency. Thời gian người dùng hoàn tất login/consent thường lớn hơn nhiều so với chu kỳ polling.

## 17. Hủy giao dịch và vòng đời CLI

Người dùng có thể nhấn Ctrl+C, đóng terminal hoặc hủy tác vụ trước khi xác thực xong.

Khi hủy:

1. Dừng polling loop.
2. Hủy request đang chờ nếu thư viện mạng hỗ trợ.
3. Xóa device code và user code khỏi state tạm.
4. Không lưu token nếu chưa có token response hợp lệ.
5. Hiển thị rằng giao dịch đã bị hủy ở phía CLI.

Authorization server có thể vẫn giữ device authorization transaction cho tới khi hết hạn nếu không có endpoint hủy riêng. CLI không nên giả định Ctrl+C đã thu hồi giao dịch phía server.

Nếu provider có cơ chế hủy giao dịch riêng, chỉ sử dụng khi được tài liệu hóa. Nếu không, để giao dịch hết hạn và không tiếp tục polling.

## 18. Kiểm thử thành công

Kịch bản:

1. Khởi chạy CLI với client ID và scope thử nghiệm.
2. CLI gọi device authorization endpoint.
3. Kiểm tra response có device code, user code, verification URI và expiry hợp lệ.
4. CLI hiển thị URI và user code, không hiển thị device code.
5. Trên browser, mở đúng verification URI.
6. Đăng nhập bằng tài khoản thử nghiệm.
7. Kiểm tra client name và scope.
8. Chấp thuận request.
9. CLI tiếp tục polling đúng interval.
10. Token endpoint trả token response.
11. CLI lưu token theo secure storage policy.
12. Gọi resource API bằng access token và xác minh chỉ thao tác được cấp quyền thành công.

Kết quả mong đợi: CLI hoàn tất, không cần nhập mật khẩu người dùng vào terminal và không polling quá mức.

## 19. Kiểm thử từ chối và hết hạn

### 19.1. Người dùng từ chối

1. Bắt đầu device flow.
2. Mở verification URI và nhập user code.
3. Chọn từ chối.
4. Token endpoint trả access_denied ở lần polling tiếp theo.
5. CLI dừng polling, xóa device code và báo request bị từ chối.
6. Không có access token hoặc refresh token được lưu.

### 19.2. Hết hạn

1. Bắt đầu device flow với expiry ngắn trong môi trường test.
2. Không hoàn tất browser authorization.
3. Chờ test clock vượt deadline.
4. Token endpoint trả expired_token hoặc client tự dừng khi deadline đã tới.
5. CLI không tiếp tục dùng device code cũ.
6. Giao dịch mới phải nhận mã mới.

### 19.3. authorization_pending

Giữ browser chưa hoàn tất. Token endpoint trả authorization_pending. CLI tiếp tục chờ theo interval và không báo lỗi terminal.

### 19.4. slow_down

Giả lập server trả slow_down. Xác minh client tăng interval thêm ít nhất 5 giây cho các lần polling sau và không giảm lại trong cùng giao dịch.

## 20. Kiểm thử lỗi mạng và đồng thời

Bao phủ:

- Token endpoint timeout.
- Authorization server trả 5xx.
- Kết nối bị ngắt sau khi gửi polling request.
- CLI nhận response chậm sau khi giao dịch đã hết hạn.
- Hai thread cùng polling một device code.
- CLI bị suspend rồi hoạt động lại sau deadline.
- Đồng hồ hệ thống thay đổi trong lúc giao dịch.
- Browser hoàn tất consent ngay khi CLI đang xử lý timeout.

Kết quả mong đợi:

- Không có polling song song cho cùng device code.
- Không polling sau deadline.
- Lỗi tạm thời có retry giới hạn.
- Response đến muộn không làm giao dịch hết hạn trở lại thành công ngoài policy.
- Token response chỉ được chấp nhận nếu request/transaction tương ứng còn hợp lệ và chưa bị hủy.

## 21. Test matrix tổng hợp

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| DA-01 | Device authorization request hợp lệ | Nhận code, URI và expiry |
| DA-02 | Client ID không hợp lệ | Server từ chối request |
| DA-03 | Scope không được hỗ trợ | Server trả lỗi phù hợp |
| DA-04 | Thiếu trường response bắt buộc | Client từ chối response không hợp lệ |
| DA-05 | Không có interval | Client dùng mặc định 5 giây |
| DA-06 | User chấp thuận | Token endpoint trả token |
| DA-07 | User chưa hoàn tất | authorization_pending, tiếp tục chờ |
| DA-08 | Server trả slow_down | Interval tăng thêm ít nhất 5 giây |
| DA-09 | User từ chối | access_denied, dừng polling |
| DA-10 | Device code hết hạn | expired_token, dừng và tạo giao dịch mới khi cần |
| DA-11 | Network timeout | Retry có giới hạn, giữ interval và deadline |
| DA-12 | Hai polling loop cùng chạy | Client ngăn request đồng thời |
| DA-13 | CLI bị Ctrl+C | Dừng local flow và xóa state tạm |
| DA-14 | Device code xuất hiện trong log | Test bảo mật thất bại |
| DA-15 | Verification URI không phải HTTPS/host lạ | Client không mở hoặc cảnh báo theo policy |
| DA-16 | User code bị nhập sai nhiều lần | Server rate limit/giới hạn thử |
| DA-17 | Token response thành công | Token lưu đúng nơi và không lộ trong output |
| DA-18 | Access token thiếu scope | Resource server từ chối thao tác |

## 22. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| CLI polling liên tục | Không dùng interval hoặc vòng lặp không chờ | Tuân thủ interval/default 5 giây |
| Liên tục nhận slow_down | Polling nhanh hoặc nhiều process cùng dùng code | Tăng interval, chỉ một poller |
| authorization_pending bị coi là lỗi | Client không hiểu trạng thái chờ | Tiếp tục chờ đúng interval |
| expired_token nhưng CLI vẫn polling | Không kiểm tra deadline | Dừng và tạo transaction mới |
| User nhập mã trên domain lạ | Verification URI không được xác minh hoặc bị thay thế | Chỉ dùng URI từ issuer tin cậy qua HTTPS |
| Token response không được lưu | Storage lỗi hoặc process kết thúc | Báo lỗi an toàn; không in token ra terminal |
| Access token gọi API bị 403 | Scope hoặc quyền nghiệp vụ không đủ | Kiểm tra quyền thực tế; không tự xin scope rộng |
| Người dùng không thấy browser | CLI không mở browser hoặc môi trường headless | Hiển thị URI và user code để mở trên thiết bị khác |
| Mã bị lộ trong log | Debug log ghi toàn bộ response | Redact device_code, user_code và URI hoàn chỉnh |
| Flow tự chạy lại sau từ chối | Client retry mọi lỗi | access_denied là trạng thái terminal |

## 23. Ví dụ pseudocode hoàn chỉnh

Pseudocode dưới đây mô tả state machine, không phải thư viện cụ thể:

    function startDeviceLogin(config):
        metadata = loadTrustedMetadata(config.issuer)
        verifyIssuerAndHttps(metadata)

        response = postForm(
            metadata.device_authorization_endpoint,
            {
                client_id: config.client_id,
                scope: config.minimum_scope
            }
        )

        validateDeviceAuthorizationResponse(response)

        secretDeviceCode = response.device_code
        displayVerificationInstructions(
            response.verification_uri,
            response.user_code
        )

        if response.verification_uri_complete exists:
            offerOpenBrowser(response.verification_uri_complete)

        interval = response.interval if present else 5 seconds
        deadline = monotonicNow() + response.expires_in

        while monotonicNow() < deadline:
            waitUntilNextPoll(interval)

            if cancelledByUser():
                erase(secretDeviceCode)
                return CANCELLED

            # Public-client example. A confidential client authenticates
            # with its registered token-endpoint authentication method.
            result = postForm(
                metadata.token_endpoint,
                {
                    grant_type:
                      "urn:ietf:params:oauth:grant-type:device_code",
                    device_code: secretDeviceCode,
                    client_id: config.client_id
                }
            )

            if result contains access_token:
                validateTokenResponseShape(result)
                storeCredentialSetSecurely(result)
                erase(secretDeviceCode)
                return AUTHENTICATED

            switch result.error:
                case "authorization_pending":
                    continue
                case "slow_down":
                    interval = interval + 5 seconds
                    continue
                case "access_denied":
                    erase(secretDeviceCode)
                    return DENIED
                case "expired_token":
                    erase(secretDeviceCode)
                    return EXPIRED
                default:
                    if isTransient(result):
                        retryWithBoundedBackoffWithoutViolatingInterval()
                    else:
                        erase(secretDeviceCode)
                        return FAILED

        erase(secretDeviceCode)
        return EXPIRED

Trong triển khai thật, cần xử lý timeout, cancellation, response schema, client authentication, token validation, storage transaction và log redaction. Không để pseudocode thay thế các kiểm tra giao thức.

## 24. Checklist triển khai CLI

- [ ] Authorization server hỗ trợ Device Authorization Grant.
- [ ] Issuer và metadata được lấy từ cấu hình tin cậy.
- [ ] Device Authorization endpoint và token endpoint dùng HTTPS.
- [ ] Client registration phù hợp public/confidential client.
- [ ] Không nhúng client secret dùng chung vào CLI phân phối.
- [ ] Scope là tối thiểu cho chức năng.
- [ ] Device Authorization Request có client_id và tham số cần thiết.
- [ ] Response được kiểm tra schema, expiry và interval.
- [ ] User code và device code được phân biệt.
- [ ] CLI chỉ hiển thị user_code.
- [ ] Device code không xuất hiện trong log, telemetry hoặc terminal.
- [ ] Verification URI được hiển thị nguyên vẹn từ server tin cậy.
- [ ] Có thể mở browser nhưng vẫn hỗ trợ môi trường headless.
- [ ] Người dùng được nhắc xác minh domain và client name.
- [ ] Polling tuân thủ interval hoặc mặc định 5 giây.
- [ ] slow_down tăng interval thêm ít nhất 5 giây.
- [ ] authorization_pending tiếp tục chờ.
- [ ] access_denied và expired_token dừng flow.
- [ ] Có deadline và cancellation.
- [ ] Chỉ một polling loop cho mỗi device code.
- [ ] Retry mạng có giới hạn và không vi phạm interval.
- [ ] Token được lưu bằng secure storage phù hợp.
- [ ] Access token được gửi tới đúng resource server.
- [ ] ID token được xác minh nếu sử dụng OIDC; không dùng thay access token.
- [ ] Có test thành công, từ chối, hết hạn, slow_down, mạng lỗi và polling abuse.

## 25. Bài tập thực hành

1. Đăng ký một CLI public client với authorization server thử nghiệm có hỗ trợ Device Authorization Grant. Ghi lại endpoint và scope được phép.
2. Gửi Device Authorization Request và giải thích từng trường trong response.
3. Viết CLI hiển thị verification URI và user code, sau đó mở browser mặc định nếu môi trường hỗ trợ.
4. Triển khai polling loop dùng interval từ server hoặc mặc định 5 giây.
5. Giả lập authorization_pending nhiều lần rồi chấp thuận trên browser. Xác minh CLI chỉ nhận token sau khi user hoàn tất.
6. Giả lập slow_down hai lần. Tính interval mới sau mỗi response và chứng minh client không polling sớm.
7. Từ chối trên browser và xác minh CLI dừng với trạng thái access_denied.
8. Để giao dịch hết hạn và xác minh CLI không tiếp tục dùng device code cũ.
9. Cho hai thread cùng cố polling một device code. Sửa thiết kế để chỉ một poller hoạt động.
10. Kiểm tra log, shell history và telemetry để chắc chắn device code không bị lộ.
11. Thiết kế cảnh báo chống phishing giải thích người dùng cần xác minh domain và tên ứng dụng trước khi chấp thuận.
12. Sau khi nhận access token, gọi một API yêu cầu scope tương ứng và xác minh API từ chối khi scope không đủ.

## 26. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Device Authorization Grant | OAuth grant cho thiết bị/ứng dụng có giới hạn nhập liệu |
| Device Authorization Request | Request khởi tạo giao dịch tại device authorization endpoint |
| device_code | Mã bí mật dùng để polling token endpoint |
| user_code | Mã ngắn người dùng nhập trên verification page |
| verification_uri | Địa chỉ người dùng mở để xác minh |
| verification_uri_complete | URI tùy chọn chứa sẵn user code |
| expires_in | Thời gian sống của device authorization transaction |
| interval | Khoảng thời gian tối thiểu giữa các lần polling |
| authorization_pending | Người dùng chưa hoàn tất authorization |
| slow_down | Client phải tăng polling interval |
| access_denied | Giao dịch bị từ chối |
| expired_token | Device code/giao dịch đã hết hạn |
| External user-agent | Browser bên ngoài ứng dụng dùng để đăng nhập |
| Polling | Client hỏi token endpoint theo chu kỳ để biết giao dịch đã hoàn tất chưa |

Device Authorization Grant giúp CLI nhận quyền mà không xử lý mật khẩu người dùng. CLI khởi tạo giao dịch, giữ kín device code, hiển thị user code và verification URI, rồi polling đúng interval. Browser xử lý đăng nhập và consent; token endpoint chỉ cấp token khi giao dịch được chấp thuận. Một triển khai an toàn phải dừng đúng khi bị từ chối hoặc hết hạn, giới hạn polling, bảo vệ mã và giúp người dùng nhận biết đúng ứng dụng cùng domain đang yêu cầu quyền.
