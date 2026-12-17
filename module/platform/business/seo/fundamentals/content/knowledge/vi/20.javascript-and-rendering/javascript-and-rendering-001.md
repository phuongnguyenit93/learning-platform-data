# Phân biệt HTML nguồn với DOM và nội dung sau render

Một trang web có thể hiển thị đầy đủ nội dung trong trình duyệt nhưng phần HTML máy chủ gửi về ban đầu lại rất ít nội dung. Điều này thường xảy ra với website dùng client-side rendering: máy chủ gửi một khung HTML, sau đó JavaScript tải dữ liệu, tạo tiêu đề, đoạn văn, sản phẩm và liên kết rồi cập nhật trang. Ngược lại, website server-side rendering có thể gửi sẵn nội dung chính trong response HTML trước khi JavaScript chạy.

Để đánh giá SEO kỹ thuật, cần phân biệt ba trạng thái: HTML nguồn được trả về qua HTTP, DOM mà trình duyệt tạo và cập nhật, và nội dung sau khi JavaScript thực thi/render. Các trạng thái này có thể khác nhau. Nếu chỉ xem trang đang hiển thị hoặc chỉ xem View Source, người kiểm tra có thể bỏ sót vấn đề.

Google Search có thể thực thi JavaScript để render trang. Quy trình của Google gồm crawl, render và index; phần nội dung hoặc liên kết được tạo bằng JavaScript có thể được phát hiện ở giai đoạn render. Tuy nhiên, render cần tài nguyên, có thể diễn ra sau lần crawl ban đầu và vẫn có giới hạn về tài nguyên, API, quyền truy cập, cache và thời gian thực thi. Vì vậy, cần kiểm tra HTML nguồn lẫn DOM sau render thay vì giả định Google nhìn thấy mọi thứ giống trình duyệt của người dùng.

Bài học này giúp người làm SEO đọc đúng các lớp nội dung, nhận diện kiến trúc SSR/CSR/SSG/hydration, kiểm tra những gì được tạo bằng JavaScript và chẩn đoán vì sao nội dung hoặc liên kết không xuất hiện trong kết quả tìm kiếm.

Sau bài học này, người học có thể:

- Phân biệt HTTP response HTML, HTML nguồn, DOM ban đầu, DOM sau JavaScript và nội dung hiển thị.
- Giải thích vì sao View Source và tab Elements có thể cho kết quả khác nhau.
- Phân biệt server-side rendering, client-side rendering, static rendering và hydration.
- Hiểu các bước crawl, render và index của Google đối với trang JavaScript.
- Kiểm tra nội dung, title, canonical, robots, structured data và liên kết trước/sau render.
- Phát hiện lỗi JavaScript, tài nguyên bị chặn, API không phản hồi và nội dung phụ thuộc tương tác.
- Thiết kế URL và liên kết phù hợp cho ứng dụng một trang (SPA).
- Chọn cách render và quy trình kiểm thử phù hợp với mục tiêu SEO.

## 1. Bốn khái niệm cần phân biệt

### HTML nguồn (source HTML)

HTML nguồn là nội dung HTML mà máy chủ trả về trong HTTP response cho một URL. Có thể xem nội dung này bằng:

- View Page Source hoặc View Source trong trình duyệt.
- Tab Network, chọn request loại Document và xem Response.
- Công cụ dòng lệnh như curl để tải response.

HTML nguồn có thể chứa toàn bộ nội dung chính, hoặc chỉ có một khung ứng dụng với một phần tử gốc như app-root và các file JavaScript cần tải.

Ví dụ HTML nguồn của một trang dùng app shell:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Danh mục máy lọc nước</title>
  <meta name="description" content="Chọn máy lọc nước phù hợp">
</head>
<body>
  <div id="app">
    <header>Example Shop</header>
    <main id="content">
      <p>Đang tải nội dung...</p>
    </main>
  </div>
  <script src="/assets/app.4f82a1.js" defer></script>
</body>
</html>
~~~

Response này chưa có danh sách sản phẩm, mô tả danh mục hoặc liên kết đến sản phẩm. JavaScript cần chạy và lấy dữ liệu để tạo phần nội dung.

### DOM (Document Object Model)

DOM là mô hình dạng cây mà trình duyệt xây dựng từ HTML và tiếp tục cập nhật khi script chạy. Trình duyệt phân tích HTML, tạo các node, xử lý cấu trúc tài liệu và cung cấp DOM cho JavaScript thao tác.

DOM ban đầu có thể gần giống HTML nguồn nhưng không nhất thiết giống từng ký tự. Trình duyệt có thể tự sửa cấu trúc HTML không hợp lệ, thêm các node ngầm định và chuẩn hóa cách biểu diễn thuộc tính.

Khi JavaScript chạy, DOM có thể được thay đổi bằng cách:

- Thêm hoặc xóa phần tử.
- Thay văn bản và thuộc tính.
- Tạo liên kết mới.
- Chèn title, meta description, canonical hoặc JSON-LD.
- Tải dữ liệu từ API và đưa kết quả vào trang.

Tab Elements trong Chrome DevTools hiển thị DOM hiện tại, thường đã bao gồm các thay đổi của JavaScript. Nó không phải bản sao nguyên văn của response HTML ban đầu.

### DOM sau render (rendered DOM)

Trong ngữ cảnh SEO, rendered DOM thường được dùng để chỉ cấu trúc HTML/DOM sau khi trình duyệt thực thi JavaScript và tạo nội dung mà công cụ render có thể quan sát. Google sử dụng HTML sau render để trích xuất nội dung và liên kết bổ sung.

Rendered DOM có thể chứa:

- Tiêu đề, đoạn văn và danh sách được tải từ API.
- Liên kết được tạo bởi component.
- Dữ liệu có cấu trúc JSON-LD được JavaScript chèn vào.
- Meta description hoặc title được cập nhật động.
- Nội dung trong web components sau khi shadow DOM được xử lý.

Rendered DOM không đồng nghĩa mọi nội dung trên trang chắc chắn được index. Google còn đánh giá khả năng truy cập, chất lượng, canonical, robots, nội dung trùng lặp và nhiều tín hiệu khác.

### Nội dung hiển thị (visible content)

Nội dung hiển thị là những gì người dùng có thể nhìn thấy hoặc tiếp cận trên giao diện tại một trạng thái cụ thể. Nó chịu ảnh hưởng của DOM, CSS, kích thước màn hình, trạng thái component và tương tác.

Một phần tử có thể tồn tại trong DOM nhưng không hiển thị vì:

- CSS đặt display:none hoặc visibility:hidden.
- Nội dung nằm trong tab chưa mở hoặc accordion đóng.
- Component chưa được kích hoạt.
- Phần tử nằm ngoài vùng nhìn thấy hoặc bị che.
- Nội dung được vẽ trong canvas thay vì biểu diễn thành văn bản HTML.

Không nên coi mọi text node có trong DOM là nội dung chính mà Google chắc chắn sẽ index. Hãy kiểm tra nội dung có thực sự hữu ích, được trình bày cho người dùng và xuất hiện trong rendered HTML theo cách phù hợp.

## 2. So sánh HTML nguồn, DOM và nội dung sau render

| Đặc điểm | HTML nguồn | DOM ban đầu | DOM sau render |
|---|---|---|---|
| Nguồn tạo | HTTP response từ máy chủ | Trình duyệt phân tích HTML | Trình duyệt sau khi script và dữ liệu chạy |
| Có nội dung do JS tải về không? | Thường chưa có | Chưa có nếu JS chưa chạy | Có thể có |
| Có thể có sửa cấu trúc tự động của trình duyệt? | Không | Có | Có |
| Xem ở đâu? | View Source, Network Response, curl | DOM trong quá trình tải; thường khó chụp riêng | DevTools Elements, URL Inspection rendered HTML |
| Phù hợp để kiểm tra | Máy chủ thực sự gửi gì | Cấu trúc sau parse | Nội dung và liên kết sau khi thực thi |
| Rủi ro nếu chỉ dựa vào nó | Bỏ sót nội dung được tạo bằng JS | Bỏ sót thay đổi sau khi script chạy | Không biết nội dung có sẵn trong response ban đầu hay không |

### Ví dụ một nội dung có ba trạng thái

**HTML nguồn:**

~~~html
<main id="content">
  <p>Đang tải...</p>
</main>
<script src="/assets/category.js" defer></script>
~~~

**DOM sau khi JavaScript chạy:**

~~~html
<main id="content">
  <h1>Máy lọc nước RO</h1>
  <p>Danh mục máy lọc nước sử dụng công nghệ RO.</p>
  <a href="/san-pham/model-a/">Máy lọc nước Model A</a>
</main>
~~~

**Nội dung người dùng nhìn thấy:** tiêu đề, mô tả và liên kết sản phẩm xuất hiện trong giao diện. Nếu script không chạy hoặc API lỗi, người dùng và crawler có thể chỉ thấy trạng thái “Đang tải...”.

### Một điểm cần nhớ

View Source trả lời câu hỏi “máy chủ gửi HTML gì?”. Elements trả lời câu hỏi “DOM hiện tại của trình duyệt đang có gì?”. Hai công cụ này bổ sung cho nhau, không thay thế nhau.

## 3. Google xử lý trang JavaScript như thế nào?

Google mô tả quá trình xử lý JavaScript thành ba giai đoạn chính:

1. Crawl (thu thập dữ liệu).
2. Render (thực thi JavaScript và tạo HTML sau render).
3. Index (phân tích nội dung và quyết định lập chỉ mục).

### Giai đoạn crawl

Googlebot lấy URL từ hàng đợi crawl, kiểm tra robots.txt rồi gửi HTTP request nếu URL được phép truy cập. Googlebot phân tích response HTML ban đầu và có thể trích xuất URL từ thuộc tính href của các liên kết HTML.

Nếu response đã chứa nội dung chính và liên kết, Google có thể đọc chúng ngay trong lần xử lý HTML ban đầu. Với trang chỉ gửi app shell, nội dung thực tế có thể chưa xuất hiện.

### Giai đoạn render

Google đưa các trang phù hợp vào hàng đợi render. Khi tài nguyên hệ thống cho phép, Web Rendering Service (WRS) dùng môi trường Chromium không giao diện để tải và thực thi JavaScript.

Google thường đưa trang trả HTTP 200 vào hàng đợi render, trừ khi robots meta hoặc HTTP header chỉ thị không lập chỉ mục. Nếu HTML nguồn đã có noindex, Google có thể bỏ qua render và thực thi JavaScript. Vì vậy, không nên gửi trang với noindex trong response ban đầu rồi trông chờ JavaScript xóa chỉ thị đó sau khi tải.

Quá trình render có thể:

- Tải script và stylesheet cần thiết.
- Gọi API để lấy dữ liệu.
- Cập nhật DOM.
- Tạo nội dung và liên kết mới.
- Sinh structured data hoặc metadata động.

Google có thể phân tích HTML nguồn trước render và phân tích lại HTML sau render. Các liên kết mới tìm thấy sau render có thể được đưa vào hàng đợi crawl.

Không nên hiểu đây là lịch cố định cho mọi URL. Trang có thể chờ trong hàng đợi render; thời điểm và kết quả còn phụ thuộc tài nguyên, khả năng truy cập và lỗi trong quá trình chạy.

