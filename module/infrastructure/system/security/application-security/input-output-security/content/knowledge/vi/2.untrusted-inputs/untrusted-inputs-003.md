# Header, cookie và giá trị từ client

## Mục tiêu và phạm vi

Trong ứng dụng, mọi dữ liệu đi qua ranh giới từ trình duyệt, ứng dụng di động, tích hợp bên ngoài hoặc một client HTTP bất kỳ đều phải được xem là không tin cậy. Header, cookie và tham số do client gửi có thể bị sửa, phát lại, gửi sai định dạng hoặc được tạo bởi chương trình tự động thay vì trình duyệt. Việc một giá trị thường do trình duyệt tự đặt không biến nó thành bằng chứng xác thực.

Bài học này thuộc chương **Nguồn dữ liệu không tin cậy** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Mục tiêu của miền là thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt kiểm tra đầu vào, chuẩn hóa, làm sạch và mã hóa đầu ra theo ngữ cảnh HTML, JavaScript, URL, JSON; từ đó giảm injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API hoặc shell.

Trọng tâm ở đây là nhận diện và xử lý an toàn ba nhóm dữ liệu thường bị đánh giá thấp:

- **HTTP header**: thông tin định tuyến, nguồn gốc yêu cầu, thông tin trình duyệt và các header do proxy chuyển tiếp.
- **Cookie**: dữ liệu được trình duyệt tự động gửi lại, thường được dùng để mang session hoặc tùy chọn của người dùng.
- **Giá trị khác từ client**: query string, path parameter, form, JSON body, trường ẩn, dữ liệu từ local storage được gửi lên, metadata tệp và thông điệp WebSocket.

## 1. Ranh giới tin cậy: client có thể khai báo, server phải xác minh

Client kiểm soát phần lớn nội dung của request. Kẻ tấn công có thể gọi API bằng curl, script hoặc proxy riêng, bỏ qua giao diện người dùng và gửi bất kỳ giá trị nào mà giao thức cho phép. Vì vậy:

- Không dùng `userId`, `role`, `isAdmin`, `tenantId`, giá tiền, trạng thái thanh toán hoặc quyền truy cập do client gửi làm căn cứ cấp quyền.
- Không xem `User-Agent`, `Referer`, `Origin`, `X-Forwarded-For` hay một header tùy chỉnh là danh tính đã được xác thực.
- Không tin giá trị cookie chỉ vì trình duyệt tự gửi cookie đó.
- Không xem kiểm tra ở JavaScript phía trình duyệt là biện pháp bảo vệ server. Client có thể bỏ qua hoặc thay đổi mọi kiểm tra phía client.
- Xác thực danh tính ở server, lấy danh tính từ principal/session đã được xác minh, sau đó kiểm tra quyền trên đúng tài nguyên và đúng tenant cho từng thao tác.

Ví dụ, một request cập nhật hồ sơ có thể chứa `{"userId":"42","displayName":"An"}`. Nếu người dùng đang đăng nhập là tài khoản 17, server phải lấy danh tính 17 từ session đã xác thực và kiểm tra quyền cập nhật hồ sơ đích. Trường `userId` trong body không được phép ghi đè danh tính đó. Nếu API không cần trường `userId`, hãy từ chối trường dư hoặc bỏ qua nó theo một chính sách rõ ràng; tuyệt đối không bind toàn bộ body vào đối tượng miền có cả trường quyền hạn.

Đối với hệ thống đa tenant, tenant hiện hành phải đến từ ngữ cảnh đã xác minh của người dùng hoặc từ quy tắc định tuyến tin cậy ở server. Sau đó server vẫn phải kiểm tra bản ghi đích thuộc tenant đó. Việc thay một ID trong URL hoặc JSON không được phép mở quyền đọc hay sửa dữ liệu của tenant khác.

## 2. Xử lý HTTP header

### 2.1. Phân loại header theo mức độ tin cậy

Header là dữ liệu đầu vào. Tên header không phân biệt chữ hoa và chữ thường theo HTTP, còn giá trị có thể do client tự chọn, do trình duyệt tạo hoặc do proxy thêm/sửa. Hãy phân biệt nguồn gốc thực tế thay vì suy luận từ tên:

| Nhóm | Ví dụ | Cách sử dụng an toàn |
| --- | --- | --- |
| Header mô tả client | `User-Agent`, `Accept-Language`, `Accept` | Chỉ dùng cho nội dung tùy chọn, thống kê hoặc trải nghiệm; không dùng để cấp quyền. |
| Header nguồn gốc trình duyệt | `Origin`, `Referer`, `Sec-Fetch-Site` | Có thể là tín hiệu hỗ trợ kiểm tra CSRF hoặc chính sách trình duyệt; client ngoài trình duyệt có thể giả mạo chúng. |
| Header định tuyến | `Host`, `:authority`, `Forwarded`, `X-Forwarded-Host` | Chỉ tin theo cấu hình máy chủ/proxy được quản lý; xác thực host được phép trước khi tạo URL tuyệt đối hoặc chọn tenant. |
| Header địa chỉ client | `Forwarded`, `X-Forwarded-For`, `X-Real-IP` | Chỉ lấy từ proxy tin cậy đã được cấu hình; không dùng trực tiếp giá trị do request Internet gửi vào. |
| Header xác thực | `Authorization` | Xác minh token/chứng thư theo cơ chế đã chọn; không ghi nguyên giá trị vào log. |
| Header do ứng dụng tự định nghĩa | `X-User-Role`, `X-Internal-User`, `X-Tenant` | Không tin nếu client có thể gửi tới endpoint; proxy phải xóa header giả rồi mới chèn giá trị đã xác minh nếu kiến trúc thực sự cần. |

Ngay cả `Origin` và `Sec-Fetch-Site` cũng không phải bằng chứng mật mã về người dùng. Trình duyệt thường đặt chúng theo ngữ cảnh trang, nhưng một client tùy ý có thể tự tạo request với các header này. Chúng hữu ích trong chính sách chống CSRF dành cho trình duyệt khi kết hợp với xác thực cookie và kiểm tra server, không thay thế xác thực hay phân quyền.

### 2.2. Không tin mù quáng header do proxy chuyển tiếp

Ứng dụng thường chạy sau load balancer, reverse proxy hoặc API gateway. Các proxy có thể bổ sung `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` và `X-Forwarded-Host`. Nếu ứng dụng đọc các header này từ mọi request mà không xác định proxy nào được tin cậy, client có thể tự khai một IP, scheme hoặc host khác.

Thiết kế an toàn cần bảo đảm:

1. Chỉ các proxy có địa chỉ hoặc danh tính đã cấu hình mới được phép cung cấp thông tin chuyển tiếp.
2. Proxy ở ranh giới Internet xóa các header chuyển tiếp do client tự gửi, rồi tạo lại giá trị dựa trên kết nối mà proxy quan sát được.
3. Ứng dụng chỉ diễn giải đúng số hop hoặc chuỗi proxy đã cấu hình; không chọn tùy tiện phần tử đầu tiên hay cuối cùng của chuỗi.
4. `Host` hoặc host chuyển tiếp phải khớp allowlist của ứng dụng trước khi dùng để dựng link đăng nhập, link đặt lại mật khẩu, redirect hoặc chọn tenant.
5. IP lấy từ proxy chỉ phục vụ mục đích phù hợp như ghi nhận nguồn truy cập hoặc giới hạn tốc độ. Không dùng IP đơn lẻ làm danh tính hay cơ chế xác thực.

Ví dụ, link đặt lại mật khẩu nên được dựng từ `PUBLIC_BASE_URL` đã cấu hình trong môi trường triển khai. Nếu lấy host trực tiếp từ request, kẻ tấn công có thể gửi host giả để khiến email chứa liên kết trỏ tới tên miền do họ kiểm soát.

### 2.3. Xử lý header sai định dạng và header trùng lặp

Để tránh khác biệt diễn giải giữa CDN, proxy, web server và ứng dụng:

- Dùng HTTP server/framework đã được duy trì để phân tích request; tránh tự đọc hoặc tự tách chuỗi header thô.
- Đặt giới hạn kích thước header, số lượng header và tổng kích thước request phù hợp với nhu cầu.
- Với header có ý nghĩa bảo mật hoặc ảnh hưởng cách phân định body, từ chối request sai định dạng hoặc có nhiều cách diễn giải. Đặc biệt, cấu hình proxy và backend phải thống nhất cách xử lý `Content-Length` và `Transfer-Encoding` để giảm nguy cơ request smuggling.
- Hiểu quy tắc riêng của từng header. Không gộp tất cả header trùng tên theo một quy tắc chung; ví dụ `Set-Cookie` có ngữ nghĩa nhiều dòng riêng và không nên nối bằng dấu phẩy.
- Nếu ứng dụng tự định nghĩa header chứa dữ liệu nghiệp vụ, quy định một định dạng rõ ràng, giới hạn độ dài và từ chối giá trị ngoài định dạng.

Không tự sửa một header mơ hồ bằng cách chọn giá trị thuận tiện. Nếu proxy và backend có thể chọn hai cách hiểu khác nhau, hãy sửa cấu hình hoặc từ chối request tại ranh giới.

### 2.4. Ngăn chèn header và log injection

Giá trị header có thể đi vào response header, log, tên tệp hoặc thông báo lỗi. Ký tự xuống dòng CR/LF và các ký tự điều khiển có thể làm hỏng ranh giới bản ghi hoặc tạo thêm dòng header nếu được nối vào chuỗi thô.

