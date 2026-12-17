## Hiểu độ trễ, mức tổng hợp và giới hạn dữ liệu trong báo cáo

Google Search Console là nguồn quan trọng để đo cách website xuất hiện và nhận tương tác từ Google Search, Discover và Google News. Tuy nhiên, số liệu trong báo cáo không phải bản ghi thô của mọi lượt tìm kiếm. Trước khi được hiển thị, dữ liệu được xử lý, gộp theo property hoặc URL, lọc để bảo vệ quyền riêng tư và giới hạn theo khả năng lưu trữ, truy vấn và hiển thị.

Vì vậy, tổng clicks trên biểu đồ có thể khác tổng các dòng trong bảng; danh sách query có thể không chứa mọi cụm từ người dùng đã tìm; dữ liệu mới nhất có thể thay đổi sau vài giờ; ngày báo cáo có thể lệch một ngày so với hệ thống analytics; và số liệu theo URL có thể được ghi nhận ở canonical URL thay vì URL người dùng thực sự mở. Những khác biệt này không nhất thiết là lỗi.

Bài học này giải thích cách Search Console thu thập và trình bày dữ liệu hiệu suất, định nghĩa clicks, impressions, CTR và average position, phân biệt tổng hợp theo property với theo page, hiểu dữ liệu sơ bộ và độ trễ, đọc đúng múi giờ, nhận diện truy vấn ẩn danh, giới hạn dòng và các trường hợp bị lược bỏ, phân biệt báo cáo giao diện với API và BigQuery, cũng như đối chiếu Search Console với GA4. Bài còn hướng dẫn điều tra chênh lệch và biến động số liệu, sử dụng Data Anomalies, đọc các báo cáo AI Search mới và thiết kế quy trình lưu trữ để dữ liệu có thể so sánh qua thời gian.

## 1. Vì sao phải hiểu giới hạn trước khi phân tích?

Một báo cáo có thể hiển thị tổng số clicks chính xác theo cách Google định nghĩa, nhưng bảng query bên dưới chỉ liệt kê một phần truy vấn. Biểu đồ có thể dùng cách tổng hợp khác bảng. Một ngày gần nhất có thể còn thiếu dữ liệu. Một page có nhiều URL trùng lặp có thể được gán dữ liệu về một canonical URL. Nếu không hiểu những quy tắc này, người phân tích dễ:

- Kết luận dữ liệu bị mất khi thực tế bảng và biểu đồ dùng cách tổng hợp khác nhau.
- Cho rằng một query không xuất hiện nghĩa là không có ai tìm query đó.
- So sánh hai ngày không cùng múi giờ.
- Nhầm số clicks trong Search Console với số sessions trong GA4.
- Cộng các dòng page hoặc query rồi mong đợi bằng tổng chart.
- Kết luận traffic giảm do SEO trong khi Google đang sửa lỗi ghi nhận dữ liệu.
- Dùng một tập dữ liệu bị cắt cụt để đưa ra kết luận cho toàn website.

Mục tiêu không phải tìm cách ép mọi báo cáo có cùng một con số. Mục tiêu là hiểu mỗi con số đại diện cho phạm vi nào, được gộp theo cách nào và còn thiếu điều gì.

## 2. Search Console đang đo điều gì?

Performance reports ghi nhận cách nội dung của property xuất hiện và nhận tương tác trong các bề mặt tìm kiếm của Google. Tùy báo cáo, dữ liệu có thể đến từ:

- Google Search, bao gồm kết quả web, hình ảnh, video và các loại kết quả được hỗ trợ.
- Google Discover.
- Google News.
- Các báo cáo riêng cho tính năng Generative AI trong Search hoặc Discover.

Search Console không phải hệ thống analytics ghi lại toàn bộ hành vi sau khi người dùng vào website. Nó không cho biết đầy đủ thời gian trên trang, mọi hành động trong phiên, đơn hàng hay doanh thu. Các chỉ số sau click cần được đo bằng analytics, CRM hoặc hệ thống giao dịch.

### 2.1. Property là phạm vi dữ liệu

Một Search Console property có thể là:

- Domain property, bao gồm các protocol và subdomain thuộc domain đã xác minh.
- URL-prefix property, chỉ bao gồm URL khớp với prefix đã xác minh.
- Platform property được hỗ trợ cho một số nền tảng nội dung.

Khi so sánh báo cáo, phải bảo đảm đang xem cùng property hoặc hiểu rõ phạm vi khác nhau. Tổng số của một URL-prefix property không nhất thiết bằng tổng của domain property.

### 2.2. Báo cáo không phải log từng sự kiện

Search Console trình bày số liệu đã được xử lý và nhóm theo các dimension như query, page, country, device, date hoặc search appearance. Một dòng trong bảng là một nhóm dữ liệu theo các dimension đang chọn, không phải một bản ghi cho từng người dùng hoặc từng lần hiển thị.

## 3. Bốn chỉ số hiệu suất cơ bản

| Chỉ số | Ý nghĩa | Cách tính hoặc diễn giải |
|---|---|---|
| Clicks | Số lần người dùng nhấp từ bề mặt Google đến nội dung của property | Tổng số clicks theo quy tắc của loại kết quả |
| Impressions | Số lần nội dung được tính là đã xuất hiện hoặc có khả năng được nhìn thấy | Quy tắc cụ thể phụ thuộc loại kết quả |
| CTR | Tỷ lệ clicks trên impressions | Clicks / Impressions |
| Average position | Vị trí trung bình của kết quả cao nhất thuộc property hoặc page | Trung bình vị trí cao nhất trên các impressions được ghi nhận |

CTR thường được hiển thị dưới dạng phần trăm. Ví dụ, 120 clicks trên 4.000 impressions tương đương CTR 3%.

Không phải mọi báo cáo đều có đủ bốn chỉ số. Google Discover và Google News không có average position theo cách của kết quả Search thông thường. Báo cáo Generative AI cũng không có position.

## 4. Clicks: một click không đồng nghĩa một session

Click trong Search Console được ghi nhận khi người dùng nhấp vào liên kết dẫn từ Google đến nội dung. Cách đếm phụ thuộc loại kết quả và cách tổng hợp:

- Nếu người dùng nhấp một kết quả, quay lại rồi nhấp một URL khác cùng property, cách tổng hợp theo property có thể tính một click cho property.
- Nếu bảng được tổng hợp theo page, các URL khác nhau có thể được tính thành các clicks riêng.
- Một click có thể không tạo session trong GA4 nếu trang không tải được, thẻ đo lường không chạy hoặc người dùng rời đi trước khi analytics ghi nhận.
- Một session trong GA4 có thể chứa nhiều page views hoặc nhiều tương tác mà không tương ứng một-một với clicks trong Search Console.

Vì vậy, không dùng chênh lệch giữa clicks và sessions như bằng chứng duy nhất cho lỗi tracking.

## 5. Impressions: xuất hiện không phải lúc nào cũng có nghĩa người dùng đã nhìn thấy

Impression là lần một liên kết hoặc nội dung của website được tính là xuất hiện trong Google Search, Discover hoặc News. Quy tắc nhìn thấy thay đổi theo loại phần tử:

- Với kết quả tìm kiếm thông thường, một kết quả có thể được tính khi nó nằm trong tập kết quả hiện tại, dù người dùng chưa cuộn đến vị trí đó.
- Với carousel hoặc thành phần có thể mở rộng độc lập, người dùng thường phải cuộn đến hoặc mở phần tử để impression được ghi nhận.
- Với trải nghiệm cuộn liên tục như một số kết quả hình ảnh hoặc thẻ Discover, nội dung thường phải được cuộn vào vùng nhìn thấy.
- Cuộn ra rồi quay lại trong cùng truy vấn hoặc phiên không nhất thiết tạo thêm impression.

Do đó, impressions không phải số lần nội dung chắc chắn được người dùng đọc. Đây là chỉ số về mức độ xuất hiện theo định nghĩa của Google.

## 6. CTR phụ thuộc cả nội dung lẫn bối cảnh kết quả

CTR = clicks / impressions.

CTR có thể thay đổi do:

- Vị trí hiển thị của kết quả.
- Ý định và mức độ cụ thể của query.
- Title, snippet và nội dung người dùng kỳ vọng.
- Thiết bị, quốc gia, ngôn ngữ và thời điểm.
- Các tính năng khác trên SERP như quảng cáo, hình ảnh, video, AI Overviews hoặc kết quả phong phú.
- Một property có nhiều URL xuất hiện cho cùng query.

Không so sánh CTR của hai nhóm khác nhau mà không xem xét khác biệt về query mix, thiết bị, quốc gia, vị trí và search appearance. Một trang có CTR thấp không tự động có title kém; có thể trang đang hiển thị cho nhiều query rộng hoặc có mức hiển thị thấp hơn.

## 7. Average position không phải thứ hạng cố định

Average position là trung bình vị trí cao nhất mà property hoặc page chiếm trong các lần xuất hiện được ghi nhận. Nó không phải vị trí cố định của một từ khóa khi người làm SEO tự tìm kiếm.

Ví dụ:

- Với query A, website xuất hiện ở các vị trí 2, 4 và 7; vị trí được tính cho property là 2.
- Với query B, website xuất hiện ở các vị trí 3, 5 và 8; vị trí được tính cho property là 3.
- Trung bình của hai lần xuất hiện là 2,5.

Vị trí còn phụ thuộc quốc gia, thiết bị, thời điểm, lịch sử tìm kiếm, loại phần tử trên SERP và nhiều yếu tố khác. Một lần tìm kiếm thủ công không nhất thiết khớp với average position trong Search Console.

### 7.1. Vì sao không nên chỉ tối ưu theo position?

Average position có thể cải thiện trong khi clicks giảm nếu query mix thay đổi hoặc impressions giảm. Ngược lại, clicks có thể tăng dù average position thay đổi ít nhờ impressions tăng.

Khi đánh giá hiệu quả, ưu tiên xem đồng thời clicks, impressions, CTR và bối cảnh query/page. Dùng position để phát hiện xu hướng hoặc biến động, không xem đó là chỉ số duy nhất thể hiện thành công SEO.

## 8. Tổng hợp theo property và tổng hợp theo page

Đây là một trong những nguyên nhân phổ biến nhất khiến chart và table không khớp.

**Tổng hợp theo property:** tất cả kết quả của cùng property cho một query được tính chung. Nếu property xuất hiện nhiều lần trên cùng trang kết quả, impressions có thể chỉ được tính một lần cho property; position là vị trí cao nhất của property.

**Tổng hợp theo page:** từng URL riêng biệt được tính riêng. Nếu ba URL của cùng website cùng xuất hiện, mỗi URL có thể có impression và position riêng.

| Tình huống | Theo property | Theo page |
|---|---|---|
| Một query hiển thị ba URL của cùng site | Một impression cho property | Một impression cho mỗi URL |
| Người dùng nhấp hai URL khác nhau cùng site | Có thể tính một click cho property | Có thể tính hai clicks cho hai page |
| Position | Vị trí cao nhất của property | Vị trí cao nhất của từng URL |
| CTR | Tính trên số liệu đã gộp property | Tính riêng từng page |

Ví dụ, một trang kết quả hiển thị ba URL của cùng website ở vị trí 1, 2 và 3. Khi tổng hợp theo property, website được tính một impression và position 1. Khi tổng hợp theo page, ba URL được tính ba impressions riêng và có position tương ứng. Vì vậy, CTR và average position tổng hợp theo property thường cao hơn khi nhiều URL của cùng website cùng xuất hiện.

## 9. Chart và table có thể dùng mức tổng hợp khác nhau

Trong Performance report Search results:

- Chart thường hiển thị tổng theo property.
- Table nhóm theo dimension đang chọn.
- Các dimension Queries, Countries, Devices và Dates thường được tổng hợp theo property.
- Dimension Pages và Search appearance được tổng hợp theo page trong table.
- Biểu đồ vẫn có thể dùng tổng hợp theo property trong khi table đang ở mức page.

Do đó, không nên cộng toàn bộ dòng trong table Pages rồi mặc định kết quả phải bằng tổng clicks hoặc impressions trên chart.

Khi thêm page filter hoặc Search appearance filter, chart và table có thể dùng cách tổng hợp khác nhau. Vì vậy, tổng clicks và impressions trên chart có thể tăng hoặc trong một số trường hợp hiếm có thể giảm so với trước khi thêm filter. Đây là lý do cần ghi lại filter đang dùng và kiểm tra aggregation trước khi so sánh.

