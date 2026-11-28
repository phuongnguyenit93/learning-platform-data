# Cookie trong web attack surface: phạm vi, rủi ro và cách bảo vệ

Cookie là một cơ chế lưu trữ trạng thái nhỏ mà trình duyệt gửi kèm các yêu cầu HTTP đến máy chủ phù hợp. Website thường dùng cookie để duy trì phiên đăng nhập, ghi nhớ lựa chọn, phân tích hoạt động hoặc hỗ trợ cân bằng tải. Vì cookie được trình duyệt tự động gửi theo quy tắc domain, path, thời hạn và thuộc tính bảo mật, một cấu hình không phù hợp có thể tạo ra điểm tiếp xúc cho đánh cắp phiên, giả mạo yêu cầu, lạm dụng miền con hoặc rò rỉ dữ liệu.

Trong quản lý **web attack surface**, cookie cần được xem như một phần của giao diện giữa trình duyệt và ứng dụng. Cần biết cookie nào được tạo, thành phần nào tạo ra, trình duyệt sẽ gửi nó trong những tình huống nào, máy chủ dùng nó để cấp quyền gì và cách thu hồi khi không còn cần thiết. Đặc biệt, cookie phiên xác thực thường mang quyền của người dùng; nếu bị đánh cắp hoặc bị gửi trong một yêu cầu giả mạo, tác nhân có thể thực hiện hành động dưới danh nghĩa người dùng đó.

## 1. Cookie hoạt động như thế nào?

Máy chủ thường tạo cookie bằng header `Set-Cookie` trong phản hồi HTTP. Trình duyệt lưu cookie nếu các quy tắc và chính sách của nó cho phép. Trong những yêu cầu tiếp theo phù hợp với phạm vi cookie, trình duyệt gửi cặp tên và giá trị trong header `Cookie`.

Ví dụ phản hồi của máy chủ:

```http
HTTP/1.1 200 OK
Set-Cookie: session_id=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Ví dụ yêu cầu tiếp theo của trình duyệt:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session_id=RANDOM_OPAQUE_VALUE
```

Trình duyệt chỉ gửi tên và giá trị trong header `Cookie`; các thuộc tính như `Secure`, `HttpOnly`, `SameSite`, `Path` và `Expires` không được gửi lại như một phần của header đó. Máy chủ phải đọc cookie, xác minh giá trị và áp dụng chính sách phiên tương ứng.

Cookie không phải là một kho dữ liệu bí mật an toàn tự thân. Giá trị được lưu trong trình duyệt và được gửi qua mạng theo phạm vi đã định. Người dùng có thể xóa cookie, phần mềm độc hại hoặc tiện ích độc hại có thể tác động đến trình duyệt, và một lỗ hổng ứng dụng có thể làm lộ giá trị. Vì vậy, không nên coi cookie là nơi lưu mật khẩu, khóa bí mật lâu dài hoặc dữ liệu nhạy cảm không cần thiết.

## 2. Các thuộc tính xác định phạm vi và thời hạn

Mỗi cookie có một tập thuộc tính ảnh hưởng đến việc trình duyệt lưu và gửi nó. Những thuộc tính này quyết định cookie có thể bị gửi đến máy chủ nào, trong đường dẫn nào, qua kết nối nào và trong khoảng thời gian bao lâu.

| Thuộc tính | Tác dụng | Ý nghĩa bảo mật |
|---|---|---|
| `Domain` | Xác định domain được phép nhận cookie; nếu bỏ qua, cookie là host-only | Đặt Domain quá rộng có thể chia sẻ cookie với nhiều miền con |
| `Path` | Giới hạn đường dẫn request phù hợp để gửi cookie | Hữu ích cho định tuyến nhưng không phải ranh giới bảo mật đáng tin cậy giữa ứng dụng |
| `Expires` | Đặt thời điểm hết hạn tuyệt đối | Cookie có thể tồn tại lâu hơn nhu cầu nếu thời hạn quá dài |
| `Max-Age` | Đặt thời gian sống tính bằng giây | Khi cùng có `Max-Age` và `Expires`, `Max-Age` được ưu tiên theo quy tắc cookie hiện hành |
| `Secure` | Chỉ gửi cookie qua kênh bảo mật như HTTPS | Giảm nguy cơ lộ cookie qua HTTP không mã hóa |
| `HttpOnly` | Không cho JavaScript truy cập cookie qua các API cookie thông thường | Giảm khả năng mã độc XSS đọc trực tiếp cookie, nhưng không ngăn script gửi request mang cookie |
| `SameSite` | Kiểm soát việc gửi cookie trong ngữ cảnh same-site và cross-site | Giảm một số tình huống CSRF; cần kết hợp token và kiểm tra nguồn yêu cầu |
| `Partitioned` | Yêu cầu lưu cookie theo phân vùng trong các trình duyệt hỗ trợ | Giới hạn một số hình thức theo dõi và chia sẻ cookie giữa các site nhúng |

