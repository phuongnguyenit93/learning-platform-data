# Chẩn đoán trang mồ côi từ dữ liệu crawl, sitemap và Search Console để chọn cách nối lại

Một trang có thể vẫn tồn tại trên website, được khai báo trong sitemap hoặc từng nhận lượt truy cập từ Google nhưng lại không có liên kết nội bộ nào dẫn đến nó. Người dùng khó tìm thấy trang qua điều hướng thông thường, còn crawler có thể chỉ phát hiện trang qua sitemap, liên kết bên ngoài hoặc dữ liệu lịch sử. Đây là tình huống thường được gọi là trang mồ côi (orphan page).

Trang mồ côi không mặc nhiên là trang xấu. Một landing page chiến dịch, trang tài liệu cũ hoặc trang đích được chia sẻ qua email có thể được tạo có chủ đích mà không nằm trong điều hướng chính. Tuy nhiên, với một trang quan trọng cần được tìm thấy lâu dài, việc thiếu liên kết nội bộ thường cho thấy kiến trúc website chưa kết nối đầy đủ. Trang có thể khó được khám phá, ít nhận được ngữ cảnh từ các trang liên quan và không hỗ trợ tốt hành trình người dùng.

Để chẩn đoán chính xác, cần đối chiếu nhiều nguồn dữ liệu. Crawl cho biết những URL và liên kết mà cấu hình crawler đã khám phá; sitemap cho biết website đang khai báo URL nào cần được xem xét thu thập; Google Search Console (GSC) cho biết Google ghi nhận trạng thái lập chỉ mục, hiệu suất tìm kiếm và một phần dữ liệu liên kết. Không nguồn nào riêng lẻ thể hiện toàn bộ cấu trúc website. Khi hợp nhất chúng, nhóm có thể phát hiện URL không xuất hiện trong crawl, xác minh trang còn giá trị hay không và chọn cách xử lý phù hợp: nối lại bằng liên kết nội bộ, cập nhật, hợp nhất, chuyển hướng hoặc loại bỏ.

Sau bài học, người học có thể:

- Giải thích trang mồ côi và phân biệt trang không có liên kết nội bộ với trang chưa được lập chỉ mục.
- Hiểu giới hạn của dữ liệu crawl, sitemap và Search Console.
- Chuẩn bị và chuẩn hóa danh sách URL từ nhiều nguồn để đối chiếu.
- Phát hiện URL có trong sitemap hoặc GSC nhưng không được crawl khám phá.
- Kiểm tra trạng thái HTTP, canonical, robots, indexability, nội dung và nhu cầu của từng URL.
- Phân loại trang mồ côi theo giá trị người dùng, hiệu quả tìm kiếm và vai trò kinh doanh.
- Chọn cách nối lại bằng breadcrumb, hub, danh mục, liên kết ngữ cảnh hoặc điều hướng phù hợp.
- Quyết định khi nào nên giữ riêng, cập nhật, hợp nhất, chuyển hướng hoặc gỡ trang.
- Đo lường kết quả sau khi sửa và tránh tạo liên kết hàng loạt thiếu ngữ cảnh.

## 1. Trang mồ côi là gì?

Trang mồ côi là URL không có liên kết nội bộ trỏ đến từ các trang khác trong website, theo phạm vi và cách đo mà nhóm sử dụng. Người dùng thường không thể tìm thấy trang qua menu, danh mục, breadcrumb, liên kết trong nội dung hoặc các thành phần điều hướng thông thường.

Trong thực tế SEO, khái niệm này cần được định nghĩa theo dữ liệu crawl. Một crawler chỉ phát hiện được những trang mà nó có thể tiếp cận từ seed URL, liên kết, sitemap hoặc nguồn URL được nhập thêm. Vì vậy, “không có inlink trong báo cáo crawl” có nghĩa là crawler không tìm thấy liên kết nội bộ đến URL trong lần chạy và cấu hình đó. Điều này là bằng chứng để điều tra, chưa phải kết luận tuyệt đối rằng toàn website không có liên kết.

### Phân biệt một số trạng thái dễ nhầm

| Trạng thái | Định nghĩa thực hành | Có phải trang mồ côi không? |
|---|---|---|
| Orphan page | Không có liên kết nội bộ đến từ các trang trong website theo phạm vi kiểm tra. | Có. |
| Trang chưa được crawl | Crawler chưa truy cập URL trong lần chạy. | Chưa đủ bằng chứng; trang có thể có liên kết nhưng crawler chưa đến được. |
| Trang chưa được lập chỉ mục | Google chưa đưa URL vào chỉ mục hoặc URL không phải URL canonical được chọn. | Không nhất thiết. Trang có thể có nhiều liên kết nội bộ nhưng vẫn chưa được index. |
| Trang chỉ có trong sitemap | URL được khai báo trong sitemap nhưng không được crawl khám phá qua liên kết nội bộ. | Có thể là orphan; cần đối chiếu crawl. |
| Trang có backlink nhưng không có inlink nội bộ | Website khác trỏ đến trang, nhưng website sở hữu không có liên kết nội bộ dẫn đến. | Vẫn có thể là orphan. |
| Trang có liên kết từ một trang không thể crawl | Có liên kết trong HTML/JavaScript hoặc trang nguồn bị chặn, lỗi, không nằm trong phạm vi crawl. | Cần kiểm tra khả năng khám phá và giá trị thực tế của liên kết. |

### Orphan không đồng nghĩa với deindexed

Một trang mồ côi vẫn có thể được Google biết đến qua sitemap, backlink, URL từng được crawl hoặc các nguồn khám phá khác. Trang cũng có thể đang có lượt hiển thị và lượt nhấp trong GSC. Ngược lại, một trang có nhiều liên kết nội bộ vẫn có thể không được lập chỉ mục vì `noindex`, canonical, chất lượng nội dung, lỗi truy cập hoặc các lý do khác.

Do đó, không dùng số lượng inlink làm đại diện duy nhất cho trạng thái index. Cần kiểm tra hai câu hỏi riêng:

1. Trang có được kết nối với các trang khác trong website để người dùng và crawler khám phá không?
2. Trang có đủ điều kiện và giá trị để được công cụ tìm kiếm lập chỉ mục không?

### Các dạng trang mồ côi thường gặp

- **Trang bị bỏ quên:** bài viết, trang dịch vụ hoặc trang danh mục còn tồn tại nhưng không còn liên kết từ các trang khác.
- **Trang chiến dịch:** landing page được tạo cho quảng cáo hoặc email, không được đưa vào điều hướng chính.
- **Trang cũ sau khi tái cấu trúc:** URL đổi, danh mục bị xóa hoặc liên kết nội bộ bị gỡ trong lần cập nhật template.
- **Trang sản phẩm/dịch vụ:** sản phẩm còn URL nhưng đã bị loại khỏi danh mục hoặc bộ lọc.
- **Trang nội dung chuyên sâu:** bài viết có giá trị nhưng không được liên kết từ hub hoặc các bài liên quan.
- **Trang phát sinh từ CMS:** URL được tạo tự động, nhưng không có quy tắc liên kết hoặc điều hướng tương ứng.

Không nên nối tất cả các loại trang này trở lại website theo cùng một cách. Trước tiên phải hiểu mục đích và giá trị hiện tại của từng trang.

## 2. Ba nguồn dữ liệu cần đối chiếu

Phát hiện orphan page đáng tin cậy hơn khi kết hợp dữ liệu crawl, sitemap và GSC. Mỗi nguồn trả lời một câu hỏi khác nhau.