### 9.1. Ví dụ chênh lệch

Giả sử một query hiển thị hai URL của cùng website. Chart theo property có thể ghi một impression, còn table Pages ghi một impression cho mỗi URL. Tổng table theo page có thể cao hơn chart dù cả hai đều đúng theo quy tắc tương ứng.

Khi thấy chênh lệch, trước hết hãy kiểm tra dimension và cách aggregation, sau đó mới tìm nguyên nhân dữ liệu khác.

## 10. Canonical URL ảnh hưởng cách gán dữ liệu

Page dimension thường nhóm theo URL cuối cùng được liên kết trong kết quả sau redirect. Phần lớn performance data được gán cho canonical URL mà Google chọn, không nhất thiết là URL trùng lặp người dùng nhìn thấy hoặc URL ban đầu.

Ví dụ:

- URL A và URL B có nội dung tương đương.
- Google chọn URL A làm canonical.
- Người dùng nhấp kết quả có URL B.
- Performance data có thể được gán về URL A.

Điều này giải thích vì sao URL được ghi trong Search Console có thể khác landing page trong GA4. Khi cần xác minh canonical, dùng URL Inspection và kiểm tra URL Google-selected canonical.

Không nên cộng dữ liệu của URL trùng lặp như thể chúng là các trang độc lập nếu Google đang hợp nhất chúng về một canonical.

## 11. Độ trễ dữ liệu: dữ liệu mới chưa chắc đã hoàn tất

Dữ liệu Performance cần thời gian để được thu thập và xử lý. Tài liệu Search Analytics API cho biết dữ liệu thường có sau khoảng 2–3 ngày. Tuy nhiên, Search Console cũng có chế độ xem 24 giờ để theo dõi dữ liệu gần thời gian thực hơn, với độ trễ chỉ vài giờ.

Cần phân biệt:

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Finalized | Dữ liệu đã hoàn tất xử lý | Phù hợp báo cáo định kỳ và so sánh ổn định |
| Preliminary | Dữ liệu mới đang được xử lý, còn có thể thay đổi | Dùng theo dõi sớm, chưa chốt kết luận |
| Hourly preliminary | Dữ liệu theo giờ mới nhất, có thể còn thiếu | Theo dõi sự kiện gần đây, cần đọc metadata trạng thái |

Một con số thấp trong ngày hôm nay không nhất thiết phản ánh sụt giảm thật. Có thể dữ liệu của ngày đó chưa được ghi nhận đầy đủ.

## 12. Dữ liệu sơ bộ được đánh dấu như thế nào?

Trong biểu đồ, điểm dữ liệu sơ bộ được thể hiện bằng đường chấm. Dữ liệu này có thể thay đổi trong vài giờ tiếp theo khi Google tiếp tục thu thập và xử lý.

Thông thường:

- Báo cáo hiển thị các ngày hoàn chỉnh theo mặc định.
- Ngày hiện tại hoặc ngày gần nhất có thể là dữ liệu sơ bộ.
- Muốn xem dữ liệu một ngày chưa hoàn tất, người dùng phải chọn khoảng ngày phù hợp.
- Ngày cập nhật gần nhất trong báo cáo là ngày gần nhất có dữ liệu, không bảo đảm mọi dimension của ngày đó đã hoàn tất.

Khi chụp số liệu để báo cáo lãnh đạo, hãy ghi ngày trích xuất và đánh dấu rõ phần nào còn preliminary.

## 13. Chế độ 24 giờ và dữ liệu theo giờ

Chế độ 24 giờ cho phép xem 24 giờ gần nhất theo độ phân giải từng giờ trong các báo cáo Performance được hỗ trợ. Nó hữu ích để:

- Theo dõi nội dung mới xuất bản.
- Quan sát một chiến dịch hoặc sự kiện vừa diễn ra.
- Nhận biết sớm thay đổi lớn về clicks và impressions.
- So sánh hiệu suất gần đây giữa page, query, country hoặc device khi dimension được hỗ trợ.

Dữ liệu trong chế độ này có độ trễ vài giờ và có thể còn sơ bộ. Biểu đồ dùng đường chấm để thể hiện phần dữ liệu đang được xử lý. Chế độ 24 giờ dùng múi giờ địa phương của trình duyệt và có độ phân giải theo giờ; bảng dimension Dates không khả dụng trong chế độ này.

Không dùng dữ liệu 24 giờ chưa hoàn tất để so sánh chính thức với một ngày lịch sử đã hoàn tất.

## 14. Múi giờ: Pacific Time và giờ địa phương

Đây là nguyên nhân dễ gây lệch ngày khi đối chiếu Search Console với GA4 hoặc hệ thống nội bộ tại Việt Nam.

| Chế độ báo cáo | Múi giờ |
|---|---|
| Daily, weekly, monthly và các chế độ thông thường | Pacific Time (PT) |
| 24-hour view | Múi giờ địa phương theo cài đặt trình duyệt |
| Search Analytics API startDate/endDate | Pacific Time |

Pacific Time thay đổi giữa giờ chuẩn và giờ mùa hè. Vì vậy, ngày báo cáo không thể quy đổi bằng một độ lệch UTC cố định quanh năm.

Ví dụ, một sự kiện xảy ra vào buổi sáng theo giờ Việt Nam có thể thuộc ngày lịch trước đó theo Pacific Time. Khi so sánh ngày với GA4, cần đưa hai hệ thống về cùng múi giờ hoặc so sánh theo khoảng thời gian đủ dài để giảm sai lệch biên ngày.

## 15. Weekly, monthly và khoảng thời gian chưa trọn vẹn

Search Console có thể tổng hợp theo giờ, ngày, tuần hoặc tháng tùy báo cáo và chế độ xem:

- Tuần chạy từ Chủ nhật đến thứ Bảy.
- Tháng được tính theo tháng lịch.
- Nếu khoảng ngày bắt đầu hoặc kết thúc giữa tuần/tháng, điểm đầu hoặc cuối có thể là một tuần/tháng chưa trọn vẹn.
- Weekly và monthly giúp làm mượt biến động hằng ngày do cuối tuần, ngày lễ hoặc mùa vụ.

Khi so sánh hai kỳ, bảo đảm cả hai kỳ có cùng độ dài và cùng mức hoàn chỉnh. Không so sánh một tuần đủ bảy ngày với một tuần mới có ba ngày rồi kết luận hiệu suất giảm.

