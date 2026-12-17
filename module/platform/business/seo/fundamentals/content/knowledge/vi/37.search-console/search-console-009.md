# Kiểm tra thông báo tác vụ thủ công và vấn đề bảo mật

Google Search Console có hai báo cáo quan trọng giúp chủ website nhận biết website đang gặp vấn đề về chính sách tìm kiếm hoặc an toàn người dùng: **Manual actions (Tác vụ thủ công)** và **Security issues (Vấn đề bảo mật)**. Hai báo cáo này không giống nhau. Manual action thường phản ánh vi phạm chính sách spam hoặc hành vi thao túng kết quả tìm kiếm được người đánh giá của Google xác định. Security issue phản ánh dấu hiệu website bị xâm nhập hoặc có hành vi có thể gây hại cho khách truy cập, chẳng hạn phishing, malware hoặc phần mềm không mong muốn.

Khi có thông báo, cần đọc đúng loại vấn đề, phạm vi URL, ví dụ trang bị ảnh hưởng và hướng dẫn xử lý. Không nên chỉ nhìn số lượng cảnh báo rồi vội xóa trang hoặc gửi yêu cầu xem xét. Một báo cáo có thể liệt kê URL mẫu chứ không phải toàn bộ phạm vi; khắc phục vài URL được nêu không có nghĩa website đã sạch.

Bài học này hướng dẫn cách truy cập, đọc và diễn giải hai báo cáo, điều tra nguyên nhân, khắc phục trên toàn phạm vi, gửi Request Review khi phù hợp và theo dõi kết quả.

## 1. Hai báo cáo giải quyết hai nhóm vấn đề khác nhau

### 1.1. Manual actions

Manual action là hành động do người đánh giá của Google áp dụng khi xác định một phần hoặc toàn bộ website không tuân thủ chính sách spam của Google Search. Các trường hợp thường liên quan đến nỗ lực thao túng chỉ mục hoặc thứ hạng.

Hệ quả có thể là một số trang hoặc toàn bộ website bị giảm khả năng xuất hiện trong kết quả tìm kiếm. Mức ảnh hưởng phụ thuộc phạm vi và loại manual action được ghi trong báo cáo.

Một số nhóm vấn đề thường gặp:

- Nội dung spam do người dùng tạo.
- Website bị bên thứ ba lạm dụng để đăng spam.
- Liên kết nhân tạo hoặc thao túng trỏ đến website hay xuất phát từ website.
- Nội dung mỏng, nội dung sao chép hoặc trang có rất ít giá trị bổ sung.
- Cloaking hoặc chuyển hướng gây hiểu lầm.
- Dữ liệu có cấu trúc sai lệch, gây hiểu nhầm hoặc không khớp nội dung.
- Các hành vi spam khác được nêu trong chính sách hiện hành.

Manual action khác với việc hệ thống xếp hạng tự động giảm mức hiển thị. Nếu website chỉ giảm traffic mà không có thông báo trong báo cáo Manual Actions, không nên tự kết luận rằng website đã bị manual action.

### 1.2. Security issues

Security Issues report xuất hiện khi Google phát hiện dấu hiệu website bị xâm nhập hoặc có hành vi có khả năng gây hại cho người dùng hay thiết bị của họ.

Các nhóm vấn đề chính gồm:

- **Hacked content:** nội dung được chèn vào website mà chủ sở hữu không cho phép, thường do lỗ hổng hoặc tài khoản bị chiếm.
- **Malware và unwanted software:** mã hoặc phần mềm có mục đích gây hại, hành vi lừa dối hoặc ảnh hưởng tiêu cực đến người dùng.
- **Social engineering:** nội dung lừa người truy cập tiết lộ thông tin bí mật, tải phần mềm hoặc thực hiện hành động nguy hiểm, ví dụ phishing.

Trang bị ảnh hưởng có thể xuất hiện nhãn cảnh báo trong kết quả tìm kiếm hoặc trình duyệt có thể hiển thị trang cảnh báo trung gian trước khi cho người dùng tiếp tục.

### 1.3. So sánh nhanh

| Tiêu chí | Manual actions | Security issues |
| --- | --- | --- |
| Mục đích | Thực thi chính sách spam và chất lượng tìm kiếm | Bảo vệ người dùng trước nội dung hoặc hành vi nguy hiểm |
| Cơ sở phát hiện | Người đánh giá của Google xác định vi phạm chính sách | Google phát hiện dấu hiệu xâm nhập hoặc hành vi có hại |
| Ví dụ | Link scheme, UGC spam, cloaking, structured data spam | Malware, phishing, hacked content, code injection |
| Tác động | Một phần hoặc toàn bộ trang có thể bị hạ thứ hạng hoặc loại khỏi kết quả | Trang có thể bị cảnh báo trong Search hoặc trình duyệt |
| Báo cáo | Manual actions | Security issues |
| Yêu cầu sau khắc phục | Request Review trong Manual actions report | Request Review trong Security issues report |

Một sự cố có thể xuất hiện ở cả hai báo cáo. Ví dụ, kẻ tấn công xâm nhập website rồi chèn hàng loạt trang quảng cáo hoặc liên kết spam. Khi đó cần xử lý cả vấn đề bảo mật lẫn nội dung vi phạm chính sách.

## 2. Chuẩn bị trước khi mở báo cáo

