# Kiểm tra nội dung và liên kết phụ thuộc JavaScript

Nhiều website hiện đại dùng JavaScript để tải dữ liệu, tạo nội dung, điều hướng và cập nhật giao diện sau khi trình duyệt nhận HTML ban đầu. Cách triển khai này có thể mang lại trải nghiệm tương tác tốt, nhưng cũng tạo thêm một bước cần kiểm tra trong SEO: công cụ tìm kiếm có lấy được tài nguyên, thực thi mã và nhìn thấy nội dung cùng liên kết quan trọng hay không?

Một trang mở bình thường trong trình duyệt của người dùng chưa chứng minh crawler nhìn thấy cùng nội dung. Trình duyệt có thể đang đăng nhập, giữ dữ liệu trong bộ nhớ đệm, có cookie, chạy một thao tác tương tác hoặc nhận phản hồi API mà crawler không có. Ngược lại, việc nội dung được tạo bằng JavaScript không tự động khiến trang không thể xuất hiện trong tìm kiếm. Google Search có khả năng render JavaScript, nhưng website cần bảo đảm mã, tài nguyên, URL và dữ liệu được triển khai theo cách crawler có thể xử lý.

Bài học này thuộc chương **JavaScript và render** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn cách hiểu quy trình crawl–render–index, phân biệt CSR, SSR và SSG, kiểm tra nội dung và liên kết được JavaScript tạo, xử lý lazy loading và SPA routing, kiểm tra metadata cùng mã phản hồi, và chẩn đoán khác biệt giữa trang người dùng thấy với HTML đã render cho công cụ tìm kiếm.

## 1. Vì sao JavaScript ảnh hưởng đến khả năng tìm kiếm?

JavaScript có thể thay đổi nội dung và cấu trúc trang sau khi HTML ban đầu được tải. Ví dụ:

- Lấy thông tin sản phẩm từ API rồi hiển thị tên, giá và tồn kho.
- Tạo danh sách bài viết sau khi tải dữ liệu.
- Thêm liên kết đến trang danh mục hoặc trang chi tiết.
- Thay đổi title, meta description hoặc canonical.
- Render nội dung theo route của ứng dụng đơn trang (SPA).
- Tải ảnh và nội dung bổ sung khi người dùng cuộn.
- Hiển thị nội dung sau khi kiểm tra trạng thái tài khoản hoặc quyền truy cập.

Nếu nội dung quan trọng chỉ xuất hiện sau một bước JavaScript nhưng bước đó lỗi, crawler có thể chỉ nhận được một HTML shell gần như rỗng. Nếu liên kết chỉ hoạt động qua sự kiện click mà không có URL trong thuộc tính href, crawler có thể không khám phá được trang đích.

### Các câu hỏi SEO cần trả lời

- HTML phản hồi ban đầu có chứa nội dung chính hay chỉ có một app shell?
- JavaScript và CSS cần thiết có thể được tải không?
- API cung cấp nội dung có phản hồi ổn định và không yêu cầu phiên người dùng riêng không?
- Nội dung chính có xuất hiện trong rendered HTML không?
- Liên kết có phải là liên kết HTML có href và URL hợp lệ không?
- Mỗi trang quan trọng có URL riêng, có thể tải trực tiếp và làm mới không?
- Metadata, canonical và robots directives có nhất quán giữa HTML ban đầu và bản render không?
- Trang có trả mã HTTP phù hợp với nội dung thực tế không?

Không nên chỉ kiểm tra bằng cách mở trang trên trình duyệt đã đăng nhập. Cần xem cả phản hồi ban đầu, DOM sau render và cách công cụ tìm kiếm nhìn thấy URL.

## 2. Google xử lý trang JavaScript như thế nào?

Google mô tả quy trình xử lý ứng dụng JavaScript qua ba giai đoạn chính: crawling, rendering và indexing. Việc render có thể diễn ra sau khi crawler lấy HTML, tùy vào hàng đợi và tài nguyên xử lý của hệ thống.

### Giai đoạn 1: Crawling

Googlebot yêu cầu URL và nhận phản hồi HTTP. Ở bước này, hệ thống đọc HTML ban đầu và có thể phát hiện nội dung, metadata và liên kết đã có sẵn trong phản hồi.

Với website server-rendered hoặc trang HTML truyền thống, nội dung chính thường đã có trong HTML nên crawler có thể đọc ngay mà không phải chờ JavaScript tạo ra.

Với mô hình app shell, HTML ban đầu có thể chỉ chứa một phần tử gốc và các file script. Nội dung thực tế được tạo sau khi JavaScript chạy.

### Giai đoạn 2: Rendering

Google đưa các trang đủ điều kiện vào hàng đợi render. Googlebot sử dụng Web Rendering Service (WRS), dựa trên Chromium không giao diện, để thực thi JavaScript và tạo DOM đã render.

Một số điểm cần nhớ:

- Việc render có thể diễn ra sau lần crawl ban đầu, không nhất thiết ngay lập tức.
- Trang có thể phải chờ trong hàng đợi render.
- Google có thể bỏ qua tài nguyên không cần thiết cho nội dung chính.
- Nếu JavaScript lỗi, API không phản hồi hoặc tài nguyên bị chặn, nội dung sau render có thể thiếu.
- HTML sau render có thể chứa liên kết mà crawler tiếp tục phát hiện.

Google hiện sử dụng phiên bản Chromium evergreen cho quá trình render, nhưng website vẫn cần kiểm tra tương thích API, tải tài nguyên và kết quả DOM.

### Giai đoạn 3: Indexing

Google phân tích nội dung có thể đọc được sau quá trình xử lý, cùng các tín hiệu như title, metadata, canonical và cấu trúc trang. Nội dung được render có thể được dùng trong quá trình lập chỉ mục.

Được render không đồng nghĩa trang chắc chắn được index. Trang vẫn có thể không được lập chỉ mục vì nội dung trùng lặp, chất lượng, canonical, noindex hoặc các lý do khác.

### Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Googlebot yêu cầu URL"] --> B["Nhận HTTP response và HTML ban đầu"]
    B --> C["Phân tích HTML, metadata và liên kết sẵn có"]
    C --> D{"Trang cần xử lý JavaScript?"}
    D -->|Không hoặc nội dung đã có| E["Có thể tiếp tục xử lý nội dung"]
    D -->|Có| F["Đưa vào hàng đợi render"]
    F --> G["WRS thực thi JavaScript"]
    G --> H["Tạo rendered DOM"]
    H --> I["Phân tích nội dung và liên kết sau render"]
    E --> J["Xử lý indexing"]
    I --> J
    J --> K["Đánh giá canonical, chất lượng và điều kiện index"]
    K --> L["Có thể được đưa vào chỉ mục"]