| Nguồn | Câu hỏi chính | Dữ liệu có ích | Giới hạn |
|---|---|---|---|
| Crawl website | Crawler có thể khám phá URL nào qua các liên kết trong phạm vi đã cấu hình? | URL, inlink, outlink, depth, mã HTTP, canonical, robots, indexability. | Phụ thuộc seed, cấu hình JavaScript, phạm vi, giới hạn crawl và thời điểm chạy. |
| XML sitemap | Website đang khai báo URL nào muốn công cụ tìm kiếm biết đến? | Danh sách URL, sitemap con, `lastmod` nếu được quản lý chính xác. | Sitemap không chứng minh URL có liên kết nội bộ, được lập chỉ mục hoặc có chất lượng tốt. |
| Google Search Console | Google ghi nhận URL và hiệu suất tìm kiếm ra sao? | Page indexing, URL Inspection, Performance, Links report. | Dữ liệu có độ trễ, giới hạn phạm vi và không phải danh sách đầy đủ mọi URL/liên kết. |

### Dữ liệu crawl

Một lần crawl có thể bắt đầu từ trang chủ và theo các liên kết nội bộ để thu thập URL. Báo cáo thường có thể cung cấp:

- URL được phát hiện.
- Số lượng inlink và danh sách URL nguồn.
- Anchor text của liên kết.
- Độ sâu crawl tính từ seed.
- Mã phản hồi HTTP và chuỗi chuyển hướng.
- Canonical khai báo và canonical được phát hiện.
- Trạng thái indexability theo quy tắc của công cụ crawl.
- Meta robots, X-Robots-Tag và khả năng bị robots.txt chặn.
- Loại nội dung, title, heading và một số chỉ số nội dung.

Với bài toán orphan page, trường quan trọng là URL đích và danh sách inlink. Tuy nhiên, cần biết crawler có thu thập được menu, liên kết được render bằng JavaScript, phân trang và nội dung tải thêm hay không. Nếu cấu hình không render JavaScript trong khi website tạo liên kết bằng JavaScript, báo cáo có thể đánh dấu nhầm nhiều trang là orphan.

### XML sitemap

Sitemap XML là tệp liệt kê URL mà website muốn công cụ tìm kiếm khám phá. Sitemap thường được chia thành nhiều tệp theo loại nội dung hoặc dùng sitemap index để trỏ đến các sitemap con.

Một URL trong sitemap có thể là trang quan trọng nhưng không có inlink nội bộ. Đây là một tín hiệu hữu ích để tìm candidate orphan. Tuy nhiên, sitemap không phải bản đồ điều hướng cho người dùng và không thay thế liên kết HTML.

Trường `lastmod` chỉ nên phản ánh lần cập nhật nội dung có ý nghĩa. Không cập nhật ngày này theo lịch hoặc mỗi lần build nếu nội dung không thay đổi; dữ liệu thiếu chính xác làm giảm giá trị của tín hiệu.

### Google Search Console

GSC cung cấp một số góc nhìn bổ sung:

- **Page indexing:** cho biết các nhóm URL được lập chỉ mục hoặc không được lập chỉ mục theo báo cáo của Google.
- **URL Inspection:** cung cấp thông tin cho một URL cụ thể về trạng thái trong chỉ mục và kết quả kiểm tra trực tiếp nếu dùng live test.
- **Performance:** cho biết URL/trang nhận hiển thị, lượt nhấp, CTR và vị trí trung bình theo khoảng thời gian, truy vấn, thiết bị hoặc quốc gia.
- **Links report:** cung cấp báo cáo liên kết nội bộ và liên kết bên ngoài ở mức tổng hợp/giới hạn, hữu ích để đối chiếu thêm.

GSC không phải một bản crawl toàn diện của website. Báo cáo liên kết có giới hạn và có thể không liệt kê mọi liên kết hoặc mọi URL. Báo cáo Page indexing cũng có độ trễ và nhóm trạng thái cần được diễn giải theo URL cụ thể. Vì vậy, không dùng việc một URL không xuất hiện trong GSC để kết luận rằng nó không tồn tại hoặc không có liên kết.

## 3. Chuẩn bị dữ liệu trước khi đối chiếu

Các nguồn dữ liệu thường dùng cách biểu diễn URL khác nhau. Nếu không chuẩn hóa, một URL có thể bị tính thành nhiều bản ghi hoặc không khớp giữa crawl, sitemap và GSC.

### Chọn phạm vi và thời điểm

Trước khi xuất dữ liệu, ghi rõ:

- Website/property và các host/subdomain nằm trong phạm vi.
- Ngày giờ chạy crawl và cấu hình crawler.
- Sitemap được lấy và thời điểm tải.
- Khoảng thời gian Performance trong GSC.
- Loại dữ liệu URL Inspection được dùng: dữ liệu trong chỉ mục hay live test.
- Các bộ lọc, giới hạn số dòng và điều kiện xuất dữ liệu.

Không so sánh một lần crawl của toàn website với một sitemap chỉ chứa sản phẩm hoặc một báo cáo GSC chỉ lọc theo một thư mục rồi kết luận về toàn bộ website.

### Chuẩn hóa URL có kiểm soát

Các biến thể URL thường gặp:

```text
https://www.example.com/guide/
http://www.example.com/guide/
https://example.com/guide
https://www.example.com/guide/?utm_source=email
https://www.example.com/guide/?page=2
https://www.example.com/guide/#step-2
```

Không phải mọi biến thể đều tương đương. Trước khi gộp, hãy xác định:

- Host và giao thức chuẩn.
- Quy tắc dấu gạch chéo cuối.
- Chữ hoa/chữ thường trong path; path có thể phân biệt hoa thường tùy máy chủ.
- Tham số tracking có làm thay đổi nội dung không.
- Tham số phân trang, bộ lọc hoặc ngôn ngữ có tạo nội dung khác không.
- Fragment có đại diện cho phần nội dung cần tra cứu hay không.
- URL có chuyển hướng hoặc canonical sang địa chỉ khác không.

Chỉ loại bỏ tham số tracking sau khi xác nhận chúng không làm thay đổi nội dung và đã ghi nhận nguồn đo lường nếu cần. Không xóa mọi query parameter một cách máy móc vì `page=2`, `variant=...` hoặc bộ lọc có thể đại diện cho nội dung riêng.

### Tạo khóa URL chuẩn hóa

Nên giữ hai trường:

- `source_url`: URL nguyên gốc lấy từ nguồn dữ liệu.
- `normalized_url`: khóa dùng để đối chiếu theo quy tắc thống nhất.

Giữ URL gốc để có thể truy ngược và kiểm tra. Việc chuẩn hóa không nên ghi đè dữ liệu ban đầu.

Ví dụ bảng URL tổng hợp:

| normalized_url | source_url | source | status/metric |
|---|---|---|---|
| `https://www.example.com/guide/` | `https://www.example.com/guide/?utm_source=email` | GSC Performance | Có lượt hiển thị |
| `https://www.example.com/guide/` | `https://www.example.com/guide/` | Sitemap | Có khai báo |
| `https://www.example.com/guide/` | `https://www.example.com/guide/` | Crawl | Không có inlink trong crawl |

Trong thực tế, cần thêm cột ngày dữ liệu, property, sitemap file và URL nguồn của từng inlink. Ví dụ trên chỉ minh họa cách ba nguồn cùng nói về một trang.

### Tránh gộp nhầm URL khác nội dung

Không gộp hai URL chỉ vì chúng gần giống nhau. Ví dụ:

- `/category/page/2/` có thể chứa tập sản phẩm khác trang đầu.
- `?lang=vi` và `?lang=en` có thể là hai phiên bản ngôn ngữ.
- URL biến thể sản phẩm có thể có nội dung, giá hoặc trạng thái tồn kho riêng.
- URL có fragment có thể chỉ đến một phần trong cùng trang, không phải một tài liệu HTML riêng.

