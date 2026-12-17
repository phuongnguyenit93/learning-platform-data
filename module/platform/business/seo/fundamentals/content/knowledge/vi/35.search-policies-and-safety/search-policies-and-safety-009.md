# Lập kế hoạch khôi phục website sau nội dung rác hoặc phần mềm độc hại, khắc phục nguyên nhân và xác minh

Một website có thể mất khả năng xuất hiện trong Google Search, hiển thị cảnh báo nguy hiểm hoặc làm người dùng bị chuyển đến trang lạ sau khi bị xâm nhập hay xuất bản nội dung vi phạm chính sách. Những sự cố này thường được gọi chung là “website bị hack” hoặc “website bị spam”, nhưng nguyên nhân và quy trình xử lý không giống nhau. Kẻ tấn công có thể chèn trang spam, mã độc, liên kết ẩn, nội dung phishing hoặc chuyển hướng có điều kiện. Trong trường hợp khác, chính chủ website, nhân viên, nhà cung cấp hoặc người dùng đã tạo nội dung spam như doorway pages, nội dung tự động ít giá trị hoặc liên kết thao túng.

Khôi phục website là một quy trình gồm nhiều lớp: xác định loại sự cố; bảo vệ người dùng và hệ thống; bảo toàn bằng chứng; tìm phạm vi ảnh hưởng và nguyên nhân gốc; loại bỏ nội dung/mã độc; sửa lỗ hổng; kiểm tra toàn bộ website; sau đó mới gửi yêu cầu xem xét đến Google nếu loại cảnh báo yêu cầu. Chỉ xóa vài URL spam hoặc gửi yêu cầu review khi lỗ hổng vẫn còn có thể khiến website bị tái xâm nhập và kéo dài thời gian xử lý.

Trong SEO, cần phân biệt ba trạng thái. **Security Issues** trong Google Search Console báo các vấn đề như nội dung bị hack, malware, phần mềm không mong muốn hoặc social engineering có thể gây hại cho người dùng. **Manual Actions** báo những vi phạm chính sách tìm kiếm được người đánh giá của Google xác định thủ công, thường liên quan đến thao túng kết quả và không nhất thiết gây nguy hiểm cho thiết bị. Một vấn đề spam được hệ thống tự động phát hiện có thể không tạo cảnh báo trong hai báo cáo này; sau khi sửa, Google cần crawl và đánh giá lại.

Khôi phục an toàn phải xử lý cả hai mặt: website sạch và nguyên nhân khiến sự cố xảy ra đã được khắc phục. Một trang không còn từ khóa spam nhưng tài khoản quản trị bị chiếm quyền, plugin dễ bị khai thác hoặc mã tự tạo URL vẫn còn thì chưa được xem là phục hồi hoàn tất.

Sau bài học, người học có thể:

- Phân biệt nội dung bị hack, malware, phishing, spam do chủ website và spam do người dùng tạo.
- Phân biệt Security Issues, Manual Actions và vấn đề spam được thuật toán phát hiện.
- Nhận diện dấu hiệu bất thường trong Search Console, kết quả tìm kiếm, nội dung, URL và log máy chủ.
- Lập thứ tự ưu tiên bảo vệ người dùng, cô lập sự cố và bảo toàn bằng chứng.
- Xác định phạm vi ảnh hưởng trên file, cơ sở dữ liệu, tài khoản, DNS, CDN và các dịch vụ tích hợp.
- Phân tích nguyên nhân gốc như phần mềm lỗi thời, thông tin xác thực bị lộ, quyền truy cập quá rộng hoặc thành phần bên thứ ba bị xâm nhập.
- Chọn phương án khôi phục từ bản sao lưu sạch hoặc xây dựng lại môi trường từ nguồn tin cậy.
- Loại bỏ nội dung, mã độc, tài khoản và cơ chế truy cập trái phép mà không phá hủy dữ liệu cần thiết.
- Xử lý URL spam, canonical, redirect, sitemap, robots và internal links sau sự cố.
- Kiểm tra website với người dùng và crawler, trên desktop/mobile và các ngữ cảnh truy cập khác nhau.
- Chuẩn bị yêu cầu xem xét Security Issues hoặc Manual Actions đúng loại.
- Theo dõi trạng thái bảo mật, khả năng lập chỉ mục và hiệu suất organic sau phục hồi.
- Thiết kế biện pháp phòng ngừa tái nhiễm và quy trình ứng phó có người chịu trách nhiệm.

## 1. Phân loại sự cố trước khi bắt đầu khôi phục

Không nên dùng một quy trình duy nhất cho mọi trường hợp. Hãy xác định điều gì đã xảy ra, ai hoặc thành phần nào tạo ra nội dung và liệu người dùng có đang gặp nguy hiểm hay không.

### Nội dung bị hack (hacked content)

Đây là nội dung được đưa lên website mà chủ sở hữu không cho phép, thường do lỗ hổng bảo mật hoặc tài khoản bị chiếm quyền. Google mô tả một số dạng phổ biến:

- **Code injection:** mã JavaScript, iframe hoặc đoạn mã lạ được chèn vào trang hay file tạo trang.
- **Page/URL injection:** kẻ tấn công tạo thêm URL mới trên domain, thường chứa trang spam, trang bán hàng giả, phishing hoặc chuyển hướng.
- **Content injection:** nội dung, từ khóa hoặc liên kết được thêm vào trang hiện có; có thể bị ẩn bằng CSS/HTML hoặc chỉ hiện với crawler.
- **Conditional redirects:** người dùng bị chuyển hướng theo referrer, user-agent, thiết bị hoặc địa chỉ IP; chủ website có thể không thấy khi mở URL theo cách thông thường.

Trang cũ có thể vẫn hiển thị bình thường trong khi hàng trăm URL mới được tạo trong một thư mục lạ. Vì vậy, kiểm tra riêng trang chủ là không đủ.

### Malware và phần mềm không mong muốn

Malware là phần mềm được thiết kế để gây hại cho thiết bị, hệ thống hoặc người dùng. Website bị xâm nhập có thể tải script độc hại, iframe, file thực thi hoặc tài nguyên bên ngoài. Phần mềm không mong muốn có thể dùng hành vi gây hiểu lầm, cài đặt ngoài ý muốn hoặc làm người dùng khó kiểm soát thiết bị.

Một website có thể bị gắn cảnh báo vì chính file mà nó phân phối hoặc vì tài nguyên bên thứ ba nhúng vào trang. Cần xác định file, script, quảng cáo, widget hoặc thư viện bên ngoài nào gây ra vấn đề.

### Phishing và social engineering

Trang có thể giả danh ngân hàng, dịch vụ hỗ trợ, trình duyệt hoặc thương hiệu quen thuộc để dụ người dùng nhập mật khẩu, thông tin thanh toán, gọi số hỗ trợ giả hoặc tải phần mềm. Đây là sự cố bảo vệ người dùng, không chỉ là vấn đề SEO.

### Spam do chủ website hoặc nhà cung cấp tạo ra

Không phải mọi trang spam đều do hacker. Một số ví dụ:

- Tạo hàng loạt doorway pages theo thành phố hoặc từ khóa.
- Tự động xuất bản nội dung mỏng, nội dung sao chép hoặc trang tìm kiếm nội bộ không có giá trị.
- Cloaking hoặc sneaky redirects được triển khai có chủ đích.
- Nhồi từ khóa, text/link ẩn hoặc schema markup gây hiểu lầm.
- Mua bán liên kết hoặc tạo mạng website để thao túng thứ hạng.
- Nội dung bên thứ ba được đặt trên website nhằm khai thác uy tín sẵn có, trái với chính sách site reputation abuse.

Nếu đội ngũ hoặc agency đã chủ động tạo nội dung này, việc chỉ quét malware sẽ không giải quyết vi phạm. Cần sửa chiến lược và quy trình xuất bản.

### Spam do người dùng tạo (user-generated spam)

Diễn đàn, bình luận, hồ sơ thành viên, trang hỏi đáp và khu vực upload có thể bị lợi dụng để đăng link, nội dung quảng cáo, trang phishing hoặc tài khoản tự động. Cần phân biệt spam thông thường với việc tài khoản quản trị hoặc phần mềm nền tảng bị chiếm quyền.

### Bảng phân biệt nhanh

| Tình huống | Dấu hiệu chính | Nơi kiểm tra trong Search Console | Hướng xử lý trọng tâm |
|---|---|---|---|
| Website bị hack | Nội dung/URL/mã không được chủ website tạo | Security Issues; có thể có Manual Actions riêng | Cô lập, tìm entry point, làm sạch và vá lỗ hổng. |
| Malware/phishing | Tải mã độc, file nguy hiểm hoặc lừa lấy thông tin | Security Issues và cảnh báo Safe Browsing | Bảo vệ người dùng, loại bỏ payload và xác minh an toàn. |
| Spam do chủ website | Doorway, nội dung mỏng, cloaking, link scheme | Manual Actions nếu có hành động thủ công; đánh giá thêm theo chính sách | Dừng hoạt động vi phạm và sửa nội dung/quy trình. |
| User-generated spam | Bình luận, hồ sơ hoặc bài đăng spam | Manual Actions có thể báo user-generated spam; Security Issues nếu gây hại | Kiểm duyệt, dọn nội dung và chống lạm dụng. |
| Spam thuật toán | Traffic/visibility giảm nhưng không có thông báo thủ công | Search Console Performance, Indexing; không nhất thiết có cảnh báo | Kiểm tra chính sách và sửa nguyên nhân, chờ crawl/đánh giá lại. |

