# Kiểm tra tác vụ thủ công, bảo mật và thay đổi hồ sơ liên kết

Khi organic traffic giảm, một trong những bước chẩn đoán quan trọng là xác định website có bị Google áp dụng tác vụ thủ công, có sự cố bảo mật hay có thay đổi đáng kể trong hồ sơ liên kết hay không. Ba nhóm vấn đề này có thể ảnh hưởng đến khả năng xuất hiện trên Google Search, nhưng cơ chế và cách xử lý khác nhau. Tác vụ thủ công liên quan đến việc Google xác định website vi phạm chính sách spam sau khi có người đánh giá. Sự cố bảo mật liên quan đến website bị xâm nhập hoặc phân phối nội dung, phần mềm có hại. Thay đổi backlink có thể phản ánh mất liên kết có giá trị, chiến dịch xây dựng liên kết không phù hợp hoặc chỉ là biến động tự nhiên trong hệ sinh thái web.

Không nên kết luận traffic giảm là do bị phạt chỉ vì thấy nhiều backlink lạ, hoặc vì một công cụ SEO gắn nhãn “toxic” cho một domain. Google tự động phát hiện và xử lý nhiều dạng spam liên kết; phần lớn website không cần dùng Disavow Links. Cần bắt đầu bằng dữ liệu Search Console, xác minh phạm vi sụt giảm, kiểm tra đúng báo cáo và tìm bằng chứng liên quan đến thời điểm traffic thay đổi.

Bài học này hướng dẫn cách phân biệt Manual Actions với Security Issues, đọc Links report, kiểm tra thay đổi backlink và anchor text, nhận diện dấu hiệu link scheme, xử lý liên kết vi phạm, sử dụng Disavow đúng điều kiện và gửi yêu cầu xem xét. Mục tiêu là xác định nguyên nhân có căn cứ, khắc phục đúng phạm vi và tránh những hành động có thể làm suy giảm hiệu suất tìm kiếm thêm.

## 1. Đặt ba nhóm vấn đề vào quy trình chẩn đoán traffic drop

Traffic giảm có nhiều nguyên nhân: nhu cầu thị trường thay đổi, SERP thay đổi, đối thủ cải thiện, website lỗi kỹ thuật, nội dung không còn phù hợp, Google cập nhật hệ thống xếp hạng hoặc website bị xử lý do vi phạm chính sách. Tác vụ thủ công, bảo mật và backlink là ba nhánh cần kiểm tra, không phải lời giải mặc định cho mọi đợt sụt giảm.

| Nhóm | Bản chất | Nguồn kiểm tra chính | Hướng xử lý |
|---|---|---|---|
| Manual Action | Người đánh giá của Google xác định vi phạm chính sách spam | Search Console > Manual Actions | Sửa vi phạm và Request Review |
| Security Issue | Website bị hack hoặc có hành vi gây hại cho người dùng | Search Console > Security Issues | Làm sạch, vá lỗ hổng và Request Review |
| Link profile change | Backlink tăng, mất hoặc thay đổi cấu trúc; có thể liên quan đến link spam | Search Console Links report, backlink tools, log và lịch sử outreach | Xác minh nguồn, gỡ liên kết vi phạm khi có thể, disavow chỉ khi đủ điều kiện |

### 1.1. Trước tiên xác nhận traffic thực sự giảm

So sánh cùng nguồn và cùng định nghĩa:
- Search Console clicks và impressions.
- GA4 organic sessions và key events.
- CRM leads, qualified leads và doanh thu nếu có.
- Cùng khoảng thời gian, múi giờ và thị trường.
- Cùng nhóm trang, truy vấn, thiết bị và quốc gia.

Nếu GA4 sessions giảm nhưng Search Console clicks ổn định, có thể cần kiểm tra consent, tagging, redirect hoặc cách ghi nhận session. Nếu clicks và impressions cùng giảm, cần xem xét nhu cầu tìm kiếm, thứ hạng, indexation và thay đổi SERP.

### 1.2. Xác định phạm vi sụt giảm

Phân loại:
- Toàn website hay chỉ một thư mục.
- Một nhóm template hay một số URL.
- Branded hay non-branded queries.
- Desktop hay mobile.
- Một quốc gia hay nhiều thị trường.
- Một nhóm chủ đề hay toàn ngành.

Manual Action có thể áp dụng cho một phần website hoặc toàn site. Security Issue cũng có thể ảnh hưởng một số URL hoặc nhiều vùng. Phạm vi sụt giảm giúp xác định báo cáo cần kiểm tra trước.

### 1.3. Ghi lại mốc thời gian

Tạo timeline gồm:
- Ngày bắt đầu traffic giảm.
- Ngày phát hiện trong Search Console.
- Ngày triển khai thay đổi website.
- Ngày có sự cố bảo mật.
- Ngày thay đổi agency hoặc chiến dịch link building.
- Ngày Google thông báo tác vụ thủ công hoặc bảo mật.
- Ngày bắt đầu và kết thúc các lần xử lý.

Không suy ra nguyên nhân chỉ vì hai sự kiện xảy ra gần nhau. Timeline là cơ sở để kiểm tra giả thuyết và loại trừ nguyên nhân khác.

## 2. Phân biệt Manual Action và thay đổi thuật toán

Manual Action là quyết định xử lý thủ công của Google sau khi người đánh giá xác định một phần website không tuân thủ chính sách spam. Một phần hoặc toàn bộ website có thể bị giảm khả năng xuất hiện hoặc bị loại khỏi kết quả tìm kiếm.

Thay đổi thuật toán là kết quả của hệ thống tự động đánh giá và xếp hạng. Nó không nhất thiết tạo thông báo trong Manual Actions report.

| Đặc điểm | Manual Action | Thay đổi thuật toán/hệ thống tự động |
|---|---|---|
| Cơ chế | Có người đánh giá và áp dụng tác vụ | Hệ thống tự động xử lý hoặc xếp hạng |
| Search Console | Có thông báo trong Manual Actions report | Thường không có manual action tương ứng |
| Phạm vi | Được mô tả trong chi tiết tác vụ, có thể một phần hoặc toàn site | Có thể ảnh hưởng nhiều trang hoặc website theo hệ thống |
| Cách khắc phục | Sửa vi phạm và gửi Request Review | Chẩn đoán chất lượng, kỹ thuật, mức phù hợp và chờ hệ thống đánh giá lại |
| Review thủ công | Có quy trình yêu cầu xem xét | Không gửi reconsideration request chỉ vì nghi ngờ giảm do thuật toán |

### 2.1. Manual Actions report trống không có nghĩa website không có vấn đề

Báo cáo không có tác vụ thủ công chỉ cho biết Google hiện không hiển thị manual action cho property đó. Website vẫn có thể bị ảnh hưởng bởi:
- Hệ thống tự động chống spam.
- Thay đổi xếp hạng.
- Nội dung kém phù hợp hoặc không còn hữu ích.
- Vấn đề crawl, index hoặc canonical.
- SERP features và hành vi tìm kiếm thay đổi.
- Mất backlink có giá trị.
- Lỗi đo lường hoặc thay đổi thị trường.

Không gửi Request Review khi không có manual action cần xem xét.

