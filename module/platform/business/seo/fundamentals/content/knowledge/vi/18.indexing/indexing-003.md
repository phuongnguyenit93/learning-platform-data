# Phân biệt URL đã phát hiện nhưng chưa thu thập với URL đã thu thập nhưng chưa lập chỉ mục

Trong Google Search Console, hai trạng thái “Đã phát hiện – hiện chưa được lập chỉ mục” (Discovered – currently not indexed) và “Đã thu thập dữ liệu – hiện chưa được lập chỉ mục” (Crawled – currently not indexed) mô tả hai giai đoạn khác nhau trong quá trình xử lý URL. Ở trạng thái thứ nhất, Google đã biết URL nhưng chưa lấy nội dung trang tại thời điểm báo cáo. Ở trạng thái thứ hai, Google đã truy cập URL nhưng chưa chọn đưa URL đó vào chỉ mục.

Phân biệt đúng hai trạng thái giúp chọn đúng hướng chẩn đoán. Với URL đã phát hiện nhưng chưa thu thập, cần tìm hiểu khả năng khám phá, mức độ ưu tiên crawl, năng lực máy chủ và quy mô URL. Với URL đã thu thập nhưng chưa lập chỉ mục, cần xem phản hồi máy chủ, nội dung đã render, canonical, trùng lặp, chất lượng và giá trị riêng của trang.

Hai trạng thái không tự động có nghĩa website bị phạt, có lỗi nghiêm trọng hoặc trang sẽ không bao giờ được lập chỉ mục. Đây là trạng thái tại thời điểm Google báo cáo; chúng có thể thay đổi khi Google thu thập lại và đánh giá lại URL.

## 1. Hiểu ba giai đoạn: phát hiện, thu thập và lập chỉ mục

Để đọc đúng báo cáo, cần tách quá trình tìm kiếm thành các giai đoạn. Một URL có thể đi qua từng giai đoạn với độ trễ khác nhau và không có bảo đảm rằng mọi URL đã phát hiện sẽ được crawl hoặc mọi URL đã crawl sẽ được index.

### 1.1. Phát hiện URL (discovery)

Google biết đến một URL từ một hoặc nhiều nguồn, chẳng hạn:

- Liên kết nội bộ trong menu, breadcrumb, trang hub hoặc nội dung.
- URL trong sitemap XML đã gửi hoặc được phát hiện.
- Liên kết từ website khác.
- Chuyển hướng từ một URL đã biết.
- Các URL Google đã thấy trước đó hoặc nguồn khám phá khác.

Phát hiện chỉ có nghĩa công cụ tìm kiếm biết URL tồn tại. Nó chưa chứng minh Google đã tải trang, đọc nội dung hoặc đánh giá trang đủ điều kiện lập chỉ mục.

### 1.2. Thu thập dữ liệu (crawling)

Crawler gửi yêu cầu đến URL và nhận phản hồi từ máy chủ. Trong giai đoạn này, các yếu tố quan trọng gồm:

- DNS, kết nối và TLS có hoạt động không.
- robots.txt có cho phép crawler truy cập không.
- Máy chủ trả mã HTTP nào và có ổn định không.
- HTML, header và tài nguyên cần thiết có tải được không.
- Nội dung chính có xuất hiện trong phản hồi hoặc sau khi render JavaScript không.
- Có chuyển hướng, timeout, rate limit hoặc lỗi phụ thuộc không.

Một URL có thể được crawl nhưng chưa chắc được index. Crawl là bước lấy dữ liệu; index là quá trình xử lý, chọn lọc, chuẩn hóa và lưu nội dung đủ điều kiện để có thể xuất hiện trong kết quả tìm kiếm.

### 1.3. Lập chỉ mục (indexing)

Sau khi lấy và xử lý nội dung, Google đánh giá nhiều yếu tố như:

- Nội dung có thể truy cập và đọc được không.
- URL có bị `noindex` hoặc có chỉ thị kỹ thuật không phù hợp không.
- Trang có phải bản trùng lặp hoặc biến thể gần giống một URL khác không.
- Canonical được khai báo và URL đại diện Google chọn là gì.
- Trang có nội dung hữu ích, khác biệt và đáp ứng nhu cầu tìm kiếm không.
- Trang có phải soft 404, trang lỗi, trang rỗng hoặc trang chỉ có rất ít giá trị không.
- Nội dung có vi phạm chính sách spam hoặc các chính sách khác không.

