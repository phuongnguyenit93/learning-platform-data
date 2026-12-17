# Kiểm tra khả năng khám phá URL ảnh và quyền truy cập tài nguyên

Một hình ảnh chỉ có thể được công cụ tìm kiếm xem xét khi crawler tìm thấy URL của ảnh, truy cập được tài nguyên và hiểu được ngữ cảnh của ảnh trên trang. Ảnh có thể hiển thị bình thường với người dùng nhưng crawler không lấy được vì URL chỉ xuất hiện sau một thao tác JavaScript, request bị chặn bởi robots.txt, CDN từ chối bot, URL ký số đã hết hạn hoặc máy chủ trả sai loại nội dung. Ngược lại, ảnh tải được bằng trình duyệt chưa có nghĩa ảnh chắc chắn được lập chỉ mục trong Google Images.

Kiểm tra SEO hình ảnh vì vậy cần tách ba lớp: khả năng khám phá URL, quyền truy cập và tải tài nguyên, và tín hiệu giúp hệ thống hiểu ảnh. Khả năng khám phá trả lời crawler tìm URL bằng cách nào. Quyền truy cập xác nhận request tới ảnh có thành công và nhận đúng dữ liệu hay không. Ngữ cảnh gồm trang chứa ảnh, văn bản thay thế, nội dung xung quanh, tên tệp, chú thích và tính liên quan của hình ảnh.

Bài học này hướng dẫn kiểm tra đường dẫn ảnh trong HTML và nội dung được render, phân biệt ảnh nội dung với ảnh nền CSS, đánh giá lazy loading và responsive images, dùng image sitemap khi cần, kiểm tra robots.txt và HTTP response, xử lý CDN, hotlink protection và URL có chữ ký, đối chiếu dữ liệu trong log và Search Console, rồi lập quy trình audit để phát hiện ảnh không thể crawl hoặc không có khả năng được khám phá.

## 1. Phân biệt khám phá ảnh, truy cập ảnh và lập chỉ mục ảnh

Ba khái niệm này liên quan nhưng không đồng nghĩa. Một ảnh có thể được phát hiện nhưng request bị từ chối; có thể tải được nhưng không được chọn để lập chỉ mục; hoặc đã được lập chỉ mục nhưng không xuất hiện cho truy vấn mà nhóm mong đợi.

### Khả năng khám phá (discoverability)

Crawler cần biết URL ảnh tồn tại. URL có thể được phát hiện qua:
- Thuộc tính src của phần tử img trong HTML.
- srcset của ảnh responsive.
- Phần tử picture và các source liên quan.
- HTML được render khi trang sử dụng JavaScript.
- Image sitemap.
- Liên kết hoặc tham chiếu từ những trang đã được crawl.
- Các URL ảnh đã biết từ lần crawl trước.

Một ảnh được vẽ bằng CSS background có thể hữu ích cho giao diện, nhưng không phải cách tốt để cung cấp ảnh nội dung cần được khám phá. Với ảnh mang thông tin, nên dùng phần tử img trong HTML.

### Khả năng truy cập (accessibility to crawler)

Sau khi biết URL, crawler cần tải được tài nguyên:
- DNS và kết nối máy chủ hoạt động.
- URL trả response phù hợp.
- Không bị robots.txt chặn.
- Không yêu cầu cookie hoặc đăng nhập riêng tư.
- Không bị CDN, firewall hoặc hệ thống chống bot từ chối.
- Không phụ thuộc URL ký số đã hết hạn.
- Response có Content-Type và dữ liệu ảnh đúng.

Một URL có trong sitemap nhưng trả 403 hoặc 404 không giúp crawler lấy được hình ảnh.

### Lập chỉ mục và hiển thị

Khi crawler tải được ảnh, hệ thống vẫn cần đánh giá ảnh và trang chứa ảnh. Khả năng xuất hiện trong Google Images có thể phụ thuộc:
- Ảnh có nội dung hữu ích và phù hợp truy vấn không.
- Trang chứa ảnh có nội dung và ngữ cảnh rõ không.
- Ảnh có chất lượng và độ phân giải phù hợp không.
- URL ảnh có ổn định và có thể truy cập không.
- Trang có thể được crawl và lập chỉ mục không.
- Các tín hiệu về ảnh có nhất quán không.

Không có công cụ kiểm tra đơn lẻ nào bảo đảm ảnh sẽ được lập chỉ mục hoặc xuất hiện ở một vị trí cụ thể.

### Bảng phân biệt

| Lớp | Câu hỏi | Bằng chứng cần xem |
|---|---|---|
| Khám phá | Crawler tìm thấy URL ảnh bằng cách nào? | HTML, DOM render, src/srcset, sitemap |
| Truy cập | Crawler có tải được ảnh không? | HTTP status, header, robots, CDN, log |
| Hiểu ngữ cảnh | Ảnh nói về điều gì và thuộc trang nào? | Alt, tên tệp, caption, nội dung xung quanh |
| Lập chỉ mục | Ảnh có được hệ thống chọn để index không? | Search Console, truy vấn hình ảnh, dữ liệu crawl |
| Hiển thị | Ảnh có xuất hiện cho truy vấn phù hợp không? | Google Images, Search Console Performance |

## 2. Xác định URL ảnh trong HTML

Với ảnh nội dung, cách triển khai rõ ràng nhất là dùng phần tử img có URL tài nguyên trong thuộc tính src. Đây là đường dẫn trực tiếp để trình duyệt và crawler nhận biết ảnh.

### Phần tử img cơ bản

~~~html
<img
  src="/images/may-loc-khong-khi-x200.webp"
  width="1200"
  height="1200"
  alt="Máy lọc không khí X200 màu trắng">
~~~

Khi audit, kiểm tra:
- src có giá trị URL thực hay không.
- URL có thể truy cập từ bên ngoài không.
- URL có trỏ tới ảnh đúng không.
- Ảnh có được tải khi trang được mở trực tiếp không.
- Kích thước và tỷ lệ có phù hợp với vùng hiển thị không.
- Alt có mô tả đúng ảnh trong ngữ cảnh không.

Không nên chỉ xem mã nguồn CMS. Cần kiểm tra HTML mà trình duyệt nhận và DOM sau khi render nếu website tạo nội dung bằng JavaScript.

### URL tương đối và tuyệt đối

URL tương đối có thể hoạt động bình thường nếu được phân giải theo base URL chính xác:

~~~html
<img src="/media/product-x200.webp" alt="Máy lọc X200">
~~~

URL tuyệt đối thể hiện đầy đủ host:

~~~html
<img
  src="https://cdn.example.com/media/product-x200.webp"
  alt="Máy lọc X200">
~~~

Cả hai cách đều có thể dùng. Khi audit, hãy xác định URL cuối cùng mà trình duyệt yêu cầu sau khi giải quyết base URL, redirect và các quy tắc CDN. Cẩn thận với thẻ base hoặc ứng dụng chạy dưới thư mục con khiến URL tương đối trỏ sai nơi.

### Tránh placeholder thay cho URL ảnh thật

Một số hệ thống ban đầu xuất:

~~~html
<img
  src="data:image/gif;base64,R0lGODlh..."
  data-src="/images/product-x200.webp"
  alt="Máy lọc X200">
~~~

Nếu JavaScript không chạy hoặc không chuyển data-src sang src, crawler có thể chỉ thấy ảnh placeholder. Hãy kiểm tra HTML ban đầu, DOM sau render và request thực tế. Với ảnh nội dung quan trọng, ưu tiên cung cấp URL thật trong src và dùng lazy loading native khi phù hợp.

