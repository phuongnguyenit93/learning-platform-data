# Phân tích hiệu năng theo template, thiết bị và nhóm người dùng

Hiệu năng website không đồng đều trên mọi trang và mọi nhóm truy cập. Trang danh mục có thể tải chậm do bộ lọc và ảnh sản phẩm; trang bài viết có thể chậm vì quảng cáo hoặc nội dung nhúng; trang thanh toán có thể phản hồi kém khi người dùng tương tác với nhiều trường biểu mẫu. Một trang có điểm Lighthouse tốt trên máy tính cấu hình cao vẫn có thể chậm trên điện thoại phổ thông hoặc mạng di động.

Vì vậy, phân tích hiệu năng SEO cần đi xa hơn việc kiểm tra một URL hoặc một điểm số tổng quát. Cần chia website thành các nhóm có đặc điểm tương đồng, sau đó so sánh theo **template, thiết bị và nhóm người dùng**. Cách phân đoạn này giúp xác định lỗi nằm ở kiến trúc chung của một loại trang, ở trải nghiệm trên một thiết bị, hay ở một hành trình cụ thể như người dùng mới, người dùng đăng nhập hoặc khách đến từ một thị trường nhất định.

Mục tiêu là tìm ra nhóm trang và nhóm người dùng đang gặp vấn đề, hiểu nguyên nhân kỹ thuật, đánh giá ảnh hưởng đến trải nghiệm và hoạt động kinh doanh, rồi ưu tiên sửa chữa dựa trên dữ liệu thực tế. Hiệu năng là một phần của SEO kỹ thuật: trang cần được tải, hiển thị và phản hồi đủ tốt để người dùng có thể tiếp cận nội dung và hoàn thành mục tiêu.

## 1. Vì sao phải phân tích theo nhiều chiều?

Một website có thể chứa hàng nghìn URL nhưng chỉ dùng một số ít template. Các URL trong cùng template thường chia sẻ cấu trúc HTML, CSS, JavaScript và thành phần giao diện. Nếu một component dùng chung gây tải chậm, nhiều URL có thể cùng bị ảnh hưởng.

Tuy nhiên, cùng template không có nghĩa hiệu năng giống hệt nhau. Trang có nhiều ảnh, dữ liệu lớn, biến thể sản phẩm hoặc quảng cáo có thể chậm hơn trang ít nội dung. Thiết bị, trình duyệt, vị trí địa lý, chất lượng mạng và trạng thái đăng nhập cũng làm thay đổi trải nghiệm.

Ba chiều phân tích cơ bản:

| Chiều phân tích | Câu hỏi chính | Ví dụ nhóm |
|---|---|---|
| Template/trang | Loại trang nào đang chậm? | Trang chủ, danh mục, sản phẩm, bài viết, địa điểm, thanh toán |
| Thiết bị | Người dùng trên thiết bị nào gặp vấn đề? | Mobile, desktop, tablet; hệ điều hành hoặc trình duyệt |
| Nhóm người dùng | Nhóm truy cập nào có trải nghiệm khác biệt? | Người dùng mới/quay lại, đăng nhập/ẩn danh, thị trường, nguồn truy cập |

Kết hợp ba chiều giúp tránh kết luận sai. Ví dụ, điểm LCP xấu của toàn website có thể chủ yếu đến từ các trang danh mục trên mobile. Nếu chỉ nhìn trung bình toàn site, nhóm SEO và phát triển có thể ưu tiên sửa trang chủ trong khi nguyên nhân thực nằm ở ảnh sản phẩm và bộ lọc.

### Phân tích theo template giúp tìm nguyên nhân dùng chung

Nếu nhiều trang sản phẩm cùng có INP kém, hãy kiểm tra thành phần chọn biến thể, cập nhật giá, giỏ hàng hoặc script bên thứ ba được dùng trên template đó. Nếu mọi template đều có TTFB cao, nguyên nhân có thể nằm ở máy chủ, cache, CDN hoặc truy vấn dữ liệu dùng chung.

### Phân tích theo thiết bị giúp hiểu điều kiện thực tế

Mobile thường có CPU yếu hơn, bộ nhớ hạn chế và kết nối biến động. Một lượng JavaScript có thể không đáng kể trên máy tính mạnh nhưng tạo thời gian xử lý dài trên điện thoại phổ thông. Desktop có thể gặp vấn đề riêng như layout rộng, widget nhiều cột hoặc script dành cho màn hình lớn.

### Phân tích theo nhóm người dùng giúp nhận diện hành trình

Khách truy cập mới có thể tải nhiều tài nguyên lần đầu; người dùng quay lại có thể được hưởng cache. Người đăng nhập có thể tải thêm dữ liệu cá nhân; người dùng ẩn danh có thể nhận nội dung cache nhanh hơn. Người dùng ở một thị trường có thể nhận ảnh từ CDN gần hơn hoặc xa hơn. Những khác biệt này cần được đo thay vì giả định.

## 2. Phân biệt dữ liệu thực tế và dữ liệu kiểm thử

Muốn phân tích hiệu năng đúng, trước hết phải biết nguồn dữ liệu đang phản ánh điều gì.

### Field data – dữ liệu từ người dùng thực

Field data được thu thập từ trải nghiệm thực tế trên các thiết bị, trình duyệt, mạng và môi trường sử dụng khác nhau. Dữ liệu này phản ánh điều kiện thật nhưng có thể bị giới hạn bởi số lượng mẫu, phạm vi thu thập và cách phân nhóm.

Các nguồn phổ biến:

- Chrome UX Report (CrUX): dữ liệu trải nghiệm người dùng Chrome được tổng hợp và ẩn danh ở cấp trang hoặc origin khi đủ điều kiện dữ liệu.
- Google Search Console – Core Web Vitals: nhóm URL theo trạng thái trải nghiệm dựa trên dữ liệu field phù hợp.
- PageSpeed Insights: có thể hiển thị dữ liệu field từ CrUX khi có và dữ liệu lab từ Lighthouse.
- Real User Monitoring (RUM): hệ thống đo trên website để ghi nhận trải nghiệm người dùng thực theo cấu hình của doanh nghiệp.
- Dữ liệu phân tích sản phẩm hoặc analytics: giúp liên hệ hiệu năng với hành vi, hành trình và chuyển đổi, nếu được thu thập phù hợp.

### Lab data – dữ liệu trong môi trường kiểm thử

Lab data được tạo trong môi trường có điều kiện kiểm soát, ví dụ Lighthouse hoặc WebPageTest. Người kiểm thử có thể chọn thiết bị mô phỏng, mạng, vị trí và trạng thái cache.

Lab data hữu ích để tái hiện vấn đề, so sánh trước và sau khi sửa, tìm tài nguyên chặn hiển thị, kiểm tra JavaScript/CSS/ảnh/request và phân tích waterfall cùng main thread.

Lab data không đại diện đầy đủ cho mọi người dùng. Một lần chạy trên một cấu hình không thể mô tả toàn bộ trải nghiệm ngoài thực tế.

### Bảng phân biệt

| Tiêu chí | Field data | Lab data |
|---|---|---|
| Nguồn | Phiên truy cập thực hoặc dữ liệu thực được tổng hợp | Môi trường kiểm thử có kiểm soát |
| Đại diện | Trải nghiệm người dùng trong phạm vi mẫu thu thập | Một kịch bản và cấu hình kiểm thử |
| Phân đoạn | Phụ thuộc nguồn dữ liệu; CrUX có giới hạn phân đoạn, RUM linh hoạt hơn | Có thể chọn thiết bị, mạng, vị trí và trạng thái |
| Khả năng tái hiện | Khó kiểm soát hoàn toàn | Dễ lặp lại cùng cấu hình |
| Phù hợp để | Đánh giá tác động thực tế và mức độ phổ biến | Tìm nguyên nhân kỹ thuật và xác minh bản sửa |
| Giới hạn | Có độ trễ, thiếu mẫu hoặc không có dữ liệu cho một số URL | Không phản ánh mọi thiết bị, mạng và hành vi thật |

