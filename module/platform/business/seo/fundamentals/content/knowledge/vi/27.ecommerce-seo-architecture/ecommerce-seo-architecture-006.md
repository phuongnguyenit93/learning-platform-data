# Chọn chính sách lập chỉ mục cho wishlist riêng tư hoặc chia sẻ, tìm kiếm nội bộ và bộ lọc rỗng

Trong chương **Kiến trúc SEO thương mại điện tử**, bài học này hướng dẫn quyết định URL nào được Google crawl và lập chỉ mục đối với ba chức năng thường tạo ra nhiều URL phụ: wishlist (danh sách yêu thích), tìm kiếm nội bộ và bộ lọc sản phẩm. Các chức năng này hữu ích cho người mua, nhưng không phải mọi URL do chúng tạo ra đều là trang đích tìm kiếm có giá trị.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Trong thương mại điện tử, chính sách index phải cân bằng bốn mục tiêu: bảo vệ dữ liệu người dùng, giúp Google tìm thấy trang danh mục và sản phẩm có giá trị, tránh tạo URL trùng lặp hoặc vô hạn, và trả đúng trạng thái HTTP cho trang không tồn tại hay không có kết quả.

Sau bài học, bạn có thể:

- Phân biệt wishlist riêng tư, wishlist chia sẻ bằng liên kết và wishlist công khai có chủ đích.
- Tách yêu cầu bảo mật khỏi yêu cầu SEO: xác thực, quyền truy cập, noindex và robots.txt có vai trò khác nhau.
- Chọn chính sách index cho từng loại wishlist theo mức độ công khai và giá trị nội dung.
- Thiết lập noindex cho trang tìm kiếm nội bộ và kiểm soát URL truy vấn.
- Phân biệt tham số bộ lọc rỗng, tổ hợp lọc không hợp lệ và tổ hợp lọc hợp lệ nhưng không có sản phẩm.
- Chọn đúng giữa HTTP 200, 301, 404 và 410 theo trạng thái thực của URL.
- Dùng canonical, robots meta và robots.txt đúng mục đích.
- Giảm crawl traps do bộ lọc, sắp xếp, tìm kiếm và tổ hợp tham số.
- Xây dựng allowlist cho các trang lọc thực sự có giá trị SEO.
- Kiểm thử chính sách bằng URL Inspection, Page Indexing report, Crawl Stats và server logs.

## 1. Bắt đầu bằng câu hỏi: URL này có nên xuất hiện trên Google không?

Một website bán hàng có thể tạo ra hàng triệu URL từ những thao tác đơn giản:

- Người dùng lưu sản phẩm vào wishlist.
- Người dùng chia sẻ wishlist với bạn bè.
- Người dùng nhập từ khóa vào ô tìm kiếm nội bộ.
- Người dùng chọn màu, kích thước, thương hiệu, giá hoặc tình trạng còn hàng.
- Người dùng kết hợp nhiều bộ lọc, đổi thứ tự sắp xếp hoặc chuyển trang.

Một URL có thể hữu ích trong giao diện nhưng không hữu ích trong kết quả tìm kiếm. Ví dụ:

| URL/chức năng | Mục đích với người dùng | Quyết định index thường gặp |
|---|---|---|
| Wishlist cá nhân cần đăng nhập | Lưu sản phẩm để xem sau | Không công khai; không index |
| Wishlist chia sẻ qua link | Gửi danh sách cho người khác | Mặc định noindex, trừ khi chủ sở hữu công khai và trang có giá trị tìm kiếm |
| Wishlist công khai được biên tập | Gợi ý quà tặng hoặc bộ sưu tập sản phẩm | Có thể index nếu có nội dung hữu ích, ổn định và được kiểm duyệt |
| Trang kết quả tìm kiếm nội bộ | Giúp người dùng tìm sản phẩm trên cửa hàng | Thường noindex |
| Trang danh mục không lọc | Là trang đích chính cho nhu cầu mua sắm | Thường index nếu có sản phẩm và nội dung hữu ích |
| Trang lọc có nhu cầu tìm kiếm rõ | Ví dụ giày chạy bộ nam chống nước | Có thể index nếu được chọn có chủ đích |
| Trang lọc không có kết quả | Tổ hợp lọc không tìm thấy sản phẩm | HTTP 404 theo hướng dẫn faceted navigation của Google |
| URL có tham số lọc rỗng | Ví dụ color= không chọn giá trị | Chuẩn hóa hoặc redirect về URL không có tham số rỗng |
| URL sort-only | Cùng sản phẩm nhưng đổi thứ tự | Thường không index; canonical về trang danh mục tương ứng nếu nội dung chỉ khác thứ tự |

Không nên đặt mục tiêu “index tất cả URL có thể mở được”. Hãy chọn các trang công khai có nội dung riêng, đáp ứng nhu cầu tìm kiếm và có thể duy trì chất lượng.

## 2. Phân biệt crawl, index và quyền truy cập

Ba khái niệm này giải quyết ba vấn đề khác nhau:

- **Quyền truy cập:** người dùng hoặc crawler có được phép xem nội dung hay không.
- **Crawl:** Googlebot có thể gửi request và đọc nội dung URL hay không.
- **Index:** Google có đưa nội dung vào chỉ mục và cân nhắc hiển thị trong kết quả tìm kiếm hay không.

Một trang có thể được crawl nhưng không được index. Một URL bị robots.txt chặn có thể không được crawl, nhưng Google vẫn có thể biết URL từ liên kết bên ngoài và hiển thị URL đó mà không đọc được nội dung.

### 2.1. Công cụ điều khiển có vai trò khác nhau

| Cơ chế | Vai trò chính | Không giải quyết được |
|---|---|---|
| Authentication/authorization | Kiểm soát ai được xem nội dung | Không thay thế việc chọn URL index cho trang công khai |
| HTTP 401/403 hoặc redirect đăng nhập | Từ chối truy cập khi người dùng chưa có quyền | Không phải cách chuẩn hóa duplicate URL |
| robots.txt | Kiểm soát crawler có được fetch URL hay không | Không phải cơ chế bảo mật và không bảo đảm loại URL khỏi index |
| meta robots noindex | Yêu cầu công cụ tìm kiếm không đưa trang vào kết quả | Không bảo vệ dữ liệu khỏi người không có quyền |
| X-Robots-Tag | Cung cấp chỉ thị index qua HTTP response header | Không ngăn người dùng tải tài nguyên nếu server vẫn cho phép |
| rel=canonical | Gợi ý URL đại diện cho các trang trùng hoặc rất giống nhau | Không phải lệnh bảo mật hoặc lệnh noindex |
| HTTP 404/410 | Báo URL không có tài nguyên tương ứng hoặc đã bị xóa | Không thay thế quyền truy cập của tài khoản |

### 2.2. Noindex phải được crawler đọc

Google chỉ có thể xử lý meta robots hoặc X-Robots-Tag khi crawler truy cập được URL và đọc được chỉ thị. Nếu robots.txt chặn URL, Google không thể đọc noindex trên trang đó. Vì vậy, không nên vừa chặn một URL trong robots.txt vừa kỳ vọng Google đọc noindex để gỡ URL khỏi kết quả.

