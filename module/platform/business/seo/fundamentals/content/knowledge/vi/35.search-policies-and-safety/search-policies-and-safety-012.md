# Thiết lập quy trình phòng ngừa tái diễn và theo dõi sau khắc phục

Một sự cố SEO chưa kết thúc khi trang đã được sửa hoặc thứ hạng bắt đầu hồi phục. Nếu nguyên nhân gốc vẫn còn, nội dung vi phạm có thể xuất hiện lại, liên kết thao túng tiếp tục được tạo, tài khoản bị xâm nhập vẫn còn quyền truy cập hoặc một mẫu kỹ thuật lỗi tiếp tục phát sinh URL mới. Website cần một quy trình quản lý sự cố có thể lặp lại: phát hiện, phân loại, khoanh vùng, khắc phục, xác minh, gửi yêu cầu xem xét khi phù hợp, rồi theo dõi để ngăn sự cố tái diễn.

Trong SEO, sự cố có thể liên quan đến chính sách spam, hành vi gây hại cho người dùng, xâm nhập bảo mật, dữ liệu có cấu trúc sai hoặc biến động tìm kiếm do thay đổi thuật toán. Những trường hợp này không có cùng cách xử lý. Phân loại đúng ngay từ đầu giúp đội ngũ chọn đúng báo cáo, tránh gửi yêu cầu xem xét sai nơi và tập trung nguồn lực vào nguyên nhân thực tế.

Bài học thuộc chương **Chính sách và an toàn** của SEO Fundamentals. Mục tiêu là xây dựng quy trình phòng ngừa tái diễn và theo dõi sau khắc phục cho website, từ quản trị nội dung và liên kết đến an toàn kỹ thuật và hiệu suất tìm kiếm.

## 1. Mục tiêu của quy trình sau khắc phục

Một quy trình tốt cần đạt năm mục tiêu:

1. **Khôi phục tuân thủ:** tất cả trang và thành phần liên quan đáp ứng chính sách tìm kiếm, hướng dẫn dữ liệu có cấu trúc và kỳ vọng an toàn cho người dùng.
2. **Loại bỏ nguyên nhân gốc:** xử lý quy trình, quyền truy cập, mẫu nội dung, mã nguồn hoặc nhà cung cấp đã tạo điều kiện cho sự cố.
3. **Xác minh trên diện rộng:** kiểm tra toàn bộ phạm vi bị ảnh hưởng, không chỉ một vài URL mẫu.
4. **Theo dõi phục hồi:** đo trạng thái kỹ thuật, khả năng được lập chỉ mục, hiển thị tìm kiếm và trải nghiệm người dùng.
5. **Ngăn tái diễn:** bổ sung kiểm soát, người chịu trách nhiệm, cảnh báo và lịch rà soát.

Không nên coi việc hết cảnh báo trong một báo cáo hoặc tăng lại traffic là bằng chứng duy nhất cho thấy sự cố đã được giải quyết. Có thể một cảnh báo đã được gỡ nhưng lỗ hổng vẫn còn; hoặc traffic vẫn thấp dù vi phạm đã được xử lý vì website cần thời gian được crawl lại và đánh giá lại.

## 2. Phân biệt các loại sự cố

### 2.1. Manual action (tác vụ thủ công)

Manual action xảy ra khi người đánh giá của Google xác định một phần hoặc toàn bộ website không tuân thủ chính sách spam của Google Search. Thông tin được hiển thị trong báo cáo Manual Actions của Search Console và thường có thông báo trong tài khoản.

Ví dụ nhóm vấn đề có thể dẫn đến manual action:

- Nội dung spam do người dùng tạo.
- Liên kết nhân tạo hoặc thao túng.
- Nội dung mỏng, nội dung sao chép hoặc các trang không đem lại giá trị.
- Cloaking hoặc chuyển hướng gây hiểu lầm.
- Spam dữ liệu có cấu trúc.
- Các hình thức lạm dụng khác được nêu trong chính sách spam hiện hành.

Manual action có thể ảnh hưởng một mẫu URL, một thư mục hoặc toàn bộ website. Cần đọc phạm vi và mô tả cụ thể trong báo cáo trước khi lập kế hoạch sửa.

### 2.2. Security issue (vấn đề bảo mật)

Security Issues report trong Search Console cho biết Google phát hiện dấu hiệu website bị xâm nhập hoặc có hành vi có thể gây hại cho người dùng hay thiết bị của họ, chẳng hạn phishing, malware hoặc phần mềm không mong muốn.

Đây là vấn đề bảo vệ người dùng và hệ thống. Website cần xử lý như một sự cố bảo mật: khoanh vùng, loại bỏ nội dung/mã độc, vá điểm yếu, thu hồi thông tin xác thực bị lộ và xác minh toàn bộ môi trường liên quan.

### 2.3. Biến động thuật toán hoặc hiệu suất tìm kiếm

Traffic, impressions hoặc thứ hạng giảm không tự động có nghĩa website bị phạt. Nguyên nhân có thể là:

- Thay đổi hệ thống xếp hạng hoặc cách hiển thị kết quả.
- Nhu cầu tìm kiếm và mùa vụ thay đổi.
- Đối thủ cải thiện nội dung hoặc sản phẩm.
- Website thay đổi URL, template, internal links hoặc khả năng crawl.
- Trang mất tính phù hợp với intent.
- Lỗi analytics hoặc consent làm sai dữ liệu đo lường.

Nếu không có manual action hoặc security notification, không nên gửi reconsideration request chỉ vì traffic giảm. Hãy phân tích dữ liệu, thời điểm, nhóm trang và thay đổi đã triển khai.

### 2.4. Vấn đề dữ liệu có cấu trúc và tính năng tìm kiếm

Một cảnh báo về rich results hoặc dữ liệu có cấu trúc có thể chỉ ảnh hưởng đến khả năng đủ điều kiện hiển thị một tính năng. Nó không nhất thiết là manual action. Cần đọc đúng loại thông báo, sửa markup và đối chiếu với nội dung nhìn thấy trên trang.

### 2.5. Bảng phân biệt và nơi kiểm tra

| Dấu hiệu | Loại vấn đề cần kiểm tra | Nơi bắt đầu |
| --- | --- | --- |
| Có thông báo vi phạm chính sách spam | Manual action | Search Console → Manual Actions |
| Có cảnh báo phishing, malware hoặc nội dung gây hại | Security issue | Search Console → Security Issues và kiểm tra bảo mật hệ thống |
| Traffic giảm nhưng không có thông báo vi phạm | Biến động hiệu suất | Search Console Performance, Analytics, lịch triển khai và dữ liệu thị trường |
| Rich result không còn đủ điều kiện | Vấn đề structured data | Rich Results Test, báo cáo liên quan và nội dung trang |
| URL bị mất index sau migration | Vấn đề kỹ thuật/indexing | URL Inspection, Page indexing, sitemap, canonical và redirect |