Một quy trình tốt dùng field data để xác định nhóm người dùng đang gặp vấn đề và dùng lab data để tìm nguyên nhân. Sau khi sửa, kiểm thử lab giúp xác nhận thay đổi kỹ thuật; field data cần thời gian để phản ánh trải nghiệm mới.

## 3. Core Web Vitals và các chỉ số chẩn đoán

Core Web Vitals là nhóm chỉ số trải nghiệm trang mà Google sử dụng trong hệ thống đánh giá trải nghiệm. Ba chỉ số hiện hành gồm:

| Chỉ số | Đo lường | Tốt | Cần cải thiện | Kém |
|---|---|---:|---:|---:|
| LCP – Largest Contentful Paint | Thời gian hiển thị phần tử nội dung lớn nhất trong viewport | ≤ 2,5 giây | > 2,5 đến 4 giây | > 4 giây |
| INP – Interaction to Next Paint | Độ trễ phản hồi tương tác của trang trong suốt phiên | ≤ 200 ms | > 200 đến 500 ms | > 500 ms |
| CLS – Cumulative Layout Shift | Mức độ dịch chuyển bố cục ngoài dự kiến | ≤ 0,1 | > 0,1 đến 0,25 | > 0,25 |

Các ngưỡng này được đánh giá ở phân vị thứ 75 (p75) của dữ liệu field, thường xem riêng mobile và desktop khi nguồn dữ liệu hỗ trợ. Để đạt mức tốt, ít nhất 75% lượt truy cập cần có trải nghiệm nằm trong ngưỡng tốt đối với từng chỉ số.

### LCP

LCP phản ánh tốc độ hiển thị nội dung chính. Phần tử LCP có thể là ảnh hero, ảnh sản phẩm lớn, poster video hoặc khối văn bản lớn.

Nguyên nhân LCP cao có thể gồm máy chủ phản hồi chậm, tài nguyên LCP được phát hiện muộn, ảnh lớn hoặc định dạng chưa phù hợp, ảnh LCP bị lazy-load không đúng cách, CSS/JavaScript chặn render hoặc tài nguyên bên thứ ba có kết nối chậm.

### INP

INP phản ánh độ trễ tương tác trong suốt vòng đời trang. Chỉ số này quan sát các tương tác đủ điều kiện và phản ánh độ trễ của tương tác tệ nhất có xét cơ chế loại trừ ngoại lệ theo định nghĩa của chỉ số.

Nguyên nhân INP cao có thể gồm JavaScript chạy lâu trên main thread, event handler thực hiện quá nhiều công việc, render lại component lớn sau thao tác, script bên thứ ba chiếm tài nguyên hoặc tác vụ đồng bộ nặng sau click, tap hay nhập liệu.

### CLS

CLS đo mức dịch chuyển bố cục ngoài dự kiến. Một trang có thể hiển thị nhanh nhưng vẫn khó sử dụng nếu ảnh, quảng cáo, banner hoặc nội dung tải muộn làm các phần tử nhảy vị trí.

Nguyên nhân thường gặp:

- Ảnh hoặc video không khai báo kích thước/tỷ lệ.
- Quảng cáo chèn vào mà không dành sẵn không gian.
- Font tải muộn làm đổi kích thước chữ.
- Banner hoặc cookie notice xuất hiện đẩy nội dung.
- Nội dung động được chèn phía trên phần người dùng đang đọc.

### Chỉ số hỗ trợ chẩn đoán

Các chỉ số sau hữu ích nhưng không phải Core Web Vitals hiện hành:

- TTFB (Time to First Byte): thời gian từ khi gửi request đến khi nhận byte đầu tiên; giúp điều tra máy chủ, cache và mạng.
- FCP (First Contentful Paint): thời điểm nội dung đầu tiên xuất hiện.
- TBT (Total Blocking Time): chỉ số lab giúp nhận diện thời gian main thread bị chặn; không thay thế INP field.
- Speed Index: mô tả tốc độ nội dung hiển thị trong quá trình tải theo công cụ lab.
- Resource size và request count: giúp tìm trang quá nặng hoặc tải quá nhiều tài nguyên.
- JavaScript errors và long tasks: hỗ trợ chẩn đoán tương tác và render.

FID (First Input Delay) đã được thay thế bằng INP trong Core Web Vitals từ tháng 3 năm 2024. Không nên tiếp tục dùng FID như chỉ số Core Web Vitals hiện hành.

## 4. Hiểu đúng phân vị p75 và cách đọc phân bố

Trung bình có thể che giấu trải nghiệm kém của một nhóm lớn người dùng. Ví dụ, phần lớn người dùng có LCP nhanh nhưng một nhóm truy cập trên thiết bị yếu có LCP rất chậm. Giá trị trung bình có thể vẫn trông chấp nhận được.

p75 là giá trị mà 75% mẫu có kết quả bằng hoặc tốt hơn. Khi phân tích Core Web Vitals, p75 giúp đánh giá phần lớn trải nghiệm mà không để một vài trường hợp cực đoan chi phối như giá trị lớn nhất.

Ví dụ giả định về LCP:

| Phân vị | LCP |
|---|---:|
| p50 | 1,8 giây |
| p75 | 2,7 giây |
| p90 | 4,6 giây |
| p95 | 6,2 giây |

p50 đạt mức tốt nhưng p75 đã vượt ngưỡng 2,5 giây. Nếu chỉ nhìn median hoặc trung bình, nhóm phân tích có thể bỏ qua vấn đề ảnh hưởng đến hơn một phần tư lượt truy cập.

### Không trộn các phân đoạn không tương đương

Không nên so sánh p75 mobile của một tháng với p75 desktop của tháng khác rồi kết luận thay đổi do bản phát hành. Hãy giữ nhất quán khoảng thời gian, loại thiết bị, template hoặc nhóm URL, khu vực địa lý, nguồn dữ liệu, cách tính và điều kiện lọc.

Khi so sánh nhiều nhóm, ghi rõ mẫu số và số lượng quan sát nếu nguồn dữ liệu cung cấp. Một phân đoạn ít mẫu có thể dao động mạnh.

## 5. Xây dựng taxonomy template cho website

Template là khuôn giao diện và dữ liệu được dùng để tạo một loại trang. Để phân tích hiệu năng theo template, cần lập danh mục rõ ràng thay vì phân nhóm tùy tiện theo vài URL.

| Template | Đặc điểm tải | Thành phần cần chú ý |
|---|---|---|
| Trang chủ | Nhiều khối nội dung, hero, module chiến dịch | Ảnh hero, banner, script marketing |
| Danh mục | Danh sách sản phẩm, bộ lọc, sắp xếp, phân trang | Ảnh thumbnail, bộ lọc JS, API sản phẩm |
| Sản phẩm | Ảnh lớn, giá, biến thể, tồn kho, đánh giá | Ảnh LCP, widget biến thể, dữ liệu động |
| Bài viết | Văn bản, ảnh, video, quảng cáo | Font, ảnh nội dung, embed, quảng cáo |
| Trang dịch vụ/địa điểm | Bản đồ, thông tin liên hệ, đánh giá | Map script, widget bên thứ ba |
| Tìm kiếm nội bộ | Kết quả thay đổi theo truy vấn | API tìm kiếm, debounce, danh sách dài |
| Giỏ hàng/thanh toán | Nhiều trạng thái và tương tác | Form, validation, script thanh toán |
| Tài khoản/đăng nhập | Nội dung phụ thuộc phiên | API cá nhân hóa, xác thực, redirect |