Nếu chưa chắc hai URL tương đương, giữ chúng riêng trong dữ liệu và đánh dấu cần kiểm tra.

## 4. Phát hiện candidate orphan từ ba nguồn

Quy trình cơ bản là lấy danh sách URL từ sitemap và GSC, sau đó đối chiếu với các URL được crawl phát hiện và danh sách inlink. Những URL có trong sitemap hoặc GSC nhưng không có trong đồ thị liên kết crawl là candidate orphan cần điều tra.

### Tập URL từ crawl

Tạo tập URL nội bộ được crawler phát hiện. Cần tách:

- URL nguồn (source URL) chứa liên kết.
- URL đích (destination URL) được liên kết.
- Inlink hợp lệ theo phạm vi crawl.
- Inlink từ trang lỗi, redirect, noindex hoặc canonical sang URL khác.
- URL có thể crawl nhưng không indexable.

Một URL có số inlink lớn nhưng tất cả inlink đến từ trang redirect hoặc trang không còn phù hợp có thể cần cải thiện liên kết nguồn. Không nên chỉ nhìn con số tổng.

### Tập URL từ sitemap

Tải sitemap index và các sitemap con trong phạm vi. Trích URL, `lastmod`, sitemap nguồn và loại nội dung nếu có thể xác định. Kiểm tra URL có nằm trong sitemap dù đã chuyển hướng, trả lỗi, bị noindex hoặc canonical sang trang khác không.

Một sitemap tốt nên tập trung vào URL chuẩn, có thể lập chỉ mục và có giá trị. URL lỗi hoặc không canonical trong sitemap là vấn đề chất lượng sitemap, dù trang đó có phải orphan hay không.

### Tập URL từ Search Console

Có thể xuất các nhóm dữ liệu sau:

- Trang nhận lượt hiển thị/lượt nhấp trong Performance.
- URL cần điều tra từ Page indexing.
- URL mẫu được kiểm tra bằng URL Inspection.
- Các trang có liên kết nội bộ được liệt kê trong Links report.

Với Performance, chọn khoảng thời gian đủ dài để không bỏ sót trang có lượng truy cập theo mùa hoặc tần suất thấp. Có thể xuất theo trang và lọc theo host/path. GSC chỉ báo cáo các URL có dữ liệu phù hợp trong phạm vi và giới hạn báo cáo; việc không thấy URL trong Performance không chứng minh trang không có giá trị.

### Logic đối chiếu

| Có trong crawl? | Có trong sitemap? | Có trong GSC? | Diễn giải ban đầu |
|---|---|---|---|
| Có inlink | Có | Có dữ liệu | Trang được kết nối và có dấu hiệu được tìm kiếm ghi nhận; vẫn cần kiểm tra chất lượng liên kết và trạng thái index. |
| Không có inlink | Có | Có dữ liệu | Candidate orphan có bằng chứng trang đang được khai báo và/hoặc có hiệu suất tìm kiếm. Ưu tiên điều tra. |
| Không có inlink | Có | Không thấy dữ liệu | Candidate orphan; kiểm tra URL, indexability, chất lượng và vai trò. |
| Không có inlink | Không | Có dữ liệu | URL có thể được biết qua backlink, lịch sử, nguồn khác hoặc dữ liệu GSC; cần xác minh URL chuẩn và nguồn truy cập. |
| Không có inlink | Không | Không thấy dữ liệu | Có thể là URL bị bỏ quên, URL ngoài phạm vi crawl, hoặc không còn cần thiết. Kiểm tra CMS, log hoặc chủ sở hữu trước khi quyết định. |
| Có inlink | Không | Có dữ liệu | Trang được kết nối nhưng thiếu sitemap; kiểm tra có nên đưa vào sitemap không. |
| Có inlink | Có | Không thấy dữ liệu | Trang được liên kết nhưng chưa có dữ liệu GSC hoặc không xuất hiện trong báo cáo; kiểm tra indexability và URL Inspection. |

### Pseudocode cho bước tìm candidate

```text
crawl_urls = tập URL nội bộ crawler phát hiện
linked_targets = tập URL đích có ít nhất một inlink nội bộ hợp lệ
sitemap_urls = tập URL lấy từ sitemap
gsc_urls = tập URL lấy từ các báo cáo GSC đã xuất

candidate_orphans = (sitemap_urls UNION gsc_urls) - linked_targets
```

Đây là phép sàng lọc ban đầu. Trước khi gắn nhãn orphan chính thức, cần kiểm tra phạm vi crawl, JavaScript, URL chuẩn hóa, redirect, canonical và các liên kết bị bỏ sót.

## 5. Xác minh candidate trước khi kết luận

Không nên sửa website chỉ dựa trên một phép trừ tập hợp. Mỗi candidate cần được kiểm tra ở cả mức kỹ thuật và mức nội dung.

### Kiểm tra crawl có bỏ sót liên kết không

- Crawler có bắt đầu từ đúng trang chủ và các hub chính không?
- Có crawl các subdomain hoặc thư mục chứa URL không?
- JavaScript có tạo liên kết sau khi render không?
- Các liên kết có nằm trong menu đóng, tab, accordion hoặc bộ lọc chưa được render không?
- Có giới hạn crawl depth, URL count, query parameters hoặc thời gian khiến crawler dừng sớm không?
- Có trang nguồn bị robots, đăng nhập hoặc lỗi máy chủ ngăn crawler truy cập không?
- Có liên kết HTML `<a href>` hay chỉ có sự kiện JavaScript không?
- Công cụ có bỏ qua liên kết `nofollow` hoặc một số loại liên kết theo cấu hình không?

Nếu thay đổi cấu hình crawl làm phát hiện được liên kết, candidate có thể không phải orphan thực sự. Hãy ghi lại cấu hình để lần kiểm tra sau có thể so sánh.

### Kiểm tra URL và trạng thái HTTP

Mở URL trực tiếp và xác định:

- Trang trả 200, 3xx, 4xx hay 5xx?
- URL có chuyển hướng đến trang khác không?
- Đích cuối có đúng nội dung không?
- Có soft 404 hoặc trang rỗng trả mã 200 không?
- URL có cần cookie, đăng nhập hoặc session không?
- Có lỗi theo thiết bị, quốc gia hoặc user-agent không?

Nếu URL chuyển hướng, kiểm tra URL đích. Một URL cũ có trong sitemap nhưng redirect đến trang mới thường nên được thay bằng URL đích trong sitemap và liên kết nội bộ.

### Kiểm tra canonical và indexability

Xác minh:

- Canonical tự tham chiếu hay trỏ đến URL khác?
- Meta robots hoặc `X-Robots-Tag` có `noindex` không?
- Robots.txt có chặn đường dẫn không?
- URL có bị chuyển thành bản sao của trang khác không?
- Nội dung có đủ khác biệt và hữu ích để tồn tại độc lập không?
- Trang có xuất hiện trong Page indexing hoặc URL Inspection với trạng thái nào?

Trang bị robots.txt chặn có thể khiến crawler không đọc được `noindex` trên trang. Không dùng robots.txt như cách thay thế cho noindex khi mục tiêu là để crawler đọc chỉ thị loại khỏi chỉ mục.

### Kiểm tra nội dung và nhu cầu

Hãy xem trang trả lời câu hỏi gì, có thông tin còn đúng không, có nội dung trùng với trang khác không và có phục vụ nhóm người dùng nào. Đối chiếu:

- Hiển thị, nhấp, truy vấn và xu hướng trong GSC.
- Backlink hoặc đề cập bên ngoài nếu có dữ liệu.
- Giá trị hỗ trợ khách hàng, bán hàng hoặc vận hành.
- Tính thời sự và ngày cập nhật.
- Khả năng cập nhật hoặc hợp nhất với trang khác.

Một trang không có traffic trong 28 ngày chưa chắc không có giá trị. Có thể cần xem khoảng thời gian dài hơn, mùa vụ, truy vấn ít phổ biến hoặc vai trò sau đăng nhập.

## 6. Dùng Search Console để bổ sung bằng chứng

GSC có thể giúp hiểu Google nhìn nhận URL ra sao và liệu trang có từng xuất hiện trên tìm kiếm. Cần đọc từng báo cáo theo đúng phạm vi.

### Page indexing

Trong báo cáo lập chỉ mục, xem URL thuộc nhóm nào và lý do được báo cáo. Ví dụ:

- Đã lập chỉ mục.
- Được phát hiện nhưng chưa được lập chỉ mục.
- Đã crawl nhưng chưa được lập chỉ mục.
- URL có chuyển hướng.
- Bị loại bởi `noindex`.
- Bị chặn bởi robots.txt.
- Bản sao, Google chọn canonical khác.
- Lỗi máy chủ hoặc lỗi truy cập.

Tên nhóm và cách hiển thị có thể thay đổi theo giao diện GSC. Cần mở URL mẫu hoặc dùng URL Inspection để xác minh, không chỉ dựa vào nhãn nhóm tổng hợp.

### URL Inspection

URL Inspection hữu ích khi cần xem một URL cụ thể. Phân biệt:

- **Dữ liệu trong chỉ mục:** trạng thái và thông tin từ lần Google thu thập/xử lý gần nhất.
- **Live test:** kiểm tra khả năng truy cập hiện tại và một số điều kiện kỹ thuật.

Live test thành công không có nghĩa URL đã được lập chỉ mục. Dữ liệu trong chỉ mục có thể chưa phản ánh thay đổi mới nhất. Ghi lại canonical do người dùng khai báo và canonical Google chọn nếu có.

### Performance

Performance có thể cho thấy một trang mồ côi vẫn nhận hiển thị hoặc lượt nhấp. Đây là bằng chứng mạnh để không gỡ bỏ vội. Phân tích theo:

- URL/trang.
- Truy vấn.
- Thiết bị.
- Quốc gia.
- Thời gian.
- Loại tìm kiếm nếu phù hợp.

Một trang có lượt hiển thị nhưng CTR thấp có thể cần cải thiện title/snippet hoặc nội dung; điều đó không đồng nghĩa chỉ cần thêm liên kết nội bộ là giải quyết được.

### Links report

Links report trong GSC có thể cung cấp góc nhìn về các trang được liên kết nội bộ nhiều. Báo cáo này hữu ích để phát hiện các trang quan trọng ít được liên kết hoặc kiểm tra một số mối quan hệ liên kết.

Tuy nhiên, đây không phải bản đồ đầy đủ của toàn bộ liên kết nội bộ. Không thấy một URL trong báo cáo không chứng minh nó không có inlink. Dùng dữ liệu crawl để xây đồ thị liên kết chi tiết, sau đó dùng GSC làm nguồn đối chiếu.

## 7. Phân loại trang mồ côi theo giá trị

Sau khi xác minh, hãy quyết định mục tiêu của từng URL. Không phải trang nào cũng cần nối lại. Có thể chia thành các nhóm:

| Nhóm | Dấu hiệu | Hướng xử lý thường cân nhắc |
|---|---|---|
| Trang quan trọng, còn hữu ích | Có nhu cầu, nội dung tốt, indexable hoặc có hiệu suất | Nối lại bằng liên kết phù hợp và kiểm tra vị trí trong kiến trúc. |
| Trang có traffic/hiển thị nhưng nội dung cũ | Có truy vấn hoặc lượt truy cập nhưng thông tin lỗi thời | Cập nhật nội dung, nguồn và liên kết; sau đó nối lại nếu còn phù hợp. |
| Trang trùng hoặc gần trùng | Cùng ý định và thông tin với URL khác | Hợp nhất nội dung, chọn URL chính và chuyển hướng khi phù hợp. |
| Trang chiến dịch tạm thời | Chỉ phục vụ thời gian hoặc nhóm người dùng cụ thể | Giữ nếu còn cần; không nhất thiết đưa vào điều hướng dài hạn. |
| Trang đã hết giá trị | Không còn sản phẩm/dịch vụ, không có nhu cầu hoặc thay thế hoàn toàn | Gỡ, trả 404/410 hoặc chuyển hướng đến trang thay thế thực sự tương đương. |
| Trang kỹ thuật/URL phát sinh | Tham số, bản sao, trang tìm kiếm nội bộ hoặc trạng thái giao diện | Sửa quy tắc URL, canonical/noindex/robots theo chức năng; không tạo liên kết điều hướng. |
| Trang cần bảo vệ hoặc chỉ dành cho người dùng cụ thể | Nội dung riêng tư, đăng nhập hoặc giao dịch | Giữ kiểm soát truy cập; không nối công khai hoặc đưa vào sitemap công khai. |

### Đánh giá theo nhiều chiều

Đối với từng URL, có thể ghi:

- **Giá trị người dùng:** trang có giải quyết nhiệm vụ cụ thể không?
- **Giá trị tìm kiếm:** có truy vấn, hiển thị, lượt nhấp hoặc nhu cầu rõ không?
- **Giá trị kinh doanh:** có hỗ trợ chuyển đổi, khách hàng hiện tại hoặc vận hành không?
- **Chất lượng:** thông tin chính xác, độc đáo, cập nhật và đủ sâu không?
- **Khả năng duy trì:** có người chịu trách nhiệm và nguồn cập nhật không?
- **Rủi ro:** nội dung sai, trùng, hết hạn, riêng tư hoặc gây hiểu nhầm không?

Không dùng một điểm traffic duy nhất để quyết định. Trang hướng dẫn hỗ trợ khách hàng có thể ít tìm kiếm nhưng vẫn cần tồn tại; trang sản phẩm hết hàng vĩnh viễn có thể không còn phù hợp dù từng có nhiều lượt truy cập.

## 8. Chọn cách nối lại trang mồ côi

Khi trang còn giá trị và cần người dùng khám phá, hãy đặt liên kết ở nơi có ngữ cảnh. Mục tiêu là giúp người dùng hiểu trang này liên quan đến phần nào của website và vì sao nên truy cập.

### Liên kết từ trang hub hoặc trang chủ đề

Trang hub tổng hợp một chủ đề và dẫn đến các nội dung chuyên sâu. Đây thường là điểm nối tốt cho trang mồ côi có vai trò rõ trong cụm nội dung.

Ví dụ, bài “Cách kiểm tra tồn kho cuối tháng” có thể được liên kết từ hub “Quản lý tồn kho”, cùng với các bài về kiểm kê, xử lý chênh lệch và báo cáo.

### Liên kết từ danh mục hoặc trang cha

Trang sản phẩm nên được liên kết từ danh mục, nhóm sản phẩm hoặc trang bộ sưu tập phù hợp. Trang dịch vụ có thể được liên kết từ trang dịch vụ tổng quan hoặc trang ngành nghề tương ứng.

Không thêm mọi URL vào menu chính. Menu nên phản ánh các nhóm điều hướng cốt lõi; các trang chuyên sâu có thể được kết nối từ hub, breadcrumb hoặc nội dung liên quan.

### Liên kết ngữ cảnh trong nội dung

Đặt liên kết trong đoạn văn giải thích có liên quan. Anchor text nên mô tả đích đến, chẳng hạn “quy trình kiểm kê hàng hóa” hoặc “hướng dẫn xử lý chênh lệch tồn kho”.

