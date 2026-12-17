# Kiểm tra điều hướng, URL và mã phản hồi của SPA với History API, fragment và lỗi soft 404

Ứng dụng một trang (Single-Page Application – SPA) thường tải một tài liệu HTML ban đầu rồi dùng JavaScript để thay đổi nội dung khi người dùng chuyển giữa các màn hình. Cách triển khai này có thể tạo trải nghiệm nhanh và liền mạch, nhưng đặt ra yêu cầu riêng cho SEO: URL phải phản ánh đúng nội dung, nút Back/Forward phải khôi phục đúng trạng thái, liên kết phải có thể khám phá, request trực tiếp đến route phải hoạt động và server phải trả mã HTTP phù hợp với trạng thái tài nguyên.

Một lỗi phổ biến là máy chủ được cấu hình trả cùng một file ứng dụng với HTTP 200 cho mọi đường dẫn. Người dùng mở một URL không tồn tại, JavaScript hiển thị thông báo “Không tìm thấy trang”, nhưng response ban đầu vẫn là 200. Đây là tình huống có thể tạo **soft 404**: nội dung thể hiện trang lỗi trong khi mã phản hồi báo thành công.

Để kiểm tra SPA đúng cách, cần phân biệt bốn lớp:

- **Điều hướng phía trình duyệt:** History API, pushState, replaceState, popstate và fragment.
- **Định danh nội dung:** path, query parameter, fragment, canonical và URL có thể chia sẻ.
- **Request và response:** document request, API request, HTTP status, redirect và cache.
- **Trạng thái SEO:** trang hợp lệ, trang đã chuyển, trang không tồn tại, trang riêng tư, lỗi tạm thời và soft 404.

History API chỉ thay đổi session history và URL trong trình duyệt; nó không gửi request tài liệu mới và không thay đổi status của response đã nhận. Fragment cũng không được gửi lên server trong HTTP request. Vì vậy, việc giao diện hiển thị đúng sau khi điều hướng chưa đủ để chứng minh crawler có thể hiểu route hoặc nhận được status chính xác.

Bài học này thuộc chương **JavaScript và render** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn kiểm tra router SPA, History API, fragment/hash routing, deep links, internal links, URL normalization, response code, API error và soft 404; xây dựng cách kiểm thử bằng trình duyệt, DevTools, HTTP client và Search Console; đồng thời lựa chọn kiến trúc server rendering, prerender hoặc client-side fallback phù hợp.

## 1. SPA và vấn đề điều hướng đối với SEO

SPA thường dùng một HTML shell duy nhất. Khi người dùng nhấp liên kết nội bộ, router JavaScript cập nhật URL, tải dữ liệu và render component tương ứng mà không tải lại toàn bộ tài liệu.

Ví dụ các route:

~~~text
/
/products/
/products/coffee-maker-a/
/categories/coffee-makers/
/guides/choose-coffee-maker/
~~~

Người dùng có thể thấy mỗi route như một trang riêng. Tuy nhiên, về mặt HTTP, nếu chuyển route chỉ bằng History API, trình duyệt vẫn đang dùng cùng một document đã tải ban đầu.

### Điều gì xảy ra khi người dùng điều hướng?

Một luồng điều hướng phía client có thể gồm:

1. Người dùng nhấp vào liên kết.
2. Router chặn hành vi tải lại mặc định của trình duyệt.
3. Ứng dụng gọi history.pushState() để thêm entry vào session history.
4. Router tải dữ liệu cần thiết.
5. Component tương ứng được render.
6. Document title, metadata và nội dung được cập nhật.
7. URL trên thanh địa chỉ thay đổi.

Đối với người dùng, đây có thể là một lần chuyển trang bình thường. Đối với crawler, cần kiểm tra thêm khả năng khám phá liên kết, tải route trực tiếp, render nội dung và nhận đúng HTTP response.

### Vì sao một SPA có thể gặp soft 404?

Nhiều máy chủ static hosting được cấu hình fallback:

~~~text
mọi request không khớp file tĩnh
    → trả /index.html
    → HTTP 200
~~~

Cấu hình này giúp router phía client xử lý deep link. Nhưng nếu áp dụng cho cả URL không tồn tại, server không phân biệt được:

- Route hợp lệ cần tải SPA shell.
- Route không tồn tại.
- Sản phẩm đã bị xóa.
- Bài viết đã chuyển sang URL khác.
- Request gặp lỗi backend tạm thời.

Nếu tất cả đều trả 200, JavaScript phải tự xác định trạng thái sau khi tải dữ liệu. Nếu nội dung cuối cùng là thông báo không tồn tại, Google có thể phân loại URL là soft 404.

## 2. Phân biệt document request và API request

Một SPA thường có nhiều loại request. Không được đọc status của API rồi mặc định đó là status của trang HTML.

### Document request

Đây là request tải tài liệu cho URL trên thanh địa chỉ, ví dụ:

~~~http
GET /products/coffee-maker-a/ HTTP/1.1
Host: www.example.com
~~~

Server có thể trả HTML shell, HTML đã render sẵn, redirect hoặc lỗi. Status của request này là response code ban đầu của URL trang.

### API request

Sau khi tải shell, JavaScript có thể gọi:

~~~http
GET /api/products/coffee-maker-a HTTP/1.1
Host: www.example.com
Accept: application/json
~~~

API có thể trả dữ liệu sản phẩm, 404 nếu SKU không tồn tại hoặc 503 nếu dịch vụ tạm thời không khả dụng.

Status của API phản ánh request API. Nó không tự động thay đổi status của document đã tải trước đó.

### Ví dụ hai lớp response

| Request | Status | Ý nghĩa |
|---|---:|---|
| GET /products/coffee-maker-a/ | 200 | HTML document đã tải thành công |
| GET /api/products/coffee-maker-a | 200 | API trả dữ liệu sản phẩm |
| GET /products/missing-item/ | 200 | SPA shell đã tải, chưa biết route có tồn tại |
| GET /api/products/missing-item | 404 | API không tìm thấy sản phẩm |
| GET /api/products/coffee-maker-a | 503 | API tạm thời không khả dụng |

Nếu route thứ ba render một trang “Không tìm thấy sản phẩm” nhưng document vẫn trả 200, URL có nguy cơ trở thành soft 404. Cần thiết kế server hoặc chiến lược client-side fallback để truyền đạt trạng thái trang phù hợp.

### Đừng nhầm lỗi mạng với tài nguyên không tồn tại

Nếu API trả 500 hoặc 503, không nên biến lỗi đó thành trang 404. Sản phẩm có thể vẫn tồn tại nhưng hệ thống đang gặp sự cố.

Tương tự, timeout, DNS failure, CORS error hoặc JavaScript exception không chứng minh route không tồn tại. Cần có trạng thái lỗi riêng để người dùng thử lại và để đội kỹ thuật xác định nguyên nhân.

## 3. History API gồm những thành phần nào?

History API cho phép ứng dụng làm việc với session history của trình duyệt.

Các thành phần quan trọng:

- history.pushState(): thêm một entry mới vào lịch sử.
- history.replaceState(): thay entry hiện tại.
- history.back(): quay lại entry trước.
- history.forward(): đi tới entry tiếp theo.
- history.go(): di chuyển tương đối trong lịch sử.
- popstate: sự kiện khi active history entry thay đổi qua thao tác điều hướng lịch sử.

### pushState()

