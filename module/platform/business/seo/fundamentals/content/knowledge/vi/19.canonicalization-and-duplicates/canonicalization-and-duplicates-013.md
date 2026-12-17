# Kiểm tra canonical sai, chuỗi canonical và URL đích không hợp lệ

Canonicalization là quá trình xác định URL đại diện cho một nội dung khi website có nhiều URL trùng lặp hoặc gần tương đương. Thẻ rel="canonical" là một trong những tín hiệu mà website có thể cung cấp để đề xuất URL chuẩn. Khi tín hiệu này sai, trỏ qua nhiều bước hoặc dẫn đến một URL không thể sử dụng, công cụ tìm kiếm có thể bỏ qua khai báo và tự chọn URL khác.

Lỗi canonical thường không nằm ở một dòng HTML riêng lẻ. Nguyên nhân có thể xuất phát từ CMS, quy tắc chuẩn hóa URL, bộ lọc sản phẩm, chuyển hướng, cache CDN, JavaScript, sitemap hoặc cách các nhóm quản trị nội dung tạo trang. Vì vậy, việc kiểm tra cần theo dõi toàn bộ đường đi từ URL nguồn đến URL đích, đối chiếu trạng thái HTTP và các tín hiệu khác mà website gửi.

Bài học này tập trung vào ba nhóm lỗi: canonical sai, chuỗi canonical và URL đích không hợp lệ. Người học sẽ biết cách nhận diện canonical tự tham chiếu sai, canonical trỏ nhầm trang, chuỗi hoặc vòng lặp canonical, đích redirect/404/noindex/robots-blocked, nhiều khai báo xung đột và các trường hợp Google chọn canonical khác. Bài cũng đưa ra quy trình audit, ma trận chẩn đoán và cách sửa theo template để tránh lặp lại lỗi trên toàn website.

## 1. Canonicalization và vai trò của URL chuẩn

Một nội dung có thể truy cập qua nhiều URL khác nhau. Ví dụ:

- https://www.example.com/giay-trail/
- https://www.example.com/giay-trail/?utm_source=newsletter
- https://www.example.com/giay-trail/?sort=price
- http://www.example.com/giay-trail/
- https://example.com/giay-trail/

Các URL trên có thể hiển thị cùng một nội dung hoặc chỉ khác trạng thái trình bày. Canonicalization giúp công cụ tìm kiếm xác định URL đại diện để tập trung tín hiệu và tránh xem nhiều biến thể là các trang độc lập.

### 1.1. Canonical là tín hiệu, không phải lệnh tuyệt đối

Khai báo rel="canonical" cho biết website muốn một URL được xem là phiên bản chuẩn. Google xem đây là một tín hiệu mạnh trong quá trình chọn canonical, nhưng có thể chọn URL khác nếu các tín hiệu không nhất quán hoặc nội dung cho thấy lựa chọn khác phù hợp hơn.

Các tín hiệu khác cũng có vai trò:
- Redirect vĩnh viễn đến URL đích.
- Liên kết nội bộ trỏ đến URL nào.
- URL nào xuất hiện trong sitemap.
- Canonical được khai báo trong HTML hoặc HTTP header.
- Mức độ tương đồng giữa nội dung các URL.
- Khả năng crawl và trạng thái của URL đích.

Không thể buộc Google chọn canonical chỉ bằng cách thêm thẻ. Cần làm cho các tín hiệu nhất quán và bảo đảm URL được chọn thực sự đại diện cho nội dung.

### 1.2. Canonical giải quyết vấn đề nào?

Canonical thường hữu ích khi:
- Cùng một nội dung có nhiều biến thể URL.
- URL có tham số tracking không làm thay đổi nội dung.
- Một sản phẩm có phiên bản URL khác nhau do bộ lọc hoặc sắp xếp.
- Website có bản in hoặc bản hiển thị thay thế.
- Nội dung được cung cấp trên nhiều hostname và cần chỉ định bản đại diện.
- Nhiều URL có nội dung gần tương đương nhưng vẫn cần duy trì để người dùng truy cập.

Canonical không thay thế quyết định biên tập khi hai trang phục vụ ý định khác nhau. Không nên hợp nhất trang chỉ vì chúng có một số đoạn văn giống nhau.

### 1.3. Canonical khác redirect, noindex và robots.txt

| Cơ chế | Mục đích | Bot có thể truy cập URL nguồn không? |
|---|---|---|
| rel="canonical" | Đề xuất URL đại diện cho nội dung trùng hoặc tương đương | Có, nếu không bị chặn |
| Redirect 301/308 | Chuyển người dùng và bot từ URL cũ sang URL mới | Có thể nhận phản hồi redirect rồi theo URL đích |
| noindex | Yêu cầu loại URL khỏi chỉ mục | Cần crawl để đọc chỉ thị |
| robots.txt Disallow | Ngăn bot crawl đường dẫn | Không thể đọc nội dung hoặc chỉ thị trong trang |
| 404/410 | Thông báo tài nguyên không còn | Bot cần truy cập để nhận mã phản hồi |

Chọn cơ chế theo mục tiêu. Nếu URL cũ không còn cần tồn tại và có trang thay thế tương đương, redirect thường rõ ràng hơn canonical. Nếu cần giữ URL để người dùng truy cập nhưng muốn gom tín hiệu về bản đại diện, canonical có thể phù hợp.

## 2. Cấu trúc canonical hợp lệ

Với trang HTML, canonical thường được khai báo trong phần head:

~~~html
<head>
  <title>Giày chạy trail</title>
  <link rel="canonical" href="https://www.example.com/giay-trail/">
</head>
~~~

URL canonical nên là URL tuyệt đối, truy cập được và đại diện chính xác cho nội dung.

### 2.1. Dùng URL tuyệt đối

Nên dùng:

~~~html
<link rel="canonical" href="https://www.example.com/giay-trail/">
~~~

Tránh cấu hình phụ thuộc vào base URL hoặc môi trường:

~~~html
<link rel="canonical" href="/giay-trail/">
~~~

URL tương đối có thể được trình duyệt giải quyết theo địa chỉ trang, nhưng URL tuyệt đối giúp giảm mơ hồ giữa hostname, protocol và môi trường triển khai. Đây là quy tắc vận hành an toàn, đặc biệt với website có nhiều domain hoặc subdomain.

### 2.2. Canonical tự tham chiếu

Trang chuẩn thường nên có canonical trỏ đến chính URL chuẩn của nó.

Ví dụ trang danh mục:

~~~html
<link rel="canonical" href="https://www.example.com/giay-trail/">
~~~

Nếu URL hiện tại là phiên bản chuẩn, canonical tự tham chiếu làm rõ lựa chọn của website và hỗ trợ tránh biến thể URL bị xem là bản chính.

Tuy nhiên, canonical tự tham chiếu không sửa được các vấn đề khác như redirect, nội dung trùng hoặc URL sai cấu trúc. Cần kiểm tra toàn bộ tín hiệu.

### 2.3. Chỉ có một khai báo canonical nhất quán

Một trang không nên có nhiều thẻ canonical trỏ đến các URL khác nhau. Nếu có nhiều khai báo, công cụ tìm kiếm có thể bỏ qua hoặc không hiểu được lựa chọn của website.

Ví dụ lỗi:

