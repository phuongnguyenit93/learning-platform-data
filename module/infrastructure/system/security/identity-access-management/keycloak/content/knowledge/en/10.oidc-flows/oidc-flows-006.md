# Device Authorization Grant và ngữ cảnh thiết bị hạn chế nhập liệu

Một màn hình phòng họp, TV hoặc công cụ dòng lệnh có thể cần người dùng đăng nhập nhưng không thuận tiện hiển thị biểu mẫu và nhập credential. Device Authorization Grant giải quyết tình huống này bằng cách để người dùng xác nhận trên một thiết bị khác có trình duyệt, trong khi thiết bị ban đầu chờ kết quả.

Luồng này không yêu cầu người dùng gõ mật khẩu vào thiết bị hạn chế nhập liệu. Đổi lại, hệ thống phải liên kết đúng hai phía của giao dịch, thăm dò có kiểm soát và giúp người dùng nhận biết họ đang cấp quyền cho thiết bị nào.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Nhận diện tình huống phù hợp với Device Authorization Grant.
- Phân biệt `device_code`, `user_code` và các URI xác nhận.
- Mô tả yêu cầu khởi tạo, bước người dùng xác nhận và bước lấy token.
- Thiết kế polling đúng với `authorization_pending`, `slow_down`, hết hạn và từ chối.
- Cấu hình capability, scope và quyền tối thiểu của client trong Keycloak.
- Nhận diện rủi ro xác nhận nhầm thiết bị, lừa đảo qua mã hoặc QR và lạm dụng endpoint xác nhận.
- Quản lý token, đăng xuất và chuyển người dùng trên thiết bị dùng chung.

Bài học tập trung vào Keycloak như một authorization server và nền tảng danh tính chung. Ví dụ không phụ thuộc ngôn ngữ hay framework ứng dụng. Cần kiểm tra phiên bản và feature đang triển khai trước khi sử dụng các endpoint cùng tùy chọn cụ thể.

## 2. Khi nào nên dùng?

Các ví dụ phù hợp có thể gồm:

- Màn hình phòng họp cần hiển thị lịch được người có thẩm quyền cho phép.
- TV hoặc thiết bị đa phương tiện cần liên kết tài khoản.
- Công cụ dòng lệnh không có callback trình duyệt thuận tiện nhưng người dùng có thể mở trình duyệt ở nơi khác.
- Thiết bị có bàn phím rất hạn chế và vẫn có kết nối mạng cần thiết.

Không nên chọn chỉ vì không muốn cấu hình callback cho một ứng dụng web vốn hỗ trợ Authorization Code với PKCE tốt.

### Không thay thế danh tính máy trong mọi tình huống

Một thiết bị hoạt động hoàn toàn tự động bằng danh tính riêng có thể cần client credentials hoặc một mô hình danh tính thiết bị phù hợp. Device Authorization Grant là một luồng có sự tham gia của người dùng để cấp quyền theo giao dịch.

Nếu một màn hình dùng danh tính của nhân viên đã nghỉ việc để hoạt động vô thời hạn, vấn đề vòng đời danh tính vẫn chưa được giải quyết chỉ vì lần đăng nhập đầu dùng device flow.

## 3. Hai thiết bị, một giao dịch

Có ba thành phần chính:

```text
Thiết bị ban đầu
  -> khởi tạo và chờ token

Trình duyệt người dùng trên thiết bị khác
  -> đăng nhập và xác nhận

Keycloak
  -> liên kết giao dịch, xác thực và cấp kết quả
```

Ví dụ:

```mermaid
sequenceDiagram
    participant D as Màn hình phòng họp
    participant K as Keycloak
    participant B as Trình duyệt người dùng
    D->>K: Yêu cầu device authorization
    K-->>D: device_code, user_code, URI, thời hạn, interval
    D-->>B: Hiển thị URI và user_code hoặc QR phù hợp
    loop Chưa kết thúc, chờ đủ khoảng polling
        D->>K: Đổi device_code tại token endpoint
        K-->>D: authorization_pending
    end
    B->>K: Mở URI, nhập hoặc kiểm tra mã
    B->>K: Xác thực và xác nhận giao dịch
    D->>K: Thăm dò tiếp theo theo lịch
    K-->>D: Token nếu giao dịch được chấp nhận
```

