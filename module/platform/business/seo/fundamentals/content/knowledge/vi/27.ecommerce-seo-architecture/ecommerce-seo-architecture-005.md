# Lập chính sách truy cập, crawl và index cho giỏ hàng, checkout, tài khoản và wishlist

Website thương mại điện tử có nhiều URL phục vụ quá trình mua hàng và quản lý khách hàng. Một số URL cần công khai để người dùng khám phá sản phẩm; một số URL chỉ có ý nghĩa trong phiên mua sắm; một số URL chứa thông tin cá nhân và phải được bảo vệ bằng xác thực. Nếu tất cả đều được mở cho crawler và đưa vào sitemap, Google có thể phải xử lý hàng loạt URL không có giá trị tìm kiếm, còn website có nguy cơ để lộ dữ liệu hoặc trạng thái giao dịch.

Giỏ hàng (cart), checkout, tài khoản (account) và wishlist là bốn nhóm cần có chính sách riêng. Chúng có điểm chung là thường phụ thuộc vào phiên đăng nhập, cookie, token hoặc lựa chọn của từng người dùng. Tuy nhiên, wishlist có thể có chế độ công khai do chủ sở hữu chủ động bật; cart và checkout thường không có lý do để xuất hiện trong kết quả tìm kiếm; trang tài khoản luôn cần kiểm soát quyền truy cập đối với dữ liệu cá nhân.

Cần phân biệt ba mục tiêu:

- **Access control – kiểm soát truy cập:** xác định ai được xem hoặc thực hiện thao tác. Dùng xác thực, phân quyền, session và cơ chế bảo vệ dữ liệu.
- **Crawl control – kiểm soát thu thập dữ liệu:** quyết định crawler có nên yêu cầu một URL hay không. Dùng cấu trúc URL, liên kết nội bộ, robots.txt và kiểm soát các URL phát sinh.
- **Index control – kiểm soát lập chỉ mục:** quyết định trang công khai nào được phép xuất hiện trong kết quả tìm kiếm. Dùng noindex, canonical và quản lý sitemap đúng mục đích.

Ba mục tiêu này không thay thế cho nhau. robots.txt không phải cơ chế bảo mật; noindex không yêu cầu đăng nhập; canonical không ngăn truy cập và không phải lệnh bảo đảm loại URL khỏi chỉ mục.

Bài học này thuộc chương **Kiến trúc SEO thương mại điện tử** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn phân loại cart, checkout, account và wishlist; thiết kế xác thực và phân quyền; quản lý session, URL và query parameter; chọn HTTP status, robots directives và cache policy; xử lý wishlist công khai; tổ chức internal links và sitemap; rồi kiểm tra crawl, index, bảo mật và trải nghiệm mua hàng.

## 1. Vì sao cart, checkout, account và wishlist cần chính sách riêng?

Các trang này phục vụ giao dịch hoặc trạng thái cá nhân, không giống trang danh mục và trang sản phẩm công khai.

### Giỏ hàng (cart)

Giỏ hàng thường chứa:

- Sản phẩm người dùng đã chọn.
- Số lượng từng sản phẩm.
- Giá và khuyến mãi áp dụng cho phiên.
- Mã coupon.
- Phí giao hàng dự kiến.
- Trạng thái tồn kho hoặc lựa chọn biến thể.
- Thông tin tạm tính theo khu vực hoặc tài khoản.

Giỏ hàng có thể thay đổi sau mỗi thao tác. Hai người truy cập cùng một đường dẫn /cart/ phải nhận giỏ hàng riêng theo session của họ. Vì vậy, đây không phải nội dung công khai ổn định để Google lập chỉ mục.

### Checkout

Checkout là luồng hoàn tất đơn hàng, thường có:

- Địa chỉ giao hàng và thanh toán.
- Phương thức giao hàng.
- Phương thức thanh toán.
- Thông tin liên hệ.
- Mã đơn hoặc mã giao dịch.
- Trạng thái xác nhận.
- Token hoặc dữ liệu chống giả mạo request.

Nội dung này có tính cá nhân và có thể chứa dữ liệu nhạy cảm. Checkout cần bảo vệ bằng session, xác thực hoặc token có phạm vi giới hạn, đồng thời không được cache dùng chung.

### Account

Khu vực tài khoản có thể chứa:

- Hồ sơ cá nhân.
- Địa chỉ.
- Lịch sử đơn hàng.
- Hóa đơn.
- Phương thức thanh toán đã lưu hoặc token tham chiếu.
- Yêu cầu đổi trả.
- Điểm thưởng.
- Cài đặt bảo mật.
- Thông tin đăng nhập và xác thực.

Các trang này phải được bảo vệ bằng authentication và authorization. Việc thêm noindex chỉ là lớp kiểm soát xuất hiện trong Search, không bảo vệ nội dung khỏi người không có quyền.

### Wishlist

Wishlist là danh sách sản phẩm người dùng muốn lưu lại. Nó có thể có hai chế độ:

- **Private wishlist:** chỉ chủ sở hữu và người được cấp quyền mới xem được.
- **Public/shareable wishlist:** chủ sở hữu chủ động cho phép chia sẻ qua một URL riêng.

Wishlist công khai là ngoại lệ cần được thiết kế rõ. Không phải mọi wishlist đều nên index. Chỉ những danh sách thực sự được chủ sở hữu công khai, có nội dung phù hợp và có giá trị cho người xem mới nên được xem xét đưa vào Search.

## 2. Phân biệt access, crawl và index

Đây là nền tảng để tránh cấu hình sai.

| Mục tiêu | Câu hỏi | Cơ chế chính |
|---|---|---|
| Access control | Ai được xem dữ liệu hoặc thực hiện hành động? | Authentication, authorization, session, token |
| Crawl control | Crawler có nên yêu cầu một URL không? | robots.txt, URL design, internal links, server behavior |
| Index control | URL có nên xuất hiện trong Search không? | noindex, canonical, sitemap và tín hiệu nội dung |
| Cache control | Response có được lưu và chia sẻ không? | Cache-Control, CDN rules, cache key |

### Ví dụ

Một URL /account/orders/12345/ có thể:

- Yêu cầu người dùng đăng nhập.
- Kiểm tra quyền sở hữu đơn hàng trước khi trả dữ liệu.
- Trả 401 hoặc chuyển đến trang đăng nhập khi chưa xác thực.
- Không xuất hiện trong sitemap.
- Không được cache trong shared cache.
- Không được công khai chỉ vì URL khó đoán.

Nếu Googlebot không có quyền đăng nhập, nó không thể đọc nội dung đơn hàng. Đây là cách bảo vệ thực chất. noindex không thay thế bước này.

### Không dùng một chỉ thị cho mọi mục tiêu

- Muốn dữ liệu riêng tư: dùng authentication và authorization.
- Muốn Google không index một trang công khai nhưng không có giá trị tìm kiếm: dùng noindex và cho phép crawler đọc chỉ thị.
- Muốn hạn chế crawler khám phá một không gian URL vô hạn: kiểm soát URL sinh ra, liên kết và có thể dùng robots.txt theo chính sách.
- Muốn tránh response cá nhân bị chia sẻ: dùng cache policy riêng tư và cấu hình CDN phù hợp.

## 3. Ma trận chính sách mặc định cho bốn nhóm URL

