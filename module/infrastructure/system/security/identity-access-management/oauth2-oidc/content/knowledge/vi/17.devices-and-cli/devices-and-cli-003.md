# Người dùng hoàn tất ủy quyền trên thiết bị khác

Device Authorization Grant (thường gọi là Device Flow) cho phép một thiết bị có khả năng nhập liệu hạn chế bắt đầu yêu cầu OAuth, rồi để người dùng hoàn tất đăng nhập và consent trên một thiết bị khác có trình duyệt phù hợp. Ví dụ, TV hiển thị mã ngắn để người dùng nhập trên điện thoại; CLI hiển thị URL và mã để người dùng mở trình duyệt trên laptop. Thiết bị ban đầu không cần thu thập mật khẩu hoặc mở một trình duyệt đầy đủ.

Luồng này được chuẩn hóa trong RFC 8628. Client nhận `device_code` để tiếp tục polling token endpoint và `user_code` để người dùng nhập tại verification URI. Hai mã có mục đích khác nhau: `device_code` là credential dùng giữa client và Authorization Server; `user_code` là mã ngắn để liên kết thao tác của người dùng trên thiết bị khác với yêu cầu đang chờ. Không được hiển thị hoặc gửi `device_code` cho người dùng.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Khi nào dùng Device Flow?

Device Flow phù hợp khi thiết bị khởi tạo yêu cầu không có trải nghiệm nhập liệu hoặc trình duyệt đủ thuận tiện để người dùng đăng nhập trực tiếp. Một số ví dụ:

- Smart TV hoặc thiết bị streaming cần liên kết tài khoản người dùng.
- CLI cần đăng nhập vào tài khoản cloud hoặc developer platform.
- Thiết bị IoT có màn hình nhỏ hoặc không có bàn phím.
- Thiết bị hội nghị, máy in hoặc thiết bị dùng chung cần được người dùng quản lý từ trình duyệt khác.

Device Flow không phải lựa chọn thay thế mặc định cho Authorization Code + PKCE trên ứng dụng web hoặc mobile có thể mở trình duyệt hệ thống và nhận callback an toàn. Nếu client có khả năng thực hiện luồng tương tác thông thường, nên ưu tiên Authorization Code Flow. Device Flow được thiết kế cho tình huống nhập liệu hạn chế và cần đánh giá riêng nguy cơ người dùng nhập mã trên sai trang.

## 2. Các thành phần và hai loại mã

Device Flow có ba vai trò chính:

| Thành phần | Trách nhiệm |
|---|---|
| Device client | Bắt đầu device authorization request, hiển thị URL và user code, polling token endpoint, lưu token nếu được cấp. |
| Authorization Server (AS) | Phát hành device code và user code, xác thực người dùng, hiển thị thông tin client/quyền, xử lý consent, liên kết thao tác người dùng với giao dịch đang chờ và cấp token. |
| Người dùng trên thiết bị khác | Mở verification URI, nhập user code nếu cần, xác minh đúng thiết bị/client và chấp thuận hoặc từ chối yêu cầu. |

Hai mã quan trọng:

- **`device_code`:** mã có entropy cao do AS tạo, đại diện cho giao dịch thiết bị. Client giữ kín và gửi đến token endpoint khi polling. Đây là bí mật; không hiển thị, ghi log hoặc đưa vào URL người dùng truy cập.
- **`user_code`:** mã ngắn, dễ nhập bằng tay, giúp AS tìm yêu cầu thiết bị đang chờ. Mã này được hiển thị trên thiết bị ban đầu và nhập trên thiết bị có trình duyệt. Vì mã ngắn hơn nên cần thời hạn ngắn, giới hạn lần thử và chống dò mã.

AS thường trả thêm:

- `verification_uri`: URL mà người dùng cần mở.
- `verification_uri_complete`: URL có thể đã chứa user code, cho phép thiết bị khác mở trang xác nhận thuận tiện hơn nếu AS hỗ trợ.
- `expires_in`: thời gian hiệu lực của device code và user code.
- `interval`: khoảng thời gian tối thiểu giữa các lần polling token endpoint.

Không được nhầm `verification_uri_complete` với một redirect URI của OAuth Authorization Code Flow. Đây là địa chỉ để người dùng hoàn tất thao tác trên AS; thiết bị ban đầu vẫn polling token endpoint để biết kết quả.

## 3. Quy trình Device Authorization Grant

Luồng tổng quát theo RFC 8628:

1. Thiết bị yêu cầu device authorization tại device authorization endpoint, gửi `client_id` và scope cần thiết.
2. AS xác minh client registration/chính sách và trả `device_code`, `user_code`, `verification_uri`, có thể có `verification_uri_complete`, `expires_in` và `interval`.
3. Thiết bị hiển thị rõ URL, user code, thời hạn và hướng dẫn cho người dùng. Có thể hiển thị QR code trỏ đến `verification_uri_complete` nếu được hỗ trợ.
4. Người dùng dùng điện thoại/laptop mở verification URI, đăng nhập tại AS nếu chưa có phiên và nhập user code.
5. AS hiển thị danh tính ứng dụng/thiết bị và quyền mà client yêu cầu; người dùng xác nhận đúng yêu cầu rồi approve hoặc deny.
6. Trong lúc đó, thiết bị ban đầu polling token endpoint theo `interval`.
7. Trước khi người dùng hoàn tất, AS trả `authorization_pending`; client tiếp tục đợi và polling theo đúng khoảng thời gian.
8. Khi người dùng chấp thuận, AS trả access token và các token khác theo chính sách/grant; nếu người dùng từ chối, AS trả `access_denied`.
9. Nếu hết thời hạn, AS trả `expired_token`; client dừng polling và khởi tạo giao dịch mới khi người dùng yêu cầu.

```mermaid
sequenceDiagram
    participant D as Device / CLI
    participant AS as Authorization Server
    actor U as Người dùng
    participant B as Browser trên thiết bị khác
    D->>AS: POST device authorization (client_id, scope)
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Hiển thị URL + user_code + thời hạn
    U->>B: Mở verification_uri
    B->>AS: Truy cập trang xác nhận
    AS->>U: Đăng nhập nếu cần; hiển thị client và quyền
    U->>AS: Nhập user_code và approve/deny
    loop Poll theo interval
        D->>AS: POST token (device_code)
        alt Chưa hoàn tất
            AS-->>D: authorization_pending
        else Được chấp thuận
            AS-->>D: access_token (+ token theo chính sách)
        else Bị từ chối
            AS-->>D: access_denied
        else Hết hạn
            AS-->>D: expired_token
        end
    end
```

## 4. Ví dụ device authorization request

Thiết bị gửi request đến endpoint do AS công bố qua HTTPS:

```http
POST /oauth/device_authorization HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

client_id=tv-client&scope=openid%20profile%20streaming.play
```

Tên endpoint thực tế được lấy từ metadata/configuration của AS. RFC 8628 định nghĩa Device Authorization Endpoint; không tự giả định mọi nhà cung cấp dùng cùng một path.

Ví dụ phản hồi thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "device_code": "GmRhmhcxhwAzkoEqiMEg_DnyEysNkuNhszIySk9eS",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://login.example.test/device",
  "verification_uri_complete": "https://login.example.test/device?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

Đây là dữ liệu minh họa. Client cần:

- Giữ `device_code` trong bộ nhớ hoặc kho bí mật phù hợp, gắn với đúng giao dịch và không hiển thị nó.
- Hiển thị `user_code` chính xác, dễ đọc và có phân tách ký tự dễ nhập.
- Hiển thị thời hạn để người dùng biết khi nào cần bắt đầu lại.
- Hiển thị domain/hostname verification URI rõ ràng, tránh rút gọn hoặc che khuất tên miền.
- Không tự thêm tham số hoặc chuyển URL verification sang domain khác.

## 5. Người dùng hoàn tất trên thiết bị khác

Khi người dùng mở verification URI, AS cần bảo đảm trang xác nhận có thể xác định đúng yêu cầu thiết bị và người dùng đang thao tác.

Quy trình phía AS nên:

1. Dùng HTTPS và domain xác thực quen thuộc, có thể nhận biết.
2. Yêu cầu người dùng đăng nhập nếu phiên OP/AS chưa hợp lệ.
3. Nhận `user_code`, kiểm tra định dạng, thời hạn, số lần thử và trạng thái giao dịch.
4. Hiển thị tên ứng dụng/client và thông tin thiết bị đủ để người dùng phân biệt yêu cầu, ví dụ “TV phòng khách” hoặc “CLI trên máy phát triển”.
5. Hiển thị các quyền/scope đang được yêu cầu bằng ngôn ngữ người dùng hiểu được.
6. Yêu cầu xác nhận rõ ràng; không tự approve chỉ vì user code đúng.
7. Nếu người dùng từ chối, đánh dấu giao dịch bị từ chối và token endpoint phải trả lỗi tương ứng.
8. Nếu người dùng chấp thuận, gắn quyết định với đúng device authorization transaction và chỉ cấp token theo scope đã được duyệt.