### 2.2. Manual Action có thể ảnh hưởng một phần website

Chi tiết tác vụ có thể cho biết:
- Một số URL hoặc pattern URL bị ảnh hưởng.
- Một thư mục hoặc loại trang bị ảnh hưởng.
- Toàn bộ website bị ảnh hưởng.

Không mặc định mọi trang đều bị xử lý nếu báo cáo chỉ nêu một pattern. Ngược lại, cũng không chỉ sửa một URL mẫu nếu mô tả cho biết nhiều trang cùng vi phạm.

## 3. Kiểm tra Manual Actions report trong Search Console

Mở đúng property trong Google Search Console, chọn Security & Manual Actions rồi mở Manual Actions.

Kiểm tra:
- Có bao nhiêu tác vụ đang tồn tại.
- Tên và mô tả của từng tác vụ.
- Phạm vi trang bị ảnh hưởng.
- Hướng dẫn khắc phục của Google.
- Trạng thái yêu cầu xem xét trước đó nếu có.
- Thông báo liên quan trong Message Center và email.

### 3.1. Đọc mô tả trước khi sửa

Tên tác vụ chỉ là nhãn tóm tắt. Mở chi tiết và đọc phần mô tả, ví dụ pattern URL, loại nội dung hoặc dạng liên kết bị ảnh hưởng. Dùng liên kết Learn more để xem tiêu chí và hướng dẫn sửa đúng loại vi phạm.

Không áp dụng một cách xử lý chung cho mọi manual action. Ví dụ, Unnatural links to your site yêu cầu rà soát backlink; Unnatural links from your site yêu cầu kiểm tra liên kết đi ra; hacked spam cần xử lý xâm nhập và nội dung bị chèn.

### 3.2. Lưu bằng chứng trước khi sửa

Ghi lại:
- Tên tác vụ.
- Ngày thông báo.
- Phạm vi URL hoặc pattern.
- URL ví dụ.
- Các trang liên quan.
- Link report exports.
- Lịch sử thay đổi website và agency.

Lưu bản sao phục vụ điều tra và theo dõi. Không xóa dữ liệu gốc chỉ vì muốn làm báo cáo sạch.

### 3.3. Kiểm tra quyền truy cập và thông báo

Nếu không nhận được email nhưng report có tác vụ:
- Kiểm tra Search Console Messages.
- Kiểm tra email của owner.
- Kiểm tra bộ lọc thư.
- Xác nhận owner và user còn quyền.
- Kiểm tra tài khoản có bị thay đổi trái phép hay không.

Một thay đổi quyền hoặc email liên hệ không rõ nguồn có thể làm đội ngũ bỏ lỡ thông báo quan trọng.

## 4. Nhận diện các manual action có liên quan đến nội dung và liên kết

Manual Actions report có nhiều loại tác vụ. Với bài học này, cần tập trung vào các nhóm có thể liên quan trực tiếp đến hồ sơ liên kết, nội dung spam hoặc website bị lạm dụng.

### 4.1. Unnatural links to your site

Google phát hiện mô hình liên kết nhân tạo, giả tạo, gây hiểu lầm hoặc thao túng trỏ đến website. Ví dụ có thể liên quan đến:
- Mua backlink để thao túng thứ hạng.
- Dịch vụ tạo liên kết tự động.
- Mạng website được tạo chủ yếu để đặt link.
- Trao đổi link quá mức.
- Bài advertorial hoặc guest post có liên kết truyền ranking credit theo cách vi phạm chính sách.
- Anchor text thương mại được phân phối có chủ đích trên nhiều website.

Tác vụ có thể ảnh hưởng một phần hoặc toàn website tùy phạm vi Google nêu.

### 4.2. Unnatural links from your site

Google phát hiện mô hình liên kết đi ra nhằm thao túng thứ hạng, chẳng hạn:
- Bán liên kết truyền ranking credit.
- Trao đổi liên kết quá mức.
- Link quảng cáo không được qualified phù hợp.
- Link trong widget hoặc template phân phối rộng.
- Trang đối tác tạo chỉ để trao đổi backlink.

Cần kiểm tra cả nội dung biên tập, tài trợ, quảng cáo, footer, sidebar, widget và các trang do agency hoặc đối tác xuất bản.

### 4.3. Hacked content hoặc spam do bên thứ ba

Website có thể bị chèn trang, nội dung hoặc liên kết spam. Một số vấn đề được thể hiện trong Security Issues; một số dạng spam có thể liên quan đến Manual Actions. Cần đọc đúng báo cáo và không gộp hai loại xử lý.

### 4.4. Site reputation abuse hoặc nội dung spam khác

Một website có thể bị xử lý vì đăng nội dung của bên thứ ba nhằm lợi dụng tín hiệu xếp hạng của website chủ. Cần xem chính xác tác vụ và chính sách Google áp dụng ở thời điểm xử lý. Không suy luận từ việc website có nội dung tài trợ hoặc nội dung đối tác rằng tự động vi phạm; cần đánh giá mục đích, mức kiểm soát biên tập và cách triển khai.

## 5. Phân biệt Manual Actions với Security Issues

Hai báo cáo có thể cùng xuất hiện trong một sự cố, nhưng phản ánh vấn đề khác nhau.

| Tiêu chí | Manual Actions | Security Issues |
|---|---|---|
| Vấn đề | Vi phạm chính sách spam được người đánh giá xác định | Website bị hack hoặc có hành vi có thể gây hại cho người dùng |
| Ví dụ | Unnatural links, spam nội dung, hành vi thao túng | Hacked content, malware, phishing, unwanted software |
| Hệ quả | Trang hoặc website có thể giảm thứ hạng hoặc bị loại khỏi Search | Cảnh báo trong Search hoặc trình duyệt; nguy cơ với khách truy cập |
| Cách xử lý | Sửa vi phạm theo tác vụ | Làm sạch toàn website và khắc phục lỗ hổng |
| Review | Request Review trong Manual Actions | Request Review trong Security Issues |

### 5.1. Security Issues report

Mở Security Issues và xem:
- Loại sự cố.
- Mô tả.
- Ngày Google phát hiện.
- URL ví dụ.
- Hướng dẫn khắc phục.
- Trạng thái review.

Các nhóm có thể gồm:
- Hacked content.
- Malware và unwanted software.
- Social engineering.

### 5.2. URL mẫu không phải toàn bộ phạm vi

Danh sách URL trong Security Issues là mẫu giúp điều tra, không bảo đảm bao quát tất cả trang bị ảnh hưởng. Có trường hợp báo cáo không có URL ví dụ nhưng website vẫn có sự cố.

Cần kiểm tra:
- File và database.
- CMS, plugin, theme.
- Template và script.
- Redirect rules.
- Sitemap và URL mới.
- Tài khoản quản trị.
- CDN, hosting và log.

### 5.3. Không thể tái hiện cảnh báo không có nghĩa website sạch

Cảnh báo Safe Browsing có thể phụ thuộc ngữ cảnh truy cập. Quản trị viên có thể không tái hiện được trên trình duyệt hoặc mạng của mình. Dùng Security Issues report làm nguồn kiểm tra trạng thái và thực hiện xác minh kỹ thuật toàn diện.