Thông điệp từ màn hình tới trình duyệt trong sơ đồ là việc người dùng quan sát, nhập mã hoặc quét QR; không hàm ý thiết bị phải có một kênh mạng trực tiếp tới điện thoại.

Token được trả cho thiết bị ban đầu qua token endpoint sau khi hoàn tất điều kiện. Nó không được đưa về thiết bị bằng cách người dùng chép token từ trình duyệt.

## 4. Device code và user code khác nhau thế nào?

| Dữ liệu | Bên sử dụng | Mục đích và cách bảo vệ |
|---|---|---|
| `device_code` | Client trên thiết bị ban đầu | Dùng để thăm dò và lấy kết quả; giữ kín trong giao dịch |
| `user_code` | Người dùng và endpoint xác nhận | Mã thuận tiện để liên kết giao dịch; có thời hạn và cần bảo vệ khỏi thử hàng loạt |
| `verification_uri` | Trình duyệt người dùng | Nơi người dùng mở để xác nhận |
| `verification_uri_complete` | Trình duyệt người dùng khi được cung cấp | URI có thông tin giúp chọn giao dịch, thường thuận tiện cho QR hoặc mở liên kết |
| `expires_in` | Client | Thời gian giao dịch còn hiệu lực theo phản hồi |
| `interval` | Client | Khoảng tối thiểu để điều tiết thăm dò theo giao thức |

`device_code` không phải mã cần hiển thị lớn trên màn hình cho người dùng nhập. Không đưa nó vào QR hoặc log nếu giao thức chỉ yêu cầu hiển thị user code và URI xác nhận.

`user_code` cũng không phải một mật khẩu dài hạn hoặc token gọi API. Nó chỉ có ý nghĩa trong giao dịch đang chờ tại máy chủ.

### Không tự chế URL xác nhận

Sử dụng URI do máy chủ tin cậy trả về, trong phạm vi issuer được cấu hình. Không nối `device_code` vào một URL do ứng dụng tự đoán.

Nếu có `verification_uri_complete`, chỉ sử dụng theo hợp đồng của máy chủ. Việc quét QR không nên khiến người dùng bỏ qua bước nhận biết và xác nhận giao dịch.

## 5. Cấu hình client trong Keycloak

Giả sử client `meeting-room-screen` chỉ sử dụng device flow.

Cần xác định:

- Giao thức OIDC.
- Khả năng OAuth 2.0 Device Authorization Grant được bật theo phiên bản.
- Client có khả năng giữ credential an toàn hay là public client.
- Scope, audience và quyền API thực sự cần.
- Chính sách xác thực, consent hoặc xác nhận liên quan.
- Các capability khác có cần thiết không.

Nếu client chỉ dùng device flow, không tự bật Standard Flow, Implicit Flow, Direct Access Grants hoặc service account để dự phòng mà chưa có nhu cầu.

### Public và confidential

Thiết bị hoặc phần mềm được phân phối rộng thường không giữ được một secret dùng chung một cách bí mật. Không nhúng cùng một client secret vào mọi bản cài đặt rồi coi đó là bằng chứng mạnh về danh tính từng thiết bị.

Nếu một thành phần có khả năng bảo vệ credential thật sự và được thiết kế là confidential client, nó phải xác thực theo cơ chế đã đăng ký ở những endpoint yêu cầu. Ví dụ công khai trong bài dùng `client_id` của public client, không mô tả đầy đủ lời gọi của confidential client.

Danh tính duy nhất của từng thiết bị, quản lý khóa phần cứng hoặc quy trình đăng ký thiết bị là những nhu cầu có thể cần một lớp kiến trúc riêng.

## 6. Khởi tạo giao dịch

Với một triển khai Keycloak hỗ trợ endpoint tương ứng, đường dẫn device authorization thường có dạng:

```text
https://sso.example.internal/realms/company/protocol/openid-connect/auth/device
```

Ưu tiên lấy endpoint từ discovery của issuer tin cậy khi thông tin đó được công bố và thư viện hỗ trợ. URL gốc phải phản ánh hostname cùng context path công khai thực tế.

Yêu cầu minh họa cho public client:

```http
POST /realms/company/protocol/openid-connect/auth/device
Content-Type: application/x-www-form-urlencoded

client_id=meeting-room-screen&scope=openid%20room-calendar
```

