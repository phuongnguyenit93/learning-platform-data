# Kiểm tra website bị xâm nhập, chèn nội dung và chuyển hướng độc hại

Website bị xâm nhập có thể vẫn mở bình thường với chủ sở hữu nhưng đồng thời phục vụ nội dung mà doanh nghiệp không tạo ra, chèn liên kết spam, tạo hàng nghìn URL lạ hoặc chuyển một phần khách truy cập sang website nguy hiểm. Những thay đổi này có thể chỉ xuất hiện khi người dùng đến từ Google Search, dùng điện thoại, không đăng nhập hoặc truy cập từ một khu vực nhất định. Vì vậy, kiểm tra trang chủ bằng trình duyệt của quản trị viên chưa đủ để kết luận website an toàn.

Trong SEO, sự cố bảo mật có thể làm thay đổi nội dung được lập chỉ mục, tạo ra các trang không mong muốn, làm người dùng mất niềm tin, khiến trình duyệt hiển thị cảnh báo và làm giảm khả năng xuất hiện trên kết quả tìm kiếm. Google phân biệt hacked content, malware và social engineering trong Security Issues report. Hacked content là nội dung được đặt lên website mà chủ sở hữu không cho phép do lỗ hổng bảo mật; các dạng thường gặp gồm code injection, page injection, content injection và redirect. Một số cuộc tấn công còn dùng cloaking để che nội dung độc hại khỏi người quản trị. 

Bài học này hướng dẫn cách nhận diện dấu hiệu, xác định phạm vi, khoanh vùng, giữ bằng chứng, làm sạch và khôi phục website, sau đó xác minh lại với công cụ tìm kiếm. Trọng tâm là quy trình phòng thủ và phục hồi. Khi có dấu hiệu đánh cắp dữ liệu, phishing, malware hoặc quyền quản trị bị chiếm đoạt, cần phối hợp với nhà cung cấp hosting, đội bảo mật và người phụ trách pháp lý hoặc quyền riêng tư theo mức độ sự cố.

## 1. Hiểu các dạng website bị xâm nhập

Không phải mọi thay đổi bất thường đều giống nhau. Xác định đúng dạng tấn công giúp chọn phương pháp kiểm tra và xử lý phù hợp.

### 1.1. Code injection

Kẻ tấn công chèn mã vào trang hiện có hoặc vào thành phần tạo trang. Mã có thể tải script hoặc iframe từ nguồn bên ngoài, hiển thị nội dung không được phép, thu thập dữ liệu hoặc chuyển hướng người dùng.

Dấu hiệu:
- HTML có script hoặc iframe không thuộc hệ thống.
- Trang tải thêm tài nguyên từ domain lạ.
- Mã nguồn thay đổi dù đội nội dung không xuất bản.
- Trang chỉ phát sinh hành vi lạ trên một số thiết bị hoặc nguồn truy cập.

### 1.2. Page hoặc URL injection

Kẻ tấn công tạo trang mới dưới domain hợp pháp. Các URL có thể chứa nội dung dược phẩm, cờ bạc, hàng giả, nội dung người lớn, trang phishing hoặc trang bán hàng không liên quan đến doanh nghiệp.

Dấu hiệu:
- Google hiển thị URL mà đội ngũ không tạo.
- Sitemap hoặc danh mục xuất hiện đường dẫn lạ.
- Trang có tiêu đề và nội dung không thuộc chủ đề website.
- Số lượng URL được lập chỉ mục tăng bất thường.

### 1.3. Content injection

Kẻ tấn công sửa nội dung của trang hợp pháp bằng cách thêm:
- Đoạn văn bản spam.
- Liên kết ẩn.
- Anchor text thương mại không liên quan.
- Nội dung chỉ hiển thị với crawler hoặc một nhóm người dùng.
- Nội dung được chèn vào footer, header, widget hoặc template dùng chung.

Một trang nhìn bình thường ở giao diện nhưng mã nguồn hoặc rendered HTML lại chứa liên kết lạ.

### 1.4. Malicious redirects

Mã độc hoặc cấu hình bị sửa khiến một phần người truy cập bị chuyển sang website khác. Điều kiện kích hoạt có thể dựa trên:
- Referrer từ công cụ tìm kiếm hoặc website khác.
- User-agent hoặc loại thiết bị.
- Cookie hoặc trạng thái đăng nhập.
- Địa chỉ IP hoặc khu vực.
- URL query parameter.
- Lần truy cập đầu tiên hoặc một tỷ lệ request nhất định.

Đây là lý do quản trị viên có thể không nhìn thấy chuyển hướng khi tự gõ URL trực tiếp.

### 1.5. Cloaking do kẻ tấn công

Kẻ tấn công có thể trả nội dung khác nhau cho crawler và người dùng để che giấu trang spam hoặc link injection. Đây là hành vi do website bị xâm nhập; cần phân biệt với việc chủ website chủ động cloaking để thao túng thứ hạng.

Không được chỉ kiểm tra bằng một trình duyệt, một IP hoặc một user-agent.

### 1.6. Malware và social engineering

Malware là phần mềm hoặc mã độc có thể gây hại cho thiết bị hay người dùng. Social engineering là nội dung giả mạo để dụ người dùng tiết lộ thông tin, tải phần mềm hoặc thực hiện hành động nguy hiểm.

Ví dụ:
- Trang đăng nhập giả.
- Popup giả cảnh báo máy tính bị nhiễm virus.
- Tải xuống phần mềm không mong muốn.
- Biểu mẫu giả yêu cầu mật khẩu hoặc thông tin thanh toán.

Những sự cố này có thể gây hại trực tiếp cho người truy cập, không chỉ ảnh hưởng SEO.

## 2. Phân biệt Security Issues với Manual Actions

Hai báo cáo trong Google Search Console có mục đích khác nhau và không nên gộp làm một.

| Báo cáo | Điều báo cáo | Hệ quả có thể gặp |
|---|---|---|
| Security Issues | Google phát hiện website bị hack hoặc có hành vi có thể gây hại cho người dùng | Cảnh báo nguy hiểm, cảnh báo trong trình duyệt hoặc xử lý kết quả tìm kiếm |
| Manual Actions | Google phát hiện website vi phạm chính sách spam tìm kiếm và áp dụng hành động thủ công | Một phần hoặc toàn bộ website có thể bị giảm hiển thị hoặc loại khỏi kết quả |

Security Issues có thể bao gồm hacked content, malware, unwanted software và social engineering. Manual Actions thường liên quan đến hành vi vi phạm chính sách tìm kiếm; không phải mọi sự cố bảo mật đều tạo manual action.