Việc được lập chỉ mục cũng không đồng nghĩa URL sẽ xếp hạng cao hoặc xuất hiện cho mọi truy vấn. Indexing và ranking là những quyết định khác nhau.

### 1.4. Sơ đồ tổng quan

```mermaid
flowchart TD
    A[URL được phát hiện] --> B{Google đã crawl URL?}
    B -->|Chưa| C[Đã phát hiện - hiện chưa lập chỉ mục]
    C --> D[Đánh giá khám phá, ưu tiên crawl, máy chủ và quy mô URL]
    B -->|Rồi| E[Google lấy phản hồi và xử lý trang]
    E --> F{URL được chọn vào chỉ mục?}
    F -->|Chưa| G[Đã thu thập dữ liệu - hiện chưa lập chỉ mục]
    G --> H[Đánh giá nội dung, canonical, trùng lặp và khả năng index]
    F -->|Rồi| I[URL có thể xuất hiện trong kết quả tìm kiếm]
    I --> J[Đánh giá ranking theo truy vấn và nhiều tín hiệu khác]
```

## 2. Trạng thái “Đã phát hiện – hiện chưa được lập chỉ mục”

Trạng thái này có nghĩa Google đã biết URL nhưng chưa thu thập dữ liệu URL đó tại thời điểm trạng thái được ghi nhận. Google có thể đã lên lịch crawl sau hoặc chưa chọn URL để crawl trong chu kỳ hiện tại.

Trong tài liệu hỗ trợ Search Console, Google giải thích rằng URL đã được phát hiện nhưng chưa crawl có thể được để lại trong hàng đợi vì việc crawl có thể làm website quá tải; vì vậy Google dự kiến crawl URL vào thời điểm sau. Đây là một khả năng được Google nêu, không phải bằng chứng rằng mọi URL ở trạng thái này đều do máy chủ yếu.

### 2.1. Những nguyên nhân có thể gặp

| Nhóm nguyên nhân | Dấu hiệu cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| URL mới hoặc vừa được cập nhật | URL mới xuất hiện trong sitemap hoặc được thêm liên kết gần đây | Chờ chu kỳ xử lý phù hợp, xác minh URL có đường dẫn khám phá rõ. |
| Liên kết nội bộ yếu | URL chỉ có trong sitemap, ít trang liên kết hoặc nằm sâu trong cấu trúc | Thêm liên kết ngữ cảnh từ hub, danh mục hoặc trang liên quan. |
| Số lượng URL quá lớn | Nhiều URL lọc, tham số, tìm kiếm nội bộ hoặc biến thể gần giống | Kiểm soát không gian URL, loại bỏ biến thể không cần và ưu tiên URL chuẩn. |
| Năng lực crawl bị giới hạn | Log cho thấy máy chủ chậm, timeout hoặc lỗi trong các lần crawler truy cập host | Kiểm tra server, CDN, WAF, rate limit và mã HTTP. |
| Nhu cầu crawl thấp | URL ít quan trọng, ít thay đổi hoặc khó phân biệt với nhiều URL khác | Đánh giá giá trị trang và mức ưu tiên trong kiến trúc website. |
| Sitemap hoặc cấu trúc khám phá kém | Sitemap lỗi, URL không chuẩn hoặc thiếu đường dẫn nội bộ | Sửa sitemap, canonical và liên kết nội bộ. |

Đây là các giả thuyết để kiểm tra, không phải nguyên nhân được suy ra tự động chỉ từ nhãn trạng thái.

### 2.2. Những điều trạng thái này không chứng minh

- Không chứng minh URL bị Google phạt.
- Không chứng minh nội dung đã được đánh giá là kém chất lượng, vì Google chưa crawl URL trong trạng thái này.
- Không chứng minh máy chủ chắc chắn quá tải.
- Không chứng minh URL sẽ không bao giờ được crawl.
- Không chứng minh gửi yêu cầu lập chỉ mục nhiều lần sẽ khiến URL được crawl ngay.

Nếu URL chưa được crawl, không nên bắt đầu bằng việc viết lại toàn bộ nội dung dựa trên giả định Google đã đọc và đánh giá nó. Trước hết cần xác minh đường dẫn khám phá, khả năng truy cập và ưu tiên crawl.

### 2.3. Cách chẩn đoán trạng thái đã phát hiện nhưng chưa crawl