Một website có thể gặp nhiều loại sự cố cùng lúc. Ví dụ, website bị xâm nhập có thể vừa xuất hiện security issue vừa tạo ra nội dung spam dẫn đến manual action. Không dừng điều tra sau khi phát hiện một báo cáo đầu tiên.

## 3. Thiết lập quy trình tiếp nhận và phân loại sự cố

### 3.1. Nguồn phát hiện

Tập hợp tín hiệu từ nhiều nguồn:

- Manual Actions report.
- Security Issues report.
- Email và thông báo trong Search Console.
- Báo cáo hiệu suất tìm kiếm.
- Page indexing và URL Inspection.
- Log máy chủ, CDN, WAF, hệ thống giám sát và nhà cung cấp bảo mật.
- Lịch sử đăng nhập, thay đổi quyền, plugin và triển khai.
- Báo cáo từ khách hàng, nhân viên hỗ trợ và người dùng cộng đồng.
- Cảnh báo từ hệ thống quảng cáo, affiliate, review hoặc UGC.

Không phụ thuộc vào một người đăng nhập Search Console để xem cảnh báo. Cần có chủ sở hữu tài khoản, nhóm nhận thông báo và quy trình bàn giao khi nhân sự thay đổi.

### 3.2. Tạo hồ sơ sự cố

Mỗi sự cố cần có một mã định danh và hồ sơ thống nhất:

| Trường | Nội dung cần ghi |
| --- | --- |
| Incident ID | Mã sự cố duy nhất. |
| Thời điểm phát hiện | Ngày giờ và múi giờ. |
| Người phát hiện | Hệ thống, nhân viên hoặc khách hàng. |
| Loại sự cố | Manual action, security issue, technical SEO, policy risk hoặc performance decline. |
| Phạm vi | Domain, subdomain, thư mục, template, URL hoặc nhóm tài khoản. |
| Mức độ | Mức ảnh hưởng đến an toàn, dữ liệu, tìm kiếm và hoạt động kinh doanh. |
| Bằng chứng | Thông báo, URL, log, ảnh chụp, bản xuất và phiên bản triển khai. |
| Chủ sở hữu xử lý | Người điều phối và nhóm chuyên môn. |
| Nguyên nhân gốc | Kết luận sau điều tra, có mức độ chắc chắn. |
| Hành động | Biện pháp tạm thời, khắc phục lâu dài và người phụ trách. |
| Xác minh | Tiêu chí, kết quả và thời điểm kiểm tra. |
| Theo dõi | Chỉ số, cảnh báo và ngày đóng sự cố. |

Không ghi mật khẩu, token truy cập hoặc dữ liệu nhạy cảm vào hồ sơ sự cố thông thường. Lưu bằng chứng bảo mật ở nơi có phân quyền và thời hạn lưu trữ phù hợp.

### 3.3. Phân cấp mức độ nghiêm trọng

Có thể thiết lập mức ưu tiên nội bộ như sau:

| Mức | Ví dụ | Phản ứng |
| --- | --- | --- |
| P1 — Khẩn cấp | Malware, phishing, chuyển hướng độc hại, tài khoản quản trị bị chiếm | Kích hoạt quy trình incident response và đội bảo mật ngay; ưu tiên bảo vệ người dùng và cô lập phạm vi bị ảnh hưởng. |
| P2 — Cao | Manual action trên toàn site, lượng lớn trang spam hoặc liên kết thương mại vi phạm | Chỉ định người điều phối, dừng nguồn phát sinh và lập kế hoạch khắc phục trên toàn phạm vi. |
| P3 — Trung bình | Một nhóm template hoặc UGC bị spam, structured data sai trên một phân đoạn | Khoanh vùng, sửa template/quy trình và kiểm tra các URL cùng mẫu. |
| P4 — Thấp | Lỗi đơn lẻ chưa ảnh hưởng đáng kể và có kiểm soát tạm thời | Ghi backlog, giao người xử lý và theo dõi đến khi đóng. |

Đây là thang phân loại nội bộ, không phải mức đánh giá của Google. Sự cố có nguy cơ gây hại cho người dùng phải được ưu tiên theo rủi ro an toàn, kể cả khi traffic chưa giảm.

### 3.4. Xác định người chịu trách nhiệm

Mỗi sự cố nên có:

- **Incident owner:** điều phối, quyết định mức ưu tiên và cập nhật trạng thái.
- **SEO lead:** phân tích ảnh hưởng tìm kiếm, URL, nội dung, liên kết và Search Console.
- **Security/engineering:** xử lý mã nguồn, hạ tầng, tài khoản và lỗ hổng.
- **Content/editorial:** rà soát nội dung, tác giả, nguồn và chất lượng.
- **Legal/compliance:** tham gia khi có quảng cáo, dữ liệu cá nhân, quy định hoặc nghĩa vụ thông báo.
- **Communications/support:** chuẩn bị thông tin cho khách hàng khi cần.

Một người có thể đảm nhiệm nhiều vai trò ở đội ngũ nhỏ, nhưng quyền quyết định và người thực hiện cần rõ ràng.

## 4. Bảo toàn bằng chứng trước và trong khi khắc phục

### 4.1. Vì sao cần bằng chứng?

Bằng chứng giúp xác định phạm vi, truy nguyên nguồn phát sinh, chứng minh công việc đã hoàn tất và tránh lặp lại điều tra. Nếu chỉ xóa nội dung vi phạm mà không lưu lại dấu vết, đội ngũ có thể bỏ sót nguyên nhân hoặc không giải thích được hành động đã thực hiện.

### 4.2. Những bằng chứng nên lưu

- Bản chụp hoặc bản xuất thông báo trong Search Console.
- Danh sách URL bị ảnh hưởng và mẫu URL liên quan.
- HTTP status, redirect chain và nội dung trả về.
- HTML đã render và markup dữ liệu có cấu trúc.
- Log máy chủ, CDN, WAF và hệ thống xác thực.
- Lịch sử đăng nhập, thay đổi quyền, plugin và deployment.
- Danh sách tài khoản, API key và tích hợp bên thứ ba có liên quan.
- Bản sao cấu hình, backup và phiên bản sạch gần nhất.
- Nội dung, liên kết hoặc template trước và sau khắc phục.
- Biên bản phê duyệt, người thực hiện và thời điểm thay đổi.

