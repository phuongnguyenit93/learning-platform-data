# So sánh kiểm tra trình duyệt, crawl có render và dữ liệu công cụ tìm kiếm

JavaScript cho phép website tạo giao diện động, tải dữ liệu theo nhu cầu và cập nhật nội dung mà không cần tải lại toàn bộ trang. Tuy nhiên, những nội dung mà người dùng nhìn thấy trong trình duyệt, những gì crawler thu thập được và những gì công cụ tìm kiếm lưu trong chỉ mục có thể khác nhau.

Một trang mở bình thường trên Chrome không chứng minh rằng bot tìm kiếm có thể tải và xử lý đầy đủ nội dung. Một crawler SEO hiển thị được trang sau khi render cũng không chứng minh Google đã chọn URL đó để lập chỉ mục. Ngược lại, dữ liệu Search Console cho biết cách Google đã xử lý URL trong phạm vi báo cáo, nhưng không phải lúc nào cũng phản ánh trạng thái mới nhất của trình duyệt tại thời điểm kiểm tra.

Bài học này so sánh ba lớp bằng chứng: kiểm tra trực tiếp trên trình duyệt, crawl có render JavaScript và dữ liệu từ công cụ tìm kiếm. Người học sẽ biết mỗi lớp có thể xác minh điều gì, giới hạn ra sao, cách kết hợp chúng để tìm nguyên nhân lỗi và cách xây dựng quy trình kiểm tra trước cũng như sau khi phát hành thay đổi.

## 1. Ba lớp kiểm tra và câu hỏi chúng trả lời

Có thể chia hoạt động kiểm tra SEO cho website JavaScript thành ba lớp:

1. **Kiểm tra trình duyệt:** người dùng và trình duyệt thông thường nhận được gì khi mở trang?
2. **Crawl có render:** một crawler tải URL, thực thi JavaScript và nhìn thấy nội dung nào sau khi render?
3. **Dữ liệu công cụ tìm kiếm:** Google đã crawl, xử lý, chọn canonical, index và hiển thị URL ra sao?

Ba lớp này bổ sung cho nhau. Chúng không thay thế lẫn nhau vì mỗi lớp quan sát một thời điểm, một môi trường và một phần khác nhau của quá trình.

| Lớp kiểm tra | Câu hỏi chính | Bằng chứng tiêu biểu | Giới hạn |
|---|---|---|---|
| Trình duyệt | Người dùng có nhìn thấy và thao tác được không? | DOM, screenshot, Network, Console, HTML response | Trình duyệt có cookie, trạng thái và môi trường riêng |
| Crawler có render | Bot mô phỏng có tải và render được nội dung không? | HTML sau render, link, status, tài nguyên, lỗi JavaScript | Không hoàn toàn giống Googlebot hoặc hệ thống index của Google |
| Công cụ tìm kiếm | Google đã xử lý URL như thế nào? | URL Inspection, Page Indexing, Search Console Performance, Crawl Stats | Dữ liệu có độ trễ, phạm vi báo cáo và giới hạn lấy mẫu |

### 1.1. Không có một công cụ duy nhất trả lời mọi câu hỏi

Ví dụ, một trang sản phẩm không xuất hiện trên Google:

- Trình duyệt cho thấy tên, giá và mô tả sản phẩm.
- Crawler render cũng nhìn thấy nội dung và liên kết.
- Search Console báo URL đã crawl nhưng hiện chưa được index.

Trong trường hợp này, vấn đề có thể không nằm ở việc JavaScript không render. Cần kiểm tra canonical, nội dung trùng lặp, chất lượng, trạng thái index và các tín hiệu khác.

Ngược lại, trình duyệt hiển thị đầy đủ nhưng crawler render không thấy nội dung. Khi đó cần điều tra việc tải API, thực thi JavaScript, tài nguyên bị chặn hoặc khác biệt giữa môi trường người dùng và crawler.

### 1.2. Phân biệt khả năng hiển thị với khả năng được lập chỉ mục

Một trang có thể:
- Hiển thị tốt trong trình duyệt.
- Render tốt trong crawler.
- Có thể crawl và index về mặt kỹ thuật.
- Nhưng vẫn không được Google chọn để lập chỉ mục.

Đó là các trạng thái khác nhau. Khi báo cáo, cần nêu rõ đang xác minh khả năng truy cập, khả năng render, indexability hay quyết định indexing.

## 2. Kiểm tra trực tiếp trên trình duyệt

Trình duyệt là điểm bắt đầu để hiểu trải nghiệm thực tế. Với Chrome hoặc Edge, có thể dùng View Source, DevTools, Elements, Network, Console và chế độ thiết bị để kiểm tra cách trang được tải và hiển thị.

### 2.1. View Source và DOM sau khi JavaScript chạy

Hai khái niệm này cần được phân biệt:

- **View Source:** hiển thị HTML response ban đầu mà trình duyệt nhận từ server.
- **DOM trong Elements:** hiển thị cấu trúc tài liệu sau khi trình duyệt phân tích HTML và JavaScript có thể đã thay đổi nó.

Ví dụ, server trả về:

~~~html
<div id="product-root"></div>
<script src="/assets/product.js"></script>
~~~

Sau khi JavaScript thực thi, DOM có thể trở thành:

~~~html
<div id="product-root">
  <h1>Giày chạy trail A</h1>
  <p>Giày chạy địa hình dành cho người mới.</p>
  <a href="/huong-dan/chon-size/">Hướng dẫn chọn size</a>
</div>
~~~

Nếu chỉ xem View Source, người kiểm tra có thể không thấy nội dung được tạo sau render. Nếu chỉ xem Elements, họ có thể bỏ qua thực tế rằng HTML ban đầu gần như rỗng và trang phụ thuộc hoàn toàn vào JavaScript.

Vì vậy, cần so sánh cả response ban đầu và DOM cuối cùng.

### 2.2. Kiểm tra nội dung quan trọng trong DOM

Trong tab Elements, xác minh:
- Tiêu đề chính có xuất hiện không?
- Nội dung chính có đầy đủ không?
- Heading có đúng thứ tự và cấu trúc không?
- Anchor có href thực tế không?
- Ảnh có src hoặc cơ chế tải phù hợp không?
- Meta robots và canonical có đúng không?
- Nội dung có bị thay đổi sau khi route chuyển trang không?
- Có phần tử ẩn hoặc nội dung chỉ xuất hiện sau thao tác không?

Không chỉ kiểm tra xem chữ có xuất hiện trên màn hình. Hãy xác nhận nội dung có nằm trong DOM, có ngữ nghĩa HTML phù hợp và có thể truy cập mà không cần một hành động không phù hợp với crawler.

### 2.3. Kiểm tra Network

Tab Network cho biết trình duyệt yêu cầu những tài nguyên nào và phản hồi ra sao.

Nên kiểm tra:
- Document request và status code.
- JavaScript bundle.
- CSS.
- API/XHR/fetch.
- Ảnh và tài nguyên media.
- Request bị block hoặc thất bại.
- Thời gian phản hồi.
- Redirect.
- Cache.
- Request có bị hủy khi chuyển route không.

Ví dụ, HTML ban đầu tải thành công nhưng API sản phẩm trả 403 hoặc 500. Người dùng đăng nhập có thể vẫn nhìn thấy dữ liệu từ cache hoặc request khác, trong khi khách chưa đăng nhập hoặc crawler không có cookie sẽ thấy trang rỗng.

Hãy lọc theo Fetch/XHR và kiểm tra response body, không chỉ nhìn màu trạng thái request.

