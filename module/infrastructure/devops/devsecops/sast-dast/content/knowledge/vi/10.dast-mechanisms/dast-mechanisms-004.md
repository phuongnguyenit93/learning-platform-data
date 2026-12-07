# Khám phá liên kết bằng crawler truyền thống

## 1. Crawler truyền thống nằm ở đâu trong DAST?

Trong **DAST (Dynamic Application Security Testing)**, công cụ quan sát ứng dụng **đang chạy** qua HTTP(S) để xác định bề mặt có thể kiểm tra: trang, endpoint, tham số, biểu mẫu, trạng thái phiên và các phản hồi. Trước khi kiểm tra lỗi SQL Injection, XSS, cấu hình bảo mật hoặc phân quyền, công cụ thường phải biết **những URL nào tồn tại và có thể tiếp cận**. Quá trình này gọi là **khám phá** (*discovery*).

**Crawler truyền thống** (còn gọi là *traditional spider* hoặc *HTML spider*) thường bắt đầu từ một hoặc nhiều URL gốc, tải phản hồi HTTP, trích xuất các đường dẫn có thể theo được từ nội dung và thông tin điều hướng, rồi lần lượt gửi request đến các URL mới theo phạm vi đã cấu hình. Đây là một kỹ thuật **tìm bề mặt kiểm thử**, không phải bằng chứng rằng công cụ đã kiểm tra được tất cả lỗ hổng trên các URL được tìm thấy.

Trong mô-đun **DEVSECOPS_SAST_DAST**, người học cần phân biệt:

- **SAST** như Semgrep/CodeQL phân tích mã và có thể nhìn thấy route hoặc logic chưa từng được gọi.
- **DAST** như OWASP ZAP kiểm tra hành vi HTTP của bản triển khai, nhưng phụ thuộc vào endpoint và trạng thái đã được khám phá.
- **Crawler truyền thống** giúp DAST thu thập URL, liên kết và một phần điểm nhập liệu; khả năng của nó bị giới hạn bởi HTML, cấu hình phạm vi, xác thực và nội dung sinh động của trang.

Ví dụ ứng dụng đơn hàng:

```text
https://staging.example.test/
  ├── /products
  │    └── /products/sku-001
  ├── /help
  ├── /login
  └── /orders             (cần tài khoản)
       └── /orders/order-a
```

Nếu trang chủ chứa liên kết HTML đến `/products`, crawler có thể phát hiện chúng. Nhưng nếu trang `/orders` chỉ xuất hiện sau khi đăng nhập và được điều hướng bằng JavaScript, **một crawler HTML chưa đăng nhập có thể không bao giờ tìm thấy hoặc truy cập được các URL đơn hàng**. Kết quả “không có cảnh báo DAST” trên phần ứng dụng chưa được crawl không có giá trị kết luận về phần đó.

**Mục tiêu học tập:** giải thích vòng lặp crawler truyền thống, lựa chọn seed URL và phạm vi; phân tích URL normalization, redirect, cookie, form và các giới hạn đối với SPA; thực hành lập kế hoạch dùng **ZAP Spider** an toàn, đo chất lượng discovery, bổ sung các nguồn endpoint còn thiếu và đưa kết quả vào quy trình CI/CD có bằng chứng.

## 2. Cơ chế tổng quát: từ seed URL tới hàng đợi liên kết

Một crawler thông thường quản lý:

1. **Seed URLs:** địa chỉ ban đầu được phép truy cập, ví dụ trang chủ staging và `/help`.
2. **Frontier/queue:** danh sách URL chưa xử lý.
3. **Visited set:** tập URL/biểu diễn URL đã xem để giảm tải lặp.
4. **Scope policy:** các host, scheme, port, đường dẫn và điều kiện được phép crawl.
5. **Fetcher:** thành phần gửi HTTP request, áp dụng giới hạn tốc độ, timeout và xử lý response.
6. **Extractor:** thành phần phân tích HTML/metadata để phát hiện liên kết mới.
7. **Recorder:** thành phần lưu URL, status, redirect, content type, nguồn đã phát hiện và lý do bỏ qua.

```mermaid
flowchart TD
    A["Seed URL được phê duyệt"] --> B["Hàng đợi frontier"]
    B --> C{"Còn ngân sách và URL?"}
    C -- "Không" --> Z["Báo cáo discovery và giới hạn"]
    C -- "Có" --> D["Chuẩn hóa URL, kiểm tra scope/visited"]
    D --> E{"Cho phép và chưa xử lý?"}
    E -- "Không" --> C
    E -- "Có" --> F["Gửi HTTP request có giới hạn"]
    F --> G["Ghi status, redirect, content type"]
    G --> H["Phân tích liên kết từ response phù hợp"]
    H --> I["Đưa URL mới vào frontier"]
    I --> C
```

Crawler có thể dùng **BFS (breadth-first search)**, **DFS (depth-first search)** hoặc chiến lược ưu tiên khác. BFS thường khảo sát nhiều trang gần seed trước, còn DFS có xu hướng đi sâu theo một nhánh. Cách đi cụ thể của OWASP ZAP tùy công cụ/phiên bản và cấu hình; **không cần giả định nó luôn là BFS thuần**.

### 2.1. Pseudocode không phụ thuộc công cụ

```python
# Mô hình minh họa; không phải script quét production.
frontier = queue(seed_urls)
visited = set()

while frontier and within_time_and_request_budget():
    candidate = frontier.pop()
    url = normalize(candidate)

    if not in_approved_scope(url):
        record_skipped(url, reason="out_of_scope")
        continue
    if url in visited:
        continue

    visited.add(url)
    response = fetch_with_rate_limit_and_session(url)
    record_result(url, response.status, response.content_type)

    if response.is_html:
        for link in extract_navigation_urls(response, base=url):
            if allowed_for_follow_up(link):
                frontier.push(link)
```

**Pseudocode cố ý giản lược.** Crawler thực cần xử lý nhiều biến thể URL, redirect, fragment, form, duplicate content, session, lỗi kết nối, cache, giới hạn độ sâu và kiểu nội dung. Đánh dấu “visited” trước khi request có ưu điểm tránh lặp; khi retry lỗi tạm thời, cần một chính sách retry riêng chứ không coi mọi URL đã thử là đã được khám phá thành công.

### 2.2. Các số đo cơ bản

