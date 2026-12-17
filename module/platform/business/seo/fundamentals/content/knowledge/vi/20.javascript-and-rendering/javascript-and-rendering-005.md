# Nhận diện tài nguyên bị chặn, lỗi script và dữ liệu tải không thành công

Website dùng JavaScript thường cần tải nhiều thành phần trước khi hiển thị nội dung hoàn chỉnh: file JavaScript, CSS, hình ảnh, font, dữ liệu JSON từ API và các thư viện bên thứ ba. Nếu một tài nguyên quan trọng bị chặn, trả lỗi hoặc tải quá muộn, trình duyệt có thể không dựng được nội dung như dự kiến. Người dùng có thể nhìn thấy trang trắng, thiếu thông tin sản phẩm, nút không hoạt động hoặc danh sách không xuất hiện. Crawler cũng có thể nhận được một phiên bản trang thiếu nội dung, thiếu liên kết hoặc thiếu tín hiệu SEO.

Trong SEO kỹ thuật, cần phân biệt lỗi tải trang HTML với lỗi tải tài nguyên phụ thuộc. Trang HTML có thể trả 200 nhưng file script trả 404, API trả 403 hoặc CSS bị robots.txt chặn. Ngược lại, một số tài nguyên bị lỗi không ảnh hưởng đến nội dung chính và không nhất thiết khiến URL mất khả năng lập chỉ mục. Vì vậy, chẩn đoán phải dựa trên vai trò của tài nguyên, nội dung thực tế mà crawler nhận được và mức độ ảnh hưởng đến người dùng.

Bài học này tập trung vào cách tìm nguyên nhân khi JavaScript, CSS, API hoặc dữ liệu động không được tải như mong muốn; cách so sánh HTML ban đầu với DOM sau render; cách dùng Search Console, Chrome DevTools, crawler và log máy chủ; và cách ưu tiên sửa lỗi theo tác động. Mục tiêu là bảo đảm nội dung chính, liên kết, canonical và các tín hiệu cần thiết có thể được tải và hiển thị ổn định.

Sau bài học, người học có thể:

- Mô tả các bước trình duyệt và crawler dùng để tải HTML, tài nguyên và render trang.
- Phân biệt lỗi trang HTML với lỗi tài nguyên JavaScript, CSS, hình ảnh, font và API.
- Nhận diện tài nguyên bị chặn bởi robots.txt, WAF, xác thực, CSP hoặc lỗi mạng.
- Đọc lỗi JavaScript runtime, lỗi cú pháp, lỗi dependency và lỗi hydration.
- Chẩn đoán API trả lỗi, dữ liệu JSON sai cấu trúc, CORS và yêu cầu xác thực.
- So sánh HTML nguồn, DOM đã render và nội dung mà crawler có thể nhìn thấy.
- Dùng URL Inspection, Chrome DevTools, crawler và log để thu thập bằng chứng.
- Đánh giá ảnh hưởng của lazy loading, infinite scroll và nội dung phụ thuộc tương tác.
- Ưu tiên sửa lỗi theo mức độ ảnh hưởng đến nội dung, liên kết và nhóm URL.
- Xây quy trình kiểm tra sau triển khai và theo dõi lỗi tái diễn.

## 1. Hiểu quá trình tải tài nguyên và render trang

Một trang web hiện đại thường được tạo từ nhiều lớp. Máy chủ trả HTML ban đầu; trình duyệt phân tích HTML, tải CSS và JavaScript, thực thi script, gửi request đến API, cập nhật DOM và hiển thị giao diện. Một số nội dung có sẵn ngay trong HTML; một số chỉ xuất hiện sau khi JavaScript chạy thành công.

### Các thành phần trong một trang

| Thành phần | Ví dụ | Vai trò thường gặp |
|---|---|---|
| HTML document | `/san-pham/may-loc-a/` | Cung cấp cấu trúc, nội dung ban đầu, title, canonical, robots và liên kết. |
| JavaScript bundle | `/assets/app.8f3a.js` | Điều khiển ứng dụng, tương tác, cập nhật DOM và gọi API. |
| CSS stylesheet | `/assets/site.css` | Định dạng, bố cục, trạng thái hiển thị và responsive. |
| Image | `/media/may-loc-a.webp` | Hình ảnh sản phẩm, minh họa và nội dung trực quan. |
| Font | `/assets/fonts/site.woff2` | Kiểu chữ; thường ít ảnh hưởng đến nội dung văn bản nhưng có thể ảnh hưởng bố cục. |
| API response | `/api/products/123` | Cung cấp dữ liệu sản phẩm, giá, tồn kho, đánh giá hoặc danh sách. |
| Third-party script | Widget chat, analytics, consent manager | Chức năng phụ thuộc nhà cung cấp ngoài website. |

Không phải mọi tài nguyên đều quan trọng như nhau. Nếu font lỗi nhưng nội dung văn bản vẫn hiển thị, tác động SEO thường thấp. Nếu bundle JavaScript chính không tải và toàn bộ nội dung chỉ được tạo bằng script, tác động có thể rất lớn.

### HTML ban đầu và DOM sau render

HTML ban đầu (source response) là nội dung máy chủ trả về trước khi JavaScript phía trình duyệt thực thi đầy đủ. DOM sau render là cây tài liệu hiện tại sau khi trình duyệt phân tích HTML, thực thi script và cập nhật nội dung.

Ví dụ HTML ban đầu chỉ có vùng chứa:

```html
<main id="product-root">
  <div class="loading">Đang tải sản phẩm...</div>
</main>
<script src="/assets/product-page.js" defer></script>
```

Sau khi JavaScript và API chạy thành công, DOM có thể chứa nội dung:

```html
<main id="product-root">
  <h1>Máy lọc nước A</h1>
  <p>Hệ thống lọc 5 cấp cho gia đình.</p>
  <a href="/huong-dan/bao-duong-may-loc-a/">Hướng dẫn bảo dưỡng</a>
</main>
```

Nếu script hoặc API lỗi, DOM có thể vẫn chỉ chứa trạng thái tải. Khi đó, người dùng và crawler có thể không nhận được nội dung chính.

### Crawler xử lý JavaScript như thế nào?

Google có thể crawl HTML, sau đó đưa những trang cần render qua hệ thống rendering dựa trên Chromium để xử lý JavaScript và trích xuất nội dung. Quá trình này có thể diễn ra sau một khoảng thời gian và không nên giả định mọi script hoặc tương tác giống hệt một người dùng thật đều được thực hiện.

Vì vậy:

- Nội dung quan trọng nên có trong HTML ban đầu khi kiến trúc cho phép.
- Nếu nội dung cần JavaScript, script và API phải có thể tải, thực thi và trả dữ liệu ổn định.
- Liên kết điều hướng cần có URL trong `href`, không chỉ phụ thuộc vào thao tác click.
- Không yêu cầu người dùng đăng nhập, cuộn vô hạn hoặc thực hiện tương tác phức tạp mới thấy nội dung cần index.
- Kiểm tra kết quả render thực tế bằng công cụ phù hợp thay vì suy luận từ giao diện trên máy phát triển.

### Tài nguyên bị lỗi không luôn đồng nghĩa trang không index

Một ảnh phụ bị lỗi có thể chỉ làm thiếu hình ảnh. Một file JavaScript dùng cho menu phụ có thể không tải nhưng nội dung chính vẫn tồn tại trong HTML. Ngược lại, một script dùng để dựng toàn bộ trang sản phẩm bị lỗi có thể khiến crawler không thấy title nội dung, giá hoặc liên kết.

Đánh giá lỗi theo ba câu hỏi:

1. Tài nguyên nào không tải hoặc không thực thi?
2. Tài nguyên đó tạo ra hoặc điều khiển phần nội dung nào?
3. Nội dung và liên kết quan trọng còn xuất hiện trong HTML/DOM mà crawler nhận được không?

