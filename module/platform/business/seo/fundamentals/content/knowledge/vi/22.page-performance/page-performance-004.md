# Phân tích thời gian phản hồi máy chủ và đường hiển thị nội dung chính

Trong chương **Hiệu năng trang**, bài học này hướng dẫn phân tích thời gian từ lúc trình duyệt bắt đầu điều hướng đến khi nhận được byte đầu tiên từ máy chủ, sau đó lần theo các bước trình duyệt cần thực hiện để hiển thị nội dung chính. Hai phần này liên quan chặt chẽ: máy chủ phản hồi chậm có thể trì hoãn mọi tài nguyên phụ thuộc vào HTML, còn CSS, JavaScript, font và ảnh được phát hiện hoặc tải muộn có thể khiến nội dung chính xuất hiện chậm dù TTFB tốt.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Trong phạm vi này, cần tách thời gian phản hồi máy chủ khỏi thời gian hiển thị nội dung, xác định tài nguyên nào nằm trên đường quan trọng, rồi kiểm tra bằng waterfall, dữ liệu trình duyệt và dữ liệu người dùng thật. Tối ưu đúng nguyên nhân giúp crawler nhận được HTML ổn định, người dùng nhìn thấy nội dung sớm và website duy trì trải nghiệm tốt.

Sau bài học, bạn có thể:

- Giải thích TTFB và các thành phần tạo nên thời gian đến byte đầu tiên.
- Phân biệt độ trễ mạng, kết nối, xử lý ở CDN/edge và xử lý tại origin.
- Đọc waterfall để xác định request nào trì hoãn HTML hoặc nội dung chính.
- Mô tả critical rendering path từ HTML, DOM, CSSOM, JavaScript đến layout và paint.
- Nhận diện CSS, JavaScript, font và ảnh LCP có thể làm chậm hiển thị.
- Phân biệt SSR, SSG và CSR trong quá trình cung cấp HTML.
- Dùng Navigation Timing, Resource Timing, `curl`, DevTools và `Server-Timing` để thu thập bằng chứng.
- Phân biệt dữ liệu lab với dữ liệu field và hiểu mối liên hệ với Core Web Vitals.
- Xây dựng quy trình chẩn đoán từ TTFB đến LCP và ưu tiên sửa theo nguyên nhân.

## 1. Hai câu hỏi khác nhau: máy chủ phản hồi nhanh không và nội dung hiện ra nhanh không?

Khi mở một trang, người dùng không chỉ chờ máy chủ trả lời. Trình duyệt còn phải nhận HTML, tìm tài nguyên, tải CSS/JavaScript/font/ảnh, xây dựng cấu trúc trang, tính toán bố cục và vẽ nội dung lên màn hình.

| Khái niệm | Câu hỏi | Ví dụ vấn đề |
|---|---|---|
| Thời gian phản hồi máy chủ/TTFB | Từ lúc điều hướng đến khi nhận byte đầu tiên mất bao lâu? | DNS chậm, kết nối TLS chậm, CDN MISS, backend hoặc database xử lý lâu |
| Critical rendering path | Trình duyệt cần hoàn thành những bước nào trước khi vẽ nội dung? | CSS chặn render, JavaScript chặn parser, font hoặc ảnh LCP tải muộn |
| LCP | Phần tử nội dung lớn nhất trong viewport đầu tiên xuất hiện khi nào? | Ảnh hero được phát hiện muộn, HTML đến chậm hoặc CSS/JS trì hoãn hiển thị |

TTFB tốt không bảo đảm LCP tốt. TTFB cao thường làm các bước sau bắt đầu muộn, nhưng LCP còn phụ thuộc khả năng phát hiện tài nguyên, thứ tự ưu tiên, thời gian tải và render.

## 2. Hiểu TTFB và hành trình của một request

TTFB (Time to First Byte) là thời gian từ khi bắt đầu điều hướng hoặc gửi request đến khi trình duyệt nhận byte đầu tiên của response. Tùy công cụ, cách tính có thể bao gồm các giai đoạn điều hướng và kết nối khác nhau; khi so sánh cần dùng cùng một định nghĩa.

### 2.1. Các giai đoạn trước khi nhận byte đầu tiên

Một lần điều hướng mới có thể gồm:

1. **Redirect:** trình duyệt xử lý các lần chuyển hướng trước URL cuối.
2. **DNS lookup:** phân giải hostname thành địa chỉ IP nếu chưa có kết quả phù hợp trong cache.
3. **Connection:** thiết lập kết nối TCP hoặc giao thức truyền tải tương ứng.
4. **TLS negotiation:** thương lượng mã hóa HTTPS khi cần thiết.
5. **Request:** gửi HTTP request đến CDN, proxy hoặc origin.
6. **Server processing:** edge/origin xử lý request, đọc cache, chạy ứng dụng, truy vấn dữ liệu và tạo response.
7. **Response start:** byte đầu tiên của response đến trình duyệt.

Không phải lần tải nào cũng trải qua đầy đủ các bước. Kết nối có thể được tái sử dụng, DNS có thể đã cache, CDN có thể trả HIT và HTTP/2 hoặc HTTP/3 có thể thay đổi cách quản lý kết nối.

### 2.2. Sơ đồ tổng quát

```mermaid
flowchart TD
    A[Bắt đầu điều hướng] --> B[Redirect nếu có]
    B --> C[DNS lookup]
    C --> D[Thiết lập kết nối]
    D --> E[TLS nếu dùng HTTPS]
    E --> F[Gửi HTTP request]
    F --> G[CDN/edge kiểm tra cache]
    G --> H{Có cache phù hợp?}
    H -->|Có| I[Edge chuẩn bị response]
    H -->|Không| J[Origin xử lý ứng dụng và dữ liệu]
    J --> K[Response từ origin]
    K --> I
    I --> L[Byte đầu tiên đến trình duyệt - TTFB]
    L --> M[Nhận HTML và bắt đầu phân tích]
```

