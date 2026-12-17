# Đánh giá CSR, SSR, SSG, ISR và các mô hình render kết hợp

Website hiện đại có thể tạo nội dung HTML ở trình duyệt, trên máy chủ, trong lúc build hoặc bằng cách tái tạo trang sau khi đã xuất bản. Mỗi cách có ảnh hưởng khác nhau tới khả năng crawler đọc nội dung, tốc độ hiển thị, độ mới dữ liệu, chi phí máy chủ và độ phức tạp vận hành. Chọn mô hình render chỉ vì một phương án được cho là tốt cho SEO có thể dẫn tới trang chậm, dữ liệu cũ hoặc hệ thống khó duy trì.

Đánh giá đúng cần bắt đầu từ loại trang và nhiệm vụ người dùng. Một bài hướng dẫn ít thay đổi có thể phù hợp với HTML tạo sẵn. Trang tồn kho thay đổi liên tục có thể cần dữ liệu cập nhật theo yêu cầu. Ứng dụng quản trị sau đăng nhập có thể ưu tiên tương tác phía trình duyệt. Nhiều website kết hợp các cách này theo từng route hoặc từng thành phần.

Sau bài học, bạn có thể:

- Giải thích cơ chế Client-side Rendering (CSR), Server-side Rendering (SSR), Static Site Generation (SSG) và Incremental Static Regeneration (ISR).
- So sánh khả năng đọc nội dung, tốc độ, độ mới dữ liệu và chi phí của từng mô hình.
- Hiểu vai trò của hydration, caching và revalidation.
- Đánh giá tác động của render tới crawl, index, metadata, internal links và trải nghiệm.
- Chọn mô hình phù hợp theo loại trang và yêu cầu nghiệp vụ.
- Thiết kế mô hình hybrid ở cấp route hoặc component.
- Kiểm tra HTML ban đầu, DOM sau render, hiệu năng và trạng thái index sau triển khai.

## 1. Render là gì trong một website JavaScript?

Render là quá trình biến dữ liệu, cấu trúc và logic giao diện thành nội dung người dùng có thể nhìn thấy và tương tác. Trong website, trình duyệt thường nhận HTML, CSS, JavaScript và các tài nguyên khác, sau đó tạo DOM và hiển thị trang.

Với website JavaScript, một phần hoặc toàn bộ nội dung có thể được tạo sau khi trình duyệt tải script. Một số website tạo HTML trên máy chủ trước khi gửi về trình duyệt. Một số website tạo sẵn HTML khi build và phân phối qua CDN. Một số hệ thống dùng bản HTML tạo sẵn rồi tái tạo theo lịch hoặc khi dữ liệu thay đổi.

### Ba thời điểm tạo HTML thường gặp

| Thời điểm | Mô hình điển hình | Nội dung HTML được tạo |
|---|---|---|
| Trong trình duyệt | CSR | Sau khi JavaScript chạy và nhận dữ liệu |
| Khi có request | SSR | Trên máy chủ cho từng request hoặc từng lần cache miss |
| Trước khi có request | SSG | Trong quá trình build hoặc xuất bản |
| Sau khi trang đã được tạo | ISR | Tái tạo trang tĩnh theo chu kỳ hoặc khi có yêu cầu revalidation |

Đây là các mô hình phổ biến, không phải bốn tiêu chuẩn giao thức độc lập. Framework và nền tảng hosting có thể đặt tên, triển khai caching hoặc revalidation khác nhau. Cần đọc đúng cách hệ thống đang dùng hoạt động.

### Render không đồng nghĩa với index

Một trang được tạo HTML sẵn vẫn có thể không được lập chỉ mục nếu bị noindex, canonical sai, nội dung kém giá trị hoặc không phù hợp nhu cầu. Một trang CSR cũng có thể được công cụ tìm kiếm render và lập chỉ mục trong một số điều kiện.

Render ảnh hưởng tới khả năng crawler nhìn thấy nội dung và tín hiệu, nhưng quyết định index còn phụ thuộc nhiều yếu tố khác như chất lượng, tính độc lập, trạng thái kỹ thuật, canonical, robots và chính sách của công cụ tìm kiếm.

## 2. Client-side Rendering (CSR)

Client-side Rendering là mô hình trong đó trình duyệt tạo phần lớn nội dung giao diện bằng JavaScript. Máy chủ thường trả về một HTML shell tương đối nhẹ, sau đó trình duyệt tải script, gọi API và dựng nội dung.

### Luồng hoạt động

1. Người dùng yêu cầu một URL.
2. Máy chủ trả về HTML cơ bản và các tham chiếu CSS/JavaScript.
3. Trình duyệt tải và thực thi JavaScript.
4. Ứng dụng gọi API để lấy dữ liệu.
5. JavaScript tạo DOM cho nội dung trang.
6. Trình duyệt hiển thị nội dung và kích hoạt tương tác.

Ví dụ HTML ban đầu có thể chỉ chứa một vùng ứng dụng:

~~~html
<div id="app">
  <p>Đang tải nội dung...</p>
</div>
<script src="/assets/app.js" defer></script>
~~~

Sau khi script chạy, ứng dụng mới lấy dữ liệu và đưa danh sách sản phẩm, heading hoặc nội dung bài viết vào vùng ứng dụng.

### Ưu điểm của CSR

- Phù hợp với giao diện có nhiều tương tác và trạng thái thay đổi liên tục.
- Có thể chuyển trang bên trong ứng dụng mà không tải lại toàn bộ tài liệu.
- Máy chủ có thể cung cấp API dùng chung cho nhiều giao diện.
- Phù hợp với dashboard, công cụ nội bộ và ứng dụng sau đăng nhập.
- Có thể giảm công việc render HTML trên máy chủ.