## 2. Nhận diện các nhóm lỗi tải tài nguyên

Lỗi có thể xuất hiện ở nhiều tầng: DNS, TLS, mạng, CDN, máy chủ, quyền truy cập, chính sách bảo mật trình duyệt, file tĩnh, JavaScript hoặc API. Cần ghi lại chính xác request bị lỗi và mã phản hồi.

### Lỗi HTTP phổ biến

| Mã/trạng thái | Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|---|
| 200 nhưng nội dung sai | Request thành công nhưng trả trang lỗi, HTML rỗng hoặc JSON không đúng | Soft 404, fallback sai, cache, route hoặc API gateway. |
| 301/302/307/308 | Tài nguyên chuyển hướng | URL bundle cũ, CDN rewrite, host hoặc giao thức không thống nhất. |
| 403 | Bị từ chối truy cập | WAF, quyền truy cập, hotlink protection, policy hoặc bot management. |
| 404 | Không tìm thấy file/endpoint | Sai đường dẫn, deploy thiếu asset, cache HTML cũ tham chiếu bundle đã xóa. |
| 410 | Tài nguyên đã bị gỡ | File hoặc endpoint không còn được cung cấp. |
| 429 | Bị giới hạn request | Rate limit, API quota hoặc chống bot. |
| 5xx | Lỗi máy chủ | Ứng dụng, database, CDN, upstream hoặc tài nguyên quá tải. |
| Canceled/blocked | Request bị hủy hoặc chặn ở trình duyệt | Điều hướng, extension, CSP, mixed content hoặc policy mạng. |
| Failed/timeout | Không nhận được phản hồi đúng hạn | DNS, TLS, mạng, máy chủ chậm hoặc kết nối bị đóng. |

Không kết luận chỉ từ mã HTTP. Một request 200 vẫn có thể trả sai loại nội dung, ví dụ JavaScript bundle lại nhận HTML trang đăng nhập. Cần kiểm tra `Content-Type`, response body và initiator.

### Tài nguyên bị chặn bởi robots.txt

Robots.txt điều khiển crawler có được phép yêu cầu URL tài nguyên hay không. Nếu file JavaScript hoặc CSS cần thiết để render trang bị chặn, crawler có thể không dựng được nội dung hoặc bố cục như người dùng thấy.

Ví dụ rule có thể vô tình chặn tài nguyên:

```text
User-agent: *
Disallow: /assets/
Disallow: /api/
```

Nếu JavaScript nằm trong `/assets/` hoặc dữ liệu trang lấy từ `/api/`, rule này có thể gây ảnh hưởng. Cần xem xét từng đường dẫn, không chặn toàn bộ thư mục chỉ vì đó là tài nguyên kỹ thuật.

Robots.txt không phải cơ chế bảo mật và không ngăn người dùng truy cập. Nó cũng không thay thế `noindex`. Nếu crawler bị chặn khỏi trang, crawler không thể đọc `noindex` trong HTML của trang đó.

### Bị chặn bởi WAF, CDN hoặc bot management

WAF có thể trả 403, 429, challenge page hoặc trang xác minh cho request mà hệ thống nhận diện nhầm là bot. CDN có thể áp dụng rule theo IP, quốc gia, user-agent, tần suất hoặc header.

Kiểm tra:

- Log firewall/CDN tại thời điểm request.
- Rule bot protection và rate limit.
- Mã phản hồi và body thực tế.
- Sự khác biệt giữa request từ trình duyệt thường và crawler đã xác minh.
- Các rule mới được triển khai gần thời điểm lỗi bắt đầu.

Không whitelist mọi request chỉ dựa vào chuỗi user-agent. Khi cần cho phép crawler của công cụ tìm kiếm, xác minh danh tính crawler bằng quy trình chính thức và giới hạn quyền truy cập đúng mức.

### Bị chặn bởi xác thực hoặc session

Một số API chỉ hoạt động khi có cookie, token hoặc session do người dùng đăng nhập. Nếu nội dung công khai phụ thuộc vào token chỉ được tạo sau thao tác người dùng, crawler có thể nhận 401/403 hoặc dữ liệu rỗng.

Nội dung cần index nên có thể được tải mà không cần phiên đăng nhập cá nhân. Với dữ liệu riêng tư, cần giữ bảo vệ truy cập và không tìm cách mở công khai chỉ để phục vụ SEO.

### DNS, TLS và mixed content

- DNS không phân giải được host tài nguyên sẽ khiến request thất bại trước khi đến máy chủ.
- Chứng chỉ TLS hết hạn, sai hostname hoặc chain không hợp lệ có thể khiến kết nối HTTPS thất bại.
- Trang HTTPS tải script hoặc API qua HTTP có thể bị trình duyệt chặn như mixed content.
- Tài nguyên trên host phụ có thể gặp lỗi DNS/TLS riêng dù trang chính vẫn tải.

Kiểm tra hostname, chứng chỉ, redirect và giao thức của từng request lỗi, không chỉ URL HTML chính.

## 3. Chẩn đoán lỗi JavaScript

JavaScript có thể tải thành công nhưng không thực thi đúng. Vì vậy, chỉ thấy status 200 ở file bundle chưa đủ để kết luận trang đã render thành công.

### Lỗi tải file script

Các nguyên nhân phổ biến:

- Đường dẫn asset sai sau khi đổi base path.
- HTML cache cũ tham chiếu tên bundle đã bị xóa.
- CDN chưa đồng bộ phiên bản mới.
- File bị trả 404/403/5xx.
- Response có MIME type sai hoặc bị trả về trang HTML thay vì JavaScript.
- CSP không cho phép tải script từ host đó.
- Script bị chặn bởi extension hoặc policy của môi trường thử nghiệm.

Trong DevTools Network, kiểm tra URL, status, type, initiator, response headers và response body. Với lỗi MIME, kiểm tra `Content-Type` và cấu hình máy chủ phục vụ JavaScript.

### Lỗi cú pháp và runtime

Lỗi cú pháp khiến trình duyệt không thể phân tích một đoạn script; lỗi runtime xảy ra khi mã đã tải nhưng thực thi gặp exception. Console thường hiển thị thông báo và stack trace.

Ví dụ lỗi runtime:

```javascript
const product = undefined;
document.querySelector("h1").textContent = product.name;
```

Nếu API trả dữ liệu rỗng hoặc khác schema, code có thể truy cập thuộc tính không tồn tại và dừng quá trình render. Cần xử lý trạng thái dữ liệu thiếu và kiểm tra kiểu dữ liệu trước khi dùng.

### Dependency và thứ tự thực thi

Một script có thể phụ thuộc thư viện hoặc module khác. Nếu dependency không tải, phiên bản không tương thích hoặc thứ tự thực thi sai, ứng dụng có thể dừng trước khi render nội dung.

Kiểm tra:

- Import path và module resolution.
- Bundle có chứa đúng dependency không.
- Thứ tự script và thuộc tính `async`/`defer`.
- Phiên bản thư viện sau deploy.
- Lỗi tải chunk động (dynamic import/chunk split).
- Cache trình duyệt/CDN có trộn file của hai lần build khác nhau không.

### Hydration mismatch

Với ứng dụng server-side rendering, máy chủ gửi HTML ban đầu rồi JavaScript hydrate để gắn hành vi. Nếu dữ liệu hoặc markup phía server khác với phía client, framework có thể cảnh báo hydration mismatch hoặc thay thế một phần DOM.

Nguyên nhân có thể gồm:

- Nội dung phụ thuộc thời gian hiện tại hoặc random value.
- Múi giờ, locale hoặc dữ liệu cá nhân hóa khác nhau.
- API trả dữ liệu thay đổi giữa server và client.
- HTML không hợp lệ khiến trình duyệt tự sửa DOM.
- Component chỉ render ở một môi trường.