### 2.3. TTFB không đồng nghĩa với thời gian xử lý backend

TTFB là số đo đầu-cuối từ phía client. Nó có thể bao gồm:

- Độ trễ giữa người dùng và edge/origin.
- DNS, connection và TLS nếu cần thiết.
- Thời gian request đi qua proxy/CDN.
- Thời gian hàng đợi và xử lý tại server.
- Thời gian response đầu tiên quay về client.

Do đó, không thể lấy TTFB rồi kết luận toàn bộ thời gian đó là thời gian chạy code backend. Để tách phần xử lý ứng dụng, cần thêm log phía server, tracing, APM hoặc header `Server-Timing`.

### 2.4. Độ trễ mạng và vị trí người dùng

Người dùng ở xa origin có thể có TTFB cao hơn dù backend xử lý nhanh. CDN có thể giảm khoảng cách bằng cách phục vụ cache từ edge, nhưng request cache MISS vẫn có thể phải đi xa đến origin.

Khi phân tích, cần ghi nhận vị trí, mạng, giao thức, trạng thái cache và loại thiết bị. Không so sánh một lần đo từ máy văn phòng với một lần đo từ quốc gia khác rồi quy toàn bộ chênh lệch cho backend.

## 3. Đo TTFB bằng Navigation Timing

Trình duyệt cung cấp Navigation Timing API để xem các mốc của lần điều hướng chính.

### 3.1. Đọc các mốc chính

```javascript
const [navigation] = performance.getEntriesByType('navigation');

if (navigation) {
  const ttfb = navigation.responseStart - navigation.startTime;
  const requestToFirstByte = navigation.responseStart - navigation.requestStart;

  console.table({
    redirectTime: navigation.redirectEnd - navigation.redirectStart,
    dnsTime: navigation.domainLookupEnd - navigation.domainLookupStart,
    connectTime: navigation.connectEnd - navigation.connectStart,
    tlsTime: navigation.secureConnectionStart > 0
      ? navigation.connectEnd - navigation.secureConnectionStart
      : 0,
    requestToFirstByte,
    ttfb
  });
}
```

Các giá trị trên tính bằng mili giây. `responseStart - startTime` là cách tính TTFB phổ biến từ Navigation Timing; `responseStart - requestStart` chỉ là khoảng từ lúc bắt đầu gửi request đến byte đầu tiên. Khoảng này vẫn chứa độ trễ mạng và các lớp trung gian, không phải phép đo backend thuần túy.

### 3.2. Lưu ý khi đọc timing

- Một số trường có thể bằng 0 hoặc rất nhỏ khi kết nối được tái sử dụng, DNS đã cache hoặc request đi qua service worker.
- Với redirect, cần xem cả `redirectStart` và `redirectEnd`; nhiều redirect có thể tăng thời gian điều hướng.
- TLS time không có ý nghĩa nếu không thiết lập TLS mới trong lần điều hướng đó.
- Thời gian giữa các mốc có thể bị ảnh hưởng bởi cache trình duyệt và cơ chế đo.
- Với tài nguyên cross-origin, Resource Timing có thể bị giới hạn nếu server không gửi `Timing-Allow-Origin` phù hợp.

### 3.3. Thu thập dữ liệu thực tế

Có thể gửi các chỉ số về hệ thống RUM (Real User Monitoring) cùng các chiều như:

- Loại trang và template.
- Quốc gia hoặc vùng ở mức tổng hợp phù hợp quyền riêng tư.
- Thiết bị và loại kết nối nếu có dữ liệu đáng tin cậy.
- Trình duyệt và phiên bản.
- Cache status hoặc edge POP nếu được cung cấp an toàn.
- Thời điểm và phiên bản release.

Không thu thập dữ liệu định danh hoặc thông tin nhạy cảm không cần thiết. Dùng mẫu đủ lớn và phân vị phù hợp thay vì chỉ xem trung bình.

## 4. Đánh giá TTFB: cần xem phân phối, không chỉ một lần đo

TTFB phụ thuộc vị trí, mạng, cache, tải hệ thống và tình trạng kết nối. Một giá trị duy nhất không mô tả được trải nghiệm của mọi người dùng.

### 4.1. Mốc tham khảo

Hướng dẫn hiệu năng web thường xem TTFB khoảng **0,8 giây trở xuống** là tốt; khoảng **0,8 đến 1,8 giây** cần cải thiện; trên **1,8 giây** là chậm. Đây là ngưỡng chẩn đoán thực hành, không phải Core Web Vital và không phải cam kết xếp hạng của Google.

TTFB không phải một trong ba Core Web Vitals. Ba chỉ số Core Web Vitals hiện gồm:

- **LCP:** tốt khi không quá 2,5 giây.
- **INP:** tốt khi không quá 200 mili giây.
- **CLS:** tốt khi không quá 0,1.

Các ngưỡng Core Web Vitals được đánh giá ở phân vị thứ 75 của lượt truy cập, thường xem riêng mobile và desktop. TTFB giúp giải thích một phần nguyên nhân phía trước LCP.

### 4.2. Dùng median và percentile

Nên xem p50, p75 và p95:

- **p50:** trải nghiệm của lượt truy cập ở giữa phân phối.
- **p75:** giúp đánh giá nhóm người dùng chậm hơn theo cách thường dùng trong báo cáo trải nghiệm.
- **p95:** cho thấy đuôi chậm và các trường hợp xấu.

Ví dụ, p50 TTFB tốt nhưng p95 rất cao có thể chỉ ra một số vùng, edge hoặc request backend có vấn đề. Không nên chỉ tối ưu trung bình nếu một nhóm người dùng lớn vẫn gặp chậm.

### 4.3. Phân nhóm trước khi kết luận

Phân tích theo:

- Template: trang chủ, danh mục, sản phẩm, bài viết.
- Vị trí: quốc gia, vùng hoặc nhóm edge.
- Thiết bị: mobile và desktop.
- Cache: HIT, MISS, BYPASS hoặc trạng thái tương đương.
- Trạng thái HTTP: 2xx, redirect, 4xx, 5xx.
- Release: trước và sau khi triển khai.

