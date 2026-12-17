# Phân tích các báo cáo trải nghiệm và dữ liệu có cấu trúc được cung cấp

Google Search Console cung cấp các báo cáo giúp chủ website theo dõi một số khía cạnh của trải nghiệm trang và dữ liệu có cấu trúc. Những báo cáo này cho biết Google đã quan sát được điều gì, nhóm URL nào có vấn đề và nội dung nào có thể đủ điều kiện cho một số cách hiển thị nâng cao trên kết quả tìm kiếm.

Các báo cáo không phải là bản kiểm toán toàn diện cho mọi URL hoặc mọi loại schema. Chúng có phạm vi, ngưỡng dữ liệu và cách phân nhóm riêng. Một URL không xuất hiện trong báo cáo không nhất thiết là hoàn hảo; một cảnh báo cũng không tự động có nghĩa trang bị phạt hoặc mất thứ hạng. Người làm SEO cần hiểu nguồn dữ liệu, giới hạn báo cáo, cách xác minh và mối liên hệ giữa trải nghiệm thực tế với mục tiêu tìm kiếm.

Bài học này hướng dẫn cách đọc báo cáo Core Web Vitals, HTTPS và các báo cáo kết quả nhiều định dạng (rich results), xử lý lỗi dữ liệu có cấu trúc không phân tích được, sử dụng URL Inspection và Rich Results Test, ưu tiên vấn đề và xác minh sau khi sửa.

## 1. Phạm vi của các báo cáo trải nghiệm và dữ liệu có cấu trúc

Trong Search Console, các báo cáo liên quan thường được tìm thấy ở những khu vực sau:

| Báo cáo hoặc công cụ | Nội dung chính | Mục đích sử dụng |
|---|---|---|
| Core Web Vitals | LCP, INP, CLS dựa trên dữ liệu người dùng thực tế, phân theo thiết bị và nhóm URL | Phát hiện nhóm trang có trải nghiệm tải, tương tác hoặc ổn định hiển thị chưa tốt |
| HTTPS | Số lượng URL HTTP/HTTPS đã lập chỉ mục và một số vấn đề khi đánh giá phiên bản HTTPS | Kiểm tra việc phân phối trang an toàn và tín hiệu HTTPS |
| Enhancement reports | Lỗi, cảnh báo và mục hợp lệ của một số loại kết quả nhiều định dạng được Google hỗ trợ | Theo dõi dữ liệu có cấu trúc cho các tính năng tìm kiếm tương ứng |
| Unparsable structured data | Dữ liệu có cấu trúc không thể phân tích do lỗi cú pháp nghiêm trọng | Phát hiện lỗi parse trước khi Google xác định được loại dữ liệu |
| URL Inspection | Thông tin lập chỉ mục, lần crawl, canonical và kiểm tra trực tiếp URL | Điều tra một URL cụ thể và xác minh trạng thái hiện tại |

Tên và vị trí các báo cáo có thể thay đổi theo loại property, dữ liệu Google phát hiện và các cập nhật giao diện. Một số báo cáo chỉ xuất hiện khi property có dữ liệu phù hợp.

### Phân biệt báo cáo trải nghiệm trang tổng hợp với báo cáo hiện hành

Search Console từng có báo cáo Page Experience tổng hợp. Google đã thay đổi khu vực này để hướng người quản trị đến hướng dẫn trải nghiệm trang và các báo cáo riêng lẻ như Core Web Vitals và HTTPS. Bộ lọc tìm kiếm "Good page experience" trong Performance report cũng đã được ngừng hỗ trợ. Báo cáo Mobile Usability và công cụ Mobile-Friendly Test riêng của Search Console đã được nghỉ hưu từ tháng 12/2023.

Điều đó không có nghĩa trải nghiệm trang hoặc khả năng sử dụng trên di động không còn quan trọng. Nó có nghĩa người làm SEO cần sử dụng các báo cáo và công cụ hiện có để kiểm tra từng khía cạnh, thay vì tìm một điểm số tổng hợp duy nhất cho toàn bộ trải nghiệm.

Google cũng nêu rõ không có một tín hiệu "page experience" đơn lẻ quyết định thứ hạng. Core Web Vitals được sử dụng trong các hệ thống xếp hạng, nhưng điểm tốt không bảo đảm trang đứng đầu kết quả tìm kiếm. Nội dung phù hợp và hữu ích vẫn là trọng tâm.

## 2. Hiểu báo cáo Core Web Vitals

Core Web Vitals là nhóm chỉ số đo trải nghiệm thực tế của người dùng về tốc độ tải, khả năng phản hồi và độ ổn định hiển thị. Báo cáo Search Console lấy dữ liệu thực tế từ Chrome User Experience Report (CrUX), không phải kết quả của một lần chạy Lighthouse trên máy của người kiểm toán.

Báo cáo chia dữ liệu theo:

- **Thiết bị:** Mobile và Desktop được xem riêng.
- **Nhóm URL:** các trang tương tự được gom thành nhóm để thể hiện xu hướng chung.
- **Trạng thái:** Good (Tốt), Need improvement (Cần cải thiện) và Poor (Kém).
- **Chỉ số:** LCP, INP và CLS.

Trạng thái của một nhóm URL được xác định theo chỉ số có trạng thái kém nhất trong nhóm và thiết bị tương ứng. Một nhóm có LCP tốt nhưng CLS kém vẫn có thể được xếp trạng thái Kém.

### Nguồn dữ liệu và phạm vi

CrUX thu thập các chỉ số hiệu suất đã ẩn danh từ người dùng Chrome thực tế. Vì vậy:

- Báo cáo phản ánh trải nghiệm của một tập người dùng có dữ liệu, không phải mọi lượt truy cập.
- Một URL cần đủ dữ liệu mới xuất hiện trong báo cáo.
- Báo cáo chỉ hiển thị URL đã được lập chỉ mục và không phải danh sách đầy đủ mọi URL đã lập chỉ mục.
- Các URL tương tự có thể được nhóm lại; URL mẫu trong báo cáo đại diện cho một nhóm chứ không nhất thiết là toàn bộ URL bị ảnh hưởng.
- Dữ liệu field phản ánh thiết bị, mạng, vị trí và điều kiện người dùng thực tế.

Không có dữ liệu trong báo cáo không đồng nghĩa điểm số tốt. Có thể URL chưa đủ dữ liệu, chưa được lập chỉ mục hoặc không thuộc phạm vi báo cáo.

## 3. Đọc ba chỉ số Core Web Vitals

Ba chỉ số hiện hành gồm LCP, INP và CLS. Ngưỡng dưới đây được đánh giá ở phân vị thứ 75 (75th percentile) của dữ liệu người dùng, tức mục tiêu là phần lớn lượt truy cập đạt mức trải nghiệm tương ứng.

| Chỉ số | Đo lường | Tốt | Cần cải thiện | Kém |
|---|---|---:|---:|---:|
| LCP | Thời gian hiển thị phần tử nội dung lớn nhất | ≤ 2,5 giây | > 2,5 đến 4 giây | > 4 giây |
| INP | Độ trễ phản hồi của trang trước các tương tác người dùng | ≤ 200 ms | > 200 đến 500 ms | > 500 ms |
| CLS | Mức độ dịch chuyển bố cục ngoài dự kiến | ≤ 0,1 | > 0,1 đến 0,25 | > 0,25 |

### LCP – Largest Contentful Paint

LCP đo thời gian phần tử nội dung lớn nhất trong vùng nhìn thấy được hiển thị. Phần tử này thường là ảnh lớn, video poster hoặc khối văn bản lớn. LCP giúp hiểu khi nào người dùng nhìn thấy nội dung chính của trang.

Nguyên nhân LCP cao có thể gồm:

- Máy chủ phản hồi chậm hoặc thời gian phân giải kết nối dài.
- Tài nguyên LCP bị phát hiện muộn do tải qua JavaScript hoặc CSS.
- Ảnh hero quá lớn, sai định dạng hoặc chưa được tối ưu.
- Tài nguyên quan trọng bị trì hoãn bởi script hoặc stylesheet.
- Tắc nghẽn luồng chính khiến trình duyệt không thể hiển thị nội dung đúng lúc.

Khi điều tra, cần xác định phần tử LCP thật trên trang mẫu, kiểm tra thời gian phản hồi máy chủ, thời điểm phát hiện tài nguyên và thời gian tải/hiển thị.

### INP – Interaction to Next Paint

INP đánh giá độ phản hồi tổng thể của trang trong suốt lượt truy cập bằng cách quan sát độ trễ của các tương tác nhấp, chạm và bàn phím. Chỉ số này phản ánh mức độ nhanh chóng mà giao diện cập nhật sau tương tác.

INP đã thay thế First Input Delay (FID) làm Core Web Vital từ ngày 12/03/2024. Khi xem tài liệu hoặc báo cáo cũ, cần nhận biết FID là chỉ số lịch sử, không phải chỉ số Core Web Vitals hiện hành.

Nguyên nhân INP cao thường liên quan đến:

- JavaScript chạy lâu trên main thread.
- Event handler xử lý quá nhiều công việc đồng bộ.
- DOM lớn hoặc cập nhật giao diện quá nặng.
- Script bên thứ ba chiếm tài nguyên.
- Các tác vụ dài làm chậm lần render tiếp theo sau thao tác.

Hãy kiểm tra tương tác cụ thể bị chậm, loại thiết bị, mã xử lý sự kiện và tác vụ dài. Tối ưu điểm số chung mà không xác định tương tác thực tế có thể không giải quyết được vấn đề người dùng gặp phải.

### CLS – Cumulative Layout Shift

CLS đo mức độ dịch chuyển bố cục ngoài dự kiến trong suốt vòng đời trang. Ví dụ, người dùng chuẩn bị nhấp nút nhưng một quảng cáo hoặc ảnh tải muộn làm nút dịch chuyển, khiến họ nhấp nhầm.

