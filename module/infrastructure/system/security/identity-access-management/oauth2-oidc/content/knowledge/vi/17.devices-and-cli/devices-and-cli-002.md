# Device code, user code và verification URI

**Device Authorization Grant** (thường gọi là Device Code Flow) là luồng OAuth 2.0 dành cho thiết bị khó nhập liệu hoặc không có trình duyệt phù hợp, chẳng hạn smart TV, thiết bị streaming, máy in, thiết bị IoT và một số công cụ dòng lệnh (CLI). Thiết bị yêu cầu một giao dịch từ Authorization Server (AS), hiển thị cho người dùng một mã ngắn cùng địa chỉ xác minh; người dùng dùng điện thoại hoặc máy tính khác để mở trang xác minh, đăng nhập và chấp thuận quyền. Trong lúc đó, thiết bị chờ bằng cách polling token endpoint theo khoảng thời gian được AS quy định.

Luồng này tách hai vai trò: thiết bị khởi tạo yêu cầu và nhận token; người dùng hoàn tất xác thực/consent trên một thiết bị có khả năng tương tác tốt hơn. **Device code**, **user code** và **verification URI** có mục đích khác nhau. Device code là credential giao dịch bí mật để client đổi lấy token; user code là mã ngắn người dùng nhập; verification URI là địa chỉ tin cậy để hoàn tất việc cấp quyền. Không được coi user code là access token hoặc dùng nó thay cho device code.

Bài học thuộc phạm vi OAuth 2.0/OIDC tổng quát, áp dụng cho thiết bị, CLI, web, native app, API và dịch vụ; không phụ thuộc Java, Spring hay một framework cụ thể. Luồng chuẩn được định nghĩa trong RFC 8628. Khi dùng OIDC, client yêu cầu scope `openid` và xử lý ID token theo quy tắc xác minh OIDC.

## 1. Khi nào dùng Device Authorization Grant?

Luồng này phù hợp khi thiết bị không thể dễ dàng mở trình duyệt hoặc nhập thông tin đăng nhập, nhưng vẫn có thể hiển thị hướng dẫn và gửi HTTPS request đến AS.

Ví dụ:

- Smart TV hiển thị mã trên màn hình; người dùng nhập mã tại trang xác minh bằng điện thoại.
- Thiết bị streaming yêu cầu liên kết với tài khoản dịch vụ trước khi phát nội dung.
- CLI trên máy chủ/headless environment hiển thị URL và mã; người vận hành xác minh bằng trình duyệt trên máy khác.
- Thiết bị phòng họp hoặc máy in cần được liên kết với tài khoản tổ chức.
- Thiết bị IoT có màn hình nhỏ hoặc phương thức nhập liệu hạn chế.

Device Authorization Grant không phải lựa chọn mặc định cho mọi ứng dụng. Nếu ứng dụng có trình duyệt hệ thống và có thể nhận redirect an toàn, Authorization Code Flow với PKCE thường phù hợp hơn. Với giao tiếp máy-máy không có người dùng cuối, Client Credentials thường đúng mục đích hơn. Device Flow dành cho tình huống có người dùng cần cấp quyền cho một thiết bị, nhưng việc nhập thông tin xác thực trực tiếp trên thiết bị là bất tiện hoặc không an toàn.

## 2. Ba thành phần cốt lõi

| Thành phần | Ai sử dụng? | Mục đích | Có phải giữ bí mật? |
| --- | --- | --- | --- |
| `device_code` | Client/thiết bị gửi đến token endpoint | Định danh giao dịch đang chờ và chứng minh client đang hoàn tất đúng giao dịch. | Có. Xử lý như credential ngắn hạn; không hiển thị cho người dùng hoặc ghi log. |
| `user_code` | Người dùng nhập trên trang xác minh | Ghép hành động người dùng với giao dịch thiết bị đang chờ. | Không phải secret mạnh; phải giới hạn thời hạn, số lần thử và khả năng đoán. |
| `verification_uri` | Người dùng mở trên trình duyệt khác | Đưa người dùng đến trang xác minh chính thức của AS. | URL có thể hiển thị; phải lấy từ AS tin cậy và dùng HTTPS. |