Một trang có TTFB cao chỉ trên cache MISS thường cần điều tra origin; TTFB cao cả trên HIT có thể liên quan edge, mạng, kết nối hoặc chính sách CDN.

## 5. Tách TTFB của CDN/edge và origin

Khi website dùng CDN, cần biết request được trả từ đâu.

### 5.1. Cache HIT

Nếu edge trả cache HIT, thời gian phản hồi thường không cần chạy toàn bộ ứng dụng ở origin. TTFB lúc này có thể chịu ảnh hưởng bởi:

- Khoảng cách mạng đến edge.
- Tình trạng edge và hàng đợi.
- TLS và giao thức.
- Cache lookup và các rule tại edge.
- Các dịch vụ worker hoặc function chạy trước khi trả response.

### 5.2. Cache MISS hoặc BYPASS

Request có thể cần đến origin, nơi xử lý:

- Xác thực và routing.
- Chạy code ứng dụng.
- Truy vấn database hoặc search service.
- Gọi API nội bộ/bên thứ ba.
- Render HTML phía server.
- Tạo response và nén nội dung.

Nếu các bước này tuần tự và chậm, TTFB tăng. Truy vấn database thiếu index, gọi API tuần tự hoặc tạo HTML quá lớn đều có thể góp phần.

### 5.3. Đối chiếu bằng `Server-Timing`

Server có thể cung cấp timing chi tiết trong response header:

```http
Server-Timing: app;dur=120, db;dur=48, cache;desc="MISS"
```

Ví dụ này cho biết server báo ứng dụng mất 120 ms và phần database được đo là 48 ms; giá trị cụ thể phụ thuộc cách instrumentation. Không phải mọi hệ thống đều gửi header này, và nó chỉ phản ánh những đoạn mà đội kỹ thuật đã đo.

Không đưa thông tin nội bộ nhạy cảm như tên host riêng, câu truy vấn hoặc dữ liệu định danh vào `Server-Timing` công khai.

### 5.4. Tối ưu theo nguyên nhân

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| TTFB cao ở mọi URL và mọi vùng | Origin quá tải hoặc xử lý chung chậm | CPU, memory, queue, database, tracing |
| TTFB cao chủ yếu ở cache MISS | Backend, database hoặc origin path chậm | So sánh HIT/MISS, APM, truy vấn và API |
| TTFB cao ở một số vùng | Khoảng cách origin, định tuyến hoặc edge POP | Probe đa vùng, CDN logs, DNS và route |
| TTFB cao sau redirect | Redirect chain hoặc logic điều hướng chậm | Kiểm tra từng response `Location` và số hop |
| TTFB tăng sau deploy | Thay đổi ứng dụng, middleware hoặc truy vấn | So sánh release, trace và log lỗi |
| HIT nhưng TTFB vẫn cao | Edge, TLS, worker hoặc mạng | Kiểm tra timing edge và client network |

## 6. Critical rendering path là gì?

Critical rendering path (đường hiển thị quan trọng) là chuỗi bước trình duyệt cần hoàn thành để chuyển HTML, CSS và tài nguyên thành nội dung có thể hiển thị.

### 6.1. Các bước chính

1. Nhận byte HTML đầu tiên và tiếp tục tải HTML.
2. Parser đọc HTML và tạo DOM.
3. Trình duyệt phát hiện tài nguyên liên quan như CSS, JavaScript, ảnh và font.
4. CSS được tải và phân tích để tạo CSSOM.
5. DOM và CSSOM kết hợp để tạo render tree cho phần tử cần hiển thị.
6. Trình duyệt tính layout, xác định kích thước và vị trí.
7. Trình duyệt paint và composite các layer lên màn hình.

JavaScript có thể thay đổi DOM/CSSOM và ảnh hưởng đến thứ tự các bước. Một số script chặn parser; CSS có thể chặn render và trong một số trường hợp trì hoãn thực thi script.

### 6.2. Sơ đồ critical rendering path

```mermaid
flowchart TD
    A[HTML response] --> B[HTML parser]
    B --> C[DOM]
    B --> D[Phát hiện CSS, JS, ảnh, font]
    D --> E[Tải và phân tích CSS]
    E --> F[CSSOM]
    C --> G[DOM + CSSOM]
    F --> G
    G --> H[Render tree]
    H --> I[Layout]
    I --> J[Paint]
    J --> K[Composite và hiển thị]
    D --> L[JavaScript]
    L -->|Có thể thay đổi DOM/CSSOM| C
```

Đây là mô hình đơn giản để hiểu phụ thuộc. Trình duyệt thực tế có thể tải tài nguyên song song, dùng preload scanner, chia nhỏ công việc và cập nhật render tree nhiều lần.

### 6.3. DOM và CSSOM

- **DOM:** cấu trúc tài liệu được tạo từ HTML.
- **CSSOM:** cấu trúc quy tắc CSS sau khi tải và phân tích stylesheet.
- **Render tree:** tập phần tử cần vẽ cùng thông tin style đã tính toán.
- **Layout:** tính vị trí và kích thước phần tử.
- **Paint:** vẽ nội dung, đường viền, màu, hình ảnh và hiệu ứng.
- **Composite:** ghép các layer để tạo khung hình cuối.

Không phải mọi node DOM đều xuất hiện trong render tree. Phần tử `display: none` hoặc không hiển thị có thể không được vẽ.

## 7. Tài nguyên chặn hiển thị và chặn parser

### 7.1. CSS có thể chặn render

Stylesheet trong `<head>` thường được xem là tài nguyên quan trọng vì trình duyệt cần CSSOM để vẽ trang đúng. Một file CSS lớn hoặc nhiều stylesheet nối tiếp có thể trì hoãn lần paint đầu.

Ví dụ:

```html
<head>
  <link rel="stylesheet" href="/assets/site.css">
  <link rel="stylesheet" href="/assets/product.css">
</head>
```