### Hạn chế của CSR

- Nội dung chính có thể chưa có trong HTML ban đầu.
- Người dùng phải tải và thực thi JavaScript trước khi thấy nội dung.
- Lỗi script, API hoặc mạng có thể khiến trang trống hoặc thiếu nội dung.
- Công cụ tìm kiếm cần xử lý JavaScript để thấy nội dung được tạo phía trình duyệt.
- Metadata, canonical và structured data có thể khó đồng bộ nếu chỉ được tạo sau khi ứng dụng chạy.
- Điều hướng nội bộ có thể không được phát hiện nếu dùng sự kiện click không tạo liên kết URL thông thường.

### CSR và SEO

Google có khả năng render JavaScript, nhưng quá trình crawl và render có thể diễn ra theo các giai đoạn khác nhau. Nội dung phụ thuộc JavaScript có thể chưa xuất hiện ngay trong HTML mà crawler nhận đầu tiên; tài nguyên bị chặn, lỗi API hoặc giới hạn render có thể làm nội dung không được đọc như dự kiến. Các crawler khác có thể có khả năng JavaScript hạn chế hơn.

Với trang cần tìm kiếm tự nhiên:

- Đưa nội dung chính và liên kết quan trọng vào HTML ban đầu khi có thể.
- Dùng liên kết HTML có href hợp lệ cho điều hướng.
- Không phụ thuộc vào thao tác click hoặc trạng thái phiên để crawler khám phá nội dung.
- Bảo đảm API và tài nguyên cần thiết có thể truy cập.
- Tạo title, meta description, canonical và dữ liệu có cấu trúc nhất quán.
- Kiểm tra DOM sau render và nội dung mà công cụ tìm kiếm nhìn thấy.

CSR không mặc nhiên xấu cho SEO. Vấn đề là nội dung có được phát hiện, tải, render và đánh giá ổn định hay không.

### Khi nào CSR phù hợp?

- Ứng dụng quản trị và dashboard sau đăng nhập.
- Công cụ tương tác mà nội dung không cần xuất hiện trong tìm kiếm công khai.
- Giao diện cá nhân hóa theo người dùng.
- Các thành phần tương tác có thể tải sau khi nội dung chính đã được cung cấp bằng cách khác.

Với landing page, danh mục, sản phẩm hoặc bài viết cần tìm kiếm, cần cân nhắc SSR, SSG, ISR hoặc hybrid để nội dung chính có sẵn sớm hơn.

## 3. Server-side Rendering (SSR)

Server-side Rendering là mô hình máy chủ tạo HTML cho request rồi gửi kết quả tới trình duyệt. Nội dung chính có thể xuất hiện trong phản hồi HTML trước khi JavaScript phía trình duyệt tải xong.

### Luồng hoạt động

1. Trình duyệt gửi request tới URL.
2. Máy chủ xác định route và lấy dữ liệu cần thiết.
3. Máy chủ render giao diện thành HTML.
4. Máy chủ gửi HTML về trình duyệt.
5. Trình duyệt hiển thị HTML.
6. JavaScript được tải và hydrate để kích hoạt tương tác nếu trang cần.

### Ưu điểm của SSR

- Nội dung chính thường có trong HTML phản hồi ban đầu.
- Crawler có thể đọc nội dung mà không phải phụ thuộc hoàn toàn vào bước render phía trình duyệt.
- Có thể tạo title, description, canonical và structured data theo URL/request.
- Phù hợp với dữ liệu cần cập nhật theo thời điểm request.
- Có thể cá nhân hóa hoặc điều chỉnh nội dung theo locale, thiết bị hoặc trạng thái phù hợp.

### Hạn chế của SSR

- Máy chủ phải xử lý request và lấy dữ liệu cho mỗi lần render, trừ khi có cache.
- TTFB có thể tăng nếu truy vấn dữ liệu chậm hoặc server quá tải.
- Chi phí máy chủ và độ phức tạp vận hành có thể cao hơn SSG.
- Hydration vẫn cần JavaScript nếu trang có tương tác phía trình duyệt.
- Cache cần được thiết kế cẩn thận để tránh dữ liệu cá nhân hoặc dữ liệu cũ bị dùng sai.
- Lỗi backend hoặc API có thể làm request chậm hoặc thất bại.

### SSR không tự động bảo đảm SEO

HTML được render trên máy chủ giúp nội dung dễ tiếp cận hơn ở phản hồi ban đầu, nhưng trang vẫn cần nội dung hữu ích, status code đúng, canonical hợp lệ, không bị noindex và có thể được crawl. Nếu SSR trả một trang rỗng, lỗi hoặc nội dung khác với trải nghiệm người dùng, lợi ích SEO không được bảo đảm.

### SSR và cache

SSR không nhất thiết phải render lại cho mọi request. Có thể cache HTML tại CDN, reverse proxy hoặc tầng ứng dụng nếu nội dung cho phép. Cache cần có:

- Khóa cache đúng theo route và biến thể nội dung thực sự cần thiết.
- TTL phù hợp với tốc độ thay đổi dữ liệu.
- Quy tắc invalidation khi nội dung hoặc giá thay đổi.
- Cách xử lý locale, cookie và cá nhân hóa.
- Cơ chế tránh chia sẻ phản hồi chứa thông tin riêng giữa người dùng.

### Khi nào SSR phù hợp?

- Trang có dữ liệu cần mới tại thời điểm request.
- Trang địa phương hoặc trang dịch vụ phụ thuộc thị trường.
- Trang sản phẩm có giá hoặc trạng thái cần cập nhật thường xuyên.
- Trang kết quả có nội dung cần hiển thị theo truy vấn hoặc điều kiện request.
- Trang cần HTML ban đầu đầy đủ nhưng vẫn có tương tác sau tải.