### Ảnh trong danh sách sản phẩm

Với danh mục dài, mỗi thẻ sản phẩm cần URL ảnh rõ ràng. Kiểm tra các trang phân trang và bộ lọc để bảo đảm ảnh của sản phẩm ở trang sâu cũng được phát hiện. Nếu danh sách chỉ tải thêm ảnh sau khi người dùng bấm nút hoặc cuộn, cần xác minh crawler có thể tiếp cận các URL sản phẩm và ảnh qua đường dẫn ổn định.

## 3. Phân biệt ảnh nội dung với ảnh nền CSS

CSS background phù hợp cho trang trí, hình nền, texture hoặc thành phần thiết kế không mang thông tin độc lập. Với ảnh sản phẩm, ảnh hướng dẫn, biểu đồ hoặc hình minh họa quan trọng, nên dùng img.

### Ảnh nội dung bằng img

~~~html
<figure>
  <img
    src="/images/cach-thay-bo-loc-x200.webp"
    width="1200"
    height="800"
    alt="Tháo nắp sau của máy lọc để thay bộ lọc">
  <figcaption>
    Mở nắp sau trước khi lấy bộ lọc cũ ra.
  </figcaption>
</figure>
~~~

Ảnh có URL trực tiếp, alt và chú thích cung cấp ngữ cảnh. Đây là cấu trúc phù hợp cho hình ảnh có ý nghĩa đối với nội dung.

### Ảnh trang trí bằng CSS background

~~~html
<div class="hero-decoration" aria-hidden="true"></div>
~~~

~~~css
.hero-decoration {
  background-image: url("/images/abstract-shape.webp");
  background-size: cover;
  background-position: center;
}
~~~

Nếu hình ảnh chỉ là trang trí, CSS background là hợp lý. Nếu ảnh chứa thông tin quan trọng, đừng chỉ dựa vào background-image để crawler và công nghệ hỗ trợ nhận diện nội dung.

### Khi giao diện cần ảnh nền nhưng ảnh vẫn có ý nghĩa

Có thể thay bằng img và dùng object-fit để giữ bố cục:

~~~html
<div class="hero">
  <img
    src="/images/hero-phong-khach.webp"
    width="1600"
    height="900"
    alt="Máy lọc không khí đặt trong phòng khách">
</div>
~~~

~~~css
.hero {
  position: relative;
  aspect-ratio: 16 / 9;
  overflow: hidden;
}

.hero img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
~~~

Cách này giữ khả năng cung cấp URL ảnh trong HTML và có thể hỗ trợ responsive. Alt cần phản ánh nội dung ảnh; nếu ảnh chỉ lặp lại nội dung trang trí thì dùng alt rỗng.

### Kiểm tra background-image trong CSS

Nếu phát hiện ảnh quan trọng chỉ nằm trong CSS:
1. Xác định stylesheet chứa URL.
2. Kiểm tra stylesheet có thể tải và không bị chặn.
3. Kiểm tra media query có làm ảnh chỉ xuất hiện ở một viewport.
4. Xem URL ảnh có được yêu cầu trong Network không.
5. Cân nhắc chuyển ảnh nội dung sang img.
6. Đo lại bố cục, hiệu năng và khả năng tiếp cận.

Không cần chuyển mọi background sang img. Chỉ thay đổi những ảnh mang nội dung hoặc cần được công cụ tìm kiếm hiểu như hình ảnh của trang.

## 4. Kiểm tra srcset, sizes và picture

Ảnh responsive có thể có nhiều URL tùy kích thước màn hình hoặc mật độ điểm ảnh. Crawler và trình duyệt cần nhận được các URL hợp lệ trong srcset và nguồn thay thế.

### Dùng srcset và sizes

~~~html
<img
  src="/images/product-800.webp"
  srcset="
    /images/product-400.webp 400w,
    /images/product-800.webp 800w,
    /images/product-1200.webp 1200w
  "
  sizes="(max-width: 640px) 100vw, 50vw"
  width="800"
  height="800"
  alt="Máy lọc không khí X200">
~~~

Trong ví dụ:
- src là ảnh dự phòng.
- srcset liệt kê các biến thể ảnh và chiều rộng tương ứng.
- sizes mô tả chiều rộng dự kiến của ảnh trong layout.
- width và height giúp trình duyệt dành sẵn tỷ lệ khung hình.

Khi audit, kiểm tra từng URL trong srcset có tồn tại, trả đúng ảnh và không bị redirect sai. Không chỉ kiểm tra src rồi kết luận toàn bộ ảnh responsive hoạt động.

### Dùng picture cho định dạng và art direction

~~~html
<picture>
  <source
    type="image/avif"
    srcset="/images/hero-mobile.avif 640w, /images/hero-desktop.avif 1440w"
    sizes="100vw">
  <source
    type="image/webp"
    srcset="/images/hero-mobile.webp 640w, /images/hero-desktop.webp 1440w"
    sizes="100vw">
  <img
    src="/images/hero-desktop.jpg"
    width="1440"
    height="810"
    alt="Không gian phòng khách sử dụng máy lọc không khí">
</picture>
~~~

picture cho phép chọn nguồn theo media hoặc type. Phần tử img bên trong cung cấp fallback và alt. Đảm bảo mỗi nguồn có URL hợp lệ và fallback không bị bỏ trống.

### Kiểm tra ảnh được chọn thực tế

Trong DevTools:
- Mở tab Elements và xem currentSrc của img.
- Mở Network và lọc Img.
- Xác định request nào được tải trên mobile và desktop.
- Kiểm tra response của từng biến thể.
- Kiểm tra URL được chọn có tồn tại và không trả ảnh sai nội dung.

Không nên giả định crawler luôn chọn cùng một biến thể với lần kiểm thử trên máy cá nhân. Mục tiêu là mọi URL nguồn có thể được truy cập và ảnh được cung cấp đúng theo thiết kế responsive.

### Không tạo hàng trăm biến thể URL vô ích

CDN ảnh có thể tạo URL theo width, quality, crop hoặc format. Hãy dùng tập kích thước có kiểm soát, tránh tham số ngẫu nhiên làm cùng ảnh có vô hạn URL. Những biến thể được tham chiếu trong srcset cần có quy tắc cache, quyền truy cập và thời hạn tồn tại ổn định.

## 5. Kiểm tra lazy loading và ảnh được tải bằng JavaScript

Lazy loading giảm tải ban đầu bằng cách trì hoãn ảnh nằm ngoài vùng nhìn thấy. Tuy nhiên, cách triển khai không phù hợp có thể khiến ảnh quan trọng được phát hiện muộn hoặc không được tải.

### Dùng lazy loading native

~~~html
<img
  src="/images/review-khach-hang.webp"
  width="800"
  height="600"
  loading="lazy"
  alt="Khách hàng đặt máy lọc không khí trong phòng ngủ">
~~~

Trình duyệt quản lý thời điểm tải dựa trên khoảng cách tới viewport. URL thật vẫn nằm trong src, giúp việc khám phá rõ ràng hơn so với kỹ thuật chỉ lưu URL trong data-src.

### Không lazy-load ảnh LCP

