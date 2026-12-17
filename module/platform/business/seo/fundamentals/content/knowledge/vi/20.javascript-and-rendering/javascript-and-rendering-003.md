# Đánh giá giới hạn dynamic rendering và chọn cách render bền vững cho crawler, người dùng

Website hiện đại thường dùng JavaScript để tạo giao diện, tải dữ liệu và xử lý điều hướng. Điều này không tự động gây trở ngại cho SEO: Google Search có thể chạy JavaScript bằng một phiên bản Chromium cập nhật và xử lý nội dung được tạo sau khi render. Tuy nhiên, việc phải tải tài nguyên, chạy mã và chờ dữ liệu có thể làm quá trình xử lý phức tạp hơn. Một số crawler, bot xem trước liên kết hoặc hệ thống bên thứ ba cũng không chạy JavaScript đầy đủ.

Dynamic rendering từng được dùng như một cách khắc phục: máy chủ nhận diện crawler rồi gửi một bản HTML đã render, trong khi người dùng nhận ứng dụng client-side. Google hiện xem đây là giải pháp tình thế, không phải kiến trúc dài hạn, vì nó tạo thêm máy chủ render, logic nhận diện bot, chi phí vận hành và nguy cơ nội dung giữa hai phiên bản không đồng nhất. Hướng bền vững hơn là chọn cách render phù hợp ngay từ kiến trúc: server-side rendering (SSR), static rendering/generation (SSG), prerendering có kiểm soát, hydration hoặc mô hình kết hợp theo từng loại trang.

Trong SEO, quyết định render cần đồng thời phục vụ ba mục tiêu: crawler có thể khám phá và hiểu nội dung; người dùng nhìn thấy nội dung nhanh, sử dụng được trên thiết bị thực tế; đội kỹ thuật có thể triển khai, cache, cập nhật và giám sát ổn định. Không có một phương thức duy nhất tối ưu cho mọi URL. Bài học này giúp đánh giá dynamic rendering, so sánh các mô hình render và xây dựng lộ trình chọn kiến trúc phù hợp cho website.

## 1. Phân biệt crawl, render và index

Để hiểu giới hạn của JavaScript, cần tách ba giai đoạn trong quy trình xử lý trang:

1. **Crawl:** crawler yêu cầu URL, nhận phản hồi HTTP, đọc HTML ban đầu và khám phá các liên kết có thể nhận diện.
2. **Render:** hệ thống chạy JavaScript và tải những tài nguyên cần thiết để tạo DOM mà người dùng có thể nhìn thấy.
3. **Index:** công cụ tìm kiếm phân tích nội dung, metadata, liên kết, canonical, structured data và các tín hiệu khác để quyết định có đưa URL vào chỉ mục hay không.

Googlebot có thể đưa trang vào hàng đợi render sau khi lấy phản hồi. Việc render có thể diễn ra sau một khoảng chờ, tùy nguồn lực và trạng thái xử lý. Google sử dụng phiên bản Chromium cập nhật để chạy JavaScript, nhưng không nên suy ra rằng mọi crawler đều có khả năng tương tự hoặc mọi trang đều được render ngay lập tức.

### HTML ban đầu và HTML sau render

**HTML ban đầu** là nội dung máy chủ trả về trong phản hồi HTTP trước khi trình duyệt chạy JavaScript. **HTML sau render** là DOM sau khi script đã thực thi và nội dung được tạo hoặc cập nhật.

Một trang có thể có HTML ban đầu đầy đủ:

~~~html
<main>
  <h1>Máy lọc nước cho căn hộ</h1>
  <p>Hướng dẫn chọn thiết bị theo nguồn nước, không gian và chi phí bảo trì.</p>
  <a href="/san-pham/model-a">Xem Model A</a>
</main>
~~~

Hoặc chỉ trả về một app shell:

~~~html
<div id="app">
  <div class="loading">Đang tải...</div>
</div>
<script src="/assets/app.js"></script>
~~~

Trong ví dụ thứ hai, trình duyệt cần chạy JavaScript, gọi API và tạo nội dung chính. Google có thể xử lý mô hình này nếu tài nguyên và logic hoạt động đúng, nhưng các bước bổ sung tạo thêm điểm có thể lỗi và có thể khiến nội dung được phát hiện muộn hơn.

### Không phải nội dung nào cũng cần JavaScript

Hãy phân biệt nội dung cốt lõi với hành vi tương tác:

- Nội dung cốt lõi: tiêu đề, mô tả, nội dung bài, thông số sản phẩm, giá công khai, liên kết điều hướng và thông tin giúp hiểu trang.
- Hành vi tương tác: bộ lọc, giỏ hàng, cấu hình sản phẩm, tab, biểu đồ động, bản đồ tương tác, tài khoản và các điều khiển sau khi tải trang.

Nội dung cốt lõi của trang công khai, cần index nên được cung cấp theo cách ổn định và dễ truy cập. JavaScript vẫn có thể bổ sung tương tác, cá nhân hóa hoặc dữ liệu cập nhật sau khi nội dung nền tảng đã xuất hiện.

## 2. Client-side rendering (CSR)

Client-side rendering là cách ứng dụng dùng JavaScript trong trình duyệt để lấy dữ liệu, dựng giao diện và cập nhật DOM. Máy chủ thường trả về một HTML shell cùng các tệp JavaScript; trình duyệt chịu trách nhiệm hoàn thiện trang.

### Luồng CSR

~~~mermaid
flowchart TD
    A[Trình duyệt hoặc crawler yêu cầu URL] --> B[Máy chủ trả app shell và JavaScript]
    B --> C[Tải và thực thi JavaScript]
    C --> D[Gọi API lấy dữ liệu]
    D --> E[Tạo nội dung và DOM]
    E --> F[Người dùng tương tác hoặc crawler đọc DOM sau render]
~~~

### Ưu điểm

- Có thể tạo trải nghiệm ứng dụng phong phú và chuyển màn hình mượt.
- Máy chủ nội dung có thể đơn giản nếu ứng dụng chủ yếu lấy dữ liệu từ API.
- Sau lần tải đầu, điều hướng phía client có thể tránh tải lại toàn bộ tài liệu.
- Phù hợp với giao diện sau đăng nhập, dashboard và công cụ tương tác mà không cần mỗi trạng thái là một trang tìm kiếm riêng.

### Hạn chế

- Người dùng phải tải và thực thi JavaScript trước khi thấy nội dung chính nếu HTML ban đầu chỉ là shell.
- Bundle lớn hoặc nhiều thư viện có thể làm nghẽn CPU, đặc biệt trên điện thoại cấu hình thấp.
- API chậm, lỗi hoặc cần xác thực có thể khiến trang rỗng hoặc thiếu nội dung.
- Crawler cần có khả năng chạy JavaScript và truy cập tài nguyên liên quan.
- Việc kiểm tra HTTP status, canonical, metadata và nội dung có thể khó hơn nếu chỉ được tạo ở client.
- Những bot xem trước liên kết, công cụ kiểm tra hoặc crawler khác có thể không chạy JavaScript.