Không phải dữ liệu nào cũng cần SSR. Nếu nội dung thay đổi ít và có thể tái tạo theo lịch, SSG hoặc ISR có thể giảm tải đáng kể.

## 4. Static Site Generation (SSG)

Static Site Generation là mô hình tạo HTML trước khi người dùng truy cập, thường trong quá trình build hoặc xuất bản. Kết quả có thể được phân phối như tệp tĩnh qua CDN.

### Luồng hoạt động

1. Hệ thống lấy dữ liệu trong quá trình build.
2. Framework tạo HTML cho các route được cấu hình.
3. Tệp HTML và tài nguyên tĩnh được lưu trữ hoặc triển khai lên CDN.
4. Người dùng yêu cầu trang.
5. CDN hoặc máy chủ tĩnh trả HTML đã tạo sẵn.
6. JavaScript hydrate trang nếu có tương tác.

### Ưu điểm của SSG

- HTML có sẵn ngay khi request, thường giảm thời gian xử lý ở máy chủ.
- Dễ phân phối qua CDN và chịu tải lớn.
- Nội dung chính có thể được crawler đọc trực tiếp từ HTML.
- Ít phụ thuộc vào backend tại thời điểm người dùng mở trang.
- Phù hợp với tài liệu, bài viết và trang ít thay đổi.
- Có thể tạo hiệu năng tốt nếu tài nguyên và cache được tối ưu.

### Hạn chế của SSG

- Nội dung có thể cũ cho tới lần build tiếp theo.
- Build lại toàn bộ website lớn có thể tốn thời gian và tài nguyên.
- Nội dung cá nhân hóa hoặc phụ thuộc phiên người dùng không phù hợp với HTML tĩnh dùng chung.
- Dữ liệu thay đổi nhanh như tồn kho hoặc giá có thể không còn chính xác.
- Cần quy trình build và deploy đáng tin cậy để cập nhật nội dung.

### Khi nào SSG phù hợp?

- Bài viết, blog và tài liệu hướng dẫn ít thay đổi.
- Trang giới thiệu, chính sách và landing page ổn định.
- Trang tài liệu sản phẩm theo phiên bản đã phát hành.
- Nội dung công khai có thể được tạo trước và phân phối rộng.

### SSG và cập nhật nội dung

Khi nội dung thay đổi, cần build và deploy phiên bản mới. Có thể tự động kích hoạt build từ CMS hoặc pipeline khi biên tập viên xuất bản. Với website rất lớn, build toàn bộ route mỗi lần cập nhật có thể không hiệu quả; đây là một lý do các mô hình incremental generation được sử dụng.

## 5. Incremental Static Regeneration (ISR)

Incremental Static Regeneration là cách cập nhật các trang đã được tạo tĩnh mà không cần build lại toàn bộ website mỗi lần. Trong các framework hỗ trợ ISR, trang có thể được tái tạo theo chu kỳ hoặc khi hệ thống nhận yêu cầu revalidation.

ISR thường kết hợp đặc điểm của SSG với khả năng cập nhật sau khi xuất bản. Trang có thể được phục vụ từ cache, sau đó được tái tạo theo quy tắc của framework.

### Luồng hoạt động khái quát

1. Trang được tạo tĩnh và lưu trong cache.
2. Request tới trang nhận phiên bản đang có.
3. Khi hết thời gian revalidation hoặc có trigger, hệ thống đánh dấu nội dung cần cập nhật.
4. Một request hoặc tác vụ nền kích hoạt tái tạo trang theo cơ chế framework.
5. Phiên bản mới được lưu và phục vụ cho các request tiếp theo.

Một số triển khai có thể phục vụ bản cũ trong lúc tái tạo (stale-while-revalidate); một số cơ chế khác dùng on-demand revalidation hoặc quy tắc cache riêng. Không giả định mọi framework triển khai ISR giống nhau.

### Ưu điểm của ISR

- Có thể phục vụ HTML tĩnh nhanh qua cache/CDN.
- Cập nhật một phần route thay vì build lại toàn bộ site.
- Phù hợp với trang sản phẩm, danh mục hoặc bài viết có tần suất cập nhật vừa phải.
- Giảm nhu cầu render server cho mọi request.
- Có thể kết hợp lịch revalidation và cập nhật theo sự kiện.

### Hạn chế của ISR

- Người dùng có thể tạm thời nhận phiên bản cũ tùy chính sách cache.
- Revalidation có thể thất bại và khiến trang tiếp tục dùng bản cũ.
- Cần thiết kế invalidation khi giá, tồn kho hoặc nội dung thay đổi quan trọng.
- Khó chẩn đoán nếu cache ở CDN, framework và ứng dụng không đồng bộ.
- Hành vi cụ thể phụ thuộc framework, hosting và cấu hình cache.

### Khi nào ISR phù hợp?

- Trang sản phẩm có mô tả ổn định nhưng dữ liệu thay đổi theo chu kỳ.
- Danh mục có sản phẩm và nội dung được cập nhật thường xuyên nhưng không nhất thiết theo từng request.
- Bài viết có thể sửa sau xuất bản và cần cập nhật trong thời gian ngắn.
- Website lớn có nhiều route và không muốn build lại toàn bộ khi một mục thay đổi.

### Chọn revalidation theo mức độ quan trọng của dữ liệu