### 5.4. Xử lý bảo mật trước khi yêu cầu review

Nếu xác nhận website bị hack:
1. Bảo vệ người truy cập và cân nhắc cách ly website.
2. Giữ snapshot, file, database và log.
3. Xác định toàn bộ phạm vi.
4. Loại bỏ mã độc và nội dung bị chèn.
5. Vá lỗ hổng, thay credential và thu hồi token bị lộ.
6. Kiểm tra lại toàn bộ URL và hành vi redirect.
7. Sau khi sạch mới gửi Security Review.

Không dùng Disavow để xử lý malware, hacked content hoặc phishing.

## 6. Hiểu Link spam và hồ sơ backlink

Backlink là liên kết từ website khác trỏ đến website của doanh nghiệp. Backlink có thể giúp người dùng khám phá nội dung và là một tín hiệu mà hệ thống tìm kiếm có thể sử dụng. Tuy nhiên, việc tạo liên kết chủ yếu nhằm thao túng thứ hạng có thể vi phạm chính sách spam.

Link spam là việc tạo liên kết đến hoặc từ website chủ yếu để thao túng thứ hạng tìm kiếm.

### 6.1. Các dạng link spam thường gặp

- Mua hoặc bán liên kết để truyền ranking credit.
- Trao đổi liên kết quá mức.
- Dùng phần mềm hoặc dịch vụ tự động tạo link.
- Bắt buộc đối tác đặt link mà không cho họ lựa chọn qualified link.
- Quảng cáo dạng text link không chặn ranking credit.
- Advertorial hoặc native advertising có link truyền ranking credit.
- Guest post, press release phân phối hàng loạt với anchor text tối ưu.
- Directory chất lượng thấp tạo chủ yếu để lấy link.
- Link ẩn trong widget được phân phối trên nhiều website.
- Link sitewide ở footer hoặc template không có mục đích biên tập.
- Bình luận diễn đàn với anchor text thương mại nhồi nhét.

### 6.2. Không phải mọi backlink kém chất lượng đều là vi phạm của website nhận link

Website có thể nhận link tự nhiên từ trang ít liên quan, trang spam hoặc nội dung do bên thứ ba tạo. Việc một domain trông xấu theo công cụ SEO bên ngoài không chứng minh chủ website đã tham gia link scheme.

Google cho biết hệ thống của họ thường tự đánh giá và bỏ qua nhiều liên kết spam. Vì vậy cần phân biệt:
- Liên kết do doanh nghiệp hoặc agency chủ động tạo.
- Liên kết trả phí hoặc trao đổi có chủ đích.
- Liên kết tự nhiên do người khác tạo.
- Liên kết spam không được doanh nghiệp kiểm soát.
- Liên kết có thể là dấu hiệu website bị xâm nhập.

### 6.3. Anchor text bất thường

Anchor text cần được xem trong ngữ cảnh. Dấu hiệu cần kiểm tra:
- Tỷ lệ anchor exact-match thương mại tăng đột biến.
- Nhiều domain dùng cùng một cụm anchor không tự nhiên.
- Anchor chứa từ khóa không liên quan ngành.
- Anchor tiếng nước ngoài không phù hợp thị trường.
- Anchor từ nội dung hack hoặc spam.
- Anchor được đặt trong footer, sidebar hoặc widget phân phối rộng.

Không có tỷ lệ anchor exact-match “an toàn” áp dụng cho mọi website. Không dùng một ngưỡng phần trăm cứng để kết luận vi phạm.

## 7. Đọc Links report trong Search Console

Mở Search Console > Links để xem các nhóm:
- External links.
- Top linked pages.
- Top linking sites.
- Top linking text.
- Internal links.

### 7.1. External links

Dùng để xem:
- Trang nào được liên kết nhiều.
- Website nào liên kết đến domain.
- Anchor text phổ biến.
- Những trang quan trọng có nhận backlink hay không.

### 7.2. Top linked pages

Kiểm tra:
- Trang nhận nhiều liên kết nhất.
- Trang nhận liên kết có đúng là tài sản quan trọng không.
- URL cũ có được redirect đúng không.
- Trang có bị xóa hoặc trả lỗi không.
- Trang đích có canonical phù hợp không.

Một trang có nhiều backlink nhưng đã trả 404 hoặc redirect không phù hợp có thể làm mất cơ hội khai thác giá trị giới thiệu và trải nghiệm người dùng.

### 7.3. Top linking sites

Kiểm tra:
- Domain có nhận diện được không.
- Domain có liên quan chủ đề hoặc thị trường không.
- Liên kết xuất hiện ở trang nào.
- Link có nằm trong nội dung biên tập hay template.
- Domain có nhiều trang spam hoặc dấu hiệu bị hack không.
- Liên kết có được tạo trong chiến dịch agency hay không.

Một domain lạ không tự động là liên kết độc hại. Cần mở trang nguồn trong môi trường an toàn và đánh giá ngữ cảnh.

### 7.4. Top linking text

Kiểm tra:
- Anchor thương hiệu.
- URL trần.
- Anchor mô tả tự nhiên.
- Anchor thương mại.
- Anchor không liên quan.
- Anchor trùng lặp bất thường.

Một anchor thương mại có thể hợp lý trong bài đánh giá hoặc bài so sánh. Điều cần xem là quy mô, ngữ cảnh, mục đích và cách phân phối.

### 7.5. Internal links

Links report cũng có thể giúp xem trang nào nhận liên kết nội bộ. Khi traffic giảm ở một nhóm landing page, kiểm tra xem:
- Trang có bị mất internal links quan trọng không.
- Menu hoặc breadcrumb có thay đổi không.
- Trang có còn được liên kết từ nội dung liên quan không.
- Các URL canonical có được liên kết nhất quán không.

Mất internal links không phải backlink profile change bên ngoài, nhưng có thể là một nguyên nhân kỹ thuật đồng thời cần kiểm tra.

## 8. Hiểu giới hạn của Links report

Links report là dữ liệu mẫu để hiểu tổng quan, không phải danh sách đầy đủ mọi backlink mà Google biết.

Một số giới hạn:
- Mỗi bảng có giới hạn tối đa 1.000 dòng; website có nhiều liên kết có thể bị cắt dữ liệu.
- Dữ liệu có thể bị gộp hoặc chuẩn hóa.
- Một số URL bị bỏ qua do không index hoặc trùng lặp.
- Link report chứa các liên kết Google từng tìm thấy; liên kết có thể đã bị gỡ hoặc trang nguồn không còn tồn tại.
- Báo cáo không cho biết một liên kết có rel=nofollow hay không.
- Domain được nhóm theo root domain; subdomain và giao thức có thể được gộp.
- Thứ tự và số lượng không phải bản kiểm kê chính xác toàn bộ backlink.

### 8.1. Export dữ liệu

Có thể xuất:
- Top linking sites.
- Latest links.
- External links.
- Top linked pages.
- Top linking text.

Dùng export để xây bảng điều tra, nhưng ghi rõ đây là dữ liệu Search Console sample và có giới hạn. Có thể bổ sung dữ liệu từ backlink provider để tìm thêm URL, nhưng không xem dữ liệu của một công cụ bên thứ ba là sự thật đầy đủ.