AS có thể trả thêm `verification_uri_complete`, là URL đã bao gồm thông tin user code để người dùng mở trực tiếp hoặc quét QR. Đây là tiện ích giúp giảm thao tác nhập mã; client vẫn phải hiển thị rõ tên miền chính thức và không được tự tạo URL thay thế.

### 2.1. Device code

`device_code` là chuỗi opaque do AS tạo, thường có entropy cao và chỉ dùng cho một giao dịch. Client giữ nó để gửi polling request đến token endpoint. Người dùng không cần nhìn thấy device code và không nhập nó vào trang xác minh.

Nếu device code bị lộ, bên khác có thể cố gắng hoàn tất hoặc polling giao dịch thay cho client. Vì vậy:

- Chỉ lưu trong bộ nhớ hoặc kho cục bộ được bảo vệ trong thời gian giao dịch còn hiệu lực.
- Không ghi vào log, analytics, crash report, URL hiển thị hoặc clipboard.
- Chỉ gửi qua HTTPS đến token endpoint đúng issuer.
- Xóa sau khi nhận token, bị từ chối, hết hạn hoặc hủy giao dịch.
- Không tái sử dụng device code cho lần đăng nhập khác.

### 2.2. User code

`user_code` là mã ngắn dễ đọc và dễ nhập trên thiết bị thứ hai. Nó thường có ít entropy hơn device code vì phải phù hợp với thao tác thủ công. Chính vì vậy, AS phải chống dò mã bằng rate limiting, giới hạn số lần thử, thời hạn ngắn và cơ chế khóa/giảm tốc phù hợp.

Client nên hiển thị mã rõ ràng, chia nhóm ký tự nếu AS đã định dạng, dùng font dễ phân biệt và tránh tự ý đổi chữ hoa/thường hoặc ký tự. Nếu người dùng nhập sai, hướng dẫn họ kiểm tra lại mã hoặc yêu cầu thiết bị tạo giao dịch mới sau khi hết hạn; không hiển thị thông tin giúp dò ra user code hợp lệ.

User code không chứng minh danh tính người dùng. Người dùng vẫn phải đăng nhập tại OP và chấp thuận yêu cầu theo chính sách. Không coi việc biết user code là quyền truy cập vào tài khoản.

### 2.3. Verification URI

`verification_uri` là địa chỉ trang xác minh do AS trả về. Thiết bị nên hiển thị chính xác địa chỉ này, ví dụ `https://login.example.com/device`. Người dùng mở trang trên điện thoại hoặc máy tính tin cậy, nhập user code và hoàn tất đăng nhập/consent.

Client không được thay host, rút gọn URL bằng dịch vụ không tin cậy hoặc chuyển người dùng đến trang tự dựng. Kẻ tấn công có thể dựng trang giả mạo yêu cầu user code để lừa người dùng cấp quyền cho thiết bị của kẻ tấn công. Giao diện nên nhắc người dùng kiểm tra tên miền chính thức.

### 2.4. Verification URI Complete

Nếu AS trả `verification_uri_complete`, client có thể hiển thị QR code hoặc liên kết mở trực tiếp để người dùng không phải nhập user code thủ công. URL này thường chứa user code hoặc tham số xác minh tương đương, vì vậy không được gửi vào analytics, log hoặc hệ thống theo dõi bên thứ ba.

Trước khi hiển thị QR, client cần:

- Giữ nguyên URL do AS cung cấp, không tự ghép host hoặc query parameter.
- Hiển thị domain dễ nhận biết cạnh QR/link.
- Không tự động mở URL trong một webview không đáng tin cậy.
- Không chụp, lưu hoặc chia sẻ QR chứa giao dịch đang chờ.
- Xóa nội dung QR sau khi giao dịch kết thúc hoặc hết hạn.