### 2.1. Chọn đúng Search Console property

Đăng nhập Search Console bằng tài khoản Google có quyền truy cập website. Chọn đúng property cần kiểm tra:

- Domain property bao quát các giao thức và subdomain thuộc domain đã xác minh.
- URL-prefix property chỉ bao quát tiền tố URL đã khai báo, gồm giao thức, hostname và đường dẫn tương ứng.

Nếu không thấy website trong danh sách property, kiểm tra tài khoản Google đang đăng nhập và quyền được cấp. Đừng kết luận website không có cảnh báo chỉ vì đang xem nhầm property hoặc một URL-prefix không bao phủ phần website gặp sự cố.

Với website có nhiều domain, subdomain, môi trường ngôn ngữ hoặc phiên bản cũ, cần ghi rõ property được kiểm tra. Nếu có nhiều property liên quan, kiểm tra các property có thể chứa phạm vi bị ảnh hưởng.

### 2.2. Xác định vai trò và người nhận thông báo

Nên có ít nhất một chủ sở hữu Search Console chịu trách nhiệm quản lý quyền và bảo đảm thông báo được tiếp nhận. Nhóm SEO, kỹ thuật và bảo mật cần biết ai đang theo dõi báo cáo, ai được quyền xử lý và cách liên hệ khi có cảnh báo khẩn cấp.

Khi nhân sự rời nhóm hoặc agency kết thúc hợp đồng, rà soát quyền truy cập để tránh mất người nhận thông báo hoặc giữ lại tài khoản không còn cần thiết.

### 2.3. Ghi nhận thời điểm kiểm tra

Khi kiểm tra định kỳ hoặc tiếp nhận sự cố, ghi:

- Property được kiểm tra.
- Ngày giờ và múi giờ.
- Người kiểm tra.
- Trạng thái tổng quan của từng báo cáo.
- Tên loại vấn đề và mô tả.
- Ngày phát hiện đầu tiên nếu báo cáo hiển thị.
- Các URL mẫu được cung cấp.
- Hành động tiếp theo và người phụ trách.

Việc ghi nhận giúp so sánh trạng thái trước/sau và tránh nhầm lẫn giữa thông báo cũ với sự cố mới.

## 3. Mở và đọc báo cáo Manual actions

### 3.1. Truy cập báo cáo

Trong Search Console:

1. Chọn property chính xác.
2. Mở nhóm báo cáo **Security & Manual Actions** hoặc nhóm có tên tương đương theo ngôn ngữ giao diện.
3. Chọn **Manual actions**.
4. Kiểm tra trạng thái tổng quan và số lượng tác vụ được liệt kê.

Tên mục trên giao diện có thể thay đổi theo ngôn ngữ hoặc cập nhật sản phẩm. Có thể mở báo cáo từ trang tổng quan Search Console hoặc tìm tài liệu trợ giúp chính thức nếu bố cục điều hướng thay đổi.

### 3.2. Khi không có manual action

Nếu website không có manual action, báo cáo thường hiển thị dấu kiểm màu xanh và thông báo phù hợp cho biết không phát hiện tác vụ thủ công.

Điều này chỉ có nghĩa báo cáo không liệt kê manual action tại thời điểm kiểm tra. Nó không chứng minh mọi trang đều tuân thủ chính sách, cũng không thay thế việc kiểm tra bảo mật, chất lượng nội dung hoặc biến động hiệu suất.

### 3.3. Khi có manual action

Mở rộng từng mục trong báo cáo và đọc:

- Tên loại manual action.
- Mô tả vấn đề.
- Phạm vi hoặc mẫu URL bị ảnh hưởng.
- Liên kết **Learn more** đến hướng dẫn khắc phục.
- Trạng thái và lịch sử nếu được hiển thị.

Không chỉ ghi lại tên lỗi. Mô tả thường chứa thông tin quyết định hướng điều tra. Ví dụ, “Unnatural links to your site” và “Unnatural links from your site” liên quan đến hai hướng liên kết khác nhau; quy trình khắc phục không giống nhau.

### 3.4. Hiểu phạm vi URL

Báo cáo có thể hiển thị:

- Một pattern URL, chẳng hạn https://example.com/forum/*
- Một thư mục hoặc nhóm trang.
- Toàn bộ website, với mô tả tương đương “Affects all pages”.

Pattern cho biết nhóm trang có liên quan. Không phải mọi URL khớp pattern đều nhất thiết đã bị tác động; ngược lại, không nên coi các URL ví dụ là danh sách đầy đủ mọi trang cần rà soát.

Hãy kết hợp mẫu URL trong báo cáo với cấu trúc website, template, CMS và nguồn tạo nội dung để tìm các trang cùng loại.

### 3.5. Những manual action thường gặp và hướng điều tra