Ảnh hero hoặc ảnh lớn nhất trong viewport đầu tiên thường có thể là LCP. Nếu ảnh đó bị lazy-load, request có thể bắt đầu muộn. Với ảnh quan trọng:
- Không đặt loading="lazy" nếu nó nằm trong vùng nhìn thấy ban đầu.
- Để URL trong HTML sớm.
- Cân nhắc fetchpriority="high" nếu dữ liệu xác nhận ảnh là tài nguyên ưu tiên.
- Chỉ preload khi ảnh được phát hiện muộn và preload thực sự có lợi.

Không đặt fetchpriority cao cho tất cả ảnh. Quá nhiều tài nguyên ưu tiên cao có thể cạnh tranh băng thông và làm chậm ảnh quan trọng nhất.

### Lazy loading tùy chỉnh bằng JavaScript

Một số website dùng IntersectionObserver và data-src:

~~~html
<img
  data-src="/images/product-detail.webp"
  width="900"
  height="900"
  alt="Chi tiết bộ lọc của sản phẩm">
~~~

Cách này phụ thuộc JavaScript để gán URL. Khi audit:
- Kiểm tra HTML ban đầu có chứa URL ảnh không.
- Kiểm tra script có chạy trên trang công khai không.
- Kiểm tra ảnh có được tải khi cuộn tới không.
- Kiểm tra nếu JavaScript lỗi hoặc bị chặn.
- Xem crawler render có thể phát hiện URL hay không.
- Kiểm tra ảnh có xuất hiện trong DOM cuối cùng với src hợp lệ không.

Với ảnh nội dung quan trọng, ưu tiên src thật cùng loading="lazy" native. Nếu phải dùng lazy loading tùy chỉnh, cần kiểm tra kỹ khả năng render và cung cấp đường khám phá bổ sung phù hợp.

### Nút “Tải thêm” và infinite scroll

Nếu gallery chỉ tải ảnh sau khi bấm “Tải thêm” hoặc cuộn:
- Cung cấp URL trang hoặc sản phẩm có thể truy cập trực tiếp.
- Dùng liên kết HTML tới nội dung sâu khi phù hợp.
- Bảo đảm ảnh của nội dung đã tải có URL thật.
- Không phụ thuộc một thao tác tương tác mà crawler không thực hiện.
- Kiểm tra trạng thái khi mở URL trực tiếp và reload.

Không cần buộc crawler phải cuộn qua toàn bộ trang để biết mọi ảnh. Hãy thiết kế cấu trúc trang và sitemap để URL quan trọng có thể được khám phá.

## 6. Tổ chức image sitemap

Image sitemap là sitemap XML giúp cung cấp URL ảnh và mối quan hệ giữa ảnh với trang chứa ảnh. Nó hữu ích khi ảnh khó được khám phá qua HTML thông thường, chẳng hạn ảnh được tải bằng JavaScript hoặc ảnh gallery có cấu trúc phức tạp.

### Khi nào nên dùng?

Có thể cân nhắc image sitemap khi:
- Website có nhiều ảnh quan trọng.
- Ảnh nằm trong gallery hoặc nội dung tải động.
- URL ảnh được tạo qua hệ thống CDN.
- Ảnh không dễ được phát hiện từ HTML ban đầu.
- Website cần quản lý danh sách ảnh theo trang.
- Cần hỗ trợ crawler tìm URL ảnh mới.

Image sitemap bổ sung đường khám phá; nó không thay thế HTML tốt, không bảo đảm lập chỉ mục và không khắc phục được URL ảnh bị chặn hoặc trả lỗi.

### Cấu trúc image sitemap

Có thể mở rộng sitemap URL bằng phần tử image:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
  <url>
    <loc>https://www.example.com/san-pham/may-loc-x200/</loc>
    <image:image>
      <image:loc>https://cdn.example.com/images/may-loc-x200.webp</image:loc>
    </image:image>
  </url>
</urlset>
~~~

Ví dụ minh họa. Hãy tuân thủ schema sitemap, namespace, encoding và giới hạn kích thước/tệp theo tài liệu hiện hành. Với image sitemap của Google, image:loc là trường cốt lõi; Google đã ngừng hỗ trợ các thẻ image:caption, image:geo_location, image:title và image:license. Hãy đặt chú thích và ngữ cảnh cần thiết trong nội dung HTML của trang thay vì dựa vào các thẻ sitemap đã ngừng hỗ trợ.

### Một trang có nhiều ảnh

Có thể khai báo nhiều image:image dưới cùng một url nếu trang có nhiều ảnh nội dung liên quan. Chỉ đưa ảnh có ý nghĩa, còn hoạt động và có thể truy cập. Không thêm mọi icon, logo giao diện, pixel tracking hoặc ảnh trang trí vào image sitemap.

### Ảnh trên CDN hoặc domain khác

Sitemap có thể tham chiếu ảnh trên một host khác nếu đáp ứng yêu cầu xác minh và cấu hình được hỗ trợ. Cần kiểm tra tài liệu Google hiện hành về quyền sở hữu/xác minh host và cách khai báo URL ảnh cross-domain. Không giả định rằng mọi CDN bên thứ ba đều được chấp nhận mà không cần cấu hình.

### Duy trì sitemap

- Cập nhật khi thêm hoặc gỡ ảnh.
- Dùng URL ảnh chuẩn, không dùng URL tạm.
- Loại URL 404, 403 hoặc redirect không cần thiết.
- Không đưa ảnh bị chặn crawl.
- Giữ URL trang chứa ảnh chính xác.
- Đảm bảo sitemap có thể tải và XML hợp lệ.
- Khai báo sitemap qua robots.txt hoặc Search Console khi phù hợp.

## 7. Kiểm tra robots.txt và quyền crawl ảnh

Robots.txt điều khiển crawler có được phép gửi request tới các URL thuộc một đường dẫn hay không. Nếu ảnh bị chặn, crawler có thể không tải được nội dung ảnh để phân tích.

### Kiểm tra quy tắc áp dụng cho ảnh

Ví dụ:

~~~text
User-agent: Googlebot-Image
Disallow: /private-images/

User-agent: *
Disallow: /admin/
Allow: /
~~~

Quy tắc thực tế phụ thuộc thứ tự và cách nhóm user-agent. Khi audit:
- Kiểm tra Googlebot-Image và các nhóm user-agent áp dụng.
- Xem đường dẫn ảnh có khớp Disallow không.
- Kiểm tra quy tắc tổng quát có ảnh hưởng tới thư mục ảnh không.
- Kiểm tra robots.txt ở đúng host và giao thức.
- Xác minh URL ảnh thực tế sau redirect.

Một rule Disallow có thể chặn cả thư mục chứa ảnh sản phẩm hoặc ảnh bài viết ngoài ý muốn.

### Robots.txt không phải cơ chế bảo mật

Disallow chỉ yêu cầu crawler tuân thủ không crawl. Nó không bảo vệ ảnh khỏi người dùng hoặc bot khác và không ngăn truy cập trực tiếp. Tài nguyên riêng tư cần xác thực và kiểm soát quyền ở máy chủ, không dựa vào robots.txt.

### Phân biệt robots.txt với noindex

- robots.txt điều khiển khả năng crawl đường dẫn.
- noindex hoặc X-Robots-Tag có thể yêu cầu không lập chỉ mục tài nguyên khi crawler truy cập và đọc được chỉ thị.
- Canonical chỉ ra URL đại diện trong những trường hợp phù hợp; không phải chỉ thị thay thế robots hoặc noindex.