| Chỉ số | Ý nghĩa | Điều không thể kết luận |
|---|---|---|
| `queued URLs` | Số URL từng được đưa vào hàng đợi | Chưa chắc đã gửi request |
| `requested URLs` | Số URL đã được cố gắng truy cập | Chưa chắc trả `2xx` hay được phân tích |
| `successful pages` | Số phản hồi đáp ứng tiêu chí thành công đã định | Chưa chắc trang có chức năng riêng biệt |
| `new endpoints` | Điểm nhập mới tìm được trong phạm vi | Không phải toàn bộ endpoint của ứng dụng |
| `redirects / auth failures` | Tín hiệu chuyển hướng hoặc thiếu quyền | Không xác định được coverage của vùng đăng nhập nếu chưa có session |
| `skipped / out of scope` | URL không được theo tiếp | Không phải “ứng dụng không có URL đó” |
| `crawl duration / budget` | Tài nguyên và thời gian đã sử dụng | Tốc độ cao không đồng nghĩa khám phá đầy đủ |

## 3. Crawler truyền thống trích xuất liên kết từ đâu?

Với HTML trả từ server, crawler có thể tìm các cấu trúc điều hướng. Phạm vi chính xác phụ thuộc parser và công cụ; không phải mọi crawler đều hỗ trợ mọi dạng tài nguyên.

| Nguồn | Ví dụ | Giá trị cho discovery | Lưu ý |
|---|---|---|---|
| Anchor | `<a href="/products">` | Phát hiện trang điều hướng | Link có thể trỏ host khác hoặc chỉ là fragment |
| Frame/iframe | `<iframe src="/embedded">` | Gợi ý nội dung nhúng | Phạm vi và chính sách bảo mật phải được tôn trọng |
| Form | `<form action="/search" method="get">` | Phát hiện endpoint và tên field | Gửi form có thể tạo request thay đổi trạng thái |
| Redirect HTTP | `Location: /dashboard` | Tìm URL đích từ phản hồi `3xx` | Phải kiểm tra scope sau redirect |
| Canonical/reference | `<link rel="canonical" href="...">` | Gợi ý bản đại diện nội dung | Canonical không tự quyết định quyền hay scope |
| `robots.txt` / sitemap | Danh sách đường dẫn công khai | Gợi ý URL chưa xuất hiện trong menu | Không phải cơ chế phân quyền |
| Liên kết trong HTML tĩnh | URL trong một số thuộc tính, cấu trúc parser hỗ trợ | Bổ sung đường dẫn có thể theo | Không nên mặc định mọi chuỗi URL đều được crawler nhận |

Một trang minh họa:

```html
<!doctype html>
<html lang="vi">
  <head><title>Ứng dụng thử nghiệm</title></head>
  <body>
    <a href="/products">Sản phẩm</a>
    <a href="/help/faq">Câu hỏi thường gặp</a>
    <a href="#details">Chi tiết trên cùng trang</a>
    <form action="/search" method="get">
      <input name="q" />
      <button type="submit">Tìm</button>
    </form>
    <script src="/assets/app.js"></script>
  </body>
</html>
```

Từ URL `https://staging.example.test/`, các mục tiêu điều hướng tiềm năng là `/products`, `/help/faq` và `/search?q=...` tùy cách công cụ xử lý form. Liên kết `#details` chỉ thay **fragment** trên cùng tài liệu; fragment thông thường không được gửi lên HTTP server. File JavaScript có thể là tài nguyên tải về nhưng **không bảo đảm crawler sẽ thực thi script để phát hiện route được tạo bên trong**.

### 3.1. Liên kết tương đối, tuyệt đối và base URL

```text
Trang hiện tại: https://staging.example.test/catalog/items/

href="../featured"           -> https://staging.example.test/catalog/featured
href="/support"              -> https://staging.example.test/support
href="https://docs.example.invalid/" -> host khác, không mặc nhiên thuộc scope
href="#reviews"              -> cùng tài liệu, chỉ fragment
```

Crawler phải resolve các liên kết tương đối theo **base URL** thực tế của tài liệu, có xét phần tử HTML `<base href="...">` khi parser hỗ trợ. Không được đơn giản nối chuỗi `currentURL + href` vì có thể tạo địa chỉ sai hoặc làm sai ranh giới host.

### 3.2. Form không giống anchor

`<a href>` thường dùng điều hướng GET. Form có thể sử dụng GET hoặc POST và mang nhiều trường dữ liệu, bao gồm hidden field hoặc CSRF token. Một số spider có khả năng thu thập thông tin form và **có thể gửi form theo cấu hình**, do đó không được xem hành vi spider mặc nhiên là “chỉ đọc”.

Với form đăng nhập, gửi tự động dữ liệu mẫu sai nhiều lần còn có thể kích hoạt giới hạn đăng nhập hoặc khóa tài khoản; với form quản trị, việc submit có thể thay đổi dữ liệu. Đội kiểm thử cần **xác định quy tắc xử lý form**, tắt hoặc hạn chế những hành động không được phép và dùng môi trường dữ liệu tổng hợp.

## 4. Chuẩn hóa URL và tránh lặp vô hạn

Cùng một tài nguyên có thể được biểu diễn bằng nhiều URL. Không chuẩn hóa, crawler dễ gửi lại request hoặc đi vào các bẫy URL phát sinh liên tục.

```text
https://staging.example.test/products
https://staging.example.test/products#top
https://staging.example.test:443/products
https://staging.example.test/products?sort=price
https://staging.example.test/products?page=2
```

Ba địa chỉ đầu có thể chỉ cùng tài nguyên HTTP theo các giả định thông thường (với `#top` là fragment và `:443` là HTTPS port mặc định). Hai URL còn lại **có thể biểu diễn nội dung khác nhau**, nên không được xóa mọi query parameter chỉ vì muốn giảm lặp.

Những bước cân nhắc:

1. **Scheme/host/port:** chuẩn hóa cách so sánh origin, nhưng không tự đổi `http` thành `https` trừ khi có lý do/redirect được phép.
2. **Fragment:** thường không được gửi trong HTTP request; có thể bỏ fragment khi xác định URL fetch truyền thống.
3. **Đường dẫn:** xử lý `.` và `..` bằng thư viện URL chuẩn, không tự viết parser tùy tiện.
4. **Query string:** giữ các tham số thay đổi tài nguyên; chỉ loại tham số tracking đã xác minh không ảnh hưởng nội dung/chức năng.
5. **Trailing slash và chữ hoa/thường:** không giả định server luôn coi `/orders` và `/orders/` hoặc chữ hoa/thường là như nhau.
6. **Redirect:** ghi chuỗi redirect và áp scope tại từng bước, không mặc định URL đích tiếp tục được phép.
7. **Session ID/token trong URL:** không ghi nguyên giá trị nhạy cảm vào log và không tạo vô hạn biến thể theo session.

### 4.1. Crawl traps thường gặp

| Bẫy | Ví dụ | Cách giới hạn |
|---|---|---|
| Lịch vô hạn | `/calendar?month=...` | Giới hạn đường dẫn/độ sâu/số lần thay đổi tham số |
| Phân trang vô hạn | `/products?page=999999` | Có ngưỡng `page` và số request tối đa |
| Nhiều tham số kết hợp | `?sort=...&filter=...&page=...` | Lựa chọn tham số đại diện theo yêu cầu coverage |
| Session trong URL | `?sid=random-value` | Quản lý session qua cookie; loại URL biến thể bí mật |
| Redirect lặp | `/a → /b → /a` | Giới hạn số redirect, phát hiện chu trình |
| Liên kết tự tham chiếu | Trang sinh URL mới theo timestamp | Budget/timeouts, canonical hóa có kiểm soát |
| Tìm kiếm tự do | Mỗi từ khóa tạo trang khác | Danh sách giá trị kiểm thử cố định, không brute-force |

Giới hạn giúp bảo vệ hạ tầng và giữ kết quả tái hiện được, nhưng có **đánh đổi**: budget quá thấp có thể bỏ sót một nhánh hợp lệ. Vì vậy báo cáo cần ghi cả **đã duyệt đến đâu** và **dừng vì điều kiện gì**.

## 5. Phạm vi (scope) là ranh giới bắt buộc trước khi crawl

Từ trang staging, HTML có thể trỏ đến CDN, dịch vụ thanh toán, trang tài liệu bên ngoài hoặc endpoint production. Nếu crawler tự động đi theo tất cả liên kết, nó có thể vô tình gửi request tới hệ thống **không thuộc phạm vi được phép**.

Ví dụ phạm vi được phê duyệt:

```text
Allowed origin:
  https://staging.example.test

Allowed paths:
  /products
  /products/*
  /help/*
  /login                   (chỉ GET nếu phù hợp)
  /orders/*                (dùng account thử, chính sách riêng)

Excluded paths:
  /admin/delete/*
  /logout
  /payments/*
  /api/actions/destructive/*

Request budget:
  tối đa N request, tốc độ R request/giây theo thỏa thuận
```

Các số `N` và `R` phải xuất phát từ **ngân sách tài nguyên đã thống nhất với chủ môi trường**, không tự gán giá trị chung cho mọi hệ thống. Nếu một path không thuộc phạm vi dù ở cùng host, không được thử chỉ vì crawler phát hiện liên kết.

**Scope** cần kiểm tra tối thiểu scheme, hostname, port và path; nhiều tổ chức còn giới hạn account/tenant, thời gian, loại HTTP method và các dịch vụ bên thứ ba. **Chỉ đặt seed URL đúng không có nghĩa mọi link được phát hiện đều an toàn để theo**.

### 5.1. `robots.txt` không phải cơ chế bảo vệ dữ liệu

`robots.txt` được thiết kế để hướng dẫn crawler tuân thủ quy ước truy cập web, không phải một lớp xác thực/phân quyền. Một path có `Disallow` vẫn có thể tồn tại và bị gọi trực tiếp; ngược lại, không thấy path trong sitemap/robots không chứng minh nó không tồn tại.

Trong kiểm thử có quyền, chính sách dự án và scope đã phê duyệt quyết định có được truy cập đường dẫn nào, **không phải chỉ riêng nội dung `robots.txt`**. Đừng dùng `robots.txt` như bằng chứng rằng API nhạy cảm đã được bảo vệ.

### 5.2. GET cũng có thể thay đổi trạng thái

Mặc dù theo nguyên tắc HTTP, GET được kỳ vọng là *safe method*, ứng dụng lỗi thiết kế có thể dùng `GET /orders/delete?id=...` để xóa dữ liệu. Một crawler chỉ theo liên kết GET **vẫn có thể tạo tác dụng phụ** nếu ứng dụng có endpoint như vậy. Trước khi quét, cần rà soát đường dẫn nguy hiểm, cơ chế reset fixture và hoạt động trong staging cô lập.

**Đừng suy luận “traditional spider” nghĩa là “không thể tác động hệ thống”.** Mức độ an toàn phụ thuộc ứng dụng, phương thức được cấu hình, request thực tế và phạm vi cho phép.

## 6. Redirect, cookie, session và authentication

Crawler chưa đăng nhập thường nhìn thấy **bề mặt công khai** và các trang yêu cầu login. Để khám phá chức năng sau đăng nhập, công cụ cần một **ngữ cảnh có phiên hợp lệ** và cách bảo đảm phiên không hết hạn hoặc bị đăng xuất giữa chừng.

### 6.1. Ví dụ luồng chưa xác thực

```http
GET /orders HTTP/1.1
Host: staging.example.test

HTTP/1.1 302 Found
Location: /login
```

Nếu spider theo redirect, nó có thể lưu `/login` và **không thu được các liên kết nằm trong trang đơn hàng**. Bề mặt `/orders` chưa được khám phá sâu; đây không phải dấu hiệu chức năng đơn hàng đã an toàn.

### 6.2. Luồng có tài khoản thử

```mermaid
sequenceDiagram
    participant S as Traditional spider
    participant A as Ứng dụng staging
    participant ID as Test identity/session
    S->>ID: Lấy phiên test được phép
    ID-->>S: Cookie/token ngắn hạn
    S->>A: GET /orders với phiên test
    A-->>S: 200 HTML có liên kết /orders/order-a
    S->>A: GET /orders/order-a với phiên test
    A-->>S: 200 HTML hoặc API response
    Note over S,A: Phạm vi và quyền truy cập được kiểm tra mỗi bước
```

Các điểm cần kiểm tra:

- **Tài khoản và role:** mỗi tài khoản chỉ thấy những phần nó được cấp quyền. Một crawl bằng account A không đại diện cho mọi role hay tenant.
- **Cookie/session:** dùng credential riêng cho staging, không xuất token thật vào artifact. Cookie `Secure`, `HttpOnly` và `SameSite` có thể ảnh hưởng cách browser gửi cookie; HTTP crawler không luôn mô phỏng đầy đủ hành vi browser.
- **CSRF token:** một số form có token động; crawler thiếu ngữ cảnh đúng có thể bị từ chối hoặc gửi request không mong muốn.
- **Đăng nhập lại:** nếu spider bắt đầu thấy toàn `302` hoặc `401` sau khi session hết hạn, phải ghi kết quả **đã mất xác thực**, không tính vùng đó là đã phủ.
- **Logout và thay đổi mật khẩu:** loại khỏi scope khi mục tiêu chỉ là discovery, tránh tự kết thúc session hoặc phá trạng thái.
- **Multiple roles:** nếu cần khám phá quyền admin và quyền khách hàng, chạy bằng các context/tài khoản riêng có quản trị và đối chiếu kết quả, không trộn session/privilege.

Crawler không thay thế kiểm thử **authorization**. Việc account A thấy link tới `/orders/order-a` không chứng minh A không thể truy cập `/orders/order-b` bằng URL trực tiếp. Kiểm thử BOLA/IDOR cần ca API có hai tài khoản và kiểm tra dữ liệu trả về.

## 7. Truyền thống khác gì crawler dùng trình duyệt?

**Traditional spider** chủ yếu làm việc bằng HTTP request và parser HTML/response. Trong khi đó **browser-based crawler/AJAX spider** sử dụng môi trường trình duyệt hoặc browser automation để thực thi JavaScript và theo các hành động dẫn tới route mới. Đây không chỉ là khác biệt tốc độ.

| Đặc tính | Traditional spider | Browser/AJAX spider |
|---|---|---|
| Nguồn discovery chính | Liên kết/biểu mẫu/redirect trong nội dung nhận được | DOM sau khi chạy script, hành động UI và navigation được mô phỏng |
| Có chạy JavaScript như browser? | Thường **không**; có thể tách một số tham chiếu tĩnh tùy tool | Có, trong phạm vi trình duyệt và automation hỗ trợ |
| Trang HTML server-rendered | Thường hiệu quả, nhanh và dễ quan sát | Cũng kiểm tra được nhưng có chi phí lớn hơn |
| SPA chỉ render sau gọi API | Có thể thấy rất ít route | Thường khám phá tốt hơn nếu workflow được kích hoạt |
| Click menu, modal, lazy-load | Thường không tự thực thi thao tác UI | Có thể mô phỏng một số thao tác, nhưng vẫn có giới hạn |
| Auth và trạng thái | Cần context/cookie/header cấu hình | Cần browser profile/session và workflow đăng nhập |
| Tốc độ/tài nguyên | Thường nhẹ hơn | Thường tốn CPU/RAM/thời gian hơn |
| Blind spot | JS-generated URLs, route không có link, trạng thái UI | Sự kiện không được kích hoạt, dữ liệu thiếu, flow phức tạp |

Ví dụ SPA:

```html
<div id="app"></div>
<script src="/assets/dashboard.js"></script>
```

```javascript
// Mô hình điều hướng sau khi JavaScript chạy.
const button = document.querySelector("#open-orders");
if (button) {
  button.addEventListener("click", () => {
    window.location.assign("/orders");
  });
}
```

HTML ban đầu không chứa anchor đến `/orders`, nên một traditional spider chỉ phân tích HTML có thể bỏ qua URL này. Browser automation cũng chỉ thấy nó **nếu button tồn tại, script hoạt động và hành động được kích hoạt**. Không có kỹ thuật nào tự bảo đảm khám phá tất cả đường đi trong ứng dụng.

**Gợi ý lựa chọn:** ứng dụng SSR với liên kết rõ ràng → ưu tiên traditional spider để lấy bề mặt cơ bản; ứng dụng SPA → kết hợp browser crawler, OpenAPI và bài test workflow; ứng dụng có endpoint chỉ dùng nội bộ → bổ sung inventory/router specification, không kỳ vọng crawler tự đoán.

## 8. Bài toán mẫu: sơ đồ liên kết của ứng dụng bán hàng

Giả sử môi trường giả lập:

```text
GET /                 -> HTML: /products, /help, /login
GET /products         -> HTML: /products/sku-001, /products/sku-002
GET /products/sku-001 -> HTML: /cart (link)
GET /help             -> HTML: /help/faq
GET /login            -> HTML có form POST /login
GET /orders           -> 302 /login nếu thiếu phiên
GET /app              -> HTML shell; JS tải danh sách đơn hàng
GET /api/orders       -> JSON, không được liên kết trực tiếp trong HTML
```

Với seed `/` và không có session, URL `/products` và `/help` dễ được phát hiện. `/orders` và `/api/orders` có thể bị bỏ sót nếu không được liên kết từ HTML công khai. Crawler **không tự “đoán” các endpoint JSON còn thiếu**; muốn có coverage cần nguồn bổ sung:

| Loại endpoint | Seed hoặc phương pháp bổ sung | Cách kiểm chứng |
|---|---|---|
| Link HTML công khai | Seed `/` rồi spider | Ghi URL, nguồn link, HTTP status |
| Route sau đăng nhập | Seed `/orders` với phiên test | Kiểm tra status và nội dung đúng role |
| API JSON không có link | OpenAPI/Swagger, test collection, API inventory | So sánh path + method đã nhập so với danh sách API đã định |
| SPA route từ click | Browser/AJAX spider, E2E workflows | Ghi trạng thái UI, URL và request tạo ra |
| Route từ email hoặc deep link | Danh sách route được phép và tài khoản thử | Seed trực tiếp, xác nhận không sang hệ thống ngoài |
| Endpoint không còn hoạt động | Inventory và log staging | Phân loại obsolete/deprecated, không tự coi là không tồn tại |

### 8.1. Tính coverage đúng mẫu số

Giả sử **inventory đã phê duyệt** có 20 endpoint GET liên quan bài test; traditional spider xác nhận truy cập được 12 endpoint:

```text
Discovery coverage (theo inventory này) = 12 / 20 = 60%
```

