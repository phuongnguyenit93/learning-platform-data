# Phân biệt URL được phát hiện, được crawl và được lập chỉ mục

Một URL có thể tồn tại trên website nhưng chưa xuất hiện trong kết quả tìm kiếm. Điều đó không nhất thiết có nghĩa trang bị lỗi. Công cụ tìm kiếm cần biết URL tồn tại, truy cập được trang, xử lý nội dung và quyết định có lưu trang vào chỉ mục hay không. Đây là những giai đoạn khác nhau, mỗi giai đoạn có tín hiệu và vấn đề riêng.

Ba khái niệm cần phân biệt là:

- **Được phát hiện (discovered):** công cụ tìm kiếm đã biết URL tồn tại thông qua liên kết, sitemap hoặc nguồn khác.
- **Được crawl (crawled):** crawler đã truy cập URL và lấy nội dung hoặc phản hồi từ máy chủ.
- **Được lập chỉ mục (indexed):** công cụ tìm kiếm đã xử lý trang và chọn lưu URL đại diện vào chỉ mục của mình.

Một URL được phát hiện chưa chắc đã được crawl. Một URL được crawl chưa chắc được lập chỉ mục. Một URL đã được lập chỉ mục cũng chưa chắc xuất hiện cho mọi truy vấn hoặc có thứ hạng cao.

Bài học này thuộc chương **Lập chỉ mục** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung giải thích ba giai đoạn, cách đọc trạng thái trong Google Search Console, vai trò của sitemap, liên kết nội bộ, robots.txt, noindex và canonical, cách dùng URL Inspection, cùng quy trình chẩn đoán khi URL chưa được lập chỉ mục.

## 1. Ba giai đoạn trong quá trình xử lý URL

Công cụ tìm kiếm vận hành trên quy mô rất lớn. Không có một danh sách trung tâm chứa sẵn mọi trang trên Internet; crawler phải tìm URL, truy cập và xử lý chúng. Không phải mọi URL được biết đến đều được crawl, và không phải mọi trang được crawl đều được đưa vào chỉ mục.

### Giai đoạn 1: URL được phát hiện

URL được phát hiện khi công cụ tìm kiếm biết địa chỉ đó có thể tồn tại. Nguồn phát hiện thường gồm:

- Liên kết nội bộ từ trang đã biết.
- Liên kết từ website khác.
- URL được khai báo trong XML sitemap.
- URL xuất hiện trong chuyển hướng từ một địa chỉ khác.
- Những nguồn khám phá khác của hệ thống tìm kiếm.

Ở giai đoạn này, crawler có thể chưa truy cập URL. Công cụ tìm kiếm mới chỉ biết địa chỉ cần xem xét.

### Giai đoạn 2: URL được crawl

Crawler cố truy cập URL, nhận phản hồi HTTP và có thể tải tài nguyên cần thiết để hiểu nội dung. Với trang phụ thuộc JavaScript, quá trình xử lý còn có thể bao gồm render để đọc nội dung sau khi thực thi mã. Nếu bị chặn trước khi lấy được nội dung, đây là một lần truy cập không thành công chứ không phải một lần crawl nội dung hoàn chỉnh.

Trong quá trình cố truy cập, crawler có thể gặp các kết quả:

- Trang trả về HTTP 200 và nội dung có thể đọc.
- Trang chuyển hướng.
- Trang không tồn tại.
- Máy chủ trả lỗi.
- Crawler không thể lấy nội dung do robots.txt, yêu cầu xác thực, WAF hoặc cấu hình mạng.
- Trang tải được nhưng nội dung không đầy đủ hoặc không thể render đúng.

Được crawl chỉ có nghĩa crawler đã truy cập hoặc xử lý URL trong một lần nhất định. Nó không có nghĩa trang đã được chọn vào chỉ mục.

### Giai đoạn 3: URL được lập chỉ mục

Sau khi crawl, công cụ tìm kiếm phân tích nội dung, metadata, ngôn ngữ, các tín hiệu canonical, quan hệ trùng lặp và nhiều yếu tố khác. Hệ thống có thể chọn URL làm trang đại diện cho một nhóm nội dung tương tự và lưu thông tin của trang vào chỉ mục.

Không phải trang nào cũng được lập chỉ mục. Một trang có thể được crawl nhưng không được chọn vì trùng lặp, nội dung không đủ giá trị riêng, chất lượng thấp, chỉ thị noindex hoặc các vấn đề khác.

Được lập chỉ mục là điều kiện cần để URL có thể được phân phối trong kết quả tìm kiếm thông thường, nhưng không bảo đảm trang sẽ xuất hiện cho một truy vấn cụ thể.

### Sơ đồ tổng quát

~~~mermaid
flowchart TD
    A["URL tồn tại trên website"] --> B["Được phát hiện"]
    B --> C{"Crawler có truy cập được?"}
    C -->|Chưa| D["Chưa được crawl"]
    D --> B
    C -->|Có| E["Được crawl"]
    E --> F["Phân tích nội dung, canonical và chỉ thị"]
    F --> G{"Có được chọn vào chỉ mục?"}
    G -->|Chưa| H["Đã crawl nhưng chưa lập chỉ mục"]
    G -->|Có| I["Được lập chỉ mục"]
    I --> J{"Có phù hợp truy vấn?"}
    J -->|Có| K["Có thể xuất hiện trong kết quả"]
    J -->|Không| L["Đã index nhưng không hiển thị cho truy vấn đó"]
~~~

Sơ đồ mô tả các khái niệm chính để chẩn đoán. Trong thực tế, trạng thái có thể thay đổi theo thời gian; URL có thể được crawl lại, canonical có thể thay đổi và một trang từng được lập chỉ mục có thể bị loại khỏi chỉ mục sau lần xử lý sau.

## 2. Được phát hiện không có nghĩa là đã được crawl

Khi công cụ tìm kiếm phát hiện URL, URL có thể nằm trong danh sách cần xem xét. Crawler sẽ quyết định khi nào truy cập dựa trên nhiều yếu tố như khả năng truy cập, tín hiệu khám phá, mức độ quan trọng, lịch sử phản hồi và tài nguyên crawl.

### Ví dụ

Một website thương mại điện tử vừa tạo trang sản phẩm mới:

- URL đã được thêm vào sitemap.
- Trang danh mục có liên kết đến sản phẩm.
- Search Console ghi nhận URL đã được phát hiện.
- Chưa có lần crawl thành công nào.

Trong trường hợp này, URL đã được biết đến nhưng crawler chưa truy cập. Việc tiếp tục sửa title hoặc thêm nội dung khi chưa hiểu nguyên nhân crawl chưa diễn ra có thể không giải quyết đúng vấn đề.