| Loại vấn đề | Dấu hiệu cần kiểm tra | Hướng điều tra ban đầu |
| --- | --- | --- |
| User-generated spam | Bình luận, hồ sơ, diễn đàn hoặc bài đăng chứa quảng cáo và link lạc đề | Crawl khu vực UGC, xem lịch sử tài khoản và cơ chế kiểm duyệt |
| Site abused with third-party spam | Một phần đáng kể website bị dùng để đăng nội dung spam | Kiểm tra chức năng tương tác, upload, free hosting, internal search và quyền xuất bản |
| Unnatural links to your site | Backlink nhân tạo, mua bán hoặc trao đổi nhằm thao túng thứ hạng | Xuất dữ liệu liên kết, đối chiếu agency/hợp đồng và lịch sử chiến dịch |
| Unnatural links from your site | Website bán link hoặc liên kết ra ngoài không tự nhiên | Rà soát bài tài trợ, affiliate, widget, guest post và rel attributes |
| Thin content with little or no added value | Trang mỏng, doorway, nội dung sao chép hoặc affiliate ít giá trị | Đánh giá toàn bộ nhóm trang, giá trị độc lập và intent người dùng |
| Cloaking and/or sneaky redirects | Google và người dùng nhận nội dung hoặc đích chuyển hướng khác nhau | Dùng URL Inspection, kiểm tra server, JavaScript, plugin và cấu hình redirect |
| Structured data issue | Markup không khớp nội dung, đánh dấu nội dung ẩn hoặc sai loại | So sánh structured data với nội dung hiển thị và template |

Đây là các ví dụ để định hướng điều tra, không phải danh sách đầy đủ. Luôn ưu tiên loại lỗi và hướng dẫn cụ thể trong báo cáo hiện tại.

## 4. Mở và đọc báo cáo Security issues

### 4.1. Truy cập báo cáo

Trong cùng property:

1. Mở nhóm **Security & Manual Actions**.
2. Chọn **Security issues**.
3. Kiểm tra tổng số vấn đề và trạng thái.
4. Mở rộng từng loại vấn đề để đọc mô tả, ngày phát hiện và URL mẫu nếu có.

### 4.2. Khi không có security issue

Nếu không phát hiện vấn đề bảo mật, báo cáo thường hiển thị dấu kiểm màu xanh và thông báo phù hợp.

Không nên diễn giải điều này thành chứng nhận website an toàn tuyệt đối. Báo cáo phản ánh những gì Google phát hiện trong quá trình đánh giá. Website vẫn cần quét mã, cập nhật phần mềm, quản lý quyền truy cập, giám sát log và kiểm tra nhà cung cấp.

Nếu không thể tự tái hiện cảnh báo trong trình duyệt, không nên tự kết luận vấn đề đã được giải quyết. Cảnh báo Safe Browsing có thể phụ thuộc ngữ cảnh truy cập. Dùng Security Issues report để xác định Google còn ghi nhận vấn đề hay không.

### 4.3. Đọc chi tiết một security issue

Khi có cảnh báo, mở rộng phần mô tả để xem:

- Nhóm vấn đề: hacked content, malware/unwanted software hoặc social engineering.
- Loại hành vi hoặc dấu hiệu cụ thể.
- Ngày vấn đề được phát hiện lần đầu nếu có.
- URL mẫu bị ảnh hưởng.
- Liên kết **Learn more** tới hướng dẫn xử lý tương ứng.
- Trạng thái và tùy chọn Request Review khi có thể gửi yêu cầu.

### 4.4. URL mẫu không phải toàn bộ phạm vi

Security Issues report cung cấp một số URL mẫu để giúp điều tra. Danh sách này có thể không đầy đủ. Đôi khi báo cáo không có URL ví dụ; điều đó không chứng minh website không còn trang bị ảnh hưởng.

Hãy tìm các trang khác có cùng template, thư mục, nguồn dữ liệu hoặc lỗ hổng. Nếu có URL mẫu, dùng chúng để xác định pattern và mở rộng phạm vi kiểm tra.

### 4.5. Các nhóm security issue

| Nhóm | Ý nghĩa | Ví dụ dấu hiệu |
| --- | --- | --- |
| Hacked content | Nội dung được thêm trái phép do website có lỗ hổng hoặc tài khoản bị chiếm | Link quảng cáo lạ, trang mới không do đội ngũ tạo, nội dung bị thay đổi |
| Malware/unwanted software | Website lưu trữ hoặc phân phối phần mềm gây hại hoặc hành vi không mong muốn | Script lạ, tải file ngoài dự kiến, chuyển hướng đến nguồn nguy hiểm |
| Social engineering | Trang giả mạo hoặc đánh lừa người truy cập | Form giả đăng nhập, yêu cầu cung cấp thông tin nhạy cảm hoặc tải phần mềm |

Một sự cố có thể liên quan đến nhiều nhóm. Ví dụ, một trang bị xâm nhập có thể chèn form phishing và mã chuyển hướng.

## 5. Quy trình kiểm tra thông báo từ đầu đến cuối

### Bước 1: Xác minh property

Đảm bảo property đang xem bao phủ domain, subdomain, giao thức và khu vực có cảnh báo. Ghi lại property và người kiểm tra.

### Bước 2: Kiểm tra cả hai báo cáo

Đọc Manual actions và Security issues trong cùng phiên kiểm tra. Một sự cố xâm nhập có thể đồng thời tạo nội dung spam, vì vậy chỉ xem một báo cáo có thể bỏ sót phần còn lại.

### Bước 3: Đọc toàn bộ chi tiết

Mở từng loại vấn đề, ghi tên vấn đề, mô tả, ngày phát hiện và mẫu URL. Mở tài liệu Learn more của đúng loại lỗi.

### Bước 4: Xác định phạm vi ảnh hưởng

