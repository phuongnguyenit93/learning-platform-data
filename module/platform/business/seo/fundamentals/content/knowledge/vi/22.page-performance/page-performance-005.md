# Tối ưu hình ảnh, font, CSS và JavaScript theo bằng chứng đo lường

Tối ưu hiệu năng trang cần bắt đầu từ dữ liệu cho biết người dùng đang gặp vấn đề ở đâu. Một trang tải chậm có thể do ảnh hero quá lớn, font khiến văn bản xuất hiện muộn, CSS chặn lần hiển thị đầu tiên, JavaScript làm luồng chính bận hoặc máy chủ phản hồi chậm. Nếu chỉ nén tất cả ảnh, gộp mọi tệp hoặc thêm thuộc tính tải bất đồng bộ mà không đo, nhóm phát triển có thể tốn công nhưng không cải thiện trải nghiệm thực tế.

Quy trình đúng là đo trước, xác định tài nguyên hoặc tác vụ gây chậm, chọn thay đổi phù hợp, rồi đo lại trên cùng điều kiện. Cần kết hợp dữ liệu thực tế từ người dùng (field data) với kiểm tra có kiểm soát trong phòng thử nghiệm (lab data). Field data cho biết trải nghiệm của người dùng trên thiết bị, mạng và vị trí khác nhau; lab data giúp tái hiện và tìm nguyên nhân trong waterfall, trace và profiler.

Bài học này hướng dẫn dùng Core Web Vitals và các chỉ số tải trang, đọc waterfall, tối ưu hình ảnh, font, CSS và JavaScript theo bằng chứng, đặt performance budget, kiểm tra ảnh hưởng tới khả năng render và SEO, đồng thời xây dựng quy trình đo lường sau mỗi lần triển khai.

## 1. Bắt đầu từ bằng chứng đo lường

Tối ưu hiệu năng không nên bắt đầu bằng danh sách mẹo. Trước hết cần xác định trang nào chậm, người dùng nào bị ảnh hưởng, giai đoạn nào gây chậm và chỉ số nào cần cải thiện.

### Field data và lab data trả lời hai câu hỏi khác nhau

**Field data** là dữ liệu hiệu năng thu thập từ trải nghiệm thực tế của người dùng. Nó phản ánh nhiều loại thiết bị, trình duyệt, mạng, vị trí địa lý và hành vi khác nhau. CrUX (Chrome User Experience Report), dữ liệu trong PageSpeed Insights và hệ thống Real User Monitoring (RUM) có thể cung cấp góc nhìn field tùy phạm vi dữ liệu.

**Lab data** là kết quả đo trong môi trường kiểm thử có cấu hình xác định, chẳng hạn Lighthouse hoặc WebPageTest. Lab data giúp tái hiện một lần tải, xem tài nguyên nào chặn render, kiểm tra kích thước ảnh và phân tích tác vụ JavaScript.

| Loại dữ liệu | Dùng để trả lời | Giới hạn |
|---|---|---|
| Field data | Người dùng thực tế đang trải nghiệm thế nào? | Có thể không có đủ dữ liệu cho URL mới hoặc lượng truy cập thấp |
| Lab data | Điều gì gây chậm trong lần kiểm thử này? | Môi trường mô phỏng không đại diện mọi người dùng |
| RUM nội bộ | Nhóm thiết bị, trang hoặc hành trình nào đang gặp vấn đề? | Phụ thuộc cách thu thập, lấy mẫu và bảo vệ dữ liệu |
| Server log/APM | Máy chủ và backend xử lý request ra sao? | Không phản ánh đầy đủ thời gian render ở trình duyệt |

Không dùng một điểm Lighthouse đơn lẻ để kết luận trải nghiệm của toàn bộ người dùng. Ngược lại, field data báo LCP kém cũng chưa chỉ ra chính xác ảnh, CSS, JavaScript hay máy chủ là nguyên nhân. Cần dùng lab để điều tra và field data để xác nhận tác động thực tế.

### Chọn trang đại diện

Không cần đo mọi URL ngay từ đầu. Hãy chọn mẫu đại diện cho các template quan trọng:
- Trang chủ.
- Trang danh mục hoặc kết quả tìm kiếm nội bộ.
- Trang sản phẩm.
- Bài viết hoặc trang kiến thức.
- Trang có biểu mẫu hoặc quy trình chuyển đổi.
- Trang có nhiều ảnh, bộ lọc hoặc nội dung tương tác.

Một lỗi ở template có thể ảnh hưởng hàng trăm URL. Ưu tiên tìm nguyên nhân ở cấp template trước khi sửa thủ công từng trang.

### Ghi nhận điều kiện kiểm thử

Để so sánh có ý nghĩa, ghi:
- URL và template.
- Thiết bị mô phỏng hoặc thiết bị thật.
- Loại mạng và giới hạn băng thông.
- Vị trí kiểm thử.
- Trình duyệt và phiên bản.
- Trạng thái cache.
- Số lần chạy và cách tổng hợp kết quả.
- Thời điểm triển khai phiên bản.
- Chỉ số field tương ứng và khoảng thời gian dữ liệu.

Kết quả có thể dao động giữa các lần chạy do cache, quảng cáo, nội dung động, tải máy chủ và mạng. Dùng nhiều lần đo và so sánh phân vị phù hợp thay vì chọn lần tốt nhất.

## 2. Hiểu các chỉ số hiệu năng quan trọng

Core Web Vitals tập trung vào trải nghiệm tải, khả năng phản hồi và độ ổn định hình ảnh. Chúng giúp xác định mục tiêu người dùng cảm nhận được, thay vì chỉ tối ưu một con số kỹ thuật.

### Largest Contentful Paint (LCP)

LCP đo thời điểm phần tử nội dung lớn nhất trong vùng nhìn thấy ban đầu được hiển thị. Phần tử đó thường là ảnh hero, ảnh sản phẩm, poster video hoặc khối văn bản lớn.

Ngưỡng đánh giá phổ biến:
- Tốt: không quá 2,5 giây.
- Cần cải thiện: trên 2,5 giây đến 4 giây.
- Kém: trên 4 giây.

LCP có thể chịu ảnh hưởng từ:
- Thời gian phản hồi máy chủ (TTFB).
- Thời gian phát hiện tài nguyên LCP.
- Thời gian tải tài nguyên.
- Thời gian giải mã ảnh hoặc font.
- Thời gian render phần tử.

Nếu ảnh hero xuất hiện muộn, hãy kiểm tra nó có được phát hiện trong HTML sớm không, có bị lazy-load không, có tải đúng kích thước không và có bị CSS/JavaScript trì hoãn không.

### Interaction to Next Paint (INP)

INP đo độ trễ tương tác của người dùng trong suốt phiên truy cập, dựa trên các tương tác đủ điều kiện và độ trễ hiển thị phản hồi. Nó thay thế First Input Delay (FID) làm Core Web Vital từ năm 2024.