Kiểm tra console, HTML response, DOM sau hydrate và dữ liệu API. Nội dung quan trọng không nên biến mất hoặc thay đổi thất thường giữa hai lần render.

### Script bên thứ ba

Widget chat, quảng cáo, consent manager hoặc analytics có thể tải từ domain khác. Nếu script bên thứ ba lỗi, xác định liệu nó có nằm trên đường render nội dung chính hay chỉ là chức năng phụ.

Không để một widget không thiết yếu chặn việc render title, nội dung hoặc liên kết chính. Dùng tải bất đồng bộ và xử lý lỗi phù hợp; không biến toàn bộ trang thành trạng thái loading vô hạn khi nhà cung cấp ngoài không phản hồi.

## 4. Chẩn đoán API và dữ liệu tải không thành công

Trang có thể có HTML và JavaScript hợp lệ nhưng nội dung vẫn thiếu vì API không trả dữ liệu hoặc response không được ứng dụng xử lý đúng.

### Phân loại lỗi API

| Lỗi | Biểu hiện | Cách kiểm tra |
|---|---|---|
| 401 Unauthorized | Request thiếu hoặc hết hạn xác thực | Kiểm tra cookie/token, xác định dữ liệu có thực sự cần đăng nhập không. |
| 403 Forbidden | Có xác thực nhưng không đủ quyền hoặc bị policy chặn | Kiểm tra quyền, WAF, CORS và rule máy chủ. |
| 404 Not Found | Endpoint hoặc bản ghi không tồn tại | Kiểm tra route, ID và trạng thái bản ghi. |
| 429 Too Many Requests | API rate limit | Kiểm tra quota, retry/backoff và số request trùng. |
| 5xx | API hoặc upstream lỗi | Kiểm tra ứng dụng, database, dịch vụ phụ thuộc và log. |
| 200 với JSON sai | Ứng dụng không đọc được dữ liệu | Kiểm tra schema, kiểu trường, encoding và response body. |
| 200 với HTML | API trả trang đăng nhập hoặc trang lỗi | Kiểm tra redirect, session, proxy và Content-Type. |
| Timeout | Dữ liệu đến quá muộn | Kiểm tra query, network, cache và thời gian chờ. |

### Kiểm tra response body và schema

Không chỉ kiểm tra status. Ví dụ ứng dụng kỳ vọng:

```json
{
  "id": 123,
  "name": "Máy lọc nước A",
  "price": 5900000,
  "available": true
}
```

Nhưng API thực tế trả:

```json
{
  "data": {
    "product_id": 123,
    "title": "Máy lọc nước A"
  }
}
```

Nếu frontend vẫn đọc `response.name` và `response.price`, giao diện có thể lỗi dù API trả 200. Kiểm tra schema version, mapping dữ liệu và fallback khi trường không có.

### CORS

Cross-Origin Resource Sharing (CORS) là cơ chế trình duyệt kiểm soát việc JavaScript từ một origin đọc response của origin khác. API có thể trả dữ liệu ở tầng mạng nhưng trình duyệt vẫn chặn JavaScript truy cập response nếu header CORS không phù hợp.

Kiểm tra:

- Origin của trang và API.
- `Access-Control-Allow-Origin`.
- Credentials có được phép và cấu hình đúng không.
- Preflight `OPTIONS` có thành công không.
- Header tùy chỉnh có được cho phép không.
- Redirect giữa các origin có làm thay đổi hành vi không.

Không dùng `Access-Control-Allow-Origin: *` cùng credentials. Cấu hình CORS cần cho phép đúng origin và phương thức cần thiết. CORS không phải cơ chế xác thực; API vẫn cần kiểm tra quyền ở máy chủ.

### Content Security Policy (CSP)

CSP giới hạn nguồn script, style, image, connect và các loại tài nguyên mà trình duyệt được phép tải. Nếu API hoặc bundle nằm ngoài danh sách cho phép, console có thể báo vi phạm CSP.

Kiểm tra các directive như `script-src`, `style-src`, `img-src`, `font-src` và `connect-src`. Cập nhật policy theo nguồn thực sự cần thiết, tránh dùng wildcard rộng chỉ để xóa cảnh báo. Nếu CSP được gửi qua HTTP header và meta tag, kiểm tra cả hai nguồn để phát hiện policy chồng lấn.

### Dữ liệu tải chậm hoặc không ổn định

Một API có thể trả dữ liệu sau nhiều giây, vượt timeout hoặc chỉ lỗi vào giờ cao điểm. Kiểm tra:

- Thời gian phản hồi p50/p95/p99.
- Tỷ lệ timeout và lỗi theo endpoint.
- Cache hit/miss và thời gian xử lý database.
- Số lần retry và request lặp.
- Tính sẵn sàng của dịch vụ phụ thuộc.
- Cơ chế fallback khi API không phản hồi.

Nếu nội dung chính chỉ xuất hiện sau một request chậm, người dùng và crawler có thể nhận trang chưa hoàn chỉnh. Với nội dung quan trọng, cân nhắc server-side rendering, cache hoặc cung cấp HTML ban đầu có đủ thông tin cần thiết.

## 5. Nhận diện lỗi CSS, hình ảnh và font

CSS và hình ảnh không phải lúc nào cũng quyết định việc lập chỉ mục, nhưng chúng có thể ảnh hưởng cách nội dung được hiển thị, khả năng đọc và khả năng crawler hiểu cấu trúc trang.

### CSS bị chặn hoặc tải lỗi

CSS lỗi có thể khiến:

- Nội dung bị ẩn bởi style mặc định hoặc class trạng thái.
- Layout chồng lấn khiến phần nội dung quan trọng khó nhìn thấy.
- Menu, tab hoặc accordion ở trạng thái không mong muốn.
- Font và kích thước chữ không nhất quán.
- Nội dung có thể có trong DOM nhưng không hiển thị cho người dùng.

Kiểm tra request CSS, status, response body, CSP và robots.txt. Nếu CSS cần thiết để hiểu layout hoặc trạng thái hiển thị, không nên chặn crawler truy cập nó.

### Hình ảnh bị lỗi

Kiểm tra:

- URL ảnh có trả 200 không.
- `Content-Type` đúng loại ảnh không.
- CDN có chặn hotlink hoặc crawler không.
- URL ảnh có token hết hạn hoặc yêu cầu cookie không.
- `srcset`, `sizes` và `loading` có tạo URL đúng không.
- Ảnh có xuất hiện trong DOM/rendered HTML không.
- Alt text có mô tả nội dung khi ảnh mang thông tin không.

Ảnh trang trí lỗi có thể ít ảnh hưởng đến nội dung chính. Ảnh sản phẩm, sơ đồ hoặc biểu đồ chứa thông tin quan trọng cần được ưu tiên cao hơn.

### Font bị lỗi

Font lỗi thường không làm mất văn bản trong DOM nhưng có thể làm thay đổi bố cục hoặc gây chậm hiển thị. Kiểm tra CORS của font, MIME type, đường dẫn và cache. Đừng coi mọi lỗi font là lỗi index; đánh giá tác động thực tế đến nội dung và khả năng đọc.

### Nội dung bị ẩn bằng CSS

Một số giao diện ẩn nội dung cho đến khi người dùng mở tab hoặc accordion. Kiểm tra DOM sau render, trạng thái CSS và khả năng truy cập. Nếu nội dung quan trọng chỉ xuất hiện sau thao tác, cân nhắc cải thiện cách cung cấp nội dung và điều hướng để người dùng/crawler có thể tiếp cận.

Không nên che giấu nội dung với crawler rồi hiển thị nội dung khác cho người dùng. Nội dung cần có cùng mục đích và nhất quán giữa các môi trường.