~~~

Sơ đồ mô tả khái quát. Trình tự và thời điểm xử lý thực tế có thể khác nhau tùy URL, phản hồi và tài nguyên của hệ thống tìm kiếm.

## 3. Phân biệt HTML ban đầu và rendered HTML

Đây là hai phiên bản cần so sánh khi kiểm tra website dùng JavaScript.

### HTML ban đầu (source response)

Là nội dung máy chủ gửi về khi crawler hoặc trình duyệt yêu cầu URL. Có thể xem bằng View Source hoặc lấy trực tiếp bằng công cụ HTTP.

HTML ban đầu thường cho biết:

- Title và meta description ban đầu.
- Meta robots.
- Canonical được server khai báo.
- Nội dung server-rendered.
- Liên kết có sẵn trong phản hồi.
- Các file CSS và JavaScript được tham chiếu.
- Phần tử gốc của ứng dụng và dữ liệu nhúng ban đầu.

### Rendered HTML / DOM

Là cấu trúc tài liệu sau khi trình duyệt hoặc môi trường render thực thi JavaScript và cập nhật DOM.

Rendered DOM có thể bao gồm:

- Nội dung được tải từ API.
- Danh sách sản phẩm hoặc bài viết được tạo động.
- Liên kết được JavaScript chèn vào.
- Metadata được cập nhật.
- Nội dung hiển thị sau hydration.
- Trạng thái giao diện sau khi dữ liệu tải xong.

### Bảng so sánh

| Nội dung cần kiểm tra | HTML ban đầu | Rendered DOM |
|---|---|---|
| Title | Giá trị server gửi | Giá trị sau khi JavaScript có thể thay đổi |
| Meta description | Giá trị ban đầu | Có thể được script cập nhật |
| Canonical | Tín hiệu nên khai báo rõ từ đầu | Có thể bị script thêm hoặc thay đổi |
| Nội dung chính | Có thể có đầy đủ hoặc chỉ app shell | Nội dung sau khi script thực thi |
| Liên kết | Link có trong response ban đầu | Link được thêm hoặc thay đổi sau render |
| Dữ liệu sản phẩm | Dữ liệu server nhúng sẵn nếu có | Dữ liệu được tải và render từ API |
| Trạng thái lỗi | HTTP response và HTML ban đầu | Có thể xuất hiện lỗi ứng dụng sau render |

Một trang có thể có title đúng nhưng nội dung chính trống; hoặc nội dung đầy đủ sau render nhưng canonical bị JavaScript thay đổi sang URL khác. Vì vậy, không chỉ kiểm tra một phiên bản.

### Ví dụ app shell

HTML ban đầu:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <title>Đang tải...</title>
  <script type="module" src="/assets/app.js"></script>
</head>
<body>
  <div id="app"></div>
</body>
</html>
~~~

Sau khi JavaScript chạy, DOM có thể trở thành:

~~~html
<main>
  <h1>Phần mềm quản lý kho cho chuỗi bán lẻ</h1>
  <p>Quản lý tồn kho, nhập xuất và nhiều chi nhánh.</p>
  <a href="/bang-gia/">Xem bảng giá</a>
</main>
~~~

Nếu ứng dụng không render vì lỗi script hoặc API, crawler có thể chỉ nhìn thấy phần tử app rỗng và không thấy nội dung hay liên kết quan trọng.

## 4. Phân biệt CSR, SSR, SSG và hydration

Cách website tạo HTML ảnh hưởng đến việc nội dung xuất hiện ở thời điểm nào.

### Client-side rendering (CSR)

CSR là mô hình trong đó trình duyệt nhận HTML khung và dùng JavaScript để tạo nội dung chính.

Ưu điểm:

- Phù hợp với ứng dụng tương tác nhiều.
- Có thể chuyển màn hình nhanh sau lần tải ban đầu.
- Tách giao diện và dữ liệu qua API.
- Dễ xây dựng trải nghiệm ứng dụng đơn trang.

Rủi ro cần kiểm tra:

- Nội dung chính chưa có trong HTML ban đầu.
- Script tải chậm hoặc lỗi.
- API không truy cập được với crawler.
- Link không được tạo thành phần tử anchor có href.
- Nội dung chỉ xuất hiện sau thao tác người dùng.
- Metadata và status code khó đồng bộ theo route.

CSR vẫn có thể được Google render, nhưng phụ thuộc vào khả năng tải và thực thi JavaScript. Các công cụ tìm kiếm khác có thể có khả năng xử lý khác nhau.

### Server-side rendering (SSR)

SSR tạo HTML chứa nội dung ở máy chủ trước khi gửi cho trình duyệt. JavaScript phía client có thể tiếp tục kích hoạt tương tác sau đó.

Ưu điểm:

- Nội dung chính có trong phản hồi ban đầu.
- Crawler và người dùng có thể nhận nội dung sớm hơn.
- Giảm phụ thuộc vào việc render để phát hiện nội dung cơ bản.
- Có thể tạo title, canonical và mã HTTP theo từng URL ngay trên server.

Điểm cần kiểm tra:

- HTML server-render có khớp với giao diện sau hydration không?
- Dữ liệu server và client có cùng trạng thái không?
- Có lỗi hydration khiến nội dung biến mất hoặc thay đổi không?
- Mỗi route có trả đúng title, canonical và status code không?

### Static site generation (SSG)

SSG tạo HTML trước khi người dùng yêu cầu trang, thường trong quá trình build hoặc publish. Máy chủ phân phối HTML tĩnh và tài nguyên liên quan.

Ưu điểm:

- Nội dung có sẵn trong HTML.
- Phản hồi thường ổn định và dễ cache.
- Ít phụ thuộc vào API ở thời điểm crawler truy cập.
- Phù hợp với nội dung ít thay đổi hoặc có quy trình build rõ.

Điểm cần kiểm tra:

- Nội dung có được build lại khi dữ liệu thay đổi không?
- Trang mới có được publish đúng URL không?
- Có stale content do cache hoặc build chưa cập nhật không?
- Các route động có được tạo đầy đủ không?

### Hydration

Hydration là quá trình JavaScript phía client gắn hành vi tương tác vào HTML đã được SSR hoặc SSG tạo trước.