### Các nguyên nhân URL đã phát hiện nhưng chưa được crawl

- Trang mới hoặc website mới, crawler chưa đến lượt truy cập.
- URL ít liên kết nội bộ và khó tìm thấy trong cấu trúc website.
- Có quá nhiều URL biến thể do bộ lọc, tham số hoặc phân trang.
- Máy chủ thường xuyên phản hồi chậm hoặc lỗi, khiến crawler giảm tốc độ.
- Crawler bị chặn bởi robots.txt, WAF, firewall hoặc cấu hình mạng.
- URL nằm trong khu vực yêu cầu đăng nhập.
- Sitemap khai báo URL không chuẩn, chuyển hướng hoặc không còn tồn tại.
- Cấu trúc liên kết nội bộ không cung cấp đường dẫn HTML có thể crawl.

Không nên kết luận rằng mọi URL chưa crawl đều do crawl budget. Với website nhỏ và vừa, vấn đề thường cần kiểm tra trước là khả năng khám phá, cấu trúc URL, phản hồi máy chủ và quy tắc truy cập.

### Cách cải thiện khả năng khám phá

- Thêm liên kết nội bộ từ trang danh mục, trang chủ đề hoặc bài liên quan.
- Dùng anchor text mô tả đúng trang đích.
- Đưa URL chuẩn, có giá trị vào XML sitemap.
- Giữ sitemap sạch, tránh URL lỗi, chuyển hướng hoặc URL bị noindex.
- Kiểm tra trang nguồn có thể crawl và liên kết thực sự có trong HTML/DOM.
- Xử lý lỗi máy chủ, WAF hoặc CDN có thể chặn crawler.
- Hạn chế sinh vô hạn URL tham số không có giá trị riêng.

Sitemap giúp công cụ tìm kiếm biết URL và hiểu một số thông tin bổ sung, nhưng không bảo đảm URL sẽ được crawl ngay hoặc được lập chỉ mục.

## 3. Đọc trạng thái “Discovered – currently not indexed”

Trong Google Search Console, trạng thái **Discovered – currently not indexed** có nghĩa Google đã biết URL nhưng chưa crawl URL tại thời điểm báo cáo. URL có thể đang chờ được crawl hoặc hệ thống chưa ưu tiên truy cập URL đó.

Trạng thái này không tự động có nghĩa website mắc lỗi. Cần xem mức độ quan trọng và vai trò của URL.

### Những câu hỏi cần kiểm tra

- URL có thực sự cần xuất hiện trong tìm kiếm không?
- URL có nằm trong sitemap phù hợp không?
- Có liên kết nội bộ từ trang liên quan không?
- URL có trả lời nhu cầu riêng hay chỉ là biến thể bộ lọc?
- Website có nhiều URL tương tự hoặc trùng lặp không?
- Máy chủ có phản hồi ổn định không?
- WAF hoặc CDN có ghi nhận request bị chặn không?
- URL có redirect hoặc canonical không nhất quán không?

### Hướng xử lý theo trường hợp

| Trường hợp | Hướng xử lý |
|---|---|
| Trang mới, có giá trị và cấu trúc tốt | Đảm bảo liên kết nội bộ, sitemap và chờ crawler xử lý |
| Trang quan trọng nhưng ít liên kết | Bổ sung liên kết từ trang danh mục hoặc nội dung liên quan |
| URL lọc hoặc tham số trùng lặp | Xem lại chiến lược URL, canonical và khả năng index |
| Máy chủ lỗi hoặc phản hồi chậm | Kiểm tra log, hosting, CDN, WAF và mã phản hồi |
| URL không cần index | Không cần cố ép URL được crawl hoặc lập chỉ mục; quản lý theo mục đích trang |
| Sitemap chứa URL cũ hoặc redirect | Cập nhật sitemap và dùng URL chuẩn cuối cùng |

### Không gửi yêu cầu lập chỉ mục lặp lại một cách máy móc

URL Inspection có thể cho phép yêu cầu lập chỉ mục đối với một URL. Tuy nhiên, yêu cầu này không bảo đảm Google sẽ crawl ngay hoặc đưa trang vào chỉ mục. Hãy sửa nguyên nhân trước, sau đó mới yêu cầu kiểm tra lại nếu trang quan trọng và đã sẵn sàng.

## 4. Được crawl không có nghĩa là được lập chỉ mục

Khi crawler đã truy cập URL, hệ thống vẫn cần đánh giá nội dung và quyết định có lưu URL vào chỉ mục hay không.

Một trang trả về HTTP 200 có thể được crawl thành công nhưng vẫn chưa được lập chỉ mục. HTTP 200 chỉ cho biết request được xử lý thành công ở tầng HTTP; nó không chứng minh nội dung hữu ích, độc nhất hoặc đủ điều kiện được index.

### Các nguyên nhân thường gặp

- Nội dung trùng hoặc rất giống với URL khác.
- Google chọn một URL canonical khác.
- Nội dung mỏng, ít thông tin riêng hoặc không đáp ứng nhu cầu tìm kiếm.
- Trang giống trang lỗi dù trả HTTP 200, dẫn đến soft 404.
- Nội dung chính không hiển thị đúng sau render JavaScript.
- Trang có nội dung gần như rỗng hoặc phụ thuộc dữ liệu không tải được.
- Nội dung bị hạn chế truy cập hoặc không phù hợp để lưu vào chỉ mục.
- Trang đã thay đổi nhưng dữ liệu trong chỉ mục chưa được cập nhật qua lần crawl tiếp theo.

Noindex thường được thể hiện bằng một lý do loại trừ riêng trong báo cáo, còn URL trùng lặp có thể được xếp vào nhóm trạng thái canonical tương ứng. Vì vậy, không nên mặc định các trường hợp này đều mang nhãn “Crawled – currently not indexed”; hãy đọc đúng lý do Search Console hiển thị cho URL.

### Đọc trạng thái “Crawled – currently not indexed”

Trạng thái **Crawled – currently not indexed** có nghĩa Google đã crawl URL nhưng hiện chưa lập chỉ mục URL đó. Đây không nhất thiết là lỗi kỹ thuật. Cần xem nội dung, canonical, chỉ thị index và chất lượng trang.

### Các bước kiểm tra

1. Mở URL Inspection cho URL cụ thể.
2. Xem ngày crawl gần nhất.
3. Kiểm tra trang có được phép crawl không.
4. Kiểm tra chỉ thị index có cho phép lập chỉ mục không.
5. Xem Google chọn canonical nào.
6. Mở nội dung đã crawl nếu công cụ cung cấp.
7. So sánh nội dung với các URL tương tự.
8. Kiểm tra trang có đáp ứng đầy đủ nhu cầu riêng không.
9. Kiểm tra trạng thái HTTP, render và tài nguyên quan trọng.
10. Chọn hành động: giữ nguyên, cải thiện, hợp nhất hoặc loại URL khỏi mục tiêu index.

