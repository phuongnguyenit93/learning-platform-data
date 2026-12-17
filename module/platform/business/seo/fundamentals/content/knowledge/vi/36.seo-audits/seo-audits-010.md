# Viết khuyến nghị kèm bằng chứng, tiêu chí hoàn thành và người phụ trách

Một cuộc kiểm toán SEO chỉ có ích khi phát hiện được chuyển thành công việc có thể thực hiện, kiểm tra và theo dõi. Danh sách lỗi như “thiếu canonical”, “Core Web Vitals kém” hoặc “nội dung mỏng” chưa đủ để đội ngũ triển khai biết phải sửa trang nào, vì sao cần sửa, kết quả nào được xem là đạt và ai chịu trách nhiệm đưa thay đổi đến production.

Một khuyến nghị tốt cần nối được bốn phần: **phát hiện có bằng chứng**, **hành động cụ thể**, **tiêu chí nghiệm thu đo được** và **người chịu trách nhiệm**. Bằng chứng giúp người đọc xác minh vấn đề; hành động mô tả thay đổi cần làm; tiêu chí hoàn thành xác định trạng thái đạt; người phụ trách điều phối nguồn lực và báo cáo kết quả. Khi cần, bổ sung mức ưu tiên, phạm vi URL, tác động dự kiến, độ tin cậy, công sức, phụ thuộc và cách xác minh sau triển khai.

Khuyến nghị SEO không phải là danh sách mọi cảnh báo mà công cụ audit tạo ra. Một cảnh báo có thể là false positive, chỉ ảnh hưởng vài URL, không liên quan mục tiêu kinh doanh hoặc không đáng xử lý trong giai đoạn hiện tại. Người kiểm toán phải xác minh dữ liệu, tìm nguyên nhân gốc, đánh giá tác động và chuyển kết quả thành quyết định phù hợp với website.

Trong bài học này, **người phụ trách** là cá nhân giữ trách nhiệm điều phối để khuyến nghị được hoàn thành (accountable owner/DRI). Người đó có thể phối hợp với SEO, developer, content, analytics, product hoặc hosting. Không nên ghi chung chung “team SEO” hoặc “IT” nếu cần một người nhận việc và báo cáo tiến độ.

Sau bài học, người học có thể:

- Phân biệt phát hiện, nguyên nhân, rủi ro và khuyến nghị.
- Thu thập bằng chứng đủ để người khác tái kiểm tra.
- Ghi rõ phạm vi URL, thời điểm, nguồn dữ liệu và giới hạn của mẫu.
- Viết hành động cụ thể, tránh các chỉ dẫn mơ hồ như “tối ưu SEO”.
- Xây dựng tiêu chí hoàn thành có thể quan sát và nghiệm thu.
- Chỉ định một người chịu trách nhiệm và xác định các bên phối hợp.
- Ước lượng tác động, độ tin cậy, công sức và phụ thuộc.
- Xếp ưu tiên theo mục tiêu kinh doanh và rủi ro thực tế.
- Phân biệt lỗi đã xác minh với giả thuyết cần điều tra thêm.
- Thiết kế kế hoạch kiểm thử trước và sau khi triển khai.
- Theo dõi trạng thái, bằng chứng nghiệm thu và kết quả sau phát hành.
- Viết báo cáo kiểm toán có thể chuyển trực tiếp thành backlog công việc.

## 1. Phân biệt phát hiện, nguyên nhân và khuyến nghị

Một báo cáo dễ triển khai cần tách rõ điều đã quan sát, cách giải thích và hành động đề xuất. Nếu gộp cả ba thành một câu, người thực hiện khó biết phần nào là dữ kiện và phần nào là giả thuyết.

### Phát hiện (finding)

Phát hiện là điều kiểm toán viên quan sát hoặc đo được trong phạm vi đã kiểm tra.

Ví dụ:

- 126 URL sản phẩm trả về `404` trong lần crawl ngày 12/12.
- 84 trang danh mục có canonical trỏ về trang chủ.
- 37 trang quan trọng không có liên kết nội bộ crawlable từ các trang điều hướng.
- Báo cáo Search Console ghi nhận số lần nhấp giảm ở nhóm trang hướng dẫn trong khoảng thời gian đã chọn.
- Một nhóm URL có LCP ở phân vị 75 vượt ngưỡng “Good” theo dữ liệu CrUX của thiết bị di động.

Phát hiện nên có nguồn, ngày, phạm vi và cách tái lập. “Website SEO chưa tốt” không phải phát hiện có thể kiểm chứng.

### Nguyên nhân (root cause)

Nguyên nhân giải thích cơ chế tạo ra phát hiện. Có thể đã xác nhận, có khả năng cao hoặc chưa biết.

Ví dụ:

- Canonical sai do template danh mục dùng biến `site_root` thay vì URL canonical của trang hiện tại.
- URL sản phẩm trả `404` vì hệ thống đồng bộ tồn kho xóa trang khi hết hàng.
- Trang quan trọng không được liên kết nội bộ vì menu chỉ render sau tương tác JavaScript mà crawler không nhận được liên kết HTML tương ứng.
- LCP tăng sau khi thay hero image bằng ảnh gốc có dung lượng lớn và không được tối ưu.

Không gọi một tương quan là nguyên nhân nếu chưa có bằng chứng. Nếu mới thấy hai sự kiện xảy ra cùng thời điểm, ghi “giả thuyết cần kiểm tra” và đề xuất bước điều tra.

### Khuyến nghị (recommendation)

Khuyến nghị mô tả hành động cần thực hiện để sửa nguyên nhân, giảm rủi ro hoặc cải thiện kết quả.

Ví dụ:

“Sửa template danh mục để mỗi trang phát canonical absolute URL trỏ về URL chuẩn của chính trang đó. Triển khai cho 84 URL thuộc mẫu `category`; kiểm tra staging và crawl lại sau phát hành.”

Khuyến nghị cần trả lời:

- Làm gì?
- Áp dụng cho trang, template, hệ thống hoặc nhóm dữ liệu nào?
- Vì sao cần làm?
- Kết quả nào được xem là hoàn thành?
- Ai chịu trách nhiệm?

### Rủi ro hoặc tác động (impact)

Tác động giải thích điều gì có thể xảy ra nếu vấn đề tồn tại hoặc lợi ích nào có thể đạt khi sửa. Tác động có thể liên quan đến crawl, index, trải nghiệm, traffic, chuyển đổi, doanh thu, tuân thủ hoặc chi phí vận hành.

Không nên viết “sửa lỗi này sẽ tăng 30% traffic” nếu không có mô hình hoặc dữ liệu đủ cơ sở. Dùng cách diễn đạt có điều kiện: “có thể giúp Google nhận diện URL chuẩn nhất quán hơn và giảm nguy cơ tín hiệu canonical mâu thuẫn”.

### Ví dụ phân tách

| Thành phần | Ví dụ |
|---|---|
| Phát hiện | 84/120 URL danh mục trong mẫu trả canonical về trang chủ. |
| Bằng chứng | Crawl ngày 12/12, cột canonical; 10 URL được kiểm tra thủ công cho kết quả giống nhau. |
| Nguyên nhân | Template dùng biến URL gốc cho mọi trang; đã xác nhận trong HTML render. |
| Tác động | Google nhận tín hiệu canonical không phù hợp; trang danh mục có thể khó được chọn làm URL đại diện. |
| Khuyến nghị | Sửa template để canonical của mỗi trang trỏ đến URL chuẩn tương ứng. |
| Tiêu chí hoàn thành | 120/120 URL thuộc phạm vi trả canonical đúng theo mapping đã duyệt; không còn canonical về trang chủ ngoài các trường hợp được phê duyệt. |
| Người phụ trách | Nguyễn A – Technical SEO/Developer lead. |

## 2. Bắt đầu từ mục tiêu và phạm vi kiểm toán

Khuyến nghị chỉ có ý nghĩa khi gắn với mục tiêu của website. Một website thương mại điện tử, trang tin, website B2B và website địa phương có các ưu tiên khác nhau.

### Xác định mục tiêu

Mục tiêu kiểm toán có thể là:

- Khắc phục vấn đề crawl/index ảnh hưởng đến trang doanh thu.
- Cải thiện khả năng khám phá và điều hướng nội dung.
- Tăng chất lượng landing pages cho nhóm truy vấn có giá trị.
- Giảm lỗi kỹ thuật sau migration.
- Cải thiện trải nghiệm di động và hiệu suất trang.
- Chuẩn hóa nội dung đa ngôn ngữ hoặc đa khu vực.
- Xử lý manual action hoặc vấn đề bảo mật.
- Thiết lập đo lường organic traffic và chuyển đổi đáng tin cậy.

### Xác định phạm vi

Ghi rõ:

- Domain, subdomain, protocol và property được kiểm tra.
- Nhóm URL hoặc template.
- Thị trường, ngôn ngữ và thiết bị.
- Khoảng thời gian dữ liệu.
- Công cụ, cấu hình crawl và giới hạn truy cập.
- Có bao gồm staging, app, PDF hoặc trang sau đăng nhập không.
- Nhóm trang bị loại trừ và lý do.