## 16. Query ẩn danh và giới hạn bảo vệ quyền riêng tư

Google không hiển thị một số truy vấn có lượng tìm kiếm thấp để bảo vệ quyền riêng tư. Những truy vấn này được gọi là anonymized queries.

Điểm quan trọng:

- Query ẩn danh không xuất hiện trong bảng Queries.
- Chúng vẫn có thể được tính trong tổng chart.
- Khi áp dụng query filter, các query ẩn danh không được bao gồm trong kết quả lọc.
- API và bulk export không thể cung cấp nội dung query đã được ẩn danh.

Vì vậy, tổng clicks hoặc impressions từ chart có thể lớn hơn tổng các query nhìn thấy trong bảng. Đây là giới hạn có chủ đích, không phải lỗi export.

Khi dùng bộ lọc kiểu “match” và “does not match”, hai nhóm kết quả cũng không nhất thiết cộng lại bằng tổng chưa lọc. Query ẩn danh và các dòng bị lược do giới hạn dữ liệu có thể không xuất hiện trong một hoặc cả hai nhóm.

### 16.1. Không thể khôi phục query ẩn danh bằng cách đổi công cụ

API, export CSV, Google Sheets và BigQuery không phải cách để lấy lại các cụm từ đã bị ẩn danh vì quyền riêng tư. Bulk export cung cấp nhiều dữ liệu hiệu suất hơn nhưng vẫn loại bỏ anonymized queries.

Khi báo cáo cơ cấu query, hãy ghi rõ đó là các query được hiển thị, không phải toàn bộ truy vấn dẫn đến website.

## 17. Giới hạn số dòng trong bảng và file export

Search Console giới hạn số dòng được hiển thị trong nhiều bảng Performance:

- Bảng trong giao diện có thể hiển thị tối đa 1.000 dòng.
- Các dòng hiển thị là những ví dụ đại diện được chọn theo mức độ quan trọng của dữ liệu.
- Các query hoặc page dài đuôi có thể không xuất hiện.
- Tổng số trên chart vẫn bao gồm dữ liệu bị lược khỏi table.
- Export trực tiếp từ báo cáo bị giới hạn theo dữ liệu đang hiển thị, thường tối đa 1.000 dòng đại diện.

Vì vậy, file CSV có 1.000 dòng không có nghĩa website chỉ có 1.000 query hoặc 1.000 URL nhận impressions. Tổng trong chart không bị giới hạn theo số dòng table.

## 18. Search Analytics API cũng có giới hạn

API phù hợp để tự động hóa và truy vấn theo nhiều dimension hơn, nhưng không phải kho dữ liệu không giới hạn.

Các giới hạn quan trọng:

- API không bảo đảm trả về mọi dòng; hệ thống có thể trả về các dòng quan trọng nhất.
- Tối đa 50.000 dòng dữ liệu mỗi ngày cho mỗi search type và property.
- Một request có thể yêu cầu tối đa 25.000 dòng; cần phân trang bằng startRow nếu có nhiều dòng.
- Kết quả thường được sắp theo clicks giảm dần; các dòng có clicks bằng nhau có thể có thứ tự không cố định.
- Kết hợp page và/hoặc query với nhiều dimension có thể khiến một phần dữ liệu bị loại để giới hạn chi phí tính toán.
- API có quota theo tải và tốc độ truy vấn.

Nếu cần số tổng hợp đầy đủ hơn, hãy chọn aggregation và dimension phù hợp thay vì luôn thêm mọi dimension vào cùng một request.

### 18.1. Chi tiết hơn có thể đồng nghĩa với mất một phần dữ liệu

Ví dụ, truy vấn theo country và device có thể trả về số tổng hợp đầy đủ hơn so với truy vấn theo page, query, country và device cùng lúc. Khi thêm page và query, số nhóm tăng rất nhanh; hệ thống có thể bỏ một số dòng để hoàn thành truy vấn trong giới hạn tài nguyên.

Không diễn giải kết quả của một request nhiều dimension như danh sách đầy đủ mọi tổ hợp có thể có.

## 19. Search Appearance cần quy trình truy vấn riêng khi dùng API

Search appearance là loại tính năng hoặc định dạng kết quả tìm kiếm, ví dụ một số rich result, merchant listing hoặc video result.

Trong Search Analytics API, để phân tích theo search appearance:

1. Chạy truy vấn với searchAppearance là dimension duy nhất để tìm các loại xuất hiện có dữ liệu.
2. Chọn một loại cụ thể.
3. Chạy truy vấn thứ hai, lọc theo loại đó và thêm các dimension cần thiết như page, country hoặc device.
4. Lặp lại cho các loại appearance khác.

Không nên giả định có thể đưa searchAppearance cùng mọi dimension vào một request duy nhất và luôn nhận được dữ liệu đầy đủ.

### 19.1. Click được gán cho URL, không phải tổ hợp URL và feature

Khi lọc theo Search appearance, không bảo đảm mọi click của một URL đều là click trực tiếp vào phần tử có feature được lọc. Click được gán cho URL; báo cáo có thể cho biết người dùng đã thấy URL đó cùng feature trong cùng tập kết quả nơi họ click một liên kết đến URL đó.

Vì vậy, số clicks sau khi lọc appearance không nhất thiết là số lần nhấp trực tiếp vào riêng rich result đó.

## 20. Dữ liệu page được gán về URL cuối và canonical

Page dimension thường dùng URL cuối cùng mà kết quả tìm kiếm liên kết đến sau redirect. Hầu hết dữ liệu hiệu suất được gán cho canonical URL.

Điều này tạo ra một số khác biệt:

- URL có redirect có thể được báo cáo dưới URL cuối.
- URL trùng lặp có thể được gộp về canonical.
- GA4 có thể ghi nhận landing page khác do redirect hoặc URL mà trình duyệt thực sự tải.
- Dữ liệu Search Console không nhất thiết phản ánh từng URL thô trong sitemap.

Khi phân tích URL, hãy dùng URL Inspection để xác minh canonical do Google chọn và kiểm tra redirect chain.

## 21. Các dimension và bộ lọc không có nghĩa giống nhau

Performance report có thể nhóm hoặc lọc theo:

| Dimension | Ý nghĩa |
|---|---|
| Queries | Cụm từ tìm kiếm dẫn đến website, trong phạm vi được hiển thị |
| Pages | URL cuối/canonical được gán dữ liệu |
| Countries | Quốc gia nơi truy vấn tìm kiếm phát sinh |
| Devices | Desktop, mobile hoặc tablet |
| Search appearance | Loại kết quả hoặc tính năng hiển thị |
| Dates | Ngày, tuần hoặc tháng theo quy tắc báo cáo |

Khi thêm filter, tập dữ liệu được thu hẹp. Một báo cáo lọc theo page, country và device không còn đại diện cho toàn bộ property. Hãy lưu filter hiện hành khi xuất dữ liệu hoặc chia sẻ báo cáo.

## 22. Phân biệt Web, Image, Video, News, Discover và Multimodal

Không phải mọi lượt truy cập từ Google đều nằm trong cùng một Performance report.

| Search type/report | Phạm vi |
|---|---|
| Web | Kết quả web trên tab All; có thể bao gồm kết quả văn bản và một số trải nghiệm web khác |
| Image | Kết quả trên Google Images |
| Video | Kết quả tìm kiếm video |
| News | Kết quả trên tab News của Google Search |
| Google News | Nội dung trên news.google.com và ứng dụng Google News |
| Discover | Nội dung được đề xuất trong Google Discover |
| Web multimodal | Tìm kiếm bằng hình ảnh qua Google Lens, Circle to Search hoặc tải ảnh lên Google Search |

News trong tab Search và Google News là hai phạm vi khác nhau. Discover cũng có báo cáo riêng, không nên cộng trực tiếp vào Web Search nếu chưa thống nhất mục tiêu và quy tắc đo.

### 22.1. Query dimension không khả dụng cho Web multimodal

Tìm kiếm multimodal chủ yếu bắt đầu từ hình ảnh thay vì chuỗi văn bản. Vì vậy, không có query text cụ thể để hiển thị như trong truy vấn văn bản thông thường; dimension Queries không khả dụng cho loại dữ liệu này.

Nếu báo cáo multimodal không có bảng query, đó là giới hạn theo bản chất dữ liệu chứ không phải lỗi.

## 23. Branded và non-branded queries cũng có điều kiện

Bộ lọc branded/non-branded giúp tách các truy vấn có chứa thương hiệu khỏi các truy vấn không chứa thương hiệu. Tuy nhiên:

- Không phải property nào cũng đủ dữ liệu để bộ lọc khả dụng.
- Một số truy vấn có thể được phân loại chưa chính xác.
- Đây là cách phân loại phục vụ phân tích, không phải tín hiệu xếp hạng.
- Từ ngày 5/12/2026, Google ghi nhận thay đổi độ chính xác trong phân loại branded queries; clicks và impressions của nhóm branded có thể giảm từ ngày này dù Search không thay đổi.

Khi phân tích chuỗi thời gian branded, cần kiểm tra Data Anomalies và ghi chú mốc thay đổi phân loại trước khi kết luận chiến dịch thương hiệu hoặc nhu cầu tìm kiếm đã giảm.

## 24. Báo cáo Generative AI có phạm vi riêng

Search Console hiện có báo cáo hiệu suất cho một số tính năng Generative AI trong Google Search, gồm AI Overviews và AI Mode; Discover cũng có báo cáo riêng.

Các báo cáo này giúp theo dõi clicks, impressions và CTR từ những tính năng được hỗ trợ. Tuy nhiên, chúng có giới hạn riêng:

- Không cung cấp average position như kết quả Search thông thường.
- Không cung cấp query-level breakdown trong báo cáo Generative AI.
- Dữ liệu không bao gồm các thử nghiệm Search Labs đang phát triển hoặc ứng dụng Gemini và sản phẩm Google ngoài Search.
- Báo cáo chỉ xuất hiện khi property đủ điều kiện và có đủ impressions theo tiêu chí của Google.
- Dữ liệu lịch sử Generative AI bắt đầu từ ngày 18/5/2026.

Với Search Console Insights, một số truy vấn dài và hiếm trong AI Search có thể được gom thành query groups theo ngữ nghĩa thay vì hiển thị prompt riêng. Impression share được trình bày theo dải phần trăm, không phải danh sách prompt của từng người dùng.

### 24.1. API cho Generative AI

Search Analytics API hỗ trợ scope generativeAi cho các loại dữ liệu được hỗ trợ như Web, Web multimodal và Discover. Scope này trả về clicks, impressions và CTR. Nó không cung cấp query-level breakdown hoặc average position.

Từ tháng 11/2026, API cũng hỗ trợ brandedClassification, webMultimodal và filterLists cho nhiều quốc gia hoặc thiết bị trong một request. Khi xây dashboard, phải ghi rõ loại dữ liệu và scope được truy vấn để không cộng lẫn dữ liệu AI với dữ liệu Search tổng thể.

## 25. Vì sao Search Console và GA4 không khớp?

Search Console và GA4 đo các giai đoạn khác nhau:

| Search Console | GA4 |
|---|---|
| Click từ Google đến website | Session và sự kiện được analytics ghi nhận |
| Impressions trên bề mặt Google | Không đo impressions trên SERP |
| Query và vị trí trung bình | Landing page, session source/medium và hành vi sau click |
| Gán dữ liệu theo property/page/canonical | Ghi nhận URL và session theo cơ chế analytics |
| Dữ liệu xử lý theo quy tắc Search Console | Dữ liệu phụ thuộc tag, consent, JavaScript và cấu hình GA4 |

Các nguyên nhân chênh lệch thường gặp:

- Click không tạo session vì trang không tải hoặc thẻ analytics không chạy.
- Người dùng rời trang trước khi sự kiện analytics được gửi.
- Trình duyệt, consent mode, ad blocker hoặc chính sách riêng tư làm thay đổi khả năng ghi nhận.
- Search Console và GA4 dùng múi giờ khác nhau.
- Click được gán về canonical URL trong Search Console, trong khi GA4 ghi landing URL thực tế.
- Một click có thể không tương đương một session; một session có thể chứa nhiều lần xem trang.
- Search Console lọc và xử lý dữ liệu theo mục tiêu báo cáo tìm kiếm, còn GA4 theo hành vi đo lường trên website.