`room-calendar` là scope ví dụ đã được liên kết và cấu hình theo nhu cầu. Tên scope không tự cấp quyền đọc lịch.

Phản hồi minh họa:

```json
{
  "device_code": "<gia-tri-ngau-nhien-danh-cho-client>",
  "user_code": "ABCD-EFGH",
  "verification_uri": "https://sso.example.internal/realms/company/device",
  "verification_uri_complete": "https://sso.example.internal/realms/company/device?user_code=ABCD-EFGH",
  "expires_in": 600,
  "interval": 5
}
```

Mã, URI và thời gian trong ví dụ chỉ để giải thích cấu trúc. Client phải sử dụng giá trị thực tế máy chủ trả về, không giả định mã luôn có cùng định dạng hoặc giao dịch luôn kéo dài 600 giây.

### Dữ liệu phía thiết bị

Thiết bị cần giữ `device_code`, thời điểm bắt đầu, thời hạn và lịch polling trong bộ nhớ hoặc nơi phù hợp với vòng đời giao dịch. Không cần lưu giao dịch chờ mãi sau khi bị hủy hoặc hết hạn.

Nếu cần hiển thị thông tin hỗ trợ vận hành, dùng mã tương quan nội bộ thay vì in device code đầy đủ.

## 7. Trải nghiệm xác nhận của người dùng

Thiết bị nên hiển thị:

```text
Đăng nhập để liên kết màn hình này

Mở địa chỉ xác nhận của tổ chức trên điện thoại hoặc máy tính.
Nhập mã: ABCD-EFGH

Giao dịch sẽ hết hạn theo thời gian được hiển thị.
Chỉ xác nhận nếu bạn đang thực hiện thao tác trên màn hình này.
```

Có thể bổ sung QR cho URI hoàn chỉnh mà máy chủ cung cấp. Vẫn nên giúp người dùng nhận diện nguồn xác thực và mã tương ứng, đặc biệt khi họ có thể nhận QR từ những kênh khác.

Trên trình duyệt, người dùng xác thực với Keycloak theo chính sách và xác nhận giao dịch phù hợp. Việc họ đã có phiên SSO không loại bỏ nhu cầu nhận biết đúng giao dịch.

### Mã đúng không tự chứng minh thiết bị đáng tin

Một kẻ khác cũng có thể khởi tạo một giao dịch hợp lệ và thuyết phục người dùng nhập mã của kẻ đó. Vì vậy, “mã được Keycloak chấp nhận” chưa chứng minh người dùng chủ ý cấp quyền cho thiết bị đang ở trước mặt.

Nội dung hiển thị và bước xác nhận phải giúp hạn chế nhầm lẫn. Một tên thiết bị do client tự khai báo không nên được coi là bằng chứng nhận diện phần cứng đã xác minh.

## 8. Thăm dò token endpoint

Trong khi chờ người dùng, client gọi token endpoint bằng device grant type:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