**Bước 1: Xác nhận URL và mục tiêu.** Kiểm tra URL có phải phiên bản chuẩn, có giá trị tìm kiếm và thực sự cần được index không. Nếu URL là trang lọc, tìm kiếm nội bộ hoặc biến thể tham số không cần thiết, có thể vấn đề nằm ở kiến trúc URL chứ không phải thiếu crawl.

**Bước 2: Kiểm tra nguồn phát hiện.** Xác định URL đến từ sitemap, liên kết nội bộ, liên kết ngoài hay nguồn khác. URL quan trọng nên có đường dẫn crawlable từ các trang liên quan; không nên chỉ dựa vào sitemap để thay thế kiến trúc liên kết.

**Bước 3: Kiểm tra sitemap.** Đảm bảo URL được khai báo là URL chuẩn, trả phản hồi phù hợp, không redirect không cần thiết, không có `noindex` và không bị chặn crawl ngoài ý muốn.

**Bước 4: Kiểm tra robots.txt và phản hồi máy chủ.** Xác nhận crawler được phép truy cập. Kiểm tra DNS, TLS, mã HTTP, timeout, 429, 5xx và WAF. Lưu ý: nếu URL bị chặn bởi robots.txt, Search Console thường có thể báo một lý do chặn riêng; đừng mặc định mọi URL chưa crawl đều do robots.

**Bước 5: Kiểm tra log máy chủ.** Tìm request của Googlebot đã xác minh cho URL và nhóm URL tương tự. Nếu chưa có request, có thể URL chưa được crawl. Nếu có request, xem mã trạng thái, thời gian phản hồi và thời điểm để đối chiếu với báo cáo Search Console.

**Bước 6: Đánh giá quy mô và ưu tiên URL.** Kiểm tra số lượng URL trùng lặp, tham số, bộ lọc, phân trang và các URL chất lượng thấp đang tạo cạnh tranh cho tài nguyên crawl. Không cố đẩy mọi URL vào sitemap hoặc thêm liên kết hàng loạt.

**Bước 7: Cải thiện khả năng khám phá.** Thêm liên kết nội bộ có ngữ cảnh từ trang liên quan, cập nhật sitemap và loại bỏ các đường dẫn gây nhiễu. Chỉ ưu tiên những URL thật sự có giá trị.

**Bước 8: Theo dõi lại.** Quan sát log crawler và trạng thái Search Console sau một khoảng thời gian phù hợp. Trạng thái báo cáo có độ trễ và không nhất thiết cập nhật ngay sau khi sửa.

## 3. Trạng thái “Đã thu thập dữ liệu – hiện chưa được lập chỉ mục”

Trạng thái này có nghĩa Google đã crawl URL nhưng hiện chưa chọn đưa URL đó vào chỉ mục. Google đã có cơ hội xem phản hồi của trang, nhưng quyết định index chưa được đưa ra hoặc trang chưa được chọn làm URL đại diện.

Điều này khác căn bản với “đã phát hiện nhưng chưa crawl”: ở đây, việc chỉ thêm liên kết hoặc gửi lại sitemap thường không giải quyết nguyên nhân nếu vấn đề nằm ở nội dung, canonical, trùng lặp hoặc khả năng xử lý trang.

### 3.1. Những nguyên nhân có thể gặp

| Nhóm nguyên nhân | Dấu hiệu cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Nội dung mỏng hoặc ít giá trị riêng | Trang có ít thông tin, chủ yếu là mẫu lặp hoặc nội dung chung chung | Bổ sung thông tin hữu ích, dữ liệu, ví dụ hoặc hướng dẫn riêng; hợp nhất nếu không cần URL độc lập. |
| Nội dung trùng lặp/gần trùng | Nhiều URL có nội dung giống nhau hoặc khác biệt rất nhỏ | Chọn URL đại diện, hợp nhất nội dung và chuẩn hóa canonical/redirect khi phù hợp. |
| Google chọn canonical khác | URL Inspection cho thấy Google-selected canonical khác user-declared canonical | Kiểm tra nội dung, redirect, sitemap và liên kết nội bộ có nhất quán không. |
| Soft 404 hoặc trang gần rỗng | URL trả 200 nhưng thông báo không có sản phẩm, nội dung không tồn tại hoặc trang trống | Trả mã HTTP đúng, bổ sung nội dung thực hoặc xử lý URL không còn tồn tại. |
| Nội dung chính không hiển thị sau render | HTML ban đầu thiếu nội dung, JavaScript lỗi hoặc API không trả dữ liệu | Kiểm tra rendered HTML, tài nguyên và khả năng render của Googlebot. |
| Nội dung tạm thời hoặc thiếu ổn định | Nội dung thay đổi theo phiên, cookie, vị trí hoặc trạng thái đăng nhập | Đảm bảo crawler nhận được nội dung công khai ổn định và nhất quán. |
| Chất lượng hoặc nhu cầu tìm kiếm chưa rõ | Trang không giải quyết nhu cầu riêng, khó phân biệt với URL khác | Đánh giá lại mục đích tồn tại, loại trang và giá trị với người dùng. |