### Không nên làm gì?

- Không chỉ đổi ngày cập nhật để cố khiến trang được index.
- Không thêm từ khóa lặp lại mà không cải thiện giá trị nội dung.
- Không tạo thêm nhiều URL gần giống nhau.
- Không yêu cầu lập chỉ mục liên tục khi nguyên nhân chưa được xử lý.
- Không dùng canonical để che một cấu trúc nội dung trùng lặp chưa được giải quyết.

## 5. Được lập chỉ mục không bảo đảm xuất hiện trong kết quả tìm kiếm

Một URL đã nằm trong chỉ mục vẫn có thể không xuất hiện khi người dùng tìm một truy vấn cụ thể.

Cần phân biệt:

- **Indexed:** URL hoặc phiên bản canonical đã được lưu trong chỉ mục.
- **Eligible to appear:** trang có thể được xem xét cho kết quả tìm kiếm.
- **Shown for a query:** trang thực sự được chọn hiển thị cho truy vấn, thị trường, thiết bị và thời điểm cụ thể.
- **Ranked well:** trang xuất hiện ở vị trí có khả năng nhận được lượt nhấp.

Lập chỉ mục không đồng nghĩa với xếp hạng. Công cụ tìm kiếm chọn kết quả theo mức độ liên quan, chất lượng, bối cảnh truy vấn và nhiều tín hiệu khác.

### Khi URL đã index nhưng không thấy trên Google

- Truy vấn kiểm tra quá rộng hoặc không phù hợp với chủ đề trang.
- Trang được index nhưng chưa có đủ tín hiệu để cạnh tranh.
- Google chọn URL khác trong nhóm nội dung tương tự.
- Trang chỉ phù hợp với một số truy vấn hoặc thị trường.
- Kết quả tìm kiếm thay đổi theo vị trí, ngôn ngữ, thiết bị và thời điểm.
- Có vấn đề về chính sách, bảo mật hoặc hành động thủ công cần kiểm tra riêng.

Hãy dùng Search Console để xem truy vấn, lượt hiển thị, lượt nhấp và URL canonical. Không chỉ dựa vào việc tìm một từ khóa bằng tay trong cửa sổ trình duyệt.

## 6. Bảng phân biệt ba trạng thái

| Trạng thái | Công cụ tìm kiếm đã biết URL? | Đã truy cập URL? | Đã lưu vào chỉ mục? | Trọng tâm chẩn đoán |
|---|---|---|---|---|
| Discovered | Có | Chưa nhất thiết | Chưa | Khả năng khám phá, ưu tiên crawl, phản hồi máy chủ |
| Crawled | Có | Có | Chưa hoặc chưa được chọn | Nội dung, canonical, noindex, chất lượng, render |
| Indexed | Có | Có trong quy trình xử lý | Có, thường theo URL canonical được chọn | Khả năng hiển thị, truy vấn, thứ hạng và trải nghiệm |

Cần nhớ rằng trạng thái là ảnh chụp tại thời điểm báo cáo. Một URL có thể được crawl lại và thay đổi trạng thái. Ngoài ra, Search Console không liệt kê mọi URL mà Google chưa từng biết đến trong báo cáo lập chỉ mục.

## 7. Dùng Page Indexing report để xem tình trạng toàn website

Page Indexing report trong Google Search Console tổng hợp các URL Google ghi nhận cho website và phân nhóm theo trạng thái lập chỉ mục. Báo cáo giúp nhận diện xu hướng, vấn đề trên diện rộng và nhóm URL cần kiểm tra; một số trạng thái cho biết URL đã được phát hiện nhưng chưa được crawl.

### Báo cáo thường thể hiện gì?

- Số URL được lập chỉ mục.
- Số URL chưa được lập chỉ mục.
- Lý do URL bị loại khỏi chỉ mục hoặc chưa được index.
- Ví dụ URL trong từng nhóm trạng thái.
- Xu hướng thay đổi theo thời gian.

Báo cáo không phải danh sách đầy đủ mọi URL tồn tại trên website. Nếu Google chưa biết URL, URL có thể không xuất hiện trong tổng số của báo cáo. Vì vậy, hãy đối chiếu thêm inventory URL, sitemap và dữ liệu crawl nội bộ.

### Cách sử dụng

1. Mở đúng property trong Search Console.
2. Vào báo cáo Page Indexing.
3. Xem xu hướng tổng số URL indexed và not indexed.
4. Chọn nhóm trạng thái để xem lý do.
5. Mở ví dụ URL và kiểm tra URL Inspection.
6. So sánh với sitemap và inventory nội bộ.
7. Ưu tiên lỗi ảnh hưởng đến trang quan trọng.
8. Sau khi sửa, theo dõi dữ liệu cập nhật và xác minh lại.

Không nên cố làm cho mọi URL trên website đều được index. Mục tiêu là các URL canonical quan trọng, có giá trị và được chủ đích cho phép index.

### Đọc số lượng trong bối cảnh

Một website thương mại điện tử có thể có hàng chục nghìn URL bộ lọc, sắp xếp và biến thể tham số. Việc nhiều URL không được index có thể là kết quả mong muốn nếu các URL đó không có giá trị tìm kiếm độc lập.

Ngược lại, nếu trang sản phẩm chủ lực hoặc bài hướng dẫn quan trọng bị loại khỏi chỉ mục, cần điều tra ngay cả khi tổng số URL indexed của website vẫn tăng.

## 8. Dùng URL Inspection để chẩn đoán một URL

URL Inspection cung cấp thông tin Google đang có về một URL và cho phép chạy live test để kiểm tra phiên bản hiện tại của trang.

Cần phân biệt hai chế độ dữ liệu:

### Dữ liệu trong Google index

Phản ánh thông tin Google đã ghi nhận trong lần crawl và xử lý trước đó. Các mục cần xem:

- URL có nằm trong Google hay không.
- Trạng thái lập chỉ mục.
- Lần crawl gần nhất.
- URL canonical do website khai báo.
- URL canonical Google chọn.
- Trang có được phép crawl không.
- Chỉ thị index có cho phép không.
- Kết quả fetch gần nhất.

Nếu trang vừa được sửa sau ngày crawl gần nhất, dữ liệu index có thể chưa phản ánh thay đổi mới.

### Live test

Live test kiểm tra phiên bản hiện tại mà Google có thể truy cập trong thời điểm kiểm tra. Nó hữu ích để phát hiện:

- robots.txt đang chặn crawl.
- Trang trả lỗi hoặc không tải được.
- Chỉ thị noindex đang hiện diện.
- Nội dung hoặc tài nguyên quan trọng không được truy cập.
- Trang render khác với kỳ vọng.

Live test không kiểm tra đầy đủ mọi điều kiện lập chỉ mục. Ví dụ, bài kiểm tra trực tiếp không xác định chắc chắn lựa chọn canonical cuối cùng, việc gỡ URL qua công cụ Removals, hành động thủ công hoặc mọi vấn đề về chất lượng và bảo mật. Kết quả tốt chỉ cho biết URL có thể được truy cập và phân tích trong phạm vi bài kiểm tra; nó không bảo đảm trang sẽ được index. Live test cũng không thay thế dữ liệu Google index hiện có.

### Quy trình kiểm tra URL

1. Dán URL đầy đủ vào URL Inspection.
2. Đọc trạng thái trong dữ liệu Google index.
3. Kiểm tra last crawl và canonical được chọn.
4. Xem Crawl allowed? và Indexing allowed?.
5. Xem Page fetch và nội dung đã crawl.
6. Chạy Test Live URL sau khi cần kiểm tra phiên bản hiện tại.
7. So sánh dữ liệu index với live test.
8. Sửa nguyên nhân cụ thể.
9. Yêu cầu lập chỉ mục lại nếu URL quan trọng và đã sẵn sàng.
10. Theo dõi kết quả trong những ngày tiếp theo.

Không nên xem nút Request indexing như một lệnh buộc Google phải đưa trang vào chỉ mục.

## 9. Vai trò của sitemap trong việc phát hiện URL

XML sitemap là một nguồn giúp công cụ tìm kiếm biết những URL mà website muốn khai báo. Sitemap hữu ích với website lớn, trang mới, nội dung cập nhật và những khu vực khó được khám phá qua liên kết.

### Sitemap hỗ trợ điều gì?

- Cung cấp danh sách URL mà website muốn công cụ tìm kiếm biết đến.
- Giúp crawler phát hiện URL mới.
- Có thể cung cấp thông tin lastmod khi được quản lý chính xác.
- Hỗ trợ khai báo sitemap index và sitemap theo loại nội dung.
- Giúp kiểm tra khoảng cách giữa inventory URL và trạng thái tìm kiếm.

### Sitemap không bảo đảm điều gì?

- Không bảo đảm URL sẽ được crawl.
- Không bảo đảm URL sẽ được lập chỉ mục.
- Không thay thế liên kết nội bộ.
- Không biến URL trùng lặp thành trang canonical.
- Không làm URL bị noindex trở thành indexable.
- Không bảo đảm thứ hạng hoặc lượt truy cập.

### Quy tắc sitemap tốt

- Chỉ đưa URL canonical, trả về trạng thái hợp lệ và muốn được index.
- Tránh URL redirect, 404, 5xx hoặc bị noindex.
- Dùng URL đầy đủ, đúng giao thức và hostname chuẩn.
- Cập nhật lastmod theo thay đổi thực chất.
- Tách sitemap theo nhóm nếu website lớn.
- Kiểm tra sitemap sau khi thay đổi cấu trúc URL.
- Gửi sitemap trong Search Console và theo dõi lỗi đọc.

Sitemap có thể phát hiện URL mà crawler chưa thấy qua liên kết, nhưng trang vẫn cần được kiểm tra khả năng truy cập, nội dung và tín hiệu canonical.

## 10. Vai trò của liên kết nội bộ trong khám phá và crawl

Liên kết nội bộ tạo đường đi để người dùng và crawler khám phá các URL khác trên website. Đây là nguồn phát hiện quan trọng, đặc biệt với trang mới hoặc trang sâu.

### Một liên kết nội bộ hữu ích cần

- Dẫn đến URL thật, có thể truy cập.
- Dùng phần tử liên kết HTML với thuộc tính href phù hợp.
- Có anchor text mô tả trang đích.
- Đặt trong ngữ cảnh liên quan.
- Không dẫn qua chuỗi redirect không cần thiết.
- Không bị ẩn sau tương tác mà crawler khó xử lý.
- Kết nối trang đích với cụm chủ đề và cấp danh mục phù hợp.

### Phát hiện URL mồ côi

URL mồ côi là URL không có liên kết nội bộ trỏ đến trong phạm vi crawl được kiểm tra. Nó vẫn có thể được phát hiện qua sitemap hoặc nguồn ngoài, nhưng khả năng khám phá và điều hướng nội bộ thường yếu.

Để xử lý:

1. Xác định trang có cần tồn tại và index không.
2. Tìm trang nguồn có chủ đề liên quan.
3. Thêm liên kết trong ngữ cảnh hữu ích.
4. Kiểm tra breadcrumb hoặc danh mục cha nếu phù hợp.
5. Crawl lại để xác nhận đường dẫn.
6. Theo dõi trạng thái URL trong Search Console.

Không cần đưa mọi trang mồ côi vào menu chính. Một liên kết từ trang trụ cột hoặc bài liên quan có thể đủ nếu nó phục vụ nhu cầu người dùng.

## 11. Phân biệt robots.txt, noindex và canonical

Ba cơ chế này thường bị nhầm lẫn nhưng giải quyết những vấn đề khác nhau.

### robots.txt: kiểm soát crawl

Robots.txt hướng dẫn crawler tuân thủ về URL hoặc đường dẫn được phép crawl. Nó không phải cơ chế bảo mật và không phải chỉ thị loại URL khỏi chỉ mục.

Nếu URL bị chặn crawl nhưng được biết đến từ nguồn khác, công cụ tìm kiếm vẫn có thể lưu URL mà không có nội dung đầy đủ. Khi đó, crawler không thể đọc meta robots noindex trên trang.

### noindex: yêu cầu không lập chỉ mục

Noindex là chỉ thị yêu cầu công cụ tìm kiếm không đưa nội dung vào kết quả tìm kiếm của mình. Có thể khai báo bằng meta robots trong HTML hoặc X-Robots-Tag trong HTTP header.

Ví dụ meta robots:

~~~html
<meta name="robots" content="noindex">
~~~

Để crawler đọc được noindex, URL phải có thể được crawl. Nếu robots.txt chặn URL, crawler có thể không nhìn thấy chỉ thị noindex.

Noindex phù hợp khi trang có thể truy cập cho người dùng nhưng không nên xuất hiện trong tìm kiếm, chẳng hạn một số trang kết quả nội bộ hoặc trang tiện ích. Với dữ liệu riêng tư, cần authentication và phân quyền thay vì dựa vào noindex.

### canonical: chỉ định phiên bản đại diện

Canonical cho biết URL nào là phiên bản ưu tiên trong nhóm trang trùng lặp hoặc rất tương tự. Đây là tín hiệu cho công cụ tìm kiếm, không phải lệnh tuyệt đối.

