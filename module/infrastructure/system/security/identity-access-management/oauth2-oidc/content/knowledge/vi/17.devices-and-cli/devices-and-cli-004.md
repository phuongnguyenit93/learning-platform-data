# Polling interval và xử lý authorization_pending

## Mục tiêu bài học

Sau bài học, người học có thể giải thích vì sao Device Authorization Grant cần polling; đọc và áp dụng tham số `interval`; xử lý đúng phản hồi `authorization_pending` và `slow_down`; phân biệt trạng thái đang chờ với lỗi kết thúc; dừng polling khi người dùng từ chối, mã hết hạn hoặc nhận token; và thiết kế vòng polling không gây quá tải authorization server.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Vì sao Device Authorization Grant cần polling?

Device Authorization Grant (thường gọi là Device Flow, được định nghĩa trong RFC 8628) dành cho thiết bị có khả năng nhập liệu hạn chế hoặc không thuận tiện để đăng nhập trực tiếp, ví dụ TV, thiết bị streaming, máy in, thiết bị IoT hoặc CLI chạy trên máy không có trình duyệt thuận tiện.

Thiết bị yêu cầu authorization server cấp mã thiết bị và mã người dùng. Thiết bị hiển thị `user_code` cùng `verification_uri`; người dùng mở địa chỉ đó trên một thiết bị khác, đăng nhập và nhập mã để chấp thuận hoặc từ chối yêu cầu. Trong khi chờ, thiết bị ban đầu cần biết khi nào người dùng hoàn tất thao tác. Nó hỏi token endpoint theo chu kỳ bằng `device_code`; đó là polling.

Polling không có nghĩa thiết bị liên tục gửi request nhanh nhất có thể. Authorization server trả về khoảng chờ để client điều tiết tần suất. Nếu client bỏ qua khoảng chờ, nhiều thiết bị cùng polling có thể tạo tải lớn và làm giảm khả năng phục vụ của hệ thống định danh.

## Các giá trị liên quan đến polling

Sau khi gọi Device Authorization Endpoint, client thường nhận phản hồi có cấu trúc tương tự:

```json
{
  "device_code": "DEVICE_CODE_SECRET_VALUE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://identity.example.com/device",
  "verification_uri_complete": "https://identity.example.com/device?user_code=WDJB-MJHT",
  "expires_in": 900,
  "interval": 5
}
```

Các giá trị trên chỉ là ví dụ:

| Trường | Ý nghĩa | Cách xử lý |
|---|---|---|
| `device_code` | Mã bí mật để client hỏi token endpoint về trạng thái ủy quyền. | Giữ kín trong thiết bị; không hiển thị, ghi log hoặc gửi cho người dùng nhập. |
| `user_code` | Mã ngắn để người dùng nhập tại trang xác minh. | Hiển thị rõ ràng; không dùng nó thay `device_code` khi polling. |
| `verification_uri` | Địa chỉ người dùng cần mở để nhập mã. | Hiển thị đúng địa chỉ từ phản hồi của issuer đáng tin cậy. |
| `verification_uri_complete` | Địa chỉ có thể chứa sẵn `user_code`, hỗ trợ mở nhanh hoặc QR. | Chỉ sử dụng khi được trả về; vẫn bảo vệ chống phishing và không tự tạo URL khác. |
| `expires_in` | Thời gian hiệu lực của giao dịch device authorization, tính bằng giây. | Tính deadline và dừng polling khi hết hạn. |
| `interval` | Khoảng thời gian tối thiểu giữa các lần polling, tính bằng giây. | Chờ ít nhất khoảng này trước lần polling tiếp theo. |

`interval` là tham số tùy chọn trong phản hồi. Nếu authorization server không gửi trường này, client phải sử dụng mặc định **5 giây**. Client không được tự đặt khoảng ngắn hơn giá trị server cung cấp.

## Polling interval là gì?