Các nguyên nhân có thể chồng lấp. Ví dụ một trang danh mục gần trùng với trang khác, đồng thời chỉ hiển thị danh sách sản phẩm rất ngắn và có canonical không nhất quán.

### 3.2. Những điều trạng thái này không chứng minh

- Không có nghĩa trang chắc chắn bị phạt.
- Không có nghĩa chỉ cần thêm backlink là được index.
- Không có nghĩa Google đã crawl toàn bộ nội dung như người dùng nhìn thấy.
- Không có nghĩa mọi trang có ít chữ đều không thể được index.
- Không có nghĩa URL sẽ không được xem xét lại.
- Không có nghĩa thêm structured data sẽ tự động giải quyết vấn đề.

Độ dài nội dung không phải tiêu chí duy nhất. Trang ngắn vẫn có thể có giá trị nếu hoàn thành một nhu cầu cụ thể; trang dài vẫn có thể không có giá trị nếu lặp lại, thiếu chính xác hoặc không giúp người dùng.

### 3.3. Cách chẩn đoán trạng thái đã crawl nhưng chưa index

**Bước 1: Kiểm tra phiên bản URL được Google nhìn thấy.** Dùng URL Inspection để xem trạng thái lập chỉ mục, lần crawl gần nhất, loại crawler, phản hồi, canonical do website khai báo và canonical Google chọn nếu có dữ liệu.

**Bước 2: Chạy Live Test khi cần.** Kiểm tra URL hiện tại có thể truy cập và có thể index theo kiểm tra trực tiếp không. Live Test không đồng nghĩa URL đã được index hoặc bảo đảm sẽ được index; nó phản ánh khả năng truy cập tại thời điểm kiểm tra.

**Bước 3: Xác minh mã HTTP và chỉ thị.** Kiểm tra 200/3xx/4xx/5xx, meta robots, `X-Robots-Tag`, robots.txt, redirect và canonical. Nếu URL có `noindex`, cần hiểu đây là chủ đích hay cấu hình nhầm. Nếu bị chặn crawl, Google có thể không đọc được nội dung hoặc chỉ thị mới.

**Bước 4: Kiểm tra nội dung đã render.** Xem HTML được render, nội dung chính, liên kết, hình ảnh và các phần tải qua JavaScript. Đảm bảo trang không chỉ hiển thị spinner, placeholder, thông báo lỗi hoặc dữ liệu phụ thuộc cookie mà crawler không có.

**Bước 5: So sánh với URL tương tự.** Kiểm tra trang có nội dung trùng, biến thể lọc, phiên bản in, URL tham số hoặc trang khác đã được chọn làm canonical không. Đánh giá xem hai URL có thực sự cần tồn tại độc lập.

**Bước 6: Đánh giá giá trị nội dung.** Trang có trả lời đúng ý định tìm kiếm không? Có thông tin độc đáo, đầy đủ, đáng tin và cập nhật không? Có phần nào chỉ lặp lại nội dung từ trang khác hoặc mẫu tạo tự động không?

**Bước 7: Chọn hành động đúng.** Cải thiện nội dung nếu trang có vai trò độc lập; hợp nhất và redirect nếu hai URL phục vụ cùng nhu cầu; canonical nếu cần chỉ định bản đại diện cho nội dung tương tự; xóa hoặc trả 404/410 nếu trang không còn tồn tại; dùng `noindex` nếu không muốn index nhưng vẫn cần truy cập.

**Bước 8: Kiểm tra lại sau sửa.** Xác minh URL và nội dung mới bằng live test, kiểm tra canonical và sitemap, rồi theo dõi báo cáo. Yêu cầu lập chỉ mục có thể dùng cho URL quan trọng sau khi sửa, nhưng không bảo đảm index.