Bảng dưới đây là điểm xuất phát cho một website thương mại điện tử thông thường. Cần điều chỉnh theo mô hình guest checkout, chế độ wishlist công khai và yêu cầu sản phẩm.

| Nhóm trang | Truy cập | Crawl | Index | Cache |
|---|---|---|---|---|
| Cart | Theo session hoặc tài khoản; không lộ dữ liệu giữa người dùng | Không cần chủ động khám phá; hạn chế URL session | Không index | private/no-store hoặc bypass shared cache |
| Checkout | Bắt buộc session hợp lệ; kiểm tra quyền và trạng thái đơn | Không cần crawl | Không index | no-store, không cache dùng chung |
| Account | Bắt buộc đăng nhập và phân quyền | Không cần crawl nội dung riêng tư | Không index | private/no-store cho dữ liệu cá nhân |
| Private wishlist | Chủ sở hữu hoặc người được cấp quyền | Không cần crawl | Không index | private/no-store |
| Public shareable wishlist | Chỉ công khai khi chủ sở hữu bật chia sẻ; URL ổn định | Có thể crawl nếu chủ ý công khai | Chỉ index khi có giá trị và đáp ứng chính sách | Cache công khai có kiểm soát hoặc TTL ngắn |
| Login page | Có thể truy cập công khai, không trả dữ liệu tài khoản | Có thể crawl | Thường không cần index; có thể noindex | Không cache dữ liệu session |
| Trang sản phẩm | Công khai | Crawl | Có thể index nếu đủ chất lượng | Cache theo chính sách trang công khai |

### Nguyên tắc mặc định

- Cart, checkout và account không phải landing page SEO.
- Private wishlist không phải nội dung công khai.
- Public wishlist cần hành động công khai rõ ràng của chủ sở hữu.
- Trang sản phẩm, danh mục và nội dung hỗ trợ mua hàng mới là các trang cần tập trung crawl và index.
- Không đưa URL cá nhân hoặc URL giao dịch vào XML sitemap.

## 4. Thiết kế URL ổn định và tránh session ID trong URL

Một lỗi phổ biến là đưa session ID, cart token hoặc mã định danh người dùng vào query string.

Ví dụ không nên dùng:

~~~text
/cart?sessionid=abc123
/checkout?cart_token=xyz789
/account/orders?customer_id=1024
/wishlist?user=nguyen-an&token=secret
~~~

Những URL này có thể bị ghi vào:

- Browser history.
- Server logs.
- Analytics.
- Referrer headers.
- Hệ thống giám sát.
- Email hoặc tin nhắn khi người dùng chia sẻ link.
- Internal links và crawler queues.

Google cũng khuyến nghị tránh session ID trong URL khi có thể, vì chúng tạo ra nhiều URL cho cùng một nội dung hoặc trạng thái.

### Dùng cookie hoặc session phía server

URL công khai có thể giữ ổn định:

~~~text
/cart/
/checkout/
/account/orders/
~~~

Ứng dụng dùng cookie session để xác định giỏ hàng hoặc người dùng hiện tại. Cookie cần được cấu hình phù hợp, chẳng hạn:

~~~http
Set-Cookie: session_id=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Giá trị session phải được tạo an toàn, khó đoán, có thời hạn và có thể thu hồi. Không dùng cookie session làm bằng chứng duy nhất cho mọi hành động nhạy cảm; vẫn cần kiểm tra quyền và chống CSRF phù hợp.

### Không đưa thông tin cá nhân vào URL

Không đặt email, số điện thoại, địa chỉ, tên người dùng, mã đơn có thể đoán hoặc thông tin thanh toán trong query string. Nếu cần chia sẻ một tài nguyên, hãy dùng cơ chế token có phạm vi, thời hạn và quyền truy cập rõ ràng.

### Chuẩn hóa URL

- Dùng một dạng URL chuẩn cho mỗi chức năng.
- Tránh tạo nhiều biến thể chữ hoa/chữ thường nếu server coi chúng tương đương.
- Loại query parameter không làm thay đổi nội dung công khai.
- Không dùng URL fragment để thay đổi nội dung mà crawler cần nhận diện.
- Không tạo URL mới mỗi lần người dùng mở hoặc cập nhật giỏ hàng.

## 5. Xác thực và phân quyền cho khu vực cá nhân

Authentication xác minh người dùng là ai. Authorization xác định người đó được phép xem hoặc thao tác trên tài nguyên nào.

Hai bước này cần được thực hiện ở server cho mọi request cần bảo vệ.

### Authentication

Có thể dùng:

- Đăng nhập bằng mật khẩu.
- Single sign-on.
- Passkey.
- OTP hoặc MFA.
- Session cookie.
- Token truy cập theo kiến trúc ứng dụng.

Cơ chế cụ thể phụ thuộc hệ thống, nhưng nội dung riêng tư không được trả về trước khi xác thực thành công.

### Authorization

Sau khi xác thực, server vẫn phải kiểm tra quyền sở hữu tài nguyên.

Ví dụ, tài khoản A không được truy cập đơn hàng của tài khoản B chỉ bằng cách thay số ID trong URL.

~~~text
/account/orders/10001/
/account/orders/10002/
~~~

Nếu request của A yêu cầu đơn hàng 10002 nhưng đơn đó thuộc B, server phải từ chối. Không được dựa vào việc URL khó đoán hoặc nút liên kết đã bị ẩn trong giao diện.

### Kiểm tra quyền ở mọi lớp

- HTML page.
- API endpoint.
- GraphQL resolver.
- File hóa đơn.
- Ảnh tải lên.
- Export CSV/PDF.
- WebSocket hoặc realtime endpoint.
- Endpoint xem trước.
- File đính kèm trong yêu cầu hỗ trợ.

Một trang account có login nhưng API hoặc file riêng tư vẫn mở công khai là lỗi kiểm soát truy cập.

### Guest checkout

Website có thể cho phép mua hàng không cần tạo tài khoản. Khi đó:

- Tạo cart session riêng cho trình duyệt hoặc phiên mua.
- Chỉ cho phép truy cập checkout bằng session hoặc token có phạm vi.
- Không để mã đơn hàng đơn thuần làm bằng chứng quyền truy cập.
- Yêu cầu bước xác minh phù hợp khi người dùng xem lại đơn hàng.
- Không công khai dữ liệu giao hàng hoặc thanh toán.
- Hủy hoặc hết hạn session theo chính sách.
- Không đưa URL guest checkout vào email mà thiếu kiểm soát truy cập.

Guest checkout vẫn cần bảo mật và không trở thành nội dung công khai chỉ vì không yêu cầu đăng nhập tài khoản.

## 6. Bảo vệ giỏ hàng (cart)

Giỏ hàng thường thay đổi theo session, khu vực, giá, tồn kho và khuyến mãi. Vì vậy, không nên để Google lập chỉ mục nội dung cart.

### Quy tắc truy cập

- Mỗi session có trạng thái cart riêng.
- Kiểm tra session trước khi đọc hoặc thay đổi cart.
- Kiểm tra quyền sở hữu cart nếu người dùng đăng nhập.
- Không cho phép truy cập cart của người khác qua ID đoán được.
- Không đưa dữ liệu cart vào HTML công khai hoặc cache dùng chung.
- Không cho phép thao tác thay đổi cart chỉ bằng cách mở một URL GET.

### Dùng HTTP method đúng mục đích

Không nên tạo URL kiểu:

~~~text
/cart/add?product=123&quantity=1
/cart/remove?item=456
/cart/clear
~~~