Nếu hacker chèn hàng nghìn trang spam, website có thể vừa có Security Issue vừa có vấn đề về spam. Hãy kiểm tra cả hai báo cáo, xử lý đúng từng loại và chỉ gửi yêu cầu xem xét ở báo cáo tương ứng khi cần.

## 3. Vì sao sự cố bảo mật ảnh hưởng đến SEO?

### 3.1. Nội dung không mong muốn được lập chỉ mục

Trang injection có thể được Google khám phá qua sitemap, internal links hoặc liên kết từ bên ngoài. Những URL này có thể xuất hiện cho truy vấn không liên quan và làm người dùng hiểu nhầm website đang cung cấp sản phẩm hoặc dịch vụ khác.

### 3.2. Nội dung tốt bị thay đổi

Khi hacker chèn văn bản hoặc liên kết vào trang đang có thứ hạng, nội dung và ngữ cảnh trang thay đổi. Google có thể hiểu sai chủ đề hoặc đánh giá trang không còn phù hợp.

### 3.3. Người dùng gặp cảnh báo

Nếu website phân phối malware, phishing hoặc nội dung nguy hiểm, Google Search và trình duyệt có thể hiển thị cảnh báo. Người dùng có thể không tiếp tục truy cập dù website vẫn có thứ hạng.

### 3.4. Crawler gặp chuyển hướng hoặc phản hồi bất thường

Crawler có thể nhận redirect, nội dung spam, mã độc hoặc status code khác với kỳ vọng. Trang hợp pháp có thể bị thay thế bằng nội dung không mong muốn trong chỉ mục.

### 3.5. Uy tín thương hiệu và chuyển đổi suy giảm

Khách hàng có thể mất niềm tin, bỏ dở giao dịch hoặc báo cáo website. Email, tài khoản và hệ thống khác dùng chung thông tin xác thực cũng có thể bị ảnh hưởng nếu kẻ tấn công chiếm được tài khoản quản trị.

### 3.6. Phục hồi SEO không diễn ra tức thì

Sau khi làm sạch, Google cần truy cập và xử lý lại các URL. Cảnh báo trình duyệt, Security Issues và kết quả tìm kiếm có thể cập nhật ở các thời điểm khác nhau. Không nên cam kết traffic hoặc thứ hạng sẽ trở lại ngay khi xóa được mã độc.

## 4. Nhận diện dấu hiệu ban đầu

Dấu hiệu có thể đến từ công cụ tìm kiếm, khách hàng, nhà cung cấp hosting hoặc hệ thống nội bộ.

| Dấu hiệu | Điều cần nghi ngờ | Nguồn kiểm tra |
|---|---|---|
| Google gửi email cảnh báo | Hacked content, malware hoặc phishing | Search Console Messages |
| Trình duyệt báo website nguy hiểm | Safe Browsing hoặc nội dung có hại | Security Issues, Safe Browsing |
| URL lạ xuất hiện trên Google | Page injection hoặc sitemap bị sửa | Tìm kiếm với toán tử site:, Search Console |
| Traffic tăng bất thường từ truy vấn không liên quan | Trang spam được tạo | Search Console Performance |
| Khách bị chuyển sang domain khác | Redirect injection | Log, HTTP response, CDN/WAF |
| Trang chỉ lỗi trên mobile | Mã độc theo thiết bị hoặc script bên thứ ba | Kiểm tra mobile/desktop |
| Có admin mới không rõ nguồn | Tài khoản bị chiếm | CMS và hệ thống xác thực |
| File hoặc cấu hình thay đổi bất thường | Code injection hoặc quyền truy cập bị lạm dụng | File integrity, backup, deployment history |
| Search Console có owner lạ | Quyền sở hữu hoặc token xác minh bị thêm | Users and permissions |
| Sitemap xuất hiện URL lạ | Sitemap hoặc ứng dụng bị sửa | Sitemap, CMS, server logs |

Một dấu hiệu đơn lẻ chưa chứng minh website bị hack. Hãy ghi lại thời điểm, URL, thiết bị, nguồn truy cập và bằng chứng trước khi thay đổi hệ thống.

## 5. Kiểm tra an toàn khi nghi ngờ website bị xâm nhập

Không nên mở trực tiếp một trang nghi bị phát tán malware trên máy tính quản trị thông thường. Một số trang có thể khai thác lỗ hổng trình duyệt hoặc tải nội dung độc hại.

### 5.1. Ưu tiên công cụ kiểm tra an toàn

Có thể dùng:
- Security Issues report trong Search Console.
- URL Inspection để xem cách Google truy cập và render URL.
- HTTP client như curl hoặc wget trong môi trường kiểm thử được kiểm soát.
- Bản sao website trong môi trường cách ly.
- Công cụ quét bảo mật từ nhà cung cấp uy tín.
- Log CDN, WAF, web server và CMS.

Không tải hoặc chạy file đáng ngờ trên máy làm việc. Không gửi thông tin đăng nhập hoặc dữ liệu khách hàng vào scanner không rõ nguồn.

### 5.2. Kiểm tra với nhiều điều kiện request

So sánh:
- Desktop và mobile.
- Người dùng đăng nhập và không đăng nhập.
- Truy cập trực tiếp và đi từ kết quả tìm kiếm.
- Request có và không có cookie.
- Nhiều nguồn mạng khi cần.
- HTML ban đầu và rendered DOM.
- URL mẫu trong Search Console và các URL tương tự.

Chỉ thay user-agent không đủ để xác minh hành vi crawler thật. Hãy kết hợp URL Inspection và log request.

### 5.3. Ví dụ kiểm tra response header

Trong môi trường kiểm thử an toàn, có thể xem status và header của một URL:

~~~bash
curl -sS -D - -o /dev/null https://www.example.com/
~~~

Lệnh này không chạy JavaScript và không xác minh nội dung đã render. Nếu cần kiểm tra redirect, dùng một công cụ HTTP phù hợp và ghi lại toàn bộ redirect chain trong môi trường cách ly.

### 5.4. Ghi lại bằng chứng

Lưu:
- URL và hostname.
- Timestamp và timezone.
- Status code.
- Redirect destination.
- Request ID.
- IP nguồn và user-agent trong log.
- WAF/CDN rule đã tác động.
- Ảnh chụp cảnh báo hoặc thông báo.
- Bản sao file/database trước khi làm sạch.
- Các thay đổi quản trị gần thời điểm phát hiện.

Không sửa hoặc xóa log gốc trước khi sao lưu. Hacker có thể đã thay đổi log, nên cần đối chiếu nhiều nguồn.