### Giai đoạn index

Google sử dụng nội dung thu thập được và HTML sau render để phân tích trang. Tuy nhiên, việc một đoạn văn xuất hiện trong rendered DOM không đồng nghĩa Google chắc chắn lập chỉ mục đoạn văn hoặc URL. Trang vẫn cần đáp ứng điều kiện kỹ thuật và chất lượng.

### Sơ đồ luồng tổng quát

~~~text
URL trong hàng đợi
       |
       v
Kiểm tra robots.txt và HTTP request
       |
       v
Nhận HTML nguồn
       |
       +------> Trích xuất liên kết trong href
       |
       v
Đưa trang phù hợp vào hàng đợi render
       |
       v
Chromium/WRS thực thi JavaScript
       |
       v
DOM và HTML sau render
       |
       +------> Trích xuất thêm liên kết
       |
       v
Phân tích nội dung và xử lý index
~~~

Google có thể bỏ qua request đến tài nguyên không đóng góp vào nội dung thiết yếu. Nếu robots.txt chặn trang hoặc file JavaScript/CSS cần thiết, Google có thể không tải hoặc không render được phần nội dung phụ thuộc vào tài nguyên đó.

## 4. Các mô hình render phổ biến

### Server-side rendering (SSR)

Máy chủ tạo HTML cho từng request và gửi nội dung đã render về trình duyệt. Người dùng có thể nhận được tiêu đề, văn bản và liên kết chính trước khi JavaScript phía client chạy.

Ưu điểm:

- Nội dung chính có sẵn trong HTML nguồn.
- Crawler không cần thực thi toàn bộ ứng dụng mới đọc được nội dung cơ bản.
- Có thể cải thiện thời gian hiển thị nội dung đầu tiên nếu triển khai tốt.
- Hữu ích cho trang có nội dung công khai cần khám phá qua tìm kiếm.

Điểm cần quản lý:

- Tải xử lý trên máy chủ.
- Cache theo URL và dữ liệu.
- Tránh HTML giữa server và client khác nhau không chủ ý.
- Đảm bảo status code và metadata được tạo đúng cho từng URL.

### Client-side rendering (CSR)

Máy chủ gửi HTML khung và JavaScript. Trình duyệt tải script, gọi API và tạo nội dung trong DOM.

Ưu điểm:

- Có thể tạo trải nghiệm ứng dụng tương tác phong phú.
- Chuyển đổi giữa các màn hình mà không tải lại toàn bộ tài liệu.
- Tách giao diện và dữ liệu qua API.

Rủi ro SEO:

- Nội dung chính không có trong HTML nguồn.
- JavaScript hoặc API lỗi làm trang rỗng.
- Crawler không hỗ trợ đầy đủ một API hoặc tính năng trình duyệt.
- Render cần thêm thời gian và tài nguyên.
- URL có thể trả 200 ngay cả khi nội dung không tồn tại (soft 404).

### Static site generation (SSG) và prerendering

SSG tạo HTML trước khi người dùng truy cập, thường tại thời điểm build hoặc khi nội dung được xuất bản. Khi có request, máy chủ hoặc CDN gửi file HTML tĩnh đã tạo.

Ưu điểm:

- Nội dung có sẵn trong response.
- Phân phối nhanh qua CDN.
- Giảm phụ thuộc vào việc chạy JavaScript để tạo nội dung cơ bản.

Điểm cần quản lý:

- Build lại khi nội dung thay đổi.
- Làm mới cache và invalidation.
- Xử lý trang có dữ liệu cá nhân hoặc nội dung thay đổi theo người dùng.

### Hydration

Hydration là quá trình JavaScript phía client gắn sự kiện và hành vi tương tác vào HTML đã được SSR hoặc SSG tạo sẵn.

Ví dụ, server gửi một nút “Thêm vào giỏ hàng” trong HTML. Sau khi tải JavaScript, ứng dụng gắn event handler để nút hoạt động. Nếu hydration thất bại, nội dung vẫn có thể hiển thị nhưng tương tác không hoạt động.

Hydration mismatch xảy ra khi cây DOM mà client kỳ vọng khác HTML server đã gửi. Nguyên nhân thường gặp:

- Giá trị thời gian hoặc dữ liệu ngẫu nhiên khác nhau giữa server và client.
- Dữ liệu cập nhật giữa lúc server render và client hydration.
- Cấu trúc HTML không hợp lệ khiến trình duyệt tự sửa DOM.
- Điều kiện render khác nhau theo môi trường.

Hydration mismatch có thể làm component lỗi hoặc cập nhật sai nội dung. Cần kiểm tra console, HTML nguồn và DOM sau hydration.

### Bảng lựa chọn mô hình

| Mô hình | Nội dung chính trong response? | JavaScript có cần để tương tác? | Lưu ý SEO |
|---|---|---|---|
| SSR | Thường có | Có thể cần | Phù hợp khi HTML server nhất quán với DOM sau hydration |
| CSR | Thường không hoặc rất ít | Có | Phải kiểm tra render, API và khả năng truy cập nội dung |
| SSG | Có | Có thể cần cho tương tác | Phù hợp với nội dung công khai ít thay đổi theo từng request |
| SSR/SSG + hydration | Có | Có cho tương tác | Thường cân bằng giữa nội dung sẵn có và trải nghiệm ứng dụng |

Không có mô hình nào tự động bảo đảm SEO. Kết quả phụ thuộc nội dung, cấu hình HTTP, chất lượng triển khai và khả năng crawler truy cập.

## 5. Khi nào HTML nguồn và DOM sau render khác nhau?

### Nội dung tải từ API