## 4. Bảng so sánh hai trạng thái

| Tiêu chí | Đã phát hiện – chưa crawl | Đã crawl – chưa index |
| --- | --- | --- |
| Google đã biết URL? | Có. | Có. |
| Google đã lấy nội dung URL? | Chưa theo trạng thái báo cáo. | Đã crawl. |
| Trang đã được đánh giá để index? | Chưa có dữ liệu crawl URL hiện tại để đánh giá đầy đủ. | Đã được xử lý nhưng chưa được chọn vào chỉ mục. |
| Hướng điều tra ưu tiên | Khám phá URL, liên kết nội bộ, sitemap, crawl capacity/demand, máy chủ và robots. | Nội dung render, HTTP, noindex, canonical, trùng lặp, soft 404 và giá trị trang. |
| Tác động của việc thêm liên kết nội bộ | Có thể giúp URL được khám phá và thể hiện tầm quan trọng. | Có thể bổ sung ngữ cảnh nhưng không tự giải quyết vấn đề chất lượng hoặc canonical. |
| Tác động của việc gửi sitemap | Hỗ trợ Google biết URL và cập nhật thông tin URL. | Giúp cung cấp tín hiệu URL chuẩn nhưng không ép index. |
| Cần kiểm tra log crawl? | Rất hữu ích để biết URL đã được yêu cầu hay chưa và phản hồi ra sao. | Hữu ích để xác nhận phản hồi và thời điểm crawl gần nhất. |
| Cần sửa nội dung ngay? | Chưa thể kết luận nội dung là nguyên nhân nếu Google chưa crawl. | Nên đánh giá nội dung và giá trị sau khi xác nhận Google đã nhận được phiên bản phù hợp. |

## 5. Công cụ và dữ liệu cần dùng

Không nên chẩn đoán chỉ dựa vào nhãn trong Page Indexing report. Kết hợp URL Inspection, sitemap, crawl log, robots.txt, dữ liệu máy chủ và kiểm tra nội dung thực tế.

### 5.1. Search Console – Page Indexing report

Báo cáo Page Indexing cho biết các nhóm URL được phát hiện trong phạm vi thuộc tính và trạng thái Google ghi nhận. Dùng báo cáo để:

- Xem số lượng URL ở từng trạng thái theo thời gian.
- Xác định nhóm URL, mẫu đường dẫn hoặc loại trang bị ảnh hưởng.
- So sánh URL quan trọng với URL biến thể.
- Xem ví dụ URL và mở URL Inspection khi cần.
- Theo dõi thay đổi sau khi khắc phục.

Không coi số lượng URL trong báo cáo là danh sách đầy đủ mọi URL Google biết đến. Báo cáo có thể có giới hạn mẫu và độ trễ cập nhật.

### 5.2. URL Inspection

URL Inspection giúp xem thông tin lập chỉ mục của một URL cụ thể, bao gồm trạng thái được biết, thông tin crawl, canonical và các dữ liệu có sẵn cho URL đó. Có thể dùng Live Test để kiểm tra khả năng truy cập hiện tại.

Phân biệt:

- **Dữ liệu trong chỉ mục:** phản ánh phiên bản Google đã xử lý trong lần crawl gần nhất được báo cáo.
- **Live Test:** kiểm tra URL tại thời điểm hiện tại; không phải quyết định index.
- **Request indexing:** yêu cầu Google xem xét crawl lại; không bảo đảm crawl ngay hoặc đưa URL vào chỉ mục.

### 5.3. Sitemap XML

Sitemap hỗ trợ khám phá URL, đặc biệt khi website có nhiều trang hoặc trang mới chưa có nhiều liên kết. Sitemap nên chứa URL chuẩn, có thể index và trả phản hồi phù hợp.

Không đưa mọi URL tham số hoặc trang không muốn index vào sitemap chỉ để tăng số lượng. Sitemap là tín hiệu, không phải lệnh index.

### 5.4. Crawl log và log máy chủ

Log giúp phân biệt URL chưa được crawler yêu cầu với URL đã được yêu cầu nhưng gặp lỗi. Khi phân tích Googlebot, cần xác minh request thực sự đến từ crawler của Google thay vì chỉ tin user-agent do client gửi.

Các trường hữu ích:

- Thời điểm request và múi giờ.
- URL, query string và phương thức HTTP.
- Mã trạng thái và thời gian phản hồi.
- User-agent, IP nguồn đã xác minh và host.
- Kích thước phản hồi, cache status và upstream status.
- Request ID hoặc trace ID nếu cần điều tra nhiều lớp.

### 5.5. Công cụ crawl và kiểm tra kỹ thuật

Crawler SEO có thể giúp phát hiện liên kết nội bộ, độ sâu nhấp chuột, canonical, meta robots, redirect, mã HTTP và trang mồ côi. Kết quả crawl mô phỏng của công cụ không đồng nghĩa Google đã crawl URL; hãy dùng nó để kiểm tra cấu trúc và lỗi kỹ thuật của website.

## 6. Quy trình ưu tiên xử lý URL

Không phải URL nào chưa index cũng cần xử lý. Trước tiên hãy xác định URL có nên được index hay không.

### 6.1. Phân loại mục tiêu

| Loại URL | Mục tiêu thường gặp | Hành động |
| --- | --- | --- |
| Trang sản phẩm/dịch vụ quan trọng | Có thể index | Ưu tiên kiểm tra nội dung, crawl, canonical và liên kết. |
| Bài hướng dẫn độc lập | Có thể index | Xác nhận giá trị, khả năng khám phá và nội dung render. |
| Biến thể lọc/sắp xếp trùng lặp | Thường không cần index | Chuẩn hóa URL, canonical hoặc quy tắc crawl theo thiết kế. |
| Trang tài khoản/giỏ hàng | Thường không cần index; có thể cần bảo vệ | Xác thực/phân quyền; xử lý index riêng nếu trang công khai. |
| Trang xác nhận hoặc kết quả tìm kiếm nội bộ | Thường không phải landing page tìm kiếm | Xem xét noindex, kiểm soát URL và không đưa vào sitemap. |
| URL đã bị gỡ | Không cần index nếu tài nguyên thực sự không còn | Trả 404/410 hoặc redirect đến trang thay thế thật sự tương đương. |

Không dùng một quy tắc cho mọi nhóm. Một trang lọc có thể có giá trị tìm kiếm nếu đáp ứng nhu cầu riêng; một trang sản phẩm hết hàng có thể vẫn hữu ích nếu có thông tin thay thế hoặc trạng thái phù hợp.

### 6.2. Xếp ưu tiên

Có thể chấm từng URL hoặc nhóm URL theo:

- Giá trị kinh doanh và vai trò trong hành trình người dùng.
- Nhu cầu tìm kiếm và mức độ phù hợp với truy vấn.
- Tầm quan trọng trong cấu trúc website.
- Mức độ ảnh hưởng của lỗi và số URL cùng bị tác động.
- Khả năng sửa và thời gian cần thiết.
- Khả năng nội dung thực sự xứng đáng được index.

Ưu tiên xử lý lỗi template ảnh hưởng hàng trăm URL quan trọng trước một URL ít giá trị. Nhưng không tạo liên kết hoặc nội dung hàng loạt chỉ để ép mọi URL được index.

### 6.3. Ghi nhận quyết định cho mỗi URL

Mỗi URL quan trọng nên có trạng thái mục tiêu và quyết định:

- **Keep and improve:** giữ URL và cải thiện nội dung hoặc kỹ thuật.
- **Consolidate:** hợp nhất vào URL khác và redirect phù hợp.
- **Canonicalize:** chỉ định URL đại diện khi có nội dung trùng hoặc tương tự.
- **Noindex:** giữ trang truy cập được nhưng không muốn lập chỉ mục.
- **Remove:** trả 404/410 nếu tài nguyên không còn và không có trang thay thế tương đương.
- **Protect:** dùng xác thực/phân quyền nếu nội dung không dành cho công chúng.

Ghi rõ lý do để tránh nhóm khác thêm URL trở lại sitemap hoặc xóa chỉ thị cần thiết trong lần triển khai sau.

## 7. Ví dụ chẩn đoán hai trạng thái

Các tình huống dưới đây là ví dụ giả định để minh họa cách suy luận, không phải dữ liệu của một website thực tế.

### 7.1. URL danh mục đã phát hiện nhưng chưa crawl

Một URL danh mục mới được thêm vào sitemap. Trang chủ và trang danh mục cha chưa có liên kết đến URL này. Search Console báo “Đã phát hiện – hiện chưa được lập chỉ mục”.

**Cách phân tích:**