## 6. Dùng Google Search Console để xác định phạm vi

Search Console là nguồn quan trọng để xem Google phát hiện loại sự cố nào, nhưng không phải công cụ quét toàn bộ hệ thống máy chủ.

### 6.1. Security Issues report

Mở Security Issues và kiểm tra:
- Loại vấn đề được phát hiện.
- Mô tả của Google.
- URL mẫu bị ảnh hưởng.
- Ngày phát hiện nếu có.
- Hướng dẫn khắc phục liên quan.

Danh sách URL trong báo cáo chỉ là ví dụ. Không được giả định rằng sửa đúng các URL mẫu là toàn bộ website đã sạch.

### 6.2. Messages

Kiểm tra thông báo bảo mật và email cảnh báo. Nếu hacker có quyền truy cập Search Console, họ có thể thêm owner hoặc thay đổi cài đặt. Vì vậy cần xác minh:
- Tất cả owner và user có được ủy quyền không.
- Có token xác minh lạ không.
- Có thay đổi cài đặt bất thường không.
- Có yêu cầu xóa URL hoặc thay đổi địa chỉ không mong muốn không.

Ghi lại thông tin user lạ trước khi gỡ quyền để phục vụ điều tra.

### 6.3. URL Inspection

Dùng URL Inspection để:
- Xem URL Google biết đến.
- Kiểm tra trạng thái lập chỉ mục.
- Chạy Live Test khi phù hợp.
- Xem nội dung và tài nguyên được tải.
- Phát hiện redirect hoặc lỗi truy cập.
- So sánh kết quả Google nhìn thấy với nội dung dự kiến.

Nếu hacker chỉ hiển thị nội dung spam cho Google hoặc người đến từ Search, URL Inspection có thể giúp phát hiện khác biệt.

### 6.4. Performance report

Lọc theo:
- Truy vấn bất thường.
- URL mới không thuộc cấu trúc website.
- Trang có impressions hoặc clicks tăng đột biến.
- Quốc gia hoặc thiết bị khác thường.
- Nhóm từ khóa không liên quan đến doanh nghiệp.

Traffic tăng không phải lúc nào cũng tốt. Một đợt tăng do trang spam có thể che khuất sự suy giảm của trang hợp pháp.

### 6.5. Kiểm tra Manual Actions riêng

Nếu Manual Actions report có vấn đề, đọc chính xác loại hành động và phạm vi. Security review không thay thế yêu cầu xem xét manual action, và ngược lại.

## 7. Tìm URL và nội dung bị chèn

Hacker có thể tạo trang mới, sửa trang cũ hoặc chỉ hiển thị nội dung cho một số điều kiện.

### 7.1. Tìm kiếm site: có mục tiêu

Có thể tìm domain cùng các từ khóa không thuộc ngành hàng, ví dụ tên thuốc, cờ bạc, khoản vay hoặc thương hiệu không kinh doanh. Mục đích là phát hiện URL bất thường đã được Google lập chỉ mục.

Tìm kiếm site: không phải danh sách đầy đủ và không chứng minh trang đã sạch. Kết quả phụ thuộc dữ liệu chỉ mục tại thời điểm tìm.

### 7.2. So sánh URL đã biết với cấu trúc hợp lệ

Đối chiếu URL lạ với:
- Quy tắc routing.
- CMS content inventory.
- Sitemap.
- Internal links.
- Database records.
- Release/deployment history.

Tìm URL có slug, thư mục hoặc tham số không thuộc quy ước website.

### 7.3. Kiểm tra sitemap

Tìm:
- URL không thuộc domain hoặc locale.
- URL spam mới được thêm.
- Lastmod bất thường.
- Sitemap index trỏ đến file không nhận diện.
- File sitemap bị thay đổi ngoài quy trình xuất bản.

Sitemap không phải danh sách duy nhất Google dùng để khám phá trang. Hacker có thể tạo URL mà không thêm vào sitemap.

### 7.4. Kiểm tra nội dung trong database

Nếu website dùng CMS hoặc database, cần kiểm tra:
- Bài viết mới không rõ tác giả.
- Bản ghi bị sửa ngoài lịch xuất bản.
- Widget hoặc option chứa script lạ.
- Menu và footer bị thay đổi.
- Template hoặc cấu hình SEO bị sửa.
- Nội dung có link ẩn hoặc iframe không được duyệt.

Việc truy vấn và sửa database nên do người có quyền kỹ thuật thực hiện sau khi sao lưu.

## 8. Phân tích chuyển hướng độc hại

Redirect có thể nằm ở nhiều lớp khác nhau. Xóa một đoạn JavaScript trong template chưa chắc đã giải quyết được nếu redirect còn ở CDN, server config hoặc plugin.

### 8.1. Các lớp có thể tạo redirect

- CDN hoặc edge rules.
- Web server configuration.
- CMS redirect plugin.
- Middleware hoặc routing.
- JavaScript trong template.
- Script của bên thứ ba.
- Database option hoặc nội dung.
- Service worker.
- DNS hoặc cấu hình domain.

### 8.2. Redirect có điều kiện

Kiểm tra sự khác nhau giữa:
- Truy cập trực tiếp và qua Google Search.
- Mobile và desktop.
- Người dùng mới và người dùng đã có cookie.
- Người đăng nhập và không đăng nhập.
- Các vùng mạng khác nhau.

Không nên kết luận redirect đã biến mất chỉ vì quản trị viên không còn nhìn thấy trên máy của mình.

### 8.3. Phân biệt redirect hợp lệ và redirect bị chèn

Redirect hợp lệ thường có:
- Mục đích rõ ràng.
- Được đội vận hành phê duyệt.
- Đích đến thuộc website hoặc đối tác đã xác minh.
- Quy tắc ổn định.
- Lịch sử thay đổi.
- Không phụ thuộc điều kiện ẩn nhằm đánh lừa người dùng hoặc crawler.

Redirect đáng ngờ thường xuất hiện ngoài quy trình, dẫn đến domain không liên quan hoặc chỉ kích hoạt trong một số điều kiện không được giải thích.

### 8.4. Kiểm tra redirect chain

Ghi lại:
- URL đầu vào.
- Status code từng bước.
- Header Location.
- Số lần chuyển hướng.
- Domain đích.
- Điều kiện request.
- Nội dung cuối cùng.

Một redirect chain dài hoặc vòng lặp có thể làm người dùng và crawler không đến được trang chính.

## 9. Kiểm tra các điểm thường bị xâm nhập