Nguyên nhân phổ biến:

- Ảnh hoặc video không khai báo kích thước hoặc tỷ lệ khung hình.
- Quảng cáo, iframe hoặc nội dung nhúng được chèn mà không giữ chỗ.
- Banner hoặc thông báo được thêm phía trên nội dung hiện tại.
- Font tải muộn làm thay đổi kích thước dòng và bố cục.
- Nội dung động xuất hiện ngoài dự kiến.

Hãy xác định phần tử dịch chuyển và nguyên nhân, sau đó giữ chỗ cho tài nguyên, khai báo kích thước, tối ưu font hoặc điều chỉnh cách chèn nội dung.

## 4. Diễn giải nhóm URL và trạng thái trong Core Web Vitals

Trang tổng quan cho phép chọn Mobile hoặc Desktop. Trong mỗi thiết bị, báo cáo phân nhóm URL theo trạng thái và loại vấn đề. Khi mở chi tiết, bảng Examples thường đưa ra URL đại diện cho nhóm tương tự.

Quy trình đọc:

1. Chọn thiết bị có vấn đề.
2. Xem xu hướng số URL theo trạng thái Good, Need improvement và Poor.
3. Chọn loại chỉ số và trạng thái cụ thể.
4. Mở một URL mẫu trong nhóm.
5. Xác định mẫu trang hoặc thành phần dùng chung với các URL khác.
6. Kiểm tra dữ liệu chi tiết bằng PageSpeed Insights, Chrome DevTools hoặc Lighthouse.
7. Đối chiếu với thay đổi gần thời điểm chỉ số bắt đầu xấu đi.

### Không sửa từng URL nếu nguyên nhân nằm ở template

Nếu nhiều URL sản phẩm có cùng LCP cao do ảnh hero được tải theo một mẫu chung, cần xử lý template hoặc pipeline ảnh. Sửa từng trang riêng lẻ có thể tốn công và không ngăn lỗi tái diễn.

Ngược lại, nếu chỉ một URL có nội dung nhúng đặc biệt gây CLS, không nên thay đổi toàn bộ template chỉ vì một trường hợp. Hãy phân biệt lỗi ở cấp mẫu với lỗi riêng lẻ.

### Hiểu cửa sổ dữ liệu và độ trễ cập nhật

Core Web Vitals phản ánh dữ liệu người dùng trong một khoảng thời gian gần đây, thường được báo cáo theo cửa sổ 28 ngày trong tài liệu hỗ trợ. Sau khi sửa, dữ liệu không thay đổi ngay lập tức vì cần có lượt truy cập mới và thời gian để cửa sổ dữ liệu cập nhật.

Không nên kết luận thay đổi thất bại chỉ sau vài giờ. Hãy ghi ngày triển khai, kiểm tra ngay bằng công cụ lab để xác nhận thay đổi kỹ thuật, sau đó tiếp tục theo dõi field data.

## 5. Kết hợp Core Web Vitals với PageSpeed Insights và Lighthouse

Search Console cho biết nhóm URL có vấn đề dựa trên dữ liệu người dùng thực tế. PageSpeed Insights kết hợp dữ liệu field khi có với kết quả lab của Lighthouse để kiểm tra một URL cụ thể. Lighthouse tạo môi trường kiểm thử mô phỏng với điều kiện cấu hình; kết quả có thể thay đổi theo thiết bị, mạng, phiên bản trình duyệt và thời điểm chạy.

| Nguồn | Loại dữ liệu | Dùng để |
|---|---|---|
| Search Console Core Web Vitals | Field data được tổng hợp theo nhóm URL và thiết bị | Phát hiện phạm vi và xu hướng vấn đề thực tế |
| PageSpeed Insights | Field data nếu có và lab diagnostics | Xem chỉ số thực tế cùng gợi ý kỹ thuật cho URL |
| Lighthouse | Lab data trong điều kiện mô phỏng | Tái hiện, chẩn đoán và kiểm tra thay đổi |
| Chrome DevTools/Performance | Trace và hoạt động trình duyệt | Xác định script, render, network và layout shift |

Điểm Lighthouse cao không bảo đảm field data tốt. Ngược lại, một lần chạy Lighthouse thấp không chứng minh toàn bộ nhóm URL đều có trải nghiệm kém.

### Quy trình điều tra một vấn đề Core Web Vitals

1. Chọn nhóm URL và thiết bị bị ảnh hưởng trong Search Console.
2. Mở URL đại diện, kiểm tra PageSpeed Insights và xem field data nếu có.
3. Chạy Lighthouse hoặc Performance trace để tìm nguyên nhân lab có thể tái hiện.
4. Xác định phần tử, script hoặc tài nguyên gây ra chỉ số kém.
5. Đề xuất sửa ở đúng lớp: máy chủ, tài nguyên, template, JavaScript hoặc bố cục.
6. Kiểm tra lại lab sau sửa.
7. Theo dõi Search Console đến khi field data phản ánh thay đổi.