### 2.4. Kiểm tra Console

Console có thể chỉ ra:
- JavaScript exception.
- ReferenceError hoặc TypeError.
- Lỗi hydration.
- Lỗi CORS.
- Promise rejection.
- Lỗi parse JSON.
- Resource loading error.
- Cảnh báo về component hoặc API.

Một lỗi không nhất thiết làm hỏng toàn bộ trang. Tuy nhiên, nếu lỗi xảy ra trước khi component nội dung chính được render, crawler có thể chỉ nhận được khung giao diện.

Ghi lại lỗi cùng URL, thời điểm, trạng thái đăng nhập và thao tác tái hiện. Đừng chỉ chụp một ảnh console mà không ghi rõ request hoặc component liên quan.

### 2.5. Kiểm tra bằng trình duyệt ở trạng thái sạch

Cookie và local storage có thể làm kết quả khác nhau. Hãy kiểm tra:
- Cửa sổ riêng tư hoặc profile sạch.
- Người dùng chưa đăng nhập.
- Người dùng đã đăng nhập nếu nội dung phụ thuộc quyền.
- Không có cache cũ.
- Không có extension làm thay đổi trang.
- Consent cookie ở trạng thái chưa chấp thuận và đã chấp thuận.
- Locale và vị trí được chọn rõ ràng.

Không xóa dữ liệu trình duyệt của người dùng hoặc thay đổi tài khoản đang sử dụng mà chưa cân nhắc tác động. Có thể dùng profile kiểm thử riêng để tái hiện môi trường sạch.

### 2.6. Kiểm tra giao diện di động

Google chủ yếu dùng phiên bản di động của nội dung để lập chỉ mục theo mobile-first indexing. Vì vậy, cần kiểm tra:
- Nội dung chính có tồn tại trên mobile không?
- Menu và liên kết có hoạt động không?
- Nội dung có bị ẩn sau tab hoặc click không?
- API có tải trong viewport và điều kiện mobile không?
- Lazy loading có hoạt động khi cuộn?
- Layout có làm nội dung quan trọng bị loại khỏi DOM không?
- Meta robots và canonical có nhất quán giữa các phiên bản không?

DevTools Device Toolbar hữu ích để mô phỏng viewport và thiết bị, nhưng không biến trình duyệt thành Googlebot. Đây là kiểm tra trải nghiệm và responsive, không phải bằng chứng Google đã crawl URL theo cùng cách.

## 3. Cách đọc HTML response và DOM đã render

Để phân tích trang JavaScript, cần hiểu đường đi từ server response đến DOM cuối cùng.

### 3.1. Server response

Server có thể trả:
- HTML đầy đủ với nội dung chính.
- HTML khung và bundle JavaScript.
- Nội dung một phần.
- Trang lỗi hoặc trang yêu cầu đăng nhập.
- Redirect đến URL khác.

Nếu server-rendered HTML chứa nội dung chính, crawler và trình duyệt có cơ sở tốt để xử lý nội dung ngay từ response ban đầu.

Nếu HTML chỉ có một root element rỗng, việc khám phá nội dung phụ thuộc vào bước render JavaScript.

### 3.2. DOM sau render

DOM sau render là cấu trúc trình duyệt xây dựng sau khi:
1. Nhận HTML.
2. Phân tích document.
3. Tải các tài nguyên cần thiết.
4. Thực thi JavaScript.
5. Nhận dữ liệu API.
6. Tạo hoặc cập nhật node.
7. Hoàn tất các bước render tiếp theo.

Nội dung có thể tiếp tục thay đổi sau lần render đầu, chẳng hạn khi API hoàn tất hoặc người dùng cuộn trang. Do đó cần ghi rõ thời điểm chụp DOM và điều kiện thực thi.

### 3.3. Nội dung trong DOM nhưng không có trong HTML ban đầu

Điều này không mặc nhiên là lỗi SEO. Google có thể render JavaScript để xử lý nội dung. Tuy nhiên, việc phụ thuộc hoàn toàn vào client-side rendering làm tăng các điểm có thể thất bại:
- JavaScript không tải được.
- API không truy cập được.
- Render bị lỗi.
- Nội dung phụ thuộc cookie hoặc tương tác.
- Bot không phát hiện được URL tiếp theo.
- Nội dung tải quá muộn hoặc bị timeout trong môi trường crawl.

Với nội dung quan trọng như tiêu đề, mô tả, sản phẩm và liên kết chính, server-side rendering hoặc static rendering thường giúp giảm phụ thuộc và tăng độ ổn định.

### 3.4. Nội dung hiển thị bằng CSS

Một phần tử có thể tồn tại trong DOM nhưng bị ẩn bằng CSS. Ngược lại, nội dung có thể nhìn thấy nhưng cấu trúc HTML thiếu ngữ nghĩa.

Hãy kiểm tra:
- Computed style.
- display và visibility.
- Kích thước và vị trí.
- ARIA state.
- Nội dung có bị che bởi overlay không.
- Nội dung có được thêm sau click không.

Không kết luận chỉ dựa vào DOM hoặc screenshot riêng lẻ. Cần xác minh cả nội dung, cấu trúc và khả năng truy cập.

## 4. Crawl có render JavaScript là gì?

Crawler có render là công cụ tự động tải URL, có thể thực thi JavaScript bằng trình duyệt headless hoặc engine render, sau đó phân tích HTML/DOM cuối cùng.

Một số crawler hỗ trợ hai chế độ:
- **HTML crawl:** tải và phân tích response ban đầu.
- **JavaScript rendering crawl:** tải trang, thực thi JavaScript rồi phân tích DOM sau render.

So sánh hai chế độ giúp xác định nội dung hoặc liên kết nào chỉ xuất hiện sau JavaScript.

### 4.1. Crawler render thường thu thập dữ liệu gì?

Tùy công cụ, crawler có thể cung cấp:
- URL được phát hiện.
- Mã phản hồi HTTP.
- HTML response.
- HTML đã render.
- Title và meta description.
- Meta robots.
- Canonical.
- Heading.
- Internal links và external links.
- Hình ảnh và thuộc tính alt.
- Structured data.
- Tài nguyên tải thành công hoặc thất bại.
- Screenshot.
- Thời gian render.
- Lỗi JavaScript hoặc console.
- Redirect và canonical target.

Không phải crawler nào cũng hỗ trợ tất cả trường dữ liệu. Cần xem rõ chế độ render, engine, user-agent, thời gian chờ và giới hạn của phiên bản công cụ.

### 4.2. Vì sao cần crawl cả HTML và rendered HTML?

Giả sử:
- HTML crawl phát hiện 1.000 URL.
- Rendered crawl phát hiện 1.200 URL.
- 200 URL mới được tìm thấy từ menu hoặc nội dung được tạo bằng JavaScript.

Điều này cho thấy JavaScript bổ sung đường khám phá. Tuy nhiên, cần kiểm tra những URL đó có thực sự cần crawl, có href và có giá trị hay chỉ là URL trạng thái hoặc tracking.

Ngược lại, nếu HTML crawl thấy nội dung chính nhưng rendered crawl không thấy, có thể JavaScript đã xóa hoặc thay thế nội dung sai cách.

### 4.3. Cấu hình crawler

Trước khi chạy, xác định:
- User-agent.
- Rendering engine.
- Viewport.
- Cookie và authentication.
- Thời gian chờ.
- Số URL đồng thời.
- Quy tắc crawl.
- robots.txt có được tuân thủ không.
- Có tải CSS, JS, API và ảnh không.
- Có lưu HTML response và DOM sau render không.