~~~html
<head>
  <link rel="canonical" href="https://www.example.com/giay-trail/">
  <link rel="canonical" href="https://www.example.com/giay-chay-bo/">
</head>
~~~

Hãy xác định một URL chuẩn duy nhất. Kiểm tra cả HTML nguồn, HTML được render bởi JavaScript, HTTP header và các plugin SEO vì canonical có thể được thêm từ nhiều lớp.

### 2.4. Canonical nên nằm trong head của HTML

Đặt canonical trong phần head và bảo đảm HTML hợp lệ. Không để thẻ canonical bị đẩy vào body do template sai hoặc trình duyệt sửa cấu trúc HTML lỗi.

Kiểm tra cả:
- HTML trả về ban đầu.
- DOM sau khi JavaScript chạy.
- Nội dung được cache tại CDN.
- HTML ở các thiết bị hoặc user-agent khác nhau.

Nếu JavaScript thay đổi canonical, phải bảo đảm giá trị cuối cùng đúng và không xung đột với HTML ban đầu. Cách đơn giản, ổn định nhất là xuất canonical chính xác ngay từ server.

### 2.5. Canonical qua HTTP header

Với tài nguyên không phải HTML, chẳng hạn PDF, có thể khai báo canonical qua HTTP Link header.

Ví dụ:

~~~http
Link: <https://www.example.com/tai-lieu/huong-dan.pdf>; rel="canonical"
~~~

Nếu dùng HTTP header, cần kiểm tra phản hồi thực tế từ server/CDN. Tránh khai báo một URL trong header và một URL khác trong HTML. Với cùng một tài nguyên, các cách khai báo phải thống nhất.

### 2.6. Canonical không dùng fragment để phân biệt nội dung

Fragment như #mau-den thường chỉ điều hướng đến một phần trong tài liệu và không tạo một trang độc lập. Không nên dùng fragment để cố tạo nhiều canonical cho cùng một nội dung.

Nếu màu sắc hoặc biến thể thực sự có trang riêng, cần thiết kế URL và nội dung phù hợp thay vì dựa vào fragment.

## 3. Nhận diện canonical sai

Canonical sai là trường hợp website khai báo URL chuẩn không đại diện cho nội dung, không hợp lệ về kỹ thuật hoặc mâu thuẫn với cấu trúc website.

### 3.1. Canonical trỏ đến trang không liên quan

Ví dụ:
- Trang sản phẩm giày trail canonical về trang chủ.
- Bài hướng dẫn chọn size canonical về danh mục sản phẩm.
- Trang chính sách đổi trả canonical về trang liên hệ.

Các trang này không phải bản tương đương của nhau. Canonical sai có thể khiến URL nguồn bị loại khỏi chỉ mục hoặc Google bỏ qua tín hiệu.

Cách xử lý:
1. Xác định nội dung và ý định thực tế của URL nguồn.
2. Chọn URL đại diện nếu có bản trùng thực sự.
3. Nếu URL nguồn độc lập, đặt canonical tự tham chiếu.
4. Nếu URL nguồn không còn cần thiết, dùng redirect hoặc 404/410 theo vòng đời.
5. Cập nhật sitemap và internal links.

### 3.2. Canonical mọi trang về trang chủ

Đây là lỗi phổ biến khi CMS có fallback canonical mặc định. Ví dụ tất cả URL không có trường canonical riêng đều trỏ về homepage.

Hệ quả:
- Trang sản phẩm hoặc bài viết có thể bị gộp sai.
- Google chọn canonical khác với ý định.
- Báo cáo index có thể cho thấy nhiều URL là duplicate.
- Trang quan trọng mất khả năng xuất hiện độc lập.

Không dùng homepage làm canonical mặc định cho mọi URL. Mỗi trang độc lập nên có canonical phù hợp với chính nó; chỉ dùng canonical sang trang khác khi hai URL thực sự tương đương.

### 3.3. Canonical trỏ sang URL có tham số không chuẩn

Ví dụ URL nguồn:

~~~text
https://www.example.com/giay-trail/?sort=price
~~~

Nhưng canonical lại trỏ đến:

~~~text
https://www.example.com/giay-trail/?sort=latest
~~~

Nếu các URL chỉ khác thứ tự sắp xếp và cùng một tập sản phẩm, canonical về URL danh mục chuẩn thường hợp lý hơn. Không chọn một biến thể sort bất kỳ làm canonical vì nó có thể không ổn định và không đại diện cho nội dung chuẩn.

### 3.4. Canonical sai protocol hoặc hostname

Ví dụ website chuẩn dùng HTTPS và www, nhưng canonical tạo ra HTTP hoặc hostname không chuẩn:

~~~html
<link rel="canonical" href="http://example.com/giay-trail/">
~~~

Trong khi URL chuẩn dự kiến là:

~~~text
https://www.example.com/giay-trail/
~~~

Điều này tạo tín hiệu mâu thuẫn với redirect và liên kết nội bộ. Hãy chuẩn hóa:
- HTTP sang HTTPS.
- www hoặc non-www theo một quy ước.
- Hostname chính xác.
- Cổng mặc định.
- Slash cuối.
- Chữ hoa/chữ thường theo quy tắc URL của ứng dụng.

### 3.5. Canonical trỏ sang URL sai do lỗi ghép slug

Một template có thể ghép canonical từ category slug hoặc biến thể trước đó, tạo URL không tồn tại.

Ví dụ:
- Trang sản phẩm A lại canonical sang sản phẩm B.
- URL tiếng Việt lấy nhầm slug của bản tiếng Anh.
- URL phân trang lấy canonical của trang đầu.
- URL sản phẩm có màu lấy canonical sang một sản phẩm khác.

Hãy kiểm tra dữ liệu canonical theo entity ID, không chỉ dựa vào chuỗi slug hoặc biến số dùng chung.

### 3.6. Canonical trỏ đến URL chưa xuất bản

Một trang có thể canonical đến:
- Bản preview.
- URL staging.
- Trang draft.
- URL cần đăng nhập.
- URL chỉ hoạt động trong môi trường nội bộ.

Đích canonical phải là tài nguyên công khai và có thể truy cập bằng bot. Không dùng URL preview hoặc staging trong canonical production.

### 3.7. Canonical tự tham chiếu sai URL hiện tại

Canonical tự tham chiếu không đơn giản là lấy URL trình duyệt hiện tại rồi ghi lại. Nếu URL hiện tại chứa tham số tracking, session hoặc hostname không chuẩn, việc tự tham chiếu sẽ củng cố biến thể không mong muốn.

Ví dụ:

~~~text
https://www.example.com/giay-trail/?utm_campaign=sale
~~~

Nếu trang này canonical tự tham chiếu có chứa UTM, canonical không giúp hợp nhất về URL sạch. Hãy tạo canonical theo URL chuẩn đã chuẩn hóa, bỏ tham số không làm thay đổi nội dung.

### 3.8. Canonical trỏ đến URL có nội dung khác

Hai trang có thể giống một phần nhưng khác mục đích:
- Trang giày chạy trail và trang giày chạy đường nhựa.
- Trang model sản phẩm và trang phụ kiện thay thế.
- Trang hướng dẫn cài đặt và trang hướng dẫn khắc phục lỗi.
- Trang tiếng Việt và trang tiếng Anh.
- Trang sản phẩm mới và trang sản phẩm cũ có thông số khác.