pushState() thêm một entry mới vào session history và có thể cập nhật URL mà không tải document mới.

~~~javascript
history.pushState(
  { page: "product", productId: "coffee-maker-a" },
  "",
  "/products/coffee-maker-a/"
);
~~~

Sau thao tác này, thanh địa chỉ hiển thị URL mới. Trình duyệt không tự tải HTML mới và cũng không tự gọi API để lấy nội dung. Router phải cập nhật giao diện tương ứng.

### replaceState()

replaceState() thay entry hiện tại thay vì thêm entry mới.

~~~javascript
history.replaceState(
  { page: "product", productId: "coffee-maker-a" },
  "",
  "/products/coffee-maker-a/"
);
~~~

Có thể dùng khi:

- Chuẩn hóa URL hiện tại.
- Thay trạng thái ban đầu sau khi ứng dụng khởi tạo.
- Loại bỏ một query parameter tạm thời sau khi xử lý.
- Cập nhật state mà không tạo thêm một bước Back.

Không dùng replaceState() cho mọi lần điều hướng nếu người dùng cần quay lại màn hình trước đó.

URL mới truyền vào pushState() hoặc replaceState() phải cùng origin với document hiện tại. Nếu ứng dụng cố cập nhật sang một origin khác, trình duyệt sẽ từ chối thao tác. Đối tượng state cũng cần có thể được serialize theo cơ chế của trình duyệt.

### popstate

Khi người dùng nhấn Back hoặc Forward và trình duyệt chuyển sang một history entry, sự kiện popstate có thể được phát. Router cần đọc URL hiện tại và render route tương ứng.

~~~javascript
window.addEventListener("popstate", () => {
  renderRoute(window.location.pathname);
});
~~~

Đoạn mã chỉ minh họa ý tưởng. Router thực tế cần xử lý query parameters, trạng thái tải dữ liệu, lỗi, title và các metadata liên quan.

### pushState() không tự phát popstate

Đây là chi tiết dễ gây lỗi:

- Gọi pushState() không tự phát popstate.
- Gọi replaceState() không tự phát popstate.
- popstate xảy ra khi trình duyệt kích hoạt một history entry khác, chẳng hạn Back hoặc Forward.
- Router phải tự render sau khi gọi pushState() hoặc replaceState().

Nếu ứng dụng chỉ cập nhật URL mà không cập nhật nội dung, URL và giao diện sẽ không đồng bộ.

## 4. Thiết kế router SPA nhất quán

Router cần bảo đảm một URL luôn đại diện cho một trạng thái nội dung xác định.

### Các trách nhiệm của router

- Nhận diện route từ URL.
- Xác định route hợp lệ hay không.
- Tải dữ liệu tương ứng.
- Render nội dung.
- Cập nhật title và metadata.
- Quản lý history.
- Xử lý Back và Forward.
- Xử lý loading, error và not found.
- Khôi phục trạng thái khi tải trực tiếp hoặc refresh.

### Ví dụ router tối giản

~~~javascript
function renderCurrentRoute() {
  const url = new URL(window.location.href);
  const path = url.pathname;

  if (path === "/") {
    renderHome();
    return;
  }

  if (path === "/products/coffee-maker-a/") {
    renderProduct("coffee-maker-a");
    return;
  }

  renderNotFound();
}

function navigate(path) {
  history.pushState({}, "", path);
  renderCurrentRoute();
}

window.addEventListener("popstate", renderCurrentRoute);

renderCurrentRoute();
~~~

Đây là ví dụ minh họa, chưa có xử lý fetch, loading, error, title hoặc server response. Trong ứng dụng thật, cần có route table rõ ràng và kiểm tra trạng thái dữ liệu.

### Không dùng route matching quá rộng

Ví dụ:

~~~javascript
if (location.pathname.startsWith("/products/")) {
  renderProductPage();
}
~~~

Nếu không kiểm tra slug và dữ liệu, route /products/this-item-does-not-exist/ có thể render một template sản phẩm rỗng nhưng vẫn được xem như trang hợp lệ.

Cần phân biệt:

- Route pattern hợp lệ.
- Resource thực tế tồn tại.
- Resource có thể truy cập công khai.
- Resource tạm thời không tải được.

### Định nghĩa route table

Có thể quản lý route theo bảng:

| Pattern | Loại trang | Dữ liệu cần | Trạng thái khi không tồn tại |
|---|---|---|---|
| / | Home | Nội dung trang chủ | 200 |
| /products/:slug/ | Product | Product record | 404 |
| /categories/:slug/ | Category | Category record | 404 |
| /guides/:slug/ | Article | Article record | 404 |
| /account/ | Account | Session và quyền | 401/403 hoặc luồng login |
| /search/ | Search results | Query | Theo chính sách search page |

Bảng route giúp xác định status mong muốn trước khi triển khai router và server fallback.

## 5. Liên kết điều hướng phải có URL thật

Crawler và trình duyệt cần có khả năng khám phá liên kết thông qua HTML.

### Dùng anchor với href

~~~html
<a href="/products/coffee-maker-a/">
  Máy pha cà phê ABC
</a>
~~~

Đây là liên kết có đích đến rõ ràng. JavaScript có thể nâng cấp trải nghiệm bằng cách chặn click và điều hướng nội bộ qua History API, nhưng href vẫn cần tồn tại.

### Tránh chỉ dùng onclick

Không nên chỉ dùng:

~~~html
<div onclick="navigateToProduct('coffee-maker-a')">
  Máy pha cà phê ABC
</div>
~~~

Cách này không cung cấp một anchor chuẩn với URL đích. Crawler có thể khó khám phá, người dùng không thể mở bằng tab mới theo cách thông thường và khả năng truy cập kém hơn.

### Intercept link có chọn lọc

Nếu router chặn click, chỉ nên xử lý liên kết nội bộ phù hợp:

- Cùng origin.
- Không có target khác như _blank.
- Không có download attribute.
- Không phải click chuột giữa hoặc tổ hợp phím mở tab.
- Không có modifier key như Ctrl/Cmd.
- Không phải liên kết ngoài.
- Không bị đánh dấu để bỏ qua router.

Nếu không phù hợp, để trình duyệt xử lý mặc định.

### Không dùng javascript: URL

Không nên tạo link:

~~~html
<a href="javascript:void(0)" onclick="navigate('/products/coffee-maker-a/')">
  Xem sản phẩm
</a>
~~~

Dùng href với URL thật giúp điều hướng hoạt động cả khi JavaScript chưa chạy và giúp crawler khám phá route.

## 6. Deep links và tải trực tiếp một route

Deep link là URL dẫn thẳng đến một trang con, không đi qua trang chủ trước.

Ví dụ:

~~~text
https://www.example.com/products/coffee-maker-a/
https://www.example.com/guides/choose-coffee-maker/
~~~

Một SPA tốt phải xử lý được các trường hợp:

- Người dùng nhập URL vào thanh địa chỉ.
- Người dùng mở link từ email hoặc mạng xã hội.
- Crawler truy cập trực tiếp.
- Người dùng refresh trang con.
- Người dùng mở link trong tab mới.
- Người dùng quay lại bằng Back/Forward.

### Lỗi refresh 404

Nếu server chỉ phục vụ /index.html tại root mà không có route fallback, request trực tiếp đến /products/coffee-maker-a/ có thể trả 404 dù route hoạt động khi điều hướng từ trang chủ.

Cần cấu hình server để xử lý route hợp lệ và phục vụ đúng ứng dụng hoặc HTML đã render.