Ngưỡng đánh giá phổ biến:
- Tốt: không quá 200 mili giây.
- Cần cải thiện: trên 200 đến 500 mili giây.
- Kém: trên 500 mili giây.

INP có thể xấu khi:
- Event handler chạy quá lâu.
- JavaScript đồng bộ tính toán lớn trên main thread.
- Framework render lại quá nhiều component.
- Tác vụ bên thứ ba chiếm luồng chính.
- Giao diện phản hồi muộn sau click, nhập hoặc chọn bộ lọc.

Để cải thiện INP, cần đo tương tác thực tế, xác định phần xử lý trước phản hồi, tách tác vụ dài và giảm công việc không cần thiết trên main thread.

### Cumulative Layout Shift (CLS)

CLS đo mức độ dịch chuyển bố cục không mong muốn trong vòng đời trang. Các nguyên nhân thường gặp:
- Ảnh không khai báo kích thước.
- Quảng cáo hoặc nội dung nhúng chèn thêm không gian sau khi tải.
- Font thay thế làm thay đổi kích thước chữ và dòng.
- Banner xuất hiện đẩy nội dung xuống.
- Thành phần giao diện được thêm vào phía trên nội dung hiện tại.

Ngưỡng đánh giá phổ biến:
- Tốt: không quá 0,1.
- Cần cải thiện: trên 0,1 đến 0,25.
- Kém: trên 0,25.

CLS được tính từ các cụm dịch chuyển bố cục trong một cửa sổ phiên, không đơn giản là tổng mọi chuyển động trong toàn bộ thời gian mở trang. Cần phân tích layout shift và nguồn phần tử gây dịch chuyển.

### Các chỉ số chẩn đoán khác

| Chỉ số | Ý nghĩa | Dùng để điều tra |
|---|---|---|
| Time to First Byte (TTFB) | Thời gian tới byte phản hồi đầu tiên | Máy chủ, CDN, DNS, TLS và backend |
| First Contentful Paint (FCP) | Thời điểm nội dung đầu tiên được vẽ | Khả năng bắt đầu render |
| Speed Index | Mức độ nội dung hiển thị theo thời gian trong lab | Tiến độ hiển thị tổng thể |
| Total Blocking Time (TBT) | Tổng thời gian main thread bị chặn vượt ngưỡng trong lab | Tác vụ JavaScript dài |
| Resource load duration | Thời gian tải một tài nguyên | Kích thước, mạng, ưu tiên và cache |
| Long tasks | Tác vụ main thread kéo dài | JavaScript và xử lý giao diện |

TBT hữu ích để điều tra JavaScript trong lab, nhưng không phải chỉ số Core Web Vital. Không dùng TBT thay cho INP trong báo cáo field.

## 3. Đọc waterfall để tìm tài nguyên gây chậm

Waterfall cho biết từng request bắt đầu, chờ, tải và hoàn tất vào thời điểm nào. Nó giúp xác định tài nguyên nào chặn tài nguyên khác hoặc được phát hiện quá muộn.

### Các giai đoạn thường gặp

Một request có thể trải qua:
- Queueing hoặc Stalled: chờ trình duyệt cấp kết nối hoặc tài nguyên.
- DNS lookup: phân giải tên miền.
- Initial connection và TLS: thiết lập kết nối bảo mật.
- Waiting/TTFB: chờ byte đầu tiên từ máy chủ.
- Content download: tải dữ liệu phản hồi.

Tên giai đoạn có thể khác giữa công cụ. Điều quan trọng là xác định phần nào chiếm thời gian lớn và request có được bắt đầu đúng lúc hay không.

### Tìm tài nguyên LCP

Trong Chrome DevTools Performance hoặc Lighthouse:
1. Xác định phần tử LCP.
2. Xem URL ảnh hoặc nội dung tương ứng.
3. Tìm request trong Network waterfall.
4. Kiểm tra thời điểm phát hiện và bắt đầu tải.
5. Xem kích thước truyền tải, định dạng và cache.
6. Kiểm tra tài nguyên có bị tải qua JavaScript sau khi trang khởi chạy không.

Nếu ảnh LCP chỉ được tạo sau khi JavaScript chạy, trình duyệt có thể phát hiện ảnh muộn. Đưa URL ảnh quan trọng vào HTML ban đầu hoặc dùng cơ chế preload có chủ đích có thể giúp cải thiện thời điểm phát hiện.

### Nhận diện CSS chặn render

CSS trong head có thể chặn trình duyệt vẽ trang cho tới khi stylesheet cần thiết được tải và xử lý. Trong waterfall, tìm stylesheet được tải sớm nhưng mất nhiều thời gian hoặc kéo theo các tài nguyên khác.

Không phải mọi CSS đều cần tải trước khi hiển thị nội dung đầu tiên. Hãy xác định CSS thực sự cần cho phần trên màn hình, sau đó tách hoặc trì hoãn phần còn lại một cách an toàn.

### Nhận diện JavaScript chặn main thread

Trong Performance trace:
- Tìm long tasks trên main thread.
- Mở call tree hoặc bottom-up.
- Xem script và hàm chiếm thời gian.
- Phân biệt parse/compile, execution, style recalculation, layout và paint.
- Gắn hoạt động với tương tác gây ra độ trễ.

Một tệp JavaScript nhỏ vẫn có thể gây INP xấu nếu thực hiện công việc nặng khi người dùng click. Một bundle lớn nhưng được tải sau tương tác có thể không ảnh hưởng LCP nhưng vẫn ảnh hưởng INP hoặc trải nghiệm sau đó.

## 4. Tối ưu hình ảnh theo dữ liệu thực tế

Ảnh thường chiếm phần lớn byte tải xuống của trang, đặc biệt ở trang sản phẩm, danh mục và bài viết có nhiều hình minh họa. Tối ưu ảnh cần giảm dữ liệu truyền tải, giải mã và thời gian hiển thị mà vẫn giữ chất lượng phù hợp.

### Đo ảnh nào đang gây tác động

Kiểm tra:
- Ảnh LCP hoặc ảnh hero.
- Ảnh sản phẩm đầu tiên trong vùng nhìn thấy.
- Ảnh được tải dù nằm ngoài màn hình.
- Ảnh có kích thước tệp lớn so với kích thước hiển thị.
- Ảnh được tải nhiều lần ở các kích thước khác nhau.
- Ảnh nền CSS không được phát hiện sớm.
- Ảnh được tải từ domain bên thứ ba có kết nối chậm.

Không bắt đầu bằng cách nén mọi ảnh ở mức chất lượng thấp. Xác định ảnh có tác động trước và chọn mức tối ưu phù hợp.

### Chọn định dạng ảnh