HTML có thể hiển thị nội dung ngay cả khi JavaScript chưa hoàn tất. Nếu hydration lỗi, giao diện có thể mất tương tác hoặc bị thay thế bằng trạng thái lỗi. Cần kiểm tra xem nội dung cơ bản có còn hiện diện và liên kết có hoạt động không.

### Bảng lựa chọn theo loại trang

| Loại trang | Phương án thường phù hợp | Lý do |
|---|---|---|
| Bài viết, tài liệu, trang kiến thức | SSR hoặc SSG | Nội dung chính có sẵn trong HTML |
| Trang danh mục và sản phẩm | SSR, SSG hoặc hybrid | Cần nội dung, metadata và URL ổn định |
| Dashboard sau đăng nhập | CSR thường phù hợp | Không phải nội dung tìm kiếm công khai |
| Trang giải pháp và landing page | SSR hoặc SSG | Nội dung và CTA cần được khám phá |
| Ứng dụng tương tác có route công khai | Hybrid hoặc SSR kết hợp hydration | Cân bằng trải nghiệm và khả năng crawl |

Không có một kiến trúc bắt buộc cho mọi website. Cần chọn dựa trên tính chất nội dung, tốc độ cập nhật, trải nghiệm và khả năng vận hành.

## 5. Đảm bảo nội dung chính có thể được đọc sau render

Nội dung SEO quan trọng nên xuất hiện ổn định trong HTML mà crawler có thể xử lý. Nếu nội dung chỉ xuất hiện sau thao tác click, hover hoặc đăng nhập, crawler có thể không nhìn thấy phần cần thiết.

### Những nội dung cần kiểm tra

- H1 và phần giới thiệu chính.
- Mô tả sản phẩm hoặc dịch vụ.
- Giá, điều kiện và thông tin quan trọng.
- Nội dung bài viết.
- Danh sách sản phẩm hoặc bài liên quan.
- FAQ và câu trả lời.
- Thông tin địa phương.
- Liên kết đến trang liên quan.
- Metadata và dữ liệu có cấu trúc.

### Nội dung tải từ API

Nếu trang gọi API để lấy dữ liệu, kiểm tra:

- Endpoint có thể truy cập khi crawler render không?
- API có yêu cầu cookie hoặc token phiên của người dùng không?
- Response có trả dữ liệu ổn định không?
- Có giới hạn IP, WAF hoặc rate limit chặn request không?
- Dữ liệu có được tải đủ nhanh và trước khi render hoàn tất không?
- Lỗi API có khiến ứng dụng hiển thị trang trắng không?
- API có trả nội dung khác nhau theo địa lý hoặc trạng thái đăng nhập không?

Không đưa dữ liệu riêng tư vào HTML công khai chỉ để phục vụ SEO. Nội dung cần index phải là nội dung được phép công khai.

### Tránh nội dung phụ thuộc thao tác

Không nên yêu cầu người dùng phải click “Xem thêm”, mở tab hoặc cuộn đến một vùng tùy ý mới tải nội dung cốt lõi mà crawler cần đọc.

Nếu dùng tab hoặc accordion, có thể dùng JavaScript để thay đổi cách hiển thị nhưng nội dung cần thiết nên có trong DOM và có thể truy cập mà không phải đăng nhập hoặc thực hiện một tương tác không thể tự động hóa.

Ví dụ:

~~~html
<section>
  <h2>Điều kiện sử dụng</h2>
  <div id="terms">
    <p>Gói dịch vụ áp dụng cho tối đa 5 kho.</p>
  </div>
</section>
~~~

Nếu nội dung chỉ được thêm vào DOM sau một sự kiện click, hãy kiểm tra xem crawler có thể nhìn thấy nó hay không. Với nội dung quan trọng, nên render sẵn và dùng CSS/ARIA cùng JavaScript để điều khiển trạng thái hiển thị phù hợp.

## 6. Kiểm tra liên kết được JavaScript tạo

Google có thể phát hiện liên kết được JavaScript chèn vào trang sau khi render, miễn là liên kết dùng markup có thể crawl.

### Mẫu liên kết nên dùng

~~~html
<a href="/giai-phap/quan-ly-kho/">Giải pháp quản lý kho</a>
~~~

JavaScript có thể tạo liên kết này:

~~~javascript
const link = document.createElement("a");
link.href = "/giai-phap/quan-ly-kho/";
link.textContent = "Giải pháp quản lý kho";
document.querySelector("nav").appendChild(link);
~~~

Điểm quan trọng là DOM cuối cùng có phần tử a với thuộc tính href chứa URL có thể phân giải.

### Các mẫu nên tránh

~~~html
<span onclick="location.href='/giai-phap/quan-ly-kho/'">
  Giải pháp quản lý kho
</span>

<a onclick="goToProduct('abc')">Xem sản phẩm</a>

<a href="javascript:goTo('/san-pham/abc/')">Sản phẩm ABC</a>
~~~

Các mẫu này dựa vào sự kiện script thay vì một URL thực trong href. Crawler có thể không trích xuất được đích đến đáng tin cậy.

### Kiểm tra link trong rendered DOM

- Phần tử là a.
- Có thuộc tính href.
- URL đích là URL hợp lệ.
- Không dùng javascript: làm URL đích.
- URL không chỉ là fragment dùng để tải một trang khác.
- Liên kết không yêu cầu thao tác tương tác để được tạo.
- Anchor text mô tả đúng nội dung đích.
- URL đích trả phản hồi phù hợp.

### Không phải mọi nút đều cần là link

Nút dùng để thực hiện hành động trong trang, chẳng hạn mở modal hoặc gửi biểu mẫu, có thể dùng button. Nếu mục đích là điều hướng đến một URL khác, nên dùng anchor có href. Phân biệt đúng ngữ nghĩa giúp cả người dùng, công nghệ hỗ trợ và crawler hiểu hành vi.

## 7. Quản lý route trong Single-page Application

SPA thường thay đổi nội dung mà không tải lại toàn bộ tài liệu. Điều này có thể hoạt động tốt cho người dùng nhưng cần bảo đảm mỗi trang công khai có URL riêng và có thể được yêu cầu trực tiếp.

### Dùng History API

Với các trang khác nhau, dùng URL đường dẫn thực và History API thay vì dùng fragment để thay thế nội dung.

Nên:

~~~html
<nav>
  <a href="/san-pham/">Sản phẩm</a>
  <a href="/dich-vu/">Dịch vụ</a>
</nav>
~~~