Ví dụ: “Kiểm tra 2.400 URL công khai thuộc product và category trên `https://shop.example.com`, crawl bằng cấu hình desktop và mobile, dữ liệu Search Console từ 01/10 đến 30/11; không bao gồm trang tài khoản và checkout.”

### Phân biệt phạm vi kiểm tra và phạm vi khuyến nghị

Audit có thể crawl 10.000 URL nhưng một khuyến nghị chỉ áp dụng cho 80 URL cùng template. Ngược lại, một lỗi trong template có thể ảnh hưởng hàng nghìn URL chưa nằm trong mẫu crawl. Hãy ghi riêng:

- **Population:** tổng tập URL hoặc đối tượng có thể bị ảnh hưởng.
- **Sample inspected:** số URL đã kiểm tra trực tiếp.
- **Affected sample:** số URL có phát hiện trong mẫu.
- **Estimated affected scope:** phạm vi ước lượng, kèm cách tính và độ tin cậy.

Không ngoại suy tỷ lệ từ một mẫu nhỏ sang toàn website nếu mẫu không đại diện.

## 3. Thu thập bằng chứng có thể kiểm chứng

Bằng chứng tốt giúp người nhận xác nhận phát hiện mà không phải lặp lại toàn bộ audit. Mỗi phát hiện nên có đường dẫn đến dữ liệu, ví dụ URL, ảnh chụp, log hoặc truy vấn báo cáo.

### Các loại bằng chứng thường dùng

| Nguồn | Có thể hỗ trợ xác minh |
|---|---|
| Crawler export | Status code, redirect, canonical, title, headings, internal links, robots directives. |
| Google Search Console | Queries, pages, clicks, impressions, indexing, enhancement, manual action và security issue. |
| Web analytics | Sessions, landing pages, engagement, leads, transactions và revenue theo cấu hình đo lường. |
| Server/CDN logs | Request, response, crawler access, lỗi server và thay đổi theo thời gian. |
| HTML source/rendered DOM | Canonical, robots, structured data, link và nội dung được render. |
| PageSpeed Insights/CrUX | Field performance và Core Web Vitals khi dữ liệu đủ điều kiện. |
| Lighthouse/lab tests | Chẩn đoán hiệu suất trong môi trường thử nghiệm cụ thể. |
| SERP/manual review | Search intent, loại kết quả, nội dung cạnh tranh và thay đổi hiển thị. |
| CMS/database | Template, trạng thái xuất bản, ngày sửa, mapping URL và lịch sử nội dung. |
| Deployment history | Thời điểm phát hành và thay đổi có thể liên quan đến vấn đề. |

### Ghi metadata cho bằng chứng

Với mỗi nguồn, lưu:

- Tên công cụ hoặc hệ thống.
- Property/project được kiểm tra.
- Ngày và múi giờ thu thập.
- Khoảng thời gian dữ liệu.
- Bộ lọc, dimension và metric.
- Cấu hình crawl hoặc thiết bị.
- File, tab, query hoặc URL tham chiếu.
- Giới hạn hoặc lỗi có thể ảnh hưởng kết quả.

### Bằng chứng phải đủ để tái lập

“Search Console cho thấy traffic giảm” chưa đủ. Ghi rõ property, loại tìm kiếm, khoảng thời gian so sánh, filter, dimension và metric. Ví dụ: “Web Search, Việt Nam, mobile; clicks của nhóm URL `/guide/` giảm từ 12.400 xuống 8.900 giữa hai khoảng 28 ngày, so sánh cùng thứ trong tuần.”

### Lưu cả bằng chứng gốc và phần diễn giải

Không chỉ dán một biểu đồ vào báo cáo. Giữ export hoặc truy vấn gốc và ghi kết luận riêng. Điều này giúp người khác kiểm tra lại phép lọc, cách tính và diễn giải.

### Bảo vệ dữ liệu

Chỉ lưu dữ liệu cần thiết. Che hoặc loại bỏ thông tin cá nhân, token, thông tin khách hàng, dữ liệu thanh toán và bí mật hệ thống trước khi đưa vào báo cáo hoặc ticket.

## 4. Đánh giá độ tin cậy của phát hiện

Không phải phát hiện nào cũng có độ chắc chắn như nhau. Một công cụ có thể báo lỗi do giới hạn crawl; một biểu đồ có thể bị ảnh hưởng bởi tracking; một URL có thể trả lỗi tạm thời.

### Mức độ bằng chứng

| Mức | Đặc điểm | Cách trình bày |
|---|---|---|
| Đã xác nhận | Có thể tái lập bằng nhiều kiểm tra hoặc nguồn độc lập | “Đã xác nhận…” kèm nguồn và ngày. |
| Độ tin cậy cao | Có bằng chứng trực tiếp nhưng phạm vi chưa đầy đủ | “Có bằng chứng mạnh cho thấy…” nêu giới hạn. |
| Giả thuyết | Có dấu hiệu tương quan nhưng chưa xác định cơ chế | “Cần điều tra giả thuyết…” kèm bước kiểm chứng. |
| Chưa đủ dữ liệu | Mẫu nhỏ, công cụ lỗi hoặc không có quyền truy cập | Không đưa thành khuyến nghị sửa ngay; tạo task thu thập dữ liệu. |

### Xác minh bằng nhiều nguồn khi rủi ro cao

Ví dụ, crawler báo 500 ở một URL. Trước khi mở ticket lỗi server diện rộng, kiểm tra lại URL bằng trình duyệt, request độc lập và server logs. Nếu chỉ crawler bị chặn bởi WAF, đây là vấn đề crawl access khác với server outage.

### Tránh kết luận từ một chỉ số đơn lẻ

- DA/DR/Spam Score của công cụ bên thứ ba không phải chỉ số xếp hạng chính thức của Google.
- Một lần Lighthouse chạy không đại diện cho mọi người dùng.
- Một URL trong mẫu không đại diện toàn bộ template nếu chưa xác minh cấu trúc.
- Traffic giảm không chứng minh có manual action.
- Một trang không có impression không tự động chứng minh trang bị deindex.

### Ghi điều chưa biết

Nếu chưa xác định nguyên nhân, ghi câu hỏi cần trả lời, dữ liệu cần thu thập, người điều tra và thời hạn. Một khuyến nghị “điều tra thêm” vẫn có thể hữu ích nếu nêu rõ phương pháp và điều kiện kết thúc.

## 5. Viết khuyến nghị cụ thể và có thể hành động

Khuyến nghị phải chuyển được từ báo cáo sang ticket mà không cần người nhận tự đoán phần việc.

### Dùng động từ chỉ hành động

Các động từ rõ ràng:

- Sửa template...
- Thêm liên kết nội bộ...
- Loại URL khỏi sitemap...
- Cập nhật canonical...
- Hợp nhất hai bài...
- Chặn xuất bản khi thiếu trường...
- Kiểm tra log...
- Thiết lập event tracking...
- Tối ưu ảnh hero...
- Xác minh mapping hreflang...

Tránh các cụm mơ hồ:

- “Tối ưu SEO”.
- “Cải thiện nội dung”.
- “Làm website nhanh hơn”.
- “Sửa technical issues”.
- “Tăng authority”.

### Chỉ rõ đối tượng bị thay đổi

Nêu URL, template, component, nhóm nội dung, rule, feed hoặc quy trình cụ thể. Nếu áp dụng theo pattern, ghi điều kiện nhận diện pattern.

Ví dụ:

“Cập nhật template `ProductDetail` cho các URL sản phẩm đang active, để breadcrumb cuối trỏ đến category canonical tương ứng.”

### Nêu trạng thái hiện tại và trạng thái mong muốn

| Hiện tại | Mong muốn |
|---|---|
| Trang danh mục canonical về homepage | Mỗi trang canonical về URL chuẩn của chính trang đó. |
| Sitemap chứa URL 404 | Sitemap chỉ liệt kê URL chuẩn đang hoạt động và được phép index. |
| Link nội bộ dùng nút JavaScript không có href | Link điều hướng có URL trong thuộc tính `href` và có thể crawl. |
| Ảnh hero không có kích thước khai báo | Ảnh có kích thước/ratio phù hợp để giảm layout shift. |
| Event purchase gửi hai lần | Mỗi giao dịch hợp lệ được ghi nhận một lần theo transaction ID. |

### Ghi rõ hành động chính và hành động phụ

Một khuyến nghị có thể cần nhiều bước. Tách chúng thành checklist hoặc subtask nhưng giữ một kết quả cuối có thể nghiệm thu. Ví dụ sửa canonical có thể gồm cập nhật template, deploy, crawl lại và kiểm tra URL Inspection.

### Tránh kê giải pháp trước khi xác minh nguyên nhân