1. Google đã biết URL qua sitemap.
2. Trạng thái cho biết URL chưa được crawl tại thời điểm báo cáo.
3. Chưa có cơ sở kết luận nội dung danh mục kém chất lượng vì Google chưa crawl URL.
4. Kiểm tra URL có phải trang chuẩn và có nhu cầu tìm kiếm riêng không.
5. Thêm liên kết ngữ cảnh từ danh mục cha nếu trang thực sự quan trọng.
6. Kiểm tra robots, phản hồi máy chủ, sitemap và log crawler.
7. Theo dõi crawl lại và trạng thái sau một khoảng thời gian.

**Quyết định:** cải thiện khám phá và xác minh khả năng crawl; chưa vội viết lại nội dung chỉ dựa trên trạng thái này.

### 7.2. URL bộ lọc đã crawl nhưng chưa index

Một website thương mại điện tử tạo URL lọc theo màu sắc và kích thước. Nhiều URL có danh sách sản phẩm gần giống nhau, chỉ khác thứ tự hoặc một tham số. Google đã crawl một số URL nhưng không index.

**Cách phân tích:**

1. Xác định tổ hợp lọc nào có nhu cầu tìm kiếm độc lập.
2. So sánh nội dung và danh sách sản phẩm giữa các URL.
3. Kiểm tra canonical do website khai báo và canonical Google chọn.
4. Xem URL có tạo giá trị riêng hay chỉ là biến thể kỹ thuật.
5. Giữ các landing page lọc hữu ích; hợp nhất hoặc chuẩn hóa các biến thể trùng lặp.
6. Cập nhật liên kết nội bộ và sitemap chỉ đến URL chuẩn.

**Quyết định:** xử lý kiến trúc URL và canonical cho biến thể không cần index; đầu tư nội dung cho landing page có nhu cầu riêng.

### 7.3. Bài hướng dẫn đã crawl nhưng chưa index

Google đã crawl một bài hướng dẫn nhưng trang chỉ có vài đoạn chung chung, trùng với nhiều bài khác và không có ví dụ hoặc quy trình riêng.

**Cách phân tích:**

1. Kiểm tra HTML đã render và xác nhận Google nhận được nội dung chính.
2. Kiểm tra canonical, noindex và mã HTTP.
3. So sánh với các URL khác cùng chủ đề.
4. Đánh giá bài có đáp ứng một ý định tìm kiếm riêng không.
5. Bổ sung thông tin thực tế, ví dụ, bằng chứng hoặc hợp nhất nếu không có vai trò độc lập.
6. Kiểm tra lại sau khi cập nhật.

**Quyết định:** xử lý giá trị nội dung và vai trò URL; không chỉ thêm từ khóa hoặc kéo dài bài một cách hình thức.

### 7.4. URL quan trọng bị phát hiện nhưng chưa crawl trong khi máy chủ lỗi

Nhiều URL sản phẩm mới được phát hiện. Trong cùng thời gian, log máy chủ ghi nhận timeout và 5xx trên nhóm endpoint sản phẩm.

**Cách phân tích:**

1. Xác minh request lỗi có đến từ crawler hay không.
2. Kiểm tra thời gian, tỷ lệ lỗi và nhóm URL chịu ảnh hưởng.
3. Điều tra ứng dụng, database, CDN, WAF và giới hạn tài nguyên.
4. Khắc phục lỗi và kiểm tra lại URL quan trọng.
5. Theo dõi log crawler và báo cáo crawl/index sau khi máy chủ ổn định.

**Quyết định:** xử lý độ ổn định máy chủ trước; sau đó đánh giá lại việc khám phá và crawl.

## 8. Những sai lầm thường gặp