Polling interval là khoảng thời gian tối thiểu giữa các request liên tiếp đến token endpoint để kiểm tra `device_code`. Giá trị được tính bằng giây. Quy tắc này giới hạn tần suất polling; nó không bắt buộc client phải chờ đủ interval trước request đầu tiên. Client có thể gửi request đầu sau khi nhận device authorization response và hiển thị hướng dẫn cho người dùng, sau đó phải giữ khoảng cách tối thiểu giữa các request tiếp theo.

Ví dụ, nếu server trả `interval: 5`, client không được gửi request polling dày hơn một lần trong mỗi khoảng 5 giây. Cách triển khai an toàn, dễ kiểm soát là đợi đủ interval sau khi request trước đã hoàn tất rồi mới gửi request kế tiếp. Cách này tránh việc thời gian xử lý mạng khiến hai request bắt đầu quá gần nhau. Client có thể chọn chờ interval trước cả request đầu tiên để giảm tải thêm, nhưng đó là lựa chọn triển khai chứ không phải yêu cầu của tham số.

Nếu server không trả `interval`, dùng 5 giây. Nếu server trả `interval: 10`, dùng ít nhất 10 giây. Không suy ra interval từ `expires_in`, tốc độ CPU hoặc thời gian phản hồi mạng.

Client có thể thêm jitter dương ngẫu nhiên để các thiết bị không đồng loạt polling cùng một thời điểm. Jitter chỉ được làm khoảng chờ dài hơn; tuyệt đối không được làm request sớm hơn interval bắt buộc.

## Gửi polling request đến token endpoint