Không có một file duy nhất chứa mọi mã độc. Cần kiểm tra cả mã nguồn, dữ liệu, cấu hình và tài khoản.

### 9.1. CMS, plugin và theme

Kiểm tra:
- Phiên bản cốt lõi.
- Plugin và theme đã cài.
- Thành phần không còn được hỗ trợ.
- Plugin không rõ nguồn.
- File thay đổi ngoài lần deploy.
- Tài khoản admin mới.
- Quyền user bị nâng bất thường.

Chỉ tải lại thành phần từ nguồn phát hành chính thức hoặc nhà cung cấp đã xác minh.

### 9.2. File và cấu hình server

Kiểm tra các thành phần có ảnh hưởng đến nhiều request:
- Web server configuration.
- Rewrite rules.
- File cấu hình truy cập.
- Entry point.
- Template header/footer.
- File tải lên.
- Scheduled tasks.
- Script triển khai.
- File mới có thời gian sửa bất thường.

Không chỉ tìm file có tên lạ. Hacker có thể sửa file hợp lệ đang được website sử dụng.

### 9.3. Database

Kiểm tra các bảng hoặc bản ghi liên quan:
- Nội dung.
- User và role.
- Site options.
- Widgets.
- Navigation.
- SEO metadata.
- Redirect rules.
- Script hoặc HTML tùy chỉnh.

Dữ liệu bị chèn có thể nằm trong database dù file hệ thống trông bình thường.

### 9.4. Tài khoản và quyền truy cập

Rà soát:
- CMS administrators.
- Hosting control panel.
- SSH/SFTP.
- Database users.
- DNS/registrar.
- CDN/WAF.
- Cloud storage.
- CI/CD.
- Search Console.
- Tag Manager và analytics.
- Tài khoản email quản trị.

Một website có thể đã được làm sạch nhưng vẫn bị chiếm lại nếu tài khoản gốc còn bị kiểm soát.

### 9.5. Thành phần bên thứ ba

Kiểm tra:
- Ad networks.
- Analytics tags.
- Tag Manager containers.
- Chat widgets.
- Review widgets.
- Payment scripts.
- External JavaScript.
- Embedded media.

Nếu một nhà cung cấp bên thứ ba bị xâm nhập, website có thể phân phối nội dung nguy hiểm dù mã nguồn chính chưa bị sửa.

## 10. Xác định nguyên nhân gốc

Loại bỏ nội dung spam chỉ giải quyết triệu chứng. Cần tìm đường xâm nhập để ngăn sự cố lặp lại.

| Nhóm nguyên nhân | Dấu hiệu | Câu hỏi điều tra |
|---|---|---|
| Mật khẩu yếu hoặc bị lộ | Login lạ, tài khoản admin mới | Tài khoản nào dùng lại mật khẩu? |
| Phần mềm lỗi thời | Plugin/CMS/server chưa vá | Phiên bản có cảnh báo bảo mật không? |
| Máy quản trị nhiễm malware | Credential bị lạm dụng | Thiết bị nào từng đăng nhập? |
| Phân quyền quá rộng | File/database bị sửa ngoài quy trình | Ai có quyền ghi và vì sao? |
| Lỗ hổng ứng dụng | Dữ liệu người dùng bị sửa bất thường | Input validation và quyền API có phù hợp? |
| Third-party compromise | Script bên ngoài thay đổi | Nhà cung cấp có bị sự cố không? |
| Secret/API key bị lộ | Truy cập từ hệ thống tự động lạ | Key nào được lưu trong code hoặc log? |
| Quy trình deploy yếu | File lạ được đưa vào release | Có thể xác định artifact và người deploy không? |

### 10.1. Dựng timeline

Kết hợp:
- Access logs.
- Authentication logs.
- CMS activity logs.
- File modification timestamps.
- Database audit.
- CDN/WAF events.
- Deployment history.
- Alert từ hosting.
- Email cảnh báo.

Timeline giúp khoanh thời điểm bắt đầu, tài khoản liên quan và backup nào có thể còn sạch.

### 10.2. Không vội kết luận từ timestamp

Timestamp có thể bị thay đổi, mất timezone hoặc bị hacker chỉnh sửa. Dùng nhiều nguồn độc lập để xác nhận.

### 10.3. Xem xét thiết bị của quản trị viên

Nếu credential có thể bị đánh cắp từ máy người quản trị, quét và xử lý thiết bị trước khi dùng lại để đăng nhập. Nếu không, thông tin xác thực mới có thể tiếp tục bị lộ.

## 11. Khoanh vùng và bảo vệ người truy cập

Khi xác nhận sự cố đang hoạt động, ưu tiên ngăn người dùng tiếp tục gặp nội dung độc hại.

### 11.1. Khi nào cần đưa website vào trạng thái cách ly?

Cân nhắc cách ly khi:
- Website đang phân phối malware hoặc phishing.
- Redirect độc hại vẫn hoạt động.
- Không thể xác định phạm vi.
- Hacker vẫn có quyền ghi.
- Nội dung nguy hiểm xuất hiện trên nhiều URL.
- Hosting hoặc hệ thống liên quan cũng bị ảnh hưởng.

Quyết định cần phối hợp với đội kỹ thuật và nhà cung cấp hosting để giữ bằng chứng và tránh làm hỏng dữ liệu.

### 11.2. Maintenance response

Có thể tạm ngừng phục vụ website và trả HTTP 503 từ một hạ tầng sạch, nằm ngoài vùng bị xâm nhập, trong thời gian khắc phục. 503 thể hiện tình trạng tạm thời.

Chỉ trả 4xx/5xx từ chính máy chủ đã bị xâm nhập không bảo đảm người dùng an toàn; máy chủ vẫn có thể trả nội dung nguy hiểm trong một số điều kiện.

### 11.3. robots.txt không phải biện pháp cách ly

Disallow trong robots.txt chỉ hướng dẫn crawler. Người dùng vẫn có thể truy cập URL độc hại. Không dùng robots.txt thay cho việc ngăn website phân phối nội dung nguy hiểm.

### 11.4. Thông báo cho bên liên quan

Tùy sự cố:
- Hosting provider.
- CDN/WAF provider.
- Đội bảo mật.
- Đội vận hành và quản trị website.
- Bộ phận chăm sóc khách hàng.
- Người phụ trách pháp lý và quyền riêng tư.
- Đối tác xử lý thanh toán hoặc dữ liệu nếu bị ảnh hưởng.

Nếu có dấu hiệu dữ liệu cá nhân hoặc thông tin thanh toán bị truy cập trái phép, cần đánh giá nghĩa vụ thông báo theo luật và hợp đồng áp dụng.