Nếu chặn URL ảnh bằng robots.txt, crawler không thể tải response để đọc các header như X-Robots-Tag. Không kết hợp các chỉ thị mâu thuẫn mà không hiểu thứ tự tác động.

### Kiểm tra X-Robots-Tag

Máy chủ có thể trả header X-Robots-Tag cho tài nguyên ảnh. Nếu response chứa noindex, đó là tín hiệu yêu cầu không lập chỉ mục tài nguyên theo cách công cụ tìm kiếm hỗ trợ. Kiểm tra header trên chính URL ảnh, không chỉ trên trang HTML chứa ảnh.

### Không chặn nhầm tài nguyên cần render

Khi tối ưu crawl, tránh chặn các tài nguyên cần thiết để Google render trang, chẳng hạn CSS hoặc JavaScript quan trọng. Với ảnh, chỉ chặn những tài nguyên thực sự riêng tư hoặc không cần được khám phá; không Disallow toàn bộ thư mục media theo thói quen.

## 8. Kiểm tra HTTP response của URL ảnh

URL ảnh cần trả nội dung đúng và ổn định. Kiểm tra bằng trình duyệt là chưa đủ vì browser cache, cookie hoặc session có thể che giấu lỗi truy cập của crawler.

### Các response thường gặp

| HTTP status | Ý nghĩa trong audit ảnh | Hành động |
|---|---|---|
| 200 | Tài nguyên được trả thành công | Kiểm tra Content-Type và nội dung thực |
| 301/308 | Chuyển hướng lâu dài | Xác minh URL đích và giảm redirect không cần thiết |
| 302/307 | Chuyển hướng tạm thời | Kiểm tra tính ổn định và điều kiện đích |
| 403 | Bị từ chối | Kiểm tra quyền, hotlink protection, firewall |
| 404 | Không tìm thấy | Sửa URL hoặc loại bỏ tham chiếu |
| 410 | Tài nguyên đã bị gỡ | Cập nhật HTML và sitemap |
| 429 | Bị giới hạn request | Kiểm tra rate limit và hành vi CDN |
| 5xx | Lỗi máy chủ | Kiểm tra origin, CDN và độ ổn định |

Không yêu cầu mọi URL ảnh phải luôn trả 200 nếu có redirect hợp lệ. Tuy nhiên, đường dẫn trong HTML hoặc sitemap nên ưu tiên URL cuối cùng để tránh hop không cần thiết.

### Kiểm tra bằng curl

Lấy response header:

~~~bash
curl -sS -D - -o /dev/null "https://cdn.example.com/images/product-x200.webp"
~~~

Theo dõi redirect:

~~~bash
curl -sS -L -o /dev/null -w "status=%{http_code}\nurl=%{url_effective}\nredirects=%{num_redirects}\ntype=%{content_type}\nsize=%{size_download}\n" "https://cdn.example.com/images/product-x200.webp"
~~~

Các giá trị cần ghi:
- Status cuối.
- URL cuối.
- Số lần redirect.
- Content-Type.
- Kích thước tải.
- Thời gian phản hồi nếu cần.

Một request HEAD có thể cho kết quả khác GET do cấu hình máy chủ. Khi nghi ngờ, kiểm tra bằng GET và bỏ phần body sau khi tải để xem hành vi thực.

### Content-Type phải phù hợp

Ví dụ:
- image/jpeg cho JPEG.
- image/png cho PNG.
- image/webp cho WebP.
- image/avif cho AVIF.
- image/svg+xml cho SVG.

Nếu máy chủ trả text/html cho một URL có đuôi .jpg, có thể request đã bị chuyển tới trang lỗi, trang đăng nhập hoặc response mặc định. Kiểm tra nội dung thực và header, không chỉ dựa vào phần mở rộng file.

### Kiểm tra file không bị hỏng

Một response 200 chưa đủ. Nội dung có thể là:
- HTML lỗi được trả dưới status 200.
- File ảnh bị cắt hoặc hỏng.
- Placeholder mặc định.
- Ảnh thumbnail sai sản phẩm.
- Ảnh có kích thước 0 hoặc không giải mã được.

Mở trực tiếp URL, kiểm tra loại file và đối chiếu ảnh hiển thị với nội dung trang.

## 9. Xử lý CDN, hotlink protection và firewall

Nhiều website phục vụ ảnh từ CDN hoặc dịch vụ lưu trữ ngoài. Điều này giúp phân phối nhanh nhưng thêm một lớp có thể ảnh hưởng quyền truy cập của crawler.

### CDN có thể trả response khác origin

Kiểm tra:
- CDN có cache ảnh thành công không.
- Cache miss có gọi origin đúng không.
- Rule firewall có chặn user-agent hoặc IP crawler không.
- Query string có ảnh hưởng cache key không.
- Host ảnh có chứng chỉ TLS hợp lệ không.
- CDN có trả đúng Content-Type không.
- Ảnh có bị biến đổi hoặc nén sai không.
- URL redirect giữa nhiều host có ổn định không.

Một ảnh có thể mở được trên máy nhân viên vì đã có cookie hoặc cache, trong khi request công khai từ crawler bị 403.

### Hotlink protection

Hotlink protection thường kiểm tra Referer hoặc header khác để chỉ cho phép website của mình nhúng ảnh. Một số cấu hình có thể chặn request từ crawler hoặc request không gửi Referer như dự kiến.

Cách xử lý:
- Xác định rule nào đang trả 403.
- Kiểm tra log CDN/firewall.
- Cho phép crawler hợp lệ theo cơ chế an toàn của nhà cung cấp.
- Không tắt toàn bộ bảo vệ nếu chưa đánh giá nguy cơ lạm dụng.
- Bảo đảm URL ảnh công khai trên trang vẫn tải được mà không cần cookie phiên.

Không chỉ dựa vào User-Agent để tin cậy request. User-Agent có thể bị giả mạo; xác minh crawler theo hướng dẫn chính thức khi cần.

### Rate limiting và chống bot

Nếu CDN trả 429 hoặc 403 khi crawl nhiều ảnh:
- Xem ngưỡng rate limit.
- Kiểm tra quy tắc bot management.
- Phân biệt crawler hợp lệ với traffic lạm dụng.
- Theo dõi tần suất request và response.
- Điều chỉnh chính sách phù hợp thay vì mở quyền vô hạn.
- Bảo đảm crawler có thể tải tài nguyên quan trọng với tốc độ hợp lý.

### Signed URL và token hết hạn

URL ảnh có chữ ký hoặc token có thể chỉ hợp lệ trong một khoảng thời gian. Nếu URL đó được lưu lâu trong HTML hoặc sitemap, crawler có thể truy cập sau khi chữ ký hết hạn và nhận 403/401.

Với ảnh công khai phục vụ SEO:
- Ưu tiên URL ổn định, không phụ thuộc session.
- Tránh token thời hạn ngắn trong HTML được index.
- Nếu cần kiểm soát truy cập, phân biệt ảnh công khai và ảnh riêng tư.
- Không đưa ảnh cá nhân hoặc tài nguyên riêng tư vào sitemap công khai.
- Kiểm tra URL có thể truy cập sau thời gian dài và từ phiên không đăng nhập.

### Redirect giữa nhiều domain

Một URL ảnh có thể đi qua domain website, CDN, storage và image optimizer. Kiểm tra toàn bộ chuỗi để phát hiện:
- Redirect loop.
- Đích cuối hết hạn.
- HTTP/HTTPS không nhất quán.
- Host cũ đã ngừng hoạt động.
- Đích trả HTML thay vì ảnh.
- Query string cần thiết bị mất.