Nếu chưa biết vì sao URL bị noindex, đừng vội đề xuất xóa toàn bộ meta robots. Có thể trang đó được cố ý noindex vì là trang lọc hoặc nội dung riêng tư. Đầu tiên xác minh intent, sau đó quyết định sửa rule.

## 6. Viết tiêu chí hoàn thành (acceptance criteria)

Tiêu chí hoàn thành mô tả bằng chứng cụ thể cần có để đóng công việc. Một ticket chỉ ghi “đã triển khai” chưa chắc đã sửa đúng vấn đề.

### Đặc điểm của tiêu chí tốt

- Quan sát hoặc đo được.
- Liên quan trực tiếp đến phát hiện.
- Xác định phạm vi cần kiểm tra.
- Có điều kiện đạt/không đạt rõ ràng.
- Có thể xác minh bằng công cụ hoặc kiểm tra thủ công.
- Không phụ thuộc vào kết quả ngoài tầm kiểm soát của đội triển khai.

### Dùng cấu trúc Given / When / Then khi phù hợp

```text
Given: URL sản phẩm đang active và được phép index.
When: crawler tải HTML production sau khi deploy.
Then: trang trả 200, có đúng một canonical absolute URL trỏ về URL chuẩn
      của chính trang đó và không có canonical về homepage.
```

### Tiêu chí cho thay đổi kỹ thuật

Ví dụ canonical:

- 100% URL trong danh sách nghiệm thu thuộc template đã sửa trả canonical đúng theo mapping.
- Không còn URL trong mẫu trả canonical về homepage ngoài ngoại lệ được phê duyệt.
- URL canonical trả status phù hợp và không redirect vòng lặp.
- Crawl production sau deploy lưu được export và timestamp.

Ví dụ sitemap:

- Không còn URL 404, redirect hoặc noindex ngoài các trường hợp được ghi rõ trong sitemap.
- XML hợp lệ và sitemap index tham chiếu đúng file.
- Các URL quan trọng có thể tải sitemap và crawl được.
- Search Console không báo lỗi parse mới sau khi Google xử lý lại.

Ví dụ internal links:

- Mỗi trang sản phẩm trong phạm vi có ít nhất một đường dẫn nội bộ crawlable từ category hoặc trang liên quan đã xác định.
- Link có `href` đến URL canonical đúng.
- Không phát sinh link đến trang 404 hoặc redirect chain không cần thiết.

### Tiêu chí cho thay đổi nội dung

- Nội dung trả lời rõ intent chính đã xác định.
- Không còn thông tin sai hoặc mâu thuẫn được nêu trong audit.
- Nguồn và dữ liệu quan trọng được trích dẫn hoặc giải thích.
- Nội dung có reviewer chuyên môn khi chủ đề yêu cầu.
- Title, heading và CTA phản ánh đúng nội dung, không nhồi từ khóa.
- URL, canonical và internal links sau cập nhật được kiểm tra.

### Tiêu chí cho hiệu suất

Không dùng “Lighthouse phải đạt 100” làm tiêu chí phổ quát. Có thể đặt tiêu chí kỹ thuật như giảm kích thước ảnh, loại bỏ request chặn hiển thị hoặc tránh tải script không cần thiết; nếu dùng Core Web Vitals, ghi metric, nguồn dữ liệu, thiết bị, phân vị và khoảng thời gian.

Ví dụ:

- Ảnh hero được phân phối ở kích thước phù hợp với viewport và định dạng được hỗ trợ.
- Không có layout shift do thiếu width/height ở thành phần được sửa.
- Kiểm thử lab trên cùng cấu hình không tái hiện bottleneck đã xác định.
- Theo dõi field data đủ chu kỳ để đánh giá xu hướng; không tuyên bố field metric đạt chỉ từ một lần lab test.

### Tiêu chí cho analytics

- Event được gửi đúng một lần theo transaction ID.
- Event chứa các tham số bắt buộc và giá trị có kiểu dữ liệu đúng.
- Không gửi thông tin cá nhân bị cấm vào analytics.
- Đã kiểm tra trong DebugView/tag debugger và báo cáo sau khi có dữ liệu.
- Có đối chiếu với hệ thống giao dịch hoặc CRM khi phù hợp.

### Tiêu chí không nên dùng

Tránh các tiêu chí phụ thuộc hoàn toàn vào Google như:

- “URL chắc chắn được index trong 24 giờ”.
- “Từ khóa phải lên top 3 sau khi sửa”.
- “Traffic phải tăng 20% trong tuần tới”.
- “Google phải chọn canonical do mình khai báo”.

Đội triển khai kiểm soát được HTML, response, cấu trúc, nội dung và dữ liệu; không kiểm soát trực tiếp quyết định index hay ranking của Google. Có thể theo dõi các kết quả đó như KPI sau triển khai, nhưng không nên dùng làm điều kiện nghiệm thu kỹ thuật duy nhất.

## 7. Chỉ định người phụ trách và các bên phối hợp

Mỗi khuyến nghị cần một người chịu trách nhiệm chính. Nhiều người có thể thực hiện các phần việc khác nhau, nhưng cần một đầu mối chịu trách nhiệm đưa công việc đến trạng thái hoàn tất.

### Người phụ trách (owner/DRI)

Owner cần:

- Hiểu kết quả cần đạt.
- Có quyền điều phối hoặc biết cách xin quyền cần thiết.
- Xác nhận phạm vi và tiêu chí hoàn thành.
- Theo dõi dependency và blocker.
- Phối hợp reviewer/người nghiệm thu.
- Cập nhật trạng thái và bằng chứng đóng việc.

Owner không nhất thiết là người trực tiếp viết code hoặc sửa nội dung. Ví dụ SEO lead có thể là DRI, developer thực hiện, QA xác minh và product manager phê duyệt thay đổi trải nghiệm.

### Gán theo loại công việc

| Loại khuyến nghị | Owner thường phù hợp | Bên phối hợp |
|---|---|---|
| Crawl/index/canonical/robots | Technical SEO lead hoặc engineering lead | Developer, platform, QA. |
| Nội dung và intent | Content lead/editor | SEO strategist, subject-matter expert. |
| Internal linking | SEO/content lead | Developer, editor, product. |
| Core Web Vitals | Frontend lead | UX, platform, QA, analytics. |
| Structured data | Developer/technical SEO | Content, product, QA. |
| Analytics tracking | Analytics lead | Developer, marketing ops, data. |
| Migration/redirect | Technical project lead | SEO, engineering, content, product. |
| Manual action/security | Incident/compliance owner phù hợp | Security, SEO, legal, engineering. |

Đây là gợi ý phân công. Cần dùng cấu trúc tổ chức và quyền hạn thực tế của doanh nghiệp.

### Một owner, nhiều contributors

Nếu ghi ba owner đồng cấp, công việc dễ bị bỏ trống vì mỗi người nghĩ người khác đang điều phối. Chỉ định một accountable owner, sau đó liệt kê người thực hiện và người duyệt.

### Xác định người nghiệm thu

Người làm thay đổi không nên tự xác nhận mọi tiêu chí khi cần kiểm tra độc lập. Ví dụ developer deploy canonical template; SEO/QA crawl lại và kiểm tra kết quả.

### Owner vắng mặt hoặc thiếu quyền

Nếu chưa biết ai sở hữu hệ thống, tạo bước xác định owner thay vì gán bừa. Nếu owner không có quyền truy cập, ghi rõ approver hoặc dependency cần giải quyết.

## 8. Ước lượng tác động, công sức và độ tin cậy

Ưu tiên cần cân nhắc cả lợi ích và chi phí. Một lỗi nghiêm trọng ở trang thanh toán có thể quan trọng hơn hàng trăm lỗi nhỏ trên trang ít người dùng.

### Tác động (impact)

Đánh giá tác động theo một hoặc nhiều chiều:

- **Search visibility:** khả năng crawl, index và hiển thị.
- **Organic traffic:** clicks, impressions và landing sessions.
- **Business outcome:** leads, transactions, revenue hoặc đăng ký.
- **User experience:** khả năng đọc, điều hướng, tốc độ và khả năng sử dụng.
- **Risk/compliance:** bảo mật, chính sách và rủi ro pháp lý.
- **Operational cost:** lỗi lặp lại, công sức bảo trì và phụ thuộc thủ công.

Ghi rõ chiều tác động nào được dùng. “Impact cao” không đủ nếu không giải thích cao ở đâu.

### Độ tin cậy (confidence)

Độ tin cậy phản ánh mức chắc chắn rằng phát hiện đúng và hành động đề xuất giải quyết đúng nguyên nhân.

- Cao: tái lập được, có bằng chứng trực tiếp và phạm vi rõ.
- Trung bình: bằng chứng tốt nhưng còn giả định hoặc thiếu một phần dữ liệu.
- Thấp: dấu hiệu gián tiếp, mẫu nhỏ hoặc chưa xác định root cause.

### Công sức (effort)