Chỉ số 60% **không phải** “60% code đã được kiểm tra”, “60% số lỗ hổng đã được tìm” hoặc “40% endpoint chắc chắn không tồn tại”. Những endpoint còn lại có thể cần login, chỉ xuất hiện trong SPA, nằm ngoài phạm vi hoặc do chính sách scanner không đi theo.

Nên lưu tối thiểu hai số riêng:

- **Known-endpoint reachability:** endpoint/method đã được thử tiếp cận thành công so với inventory cùng phạm vi.
- **Crawl-discovered links:** URL mới do spider tìm, có thể kèm biến thể tham số và redirect.

Đối với API, path `/orders/{id}` và các giá trị `/orders/order-a`, `/orders/order-b` thường cùng một **route pattern** nhưng tạo các điều kiện phân quyền khác nhau. Đừng đếm số URL có ID riêng như số endpoint bảo mật độc lập mà không nói rõ định nghĩa.

## 9. Thực hành với OWASP ZAP Traditional Spider

**OWASP ZAP** có thành phần Spider để khám phá trang/đường dẫn; công cụ còn có AJAX Spider hoặc các kỹ thuật khác tùy phiên bản/cấu hình. Khi cấu hình cần phân biệt **tìm URL** với **quét chủ động tìm lỗ hổng**. Spider tạo request để khám phá; passive scan phân tích response; active scan có thể gửi nhiều đầu vào thăm dò khác và không được tự động bật ngoài phạm vi.

### 9.1. Chuẩn bị staging trước khi chạy

1. Xác nhận hostname, DNS và chứng chỉ thuộc môi trường **được phép**; không trỏ tới production.
2. Seed database bằng **dữ liệu tổng hợp**, tài khoản thử có quyền tối thiểu và có khả năng reset.
3. Lập allowlist host/path và các endpoint cấm gọi như logout, xóa dữ liệu, chuyển tiền hoặc tác vụ thay đổi trạng thái.
4. Thống nhất giới hạn request, thời gian, số luồng và chính sách gửi form để tránh tác dụng phụ.
5. Chọn cách lấy session thử và cách xác định đã logout/hết phiên.
6. Định nghĩa tiêu chí khám phá cần đạt, ví dụ URL trong sitemap test, route API được công bố và các workflow bắt buộc.

### 9.2. Quy trình qua giao diện ZAP ở mức khái niệm

Với phiên bản ZAP hỗ trợ các tính năng tương ứng:

1. Cấu hình **Context** bao gồm các URL được phép và **Exclude from Context/Spider** cho đường nguy hiểm.
2. Cấu hình **authentication, session management và user** nếu cần crawl vùng đăng nhập; xác minh bằng request thử rằng session/role hoạt động.
3. Chọn điểm xuất phát staging từ tab Sites hoặc một URL đã biết, chạy **Spider** với context và giới hạn thích hợp.
4. Theo dõi số URL mới, response codes, lỗi DNS/TLS, redirect và dấu hiệu session chuyển về login.
5. Sau crawl, đối chiếu cây Sites và kết quả với endpoint inventory; nhập API description hoặc dùng browser crawling khi các route còn thiếu.
6. Chỉ dùng **Active Scan** sau khi được phê duyệt riêng về phạm vi và tác động, không coi là bước mặc định của discovery.

Không nên mô tả mọi phiên bản ZAP có cùng vị trí menu hoặc option y hệt nhau; xác nhận cài đặt thực tế của đội. Nếu dùng context, phải bảo đảm **đã chọn đúng context/user khi spider**, không chỉ tạo context rồi chạy spider mặc định.

### 9.3. Ví dụ ZAP Baseline cho staging

Lệnh minh họa sử dụng image ZAP ổn định, trong môi trường đã được phép và Docker có thể truy cập URL staging:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

`-m 2` là ví dụ giới hạn thời gian spider tính bằng phút trong ZAP Baseline script. Script Baseline thường dùng spider để thu URL rồi chạy **passive scanning** và xuất báo cáo. Mặc dù không phải active attack scan, **các request discovery vẫn có thể làm thay đổi trạng thái** nếu ứng dụng dùng GET không an toàn hoặc form spider được cấu hình gửi request. Chỉ chạy trên môi trường đã rà soát rủi ro.

Lệnh trên không cung cấp context xác thực hoặc API inventory; nếu ứng dụng yêu cầu login hoặc phụ thuộc JavaScript, **báo cáo baseline không chứng minh đã khám phá đủ**. Trong CI, pin phiên bản image/digest được phê duyệt thay vì phụ thuộc mãi vào `stable` để có kết quả tái hiện được, và kiểm tra ý nghĩa exit code/báo cáo theo phiên bản script đang dùng.

### 9.4. Quan sát bằng HTTP client để gỡ lỗi discovery

```bash
# Kiểm tra phản hồi của một seed được phép.
curl -i 'https://staging.example.test/products'

# Kiểm tra phản hồi của route có thể yêu cầu phiên.
curl -i 'https://staging.example.test/orders'
```

`curl` giúp thấy status, `Location`, `Content-Type` và một phần HTML. Nhưng `curl` không tự crawl, không chạy JavaScript như browser và không mang session test nếu không được cấu hình. Ví dụ `302 /login` khi gọi `/orders` cho thấy vấn đề **cần context xác thực**, không chứng minh endpoint đơn hàng vắng mặt.

## 10. Khi nào spider tìm được URL nhưng DAST vẫn thiếu coverage?

| Hiện tượng | Nguyên nhân có thể | Bước tiếp theo |
|---|---|---|
| URL trả `200` nhưng chỉ có khung SPA | Nội dung được render sau JavaScript | Dùng browser crawler/E2E hoặc API description |
| Mọi `/orders/*` trả `302` về login | Thiếu session hoặc session hết hạn | Kiểm tra context và user thử, không tự mở scope |
| URL luôn trả `403` | Phân quyền, WAF, proxy hoặc policy hợp lệ | Xác minh role và đường truy cập, không vượt quyền |
| Rất nhiều `?page=...` | Vòng lặp phân trang/crawl trap | Giới hạn tham số, depth, time và ngân sách |
| Chỉ có HTML, không thấy JSON API | API được gọi động hoặc không liên kết trong HTML | Import OpenAPI, seed endpoint, workflow test |
| Nhiều link ngoài host | CDN, social, thanh toán, docs | Áp scope/exclude, không theo ngoài phạm vi |
| Bị lỗi TLS/DNS | Sai cấu hình staging hoặc mạng scanner | Sửa môi trường, đánh dấu `BLOCKED` |
| Link tồn tại nhưng không được spider chọn | Cấu trúc không hỗ trợ, exclude, normalize, budget | Kiểm tra lý do skip và dùng seed bổ sung hợp lệ |
| Kết quả URL khác giữa hai lần crawl | Dữ liệu, phiên, build, feature flag thay đổi | Gắn phiên bản, reset fixture và so sánh có kiểm soát |