Ví dụ trang HTML cần loại khỏi kết quả tìm kiếm:

~~~html
<head>
  <meta name="robots" content="noindex">
</head>
~~~

Hoặc dùng HTTP header:

~~~http
HTTP/1.1 200 OK
X-Robots-Tag: noindex
Content-Type: text/html; charset=utf-8
~~~

Để noindex có hiệu lực, URL phải được crawl và phản hồi chứa chỉ thị phải đến được Googlebot. Sau khi Google đọc chỉ thị, trang sẽ được loại khỏi kết quả tìm kiếm theo quy trình crawl/index của Google.

### 2.3. Robots.txt không phải hàng rào bảo mật

Robots.txt là quy tắc crawler tự nguyện tuân thủ. Nó không ngăn người dùng, bot độc hại hoặc người biết URL truy cập nội dung. Không đặt thông tin cá nhân, mã đơn hàng, email, token chia sẻ hoặc nội dung wishlist riêng tư vào một URL rồi chỉ dựa vào Disallow để bảo vệ.

Nếu nội dung riêng tư, phải kiểm tra quyền truy cập tại server cho mọi request, kể cả request đến API, ảnh sản phẩm tùy chỉnh, file export và endpoint dữ liệu.

## 3. Wishlist riêng tư: ưu tiên quyền truy cập

Wishlist riêng tư là danh sách do một tài khoản tạo để lưu sản phẩm. Nội dung có thể chứa sở thích mua sắm, thông tin người nhận quà, ghi chú cá nhân hoặc sản phẩm mà người dùng chưa muốn công khai.

### 3.1. Chính sách đề xuất

- Yêu cầu đăng nhập và xác thực quyền sở hữu danh sách ở phía server.
- Chỉ chủ sở hữu và người được cấp quyền mới xem hoặc chỉnh sửa.
- Người dùng khác không được xem danh sách chỉ bằng cách thay ID trong URL.
- Không đưa URL wishlist riêng tư vào XML sitemap.
- Không tạo liên kết công khai từ trang danh mục hoặc hồ sơ người dùng đến wishlist riêng tư.
- Dùng cache-control phù hợp để tránh CDN hoặc proxy lưu nội dung cá nhân vào cache dùng chung.
- Không dựa vào meta noindex để thay thế authentication.

### 3.2. Xử lý request chưa đăng nhập

Có hai mô hình phổ biến:

**Mô hình A: chuyển người dùng đến trang đăng nhập**

~~~http
HTTP/1.1 302 Found
Location: /account/login?returnTo=%2Faccount%2Fwishlist
Cache-Control: private, no-store
~~~

Sau khi đăng nhập, server kiểm tra quyền sở hữu trước khi hiển thị wishlist. Trang đăng nhập không cần được lập chỉ mục; có thể đặt noindex trên trang này.

**Mô hình B: trả về trạng thái từ chối truy cập**

~~~http
HTTP/1.1 401 Unauthorized
Cache-Control: private, no-store
~~~

Nếu người dùng đã đăng nhập nhưng không có quyền với danh sách của tài khoản khác, server có thể trả 403 hoặc 404 tùy thiết kế bảo mật. Điều quan trọng là không trả nội dung danh sách cho request không có quyền.

### 3.3. Vì sao không nên dùng noindex làm bảo mật?

Noindex chỉ là chỉ thị dành cho công cụ tìm kiếm. Bất kỳ ai có URL vẫn có thể xem nội dung nếu server trả nội dung đó mà không xác thực. URL có ID khó đoán cũng không đủ để thay thế authorization.

Ví dụ không an toàn:

~~~text
/wishlist/8492051
~~~

Nếu server chỉ kiểm tra ID có tồn tại mà không kiểm tra người đang đăng nhập có quyền sở hữu, người dùng có thể thử ID khác để xem wishlist của người khác.

Thiết kế an toàn cần xác minh quan hệ giữa tài khoản, wishlist và quyền chia sẻ ở mỗi request.

### 3.4. Không để cache làm lộ wishlist

Với nội dung cá nhân, cần kiểm tra:

- Response có Cache-Control private hoặc no-store khi phù hợp.
- CDN không cache HTML theo URL mà bỏ qua cookie/session.
- API wishlist không trả dữ liệu của tài khoản trước khi người dùng đăng xuất.
- Back button không hiển thị nội dung cá nhân đã cache sau khi logout.
- Ảnh, file export hoặc API phụ cũng có quyền truy cập tương ứng.

Đây là kiểm thử quyền riêng tư và bảo mật; Search Console không thể thay thế các kiểm thử này.

## 4. Wishlist chia sẻ: link có thể truy cập không đồng nghĩa phải index

Wishlist chia sẻ cho phép chủ sở hữu gửi liên kết để bạn bè hoặc người nhận quà xem danh sách. Người nhận có thể không cần tài khoản. Do URL có thể truy cập công khai, Googlebot cũng có thể truy cập nếu phát hiện liên kết và không bị chặn.

### 4.1. Phân biệt ba mức chia sẻ

| Chế độ | Ai xem được? | Chính sách mặc định |
|---|---|---|
| Private | Chỉ chủ sở hữu hoặc người được cấp quyền | Authentication; không index |
| Link-only/unlisted | Người có liên kết chia sẻ | Cho phép truy cập theo token; thường noindex |
| Public/discoverable | Bất kỳ ai, có thể tìm thấy qua website hoặc Google | Chỉ index khi chủ sở hữu chọn công khai và nội dung đủ giá trị |

Link-only có nghĩa liên kết có thể được chuyển tiếp. Nó không giống quyền riêng tư tuyệt đối. Nếu danh sách có dữ liệu nhạy cảm, hãy yêu cầu xác thực hoặc chỉ chia sẻ các trường được chủ sở hữu cho phép.

### 4.2. Wishlist chia sẻ chỉ dành cho người nhận

Nếu mục tiêu chỉ là gửi link cho bạn bè, thường không cần trang xuất hiện trong Google:

- Dùng URL chia sẻ có token ngẫu nhiên đủ mạnh, có thể thu hồi và có thời hạn nếu nghiệp vụ yêu cầu.
- Không dùng email, tên đầy đủ, số điện thoại hoặc thông tin cá nhân làm token/slug.
- Không đưa URL vào sitemap.
- Không liên kết từ các trang công khai theo cách tạo ra một kho URL wishlist có thể crawl.
- Đặt meta robots noindex nếu trang công khai cho crawler truy cập nhưng không muốn xuất hiện trong tìm kiếm.
- Cho phép Googlebot crawl URL để đọc noindex; không chặn robots.txt đồng thời nếu đang cần Google xử lý chỉ thị noindex.
- Khi chủ sở hữu thu hồi hoặc xóa link, trả trạng thái phù hợp như 404 hoặc 410.

Ví dụ:

~~~html
<head>
  <meta name="robots" content="noindex">
</head>
~~~

Noindex không làm token an toàn hơn và không ngăn người khác chuyển tiếp link. Token phải được thiết kế như một thông tin cấp quyền truy cập có thể bị lộ, có thể thu hồi và không chứa dữ liệu định danh.

### 4.3. Wishlist công khai có giá trị tìm kiếm