client_id=meeting-room-screen&grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<device-code-duoc-ma-hoa-form>
```

Với confidential client, bổ sung xác thực client theo cơ chế đã đăng ký. Không chuyển client secret sang thiết bị không giữ được bí mật chỉ để làm ví dụ này hoạt động.

Điểm cần phân biệt:

- Token request sử dụng `device_code`.
- Người dùng sử dụng `user_code` ở trang xác nhận.
- Đây không phải yêu cầu Authorization Code thông thường có `code` và redirect URI.

### Khoảng thăm dò

Tuân thủ `interval` của phản hồi; nếu trường này không có, dùng giá trị theo quy tắc giao thức mà thư viện triển khai. Không gửi hàng chục request mỗi giây để màn hình cập nhật nhanh hơn.

Điều tiết cả lần thăm dò đầu và các lần sau. Client nên dùng một vòng polling cho mỗi giao dịch, có cơ chế hủy, không tạo nhiều worker đồng thời cùng thăm dò một device code.

## 9. Xử lý phản hồi polling

| Phản hồi | Hành vi client |
|---|---|
| `authorization_pending` | Chưa có quyết định hoàn tất; tiếp tục sau khoảng chờ hợp lệ |
| `slow_down` | Tăng khoảng chờ theo giao thức và giữ mức điều tiết mới cho các lần tiếp theo |
| `access_denied` | Dừng giao dịch; không tự biến thành một yêu cầu đồng ý mới |
| `expired_token` | Dừng sử dụng device code; tạo giao dịch mới qua hành động phù hợp |
| Lỗi xác thực client | Dừng và kiểm tra cấu hình hoặc credential; không polling liên tục bằng cùng lỗi |
| Lỗi code/grant không hợp lệ | Không tiếp tục coi đây là một giao dịch đang chờ bình thường |
| Timeout kết nối | Giảm tần suất theo chiến lược backoff phù hợp, vẫn tôn trọng thời hạn |
| Token được cấp | Dừng polling ngay và chuyển sang xử lý token |

Với `slow_down` trong giao thức Device Authorization Grant, khoảng polling cần tăng thêm 5 giây so với khoảng đang dùng cho yêu cầu đó và các yêu cầu tiếp theo. Không chỉ đợi lâu một lần rồi trở về tốc độ cũ.

Nếu hạ tầng trả giới hạn tốc độ hoặc hướng dẫn retry bổ sung, client cũng phải xử lý phù hợp. Không để nhiều lớp retry bên ngoài khiến tốc độ thực tế vượt quá khoảng chờ của vòng polling.

### Minh họa lịch

```text
Khoảng ban đầu: 5 giây
  -> authorization_pending: vẫn chờ ít nhất theo khoảng này
  -> slow_down: tăng thành 10 giây
  -> authorization_pending: tiếp tục với 10 giây
  -> slow_down: tăng tiếp thành 15 giây
```

Các con số bắt đầu từ phản hồi ví dụ. Không mã hóa cứng 5 giây cho mọi máy chủ rồi bỏ qua `interval` thật.

## 10. Giả mã vòng đời giao dịch

```text
transaction = startDeviceAuthorization()
nextInterval = transaction.intervalTheoGiaoThuc

while transaction chưa hết hạn và chưa bị hủy:
    chờ nextInterval theo lịch an toàn
    nếu đã hết hạn hoặc bị hủy:
        dừng

    result = pollTokenEndpoint(transaction.deviceCode)

    nếu result là token:
        dừng polling
        xử lý token theo hợp đồng
        kết thúc thành công

    nếu result là authorization_pending:
        tiếp tục

    nếu result là slow_down:
        nextInterval = nextInterval + 5 giây
        tiếp tục

    nếu result là timeout:
        tăng khoảng chờ theo backoff phù hợp
        tiếp tục nếu còn thời hạn

    nếu result là lỗi kết thúc:
        kết thúc giao dịch và dọn dữ liệu tạm

kết thúc do hết hạn hoặc hủy
```

Giả mã không mô tả đầy đủ mọi chi tiết HTTP, xác thực client và retry. Dùng thư viện giao thức được hỗ trợ khi có thể.

Đo thời gian đã trôi qua bằng cơ chế phù hợp, tránh để một thay đổi đồng hồ làm client polling mãi. Thời hạn phía client giúp dừng giao dịch đúng trải nghiệm; máy chủ vẫn là nơi quyết định device code còn hiệu lực hay không.

## 11. Token được cấp không đồng nghĩa mọi nghiệp vụ được phép

Phản hồi thành công có thể gồm access token và những trường khác theo scope, luồng và chính sách. Không giả định mọi giao dịch đều cấp refresh token, ID token hoặc quyền offline.

Nếu sử dụng OIDC với `openid` và triển khai hỗ trợ ID token trong luồng này, xác minh kết quả theo hồ sơ giao thức và thư viện tương ứng. Không sao chép nguyên xử lý callback `state`/`nonce` của một code flow trình duyệt rồi coi đó là cách triển khai device flow chuẩn.

API nhận access token vẫn cần kiểm tra:

```text
Nguồn và tính hợp lệ token
Audience của API
Role/scope/permission cần thiết
Tenant, phòng hoặc tài nguyên cụ thể được cấp
Điều kiện thời gian và trạng thái liên quan
```

Ví dụ màn hình phòng họp không nên đọc toàn bộ lịch riêng của nhân viên chỉ vì người đó đã liên kết thiết bị. Cần phạm vi dữ liệu đúng chức năng, chẳng hạn lịch của phòng được phê duyệt.

### Scope không tự là phép gán quyền

`room-calendar` chỉ có ý nghĩa theo cấu hình scope, mapper và chính sách. Một client tự yêu cầu scope này không được vì thế cấp role mới cho người dùng.

Cần nguồn có thẩm quyền xác nhận ai được liên kết màn hình nào và thiết bị được truy cập tài nguyên nào.

## 12. Nguy cơ lừa người dùng xác nhận mã của kẻ khác

Một kiểu lạm dụng có thể là:

```text
Kẻ tấn công khởi tạo device flow trên client hoặc thiết bị do họ điều khiển.
  -> nhận user_code của giao dịch đó
  -> gửi mã hoặc QR cho nạn nhân với lời hướng dẫn có vẻ hợp lệ
  -> nạn nhân đăng nhập và xác nhận
  -> thiết bị của kẻ tấn công nhận token theo quyền được chấp nhận
