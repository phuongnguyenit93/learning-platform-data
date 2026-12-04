# `slow_down`, `access_denied` và `expired_token`

Trong OAuth 2.0 Device Authorization Grant, thiết bị hoặc ứng dụng CLI khởi tạo một giao dịch đăng nhập, hiển thị mã cho người dùng và chờ người dùng hoàn tất xác thực trên một thiết bị khác có trình duyệt. Trong lúc chờ, client gửi yêu cầu đến token endpoint để kiểm tra giao dịch. Authorization Server (AS) có thể trả `authorization_pending`, `slow_down`, `access_denied` hoặc `expired_token` để cho client biết nên tiếp tục chờ, giảm tần suất polling hay kết thúc giao dịch.

Ba lỗi `slow_down`, `access_denied` và `expired_token` có ý nghĩa và cách xử lý khác nhau. `slow_down` yêu cầu client tăng khoảng cách giữa các lần polling; `access_denied` cho biết người dùng hoặc chính sách đã từ chối yêu cầu; `expired_token` cho biết device code đã hết hạn. Client cần xử lý chúng theo trạng thái giao dịch, tránh polling quá mức, tránh hỏi người dùng lặp lại và không tái sử dụng device code đã hết hạn hoặc bị từ chối.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, luồng thiết bị giúp thiết bị hạn chế về giao diện, TV, CLI và công cụ dòng lệnh truy cập dịch vụ OAuth/OIDC mà không phải nhập credential trực tiếp trên thiết bị. Bài học tập trung vào phản hồi lỗi, chu kỳ polling, trạng thái giao dịch và phòng vệ. Các nguyên tắc áp dụng cho hệ thống nói chung, không phụ thuộc Java, Spring hay Spring Security.

## 1. Nhắc lại Device Authorization Grant

Device Authorization Grant (OAuth 2.0 Device Flow, RFC 8628) dành cho thiết bị hoặc ứng dụng khó nhập thông tin đăng nhập hoặc mở trình duyệt đầy đủ. Ví dụ: TV, thiết bị hội nghị, máy chơi game, CLI chạy trên máy chủ từ xa hoặc thiết bị IoT có màn hình/keyboard hạn chế.

Luồng có hai kênh:

- **Kênh thiết bị:** client nhận `device_code` và `user_code`, hiển thị hướng dẫn, sau đó polling token endpoint bằng `device_code`.
- **Kênh trình duyệt:** người dùng mở `verification_uri` trên điện thoại hoặc máy tính, nhập `user_code` nếu cần, đăng nhập và chấp thuận quyền.

AS liên kết hai kênh thông qua device code. Client không nhận mật khẩu của người dùng. Client chỉ nhận token sau khi AS xác nhận người dùng đã hoàn tất và chính sách cho phép.

```mermaid
sequenceDiagram
    participant D as Thiết bị / CLI
    participant AS as Authorization Server
    participant B as Trình duyệt người dùng
    D->>AS: Device authorization request
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D->>D: Hiển thị mã và hướng dẫn
    B->>AS: Mở verification_uri, nhập user_code
    AS->>B: Đăng nhập và consent
    loop Poll theo interval
        D->>AS: Token request với device_code
        AS-->>D: authorization_pending / slow_down / token response
    end
    AS-->>D: access_token sau khi hoàn tất
```

Device flow không yêu cầu thiết bị tự thu thập mật khẩu. Người dùng xác thực trực tiếp với AS trên một user-agent phù hợp. Client phải dùng HTTPS, bảo vệ `device_code` và tuân thủ thời gian polling do AS cung cấp.

## 2. Các giá trị trong Device Authorization Response

Sau khi client gửi device authorization request, AS trả về các trường quan trọng:

| Trường | Ý nghĩa | Cách client sử dụng |
|---|---|---|
| `device_code` | Mã bí mật đại diện cho giao dịch thiết bị | Lưu an toàn và gửi đến token endpoint; không hiển thị cho người dùng hoặc ghi log |
| `user_code` | Mã ngắn người dùng nhập trên trình duyệt | Hiển thị rõ ràng; không dùng nó thay cho `device_code` |
| `verification_uri` | Địa chỉ trang xác minh của AS | Hiển thị để người dùng mở trên thiết bị khác |
| `verification_uri_complete` | URI có thể đã chứa `user_code` để giảm thao tác nhập | Có thể hiển thị QR/link tiện lợi nếu AS cung cấp; vẫn cần kiểm tra domain và chống phishing |
| `expires_in` | Thời gian sống của device code, tính bằng giây | Đặt deadline cho giao dịch và dừng polling khi hết hạn |
| `interval` | Khoảng tối thiểu giữa các lần polling, tính bằng giây | Tuân thủ khoảng này; nếu thiếu, dùng mặc định 5 giây theo RFC 8628 |

`device_code` và `user_code` có vai trò khác nhau. `device_code` là credential của client để hỏi token endpoint; `user_code` là mã người dùng dùng để liên kết trình duyệt với yêu cầu đang chờ. Không hiển thị `device_code` trên màn hình, trong QR hoặc trong thông báo cho người dùng.

Ví dụ response minh họa:

```json
{
  "device_code": "DEVICE_CODE_SECRET_VALUE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://id.example.org/device",
  "verification_uri_complete": "https://id.example.org/device?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

Các giá trị trên là giả lập. Client phải lấy URI từ response của AS đã được cấu hình tin cậy, không tự dựng domain xác minh từ input người dùng hoặc từ một nguồn chưa xác minh.

## 3. Token polling và các trạng thái phản hồi

Sau khi hiển thị mã, client gửi token request với grant type của Device Authorization Grant và `device_code`. Client polling theo `interval` được AS trả về.

Ví dụ request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&
device_code=DEVICE_CODE_SECRET_VALUE&
client_id=tv-client
```

Client authentication bổ sung nếu được đăng ký cho loại client tương ứng. Không gửi `user_code` thay cho `device_code` đến token endpoint.

Trong lúc người dùng chưa hoàn tất, AS có thể trả:

| Error | Trạng thái | Hành động của client |
|---|---|---|
| `authorization_pending` | Giao dịch vẫn đang chờ người dùng | Tiếp tục polling theo `interval` hiện tại |
| `slow_down` | Client polling quá nhanh hoặc AS yêu cầu giảm tải | Tăng interval thêm ít nhất 5 giây và dùng interval mới cho các lần sau |
| `access_denied` | Người dùng hoặc chính sách đã từ chối yêu cầu | Dừng polling, kết thúc giao dịch và thông báo phù hợp |
| `expired_token` | Device code đã hết hạn | Dừng polling; nếu người dùng vẫn muốn tiếp tục, bắt đầu device authorization request mới |

Khi AS cấp token thành công, token endpoint trả token response thay cho error response. Client phải xác định trạng thái thành công dựa trên response hợp lệ, không dựa trên việc chỉ nhận HTTP 200 hoặc kết nối không lỗi.

## 4. `authorization_pending`: tiếp tục chờ đúng nhịp

`authorization_pending` không phải lỗi kết thúc. Nó cho biết người dùng chưa hoàn tất xác thực/consent hoặc AS chưa xử lý xong quyết định. Client nên giữ giao dịch ở trạng thái chờ và tiếp tục polling theo khoảng đã được chỉ định.

Ví dụ trạng thái:

```text
Device code còn hiệu lực
Người dùng chưa nhập user_code hoặc chưa hoàn tất đăng nhập
Token endpoint trả authorization_pending
Client chờ đủ interval rồi polling lại
```

Client không nên hiển thị thông báo lỗi nghiêm trọng chỉ vì nhận `authorization_pending`. Có thể hiển thị trạng thái “Đang chờ xác nhận trên trình duyệt” và hướng dẫn người dùng hoàn tất bước còn thiếu. Tuy nhiên, client cần có deadline rõ ràng theo `expires_in`, tránh giữ giao dịch vô hạn.

Nếu người dùng hủy trên thiết bị, client nên dừng polling và xóa dữ liệu giao dịch cục bộ. AS có thể vẫn giữ giao dịch đến khi hết hạn nếu không có cơ chế hủy riêng; client không nên tiếp tục dùng device code sau khi đã hủy ở phía mình.

## 5. `slow_down`: tăng khoảng cách polling