| Loại dữ liệu | Cách cập nhật có thể phù hợp |
|---|---|
| Nội dung bài viết ít thay đổi | Revalidate theo lịch dài hoặc khi biên tập viên xuất bản |
| Mô tả sản phẩm | Revalidate khi CMS cập nhật |
| Giá bán | Revalidate theo sự kiện hoặc lấy động nếu cần chính xác tức thời |
| Tồn kho | Dùng nguồn dữ liệu mới hơn nếu trạng thái thay đổi nhanh |
| Khuyến mãi có thời hạn | Revalidate theo thời điểm bắt đầu/kết thúc và sự kiện cập nhật |
| Trang chủ có khối tin mới | Revalidate theo chu kỳ ngắn hơn phần nội dung tĩnh |

Thời gian revalidation không nên chọn tùy tiện. Cần dựa trên tần suất dữ liệu thay đổi, hậu quả khi hiển thị dữ liệu cũ và chi phí cập nhật.

## 6. So sánh CSR, SSR, SSG và ISR

| Tiêu chí | CSR | SSR | SSG | ISR |
|---|---|---|---|---|
| Thời điểm tạo nội dung chính | Trình duyệt sau khi chạy JS | Máy chủ khi request hoặc cache miss | Trong build | Tĩnh trước, tái tạo theo lịch/sự kiện |
| HTML ban đầu | Có thể chỉ là shell | Thường chứa nội dung chính | Chứa nội dung đã tạo | Chứa phiên bản đã tạo gần nhất |
| Khả năng crawler đọc nội dung | Phụ thuộc render JS | Thường dễ tiếp cận hơn | Nội dung có sẵn | Nội dung có sẵn từ bản đã tạo |
| Độ mới dữ liệu | Theo API và logic client | Có thể mới theo request | Tới lần build tiếp theo | Theo chu kỳ hoặc revalidation |
| Tải máy chủ khi có request | API và tài nguyên ứng dụng | Có thể cao nếu không cache | Thường thấp | Thường thấp khi cache hit, có tải khi tái tạo |
| Khả năng CDN cache HTML | Có thể cache shell | Có thể nếu cache phù hợp | Rất phù hợp | Phù hợp tùy triển khai |
| Cá nhân hóa | Linh hoạt phía client | Có thể render theo request | Khó với HTML dùng chung | Cần tách dữ liệu động hoặc cá nhân hóa |
| Độ phức tạp chính | JS, API, trạng thái client | Backend, dữ liệu, cache, hydration | Build và deploy | Cache, invalidation, revalidation |
| Trường hợp thường gặp | Ứng dụng tương tác | Trang động cần HTML theo request | Nội dung ổn định | Nội dung tĩnh nhưng cập nhật định kỳ |

Không có mô hình tốt nhất cho mọi website. Quyết định phụ thuộc dữ liệu, loại trang, lưu lượng, độ mới cần thiết, khả năng hạ tầng và hành trình người dùng.

## 7. Mô hình render kết hợp (Hybrid Rendering)

Hybrid Rendering kết hợp nhiều mô hình trong cùng một website hoặc một route. Một trang có thể dùng HTML tĩnh cho phần nội dung ổn định, SSR cho dữ liệu cần cập nhật và CSR cho thành phần tương tác cá nhân hóa.

### Kết hợp theo route

Ví dụ:

| Route | Mô hình gợi ý | Lý do |
|---|---|---|
| /blog/huong-dan-seo/ | SSG hoặc ISR | Nội dung tương đối ổn định |
| /san-pham/may-loc-a/ | ISR kết hợp dữ liệu động | Mô tả ổn định, giá/tồn kho có thể đổi |
| /tim-kiem/ | SSR hoặc CSR theo mục tiêu | Kết quả phụ thuộc truy vấn |
| /tai-khoan/ | CSR sau xác thực | Nội dung riêng theo người dùng |
| /tin-tuc-moi/ | ISR ngắn hoặc SSR | Cần cập nhật thường xuyên |

### Kết hợp theo component

Một trang sản phẩm có thể gồm:

- Tên, mô tả, thông số và nội dung SEO tạo sẵn bằng SSG/ISR.
- Giá và tồn kho lấy từ dịch vụ dữ liệu cập nhật hơn.
- Bộ chọn màu, số lượng và giỏ hàng hoạt động bằng CSR.
- Khối đánh giá được render hoặc tải theo chính sách phù hợp.

Điều quan trọng là nội dung người dùng và crawler cần hiểu phải được cung cấp ổn định. Thành phần phụ thuộc tương tác có thể tải phía client, nhưng không nên để toàn bộ nội dung chính chỉ tồn tại sau thao tác.

### Một số kiểu hybrid phổ biến

**Static shell + dynamic data**

Khung và nội dung ổn định được tạo sẵn; dữ liệu thay đổi được tải từ API. Phù hợp khi phần động không làm mất câu trả lời chính hoặc thông tin quan trọng nếu API chậm.

**SSR + client hydration**

Máy chủ trả HTML đầy đủ, sau đó JavaScript hydrate để bật tương tác. Đây là mô hình phổ biến cho trang vừa cần HTML ban đầu vừa cần giao diện tương tác.

**SSG/ISR + client widgets**

Nội dung chính được tạo sẵn; bộ lọc, giỏ hàng hoặc thành phần cá nhân hóa chạy ở client. Cần bảo đảm các trạng thái quan trọng như giá và tồn kho không hiển thị sai.

**Streaming hoặc partial rendering**

Máy chủ có thể gửi phần nội dung sẵn sàng trước và stream phần còn lại khi dữ liệu được tải. Điều này có thể cải thiện cảm nhận tốc độ, nhưng cần kiểm tra nội dung quan trọng, lỗi tải và hành vi crawler trong triển khai thực tế.

**Islands hoặc component hydration**

Phần lớn trang có thể là HTML tĩnh, chỉ một số component được hydrate để tương tác. Cách này giảm JavaScript cần chạy cho toàn bộ trang, nhưng cần kiến trúc component rõ và kiểm thử trạng thái.