Tránh anchor chung chung như “xem tại đây”, và không lặp cùng một anchor exact-match một cách máy móc trên nhiều trang. Mục tiêu là mô tả rõ nội dung đích cho người dùng.

### Breadcrumb

Breadcrumb thể hiện vị trí của trang trong cấu trúc website. Nó hữu ích khi trang có quan hệ cha-con rõ ràng, ví dụ:

```text
Trang chủ > Kiến thức > Quản lý tồn kho > Cách kiểm kê cuối tháng
```

Breadcrumb cần phản ánh cấu trúc thực tế, mỗi cấp có thể truy cập và không tạo đường dẫn giả. Nếu trang không thuộc một cây phân cấp rõ ràng, có thể dùng liên kết hub hoặc liên kết ngữ cảnh thay vì ép vào breadcrumb.

### Liên kết từ trang có liên quan và đang được truy cập

Trang nguồn nên có nội dung liên quan và có khả năng được người dùng tìm thấy. Có thể ưu tiên hub, danh mục hoặc bài viết có traffic phù hợp. Tuy nhiên, không nên chỉ chọn trang có traffic lớn nếu mối quan hệ chủ đề yếu.

### Liên kết HTML có thể truy cập

Ưu tiên liên kết HTML chuẩn với `href` đến URL đích:

```html
<a href="/kien-thuc/quan-ly-ton-kho/kiem-ke-cuoi-thang/">
  Quy trình kiểm kê hàng tồn kho cuối tháng
</a>
```

Không dựa duy nhất vào sự kiện JavaScript trên phần tử không có URL đích. Kiểm tra liên kết trong HTML được render, trên thiết bị di động và trong lần crawl tiếp theo.

### Chọn số lượng và vị trí liên kết

Không có số lượng liên kết tối ưu áp dụng cho mọi trang. Hãy đặt liên kết đủ để người dùng tìm thấy nội dung trong ngữ cảnh phù hợp. Một trang quan trọng có thể cần liên kết từ hub và một số bài liên quan; không cần thêm liên kết ở mọi trang chỉ để tăng inlink.

## 9. Quyết định giữ, cập nhật, hợp nhất, chuyển hướng hay gỡ

Orphan audit không kết thúc ở việc tìm được trang không có inlink. Kết quả quan trọng là quyết định đúng cho vòng đời của trang.

| Quyết định | Khi phù hợp | Việc cần làm |
|---|---|---|
| Giữ và nối lại | Trang còn hữu ích, độc lập và có vai trò rõ | Bổ sung liên kết từ hub/danh mục/nội dung liên quan; giữ URL ổn định. |
| Cập nhật rồi nối lại | Trang có giá trị nhưng thông tin, nguồn hoặc ví dụ đã cũ | Cập nhật nội dung, kiểm tra title/canonical và thêm liên kết phù hợp. |
| Hợp nhất | Nhiều trang cùng ý định, nội dung chồng lặp hoặc một trang mới bao phủ đầy đủ hơn | Hợp nhất nội dung, chọn URL chính, chuyển hướng URL cũ nếu phù hợp và cập nhật liên kết nội bộ. |
| Chuyển hướng | URL cũ đã được thay thế bằng trang mới thực sự tương đương | Dùng redirect phù hợp đến trang thay thế; cập nhật sitemap và inlink để trỏ trực tiếp đích mới. |
| Gỡ bỏ | Trang không còn giá trị và không có trang thay thế tương đương | Trả 404/410 phù hợp, gỡ khỏi sitemap và xóa liên kết nội bộ còn sót. |
| Giữ ngoài điều hướng công khai | Trang phục vụ chiến dịch ngắn hạn, người dùng đã đăng nhập hoặc mục đích đặc thù | Kiểm soát quyền truy cập và chính sách index; không nối vào điều hướng nếu không phù hợp. |

### Khi chuyển hướng

Chỉ chuyển hướng đến trang thay thế có nội dung hoặc nhiệm vụ tương đương. Không chuyển mọi URL mồ côi về trang chủ chỉ để tránh 404. Chuyển hướng không liên quan có thể gây trải nghiệm xấu và bị xem như soft 404.

Sau khi chuyển hướng, cập nhật liên kết nội bộ để trỏ trực tiếp đến URL đích, sửa sitemap và kiểm tra không tạo chuỗi hoặc vòng lặp redirect.

### Khi gỡ bỏ

Trước khi trả 404/410, kiểm tra traffic lịch sử, backlink, chuyển đổi, dữ liệu hỗ trợ khách hàng và sự phụ thuộc của các trang khác. Nếu trang có giá trị bên ngoài hoặc nội dung độc đáo, cân nhắc cập nhật hoặc hợp nhất trước khi xóa.

Không dùng `noindex` như một cách thay thế mặc định cho việc gỡ URL đã hết giá trị. Nếu URL thực sự không còn tồn tại, hãy xử lý đúng trạng thái tài nguyên và gỡ khỏi sitemap/liên kết.

## 10. Ưu tiên xử lý candidate orphan

Website lớn có thể có hàng trăm hoặc hàng nghìn candidate. Cần ưu tiên theo tác động, độ chắc chắn và công sức, thay vì nối tất cả trong một đợt.

### Các yếu tố ưu tiên

| Yếu tố | Câu hỏi | Tín hiệu có thể dùng |
|---|---|---|
| Hiệu suất tìm kiếm | Trang có nhận hiển thị hoặc lượt nhấp không? | GSC Performance theo URL và truy vấn. |
| Giá trị kinh doanh | Trang có hỗ trợ sản phẩm, dịch vụ hoặc khách hàng không? | Chuyển đổi, CRM, dữ liệu vận hành, phản hồi bộ phận liên quan. |
| Chất lượng nội dung | Trang có độc đáo, chính xác và còn cập nhật không? | Rà soát biên tập/chuyên môn. |
| Khả năng lập chỉ mục | URL có thể được crawl và index theo mục tiêu không? | HTTP, robots, canonical, noindex, URL Inspection. |
| Liên quan chủ đề | Có hub hoặc trang nguồn phù hợp để liên kết không? | Topic cluster, taxonomy, cấu trúc danh mục. |
| Backlink/đề cập | Trang có nhận liên kết hoặc được tham chiếu bên ngoài không? | Dữ liệu backlink, referral, log hoặc báo cáo liên kết. |
| Độ mới | Nội dung có phụ thuộc thời gian hoặc phiên bản không? | `lastmod`, ngày cập nhật, nguồn và chủ sở hữu. |
| Công sức/rủi ro | Cần cập nhật hoặc thay đổi kỹ thuật ở mức nào? | Ước lượng biên tập, phát triển, pháp lý và phụ thuộc. |

### Ma trận tác động và công sức

| | Công sức thấp | Công sức cao |
|---|---|---|
| Tác động cao | Ưu tiên nối lại sớm sau khi xác minh URL và nội dung. | Lập kế hoạch theo giai đoạn, xử lý phụ thuộc trước. |
| Tác động thấp | Xử lý khi có cơ hội hoặc theo đợt bảo trì. | Cân nhắc hợp nhất, gỡ hoặc không đầu tư thêm. |

Ma trận giúp thảo luận, không thay thế đánh giá nội dung. Một URL có nhiều lượt hiển thị nhưng nội dung sai có thể cần cập nhật trước khi nối lại. Một trang có ít traffic nhưng là tài liệu bắt buộc cho khách hàng vẫn có thể có mức ưu tiên cao.

### Mẫu bảng quản lý orphan audit