## 6. Đọc báo cáo HTTPS

Báo cáo HTTPS cho biết số URL HTTP và HTTPS đã được lập chỉ mục trong property phù hợp, cùng một số vấn đề khiến phiên bản HTTPS tương ứng không thể được lập chỉ mục. Báo cáo hiển thị mẫu URL để hỗ trợ kiểm tra, không phải danh sách đầy đủ mọi URL được phát hiện.

Google khuyến nghị sử dụng HTTPS để bảo vệ quyền riêng tư và bảo mật người dùng. Nếu một trang có cả phiên bản HTTP và HTTPS, Google ưu tiên phiên bản HTTPS khi các điều kiện phù hợp.

Theo tài liệu Search Console, HTTPS report chỉ có sẵn cho Domain property và HTTPS URL-prefix property. Nếu property không phù hợp, việc không nhìn thấy báo cáo không phải bằng chứng rằng website không có vấn đề HTTPS.

### Các vấn đề thường gặp

| Vấn đề | Ý nghĩa | Hướng kiểm tra |
|---|---|---|
| HTTP marked with canonical tag | Trang HTTP khai báo canonical về HTTP | Đảm bảo canonical của phiên bản chuẩn trỏ đến HTTPS |
| HTTPS has invalid certificate | Chứng chỉ HTTPS không hợp lệ | Kiểm tra chứng chỉ, hostname, chain và ngày hết hạn |
| Sitemap points to HTTP | Sitemap gửi URL HTTP được ghi nhận là canonical | Cập nhật sitemap dùng URL HTTPS chuẩn |
| HTTPS has redirect | URL HTTPS chuyển hướng về HTTP | Sửa redirect để đích cuối vẫn là HTTPS |
| HTTPS URL is roboted | URL HTTPS bị chặn bởi robots.txt | Kiểm tra quy tắc crawl có chặn nhầm không |
| HTTPS not evaluated | Google chưa đánh giá được phiên bản HTTPS tương ứng | Kiểm tra URL tương đương, crawl, mã phản hồi và lỗi sitewide |
| Other issues | Có vấn đề khác ngoài các nhóm cụ thể | Mở chi tiết và kiểm tra URL mẫu |

Một số trạng thái có thể tạm thời xuất hiện khi Google chưa crawl phiên bản HTTPS sau khi website mới triển khai. Hãy kiểm tra ngày crawl và trạng thái hiện tại trước khi sửa. Nếu nhiều URL gặp cùng lỗi chứng chỉ hoặc máy chủ, ưu tiên điều tra ở cấp hạ tầng.

### Checklist kiểm tra HTTPS ngoài báo cáo

- HTTP chuyển hướng đến HTTPS đúng một đích cuối phù hợp.
- URL HTTPS trả về mã phản hồi hợp lệ.
- Chứng chỉ hợp lệ cho hostname đang sử dụng.
- Canonical và internal links dùng URL HTTPS chuẩn.
- Sitemap chỉ chứa URL HTTPS chuẩn đang hoạt động.
- Hreflang, dữ liệu có cấu trúc và tài nguyên nhúng không trỏ nhầm về HTTP.
- Không có mixed content khiến trình duyệt tải tài nguyên không an toàn.
- Các hostname www/non-www và biến thể tên miền được xử lý nhất quán.

HTTPS report không thay thế một cuộc kiểm tra bảo mật đầy đủ. Nó không đánh giá toàn bộ cấu hình TLS, quyền truy cập, mã độc hoặc mọi vấn đề bảo mật của ứng dụng.

## 7. Hiểu báo cáo dữ liệu có cấu trúc và Enhancement reports

Dữ liệu có cấu trúc là markup giúp công cụ tìm kiếm hiểu các thực thể và thuộc tính của nội dung. Với những loại dữ liệu được Google hỗ trợ cho kết quả nhiều định dạng, Search Console có thể cung cấp báo cáo riêng trong khu vực Enhancements.

Ví dụ các loại báo cáo có thể xuất hiện tùy theo tính năng Google hỗ trợ và dữ liệu phát hiện:

- Product snippets hoặc Merchant listings.
- Review snippets.
- Recipe.
- Event.
- Job posting.
- Video.
- Breadcrumb.
- Một số loại kết quả nhiều định dạng khác theo Search Gallery hiện hành.

Danh sách hỗ trợ thay đổi theo thời gian. Không phải mọi loại schema.org đều tạo ra Enhancement report hoặc đủ điều kiện hiển thị rich result trên Google. Một website có thể dùng schema hợp lệ nhưng không thấy báo cáo cho loại đó.

### Các trạng thái phổ biến

Tùy báo cáo, Search Console có thể phân biệt:

- **Valid:** mục dữ liệu được phân tích và không có lỗi khiến mất điều kiện kỹ thuật cho tính năng được báo cáo.
- **Valid with warnings:** mục hợp lệ nhưng có thuộc tính khuyến nghị hoặc vấn đề cần xem xét.
- **Invalid/Error:** có lỗi ngăn mục đủ điều kiện cho tính năng tương ứng.
- **Not applicable/No data:** không có đủ dữ liệu hoặc không có mục thuộc loại báo cáo trong property.

