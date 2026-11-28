# Public page: kiểm kê trang web công khai và bề mặt tương tác

**Public page** là trang hoặc tuyến nội dung web mà người dùng có thể truy cập từ Internet mà không cần được cấp quyền nội bộ trước. Trang công khai có thể là trang giới thiệu, trang sản phẩm, tài liệu, trang trạng thái, trang đăng nhập, biểu mẫu liên hệ, trang tìm kiếm, trang tải tệp hoặc một phần cổng dịch vụ dành cho khách hàng. Một số trang cho phép xem nội dung tự do nhưng có chức năng gửi dữ liệu hoặc khởi tạo quy trình nghiệp vụ.

Trong quản lý bề mặt tấn công web, kiểm kê public page giúp xác định những trang đang được công bố, cách người dùng tương tác, dữ liệu được nhận hoặc hiển thị, dịch vụ phía sau và thành phần bên thứ ba được tải vào trình duyệt. Trang công khai không chỉ là nội dung HTML. Một trang có thể gọi nhiều API, tải script từ CDN, gửi biểu mẫu đến backend, lưu cookie, chuyển hướng đến nhà cung cấp danh tính hoặc nhúng nội dung bên ngoài.

**Public page inventory** là danh mục có cấu trúc về các trang và tuyến web công khai, kèm URL, mục đích, owner, loại nội dung, hành vi tương tác, dữ liệu, cơ chế bảo vệ, phụ thuộc và trạng thái vòng đời. Danh mục này giúp đội ngũ hiểu bề mặt mà người dùng Internet có thể nhìn thấy và tương tác, phát hiện trang cũ hoặc chức năng chưa được quản lý, đồng thời ưu tiên kiểm tra các điểm có thể ảnh hưởng đến dữ liệu và dịch vụ.

## 1. Vì sao cần kiểm kê public page?

Trang công khai thường là điểm tiếp xúc đầu tiên giữa người dùng và hệ thống. Một trang chỉ hiển thị thông tin có thể có rủi ro thấp hơn biểu mẫu nhận dữ liệu, chức năng tải tệp hoặc trang đăng nhập. Tuy vậy, ngay cả trang nội dung tĩnh cũng có thể tải script bên thứ ba, đặt cookie, chuyển hướng người dùng hoặc tiết lộ thông tin qua metadata và cấu hình cache.

Kiểm kê public page giúp tổ chức:

- Biết trang và tuyến URL nào đang được công bố trên Internet.
- Tìm trang thử nghiệm, trang cũ, bản sao chiến dịch hoặc hostname chưa có owner.
- Xác định biểu mẫu, chức năng tìm kiếm, tải tệp, đăng nhập và các điểm nhận dữ liệu.
- Nối trang với API, backend, CDN, CMS, cơ sở dữ liệu và dịch vụ bên thứ ba.
- Đánh giá dữ liệu hiển thị, dữ liệu được gửi đi và thông tin có thể bị lưu trong trình duyệt.
- Rà soát cấu hình bảo mật web như HTTPS, cookie, security headers, CSP và cache.
- Theo dõi nội dung, script, thư viện và endpoint thay đổi theo thời gian.
- Giao trách nhiệm cho đúng nhóm khi phát hiện trang hoặc chức năng không còn cần thiết.

Một website có thể có hàng trăm trang nhưng chỉ một số ít trang tạo ra tương tác nhạy cảm. Vì vậy, danh mục cần ghi nhận cả phạm vi trang lẫn chức năng của trang để ưu tiên dựa trên tác động, thay vì chỉ đếm số URL.

## 2. Phân loại trang và tuyến công khai

Trước khi thu thập chi tiết, hãy phân loại trang theo mục đích và cách người dùng tương tác. Một URL có thể thuộc nhiều nhóm; ví dụ trang đăng nhập vừa là trang công khai vừa là điểm khởi đầu cho quy trình xác thực.