| Trường | Mô tả |
|---|---|
| URL gốc | Địa chỉ lấy từ nguồn ban đầu. |
| URL chuẩn hóa | Khóa dùng để đối chiếu. |
| Nguồn phát hiện | Crawl, sitemap, GSC, CMS hoặc nguồn bổ sung. |
| Crawl inlinks | Số lượng và danh sách URL nguồn. |
| Sitemap | Có/không, tên sitemap, lastmod. |
| GSC | Trạng thái index, clicks, impressions, canonical nếu có. |
| HTTP/redirect | Mã phản hồi và URL cuối. |
| Canonical/robots | Canonical khai báo, noindex, robots. |
| Giá trị nội dung | Hữu ích, trùng lặp, lỗi thời, hết giá trị. |
| Vai trò kinh doanh | Chuyển đổi, hỗ trợ, chiến dịch, nội bộ. |
| Quyết định | Nối, cập nhật, hợp nhất, redirect, gỡ, giữ riêng. |
| Trang nguồn dự kiến | Hub/danh mục/bài liên quan sẽ đặt liên kết. |
| Chủ sở hữu và hạn xử lý | Người phụ trách và mốc hoàn thành. |
| Xác minh sau sửa | Ngày crawl lại, số inlink, trạng thái và kết quả. |

## 11. Ví dụ thực hành: đối chiếu crawl, sitemap và GSC

### Bối cảnh giả định

Một website thương mại điện tử có danh mục thiết bị gia dụng và khu vực kiến thức. Nhóm crawl toàn bộ website từ trang chủ và các danh mục, tải XML sitemap, sau đó xuất dữ liệu Performance 16 tháng và một số báo cáo GSC liên quan. Sau khi chuẩn hóa URL, nhóm phát hiện bốn candidate:

| URL | Crawl | Sitemap | GSC | Quan sát ban đầu |
|---|---|---|---|---|
| `/kien-thuc/kiem-ke-cuoi-thang/` | Không có inlink | Có | Có impressions và clicks | Trang hướng dẫn còn hữu ích, canonical tự tham chiếu. |
| `/san-pham/may-loc-nuoc-model-a-cu/` | Không có inlink | Có | Không có dữ liệu gần đây | URL trả 301 đến model mới. |
| `/chien-dich/uu-dai-he-2022/` | Không có inlink | Không | Có traffic lịch sử và backlink | Chiến dịch đã kết thúc; trang vẫn có nội dung ưu đãi cũ. |
| `/kien-thuc/kiem-ke-cuoi-thang/?utm_source=email` | Không khớp do URL tham số | Không | Có dữ liệu trong một bản xuất | Cùng nội dung với URL không tham số. |

### Phân tích từng URL

**1. Trang hướng dẫn kiểm kê cuối tháng**

Trang có trong sitemap và có dữ liệu Performance nhưng không có inlink. Kiểm tra thêm cho thấy trang trả 200, indexable, canonical tự tham chiếu, nội dung còn chính xác và có các bài liên quan về quản lý tồn kho. Đây là orphan có giá trị cần nối lại.

Đề xuất: thêm liên kết từ hub “Quản lý tồn kho”, bài hướng dẫn kiểm kê và trang quy trình xử lý chênh lệch. Dùng anchor text mô tả. Sau đó crawl lại và kiểm tra URL Inspection khi cần.

**2. Trang model sản phẩm cũ**

URL có trong sitemap nhưng trả 301 đến trang model mới. Đây là dấu hiệu sitemap chưa được cập nhật. URL cũ không nên được nối lại như một trang riêng nếu nó đã được thay thế.

Đề xuất: cập nhật sitemap để chỉ còn URL đích, sửa các liên kết nội bộ còn trỏ đến URL cũ và kiểm tra redirect không tạo chuỗi. Không cần thêm liên kết đến URL cũ.

**3. Trang chiến dịch đã kết thúc**

Trang có traffic lịch sử và backlink nhưng nội dung ưu đãi đã hết hạn. Cần xác định liệu trang có thể chuyển thành trang thông tin chương trình thường xuyên hoặc có trang thay thế tương đương không.

Đề xuất: nếu nội dung có thể cập nhật thành trang chương trình hiện hành và vẫn phục vụ cùng nhu cầu, cập nhật rồi nối từ trang ưu đãi tổng quan. Nếu không có nội dung thay thế phù hợp, giữ lại thông tin lịch sử theo chính sách hoặc trả trạng thái phù hợp; không chuyển hướng về trang chủ chỉ để tránh lỗi.

**4. URL có tham số UTM**

URL không khớp với crawl vì dữ liệu được xuất ở dạng có tham số. Sau khi xác nhận UTM không thay đổi nội dung, chuẩn hóa về URL không tham số để đối chiếu. Đây không phải orphan thứ hai; đó là một bản ghi khác của cùng trang.

Đề xuất: giữ tham số trong dữ liệu phân tích khi cần attribution, nhưng dùng URL nội dung chuẩn cho sitemap, canonical và liên kết nội bộ.

### Kết quả quyết định

| URL/candidate | Quyết định | Việc tiếp theo |
|---|---|---|
| Hướng dẫn kiểm kê | Nối lại | Chọn hub và bài liên quan, thêm liên kết ngữ cảnh, crawl lại. |
| Model cũ | Không nối URL cũ | Sửa sitemap và inlink để trỏ thẳng URL mới. |
| Chiến dịch 2022 | Đánh giá cập nhật hoặc gỡ | Xác minh backlink, giá trị lịch sử và trang thay thế trước khi quyết định. |
| UTM | Chuẩn hóa dữ liệu | Gộp đúng URL trong audit nhưng giữ source URL để truy vết. |

Ví dụ cho thấy việc đối chiếu nguồn chỉ tạo danh sách candidate. Quyết định cuối cùng cần kiểm tra nội dung, trạng thái kỹ thuật và mục tiêu của từng URL.

## 12. Quy trình triển khai orphan audit

Có thể áp dụng quy trình sau cho một website hoặc một nhóm thư mục.

### Bước 1: Chốt phạm vi và mục tiêu

Xác định host, thư mục, loại trang, ngôn ngữ và mục tiêu audit. Ví dụ: tìm trang kiến thức quan trọng không có inlink hoặc rà soát URL sản phẩm còn trong sitemap nhưng không còn trong danh mục.

### Bước 2: Crawl website

Chạy crawl từ các seed phù hợp. Bật cấu hình render JavaScript nếu website phụ thuộc JavaScript; kiểm tra phạm vi, giới hạn, robots, query parameters và phân trang. Xuất URL cùng inlink, source URL, anchor, depth, HTTP, canonical và indexability.

### Bước 3: Thu thập sitemap

Tải sitemap index và các sitemap con. Trích URL, lastmod và loại nội dung. Ghi nhận URL lỗi, redirect, noindex hoặc canonical khác.

### Bước 4: Xuất dữ liệu Search Console

Chọn property đúng và khoảng thời gian phù hợp. Xuất Performance theo page, kiểm tra các nhóm Page indexing và dùng URL Inspection cho các candidate quan trọng. Có thể lấy Links report làm nguồn đối chiếu bổ sung.

### Bước 5: Chuẩn hóa và hợp nhất

Áp dụng quy tắc URL thống nhất, giữ URL gốc, xử lý redirect/canonical và loại bỏ trùng lặp chỉ khi đã xác minh nội dung tương đương. Gắn nhãn nguồn dữ liệu cho từng URL.

### Bước 6: Tạo candidate orphan

So sánh tập URL từ sitemap/GSC với tập URL đích có inlink trong crawl. Phân loại candidate theo nguồn phát hiện và mức độ chắc chắn.

### Bước 7: Xác minh thủ công/chi tiết