- Không ghép chuỗi từ input để tự tạo dòng `Location`, `Set-Cookie` hoặc header response.
- Dùng API của framework để đặt header; kiểm tra cú pháp, giới hạn độ dài và từ chối CR/LF hoặc ký tự điều khiển ở những trường không cho phép chúng.
- Không chỉ xóa ký tự nguy hiểm rồi tiếp tục dùng một giá trị không rõ cấu trúc. Hãy parse theo định dạng mong đợi và từ chối dữ liệu không hợp lệ.
- Khi ghi log, dùng logger có hỗ trợ trường có cấu trúc và giữ giá trị đầu vào trong một field riêng. Logger phải escape hoặc mã hóa ký tự điều khiển để một giá trị không thể giả làm dòng log mới.

## 3. Xử lý cookie và session

### 3.1. Cookie là dữ liệu client có thể sửa và phát lại

Cookie được lưu ở phía client. Người dùng có thể xem, xóa, sửa hoặc gửi lại cookie; một client tự viết cũng có thể gửi cookie tùy ý. Vì vậy cookie không tự chứng minh quyền sở hữu tài khoản, vai trò hoặc trạng thái nghiệp vụ.

Với session đăng nhập, lựa chọn phổ biến là lưu một mã session ngẫu nhiên, khó đoán trong cookie và lưu trạng thái session ở server. Server tra cứu mã đó, kiểm tra hạn dùng, trạng thái thu hồi và gắn nó với principal đã xác thực. Mã session cần được tạo bằng bộ sinh số ngẫu nhiên mật mã, có đủ entropy và không chứa thông tin có thể suy đoán.

Cookie được ký bằng HMAC có thể giúp phát hiện nội dung bị sửa, nhưng chữ ký không mã hóa dữ liệu. Người dùng vẫn có thể đọc nội dung cookie đã ký. Cookie có chữ ký cũng có thể bị phát lại cho đến khi hết hạn hoặc bị thu hồi. Nếu cần bảo mật nội dung, dùng cơ chế mã hóa có xác thực được thiết kế đúng; với session nhạy cảm, mã session opaque và trạng thái phía server thường dễ thu hồi hơn.

Không lưu mật khẩu, khóa bí mật, dữ liệu thanh toán hoặc thông tin nhạy cảm không cần thiết trong cookie. Không coi việc mã hóa cookie là thay thế cho hạn dùng, thu hồi, xoay vòng session và kiểm tra quyền.

### 3.2. Đặt thuộc tính cookie an toàn

Cookie session nên có các thuộc tính phù hợp với luồng ứng dụng. Ví dụ:

```http
Set-Cookie: __Host-session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Ý nghĩa của các thuộc tính:

- `Secure`: chỉ gửi cookie qua kết nối HTTPS. Toàn bộ ứng dụng phải được triển khai qua HTTPS để tránh phụ thuộc vào ngoại lệ hoặc cấu hình sai ở một endpoint.
- `HttpOnly`: JavaScript phía trang không đọc trực tiếp được cookie. Điều này giảm khả năng đánh cắp cookie bằng một số kiểu XSS, nhưng XSS vẫn có thể thực hiện hành động thay mặt người dùng trong phiên hiện tại.
- `SameSite=Lax` hoặc `SameSite=Strict`: hạn chế một số request cross-site tự động mang cookie. Chọn giá trị dựa trên luồng đăng nhập, thanh toán và tích hợp thực tế.
- `SameSite=None`: chỉ dùng khi cần gửi cookie trong ngữ cảnh cross-site và phải đi cùng `Secure`; khi đó cần kiểm soát CSRF phù hợp.
- `Path` và `Domain`: giới hạn phạm vi gửi cookie. Thuộc tính này hỗ trợ giảm phạm vi, nhưng không nên được xem là ranh giới cô lập bảo mật giữa các ứng dụng cùng host.

Tiền tố `__Host-` yêu cầu cookie được đặt với `Secure`, `Path=/` và không có thuộc tính `Domain`. Điều này giúp tránh một subdomain đặt cookie cùng tên có phạm vi rộng. Tiền tố `__Secure-` yêu cầu `Secure` nhưng không có toàn bộ ràng buộc của `__Host-`.

Không nối nhiều dòng `Set-Cookie` thành một dòng bằng dấu phẩy. Khi server cần đặt nhiều cookie, hãy dùng API response hỗ trợ nhiều header `Set-Cookie` độc lập.

### 3.3. Quản lý vòng đời session

Session an toàn cần có vòng đời rõ ràng:

1. Tạo session ID mới bằng nguồn ngẫu nhiên mật mã sau khi xác thực thành công.
2. Xoay vòng session ID sau đăng nhập, thay đổi mật khẩu, nâng quyền hoặc thay đổi sự kiện bảo mật quan trọng để ngăn session fixation.
3. Đặt thời hạn không hoạt động và thời hạn tuyệt đối; gia hạn theo chính sách được xác định rõ.
4. Khi logout, thu hồi session ở server và xóa cookie bằng cùng tên, `Path` và `Domain` đã dùng khi tạo cookie.
5. Thu hồi session khi phát hiện rủi ro hoặc khi tài khoản bị vô hiệu hóa theo chính sách.
6. Không đưa session ID vào URL, log, thông báo lỗi, analytics hoặc dữ liệu theo dõi.

Cookie trùng tên hoặc được gửi trong nhiều phạm vi có thể tạo ra kết quả parse không nhất quán giữa các thành phần. Với cookie định danh session, hãy dùng một parser thống nhất và từ chối trường hợp mơ hồ theo chính sách của ứng dụng; không để hai lớp middleware chọn hai giá trị khác nhau.

### 3.4. Cookie và CSRF

Trình duyệt tự động đính kèm cookie phù hợp với domain, path và chính sách SameSite khi gửi request. Hành vi này tạo ra nguy cơ Cross-Site Request Forgery (CSRF): một trang khác có thể khiến trình duyệt người dùng gửi request tới ứng dụng đang đăng nhập.

Để giảm CSRF:

- Không thực hiện thay đổi trạng thái bằng `GET`; dùng method phù hợp và kiểm tra quyền cho mọi thao tác thay đổi.
- Đặt `SameSite` phù hợp, thường bắt đầu đánh giá từ `Lax`, và kiểm tra tác động tới các luồng cần cross-site.
- Với thao tác nhạy cảm, dùng CSRF token gắn với session hoặc cơ chế tương đương.
- Kiểm tra `Origin` theo allowlist chính xác cho request trình duyệt có cookie; có thể dùng `Referer` như phương án hỗ trợ khi phù hợp, nhưng phải xử lý trường hợp header vắng mặt theo chính sách.
- Cân nhắc `Sec-Fetch-Site` như tín hiệu bổ sung, không dùng nó làm cơ chế xác thực duy nhất.
- Giữ CORS ở phạm vi origin, method và header thực sự cần. CORS không thay thế CSRF token hoặc kiểm tra nguồn gốc đối với endpoint xác thực bằng cookie.

XSS và CSRF là hai vấn đề liên quan nhưng khác nhau. `HttpOnly` giúp JavaScript khó đọc cookie, còn CSRF token và chính sách nguồn gốc giúp kiểm soát request được gửi tự động. Một ứng dụng vẫn cần cả phòng chống XSS lẫn CSRF.

## 4. Kiểm tra giá trị do client gửi

### 4.1. Kiểm tra theo schema và ngữ nghĩa

Kiểm tra đầu vào (input validation) xác định dữ liệu có đúng cấu trúc và quy tắc nghiệp vụ mà endpoint chấp nhận hay không. Nên thực hiện ở server, gần ranh giới tiếp nhận request, trước khi dữ liệu được dùng trong thao tác nhạy cảm.

Một schema đầu vào nên quy định:

- Kiểu dữ liệu chính xác: chuỗi, số nguyên, số thập phân, boolean, mảng hoặc object.
- Trường bắt buộc và trường tùy chọn; chính sách đối với trường không được khai báo.
- Giới hạn độ dài chuỗi, kích thước mảng, độ sâu object và tổng kích thước payload.
- Miền giá trị: số dương, khoảng ngày hợp lệ, enum được phép, định dạng ID hoặc mã quốc gia.
- Quy tắc nghiệp vụ và quan hệ giữa các trường, ví dụ ngày kết thúc không trước ngày bắt đầu.
- Quy tắc về giá trị rỗng, khoảng trắng, Unicode và dữ liệu trùng lặp.

Ưu tiên allowlist: mô tả những gì được phép thay vì cố liệt kê mọi chuỗi nguy hiểm. Một trường tên hiển thị có thể chấp nhận Unicode và dấu câu hợp lệ với giới hạn độ dài; trường trạng thái đơn hàng chỉ chấp nhận một tập enum nhỏ. Không áp dụng một regex chung cho mọi loại dữ liệu.

Ví dụ, endpoint cập nhật hồ sơ chỉ cần `displayName` và `bio` thì schema nên cho phép đúng hai trường này. Không bind trực tiếp JSON request vào entity có các trường `role`, `isVerified`, `balance` hoặc `tenantId`. Cách bind hàng loạt (mass assignment) có thể khiến một trường không hiển thị trong giao diện vẫn bị client gửi lên để thay đổi trạng thái đặc quyền.

### 4.2. Tách xác thực dữ liệu khỏi phân quyền

Validation trả lời câu hỏi “giá trị này có đúng định dạng và quy tắc đầu vào không?”. Authorization trả lời câu hỏi “người dùng hiện tại có được phép thực hiện hành động này trên tài nguyên này không?”. Hai bước phải được thực hiện độc lập.

Một UUID đúng định dạng vẫn có thể trỏ tới tài liệu của người khác. Một `tenantId` hợp lệ vẫn có thể không thuộc người dùng hiện tại. Một số tiền dương vẫn có thể vượt hạn mức hoặc không khớp với giá server đã tính. Do đó, sau khi parse và validate, server cần kiểm tra quyền truy cập theo principal đã xác thực, tài nguyên đích và trạng thái nghiệp vụ hiện tại.

### 4.3. Giới hạn tài nguyên và xử lý dữ liệu bất thường

Input hợp lệ về cú pháp vẫn có thể gây cạn tài nguyên. Đặt giới hạn phù hợp cho kích thước body, số phần tử, độ sâu JSON, độ dài header/cookie, thời gian xử lý, số lần thử và số request. Với endpoint tìm kiếm hoặc lọc, giới hạn page size, số điều kiện và phạm vi truy vấn.

Không âm thầm chuyển một giá trị sai thành giá trị mặc định có quyền cao hơn. Khi dữ liệu không hợp lệ, trả lỗi có cấu trúc, không tiết lộ stack trace, câu SQL, đường dẫn nội bộ hoặc bí mật cấu hình. Ghi nhận đủ thông tin vận hành nhưng phải che token, cookie, mật khẩu và dữ liệu cá nhân nhạy cảm.

## 5. Phân biệt canonicalization, validation, sanitization và output encoding

Bốn kỹ thuật này giải quyết các vấn đề khác nhau và không thể thay thế tùy tiện cho nhau.

| Kỹ thuật | Câu hỏi cần trả lời | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Canonicalization (chuẩn hóa)** | Các cách biểu diễn tương đương có được đưa về một dạng nhất quán trước khi so sánh hoặc kiểm tra không? | Chuẩn hóa Unicode theo chính sách, giải mã URL đúng một lần, chuẩn hóa đường dẫn. | Không tự làm dữ liệu an toàn; giải mã lặp lại có thể mở ra cách diễn giải mới. |
| **Input validation (kiểm tra đầu vào)** | Giá trị có đúng schema, miền giá trị và quy tắc nghiệp vụ được phép không? | ID phải đúng định dạng; page size nằm trong giới hạn; enum thuộc danh sách cho phép. | Không ngăn XSS hoặc injection nếu giá trị hợp lệ được đưa vào sink sai cách. |
| **Sanitization (làm sạch)** | Có cần biến đổi nội dung để chỉ giữ lại một tập cấu trúc hoặc phần tử được phép không? | Dùng HTML sanitizer theo allowlist khi cho phép người dùng viết rich text. | Không phải bộ lọc chuỗi tổng quát; có thể làm hỏng nội dung và vẫn sai ngữ cảnh nếu dùng nhầm. |
| **Output encoding (mã hóa đầu ra theo ngữ cảnh)** | Khi đưa dữ liệu vào một cú pháp đích, làm sao để dữ liệu vẫn được hiểu là dữ liệu thay vì cú pháp? | HTML-escape khi hiển thị text; encode URL component; dùng JSON serializer. | Phải chọn đúng ngữ cảnh và đúng vị trí; HTML encoding không bảo vệ một giá trị trong JavaScript hay URL. |

### 5.1. Canonicalization: thống nhất cách diễn giải

Một giá trị có thể có nhiều biểu diễn: ký tự Unicode có thể ở dạng tổ hợp khác nhau; URL có thể chứa percent-encoding; đường dẫn có thể chứa `.` hoặc `..`; tên miền có thể có chữ hoa/thường hoặc biểu diễn quốc tế. Nếu proxy, ứng dụng và hệ thống lưu trữ chuẩn hóa khác nhau, kiểm tra có thể được thực hiện trên một giá trị trong khi thành phần sau sử dụng giá trị khác.

Quy trình nên có một parser đáng tin cậy cho từng định dạng, một chính sách canonicalization được xác định rõ và một biểu diễn chuẩn dùng nhất quán cho kiểm tra, phân quyền và thao tác tiếp theo. Chỉ giải mã theo đúng tầng giao thức; không giải mã lặp lại một giá trị vì có thể biến dữ liệu tưởng như vô hại thành dấu phân cách hoặc đường dẫn đặc biệt.

Ví dụ, nếu một endpoint nhận tên tệp hoặc đường dẫn do client cung cấp, hãy dùng API đường dẫn của nền tảng để chuẩn hóa và xác minh đường dẫn kết quả vẫn nằm trong thư mục gốc được phép. Không tự thay `../` bằng chuỗi rỗng: các biến thể mã hóa hoặc cách phân tách đường dẫn của hệ điều hành có thể làm phép thay thế đó vô hiệu.

### 5.2. Sanitization: chỉ dùng khi cần biến đổi nội dung

Sanitization phù hợp khi sản phẩm chủ động cho phép một phần nội dung có cấu trúc do người dùng tạo, ví dụ bài viết rich text. Khi đó dùng thư viện sanitizer được duy trì, cấu hình allowlist thẻ, thuộc tính và giao thức; loại bỏ script, handler sự kiện và URL nguy hiểm theo chính sách.

Không dùng các cách như xóa mọi dấu nháy, dấu ngoặc nhọn hoặc từ khóa `script` làm biện pháp chống XSS tổng quát. Chúng vừa phá dữ liệu hợp lệ vừa bỏ sót nhiều cách biểu diễn. Nếu trường chỉ cần văn bản thuần, giữ dữ liệu theo schema và mã hóa đúng lúc hiển thị. Nếu trường cho phép HTML, sanitizer phải hiểu HTML bằng parser phù hợp và cần được cập nhật khi có lỗ hổng mới.

### 5.3. Output encoding: bảo vệ tại nơi dữ liệu được sử dụng

Dữ liệu có thể hợp lệ khi nhập nhưng vẫn nguy hiểm khi ghép vào một ngôn ngữ khác. Một tên hiển thị hợp lệ có thể chứa dấu nháy hoặc dấu ngoặc; nếu chèn thẳng vào HTML, JavaScript, URL, SQL hoặc lệnh shell, nó có thể bị diễn giải như cú pháp. Hãy chọn cơ chế an toàn theo từng sink:

| Ngữ cảnh sử dụng | Biện pháp phù hợp | Điều cần tránh |
| --- | --- | --- |
| HTML text node | Template engine có auto-escaping hoặc API đặt text như `textContent`. | Ghép input vào `innerHTML` hoặc template không escape. |
| HTML attribute | Bộ mã hóa thuộc tính HTML; chỉ dùng tên thuộc tính cố định và giá trị được kiểm tra. | Đưa input vào thuộc tính sự kiện như `onclick`, hoặc tự ghép markup. |
| JavaScript | Tránh nhúng dữ liệu không tin cậy vào mã script; truyền dữ liệu qua JSON/API và đọc bằng DOM API. Nếu bắt buộc nhúng, dùng serializer an toàn cho đúng ngữ cảnh script. | Tự escape dấu nháy rồi nối vào chuỗi JavaScript. JSON stringify đơn thuần không phải lúc nào cũng đủ an toàn khi kết quả được đặt trực tiếp trong thẻ `script`. |
| URL | Parse URL bằng thư viện chuẩn, allowlist scheme/host khi điều hướng; encode riêng từng path segment hoặc query parameter. | Encode cả URL như một chuỗi duy nhất hoặc cho phép scheme tùy ý như `javascript:`. |
| JSON response | Dùng JSON serializer của framework và `Content-Type: application/json`. | Ghép JSON bằng chuỗi hoặc đưa dữ liệu bí mật vào response không cần thiết. |
| SQL | Dùng prepared statement/parameterized query; allowlist riêng cho tên cột hoặc chiều sắp xếp nếu cần. | Nối input vào câu SQL. |
| Shell | Tránh gọi shell; dùng API chuyên biệt hoặc truyền đối số dưới dạng mảng cho process API. | Tạo command string bằng cách nối input rồi thực thi qua shell. |
| Log | Logger có cấu trúc, escape ký tự điều khiển và che dữ liệu nhạy cảm. | Ghi trực tiếp token, cookie hoặc chuỗi nhiều dòng do client gửi. |

Output encoding phải được thực hiện tại điểm xuất dữ liệu và theo ngữ cảnh thực tế. Không mã hóa HTML một lần rồi lưu vĩnh viễn như thể dữ liệu đã an toàn cho mọi nơi; cùng một giá trị có thể được hiển thị trong HTML, trả về JSON hoặc dùng làm thành phần URL ở các thời điểm khác nhau.

## 6. Khi header, cookie và input đi vào các sink nhạy cảm

### 6.1. SQL và truy vấn dữ liệu

Không nối query parameter, cookie hoặc header vào câu SQL. Dùng tham số cho giá trị dữ liệu. Với thành phần không thể parameterize như tên bảng, tên cột hoặc `ORDER BY`, ánh xạ từ enum/allowlist do server định nghĩa sang tên cố định. Đồng thời kiểm tra quyền truy cập bản ghi; câu truy vấn an toàn về cú pháp vẫn có thể đọc nhầm tenant nếu thiếu điều kiện phân quyền.

### 6.2. Lệnh hệ điều hành

Không lấy header, cookie, tên tệp hoặc query parameter để tạo command string rồi chuyển cho shell. Nếu cần gọi công cụ hệ điều hành, ưu tiên thư viện/API chuyên biệt; nếu bắt buộc chạy process, dùng đường dẫn executable cố định, truyền từng đối số qua API không khởi chạy shell, giới hạn giá trị được phép và chạy với quyền hệ điều hành tối thiểu. Không cho client quyết định executable, option đặc quyền hoặc biến môi trường nhạy cảm.

### 6.3. Tệp tải lên và đường dẫn

Metadata tệp như tên, phần mở rộng, MIME type và đường dẫn tương đối đều do client kiểm soát. MIME type trong request không chứng minh nội dung thật. Với upload:

- Đặt giới hạn kích thước, số lượng và thời gian tải lên.
- Dùng allowlist loại tệp theo nhu cầu nghiệp vụ; kiểm tra phần mở rộng, MIME type và chữ ký nội dung như các tín hiệu độc lập.
- Tạo tên lưu trữ ở server thay vì dùng nguyên tên do client gửi; giữ tên hiển thị riêng và mã hóa khi hiển thị.
- Lưu tệp ngoài web root hoặc trong vùng lưu trữ riêng; không cho phép thực thi trực tiếp.
- Khi xử lý archive, chặn path traversal, symlink và giải nén vượt giới hạn dung lượng/số lượng tệp.
- Quét hoặc cách ly nội dung theo mức rủi ro; chỉ cho phép tải xuống qua endpoint có kiểm tra quyền.

Với đường dẫn do client yêu cầu, chuẩn hóa bằng thư viện hệ điều hành, giải quyết đường dẫn tuyệt đối và xác minh kết quả nằm bên trong thư mục gốc được phép. Không dựa vào kiểm tra tiền tố chuỗi đơn giản vì tên thư mục tương tự hoặc ký tự phân tách khác nhau có thể làm kiểm tra sai.

### 6.4. API response và log

API chỉ nên trả các trường được phép công khai. Dùng response DTO/serializer có allowlist thay vì serialize toàn bộ entity nội bộ; không để lộ session, token, hash mật khẩu, ghi chú nội bộ, stack trace hoặc dữ liệu của tenant khác. Với lỗi, trả mã và thông điệp ổn định cho client, còn chi tiết kỹ thuật được ghi trong hệ thống log có kiểm soát truy cập.

Log nên ghi sự kiện và các trường cần cho điều tra, chẳng hạn request ID, actor ID đã xác thực, kết quả kiểm tra quyền và mã lỗi. Che hoặc loại bỏ `Authorization`, cookie session, CSRF token, mật khẩu, secret và dữ liệu cá nhân nhạy cảm. Escape CR/LF và ký tự điều khiển trong trường do client gửi để tránh log forging. Đặt thời hạn lưu, phân quyền đọc và cơ chế bảo vệ tính toàn vẹn log.

## 7. Ví dụ luồng xử lý một request an toàn

Giả sử endpoint cho phép người dùng đổi tên hiển thị. Một luồng xử lý có thể được tổ chức như sau:

```ts
async function updateDisplayName(request, response) {
  // 1. Xác thực từ session đã được server kiểm tra.
  const actor = await requireAuthenticatedPrincipal(request);

  // 2. Parse body bằng parser chuẩn và schema có giới hạn.
  const input = parseJsonBody(request, { maxBytes: 16_384 });
  const data = validateSchema(input, {
    displayName: { type: "string", minLength: 1, maxLength: 80 },
    allowedKeys: ["displayName"]
  });

  // 3. Lấy tài nguyên đích từ ngữ cảnh đã xác thực hoặc route đã kiểm tra.
  const profile = await loadProfileForActor(actor, actor.userId);
  await authorize(actor, "profile:update", profile);

  // 4. Ghi đúng các trường đã cho phép; không bind toàn bộ request vào entity.
  await saveProfile(profile.id, { displayName: data.displayName });

  // 5. Trả DTO qua JSON serializer của framework.
  response.status(200).json({ displayName: data.displayName });
}
```

Đây là pseudocode minh họa thứ tự trách nhiệm; tên hàm cần được thay bằng API thực tế của framework. Điểm quan trọng là danh tính và quyền đến từ server, body được parse/validate theo schema, chỉ trường được phép mới được ghi, và response được serialize đúng định dạng.

Nếu `displayName` sau đó được hiển thị trong trang HTML, template phải tự escape hoặc giao diện dùng `textContent`. Nếu nó được đưa vào log, logger phải escape ký tự điều khiển. Nếu nó được dùng trong một truy vấn, câu truy vấn phải parameterize. Việc validation thành công ở đầu vào không làm mất yêu cầu bảo vệ tại từng sink.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Tin `X-Forwarded-For` từ mọi request | Client có thể giả IP, ảnh hưởng audit, rate limit hoặc logic tin cậy. | Chỉ tin proxy đã cấu hình; proxy biên xóa header giả và tạo lại. |
| Dùng `Host` để dựng link tuyệt đối | Có thể tạo link độc hại trong email hoặc redirect. | Dùng base URL cấu hình hoặc allowlist host. |
| Lưu role hoặc user ID trong cookie không được xác minh | Client có thể sửa để tự nâng quyền hoặc đổi danh tính. | Lấy principal từ session/token đã xác minh và phân quyền ở server. |
| Chỉ bật `HttpOnly` rồi bỏ qua CSRF | Cookie vẫn được trình duyệt gửi tự động; XSS cũng vẫn có thể thao tác trong phiên. | Kết hợp SameSite, CSRF token, kiểm tra nguồn gốc và phòng chống XSS. |
| Dùng regex xóa từ khóa nguy hiểm | Bỏ sót cách biểu diễn khác và làm hỏng dữ liệu hợp lệ. | Parse theo định dạng, validate theo allowlist và encode tại sink. |
| HTML-escape dữ liệu rồi dùng ở JavaScript hoặc URL | Mỗi ngữ cảnh có cú pháp và quy tắc escape khác nhau. | Dùng encoder/serializer dành riêng cho ngữ cảnh đích. |
| Bind toàn bộ JSON vào entity | Có thể cập nhật trường nội bộ hoặc trường đặc quyền ngoài ý muốn. | Dùng DTO/schema allowlist và ánh xạ từng trường được phép. |
| Ghi nguyên header/cookie vào log | Có thể lộ bí mật hoặc tạo log injection. | Redact dữ liệu nhạy cảm, log có cấu trúc và escape ký tự điều khiển. |

## 9. Kiểm tra và tiêu chí hoàn thành

Khi review một endpoint, hãy lần theo dữ liệu từ lúc nhận request tới nơi sử dụng cuối cùng. Có thể dùng checklist sau:

- [ ] Đã xác định mọi nguồn đầu vào: header, cookie, path, query, body, upload và thông điệp bất đồng bộ.
- [ ] Đã xác định thành phần nào được phép tạo hoặc ghi đè header chuyển tiếp; ứng dụng chỉ tin đúng proxy đã cấu hình.
- [ ] Header quan trọng được parse nhất quán; request mơ hồ, sai định dạng hoặc vượt giới hạn bị từ chối.
- [ ] Cookie session có `Secure`, `HttpOnly`, `SameSite` và phạm vi `Path`/`Domain` phù hợp; session được xoay vòng, hết hạn và thu hồi ở server.
- [ ] Các endpoint thay đổi trạng thái có biện pháp CSRF phù hợp với cách xác thực và luồng cross-site.
- [ ] Dữ liệu client được parse và validate theo schema, giới hạn tài nguyên và quy tắc nghiệp vụ.
- [ ] Danh tính, vai trò, tenant, giá và trạng thái đặc quyền được quyết định hoặc xác minh ở server.
- [ ] Canonicalization được định nghĩa theo từng định dạng, thực hiện nhất quán và không giải mã lặp lại.
- [ ] Sanitization chỉ được dùng cho nội dung có cấu trúc cần cho phép một phần; thư viện và allowlist được duy trì.
- [ ] Output encoding hoặc API an toàn được chọn đúng cho HTML, attribute, JavaScript, URL và JSON.
- [ ] SQL dùng parameterized query; process không chạy lệnh shell được ghép từ input; đường dẫn tệp được xác minh trong thư mục gốc cho phép.
- [ ] API chỉ trả trường được phép; log không chứa token/cookie/mật khẩu và xử lý ký tự điều khiển an toàn.
- [ ] Có kiểm thử cho giá trị rỗng, sai kiểu, quá dài, Unicode, dữ liệu trùng lặp, ký tự điều khiển, ID của người khác và request gửi trực tiếp không qua giao diện.

Kiểm thử cần bao gồm cả đường đi bình thường và đường đi bị từ chối. Ví dụ: gửi header chuyển tiếp giả từ client không nằm trong mạng proxy tin cậy; gửi cookie session hết hạn hoặc trùng tên; thay `tenantId`/`userId` trong body; gửi JSON có trường đặc quyền ngoài schema; đưa dấu nháy hoặc chuỗi có ký tự điều khiển vào tên hiển thị; và xác nhận các giá trị đó vẫn được xử lý an toàn khi hiển thị, ghi log hoặc dùng trong truy vấn.

## Kết luận

Header, cookie và mọi giá trị từ client đều nằm ngoài ranh giới tin cậy cho tới khi server parse, xác minh và áp dụng chính sách phù hợp. Header chuyển tiếp cần gắn với proxy tin cậy; cookie session cần được bảo vệ và quản lý vòng đời; dữ liệu nghiệp vụ cần schema, giới hạn và kiểm tra quyền phía server. Canonicalization giúp thống nhất cách diễn giải, validation quyết định dữ liệu có được chấp nhận, sanitization chỉ biến đổi nội dung theo allowlist khi cần, còn output encoding bảo vệ tại đúng ngữ cảnh sử dụng. Kết hợp các lớp này với API an toàn cho SQL, shell, tệp, API response và log sẽ giảm đáng kể nguy cơ injection, XSS và rò rỉ dữ liệu.