## 6. Lazy loading, infinite scroll và nội dung phụ thuộc tương tác

Lazy loading giúp tải tài nguyên khi cần, nhưng triển khai không đúng có thể khiến nội dung quan trọng không được tải trong quá trình render hoặc khi người dùng không thực hiện thao tác cuộn.

### Lazy loading hình ảnh

Với ảnh dưới màn hình đầu tiên, lazy loading có thể giảm tải ban đầu. Tuy nhiên, ảnh quan trọng ngay trong viewport đầu tiên không nên bị trì hoãn không cần thiết. Dùng thuộc tính và cơ chế tải phù hợp, bảo đảm URL ảnh có thể được phát hiện.

Ví dụ:

```html
<img
  src="/media/may-loc-a.webp"
  alt="Máy lọc nước A"
  loading="lazy"
  width="800"
  height="600">
```

Với ảnh quan trọng ở phần đầu trang, cân nhắc tải sớm thay vì lazy loading. Cần kiểm tra cách framework gán `src`, `srcset` và placeholder; nếu URL ảnh chỉ được thêm sau thao tác cuộn, crawler có thể không phát hiện ảnh.

### Lazy loading nội dung

Nếu nội dung chính được tải khi phần tử xuất hiện trong viewport, hãy kiểm tra cơ chế trigger. Không nên yêu cầu người dùng cuộn nhiều lần, click tab hoặc tương tác mới tải nội dung cần index.

Với nội dung dài, có thể render phần nội dung chính trong HTML và dùng tải thêm cho phần phụ. Nếu nội dung cần được phân trang, cung cấp URL riêng có thể truy cập.

### Infinite scroll

Crawler không nên được giả định sẽ cuộn vô hạn như người dùng. Nếu website dùng infinite scroll cho danh sách sản phẩm hoặc bài viết, cần cung cấp URL phân trang và liên kết HTML đến các trang tiếp theo.

Ví dụ:

```html
<a href="/danh-muc/may-loc-nuoc/?page=2">Trang tiếp theo</a>
```

URL phân trang cần trả nội dung tương ứng, có thể tải trực tiếp và không phụ thuộc vào trạng thái JavaScript trong phiên trước. Không canonical tất cả trang phân trang về trang đầu nếu mỗi trang chứa tập mục khác nhau.

### Nội dung sau click hoặc tab

Nếu tab chỉ thay đổi cách trình bày cùng nội dung, có thể giữ nội dung trong DOM và điều khiển hiển thị. Nếu mỗi tab là một nhóm nội dung độc lập cần được tìm kiếm, cân nhắc URL riêng và liên kết có thể truy cập. Không dựa vào nút click không có `href` để crawler khám phá các trang quan trọng.

## 7. Phân biệt robots.txt, CSP, CORS và quyền truy cập

Các cơ chế này có thể cùng làm tài nguyên không tải được nhưng hoạt động ở các tầng khác nhau.

| Cơ chế | Kiểm soát điều gì? | Dấu hiệu thường gặp | Hướng kiểm tra |
|---|---|---|---|
| robots.txt | Crawler có được yêu cầu URL hay không | URL tài nguyên bị disallow trong robots.txt | Kiểm tra rule theo user-agent và đường dẫn chính xác. |
| CSP | Trình duyệt được phép tải/thực thi tài nguyên từ nguồn nào | Console báo CSP violation | Kiểm tra directive và nguồn request. |
| CORS | JavaScript có được đọc response cross-origin không | Console báo CORS; request có thể xuất hiện trong Network | Kiểm tra origin và response headers. |
| Authentication/Authorization | Ai được phép truy cập tài nguyên | 401/403 hoặc redirect login | Kiểm tra cookie, token, quyền và policy. |
| WAF/Rate limit | Request nào được phép qua lớp bảo vệ | 403/429/challenge | Kiểm tra firewall/CDN logs và rule. |
| DNS/TLS | Host có phân giải và kết nối an toàn được không | DNS error, certificate error, connection failure | Kiểm tra DNS record, chứng chỉ và chain. |

Không dùng từ “bị robots chặn” cho mọi request bị trình duyệt từ chối. Đọc thông báo cụ thể và xác định tầng gây lỗi để chọn cách sửa đúng.

### Ví dụ phân biệt

- Nếu crawler không được phép yêu cầu `/assets/app.js` theo robots.txt, đây là vấn đề crawl permission.
- Nếu trình duyệt tải file nhưng không thực thi vì CSP, đây là policy của trình duyệt.
- Nếu request API cross-origin được gửi nhưng JavaScript không đọc được response, kiểm tra CORS.
- Nếu API trả 401, kiểm tra xác thực và quyền truy cập.
- Nếu CDN trả 403 riêng cho crawler, kiểm tra WAF/bot management và xác minh crawler.

## 8. Quy trình chẩn đoán bằng Chrome DevTools

Chrome DevTools giúp quan sát những gì trình duyệt thực sự yêu cầu và nhận được. Nên kiểm tra trong cửa sổ ẩn danh hoặc profile sạch để giảm ảnh hưởng của extension, cache và trạng thái đăng nhập.

### Bước 1: Mở Network trước khi tải trang

Mở DevTools, chọn Network, bật Preserve log nếu cần theo dõi redirect/điều hướng, sau đó tải lại trang. Có thể bật Disable cache trong lúc DevTools mở để kiểm tra phản hồi mới.

Ghi nhận:

- Request URL.
- Status code.
- Resource type (Doc, Script, Stylesheet, Img, Font, Fetch/XHR).
- Initiator.
- Response headers và body.
- Timing và waterfall.
- Redirect chain.

Lọc theo `JS`, `CSS`, `Img`, `Font` hoặc `Fetch/XHR` để thu hẹp nhóm lỗi. Sắp xếp theo status hoặc thời gian để tìm request thất bại và request chậm.

### Bước 2: Đọc Console

Console thường ghi:

- Uncaught exception.
- SyntaxError hoặc TypeError.
- Failed to load resource.
- CORS policy error.
- CSP violation.
- Mixed content warning.
- Hydration warning.
- Promise rejection không được xử lý.

Mở stack trace để tìm file và dòng gây lỗi. Một cảnh báo không nhất thiết ảnh hưởng nội dung chính; cần xác định nó có làm dừng quá trình render hoặc gọi API hay không.

### Bước 3: Kiểm tra response body

Mở request lỗi và xem tab Response/Preview. Xác định server trả:

- JavaScript bundle đúng.
- CSS đúng.
- JSON hợp lệ.
- HTML trang đăng nhập.
- Trang WAF/challenge.
- Trang lỗi ứng dụng.
- Response rỗng hoặc bị cắt.

Đặc biệt chú ý trường hợp status 200 nhưng response là HTML fallback. Đây là lỗi phổ biến khi route API hoặc asset bị cấu hình sai.

### Bước 4: Kiểm tra DOM sau render

Trong Elements, tìm title, heading, nội dung chính, canonical và liên kết. So sánh với View Source để xác định phần nào được thêm bởi JavaScript.

Nếu nội dung có trong DOM nhưng không hiển thị, kiểm tra computed styles, `display`, `visibility`, `opacity`, kích thước và trạng thái component. Nếu nội dung không có trong DOM, kiểm tra script, API và điều kiện render.

### Bước 5: Kiểm tra các trạng thái mạng khác nhau

Thử tải lại trong điều kiện:

- Cache sạch và cache ấm.
- Mạng bình thường và throttling.
- Đăng nhập và đăng xuất (nếu trang công khai).
- Thiết bị di động và desktop.
- Môi trường production và staging.

Không dùng staging có xác thực làm bằng chứng duy nhất cho khả năng truy cập của crawler trên production.

### Bước 6: Lưu bằng chứng