### 8.2. Vì sao dữ liệu các công cụ khác nhau?

Các công cụ có:
- Crawler riêng.
- Tần suất crawl khác nhau.
- Chỉ mục backlink khác nhau.
- Cách chuẩn hóa URL và domain khác nhau.
- Thời điểm phát hiện khác nhau.
- Chỉ số đánh giá chất lượng riêng.

Không cộng số backlink từ nhiều công cụ thành một tổng duy nhất nếu chưa xử lý trùng lặp và khác biệt định nghĩa.

## 9. Điều tra biến động backlink theo thời gian

Khi traffic giảm, so sánh hồ sơ liên kết trước và sau thời điểm xảy ra vấn đề.

### 9.1. Backlink mới tăng đột biến

Có thể đến từ:
- Một bài báo hoặc nội dung viral.
- Một chiến dịch PR.
- Một sản phẩm được nhiều nơi nhắc đến.
- Một chiến dịch link building.
- Link spam tự động.
- Website bị hack hoặc bị scrape.

Cần xác định nguồn, trang đích, anchor và mục đích. Đừng kết luận traffic giảm do backlink tăng cùng thời điểm.

### 9.2. Backlink bị mất

Kiểm tra:
- Domain nguồn đã ngừng hoạt động chưa.
- Trang nguồn bị xóa hay chuyển hướng.
- Liên kết có bị gỡ trong đợt chỉnh sửa nội dung.
- Trang đích của doanh nghiệp có đổi URL không.
- Redirect hoặc canonical có làm thay đổi đích.
- Một đối tác hoặc nhà xuất bản đã xóa link.
- Link từng đến trang có giá trị cao hay chỉ là liên kết ít tác động.

Mất một số backlink tự nhiên là bình thường. Chỉ ưu tiên điều tra sâu khi có quy mô, thời điểm và trang đích liên quan đến mức sụt giảm đáng kể.

### 9.3. Thay đổi anchor text

So sánh:
- Anchor thương hiệu trước/sau.
- Anchor exact-match thương mại.
- Anchor chung chung.
- Anchor tiếng nước ngoài.
- Anchor không liên quan.
- Tỷ lệ anchor theo từng domain và landing page.

Sự thay đổi có thể đến từ nội dung nguồn được biên tập lại. Cần xem trang cụ thể thay vì chỉ nhìn tổng số.

### 9.4. Thay đổi trang đích

Kiểm tra liên kết có còn trỏ đến:
- URL hiện hành.
- URL đã redirect.
- URL 404/410.
- Trang canonical khác.
- Trang không còn phù hợp nội dung.
- Trang có vấn đề index.

Nếu backlink chất lượng trỏ đến URL cũ, có thể cần khôi phục hoặc redirect đến trang thay thế thực sự tương đương.

## 10. Đánh giá một backlink đáng nghi theo ngữ cảnh

Không có một chỉ số “độ độc hại” phổ quát được Google công nhận. Đánh giá cần dựa trên bằng chứng.

### 10.1. Nguồn và nội dung trang

Xem:
- Trang có tồn tại thật không.
- Nội dung có giá trị cho người đọc không.
- Chủ đề có liên quan không.
- Website có dấu hiệu bị hack hoặc tự động tạo nội dung không.
- Trang có nhiều outbound links không liên quan không.
- Nội dung có được tạo chỉ để đặt liên kết không.

### 10.2. Vị trí liên kết

Phân biệt:
- Link trong nội dung biên tập.
- Link trong trang tài trợ.
- Link quảng cáo.
- Link footer/sidebar.
- Link trong widget.
- Link bình luận hoặc profile.
- Link trong directory.

Vị trí không tự quyết định vi phạm. Một link footer có thể là điều hướng hợp lệ, trong khi link trong bài viết cũng có thể là paid link vi phạm nếu được mua để truyền ranking credit.

### 10.3. Anchor và trang đích

Xem:
- Anchor có mô tả đúng nội dung không.
- Anchor có bị nhồi từ khóa không.
- Trang đích có liên quan không.
- Nhiều domain có dùng anchor giống hệt nhau không.
- Link có được tạo theo brief hoặc hợp đồng không.

### 10.4. Mục đích và lịch sử tạo link

Đây thường là phần quan trọng nhất:
- Có thanh toán hoặc đổi hàng/dịch vụ không?
- Có yêu cầu đối tác phải đặt link không?
- Agency có dùng network hoặc automated service không?
- Có cam kết số lượng backlink/anchor cụ thể không?
- Link có được tạo qua chiến dịch biên tập hợp pháp hay không?
- Đối tác có quyền chọn nofollow/sponsored không?

Không thể xác định ý định chỉ từ một URL. Cần đối chiếu hợp đồng, email, invoice và lịch sử chiến dịch.

## 11. Phân biệt biến động tự nhiên, negative SEO và link scheme do chính mình tạo

### 11.1. Backlink spam không được yêu cầu

Website có thể nhận hàng loạt link từ domain chất lượng thấp mà không tham gia tạo ra. Điều này không đủ để kết luận website bị phạt hoặc cần disavow.

Google cho biết các hệ thống thường tự đánh giá và bỏ qua nhiều liên kết spam từ website bên thứ ba. Trước khi hành động, cần kiểm tra Manual Actions report và bằng chứng về link scheme.

### 11.2. Negative SEO

Negative SEO là nỗ lực của bên ngoài nhằm gây ảnh hưởng tiêu cực đến website, ví dụ tạo link spam hoặc nội dung giả mạo. Không nên coi mọi đợt tăng backlink bất thường là negative SEO; cần xác minh:
- Có bằng chứng hoạt động phối hợp không.
- Anchor và trang nguồn có mô hình nhân tạo không.
- Có Manual Action liên quan không.
- Có lịch sử agency hoặc chiến dịch không.
- Có sự cố bảo mật hay chiếm quyền không.

### 11.3. Link scheme do doanh nghiệp hoặc agency tạo

Nếu doanh nghiệp hoặc nhà cung cấp đã mua link, trao đổi link quá mức hoặc dùng dịch vụ tự động, cần xử lý như một vấn đề thực tế, không đổ cho negative SEO.

Thu thập:
- Danh sách publisher.
- Hợp đồng và invoice.
- Brief anchor text.
- Báo cáo agency.
- Ngày tạo link.
- Người phê duyệt.
- Cách thức thanh toán hoặc trao đổi.

### 11.4. Không suy luận nguyên nhân từ tương quan thời gian

Ví dụ, traffic giảm cùng tuần backlink tăng 10.000 link không chứng minh số link mới gây ra traffic drop. Cần kiểm tra Manual Action, xu hướng theo trang/truy vấn, thay đổi SERP, indexation và các yếu tố đồng thời.

## 12. Kiểm tra link spam theo chính sách Google

Đọc chính sách Link Spam và đối chiếu cách website có được liên kết.

Các câu hỏi:
- Có trả tiền hoặc trao đổi lợi ích để nhận link truyền ranking credit không?
- Có yêu cầu publisher dùng anchor text chính xác không?
- Có tạo link hàng loạt qua phần mềm hoặc dịch vụ không?
- Có trao đổi link quá mức không?
- Có bài tài trợ hoặc quảng cáo mà link không được qualified không?
- Có link trong widget hoặc template phân phối trên nhiều site không?
- Có nội dung chất lượng thấp được tạo chủ yếu để lấy backlink không?