`slow_down` là tín hiệu của AS rằng client cần giảm tần suất polling. Theo RFC 8628, khi nhận `slow_down`, client phải tăng khoảng thời gian chờ thêm 5 giây cho lần polling đó và tất cả các lần polling tiếp theo trong giao dịch hiện tại.

Ví dụ:

| Phản hồi | Interval trước đó | Interval dùng từ lần sau |
|---|---:|---:|
| Device response ban đầu | — | 5 giây |
| `authorization_pending` | 5 giây | 5 giây |
| `slow_down` lần 1 | 5 giây | 10 giây |
| `authorization_pending` | 10 giây | 10 giây |
| `slow_down` lần 2 | 10 giây | 15 giây |
| `authorization_pending` | 15 giây | 15 giây |

Quy tắc này có nghĩa client không được quay lại interval cũ sau khi đã nhận `slow_down`. Nếu nhận thêm `slow_down`, tiếp tục cộng thêm 5 giây. AS có thể trả `slow_down` nhiều lần; client phải duy trì interval đã tăng cho đến khi giao dịch kết thúc.

### Vì sao không được polling liên tục?

Polling quá nhanh có thể:

- Tạo tải lớn lên token endpoint và ảnh hưởng các client khác.
- Kích hoạt rate limit hoặc cơ chế chống lạm dụng của AS.
- Tăng khả năng client bị từ chối hoặc tạm khóa.
- Tạo hành vi retry đồng loạt khi nhiều thiết bị cùng chờ.
- Làm hệ thống khó vận hành và che khuất lỗi thật.

Client phải tuân thủ `interval` do AS cung cấp. Nếu response không có `interval`, RFC 8628 yêu cầu client dùng mặc định 5 giây. Không dùng vòng lặp bận, polling mỗi vài trăm mili giây hoặc giảm interval vì muốn hoàn tất nhanh hơn.

### Xử lý lỗi mạng và HTTP 429/5xx

Nếu request bị timeout, mất kết nối hoặc AS trả lỗi tạm thời, client nên áp dụng backoff có giới hạn và jitter để tránh đồng loạt retry. Không được dùng lỗi mạng làm lý do polling nhanh hơn interval đã được xác lập. Nếu AS gửi `Retry-After`, client nên tôn trọng chỉ dẫn đó cùng với interval giao thức. Nếu không thể xác định giao dịch còn hiệu lực hoặc đã hết deadline, client dừng và yêu cầu bắt đầu lại thay vì polling vô hạn.

## 6. `access_denied`: người dùng hoặc policy từ chối

`access_denied` là lỗi kết thúc cho giao dịch device authorization hiện tại. Nó cho biết authorization request đã bị từ chối, chẳng hạn người dùng chọn “Từ chối” trên trang xác minh hoặc AS từ chối theo policy.

Khi nhận `access_denied`, client cần:

1. Dừng polling ngay lập tức.
2. Đánh dấu giao dịch hiện tại là `denied` hoặc trạng thái kết thúc tương đương.
3. Xóa `device_code` và dữ liệu nhạy cảm của giao dịch khỏi bộ nhớ khi không còn cần.
4. Thông báo rằng yêu cầu đã bị từ chối, không tiết lộ chi tiết policy nội bộ.
5. Không tự động khởi tạo device flow mới hoặc liên tục nhắc người dùng đồng ý.
6. Nếu người dùng chủ động muốn thử lại, tạo giao dịch mới và mã mới theo chính sách AS.

Client không được diễn giải `access_denied` là “mạng lỗi” hoặc “chưa hoàn tất”. Đây là quyết định từ chối, khác với `authorization_pending`.

### Không được lách quyết định từ chối

Không tự giảm scope rồi gửi lại request liên tục nhằm né lựa chọn từ chối nếu người dùng không chủ động yêu cầu. Nếu một chức năng có thể hoạt động với tập quyền nhỏ hơn, client có thể giải thích lựa chọn đó và tạo một giao dịch mới khi người dùng chọn tiếp tục. Cần bảo đảm consent và policy áp dụng đúng cho request mới.

## 7. `expired_token`: device code đã hết hạn

`expired_token` cho biết device code không còn hiệu lực vì đã quá `expires_in` hoặc AS đã hết hạn giao dịch. Client phải dừng polling và không tiếp tục gửi device code cũ.