Ước lượng theo đơn vị đội ngũ đang sử dụng: giờ, ngày công, sprint hoặc size S/M/L. Ghi rõ có bao gồm QA, deploy, migration và phối hợp không.

Ví dụ:

- S: thay một rule hoặc metadata trong một template, kiểm thử phạm vi nhỏ.
- M: sửa component dùng chung, cần QA trên nhiều loại trang và deploy.
- L: thay đổi kiến trúc URL, di chuyển dữ liệu hoặc phối hợp nhiều hệ thống.

Không so sánh S/M/L giữa các đội nếu định nghĩa khác nhau.

### Phụ thuộc (dependency)

Ghi công việc phải hoàn thành trước:

- Cần product xác nhận URL nào là canonical.
- Cần data team sửa event mapping trước khi đánh giá conversion.
- Cần CMS cung cấp trường locale trước khi sinh hreflang.
- Cần security vá lỗ hổng trước khi mở crawl.
- Cần migration freeze hoặc lịch release.

### Tác động dự kiến không phải cam kết

Nếu ước tính lợi ích, ghi giả định và khoảng bất định. Ví dụ: “Nếu 20% URL hiện tại bị loại khỏi index do canonical sai và sau sửa Google chọn lại đúng các URL, nhóm có thể phục hồi khả năng hiển thị; mức traffic chưa thể dự báo chính xác.”

## 9. Xếp ưu tiên khuyến nghị

Không có một công thức ưu tiên phù hợp mọi dự án. Có thể dùng ma trận impact/effort hoặc mô hình có confidence và risk để hỗ trợ thảo luận.

### Ma trận impact và effort

| Impact | Effort | Cách xử lý gợi ý |
|---|---|---|
| Cao | Thấp | Ưu tiên thực hiện sớm nếu bằng chứng đủ. |
| Cao | Cao | Lập kế hoạch, chia giai đoạn và xác định dependency. |
| Thấp | Thấp | Gom vào batch bảo trì nếu chi phí điều phối thấp. |
| Thấp | Cao | Hoãn hoặc không làm nếu không có lý do chiến lược. |

### Thêm confidence và risk

Một phát hiện có impact cao nhưng confidence thấp nên được ưu tiên điều tra trước khi thay đổi lớn. Một rủi ro bảo mật hoặc mất dữ liệu có thể cần xử lý khẩn cấp dù chưa ước lượng được traffic.

### Mô hình điểm nội bộ

Có thể dùng công thức minh họa:

\[
\text{Priority Score} = \frac{Impact \times Confidence \times Risk\ Multiplier}{Effort}
\]

Trong đó các biến được quy đổi về thang nội bộ, ví dụ 1–5. `Risk Multiplier` có thể tăng với vấn đề bảo mật, dữ liệu hoặc compliance. Công thức này chỉ giúp so sánh tương đối trong cùng một nhóm dự án; không phải công thức SEO chính thức và không nên tạo cảm giác chính xác giả.

### Ví dụ chấm điểm

| Finding | Impact | Confidence | Risk multiplier | Effort | Score minh họa |
|---|---:|---:|---:|---:|---:|
| Canonical sai ở template danh mục | 5 | 5 | 1 | 2 | 12,5 |
| Thiếu alt ở một số ảnh trang cũ | 2 | 5 | 1 | 3 | 3,3 |
| Tracking purchase gửi trùng | 4 | 5 | 1 | 2 | 10 |
| Nghi ngờ URL spam do chưa kiểm tra | 5 | 2 | 2 | 3 | 6,7 |

Các con số chỉ là ví dụ về cách so sánh. Với URL spam nghi ngờ, việc đầu tiên có thể là điều tra khẩn cấp chứ không phải triển khai một giải pháp dựa trên score.

### Ưu tiên theo mục tiêu kinh doanh

Khi hai việc có score gần nhau, cân nhắc:

- Trang có liên quan trực tiếp đến doanh thu hoặc lead không?
- Vấn đề có ảnh hưởng đến toàn bộ template không?
- Có deadline migration hoặc campaign không?
- Có thể giải quyết nhiều lỗi bằng một thay đổi gốc không?
- Có rủi ro làm mất dữ liệu hoặc ảnh hưởng trải nghiệm nếu trì hoãn không?

## 10. Phân biệt khuyến nghị sửa lỗi và khuyến nghị điều tra

Không phải lúc nào audit cũng có đủ bằng chứng để chỉ định sửa ngay. Đôi khi hành động đúng là thu thập thêm dữ liệu hoặc chạy thử nghiệm.

### Khuyến nghị sửa lỗi

Dùng khi phát hiện và nguyên nhân đã được xác nhận.

Ví dụ: template đang phát canonical sai cho mọi trang danh mục; có thể chỉ định sửa template và tiêu chí nghiệm thu rõ.

### Khuyến nghị điều tra

Dùng khi có dấu hiệu nhưng chưa xác định cơ chế.

Ví dụ: traffic mobile giảm đồng thời với thời gian phản hồi tăng, nhưng chưa có log đủ để biết nguyên nhân là server, script bên thứ ba hay thay đổi tracking. Task điều tra cần chỉ rõ log, khoảng thời gian, nhóm URL, phép thử và kết quả cần báo cáo.

### Khuyến nghị thử nghiệm

Dùng khi có nhiều phương án hợp lý và cần đo tác động.

Ví dụ: thay đổi cấu trúc heading hoặc nội dung category có thể cần thử nghiệm theo nhóm trang, với giả thuyết, nhóm đối chứng nếu khả thi, metric và thời gian theo dõi được định nghĩa trước.

### Khuyến nghị chờ dữ liệu

Một số metric field cần đủ lượng dữ liệu và thời gian. Không nên đóng việc “đã cải thiện Core Web Vitals” ngay sau một lần deploy; có thể đóng task kỹ thuật khi tiêu chí lab/implementation đạt và tạo task theo dõi field data riêng.

## 11. Xác định phạm vi triển khai và mẫu URL nghiệm thu

Khuyến nghị cần chỉ ra nơi thay đổi và cách chọn mẫu kiểm tra. Nếu lỗi nằm trong template, sửa một lần có thể tác động hàng nghìn URL; nhưng vẫn cần kiểm thử nhiều biến thể.

### Nhóm URL theo template

Ví dụ:

- Product detail.
- Category listing.
- Editorial article.
- Local landing page.
- Faceted/filter URL.
- Search results.
- PDF/resource.

### Chọn mẫu đại diện

Mẫu nên bao phủ:

- URL mới và cũ.
- Trang có và không có dữ liệu tùy chọn.
- Sản phẩm còn hàng và hết hàng.
- Trang có biến thể locale.
- Trang có query parameters.
- Trang có canonical hoặc redirect đặc biệt.
- Thiết bị và trạng thái đăng nhập khác nhau khi liên quan.

### Kiểm tra toàn bộ khi rủi ro cao

Với thay đổi ảnh hưởng URL, canonical, robots, redirect hoặc security, có thể cần kiểm tra toàn bộ tập URL bị ảnh hưởng bằng crawl/export thay vì chỉ lấy vài trang.

### Ghi rõ ngoại lệ

Nếu một số URL được phép dùng canonical khác, noindex hoặc redirect, liệt kê ngoại lệ và lý do. Không để ngoại lệ ẩn trong câu “trừ các trang đặc biệt”.

## 12. Viết recommendation card chuẩn

Một recommendation card là đơn vị công việc có thể đưa vào báo cáo, spreadsheet, project tracker hoặc ticketing system.

### Các trường nên có

| Trường | Nội dung cần ghi |
|---|---|
| ID | Mã duy nhất, ví dụ `SEO-TECH-014`. |
| Title | Hành động chính, ngắn và cụ thể. |
| Finding | Điều đã quan sát. |
| Evidence | URL, export, query, ảnh hoặc log. |
| Scope | Template, URL, locale và số lượng. |
| Root cause | Nguyên nhân đã xác nhận hoặc giả thuyết. |
| Impact | Tác động tìm kiếm, người dùng hoặc kinh doanh. |
| Recommendation | Thay đổi cụ thể cần làm. |
| Acceptance criteria | Điều kiện đạt có thể kiểm tra. |
| Priority | P0/P1/P2/P3 hoặc thang nội bộ có định nghĩa. |
| Confidence | High/Medium/Low và lý do. |
| Effort | Estimate và giả định. |
| Owner | Một DRI có tên hoặc vai trò cụ thể. |
| Contributors | Người/nhóm phối hợp. |
| Dependency | Điều kiện cần trước khi làm. |
| Due/release | Mốc dự kiến hoặc sprint. |
| Validation | Người, công cụ và thời điểm kiểm tra. |
| Status | Trạng thái công việc. |
| Outcome | Kết quả sau triển khai và theo dõi. |

### Mẫu card