Cấu hình không phù hợp có thể tạo kết quả sai. Ví dụ crawler không thực thi JavaScript nhưng người phân tích lại dùng kết quả đó để kết luận nội dung không thể crawl.

### 4.4. Chờ render và điều kiện tải nội dung

Không phải mọi trang đều hoàn tất khi sự kiện load hoặc DOMContentLoaded xảy ra. Ứng dụng có thể tải API sau đó.

Các chiến lược chờ phổ biến:
- DOMContentLoaded.
- Load event.
- Network idle.
- Selector cụ thể.
- Khoảng thời gian chờ bổ sung.

Mỗi chiến lược có giới hạn:
- Chờ quá ngắn có thể bỏ sót nội dung.
- Chờ quá lâu làm crawl chậm và dễ timeout.
- Network idle không phù hợp với trang có polling hoặc kết nối liên tục.
- Selector có thể không tồn tại khi trang lỗi.

Nên chọn điều kiện dựa trên cách ứng dụng thực sự tải nội dung, đồng thời ghi rõ cấu hình để kết quả có thể lặp lại.

### 4.5. Crawler render không phải Googlebot

Crawler có render thường sử dụng engine và môi trường riêng. Dù có thể giả lập user-agent Googlebot, điều đó không khiến toàn bộ hành vi của nó giống hạ tầng Google.

Khác biệt có thể đến từ:
- Phiên bản Chromium.
- IP và vùng mạng.
- DNS hoặc CDN.
- JavaScript support.
- Thời gian render.
- Cookie và consent.
- Cách xử lý robots.txt.
- Tải tài nguyên bên thứ ba.
- Ngưỡng timeout.
- Hàng đợi render và lịch crawl.

Hãy dùng crawler để tìm lỗi và mẫu vấn đề. Dùng công cụ của Google để xác minh cách Google nhìn nhận URL.

## 5. Kiểm tra liên kết và khả năng khám phá trong rendered crawl

Một trang có nội dung sau render nhưng liên kết không có ngữ nghĩa hoặc chỉ hoạt động khi click vẫn có thể khó được bot khám phá.

### 5.1. Liên kết HTML có href

Dạng liên kết nên dùng cho điều hướng:

~~~html
<a href="/huong-dan/chon-size/">Hướng dẫn chọn size</a>
~~~

Crawler có thể trích xuất URL từ href và theo liên kết nếu được cấu hình cho phép.

### 5.2. Phần tử chỉ có click handler

Ví dụ:

~~~html
<div onclick="location.href='/huong-dan/chon-size/'">
  Hướng dẫn chọn size
</div>
~~~

Đây là hành vi phụ thuộc JavaScript và không có ngữ nghĩa liên kết HTML thông thường. Với điều hướng đến URL, dùng phần tử a; với hành động trong giao diện, dùng button.

### 5.3. Liên kết được tạo sau thao tác

Một danh sách sản phẩm chỉ được tạo sau khi người dùng nhấn “Xem thêm” có thể không xuất hiện trong lần crawl đầu nếu bot không thực hiện thao tác đó.

Có thể cải thiện bằng:
- Cung cấp URL phân trang crawlable.
- Dùng liên kết href đến trang tiếp theo.
- Render các liên kết quan trọng trong HTML.
- Không phụ thuộc hoàn toàn vào click để khám phá nội dung cốt lõi.
- Giữ đường đi thay thế cho nội dung tải thêm.

Infinite scroll có thể hỗ trợ trải nghiệm người dùng, nhưng cần URL phân trang hoặc cơ chế liên kết rõ để bot khám phá các phần nội dung.

### 5.4. Kiểm tra link trong HTML và DOM

So sánh:
- Số liên kết trong HTML response.
- Số liên kết sau render.
- Các URL chỉ xuất hiện sau JavaScript.
- Các URL bị thay đổi hoặc mất sau hydration.
- Anchor text và href.
- Mã phản hồi của URL đích.

Nếu số lượng liên kết tăng mạnh sau render, hãy kiểm tra xem ứng dụng có tạo nhiều URL filter, sort hoặc tracking không cần thiết hay không.

## 6. Tài nguyên JavaScript, CSS và API

Googlebot cần truy cập tài nguyên cần thiết để render nội dung. Nếu tài nguyên bị chặn, lỗi hoặc không tải được, DOM mà Google xử lý có thể thiếu thông tin.

### 6.1. Kiểm tra JavaScript bundle

Xác minh:
- File JS trả 200.
- MIME type phù hợp.
- Không bị robots.txt chặn ngoài ý muốn.
- Không bị lỗi tải do CDN.
- Không bị trả về HTML fallback thay vì JavaScript.
- Bundle tương thích với môi trường render.
- Không có exception làm dừng render nội dung chính.

Một bundle tải thành công không đảm bảo nội dung render đúng. Cần kiểm tra DOM cuối cùng và lỗi runtime.

### 6.2. Kiểm tra CSS

CSS thường không tạo nội dung văn bản, nhưng có thể ảnh hưởng đến cách Google render và hiểu bố cục. Nếu CSS quan trọng bị chặn hoặc lỗi:
- Layout có thể khác.
- Nội dung có thể bị ẩn.
- Thành phần có thể chồng lấp.
- Responsive behavior có thể hỏng.
- Screenshot có thể khác trải nghiệm thực tế.

Không chặn CSS cần thiết chỉ để giảm crawl. Kiểm tra tài nguyên nào thực sự cần cho trang và tài nguyên nào có thể loại bỏ.

### 6.3. Kiểm tra API

Ứng dụng có thể lấy dữ liệu sản phẩm, giá hoặc nội dung từ API. Cần xác minh:
- Endpoint công khai có truy cập được không?
- Có yêu cầu cookie hoặc token phiên không?
- CORS có cho phép request từ trang không?
- Response có đúng JSON schema không?
- API có giới hạn rate hoặc chặn bot không?
- Dữ liệu có phụ thuộc vị trí hoặc trạng thái đăng nhập không?
- Request có hoàn thành trong thời gian render không?

Không đưa dữ liệu bí mật hoặc token cá nhân vào request công khai chỉ để bot đọc được. Nội dung cần index nên được cung cấp qua URL công khai và cơ chế truy cập phù hợp.

### 6.4. API phụ thuộc cookie hoặc session

Ví dụ:
- Người dùng đã đăng nhập nhìn thấy giá thành viên.
- Người dùng chưa đăng nhập chỉ thấy placeholder.
- Crawler không có session nên API trả 401.
- DOM sau render không có thông tin sản phẩm.

Cần quyết định thông tin nào là công khai và cần xuất hiện trong Search. Nếu nội dung quan trọng chỉ tồn tại sau đăng nhập, nó không phải nội dung công khai có thể index. Nếu trang sản phẩm công khai cần hiển thị giá cơ bản, hãy cung cấp dữ liệu đó mà không phụ thuộc phiên cá nhân.

### 6.5. Tài nguyên bên thứ ba

Widget đánh giá, bản đồ, video hoặc chat có thể tải từ domain khác. Nếu chúng lỗi, không nên để nội dung cốt lõi của trang phụ thuộc vào widget đó.

Tách nội dung chính khỏi thành phần bổ sung:
- Tên và mô tả sản phẩm nên có đường render ổn định.
- Widget đánh giá có thể tải sau.
- Bản đồ có thể là thành phần bổ sung.
- Chat không nên che hoặc thay thế nội dung chính.