Client gửi request đến token endpoint bằng Device Code Grant Type:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth-grant-type%3Adevice_code&device_code=DEVICE_CODE_SECRET_VALUE&client_id=tv-client
```

`grant_type` là giá trị định danh grant được quy định cho Device Authorization Grant. Client công khai gửi `client_id` theo yêu cầu của giao thức; confidential client xác thực theo phương thức đã đăng ký với authorization server. `device_code` là mã bí mật nhận từ Device Authorization Endpoint, không phải `user_code` mà người dùng nhập trên trang xác minh.

Mỗi request polling phải dùng đúng token endpoint của issuer đã khởi tạo giao dịch và được gửi qua HTTPS. Không chuyển `device_code` sang endpoint khác hoặc thêm vào URL.

## `authorization_pending` nghĩa là gì?

Khi thiết bị gọi token endpoint nhưng người dùng chưa hoàn tất xác minh hoặc consent, authorization server trả lỗi OAuth:

```json
{
  "error": "authorization_pending"
}
```

`authorization_pending` là trạng thái **đang chờ**, không phải lỗi cấu hình và cũng không có nghĩa người dùng đã từ chối. Client cần:

1. Giữ nguyên `device_code` hiện tại trong bộ nhớ an toàn.
2. Giữ nguyên polling interval hiện hành.
3. Chờ đủ interval trước request tiếp theo.
4. Tiếp tục hỏi token endpoint cho đến khi nhận token hoặc một trạng thái kết thúc.
5. Tiếp tục hiển thị hướng dẫn cho người dùng và thông báo thời gian còn lại nếu hữu ích.

Không hiển thị `authorization_pending` như lỗi đăng nhập thất bại, không tạo device authorization request mới sau mỗi phản hồi và không tăng tốc polling để cố nhận kết quả sớm hơn.

## `slow_down` nghĩa là gì?

Nếu client polling quá thường xuyên hoặc authorization server muốn giảm tải, token endpoint có thể trả:

```json
{
  "error": "slow_down"
}
```

Khi nhận `slow_down`, client **phải tăng polling interval thêm 5 giây** cho request hiện tại tiếp theo và tất cả request sau đó trong cùng giao dịch device authorization. Việc tăng là tích lũy nếu server tiếp tục trả `slow_down`.

Ví dụ với interval ban đầu 5 giây:

| Phản hồi | Interval áp dụng cho lần polling tiếp theo |
|---|---:|
| Server trả `interval: 5` | 5 giây |
| Token endpoint trả `authorization_pending` | Vẫn 5 giây |
| Token endpoint trả `slow_down` lần 1 | Tăng lên 10 giây |
| Token endpoint tiếp tục trả `authorization_pending` | Vẫn 10 giây |
| Token endpoint trả `slow_down` lần 2 | Tăng lên 15 giây |
| Token endpoint tiếp tục trả `authorization_pending` | Vẫn 15 giây |

Không giảm interval trở về giá trị ban đầu sau khi đã nhận `slow_down`, kể cả khi những lần tiếp theo chỉ trả `authorization_pending`. Quy tắc tăng thêm 5 giây tiếp tục được áp dụng cho mọi phản hồi `slow_down` tiếp theo.

## Các trạng thái và cách xử lý

Token endpoint có thể trả token thành công hoặc một trong các lỗi đặc trưng của Device Authorization Grant. Client cần phân loại rõ trạng thái tiếp tục, trạng thái phải dừng và lỗi cần điều tra.

| Kết quả | Ý nghĩa | Hành động của client |
|---|---|---|
| Thành công, có `access_token` | Người dùng đã hoàn tất và server cấp token. | Dừng polling ngay, lưu token an toàn và sử dụng đúng resource/scope. |
| `authorization_pending` | Người dùng chưa hoàn tất xác minh/consent. | Giữ interval hiện tại, chờ rồi polling tiếp. |
| `slow_down` | Client cần polling chậm hơn. | Tăng interval thêm 5 giây và dùng giá trị mới cho các lần tiếp theo. |
| `access_denied` | Người dùng hoặc chính sách đã từ chối yêu cầu. | Dừng polling; thông báo kết quả từ chối và cho phép người dùng bắt đầu giao dịch mới nếu muốn. |
| `expired_token` | `device_code` hoặc giao dịch đã hết hạn. | Dừng polling; yêu cầu bắt đầu Device Authorization Flow mới khi người dùng chủ động tiếp tục. |
| `invalid_client` hoặc lỗi client authentication | Client không được xác thực hoặc cấu hình sai. | Dừng; kiểm tra cấu hình và credential, không retry như trạng thái chờ. |
| `unauthorized_client`, `unsupported_grant_type` hoặc lỗi request khác | Client/grant/request không được hỗ trợ hoặc không hợp lệ. | Dừng và xử lý cấu hình/giao thức. |

`access_denied` và `expired_token` là trạng thái kết thúc của giao dịch hiện tại. Không tiếp tục gửi `device_code` cũ sau các lỗi này.

## Thiết kế vòng polling an toàn

Một vòng polling nên quản lý bốn thành phần trạng thái:

- `interval`: khoảng chờ hiện hành, bắt đầu từ giá trị server trả hoặc mặc định 5 giây.
- `next_delay`: thời gian cần đợi trước request kế tiếp; có thể dài hơn interval do jitter hoặc lỗi tạm thời.
- `deadline`: thời điểm hết hạn giao dịch, được tính từ `expires_in`.
- `state`: trạng thái giao dịch như `PENDING`, `APPROVED`, `DENIED`, `EXPIRED` hoặc `FAILED`.

Nên dùng đồng hồ monotonic để đo thời gian chờ và deadline trong tiến trình. Đồng hồ monotonic không bị nhảy lùi hoặc tiến do đồng hồ hệ thống được đồng bộ lại. Không tính thời gian hết hạn bằng cách so sánh các timestamp do người dùng hoặc thiết bị không tin cậy gửi lên.

Pseudocode minh họa:

```text
interval = response.interval if present else 5 seconds
deadline = monotonic_now() + response.expires_in
next_delay = 0 seconds  # first token request can be sent without waiting
state = PENDING

while state == PENDING:
    if next_delay > 0:
        sleep(next_delay + positive_jitter())

    if monotonic_now() >= deadline:
        state = EXPIRED
        break

    result = post_token_request(device_code)

    if result contains access_token:
        state = APPROVED
        stop_polling()
        store_tokens_securely(result)

    else if result.error == authorization_pending:
        next_delay = interval

    else if result.error == slow_down:
        interval = interval + 5 seconds
        next_delay = interval

    else if result.error == access_denied:
        state = DENIED

    else if result.error == expired_token:
        state = EXPIRED

    else if result.is_transient_network_error or result.http_status in [429, 503]:
        next_delay = max(interval, bounded_backoff(), retry_after_if_present())

    else:
        state = FAILED
        handle_error_without_exposing_credentials(result)