### 2.1. Domain: host-only và cookie dùng chung miền con

Nếu phản hồi không chỉ định `Domain`, trình duyệt tạo cookie host-only. Cookie đó chỉ được gửi đến đúng host đã tạo nó. Nếu phản hồi chỉ định `Domain=example.test`, cookie có thể được gửi đến domain đó và các miền con phù hợp theo quy tắc domain matching.

Ví dụ, một phản hồi từ `app.example.test` có thể đặt:

```http
Set-Cookie: session_id=VALUE; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

Khi đó cookie có thể được gửi đến `app.example.test`, `admin.example.test` và các miền con phù hợp khác. Điều này có thể cần thiết khi nhiều ứng dụng chia sẻ trạng thái, nhưng cũng mở rộng phạm vi nhận cookie. Nếu một miền con bị chiếm quyền hoặc có ứng dụng kém tin cậy, rủi ro lạm dụng cookie dùng chung tăng lên.

Nếu không cần chia sẻ giữa các miền con, nên bỏ thuộc tính `Domain` để tạo host-only cookie. Dấu chấm đứng đầu trong giá trị Domain, như `.example.test`, không tạo thêm cơ chế bảo vệ hay phạm vi đặc biệt trong các quy tắc cookie hiện đại. Trình duyệt cũng áp dụng giới hạn với public suffix; không thể tùy ý đặt cookie cho một hậu tố công khai như `com`.

### 2.2. Path: giới hạn gửi cookie nhưng không cô lập bảo mật

`Path=/account` khiến trình duyệt chỉ gửi cookie cho các URL khớp đường dẫn đó theo quy tắc path matching. Thuộc tính này có thể giảm việc gửi cookie đến những endpoint không liên quan, nhưng không nên dùng nó để cô lập hai ứng dụng có mức độ tin cậy khác nhau trên cùng host. Một ứng dụng khác trên cùng host có thể tạo yêu cầu đến đường dẫn phù hợp; JavaScript và cookie cùng host còn chịu ảnh hưởng từ nhiều quy tắc khác.

Đối với cookie phiên dùng chung toàn ứng dụng, `Path=/` thường là lựa chọn dễ hiểu. Với cookie có phạm vi hẹp, cần đánh giá toàn bộ cấu trúc ứng dụng và tránh coi Path là biện pháp phân quyền.

### 2.3. Thời hạn: cookie phiên và cookie lâu dài

Cookie có thể là cookie phiên nếu không có `Expires` hoặc `Max-Age`, hoặc là cookie persistent nếu có thời hạn. Cookie phiên thường được trình duyệt quản lý theo phiên duyệt, nhưng tính năng khôi phục phiên của trình duyệt có thể khiến dữ liệu tồn tại lâu hơn kỳ vọng. Không nên dựa vào việc người dùng đóng trình duyệt như cơ chế thu hồi phiên.

Cookie persistent có thể hữu ích cho tùy chọn giao diện hoặc chức năng ghi nhớ đăng nhập. Tuy nhiên, với cookie xác thực, thời hạn dài làm tăng khoảng thời gian một giá trị bị đánh cắp có thể được sử dụng. Ứng dụng cần có thời hạn phiên ở phía máy chủ, thời hạn không hoạt động, thời hạn tuyệt đối và khả năng thu hồi độc lập với cookie ở trình duyệt.

Nếu cùng có `Max-Age` và `Expires`, `Max-Age` được ưu tiên theo quy tắc cookie hiện hành. Nên đặt thời hạn rõ ràng, tránh giá trị kéo dài không có lý do và xác định cách xử lý khi người dùng đăng xuất, đổi mật khẩu, bị khóa tài khoản hoặc thay đổi quyền.

## 3. Các thuộc tính bảo mật quan trọng

### 3.1. Secure

`Secure` yêu cầu trình duyệt chỉ gửi cookie qua kênh bảo mật. Cookie phiên xác thực nên luôn có thuộc tính này. Nếu một trang hoặc endpoint vẫn hỗ trợ HTTP không mã hóa, cookie không có `Secure` có thể bị gửi qua mạng ở dạng có thể quan sát được.

`Secure` không thay thế việc triển khai HTTPS đầy đủ. Ứng dụng cần chuyển hướng HTTP sang HTTPS, dùng HSTS phù hợp, tránh nội dung hỗn hợp và bảo đảm các endpoint đăng nhập, callback, đăng xuất cũng hoạt động qua HTTPS. Hãy kiểm tra cả hostname phụ và đường truy cập cũ.

### 3.2. HttpOnly

`HttpOnly` ngăn JavaScript đọc cookie thông qua `document.cookie` và các API cookie thông thường. Thuộc tính này hữu ích với cookie phiên vì giảm khả năng một đoạn mã XSS trích xuất trực tiếp giá trị phiên.

Tuy nhiên, `HttpOnly` không loại bỏ XSS. Script độc hại vẫn có thể thực hiện yêu cầu đến ứng dụng trong trình duyệt và trình duyệt vẫn tự động đính kèm cookie phù hợp. Do đó, tác nhân có thể thực hiện hành động dưới phiên người dùng dù không đọc được giá trị cookie. Cần phòng chống XSS bằng output encoding, sanitization phù hợp, Content Security Policy và kiểm soát đầu vào; đồng thời bảo vệ các hành động nhạy cảm bằng xác thực và kiểm tra quyền.

### 3.3. SameSite

`SameSite` điều khiển việc cookie được gửi trong một số ngữ cảnh điều hướng và yêu cầu cross-site. Khái niệm site khác với origin: hai subdomain có thể là hai origin khác nhau nhưng vẫn cùng site theo quy tắc scheme và registrable domain của trình duyệt. `SameSite` cũng không đồng nghĩa với CORS.

Ba giá trị phổ biến:

| Giá trị | Hành vi khái quát | Trường hợp sử dụng |
|---|---|---|
| `Strict` | Hạn chế gửi cookie trong điều hướng đến từ site khác | Phiên hoặc khu vực nhạy cảm không cần duy trì trạng thái qua liên kết bên ngoài |
| `Lax` | Cho phép cookie trong một số điều hướng top-level an toàn, đồng thời hạn chế nhiều request cross-site khác | Lựa chọn cân bằng phổ biến cho cookie phiên web |
| `None` | Cho phép cookie trong ngữ cảnh cross-site nếu các điều kiện khác phù hợp; phải đi cùng `Secure` | Tích hợp nhúng hoặc luồng cross-site có nhu cầu rõ ràng |

Nếu bỏ qua `SameSite`, nhiều trình duyệt hiện đại áp dụng hành vi mặc định gần với `Lax`, nhưng chi tiết có thể khác theo trình duyệt và phiên bản. Nên chỉ định tường minh giá trị mong muốn. `SameSite=Lax` không phải bảo vệ CSRF hoàn chỉnh: một số điều hướng top-level vẫn gửi cookie, và lỗ hổng cùng site hoặc các luồng đặc biệt vẫn cần được đánh giá.

Khi dùng `SameSite=None`, phải đặt `Secure` và kiểm tra hành vi trong trình duyệt mục tiêu. Một số chính sách quyền riêng tư của trình duyệt có thể hạn chế cookie bên thứ ba bất kể cấu hình ứng dụng.

### 3.4. Prefix `__Host-` và `__Secure-`

Một số trình duyệt hỗ trợ quy tắc prefix để tăng tính nhất quán cho cookie:

- Cookie có tên bắt đầu bằng `__Secure-` phải được đặt từ ngữ cảnh bảo mật và có thuộc tính `Secure`.
- Cookie có tên bắt đầu bằng `__Host-` phải được đặt từ ngữ cảnh bảo mật, có `Secure`, có `Path=/` và không có `Domain`. Điều này buộc cookie có phạm vi host-only theo quy tắc hỗ trợ prefix.

Với cookie phiên chính của ứng dụng web, `__Host-` có thể giúp giảm nguy cơ miền con đặt cookie cùng tên với phạm vi domain rộng. Ví dụ:

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefix là một lớp bảo vệ bổ sung, không thay thế việc kiểm tra domain, subdomain, quyền truy cập và cách máy chủ xử lý cookie trùng tên. Cần xác minh trình duyệt mục tiêu có thực thi các quy tắc prefix hay không.

### 3.5. Partitioned

Thuộc tính `Partitioned` được một số trình duyệt hỗ trợ cho cookie phân vùng, thường được gọi là CHIPS. Cookie được lưu theo ngữ cảnh site cấp cao nhất, giúp một dịch vụ nhúng có thể duy trì trạng thái riêng cho từng site mà không dùng chung một cookie bên thứ ba trên mọi site. Khi sử dụng, cookie cần có `Secure`.

Đây là lựa chọn kiến trúc cho một số tích hợp nhúng, không phải cài đặt mặc định cho mọi cookie. Cần kiểm tra khả năng hỗ trợ của trình duyệt, mô hình đăng nhập, luồng đăng xuất và yêu cầu tương thích. Không dùng `Partitioned` để thay thế xác thực, phân quyền hoặc bảo vệ CSRF.

## 4. Cookie và quản lý phiên đăng nhập

Cookie xác thực thường chứa một session identifier (định danh phiên) hoặc một token có thể được dùng để chứng minh quyền của người dùng. Nếu một tác nhân có được giá trị này và máy chủ chấp nhận nó, tác nhân có thể sử dụng phiên như người dùng hợp lệ. Vì vậy, cookie phiên là một tài sản bảo mật cần được kiểm kê và bảo vệ tương tự thông tin xác thực.

### 4.1. Thiết kế giá trị cookie phiên

Ưu tiên giá trị opaque ngẫu nhiên, không chứa thông tin nhận dạng hoặc quyền dưới dạng dễ đọc. Giá trị phải được tạo bằng bộ sinh số ngẫu nhiên mật mã, có entropy đủ lớn và không thể dự đoán. Máy chủ lưu trạng thái phiên tương ứng và xác minh mỗi yêu cầu.

Không đưa mật khẩu, dữ liệu cá nhân, quyền quản trị hoặc thông tin bí mật vào cookie chỉ vì giá trị có thể được mã hóa hoặc ký. Mã hóa và chữ ký có thể bảo vệ tính bí mật hoặc tính toàn vẹn trong một số thiết kế, nhưng không ngăn việc một bearer token bị sử dụng lại nếu bị đánh cắp.

Nếu ứng dụng dùng JWT trong cookie, vẫn phải xác minh chữ ký, thuật toán cho phép, issuer, audience, thời hạn và các claim cần thiết. Cần có chiến lược thu hồi hoặc giới hạn thời gian sống phù hợp. Việc lưu JWT trong cookie không tự loại bỏ CSRF vì trình duyệt vẫn tự động gửi cookie.

### 4.2. Tạo mới và xoay vòng session ID

Sau khi người dùng đăng nhập thành công, ứng dụng nên tạo session ID mới thay vì giữ nguyên định danh phiên trước đăng nhập. Cần xoay vòng phiên khi thay đổi mức đặc quyền, xác thực lại cho hành động quan trọng hoặc khi có sự kiện rủi ro theo chính sách. Điều này giảm nguy cơ session fixation, trong đó tác nhân tìm cách khiến nạn nhân sử dụng một định danh phiên mà tác nhân đã biết.

Quy trình đăng nhập cần kiểm tra:

1. Phiên trước đăng nhập được vô hiệu hóa hoặc tách khỏi trạng thái đã xác thực.
2. Một session ID mới, khó đoán được cấp sau khi xác thực thành công.
3. Cookie mới được đặt với thuộc tính bảo mật phù hợp.
4. Máy chủ gắn phiên với người dùng, thời điểm tạo, thời hạn và các thuộc tính rủi ro cần thiết.
5. Khi đăng xuất, máy chủ thu hồi phiên; xóa cookie trên trình duyệt chỉ là bước bổ sung.

### 4.3. Hết hạn, đăng xuất và thu hồi

Đặt cả thời hạn không hoạt động (idle timeout) và thời hạn tuyệt đối (absolute timeout) ở phía máy chủ. Cookie hết hạn ở trình duyệt không đảm bảo bản ghi phiên trên máy chủ đã bị thu hồi; ngược lại, máy chủ có thể từ chối phiên dù cookie vẫn còn trong trình duyệt.

Khi đăng xuất, máy chủ cần đánh dấu session ID không còn hợp lệ hoặc xóa trạng thái phiên tương ứng. Phản hồi có thể gửi cookie rỗng với cùng `Path` và `Domain` phù hợp để yêu cầu trình duyệt xóa cookie. Nếu cookie ban đầu được đặt với phạm vi khác, việc xóa ở phạm vi mới có thể không xóa đúng bản cũ.

Các sự kiện như đổi mật khẩu, thu hồi quyền, khóa tài khoản, phát hiện chiếm đoạt phiên hoặc thay đổi mức rủi ro có thể yêu cầu thu hồi các phiên đang hoạt động. Cần xác định chính sách thu hồi toàn bộ hay theo thiết bị và ghi lại quyết định.

## 5. Cookie tạo ra những rủi ro nào?

### 5.1. Đánh cắp cookie và chiếm đoạt phiên

Nếu cookie phiên bị lộ, kẻ tấn công có thể phát lại giá trị để sử dụng phiên của nạn nhân. Các con đường lộ phổ biến gồm:

- Kết nối HTTP không mã hóa hoặc cấu hình TLS sai.
- XSS hoặc mã độc trong trình duyệt đọc cookie không có `HttpOnly`.
- Thiết bị người dùng, tiện ích trình duyệt hoặc máy chủ bị xâm nhập.
- Cookie hoặc token bị ghi vào log, hệ thống phân tích, báo lỗi, ảnh chụp màn hình hay ticket hỗ trợ.
- Phạm vi `Domain` quá rộng khiến nhiều ứng dụng hoặc subdomain nhận cookie.
- Cookie bị đưa vào URL, mã nguồn, telemetry hoặc kênh chia sẻ không phù hợp.

Biện pháp giảm thiểu gồm HTTPS và HSTS, `Secure`, `HttpOnly`, phạm vi host-only khi có thể, thời hạn hợp lý, session ID ngẫu nhiên, thu hồi phía máy chủ và không ghi giá trị cookie vào log. Với sự cố nghi lộ phiên, cần thu hồi phiên liên quan, đánh giá log truy cập và xem xét các hành động đã được thực hiện.

### 5.2. Cross-Site Request Forgery (CSRF)

Trình duyệt có thể tự động gửi cookie đến website phù hợp ngay cả khi request được kích hoạt từ một trang khác. Kẻ tấn công có thể dụ người dùng đã đăng nhập mở một trang hoặc bấm liên kết khiến trình duyệt gửi yêu cầu thay đổi trạng thái đến ứng dụng đích. Nếu ứng dụng chỉ dựa vào cookie để xác thực mà không xác minh ý định của người dùng, request giả mạo có thể được chấp nhận.

Các biện pháp phòng chống thường kết hợp:

- Token CSRF gắn với phiên hoặc cơ chế synchronizer/double-submit được thiết kế đúng.
- `SameSite=Lax` hoặc `Strict` theo luồng nghiệp vụ, và `SameSite=None` chỉ khi có nhu cầu cross-site rõ ràng.
- Kiểm tra `Origin` hoặc `Referer` cho các yêu cầu thay đổi trạng thái khi phù hợp.
- Yêu cầu custom header hoặc content type phù hợp đối với API trình duyệt.
- Không dùng GET cho thao tác thay đổi trạng thái.
- Xác thực lại hoặc xác nhận bổ sung cho hành động nhạy cảm.

CORS không phải biện pháp phòng CSRF độc lập. CORS chủ yếu kiểm soát việc JavaScript từ origin khác có thể đọc phản hồi hay không; nó không ngăn mọi request cross-site được gửi. Cookie `HttpOnly` cũng không ngăn CSRF vì trình duyệt vẫn tự động đính kèm cookie.

### 5.3. Session fixation

Session fixation xảy ra khi ứng dụng chấp nhận tiếp tục sử dụng một session ID mà tác nhân đã biết hoặc có thể kiểm soát, kể cả sau khi nạn nhân đăng nhập. Tác nhân có thể dùng lại ID đó để chiếm phiên đã xác thực. Cần tạo ID mới sau đăng nhập, sau khi nâng quyền và trong những tình huống cần tái xác thực; đồng thời từ chối các ID phiên không được máy chủ phát hành hợp lệ.

### 5.4. Cookie tossing và cookie trùng tên

Một miền con có thể cố đặt cookie với thuộc tính `Domain` rộng để ảnh hưởng đến yêu cầu gửi đến miền cha hoặc miền con khác. Nếu ứng dụng dùng chung tên cookie, một cookie được đặt từ miền con có thể tạo xung đột với cookie host-only hoặc cookie khác có Path. Request có thể chứa nhiều cặp cookie cùng tên; thứ tự và cách parser phía máy chủ xử lý có thể khác nhau.

Đây là một dạng cookie tossing hoặc cookie shadowing. Nếu ứng dụng chọn nhầm giá trị, tác nhân có thể gây lỗi xác thực, ghi đè trạng thái hoặc lợi dụng logic xử lý không nhất quán. Cần:

- Ưu tiên host-only cookie và tránh `Domain` rộng nếu không cần chia sẻ.
- Dùng tên cookie riêng cho từng ứng dụng và mục đích.
- Dùng prefix `__Host-` cho cookie nhạy cảm khi phù hợp.
- Tránh nhiều cookie cùng tên với Path hoặc Domain khác nhau.
- Xử lý cookie trùng tên một cách xác định, không dựa vào thứ tự tình cờ.
- Tách ứng dụng có mức độ tin cậy khác nhau sang hostname hoặc registrable domain riêng khi kiến trúc cho phép.

### 5.5. Rò rỉ do cấu hình phạm vi sai

Cookie đặt `Domain=example.test` có thể được gửi đến nhiều subdomain. Nếu một subdomain được dùng bởi nhà cung cấp, môi trường thử nghiệm hoặc ứng dụng ít được bảo vệ, cookie chia sẻ có thể mở rộng bề mặt tấn công. Việc đặt Path quá rộng cũng có thể khiến cookie được gửi đến nhiều endpoint hơn nhu cầu.

Cookie không được phân tách theo port. Hai dịch vụ HTTP trên cùng hostname nhưng chạy ở các cổng khác nhau vẫn có thể nằm trong cùng phạm vi cookie theo domain/path và các thuộc tính liên quan. Vì vậy, không nên dùng port để cô lập cookie của các ứng dụng có mức độ tin cậy khác nhau.

### 5.6. Lộ cookie qua log, cache và tích hợp

Header `Cookie` và `Set-Cookie` có thể bị thu thập bởi reverse proxy, WAF, APM, hệ thống log, công cụ replay request hoặc nền tảng phân tích. Nếu lưu nguyên giá trị, các hệ thống này trở thành nơi chứa thông tin có thể dùng để chiếm phiên.

Không ghi giá trị cookie hoặc token phiên vào log. Khi cần tương quan sự kiện, dùng định danh phiên đã được băm hoặc mã tham chiếu không thể dùng để xác thực. Cần rà soát chính sách redaction ở proxy, APM, error reporting và công cụ hỗ trợ.

Với nội dung cá nhân hóa hoặc phản hồi chứa dữ liệu người dùng, cấu hình cache ở CDN và reverse proxy phải được đánh giá để tránh phục vụ nội dung của một phiên cho người dùng khác. Thiết kế cache key, `Cache-Control` và quy tắc bypass cần phù hợp với dữ liệu. Không giả định rằng chỉ cần có cookie là mọi cache trung gian sẽ tự động xử lý đúng.

## 6. Thiết kế cookie an toàn cho ứng dụng web

Với cookie phiên xác thực thông thường, một cấu hình khởi đầu có thể là:

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

Lựa chọn này có các đặc điểm:

- Không đặt `Domain`, nên cookie là host-only.
- `Path=/` giúp cookie dùng trên toàn ứng dụng cùng host.
- `Secure` giới hạn gửi qua HTTPS.
- `HttpOnly` ngăn JavaScript đọc trực tiếp giá trị.
- `SameSite=Lax` giảm nhiều tình huống gửi cookie cross-site.
- Prefix `__Host-` yêu cầu các điều kiện tương ứng ở trình duyệt hỗ trợ.

Đây là cấu hình tham khảo, không phải công thức áp dụng máy móc. Nếu ứng dụng cần cookie cross-site, có thể cần `SameSite=None; Secure`, nhưng khi đó phải bổ sung biện pháp CSRF và kiểm tra chính sách cookie bên thứ ba của trình duyệt. Nếu cookie dùng cho chức năng ghi nhớ đăng nhập, cần đánh giá thời hạn dài, khả năng thu hồi và rủi ro thiết bị bị mất.

Các nguyên tắc thiết kế khác:

1. Chỉ tạo cookie khi có mục đích rõ ràng; tránh cookie trùng chức năng hoặc không còn được sử dụng.
2. Không lưu thông tin nhạy cảm trực tiếp trong cookie nếu có thể dùng session ID opaque.
3. Dùng `Secure` và `HttpOnly` cho cookie phiên xác thực.
4. Chọn `SameSite` tường minh dựa trên luồng đăng nhập và tích hợp thực tế.
5. Giữ phạm vi Domain hẹp; không chia sẻ cookie trên toàn miền nếu không cần thiết.
6. Đặt thời hạn phù hợp và quản lý phiên ở phía máy chủ.
7. Xoay vòng session ID sau đăng nhập và thay đổi đặc quyền.
8. Có cơ chế thu hồi phiên, xử lý đăng xuất và phản ứng khi nghi ngờ lộ cookie.
9. Kết hợp CSRF token, kiểm tra nguồn yêu cầu và xác nhận bổ sung cho hành động nhạy cảm.
10. Redact cookie trong log, telemetry, báo lỗi và dữ liệu kiểm thử.

## 7. Lập inventory cookie trong web attack surface

Kiểm kê cookie giúp đội ngũ biết ứng dụng đang lưu trạng thái gì và các giá trị đó được gửi đến đâu. Inventory nên bao gồm cookie do ứng dụng tạo, cookie do reverse proxy hoặc CDN tạo, cookie của nhà cung cấp tích hợp và cookie được đặt bởi các subdomain liên quan.

Có thể thu thập bằng chứng từ:

- Header `Set-Cookie` trong phản hồi của các luồng đăng nhập, đăng xuất, làm mới phiên và thao tác nghiệp vụ.
- Header `Cookie` trong request ở các luồng trình duyệt khác nhau.
- Developer Tools của trình duyệt trong môi trường kiểm thử được phép.
- Mã nguồn, middleware, framework session, cấu hình reverse proxy và API gateway.
- WAF, CDN, load balancer, identity provider và dịch vụ bên thứ ba.
- Kiểm thử tự động cho các thuộc tính cookie trong môi trường development/staging.

Với mỗi cookie, ghi nhận tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Cookie name | Tên cookie, không lưu giá trị phiên thật vào tài liệu inventory |
| Chủ thể tạo | Ứng dụng, framework, proxy, CDN, IdP hoặc bên thứ ba |
| Mục đích | Session, xác thực, CSRF, tùy chọn, phân tích hoặc cân bằng tải |
| Domain scope | Host-only hay có Domain; các subdomain nhận cookie |
| Path | Đường dẫn được áp dụng |
| Secure / HttpOnly | Trạng thái hai thuộc tính và lý do nếu thiếu |
| SameSite | Strict, Lax, None hoặc không khai báo |
| Thời hạn | Session cookie, Max-Age hoặc Expires |
| Partitioned | Có dùng cookie phân vùng và trình duyệt mục tiêu |
| Dữ liệu | Loại giá trị: opaque ID, token, preference hoặc dữ liệu khác; không ghi bí mật thực |
| Endpoint liên quan | Luồng tạo, đọc, làm mới và xóa cookie |
| Rủi ro và kiểm soát | CSRF, XSS, phạm vi domain, logging, cache và biện pháp giảm thiểu |
| Chủ sở hữu | Nhóm ứng dụng và nhóm chịu trách nhiệm bảo mật |
| Bằng chứng | Phản hồi đã redacted, cấu hình và ngày xác minh |

Ví dụ inventory đã loại bỏ giá trị thật:

| Cookie | Mục đích | Cấu hình | Nhận xét |
|---|---|---|---|
| `__Host-session` | Phiên đăng nhập | Host-only, Path `/`, Secure, HttpOnly, SameSite Lax | Cookie xác thực chính; cần quản lý timeout và thu hồi phía máy chủ |
| `csrf_token` | Chống CSRF | Secure, Path `/`, SameSite Lax; không HttpOnly nếu thiết kế cần JavaScript đọc token | Xác minh cơ chế token và cách so khớp với request |
| `ui_language` | Lưu tùy chọn ngôn ngữ | Host-only, thời hạn 30 ngày, không chứa dữ liệu nhạy cảm | Có thể là persistent cookie nếu người dùng cần ghi nhớ tùy chọn |
| `analytics_id` | Phân tích | Phụ thuộc nhà cung cấp và chính sách đồng ý | Rà soát mục đích, thời hạn, chia sẻ dữ liệu và yêu cầu quyền riêng tư |

Ví dụ chỉ minh họa cách phân loại. Thuộc tính thực tế phải được xác nhận từ phản hồi và cấu hình của ứng dụng. Cookie CSRF có thể được thiết kế theo nhiều mẫu; không nên thêm hoặc bỏ `HttpOnly` mà không hiểu cách framework đọc và xác minh token.

## 8. Quy trình review và xác minh cookie

### Bước 1: Xác định phạm vi ứng dụng và luồng

Liệt kê hostname, subdomain, ứng dụng, môi trường và các luồng có thể tạo hoặc sử dụng cookie: đăng nhập, SSO, callback OAuth/OIDC, refresh token, đăng xuất, thanh toán, upload, dashboard và tích hợp nhúng. Xác định các bên thứ ba có thể đặt cookie hoặc nhận request chứa cookie.

### Bước 2: Thu thập Set-Cookie và Cookie header

Dùng môi trường kiểm thử để ghi nhận phản hồi và request. Đăng nhập, đăng xuất, làm mới phiên và thử các luồng cross-site được thiết kế hợp lệ. Redact toàn bộ giá trị cookie trước khi lưu bằng chứng; chỉ giữ tên, thuộc tính, endpoint và metadata cần thiết.

Một phản hồi có thể chứa nhiều header `Set-Cookie`. Không gộp các header này thành một chuỗi phân tách bằng dấu phẩy trong công cụ xử lý vì thuộc tính `Expires` có thể chứa dấu phẩy và việc gộp sai có thể làm hỏng cách phân tích. Giữ từng header riêng biệt khi thu thập và kiểm tra.

### Bước 3: Đánh giá phạm vi và thuộc tính

Kiểm tra Domain, Path, Secure, HttpOnly, SameSite, thời hạn và Partitioned. Xác định cookie nào mang quyền xác thực, cookie nào chỉ lưu tùy chọn và cookie nào thuộc bên thứ ba. Tìm các cookie trùng tên, cookie có Domain rộng, cookie xác thực không có Secure/HttpOnly hoặc cookie persistent có thời hạn dài bất thường.

### Bước 4: Đánh giá luồng phiên và CSRF

Kiểm tra session ID có đổi sau đăng nhập hay không, phiên có bị thu hồi sau logout không, thời hạn có được kiểm soát phía máy chủ không và các hành động thay đổi trạng thái có CSRF protection phù hợp không. Xác minh cả luồng cùng site, cross-site và tích hợp SSO theo phạm vi được phép.

### Bước 5: Kiểm tra subdomain và cookie collision

Rà soát ứng dụng ở các subdomain, cookie dùng chung Domain, tên cookie trùng nhau và các đường dẫn khác nhau. Đánh giá xem một subdomain ít tin cậy có thể đặt cookie ảnh hưởng đến ứng dụng chính hay không. Ưu tiên host-only cookie và prefix `__Host-` cho cookie nhạy cảm khi phù hợp.

### Bước 6: Kiểm tra logging, cache và bên thứ ba

Xác minh cookie không xuất hiện nguyên giá trị trong log, APM, error tracking, ticket hoặc dữ liệu replay. Kiểm tra CDN/reverse proxy không cache nội dung cá nhân hóa cho sai người dùng. Rà soát cookie của bên thứ ba theo mục đích, thời hạn, chính sách đồng ý và phạm vi chia sẻ.

### Bước 7: Ghi nhận phát hiện và xác minh sau khắc phục

Gắn từng phát hiện với cookie name, hostname, endpoint, thuộc tính, luồng nghiệp vụ, chủ sở hữu và bằng chứng đã redacted. Sau khi thay đổi, thu thập lại header và kiểm tra các luồng đăng nhập, đăng xuất, SSO, CSRF và nghiệp vụ liên quan để xác nhận cấu hình mới hoạt động đúng.

## 9. Ví dụ: cookie phiên dùng chung trên các subdomain

Giả sử một tổ chức có ba ứng dụng:

- `app.example.test`: cổng khách hàng.
- `admin.example.test`: giao diện quản trị.
- `preview.example.test`: môi trường xem trước nội dung do nhóm nội dung quản lý.

Nếu cổng khách hàng đặt cookie phiên với `Domain=example.test`, cookie có thể được gửi đến cả ba host phù hợp. Nếu `preview` có mã nguồn hoặc quyền vận hành kém chặt chẽ, nó trở thành một phần của bề mặt tiếp cận cookie phiên. Một lỗi XSS trên subdomain hoặc khả năng đặt cookie cùng tên có thể làm tăng nguy cơ lạm dụng.

Thiết kế an toàn hơn có thể dùng host-only cookie cho từng ứng dụng, tên cookie khác nhau và `__Host-` cho phiên nhạy cảm. Nếu cần SSO, nên dùng luồng liên kết danh tính có kiểm soát, redirect URI chính xác và token có thời hạn thay vì chia sẻ trực tiếp cookie phiên trên toàn domain. Các ứng dụng quản trị có thể được đặt trên miền riêng hoặc được bảo vệ bằng lớp truy cập riêng tùy kiến trúc.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    Browser["Trình duyệt người dùng"]
    Browser --> App["app.example.test"]
    Browser --> Admin["admin.example.test"]
    Browser --> Preview["preview.example.test"]
    App --> AppSession["Host-only session cookie"]
    Admin --> AdminSession["Host-only admin cookie"]
    Preview --> PreviewCookie["Cookie riêng cho preview"]
    App -. "SSO qua luồng redirect và token có thời hạn" .-> IdP["Identity Provider"]
    Admin -. "SSO qua luồng redirect và token có thời hạn" .-> IdP
```