Hướng tối ưu:

- Loại bỏ CSS không dùng.
- Chia CSS theo route hoặc template khi phù hợp.
- Giảm kích thước và số request không cần thiết.
- Đưa critical CSS cần cho phần đầu trang vào sớm khi có lợi.
- Trì hoãn stylesheet không quan trọng bằng cách triển khai đã kiểm thử.
- Tránh tạo flash nội dung không style hoặc layout shift lớn.

Không nên inline toàn bộ CSS vào HTML. Critical CSS quá lớn làm tăng response size và có thể trì hoãn việc nhận HTML.

### 7.2. JavaScript cổ điển có thể chặn HTML parser

Một script classic không có `async` hoặc `defer` khi được parser gặp có thể làm parser tạm dừng để tải và thực thi script.

```html
<script src="/assets/app.js"></script>
```

Nếu script lớn hoặc phụ thuộc nhiều module, HTML phía sau có thể được phân tích muộn.

### 7.3. `defer`, `async` và module

```html
<script src="/assets/app.js" defer></script>
<script src="/assets/analytics.js" async></script>
<script type="module" src="/assets/main.js"></script>
```

- `defer` tải song song với HTML parsing và thực thi sau khi HTML parse xong, giữ thứ tự tương đối giữa các script defer.
- `async` tải song song và thực thi ngay khi sẵn sàng; thứ tự thực thi không được bảo đảm. Phù hợp với script độc lập.
- Script `type="module"` mặc định được defer; module graph và import vẫn cần tải.

Không thêm `async` cho các script phụ thuộc thứ tự hoặc phụ thuộc DOM chưa tồn tại. Kiểm tra console và hành vi sau khi đổi thuộc tính.

### 7.4. JavaScript nặng sau khi tải

Ngay cả khi script không chặn parser, thực thi JavaScript lớn có thể chiếm main thread, trì hoãn tương tác và cập nhật giao diện. Tách bundle, code splitting, giảm third-party scripts và tránh công việc đồng bộ dài giúp cải thiện INP và cảm giác phản hồi.

## 8. Phát hiện và ưu tiên tài nguyên LCP

LCP (Largest Contentful Paint) đo thời điểm phần tử nội dung lớn nhất trong viewport đầu tiên được vẽ. Phần tử này thường là ảnh hero, ảnh sản phẩm hoặc khối văn bản lớn.

### 8.1. Các thành phần thời gian của LCP

Có thể phân tích LCP thành bốn phần:

1. **TTFB:** thời gian đến byte đầu tiên của HTML.
2. **Resource load delay:** khoảng từ TTFB đến khi trình duyệt bắt đầu tải tài nguyên LCP, nếu LCP phụ thuộc tài nguyên.
3. **Resource load duration:** thời gian tải tài nguyên LCP.
4. **Element render delay:** khoảng từ khi tài nguyên tải xong đến khi phần tử được vẽ.

Với LCP là khối văn bản không phụ thuộc ảnh riêng, các phần thời gian tài nguyên có thể không áp dụng giống trường hợp ảnh. Phân tích cần dựa vào loại phần tử LCP thực tế.

### 8.2. Tài nguyên LCP cần được phát hiện sớm

Nếu ảnh LCP chỉ được phát hiện sau khi JavaScript chạy hoặc nằm trong CSS background sâu, trình duyệt có thể bắt đầu tải muộn.

Ưu tiên:

- Đưa ảnh LCP vào HTML bằng `<img>` khi phù hợp.
- Không lazy-load ảnh LCP.
- Dùng `srcset` và `sizes` để tải kích thước phù hợp.
- Cân nhắc `fetchpriority="high"` cho ảnh LCP.
- Chỉ preload khi tài nguyên thật sự quan trọng và chưa được phát hiện sớm.

Ví dụ:

```html
<img
  src="/images/hero.webp"
  srcset="/images/hero-800.webp 800w, /images/hero-1400.webp 1400w"
  sizes="(max-width: 700px) 100vw, 1200px"
  width="1400"
  height="900"
  alt="Sản phẩm chính"
  fetchpriority="high"
>
```

### 8.3. Preload tài nguyên quan trọng

Ví dụ preload font cần thiết cho nội dung đầu trang:

```html
<link
  rel="preload"
  href="/fonts/site-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin
>
```

Preload giúp trình duyệt phát hiện sớm tài nguyên chưa dễ tìm trong HTML, nhưng dùng quá nhiều preload có thể tranh băng thông với ảnh LCP và CSS. Preload phải khớp URL, loại tài nguyên và thuộc tính CORS với request thực tế để tránh tải trùng.

### 8.4. Font và hiển thị văn bản

Font web có thể làm chậm việc hiển thị văn bản hoặc gây đổi layout. Cân nhắc:

- Chỉ tải các font weight thực sự dùng.
- Dùng subset theo bộ ký tự nếu phù hợp.
- Dùng `font-display: swap` hoặc chính sách phù hợp để tránh văn bản bị ẩn quá lâu.
- Preload chỉ font quan trọng ở đầu trang.
- Chọn fallback font có kích thước gần để giảm layout shift.

### 8.5. Không ưu tiên tất cả tài nguyên

Nếu mọi ảnh, script và font đều được preload hoặc đặt ưu tiên cao, trình duyệt không còn khả năng tập trung băng thông vào tài nguyên quan trọng nhất. Ưu tiên phải dựa trên vai trò trong viewport và đường hiển thị.

## 9. SSR, SSG và CSR ảnh hưởng thế nào?

Kiến trúc render quyết định nội dung nào có sẵn trong response HTML và phần nào phụ thuộc JavaScript phía client.

### 9.1. Server-Side Rendering (SSR)

Server tạo HTML cho request và trả về trình duyệt. Lợi ích:

- Nội dung chính có thể xuất hiện trong HTML ban đầu.
- Crawler dễ phát hiện văn bản và liên kết mà không cần chờ toàn bộ ứng dụng chạy.
- Có thể giảm thời gian đến nội dung có ý nghĩa nếu server tối ưu tốt.