Không dùng canonical chỉ vì nội dung dùng chung mô tả thương hiệu, thông số chung hoặc template. Cần so sánh nội dung chính, ý định và nhiệm vụ người dùng.

## 4. Canonical chain là gì?

Canonical chain (chuỗi canonical) xảy ra khi URL A khai báo canonical đến URL B, nhưng URL B lại khai báo canonical đến URL C.

Ví dụ:

    URL A  ──canonical──>  URL B
                               |
                               └──canonical──> URL C

URL A không trỏ trực tiếp đến URL chuẩn cuối cùng. Google có thể xử lý chuỗi, nhưng website nên loại bỏ các bước trung gian để tín hiệu rõ và dễ bảo trì.

### 4.1. Ví dụ canonical chain

URL A:

~~~html
<link rel="canonical" href="https://www.example.com/giay-chay/">
~~~

URL B:

~~~html
<link rel="canonical" href="https://www.example.com/giay-trail/">
~~~

URL C là trang cuối cùng:

~~~html
<link rel="canonical" href="https://www.example.com/giay-trail/">
~~~

Nếu URL A và B thực sự là bản tương đương của URL C, nên cập nhật canonical của A và B trỏ trực tiếp đến C. Nếu A có nội dung độc lập, không nên đưa A vào chuỗi mà cần canonical tự tham chiếu.

### 4.2. Vì sao nên loại bỏ chuỗi canonical?

Chuỗi canonical có thể:
- Làm tín hiệu chuẩn hóa khó theo dõi.
- Tăng khả năng lỗi khi một URL trung gian thay đổi.
- Khiến crawler phải thực hiện nhiều bước để xác định URL cuối.
- Tạo mâu thuẫn nếu một URL trung gian bị noindex, redirect hoặc xóa.
- Làm khó kiểm tra sitemap và internal links.
- Khiến Google bỏ qua tín hiệu nếu đích cuối không phù hợp.

Mục tiêu là canonical trực tiếp đến URL cuối cùng, truy cập được và có nội dung tương đương.

### 4.3. Phân biệt canonical chain với redirect chain

Canonical chain là chuỗi khai báo trong nội dung hoặc header:

    A --canonical--> B --canonical--> C

Redirect chain là chuỗi phản hồi HTTP:

    A --301--> B --301--> C

Hai loại có thể cùng xuất hiện. Ví dụ A canonical đến B, nhưng B redirect đến C. Khi đó cần sửa cả canonical lẫn redirect để các tín hiệu đi thẳng đến C.

### 4.4. Không nhầm canonical chain với cấu trúc liên kết nội bộ

Một trang liên kết nội bộ đến trang khác không tạo canonical chain. Canonical chain chỉ tồn tại khi khai báo canonical của URL đích tiếp tục trỏ đến URL khác.

Ví dụ:
- Trang danh mục liên kết đến sản phẩm.
- Sản phẩm có canonical tự tham chiếu.

Đây là cấu trúc liên kết bình thường, không phải chuỗi canonical.

## 5. Canonical loop và vòng lặp tín hiệu

Canonical loop xảy ra khi các URL trỏ canonical qua lại hoặc tạo vòng lặp nhiều bước.

Ví dụ:

    A --canonical--> B
    B --canonical--> A

Hoặc:

    A --> B --> C --> A

Đây là cấu hình không xác định được URL đại diện rõ ràng. Google có thể bỏ qua các khai báo và tự chọn canonical.

### 5.1. Nguyên nhân thường gặp

- CMS lưu nhầm canonical ID.
- Hai trang được cấu hình canonical thủ công về nhau.
- Plugin SEO và template cùng tạo thẻ.
- Quy tắc canonical giữa các ngôn ngữ bị đảo.
- Hệ thống đồng bộ slug không cập nhật URL đích.
- Cache giữ phiên bản canonical cũ.
- Một trang bị redirect nhưng canonical của trang đích quay lại URL nguồn.

### 5.2. Cách phát hiện loop

Cần xây đồ thị có hướng:
- Mỗi URL là một node.
- Mỗi khai báo canonical là một cạnh.
- Theo dõi đường đi từ URL nguồn.
- Nếu quay lại URL đã xuất hiện trước đó, có vòng lặp.
- Nếu một URL trỏ đến nhiều URL canonical khác nhau, đánh dấu xung đột.

Công cụ crawl có thể phát hiện một phần vấn đề, nhưng cần kiểm tra URL đích và nội dung thực tế.

### 5.3. Cách sửa loop

1. Xác định URL nào thực sự là bản đại diện.
2. Chọn một URL cuối cùng.
3. Đặt canonical của URL chuẩn tự tham chiếu.
4. Đặt canonical của các bản trùng trỏ trực tiếp đến URL chuẩn.
5. Xóa khai báo dư thừa.
6. Kiểm tra redirect và internal links.
7. Xóa cache hoặc tái tạo template nếu cần.
8. Crawl lại toàn bộ nhóm URL bị ảnh hưởng.

Không chỉ sửa một cạnh mà bỏ qua nguồn tạo lỗi. Nếu lỗi nằm trong template hoặc plugin, các URL mới có thể tiếp tục phát sinh loop.

## 6. URL đích không hợp lệ

URL canonical đích cần đáp ứng điều kiện kỹ thuật và nội dung. Một canonical trỏ đến URL không thể sử dụng không giúp hợp nhất đúng.

### 6.1. Đích trả 404 hoặc 410

Ví dụ URL nguồn canonical đến một sản phẩm đã bị xóa:

~~~html
<link rel="canonical" href="https://www.example.com/san-pham/giay-cu/">
~~~

Nhưng URL đích trả 404.

Đây là canonical không hợp lệ cho mục tiêu hợp nhất. Hãy:
- Chọn sản phẩm thay thế tương đương nếu thực sự có.
- Dùng redirect khi có trang thay thế phù hợp.
- Nếu không có, giữ URL nguồn hoặc xử lý vòng đời bằng 404/410 tùy trường hợp.
- Không canonical về trang chủ chỉ để tránh lỗi.

### 6.2. Đích trả 5xx hoặc timeout

URL canonical đích có thể tạm thời không truy cập được do máy chủ, CDN hoặc ứng dụng. Khi đó bot không thể xác minh nội dung đích.

Kiểm tra:
- HTTP 500, 502, 503 hoặc 504.
- Timeout.
- DNS.
- TLS certificate.
- CDN cache.
- Authentication hoặc firewall.
- Khác biệt theo vùng hoặc user-agent.

Nếu lỗi tạm thời, khắc phục hạ tầng và kiểm tra lại. Nếu đích đã bị loại bỏ vĩnh viễn, chọn URL chuẩn khác hoặc cập nhật canonical.

### 6.3. Đích trả redirect

Canonical đích trả 301/308 hoặc 302/307 không phải đường đi lý tưởng. Bot có thể theo redirect, nhưng canonical nên trỏ trực tiếp đến URL cuối cùng.

Ví dụ:

    Source --canonical--> B
    B --301--> C

Hãy đổi canonical của Source sang C và cập nhật các liên kết nội bộ, sitemap để trỏ trực tiếp đến C. Kiểm tra xem redirect có đúng loại và có điểm cuối hợp lệ không.

### 6.4. Đích bị noindex