HTML nguồn có thể chỉ chứa placeholder. Sau khi script gọi API thành công, DOM được bổ sung sản phẩm, giá, mô tả hoặc bài viết.

Nếu API:

- Yêu cầu đăng nhập hoặc cookie.
- Bị CORS hoặc chính sách mạng chặn.
- Trả lỗi hoặc timeout.
- Chỉ trả dữ liệu sau thao tác người dùng.
- Phụ thuộc token chỉ được tạo sau tương tác.

thì crawler có thể không nhận được nội dung cần thiết.

### Nội dung phụ thuộc thao tác người dùng

Một số trang chỉ tải nội dung khi người dùng:

- Nhấp nút “Xem thêm”.
- Chọn tab hoặc bộ lọc.
- Cuộn đến một vị trí.
- Chấp nhận hộp thoại quyền truy cập.
- Đăng nhập hoặc duy trì session.

Không nên đặt nội dung quan trọng chỉ sau thao tác mà crawler không thực hiện. Nội dung cần được thể hiện trong HTML hoặc được tải tự động theo cách có thể render, với URL ổn định và liên kết phù hợp.

### Metadata được cập nhật bằng JavaScript

JavaScript có thể thay đổi:

- Title.
- Meta description.
- Canonical.
- Meta robots.
- Open Graph metadata.
- Structured data JSON-LD.

Google có thể đọc một số thay đổi sau render, nhưng với metadata quan trọng như canonical, cách tốt hơn là xuất đúng giá trị trong HTML nguồn. Nếu JavaScript thêm canonical, không được tạo nhiều thẻ hoặc đổi sang URL mâu thuẫn với canonical ban đầu.

Tương tự, nếu trang cần được lập chỉ mục, không đặt noindex trong HTML nguồn rồi dùng JavaScript để gỡ bỏ. Google có thể dừng ở chỉ thị noindex và không chạy phần script cần thiết để xóa nó. Hãy gửi trạng thái robots đúng ngay từ response ban đầu.

### Liên kết được tạo động

JavaScript có thể thêm link vào DOM. Để crawler phát hiện ổn định, link nên là thẻ a có href hợp lệ:

~~~html
<a href="/san-pham/model-a/">Máy lọc nước Model A</a>
~~~

Một phần tử chỉ có onclick hoặc div giả làm nút điều hướng không cung cấp đường dẫn HTML rõ ràng:

~~~html
<div onclick="openProduct('model-a')">Máy lọc nước Model A</div>
~~~

Nên dùng thẻ a cho điều hướng và button cho hành động. Không dùng fragment URL để tải các trang nội dung khác nhau trong SPA.

## 6. HTML nguồn và rendered DOM trong một ví dụ thực tế

Giả sử trang danh mục có URL:

~~~text
https://shop.example.com/may-loc-nuoc/ro/
~~~

### HTML nguồn trước render

~~~html
<!doctype html>
<html lang="vi">
<head>
  <title>Máy lọc nước RO</title>
  <meta name="description" content="Khám phá máy lọc nước RO">
  <link rel="canonical" href="https://shop.example.com/may-loc-nuoc/ro/">
</head>
<body>
  <header>Example Shop</header>
  <main id="app">
    <h1>Máy lọc nước RO</h1>
    <div id="product-list">Đang tải sản phẩm...</div>
  </main>
  <script src="/assets/category.js" defer></script>
</body>
</html>
~~~

HTML nguồn đã có title, description, canonical và H1. Tuy nhiên, danh sách sản phẩm chưa được gửi trong response.

### DOM sau render

Sau khi JavaScript lấy dữ liệu, DOM có thể trở thành:

~~~html
<main id="app">
  <h1>Máy lọc nước RO</h1>
  <p>Chọn máy lọc nước RO theo nhu cầu và công suất.</p>
  <div id="product-list">
    <article>
      <h2><a href="/san-pham/model-a/">Model A</a></h2>
      <p>Máy lọc RO 10 lõi</p>
    </article>
    <article>
      <h2><a href="/san-pham/model-b/">Model B</a></h2>
      <p>Máy lọc RO 8 lõi</p>
    </article>
  </div>
</main>
~~~

Nếu Google render thành công, phần sản phẩm và liên kết có thể được phát hiện sau render. Nếu script lỗi hoặc API không phản hồi, Google có thể không thấy danh sách này.

### Cách cải thiện

Đối với trang danh mục quan trọng, cân nhắc SSR hoặc SSG để gửi H1, mô tả và danh sách sản phẩm chính trong HTML nguồn. JavaScript vẫn có thể đảm nhiệm bộ lọc, sắp xếp và các tương tác sau đó.

## 7. Cách kiểm tra HTML nguồn và DOM bằng trình duyệt

### Bước 1: Mở HTML nguồn

Mở URL trong trình duyệt rồi dùng View Page Source. Tìm:

- Title và meta description.
- Canonical.
- Meta robots.
- H1 và nội dung chính.
- Liên kết có href.
- Structured data.
- Script và file CSS được tải.

Hoặc mở DevTools, vào Network, tải lại trang và chọn request Document để xem response. Cách này giúp xác nhận chính xác server đã trả gì.

### Bước 2: Kiểm tra DOM hiện tại

Mở DevTools, chọn tab Elements:

- Tìm nội dung chính.
- Kiểm tra H1, đoạn văn và danh sách.
- Tìm thẻ a và href.
- Kiểm tra canonical, robots và JSON-LD sau khi script chạy.
- Quan sát placeholder có được thay bằng nội dung thật không.

Elements hiển thị DOM tại thời điểm kiểm tra. Nếu trang có nội dung tải muộn, chờ script hoàn tất và kiểm tra lại.