Sơ đồ chỉ mô tả cách tách cookie theo host và luồng SSO ở mức khái niệm. Triển khai thực tế cần xác định rõ domain của IdP, callback, thời hạn token, state/nonce và quy trình thu hồi phiên.

## 10. Sai lầm thường gặp

- **Chỉ đặt Secure mà bỏ HttpOnly:** cookie phiên vẫn có thể bị JavaScript đọc nếu xảy ra XSS.
- **Cho rằng HttpOnly ngăn mọi tác động của XSS:** script độc hại vẫn có thể gửi yêu cầu mang cookie.
- **Dùng SameSite như biện pháp CSRF duy nhất:** cần đánh giá token, Origin/Referer và các luồng nghiệp vụ.
- **Đặt Domain cho toàn bộ miền khi không cần:** làm cookie được gửi đến nhiều subdomain hơn mức cần thiết.
- **Dùng Path để cô lập ứng dụng:** Path không phải ranh giới phân quyền hoặc cô lập bảo mật đáng tin cậy.
- **Dùng port để tách cookie:** cookie không được phân tách theo port.
- **Không xoay vòng session ID sau đăng nhập:** có thể tạo điều kiện cho session fixation.
- **Chỉ xóa cookie ở trình duyệt khi logout:** phiên phía máy chủ có thể vẫn còn hợp lệ.
- **Để cookie persistent quá lâu:** tăng thời gian giá trị bị đánh cắp có thể được phát lại.
- **Ghi Cookie header vào log:** tạo thêm nơi lưu trữ bearer token có thể bị lộ.
- **Cho rằng CORS ngăn CSRF:** CORS không thay thế CSRF protection.
- **Không rà soát cookie của CDN, IdP và bên thứ ba:** bỏ sót một phần đáng kể của web attack surface.