Không nên diễn giải "Valid" thành cam kết rich result sẽ xuất hiện. Google có thể chọn không hiển thị kết quả nhiều định dạng dù markup hợp lệ và đáp ứng hướng dẫn.

### Đọc phạm vi và số lượng

Một URL có thể chứa nhiều structured data items. Một trang có thể có nhiều loại markup và mỗi loại có trạng thái riêng. Vì vậy:

- Số items không nhất thiết bằng số URL.
- Một URL có thể xuất hiện trong nhiều báo cáo hoặc nhiều loại lỗi.
- Một nhóm lỗi có thể ảnh hưởng nhiều trang do dùng chung template.
- Bảng Examples thường chỉ là mẫu URL, không phải danh sách đầy đủ.

Khi xuất dữ liệu, cần phân biệt số URL bị ảnh hưởng với số items dữ liệu có cấu trúc.

## 8. Phân biệt lỗi cú pháp với lỗi chất lượng và chính sách

Structured data có thể gặp nhiều lớp vấn đề:

### Lỗi phân tích cú pháp (parsing)

Unparsable structured data report liệt kê dữ liệu có cấu trúc không thể phân tích do lỗi cú pháp nghiêm trọng. Khi parser không xác định được loại dữ liệu dự kiến, vấn đề có thể xuất hiện trong báo cáo riêng này thay vì báo cáo enhancement của loại dữ liệu.

Các nguyên nhân có thể gồm:

- JSON không hợp lệ, thiếu dấu phẩy hoặc dấu ngoặc.
- Chuỗi không được escape đúng.
- Giá trị có kiểu dữ liệu sai.
- JSON-LD bị cắt hoặc sinh thiếu do lỗi template.
- HTML microdata hoặc RDFa có cấu trúc không hợp lệ.

Báo cáo unparsable chỉ xuất hiện khi Google phát hiện dữ liệu không phân tích được. Theo tài liệu trợ giúp, các mục trong báo cáo này là lỗi nghiêm trọng, không có cảnh báo hoặc mục hợp lệ.

### Lỗi dữ liệu hoặc thuộc tính theo loại tính năng

Parser có thể đọc được markup nhưng thuộc tính bắt buộc bị thiếu, sai định dạng hoặc không phù hợp. Trường hợp này thường được thể hiện trong báo cáo enhancement của loại dữ liệu tương ứng.

Ví dụ, dữ liệu sản phẩm có thể thiếu thông tin bắt buộc hoặc dùng giá trị không đúng kiểu. Cần đọc mô tả lỗi trong báo cáo và tài liệu dành cho loại rich result đó, không suy luận từ tên thuộc tính đơn lẻ.

### Vi phạm nguyên tắc nội dung hoặc structured data policies

Markup có thể hợp lệ về cú pháp nhưng vẫn không tuân thủ hướng dẫn. Ví dụ:

- Đánh dấu thông tin không hiển thị cho người dùng.
- Đánh giá hoặc rating không có thật.
- Khai báo sản phẩm, giá, tồn kho hoặc sự kiện sai thực tế.
- Dùng loại dữ liệu không đại diện cho nội dung chính của trang.
- Tạo markup gây hiểu lầm hoặc phục vụ mục đích spam.

Rich Results Test có thể không phát hiện được mọi vấn đề về tính trung thực hoặc chính sách. Một structured data manual action có thể khiến trang mất điều kiện hiển thị rich result, trong khi bản thân trang vẫn có thể xuất hiện trong kết quả tìm kiếm web thông thường.

## 9. Sử dụng Rich Results Test và URL Inspection

Hai công cụ này bổ trợ cho Search Console nhưng có mục tiêu khác nhau.

**Rich Results Test** kiểm tra dữ liệu có cấu trúc trên một URL hoặc đoạn code đối với các loại kết quả nhiều định dạng mà Google hỗ trợ. Công cụ giúp phát hiện lỗi kỹ thuật và xem những mục đủ điều kiện theo bài kiểm tra.

**URL Inspection** trong Search Console cung cấp thông tin Google ghi nhận về một URL, như trạng thái lập chỉ mục, canonical được chọn, lần crawl gần nhất và một số thông tin về trang. Live Test kiểm tra phiên bản hiện tại có thể truy cập được hay không, nhưng không đồng nghĩa Google đã lập chỉ mục lại URL.

### Quy trình kiểm tra một URL

1. Mở báo cáo enhancement và chọn lỗi hoặc cảnh báo.
2. Chọn URL mẫu bị ảnh hưởng.
3. Dùng URL Inspection để xem trạng thái Google đã ghi nhận, ngày crawl và canonical.
4. Chạy Rich Results Test trên URL hoặc code để xác định lỗi markup có thể tái hiện.
5. So sánh dữ liệu được đánh dấu với nội dung thực tế hiển thị trên trang.
6. Kiểm tra template hoặc CMS nếu nhiều URL có cùng lỗi.
7. Sửa và chạy lại Rich Results Test.
8. Khi đã sửa toàn bộ phạm vi, quay lại Search Console và chọn Validate Fix nếu báo cáo cung cấp chức năng này.