Ví dụ:

~~~html
<link rel="canonical" href="https://www.example.com/san-pham/abc/">
~~~

Google có thể chọn canonical khác nếu các tín hiệu không nhất quán hoặc nội dung cho thấy một URL khác phù hợp hơn.

### Bảng so sánh

| Cơ chế | Mục đích | Crawler có cần truy cập trang không? | Kết quả kỳ vọng |
|---|---|---|---|
| robots.txt | Hướng dẫn không crawl URL | Không, nếu bị disallow | Giảm hoặc ngăn crawl theo quy tắc |
| noindex | Yêu cầu không index nội dung | Có, để đọc chỉ thị | URL không được đưa vào chỉ mục sau khi xử lý |
| canonical | Chỉ định URL đại diện | Thường cần crawl để hiểu tín hiệu | Công cụ tìm kiếm có thể chọn URL canonical |

Không kết hợp robots.txt và noindex theo cách khiến crawler không thể đọc chỉ thị. Cũng không dùng canonical để thay thế noindex nếu mục tiêu thực sự là loại URL khỏi kết quả tìm kiếm.

## 12. Canonical và nhóm URL trùng lặp

Website thường có nhiều URL hiển thị cùng một nội dung hoặc các biến thể rất gần nhau:

- URL có tham số theo dõi.
- URL lọc và sắp xếp sản phẩm.
- Biến thể có hoặc không có dấu gạch cuối.
- URL có chữ hoa/chữ thường khác nhau.
- Phiên bản HTTP và HTTPS.
- Hostname www và non-www.
- Trang sản phẩm có biến thể màu hoặc kích thước.
- Nội dung được truy cập qua nhiều đường dẫn.

Nếu các URL này không được quản lý, crawler có thể phải xử lý nhiều phiên bản tương tự và Google có thể chọn canonical khác với mong muốn.

### Đồng bộ tín hiệu canonical

- Dùng URL canonical nhất quán trong HTML.
- Liên kết nội bộ trỏ đến URL canonical.
- Sitemap chỉ chứa URL canonical mong muốn.
- Redirect phiên bản không chuẩn khi phù hợp.
- Tránh canonical trỏ đến URL lỗi hoặc không liên quan.
- Kiểm tra canonical được render trong HTML cuối.
- Không tạo vòng canonical hoặc chuỗi canonical khó hiểu.

### Khi Google chọn canonical khác

Kiểm tra:

1. Nội dung hai URL có thực sự khác nhau không?
2. Canonical khai báo có truy cập được không?
3. Liên kết nội bộ đang trỏ đến URL nào?
4. Sitemap đang khai báo phiên bản nào?
5. Có redirect hoặc phiên bản HTTP/HTTPS khác không?
6. Có khác biệt nội dung đáng kể giữa desktop và mobile không?
7. URL có tham số hoặc phân trang tạo tín hiệu không nhất quán không?

Không nên cố ép canonical bằng cách lặp thẻ canonical nhiều lần hoặc đặt canonical khác nhau trong HTML gốc và HTML render.

## 13. Các trạng thái chưa lập chỉ mục thường gặp trong Search Console

Page Indexing report có nhiều lý do loại URL khỏi chỉ mục. Không phải trạng thái nào cũng cần sửa. Hãy phân biệt trạng thái hợp lý với vấn đề ảnh hưởng đến URL quan trọng.

| Trạng thái | Ý nghĩa khái quát | Khi nào cần xử lý |
|---|---|---|
| Discovered – currently not indexed | Google biết URL nhưng chưa crawl | Khi URL quan trọng bị chờ lâu hoặc khó khám phá |
| Crawled – currently not indexed | Google đã crawl nhưng chưa index | Khi trang có giá trị và cần kiểm tra nội dung/canonical |
| Alternate page with proper canonical tag | URL là phiên bản thay thế và canonical được khai báo phù hợp | Thường không cần sửa nếu canonical đúng |
| Duplicate without user-selected canonical | Nội dung trùng nhưng website chưa chỉ định canonical rõ | Khi cần xác định URL đại diện |
| Duplicate, Google chose different canonical than user | Google chọn canonical khác với khai báo | Khi lựa chọn đó không đúng mục tiêu |
| Excluded by ‘noindex’ tag | Trang có chỉ thị noindex | Chỉ sửa nếu URL cần index |
| Blocked by robots.txt | URL bị chặn crawl | Khi crawler cần truy cập để đọc nội dung hoặc chỉ thị |
| Page with redirect | URL chuyển hướng sang URL khác | Thường là trạng thái đúng nếu redirect chủ đích |
| Not found (404) | URL không tồn tại | Sửa nếu URL còn cần; nếu đã xóa thật, có thể là trạng thái hợp lý |
| Soft 404 | Trang trông giống không có nội dung dù phản hồi có thể là 200 | Bổ sung nội dung thực hoặc trả mã phù hợp |
| Server error (5xx) | Máy chủ không thể xử lý request | Điều tra máy chủ, CDN, ứng dụng |
| Blocked due to unauthorized request (401) | Cần xác thực | Nếu trang công khai cần index, kiểm tra cấu hình truy cập |
| Blocked due to access forbidden (403) | Truy cập bị từ chối | Kiểm tra WAF, quyền và quy tắc bảo vệ |
| Redirect error | Chuyển hướng có vấn đề | Kiểm tra vòng lặp, chuỗi redirect hoặc URL đích |

Tên và nhóm trạng thái có thể thay đổi theo báo cáo và giao diện Search Console. Hãy đọc mô tả hiện tại của từng trạng thái trước khi hành động.

### Không cố sửa mọi trạng thái “Not indexed”

Ví dụ:

- Trang đăng nhập có noindex: có thể đúng chủ đích.
- URL lọc trùng với danh mục canonical: có thể không cần index.
- Trang đã redirect: URL cũ không cần index.
- Trang chính sách phụ: có thể được giữ truy cập nhưng không cần ưu tiên tìm kiếm.
- Trang sản phẩm hết hàng vẫn còn giá trị lịch sử hoặc thay thế: cần quyết định theo chiến lược nội dung và URL.

Mục tiêu là các trang quan trọng, có giá trị và được chủ đích cho phép index, không phải đạt tỷ lệ index 100%.

## 14. Các yêu cầu kỹ thuật cơ bản để đủ điều kiện lập chỉ mục

Để Google có thể xem xét index một trang, tối thiểu cần:

- Googlebot không bị chặn truy cập ngoài ý muốn.
- Trang trả về HTTP 200 cho nội dung công khai hợp lệ.
- Trang có nội dung có thể lập chỉ mục.
- Không có chỉ thị noindex đang áp dụng.
- Trang không bị yêu cầu đăng nhập nếu cần xuất hiện công khai.
- Nội dung và tài nguyên cần thiết có thể được truy cập.

Đáp ứng yêu cầu kỹ thuật không bảo đảm trang sẽ được lập chỉ mục. Công cụ tìm kiếm vẫn có thể không chọn trang nếu nội dung không đủ giá trị hoặc URL là phiên bản trùng lặp.

### Kiểm tra HTTP status

| Mã phản hồi | Ý nghĩa | Tác động thường gặp |
|---|---|---|
| 200 | Request thành công | Có thể xử lý nội dung nếu trang thực sự có nội dung hợp lệ |
| 301/308 | Chuyển hướng vĩnh viễn | Tín hiệu chuyển URL sang đích |
| 302/307 | Chuyển hướng tạm thời | Cần kiểm tra mục đích và URL đích |
| 304 | Nội dung không thay đổi theo điều kiện cache | Hữu ích trong trao đổi cache; không phải lỗi |
| 404 | Không tìm thấy | URL không có nội dung tại địa chỉ đó |
| 410 | Nội dung đã bị gỡ | Tín hiệu URL đã bị loại bỏ |
| 401/403 | Không được truy cập | Crawler có thể không đọc được nội dung |
| 429 | Quá nhiều request | Có thể khiến crawler giảm tốc hoặc thử lại sau |
| 5xx | Lỗi máy chủ | Có thể làm giảm khả năng crawl và cập nhật index |

Không nên thay mọi mã lỗi bằng 200. Một trang không tồn tại trả về 200 với nội dung thông báo lỗi có thể bị xem là soft 404.

## 15. Kiểm tra render JavaScript và nội dung chính

Một trang có thể trả HTTP 200 nhưng nội dung quan trọng chỉ xuất hiện sau khi JavaScript chạy. Nếu render lỗi hoặc tài nguyên bị chặn, crawler có thể không nhìn thấy nội dung như người dùng.

### Những điểm cần kiểm tra

- Nội dung chính có trong HTML ban đầu hay chỉ được tạo sau render?
- JavaScript có lỗi runtime không?
- API lấy dữ liệu có phản hồi ổn định không?
- Tài nguyên CSS/JS cần thiết có bị robots.txt hoặc WAF chặn không?
- Nội dung có phụ thuộc thao tác click, cuộn hoặc đăng nhập không?
- Có khác biệt nội dung giữa người dùng và crawler không?
- Canonical và meta robots có thay đổi sau render không?

### Dùng URL Inspection

Trong live test, xem ảnh chụp trang đã render và HTML nếu Search Console cung cấp. So sánh với trang người dùng nhìn thấy. Nếu nội dung chính thiếu, kiểm tra lỗi JavaScript, API, quyền truy cập tài nguyên và cách tải dữ liệu.

Với nội dung quan trọng, server-side rendering hoặc HTML có nội dung sẵn có có thể giúp giảm phụ thuộc vào việc thực thi JavaScript, nhưng quyết định kiến trúc cần dựa trên yêu cầu sản phẩm và khả năng kỹ thuật.

## 16. Quy trình chẩn đoán một URL chưa được lập chỉ mục

Hãy xử lý theo thứ tự để tìm đúng giai đoạn đang gặp vấn đề.

### Bước 1: Xác nhận URL có cần index không

- Trang có giá trị riêng không?
- Có phục vụ nhu cầu tìm kiếm thật không?
- Có phải URL tham số, trang lọc hoặc biến thể trùng không?
- Có phải trang đăng nhập, giỏ hàng hoặc trang tiện ích không?
- Trang có nằm trong chiến lược nội dung không?

Nếu URL không cần index, ghi nhận lý do và kiểm tra chính sách phù hợp thay vì cố đưa URL vào chỉ mục.

### Bước 2: Xác nhận URL được phát hiện

- Tìm URL trong sitemap.
- Kiểm tra liên kết nội bộ.
- Xem URL Inspection có ghi nhận dữ liệu discovery không.
- Kiểm tra redirect hoặc liên kết ngoài nếu có.
- Đối chiếu inventory nội bộ với URL trong Search Console.

Nếu URL chưa được biết đến, bổ sung đường dẫn nội bộ hoặc sitemap hợp lệ.

### Bước 3: Kiểm tra crawl

- Robots.txt có chặn không?
- Máy chủ có trả 200 ổn định không?
- WAF/CDN có chặn crawler không?
- Có yêu cầu đăng nhập không?
- URL có redirect hoặc lỗi không?
- JavaScript có render được nội dung không?

Nếu trạng thái là Discovered – currently not indexed, tập trung vào khả năng khám phá và điều kiện crawl.

### Bước 4: Kiểm tra indexability

- Meta robots có noindex không?
- X-Robots-Tag có noindex không?
- Trang có canonical đúng không?
- Canonical Google chọn là URL nào?
- Có bản trùng lặp không?
- Nội dung có đủ khác biệt và hữu ích không?
- Trang có giống soft 404 không?

Nếu trạng thái là Crawled – currently not indexed, tập trung vào nội dung, canonical và lý do không được chọn index.

### Bước 5: Chọn hành động

- Bổ sung liên kết nội bộ.
- Sửa sitemap.
- Gỡ chặn robots hoặc WAF khi chặn nhầm.
- Sửa noindex nếu URL cần index.
- Chuẩn hóa canonical.
- Hợp nhất nội dung trùng.
- Cải thiện nội dung thiếu giá trị riêng.
- Sửa lỗi HTTP, render hoặc máy chủ.
- Giữ nguyên nếu trạng thái phù hợp chủ đích.

### Bước 6: Kiểm tra lại và theo dõi

- Chạy live test sau khi sửa.
- Kiểm tra lại dữ liệu index khi Google crawl lần tiếp theo.
- Yêu cầu lập chỉ mục nếu URL quan trọng và đủ điều kiện.
- Theo dõi Page Indexing report.
- Ghi lại thời điểm thay đổi và trạng thái trước/sau.

~~~mermaid
flowchart TD
    A["URL chưa xuất hiện trong tìm kiếm"] --> B{"URL có cần index?"}
    B -->|Không| C["Giữ chính sách phù hợp và ghi nhận"]
    B -->|Có| D["Kiểm tra URL Inspection"]
    D --> E{"Google đã biết URL?"}
    E -->|Chưa| F["Bổ sung liên kết nội bộ / sitemap"]
    E -->|Rồi| G{"Đã crawl chưa?"}
    G -->|Chưa| H["Kiểm tra discovery, robots, máy chủ, WAF"]
    G -->|Rồi| I{"Đã index chưa?"}
    I -->|Rồi| J["Kiểm tra truy vấn, canonical và hiển thị"]
    I -->|Chưa| K["Kiểm tra noindex, canonical, nội dung, duplicate"]
    F --> L["Kiểm tra lại"]
    H --> L
    K --> L
    J --> M["Theo dõi hiệu suất"]
    L --> M