### Bước 3: Kiểm tra Network

Trong tab Network, lọc theo:

- Doc: response HTML chính.
- JS: script.
- Fetch/XHR: request lấy dữ liệu.
- CSS: stylesheet.
- Img: ảnh và thumbnail.

Kiểm tra status, thời gian, request bị chặn, lỗi CORS, redirect, timeout và response body. Nếu API trả dữ liệu nhưng DOM không cập nhật, xem console và logic render.

### Bước 4: Kiểm tra Console

Tìm:

- SyntaxError.
- ReferenceError.
- TypeError.
- Promise rejection không được xử lý.
- Lỗi tải script hoặc module.
- Lỗi hydration.
- Lỗi gọi API.

Một lỗi trong component quan trọng có thể làm phần nội dung chính không render dù các phần khác vẫn hoạt động.

### Bước 5: So sánh khi tắt JavaScript

Có thể tắt JavaScript trong DevTools hoặc dùng trình duyệt/crawler hỗ trợ chế độ không render để xem nội dung cơ bản. Đây là phép kiểm tra chẩn đoán, không phải mô phỏng chính xác toàn bộ Googlebot.

Nếu trang hoàn toàn trống khi tắt JavaScript, đánh giá xem nội dung chính có thể được gửi sẵn bằng SSR/SSG hoặc có fallback phù hợp không.

## 8. Kiểm tra cách Google nhìn thấy trang

### URL Inspection trong Search Console

Dùng URL Inspection để kiểm tra URL cụ thể. Với URL có thể kiểm tra trực tiếp, xem:

- Trạng thái crawl và index được báo cáo.
- Lần crawl gần nhất khi có.
- URL canonical do người dùng khai báo và canonical Google chọn.
- Kết quả kiểm tra URL trực tiếp.
- HTML sau render và tài nguyên được tải khi công cụ cung cấp.

Kiểm tra trực tiếp cho biết Google có thể truy cập URL tại thời điểm test; nó không đồng nghĩa URL đã được index.

### Rich Results Test

Rich Results Test hữu ích khi trang có structured data. Công cụ có thể hiển thị HTML sau render, các lỗi JavaScript và dữ liệu có cấu trúc mà Google đọc được.

Không chỉ kiểm tra JSON-LD trong View Source. Nếu JSON-LD được tạo bằng JavaScript, hãy xác minh nó có xuất hiện trong DOM sau render và khớp nội dung nhìn thấy.

### Không đồng nhất trình duyệt người dùng với Googlebot

Trình duyệt của người dùng có thể:

- Có cookie và local storage.
- Đã đăng nhập.
- Đã cấp quyền camera, vị trí hoặc thông báo.
- Có cache và service worker.
- Dùng extension hoặc cấu hình riêng.

Google Web Rendering Service không giữ state giữa các lần tải như một phiên người dùng thông thường. Googlebot cũng không thể cấp quyền cho các API yêu cầu người dùng cho phép. Vì vậy, trang hiển thị tốt trên máy của nhân viên không đủ để kết luận Google nhìn thấy cùng nội dung.

## 9. Các lỗi JavaScript thường ảnh hưởng đến SEO

### JavaScript hoặc CSS bị chặn

Nếu robots.txt chặn file JavaScript, stylesheet hoặc endpoint cần thiết, Google có thể không tải được tài nguyên để render nội dung. Kiểm tra robots.txt và phản hồi của tài nguyên quan trọng.

Không chặn thư mục assets một cách máy móc. Hãy xác định tài nguyên nào cần thiết để tạo nội dung chính.

### API chỉ hoạt động khi có session

Nếu nội dung chỉ được trả về cho người đã đăng nhập hoặc có cookie được tạo sau tương tác, Google có thể không lấy được dữ liệu. Với nội dung công khai cần index, cung cấp endpoint có thể truy cập mà không cần session cá nhân.

### JavaScript phụ thuộc API không được hỗ trợ

Googlebot không cung cấp camera, microphone hoặc các quyền người dùng. WRS cũng không giữ cookie/local storage/session storage giữa các lần tải URL. Nội dung cốt lõi không nên phụ thuộc vào quyền hoặc trạng thái được tạo từ phiên người dùng.

### Nội dung nằm trong canvas

Văn bản được vẽ trực tiếp lên canvas không giống văn bản HTML trong DOM. Nếu nội dung cần được tìm kiếm, hãy cung cấp phiên bản văn bản semantic trong HTML. Canvas phù hợp cho đồ họa, biểu đồ và hiệu ứng; không nên là nơi duy nhất chứa nội dung chính.

### CSS content dùng để tạo văn bản

Nội dung được tạo bằng CSS pseudo-element và thuộc tính content có thể hiển thị trong giao diện nhưng không phải nội dung văn bản thông thường trong DOM mà Google lập chỉ mục. Dùng HTML cho văn bản thực; dành CSS content cho yếu tố trang trí.

### Nội dung ẩn hoặc chỉ xuất hiện sau tương tác

Tab, accordion và nội dung tải sau click cần được thiết kế sao cho người dùng và crawler có thể truy cập. Không dựa vào thao tác click hoặc scroll của crawler để tạo nội dung quan trọng.

### Soft 404 trong SPA

Một URL sản phẩm không tồn tại có thể vẫn trả HTTP 200 và chỉ hiển thị thông báo “Không tìm thấy sản phẩm” sau khi JavaScript chạy. Đây có thể bị xem là soft 404.

Giải pháp:

- Máy chủ trả 404 thực cho URL không tồn tại; hoặc
- Điều hướng đến URL lỗi thực sự trả 404; hoặc
- Dùng noindex cho trang lỗi theo phương án phù hợp khi không thể trả status chính xác.

