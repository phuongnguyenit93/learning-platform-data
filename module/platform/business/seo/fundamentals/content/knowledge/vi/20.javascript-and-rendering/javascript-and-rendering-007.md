# Đánh giá lazy loading, infinite scroll và nội dung cần tương tác

Trong chương **JavaScript và render**, bài học này hướng dẫn đánh giá ba kiểu triển khai thường gặp trên website hiện đại: tải tài nguyên khi cần (lazy loading), cuộn vô hạn (infinite scroll) và nội dung chỉ xuất hiện sau một thao tác như nhấp, chọn tab hoặc gửi biểu mẫu. Các kỹ thuật này có thể giúp trang nhẹ hơn và trải nghiệm mượt hơn, nhưng nếu triển khai không phù hợp, crawler có thể không phát hiện nội dung, người dùng không thể mở liên kết trực tiếp hoặc trang bị khó sử dụng bằng bàn phím và công nghệ hỗ trợ.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Khi đánh giá lazy loading, infinite scroll và nội dung tương tác, cần xem đồng thời khả năng khám phá URL, khả năng kết xuất JavaScript, nội dung mà người dùng thực sự nhận được, hiệu năng và khả năng truy cập. Một trang đẹp khi người dùng thao tác chưa chắc đã cung cấp nội dung đầy đủ cho crawler hoặc người dùng truy cập trực tiếp.

Sau bài học, bạn có thể:

- Phân biệt lazy loading tài nguyên với trì hoãn nội dung chính.
- Chọn thời điểm và cách tải ảnh, iframe, video và nội dung dưới màn hình đầu tiên.
- Dùng native lazy loading hoặc `IntersectionObserver` đúng mục đích.
- Thiết kế infinite scroll đi kèm các URL phân trang có thể crawl và truy cập trực tiếp.
- Dùng History API để cập nhật URL khi người dùng di chuyển qua các trang nội dung.
- Đánh giá nội dung trong tab, accordion, bộ lọc, nút “Xem thêm” và biểu mẫu.
- Phân biệt nội dung có sẵn trong DOM với nội dung chỉ tải sau thao tác người dùng.
- Kiểm tra HTML ban đầu, rendered DOM, network, console và URL Inspection.
- Đánh giá tác động đến hiệu năng, accessibility và khả năng lập chỉ mục.

## 1. Ba kiểu triển khai và mục tiêu của chúng

| Kỹ thuật | Cách hoạt động | Lợi ích thường hướng đến | Rủi ro cần kiểm tra |
|---|---|---|---|
| Lazy loading | Chỉ tải tài nguyên hoặc nội dung khi sắp cần hiển thị | Giảm tải ban đầu, tiết kiệm băng thông và tài nguyên | Nội dung quan trọng không được tải nếu điều kiện kích hoạt không xảy ra |
| Infinite scroll | Tự tải và nối thêm nội dung khi người dùng cuộn gần cuối trang | Khám phá liên tục, giảm thao tác chuyển trang | Nội dung phía sau không có URL riêng hoặc crawler không phát hiện được |
| Nội dung cần tương tác | Chỉ hiện hoặc tải nội dung sau click, chọn, nhập hoặc submit | Giao diện gọn, cá nhân hóa và hỗ trợ chức năng | Nội dung phụ thuộc thao tác có thể không được crawler hoặc người dùng truy cập trực tiếp nhìn thấy |

Không nên đánh giá kỹ thuật chỉ bằng tên gọi. Một website có thể dùng lazy loading cho ảnh, infinite scroll cho danh sách bài viết và accordion cho phần FAQ trên cùng một trang. Cần kiểm tra cách từng thành phần được triển khai và mục tiêu của nó.

## 2. Cách crawler phát hiện và kết xuất nội dung JavaScript

Để đánh giá khả năng SEO, cần hiểu sự khác nhau giữa tải HTML, thực thi JavaScript và tương tác của người dùng.

### 2.1. Crawl và render là hai bước liên quan nhưng khác nhau

Một quy trình đơn giản:

1. Crawler phát hiện URL qua liên kết, sitemap hoặc nguồn khác.
2. Crawler gửi request và nhận response HTTP.
3. Công cụ tìm kiếm có thể đưa trang vào hàng đợi kết xuất nếu cần xử lý JavaScript.
4. Trình kết xuất tải tài nguyên được phép truy cập và thực thi JavaScript trong môi trường phù hợp.
5. Nội dung đã kết xuất được phân tích để phát hiện văn bản, liên kết và tín hiệu khác.
6. Công cụ tìm kiếm đánh giá nội dung và quyết định có lập chỉ mục hay không.

Không phải mọi nội dung xuất hiện trên trình duyệt sau khi người dùng thao tác đều chắc chắn được crawler phát hiện. Tài nguyên JavaScript, API và endpoint cần thiết phải có thể truy cập; ứng dụng cũng phải kết xuất nội dung một cách ổn định.

### 2.2. Crawler không tương tác như người dùng

Không nên dựa vào giả định Googlebot sẽ nhấp nút, nhập từ khóa, chọn bộ lọc hoặc cuộn trang như người dùng. Google Search không tương tác với trang để kích hoạt nội dung cần click hoặc swipe. Vì vậy, nếu nội dung chỉ được tải sau một thao tác, crawler có thể không thấy nội dung đó.

Nội dung có thể được tải tự động khi nó tiến gần vùng nhìn thấy (viewport), ví dụ qua native lazy loading hoặc `IntersectionObserver`. Tuy nhiên, cần kiểm tra cách triển khai thực tế và không để phần nội dung quan trọng phụ thuộc vào một hành động thủ công.

### 2.3. Nội dung trong HTML ban đầu và rendered DOM

Có thể có ba tình huống:

- **Có sẵn trong HTML ban đầu:** nội dung đã được server render; crawler và người dùng nhận được ngay khi tải trang.
- **Được JavaScript render tự động:** nội dung chưa có trong HTML ban đầu nhưng được tải và đưa vào DOM khi trang khởi tạo hoặc khi điều kiện tự động phù hợp xảy ra.
- **Chỉ xuất hiện sau thao tác:** nội dung chỉ được tải khi người dùng nhấp, chọn, nhập hoặc gửi biểu mẫu.