## 7. Lazy loading, infinite scroll và nội dung theo tương tác

Các kỹ thuật tải nội dung theo nhu cầu giúp hiệu suất tốt hơn, nhưng cần bảo đảm nội dung quan trọng có thể được khám phá.

### 7.1. Lazy loading hình ảnh

Dùng loading="lazy" cho hình ảnh ngoài viewport có thể giảm tải ban đầu. Tuy nhiên:
- Ảnh hero hoặc ảnh chính trong viewport đầu không nên bị trì hoãn quá mức.
- Cần cung cấp src hoặc srcset phù hợp.
- Không chỉ đặt URL trong data-src mà không có cơ chế tải có thể hoạt động khi render.
- Alt cần mô tả phù hợp.
- Kiểm tra ảnh sau khi scroll hoặc trong crawler render.

Lazy loading hình ảnh không nên làm mất nội dung văn bản hoặc liên kết chính.

### 7.2. Lazy loading nội dung

Nếu nội dung chính chỉ được tải sau khi cuộn, click hoặc một tương tác, bot có thể không nhìn thấy nội dung đó trong lần render ban đầu.

Với nội dung cần index:
- Render nội dung quan trọng sớm.
- Cung cấp URL riêng cho từng phần khi có ý nghĩa độc lập.
- Dùng liên kết crawlable để chuyển đến trang tiếp theo.
- Tránh phụ thuộc vào scroll event như điều kiện duy nhất.
- Kiểm tra rendered HTML ở nhiều độ sâu cuộn nếu crawler hỗ trợ.

### 7.3. Infinite scroll

Infinite scroll có thể tạo trải nghiệm liền mạch nhưng không nên là cách duy nhất để khám phá toàn bộ danh sách.

Có thể triển khai:
- Trang phân trang có URL riêng.
- Nút “Xem thêm” có liên kết hoặc route rõ.
- Cập nhật URL khi người dùng chuyển phần nếu phù hợp.
- Giữ các trang phân trang có thể tải trực tiếp.
- Cung cấp liên kết đến trang tiếp theo.

Không tạo một URL mới cho mỗi pixel cuộn hoặc mỗi lần tải dữ liệu nếu không có nội dung riêng.

### 7.4. Tab, accordion và nội dung ẩn

Nội dung trong tab hoặc accordion có thể tồn tại trong DOM nhưng bị ẩn cho đến khi người dùng mở. Điều đó không tự động khiến nội dung không thể được xử lý.

Cần kiểm tra:
- Nội dung có được tải trong HTML/DOM không?
- Có phải click mới tạo nội dung không?
- Có bị yêu cầu đăng nhập không?
- Có bị loại bỏ khi tab chưa mở không?
- Có thể truy cập bằng bàn phím và công nghệ hỗ trợ không?

Với nội dung cốt lõi, nên cung cấp trong DOM và không phụ thuộc hoàn toàn vào thao tác để tạo nội dung.

## 8. Google xử lý JavaScript như thế nào?

Google có thể crawl, render và xử lý JavaScript. Tuy nhiên, quá trình này gồm nhiều bước và không phải mọi URL đều được render ngay sau khi crawl.

### 8.1. Crawl và render là hai giai đoạn có thể tách biệt

Ở mức khái quát:
1. Googlebot lấy URL và phản hồi ban đầu.
2. Hệ thống phân tích các tín hiệu và tài nguyên.
3. URL có thể được đưa vào hàng đợi render.
4. Web Rendering Service (WRS) thực thi JavaScript trong môi trường Chromium.
5. HTML sau render được xử lý để trích xuất nội dung và liên kết.
6. Nội dung tiếp tục được đánh giá cho chỉ mục.

Thời điểm render có thể khác thời điểm crawl ban đầu. Không nên giả định mọi URL đều được render tức thì hoặc có cùng thời gian chờ.

### 8.2. Googlebot và Web Rendering Service

Google sử dụng môi trường render dựa trên Chromium để xử lý JavaScript. Tuy nhiên, môi trường này không giống hệt phiên Chrome đang mở trên máy của người dùng:
- Không có tài khoản cá nhân của người dùng.
- Không nên dựa vào cookie phiên để cung cấp nội dung công khai.
- Có giới hạn và chính sách tải tài nguyên.
- Có thể không truy cập được endpoint yêu cầu xác thực.
- Có thể xử lý khác với extension hoặc cấu hình trình duyệt cá nhân.

Vì vậy, kiểm tra trang trong Chrome không đủ để chứng minh WRS nhận cùng DOM.

### 8.3. Mobile-first indexing

Google chủ yếu sử dụng phiên bản di động của nội dung để lập chỉ mục. Điều này có nghĩa:
- Nội dung chính trên mobile cần tương đương với nội dung cần index.
- Structured data cần nhất quán.
- Meta robots và canonical cần đúng.
- Liên kết chính cần có thể khám phá.
- Tài nguyên cần render không bị chặn.

Nếu desktop hiển thị nội dung đầy đủ nhưng mobile chỉ có teaser hoặc nội dung bị ẩn không tải, Google có thể không xử lý được toàn bộ thông tin mà website mong muốn.

### 8.4. Render không bảo đảm index

Ngay cả khi WRS render thành công, Google vẫn có thể:
- Chọn canonical khác.
- Không index URL.
- Đánh giá nội dung trùng lặp.
- Xếp trang vào nhóm crawled currently not indexed.
- Không hiển thị trang cho truy vấn mục tiêu.

Render thành công chỉ chứng minh một phần quá trình. Cần kiểm tra trạng thái index và chất lượng nội dung riêng.

## 9. Dữ liệu từ công cụ tìm kiếm

Dữ liệu công cụ tìm kiếm giúp hiểu Google đã nhìn nhận URL ra sao. Với Google Search, Google Search Console là nguồn chính để kiểm tra URL, trạng thái lập chỉ mục và hiệu suất.

### 9.1. URL Inspection

URL Inspection cung cấp thông tin về một URL cụ thể trong dữ liệu Google đã biết và có thể cho phép kiểm tra trực tiếp phiên bản hiện tại.

Thông tin có thể gồm:
- Trạng thái URL trong Google index.
- Lần crawl gần nhất nếu có.
- URL có được crawl hay không.
- Indexing có được phép không.
- User-declared canonical.
- Google-selected canonical.
- Sitemap hoặc trang giới thiệu URL nếu được báo cáo.
- Một số thông tin về phản hồi và tài nguyên.

Giao diện và trường dữ liệu có thể thay đổi theo thời gian hoặc loại URL. Hãy đọc phần chi tiết đang được cung cấp trong Search Console thay vì giả định mọi URL đều có đầy đủ trường giống nhau.

### 9.2. Indexed version và Live Test

Cần phân biệt hai chế độ:

- **Indexed version:** phản ánh phiên bản Google đã crawl và xử lý gần nhất trong chỉ mục.
- **Live Test:** kiểm tra khả năng truy cập và trạng thái hiện tại của URL tại thời điểm kiểm tra.

Live Test thành công không có nghĩa Google đã index URL. Nó cũng không chứng minh URL sẽ được chọn làm canonical hoặc xuất hiện trên SERP.

Indexed version có thể cũ hơn bản hiện tại nếu website vừa triển khai thay đổi. Khi thấy khác biệt, hãy so sánh thời điểm crawl và nội dung thực tế.

### 9.3. Xem trang đã crawl