### 4.3. Bảo đảm tính toàn vẹn

Lưu bản gốc ở chế độ chỉ đọc khi có thể, ghi thời điểm thu thập, người thu thập và nguồn. Không chỉnh sửa bản gốc để làm đẹp báo cáo. Nếu cần che dữ liệu cá nhân hoặc bí mật, tạo bản sao đã biên tập và giữ quyền truy cập vào bản gốc theo chính sách.

### 4.4. Không phá hủy bằng chứng khi xử lý bảo mật

Với sự cố xâm nhập, cần phối hợp với đội bảo mật để lưu log và trạng thái hệ thống trước khi tái triển khai hoặc khôi phục backup. Nếu đang có nguy cơ gây hại, việc cô lập và bảo vệ người dùng được ưu tiên; ghi nhận các hành động khẩn cấp và lý do thực hiện.

## 5. Phân tích nguyên nhân gốc

### 5.1. Không dừng ở triệu chứng

Ví dụ:

- Triệu chứng: hàng nghìn URL spam xuất hiện trong chỉ mục.
- Nguyên nhân trực tiếp: form hồ sơ thành viên cho phép đăng URL tự do.
- Nguyên nhân gốc: không có giới hạn quyền, kiểm duyệt và phát hiện hành vi bất thường; tài khoản mới có thể xuất bản ngay.

Nếu chỉ xóa URL spam, các tài khoản khác có thể tiếp tục tạo URL mới. Cần sửa cơ chế tạo nội dung và quyền xuất bản.

### 5.2. Nhóm nguyên nhân thường gặp

| Nhóm | Câu hỏi điều tra | Ví dụ nguyên nhân |
| --- | --- | --- |
| Con người và quy trình | Ai phê duyệt, ai kiểm tra, hướng dẫn có rõ không? | Biên tập viên không biết quy tắc liên kết tài trợ. |
| Nội dung | Nội dung được tạo để phục vụ người dùng hay thao túng tìm kiếm? | Sản xuất hàng loạt trang gần trùng, thiếu giá trị. |
| Kỹ thuật | Template, CMS hoặc code có tạo lỗi lặp lại không? | Một template chèn schema không khớp nội dung. |
| Quyền truy cập | Ai có thể xuất bản hoặc thay đổi hệ thống? | Tài khoản cũ còn quyền quản trị, thiếu MFA. |
| Bên thứ ba | Plugin, agency hoặc widget có thay đổi gì? | Script quảng cáo thêm chuyển hướng ngoài dự kiến. |
| Dữ liệu | Nguồn dữ liệu có đúng và đồng bộ không? | Feed giá, availability hoặc địa chỉ lỗi thời. |
| Giám sát | Vì sao không phát hiện sớm? | Không có cảnh báo khi URL mới tăng đột biến. |
| Động lực kinh doanh | KPI có khuyến khích hành vi rủi ro không? | KPI chỉ đếm số trang hoặc backlink, bỏ qua chất lượng. |

### 5.3. Dùng kỹ thuật 5 Whys

Ví dụ quy trình 5 Whys cho UGC spam:

1. Vì sao xuất hiện hàng nghìn trang hồ sơ chứa link spam? Vì tài khoản mới có thể tự xuất bản hồ sơ.
2. Vì sao tài khoản mới có thể xuất bản ngay? Vì hệ thống không yêu cầu xác minh hoặc kiểm duyệt.
3. Vì sao không có kiểm duyệt? Vì nhóm sản phẩm thiết kế hồ sơ như một trường thông tin đơn giản.
4. Vì sao không có đánh giá rủi ro SEO? Vì thay đổi tính năng không có bước review của SEO/security.
5. Vì sao thiếu bước review? Vì quy trình release chưa định nghĩa chủ sở hữu cho nội dung UGC và abuse prevention.

Kết quả không chỉ là xóa link. Cần bổ sung kiểm duyệt theo mức rủi ro, giới hạn tài khoản mới, kiểm tra URL, logging và bước review trước khi phát hành tính năng liên quan đến UGC.

### 5.4. Phân biệt nguyên nhân gốc và yếu tố góp phần

Một sự cố có thể có nhiều yếu tố góp phần. Ghi rõ:

- Nguyên nhân đã xác nhận bằng bằng chứng.
- Giả thuyết đang kiểm tra.
- Yếu tố làm tăng mức độ ảnh hưởng.
- Yếu tố khiến phát hiện chậm.

Không gán lỗi cho cá nhân nếu vấn đề thực chất nằm ở thiết kế hệ thống hoặc thiếu quy trình. Mục tiêu là cải thiện kiểm soát để lỗi khó tái diễn.

## 6. Khắc phục theo từng loại sự cố

### 6.1. Manual action liên quan nội dung spam

Quy trình:

1. Đọc chính xác loại manual action và mẫu URL trong báo cáo.
2. Thu thập toàn bộ URL theo mẫu, thư mục, template và nguồn tạo.
3. Phân loại nội dung hữu ích, nội dung cần cải thiện và nội dung cần gỡ/hợp nhất.
4. Sửa hoặc loại bỏ tất cả nội dung vi phạm trong phạm vi ảnh hưởng.
5. Kiểm tra nội dung tương tự ở các phần khác của website.
6. Sửa quy trình biên tập, kiểm duyệt và xuất bản đã tạo ra vấn đề.
7. Xác minh URL còn lại truy cập được và phản ánh đúng nội dung.

Với nội dung do AI hoặc hệ thống tự động hỗ trợ, không đánh giá chỉ dựa vào công cụ tạo nội dung. Cần xem nội dung có được sản xuất ở quy mô nhằm thao túng thứ hạng, có nguyên bản, hữu ích và được kiểm chứng hay không. Việc tạo nhiều trang không có giá trị cho người dùng có thể thuộc scaled content abuse bất kể cách tạo.

### 6.2. Manual action liên quan liên kết

Rà soát:

- Liên kết được mua hoặc trao đổi để thao túng thứ hạng.
- Bài tài trợ và affiliate không được đánh dấu đúng.
- Anchor text tối ưu quá mức.
- Widget, template hoặc plugin chèn liên kết hàng loạt.
- Nội dung guest post không có kiểm soát biên tập.