## 3. Các trường trong Device Authorization Response

Client gửi yêu cầu đến **device authorization endpoint** của AS. Endpoint này được cấu hình hoặc khám phá từ metadata đáng tin cậy của Authorization Server theo khả năng triển khai.

Ví dụ request tối giản:

```http
POST /device_authorization HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

client_id=tv-app&scope=openid%20profile%20streaming.read
```

Client có thể gửi các tham số khác được AS hỗ trợ, nhưng phải tuân theo đăng ký client và đặc tả. Public client thường không có client secret. Confidential client có thể cần xác thực theo phương thức đã đăng ký.

Ví dụ response thành công:

```json
{
  "device_code": "opaque-device-code-value",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://identity.example.com/device",
  "verification_uri_complete": "https://identity.example.com/device?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

Các trường có ý nghĩa:

| Trường | Ý nghĩa | Cách client xử lý |
| --- | --- | --- |
| `device_code` | Mã giao dịch dùng để polling token endpoint. | Giữ kín và gắn với đúng yêu cầu đang chờ. |
| `user_code` | Mã người dùng nhập tại verification URI. | Hiển thị dễ đọc; không dùng để gọi token endpoint. |
| `verification_uri` | Trang xác minh chính thức. | Hiển thị nguyên vẹn và khuyến nghị người dùng kiểm tra domain. |
| `verification_uri_complete` | URL xác minh có chứa thông tin user code nếu AS cung cấp. | Có thể dùng cho QR/direct link; bảo vệ như dữ liệu giao dịch. |
| `expires_in` | Số giây giao dịch còn hiệu lực. | Hiển thị thời gian còn lại hoặc hướng dẫn tạo yêu cầu mới khi hết hạn. |
| `interval` | Khoảng thời gian tối thiểu giữa các lần polling, tính bằng giây. | Tuân thủ; không polling nhanh hơn giá trị này. |

Client không nên giả định mọi AS đều trả `verification_uri_complete` hoặc `interval`. Nếu `interval` không được trả, RFC 8628 quy định client dùng mặc định 5 giây. Client phải dừng khi giao dịch hết hạn hoặc nhận lỗi kết thúc.

## 4. Trình tự Device Authorization Grant

Quy trình gồm hai đường hoạt động song song: thiết bị chờ token và người dùng xác minh trên thiết bị khác.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant D as Thiết bị/CLI (Client)
    participant AS as Authorization Server
    participant B as Trình duyệt trên thiết bị khác

    U->>D: Chọn đăng nhập/liên kết thiết bị
    D->>AS: POST device authorization request
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Hiển thị URL và user code/QR
    D->>AS: Poll token endpoint bằng device_code
    AS-->>D: authorization_pending
    U->>B: Mở verification_uri
    B->>AS: Nhập user_code
    AS->>U: Đăng nhập và yêu cầu consent
    U->>AS: Xác nhận hoặc từ chối cấp quyền
    AS-->>B: Hiển thị kết quả xác minh
    D->>AS: Poll theo interval
    AS-->>D: Access token (và ID token nếu dùng OIDC)
    D->>D: Lưu credential an toàn và hoàn tất
```

### 4.1. Bước 1 — Thiết bị yêu cầu giao dịch

Client gửi `client_id` và scope đến device authorization endpoint. Scope phải giới hạn đúng tính năng thiết bị cần dùng. Với OIDC, client yêu cầu scope `openid`; có thể yêu cầu thêm `profile` hoặc scope API cần thiết.

AS kiểm tra client, grant type, scope và chính sách. Nếu chấp nhận, AS tạo device code, user code và thời hạn giao dịch rồi trả response. Client không được tự tạo hai mã này vì AS phải quản lý trạng thái liên kết giữa chúng.

### 4.2. Bước 2 — Hiển thị hướng dẫn

Thiết bị hiển thị:

- Tên miền hoặc URL xác minh chính thức.
- User code với định dạng dễ nhập.
- QR/direct link nếu có `verification_uri_complete`.
- Thời hạn còn lại hoặc thông báo rằng mã sẽ hết hạn.
- Tên ứng dụng/thiết bị để người dùng nhận biết đúng yêu cầu.

Không hiển thị device code. Không yêu cầu người dùng nhập mật khẩu, OTP hoặc mã MFA trực tiếp trên thiết bị hạn chế. Các bước xác thực diễn ra tại OP trong trình duyệt đáng tin cậy.

### 4.3. Bước 3 — Người dùng xác minh và consent

Người dùng mở verification URI, kiểm tra domain, nhập user code nếu cần, sau đó đăng nhập tại OP. OP cần hiển thị thông tin client/thiết bị và quyền đang yêu cầu đủ rõ để người dùng biết họ đang cấp quyền cho thiết bị nào.

Người dùng có thể chấp thuận hoặc từ chối. Nếu có consent, OP phải trình bày scope và mục đích theo chính sách. Nếu người dùng từ chối, giao dịch kết thúc với lỗi `access_denied` khi client polling.

### 4.4. Bước 4 — Thiết bị polling token endpoint

Trong lúc chờ, client gửi token request với device code và grant type chuẩn:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&
device_code=opaque-device-code-value&
client_id=tv-app
```

Confidential client phải xác thực tại token endpoint theo phương thức đăng ký. Public client gửi `client_id` theo yêu cầu của AS và không nhúng secret dùng chung vào thiết bị. Client chỉ polling bằng `device_code`; không gửi `user_code` để đổi token.

### 4.5. Bước 5 — Nhận và sử dụng token

Khi người dùng chấp thuận và AS hoàn tất xử lý, token endpoint trả token response. Ví dụ:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid profile streaming.read",
  "refresh_token": "REFRESH_TOKEN_VALUE",
  "id_token": "SIGNED_ID_TOKEN"
}
```

Các trường thực tế phụ thuộc grant, scope, client và OP. `refresh_token` không bắt buộc; `id_token` xuất hiện khi giao dịch dùng OIDC và OP cấp ID token. Client phải lưu token an toàn, giới hạn quyền sử dụng và xóa device code/user code sau khi giao dịch hoàn tất.

## 5. Polling và xử lý lỗi

Polling là cơ chế để thiết bị nhận biết người dùng đã hoàn tất xác minh. Client phải tuân thủ `interval` để không tạo tải không cần thiết hoặc khiến AS xem request là polling quá nhanh.

Các lỗi quan trọng tại token endpoint:

| Error | Ý nghĩa | Hành động của client |
| --- | --- | --- |
| `authorization_pending` | Người dùng chưa hoàn tất xác minh/consent. | Tiếp tục polling theo interval hiện tại. |
| `slow_down` | Client đang polling quá nhanh hoặc AS yêu cầu giảm tốc. | Tăng interval ít nhất 5 giây và dùng khoảng mới cho các lần tiếp theo. |
| `access_denied` | Người dùng hoặc chính sách từ chối cấp quyền. | Dừng polling, xóa dữ liệu giao dịch và hiển thị kết quả từ chối. |
| `expired_token` | Device code đã hết hạn hoặc giao dịch không còn hiệu lực. | Dừng polling, xóa dữ liệu cũ và yêu cầu người dùng bắt đầu giao dịch mới. |
| `invalid_grant` | Device code không hợp lệ, đã dùng hoặc không còn được chấp nhận theo chính sách AS. | Dừng và xử lý như giao dịch thất bại; không retry vô hạn. |
| `invalid_client` | Xác thực client thất bại. | Dừng, kiểm tra phương thức và credential client; không thử fallback yếu hơn. |

### 5.1. Quy tắc interval