- **AVIF:** thường cho khả năng nén tốt với ảnh chụp và hình ảnh phức tạp; cần kiểm tra chất lượng và khả năng hỗ trợ trình duyệt mục tiêu.
- **WebP:** định dạng phổ biến, hỗ trợ nén lossy và lossless.
- **JPEG:** vẫn hữu ích cho ảnh chụp khi hệ thống cũ hoặc quy trình cần tương thích.
- **PNG:** phù hợp với ảnh cần lossless hoặc trong suốt, nhưng thường nặng hơn với ảnh chụp.
- **SVG:** phù hợp với logo, icon và hình vector; cần tối ưu markup và tránh SVG phức tạp không cần thiết.

Không chuyển mọi ảnh sang một định dạng duy nhất mà bỏ qua nội dung, chất lượng và yêu cầu tương thích.

### Tạo nhiều kích thước phù hợp

Không gửi ảnh rộng 2400 pixel cho vùng hiển thị chỉ 360 pixel trên điện thoại. Tạo các biến thể theo kích thước hiển thị thực tế, sau đó dùng srcset và sizes:

~~~html
<img
  src="/images/product-800.webp"
  srcset="
    /images/product-400.webp 400w,
    /images/product-800.webp 800w,
    /images/product-1200.webp 1200w
  "
  sizes="(max-width: 600px) 100vw, 50vw"
  width="800"
  height="800"
  alt="Máy lọc không khí màu trắng">
~~~

Trình duyệt có thể chọn tài nguyên phù hợp theo viewport và mật độ điểm ảnh. Giá trị sizes cần phản ánh layout thực tế; khai báo sai có thể khiến trình duyệt tải ảnh quá lớn.

### Dùng picture khi cần chọn định dạng hoặc art direction

~~~html
<picture>
  <source
    type="image/avif"
    srcset="/images/hero-800.avif 800w, /images/hero-1400.avif 1400w"
    sizes="100vw">
  <source
    type="image/webp"
    srcset="/images/hero-800.webp 800w, /images/hero-1400.webp 1400w"
    sizes="100vw">
  <img
    src="/images/hero-1400.jpg"
    width="1400"
    height="700"
    alt="Không gian phòng khách có máy lọc không khí">
</picture>
~~~

Có thể dùng picture để phục vụ crop khác nhau trên mobile và desktop nếu bố cục cần art direction. Đừng tạo nhiều source phức tạp nếu chỉ cần srcset.

### Khai báo width và height

Khai báo kích thước nội tại hoặc tỷ lệ khung hình giúp trình duyệt dành sẵn không gian trước khi ảnh tải:

~~~html
<img
  src="/images/hero.webp"
  width="1600"
  height="800"
  alt="Không gian trưng bày sản phẩm">
~~~

CSS responsive vẫn có thể dùng max-width: 100%; height: auto;. Điều quan trọng là trình duyệt biết tỷ lệ để tránh layout shift.

### Lazy-load ảnh dưới màn hình đầu tiên

Ảnh chưa cần hiển thị ngay có thể dùng:

~~~html
<img
  src="/images/review-01.webp"
  width="640"
  height="480"
  loading="lazy"
  alt="Khách hàng sử dụng sản phẩm">
~~~

Không lazy-load ảnh LCP hoặc ảnh hero quan trọng trong vùng nhìn thấy đầu tiên. Nếu ảnh LCP bị đặt loading="lazy", trình duyệt có thể trì hoãn request và làm LCP xấu đi.

### Ưu tiên ảnh LCP khi có bằng chứng

Nếu ảnh hero là phần tử LCP và bị phát hiện muộn, có thể dùng:

~~~html
<img
  src="/images/hero.webp"
  width="1600"
  height="800"
  fetchpriority="high"
  alt="Không gian phòng khách">
~~~

fetchpriority="high" chỉ nên áp dụng cho tài nguyên thực sự quan trọng, thường là một ảnh LCP. Đặt mức ưu tiên cao cho nhiều ảnh sẽ làm giảm hiệu quả phân bổ băng thông.

Nếu ảnh nền CSS là LCP và bị phát hiện muộn, có thể cân nhắc preload:

~~~html
<link
  rel="preload"
  as="image"
  href="/images/hero.webp"
  fetchpriority="high">
~~~

Preload cần trỏ đúng tài nguyên và biến thể được dùng. Preload sai hoặc quá nhiều có thể cạnh tranh với CSS, font và ảnh quan trọng khác.

### Dùng CDN hoặc dịch vụ ảnh

CDN ảnh có thể tự động:
- Chuyển đổi định dạng theo trình duyệt.
- Tạo kích thước theo viewport.
- Nén theo chất lượng.
- Cache ở edge.
- Phục vụ crop hoặc thumbnail.

Cần kiểm tra URL biến thể có ổn định, cache header đúng và không tạo vô hạn URL khác nhau do tham số tùy tiện. Ảnh cần có kích thước, tỷ lệ và nội dung phù hợp với giao diện.

## 5. Tối ưu font để văn bản xuất hiện nhanh và ổn định

Font ảnh hưởng tới tốc độ hiển thị chữ, kích thước dòng và sự ổn định bố cục. Font web quá lớn hoặc được tải quá muộn có thể làm văn bản xuất hiện chậm và gây thay đổi layout khi font thay thế được áp dụng.

### Đo font có thực sự cần tối ưu không

Kiểm tra:
- Font nào được tải trong waterfall.
- Kích thước từng tệp.
- Có tải nhiều weight không cần thiết không.
- Font nào được dùng ở phần đầu trang.
- Font có nằm trên đường critical rendering không.
- Có layout shift khi font tải xong không.
- Trang có tải font từ nhiều domain không.

Không preload mọi font. Hãy xác định font cần cho nội dung đầu tiên và các weight thực sự được dùng.

### Dùng WOFF2

WOFF2 thường có kích thước nhỏ và được hỗ trợ rộng rãi trên trình duyệt hiện đại. Nếu hệ thống có font TTF hoặc OTF, có thể chuyển sang WOFF2 bằng quy trình build phù hợp và kiểm tra glyph, dấu tiếng Việt, weight cùng license.

### Chỉ tải các weight cần thiết

Nếu giao diện chỉ dùng regular và bold, không tải hàng loạt 100, 200, 300 đến 900 dưới dạng file riêng. Có thể cân nhắc variable font nếu phù hợp, nhưng kiểm tra kích thước thực và cách trình duyệt tải.

### Subset font có kiểm soát

Subset giúp loại bỏ glyph không cần thiết. Với website tiếng Việt, cần giữ đầy đủ:
- Chữ cái Latin cơ bản.
- Dấu tiếng Việt và các tổ hợp dấu cần dùng.
- Dấu câu và ký hiệu.
- Ký tự của các ngôn ngữ website hỗ trợ.
- Glyph cần cho nội dung động.

Subset sai có thể khiến ký tự bị fallback sang font khác, tạo thay đổi độ rộng và kiểu chữ.