nếu request GET làm thay đổi trạng thái. Crawler, trình xem trước link hoặc công cụ tự động có thể vô tình gọi các URL này.

Nên dùng form hoặc API với POST/PUT/DELETE theo thiết kế phù hợp, kiểm tra session và CSRF token. GET nên an toàn, không tạo thay đổi nghiệp vụ.

### Index policy cho cart

Nếu /cart/ có thể truy cập công khai và trả trang rỗng hoặc trang có nội dung theo session:

- Có thể trả noindex để yêu cầu không lập chỉ mục.
- Không đưa URL vào sitemap.
- Không dùng canonical đến trang chủ hoặc trang sản phẩm để thay thế noindex.
- Không cache response có trạng thái cart.
- Không để session ID hoặc dữ liệu người dùng tạo ra nhiều URL.

Nếu cart chỉ truy cập được sau xác thực, access control là lớp chính. Crawler không được cấp quyền nên không thể đọc nội dung cart.

### Không redirect cart về trang chủ chỉ để tránh index

Redirect mọi cart URL về homepage có thể làm sai hành vi người dùng, gây khó chẩn đoán và tạo tín hiệu không phù hợp. Hãy trả trang cart đúng chức năng với chính sách index và truy cập thích hợp.

## 7. Bảo vệ checkout và luồng thanh toán

Checkout là khu vực có rủi ro cao vì chứa thông tin giao dịch và có thể kích hoạt hành động không thể đảo ngược.

### Các nguyên tắc bắt buộc

- HTTPS trên toàn bộ luồng checkout.
- Session hợp lệ và có thời hạn.
- Xác minh quyền sở hữu cart/order.
- Chống CSRF cho thao tác thay đổi trạng thái.
- Không để token thanh toán hoặc thông tin nhạy cảm trong URL.
- Không cache response checkout ở CDN hoặc shared cache.
- Không ghi dữ liệu thẻ hoặc bí mật thanh toán vào log.
- Không để crawler hoặc link preview kích hoạt hành động mua hàng.
- Kiểm tra idempotency cho các thao tác thanh toán phù hợp.
- Xác nhận trạng thái giao dịch từ server hoặc nhà cung cấp, không tin vào dữ liệu client gửi lại.

### Index policy

Checkout không có mục đích xuất hiện trong Search. Nếu trang checkout có thể truy cập mà không cần đăng nhập, dùng noindex trên response có thể crawl được. Nếu nội dung chỉ hiển thị sau xác thực, kiểm soát truy cập là chính.

Ví dụ header:

~~~http
Cache-Control: private, no-store
X-Robots-Tag: noindex
~~~

Header noindex chỉ có tác dụng nếu crawler được phép truy cập response để đọc nó. Nếu URL bị chặn bởi robots.txt, Google không thể đọc X-Robots-Tag.

### Không đưa checkout vào internal links công khai

Checkout nên được truy cập qua thao tác tiếp tục thanh toán từ cart hoặc luồng mua hàng. Không đặt checkout trong footer, sitemap hoặc menu SEO công khai.

Liên kết đến checkout không nhất thiết cần nofollow như một biện pháp bảo mật. Quan trọng là server kiểm tra session, quyền và trạng thái giao dịch.

### Trang xác nhận đơn hàng

Trang xác nhận có thể chứa mã đơn, tổng tiền, địa chỉ hoặc thông tin cá nhân. Cần:

- Kiểm tra quyền sở hữu đơn hàng.
- Dùng token có phạm vi nếu cần luồng guest.
- Không cache dùng chung.
- Không đưa URL xác nhận vào sitemap.
- Không để URL xác nhận truy cập được chỉ bằng mã đơn dễ đoán.
- Trả response phù hợp khi token hết hạn hoặc không hợp lệ.
- Không dùng trang xác nhận làm landing page SEO.

## 8. Bảo vệ account và các trang quản lý cá nhân

Khu vực tài khoản thường gồm nhiều route và API. Chỉ bảo vệ trang tổng quan là chưa đủ.

### Phân nhóm route

Ví dụ:

~~~text
/account/
/account/profile/
/account/addresses/
/account/orders/
/account/orders/10001/
/account/returns/
/account/security/
/account/payment-methods/
~~~

Tất cả route chứa dữ liệu cá nhân phải kiểm tra session và quyền ở server.

### Không index trang đăng nhập hoặc khôi phục mật khẩu

Trang login có thể cần truy cập công khai, nhưng thường không có giá trị tìm kiếm. Có thể dùng noindex trên trang đăng nhập, quên mật khẩu, đặt lại mật khẩu và các trang xác minh.

Các URL chứa reset token hoặc email verification token không được đưa vào sitemap hoặc liên kết công khai. Token cần hết hạn, chỉ dùng một lần khi phù hợp và không được ghi vào log hoặc analytics.

### Không tiết lộ tài khoản có tồn tại hay không

Với các luồng nhạy cảm như quên mật khẩu, thông báo phản hồi cần tránh giúp người ngoài dò tìm tài khoản. Không trả nội dung hồ sơ hoặc trạng thái riêng tư qua endpoint công khai.

### Cache cho account

Ví dụ response:

~~~http
Cache-Control: private, no-store
~~~

Cấu hình này giúp ngăn cache tuân thủ lưu response riêng tư. Cần kiểm tra thêm CDN, reverse proxy và service worker; không giả định header tự động sửa mọi cache rule.

### Không dùng noindex thay cho quyền truy cập

Một URL account có noindex nhưng vẫn trả nội dung cá nhân cho người không đăng nhập là lỗi bảo mật nghiêm trọng. Quyền truy cập phải được kiểm tra trước khi dữ liệu được trả về.

## 9. Chính sách cho wishlist riêng tư

Wishlist mặc định nên là tài nguyên riêng tư của người tạo.

### Quy tắc truy cập

- Chỉ chủ sở hữu được xem và sửa.
- Người được chia sẻ chỉ có quyền đúng phạm vi.
- Không dùng ID tuần tự làm cơ chế bảo vệ.
- Kiểm tra quyền ở server cho từng danh sách.
- Có thể thu hồi quyền chia sẻ.
- Có thể xóa hoặc ẩn wishlist.
- Không đưa wishlist riêng tư vào sitemap.
- Không để dữ liệu wishlist xuất hiện trong HTML hoặc API công khai.

### Index policy

Private wishlist không nên được index. Nếu trang chỉ mở sau đăng nhập, crawler không thể đọc nội dung. Nếu có trang public nhưng không muốn xuất hiện trong Search, dùng noindex và bảo đảm crawler có thể đọc chỉ thị.

### Không dùng URL đoán được

Không nên dùng URL kiểu:

~~~text
/wishlist/12345/
/wishlist/customer-1024/
~~~

làm cơ chế duy nhất để bảo vệ danh sách. Nếu URL public/shareable cần mã định danh khó đoán, mã đó vẫn phải được xem là một phần của cơ chế truy cập có thể thu hồi và có phạm vi.

## 10. Wishlist công khai và danh sách chia sẻ

Một số cửa hàng cho phép người dùng chia sẻ wishlist với bạn bè hoặc công khai danh sách quà tặng. Đây là trường hợp cần chính sách riêng thay vì mặc định tất cả wishlist đều index hoặc tất cả đều private.

### Ba chế độ nên phân biệt