Hành vi đúng:

- Đánh dấu giao dịch là `expired`.
- Xóa `device_code`, `user_code` và thông tin giao dịch tạm theo chính sách lưu trữ.
- Thông báo mã đã hết hạn và hướng dẫn người dùng bắt đầu lại nếu họ vẫn muốn liên kết thiết bị.
- Khi người dùng chọn thử lại, gọi device authorization endpoint để lấy `device_code`, `user_code`, `verification_uri` và deadline mới.
- Dùng state và timer mới; không tái sử dụng mã cũ hoặc kết quả callback cũ.

Không nhầm `expired_token` trong Device Authorization Grant với access token hết hạn khi gọi API. `expired_token` ở đây nói về device code trong token request. Access token hết hạn được xử lý theo vòng đời access token, bằng cách xin token mới theo grant phù hợp hoặc yêu cầu người dùng xác thực lại khi cần.

## 8. Phân biệt lỗi kết thúc và lỗi có thể tiếp tục

Client nên triển khai state machine để không vô tình polling sau khi giao dịch đã kết thúc.

| Phản hồi | Có tiếp tục polling giao dịch hiện tại? | Kết quả |
|---|---|---|
| `authorization_pending` | Có, sau interval | Giữ trạng thái `pending` |
| `slow_down` | Có, sau interval mới tăng thêm 5 giây | Giữ trạng thái `pending`, cập nhật polling interval |
| `access_denied` | Không | Chuyển `denied` |
| `expired_token` | Không | Chuyển `expired` |
| Token response hợp lệ | Không | Chuyển `authorized`/`completed` |
| Lỗi client/configuration như `invalid_client` | Không retry mù | Chuyển lỗi cấu hình và báo vận hành |
| Lỗi mạng/tạm thời | Có thể thử lại có kiểm soát, không nhanh hơn interval | Giữ pending nếu deadline còn hiệu lực |

```mermaid
stateDiagram-v2
    [*] --> Pending: Device code received
    Pending --> Pending: authorization_pending
    Pending --> Pending: slow_down / interval += 5s
    Pending --> Authorized: Valid token response
    Pending --> Denied: access_denied
    Pending --> Expired: expired_token or deadline reached
    Pending --> Failed: Fatal client/configuration error
    Authorized --> [*]
    Denied --> [*]
    Expired --> [*]
    Failed --> [*]
```

Sau trạng thái `Authorized`, `Denied`, `Expired` hoặc `Failed`, client không gửi thêm token request cho device code đó. Nếu cần thử lại, bắt đầu giao dịch mới.

## 9. Ví dụ thuật toán polling

Giả sử AS trả `interval=5` giây và `expires_in=600` giây. Client có thể duy trì trạng thái như sau:

```text
interval = response.interval nếu có, ngược lại 5 giây
deadline = thời điểm nhận response + expires_in

while thời điểm hiện tại < deadline:
    chờ ít nhất interval
    gửi token request bằng device_code

    nếu token response hợp lệ:
        hoàn tất giao dịch
        dừng

    nếu error == authorization_pending:
        tiếp tục với interval hiện tại

    nếu error == slow_down:
        interval = interval + 5 giây
        tiếp tục với interval mới

    nếu error == access_denied:
        kết thúc trạng thái denied
        dừng

    nếu error == expired_token:
        kết thúc trạng thái expired
        dừng

    nếu lỗi cấu hình không thể khắc phục:
        kết thúc trạng thái failed
        dừng

    nếu lỗi mạng/tạm thời:
        retry có backoff và jitter,
        nhưng không polling nhanh hơn interval

nếu deadline đã qua:
    kết thúc trạng thái expired
```

Đây là thuật toán khái niệm, không phải mã có thể chạy trực tiếp. Triển khai thực tế cần timer bất đồng bộ, xử lý hủy, đồng bộ trạng thái khi nhiều thread/process, timeout HTTP và giới hạn retry. Thời gian chờ phải dùng đồng hồ monotonic cho deadline cục bộ để tránh thay đổi đồng hồ hệ thống làm giao dịch chạy quá hạn.

### Không dùng retry policy chung cho mọi lỗi