### 12.1. Paid placement và quảng cáo

Quảng cáo, tài trợ hoặc sponsorship là hoạt động kinh tế bình thường. Vấn đề phát sinh khi liên kết được dùng để thao túng thứ hạng và truyền ranking credit không được qualified phù hợp.

Với liên kết trả phí hoặc tài trợ, dùng rel=sponsored là cách Google khuyến nghị; rel=nofollow vẫn có thể được dùng theo hướng dẫn. Không cần xóa mọi liên kết tài trợ nếu chúng được đánh dấu đúng và phục vụ người dùng.

### 12.2. Guest post và bài PR

Guest post hoặc bài PR không tự động vi phạm. Cần xem:
- Nội dung có giá trị biên tập không.
- Bài có được tạo chủ yếu để phát tán anchor tối ưu không.
- Có trả tiền để link truyền ranking credit không.
- Publisher có quyền qualified link không.
- Bài có được phân phối hàng loạt trên nhiều website không.

Nếu là placement trả phí, cần xử lý thuộc tính liên kết theo chính sách và không dùng chiến dịch như một cách mua PageRank.

### 12.3. Link từ widget và footer

Một liên kết trong widget hoặc footer được phân phối trên hàng trăm website có thể tạo mô hình link không tự nhiên nếu mục đích chính là thao túng thứ hạng. Cần đánh giá mục đích, quy mô và thuộc tính liên kết.

## 13. Xử lý Unnatural links to your site

Khi Manual Actions report nêu Unnatural links to your site, hãy làm theo trình tự.

### 13.1. Xuất danh sách liên kết

Từ Search Console Links report:
- Export Top linking sites.
- Export Latest links.
- Xem Top linked pages.
- Xem Top linking text.

Nếu dữ liệu lớn, ưu tiên kiểm tra:
- Domain có số lượng link lớn.
- Liên kết được phát hiện gần đây.
- Anchor thương mại bất thường.
- Trang đích bị ảnh hưởng.
- Publisher nằm trong chiến dịch link building trước đây.

### 13.2. Phân loại liên kết

Tạo các nhóm:
- Natural/editorial.
- Paid/sponsored.
- Reciprocal exchange.
- Automated/network.
- Sitewide/widget.
- User-generated.
- Unknown/needs review.

Mỗi dòng nên có:
- Source domain.
- Source URL.
- Target URL.
- Anchor.
- Ngày phát hiện.
- Loại liên kết.
- Bằng chứng.
- Người xử lý.
- Trạng thái gỡ/qualified/disavow.

### 13.3. Ưu tiên xử lý liên kết vi phạm có bằng chứng

Không đưa mọi backlink có Domain Rating thấp hoặc Spam Score cao vào danh sách xử lý. Chỉ đánh dấu vi phạm khi có bằng chứng về link scheme hoặc liên kết được tạo để thao túng.

### 13.4. Liên hệ publisher để gỡ hoặc qualified link

Với liên kết vi phạm:
1. Xác định người quản trị publisher.
2. Gửi yêu cầu gỡ liên kết.
3. Nếu link có lý do thương mại hợp lệ nhưng không nên truyền ranking credit, yêu cầu qualified bằng rel=sponsored hoặc rel=nofollow.
4. Ghi lại ngày gửi, phản hồi và kết quả.
5. Lưu bằng chứng.

Nếu không thể gỡ, ghi rõ lý do và chuyển sang đánh giá Disavow nếu đủ điều kiện.

### 13.5. Không xóa liên kết tự nhiên

Không yêu cầu publisher gỡ các liên kết biên tập hợp lệ chỉ vì anchor có chứa từ khóa hoặc domain có chỉ số bên thứ ba thấp. Việc gỡ nhầm liên kết tốt có thể làm mất referral traffic và sự công nhận tự nhiên.

## 14. Xử lý Unnatural links from your site

Nếu tác vụ nói về liên kết đi ra, kiểm tra website của doanh nghiệp.

### 14.1. Rà soát các trang có link trả phí hoặc trao đổi

Kiểm tra:
- Advertorial.
- Bài tài trợ.
- Guest post.
- Trang đối tác.
- Trang tài nguyên.
- Footer/sidebar.
- Widget.
- Template dùng chung.
- Nội dung do bên thứ ba đăng.

### 14.2. Sửa liên kết

Tùy mục đích:
- Gỡ link không còn cần thiết.
- Qualified link trả phí bằng rel=sponsored.
- Có thể dùng rel=nofollow khi phù hợp.
- Giữ liên kết biên tập hợp lệ.
- Sửa anchor text gây hiểu nhầm.
- Xóa các trang chỉ tồn tại để trao đổi link.

### 14.3. Kiểm tra toàn bộ phạm vi

Nếu một widget được cài trên nhiều template hoặc website đối tác, phải kiểm tra mọi vị trí phân phối. Chỉ sửa một bài viết không đủ nếu cùng một link vẫn còn trong footer hoặc widget.

### 14.4. Ghi nhận bằng chứng

Lưu:
- URL trang đã sửa.
- Link cũ và mới.
- Thuộc tính rel sau khi sửa.
- Ngày publish.
- Người phê duyệt.
- Số lượng trang đã rà soát.
- Kết quả kiểm tra lại.

## 15. Khi nào nên dùng Disavow Links?

Disavow là chức năng nâng cao để thông báo với Google rằng website muốn bỏ qua một số liên kết hoặc domain nhất định khi đánh giá liên kết trỏ đến website.

Google khuyến nghị đa số website không cần dùng công cụ này vì hệ thống có thể tự đánh giá nhiều liên kết spam. Chỉ cân nhắc Disavow khi đồng thời có:
1. Số lượng đáng kể liên kết spam, nhân tạo hoặc chất lượng thấp trỏ đến website.
2. Các liên kết đó đã gây Manual Action hoặc có khả năng rõ ràng dẫn đến Manual Action.

Nếu chỉ thấy một số backlink lạ, domain có chỉ số thấp hoặc một đợt link spam tự phát mà không có bằng chứng liên quan đến link scheme do website kiểm soát, không nên tự động disavow.

### 15.1. Ưu tiên gỡ liên kết trước

Google khuyến nghị cố gắng gỡ liên kết vi phạm khỏi website nguồn trước. Disavow là bước cân nhắc khi không thể gỡ hoặc yêu cầu publisher không được đáp ứng.

Blindly disavow toàn bộ backlink không phải là nỗ lực khắc phục tốt và có thể làm hại hiệu suất tìm kiếm nếu vô tình loại bỏ liên kết tự nhiên.

### 15.2. Không dùng Disavow để xử lý mọi traffic drop

Không dùng công cụ này chỉ vì:
- Traffic giảm.
- Có backlink từ domain mới.
- Một công cụ SEO gắn nhãn toxic.
- Anchor text có từ khóa.
- Đối thủ có nhiều backlink hơn.
- Không có Manual Action nhưng đang nghi ngờ thuật toán.