### Khi nào dùng Schema Markup Validator?

Schema Markup Validator tại validator.schema.org có thể giúp kiểm tra cấu trúc schema.org tổng quát. Rich Results Test tập trung vào những tính năng kết quả nhiều định dạng Google hỗ trợ. Hai công cụ có mục tiêu khác nhau; markup được validator chấp nhận không có nghĩa Google sẽ tạo rich result.

## 10. Hiểu quy trình Validate Fix và trạng thái xác minh

Sau khi sửa lỗi trong một báo cáo enhancement, Search Console có thể cho phép gửi yêu cầu Validate Fix. Việc này báo cho Google biết chủ website đã khắc phục và muốn kiểm tra lại các trường hợp liên quan.

Các trạng thái xác minh có thể gồm:

- **Started/Pending:** yêu cầu đã bắt đầu hoặc đang chờ kiểm tra.
- **Passed:** Google đã kiểm tra và không còn phát hiện vấn đề trong các trường hợp được xác minh.
- **Failed:** một ngưỡng các trang vẫn còn lỗi sau khi kiểm tra.
- **Other:** Google không thể truy cập URL hoặc không còn tìm thấy item; ý nghĩa phụ thuộc báo cáo.
- **N/A:** vấn đề biến mất mà không cần một lần xác minh do người dùng khởi chạy, tùy trường hợp.

Một URL có thể có trạng thái khác nhau cho các lỗi khác nhau. Ví dụ, lỗi thiếu thuộc tính A đã Passed nhưng lỗi thiếu thuộc tính B trên cùng trang vẫn Pending.

### Không nhầm Validate Fix với triển khai

Validate Fix không sửa code, không cập nhật CMS và không bảo đảm lỗi được xử lý ngay. Đội ngũ phải hoàn thành thay đổi trên website trước, kiểm tra live URL, sau đó mới yêu cầu Google xác minh.

Nếu Search Console vẫn báo lỗi sau khi sửa, kiểm tra ngày crawl cuối. Có thể Google chưa thu thập phiên bản mới. Cũng cần xác nhận lỗi có thực sự được sửa trên tất cả URL cùng template, không chỉ URL mẫu.

## 11. Ưu tiên vấn đề từ báo cáo trải nghiệm và dữ liệu có cấu trúc

Không phải mọi lỗi trong báo cáo đều có mức độ ảnh hưởng như nhau. Hãy kết hợp số URL, giá trị trang, khả năng tái hiện, mức ảnh hưởng đến người dùng và rủi ro mất điều kiện rich result.

### Khung ưu tiên

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| P1 – Khẩn cấp | Lỗi template làm dữ liệu sản phẩm sai trên nhiều URL; chứng chỉ HTTPS hết hạn; trải nghiệm tương tác hỏng trên luồng chuyển đổi | Điều tra nguyên nhân gốc và xử lý ngay |
| P2 – Cao | Nhiều URL quan trọng có LCP/INP/CLS kém; lỗi bắt buộc trong structured data của nhóm trang có giá trị | Lập kế hoạch sửa theo template và xác minh |
| P3 – Trung bình | Cảnh báo thuộc tính khuyến nghị, lỗi chỉ ảnh hưởng một nhóm nhỏ hoặc vấn đề trải nghiệm có phạm vi hạn chế | Đánh giá lợi ích và đưa vào backlog |
| P4 – Thấp | Cơ hội tối ưu nhỏ, dữ liệu chưa đủ hoặc URL ít giá trị | Theo dõi, kiểm tra thêm hoặc xử lý khi có nguồn lực |

### Cân nhắc mức độ ảnh hưởng

Với Core Web Vitals, xem thiết bị, số URL trong nhóm, mức kém của chỉ số và vai trò trang. Một trang thanh toán có INP cao có thể gây ảnh hưởng lớn đến chuyển đổi dù số URL ít. Một nhóm bài viết ít traffic có thể có mức ưu tiên thấp hơn nếu không có tác động lớn đến người đọc.

Với structured data, xem loại rich result, số URL, lỗi bắt buộc hay cảnh báo, và giá trị của trang. Không nên ưu tiên chỉ vì một loại schema có biểu tượng hoặc tên tính năng hấp dẫn.

Với HTTPS, ưu tiên lỗi chứng chỉ, redirect HTTPS về HTTP, canonical HTTP và sitemap trỏ HTTP trên những URL quan trọng. Kiểm tra lỗi tạm thời hoặc URL chưa được đánh giá trước khi tạo ticket diện rộng.

## 12. Ví dụ thực hành

### Ví dụ A: Nhóm trang sản phẩm có CLS kém trên mobile