Retry middleware thường tự động thử lại lỗi HTTP 4xx/5xx theo cấu hình. Nếu áp dụng không phân biệt, client có thể lặp `access_denied` hoặc `expired_token`, hoặc bỏ qua `slow_down`. Cần phân tích OAuth error body và đặt policy riêng cho từng mã lỗi trước khi retry.

## 10. UX cho thiết bị và CLI

Thiết bị nên trình bày hướng dẫn ngắn, dễ đọc và trạng thái rõ ràng:

- “Mở địa chỉ `https://id.example.org/device` trên điện thoại hoặc máy tính.”
- “Nhập mã `WDJB-MJHT` để liên kết thiết bị.”
- “Đang chờ bạn xác nhận…” khi nhận `authorization_pending`.
- “Máy chủ yêu cầu chờ lâu hơn. Thiết bị sẽ tiếp tục kiểm tra theo nhịp mới.” khi nhận `slow_down`.
- “Yêu cầu đã bị từ chối.” khi nhận `access_denied`.
- “Mã đã hết hạn. Bắt đầu lại để nhận mã mới.” khi nhận `expired_token`.

Không hiển thị thông báo quá kỹ thuật như stack trace, token endpoint body hoặc device code. Với CLI, có thể cung cấp nút/URL mở browser nếu môi trường hỗ trợ, nhưng cần tránh tự mở URL không tin cậy hoặc gửi mã đến website ngoài domain AS.

### Thông báo thời gian còn lại

Client có thể hiển thị bộ đếm thời gian dựa trên `expires_in`, nhưng không nên khiến người dùng nghĩ rằng họ phải nhập mã trong một khoảng ngắn không hợp lý. Khi còn ít thời gian, thông báo có thể hướng dẫn hoàn tất sớm. Khi hết hạn, tạo mã mới chỉ sau khi người dùng chọn thử lại hoặc theo chính sách UX minh bạch.

## 11. Rủi ro bảo mật liên quan đến mã thiết bị

Device flow giảm nhu cầu nhập credential trên thiết bị hạn chế nhưng tạo ra các rủi ro riêng.

### Phishing và nhầm trang xác minh

Kẻ tấn công có thể dụ người dùng mở trang giả hoặc nhập user code vào trang do chúng kiểm soát. Client nên hiển thị domain xác minh rõ ràng, dùng URI HTTPS do AS cung cấp và không tự rút gọn link qua dịch vụ bên thứ ba. Trang AS cần hiển thị thông tin ứng dụng/client đã đăng ký để người dùng biết họ đang liên kết thiết bị nào.

### Device code bị lộ

`device_code` là credential để client polling token endpoint. Nếu lộ qua log, crash report, telemetry hoặc process listing, kẻ tấn công có thể cố dùng nó để lấy token. Lưu device code trong bộ nhớ hoặc kho bảo vệ phù hợp, không hiển thị cho người dùng và xóa khi giao dịch kết thúc.

### User code bị đoán hoặc brute-force

User code thường ngắn hơn device code nên AS cần giới hạn số lần thử, thời gian hiệu lực, tốc độ nhập và số giao dịch đồng thời. Client không được tự tạo hoặc sửa user code. Người dùng không nên nhập mã do người lạ gửi nếu không biết thiết bị/client nào đang yêu cầu quyền.

### Mã được dùng để liên kết thiết bị ngoài ý muốn

Kẻ tấn công có thể hiển thị user code trên thiết bị của họ rồi lừa nạn nhân nhập mã vào tài khoản của nạn nhân. Trang xác minh nên cho biết tên ứng dụng, thiết bị hoặc client, quyền yêu cầu và thông tin đủ để người dùng phát hiện yêu cầu lạ trước khi chấp thuận.

### Polling DoS

Client lỗi hoặc độc hại có thể polling quá nhanh. AS cần rate limit theo client, device code và nguồn mạng; client phải tuân thủ interval và `slow_down`. Khi có nhiều worker đồng thời, tránh đồng bộ polling cùng một thời điểm bằng jitter phù hợp mà vẫn giữ khoảng tối thiểu bắt buộc.

## 12. Bảo vệ giao dịch và vòng đời device code