### Khai báo font-face và font-display

~~~css
@font-face {
  font-family: "Site Sans";
  src: url("/fonts/site-sans-regular.woff2") format("woff2");
  font-style: normal;
  font-weight: 400;
  font-display: swap;
}
~~~

font-display: swap cho phép hiển thị font thay thế trong lúc font web tải, sau đó đổi sang font chính. Điều này giúp văn bản xuất hiện sớm hơn nhưng có thể gây layout shift nếu hai font có metric khác nhau.

font-display: optional có thể tránh thay font muộn trong một số trường hợp, nhưng người dùng có thể tiếp tục thấy fallback trong lần tải hiện tại. Chọn theo yêu cầu nhận diện thương hiệu và bằng chứng trải nghiệm.

### Chọn fallback có metric tương đồng

~~~css
body {
  font-family: "Site Sans", Arial, sans-serif;
}
~~~

Fallback nên có hình dáng và kích thước ký tự tương đối gần font chính. Có thể dùng font metric overrides như size-adjust, ascent-override, descent-override và line-gap-override nếu quy trình đã đo và kiểm thử tương thích.

Mục tiêu là giảm thay đổi chiều cao dòng và độ rộng văn bản khi font web thay thế fallback.

### Preload font chỉ khi thực sự cần

~~~html
<link
  rel="preload"
  href="/fonts/site-sans-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
~~~

Chỉ preload font cần cho nội dung đầu tiên, thường là một font chính và một weight thiết yếu nếu được chứng minh. Font preload cần khớp URL và CORS mode của request thực tế; nếu không, trình duyệt có thể tải lại cùng font.

Không preload tất cả weight hoặc font chỉ dùng ở phần dưới trang.

### Hạn chế font bên thứ ba

Font từ bên thứ ba có thể thêm DNS lookup, kết nối TLS và phụ thuộc vào máy chủ ngoài. Nếu có thể, tự lưu trữ font có license phù hợp, dùng cache dài hạn và kiểm soát phiên bản. Nếu vẫn dùng dịch vụ ngoài, đo tác động thực tế và không để font bên ngoài làm chậm nội dung quan trọng.

## 6. Tối ưu CSS và đường render ban đầu

CSS có thể chặn render vì trình duyệt cần biết style trước khi vẽ nội dung. Một stylesheet lớn hoặc nhiều CSS không cần thiết có thể kéo dài thời điểm nội dung đầu tiên xuất hiện.

### Xác định CSS chặn render

Dùng Network waterfall và Lighthouse để xem:
- Stylesheet nào được tải sớm.
- Tệp nào có kích thước lớn.
- CSS nào được dùng trong viewport đầu tiên.
- Có @import tạo chuỗi request không.
- Có stylesheet bên thứ ba không cần cho phần đầu trang không.

Không xóa CSS chỉ dựa vào một lần crawl nếu các class được tạo động hoặc xuất hiện sau tương tác.

### Tách critical CSS

Critical CSS là phần style cần để hiển thị nội dung ban đầu trong viewport. Có thể:
- Giữ CSS cần thiết cho header, hero và nội dung đầu tiên.
- Inline một phần nhỏ nếu lợi ích đo được.
- Tải stylesheet còn lại theo cách không chặn render khi phù hợp.
- Tránh tạo critical CSS quá lớn hoặc khác nhau không kiểm soát giữa các template.

Ví dụ minh họa phần style nhỏ cho khung đầu trang:

~~~html
<style>
  body { margin: 0; font-family: Arial, sans-serif; }
  .hero { min-height: 24rem; }
  .site-header { display: flex; align-items: center; }
</style>
<link rel="stylesheet" href="/css/site.css">
~~~

Đây chỉ là minh họa. Critical CSS thực tế phải lấy từ style cần thiết của trang và được kiểm tra với responsive, trạng thái đăng nhập và các template.

### Loại bỏ CSS không dùng

Dùng coverage trong DevTools hoặc công cụ build để xác định CSS không được dùng trong trang được kiểm thử. Sau đó:
- Xác định stylesheet thuộc component nào.
- Kiểm tra các trạng thái tương tác.
- Kiểm tra trang khác dùng chung bundle.
- Loại bỏ hoặc tách CSS không cần thiết.
- Chạy lại visual regression và kiểm tra responsive.

CSS không được dùng trong lần tải ban đầu có thể được sử dụng khi mở menu, modal hoặc bộ lọc. Không xóa chỉ vì coverage đánh dấu đỏ trong một trạng thái.

### Chia CSS theo route hoặc component

Nếu toàn website tải một stylesheet khổng lồ, có thể tách theo template hoặc route. Cần tránh quá nhiều tệp nhỏ tạo thêm request và overhead. HTTP/2 hoặc HTTP/3 giảm một số chi phí kết nối nhưng không khiến kích thước, parse và style calculation trở nên miễn phí.

### Tránh @import tạo chuỗi tải

Ví dụ:

~~~css
@import url("/css/base.css");
@import url("/css/components.css");
~~~

Các import có thể tạo thêm bước phát hiện và phụ thuộc tải. Ưu tiên để build system tạo stylesheet có thứ tự rõ hoặc dùng link stylesheet trực tiếp khi cần.

### Minify và nén truyền tải

Minify loại bỏ khoảng trắng và ký tự không cần thiết; Brotli hoặc gzip giảm dữ liệu truyền tải. Đây là tối ưu hữu ích nhưng không thay thế việc giảm CSS không dùng. Một file nhỏ hơn vẫn có thể gây render blocking hoặc style recalculation tốn thời gian.

### Giảm chi phí layout và paint

CSS phức tạp có thể làm tăng tính toán style, layout và paint. Kiểm tra:
- Selector quá phức tạp trong phần tử lặp lớn.
- Shadow hoặc filter nặng.
- Animation gây layout liên tục.
- Đo kích thước và ghi DOM xen kẽ trong script.
- DOM quá sâu hoặc quá nhiều node.
- Thay đổi thuộc tính kích hoạt layout như width, height, top, left trong animation.

Ưu tiên transform và opacity cho animation khi phù hợp, nhưng vẫn đo trên thiết bị mục tiêu.

## 7. Tối ưu JavaScript theo tác động lên main thread

JavaScript có thể làm chậm tải trang, trì hoãn nội dung hoặc khiến tương tác phản hồi muộn. Cần xác định script nào được tải, khi nào chạy và công việc nào thực sự cần trên main thread.

### Đo bundle và tác vụ

Dùng:
- Network để xem kích thước JavaScript truyền tải.
- Coverage để tìm code không dùng trong lần kiểm thử.
- Performance trace để tìm long tasks.
- Bottom-up và call tree để tìm hàm chiếm thời gian.
- INP/RUM để biết tương tác thực tế nào bị chậm.
- Source map để truy về module hoặc component.