- **Gộp hai trạng thái thành một lỗi “Google không index”:** dẫn đến chọn sai hướng xử lý.
- **Cho rằng URL đã phát hiện là đã crawl:** sitemap hoặc liên kết chỉ giúp Google biết URL.
- **Đổ lỗi nội dung cho URL chưa crawl:** chưa có bằng chứng Google đã xem nội dung hiện tại.
- **Cho rằng URL đã crawl chắc chắn đã được render đầy đủ:** cần kiểm tra HTML và nội dung thực tế Google nhận được.
- **Gửi yêu cầu index liên tục:** không giải quyết nguyên nhân và không bảo đảm được index.
- **Thêm tất cả URL vào sitemap:** làm tăng URL biến thể và tín hiệu nhiễu.
- **Dùng noindex cho URL bị chặn robots:** crawler không thể đọc chỉ thị noindex khi bị chặn.
- **Canonical mọi URL về trang chủ:** không phản ánh quan hệ nội dung và có thể khiến Google bỏ qua canonical.
- **Tạo liên kết hàng loạt:** tăng số đường dẫn nhưng không cải thiện giá trị trang hoặc cấu trúc.
- **Viết dài hơn để ép index:** độ dài không thay thế tính hữu ích, chính xác và khác biệt.
- **Cho rằng crawled-not-indexed luôn là hình phạt:** trạng thái không tự chứng minh có hành động thủ công hoặc vi phạm chính sách.
- **Bỏ qua độ trễ báo cáo:** trạng thái Search Console không nhất thiết thay đổi ngay sau khi sửa.
- **Không phân loại URL nên index hay không:** lãng phí công sức tối ưu các trang vốn không nên xuất hiện trong tìm kiếm.

## 9. Checklist nghiệm thu và theo dõi

### Trước khi chẩn đoán

- [ ] Xác định đúng URL và trạng thái trong Page Indexing report.
- [ ] Xác định URL có phải phiên bản chuẩn và có giá trị tìm kiếm không.
- [ ] Phân biệt URL đã được phát hiện, đã crawl và đã index.
- [ ] Ghi thời điểm báo cáo và các thay đổi gần đây.

### Với URL đã phát hiện nhưng chưa crawl

- [ ] Kiểm tra nguồn phát hiện: sitemap, liên kết nội bộ hoặc nguồn khác.
- [ ] Kiểm tra URL có liên kết crawlable từ trang liên quan.
- [ ] Xác nhận sitemap hợp lệ và chỉ chứa URL chuẩn cần index.
- [ ] Kiểm tra robots.txt, DNS, TLS, HTTP, WAF và rate limit.
- [ ] Kiểm tra log crawler đã xác minh và phản hồi máy chủ.
- [ ] Đánh giá số lượng URL biến thể, tham số và crawl demand.
- [ ] Không kết luận nội dung kém nếu Google chưa crawl URL.

### Với URL đã crawl nhưng chưa index

- [ ] Dùng URL Inspection và Live Test đúng mục đích.
- [ ] Kiểm tra mã HTTP, meta robots, X-Robots-Tag và canonical.
- [ ] Kiểm tra rendered HTML và nội dung chính.
- [ ] So sánh URL trùng lặp/gần trùng và canonical Google chọn.
- [ ] Kiểm tra soft 404, nội dung rỗng hoặc dữ liệu tải lỗi.
- [ ] Đánh giá tính hữu ích, độc đáo và phù hợp với ý định tìm kiếm.
- [ ] Chọn giữ, cải thiện, hợp nhất, canonical, noindex, xóa hoặc bảo vệ URL.

### Sau khi khắc phục

- [ ] Kiểm tra lại URL trực tiếp và các chỉ thị kỹ thuật.
- [ ] Cập nhật liên kết nội bộ và sitemap cho URL chuẩn.
- [ ] Chỉ yêu cầu lập chỉ mục khi trang quan trọng đã sẵn sàng.
- [ ] Theo dõi log crawl, trạng thái index và hiệu suất theo nhóm URL.
- [ ] Ghi lại nguyên nhân, hành động, người phụ trách và thời điểm đánh giá lại.
- [ ] Không coi việc URL được index là bằng chứng trang đã đạt thứ hạng hoặc chuyển đổi mục tiêu.

## Kết luận

“Đã phát hiện – hiện chưa được lập chỉ mục” cho biết Google biết URL nhưng chưa crawl tại thời điểm báo cáo; trọng tâm chẩn đoán là khám phá URL, liên kết nội bộ, sitemap, quy mô URL, crawl capacity/demand và khả năng phục vụ của máy chủ. “Đã thu thập dữ liệu – hiện chưa được lập chỉ mục” cho biết Google đã truy cập nhưng chưa chọn URL vào chỉ mục; cần kiểm tra phản hồi, nội dung đã render, canonical, trùng lặp, soft 404 và giá trị riêng của trang. Xác định URL có thực sự nên được index, dùng đúng công cụ cho đúng nguyên nhân và theo dõi dữ liệu sau sửa sẽ giúp xử lý hiệu quả hơn việc gửi yêu cầu index lặp lại hoặc thay đổi nội dung theo phỏng đoán.