Google có thể render JavaScript, nhưng vẫn khuyến nghị chú ý đến khả năng truy cập tài nguyên và kiểm tra HTML sau render. Google cũng lưu ý không phải bot nào cũng chạy JavaScript.

### Khi nào CSR phù hợp?

CSR thường phù hợp với:

- Dashboard riêng tư sau đăng nhập.
- Công cụ nội bộ và ứng dụng quản trị.
- Trình chỉnh sửa, bảng tính hoặc giao diện có trạng thái tương tác phức tạp.
- Những khu vực mà mỗi trạng thái không cần URL công khai riêng trong tìm kiếm.
- Phần tương tác bổ sung trên trang đã có nội dung HTML nền tảng.

Nếu CSR được dùng cho trang công khai cần index, hãy bảo đảm URL ổn định, liên kết có href thực, nội dung được render đáng tin cậy, metadata đúng và có cách xử lý lỗi phù hợp.

## 3. Server-side rendering (SSR)

Server-side rendering tạo HTML trên máy chủ cho mỗi yêu cầu điều hướng. Máy chủ lấy dữ liệu cần thiết, render giao diện rồi gửi HTML cho trình duyệt. JavaScript có thể được tải sau đó để gắn sự kiện và bổ sung tương tác.

### Luồng SSR

~~~mermaid
flowchart TD
    A[Trình duyệt hoặc crawler yêu cầu URL] --> B[Máy chủ lấy dữ liệu]
    B --> C[Render giao diện thành HTML]
    C --> D[Trả HTML có nội dung chính]
    D --> E[Trình duyệt hiển thị nội dung]
    D --> F[Crawler đọc HTML ban đầu]
    E --> G[Tải JavaScript và hydrate nếu cần]
    G --> H[Trang có tương tác]
~~~

### Ưu điểm

- Nội dung chính có thể xuất hiện ngay trong HTML phản hồi.
- Crawler không phải phụ thuộc hoàn toàn vào việc chạy JavaScript để hiểu trang.
- Người dùng có thể thấy nội dung sớm hơn, nhất là khi thiết bị yếu hoặc mạng chậm.
- Có thể tạo title, meta description, canonical và structured data từ cùng dữ liệu phía máy chủ.
- Phù hợp với URL có dữ liệu thay đổi thường xuyên nhưng vẫn cần hiển thị công khai.

### Hạn chế

- Máy chủ phải render theo yêu cầu, làm tăng chi phí CPU và bộ nhớ.
- Nếu lấy dữ liệu chậm hoặc render đồng bộ lâu, Time to First Byte (TTFB) có thể tăng.
- Cần quản lý cache, invalidation, lỗi API và dữ liệu cá nhân hóa.
- Nếu gửi một lượng JavaScript lớn để hydrate toàn bộ trang, người dùng vẫn có thể phải chờ lâu mới tương tác được.
- Server và client phải render tương thích; dữ liệu khác nhau có thể gây hydration mismatch.

SSR thường cải thiện tốc độ hiển thị nội dung ban đầu và giảm lượng công việc JavaScript cần thiết trước khi có nội dung. Tuy nhiên, SSR không tự động làm trang nhanh: truy vấn dữ liệu, thời gian render, cache và lượng JavaScript phía client vẫn quyết định trải nghiệm.

### Khi nào SSR phù hợp?

- Trang sản phẩm có giá, tồn kho hoặc thông số thay đổi thường xuyên.
- Trang danh mục có dữ liệu cập nhật theo thời gian.
- Trang địa phương có giờ hoạt động hoặc thông tin dịch vụ biến động.
- Trang tin tức hoặc nội dung mới cần được phản ánh sớm.
- Trang công khai cần dữ liệu theo yêu cầu nhưng vẫn muốn trả HTML có nội dung.
- Website có lượng URL lớn hoặc nhiều biến thể mà không thể build lại toàn bộ sau mỗi thay đổi.

## 4. Static rendering và Static Site Generation (SSG)

Static rendering tạo HTML trước khi có yêu cầu của người dùng, thường trong bước build hoặc publish. Mỗi URL được xuất thành HTML có thể phục vụ trực tiếp từ web server hoặc CDN.

### Luồng SSG

~~~mermaid
flowchart TD
    A[CMS hoặc nguồn dữ liệu] --> B[Build/generate]
    B --> C[Tạo HTML cho từng URL]
    C --> D[Deploy lên CDN hoặc web server]
    D --> E[Người dùng nhận HTML]
    D --> F[Crawler nhận HTML]
    E --> G[JavaScript bổ sung tương tác nếu cần]
~~~

### Ưu điểm

- TTFB thường ổn định và thấp vì không phải render ứng dụng cho từng request.
- HTML có thể cache lâu và phân phối từ CDN.
- Nội dung chính có sẵn trong phản hồi ban đầu.
- Ít phụ thuộc vào JavaScript để hiển thị nội dung.
- Dễ kiểm tra HTML, metadata, canonical và liên kết trước khi deploy.

### Hạn chế

- Cần tạo lại HTML khi nội dung thay đổi.
- Website có hàng triệu URL hoặc URL sinh động có thể khiến build quá lâu.
- Dữ liệu có thể cũ nếu quy trình publish hoặc invalidation không chạy đúng.
- Nội dung cá nhân hóa theo người dùng không phù hợp với một bản HTML dùng chung.
- Cần thiết kế preview, rollback và cập nhật nội dung có chọn lọc.

### Khi nào SSG phù hợp?

- Bài viết, tài liệu hướng dẫn và trang kiến thức.
- Trang giới thiệu, trang chính sách và landing page ít thay đổi.
- Trang danh mục có dữ liệu được cập nhật theo đợt.
- Nội dung địa phương ổn định.
- Trang sản phẩm ít thay đổi hoặc có thể build lại theo sự kiện.

Với website có nhiều URL, không nhất thiết build lại toàn bộ site. Có thể build theo trang hoặc nhóm nội dung, dùng incremental static regeneration (ISR) hay cơ chế revalidation tương đương nếu framework hỗ trợ. Cần hiểu rõ chính sách cache và thời điểm nội dung mới xuất hiện ở HTML được phục vụ.

## 5. Prerendering, hydration và các mô hình kết hợp

Các thuật ngữ rendering có thể được framework dùng khác nhau. Trong bài học này, phân biệt theo cách nội dung được tạo và thời điểm JavaScript chạy.

### Prerendering

Prerendering có thể dùng để chạy ứng dụng tại thời điểm build, chụp lại trạng thái ban đầu thành HTML tĩnh. Tuy nhiên, trong một SPA, HTML prerendered đôi khi chỉ giúp hiển thị nhanh hơn; ứng dụng vẫn cần tải JavaScript lớn để khởi động và xử lý tương tác.