## 2. Hiểu đúng Security Issues và Manual Actions

Hai báo cáo này có thể cùng xuất hiện trong một sự cố, nhưng không thay thế nhau.

### Security Issues report

Security Issues cho biết Google phát hiện website bị hack hoặc có hành vi có thể gây hại cho khách truy cập. Các nhóm có thể gồm hacked content, malware/unwanted software và social engineering. Trang bị ảnh hưởng có thể xuất hiện cảnh báo trong kết quả tìm kiếm hoặc interstitial warning trên trình duyệt.

Khi mở một vấn đề, Google có thể cung cấp URL mẫu, mô tả và ngày phát hiện đầu tiên. **Danh sách URL mẫu không phải danh sách đầy đủ**. Một báo cáo có một vài URL ví dụ không có nghĩa chỉ những URL đó bị ảnh hưởng.

### Manual Actions report

Manual Actions cho biết người đánh giá của Google đã xác định một phần hoặc toàn bộ website không tuân thủ chính sách spam. Tác động thường là trang hoặc website bị hạ thứ hạng hay bị loại khỏi kết quả tìm kiếm, không nhất thiết có cảnh báo nguy hiểm trên trình duyệt.

Báo cáo có thể hiển thị mẫu URL hoặc pattern bị ảnh hưởng. Cần xử lý toàn bộ phạm vi được mô tả, không chỉ một URL ví dụ.

### Vấn đề do thuật toán phát hiện

Google có thể tự động phát hiện spam hoặc nội dung kém chất lượng mà không tạo Manual Action. Nếu hai báo cáo không có cảnh báo, điều đó không chứng minh website hoàn toàn không có vấn đề. Cần tiếp tục kiểm tra nội dung, log, URL lạ và chính sách. Khi sửa xong, hệ thống cần crawl và đánh giá lại; không có yêu cầu xem xét thủ công nếu không có cảnh báo cần gửi review.

### Không nhầm với sụt giảm traffic thông thường

Organic traffic có thể giảm do mùa vụ, nhu cầu tìm kiếm thay đổi, cập nhật thuật toán, thay đổi SERP, lỗi kỹ thuật, migration hoặc đối thủ cải thiện. Một biểu đồ giảm không đủ để kết luận website bị hack. Hãy đối chiếu Search Console, log, URL bất thường, Security Issues và Manual Actions trước khi chọn hướng xử lý.

## 3. Nhận diện dấu hiệu website có thể bị xâm nhập

Một sự cố có thể được phát hiện qua nhiều nguồn. Không nên đợi Google gửi email mới bắt đầu kiểm tra.

### Dấu hiệu trong kết quả tìm kiếm

- Kết quả `site:example.com` xuất hiện các chủ đề website chưa từng xuất bản.
- URL có slug ngẫu nhiên, thư mục lạ hoặc từ khóa không liên quan.
- Title/snippet chứa nội dung dược phẩm, cờ bạc, khoản vay, hàng giả hoặc thương hiệu không kinh doanh.
- Một số kết quả hiển thị trang tiếng nước ngoài bất thường.
- Người dùng báo khi nhấp kết quả tìm kiếm bị chuyển đến website khác.
- Kết quả cũ biến mất hoặc xuất hiện cảnh báo “This site may be hacked”/cảnh báo nguy hiểm.

### Dấu hiệu trên website

- Có tài khoản quản trị mới không rõ chủ sở hữu.
- Nội dung, liên kết hoặc file mới không có trong lịch sử xuất bản.
- Trang chỉ hiển thị spam khi truy cập từ Google, thiết bị di động hoặc một referrer cụ thể.
- Trang chủ bình thường nhưng trang sâu có redirect hoặc iframe lạ.
- Sitemap có URL không thuộc hệ thống nội dung.
- Có file mới, file sửa đổi gần đây hoặc thư mục lạ trên server.
- Có thay đổi không được phê duyệt trong DNS, CDN, `.htaccess`, cấu hình web server hoặc cron job.

### Dấu hiệu trong dữ liệu vận hành

- Tăng đột biến request đến một nhóm URL mới.
- Tài khoản quản trị đăng nhập từ vị trí hoặc thời điểm bất thường.
- Có thay đổi file ngoài lịch deploy.
- Số trang được lập chỉ mục tăng nhanh nhưng không tương ứng với hoạt động xuất bản.
- Query/impressions mới xuất hiện không liên quan đến ngành.
- CPU, network hoặc outbound requests tăng không rõ lý do.
- Email reset mật khẩu, thay đổi DNS hoặc thay đổi quyền Search Console không do đội ngũ thực hiện.

### Dấu hiệu trong Search Console

- Có thông báo mới trong Messages.
- Security Issues hiển thị hacked content, malware hoặc social engineering.
- Manual Actions hiển thị spam, cloaking hoặc nội dung vi phạm.
- Page Indexing xuất hiện nhiều URL lạ.
- Performance xuất hiện truy vấn và trang đích không liên quan.
- Danh sách verified owners có người không nhận diện được.

### Tìm URL lạ bằng site search

Có thể dùng truy vấn giới hạn domain để tìm các từ khóa không thuộc nội dung doanh nghiệp:

```text
site:example.com
site:example.com casino
site:example.com loan
site:example.com pharmacy
site:example.com "brand-name-not-owned"
```

Đây chỉ là cách khám phá kết quả đã được Google biết đến. Không tìm thấy URL lạ không chứng minh website sạch; URL mới có thể chưa được index hoặc chỉ hiển thị trong một ngữ cảnh nhất định.

## 4. Thiết lập đội ứng phó và mức độ ưu tiên

Sự cố website thường liên quan đến SEO, phát triển, hạ tầng, bảo mật và chăm sóc khách hàng. Cần có một người điều phối và phân công rõ ai có quyền thay đổi production.

### Vai trò thường cần

| Vai trò | Trách nhiệm |
|---|---|
| Incident lead | Điều phối, quyết định mức độ nghiêm trọng, cập nhật trạng thái. |
| Security/IT | Cô lập, điều tra, xử lý tài khoản, server và lỗ hổng. |
| Developer/CMS owner | Khôi phục code, database, plugin, theme và cấu hình. |
| SEO owner | Kiểm tra URL, nội dung, indexability, Search Console và traffic. |
| Hosting/CDN provider | Hỗ trợ log, snapshot, cấu hình và dấu hiệu xâm nhập ở hạ tầng. |
| Legal/Privacy/Support | Đánh giá nghĩa vụ thông báo, dữ liệu bị ảnh hưởng và hỗ trợ người dùng khi cần. |

Một người có thể đảm nhiệm nhiều vai trò ở đội nhỏ, nhưng cần xác định ai phê duyệt thay đổi và ai xác minh kết quả.

### Phân loại mức độ

| Mức | Tình trạng | Ưu tiên |
|---|---|---|
| Critical | Có malware/phishing đang hoạt động, tài khoản quản trị bị chiếm, dữ liệu hoặc người dùng có nguy cơ | Cô lập ngay, bảo vệ người dùng và huy động chuyên gia. |
| High | Có URL spam/redirect trái phép hoặc code injection, chưa xác nhận malware nhưng hệ thống vẫn bị kiểm soát | Hạn chế xuất bản/truy cập, điều tra phạm vi và khắc phục trong thời gian ngắn. |
| Medium | Spam do nội dung/quy trình quản trị hoặc UGC, không có dấu hiệu xâm nhập hạ tầng | Dừng nguồn phát sinh, dọn nội dung và xử lý Search Console. |
| Low/Monitor | Cảnh báo cũ đã được xử lý hoặc tín hiệu chưa xác minh | Thu thập bằng chứng, theo dõi và xác nhận trước khi thay đổi. |

Đây là cách phân loại vận hành minh họa, không phải mức độ do Google quy định. Nếu có rủi ro cho người dùng hoặc dữ liệu, ưu tiên an toàn và quy trình ứng phó sự cố của tổ chức.

## 5. Bảo toàn bằng chứng trước khi dọn dẹp

Khi website bị xâm nhập, xóa ngay file lạ có thể làm mất dấu vết giúp tìm nguyên nhân. Cần bảo toàn bản sao phục vụ điều tra trước khi thay đổi hệ thống, trừ trường hợp phải cô lập khẩn cấp để ngăn thiệt hại tiếp diễn.

### Những dữ liệu cần lưu

- Snapshot hoặc bản sao hệ thống hiện tại ở trạng thái sự cố.
- Bản sao database và thư mục website.
- Web server access/error logs, authentication logs và log từ WAF/CDN.
- Lịch sử deploy, cập nhật CMS, plugin/theme và thay đổi cấu hình.
- Danh sách tài khoản, quyền truy cập, API keys và phiên đăng nhập.
- DNS records, cấu hình CDN, reverse proxy và firewall.
- Danh sách URL bị ảnh hưởng từ Search Console.
- Email/thông báo Security Issues, Manual Actions và cảnh báo nhà cung cấp.
- Thời điểm phát hiện, người phát hiện và các hành động đã thực hiện.