## 12. Giữ bằng chứng trước khi làm sạch

Không nên xóa toàn bộ file hoặc khôi phục backup ngay khi chưa giữ bằng chứng. Việc này có thể làm mất thông tin giúp tìm nguyên nhân và phạm vi.

### 12.1. Bằng chứng nên lưu

- Snapshot hoặc bản sao hệ thống.
- File và database.
- Log web server, authentication, CDN/WAF.
- Danh sách tài khoản và quyền.
- Danh sách URL bị ảnh hưởng.
- Bản sao email cảnh báo.
- Cấu hình DNS và server.
- Phiên bản CMS, plugin, theme.
- Thời gian phát hiện và các hành động đã thực hiện.

### 12.2. Phân biệt bản sao nhiễm và bản sao sạch

Đặt nhãn rõ:
- Infected snapshot: bản sao phục vụ điều tra, không dùng để khôi phục trực tiếp.
- Candidate clean backup: backup trước thời điểm bị xâm nhập, cần xác minh.
- Restored clean copy: bản đã khôi phục và kiểm tra.

Không ghi đè bản sao điều tra bằng bản đã làm sạch.

### 12.3. Hạn chế quyền truy cập bằng chứng

Chỉ cấp cho người cần xử lý. Log và database có thể chứa email, IP, token hoặc dữ liệu khách hàng. Lưu trữ theo chính sách bảo mật và thời hạn phù hợp.

## 13. Làm sạch website và loại bỏ nội dung bị chèn

Làm sạch phải bao phủ mọi thành phần bị ảnh hưởng, không chỉ các URL Google nêu.

### 13.1. Chọn backup có thể tin cậy

Trước khi khôi phục, xác định:
- Backup được tạo trước thời điểm xâm nhập.
- Backup không chứa backdoor hoặc tài khoản lạ.
- Phiên bản phần mềm trong backup có thể được vá.
- Nội dung hợp lệ có thể khôi phục.
- Database và media nhất quán.

Nếu không có backup sạch, nên làm việc với chuyên gia để tạo bản sao điều tra và xây dựng môi trường sạch mới.

### 13.2. Cài đặt lại thành phần từ nguồn tin cậy

Với CMS:
- Cài lại core từ nguồn chính thức.
- Cài lại plugin/theme từ nhà phát hành hợp lệ.
- Gỡ thành phần không còn dùng.
- Vá phiên bản hệ điều hành và runtime.
- Kiểm tra file upload và thư mục có quyền ghi.
- So sánh file với bản phát hành sạch.

Không chỉ chạy chức năng update nếu nó có thể giữ lại file lạ được thêm vào.

### 13.3. Làm sạch database và nội dung

- Xóa trang spam đã xác nhận.
- Khôi phục nội dung hợp pháp bị sửa.
- Gỡ script, iframe và link không được phép.
- Rà soát menu, widget, footer và metadata.
- Kiểm tra redirect rule.
- Kiểm tra user, role và token xác minh.
- Đảm bảo các URL không còn tồn tại trả 404 hoặc 410.

Không xóa trang hợp pháp chỉ vì nó từng bị sửa. Hãy khôi phục nội dung gốc nếu có thể.

### 13.4. Sửa điểm xâm nhập

Ví dụ:
- Vá phần mềm dễ bị khai thác.
- Thu hẹp quyền ghi.
- Sửa validation và kiểm soát đầu vào.
- Tắt tài khoản hoặc endpoint không cần thiết.
- Thay secret/API key bị lộ.
- Sửa cấu hình redirect.
- Bảo vệ quy trình deploy.
- Xử lý thiết bị quản trị bị nhiễm.

Nếu chưa sửa nguyên nhân gốc, hacker có thể chèn lại nội dung sau khi website hoạt động.

### 13.5. Thay đổi toàn bộ thông tin xác thực liên quan

Thực hiện từ thiết bị sạch:
- CMS users.
- Hosting panel.
- SSH/SFTP.
- Database.
- Cloud/CDN.
- DNS/registrar.
- API keys và secrets.
- CI/CD.
- Search Console và Tag Manager.

Thu hồi session, token và key cũ; bật MFA; chỉ cấp lại quyền cần thiết. Đừng chỉ đổi mật khẩu của một tài khoản quản trị.

## 14. Khôi phục quyền sở hữu và cấu hình Search Console

Hacker có thể thêm owner hoặc thay đổi thiết lập để duy trì quyền truy cập hoặc che giấu sự cố.

Kiểm tra:
- Users and permissions.
- Verification tokens.
- HTML file hoặc meta tag xác minh không nhận diện.
- DNS verification records.
- Cài đặt crawl.
- Removals tool.
- Change of Address tool.
- Sitemap.
- Người nhận thông báo.

Ghi lại owner lạ trước khi gỡ. Sau đó thu hồi mọi token hoặc phương thức xác minh mà hacker có thể dùng để thêm lại quyền.

Kiểm tra email khôi phục và tài khoản Google có quyền quản lý Search Console. Nếu tài khoản đó bị chiếm, chỉ xóa user trong Search Console là chưa đủ.

## 15. Xử lý URL spam đã được lập chỉ mục

Không phải URL bị hack nào cũng cần cùng cách xử lý. Phân biệt trang hợp pháp bị sửa và trang mới do hacker tạo.

| Loại URL | Cách xử lý nội dung | HTTP sau xử lý |
|---|---|---|
| Trang hợp pháp bị chèn spam | Khôi phục nội dung sạch | 200 |
| URL spam mới không còn hợp lệ | Xóa nội dung và route tạo trang | 404 hoặc 410 |
| URL hợp pháp đã chuyển hẳn | Redirect đến trang tương đương thực sự | 301/308 |
| URL cần giữ nhưng tạm thời bảo trì | Phục vụ trạng thái tạm thời phù hợp | 503 trong thời gian ngắn |
| URL độc hại cần ẩn khẩn cấp | Dùng công cụ removal nếu phù hợp và vẫn trả 404/410 | 404/410 |

### 15.1. Dùng Removals tool đúng mục đích

Removals tool có thể giúp ẩn nhanh URL mới, không mong muốn khỏi Google Search trong thời gian xử lý. Đây không phải cách xóa vĩnh viễn khỏi website hoặc thay thế việc trả 404/410.

Không yêu cầu xóa các URL hợp pháp đã được làm sạch nếu doanh nghiệp muốn chúng tiếp tục xuất hiện trong tìm kiếm.

### 15.2. Không chặn URL spam bằng robots trước khi xử lý