| Nhóm trang | Ví dụ | Điểm cần chú ý |
|---|---|---|
| Nội dung giới thiệu | Trang chủ, giới thiệu công ty, trang sản phẩm | Nội dung công bố, liên kết ngoài, script và metadata |
| Nội dung biên tập | Tin tức, blog, bài viết, trang chiến dịch | CMS, nội dung do người dùng tạo, file media và lịch sử xuất bản |
| Tài liệu công khai | Tài liệu API, hướng dẫn, FAQ, knowledge base | Thông tin kỹ thuật, phiên bản cũ, ví dụ chứa dữ liệu nhạy cảm |
| Tài khoản và xác thực | Đăng nhập, đăng ký, quên mật khẩu, xác minh email | Xác thực, session, token, chống tự động hóa và khôi phục tài khoản |
| Biểu mẫu | Liên hệ, yêu cầu báo giá, đăng ký nhận tin, phản hồi | Dữ liệu đầu vào, lưu trữ, chống spam và chuyển tiếp đến hệ thống khác |
| Giao dịch và thao tác | Đặt hàng, thanh toán, đặt lịch, tra cứu | Phân quyền, tính toàn vẹn, chống gửi lặp và dữ liệu nghiệp vụ |
| Tìm kiếm và lọc | Tìm sản phẩm, tra cứu nội dung, lọc danh mục | Tham số URL, truy vấn backend, dữ liệu trả về và giới hạn tài nguyên |
| Tải lên / tải xuống | Upload tài liệu, tải báo cáo, tải phần mềm | Loại tệp, kích thước, lưu trữ, quyền truy cập và nội dung phân phối |
| Trạng thái và hỗ trợ | Status page, trang trợ giúp, cổng hỗ trợ | Thông tin vận hành, dữ liệu ticket và tích hợp hỗ trợ |
| Chuyển hướng và callback | OAuth callback, redirect, liên kết xác minh | Đích chuyển hướng, trạng thái giao dịch và xác minh nguồn |

Phân loại nên mô tả chức năng thực tế. Một trang có tên `/contact` có thể chỉ hiển thị địa chỉ email, hoặc có biểu mẫu lưu dữ liệu vào CRM. Hai trường hợp có bề mặt tương tác và yêu cầu bảo vệ khác nhau.

## 3. Xác định phạm vi và nguồn phát hiện

Trước khi kiểm kê, xác nhận domain, subdomain, website, ứng dụng web và môi trường nằm trong phạm vi. Cần phân biệt tài sản do tổ chức quản lý trực tiếp với trang được lưu trữ hoặc vận hành bởi nhà cung cấp. Việc một trang được liên kết từ website chính không tự chứng minh rằng mọi thành phần phía sau thuộc phạm vi kiểm thử.

### 3.1. Nguồn nội bộ

Các nguồn nên được sử dụng gồm:

- Service catalog, CMDB, danh mục ứng dụng và sơ đồ kiến trúc.
- DNS zone, CDN, load balancer, reverse proxy, WAF và API gateway.
- CMS, repository nội dung, static site generator và cấu hình routing.
- IaC, manifest triển khai, pipeline CI/CD và artifact registry.
- Sitemap do website công bố hoặc được tạo trong quy trình build.
- Log truy cập web, analytics và telemetry đã được phê duyệt.
- Hồ sơ chiến dịch, ticket phát hành và danh sách owner nội dung.

Nguồn nội bộ giúp xác định mục đích, trạng thái và owner. Tuy nhiên, cấu hình khai báo có thể không phản ánh các trang được tạo thủ công trong CMS hoặc các route động được sinh ra bởi ứng dụng.

### 3.2. Quan sát từ phía người dùng

Có thể bắt đầu từ trang chủ, menu, footer, sitemap và liên kết điều hướng để lập danh sách URL. Việc duyệt trang trong phạm vi được phép giúp nhận diện hành vi thực tế như biểu mẫu, liên kết tải xuống, chuyển hướng, nội dung nhúng và yêu cầu API. Ghi lại trạng thái đăng nhập cần thiết để xem trang; không thử truy cập dữ liệu hoặc khu vực riêng tư ngoài phạm vi.

### 3.3. Log và dữ liệu sử dụng