### Giữ bản sao an toàn

Đặt bản sao bằng chứng ở vị trí hạn chế truy cập, ghi thời điểm và người tạo. Không tải payload độc hại về máy làm việc thông thường hoặc mở file nghi ngờ bằng ứng dụng không an toàn. Nếu cần phân tích sâu, sử dụng môi trường cô lập và người có chuyên môn.

### Ghi lại timeline

Tạo dòng thời gian gồm:

- Lần cuối website được xác nhận sạch.
- Lần cập nhật phần mềm hoặc plugin gần nhất.
- Lần đăng nhập hoặc thay đổi quyền bất thường.
- Thời điểm xuất hiện URL/nội dung lạ.
- Thời điểm Google phát hiện vấn đề.
- Các hành động cô lập và khôi phục.

Timeline giúp kết nối log với thay đổi hệ thống và xác định điểm xâm nhập có khả năng nhất.

### Không ghi đè bản sao lưu tốt

Giữ riêng backup trước sự cố, snapshot trong sự cố và bản sao sau khi làm sạch. Không ghi đè bản backup tốt bằng dữ liệu có thể đã bị xâm nhập.

## 6. Cô lập sự cố và bảo vệ tài khoản

Mục tiêu đầu tiên là ngăn kẻ tấn công tiếp tục thay đổi website hoặc gây hại cho khách truy cập trong khi đội ngũ điều tra.

### Cô lập theo phạm vi

Tùy kiến trúc, đội kỹ thuật có thể:

- Đưa website vào maintenance hoặc trang thông báo an toàn.
- Tạm dừng chức năng upload, đăng ký, bình luận hoặc xuất bản công khai đang bị lạm dụng.
- Hạn chế truy cập admin và các điểm quản trị từ nguồn tin cậy.
- Cô lập máy chủ hoặc thành phần bị xâm nhập khỏi hệ thống nội bộ khi cần.
- Chặn tài nguyên độc hại đã xác định ở tầng server/CDN/WAF.

Không áp dụng một biện pháp chặn diện rộng mà chưa hiểu tác động. Ví dụ, tắt toàn bộ website có thể làm gián đoạn dịch vụ; nhưng để một trang phishing hoạt động cũng gây hại. Incident lead cần cân bằng an toàn, tính liên tục và phạm vi sự cố.

### Bảo vệ thông tin xác thực

Rà soát và thu hồi quyền truy cập không còn tin cậy:

- Tài khoản CMS và hosting.
- SSH/SFTP/FTP và khóa truy cập.
- Tài khoản database.
- Tài khoản registrar, DNS và CDN.
- API tokens, webhook và service accounts.
- Tài khoản email dùng để reset mật khẩu.
- Search Console và các công cụ quản trị website.
- Tài khoản nhà cung cấp hoặc agency có quyền truy cập.

Đổi mật khẩu và thu hồi session/token từ thiết bị sạch. Bật MFA cho các tài khoản quan trọng. Nếu nghi ngờ máy tính của quản trị viên bị nhiễm, làm sạch hoặc thay thiết bị trước khi nhập thông tin xác thực mới.

### Kiểm tra quyền quản trị

- Xác minh từng tài khoản có chủ sở hữu rõ.
- Thu hồi tài khoản lạ hoặc không còn cần thiết.
- Kiểm tra quyền của agency, nhà phát triển và cộng tác viên cũ.
- Kiểm tra verified owners trong Search Console.
- Kiểm tra người dùng có quyền trên cloud, DNS, CDN và hosting.
- Rà soát các khóa và tích hợp không còn sử dụng.

Không xóa tài khoản trước khi lưu bằng chứng cần thiết. Ghi lại tên tài khoản, quyền, thời điểm và hành động thu hồi.

## 7. Xác định phạm vi ảnh hưởng

Danh sách URL trong Search Console chỉ là điểm bắt đầu. Kẻ tấn công có thể tạo nhiều trang hơn, ẩn trang theo referrer hoặc dùng một cơ chế tự sinh URL.

### Kiểm tra Security Issues

1. Chọn đúng property đã xác minh.
2. Mở từng nhóm vấn đề.
3. Ghi mô tả, ngày phát hiện và URL mẫu.
4. Ghi rõ nhóm có thể gây malware, social engineering, hacked content hoặc nội dung khác.
5. Đối chiếu URL mẫu với log, file và database.
6. Không giả định URL mẫu là danh sách đầy đủ.

### Kiểm tra Manual Actions

Mở từng hành động, ghi loại vi phạm và pattern URL bị ảnh hưởng. Ví dụ có thể là spam do người dùng, nội dung mỏng, cloaking, hidden text hoặc các vi phạm khác. Nếu có nhiều hành động, cần xử lý tất cả.

### Kiểm tra URL như Google nhìn thấy

URL Inspection có thể giúp xem phiên bản Google thu thập. Một số hack chỉ hiển thị cho crawler hoặc khi request có referrer nhất định. Với URL nghi ngờ có malware, không nên mở trực tiếp bằng trình duyệt làm việc thông thường. Dùng công cụ kiểm tra an toàn hoặc môi trường cô lập theo hướng dẫn của đội bảo mật.

### Kiểm tra khác biệt theo ngữ cảnh

So sánh khi phù hợp:

- Desktop và mobile.
- Người dùng chưa đăng nhập và đã đăng nhập.
- Request thông thường và request có referrer từ Google Search.
- Trang chủ và URL sâu.
- HTML response và nội dung sau render.

Mục tiêu là phát hiện redirect hoặc nội dung có điều kiện. Không dùng kỹ thuật này để tạo cloaking; đây là kiểm tra phòng thủ để xác định nội dung nào đang được phân phối.

### Kiểm tra dữ liệu server và CMS

- Danh sách file mới/sửa đổi ngoài lịch triển khai.
- File cấu hình web server và quy tắc rewrite.
- Template, theme, plugin và thư viện bên thứ ba.
- Tài khoản quản trị, session và quyền database.
- Bài viết, trang, taxonomy, media và bảng lưu redirect.
- Cron jobs, scheduled tasks và script tự động.
- Sitemap, robots, canonical và internal links.
- DNS, CDN, proxy, WAF và script bên thứ ba.

### Kiểm tra URL spam đã được index

Dùng site-restricted search và báo cáo Page Indexing để tìm URL không thuộc cấu trúc website. Đối chiếu thời điểm được index với log và lịch sử xuất bản. Không xóa hàng loạt URL chỉ vì slug lạ trước khi xác định chúng có phải nội dung hợp lệ hay không.

## 8. Tìm nguyên nhân gốc và đường xâm nhập

Loại bỏ trang spam mà không sửa điểm xâm nhập chỉ giải quyết triệu chứng. Một website có thể sạch trong vài giờ rồi bị chèn lại cùng nội dung.

### Phần mềm lỗi thời

CMS, plugin, theme, thư viện hoặc runtime chưa được vá có thể chứa lỗ hổng đã biết. Kiểm tra phiên bản tại thời điểm xảy ra sự cố và đối chiếu với thông báo bảo mật của nhà cung cấp.

### Thông tin xác thực bị lộ

Mật khẩu yếu, tái sử dụng, bị lộ qua email hoặc thiết bị nhiễm mã độc có thể cho phép đăng nhập trái phép. Kiểm tra login history, MFA, reset events và tài khoản được tạo mới.

### Quyền truy cập quá rộng

Thư mục upload có quyền thực thi, file cấu hình có thể ghi bởi tài khoản không phù hợp hoặc nhiều người dùng chung tài khoản quản trị làm tăng phạm vi thiệt hại.

### Thành phần bên thứ ba

Plugin, widget, quảng cáo, script analytics, thư viện hoặc tích hợp có thể bị xâm nhập hoặc bị thay đổi. Kiểm tra nguồn tải, phiên bản, domain script và lịch sử thay đổi.

### Tài khoản hosting hoặc hạ tầng

Nếu tài khoản cloud, hosting, DNS, CDN hoặc registrar bị chiếm, kẻ tấn công có thể thay đổi nội dung và luồng truy cập mà không sửa CMS. Cần xem log ở các tầng này.

### Khu vực người dùng tạo nội dung

Form, upload, comment, forum, profile và API công khai có thể bị lợi dụng để tạo URL hoặc nội dung spam. Xác định cơ chế đăng, kiểm duyệt và quyền index.

### Quy trình triển khai không an toàn

Backup cũ có thể chứa lỗ hổng; môi trường staging có thể dùng mật khẩu production; secret có thể bị commit vào repository; tài khoản của nhà cung cấp cũ có thể vẫn còn quyền.

### Tạo timeline nguyên nhân

Ghép log đăng nhập, thay đổi file, deploy, request bất thường và lần đầu Google phát hiện. Kết luận nguyên nhân nên ghi mức độ tin cậy:

- Đã xác nhận bằng log hoặc bằng chứng kỹ thuật.
- Có khả năng cao nhưng thiếu một phần dữ liệu.
- Chưa xác định; cần điều tra thêm.

Không ghi “do plugin X” nếu chỉ phát hiện plugin đó đã lỗi thời nhưng chưa có bằng chứng nó là điểm xâm nhập.