Trước tiên phải xác định có vấn đề link scheme đáng kể và có rủi ro manual action hay không.

### 15.3. Giới hạn property

Disavow Links tool không hỗ trợ Domain property. Nếu cần dùng công cụ, phải chọn URL-prefix property phù hợp và xác nhận quyền owner.

## 16. Chuẩn bị file Disavow cẩn thận

Khi đã xác định đủ điều kiện, tạo file văn bản UTF-8 hoặc ASCII, đuôi .txt.

Mỗi dòng ghi một URL hoặc domain:
- URL cụ thể để loại một trang nguồn.
- Dùng tiền tố domain: để loại cả domain hoặc subdomain.

Ví dụ minh họa:

~~~text
# Một trang nguồn cần disavow
https://spam.example/page-with-paid-link

# Một domain cần disavow
domain:link-network.example
~~~

Ví dụ chỉ minh họa cú pháp, không phải danh sách domain nên disavow.

### 16.1. Chọn URL hay domain

Dùng URL khi:
- Chỉ một trang cụ thể vi phạm.
- Các trang khác trên cùng domain có thể hợp lệ.
- Có thể xác định chính xác URL nguồn.

Dùng domain khi:
- Nhiều trang trong cùng domain tham gia link scheme.
- Có bằng chứng rõ rằng toàn domain cần được loại.
- Việc loại từng URL không thực tế.

Không disavow domain gốc chỉ vì một trang của domain đó có liên kết không phù hợp.

### 16.2. Kiểm tra file trước khi upload

- Mỗi dòng một URL hoặc domain.
- Dùng domain: đúng cú pháp.
- Không đưa URL đích trên website của mình vào file.
- Không đưa backlink tự nhiên.
- Không dùng wildcard hoặc path prefix để loại toàn bộ thư mục; công cụ nhận URL cụ thể hoặc domain.
- Giữ file trong giới hạn 100.000 dòng và 2 MB.
- Giữ bản sao của danh sách cũ.

### 16.3. Upload thay thế danh sách hiện tại

Upload một file mới cho property sẽ thay thế danh sách disavow trước đó của property đó. Trước khi upload, phải hợp nhất các mục cần giữ và các mục mới đã được xác minh.

Không upload một file chỉ chứa các domain mới nếu muốn tiếp tục giữ danh sách đã disavow trước đó.

### 16.4. Disavow không xóa backlink khỏi Links report

Các liên kết bị disavow vẫn có thể xuất hiện trong Links report. Công cụ chỉ gửi chỉ thị xử lý liên kết cho Google, không xóa trang nguồn hoặc backlink trên Internet.

Google cần thời gian crawl lại và xử lý. Không kỳ vọng traffic thay đổi ngay sau khi upload.

## 17. Phân biệt xử lý backlink và yêu cầu xem xét Manual Action

Sau khi xử lý link scheme, cần xác minh đã sửa toàn bộ vi phạm được nêu trong Manual Actions report.

### 17.1. Điều kiện trước khi Request Review

- Đã rà soát tất cả URL và domain liên quan.
- Đã gỡ liên kết vi phạm khi có thể.
- Đã qualified các link trả phí hoặc tài trợ phù hợp.
- Đã disavow phần còn lại nếu đủ điều kiện.
- Đã sửa các chương trình hoặc quy trình tạo link vi phạm.
- Đã chấm dứt dịch vụ link building không phù hợp.
- Có bằng chứng về các nỗ lực xử lý.

### 17.2. Nội dung yêu cầu xem xét

Một yêu cầu tốt cần:
1. Giải thích chính xác vi phạm đã xảy ra.
2. Mô tả các bước đã thực hiện.
3. Cung cấp bằng chứng và kết quả.
4. Giải thích các liên kết chưa gỡ được và cách xử lý.
5. Nêu thay đổi trong quy trình nội bộ để tránh lặp lại.

Không chỉ viết “đã disavow tất cả backlink”. Cần thể hiện đã hiểu nguyên nhân và sửa cách tạo liên kết.

### 17.3. Không gửi lặp lại khi yêu cầu đang được xử lý

Sau khi gửi, theo dõi trạng thái trong Search Console và email. Không gửi yêu cầu mới trước khi có kết quả của yêu cầu đang mở.

Các review có thể mất vài ngày hoặc vài tuần; trường hợp liên quan đến liên kết có thể lâu hơn. Không cam kết một mốc cố định.

## 18. Request Review cho Security Issues là quy trình riêng

Nếu website bị hack hoặc phân phối nội dung nguy hiểm, phải xử lý bảo mật trước.

### 18.1. Các bước làm sạch

- Bảo vệ khách truy cập.
- Sao lưu bằng chứng và log.
- Tìm toàn bộ URL, file, database và template bị ảnh hưởng.
- Loại bỏ mã độc, nội dung spam, redirect và tài khoản trái phép.
- Vá CMS, plugin, theme, server hoặc ứng dụng.
- Thu hồi credential, token và session.
- Kiểm tra lại hành vi website trên nhiều thiết bị và nguồn truy cập.

### 18.2. Gửi Security Review

Chỉ gửi khi:
- Tất cả issue trong báo cáo đã được xử lý.
- Toàn bộ phạm vi đã được làm sạch.
- Website đã được kiểm tra lại.
- Có mô tả cụ thể về cách xử lý từng loại sự cố.

Review bảo mật không thay thế Request Review của Manual Actions. Nếu cả hai báo cáo đều có vấn đề, phải xử lý và gửi yêu cầu tương ứng cho từng báo cáo.

## 19. Khi không có Manual Action hoặc Security Issue

Nếu hai báo cáo đều sạch, vẫn cần tiếp tục chẩn đoán traffic drop. Không tạo Disavow file để “phòng ngừa” khi chưa đủ điều kiện.

### 19.1. Kiểm tra thay đổi xếp hạng và nhu cầu

- Query nào giảm impressions?
- Query nào giảm clicks nhưng impressions ổn định?
- Average position thay đổi ra sao?
- Branded và non-branded khác nhau thế nào?
- Có mùa vụ hoặc nhu cầu ngành giảm không?
- SERP có thêm AI Overviews, local pack, video hoặc quảng cáo không?

### 19.2. Kiểm tra kỹ thuật và index

- URL có bị noindex không?
- Canonical có trỏ sai không?
- robots.txt có chặn crawler không?
- Redirect có thay đổi không?
- Server có 5xx hoặc timeout không?
- Sitemap có bị sửa không?
- Trang quan trọng có bị deindex không?

### 19.3. Kiểm tra nội dung và đối thủ

- Nội dung có lỗi thời không?
- Search intent có thay đổi không?
- Đối thủ có nội dung tốt hơn không?
- Có trang mới cạnh tranh cùng query không?
- Internal links có thay đổi không?
- Trang có bị cannibalization không?

### 19.4. Kiểm tra backlink có mất giá trị

Ngay cả khi không có vi phạm, traffic có thể giảm nếu website mất một số liên kết biên tập có giá trị hoặc trang nguồn bị gỡ. Kiểm tra trang đích, referral traffic và thời điểm mất link. Không giả định một liên kết mất đi gây ra mức giảm tương ứng; cần xem nhiều tín hiệu cùng lúc.