Thiết bị ban đầu không nên được coi là đã đăng nhập chỉ vì người dùng mở trang verification. Chỉ sau khi polling nhận token thành công và client xử lý phản hồi đúng, thiết bị mới có thể hoàn tất trạng thái đăng nhập/ủy quyền của mình.

## 6. User code và verification URI cần được trình bày an toàn

User code ngắn và dễ nhập, nhưng điều đó khiến nó có entropy thấp hơn device code. Kẻ tấn công có thể thử đoán user code, gửi mã ngẫu nhiên cho người dùng hoặc lừa người dùng xác nhận một yêu cầu không phải của họ.

Trên thiết bị ban đầu, nên hiển thị:

- Tên ứng dụng và lý do cần liên kết tài khoản.
- Verification URI đầy đủ với domain rõ ràng.
- User code được phân tách dễ đọc, không nhầm `O` với `0`, `I` với `1` nếu có thể.
- Thời gian còn hiệu lực hoặc thời điểm hết hạn.
- Hướng dẫn người dùng chỉ nhập mã trên domain chính thức và kiểm tra tên client/thiết bị trước khi approve.
- Cảnh báo không đọc user code cho người lạ hoặc nhập mã theo yêu cầu từ cuộc gọi/tin nhắn không mong đợi.

QR code có thể giảm lỗi nhập tay, nhưng QR cũng phải trỏ đến domain chính thức. Client không được dùng URL rút gọn hoặc domain trung gian không rõ chủ sở hữu.

## 7. Polling token endpoint đúng cách

Thiết bị polling token endpoint bằng `device_code` và grant type của Device Authorization Grant:

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&device_code=<device_code>&client_id=tv-client
```

Client cần tuân thủ `interval` mà AS trả về. Nếu không có `interval`, RFC 8628 quy định client dùng mặc định 5 giây. Client không được polling nhanh hơn khoảng thời gian cho phép.

Các phản hồi quan trọng:

| Lỗi/response | Ý nghĩa | Hành vi client |
|---|---|---|
| `authorization_pending` | Người dùng chưa hoàn tất xác nhận | Chờ ít nhất `interval` rồi polling lại. |
| `slow_down` | Client polling quá nhanh hoặc AS yêu cầu giảm tốc độ | Tăng khoảng chờ thêm ít nhất 5 giây cho các lần polling tiếp theo. |
| `access_denied` | Người dùng từ chối yêu cầu | Dừng polling, thông báo bị từ chối và không tiếp tục dùng giao dịch. |
| `expired_token` | Device code đã hết hạn | Dừng polling; chỉ bắt đầu giao dịch mới theo hành động rõ ràng của người dùng. |
| `authorization_declined` hoặc lỗi provider-specific | AS/provider báo trạng thái từ chối theo profile riêng | Xử lý theo tài liệu provider, không tự coi là thành công. |
| Lỗi mạng/tạm thời | Chưa biết giao dịch hoàn tất hay chưa | Retry có giới hạn, backoff phù hợp và vẫn tôn trọng interval; tránh tạo nhiều giao dịch song song. |

Ví dụ phản hồi đang chờ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "authorization_pending"
}
```

Nếu nhận `slow_down`, client phải tăng interval tối thiểu 5 giây so với khoảng thời gian đang dùng và tiếp tục giữ khoảng chờ mới cho các lần polling tiếp theo. Không reset về interval ban đầu sau mỗi lần thành công hoặc lỗi mạng.

### Pseudocode polling

```text
interval = response.interval or 5 seconds
deadline = now + response.expires_in

while now < deadline:
    wait(interval)
    result = POST token endpoint with device_code

    if result contains access_token:
        securely store tokens
        stop
    if error == authorization_pending:
        continue
    if error == slow_down:
        interval = interval + 5 seconds
        continue
    if error == access_denied or error == expired_token:
        stop and show final status
    if transient network error:
        retry with bounded backoff, never faster than interval

stop when deadline is reached
```

Pseudocode chỉ mô tả hành vi; client phải xử lý clock skew, timeout, hủy thao tác và trạng thái không xác định theo thư viện/transport thực tế. Khi người dùng hủy trên thiết bị ban đầu, client nên dừng polling ngay.

## 8. Bảo vệ device code và token

`device_code` là bí mật liên kết client với giao dịch đang chờ. Nếu bị lộ, kẻ tấn công có thể polling thay client hoặc gây nhầm lẫn trạng thái. Access token và refresh token sau khi cấp còn nhạy cảm hơn vì có thể cấp quyền truy cập tài nguyên.

Các nguyên tắc:

- Không hiển thị `device_code` trên màn hình, QR hoặc log.
- Không đưa `device_code` vào analytics, crash report, URL hoặc telemetry.
- Không ghi token endpoint request body nguyên vẹn.
- Gắn device code với đúng client và giao dịch; kiểm tra client authentication khi client là confidential theo cấu hình.
- Dùng TLS cho device authorization endpoint, token endpoint và verification URI.
- Xóa device code và trạng thái giao dịch sau khi hoàn tất, bị từ chối hoặc hết hạn.
- Lưu token theo khả năng bảo vệ của thiết bị; trên thiết bị dùng chung, cân nhắc không lưu refresh token dài hạn.
- Khi logout hoặc unlink thiết bị, xử lý phiên, refresh token và grant theo chính sách thu hồi.

Không nhầm `user_code` và `device_code`: user code được hiển thị cho người dùng và có thể được nhập trên browser; device code chỉ dùng giữa client và token endpoint.

## 9. Chống phishing và device authorization abuse

Device Flow có rủi ro đặc thù: kẻ tấn công có thể yêu cầu nạn nhân nhập user code của một giao dịch do kẻ tấn công tạo, khiến nạn nhân vô tình cấp quyền cho thiết bị khác. Đây là dạng tấn công thường được mô tả là device code phishing hoặc user-code phishing.

### Biện pháp ở Authorization Server

- User code có thời hạn ngắn và được sinh đủ ngẫu nhiên trong không gian mã được phép.
- Giới hạn số lần thử trên mỗi IP, tài khoản, user code và thiết bị; thêm delay/lockout hợp lý để chống brute force.
- Không tiết lộ qua lỗi rằng một user code cụ thể có tồn tại hay không.
- Khi người dùng nhập mã, hiển thị client name, logo đã xác minh, thông tin thiết bị, thời điểm yêu cầu và scope.
- Với quyền nhạy cảm, yêu cầu xác thực tăng cường hoặc xác nhận bổ sung.
- Chỉ chấp thuận sau hành động rõ ràng của người dùng; không auto-approve do phiên đăng nhập đã tồn tại.
- Hủy giao dịch nếu user code bị nhập quá nhiều lần hoặc có dấu hiệu bất thường.

### Biện pháp ở client/device

- Hiển thị domain verification rõ ràng và hướng dẫn người dùng không nhập mã vào trang lạ.
- Nêu lý do liên kết tài khoản và loại dữ liệu/tính năng cần truy cập.
- Không tự động tạo giao dịch mới liên tục khi giao dịch trước hết hạn.
- Không đọc user code qua điện thoại/chat cho người yêu cầu không xác minh được.
- Cung cấp cách hủy yêu cầu và thông báo rõ khi người dùng từ chối hoặc hết hạn.

### Biện pháp ở người dùng

Người dùng nên kiểm tra tên ứng dụng/thiết bị và quyền hiển thị trên trang xác nhận. Nếu họ đang đăng nhập TV của mình nhưng trang xác nhận lại hiển thị một CLI hoặc thiết bị không quen thuộc, không được approve. Một mã đúng định dạng không chứng minh yêu cầu đó thuộc thiết bị người dùng đang cầm.

## 10. Consent và scope trong Device Flow

Device Flow không tự động cấp toàn bộ quyền của tài khoản. Client yêu cầu scope ở device authorization request; AS áp dụng policy, consent hiện có và quyền của người dùng để quyết định tập quyền thực tế.

- Chỉ yêu cầu scope cần thiết cho tính năng trên thiết bị.
- Hiển thị các quyền bằng ngôn ngữ dễ hiểu trên verification page.
- Người dùng có thể từ chối toàn bộ yêu cầu.
- Nếu chỉ một phần quyền được chấp thuận, token response và quyền thực tế phải theo khả năng/profile của AS; client không được giả định mọi scope yêu cầu đều đã được cấp.
- Khi cần thêm scope sau này, client phải khởi tạo authorization request phù hợp; device code cũ không tự mở rộng quyền.

Với OIDC, nếu client yêu cầu xác thực người dùng, scope cần có `openid`; ID token chỉ được xử lý theo OIDC sau khi xác minh đầy đủ. Device Flow là grant OAuth; việc có OIDC identity response phụ thuộc AS và client hỗ trợ profile tương ứng.

## 11. Public client và confidential client

Thiết bị/CLI có thể là public client nếu không thể giữ bí mật client credential. Public client vẫn phải được đăng ký và ràng buộc với `client_id`; không nhúng một `client_secret` tĩnh vào firmware, ứng dụng TV hoặc binary CLI phân phối rộng.