Nhóm URL theo:

- Pattern và thư mục.
- Template hoặc loại trang.
- Nguồn tạo nội dung.
- Tài khoản hoặc chức năng có thể xuất bản.
- Thời điểm tạo hoặc cập nhật.
- Thành phần kỹ thuật có liên quan.

### Bước 5: Thu thập bằng chứng an toàn

Lưu thông báo, URL mẫu, HTML/response khi có thể thu thập an toàn, log máy chủ, lịch sử tài khoản, thay đổi code và plugin. Không lưu mật khẩu hoặc token trong báo cáo chia sẻ rộng.

### Bước 6: Giao đúng nhóm xử lý

- Manual action về nội dung: SEO và biên tập.
- Manual action về liên kết: SEO, quản lý đối tác và biên tập.
- Structured data: SEO kỹ thuật và phát triển.
- Security issue: đội bảo mật/kỹ thuật có năng lực xử lý incident.
- Vấn đề có nghĩa vụ pháp lý hoặc ảnh hưởng dữ liệu cá nhân: bổ sung pháp chế/compliance.

### Bước 7: Khắc phục toàn bộ phạm vi

Không chỉ sửa URL ví dụ. Kiểm tra tất cả trang cùng pattern và mọi loại vấn đề đang được báo cáo. Nếu có nhiều manual action hoặc security issue, xử lý từng vấn đề.

### Bước 8: Kiểm tra lại

Xác minh nội dung, mã nguồn, redirect, quyền truy cập và URL. Dùng URL Inspection và các công cụ phù hợp. Với sự cố bảo mật, để đội bảo mật xác nhận hệ thống sạch trước khi gửi yêu cầu.

### Bước 9: Gửi Request Review nếu đủ điều kiện

Chỉ gửi yêu cầu từ báo cáo tương ứng sau khi đã khắc phục đầy đủ các vấn đề được liệt kê. Mô tả rõ lỗi, biện pháp đã thực hiện và bằng chứng kết quả.

### Bước 10: Theo dõi kết quả

Theo dõi trạng thái trong Search Console và email. Không gửi lại yêu cầu đang chờ quyết định. Tiếp tục giám sát website trong thời gian Google đánh giá và sau khi vấn đề được gỡ.

## 6. Điều tra manual action theo từng nhóm

### 6.1. Nội dung spam do người dùng tạo

Kiểm tra:

- Bình luận blog, diễn đàn, hồ sơ thành viên và guestbook.
- Tài khoản có tên thương mại bất thường hoặc đăng link không liên quan.
- Bài viết lặp, nội dung vô nghĩa hoặc có dấu hiệu tự động tạo.
- Internal search pages có truy vấn bị lợi dụng để quảng bá bên thứ ba.
- Lịch sử tạo tài khoản và tần suất đăng bài.

Có thể dùng tìm kiếm site: kết hợp từ khóa lạ hoặc không liên quan để tìm dấu hiệu spam trong chỉ mục. Ví dụ:

```text
site:example.com từ-khóa-không-liên-quan
```

Đây chỉ là cách phát hiện bổ sung. Kết quả tìm kiếm không đầy đủ và không thay thế crawl website, truy vấn cơ sở dữ liệu hoặc rà soát log.

Khắc phục bằng cách xóa nội dung vi phạm, xử lý tài khoản spam, giới hạn quyền xuất bản, kiểm duyệt nội dung mới, hạn chế liên kết ở tài khoản rủi ro và theo dõi URL mới bất thường.

### 6.2. Website bị bên thứ ba lạm dụng

Các chức năng như upload file, free hosting, diễn đàn, trang tìm kiếm nội bộ hoặc khu vực cộng đồng có thể bị lợi dụng để đăng nội dung không liên quan.

Kiểm tra:

- Người dùng có thể tạo URL mới ở đâu?
- Nội dung nào được xuất bản ngay mà không cần kiểm duyệt?
- Có giới hạn tốc độ đăng, xác minh tài khoản và kiểm tra URL không?
- Log có ghi nhận spike về URL hoặc truy cập không?
- Có đường dẫn thư mục dễ bị lạm dụng?

Khắc phục nội dung hiện có và điều chỉnh thiết kế chức năng. Có thể tập trung nội dung tương tác vào cấu trúc dễ quản lý, bổ sung moderation queue, giới hạn upload và cảnh báo bất thường.

### 6.3. Liên kết không tự nhiên

Phân biệt hai trường hợp:

- **Liên kết không tự nhiên trỏ đến website:** rà soát backlink, chiến dịch mua link, mạng lưới trao đổi và agency.
- **Liên kết không tự nhiên xuất phát từ website:** rà soát bài tài trợ, affiliate, guest post, widget và link đặt theo thỏa thuận.

Với liên kết thương mại, sử dụng thuộc tính phù hợp như sponsored hoặc nofollow theo bản chất liên kết. Với backlink nhân tạo trỏ đến website, ưu tiên liên hệ yêu cầu gỡ các link có thể xử lý và lưu bằng chứng. Chỉ cân nhắc công cụ Disavow trong trường hợp phù hợp với hướng dẫn của Google; không disavow hàng loạt backlink tự nhiên chỉ vì trông không quen thuộc.

### 6.4. Nội dung mỏng hoặc ít giá trị bổ sung