```markdown
## SEO-TECH-014 — Sửa canonical của template danh mục

**Finding**
84/120 URL danh mục trong mẫu crawl trả canonical về trang chủ.

**Evidence**
- Crawl export: `audit/category-canonical-2026-12-12.csv`
- Mẫu URL: `/category/air-purifier/`, `/category/fans/`
- Kiểm tra HTML production lúc 09:30 UTC+7 ngày 12/12.

**Root cause**
Template `CategoryPage` dùng biến `site_root` cho thuộc tính canonical.
Đã xác nhận trong HTML render và code review.

**Impact**
Google nhận tín hiệu URL đại diện không phù hợp cho các trang danh mục;
có nguy cơ hợp nhất tín hiệu vào homepage và giảm khả năng hiển thị của category.

**Recommendation**
Sửa template để phát canonical absolute URL theo mapping chuẩn của
từng category. Giữ ngoại lệ đã được SEO/Product phê duyệt.

**Acceptance criteria**
- 120/120 URL trong phạm vi trả canonical đúng theo mapping.
- Không có canonical về homepage ngoài danh sách ngoại lệ.
- Canonical đích trả 200 và không tạo redirect chain.
- Crawl production sau deploy được lưu kèm timestamp.

**Priority / Confidence / Effort**
P1 / High / M (ước tính gồm QA).

**Owner**
Nguyễn A — Engineering Lead.

**Contributors**
Technical SEO, QA, Product.

**Dependency**
Product xác nhận mapping canonical cho category có filter.

**Validation**
Technical SEO crawl lại; QA kiểm tra mẫu URL và ngoại lệ.

**Status / Outcome**
Open — cập nhật sau khi nghiệm thu.
```

### Vì sao card này hữu ích?

Người nhận biết chính xác lỗi, phạm vi, nguồn bằng chứng, nguyên nhân, hành động, tiêu chí đóng, owner và người nghiệm thu. Nếu người triển khai không hiểu bối cảnh, họ có thể mở đúng file export hoặc URL mẫu để xác minh.

## 13. Ví dụ khuyến nghị cho các nhóm vấn đề SEO

Các ví dụ sau minh họa cách biến phát hiện thành công việc có tiêu chí rõ. Số liệu và URL là giả định.

### Crawl và index

**Phát hiện:** 230 URL lọc sản phẩm được crawl và đưa vào sitemap dù nội dung gần trùng với category chính.

**Khuyến nghị:** xác định các filter combination có giá trị tìm kiếm; loại URL không có giá trị khỏi sitemap; chọn canonical/noindex hoặc quy tắc crawl theo chiến lược đã duyệt.

**Tiêu chí hoàn thành:** có mapping cho từng loại filter; sitemap chỉ chứa URL được chọn; các URL còn lại trả canonical/robots theo đặc tả; không chặn crawler trước khi có thể đọc chỉ thị cần thiết.

**Owner:** Technical SEO lead; phối hợp Product và Engineering.

### Nội dung

**Phát hiện:** 18 bài hướng dẫn có cùng intent và cạnh tranh impressions cho cùng nhóm truy vấn.

**Khuyến nghị:** phân tích intent, chọn URL đại diện, hợp nhất thông tin hữu ích và redirect bài trùng khi có đích tương đương.

**Tiêu chí hoàn thành:** có content map được editor duyệt; nội dung hợp nhất bao phủ các chủ đề cần thiết; URL cũ redirect đúng; internal links và sitemap cập nhật; không còn nội dung quan trọng bị mất.

**Owner:** Content Lead; phối hợp SEO và Developer.

### Internal linking

**Phát hiện:** 42 trang hướng dẫn quan trọng chỉ có thể truy cập qua sitemap, không có link nội bộ từ trang chủ đề liên quan.

**Khuyến nghị:** thêm link ngữ cảnh từ hub và các bài liên quan đến 42 trang theo mapping đã duyệt.

**Tiêu chí hoàn thành:** mỗi trang trong phạm vi có ít nhất một link nội bộ crawlable từ hub hoặc trang liên quan; anchor mô tả đúng; không tạo link hàng loạt trong footer.

**Owner:** Content Operations Lead; phối hợp SEO và CMS Developer.

### Core Web Vitals

**Phát hiện:** field data mobile của nhóm product có LCP ở phân vị 75 vượt ngưỡng Good; ảnh hero là ứng viên lớn nhất trong một số URL đã kiểm tra.

**Khuyến nghị:** tối ưu ảnh hero theo kích thước hiển thị, định dạng và cách tải; kiểm tra preload/fetch priority khi phù hợp.

**Tiêu chí hoàn thành:** ảnh được phân phối đúng kích thước; không lazy-load ảnh LCP nếu điều đó làm chậm hiển thị; kiểm thử lab cùng cấu hình cho thấy bottleneck đã giảm; field data được theo dõi đủ chu kỳ riêng.

**Owner:** Frontend Lead; phối hợp UX, QA và SEO.

### Structured data

**Phát hiện:** schema Product có `price` khác giá đang hiển thị ở một số URL.

**Khuyến nghị:** đồng bộ nguồn dữ liệu structured data với giá hiển thị và trạng thái hàng hóa thực tế.

**Tiêu chí hoàn thành:** các trường giá/tiền tệ/tình trạng khớp nội dung hiển thị; validation không còn lỗi thuộc phạm vi; thay đổi được kiểm tra trên URL đại diện.

**Owner:** Ecommerce Platform Lead; phối hợp Product Data và SEO.

### Analytics

**Phát hiện:** event purchase bị gửi lặp khi trang xác nhận tải lại.

**Khuyến nghị:** dùng transaction ID để chống gửi trùng và kiểm tra cơ chế gửi event ở client/server.

**Tiêu chí hoàn thành:** một transaction hợp lệ chỉ tạo một purchase event theo transaction ID; kiểm tra các trường hợp refresh/back/retry; đối chiếu với hệ thống đơn hàng.

**Owner:** Analytics Engineering Lead; phối hợp Ecommerce Developer và Data.

## 14. Viết khuyến nghị cho vấn đề có nhiều phương án

Một phát hiện có thể có nhiều giải pháp. Không nên trình bày một phương án như lựa chọn duy nhất nếu còn trade-off quan trọng.

### Nêu các lựa chọn

Ví dụ website có nhiều URL filter:

- Chặn crawl bằng robots.txt.
- Dùng canonical về category chính.
- Dùng noindex cho một nhóm trang.
- Giữ index một số filter có nhu cầu tìm kiếm riêng.
- Thay đổi cách sinh URL hoặc điều hướng.

Mỗi lựa chọn có hệ quả khác nhau. Robots.txt có thể ngăn crawler đọc canonical/noindex trong HTML; canonical không phải lệnh bảo đảm Google sẽ chọn URL khai báo; noindex yêu cầu crawler truy cập để đọc chỉ thị. Quyết định cần dựa trên mục tiêu và hành vi thực tế.

### So sánh trade-off

| Phương án | Lợi ích | Rủi ro/giới hạn | Khi phù hợp |
|---|---|---|---|
| Canonical | Gợi ý URL đại diện | Google có thể chọn canonical khác; crawler vẫn có thể truy cập URL | Trang trùng/gần trùng có URL đại diện rõ. |
| Noindex | Yêu cầu loại trang khỏi kết quả sau khi crawl | Không phải công cụ tiết kiệm crawl budget; cần cho crawler đọc chỉ thị | Trang không nên xuất hiện trong Search. |
| Robots.txt disallow | Hạn chế crawl | Không đảm bảo xóa URL khỏi index; crawler không đọc được nội dung/chỉ thị | Cần hạn chế crawl có chủ đích sau khi cân nhắc. |
| Redirect | Chuyển người dùng và crawler đến URL mới | Chỉ phù hợp khi có đích tương đương; có thể gây mất nội dung nếu dùng sai | URL đã chuyển vĩnh viễn hoặc nội dung được hợp nhất. |

### Ghi quyết định và người phê duyệt

Nếu lựa chọn ảnh hưởng kiến trúc URL, trải nghiệm hoặc doanh thu, cần ghi ai phê duyệt trade-off. SEO có thể đề xuất, nhưng Product/Engineering có thể phải quyết định về vận hành.

### Tách discovery khỏi implementation

Nếu chưa có dữ liệu để chọn giải pháp, tạo task điều tra trước. Ví dụ kiểm tra log crawl, phân tích demand của filter và đánh giá số URL có traffic. Không ép đội kỹ thuật triển khai ngay một giải pháp dựa trên giả định.

## 15. Xử lý ngoại lệ và giới hạn của dữ liệu

Một khuyến nghị tốt phải nêu rõ điều kiện không áp dụng hoặc dữ liệu chưa có.

### URL ngoại lệ

Một template có thể có trang canonical riêng, trang campaign, trang locale hoặc trang hết hàng. Liệt kê ngoại lệ thay vì áp dụng một rule đồng loạt.

### Dữ liệu thiếu

Ví dụ Search Console có thể ẩn một số query hoặc giới hạn export; analytics có thể thiếu consent hoặc tracking; log có thể không giữ đủ thời gian. Ghi giới hạn để người đọc không hiểu số liệu là toàn bộ.

### Mẫu không đại diện