Phân biệt thời gian tải file với thời gian parse, compile và execute. Một bundle có thể tải nhanh nhưng vẫn chiếm main thread lâu.

### Dùng defer cho script không cần chạy trước khi parse HTML hoàn tất

~~~html
<script src="/js/site.js" defer></script>
~~~

defer tải script song song với HTML và thực thi sau khi HTML được parse, theo thứ tự tài liệu đối với các script defer thông thường. Nó phù hợp với nhiều script cần DOM và cần giữ thứ tự.

### Dùng async cho script độc lập

~~~html
<script src="https://analytics.example.net/tag.js" async></script>
~~~

async cho phép tải song song và thực thi ngay khi tải xong, không bảo đảm thứ tự giữa nhiều script async. Chỉ dùng khi script độc lập và việc chạy sớm không phá vỡ phụ thuộc.

### Dùng module và chia code

JavaScript module có cơ chế defer mặc định cho script module thông thường. Dynamic import có thể tải tính năng khi người dùng cần:

~~~javascript
button.addEventListener("click", async () => {
  const module = await import("./product-gallery.js");
  module.openGallery();
});
~~~

Cách này phù hợp với gallery, biểu đồ, bản đồ hoặc widget ít dùng ở lần tải đầu. Cần bảo đảm phần tương tác thiết yếu không bị trễ quá mức khi người dùng click lần đầu.

### Code splitting theo route và tính năng

Tách bundle để trang không tải code của tính năng không sử dụng. Ví dụ trang bài viết không cần tải toàn bộ mã cấu hình checkout. Cần đo:
- Kích thước bundle ban đầu.
- Số request chunk.
- Thời điểm tải chunk.
- Tác động tới tương tác đầu tiên.
- Chi phí tải trùng giữa các route.

Không chia quá nhỏ đến mức mỗi tương tác tạo nhiều request và overhead không cần thiết.

### Loại bỏ JavaScript không dùng

Kiểm tra dependency và bundle analyzer để tìm:
- Thư viện lớn chỉ dùng một hàm nhỏ.
- Polyfill không cần cho tập trình duyệt hỗ trợ.
- Component trùng chức năng.
- Mã debug hoặc thư viện phát triển lọt vào production.
- Module chỉ dùng ở route khác.
- SDK bên thứ ba tải toàn site dù chỉ một trang cần.

Tree shaking chỉ hiệu quả khi module và build cấu hình hỗ trợ. Kiểm tra bundle thực tế thay vì giả định build tool đã loại hết mã không dùng.

## 8. Cải thiện INP bằng cách chia nhỏ tác vụ

INP thường chịu ảnh hưởng bởi công việc chạy khi người dùng tương tác. Một event handler có thể đọc dữ liệu lớn, lọc hàng nghìn sản phẩm, cập nhật nhiều component và tính toán lại layout trong cùng một tác vụ.

### Ba phần của độ trễ tương tác

Có thể phân tích tương tác theo:
- Input delay: thời gian chờ trước khi event handler bắt đầu.
- Processing duration: thời gian chạy event handler và callback.
- Presentation delay: thời gian trình duyệt cần để cập nhật và vẽ phản hồi.

Tối ưu đúng phần gây chậm sẽ hiệu quả hơn thêm một thư viện hoặc thay toàn bộ framework.

### Chia nhỏ tác vụ dài

Không chạy một vòng lặp tính toán lớn đồng bộ nếu có thể chia thành các phần nhỏ và nhường main thread giữa các phần.

Ví dụ minh họa:

~~~javascript
function processInChunks(items, chunkSize, processItem, done) {
  let index = 0;

  function runChunk() {
    const end = Math.min(index + chunkSize, items.length);

    while (index < end) {
      processItem(items[index]);
      index += 1;
    }

    if (index < items.length) {
      setTimeout(runChunk, 0);
    } else {
      done();
    }
  }

  runChunk();
}
~~~

Ví dụ đơn giản này chỉ phù hợp với công việc có thể chia thành các phần độc lập. Cần đo để chọn chunk size; setTimeout không bảo đảm thời điểm chạy chính xác và có thể thêm overhead nếu chia quá nhỏ.

### Ưu tiên phản hồi giao diện

Khi người dùng click:
1. Cập nhật trạng thái giao diện tối thiểu để thể hiện hành động đã nhận.
2. Chạy công việc cần thiết.
3. Chia nhỏ hoặc trì hoãn công việc không cấp thiết.
4. Cập nhật kết quả khi sẵn sàng.

Không hiển thị trạng thái thành công giả khi thao tác chưa được xác nhận. Với tác vụ mạng, dùng loading state rõ ràng và xử lý lỗi.

### Tránh layout thrashing

Layout thrashing xảy ra khi script liên tục đọc kích thước layout rồi ghi style làm trình duyệt phải tính lại nhiều lần.

Nên:
- Gom các thao tác đọc layout.
- Sau đó gom thao tác ghi style.
- Tránh đọc offsetHeight sau mỗi lần thay đổi style.
- Dùng ResizeObserver hoặc IntersectionObserver khi phù hợp.
- Giảm số phần tử cần cập nhật.

### Web Worker cho tính toán nặng

Web Worker có thể chuyển công việc tính toán độc lập khỏi main thread. Worker không trực tiếp thao tác DOM; dữ liệu phải được gửi qua message. Có overhead khởi tạo và structured cloning, vì vậy chỉ dùng khi công việc đủ nặng để lợi ích vượt chi phí truyền dữ liệu.

### Kiểm soát thư viện bên thứ ba

Chat widget, quảng cáo, A/B testing, heatmap và analytics có thể thêm request, script parse và long task. Kiểm tra:
- Script có cần tải trên mọi route không?
- Có thể tải sau consent hoặc sau tương tác không?
- Có thể trì hoãn widget không quan trọng không?
- Có SDK trùng nhau không?
- Có thể dùng server-side hoặc lightweight alternative không?

Không trì hoãn các script cần thiết cho bảo mật, consent hoặc nghiệp vụ quan trọng mà chưa đánh giá tác động.

## 9. Tối ưu tải tài nguyên theo thứ tự ưu tiên

Tối ưu không chỉ là giảm tổng byte. Trình duyệt cần tải đúng tài nguyên vào đúng thời điểm.

### Ưu tiên nội dung quan trọng

Thứ tự có thể gồm:
1. HTML và phản hồi máy chủ.
2. CSS cần để hiển thị viewport đầu tiên.
3. Font và ảnh thực sự cần cho phần đầu trang.
4. JavaScript cần cho tương tác ban đầu.
5. Ảnh và tính năng dưới màn hình đầu tiên.
6. Widget, quảng cáo và script ít quan trọng.

Đây là cách suy nghĩ về ưu tiên, không phải một thứ tự cứng áp dụng mọi trang.

### Preload có chọn lọc