## 11. Tự kiểm tra

1. Khác biệt giữa host-only cookie và cookie có `Domain=example.test` là gì? Khi nào nên chọn mỗi loại?
2. Vì sao `HttpOnly` giảm nguy cơ đánh cắp cookie trực tiếp nhưng không ngăn được mọi hành động XSS?
3. `SameSite=Lax` hỗ trợ giảm CSRF như thế nào và vì sao vẫn cần biện pháp bổ sung?
4. Vì sao session ID nên được thay mới sau khi đăng nhập thành công và thu hồi ở phía máy chủ khi logout?
5. Một ứng dụng có hai cookie cùng tên nhưng khác Path hoặc Domain. Những rủi ro nào có thể xuất hiện khi máy chủ phân tích request?
6. Vì sao một cookie phiên không nên được chia sẻ trên mọi subdomain chỉ để đơn giản hóa đăng nhập?
7. Những trường nào cần có trong inventory để một nhóm khác có thể xác minh cookie mà không cần lưu giá trị bí mật?

Khi trả lời được các câu hỏi này, bạn có thể xem cookie như một phần của bề mặt tấn công web: xác định cookie nào mang quyền, hiểu phạm vi trình duyệt gửi chúng, đánh giá rủi ro phiên và CSRF, kiểm tra các thuộc tính bảo vệ và duy trì inventory có bằng chứng. Việc quản lý tốt cookie cần gắn với thiết kế phiên, kiểm soát truy cập, bảo vệ ứng dụng, logging và theo dõi thay đổi của toàn bộ hệ thống web.