Kiểm tra URL trực tiếp, HTML, status code, canonical, robots, nội dung, truy vấn và vai trò kinh doanh. Mở rộng crawl nếu nghi ngờ crawler bỏ sót liên kết.

### Bước 8: Chọn quyết định và trang nguồn

Chọn nối lại, cập nhật, hợp nhất, chuyển hướng, gỡ hoặc giữ riêng. Với trang cần nối, chọn hub/danh mục/bài liên quan có ngữ cảnh và xác định anchor text.

### Bước 9: Triển khai theo nhóm ưu tiên

Phân công SEO, biên tập, phát triển hoặc chủ sở hữu nội dung. Không thêm liên kết trước khi xác nhận trang đích đúng, indexable nếu mục tiêu là tìm kiếm và có giá trị người dùng.

### Bước 10: Crawl lại và đo lường

Chạy crawl sau thay đổi, kiểm tra inlink và đường dẫn khám phá. Theo dõi sitemap, GSC, hiệu suất tìm kiếm và hành vi người dùng theo khoảng thời gian phù hợp.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Chốt phạm vi audit] --> B[Crawl website và xuất inlinks]
    A --> C[Tải XML sitemap]
    A --> D[Xuất dữ liệu Search Console]
    B --> E[Chuẩn hóa URL]
    C --> E
    D --> E
    E --> F[Đối chiếu tập URL và tạo candidate]
    F --> G[Kiểm tra kỹ thuật và giá trị trang]
    G --> H{Trang còn giá trị?}
    H -->|Có| I{Trang có cần tồn tại độc lập?}
    I -->|Có| J[Nối lại bằng liên kết phù hợp]
    I -->|Không| K[Hợp nhất hoặc chuyển hướng]
    H -->|Không| L[Gỡ hoặc giữ riêng theo mục đích]
    J --> M[Crawl lại và theo dõi GSC]
    K --> M
    L --> M