Không nên nhầm prerendering của ứng dụng với browser prerendering, vốn là việc trình duyệt chuẩn bị trước một trang có khả năng người dùng sẽ mở.

### Hydration

Hydration là quá trình JavaScript phía client tiếp quản HTML đã được render trên server, gắn event handler và khôi phục trạng thái để trang có thể tương tác.

Hydration hữu ích khi cần vừa có HTML sớm vừa giữ trải nghiệm ứng dụng. Tuy nhiên, nếu toàn bộ trang phải hydrate cùng lúc với một bundle lớn, giao diện có thể đã hiện nhưng nút bấm chưa hoạt động. Điều này làm giảm trải nghiệm thực tế dù nội dung ban đầu xuất hiện nhanh.

### Partial hydration, islands và progressive hydration

Các mô hình này chỉ hydrate những phần cần tương tác:

- Nội dung bài viết, heading và liên kết có thể giữ dưới dạng HTML tĩnh.
- Bộ lọc, biểu đồ hoặc bộ chọn cấu hình được hydrate như một island riêng.
- Các phần ít quan trọng có thể tải JavaScript sau.
- Component chỉ được khởi tạo khi gần viewport hoặc khi người dùng cần.

Mục tiêu là giới hạn lượng JavaScript phải chạy trước khi trang hữu ích. Cần kiểm tra thư viện và framework thực tế vì tên gọi, cách triển khai và mức hỗ trợ khác nhau.

### Streaming SSR

Streaming SSR gửi HTML theo từng phần khi máy chủ render, giúp trình duyệt bắt đầu phân tích và hiển thị phần sẵn sàng trước khi toàn bộ trang hoàn tất. Cách này có thể giảm thời gian chờ nội dung, nhưng đòi hỏi quản lý dữ liệu, lỗi và thứ tự stream cẩn thận.

### Hybrid rendering

Một website có thể chọn phương thức khác nhau theo loại URL:

- Bài kiến thức: SSG.
- Trang sản phẩm: SSR hoặc ISR.
- Trang danh mục: SSG/ISR hoặc SSR tùy tần suất thay đổi.
- Dashboard sau đăng nhập: CSR.
- Trang giới thiệu: SSG.
- Trang tìm kiếm nội bộ: CSR và thường không cần index.

Hybrid rendering thường thực tế hơn việc ép mọi URL dùng cùng một mô hình. web.dev cũng khuyến khích cân nhắc SSR hoặc static rendering thay cho full rehydration, đồng thời ghi nhận có thể kết hợp SSR và CSR theo từng trang.

## 6. Dynamic rendering hoạt động như thế nào?

Dynamic rendering là cách máy chủ nhận diện yêu cầu đến từ crawler và chuyển yêu cầu đó đến một rendering server. Rendering server chạy ứng dụng JavaScript, tạo HTML tĩnh rồi trả bản HTML này cho crawler. Người dùng thông thường tiếp tục nhận ứng dụng client-side.

### Luồng dynamic rendering

~~~mermaid
flowchart TD
    A[Yêu cầu URL] --> B[Máy chủ nhận diện user-agent]
    B --> C{Yêu cầu đến từ crawler cần bản render?}
    C -- Không --> D[Trả ứng dụng CSR cho người dùng]
    C -- Có --> E[Chuyển đến rendering server]
    E --> F[Chạy JavaScript và lấy dữ liệu]
    F --> G[Tạo HTML snapshot]
    G --> H[Trả snapshot cho crawler]
~~~

Dynamic rendering từng hữu ích khi crawler mục tiêu không xử lý được một số JavaScript hoặc nội dung công khai thay đổi nhanh. Tuy nhiên, Google hiện mô tả đây là workaround, không phải giải pháp dài hạn; tài liệu của Google khuyến nghị SSR, static rendering hoặc hydration.

### Những thành phần phải vận hành

- Cơ chế nhận diện bot, thường dựa vào user-agent và xác minh crawler.
- Bộ định tuyến phân luồng request.
- Rendering server hoặc dịch vụ headless browser.
- Hàng đợi render, timeout và retry.
- Cache snapshot theo URL, trạng thái và phiên bản nội dung.
- Cơ chế invalidation khi nội dung thay đổi.
- Giám sát lỗi render, tài nguyên, API và dung lượng.
- Cơ chế đối chiếu HTML người dùng với HTML crawler.

Dynamic rendering không chỉ là bật một plugin. Đây là một nhánh kiến trúc có thêm hạ tầng và logic riêng.

## 7. Giới hạn và rủi ro của dynamic rendering

### Hai phiên bản nội dung cần được đồng bộ

Người dùng nhận HTML/JS theo luồng CSR, còn crawler nhận snapshot. Nếu một bên cập nhật trước, hai bên có thể thấy nội dung, giá, canonical, structured data hoặc liên kết khác nhau.

Ví dụ:

- Trang sản phẩm cập nhật giá nhưng snapshot chưa được làm mới.
- Người dùng thấy một thông số mới nhưng crawler thấy dữ liệu cũ.
- Snapshot thiếu một đoạn nội dung do API render bị lỗi.
- Canonical hoặc meta robots giữa hai phiên bản không thống nhất.

Đội vận hành phải kiểm tra và đồng bộ cả hai luồng.

### Nhận diện bot có thể sai

User-agent có thể bị giả mạo. Nếu hệ thống chỉ dựa vào chuỗi user-agent để cấp nội dung hoặc quyền truy cập, bot xấu có thể giả danh crawler. Ngược lại, crawler mới hoặc bot hợp lệ có thể không được nhận diện và bị chuyển sang luồng CSR.

Nếu vẫn duy trì dynamic rendering trong giai đoạn chuyển tiếp, cần xác minh crawler theo hướng dẫn của nhà cung cấp và tránh dùng nhận diện bot như cơ chế bảo mật.

### Snapshot có thể lỗi thời

Rendering server có thể lưu HTML theo cache. Khi CMS cập nhật, snapshot cần được làm mới. Nếu cache key không tính đúng URL, query, locale hoặc phiên bản nội dung, crawler có thể nhận sai bản.

### Chi phí và độ phức tạp tăng

- Headless browser tiêu thụ CPU và bộ nhớ.
- Render trang phụ thuộc API, font, ảnh và script bên ngoài.
- Hàng đợi có thể tăng khi crawler truy cập nhiều URL.
- Timeout hoặc lỗi tài nguyên làm snapshot thiếu nội dung.
- Cần theo dõi nhiều lớp hệ thống thay vì một luồng HTML.
- Debug khó hơn vì lỗi có thể chỉ xuất hiện với crawler hoặc rendering server.

### Có nguy cơ cloaking nếu nội dung khác biệt