Tên gọi và khả năng của các mô hình này phụ thuộc framework. Không nên xem chúng là một chế độ chuẩn hóa giống nhau giữa mọi nền tảng.

## 8. Hydration là gì và vì sao cần quan tâm?

Hydration là quá trình JavaScript phía trình duyệt gắn hành vi và trạng thái tương tác vào HTML đã được render trước đó, thường từ SSR hoặc SSG.

Ví dụ, máy chủ gửi HTML của một nút thêm vào giỏ hàng. Khi JavaScript tải xong, ứng dụng gắn sự kiện và trạng thái để nút hoạt động.

### Hydration mismatch

Hydration mismatch xảy ra khi HTML được tạo trên máy chủ khác với cây giao diện mà JavaScript phía trình duyệt kỳ vọng. Nguyên nhân có thể gồm:

- Dùng thời gian hiện tại hoặc số ngẫu nhiên trong lúc render.
- Nội dung phụ thuộc timezone hoặc locale khác nhau.
- Đọc trạng thái trình duyệt như localStorage trong lần render đầu.
- Dữ liệu thay đổi giữa thời điểm SSR và hydration.
- Component render khác nhau dựa trên kích thước màn hình hoặc trạng thái client.

Hậu quả có thể là cảnh báo, render lại component, nhấp nháy giao diện hoặc lỗi tương tác. Với trang SEO, cần bảo đảm nội dung chính và metadata không bị thay đổi bất thường giữa HTML ban đầu và DOM sau hydration.

### Cách giảm lỗi

- Dùng cùng nguồn dữ liệu hoặc snapshot nhất quán cho lần render đầu.
- Chỉ đọc API trình duyệt sau khi component đã mount khi phù hợp.
- Không dùng giá trị ngẫu nhiên hoặc thời gian không kiểm soát trong HTML ban đầu.
- Chuẩn hóa locale, timezone và định dạng dữ liệu.
- Kiểm tra log và console trong môi trường production.
- Tránh để component lỗi làm biến mất nội dung chính.

Hydration không phải điều kiện để crawler index HTML đã render. Một trang SSR có thể cung cấp nội dung trước khi hydration hoàn tất; tương tác và khả năng index là hai vấn đề cần kiểm tra riêng.

## 9. Tác động tới SEO theo từng mô hình

### Nội dung chính trong HTML ban đầu

Với trang cần organic search, kiểm tra phản hồi HTML ban đầu có chứa:

- H1 và nội dung chính.
- Liên kết nội bộ quan trọng.
- Title và meta description phù hợp.
- Canonical đúng.
- Robots directive phù hợp.
- Structured data hợp lệ khi có.

Nếu nội dung chỉ xuất hiện sau JavaScript, cần kiểm tra quá trình render và khả năng crawler truy cập tài nguyên. Đừng chỉ nhìn DOM trong DevTools rồi kết luận HTML ban đầu đã có nội dung.

### Điều hướng và internal links

Liên kết quan trọng nên có URL đích rõ ràng. Ví dụ:

~~~html
<a href="/danh-muc/may-loc-khong-khi/">Máy lọc không khí</a>
~~~

Một phần tử chỉ gắn sự kiện click nhưng không có href có thể không cung cấp cùng tín hiệu khám phá. Với điều hướng bằng JavaScript, vẫn cần giữ cấu trúc URL và khả năng truy cập phù hợp.

### Metadata theo URL

Mỗi trang cần metadata phù hợp với nội dung thực tế. Không dùng cùng title, canonical hoặc structured data cho mọi route nếu nội dung khác nhau. Với CSR, cần xác minh metadata được cập nhật đúng trước khi công cụ tìm kiếm xử lý trang; với SSR/SSG/ISR, kiểm tra metadata trong HTML đã tạo và sau các lần cập nhật.

### Trạng thái và lỗi

- Trang tồn tại cần trả status phù hợp.
- URL không tồn tại không nên luôn trả 200 với thông báo lỗi trong client.
- Trang redirect cần trả mã chuyển hướng đúng.
- Nội dung noindex không nên đồng thời bị chặn khiến crawler không đọc được chỉ thị.
- Không để lỗi API biến trang thành một shell trống nhưng vẫn trả 200.

### Không tạo nội dung khác nhau cho bot và người dùng

Có thể dùng SSR hoặc prerender để cung cấp HTML cho tất cả request. Không nên tạo nội dung đánh lừa công cụ tìm kiếm hoặc hiển thị nội dung quan trọng cho bot nhưng che giấu với người dùng. Nội dung và mục đích trang cần nhất quán giữa crawler và người truy cập.

## 10. Tác động tới hiệu năng và trải nghiệm

Render ảnh hưởng tới thời điểm người dùng thấy nội dung, có thể thao tác và cảm nhận độ ổn định của trang. Tuy nhiên, không thể chỉ nhìn tên mô hình để dự đoán hiệu năng; dữ liệu, JavaScript, mạng, cache và cách triển khai đều quan trọng.

### Các chỉ số nên theo dõi

- **LCP (Largest Contentful Paint):** thời gian hiển thị phần tử nội dung lớn nhất trong vùng nhìn thấy.
- **INP (Interaction to Next Paint):** độ phản hồi của trang khi người dùng tương tác.
- **CLS (Cumulative Layout Shift):** mức dịch chuyển bố cục ngoài dự kiến.
- **TTFB (Time to First Byte):** thời gian từ khi request tới khi nhận byte đầu tiên.
- **FCP (First Contentful Paint):** thời điểm trình duyệt hiển thị nội dung đầu tiên.
- **JavaScript execution time:** thời gian thực thi script và ảnh hưởng tới main thread.

### CSR