Ứng dụng có thể bắt sự kiện click và dùng history.pushState để điều hướng phía client, nhưng href vẫn phải là URL thật.

Ví dụ:

~~~javascript
function navigate(event) {
  const link = event.target.closest("a[href]");
  if (!link || link.origin !== location.origin) return;

  event.preventDefault();
  history.pushState({}, "", link.href);
  renderRoute(location.pathname);
}

document.addEventListener("click", navigate);

window.addEventListener("popstate", () => {
  renderRoute(location.pathname);
});
~~~

Đây chỉ là ví dụ khái niệm. Ứng dụng thực tế cần xử lý tải dữ liệu, trạng thái lỗi, scroll, focus và các điều kiện điều hướng.

### Tránh hash routing cho nội dung trang riêng

Không dùng URL kiểu:

~~~text
https://www.example.com/#/san-pham/abc
~~~

nếu fragment được dùng để tải một tài liệu khác với nội dung của URL gốc. Fragment vốn dùng để tham chiếu một phần trong cùng tài liệu, không phải cách ổn định để tạo route nội dung riêng cho tìm kiếm.

### Mỗi route phải tải trực tiếp được

Khi người dùng hoặc crawler mở trực tiếp:

~~~text
https://www.example.com/san-pham/abc/
~~~

máy chủ cần trả phản hồi phù hợp và ứng dụng phải render đúng trang, không chỉ hoạt động khi người dùng đi từ trang chủ.

Kiểm tra:

- Refresh route có trả đúng nội dung không?
- Mở URL trong tab mới có hoạt động không?
- Server có fallback về app shell nhưng vẫn trả 200 cho URL không tồn tại không?
- Route không tồn tại có trả 404 phù hợp không?
- Canonical và title có được cập nhật theo route không?
- Back/forward có khôi phục trạng thái đúng không?

### Xử lý 404 trong SPA

Nếu mọi URL đều trả 200 và ứng dụng chỉ hiển thị “Không tìm thấy trang”, crawler có thể coi đây là soft 404.

Nên cấu hình server hoặc framework để URL không tồn tại trả mã 404 phù hợp. Nếu không thể, cần triển khai giải pháp theo hướng dẫn công cụ tìm kiếm, chẳng hạn chuyển đến URL 404 thật hoặc đặt noindex đúng cách cho trang lỗi. Không để trang lỗi trả 200 với nội dung rỗng.

## 8. Xử lý lazy loading và nội dung tải khi cuộn

Lazy loading giúp giảm tải ban đầu bằng cách chỉ tải ảnh hoặc nội dung khi cần. Tuy nhiên, nếu nội dung quan trọng chỉ tải sau một thao tác mà crawler không thực hiện, nội dung có thể không xuất hiện trong rendered HTML.

### Lazy loading hình ảnh

Với ảnh, có thể dùng:

~~~html
<img
  src="/images/may-loc-khong-khi-abc.webp"
  loading="lazy"
  alt="Máy lọc không khí ABC"
>
~~~

Đảm bảo URL ảnh thực nằm trong src hoặc thuộc tính được xử lý đúng. Với ảnh quan trọng trong màn hình đầu tiên, cân nhắc không lazy-load nếu làm chậm nội dung chính.

### Lazy loading nội dung

Nếu dùng IntersectionObserver để tải phần nội dung khi tiến gần viewport, hãy bảo đảm cơ chế có thể hoạt động trong môi trường render của crawler và nội dung xuất hiện khi vùng đó được đưa vào viewport.

Không nên yêu cầu crawler click nút hoặc cuộn vô hạn để khám phá nội dung chính. Với danh sách dài, hãy tạo URL phân trang có thể truy cập và liên kết tuần tự giữa các trang.

### Phân trang

Ví dụ:

~~~html
<nav aria-label="Phân trang">
  <a href="/bai-viet/">1</a>
  <a href="/bai-viet/page/2/">2</a>
  <a href="/bai-viet/page/3/">3</a>
</nav>
~~~

Mỗi trang cần URL riêng và nội dung tương ứng. Không canonical tất cả trang phân trang về trang đầu nếu các trang chứa tập nội dung khác nhau.

### Kiểm tra nội dung sau lazy load

- Nội dung có xuất hiện trong rendered HTML không?
- Ảnh có URL thực và alt phù hợp không?
- Nội dung có phụ thuộc click hoặc hover không?
- Có đường dẫn đến các trang tiếp theo không?
- URL phân trang có thể mở trực tiếp không?
- Nội dung có bị lặp hoặc thiếu do API phân trang không?

## 9. Bảo đảm JavaScript, CSS và API có thể được tải

Crawler cần truy cập tài nguyên cần thiết để render trang. Nếu robots.txt hoặc lớp bảo vệ chặn file script, stylesheet hay API, nội dung sau render có thể không đầy đủ.

### Kiểm tra robots.txt

Xem các đường dẫn chứa tài nguyên quan trọng:

~~~text
/assets/
/static/
/api/public/
~~~

Không chặn nhầm JavaScript hoặc CSS mà crawler cần để hiểu bố cục và nội dung. Cũng không cần mở mọi API nội bộ; chỉ cho phép những endpoint chứa nội dung công khai cần render.

### Kiểm tra lỗi tải tài nguyên

Trong log hoặc công cụ developer, xem:

- JavaScript trả 404, 403 hoặc 5xx.
- CSS bị chặn hoặc lỗi MIME type.
- API trả lỗi hoặc timeout.
- Request bị CORS hoặc CSP ngăn trong môi trường trình duyệt.
- File script bị chặn bởi WAF.
- Tài nguyên bị redirect không cần thiết.
- Tài nguyên quan trọng tải từ hostname không ổn định.

### Không phụ thuộc vào cookie của người dùng

Nội dung công khai cần index không nên yêu cầu cookie đăng nhập, token phiên cá nhân hoặc trạng thái local storage chỉ có ở trình duyệt của một người dùng cụ thể.

Nếu API chỉ trả dữ liệu sau khi đăng nhập, crawler có thể nhận trang rỗng hoặc trạng thái chưa xác thực. Nội dung riêng tư cần được bảo vệ; nội dung công khai cần được phục vụ công khai theo thiết kế.

## 10. Kiểm tra title, meta description và canonical được JavaScript cập nhật

JavaScript có thể thay đổi metadata, nhưng cách triển khai phải nhất quán.

### Title và meta description

Google có thể xử lý title và meta description được JavaScript cập nhật. Tuy nhiên, nên tạo metadata chính xác ngay trong HTML ban đầu nếu có thể.