## 9. Chọn phương án khôi phục: backup sạch hay rebuild

Hai phương án thường dùng là phục hồi từ bản sao lưu sạch đã xác minh hoặc xây dựng lại môi trường từ mã nguồn/phần mềm tin cậy. Không có một phương án phù hợp cho mọi sự cố.

### Khi có thể dùng backup

- Có backup từ thời điểm trước khi bị xâm nhập.
- Nguồn backup có tính toàn vẹn và có thể xác minh.
- Biết những thay đổi hợp lệ cần giữ lại sau thời điểm backup.
- Điểm xâm nhập đã được xác định và khắc phục.
- Có thể kiểm tra backup trong môi trường cô lập trước khi đưa lên production.

### Khi nên rebuild

- Không biết thời điểm xâm nhập.
- Backup có thể đã chứa backdoor.
- Mã nguồn hoặc cấu hình bị thay đổi rộng.
- Server hoặc tài khoản hạ tầng bị chiếm quyền.
- Không thể xác minh tính sạch của các file quan trọng.
- Hệ thống cũ không còn được hỗ trợ hoặc có nhiều lỗ hổng chưa vá.

### Phân biệt backup dữ liệu và backup mã nguồn

Database có thể chứa nội dung spam hoặc tài khoản lạ; thư mục file có thể chứa mã độc; backup cấu hình có thể giữ lại quy tắc redirect. Không nên restore toàn bộ snapshot mà chưa hiểu thành phần nào đã bị xâm nhập.

### Giữ lại dữ liệu kinh doanh hợp lệ

Nếu cần khôi phục đơn hàng, khách hàng, giao dịch hoặc hồ sơ, phối hợp với chủ sở hữu dữ liệu để xác định nguồn đáng tin cậy và kiểm tra tính toàn vẹn. Không nhập lại database có thể chứa tài khoản, script hoặc nội dung độc hại mà chưa làm sạch.

## 10. Loại bỏ nội dung spam và mã độc

Việc làm sạch cần bao phủ cả nội dung hiển thị, file tạo nội dung, cơ sở dữ liệu, tài khoản và cơ chế tự sinh trang.

### Nội dung và URL được chèn

- Xóa trang phishing, trang spam và nội dung không được phép.
- Xóa liên kết ẩn, text ẩn và nội dung được chèn vào trang thật.
- Gỡ script, iframe hoặc tài nguyên bên ngoài không hợp lệ.
- Xóa hoặc sửa redirect độc hại.
- Xóa sitemap giả hoặc danh sách URL được chèn.
- Kiểm tra nội dung lạ trong title, meta description, alt, schema và template.

### File và cấu hình

- So sánh file với phiên bản chuẩn từ repository hoặc nhà cung cấp.
- Thay file bị sửa bằng bản sạch.
- Kiểm tra cấu hình web server, rewrite rules và access controls.
- Kiểm tra scheduled tasks và script tự chạy.
- Gỡ plugin/theme không rõ nguồn hoặc không còn sử dụng.
- Cài lại thành phần từ nguồn chính thức, sau đó cập nhật bản vá.

### Database và tài khoản

- Tìm bài viết, trang, user, option, widget hoặc redirect lạ.
- Xóa tài khoản không được ủy quyền sau khi bảo toàn bằng chứng.
- Rà soát quyền và session.
- Kiểm tra nội dung trong trường dữ liệu ít được chú ý như custom fields, metadata và cấu hình plugin.

### Không chỉ xóa những URL Google liệt kê

URL mẫu trong Security Issues chỉ là một phần. Quét toàn bộ site, file và database để tìm cùng mẫu nội dung, cùng cơ chế tạo URL hoặc cùng payload. Kiểm tra thêm các thư mục và subdomain có liên quan.

### Không chỉ chặn bằng robots.txt

Chặn URL spam trong `robots.txt` không xóa nội dung khỏi server và có thể ngăn crawler truy cập để nhận biết trạng thái đã sửa. Nếu URL độc hại đã bị gỡ, trả status phù hợp như `404` hoặc `410`. Nếu nội dung hợp lệ được khôi phục, trả nội dung sạch với status phù hợp. Không dùng robots.txt như biện pháp thay thế cho dọn dẹp.

### Không redirect toàn bộ URL spam về trang chủ

Redirect mọi URL lạ về trang chủ có thể tạo trải nghiệm không liên quan và làm khó việc xác định nội dung đã bị xóa. Chỉ redirect khi có URL thay thế thực sự tương đương. Nếu không có, trả `404` hoặc `410`.

## 11. Khắc phục nguyên nhân để ngăn tái nhiễm

Sau khi làm sạch, sửa lỗ hổng và giảm quyền truy cập để kẻ tấn công không thể lặp lại cùng phương thức.

### Cập nhật và thay thế thành phần

- Cập nhật CMS, plugin, theme, runtime và thư viện lên phiên bản được hỗ trợ.
- Gỡ thành phần không sử dụng.
- Chỉ cài plugin/theme từ nguồn đáng tin cậy.
- Kiểm tra thông báo bảo mật và lịch cập nhật.
- Thay thế thành phần đã ngừng hỗ trợ nếu không có bản vá.

### Tài khoản và quyền hạn

- Dùng tài khoản riêng cho từng người.
- Bật MFA cho quản trị, hosting, DNS và email.
- Áp dụng nguyên tắc quyền tối thiểu.
- Thu hồi quyền của nhân viên/agency không còn làm việc.
- Giới hạn quyền ghi file và upload theo nhu cầu.
- Dùng khóa truy cập có vòng đời và quy trình thu hồi.

### Hạ tầng và cấu hình

- Bảo vệ admin endpoints.
- Cấu hình HTTPS và cập nhật chứng chỉ.
- Kiểm tra file permissions và directory listing.
- Giới hạn khả năng thực thi trong thư mục upload.
- Dùng WAF/CDN và rate limiting phù hợp.
- Tắt dịch vụ, cổng và module không cần thiết.
- Bảo vệ backup và môi trường staging.

### Secret và tích hợp

- Thay API keys, database credentials, tokens và webhook secrets có thể đã lộ.
- Kiểm tra OAuth apps và service accounts.
- Không lưu secret trong mã nguồn công khai.
- Hạn chế domain/script bên thứ ba được phép chạy.
- Kiểm tra quyền của nền tảng quảng cáo và công cụ marketing.

### Backup và phục hồi

- Lưu backup định kỳ ở vị trí tách biệt.
- Bảo vệ backup khỏi tài khoản production bị chiếm.
- Kiểm tra khả năng restore thực tế.
- Lưu ít nhất một bản sao đã xác minh sạch trước sự cố.
- Ghi lại RPO/RTO phù hợp với mức độ quan trọng của website.

## 12. Xử lý URL spam và cấu trúc SEO sau khôi phục

Sau khi nội dung và hệ thống đã sạch, cần kiểm tra cách Google có thể tiếp tục crawl, index hoặc hiển thị các URL bị ảnh hưởng.

### Phân loại URL theo trạng thái mong muốn

| Loại URL | Trạng thái phù hợp |
|---|---|
| Trang hợp lệ bị sửa nội dung | Khôi phục nội dung đúng, trả `200 OK`, canonical phù hợp. |
| URL spam không tồn tại sau khi xóa | Trả `404` hoặc `410`; không redirect về trang chủ nếu không có nội dung tương đương. |
| URL cũ có trang thay thế tương đương | Redirect vĩnh viễn đến URL thay thế phù hợp. |
| Trang hợp lệ nhưng cần cập nhật | Giữ URL ổn định, cập nhật nội dung và internal links. |
| Trang UGC hợp lệ | Giữ nội dung hữu ích, kiểm duyệt và áp dụng biện pháp chống spam phù hợp. |

### Sitemap

- Xóa URL spam, URL lỗi và URL không còn tồn tại khỏi sitemap.
- Chỉ liệt kê URL chuẩn, có thể crawl và được xuất bản hợp lệ.
- Kiểm tra sitemap index và các sitemap theo locale hoặc loại nội dung.
- Gửi lại sitemap sau khi cấu trúc đã sạch.

Sitemap không phải công cụ xóa URL khỏi chỉ mục. Nó giúp Google khám phá URL; trạng thái HTTP và nội dung mới là tín hiệu quan trọng để xử lý URL đã bị gỡ.

### Canonical

Kiểm tra canonical trên các trang hợp lệ để tránh URL sạch bị canonical sang trang spam hoặc URL không liên quan. Không canonical tất cả URL spam về trang chủ để che giấu sự cố.

### Robots và meta robots

Đảm bảo các trang cần Google kiểm tra không bị chặn ngoài ý muốn. Với URL đã xóa, trả `404/410`; với trang cần giữ nhưng không muốn index, dùng chỉ thị phù hợp sau khi xác định mục tiêu. Không chặn crawl bằng robots.txt rồi kỳ vọng Google đọc được `noindex` hoặc nội dung đã sửa.

### Internal links và điều hướng

- Xóa liên kết nội bộ đến trang spam hoặc URL đã gỡ.
- Sửa menu, footer, breadcrumb và related content bị chèn.
- Kiểm tra link trong template và dữ liệu có cấu trúc.
- Đảm bảo người dùng không bị dẫn qua trang trung gian lạ.