Xuất HAR khi cần chia sẻ chuỗi request, lưu console errors, request URL, status và thời điểm xảy ra. HAR có thể chứa cookie, token hoặc dữ liệu nhạy cảm; cần loại bỏ thông tin xác thực trước khi chia sẻ ra ngoài nhóm có quyền.

## 9. Kiểm tra bằng Google Search Console và công cụ crawl

DevTools cho biết trình duyệt người dùng nhận gì. Cần kiểm tra thêm góc nhìn của Google và crawler nội bộ để xác định vấn đề có ảnh hưởng đến tìm kiếm hay không.

### URL Inspection

Trong Search Console, dùng URL Inspection cho URL quan trọng:

- Xem trạng thái URL trong chỉ mục.
- Kiểm tra canonical do website khai báo và canonical Google chọn nếu có.
- Chạy live test để xem URL hiện tại có thể truy cập không.
- Xem screenshot hoặc rendered HTML khi công cụ cung cấp.
- Kiểm tra nội dung, liên kết và tài nguyên có xuất hiện trong kết quả render không.

Live test chỉ phản ánh lần kiểm tra hiện tại; nó không chứng minh URL đã được lập chỉ mục. Dữ liệu trong chỉ mục có thể cũ hơn thay đổi mới nhất.

### So sánh rendered HTML với HTML nguồn

Tập trung vào các thành phần:

- Title và meta robots.
- Canonical.
- H1 và nội dung chính.
- Giá, tên sản phẩm hoặc dữ liệu quan trọng.
- Liên kết nội bộ đến trang khác.
- Hình ảnh và alt text khi có ý nghĩa.
- Structured data nếu trang sử dụng.

Nếu nội dung chính chỉ xuất hiện trong trình duyệt thường nhưng thiếu trong rendered HTML của công cụ kiểm tra, cần tìm khác biệt về request, user-agent, cookie, JavaScript hoặc API.

### Kiểm tra robots.txt và tài nguyên

Xem robots.txt của host chứa trang và host chứa tài nguyên. Trang HTML có thể được phép crawl nhưng script/API nằm trên subdomain khác lại bị chặn hoặc bị bảo vệ. Kiểm tra từng URL tài nguyên cụ thể và rule áp dụng cho user-agent liên quan.

### Crawl bằng công cụ SEO

Cấu hình crawler ở chế độ JavaScript rendering khi cần. So sánh:

- HTML crawl thường và HTML đã render.
- Số lượng URL khám phá được.
- Title, H1 và nội dung chính.
- Canonical và meta robots.
- Internal links trong DOM.
- Resource status và lỗi console nếu công cụ hỗ trợ.

Crawler bên thứ ba không tái hiện hoàn toàn hệ thống Google. Dùng nó để tìm vấn đề cấu trúc, sau đó xác minh bằng Search Console và log.

### Kiểm tra log máy chủ

Log có thể xác nhận request đến HTML, script, CSS hoặc API. Phân tích:

- Thời điểm và URL.
- User-agent đã xác minh.
- HTTP status.
- Response time.
- Host/CDN/backend phục vụ request.
- Các request lặp hoặc lỗi theo template.

Log không cho biết trực tiếp JavaScript có thực thi thành công trong rendering engine hay không. Kết hợp log với rendered HTML, Console và Network để tìm nguyên nhân.

## 10. Phân tích khác biệt giữa người dùng và crawler

Một trang có thể hoạt động trên máy của lập trình viên nhưng lỗi với crawler do cache, xác thực, WAF, user-agent, thiết bị hoặc vùng mạng.

### Khác biệt theo user-agent

Kiểm tra server-side rendering, redirect và asset path có thay đổi theo user-agent không. Tránh cấu hình chỉ cung cấp nội dung đầy đủ cho trình duyệt người dùng còn crawler nhận trang rỗng hoặc một phiên bản khác. Nội dung cần nhất quán về mục đích và thông tin.

Không giả lập Googlebot bằng cách chỉ đổi chuỗi user-agent rồi coi kết quả là bằng chứng chính thức. Google có thể dùng hạ tầng, IP, rendering và quy trình riêng. Khi xác minh request thực tế, xác thực crawler bằng DNS/IP theo hướng dẫn chính thức.

### Khác biệt theo cookie và session

Nếu trang chỉ tải dữ liệu sau khi có cookie consent, session hoặc token, hãy kiểm tra nội dung công khai có bị phụ thuộc sai vào trạng thái người dùng không. Consent manager có thể chặn script phân tích nhưng không nên vô tình chặn nội dung chính.

### Khác biệt theo quốc gia hoặc CDN edge

CDN có thể phục vụ các phiên bản khác nhau theo vùng. Kiểm tra lỗi DNS, cache, WAF và asset deployment trên các edge. Nếu website đa thị trường, kiểm tra đúng host, ngôn ngữ và route của từng phiên bản.

### Khác biệt do cache và deploy không đồng bộ

Một tình huống phổ biến:

1. HTML mới tham chiếu `app-new.js`.
2. CDN hoặc object storage chưa có file mới ở một số edge.
3. Request script trả 404.
4. Ứng dụng không hydrate và nội dung động không xuất hiện.

Hoặc HTML cũ vẫn được cache nhưng bundle cũ đã bị xóa. Cần quản lý versioned assets, cache invalidation và thứ tự phát hành để HTML luôn tham chiếu tài nguyên tồn tại.

## 11. Xây dựng thứ tự ưu tiên xử lý lỗi

Không phải lỗi nào cũng có mức độ ảnh hưởng như nhau. Ưu tiên dựa trên nội dung bị ảnh hưởng, số URL, khả năng crawler gặp lỗi và giá trị của trang.

### Mức ưu tiên gợi ý

| Mức | Dấu hiệu | Hành động |
|---|---|---|
| P0 – Khẩn cấp | Bundle chính hoặc API nội dung cốt lõi lỗi trên diện rộng; trang sản phẩm/trang chủ bị trắng; WAF chặn crawler quan trọng. | Khôi phục khả năng phục vụ, rollback nếu cần và xác minh ngay. |
| P1 – Cao | Một template quan trọng thiếu H1/nội dung/giá/liên kết; CSS/JS chặn render nhiều URL; API lỗi lặp. | Sửa nguyên nhân gốc, kiểm thử mẫu URL và theo dõi cả nhóm. |
| P2 – Trung bình | Ảnh nội dung quan trọng, widget hoặc tài nguyên phụ lỗi ở một nhóm trang. | Sửa theo template và đánh giá ảnh hưởng người dùng/tìm kiếm. |
| P3 – Thấp | Font hoặc thành phần trang trí lỗi nhưng nội dung chính và điều hướng vẫn hoạt động. | Đưa vào backlog bảo trì và theo dõi. |

### Các yếu tố đánh giá

- **Mức quan trọng của nội dung:** tài nguyên có tạo ra H1, mô tả, giá, tồn kho hoặc liên kết chính không?
- **Phạm vi ảnh hưởng:** một URL, một template hay toàn bộ website?
- **Tần suất:** lỗi luôn xảy ra hay chỉ theo thời điểm, edge hoặc thiết bị?
- **Ảnh hưởng crawler:** Google có thể tải và render phần nội dung chính không?
- **Ảnh hưởng người dùng:** trang có thể hoàn thành nhiệm vụ không?
- **Giá trị kinh doanh:** trang có traffic, chuyển đổi hoặc vai trò hỗ trợ quan trọng không?
- **Khả năng khôi phục:** có thể rollback, dùng SSR fallback hoặc phục vụ dữ liệu cache không?

### Sửa theo nguyên nhân gốc

Nếu hàng nghìn URL cùng lỗi vì một bundle hoặc endpoint, sửa ở pipeline build, CDN hoặc API. Không tạo ticket riêng cho từng URL nếu cùng một nguyên nhân. Sau khi sửa, kiểm tra một tập URL đại diện theo template và mở rộng kiểm tra khi kết quả ổn định.