Một URL có thể được gắn nhiều nhãn như template=product, locale=vi, market=VN, device=mobile. Cách gắn nhãn nhất quán giúp phân tích dữ liệu từ nhiều công cụ.

### Xác định template từ URL và dữ liệu CMS

Có thể dùng một hoặc kết hợp các phương pháp:

- Quy tắc URL: `/san-pham/`, `/danh-muc/`, `/blog/`.
- Trường loại nội dung trong CMS.
- Route name hoặc page type do ứng dụng phát ra.
- Mẫu DOM hoặc cấu trúc dữ liệu.
- Danh sách URL được quản lý trong hệ thống nội dung.

Không nên chỉ suy luận template bằng regex URL nếu website có nhiều quy tắc đường dẫn hoặc URL không thể hiện loại trang. Khi có thể, dùng page type do ứng dụng hoặc CMS phát ra làm nguồn chuẩn.

### Kiểm tra độ phủ và tính nhất quán

- Mỗi URL quan trọng phải được gán template.
- Một URL không nên vô tình thuộc hai template chính.
- URL mới cần có quy tắc phân loại.
- Trang lỗi, redirect và trang không index cần được xử lý riêng.
- Template phải được rà soát khi website thay đổi kiến trúc.

## 6. Phân tích theo thiết bị

Thiết bị là phân đoạn cơ bản vì điều kiện xử lý và hiển thị khác nhau đáng kể.

### Mobile

Các yếu tố cần xem gồm CPU và bộ nhớ thiết bị, kích thước viewport, mạng di động, kích thước ảnh, JavaScript thực thi, menu/sticky header/modal/widget và thay đổi bố cục khi font hoặc ảnh tải xong.

Một trang có thể tải ít byte nhưng vẫn chậm trên mobile do JavaScript nặng. Vì vậy, giảm dung lượng ảnh chưa chắc giải quyết được INP nếu main thread vẫn bị chiếm bởi các tác vụ dài.

### Desktop

Desktop thường có CPU và kết nối tốt hơn nhưng vẫn có các vấn đề riêng:

- Hero ảnh độ phân giải rất lớn.
- Video nền hoặc animation.
- Layout nhiều cột với nhiều widget.
- Script quảng cáo và công cụ phân tích.
- Component chỉ xuất hiện ở viewport rộng.
- Tài nguyên tải đồng thời quá nhiều.

Không nên bỏ qua desktop chỉ vì phần lớn vấn đề thường được báo cáo trên mobile. Một số website B2B hoặc ứng dụng chuyên môn có phần lớn traffic và chuyển đổi từ desktop.

### Tablet và thiết bị lai

Tablet có thể được phân loại khác nhau giữa công cụ. Hãy xác định định nghĩa device category của nguồn dữ liệu đang dùng. Nếu tablet có lượng truy cập đáng kể hoặc trải nghiệm khác mobile/desktop, hãy phân tích riêng thay vì gộp tùy tiện.

### Phân đoạn theo hệ điều hành và trình duyệt

RUM hoặc analytics có thể giúp xem hiệu năng theo browser family, OS hoặc phiên bản. Chỉ nên phân đoạn sâu khi có đủ mẫu và có giả thuyết rõ. Tránh tạo quá nhiều nhóm nhỏ khiến số liệu khó tin cậy.

## 7. Phân tích theo nhóm người dùng

Nhóm người dùng giúp hiểu sự khác biệt về trạng thái ứng dụng và hành trình. Không phải nguồn dữ liệu nào cũng hỗ trợ mọi phân đoạn.

### Người dùng mới và người dùng quay lại

Người dùng mới có thể phải tải font, CSS, JavaScript và ảnh lần đầu. Người dùng quay lại có thể có cache hoặc service worker. Tuy nhiên, cache có thể bị xóa, hết hạn hoặc không dùng được giữa các phiên; không mặc định mọi người quay lại đều có trải nghiệm nhanh.

Nên so sánh lượt tải đầu tiên và các lần truy cập sau, cache hit/miss nếu RUM hoặc server logs có, LCP và thời gian tương tác, dung lượng tài nguyên tải và tỷ lệ lỗi tài nguyên.

### Người dùng đăng nhập và ẩn danh

Người dùng đăng nhập có thể tải dữ liệu cá nhân, lịch sử, giá theo tài khoản hoặc nội dung đề xuất. Người dùng ẩn danh có thể nhận HTML cache nhanh hơn. Cần kiểm tra số lượng API request, thời gian phản hồi API, dữ liệu cá nhân hóa, script xác thực, khả năng cache an toàn và thay đổi bố cục sau khi nhận dữ liệu tài khoản.

Không ghi thông tin cá nhân hoặc định danh nhạy cảm vào dữ liệu RUM. Dùng nhãn phân đoạn tổng quát như auth_state=authenticated nếu thực sự cần và được phép.

### Người dùng mới trong hành trình và người dùng có kinh nghiệm

Một số hành vi có thể khác theo mức độ quen thuộc với website. Người dùng mới thường cần hướng dẫn, banner hoặc nội dung giới thiệu; người dùng quay lại có thể dùng nhanh bộ lọc hoặc thao tác đã biết. Phân đoạn này nên dựa trên tín hiệu analytics phù hợp, không suy đoán từ danh tính cá nhân.

### Phân đoạn theo nguồn truy cập

Nguồn truy cập có thể làm thay đổi landing page và tài nguyên: Organic Search, Paid Search, Referral, Email, Social và Direct.

Ví dụ, landing page cho chiến dịch quảng cáo có thể tải nhiều tag và widget theo dõi hơn trang organic. Nếu chỉ phân tích toàn bộ traffic, vấn đề do một chiến dịch hoặc tag có thể bị nhầm là lỗi chung của template.

### Phân đoạn theo thị trường và địa lý

Vị trí người dùng có thể ảnh hưởng đến độ trễ mạng, CDN, API và nội dung địa phương. So sánh quốc gia hoặc vùng địa lý có thể phát hiện CDN chưa có điểm hiện diện phù hợp, API đặt ở khu vực xa người dùng, ảnh được phục vụ từ origin chậm, một thị trường tải nhiều script hoặc tài nguyên riêng, hoặc cấu hình cache/localization khác nhau.

Địa lý trong analytics/RUM cần được tổng hợp ở mức phù hợp. Không cần thu thập vị trí chính xác của từng người dùng để phân tích hiệu năng.

## 8. Những giới hạn khi phân đoạn dữ liệu

Không thể lấy mọi phân đoạn từ mọi công cụ.