- Nếu response có `interval`, không gửi token request thường xuyên hơn khoảng này.
- Nếu không có `interval`, dùng mặc định 5 giây theo RFC 8628.
- Khi nhận `authorization_pending`, tiếp tục theo interval hiện tại.
- Khi nhận `slow_down`, tăng interval ít nhất 5 giây; những lần polling sau tiếp tục dùng interval đã tăng.
- Không tạo nhiều polling loop song song cho cùng một device code.
- Khi request timeout hoặc mạng gián đoạn, áp dụng backoff và không tăng tốc polling để “bù” số lần bị lỡ.
- Dừng ngay khi nhận token thành công, `access_denied`, `expired_token` hoặc lỗi kết thúc khác.

Ví dụ giả mã:

```text
interval = response.interval if present else 5 seconds
deadline = now + response.expires_in

while now < deadline:
    wait(interval)
    result = postTokenRequest(device_code)

    if result contains access_token:
        securelyStoreTokens(result)
        erase(device_code, user_code)
        return SUCCESS

    if result.error == "authorization_pending":
        continue

    if result.error == "slow_down":
        interval = interval + 5 seconds
        continue

    if result.error in ["access_denied", "expired_token"]:
        erase(device_code, user_code)
        return TERMINAL_FAILURE

    if result is a transient network failure:
        apply bounded backoff without polling faster than interval
        continue

    erase(device_code, user_code)
    return FAILURE

erase(device_code, user_code)
return EXPIRED
```

Đây là giả mã diễn giải luồng điều khiển. Client cần xử lý chính xác HTTP status và OAuth error response theo RFC 8628, giới hạn retry và tránh vòng lặp vô hạn.

### 5.2. Hủy giao dịch từ thiết bị

Nếu người dùng chọn “Hủy” trên thiết bị, client dừng polling và xóa device code/user code. Nếu AS có endpoint hoặc cơ chế hủy giao dịch riêng, client có thể dùng theo tài liệu. Nếu không, giao dịch sẽ hết hạn theo `expires_in`. Hủy cục bộ không nhất thiết làm OP xóa ngay trạng thái giao dịch đang chờ.

## 6. Sử dụng Device Flow với OpenID Connect

OAuth Device Authorization Grant cấp quyền truy cập tài nguyên. Khi cần xác thực người dùng bằng OIDC, client yêu cầu scope `openid` trong device authorization request. Nếu OP hỗ trợ OIDC trên Device Flow, token response có thể chứa ID token.

Client phải xác minh ID token theo OIDC, bao gồm:

- Chữ ký hợp lệ bằng khóa công khai của issuer tin cậy.
- `iss` khớp chính xác issuer đã cấu hình.
- `aud` chứa client ID của ứng dụng.
- `exp` và các điều kiện thời gian hợp lệ.
- `azp` và các claim liên quan theo quy tắc OIDC khi áp dụng.
- Các kiểm tra bổ sung mà profile/nhà cung cấp yêu cầu.

Không dùng access token làm bằng chứng xác thực người dùng. Access token dành cho Resource Server; ID token dành cho RP/client. Nếu thiết bị chỉ cần gọi API mà không cần đăng nhập người dùng trong ứng dụng, không yêu cầu OIDC scope chỉ vì muốn có thêm thông tin nhận dạng.

Sau khi nhận token, thiết bị vẫn phải kiểm tra scope/audience và xử lý token theo đúng mục đích. Không hiển thị raw ID token hoặc access token trên màn hình.

## 7. Bảo mật giao dịch Device Flow

Device Flow có một rủi ro đặc thù: người dùng thao tác trên một thiết bị, trong khi thiết bị nhận quyền có thể nằm ở nơi khác. Kẻ tấn công có thể lợi dụng sự bất đồng bộ này để khiến người dùng cấp quyền cho thiết bị của kẻ tấn công.

### 7.1. Phishing và authorization swapping