- Chỉ gọi device authorization endpoint và token endpoint qua HTTPS với xác minh TLS.
- Lấy `verification_uri` từ AS tin cậy; hiển thị domain đầy đủ và tránh URL rút gọn không cần thiết.
- Giữ `device_code` bí mật, không ghi log và không gửi đến browser.
- Không coi `user_code` là credential để gọi token endpoint.
- Giới hạn thời gian sống và số giao dịch đang chờ của client.
- Dừng polling ngay khi người dùng hủy, `access_denied`, `expired_token` hoặc thành công.
- Tuân thủ `interval`; tăng thêm 5 giây sau mỗi `slow_down`.
- Với lỗi mạng, dùng timeout, backoff và jitter; không polling nhanh hơn interval.
- Xóa mã và trạng thái giao dịch khi kết thúc.
- Không tự động bắt đầu lại sau `access_denied`.
- Khi thử lại sau hết hạn, xin device code và user code hoàn toàn mới.
- Khi có OIDC, xác minh ID token như bình thường trước khi tạo phiên ứng dụng.

## 13. Xử lý token response thành công

Khi người dùng xác thực và consent thành công, token endpoint trả token response. Client cần:

1. Kiểm tra response đúng cấu trúc và có access token cùng token type cần thiết.
2. Kiểm tra scope thực tế được cấp nếu response có trường `scope`.
3. Nếu ứng dụng dùng OIDC và nhận ID token, xác minh chữ ký, issuer, audience, thời hạn, nonce và các claim bắt buộc theo giao dịch.
4. Nếu access token là JWT, resource server xác minh token theo cấu hình; nếu opaque, resource server dùng introspection hoặc cơ chế được AS công bố.
5. Xóa device code và user code khỏi trạng thái client sau khi giao dịch hoàn tất.
6. Lưu token theo chính sách bảo mật của nền tảng; không đưa token vào log hoặc hiển thị.

Không tạo phiên người dùng chỉ vì device code đã được chấp thuận. Nếu dùng OIDC, client phải xác minh ID token. Nếu chỉ dùng OAuth để cấp quyền truy cập API, client dùng access token đúng resource và không tự suy ra danh tính người dùng từ token opaque hoặc claim chưa xác minh.

## 14. Ma trận kiểm thử cho các phản hồi

| Kịch bản | Phản hồi giả lập | Kết quả cần kiểm tra |
|---|---|---|
| Người dùng chưa mở trang xác minh | `authorization_pending` | Client chờ đúng interval, không báo thất bại |
| AS yêu cầu giảm polling | `slow_down` | Interval tăng thêm 5 giây và được giữ cho các lần sau |
| Người dùng từ chối | `access_denied` | Dừng polling, xóa giao dịch, không tự xin mã mới |
| Người dùng để mã hết hạn | `expired_token` | Dừng polling, hiển thị hướng dẫn bắt đầu lại với mã mới |
| Người dùng hoàn tất trong thời gian hiệu lực | Token response hợp lệ | Client hoàn tất một lần, không polling tiếp |
| AS trả `slow_down` nhiều lần | `slow_down` lặp lại | Mỗi lần tăng interval thêm 5 giây |
| Mạng timeout | Không có OAuth error response | Retry có backoff/jitter, không nhanh hơn interval, dừng ở deadline |
| AS trả HTTP 429 với `Retry-After` | Rate limit | Tôn trọng Retry-After và interval, không retry dồn dập |
| Client nhận lỗi cấu hình | `invalid_client` | Dừng và báo vận hành, không retry vô hạn |
| Người dùng hủy trên thiết bị | Hủy cục bộ | Dừng polling và xóa mã cục bộ |
| Callback/response bị lặp | Cùng giao dịch đã kết thúc | Không xử lý thành công lần hai hoặc tái sử dụng code |
| Nhiều thiết bị cùng polling | Các request gần đồng thời | Mỗi giao dịch độc lập, tuân thủ interval và giới hạn tài nguyên |

Kiểm thử phải xác nhận không chỉ nội dung thông báo mà cả hành vi mạng: số request, khoảng cách giữa request, việc dừng polling và xóa dữ liệu giao dịch. Một UI hiển thị “đã hết hạn” nhưng vẫn gửi request đều đặn là chưa xử lý đúng.