Access log và analytics có thể cho biết URL nào được truy cập, phương thức HTTP, mã phản hồi, referrer và xu hướng sử dụng. Cần xử lý dữ liệu cá nhân theo chính sách nội bộ, giảm thiểu thông tin nhận dạng và chỉ dùng dữ liệu cần thiết. URL có thể chứa token hoặc thông tin nhạy cảm trong query string; không sao chép nguyên giá trị đó vào inventory hoặc báo cáo thông thường.

Log không có lượt truy cập không chứng minh trang không tồn tại. Trang có thể ít được dùng, chỉ xuất hiện theo chiến dịch hoặc được truy cập qua liên kết không có trong menu. Hãy đối chiếu với CMS, routing và owner trước khi kết luận.

### 3.4. Sitemap và robots.txt

Sitemap XML có thể liệt kê URL mà website muốn công cụ tìm kiếm khám phá. `robots.txt` đưa ra chỉ dẫn cho crawler về đường dẫn nên hoặc không nên thu thập. Hai tệp này hữu ích như nguồn manh mối nhưng không phải danh mục đầy đủ và không phải cơ chế kiểm soát truy cập.

Không đặt bí mật hoặc thông tin nhạy cảm vào sitemap. Không dùng `Disallow` trong `robots.txt` để bảo vệ trang quản trị hoặc dữ liệu riêng tư; tài nguyên cần được bảo vệ bằng xác thực và phân quyền ở phía máy chủ.

## 4. Thu thập và chuẩn hóa URL

Một trang có thể có nhiều URL tương đương do query string, chữ hoa/thường, dấu gạch cuối, ngôn ngữ, tham số chiến dịch hoặc alias. Trước khi thống kê, cần chuẩn hóa URL để giảm bản ghi trùng mà vẫn giữ lại khác biệt có ý nghĩa.

Các trường nên xem xét:

- Scheme và hostname, bao gồm HTTPS và subdomain.
- Path và route pattern, ví dụ `/products/{productId}`.
- Query parameter có ảnh hưởng đến nội dung hoặc hành vi.
- HTTP method nếu URL đại diện cho endpoint tương tác.
- Ngôn ngữ, phiên bản hoặc tenant nếu ứng dụng hỗ trợ nhiều phạm vi.
- Trạng thái phản hồi, redirect chain và thời điểm quan sát.
- Nguồn phát hiện và owner hoặc dịch vụ liên quan.

Không loại bỏ mọi query parameter một cách máy móc. `utm_source` có thể chỉ phục vụ analytics, trong khi `page`, `sort`, `category` hoặc `returnUrl` có thể làm thay đổi hành vi. Tham số có thể chứa dữ liệu nhạy cảm cần được che hoặc loại bỏ khi lưu mẫu URL.

### 4.1. Route tĩnh và route động

Trang tĩnh có URL cố định như `/about` hoặc `/privacy`. Trang động có thể được tạo từ template và dữ liệu, ví dụ `/products/12345`, `/articles/security-basics` hoặc `/users/{id}`. Với route động, nên lưu mẫu route và ví dụ đã được làm sạch thay vì tạo một bản ghi riêng cho mọi ID.

Đối với route theo đối tượng, cần xác định dữ liệu nào được hiển thị công khai và dữ liệu nào yêu cầu xác thực. Không suy luận rằng một URL khó đoán là riêng tư. Quyền truy cập cần được thực thi ở phía máy chủ cho từng đối tượng và hành động.

### 4.2. Ứng dụng trang đơn và nội dung được tải động

Single-page application (SPA) có thể hiển thị nhiều màn hình qua client-side routing mà không tải lại tài liệu HTML. Một số trang chỉ xuất hiện sau khi gọi API hoặc sau khi người dùng chọn trạng thái cụ thể. Vì vậy, inventory cần ghi nhận route phía trình duyệt, API được gọi và điều kiện để hiển thị nội dung.

Với nội dung tải động, cần phân biệt route công khai với API yêu cầu xác thực. Một trang HTML công khai có thể gọi API trả dữ liệu riêng tư nếu backend kiểm tra quyền không đầy đủ. Ngược lại, API có thể được bảo vệ đúng dù route phía trình duyệt hiển thị khung giao diện chung.