Nếu URL A canonical đến URL B nhưng B có noindex, tín hiệu không nhất quán:
- Canonical đề nghị hợp nhất nội dung về B.
- Noindex yêu cầu loại B khỏi chỉ mục.

Không nên canonical đến một trang noindex khi mục tiêu là chọn một bản đại diện để index. Nếu B là URL chuẩn, bỏ noindex và giữ B indexable. Nếu B cần noindex, chọn một URL khác có thể index hoặc xử lý A theo mục tiêu riêng.

### 6.5. Đích bị chặn bởi robots.txt

Nếu robots.txt chặn URL đích, Google không thể crawl để đọc canonical, noindex hoặc nội dung của đích. Điều này khiến website không thể cung cấp đầy đủ bằng chứng rằng URL đích là bản đại diện phù hợp.

Nếu muốn Google chọn đích canonical, cần cho phép crawl URL đích và bảo đảm các tín hiệu khác nhất quán. Không dùng robots.txt để vừa chặn URL vừa kỳ vọng Google đọc canonical bên trong URL đó.

### 6.6. Đích là soft 404

Soft 404 xảy ra khi URL trả mã 200 nhưng nội dung cho biết trang không tồn tại hoặc gần như rỗng.

Ví dụ:
- Trang sản phẩm đã xóa nhưng vẫn trả 200 với thông báo “không tìm thấy”.
- Trang danh mục không còn sản phẩm và không có nội dung thay thế.
- Trang placeholder chỉ có tiêu đề và thông báo lỗi.

Canonical đến soft 404 không tạo được một đích đại diện hữu ích. Hãy sửa nội dung, trả mã 404/410 hoặc chọn trang thay thế thực sự tương đương.

### 6.7. Đích yêu cầu đăng nhập hoặc bị giới hạn quyền

Canonical đến URL nội bộ, preview hoặc trang cần đăng nhập khiến bot không thể xác minh nội dung. Dùng URL công khai có thể truy cập, hoặc thiết kế lại quy tắc canonical.

Trang riêng tư phải được bảo vệ bằng xác thực. Noindex hoặc canonical không phải biện pháp bảo mật.

### 6.8. Đích sai hostname hoặc nằm ngoài phạm vi dự kiến

Canonical có thể trỏ sang domain khác trong trường hợp nội dung được syndicate hoặc hợp nhất giữa các domain. Tuy nhiên, nếu việc trỏ sang domain khác là do lỗi cấu hình, cần sửa.

Kiểm tra:
- Hostname có đúng môi trường production không?
- URL có thuộc domain được phê duyệt không?
- Đích có cùng nội dung không?
- Domain đích có thể truy cập công khai không?
- Canonical cross-domain có phải quyết định có chủ đích không?

### 6.9. Đích có URL sai cú pháp hoặc không chuẩn hóa

Một canonical có thể tạo ra:
- URL thiếu protocol hoặc hostname.
- Hostname sai chính tả.
- Ký tự không được encode đúng.
- Dấu slash hoặc tham số sai.
- Cổng hoặc protocol không hợp lệ.
- URL chứa session hoặc preview token.
- URL trỏ đến môi trường staging.

Cần parse URL, chuẩn hóa và kiểm tra phản hồi thực tế. Không chỉ kiểm tra chuỗi canonical có bắt đầu bằng HTTPS.

## 7. Các trạng thái URL đích cần kiểm tra

Một URL canonical đích nên được kiểm tra theo cả mã phản hồi và khả năng index.

| Trạng thái đích | Đánh giá | Hành động |
|---|---|---|
| 200, crawlable, indexable, nội dung tương đương | Tốt | Có thể dùng làm canonical |
| 200 nhưng noindex | Tín hiệu mâu thuẫn | Chọn đích khác hoặc gỡ noindex nếu đích cần index |
| 200 nhưng soft 404 | Không phải bản đại diện hữu ích | Sửa nội dung hoặc trả mã lỗi phù hợp |
| 301/308 | Có bước trung gian | Canonical trực tiếp đến URL cuối |
| 302/307 | Có chuyển hướng tạm thời | Kiểm tra mục tiêu và chọn URL ổn định |
| 404/410 | Đích không tồn tại | Chọn URL tương đương hoặc xử lý nguồn |
| 5xx/timeout | Không thể xác minh ổn định | Sửa máy chủ hoặc chọn đích hợp lệ |
| Bị robots.txt chặn | Bot không đọc được nội dung/tín hiệu | Mở crawl nếu muốn dùng làm canonical |
| Yêu cầu đăng nhập | Không truy cập công khai | Dùng URL công khai hoặc sửa cấu hình |
| Canonical sang URL thứ ba | Có canonical chain | Trỏ trực tiếp đến URL cuối |
| Canonical quay lại nguồn | Có loop | Chọn một URL chuẩn duy nhất |
| Nội dung khác ý định | Sai mục tiêu hợp nhất | Canonical tự tham chiếu hoặc chọn URL tương đương khác |

Một đích 200 không tự động hợp lệ. Phải kiểm tra nội dung, canonical tự khai báo, chỉ thị index và khả năng truy cập.

## 8. Nhiều tín hiệu canonical mâu thuẫn

Google sử dụng nhiều tín hiệu để chọn canonical. Nếu các tín hiệu chỉ về những URL khác nhau, kết quả có thể không như mong muốn.

### 8.1. Canonical và redirect không thống nhất

Ví dụ:
- URL A redirect đến B.
- Canonical của một trang khác lại trỏ đến A.
- Sitemap chứa A.
- Internal links trỏ đến B.

Hãy chọn URL cuối cùng và cập nhật mọi tín hiệu đến cùng một đích. Nếu A đã redirect vĩnh viễn sang B, không nên tiếp tục phát sinh canonical đến A.

### 8.2. Canonical và sitemap không thống nhất

Ví dụ:
- Trang A canonical đến B.
- Sitemap vẫn liệt kê A.
- B không có trong sitemap.

Nếu B là URL chuẩn, sitemap nên liệt kê B. A nên được loại khỏi sitemap nếu chỉ là bản trùng. Kiểm tra cả sitemap index và các sitemap con.

### 8.3. Canonical và internal links không thống nhất

Ví dụ:
- Trang sản phẩm có canonical đến URL sạch.
- Menu, breadcrumb và module liên quan lại liên kết đến URL có tham số.
- Crawler phát hiện phần lớn đường đi đến biến thể.

Cần cập nhật internal links để trỏ trực tiếp đến URL canonical. Điều này giúp người dùng và bot khám phá cùng một phiên bản.

### 8.4. Canonical và hreflang không thống nhất

Với website đa ngôn ngữ, mỗi bản dịch thường nên có canonical phù hợp với chính phiên bản đó, trong khi hreflang kết nối các phiên bản tương đương.

Ví dụ:
- Trang tiếng Việt canonical về trang tiếng Anh.
- Trang tiếng Anh canonical tự tham chiếu.
- Hreflang lại khai báo cả hai là bản tương đương.

Cấu hình này có thể làm Google khó giữ cả hai phiên bản trong chỉ mục. Hãy để canonical của mỗi phiên bản trỏ đến chính URL ngôn ngữ đó nếu mỗi bản có nội dung riêng phù hợp thị trường; hreflang thể hiện quan hệ thay thế ngôn ngữ.

### 8.5. Canonical trong HTML và HTTP header xung đột