## 10. Kiểm tra URL ảnh sinh động và tham số

Ảnh có thể được tạo từ CMS, image proxy hoặc dịch vụ xử lý ảnh theo query string. URL động không tự động là vấn đề, nhưng cần ổn định và có thể truy cập.

### URL ảnh có tham số

Ví dụ:

~~~text
https://cdn.example.com/image?id=123&width=800&format=webp
~~~

Kiểm tra:
- Tham số có xác định một ảnh cụ thể không.
- URL có hoạt động khi mở trực tiếp không.
- Có phụ thuộc cookie hoặc session không.
- CDN có cache được URL không.
- Tham số có bị encode hoặc đổi thứ tự làm lỗi không.
- URL có thời hạn hay chữ ký không.
- Ảnh trả về có đúng kích thước và định dạng không.

### URL tracking không nên làm thay đổi tài nguyên ảnh

Nếu UTM hoặc tham số theo dõi được thêm vào URL ảnh, có thể tạo nhiều URL tương đương. Không cần đưa tracking vào URL tài nguyên nếu nó không phục vụ chức năng thực tế. Dùng URL ảnh sạch và ổn định.

### Session-based URL

Không dùng session ID để định danh ảnh công khai. URL phụ thuộc phiên có thể không hoạt động với crawler, người dùng mới hoặc khi cache. Dùng ID tài nguyên ổn định và kiểm soát quyền ở tầng phù hợp.

### Ảnh được tạo từ API

Nếu JavaScript gọi API rồi dựng img:
- Kiểm tra request API có thể truy cập không.
- Kiểm tra API có cần token riêng không.
- Xác minh URL ảnh xuất hiện trong DOM sau render.
- Xác minh ảnh không bị tải sau một hành động không thể tái tạo.
- Cân nhắc đưa URL ảnh quan trọng vào HTML ban đầu hoặc image sitemap.

Không để nội dung hình ảnh chính chỉ tồn tại trong một trạng thái ứng dụng không thể truy cập bằng URL.

## 11. Ngữ cảnh giúp công cụ hiểu ảnh

Sau khi URL ảnh có thể được khám phá và truy cập, cần cung cấp ngữ cảnh đúng. Các tín hiệu này không thay thế nội dung ảnh nhưng giúp mô tả chủ đề và vai trò của nó.

### Tên tệp mô tả

Ví dụ:
- may-loc-khong-khi-x200-trang.webp
- thay-bo-loc-may-x200-buoc-1.webp

Tên tệp nên ngắn, mô tả nội dung và dùng quy tắc đặt tên nhất quán. Tránh:
- IMG_0001.jpg.
- image-final-new-2.webp.
- Tên chứa chuỗi từ khóa lặp lại.
- Tên file quá dài và khó quản lý.

Tên tệp là một tín hiệu ngữ cảnh nhỏ, không phải yếu tố quyết định duy nhất.

### Alt text theo mục đích

Alt text truyền đạt nội dung hoặc chức năng của ảnh cho người không nhìn thấy ảnh. Viết theo ngữ cảnh:
- Ảnh sản phẩm: tên và đặc điểm phân biệt cần thiết.
- Ảnh hướng dẫn: hành động hoặc chi tiết quan trọng trong bước.
- Ảnh biểu đồ: mô tả thông tin chính, có thể cung cấp dữ liệu chi tiết bên ngoài.
- Ảnh trang trí: alt rỗng.

Ví dụ:

~~~html
<img
  src="/images/bo-loc-x200-cu-va-moi.webp"
  alt="So sánh bộ lọc cũ đã bám bụi với bộ lọc mới">
~~~

Không nhồi tên thương hiệu và từ khóa không liên quan vào alt. Alt không phải trường để lặp lại toàn bộ tiêu đề trang.

### Văn bản xung quanh và caption

Đặt ảnh gần đoạn văn giải thích nó. Dùng figure và figcaption khi cần chú thích:

~~~html
<figure>
  <img
    src="/images/cac-lop-bo-loc-x200.webp"
    width="1200"
    height="800"
    alt="Ba lớp lọc của máy X200 gồm lọc thô, HEPA và than hoạt tính">
  <figcaption>
    Hệ thống lọc gồm ba lớp với chức năng khác nhau.
  </figcaption>
</figure>
~~~

Ngữ cảnh văn bản cần tự nhiên và hữu ích. Không tạo caption chỉ để lặp từ khóa.

### Nội dung trang chứa ảnh

Một ảnh sản phẩm nên nằm trên trang sản phẩm có tên, thông số và mô tả tương ứng. Ảnh hướng dẫn nên nằm gần bước hướng dẫn liên quan. Một ảnh đẹp nhưng đặt trên trang không liên quan sẽ thiếu ngữ cảnh.

### Chú ý ảnh có chữ

Nếu ảnh chứa nội dung chữ quan trọng như sơ đồ, bảng giá hoặc hướng dẫn, hãy cung cấp phần thông tin đó dưới dạng văn bản HTML dễ truy cập. Không bắt người dùng hoặc crawler phải đọc chữ trong ảnh để hiểu thông tin thiết yếu.

## 12. Kiểm tra ảnh có được render và gắn với trang đúng không

Với website dùng framework JavaScript, HTML ban đầu và DOM cuối cùng có thể khác nhau. Cần kiểm tra cả hai.

### Kiểm tra View Source và DOM

- View Source cho biết HTML máy chủ gửi ban đầu.
- DevTools Elements cho biết DOM sau khi JavaScript thay đổi.
- Network cho biết request ảnh thực tế.
- Công cụ render của Google cho biết nội dung crawler có thể nhận trong lần kiểm tra.

Nếu URL ảnh chỉ xuất hiện trong DOM sau khi chạy script, hãy xác minh crawler có thể render được và tài nguyên không phụ thuộc tương tác. Với ảnh quan trọng, server-render hoặc xuất URL trong HTML ban đầu thường dễ kiểm soát hơn.

### Kiểm tra ảnh không bị ẩn hoặc thay thế sai

Các vấn đề có thể gặp:
- CSS đặt display:none cho ảnh ở trạng thái mặc định.
- Ảnh desktop bị thay bằng placeholder trên mobile.
- Lazy loader không chạy do lỗi JavaScript.
- Component gallery chưa mount.
- Ảnh bị thay bằng URL blob tạm thời.
- Service worker trả cache cũ.
- Một ảnh lỗi được thay bằng fallback không đúng sản phẩm.

Kiểm tra từng trạng thái và viewport đại diện.

### URL blob và data URL

URL blob thường là địa chỉ tạm do trình duyệt tạo trong phiên. Nó không phải URL công khai ổn định để đưa vào sitemap hoặc làm nguồn ảnh lâu dài. Data URL nhúng dữ liệu trực tiếp trong HTML có thể phục vụ một số mục đích giao diện, nhưng không phải lựa chọn phù hợp để quản lý và khám phá ảnh SEO ở quy mô lớn.

Với ảnh nội dung, ưu tiên URL HTTP/HTTPS ổn định.

### Kiểm tra ảnh trong iframe

Nếu ảnh được nhúng trong iframe hoặc widget bên thứ ba, crawler có thể phải khám phá nội dung qua một lớp bổ sung. Khi ảnh quan trọng với trang, nên có đường dẫn ảnh hoặc nội dung thay thế trực tiếp trên trang chính, thay vì phụ thuộc hoàn toàn vào iframe bên ngoài.