Ví dụ:

~~~html
<head>
  <title>Phần mềm quản lý kho cho chuỗi bán lẻ | ABC</title>
  <meta
    name="description"
    content="Quản lý tồn kho, nhập xuất và nhiều chi nhánh với phần mềm ABC."
  >
</head>
~~~

Nếu mọi route đều có title mặc định “Ứng dụng ABC” và chỉ đổi sau khi script chạy, cần kiểm tra rendered DOM và bảo đảm mỗi URL có title riêng, chính xác.

### Canonical

Khuyến nghị khai báo canonical trong HTML ban đầu. Nếu JavaScript thay đổi canonical, không được đổi sang một URL khác với URL canonical đã khai báo trong HTML ban đầu.

Nếu HTML ban đầu chưa có canonical và bắt buộc phải thêm bằng JavaScript, hãy bảo đảm chỉ có một thẻ canonical trong DOM cuối cùng và URL được tạo chính xác.

Ví dụ cần tránh:

~~~html
<!-- HTML ban đầu -->
<link rel="canonical" href="https://www.example.com/san-pham/abc/">
~~~

~~~javascript
// Script đổi canonical sang URL khác
document.querySelector('link[rel="canonical"]').href =
  "https://www.example.com/danh-muc/";
~~~

Cấu hình này gửi hai tín hiệu mâu thuẫn và có thể dẫn đến kết quả không mong muốn.

### Robots meta

Đặc biệt cẩn trọng nếu HTML ban đầu có:

~~~html
<meta name="robots" content="noindex">
~~~

Google có thể bỏ qua render và thực thi JavaScript khi đã thấy noindex. Vì vậy, không nên dựa vào JavaScript để xóa noindex sau đó nếu mục tiêu là cho trang được index.

Nếu trang cần index, hãy bảo đảm HTML ban đầu không có noindex ngoài ý muốn. Nếu trang cần noindex, khai báo rõ ràng và nhất quán.

## 11. Dữ liệu có cấu trúc được tạo bằng JavaScript

Google có thể xử lý structured data được tạo bằng JavaScript, bao gồm JSON-LD được chèn vào DOM sau khi render.

Ví dụ JSON-LD:

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc không khí ABC",
  "description": "Máy lọc không khí cho phòng khách",
  "brand": {
    "@type": "Brand",
    "name": "ABC"
  }
}
</script>
~~~

### Các điểm cần kiểm tra

- Structured data có xuất hiện trong rendered HTML không?
- Nội dung JSON-LD có hợp lệ không?
- Dữ liệu có khớp nội dung hiển thị cho người dùng không?
- Có khai báo trùng hoặc mâu thuẫn giữa HTML và JSON-LD không?
- Giá, tồn kho, đánh giá và thông tin sản phẩm có còn chính xác không?
- Dữ liệu có được cập nhật khi API trả giá trị mới không?

Không thêm dữ liệu có cấu trúc chỉ để tạo rich result nếu thông tin không xuất hiện hoặc không đúng với nội dung trang. Structured data hợp lệ cũng không bảo đảm kết quả tìm kiếm sẽ hiển thị rich result.

Dùng Rich Results Test và URL Inspection để kiểm tra dữ liệu mà công cụ tìm kiếm có thể đọc sau render.

## 12. HTTP status code trong ứng dụng JavaScript

Mã HTTP được gửi từ máy chủ có ý nghĩa quan trọng. Một trang không tồn tại không nên trả 200 chỉ vì SPA luôn trả cùng một app shell.

| Mã phản hồi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| 200 | Request thành công | Nội dung phải thực sự tồn tại và hợp lệ |
| 301/308 | Chuyển hướng vĩnh viễn | Dùng khi URL đã chuyển hẳn |
| 302/307 | Chuyển hướng tạm thời | Chỉ dùng khi đúng mục đích tạm thời |
| 404 | Không tìm thấy | Dùng cho URL không tồn tại |
| 410 | Nội dung đã bị gỡ | Dùng khi URL đã bị loại bỏ |
| 401 | Cần xác thực | Phù hợp với nội dung riêng tư |
| 403 | Truy cập bị từ chối | Kiểm tra quyền và quy tắc bảo vệ |
| 429 | Quá nhiều request | Kiểm tra rate limit |
| 5xx | Lỗi máy chủ | Điều tra backend, API, CDN hoặc hosting |

### Soft 404 trong SPA

Ví dụ route /san-pham/khong-ton-tai/ vẫn trả HTTP 200, sau đó JavaScript hiển thị:

~~~html
<h1>Không tìm thấy sản phẩm</h1>
<p>Sản phẩm này không tồn tại.</p>
~~~

Đây có thể bị xem là soft 404 vì máy chủ trả mã thành công cho một trang không tồn tại. Cách tốt nhất là để server hoặc framework trả 404 thực sự cho route đó.

Nếu không thể, cần dùng phương án phù hợp theo hướng dẫn của Google, chẳng hạn chuyển đến URL 404 thật hoặc thêm robots noindex cho trang lỗi. Không nên để tất cả URL lỗi trả 200.

## 13. Các lỗi JavaScript thường làm nội dung không xuất hiện

### JavaScript runtime error

Một lỗi trong script có thể dừng quá trình render hoặc làm một phần ứng dụng không chạy.

Kiểm tra console, stack trace và lỗi theo route. Không chỉ kiểm tra trang chủ; một lỗi có thể chỉ xuất hiện trên trang sản phẩm hoặc khi API trả dữ liệu rỗng.

### API timeout hoặc response sai cấu trúc

Ứng dụng có thể chờ API mãi hoặc không xử lý response lỗi. Khi đó, crawler chỉ thấy skeleton hoặc spinner.

Cần có trạng thái lỗi rõ ràng, timeout hợp lý và nội dung fallback phù hợp. Không render dữ liệu giả hoặc thông tin không chính xác khi API thất bại.

### Hydration mismatch

HTML do server tạo khác với DOM mà client mong đợi. Framework có thể phát cảnh báo, thay thế nội dung hoặc render lại toàn bộ vùng.

Kiểm tra:

- Dữ liệu server và client có nhất quán không?
- Thời gian, ngẫu nhiên hoặc trạng thái cá nhân có làm HTML khác nhau không?
- Có phần tử HTML lồng sai cấu trúc không?
- Nội dung có biến mất khi hydration không?
- Metadata có bị thay đổi ngoài ý muốn không?

### Tài nguyên bị chặn