```

## 13. Đo lường sau khi nối lại

Mục tiêu của việc nối lại là giúp người dùng và crawler khám phá trang phù hợp, đồng thời cải thiện cấu trúc website. Không nên chỉ đo số inlink tăng lên.

### Chỉ số kỹ thuật và cấu trúc

- Số candidate orphan được xác minh.
- Tỷ lệ URL quan trọng có ít nhất một inlink phù hợp.
- Số inlink từ trang nguồn có liên quan và có thể crawl.
- Crawl depth của trang trước và sau thay đổi.
- Tỷ lệ URL đích trả 200 và canonical phù hợp.
- Số URL redirect, noindex hoặc lỗi còn nằm trong sitemap.
- Tỷ lệ liên kết trỏ trực tiếp đến URL chuẩn thay vì qua redirect.

Không đặt mục tiêu tất cả URL phải có nhiều inlink. Một trang chuyên biệt có thể chỉ cần một hoặc vài liên kết tốt từ hub và trang liên quan.

### Chỉ số tìm kiếm

- Trạng thái lập chỉ mục và canonical được Google chọn.
- Lượt hiển thị, lượt nhấp, CTR và truy vấn trong GSC.
- Số URL quan trọng được Google phát hiện/crawl theo dữ liệu có sẵn.
- Xu hướng hiệu suất theo thiết bị, quốc gia và nhóm truy vấn.

Lập chỉ mục và thứ hạng có thể thay đổi vì nhiều nguyên nhân. Không kết luận một thay đổi inlink là nguyên nhân duy nhất nếu cùng thời gian có cập nhật nội dung, thay đổi kỹ thuật hoặc biến động thị trường.

### Chỉ số người dùng và kinh doanh

Với trang có mục tiêu cụ thể, theo dõi:

- Lượt truy cập từ các trang nguồn nội bộ.
- Tỷ lệ nhấp vào liên kết từ hub hoặc nội dung liên quan.
- Hoàn thành tác vụ, tải tài liệu hoặc chuyển đổi phù hợp.
- Mức độ sử dụng nội dung và phản hồi từ khách hàng.

Nếu có thể, dùng phân đoạn nguồn trang (referring page) hoặc sự kiện analytics để hiểu liên kết nội bộ nào đang được sử dụng. Tránh thu thập dữ liệu cá nhân không cần thiết.

### So sánh trước và sau

Ghi ngày triển khai, danh sách URL, trang nguồn, anchor text và các thay đổi đi kèm. So sánh khoảng thời gian tương đương, có xét mùa vụ và thay đổi khác. Với dữ liệu GSC, cần chờ đủ thời gian để có dữ liệu mới và tránh đánh giá từ vài ngày đầu.

## 14. Những sai lầm thường gặp khi audit trang mồ côi

- **Coi URL không có inlink trong một lần crawl là orphan chắc chắn:** crawler có thể bỏ sót JavaScript, menu hoặc phạm vi. Kiểm tra cấu hình và mở rộng crawl.
- **Dùng sitemap như bằng chứng có liên kết nội bộ:** sitemap chỉ khai báo URL cho crawler. Đối chiếu inlink riêng.
- **Dùng GSC như bản crawl đầy đủ:** các báo cáo có giới hạn và độ trễ. Dùng GSC để bổ sung bằng chứng, không thay crawl graph.
- **Coi không có dữ liệu Performance là không có giá trị:** trang có thể có nhu cầu thấp, theo mùa hoặc hỗ trợ khách hàng. Xem thêm vai trò kinh doanh và lịch sử.
- **Gộp mọi tham số URL:** có thể làm mất trang phân trang, ngôn ngữ hoặc biến thể thực sự khác. Chỉ chuẩn hóa sau khi kiểm tra nội dung.
- **Nối mọi orphan vào footer hoặc menu:** tạo điều hướng rối và không theo ngữ cảnh. Chọn hub, danh mục hoặc bài liên quan.
- **Chỉ thêm liên kết từ trang có traffic lớn:** mức liên quan chủ đề quan trọng hơn traffic đơn thuần. Chọn nguồn phù hợp với nhiệm vụ người dùng.
- **Giữ URL redirect trong sitemap:** làm sitemap kém chính xác. Cập nhật bằng URL đích chuẩn.
- **Nối trang noindex mà không xem mục tiêu:** có thể không phục vụ SEO. Xác định trang có cần index, cần dùng nội bộ hay chỉ phục vụ chiến dịch.
- **Chuyển mọi trang cũ về trang chủ:** tạo redirect không liên quan và có thể gây soft 404. Chỉ redirect đến trang thay thế tương đương.
- **Gỡ trang chỉ vì không có traffic gần đây:** bỏ qua giá trị lịch sử, backlink hoặc hỗ trợ. Đánh giá toàn bộ vai trò.
- **Thêm anchor text nhồi từ khóa:** làm liên kết thiếu tự nhiên. Dùng nhãn mô tả đích đến.
- **Không cập nhật sitemap sau khi sửa:** URL cũ hoặc URL lỗi vẫn tiếp tục được khai báo. Đồng bộ sitemap với quyết định cuối.
- **Không crawl lại sau triển khai:** không biết liên kết mới có được phát hiện hay không. Xác minh bằng cùng cấu hình crawl và ghi nhận khác biệt.
- **Đánh giá kết quả quá sớm:** GSC và SERP có độ trễ. Theo dõi theo chu kỳ phù hợp và ghi rõ giới hạn.

## 15. Checklist orphan audit

### Chuẩn bị dữ liệu

- [ ] Phạm vi host, thư mục và ngôn ngữ được xác định.
- [ ] Crawl được chạy với seed, JavaScript và giới hạn phù hợp.
- [ ] Đã xuất danh sách URL, inlink, source URL, anchor, depth và trạng thái kỹ thuật.
- [ ] Đã tải sitemap index và các sitemap con.
- [ ] Đã xuất dữ liệu Performance và các báo cáo GSC phù hợp.
- [ ] Đã ghi ngày và phạm vi dữ liệu của từng nguồn.

### Chuẩn hóa và phát hiện

- [ ] Có quy tắc URL chuẩn hóa được ghi lại.
- [ ] URL gốc được giữ để truy vết.
- [ ] Tham số tracking được phân biệt với tham số làm thay đổi nội dung.
- [ ] Redirect và canonical được xử lý có kiểm soát.
- [ ] Candidate được tạo bằng cách đối chiếu URL đích có inlink với URL từ sitemap/GSC.
- [ ] Đã xem xét khả năng crawler bỏ sót JavaScript hoặc trang nguồn.

### Xác minh và quyết định

- [ ] URL được mở trực tiếp và kiểm tra HTTP/redirect.
- [ ] Canonical, robots, noindex và indexability được kiểm tra.
- [ ] Nội dung, mức độ trùng lặp và tính cập nhật được đánh giá.
- [ ] Performance, URL Inspection và Links report được dùng đúng giới hạn.
- [ ] Vai trò người dùng và kinh doanh được xem xét.
- [ ] Có quyết định rõ: nối, cập nhật, hợp nhất, redirect, gỡ hoặc giữ riêng.
- [ ] Trang nguồn và anchor text được chọn theo ngữ cảnh.

### Triển khai và đo lường

- [ ] Liên kết dùng URL chuẩn, có `href` và dẫn đến trang phù hợp.
- [ ] Sitemap được cập nhật theo quyết định.
- [ ] Liên kết nội bộ không trỏ qua redirect hoặc đến trang lỗi.
- [ ] Crawl lại bằng cấu hình có thể so sánh.
- [ ] Inlink, depth và trạng thái kỹ thuật được xác minh.
- [ ] GSC và dữ liệu người dùng được theo dõi sau thời gian phù hợp.
- [ ] Quyết định và kết quả được lưu để phục vụ audit tiếp theo.

## 16. Bài tập thực hành

### Bối cảnh

Một website nội dung về thiết bị gia dụng có ba nhóm chính: danh mục sản phẩm, bài hướng dẫn và trang hỗ trợ. Nhóm SEO chạy crawl toàn website, tải sitemap và xuất dữ liệu Search Console theo phạm vi 12 tháng. Sau khi chuẩn hóa URL, nhóm có các candidate sau:

| URL | Crawl | Sitemap | GSC/nguồn bổ sung |
|---|---|---|---|
| `/huong-dan/ve-sinh-may-loc-nuoc/` | Không có inlink | Có | Có impressions; URL Inspection báo đã lập chỉ mục. |
| `/san-pham/model-cu/` | Không có inlink | Có | URL trả 301 đến model mới. |
| `/uu-dai/2023/` | Không có inlink | Không | Có backlink và traffic lịch sử; ưu đãi đã hết hạn. |
| `/ho-tro/bao-hanh/` | Không có inlink | Không | Có yêu cầu từ bộ phận chăm sóc khách hàng; trang cần đăng nhập. |

### Nhiệm vụ

1. Xác định candidate nào có khả năng là orphan thực sự và những kiểm tra bổ sung cần thực hiện.
2. Với trang hướng dẫn vệ sinh, đề xuất hub hoặc bài liên quan để đặt liên kết và viết anchor text.
3. Với model cũ, xác định cách xử lý sitemap, redirect và liên kết nội bộ.
4. Với trang ưu đãi 2023, đề xuất tiêu chí chọn giữa cập nhật, chuyển hướng và gỡ.
5. Với trang bảo hành cần đăng nhập, xác định có nên đưa vào sitemap công khai hoặc điều hướng công khai hay không; nêu cách phục vụ khách hàng hiện tại.
6. Thiết kế bảng audit có các trường cần thiết và quy tắc ưu tiên.
7. Đề xuất phép crawl lại và chỉ số theo dõi sau khi triển khai.

### Sản phẩm cần nộp

- Bảng phân loại candidate orphan.
- Bằng chứng từ crawl, sitemap, GSC và nguồn nội bộ bổ sung.
- Quyết định xử lý cho từng URL kèm lý do.
- Danh sách liên kết mới và trang nguồn dự kiến.
- Kế hoạch cập nhật sitemap/redirect nếu cần.
- Checklist xác minh sau triển khai.

### Gợi ý tự đối chiếu

Một lời giải tốt không nối tất cả URL một cách máy móc. Trang hướng dẫn có giá trị và đã index nên được tìm vị trí phù hợp trong cụm chủ đề. Model cũ cần xử lý URL đích và sitemap. Trang ưu đãi cần xét backlink, giá trị lịch sử và khả năng có trang thay thế tương đương. Trang bảo hành đăng nhập phải được đánh giá theo quyền truy cập và nhu cầu khách hàng, không mặc định công khai hóa chỉ để tăng inlink.

## 17. Tự kiểm tra kiến thức

1. Trang mồ côi được định nghĩa như thế nào trong một lần crawl?
2. Vì sao orphan page không đồng nghĩa với trang chưa được lập chỉ mục?
3. Crawl, sitemap và Search Console bổ sung thông tin cho nhau ra sao?
4. Vì sao sitemap không chứng minh URL có liên kết nội bộ?
5. GSC Links report có giới hạn gì khi xây đồ thị liên kết?
6. Cần chuẩn hóa URL như thế nào để tránh gộp nhầm tham số làm thay đổi nội dung?
7. Những yếu tố nào có thể khiến crawler bỏ sót liên kết nội bộ?
8. Cần kiểm tra gì trước khi kết luận candidate là orphan thực sự?
9. Những tiêu chí nào giúp quyết định nối, cập nhật, hợp nhất, redirect hoặc gỡ trang?
10. Vì sao không nên chuyển mọi trang mồ côi về trang chủ?
11. Cách chọn trang nguồn và anchor text khi nối lại trang có giá trị?
12. Cần đo lường điều gì sau khi triển khai liên kết mới?

Người học đạt yêu cầu khi có thể hợp nhất dữ liệu từ ba nguồn, xác minh candidate, giải thích quyết định xử lý và thiết kế cách kiểm tra sau thay đổi.

## 18. Nguyên tắc áp dụng vào liên kết nội bộ

Hãy xem trang mồ côi là tín hiệu cần điều tra, không phải một danh sách URL cần nối hàng loạt. Crawl cho biết crawler khám phá được những liên kết nào trong cấu hình hiện tại; sitemap cho biết website khai báo URL nào; Search Console bổ sung trạng thái lập chỉ mục, hiệu suất và một phần dữ liệu liên kết. Chuẩn hóa URL cẩn thận, giữ nguồn gốc dữ liệu và kiểm tra các trường hợp crawler có thể bỏ sót.

Với mỗi candidate, xác minh trạng thái HTTP, redirect, canonical, robots, indexability, nội dung, nhu cầu và vai trò kinh doanh. Nếu trang còn giá trị, nối từ hub, danh mục, breadcrumb hoặc nội dung liên quan bằng liên kết HTML có ngữ cảnh. Nếu trang đã được thay thế, hợp nhất hoặc gỡ, cập nhật redirect, sitemap và liên kết còn sót cho nhất quán.

Sau khi triển khai, crawl lại để xác nhận inlink và đường dẫn khám phá, rồi theo dõi GSC cùng dữ liệu người dùng trong khoảng thời gian phù hợp. Một audit tốt không chỉ làm giảm số trang mồ côi; nó giúp mỗi URL còn tồn tại có vị trí rõ ràng trong cấu trúc website và phục vụ đúng nhu cầu.