Với nội dung cốt lõi cần tìm kiếm phát hiện, server-side rendering (SSR), static generation hoặc render tự động ổn định thường dễ kiểm soát hơn. Nếu dùng client-side rendering, cần kiểm tra rendered HTML và đảm bảo crawler có thể truy cập các tài nguyên phụ thuộc.

## 3. Lazy loading là gì?

Lazy loading trì hoãn tải tài nguyên cho đến khi tài nguyên đó sắp cần thiết, thường là khi gần hoặc đi vào viewport. Kỹ thuật này hữu ích cho ảnh, iframe và nội dung phía dưới màn hình đầu tiên.

### 3.1. Tải ảnh theo nhu cầu

Ví dụ HTML dùng native lazy loading:

```html
<img
  src="/images/may-loc-a300.jpg"
  alt="Máy lọc không khí AirPure A300"
  width="800"
  height="600"
  loading="lazy"
>
```

Trình duyệt quyết định thời điểm tải ảnh khi cần. `src` chứa URL ảnh thực tế, còn `alt` mô tả ảnh khi phù hợp. Khai báo `width` và `height` giúp trình duyệt dành sẵn không gian, giảm layout shift.

### 3.2. Không lazy-load ảnh chính ở màn hình đầu tiên

Ảnh hero hoặc ảnh sản phẩm lớn xuất hiện ngay khi mở trang có thể là phần tử LCP. Nếu ảnh này bị trì hoãn bằng `loading="lazy"`, trình duyệt có thể phát hiện và tải ảnh muộn hơn cần thiết.

Với ảnh chính:

- Để ảnh có thể được phát hiện sớm trong HTML.
- Không dùng `loading="lazy"` nếu ảnh nằm trong viewport đầu tiên.
- Có thể cân nhắc `fetchpriority="high"` cho ảnh LCP khi phù hợp.
- Dùng kích thước và `srcset` phù hợp với màn hình.
- Tránh preload quá nhiều ảnh vì có thể tranh băng thông với tài nguyên quan trọng.

Ví dụ:

```html
<img
  src="/images/hero-may-loc-a300.webp"
  srcset="/images/hero-may-loc-a300-800.webp 800w,
          /images/hero-may-loc-a300-1400.webp 1400w"
  sizes="(max-width: 700px) 100vw, 1200px"
  alt="Máy lọc không khí AirPure A300 trong phòng khách"
  width="1400"
  height="900"
  fetchpriority="high"
>
```

`fetchpriority` là gợi ý ưu tiên tải, không phải bảo đảm tuyệt đối. Chỉ dùng cho tài nguyên thực sự quan trọng.

### 3.3. Dùng `loading="lazy"` cho ảnh dưới màn hình đầu tiên

Ví dụ:

```html
<img
  src="/images/bo-loc-thay-the.jpg"
  alt="Bộ lọc thay thế cho máy AirPure A300"
  width="640"
  height="480"
  loading="lazy"
>
```

Không cần viết JavaScript riêng cho trường hợp phổ biến này. Native lazy loading giúp trình duyệt quản lý thời điểm tải và có thể hoạt động tốt hơn với mạng chậm.

### 3.4. Không giấu URL ảnh trong thuộc tính không chuẩn

Một số triển khai cũ chỉ đặt URL trong `data-src`:

```html
<img data-src="/images/product-a.jpg" alt="Sản phẩm A">
```

Nếu JavaScript không chạy hoặc điều kiện tải không kích hoạt, ảnh không có `src` thực tế để trình duyệt tải. Với ảnh cần được tìm kiếm phát hiện, hãy dùng `src` hoặc `srcset` theo chuẩn HTML; nếu dùng thư viện lazy loading, xác minh sau render ảnh có URL thật và request thành công.

### 3.5. Lazy loading cho iframe

Iframe nhúng bản đồ, video hoặc widget có thể tải nhiều JavaScript và request. Có thể trì hoãn iframe dưới màn hình đầu tiên:

```html
<iframe
  src="https://www.example-embed.com/widget/123"
  title="Bản đồ vị trí cửa hàng"
  loading="lazy"
  width="600"
  height="400"
></iframe>
```

Đảm bảo iframe có `title`, kích thước phù hợp và nội dung cần thiết không chỉ tồn tại bên trong một dịch vụ nhúng mà không có phương án thay thế. Nếu bản đồ là thông tin quan trọng, cung cấp địa chỉ dạng văn bản và liên kết chỉ đường bên cạnh.

### 3.6. Lazy loading video

Video có thể tải metadata hoặc toàn bộ tài nguyên khá lớn. Một số cách tối ưu:

- Dùng poster có kích thước phù hợp.
- Tránh tự động tải video nặng khi chưa cần.
- Cân nhắc `preload="none"` hoặc `metadata` theo mục tiêu trải nghiệm.
- Cung cấp tiêu đề, mô tả, phụ đề hoặc transcript khi nội dung video có giá trị thông tin.
- Đảm bảo người dùng có thể phát video bằng bàn phím và công nghệ hỗ trợ.

Ví dụ:

```html
<video controls preload="metadata" poster="/images/huong-dan-thay-loc-poster.jpg">
  <source src="/videos/thay-bo-loc-a300.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/captions/thay-bo-loc-a300-vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
  >
  Trình duyệt không hỗ trợ video HTML.
</video>
```

### 3.7. Khi nào dùng `IntersectionObserver`?

Với nội dung tùy biến, `IntersectionObserver` cho phép theo dõi khi một phần tử tiến gần viewport mà không cần liên tục lắng nghe sự kiện scroll.

Ví dụ tải nội dung bổ sung khi vùng giữ chỗ gần xuất hiện:

```html
<section id="related-content" aria-live="polite">
  <p>Đang chuẩn bị nội dung liên quan...</p>
</section>
```

```javascript
const target = document.querySelector('#related-content');

const observer = new IntersectionObserver(async (entries, observerRef) => {
  const entry = entries[0];
  if (!entry.isIntersecting) return;

  observerRef.unobserve(entry.target);

  try {
    const response = await fetch('/api/related-content?page=1');
    if (!response.ok) throw new Error('Không tải được nội dung');

    const items = await response.json();
    renderRelatedContent(target, items);
  } catch (error) {
    target.textContent = 'Không thể tải nội dung liên quan. Vui lòng thử lại.';
  }
}, {
  rootMargin: '300px 0px'
});

observer.observe(target);
```