Một trang HTML có thể có canonical trong head và Link header ở HTTP response. Nếu hai giá trị khác nhau, hệ thống nhận tín hiệu không nhất quán.

Kiểm tra:
- Template HTML.
- Plugin SEO.
- Reverse proxy.
- CDN.
- Middleware HTTP.
- Quy tắc dành riêng cho PDF hoặc tài nguyên khác.

Chọn một nguồn khai báo hoặc bảo đảm tất cả cách khai báo thống nhất.

### 8.6. Nhiều plugin cùng tạo canonical

Website CMS có thể dùng plugin SEO, plugin thương mại điện tử và custom theme. Mỗi thành phần có thể tạo canonical riêng.

Hãy:
1. Xác định nơi tạo từng thẻ.
2. Chọn một thành phần chịu trách nhiệm.
3. Tắt hoặc điều chỉnh khai báo dư.
4. Kiểm tra HTML sau khi render.
5. Kiểm tra header nếu có.
6. Crawl lại để bảo đảm mỗi URL chỉ có tín hiệu rõ.

## 9. Canonical và các nhóm URL thường gặp

### 9.1. Tham số tracking

URL có UTM hoặc mã chiến dịch thường không thay đổi nội dung. Canonical nên trỏ đến URL sạch nếu website muốn hợp nhất các biến thể.

Ví dụ:

~~~html
<link rel="canonical" href="https://www.example.com/bai-viet/">
~~~

Không đưa tham số tracking vào canonical tự tham chiếu. Cần bảo đảm analytics vẫn xử lý được nguồn truy cập.

### 9.2. Tham số sắp xếp

Các URL sort thường thay đổi thứ tự sản phẩm chứ không tạo nội dung tìm kiếm độc lập. Có thể canonical về URL danh mục chuẩn nếu nội dung tương đương.

Không canonical về một URL sort khác. Cũng không nên để sitemap và internal links ưu tiên các biến thể sort.

### 9.3. Bộ lọc sản phẩm

Không phải mọi URL lọc đều cần canonical về danh mục cha. Cần phân biệt:
- Landing page lọc có nhu cầu tìm kiếm riêng.
- Tổ hợp lọc chỉ phục vụ tương tác.
- Trang lọc có tập sản phẩm thay đổi liên tục.
- Trang lọc không có kết quả.
- Trang lọc có nội dung riêng và URL ổn định.

Nếu một landing page lọc có giá trị độc lập, nó có thể cần canonical tự tham chiếu. Nếu chỉ là biến thể tương đương, canonical về danh mục hoặc URL chuẩn phù hợp.

### 9.4. Phân trang

Không tự động canonical mọi trang phân trang về trang đầu nếu mỗi trang có danh sách nội dung khác nhau.

Ví dụ:
- /blog/page/2/ chứa các bài khác với /blog/.
- /category/?page=2 chứa sản phẩm khác với trang 1.

Hãy để mỗi trang có URL ổn định và canonical phù hợp nếu nội dung của nó có giá trị độc lập trong việc khám phá. Google không sử dụng rel="next" và rel="prev" như tín hiệu lập chỉ mục, nên liên kết phân trang crawlable và cấu trúc trang rõ ràng vẫn quan trọng.

### 9.5. Biến thể sản phẩm

Nếu màu hoặc size là lựa chọn trong cùng một trang sản phẩm và không có nội dung độc lập, canonical về trang sản phẩm chuẩn có thể phù hợp.

Nếu biến thể có nhu cầu riêng, thông tin khác biệt, tồn kho và URL ổn định, cần đánh giá liệu nó là tài nguyên độc lập. Không canonical về trang cha một cách máy móc.

### 9.6. Bản in hoặc bản tải xuống

Bản in của bài viết có thể trùng nội dung với bản HTML. Nếu không cần index riêng, canonical về bản HTML hoặc dùng cơ chế phù hợp khác. PDF có thể dùng HTTP Link header canonical nếu nội dung tương đương và cần hợp nhất.

### 9.7. Phiên bản đa ngôn ngữ

Không canonical tất cả bản dịch về một ngôn ngữ. Mỗi bản dịch có nội dung dành cho người dùng khác nhau và thường cần canonical tự tham chiếu; hreflang kết nối các phiên bản tương đương.

### 9.8. Cross-domain canonical

Có thể dùng canonical cross-domain khi cùng nội dung được xuất bản trên nhiều domain và website muốn xác định bản gốc hoặc bản đại diện.

Chỉ dùng khi:
- Nội dung thực sự tương đương.
- Chủ sở hữu hoặc bên liên quan đồng ý.
- URL đích công khai và indexable.
- Không có redirect hoặc noindex mâu thuẫn.
- Việc hợp nhất phù hợp mục tiêu nội dung.

Không dùng canonical cross-domain để chuyển mọi tín hiệu từ một website sang website khác nếu nội dung khác nhau.

## 10. Canonical và JavaScript

Website JavaScript có thể tạo hoặc thay đổi canonical sau khi render. Điều này làm tăng rủi ro khác biệt giữa HTML ban đầu và DOM cuối cùng.

### 10.1. Canonical trong HTML ban đầu và sau render

Kiểm tra:
- View source hoặc HTML response ban đầu.
- DOM sau khi JavaScript chạy.
- Canonical cuối cùng mà trình duyệt hiển thị.
- Các request đến API tạo dữ liệu URL.
- Canonical có thay đổi theo cookie hoặc user-agent không.

Nếu HTML ban đầu trỏ A nhưng JavaScript đổi sang B, đây là tín hiệu không nhất quán. Hãy xác định URL chuẩn từ server và render thống nhất.

### 10.2. Không tạo canonical phụ thuộc người dùng

Canonical không nên thay đổi theo:
- Cookie cá nhân.
- Giỏ hàng.
- Trạng thái đăng nhập.
- Vị trí tạm thời.
- Mã tracking.
- Thứ tự hiển thị do người dùng chọn.

Nếu nội dung URL thực sự thay đổi theo thị trường hoặc ngôn ngữ, hãy dùng URL ổn định và chính sách canonical/hreflang rõ ràng.

### 10.3. Kiểm tra canonical sau hydration

Với SPA hoặc ứng dụng SSR/CSR kết hợp:
- Kiểm tra response HTML.
- Kiểm tra DOM sau hydration.
- Kiểm tra route transition.
- Kiểm tra canonical khi điều hướng nội bộ.
- Kiểm tra khi reload trực tiếp URL sâu.
- Kiểm tra cache giữa các route.

Không để canonical của trang trước còn sót lại khi chuyển sang route mới.

## 11. Quy trình audit canonical

Một audit hiệu quả cần kết hợp crawl toàn site, phân tích pattern URL, kiểm tra nguồn HTML và xác minh trạng thái đích.

### Bước 1: Xác định phạm vi

Liệt kê:
- Hostname và subdomain.
- Protocol chuẩn.
- Loại template.
- URL tham số.
- Sitemap.
- Các hệ thống tạo canonical.
- Các nhóm URL có nhiều biến thể.

### Bước 2: Crawl website

Dùng crawler SEO để thu thập:
- URL nguồn.
- Canonical khai báo.
- Canonical được phát hiện sau render nếu công cụ hỗ trợ.
- Mã trạng thái nguồn.
- URL đích.
- Mã trạng thái đích.
- Số lần chuyển hướng.
- Meta robots.
- X-Robots-Tag.
- robots.txt status.
- Canonical chain và loop.
- Số lượng canonical trên một trang.