| Nguồn | Template/page type | Device | New/returning hoặc login | Địa lý | Ghi chú |
|---|---|---|---|---|---|
| Search Console Core Web Vitals | Nhóm URL theo hành vi tương tự; không phải taxonomy tùy chỉnh đầy đủ | Có phân tách mobile/desktop trong báo cáo | Không | Không tùy chỉnh như RUM | Dùng để tìm nhóm URL có vấn đề trong field data |
| CrUX | URL hoặc origin khi đủ điều kiện dữ liệu | Có một số phân đoạn thiết bị | Không cung cấp phân đoạn người dùng tùy ý | Có các bộ dữ liệu/khả năng phân đoạn theo sản phẩm | Dữ liệu tổng hợp, ẩn danh và có ngưỡng đủ mẫu |
| PageSpeed Insights | URL được kiểm tra | Lab có cấu hình; field tùy dữ liệu có sẵn | Không | Lab theo cấu hình kiểm thử | Kết hợp field và lab khi có |
| Lighthouse | URL và kịch bản test | Có mô phỏng cấu hình | Có thể tự thiết lập trạng thái kiểm thử | Có thể chọn vị trí/mạng qua môi trường chạy | Là lab data, không đại diện field |
| RUM | Theo taxonomy doanh nghiệp phát ra | Có thể | Có thể theo nhãn tổng quát được phép | Có thể theo vùng/quốc gia tổng hợp | Linh hoạt nhưng cần kiểm soát chất lượng và quyền riêng tư |
| Analytics | Page path, device, nguồn, thị trường và event theo cấu hình | Có | Có thể theo thuộc tính được thu thập | Có thể | Không thay thế phép đo Core Web Vitals nếu không thu thập chỉ số tương ứng |

CrUX và Search Console không cho phép phân đoạn tùy ý theo đăng nhập, nguồn chiến dịch hoặc loại khách hàng. Nếu cần những phân đoạn đó, doanh nghiệp phải có RUM hoặc analytics được cấu hình phù hợp.

Không nên suy diễn rằng dữ liệu field không có nghĩa là hiệu năng tốt. Có thể URL hoặc origin không đủ mẫu để được báo cáo. Khi thiếu dữ liệu, dùng lab test và RUM (nếu có) để điều tra, đồng thời ghi rõ mức độ chắc chắn.

## 9. Thiết kế ma trận phân tích

Ma trận giúp xác định các nhóm cần theo dõi và tránh bỏ sót giao điểm quan trọng.

| Template | Thiết bị | Nhóm người dùng | Chỉ số ưu tiên | Câu hỏi |
|---|---|---|---|---|
| Sản phẩm | Mobile | Mới, ẩn danh | LCP, CLS | Ảnh chính có tải muộn? Banner có đẩy nội dung? |
| Sản phẩm | Desktop | Đăng nhập | INP | Widget biến thể và cá nhân hóa có chặn main thread? |
| Danh mục | Mobile | Organic | LCP, INP | Bộ lọc và ảnh thumbnail có quá nặng? |
| Bài viết | Mobile | Quay lại | CLS | Quảng cáo hoặc font có làm dịch chuyển nội dung? |
| Thanh toán | Mobile | Đăng nhập | INP, TTFB | Validation và API thanh toán có phản hồi chậm? |
| Địa điểm | Desktop | Referral | LCP, TTFB | Bản đồ bên thứ ba và API địa điểm có chậm? |

Không cần kiểm tra mọi tổ hợp nếu dữ liệu quá ít. Hãy bắt đầu từ các nhóm có traffic, giá trị kinh doanh hoặc dấu hiệu vấn đề lớn; sau đó mở rộng khi phát hiện khác biệt.

## 10. Tính đại diện và cỡ mẫu

Một phân đoạn có 20 lượt truy cập không nên được xem có độ tin cậy như một phân đoạn có hàng chục nghìn lượt. Giá trị p75 của nhóm nhỏ dễ thay đổi khi có thêm vài quan sát.

Khi lập báo cáo, ghi số lượng page views hoặc navigation đủ điều kiện, khoảng thời gian thu thập, số URL thuộc nhóm, số phiên hoặc lượt quan sát tùy nguồn, thiết bị và thị trường, tỷ lệ dữ liệu thiếu, và phương pháp loại bỏ bot, preview hoặc traffic nội bộ nếu áp dụng.

### Không so sánh phân đoạn có định nghĩa khác nhau

Ví dụ, RUM nhóm mobile theo viewport width, còn CrUX dùng device form factor theo cách phân loại riêng. Không nên gọi hai nhóm này là hoàn toàn tương đương nếu định nghĩa khác nhau.

### Tránh Simpson's paradox

Hiệu năng tổng thể có thể cải thiện dù một nhóm cụ thể xấu đi, hoặc tổng thể giảm dù từng nhóm chính cải thiện, do tỷ trọng traffic thay đổi.
## 11. Dùng Search Console để xác định nhóm URL có vấn đề

Báo cáo Core Web Vitals trong Google Search Console giúp nhận diện nhóm URL có trải nghiệm kém, cần cải thiện hoặc tốt dựa trên dữ liệu field. Báo cáo thường nhóm các URL có đặc điểm và trải nghiệm tương tự thay vì liệt kê từng lượt truy cập.

### Cách đọc báo cáo

1. Mở Search Console property của website.
2. Truy cập báo cáo Core Web Vitals.
3. Xem riêng báo cáo mobile và desktop.
4. Kiểm tra số nhóm URL thuộc trạng thái Poor, Need improvement và Good.
5. Mở một nhóm URL có vấn đề.
6. Chọn một số URL đại diện để kiểm tra bằng PageSpeed Insights và URL Inspection khi cần.
7. Đối chiếu các URL trong nhóm với template và cấu trúc website.
8. Ghi nhận chỉ số gây vấn đề và mức độ ảnh hưởng.

### Vì sao báo cáo nhóm URL?

Nhiều URL cùng dùng một template hoặc thành phần có thể có trải nghiệm tương tự. Nhóm URL giúp phát hiện vấn đề có phạm vi rộng, chẳng hạn ảnh LCP trên các trang sản phẩm hoặc script làm INP kém trên danh mục.

Tuy nhiên, nhóm URL trong Search Console không nhất thiết trùng hoàn toàn với taxonomy template nội bộ. Hãy ánh xạ URL trong nhóm báo cáo sang page type của website để tìm đúng component và đội phụ trách.

### Giới hạn cần nhớ

- Báo cáo dựa trên dữ liệu người dùng thực, không phải kết quả của một lần Lighthouse.
- Không phải mọi URL đều có dữ liệu đủ để được báo cáo riêng.
- Một nhóm URL có thể bao gồm các URL có khác biệt về nội dung hoặc số lượng tài nguyên.
- Báo cáo không cung cấp mọi phân đoạn như đăng nhập, nguồn truy cập hoặc loại khách hàng.
- Sau khi sửa, trạng thái có thể cần thời gian để dữ liệu field mới phản ánh thay đổi.

Không nên chỉ sửa một URL mẫu rồi cho rằng toàn bộ nhóm đã được xử lý. Cần xác định thành phần dùng chung và kiểm tra nhiều URL đại diện.

## 12. Dùng PageSpeed Insights đúng mục đích

PageSpeed Insights (PSI) là công cụ hữu ích để xem dữ liệu field khi có và chạy kiểm thử lab cho một URL.

### Field data trong PSI

Khi có dữ liệu CrUX phù hợp, PSI hiển thị trải nghiệm thực tế được tổng hợp trong khoảng thời gian thu thập của nguồn. Dữ liệu này giúp biết URL hoặc origin có đang đáp ứng ngưỡng Core Web Vitals hay không.

Không phải URL nào cũng có field data. Nếu không có dữ liệu ở cấp URL, công cụ có thể hiển thị dữ liệu ở cấp origin khi đủ điều kiện; nếu cả hai đều không có, cần dùng nguồn khác và ghi rõ chưa có field data.

### Lab data trong PSI

Phần Lighthouse lab kiểm tra URL trong một cấu hình mô phỏng. Báo cáo có thể nêu Performance score, LCP, CLS, TBT và các chỉ số lab khác; cơ hội tối ưu hình ảnh, JavaScript, CSS và font; tài nguyên chặn hiển thị; các request và chi phí tải trang.

Performance score là điểm tổng hợp của Lighthouse, không phải chỉ số xếp hạng SEO độc lập và cũng không thay thế dữ liệu field.