Không đặt mục tiêu buộc hai hệ thống có số liệu bằng nhau. Hãy dùng Search Console để phân tích xuất hiện và tương tác trên Google; dùng GA4 để phân tích hành vi sau khi truy cập.

## 26. Giới hạn lịch sử dữ liệu

Performance reports trong Search Console giữ dữ liệu tối đa 16 tháng. Nếu cần phân tích dài hơn, chẳng hạn so sánh ba năm, phải chủ động lưu dữ liệu ngoài Search Console.

Các lựa chọn:

- Xuất báo cáo định kỳ để lưu trữ.
- Dùng Search Analytics API để tự động lấy dữ liệu và lưu vào kho dữ liệu.
- Dùng Bulk data export sang BigQuery để nhận dữ liệu hằng ngày và truy vấn ở quy mô lớn.

Không đợi đến khi cần so sánh lịch sử mới bắt đầu lưu. Dữ liệu trước thời gian lưu trữ hiện hành có thể không còn truy xuất được từ Performance report.

Bulk data export không backfill toàn bộ lịch sử trước ngày thiết lập. Lần export đầu tiên có thể diễn ra trong vòng 48 giờ sau khi cấu hình thành công và chỉ bao gồm dữ liệu của ngày export. Nếu cần dữ liệu cũ hơn ngày bắt đầu export, hãy lấy phần lịch sử còn khả dụng bằng Search Console API hoặc báo cáo trước khi dữ liệu vượt quá thời hạn lưu 16 tháng. Dữ liệu cũ hơn mà chưa được lưu ở nơi khác có thể không khôi phục được.

## 27. Export từ giao diện: tiện nhưng không đầy đủ

Export trực tiếp phù hợp với phân tích nhanh hoặc chia sẻ một lát cắt đã lọc. Khi xuất:

- File có thể chứa cả dữ liệu chart và table.
- Table chỉ xuất những dòng mà báo cáo cung cấp, thường tối đa 1.000 dòng đại diện.
- Tổng số trong báo cáo có thể lớn hơn tổng các dòng xuất ra.
- Giá trị hiển thị là dấu gạch ngang hoặc ký hiệu không khả dụng có thể trở thành số 0 trong file tải xuống.
- Bộ lọc và grouping hiện tại được áp dụng vào dữ liệu export.

Khi gửi file cho đồng nghiệp, hãy ghi rõ ngày, property, search type, date range, dimension và filter để người nhận hiểu chính xác phạm vi.

## 28. Khi nào dùng API và khi nào dùng BigQuery?

| Phương thức | Phù hợp với | Giới hạn chính |
|---|---|---|
| Giao diện Search Console | Kiểm tra nhanh, lọc và so sánh thủ công | Table thường tối đa 1.000 dòng |
| Search Analytics API | Dashboard, báo cáo tự động, truy vấn theo dimension | Giới hạn quota, 50.000 dòng/ngày/search type/property, có thể mất dòng khi yêu cầu chi tiết |
| Bulk data export to BigQuery | Website lớn, phân tích lịch sử và kết hợp nhiều nguồn | Không có anonymized queries; cần thiết lập và quản lý BigQuery |

Bulk data export cung cấp dữ liệu hiệu suất có sẵn cho property mà Search Console lưu, ngoại trừ anonymized queries. Tính năng này không chịu giới hạn dòng hằng ngày giống API, nhưng chỉ xuất dữ liệu từ khi được kích hoạt; nó không tự backfill toàn bộ lịch sử trước đó. Các bảng BigQuery cũng không bảo đảm đã được gộp sẵn theo date, URL hoặc query. Khi truy vấn, cần dùng các hàm tổng hợp như SUM hoặc COUNT và nhóm theo đúng khóa để tránh đếm thiếu hoặc đếm trùng.

## 29. Thiết kế quy trình lấy dữ liệu API an toàn

Nếu tự động lấy dữ liệu:

1. Xác định property, search type và khoảng ngày.
2. Dùng truy vấn nhóm theo date để xác định ngày mới nhất đã có dữ liệu.
3. Ưu tiên dữ liệu final cho báo cáo chính thức.
4. Chỉ lấy dataState all hoặc hourly_all khi cần dữ liệu mới và chấp nhận trạng thái sơ bộ.
5. Ghi metadata first_incomplete_date hoặc first_incomplete_hour nếu API trả về.
6. Phân trang bằng startRow, không vượt rowLimit tối đa mỗi request.
7. Chia truy vấn theo ngày và search type để quản lý quota.
8. Không thêm page và query cùng quá nhiều dimension nếu mục tiêu là số tổng hợp đầy đủ.
9. Lưu request parameters, responseAggregationType, thời điểm chạy và trạng thái dữ liệu.
10. Chạy lại các ngày gần nhất để cập nhật dữ liệu có thể thay đổi.

API có dataState final mặc định; all bao gồm dữ liệu mới đang xử lý; hourly_all trả dữ liệu theo giờ và có thể còn thiếu. Khi sử dụng dữ liệu sơ bộ, cần đọc metadata để biết mốc bắt đầu phần chưa hoàn tất.

## 30. Ví dụ: chart có 12.000 clicks nhưng tổng bảng chỉ 10.900

Giả sử một property có:

- Chart: 12.000 clicks.
- Table Queries: tổng các dòng nhìn thấy là 10.900.
- Table Pages: tổng các dòng nhìn thấy là 12.400.

Không nên kết luận ngay có lỗi dữ liệu. Hãy kiểm tra theo thứ tự:

1. Query table có bỏ qua anonymized queries không?
2. Có hơn 1.000 query hoặc page và table đã bị cắt dòng không?
3. Chart và table có dùng aggregation property/page khác nhau không?
4. Có URL trùng lặp được gộp về canonical không?
5. Có filter nào đang áp dụng khiến hai bảng có phạm vi khác nhau không?
6. Dữ liệu gần nhất có đang preliminary không?

Sau khi xác định dimension và filter, mới quyết định có cần export API hoặc BigQuery để phân tích sâu hơn.

## 31. Ví dụ: Search Console clicks giảm nhưng GA4 sessions ổn định

Một website thấy clicks trong Search Console giảm 12% trong khi GA4 organic sessions gần như không đổi.

Các bước kiểm tra:

- Xác nhận cùng property, cùng khoảng ngày và cùng múi giờ.
- Kiểm tra Search Console có preliminary data hoặc data anomaly không.
- So sánh theo page và country để xem thay đổi có tập trung ở một nhóm không.
- Kiểm tra canonical và redirect có làm dữ liệu Search Console gán về URL khác không.
- Kiểm tra GA4 attribution, consent và tag có thay đổi trong kỳ không.
- Kiểm tra liệu session từ Google có tăng hoặc giảm theo quy tắc session khác với click hay không.

Kết luận chỉ nên đưa ra sau khi phân tích phạm vi khác nhau của hai hệ thống. Không sửa tracking hoặc đổi canonical chỉ để hai tổng số bằng nhau.

## 32. Ví dụ: query table mất nhiều dòng sau khi bật filter

Một SEO lọc Queries theo cụm từ thương hiệu và thấy clicks giảm mạnh so với chart chưa lọc.

Điều này có thể xảy ra vì:

- Query filter loại bỏ anonymized queries khỏi cả kết quả lọc.
- Bảng query chỉ hiển thị các dòng được lưu và chọn làm đại diện.
- Bộ lọc branded/non-branded có điều kiện đủ dữ liệu và phân loại riêng.
- Mốc thay đổi phân loại branded query có thể tạo biến động dữ liệu trong báo cáo.

Hãy lưu filter, xem Data Anomalies và so sánh với tổng chart không lọc trước khi kết luận nhận diện thương hiệu hoặc nhu cầu tìm kiếm đã giảm.

## 33. Ví dụ: báo cáo theo page không khớp báo cáo theo property

Một query có ba URL của website cùng xuất hiện. Một người dùng thấy cả ba và nhấp vào hai URL khác nhau.

- Property aggregation có thể tính một impression và một click cho property.
- Page aggregation có thể tính ba impressions, cùng hai clicks phân bổ cho hai URL đã được nhấp.
- Average position theo property dùng vị trí cao nhất của website; theo page dùng vị trí cao nhất của từng URL.

Khi báo cáo tổng thể, dùng property aggregation. Khi phân tích URL cụ thể, dùng page aggregation. Không cộng hai loại số liệu vào cùng một KPI.

## 34. Kiểm tra Data Anomalies trước khi kết luận biến động

Google duy trì trang Data Anomalies để ghi lại những sự kiện có thể làm thay đổi số liệu báo cáo, ví dụ:

- Thay đổi phương pháp tổng hợp.
- Lỗi ghi log.
- Một loại search appearance ngừng xuất hiện.
- Điều chỉnh phân loại query.
- Dữ liệu bị thiếu rồi được khôi phục.

Trang này thường ghi các vấn đề đã biết trong khoảng thời gian gần đây. Trước khi quy một cú giảm bất thường cho website, hãy kiểm tra xem ngày đó có sự cố báo cáo hay thay đổi cách đo hay không.

Ví dụ, ngày 5/12/2026 Google thông báo cải thiện độ chính xác của branded query classification. Từ ngày đó, clicks và impressions khi lọc branded queries có thể giảm. Thay đổi này thuộc cách phân loại trong Search Console và không làm thay đổi kết quả Search.

## 35. Quy trình điều tra một biến động hiệu suất

Khi thấy clicks hoặc impressions tăng/giảm:

1. Xác nhận date range và ngày mới nhất đã hoàn tất.
2. Kiểm tra Data Anomalies.
3. Xác nhận property và search type.
4. So sánh cùng kỳ trước đó hoặc cùng kỳ năm trước.
5. Xem riêng clicks, impressions, CTR và average position.
6. Phân rã theo page, query, country, device và search appearance.
7. Kiểm tra sự khác nhau giữa chart và table do aggregation hoặc row limits.
8. Đối chiếu GA4 để hiểu hành vi sau click, không buộc hai hệ thống khớp tuyệt đối.
9. Xem các thay đổi website, migration, tracking và nội dung trong cùng khoảng thời gian.
10. Ghi giả thuyết, bằng chứng, mức chắc chắn và bước xác minh tiếp theo.

Nếu cả clicks và impressions cùng giảm, có thể có thay đổi về visibility, nhu cầu hoặc phạm vi dữ liệu. Nếu impressions ổn định nhưng clicks giảm, hãy xem CTR, snippet, SERP layout và search intent. Không kết luận nguyên nhân chỉ từ một biểu đồ tổng.

## 36. So sánh theo kỳ phải kiểm soát tính mùa vụ

Khi phân tích dài hạn:

- So sánh tuần với tuần có cùng số ngày và cùng múi giờ.
- So sánh tháng với tháng lịch tương đương.
- Dùng year-over-year để kiểm tra mùa vụ.
- Chọn khoảng thời gian đã hoàn tất.
- Ghi lại thay đổi thuật toán, chiến dịch, migration và sự kiện thị trường.
- Không cộng dữ liệu Search, Discover và News nếu mục tiêu chỉ là organic web search.

Search Console thường cung cấp tối đa 16 tháng trong Performance report. Nếu muốn so sánh nhiều năm, cần dùng dữ liệu đã lưu bằng API hoặc BigQuery.

## 37. Cách ghi chú dữ liệu trong dashboard

Mỗi biểu đồ hoặc bảng xuất ra nên có metadata:

| Trường | Ví dụ |
|---|---|
| Property | Domain property hoặc URL-prefix |
| Report | Search results / Discover / News / Generative AI |
| Search type | Web / Image / Video / News / Web multimodal |
| Scope | Overall hoặc generativeAi nếu dùng API |
| Date range | 01–30/11/2026 |
| Time zone | PT hoặc browser local time |
| Data state | Final / Preliminary / Hourly preliminary |
| Aggregation | By property / By page |
| Dimension | Query / Page / Country / Device |
| Filters | Các filter đang áp dụng |
| Extraction time | Thời điểm export hoặc chạy API |
| Source | UI / API / BigQuery |

Khi dashboard có những metadata này, người đọc có thể giải thích chênh lệch giữa hai lần export mà không cần đoán.