Tùy loại URL và giao diện Search Console, có thể xem thông tin về HTML, screenshot hoặc tài nguyên được tải trong lần kiểm tra. Những dữ liệu này giúp tìm:
- Nội dung Google nhận được.
- Thành phần không render.
- Tài nguyên không tải.
- Khác biệt giữa HTML và trang hiển thị.
- Lỗi hoặc hạn chế truy cập.

Không phải mọi URL hoặc lần kiểm tra đều cung cấp đầy đủ screenshot, HTML hay resource list. Nếu không có dữ liệu này, kết hợp Live Test, crawler render và server logs.

### 9.4. Page Indexing report

Page Indexing report phân nhóm URL theo trạng thái lập chỉ mục. Một số trạng thái thường gặp:
- Indexed.
- Crawled – currently not indexed.
- Discovered – currently not indexed.
- Blocked by robots.txt.
- Excluded by noindex.
- Duplicate, Google chose different canonical than user.
- Alternate page with proper canonical tag.
- Page with redirect.
- Not found (404).
- Soft 404.
- Server error (5xx).

Tên và cách nhóm có thể thay đổi. Cần đọc ví dụ URL và nguyên nhân của từng nhóm.

### 9.5. Search Console Performance

Báo cáo Performance cung cấp dữ liệu hiển thị và nhấp trong Google Search theo các chiều như:
- Query.
- Page.
- Country.
- Device.
- Search appearance.
- Date.

Dữ liệu này giúp biết URL có xuất hiện và nhận lượt nhấp hay không. Nó không cho biết chính xác DOM nào được render hoặc tài nguyên JavaScript nào đã tải.

Một trang có impression bằng 0 không đủ để kết luận JavaScript render lỗi. Có thể trang chưa được index, không có nhu cầu tìm kiếm, không đạt thứ hạng hiển thị hoặc dữ liệu nằm ngoài phạm vi báo cáo.

### 9.6. Crawl Stats và server logs

Crawl Stats cho biết hoạt động crawl của Googlebot ở cấp site/host trong phạm vi báo cáo, chẳng hạn request, thời gian phản hồi và loại phản hồi.

Server logs giúp xác minh:
- Googlebot đã yêu cầu URL nào.
- Thời điểm request.
- User-agent và IP sau khi xác minh.
- Mã phản hồi.
- Thời gian phản hồi nếu được ghi.
- Request đến JS, CSS, API hoặc URL nội dung.

Search Console và log không cho biết toàn bộ quá trình JavaScript đã chạy trong từng phiên render, nhưng có thể chỉ ra tài nguyên hoặc URL mà bot không truy cập được.

## 10. Giới hạn của dữ liệu công cụ tìm kiếm

Dữ liệu Search Console rất hữu ích nhưng cần được diễn giải đúng.

### 10.1. Dữ liệu có độ trễ

Search Console không phải bảng điều khiển thời gian thực cho mọi URL. Báo cáo có thể trễ so với thời điểm triển khai. Một thay đổi vừa phát hành có thể chưa xuất hiện trong dữ liệu index.

Hãy ghi lại thời điểm deploy và lần crawl gần nhất để tránh kết luận quá sớm.

### 10.2. Báo cáo có thể lấy mẫu hoặc giới hạn

Một số báo cáo chỉ hiển thị mẫu URL hoặc bị giới hạn số hàng. Không nên xem danh sách ví dụ trong báo cáo là danh sách đầy đủ mọi URL bị lỗi.

Với website lớn, kết hợp:
- Search Console.
- Crawl dữ liệu nội bộ.
- Sitemap.
- CMS inventory.
- Server logs.
- Analytics.

### 10.3. Performance không phải công cụ chẩn đoán render

Performance cho biết hiệu suất hiển thị trên Search, không cho biết chi tiết:
- JavaScript bundle có tải không.
- API trả lỗi gì.
- DOM được tạo ra sao.
- CSS có bị chặn không.
- Component nào bị lỗi.

Để chẩn đoán các vấn đề này, cần DevTools, rendered crawler, URL Inspection và logs.

### 10.4. URL Inspection không phải phép đo toàn website

URL Inspection kiểm tra một URL cụ thể. Nó hữu ích cho trang quan trọng và URL mẫu, nhưng không thay thế crawl toàn site hoặc phân tích template.

Với website có hàng trăm nghìn URL, cần phân nhóm và chọn mẫu đại diện, đồng thời dùng dữ liệu crawl nội bộ để kiểm tra phạm vi rộng.

### 10.5. Google-selected canonical không phải kết luận về chất lượng toàn trang

Nếu Google chọn canonical khác, cần kiểm tra nội dung và tín hiệu. Điều đó không tự động có nghĩa trang bị phạt hoặc nội dung vô giá trị. Có thể do duplicate, redirect, internal links hoặc canonical signals không nhất quán.

## 11. So sánh kết quả giữa ba lớp kiểm tra

Cách hiệu quả là đặt kết quả cạnh nhau theo từng URL và nhóm template.

### 11.1. Ma trận đối chiếu

| Trình duyệt | Crawler render | Dữ liệu Google | Diễn giải ban đầu |
|---|---|---|---|
| Có nội dung | Có nội dung | Indexed | Ba lớp nhất quán |
| Có nội dung | Không có nội dung | Chưa crawl/index | Kiểm tra cấu hình crawler, JS/API và môi trường |
| Có nội dung | Có nội dung | Crawled – currently not indexed | Kiểm tra canonical, duplicate, chất lượng và indexability |
| Có nội dung | Có nội dung | Google chọn canonical khác | Kiểm tra nội dung và các tín hiệu canonical |
| Có nội dung | Không có nội dung | Indexed | Có thể dữ liệu Google cũ hoặc crawler cấu hình khác; so sánh thời điểm và môi trường |
| Không có nội dung | Không có nội dung | Indexed | Google có thể đang giữ phiên bản cũ; kiểm tra lần crawl và phản hồi hiện tại |
| Có nội dung desktop | Thiếu nội dung mobile | Mobile URL/index data có vấn đề | Kiểm tra mobile rendering và parity |
| Nội dung chỉ sau click | Crawler không thấy | Google không thấy nội dung | Thiết kế lại đường tải và khám phá nội dung |

Ma trận này chỉ tạo giả thuyết ban đầu. Không kết luận nguyên nhân nếu chưa xác minh response, render và trạng thái index cụ thể.

### 11.2. Luôn ghi thời điểm của từng bằng chứng

Ví dụ:
- Browser test: 10:05 ngày 15/12.
- Crawler crawl: 10:20 ngày 15/12.
- URL Inspection indexed version: lần crawl gần nhất ngày 12/12.
- Live Test: 10:30 ngày 15/12.

Nếu các lớp khác nhau, có thể do chúng quan sát những phiên bản khác nhau. Thời gian là dữ kiện quan trọng để giải thích chênh lệch.

### 11.3. Chuẩn hóa điều kiện kiểm tra

Để so sánh có ý nghĩa, cần cố định:
- URL đầy đủ.
- User-agent.
- Viewport.
- Locale.
- Cookie và consent.
- Trạng thái đăng nhập.
- Thời gian chờ render.
- Mạng và vùng truy cập nếu có thể.
- Phiên bản ứng dụng.
- Thời điểm kiểm tra.

Nếu browser đã đăng nhập nhưng crawler không có cookie, hai kết quả không thể so sánh trực tiếp mà không ghi rõ khác biệt.

## 12. Quy trình kiểm tra một URL JavaScript

Có thể áp dụng quy trình sau cho một URL quan trọng.