Một số website muốn biến danh sách được chia sẻ thành nội dung khám phá, ví dụ:

- Bộ sưu tập quà tặng sinh nhật cho người yêu sách.
- Danh sách đồ dùng cần thiết cho người mới nuôi mèo.
- Bộ sưu tập sản phẩm cho một hoạt động hoặc dịp cụ thể.
- Danh sách sản phẩm được chuyên gia hoặc biên tập viên tuyển chọn.

Các trang này có thể được cân nhắc index nếu:

- Chủ sở hữu chủ động chọn chế độ public/discoverable.
- Trang có nội dung mô tả riêng, hữu ích và có ngữ cảnh.
- Danh sách không chỉ là một tập hợp sản phẩm tự động, trùng lặp và thay đổi liên tục.
- Người tạo danh sách hoặc nguồn biên tập được trình bày rõ khi phù hợp.
- Không công khai thông tin cá nhân hoặc ghi chú riêng tư.
- URL ổn định và có canonical tự tham chiếu.
- Có liên kết nội bộ hợp lý từ khu vực bộ sưu tập công khai.
- Chất lượng nội dung và cơ chế kiểm duyệt đủ để hạn chế spam, nội dung bất hợp pháp hoặc thao túng.

Ví dụ trang public có thể dùng:

~~~html
<link rel="canonical" href="https://shop.example.vn/wishlist/public/qua-tang-nguoi-me-sach">
~~~

Chỉ đưa những URL thực sự đủ điều kiện index vào sitemap. Nếu chủ sở hữu chuyển danh sách về link-only hoặc private, cần gỡ URL khỏi sitemap, đặt noindex nếu URL còn công khai truy cập được, hoặc yêu cầu authentication nếu nội dung trở thành riêng tư.

### 4.4. Trạng thái thay đổi theo vòng đời wishlist

| Sự kiện | Trạng thái trang | Hành động |
|---|---|---|
| Chủ sở hữu tạo wishlist private | Chỉ tài khoản được phép xem | Authentication, không sitemap, không index |
| Chủ sở hữu bật link sharing | Người có token truy cập | Noindex mặc định, kiểm soát token và quyền |
| Chủ sở hữu bật public/discoverable | Mọi người truy cập được | Đánh giá chất lượng; index chỉ khi đủ điều kiện |
| Chủ sở hữu chuyển public về unlisted | Link vẫn truy cập nhưng không muốn tìm kiếm | Gỡ khỏi sitemap, noindex và kiểm tra lại |
| Chủ sở hữu thu hồi link | Link không còn hợp lệ | 404 hoặc 410 |
| Wishlist bị xóa vĩnh viễn | Tài nguyên không còn tồn tại | 410 nếu biết đã xóa vĩnh viễn; 404 cũng phù hợp nếu không phân biệt được |

Không để URL đã thu hồi tiếp tục trả HTTP 200 với một trang “Danh sách không tồn tại”. Đó là soft 404 và làm tín hiệu trạng thái không rõ ràng.

## 5. Tìm kiếm nội bộ: phục vụ người mua, không nhất thiết phục vụ Google

Tìm kiếm nội bộ giúp người dùng tìm sản phẩm bằng từ khóa, mã hàng, thương hiệu hoặc nhu cầu. URL có thể được tạo theo dạng:

~~~text
/search?q=may-loc-khong-khi
/search?q=giay+chay+bo&sort=price-asc
/search?query=ao+khoac&brand=example
~~~

Mỗi truy vấn có thể tạo một trang mới. Khi người dùng tìm nhiều cụm từ, thêm bộ lọc và thay đổi sort, website có thể sinh ra số lượng URL rất lớn.

### 5.1. Chính sách mặc định cho trang kết quả tìm kiếm nội bộ

Thông thường, trang kết quả tìm kiếm nội bộ nên:

- Trả HTTP 200 khi endpoint tìm kiếm hoạt động bình thường, kể cả khi truy vấn không có kết quả.
- Có meta robots noindex hoặc X-Robots-Tag noindex.
- Không đưa URL kết quả tìm kiếm vào XML sitemap.
- Không dùng các trang kết quả tìm kiếm nội bộ làm trang danh mục trong menu SEO.
- Giới hạn độ dài query và số lượng tham số.
- Chuẩn hóa khoảng trắng, encoding và các tham số trùng lặp.
- Không cho phép query chứa dữ liệu cá nhân hoặc thông tin nhạy cảm xuất hiện trong URL.
- Dùng trang danh mục hoặc landing page biên tập làm đích SEO cho các nhu cầu tìm kiếm có giá trị.

Ví dụ:

~~~html
<head>
  <title>Kết quả tìm kiếm | Example Shop</title>
  <meta name="robots" content="noindex">
</head>
~~~

Trang tìm kiếm có thể hữu ích cho người mua ngay cả khi không có giá trị để xuất hiện trên Google. Không cần biến mọi truy vấn người dùng nhập thành một landing page SEO.

### 5.2. Trang tìm kiếm không có kết quả

Khi truy vấn nội bộ hợp lệ nhưng không tìm thấy sản phẩm:

- Vẫn hiển thị trang kết quả với thông báo rõ ràng.
- Gợi ý sửa lỗi chính tả, từ khóa gần nghĩa hoặc danh mục phổ biến.
- Giữ trải nghiệm tìm kiếm hoạt động.
- Dùng noindex như các trang kết quả nội bộ khác.
- Không tạo nội dung giả hoặc tự động hiển thị sản phẩm không liên quan chỉ để tránh trang trống.

Một trang kết quả tìm kiếm nội bộ không có sản phẩm vẫn khác với một URL danh mục hoặc tổ hợp facet không có kết quả. Không áp dụng máy móc quy tắc HTTP 404 của faceted navigation cho mọi truy vấn nội bộ.

### 5.3. Không dùng canonical để thay noindex cho search results

Canonical phù hợp khi nhiều URL thể hiện cùng một nội dung hoặc phiên bản rất giống nhau và cần chọn URL đại diện. Trang tìm kiếm nội bộ có nội dung thay đổi theo query, không nên mặc định canonical mọi query về trang chủ hoặc một danh mục không liên quan.

Nếu mục tiêu là không cho trang kết quả nội bộ xuất hiện trong Google, dùng noindex. Nếu mục tiêu là hợp nhất URL trùng nội dung, đánh giá canonical. Hai chỉ thị này không thay thế nhau.

### 5.4. Giảm số URL tìm kiếm được crawler phát hiện

- Không tạo hàng nghìn liên kết HTML crawlable đến mọi truy vấn tìm kiếm có thể.
- Không đưa URL search vào sitemap.
- Không để URL tìm kiếm tự động tạo chuỗi liên kết vô hạn.
- Hạn chế tham số tracking, session ID và tham số rỗng.
- Nếu có crawl trap quy mô lớn, cân nhắc quy tắc robots.txt cho mẫu URL không cần crawl sau khi đã xử lý trạng thái index của URL hiện có.

Nếu cần Google đọc noindex để gỡ các URL đã index, phải cho Google crawl chúng trước. Chặn robots.txt ngay có thể khiến Google không đọc được noindex.

### 5.5. Tạo landing page SEO thay vì index query tùy ý