```

Đây là pseudocode mô tả logic, không phải mã có thể chạy trực tiếp. `positive_jitter()` chỉ được cộng thêm vào thời gian chờ, không được trừ khỏi interval. Khi nhận `slow_down`, interval mới được áp dụng ngay cho lần polling tiếp theo.

## Ví dụ theo dòng thời gian

Giả sử device authorization response trả `interval=5` và `expires_in=900`:

1. Client hiển thị `user_code` và `verification_uri` cho người dùng.
2. Client gửi token request đầu tiên sau khi hiển thị hướng dẫn; các request tiếp theo cách nhau ít nhất 5 giây.
3. Server trả `authorization_pending`; client tiếp tục đợi 5 giây trước request kế tiếp.
4. Server tiếp tục trả `authorization_pending`; client giữ interval 5 giây.
5. Server trả `slow_down`; client tăng interval lên 10 giây.
6. Server trả `authorization_pending`; client vẫn đợi 10 giây.
7. Người dùng chấp thuận trên trình duyệt; lần polling tiếp theo trả access token.
8. Client dừng timer và polling loop ngay sau khi nhận token.

Nếu tại bước 7 người dùng từ chối, server trả `access_denied` và client dừng. Nếu giao dịch hết 900 giây trước khi người dùng hoàn tất, client dừng và yêu cầu người dùng bắt đầu lại bằng mã mới.

## Xử lý lỗi mạng, 429 và 5xx

Không phải mọi request thất bại đều là phản hồi OAuth. Kết nối có thể timeout, DNS lỗi, server tạm thời không sẵn sàng hoặc gateway trả `429`/`503`.

Trong các trường hợp tạm thời:

- Không tạo nhiều polling loop song song cho cùng một `device_code`.
- Không gửi request kế tiếp sớm hơn interval hiện hành.
- Có thể áp dụng exponential backoff có giới hạn cho lỗi mạng/5xx, nhưng thời gian chờ thực tế phải ít nhất bằng interval hiện hành.
- Nếu response có `Retry-After`, tôn trọng thời gian đó; thời gian chờ thực tế lấy giá trị lớn hơn giữa `Retry-After` và interval/backoff đang áp dụng.
- Thêm jitter dương để giảm hiện tượng nhiều client thử lại cùng lúc.
- Dừng khi deadline hết hạn, kể cả khi server vẫn lỗi.

Không biến `401`, `invalid_client`, `invalid_request` hoặc lỗi cấu hình thành `authorization_pending`. Retry không sửa được credential sai hoặc grant không được hỗ trợ.

Nếu client không biết server đã xử lý request trước hay chưa do timeout, vẫn phải tuân thủ interval trước khi thử lại. Không gửi request liên tục để “kiểm tra xem lần trước có thành công không”.

## Ngăn polling song song và polling quá nhanh

Một số lỗi triển khai xảy ra khi giao diện tạo timer mới mỗi lần người dùng nhấn nút hoặc khi ứng dụng chạy lại callback nhiều lần. Điều này có thể làm nhiều request cùng sử dụng một `device_code`.

Thiết kế nên bảo đảm:

- Mỗi giao dịch device authorization chỉ có một polling loop đang hoạt động.
- Timer cũ được hủy khi nhận token, từ chối, hết hạn hoặc người dùng hủy.
- Request trước phải hoàn tất trước khi bắt đầu request tiếp theo.
- Không polling từ nhiều tab/worker/device process cùng một giao dịch nếu không có cơ chế điều phối rõ.
- Không reset interval khi UI render lại hoặc khi ứng dụng phục hồi từ background.
- Lưu trạng thái interval đã tăng sau `slow_down` trong vòng đời giao dịch hiện tại.

Nếu thiết bị tạm dừng hoặc sleep, khi hoạt động trở lại phải kiểm tra deadline và tiếp tục với interval hiện hành. Không gửi một loạt request bù cho những lần polling đã bỏ lỡ.

## Hủy và hết hạn giao dịch

Client nên cung cấp cách để người dùng hủy thao tác đăng nhập. Khi người dùng hủy:

1. Dừng polling loop và hủy timer.
2. Xóa `device_code` khỏi bộ nhớ ứng dụng khi không còn cần.
3. Xóa `user_code` khỏi giao diện và ngừng hiển thị QR/verification link.
4. Nếu authorization server hỗ trợ cơ chế hủy riêng, sử dụng theo tài liệu của provider; không giả định endpoint token tự động hủy giao dịch chỉ vì client ngừng polling.
5. Ghi nhận trạng thái hủy mà không ghi mã bí mật.

Khi hết `expires_in`, client dừng polling và chuyển trạng thái sang `EXPIRED`. Nếu người dùng muốn thử lại, client bắt đầu một device authorization request mới và hiển thị mã mới. Không tái sử dụng `device_code` hoặc `user_code` cũ.

## Bảo vệ device code và user code trong quá trình polling

Polling dùng `device_code` như credential để kiểm tra giao dịch. Nếu mã này bị lộ, bên khác có thể can thiệp vào luồng token trong phạm vi mà authorization server cho phép. Do đó:

- Giữ `device_code` trong bộ nhớ an toàn; không hiển thị cho người dùng hoặc ghi log.
- Chỉ gửi `device_code` đến token endpoint HTTPS của issuer đã xác minh.
- Không gửi `device_code` qua query string, analytics, crash report hoặc telemetry.
- Hiển thị `user_code` và verification URI rõ ràng để người dùng biết họ đang cấp quyền cho ứng dụng nào.
- Không yêu cầu người dùng nhập mật khẩu hoặc OTP trực tiếp vào thiết bị hạn chế; thông tin xác thực được nhập tại trang của provider.
- Hạn chế số lần thử nhập `user_code` ở phía verification endpoint và áp dụng rate limit/chống brute force.
- Khi nhận token, bảo vệ access token như bearer credential và xác minh token theo mục đích sử dụng.

Device Flow có nguy cơ bị lợi dụng cho phishing hoặc social engineering nếu người dùng nhập mã của kẻ tấn công. Giao diện thiết bị nên nêu rõ tên ứng dụng/client, yêu cầu quyền đang xin và hướng dẫn người dùng chỉ xác nhận giao dịch do chính họ khởi tạo.

## Ví dụ CLI đăng nhập thiết bị

Một CLI chạy trên máy chủ không có trình duyệt cần truy cập dịch vụ quản lý tài liệu. CLI yêu cầu device code, sau đó hiển thị:

```text
Mở trình duyệt tại: https://identity.example.com/device
Nhập mã: WDJB-MJHT