## 13. Kiểm tra trang chứa ảnh và quan hệ canonical

Ảnh thường được khám phá qua trang HTML chứa nó. Nếu trang bị chặn, noindex hoặc canonical sang URL khác, khả năng hệ thống hiểu quan hệ giữa trang và ảnh có thể bị ảnh hưởng.

### Trang chứa ảnh cần có thể crawl

Kiểm tra:
- Trang trả status phù hợp.
- Không bị robots.txt chặn.
- Không có noindex ngoài ý muốn.
- Canonical phản ánh URL đại diện.
- Nội dung ảnh và văn bản có thể render.
- Liên kết nội bộ tới trang có thể khám phá.

### Không nhầm canonical của trang với URL ảnh

Canonical trên trang HTML xác định URL đại diện của trang. Nó không phải cơ chế chuẩn hóa trực tiếp mọi biến thể URL ảnh. Hãy dùng URL ảnh ổn định trong HTML và sitemap, đồng thời quản lý redirect hoặc URL tài nguyên ở tầng CDN.

### Ảnh dùng chung trên nhiều trang

Một ảnh có thể được dùng trên nhiều trang. Không nhất thiết phải tạo bản sao vật lý cho từng URL trang. Hãy giữ một URL ảnh ổn định nếu nội dung ảnh giống nhau và đảm bảo mỗi trang cung cấp ngữ cảnh phù hợp.

### Trang phân trang và gallery

Với gallery nhiều ảnh:
- Mỗi ảnh cần URL riêng có thể truy cập.
- Ảnh chính nên xuất hiện trong HTML rõ ràng.
- Các ảnh còn lại có thể dùng lazy loading khi phù hợp.
- Có thể bổ sung image sitemap nếu số lượng hoặc cách render khiến việc khám phá khó.
- Không yêu cầu ảnh phải nằm trên một trang indexable duy nhất nếu website có lý do cấu trúc rõ, nhưng cần bảo đảm URL trang và ảnh không bị chặn.

## 14. Theo dõi bằng server log và Search Console

Log máy chủ cho biết crawler có thực sự yêu cầu URL ảnh hay không. Search Console cung cấp góc nhìn về trạng thái trang và hiệu suất tìm kiếm hình ảnh.

### Phân tích server log

Lọc request tới:
- Đường dẫn media.
- Host CDN.
- Đuôi file ảnh.
- Các URL ảnh có tham số.
- User-agent crawler hình ảnh khi có trong log.

Theo dõi:
- Thời điểm request.
- URL ảnh.
- Status code.
- Bytes sent.
- Response time.
- User-agent.
- Cache status hoặc lý do block nếu CDN cung cấp.

Log có thể cho thấy Googlebot-Image nhận 403, 429 hoặc 5xx. Tuy nhiên, user-agent trong log có thể bị giả mạo. Khi cần xác minh crawler Google thật, dùng hướng dẫn xác minh IP/reverse DNS hoặc phương pháp chính thức phù hợp.

### Search Console Performance

Trong Search Console Performance, có thể chọn loại tìm kiếm Images nếu thuộc tính và dữ liệu hỗ trợ. Theo dõi:
- Impressions.
- Clicks.
- CTR.
- Queries.
- Pages.
- Countries.
- Devices.

Dữ liệu này phản ánh hiệu suất tìm kiếm hình ảnh được ghi nhận, không phải danh sách đầy đủ mọi ảnh đã được lập chỉ mục.

### URL Inspection

URL Inspection chủ yếu kiểm tra URL trang. Dùng để xem:
- Trang có được index không.
- Canonical Google chọn.
- Lần crawl gần nhất.
- Trang được render thế nào trong live test.
- Lỗi truy cập hoặc tài nguyên liên quan khi công cụ cung cấp thông tin.

Không suy ra một ảnh đã index chỉ từ việc trang chứa ảnh đã index. Cũng không kết luận ảnh không thể index chỉ vì không thấy một báo cáo riêng cho URL ảnh.

### Kiểm tra sitemap trong Search Console

Xác nhận sitemap đã được gửi, tải thành công và không có lỗi cấu trúc. Search Console không bảo đảm mọi URL ảnh trong sitemap sẽ được crawl hoặc index. Dùng sitemap như một nguồn khám phá bổ sung.

## 15. Audit URL ảnh theo nhóm lỗi

Một cuộc audit nên phân loại lỗi theo nguyên nhân thay vì chỉ tạo danh sách ảnh hỏng.

### Nhóm A: Không được khám phá

Dấu hiệu:
- URL không có trong src hoặc srcset.
- URL chỉ nằm trong data-src nhưng script không chạy.
- Ảnh quan trọng chỉ nằm trong CSS.
- Ảnh chỉ xuất hiện sau một thao tác không thể tái tạo.
- Không có đường dẫn hoặc sitemap bổ sung.

Cách xử lý:
- Đưa URL ảnh vào HTML.
- Dùng img cho ảnh nội dung.
- Dùng src thật và lazy loading native.
- Bổ sung image sitemap nếu phù hợp.
- Cung cấp URL ổn định cho gallery.

### Nhóm B: Bị chặn truy cập

Dấu hiệu:
- robots.txt Disallow.
- 401/403.
- 429.
- CDN block.
- Token hết hạn.
- Firewall từ chối crawler.

Cách xử lý:
- Sửa rule robots nếu chặn nhầm.
- Điều chỉnh quyền public phù hợp.
- Kiểm tra hotlink protection và bot management.
- Dùng URL ổn định không phụ thuộc session.
- Theo dõi response và log sau khi sửa.

### Nhóm C: URL lỗi hoặc response sai

Dấu hiệu:
- 404/410.
- 5xx.
- Redirect loop.
- Content-Type text/html.
- Ảnh trả về bị hỏng.
- URL trả placeholder hoặc ảnh sai.

Cách xử lý:
- Sửa URL trong CMS hoặc HTML.
- Redirect tới ảnh thay thế thực sự tương đương khi cần.
- Loại URL đã gỡ khỏi sitemap và tham chiếu.
- Sửa cấu hình MIME type.
- Kiểm tra CDN cache và origin.

### Nhóm D: Có thể truy cập nhưng ngữ cảnh yếu

Dấu hiệu:
- Tên file chung chung.
- Alt trống với ảnh có ý nghĩa.
- Ảnh không liên quan nội dung trang.
- Không có chú thích cho biểu đồ hoặc sơ đồ.
- Ảnh quá nhỏ hoặc chất lượng thấp.

Cách xử lý:
- Đặt tên tệp mô tả.
- Viết alt theo mục đích.
- Đặt ảnh gần đoạn văn liên quan.
- Thêm caption khi hữu ích.
- Cung cấp dữ liệu tương đương dạng văn bản cho ảnh chứa thông tin.

### Nhóm E: Trang chứa ảnh không đủ điều kiện

Dấu hiệu:
- Trang bị noindex hoặc chặn crawl.
- Canonical trỏ sai.
- Trang trả lỗi hoặc nội dung rỗng.
- Ảnh chỉ được render ở trạng thái không ổn định.

Cách xử lý:
- Sửa indexability của trang nếu trang cần được tìm thấy.
- Chuẩn hóa canonical.
- Sửa lỗi render.
- Đảm bảo ảnh và nội dung xuất hiện ổn định.

## 16. Ví dụ audit một trang sản phẩm