## 20. Tình huống thực hành: Manual Action do Unnatural links to your site

Một website dịch vụ B2B giảm organic clicks trong nhiều tuần. Search Console hiển thị Manual Action: Unnatural links to your site.

Đội ngũ phát hiện agency cũ từng triển khai:
- Guest post trên một mạng website không liên quan.
- Anchor text exact-match lặp lại.
- Bài tài trợ trả phí nhưng không qualified link.
- Một số liên kết được đặt trên footer và widget của nhiều site.

### 20.1. Điều tra

- Xuất Top linking sites và Latest links.
- Đối chiếu danh sách với báo cáo agency và invoice.
- Xác định URL nguồn, anchor và trang đích.
- Phân biệt link tự nhiên với link trong chiến dịch.
- Ghi lại các domain và trang có bằng chứng vi phạm.

### 20.2. Khắc phục

- Dừng dịch vụ link building vi phạm.
- Liên hệ publisher để gỡ các link trả phí hoặc link scheme.
- Qualified link tài trợ hợp lệ khi publisher tiếp tục giữ nội dung.
- Ghi nhận các trường hợp không thể gỡ.
- Chỉ disavow các liên kết còn lại đủ điều kiện.
- Kiểm tra lại danh sách và file trước khi upload.

### 20.3. Request Review

Mô tả:
- Agency đã thực hiện loại chiến dịch nào.
- Những domain và URL nào đã được rà soát.
- Link nào đã gỡ hoặc qualified.
- Link nào không thể gỡ và đã disavow.
- Quy trình lựa chọn publisher và phê duyệt agency đã thay đổi thế nào.

### 20.4. Theo dõi

Theo dõi trạng thái review và organic performance. Việc manual action được gỡ không đảm bảo traffic quay lại ngay mức cũ; thứ hạng còn phụ thuộc chất lượng nội dung, cạnh tranh, hệ thống xếp hạng và các yếu tố khác.

## 21. Tình huống thực hành: Backlink spam tăng đột biến nhưng không có Manual Action

Một website thương mại điện tử nhận 8.000 backlink mới từ nhiều domain lạ trong một tuần. Phần lớn anchor là từ khóa không liên quan. Traffic organic giảm 12% trong cùng giai đoạn, nhưng Manual Actions và Security Issues đều hiển thị không có vấn đề.

### 21.1. Không kết luận ngay

Cần kiểm tra:
- Có ai trong công ty hoặc agency mua link không?
- Các trang nguồn có thực sự tồn tại không?
- Link có được tạo từ nội dung spam tự động không?
- Các trang nguồn có bị hack không?
- Link có trỏ đến trang nào?
- Có bằng chứng Manual Action không?
- Traffic giảm ở branded hay non-branded?
- Có cập nhật thuật toán hoặc thay đổi SERP cùng thời điểm không?

### 21.2. Quyết định

Nếu không có bằng chứng doanh nghiệp tham gia link scheme và không có manual action hoặc nguy cơ rõ ràng, không tự động disavow hàng nghìn domain chỉ vì chúng lạ hoặc có điểm spam cao.

Tiếp tục:
- Theo dõi Manual Actions.
- Theo dõi Links report.
- Kiểm tra Security Issues.
- Điều tra các chiến dịch agency.
- Phân tích nguyên nhân traffic drop độc lập với đợt backlink tăng.

### 21.3. Bài học

Backlink spam xuất hiện trên Internet không tự chứng minh website nhận link đã vi phạm. Disavow sai có thể loại bỏ liên kết tự nhiên và làm giảm hiệu suất tìm kiếm.

## 22. Tình huống thực hành: Security Issue do hacked content và link injection

Một website nội dung bị chèn hàng nghìn URL spam. Một số trang cũ còn chứa link ẩn đến domain lạ. Search Console có Security Issue về hacked content; traffic giảm mạnh ở nhiều thư mục.

### 22.1. Điều tra

- Kiểm tra Security Issues và URL mẫu.
- Kiểm tra Manual Actions riêng.
- Tìm URL injection trong sitemap, database và log.
- Kiểm tra file CMS, plugin, theme và template.
- Kiểm tra tài khoản admin và token xác minh.
- Kiểm tra redirect theo thiết bị và referrer.

### 22.2. Khắc phục

- Cách ly website nếu nội dung độc hại còn được phục vụ.
- Giữ snapshot và log.
- Làm sạch toàn bộ file, database và template.
- Gỡ URL spam và link injection.
- Vá lỗ hổng.
- Thay credential và thu hồi session.
- Xác minh lại mọi URL bị ảnh hưởng.

### 22.3. Yêu cầu review

Sau khi website sạch, gửi Security Review trong Security Issues. Nếu Manual Actions cũng có tác vụ riêng, xử lý và Request Review ở báo cáo đó.

Không dùng Disavow để thay thế việc loại bỏ mã độc hoặc nội dung bị hack.

## 23. Xây dựng quy trình theo dõi link profile định kỳ

Không cần phản ứng với mọi backlink mới. Cần có quy trình để nhận diện thay đổi có ý nghĩa.

### 23.1. Theo dõi các chỉ số

- Referring domains mới.
- Referring domains bị mất.
- Backlink mới và backlink mất.
- Trang đích nhận link.
- Anchor text.
- Link sitewide.
- Link từ chiến dịch đã biết.
- Referral sessions.
- Manual Actions status.

### 23.2. Theo dõi theo sự kiện

Rà soát sâu khi:
- Traffic giảm mạnh và có Manual Action.
- Agency vừa kết thúc hợp đồng.
- Backlink tăng bất thường từ chiến dịch không rõ.
- Website bị hack.
- Trang đích có nhiều backlink bị xóa.
- Anchor text thay đổi đột biến.
- Một publisher lớn gỡ bài hoặc link.

### 23.3. Lưu lịch sử chiến dịch

Mỗi chiến dịch PR/outreach cần ghi:
- Publisher.
- URL bài viết.
- Ngày xuất bản.
- Trang đích.
- Anchor dự kiến.
- Có trả phí/tài trợ không.
- Thuộc tính rel.
- Người phê duyệt.
- Referral traffic hoặc kết quả.
- Trạng thái hiện tại.

Dữ liệu này giúp phân biệt liên kết biên tập tự nhiên với liên kết được tạo theo hợp đồng.

### 23.4. Quản lý agency

Trong hợp đồng và quy trình:
- Không cam kết mua số lượng backlink để thao túng thứ hạng.
- Yêu cầu công khai publisher và phương pháp.
- Có quyền từ chối nguồn không phù hợp.
- Lưu báo cáo link placement.
- Kiểm tra rel cho paid placement.
- Có điều khoản bàn giao và hỗ trợ gỡ link vi phạm.

## 24. Mẫu báo cáo chẩn đoán Manual Action, Security và Link Profile

Một báo cáo điều tra có thể dùng cấu trúc:

### 24.1. Tóm tắt sự cố

- Ngày bắt đầu traffic drop.
- Mức giảm clicks/impressions/sessions.
- Thị trường, device và nhóm trang ảnh hưởng.
- Manual Actions status.
- Security Issues status.
- Các thay đổi backlink đáng chú ý.

### 24.2. Bằng chứng