Đang chờ bạn hoàn tất xác thực...
```

CLI nhận `interval=5` và bắt đầu polling token endpoint. Trong lúc người dùng chưa xác nhận, server trả `authorization_pending`; CLI tiếp tục đợi 5 giây. Nếu nhận `slow_down`, CLI tăng khoảng chờ lên 10 giây và giữ mức này cho các lần sau. Khi nhận access token, CLI dừng polling, lưu token trong kho credential phù hợp và tiếp tục gọi API theo scope đã cấp.

Nếu người dùng từ chối, CLI báo thao tác bị từ chối và dừng. Nếu mã hết hạn, CLI thông báo cần bắt đầu lại và chỉ tạo giao dịch mới khi người dùng chủ động yêu cầu.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Polling liên tục không có delay | Tăng tải token endpoint và có thể bị throttling. | Dùng `interval` server trả; mặc định 5 giây nếu thiếu. |
| Coi `authorization_pending` là lỗi cuối | Người dùng bị yêu cầu đăng nhập lại dù giao dịch vẫn hợp lệ. | Giữ trạng thái chờ và polling tiếp theo interval. |
| Bỏ qua `slow_down` | Client tiếp tục gửi request quá nhanh và có thể bị giới hạn. | Tăng interval thêm 5 giây cho lần sau và các lần tiếp theo. |
| Chỉ tăng interval một lần rồi reset | Các phản hồi `slow_down` tiếp theo không được tuân thủ. | Tăng tích lũy 5 giây mỗi lần nhận `slow_down`. |
| Tiếp tục polling sau `access_denied` | Tạo request thừa và có thể gây nhầm trạng thái. | Dừng giao dịch ngay. |
| Tiếp tục dùng `device_code` sau `expired_token` | Giao dịch cũ không thể hoàn tất. | Dừng và yêu cầu device authorization mới. |
| Dùng interval mặc định nhỏ hơn 5 giây khi server không gửi trường | Vi phạm quy tắc polling của Device Flow. | Dùng mặc định 5 giây. |
| Có nhiều timer cho cùng device code | Polling chồng lấn và tăng tải. | Duy trì một polling loop duy nhất. |
| Ghi `device_code` vào log | Làm lộ credential của giao dịch. | Redact mã và chỉ log correlation ID không nhạy cảm. |
| Reset interval khi app resume | Có thể polling nhanh hơn mức server yêu cầu. | Giữ interval đã điều chỉnh trong trạng thái giao dịch. |

## Checklist triển khai

- Client có đọc `interval` từ Device Authorization Response không?
- Nếu thiếu `interval`, client có dùng mặc định 5 giây không?
- Client có chờ ít nhất interval giữa các lần polling không?
- `authorization_pending` có giữ nguyên interval và tiếp tục chờ không?
- Mỗi phản hồi `slow_down` có làm tăng interval thêm 5 giây không?
- Interval đã tăng có được giữ cho mọi request sau đó trong cùng giao dịch không?
- `access_denied`, `expired_token` và lỗi cấu hình có làm dừng polling không?
- Polling có dừng ngay khi nhận access token không?
- Deadline có dựa trên `expires_in` và đồng hồ monotonic không?
- Lỗi mạng/429/503 có được retry có giới hạn, tôn trọng interval và `Retry-After` không?
- Có bảo đảm một polling loop duy nhất và không có request đồng thời không?
- `device_code` có được giữ kín và không xuất hiện trong log/URL/telemetry không?
- Người dùng có được hướng dẫn xác minh đúng ứng dụng và quyền trước khi chấp thuận không?

## Tự kiểm tra

1. Vì sao Device Authorization Grant cần polling thay vì nhận callback trực tiếp trên thiết bị?
2. Nếu response không có `interval`, client phải dùng giá trị nào?
3. Khi token endpoint trả `authorization_pending`, client cần thay đổi interval hay giữ nguyên? Vì sao?
4. Khi nhận `slow_down` lần đầu và lần thứ hai, interval thay đổi như thế nào?
5. Những phản hồi nào khiến client phải dừng giao dịch polling?
6. Vì sao nên dùng đồng hồ monotonic để quản lý deadline `expires_in`?
7. Khi gặp timeout hoặc HTTP 503, client cần tuân thủ interval hiện hành như thế nào?
8. Vì sao không được để nhiều polling loop cùng sử dụng một `device_code`?
9. `device_code` khác `user_code` như thế nào và cần bảo vệ từng mã ra sao?

Polling trong Device Authorization Grant là một vòng lặp có giới hạn và được điều tiết bởi authorization server. Hãy dùng `interval` hoặc mặc định 5 giây, giữ nguyên nhịp khi nhận `authorization_pending`, tăng thêm 5 giây mỗi lần nhận `slow_down`, và dừng ngay khi thành công hoặc gặp trạng thái kết thúc. Cách xử lý đúng vừa bảo vệ trải nghiệm đăng nhập vừa tránh tạo tải không cần thiết lên hệ thống định danh.