## 5. Kiểm kê điểm tương tác và dữ liệu

Điểm tương tác là thành phần cho phép người dùng gửi dữ liệu, thay đổi trạng thái hoặc yêu cầu hệ thống thực hiện hành động. Những điểm này thường cần đánh giá kỹ hơn trang chỉ đọc.

### 5.1. Biểu mẫu và trường nhập

Với mỗi biểu mẫu, ghi nhận mục đích, trường dữ liệu, phương thức gửi, đích xử lý, yêu cầu xác thực, cơ chế chống spam và thông báo sau khi gửi. Các ví dụ gồm liên hệ, đăng ký, tìm kiếm, phản hồi, đặt hàng và yêu cầu hỗ trợ.

Đặc biệt chú ý dữ liệu cá nhân, dữ liệu thanh toán, tệp đính kèm, thông tin đăng nhập và trường tự do. Kiểm tra dữ liệu được xác thực ở phía máy chủ, giới hạn kích thước, loại dữ liệu và tần suất gửi. Việc ẩn một trường trong giao diện không thay thế kiểm tra ở backend.

### 5.2. Tìm kiếm, bộ lọc và tham số URL

Ghi nhận tham số có thể ảnh hưởng đến truy vấn hoặc phản hồi, ví dụ từ khóa tìm kiếm, mã danh mục, bộ lọc, sắp xếp và phân trang. Xác định giới hạn số lượng kết quả, xử lý đầu vào, quyền truy cập dữ liệu và cách hiển thị nội dung. Những tham số chuyển hướng như `next`, `return` hoặc `redirect` cần có quy tắc xác minh đích đến để tránh chuyển người dùng đến website không được tin cậy.

### 5.3. Tải tệp và nội dung do người dùng tạo

Trang upload hoặc bình luận có thể nhận tệp, hình ảnh, nội dung HTML hoặc văn bản do người dùng cung cấp. Inventory cần ghi loại tệp được chấp nhận, giới hạn kích thước, nơi lưu, cách quét và xử lý nội dung, quyền tải xuống và thời gian lưu giữ.

Nội dung người dùng tạo có thể được hiển thị lại trên trang công khai. Cần xác định cách mã hóa đầu ra theo ngữ cảnh, kiểm duyệt nội dung phù hợp, quyền sửa/xóa và cơ chế xử lý nội dung độc hại. Không hiển thị trực tiếp nội dung không đáng tin cậy trong ngữ cảnh HTML hoặc script.

### 5.4. Đăng nhập, đăng ký và khôi phục tài khoản

Các trang đăng nhập, đăng ký, xác minh email, đặt lại mật khẩu và callback xác thực là những điểm vào quan trọng. Ghi nhận nhà cung cấp danh tính, giao thức, redirect URI, cookie, session, token và các bước khôi phục. Kiểm tra thông báo lỗi có tiết lộ tài khoản tồn tại hay không, cơ chế giới hạn thử lại và khả năng thu hồi phiên.

Trang đăng nhập công khai không có nghĩa chức năng phía sau là công khai. Inventory cần tách phần hiển thị, endpoint xử lý xác thực và tài nguyên người dùng có thể truy cập sau khi đăng nhập.

## 6. Tài nguyên phía trình duyệt và phụ thuộc bên thứ ba

Trang web thường tải nhiều thành phần ngoài HTML chính. Những phụ thuộc này cũng ảnh hưởng đến bề mặt tấn công vì mã chạy trong trình duyệt có thể truy cập DOM, nhận dữ liệu trang và thực hiện yêu cầu mạng theo quyền của origin.

Ghi nhận các nhóm sau:

- JavaScript bundle, thư viện frontend và framework.
- CSS, font, hình ảnh, video và tài liệu tải xuống.
- Script analytics, quảng cáo, chat, bản đồ và widget nhúng.
- Tag manager và công cụ theo dõi chiến dịch.
- CDN, API bên thứ ba và dịch vụ xác minh hoặc chống bot.
- iframe, embed và nội dung từ nguồn bên ngoài.