Đây là ví dụ minh họa; hàm `renderRelatedContent` cần được triển khai và nội dung phải được tạo an toàn, tránh chèn HTML không tin cậy. `rootMargin` giúp bắt đầu tải trước khi phần tử vào viewport để giảm thời gian chờ.

Với nội dung quan trọng cho SEO, cần có URL phân trang hoặc phương án tải tự động mà crawler có thể xử lý. Không để toàn bộ nội dung chỉ xuất hiện khi người dùng cuộn hoặc nhấp nếu không có đường dẫn truy cập độc lập.

## 4. Đánh giá lazy loading từ góc độ SEO

Lazy loading tốt khi nó trì hoãn tài nguyên chưa cần thiết mà vẫn bảo đảm tài nguyên được phát hiện và tải khi cần.

### 4.1. Kiểm tra URL tài nguyên trong HTML

Với ảnh quan trọng, kiểm tra:

- Có `src` hoặc `srcset` chứa URL thực tế không?
- URL có trả `200` và Content-Type đúng không?
- Tài nguyên có bị robots.txt hoặc WAF chặn không?
- `alt` có mô tả đúng nội dung ảnh không?
- Kích thước hiển thị và kích thước tải có hợp lý không?
- Ảnh LCP có bị lazy-load hoặc phát hiện quá muộn không?

### 4.2. Kiểm tra điều kiện kích hoạt

Nếu dùng IntersectionObserver hoặc thư viện riêng:

- Phần tử có được observe sau khi DOM sẵn sàng không?
- Observer có được gỡ sau khi tải thành công không?
- Có xử lý lỗi mạng và retry hợp lý không?
- Có trường hợp JavaScript lỗi khiến nội dung không bao giờ xuất hiện không?
- Có fallback hoặc URL truy cập độc lập không?
- Nội dung có tải tự động khi đủ gần viewport không?

### 4.3. Kiểm tra tải trên thiết bị thật

Thử trên điện thoại, máy tính, mạng chậm và viewport khác nhau. Nội dung không nên xuất hiện quá muộn hoặc gây nhảy bố cục. Một ngưỡng `rootMargin` quá nhỏ có thể khiến người dùng nhìn thấy khoảng trống trước khi nội dung tải xong; quá lớn lại làm mất lợi ích trì hoãn.

### 4.4. Phân biệt ảnh với nội dung văn bản

Lazy loading ảnh thường dễ áp dụng hơn việc trì hoãn nội dung văn bản chính. Nếu một bài viết chỉ tải đoạn nội dung khi người dùng cuộn đến một điểm, crawler có thể không phát hiện toàn bộ nội dung nếu điều kiện tải không được kích hoạt trong quá trình render.

Với nội dung văn bản cần index, nên có trong HTML ban đầu hoặc được tải tự động theo cơ chế mà crawler có thể xử lý, đồng thời có URL phân trang/crawlable nếu nội dung được chia thành nhiều phần.

## 5. Infinite scroll là gì?

Infinite scroll là giao diện tự động tải thêm mục mới khi người dùng cuộn gần cuối danh sách, thay vì bắt buộc nhấp sang trang tiếp theo.

Ví dụ các trường hợp sử dụng:

- Danh sách bài viết.
- Trang danh mục sản phẩm.
- Bảng tin hoặc thư viện hình ảnh.
- Danh sách kết quả có nhiều trang.

Kỹ thuật này có thể tạo trải nghiệm liên tục, nhưng nếu website chỉ có một URL và nội dung được nối vô hạn bằng JavaScript, crawler có thể không phát hiện được những mục phía sau.

### 5.1. Vấn đề khi chỉ có một URL

Giả sử trang danh mục `/blog/` hiển thị 20 bài đầu. Khi người dùng cuộn, ứng dụng tải thêm 20 bài tiếp theo nhưng URL vẫn là `/blog/` và không có liên kết phân trang.

Các rủi ro:

- Crawler có thể chỉ thấy tập nội dung ban đầu.
- Không có URL độc lập cho trang 2, trang 3.
- Người dùng không thể chia sẻ trực tiếp vị trí đang xem.
- Nút Back/Forward của trình duyệt có thể không phản ánh đúng trạng thái.
- Reload trang có thể làm mất vị trí hoặc danh sách đã tải.
- Các bài phía sau khó được khám phá qua liên kết HTML.

### 5.2. Dùng chuỗi URL phân trang có thể crawl

Hãy thiết kế các URL riêng cho từng trang:

```text
/blog/
/blog/page/2/
/blog/page/3/
/blog/page/4/
```

Hoặc dùng query parameter nếu đó là cấu trúc ổn định:

```text
/blog/?page=1
/blog/?page=2
/blog/?page=3
```

Mỗi URL cần tải trực tiếp được và trả tập nội dung tương ứng. Không yêu cầu crawler phải cuộn từ trang 1 mới đến được trang 2.

### 5.3. Tạo liên kết phân trang bằng thẻ anchor

Ví dụ:

```html
<nav aria-label="Phân trang bài viết">
  <a href="/blog/page/1/" aria-current="page">1</a>
  <a href="/blog/page/2/">2</a>
  <a href="/blog/page/3/">3</a>
  <a href="/blog/page/2/" rel="next">Tiếp theo</a>
</nav>
```

Điểm quan trọng là URL nằm trong `href` của thẻ `<a>` có thể crawl. Không chỉ dùng:

```html
<button onclick="loadNextPage()">Tải thêm</button>
```

Nút có thể hữu ích cho người dùng nhưng không thay thế đường dẫn crawlable đến trang tiếp theo. `rel="next"` có thể hữu ích về mặt ngữ nghĩa hoặc cho hệ thống khác, nhưng Google không còn dùng `rel="next"`/`rel="prev"` như tín hiệu lập chỉ mục phân trang. Liên kết anchor đến URL phân trang mới là phần quan trọng để khám phá.

### 5.4. Mỗi trang phân trang cần nội dung khác nhau