Biện pháp có thể gồm gỡ liên kết vi phạm, liên hệ yêu cầu gỡ backlink nhân tạo, hoặc dùng thuộc tính rel phù hợp như sponsored/nofollow cho liên kết trả phí. Với backlink trỏ đến website, Google khuyến nghị chỉ cân nhắc disavow khi có số lượng đáng kể liên kết spam/nhân tạo/chất lượng thấp và chúng đã gây ra hoặc có khả năng gây manual action. Trước hết hãy cố gắng yêu cầu gỡ liên kết có thể xử lý; công cụ disavow là tính năng nâng cao và dùng sai có thể ảnh hưởng hiệu suất tìm kiếm. Không tải lên danh sách phủ định toàn bộ backlink một cách máy móc. Lưu bằng chứng về các nỗ lực gỡ và những liên kết không thể xử lý.

### 6.3. Manual action liên quan dữ liệu có cấu trúc

- Xác định loại markup bị nêu trong báo cáo.
- Đối chiếu markup với nội dung hiển thị cho người dùng.
- Loại bỏ thuộc tính hoặc đánh giá không có căn cứ.
- Sửa template để không tái tạo dữ liệu sai.
- Kiểm tra các URL dùng chung template.
- Dùng công cụ kiểm tra phù hợp để xác nhận cú pháp và nội dung.

Không thêm schema chỉ để cố lấy rich result. Structured data phải mô tả đúng nội dung nhìn thấy và tuân thủ hướng dẫn của loại dữ liệu đó.

### 6.4. Security issue hoặc website bị xâm nhập

Quy trình cần do đội ngũ có thẩm quyền về bảo mật điều phối:

1. Đánh giá nguy cơ đối với người dùng và cô lập thành phần bị ảnh hưởng khi cần.
2. Lưu log, bản sao và bằng chứng có thể cần cho điều tra.
3. Xác định phạm vi: file, database, tài khoản, plugin, máy chủ, CDN, DNS và tích hợp.
4. Loại bỏ nội dung hoặc mã độc và khôi phục từ nguồn sạch đã xác minh.
5. Vá phần mềm, plugin, theme và cấu hình bị khai thác.
6. Đổi mật khẩu, thu hồi token/session/API key bị ảnh hưởng và bật MFA.
7. Kiểm tra tài khoản quản trị, cron job, file lạ, redirect và thay đổi DNS.
8. Quét lại hệ thống và xác minh không còn dấu hiệu xâm nhập.
9. Kiểm tra URL, nội dung render và cảnh báo trong Search Console.
10. Thiết lập kiểm soát bảo mật và giám sát để phát hiện tái xâm nhập.

Không chỉ xóa trang bị chèn nội dung. Nếu điểm yếu ban đầu vẫn tồn tại, kẻ tấn công có thể đưa nội dung trở lại. Không tự thực hiện thao tác điều tra có thể phá hủy chứng cứ hoặc làm gián đoạn hệ thống nếu chưa được đội bảo mật phê duyệt.

### 6.5. Biến động traffic không có manual action

Không gửi reconsideration request nếu không có manual action hoặc security notification cần xem xét. Thay vào đó:

- Xác nhận dữ liệu Search Console và analytics không bị lỗi.
- So sánh cùng kỳ và điều chỉnh mùa vụ.
- Phân đoạn theo quốc gia, thiết bị, query, landing page và template.
- Đối chiếu thời điểm giảm với cập nhật website và thay đổi tìm kiếm.
- Kiểm tra crawl, index, canonical, robots, redirect và nội dung.
- Đánh giá intent, chất lượng và mức cạnh tranh.
- Đưa ra giả thuyết có thể kiểm chứng, không quy kết vội cho một thuật toán cụ thể.

## 7. Xác minh trước khi yêu cầu Google xem xét

### 7.1. Phạm vi khắc phục phải đầy đủ

Với manual action, Google hướng dẫn sửa vấn đề trên tất cả trang bị ảnh hưởng trước khi gửi Request Review. Sửa một vài URL mẫu trong khi các trang cùng mẫu vẫn vi phạm không phải là hoàn tất.

Lập bảng kiểm:

| Phạm vi | Câu hỏi xác minh | Bằng chứng |
| --- | --- | --- |
| URL được nêu trong báo cáo | Đã sửa đúng vấn đề chưa? | URL Inspection, crawl và ảnh chụp. |
| URL cùng pattern | Còn trang tương tự bị bỏ sót không? | Crawl theo thư mục/template. |
| Template | Template còn sinh lỗi mới không? | HTML render của nhiều URL. |
| Nguồn tạo nội dung | Quy trình đã có kiểm soát mới chưa? | Workflow, cấu hình và log phê duyệt. |
| Liên kết | Quan hệ thương mại đã được khai báo đúng chưa? | HTML và hồ sơ hợp đồng/affiliate. |
| Dữ liệu có cấu trúc | Markup có khớp nội dung không? | Mã nguồn và công cụ kiểm tra. |
| Khả năng truy cập | Google có thể truy cập URL cần xem xét không? | HTTP response, robots, noindex và URL Inspection. |

### 7.2. Kiểm tra khả năng truy cập của Google

Trước khi gửi yêu cầu xem xét:

- Trang cần kiểm tra phải trả về nội dung phù hợp.
- Không chặn URL cần đánh giá bằng robots.txt.
- Không thêm noindex ngoài ý muốn.
- Không yêu cầu đăng nhập hoặc thao tác đặc biệt khiến Google không thể truy cập trang cần xem xét.
- Không tạo redirect khiến crawler và người dùng nhìn thấy đích đến khác nhau.

Sử dụng URL Inspection để kiểm tra Google có thể truy cập và nhìn thấy trang như dự kiến. Nếu website có paywall hợp lệ, cần triển khai theo hướng dẫn dành cho nội dung trả phí thay vì vô tình tạo khác biệt gây hiểu nhầm.

### 7.3. Kiểm tra trải nghiệm người dùng

Xác minh:

- Không còn cảnh báo malware/phishing hoặc chuyển hướng độc hại.
- Nội dung chính hữu ích và có thể truy cập.
- Link tài trợ/affiliate được đánh dấu và công khai.
- UGC được kiểm duyệt.
- Giá, review, địa chỉ và thông tin cấu trúc có căn cứ.
- Các trang không còn hứa hẹn chức năng giả hoặc điều hướng gây hiểu lầm.

### 7.4. Tách xác minh kỹ thuật khỏi xác minh chính sách

Một trang có thể trả HTTP 200 và HTML hợp lệ nhưng nội dung vẫn vi phạm chính sách. Ngược lại, nội dung đã được sửa nhưng URL vẫn bị robots/noindex hoặc redirect sai. Cần kiểm tra cả hai lớp:

- **Kỹ thuật:** URL, response, rendering, crawl, indexability, canonical và structured data.
- **Chính sách/chất lượng:** nội dung, liên kết, tính minh bạch, an toàn và giá trị cho người dùng.

## 8. Gửi reconsideration request khi phù hợp