Google nói dynamic rendering không tự động bị xem là cloaking nếu bản render có nội dung tương tự nội dung phục vụ người dùng. Nhưng nếu website cố ý đưa nội dung hoàn toàn khác cho crawler, chẳng hạn crawler thấy sản phẩm hoặc tuyên bố không hiển thị cho người dùng, điều đó có thể bị xem là cloaking.

### Dynamic rendering không sửa lỗi kiến trúc URL

Snapshot không tự sửa được:

- URL không ổn định hoặc trùng lặp.
- Liên kết điều hướng không có href.
- Canonical sai.
- HTTP status không đúng.
- robots.txt chặn trang hoặc tài nguyên.
- Nội dung không có giá trị hoặc không phù hợp truy vấn.
- Trang cần đăng nhập hoặc dữ liệu phụ thuộc cookie.

Nếu nguyên nhân nằm ở dữ liệu, URL, trạng thái HTTP hoặc chất lượng nội dung, hãy xử lý ở lớp đó.

## 8. Dynamic rendering khác cloaking như thế nào?

| Tiêu chí | Dynamic rendering đúng mục đích | Cloaking |
|---|---|---|
| Mục tiêu | Cung cấp cách biểu diễn phù hợp để crawler đọc nội dung | Thao túng nội dung mà crawler nhìn thấy |
| Nội dung chính | Tương tự nội dung người dùng nhận | Khác biệt đáng kể hoặc cố ý gây hiểu nhầm |
| Metadata | Nhất quán với trang người dùng | Có thể quảng bá nội dung không tồn tại với người dùng |
| Dữ liệu | Cùng nguồn hoặc phản ánh cùng trạng thái | Có thể đưa tuyên bố/keyword riêng cho crawler |
| Kết quả | Crawler đọc được nội dung công khai | Crawler bị dẫn dắt đến nội dung khác |

Một bản HTML tĩnh cho crawler không nhất thiết là cloaking. Điều quan trọng là nội dung và mục đích của trang phải tương đương. Dù vậy, vì dynamic rendering đã trở thành workaround không được khuyến nghị, nên ưu tiên chuyển sang kiến trúc render thống nhất.

## 9. So sánh các phương thức render

| Phương thức | Nội dung trong HTML ban đầu | Độ phụ thuộc JavaScript để hiển thị | Điểm mạnh | Đánh đổi chính |
|---|---|---|---|---|
| CSR | Thường chỉ có app shell nếu không có SSR | Cao | Tương tác phong phú, API-first | Phải tải và chạy JS; crawler/bot cần render |
| SSR | Có nội dung được render theo request | Thấp hơn cho hiển thị ban đầu; vẫn có thể cần JS để tương tác | Nội dung mới theo request, HTML rõ | Chi phí server, TTFB và cache |
| SSG | Có HTML được tạo trước | Thấp nếu thiết kế progressive enhancement | TTFB ổn định, CDN, dễ kiểm tra | Cần build/revalidate khi dữ liệu đổi |
| Prerender SPA | Có snapshot ban đầu | Có thể vẫn cao để khởi động app | Cải thiện hiển thị ban đầu cho SPA | Trang có thể chưa tương tác nếu JS chưa chạy |
| SSR + hydration | Có HTML và trạng thái ban đầu | Cần JS để gắn tương tác | Kết hợp nội dung sớm và app experience | Bundle, hydration mismatch, TBT/INP |
| Islands/partial hydration | Có HTML nền, chỉ hydrate phần tương tác | Giới hạn theo component | Giảm JS không cần thiết | Kiến trúc và ranh giới component phức tạp |
| Dynamic rendering | Crawler nhận snapshot; người dùng nhận CSR | Phụ thuộc luồng của từng đối tượng | Workaround cho crawler không xử lý JS | Hai luồng, snapshot stale, bot detection và chi phí |

Không chọn phương thức chỉ dựa trên SEO. Cần xem dữ liệu có thay đổi bao lâu một lần, mức cá nhân hóa, số URL, yêu cầu tương tác, năng lực máy chủ và khả năng duy trì của đội kỹ thuật.

## 10. Chọn phương thức theo loại trang SEO

### Bài viết và tài liệu kiến thức

Nội dung thường thay đổi theo lịch biên tập, không cần cá nhân hóa theo từng request. SSG hoặc SSR có cache thường phù hợp. HTML nên có tiêu đề, phần mở đầu, nội dung chính, tác giả khi phù hợp, liên kết và metadata ngay trong phản hồi.

### Trang sản phẩm

Giá, tồn kho, phiên bản và thông số có thể thay đổi thường xuyên. SSR hoặc ISR thường phù hợp tùy tần suất cập nhật và năng lực cache. Các thông tin quan trọng nên có trong HTML ban đầu hoặc được render ổn định; structured data sản phẩm nên có trong HTML ban đầu khi có thể. Google khuyến nghị đặt Product markup trong initial HTML để có kết quả tốt nhất và lưu ý máy chủ phải chịu được tải nếu tạo markup bằng JavaScript.

### Trang danh mục

Danh mục có thể dùng SSG/ISR nếu nội dung và danh sách sản phẩm thay đổi theo đợt. Với danh mục thay đổi liên tục hoặc phụ thuộc tồn kho theo thời gian, SSR hoặc cache theo thời gian ngắn có thể hợp lý. Tránh render toàn bộ bộ lọc và mọi tổ hợp URL thành trang riêng nếu không có mục tiêu tìm kiếm rõ.

### Trang dịch vụ và địa phương

Nếu nội dung tương đối ổn định, SSG dễ cache và kiểm tra. Nếu giờ hoạt động, lịch đặt chỗ hoặc dữ liệu địa phương thay đổi thường xuyên, SSR hoặc dữ liệu cập nhật có kiểm soát có thể phù hợp. Cần giữ thông tin quan trọng trong HTML và đồng bộ với dữ liệu doanh nghiệp.

### Dashboard, tài khoản và ứng dụng nội bộ

CSR thường phù hợp vì dữ liệu phụ thuộc người dùng đã xác thực và không cần index. Không đưa dữ liệu riêng tư vào HTML cache dùng chung. Nếu có các trang giới thiệu sản phẩm công khai nằm cạnh dashboard, có thể dùng SSR/SSG cho phần công khai và CSR cho khu vực ứng dụng.

### Trang tìm kiếm nội bộ và bộ lọc

Các trạng thái truy vấn nội bộ thường không cần index. Có thể dùng CSR cho tương tác, nhưng cần kiểm soát URL tham số, robots, canonical và liên kết để tránh tạo không gian URL vô hạn. Không dùng dynamic rendering để làm cho mọi tổ hợp lọc xuất hiện trong tìm kiếm.