Với mỗi phụ thuộc quan trọng, ghi domain, mục đích, owner nội bộ, dữ liệu được gửi, cách tải và quy trình cập nhật. Hạn chế script không cần thiết; ưu tiên nguồn tin cậy, phiên bản được quản lý và kiểm soát thay đổi. Với script bên thứ ba, xem xét Content Security Policy (CSP), Subresource Integrity (SRI) khi phù hợp và yêu cầu đánh giá nhà cung cấp.

Một script được tải từ domain bên ngoài có thể thay đổi mà không cần phát hành lại website chính. Vì vậy, cần biết ai có quyền quản lý tag manager, tài khoản nhà cung cấp và cấu hình nhúng. Không đưa secret hoặc dữ liệu nhạy cảm vào biến phía trình duyệt vì người dùng có thể xem được.

## 7. Đánh giá cấu hình bảo mật của public page

Inventory nên ghi nhận các kiểm soát quan trọng và trạng thái xác minh. Mục tiêu là xác định những gì cần kiểm tra sâu hơn, không kết luận an toàn chỉ từ sự hiện diện của một header.

| Hạng mục | Nội dung cần xem xét | Ý nghĩa |
|---|---|---|
| HTTPS và TLS | Chứng thư hợp lệ, chuyển hướng HTTP sang HTTPS, cấu hình TLS phù hợp | Bảo vệ dữ liệu trên đường truyền và xác minh máy chủ |
| Security headers | HSTS, CSP, frame-ancestors hoặc X-Frame-Options, X-Content-Type-Options, Referrer-Policy | Giảm một số rủi ro trình duyệt và hạn chế hành vi ngoài ý muốn |
| Cookie | Secure, HttpOnly, SameSite, phạm vi Domain/Path, thời hạn | Giảm nguy cơ lộ hoặc gửi cookie sai ngữ cảnh |
| Cache | Cache-Control, CDN policy, nội dung cá nhân hóa | Tránh cache nhầm dữ liệu riêng tư hoặc nhạy cảm |
| CORS | Origin được phép và credential policy | Giới hạn nguồn web được phép đọc phản hồi từ API |
| CSP và script | Nguồn script, inline code, nonce/hash, bên thứ ba | Giảm nguy cơ thực thi script không được phép |
| Error handling | Thông báo lỗi, stack trace, debug data | Tránh tiết lộ cấu hình và chi tiết nội bộ |
| Nội dung và metadata | Source map, comment, metadata tệp, dữ liệu mẫu | Tránh công bố thông tin kỹ thuật hoặc dữ liệu ngoài ý muốn |
| Redirect | Đích chuyển hướng và callback | Hạn chế chuyển hướng đến nguồn không đáng tin |
| Logging | Log truy cập và hành động nhạy cảm, che dữ liệu | Hỗ trợ phát hiện mà không lưu thông tin bí mật không cần thiết |

Các header cần được đánh giá theo loại trang và kiến trúc. Ví dụ, CSP phù hợp với trang có script phức tạp cần được triển khai và kiểm thử để không làm hỏng chức năng; CORS chỉ kiểm soát việc trình duyệt cho phép đọc phản hồi giữa origin, không phải cơ chế xác thực API. `robots.txt` và việc ẩn liên kết cũng không thay thế xác thực hoặc phân quyền.

## 8. Nối public page với API và tài sản phía sau

Một trang có thể gọi nhiều API, dùng dịch vụ định danh, ghi dữ liệu vào CMS hoặc database và chuyển yêu cầu đến nhà cung cấp. Nếu chỉ lưu URL trang, đội ngũ khó hiểu tác động của một lỗi hoặc thay đổi.

Hãy mô hình hóa quan hệ theo các hướng:

- Trang hoặc route được phục vụ bởi CDN, web server, CMS hay ứng dụng nào.
- Script hoặc form gửi yêu cầu đến endpoint/API nào.
- API sử dụng danh tính, quyền và dữ liệu nào.
- Tệp tải lên được lưu ở đâu và ai có thể đọc lại.
- Nội dung nhúng đến từ domain hoặc nhà cung cấp nào.
- Trang phụ thuộc vào DNS, chứng thư, WAF, API gateway và dịch vụ xác thực nào.
- Nhóm nào quản lý nội dung, mã nguồn, cấu hình và phát hành.

Ví dụ luồng của một trang yêu cầu báo giá:

```mermaid
flowchart LR
    VISITOR[Khách truy cập] --> PAGE[Public quote page]
    PAGE --> FORM[Biểu mẫu và xác thực đầu vào]
    FORM --> API[Quote API]
    API --> CRM[(CRM / Lead database)]
    API --> NOTIFY[Notification service]
    PAGE --> TAG[Analytics / Tag manager]
    PAGE --> CDN[CDN và static assets]
    API --> LOG[Audit và application log]
```

Sơ đồ cho thấy trang công khai có thể gửi dữ liệu đến API và CRM, đồng thời tải script analytics và tài nguyên từ CDN. Khi đánh giá, cần xác định dữ liệu nào được gửi đến từng đích, có được phê duyệt không và ai chịu trách nhiệm cho mỗi thành phần.

## 9. Ưu tiên trang và chức năng cần rà soát

Không phải mọi public page đều có mức rủi ro giống nhau. Có thể ưu tiên theo các yếu tố sau:

- **Khả năng tiếp cận:** trang có thể truy cập từ Internet, có route ẩn hoặc endpoint cũ không?
- **Tương tác:** trang nhận dữ liệu, tải tệp, thực hiện giao dịch hoặc thay đổi trạng thái không?
- **Dữ liệu:** trang xử lý dữ liệu cá nhân, thông tin tài khoản, thanh toán hoặc dữ liệu nội bộ không?
- **Quyền và tác động:** trang có thể kích hoạt hành động nghiệp vụ, gọi API đặc quyền hoặc ảnh hưởng nhiều người dùng không?
- **Phụ thuộc:** trang có dùng script bên thứ ba, CMS, plugin hoặc API quan trọng không?
- **Trạng thái kiểm soát:** có HTTPS, xác thực/phân quyền phù hợp, security headers, logging và owner rõ ràng không?
- **Vòng đời:** trang có phiên bản cũ, không còn owner, chiến dịch đã kết thúc hoặc backend đã ngừng không?

Ví dụ, trang đăng nhập và biểu mẫu tải tệp thường cần được xem xét kỹ hơn trang giới thiệu tĩnh. Một trang tài liệu công khai có thể có tác động đáng kể nếu chứa endpoint nội bộ, token mẫu còn hiệu lực hoặc thông tin vận hành không được phép công bố. Mức ưu tiên phải dựa trên bằng chứng và bối cảnh thực tế.

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Trang quản trị hoặc debug công khai ngoài dự kiến | Lộ chức năng đặc quyền hoặc thông tin vận hành | Xác minh owner, exposure và quyền; giới hạn truy cập theo thiết kế |
| Form nhận dữ liệu nhưng thiếu kiểm tra phía máy chủ | Dữ liệu sai hoặc hành động không hợp lệ đi vào backend | Rà soát validation, rate limit, chống spam và xử lý dữ liệu |
| Trang cá nhân hóa có cache công khai | Dữ liệu người dùng có thể bị phân phối nhầm | Kiểm tra cache key, Cache-Control và cấu hình CDN |
| Script bên thứ ba không rõ owner | Mã ngoài có thể thay đổi hành vi trang | Xác minh nguồn, mục đích, quyền quản lý và nhu cầu tồn tại |
| Trang cũ còn endpoint hoặc biểu mẫu hoạt động | Backend không còn được duy trì nhưng vẫn nhận yêu cầu | Xác minh phụ thuộc, ngừng route và thu hồi tích hợp theo quy trình |
| Thông tin debug hoặc source map công khai | Có thể tiết lộ cấu trúc và chi tiết triển khai | Đánh giá nội dung công bố và điều chỉnh quy trình build |
| Redirect nhận đích tùy ý | Người dùng có thể bị chuyển đến website không tin cậy | Giới hạn đích theo allowlist hoặc cơ chế xác minh phù hợp |