~~~

## 17. Ví dụ 1: URL sản phẩm đã phát hiện nhưng chưa được crawl

Một cửa hàng vừa tạo trang sản phẩm mới. URL đã xuất hiện trong sitemap nhưng Search Console báo Discovered – currently not indexed.

### Dữ liệu kiểm tra

| Hạng mục | Kết quả giả định |
|---|---|
| URL | /san-pham/may-loc-khong-khi-abc/ |
| Sitemap | Có |
| Liên kết nội bộ | Chỉ có từ một trang danh mục phân trang sâu |
| robots.txt | Cho phép |
| HTTP status | 200 khi kiểm tra trực tiếp |
| Last crawl | Chưa có |
| Canonical | Tự tham chiếu |
| Nội dung | Có mô tả và thông số sản phẩm |

### Phân tích

URL đã được phát hiện qua sitemap nhưng đường dẫn nội bộ còn yếu. Cần kiểm tra trang danh mục có thể crawl hay không, liên kết có tồn tại trong HTML và sản phẩm có vai trò rõ trong danh mục.

### Hành động

1. Thêm liên kết từ danh mục phù hợp hoặc khu vực sản phẩm nổi bật.
2. Kiểm tra URL danh mục và trang sản phẩm đều trả 200.
3. Giữ URL chuẩn trong sitemap.
4. Kiểm tra WAF và log máy chủ.
5. Theo dõi lần crawl tiếp theo.

Không nên kết luận Google từ chối nội dung vì chưa có lần crawl nào để đánh giá nội dung.

## 18. Ví dụ 2: URL đã crawl nhưng chưa được index

Một website có hai URL mô tả cùng một tính năng phần mềm:

- /tinh-nang/quan-ly-nhieu-kho/
- /giai-phap/quan-ly-kho-da-chi-nhanh/

Hai trang có nội dung gần giống nhau và cùng nhắm đến nhu cầu quản lý kho nhiều địa điểm.

### Dữ liệu kiểm tra

| Hạng mục | URL tính năng | URL giải pháp |
|---|---|---|
| HTTP | 200 | 200 |
| Crawl | Đã crawl | Đã crawl |
| Nội dung | Gần giống | Gần giống |
| Canonical khai báo | Tự tham chiếu | Tự tham chiếu |
| Canonical Google chọn | URL giải pháp | URL giải pháp |
| Trạng thái | Duplicate, Google chose different canonical | Indexed |

### Phân tích

Google chọn URL giải pháp làm trang đại diện. Nếu hai trang không có mục tiêu riêng, việc cố làm cả hai cùng index có thể không cần thiết.

### Hành động

- Xác định mỗi trang có phục vụ một ý định riêng không.
- Nếu trang tính năng chỉ lặp nội dung, cân nhắc hợp nhất hoặc canonical về trang đại diện phù hợp.
- Nếu hai trang có vai trò khác nhau, làm rõ nội dung, ví dụ và thông tin riêng.
- Đồng bộ internal links và sitemap với URL canonical mong muốn.
- Kiểm tra lại lựa chọn canonical sau khi Google crawl.

Không nên chỉ thay canonical mà giữ nguyên nội dung trùng lặp và liên kết nội bộ mâu thuẫn.

## 19. Ví dụ 3: URL đã index nhưng không có lượt hiển thị

Một bài hướng dẫn đã được URL Inspection xác nhận nằm trong chỉ mục nhưng Search Console không ghi nhận lượt hiển thị đáng kể.

### Những khả năng cần xem

- Truy vấn mục tiêu có lượng tìm kiếm thấp.
- Title và nội dung chưa khớp cách người dùng diễn đạt nhu cầu.
- Trang có nội dung tương tự một trang mạnh hơn.
- Trang chưa có đủ độ liên quan hoặc tín hiệu để cạnh tranh.
- Truy vấn thực tế khác với giả định ban đầu.
- Trang được index nhưng không phù hợp với thị trường hoặc ngôn ngữ người tìm kiếm.

### Hướng xử lý

1. Kiểm tra URL canonical trong Search Console.
2. Xem truy vấn và lượt hiển thị theo thời gian.
3. Đối chiếu với ý định tìm kiếm và SERP.
4. Kiểm tra chất lượng, độ đầy đủ và tính khác biệt.
5. Xem internal links và vai trò trong cụm chủ đề.
6. Cải thiện nội dung nếu có khoảng trống thật.
7. Đo lường lại sau khi có đủ dữ liệu.

Không nên yêu cầu lập chỉ mục lại chỉ vì trang chưa có lượt hiển thị. Nếu URL đã index, vấn đề có thể nằm ở nhu cầu, mức liên quan hoặc khả năng cạnh tranh.

## 20. Thiết lập báo cáo theo dõi trạng thái URL

Website nên có inventory URL để so sánh trạng thái nội bộ với dữ liệu của công cụ tìm kiếm.

### Các trường nên quản lý

| Trường | Mục đích |
|---|---|
| URL | Địa chỉ trang |
| Page type | Sản phẩm, danh mục, bài viết, giải pháp, địa phương |
| Business importance | Mức quan trọng với mục tiêu kinh doanh |
| Search intent | Nhu cầu tìm kiếm chính |
| Desired index status | Có cần index hay không |
| Sitemap status | Có trong sitemap phù hợp không |
| Internal links | Số lượng và nguồn liên kết |
| Crawl depth | Độ sâu từ seed đã xác định |
| HTTP status | Phản hồi máy chủ |
| Robots allowed | Có cho phép crawl không |
| Indexing directive | Index, noindex hoặc chưa xác định |
| User canonical | Canonical do website khai báo |
| Google canonical | Canonical Google chọn |
| Last crawl | Ngày crawl gần nhất nếu có |
| Search Console status | Trạng thái trong báo cáo |
| Last checked | Ngày kiểm tra |
| Action owner | Người chịu trách nhiệm |
| Next action | Hành động tiếp theo |
| Review date | Ngày xem lại |

### Phân nhóm để báo cáo

- URL quan trọng đã index.
- URL quan trọng đã crawl nhưng chưa index.
- URL quan trọng đã phát hiện nhưng chưa crawl.
- URL quan trọng chưa được phát hiện.
- URL không cần index nhưng đang được index.
- URL trùng lặp hoặc canonical không đúng.
- URL có lỗi crawl hoặc phản hồi máy chủ.
- URL đã index nhưng không có hiệu suất tìm kiếm.