### Bước 1: Ghi thông tin URL và mục tiêu

Ghi:
- URL chuẩn dự kiến.
- Loại template.
- Nội dung cần được index.
- Trạng thái đăng nhập.
- Locale và thị trường.
- Phiên bản ứng dụng.
- Thời điểm kiểm tra.

### Bước 2: Kiểm tra HTML response

Lấy response ban đầu và xác minh:
- Status code.
- Redirect.
- Title.
- Meta robots.
- Canonical.
- Nội dung chính có xuất hiện không.
- Link href.
- Script và stylesheet.
- HTTP headers liên quan.

### Bước 3: Kiểm tra DOM trong trình duyệt

Mở trang ở trạng thái sạch:
- Đợi nội dung hoàn tất.
- So sánh DOM với HTML response.
- Kiểm tra tiêu đề, mô tả, heading và liên kết.
- Kiểm tra lỗi console.
- Kiểm tra request API.
- Kiểm tra mobile viewport.

### Bước 4: Crawl ở chế độ HTML-only

Dùng crawler không render để xác định:
- Nội dung server trả.
- URL được phát hiện từ HTML.
- Canonical và robots ban đầu.
- Liên kết crawlable.
- Mã phản hồi.

### Bước 5: Crawl có render

Bật JavaScript rendering:
- Dùng viewport phù hợp.
- Cấu hình thời gian chờ hợp lý.
- Lưu rendered HTML.
- Lưu screenshot và lỗi tài nguyên nếu có.
- So sánh link, nội dung, metadata với HTML-only.

### Bước 6: Kiểm tra Search Console

Dùng URL Inspection:
- Kiểm tra indexed version.
- Kiểm tra Live Test.
- So sánh canonical.
- Xem trạng thái crawl và index.
- Xem lỗi tài nguyên hoặc render nếu có dữ liệu.

### Bước 7: Đối chiếu log máy chủ

Tìm request Googlebot đến:
- Document URL.
- JS bundle.
- CSS.
- API công khai.
- Ảnh và tài nguyên quan trọng.

Xác minh bot thật trước khi kết luận. Chuỗi user-agent có thể bị giả mạo.

### Bước 8: Xác định lớp gây lỗi

Phân loại:
- HTML server response.
- JavaScript execution.
- API/data.
- Resource access.
- Link discovery.
- Canonical/robots.
- Indexing decision.
- Search demand/ranking.

### Bước 9: Sửa và kiểm tra lại

Sửa nguyên nhân ở đúng lớp, sau đó lặp lại cùng điều kiện kiểm tra để so sánh trước và sau.

### Bước 10: Theo dõi sau khi Google xử lý lại

Sau khi phát hành, có thể dùng URL Inspection hoặc yêu cầu lập chỉ mục cho URL quan trọng khi phù hợp. Theo dõi lần crawl và trạng thái index sau đó; không coi yêu cầu index là bảo đảm kết quả.

## 13. Các tình huống thực hành và cách chẩn đoán

### 13.1. Trình duyệt có nội dung, crawler render không có

Hiện tượng:
- Chrome hiển thị sản phẩm và giá.
- HTML response chỉ có root element.
- Crawler render không có dữ liệu sản phẩm.
- Console trong crawler ghi API 403.

Giả thuyết:
- API cần cookie hoặc token mà crawler không có.
- API chặn request không có session.
- Dữ liệu chỉ được cung cấp cho người dùng đăng nhập.

Kiểm tra:
1. So sánh request API trong browser và crawler.
2. So sánh request headers và response status.
3. Xác định dữ liệu nào công khai.
4. Kiểm tra CORS, cookie và authentication.
5. Kiểm tra log API.

Hướng xử lý:
- Render dữ liệu công khai từ server hoặc endpoint công khai phù hợp.
- Không yêu cầu token cá nhân để tải nội dung SEO.
- Giữ nội dung riêng tư sau xác thực.
- Kiểm tra lại bằng crawler và URL Inspection.

### 13.2. Browser và crawler đều render tốt, Google chưa index

Hiện tượng:
- HTML response có nội dung.
- Browser và crawler render đều có nội dung.
- URL Inspection cho biết crawled – currently not indexed.

Không nên kết luận JavaScript là nguyên nhân. Kiểm tra:
- Nội dung có trùng hoặc gần giống URL khác không?
- Canonical có tự tham chiếu đúng không?
- Trang có noindex hoặc header X-Robots-Tag không?
- URL có bị robots chặn ở lần crawl trước không?
- Nội dung có đáp ứng nhu cầu độc lập không?
- Google chọn canonical khác không?
- Trang có giá trị đủ rõ so với các trang tương tự không?

Nếu kỹ thuật ổn, tập trung vào chất lượng, tính độc đáo, ý định và cấu trúc nội dung.

### 13.3. Browser và crawler render khác canonical

Hiện tượng:
- HTML response canonical A.
- JavaScript thay canonical thành B.
- Crawler render nhìn thấy B.
- Search Console báo Google-selected canonical C.

Cách xử lý:
- Xác định URL chuẩn thực sự.
- Render cùng một canonical từ server và DOM.
- Loại bỏ logic thay canonical theo route hoặc cookie sai.
- Đồng bộ sitemap và internal links.
- Kiểm tra redirect.
- Theo dõi URL Inspection sau lần crawl mới.

### 13.4. Nội dung chỉ xuất hiện sau click

Hiện tượng:
- Trang có nút “Tải mô tả”.
- Khi người dùng nhấn, JavaScript mới gọi API và thêm nội dung.
- Crawler không thao tác nên DOM thiếu mô tả.

Hướng xử lý:
- Render nội dung quan trọng ngay khi tải trang.
- Nếu nội dung quá dài, có thể thu gọn giao diện nhưng vẫn có trong DOM.
- Nếu là tài nguyên riêng, tạo URL có thể truy cập.
- Dùng liên kết hoặc cấu trúc điều hướng rõ ràng cho trang liên quan.
- Không dùng click làm điều kiện duy nhất để tạo nội dung cốt lõi.

### 13.5. Nội dung chỉ tải khi cuộn

Hiện tượng:
- Browser hiển thị bài liên quan sau khi cuộn.
- Crawler không cuộn hoặc không kích hoạt intersection observer.
- Liên kết đến bài liên quan không được phát hiện.

Hướng xử lý:
- Cung cấp phân trang có URL.
- Render liên kết cần thiết trong HTML.
- Kiểm tra lazy loading.
- Không phụ thuộc vào scroll event để tạo đường khám phá duy nhất.

### 13.6. Google thấy nội dung khác browser

Có thể do:
- Cookie.
- Consent.
- Geo personalization.
- A/B testing.
- Cache.
- User-agent detection.
- Authentication.
- API response theo session.

Hãy so sánh HTML, request và response trong cùng điều kiện. Nếu nội dung công khai thay đổi theo user-agent theo cách không nhất quán, cần kiểm tra chính sách render và khả năng phục vụ crawler.

## 14. Phân biệt công cụ và mục đích sử dụng