CSR có thể trả shell nhanh nhưng người dùng phải đợi JavaScript và API trước khi thấy nội dung. Bundle lớn hoặc tác vụ nặng có thể làm chậm hiển thị và tương tác.

### SSR

SSR có thể cung cấp nội dung sớm nhưng TTFB tăng nếu máy chủ phải gọi nhiều dịch vụ hoặc xử lý phức tạp. Streaming và cache có thể giúp, nhưng cần đo trong điều kiện thật.

### SSG

SSG có thể phân phối HTML nhanh từ CDN và giảm tải render theo request. Tuy nhiên, ảnh, font, script và dữ liệu tải thêm vẫn có thể làm trang chậm.

### ISR

ISR thường giữ lợi ích phân phối tĩnh ở cache hit, nhưng quá trình revalidation và invalidation có thể tạo độ trễ hoặc nội dung cũ. Cần đo cả request thường và thời điểm tái tạo.

### Đo dữ liệu thực tế

Kết hợp:

- Lab test để tìm nguyên nhân trong môi trường kiểm soát.
- Field data/Core Web Vitals để hiểu trải nghiệm người dùng thật.
- Log máy chủ và CDN để xem TTFB, cache hit và lỗi.
- Phân tích JavaScript để tìm bundle lớn, long tasks và hydration.
- Theo dõi theo template và thiết bị, không chỉ một URL trang chủ.

## 11. Caching và độ mới dữ liệu

Cache lưu kết quả hoặc tài nguyên để giảm công việc lặp lại. Render strategy và cache strategy cần được thiết kế cùng nhau.

### Các lớp cache có thể có

- Browser cache.
- CDN hoặc edge cache.
- Reverse proxy cache.
- Framework/data cache.
- Cache của API hoặc cơ sở dữ liệu.

Một trang SSR vẫn có thể được cache ở CDN. Một trang SSG có thể tải dữ liệu client từ API không cache. Vì vậy, không nên đồng nhất SSR với dữ liệu luôn mới hoặc SSG với mọi tài nguyên đều tĩnh.

### TTL và invalidation

TTL xác định thời gian một bản cache có thể được dùng trước khi hết hạn theo chính sách. Invalidation chủ động loại hoặc đánh dấu dữ liệu cache cần cập nhật khi có thay đổi.

Ví dụ:

- Khi biên tập viên sửa bài viết, CMS gửi webhook để revalidate trang.
- Khi giá sản phẩm thay đổi, hệ thống cập nhật cache của trang hoặc thành phần giá.
- Khi chương trình khuyến mãi kết thúc, nội dung và structured data liên quan cần được cập nhật đúng thời điểm.

### Rủi ro cache

- Nội dung cũ tiếp tục hiển thị sau khi dữ liệu đã thay đổi.
- Cache key thiếu locale hoặc biến thể quan trọng.
- Cache dùng chung phản hồi chứa thông tin cá nhân.
- CDN và framework có thời gian hết hạn khác nhau.
- Revalidation thất bại nhưng không có cảnh báo.
- Một trang được cache trước khi dữ liệu nguồn hoàn chỉnh.

Với nội dung riêng tư, cần kiểm soát cache để không phục vụ dữ liệu của người dùng này cho người dùng khác. Không dùng cache công khai cho trang có nội dung cá nhân nếu chưa có thiết kế an toàn.

## 12. Chọn mô hình theo loại trang

Không nên chọn một mô hình duy nhất cho toàn bộ website nếu các loại trang có yêu cầu khác nhau.

| Loại trang | Mô hình có thể phù hợp | Lý do và lưu ý |
|---|---|---|
| Blog và bài hướng dẫn | SSG hoặc ISR | Nội dung tương đối ổn định, có thể cập nhật khi biên tập |
| Tài liệu sản phẩm | SSG hoặc ISR | Có thể tạo theo phiên bản và tái tạo khi phát hành |
| Trang chủ | ISR, SSR hoặc hybrid | Một phần nội dung ổn định, một phần tin mới hoặc chiến dịch |
| Danh mục sản phẩm | ISR hoặc SSR có cache | Danh sách thay đổi định kỳ, cần HTML và liên kết |
| Trang chi tiết sản phẩm | ISR/hybrid hoặc SSR | Mô tả ổn định; giá, tồn kho có thể cần cập nhật nhanh |
| Trang dịch vụ địa phương | SSG/ISR hoặc SSR | Phụ thuộc dữ liệu khu vực và lịch cập nhật |
| Kết quả tìm kiếm nội bộ | CSR hoặc SSR | Phục vụ thao tác; cần chính sách index phù hợp |
| Dashboard sau đăng nhập | CSR hoặc hybrid | Nội dung cá nhân, tương tác nhiều, thường không cần SEO |
| Trang chiến dịch ngắn hạn | SSG/ISR hoặc SSR | Cần cập nhật chính xác theo lịch chương trình |
| Tin tức thời sự | SSR hoặc ISR chu kỳ ngắn | Độ mới có ý nghĩa lớn |

Đây là gợi ý kiến trúc, không phải quy tắc bắt buộc. Cần xét số lượng route, tốc độ cập nhật, tải truy cập và khả năng của framework/hosting.

## 13. Quy trình ra quyết định chọn render strategy

### Bước 1: Phân loại route

Nhóm URL theo template và nhiệm vụ: bài viết, danh mục, sản phẩm, dịch vụ, tìm kiếm, tài khoản hoặc dashboard.

### Bước 2: Xác định yêu cầu dữ liệu

Với mỗi route, ghi:

- Dữ liệu nào ổn định?
- Dữ liệu nào thay đổi thường xuyên?
- Dữ liệu nào phải chính xác tại thời điểm request?
- Có dữ liệu cá nhân hoặc phụ thuộc phiên không?
- Mức độ chấp nhận dữ liệu cũ là bao lâu?