### Structured data

Kiểm tra JSON-LD hoặc microdata để loại bỏ nội dung, URL, đánh giá hoặc thông tin tổ chức bị chèn. Structured data cần phản ánh nội dung nhìn thấy được và dữ liệu thật.

### Không dùng công cụ tạm thời thay cho sửa nguồn

Google có công cụ Removals để tạm thời ẩn một số URL khỏi kết quả, nhưng công cụ này không xóa nội dung trên website và không sửa lỗ hổng. Chỉ dùng khi cần giảm khả năng hiển thị tạm thời trong lúc xử lý, đồng thời vẫn phải gỡ nội dung và trả trạng thái phù hợp.

## 13. Kiểm tra toàn bộ website trước khi mở lại

Không đưa website trở lại trạng thái hoạt động bình thường chỉ vì trang chủ mở được. Cần kiểm tra phạm vi sự cố và các luồng người dùng quan trọng.

### Kiểm tra file và database

- So sánh file với nguồn sạch hoặc baseline.
- Quét malware bằng công cụ phù hợp.
- Kiểm tra tài khoản, nội dung, quyền và scheduled tasks.
- Kiểm tra cấu hình, redirect và script bên ngoài.
- Xác minh file upload không thực thi mã ngoài dự kiến.
- Kiểm tra backup sạch có thể khôi phục.

Một công cụ quét không phát hiện malware không chứng minh hệ thống sạch tuyệt đối. Kết hợp kiểm tra tự động, so sánh file, log và đánh giá của người có chuyên môn.

### Kiểm tra HTTP và nội dung

- URL chính trả đúng status.
- Không còn redirect không mong muốn.
- Không có iframe hoặc script lạ.
- Nội dung hiển thị đúng trên desktop và mobile.
- HTML được render cho người dùng và Google không có khác biệt bất thường.
- Các file tải xuống không chứa phần mềm không mong muốn.
- Form, đăng nhập, thanh toán và chức năng chính hoạt động.

### Kiểm tra ngữ cảnh truy cập

Kiểm tra một số URL quan trọng theo nhiều điều kiện hợp lệ:

- Người dùng desktop/mobile.
- Người dùng mới và đã đăng nhập.
- Request có referrer từ Google và request trực tiếp.
- Các locale hoặc khu vực website hỗ trợ.
- Các trang sâu và URL có query parameters.

Mục tiêu là phát hiện redirect có điều kiện hoặc nội dung chỉ xuất hiện trong một ngữ cảnh. Không dùng kết quả của một lần mở trang làm bằng chứng duy nhất.

### Kiểm tra Search Console

- Security Issues không còn issue chưa xử lý.
- Manual Actions được đọc và xử lý riêng.
- URL Inspection cho thấy Google có thể truy cập trang hợp lệ.
- Page Indexing không còn mẫu URL spam mới phát sinh.
- Sitemap chỉ chứa URL đúng.
- Messages không có cảnh báo mới chưa đọc.

### Kiểm tra từ bên ngoài

Kiểm tra Safe Browsing status và cảnh báo trình duyệt sau khi website đã được làm sạch. Cảnh báo có thể cập nhật chậm hơn trạng thái xử lý; không nên kết luận thất bại chỉ vì trình duyệt còn hiển thị cảnh báo ngay sau khi Google đã xác nhận.

## 14. Lập kế hoạch mở lại website

Mở lại website theo từng giai đoạn giúp phát hiện vấn đề trước khi toàn bộ người dùng quay lại.

### Trước khi mở lại

- Xác nhận lỗ hổng gốc đã được vá hoặc cơ chế bị lạm dụng đã được loại bỏ.
- Thu hồi thông tin xác thực bị lộ và tài khoản trái phép.
- Kiểm tra các URL mẫu và toàn bộ nhóm liên quan.
- Kiểm tra chức năng quan trọng và trải nghiệm người dùng.
- Có bản backup sạch sau khôi phục.
- Có người trực theo dõi log, cảnh báo và phản hồi.

### Mở lại theo giai đoạn

1. Đưa môi trường staging đã làm sạch vào kiểm thử.
2. Kiểm tra với đội kỹ thuật và SEO.
3. Mở lại chức năng thiết yếu.
4. Theo dõi log, redirect, request bất thường và lỗi server.
5. Mở lại các tính năng đăng ký, bình luận, upload hoặc xuất bản sau khi đã có kiểm soát.
6. Theo dõi cảnh báo và phản hồi người dùng.

### Khi nào cần giữ website ở chế độ hạn chế?

Nếu chưa biết điểm xâm nhập, chưa thu hồi được quyền truy cập hoặc vẫn có URL phishing/malware đang hoạt động, tiếp tục cô lập thành phần bị ảnh hưởng và nhờ chuyên gia bảo mật. Không mở toàn bộ chức năng chỉ vì áp lực traffic.

## 15. Gửi yêu cầu xem xét Security Issues

Khi tất cả vấn đề bảo mật đã được khắc phục trên toàn bộ website, chủ sở hữu đã xác minh trong Search Console có thể gửi yêu cầu xem xét trong Security Issues report.

### Điều kiện trước khi gửi

- Tất cả issue trong báo cáo đã được xử lý.
- Các URL ví dụ và các URL cùng mẫu đã được kiểm tra.
- Không còn malware, phishing, redirect độc hại hoặc nội dung bị hack.
- Lỗ hổng và điểm xâm nhập đã được khắc phục.
- Website đã được kiểm thử sau khi làm sạch.
- Nội dung và tài nguyên bên thứ ba không còn gây vấn đề.

### Nội dung yêu cầu review

Một yêu cầu tốt cần:

1. Nêu đúng loại vấn đề và phạm vi ảnh hưởng.
2. Mô tả nội dung/mã/tài khoản đã được làm sạch.
3. Giải thích nguyên nhân gốc và cách đã khắc phục.
4. Nêu cách đã kiểm tra toàn bộ website.
5. Cung cấp kết quả và bằng chứng phù hợp.

### Mẫu mô tả Security Issues review

```text
Chúng tôi đã xử lý vấn đề [tên nhóm Security Issue] trên property [domain].

Phạm vi phát hiện:
- Các URL mẫu và các URL cùng mẫu đã được rà soát.
- Chúng tôi phát hiện [mô tả ngắn nội dung hoặc mã bị chèn].

Khắc phục:
- Đã loại bỏ [nội dung/mã/tệp/tài khoản] trái phép.
- Đã khôi phục các trang hợp lệ từ nguồn sạch.
- Đã cập nhật [CMS/plugin/thành phần] và sửa [nguyên nhân gốc].
- Đã thu hồi thông tin xác thực và quyền truy cập không hợp lệ.

Xác minh:
- Đã kiểm tra các URL mẫu và toàn bộ nhóm URL liên quan.
- Đã kiểm tra redirect, script, file tải xuống và nội dung được render.
- Đã quét file/database và theo dõi log sau khi mở lại.
- Kết quả kiểm tra hiện không còn phát hiện vấn đề thuộc nhóm này.

Chúng tôi đề nghị Google xem xét lại Security Issues của website.
```

Đây là mẫu cấu trúc. Chỉ ghi những bước thực sự đã hoàn thành; không tuyên bố “đã sạch toàn bộ” nếu chưa có kiểm tra đủ phạm vi.

### Thời gian xử lý

Google cho biết review malware có thể mất vài ngày; review website bị hack với nội dung spam có thể mất vài tuần do cần điều tra thủ công hoặc xử lý lại các trang. Không gửi lặp yêu cầu khi một yêu cầu khác vẫn đang chờ quyết định.

## 16. Xử lý Manual Actions và vấn đề spam riêng biệt

Nếu website bị Manual Action, quy trình cần dựa trên loại vi phạm trong báo cáo. Không phải mọi Manual Action đều do hacker.

### Đọc đúng phạm vi

- Mở mô tả hành động.
- Ghi loại vi phạm và pattern URL.
- Kiểm tra các trang bị ảnh hưởng.
- Đối chiếu nội dung, code, link và lịch sử hoạt động của đội ngũ/agency.
- Xác định vi phạm do chủ website, nhà cung cấp hay người dùng tạo.

### Dọn toàn bộ phạm vi vi phạm

Ví dụ:

- Với cloaking/sneaky redirects: so sánh nội dung Google thấy với người dùng, sửa code và redirect có điều kiện.
- Với hidden text/keyword stuffing: loại bỏ text/link ẩn và nội dung nhồi từ khóa.
- Với thin content/doorway: xóa, hợp nhất hoặc viết lại trang để có giá trị riêng.
- Với user-generated spam: dọn nội dung spam, xử lý tài khoản và cải thiện kiểm duyệt.
- Với unnatural links: dừng chiến dịch vi phạm, cố gắng gỡ hoặc qualifier link phù hợp và chỉ cân nhắc disavow theo hướng dẫn Google.

### Đảm bảo Google có thể truy cập trang cần đánh giá

Các trang thuộc phạm vi xem xét cần truy cập được. Không để login, paywall, robots.txt hoặc `noindex` ngăn Google kiểm tra nội dung đã sửa khi quy trình yêu cầu crawl.