Trang 2 phải chứa các mục tiếp theo, không chỉ lặp lại trang 1. URL phân trang nên:

- Trả `200` khi trang hợp lệ.
- Có nội dung danh sách tương ứng.
- Có liên kết đến trang trước/sau hoặc các trang lân cận.
- Có canonical phù hợp với chính URL phân trang nếu đó là trang riêng cần được crawl.
- Không bị `noindex` hoặc robots chặn ngoài chủ đích.

Không canonical mọi trang phân trang về trang 1 một cách máy móc nếu mỗi trang chứa các liên kết và nội dung khác nhau cần được khám phá.

## 6. Kết hợp infinite scroll với URL phân trang

Có thể giữ trải nghiệm infinite scroll cho người dùng và vẫn cung cấp cấu trúc URL rõ ràng cho crawler.

### 6.1. Nguyên tắc thiết kế

- Mỗi phần nội dung có một URL phân trang riêng.
- URL phân trang có thể mở trực tiếp và trả đúng nội dung.
- Trang trước/sau được liên kết bằng thẻ anchor có `href`.
- Infinite scroll chỉ là lớp trải nghiệm tự động tải các trang kế tiếp.
- Khi phần nội dung mới được tải, cập nhật URL trình duyệt phù hợp.
- Back/Forward phải khôi phục trạng thái và vị trí có ý nghĩa.
- Nội dung đã tải không bị mất khi người dùng reload URL hiện tại.

### 6.2. Dùng History API để cập nhật URL

Khi người dùng cuộn đến phần nội dung thuộc trang 2, ứng dụng có thể cập nhật URL bằng `history.pushState()`:

```javascript
function updatePageUrl(pageNumber) {
  const nextUrl = pageNumber === 1
    ? '/blog/'
    : `/blog/page/${pageNumber}/`;

  history.pushState({ page: pageNumber }, '', nextUrl);
}
```

Khi người dùng nhấn Back hoặc Forward, xử lý sự kiện `popstate` để hiển thị đúng trang và trạng thái tương ứng:

```javascript
window.addEventListener('popstate', (event) => {
  const pageNumber = event.state?.page ?? readPageFromCurrentUrl();
  loadOrRestorePage(pageNumber);
});
```

Các hàm `readPageFromCurrentUrl` và `loadOrRestorePage` là logic ứng dụng cần triển khai. Quan trọng là khi URL `/blog/page/3/` được mở trực tiếp hoặc reload, server phải trả nội dung trang 3 tương ứng; `pushState` tự nó không tạo route phía server.

### 6.3. Chọn thời điểm cập nhật URL

Không nên cập nhật URL theo từng pixel cuộn. Chỉ cập nhật khi phần nội dung của một trang phân trang thực sự trở thành phần chính mà người dùng đang xem, theo quy tắc nhất quán. Tránh tạo lịch sử trình duyệt với hàng trăm entry trong một lần cuộn.

### 6.4. Cung cấp fallback cho JavaScript

Một cấu trúc tốt có thể cung cấp liên kết phân trang trong HTML ban đầu. JavaScript nâng cấp trải nghiệm bằng cách tải và nối nội dung khi người dùng cuộn. Nếu JavaScript lỗi, người dùng vẫn có thể nhấp sang trang tiếp theo.

Ví dụ cấu trúc:

```html
<main>
  <section id="page-1" aria-label="Bài viết trang 1">
    <!-- Các bài viết của trang 1 -->
  </section>

  <nav aria-label="Phân trang">
    <a href="/blog/page/2/">Trang tiếp theo</a>
  </nav>
</main>
```

JavaScript có thể nâng cấp liên kết này thành thao tác tải thêm, nhưng vẫn giữ `href` hợp lệ. Nếu ứng dụng ẩn liên kết bằng CSS, hãy kiểm tra nó vẫn có trong DOM và có thể sử dụng khi JavaScript không chạy.

## 7. Nội dung cần tương tác: tab, accordion, bộ lọc và nút “Xem thêm”

Nội dung tương tác giúp tổ chức thông tin và cho phép người dùng tự chọn nội dung. Vấn đề SEO phụ thuộc vào việc nội dung có được tải và kết xuất hay không, chứ không chỉ việc nó đang ẩn hay hiện.

### 7.1. Nội dung đã có trong DOM nhưng đang ẩn

Tab hoặc accordion có thể chứa nội dung trong HTML/DOM ngay từ đầu, chỉ thay đổi trạng thái hiển thị bằng CSS hoặc JavaScript. Nội dung này vẫn có thể được crawler xử lý, miễn là nó thực sự có trong rendered DOM và không bị chặn.

Ví dụ accordion:

```html
<section class="faq">
  <h2>Câu hỏi thường gặp</h2>

  <details>
    <summary>Máy lọc cần thay bộ lọc sau bao lâu?</summary>
    <p>Thời gian thay phụ thuộc loại bộ lọc, môi trường sử dụng và khuyến nghị của nhà sản xuất.</p>
  </details>
</section>
```

`<details>` và `<summary>` cung cấp hành vi native, hỗ trợ bàn phím và giảm lượng JavaScript cần thiết.

### 7.2. Nội dung chỉ được fetch sau click

Ví dụ người dùng nhấp tab “Thông số kỹ thuật”, ứng dụng mới gọi API để tải toàn bộ thông số. Nếu crawler không thực hiện click, nội dung có thể không được phát hiện.

Nếu phần nội dung đó quan trọng cho SEO hoặc quyết định mua:

- Đưa nội dung vào HTML ban đầu hoặc render tự động khi trang khởi tạo.
- Có thể dùng URL riêng cho từng nhóm nội dung nếu chúng có giá trị tìm kiếm độc lập.
- Dùng liên kết anchor có `href` để dẫn đến tài nguyên hoặc URL tương ứng.
- Không phụ thuộc vào thao tác click làm điều kiện duy nhất để lấy nội dung cốt lõi.

### 7.3. Tab nội dung

Tab phù hợp khi người dùng cần chuyển giữa các nhóm thông tin liên quan như mô tả, thông số và đánh giá. Nếu các nhóm nội dung cần được tìm kiếm phát hiện, hãy bảo đảm nội dung được render và có trong DOM. Nếu mỗi tab đại diện cho một chủ đề lớn với mục đích tìm kiếm riêng, cân nhắc URL riêng thay vì nhồi mọi thứ vào một giao diện tab.