Confidential client có thể xác thực tại token endpoint bằng phương thức đã đăng ký. Device Flow không miễn trừ yêu cầu xác thực client nếu client thuộc loại confidential và Authorization Server yêu cầu. Credential có thể là private-key assertion, mTLS hoặc secret được bảo vệ phù hợp với threat model.

Không được dùng Device Flow để che giấu một client secret đã nhúng trong ứng dụng public. Nếu thiết bị có phần cứng bảo mật hoặc danh tính workload, hãy đánh giá mô hình credential riêng và không giả định mọi thiết bị có thể bảo vệ khóa giống nhau.

## 12. Lỗi thường gặp

- **Hiển thị device code thay vì user code:** lộ credential dùng để polling; chỉ hiển thị user code.
- **Polling liên tục:** vi phạm interval, gây tải và có thể bị AS trả `slow_down`; phải chờ đúng khoảng thời gian.
- **Không tăng interval sau `slow_down`:** tiếp tục bị giới hạn hoặc tạo tải không cần thiết.
- **Không dừng khi `access_denied` hoặc `expired_token`:** giao dịch đã kết thúc; phải dừng và thông báo.
- **Không kiểm tra client/device trên trang xác nhận:** người dùng có thể approve yêu cầu do kẻ tấn công tạo.
- **Cho rằng user code đúng nghĩa là thiết bị đáng tin:** mã chỉ liên kết giao dịch; người dùng vẫn phải xác minh client và quyền.
- **Dùng QR đến domain rút gọn:** che giấu đích thực, tăng nguy cơ phishing.
- **Nhúng client secret trong firmware/CLI public:** secret có thể bị trích xuất và dùng mạo danh client.
- **Ghi device code hoặc token vào log:** tạo đường rò rỉ credential.
- **Cấp mọi scope đã yêu cầu mà không consent:** vi phạm chính sách quyền và tăng blast radius.
- **Dùng Device Flow cho SPA/mobile có browser đầy đủ:** tạo trải nghiệm kém và không tận dụng Authorization Code + PKCE.

## 13. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Device authorization hợp lệ | AS trả device_code, user_code, verification_uri, expires_in và interval. |
| Người dùng chưa hoàn tất | Token endpoint trả `authorization_pending`; client chờ theo interval. |
| Client polling quá nhanh | AS trả `slow_down`; client tăng interval ít nhất 5 giây. |
| Người dùng approve | Token endpoint cấp token theo scope/grant được duyệt. |
| Người dùng deny | Client nhận `access_denied`, dừng polling và không tạo phiên. |
| Device code hết hạn | Client nhận `expired_token`, dừng giao dịch. |
| User code sai | AS từ chối, áp dụng rate limit và không tiết lộ trạng thái mã hợp lệ khác. |
| Nhập user code quá nhiều lần | AS giới hạn/throttle theo chính sách. |
| Người dùng thấy client name không quen | Người dùng có thể từ chối; client nhận trạng thái từ chối. |
| QR code trỏ đến domain không được tin cậy | Kiểm thử thất bại; client không được phát hành QR đó. |
| Device code xuất hiện trong log | Kiểm thử bảo mật thất bại; log phải redaction. |
| Public client không có secret | Luồng hoạt động theo đăng ký public client; không yêu cầu secret nhúng. |
| Confidential client không xác thực | Token endpoint từ chối theo chính sách client authentication. |
| Client bị ngắt kết nối hoặc người dùng hủy | Client dừng polling và xóa trạng thái giao dịch cục bộ. |

## 14. Ghi nhớ

Device Authorization Grant cho phép thiết bị có nhập liệu hạn chế bắt đầu OAuth request và để người dùng hoàn tất xác thực/consent trên một thiết bị khác. AS trả `device_code` bí mật cho client, `user_code` để người dùng nhập, `verification_uri`, thời hạn và polling interval. Thiết bị giữ kín device code, hiển thị user code cùng domain và thông tin yêu cầu, rồi polling token endpoint theo interval. `authorization_pending` nghĩa là chờ; `slow_down` yêu cầu tăng thời gian chờ ít nhất 5 giây; `access_denied` và `expired_token` yêu cầu dừng. Trang xác nhận cần hiển thị client và scope rõ ràng để chống device-code phishing. Dùng Device Flow cho TV, CLI và thiết bị nhập liệu hạn chế; ưu tiên Authorization Code + PKCE cho ứng dụng có trình duyệt tương tác phù hợp.

## Tài liệu chuẩn tham khảo

- RFC 8628 — *OAuth 2.0 Device Authorization Grant*.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- OpenID Connect Core 1.0 — ID Token, scope `openid` và xác minh kết quả xác thực.