Script hoặc API quan trọng có thể bị robots.txt, WAF, firewall hoặc quyền truy cập chặn.

Kiểm tra cả log edge/CDN và log máy chủ, không chỉ nhìn lỗi trong trình duyệt cá nhân.

### Nội dung chỉ tải sau tương tác

Nội dung chỉ xuất hiện sau click, hover, scroll hoặc đăng nhập có thể không được render như mong đợi.

Đưa nội dung quan trọng vào DOM ban đầu hoặc tải theo cơ chế có thể được môi trường render xử lý, không dựa vào hành động người dùng bắt buộc.

### Cache JavaScript cũ

Googlebot có thể cache tài nguyên JavaScript và CSS. Nếu tên file không đổi nhưng nội dung thay đổi, WRS có thể dùng tài nguyên cũ trong một số tình huống.

Dùng content fingerprinting cho tài nguyên build, ví dụ app.8a3f1c.js, và cấu hình cache hợp lý để khi file thay đổi, URL tài nguyên cũng thay đổi.

## 14. Phân biệt lỗi render với lỗi index

Không phải mọi URL chưa index đều có nguyên nhân từ JavaScript.

| Dấu hiệu | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| HTML ban đầu rỗng, rendered DOM cũng rỗng | Script không chạy, API lỗi, tài nguyên bị chặn |
| HTML ban đầu rỗng nhưng rendered DOM đầy đủ | CSR đang hoạt động; kiểm tra độ ổn định và khả năng crawl |
| HTML ban đầu đầy đủ nhưng rendered DOM mất nội dung | Lỗi hydration hoặc script ghi đè DOM |
| Nội dung có nhưng link không có href | Cấu trúc link không crawlable |
| Link có href nhưng URL đích lỗi | Route, server fallback hoặc redirect |
| Nội dung và link có nhưng title/canonical sai | Metadata hoặc logic route |
| Render đầy đủ nhưng trang không index | Kiểm tra canonical, noindex, duplicate và chất lượng |
| Live test thấy nội dung nhưng dữ liệu index cũ | Có thể cần chờ crawl/render lại; live test không thay thế index data |

Hãy xác định chính xác thành phần nào bị thiếu trước khi thay đổi kiến trúc.

## 15. Quy trình kiểm tra trang JavaScript từng bước

### Bước 1: Chọn URL đại diện

Chọn một số URL từ từng loại trang: trang chủ, danh mục, sản phẩm, bài viết, trang giải pháp và route SPA. Bao gồm cả URL mới, URL quan trọng và URL từng gặp lỗi index.

### Bước 2: Kiểm tra HTTP response

Lấy URL trực tiếp và kiểm tra:

- Status code.
- Redirect.
- Content-Type.
- HTML ban đầu.
- Robots meta và canonical.
- Script, CSS và API được tham chiếu.

### Bước 3: So sánh HTML ban đầu với DOM sau render

Mở URL trong trình duyệt, xem DOM sau khi script chạy. So sánh H1, nội dung chính, link, title, canonical và structured data.

### Bước 4: Kiểm tra tài nguyên

Xem script, CSS, API có bị lỗi hoặc bị chặn không. Kiểm tra console, network request, WAF và log nếu cần.

### Bước 5: Kiểm tra liên kết

Xác nhận các liên kết quan trọng là anchor có href, URL hợp lệ và có thể mở trực tiếp.

### Bước 6: Kiểm tra route và status code

Mở trực tiếp từng route, refresh, dùng back/forward và thử URL không tồn tại. Xác nhận server trả mã HTTP đúng.

### Bước 7: Kiểm tra metadata và chỉ thị

Đối chiếu title, meta description, canonical, robots directives và hreflang giữa HTML ban đầu và rendered DOM.

### Bước 8: Dùng công cụ của Google

Dùng URL Inspection live test để xem Google có thể truy cập và render URL ra sao. Xem rendered HTML và ảnh chụp nếu công cụ cung cấp. Dùng Rich Results Test khi kiểm tra structured data.

### Bước 9: Sửa và kiểm tra lại

Sửa nguyên nhân cụ thể, deploy, kiểm tra lại HTML và DOM, sau đó theo dõi crawl và index. Không thay đổi nhiều yếu tố cùng lúc nếu cần tìm nguyên nhân.

~~~mermaid
flowchart TD
    A["Chọn URL đại diện"] --> B["Kiểm tra HTTP response và HTML ban đầu"]
    B --> C["Render JavaScript và xem DOM"]
    C --> D{"Nội dung chính có đầy đủ?"}
    D -->|Không| E["Kiểm tra script, API, tài nguyên, hydration"]
    D -->|Có| F{"Liên kết có href hợp lệ?"}
    F -->|Không| G["Sửa markup và route"]
    F -->|Có| H{"Metadata và status đúng?"}
    H -->|Không| I["Sửa title, canonical, robots, HTTP status"]
    H -->|Có| J["Kiểm tra URL Inspection và index"]
    E --> K["Deploy và test lại"]
    G --> K
    I --> K
    K --> J
~~~

## 16. Công cụ kiểm tra và cách sử dụng

### View Source

Dùng để xem HTML ban đầu mà máy chủ trả về. Hữu ích khi xác định nội dung có được server render hay không.

Không dùng tab Elements thay cho View Source, vì Elements thường hiển thị DOM sau khi JavaScript đã thay đổi.

### Chrome DevTools

Tab Network giúp kiểm tra:

- Request document.
- Script và stylesheet.
- API/fetch/XHR.
- Status code và thời gian tải.
- Tài nguyên bị chặn hoặc thất bại.
- Response body.

Tab Console giúp phát hiện lỗi JavaScript và cảnh báo hydration. Tab Elements cho thấy DOM sau khi script chạy.

### Google Search Console URL Inspection

Dùng live test để xem Google có thể truy cập và render URL hiện tại. Kiểm tra:

- Page fetch.
- Crawl allowed.
- Indexing allowed.
- Rendered HTML.
- Ảnh chụp trang nếu có.
- Tài nguyên bị chặn hoặc lỗi.

Live test không bảo đảm trang sẽ được lập chỉ mục. Nó cũng không nhất thiết phản ánh đúng phiên bản Google đã crawl trong quá khứ. So sánh với dữ liệu index và ngày crawl gần nhất.

### Rich Results Test

Dùng để kiểm tra structured data mà Google có thể đọc, bao gồm dữ liệu được tạo bằng JavaScript. Kết quả hợp lệ không bảo đảm rich result sẽ xuất hiện.

### Log máy chủ và CDN