### Mẫu mô tả Manual Action review

```text
Chúng tôi đã rà soát Manual Action [tên hành động] trên property [domain].

Vấn đề được xác định:
- [Mô tả chính xác nội dung hoặc kỹ thuật vi phạm].
- Phạm vi ảnh hưởng: [URL/pattern/thư mục].

Các thay đổi đã thực hiện:
- Đã gỡ hoặc sửa [ví dụ nội dung/trang/code] vi phạm.
- Đã xử lý toàn bộ URL thuộc pattern được nêu.
- Đã thay đổi quy trình [xuất bản/UGC/đối tác/agency] để ngăn tái diễn.

Xác minh:
- Đã crawl và kiểm tra lại các URL bị ảnh hưởng.
- Đã kiểm tra nội dung người dùng và crawler nhận được.
- Đã lưu ví dụ trước/sau và kết quả kiểm tra.

Chúng tôi đề nghị Google xem xét lại hành động thủ công này.
```

### Nếu không có Manual Action

Không tự tạo một yêu cầu reconsideration cho vấn đề thuật toán. Sửa nội dung và kỹ thuật, để Google crawl và đánh giá lại. Tiếp tục theo dõi Performance và Page Indexing để xác định tín hiệu phục hồi.

## 17. Theo dõi phục hồi SEO sau sự cố

Việc website sạch không đồng nghĩa traffic và thứ hạng lập tức trở lại mức cũ. Google cần thời gian crawl lại, đánh giá nội dung và cập nhật cảnh báo. Người làm SEO cần theo dõi dữ liệu thay vì đưa ra cam kết thời gian phục hồi cố định.

### Tạo baseline trước và sau sự cố

Lưu dữ liệu trước sự cố nếu có:

- Clicks và impressions theo ngày/tuần.
- Queries và landing pages quan trọng.
- Quốc gia và thiết bị.
- Số URL indexable và số URL được index.
- Organic sessions và conversions.
- Server logs, crawl errors và response status.
- Ngày Google phát hiện sự cố và ngày làm sạch.

### Theo dõi Search Console Performance

So sánh theo query, page, country và device. Xem nhóm trang nào phục hồi trước, trang nào vẫn mất impressions và liệu có truy vấn spam mới xuất hiện hay không.

### Theo dõi Page Indexing

- URL spam đã xóa có dần biến mất sau khi Google xử lý lại không?
- Trang hợp lệ đã phục hồi có thể được crawl và index không?
- Có URL mới bất thường được phát hiện không?
- Có lỗi server, redirect hoặc canonical sai sau khi khôi phục không?

### Theo dõi crawl logs

Quan sát Googlebot và crawler hợp lệ truy cập các URL đã khôi phục. Kiểm tra response, tần suất crawl và lỗi. Không dựa vào user-agent tự khai báo để kết luận request thực sự đến từ Google; khi cần xác minh, dùng quy trình xác thực crawler chính thức.

### Theo dõi cảnh báo Safe Browsing

Sau khi review được chấp thuận, cảnh báo trình duyệt và kết quả tìm kiếm có thể cần thêm thời gian để cập nhật. Kiểm tra Search Console và Safe Browsing status, sau đó xác minh từ trình duyệt khi trạng thái đã đồng bộ.

### Không nhầm phục hồi bảo mật với phục hồi thứ hạng

Google có thể xác nhận website sạch nhưng thứ hạng vẫn thay đổi do nội dung, cạnh tranh, nhu cầu, thuật toán hoặc thời gian ngừng hoạt động. Báo cáo hai nhóm KPI riêng:

- Security recovery: issue được giải quyết, cảnh báo được gỡ, không tái nhiễm.
- SEO recovery: crawl/index, impressions, clicks, traffic và conversion.

### Không yêu cầu index hàng loạt mọi URL

Sau khi dọn sạch, cập nhật sitemap và dùng URL Inspection cho các trang quan trọng khi cần. Không gửi yêu cầu lập chỉ mục cho hàng nghìn URL spam hoặc URL đã bị xóa.

## 18. Phòng ngừa tái diễn

Một quy trình phòng ngừa tốt kết hợp kiểm soát kỹ thuật, quyền truy cập, giám sát và quản trị nội dung.

### Cập nhật phần mềm

- Có lịch cập nhật CMS, plugin, theme, thư viện và hệ điều hành.
- Theo dõi thông báo bảo mật từ nhà cung cấp.
- Loại bỏ thành phần không sử dụng.
- Kiểm thử bản cập nhật trên staging.
- Có quy trình vá khẩn cấp cho lỗ hổng nghiêm trọng.

### Quản lý tài khoản

- MFA cho tài khoản quản trị và hạ tầng.
- Tài khoản riêng, không chia sẻ mật khẩu.
- Quyền tối thiểu theo vai trò.
- Thu hồi quyền khi nhân sự hoặc agency kết thúc hợp đồng.
- Kiểm tra định kỳ verified owners trong Search Console.
- Lưu nhật ký thay đổi quyền.

### Bảo vệ file và hạ tầng

- Hạn chế quyền ghi và thực thi file.
- Bảo vệ thư mục upload.
- Giới hạn admin endpoints.
- Dùng WAF, rate limiting và giám sát request bất thường.
- Bảo vệ DNS, registrar, CDN và hosting.
- Tắt dịch vụ không cần thiết.

### Backup và diễn tập

- Backup tự động và lưu tách biệt.
- Kiểm tra tính toàn vẹn và khả năng restore.
- Giữ bản sao sạch trước sự cố.
- Diễn tập quy trình phục hồi.
- Ghi rõ người phê duyệt và thứ tự khôi phục.

### Giám sát Search Console và website

- Xác minh các property quan trọng.
- Bật nhận thông báo cho người chịu trách nhiệm.
- Theo dõi Security Issues và Manual Actions.
- Kiểm tra bất thường về số URL index, query và impressions.
- Dùng site search định kỳ để tìm trang lạ.
- Theo dõi log server và thay đổi file.
- Kiểm tra Safe Browsing và tài nguyên bên thứ ba.

### Ngăn user-generated spam

- Kiểm duyệt tài khoản mới và nội dung có rủi ro.
- Áp dụng rate limiting và cơ chế chống bot phù hợp.
- Hạn chế link trong tài khoản mới hoặc nội dung chưa được tin cậy.
- Dùng `rel="ugc"` hoặc `nofollow` cho link UGC khi phù hợp.
- Có công cụ báo cáo và quy trình xử lý spam.
- Theo dõi tăng đột biến bài đăng, URL public và tài khoản mới.
- Không index tự động mọi nội dung chưa được kiểm duyệt nếu nền tảng có nguy cơ bị lạm dụng.

### Quản lý bên thứ ba

- Kiểm tra quyền của agency, nhà phát triển và nhà cung cấp.
- Hạn chế script quảng cáo và widget không cần thiết.
- Đánh giá nguồn tải plugin và tích hợp.
- Yêu cầu thông báo khi có thay đổi production.
- Thu hồi token và tài khoản khi kết thúc hợp tác.

## 19. Kế hoạch phục hồi theo giai đoạn

Bảng dưới đây là mẫu quản lý sự cố. Thời gian thực tế phụ thuộc quy mô, loại tấn công, mức độ ảnh hưởng và nguồn lực.

| Giai đoạn | Công việc | Người phụ trách chính | Điều kiện hoàn tất |
|---|---|---|---|
| 1. Phát hiện | Ghi nhận cảnh báo, xác định người điều phối và mức độ | Incident lead | Có incident record và phạm vi ban đầu. |
| 2. Bảo vệ | Cô lập thành phần, hạn chế truy cập và bảo vệ người dùng | Security/IT | Không còn hoạt động gây hại đang tiếp diễn trong phạm vi kiểm soát. |
| 3. Bảo toàn | Lưu snapshot, log, database và cấu hình | Security/IT | Có bằng chứng và timeline ban đầu. |
| 4. Điều tra | Tìm URL, file, tài khoản, lỗ hổng và nguyên nhân gốc | Security/Developer | Có phạm vi và giả thuyết nguyên nhân được ghi nhận. |
| 5. Làm sạch | Restore/rebuild, loại nội dung và mã trái phép | Developer/Security | Toàn bộ mẫu và phạm vi liên quan được làm sạch. |
| 6. Gia cố | Vá lỗi, đổi secret, thu hồi quyền và bảo vệ hạ tầng | Security/IT | Điểm xâm nhập đã được xử lý. |
| 7. Kiểm thử | Crawl, kiểm tra URL, file, redirect, chức năng và Search Console | Developer/SEO | Checklist validation đạt. |
| 8. Mở lại | Khôi phục dịch vụ theo giai đoạn và giám sát | Incident lead | Không phát hiện hoạt động bất thường mới. |
| 9. Review Google | Gửi Security Issues hoặc Manual Actions review nếu cần | SEO owner | Có xác nhận nhận yêu cầu và theo dõi trạng thái. |
| 10. Theo dõi | Đo bảo mật, crawl/index, traffic và conversion | Security/SEO | Có báo cáo hậu sự cố và kế hoạch phòng ngừa. |

### Điều kiện kết thúc sự cố

Chỉ đóng incident khi:

- Người dùng không còn bị đưa đến nội dung nguy hiểm.
- Tất cả nội dung, file và URL trái phép đã được xử lý.
- Nguyên nhân gốc đã được khắc phục hoặc có biện pháp kiểm soát được phê duyệt.
- Tài khoản và secret bị ảnh hưởng đã được xử lý.
- Website đã qua kiểm tra bảo mật và SEO.
- Backup sạch và phương án phục hồi đã được xác nhận.
- Có người chịu trách nhiệm theo dõi sau sự cố.

Việc Google gỡ cảnh báo là một mốc xác minh quan trọng, nhưng không thay thế kiểm soát nội bộ về bảo mật.

## 20. Case study: website ecommerce bị chèn trang spam và redirect

### Bối cảnh giả định

Một website thương mại điện tử có khoảng 8.000 URL sản phẩm và bài viết. Đội SEO phát hiện một số kết quả `site:` chứa trang tiếng nước ngoài về dược phẩm và khoản vay. Một số người dùng báo rằng khi nhấp kết quả từ Google trên điện thoại, họ bị chuyển đến domain lạ. Trang chủ mở trực tiếp trên desktop vẫn bình thường.

Search Console hiển thị:

- Security Issues: hacked content và code injection, kèm một số URL mẫu.
- Page Indexing: số URL được phát hiện tăng nhanh trong một thư mục không thuộc cấu trúc website.
- Performance: xuất hiện query không liên quan trong vài ngày gần đây.
- Manual Actions: chưa có thông báo tại thời điểm kiểm tra.

Log cho thấy có thay đổi file ngoài lịch deploy. Một plugin cũ đã lâu không cập nhật; một tài khoản quản trị không nhận diện được được tạo trước khi sự cố xuất hiện. Chưa có đủ bằng chứng xác định plugin hay tài khoản nào là điểm xâm nhập ban đầu.

### Nhiệm vụ

1. Phân loại sự cố và giải thích vì sao không thể kết luận chỉ từ một URL mẫu.
2. Xác định những hành động cần làm trước khi xóa file hoặc nội dung spam.
3. Lập danh sách dữ liệu cần bảo toàn và các tài khoản cần rà soát.
4. Đề xuất cách kiểm tra redirect có điều kiện mà không mở payload độc hại trên máy làm việc thông thường.
5. Xác định những nguồn log cần đối chiếu để tìm nguyên nhân gốc.
6. So sánh phương án restore backup sạch với rebuild.
7. Xác định trạng thái HTTP phù hợp cho URL spam đã xóa và URL sản phẩm hợp lệ.
8. Lập checklist kiểm thử trước khi mở lại website.
9. Phân biệt quy trình Security Issues review với Manual Actions review nếu sau đó xuất hiện hành động thủ công.
10. Đề xuất KPI bảo mật và SEO trong giai đoạn theo dõi.

### Sản phẩm cần nộp

- Incident timeline và sơ đồ phạm vi ảnh hưởng.
- Danh sách bằng chứng cần bảo toàn.
- Phân tích nguyên nhân gốc với mức độ tin cậy.
- Kế hoạch clean restore/rebuild và gia cố.
- Bảng URL action: giữ, khôi phục, redirect, 404 hoặc 410.
- Checklist xác minh và mẫu yêu cầu review.
- Kế hoạch giám sát sau phục hồi.

### Gợi ý tự đối chiếu

Đây là sự cố có dấu hiệu xâm nhập và redirect có điều kiện, không phải chỉ là vấn đề nội dung mỏng. Cần cô lập và bảo toàn snapshot/log trước khi dọn dẹp, thu hồi tài khoản lạ và kiểm tra plugin, file, database, cấu hình server, DNS/CDN. URL mẫu của Google không phải toàn bộ phạm vi nên cần quét cả site. Không đủ dữ kiện để khẳng định plugin cũ là điểm xâm nhập; cần đối chiếu log và thời điểm thay đổi. URL spam không có nội dung thay thế nên trả `404` hoặc `410`; trang sản phẩm hợp lệ giữ nội dung và canonical đúng. Security Issues review chỉ gửi sau khi làm sạch toàn bộ và sửa nguyên nhân; nếu có Manual Action sau đó, xử lý theo báo cáo riêng.

## 21. Case study: website tự tạo nội dung spam nhưng không bị hack

### Bối cảnh giả định

Một website dịch vụ thuê agency để mở rộng organic traffic. Agency tạo hàng nghìn trang theo thành phố với nội dung gần giống nhau, thêm các trang so sánh tự động và một số đoạn văn ẩn. Website không có tài khoản lạ, file bị sửa hoặc malware. Search Console hiển thị Manual Action liên quan đến spam; Security Issues không có cảnh báo.

### Nhiệm vụ

1. Giải thích vì sao đây không phải sự cố malware.
2. Xác định những nhóm nội dung cần rà soát theo chính sách spam.
3. Lập cách phân loại trang giữ, hợp nhất, viết lại hoặc xóa.
4. Xác định cách xử lý URL sau khi xóa mà không redirect hàng loạt về trang chủ.
5. Nêu bằng chứng cần lưu về thay đổi của agency và quy trình xuất bản.
6. Chuẩn bị Manual Actions review nêu vấn đề, hành động khắc phục và kết quả.
7. Đề xuất kiểm soát để ngăn nội dung tương tự được xuất bản trở lại.

### Gợi ý tự đối chiếu

Không cần khôi phục server từ backup nếu không có dấu hiệu xâm nhập. Cần dừng quy trình tạo trang, kiểm tra doorway/hidden text/low-value content, đánh giá giá trị riêng của từng nhóm trang và xử lý toàn bộ phạm vi. Trang có nội dung thật có thể được giữ và cải thiện; trang không có giá trị có thể được xóa hoặc hợp nhất khi có đích tương đương. Sau khi sửa tất cả vi phạm trong Manual Actions, gửi yêu cầu review tại báo cáo đó. Không gửi Security Issues review nếu không có security issue.

## 22. Những sai lầm thường gặp

- **Chỉ xóa URL Google đưa ra:** danh sách mẫu không đầy đủ. Kiểm tra toàn bộ website, file và database.
- **Chỉ dọn nội dung mà không sửa lỗ hổng:** kẻ tấn công có thể tạo lại trang. Xác định và khắc phục entry point.
- **Nhầm spam với malware:** nội dung spam do agency tạo không phải lúc nào cũng là hack. Phân loại trước khi chọn quy trình.
- **Chỉ kiểm tra trang chủ:** hack có thể chỉ xuất hiện ở URL sâu, mobile hoặc referrer cụ thể. Kiểm tra theo phạm vi.
- **Mở URL malware trực tiếp trên máy làm việc:** có thể gây rủi ro cho thiết bị. Dùng URL Inspection hoặc môi trường kiểm tra an toàn.
- **Xóa file trước khi lưu bằng chứng:** mất log và dấu vết. Lưu snapshot và timeline trước khi dọn dẹp khi có thể.
- **Restore backup không xác minh:** backup có thể đã chứa backdoor. Kiểm tra nguồn sạch và điểm thời gian.
- **Chỉ đổi mật khẩu CMS:** tài khoản DNS, hosting, database, CDN, email hoặc API vẫn có thể bị chiếm. Rà soát toàn bộ quyền truy cập liên quan.
- **Không thu hồi session và token:** phiên cũ có thể tiếp tục truy cập. Thu hồi và thay secret từ thiết bị sạch.
- **Tin một công cụ quét malware:** không công cụ nào bảo đảm phát hiện mọi dạng xâm nhập. Kết hợp nhiều bằng chứng và kiểm tra chuyên môn.
- **Chặn URL spam bằng robots.txt:** Google có thể không crawl để thấy trạng thái đã sửa. Gỡ nội dung và trả status phù hợp.
- **Redirect mọi URL lạ về trang chủ:** đích không tương đương và làm sai tín hiệu. Dùng 404/410 nếu không có thay thế.
- **Xóa tất cả URL lạ mà không phân loại:** có thể làm mất trang hợp lệ hoặc nội dung người dùng. Kiểm tra nguồn gốc từng nhóm.
- **Gửi review quá sớm:** issue còn tồn tại làm kéo dài xử lý. Chỉ gửi khi toàn bộ phạm vi đã được sửa và kiểm thử.
- **Gửi nhầm Security Issues và Manual Actions:** hai báo cáo có mục đích khác nhau. Chọn đúng báo cáo theo loại issue.
- **Cho rằng không có Manual Action nghĩa là không có spam:** vấn đề có thể do thuật toán. Kiểm tra chính sách và chờ recrawl sau khi sửa.
- **Gửi lại yêu cầu review liên tục:** yêu cầu đang chờ không cần gửi lặp. Theo dõi quyết định qua Search Console và email.
- **Kỳ vọng traffic trở lại ngay:** crawl, index và đánh giá lại cần thời gian. Theo dõi từng nhóm URL và KPI.
- **Dùng Removals thay cho cleanup:** ẩn tạm thời không xóa nội dung hay lỗ hổng. Sửa nguồn và trạng thái URL.
- **Bỏ qua nội dung bên thứ ba:** quảng cáo, widget hoặc script có thể gây cảnh báo. Rà soát mọi tài nguyên nhúng.
- **Không kiểm soát UGC:** bot có thể tạo tài khoản và URL spam mới. Cần moderation, rate limit và giám sát.
- **Không diễn tập restore:** backup có thể không dùng được khi khẩn cấp. Kiểm tra phục hồi định kỳ.