Cấu hình crawler gần với khả năng truy cập của bot tìm kiếm và lưu riêng dữ liệu HTML ban đầu với dữ liệu render khi cần.

### Bước 3: Chuẩn hóa và nhóm URL

Phân nhóm theo:
- Template.
- Hostname.
- Protocol.
- Tham số.
- Slash.
- Ngôn ngữ.
- Trạng thái sản phẩm.
- Canonical target.
- Mã phản hồi.

Tìm những URL có cùng canonical, URL có canonical đến nhiều đích hoặc URL đích được nhiều nguồn trỏ đến nhưng có trạng thái lỗi.

### Bước 4: Kiểm tra canonical target

Với mỗi URL đích:
- Trả mã 200 hay không?
- Có bị redirect không?
- Có noindex không?
- Có bị robots chặn không?
- Có yêu cầu đăng nhập không?
- Có canonical tự tham chiếu không?
- Nội dung có tương đương URL nguồn không?
- Có nằm trong sitemap và internal links như URL chuẩn không?

### Bước 5: Phân tích chain và loop

Xây đồ thị canonical:
- Node là URL.
- Cạnh là canonical target.
- Đi theo cạnh đến khi gặp URL tự tham chiếu hoặc URL không có canonical.
- Ghi nhận số bước.
- Đánh dấu vòng lặp.
- Đánh dấu đích redirect, lỗi hoặc không indexable.

Mục tiêu là mọi URL trùng lặp có đường đi trực tiếp đến URL chuẩn hợp lệ, không qua chuỗi trung gian.

### Bước 6: Đối chiếu Search Console

Dùng URL Inspection để so sánh:
- User-declared canonical.
- Google-selected canonical.
- Trạng thái index.
- Lần crawl gần nhất nếu có.
- Khả năng crawl và index.
- Kết quả live test.

Page Indexing report có thể cung cấp nhóm lỗi và mẫu URL. Đây không phải dữ liệu đầy đủ của mọi URL, vì vậy cần kết hợp crawler và log.

### Bước 7: Xác định nguyên nhân gốc

Nhóm lỗi theo nguồn:
- CMS hoặc plugin.
- Template.
- Quy tắc URL.
- Dữ liệu slug/entity.
- Redirect.
- Cache/CDN.
- JavaScript.
- Sitemap.
- Liên kết nội bộ.
- Hreflang.
- Quy trình biên tập.

Không chỉ sửa canonical trên một URL mẫu nếu lỗi được tạo từ template dùng chung.

### Bước 8: Lập kế hoạch sửa

Mỗi lỗi cần có:
- URL hoặc pattern.
- URL chuẩn mong muốn.
- Bằng chứng về nội dung tương đương.
- Nguyên nhân.
- Thành phần chịu trách nhiệm.
- Thay đổi cần triển khai.
- URL mẫu kiểm thử.
- Cách rollback.
- Người xác nhận.

### Bước 9: Triển khai và crawl lại

Sau khi sửa:
- Crawl lại các URL nguồn và đích.
- Kiểm tra canonical trực tiếp.
- Kiểm tra status code.
- Kiểm tra noindex và robots.
- Kiểm tra sitemap.
- Kiểm tra internal links.
- Kiểm tra redirect.
- So sánh với baseline.

### Bước 10: Theo dõi Google chọn canonical

Sau khi Google crawl lại, dùng URL Inspection và Page Indexing để theo dõi. Google có thể cần thời gian xử lý lại tín hiệu; yêu cầu index không bảo đảm thay đổi được phản ánh ngay.

## 12. Ma trận chẩn đoán lỗi canonical

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra | Hành động |
|---|---|---|---|
| Nhiều trang canonical về homepage | Fallback trong CMS | Crawl theo template, kiểm tra HTML | Tạo canonical theo từng URL |
| Canonical target trả 404 | Slug cũ hoặc dữ liệu đích sai | HTTP status và URL Inspection | Chọn đích hợp lệ hoặc xử lý vòng đời |
| Canonical target trả 301 | URL đích chưa phải URL cuối | Theo redirect | Canonical trực tiếp đến URL cuối |
| A canonical B, B canonical C | Canonical chain | Crawl graph | Đổi A và B trỏ trực tiếp C nếu tương đương |
| A canonical B, B canonical A | Canonical loop | Đồ thị canonical | Chọn một URL chuẩn duy nhất |
| Canonical target noindex | Tín hiệu index mâu thuẫn | Meta robots/header | Bỏ noindex hoặc chọn đích khác |
| Canonical target bị robots block | Bot không đọc được nội dung đích | robots.txt và URL Inspection | Cho phép crawl nếu muốn dùng làm canonical |
| Nhiều canonical trên một trang | Plugin và template cùng tạo | HTML source/render | Chỉ giữ một khai báo thống nhất |
| HTML và HTTP header khác canonical | Cấu hình nhiều tầng | Response header và HTML | Đồng bộ nguồn khai báo |
| Canonical đổi sau JavaScript | SSR/CSR không nhất quán | So sánh HTML và DOM | Render canonical ổn định |
| Google chọn canonical khác | Tín hiệu khác mạnh hơn hoặc nội dung khác | URL Inspection, links, sitemap, redirects | Đồng bộ tín hiệu và nội dung |
| Canonical sang trang khác ý định | Mapping sai hoặc fallback | Đọc nội dung nguồn/đích | Self canonical hoặc chọn đích tương đương |
| URL đích soft 404 | Trang đích rỗng hoặc hết hạn | HTTP 200 và nội dung | Sửa nội dung hoặc trả 404/410 |
| Canonical chứa UTM/session | Tự tham chiếu URL biến thể | Pattern URL | Chuẩn hóa URL sạch |
| Canonical cross-domain ngoài ý muốn | Cấu hình hostname sai | Host và owner mapping | Sửa domain đích |
| Canonical ngôn ngữ trỏ bản dịch khác | Rule canonical/hreflang sai | Kiểm tra từng locale | Self canonical theo từng phiên bản |

## 13. Sửa canonical theo từng nguồn lỗi

### 13.1. Lỗi trong CMS

Nếu CMS lưu canonical thủ công:
- Kiểm tra trường canonical có dữ liệu sai hoặc cũ không.
- Xác định quyền chỉnh sửa và workflow phê duyệt.
- Chuẩn hóa trường dữ liệu.
- Thêm validation URL và hostname.
- Cảnh báo nếu canonical trỏ đến URL noindex hoặc redirect.
- Tự động tạo self canonical khi không có override hợp lệ.

Không cho phép trường canonical rỗng khiến template mặc định trỏ tất cả trang về homepage.

### 13.2. Lỗi trong template

Nếu nhiều trang cùng sai:
- Xác định template dùng chung.
- Kiểm tra cách tạo URL từ route/entity.
- Dùng canonical service hoặc helper tập trung.
- Kiểm thử category, product, article, pagination, locale.
- Kiểm tra URL có tham số.
- Kiểm tra HTML sau render.

Một sửa đổi template có thể ảnh hưởng hàng nghìn URL, nên cần test theo nhóm.

### 13.3. Lỗi trong plugin SEO