Kịch bản rủi ro: kẻ tấn công khởi tạo Device Flow cho client của mình, lấy user code rồi thuyết phục nạn nhân nhập mã tại trang xác minh thật. Nạn nhân thấy OP hợp lệ nên đăng nhập và chấp thuận mà không nhận ra yêu cầu thuộc thiết bị khác. Kẻ tấn công tiếp tục polling bằng device code của mình và nhận token.

Giảm rủi ro bằng cách:

- OP hiển thị tên client, thương hiệu đã xác minh, loại thiết bị và scope đang yêu cầu.
- Người dùng được yêu cầu xác nhận rõ thiết bị/ứng dụng trước khi cấp quyền.
- Client hiển thị domain xác minh chính thức và hướng dẫn không nhập mã từ nguồn không tin cậy.
- AS giới hạn thời hạn user code và số lần thử; áp dụng rate limit theo IP, client và giao dịch.
- Client yêu cầu scope tối thiểu và giải thích mục đích.
- Với hành động nhạy cảm, yêu cầu xác thực mạnh hoặc bước xác nhận bổ sung.

Không chỉ dựa vào việc user code được nhập tại đúng domain để kết luận yêu cầu an toàn. Người dùng có thể bị lừa nhập mã của kẻ tấn công ngay trên trang chính thức.

### 7.2. Dò user code

Do user code ngắn hơn device code, AS cần chống brute force:

- Sinh mã ngẫu nhiên với không gian đủ lớn theo đặc tả và chính sách.
- Giới hạn số lần nhập sai theo client, IP, tài khoản và cửa sổ thời gian.
- Thời hạn user code ngắn và một lần dùng.
- Dùng CAPTCHA hoặc kiểm soát bổ sung khi có dấu hiệu tự động hóa, nếu phù hợp với trải nghiệm.
- Không tiết lộ mã có hợp lệ hay không theo cách hỗ trợ enumeration.
- Giám sát tỷ lệ nhập sai, số giao dịch tạo mới và pattern thử mã.

### 7.3. Bảo vệ device code và token

- Chỉ gửi device code đến token endpoint đã cấu hình, qua TLS.
- Không đưa device code vào QR hoặc URL mà người dùng chia sẻ; QR chỉ dùng verification URI complete do AS cấp.
- Không lưu device code trong log, crash dump, clipboard hoặc analytics.
- Giới hạn thời gian tồn tại và xóa ngay khi kết thúc.
- Bảo vệ access/refresh token bằng secure storage hoặc cơ chế phù hợp với thiết bị.
- Nếu thiết bị bị mất, thu hồi refresh token/grant và kết thúc phiên theo khả năng của AS.

### 7.4. Kiểm soát client và phạm vi quyền

AS cần kiểm tra client ID, grant type được phép, scope, audience và trạng thái đăng ký. Thiết bị không được tự nâng quyền bằng cách thay scope trong token request sau khi giao dịch đã được cấp. Resource Server vẫn phải xác minh access token và kiểm tra quyền trên từng tài nguyên.

Không dùng một client ID có quyền rộng cho mọi dòng thiết bị nếu các loại thiết bị có mục đích và ranh giới tin cậy khác nhau. Tách client hoặc policy khi cần để giới hạn tác động nếu một thiết bị bị xâm nhập.

## 8. So sánh Device Flow với các luồng khác

| Luồng | Có người dùng cuối? | Cách hoàn tất | Trường hợp phù hợp |
| --- | --- | --- | --- |
| Authorization Code + PKCE | Có | Người dùng xác thực trên browser/user-agent rồi redirect về client. | Web, SPA, native app có khả năng dùng browser và nhận callback. |
| Device Authorization Grant | Có | Thiết bị hiển thị user code; người dùng xác minh trên thiết bị khác; client polling. | Smart TV, CLI/headless, thiết bị nhập liệu hạn chế. |
| Client Credentials | Không có người dùng cuối trong grant | Workload xác thực client trực tiếp với AS. | Service-to-service, daemon hoặc background job đại diện cho chính workload. |