Preload phù hợp với tài nguyên quan trọng mà trình duyệt phát hiện muộn, chẳng hạn font chính hoặc ảnh LCP nền CSS. Không preload mọi ảnh, stylesheet và script.

Ví dụ preload font:

~~~html
<link
  rel="preload"
  href="/fonts/site-sans-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
~~~

Nếu font được khai báo với URL khác hoặc CORS mode không khớp, preload có thể không được tái sử dụng.

### Preconnect cho origin thực sự quan trọng

~~~html
<link rel="preconnect" href="https://cdn.example.com" crossorigin>
~~~

preconnect có thể chuẩn bị DNS, TCP và TLS sớm. Chỉ dùng cho origin có khả năng được truy cập sớm và quan trọng. Preconnect quá nhiều làm lãng phí kết nối và tài nguyên.

### Cache tài nguyên tĩnh

Đối với tệp có tên chứa hash hoặc phiên bản:
- Dùng cache dài hạn và immutable khi phù hợp.
- Đổi URL khi nội dung thay đổi.
- Bảo đảm HTML tham chiếu đúng phiên bản.
- Tránh cache dài cho HTML thay đổi thường xuyên nếu không có chiến lược invalidation.

Cache giúp giảm tải lặp lại nhưng cần kiểm tra cache hit, CDN và browser cache.

## 10. Kết hợp tối ưu ảnh, font, CSS và JavaScript

Các loại tài nguyên có quan hệ phụ thuộc. Một thay đổi có thể cải thiện chỉ số này nhưng làm xấu chỉ số khác.

### Ví dụ: ảnh hero là LCP

Tình trạng:
- LCP image có kích thước 1,8 MB.
- Ảnh chỉ được phát hiện sau khi JavaScript dựng slider.
- Ảnh được đặt loading="lazy".
- CSS slider tải muộn.

Hướng xử lý:
1. Đưa ảnh LCP vào HTML ban đầu.
2. Bỏ lazy loading cho ảnh này.
3. Tạo AVIF/WebP và kích thước responsive.
4. Khai báo width/height.
5. Cân nhắc fetchpriority="high".
6. Đơn giản hóa slider nếu nó không cần thiết.
7. Đo lại thời điểm request bắt đầu và LCP.

Không preload tất cả ảnh trong slider. Chỉ ưu tiên ảnh thực sự được hiển thị đầu tiên.

### Ví dụ: font gây CLS

Tình trạng:
- Font web tải sau khi văn bản đã hiển thị bằng fallback.
- Khi font chính tải xong, dòng bị xuống hàng khác.
- Khối tiêu đề đẩy nội dung bên dưới.

Hướng xử lý:
1. Kiểm tra font và weight được tải.
2. Giảm số tệp, dùng WOFF2 và subset phù hợp.
3. Chọn fallback có metric gần.
4. Dùng font-display phù hợp.
5. Preload đúng font quan trọng nếu cần.
6. Đo layout shift trước và sau.

### Ví dụ: JavaScript gây INP

Tình trạng:
- Click bộ lọc sản phẩm chạy đồng bộ qua hàng nghìn mục.
- DOM được cập nhật nhiều lần.
- Trình duyệt không vẽ phản hồi trong thời gian dài.

Hướng xử lý:
1. Đo interaction trong Performance trace.
2. Tối ưu thuật toán lọc hoặc chuyển một phần xử lý về server.
3. Giảm số component render lại.
4. Gom cập nhật DOM.
5. Chia nhỏ công việc không cần ngay.
6. Cân nhắc worker nếu tính toán đủ nặng.
7. Đo INP field sau triển khai.

### Ví dụ: CSS làm chậm FCP và LCP

Tình trạng:
- Một stylesheet toàn site lớn tải trước khi vẽ.
- Trang chỉ dùng một phần nhỏ CSS đó.
- Nhiều component không xuất hiện trên route.

Hướng xử lý:
1. Dùng coverage và waterfall để xác định CSS.
2. Tách style theo template hoặc component.
3. Giữ critical CSS cần cho phần đầu trang.
4. Trì hoãn CSS không quan trọng khi an toàn.
5. Kiểm tra trạng thái menu, modal và responsive.
6. Đo FCP/LCP và kiểm tra visual regression.

## 11. Không làm hỏng khả năng crawl, render và nội dung SEO

Hiệu năng và SEO cần hỗ trợ lẫn nhau. Tối ưu tài nguyên không được làm mất nội dung chính, liên kết hoặc metadata mà crawler cần hiểu.

### Nội dung quan trọng phải có thể truy cập

- Tiêu đề và nội dung chính không nên chỉ xuất hiện sau một tương tác không thể tái tạo.
- Liên kết nội bộ cần có href hợp lệ.
- Ảnh quan trọng cần có URL và alt phù hợp khi có ý nghĩa.
- Nội dung được tải bằng JavaScript cần render ổn định.
- CSS không được vô tình ẩn nội dung chính trên thiết bị hoặc crawler.
- Không trì hoãn request cần thiết tới API nội dung theo cách khiến trang rỗng kéo dài.

### Lazy loading có chủ đích

Lazy loading phù hợp với ảnh dưới màn hình đầu tiên và nội dung không cần ngay. Không lazy-load:
- Ảnh LCP.
- Ảnh hero quan trọng.
- Thành phần nội dung đầu tiên mà người dùng cần thấy ngay.

Nếu dùng IntersectionObserver tùy chỉnh, cần bảo đảm nội dung vẫn có đường tải dự phòng và không phụ thuộc vào thao tác cuộn để được phát hiện.

### Không dùng CSS để che nội dung SEO

Không ẩn văn bản chỉ để tăng tốc hoặc tạo phiên bản khác cho crawler. Hãy tối ưu cách tải, kích thước và thứ tự hiển thị trong khi giữ nội dung đúng với người dùng.

### Không loại bỏ JavaScript cần thiết cho chức năng

Bộ lọc, tìm kiếm, giỏ hàng và biểu mẫu có thể cần JavaScript. Tối ưu bằng cách giảm bundle, chia nhỏ tác vụ và chỉ tải tính năng khi cần; không xóa tương tác cốt lõi khiến người dùng không thể hoàn thành tác vụ.

## 12. Thiết lập performance budget

Performance budget là giới hạn định lượng để nhóm giữ hiệu năng ổn định khi thêm tính năng và nội dung. Budget cần dựa trên dữ liệu nền, thiết bị mục tiêu và yêu cầu sản phẩm.

### Các loại budget

Có thể đặt giới hạn cho:
- Tổng byte ảnh trong viewport đầu tiên.
- Kích thước ảnh LCP.
- Tổng JavaScript truyền tải ban đầu.
- Tổng CSS ban đầu.
- Số font và tổng byte font.
- Số request bên thứ ba.
- Thời gian main thread bận trong lab.
- LCP, INP và CLS field theo phân vị.
- TTFB theo khu vực hoặc loại trang.