Nếu dữ liệu tìm kiếm nội bộ cho thấy nhu cầu ổn định, hãy tạo trang danh mục hoặc landing page có chủ đích:

| Truy vấn nội bộ phổ biến | Landing page có thể xây dựng |
|---|---|
| máy lọc không khí cho phòng ngủ | Danh mục máy lọc không khí cho phòng ngủ |
| giày chạy bộ nam chống nước | Bộ sưu tập giày chạy bộ nam chống nước |
| quà tặng cho người yêu sách | Bộ sưu tập quà tặng cho người yêu sách |
| bàn làm việc nhỏ gọn | Danh mục bàn làm việc nhỏ gọn |

Trang đích cần có URL ổn định, tiêu đề/mô tả phù hợp, sản phẩm thực tế, nội dung giúp người mua chọn hàng và liên kết nội bộ. Không chỉ sao chép kết quả search vào một URL indexable rồi tạo hàng nghìn trang gần giống nhau.

## 6. Bộ lọc rỗng: phân loại trước khi chọn HTTP status

“Bộ lọc rỗng” có thể mô tả nhiều trạng thái kỹ thuật khác nhau. Cần phân biệt:

1. Tham số có mặt nhưng giá trị rỗng.
2. Bộ lọc có giá trị không hợp lệ hoặc lặp.
3. Tổ hợp lọc hợp lệ nhưng không có sản phẩm phù hợp.
4. Danh mục không còn sản phẩm.
5. Sản phẩm có tồn tại nhưng tất cả đang hết hàng.

Các trạng thái này không nên trả cùng một response.

### 6.1. Tham số lọc rỗng

Ví dụ:

~~~text
/collections/shoes?color=
/collections/shoes?brand=&sort=
/collections/shoes?size=&color=black
~~~

Nếu tham số rỗng không làm thay đổi nội dung, URL có thể được chuẩn hóa:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://shop.example.vn/collections/shoes/
~~~

Nếu còn tham số hợp lệ khác, chỉ loại bỏ tham số rỗng và giữ lại bộ lọc có ý nghĩa:

~~~text
Input:  /collections/shoes?brand=&color=black
Output: /collections/shoes/?color=black
~~~

Mục tiêu là một trạng thái nội dung tương ứng với một URL chuẩn. Không tạo nhiều URL chỉ khác tham số rỗng hoặc thứ tự tham số.

### 6.2. Bộ lọc không hợp lệ

Ví dụ:

~~~text
/collections/shoes?size=impossible-value
/collections/shoes?color=black&color=black
/collections/shoes?size=small&size=large
~~~

Nếu giá trị không tồn tại trong taxonomy hoặc tổ hợp không hợp lệ theo logic sản phẩm, server nên xử lý nhất quán. Với URL facet vô nghĩa hoặc tham số lặp không được hỗ trợ, có thể trả 404. Nếu tham số lặp chỉ là một cách viết khác của cùng giá trị và hệ thống có thể chuẩn hóa an toàn, redirect 301 về URL chuẩn.

Không âm thầm bỏ qua giá trị sai rồi trả một trang danh mục chung với HTTP 200 nếu điều đó khiến URL sai có vẻ là một trang hợp lệ.

### 6.3. Tổ hợp lọc hợp lệ nhưng không có sản phẩm

Ví dụ:

~~~text
/collections/shoes?color=green&size=small&brand=brand-x
~~~

Nếu tổ hợp filter hợp lệ nhưng không có sản phẩm nào khớp, Google khuyến nghị trả HTTP 404 cho URL faceted navigation không có kết quả. Trang cần hiển thị thông báo không tìm thấy sản phẩm, nhưng response phải phản ánh rằng tổ hợp URL đó không có tài nguyên phù hợp.

Không redirect mọi tổ hợp rỗng về trang danh mục chung. Redirect như vậy làm mất ngữ nghĩa của URL và có thể khiến crawler khó phân biệt trang không tồn tại với trang danh mục thật.

### 6.4. Danh mục không có sản phẩm

Đây là trường hợp khác với một tổ hợp facet:

- Nếu danh mục vẫn là một phần của cấu trúc cửa hàng nhưng hiện chưa có sản phẩm, Google khuyến nghị dùng noindex cho trang danh mục trống.
- Nếu danh mục đã bị xóa khỏi điều hướng, tìm kiếm nội bộ và cấu trúc website, có thể trả 404.
- Nếu danh mục có kế hoạch mở bán trở lại, hãy quyết định theo vòng đời nội dung và giá trị trang; không giữ một trang 200 vô thời hạn chỉ có tiêu đề và vùng trống.

### 6.5. Sản phẩm còn tồn tại nhưng hết hàng

Không nhầm “không có sản phẩm phù hợp với bộ lọc” với “các sản phẩm hiện có đều hết hàng”.

Nếu sản phẩm vẫn là thực thể có thật, trang sản phẩm còn thông tin hữu ích và dự kiến có thể bán lại, thường giữ trang sản phẩm hoạt động với HTTP 200 và trạng thái hết hàng. Không xóa trang sản phẩm hoặc trả 404 chỉ vì tồn kho tạm thời bằng 0.

Trang danh mục vẫn có thể có sản phẩm hết hàng. Hãy thể hiện rõ trạng thái và quyết định cách sắp xếp/ẩn sản phẩm theo trải nghiệm người dùng.

### 6.6. Pagination vượt quá trang cuối

Ví dụ danh mục chỉ có ba trang nhưng URL yêu cầu page 9:

~~~text
/collections/shoes?page=9
~~~

Nếu trang 9 không tồn tại, trả 404 thay vì trả cùng nội dung trang 1 với HTTP 200. Không để các URL pagination vô hạn được sinh ra từ giá trị page tùy ý.

## 7. Bảng quyết định HTTP status và robots directive

| Trạng thái | HTTP | Index directive | Ghi chú |
|---|---:|---|---|
| Wishlist private, chưa đăng nhập | 302 đến login hoặc 401 | Nội dung private không được phục vụ | Kiểm tra quyền tại server |
| Wishlist private, người dùng không có quyền | 403 hoặc 404 | Không index | Không tiết lộ nội dung |
| Wishlist link-only, vẫn hoạt động | 200 | noindex mặc định | Token không phải cơ chế bảo mật duy nhất |
| Wishlist public, có giá trị SEO | 200 | indexable, self-canonical | Chỉ khi chủ sở hữu công khai |
| Wishlist link bị thu hồi | 404 hoặc 410 | Không index | Không trả 200 với thông báo xóa |
| Internal search có kết quả | 200 | noindex | Giữ chức năng cho người dùng |
| Internal search không có kết quả | 200 | noindex | Hiển thị gợi ý hữu ích |
| Tham số filter rỗng, không có ý nghĩa | 301 | Chuyển về URL chuẩn | Bỏ tham số rỗng |
| Facet không hợp lệ hoặc tổ hợp không có kết quả | 404 | Không index | Theo hướng dẫn Google về faceted URLs |
| Category không có sản phẩm | 200 + noindex hoặc 404 | Tùy vòng đời danh mục | Nếu đã xóa khỏi cấu trúc, cân nhắc 404 |
| Product còn tồn tại nhưng hết hàng | 200 | Có thể index | Cập nhật availability, giữ thông tin sản phẩm |
| Pagination vượt trang cuối | 404 | Không index | Không trả trang đầu với status 200 |
| Sort-only URL trùng danh mục | 200 | Canonical về danh mục gốc | Nếu nội dung chỉ khác thứ tự |