Nếu chỉ crawl URL đang index, bạn có thể bỏ sót URL orphan hoặc URL mới. Nếu chỉ kiểm tra URL từ sitemap, bạn có thể bỏ sót URL được tạo qua internal links hoặc spam injection. Nêu cách tạo mẫu.

### Sai lệch đo lường

Cookie consent, ad blockers, cross-domain tracking, timezone và thay đổi event schema có thể ảnh hưởng analytics. Không quy thay đổi tracking thành thay đổi hành vi người dùng nếu chưa kiểm tra.

### Phụ thuộc bên ngoài

Một số thay đổi phụ thuộc CMS vendor, hosting, CDN, Google recrawl hoặc bên quản lý domain. Ghi rõ phần nào đội ngũ kiểm soát và phần nào chỉ có thể yêu cầu/giám sát.

## 16. Chuyển khuyến nghị thành backlog và kế hoạch triển khai

Audit thường tạo ra nhiều đề xuất hơn năng lực thực hiện trong một sprint. Cần nhóm và lập kế hoạch theo phụ thuộc.

### Chia theo workstream

- Technical SEO.
- Content and on-page.
- Information architecture/internal linking.
- Performance and UX.
- Analytics and measurement.
- International/local SEO.
- Security and policy.

### Gom theo nguyên nhân gốc

Nếu 300 URL có canonical sai do cùng một template, có thể tạo một ticket sửa template kèm scope và kiểm thử thay vì 300 ticket trùng nhau. Nhưng vẫn giữ danh sách URL affected để nghiệm thu.

### Tách task lớn

Một migration có thể gồm discovery, mapping, redirect rules, template, content QA, staging, release, monitoring. Chia thành các ticket có output và owner, nhưng duy trì một epic để quản lý kết quả tổng thể.

### Ghi dependency và thứ tự

Ví dụ:

1. Product duyệt URL mapping.
2. Engineering sửa template.
3. QA kiểm tra staging.
4. SEO crawl production.
5. Analytics theo dõi kết quả.

### Đặt mốc kiểm tra

Không chỉ đặt deadline cuối. Có thể đặt mốc cho thiết kế, review, staging, release và post-release validation để phát hiện blocker sớm.

### Trạng thái backlog

Nên thống nhất các trạng thái như:

- Proposed.
- Needs evidence.
- Ready for triage.
- Approved.
- In progress.
- Blocked.
- In QA.
- Done.
- Monitoring.
- Deferred/Rejected.

Ghi lý do khi deferred hoặc rejected để phát hiện vấn đề không bị mở lại liên tục.

## 17. Kiểm thử và nghiệm thu sau triển khai

Khuyến nghị chỉ nên đóng khi có bằng chứng cho thấy thay đổi đã được phát hành và tiêu chí hoàn thành đã đạt.

### Kiểm tra trước triển khai

- Xác nhận acceptance criteria với owner và reviewer.
- Chọn URL/mẫu kiểm thử.
- Ghi baseline trước thay đổi.
- Kiểm tra dependency và rollback plan.
- Xác nhận môi trường staging tương đồng với production ở phần liên quan.

### Kiểm tra sau triển khai

- Xác nhận phiên bản production đã được phát hành.
- Crawl lại phạm vi ảnh hưởng.
- Kiểm tra response, HTML, canonical, robots, schema và internal links tùy loại issue.
- Kiểm tra mobile/desktop và các locale nếu có.
- Xác nhận không phát sinh lỗi phụ.
- Lưu export, screenshot hoặc log làm bằng chứng nghiệm thu.

### Người nghiệm thu

Owner có thể tự kiểm tra phần triển khai, nhưng với thay đổi rủi ro cao nên có reviewer độc lập. Ví dụ developer sửa redirect; SEO/QA kiểm tra mapping và URL cuối.

### Đóng ticket và chuyển monitoring

Có thể đóng phần implementation khi tiêu chí kỹ thuật đạt, sau đó mở một task monitoring nếu kết quả SEO cần thời gian. Không giữ ticket kỹ thuật ở trạng thái mở vô thời hạn chỉ vì Google chưa cập nhật index.

## 18. Đo kết quả sau khi hoàn thành

Đo lường cần gắn với giả thuyết và baseline đã ghi trước khi triển khai.

### Chọn metric đúng với mục tiêu

| Mục tiêu | Metric phù hợp |
|---|---|
| Crawl/index | URL được crawl, status, index coverage, canonical được chọn khi có dữ liệu. |
| Organic visibility | Impressions, clicks, queries, landing pages và vị trí trung bình với giới hạn của metric. |
| Nội dung | Engagement, scroll/interaction nếu đo được, organic landing sessions, leads. |
| Performance | Field Core Web Vitals, lab diagnostics và tỷ lệ trang đạt theo nguồn dữ liệu. |
| Conversion | Leads, transactions, revenue và conversion rate theo tracking đã xác minh. |
| Internal linking | Số trang có đường dẫn crawlable, click từ hub, depth theo crawler. |
| Security | Issues được xử lý, cảnh báo được gỡ, không tái xuất hiện URL/payload. |

### So sánh trước và sau

Ghi rõ:

- Baseline period.
- Post-release period.
- Cùng loại tìm kiếm, quốc gia, thiết bị và filter.
- Những thay đổi khác xảy ra trong cùng thời gian.
- Mùa vụ và biến động nhu cầu.
- Ngày Google crawl hoặc cập nhật khi có dữ liệu.

### Phân biệt output và outcome

- **Output:** template đã sửa, 120 URL có canonical đúng, 15 bài được hợp nhất.
- **Outcome:** URL được crawl/index ổn định hơn, clicks tăng, lỗi người dùng giảm hoặc conversion cải thiện.

Output thường nằm trong khả năng kiểm soát của đội triển khai. Outcome có thể chịu ảnh hưởng từ nhiều yếu tố bên ngoài.

### Không gán quan hệ nhân quả quá mức

Nếu clicks tăng sau một thay đổi, ghi nhận sự trùng thời điểm và xem các yếu tố khác. Khi không có thử nghiệm hoặc phương pháp phân tích đủ mạnh, tránh tuyên bố thay đổi đó là nguyên nhân duy nhất.

### Theo dõi khi dữ liệu chưa đủ

Ghi ngày xem lại, metric cần quan sát và điều kiện đóng monitoring. Ví dụ theo dõi field Core Web Vitals trong cửa sổ dữ liệu đủ điều kiện, thay vì đánh giá chỉ bằng một lần lab test.

## 19. Giao tiếp khuyến nghị với stakeholder

Báo cáo kỹ thuật cần được diễn giải theo quyết định mà người nhận phải đưa ra.

### Với lãnh đạo

Tập trung vào:

- Rủi ro hoặc cơ hội chính.
- Nhóm trang/khách hàng bị ảnh hưởng.
- Tác động kinh doanh có căn cứ.
- Quyết định hoặc nguồn lực cần phê duyệt.
- Mốc thời gian và rủi ro nếu trì hoãn.

Không đưa hàng trăm URL hoặc log vào phần tóm tắt điều hành. Đặt bằng chứng chi tiết ở phụ lục hoặc ticket.

### Với developer

Ghi:

- URL mẫu và template/component.
- HTML hoặc response hiện tại.
- Kết quả mong muốn.
- Acceptance criteria.
- Mẫu kiểm thử và ngoại lệ.
- Dependency và thời điểm release.

Tránh yêu cầu “tối ưu crawl budget” mà không nêu rule hoặc pattern cụ thể.

### Với content team

Ghi:

- Intent và nhóm độc giả.
- Trang cần sửa/hợp nhất.
- Những thông tin thiếu hoặc sai.
- Nguồn cần xác minh.
- Người duyệt chuyên môn.
- Tiêu chí chất lượng và nội dung cần giữ.

### Với Product/Marketing

Giải thích tác động đến hành trình người dùng, chuyển đổi, chiến dịch, thị trường và trade-off. Cần thống nhất ai phê duyệt thay đổi URL, CTA hoặc trải nghiệm.

## 20. Quản lý bất đồng và thay đổi phạm vi

Một khuyến nghị có thể bị từ chối vì chi phí, rủi ro, nguồn lực hoặc ưu tiên kinh doanh. Báo cáo cần ghi quyết định và lý do thay vì coi mọi đề xuất đều bắt buộc.

### Khi stakeholder không đồng ý

1. Xác minh họ hiểu bằng chứng và phạm vi.
2. Trình bày rủi ro nếu không làm.
3. Nêu lựa chọn thay thế và trade-off.
4. Ghi người ra quyết định.
5. Ghi lý do accept, defer hoặc reject.
6. Đặt điều kiện xem xét lại nếu rủi ro thay đổi.

### Khi phát hiện mới làm thay đổi khuyến nghị

Cập nhật ticket và lưu bằng chứng mới. Không giữ nguyên ưu tiên hoặc giải pháp cũ khi root cause đã thay đổi.

### Khi scope tăng