## 11. Ma trận quyết định kiến trúc

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cân nhắc |
|---|---|---|
| Nội dung ổn định và có thể tạo trước? | Có | SSG |
| Dữ liệu thay đổi theo request nhưng trang công khai cần index? | Có | SSR có cache hoặc ISR |
| Trang chủ yếu là nội dung, chỉ vài vùng cần tương tác? | Có | SSG/SSR + islands hoặc partial hydration |
| Trang là ứng dụng riêng tư sau đăng nhập? | Có | CSR |
| Có lượng URL rất lớn và dữ liệu cập nhật theo sự kiện? | Có | Hybrid rendering, ISR hoặc SSR theo nhóm URL |
| Cần hiển thị nội dung ngay khi tải trên mạng/thiết bị yếu? | Có | HTML ban đầu đầy đủ, hạn chế JS chặn hiển thị |
| Chỉ một số crawler cũ không xử lý được JS? | Có | Đánh giá lại nhu cầu; dynamic rendering chỉ là workaround chuyển tiếp |
| Cần cá nhân hóa theo từng người dùng? | Có | SSR có kiểm soát cache hoặc CSR sau khi xác thực |
| Nội dung không cần xuất hiện trong tìm kiếm? | Có | Chọn kiến trúc theo trải nghiệm; quản lý indexability riêng |

### Ví dụ lựa chọn cho một website bán lẻ

| Khu vực | Phương thức đề xuất | Lý do |
|---|---|---|
| Trang chủ | SSG hoặc ISR | Nội dung tương đối ổn định, có thể cache |
| Bài tư vấn | SSG | Nội dung biên tập, cập nhật theo đợt |
| Trang danh mục | ISR hoặc SSR có cache | Danh sách và tồn kho thay đổi |
| Trang sản phẩm | SSR/ISR | Cần dữ liệu sản phẩm mới và URL công khai |
| Bộ lọc tương tác | CSR trong trang danh mục | Trải nghiệm thao tác phía client |
| Giỏ hàng | CSR hoặc server theo phiên | Dữ liệu theo người dùng, không cần index |
| Tài khoản | CSR sau xác thực | Nội dung riêng tư |
| Trung tâm hỗ trợ | SSG hoặc SSR | Tài liệu công khai, cần dễ khám phá |

Đây là mẫu tham khảo. Quyết định cuối cùng phụ thuộc framework, catalog, tần suất cập nhật, cache và yêu cầu kinh doanh.

## 12. Các yêu cầu SEO cần đúng dù dùng phương thức render nào

### Nội dung chính phải hiện diện và nhất quán

Crawler và người dùng cần nhận được cùng nội dung chính. Kiểm tra title, heading, đoạn mô tả, giá trị sản phẩm, điều kiện dịch vụ và các phần quan trọng không bị thiếu trong HTML sau render.

### URL phải có ý nghĩa và có thể truy cập trực tiếp

Mỗi trang cần URL ổn định. Khi người dùng hoặc crawler mở trực tiếp URL, máy chủ phải trả đúng trang tương ứng. Không chỉ hoạt động khi người dùng đi từ trang chủ qua một chuỗi thao tác trong ứng dụng.

Với SPA, dùng History API để cập nhật đường dẫn. Không dùng URL fragment như #/products để thay nội dung trang vì Google không thể dựa vào fragment đó như một URL nội dung riêng.

### Liên kết cần là anchor có href

Liên kết điều hướng nên được biểu diễn bằng phần tử a có thuộc tính href. Một div hoặc button chỉ gắn click handler để chuyển trang không cung cấp cùng ngữ nghĩa và khả năng khám phá như liên kết HTML chuẩn.

Ví dụ:

~~~html
<a href="/kien-thuc/huong-dan-chon-may-loc-nuoc">
  Hướng dẫn chọn máy lọc nước
</a>
~~~

JavaScript có thể bổ sung xử lý chuyển trang, nhưng vẫn nên giữ href thực để hỗ trợ điều hướng, crawler và người dùng dùng bàn phím.

### Canonical phải thống nhất

Nếu canonical có trong HTML ban đầu, không dùng JavaScript đổi nó sang URL khác sau render. Google khuyến nghị khai báo canonical trong HTML; nếu phải tạo bằng JavaScript, giá trị phải giống canonical ban đầu. Nếu không thể biết canonical trước khi render, không nên khai báo một canonical tạm thời rồi đổi sang URL khác.

### Metadata và structured data

Title, meta description, canonical, robots và structured data cần nhất quán với nội dung thực tế. Google có thể xử lý một số metadata được JavaScript tạo, nhưng việc có sẵn trong HTML ban đầu thường dễ kiểm tra và ít phụ thuộc vào render hơn.

Với Product markup, cân nhắc đưa dữ liệu có cấu trúc quan trọng vào initial HTML. Nếu tạo bằng JavaScript, kiểm tra rendered HTML và khả năng máy chủ/API đáp ứng tải.

### HTTP status phải phản ánh đúng trang

Không trả 200 cho mọi URL rồi để JavaScript hiển thị trang lỗi. Với URL không tồn tại, trả 404/410 phù hợp; với URL đã chuyển, dùng redirect đúng. SPA cần xử lý route lỗi ở server hoặc điều hướng đến endpoint trả mã lỗi thực. Trang 404 hiển thị bằng JavaScript nhưng vẫn trả 200 có thể trở thành soft 404.

## 13. Những giới hạn JavaScript cần tính đến

### Rendering queue và độ trễ

Google xử lý crawl, render và index theo các bước. Một URL được crawl không có nghĩa JavaScript đã được chạy ngay. Nội dung phụ thuộc hoàn toàn vào client rendering có thể xuất hiện trong HTML sau render ở thời điểm muộn hơn so với HTML ban đầu.

### Tài nguyên bị chặn hoặc không tải được

Nếu robots.txt chặn file JavaScript, CSS hoặc API quan trọng, crawler có thể không render được trang như dự kiến. Không chặn các tài nguyên thiết yếu để hiểu nội dung. Cũng cần kiểm tra lỗi DNS, TLS, CORS, firewall, timeout và giới hạn API.

### JavaScript/API lỗi

Một request API lỗi có thể làm trang trống, hiển thị thông báo lỗi hoặc thiếu nội dung. Cần có fallback hợp lý, logging và giám sát lỗi. Không giả định crawler có cùng cookie, trạng thái đăng nhập hoặc quyền như người dùng.

### Dữ liệu lưu trữ phía trình duyệt

Google Web Rendering Service không giữ lại Local Storage, Session Storage hoặc cookie qua các lần tải trang như một người dùng đã duy trì phiên. Nội dung quan trọng không nên phụ thuộc vào trạng thái được lưu từ lần truy cập trước.

### Yêu cầu quyền từ người dùng

Không bắt buộc cấp quyền camera, microphone, định vị hoặc thông báo mới xem được nội dung chính. Crawler không thể cấp những quyền này; người dùng cũng có thể từ chối. Hãy cung cấp cách truy cập nội dung mà không cần quyền không thiết yếu.

### Lazy loading