Rà soát toàn bộ nhóm trang có chung mẫu:

- Trang affiliate chỉ sao chép thông tin nhà bán lẻ.
- Trang doorway tạo để nhắm nhiều biến thể truy vấn nhưng không giúp người dùng.
- Trang scrape hoặc tổng hợp thiếu phân tích riêng.
- Trang gần trùng chỉ thay tên địa điểm/sản phẩm.
- Nội dung không giải quyết mục đích tìm kiếm.

Khắc phục bằng cách bổ sung giá trị thực, hợp nhất trang trùng lặp, gỡ trang không có mục đích hợp lệ hoặc điều chỉnh cách xuất bản. Không chỉ thêm vài đoạn văn chung chung để làm trang dài hơn.

### 6.5. Cloaking và chuyển hướng gây hiểu lầm

So sánh nội dung Google nhìn thấy với nội dung người dùng nhìn thấy. Kiểm tra:

- HTML được render và phản hồi máy chủ.
- JavaScript tạo chuyển hướng.
- Quy tắc trong server config, CDN hoặc plugin.
- Redirect theo referrer, user-agent, IP hoặc nguồn truy cập.
- Nội dung khác nhau giữa Googlebot và người dùng.

Dùng URL Inspection để xem trang theo góc nhìn của Google. Xóa logic gây khác biệt không hợp lệ và kiểm tra các URL cùng template.

### 6.6. Structured data issue

Đối chiếu markup với nội dung nhìn thấy:

- Có đánh dấu loại nội dung không tồn tại trên trang không?
- Giá, tình trạng hàng, review, rating hoặc địa chỉ có đúng không?
- Có markup nội dung ẩn hoặc gây hiểu nhầm không?
- Template có áp dụng schema sai cho cả nhóm trang không?

Sửa nguồn dữ liệu và template, không chỉ xóa lỗi ở một URL. Structured data phải mô tả đúng nội dung thực tế và tuân thủ hướng dẫn của loại kết quả tương ứng.

## 7. Điều tra security issue an toàn

### 7.1. Không mở trực tiếp trang nghi nhiễm bằng trình duyệt thông thường

Một số mã độc có thể khai thác lỗ hổng trình duyệt hoặc chỉ kích hoạt khi truy cập với referrer/user-agent nhất định. Tránh mở trực tiếp URL nghi nhiễm trên máy làm việc thông thường.

Ưu tiên:

- Dùng URL Inspection để xem Google nhận được nội dung gì.
- Nhờ đội bảo mật kiểm tra trong môi trường cô lập.
- Thu thập HTTP response và redirect bằng công cụ dòng lệnh trong môi trường an toàn.
- Dùng log server, CDN và WAF để xác định hành vi.

Nếu không có chuyên môn xử lý malware hoặc server, chuyển cho nhóm bảo mật hoặc đơn vị ứng cứu có năng lực. Việc điều tra không được làm tăng nguy cơ lây nhiễm hoặc phá hủy bằng chứng.

### 7.2. Hacked content và content injection

Dấu hiệu:

- Trang chứa link quảng cáo không do đội ngũ thêm.
- Nội dung dược phẩm, cờ bạc hoặc từ khóa không liên quan xuất hiện bất thường.
- Trang bị thay đổi tiêu đề, nội dung hoặc liên kết.
- Google thấy nội dung khác với người quản trị khi kiểm tra thông thường.

Điều tra nguồn chèn nội dung: CMS, database, tài khoản quản trị, plugin, theme, file ghi được, API hoặc tích hợp bên thứ ba.

### 7.3. URL injection

Kẻ tấn công có thể tạo URL mới trên website, thường chứa từ khóa spam hoặc liên kết lạ. Kiểm tra:

- Spike URL mới trong log và sitemap.
- Trang không có trong CMS nhưng trả nội dung.
- Quy tắc rewrite hoặc route bất thường.
- Database và file hệ thống.
- Tài khoản hoặc endpoint có quyền tạo trang.

Không chỉ xóa URL khỏi sitemap hoặc yêu cầu xóa URL trong Search Console. Cần loại bỏ nguồn tạo URL và xử lý nội dung đã bị chèn.

### 7.4. Code injection và redirect độc hại

Kiểm tra:

- JavaScript lạ trong HTML hoặc tag manager.
- Script được tải từ domain không nhận diện.
- Redirect trong cấu hình máy chủ, plugin hoặc CDN.
- Mã bị obfuscate trong file hoặc database.
- Hành vi chỉ xuất hiện với referrer từ công cụ tìm kiếm hoặc một nhóm user-agent.

Đội bảo mật cần xác định điểm xâm nhập, loại bỏ mã độc, vá lỗ hổng và xác minh không còn cơ chế tái chèn.

### 7.5. Malware, unwanted software và social engineering

Kiểm tra file tải xuống, script, form đăng nhập, trang thanh toán và lời mời cài đặt phần mềm. Xác định liệu người dùng có bị lừa cung cấp thông tin, tải ứng dụng hoặc cài tiện ích ngoài dự kiến không.

Nếu website có hành vi như vậy do code bên thứ ba hoặc plugin, cần tắt thành phần nguy hiểm, làm sạch website và rà soát hợp đồng/tích hợp.

## 8. Khắc phục và xác minh trước khi Request Review

### 8.1. Sửa toàn bộ vấn đề được báo cáo