| Chế độ | Ai có thể xem? | Index policy |
|---|---|---|
| Private | Chủ sở hữu | Không index |
| Unlisted/share link | Người có link hợp lệ | Mặc định không index |
| Public | Mọi người, theo lựa chọn rõ ràng của chủ sở hữu | Chỉ index nếu có giá trị và được chủ ý cho phép |

### Unlisted không đồng nghĩa public để index

Một wishlist chia sẻ qua link có thể dành cho người thân, bạn bè hoặc người nhận quà. Người có URL mới được phép xem. Nó không nhất thiết cần xuất hiện trên Google.

Có thể dùng token chia sẻ có thời hạn hoặc khả năng thu hồi. Nếu token nằm trong URL, cần tránh để token bị lộ qua referrer, log, analytics hoặc các hệ thống bên thứ ba. Không đưa token bí mật vào canonical hoặc sitemap.

### Điều kiện xem xét index public wishlist

Chỉ xem xét index khi:

- Chủ sở hữu đã chọn chế độ public rõ ràng.
- Danh sách không chứa thông tin riêng tư hoặc nhạy cảm.
- Nội dung phù hợp với chính sách website và công cụ tìm kiếm.
- URL ổn định, không phụ thuộc session hoặc token bí mật.
- Trang có nội dung hữu ích và đủ ngữ cảnh cho người xem.
- Có thể thu hồi public state khi chủ sở hữu thay đổi quyết định.
- Trang bị xóa hoặc chuyển private sẽ cập nhật response và index directives phù hợp.

Một danh sách chỉ gồm các mã sản phẩm và không có ngữ cảnh có thể không có giá trị tìm kiếm. Không nên index hàng loạt wishlist chỉ vì chúng được đặt ở chế độ public.

### Quyền riêng tư và dữ liệu cá nhân

Trước khi công khai wishlist, cần cho người dùng biết thông tin nào sẽ được nhìn thấy, chẳng hạn:

- Tên hiển thị.
- Ảnh đại diện.
- Sản phẩm đã lưu.
- Ghi chú.
- Ngày sự kiện.
- Tên người nhận quà.
- Địa điểm hoặc thông tin liên hệ.

Không công khai mặc định tên thật, địa chỉ, số điện thoại, email hoặc ghi chú riêng tư. Cần có giao diện xem trước để chủ sở hữu biết danh sách sẽ hiển thị ra sao.

## 11. Dùng robots.txt đúng mục đích

robots.txt là cơ chế hướng dẫn crawler URL nào được crawl. Nó không yêu cầu đăng nhập và không bảo vệ nội dung.

### Điều robots.txt làm được

- Hạn chế crawler truy cập một số đường dẫn.
- Giảm crawl các URL sinh ra từ filter hoặc parameter không cần thiết.
- Giảm việc crawler lặp lại các không gian URL vô hạn.
- Quản lý crawl ở những vùng không cần nội dung được đọc.

### Điều robots.txt không làm được

- Không ngăn người dùng mở URL trực tiếp.
- Không thay thế authentication hoặc authorization.
- Không bảo đảm URL biến mất khỏi Search.
- Không cho Google đọc noindex hoặc X-Robots-Tag trên URL bị chặn.
- Không bảo vệ API, file hoặc dữ liệu nếu server vẫn trả công khai.

### Vì sao không nên chặn noindex ngay từ đầu?

Giả sử /checkout/ đang được index và website thêm:

~~~text
User-agent: *
Disallow: /checkout/
~~~

Google không thể crawl trang để đọc meta robots hoặc X-Robots-Tag noindex. URL có thể tiếp tục xuất hiện dưới dạng URL không có thông tin trang.

Nếu cần loại URL đã index, hãy để Google crawl được response có noindex hoặc trạng thái truy cập phù hợp để xử lý. Không chặn robots.txt trước khi crawler có cơ hội đọc chỉ thị noindex.

### Ví dụ robots.txt cho URL sinh từ session

Tốt nhất là không tạo session ID trong URL. Nếu website đã có một nhóm URL parameter gây crawl lãng phí, có thể xem xét rule có phạm vi rõ sau khi đánh giá tác động:

~~~text
User-agent: *
Disallow: /*?*session_id=
Disallow: /*?*cart_token=
~~~

Đây chỉ là ví dụ minh họa cú pháp và cần kiểm tra với URL thực tế. Không dùng rule này nếu nó chặn URL công khai cần Google đọc noindex, hoặc nếu parameter đó còn được dùng cho nội dung có giá trị.

### Không chặn toàn bộ /account/ rồi cho rằng dữ liệu đã an toàn

Nếu server trả dữ liệu account công khai, robots.txt không ngăn người ngoài truy cập. Phải sửa access control ở ứng dụng và server.

## 12. Dùng noindex để kiểm soát index của trang có thể crawl

noindex là chỉ thị yêu cầu công cụ tìm kiếm không đưa trang vào chỉ mục. Google cần crawl URL để đọc chỉ thị này.

### Meta robots

Ví dụ trên trang cart công khai nhưng không cần index:

~~~html
<meta name="robots" content="noindex">
~~~

### X-Robots-Tag

Có thể dùng HTTP response header, hữu ích khi muốn áp dụng cho nhiều loại response:

~~~http
X-Robots-Tag: noindex
~~~

### Khi nào dùng noindex?

- Trang login công khai nhưng không có giá trị tìm kiếm.
- Trang quên mật khẩu hoặc reset password.
- Cart page có thể truy cập nhưng không cần index.
- Trang checkout có thể được tải trước khi session hoàn tất.
- Trang wishlist unlisted có link chia sẻ nhưng không muốn xuất hiện trong Search.
- Các trang trạng thái hoặc xác nhận giao dịch được thiết kế để crawler có thể truy cập nhưng không nên index.

### Không dùng noindex như lớp bảo mật

Người có URL vẫn có thể truy cập trang nếu server không yêu cầu xác thực. Noindex chỉ kiểm soát việc xuất hiện trong kết quả tìm kiếm.

### Không chặn robots.txt trên URL cần Google đọc noindex

Nếu URL bị Disallow, Google không thể đọc meta robots hoặc X-Robots-Tag. Khi cần loại URL đã index, phải xử lý theo đúng trình tự.

## 13. Chọn canonical đúng cho URL có trạng thái và parameter

Canonical giúp hợp nhất các URL trùng hoặc rất giống nhau. Nó không phải công cụ bảo mật và không thay thế noindex.

### Cart và checkout thường không có canonical về trang sản phẩm

Một cart chứa nhiều sản phẩm không phải bản sao của trang sản phẩm. Không đặt canonical cart về trang chủ hoặc sản phẩm đầu tiên trong giỏ.

Nếu cart không cần index, dùng access control hoặc noindex theo tình trạng truy cập. Không dùng canonical sai chỉ để cố loại URL.

### Query parameter không tạo nội dung tìm kiếm mới

Ví dụ:

~~~text
/cart/?utm_source=email
/cart/?coupon=SUMMER
/cart/?session_id=abc123
~~~

Các parameter này thường thể hiện tracking hoặc trạng thái phiên, không phải một landing page độc lập. Nên loại bỏ parameter không cần khỏi URL hiển thị, giữ session trong cookie và ngăn các biến thể bị liên kết công khai.

### Trang danh mục có filter

Một số filter có thể tạo trang có giá trị tìm kiếm, chẳng hạn danh mục giày chạy bộ theo giới tính hoặc thương hiệu. Những filter khác chỉ tạo biến thể sắp xếp hoặc tổ hợp gần trùng lặp.

Cần quyết định riêng:

- Filter có nhu cầu tìm kiếm và nội dung đủ khác biệt: cân nhắc URL ổn định, nội dung hữu ích, canonical tự tham chiếu và index nếu phù hợp.
- Sort hoặc tracking không làm thay đổi nội dung cốt lõi: tránh tạo URL index riêng.
- Tổ hợp filter vô hạn hoặc không có giá trị: hạn chế crawl bằng URL design và robots policy sau khi xem xét index state.
- Trang filter không có kết quả: trả 404 phù hợp cho tổ hợp không tồn tại, không redirect mọi URL về một trang lỗi chung.

Không biến cart hoặc wishlist thành một nhánh của hệ thống filter có thể sinh vô hạn URL.

## 14. HTTP status phù hợp cho các trường hợp truy cập

HTTP status giúp trình duyệt, crawler và hệ thống khác hiểu request thành công, cần xác thực hay không còn tài nguyên.

| Tình huống | Response thường phù hợp | Lưu ý |
|---|---|---|
| Cart hợp lệ | 200 | Nội dung theo session, không index |
| Checkout hợp lệ | 200 | Chỉ trả sau khi kiểm tra session và quyền |
| Chưa xác thực | 401 hoặc luồng redirect đăng nhập phù hợp | Không trả nội dung riêng tư |
| Đã đăng nhập nhưng không có quyền | 403 hoặc 404 theo chính sách | Không tiết lộ dữ liệu người khác |
| Token chia sẻ wishlist hết hạn | 404/410 hoặc trạng thái phù hợp | Thu hồi quyền và token |
| Wishlist public bị xóa vĩnh viễn | 404 hoặc 410 | Xóa khỏi sitemap và cập nhật liên kết |
| URL không tồn tại | 404 | Không trả trang lỗi với 200 |
| Trang login công khai | 200 | Có thể dùng noindex |
| Trang public wishlist hợp lệ | 200 | Chỉ index khi chủ ý cho phép |

### Redirect đến login

Một số ứng dụng redirect người chưa đăng nhập đến trang login. Nếu dùng cách này:

- URL đích phải rõ ràng.
- Không tạo redirect loop.
- Không đưa URL riêng tư vào tham số redirect không được kiểm tra.
- Trang login không được hiển thị dữ liệu riêng tư.
- Không để Google index một loạt URL account chỉ vì redirect.
- Kiểm tra response bằng URL Inspection và log.

Có thể dùng 401 challenge cho API hoặc tài nguyên cần xác thực; trang web dành cho người dùng có thể chuyển đến login. Quan trọng là response không tiết lộ nội dung được bảo vệ.

### Không dùng 200 cho mọi trang lỗi

Nếu wishlist đã xóa nhưng URL vẫn trả trang “không tìm thấy” với HTTP 200, crawler có thể xem đây là soft 404. Hãy trả status phù hợp với tình trạng tài nguyên.

## 15. Internal links: cho crawler thấy trang quan trọng

Internal links giúp người dùng và crawler khám phá website. Cần ưu tiên liên kết đến nội dung công khai có giá trị tìm kiếm.

### Cart

Biểu tượng cart trong header có thể liên kết đến /cart/ để người dùng dễ mở giỏ hàng. Việc crawler phát hiện URL này không có nghĩa phải index. Trang có thể được bảo vệ bằng session, noindex và cache policy phù hợp.

Không cần ẩn biểu tượng cart khỏi người dùng hoặc cố làm link không thể crawl chỉ vì trang không index.

### Checkout

Checkout nên được mở từ cart hoặc bước tiếp theo trong luồng mua hàng. Không đặt liên kết checkout trong sitemap, menu nội dung hoặc footer SEO công khai.

### Account

Liên kết đăng nhập và tài khoản có thể xuất hiện trong header. Các trang dữ liệu phía sau phải được bảo vệ ở server. Không cần dùng nofollow để thay thế quyền truy cập.

### Wishlist

- Private wishlist: liên kết trong khu vực tài khoản.
- Unlisted wishlist: chia sẻ theo thao tác có chủ đích.
- Public wishlist: có thể liên kết từ profile công khai nếu chủ sở hữu cho phép và website muốn người dùng khám phá.

### Tránh link crawl trap

Không tạo hàng nghìn link đến:

- Cart URL có session khác nhau.
- Checkout step URL có token.
- Trang filter kết hợp vô hạn.
- Wishlist private có ID tuần tự.
- Trang account phân trang theo mã người dùng.
- URL chỉ thay đổi tracking parameter.

## 16. Quản lý XML sitemap

Sitemap nên tập trung vào URL công khai mà website muốn công cụ tìm kiếm khám phá và có khả năng index.

### Không đưa các URL sau vào sitemap

- Cart.
- Checkout.
- Account và các trang con riêng tư.
- Login và reset password nếu không có mục đích tìm kiếm.
- Private wishlist.
- Unlisted wishlist.
- URL chứa session ID, cart token hoặc reset token.
- Trang xác nhận đơn hàng.
- URL nội bộ hoặc URL staging.
- Các biến thể query không có nội dung độc lập.

### Có thể đưa public wishlist vào sitemap khi nào?

Chỉ khi:

- Chủ sở hữu đã chọn công khai.
- URL ổn định và không chứa bí mật.
- Nội dung phù hợp để mọi người xem.
- Trang được phép crawl và có thể index.
- Website thực sự muốn Google khám phá danh sách.
- Trang có canonical đúng.
- Trang đã bị gỡ hoặc chuyển private sẽ được xóa khỏi sitemap.

Không thêm mọi public wishlist một cách tự động nếu nội dung không có giá trị hoặc chủ sở hữu chưa hiểu rõ việc công khai.

### Sitemap không phải cơ chế bảo mật

Không đưa URL riêng tư vào sitemap là cần thiết, nhưng việc URL không nằm trong sitemap không ngăn crawler tìm thấy URL từ internal link, external link hoặc lịch sử crawl.

## 17. Cache và dữ liệu cá nhân

Một trang không index vẫn có thể bị lộ nếu CDN hoặc reverse proxy cache response sai.

### Cart và account

Response có trạng thái cá nhân nên dùng chính sách cache riêng tư phù hợp, thường là:

~~~http
Cache-Control: private, no-store
~~~

### Checkout và payment

Checkout thường cần no-store và bypass shared cache. Không cache nội dung chứa thông tin thanh toán, token hoặc dữ liệu người dùng.

### Public wishlist

Nếu public wishlist được index và cache, cần đảm bảo response thực sự công khai, không chứa ghi chú hoặc thông tin riêng tư của chủ sở hữu. TTL phải phù hợp với việc cập nhật và chuyển trạng thái public/private.

### Kiểm tra cache key

- Không để cache key bỏ qua session hoặc quyền khi response phụ thuộc người dùng.
- Bypass shared cache cho request đã xác thực nếu response riêng tư.
- Kiểm tra cookie và Authorization.
- Purge cache khi wishlist chuyển từ public sang private.
- Không để response public cũ tiếp tục phục vụ sau khi chủ sở hữu thu hồi quyền.
- Kiểm tra service worker cache ở trình duyệt.

Header không thay thế authorization. Cần kiểm thử response bằng nhiều tài khoản để bảo đảm dữ liệu không bị chia sẻ chéo.

## 18. JavaScript rendering và ứng dụng một trang

Một số website thương mại điện tử dùng SPA hoặc client-side rendering cho cart, checkout và account.

### Rủi ro

- Nội dung riêng tư xuất hiện trong HTML ban đầu trước khi kiểm tra quyền.
- API trả dữ liệu account mà không xác thực.
- JavaScript chỉ ẩn nội dung nhưng server vẫn trả dữ liệu.
- Noindex chỉ được thêm sau khi tải API.
- URL thay đổi bằng fragment khiến crawler khó nhận diện route.
- Trang lỗi hiển thị trong giao diện nhưng response vẫn trả 200.

### Nguyên tắc

- Kiểm tra quyền ở server hoặc API, không chỉ trong JavaScript.
- Không nhúng dữ liệu cá nhân vào initial state công khai.
- Không tải nội dung riêng tư trước khi xác thực.
- Dùng URL có thể hiểu và quản lý được.
- Dùng History API khi route thay đổi nội dung cần được crawler xử lý.
- Đảm bảo trang public có nội dung chính được render ổn định.
- Không dựa vào client-side redirect để bảo vệ API.

### Kiểm tra rendered HTML

Dùng URL Inspection và trình duyệt để kiểm tra Google thấy gì. Với account hoặc checkout, xác minh request chưa đăng nhập không nhận nội dung riêng tư. Với public wishlist, xác minh HTML được render có nội dung đúng và không chứa dữ liệu bị ẩn.

## 19. Quản lý trạng thái hết hạn, xóa và chuyển quyền riêng tư

Cart, checkout và wishlist có vòng đời. Khi trạng thái thay đổi, URL và response cần phản ánh đúng.

### Cart hết hạn

- Session hết hạn cần được thu hồi.
- Không phục vụ lại cart cũ cho người dùng khác.
- Cart trống có thể trả trang cart bình thường nhưng không index.
- Không giữ URL session cũ trong internal links hoặc sitemap.

### Checkout hết hạn

- Token checkout hết hạn không được mở lại giao dịch.
- Không hiển thị dữ liệu thanh toán cũ.
- Trả trạng thái phù hợp hoặc chuyển về cart theo luồng rõ ràng.
- Không để crawler kích hoạt lại checkout.

### Wishlist chuyển từ public sang private

1. Cập nhật quyền ở server.
2. Ngừng phục vụ nội dung công khai.
3. Thu hồi link chia sẻ hoặc token nếu cần.
4. Cập nhật noindex hoặc yêu cầu xác thực.
5. Purge CDN và cache liên quan.
6. Xóa URL khỏi sitemap.
7. Kiểm tra link nội bộ và profile công khai.
8. Theo dõi trạng thái index và yêu cầu gỡ tạm thời nếu cần.

### Wishlist bị xóa

- Trả 404 hoặc 410 phù hợp.
- Xóa khỏi sitemap.
- Xóa các liên kết nội bộ không còn dùng.
- Thu hồi token chia sẻ.
- Purge cache.
- Kiểm tra bản sao hoặc cache ở CDN.

Không redirect wishlist bị xóa về trang chủ một cách hàng loạt nếu không có nội dung thay thế tương ứng.

## 20. Xử lý URL cart/checkout/account đã xuất hiện trong Google

Nếu URL giao dịch hoặc tài khoản đã bị index, cần bảo vệ dữ liệu trước rồi mới xử lý trạng thái Search.

### Bước 1: Xác định URL và dữ liệu

- Lấy danh sách URL từ Search Console.
- Tìm query parameter, session ID hoặc token trong URL.
- Kiểm tra URL có còn truy cập công khai không.
- Xác định dữ liệu cá nhân hoặc giao dịch có thể bị lộ.
- Kiểm tra log, analytics và nguồn internal/external link.

### Bước 2: Bảo vệ server ngay

- Bật authentication hoặc kiểm tra session.
- Sửa authorization theo chủ sở hữu.
- Thu hồi token hoặc session nghi ngờ bị lộ.
- Xoay vòng bí mật khi cần.
- Chặn truy cập file/API liên quan.
- Kích hoạt quy trình ứng phó sự cố nếu có dấu hiệu lộ dữ liệu.

Không chờ URL biến mất khỏi Google mới bảo vệ nội dung.

### Bước 3: Chọn cách xử lý theo trạng thái

| Trạng thái | Hành động |
|---|---|
| Trang cần đăng nhập | Yêu cầu xác thực; crawler không được đọc dữ liệu riêng tư |
| Trang public nhưng không cần index | Cho crawler đọc noindex |
| URL session không còn hợp lệ | Thu hồi session và trả response phù hợp |
| Wishlist đã xóa | 404/410 và cập nhật sitemap |
| URL cũ có bản thay thế tương ứng | Redirect đến URL thay thế nếu phù hợp |
| URL nhạy cảm đang xuất hiện | Bảo vệ nguồn, sau đó dùng Removals nếu cần ẩn tạm thời |

### Bước 4: Dùng Removals đúng mục đích

Google Search Console Removals có thể giúp ẩn URL khỏi kết quả trong thời gian giới hạn. Đây là biện pháp tạm thời, không thay thế xác thực, phân quyền hoặc xử lý dữ liệu trên server.

### Bước 5: Xác nhận

- Kiểm tra URL bằng URL Inspection.
- Theo dõi Page Indexing report.
- Kiểm tra canonical và robots directives.
- Xác nhận URL không còn trong sitemap.
- Kiểm tra response sau khi đăng xuất.
- Kiểm tra bằng tài khoản không có quyền.
- Theo dõi lại sau khi Google crawl.

## 21. Kiểm thử bằng nhiều vai trò người dùng

Chính sách chỉ có ý nghĩa khi được kiểm tra ở từng trạng thái truy cập.

### Bộ vai trò kiểm thử

| Vai trò | Cart | Checkout | Account | Wishlist |
|---|---|---|---|---|
| Khách chưa đăng nhập | Cart session riêng | Chỉ tiếp tục nếu guest flow hợp lệ | Không xem dữ liệu | Không xem private list |
| Người dùng A | Chỉ cart của A | Checkout của A | Chỉ account A | Private list A |
| Người dùng B | Chỉ cart của B | Checkout của B | Chỉ account B | Không xem list A nếu chưa chia sẻ |
| Người được chia sẻ | Không truy cập cart | Không truy cập checkout | Không truy cập account | Chỉ xem wishlist được cấp quyền |
| Googlebot chưa đăng nhập | Không thấy dữ liệu cá nhân | Không thấy checkout | Không thấy account | Chỉ xem public wishlist được phép |

### Các kiểm thử bắt buộc

- Người dùng A không thể đọc cart hoặc order của B.
- Đổi ID trong URL không vượt qua authorization.
- Đăng xuất làm session cũ mất hiệu lực theo chính sách.
- Token chia sẻ wishlist có thể thu hồi.
- Người không có quyền nhận 401/403/404 phù hợp.
- Response riêng tư không bị cache và chia sẻ chéo.
- Googlebot không nhận dữ liệu cá nhân.
- Public wishlist chỉ hiển thị thông tin chủ sở hữu đã chọn công khai.
- URL đã xóa không tiếp tục trả nội dung cũ.

## 22. Theo dõi crawl và index bằng Search Console

Search Console giúp kiểm tra cách Google xử lý URL, nhưng không thay thế việc kiểm thử bảo mật ở server.

### URL Inspection

Dùng để kiểm tra:

- URL có thể crawl không?
- Robots.txt có chặn không?
- Trang có noindex không?
- Google chọn canonical nào?
- Trang trả status gì?
- Nội dung render có đúng không?

Không dùng URL Inspection thay cho kiểm thử đăng nhập. Một URL được báo “not indexed” không chứng minh dữ liệu an toàn.

### Page Indexing report

Theo dõi các nhóm URL không mong muốn:

- Cart.
- Checkout.
- Account.
- Private wishlist.
- URL chứa session parameter.
- URL trạng thái giao dịch.
- URL wishlist đã xóa hoặc chuyển private.

Nếu URL xuất hiện với lý do “Blocked by robots.txt”, điều đó chỉ nói crawler không được truy cập; không chứng minh nội dung đã được bảo vệ hoặc URL đã biến mất khỏi Search.

### Crawl Stats và server logs

Có thể kiểm tra:

- Googlebot đang yêu cầu những đường dẫn nào.
- Tần suất crawl cart/checkout hoặc parameter URL.
- Response code.
- Lỗi server.
- Hostload.
- Thời gian phản hồi.
- Các URL phát sinh bất thường.

Search Console và server logs bổ sung cho nhau. Không phải mọi URL được yêu cầu đều xuất hiện trong Page Indexing report.

## 23. Quy trình triển khai chính sách theo từng bước

### Bước 1: Kiểm kê route và URL

Liệt kê tất cả route liên quan đến:

- Cart.
- Checkout.
- Payment.
- Account.
- Login và reset password.
- Orders.
- Wishlist.
- Share wishlist.
- API và file liên quan.

Ghi rõ query parameter, cookie, token và trạng thái session.

### Bước 2: Phân loại mức độ công khai

Gán một trong các trạng thái:

- Public/indexable.
- Public/noindex.
- Private/authenticated.
- Unlisted/share-token.
- Expired/deleted.

Không để route ở trạng thái không rõ owner hoặc chính sách.

### Bước 3: Thiết kế access control

- Xác thực session.
- Phân quyền theo chủ sở hữu.
- Chống CSRF.
- Kiểm soát token.
- Tách dữ liệu giữa các tài khoản.
- Bảo vệ API và file.

### Bước 4: Thiết kế URL và session

- Không dùng session ID trong URL.
- Giữ URL chức năng ổn định.
- Tránh query parameter không cần thiết.
- Chuẩn hóa URL.
- Không tạo GET side effect.

### Bước 5: Thiết kế crawl và index

- Chọn URL cần noindex.
- Cho phép crawler đọc noindex khi cần xử lý index.
- Dùng robots.txt cho crawl trap đã được đánh giá.
- Không đưa URL riêng tư vào sitemap.
- Không dùng canonical sai để thay noindex.
- Kiểm soát internal links.

### Bước 6: Thiết kế cache

- private/no-store cho response cá nhân.
- Bypass shared cache cho session và checkout.
- Kiểm tra CDN cache key.
- Purge khi quyền wishlist thay đổi.
- Kiểm thử service worker cache.

### Bước 7: Kiểm thử vai trò và crawler

Dùng tài khoản test, session guest và URL Inspection. Xác nhận người dùng hợp lệ truy cập được, người không có quyền bị từ chối và crawler chỉ đọc nội dung công khai.

### Bước 8: Giám sát và review

- Kiểm tra Search Console.
- Kiểm tra log crawl.
- Kiểm tra lỗi authorization.
- Kiểm tra URL parameter.
- Review wishlist public.
- Kiểm tra sitemap.
- Kiểm tra cache.
- Rà soát chính sách sau thay đổi kiến trúc.

~~~mermaid
flowchart TD
    A["Kiểm kê route và URL"] --> B["Phân loại public, private, unlisted, expired"]
    B --> C["Thiết kế authentication và authorization"]
    C --> D["Chuẩn hóa URL, session và HTTP methods"]
    D --> E["Thiết lập crawl và index policy"]
    E --> F["Thiết lập cache và CDN"]
    F --> G["Kiểm thử vai trò người dùng và Googlebot"]
    G --> H{"Dữ liệu và index state đúng?"}
    H -->|Không| I["Sửa access, robots, noindex hoặc cache"]
    I --> G
    H -->|Có| J["Triển khai và giám sát Search Console"]
    J --> K["Review định kỳ và khi thay đổi luồng mua hàng"]
~~~

## 24. Ví dụ thực hành: website bán đồ gia dụng

Một website có các route:

~~~text
/cart/
/checkout/
/account/
/account/orders/
/wishlist/
/wishlist/share/7f8a...
/products/may-loc-khong-khi-abc/
~~~

### Hiện trạng

- Cart dùng session ID trong query string.
- Checkout được cache tại CDN.
- Account page có noindex nhưng API trả dữ liệu khi không có quyền.
- Wishlist mặc định public.
- Sitemap chứa URL account và wishlist.
- Robots.txt chặn /checkout/.
- URL wishlist đã xóa vẫn trả HTTP 200.

### Phân tích

- Session ID trong URL có thể bị lộ qua log và tạo URL trùng.
- CDN cache checkout có nguy cơ chia sẻ dữ liệu.
- Noindex không bảo vệ API account.
- Wishlist public mặc định có thể làm lộ thông tin người dùng.
- Sitemap đang quảng bá URL không cần index.
- Robots.txt chặn checkout khiến Google không đọc được noindex nếu cần.
- URL wishlist xóa trả 200 có thể tạo soft 404.

### Chính sách sau điều chỉnh

| Route | Truy cập | Crawl/index | Cache |
|---|---|---|---|
| /cart/ | Session cookie riêng | noindex nếu crawler đọc được; không sitemap | private/no-store |
| /checkout/ | Session và quyền hợp lệ | Không index; xử lý URL đã index trước khi áp dụng crawl block | no-store, bypass |
| /account/ | Đăng nhập và authorization | Không index nội dung cá nhân | private/no-store |
| /wishlist/ | Private mặc định | Không index | private/no-store |
| /wishlist/share/{token} | Token chia sẻ có thể thu hồi | Unlisted: noindex; public ổn định: xét index riêng | Theo trạng thái và dữ liệu |
| /products/may-loc-khong-khi-abc/ | Công khai | Crawl và index nếu đủ chất lượng | Cache công khai phù hợp |

### Các thay đổi thực hiện

1. Chuyển session ID khỏi URL sang cookie session.
2. Tắt cache dùng chung cho cart, checkout và account.
3. Sửa authorization ở API account.
4. Chuyển wishlist sang private mặc định.
5. Thêm tùy chọn công khai rõ ràng và thu hồi chia sẻ.
6. Loại URL cá nhân khỏi sitemap.
7. Xử lý URL checkout đã index để Google có thể đọc trạng thái phù hợp.
8. Sửa wishlist đã xóa trả 404/410.
9. Kiểm tra internal links và query parameter.
10. Theo dõi Search Console và log.

### Kết quả cần xác nhận

- Không có dữ liệu giữa các tài khoản bị chia sẻ.
- Không có session hoặc token nhạy cảm trong URL.
- Checkout không bị cache dùng chung.
- Private wishlist không thể truy cập bởi người ngoài.
- Chỉ public wishlist được chủ sở hữu cho phép mới có khả năng được index.
- Sitemap chỉ chứa URL công khai có giá trị.
- URL đã xóa trả status phù hợp.
- Cart, checkout và account không tạo crawl trap không cần thiết.

## 25. Những sai lầm thường gặp

- **Dùng robots.txt để bảo vệ dữ liệu:** robots.txt chỉ điều khiển crawler, không ngăn người truy cập.
- **Chặn URL trước khi Google đọc noindex:** crawler không thể nhìn thấy chỉ thị noindex.
- **Dùng noindex thay authentication:** nội dung vẫn có thể được xem trực tiếp.
- **Để session ID trong URL:** có thể bị lộ qua log, history, analytics và referrer.
- **Cache checkout ở CDN:** có thể phục vụ nhầm dữ liệu hoặc trạng thái giao dịch.
- **Chỉ bảo vệ trang HTML:** API, file và endpoint vẫn có thể mở.
- **Dựa vào ID khó đoán:** không thay thế authorization.
- **Dùng GET để thêm/xóa cart:** crawler hoặc link preview có thể kích hoạt thay đổi trạng thái.
- **Redirect mọi URL riêng tư về homepage:** tạo tín hiệu và trải nghiệm không phù hợp.
- **Dùng canonical về trang chủ cho cart:** canonical không phải lệnh loại index.
- **Đưa account và checkout vào sitemap:** làm nhiễu danh sách URL cần crawl.
- **Không phân biệt private và unlisted wishlist:** link chia sẻ không đồng nghĩa công khai để index.
- **Public wishlist mặc định:** có thể làm lộ thông tin cá nhân.
- **Không purge cache khi wishlist chuyển private:** response cũ có thể tiếp tục được phục vụ.
- **Trả 200 cho tài nguyên đã xóa:** có thể tạo soft 404.
- **Dùng nofollow để bảo vệ route:** nofollow không phải cơ chế phân quyền.
- **Chỉ kiểm tra bằng tài khoản chủ sở hữu:** bỏ sót lỗi truy cập chéo giữa các tài khoản.
- **Chỉ xem Search Console để kết luận an toàn:** báo cáo index không chứng minh server đã bảo vệ dữ liệu.
- **Coi mọi URL không index là lỗi:** cart, checkout, account và private wishlist thường không nên index.

## 26. Checklist nghiệm thu

### Cart

- Session được lưu an toàn, không nằm trong URL.
- Mỗi người dùng chỉ xem được cart của mình.
- GET không tạo thay đổi nghiệp vụ.
- Cart không nằm trong sitemap.
- Noindex được áp dụng khi phù hợp và crawler có thể đọc.
- Response không được cache dùng chung.
- Cart hết hạn không trả dữ liệu cho session khác.

### Checkout

- Có HTTPS và session hợp lệ.
- Kiểm tra quyền sở hữu cart/order.
- Chống CSRF và xác minh trạng thái giao dịch.
- Không có token hoặc dữ liệu thanh toán trong URL.
- Không cache response checkout.
- Không index checkout hoặc trang xác nhận.
- Không để crawler kích hoạt thao tác mua hàng.
- Token hết hạn được thu hồi.

### Account

- Authentication và authorization được kiểm tra ở server.
- Không truy cập chéo dữ liệu giữa tài khoản.
- API và file đều được bảo vệ.
- Login/reset page không có dữ liệu cá nhân.
- Token reset có thời hạn và được bảo vệ.
- Response dùng cache policy riêng tư.
- Không có account URL trong sitemap.
- Kiểm tra sau đăng xuất.

### Wishlist

- Private là chế độ mặc định.
- Public/unlisted/private được phân biệt rõ.
- Token chia sẻ có thể thu hồi và có phạm vi.
- Không công khai dữ liệu cá nhân ngoài lựa chọn.
- Unlisted không tự động index.
- Public wishlist chỉ index khi có chủ ý và giá trị.
- Chuyển private hoặc xóa sẽ cập nhật cache, sitemap và response.
- Không dùng ID tuần tự làm bảo vệ.

### Crawl và index

- robots.txt không bị dùng làm cơ chế bảo mật.
- URL cần noindex không bị chặn trước khi crawler đọc chỉ thị.
- Canonical phản ánh URL thực, không dùng để thay noindex.
- Sitemap chỉ chứa URL công khai có giá trị.
- Không có session ID trong URL.
- Query parameter được kiểm soát.
- Internal links không tạo crawl trap.
- HTTP status phản ánh đúng trạng thái.
- Search Console và server logs được theo dõi.

### Cache và kiểm thử

- CDN bypass response cá nhân.
- Cache-Control phù hợp.
- Cache key không chia sẻ response sai.
- Service worker không giữ dữ liệu riêng tư.
- Kiểm thử guest, account A, account B và người được chia sẻ.
- Kiểm tra URL Inspection cho nội dung công khai.
- Kiểm tra server authorization độc lập với Search Console.

## 27. Nguồn tham khảo chính thức

Tài liệu Google có thể thay đổi theo thời gian. Khi triển khai, cần đối chiếu hướng dẫn hiện hành:

- Google Search Central – [Control what you share on Google Search](https://developers.google.com/search/docs/crawling-indexing/control-what-you-share): dùng noindex, robots.txt và các cách kiểm soát nội dung xuất hiện trong Search.
- Google Search Central – [URL structure best practices](https://developers.google.com/search/docs/crawling-indexing/url-structure): URL parameter, session ID, URL phức tạp và khả năng crawl.
- Google Search Central – [Managing crawling of faceted navigation URLs](https://developers.google.com/crawling/docs/faceted-navigation): kiểm soát URL filter, tổ hợp parameter và crawl trap.
- Google Search Central – [Technical requirements](https://developers.google.com/search/docs/essentials/technical): điều kiện truy cập, HTTP 200 và nội dung có thể index.
- Google Search Central – [Crawl budget management](https://developers.google.com/crawling/docs/crawl-budget): crawl capacity, crawl demand và quản lý inventory URL.
- Google Search Console Help – [No page information in search results](https://support.google.com/webmasters/answer/7489871): khác biệt giữa robots.txt và noindex.
- Google Search Console Help – [Page indexing report](https://support.google.com/webmasters/answer/7440203): kiểm tra trạng thái index và các lý do URL không được index.

## Kết luận

Cart, checkout và account là các khu vực phục vụ giao dịch hoặc dữ liệu cá nhân, nên mặc định không được index và phải có kiểm soát truy cập phù hợp. Wishlist cần phân biệt private, unlisted và public; chỉ danh sách được chủ sở hữu chủ động công khai, không chứa dữ liệu nhạy cảm và có giá trị mới nên được xem xét index.

Hãy dùng authentication và authorization để bảo vệ dữ liệu, session cookie thay cho session ID trong URL, noindex cho trang công khai không cần xuất hiện trong Search, robots.txt để quản lý crawl trap sau khi đánh giá trạng thái index, và sitemap chỉ cho URL công khai có giá trị. Kiểm soát thêm HTTP status, CDN cache, internal links, API và vòng đời token. Cuối cùng, kiểm thử bằng nhiều vai trò người dùng và theo dõi Search Console cùng server logs. Một chính sách tốt phải đồng thời bảo vệ khách hàng, giữ luồng mua hàng hoạt động và dành khả năng crawl cho những trang sản phẩm, danh mục thực sự có ích trong tìm kiếm.