## 12. Thiết kế phương án dự phòng cho nội dung quan trọng

Website không nên phụ thuộc vào một chuỗi JavaScript phức tạp mà không có phương án khi script hoặc API lỗi.

### Server-side rendering (SSR)

SSR tạo HTML trên máy chủ trước khi gửi đến trình duyệt. Với nội dung quan trọng như tên sản phẩm, mô tả, giá cơ bản và liên kết chính, SSR có thể giúp nội dung có sẵn trong HTML ban đầu. JavaScript phía client tiếp tục hydrate để cung cấp tương tác.

SSR không tự động giải quyết mọi vấn đề. Nếu server-side API cũng lỗi hoặc HTML được tạo rỗng, crawler vẫn nhận nội dung thiếu. Cần kiểm tra response thực tế.

### Static rendering và pre-rendering

Với nội dung ít thay đổi, static generation có thể tạo HTML sẵn khi build hoặc cập nhật. Cách này giảm phụ thuộc vào API runtime khi crawler truy cập. Cần có cơ chế cập nhật cache/rebuild khi nội dung thay đổi.

### Progressive enhancement

Đưa nội dung và liên kết cơ bản vào HTML, sau đó dùng JavaScript để nâng cao trải nghiệm. Nếu script lỗi, người dùng vẫn có thể đọc thông tin chính và truy cập trang liên quan.

### Fallback khi API lỗi

Với dữ liệu có thể cache, có thể hiển thị bản cập nhật gần nhất và trạng thái dữ liệu rõ ràng. Không hiển thị giá/tồn kho sai như dữ liệu hiện hành nếu không thể xác minh. Với dữ liệu bắt buộc phải chính xác, hiển thị trạng thái lỗi có ý nghĩa và cho phép thử lại.

### Không dùng nội dung giả làm fallback

Không tạo nội dung khác cho crawler chỉ để lấp vùng trống. Fallback phải phản ánh dữ liệu hợp lệ và có ý nghĩa với người dùng. Nếu API không có bản ghi, hãy thể hiện trạng thái không có dữ liệu hoặc trả trạng thái tài nguyên phù hợp.

## 13. Ví dụ thực hành: trang sản phẩm thiếu nội dung do API lỗi

### Bối cảnh giả định

Một website thương mại điện tử render trang sản phẩm bằng JavaScript. HTML ban đầu chỉ chứa khung ứng dụng và một bundle. Sau khi bundle chạy, ứng dụng gọi API lấy dữ liệu sản phẩm.

Nhóm SEO kiểm tra một URL sản phẩm và ghi nhận:

| Thành phần | Kết quả |
|---|---|
| HTML document | 200, có title cơ bản nhưng chỉ có vùng `#app` và trạng thái loading. |
| `product-page.js` | 200, thực thi nhưng phát sinh lỗi `Cannot read properties of undefined`. |
| API `/api/products/123` | 200, trả JSON có cấu trúc `data.product`, frontend lại đọc `response.product`. |
| CSS | 200, tải bình thường. |
| Ảnh sản phẩm | 200, URL được tạo sau khi API trả dữ liệu. |
| DOM sau render | Không có H1, mô tả, giá hoặc liên kết sản phẩm liên quan. |
| URL Inspection live test | Trang truy cập được nhưng rendered HTML thiếu nội dung sản phẩm. |

Đây là dữ liệu giả định. Nguyên nhân không nằm ở robots.txt hay status HTTP của HTML mà ở việc frontend đọc sai cấu trúc JSON, khiến quá trình render dừng trước khi thêm nội dung.

### Cách chẩn đoán

1. Mở Network và xác nhận API trả 200.
2. Đọc response body, phát hiện dữ liệu nằm trong `data.product`.
3. Mở Console và xem stack trace trỏ đến đoạn mapping dữ liệu.
4. So sánh schema API với interface mà frontend mong đợi.
5. Kiểm tra DOM để xác nhận H1, mô tả và liên kết chưa được tạo.
6. Dùng URL Inspection để xác minh kết quả render hiện tại.

### Cách xử lý

- Sửa mapping frontend theo schema thực tế hoặc version hóa API contract.
- Thêm kiểm tra dữ liệu và trạng thái lỗi để không truy cập thuộc tính undefined.
- Cân nhắc SSR để tên, mô tả và liên kết sản phẩm có trong HTML ban đầu.
- Thêm kiểm thử tích hợp cho response API và template sản phẩm.
- Triển khai bundle và HTML theo quy trình đồng bộ cache.

### Xác minh sau sửa

| Thành phần | Kết quả mong đợi |
|---|---|
| API | Schema ổn định và có dữ liệu sản phẩm hợp lệ. |
| JavaScript | Không còn exception làm dừng render. |
| DOM | Có H1, mô tả, giá/trạng thái phù hợp và liên kết liên quan. |
| HTML ban đầu | Có nội dung cốt lõi nếu SSR được triển khai. |
| URL Inspection | Live test hiển thị nội dung và liên kết cần thiết. |
| Crawl/log | Tài nguyên tải thành công, không có lỗi 403/404/5xx bất thường. |
| Search Console | Theo dõi lại trạng thái index sau khi Google xử lý trang. |

Không đánh dấu hoàn tất chỉ vì API trả 200 hoặc console không còn lỗi. Phải xác minh nội dung thực tế đã xuất hiện và có thể được truy cập.

## 14. Quy trình xử lý sự cố theo từng bước

### Bước 1: Xác định URL và nội dung bị thiếu

Ghi URL, template, thiết bị, thời điểm, ngôn ngữ và phần nội dung không xuất hiện. Xác định vấn đề ảnh hưởng một trang hay cả nhóm.

### Bước 2: So sánh HTML nguồn và DOM

Kiểm tra View Source, response HTML và DOM sau render. Xác định nội dung có sẵn từ server hay cần JavaScript/API.

### Bước 3: Thu thập request lỗi

Trong Network, lọc Script, Stylesheet, Img, Font và Fetch/XHR. Ghi URL, status, initiator, response body, MIME, timing và redirect.

### Bước 4: Đọc Console và stack trace

Tìm lỗi cú pháp, runtime, hydration, CORS, CSP, mixed content và promise rejection. Xác định lỗi đầu tiên trong chuỗi vì một lỗi sớm có thể kéo theo nhiều lỗi sau.

### Bước 5: Kiểm tra quyền truy cập và policy

Đối chiếu robots.txt, CSP, CORS, authentication, WAF, rate limit, DNS và TLS. Xác định tầng nào thực sự chặn request.

### Bước 6: Kiểm tra API và dữ liệu

Đọc response body, schema, kiểu dữ liệu, cache và thời gian phản hồi. Kiểm tra endpoint có phụ thuộc cookie hoặc token không.

### Bước 7: Xác minh góc nhìn crawler

Dùng URL Inspection live test, rendered HTML/screenshot và crawler nội bộ ở chế độ JavaScript. So sánh với trình duyệt người dùng và log đã xác minh.

### Bước 8: Đánh giá mức độ ảnh hưởng

Xác định tài nguyên có tạo nội dung chính, liên kết, canonical hoặc dữ liệu quan trọng không. Ước lượng số URL bị ảnh hưởng và giá trị kinh doanh.

### Bước 9: Sửa nguyên nhân gốc và kiểm thử

Sửa template, asset path, API contract, CSP/CORS, robots, WAF hoặc hạ tầng. Kiểm thử trên URL đại diện và môi trường production.

### Bước 10: Theo dõi sau triển khai

Kiểm tra Network/Console, rendered HTML, crawl, log và Search Console. Ghi thời điểm sửa, kết quả và nhóm URL còn lỗi.

### Sơ đồ chẩn đoán