| Công cụ | Dùng để | Không dùng để kết luận |
|---|---|---|
| Chrome/Edge DevTools | Debug DOM, Network, Console, responsive | Google đã index trang |
| View Source | Xem HTML response ban đầu | Toàn bộ DOM sau render |
| Elements | Xem DOM hiện tại | HTML server response ban đầu |
| Crawler HTML-only | Audit HTML và link ban đầu trên quy mô lớn | Kết quả sau JavaScript |
| Crawler JavaScript rendering | So sánh nội dung/link sau render | Google chắc chắn nhận cùng DOM |
| Search Console URL Inspection | Kiểm tra trạng thái URL và canonical trong dữ liệu Google | Toàn bộ website hoặc hiệu suất truy vấn |
| Search Console Performance | Đo impression, click, query, page và device | Chi tiết JavaScript runtime |
| Search Console Crawl Stats | Xem hoạt động crawl ở cấp host | DOM của từng trang |
| Server logs | Xác minh request và response thực tế | Quyết định index cuối cùng |
| Rich Results Test | Kiểm tra dữ liệu có cấu trúc đủ điều kiện cho kết quả nâng cao | Bảo đảm index hoặc ranking |
| Lighthouse | Đánh giá hiệu suất, accessibility và best practices | Google-selected canonical hoặc trạng thái index |

Không dùng kết quả của một công cụ ngoài phạm vi mà nó đo được.

## 15. Xây dựng bảng bằng chứng cho từng URL

Khi audit quy mô lớn, nên lưu kết quả theo URL và thời điểm để có thể so sánh.

| Trường | Mô tả |
|---|---|
| URL | URL đang kiểm tra |
| Template | Product, category, article, location... |
| Test timestamp | Thời điểm kiểm tra |
| Browser status | HTTP status trong browser |
| Initial HTML content | Có/không có nội dung chính trong response |
| Rendered DOM content | Có/không có nội dung sau render |
| Browser console | Lỗi quan trọng |
| API status | Kết quả request dữ liệu |
| Crawler HTML result | Nội dung và link từ HTML-only |
| Crawler render result | Nội dung và link sau render |
| Render duration | Thời gian crawler chờ render |
| Canonical declared | URL canonical website khai báo |
| Robots directives | Meta robots và X-Robots-Tag |
| Google index status | Trạng thái từ URL Inspection/Page Indexing |
| Google canonical | Canonical Google chọn nếu có |
| Last crawl | Lần crawl được báo cáo |
| Server log evidence | Request của bot đã xác minh |
| Root cause | Nguyên nhân đã xác minh |
| Action | Sửa đổi cần thực hiện |
| Retest result | Kết quả sau sửa |

### 15.1. Không gộp kết quả của các lần kiểm tra khác thời điểm

Nếu browser được kiểm tra sau deploy nhưng Search Console phản ánh lần crawl trước deploy, không nên ghi chúng là cùng một trạng thái. Lưu timestamp riêng cho từng nguồn.

### 15.2. Phân nhóm theo template

Một lỗi ở template sản phẩm có thể ảnh hưởng hàng nghìn URL. Nên nhóm:
- Product.
- Category.
- Article.
- Search results.
- Pagination.
- Location.
- Multilingual.
- Account/transaction.
- Media.

Chọn mẫu đại diện và kiểm tra ngoại lệ. Không kết luận cả template chỉ từ một URL nếu dữ liệu có nhiều biến thể.

## 16. Đo lường sau khi sửa JavaScript rendering

Mục tiêu không phải tăng số lượng DOM node hoặc thời gian render. Cần đo xem nội dung và đường khám phá quan trọng có ổn định hơn không.

### 16.1. Chỉ số kỹ thuật

Có thể theo dõi:
- Tỷ lệ URL có nội dung chính trong HTML response.
- Tỷ lệ URL có nội dung chính sau render.
- Tỷ lệ lỗi JavaScript.
- Tỷ lệ API request thất bại.
- Tỷ lệ tài nguyên quan trọng không tải.
- Thời gian render theo template.
- Số liên kết crawlable được phát hiện.
- Tỷ lệ URL có canonical và robots directives đúng.
- Tỷ lệ URL đích trả status phù hợp.

Đây là metric nội bộ để kiểm soát triển khai, không phải chỉ số ranking chính thức.

### 16.2. Chỉ số tìm kiếm

Theo dõi:
- URL được index theo nhóm template.
- URL có trạng thái crawled/discovered but not indexed.
- Google-selected canonical.
- Lượt hiển thị và nhấp.
- Truy vấn và trang.
- Thiết bị và quốc gia.
- Lần crawl gần nhất khi được báo cáo.
- Lỗi crawl hoặc server.

Không quy mọi biến động traffic cho thay đổi render. Cần xem xét nội dung, nhu cầu, mùa vụ, SERP, cạnh tranh và thay đổi thuật toán.

### 16.3. So sánh trước và sau

Trước khi sửa, lưu:
- HTML response.
- Rendered DOM.
- Screenshot.
- Network errors.
- Crawl report.
- URL Inspection.
- Page Indexing.
- Performance baseline.

Sau khi sửa, chạy lại cùng điều kiện và so sánh. Nếu chỉ số kỹ thuật tốt hơn nhưng index chưa thay đổi, có thể Google chưa crawl lại hoặc còn nguyên nhân khác.

## 17. Những sai lầm thường gặp khi kiểm tra JavaScript SEO

| Sai lầm | Vì sao không đủ | Cách làm phù hợp |
|---|---|---|
| Chỉ nhìn trang trong Chrome | Browser có cookie và môi trường riêng | So sánh response, DOM và crawler |
| Chỉ xem View Source | Bỏ sót nội dung được render bằng JS | Kiểm tra Elements và rendered HTML |
| Chỉ xem DOM | Không biết server đã trả gì | So sánh HTML response ban đầu |
| Giả lập user-agent Googlebot là đủ | User-agent không tái tạo hạ tầng Google | Dùng crawler để chẩn đoán, Search Console để xác minh |
| Crawler render thấy nội dung nên kết luận Google đã index | Render không đồng nghĩa index | Kiểm tra URL Inspection và Page Indexing |
| Search Console chưa index nên kết luận JS lỗi | Có thể do canonical, duplicate hoặc chất lượng | Kiểm tra cả kỹ thuật và nội dung |
| Chờ Network idle cho mọi trang | Trang polling có thể không bao giờ idle | Dùng selector hoặc điều kiện chờ phù hợp |
| Nội dung chỉ tạo sau click | Bot có thể không thực hiện thao tác | Render nội dung quan trọng sớm |
| Chặn JS/CSS để giảm crawl | Có thể làm bot không render đúng | Chỉ chặn tài nguyên không cần thiết sau khi đánh giá |
| Chỉ kiểm tra desktop | Google dùng mobile-first indexing | Kiểm tra nội dung và liên kết trên mobile |
| Bỏ qua API request | Nội dung có thể phụ thuộc API | Kiểm tra status và response body |
| Không lưu timestamp | So sánh sai phiên bản dữ liệu | Ghi thời điểm từng nguồn |
| Dùng Rich Results Test để chứng minh index | Công cụ kiểm tra structured data | Dùng URL Inspection cho trạng thái URL |
| Dùng Lighthouse để kết luận Google render | Lighthouse đo chất lượng trang trong môi trường test | Kết hợp crawler và Search Console |

## 18. Quy trình QA JavaScript SEO trước khi phát hành

Một quy trình QA có thể được tích hợp vào release checklist.

### Trước phát hành

- Kiểm tra HTML response có title, canonical, robots và nội dung cốt lõi phù hợp.
- Kiểm tra route sâu có thể tải trực tiếp.
- Kiểm tra liên kết điều hướng dùng href.
- Kiểm tra API công khai và tài nguyên cần thiết.
- Kiểm tra trạng thái mobile.
- Kiểm tra lỗi Console.
- Chạy crawler HTML-only và JavaScript render.
- Kiểm tra structured data nếu có.