Dùng log để biết crawler đã yêu cầu URL và tài nguyên nào, nhận status code gì và có bị WAF hoặc rate limit không. Phân biệt client IP với IP proxy/CDN khi phân tích.

## 17. Ví dụ thực hành: trang sản phẩm chỉ render sau API

Một website bán thiết bị gia dụng dùng SPA. Trang sản phẩm có URL /san-pham/may-loc-abc/.

### Hiện trạng

HTML ban đầu:

~~~html
<div id="app">
  <div class="loading">Đang tải sản phẩm...</div>
</div>
<script type="module" src="/assets/app.js"></script>
~~~

JavaScript gọi API /api/products/may-loc-abc. API trả thông tin tên sản phẩm, giá, mô tả và tồn kho.

Trong một số lần kiểm tra, API trả 403 do WAF nhận diện sai request tự động. Ứng dụng không xử lý lỗi nên trang chỉ hiển thị spinner.

### Chẩn đoán

- HTML ban đầu không có nội dung sản phẩm.
- API request bị 403 trong log.
- Rendered DOM không có H1 hoặc mô tả.
- Liên kết đến danh mục cũng được tạo sau khi API thành công.
- URL vẫn trả HTTP 200 do server luôn trả app shell.

### Hướng xử lý

1. Xác minh request bị chặn ở CDN, WAF hay API.
2. Điều chỉnh quyền truy cập cho dữ liệu sản phẩm công khai.
3. Thêm trạng thái lỗi rõ ràng nếu API thất bại.
4. Cân nhắc SSR hoặc pre-render nội dung sản phẩm quan trọng.
5. Đảm bảo H1, mô tả và liên kết chính có trong HTML hoặc rendered DOM ổn định.
6. Cấu hình URL sản phẩm không tồn tại trả 404 phù hợp.
7. Kiểm tra lại URL Inspection và log sau deploy.

Không nên chỉ thêm một đoạn mô tả tĩnh chung cho mọi sản phẩm. Nội dung phải đúng với sản phẩm thực tế.

## 18. Ví dụ thực hành: SPA điều hướng nhưng crawler không thấy link

Một trang danh mục có nút điều hướng đến trang sản phẩm:

~~~html
<div class="product-card" onclick="openProduct('abc')">
  <span>Máy lọc không khí ABC</span>
</div>
~~~

Người dùng có thể click và ứng dụng chuyển sang trang sản phẩm. Tuy nhiên, phần tử không có anchor href chứa URL đích.

### Vấn đề

- Crawler không có URL rõ ràng để trích xuất từ markup.
- Người dùng không thể mở link trong tab mới theo cách thông thường.
- Copy link hoặc truy cập bằng bàn phím không thuận tiện.
- Khả năng khám phá URL phụ thuộc vào script event.

### Cách sửa

~~~html
<article class="product-card">
  <h2>
    <a href="/san-pham/may-loc-abc/">Máy lọc không khí ABC</a>
  </h2>
</article>
~~~

Ứng dụng vẫn có thể dùng JavaScript để điều hướng phía client khi người dùng click, nhưng href phải chứa URL thực và server phải phục vụ route đó khi mở trực tiếp.

## 19. Ví dụ thực hành: title và canonical bị thay đổi sau render

Một ứng dụng SPA dùng chung HTML ban đầu cho mọi route:

~~~html
<head>
  <title>ABC Store</title>
  <link rel="canonical" href="https://www.example.com/">
</head>
~~~

JavaScript cập nhật title theo sản phẩm nhưng quên cập nhật canonical. Kết quả:

- Title của trang sản phẩm đã đúng.
- H1 và nội dung sản phẩm đã render.
- Canonical vẫn trỏ về trang chủ.

### Hướng xử lý

Tốt nhất, server hoặc framework tạo metadata đúng cho từng URL trong HTML ban đầu. Nếu buộc phải cập nhật bằng JavaScript, canonical trong rendered DOM không được mâu thuẫn với canonical ban đầu.

Kiểm tra:

- Mỗi route có URL chuẩn riêng khi cần.
- Canonical không bị tất cả route trỏ về trang chủ.
- Chỉ có một thẻ canonical.
- Sitemap và internal links trỏ đến URL chuẩn.
- URL Inspection cho thấy canonical Google chọn phù hợp sau khi được crawl lại.

## 20. Rendering và hiệu suất tải trang

SEO JavaScript không chỉ là câu chuyện crawler có chạy script hay không. Một trang phụ thuộc quá nhiều vào script, bundle lớn hoặc API chậm có thể làm trải nghiệm người dùng kém.

### Những yếu tố nên theo dõi

- Thời gian phản hồi document.
- Thời gian tải JavaScript.
- Kích thước bundle.
- Thời gian thực thi script.
- Thời gian API phản hồi.
- Nội dung chính xuất hiện khi nào.
- Lỗi runtime và hydration.
- Core Web Vitals theo dữ liệu người dùng thực tế khi có.

Không đồng nhất điểm Lighthouse với khả năng index. Một trang có thể render được nhưng hiệu suất kém; hoặc trang nhanh nhưng nội dung quan trọng không có trong DOM. Cần đánh giá cả khả năng khám phá, khả năng render và trải nghiệm.

### Cải thiện có trọng tâm

- Giảm JavaScript không cần thiết.
- Tách bundle theo route.
- Cache tài nguyên tĩnh hợp lý.
- Dùng content fingerprinting khi build.
- Tối ưu API và xử lý timeout.
- Ưu tiên render nội dung chính.
- Tránh tải dữ liệu trùng lặp.
- Giảm layout shift và trạng thái loading kéo dài.
- Không lazy-load nội dung cốt lõi theo cách crawler không thể tiếp cận.

## 21. Dynamic rendering có còn là giải pháp dài hạn?

Dynamic rendering là cách nhận diện bot và phục vụ phiên bản render sẵn cho crawler, trong khi người dùng nhận phiên bản client-side. Google từng mô tả đây là giải pháp tình thế cho website có vấn đề với nội dung JavaScript.

Google hiện xem dynamic rendering là workaround, không phải giải pháp dài hạn. Nên ưu tiên:

- Server-side rendering.
- Static rendering hoặc pre-rendering.
- Hydration trên HTML đã có nội dung.
- Kiến trúc hybrid theo loại trang.

Nếu hệ thống vẫn phải dùng dynamic rendering, cần bảo đảm nội dung bot và người dùng tương đương, tránh cloaking và duy trì phiên bản render không lỗi. Tuy nhiên, không nên xây dựng kiến trúc mới dựa trên dynamic rendering như phương án SEO mặc định.