**Phát hiện được URL ≠ kiểm thử được mọi tham số.** Một crawler có thể lưu `/search` mà chưa gửi các giá trị đại diện vào `q`, chưa kiểm tra phân quyền hay trường hợp lỗi. Sau discovery, phải **tạo bài kiểm tra riêng cho các điểm nhập liệu trong scope**; điều này thuộc kiểm thử bảo mật/DAST thực tế, không phải kết quả tự động của việc crawl.

## 11. Phân biệt lỗi của crawler với lỗi bảo mật ứng dụng

### 11.1. Không tìm thấy đường dẫn không có nghĩa đó là lỗi bảo mật

Nếu `/api/admin/reports` chỉ được gọi từ mã JavaScript sau khi đăng nhập, traditional spider không thấy URL này có thể là **giới hạn discovery**, không phải lỗ hổng. Việc có link admin trong HTML công khai cũng không tự động là lỗ hổng nếu backend kiểm tra quyền đúng. Cần đánh giá **khả năng truy cập và tác động**, không chỉ sự hiện diện hoặc vắng mặt của liên kết.

### 11.2. Link ẩn không thay thế phân quyền

Một trang có thể không đưa link `/orders/order-b` cho account A, nhưng A vẫn có thể gọi URL đó trực tiếp. Đây là lý do cần **API authorization test** hoặc ZAP/test harness có hai tài khoản thử. Không thể kết luận BOLA/IDOR đã được phòng ngừa chỉ vì link riêng tư không xuất hiện trong crawler của account A.

### 11.3. Cảnh báo DAST thiếu ngữ cảnh có thể sai

ZAP có thể tạo cảnh báo về security headers hoặc cookie trên trang login, nhưng mức độ rủi ro cần xét **response cuối, môi trường, nội dung nhạy cảm, chính sách ứng dụng và khả năng tái hiện**. Cũng có thể không báo lỗi trên endpoint chưa được tìm thấy. Đội triage phải ghi rõ **URL được scan, tài khoản, trạng thái xác thực và quy tắc** trước khi đánh giá.

## 12. Kết hợp traditional crawling với SAST và các nguồn inventory

**SAST và DAST bổ trợ nhau nhưng không có cùng định nghĩa coverage.** Crawler quan sát những liên kết và request trên bản triển khai. Semgrep/CodeQL quan sát **đường mã**, route annotation, controller, API wrapper hoặc đường source–sink mà các quy tắc nhận diện. Một route tìm thấy trong mã không chắc được deploy; một route trên staging có thể được tạo từ dependency hoặc proxy mà SAST trên một repository không biết.

Quy trình đối chiếu gợi ý:

1. Tạo **endpoint inventory** từ tài liệu OpenAPI, route/router đã review và test collection được phép.
2. Chạy traditional spider trên staging với scope/account đã xác nhận.
3. So sánh theo **method + route pattern + role** thay vì chỉ chuỗi URL tuyệt đối.
4. Với route có trong inventory nhưng chưa thấy từ crawl, kiểm tra có cần session, JavaScript, seed trực tiếp hoặc hoạt động ngoài scope không.
5. Với URL crawler tìm mới ngoài inventory, điều tra có phải endpoint mới/deprecated/redirect hay URL biến thể.
6. Dùng SAST để kiểm tra các **đường mã rủi ro** trên route đã xác định và dùng API test/DAST để xác minh hành vi đã deploy.