### 8.1. Khi nào cần gửi?

Reconsideration request là yêu cầu Google xem xét lại website sau khi đã khắc phục vấn đề được nêu trong manual action hoặc thông báo security issue. Không dùng yêu cầu này cho biến động thứ hạng thông thường hoặc suy đoán rằng website bị thuật toán phạt.

### 8.2. Nội dung yêu cầu cần rõ ràng

Một yêu cầu tốt nên nêu:

1. **Vấn đề cụ thể:** loại vi phạm, mẫu URL và nguyên nhân đã xác định.
2. **Hành động đã thực hiện:** nội dung/link/mã bị xóa hoặc sửa, quy trình và quyền truy cập đã thay đổi.
3. **Kết quả và bằng chứng:** phạm vi đã rà soát, số lượng URL xử lý, ví dụ trước/sau và biện pháp ngăn tái diễn.

Trình bày trung thực. Không khẳng định “đã sửa toàn bộ” nếu chỉ kiểm tra một vài trang. Không đổ lỗi cho agency hoặc nhà cung cấp mà không mô tả trách nhiệm kiểm soát của chủ website.

### 8.3. Mẫu cấu trúc nội dung

```text
Loại vấn đề:
[Tên manual action hoặc security issue trong Search Console]

Nguyên nhân:
[Mô tả nguyên nhân gốc và phạm vi ảnh hưởng]

Khắc phục:
- [Hành động 1 và phạm vi]
- [Hành động 2 và phạm vi]
- [Hành động 3 và phạm vi]

Xác minh:
- [Cách kiểm tra toàn bộ URL/template]
- [Kết quả và ví dụ đại diện]

Phòng ngừa tái diễn:
- [Thay đổi quy trình]
- [Thay đổi quyền truy cập hoặc kiểm soát kỹ thuật]
- [Người sở hữu và lịch theo dõi]
```

Đây là cấu trúc gợi ý để tổ chức bằng chứng, không phải văn bản cam kết kết quả. Chỉ gửi khi toàn bộ vấn đề trong báo cáo đã được xử lý.

### 8.4. Sau khi gửi

- Lưu thời điểm gửi và nội dung yêu cầu.
- Theo dõi trạng thái trong Search Console và email.
- Không gửi lại liên tục khi yêu cầu hiện tại chưa có quyết định.
- Nếu bị từ chối, đọc lý do và quay lại phạm vi chưa đạt.
- Nếu được chấp thuận, vẫn tiếp tục theo dõi vì việc gỡ manual action không thay thế kiểm soát phòng ngừa.

Việc gửi yêu cầu không bảo đảm được chấp thuận hoặc traffic phục hồi ngay. Google cần thời gian xem xét; thời gian có thể khác nhau theo loại vấn đề và phạm vi.

## 9. Xây dựng kiểm soát để ngăn tái diễn

### 9.1. Chính sách nội dung và biên tập

Thiết lập:

- Brief nội dung có mục đích người dùng, intent và nguồn tham khảo.
- Quy trình kiểm chứng dữ kiện và tuyên bố.
- Rà soát tính nguyên bản và giá trị bổ sung.
- Kiểm tra nội dung sản xuất ở quy mô lớn.
- Quy tắc sử dụng AI và trách nhiệm biên tập.
- Quy trình cập nhật hoặc gỡ nội dung lỗi thời.
- Chủ sở hữu cho từng nhóm nội dung.

KPI không nên chỉ đếm số bài xuất bản hoặc số từ khóa được phủ. Cần đo chất lượng, độ chính xác, mức hữu ích và khả năng giải quyết nhu cầu.

### 9.2. Quản trị liên kết

Quy định rõ:

- Liên kết biên tập được chọn vì giá trị cho người đọc.
- Liên kết quảng cáo, tài trợ và affiliate phải được đánh dấu phù hợp.
- UGC cần thuộc tính và kiểm duyệt tương ứng.
- Không mua bán hoặc trao đổi liên kết nhằm thao túng thứ hạng.
- Anchor text cần tự nhiên và đúng ngữ cảnh.
- Agency/đối tác phải khai báo nguồn và phương thức xây dựng liên kết.

Định kỳ đối chiếu hợp đồng quảng cáo, dữ liệu affiliate và HTML đã xuất bản. Không giao toàn quyền xây dựng backlink cho bên thứ ba mà thiếu giám sát.

### 9.3. Kiểm soát UGC và nội dung cộng đồng

- Xác minh tài khoản theo mức rủi ro.
- Giới hạn tốc độ đăng và gửi liên kết.
- Dùng hàng chờ kiểm duyệt cho tài khoản mới.
- Có cơ chế báo cáo, ẩn và gỡ spam.
- Phát hiện URL độc hại, nội dung lặp và hồ sơ giả.
- Kiểm tra nội dung sau khi chỉnh sửa hoặc cập nhật.
- Lưu lịch sử kiểm duyệt.

Nếu diễn đàn không còn đủ nguồn lực kiểm duyệt, cân nhắc hạn chế đăng mới hoặc tạm đóng phần chức năng có nguy cơ cao cho đến khi có biện pháp phù hợp.

### 9.4. Kiểm soát structured data

- Sinh markup từ nguồn dữ liệu chuẩn.
- Không đánh dấu nội dung không hiển thị.
- Không tạo review/rating giả.
- Kiểm tra template trước khi phát hành.
- Theo dõi thay đổi schema và yêu cầu của Google.
- Crawl mẫu URL sau mỗi lần cập nhật template.

### 9.5. Kiểm soát bảo mật

- MFA cho tài khoản quản trị và nhà cung cấp quan trọng.
- Quyền tối thiểu theo vai trò.
- Xóa tài khoản và token không còn sử dụng.
- Cập nhật CMS, plugin, theme, thư viện và máy chủ.
- Sao lưu định kỳ và thử khôi phục.
- Theo dõi đăng nhập bất thường và thay đổi quyền.
- Kiểm soát secrets và API keys.
- Review bảo mật trước khi đưa tính năng mới lên production.
- Có đầu mối ứng cứu và phương án liên hệ ngoài giờ.

### 9.6. Kiểm soát thay đổi kỹ thuật

Mỗi thay đổi ảnh hưởng SEO hoặc bảo mật nên có:

- Người yêu cầu và mục tiêu.
- Phạm vi URL/template.
- Đánh giá rủi ro.
- Review kỹ thuật và SEO.
- Kế hoạch rollback.
- Kiểm tra sau triển khai.
- Người chịu trách nhiệm theo dõi.

Các thay đổi cần chú ý gồm robots.txt, canonical, redirect, JavaScript rendering, sitemap, structured data, plugin, tag manager, CDN, DNS và quyền CMS.