### Fallback không được áp dụng cho mọi URL

Một cấu hình fallback trả 200 cho tất cả path có thể làm deep link hoạt động nhưng đồng thời biến URL không tồn tại thành soft 404.

Server cần biết route hoặc resource nào hợp lệ, hoặc SPA cần áp dụng một chiến lược xử lý soft 404 được Google hỗ trợ khi client-side rendering là kiến trúc bắt buộc.

### Kiểm tra bằng request trực tiếp

Không chỉ nhấp qua menu để kiểm tra. Hãy mở từng URL trong cửa sổ mới hoặc gửi HTTP request trực tiếp để xác nhận server trả đúng response.

## 7. URL path, query parameter và fragment

Một URL có thể gồm nhiều thành phần:

~~~text
https://www.example.com/products/coffee-maker-a/?color=black#specifications
~~~

- Scheme: https.
- Host: www.example.com.
- Path: /products/coffee-maker-a/.
- Query: ?color=black.
- Fragment: #specifications.

Các thành phần có hành vi khác nhau đối với server, router và crawler.

### Path

Path thường dùng để xác định resource hoặc route.

Ví dụ:

~~~text
/products/coffee-maker-a/
/categories/coffee-makers/
/guides/choose-coffee-maker/
~~~

Đây là lựa chọn phù hợp cho các trang nội dung cần có URL độc lập và có thể được index.

### Query parameter

Query parameter thường dùng cho trạng thái lọc, tìm kiếm, sắp xếp, phân trang hoặc tracking.

Ví dụ:

~~~text
/products/?brand=abc
/products/?brand=abc&sort=price-asc
/search/?q=coffee
~~~

Cần xác định parameter nào tạo nội dung khác biệt có giá trị và parameter nào chỉ thay đổi cách trình bày. Tránh tạo vô hạn URL gần trùng lặp.

### Fragment

Fragment bắt đầu bằng dấu #:

~~~text
/guides/seo/#history-api
~~~

Fragment thường dùng để điều hướng đến một phần trong cùng tài liệu hoặc thay đổi trạng thái phía client. Fragment không được gửi trong HTTP request đến server.

### Không coi mọi fragment là trang SEO độc lập

Các URL:

~~~text
/products/#coffee-maker-a
/products/#coffee-maker-b
~~~

thường vẫn là cùng một document với các fragment khác nhau. Không nên dùng hash để tạo các trang sản phẩm độc lập cần được crawl và index như URL riêng.

Nếu mỗi sản phẩm cần một trang tìm kiếm riêng, hãy dùng path ổn định:

~~~text
/products/coffee-maker-a/
/products/coffee-maker-b/
~~~

## 8. Fragment và hash routing

Một số SPA dùng hash routing, trong đó phần sau dấu # quyết định route.

Ví dụ:

~~~text
https://www.example.com/#/products/coffee-maker-a
https://www.example.com/#/guides/choose-coffee-maker
~~~

Trình duyệt không gửi fragment lên server. Server chỉ nhận request cho document /. Router JavaScript đọc fragment rồi render màn hình tương ứng.

### Ưu điểm của hash routing

- Có thể hoạt động trên hosting tĩnh đơn giản.
- Không cần cấu hình server rewrite cho từng path.
- Tránh lỗi refresh route trong một số hạ tầng cũ.

### Hạn chế đối với SEO

- Các màn hình khác nhau vẫn chia sẻ cùng document path.
- Server không thể trả status riêng theo fragment.
- Canonical và sitemap khó thể hiện mỗi màn hình như một URL độc lập.
- Crawler không xem mỗi fragment như một URL tài liệu riêng theo cách thông thường.
- Chia sẻ link và analytics cần quy ước xử lý riêng.

### Khi nào dùng fragment?

Phù hợp cho:

- Anchor đến một heading.
- Tab hoặc trạng thái trong cùng tài liệu nếu không cần index riêng.
- Điều hướng nội dung dài.
- Lưu trạng thái UI không cần một document URL độc lập.

Không phù hợp khi cần tạo nhiều trang sản phẩm, danh mục hoặc bài viết riêng biệt.

### Hashchange

Khi fragment thay đổi qua thao tác như gán location.hash, trình duyệt có thể phát sự kiện hashchange.

~~~javascript
window.addEventListener("hashchange", () => {
  renderFromHash(window.location.hash);
});
~~~

Lưu ý: pushState() và replaceState() không tự phát hashchange ngay cả khi URL có fragment thay đổi. Router cần xử lý sự kiện tương ứng với cách cập nhật URL mà ứng dụng dùng.

## 9. History API và fragment khác nhau thế nào?

| Tiêu chí | History API path routing | Fragment/hash routing |
|---|---|---|
| URL ví dụ | /products/item-a/ | /#/products/item-a |
| Server nhận path route | Có | Không, chỉ nhận document path |
| Có thể trả status riêng theo route | Có thể, nếu server nhận diện route | Không dựa vào fragment |
| Deep link | Cần server hỗ trợ route | Thường tải shell root |
| Canonical riêng cho từng trang | Có thể triển khai | Khó thể hiện bằng fragment |
| Phù hợp trang cần index riêng | Có, nếu triển khai đúng | Không nên dùng |
| Điều hướng Back/Forward | History API | Fragment history hoặc router state |
| Cần JavaScript | Cho trải nghiệm SPA | Có |

### Khuyến nghị

Nếu SPA chứa các trang sản phẩm, danh mục và nội dung cần index riêng, ưu tiên URL path ổn định với History API hoặc một router hỗ trợ URL chuẩn. Fragment nên dành cho điều hướng trong cùng một tài liệu hoặc trạng thái không cần index riêng.

## 10. popstate, hashchange và đồng bộ trạng thái

Router cần biết khi nào URL thay đổi do ứng dụng và khi nào do người dùng điều hướng lịch sử.

### Luồng pushState

~~~javascript
function navigate(url) {
  history.pushState({}, "", url);
  renderRoute(new URL(url, location.origin));
}
~~~

Ứng dụng phải tự gọi renderRoute sau pushState.

### Luồng Back/Forward

~~~javascript
window.addEventListener("popstate", () => {
  renderRoute(new URL(location.href));
});
~~~

Khi người dùng quay lại entry trước, router đọc URL mới và render đúng trang.

### Luồng fragment

~~~javascript
window.addEventListener("hashchange", () => {
  scrollToFragment(location.hash);
});
~~~

Nếu ứng dụng dùng fragment để chuyển trạng thái UI, cần bảo đảm trạng thái đó có thể khôi phục khi Back/Forward.

### Không để URL và nội dung lệch nhau

Một số lỗi thường gặp:

- URL đổi nhưng nội dung không đổi.
- Nội dung đổi nhưng URL không đổi.
- Back đổi URL nhưng component vẫn giữ dữ liệu trang sau.
- Query parameter bị mất khi chuyển route.
- Scroll position không được khôi phục.
- Title vẫn giữ tên trang cũ.
- Canonical vẫn trỏ về URL trước.
- Router tải dữ liệu trùng lặp khi popstate.

Mỗi history entry cần dẫn đến một trạng thái có thể khôi phục hoặc có quy tắc tải lại xác định.

## 11. Cập nhật title, metadata và canonical khi route thay đổi

Mỗi trang cần metadata phản ánh nội dung đang hiển thị.

Trong SPA, khi điều hướng nội bộ, router cần cập nhật:

- document.title.
- Meta description.
- Canonical URL.
- Robots directives nếu có khác biệt.
- Open Graph metadata khi cần.
- Structured data phù hợp với trang.
- H1 và nội dung chính.

### Ví dụ cập nhật title

~~~javascript
function setPageTitle(title) {
  document.title = title;
}
~~~

### Canonical theo route

Mỗi trang indexable nên có canonical nhất quán với URL chuẩn của nó.

Ví dụ:

~~~html
<link
  rel="canonical"
  href="https://www.example.com/products/coffee-maker-a/"
>
~~~

Trong SPA, canonical cần được cập nhật khi route đổi và cần có mặt trong HTML/rendered output mà Google xử lý. Không để mọi route cùng canonical về trang chủ.

### Không dùng canonical để sửa route lỗi

Canonical không biến URL không tồn tại thành URL hợp lệ. Nếu sản phẩm đã bị xóa, hãy trả status phù hợp hoặc redirect đến trang thay thế tương đương khi có lý do.

### Metadata phải khớp nội dung thực tế

Nếu title nói “Máy pha cà phê ABC” nhưng component đang hiển thị trang lỗi hoặc dữ liệu sản phẩm khác, đó là lỗi đồng bộ route và metadata. Cần cập nhật chúng cùng một trạng thái route đã xác định.

## 12. HTTP status code cho route SPA

HTTP status là tín hiệu quan trọng cho trình duyệt và crawler. Một SPA cần có chiến lược status cho từng loại route.

| Status | Ý nghĩa | Trường hợp thường gặp |
|---|---|---|
| 200 OK | Request thành công | Trang hợp lệ |
| 301 Moved Permanently | Chuyển hướng vĩnh viễn | URL cũ có URL thay thế tương đương |
| 302 Found | Chuyển hướng tạm thời | Điều hướng tạm thời |
| 307 Temporary Redirect | Redirect tạm thời, giữ method | Luồng tạm thời cần giữ method |
| 308 Permanent Redirect | Redirect vĩnh viễn, giữ method | Chuyển URL vĩnh viễn cần giữ method |
| 304 Not Modified | Nội dung chưa thay đổi theo validator | Cache revalidation |
| 400 Bad Request | Request không hợp lệ | Request sai cú pháp hoặc parameter |
| 401 Unauthorized | Cần xác thực | Route hoặc API yêu cầu đăng nhập |
| 403 Forbidden | Không có quyền | Người dùng đã xác thực nhưng không được phép |
| 404 Not Found | Không tìm thấy | Route hoặc resource không tồn tại |
| 410 Gone | Đã bị gỡ vĩnh viễn | Nội dung bị xóa và không có thay thế |
| 429 Too Many Requests | Quá nhiều request | Rate limit hoặc hệ thống bị quá tải |
| 500 Internal Server Error | Lỗi server | Backend gặp lỗi |
| 503 Service Unavailable | Tạm thời không khả dụng | Bảo trì hoặc quá tải |

### Status của document và API

Nếu document trả 200 nhưng API trả 404, Google có thể vẫn thấy document shell 200 rồi nhận nội dung lỗi sau khi render. Đối với route sản phẩm không tồn tại, cần có chiến lược để URL trang phản ánh trạng thái not found, thay vì chỉ dựa vào API.

### Không dùng 200 cho mọi trạng thái

Một response 200 chỉ nói request thành công ở lớp HTTP. Nó không chứng minh nội dung hợp lệ, hữu ích hoặc đủ điều kiện index. Google có thể nhận diện soft 404 khi nội dung thể hiện lỗi hoặc gần như trống.

## 13. Soft 404 là gì?

Soft 404 xảy ra khi URL hiển thị nội dung cho biết tài nguyên không tồn tại hoặc không có nội dung hữu ích, nhưng server trả mã thành công như 200.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
~~~

Nội dung:

~~~text
Không tìm thấy sản phẩm.
Sản phẩm này có thể đã bị xóa hoặc không còn tồn tại.
~~~

Đây là tín hiệu mâu thuẫn:

- HTTP nói request thành công.
- Nội dung nói tài nguyên không tồn tại.

Google có thể nhận diện sự mâu thuẫn và báo soft 404 trong Page Indexing report.

### Các nguyên nhân thường gặp trong SPA

- Server fallback mọi URL về index.html với 200.
- API trả 404 nhưng document vẫn trả 200.
- Router không kiểm tra slug hoặc ID.
- Trang lỗi render gần như trống.
- JavaScript bị lỗi khiến nội dung chính không tải.
- Request dữ liệu bị chặn hoặc timeout.
- Trang tìm kiếm nội bộ không có kết quả nhưng trả 200 và nội dung quá ít.
- Route đã bị xóa nhưng vẫn giữ component placeholder.
- Trang redirect về homepage bằng JavaScript dù tài nguyên không tồn tại.

### Soft 404 khác 404 thật

| Tình trạng | HTTP response | Nội dung | Diễn giải |
|---|---:|---|---|
| Trang hợp lệ | 200 | Nội dung trang đầy đủ | Thành công |
| Trang không tồn tại đúng cách | 404 | Thông báo không tìm thấy | Not found |
| Trang đã gỡ vĩnh viễn | 410 | Thông báo đã gỡ | Gone |
| Soft 404 | 200 | Thông báo không tồn tại hoặc nội dung rỗng | Mâu thuẫn |
| Redirect đến trang thay thế phù hợp | 301/308 | URL mới tương đương | Moved |
| Redirect mọi URL lỗi về homepage | 302/301 | Nội dung không liên quan | Có thể bị coi là soft 404 |

## 14. Xử lý route không tồn tại trong SPA

Cách tốt nhất là để server biết trạng thái route và trả response phù hợp ngay ở document request.

### Phương án 1: Server-side rendering (SSR)

Server xác định route, tải dữ liệu và render HTML trước khi gửi response.

Ví dụ:

- Route sản phẩm hợp lệ: trả 200 với HTML sản phẩm.
- Sản phẩm không tồn tại: trả 404 với trang not found.
- Bài viết đã chuyển: trả redirect 301/308 đến URL mới.
- Khu vực riêng tư: yêu cầu xác thực.

Ưu điểm là crawler và người dùng nhận được status cùng nội dung nhất quán ngay từ đầu.

### Phương án 2: Static generation hoặc prerender

Với route có thể xác định trước, build tạo HTML tĩnh. Server hoặc CDN phục vụ file tương ứng.

Cần có quy tắc cho URL không tồn tại: không trả trang fallback 200 cho mọi path nếu nội dung là not found. Static hosting cần hỗ trợ custom 404 hoặc route resolution phù hợp.

### Phương án 3: Hybrid rendering

Có thể dùng SSR/SSG cho các trang công khai cần SEO, trong khi cart, account hoặc các màn hình tương tác được render phía client.

Ví dụ:

- Product pages: SSR hoặc SSG.
- Category pages: SSR hoặc SSG.
- Editorial pages: SSG.
- Account dashboard: client-side sau xác thực.
- Checkout: client-side với kiểm soát truy cập và status phù hợp.

Đây là lựa chọn phổ biến khi website cần cả SEO và trải nghiệm ứng dụng.

### Phương án 4: Client-side fallback theo hướng dẫn Google

Google Search Central mô tả hai cách để xử lý soft 404 trong SPA client-side rendering:

1. JavaScript redirect đến một URL mà server trả status 404.
2. Thêm meta robots noindex vào trang lỗi bằng JavaScript.

Ví dụ chuyển đến URL server trả 404:

~~~javascript
fetch("/api/products/" + productId)
  .then((response) => {
    if (response.status === 404) {
      window.location.href = "/not-found";
      return null;
    }

    if (!response.ok) {
      throw new Error("Product service unavailable");
    }

    return response.json();
  })
  .then((product) => {
    if (product) {
      renderProduct(product);
    }
  })
  .catch(renderTemporaryError);
~~~

Ví dụ thêm noindex cho trạng thái lỗi:

~~~javascript
function markAsNoindex() {
  let meta = document.querySelector('meta[name="robots"]');

  if (!meta) {
    meta = document.createElement("meta");
    meta.name = "robots";
    document.head.appendChild(meta);
  }

  meta.content = "noindex";
}
~~~

Cách noindex phía client là phương án xử lý khi kiến trúc client-side rendering không thể trả status riêng. Nó không thay thế response 404 thật khi server có thể xác định resource không tồn tại. Crawler phải được phép crawl và render trang để đọc chỉ thị noindex.

### Không dùng noindex cho lỗi tạm thời

Nếu API gặp 503 hoặc timeout, không nên đánh dấu route sản phẩm là noindex chỉ vì dữ liệu chưa tải được trong một lần. Hãy hiển thị lỗi tạm thời, cho phép retry và xử lý status server đúng bản chất.

## 15. Chọn giữa 404, 410 và redirect

Không phải mọi trang bị xóa đều cần cùng một response.

### Dùng 404 khi

- URL chưa từng tồn tại.
- Slug hoặc ID không hợp lệ.
- Resource không tìm thấy.
- Không có trang thay thế tương đương.
- Route sai hoặc gõ nhầm.

### Dùng 410 khi

- Nội dung đã bị xóa vĩnh viễn.
- Doanh nghiệp xác nhận không có kế hoạch khôi phục.
- Không có URL thay thế phù hợp.

Google xử lý 404 và 410 tương tự trong việc loại URL khỏi index; 410 thể hiện rõ tài nguyên đã gone.

### Dùng 301 hoặc 308 khi

- Trang đã chuyển vĩnh viễn.
- Có URL mới thay thế tương đương.
- Cần chuyển người dùng và crawler đến nội dung tương ứng.

Ví dụ:

~~~text
/products/coffee-maker-old/
    → 301
/products/coffee-maker-new/
~~~

Chỉ redirect khi nội dung thay thế thực sự phù hợp. Không redirect hàng loạt trang đã xóa về homepage hoặc category chung nếu không có quan hệ tương đương.

### Dùng 302 hoặc 307 khi

- Việc chuyển hướng chỉ tạm thời.
- URL gốc vẫn là URL chuẩn dài hạn.
- Có lý do vận hành để chuyển người dùng trong một khoảng thời gian.

### Không dùng redirect để che lỗi API

Nếu API đang gặp 503, redirect người dùng đến trang 404 là sai bản chất. Hãy phân biệt resource không tồn tại với hệ thống tạm thời không thể trả dữ liệu.

## 16. Redirect trong router SPA và redirect HTTP

Có hai loại redirect cần phân biệt.

### Client-side redirect

JavaScript thay đổi URL hoặc gọi:

~~~javascript
window.location.replace("/new-url/");
~~~

Trình duyệt thực hiện điều hướng đến URL mới. Request mới đến server sẽ nhận status của URL đích, nhưng URL cũ ban đầu có thể vẫn trả 200.

Google có thể xử lý JavaScript redirect trong một số trường hợp, nhưng redirect HTTP phía server rõ ràng và đáng tin cậy hơn cho việc chuyển URL vĩnh viễn.

### HTTP redirect

Server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://www.example.com/new-url/
~~~

Crawler nhận được redirect ngay từ response của URL cũ.

### Khi nào nên dùng server redirect?

- Đổi slug.
- Chuyển cấu trúc URL.
- Gộp nội dung.
- Chuẩn hóa URL.
- Thay route cũ bằng route mới.
- Di chuyển domain hoặc protocol.

### Tránh redirect chain

Không nên tạo:

~~~text
/old-a/
  → /old-b/
  → /new-c/
  → /final/
~~~

Nếu có thể, chuyển trực tiếp từ URL cũ đến URL cuối. Redirect chain làm tăng số request và phức tạp việc crawl.

## 17. URL normalization và canonical trong SPA

Một nội dung không nên có nhiều URL tương đương mà không có quy tắc chuẩn.

### Các biến thể thường gặp

~~~text
/products/coffee-maker-a
/products/coffee-maker-a/
/Products/Coffee-Maker-A/
/products/coffee-maker-a/?utm_source=email
/products/coffee-maker-a/?sort=price
~~~

Cần xác định URL chuẩn và cách xử lý biến thể.

### Chuẩn hóa trailing slash

Chọn một quy tắc:

- Có slash cuối.
- Hoặc không có slash cuối.

Server nên redirect biến thể không chuẩn đến URL chuẩn nếu chúng cùng một resource.

### Chuẩn hóa chữ hoa/chữ thường

Nếu server coi path không phân biệt chữ hoa/chữ thường, cần có quy tắc chuẩn. Tránh để nhiều URL khác nhau trả cùng nội dung mà không có canonical hoặc redirect phù hợp.

### Query parameters

Phân loại:

- Tracking parameters: thường không tạo trang index riêng.
- Sort parameters: thường không cần index riêng nếu nội dung chỉ thay đổi thứ tự.
- Filter parameters: có thể tạo trang hữu ích hoặc crawl trap tùy tổ hợp.
- Search query: thường không cần index hàng loạt.
- Pagination: cần chiến lược URL và nội dung riêng.
- Session parameters: tránh đưa vào URL nếu có thể.

### Canonical

Canonical giúp chỉ ra URL chuẩn trong nhóm trang trùng hoặc tương tự. Nó không thay thế status 404 và không sửa được route không tồn tại.

Trong SPA, canonical cần khớp route đang render và URL chuẩn cuối cùng sau redirect.

## 18. API error và trạng thái giao diện

Một SPA cần phân loại lỗi dữ liệu để không render sai loại trang.

### Các trạng thái nên tách

- Loading.
- Success.
- Not found.
- Unauthorized.
- Forbidden.
- Validation error.
- Rate limited.
- Temporary server error.
- Network error.
- Unknown error.

### Bảng ánh xạ gợi ý

| API status | Ý nghĩa | Cách xử lý giao diện |
|---|---|---|
| 200 | Dữ liệu hợp lệ | Render nội dung |
| 400 | Request sai | Hiển thị lỗi đầu vào hoặc lỗi request |
| 401 | Chưa xác thực | Hiển thị luồng đăng nhập phù hợp |
| 403 | Không có quyền | Trang không có quyền |
| 404 | Resource không tồn tại | Xử lý route not found |
| 409 | Xung đột trạng thái | Hướng dẫn làm mới hoặc xử lý conflict |
| 429 | Quá nhiều request | Retry có giới hạn và backoff |
| 500 | Lỗi server | Lỗi tạm thời |
| 503 | Dịch vụ không khả dụng | Thông báo thử lại sau |
| Network error | Không nhận response | Giữ trạng thái lỗi kết nối |