Giả sử trang sản phẩm X200 có ảnh chính, sáu ảnh gallery và hai ảnh hướng dẫn. Đây là tình huống minh họa.

### Dữ liệu ban đầu

| Hạng mục | Phát hiện | Rủi ro |
|---|---|---|
| Ảnh chính | URL nằm trong data-src, src là placeholder | Crawler có thể không phát hiện ảnh thật nếu JS lỗi |
| Gallery | Ảnh chỉ tải khi bấm nút mở gallery | URL ảnh được phát hiện muộn |
| Ảnh hướng dẫn | Dùng CSS background | Thiếu đường ảnh nội dung rõ trong HTML |
| CDN | Một số request trả 403 khi thiếu cookie | Crawler không tải được ảnh |
| Sitemap | Chưa có image sitemap | Thiếu một nguồn khám phá bổ sung |
| Alt | Tất cả ảnh có alt “Máy lọc X200” | Không phân biệt nội dung từng ảnh |

### Kế hoạch sửa

**Ảnh chính**
- Đưa URL ảnh thật vào src.
- Dùng srcset/sizes cho mobile và desktop.
- Khai báo width/height.
- Không lazy-load nếu ảnh là LCP.
- Cân nhắc fetchpriority khi đo chứng minh cần.

**Gallery**
- Đưa URL ảnh vào HTML hoặc đường dẫn có thể khám phá.
- Có thể lazy-load ảnh dưới màn hình đầu tiên bằng loading="lazy".
- Đảm bảo ảnh không phụ thuộc việc bấm mở gallery mới có URL.

**Ảnh hướng dẫn**
- Chuyển ảnh mang thông tin từ background sang img.
- Viết alt mô tả bước hoặc chi tiết thực sự.
- Thêm caption nếu cần.

**CDN**
- Xác định rule cookie/hotlink đang chặn request.
- Cho phép truy cập công khai với ảnh công khai.
- Kiểm tra response 200, Content-Type và URL ổn định.
- Theo dõi log sau triển khai.

**Image sitemap**
- Thêm URL ảnh chính và ảnh gallery quan trọng.
- Kiểm tra XML và URL.
- Gửi sitemap theo quy trình.

### Xác nhận sau sửa

- HTML ban đầu có URL ảnh thật.
- Các URL trong srcset hoạt động.
- Ảnh chính tải sớm.
- Gallery có đường khám phá ổn định.
- CDN không chặn ảnh công khai.
- Image sitemap tải thành công.
- Alt và caption mô tả đúng nội dung.
- Log ghi nhận crawler truy cập thành công.
- Search Console được theo dõi sau khi crawl lại.

Không kết luận ảnh đã index ngay sau khi request trả 200. Việc lập chỉ mục cần được theo dõi riêng.

## 17. Công cụ và lệnh hỗ trợ audit

### Chrome DevTools

Dùng Network:
- Chọn bộ lọc Img.
- Reload trang.
- Xem URL request, status, type và size.
- Mở request để kiểm tra response headers.
- So sánh mobile và desktop.
- Bật Disable cache khi cần kiểm tra tải mới.
- Xem Initiator để biết request đến từ HTML, CSS hay JavaScript.

Dùng Elements:
- Kiểm tra src, srcset, sizes và loading.
- Xem currentSrc.
- Kiểm tra DOM sau render.
- Tìm ảnh có data-src hoặc URL tạm.

### curl

Kiểm tra response:

~~~bash
curl -sS -D - -o /dev/null "https://www.example.com/images/product.webp"
~~~

Theo dõi redirect:

~~~bash
curl -sS -L -o /dev/null -w "status=%{http_code}\nurl=%{url_effective}\nredirects=%{num_redirects}\ntype=%{content_type}\n" "https://www.example.com/images/product.webp"
~~~

Kiểm tra robots.txt:

~~~bash
curl -sS "https://www.example.com/robots.txt"
~~~

Các lệnh này kiểm tra response ở môi trường thực thi. User-Agent mặc định của curl không giống Googlebot; giả lập user-agent chỉ là phép thử cấu hình, không chứng minh request là Googlebot thật hoặc có cùng quyền truy cập.

### Crawler SEO

Một crawler website có thể thu thập:
- URL ảnh trong img.
- srcset.
- Alt text.
- Status code ảnh.
- Kích thước file.
- Ảnh bị thiếu.
- Ảnh lớn.
- Ảnh không có alt.
- Trang chứa ảnh.

Cần bật render JavaScript nếu website phụ thuộc client-side rendering và so sánh với crawl HTML ban đầu. Crawler không thay thế log CDN hoặc kiểm tra chính sách robots.

### Kiểm tra sitemap bằng XML parser

Xác nhận:
- XML well-formed.
- Namespace đúng.
- URL được encode hợp lệ.
- Không có ký tự không escape.
- Các URL ảnh truy cập được.
- Sitemap nằm trong giới hạn kích thước và số URL theo tài liệu hiện hành.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Ảnh quan trọng chỉ nằm trong CSS background | Khó cung cấp ngữ cảnh ảnh nội dung rõ ràng | Dùng img cho ảnh mang thông tin |
| Chỉ có data-src, không có URL thật trong src | Phụ thuộc JavaScript để khám phá | Dùng src thật và lazy loading native |
| Lazy-load ảnh hero | Request LCP có thể bắt đầu muộn | Không lazy-load ảnh đầu trang quan trọng |
| Nghĩ sitemap bảo đảm index | Sitemap chỉ hỗ trợ khám phá | Kiểm tra truy cập, nội dung và dữ liệu sau crawl |
| Chặn toàn bộ thư mục media trong robots.txt | Crawler không tải được ảnh | Rà soát rule theo đường dẫn thực |
| URL ảnh cần cookie | Crawler hoặc người dùng mới bị từ chối | Dùng URL công khai ổn định cho ảnh công khai |
| Signed URL hết hạn | Ảnh trong HTML/sitemap trả 403 | Dùng URL ổn định, không phụ thuộc token ngắn hạn |
| CDN hotlink protection chặn bot | Ảnh không thể tải | Kiểm tra firewall và log CDN |
| Response 200 nhưng Content-Type là text/html | Trả trang lỗi thay vì ảnh | Kiểm tra response body và MIME type |
| Không kiểm tra redirect | Ảnh đi qua chain hoặc đích sai | Dùng URL cuối trực tiếp khi phù hợp |
| Alt lặp cùng một cụm từ | Không phân biệt nội dung từng ảnh | Viết alt theo ngữ cảnh |
| Đặt tên file bằng IMG_0001 | Thiếu ngữ cảnh mô tả | Dùng tên ngắn, cụ thể |
| Chỉ kiểm tra src, bỏ qua srcset | Một biến thể responsive có thể lỗi | Kiểm tra mọi URL nguồn |
| Gallery chỉ tải sau tương tác | Ảnh sâu khó được khám phá | Cung cấp URL và đường dẫn crawl ổn định |
| Dùng URL blob làm URL ảnh lâu dài | URL tạm không ổn định | Dùng URL HTTP/HTTPS công khai |
| Không kiểm tra trang chứa ảnh | Trang bị noindex hoặc canonical sai | Audit cả trang HTML và tài nguyên ảnh |
| Dùng user-agent giả để kết luận Google truy cập được | Không chứng minh crawler thật không bị chặn | Đối chiếu log và phương pháp xác minh crawler |
| Đưa ảnh trang trí và pixel vào sitemap | Sitemap nhiễu và khó quản lý | Chỉ đưa ảnh nội dung quan trọng |
| Không theo dõi log sau sửa | Không biết crawler còn bị chặn không | Theo dõi request và status theo thời gian |