## 22. Checklist kiểm tra nội dung và liên kết phụ thuộc JavaScript

### HTML ban đầu

- Có status code đúng.
- Có title và metadata cơ bản.
- Canonical được khai báo đúng.
- Robots directives không chặn index ngoài ý muốn.
- Nội dung chính có sẵn nếu kiến trúc hỗ trợ.
- Các liên kết quan trọng có thể được phát hiện.

### JavaScript và tài nguyên

- Script quan trọng tải thành công.
- Không có lỗi runtime ảnh hưởng nội dung.
- CSS/JS/API cần thiết không bị chặn.
- API công khai không phụ thuộc cookie cá nhân.
- Không có timeout hoặc response sai cấu trúc.
- Hydration không làm mất nội dung.
- Cache tài nguyên được quản lý phù hợp.

### Nội dung đã render

- H1 và nội dung chính xuất hiện.
- Nội dung sản phẩm/dịch vụ đúng dữ liệu.
- Không chỉ có spinner hoặc app shell.
- Nội dung quan trọng không phụ thuộc click bắt buộc.
- Structured data khớp nội dung hiển thị.
- Title, description, canonical và robots nhất quán.

### Liên kết và route

- Liên kết dùng phần tử a với href.
- URL đích có thể phân giải và mở trực tiếp.
- SPA dùng URL đường dẫn và History API phù hợp.
- Không dùng fragment để tải trang nội dung riêng.
- Route refresh hoạt động.
- URL không tồn tại trả 404 phù hợp.
- Liên kết đến trang quan trọng có trong DOM.

### Kiểm tra công cụ tìm kiếm

- Đã so sánh View Source và rendered DOM.
- URL Inspection live test thấy nội dung dự kiến.
- Đã kiểm tra tài nguyên bị chặn.
- Structured data được kiểm tra bằng công cụ phù hợp.
- Log máy chủ/CDN không cho thấy crawler bị chặn nhầm.
- Đã theo dõi crawl và index sau khi sửa.

## 23. Những sai lầm thường gặp

- **Cho rằng Google không chạy JavaScript:** Google có khả năng render JavaScript, nhưng vẫn có giới hạn và hàng đợi xử lý.
- **Cho rằng mọi bot đều render như Google:** các công cụ tìm kiếm và crawler bên thứ ba có khả năng khác nhau.
- **Chỉ kiểm tra giao diện trình duyệt:** người dùng đã đăng nhập có thể thấy dữ liệu mà crawler không thể tải.
- **Chỉ xem View Source:** bỏ qua nội dung và link được tạo sau render.
- **Chỉ xem Elements:** không biết HTML ban đầu có gì và metadata ban đầu được khai báo ra sao.
- **Dùng onclick thay anchor href:** làm URL đích khó được khám phá.
- **Dùng hash routing cho nội dung riêng:** tạo route không ổn định cho tìm kiếm.
- **Để mọi route trả 200:** URL không tồn tại có thể thành soft 404.
- **Chỉ tải nội dung sau click:** crawler có thể không thực hiện thao tác.
- **Chặn tài nguyên cần thiết:** làm rendered DOM thiếu nội dung hoặc cấu trúc.
- **Đặt noindex trong HTML rồi xóa bằng JavaScript:** Google có thể bỏ qua render sau khi thấy noindex.
- **Thay canonical khác với HTML ban đầu:** tạo tín hiệu mâu thuẫn.
- **Dựa vào dynamic rendering như kiến trúc dài hạn:** tăng độ phức tạp và nguy cơ nội dung bot/người dùng khác nhau.
- **Không xử lý API lỗi:** trang có thể hiển thị spinner hoặc nội dung rỗng.
- **Không kiểm tra cache JavaScript:** crawler có thể nhận tài nguyên cũ.
- **Đồng nhất render thành công với index:** nội dung vẫn phải đáp ứng các điều kiện lập chỉ mục khác.

## 24. Nguồn tham khảo chính thức

JavaScript và khả năng render của công cụ tìm kiếm có thể thay đổi theo thời gian. Khi triển khai, hãy đối chiếu tài liệu mới nhất:

- Google Search Central – [Understand the JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics): quy trình crawl, render, index; CSR, SSR, link, metadata, canonical và structured data.
- Google Search Central – [Fix search-related JavaScript problems](https://developers.google.com/search/docs/crawling-indexing/javascript/fix-search-javascript): chẩn đoán nội dung và tài nguyên không xuất hiện trong Search.
- Google Search Central – [Make your links crawlable](https://developers.google.com/search/docs/crawling-indexing/links-crawlable): cách tạo liên kết HTML có href để crawler khám phá URL.
- Google Search Central – [Dynamic rendering as a workaround](https://developers.google.com/search/docs/crawling-indexing/javascript/dynamic-rendering): giới hạn của dynamic rendering và các phương án dài hạn.
- Google Search Central – [Fix lazy-loaded content](https://developers.google.com/search/docs/crawling-indexing/javascript/lazy-loading): cách tải nội dung và hình ảnh để crawler có thể phát hiện.
- Search Console Help – [URL Inspection tool](https://support.google.com/webmasters/answer/9012289): kiểm tra khả năng truy cập, render và dữ liệu index của URL.

## Kết luận

Kiểm tra SEO cho website JavaScript cần so sánh HTML ban đầu với rendered DOM, xác nhận nội dung chính và liên kết có thể được crawler đọc, đồng thời kiểm tra route, mã HTTP, metadata và tài nguyên phụ thuộc.

Google có thể render JavaScript, nhưng website cần bảo đảm script và API hoạt động ổn định, nội dung quan trọng không phụ thuộc thao tác người dùng, liên kết dùng href thật và mỗi trang công khai có URL riêng. SSR, SSG hoặc kiến trúc hybrid có thể giảm phụ thuộc vào render phía client; CSR vẫn có thể hoạt động nếu được triển khai và kiểm thử đúng.

Khi gặp vấn đề, hãy xác định thành phần bị thiếu ở HTML ban đầu, rendered DOM, liên kết, metadata hay HTTP response. Dùng View Source, DevTools, URL Inspection, Rich Results Test và log máy chủ để tìm nguyên nhân. Sau khi sửa, kiểm tra lại trang thực tế và theo dõi crawl cùng index; render thành công là một bước quan trọng nhưng không bảo đảm trang sẽ được lập chỉ mục hoặc xếp hạng.