Về accessibility, tab cần hỗ trợ:

- Nút hoặc phần tử có ngữ nghĩa phù hợp.
- Điều khiển bằng bàn phím.
- Trạng thái đang chọn được thể hiện rõ.
- Quan hệ giữa tab và panel.
- Focus không bị mất khi chuyển tab.

### 7.4. Accordion và phần nội dung mở rộng

Accordion thường phù hợp với FAQ, hướng dẫn từng bước hoặc thông tin bổ sung. Nội dung có thể nằm sẵn trong DOM và chỉ đóng/mở bằng giao diện.

Không nên giấu nội dung quan trọng sau một nút mà chỉ tải API khi click nếu crawler cần đọc nội dung đó. Cũng không nên lặp lại từ khóa trong nhiều accordion không có giá trị chỉ để tăng văn bản.

### 7.5. Bộ lọc và sắp xếp

Bộ lọc có thể tạo nhiều trạng thái URL. Hãy phân biệt:

- Bộ lọc có giá trị tìm kiếm độc lập, ví dụ “máy lọc không khí cho phòng ngủ”.
- Bộ lọc chỉ giúp người dùng sắp xếp, ví dụ giá tăng dần.
- Tổ hợp lọc vô hạn không có nhu cầu tìm kiếm rõ.
- Bộ lọc chỉ thay đổi trạng thái giao diện mà không tạo nội dung mới.

Nếu một bộ lọc tạo trang có giá trị độc lập, cung cấp URL ổn định, nội dung rõ và liên kết crawlable. Nếu chỉ là trạng thái giao diện, tránh tạo vô hạn URL được liên kết nội bộ và đánh giá canonical/indexability theo mục tiêu.

### 7.6. Nút “Xem thêm”

Nút “Xem thêm” có thể tải thêm nội dung để giữ trang gọn. Tuy nhiên, nếu nó là cách duy nhất để truy cập nội dung phía sau, crawler có thể không kích hoạt nút.

Nên cung cấp:

- URL phân trang có thể mở trực tiếp.
- Liên kết anchor đến trang tiếp theo.
- Nút tải thêm như lớp nâng cấp cho người dùng.
- Nội dung đã tải có thể được khôi phục qua URL và lịch sử trình duyệt.

### 7.7. Biểu mẫu, calculator và công cụ tương tác

Một calculator hoặc bộ chọn sản phẩm có thể cần người dùng nhập dữ liệu mới tạo kết quả. Không phải mọi kết quả cá nhân hóa đều cần được lập chỉ mục. Hãy phân biệt:

- Nội dung giải thích và hướng dẫn sử dụng công cụ: nên có trong HTML.
- Kết quả cá nhân hóa theo dữ liệu nhập: thường không cần index riêng.
- Trang kết quả công khai có nhu cầu tìm kiếm độc lập: có thể cần URL riêng và nội dung hữu ích.
- Dữ liệu tài khoản hoặc thông tin riêng tư: phải được bảo vệ bằng xác thực và phân quyền.

Không yêu cầu người dùng gửi thông tin cá nhân chỉ để crawler có thể xem nội dung công khai. Không đưa dữ liệu nhạy cảm vào query string.

## 8. Thiết kế liên kết và điều hướng có thể crawl

Crawler thường phát hiện URL qua liên kết HTML. Các thao tác JavaScript tùy biến không tự động tương đương một liên kết.

### 8.1. Dùng anchor với `href`

Tốt:

```html
<a href="/blog/page/2/">Xem trang 2</a>
```

Kém rõ ràng cho discovery:

```html
<div onclick="loadPage(2)">Xem trang 2</div>
```

Nếu cần hành động tải thêm, dùng `<button>` cho hành động và vẫn cung cấp anchor đến URL phân trang. Không giả lập liên kết bằng `div` hoặc `span` có event handler.

### 8.2. Liên kết đến nội dung được tải động

Khi nội dung mới được thêm, mỗi bài viết hoặc sản phẩm nên có liên kết HTML đến URL riêng của nó. Ví dụ:

```html
<article>
  <h2><a href="/blog/cach-thay-bo-loc/">Cách thay bộ lọc</a></h2>
  <p>Hướng dẫn thay bộ lọc cho máy AirPure A300.</p>
</article>
```

Không chỉ hiển thị tiêu đề dạng văn bản mà không có `href` nếu người dùng và crawler cần mở trang chi tiết.

### 8.3. URL phải hoạt động khi mở trực tiếp

Thử sao chép URL trang 2 hoặc URL của một nội dung đã tải vào cửa sổ mới. Trang phải tải đúng nội dung, không yêu cầu người dùng trước đó phải cuộn qua trang 1 hoặc thực hiện một chuỗi thao tác.

## 9. Hiệu năng và trải nghiệm người dùng

Lazy loading và infinite scroll thường được triển khai để cải thiện hiệu năng, nhưng kết quả phụ thuộc cách tải tài nguyên và quản lý DOM.

### 9.1. Largest Contentful Paint (LCP)

Ảnh hero hoặc phần tử nội dung lớn trong viewport đầu tiên thường ảnh hưởng LCP. Nếu lazy-load phần tử này hoặc chỉ phát hiện URL ảnh sau một chuỗi JavaScript, LCP có thể chậm.

### 9.2. Interaction to Next Paint (INP)

Infinite scroll có thể tạo nhiều tác vụ JavaScript khi người dùng cuộn, render danh sách lớn hoặc gắn nhiều event listener. Hãy giảm công việc trên main thread, phân trang dữ liệu và tránh tạo quá nhiều DOM node.

### 9.3. Cumulative Layout Shift (CLS)

Ảnh và iframe không có kích thước dự kiến có thể làm nội dung nhảy khi tải. Khai báo `width`/`height`, `aspect-ratio` hoặc vùng giữ chỗ phù hợp để dành không gian trước.

### 9.4. Quản lý DOM khi infinite scroll