Google yêu cầu khắc phục các vấn đề trên toàn bộ trang bị ảnh hưởng. Sửa một số URL mẫu không tạo ra việc gỡ từng phần manual action hoặc security issue.

Lập danh sách:

- Tất cả loại vấn đề đang được báo cáo.
- URL mẫu và pattern liên quan.
- URL khác có cùng template hoặc nguồn tạo.
- Thành phần, tài khoản hoặc chức năng đã tạo ra vấn đề.
- Biện pháp khắc phục và bằng chứng hoàn tất.

### 8.2. Đảm bảo Google truy cập được trang cần xem xét

Với manual action, Google cần truy cập các trang đã sửa để đánh giá. Kiểm tra trang không bị yêu cầu đăng nhập, đặt sau paywall, bị robots.txt chặn hoặc bị noindex ngoài ý muốn. Dùng URL Inspection để xác minh khả năng truy cập. Nếu website có nội dung trả phí hợp lệ, triển khai theo hướng dẫn paywall của Google để phân biệt nội dung trả phí với cloaking.

Không dùng robots.txt hoặc noindex để che nội dung vi phạm trong khi vẫn yêu cầu Google đánh giá việc khắc phục.

### 8.3. Kiểm tra lại bằng nhiều cách

- Crawl toàn bộ nhóm URL bị ảnh hưởng.
- So sánh HTML và nội dung render.
- Kiểm tra redirect và response headers.
- Kiểm tra file, database, plugin và quyền truy cập.
- Kiểm tra URL mới phát sinh sau khi làm sạch.
- Quét bảo mật lại.
- Dùng URL Inspection cho trang mẫu.
- Kiểm tra cả desktop và mobile khi nội dung hoặc chuyển hướng khác nhau.

### 8.4. Bằng chứng hoàn tất

Lưu:

- Số lượng URL đã rà soát và xử lý.
- Ví dụ URL trước/sau.
- Tên template hoặc chức năng đã sửa.
- Nội dung bị gỡ và nội dung đã cải thiện.
- Liên kết được gỡ hoặc đánh dấu lại.
- Plugin, tài khoản hoặc lỗ hổng đã xử lý.
- Kết quả kiểm tra sau khắc phục.
- Thay đổi phòng ngừa tái diễn.

Không đưa mật khẩu, API key hoặc dữ liệu nhạy cảm vào nội dung yêu cầu xem xét.

## 9. Gửi Request Review trong đúng báo cáo

### 9.1. Request Review cho Manual actions

Chỉ gửi khi mọi vấn đề trong Manual actions report đã được xử lý trên toàn phạm vi. Trong báo cáo:

1. Mở manual action đã khắc phục.
2. Chọn **Request Review**.
3. Mô tả chính xác vấn đề chất lượng hoặc chính sách.
4. Nêu các bước đã thực hiện để sửa.
5. Ghi kết quả và bằng chứng xác minh.
6. Gửi yêu cầu và lưu thời điểm gửi.

Một yêu cầu tốt trả lời ba câu hỏi: website đã vi phạm điều gì, đã sửa những gì và bằng chứng nào cho thấy việc sửa đã hoàn tất.

### 9.2. Request Review cho Security issues

Sau khi đội bảo mật xác nhận tất cả vấn đề đã được khắc phục:

1. Mở Security issues report.
2. Mở rộng loại vấn đề tương ứng.
3. Xác minh toàn bộ vấn đề đã được xử lý.
4. Chọn **Request Review**.
5. Mô tả nguyên nhân, cách làm sạch và kết quả kiểm tra.
6. Gửi yêu cầu và theo dõi trạng thái.

Không gửi review khi vẫn còn malware, redirect độc hại, nội dung bị chèn hoặc lỗ hổng cho phép tái xâm nhập.

### 9.3. Mẫu nội dung yêu cầu

```text
Loại thông báo:
[Tên manual action hoặc security issue trong Search Console]

Phạm vi ảnh hưởng:
[Nhóm URL, template, thư mục hoặc thành phần liên quan]

Nguyên nhân đã xác định:
[Mô tả ngắn nguyên nhân gốc]

Các bước khắc phục:
- [Hành động và phạm vi]
- [Hành động và phạm vi]
- [Hành động và phạm vi]

Kết quả xác minh:
- [Cách kiểm tra]
- [Kết quả]
- [Ví dụ hoặc bằng chứng]

Phòng ngừa tái diễn:
[Thay đổi quy trình, quyền truy cập, kiểm duyệt hoặc giám sát]
```

Đây là khung để chuẩn bị thông tin. Nội dung gửi thực tế cần dựa trên bằng chứng của website và loại thông báo đang xử lý.

### 9.4. Thời gian xem xét và trạng thái

Google cho biết quá trình xem xét có thể mất vài ngày hoặc vài tuần; một số yêu cầu liên quan đến liên kết có thể lâu hơn. Người gửi sẽ nhận thông báo khi yêu cầu được tiếp nhận và khi có kết quả.

Không gửi lặp lại yêu cầu khi yêu cầu trước vẫn đang chờ quyết định. Nếu bị từ chối, đọc lý do, xác định phần còn thiếu và tiếp tục khắc phục trước khi gửi lại.

### 9.5. Nếu không có nút Request Review

Kiểm tra:

- Có đúng property và đúng báo cáo không?
- Báo cáo có vấn đề đang mở hay không?
- Tài khoản có quyền phù hợp không?
- Trạng thái hiện tại đã thay đổi hoặc yêu cầu trước đang chờ xử lý không?

Không gửi một yêu cầu chung qua kênh khác chỉ vì chưa tìm thấy nút. Đọc hướng dẫn trong báo cáo và tài liệu trợ giúp của đúng loại vấn đề.

## 10. Khi traffic giảm nhưng không có thông báo

Không phải mọi đợt giảm thứ hạng hoặc traffic đều do manual action hay security issue. Nếu hai báo cáo không có vấn đề:

- Kiểm tra Performance report theo query, page, quốc gia và thiết bị.
- So sánh với cùng kỳ và xem yếu tố mùa vụ.
- Kiểm tra thay đổi website, migration, canonical, robots, redirect và sitemap.
- Kiểm tra nhu cầu tìm kiếm, đối thủ và thay đổi SERP.
- Xác minh tracking, consent và dữ liệu analytics.
- Đánh giá intent và chất lượng nội dung.

Không có nút Request Review cho biến động thuật toán thông thường. Cần điều tra nguyên nhân hiệu suất và sửa website theo bằng chứng.

## 11. Theo dõi sau khi gửi yêu cầu

### 11.1. Trạng thái yêu cầu

Theo dõi:

- Ngày gửi.
- Loại báo cáo.
- Nội dung yêu cầu.
- Email xác nhận.
- Trạng thái đang xử lý hoặc kết quả.
- Yêu cầu bổ sung nếu có.
- Người chịu trách nhiệm tiếp tục.

Không gửi lại khi chưa có quyết định cuối cùng cho yêu cầu đang mở.

### 11.2. Khi manual action được gỡ

Ghi nhận trạng thái trong báo cáo, nhưng tiếp tục:

- Crawl lại nhóm trang đã sửa.
- Theo dõi indexation và hiệu suất tìm kiếm.
- Kiểm tra quy trình tạo nội dung và liên kết.
- Theo dõi URL mới hoặc pattern spam tương tự.
- Duy trì biện pháp phòng ngừa.

Việc gỡ manual action không bảo đảm thứ hạng hoặc traffic quay lại ngay mức cũ. Hệ thống tìm kiếm cần xử lý lại trang và hiệu suất còn phụ thuộc nhiều yếu tố.

### 11.3. Khi security issue được gỡ

Tiếp tục:

- Quét mã và file hệ thống theo lịch của đội bảo mật.
- Theo dõi đăng nhập, quyền và thay đổi bất thường.
- Kiểm tra URL mới, redirect và script bên thứ ba.
- Cập nhật CMS, plugin, theme và thư viện.
- Thử khôi phục backup.
- Duy trì cảnh báo và quy trình ứng cứu.

Không xem dấu kiểm trong Search Console là thay thế cho chương trình bảo mật liên tục.

## 12. Ví dụ thực hành

### Tình huống A: Manual action do UGC spam

Một diễn đàn nhận thông báo User-generated spam. Báo cáo nêu ví dụ URL trong thư mục /forum/, nhưng danh sách URL không đầy đủ.

Quy trình:

1. Mở Manual actions và ghi lại loại lỗi cùng URL mẫu.
2. Crawl toàn bộ khu vực diễn đàn, hồ sơ thành viên và bình luận.
3. Đối chiếu lịch sử tài khoản, link và nội dung đăng.
4. Xóa nội dung spam và xử lý tài khoản vi phạm.
5. Thêm xác minh tài khoản, giới hạn đăng, hàng chờ kiểm duyệt và quy tắc link.
6. Crawl lại toàn bộ pattern để xác minh.
7. Gửi Request Review với phạm vi, hành động và kết quả.
8. Theo dõi quyết định và tiếp tục kiểm tra nội dung mới.

### Tình huống B: Security issue do content injection

Website thương mại phát hiện trang mới chứa link quảng cáo không liên quan. Security Issues report cho thấy hacked content và cung cấp một số URL mẫu.

Quy trình:

1. Không mở trực tiếp URL nghi nhiễm trên máy làm việc thông thường.
2. Giao đội bảo mật lưu log và kiểm tra CMS, tài khoản, plugin, file và database.
3. Xác định điểm xâm nhập và toàn bộ URL bị chèn.
4. Làm sạch nội dung, vá lỗ hổng và thu hồi quyền truy cập bị lộ.
5. Quét lại toàn bộ website và kiểm tra URL mới phát sinh.
6. Dùng URL Inspection hoặc môi trường kiểm tra an toàn để xác minh.
7. Khi đội bảo mật xác nhận sạch, gửi Request Review trong Security issues.
8. Duy trì giám sát và kiểm tra lại các thành phần liên quan.

### Tình huống C: Traffic giảm nhưng hai báo cáo không có vấn đề

Website giảm clicks trong vài tuần nhưng Manual actions và Security issues đều hiển thị không có vấn đề.

Quy trình:

1. Xác nhận đang xem đúng property.
2. Kiểm tra Performance theo query, page, quốc gia và thiết bị.
3. So sánh impressions, clicks, CTR và vị trí.
4. Kiểm tra thay đổi nội dung, migration, indexation và SERP.
5. Kiểm tra nhu cầu tìm kiếm, mùa vụ và đối thủ.
6. Lập giả thuyết và thử nghiệm khắc phục.