Nếu plugin tạo nhiều canonical:
- Xác định plugin nào có quyền tạo thẻ.
- Tắt canonical trùng trong theme hoặc plugin khác.
- Cấu hình rõ các loại trang.
- Kiểm tra canonical sau khi cập nhật plugin.
- Kiểm tra HTTP headers nếu plugin hoặc server có thêm Link header.

### 13.4. Lỗi trong redirect

Nếu URL canonical đến một URL redirect:
- Kiểm tra chuỗi redirect.
- Xác định URL cuối.
- Cập nhật canonical trực tiếp đến URL cuối.
- Cập nhật internal links và sitemap.
- Giữ redirect cũ nếu cần cho người dùng hoặc backlink.
- Loại redirect chain không cần thiết.

### 13.5. Lỗi do cache hoặc CDN

Canonical có thể đúng trong ứng dụng nhưng sai ở bản cache:
- Purge cache sau khi thay đổi quy tắc.
- Kiểm tra response từ nhiều edge location.
- Kiểm tra cache key có phân biệt hostname và locale không.
- Không cache HTML của một route cho route khác.
- Kiểm tra canonical trong HTML và header sau CDN.

### 13.6. Lỗi do dữ liệu

Nếu URL sản phẩm hoặc bài viết canonical sai:
- Xác minh entity ID.
- Kiểm tra slug hiện tại và slug lịch sử.
- Kiểm tra mapping giữa locale.
- Kiểm tra bản ghi đã xóa hoặc hợp nhất.
- Không dùng slug trùng làm khóa duy nhất nếu hệ thống có nhiều ngôn ngữ hoặc nhiều loại nội dung.

## 14. Kiểm thử sau khi sửa

Không chỉ kiểm tra source code. Cần xác minh phản hồi thực tế mà bot và người dùng nhận được.

### 14.1. Kiểm tra URL nguồn

- Trả mã HTTP mong muốn.
- Không có redirect ngoài ý muốn.
- Có đúng một canonical.
- Canonical nằm trong head hoặc header hợp lệ.
- Canonical là URL tuyệt đối.
- Không có noindex ngoài ý muốn.
- HTML render không thay đổi canonical sai.
- Nội dung đúng với URL.

### 14.2. Kiểm tra URL đích

- Trả 200 ổn định.
- Có thể crawl.
- Không bị noindex.
- Không bị robots.txt chặn.
- Không yêu cầu đăng nhập.
- Có nội dung tương đương.
- Có canonical tự tham chiếu.
- Không redirect sang URL khác.
- Có trong sitemap nếu là URL chuẩn muốn index.

### 14.3. Kiểm tra các tín hiệu xung quanh

- Internal links trỏ đến URL chuẩn.
- Sitemap chỉ chứa URL chuẩn.
- Redirect dẫn thẳng đến URL cuối.
- Hreflang trỏ đến phiên bản đúng.
- Structured data sử dụng URL phù hợp khi có thuộc tính URL/canonical tương ứng.
- Không có canonical khác trong HTTP header.
- Không có biến thể host/protocol phát sinh.

### 14.4. Kiểm tra nhiều user-agent và trạng thái

Kiểm tra:
- Trình duyệt thông thường.
- Googlebot smartphone khi công cụ hỗ trợ mô phỏng.
- HTML server-rendered.
- DOM sau JavaScript.
- Người dùng đã đăng nhập và chưa đăng nhập nếu trang có trạng thái.
- Các phiên bản locale.
- CDN và origin.

Không tạo nội dung hoặc canonical khác nhau một cách không phù hợp theo user-agent.

## 15. Theo dõi sau triển khai bằng Search Console

### 15.1. User-declared canonical và Google-selected canonical

Trong URL Inspection, so sánh:
- User-declared canonical: URL website khai báo.
- Google-selected canonical: URL Google chọn khi có dữ liệu.

Nếu hai giá trị khác nhau, đó là tín hiệu cần điều tra, không tự động có nghĩa Google sai. Kiểm tra:
- Nội dung nguồn và đích.
- Redirect.
- Internal links.
- Sitemap.
- Trạng thái crawl/index.
- Hreflang.
- Các biến thể URL khác.

### 15.2. Phân biệt dữ liệu đã index và Live Test

Thông tin trong URL Inspection về phiên bản đã index phản ánh dữ liệu Google đã xử lý gần đây. Live Test kiểm tra trạng thái hiện tại có thể truy cập, nhưng không cho biết Google chắc chắn sẽ chọn canonical nào sau lần xử lý tiếp theo.

Không dùng Live Test thành bằng chứng rằng canonical mới đã được chấp nhận.

### 15.3. Page Indexing report

Theo dõi các nhóm:
- Duplicate, Google chose different canonical than user.
- Alternate page with proper canonical tag.
- Crawled – currently not indexed.
- Excluded by noindex.
- Page with redirect.
- Not found.
- Server error.

Tên trạng thái có thể thay đổi theo giao diện. Hãy mở mẫu URL và xác minh nguyên nhân trước khi thay đổi rule.

### 15.4. Đo lường theo template

Theo dõi:
- Tỷ lệ URL có canonical hợp lệ.
- Tỷ lệ canonical target trả 200.
- Số canonical chain và loop.
- Số canonical trỏ đến noindex hoặc robots-blocked.
- Số URL nguồn có Google-selected canonical khác.
- Số URL chuẩn xuất hiện trong sitemap.
- Số liên kết nội bộ đến URL không chuẩn.

Các chỉ số này là metric kiểm soát nội bộ. Chúng không phải điểm xếp hạng hoặc báo cáo canonical chính thức của Google.

## 16. Quy trình quản lý canonical trong vận hành

Canonical cần được quản lý như một quy tắc của kiến trúc URL.

### 16.1. Thiết lập chuẩn URL

Quy định:
- HTTPS hay HTTP.
- www hay non-www.
- Slash cuối hay không.
- Quy tắc chữ hoa/chữ thường.
- Cách encode ký tự.
- Tham số nào thay đổi nội dung.
- Tham số nào chỉ tracking.
- Quy tắc locale và hostname.
- Cách xử lý URL cũ.

### 16.2. Tập trung logic canonical

Tạo một nguồn logic duy nhất để xác định:
- Loại trang.
- URL chuẩn.
- Trạng thái publish.
- Locale.
- Tham số.
- Quan hệ duplicate.
- Ngoại lệ được phê duyệt.

Không để mỗi plugin hoặc template tự suy đoán canonical theo cách riêng.

### 16.3. Kiểm soát override thủ công

Nếu biên tập viên có thể nhập canonical:
- Validate URL.
- Kiểm tra hostname được phép.
- Kiểm tra status code.
- Kiểm tra redirect.
- Cảnh báo noindex hoặc robots block.
- Kiểm tra nội dung có tương đương.
- Lưu người thay đổi và lý do.
- Có thể rollback.

### 16.4. Kiểm thử trong CI/CD

Có thể xây kiểm tra tự động cho:
- Mỗi URL chỉ có một canonical.
- Canonical là URL tuyệt đối.
- Canonical thuộc hostname hợp lệ.
- Canonical target không redirect.
- Canonical target trả 200.
- Không có canonical loop.
- Không có canonical chain vượt quá một bước.
- URL indexable có canonical phù hợp.
- Sitemap và internal links ưu tiên URL chuẩn.

Các kiểm tra tự động cần ngoại lệ có phê duyệt cho trường hợp cross-domain hoặc tài nguyên đặc biệt.