### Ví dụ budget minh họa

| Thành phần | Budget khởi điểm minh họa | Cách xác nhận |
|---|---:|---|
| Ảnh hero desktop | Không quá 250 KB | Network và kiểm tra chất lượng |
| Ảnh hero mobile | Không quá 120 KB | Network ở viewport mobile |
| Font ban đầu | Tối đa 2 tệp cần thiết | Waterfall và Coverage |
| JavaScript ban đầu | Không quá 200 KB nén | Build report và Network |
| CSS ban đầu | Không quá 80 KB nén | Build report và Network |
| LCP field | ≤ 2,5 giây ở phân vị 75 | CrUX hoặc RUM |
| INP field | ≤ 200 ms ở phân vị 75 | CrUX hoặc RUM |
| CLS field | ≤ 0,1 ở phân vị 75 | CrUX hoặc RUM |

Các con số byte là ví dụ để bắt đầu thảo luận, không phải chuẩn chung cho mọi website. Cần đo baseline và điều chỉnh theo loại trang, nội dung, thiết bị và thị trường. Ngưỡng Core Web Vitals là tiêu chí đánh giá trải nghiệm; không thay thế việc phân tích nguyên nhân.

### Đưa budget vào quy trình phát triển

- Ghi budget theo template hoặc route.
- Kiểm tra bundle size trong CI.
- Chặn thay đổi làm vượt giới hạn quan trọng hoặc yêu cầu phê duyệt ngoại lệ.
- Đo lại sau khi thêm thư viện, widget hoặc định dạng ảnh.
- Theo dõi field data để phát hiện regression.
- Gán người phụ trách cho budget và chu kỳ rà soát.

Không đặt budget chỉ để có con số. Mỗi giới hạn cần gắn với trải nghiệm hoặc chi phí tải cụ thể.

## 13. Quy trình đo, tối ưu và xác nhận

Một vòng tối ưu nên lặp lại theo cùng một phương pháp để nhóm biết thay đổi nào tạo ra tác động.

### Bước 1: Xác định vấn đề

Chọn URL, template, nhóm người dùng và chỉ số đang kém. Ví dụ: LCP của trang sản phẩm trên mobile ở phân vị 75 vượt 2,5 giây.

### Bước 2: Thu thập field data

Xem CrUX, PageSpeed Insights hoặc RUM. Phân tách theo:
- Mobile và desktop.
- Quốc gia hoặc khu vực.
- Template.
- Người dùng mới và quay lại nếu dữ liệu hỗ trợ.
- Trang hoặc nhóm URL.

Không kết luận từ một URL nếu dữ liệu chỉ có ở cấp origin hoặc nhóm trang.

### Bước 3: Tái hiện bằng lab

Chạy Lighthouse hoặc WebPageTest với điều kiện có thể lặp lại. Dùng DevTools để ghi waterfall, trace và screenshot. Chọn cấu hình mobile hoặc desktop phù hợp với vấn đề field.

### Bước 4: Xác định nguyên nhân gốc

Ví dụ:
- LCP: TTFB cao, ảnh phát hiện muộn, ảnh lớn hoặc render delay.
- INP: event handler dài, script bên thứ ba hoặc DOM update lớn.
- CLS: ảnh thiếu kích thước, font thay thế, quảng cáo chèn muộn.
- FCP: CSS chặn render hoặc máy chủ phản hồi chậm.

Ghi bằng chứng cụ thể: request, selector, script, function, size hoặc timing.

### Bước 5: Chọn thay đổi nhỏ và có giả thuyết

Ví dụ: “Ảnh hero đang bị lazy-load dù là phần tử LCP. Bỏ lazy-load và đặt fetchpriority high cho ảnh đó sẽ giúp request bắt đầu sớm hơn.”

Giả thuyết cần có chỉ số dự kiến thay đổi và cách kiểm tra.

### Bước 6: Đo lại trong cùng điều kiện

So sánh trước và sau:
- Thời điểm request bắt đầu.
- Kích thước truyền tải.
- LCP/INP/CLS lab nếu có.
- TBT và long tasks.
- Visual output.
- Tính năng và nội dung.

Chạy nhiều lần để giảm ảnh hưởng của dao động mạng và máy chủ.

### Bước 7: Triển khai có kiểm soát

Có thể dùng canary hoặc rollout theo tỷ lệ nếu thay đổi lớn. Theo dõi lỗi JavaScript, lỗi tải ảnh, layout shift và chỉ số trải nghiệm. Có phương án rollback khi chức năng hoặc hiệu năng xấu đi.

### Bước 8: Xác nhận field data

Lab có thể cải thiện ngay nhưng field data cần thời gian để tích lũy. Theo dõi đúng cửa sổ dữ liệu và phân vị; không tuyên bố thành công dựa trên một lần chạy Lighthouse.

### Bước 9: Ghi lại kết quả

Ghi:
- Vấn đề và bằng chứng.
- Nguyên nhân gốc.
- Thay đổi.
- URL/template.
- Điều kiện kiểm thử.
- Kết quả lab trước/sau.
- Field data trước/sau.
- Tác động tới chức năng.
- Quyết định giữ hoặc rollback.

## 14. Ví dụ audit một trang sản phẩm

Giả sử trang sản phẩm có ảnh hero, gallery, font thương hiệu, stylesheet toàn site và bộ lọc biến thể. Đây là ví dụ giả định để minh họa cách dùng dữ liệu.

### Quan sát ban đầu

| Hạng mục | Bằng chứng trong lab | Vấn đề nghi ngờ |
|---|---|---|
| Ảnh hero | 1,4 MB, request bắt đầu sau script gallery | Ảnh LCP quá lớn và phát hiện muộn |
| Ảnh dưới trang | 18 ảnh được tải ngay | Byte không cần thiết trong lần tải đầu |
| Font | 5 tệp font, 3 weight không dùng | Tải dư và có thể gây swap |
| CSS | 420 KB chưa nén, nhiều rule không dùng trên route | CSS lớn và render blocking |
| JavaScript | Bundle ban đầu 620 KB, một tác vụ lọc 280 ms | Main thread bận, INP có thể kém |
| Layout | Ảnh gallery không có kích thước | CLS khi ảnh tải |

### Kế hoạch thay đổi

**Hình ảnh**
- Tạo AVIF/WebP theo kích thước mobile và desktop.
- Khai báo srcset/sizes.
- Bỏ lazy loading ở ảnh LCP.
- Dùng fetchpriority high cho ảnh hero nếu đo xác nhận cần.
- Khai báo width/height.
- Lazy-load ảnh gallery phía dưới.

**Font**
- Chỉ giữ weight thực sự dùng.
- Chuyển WOFF2 và subset đầy đủ tiếng Việt.
- Dùng font-display phù hợp.
- Chọn fallback có metric gần.
- Chỉ preload font chính nếu waterfall chứng minh cần.