Nếu lỗi phát hiện ở 10 URL nhưng sau đó thấy ảnh hưởng 10.000 URL, cập nhật phạm vi, effort, priority và dependency. Cần phê duyệt lại kế hoạch nếu ảnh hưởng nguồn lực hoặc lịch release.

### Khi không thể sửa ngay

Ghi workaround tạm thời, rủi ro còn lại, người chấp nhận rủi ro và ngày xem xét. Không đánh dấu “Done” khi chỉ mới có workaround chưa đạt mục tiêu.

## 21. Mẫu bảng tổng hợp audit

Bảng tổng hợp giúp lãnh đạo và các đội triển khai xem cùng một nguồn sự thật.

| ID | Khuyến nghị | Bằng chứng chính | Scope | Impact | Confidence | Effort | Priority | Owner | Acceptance criteria | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| SEO-TECH-014 | Sửa canonical category | Crawl export + HTML | 84/120 URL mẫu | High | High | M | P1 | Engineering Lead | Canonical đúng mapping trong phạm vi | Proposed |
| SEO-CONT-008 | Hợp nhất bài trùng intent | GSC query/page + content review | 18 bài | Medium/High | Medium | L | P2 | Content Lead | Content map duyệt, redirect và internal links đạt | Proposed |
| SEO-AN-003 | Sửa purchase event duplicate | DebugView + order IDs | Purchase flow | High | High | M | P1 | Analytics Lead | Một event/transaction ID | Approved |

Các dòng trên là ví dụ. Tên người, ID và priority cần được thay bằng dữ liệu thực tế của dự án.

### Tóm tắt điều hành

Một trang tóm tắt có thể gồm:

- Tổng số phát hiện đã xác minh.
- Số khuyến nghị theo mức ưu tiên.
- Số issue cần điều tra thêm.
- Các blocker và quyết định cần stakeholder.
- Owner và mốc triển khai chính.
- Rủi ro còn lại nếu trì hoãn.

Không cộng tất cả cảnh báo từ công cụ thành “số lỗi SEO” nếu có duplicate, false positive hoặc các vấn đề không ảnh hưởng mục tiêu.

## 22. Case study: audit ecommerce và lập backlog có owner

### Bối cảnh giả định

Một website ecommerce có 12.000 URL sản phẩm và danh mục. Audit trong tháng 12 ghi nhận:

- 320 URL danh mục trong mẫu crawl có canonical về homepage; kiểm tra template xác nhận biến canonical dùng sai.
- 140 URL sản phẩm đã xóa vẫn nằm trong sitemap; 95 URL trả `404`, 45 URL redirect đến category không tương đương.
- 36 bài hướng dẫn có intent trùng lặp; Search Console cho thấy nhiều URL cùng nhận impressions cho một nhóm query.
- Event purchase bị gửi lặp trong một số phiên có refresh trang xác nhận.
- Mobile field data của template product cho thấy LCP ở phân vị 75 vượt ngưỡng Good; ảnh hero là ứng viên cần kiểm tra thêm.

Đội ngũ có một engineering lead, một SEO lead, một content lead, một analytics engineer và một QA. Sprint kế tiếp chỉ có năng lực thực hiện hai thay đổi lớn và một nhóm việc nhỏ. Product cần phê duyệt thay đổi URL trước khi hợp nhất nội dung.

### Nhiệm vụ

1. Viết một recommendation card cho lỗi canonical gồm finding, evidence, scope, root cause, action và acceptance criteria.
2. Viết khuyến nghị xử lý URL sản phẩm đã xóa, phân biệt 404 và redirect không tương đương.
3. Tách công việc hợp nhất nội dung thành các bước có dependency và owner.
4. Viết acceptance criteria cho purchase event để tránh gửi trùng.
5. Đề xuất bước điều tra tiếp theo cho LCP nếu chưa đủ bằng chứng xác định nguyên nhân.
6. Chấm impact, confidence, effort và đề xuất priority cho từng việc.
7. Chỉ định một DRI cho mỗi khuyến nghị và người nghiệm thu.
8. Xác định hai thay đổi lớn và nhóm việc nhỏ nên đưa vào sprint, giải thích trade-off.
9. Thiết kế baseline và metric theo dõi sau release.
10. Viết tóm tắt điều hành nêu quyết định cần Product phê duyệt.

### Sản phẩm cần nộp

- Backlog recommendation cards.
- Ma trận impact/effort/confidence.
- Bảng owner, contributors và dependency.
- Acceptance criteria và validation plan.
- Sprint plan và các quyết định cần stakeholder.
- Bảng theo dõi output/outcome sau triển khai.

### Gợi ý tự đối chiếu

Lỗi canonical đã có root cause xác nhận và phạm vi template lớn nên thường là ưu tiên cao. URL đã xóa cần phân biệt URL thực sự không còn tồn tại với URL có trang thay thế tương đương; không redirect tất cả về category. Hợp nhất nội dung cần Product/Content duyệt mapping và nội dung trước khi Developer triển khai redirect. Purchase event duplicate ảnh hưởng độ tin cậy dữ liệu kinh doanh, nên cần owner analytics và test theo transaction ID. Với LCP, nếu ảnh hero mới chỉ là ứng viên, task đầu tiên nên đo/điều tra và xác minh bottleneck trước khi cam kết giải pháp. Hai việc lớn được chọn phải dựa trên impact, risk, effort và dependency thực tế, không chỉ dựa vào số lỗi.

## 23. Quy trình viết và quản lý khuyến nghị

1. Xác định mục tiêu, property và phạm vi audit.
2. Thu thập dữ liệu từ crawler, Search Console, analytics, logs và kiểm tra thủ công.
3. Lưu metadata và bằng chứng gốc.
4. Xác minh phát hiện, loại false positive và ghi giới hạn mẫu.
5. Tìm nguyên nhân gốc hoặc ghi giả thuyết cần kiểm tra.
6. Xác định trạng thái hiện tại và trạng thái mong muốn.
7. Viết hành động cụ thể, phạm vi và ngoại lệ.
8. Xây dựng acceptance criteria có thể đo/kiểm tra.
9. Chỉ định một owner, contributors và reviewer.
10. Ước lượng impact, confidence, effort, risk và dependency.
11. Xếp ưu tiên và chuyển thành backlog.
12. Kiểm thử trước/sau release và lưu bằng chứng nghiệm thu.
13. Đóng implementation hoặc chuyển sang monitoring.
14. Đo outcome và cập nhật quyết định.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Xác định mục tiêu và phạm vi audit] --> B[Thu thập dữ liệu và bằng chứng]
    B --> C[Xác minh phát hiện và loại false positive]
    C --> D{Đủ bằng chứng?}
    D -->|Không| E[Tạo task điều tra/thu thập thêm dữ liệu]
    E --> B
    D -->|Có| F[Phân tích nguyên nhân và tác động]
    F --> G[Viết hành động và phạm vi cụ thể]
    G --> H[Định nghĩa acceptance criteria]
    H --> I[Chỉ định owner, reviewer và dependency]
    I --> J[Ước lượng impact, confidence, effort và priority]
    J --> K[Phê duyệt và đưa vào backlog]
    K --> L[Triển khai và QA]
    L --> M{Tiêu chí đạt?}
    M -->|Không| N[Sửa hoặc mở lại task]
    N --> L
    M -->|Có| O[Lưu bằng chứng nghiệm thu]
    O --> P[Theo dõi outcome và cập nhật báo cáo]