### Ưu tiên theo tác động

Không nên xử lý theo thứ tự số lượng URL lớn nhất. Hãy ưu tiên:

1. Trang chủ, danh mục và sản phẩm chủ lực bị loại khỏi chỉ mục ngoài ý muốn.
2. Trang chuyển đổi quan trọng có canonical hoặc noindex sai.
3. Nhóm URL có lỗi kỹ thuật trên diện rộng.
4. Trang mới quan trọng chưa được khám phá.
5. Nội dung có giá trị đã crawl nhưng chưa được index.
6. Các URL phụ, bộ lọc hoặc biến thể không cần index.

## 21. Những sai lầm thường gặp

- **Đồng nhất discovered với crawled:** Google biết URL không có nghĩa đã truy cập URL.
- **Đồng nhất crawled với indexed:** HTTP 200 không bảo đảm trang được chọn vào chỉ mục.
- **Đồng nhất indexed với ranking:** URL có trong chỉ mục không bảo đảm hiển thị cho truy vấn mong muốn.
- **Cố index mọi URL:** tạo áp lực crawl và làm loãng inventory bằng URL ít giá trị.
- **Chỉ dựa vào sitemap:** bỏ qua liên kết nội bộ và khả năng điều hướng.
- **Dùng robots.txt để loại khỏi index:** crawler bị chặn có thể không đọc được noindex.
- **Đặt noindex nhưng vẫn disallow:** crawler không thể truy cập để nhìn thấy chỉ thị.
- **Canonical không nhất quán:** sitemap và internal links trỏ sang URL khác với canonical khai báo.
- **Không kiểm tra canonical Google chọn:** giả định thẻ canonical luôn được tuân thủ.
- **Sửa ngày cập nhật để thúc đẩy index:** không giải quyết nguyên nhân.
- **Gửi request indexing liên tục:** không thay thế cải thiện nội dung và kỹ thuật.
- **Tin live test là kết quả index:** live test không kiểm tra tất cả điều kiện và không bảo đảm index.
- **Sửa mọi URL not indexed:** một số trạng thái là chủ đích và hợp lý.
- **Không xem log máy chủ:** bỏ lỡ lỗi WAF, CDN, 5xx hoặc phản hồi chậm.
- **Chỉ nhìn tổng số URL indexed:** không phát hiện trang quan trọng bị loại khỏi chỉ mục.
- **Không theo dõi URL canonical:** đo lường nhầm URL biến thể thay vì trang đại diện.

## 22. Checklist kiểm tra từ discovery đến indexing

### Được phát hiện

- URL có trong inventory.
- URL có trong sitemap phù hợp hoặc có liên kết nội bộ.
- Trang nguồn có thể crawl.
- Liên kết dùng URL đích đúng và ổn định.
- Không tạo URL biến thể không cần thiết.
- URL được khai báo là phiên bản chuẩn.

### Được crawl

- robots.txt không chặn ngoài ý muốn.
- URL trả mã HTTP phù hợp.
- Không bị WAF hoặc CDN chặn nhầm.
- Không yêu cầu đăng nhập nếu cần index công khai.
- Nội dung chính có thể tải và render.
- Máy chủ ổn định và không thường xuyên trả 5xx/429.
- Redirect hoạt động đúng.

### Được lập chỉ mục

- Không có noindex ngoài ý muốn.
- Canonical được khai báo nhất quán.
- Google chọn đúng URL đại diện.
- Nội dung có giá trị riêng và đáp ứng nhu cầu.
- Không có nội dung trùng lặp không được quản lý.
- Trang không bị xem là soft 404.
- URL quan trọng được kiểm tra trong URL Inspection.

### Theo dõi sau xử lý

- Lưu trạng thái trước khi thay đổi.
- Ghi nguyên nhân và hành động.
- Chạy live test khi phù hợp.
- Yêu cầu lập chỉ mục với URL quan trọng đã sẵn sàng.
- Theo dõi Page Indexing report.
- Kiểm tra URL canonical và truy vấn.
- Đánh giá hiệu suất sau khi có đủ dữ liệu.

## 23. Nguồn tham khảo chính thức

Các trạng thái và giao diện Search Console có thể thay đổi. Khi điều tra thực tế, hãy đối chiếu với tài liệu hiện hành của Google:

- Google Search Central – [In-depth guide to how Google Search works](https://developers.google.com/search/docs/fundamentals/how-search-works): giải thích discovery, crawling, indexing và serving.
- Search Console Help – [Page Indexing report](https://support.google.com/webmasters/answer/7440203): cách đọc trạng thái lập chỉ mục theo nhóm.
- Search Console Help – [URL Inspection tool](https://support.google.com/webmasters/answer/9012289): dữ liệu index, live test và giới hạn kiểm tra.
- Search Console Help – [Inspect and troubleshoot a single page](https://support.google.com/webmasters/answer/12482179): quy trình kiểm tra một URL.
- Google Search Central – [Google Search technical requirements](https://developers.google.com/search/docs/essentials/technical): các yêu cầu kỹ thuật cơ bản để đủ điều kiện index.
- Google Search Central – [Control the content you share on Search](https://developers.google.com/search/docs/crawling-indexing/control-what-you-share): robots meta, noindex và kiểm soát nội dung.
- Search Console Help – [Has Google found all your pages?](https://support.google.com/webmasters/answer/10264824): cách hiểu URL được phát hiện và giới hạn của báo cáo.

## Kết luận

Được phát hiện, được crawl và được lập chỉ mục là ba giai đoạn khác nhau. Discovery cho biết công cụ tìm kiếm biết URL tồn tại; crawling cho biết crawler đã truy cập URL; indexing cho biết hệ thống đã xử lý và chọn lưu URL hoặc phiên bản canonical vào chỉ mục. Không giai đoạn nào tự động bảo đảm giai đoạn tiếp theo.

Khi URL chưa được lập chỉ mục, hãy xác định nó đang dừng ở bước nào trước khi sửa. Nếu chưa được phát hiện, cải thiện sitemap và liên kết nội bộ. Nếu đã phát hiện nhưng chưa crawl, kiểm tra khả năng truy cập và mức độ ưu tiên crawl. Nếu đã crawl nhưng chưa index, kiểm tra nội dung, canonical, noindex, duplicate và khả năng render. Nếu đã index nhưng không có lượt hiển thị, chuyển sang phân tích truy vấn, mức liên quan và khả năng cạnh tranh.

Mục tiêu quản trị là giúp các URL canonical quan trọng, có giá trị và được chủ đích cho phép index có thể được khám phá, crawl và xử lý đúng; không phải buộc mọi URL trên website phải xuất hiện trong chỉ mục.