Ví dụ kiểm tra route Spring:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping("/{id}")
    OrderDto getOrder(@PathVariable String id) {
        return service.findVisibleOrder(id);
    }
}
```

Với đoạn này, việc SAST nhìn thấy `GET /api/orders/{id}` giúp **đặt câu hỏi** về kiểm tra chủ sở hữu và nguồn `id`. Traditional spider trên HTML có thể không bao giờ thấy link tương ứng. Cả hai chưa đủ kết luận route có an toàn hay không; cần test tài khoản A/B hoặc kiểm tra logic `findVisibleOrder`.

**Không cần buộc một công cụ làm việc của công cụ khác.** Semgrep/CodeQL không thay thế spider để quan sát redirect/cookie thực tế; ZAP Spider không đọc được mọi đường gọi trong source như phân tích tĩnh.

## 13. Thiết kế kiểm chứng discovery có oracle rõ ràng

Một đợt crawl tốt nên có **tiêu chí thành công**, không chỉ “spider kết thúc mà không lỗi”. Ví dụ với staging bán hàng:

| ID | Điều kiện trước | Phép kiểm | Kết quả mong đợi |
|---|---|---|---|
| `CRAWL-01` | Seed `/` và scope hợp lệ | Spider trên HTML công khai | Phát hiện `/products`, `/help`, `/login` nếu link xuất hiện |
| `CRAWL-02` | Session `customer-a` còn hiệu lực | Spider vùng đơn hàng trong context A | Thấy route được A cấp quyền; không rò token trong report |
| `CRAWL-03` | Không có session | Truy cập `/orders` | Ghi nhận redirect/unauthorized, không tính đã phủ nội dung đơn |
| `CRAWL-04` | Có `/app` dựng SPA | Crawl chỉ HTML | Ghi rõ các route JS chưa được xác minh |
| `CRAWL-05` | Endpoint inventory có `GET /api/orders` | So sánh URL được crawl với inventory | Đưa endpoint thiếu vào danh sách test bổ sung |
| `CRAWL-06` | Trang có link ngoài domain được phép | Theo dõi outbound URL | Không gửi request ngoài scope |
| `CRAWL-07` | Staging có route tạo thay đổi trạng thái | Chạy spider trong chính sách an toàn | Không gây thay đổi dữ liệu ngoài phạm vi đã định |
| `CRAWL-08` | Run có giới hạn thời gian/request | Theo dõi lý do dừng | Báo cáo `COMPLETE_WITHIN_BUDGET` hay `INCOMPLETE` phù hợp |

Những nhãn `COMPLETE_WITHIN_BUDGET` và `INCOMPLETE` là **trạng thái báo cáo nội bộ minh họa**, không phải trạng thái mặc định do ZAP phát hành. “Complete within budget” không có nghĩa “khám phá 100% ứng dụng”; chỉ có nghĩa đã thực hiện đúng kế hoạch được xác định.

### 13.1. Bộ bằng chứng tối thiểu

Mỗi đợt crawl nên lưu:

- **Commit/build ID** của staging, môi trường và thời điểm.
- **Seed URLs**, allowed/excluded scope, thời gian/request budget và cấu hình form.
- **Loại user/role/tenant**, cách xác nhận session còn hiệu lực (không lưu token).
- Danh sách URL được thử, status, redirect và lý do skip, có **redaction** khi URL chứa thông tin nhạy cảm.
- Số URL/route theo inventory và **định nghĩa mẫu số**.
- Những điểm chưa bao phủ do JavaScript, thiếu phiên, giới hạn crawler hoặc ngoài scope.
- Kết quả ZAP/report, cảnh báo đã triage và kịch bản test bổ sung.

Nếu công cụ dừng do lỗi TLS, mất mạng, timeout, lỗi authentication hoặc crawl trap, phải ghi **BLOCKED/INCOMPLETE** tương ứng. Không chuyển kết quả thành “không có lỗ hổng”.

## 14. Đưa khám phá liên kết vào CI/CD một cách an toàn

Vòng lặp DevSecOps có thể dùng spider để đánh giá **bề mặt đã khám phá**, không dùng nó làm gate bảo mật duy nhất:

```mermaid
flowchart TD
    A["Pull request / merge"] --> B["SAST Semgrep/CodeQL"]
    B --> C["Build và unit/integration tests"]
    C --> D["Deploy staging + synthetic fixtures"]
    D --> E["Xác minh scope và session thử"]
    E --> F["Traditional Spider có ngân sách"]
    F --> G["Đối chiếu route inventory"]
    G --> H{"Coverage/điều kiện kiểm chứng đạt?"}
    H -- "Không" --> I["Bổ sung seed, API tests, browser crawler hoặc sửa cấu hình"]
    I --> E
    H -- "Có" --> J["DAST/passive scan và kiểm thử theo rủi ro"]
    J --> K["Triage findings + lưu evidence đã redact"]
    K --> L["Security release decision"]
```

Một cách phân bổ:

| Giai đoạn | Mục tiêu | Điều kiện ra quyết định |
|---|---|---|
| PR | SAST rà soát code/route và unit tests | Có kết quả quét hợp lệ, phát hiện mới có người xử lý |
| Staging setup | Tạo account/fixture và kiểm tra host/egress | Không trỏ production, không gửi tới dịch vụ bên thứ ba ngoài scope |
| Discovery | Traditional Spider với seed và budget | Có URL/status/coverage report và lý do bỏ sót |
| Coverage completion | OpenAPI, browser crawl, E2E/API test bổ sung | Các endpoint bắt buộc được kiểm chứng bằng phương pháp phù hợp |
| Security verification | ZAP passive/active khi được phê duyệt và integration tests | Vấn đề đã xác minh được triage, test quyền và đầu vào hợp lệ |
| Release gate | Tổng hợp kết quả và khoảng trống | `PASS/FAIL/BLOCKED/NEEDS_REVIEW` theo chính sách dự án |

### 14.1. Ngăn “green pipeline” giả

Một script chạy được và tạo file báo cáo không chứng minh scan đã phủ các route quan trọng. Gate cần kiểm tra **có URL cần thiết**, **đã đăng nhập đúng**, **không vô tình vượt scope**, **tool có hoàn tất công việc** và **các ca bảo mật bắt buộc có chạy**. Nếu chương trình chỉ trả HTML shell của SPA, báo cáo phải nêu thiếu coverage và kích hoạt bước bổ sung, không cho phép đánh dấu tất cả endpoint là PASS.

Những thay đổi như thêm route mới, chuyển SSR sang SPA, đổi chính sách đăng nhập hoặc thêm tenant có thể làm giảm discovery coverage. Vì vậy, endpoint inventory và test workflow cần được cập nhật cùng bản phát hành.

### 14.2. Quản trị kết quả và quyền CI

- Chạy scanner với quyền tối thiểu; job PR không đáng tin cậy không nên nhận secret production.
- Dùng session test có TTL, thu hồi hoặc reset sau khi quét.
- Không xuất raw `Cookie`, `Authorization`, URL chứa token hay thông tin cá nhân vào artifact.
- Pin phiên bản scanner, script và cấu hình scope; lưu thông tin build/fixture để tái hiện.
- Nếu policy cho phép ngoại lệ coverage, ghi **owner, lý do, phạm vi và thời hạn**.
- Thống nhất quyền chạy crawl và active scan vì mức rủi ro thay đổi theo loại request.

## 15. Xử lý các kết quả gây hiểu nhầm

### 15.1. “ZAP tìm được rất ít URL, tức là ứng dụng nhỏ”

Không nhất thiết. Frontend có thể là SPA, session hết hạn, robot chỉ thấy trang login, hoặc scope exclude quá rộng. Hãy đối chiếu **endpoint inventory và network trace** trong môi trường thử để kiểm tra những route mà HTML spider không thấy.

### 15.2. “Spider đã đi tới `/orders`, tức là đã kiểm tra chức năng đơn hàng”

Không đủ. Nó có thể nhận `302` về login hoặc `200` từ HTML shell không chứa dữ liệu. Cần xác minh **response, authentication, route pattern và request API**. Sau discovery, vẫn phải kiểm tra input, phân quyền và trạng thái dữ liệu.

### 15.3. “Không có alert nghĩa là không có lỗ hổng”

Sai. Crawler không chạy mọi luồng, không thử mọi vai trò, không tự đánh giá business authorization và không thể bảo đảm phát hiện mọi lỗ hổng. DAST scan cũng có thể bỏ sót những endpoint chưa được khám phá. **Không có phát hiện** chỉ mô tả kết quả trong **phạm vi scan** đã ghi lại.

### 15.4. “Crawl không đổi dữ liệu nên luôn an toàn”

Không thể mặc định. Endpoint GET có thể có side effect do thiết kế sai, và crawler có thể xử lý form theo cấu hình. Đảm bảo môi trường **staging cô lập, fixture tổng hợp, endpoint loại trừ, ngân sách và khả năng reset** trước khi chạy.

### 15.5. “Thêm nhiều seed URL luôn tốt hơn”

Seed nhiều có thể tăng coverage nhưng cũng có thể tạo truy vấn trùng, đi vào vùng ngoài scope hoặc gây tải. Seed nên xuất phát từ **inventory được quản lý**, phân loại theo role và tầm quan trọng. Đo hiệu quả bằng coverage theo danh mục, không chỉ bằng tổng URL được gửi.

## 16. Bài thực hành: đọc kết quả khám phá và chọn bước tiếp theo

Một nhóm chạy traditional spider với seed `https://staging.example.test/` và không có session. Kết quả:

```text
/                  200 text/html
/products          200 text/html
/products/sku-001  200 text/html
/help              200 text/html
/login             200 text/html
/orders            302 Location: /login
/app               200 text/html (chỉ có <div id="app">)
```

Inventory được phê duyệt cho đợt kiểm thử:

```text
GET  /products
GET  /products/{sku}
GET  /help
GET  /orders
GET  /orders/{id}
GET  /api/orders
POST /api/cart/items
```

### 16.1. Nhiệm vụ

1. Chỉ ra các route chắc chắn có **bằng chứng HTTP phản hồi thành công**, route bị redirect và các route **chưa có bằng chứng** trong kết quả spider.
2. Phân biệt `/orders` có mặt trong danh sách URL với việc **đã crawl nội dung đơn hàng**.
3. Giải thích tại sao `/app` trả `200` nhưng không chứng minh đã khám phá các API do JavaScript gọi.
4. Đề xuất thứ tự bổ sung: context có tài khoản tổng hợp, API/OpenAPI inventory, browser crawling hay integration test.
5. Chọn một tiêu chí `CRAWL-*` và thiết kế oracle PASS/FAIL/BLOCKED, chỉ rõ điều kiện mà spider chưa đáp ứng.
6. Đề xuất cách đo coverage theo **route pattern + method** và lưu bằng chứng mà không tiết lộ session token.
7. Nêu lý do không nên dùng kết quả này để kết luận lỗi phân quyền hoặc SQL Injection đã được kiểm tra đầy đủ.

### 16.2. Gợi ý lời giải

- `/products`, `/products/sku-001` và `/help` đã có bằng chứng phản hồi `200` trong scope. `/orders` mới có bằng chứng redirect khi chưa có session; không được tính là đã kiểm tra nội dung sau login.
- `/orders/{id}` và `/api/orders` chưa xuất hiện trong kết quả. `POST /api/cart/items` cần test API theo hợp đồng/phương thức; traditional spider không bảo đảm tự khám phá và gọi đúng phương thức này.
- Với SPA tại `/app`, bổ sung browser crawler/E2E workflow và OpenAPI, nhưng vẫn cần kiểm tra quyền/tenant bằng test có role rõ ràng.
- Tạo account A/B và đơn hàng tổng hợp, kiểm tra GET của owner, GET thiếu session và GET cross-owner; **đừng dùng chức năng xóa/sửa dữ liệu thật** để thử.
- Lưu danh sách seed, context, request/status/redirect đã redact, route inventory, ngân sách và lý do các route còn thiếu. Không ghi `PASS` nếu test chưa có dữ liệu hoặc không chạy được.

## 17. Checklist trước và sau traditional crawl

- [ ] Đã xác nhận mục tiêu là **staging/test** thuộc phạm vi được phép, không phải production hoặc hệ thống của bên thứ ba.
- [ ] Có seed URL, allowed/excluded host/path và ngân sách request/depth/time rõ ràng.
- [ ] Đã rà soát endpoint có tác dụng phụ, kể cả GET, và quy tắc gửi form.
- [ ] Có tài khoản test, session hợp lệ và fixture tổng hợp nếu cần khám phá vùng đăng nhập.
- [ ] Đã phân biệt crawl HTML truyền thống với browser/AJAX crawling cho SPA.
- [ ] Đã chuẩn hóa URL hợp lý, không loại bỏ bừa query parameter có ý nghĩa.
- [ ] Có giới hạn crawl traps, redirect loops, search và phân trang vô hạn.
- [ ] Đã theo dõi status, redirect, `401/403` và thời điểm session hết hạn.
- [ ] Có endpoint inventory theo method + route pattern, không chỉ đếm URL tuyệt đối.
- [ ] Các route chưa được spider thấy đã có hướng bổ sung: OpenAPI, seed hoặc browser/test workflow.
- [ ] Không suy ra “không có lỗ hổng” từ “không có finding” hoặc từ việc spider hoàn tất.
- [ ] Báo cáo và log đã che cookie, token, PII; artifact có giới hạn quyền và thời gian lưu.
- [ ] CI phản ánh `BLOCKED/INCOMPLETE` khi tool, mạng hoặc auth không hoạt động.
- [ ] Có bước triage, test bảo mật riêng và quyết định phát hành với bằng chứng.

## 18. Tổng kết

**Crawler truyền thống** khám phá bề mặt web bằng cách tải các tài liệu trong phạm vi được phép, phân tích liên kết/biểu mẫu/redirect và lần theo các URL mới qua hàng đợi có kiểm soát. Nó phát huy hiệu quả với HTML server-rendered và điều hướng rõ ràng, nhưng có thể bỏ sót SPA, endpoint không liên kết, trạng thái sau đăng nhập và các route cần thao tác UI hoặc workflow đặc biệt.

Trong **DEVSECOPS_SAST_DAST**, hãy coi kết quả ZAP Spider là **bản đồ khám phá có giới hạn**, không phải lời chứng nhận bảo mật. Kết hợp nó với inventory, **SAST Semgrep/CodeQL**, browser/API workflow và các phép kiểm thử DAST có mục tiêu; quản lý scope, session, ngân sách, dữ liệu tổng hợp và bằng chứng CI/CD. Cách tiếp cận này giúp phát hiện khoảng trống coverage sớm, giảm cảnh báo sai và ưu tiên kiểm chứng những phần ứng dụng thực sự quan trọng.