```

Kẻ tấn công không nhất thiết cần lấy mật khẩu. Họ có thể lợi dụng việc người dùng xác nhận nhầm một giao dịch hợp lệ.

Các biện pháp giảm rủi ro gồm:

- Chỉ hiển thị và sử dụng mã từ thao tác mà người dùng chủ động bắt đầu trên thiết bị mong đợi.
- Giúp người dùng so khớp mã hoặc thông tin giao dịch giữa hai màn hình.
- Dùng tên ứng dụng rõ ràng và scope tối thiểu.
- Có thông điệp xác nhận dễ hiểu về hành động cấp quyền.
- Giới hạn khả năng device flow cho những client thực sự cần.
- Theo dõi bất thường và có cách thu hồi liên kết thiết bị.

Không hướng dẫn người dùng nhập bất kỳ mã nào nhận qua email hoặc tin nhắn chỉ vì trang xác nhận là trang Keycloak thật.

## 13. QR và URI xác nhận

QR giúp giảm thao tác nhập nhưng có thể bị thay thế hoặc đưa qua kênh lừa đảo. Người dùng cần nhận diện nguồn đăng nhập đúng, và hệ thống không nên bỏ bước xác nhận chỉ vì URI đã có user code.

Thiết bị cần sử dụng URI từ issuer tin cậy đã được cấu hình. Không cho một phản hồi giả từ máy chủ không tin cậy dẫn người dùng tới trang thu thập mật khẩu.

### Không đưa device code vào QR

QR cho luồng này thường sử dụng `verification_uri_complete` khi được cung cấp. `device_code` là dữ liệu dành cho client lấy kết quả, không phải dữ liệu công khai để mọi người quét.

Giới hạn quyền đọc log, ảnh chụp màn hình và dữ liệu hỗ trợ. Mã xác nhận ngắn hạn không nên được lưu lâu chỉ để thống kê số lần liên kết.

## 14. Chống thử mã và lạm dụng tài nguyên

User code cần dễ nhập, nên không thể được xem như một bí mật dài có thể bỏ qua kiểm soát thử đoán. Endpoint xác nhận cần những biện pháp giới hạn và phát hiện phù hợp với triển khai.

Cần đánh giá:

- Giới hạn thử sai theo giao dịch và nguồn phù hợp.
- Thời hạn code.
- Hành vi khi có nhiều giao dịch được tạo hàng loạt.
- Polling từ nhiều thiết bị hoặc worker cùng lúc.
- Lưu lượng qua proxy và khả năng phát hiện một nguồn phân tán.
- Trải nghiệm lỗi không làm lộ dữ liệu người dùng hoặc tạo đường dò không cần thiết.

Không áp dụng giới hạn một cách đơn giản đến mức người khác dễ khóa mọi giao dịch của một tổ chức chỉ bằng vài request. Cần kiểm tra cả bảo vệ lạm dụng lẫn khả dụng.

Ứng dụng phải dọn giao dịch hết hạn và dừng polling khi người dùng rời hoặc hủy. Không để một màn hình bị bỏ quên tạo request vô thời hạn.

## 15. Token và thiết bị dùng chung

Một TV hoặc màn hình phòng họp có thể được nhiều người sử dụng. Cần xác định token thuộc về ai, được lưu ở đâu và khi nào phải mất hiệu lực.

Các yêu cầu thường cần có:

- Lưu token bằng cơ chế bảo vệ của thiết bị hoặc kiến trúc backend phù hợp.
- Không hiển thị token, refresh token hoặc device code trong giao diện hỗ trợ.
- Có thao tác ngắt liên kết và xóa credential cục bộ.
- Không để người dùng sau tiếp tục truy cập dữ liệu riêng của người trước ngoài ý định.
- Xử lý trường hợp người đã cấp quyền đổi vai trò, mất membership hoặc ngừng sử dụng tài khoản.
- Có danh mục thiết bị và chủ sở hữu khi nghiệp vụ cần quản trị tập trung.

### Refresh và offline access

Nếu được cấp refresh token hoặc offline access, thời gian thiết bị hoạt động có thể dài hơn giao dịch xác nhận ban đầu. Quyền này cần được lựa chọn riêng, không phải phần mặc định bắt buộc của device flow.

Không cho phép truy cập dài hạn chỉ để thiết bị không phải liên kết lại, nếu chưa có cách thu hồi khi mất thiết bị hoặc thay người phụ trách.

Đăng xuất tại thiết bị, phiên Keycloak và việc API chấp nhận access token cũ là những vấn đề liên quan nhưng khác nhau. Kiểm tra cơ chế thu hồi thực tế theo kiến trúc.

## 16. So sánh với các luồng khác

| Luồng | Chủ thể và trải nghiệm | Khi xem xét |
|---|---|---|
| Authorization Code với PKCE | Người dùng tương tác qua trình duyệt và callback phù hợp | Ứng dụng web, SPA, native có khả năng thực hiện luồng |
| Device Authorization Grant | Người dùng xác nhận trên thiết bị khác, client thăm dò | Thiết bị hạn chế đầu vào hoặc môi trường phù hợp |
| Client credentials | Dịch vụ hoạt động bằng danh tính riêng | Công việc máy với máy không cần người dùng xác nhận giao dịch |
| CIBA | Xác thực qua kênh tách biệt theo cơ chế được hỗ trợ | Kiến trúc có hệ thống xác thực và chính sách tương ứng |
| Nhận credential người dùng trực tiếp | Client tiếp xúc mật khẩu theo cơ chế tương ứng | Tích hợp cũ cần đánh giá thay thế, không phải cách mặc định cho thiết bị |

Device flow không phải một authorization code flow được sửa tên tham số. Nó có bước khởi tạo, mã người dùng, polling và điều kiện lỗi riêng.

Cũng không phải mọi trường hợp “không có bàn phím” đều cần giữ danh tính người dùng lâu dài trên thiết bị. Hãy chọn theo chủ thể và phạm vi dữ liệu thật sự cần.

## 17. Quan sát và xử lý lỗi vận hành

Những dữ liệu hữu ích có thể gồm:

```text
Client và môi trường
Mã tương quan nội bộ của giao dịch
Thời gian từ khởi tạo đến kết thúc
Số lần polling và khoảng thực tế
Kết quả: thành công, từ chối, hết hạn, hủy hoặc lỗi cấu hình
Loại lỗi giao thức đã được xử lý
```

Không ghi device code, access token, refresh token hoặc credential client vào log. Hạn chế cả user code và URI hoàn chỉnh nếu chúng còn có thể dùng trong giao dịch.

### Một số triệu chứng

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| Không khởi tạo được | Capability, client ID, xác thực client, endpoint và policy |
| Người dùng xác nhận nhưng thiết bị vẫn chờ | Giao dịch/mã có đúng không, polling còn chạy không, lỗi mạng hoặc phản hồi đã bị xử lý sai |
| Liên tục nhận `slow_down` | Khoảng chờ thực tế, nhiều worker hoặc retry chồng nhau |
| Mã hay hết hạn | Thời gian trải nghiệm, hướng dẫn người dùng và cách dừng/tạo giao dịch |
| Có token nhưng API từ chối | Audience, role, scope, tenant và thời hạn token |
| Thiết bị nhận dữ liệu quá rộng | Scope, mapper, nguồn quyền và chính sách API |
| Người dùng bị gắn nhầm thiết bị | Trải nghiệm xác nhận, nguồn mã/QR và khả năng nhầm giao dịch |

Không tăng thời hạn mã và giảm polling interval một cách tùy tiện để che mọi lỗi trải nghiệm. Tìm đúng nguyên nhân và giữ các ràng buộc giao thức.

## 18. Ma trận kiểm tra trước triển khai

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Giao dịch đúng, người dùng được phép | Thiết bị nhận token đúng phạm vi |
| Capability tắt | Không dùng được device grant ngoài hợp đồng |
| Người dùng chưa xác nhận | `authorization_pending`, client chờ đúng lịch |
| Máy chủ trả `slow_down` | Khoảng chờ tăng và giữ cho các lần tiếp theo |
| Người dùng từ chối | Dừng giao dịch, không tiếp tục lấy token |
| Mã hết hạn | Dừng, không tái sử dụng code cũ |
| Sai user code | Không liên kết sang một giao dịch không mong đợi |
| Thiết bị gửi user code thay device code | Không được coi là yêu cầu token hợp lệ |
| Confidential client sai credential | Không nhận kết quả bằng danh tính client đó |
| Mạng timeout | Backoff và thời hạn được giữ, không tạo polling chồng |
| Hủy trên thiết bị | Polling dừng và dữ liệu tạm được dọn |
| Hai giao dịch hiển thị gần nhau | Người dùng và client không ghép nhầm mã |
| QR từ kênh không mong đợi | Quy trình hướng dẫn giúp phát hiện việc không chủ động khởi tạo |
| Token đúng nhưng khác phòng/tenant | API từ chối dữ liệu ngoài phạm vi |
| Thiết bị bị mất hoặc ngắt liên kết | Có quy trình xử lý token, phiên và credential còn tồn tại |

Kiểm tra cả Keycloak, client trên thiết bị và API đích. Sự kiện xác thực thành công tại Keycloak chưa chứng minh thiết bị đã lưu token đúng hoặc chỉ được đọc dữ liệu được phê duyệt.

## 19. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Hiển thị device code cho người dùng | Hiển thị user code và URI theo phản hồi |
| Mọi thiết bị dùng một secret nhúng là confidential | Đánh giá khả năng giữ bí mật và danh tính từng thiết bị |
| Polling càng nhanh càng tốt | Tôn trọng interval, slow_down và backoff |
| Mọi lỗi đều là pending | Phân biệt lỗi kết thúc, lỗi cấu hình và lỗi mạng |
| Xác nhận một trang Keycloak thật luôn an toàn | Người dùng phải xác nhận đúng giao dịch chủ động khởi tạo |
| QR thay thế mọi kiểm tra nhận diện | Giữ nguồn tin cậy và bước xác nhận phù hợp |
| Có scope là tự có quyền | Kiểm tra nguồn role, mapper, audience và API |
| Device flow luôn cấp token dài hạn | Quyết định refresh/offline access riêng |
| Ngắt màn hình là đã thu hồi mọi quyền | Xử lý token, phiên và dữ liệu cục bộ theo cơ chế thực tế |
| Dùng device flow cho mọi dịch vụ nền | Chọn danh tính máy hoặc người dùng theo nhu cầu nghiệp vụ |

## 20. Câu hỏi tự đánh giá

1. Tại sao device code và user code phải có mục đích và cách bảo vệ khác nhau?
2. Token được trả cho thiết bị nào và qua endpoint nào?
3. Khi nhận `authorization_pending`, client có được giảm thời gian chờ không?
4. `slow_down` làm thay đổi những lần polling tiếp theo thế nào?
5. Vì sao một URL xác nhận hợp lệ vẫn có thể xuất hiện trong một kịch bản lừa người dùng?
6. Public client của thiết bị cần tránh cách sử dụng secret nào?
7. Một màn hình dùng chung cần những cơ chế gì khi đổi người dùng hoặc bị mất?
8. Khi token đã được cấp nhưng API báo thiếu quyền, cần kiểm tra gì ngoài device grant?
9. Khi nào nên xem xét client credentials thay cho device flow?
10. Vì sao offline access không nên được xem là phần bắt buộc của trải nghiệm liên kết thiết bị?

Device Authorization Grant chuyển việc nhập credential sang một trình duyệt phù hợp hơn, đồng thời giữ một giao dịch để thiết bị ban đầu nhận kết quả. Để luồng có giá trị, cần giới hạn client và scope, giúp người dùng nhận biết đúng giao dịch, polling theo giao thức và quản lý token theo vòng đời thiết bị. Những điều kiện đó quan trọng ngang việc lấy được token thành công.