### Trong staging

- Dùng dữ liệu gần production nhưng không công khai nội dung riêng tư.
- Kiểm tra authentication và consent.
- Kiểm tra route transition.
- Kiểm tra canonical và metadata không bị giữ từ trang trước.
- Kiểm tra lazy loading và pagination.
- Kiểm tra URL filter và query parameters.
- Kiểm tra response code.

Không để staging có thể bị index ngoài ý muốn. Dùng cơ chế truy cập phù hợp; không dựa duy nhất vào robots.txt nếu nội dung cần được bảo vệ.

### Sau phát hành

- Kiểm tra một số URL production đại diện.
- So sánh HTML response và rendered DOM.
- Chạy crawler theo template.
- Dùng URL Inspection cho URL quan trọng.
- Kiểm tra server logs sau khi Googlebot truy cập.
- Theo dõi Page Indexing và Performance theo thời gian.
- Ghi nhận lỗi và rollback nếu có ảnh hưởng rộng.

## 19. Ví dụ thực hành: kiểm tra trang sản phẩm dùng client-side rendering

Giả sử một cửa hàng có URL:

~~~text
https://www.example.com/san-pham/giay-trail-a/
~~~

Trang sử dụng JavaScript để tải dữ liệu sản phẩm từ API.

### 19.1. Kết quả kiểm tra ban đầu

| Nguồn | Kết quả |
|---|---|
| Browser | Tên, giá, mô tả và ảnh hiển thị |
| View Source | Chỉ có root element và bundle JavaScript |
| DOM sau render | Có đầy đủ nội dung sản phẩm |
| Network | API sản phẩm trả 200 khi có cookie |
| Crawler HTML-only | Không có nội dung sản phẩm |
| Crawler render | API trả 401, DOM thiếu nội dung |
| Search Console | URL đã crawl nhưng hiện chưa index |

### 19.2. Giả thuyết

API đang yêu cầu session cookie. Browser có cookie nên tải được dữ liệu; crawler không có session nên nhận 401. Search Console chưa index có thể liên quan đến nội dung mà Google nhận được, nhưng cần xác minh phiên bản đã crawl và canonical trước khi kết luận.

### 19.3. Kiểm tra bổ sung

- Xác minh API có chủ đích chỉ phục vụ người dùng đăng nhập hay không.
- Xác định dữ liệu sản phẩm nào được phép công khai.
- Kiểm tra response API khi không có cookie.
- Kiểm tra log request từ crawler và Googlebot đã xác minh.
- Dùng URL Inspection để xem dữ liệu Google đã xử lý.
- Kiểm tra canonical và meta robots.

### 19.4. Hướng xử lý

- Cung cấp dữ liệu sản phẩm công khai qua server-side rendering hoặc endpoint công khai phù hợp.
- Giữ dữ liệu cá nhân và giá thành viên sau xác thực.
- Render tên, mô tả, thông số và giá công khai ngay khi trang được tải.
- Dùng liên kết href cho danh mục và hướng dẫn liên quan.
- Kiểm tra lại bằng browser, crawler HTML-only, crawler render và Search Console.

### 19.5. Kết quả mong đợi

- HTML response có nội dung quan trọng.
- DOM sau render không mất nội dung.
- Crawler HTML-only và render đều phát hiện nội dung cốt lõi.
- API công khai trả dữ liệu phù hợp mà không cần session.
- Canonical và robots directives nhất quán.
- Google có thể crawl và xử lý URL trong lần truy cập tiếp theo.

Không thể bảo đảm URL được index ngay sau sửa. Cần chờ Google crawl lại và theo dõi trạng thái.

## 20. Checklist so sánh ba lớp kiểm tra

### Trình duyệt
- [ ] Đã xem HTML response ban đầu.
- [ ] Đã kiểm tra DOM sau JavaScript.
- [ ] Đã kiểm tra Network và API response.
- [ ] Đã kiểm tra Console.
- [ ] Đã kiểm tra cookie, consent và authentication.
- [ ] Đã kiểm tra mobile viewport.
- [ ] Đã ghi thời điểm và điều kiện kiểm tra.

### Crawler có render
- [ ] Đã chạy HTML-only crawl.
- [ ] Đã chạy JavaScript rendering crawl.
- [ ] Đã cấu hình user-agent và viewport phù hợp.
- [ ] Đã chọn điều kiện chờ render phù hợp.
- [ ] Đã lưu rendered HTML hoặc screenshot khi công cụ hỗ trợ.
- [ ] Đã kiểm tra link href và nội dung sau render.
- [ ] Đã kiểm tra tài nguyên và API lỗi.
- [ ] Đã ghi rõ crawler không đại diện hoàn toàn cho Googlebot.

### Công cụ tìm kiếm
- [ ] Đã kiểm tra indexed version trong URL Inspection.
- [ ] Đã chạy Live Test khi cần.
- [ ] Đã so sánh user-declared và Google-selected canonical.
- [ ] Đã kiểm tra robots và indexability.
- [ ] Đã xem Page Indexing report.
- [ ] Đã xem Performance theo page/query/device/country.
- [ ] Đã đối chiếu Crawl Stats và server logs khi cần.
- [ ] Đã phân biệt dữ liệu mới với dữ liệu có độ trễ.

### Kết luận và hành động
- [ ] Đã xác định lớp gây lỗi.
- [ ] Đã có bằng chứng từ nhiều nguồn.
- [ ] Đã phân biệt lỗi render với quyết định index.
- [ ] Đã xác định nguyên nhân gốc theo template.
- [ ] Đã kiểm tra lại cùng điều kiện sau sửa.
- [ ] Đã ghi nhận thời điểm deploy và retest.
- [ ] Đã lập kế hoạch theo dõi Google crawl và index lại.

## 21. Tài liệu tham khảo chính thức

- [Google Search Central – JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics): cách Google xử lý JavaScript, crawl, render và indexing.
- [Google Search Central – Understand the JavaScript SEO basics guide](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics): thực hành kiểm tra nội dung, liên kết và tài nguyên JavaScript.
- [Google Search Central – URL Inspection tool](https://support.google.com/webmasters/answer/9012289): kiểm tra trạng thái URL, indexed version và Live Test trong Search Console.
- [Google Search Central – Mobile-first indexing best practices](https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing): bảo đảm nội dung và tín hiệu trên phiên bản di động.
- [Google Search Central – Search Console Performance report](https://support.google.com/webmasters/answer/7576553): phân tích lượt hiển thị, nhấp, truy vấn và trang.
- [Chrome DevTools – Network panel](https://developer.chrome.com/docs/devtools/network/): kiểm tra request, response, tài nguyên và thời gian tải.
- [Chrome DevTools – Console](https://developer.chrome.com/docs/devtools/console/): phát hiện lỗi JavaScript và thông tin runtime.

Kiểm tra SEO cho website JavaScript cần kết hợp bằng chứng từ trình duyệt, crawler render và dữ liệu công cụ tìm kiếm. Trình duyệt cho biết người dùng nhận được gì; crawler cho biết nội dung và liên kết nào xuất hiện trong môi trường crawl mô phỏng; Search Console cho biết Google đã xử lý URL và hiệu suất tìm kiếm ra sao. Khi ghi rõ thời điểm, cấu hình và giới hạn của từng nguồn, đội SEO có thể phân biệt lỗi HTML, JavaScript, API, discovery, canonical và indexing, từ đó sửa đúng nguyên nhân và xác minh kết quả một cách có hệ thống.