## 38. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| Coi dữ liệu hôm nay là hoàn chỉnh | Dữ liệu mới có thể đang xử lý | Chờ final hoặc ghi rõ preliminary |
| So sánh ngày theo PT với giờ Việt Nam | Ranh giới ngày khác nhau | Chuẩn hóa múi giờ trước khi so sánh |
| Cộng các dòng query để ra tổng clicks | Có query ẩn danh và row truncation | Dùng chart total và nêu rõ phạm vi table |
| Cộng table Pages để đối chiếu chart | Property/page aggregation khác nhau | So sánh cùng aggregation |
| Coi query không có trong bảng là không có tìm kiếm | Query có thể bị ẩn danh hoặc bị lược | Dùng tổng chart và mô tả giới hạn |
| Xem export 1.000 dòng là toàn bộ dữ liệu | Export giao diện bị giới hạn | Dùng API hoặc BigQuery khi cần |
| Thêm mọi dimension vào API request | Truy vấn chi tiết có thể làm mất dòng | Tách truy vấn tổng hợp và truy vấn chi tiết |
| So sánh clicks với GA4 sessions như cùng metric | Hai hệ thống đo hai giai đoạn khác nhau | Đối chiếu xu hướng và nguyên nhân sai khác |
| Xem average position là rank cố định | Đây là trung bình vị trí cao nhất theo impressions | Phân tích cùng query, page, country, device |
| Cộng Search, Discover và News thành một chỉ số | Mỗi bề mặt có cách đếm và ý định khác | Báo cáo riêng theo search type |
| Coi canonical URL luôn là landing URL trong GA4 | Search Console gán theo canonical | Kiểm tra URL Inspection và redirect |
| Bỏ qua Data Anomalies | Có thể nhầm lỗi ghi nhận với lỗi SEO | Kiểm tra anomalies trước kết luận |
| Coi BigQuery có mọi query | Query ẩn danh vẫn bị loại | Ghi rõ giới hạn quyền riêng tư |
| Dùng dữ liệu AI như dữ liệu rank thông thường | Báo cáo AI không có position/query breakdown | Dùng đúng metrics và scope AI |

## 39. Checklist trước khi phát hành báo cáo Search Console

- [ ] Đã xác nhận đúng property và phạm vi domain/URL-prefix.
- [ ] Đã chọn đúng Performance report và search type.
- [ ] Đã kiểm tra ngày cập nhật gần nhất và trạng thái preliminary.
- [ ] Đã thống nhất múi giờ PT hoặc browser local time.
- [ ] Đã chọn cùng date range và granularity khi so sánh.
- [ ] Đã ghi rõ aggregation by property hoặc by page.
- [ ] Đã hiểu chart và table có thể khác nhau.
- [ ] Đã ghi giới hạn 1.000 dòng của table/export.
- [ ] Đã tính đến anonymized queries và query truncation.
- [ ] Đã xem canonical URL và redirect khi phân tích page.
- [ ] Đã kiểm tra Data Anomalies.
- [ ] Đã phân biệt clicks với sessions trong GA4.
- [ ] Đã phân biệt Search, Discover, News và Google News.
- [ ] Đã ghi rõ filter và dimension đang sử dụng.
- [ ] Nếu dùng API, đã ghi rowLimit, startRow, dataState và responseAggregationType.
- [ ] Nếu dùng BigQuery, đã ghi chú anonymized queries bị loại.
- [ ] Nếu dùng Generative AI report, đã ghi scope và giới hạn position/query.
- [ ] Đã lưu bản dữ liệu định kỳ nếu cần lịch sử dài hơn 16 tháng.
- [ ] Đã nêu phạm vi và giới hạn của mọi kết luận.

## 40. Kết luận

Search Console cung cấp dữ liệu hiệu suất rất hữu ích, nhưng mỗi con số cần được đọc trong đúng ngữ cảnh. Dữ liệu gần nhất có thể còn preliminary; ngày báo cáo thường theo Pacific Time; chart và table có thể khác do property/page aggregation; query ẩn danh và giới hạn dòng khiến bảng không chứa toàn bộ dữ liệu; canonical URL ảnh hưởng nơi dữ liệu được ghi nhận; API và export có quota hoặc giới hạn riêng; còn GA4 đo hành vi sau click theo cách khác. Khi phân tích, hãy xác định property, search type, date range, timezone, dimension, filter, aggregation và trạng thái dữ liệu trước khi so sánh. Dùng Data Anomalies để kiểm tra thay đổi trong hệ thống ghi nhận, dùng API hoặc BigQuery khi cần quy mô và lịch sử dài hơn, đồng thời ghi rõ các giới hạn về quyền riêng tư và dữ liệu bị lược. Các báo cáo Generative AI mới cũng cần được phân tích theo clicks, impressions và CTR riêng, không áp dụng máy móc average position hoặc query-level analysis của Search truyền thống. Một báo cáo tốt không chỉ trình bày số liệu; nó giải thích dữ liệu bao phủ điều gì, bỏ sót điều gì và mức độ chắc chắn của kết luận.

## 41. Tài liệu tham khảo chính thức

- Google Search Console Help — Performance report: About the data: https://support.google.com/webmasters/answer/17011364
- Google Search Console Help — Troubleshooting data discrepancies: https://support.google.com/webmasters/answer/17010575
- Google Search Console Help — Dimensions and data groupings: https://support.google.com/webmasters/answer/17011259
- Google Search Console Help — What are impressions, position, and clicks?: https://support.google.com/webmasters/answer/7042828
- Google Search Console Help — Export data directly from a report: https://support.google.com/webmasters/answer/12919797
- Google Search Console Help — Bulk data export to BigQuery: https://support.google.com/webmasters/answer/12918484
- Google Search Console Help — Start a new bulk data export: https://support.google.com/webmasters/answer/12917675
- Google Search Console Help — Query guidelines and sample queries: https://support.google.com/webmasters/answer/12917174
- Google Search Console Help — Data anomalies: https://support.google.com/webmasters/answer/6211453
- Google Search Console API — Search Analytics query: https://developers.google.com/webmaster-tools/v1/searchanalytics/query
- Google Search Console API — Getting your performance data: https://developers.google.com/webmaster-tools/v1/how-tos/all-your-data
- Google Search Central — An improved way to view recent performance data: https://developers.google.com/search/blog/2024/12/recent-data-search-console
- Google Search Central — New filtering and reporting capabilities in Search Analytics API: https://developers.google.com/search/blog/2026/11/search-analytics-api-update
- Google Search Console Help — Generative AI performance report (Search): https://support.google.com/webmasters/answer/16984139
- Google Search Central — Generative AI performance data in the Search Console API: https://developers.google.com/search/blog/2026/12/search-console-api-ai-platforms