## 19. Quy trình kiểm tra khả năng khám phá URL ảnh và quyền truy cập

**Bước 1: Chọn mẫu URL**

Chọn trang chủ, danh mục, sản phẩm, bài viết, gallery và trang có nội dung tải động. Lấy mẫu trên desktop và mobile.

**Bước 2: Thu thập URL ảnh**

Lấy URL từ HTML source, DOM render, src, srcset, picture, CSS, image sitemap và dữ liệu CMS. Phân loại ảnh nội dung và ảnh trang trí.

**Bước 3: Kiểm tra đường khám phá**

Xác định URL ảnh có trong HTML ban đầu hay chỉ xuất hiện sau JavaScript. Kiểm tra ảnh quan trọng có phụ thuộc click, scroll hoặc trạng thái ứng dụng không.

**Bước 4: Kiểm tra robots và chỉ thị index**

Đọc robots.txt của host chứa ảnh. Kiểm tra X-Robots-Tag và các chính sách truy cập. Không nhầm robots với cơ chế bảo mật.

**Bước 5: Kiểm tra HTTP**

Gửi GET tới URL ảnh. Ghi status, Location, Content-Type, kích thước và thời gian phản hồi. Mở ảnh để xác nhận nội dung thực.

**Bước 6: Kiểm tra CDN và quyền truy cập**

Đối chiếu request bị 403/429/5xx với log. Kiểm tra cookie, Referer, signed URL, token, firewall và cache.

**Bước 7: Kiểm tra ngữ cảnh**

Đối chiếu tên file, alt, caption, nội dung xung quanh và ảnh thực tế. Sửa dữ liệu mô tả sai hoặc thiếu.

**Bước 8: Kiểm tra image sitemap**

Xác nhận ảnh quan trọng có trong sitemap khi cần, XML hợp lệ và URL ảnh truy cập được.

**Bước 9: Sửa theo nguyên nhân gốc**

Sửa nguồn URL trong CMS hoặc template, quy tắc CDN, robots, response header hoặc cấu trúc HTML. Không chỉ thay một URL đơn lẻ nếu lỗi nằm ở template.

**Bước 10: Crawl và theo dõi lại**

Crawl lại trang, kiểm tra log, Search Console và hiệu suất tìm kiếm hình ảnh sau khi crawler có thời gian xử lý.

~~~mermaid
flowchart TD
    A["Lấy URL trang và ảnh"] --> B["Tìm URL trong HTML, DOM, srcset và sitemap"]
    B --> C{"Crawler có khám phá URL?"}
    C -- "Không" --> D["Sửa HTML, render hoặc image sitemap"]
    C -- "Có" --> E["Kiểm tra robots và quyền truy cập"]
    E --> F{"Request ảnh thành công?"}
    F -- "Không" --> G["Sửa status, CDN, token hoặc firewall"]
    F -- "Có" --> H["Kiểm tra Content-Type và nội dung ảnh"]
    H --> I["Đối chiếu alt, tên file và ngữ cảnh"]
    I --> J["Crawl lại và theo dõi Search Console"]
~~~

## 20. Checklist nghiệm thu

### Khám phá URL

- [ ] Ảnh nội dung dùng phần tử img trong HTML.
- [ ] Thuộc tính src chứa URL ảnh thật và ổn định.
- [ ] Mọi URL trong srcset đều được kiểm tra.
- [ ] picture có fallback hợp lệ.
- [ ] Ảnh quan trọng không chỉ nằm trong CSS background.
- [ ] Ảnh không phụ thuộc thao tác click để URL xuất hiện.
- [ ] Lazy loading dùng cách có thể kiểm tra và không làm mất URL.
- [ ] HTML ban đầu và DOM render đã được đối chiếu.
- [ ] Gallery và nội dung sâu có đường khám phá ổn định.
- [ ] Image sitemap được dùng khi cần và XML hợp lệ.

### Quyền truy cập

- [ ] Robots.txt không chặn nhầm ảnh cần crawl.
- [ ] URL ảnh công khai không yêu cầu đăng nhập hoặc cookie riêng.
- [ ] Không có signed URL hết hạn trong HTML hoặc sitemap.
- [ ] CDN và firewall không chặn crawler hợp lệ ngoài ý muốn.
- [ ] Không có rate limit gây lỗi tải ảnh.
- [ ] URL trả response phù hợp.
- [ ] Redirect kết thúc ở ảnh đúng và không có chain không cần thiết.
- [ ] Content-Type phù hợp với định dạng.
- [ ] Response body thực sự là ảnh và giải mã được.
- [ ] X-Robots-Tag không chứa chỉ thị ngoài ý muốn.
- [ ] TLS và host ảnh hoạt động ổn định.

### Ngữ cảnh ảnh

- [ ] Tên file mô tả nội dung.
- [ ] Alt text đúng mục đích và không nhồi từ khóa.
- [ ] Ảnh trang trí dùng alt rỗng khi phù hợp.
- [ ] Caption được thêm khi hữu ích.
- [ ] Ảnh nằm gần nội dung liên quan.
- [ ] Ảnh có kích thước và chất lượng phù hợp.
- [ ] Chữ hoặc dữ liệu quan trọng trong ảnh có nội dung văn bản thay thế.

### Theo dõi và kiểm thử

- [ ] Đã kiểm tra Network và DOM trên desktop/mobile.
- [ ] Đã kiểm tra response bằng GET.
- [ ] Đã crawl ảnh theo từng template.
- [ ] Đã đối chiếu log CDN/server với request crawler.
- [ ] Đã xác minh crawler theo hướng dẫn chính thức khi cần.
- [ ] Đã kiểm tra sitemap trong Search Console.
- [ ] Đã theo dõi Search Console Performance với loại tìm kiếm Images khi có dữ liệu.
- [ ] Đã crawl lại sau khi sửa.
- [ ] Đã ghi lỗi theo URL, template và nguyên nhân.
- [ ] Đã kiểm tra lại sau thay đổi CMS, CDN hoặc lazy-loading.

## Kết luận

Khả năng SEO hình ảnh bắt đầu từ một URL có thể được khám phá và tải ổn định. Với ảnh nội dung, hãy cung cấp URL trong HTML bằng img, kiểm tra src và mọi biến thể srcset, tránh phụ thuộc hoàn toàn vào CSS background hoặc JavaScript chỉ chạy sau tương tác. Image sitemap có thể bổ sung đường khám phá cho ảnh khó tìm thấy, nhưng không thay thế HTML tốt và không bảo đảm lập chỉ mục.

Tiếp theo, kiểm tra quyền truy cập ở cấp tài nguyên: robots.txt, HTTP status, Content-Type, redirect, CDN, hotlink protection, firewall và URL ký số. Sau khi xác nhận ảnh tải được, hoàn thiện ngữ cảnh bằng tên tệp, alt, caption và nội dung xung quanh. Dùng DevTools, curl, crawler, server log và Search Console để xác định lỗi, sửa nguyên nhân ở template hoặc hạ tầng, rồi đo lại sau khi crawler có thời gian xử lý. Một ảnh hiển thị trong trình duyệt chỉ là bước đầu; cần xác minh riêng việc khám phá, truy cập và khả năng được lập chỉ mục.