## 10. Theo dõi sau khắc phục

### 10.1. Theo dõi theo nhiều lớp

Không dùng một chỉ số duy nhất để kết luận phục hồi. Theo dõi ít nhất bốn lớp:

| Lớp | Chỉ số/tín hiệu | Câu hỏi |
| --- | --- | --- |
| Chính sách | Trạng thái Manual Actions, Security Issues và thông báo | Vấn đề đã được gỡ hoặc không còn xuất hiện chưa? |
| Kỹ thuật | HTTP status, crawl, indexability, canonical, sitemap, redirect | Google và người dùng có truy cập đúng URL không? |
| Tìm kiếm | Impressions, clicks, CTR, vị trí, query và landing page | Hiển thị tìm kiếm có phục hồi theo phân đoạn không? |
| Người dùng/kinh doanh | Conversion, lỗi, phản hồi, cảnh báo trình duyệt, ticket hỗ trợ | Người dùng có thể sử dụng website an toàn và hoàn thành mục tiêu không? |

### 10.2. Theo dõi Manual Actions và Security Issues

Sau khi xử lý:

- Kiểm tra trạng thái trong các báo cáo liên quan.
- Theo dõi email và Message Center của Search Console.
- Ghi nhận thay đổi trạng thái và quyết định xem xét.
- Nếu sự cố mới xuất hiện, mở incident mới hoặc liên kết với hồ sơ cũ.

Google cho biết các thông báo mới về manual action hoặc security issue có thể được hiển thị trên dashboard và gửi qua email. Tuy nhiên, đội ngũ vẫn cần có người chịu trách nhiệm theo dõi và phản ứng.

### 10.3. Theo dõi crawl và index

Kiểm tra:

- URL quan trọng trả HTTP 200.
- Không có redirect chain hoặc redirect sai.
- Canonical trỏ đến URL dự kiến.
- Robots.txt và meta robots không chặn nhầm.
- Sitemap chỉ chứa URL canonical cần lập chỉ mục.
- Trang quan trọng có internal links.
- Googlebot có thể render nội dung cần thiết.
- Trang spam hoặc URL bị xâm nhập đã được xử lý đúng.

Đừng cố index lại toàn bộ website ngay lập tức. Ưu tiên URL quan trọng và các trang đã được khắc phục; để công cụ tìm kiếm crawl và xử lý theo lịch của nó.

### 10.4. Theo dõi hiệu suất tìm kiếm

Trong Search Console Performance, phân đoạn:

- Theo ngày và so sánh cùng kỳ.
- Theo query.
- Theo page và thư mục.
- Theo quốc gia.
- Theo thiết bị.
- Theo loại tìm kiếm nếu có liên quan.

Xem cả impressions và clicks. Nếu impressions phục hồi nhưng CTR thấp, có thể snippet hoặc intent chưa phù hợp. Nếu impressions thấp kéo dài, kiểm tra indexation, nhu cầu tìm kiếm, cạnh tranh và chất lượng nội dung.

### 10.5. Theo dõi dữ liệu ngoài Search Console

Kết hợp:

- Analytics và conversion.
- Log máy chủ và CDN.
- Cảnh báo malware/phishing từ nhà cung cấp bảo mật.
- Uptime và HTTP error rate.
- Tỷ lệ URL mới được tạo theo ngày.
- Số lượng nội dung UGC bị gắn cờ.
- Số lượng liên kết trả phí thiếu thuộc tính.
- Tỷ lệ plugin và thành phần được cập nhật.
- Số tài khoản đặc quyền và sự kiện đăng nhập bất thường.

Search Console không phải hệ thống giám sát bảo mật thời gian thực. Cần kết hợp log và công cụ bảo mật phù hợp.

## 11. Thiết kế dashboard và ngưỡng cảnh báo

### 11.1. Chọn chỉ số dẫn dắt và chỉ số kết quả

**Chỉ số dẫn dắt** cho biết kiểm soát đang hoạt động:

- Tỷ lệ template được kiểm tra trước release.
- Tỷ lệ liên kết tài trợ có rel phù hợp.
- Tỷ lệ UGC được kiểm duyệt theo SLA.
- Tỷ lệ tài khoản quản trị bật MFA.
- Số plugin/thư viện quá hạn cập nhật.
- Số lần backup restore test thành công.
- Tỷ lệ cảnh báo được xử lý đúng hạn.

**Chỉ số kết quả** phản ánh tác động:

- Số manual action/security issue mới.
- Số URL spam hoặc bị xâm nhập.
- Số URL bị loại khỏi chỉ mục do vấn đề chính sách.
- Organic impressions/clicks theo nhóm trang.
- Conversion và doanh thu từ organic.
- Số lần sự cố tái diễn.
- Thời gian phát hiện và khắc phục.

### 11.2. Xây ngưỡng theo baseline

Không có một ngưỡng chung cho mọi website. Xây baseline theo lịch sử, quy mô và mùa vụ của từng nhóm trang.

Ví dụ ngưỡng nội bộ để thử nghiệm:

| Tín hiệu | Điều kiện cảnh báo minh họa | Phản ứng |
| --- | --- | --- |
| URL mới tăng bất thường | URL được tạo trong một ngày vượt nhiều lần baseline | Kiểm tra CMS, UGC, sitemap và log tạo trang. |
| UGC spam | Tỷ lệ bài bị gắn cờ tăng mạnh so với trung bình | Siết hàng chờ kiểm duyệt và điều tra nguồn tài khoản. |
| Liên kết thương mại | Template quảng cáo xuất bản link thiếu sponsored | Dừng phát hành template và sửa dữ liệu. |
| Indexing | URL quan trọng chuyển sang noindex hoặc bị canonical sai | Kiểm tra release và rollback nếu cần. |
| Organic performance | Clicks/impressions giảm bất thường trong nhiều ngày ở một phân đoạn | Xác minh tracking, index, demand và thay đổi SERP. |
| Bảo mật | Đăng nhập đặc quyền hoặc thay đổi file ngoài lịch | Kích hoạt quy trình bảo mật. |

Các ngưỡng trên chỉ là ví dụ. Chọn ngưỡng dựa trên baseline, mức độ ảnh hưởng và khả năng phản ứng; tránh cảnh báo quá nhiều khiến đội ngũ bỏ qua tín hiệu quan trọng.

### 11.3. Phân đoạn dashboard

Nên xem theo:

- Domain và subdomain.
- Quốc gia/ngôn ngữ.
- Thư mục và template.
- Loại nội dung.
- Nguồn tạo nội dung.
- Trạng thái kiểm duyệt.
- Mức độ rủi ro.
- Thời điểm triển khai.