Device Flow không phải cách “bỏ qua đăng nhập”. Người dùng vẫn xác thực và consent tại OP. Nó chỉ chuyển thao tác tương tác sang một thiết bị khác thuận tiện hơn.

## 9. Thiết kế trải nghiệm người dùng

Thiết bị nên cung cấp hướng dẫn ngắn gọn, dễ kiểm tra và không làm người dùng nhầm giữa mã của thiết bị với mã xác minh.

Một màn hình có thể hiển thị:

```text
Đăng nhập thiết bị

1. Trên điện thoại hoặc máy tính, mở:
   https://login.example.com/device

2. Nhập mã:
   WDJB-MJHT

Mã hết hạn sau khoảng 10 phút.
Chỉ nhập mã trên trang đăng nhập chính thức.

[Hiển thị QR nếu được hỗ trợ]
[Hủy]
```

Thiết bị có thể hiển thị trạng thái:

- Đang chờ người dùng mở trang xác minh.
- Đang chờ người dùng chấp thuận.
- Người dùng đã từ chối.
- Mã đã hết hạn; cần bắt đầu lại.
- Đã liên kết thành công.

Không hiển thị thông tin nhạy cảm của tài khoản hoặc quyền quá rộng trên màn hình công cộng. Sau khi liên kết, cho người dùng biết tên tài khoản ở mức phù hợp và cách thu hồi thiết bị trong trang quản lý tài khoản.

## 10. Xử lý sự cố và vận hành

### 10.1. Thiết bị không nhận được token dù người dùng đã chấp thuận

Kiểm tra:

- Client có polling đúng token endpoint và đúng device code không.
- Client có tuân thủ `interval` và xử lý `slow_down` không.
- Giao dịch có hết hạn trước khi người dùng hoàn tất không.
- Client ID, grant type và auth method có đúng cấu hình không.
- OP có trả lỗi do scope, consent hoặc policy không.
- Đồng hồ hệ thống, proxy, TLS và kết nối mạng có vấn đề không.

Không khắc phục bằng cách polling liên tục hoặc tạo nhiều giao dịch đồng thời. Dừng giao dịch cũ và yêu cầu tạo mã mới nếu trạng thái không còn xác định.

### 10.2. Phát hiện nhiều mã bị nhập sai

AS nên giám sát số lần nhập sai, IP, client, tốc độ tạo giao dịch và phân bố user code. Khi vượt ngưỡng, giảm tốc hoặc tạm chặn theo chính sách. Không khóa tài khoản người dùng chỉ dựa vào việc một user code bị thử sai vì kẻ tấn công có thể dùng hành vi đó để gây từ chối dịch vụ.

### 10.3. Thiết bị bị mất sau khi liên kết

Người dùng cần có thể đăng nhập trên thiết bị tin cậy, mở trang quản lý thiết bị và thu hồi phiên/refresh token của thiết bị bị mất. Nếu access token tự chứa đã phát hành vẫn còn hạn, AS/Resource Server cần có cơ chế trạng thái hoặc chờ token hết hạn theo mục tiêu bảo mật đã công bố.