Nếu crawler bị chặn trước khi đọc phản hồi 404/410 hoặc nội dung đã làm sạch, Google có thể không thấy chỉ thị cần thiết. Hãy để URL không còn tồn tại trả đúng mã phản hồi.

### 15.3. Khôi phục sitemap và internal links

- Xóa URL độc hại khỏi sitemap.
- Giữ lại URL hợp pháp đã làm sạch.
- Sửa internal links bị chèn.
- Kiểm tra canonical.
- Cập nhật sitemap và lastmod đúng thực tế.
- Kiểm tra các URL locale hoặc phiên bản mobile.

## 16. Xác minh website đã sạch

Không yêu cầu Google review ngay sau khi xóa vài URL. Cần kiểm tra toàn bộ phạm vi và xác nhận điểm xâm nhập đã được khắc phục.

### 16.1. Kiểm tra mã nguồn và file

- So sánh với bản sạch.
- Kiểm tra file mới hoặc sửa bất thường.
- Rà soát quyền ghi.
- Quét file và database bằng công cụ uy tín.
- Kiểm tra scheduled tasks.
- Xác nhận không còn tài khoản hoặc token lạ.
- Kiểm tra cấu hình server/CDN.

### 16.2. Kiểm tra response và redirect

Thử các URL bị ảnh hưởng trong nhiều điều kiện:
- Trực tiếp.
- Có referrer từ Search.
- Mobile và desktop.
- Cookie mới và cũ.
- Đăng nhập và không đăng nhập.
- Nhiều nguồn mạng phù hợp.

Xác nhận không còn redirect đến domain không liên quan, script lạ hoặc nội dung spam.

### 16.3. Kiểm tra trang render

Dùng URL Inspection và môi trường kiểm thử để so sánh:
- HTML nguồn.
- Rendered DOM.
- Nội dung chính.
- Liên kết.
- Script bên thứ ba.
- Canonical.
- Meta robots.
- Structured data.
- Tài nguyên được tải.

### 16.4. Kiểm tra người dùng thật

Sau khi hệ thống đã được xác nhận an toàn:
- Thử các hành trình quan trọng.
- Kiểm tra trang chủ, danh mục, sản phẩm và biểu mẫu.
- Kiểm tra checkout hoặc đăng nhập.
- Xác nhận không còn cảnh báo từ công cụ bảo mật.
- Theo dõi log sau khi đưa website trở lại hoạt động.

## 17. Yêu cầu Google đánh giá lại

Khi toàn bộ sự cố đã được khắc phục, dùng Security Issues report để yêu cầu Google đánh giá lại nếu báo cáo có tùy chọn này.

### 17.1. Điều kiện trước khi yêu cầu

- Website đã được làm sạch toàn diện.
- Nguyên nhân xâm nhập đã được xử lý.
- URL hợp pháp hoạt động bình thường.
- URL không còn tồn tại trả 404/410.
- Googlebot có thể truy cập trang sạch.
- Không còn noindex hoặc robots block ngoài ý muốn.
- Các issue trong báo cáo đã được xử lý.

### 17.2. Nội dung yêu cầu review

Giải thích ngắn gọn:
1. Vấn đề được phát hiện.
2. Phạm vi URL hoặc loại nội dung ảnh hưởng.
3. Nội dung và mã độc đã được loại bỏ thế nào.
4. Lỗ hổng hoặc tài khoản bị xâm nhập đã được xử lý ra sao.
5. Những bước kiểm tra đã hoàn tất.

Không chỉ viết “website đã sạch”. Cần mô tả hành động cụ thể và kết quả xác minh.

### 17.3. Không gửi review quá sớm hoặc lặp lại liên tục

Nếu vấn đề vẫn còn, Google có thể từ chối và yêu cầu điều tra thêm. Chờ kết quả của yêu cầu đang mở trước khi gửi lại. Thời gian xử lý phụ thuộc loại vấn đề và có thể kéo dài từ vài ngày đến vài tuần.

### 17.4. Theo dõi trạng thái sau review

Kiểm tra:
- Security Issues report.
- Search Console Messages.
- Cảnh báo trình duyệt.
- Safe Browsing status.
- URL Inspection.
- Search results.
- Organic impressions và clicks.

Cảnh báo có thể cập nhật chậm giữa các hệ thống. Không coi một tín hiệu đơn lẻ là xác nhận toàn bộ website đã sạch.

## 18. Phân biệt khôi phục bảo mật và phục hồi SEO

Sau khi làm sạch, có hai nhóm công việc liên quan nhưng khác nhau.

### 18.1. Khôi phục bảo mật

Mục tiêu:
- Ngăn truy cập trái phép.
- Loại bỏ mã độc.
- Khôi phục dữ liệu sạch.
- Vá lỗ hổng.
- Bảo vệ tài khoản và hệ thống.
- Ngăn tái xâm nhập.

### 18.2. Phục hồi SEO

Mục tiêu:
- Khôi phục URL hợp pháp.
- Loại bỏ URL spam không còn tồn tại.
- Cập nhật sitemap và internal links.
- Xác minh canonical, robots và hreflang.
- Giúp crawler truy cập trang sạch.
- Theo dõi lập chỉ mục và hiệu suất.

Không thể thay thế việc làm sạch bảo mật bằng yêu cầu lập chỉ mục lại. Nếu trang vẫn bị xâm nhập, yêu cầu crawl mới có thể làm nội dung nguy hiểm được phát hiện lại.

## 19. Theo dõi tác động SEO sau sự cố

Nên lập baseline trước khi khôi phục nếu dữ liệu còn sẵn.

### 19.1. Search Console

Theo dõi:
- Impressions.
- Clicks.
- CTR.
- Average position.
- Query có nội dung spam.
- URL được lập chỉ mục mới.
- Trang hợp pháp được phục hồi.
- Crawl errors.
- Security Issues status.

### 19.2. Analytics và log

Theo dõi:
- Organic sessions.
- Landing pages.
- Referral traffic bất thường.
- Redirects.
- 404/410.
- 5xx.
- Tỷ lệ request từ crawler.
- Request đến endpoint hoặc URL lạ.

### 19.3. Không nhầm tác động của sự cố với các yếu tố khác

Traffic có thể thay đổi do:
- Mùa vụ.
- Thay đổi nhu cầu.
- Cập nhật thuật toán.
- Thay đổi nội dung hoặc kỹ thuật khác.
- Paid campaigns.
- Đối thủ.
- Vấn đề đo lường.

Ghi lại mốc phát hiện, thời điểm cách ly, thời điểm khôi phục, thời điểm review và các thay đổi đồng thời để phân tích chính xác.