Dashboard tổng có thể cho thấy website đang ổn định trong khi một thư mục nhỏ chứa nhiều URL spam hoặc một thị trường bị lỗi index. Phân đoạn giúp tìm đúng phạm vi.

## 12. Lịch theo dõi sau khắc phục

Tần suất cần phù hợp mức độ sự cố và khả năng giám sát. Một lịch tham khảo:

| Thời điểm | Việc cần làm |
| --- | --- |
| Ngay sau deploy | Kiểm tra URL mẫu, HTML, redirect, robots, canonical, structured data và chức năng người dùng. |
| Hằng ngày trong giai đoạn ổn định ban đầu | Xem cảnh báo bảo mật, URL mới bất thường, lỗi máy chủ, UGC spam và trạng thái yêu cầu xem xét. |
| Hằng tuần | Phân tích Search Console theo nhóm trang, crawl mẫu, kiểm tra link và nội dung mới. |
| Hằng tháng | Review quyền truy cập, plugin, quy trình biên tập, agency và dashboard kiểm soát. |
| Hằng quý | Diễn tập incident, thử khôi phục backup, rà soát chính sách và đánh giá các hành động phòng ngừa. |

Với sự cố bảo mật nghiêm trọng, tần suất phải dày hơn theo kế hoạch của đội bảo mật. Với lỗi nhỏ đã có kiểm soát, có thể giảm tần suất khi dữ liệu cho thấy rủi ro đã ổn định.

## 13. Quy trình đóng sự cố và học hỏi

### 13.1. Điều kiện đóng

Chỉ đóng sự cố khi:

- Phạm vi ảnh hưởng đã được xác định và kiểm tra.
- Nguyên nhân trực tiếp và nguyên nhân gốc đã được ghi lại.
- Khắc phục đã hoàn thành và được xác minh.
- Các kiểm soát phòng ngừa đã được triển khai hoặc có kế hoạch được phê duyệt.
- Có người sở hữu từng hành động còn lại.
- Dashboard/cảnh báo đã được cập nhật.
- Rủi ro còn lại được ghi nhận và chấp nhận bởi người có thẩm quyền.

Việc Google gỡ manual action là một mốc quan trọng, nhưng không thay thế điều kiện nội bộ về an toàn, chất lượng và phòng ngừa.

### 13.2. Postmortem không đổ lỗi

Sau sự cố, tổ chức một buổi đánh giá:

- Điều gì đã xảy ra?
- Người dùng và website bị ảnh hưởng như thế nào?
- Chúng ta phát hiện bằng cách nào và mất bao lâu?
- Kiểm soát nào đã hoạt động?
- Kiểm soát nào thiếu hoặc thất bại?
- Nguyên nhân gốc đã được xác nhận bằng bằng chứng nào?
- Cần thay đổi quy trình, công cụ hoặc quyền hạn nào?
- Làm thế nào kiểm tra hành động đã hoàn thành?

Tập trung vào hệ thống và điều kiện tạo ra sự cố. Nếu chỉ nhắc nhở cá nhân mà không sửa quy trình hoặc quyền truy cập, nguy cơ tái diễn vẫn còn.

### 13.3. Chuyển phát hiện thành hành động

Mỗi hành động cần có:

- Mô tả cụ thể.
- Mức ưu tiên.
- Người chịu trách nhiệm.
- Hạn hoàn thành.
- Bằng chứng hoàn tất.
- Người xác minh.
- Trạng thái.

Không để kết luận postmortem chỉ tồn tại trong biên bản. Đưa hành động vào backlog hoặc hệ thống quản lý công việc và theo dõi đến khi đóng.

## 14. Ví dụ thực hành: website bị chèn trang spam trong một thư mục

### 14.1. Tình huống

Một website thương mại phát hiện nhiều URL lạ trong thư mục /community/. Các URL chứa nội dung quảng cáo không liên quan. Search Console hiển thị cảnh báo security issue; đồng thời một số trang spam xuất hiện trong kết quả tìm kiếm.

### 14.2. Phân loại và khoanh vùng

- Incident owner mở hồ sơ P1 vì có nguy cơ ảnh hưởng người dùng.
- Đội bảo mật lưu log, kiểm tra tài khoản CMS, plugin, quyền ghi file và thay đổi gần đây.
- SEO xuất danh sách URL, kiểm tra redirect, nội dung render và trạng thái index.
- Đội hỗ trợ ghi nhận phản hồi hoặc cảnh báo từ người dùng.

### 14.3. Nguyên nhân gốc

Điều tra cho thấy một thành phần cộng đồng lỗi thời có quyền ghi nội dung quá rộng; tài khoản quản trị cũ chưa bị thu hồi; hệ thống không cảnh báo khi URL mới tăng đột biến.

### 14.4. Khắc phục

1. Cô lập thành phần bị ảnh hưởng và bảo vệ người dùng.
2. Khôi phục từ nguồn sạch đã xác minh sau khi bảo toàn bằng chứng cần thiết.
3. Cập nhật hoặc thay thành phần lỗi thời.
4. Thu hồi tài khoản và token không còn hợp lệ, bật MFA.
5. Rà soát toàn bộ URL trong thư mục, không chỉ các URL Search Console liệt kê.
6. Gỡ trang spam và xử lý URL theo trạng thái phù hợp.
7. Kiểm tra không còn redirect, script hoặc nội dung độc hại.
8. Kiểm tra Search Console và gửi yêu cầu xem xét khi báo cáo cho phép sau khi hoàn tất khắc phục.

### 14.5. Phòng ngừa tái diễn

- Thành viên mới phải xác minh trước khi đăng link.
- URL do người dùng gửi đi qua hàng chờ kiểm duyệt theo rủi ro.
- Tài khoản quản trị áp dụng MFA và quyền tối thiểu.
- Plugin được cập nhật và rà soát định kỳ.
- Cảnh báo khi số URL mới vượt baseline.
- Log thay đổi nội dung và quyền được lưu tập trung.
- Có lịch crawl thư mục cộng đồng và audit UGC.

### 14.6. Theo dõi

Dashboard theo dõi:

- Security Issues và Manual Actions.
- Số URL mới trong /community/.
- Số bài bị gắn cờ và thời gian xử lý.
- HTTP status, redirect và indexability.
- Organic impressions/clicks của các trang cộng đồng còn giá trị.
- Sự kiện đăng nhập đặc quyền và thay đổi file.
- Tình trạng cập nhật plugin và kết quả restore test.