Lazy loading giúp giảm tải tài nguyên ngoài màn hình, nhưng nội dung cần index phải có thể được tải khi nó đi vào vùng nhìn thấy theo cơ chế phù hợp. Không chỉ tải nội dung sau khi người dùng bấm nút nếu nội dung đó cần được khám phá. Dùng các mẫu lazy loading thân thiện với tìm kiếm và kiểm tra kết quả render.

### Cache JavaScript và CSS

Googlebot có thể cache tài nguyên lâu. Nếu thay đổi nội dung JavaScript nhưng giữ nguyên URL file, crawler có thể dùng phiên bản cũ trong một khoảng thời gian. Dùng content fingerprinting hoặc tên file có hash để khi nội dung thay đổi, URL tài nguyên cũng thay đổi.

## 14. Kiểm soát hydration và sai khác giữa server/client

Hydration mismatch xảy ra khi HTML máy chủ tạo ra không khớp với DOM mà client mong đợi. Các nguyên nhân thường gặp:

- Dùng thời gian hiện tại hoặc số ngẫu nhiên trực tiếp khi render.
- Dữ liệu API thay đổi giữa lần render server và lần hydrate.
- Dùng locale, múi giờ hoặc định dạng số khác nhau.
- Đọc window, document hoặc Local Storage trong logic render ban đầu.
- ID component không ổn định.
- Điều kiện hiển thị khác nhau giữa server và client.

Hậu quả có thể gồm:

- Trình duyệt phải render lại một phần hoặc toàn bộ component.
- Nội dung nhấp nháy hoặc thay đổi sau khi tải.
- Event handler không gắn đúng.
- Nội dung ban đầu và sau render khác nhau.
- Tăng thời gian CPU và ảnh hưởng đến INP/TBT.

### Nguyên tắc giảm lỗi

1. Dùng cùng một snapshot dữ liệu cho server render và lần hydrate đầu.
2. Đưa locale và timezone vào dữ liệu request thay vì tự suy ra khác nhau.
3. Tránh tạo giá trị ngẫu nhiên trong render ban đầu.
4. Chỉ truy cập API trình duyệt sau khi component được khởi tạo phía client.
5. Dùng ID ổn định và key chính xác cho danh sách.
6. Giữ nội dung HTML đã render cho đến khi client sẵn sàng.
7. Theo dõi lỗi hydration trong môi trường production.

Không nên xử lý mismatch bằng cách ẩn cảnh báo nếu chưa hiểu nguyên nhân. Điều đó có thể che giấu lỗi nội dung hoặc tương tác.

## 15. Cách kiểm tra crawler nhìn thấy gì

Không chỉ dựa vào trình duyệt thông thường. Cần kiểm tra phản hồi máy chủ, DOM sau render và các công cụ mô phỏng crawler.

### Kiểm tra HTML ban đầu

Lấy HTML từ response hoặc dùng chức năng View Source. Kiểm tra:

- Title, meta description và canonical.
- H1 và nội dung chính.
- Liên kết nội bộ có href.
- Robots meta và structured data.
- HTTP status và redirect.

Nếu HTML chỉ chứa app shell, ghi nhận rõ nội dung nào phụ thuộc JavaScript.

### Kiểm tra DOM sau render

Dùng Google Search Console URL Inspection hoặc Rich Results Test để kiểm tra nội dung render, tài nguyên tải được, lỗi JavaScript và các phần tử quan trọng. Đây là cách đối chiếu gần với cách Google xử lý URL.

### Kiểm tra với JavaScript tắt

Tắt JavaScript trong trình duyệt để quan sát:

- Nội dung cốt lõi có còn đọc được không?
- Liên kết có thể truy cập không?
- Trang có trở thành màn hình trống không?
- Chỉ những thành phần tương tác mới mất đi hay toàn bộ trang không còn nội dung?

Đây là phép thử chẩn đoán, không phải yêu cầu mọi website phải hoạt động đầy đủ khi tắt JavaScript. Nó giúp nhận biết trang có đang phụ thuộc quá nhiều vào client rendering hay không.

### Kiểm tra thiết bị và mạng yếu

Mô phỏng CPU/network throttling để xem:

- Nội dung chính xuất hiện sau bao lâu.
- JavaScript nào chiếm nhiều CPU.
- Trang có bị nhảy layout hoặc nhấp nháy không.
- Các thao tác chính có hoạt động trước khi toàn bộ bundle tải xong không.
- Tương tác có bị chặn bởi hydration không.

### Kiểm tra lỗi và log

Theo dõi:

- JavaScript exceptions.
- API request lỗi hoặc timeout.
- Tỷ lệ URL render thiếu nội dung.
- Tỷ lệ hydration mismatch.
- Thời gian render server và TTFB.
- Thời gian tải script và tài nguyên.
- Crawl Stats và dữ liệu Search Console khi có thể.

Google khuyến nghị dùng URL Inspection hoặc Rich Results Test để xem tài nguyên đã tải, lỗi JavaScript và DOM được render; cũng có thể thu thập lỗi JavaScript để phát hiện vấn đề lặp lại.

## 16. Ma trận kiểm thử SEO và trải nghiệm

| Hạng mục | HTML ban đầu | HTML sau render | Trải nghiệm người dùng |
|---|---|---|---|
| Nội dung chính | Có tiêu đề và phần nội dung cần thiết | Không mất hoặc thay đổi sai | Hiển thị sớm, dễ đọc |
| Title/meta | Đúng URL và đúng nội dung | Không bị ghi đè sai | Kỳ vọng đúng khi chia sẻ/tìm kiếm |
| Canonical | Có giá trị chuẩn hoặc để trống có chủ đích | Không thay đổi sang URL khác | URL nhất quán |
| Robots | Không có noindex ngoài chủ đích | Không bị script đổi sai | Không ảnh hưởng truy cập bình thường |
| Links | Anchor có href thực | URL đích đúng | Có thể dùng chuột, chạm và bàn phím |
| Structured data | Có nếu phù hợp | Không mâu thuẫn hoặc trùng | Phản ánh nội dung hiển thị |
| HTTP status | Phản ánh đúng trang | SPA không che lỗi bằng 200 | Trang lỗi có thông báo rõ |
| Nội dung API | Có fallback hoặc HTML nền | Dữ liệu đầy đủ khi render | Không bị màn hình trống |
| Hiệu năng | TTFB hợp lý | JS không làm nghẽn CPU | Nội dung sớm, tương tác phản hồi |
| Cache | URL tài nguyên có phiên bản | Nội dung mới không bị snapshot cũ | Cập nhật không gây nhấp nháy |

## 17. Lộ trình chuyển từ dynamic rendering sang kiến trúc bền vững

Không nên thay đổi toàn bộ website trong một lần nếu kiến trúc hiện tại có nhiều template hoặc nguồn dữ liệu. Hãy chuyển theo nhóm URL và kiểm chứng trước khi mở rộng.