### Quy trình kiểm tra URL đại diện

1. Chọn URL từ nhóm có vấn đề trong Search Console.
2. Chạy PSI cho mobile và desktop khi phù hợp.
3. Ghi riêng field data và lab data.
4. Mở phần Diagnostics và Opportunities.
5. Xác định phần tử LCP, tác vụ dài hoặc layout shift.
6. Kiểm tra thêm các URL khác cùng template.
7. Dùng DevTools hoặc WebPageTest để điều tra sâu nếu cần.

Không nên chạy một URL duy nhất rồi áp kết luận cho cả website. Mỗi template cần có một số URL đại diện, gồm trang phổ biến, trang có nội dung nặng và trường hợp có biến thể dữ liệu.

## 13. Xây dựng RUM để phân đoạn theo template và người dùng

RUM (Real User Monitoring) ghi nhận hiệu năng trong các phiên truy cập thực trên website. Đây là cách linh hoạt để phân tích các nhóm mà CrUX hoặc Search Console không cung cấp.

### Dữ liệu nên thu thập

Tùy nhu cầu, RUM có thể ghi URL hoặc route đã chuẩn hóa, template/page type, device category, browser family, quốc gia hoặc thị trường tổng hợp, trạng thái đăng nhập tổng quát nếu được phép, nhóm người dùng mới/quay lại nếu có định nghĩa rõ, nguồn truy cập, LCP/INP/CLS, TTFB/FCP, thời điểm triển khai hoặc phiên bản ứng dụng và kết quả tải tài nguyên/lỗi JavaScript khi phù hợp.

Không cần gửi mọi thuộc tính trong mọi event. Thu thập tối thiểu những trường có khả năng giúp trả lời câu hỏi vận hành.

### Gắn template vào event

Ví dụ một record RUM đã được tổng hợp:

~~~json
{
  "page_type": "product",
  "device": "mobile",
  "market": "VN",
  "auth_state": "anonymous",
  "lcp_ms": 3200,
  "inp_ms": 240,
  "cls": 0.08,
  "app_release": "2026.12.15"
}
~~~

Đây là ví dụ minh họa, không phải định dạng bắt buộc. Hệ thống thực tế cần xác định schema, đơn vị và chính sách lưu trữ.

### Dùng thư viện đo chuẩn

Có thể dùng thư viện web-vitals của Google để thu thập các chỉ số Core Web Vitals theo định nghĩa phù hợp. Cách này giúp tránh tự viết phép đo thiếu chính xác, đặc biệt với INP và CLS. Nếu tự triển khai PerformanceObserver, cần hiểu rõ vòng đời metric, attribution và thời điểm gửi dữ liệu.

### Chỉ gửi dữ liệu đã sẵn sàng

Một số metric chỉ có giá trị cuối hoặc ổn định khi trang sắp rời khỏi trạng thái quan sát, hoặc khi có tương tác. Hệ thống RUM cần dùng callback phù hợp và bảo đảm event không bị gửi lặp hoặc bỏ sót khi navigation thay đổi.

### Bảo vệ quyền riêng tư

- Không gửi email, tên, số điện thoại, địa chỉ hoặc nội dung biểu mẫu vào event hiệu năng.
- Không đưa user ID hoặc account ID trực tiếp vào báo cáo nếu không có căn cứ và kiểm soát phù hợp.
- Dùng phân đoạn tổng quát, có số lượng mẫu đủ lớn.
- Giới hạn thời gian lưu và quyền truy cập.
- Kiểm tra chính sách consent và yêu cầu pháp lý áp dụng.
- Tránh tạo tổ hợp phân đoạn quá nhỏ có thể nhận diện một cá nhân.

## 14. Chuẩn hóa URL và dimension trước khi phân tích

URL có thể chứa tham số chiến dịch, mã phiên, bộ lọc hoặc thông tin cá nhân. Nếu dùng nguyên URL làm dimension, báo cáo dễ bị phân mảnh thành hàng nghìn giá trị.

### Chuẩn hóa URL

Có thể chuẩn hóa bằng cách:

- Loại bỏ tham số tracking không ảnh hưởng nội dung.
- Chuẩn hóa host, giao thức và dấu slash theo quy tắc website.
- Thay ID sản phẩm bằng nhãn page type khi báo cáo tổng quan.
- Giữ lại tham số có ý nghĩa nếu chúng tạo ra trang hoặc trạng thái nội dung riêng.
- Loại bỏ token, session ID và dữ liệu nhạy cảm khỏi event.

Không xóa mọi query parameter một cách máy móc. Một tham số có thể thay đổi kết quả lọc, ngôn ngữ hoặc phiên bản nội dung. Quy tắc chuẩn hóa cần phản ánh kiến trúc website.

### Tạo dimension có giá trị ổn định

| Dimension | Ví dụ | Mục đích |
|---|---|---|
| page_type | product, category, article | Nhóm template |
| device_category | mobile, desktop, tablet | So sánh thiết bị |
| market | VN, SG, AU | So sánh thị trường |
| auth_state | anonymous, authenticated | So sánh trạng thái phiên |
| traffic_group | organic, paid, referral | So sánh nguồn truy cập |
| app_release | 2026.12.15 | Đối chiếu bản phát hành |
| browser_family | Chrome, Safari, Firefox | Điều tra khác biệt môi trường |

Dimension cần có từ điển giá trị và quy tắc điền rõ ràng. Nếu một team dùng mobile, team khác dùng phone, dữ liệu sẽ bị tách thành hai nhóm dù cùng ý nghĩa.

## 15. Liên kết hiệu năng với analytics và kết quả kinh doanh

Core Web Vitals giúp đánh giá trải nghiệm nhưng không tự trả lời trang chậm ảnh hưởng thế nào đến mục tiêu kinh doanh. Cần kết hợp hiệu năng với các hành vi có ý nghĩa.

Các chỉ số có thể đối chiếu gồm Landing page sessions, engagement, add to cart, begin checkout, purchase hoặc lead submission, form error, search refinement/filter usage, bounce/exit theo định nghĩa báo cáo và revenue hoặc lead value nếu được phép phân tích.

### Không kết luận nhân quả chỉ từ tương quan

Nếu nhóm có LCP cao cũng có tỷ lệ chuyển đổi thấp, điều đó chưa chứng minh LCP là nguyên nhân duy nhất. Hai nhóm có thể khác về nguồn truy cập, giá sản phẩm, thiết bị, thị trường hoặc ý định người dùng.

Cần kiểm soát các yếu tố gây nhiễu:

- So sánh cùng template và cùng thiết bị.
- So sánh cùng thị trường và khoảng thời gian.
- Kiểm tra nguồn truy cập và chiến dịch.
- Xem xét mùa vụ, tồn kho, giá và thay đổi UX.
- Nếu có thể, dùng thử nghiệm có kiểm soát để đo tác động của thay đổi hiệu năng.

### Ví dụ phân tích

Nếu trang sản phẩm mobile có LCP cao và tỷ lệ add-to-cart thấp, kiểm tra ảnh LCP, thời gian hiển thị giá và nút mua, API tồn kho, layout shift và lỗi tương tác. Nếu chỉ nhóm người dùng đăng nhập gặp vấn đề, kiểm tra cá nhân hóa và API tài khoản trước khi thay đổi ảnh hoặc template chung.

## 16. Chẩn đoán LCP theo template và phân đoạn

Khi LCP kém, không nên chỉ ghi “ảnh tải chậm”. Cần xác định giai đoạn nào tạo ra phần lớn độ trễ.

Có thể chia LCP thành bốn phần:

1. **TTFB:** thời gian chờ byte đầu tiên từ máy chủ.
2. **Resource load delay:** thời gian từ khi nhận HTML đến lúc trình duyệt bắt đầu tải tài nguyên LCP.
3. **Resource load duration:** thời gian tải tài nguyên LCP.
4. **Element render delay:** thời gian từ khi tải xong tài nguyên đến khi phần tử được hiển thị.

### Cách đọc theo nguyên nhân

| Dấu hiệu | Hướng điều tra |
|---|---|
| TTFB cao trên nhiều template | Máy chủ, CDN, cache, truy vấn và API dùng chung |
| Resource load delay cao | Ảnh được phát hiện muộn, CSS background, JS tạo ảnh hoặc lazy loading sai |
| Resource load duration cao | Ảnh quá lớn, server ảnh chậm, định dạng hoặc CDN chưa tối ưu |
| Element render delay cao | CSS chặn, JavaScript, font, main thread hoặc nội dung chờ hydrate |

### Ví dụ theo template

**Trang sản phẩm:** phần tử LCP thường là ảnh sản phẩm chính. Kiểm tra kích thước ảnh, srcset, preload khi phù hợp, priority, CDN và việc ảnh có bị lazy-load nhầm không.

**Trang danh mục:** LCP có thể là tiêu đề hoặc ảnh sản phẩm đầu tiên. Kiểm tra API danh sách, thời điểm tạo card, ảnh đầu danh sách và các bộ lọc chặn render.

**Bài viết:** LCP có thể là ảnh đại diện hoặc khối tiêu đề. Kiểm tra font, ảnh hero, quảng cáo đầu trang và CSS.

### So sánh mobile và desktop

Nếu LCP chỉ xấu trên mobile, kiểm tra ảnh responsive có tải đúng kích thước, JavaScript có quá nặng với CPU yếu, server có phân phối tài nguyên khác và layout mobile có làm ảnh LCP xuất hiện muộn hay không.

Nếu LCP xấu trên mọi thiết bị và template, ưu tiên kiểm tra TTFB, CDN, origin và các tài nguyên dùng chung.

## 17. Chẩn đoán INP theo template và nhóm người dùng

INP kém thường liên quan đến khả năng phản hồi của main thread và cách ứng dụng xử lý tương tác.

Có thể phân tích độ trễ của tương tác qua ba phần:

- Input delay: thời gian từ khi người dùng tương tác đến khi event handler có thể bắt đầu.
- Processing duration: thời gian xử lý event handler và công việc đồng bộ liên quan.
- Presentation delay: thời gian trình duyệt cần để cập nhật và trình bày frame tiếp theo.

### Dấu hiệu theo template

| Template | Tương tác cần kiểm tra | Nguyên nhân có thể |
|---|---|---|
| Danh mục | Mở bộ lọc, chọn sắp xếp, chuyển trang | Render danh sách lớn, lọc đồng bộ, nhiều listener |
| Sản phẩm | Chọn biến thể, tăng số lượng, thêm giỏ | Tính lại giá, cập nhật nhiều component, script bên thứ ba |
| Tìm kiếm | Nhập từ khóa, chọn gợi ý | Request liên tục, debounce thiếu, render kết quả nặng |
| Thanh toán | Nhập biểu mẫu, chọn phương thức | Validation đồng bộ, SDK thanh toán, nhiều lần render |
| Bài viết | Mở menu, tab, mục lục | Script quảng cáo, widget, event handler nặng |

### Dấu hiệu theo thiết bị

Nếu INP xấu chủ yếu trên mobile, kiểm tra CPU, long tasks, JavaScript bundle và số lượng component được cập nhật sau tương tác. Nếu chỉ một browser family gặp vấn đề, kiểm tra API trình duyệt, polyfill, extension hoặc khác biệt triển khai.

### Dấu hiệu theo nhóm người dùng

Nếu người đăng nhập có INP kém hơn, kiểm tra tác vụ cá nhân hóa, đồng bộ giỏ hàng, notification, dữ liệu tài khoản và script xác thực. Nếu người dùng mới gặp vấn đề, kiểm tra onboarding, banner và các script tải trong phiên đầu tiên.

### Không sửa bằng cách giảm mọi tương tác

Mục tiêu là giảm công việc không cần thiết và làm cho phản hồi quan trọng xuất hiện sớm. Có thể chia tác vụ, trì hoãn công việc không cấp thiết, giảm component render, dùng virtualization cho danh sách dài và tối ưu event handler.

## 18. Chẩn đoán CLS theo template và trạng thái người dùng

CLS thường xuất hiện khi kích thước hoặc vị trí phần tử thay đổi sau khi nội dung đã được vẽ.

### Nguyên nhân theo template

- Trang sản phẩm: ảnh gallery, giá khuyến mại, widget đánh giá hoặc biến thể tải muộn.
- Danh mục: ảnh card không có tỷ lệ cố định, banner chiến dịch và thanh bộ lọc.
- Bài viết: quảng cáo, embed video, font và ảnh trong nội dung.
- Trang dịch vụ: bản đồ, đánh giá và widget liên hệ.
- Thanh toán: thông báo lỗi, validation hoặc phương thức thanh toán được chèn động.

### Nguyên nhân theo nhóm người dùng

- Người dùng mới nhìn thấy banner giới thiệu hoặc cookie notice.
- Người dùng đăng nhập nhận thêm khối cá nhân hóa.
- Một thị trường nhận nội dung dịch thuật dài hơn hoặc banner riêng.
- Người dùng mạng chậm nhận ảnh/font muộn hơn.

### Cách khắc phục

- Khai báo width/height hoặc aspect-ratio cho ảnh và video.
- Dành trước không gian cho quảng cáo và nội dung nhúng.
- Dùng font fallback có metric phù hợp và preload font quan trọng khi cần.
- Không chèn nội dung phía trên phần người dùng đang xem, trừ khi phản hồi với tương tác.
- Dành vùng ổn định cho thông báo và widget.
- Kiểm tra các trạng thái đăng nhập, locale và viewport khác nhau.

## 19. Phân tích tài nguyên dùng chung và bên thứ ba

Một template có thể phụ thuộc nhiều tài nguyên chung: analytics, quảng cáo, chat, bản đồ, video, review widget, A/B testing và consent manager.

### Lập danh mục tài nguyên

Với mỗi template, ghi script và stylesheet dùng chung, script chỉ tải ở một số route, domain bên thứ ba, kích thước transfer và thời gian tải, main-thread time nếu công cụ cung cấp, tác động đến LCP/INP/CLS, owner và lý do nghiệp vụ.

### Phân biệt tài nguyên bắt buộc và tùy chọn

Một script thanh toán có thể bắt buộc trên checkout nhưng không cần trên bài viết. Widget chat có thể hữu ích nhưng không cần tải trước khi người dùng mở. Bản đồ tương tác có thể được thay bằng ảnh hoặc khung xem trước trước khi tải SDK nặng.

### Đo trước khi loại bỏ

Không xóa script chỉ vì nó có kích thước lớn. Kiểm tra vai trò, điều kiện tải, dữ liệu chuyển đổi và yêu cầu sản phẩm. Có thể trì hoãn, chỉ tải ở route cần, chỉ tải sau tương tác hoặc thay thế bằng giải pháp nhẹ hơn.

## 20. Quy trình phân tích từ phát hiện đến xác minh

Một quy trình nhất quán giúp nhóm SEO, phát triển và sản phẩm cùng làm việc trên một tập dữ liệu.