Search Console báo một nhóm URL sản phẩm ở trạng thái Poor trên mobile. Chi tiết cho thấy CLS vượt ngưỡng. Kiểm tra URL đại diện bằng PageSpeed Insights và DevTools cho thấy ảnh gallery không giữ trước kích thước, còn khối khuyến mãi được chèn phía trên nút mua sau khi tải.

Phân tích:

1. Xác định hai nguồn dịch chuyển: ảnh không có tỷ lệ khung hình và banner được chèn muộn.
2. Kiểm tra xem các URL khác có dùng cùng product template không.
3. Sửa template để giữ không gian cho ảnh và banner.
4. Chạy lại lab test để xác nhận không còn layout shift đáng kể.
5. Theo dõi báo cáo Core Web Vitals trên mobile trong các tuần tiếp theo.

Không chỉ kiểm tra desktop vì báo cáo cho thấy vấn đề tập trung trên mobile.

### Ví dụ B: Báo cáo HTTPS cho biết sitemap đang trỏ HTTP

Search Console liệt kê một số URL HTTP với vấn đề sitemap points to HTTP. Crawl website cho thấy các trang HTTPS hoạt động nhưng sitemap cũ vẫn chứa URL HTTP.

Hành động:

1. Kiểm tra canonical của các trang và xác nhận HTTPS là phiên bản chuẩn.
2. Sửa cấu hình sinh sitemap để xuất HTTPS.
3. Kiểm tra redirect HTTP sang HTTPS và đích cuối.
4. Kiểm tra internal links, hreflang và dữ liệu có cấu trúc.
5. Gửi lại sitemap khi phù hợp và theo dõi báo cáo HTTPS.

Không cần thay nội dung trang chỉ để sửa một lỗi cấu hình sitemap.

### Ví dụ C: Structured data hợp lệ nhưng không có rich result

Một trang bài viết có JSON-LD hợp lệ trong Rich Results Test nhưng không có báo cáo enhancement tương ứng và không hiển thị rich result.

Đội ngũ cần kiểm tra loại schema đó có thuộc nhóm tính năng Google hỗ trợ hay không, trang có đáp ứng nội dung và chính sách hay không, dữ liệu có hiển thị cho người dùng không và Google đã crawl lại trang chưa. Không có enhancement report hoặc không có rich result không tự chứng minh markup sai.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao gây sai lệch | Cách xử lý |
|---|---|---|
| Tìm Page Experience report tổng hợp cũ | Báo cáo đã được thay đổi; các báo cáo thành phần được giữ riêng | Dùng Core Web Vitals và HTTPS report |
| Coi không có dữ liệu Core Web Vitals là điểm tốt | URL có thể thiếu dữ liệu hoặc không thuộc phạm vi báo cáo | Kiểm tra trạng thái lập chỉ mục và PageSpeed Insights |
| Chỉ chạy Lighthouse rồi kết luận field data | Lab data và dữ liệu người dùng thực tế khác nhau | Kết hợp Search Console/CrUX với lab diagnostics |
| Gộp Mobile và Desktop | Hai thiết bị có thể có trạng thái và nguyên nhân khác nhau | Phân tích riêng từng nền tảng |
| Coi mọi URL mẫu là toàn bộ URL bị lỗi | Bảng ví dụ đại diện cho nhóm URL và có giới hạn | Kiểm tra template và phạm vi thực tế |
| Cho rằng schema hợp lệ bảo đảm rich result | Google không bảo đảm hiển thị tính năng | Kiểm tra chính sách, nội dung, crawl và quyết định hiển thị |
| Cho rằng không có Enhancement report nghĩa là không có schema | Không phải loại schema nào cũng tạo báo cáo | Đối chiếu Search Gallery và công cụ kiểm tra |
| Sửa chỉ theo cảnh báo mà không xem trang | Có thể làm thay đổi nội dung hoặc dữ liệu đúng | Xác minh markup với nội dung hiển thị |
| Nhấn Validate Fix trước khi sửa toàn bộ template | Google có thể vẫn tìm thấy lỗi trên các URL khác | Sửa phạm vi gốc rồi mới xác minh |
| Xem HTTPS report như kiểm toán bảo mật đầy đủ | Báo cáo chỉ kiểm tra một phạm vi HTTPS nhất định | Kiểm tra thêm chứng chỉ, TLS, mixed content và bảo mật ứng dụng |

## 14. Quy trình vận hành định kỳ

Một quy trình gọn có thể thực hiện như sau:

1. Kiểm tra Core Web Vitals theo Mobile và Desktop.
2. Ghi nhận nhóm URL Poor hoặc Need improvement, chỉ số và xu hướng.
3. Kiểm tra HTTPS report và xác minh những lỗi ảnh hưởng URL chuẩn.
4. Mở từng Enhancement report đang có dữ liệu, xem lỗi, cảnh báo và valid items.
5. Kiểm tra Unparsable structured data nếu báo cáo xuất hiện.
6. Chọn URL mẫu và dùng URL Inspection, Rich Results Test hoặc PageSpeed Insights.
7. Phân loại vấn đề theo nguyên nhân: template, nội dung, dữ liệu, máy chủ hoặc cấu hình.
8. Giao owner, mức ưu tiên và tiêu chí nghiệm thu.
9. Sửa và kiểm tra lại trên phiên bản live.
10. Dùng Validate Fix khi báo cáo hỗ trợ và theo dõi đến khi có kết quả.

