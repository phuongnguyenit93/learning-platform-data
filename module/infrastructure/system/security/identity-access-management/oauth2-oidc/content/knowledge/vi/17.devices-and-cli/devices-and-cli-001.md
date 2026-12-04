# Device Authorization Grant và trường hợp thiết bị hạn chế nhập liệu

Device Authorization Grant là một luồng OAuth 2.0 dành cho thiết bị có khả năng hiển thị thông tin nhưng khó nhập liệu hoặc không thuận tiện để mở trình duyệt, chẳng hạn TV, thiết bị IoT, máy chơi game và một số công cụ dòng lệnh (CLI). Thiết bị khởi tạo yêu cầu ủy quyền, hiển thị một địa chỉ xác minh cùng mã người dùng ngắn; người dùng dùng điện thoại hoặc máy tính khác để đăng nhập, nhập mã và chấp thuận quyền. Trong lúc đó, thiết bị chờ bằng cách polling token endpoint theo khoảng thời gian được chỉ định.

Luồng này được định nghĩa trong RFC 8628. Nó giải quyết bài toán trải nghiệm trên thiết bị hạn chế nhập liệu mà không yêu cầu người dùng gõ mật khẩu trực tiếp vào TV hoặc thiết bị nhỏ. Cần phân biệt `device_code` do thiết bị giữ để polling với `user_code` hiển thị cho người dùng nhập trên thiết bị thứ hai. Hai mã có vai trò và mức độ nhạy cảm khác nhau; client phải bảo vệ chúng, giới hạn thời gian chờ và xử lý đúng trạng thái chấp thuận hoặc từ chối.

## 1. Khi nào dùng Device Authorization Grant?

Luồng này phù hợp khi thiết bị cần truy cập tài nguyên được bảo vệ nhưng không có trải nghiệm nhập thông tin xác thực tốt. Ví dụ:

- **Smart TV:** người dùng muốn đăng nhập ứng dụng xem video nhưng điều khiển từ xa khó nhập email và mật khẩu.
- **Thiết bị phát trực tuyến hoặc máy chơi game:** thiết bị hiển thị mã; người dùng dùng điện thoại để xác nhận.
- **CLI:** công cụ dòng lệnh chạy trên máy chủ hoặc terminal không có trình duyệt tương tác thuận tiện; người dùng xác thực trên một thiết bị khác.
- **Thiết bị IoT:** màn hình nhỏ hoặc bàn phím hạn chế, nhưng cần được người dùng cấp quyền truy cập dịch vụ.

Không nên chọn luồng này chỉ vì nó dễ triển khai. Nếu ứng dụng có thể dùng Authorization Code Flow với PKCE qua trình duyệt hệ thống theo cách an toàn và thuận tiện, hãy cân nhắc luồng đó. Device Authorization Grant dành cho tình huống thiết bị không thuận tiện hoặc không có khả năng hoàn tất tương tác xác thực trực tiếp.

Đây là luồng OAuth 2.0 để lấy quyền truy cập. Nếu client yêu cầu scope `openid` và OP hỗ trợ OIDC Device Authorization Flow, phản hồi token có thể bao gồm ID token; client phải xác minh ID token theo quy tắc OIDC trước khi sử dụng. Access token dùng để gọi API, còn ID token dùng cho client xác minh kết quả xác thực; không dùng ID token thay access token.

## 2. Các thành phần và mã trong luồng

| Thành phần | Ai tạo hoặc giữ? | Vai trò | Mức độ cần bảo vệ |
|---|---|---|---|
| `device_code` | Authorization server cấp; thiết bị giữ. | Đại diện cho yêu cầu ủy quyền đang chờ; thiết bị gửi mã này khi polling token endpoint. | Bí mật nhạy cảm. Không hiển thị cho người dùng, không ghi log hoặc đưa vào URL. |
| `user_code` | Authorization server cấp; thiết bị hiển thị và người dùng nhập. | Ghép thao tác xác nhận trên trình duyệt với yêu cầu của thiết bị. | Phải bảo vệ khỏi lộ lọt và đoán mã; có thời hạn ngắn, giới hạn thử sai. |
| `verification_uri` | Authorization server trả về. | Trang chính thức để người dùng đăng nhập và nhập user code. | Hiển thị chính xác, dùng HTTPS và không thay bằng URL tùy ý. |
| `verification_uri_complete` | Có thể được authorization server trả về. | URI xác minh đã bao gồm user code, tiện mở bằng QR code hoặc liên kết. | Xem như chứa user code; không gửi đến domain ngoài dự kiến hoặc ghi vào log. |
| `interval` | Authorization server có thể trả về. | Khoảng thời gian tối thiểu giữa các lần polling token endpoint, tính bằng giây. | Client phải tuân thủ; nếu không có giá trị, mặc định theo RFC là 5 giây. |
| `expires_in` | Authorization server trả về. | Thời gian yêu cầu thiết bị còn hiệu lực, tính bằng giây. | Client phải dừng khi hết hạn; không tiếp tục polling vô hạn. |