1. **Xác định mục tiêu:** tìm template, thiết bị hoặc nhóm người dùng có trải nghiệm kém.
2. **Chọn nguồn dữ liệu:** Search Console, CrUX, PSI, Lighthouse, RUM và analytics.
3. **Chuẩn hóa nhóm:** gắn page type, device, market, traffic group và trạng thái phiên.
4. **Kiểm tra tính đại diện:** xem khoảng thời gian, số mẫu và dữ liệu thiếu.
5. **Xác định chỉ số:** LCP, INP, CLS và chỉ số hỗ trợ phù hợp.
6. **Tìm URL đại diện:** chọn trang có traffic và đặc điểm phổ biến trong nhóm.
7. **Tái hiện bằng lab:** chạy cùng cấu hình thiết bị, mạng và trạng thái cache.
8. **Phân tích kỹ thuật:** waterfall, phần tử LCP, long tasks, layout shift, API và console.
9. **Lập giả thuyết:** liên hệ triệu chứng với component hoặc tài nguyên.
10. **Ưu tiên bản sửa:** xem độ phủ URL, số người bị ảnh hưởng, tác động kinh doanh và công sức.
11. **Triển khai có kiểm soát:** ghi release, thời điểm và template bị tác động.
12. **Kiểm tra lại:** chạy lab test cùng cấu hình và xác nhận không phát sinh lỗi mới.
13. **Theo dõi field data:** chờ dữ liệu thực phản ánh thay đổi.
14. **Báo cáo:** nêu nhóm được cải thiện, nhóm còn vấn đề và giới hạn dữ liệu.

Ví dụ: website có nhiều traffic chuyển từ desktop sang mobile. Nếu mobile chậm hơn, p75 toàn site có thể xấu đi dù hiệu năng trong từng nhóm thiết bị không đổi. Vì vậy, luôn xem cả dữ liệu tổng hợp và dữ liệu theo phân đoạn.
## 21. Ưu tiên vấn đề theo tác động

Không phải lỗi có điểm Lighthouse thấp nhất luôn cần sửa trước. Cần xem phạm vi và mức độ ảnh hưởng.

Có thể chấm điểm ưu tiên dựa trên:

- Mức độ nghiêm trọng của chỉ số.
- Số URL hoặc lượt truy cập bị ảnh hưởng.
- Tỷ trọng mobile hoặc thị trường quan trọng.
- Mức độ ảnh hưởng đến chuyển đổi.
- Khả năng sửa ở template dùng chung.
- Độ chắc chắn của nguyên nhân.
- Công sức và rủi ro triển khai.

Ví dụ ma trận:

| Vấn đề | Phạm vi | Mức ảnh hưởng | Ưu tiên gợi ý |
|---|---|---|---|
| LCP kém ở template danh mục mobile | Nhiều URL, traffic lớn | Cao | Cao |
| CLS ở một banner trên vài landing page chiến dịch | Ít URL, chiến dịch ngắn | Trung bình/cao theo giá trị chiến dịch | Theo thời hạn |
| INP kém ở checkout mobile | Ít URL nhưng sát chuyển đổi | Rất cao | Rất cao |
| TTFB hơi cao ở trang ít traffic | Phạm vi nhỏ | Thấp | Sau nhóm trọng yếu |
| Một lần Lighthouse có điểm thấp nhưng field tốt | Chưa rõ | Chưa xác định | Điều tra trước khi ưu tiên |

Có thể dùng công thức nội bộ dựa trên tác động, độ phủ, độ tin cậy của bằng chứng và công sức sửa. Cần định nghĩa thang điểm và không xem công thức là chuẩn phổ quát. Mục đích là giúp nhóm xếp thứ tự nhất quán, không tạo cảm giác chính xác giả.

## 22. Ví dụ thực hành: LCP kém trên mobile ở template sản phẩm

Tình huống giả định:

- Website có 4.000 URL sản phẩm dùng chung template.
- Field data cho thấy p75 LCP mobile là 3,4 giây; desktop là 2,1 giây.
- URL Inspection và PSI được dùng để chọn một số trang đại diện.
- Lab test mobile cho thấy ảnh sản phẩm chính tải muộn và có kích thước lớn.
- Các trang sản phẩm có cùng component gallery.

### Phân tích

Vấn đề tập trung ở mobile và template sản phẩm. Chưa có bằng chứng cho thấy máy chủ là nguyên nhân chính vì desktop của cùng template có kết quả tốt hơn. Cần kiểm tra kích thước ảnh responsive, cách phát hiện ảnh LCP và thứ tự tải tài nguyên.

### Hướng xử lý

1. Xác nhận ảnh gallery đầu tiên là phần tử LCP trên các URL đại diện.
2. Tạo ảnh phù hợp với viewport và dùng srcset/sizes đúng.
3. Không lazy-load ảnh LCP nếu nó cần hiển thị ngay.
4. Chỉ preload ảnh LCP khi xác định được tài nguyên và tránh preload nhiều ảnh không cần thiết.
5. Kiểm tra CDN, định dạng và cache ảnh.
6. Chạy lại lab trên cùng cấu hình mobile.
7. Theo dõi field data theo template và thiết bị.

### Tiêu chí hoàn tất

- Ảnh LCP được phát hiện sớm và tải đúng kích thước.
- LCP lab cải thiện trên cùng cấu hình.
- Không làm tăng CLS hoặc tải thừa trên desktop.
- Field data mobile cải thiện sau khi đủ thời gian quan sát.

## 23. Ví dụ thực hành: INP kém ở người dùng đăng nhập

Tình huống giả định:

- Người dùng ẩn danh trên trang danh mục có INP tốt.
- Người dùng đăng nhập trên cùng template có INP cao hơn.
- RUM cho thấy sau khi chọn bộ lọc, ứng dụng cập nhật danh sách, đồng bộ giỏ hàng và tải gợi ý cá nhân hóa.
- Một tác vụ JavaScript dài xuất hiện ngay sau thao tác.

### Phân tích

Khác biệt gắn với trạng thái đăng nhập và logic cá nhân hóa. Chỉ tối ưu ảnh hoặc CSS không giải quyết nguyên nhân tương tác.

### Hướng xử lý

1. So sánh các event và API request giữa hai nhóm.
2. Xác định tác vụ đồng bộ chạy sau thao tác lọc.
3. Tách cập nhật giao diện cần thiết khỏi công việc cá nhân hóa không cấp thiết.
4. Tránh render lại toàn bộ danh sách khi chỉ một phần thay đổi.
5. Chia nhỏ tác vụ dài và trì hoãn công việc nền.
6. Đo INP lại theo template, thiết bị và auth state.

### Tiêu chí hoàn tất

- Thao tác lọc phản hồi sớm hơn.
- Công việc cá nhân hóa không chặn phản hồi trực tiếp.
- INP field của nhóm đăng nhập cải thiện.
- Chức năng giỏ hàng và cá nhân hóa vẫn chính xác.

## 24. Ví dụ thực hành: CLS tăng ở người dùng mới tại một thị trường

Tình huống giả định:

- Trang bài viết có CLS tốt với người dùng quay lại.
- Người dùng mới tại thị trường VN có CLS cao hơn.
- Một banner consent và khối quảng cáo xuất hiện sau khi script tải.
- Hai khối này đẩy phần tiêu đề và nội dung xuống dưới.

### Phân tích

Vấn đề gắn với trạng thái người dùng mới và thị trường có cấu hình consent/quảng cáo riêng. Cần kiểm tra vị trí chèn, kích thước và thứ tự hiển thị của các khối.

### Hướng xử lý