## 23. Checklist khôi phục website

### Phân loại và điều phối

- [ ] Đã xác định đây là hacked content, malware, phishing, spam do quản trị hay UGC spam.
- [ ] Đã kiểm tra Security Issues và Manual Actions riêng.
- [ ] Đã xác định mức độ ảnh hưởng đến người dùng.
- [ ] Đã chỉ định incident lead và người phê duyệt thay đổi production.
- [ ] Đã lập timeline và incident record.

### Cô lập và bảo toàn bằng chứng

- [ ] Đã chọn biện pháp cô lập phù hợp.
- [ ] Đã lưu snapshot, file, database và log cần thiết.
- [ ] Đã ghi URL mẫu, response và thời điểm phát hiện.
- [ ] Đã bảo vệ bản backup tốt.
- [ ] Đã hạn chế truy cập vào bằng chứng và payload nghi ngờ.

### Điều tra phạm vi và nguyên nhân

- [ ] Đã kiểm tra toàn bộ URL liên quan, không chỉ URL mẫu.
- [ ] Đã rà soát file, database, CMS, plugin, theme và cấu hình.
- [ ] Đã kiểm tra tài khoản, session, token và quyền truy cập.
- [ ] Đã kiểm tra DNS, CDN, hosting và tích hợp bên thứ ba.
- [ ] Đã kiểm tra redirect theo referrer/device và nội dung chỉ hiện cho crawler.
- [ ] Đã xác định root cause hoặc ghi rõ phần chưa xác định.

### Làm sạch và gia cố

- [ ] Đã chọn backup sạch hoặc rebuild có căn cứ.
- [ ] Đã loại bỏ nội dung, file, tài khoản và cơ chế trái phép.
- [ ] Đã vá CMS, plugin, theme và runtime.
- [ ] Đã đổi secret và thu hồi quyền không hợp lệ.
- [ ] Đã sửa quyền file, upload và cấu hình server.
- [ ] Đã kiểm tra nội dung UGC và tài nguyên bên thứ ba.

### SEO và xác minh

- [ ] URL spam đã được xóa và trả 404/410 nếu không có trang thay thế.
- [ ] Redirect chỉ dùng khi có nội dung tương đương.
- [ ] Sitemap, robots, canonical và internal links đã được kiểm tra.
- [ ] Không chặn Google crawl các URL cần kiểm tra.
- [ ] Website đã được crawl và kiểm thử desktop/mobile.
- [ ] Security Issues đã được xử lý toàn bộ.
- [ ] Manual Actions đã được xử lý nếu có.
- [ ] Yêu cầu review được gửi đúng báo cáo và có mô tả bằng chứng.

### Theo dõi và phòng ngừa

- [ ] Có baseline clicks, impressions, pages và conversions.
- [ ] Có lịch theo dõi log và URL mới.
- [ ] Có cảnh báo Security Issues/Manual Actions.
- [ ] Có MFA, least privilege và quy trình thu hồi quyền.
- [ ] Có backup tách biệt và đã thử restore.
- [ ] Có kiểm soát UGC, upload và script bên thứ ba.
- [ ] Có báo cáo hậu sự cố và owner cho từng biện pháp phòng ngừa.

## 24. Tự kiểm tra kiến thức

1. Hacked content khác nội dung spam do chủ website tạo ra như thế nào?
2. Những dạng hacked content nào thường gặp?
3. Security Issues và Manual Actions khác nhau ở điểm nào?
4. Vì sao danh sách URL mẫu trong Security Issues không thể được coi là toàn bộ phạm vi?
5. Những dấu hiệu nào cho thấy website có thể bị redirect có điều kiện?
6. Vì sao cần bảo toàn snapshot và log trước khi dọn dẹp?
7. Những tài khoản và dịch vụ nào cần rà soát khi website bị xâm nhập?
8. Làm thế nào tìm nguyên nhân gốc thay vì chỉ xóa trang spam?
9. Khi nào nên restore backup và khi nào nên rebuild?
10. Vì sao cần kiểm tra cả file, database, DNS, CDN và thành phần bên thứ ba?
11. Trạng thái nào phù hợp cho URL spam đã bị xóa?
12. Vì sao không redirect mọi URL spam về trang chủ?
13. Vì sao không nên dùng robots.txt để che giấu URL đã bị hack?
14. Cần kiểm tra gì trước khi mở lại website?
15. Security Issues review cần mô tả những nội dung nào?
16. Khi nào cần gửi Manual Actions reconsideration request?
17. Nếu không có cảnh báo thủ công nhưng traffic giảm do spam thuật toán, cần làm gì?
18. Vì sao cảnh báo Safe Browsing có thể cập nhật chậm?
19. Những KPI nào đo security recovery và SEO recovery?
20. Các biện pháp nào giúp ngăn user-generated spam tái diễn?

Người học đạt yêu cầu khi có thể lập kế hoạch ứng phó có thứ tự, xác định phạm vi và nguyên nhân, khôi phục website sạch, xử lý URL và báo cáo Google đúng loại, đồng thời thiết lập kiểm soát để hạn chế tái nhiễm.

## 25. Nguyên tắc áp dụng vào chính sách và an toàn tìm kiếm

Hãy phân loại sự cố trước khi hành động. Hacked content, malware và phishing cần quy trình bảo mật; spam do chủ website hoặc agency tạo cần xử lý chính sách và nội dung; user-generated spam cần kiểm soát nền tảng và quy trình kiểm duyệt. Security Issues và Manual Actions là hai báo cáo riêng. Vấn đề được hệ thống tự động phát hiện có thể không xuất hiện trong Manual Actions.

Ưu tiên bảo vệ người dùng, cô lập sự cố, bảo toàn bằng chứng và thu hồi quyền truy cập bị ảnh hưởng. Tìm nguyên nhân gốc qua log, file, database, tài khoản, cấu hình, plugin, DNS, CDN và tích hợp. Khôi phục từ nguồn sạch hoặc rebuild khi cần; làm sạch toàn bộ phạm vi và vá lỗ hổng trước khi mở lại website.

Về SEO, phân loại URL hợp lệ, URL cần khôi phục và URL spam cần xóa. Dùng `404/410` cho URL không còn tồn tại, chỉ redirect khi có đích tương đương, cập nhật sitemap/canonical/internal links và không dùng robots.txt để che giấu nội dung bị hack. Kiểm tra website với người dùng và crawler, desktop/mobile, redirect, script, file tải xuống và Search Console.

Chỉ gửi Security Issues review khi toàn bộ vấn đề bảo mật đã được sửa và xác minh. Chỉ gửi Manual Actions review khi các vi phạm trong báo cáo đã được xử lý trên toàn bộ phạm vi. Nếu vấn đề là thuật toán, sửa nguyên nhân và theo dõi recrawl. Sau phục hồi, đo riêng trạng thái bảo mật và hiệu suất organic; không cam kết traffic sẽ trở lại ngay. Duy trì cập nhật phần mềm, MFA, quyền tối thiểu, backup sạch, log, giám sát URL mới và kiểm soát UGC để ngăn sự cố lặp lại.

## 26. Tài liệu tham khảo

- Google Search Central, [Spam policies for Google web search](https://developers.google.com/search/docs/essentials/spam-policies): định nghĩa hacked content, code/page/content injection, redirect, cloaking, user-generated spam và các vi phạm chính sách.
- Google Search Console Help, [Security issues report](https://support.google.com/webmasters/answer/9044101): nhóm vấn đề bảo mật, URL mẫu, làm sạch toàn bộ phạm vi, kiểm thử và yêu cầu review.
- Google Search Console Help, [Manual actions report](https://support.google.com/webmasters/answer/9044175): cách đọc phạm vi manual action, khắc phục toàn bộ vi phạm và gửi reconsideration request.
- Google Search Console Help, [Why is my site labeled as dangerous in Google Search?](https://support.google.com/webmasters/answer/6347750): nhận diện cảnh báo, kiểm tra Search Console/Safe Browsing, xử lý website bị hack và xác minh sau khôi phục.
- Google Search Console Help, [Reconsideration requests](https://support.google.com/webmasters/answer/35843): mục đích và quy trình yêu cầu xem xét sau khi khắc phục.
- Google Search Central, [Preventing malware infection](https://developers.google.com/search/docs/monitor-debug/security/prevent-malware): giám sát, cập nhật và bảo vệ website khỏi malware.
- Google Search Central, [Prevent user-generated spam on your site](https://developers.google.com/search/docs/monitor-debug/prevent-abuse): theo dõi abuse, Search Console alerts, log và biện pháp giảm UGC spam.
- Google Search Central, [Debugging drops in Google Search traffic](https://developers.google.com/search/docs/monitor-debug/debugging-search-traffic-drops): phân biệt security/spam issues với các nguyên nhân khác gây sụt giảm traffic.
- web.dev, [Help, I think I've been hacked](https://web.dev/articles/hacked): hướng dẫn tổng quan điều tra, làm sạch và phục hồi website bị hack.