Không phải mọi API 404 đều có nghĩa document route phải là 404. Ví dụ endpoint gợi ý sản phẩm không có kết quả không làm trang category trở thành trang không tồn tại. Cần hiểu resource nào được yêu cầu và vai trò của API đó.

### Không hiển thị trang trắng khi API lỗi

Nếu API không tải được, người dùng cần biết:

- Điều gì chưa tải được.
- Có thể thử lại không.
- Có lựa chọn điều hướng khác không.
- Dữ liệu đã lưu có an toàn không.

Một trang trắng hoặc gần như trống có thể bị hiểu là nội dung chất lượng thấp hoặc soft 404 nếu crawler không tải được tài nguyên quan trọng.

## 19. Kiểm tra điều hướng Back, Forward và refresh

Điều hướng là một phần của trải nghiệm và cũng ảnh hưởng cách route được khám phá.

### Bộ kiểm tra điều hướng

1. Mở trang chủ.
2. Nhấp vào một trang danh mục.
3. Mở một trang sản phẩm.
4. Nhấn Back.
5. Xác nhận quay lại danh mục.
6. Nhấn Forward.
7. Xác nhận quay lại sản phẩm.
8. Refresh tại trang sản phẩm.
9. Mở URL sản phẩm trong tab mới.
10. Copy URL và mở ở cửa sổ riêng tư.

### Điều cần quan sát

- URL có thay đổi đúng không?
- Nội dung có khớp URL không?
- Title có được cập nhật không?
- Back/Forward có khôi phục đúng route không?
- Scroll position có phù hợp không?
- Query parameters có được giữ không?
- Refresh có trả đúng trang không?
- Request trực tiếp có status phù hợp không?
- Có redirect loop hoặc route bị lặp không?

### Kiểm tra trạng thái tìm kiếm và filter

Nếu người dùng chọn filter, sort hoặc pagination:

- URL có phản ánh trạng thái cần chia sẻ không?
- Back có khôi phục filter trước đó không?
- Refresh có giữ trạng thái không?
- Các filter có tạo vô hạn URL không cần thiết không?
- Canonical có đúng không?
- Crawler có thể khám phá các trang có giá trị không?

## 20. Kiểm tra fragment và hash routing

Nếu ứng dụng dùng fragment, cần xác định fragment đang được dùng làm gì.

### Kiểm tra anchor trong cùng trang

~~~html
<a href="#specifications">Thông số kỹ thuật</a>

<section id="specifications">
  <h2>Thông số kỹ thuật</h2>
</section>
~~~

Đây là cách sử dụng fragment hợp lý để di chuyển đến một phần của cùng tài liệu.

### Kiểm tra hash route

~~~text
/#/products/coffee-maker-a
~~~

Cần xác nhận:

- Router có đọc fragment khi tải lần đầu không?
- Back/Forward có khôi phục đúng state không?
- Link có thể chia sẻ và mở lại không?
- Ứng dụng có cập nhật title không?
- Các màn hình có cần index riêng không?
- Có thể chuyển sang path routing không?

Nếu nội dung cần index độc lập, nên thiết kế path URL thay cho fragment.

### Kiểm tra event

- location.hash thay đổi có phát hashchange không?
- pushState thay đổi fragment có được router xử lý không?
- Router có nghe popstate và hashchange trùng lặp gây render hai lần không?
- Scroll đến anchor có bị header cố định che mất heading không?

## 21. Kiểm tra bằng DevTools Network

Browser DevTools giúp phân biệt document response và API response.

### Cách kiểm tra

1. Mở tab Network.
2. Bật Preserve log.
3. Tải trực tiếp một route.
4. Lọc theo Doc để tìm document request.
5. Ghi status code và response headers.
6. Lọc Fetch/XHR để xem API.
7. Mở từng request và kiểm tra URL, status, response body.
8. Quan sát redirect chain.
9. Kiểm tra lỗi JavaScript ở Console.

### Những điều cần ghi lại

- Document URL.
- Document status.
- Content-Type.
- Location nếu có redirect.
- Cache-Control.
- X-Robots-Tag nếu có.
- API endpoint và status.
- Thời gian phản hồi.
- Request bị blocked hoặc failed.
- JavaScript exception.

### Ví dụ

| Kiểm tra | Kết quả | Nhận định |
|---|---|---|
| Document /products/item-a/ | 200 | Trang shell tải thành công |
| API /api/products/item-a | 200 | Product tồn tại |
| Document /products/missing/ | 200 | Cần kiểm tra soft 404 |
| API /api/products/missing | 404 | Resource không tồn tại |
| Rendered page | “Không tìm thấy” | Có nguy cơ soft 404 |
| Document /not-found/ | 404 | URL lỗi trả status đúng |

Không chỉ nhìn giao diện. Hãy đọc response đầu tiên và các request sau đó.

## 22. Kiểm tra HTTP bằng command line

Có thể dùng curl để kiểm tra response của URL.

### Xem status và redirect

~~~bash
curl -I https://www.example.com/products/coffee-maker-a/
~~~

### Không theo redirect

~~~bash
curl -I https://www.example.com/old-product/
~~~

### Theo redirect chain

~~~bash
curl -I -L https://www.example.com/old-product/
~~~

### Lấy HTML response

~~~bash
curl -L https://www.example.com/products/coffee-maker-a/
~~~

### Kiểm tra URL không tồn tại

~~~bash
curl -I https://www.example.com/products/this-product-does-not-exist/
~~~

Lưu ý: tùy chọn -I gửi request HEAD, không phải GET. Một số server xử lý HEAD khác GET. Khi cần xác nhận chính xác response của document request GET, có thể dùng:

~~~bash
curl -sS -D - -o /dev/null https://www.example.com/products/this-product-does-not-exist/
~~~

Kết quả cần được so sánh giữa:

- Trang hợp lệ.
- Trang không tồn tại.
- Trang đã chuyển.
- Trang cần đăng nhập.
- Trang lỗi backend.

Lưu ý: curl không thực thi JavaScript. Nó cho biết response HTTP ban đầu, không cho biết nội dung cuối cùng sau khi SPA render. Cần kết hợp browser hoặc URL Inspection để kiểm tra rendered DOM.

## 23. Kiểm tra Googlebot có thể render route

Google Search có thể xử lý JavaScript, nhưng vẫn có giới hạn về tài nguyên, thời gian và API được hỗ trợ. Cần bảo đảm nội dung quan trọng có thể được render.

### Kiểm tra bằng URL Inspection

Trong Google Search Console:

1. Mở URL Inspection.
2. Nhập URL route cần kiểm tra.
3. Xem trạng thái index.
4. Kiểm tra last crawl.
5. Xem page availability.
6. Mở View Crawled Page hoặc rendered HTML/screenshot khi có.
7. Kiểm tra nội dung chính, liên kết và metadata.
8. Xem Page Indexing report nếu URL bị phân loại soft 404.

### Kiểm tra route trực tiếp

Đừng chỉ kiểm tra homepage. Hãy kiểm tra:

- Product detail.
- Category.
- Article.
- Pagination.
- Filter page được phép index.
- Route không tồn tại.
- Route đã xóa.
- Route redirect.
- Route lỗi dữ liệu.
- Route private.

### Kiểm tra tài nguyên quan trọng

Nếu JavaScript, CSS hoặc API cần thiết bị chặn, Google có thể render trang thiếu nội dung. Kiểm tra:

- robots.txt.
- JavaScript bundle.
- API response.
- CDN.
- CORS.
- Authentication.
- Runtime error.
- Timeout.