## 10. Kiểm tra và xác minh có phạm vi

Việc kiểm tra public page phải tuân theo phạm vi domain, hostname, môi trường và quyền được phê duyệt. Trước khi thực hiện, xác định người phê duyệt, thời gian, phương pháp, giới hạn tải, dữ liệu thử nghiệm và đầu mối ứng phó nếu phát sinh sự cố.

Các bước xác minh an toàn có thể gồm:

1. Đối chiếu danh sách URL với sitemap, CMS, routing, DNS và service catalog.
2. Duyệt các trang trong phạm vi bằng tài khoản hoặc trạng thái truy cập được phê duyệt.
3. Ghi nhận route, biểu mẫu, liên kết, chuyển hướng, tài nguyên tải và endpoint được gọi.
4. Kiểm tra header, cookie, TLS, cache và cấu hình trình duyệt bằng yêu cầu đọc phù hợp.
5. Xác minh owner và mục đích của script, iframe, API và tích hợp bên thứ ba.
6. Dùng dữ liệu thử nghiệm cho biểu mẫu và thao tác có thể tạo bản ghi hoặc gửi thông báo.
7. Đối chiếu kết quả với cấu hình và log, ghi rõ giới hạn cùng thời điểm quan sát.

Không gửi dữ liệu thật, thực hiện giao dịch, tải tệp nguy hiểm hoặc tạo lượng lớn yêu cầu trên production nếu chưa có phê duyệt và phương án kiểm soát. Không thử truy cập dữ liệu cá nhân của người dùng khác để chứng minh lỗi phân quyền. Nếu phát hiện dữ liệu nhạy cảm bị công bố, chỉ thu thập bằng chứng tối thiểu và chuyển theo quy trình xử lý sự cố.

## 11. Vòng đời và theo dõi thay đổi

Public page thay đổi khi nhóm nội dung xuất bản bài mới, nhóm phát triển thêm route, marketing mở chiến dịch hoặc nhà cung cấp cập nhật widget. Inventory cần được cập nhật cùng quy trình xuất bản và phát hành.

Một vòng đời tham khảo gồm:

1. **Đề xuất:** xác định mục đích trang, audience, owner và loại dữ liệu.
2. **Thiết kế:** ghi route, form, API, script, redirect, nội dung và yêu cầu bảo mật.
3. **Phê duyệt:** xác nhận quyền công bố, phụ thuộc bên thứ ba và phạm vi dữ liệu.
4. **Phát hành:** liên kết URL với bản build, cấu hình CDN/WAF và dịch vụ phía sau.
5. **Vận hành:** theo dõi truy cập, lỗi, thay đổi nội dung và hành vi bất thường.
6. **Rà soát:** xác nhận owner, chức năng, endpoint và phụ thuộc còn cần thiết.
7. **Ngừng sử dụng:** gỡ route, nội dung, form, token, DNS và tích hợp liên quan; xử lý dữ liệu theo chính sách lưu giữ.

Các thay đổi cần theo dõi gồm URL mới, route bị xóa, biểu mẫu mới, trường dữ liệu mới, API đích thay đổi, script bên thứ ba mới, CSP thay đổi, redirect mới, cache policy thay đổi và hostname chuyển sang public. So sánh theo thời gian giúp phát hiện thay đổi ngoài quy trình hoặc trang cũ chưa được ngừng.

Chỉ số có thể dùng để theo dõi chất lượng:

- Tỷ lệ public page quan trọng có owner xác nhận.
- Tỷ lệ route quan trọng có phân loại tương tác và dữ liệu.
- Số trang hoặc endpoint công khai chưa có trong inventory.
- Số biểu mẫu và điểm upload đã được rà soát.
- Số script hoặc tích hợp bên thứ ba chưa có owner.
- Số trang cũ hoặc không còn cần thiết vẫn hoạt động.
- Thời gian từ khi route mới xuất hiện đến khi được kiểm kê.
- Tỷ lệ thay đổi public page có hồ sơ và phê duyệt phù hợp.