Hạn chế:

- TTFB có thể tăng nếu render server nặng hoặc gọi nhiều dịch vụ tuần tự.
- Server cần tài nguyên để render theo request.
- HTML lớn có thể tăng truyền tải và parse.

SSR không tự động nhanh. Cần tối ưu truy vấn, cache, streaming và dữ liệu cần thiết cho lần render đầu.

### 9.2. Static Site Generation (SSG)

SSG tạo HTML trước khi có request, thường trong build hoặc revalidation. Lợi ích:

- Có thể giảm công việc xử lý tại request time.
- Dễ cache ở CDN.
- Nội dung HTML ban đầu có thể đầy đủ và ổn định.

Hạn chế:

- Nội dung động cần cơ chế cập nhật hoặc revalidation.
- Build lớn có thể tốn thời gian.
- Dữ liệu realtime không phù hợp với static hoàn toàn.

### 9.3. Client-Side Rendering (CSR)

Server trả HTML khung và JavaScript; trình duyệt chạy script, gọi API và dựng nội dung.

Rủi ro:

- Nội dung chính có thể không có trong HTML ban đầu.
- JavaScript bundle lớn làm tăng thời gian tải và thực thi.
- API chậm trì hoãn nội dung.
- Lỗi runtime hoặc hydration có thể làm trang thiếu nội dung.

Google có thể render JavaScript, nhưng quá trình này có thể khác thời điểm và điều kiện so với trình duyệt người dùng. Nội dung quan trọng nên có phương án render ổn định và được kiểm tra bằng rendered HTML.

### 9.4. Hydration

Hydration gắn hành vi JavaScript vào HTML đã được render trước. HTML có thể hiển thị trước khi hydration hoàn tất, nhưng script nặng có thể làm main thread bận và trì hoãn tương tác. Kiểm tra riêng thời điểm nội dung xuất hiện và thời điểm điều khiển hoạt động; chúng không phải cùng một mốc.

## 10. Đọc waterfall để tìm nút thắt

Waterfall trong DevTools Network hoặc công cụ kiểm thử cho biết request bắt đầu khi nào, kéo dài bao lâu và phụ thuộc vào tài nguyên nào.

### 10.1. Các thông tin cần quan sát

- Document request và TTFB.
- Redirect chain.
- DNS, connection và TLS nếu công cụ hiển thị.
- CSS và JavaScript chặn hoặc trì hoãn render.
- Ảnh LCP và thời điểm bắt đầu tải.
- Font và các request có priority cao.
- API được gọi trước khi nội dung chính xuất hiện.
- Third-party scripts và request kéo dài.
- Request trùng lặp, retry hoặc thất bại.

### 10.2. Đọc thứ tự request

Nếu document response chậm, các tài nguyên chỉ được phát hiện từ HTML sẽ bắt đầu muộn. Nếu HTML nhanh nhưng ảnh LCP bắt đầu tải muộn, hãy kiểm tra ảnh có nằm trong HTML hay chỉ được thêm sau JavaScript/CSS. Nếu ảnh tải xong sớm nhưng LCP vẫn muộn, kiểm tra CSS, font, layout và main-thread work.

### 10.3. Tách critical và non-critical

Critical resources là tài nguyên cần để hiển thị nội dung quan trọng ở đầu trang. Non-critical resources có thể tải sau:

- CSS cho phần nội dung phía dưới.
- Ảnh dưới viewport.
- Widget bên thứ ba không cần ngay.
- Script analytics không ảnh hưởng nội dung.
- Video chưa được người dùng phát.

Không trì hoãn tài nguyên chỉ vì nó là JavaScript hoặc ảnh. Hãy xem vai trò thực tế đối với nội dung và chức năng đầu trang.

## 11. Đo lab và dữ liệu người dùng thật

Hai loại dữ liệu bổ sung cho nhau.

### 11.1. Lab data

Lab test chạy trong môi trường kiểm soát, ví dụ Lighthouse hoặc Chrome DevTools.

Ưu điểm:

- Có thể lặp lại với cùng cấu hình.
- Cho waterfall, trace và gợi ý kỹ thuật.
- Hữu ích khi thử nghiệm trước/sau thay đổi.

Giới hạn:

- Không đại diện toàn bộ thiết bị, mạng và vị trí.
- Có thể khác với dữ liệu cache, cookie và tương tác thực tế.
- Một lần chạy chịu ảnh hưởng tải máy, mạng và biến động dịch vụ.

### 11.2. Field data/RUM

Field data phản ánh trải nghiệm thực tế của người dùng. Nguồn có thể gồm Chrome UX Report (CrUX) hoặc hệ thống RUM của website.

Ưu điểm:

- Phản ánh thiết bị và mạng thật.
- Cho thấy phân phối và nhóm người dùng gặp vấn đề.
- Hữu ích để đánh giá tác động sau release.

Giới hạn:

- Có độ trễ và yêu cầu đủ lượng dữ liệu.
- Khó tái tạo chính xác một request lỗi.
- CrUX là dữ liệu tổng hợp, không phải log chi tiết từng người dùng.

### 11.3. Kết hợp hai nguồn

1. Dùng field data để xác định URL/template và nhóm người dùng có vấn đề.
2. Dùng lab test để tái tạo và đọc waterfall.
3. Dùng RUM/APM/log để tách mạng, edge và backend.
4. Sửa nguyên nhân và chạy lab test lại.
5. Theo dõi field data sau khi có đủ lượt truy cập và thời gian xử lý.

Không coi điểm Lighthouse là kết quả duy nhất. Điểm số lab có thể tăng nhưng trải nghiệm thực tế chưa cải thiện nếu nhóm người dùng chính vẫn gặp mạng hoặc backend chậm.

## 12. Công cụ và lệnh kiểm tra

### 12.1. Đo thời gian bằng curl

```bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}s\nconnect=%{time_connect}s\ntls=%{time_appconnect}s\npretransfer=%{time_pretransfer}s\nttfb=%{time_starttransfer}s\ntotal=%{time_total}s\n' \
  https://www.example.com/
```

Các trường thời gian trong `curl` là thời gian tích lũy kể từ khi bắt đầu transfer, không phải tất cả đều là khoảng riêng biệt. `time_starttransfer` gần với thời gian đến byte đầu tiên từ góc nhìn curl. Lệnh này không tự tách được backend compute time.

Để theo redirect, thêm `-L` nhưng cần lưu ý kết quả timing cuối có thể bao gồm cả các bước redirect. Khi chẩn đoán, hãy kiểm tra từng response và `Location`.

### 12.2. Kiểm tra response header

```bash
curl -sS -D - -o /dev/null https://www.example.com/
```

Quan sát `Cache-Control`, `Age`, `Server-Timing`, `Date`, `Via`, header cache của CDN và status code nếu có.

### 12.3. Dùng Resource Timing

```javascript
const resources = performance.getEntriesByType('resource');

console.table(resources.map((entry) => ({
  name: entry.name,
  initiator: entry.initiatorType,
  start: Math.round(entry.startTime),
  duration: Math.round(entry.duration),
  responseStart: Math.round(entry.responseStart),
  transferSize: entry.transferSize
})));
```

Resource Timing giúp tìm ảnh, CSS, JavaScript, font và API bắt đầu tải khi nào. `transferSize` có thể bằng 0 hoặc bị giới hạn do cache và chính sách cross-origin; không kết luận tài nguyên không tải chỉ từ một trường.

### 12.4. Dùng Chrome DevTools

- **Network:** kiểm tra waterfall, status, priority, cache và timing.
- **Performance:** xem main-thread tasks, layout, paint, LCP marker và long tasks.
- **Coverage:** tìm CSS/JS không được sử dụng trong phiên kiểm thử.
- **Lighthouse:** chạy lab audit trong điều kiện có thể kiểm soát.
- **Rendering/Performance insights:** quan sát layout shift và các vấn đề hiển thị.

### 12.5. Dùng Search Console và CrUX

- PageSpeed Insights cho dữ liệu lab và field nếu có.
- Core Web Vitals report để xem nhóm URL cần cải thiện.
- URL Inspection để kiểm tra HTML đã render và khả năng truy cập.
- CrUX dashboard/API khi cần phân tích dữ liệu trải nghiệm tổng hợp.

## 13. Quy trình chẩn đoán từ TTFB đến nội dung chính

### Bước 1: Xác định URL và phần tử LCP

Chọn URL đại diện theo template và thiết bị. Ghi phần tử LCP là ảnh, text block hay thành phần khác. Không tối ưu chung chung khi chưa biết phần tử nào đang quyết định LCP.

### Bước 2: Đo TTFB trong cùng điều kiện

Đo từ nhiều lần chạy và nhiều vị trí phù hợp. Ghi status, redirect, protocol, cache status, thiết bị và mạng. Dùng p50/p75/p95 nếu có RUM.

### Bước 3: Tách edge và origin

So sánh cache HIT/MISS, `Server-Timing`, APM và log. Xác định thời gian tăng nằm ở DNS/connection, edge, origin, database hay API.

### Bước 4: Đọc waterfall document

Kiểm tra document request bắt đầu/kết thúc khi nào, có redirect hay không, HTML có được stream sớm không và kích thước response ra sao.

### Bước 5: Xác định tài nguyên chặn render

Kiểm tra CSS trong head, script classic, module, font và third-party scripts. Xác định tài nguyên nào thực sự nằm trên critical path.

### Bước 6: Kiểm tra thời điểm phát hiện LCP

Nếu LCP là ảnh, xem request ảnh bắt đầu khi nào. Nếu bắt đầu muộn, kiểm tra ảnh có nằm trong HTML hay chỉ được phát hiện qua CSS/JavaScript. Nếu tải lâu, kiểm tra kích thước, định dạng, CDN và mạng. Nếu tải xong nhưng paint muộn, kiểm tra CSS, font và main thread.

### Bước 7: Đối chiếu HTML ban đầu và rendered DOM

Xác nhận nội dung chính, title, canonical, liên kết và ảnh có thể được phát hiện ổn định. Với CSR, kiểm tra API và JavaScript rendering.

### Bước 8: Chọn thay đổi theo nguyên nhân

Ví dụ:

- TTFB origin cao: tối ưu truy vấn, cache, render server và dependency.
- TTFB edge cao: kiểm tra CDN, TLS, route và cache policy.
- CSS chặn render: giảm CSS, chia route và tối ưu critical CSS.
- JavaScript chặn parser/main thread: dùng `defer`/module phù hợp, code splitting và giảm script.
- Ảnh LCP tải muộn: phát hiện sớm, bỏ lazy-load, dùng `fetchpriority` hoặc preload có chọn lọc.
- Font làm chậm text: giảm font, preload font cần thiết và dùng `font-display` phù hợp.

### Bước 9: Kiểm tra regression

Chạy lại lab test cùng điều kiện, kiểm tra chức năng và theo dõi field data sau release. Đảm bảo thay đổi không làm mất nội dung, gây layout shift hoặc làm hỏng tương tác.

## 14. Ví dụ thực tế: TTFB tốt nhưng LCP vẫn chậm

Một trang sản phẩm có kết quả lab như sau:

| Chỉ số | Kết quả đo minh họa |
|---|---:|
| TTFB | 420 ms |
| FCP | 1,1 s |
| LCP | 4,2 s |
| INP (field) | 180 ms |
| CLS | 0,04 |

Waterfall cho thấy HTML trả nhanh. Tuy nhiên, ảnh hero chỉ được thêm vào DOM sau khi JavaScript chạy, bundle chính mất thời gian tải/thực thi và ảnh bắt đầu tải muộn. Ảnh có dung lượng lớn nên tiếp tục mất thời gian truyền tải.