```mermaid
flowchart TD
    A[Phát hiện nội dung thiếu hoặc trang lỗi] --> B[So sánh HTML nguồn và DOM render]
    B --> C[Kiểm tra Network và Console]
    C --> D{Tài nguyên nào lỗi?}
    D --> E[JS/CSS/Image/Font]
    D --> F[API hoặc dữ liệu JSON]
    D --> G[Robots/WAF/CSP/CORS/Auth]
    D --> H[DNS/TLS/Server/CDN]
    E --> I[Xác định lỗi tải, MIME hoặc runtime]
    F --> J[Kiểm tra status, schema và timing]
    G --> K[Xác định policy/tầng chặn]
    H --> L[Kiểm tra log và hạ tầng]
    I --> M[Đánh giá nội dung và URL bị ảnh hưởng]
    J --> M
    K --> M
    L --> M
    M --> N[Sửa nguyên nhân gốc]
    N --> O[Kiểm tra browser, crawler và Search Console]
    O --> P{Nội dung chính đã render ổn định?}
    P -->|Chưa| C
    P -->|Rồi| Q[Theo dõi và ghi nhận kết quả]
```

## 15. Đo lường và theo dõi sau khi sửa

Một lỗi được sửa trong code chưa chắc đã được khắc phục ở production hoặc trên mọi CDN edge. Cần theo dõi cả tài nguyên, nội dung render và kết quả tìm kiếm.

### Chỉ số kỹ thuật

- Tỷ lệ request tài nguyên quan trọng trả 2xx.
- Số lỗi 403, 404, 429, 5xx và timeout theo loại tài nguyên.
- Số lỗi JavaScript runtime theo template và phiên bản bundle.
- Tỷ lệ API response hợp lệ theo schema.
- Thời gian phản hồi p50/p95/p99 của endpoint nội dung.
- Tỷ lệ URL có H1/nội dung chính/liên kết trong rendered DOM.
- Số URL bị ảnh hưởng theo template.

### Chỉ số crawl và index

- Số URL Googlebot đã xác minh truy cập sau khi sửa.
- Trạng thái crawl và HTTP response theo log.
- Kết quả rendered HTML/live test của URL đại diện.
- Trạng thái Page indexing và canonical được chọn.
- Số URL mục tiêu được index sau khi có thời gian xử lý phù hợp.

### Chỉ số người dùng và kinh doanh

- Tỷ lệ trang sản phẩm hiển thị đủ nội dung.
- Tỷ lệ hoàn thành tác vụ hoặc chuyển đổi.
- Lỗi tương tác và tỷ lệ thoát bất thường.
- Organic impressions, clicks, CTR và truy vấn theo URL/template.
- Tỷ lệ lỗi trên thiết bị, trình duyệt hoặc thị trường cụ thể.

### KPI nội bộ tham khảo

```text
Tỷ lệ tải thành công tài nguyên cốt lõi =
  Số request tài nguyên cốt lõi thành công
  / Tổng request tài nguyên cốt lõi
  × 100%

Tỷ lệ URL render đủ nội dung =
  Số URL mẫu có nội dung chính và liên kết cần thiết trong DOM
  / Tổng URL mẫu được kiểm tra
  × 100%

Tỷ lệ API response hợp lệ =
  Số response đáp ứng schema ứng dụng
  / Tổng response API được kiểm tra
  × 100%
```

Đây là chỉ số vận hành nội bộ, không phải KPI xếp hạng của Google. Định nghĩa rõ “tài nguyên cốt lõi”, tập URL mẫu và điều kiện thành công để có thể so sánh theo thời gian.

### Theo dõi theo phiên bản phát hành

Gắn lỗi với release/build ID, phiên bản bundle, endpoint và thời điểm deploy. Khi lỗi tăng đột ngột sau một lần phát hành, có thể khoanh vùng nhanh hơn. Duy trì dashboard theo template và cảnh báo cho các lỗi làm mất nội dung chính.

## 16. Những sai lầm thường gặp

- **Chỉ kiểm tra trang có trả 200:** tài nguyên hoặc API bên dưới có thể lỗi. Kiểm tra toàn bộ request quan trọng.
- **Chỉ nhìn Console:** có thể bỏ qua request bị chặn hoặc response sai. Kết hợp Network và Console.
- **Chỉ nhìn Network status:** status 200 vẫn có thể trả HTML lỗi hoặc JSON sai schema. Đọc response body và Content-Type.
- **Đồng nhất robots với CSP/CORS:** đây là các cơ chế ở tầng khác nhau. Xác định đúng tầng gây lỗi.
- **Chặn toàn bộ thư mục assets trong robots.txt:** có thể ngăn crawler tải script/CSS quan trọng. Kiểm tra rule theo đường dẫn.
- **Cho rằng API 200 nghĩa là dữ liệu đúng:** frontend có thể mong schema khác. Kiểm tra contract và mapping.
- **Bỏ qua lỗi runtime sau khi script tải:** JavaScript có thể dừng trước khi tạo nội dung. Đọc stack trace và kiểm tra DOM.
- **Phụ thuộc hoàn toàn vào client-side rendering:** một lỗi script hoặc API có thể làm mất nội dung chính. Cân nhắc SSR hoặc fallback.
- **Để widget bên thứ ba chặn trang:** dịch vụ ngoài lỗi có thể làm toàn bộ trang chờ. Tách chức năng phụ khỏi nội dung cốt lõi.
- **Dùng lazy loading cho nội dung quan trọng mà không kiểm tra:** nội dung có thể không xuất hiện nếu trigger không chạy. Kiểm tra URL và rendered DOM.
- **Dùng infinite scroll không có URL phân trang:** crawler khó khám phá các mục tiếp theo. Cung cấp liên kết phân trang có thể truy cập.
- **Chỉ thử khi đã đăng nhập:** crawler và người dùng mới có thể nhận phản hồi khác. Kiểm tra trạng thái công khai.
- **Tin user-agent giả lập là Googlebot:** không chứng minh request đến từ crawler thật. Xác minh IP/DNS khi cần.
- **Không kiểm tra CDN cache sau deploy:** HTML và bundle có thể lệch phiên bản. Quản lý cache và phát hành đồng bộ.
- **Sửa lỗi trên staging nhưng không xác minh production:** WAF, DNS, TLS và CDN có thể khác. Kiểm tra môi trường thực.
- **Đánh giá mọi lỗi font/ảnh như lỗi index nghiêm trọng:** bỏ qua mức độ quan trọng khác nhau. Ưu tiên nội dung và chức năng cốt lõi.
- **Đóng sự cố khi console sạch:** nội dung vẫn có thể thiếu hoặc API trả dữ liệu sai. Xác minh DOM và rendered HTML.

## 17. Checklist kiểm tra tài nguyên và render

### HTML và DOM

- [ ] HTML document trả trạng thái phù hợp.
- [ ] Title, meta robots và canonical có trong HTML/DOM đúng.
- [ ] H1 và nội dung chính xuất hiện sau render.
- [ ] Nội dung quan trọng không phụ thuộc thao tác người dùng khó mô phỏng.
- [ ] Liên kết nội bộ có `href` hợp lệ.
- [ ] HTML ban đầu và DOM render không có mâu thuẫn nghiêm trọng.

### Tài nguyên

- [ ] JavaScript bundle tải thành công và đúng MIME type.
- [ ] Không có lỗi runtime làm dừng render nội dung.
- [ ] CSS quan trọng tải được và không bị chặn nhầm.
- [ ] Hình ảnh quan trọng có URL hợp lệ và response đúng loại.
- [ ] Font và tài nguyên phụ không làm hỏng layout cốt lõi.
- [ ] Không có asset path cũ sau deploy hoặc cache lệch phiên bản.

### API và policy