1. Xác định layout shift source bằng công cụ lab hoặc RUM attribution.
2. Dành trước không gian phù hợp cho banner hoặc hiển thị banner theo lớp không đẩy nội dung.
3. Dành vùng ổn định cho quảng cáo.
4. Kiểm tra nội dung dịch thuật và chiều cao banner ở các viewport.
5. Chạy lại với phiên sạch, người dùng mới và thị trường tương ứng.
6. Theo dõi CLS theo nhóm sau triển khai.

### Tiêu chí hoàn tất

- Banner và quảng cáo không gây dịch chuyển bất ngờ.
- Nội dung chính giữ vị trí ổn định.
- CLS của nhóm người dùng mới cải thiện.
- Cơ chế consent và quảng cáo vẫn hoạt động đúng.

## 25. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra trang chủ | Bỏ sót vấn đề ở template sản phẩm, danh mục hoặc checkout | Chọn URL đại diện theo từng template |
| Chỉ xem điểm Lighthouse | Không hiểu trải nghiệm field của người dùng | Kết hợp field và lab data |
| Dùng trung bình toàn site | Nhóm thiết bị hoặc template kém bị che khuất | Phân tích p75 và phân đoạn |
| Gộp mobile và desktop | Không nhận ra vấn đề thiết bị | Báo cáo riêng theo device |
| Cho rằng CrUX có thể lọc theo login | Dùng sai khả năng dữ liệu | Dùng RUM/analytics cho phân đoạn tùy chỉnh |
| So sánh nhóm quá nhỏ | Kết luận thiếu ổn định | Ghi cỡ mẫu và mở rộng khoảng thời gian |
| Chỉ sửa một URL mẫu | Thành phần dùng chung vẫn lỗi ở URL khác | Kiểm tra nhiều URL trong cùng template |
| Tối ưu ảnh nhưng bỏ qua JavaScript | INP vẫn kém | Phân tích main thread và event handler |
| Dùng lazy loading cho ảnh LCP | Ảnh chính được phát hiện muộn | Ưu tiên tải ảnh LCP đúng cách |
| Không dành chỗ cho ảnh/quảng cáo | CLS tăng khi nội dung tải | Khai báo kích thước và vùng dự phòng |
| Thu thập quá nhiều dữ liệu người dùng | Tăng rủi ro riêng tư và chi phí | Chỉ thu thập dimension cần thiết |
| Không chuẩn hóa URL | Báo cáo bị phân mảnh | Chuẩn hóa route và tham số có quy tắc |
| Đánh giá tương quan là quan hệ nhân quả | Sửa sai nguyên nhân | Kiểm soát nguồn, thiết bị, thị trường và mùa vụ |
| Không ghi nhận release | Khó liên hệ biến động với thay đổi | Gắn phiên bản và ngày triển khai |
| Chỉ đo lab sau sửa | Chưa biết người dùng thật có cải thiện | Theo dõi field data sau triển khai |

## 26. Mẫu báo cáo phân tích hiệu năng

Có thể dùng cấu trúc sau để báo cáo cho nhóm SEO, phát triển và sản phẩm.

| Trường | Nội dung cần ghi |
|---|---|
| Kỳ phân tích | Ngày bắt đầu, kết thúc và nguồn dữ liệu |
| Template | Product, category, article, checkout... |
| Thiết bị | Mobile, desktop, tablet |
| Nhóm người dùng | New/returning, auth state, traffic group nếu có |
| Thị trường | Quốc gia hoặc vùng tổng hợp |
| Số mẫu | Sessions, navigations hoặc page views theo nguồn |
| Chỉ số | LCP, INP, CLS, TTFB và p75 |
| Trạng thái | Good, Need improvement, Poor hoặc chưa đủ dữ liệu |
| Triệu chứng | Mô tả vấn đề người dùng gặp |
| Nguyên nhân giả thuyết | Component, tài nguyên, API hoặc cache |
| Bằng chứng | Search Console, CrUX, RUM, PSI, trace |
| Hành động | Bản sửa và owner |
| Kết quả lab | Trước/sau cùng cấu hình |
| Kết quả field | Trước/sau và khoảng thời gian quan sát |
| Giới hạn | Cỡ mẫu, dữ liệu thiếu, thay đổi đồng thời |

### Ví dụ tóm tắt

| Nhóm | LCP p75 | INP p75 | CLS p75 | Nhận định |
|---|---:|---:|---:|---|
| Product – mobile – anonymous | 3,4 s | 180 ms | 0,08 | LCP cần cải thiện |
| Product – desktop – authenticated | 2,0 s | 260 ms | 0,06 | Điều tra INP |
| Category – mobile – organic | 2,8 s | 320 ms | 0,12 | Cần xử lý LCP, INP và CLS |
| Article – mobile – returning | 2,2 s | 150 ms | 0,18 | CLS cần cải thiện |

Đây là số liệu giả định nhằm minh họa cách trình bày. Không dùng chúng làm benchmark cho website thực tế.

## 27. Checklist triển khai

### Chuẩn bị dữ liệu

- [ ] Đã lập danh mục template và quy tắc phân loại URL.
- [ ] Đã xác định device category theo từng nguồn dữ liệu.
- [ ] Đã xác định các nhóm người dùng cần phân tích.
- [ ] Đã chọn field data và lab data phù hợp.
- [ ] Đã ghi khoảng thời gian, cỡ mẫu và giới hạn dữ liệu.
- [ ] Đã chuẩn hóa URL và dimension.
- [ ] Đã kiểm tra chính sách quyền riêng tư cho RUM/analytics.

### Chẩn đoán

- [ ] Đã xem LCP, INP và CLS ở p75.
- [ ] Đã phân đoạn mobile và desktop.
- [ ] Đã so sánh các template chính.
- [ ] Đã xem nhóm người dùng, thị trường hoặc nguồn truy cập nếu có dữ liệu.
- [ ] Đã chọn URL đại diện.
- [ ] Đã tái hiện bằng lab với cấu hình nhất quán.
- [ ] Đã xác định nguyên nhân ở tài nguyên, main thread, API, cache hoặc layout.

### Triển khai và đo lường

- [ ] Đã ghi giả thuyết, owner và mức ưu tiên.
- [ ] Đã lưu baseline trước khi sửa.
- [ ] Đã kiểm tra lab trước/sau cùng cấu hình.
- [ ] Đã kiểm tra các template và thiết bị liên quan.
- [ ] Đã ghi nhận release và thời điểm triển khai.
- [ ] Đã theo dõi field data sau sửa.
- [ ] Đã kiểm tra tác động đến chuyển đổi và hành vi.
- [ ] Đã cập nhật báo cáo và danh sách vấn đề còn tồn tại.

## 28. Kết luận

Phân tích hiệu năng theo template, thiết bị và nhóm người dùng giúp biến một điểm số tổng quát thành chẩn đoán có thể hành động. Hãy bắt đầu bằng việc chuẩn hóa template và dimension, kết hợp field data với lab data, đọc Core Web Vitals ở p75 và tách riêng các nhóm có điều kiện sử dụng khác nhau. Search Console và CrUX giúp nhận diện vấn đề trong dữ liệu thực; PageSpeed Insights và Lighthouse hỗ trợ điều tra URL; RUM và analytics cho phép phân đoạn sâu hơn theo trạng thái phiên, nguồn truy cập hoặc thị trường khi được cấu hình phù hợp. Khi đã xác định nhóm bị ảnh hưởng, hãy phân tích LCP, INP và CLS theo nguyên nhân kỹ thuật, ưu tiên sửa dựa trên độ phủ và giá trị người dùng, rồi xác minh cả lab lẫn field sau triển khai. Cần ghi rõ cỡ mẫu và giới hạn dữ liệu để tránh kết luận vượt quá bằng chứng.