Nên kiểm tra sau mỗi lần thay đổi template, CMS, schema, ảnh, JavaScript hoặc hạ tầng có ảnh hưởng đến trải nghiệm. Với website ổn định, có thể rà soát theo chu kỳ phù hợp với tốc độ phát hành và mức độ rủi ro.

### Mẫu ghi nhận một vấn đề

| Trường | Nội dung |
|---|---|
| Issue ID | Mã phát hiện |
| Report | Core Web Vitals, HTTPS, Enhancement hoặc Unparsable |
| Device/feature | Mobile, Desktop hoặc loại rich result |
| Affected URL group | Nhóm URL và URL ví dụ |
| Status and metric | Poor, Need improvement, Error, Warning hoặc Valid |
| Evidence | Ảnh báo cáo, URL Inspection, test và dữ liệu trang |
| Root cause | Nguyên nhân đã xác minh hoặc giả thuyết |
| Recommendation | Hành động cần thực hiện |
| Owner and priority | Người phụ trách và mức ưu tiên |
| Validation | Cách kiểm tra sau sửa và trạng thái xác minh |

## 15. Checklist phân tích báo cáo trải nghiệm và dữ liệu có cấu trúc

Core Web Vitals:

- [ ] Đã xem riêng Mobile và Desktop.
- [ ] Đã xác định LCP, INP hoặc CLS là chỉ số gây trạng thái kém.
- [ ] Đã hiểu báo cáo dựa trên field data từ CrUX và nhóm URL tương tự.
- [ ] Đã kiểm tra URL mẫu bằng PageSpeed Insights hoặc DevTools.
- [ ] Đã tìm nguyên nhân ở template hoặc URL cụ thể.
- [ ] Đã phân biệt kết quả lab với field data và cho dữ liệu đủ thời gian cập nhật.

HTTPS:

- [ ] Property đủ điều kiện xem HTTPS report.
- [ ] Đã kiểm tra URL HTTP/HTTPS và trạng thái canonical.
- [ ] Đã kiểm tra chứng chỉ, redirect, sitemap và robots.
- [ ] Đã kiểm tra internal links, hreflang và tài nguyên hỗn hợp.
- [ ] Đã xác minh trạng thái hiện tại trước khi kết luận lỗi.

Dữ liệu có cấu trúc:

- [ ] Đã xác định loại Enhancement report đang được Google hỗ trợ.
- [ ] Đã phân biệt URL với structured data items.
- [ ] Đã phân loại lỗi cú pháp, lỗi thuộc tính và vấn đề chính sách.
- [ ] Đã kiểm tra nội dung markup có hiển thị và chính xác không.
- [ ] Đã dùng Rich Results Test và URL Inspection đúng mục đích.
- [ ] Đã kiểm tra Unparsable structured data khi báo cáo xuất hiện.
- [ ] Đã hiểu Valid không bảo đảm rich result sẽ hiển thị.

Sau khi sửa:

- [ ] Đã sửa nguyên nhân gốc và toàn bộ phạm vi template bị ảnh hưởng.
- [ ] Đã kiểm tra lại URL live và kết quả test.
- [ ] Đã gửi Validate Fix khi phù hợp.
- [ ] Đã theo dõi trạng thái xác minh và dữ liệu field theo thời gian.
- [ ] Đã lưu bằng chứng, owner và ngày hoàn tất.

## 16. Nguồn tham khảo chính thức

- [Báo cáo Core Web Vitals – Search Console Help](https://support.google.com/webmasters/answer/9205520?hl=vi)
- [Tìm hiểu Core Web Vitals và kết quả Google Search](https://developers.google.com/search/docs/appearance/core-web-vitals)
- [Tìm hiểu trải nghiệm trang trong Google Search](https://developers.google.com/search/docs/appearance/page-experience)
- [Báo cáo HTTPS – Search Console Help](https://support.google.com/webmasters/answer/11396518)
- [Nguyên tắc chung về dữ liệu có cấu trúc](https://developers.google.com/search/docs/appearance/structured-data/sd-policies)
- [Báo cáo dữ liệu có cấu trúc không phân tích được](https://support.google.com/webmasters/answer/9166415)
- [Báo cáo lập chỉ mục và xác minh lỗi – Search Console Help](https://support.google.com/webmasters/answer/7440203)
- [Rich Results Test](https://search.google.com/test/rich-results)
- [Schema Markup Validator](https://validator.schema.org/)

Các giao diện và loại báo cáo có thể thay đổi theo thời gian. Khi thực hiện kiểm toán, hãy mở tài liệu chính thức hiện hành từ chính báo cáo trong Search Console để xác nhận định nghĩa và hướng xử lý mới nhất.