### Bước 1: Lập danh sách URL và template

Nhóm URL theo loại trang, mức quan trọng SEO, tần suất cập nhật, mức tương tác và cách render hiện tại. Xác định URL nào đang dùng snapshot cho crawler.

### Bước 2: Đo khoảng cách giữa hai phiên bản

So sánh HTML phục vụ người dùng và snapshot crawler:

- Nội dung chính.
- Title, description, canonical và robots.
- Structured data.
- Liên kết và URL.
- Giá, tồn kho hoặc dữ liệu biến động.
- Ngôn ngữ và thị trường.

Ghi nhận những khác biệt và lỗi snapshot.

### Bước 3: Chọn phương thức đích cho từng template

Ví dụ:

- Nội dung biên tập ổn định: SSG.
- Sản phẩm và danh mục: SSR hoặc ISR.
- Phần tương tác: hydration/islands hoặc CSR.
- Trang tài khoản: CSR sau xác thực.

Không nhất thiết chuyển mọi trang sang SSR. Hãy chọn theo dữ liệu và hành vi thực tế.

### Bước 4: Render nội dung quan trọng trong HTML ban đầu

Đưa title, heading, nội dung chính, metadata, canonical và liên kết quan trọng vào response. Nếu trang cần dữ liệu động, lấy dữ liệu ở server hoặc dùng cơ chế cache/revalidation phù hợp.

### Bước 5: Giữ URL và trạng thái HTTP ổn định

Mỗi URL phải trả đúng nội dung khi truy cập trực tiếp. Đảm bảo redirect, 404/410, canonical và robots được tạo ở lớp phù hợp, không phụ thuộc một nhánh JavaScript chỉ chạy sau khi hydrate.

### Bước 6: Triển khai theo nhóm nhỏ

Chọn một template hoặc một tập URL đại diện. Chạy song song kiểm thử HTML ban đầu, DOM sau render, Search Console và hiệu năng. So sánh kết quả trước khi mở rộng.

### Bước 7: Ngừng nhánh dynamic rendering khi đã xác minh

Sau khi bản SSR/SSG/hybrid đáp ứng yêu cầu, chuyển crawler và người dùng sang cùng kiến trúc render. Xóa logic phát hiện bot và rendering server chỉ sau khi xác nhận không còn phụ thuộc vận hành.

### Bước 8: Theo dõi sau migration

Theo dõi:

- Lỗi crawl và index.
- Canonical do Google chọn.
- Nội dung render trong URL Inspection.
- TTFB, LCP, INP và CLS.
- Lỗi JavaScript/hydration.
- Tỷ lệ API lỗi.
- Tính nhất quán giữa HTML ban đầu và DOM sau render.

Giữ khả năng rollback nếu có lỗi diện rộng, nhưng không duy trì hai luồng render lâu hơn mức cần thiết.

## 18. Ví dụ thực hành: chuyển website kiến thức khỏi dynamic rendering

### Hiện trạng

Một website kiến thức dùng SPA. Người dùng nhận app shell và JavaScript; crawler được chuyển sang rendering server để tạo snapshot. Bài viết có nội dung thay đổi theo CMS.

Những vấn đề quan sát được:

- Snapshot đôi khi thiếu phần nội dung mới vì API timeout.
- Máy chủ phải chạy headless browser cho nhiều URL.
- Một số URL dùng metadata cũ do cache snapshot.
- Team phải kiểm tra riêng user-agent crawler và trình duyệt người dùng.
- Tương tác bài viết phụ thuộc một bundle lớn.

### Thiết kế đích

- SSG cho bài viết và trang chủ đề.
- HTML ban đầu có title, H1, nội dung, tác giả, ngày cập nhật và liên kết liên quan.
- JavaScript hydrate phần tìm kiếm, mục lục tương tác và biểu mẫu phản hồi.
- CMS publish kích hoạt build/revalidation cho đúng URL.
- CDN cache HTML và tài nguyên có fingerprint.

### Kết quả cần kiểm chứng

| Tiêu chí | Trước | Sau khi chuyển |
|---|---|---|
| Nội dung bài trong HTML ban đầu | Phụ thuộc snapshot crawler | Có sẵn từ SSG |
| Luồng phục vụ crawler/người dùng | Hai luồng | Một bản HTML nền thống nhất |
| Metadata | Có thể stale theo snapshot | Sinh từ dữ liệu CMS tại build |
| Hạ tầng render | Có rendering server riêng | Build và CDN |
| Tương tác | Bundle lớn cho toàn SPA | Chỉ hydrate component cần thiết |
| Cập nhật | Phải invalidation snapshot | Rebuild/revalidate URL theo sự kiện |

Đây là ví dụ kiến trúc giả định. Hiệu quả thực tế cần được đo bằng dữ liệu triển khai, không thể suy ra chỉ từ việc đổi phương thức render.

## 19. Ví dụ thực hành: trang sản phẩm có dữ liệu động

Một cửa hàng có hàng chục nghìn sản phẩm. Giá và tồn kho thay đổi thường xuyên, trong khi mô tả và thông số ít thay đổi hơn.

Một phương án phù hợp có thể là:

- SSR hoặc ISR cho URL sản phẩm.
- Cache HTML theo thời gian ngắn hoặc revalidate khi dữ liệu quan trọng đổi.
- Trả nội dung sản phẩm, title, canonical và Product structured data trong HTML ban đầu.
- Hydrate bộ chọn biến thể, giỏ hàng và so sánh sản phẩm.
- Dữ liệu cá nhân như giá dành riêng cho tài khoản không đưa vào HTML cache dùng chung.
- URL hết hàng vẫn có nội dung và trạng thái phù hợp; sản phẩm xóa vĩnh viễn trả 404/410 hoặc redirect tương đương.

Với thiết kế này, nội dung công khai có thể được crawler và người dùng tiếp cận ổn định, còn tương tác vẫn dùng JavaScript.