| Nhóm | Bằng chứng | Phạm vi | Kết luận hiện tại |
|---|---|---|---|
| Manual Action | Tên tác vụ, thông báo, URL pattern | Một phần/toàn site | Có/không |
| Security | Loại issue, URL mẫu, log | URL/thư mục/host | Có/không |
| Backlink | Domain, source URL, anchor, thời điểm | Nhóm link/landing page | Cần xác minh/vi phạm/biến động tự nhiên |
| Technical | Crawl, index, status code, canonical | URL/template | Có/không |
| Market/SERP | Query demand, đối thủ, SERP features | Thị trường/intent | Có/không |

### 24.3. Phân tích nguyên nhân

Mỗi giả thuyết nên ghi:
- Bằng chứng ủng hộ.
- Bằng chứng phản bác.
- Phạm vi tác động.
- Mức độ tin cậy.
- Dữ liệu còn thiếu.
- Bước xác minh tiếp theo.

### 24.4. Kế hoạch khắc phục

- Hành động.
- Người chịu trách nhiệm.
- Ngày hoàn thành.
- Bằng chứng sau sửa.
- Trạng thái review.
- Chỉ số theo dõi sau xử lý.

Không ghi “backlink xấu gây traffic drop” nếu chưa có bằng chứng đủ mạnh.

## 25. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Coi mọi traffic drop là penalty | Có nhiều nguyên nhân khác | Xác định phạm vi và kiểm tra dữ liệu |
| Gộp Manual Actions với Security Issues | Hai báo cáo xử lý hai loại vấn đề khác nhau | Kiểm tra và xử lý riêng |
| Thấy backlink lạ là disavow | Google tự xử lý nhiều link spam | Chỉ disavow khi đủ điều kiện |
| Dùng Spam Score bên thứ ba làm bằng chứng | Không phải chỉ số manual action của Google | Kiểm tra ngữ cảnh và nguồn link |
| Disavow toàn bộ backlink | Có thể loại nhầm link tự nhiên | Rà soát và phân loại |
| Không thử gỡ link trước | Thiếu nỗ lực khắc phục thực tế | Liên hệ publisher và lưu bằng chứng |
| Chỉ sửa URL mẫu trong Security Issues | URL mẫu không đầy đủ | Kiểm tra toàn bộ phạm vi |
| Gửi review khi chưa sạch | Review có thể bị từ chối hoặc kéo dài | Xác minh toàn bộ issue trước |
| Gửi Request Review sai báo cáo | Không giải quyết đúng vấn đề | Manual Action và Security Review riêng |
| Không kiểm tra link do agency tạo | Bỏ sót nguyên nhân có thể kiểm soát | Đối chiếu hợp đồng, invoice, campaign log |
| Upload file disavow mới không hợp nhất | Danh sách cũ có thể bị thay thế | Hợp nhất và kiểm tra file trước upload |
| Không theo dõi sau review | Không phát hiện tái diễn | Theo dõi report, traffic và link profile |

## 26. Checklist chẩn đoán và xử lý

### Xác nhận traffic drop
- [ ] So sánh Search Console clicks và impressions.
- [ ] Đối chiếu GA4 sessions và CRM outcomes.
- [ ] Phân tích theo page, query, device, country và intent.
- [ ] Ghi ngày bắt đầu và phạm vi sụt giảm.
- [ ] Lập timeline các thay đổi.

### Manual Actions
- [ ] Kiểm tra Manual Actions report.
- [ ] Đọc đúng loại tác vụ.
- [ ] Xác định phạm vi URL.
- [ ] Lưu thông báo và bằng chứng.
- [ ] Kiểm tra Message Center và email.
- [ ] Sửa toàn bộ vi phạm.
- [ ] Kiểm tra Google có thể truy cập trang.
- [ ] Chỉ gửi Request Review sau khi hoàn tất.
- [ ] Không gửi lặp khi yêu cầu đang chờ.

### Security Issues
- [ ] Kiểm tra Security Issues report.
- [ ] Kiểm tra hacked content, malware và social engineering.
- [ ] Không coi URL mẫu là toàn bộ phạm vi.
- [ ] Kiểm tra file, database, CMS và tài khoản.
- [ ] Giữ snapshot và log.
- [ ] Làm sạch và vá lỗ hổng.
- [ ] Thu hồi credential và token.
- [ ] Kiểm tra redirect và nội dung trên nhiều điều kiện.
- [ ] Gửi Security Review riêng khi đã sạch.

### Backlink profile
- [ ] Export Links report và ghi giới hạn dữ liệu.
- [ ] Kiểm tra Top linking sites/pages/text.
- [ ] Phân tích link mới và link mất.
- [ ] Kiểm tra anchor và landing page.
- [ ] Đối chiếu với agency, hợp đồng và chiến dịch.
- [ ] Phân biệt natural links và link scheme.
- [ ] Không kết luận chỉ từ điểm spam của công cụ ngoài.
- [ ] Gỡ hoặc qualified link vi phạm khi có thể.
- [ ] Chỉ dùng Disavow khi đủ điều kiện.
- [ ] Kiểm tra file và danh sách cũ trước khi upload.
- [ ] Lưu bằng chứng và theo dõi sau xử lý.

## 27. Tài liệu tham khảo chính thức

- [Google Search Console Help – Manual actions report](https://support.google.com/webmasters/answer/9044175): định nghĩa manual action, phạm vi ảnh hưởng, các loại tác vụ và quy trình Request Review.
- [Google Search Console Help – Security issues report](https://support.google.com/webmasters/answer/9044101): hacked content, malware, social engineering, URL mẫu và quy trình Security Review.
- [Google Search Central – Spam policies for Google web search](https://developers.google.com/search/docs/essentials/spam-policies): định nghĩa link spam, ví dụ vi phạm, paid links, hidden links và các hành vi thao túng.
- [Google Search Console Help – Links report](https://support.google.com/webmasters/answer/9049606): dữ liệu external links, internal links, top linking sites, top linking text và giới hạn của báo cáo.
- [Google Search Console Help – Disavow links to your site](https://support.google.com/webmasters/answer/2648487): điều kiện sử dụng Disavow, định dạng file, giới hạn property và cách upload.
- [Google Search Central – Site position in Google Search FAQ](https://developers.google.com/search/help/site-position-in-search-faq): hướng dẫn chung khi vị trí tìm kiếm thay đổi và cách hiểu về liên kết tự nhiên.

Khi organic traffic giảm, hãy kiểm tra Manual Actions, Security Issues và link profile như ba nhánh điều tra riêng. Manual Action cần sửa đúng vi phạm và gửi Request Review; Security Issue cần làm sạch toàn bộ website, vá nguyên nhân xâm nhập rồi gửi Security Review; backlink cần được đánh giá theo nguồn, mục đích, anchor, trang đích và lịch sử tạo. Một vài backlink lạ hoặc điểm spam từ công cụ bên thứ ba không đủ để kết luận website bị phạt hay cần Disavow. Kết luận tốt phải dựa trên phạm vi ảnh hưởng, bằng chứng và dữ liệu trước/sau xử lý, đồng thời tiếp tục kiểm tra các nguyên nhân kỹ thuật, thị trường và nội dung khác.