## 11. Những lỗi thường gặp

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Nhầm `user_code` với `device_code` | Client gửi sai giá trị đến token endpoint hoặc làm lộ credential giao dịch. | Chỉ dùng device code để polling; user code chỉ dùng tại trang xác minh. |
| Hiển thị device code cho người dùng | Lộ credential giao dịch không cần thiết. | Chỉ hiển thị user code và verification URI. |
| Tự tạo verification URI | Người dùng có thể bị chuyển đến trang giả mạo hoặc endpoint sai. | Dùng nguyên URL do AS trả về. |
| Không kiểm tra domain | Người dùng dễ nhập mã vào trang phishing. | Hiển thị domain chính thức và hướng dẫn xác minh. |
| Polling nhanh hơn `interval` | Bị AS từ chối, tăng tải và có thể bị rate limit. | Tuân thủ interval, xử lý `slow_down` bằng cách tăng ít nhất 5 giây. |
| Polling song song cùng device code | Tạo request trùng, khó xử lý trạng thái và tăng tải. | Dùng một polling loop cho mỗi giao dịch. |
| Không dừng khi `access_denied`/`expired_token` | Polling vô hạn và giữ dữ liệu giao dịch không cần thiết. | Dừng, xóa mã và hiển thị trạng thái cuối. |
| Không giới hạn thử user code | Brute force hoặc enumeration mã. | Rate limit, expiry, giới hạn lần thử và giám sát. |
| OP không hiển thị client/scope rõ ràng | Người dùng bị lừa cấp quyền cho thiết bị khác. | Hiển thị tên client, thiết bị, mục đích và quyền yêu cầu. |
| Nhúng client secret vào thiết bị công khai | Secret có thể bị trích xuất. | Đăng ký public client; dùng `client_id` và bảo vệ giao dịch theo đặc tả. |
| Ghi device code/verification URI complete vào log | Kẻ khác có thể chiếm hoặc theo dõi giao dịch đang chờ. | Redact và xóa sau khi hoàn tất. |
| Dùng access token như bằng chứng đăng nhập | Nhầm lẫn ủy quyền với xác thực. | Dùng ID token đã xác minh khi thực hiện OIDC. |

## 12. Checklist triển khai

**Yêu cầu và phản hồi**

- [ ] Chỉ dùng Device Authorization Grant cho thiết bị/CLI có hạn chế tương tác phù hợp.
- [ ] Gửi request đến device authorization endpoint của AS tin cậy qua HTTPS.
- [ ] Kiểm tra `client_id`, grant type và scope được phép.
- [ ] Lưu `device_code` như credential; hiển thị `user_code` và `verification_uri`.
- [ ] Dùng `verification_uri_complete` chỉ khi AS cung cấp; bảo vệ URL/QR khỏi log và chia sẻ.
- [ ] Xử lý `expires_in` và `interval`; dùng mặc định 5 giây nếu không có interval.

**Polling và token**

- [ ] Poll bằng grant type `urn:ietf:params:oauth:grant-type:device_code` và device code tương ứng.
- [ ] Không gửi user code đến token endpoint.
- [ ] Xử lý `authorization_pending`, `slow_down`, `access_denied`, `expired_token`.
- [ ] Khi `slow_down`, tăng interval ít nhất 5 giây và giữ khoảng mới cho các lần sau.
- [ ] Không có polling loop song song; retry có giới hạn.
- [ ] Xóa device code/user code khi thành công, thất bại, hủy hoặc hết hạn.
- [ ] Lưu token bằng cơ chế phù hợp với mức tin cậy của thiết bị.

**Bảo mật người dùng và thiết bị**

- [ ] Trang xác minh dùng HTTPS và domain chính thức.
- [ ] Người dùng nhìn thấy client, thiết bị và scope trước khi chấp thuận.
- [ ] AS rate limit user code và chống enumeration/brute force.
- [ ] Có hướng dẫn chống phishing/authorization swapping.
- [ ] Có trang quản lý thiết bị và khả năng thu hồi grant/refresh token.
- [ ] Resource Server kiểm tra access token và quyền trên từng tài nguyên.
- [ ] Nếu dùng OIDC, xác minh ID token theo issuer, audience, chữ ký và thời hạn.
- [ ] Log không chứa device code, token, QR URL hoặc credential nhạy cảm.

Device Authorization Grant cho phép thiết bị ít khả năng nhập liệu nhận quyền thông qua một thiết bị khác. Client phải giữ kín device code, chỉ hiển thị user code và verification URI do AS cung cấp, polling đúng interval và dừng khi giao dịch kết thúc. OP cần giúp người dùng nhận biết rõ client/thiết bị và quyền đang yêu cầu; AS cần giới hạn dò mã và chống phishing. Khi dùng OIDC, xác minh ID token riêng biệt với access token để giữ đúng ranh giới giữa xác thực và ủy quyền.