**CSS**
- Tách CSS theo template.
- Loại bỏ rule không dùng sau khi kiểm tra trạng thái tương tác.
- Giữ critical CSS nhỏ cho header và hero.
- Minify và bật Brotli.
- Tránh inline toàn bộ stylesheet.

**JavaScript**
- Tách gallery và widget không cần ở lần tải đầu.
- Dùng defer hoặc module phù hợp.
- Giảm công việc lọc đồng bộ.
- Chia nhỏ tác vụ hoặc chuyển tính toán nặng sang worker nếu phù hợp.
- Kiểm soát script bên thứ ba.

### Kết quả cần đo lại

Không giả định các thay đổi chắc chắn tạo một mức cải thiện cố định. Cần kiểm tra:
- LCP element và thời gian request ảnh hero.
- Tổng byte ảnh tải ban đầu.
- CLS khi ảnh và font xuất hiện.
- TBT và long tasks trong lab.
- INP của thao tác chọn biến thể và bộ lọc.
- Lỗi ảnh, lỗi font hoặc layout trên mobile.
- Field data khi đủ dữ liệu sau rollout.

## 15. Những sai lầm khi tối ưu theo chỉ số

| Sai lầm | Vì sao không hiệu quả | Cách làm phù hợp |
|---|---|---|
| Chỉ nhìn điểm Lighthouse | Điểm lab không đại diện mọi người dùng | Kết hợp field và lab |
| Nén mọi ảnh cùng một mức | Ảnh quan trọng có thể giảm chất lượng không cần thiết | Đo từng nhóm ảnh và kích thước hiển thị |
| Lazy-load ảnh hero | Làm ảnh LCP được phát hiện muộn | Tải sớm ảnh LCP, lazy-load ảnh dưới màn hình |
| Preload mọi font và ảnh | Tài nguyên cạnh tranh băng thông | Chỉ ưu tiên tài nguyên critical |
| Dùng một ảnh desktop cho mobile | Tải nhiều byte không cần thiết | srcset, sizes và art direction |
| Xóa CSS theo coverage một lần | Có thể làm hỏng trạng thái chưa được kiểm thử | Kiểm tra nhiều route và tương tác |
| Gộp tất cả JavaScript | Bundle lớn, parse và execute lâu | Code splitting theo route/tính năng |
| Dùng async cho script có phụ thuộc thứ tự | Script có thể chạy sai thứ tự | Dùng defer hoặc module theo phụ thuộc |
| Chuyển mọi tác vụ sang Web Worker | Overhead truyền dữ liệu có thể lớn | Chỉ chuyển tính toán đủ nặng |
| Chỉ tối ưu TBT rồi kết luận INP tốt | TBT là chỉ số lab, không phải INP field | Đo tương tác thật và RUM |
| Bỏ khai báo kích thước ảnh | Layout shift khi ảnh tải | width/height hoặc aspect-ratio |
| Dùng font-display swap mà không xem CLS | Font thay thế có thể làm đổi bố cục | Chọn fallback metric gần và đo lại |
| Không đo sau rollout | Không phát hiện regression thực tế | Theo dõi field data và lỗi chức năng |
| Tối ưu một URL rồi áp dụng toàn site | Template khác có thể có tài nguyên khác | Lấy mẫu từng template quan trọng |

## 16. Checklist tối ưu hình ảnh, font, CSS và JavaScript

- [ ] Đã thu thập field data và lab data cho URL/template đại diện.
- [ ] Đã ghi điều kiện kiểm thử và số lần chạy.
- [ ] Đã xác định LCP element và tài nguyên liên quan.
- [ ] Đã kiểm tra TTFB và waterfall trước khi quy lỗi cho frontend.
- [ ] Ảnh LCP không bị lazy-load.
- [ ] Ảnh có định dạng và kích thước phù hợp.
- [ ] Đã dùng srcset/sizes khi có nhiều kích thước hiển thị.
- [ ] Ảnh có width/height hoặc tỷ lệ khung hình để dành chỗ.
- [ ] Ảnh dưới màn hình đầu tiên được lazy-load khi phù hợp.
- [ ] fetchpriority và preload chỉ áp dụng cho tài nguyên quan trọng.
- [ ] Font dùng WOFF2 hoặc định dạng phù hợp.
- [ ] Chỉ tải weight và glyph cần thiết.
- [ ] Subset font giữ đủ ký tự tiếng Việt và ngôn ngữ hỗ trợ.
- [ ] font-display và fallback được kiểm tra về layout shift.
- [ ] Preload font có URL và CORS mode khớp request thật.
- [ ] CSS chặn render đã được xác định bằng waterfall.
- [ ] Critical CSS được giữ nhỏ và đúng template.
- [ ] CSS không dùng được loại bỏ sau khi kiểm tra các trạng thái tương tác.
- [ ] Stylesheet được chia hợp lý theo route hoặc component.
- [ ] CSS được minify và nén truyền tải.
- [ ] JavaScript ban đầu được phân tích kích thước và thời gian thực thi.
- [ ] Script dùng defer, async hoặc module đúng theo phụ thuộc.
- [ ] Bundle được chia theo route/tính năng khi có lợi.
- [ ] Long tasks và event handler gây INP được xác định.
- [ ] Tác vụ dài được tối ưu hoặc chia nhỏ.
- [ ] Script bên thứ ba được rà soát về mức cần thiết.
- [ ] Nội dung, liên kết và chức năng quan trọng vẫn hoạt động.
- [ ] Không có lỗi render hoặc layout trên mobile và desktop.
- [ ] Performance budget được ghi và theo dõi.
- [ ] Đã đo lại trong điều kiện tương đương.
- [ ] Đã theo dõi field data sau khi triển khai.

## Kết luận

Tối ưu hình ảnh, font, CSS và JavaScript hiệu quả cần dựa trên dữ liệu chỉ ra tài nguyên hoặc tác vụ đang làm chậm trải nghiệm. Field data cho biết người dùng thực tế đang gặp vấn đề; lab data, waterfall và profiler giúp tái hiện và tìm nguyên nhân. LCP thường dẫn tới việc kiểm tra TTFB, ảnh và đường render; INP cần phân tích event handler, long tasks và công việc trên main thread; CLS cần xem kích thước ảnh, font và nội dung được chèn muộn.

Hãy tối ưu theo thứ tự tác động: phục vụ ảnh đúng kích thước và đúng thời điểm, giảm font dư và ổn định metric chữ, giữ CSS critical gọn, chia JavaScript theo tính năng và giảm tác vụ dài. Sau mỗi thay đổi, đo lại trong điều kiện tương đương, kiểm tra chức năng và xác nhận bằng field data khi đủ thời gian. Performance budget và quy trình theo dõi liên tục giúp những cải thiện này được duy trì khi website phát triển.