### Bước 3: Xác định yêu cầu tìm kiếm

- Trang có cần xuất hiện trong kết quả tìm kiếm không?
- Nội dung chính có cần có trong HTML ban đầu không?
- Metadata và structured data có thay đổi theo URL không?
- Có internal links mà crawler cần khám phá không?
- Trang có cần index ở nhiều ngôn ngữ/thị trường không?

### Bước 4: Đánh giá tải và hạ tầng

- Lưu lượng request dự kiến.
- Khả năng máy chủ và API.
- CDN/cache hiện có.
- Số route cần build.
- Thời gian build và deploy.
- Cơ chế revalidation và rollback.
- Khả năng giám sát lỗi.

### Bước 5: Chọn mô hình đơn giản đáp ứng yêu cầu

Chọn SSG khi dữ liệu ổn định; ISR khi cần trang tĩnh nhưng cập nhật định kỳ hoặc theo sự kiện; SSR khi cần HTML theo request và dữ liệu mới; CSR khi nội dung chủ yếu là ứng dụng tương tác hoặc cá nhân hóa. Dùng hybrid khi một route có nhiều loại dữ liệu với yêu cầu khác nhau.

### Bước 6: Thử nghiệm theo template

Triển khai thử trên một nhóm trang đại diện, đo SEO, hiệu năng, độ mới dữ liệu và lỗi. Chỉ mở rộng khi kết quả đáp ứng yêu cầu.

## 14. Ví dụ thực hành: website thương mại điện tử

Một website có danh mục, sản phẩm, bài hướng dẫn, trang tìm kiếm và tài khoản khách hàng.

### Phân tích yêu cầu

| Route | Dữ liệu | Yêu cầu SEO | Đề xuất |
|---|---|---|---|
| Bài hướng dẫn | Nội dung ít đổi | Cần index và có HTML đầy đủ | SSG, revalidate khi biên tập |
| Danh mục | Sản phẩm thay đổi trong ngày | Cần nội dung và liên kết sản phẩm | ISR với chu kỳ phù hợp |
| Chi tiết sản phẩm | Mô tả ổn định, giá/tồn kho thay đổi | Cần HTML, metadata và dữ liệu chính xác | Hybrid: ISR cho nội dung, dữ liệu giá/tồn kho cập nhật theo chính sách |
| Tìm kiếm nội bộ | Phụ thuộc truy vấn | Chủ yếu phục vụ thao tác | CSR hoặc SSR, kiểm soát index |
| Tài khoản | Dữ liệu cá nhân | Không cần SEO công khai | CSR sau xác thực hoặc SSR riêng tư có kiểm soát cache |

### Thiết kế trang sản phẩm hybrid

1. Tạo sẵn tên, mô tả, thông số và nội dung hướng dẫn bằng ISR.
2. Khi sản phẩm được cập nhật, CMS phát tín hiệu revalidation.
3. Giá và tồn kho được lấy từ nguồn dữ liệu mới hơn theo mức độ chính xác cần thiết.
4. Nếu giá/tồn kho là thông tin quyết định, hiển thị dữ liệu đã được xác minh trong HTML hoặc cập nhật server-side phù hợp; không để người dùng và crawler chỉ thấy placeholder.
5. Bộ chọn biến thể, số lượng và giỏ hàng dùng JavaScript cho tương tác.
6. Kiểm tra canonical, structured data và nội dung hiển thị đồng bộ với sản phẩm thực tế.

### Đo lường

- Nội dung sản phẩm có trong HTML ban đầu không?
- Trang có trả status code và canonical đúng không?
- Giá và tồn kho có đúng sau khi cập nhật không?
- Revalidation có chạy thành công không?
- LCP, INP và CLS theo thiết bị ra sao?
- Organic clicks, impressions và chuyển đổi thay đổi thế nào?
- Có lỗi cache hoặc dữ liệu cá nhân bị chia sẻ không?

## 15. Ví dụ thực hành: website tài liệu và dashboard

Một công ty có tài liệu hướng dẫn công khai và dashboard dành cho khách hàng đăng nhập.

### Tài liệu công khai

- Nội dung thay đổi khi có phiên bản sản phẩm mới.
- Cần index theo từng chủ đề và phiên bản.
- Có cấu trúc heading, ví dụ và liên kết giữa bài.

SSG hoặc ISR có thể phù hợp. Khi phát hành phiên bản mới, hệ thống có thể tái tạo những trang liên quan và cập nhật sitemap.

### Dashboard riêng tư

- Dữ liệu phụ thuộc tài khoản và quyền.
- Nội dung thay đổi liên tục.
- Người dùng cần lọc, tìm kiếm và thao tác nhiều.
- Trang không có mục tiêu xuất hiện trong tìm kiếm công khai.

CSR sau xác thực có thể phù hợp. Nếu dùng SSR, cần bảo đảm cache và xác thực không làm lộ dữ liệu cá nhân. Dù chọn mô hình nào, bảo mật phải được thực hiện ở máy chủ/API, không chỉ ẩn giao diện.

Hai loại trang trong cùng một domain có thể dùng render strategy khác nhau vì mục tiêu và dữ liệu khác nhau.

## 16. Kiểm thử render và SEO sau triển khai

Không nên chỉ kiểm tra trang trong trình duyệt ở trạng thái đã tải xong. Cần kiểm tra HTML ban đầu, DOM sau render, phản hồi mạng và dữ liệu công cụ tìm kiếm.

### Kiểm tra HTML ban đầu