## 24. Cách xử lý trang 404 trong SPA mà vẫn hữu ích với người dùng

Trang not found nên giúp người dùng tiếp tục hành trình.

### Nội dung nên có

- Thông báo rõ URL không tồn tại.
- Nút quay lại.
- Link đến trang chủ.
- Link đến danh mục liên quan.
- Ô tìm kiếm nếu phù hợp.
- Liên kết đến sản phẩm hoặc nội dung phổ biến.
- Cách báo lỗi liên kết.

### Ví dụ HTML

~~~html
<main>
  <h1>Không tìm thấy trang</h1>
  <p>
    Đường dẫn này không còn tồn tại hoặc đã được thay đổi.
  </p>

  <a href="/">Về trang chủ</a>
  <a href="/categories/">Xem danh mục</a>
</main>
~~~

Điểm quan trọng: HTML có thể được render bằng SPA shell, nhưng document response cần trả 404 thật khi server xác định route không tồn tại.

### Không biến trang 404 thành trang quảng cáo

Nếu trang lỗi chứa quá nhiều nội dung không liên quan, người dùng khó hiểu điều gì đã xảy ra. Giữ thông báo rõ ràng và cung cấp một số hướng đi hữu ích.

## 25. Kiểm tra sitemap và internal links của SPA

Sitemap và internal links nên phản ánh các URL công khai, hợp lệ và có giá trị.

### Sitemap

Không đưa vào sitemap:

- Route không tồn tại.
- URL trả 404 hoặc 410.
- URL redirect.
- URL có canonical trỏ sang trang khác.
- URL lỗi tạm thời.
- Route riêng tư hoặc cần đăng nhập.
- Fragment route không phải URL tài liệu độc lập.

### Internal links

- Dùng href với URL chuẩn.
- Liên kết đến route có nội dung thực.
- Cập nhật liên kết khi slug thay đổi.
- Không để menu tạo URL chỉ hoạt động sau click mà không có href.
- Tránh link đến URL tracking hoặc session.
- Kiểm tra liên kết đến route bị xóa.

### Kiểm tra bằng crawler

Crawler website có thể phát hiện:

- Link hỏng.
- Redirect chain.
- URL trả soft 404.
- Canonical sai.
- URL trùng lặp.
- Trang không có inbound link.
- Fragment hoặc query URL bất thường.

Kết quả crawl cần đối chiếu với response thực tế, vì crawler mô phỏng trình duyệt có thể khác crawler chỉ tải HTML.

## 26. Phân biệt lỗi route và lỗi nội dung

Không phải mọi trang có nội dung ít đều là soft 404. Cần phân biệt tài nguyên không tồn tại với nội dung hợp lệ nhưng ngắn hoặc chưa hoàn thiện.

### Route không tồn tại

Ví dụ /products/unknown-sku/ không có product record. Nên trả 404.

### Route tồn tại nhưng không có dữ liệu tùy chọn

Ví dụ một sản phẩm có thể không có review hoặc video. Trang sản phẩm vẫn tồn tại và có nội dung chính. Không trả 404 chỉ vì một module phụ trống.

### Route tồn tại nhưng hết hàng

Sản phẩm hết hàng không đồng nghĩa không tồn tại. Có thể giữ trang nếu sản phẩm vẫn có giá trị, cung cấp thông tin trạng thái và lựa chọn thay thế.

### Route tồn tại nhưng API module phụ lỗi

Nếu phần đánh giá không tải được nhưng thông tin sản phẩm vẫn hiển thị, không nên biến toàn trang thành 404.

### Route search không có kết quả

Trang tìm kiếm nội bộ không có kết quả có thể là trạng thái hợp lệ cho người dùng, nhưng thường không có giá trị index. Có thể áp dụng noindex theo chính sách, tránh để hàng loạt query URL được index.

## 27. Các tình huống cần test riêng

### Sản phẩm đã xóa

- Nếu có sản phẩm thay thế tương đương: redirect 301/308.
- Nếu không có thay thế: trả 404 hoặc 410.
- Xóa URL khỏi sitemap.
- Cập nhật internal links.

### Sản phẩm hết hàng tạm thời

- Giữ route nếu sản phẩm vẫn tồn tại.
- Hiển thị trạng thái tồn kho.
- Có thông báo hoặc lựa chọn thay thế.
- Không trả 404 chỉ vì tạm hết hàng.

### Danh mục rỗng

- Kiểm tra danh mục có tồn tại hay không.
- Nếu tồn tại nhưng tạm thời không có sản phẩm, có thể giữ trang với nội dung hữu ích.
- Nếu danh mục không tồn tại, trả 404.
- Không redirect mọi danh mục rỗng về homepage.

### Bài viết chuyển URL

- Redirect server-side đến URL mới.
- Cập nhật canonical.
- Cập nhật sitemap.
- Cập nhật internal links.
- Tránh redirect nhiều bước.

### API lỗi tạm thời

- Không đánh dấu route là 404.
- Hiển thị trạng thái thử lại.
- Ghi log.
- Kiểm tra 5xx.
- Theo dõi khi dịch vụ phục hồi.

## 28. Checklist kiểm thử route và status

### Điều hướng

- pushState tạo history entry đúng.
- replaceState không tạo entry dư.
- popstate khôi phục route.
- hashchange được xử lý khi cần.
- Back/Forward hoạt động.
- URL và nội dung luôn đồng bộ.
- Scroll và query state được xử lý.

### URL

- Path ổn định và dễ hiểu.
- Query parameters có quy tắc.
- Fragment chỉ dùng cho trạng thái hoặc anchor phù hợp.
- Canonical khớp URL chuẩn.
- Không có URL session.
- Redirect normalization hoạt động.

### Deep links

- Mở trực tiếp route thành công.
- Refresh route con thành công.
- Mở link trong tab mới thành công.
- Server nhận diện route hợp lệ.
- Route không tồn tại không trả fallback 200.

### HTTP status

- Trang hợp lệ trả 200.
- Trang không tồn tại trả 404.
- Trang đã gỡ vĩnh viễn trả 410 khi phù hợp.
- Trang chuyển vĩnh viễn dùng 301/308.
- Trang chuyển tạm thời dùng 302/307.
- Trang private yêu cầu xác thực.
- Lỗi backend không bị giả thành 404.
- Không có redirect loop.

### SEO

- Internal links có href.
- Metadata được cập nhật theo route.
- Canonical không bị giữ nguyên từ route trước.
- Noindex chỉ dùng đúng trang và crawler có thể đọc.
- Sitemap không chứa URL lỗi hoặc redirect.
- Googlebot render được nội dung chính.
- Soft 404 được kiểm tra trong Search Console.

## 29. Quy trình chẩn đoán soft 404 trong SPA

Có thể áp dụng quy trình sau:

1. Lấy URL bị báo soft 404 trong Search Console.
2. Gửi HTTP request trực tiếp để kiểm tra status.
3. Kiểm tra document request trong DevTools.
4. Kiểm tra API request và response body.
5. Xem rendered HTML sau khi JavaScript chạy.
6. Kiểm tra route matcher và dữ liệu resource.
7. Xác định URL có thật sự tồn tại không.
8. Nếu không tồn tại, trả 404/410 hoặc redirect đến URL thay thế tương đương.
9. Nếu route tồn tại nhưng lỗi tải dữ liệu, xử lý lỗi tạm thời và khôi phục nội dung.
10. Nếu kiến trúc client-side không thể trả status riêng, áp dụng phương án Google hướng dẫn như redirect đến endpoint 404 hoặc noindex cho trang lỗi.
11. Kiểm tra robots.txt không chặn crawler đọc chỉ thị.
12. Cập nhật sitemap và internal links.
13. Kiểm tra lại bằng URL Inspection sau khi triển khai.

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Crawler hoặc người dùng yêu cầu URL SPA"] --> B["Server xử lý document request"]
    B --> C{"Route/resource tồn tại?"}
    C -->|Có| D["Trả HTML phù hợp với status 200"]
    C -->|Không| E{"Có URL thay thế tương đương?"}
    E -->|Có| F["Redirect 301/308"]
    E -->|Không| G["Trả 404/410"]
    D --> H["JavaScript hydrate hoặc render"]
    H --> I{"API và tài nguyên tải thành công?"}
    I -->|Có| J["Render nội dung và metadata đúng route"]
    I -->|Lỗi tạm thời| K["Hiển thị lỗi retry, không giả 404"]
    I -->|Resource không tồn tại| L["Đồng bộ trạng thái not found"]
    L --> M["Dùng status 404 hoặc phương án SPA fallback phù hợp"]
    G --> N["Trang lỗi hữu ích, không có trong sitemap"]
    F --> O["Cập nhật URL đích và internal links"]
~~~

## 30. Những sai lầm thường gặp

- **Cho mọi route trả 200:** route không tồn tại có thể trở thành soft 404.
- **Chỉ kiểm tra điều hướng từ homepage:** bỏ sót lỗi deep link và refresh.
- **Cho rằng pushState tạo request mới:** History API không tự tải document.
- **Chờ popstate sau pushState:** pushState không tự phát popstate.
- **Dùng fragment cho mọi trang:** fragment không tạo document URL độc lập.
- **Chỉ dùng onclick thay anchor:** liên kết khó khám phá và giảm khả năng truy cập.
- **Để Back/Forward không đồng bộ:** URL và giao diện có thể khác nhau.
- **Không cập nhật title/canonical:** route mới vẫn mang metadata của route trước.
- **Nhầm API 404 với document 404:** hai request khác nhau.
- **Nhầm timeout với not found:** lỗi tạm thời không phải tài nguyên bị xóa.
- **Redirect mọi URL lỗi về homepage:** có thể bị xem là soft 404.
- **Dùng noindex thay cho 404 trong mọi trường hợp:** không phản ánh đúng trạng thái tài nguyên.
- **Chặn URL bằng robots.txt trước khi Google đọc noindex:** crawler không thể đọc chỉ thị.
- **Đưa URL redirect và 404 vào sitemap:** làm giảm chất lượng danh sách URL.
- **Dùng canonical để sửa trang không tồn tại:** canonical không thay status.
- **Không kiểm tra response của server:** giao diện đúng chưa đủ chứng minh HTTP đúng.
- **Không kiểm tra rendered HTML:** crawler có thể không thấy nội dung như trình duyệt.
- **Không phân biệt route rỗng với resource không tồn tại:** có thể trả status sai.
- **Không kiểm tra API và tài nguyên JavaScript:** trang có thể render thiếu hoặc trắng.
- **Không ghi nhận redirect chain:** làm điều hướng và crawl kém hiệu quả.

## 31. Mẫu báo cáo kiểm thử SPA

Một báo cáo kỹ thuật nên lưu thông tin đủ để tái hiện lỗi.

### Thông tin kiểm thử

~~~text
Test ID:
Ngày giờ:
Môi trường:
URL:
Route name:
Router/library:
Rendering mode: CSR / SSR / SSG / Hybrid
Browser:
Device:
JavaScript enabled:
User state: Anonymous / Authenticated
Expected HTTP status:
Actual document status:
API endpoints and status:
Redirect chain:
Rendered title:
Canonical:
Robots directive:
Search Console status:
Result: PASS / FAIL
~~~

### Bảng test case

| Test case | Kết quả mong đợi | Kết quả thực tế |
|---|---|---|
| Mở trang chủ | 200 và nội dung home | Ghi nhận |
| Mở deep link hợp lệ | 200 và nội dung đúng | Ghi nhận |
| Refresh deep link | Route vẫn tải đúng | Ghi nhận |
| Back/Forward | Khôi phục route | Ghi nhận |
| Route không tồn tại | 404/410 hoặc fallback SPA đúng hướng dẫn | Ghi nhận |
| URL đã chuyển | 301/308 đến trang tương đương | Ghi nhận |
| API tạm lỗi | Không giả 404 | Ghi nhận |
| Fragment anchor | Cuộn đúng vị trí | Ghi nhận |
| Hash route | State khôi phục đúng | Ghi nhận |
| Canonical | Khớp route chuẩn | Ghi nhận |
| Search Console | Không phát sinh soft 404 ngoài ý muốn | Ghi nhận |

## 32. Nguồn tham khảo chính thức

Các API trình duyệt và hướng dẫn Google có thể được cập nhật. Khi triển khai, hãy đối chiếu tài liệu hiện hành:

- Google Search Central – [Understand JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics): JavaScript rendering, meaningful HTTP status và cách tránh soft 404 trong SPA.
- Google Search Central – [Fix search-related JavaScript problems](https://developers.google.com/search/docs/crawling-indexing/javascript/fix-search-javascript): kiểm tra lỗi render, tài nguyên và soft 404.
- Google Search Central – [Troubleshoot crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors): xử lý soft 404, 404/410 và redirect.
- Google Crawling Infrastructure – [How HTTP status codes affect Google's crawlers](https://developers.google.com/crawling/docs/troubleshooting/http-status-codes): cách Google xử lý 2xx, 4xx, 5xx và redirect.
- MDN – [Working with the History API](https://developer.mozilla.org/en-US/docs/Web/API/History_API/Working_with_the_History_API): pushState, replaceState và khôi phục trạng thái điều hướng.
- MDN – [History API](https://developer.mozilla.org/en-US/docs/Web/API/History): các phương thức và sự kiện liên quan đến session history.
- MDN – [History.replaceState()](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState): thay entry hiện tại và yêu cầu URL cùng origin.

## Kết luận

Kiểm tra SEO cho SPA cần nhìn đồng thời URL, history, document response và nội dung sau khi JavaScript render. History API giúp điều hướng mượt mà nhưng không tự tải document và không thay đổi HTTP status. Fragment phù hợp cho anchor hoặc trạng thái trong cùng tài liệu, không nên dùng để tạo các trang nội dung cần index độc lập.

Mỗi route cần có URL ổn định, liên kết có href, deep link hoạt động, Back/Forward đồng bộ và metadata phù hợp. Server cần trả status có ý nghĩa: 200 cho trang hợp lệ, 404/410 cho tài nguyên không tồn tại hoặc đã gỡ, redirect cho nội dung đã chuyển và 5xx cho sự cố server. Với SPA client-side, phải có chiến lược riêng cho route not found để tránh soft 404; không biến lỗi API tạm thời thành trang không tồn tại.

Hãy kiểm tra document request và API request riêng biệt bằng DevTools hoặc HTTP client, sau đó kiểm tra rendered output bằng URL Inspection. Kết hợp test deep link, refresh, fragment, history navigation, redirect, sitemap và Search Console để bảo đảm cả người dùng lẫn crawler đều nhận được URL, nội dung và mã phản hồi nhất quán.