Nếu trang nối hàng nghìn mục mà không giải phóng nội dung cũ, DOM và bộ nhớ có thể tăng liên tục. Có thể dùng virtualized list cho trải nghiệm, nhưng cần bảo đảm nội dung cần crawl vẫn có URL phân trang và không chỉ tồn tại trong một cửa sổ DOM ngắn hạn.

### 9.5. Tránh tải quá sớm hoặc quá muộn

- Tải trước tài nguyên cần ngay trong viewport.
- Lazy-load nội dung phía dưới khi phù hợp.
- Dùng `rootMargin` đủ để bắt đầu tải trước khi người dùng nhìn thấy.
- Tránh tải quá nhiều trang tiếp theo cùng lúc.
- Hiển thị trạng thái loading và lỗi rõ ràng.
- Không làm mất nội dung đã tải khi request kế tiếp thất bại.

## 10. Accessibility cho nội dung tương tác

Khả năng truy cập không chỉ là yêu cầu trải nghiệm; nó còn giúp cấu trúc giao diện và hành vi rõ ràng hơn.

- Dùng phần tử HTML đúng ngữ nghĩa: `<a>` cho điều hướng, `<button>` cho hành động.
- Bảo đảm các điều khiển hoạt động bằng bàn phím.
- Hiển thị focus rõ ràng.
- Dùng label cho input và mô tả trạng thái loading/lỗi.
- Dùng `aria-expanded` cho nút mở rộng khi cần.
- Dùng `aria-controls` để liên kết nút với vùng nội dung.
- Dùng `aria-live` thận trọng để thông báo nội dung mới được tải.
- Không chỉ dùng màu sắc để thể hiện trạng thái.
- Không tự động chuyển focus đến vị trí bất ngờ khi nội dung được nối.

Ví dụ nút tải thêm:

```html
<button
  type="button"
  aria-controls="article-list"
  aria-expanded="false"
>
  Tải thêm bài viết
</button>

<div id="article-list" aria-live="polite">
  <!-- Danh sách bài viết -->
</div>
```

Khi nội dung được tải, cập nhật trạng thái nút và thông báo phù hợp. Vẫn cần cung cấp URL phân trang có thể truy cập độc lập.

## 11. Quy trình kiểm tra lazy loading, infinite scroll và nội dung tương tác

### Bước 1: Liệt kê nội dung quan trọng

Phân loại nội dung:

- Nội dung chính cần index.
- Hình ảnh/video quan trọng.
- Danh sách sản phẩm/bài viết có nhiều trang.
- Nội dung phụ trong tab/accordion.
- Nội dung cá nhân hóa hoặc kết quả công cụ.
- Tài nguyên chỉ dành cho người dùng đã đăng nhập.

Không yêu cầu mọi nội dung tương tác đều được index. Xác định trước mục tiêu của từng phần.

### Bước 2: Kiểm tra HTML ban đầu

Mở View Source hoặc tải response HTML và tìm:

- Tiêu đề, H1 và nội dung chính.
- Liên kết đến bài viết/sản phẩm.
- `src`/`srcset` của ảnh.
- Link phân trang.
- Nội dung trong tab hoặc accordion.

Ghi lại phần nào có sẵn và phần nào chỉ xuất hiện sau JavaScript.

### Bước 3: Kiểm tra rendered DOM

Mở DevTools hoặc công cụ kiểm tra URL để xem DOM sau khi JavaScript chạy. Kiểm tra:

- Nội dung có được render đầy đủ không?
- Có lỗi JavaScript hoặc hydration không?
- API có trả dữ liệu không?
- URL ảnh có được chuyển từ `data-src` sang `src` không?
- Link có phải anchor với `href` thực tế không?
- Nội dung có phụ thuộc click hoặc scroll không?

### Bước 4: Kiểm tra network và response

Trong Network panel, xem:

- Request ảnh, iframe, API và video bắt đầu khi nào.
- Request có bị chặn bởi robots, CORS, CSP, WAF hoặc lỗi mạng không.
- Status, Content-Type và thời gian phản hồi.
- Request có bị lặp hoặc tải quá nhiều không.
- Có request nào chỉ phát sinh sau click không.

### Bước 5: Kiểm tra URL phân trang

- Mỗi trang có URL duy nhất.
- Mở trực tiếp URL trang 2/3 vẫn có nội dung đúng.
- Liên kết phân trang dùng `href`.
- Server trả nội dung phù hợp với URL.
- Canonical và sitemap không gom nhầm tất cả trang về trang 1.
- Back/Forward và reload hoạt động đúng.

### Bước 6: Kiểm tra trên nhiều điều kiện

Thử:

- JavaScript bật và tắt.
- Desktop và mobile.
- Viewport đầu trang và vị trí dưới trang.
- Mạng nhanh và mạng chậm.
- Người dùng bàn phím.
- Trình duyệt và công cụ hỗ trợ phù hợp.

### Bước 7: Kiểm tra bằng công cụ tìm kiếm

Dùng URL Inspection trong Google Search Console để xem kết quả kiểm tra trực tiếp, HTML đã render và screenshot khi có. Có thể dùng Rich Results Test khi trang có dữ liệu cấu trúc. So sánh với trình duyệt thực tế và HTML ban đầu.

### Bước 8: Sửa và xác minh lại

Ưu tiên nội dung cốt lõi, URL phân trang và tài nguyên ảnh quan trọng. Sau khi sửa, crawl lại bằng crawler có khả năng render JavaScript, mở trực tiếp từng URL và xác minh nội dung được phục vụ đúng.

## 12. Ví dụ thực tế: trang danh mục dùng infinite scroll

Một website thương mại điện tử có trang `/may-loc-khong-khi/`. Ban đầu trang hiển thị 24 sản phẩm. Khi người dùng cuộn đến cuối, JavaScript gọi API lấy 24 sản phẩm tiếp theo và nối vào DOM. Website không tạo URL trang 2 hoặc liên kết phân trang.

### 12.1. Vấn đề quan sát được

- View Source chỉ có 24 sản phẩm.
- Các sản phẩm sau chỉ xuất hiện sau sự kiện scroll.
- Không có anchor đến URL trang tiếp theo.
- Người dùng reload trang sau khi cuộn thì danh sách quay lại 24 sản phẩm đầu.
- Một số sản phẩm sâu không xuất hiện trong crawl thông thường.