- Mở phản hồi HTML hoặc dùng View Source.
- Tìm H1 và nội dung chính.
- Kiểm tra title, meta description và canonical.
- Kiểm tra internal links có href hợp lệ.
- Kiểm tra structured data nếu có.
- Kiểm tra status code và redirect.

View Source cho biết HTML nhận ban đầu; Inspect Element thường cho biết DOM hiện tại sau khi JavaScript đã thay đổi. Hai góc nhìn có thể khác nhau.

### Kiểm tra DOM sau render

- Nội dung chính có xuất hiện đầy đủ không?
- Liên kết có được tạo đúng không?
- Có nội dung bị mất do API hoặc script lỗi không?
- Metadata có đúng với URL không?
- Có hydration mismatch hoặc lỗi JavaScript không?
- Thành phần quan trọng có bị ẩn hoặc che không?

### Kiểm tra bằng công cụ tìm kiếm

Với Google Search Console:

1. Dùng URL Inspection cho URL quan trọng.
2. Kiểm tra trạng thái crawl và index.
3. Dùng live test khi cần kiểm tra khả năng truy cập và render hiện tại.
4. Xem nội dung render hoặc tài nguyên bị lỗi nếu công cụ cung cấp.
5. So sánh canonical khai báo và canonical Google chọn.
6. Theo dõi báo cáo index sau khi crawler truy cập lại.

Live test không đảm bảo URL sẽ được index. Nó chỉ giúp kiểm tra khả năng truy cập/render ở thời điểm thử nghiệm.

### Kiểm tra hiệu năng

- Đo Core Web Vitals trên thiết bị di động và desktop.
- Kiểm tra TTFB, cache hit và thời gian phản hồi API.
- Phân tích bundle JavaScript và long tasks.
- Kiểm tra ảnh, font và tài nguyên render-blocking.
- Đo trên nhiều route cùng template, không chỉ trang chủ.

## 17. Các lỗi kiến trúc thường gặp

- **CSR shell trống:** nội dung chính chỉ xuất hiện sau nhiều request JavaScript.
- **SSR chậm:** máy chủ gọi nhiều API tuần tự trước khi gửi HTML.
- **SSG lỗi thời:** nội dung hoặc giá không được build lại sau khi thay đổi.
- **ISR revalidation thất bại:** cache tiếp tục phục vụ dữ liệu cũ mà không có cảnh báo.
- **Cache sai biến thể:** dữ liệu locale, cookie hoặc người dùng bị dùng nhầm.
- **Hydration mismatch:** HTML ban đầu khác giao diện sau khi JavaScript chạy.
- **Metadata dùng chung:** nhiều URL có title, canonical hoặc structured data giống nhau sai mục đích.
- **Điều hướng không có href:** crawler và người dùng bàn phím khó khám phá liên kết.
- **API bị chặn hoặc cần phiên:** nội dung quan trọng không tải được cho crawler.
- **Status code sai:** trang lỗi vẫn trả 200 hoặc URL đã chuyển vẫn trả nội dung cũ.
- **Chỉ kiểm tra DOM sau render:** bỏ sót HTML ban đầu thiếu nội dung.
- **Chỉ chọn SSR vì SEO:** tăng tải server mà không giải quyết intent hoặc chất lượng.
- **Dùng ISR cho dữ liệu cần chính xác tức thời:** giá hoặc trạng thái có thể cũ hơn mức chấp nhận.
- **Dùng CSR cho toàn bộ trang công khai mà không kiểm thử:** tăng phụ thuộc vào render JavaScript.

## Checklist chọn và đánh giá render strategy

- [ ] Đã phân loại route theo loại trang và nhiệm vụ người dùng.
- [ ] Đã xác định dữ liệu ổn định, dữ liệu động và dữ liệu cá nhân.
- [ ] Đã xác định thời gian tối đa có thể chấp nhận dữ liệu cũ.
- [ ] Đã xác định trang có cần index và nội dung nào cần xuất hiện trong HTML ban đầu.
- [ ] Đã chọn CSR, SSR, SSG, ISR hoặc hybrid theo yêu cầu thực tế.
- [ ] Đã thiết kế cache, TTL, invalidation và revalidation.
- [ ] Đã kiểm tra an toàn cache với nội dung cá nhân.
- [ ] Nội dung chính, metadata và liên kết có thể được crawler đọc.
- [ ] Đã kiểm tra HTML ban đầu và DOM sau render.
- [ ] Đã kiểm tra API, CSS, JavaScript và tài nguyên phụ thuộc.
- [ ] Không có lỗi hydration ảnh hưởng nội dung hoặc tương tác.
- [ ] Status code, canonical, robots và structured data chính xác.
- [ ] Đã đo LCP, INP, CLS, TTFB và lỗi theo template.
- [ ] Đã kiểm tra URL Inspection và báo cáo index khi phù hợp.
- [ ] Có giám sát revalidation, cache và phương án khôi phục.

## Ghi nhớ

CSR tạo nội dung chủ yếu trong trình duyệt; SSR tạo HTML theo request; SSG tạo HTML trước khi request; ISR kết hợp trang tĩnh với khả năng tái tạo theo lịch hoặc sự kiện. Hybrid rendering cho phép dùng nhiều cách trong cùng website hoặc một trang. Hãy chọn theo loại dữ liệu, độ mới cần thiết, nhu cầu SEO, hiệu năng, chi phí và khả năng vận hành. Với trang công khai cần tìm kiếm, kiểm tra nội dung chính, metadata và liên kết trong HTML ban đầu hoặc xác minh chắc chắn quá trình render; với dữ liệu thay đổi nhanh, thiết kế cache và revalidation theo mức độ rủi ro. Cuối cùng, kiểm tra cả trải nghiệm người dùng, HTML, DOM sau render, trạng thái index và dữ liệu thực tế.