HTTP status mô tả trạng thái tài nguyên. Robots directive mô tả cách công cụ tìm kiếm xử lý nội dung. Hai lớp phải nhất quán với nhau.

## 8. Canonical, noindex và robots.txt trong kiến trúc bộ lọc

### 8.1. Khi nào dùng canonical?

Canonical phù hợp khi các URL là phiên bản trùng hoặc rất giống nhau và website muốn chỉ ra URL đại diện.

Ví dụ trang danh mục được sắp xếp theo giá:

~~~html
<link rel="canonical" href="https://shop.example.vn/collections/shoes/">
~~~

Nếu trang sort chỉ thay đổi thứ tự của cùng danh sách sản phẩm, canonical về trang danh mục gốc có thể phù hợp.

Không nên canonical mọi trang lọc về trang danh mục gốc nếu các trang lọc có nội dung khác biệt đáng kể và được thiết kế làm landing page SEO. Với trang lọc được chọn index, dùng URL ổn định và canonical tự tham chiếu.

Canonical là tín hiệu, không phải lệnh tuyệt đối. Google có thể chọn canonical khác nếu các tín hiệu và nội dung không nhất quán.

### 8.2. Khi nào dùng noindex?

Dùng noindex khi URL có thể truy cập công khai nhưng không nên xuất hiện trong kết quả tìm kiếm:

- Trang kết quả tìm kiếm nội bộ.
- Wishlist chia sẻ chỉ dành cho người có link nhưng không phải nội dung khám phá.
- Trang lọc không có giá trị SEO nhưng cần Google đọc chỉ thị.
- Trang utility hoặc tài khoản công khai một phần nhưng không có nội dung tìm kiếm phù hợp.

Noindex không phải canonical. Nếu muốn loại một trang khỏi Search, không cần canonical nó về trang chủ. Nếu muốn hợp nhất bản trùng, dùng canonical phù hợp.

### 8.3. Khi nào dùng robots.txt?

Google khuyến nghị dùng robots.txt để ngăn crawl các URL faceted navigation khi website không cần các URL này xuất hiện trong Google Search hoặc sản phẩm Google khác. Điều này có thể giảm crawl trên các tổ hợp lọc vô ích và giảm tải server.

Ví dụ minh họa:

~~~text
User-agent: Googlebot
Disallow: /*?*color=
Disallow: /*?*size=
Disallow: /*?*brand=
~~~

Đây chỉ là mẫu minh họa. Trước khi triển khai, phải kiểm tra thứ tự và cấu trúc query thực tế, tránh chặn nhầm URL danh mục hoặc trang sản phẩm có giá trị.

Lưu ý:

- Robots.txt chặn crawl, không bảo đảm xóa URL đã index.
- Nếu Google cần đọc noindex, không được chặn URL đó.
- Không chặn toàn bộ thư mục wishlist nếu trong đó có trang public được chọn index.
- Không dùng robots.txt để bảo vệ dữ liệu riêng tư.
- Khi URL cần index, đừng chặn các tài nguyên quan trọng khiến Google không render được nội dung.

### 8.4. Trình tự xử lý URL đã index nhưng cần loại bỏ

1. Cho phép Google crawl URL.
2. Trả noindex trong HTML hoặc X-Robots-Tag.
3. Kiểm tra bằng URL Inspection để xác nhận Googlebot nhận được chỉ thị.
4. Theo dõi Page Indexing report đến khi URL được loại khỏi kết quả.
5. Nếu URL pattern vẫn tạo crawl trap, cân nhắc riêng việc giảm crawl bằng robots.txt. Cần hiểu rằng URL bị chặn không còn cho Google đọc noindex; nếu URL được phát hiện từ liên kết bên ngoài, Google vẫn có thể hiển thị URL-only result. Nếu ưu tiên là tiếp tục bảo đảm chỉ thị noindex được đọc, hãy giữ URL crawlable và chấp nhận chi phí crawl.

Nếu chặn ngay ở bước đầu, Google có thể không đọc được noindex và URL vẫn xuất hiện dưới dạng URL-only result nếu có tín hiệu bên ngoài.

### 8.5. Không dựa vào rel=nofollow để giải quyết toàn bộ crawl trap

Có thể dùng rel=nofollow trên liên kết đến URL lọc trong một số tình huống, nhưng Google lưu ý mọi liên kết trỏ đến URL cụ thể phải được gắn nofollow thì tín hiệu này mới nhất quán. Đây không phải cách thay thế robots.txt hoặc chính sách URL rõ ràng.

Tốt nhất là thiết kế hệ thống chỉ tạo và liên kết đến các URL lọc cần thiết, thay vì để crawler phát hiện mọi tổ hợp.

## 9. Thiết kế URL faceted navigation có kiểm soát

### 9.1. Chuẩn hóa thứ tự tham số

Hai URL dưới đây có thể đại diện cùng một tập sản phẩm:

~~~text
/shoes?color=black&size=small&brand=brand-x
/shoes?brand=brand-x&size=small&color=black
~~~

Hãy chọn một thứ tự tham số chuẩn và dùng nhất quán. Có thể sắp xếp theo thứ tự cố định:

1. category
2. brand
3. color
4. size
5. price range
6. availability

Thứ tự cụ thể tùy hệ thống, nhưng cần ổn định ở mọi internal link, canonical, sitemap và redirect.

### 9.2. Dùng dấu phân cách URL tiêu chuẩn

Khi dùng query parameters, sử dụng dấu ampersand (&) tiêu chuẩn để phân tách tham số. Không tự tạo dấu phân cách khó nhận diện như dấu chấm phẩy, dấu phẩy hoặc ngoặc vuông nếu không có lý do kỹ thuật đặc biệt.

### 9.3. Loại bỏ tham số không làm thay đổi nội dung

Các tham số như tracking ID, session ID, empty value hoặc default value không nên tạo thêm một URL indexable nếu chúng không làm thay đổi nội dung trang.

Ví dụ:

~~~text
Input:  /shoes?color=black&utm_source=email&sort=default
Output: /shoes?color=black
~~~

Nếu URL đã được chia sẻ hoặc crawl, redirect 301 về URL chuẩn khi nội dung tương đương.

### 9.4. Không tạo tổ hợp trùng lặp

- Không cho cùng một facet xuất hiện nhiều lần nếu logic không hỗ trợ.
- Không cho phép thứ tự giá trị tạo ra nhiều URL cho cùng một trạng thái.
- Chuẩn hóa chữ hoa/chữ thường nếu hệ thống coi chúng tương đương.
- Chuẩn hóa encoding và dấu cách.
- Giới hạn số lượng giá trị trong một facet.
- Không tạo URL mới khi người dùng chọn lại giá trị đã chọn.

### 9.5. Dùng fragment cho trạng thái lọc không cần crawl

Google Search nhìn chung không dùng URL fragment (#) để crawl và lập chỉ mục nội dung khác biệt. Nếu bộ lọc chỉ là trạng thái giao diện, không cần trang lọc độc lập trong Search và không cần server trả nội dung riêng theo URL, fragment có thể tránh tạo một URL crawlable mới.

Ví dụ:

~~~text
/shoes#color=black&size=small
~~~

Không dùng fragment cho trang lọc cần index, vì Google không coi fragment là một URL nội dung độc lập. Đồng thời, phải bảo đảm trải nghiệm điều hướng, chia sẻ và analytics vẫn hoạt động đúng.

## 10. Allowlist: chỉ index những trang lọc có giá trị

Không phải mọi filter URL đều phải noindex hoặc disallow. Một số tổ hợp lọc có thể tương ứng nhu cầu tìm kiếm ổn định và xứng đáng trở thành landing page.

### 10.1. Tiêu chí đưa một trang lọc vào allowlist

- Có nhu cầu tìm kiếm đủ rõ và ổn định.
- Có đủ sản phẩm phù hợp và thường xuyên còn khả năng mua.
- Nội dung trang đáp ứng ý định tìm kiếm, không chỉ là tập kết quả quá mỏng.
- Có title, heading và nội dung mô tả đúng tổ hợp lọc.
- URL ổn định, không phụ thuộc session hoặc token.
- Có internal link từ category/navigation/editorial page phù hợp.
- Canonical tự tham chiếu.
- Không trùng gần như hoàn toàn với một trang indexable khác.
- Có người chịu trách nhiệm cập nhật khi catalog thay đổi.

### 10.2. Ví dụ allowlist

| URL | Đánh giá | Quyết định |
|---|---|---|
| /shoes/running/men/waterproof/ | Nhu cầu rõ, có danh sách sản phẩm ổn định | Có thể index |
| /shoes?color=black&size=small | Tổ hợp thông thường, không có nội dung riêng | Không index mặc định |
| /shoes?sort=price-asc | Chỉ đổi thứ tự sản phẩm | Canonical về category |
| /shoes?brand=brand-x&color=green | Ít sản phẩm, nhu cầu chưa rõ | Không index |
| /shoes?brand=brand-y&size=small&color=red | Không có kết quả | 404 |

### 10.3. Triển khai allowlist

Một cách quản lý là định nghĩa các landing page được phép index trong cấu hình hoặc CMS:

~~~text
INDEXABLE_FACETS
  /shoes/running/men/
  /shoes/running/men/waterproof/
  /bags/laptop/15-inch/
~~~

Các URL ngoài allowlist dùng noindex hoặc chiến lược crawl control phù hợp. Không nên chỉ kiểm tra xem URL có tham số hay không; cần kiểm tra trạng thái nội dung và cấu hình index của từng nhóm trang.

### 10.4. Trang allowlist phải là landing page thực sự

Nếu trang lọc được index:

- Dùng title và H1 mô tả rõ nhu cầu.
- Hiển thị số lượng sản phẩm và trạng thái tồn kho.
- Có nội dung hữu ích giải thích tiêu chí chọn sản phẩm.
- Có liên kết đến sản phẩm và danh mục cha.
- Có canonical tự tham chiếu.
- Chỉ đưa vào sitemap khi canonical và indexable.
- Theo dõi nếu trang trở nên rỗng hoặc gần như trùng lặp.

Không nên tạo hàng loạt trang indexable chỉ bằng cách đổi một từ trong title trong khi sản phẩm và nội dung không khác biệt đáng kể.

## 11. Ví dụ kiến trúc cho một cửa hàng trực tuyến

Giả sử cửa hàng bán giày, có:

- Trang danh mục giày chạy bộ.
- Bộ lọc màu, size, thương hiệu và khoảng giá.
- Wishlist cá nhân cho người đăng nhập.
- Wishlist chia sẻ bằng liên kết.
- Ô tìm kiếm nội bộ.

### 11.1. Nhóm URL và chính sách

| URL | Trạng thái | Response/index |
|---|---|---|
| /collections/running-shoes/ | Danh mục chính | 200, indexable |
| /collections/running-shoes/men/waterproof/ | Landing page được chọn | 200, self-canonical, indexable |
| /collections/running-shoes?color=black&size=small | Bộ lọc thường | 200, noindex hoặc crawl control theo chính sách |
| /collections/running-shoes?color= | Tham số rỗng | 301 về danh mục sạch |
| /collections/running-shoes?color=green&size=small | Không có sản phẩm phù hợp | 404 |
| /search?q=running+shoes | Kết quả tìm kiếm nội bộ | 200, noindex |
| /search?q=unknown+product | Tìm kiếm không có kết quả | 200, noindex |
| /account/wishlist/ | Wishlist riêng tư | Login gate, không index |
| /wishlist/share/opaque-token | Wishlist chia sẻ link-only | 200, noindex mặc định |
| /wishlist/public/running-gifts | Wishlist công khai được biên tập | 200, self-canonical, có thể index |
| /wishlist/share/revoked-token | Link đã thu hồi | 404 hoặc 410 |

### 11.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A[URL được request] --> B{Nội dung có cần bảo mật?}
    B -->|Có| C{Người dùng có quyền?}
    C -->|Không| D[401/403 hoặc chuyển login]
    C -->|Có| E[Phục vụ nội dung riêng tư]
    B -->|Không| F{Loại URL?}
    F -->|Search nội bộ| G[200 + noindex]
    F -->|Filter| H{Trạng thái filter?}
    H -->|Rỗng, không có ý nghĩa| I[301 về URL chuẩn]
    H -->|Sai hoặc không có kết quả| J[404]
    H -->|Có kết quả| K{Có trong allowlist SEO?}
    K -->|Có| L[200 + self-canonical + indexable]
    K -->|Không| M[200 + noindex hoặc robots crawl control]
    F -->|Wishlist chia sẻ| N{Chủ sở hữu chọn public?}
    N -->|Không| O[200 + noindex]
    N -->|Có| P{Nội dung có giá trị SEO?}
    P -->|Có| Q[200 + self-canonical + indexable]
    P -->|Không| O
~~~

### 11.3. Cấu hình sitemap

XML sitemap chỉ nên chứa URL canonical, indexable và có giá trị:

**Nên có:**

- Trang danh mục chính.
- Trang sản phẩm canonical.
- Landing page facet đã được duyệt.
- Wishlist public được biên tập nếu đáp ứng tiêu chí index.

**Không nên có:**

- Wishlist private.
- Wishlist link-only noindex.
- Trang kết quả tìm kiếm nội bộ.
- URL sort-only.
- URL facet không nằm trong allowlist.
- URL filter rỗng, lỗi hoặc không có kết quả.
- URL đã redirect hoặc đã xóa.

Sitemap là tín hiệu discovery, không phải công cụ buộc Google index URL. Không đưa URL noindex hoặc non-canonical vào sitemap.

## 12. Quy trình kiểm thử và theo dõi

### Bước 1: Lập danh sách pattern URL

Phân nhóm:

- Wishlist private.
- Wishlist shareable.
- Internal search.
- Faceted navigation.
- Sort và pagination.
- Empty parameter.
- Invalid/zero-result combination.

### Bước 2: Kiểm tra response thực tế

Với từng nhóm, kiểm tra:

- HTTP status.
- Redirect chain.
- Location header.
- Cache-Control.
- HTML meta robots.
- X-Robots-Tag.
- Canonical.
- Nội dung trả về khi chưa đăng nhập.
- Nội dung trả về với tài khoản không có quyền.

Không chỉ kiểm tra source HTML trong trình duyệt đã đăng nhập; hãy thử request ở trạng thái anonymous và tài khoản khác.

### Bước 3: Kiểm tra robots.txt

Đối chiếu từng rule với URL thực tế:

- Có chặn nhầm trang sản phẩm hoặc category không?
- Có chặn URL cần Google đọc noindex không?
- Có chặn tài nguyên cần để render trang không?
- Có để lọt những pattern query không cần crawl không?

### Bước 4: Kiểm tra canonical và sitemap

- URL indexable có self-canonical đúng không?
- URL sort/duplicate có canonical nhất quán không?
- Sitemap có chứa URL noindex hoặc redirect không?
- Wishlist private hoặc search results có bị đưa vào sitemap do CMS tự sinh không?
- Các landing page facet allowlist có internal link và sitemap phù hợp không?

### Bước 5: Dùng Search Console

- **URL Inspection:** xem Googlebot nhận status, canonical và robots directive nào.
- **Page Indexing report:** xem URL bị loại do noindex, blocked by robots.txt, duplicate, soft 404 hoặc các trạng thái khác.
- **Crawl Stats report:** kiểm tra xu hướng crawl theo host, response code và loại file.
- **Sitemaps report:** xác minh sitemap chỉ gửi URL mong muốn.

### Bước 6: Đối chiếu server logs

Phân tích request từ Googlebot đã xác minh:

- Số request đến URL search.
- Số request đến URL facet.
- Tỷ lệ 200, 301, 404, 410 và 5xx.
- Các tham số tạo nhiều biến thể.
- URL bị crawl lặp lại nhưng không có giá trị.
- Tác động đến tốc độ phát hiện sản phẩm và landing page mới.

Không chỉ dựa vào User-Agent tự khai báo để kết luận request là Googlebot; xác minh crawler theo hướng dẫn chính thức của Google khi phân tích log.

### Bước 7: Theo dõi sau triển khai

- Số URL search/facet được index giảm theo mục tiêu.
- Trang sản phẩm và category quan trọng vẫn được crawl.
- Không có tăng đột biến 5xx hoặc soft 404.
- URL public wishlist được index đúng phạm vi đã chọn.
- Không phát hiện nội dung private trong kết quả tìm kiếm hoặc cache công khai.
- Crawl requests tập trung hơn vào trang có giá trị.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Wishlist private xuất hiện trên Google | Server trả nội dung cho anonymous hoặc thiếu quyền kiểm soát | Sửa authorization, thu hồi cache/token, xử lý index sau khi nội dung đã được bảo vệ |
| Wishlist private bị lộ qua CDN | Cache không phân biệt session | Cache-Control private/no-store, sửa cache key và purge cache |
| Wishlist share link xuất hiện trong Search | Trang public truy cập được, thiếu noindex | Thêm noindex, cho Google crawl để đọc, gỡ khỏi sitemap |
| Wishlist public không được index | Nội dung mỏng, trùng lặp hoặc không được liên kết | Đánh giá giá trị, tính độc nhất, canonical và internal links |
| Trang search nội bộ được index | Thiếu noindex hoặc crawler không đọc được chỉ thị | Cho crawl, trả noindex và kiểm tra URL Inspection |
| URL search/facet bị crawl quá nhiều | Tổ hợp query vô hạn và liên kết crawlable | Chuẩn hóa URL, giảm link phát sinh, robots crawl control có kiểm soát |
| URL filter rỗng tạo nhiều duplicate | Tham số rỗng không được loại bỏ | 301 về URL chuẩn |
| Tổ hợp filter không có kết quả trả 200 | Empty state không phản ánh trạng thái tài nguyên | Trả 404 cho facet combination zero-result |
| Trang category trống bị index | Trang vẫn trả 200 nhưng không có nội dung hữu ích | Noindex hoặc 404 theo vòng đời danh mục |
| Trang sort xuất hiện nhiều lần | Sort URL không canonical về danh mục gốc | Canonical nhất quán hoặc chuẩn hóa URL |
| Trang sản phẩm bị chặn nhầm | Robots pattern quá rộng | Thu hẹp rule và kiểm tra các URL quan trọng |
| Google vẫn hiển thị URL bị robots block | Crawler không đọc được noindex | Cho crawl để đọc noindex hoặc dùng cơ chế phù hợp |
| Google báo soft 404 | Trang trả 200 nhưng nội dung thể hiện không tồn tại | Trả đúng 404/410 hoặc cung cấp nội dung thực sự có giá trị |

## 14. Bài tập tự kiểm tra

Một cửa hàng trực tuyến có các URL và trạng thái sau (dữ liệu giả định):

| URL | Trạng thái nghiệp vụ |
|---|---|
| /account/wishlist/ | Wishlist của tài khoản, cần đăng nhập |
| /wishlist/share/a8f3c2d9 | Danh sách được chia sẻ bằng token, người có link xem được |
| /wishlist/public/gifts-for-readers | Danh sách quà tặng do biên tập viên tuyển chọn, có mô tả và liên kết sản phẩm |
| /search?q=running+shoes | Kết quả tìm kiếm nội bộ có sản phẩm |
| /search?q=unknown-item | Kết quả tìm kiếm nội bộ không có sản phẩm |
| /shoes?color=&size=small | Tham số color rỗng, size hợp lệ |
| /shoes?color=green&size=small | Tổ hợp filter hợp lệ nhưng không có sản phẩm |
| /shoes?sort=price-asc | Cùng danh mục, chỉ đổi thứ tự |
| /shoes?page=99 | Trang pagination vượt quá trang cuối |
| /products/runner-x | Sản phẩm còn tồn tại nhưng hiện hết hàng |

**Yêu cầu:**

1. Chọn HTTP status và chính sách index cho từng URL.
2. Giải thích vì sao noindex không thay thế authentication cho wishlist private.
3. Chọn cách xử lý URL filter rỗng và tổ hợp filter không có kết quả.
4. Xác định URL nào có thể đưa vào sitemap.
5. Nêu thứ tự triển khai nếu trang search nội bộ hiện đã xuất hiện trong Google.
6. Đề xuất cách kiểm tra xem robots.txt có chặn nhầm trang sản phẩm hay không.

**Gợi ý tự đối chiếu:**

- Wishlist private yêu cầu authentication. Anonymous request chuyển đến login hoặc nhận 401; tài khoản không có quyền nhận 403/404. Không dựa vào noindex hoặc token URL làm bảo mật.
- Wishlist share token có thể truy cập công khai qua link nhưng mặc định noindex nếu chỉ phục vụ chia sẻ cá nhân. Danh sách public do biên tập viên tuyển chọn có thể index nếu nội dung đủ giá trị, URL ổn định và canonical tự tham chiếu.
- Search nội bộ có kết quả hoặc không có kết quả vẫn phục vụ chức năng bằng HTTP 200 và noindex.
- Tham số color rỗng nên được loại bỏ và redirect 301 về URL giữ size=small.
- Tổ hợp filter hợp lệ nhưng không có sản phẩm trả 404 theo hướng dẫn Google faceted navigation.
- Sort-only URL có thể canonical về trang danh mục gốc nếu chỉ khác thứ tự.
- Pagination vượt trang cuối trả 404.
- Sản phẩm còn tồn tại nhưng hết hàng có thể giữ 200 và indexable nếu trang còn hữu ích.
- Sitemap chỉ chứa category, product canonical và landing page public/indexable được duyệt; không chứa private wishlist, share link noindex, search results, sort, empty filter hay URL lỗi.
- Với URL search đã index, cho Google crawl, thêm noindex, xác minh bằng URL Inspection, theo dõi Page Indexing report; chỉ cân nhắc robots block sau khi đã xử lý index và nếu cần giảm crawl.
- Kiểm tra robots.txt bằng URL Inspection và đối chiếu danh sách URL sản phẩm quan trọng với từng pattern Disallow.

## 15. Checklist triển khai

### Wishlist

- [ ] Wishlist private yêu cầu authentication và authorization ở server.
- [ ] Request không có quyền không nhận nội dung wishlist.
- [ ] CDN/cache không lưu nội dung cá nhân dùng chung.
- [ ] Wishlist private không có trong sitemap.
- [ ] Link-only được phân biệt với public/discoverable.
- [ ] Token chia sẻ ngẫu nhiên, có thể thu hồi và không chứa PII.
- [ ] Wishlist link-only noindex mặc định nếu không phục vụ SEO.
- [ ] Wishlist public chỉ index khi có consent và giá trị nội dung.
- [ ] Wishlist bị thu hồi/xóa trả 404 hoặc 410 phù hợp.

### Tìm kiếm nội bộ

- [ ] Search result pages có noindex.
- [ ] Query URLs không nằm trong sitemap.
- [ ] Search không tạo liên kết crawlable vô hạn.
- [ ] Query được chuẩn hóa và giới hạn độ dài.
- [ ] Không đưa dữ liệu nhạy cảm vào URL query.
- [ ] Search không có kết quả vẫn hiển thị trải nghiệm hữu ích và noindex.
- [ ] Nhu cầu tìm kiếm ổn định được chuyển thành landing page có chủ đích khi phù hợp.

### Bộ lọc và URL

- [ ] Tham số rỗng được loại bỏ hoặc redirect về URL chuẩn.
- [ ] Tham số trùng lặp được chuẩn hóa hoặc trả 404 nếu không hợp lệ.
- [ ] Tổ hợp filter không có kết quả trả 404.
- [ ] Category rỗng dùng noindex hoặc 404 theo vòng đời.
- [ ] Product tạm hết hàng không bị xử lý nhầm thành 404.
- [ ] Pagination vượt trang cuối trả 404.
- [ ] Sort-only URL có canonical phù hợp.
- [ ] Thứ tự tham số và encoding nhất quán.
- [ ] Chỉ landing page facet trong allowlist mới được index.

### Robots, canonical và sitemap

- [ ] Noindex không bị robots.txt chặn trước khi Google đọc.
- [ ] Robots.txt chỉ chặn các pattern không cần crawl.
- [ ] Canonical không được dùng như cơ chế bảo mật.
- [ ] Canonical không trỏ các trang khác biệt rõ về một trang chung.
- [ ] Sitemap chỉ chứa URL canonical/indexable.
- [ ] Internal links dẫn crawler đến category/product quan trọng.
- [ ] Không dùng nofollow như giải pháp duy nhất cho crawl trap.

### Đo lường

- [ ] Kiểm tra URL Inspection cho từng nhóm URL.
- [ ] Theo dõi Page Indexing report.
- [ ] Theo dõi Crawl Stats và server logs.
- [ ] Xác minh Googlebot request thay vì tin User-Agent đơn thuần.
- [ ] Kiểm tra 200/301/404/410/5xx và soft 404.
- [ ] Kiểm tra quyền riêng tư bằng anonymous và tài khoản khác.
- [ ] Kiểm tra lại sau khi thay đổi CMS, router, CDN hoặc robots rules.

## 16. Nguồn tham khảo

- **Google Crawling Infrastructure – Managing crawling of faceted navigation URLs:** https://developers.google.com/crawling/docs/faceted-navigation — cách kiểm soát URL filter, crawl traps, URL fragments, canonical, nofollow và HTTP 404 cho tổ hợp không có kết quả.
- **Google Search Central – Robots meta tag and X-Robots-Tag:** https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag — chỉ thị noindex, cách triển khai meta/header và quan hệ với robots.txt.
- **Google Search Central – Block Search indexing with noindex:** https://developers.google.com/search/docs/crawling-indexing/block-indexing — yêu cầu cho phép crawler đọc noindex và cách gỡ trang khỏi Search.
- **Google Search Central – Designing a URL structure for ecommerce sites:** https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites — URL parameters, canonical, category rỗng và cấu trúc URL thương mại điện tử.
- **Google Search Central – Pagination, incremental page loading, and their impact on Search:** https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading — pagination, crawlable links và khuyến nghị tránh index filter/sort URLs.
- **Google Search Central – Canonicalization:** https://developers.google.com/search/docs/crawling-indexing/canonicalization — chọn URL đại diện và xử lý duplicate pages.
- **Google Search Central – Technical requirements:** https://developers.google.com/search/docs/essentials/technical — yêu cầu truy cập, HTTP 200 và nội dung có thể lập chỉ mục.
- **Google Search Central – Troubleshoot crawling errors:** https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors — crawl efficiency, server responses và kiểm tra crawl.
- **Google Search Central – Ecommerce site structure:** https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure — liên kết điều hướng giúp Google khám phá category và product.

Tài liệu Google về faceted navigation được dùng làm căn cứ cho URL filter và trường hợp tổ hợp không có kết quả. Hướng dẫn robots meta và canonical được dùng để phân biệt noindex, robots.txt và hợp nhất URL. Chính sách wishlist riêng tư còn phải tuân thủ yêu cầu bảo mật ứng dụng và quyền riêng tư; chỉ thị SEO không thay thế kiểm soát truy cập.

## Kết luận

Chính sách index cần bắt đầu từ quyền truy cập và giá trị của từng loại URL. Wishlist riêng tư phải được bảo vệ bằng authentication/authorization; wishlist chia sẻ link-only thường noindex; wishlist public chỉ index khi chủ sở hữu chủ động công khai và trang có nội dung hữu ích. Trang tìm kiếm nội bộ phục vụ người mua nhưng thường noindex. Với bộ lọc, hãy chuẩn hóa tham số rỗng, trả 404 cho tổ hợp không có kết quả, giữ trạng thái sản phẩm hết hàng phù hợp và chỉ index các landing page facet được chọn. Dùng canonical để hợp nhất bản trùng, noindex để loại trang công khai khỏi Search và robots.txt để kiểm soát crawl khi cần; không dùng các cơ chế này thay thế bảo mật. Cuối cùng, xác minh response, directive, canonical, sitemap và crawl logs để bảo đảm Google tiếp cận đúng trang có giá trị.