## 20. Tình huống thực hành: website bị chèn hàng nghìn trang spam

Một website thương mại điện tử chuyên bán thiết bị gia dụng phát hiện Google Search hiển thị nhiều URL mới với nội dung về sản phẩm không liên quan. Search Console báo hacked content. Trang chủ và trang sản phẩm vẫn hiển thị bình thường với đội quản trị.

### 20.1. Dấu hiệu và giả thuyết

- URL spam không có trong CMS inventory.
- Một số trang có link ẩn.
- Sitemap xuất hiện file mới.
- Có admin account không nhận diện.
- Log cho thấy hoạt động đăng nhập bất thường.

Giả thuyết ban đầu là tài khoản quản trị hoặc thành phần CMS bị xâm nhập. Cần xác minh bằng log, file và database.

### 20.2. Khoanh vùng

- Liên hệ hosting provider.
- Giữ snapshot file/database/log.
- Tạm cách ly website nếu nội dung nguy hiểm còn được phục vụ.
- Kiểm tra quyền CMS và Search Console.
- Ghi lại danh sách URL mẫu.

### 20.3. Làm sạch

- Xác định backup sạch.
- Khôi phục nội dung hợp pháp.
- Xóa trang spam và route tạo trang.
- Cài lại thành phần từ nguồn tin cậy.
- Vá CMS/plugin/theme.
- Gỡ user lạ và thu hồi token.
- Thay toàn bộ thông tin xác thực.
- Kiểm tra sitemap và internal links.

### 20.4. Khôi phục SEO

- Trang sản phẩm hợp pháp trả 200.
- URL spam bị xóa trả 404/410.
- Sitemap chỉ còn URL hợp lệ.
- URL Inspection xác nhận nội dung sạch.
- Gửi review trong Security Issues report khi đã xử lý toàn bộ issue.
- Theo dõi impressions, clicks và số URL lạ sau khôi phục.

Không yêu cầu xóa toàn bộ domain khỏi Google chỉ vì có một nhóm URL bị hack.

## 21. Tình huống thực hành: redirect chỉ xảy ra với người đến từ Google trên mobile

Một website dịch vụ địa phương hoạt động bình thường khi nhân viên gõ URL trực tiếp. Tuy nhiên, khách hàng báo rằng khi mở kết quả Google bằng điện thoại, họ bị chuyển sang một trang quảng cáo không liên quan.

### 21.1. Dấu hiệu

- Redirect không xảy ra trên desktop.
- Redirect không xuất hiện khi truy cập trực tiếp.
- Request có referrer từ Google và user-agent mobile có hành vi khác.
- Search Console có URL mẫu liên quan đến code injection.

### 21.2. Điều tra

- Không mở trang nghi nhiễm trên máy quản trị không được bảo vệ.
- Dùng URL Inspection và HTTP client trong môi trường kiểm thử.
- So sánh redirect chain theo referrer và thiết bị.
- Kiểm tra template, plugin, script bên thứ ba, CDN và cấu hình server.
- Đối chiếu file và database với bản sạch.

### 21.3. Khắc phục

- Cách ly nếu redirect còn gây hại.
- Gỡ mã và thành phần bị xâm nhập.
- Xác định điểm xâm nhập.
- Vá hoặc thay thành phần dễ bị khai thác.
- Thu hồi credential và token.
- Kiểm tra lại trên mobile, desktop và các nguồn truy cập.

### 21.4. Xác minh

Kiểm tra cùng URL trong nhiều điều kiện và xác nhận:
- Không còn redirect trái phép.
- Nội dung và link đúng.
- Không còn script lạ.
- Search Console không còn issue chưa xử lý.
- Người dùng hoàn tất được hành trình liên hệ hoặc đặt lịch.

## 22. Các lỗi xử lý thường gặp

| Lỗi | Vì sao chưa đủ | Cách làm đúng |
|---|---|---|
| Chỉ xóa URL spam thấy trên Google | Danh sách có thể không đầy đủ | Kiểm tra file, database, log và toàn site |
| Chỉ đổi mật khẩu CMS | Credential khác hoặc backdoor còn tồn tại | Thu hồi toàn bộ quyền, token, key và session |
| Chỉ cập nhật plugin | File độc hại có thể còn trên máy chủ | Làm sạch/cài đặt lại thành phần và vá nguyên nhân |
| Chỉ chặn robots.txt | Người dùng vẫn truy cập được | Cách ly nội dung nguy hiểm và xử lý URL |
| Chỉ dùng URL Removal | Không xóa nội dung khỏi server | Xóa nội dung, trả 404/410 rồi dùng removal khi cần |
| Chỉ kiểm tra trang chủ | Redirect hoặc spam có thể theo URL/thiết bị | Kiểm tra URL mẫu, locale, device và referrer |
| Tin rằng 200 nghĩa là an toàn | Body có thể là challenge hoặc redirect bằng JS | Kiểm tra body, render và redirect chain |
| Yêu cầu review quá sớm | Issue vẫn còn | Xác minh toàn bộ phạm vi trước khi gửi |
| Không lưu bằng chứng | Mất timeline và dấu vết xâm nhập | Snapshot và sao lưu log trước cleanup |
| Chỉ khôi phục backup cũ | Lỗ hổng vẫn còn và dữ liệu mới mất | Vá, kiểm tra và khôi phục có chọn lọc |
| Cho rằng hết cảnh báo là xong | Có thể còn backdoor hoặc URL chưa được crawl | Duy trì giám sát và kiểm tra tái xâm nhập |

## 23. Phòng ngừa tái xâm nhập

### 23.1. Quản lý bản vá

- Lập inventory CMS, plugin, theme, framework và server.
- Theo dõi thông báo bảo mật từ nhà cung cấp.
- Cập nhật theo quy trình staging và backup.
- Gỡ phần mềm không còn sử dụng.
- Không cài plugin/theme từ nguồn không xác minh.

### 23.2. Quản lý tài khoản

- Dùng mật khẩu mạnh và duy nhất.
- Bật MFA.
- Cấp quyền tối thiểu.
- Rà soát admin định kỳ.
- Thu hồi tài khoản nhân sự hoặc agency đã ngừng làm.
- Dùng tài khoản riêng cho từng người.
- Quản lý secrets và API keys an toàn.

### 23.3. Backup và phục hồi

- Backup tự động file, database và media.
- Lưu bản sao ngoài môi trường production.
- Bảo vệ backup khỏi bị xóa hoặc mã hóa cùng hệ thống.
- Kiểm tra khả năng khôi phục định kỳ.
- Ghi nhận thời gian backup và người chịu trách nhiệm.