### 12.2. Thiết kế lại

Tạo URL phân trang:

```text
/may-loc-khong-khi/
/may-loc-khong-khi/page/2/
/may-loc-khong-khi/page/3/
```

Mỗi URL trả 24 sản phẩm tương ứng và có link đến trang tiếp theo. Infinite scroll có thể tự tải trang 2, trang 3 khi người dùng cuộn; khi phần danh sách tương ứng trở thành phần đang xem, ứng dụng cập nhật URL bằng History API.

### 12.3. Kết quả cần kiểm tra

- Trang 2 và trang 3 mở trực tiếp được.
- Server trả đúng sản phẩm của từng trang.
- Liên kết đến từng sản phẩm là anchor crawlable.
- URL phân trang không bị canonical về trang 1 nếu chúng cần được khám phá.
- Người dùng có thể dùng nút Back/Forward.
- Reload URL trang 3 vẫn mở đúng nội dung.
- Nếu JavaScript lỗi, liên kết phân trang vẫn sử dụng được.
- Danh sách không tải trùng sản phẩm khi người dùng cuộn lên/xuống.

## 13. Những lỗi thường gặp

**Lazy-load ảnh hero.** Ảnh lớn đầu trang tải muộn và có thể làm LCP kém. Hãy để trình duyệt phát hiện ảnh sớm và chỉ lazy-load ảnh phía dưới.

**Chỉ lưu URL ảnh trong `data-src`.** Nếu JavaScript không chạy, ảnh không có `src` thực tế. Dùng native lazy loading hoặc xác minh thư viện chuyển URL đúng.

**Lazy-load toàn bộ nội dung chính bằng scroll.** Crawler không tương tác như người dùng để cuộn và kích hoạt mọi đoạn. Đưa nội dung quan trọng vào HTML hoặc tạo URL phân trang crawlable.

**Infinite scroll không có URL phân trang.** Nội dung phía sau khó được khám phá và không thể chia sẻ trực tiếp. Tạo chuỗi URL có thể mở độc lập.

**Chỉ dùng button hoặc event handler để điều hướng.** Crawler cần liên kết có `href` để phát hiện URL. Dùng anchor cho điều hướng và button cho hành động.

**URL trang 2 trả cùng nội dung trang 1.** URL phân trang phải trả đúng tập nội dung; không chỉ đổi thanh địa chỉ.

**Canonical mọi trang phân trang về trang 1.** Có thể làm tín hiệu khám phá nội dung ở các trang sau yếu đi. Đánh giá từng URL theo nội dung và mục tiêu.

**Tab chỉ tải nội dung khi click.** Phần nội dung quan trọng có thể không được crawler phát hiện. Render sẵn hoặc cung cấp URL độc lập.

**Accordion không có ngữ nghĩa.** Một `div` có click handler có thể khó dùng bằng bàn phím và công nghệ hỗ trợ. Dùng phần tử native hoặc ARIA đúng cách.

**Không xử lý lỗi API.** Nếu request tải thêm thất bại, người dùng có thể chỉ thấy khoảng trống. Hiển thị thông báo, retry hợp lý và giữ liên kết phân trang dự phòng.

**Tải vô hạn không giới hạn DOM.** Bộ nhớ và main thread có thể bị ảnh hưởng. Phân trang dữ liệu, giới hạn node và quản lý trạng thái cẩn thận.

## 14. Checklist đánh giá

### Lazy loading

- [ ] Ảnh chính/LCP không bị lazy-load ngoài chủ đích.
- [ ] Ảnh dưới màn hình đầu tiên dùng native lazy loading khi phù hợp.
- [ ] Ảnh quan trọng có `src`/`srcset` thực tế và URL có thể truy cập.
- [ ] Ảnh có `alt` phù hợp và kích thước dự kiến.
- [ ] Iframe có `title`, kích thước và fallback hữu ích.
- [ ] Video có poster, controls và phụ đề/transcript khi cần.
- [ ] Nội dung quan trọng không phụ thuộc duy nhất vào scroll/click.
- [ ] IntersectionObserver có xử lý lỗi và không tải lặp vô hạn.

### Infinite scroll và phân trang

- [ ] Có URL riêng cho từng trang nội dung.
- [ ] URL trang 2/3 mở trực tiếp và reload được.
- [ ] Link phân trang dùng anchor với `href`.
- [ ] Nội dung mỗi URL khác nhau đúng theo phân trang.
- [ ] Infinite scroll là lớp nâng cấp, có fallback điều hướng.
- [ ] History API cập nhật URL hợp lý.
- [ ] Back/Forward khôi phục trạng thái có ý nghĩa.
- [ ] Canonical không gom nhầm các trang phân trang.
- [ ] Link đến sản phẩm/bài viết trong danh sách là crawlable.

### Nội dung tương tác

- [ ] Nội dung quan trọng có trong HTML hoặc rendered DOM mà không cần click.
- [ ] Tab/accordion có ngữ nghĩa và hỗ trợ bàn phím.
- [ ] Nút dùng `<button>`, điều hướng dùng `<a href>`.
- [ ] Nội dung chỉ tải sau tương tác có URL hoặc phương án thay thế khi cần.
- [ ] Bộ lọc không sinh vô hạn URL không cần thiết.
- [ ] Calculator và nội dung cá nhân hóa không làm lộ dữ liệu riêng tư.

### Kiểm thử và hiệu năng

- [ ] Đã kiểm tra HTML ban đầu và rendered DOM.
- [ ] Đã kiểm tra Network, Console, response và API.
- [ ] Đã thử JavaScript bật/tắt, mobile/desktop và mạng chậm.
- [ ] Đã dùng URL Inspection hoặc công cụ render phù hợp.
- [ ] Đã kiểm tra LCP, INP và CLS sau thay đổi.
- [ ] Đã crawl lại và xác minh URL phân trang.

## 15. Bài tập tự kiểm tra

Một website nội dung có trang `/kien-thuc/seo/` hiển thị 15 bài viết. Khi người dùng cuộn đến cuối, ứng dụng tự gọi API để nối thêm 15 bài. Trang không có liên kết phân trang. Ngoài ra:

- Ảnh hero có `loading="lazy"`.
- Ảnh bài viết phía dưới chỉ có `data-src`, không có `src` cho đến khi JavaScript chạy.
- Phần FAQ được tải từ API khi người dùng nhấp nút “Xem câu trả lời”.
- Trang có nút “Tải thêm” dùng `<div onclick="loadMore()">`.
- Khi tải thêm, URL vẫn là `/kien-thuc/seo/`.
- Người dùng reload sau khi tải thêm thì chỉ thấy 15 bài đầu.

**Yêu cầu:**

1. Xác định rủi ro SEO và trải nghiệm của từng thành phần.
2. Đề xuất cách sửa lazy loading cho ảnh hero và ảnh phía dưới.
3. Thiết kế URL phân trang và cách kết hợp infinite scroll.
4. Đề xuất cách xử lý FAQ để nội dung quan trọng có thể được phát hiện.
5. Sửa ngữ nghĩa điều hướng/tải thêm và nêu cách kiểm thử.

**Gợi ý tự đối chiếu:**

- Ảnh hero nằm trong viewport đầu tiên nên bỏ `loading="lazy"`, bảo đảm URL được phát hiện sớm và cân nhắc `fetchpriority="high"` nếu đó là LCP.
- Ảnh phía dưới cần có `src` hoặc `srcset` thực tế; có thể dùng `loading="lazy"` thay vì chỉ lưu URL trong `data-src`.
- Tạo URL như `/kien-thuc/seo/page/2/`, `/page/3/`; mỗi URL trả đúng tập bài và có anchor phân trang. Infinite scroll tự tải các URL này và dùng History API cập nhật URL khi phù hợp.
- FAQ quan trọng nên được render sẵn trong HTML/DOM, có thể dùng `<details>`/`<summary>`; không để nội dung chỉ được fetch sau click nếu crawler cần đọc.
- Dùng `<button type="button">` cho hành động tải thêm và cung cấp `<a href="...">` đến trang kế tiếp. Kiểm tra keyboard, Back/Forward, URL trực tiếp, reload, HTML ban đầu, rendered DOM và request API.

### Câu hỏi củng cố

**Câu 1.** Vì sao không nên lazy-load ảnh hero ở đầu trang?

**Gợi ý trả lời:** Ảnh có thể là phần tử LCP và cần được phát hiện/tải sớm. Lazy loading làm trì hoãn request và có thể khiến nội dung chính xuất hiện muộn.

**Câu 2.** Googlebot có tự nhấp nút “Xem thêm” để tải nội dung không?

**Gợi ý trả lời:** Không nên dựa vào hành vi tương tác như click hoặc scroll để crawler khám phá nội dung. Cần có nội dung render tự động hoặc URL phân trang crawlable.

**Câu 3.** Infinite scroll có thể thân thiện với SEO không?

**Gợi ý trả lời:** Có, nếu có chuỗi URL phân trang độc lập, link anchor có thể crawl, mỗi URL trả nội dung tương ứng và JavaScript chỉ nâng cấp trải nghiệm cuộn.

**Câu 4.** Nội dung accordion đang đóng có thể được tìm kiếm phát hiện không?

**Gợi ý trả lời:** Có thể, nếu nội dung đã có trong HTML/rendered DOM và không phụ thuộc thao tác để tải. Cần kiểm tra kết quả render thực tế.

**Câu 5.** `history.pushState()` có tự tạo URL phân trang mà server có thể phục vụ không?

**Gợi ý trả lời:** Không. History API cập nhật URL phía trình duyệt; server vẫn phải định tuyến URL đó và trả đúng nội dung khi mở trực tiếp hoặc reload.

## 16. Nguồn tham khảo

- **Google Search Central – JavaScript SEO basics:** https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics — cách Google xử lý JavaScript và những lưu ý khi render nội dung.
- **Google Search Central – Fix lazy-loaded content:** https://developers.google.com/search/docs/crawling-indexing/javascript/lazy-loading — triển khai lazy loading để nội dung có thể được Google phát hiện.
- **Google Search Central – Pagination and incremental page loading:** https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading — thiết kế phân trang và infinite scroll thân thiện với tìm kiếm.
- **Google Search Central – Image SEO best practices:** https://developers.google.com/search/docs/appearance/google-images — cách cung cấp ảnh và URL ảnh có thể được phát hiện.
- **web.dev – Browser-level image lazy loading:** https://web.dev/articles/browser-level-image-lazy-loading — native lazy loading cho ảnh và iframe.
- **MDN – Intersection Observer API:** https://developer.mozilla.org/en-US/docs/Web/API/Intersection_Observer_API — quan sát phần tử đi vào viewport.
- **MDN – History API:** https://developer.mozilla.org/en-US/docs/Web/API/History_API — quản lý URL và lịch sử điều hướng phía trình duyệt.
- **W3C WAI – ARIA Authoring Practices Guide:** https://www.w3.org/WAI/ARIA/apg/ — mẫu tương tác có khả năng truy cập cho tab, accordion và điều khiển giao diện.

Tài liệu Google mô tả cách crawler xử lý JavaScript, lazy loading và phân trang. MDN/web.dev cung cấp hướng dẫn kỹ thuật trình duyệt; WAI-ARIA APG hướng dẫn ngữ nghĩa và tương tác hỗ trợ accessibility. Hành vi cần được xác minh trên rendered page và URL thực tế của website, không chỉ dựa vào mã nguồn thư viện.

## Kết luận

Lazy loading phù hợp để trì hoãn tài nguyên chưa cần ngay, nhưng không nên làm ảnh LCP hoặc nội dung chính xuất hiện muộn. Infinite scroll có thể tạo trải nghiệm liên tục, nhưng cần chuỗi URL phân trang độc lập, liên kết anchor crawlable và hỗ trợ mở trực tiếp, reload, Back/Forward. Tab, accordion, bộ lọc và nút “Xem thêm” nên có ngữ nghĩa đúng; nội dung quan trọng cần có trong HTML hoặc rendered DOM mà không phụ thuộc vào thao tác click. Hãy kiểm tra HTML ban đầu, rendered DOM, network, URL Inspection, hiệu năng và accessibility để xác nhận cả crawler lẫn người dùng đều tiếp cận được nội dung cần thiết.