## 15. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Bỏ qua `interval` | Polling quá nhanh, bị rate limit hoặc tạo tải cho AS | Dùng interval response; mặc định 5 giây nếu thiếu |
| Không tăng interval sau `slow_down` | Vi phạm chỉ dẫn AS và tiếp tục tạo tải | Cộng 5 giây cho mỗi phản hồi `slow_down` và giữ giá trị mới |
| Coi `authorization_pending` là lỗi kết thúc | Người dùng không có thời gian hoàn tất | Tiếp tục chờ trong giới hạn `expires_in` |
| Coi `access_denied` là pending | Polling sau khi người dùng từ chối | Dừng và kết thúc giao dịch ngay |
| Tiếp tục polling sau `expired_token` | Gửi mã vô hiệu và tạo tải không cần thiết | Dừng; xin mã mới nếu người dùng muốn thử lại |
| Nhầm `expired_token` với access token hết hạn | Retry sai endpoint hoặc sai grant | Hiểu đúng đây là device code đã hết hạn |
| Dùng lại device code cũ | Giao dịch không hợp lệ hoặc gắn nhầm trạng thái | Mỗi lần thử lại phải có device authorization request mới |
| Hiển thị `device_code` cho người dùng | Làm lộ credential của client | Chỉ hiển thị `user_code` và verification URI |
| Ghi user/device code vào log | Rò rỉ mã và nguy cơ chiếm giao dịch | Redact log, xóa dữ liệu sau khi kết thúc |
| Tự retry mọi lỗi 4xx | Lặp từ chối hoặc lỗi cấu hình | Xử lý theo OAuth error code, không dùng retry chung |
| Polling không có deadline | Giữ giao dịch và tài nguyên vô hạn | Dùng `expires_in` và deadline cục bộ |
| Không kiểm tra tên client trên trang xác minh | Người dùng có thể cấp quyền cho thiết bị lạ | Hiển thị app/device identity và scope rõ ràng |

## 16. Checklist triển khai

- Client có đúng trường hợp sử dụng Device Authorization Grant không?
- `device_code` có được giữ bí mật và không hiển thị/log không?
- `user_code` và verification URI có được hiển thị rõ, đúng domain AS không?
- Client có đọc `expires_in` và `interval` từ response không?
- Nếu `interval` vắng mặt, client có dùng mặc định 5 giây không?
- `authorization_pending` có giữ giao dịch ở trạng thái chờ không?
- Mỗi `slow_down` có tăng interval thêm 5 giây cho các lần polling tiếp theo không?
- `access_denied` có dừng polling và kết thúc giao dịch không?
- `expired_token` có dừng polling và yêu cầu device code mới nếu thử lại không?
- Lỗi mạng/429/5xx có backoff, jitter và tôn trọng Retry-After không?
- Client có deadline rõ ràng và hỗ trợ người dùng hủy không?
- Có phân biệt client authentication, user authentication và consent không?
- Trang xác minh có hiển thị ứng dụng, thiết bị và quyền đang yêu cầu không?
- AS có rate limit user code và polling theo client/giao dịch không?
- Token response có được kiểm tra đúng loại và scope thực tế không?
- Nếu có OIDC, ID token có được xác minh trước khi tạo phiên không?
- Có kiểm thử cả phản hồi giao thức và khoảng cách polling thực tế không?

## 17. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 Device Authorization Grant – RFC 8628:** device authorization request/response, token polling, `authorization_pending`, `slow_down`, `access_denied` và `expired_token`.
- **OAuth 2.0 – RFC 6749:** token endpoint, access token và định dạng error response.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ authorization flow, token và client.
- **OpenID Connect Core 1.0:** xác minh ID token khi Device Flow được dùng trong ngữ cảnh OIDC theo hỗ trợ của provider.

Trong Device Authorization Grant, `authorization_pending` cho phép tiếp tục chờ; `slow_down` buộc client tăng khoảng polling thêm 5 giây; `access_denied` kết thúc do yêu cầu bị từ chối; `expired_token` kết thúc vì device code hết hạn. Client xử lý đúng các trạng thái này, bảo vệ device code và dừng polling khi giao dịch kết thúc sẽ giảm tải cho AS, tránh hành vi retry sai và giữ trải nghiệm liên kết thiết bị an toàn.