Backup chưa từng thử restore không nên được coi là kế hoạch phục hồi đã sẵn sàng.

### 23.4. Giám sát

Theo dõi:
- Thay đổi file quan trọng.
- Tài khoản và quyền quản trị.
- DNS và chứng chỉ.
- WAF/CDN alerts.
- Redirect bất thường.
- URL mới trong Search Console.
- Thay đổi sitemap.
- Traffic truy vấn không liên quan.
- Security Issues và Safe Browsing notifications.

### 23.5. Quy trình triển khai

- Review code trước khi deploy.
- Dùng artifact đã kiểm tra.
- Không chia sẻ tài khoản triển khai.
- Giữ audit log.
- Tách staging và production.
- Giới hạn quyền ghi trên production.
- Có rollback plan.
- Kiểm tra script và third-party dependencies.

### 23.6. Kế hoạch ứng phó sự cố

Chuẩn bị trước:
- Người ra quyết định.
- Đầu mối hosting/CDN.
- Đội bảo mật.
- Người quản trị CMS.
- Người phụ trách SEO/Search Console.
- Người phụ trách truyền thông khách hàng.
- Quy trình bảo vệ dữ liệu.
- Kịch bản cách ly và khôi phục.

Khi xảy ra sự cố, đội ngũ không phải tự tìm người hỗ trợ từ đầu.

## 24. Checklist xử lý website bị xâm nhập

### Phát hiện và đánh giá
- [ ] Ghi lại thời gian, URL và dấu hiệu.
- [ ] Kiểm tra Security Issues report.
- [ ] Kiểm tra Messages và Manual Actions riêng.
- [ ] Kiểm tra Safe Browsing/browser warnings.
- [ ] Tìm URL spam và nội dung không được phép.
- [ ] Kiểm tra redirect theo thiết bị, referrer và trạng thái đăng nhập.
- [ ] Không mở trang nghi nhiễm trên máy quản trị thông thường.

### Khoanh vùng và giữ bằng chứng
- [ ] Liên hệ hosting/CDN khi cần.
- [ ] Cân nhắc cách ly website.
- [ ] Tạo snapshot file/database.
- [ ] Sao lưu log và cấu hình.
- [ ] Lập danh sách URL bị ảnh hưởng.
- [ ] Xác minh owner và user Search Console.
- [ ] Ghi lại các thay đổi đã thực hiện.

### Làm sạch và khôi phục
- [ ] Xác định backup sạch.
- [ ] Kiểm tra CMS, plugin, theme và server.
- [ ] Kiểm tra database, file, sitemap và redirect.
- [ ] Loại bỏ trang và nội dung bị chèn.
- [ ] Sửa điểm xâm nhập.
- [ ] Thu hồi tài khoản, token, key và session.
- [ ] Cài lại thành phần từ nguồn tin cậy.
- [ ] Thay thông tin xác thực từ thiết bị sạch.
- [ ] Kiểm tra lại toàn bộ URL và tài nguyên.

### Phục hồi SEO
- [ ] Trang hợp pháp đã làm sạch trả 200.
- [ ] URL spam không còn tồn tại trả 404/410.
- [ ] Sitemap và internal links sạch.
- [ ] Canonical, robots và noindex đúng.
- [ ] URL Inspection xác nhận nội dung sạch.
- [ ] Chỉ dùng Removals tool cho URL cần ẩn khẩn cấp.
- [ ] Gửi Security review khi toàn bộ issue đã xử lý.
- [ ] Theo dõi Messages, Security Issues và Safe Browsing.

### Phòng ngừa
- [ ] Vá phần mềm và gỡ thành phần không dùng.
- [ ] MFA và least privilege.
- [ ] Backup ngoài hệ thống và thử restore.
- [ ] File integrity và log monitoring.
- [ ] Bảo vệ máy quản trị.
- [ ] Có incident response plan.
- [ ] Có người phụ trách và lịch rà soát.

## 25. Tài liệu tham khảo chính thức

- [Google Search Central – Spam Policies: Hacked content](https://developers.google.com/search/docs/essentials/spam-policies): định nghĩa hacked content và các dạng code injection, page injection, content injection, redirect.
- [Google Search Console Help – Security Issues report](https://support.google.com/webmasters/answer/9044101): các loại sự cố bảo mật, URL mẫu, cách khắc phục và yêu cầu review.
- [Google Search Console Help – Why is my site labeled as dangerous in Google Search?](https://support.google.com/webmasters/answer/6347750): dấu hiệu cảnh báo, cách xác minh và xử lý website bị hack.
- [Google Search Central – Preventing malware infection](https://developers.google.com/search/docs/monitor-debug/security/prevent-malware): theo dõi sức khỏe website, log, cập nhật phần mềm và các biện pháp phòng ngừa.
- [web.dev – Quarantine your site](https://web.dev/articles/quarantine-your-site): cách cách ly website, liên hệ hosting và kiểm tra tài khoản.
- [web.dev – Use Search Console](https://web.dev/articles/use-search-console): kiểm tra quyền sở hữu, Security Issues và bản chất sự cố.
- [web.dev – Assess spam damage](https://web.dev/articles/assess-spam-damage): xác định phạm vi trang spam và file bị ảnh hưởng.
- [web.dev – Identify the vulnerability](https://web.dev/articles/identify-the-vulnerability): tìm nguyên nhân gốc như tài khoản bị lộ, phần mềm cũ và lỗ hổng ứng dụng.
- [web.dev – Clean and maintain your site](https://web.dev/articles/clean-and-maintain-your-site): khôi phục backup, cài đặt sạch, sửa lỗ hổng và kế hoạch bảo trì.
- [web.dev – Request a review](https://web.dev/articles/request-a-review): điều kiện và quy trình yêu cầu Google đánh giá lại.

Website bị xâm nhập cần được xử lý như một sự cố bảo mật, đồng thời đánh giá tác động đến crawl, index và uy tín tìm kiếm. Hãy giữ bằng chứng, xác định toàn bộ phạm vi, bảo vệ người truy cập, loại bỏ nội dung độc hại và sửa nguyên nhân xâm nhập trước khi yêu cầu công cụ tìm kiếm đánh giá lại. Việc xóa một vài URL hoặc chỉ thay đổi mật khẩu không bảo đảm website đã sạch. Một quy trình backup, cập nhật, phân quyền, giám sát và ứng phó được chuẩn bị trước sẽ giảm khả năng tái xâm nhập và giúp phục hồi SEO có kiểm soát hơn.