Sự cố chỉ được đóng khi nhóm bảo mật xác nhận môi trường sạch, SEO xác minh phạm vi URL và các kiểm soát mới hoạt động.

## 15. Những sai lầm thường gặp

- **Chỉ sửa URL được báo cáo:** bỏ sót các trang cùng mẫu hoặc cùng nguồn tạo.
- **Không phân biệt manual action và security issue:** chọn sai quy trình xử lý.
- **Gửi reconsideration request khi chỉ giảm traffic:** không có căn cứ và không giải quyết nguyên nhân.
- **Gửi yêu cầu trước khi sửa toàn bộ phạm vi:** khiến việc xem xét không có đủ bằng chứng.
- **Chỉ xóa nội dung bị hack:** bỏ lại lỗ hổng và tài khoản bị xâm nhập.
- **Không lưu log và bằng chứng:** mất khả năng truy nguyên nguyên nhân.
- **Đổ lỗi cho agency hoặc nhân viên:** bỏ qua trách nhiệm quản trị và kiểm soát nội bộ.
- **Disavow toàn bộ backlink:** có thể loại bỏ nhầm liên kết tự nhiên và không thay thế nỗ lực gỡ liên kết vi phạm.
- **Dùng noindex hoặc robots.txt để che vấn đề:** không khắc phục nội dung vi phạm và có thể ngăn crawler xem trang đã sửa.
- **Chỉ theo dõi thứ hạng:** bỏ qua an toàn, indexation, chuyển đổi và trải nghiệm.
- **Đóng incident ngay khi cảnh báo biến mất:** kiểm soát phòng ngừa chưa được kiểm chứng.
- **Không giao owner và deadline:** hành động hậu kiểm bị bỏ quên.
- **Tạo quá nhiều cảnh báo không có người xử lý:** đội ngũ mất niềm tin vào hệ thống giám sát.

## 16. Checklist nghiệm thu quy trình

### Phát hiện và phân loại

- [ ] Có người sở hữu Search Console và email cảnh báo.
- [ ] Phân biệt manual action, security issue, structured data issue và performance decline.
- [ ] Có Incident ID và mức độ ưu tiên.
- [ ] Xác định phạm vi URL, template, thư mục và tài khoản.
- [ ] Có người điều phối và nhóm chuyên môn.

### Điều tra và khắc phục

- [ ] Bằng chứng và log được lưu an toàn.
- [ ] Nguyên nhân gốc được phân biệt với triệu chứng.
- [ ] Tất cả URL và template liên quan đã được kiểm tra.
- [ ] Nội dung, liên kết hoặc markup vi phạm đã được xử lý.
- [ ] Sự cố bảo mật đã được xử lý bởi người có thẩm quyền.
- [ ] Lỗ hổng, tài khoản và tích hợp liên quan đã được rà soát.

### Xác minh và yêu cầu xem xét

- [ ] URL quan trọng trả về nội dung đúng và có thể truy cập.
- [ ] Robots, noindex, canonical và redirect đúng.
- [ ] HTML render khớp nội dung người dùng.
- [ ] Structured data khớp nội dung hiển thị.
- [ ] Manual action/security issue đã được xử lý trên toàn phạm vi.
- [ ] Chỉ gửi reconsideration request khi có thông báo phù hợp và đã khắc phục đầy đủ.
- [ ] Yêu cầu xem xét nêu vấn đề, hành động và bằng chứng cụ thể.

### Phòng ngừa và theo dõi

- [ ] Chính sách nội dung, liên kết và UGC được cập nhật.
- [ ] Quyền truy cập và bảo mật được kiểm soát.
- [ ] Template và deployment có bước review.
- [ ] Có dashboard và baseline theo nhóm trang.
- [ ] Có ngưỡng cảnh báo và người nhận.
- [ ] Có lịch theo dõi hằng ngày/tuần/tháng phù hợp rủi ro.
- [ ] Có postmortem và backlog hành động.
- [ ] Điều kiện đóng sự cố được xác nhận.

## 17. Nguồn tham khảo chính thức

- [Google Search Central: Spam policies for Google web search](https://developers.google.com/search/docs/essentials/spam-policies): các hành vi vi phạm chính sách spam và cách Google xử lý.
- [Google Search Console Help: Manual actions report](https://support.google.com/webmasters/answer/9044175): cách xem phạm vi manual action, khắc phục và yêu cầu xem xét.
- [Google Search Console Help: Security Issues report](https://support.google.com/webmasters/answer/9044101): nhận diện và xử lý cảnh báo bảo mật.
- [Google Search Console Help: Reconsideration requests](https://support.google.com/webmasters/answer/35843): khi nào và cách gửi yêu cầu xem xét sau khắc phục.
- [Google Search Console Help: Disavow links to your site](https://support.google.com/webmasters/answer/2648487): điều kiện cân nhắc disavow và cách dùng công cụ thận trọng.
- [Google Search Console Help: Getting started](https://support.google.com/webmasters/answer/10267942): các báo cáo cơ bản về manual actions, security issues và hiệu suất.
- [Google Search Central: Submit feedback about ranking changes](https://developers.google.com/search/docs/ranking/submit-feedback): phân biệt phản hồi về thay đổi xếp hạng với quy trình xử lý manual action.
- [Google Search Central: Preventing malware infection](https://developers.google.com/search/docs/monitor-debug/security/prevent-malware): theo dõi sức khỏe website và biện pháp phòng ngừa mã độc.
- [Google Search Central: Prevent user-generated spam on your site](https://developers.google.com/search/docs/monitor-debug/prevent-abuse): giám sát abuse, URL mới, UGC và tín hiệu bất thường.
- [Google Search Central: Spam policies — hacked content](https://developers.google.com/search/docs/essentials/spam-policies): nhận diện nội dung bị chèn trái phép và các hình thức xâm nhập liên quan.

## Kết luận

Phòng ngừa tái diễn cần bắt đầu từ việc phân biệt đúng manual action, security issue, lỗi kỹ thuật và biến động hiệu suất. Hãy ghi nhận sự cố, bảo toàn bằng chứng, xác định phạm vi và nguyên nhân gốc, khắc phục toàn bộ URL/template liên quan rồi xác minh cả chính sách lẫn kỹ thuật. Chỉ gửi reconsideration request khi có thông báo phù hợp và đã sửa đầy đủ. Sau đó, duy trì dashboard, ngưỡng cảnh báo, lịch rà soát và postmortem có người chịu trách nhiệm. Một sự cố chỉ thực sự khép lại khi người dùng được bảo vệ, website đã được sửa và các kiểm soát mới chứng minh được khả năng ngăn lỗi tương tự quay lại.