Không để mọi URL không tồn tại trả 200 với cùng một trang lỗi.

### Canonical không nhất quán

Nếu HTML nguồn khai báo canonical A nhưng JavaScript thay thành canonical B, Google có thể nhận tín hiệu mâu thuẫn. Tốt nhất khai báo canonical chính xác trong HTML nguồn và giữ nguyên sau render.

### Cache giữ file JavaScript cũ

Googlebot có thể cache tài nguyên mạnh để giảm request. Nếu nội dung JS thay đổi nhưng URL file giữ nguyên và cache chưa cập nhật, crawler có thể chạy bundle cũ. Dùng content fingerprinting hoặc versioned asset filename để mỗi bản build có URL tài nguyên mới.

## 10. Liên kết và điều hướng trong ứng dụng SPA

### Dùng URL riêng cho mỗi nội dung

Mỗi trang có nội dung độc lập nên có URL riêng, truy cập trực tiếp được và trả nội dung tương ứng. Ví dụ:

- /danh-muc/may-loc-nuoc/
- /san-pham/model-a/
- /huong-dan/thay-loi/

Không dùng một URL duy nhất rồi chỉ thay nội dung theo fragment nếu mỗi màn hình cần được khám phá như một trang riêng.

### Dùng thẻ a với href

Liên kết điều hướng nên có cấu trúc:

~~~html
<a href="/san-pham/model-a/">Xem Model A</a>
~~~

Tránh dùng:

~~~html
<span onclick="navigateToProduct('model-a')">Xem Model A</span>
~~~

Thẻ a giúp trình duyệt, crawler, người dùng bàn phím và công nghệ hỗ trợ hiểu được điểm đến. Nếu cần xử lý SPA, có thể bắt sự kiện click và dùng History API nhưng vẫn giữ href hợp lệ.

### Dùng History API

Ứng dụng SPA có thể dùng pushState và popstate để cập nhật URL và nội dung mà không tải lại toàn bộ trang. Tuy nhiên:

- URL phải hoạt động khi được mở trực tiếp.
- Máy chủ phải trả ứng dụng và nội dung phù hợp cho URL đó.
- Back/forward phải khôi phục đúng trạng thái.
- Mỗi URL cần title, canonical và nội dung tương ứng.
- Liên kết vẫn phải là thẻ a có href.

### Tránh fragment để tải nội dung khác

Fragment sau dấu # thường dùng để trỏ đến một vị trí trong cùng trang. Không dùng các đường dẫn như #/products để thay toàn bộ nội dung ứng dụng. Google khuyến nghị dùng URL bình thường và History API.

## 11. Nội dung tải muộn và lazy loading

### Lazy loading là gì?

Lazy loading trì hoãn tải ảnh hoặc nội dung cho đến khi gần cần hiển thị. Cách này có thể giảm lượng dữ liệu tải ban đầu và cải thiện hiệu suất.

Tuy nhiên, nội dung quan trọng không nên chỉ tải sau thao tác cuộn hoặc sự kiện mà crawler không kích hoạt. Với ảnh, dùng thuộc tính src hoặc srcset hợp lệ và tuân theo hướng dẫn lazy-loading; không chỉ đặt URL ảnh trong thuộc tính data-src mà không có cơ chế tải tương thích.

### Nội dung phân trang và “Xem thêm”

Nếu trang có danh sách dài:

- Cung cấp URL phân trang có thể truy cập.
- Dùng liên kết HTML đến trang tiếp theo.
- Không chỉ tải trang tiếp theo khi người dùng cuộn nếu không có đường dẫn crawlable.
- Đảm bảo mỗi trang phân trang có nội dung và URL ổn định.
- Kiểm tra canonical và indexability của từng trang.

### Ảnh nền và CSS

Ảnh quan trọng nên có cách khai báo phù hợp để crawler tìm thấy. Với ảnh nội dung, ưu tiên thẻ img có src/srcset và alt mô tả. Ảnh nền CSS thường phù hợp với trang trí hơn là ảnh sản phẩm hoặc hình ảnh có giá trị nội dung.

## 12. Structured data được tạo bằng JavaScript

Google có thể đọc JSON-LD được tạo và chèn vào DOM bằng JavaScript sau khi render. Tuy nhiên, cách triển khai cần kiểm thử.

Ví dụ JavaScript chèn JSON-LD:

~~~javascript
const data = {
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước Model A",
  "description": "Máy lọc nước RO dành cho gia đình."
};

const script = document.createElement("script");
script.type = "application/ld+json";
script.textContent = JSON.stringify(data);
document.head.appendChild(script);
~~~

Các nguyên tắc:

- Dữ liệu phải khớp nội dung hiển thị cho người dùng.
- Không tạo markup khi dữ liệu thực tế chưa tải hoặc không hợp lệ.
- Không tạo nhiều bản JSON-LD mâu thuẫn.
- Kiểm tra kết quả trong Rich Results Test.
- Nếu structured data là thiết yếu, cân nhắc xuất nó ngay trong HTML nguồn để giảm phụ thuộc vào render.

## 13. Chọn chiến lược render cho SEO

### Khi nên ưu tiên SSR hoặc SSG

Nên cân nhắc SSR/SSG cho:

- Trang chủ và trang danh mục.
- Trang sản phẩm và trang dịch vụ.
- Bài viết, tài liệu và trang hướng dẫn.
- Landing page cần khám phá qua tìm kiếm.
- Trang có nội dung chính lấy từ API nhưng có thể render trước khi gửi response.

### Khi CSR vẫn có thể phù hợp

CSR có thể phù hợp với:

- Khu vực ứng dụng sau đăng nhập.
- Dashboard cá nhân.
- Công cụ tương tác mà nội dung không cần index.
- Các phần giao diện phụ không phải nội dung chính.

Nếu CSR dùng cho trang công khai, phải bảo đảm Google có thể render nội dung và URL.

### Dynamic rendering không phải lựa chọn dài hạn

Dynamic rendering là cách phát hiện crawler và gửi phiên bản đã render riêng cho bot trong khi người dùng nhận phiên bản khác. Google mô tả đây là giải pháp tình thế, không phải giải pháp lâu dài, vì làm tăng độ phức tạp và chi phí vận hành.

Ưu tiên SSR, static rendering hoặc hydration khi có thể. Nếu còn dùng dynamic rendering như biện pháp chuyển tiếp, nội dung dành cho crawler phải tương đương về nội dung chính với trải nghiệm người dùng; không phục vụ nội dung khác biệt nhằm thao túng tìm kiếm.

## 14. Quy trình kiểm tra một URL có JavaScript

Có thể dùng quy trình sau cho mỗi URL hoặc nhóm template:

1. **Xác định mục tiêu:** trang cần index, nội dung nào cần xuất hiện và nhóm URL nào bị ảnh hưởng.
2. **Kiểm tra HTTP:** xác minh status code, redirect, content type và response HTML.
3. **Đọc HTML nguồn:** kiểm tra title, description, canonical, robots, H1, nội dung và href.
4. **Kiểm tra tài nguyên:** xem JS, CSS, API có tải được không; kiểm tra robots.txt và status.
5. **Đọc DOM sau render:** xác minh nội dung, liên kết, metadata và structured data có xuất hiện không.
6. **Kiểm tra Console:** tìm lỗi script, hydration, promise và API.
7. **Kiểm tra giao diện:** xác nhận nội dung thực sự hiển thị và không phụ thuộc thao tác không phù hợp.
8. **Dùng URL Inspection:** xem rendered HTML, tài nguyên và trạng thái Google ghi nhận.
9. **Dùng Rich Results Test:** nếu trang có structured data hoặc cần kiểm tra render cho rich result.
10. **So sánh trước/sau:** sau khi sửa, kiểm tra lại cùng URL và cùng nhóm template.
11. **Theo dõi:** Search Console, crawl stats, log và hiệu suất tìm kiếm.

### Bảng kiểm tra theo lớp

| Hạng mục | HTML nguồn | DOM sau render | Search Console |
|---|---|---|---|
| Title | Có giá trị ban đầu? | Có bị đổi không? | Google đã xử lý URL chưa? |
| H1 và nội dung | Có sẵn không? | Có được tạo đầy đủ không? | Trang có được index không? |
| Liên kết | Có href không? | Có link được tạo thêm không? | Có thể xem URL được phát hiện qua nguồn nào khi báo cáo có dữ liệu |
| Canonical | Giá trị ban đầu? | Có thay đổi hoặc trùng không? | Google chọn canonical nào? |
| Robots | Có noindex không? | Script có thêm/xóa không? | Trạng thái index có phản ánh chỉ thị không? |
| Structured data | Có JSON-LD không? | Có được thêm động không? | Rich result có lỗi không? |
| Tài nguyên | Script/CSS khai báo ở đâu? | Có tải thành công không? | URL Inspection có báo lỗi tải tài nguyên không? |

## 15. Ví dụ chẩn đoán: nội dung sản phẩm không xuất hiện trong Google

Một website có trang sản phẩm Model A. Người dùng mở trình duyệt thấy đầy đủ tên sản phẩm, mô tả, giá và nút mua. Tuy nhiên, nội dung tìm kiếm của trang không như kỳ vọng.

### Dữ liệu kiểm tra ban đầu

- HTML nguồn chỉ có app shell và placeholder “Đang tải sản phẩm”.
- JavaScript gọi API /api/products/model-a.
- API chỉ trả dữ liệu khi request có cookie phiên do trang chủ tạo.
- Google URL Inspection không hiển thị phần mô tả sản phẩm trong rendered HTML.
- Console không có lỗi cú pháp nhưng request API trả 401.

### Nguyên nhân

Nội dung chính phụ thuộc vào API yêu cầu session. Trình duyệt người dùng đã có cookie nên thấy sản phẩm; môi trường render của Google không có cùng trạng thái phiên nên không lấy được dữ liệu.

### Cách khắc phục

1. Cung cấp dữ liệu sản phẩm công khai qua endpoint không cần cookie cá nhân.
2. Cân nhắc SSR hoặc SSG để đưa tên, mô tả và thông tin sản phẩm chính vào HTML nguồn.
3. Giữ JavaScript cho tương tác như chọn biến thể và thêm vào giỏ hàng.
4. Bảo đảm URL sản phẩm truy cập trực tiếp được và trả status đúng.
5. Kiểm tra canonical, robots, structured data và liên kết nội bộ.
6. Dùng URL Inspection sau khi triển khai để xác minh rendered HTML.