### 14.1. Chẩn đoán

- TTFB 420 ms không phải nút thắt chính trong lần đo này.
- Resource load delay của ảnh LCP cao vì URL ảnh chưa được phát hiện sớm.
- JavaScript bundle trì hoãn việc tạo phần tử ảnh.
- Resource load duration cao do ảnh lớn.
- CSS/font có thể tiếp tục ảnh hưởng element render delay nếu phần tử chưa thể vẽ.

### 14.2. Hướng xử lý

1. Render thẻ `<img>` của hero trong HTML ban đầu.
2. Không dùng `loading="lazy"` cho ảnh LCP.
3. Dùng ảnh WebP/AVIF và `srcset`/`sizes` phù hợp.
4. Cân nhắc `fetchpriority="high"` cho ảnh LCP.
5. Giảm JavaScript không cần thiết trên đường hiển thị đầu tiên.
6. Tối ưu CSS và font cần cho phần đầu trang.

### 14.3. Xác minh

- Ảnh LCP bắt đầu tải sớm hơn trong waterfall.
- Không có request ảnh trùng do preload và `srcset` không khớp.
- LCP cải thiện trong lab test lặp lại.
- Field data sau đó cho thấy nhóm người dùng thực tế cũng cải thiện.
- Nội dung, accessibility và chức năng trang vẫn đúng.

## 15. Những sai lầm thường gặp

**Coi TTFB là thời gian backend xử lý.** TTFB còn chứa mạng, kết nối, CDN và các lớp trung gian. Dùng tracing hoặc `Server-Timing` để tách phần server.

**Chỉ nhìn một lần đo.** TTFB thay đổi theo vùng, cache, mạng và tải hệ thống. Dùng nhiều lần đo, percentile và phân nhóm.

**TTFB tốt nghĩa là trang nhanh.** CSS, JavaScript, font và ảnh có thể làm LCP chậm dù HTML đến sớm.

**Đưa mọi script sang `async`.** Script phụ thuộc thứ tự hoặc DOM có thể chạy sai. Chọn `defer`, module hoặc async theo quan hệ phụ thuộc.

**Inline toàn bộ CSS để tránh request.** HTML phình to và CSS không cần thiết có thể làm chậm response và parse. Chỉ ưu tiên CSS thực sự quan trọng.

**Preload mọi ảnh/font/script.** Quá nhiều tài nguyên ưu tiên cao tranh băng thông với LCP. Chỉ preload tài nguyên quan trọng chưa được phát hiện sớm.

**Lazy-load ảnh LCP.** Làm ảnh chính bắt đầu tải muộn. Ảnh phía dưới mới là ứng viên lazy loading phổ biến.

**Tối ưu TTFB bằng cache mọi response.** HTML cá nhân hóa hoặc dữ liệu riêng tư có thể bị cache sai. Cần cache policy và cache key phù hợp.

**Chỉ dùng Lighthouse để đánh giá người dùng.** Lab test không đại diện mọi mạng và thiết bị. Đối chiếu CrUX/RUM và nhóm người dùng thực tế.

**Đồng nhất FCP với LCP.** FCP là lần đầu nội dung bất kỳ được vẽ; LCP đo phần tử nội dung lớn nhất trong viewport. Cả hai giúp chẩn đoán nhưng phản ánh mốc khác nhau.

**Bỏ qua HTML ban đầu khi dùng CSR.** Nội dung phụ thuộc hoàn toàn vào JavaScript/API có thể bị trì hoãn hoặc lỗi render. Kiểm tra rendered DOM và cân nhắc SSR/SSG cho nội dung cốt lõi.

## 16. Checklist phân tích TTFB và critical rendering path

### TTFB và server

- [ ] Đã xác định URL, thiết bị, vị trí và điều kiện mạng.
- [ ] Đã đo TTFB qua nhiều lần chạy.
- [ ] Đã kiểm tra redirect, DNS, connection và TLS.
- [ ] Đã phân biệt cache HIT/MISS/BYPASS.
- [ ] Đã so sánh edge với origin khi có thể.
- [ ] Đã dùng APM, log hoặc `Server-Timing` để tách backend.
- [ ] Đã kiểm tra truy vấn database và API phụ thuộc.
- [ ] Đã xem percentile và phân nhóm template/vị trí.

### Critical rendering path

- [ ] Đã xác định phần tử LCP thực tế.
- [ ] Đã kiểm tra HTML ban đầu và thời điểm nhận document.
- [ ] Đã xác định CSS chặn render.
- [ ] Đã kiểm tra script classic, defer, async và module.
- [ ] Đã kiểm tra main-thread tasks và JavaScript bundle.
- [ ] Đã kiểm tra font và thời điểm tải.
- [ ] Đã kiểm tra thời điểm phát hiện/tải ảnh LCP.
- [ ] Đã kiểm tra preload và fetch priority có chọn lọc.
- [ ] Đã kiểm tra layout, paint và CLS.

### Đo lường và xác minh

- [ ] Đã kết hợp lab test với field data/RUM.
- [ ] Đã xem LCP, INP, CLS và các chỉ số chẩn đoán như TTFB/FCP.
- [ ] Đã ghi baseline và phiên bản release.
- [ ] Đã kiểm tra lại chức năng, nội dung và accessibility.
- [ ] Đã theo dõi dữ liệu field sau khi có đủ mẫu.

## 17. Bài tập tự kiểm tra

Một trang danh mục sản phẩm có dữ liệu đo ở môi trường lab:

| Thành phần | Thời gian hoặc quan sát |
|---|---|
| Redirect | 0 ms |
| DNS + connection + TLS | 90 ms |
| TTFB | 1.050 ms |
| HTML parse bắt đầu | Sau khi nhận byte đầu tiên |
| CSS chính | 650 ms, nằm trong head |
| JavaScript classic không defer | 900 ms, xuất hiện trước nội dung danh sách |
| Ảnh LCP | Request bắt đầu sau khi JavaScript render xong, tải 1.300 ms |
| LCP | 4.8 s |