Không gửi Request Review chỉ vì traffic giảm.

## 13. Những sai lầm thường gặp

- **Kiểm tra nhầm property:** bỏ sót subdomain hoặc phiên bản giao thức có cảnh báo.
- **Chỉ đọc số lượng vấn đề:** không mở chi tiết loại lỗi và phạm vi.
- **Coi URL mẫu là danh sách đầy đủ:** bỏ sót các trang cùng template hoặc cùng nguồn tạo.
- **Nhầm manual action với biến động thuật toán:** gửi yêu cầu xem xét sai trường hợp.
- **Nhầm security issue với spam thông thường:** không xử lý lỗ hổng hoặc nguy cơ với người dùng.
- **Chỉ sửa một số URL:** để lại các trang khác vẫn vi phạm.
- **Mở trực tiếp trang nghi nhiễm:** có thể gây rủi ro cho máy kiểm tra.
- **Chỉ xóa URL spam khỏi sitemap:** bỏ lại nguồn tạo nội dung hoặc mã độc.
- **Gửi Request Review quá sớm:** chưa khắc phục toàn bộ phạm vi.
- **Gửi lặp khi đang chờ:** không tuân thủ quy trình xem xét và làm tăng nhiễu.
- **Không lưu bằng chứng:** khó mô tả kết quả khắc phục và truy nguyên sự cố.
- **Ngừng theo dõi sau khi cảnh báo biến mất:** không phát hiện tái diễn.

## 14. Checklist kiểm tra hai báo cáo

### Trước khi kiểm tra

- [ ] Đăng nhập đúng tài khoản Google.
- [ ] Chọn đúng Search Console property.
- [ ] Xác định property bao phủ domain/subdomain cần kiểm tra.
- [ ] Ghi ngày giờ, người kiểm tra và phạm vi.

### Manual actions

- [ ] Mở Manual actions report.
- [ ] Ghi trạng thái tổng quan.
- [ ] Mở từng vấn đề và đọc mô tả.
- [ ] Ghi loại manual action và URL pattern.
- [ ] Kiểm tra phạm vi rộng hơn URL mẫu.
- [ ] Đọc hướng dẫn Learn more tương ứng.

### Security issues

- [ ] Mở Security issues report.
- [ ] Ghi trạng thái tổng quan.
- [ ] Xác định hacked content, malware/unwanted software hoặc social engineering.
- [ ] Ghi ngày phát hiện và URL mẫu nếu có.
- [ ] Nhớ rằng URL mẫu có thể không đầy đủ hoặc không được cung cấp.
- [ ] Chuyển việc điều tra mã độc cho người có năng lực phù hợp.

### Sau khi khắc phục

- [ ] Đã sửa toàn bộ vấn đề và trang liên quan.
- [ ] Đã kiểm tra template, nguồn tạo nội dung và quyền truy cập.
- [ ] Google có thể truy cập các trang cần xem xét.
- [ ] Đã kiểm tra lại bằng URL Inspection và công cụ phù hợp.
- [ ] Đã lưu bằng chứng.
- [ ] Chỉ gửi Request Review trong báo cáo tương ứng.
- [ ] Không gửi lại khi yêu cầu đang chờ quyết định.
- [ ] Có lịch theo dõi sau khi gửi và sau khi được gỡ cảnh báo.

## 15. Nguồn tham khảo chính thức

- [Google Search Console Help: Manual actions report](https://support.google.com/webmasters/answer/9044175): cách đọc manual action, xác định phạm vi trang, khắc phục và Request Review.
- [Google Search Console Help: Security issues report](https://support.google.com/webmasters/answer/9044101): nhóm security issue, URL mẫu, hướng dẫn làm sạch và Request Review.
- [Google Search Console Help: Reports at a glance](https://support.google.com/webmasters/answer/9133276): mục đích và cách sử dụng các báo cáo trong Search Console.
- [Google Search Central: Spam policies for Google web search](https://developers.google.com/search/docs/essentials/spam-policies): chính sách spam và các hành vi có thể dẫn đến manual action.
- [Google Search Central: Preventing malware infection](https://developers.google.com/search/docs/monitor-debug/security/prevent-malware): phòng ngừa và giám sát mã độc.
- [Google Search Central: Prevent user-generated spam on your site](https://developers.google.com/search/docs/monitor-debug/prevent-abuse): phát hiện và ngăn spam do người dùng tạo.

## Kết luận

Khi kiểm tra thông báo trong Search Console, trước hết hãy chọn đúng property và đọc cả Manual actions lẫn Security issues. Manual action phản ánh vi phạm chính sách spam được người đánh giá xác định; Security issue phản ánh dấu hiệu xâm nhập hoặc hành vi có thể gây hại cho người dùng. Mở rộng từng vấn đề, đọc mô tả và phạm vi, coi URL mẫu là điểm bắt đầu để điều tra toàn website. Sau khi khắc phục đầy đủ và xác minh an toàn, gửi Request Review trong đúng báo cáo và theo dõi quyết định. Nếu không có thông báo nhưng traffic giảm, hãy điều tra hiệu suất thay vì gửi yêu cầu xem xét không phù hợp.