```

## 24. Những sai lầm thường gặp

- **Ghi phát hiện mà không có bằng chứng:** người nhận không thể xác minh. Gắn URL, nguồn, ngày và cách tái lập.
- **Nhầm giả thuyết với nguyên nhân:** giải pháp có thể sửa sai chỗ. Ghi mức độ tin cậy và task điều tra khi cần.
- **Viết “tối ưu SEO”:** không có hành động cụ thể. Dùng động từ và phạm vi rõ.
- **Không ghi số URL hoặc template:** đội triển khai không biết phạm vi. Nêu population, sample và affected scope.
- **Ngoại suy từ mẫu nhỏ:** 10 URL lỗi không chứng minh toàn bộ site lỗi. Chọn mẫu đại diện hoặc crawl rộng hơn.
- **Không ghi ngày dữ liệu:** kết quả có thể đã cũ. Lưu timestamp và khoảng thời gian.
- **Dùng impact không giải thích:** “High” không có nghĩa rõ. Nêu ảnh hưởng đến crawl, traffic, conversion, UX hoặc risk.
- **Hứa tăng traffic cụ thể:** không kiểm soát được ranking. Đặt tiêu chí kỹ thuật và KPI theo dõi riêng.
- **Acceptance criteria mơ hồ:** “đã tối ưu xong” không thể nghiệm thu. Viết điều kiện quan sát được.
- **Dùng ranking làm tiêu chí đóng ticket:** ranking chịu nhiều yếu tố bên ngoài. Nghiệm thu thay đổi và theo dõi outcome riêng.
- **Chỉ định nhiều owner đồng cấp:** không ai chịu trách nhiệm cuối. Chọn một DRI.
- **Giao việc cho team không có quyền:** task bị kẹt. Xác định owner và approver thực tế.
- **Không có người nghiệm thu:** người làm tự xác nhận mà thiếu kiểm tra. Chỉ định reviewer khi cần.
- **Không ghi dependency:** task bị chờ dữ liệu hoặc phê duyệt. Ghi thứ tự và blocker.
- **Chấm priority chỉ bằng volume:** bỏ qua rủi ro, conversion và effort. Dùng nhiều chiều.
- **Dùng công thức score như sự thật tuyệt đối:** tạo độ chính xác giả. Giải thích thang và dùng để hỗ trợ thảo luận.
- **Gộp quá nhiều lỗi vào một ticket:** khó theo dõi và nghiệm thu. Gom theo nguyên nhân nhưng tách kết quả có thể kiểm tra.
- **Tách quá nhỏ thành hàng trăm ticket:** tăng chi phí điều phối. Nhóm theo template và giữ danh sách URL affected.
- **Không ghi ngoại lệ:** thay đổi có thể phá trang đặc biệt. Liệt kê URL và lý do ngoại lệ.
- **Không lưu baseline:** không thể so sánh trước/sau. Lưu metric trước khi triển khai.
- **Đóng ticket ngay sau deploy:** chưa xác minh production. Crawl và kiểm tra sau release.
- **Giữ ticket mở đến khi Google index:** phụ thuộc ngoài tầm kiểm soát. Đóng implementation khi tiêu chí kỹ thuật đạt, theo dõi index riêng.
- **Không ghi quyết định defer/reject:** vấn đề có thể bị audit lại nhiều lần. Lưu lý do và điều kiện xem xét lại.
- **Không cập nhật khi scope thay đổi:** effort và priority sai. Re-triage khi có bằng chứng mới.

## 25. Checklist khuyến nghị có thể triển khai

### Phát hiện và bằng chứng

- [ ] Có ID và tiêu đề khuyến nghị rõ ràng.
- [ ] Phát hiện được mô tả bằng dữ kiện quan sát.
- [ ] Có URL, template hoặc nhóm đối tượng cụ thể.
- [ ] Có nguồn dữ liệu, ngày và khoảng thời gian.
- [ ] Có export, query, screenshot, log hoặc bước tái lập.
- [ ] Đã ghi population, sample và affected scope.
- [ ] Đã ghi giới hạn và độ tin cậy.

### Phân tích và hành động

- [ ] Đã tách phát hiện khỏi nguyên nhân.
- [ ] Root cause được xác nhận hoặc ghi là giả thuyết.
- [ ] Tác động được giải thích theo Search, UX, business hoặc risk.
- [ ] Hành động dùng động từ cụ thể.
- [ ] Phạm vi và ngoại lệ được ghi rõ.
- [ ] Có trạng thái hiện tại và trạng thái mong muốn.
- [ ] Có dependency và trade-off nếu liên quan.

### Nghiệm thu và trách nhiệm

- [ ] Acceptance criteria đo/kiểm tra được.
- [ ] Tiêu chí không phụ thuộc hoàn toàn vào ranking/indexing của Google.
- [ ] Có một owner/DRI.
- [ ] Có contributors và approver/reviewer khi cần.
- [ ] Có effort estimate và giả định.
- [ ] Có priority và lý do.
- [ ] Có ngày hoặc mốc dự kiến.

### Triển khai và theo dõi

- [ ] Có baseline trước thay đổi.
- [ ] Có kế hoạch kiểm thử staging/production.
- [ ] Có bằng chứng nghiệm thu sau release.
- [ ] Có quy trình rollback hoặc xử lý lỗi phụ khi cần.
- [ ] Đã phân biệt output và outcome.
- [ ] Có metric, cửa sổ theo dõi và owner monitoring.
- [ ] Đã ghi quyết định done, defer hoặc reject.

## 26. Tự kiểm tra kiến thức

1. Phát hiện, nguyên nhân, tác động và khuyến nghị khác nhau như thế nào?
2. Một phát hiện cần metadata gì để người khác tái kiểm tra?
3. Vì sao cần ghi population, sample và affected scope?
4. Khi nào nên đánh dấu root cause là giả thuyết?
5. Một khuyến nghị cụ thể cần trả lời những câu hỏi nào?
6. Acceptance criteria khác mô tả task như thế nào?
7. Vì sao không nên dùng “ranking phải lên top 3” làm tiêu chí nghiệm thu kỹ thuật?
8. Người phụ trách (DRI) khác contributor và reviewer ra sao?
9. Impact, confidence, effort, risk và dependency được dùng thế nào khi ưu tiên?
10. Vì sao công thức priority score chỉ là công cụ nội bộ?
11. Khi nào nên tạo task điều tra thay vì task sửa lỗi?
12. Làm thế nào chọn mẫu URL đại diện cho một template?
13. Một recommendation card cần có những trường nào?
14. Vì sao cần baseline trước khi triển khai?
15. Output và outcome khác nhau thế nào?
16. Làm thế nào xử lý bất đồng hoặc quyết định defer?
17. Khi nào có thể đóng implementation và chuyển sang monitoring?
18. Vì sao cần người nghiệm thu độc lập cho thay đổi rủi ro cao?
19. Làm thế nào chuyển nhiều phát hiện cùng root cause thành backlog dễ quản lý?
20. Một báo cáo audit tốt giúp stakeholder ra quyết định gì?

Người học đạt yêu cầu khi có thể chuyển một phát hiện SEO thành recommendation card có bằng chứng, hành động, phạm vi, acceptance criteria, owner, priority và kế hoạch xác minh sau triển khai.

## 27. Nguyên tắc áp dụng vào kiểm toán SEO

Mỗi khuyến nghị phải bắt đầu từ một phát hiện có thể kiểm chứng. Ghi nguồn dữ liệu, ngày thu thập, bộ lọc, URL mẫu, phạm vi và giới hạn. Phân biệt điều đã quan sát với nguyên nhân đã xác nhận hoặc giả thuyết. Nếu chưa đủ bằng chứng, tạo bước điều tra với dữ liệu và điều kiện kết thúc rõ ràng.

Viết hành động bằng động từ cụ thể, chỉ rõ template/URL/nhóm nội dung và trạng thái mong muốn. Đặt acceptance criteria có thể đo hoặc kiểm tra, bao gồm phạm vi nghiệm thu, ngoại lệ và bằng chứng cần lưu. Không dùng thứ hạng hoặc việc Google index trong một thời hạn cố định làm điều kiện nghiệm thu duy nhất vì đó không hoàn toàn nằm trong quyền kiểm soát của đội triển khai.

Chỉ định một owner chịu trách nhiệm điều phối, thêm contributors và reviewer khi cần. Đánh giá impact, confidence, effort, risk và dependency trước khi xếp ưu tiên; mọi công thức score chỉ là cách hỗ trợ quyết định nội bộ. Chuyển đề xuất thành backlog có trạng thái và mốc kiểm tra. Sau release, xác minh production, lưu bằng chứng nghiệm thu và theo dõi outcome theo baseline. Ghi rõ kết quả thực tế, giới hạn đo lường và quyết định tiếp theo để báo cáo audit trở thành kế hoạch cải thiện có trách nhiệm.

## 28. Tài liệu tham khảo

- Google Search Central, [SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide): các nguyên tắc nền tảng về khả năng khám phá, nội dung, liên kết và trải nghiệm tìm kiếm.
- Google Search Central, [Creating helpful, reliable, people-first content](https://developers.google.com/search/docs/fundamentals/creating-helpful-content): đánh giá nội dung hữu ích, đáng tin cậy và định hướng người dùng.
- Google Search Central, [Understanding page experience in Google Search results](https://developers.google.com/search/docs/appearance/page-experience): cách hiểu trải nghiệm trang và vai trò của các tín hiệu trải nghiệm.
- Google Search Central, [Core Web Vitals report](https://developers.google.com/search/docs/monitor-debug/core-web-vitals): cách sử dụng dữ liệu Core Web Vitals trong Search Console và phân biệt dữ liệu field.
- Google Search Console Help, [Performance report](https://support.google.com/webmasters/answer/7576553): clicks, impressions, CTR, position, dimension và bộ lọc của báo cáo hiệu suất.
- Google Search Console Help, [Page indexing report](https://support.google.com/webmasters/answer/7440203): trạng thái index và cách điều tra vấn đề URL.
- Google Search Central, [How to specify a canonical URL with rel="canonical" and other methods](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): cách khai báo canonical và các tín hiệu hợp nhất URL.
- Google Search Central, [Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): cấu trúc, phạm vi và cách quản lý sitemap.
- Google Search Central, [Debugging drops in Google Search traffic](https://developers.google.com/search/docs/monitor-debug/debugging-search-traffic-drops): phương pháp điều tra biến động hiệu suất Search.