APM cho biết thời gian xử lý ứng dụng phía origin là 620 ms trong lần request mẫu; phần còn lại của TTFB có thể bao gồm mạng và các lớp trung gian. CDN báo MISS ở request đầu tiên. Trang dùng CSR để tạo danh sách và ảnh hero.

**Yêu cầu:**

1. Phân biệt phần thời gian TTFB và phần thời gian sau khi HTML bắt đầu được phân tích.
2. Xác định những nguyên nhân có thể làm TTFB cao.
3. Xác định các yếu tố làm ảnh LCP bắt đầu tải muộn.
4. Đề xuất thứ tự ưu tiên cải thiện mà không làm mất chức năng.
5. Nêu cách đo lại và xác minh kết quả.

**Gợi ý tự đối chiếu:**

- TTFB 1.050 ms bao gồm mạng, kết nối, edge/origin và xử lý request; APM ghi 620 ms xử lý ứng dụng nhưng không nên lấy phép trừ để coi phần còn lại là một thành phần mạng duy nhất nếu chưa có trace đồng bộ.
- CDN MISS khiến request đi đến origin. Kiểm tra truy vấn, cache policy, API và khoảng cách mạng; dùng `Server-Timing`/APM để tách các đoạn xử lý.
- Ảnh LCP chỉ được phát hiện sau JavaScript render nên có resource load delay lớn; JavaScript classic không defer có thể chặn parser và trì hoãn việc tạo nội dung.
- Có thể render HTML danh sách và thẻ ảnh LCP từ server/SSG, dùng `defer` hoặc module cho script phù hợp, tối ưu ảnh và ưu tiên ảnh LCP. CSS chính cần được tối ưu vì nằm trên đường render.
- Đo lại TTFB và waterfall cùng điều kiện; kiểm tra LCP subparts, ảnh bắt đầu tải, HTML/rendered DOM, chức năng lọc/sắp xếp và field data sau release.

### Câu hỏi củng cố

**Câu 1.** TTFB có phải thời gian xử lý thuần túy ở backend không?

**Gợi ý trả lời:** Không. TTFB từ góc nhìn client bao gồm các giai đoạn mạng/kết nối, proxy/CDN và xử lý server. Cần tracing hoặc `Server-Timing` để tách phần backend.

**Câu 2.** Vì sao TTFB thấp nhưng LCP vẫn cao?

**Gợi ý trả lời:** Tài nguyên LCP có thể được phát hiện muộn, tải lâu hoặc chờ CSS/JavaScript/font/main thread trước khi vẽ.

**Câu 3.** `defer` khác `async` thế nào?

**Gợi ý trả lời:** `defer` thực thi sau khi HTML parse xong và giữ thứ tự giữa các script defer; `async` thực thi khi tải xong, không bảo đảm thứ tự.

**Câu 4.** Khi nào nên preload ảnh?

**Gợi ý trả lời:** Khi ảnh thực sự quan trọng, chẳng hạn ảnh LCP chưa được phát hiện sớm qua HTML. Không preload hàng loạt tài nguyên.

**Câu 5.** Vì sao cần kết hợp lab data và field data?

**Gợi ý trả lời:** Lab giúp tái tạo và tìm nguyên nhân kỹ thuật; field phản ánh thiết bị, mạng và trải nghiệm thật. Hai nguồn bổ sung nhau để xác định vấn đề và xác minh tác động.

## 18. Nguồn tham khảo

- **web.dev – Optimize Time to First Byte:** https://web.dev/articles/optimize-ttfb — định nghĩa, thành phần và cách cải thiện TTFB.
- **web.dev – Critical rendering path:** https://web.dev/articles/critical-rendering-path — các bước xây dựng DOM/CSSOM và hiển thị trang.
- **web.dev – Optimize Largest Contentful Paint:** https://web.dev/articles/optimize-lcp — phân tích các thành phần LCP và cách ưu tiên tài nguyên.
- **web.dev – Resource loading:** https://web.dev/learn/performance/resource-loading — cách trình duyệt phát hiện, ưu tiên và tải tài nguyên.
- **Google Search Central – Core Web Vitals and Google Search results:** https://developers.google.com/search/docs/appearance/core-web-vitals — vai trò Core Web Vitals trong trải nghiệm và tìm kiếm.
- **MDN – PerformanceNavigationTiming:** https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming — các mốc điều hướng trong Navigation Timing API.
- **MDN – Resource Timing API:** https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming — thời gian tải tài nguyên và giới hạn cross-origin.
- **MDN – Server-Timing:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Server-Timing — truyền timing từ server đến client.
- **Chrome for Developers – Performance panel:** https://developer.chrome.com/docs/devtools/performance/ — phân tích main thread, rendering và performance trace.
- **Google PageSpeed Insights:** https://pagespeed.web.dev/ — kết hợp dữ liệu field và lab cho URL khi có dữ liệu.

Các ngưỡng TTFB là mốc chẩn đoán thực hành; TTFB không phải Core Web Vital. Khi báo cáo trải nghiệm, cần dùng định nghĩa metric nhất quán, phân biệt lab/field và xem các ngưỡng Core Web Vitals theo hướng dẫn hiện hành.

## Kết luận

Phân tích hiệu năng cần tách thời gian đến byte đầu tiên khỏi các bước trình duyệt cần để hiển thị nội dung. TTFB phản ánh toàn bộ hành trình từ client qua mạng, edge và server; critical rendering path cho biết HTML, CSS, JavaScript, font và ảnh phụ thuộc nhau ra sao trước khi paint. Hãy đo TTFB bằng Navigation Timing và công cụ mạng, tách edge/origin bằng log hoặc `Server-Timing`, đọc waterfall để tìm tài nguyên chặn render và xác định phần tử LCP. Kết hợp lab với field data, sửa theo nguyên nhân cụ thể và đo lại sau release để cải thiện tốc độ mà vẫn giữ nội dung, chức năng và khả năng truy cập.