Chỉ số cần có phạm vi, nguồn dữ liệu và mẫu số rõ ràng. Nếu sitemap chỉ bao phủ một phần website, tỷ lệ URL đã rà soát dựa trên sitemap không thể đại diện cho toàn bộ public page.

## 12. Ví dụ bản ghi public page

Ví dụ dưới đây mô tả trang yêu cầu báo giá. Các giá trị chỉ nhằm minh họa cấu trúc inventory.

```yaml
public_page:
  id: WEB-PAGE-QUOTE-001
  url: https://www.example.com/request-quote
  route: /request-quote
  service: public-website
  purpose: Collect quote requests from prospective customers
  environment: production
  ownership:
    content_owner: marketing-operations
    technical_owner: web-platform
  classification:
    page_type: interactive-form
    criticality: medium
    data: contact-and-business-requirements
  exposure:
    access: public
    protocol: HTTPS
  interactions:
    - type: form-submit
      method: POST
      destination: quote-api
      server_side_validation: required
      rate_limit: enabled
  dependencies:
    - cdn-static-assets
    - analytics-tag-manager
    - crm-integration
  controls:
    security_headers: reviewed
    cookie_policy: reviewed
    cache_policy: no-store-for-personalized-response
    logging: centralized
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: sitemap-cms-and-runtime-review
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra biểu mẫu thực sự gửi đến API nào, dữ liệu nào được chuyển đến CRM, script analytics nhận thông tin gì và phản hồi có bị cache ngoài ý muốn không. Các giá trị trong bản ghi cần được đối chiếu với cấu hình runtime; trường `reviewed` không thay thế bằng chứng cụ thể.

## 13. Checklist kiểm kê public page

- [ ] Domain, subdomain, website và môi trường nằm trong phạm vi đã được xác nhận.
- [ ] Trang nội dung, tài liệu, đăng nhập, biểu mẫu, tìm kiếm, upload và giao dịch đã được phân loại.
- [ ] Mỗi route quan trọng có URL hoặc route pattern, mục đích và owner.
- [ ] Query parameter và redirect có ảnh hưởng đến hành vi được ghi nhận.
- [ ] Biểu mẫu, trường nhập, dữ liệu nhận và backend đích được xác định.
- [ ] API, CDN, CMS, storage và dịch vụ phụ thuộc được liên kết.
- [ ] Script, iframe, tag manager và tích hợp bên thứ ba có owner cùng mục đích.
- [ ] HTTPS, cookie, security headers, CSP, CORS và cache được xem xét phù hợp.
- [ ] Trang quản trị, debug, staging và endpoint cũ được nhận diện.
- [ ] Sitemap và robots.txt chỉ được dùng làm nguồn manh mối, không thay thế kiểm soát truy cập.
- [ ] Log và analytics được sử dụng theo nguyên tắc giảm thiểu dữ liệu nhạy cảm.
- [ ] Kiểm tra chủ động có phạm vi, phê duyệt và giới hạn tác động rõ ràng.
- [ ] Thay đổi URL, nội dung, form, API và script được cập nhật theo vòng đời.
- [ ] Trang không còn cần thiết được ngừng theo quy trình và xử lý phụ thuộc liên quan.

## Kết luận

Public page inventory mô tả các trang web công khai cùng route, điểm tương tác, dữ liệu, phụ thuộc và chủ sở hữu. Việc kết hợp nguồn CMS, routing, DNS, CDN, API gateway, log và quan sát từ phía người dùng giúp phát hiện những trang đã biết lẫn endpoint bị bỏ sót. Khi phân loại theo chức năng và mức độ tác động, nối trang với API cùng dịch vụ phía sau, kiểm tra cấu hình trình duyệt và theo dõi thay đổi theo vòng đời, tổ chức có thể ưu tiên bảo vệ những điểm tiếp xúc web quan trọng và duy trì bề mặt công khai chính xác.