## 20. Những lỗi thường gặp khi chọn cách render

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chọn dynamic rendering làm kiến trúc dài hạn | Hai luồng nội dung và hạ tầng khó duy trì | Lập lộ trình SSR/SSG/hybrid |
| Cho rằng Google không chạy JavaScript | Quyết định kiến trúc dựa trên giả định cũ | Dùng tài liệu hiện hành và kiểm tra render |
| Cho rằng mọi crawler đều chạy JavaScript | Bot khác có thể không thấy nội dung | Cung cấp HTML có nội dung cho trang công khai |
| Chỉ kiểm tra DOM sau render | Bỏ qua lỗi trong HTML ban đầu | Kiểm tra cả response và rendered DOM |
| SSR nhưng hydrate toàn bộ app nặng | Nội dung hiện sớm nhưng tương tác chậm | Giảm JS, partial hydration, code splitting |
| SSG nhưng không cập nhật cache | Nội dung cũ sau publish | Revalidation và kiểm soát invalidation |
| Canonical khác giữa HTML và JS | Tín hiệu URL chuẩn mâu thuẫn | Khai báo cùng giá trị từ đầu |
| Đặt noindex trong HTML ban đầu rồi xóa bằng JS | Google có thể bỏ qua render/JS | Không đặt noindex nếu trang cần index |
| SPA trả 200 cho URL không tồn tại | Soft 404 | Trả status đúng hoặc route lỗi về endpoint 404 |
| Link chỉ có click handler | Khó khám phá và truy cập | Dùng anchor href thực |
| Dùng hash route cho trang SEO | URL nội dung khó được crawl | Dùng History API và route chuẩn |
| Nội dung phụ thuộc cookie/local storage | Crawler không có trạng thái như người dùng | Cung cấp nội dung công khai không phụ thuộc phiên |
| Tài nguyên JS bị chặn | Nội dung không render | Mở tài nguyên thiết yếu và kiểm tra log |
| Dynamic rendering tạo nội dung khác cho bot | Nguy cơ cloaking | Giữ nội dung tương đương hoặc loại bỏ nhánh bot |

Google lưu ý nếu HTML ban đầu có noindex, hệ thống có thể bỏ qua render và thực thi JavaScript; vì vậy không đặt noindex trong HTML ban đầu nếu trang cần được index.

## 21. Checklist lựa chọn và kiểm tra phương thức render

### Kiến trúc và mục tiêu

- [ ] Đã phân loại URL theo loại nội dung, mức tương tác và tần suất cập nhật.
- [ ] Đã xác định trang nào cần index và trang nào riêng tư.
- [ ] Đã chọn SSR, SSG, CSR hoặc hybrid theo nhu cầu thực tế.
- [ ] Dynamic rendering chỉ còn là giải pháp chuyển tiếp nếu chưa thể thay thế ngay.
- [ ] Đã tính chi phí render server, build, cache và JavaScript phía client.

### Crawler và nội dung

- [ ] Nội dung chính có trong HTML ban đầu hoặc được render ổn định.
- [ ] Googlebot và crawler mục tiêu truy cập được tài nguyên cần thiết.
- [ ] URL mở trực tiếp trả đúng trang.
- [ ] Title, meta description, canonical và robots nhất quán.
- [ ] Canonical không bị JavaScript đổi sang giá trị khác.
- [ ] Liên kết điều hướng dùng anchor có href thực.
- [ ] SPA dùng History API thay cho hash route nội dung.
- [ ] Structured data phản ánh đúng nội dung và được kiểm tra.
- [ ] Trang lỗi trả status phù hợp, không biến thành soft 404.
- [ ] Nội dung không phụ thuộc cookie, local storage hoặc quyền trình duyệt không thiết yếu.

### Trải nghiệm người dùng và hiệu năng

- [ ] Nội dung quan trọng hiển thị sớm trên thiết bị di động.
- [ ] JavaScript được chia nhỏ và chỉ tải khi cần.
- [ ] Hydration không làm giao diện trông sẵn sàng nhưng chưa thể tương tác.
- [ ] Có kiểm tra hydration mismatch.
- [ ] Cache và invalidation phản ánh đúng dữ liệu mới.
- [ ] TTFB, LCP, INP và CLS được theo dõi.
- [ ] Lazy loading không làm mất nội dung cần thiết.

### Migration và giám sát

- [ ] Có danh sách URL/template đang dùng dynamic rendering.
- [ ] Đã so sánh HTML người dùng với snapshot crawler.
- [ ] Có phương án SSR/SSG/hybrid cho từng nhóm URL.
- [ ] Đã thử trên tập URL đại diện trước khi mở rộng.
- [ ] Đã kiểm tra URL Inspection và rendered HTML.
- [ ] Có log lỗi render, API, hydration và cache.
- [ ] Có kế hoạch ngừng rendering server và bot detection sau khi chuyển đổi.
- [ ] Có phương án rollback nếu migration gây lỗi diện rộng.

## 22. Tài liệu tham khảo và nguyên tắc cập nhật

Hướng dẫn về JavaScript, rendering và crawler được cập nhật theo thay đổi của trình duyệt và công cụ tìm kiếm. Khi thiết kế hoặc migration, nên đối chiếu các nguồn chính thức sau:

- Google Search Central, Understand the JavaScript SEO basics (cập nhật 04-03-2026): https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics
- Google Search Central, Dynamic rendering as a workaround (cập nhật 10-12-2025): https://developers.google.com/search/docs/crawling-indexing/javascript/dynamic-rendering
- Google Search Central, Fix Search-related JavaScript problems: https://developers.google.com/search/docs/crawling-indexing/javascript/fix-search-javascript
- Google Search Central, JavaScript SEO documentation updates: https://developers.google.com/search/updates
- web.dev, Rendering on the web (cập nhật 05-01-2026): https://web.dev/articles/rendering-on-the-web
- Google Search Central, URL structure best practices: https://developers.google.com/search/docs/crawling-indexing/url-structure

Các nguyên tắc cần nhớ:

- Google có thể render JavaScript, nhưng quá trình crawl, render và index là các bước riêng.
- Dynamic rendering là workaround đã bị deprecated/không được khuyến nghị như giải pháp dài hạn.
- SSR, static rendering và hydration là các hướng thay thế được Google khuyến nghị.
- Không phải mọi bot đều chạy JavaScript.
- HTML ban đầu đầy đủ giúp người dùng, crawler và các hệ thống xem trước tiếp cận nội dung ổn định.
- Canonical, robots, metadata, status code và liên kết phải nhất quán giữa các giai đoạn render.
- Phương thức render phải cân bằng crawlability, trải nghiệm người dùng, chi phí và khả năng vận hành.

## Kết luận

Dynamic rendering có thể giúp crawler đọc nội dung JavaScript trong một số tình huống, nhưng nó tạo thêm nhánh phục vụ riêng, máy chủ render, nhận diện bot, snapshot và rủi ro sai khác nội dung. Google hiện xem đây là workaround không phù hợp làm giải pháp dài hạn. Kiến trúc bền vững nên tạo HTML có nội dung cốt lõi ngay từ server hoặc build khi phù hợp, rồi dùng JavaScript để bổ sung tương tác.

Hãy chọn SSG cho nội dung ổn định, SSR hoặc ISR cho trang công khai có dữ liệu thay đổi, CSR cho ứng dụng riêng tư hoặc phần tương tác, và hybrid rendering khi website có nhiều loại URL. Dù chọn mô hình nào, hãy kiểm tra HTML ban đầu, DOM sau render, metadata, canonical, HTTP status, liên kết, structured data, hiệu năng và tính nhất quán. Quyết định tốt là quyết định mà crawler hiểu đúng trang, người dùng thấy nội dung sớm và đội kỹ thuật có thể duy trì trong dài hạn.