`device_code` và `user_code` không thể thay thế nhau. `device_code` là giá trị thiết bị gửi đến token endpoint; `user_code` là mã ngắn để người dùng nhập tại trang xác minh. Không yêu cầu người dùng nhập `device_code` và không gửi `user_code` làm credential tại token endpoint.

## 3. Trình tự Device Authorization Grant

Luồng gồm hai nhánh diễn ra đồng thời: người dùng xác thực/chấp thuận trên thiết bị thứ hai, còn thiết bị ban đầu polling để biết yêu cầu đã hoàn tất chưa.

1. Thiết bị gửi yêu cầu đến device authorization endpoint của authorization server, gồm `client_id` và scope cần thiết.
2. Authorization server xác minh client theo loại client và chính sách, sau đó trả `device_code`, `user_code`, `verification_uri`, `expires_in` và có thể có `interval`/`verification_uri_complete`.
3. Thiết bị hiển thị `verification_uri` và `user_code`; có thể hiển thị QR code trỏ đến `verification_uri_complete` nếu được hỗ trợ.
4. Người dùng mở trang xác minh trên điện thoại hoặc máy tính, đăng nhập với OP, nhập user code nếu trang chưa tự điền mã và xem thông tin yêu cầu.
5. OP hiển thị ứng dụng/client và quyền được yêu cầu, rồi yêu cầu người dùng chấp thuận hoặc từ chối theo chính sách consent.
6. Trong lúc chờ, thiết bị polling token endpoint bằng `device_code` theo `interval`.
7. Nếu người dùng chấp thuận và mọi kiểm tra hợp lệ, authorization server trả token. Nếu đang chờ, bị từ chối hoặc hết hạn, server trả mã lỗi tương ứng.
8. Thiết bị dừng polling, lưu token an toàn nếu thành công hoặc kết thúc giao dịch nếu bị từ chối/hết hạn.

```mermaid
sequenceDiagram
    participant D as TV / CLI / Device
    participant AS as Authorization Server
    participant U as Phone / Browser
    D->>AS: Device authorization request (client_id, scope)
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>D: Hiển thị URL và user_code / QR
    U->>AS: Mở verification_uri, đăng nhập
    U->>AS: Nhập user_code và xem yêu cầu
    AS-->>U: Hiển thị client, scope và consent
    U->>AS: Chấp thuận hoặc từ chối
    loop Theo interval đến khi hoàn tất/hết hạn
        D->>AS: Poll token endpoint bằng device_code
        alt Chưa có quyết định
            AS-->>D: authorization_pending
        else Poll quá nhanh
            AS-->>D: slow_down
        else Đã chấp thuận
            AS-->>D: access_token (và token khác nếu được cấp)
        else Từ chối hoặc hết hạn
            AS-->>D: access_denied hoặc expired_token
        end
    end
```

Thiết bị ban đầu không cần mở trình duyệt hoặc nhận redirect callback. Người dùng thực hiện đăng nhập ở user-agent của thiết bị thứ hai; thiết bị ban đầu chỉ chờ kết quả qua token endpoint.

## 4. Gửi device authorization request

Client gọi device authorization endpoint được công bố bởi authorization server. Endpoint chính xác do metadata hoặc cấu hình nhà cung cấp chỉ định; không tự suy ra URL từ tên miền người dùng nhập.

Ví dụ yêu cầu:

```http
POST /device_authorization HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

client_id=tv-app&
scope=openid%20profile%20video.read
```

Confidential client còn phải xác thực theo phương thức đã đăng ký. Public client như ứng dụng TV phân phối rộng không được nhúng client secret dùng chung; nó dùng `client_id` và dựa vào ràng buộc `device_code` với yêu cầu của client. Device Authorization Grant không biến một public client thành confidential client.

Ví dụ phản hồi:

```json
{
  "device_code": "DEVICE_CODE_SECRET_VALUE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://id.example.com/activate",
  "verification_uri_complete": "https://id.example.com/activate?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

Các giá trị là minh họa. Client cần kiểm tra cấu trúc và kiểu dữ liệu phản hồi, dùng đúng URI được authorization server trả về, bắt đầu bộ đếm hết hạn và lên lịch polling theo interval. Nếu `verification_uri_complete` không được trả về, hiển thị `verification_uri` cùng `user_code` để người dùng nhập thủ công.

### Hiển thị thông tin cho người dùng

Màn hình thiết bị nên hiển thị:

- Địa chỉ xác minh chính thức, dễ đọc và có HTTPS.
- User code với cách trình bày dễ nhập, tránh nhầm ký tự.
- Thời hạn hoặc thông báo mã sẽ hết hạn sau một khoảng thời gian.
- Hướng dẫn người dùng chỉ nhập mã khi chính họ vừa khởi tạo đăng nhập trên thiết bị này.
- Cách hủy hoặc bắt đầu lại nếu mã hết hạn.

Không yêu cầu người dùng nhập mật khẩu trực tiếp vào TV/CLI/IoT. Không thay `verification_uri` bằng URL rút gọn hoặc domain không thuộc OP nếu chưa có quy trình tin cậy và xác minh rõ ràng.

## 5. Polling token endpoint và xử lý trạng thái

Thiết bị gửi yêu cầu đến token endpoint với grant type riêng của Device Authorization Grant:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&
device_code=DEVICE_CODE_SECRET_VALUE&
client_id=tv-app
```

Confidential client phải xác thực tại token endpoint theo phương thức đã đăng ký. Public client không gửi secret giả hoặc secret nhúng trong ứng dụng. Tất cả request phải đi qua TLS.

Client phải tuân thủ polling interval:

- Nếu authorization server trả `interval`, không polling nhanh hơn khoảng đó.
- Nếu không trả `interval`, RFC 8628 quy định client mặc định chờ ít nhất 5 giây giữa các lần polling.
- Khi nhận `authorization_pending`, tiếp tục chờ interval rồi polling lại.
- Khi nhận `slow_down`, tăng khoảng chờ ít nhất 5 giây cho các lần polling tiếp theo; không giảm lại trong cùng giao dịch.
- Khi nhận `access_denied`, dừng polling và thông báo người dùng đã từ chối.
- Khi nhận `expired_token`, dừng polling; yêu cầu thiết bị khởi tạo một giao dịch mới nếu người dùng vẫn muốn tiếp tục.

Không polling liên tục trong vòng lặp nhanh, không tạo nhiều polling worker cho cùng một device code và không tiếp tục sau khi giao dịch đã hoàn tất. Lỗi mạng tạm thời cần được xử lý bằng backoff có giới hạn, đồng thời vẫn tuân thủ thời hạn `expires_in` và interval. Khi hết thời hạn, client phải dừng dù chưa nhận được quyết định.

Ví dụ logic:

```text
interval = response.interval if present else 5 seconds
deadline = now + response.expires_in

while now < deadline:
    wait(interval)
    result = poll_token_endpoint(device_code)

    if result is success:
        store_tokens_securely(result)
        stop
    if result.error == "authorization_pending":
        continue
    if result.error == "slow_down":
        interval = interval + 5 seconds
        continue
    if result.error in ["access_denied", "expired_token"]:
        show_terminal_result(result.error)
        stop
    handle_other_error_with_bounded_backoff()

show_expired_message()
```

Đây là giả mã minh họa. Client cần tính thời hạn bằng đồng hồ đơn điệu (monotonic clock) nếu nền tảng hỗ trợ để tránh thay đổi giờ hệ thống làm sai bộ đếm. Không đưa `device_code` vào log khi ghi nhận lỗi polling.

## 6. Consent và xác nhận đúng thiết bị

Người dùng có thể nhập user code mà không nhận ra yêu cầu đến từ thiết bị nào. Đây là điểm rủi ro quan trọng của Device Authorization Grant. Kẻ tấn công có thể khởi tạo một giao dịch trên thiết bị của mình rồi lừa nạn nhân nhập user code vào trang xác minh; nếu nạn nhân chấp thuận, thiết bị của kẻ tấn công có thể nhận token.

Authorization server nên giúp người dùng nhận diện yêu cầu trước khi chấp thuận:

- Hiển thị tên client đã đăng ký, biểu tượng hoặc thông tin nhà phát hành đã xác minh.
- Mô tả quyền/scope được yêu cầu bằng ngôn ngữ dễ hiểu.
- Cho người dùng biết đây là yêu cầu liên kết một thiết bị hoặc phiên ứng dụng.
- Yêu cầu xác nhận rõ ràng trước khi cấp quyền, nhất là với quyền nhạy cảm.
- Áp dụng consent theo chính sách, ghi nhận quyết định và cho phép thu hồi grant khi phù hợp.

Client nên hiển thị tên ứng dụng nhất quán với client registration và không gây hiểu nhầm rằng user code là thao tác đăng nhập của OP. Người dùng chỉ nên nhập code khi họ vừa yêu cầu đăng nhập trên thiết bị đang cầm/đang sử dụng và nhận diện được ứng dụng đang yêu cầu quyền.

Consent không nên bị gộp thành một nút chấp thuận chung cho quyền không cần thiết. Yêu cầu scope tối thiểu; nếu người dùng từ chối, dừng giao dịch và không lặp yêu cầu liên tục để gây áp lực.

## 7. Rủi ro bảo mật và biện pháp phòng vệ

| Rủi ro | Cách khai thác hoặc hậu quả | Biện pháp phòng vệ |
|---|---|---|
| Phishing user code | Kẻ tấn công lừa người dùng nhập code cho thiết bị của kẻ tấn công. | Hiển thị client và scope rõ ràng tại trang consent; hướng dẫn chỉ nhập code do chính người dùng vừa yêu cầu. |
| Đoán user code | Kẻ tấn công thử nhiều mã tại verification page. | User code đủ ngẫu nhiên, thời hạn ngắn, rate limit, khóa/chặn thử sai và giám sát bất thường. |
| Rò rỉ `device_code` | Bên khác lấy được mã polling và có thể cố đổi token cho giao dịch đang chờ. | Giữ mã trong bộ nhớ/kho an toàn, TLS, không log, giới hạn thời gian và ràng buộc với client. |
| Rò rỉ `user_code` | Người khác có thể nhập mã trước chủ thiết bị hoặc lừa người dùng chấp thuận nhầm. | Không chia sẻ mã công khai, thời hạn ngắn, rate limit và xác nhận thông tin client/scope. |
| Polling quá nhanh | Tạo tải lớn hoặc gây từ chối dịch vụ cho token endpoint. | Tuân thủ `interval`, xử lý `slow_down`, backoff và chỉ có một poller cho mỗi giao dịch. |
| QR code giả hoặc URI giả | Người dùng bị chuyển đến trang xác minh giả mạo. | Dùng đúng `verification_uri` từ OP tin cậy, hiển thị domain rõ, HTTPS và tránh URL rút gọn không kiểm soát. |
| Token lưu không an toàn | Token bị lấy từ log, file cấu hình hoặc bộ nhớ thiết bị. | Secure storage, quyền truy cập tối thiểu, mã hóa phù hợp, rotation/revocation và xóa khi logout. |
| Giao dịch tồn tại quá lâu | Mã bị sử dụng sau thời điểm người dùng không còn ý định đăng nhập. | `expires_in` ngắn theo chính sách, dừng polling khi hết hạn và không tái sử dụng code. |

Authorization server cần giới hạn tốc độ tạo device code, giới hạn số yêu cầu đang chờ theo client/IP hoặc danh tính phù hợp, chống dò user code và bảo đảm mỗi yêu cầu chỉ được xử lý theo trạng thái hợp lệ. Không dùng một mã user code quá ngắn hoặc dễ đoán; không cho phép vô hạn lần nhập sai.

## 8. Áp dụng cho TV, CLI và thiết bị IoT

### Smart TV và thiết bị giải trí

Thiết bị hiển thị URL và user code lớn, dễ đọc; có thể hiển thị QR để mở `verification_uri_complete`. Màn hình cần nêu rõ tên ứng dụng và thời gian còn lại. Sau khi được cấp quyền, TV lưu token bằng cơ chế lưu trữ bảo vệ của nền tảng nếu có; không ghi token vào log chẩn đoán hoặc file cấu hình dễ đọc.

### CLI

CLI có thể in URL và user code trong terminal rồi hướng dẫn người dùng mở trình duyệt trên cùng máy hoặc thiết bị khác. Không đưa `device_code` vào command-line argument, shell history hoặc output terminal. CLI nên có lệnh/luồng hủy, hiển thị thời hạn, dừng polling đúng lúc và lưu token trong credential store của hệ điều hành nếu có. Trên máy chủ dùng chung, không lưu token vào home directory có quyền đọc rộng.

### IoT và thiết bị hạn chế tài nguyên