Ví dụ cho thấy việc người dùng thấy nội dung không chứng minh Google nhận được cùng nội dung.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ xem View Source | Bỏ sót nội dung JavaScript tạo sau render | So sánh HTML nguồn với DOM sau render |
| Chỉ xem Elements | Không biết máy chủ đã gửi gì ban đầu | Kiểm tra Network Response hoặc View Source |
| Cho rằng Google luôn render ngay | Hiểu sai độ trễ và hàng đợi render | Theo dõi crawl/render qua Search Console |
| Chặn thư mục JS/CSS | Nội dung có thể không render | Cho phép tài nguyên cần thiết được tải |
| Nội dung cần đăng nhập hoặc cookie | Crawler không lấy được nội dung công khai | Cung cấp dữ liệu public và SSR/SSG nếu phù hợp |
| Dùng onclick thay cho href | Liên kết khó được phát hiện và truy cập | Dùng thẻ a có href |
| Dùng fragment để đổi trang SPA | URL nội dung không ổn định cho crawl | Dùng URL riêng và History API |
| Trang lỗi luôn trả 200 | Có thể tạo soft 404 | Trả 404/410 hoặc noindex đúng cách |
| Canonical khác nhau giữa source và rendered DOM | Tín hiệu URL mâu thuẫn | Khai báo canonical nhất quán trong HTML |
| Dùng canvas cho toàn bộ nội dung | Văn bản không có trong DOM thông thường | Cung cấp HTML semantic |
| API phụ thuộc local storage/cookie | WRS không có cùng trạng thái phiên | Không phụ thuộc state giữa các lần tải |
| Không version file JS sau build | Crawler có thể dùng bundle cache cũ | Dùng content fingerprinting |
| Chỉ kiểm tra trên desktop có đăng nhập | Bỏ sót khác biệt mobile và crawler | Kiểm tra URL công khai, mobile và môi trường render |

## 17. Bài tập tự kiểm tra

Một website thương mại điện tử dùng SPA. Trang danh mục hiển thị đầy đủ trên máy nhân viên đã đăng nhập. Khi kiểm tra:

- View Source chỉ có div id="app" và một file JavaScript.
- Tab Elements có H1, mô tả và 20 liên kết sản phẩm.
- Network cho thấy API danh mục trả 401 nếu không có cookie.
- URL Inspection không có danh sách sản phẩm trong rendered HTML.
- Một số liên kết sản phẩm chỉ được tạo từ div có onclick.
- Trang không tồn tại vẫn trả HTTP 200 và hiển thị thông báo “Không tìm thấy”.

Hãy tự trả lời:

1. Vì sao HTML nguồn và DOM sau render khác nhau?
2. Nguyên nhân nào khiến Google không thấy danh sách sản phẩm?
3. Những liên kết nào cần thay đổi để crawler có thể khám phá URL?
4. Nên xử lý trang không tồn tại như thế nào?
5. SSR/SSG có thể cải thiện phần nào của vấn đề?
6. Sau khi sửa, cần kiểm tra những lớp dữ liệu nào?

**Gợi ý đối chiếu:** HTML nguồn chỉ có app shell nên nội dung được tạo sau khi JavaScript chạy. API 401 do yêu cầu cookie khiến môi trường render không có dữ liệu. Cần cung cấp API công khai hoặc render dữ liệu chính trong HTML server. Thay div onclick bằng thẻ a có href thật. Trang không tồn tại cần trả 404/410 hoặc xử lý noindex phù hợp, tránh soft 404. SSR/SSG có thể đưa H1, mô tả, sản phẩm và liên kết vào response ban đầu; JavaScript vẫn đảm nhiệm tương tác. Sau khi sửa, kiểm tra response HTML, DOM sau render, Network, Console, URL Inspection, status code, canonical, robots và structured data.

## 18. Ghi nhớ

- HTML nguồn là response từ máy chủ; DOM là cây tài liệu do trình duyệt tạo và cập nhật.
- DOM sau render có thể chứa nội dung và liên kết được JavaScript tạo ra.
- Nội dung hiển thị, DOM và nội dung được Google index là ba khái niệm khác nhau.
- Google xử lý JavaScript qua crawl, render và index; render có thể bị trì hoãn hoặc gặp giới hạn.
- SSR, SSG và prerendering giúp nội dung chính có sẵn trong HTML nguồn; hydration bổ sung tương tác.
- CSR vẫn có thể được Google render nhưng cần kiểm tra API, script, tài nguyên và URL.
- Dùng thẻ a với href, URL riêng và History API cho điều hướng SPA.
- Kiểm tra HTTP status, canonical, robots, title, structured data và lỗi JavaScript.
- Dùng URL Inspection và Rich Results Test để kiểm tra rendered HTML.
- Ưu tiên nội dung chính dễ truy cập, có trong HTML và không phụ thuộc thao tác hoặc trạng thái phiên.

## Tài liệu tham khảo

Các tài liệu dưới đây là hướng dẫn chính thức của Google Search Central. Nội dung và giao diện công cụ có thể thay đổi; kiểm tra tài liệu hiện hành khi triển khai:

1. [Google Search Central: Understand the JavaScript SEO Basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics) — quy trình crawl, render, index và các thực hành SEO cho JavaScript.
2. [Google Search Central: Fix Search-Related JavaScript Problems](https://developers.google.com/search/docs/crawling-indexing/javascript/fix-search-javascript) — quy trình kiểm tra rendered DOM, lỗi JavaScript, soft 404, SPA, cache và tài nguyên.
3. [Google Search Central: Dynamic Rendering as a Workaround](https://developers.google.com/search/docs/crawling-indexing/javascript/dynamic-rendering) — giới hạn của dynamic rendering và khuyến nghị SSR, static rendering, hydration.
4. [Google Search Central: Links Best Practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) — cách tạo liên kết có thể crawl bằng HTML.
5. [Google Search Central: JavaScript and Links FAQ](https://developers.google.com/search/blog/2020/05/frequently-asked-questions-about) — phát hiện liên kết trước và sau khi JavaScript chạy, URL fragment và History API.
6. [Google Search Console Help: URL Inspection Tool](https://support.google.com/webmasters/answer/9012289) — kiểm tra cách Google thu thập và xử lý URL.
7. [Google Search Central: Structured Data General Guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies) — yêu cầu dữ liệu có cấu trúc phải phản ánh nội dung thực tế.