### 16.5. Audit định kỳ

Rà soát sau:
- Migration domain hoặc protocol.
- Thay đổi slug.
- Cập nhật CMS hoặc plugin SEO.
- Thay đổi taxonomy.
- Triển khai faceted navigation.
- Mở thị trường hoặc ngôn ngữ mới.
- Thay đổi CDN hoặc routing.
- Hợp nhất nội dung hoặc sản phẩm.

Ngoài ra, chạy crawl định kỳ theo quy mô website để phát hiện lỗi phát sinh.

## 17. Ví dụ thực hành: sửa canonical chain và URL đích lỗi

Giả sử một website bán giày có các URL:

- A: https://www.example.com/giay-trail/?utm_source=email
- B: https://www.example.com/giay-trail-old/
- C: https://www.example.com/giay-trail/

Hiện trạng:
- A khai báo canonical đến B.
- B trả 301 đến C.
- C trả 200 và có canonical tự tham chiếu.
- Sitemap liệt kê A và B.
- Menu và breadcrumb liên kết đến C.

### 17.1. Chẩn đoán

A là URL có tracking, nội dung tương đương C. B là URL cũ đã redirect đến C. C là URL chuẩn.

Tín hiệu hiện tại không nhất quán:
- A canonical đến B, tạo canonical chain qua redirect.
- Sitemap vẫn chứa A và B.
- Internal links lại trỏ đến C.
- C có thể là URL chuẩn cuối cùng.

### 17.2. Hướng sửa

- Đổi canonical của A trực tiếp đến C.
- Giữ redirect B đến C nếu B là URL cũ cần duy trì.
- Loại A và B khỏi sitemap.
- Giữ C trong sitemap.
- Bảo đảm mọi internal links trỏ trực tiếp đến C.
- Giữ tracking parameter phục vụ analytics nếu cần, nhưng không đưa chúng vào canonical.
- Crawl lại để xác minh A canonical đến C và B redirect đến C.

### 17.3. Trường hợp đích C không hợp lệ

Nếu C trả 404 hoặc có noindex, không được mặc định tiếp tục canonical về C. Cần xác định:
- C có bị xóa nhầm không?
- Có URL thay thế thực sự tương đương không?
- Có cần khôi phục C không?
- Nếu không có thay thế, A và B cần xử lý vòng đời ra sao?

Không chuyển mọi URL về homepage chỉ để tránh canonical target lỗi.

## 18. Ví dụ thực hành: canonical sai ở website đa ngôn ngữ

Một website có:
- /vi/huong-dan/chon-giay/
- /en/guides/choosing-running-shoes/

Hai trang là bản tiếng Việt và tiếng Anh dành cho thị trường khác nhau. Nhưng template đang tạo canonical của cả hai về URL tiếng Việt.

### 18.1. Vấn đề

- Bản tiếng Anh có nội dung và ngữ cảnh riêng.
- Canonical của bản tiếng Anh trỏ về bản tiếng Việt.
- Hreflang lại khai báo hai URL là phiên bản tương đương.
- Sitemap chứa cả hai URL.

Canonical và hreflang không thống nhất với mục tiêu giữ hai phiên bản ngôn ngữ.

### 18.2. Hướng sửa

- Trang tiếng Việt canonical tự tham chiếu về URL tiếng Việt.
- Trang tiếng Anh canonical tự tham chiếu về URL tiếng Anh.
- Hreflang liên kết hai phiên bản tương đương hai chiều.
- Sitemap chứa cả hai URL nếu chúng đều đủ điều kiện index.
- Internal links theo locale trỏ đến đúng phiên bản.
- Kiểm tra canonical sau render và URL Inspection cho từng phiên bản.

Không canonical các bản dịch về một ngôn ngữ duy nhất chỉ vì chúng cùng chủ đề.

## 19. Checklist kiểm tra canonical

### URL nguồn
- [ ] URL có trạng thái HTTP phù hợp.
- [ ] Có đúng một canonical.
- [ ] Canonical nằm trong head hoặc HTTP header phù hợp.
- [ ] URL canonical là tuyệt đối.
- [ ] Không chứa UTM hoặc session không cần thiết.
- [ ] Không có canonical bị thay đổi sai sau JavaScript.
- [ ] Không có noindex ngoài ý muốn.

### URL đích
- [ ] Đích trả 200 ổn định.
- [ ] Đích có thể crawl.
- [ ] Đích không bị robots.txt chặn.
- [ ] Đích không có noindex.
- [ ] Đích không redirect.
- [ ] Đích không phải soft 404.
- [ ] Đích không yêu cầu đăng nhập.
- [ ] Nội dung đích tương đương URL nguồn.
- [ ] Đích có canonical tự tham chiếu phù hợp.

### Chuỗi và vòng lặp
- [ ] Không có A → B → C.
- [ ] Không có A → B → A.
- [ ] Không có nhiều canonical target trên một URL.
- [ ] Không có canonical chain qua redirect.
- [ ] Không có vòng lặp do plugin hoặc template.

### Tín hiệu nhất quán
- [ ] Sitemap liệt kê URL chuẩn.
- [ ] Internal links trỏ trực tiếp đến URL chuẩn.
- [ ] Redirect đi thẳng đến URL cuối.
- [ ] Hreflang phù hợp với canonical của từng locale.
- [ ] HTTP Link header và HTML canonical không mâu thuẫn.
- [ ] Cross-domain canonical có chủ đích và được phê duyệt.

### Xác minh sau triển khai
- [ ] Đã crawl lại URL nguồn và đích.
- [ ] Đã kiểm tra mã phản hồi và header.
- [ ] Đã kiểm tra HTML ban đầu và DOM sau render.
- [ ] Đã kiểm tra sitemap và internal links.
- [ ] Đã kiểm tra URL Inspection cho URL quan trọng.
- [ ] Đã ghi nhận ngoại lệ và nguyên nhân.
- [ ] Có theo dõi theo template sau khi phát hành.

## 20. Tài liệu tham khảo chính thức

- [Google Search Central – Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): cách chọn URL canonical, tín hiệu canonical và những lỗi cần tránh.
- [Google Search Central – How to specify a canonical URL with rel="canonical" and other methods](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): cách triển khai canonical trong HTML và HTTP header.
- [Google Search Central – Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/redirects): cách sử dụng redirect và xử lý URL đã di chuyển.
- [Google Search Central – Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro): giới hạn của robots.txt khi kiểm soát crawl và index.
- [Google Search Central – Tell Google about localized versions of your page](https://developers.google.com/search/docs/specialty/international/localized-versions): phối hợp hreflang với các phiên bản ngôn ngữ và khu vực.

Canonicalization chính xác cần một URL đích thực sự đại diện cho nội dung, có thể truy cập và nhận được tín hiệu nhất quán từ website. Khi kiểm tra cả URL nguồn, URL đích, chuỗi canonical, redirect, chỉ thị index, sitemap và liên kết nội bộ, đội SEO có thể tìm ra nguyên nhân gốc thay vì chỉ sửa một thẻ HTML. Duy trì quy tắc chuẩn hóa tập trung, kiểm thử theo template và audit sau mỗi thay đổi kiến trúc sẽ giúp ngăn canonical sai và giữ cho công cụ tìm kiếm hiểu đúng phiên bản nội dung mà website muốn đề xuất.