Thiết bị IoT có thể có màn hình nhỏ hoặc không có màn hình. Nếu không thể hiển thị user code, thiết kế cần một kênh tương tác an toàn khác, chẳng hạn ứng dụng quản trị đã được xác thực có thể hiển thị yêu cầu thiết bị và hỗ trợ xác nhận. Không nên chuyển user code qua kênh không xác thực hoặc tự động chấp thuận chỉ vì thiết bị đã kết nối mạng.

Thiết bị nên lưu token trong secure element, TPM hoặc vùng lưu trữ được bảo vệ khi phần cứng hỗ trợ. Nếu không có phần cứng bảo vệ, giảm quyền, rút ngắn thời hạn token, hạn chế dữ liệu lưu và cung cấp khả năng thu hồi thiết bị từ tài khoản quản trị.

## 9. Token response và vòng đời sau khi được cấp

Khi người dùng chấp thuận, token endpoint có thể trả access token, thời hạn, scope và có thể refresh token. Nếu yêu cầu có scope `openid` và OP hỗ trợ OIDC, phản hồi cũng có thể chứa ID token.

Ví dụ:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "REFRESH_TOKEN_VALUE",
  "scope": "openid profile video.read",
  "id_token": "ID_TOKEN_VALUE"
}
```

Phản hồi thực tế phụ thuộc grant, client registration và chính sách OP. Client chỉ sử dụng scope thực tế được cấp; không giả định mọi scope yêu cầu đều được chấp thuận. Nếu có ID token, client xác minh chữ ký, issuer, audience, thời hạn và nonce nếu áp dụng trước khi dùng claim để tạo phiên hoặc hiển thị danh tính.

Access token được gửi đến resource server phù hợp với audience và quyền đã cấp. Refresh token phải được bảo vệ như credential có giá trị cao; tuân thủ rotation, expiration và reuse detection nếu OP hỗ trợ. Khi người dùng đăng xuất hoặc gỡ thiết bị, ứng dụng cần kết thúc phiên cục bộ, xóa token khỏi thiết bị và gọi revocation endpoint khi cần theo chính sách. Không coi việc xóa token ở thiết bị là đã thu hồi token ở authorization server.

## 10. Checklist triển khai

Trước khi triển khai Device Authorization Grant, hãy xác nhận:

1. Thiết bị thực sự có hạn chế nhập liệu hoặc không có user-agent thuận tiện; luồng được chọn phù hợp với trải nghiệm và mô hình đe dọa.
2. Client gọi đúng device authorization endpoint từ metadata/cấu hình tin cậy qua TLS.
3. `device_code` và `user_code` được phân biệt; device code không hiển thị hoặc ghi log, user code có thời hạn và giới hạn thử sai.
4. `verification_uri` được hiển thị chính xác; QR code chỉ dùng URI hoàn chỉnh do OP tin cậy trả về.
5. Màn hình xác minh hiển thị client và scope rõ ràng, yêu cầu consent/xác nhận có ý nghĩa.
6. Client polling theo `interval` hoặc mặc định 5 giây; xử lý `authorization_pending`, `slow_down`, `access_denied`, `expired_token` và lỗi mạng có giới hạn.
7. Polling dừng khi thành công, bị từ chối hoặc hết hạn; không có vòng lặp nhanh hay poller trùng.
8. Public client không nhúng client secret; confidential client xác thực theo phương thức đã đăng ký.
9. Token được lưu an toàn theo khả năng nền tảng; không xuất hiện trong terminal history, log, URL hoặc file không bảo vệ.
10. Scope tuân theo least privilege; client kiểm tra scope thực tế được cấp và xác minh ID token nếu dùng OIDC.
11. Có cách hủy yêu cầu, đăng xuất, xóa token và thu hồi grant/thiết bị khi cần.
12. Kiểm thử phishing user code, nhập sai nhiều lần, polling quá nhanh, mã hết hạn, người dùng từ chối, token rotation và thiết bị bị mất.

Device Authorization Grant cho phép thiết bị hạn chế nhập liệu nhận quyền truy cập mà không phải thu thập mật khẩu trực tiếp. Thiết bị giữ `device_code` để polling, người dùng dùng `user_code` trên một user-agent tin cậy để xác nhận, còn authorization server kiểm soát consent, thời hạn và tốc độ polling. Khi các mã được bảo vệ, người dùng nhận diện đúng client và token được quản lý theo vòng đời riêng, luồng này có thể hỗ trợ TV, CLI và IoT một cách an toàn.