- [ ] API trả status và response body đúng.
- [ ] JSON schema khớp với frontend.
- [ ] Không phụ thuộc token/session riêng cho nội dung công khai.
- [ ] CORS cho phép đúng origin/phương thức cần thiết.
- [ ] CSP cho phép các nguồn tài nguyên hợp lệ.
- [ ] Robots.txt không chặn script/CSS/API cần thiết cho render.
- [ ] WAF/rate limit không chặn crawler hợp lệ ngoài chủ đích.
- [ ] DNS, TLS và mixed content được kiểm tra.

### Crawler và theo dõi

- [ ] URL Inspection live test được dùng cho URL đại diện khi phù hợp.
- [ ] Rendered HTML/screenshot được kiểm tra.
- [ ] Crawler nội bộ được cấu hình JavaScript khi cần.
- [ ] Log crawler và request tài nguyên được đối chiếu.
- [ ] Có mẫu kiểm tra theo template, thiết bị và ngôn ngữ.
- [ ] Lỗi được phân mức ưu tiên và giao owner.
- [ ] Sau deploy đã xác minh production và theo dõi Search Console.

## 18. Bài tập thực hành

### Bối cảnh

Một website bán thiết bị gia dụng sử dụng JavaScript để hiển thị trang sản phẩm. Nhóm SEO phát hiện một số trang có HTML 200 nhưng nội dung chính không xuất hiện trong rendered HTML. Dữ liệu kiểm tra ban đầu:

| Mã | Thành phần | Kết quả |
|---|---|---|
| A | `/assets/product.js` | 403 với request từ môi trường crawler; trình duyệt nhân viên tải được. |
| B | `/api/products/456` | 200 nhưng response JSON thay đổi schema sau lần deploy gần nhất. |
| C | `/assets/site.css` | Bị robots.txt disallow theo rule `/assets/`. |
| D | API đánh giá | 429 vào giờ cao điểm; tên và mô tả sản phẩm vẫn có trong HTML. |
| E | Ảnh sản phẩm chính | 404 trên một số CDN edge sau khi đổi tên file. |
| F | Widget chat | Script bên thứ ba timeout; nội dung sản phẩm vẫn render. |

Các dữ kiện trên là giả định phục vụ học tập. Cần phân biệt ảnh hưởng trực tiếp đến nội dung chính, chức năng người dùng và tài nguyên phụ.

### Nhiệm vụ

1. Phân loại từng lỗi theo tầng: robots, WAF/auth, JavaScript/API, CDN hoặc bên thứ ba.
2. Xếp hạng A–F theo mức ưu tiên P0–P3 và giải thích phạm vi ảnh hưởng.
3. Nêu bằng chứng bổ sung cần thu thập từ Network, Console, URL Inspection và log.
4. Đề xuất cách sửa rule robots.txt cho tài nguyên cần render mà vẫn giữ chính sách cho các thư mục khác.
5. Đề xuất cách xử lý 403 ở A và kiểm tra WAF/bot management.
6. Đề xuất quy trình đồng bộ API contract và frontend cho B.
7. Đánh giá tác động của lỗi CSS, API đánh giá, ảnh chính và widget chat.
8. Thiết kế bộ kiểm thử trước/sau deploy cho một URL sản phẩm đại diện.
9. Xây KPI và quy trình theo dõi để phát hiện lỗi tái diễn theo release.

### Sản phẩm cần nộp

- Bảng phân loại lỗi và mức ưu tiên.
- Danh sách bằng chứng cần thu thập.
- Kế hoạch sửa theo nguyên nhân gốc.
- Checklist kiểm thử trình duyệt và crawler.
- KPI theo dõi tài nguyên, render và Search Console.

### Gợi ý tự đối chiếu

Một lời giải tốt cần nhận ra A có thể là WAF/bot rule vì chỉ crawler bị 403; B là lỗi hợp đồng dữ liệu dù HTTP 200; C là rule robots quá rộng có thể chặn CSS/JS; D ảnh hưởng phần đánh giá nhưng chưa chắc làm mất nội dung cốt lõi; E ảnh hưởng hình ảnh sản phẩm và cần kiểm tra CDN; F thường có mức ưu tiên thấp nếu không chặn render nội dung chính. Mức ưu tiên cuối cùng vẫn phải dựa trên phạm vi URL và vai trò thực tế của từng thành phần.

## 19. Tự kiểm tra kiến thức

1. Vì sao HTML trả 200 chưa chứng minh trang đã render đầy đủ?
2. HTML ban đầu và DOM sau render khác nhau như thế nào?
3. Một script tải 200 vẫn có thể không tạo nội dung vì những nguyên nhân nào?
4. Robots.txt, CSP và CORS khác nhau ở tầng kiểm soát nào?
5. Làm thế nào phát hiện API trả 200 nhưng JSON sai schema?
6. Vì sao nội dung công khai không nên phụ thuộc vào session cá nhân?
7. Khi nào lazy loading có thể gây vấn đề cho việc khám phá nội dung?
8. Vì sao infinite scroll cần URL phân trang có thể truy cập?
9. Dùng Network và Console để tìm nguyên nhân theo trình tự nào?
10. URL Inspection live test cung cấp bằng chứng gì và không chứng minh điều gì?
11. Làm thế nào phân biệt lỗi tài nguyên phụ với lỗi làm mất nội dung chính?
12. Cần theo dõi những chỉ số nào sau khi sửa lỗi render?

Người học đạt yêu cầu khi có thể xác định đúng tầng gây lỗi, chứng minh phần nội dung bị ảnh hưởng, đề xuất sửa nguyên nhân gốc và xác minh kết quả từ cả góc nhìn người dùng lẫn crawler.

## 20. Nguyên tắc áp dụng vào JavaScript và rendering

Khi nội dung không xuất hiện, hãy bắt đầu bằng việc so sánh HTML ban đầu với DOM sau render. Dùng Network để tìm request thất bại hoặc chậm, Console để xác định lỗi thực thi, rồi kiểm tra response body, MIME type, schema API và initiator. Phân biệt robots.txt với CSP, CORS, xác thực, WAF, DNS và TLS vì mỗi cơ chế cần cách xử lý khác nhau.

Ưu tiên tài nguyên tạo ra nội dung chính, canonical và liên kết điều hướng. Một lỗi font hoặc widget phụ không tương đương với bundle chính hoặc API sản phẩm bị lỗi. Với website lớn, phân nhóm theo template và release để tìm nguyên nhân gốc, sửa ở pipeline build, CDN, API hoặc cấu hình bảo mật thay vì xử lý từng URL riêng lẻ.

Sau khi sửa, xác minh production bằng trình duyệt, crawler nội bộ và URL Inspection. Kiểm tra nội dung, liên kết và tín hiệu SEO trong rendered HTML; đối chiếu log và trạng thái Search Console theo thời gian. Thiết kế SSR, static rendering, progressive enhancement hoặc fallback phù hợp cho nội dung cốt lõi để trang vẫn hữu ích khi một script hoặc dịch vụ phụ không phản hồi.

## 21. Tài liệu tham khảo

- Google Search Central, [JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics): cách Google xử lý JavaScript và các nguyên tắc triển khai.
- Google Search Central, [Fix search-related JavaScript problems](https://developers.google.com/search/docs/crawling-indexing/javascript/fix-search-javascript): cách chẩn đoán và khắc phục vấn đề JavaScript trong tìm kiếm.
- Google Search Central, [Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro): vai trò và giới hạn của robots.txt.
- Google Search Central, [URL Inspection tool](https://support.google.com/webmasters/answer/9012289): kiểm tra URL trong Search Console và live test.
- Chrome for Developers, [Network panel](https://developer.chrome.com/docs/devtools/network/): phân tích request, response, timing và waterfall.
- Chrome for Developers, [Console overview](https://developer.chrome.com/docs/devtools/console/): đọc lỗi JavaScript và thông báo trình duyệt.
