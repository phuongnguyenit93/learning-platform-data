# Lập kế hoạch xử lý, xác minh khắc phục và yêu cầu xem xét khi áp dụng

Khi website nhận được cảnh báo về vi phạm chính sách tìm kiếm hoặc vấn đề bảo mật, đội SEO cần xác định đúng loại sự cố, phạm vi ảnh hưởng và hành động khắc phục trước khi gửi yêu cầu xem xét. Một yêu cầu gửi quá sớm, chỉ sửa một phần URL hoặc mô tả chung chung sẽ khó giúp người đánh giá xác minh rằng vấn đề đã được giải quyết.

Không phải mọi lần giảm thứ hạng, mất traffic hoặc URL không được lập chỉ mục đều là manual action. Google có thể tự động điều chỉnh kết quả do hệ thống chống spam, thay đổi thuật toán, thay đổi mức độ phù hợp, cạnh tranh hoặc vấn đề crawl/index. Reconsideration request chỉ áp dụng trong những quy trình có thông báo và cơ chế yêu cầu xem xét, chẳng hạn Manual Actions report hoặc Security Issues report trong Search Console.

Bài học này thuộc chương **Chính sách và an toàn** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn:

- Phân biệt manual action, security issue, thay đổi tự động và lỗi kỹ thuật.
- Đọc thông báo, xác định loại vi phạm và phạm vi URL.
- Lập kế hoạch khắc phục theo nguyên nhân gốc và mức độ rủi ro.
- Lưu bằng chứng trước, trong và sau khi sửa.
- Kiểm tra toàn bộ URL bị ảnh hưởng và các mẫu tương tự.
- Xác minh website đã tuân thủ chính sách và crawler có thể truy cập.
- Chuẩn bị reconsideration request hoặc security review khi có quy trình phù hợp.
- Theo dõi kết quả, xử lý yêu cầu chưa được chấp thuận và ngăn lỗi tái diễn.

Nguyên tắc xuyên suốt là chỉ yêu cầu xem xét sau khi đã sửa đầy đủ vấn đề được nêu, có bằng chứng kiểm chứng và có thể giải thích rõ kết quả của từng hành động.

## 1. Phân biệt các loại sự cố trước khi lập kế hoạch

Bước đầu tiên là xác định cảnh báo thuộc nhóm nào. Mỗi nhóm có cơ chế xử lý khác nhau.

| Nhóm sự cố | Nơi kiểm tra | Bản chất | Có yêu cầu xem xét không? |
|---|---|---|---|
| Manual action | Search Console → Manual Actions | Người đánh giá của Google xác định website hoặc một phần website vi phạm spam policies | Có, qua Request Review trong báo cáo |
| Security issue | Search Console → Security Issues | Website bị hack hoặc có hành vi có thể gây hại cho người truy cập | Có, qua Request Review trong báo cáo |
| Thuật toán/hệ thống tự động | Search Console, dữ liệu crawl/index và hiệu suất | Hệ thống tự động đánh giá nội dung, spam hoặc chất lượng; có thể không có thông báo manual action | Thông thường không có reconsideration request |
| Lỗi kỹ thuật | Crawl, server, robots.txt, canonical, rendering, logs | Crawler không truy cập hoặc xử lý đúng tài nguyên | Sửa kỹ thuật và để Google crawl lại; không gửi manual-action review nếu không có manual action |
| Yêu cầu pháp lý hoặc gỡ nội dung | Thông báo và quy trình riêng của Google | Nội dung bị xử lý theo luật hoặc chính sách sản phẩm cụ thể | Theo đúng quy trình kháng nghị riêng nếu có |

### Manual action

Manual action được áp dụng khi người đánh giá của Google xác định website hoặc một phần website không tuân thủ spam policies. Một phần hoặc toàn bộ website có thể bị giảm hiển thị hoặc không xuất hiện trong kết quả tìm kiếm.

Thông tin về manual action được hiển thị trong Manual Actions report và Search Console message center. Phạm vi có thể là một nhóm URL hoặc toàn website. [Google Search Console Help – Manual actions report](https://support.google.com/webmasters/answer/9044175)

### Security issue

Security issue liên quan đến nội dung bị chèn trái phép, malware, phần mềm không mong muốn, phishing hoặc hành vi lừa người dùng tiết lộ thông tin hay tải phần mềm nguy hiểm. Người dùng có thể thấy cảnh báo trong kết quả tìm kiếm hoặc interstitial trong trình duyệt.

Security Issues report là nơi kiểm tra và gửi yêu cầu review bảo mật. [Google Search Console Help – Security issues report](https://support.google.com/webmasters/answer/9044101)

### Hệ thống tự động và biến động thứ hạng

Google có thể tự động phát hiện spam hoặc điều chỉnh kết quả mà không tạo manual action. Nếu Manual Actions report không có thông báo, không nên tự tạo một reconsideration request chỉ vì traffic giảm.

Khi không có manual action hoặc security issue, hãy điều tra nội dung, đối thủ, thay đổi thuật toán, mùa vụ, crawl, index, tracking và trải nghiệm trang. Khắc phục nguyên nhân rồi theo dõi lần crawl và đánh giá tiếp theo. [Google Search Central – Submit feedback about ranking changes](https://developers.google.com/search/docs/ranking/submit-feedback)

## 2. Tại sao phải phân loại trước khi sửa?

Nếu chẩn đoán sai, đội SEO có thể sửa nhầm lớp vấn đề.

Ví dụ:

- Website bị hack nhưng đội nội dung chỉ xóa các trang spam mà không đóng lỗ hổng bảo mật.
- Website bị manual action do link scheme nhưng chỉ disavow backlink mà không xử lý hoạt động mua link.
- Traffic giảm do trang bị noindex nhưng đội SEO lại gửi reconsideration request.
- Google báo thin content nhưng đội ngũ chỉ thay title và meta description.
- Một số URL bị lỗi server nhưng đội ngũ xóa nội dung và trả 404.
- Website không có cảnh báo nào nhưng đội SEO tự nhận định mình bị phạt.

### Câu hỏi phân loại

1. Có thông báo cụ thể trong Manual Actions report không?
2. Có cảnh báo trong Security Issues report không?
3. Thông báo nêu loại vấn đề nào?
4. Phạm vi ảnh hưởng là toàn website hay một nhóm URL?
5. Có bằng chứng về sự cố bảo mật, thay đổi CMS hoặc tài khoản bị xâm nhập không?
6. Có thay đổi kỹ thuật hoặc nội dung gần thời điểm bắt đầu sự cố không?
7. Có yêu cầu xem xét chính thức trong báo cáo tương ứng không?

Chỉ chuyển sang quy trình reconsideration khi có đúng loại thông báo và công cụ cho phép gửi yêu cầu.

## 3. Phân biệt Manual Actions report và Security Issues report

Hai báo cáo có thể cùng xuất hiện khi website vừa bị hack vừa chứa spam, nhưng không thay thế cho nhau.

| Tiêu chí | Manual Actions | Security Issues |
|---|---|---|
| Trọng tâm | Vi phạm spam policies hoặc thao túng Search | Website bị xâm nhập hoặc gây nguy hiểm cho người dùng |
| Ví dụ | Link spam, cloaking, thin content, doorway abuse | Hacked content, malware, phishing, social engineering |
| Tác động có thể thấy | Trang hoặc website giảm hạng hoặc bị loại khỏi Search | Cảnh báo trong Search hoặc trình duyệt, ảnh hưởng truy cập |
| Nơi yêu cầu review | Manual Actions report | Security Issues report |
| Bằng chứng quan trọng | URL vi phạm, hành vi đã sửa, ví dụ nội dung tốt và kết quả xử lý | Mẫu URL bị ảnh hưởng, mã độc đã loại bỏ, lỗ hổng đã đóng và kiểm tra an toàn |

### Có thể có cả hai loại cùng lúc

Ví dụ website bị xâm nhập, hacker tạo hàng nghìn trang spam và chèn liên kết ra website khác. Có thể cần:

- Làm sạch mã độc và khôi phục bảo mật.
- Xóa hoặc xử lý toàn bộ nội dung spam.
- Kiểm tra các redirect và script bị chèn.
- Xử lý manual action nếu báo cáo cũng ghi nhận vi phạm.
- Gửi security review và manual action review trong từng báo cáo nếu cả hai đều có cảnh báo.

Không gửi một yêu cầu chung cho cả hai nếu Search Console cung cấp hai quy trình riêng.

## 4. Đọc thông báo và xác định phạm vi ảnh hưởng

Không bắt đầu bằng cách sửa ngẫu nhiên. Trước hết, lưu nội dung thông báo và xác định chính xác điều Google đang yêu cầu.

### Thông tin cần ghi lại

- Search Console property.
- Loại báo cáo.
- Tên manual action hoặc security issue.
- Mô tả đầy đủ của vấn đề.
- Ngày phát hiện nếu được hiển thị.
- Phạm vi URL bị ảnh hưởng.
- URL mẫu.
- Hướng dẫn chi tiết được liên kết trong báo cáo.
- Trạng thái hiện tại.
- Tin nhắn và email liên quan.

### URL mẫu không phải danh sách đầy đủ

Báo cáo có thể cung cấp một số URL đại diện cho mẫu vi phạm hoặc sự cố. Không được mặc định rằng chỉ những URL đó bị ảnh hưởng.

Hãy tìm các URL khác có cùng:

- Template.
- Thư mục.
- Loại nội dung.
- Plugin hoặc module.
- Quy tắc tạo URL.
- Tác giả hoặc quy trình xuất bản.
- Mã nguồn hoặc thành phần gây lỗi.

Với Security Issues, Google nêu rõ danh sách URL mẫu có thể không đầy đủ; không có URL mẫu cũng không chứng minh website không còn trang bị ảnh hưởng. [Security issues report](https://support.google.com/webmasters/answer/9044101)

### Xác định phạm vi

Phân biệt:

- Một URL đơn lẻ.
- Một thư mục.
- Một loại template.
- Một nhóm subdomain.
- Một loại nội dung do người dùng tạo.
- Toàn website.

Ghi phạm vi vào remediation log để đội kỹ thuật và nội dung cùng kiểm tra.

## 5. Thiết lập nhóm xử lý và quyền sở hữu

Sự cố chính sách hoặc bảo mật thường không thể chỉ giao cho một SEO executive.

### Vai trò cần phối hợp

| Vai trò | Trách nhiệm |
|---|---|
| Incident owner | Điều phối, quyết định ưu tiên và theo dõi tiến độ |
| SEO lead | Diễn giải thông báo, phạm vi Search và tiêu chí review |
| Developer/engineering | Sửa code, template, routing, server và deployment |
| Security specialist | Điều tra xâm nhập, loại mã độc và đóng lỗ hổng |
| Content/editorial lead | Rà soát nội dung, tác giả, nguồn và quy trình xuất bản |
| Link analyst | Kiểm tra liên kết nhân tạo và tài liệu gỡ link |
| Legal/privacy | Rà soát dữ liệu, quyền công bố và nghĩa vụ pháp lý khi cần |
| QA reviewer | Kiểm tra độc lập sau khi sửa |
| Search Console owner | Gửi yêu cầu review và theo dõi phản hồi |

Một người có thể đảm nhiệm nhiều vai trò, nhưng cần chỉ định rõ người chịu trách nhiệm cuối cùng.

### Phân cấp sự cố

Có thể dùng mức nội bộ:

- **P0 – Khẩn cấp:** malware, phishing, redirect độc hại hoặc lộ dữ liệu; ưu tiên bảo vệ người dùng và hệ thống.
- **P1 – Cao:** manual action ảnh hưởng toàn website hoặc nhóm URL kinh doanh trọng yếu.
- **P2 – Trung bình:** vi phạm giới hạn ở một nhóm trang hoặc một template.
- **P3 – Thấp:** vấn đề nhỏ, chưa có cảnh báo chính thức nhưng cần sửa để phòng ngừa.

Đây là cách phân loại nội bộ, không phải mức độ ưu tiên do Google quy định.

## 6. Lập remediation plan có thể theo dõi

Một kế hoạch khắc phục tốt phải chuyển thông báo thành công việc cụ thể.

### Trường dữ liệu kế hoạch

| Trường | Nội dung |
|---|---|
| Issue ID | Mã sự cố |
| Policy/security category | Nhóm vi phạm hoặc cảnh báo |
| Affected scope | URL, thư mục, template hoặc toàn website |
| Root cause | Nguyên nhân gốc đã xác minh hoặc giả thuyết đang kiểm tra |
| Required fix | Hành động cần thực hiện |
| Owner | Người phụ trách |
| Due date | Hạn hoàn thành |
| Evidence before | Bằng chứng trước khi sửa |
| Evidence after | Bằng chứng sau khi sửa |
| Validation method | Cách xác minh |
| Status | Trạng thái công việc |
| Reviewer | Người xác nhận độc lập |

### Không ghi hành động chung chung

Không nên ghi:

- “Sửa SEO.”
- “Xóa spam.”
- “Tối ưu nội dung.”
- “Kiểm tra backlink.”
- “Làm sạch website.”

Nên ghi cụ thể:

- Xác định toàn bộ URL được tạo bởi template landing page thành phố.
- Xóa hoặc hợp nhất các trang không có giá trị độc lập.
- Sửa generator để không tái tạo các trang tương tự.
- Crawl lại thư mục và xác nhận không còn URL vi phạm.
- Lưu danh sách URL đã xóa và response code sau xử lý.

### Phân biệt nguyên nhân gốc và triệu chứng

Ví dụ website xuất hiện hàng nghìn trang spam:

- Triệu chứng: có nhiều URL không được đội nội dung tạo.
- Nguyên nhân có thể: tài khoản CMS bị chiếm, plugin lỗi, endpoint upload thiếu kiểm soát hoặc quyền ghi thư mục quá rộng.
- Khắc phục triệu chứng: xóa các trang spam.
- Khắc phục nguyên nhân: đóng lỗ hổng, thu hồi quyền truy cập, cập nhật phần mềm và thêm giám sát.

Nếu chỉ xóa URL, nội dung có thể bị tạo lại.

## 7. Lưu bằng chứng trước khi thay đổi

Bằng chứng trước sửa giúp hiểu nguyên nhân và chứng minh phạm vi công việc.

### Hồ sơ trước xử lý

- Ảnh chụp thông báo trong Search Console.
- Export hoặc ghi lại URL mẫu.
- Bản sao response headers và HTML khi an toàn.
- Danh sách redirect.
- Bản ghi crawl.
- Server logs liên quan.
- Phiên bản CMS, theme và plugin.
- Danh sách tài khoản có quyền.
- Danh sách backlink hoặc nội dung bị phát hiện.
- Bản sao cấu hình trước deployment.
- Ngày giờ phát hiện và người ghi nhận.

### Bảo toàn bằng chứng bảo mật

Nếu nghi website bị hack:

- Ưu tiên cô lập nguy cơ và bảo vệ người dùng.
- Giữ log và bản sao cần thiết để điều tra.
- Không ghi đè backup tốt bằng bản đã nhiễm.
- Ghi lại thời điểm và thay đổi khi làm sạch.
- Phối hợp với người có chuyên môn bảo mật.
- Không mở trực tiếp các URL nghi chứa malware trên thiết bị làm việc thông thường.

Google khuyến nghị dùng URL Inspection hoặc HTTP client như curl/Wget để kiểm tra một số trang bị xâm nhập thay vì mở trực tiếp trang có thể chứa mã độc trong trình duyệt. [Security issues report – hacked content guidance](https://support.google.com/webmasters/answer/9044101)

## 8. Xác định nhóm vi phạm chính sách cần khắc phục

Manual action có thể liên quan đến nhiều loại hành vi. Phải xử lý đúng nhóm được nêu trong báo cáo và kiểm tra các biến thể cùng nguyên nhân.

### Link spam hoặc unnatural links

Ví dụ:

- Mua bán link để truyền ranking credit.
- Trao đổi link quá mức.
- Bài guest post hoặc advertorial tối ưu anchor nhằm thao túng.
- Link tự động.
- Widget hoặc link sitewide có tính thao túng.
- Liên kết được yêu cầu như điều kiện hợp đồng mà không cho publisher quyền qualify.

Kế hoạch xử lý có thể gồm:

1. Kiểm kê chiến dịch và nhà cung cấp link.
2. Thu thập URL nguồn, URL đích, anchor và thuộc tính rel.
3. Xác định liên kết nào được tạo hoặc kiểm soát bởi doanh nghiệp.
4. Dừng hợp đồng hoặc quy trình tạo link vi phạm.
5. Liên hệ website nguồn để gỡ hoặc qualify link phù hợp.
6. Lưu phản hồi, kết quả và các trường hợp không thể gỡ.
7. Chỉ cân nhắc Disavow khi đáp ứng điều kiện Google nêu.
8. Kiểm tra lại hồ sơ liên kết và chuẩn bị bằng chứng cho review.

Không mặc định mọi backlink lạ đều là link spam. Không disavow hàng loạt chỉ vì một công cụ bên thứ ba gắn nhãn toxic.

### Thin content và nội dung ít giá trị bổ sung

Có thể liên quan đến:

- Trang affiliate mỏng.
- Nội dung sao chép hoặc scraped.
- Bài viết khách đăng chất lượng thấp.
- Trang doorway.
- Trang được tạo hàng loạt nhưng không giải quyết nhu cầu độc giả.

Kế hoạch xử lý:

- Lập danh sách template và URL.
- Đánh giá giá trị độc lập của từng nhóm trang.
- Bổ sung thông tin, dữ liệu hoặc trải nghiệm thực sự khi có thể.
- Hợp nhất các trang trùng lặp nếu có trang đích phù hợp.
- Xóa hoặc trả status phù hợp cho trang không có lý do tồn tại.
- Sửa quy trình xuất bản để không tạo lại nội dung mỏng.
- Kiểm tra lại toàn bộ nhóm template.

Không chỉ viết thêm vài đoạn chung chung hoặc thay từ khóa để biến trang mỏng thành trang có giá trị.

### Cloaking và sneaky redirects

Kế hoạch xử lý:

- Dùng URL Inspection để so sánh nội dung Google nhận với nội dung người dùng thấy.
- Kiểm tra theo thiết bị, user agent, referrer và trạng thái đăng nhập.
- Rà soát JavaScript, server rules, CDN, plugin và script bên thứ ba.
- Loại bỏ logic cố tình hiển thị nội dung khác để thao túng hoặc chuyển người dùng sai đích.
- Kiểm tra redirect chain và URL đích.
- Kiểm tra trên thiết bị thật và môi trường mô phỏng.
- Lưu bằng chứng trước/sau.

Khác biệt giao diện hợp lý giữa thiết bị hoặc nội dung paywall được triển khai đúng không tự động là cloaking. Cần xác định mục đích, nội dung thực tế và hướng dẫn áp dụng.

### User-generated spam

Đối với forum, comment, profile, guestbook hoặc khu vực upload:

- Xác định endpoint tạo nội dung.
- Xóa hoặc xử lý nội dung spam.
- Thêm xác minh, rate limit hoặc kiểm duyệt phù hợp.
- Hạn chế tài khoản và quyền có thể tạo nội dung.
- Xem xét noindex cho khu vực không có giá trị tìm kiếm.
- Ngăn link spam và nội dung tự động.
- Kiểm tra các trang tương tự và cơ chế chống tái diễn.

Không chặn mọi nội dung do người dùng tạo nếu website có cộng đồng hợp lệ. Mục tiêu là kiểm soát spam và giữ giá trị của nội dung thật.

### Structured data vi phạm

Nếu manual action liên quan đến structured data:

- Xác định loại schema và URL bị ảnh hưởng.
- So sánh dữ liệu có cấu trúc với nội dung người dùng nhìn thấy.
- Xóa hoặc sửa thuộc tính không đúng.
- Không khai báo review, rating, price, availability hoặc author không có thật.
- Kiểm tra template sinh schema trên toàn bộ nhóm trang.
- Dùng Rich Results Test và URL Inspection khi phù hợp.
- Kiểm tra lại dữ liệu sau deployment.

Sửa structured data không bảo đảm rich result sẽ xuất hiện; mục tiêu là dữ liệu chính xác và tuân thủ hướng dẫn.

### Doorway, scaled content và site reputation abuse

Khi báo cáo liên quan đến các nhóm này:

- Kiểm tra mục đích tạo trang.
- Đánh giá nội dung có đóng góp độc lập không.
- Xác định nội dung được tạo bởi ai và chịu trách nhiệm bởi ai.
- Kiểm tra mức độ tích hợp biên tập với website chủ.
- Loại bỏ trang trung gian chỉ dẫn người dùng đến một đích chung.
- Sửa quy trình tạo nội dung hàng loạt.
- Rà soát nội dung bên thứ ba và quan hệ tài trợ.
- Giữ lại nội dung thực sự có giá trị và có kiểm soát biên tập.

Không chỉ chuyển nội dung vi phạm sang một subdomain hoặc thư mục khác để né phạm vi review.

## 9. Xử lý sự cố bảo mật và website bị hack

Nếu Security Issues report có cảnh báo, việc đầu tiên là bảo vệ người dùng và hệ thống.

### Các dạng sự cố

- Hacked content: nội dung được thêm trái phép.
- Code injection: JavaScript, iframe hoặc mã độc bị chèn vào trang.
- Page/URL injection: hacker tạo URL mới.
- Content injection: thêm text hoặc link spam vào trang hiện có.
- Malicious redirects: chuyển người dùng đến website độc hại.
- Malware hoặc unwanted software.
- Phishing hoặc social engineering.
- Download độc hại hoặc gây hiểu nhầm.

### Quy trình xử lý bảo mật

1. Thông báo incident owner và đội bảo mật.
2. Xác định phạm vi tài khoản, hệ thống và URL bị ảnh hưởng.
3. Bảo toàn log và bản sao phục vụ điều tra.
4. Hạn chế quyền truy cập bị xâm nhập.
5. Đổi thông tin xác thực và thu hồi session/token có nguy cơ.
6. Cập nhật CMS, plugin, theme, framework và dependency.
7. Loại mã độc, trang spam và redirect trái phép.
8. Kiểm tra backdoor, cron job, tài khoản lạ và quyền ghi.
9. Khôi phục từ backup sạch nếu cần.
10. Kiểm tra lại toàn bộ hệ thống và ngăn tái xâm nhập.

Danh sách trên là khung phối hợp vận hành; đội bảo mật cần quyết định cách cô lập, điều tra và khôi phục theo kiến trúc thực tế.

### Không chỉ xóa các URL được Google liệt kê

Danh sách URL mẫu có thể không đầy đủ. Cần kiểm tra:

- Các thư mục có quyền ghi.
- File mới hoặc file bị sửa bất thường.
- CMS admin và tài khoản FTP/SSH.
- Plugin hoặc extension lỗi thời.
- Script bên thứ ba.
- Redirect rules.
- Sitemap bị thêm URL lạ.
- Search Console users và quyền quản trị.
- Email thông báo bị thay đổi.
- Các subdomain và môi trường liên quan.

### Kiểm tra an toàn sau khi làm sạch

- Quét malware bằng công cụ phù hợp.
- Kiểm tra source và response headers.
- Kiểm tra redirect theo thiết bị/referrer.
- Kiểm tra URL mẫu và các URL tương tự.
- Kiểm tra quyền file và tài khoản.
- Xác nhận bản backup sạch.
- Xác nhận bản vá đã được triển khai.
- Kiểm tra lại Security Issues report.

Không yêu cầu review khi chỉ mới xóa dấu hiệu nhìn thấy mà chưa đóng nguyên nhân xâm nhập.

## 10. Xử lý liên kết nhân tạo và Disavow đúng điều kiện

Disavow không phải bước mặc định trong mọi chiến dịch dọn backlink.

### Khi nào cân nhắc?

Google khuyến nghị chỉ cân nhắc Disavow nếu:

- Có số lượng đáng kể liên kết spam, nhân tạo hoặc chất lượng thấp trỏ đến website.
- Các liên kết đó đã gây manual action hoặc có nguy cơ rõ ràng dẫn đến manual action.

Trước khi disavow, nên cố gắng gỡ các liên kết vi phạm mà doanh nghiệp kiểm soát hoặc có thể liên hệ. Disavow sai có thể ảnh hưởng hiệu suất tìm kiếm. [Google Search Console Help – Disavow links](https://support.google.com/webmasters/answer/2648487)

### Hồ sơ cần lưu

| Trường | Mục đích |
|---|---|
| Source URL/domain | Liên kết bị đánh giá |
| Target URL | Trang nhận liên kết |
| Anchor | Văn bản neo |
| Link type | Follow, nofollow, sponsored, ugc hoặc chưa rõ |
| Evidence | Lý do xác định là nhân tạo |
| Removal attempt | Ngày và kết quả yêu cầu gỡ |
| Response | Phản hồi của website nguồn |
| Disavow decision | Có/không và lý do |
| Reviewer | Người xác nhận |

### Không làm

- Disavow tất cả backlink không quen thuộc.
- Dựa duy nhất vào toxic score.
- Disavow link chỉ vì domain metric thấp.
- Gửi file disavow mà không rà soát thủ công.
- Coi việc tải file disavow là đã khắc phục toàn bộ link scheme.

Trong reconsideration request liên quan đến link, cần nêu rõ nỗ lực gỡ link, tài liệu về những link đã được gỡ và giải thích các trường hợp không thể gỡ. Google lưu ý việc chỉ disavow tất cả backlink mà không cố gắng gỡ có thể dẫn đến việc yêu cầu bị từ chối. [Manual actions report – unnatural links](https://support.google.com/webmasters/answer/9044175)

## 11. Xây dựng remediation matrix theo loại vấn đề

Ma trận giúp xác định cách sửa, cách kiểm tra và bằng chứng cần giữ.

| Vấn đề | Hành động khắc phục | Xác minh sau sửa |
|---|---|---|
| Link spam | Dừng hoạt động, yêu cầu gỡ/qualify, xử lý link do doanh nghiệp kiểm soát | Kiểm tra link, lưu phản hồi và quyết định disavow nếu đủ điều kiện |
| Thin content | Cải thiện giá trị, hợp nhất hoặc loại bỏ trang không cần | Crawl nhóm template, đọc nội dung và status |
| Cloaking | Loại logic phân phối nội dung khác nhau hoặc redirect lén | So sánh Googlebot/user, thiết bị và referrer |
| User-generated spam | Xóa spam, kiểm duyệt và ngăn tạo lại | Crawl forum/profile/comment và kiểm tra cơ chế chống spam |
| Structured data | Sửa hoặc xóa markup sai | Rich Results Test, rendered HTML và template |
| Hacked content | Làm sạch, vá lỗ hổng, thu hồi quyền và khôi phục hệ thống | Malware scan, source, logs, redirect, Security Issues report |
| Phishing/social engineering | Gỡ nội dung lừa đảo, sửa luồng đăng nhập và bảo vệ người dùng | Kiểm tra URL, form, script và cảnh báo bảo mật |
| Site reputation abuse | Rà soát nội dung bên thứ ba, quyền kiểm soát và giám sát biên tập | Kiểm tra phạm vi nội dung, disclosure và quy trình xuất bản |

Không phải mọi nhóm đều có cùng cách xác minh. Hãy dùng hướng dẫn cụ thể được liên kết trong thông báo của Google.

## 12. Xác minh khắc phục trên toàn bộ phạm vi

Một thay đổi được deploy thành công chưa chứng minh vấn đề đã được xử lý hoàn toàn.

### Xác minh theo ba lớp

**Lớp 1 – Hành động đã thực hiện**

- File hoặc nội dung vi phạm đã được sửa.
- Code gây lỗi đã được loại bỏ.
- Tài khoản hoặc quyền truy cập đã được bảo vệ.
- Redirect hoặc link sai đã được xử lý.
- Template hoặc quy trình tạo trang đã được sửa.

**Lớp 2 – Kết quả kỹ thuật**

- URL trả status đúng.
- Nội dung được render như mong đợi.
- Không còn redirect bất thường.
- Canonical, robots và sitemap hợp lệ.
- Không có script hoặc link bị chèn.
- Không còn URL spam được tạo lại.
- Crawler có thể truy cập các trang cần kiểm tra.

**Lớp 3 – Tuân thủ và vận hành**

- Không còn hành vi vi phạm trong phạm vi báo cáo.
- Các template tương tự đã được kiểm tra.
- Quy trình mới ngăn tái diễn.
- Người phụ trách và cảnh báo giám sát đã được thiết lập.
- Có người review độc lập xác nhận.

### Không chỉ kiểm tra một URL mẫu

Nếu thông báo áp dụng cho một thư mục, cần kiểm tra các URL trong thư mục và các mẫu cùng template. Nếu website có hàng nghìn URL, hãy dùng crawl, export, query dữ liệu hoặc script kiểm tra để bao phủ toàn bộ phạm vi.

### Kiểm tra trạng thái truy cập của Google

Với các trang cần Google đánh giá, bảo đảm:

- Không yêu cầu đăng nhập ngoài dự kiến.
- Không bị paywall hoặc access rule cản trở theo cách không phù hợp với nội dung được yêu cầu review.
- Không bị robots.txt chặn khi Google cần crawl để xác minh.
- Không có noindex ngoài ý muốn.
- Không bị server trả lỗi.
- Nội dung cần đánh giá có thể được render.

Google nêu rõ cần bảo đảm các trang bị ảnh hưởng có thể truy cập và có thể kiểm tra bằng URL Inspection trước khi gửi yêu cầu review. [Manual actions report](https://support.google.com/webmasters/answer/9044175)

## 13. Kiểm thử độc lập trước khi yêu cầu xem xét

Nên có người khác với người trực tiếp sửa thực hiện vòng xác minh.

### Kiểm tra URL

- URL mẫu trong thông báo.
- URL cùng thư mục.
- URL cùng template.
- URL có query parameter.
- URL mobile và desktop nếu liên quan.
- URL có redirect.
- URL mới được tạo sau khi sửa.

### Kiểm tra nội dung

- Nội dung có còn vi phạm không?
- Trang có giá trị độc lập không?
- Có nội dung ẩn hoặc chỉ xuất hiện với crawler không?
- Có link hoặc script không rõ nguồn không?
- Metadata và structured data có khớp nội dung?
- Trang lỗi có status đúng?

### Kiểm tra hệ thống

- CMS và plugin được cập nhật.
- Tài khoản lạ đã bị thu hồi.
- Secret/token có nguy cơ đã được thay.
- Quyền file và thư mục phù hợp.
- Không còn backdoor.
- Log không cho thấy hành vi tạo spam tiếp diễn.
- Cơ chế kiểm duyệt và cảnh báo hoạt động.

### Kiểm tra Search Console

- Manual Actions report còn hiển thị vấn đề không?
- Security Issues report còn cảnh báo không?
- URL Inspection có thể fetch trang không?
- Có thông báo mới trong message center không?
- Phạm vi property có đúng không?

## 14. Chuẩn bị bằng chứng trước khi gửi yêu cầu

Một request review tốt dựa trên hồ sơ xử lý, không dựa trên lời cam kết.

### Bộ bằng chứng

- Issue ID và tên vấn đề.
- Thông báo gốc.
- Phạm vi URL.
- Danh sách URL mẫu và các URL tương tự đã kiểm tra.
- Nguyên nhân gốc.
- Hành động khắc phục.
- Ngày triển khai.
- Kết quả xác minh.
- Link hoặc nội dung đã gỡ.
- Ví dụ nội dung tốt được bổ sung nếu phù hợp.
- Nỗ lực liên hệ publisher và phản hồi nếu xử lý link.
- Bằng chứng vá lỗ hổng và làm sạch nếu xử lý bảo mật.
- Quy trình mới để ngăn tái diễn.
- Người chịu trách nhiệm và người review.

### Bằng chứng cần ngắn gọn và có thể kiểm tra

Không cần gửi một kho tài liệu không có cấu trúc. Hãy chọn ví dụ đại diện, liên kết rõ đến phạm vi đã xử lý và tóm tắt các bước. Giữ hồ sơ nội bộ đầy đủ để đối chiếu nếu cần.

### Không gửi thông tin bí mật không cần thiết

Không đưa mật khẩu, secret, token, dữ liệu cá nhân hoặc chi tiết có thể giúp kẻ tấn công khai thác hệ thống vào nội dung yêu cầu review.

## 15. Cấu trúc một reconsideration request tốt

Google hướng dẫn request nên làm rõ ba điều:

1. Vấn đề chất lượng cụ thể là gì.
2. Những bước nào đã được thực hiện để sửa.
3. Kết quả của các nỗ lực đó.

Với manual action, gửi Request Review trong Manual Actions report sau khi tất cả vấn đề được sửa trên toàn bộ phạm vi. [Google Search Console Help – Manual actions report](https://support.google.com/webmasters/answer/9044175)

Google lưu ý rằng sửa một phần URL bị ảnh hưởng không tạo ra việc khôi phục một phần trong kết quả tìm kiếm. Nếu báo cáo có nhiều manual actions, cần xử lý tất cả các vấn đề được liệt kê trước khi gửi yêu cầu.

### Cấu trúc đề xuất

**Phần 1 – Nhận diện vấn đề**

- Nêu đúng loại manual action.
- Nêu phạm vi bị ảnh hưởng.
- Xác nhận đã đọc chính sách liên quan.
- Thừa nhận các hành vi vi phạm nếu đã được xác minh.

**Phần 2 – Nguyên nhân**

- Mô tả quy trình hoặc hoạt động tạo ra vấn đề.
- Nêu vai trò của nhà cung cấp, nhân sự hoặc hệ thống nếu liên quan.
- Phân biệt hành vi cố ý với sự cố do tài khoản hoặc hệ thống bị xâm nhập.
- Tránh suy đoán khi chưa có bằng chứng.

**Phần 3 – Hành động khắc phục**

- Nêu những gì đã xóa, sửa, hợp nhất hoặc thay đổi.
- Mô tả phạm vi URL được kiểm tra.
- Nêu cách xử lý liên kết hoặc nội dung.
- Nêu thay đổi kỹ thuật và quy trình.

**Phần 4 – Kết quả và bằng chứng**

- Cung cấp ví dụ URL đã sửa.
- Nêu số lượng hoặc phạm vi đã kiểm tra khi có dữ liệu.
- Mô tả cách xác minh.
- Nêu các trường hợp không thể xử lý và lý do nếu có.
- Liệt kê biện pháp ngăn tái diễn.

### Ví dụ khung yêu cầu review

~~~text
Loại vấn đề:
Manual action được hiển thị trong Search Console.

Phạm vi:
Các URL thuộc nhóm [đường dẫn hoặc pattern được báo cáo].

Nguyên nhân đã xác minh:
Trong quá trình rà soát, chúng tôi xác định [mô tả hành vi cụ thể].
Hoạt động này phát sinh từ [quy trình/hệ thống/đơn vị liên quan].

Hành động khắc phục:
1. Đã dừng [hoạt động vi phạm].
2. Đã rà soát [phạm vi URL hoặc nhóm dữ liệu].
3. Đã sửa hoặc loại bỏ [nội dung/liên kết/code].
4. Đã cập nhật [quy trình hoặc kiểm soát].
5. Đã kiểm tra các URL tương tự để ngăn vấn đề còn sót.

Xác minh:
- Phương pháp kiểm tra: [crawl/URL Inspection/kiểm tra thủ công/log].
- Phạm vi đã kiểm tra: [mô tả].
- Kết quả: [kết quả có bằng chứng].
- Ví dụ URL đã sửa: [URL và mô tả].
- Trường hợp chưa thể gỡ hoặc xử lý: [lý do và nỗ lực đã thực hiện].

Phòng ngừa tái diễn:
[Quy trình, quyền kiểm soát, lịch audit và người chịu trách nhiệm].

Chúng tôi đề nghị Google xem xét lại vấn đề sau khi các hành động trên đã được hoàn tất.
~~~

Đây là khung nội bộ để chuẩn bị nội dung. Hãy gửi yêu cầu qua đúng nút Request Review trong báo cáo tương ứng; không gửi khung này đến một biểu mẫu không liên quan.

## 16. Khác biệt giữa manual action review và security review

Cả hai có thể dùng cụm từ Request Review, nhưng cần chọn đúng báo cáo.

### Manual action review

Dùng khi Manual Actions report có thông báo.

Nội dung cần tập trung:

- Vi phạm spam policy nào.
- Trang hoặc pattern nào bị ảnh hưởng.
- Hành vi vi phạm đã được dừng ra sao.
- Link, nội dung hoặc code nào đã được xử lý.
- Ví dụ nội dung xấu đã xóa và nội dung tốt đã bổ sung khi phù hợp.
- Kết quả kiểm tra toàn bộ phạm vi.

### Security review

Dùng khi Security Issues report có cảnh báo.

Nội dung cần tập trung:

- Loại sự cố bảo mật.
- URL hoặc khu vực bị ảnh hưởng.
- Cách xác định và loại bỏ mã độc/nội dung độc hại.
- Lỗ hổng hoặc tài khoản bị xâm nhập đã được xử lý.
- Các URL mẫu và nhóm tương tự đã được kiểm tra.
- Kết quả kiểm tra sau khi làm sạch.
- Biện pháp bảo vệ hệ thống.

### Không dùng một yêu cầu thay cho yêu cầu còn lại

Nếu cả hai báo cáo đều có cảnh báo, hãy hoàn thành khắc phục tương ứng và gửi review riêng trong từng báo cáo.

## 17. Khi nào không gửi reconsideration request?

Không phải mọi vấn đề SEO đều có nút yêu cầu xem xét.

### Không có manual action

Nếu Manual Actions report không có thông báo, không tự gửi request với nội dung “website bị phạt”. Hãy kiểm tra các nguyên nhân khác.

### Sụt giảm do thuật toán hoặc hệ thống tự động

Nếu nghi ngờ hệ thống tự động đánh giá nội dung hoặc spam, hãy:

- Kiểm tra thay đổi gần đây.
- Rà soát chính sách hiện hành.
- Sửa hành vi không phù hợp.
- Cải thiện giá trị nội dung.
- Theo dõi lần crawl và đánh giá tiếp theo.

Không có một request reconsideration chung để yêu cầu tăng lại thứ hạng.

### Lỗi crawl hoặc index

Ví dụ:

- robots.txt chặn trang.
- noindex ngoài ý muốn.
- Server 5xx.
- Canonical sai.
- Sitemap cũ.
- JavaScript không render nội dung.
- Redirect loop.

Sửa kỹ thuật và xác minh bằng URL Inspection, crawl hoặc logs. Không gửi manual-action review nếu không có manual action.

### Nội dung bị gỡ theo yêu cầu pháp lý hoặc quy trình khác

Nếu vấn đề liên quan đến bản quyền, quyền riêng tư, nội dung cá nhân hoặc sản phẩm Google khác, hãy dùng đúng quy trình kháng nghị hoặc cập nhật thông tin của loại thông báo đó. Không dùng Request Review trong Manual Actions report để thay thế.

## 18. Gửi yêu cầu và theo dõi trạng thái

Sau khi xác minh đã hoàn tất:

1. Mở đúng Search Console property.
2. Mở Manual Actions report hoặc Security Issues report tương ứng.
3. Mở chi tiết vấn đề.
4. Xác nhận toàn bộ phạm vi đã được xử lý.
5. Chọn Request Review.
6. Gửi mô tả khắc phục và bằng chứng theo hướng dẫn.
7. Lưu xác nhận gửi.
8. Theo dõi message center và email.
9. Không gửi lại khi request hiện tại chưa có quyết định cuối cùng.

### Thời gian xem xét

Google cho biết nhiều yêu cầu xem xét mất vài ngày hoặc vài tuần; một số yêu cầu liên quan đến liên kết có thể lâu hơn. Thời gian thực tế phụ thuộc loại vấn đề và quá trình đánh giá. Không cam kết một mốc hoàn tất cố định cho khách hàng hoặc ban quản lý.

### Không gửi lặp lại

Khi request đang được xử lý:

- Theo dõi trạng thái.
- Lưu mã hoặc thông báo xác nhận.
- Tiếp tục giám sát website.
- Không gửi lại cùng yêu cầu trước khi có quyết định cuối.
- Nếu phát hiện vấn đề mới, xử lý và ghi nhận riêng; không gửi thông tin mâu thuẫn vào request đang mở.

## 19. Xử lý kết quả review

Kết quả có thể khác nhau tùy việc Google xác minh được mức độ khắc phục hay không.

### Manual action được gỡ

- Lưu thông báo hoàn tất.
- Xác nhận trạng thái trong Manual Actions report.
- Tiếp tục theo dõi hiệu suất tìm kiếm.
- Không kỳ vọng thứ hạng phục hồi tức thì hoặc về đúng mức trước đó.
- Tiếp tục thực hiện biện pháp phòng ngừa.

Việc gỡ manual action không đảm bảo mọi URL sẽ được index hoặc khôi phục vị trí cũ. Các hệ thống xếp hạng vẫn đánh giá nội dung và website theo tín hiệu hiện tại.

### Security issue được gỡ

- Xác nhận Security Issues report không còn cảnh báo liên quan.
- Kiểm tra lại Safe Browsing status khi phù hợp.
- Theo dõi log và cảnh báo bảo mật.
- Tiếp tục vá lỗi và kiểm soát quyền.
- Kiểm tra các URL mới phát sinh.

### Yêu cầu chưa được chấp thuận

Đọc kỹ phản hồi để xác định:

- Vấn đề chưa được sửa hết.
- Phạm vi audit chưa đủ.
- Bằng chứng chưa thuyết phục.
- URL hoặc template tương tự còn vi phạm.
- Hành động khắc phục không xử lý nguyên nhân gốc.
- Website vẫn bị xâm nhập hoặc có nội dung nguy hiểm.

Không chỉ viết lại request bằng từ ngữ khác. Hãy bổ sung công việc khắc phục thực chất theo phản hồi.

## 20. Lập vòng xử lý sau khi review chưa đạt

Một lần review chưa được chấp thuận là thông tin để điều chỉnh kế hoạch.

### Quy trình vòng tiếp theo

1. Lưu nguyên văn phản hồi.
2. So sánh với remediation plan ban đầu.
3. Xác định mục nào chưa hoàn thành hoặc chưa có bằng chứng.
4. Mở rộng phạm vi kiểm tra nếu cần.
5. Tìm nguyên nhân gốc còn tồn tại.
6. Sửa và test lại.
7. Cập nhật evidence log.
8. Nhờ người độc lập xác nhận.
9. Chỉ gửi request mới khi đủ điều kiện và request trước đã có quyết định cuối cùng.

### Tránh các phản ứng không hiệu quả

- Gửi cùng một nội dung nhiều lần.
- Tranh luận cảm tính rằng website “không đáng bị phạt”.
- Đổ lỗi cho đối thủ khi không có bằng chứng.
- Chỉ hứa sẽ sửa trong tương lai.
- Xóa một vài URL mẫu nhưng bỏ qua template.
- Che giấu hoạt động vi phạm trước đó.
- Chuyển nội dung sang domain khác để né review.

## 21. Ví dụ thực hành: manual action do thin content

Giả sử Search Console báo manual action liên quan đến nội dung mỏng, ít giá trị bổ sung trên một nhóm trang địa phương.

### Tình huống

Website có 180 trang theo mẫu:

- Tiêu đề thay tên thành phố.
- Phần lớn nội dung giống nhau.
- Không có dữ liệu hoặc thông tin địa phương riêng.
- Các trang đều dẫn về một trang dịch vụ chung.
- Một số URL không có liên kết nội bộ hữu ích.

### Kế hoạch xử lý

| Công việc | Chủ sở hữu | Bằng chứng cần có |
|---|---|---|
| Export 180 URL và phân nhóm template | SEO | Danh sách URL và pattern |
| Đánh giá nội dung từng nhóm | Editor | Bảng phân loại giá trị |
| Xác định trang có nhu cầu và dữ liệu riêng | Business + Editor | Bằng chứng dịch vụ thực tế |
| Viết lại trang đủ giá trị độc lập | Content | Nội dung đã rà soát |
| Hợp nhất hoặc loại trang không cần | SEO + Developer | Redirect/status và mapping |
| Sửa generator để ngăn tái tạo | Developer | Code/config và test |
| Crawl lại toàn bộ nhóm | QA | Crawl report sau sửa |
| Review độc lập | SEO lead | Biên bản xác minh |

### Tiêu chí hoàn thành

- Không còn nhóm trang doorway hoặc nội dung gần trùng lặp theo mẫu bị báo.
- Trang giữ lại có mục đích và giá trị độc lập.
- URL gộp hoặc xóa có response phù hợp.
- Sitemap và internal links được cập nhật.
- Generator không tái tạo nhóm trang cũ.
- Có bằng chứng trước/sau cho toàn bộ phạm vi.

Chỉ sau khi hoàn thành các tiêu chí này mới chuẩn bị Request Review.

## 22. Ví dụ thực hành: security issue do URL injection

Giả sử website phát hiện nhiều URL mới chứa nội dung quảng cáo không liên quan và chuyển người dùng sang một website khác.

### Tình huống

- Security Issues report liệt kê một số URL mẫu.
- Server logs cho thấy nhiều request đến endpoint upload.
- CMS có tài khoản lạ.
- Một plugin đã lỗi thời.
- Một số URL spam được tạo ngoài sitemap.

### Kế hoạch xử lý

| Công việc | Chủ sở hữu | Kết quả cần xác minh |
|---|---|---|
| Cô lập endpoint có nguy cơ | Security | Không tiếp tục tạo URL |
| Bảo toàn log và backup sạch | Security/DevOps | Có bản sao phục vụ điều tra |
| Thu hồi tài khoản lạ và session | Admin | Không còn truy cập trái phép |
| Vá plugin và CMS | Developer | Phiên bản an toàn |
| Kiểm tra backdoor và file lạ | Security | Không còn mã độc đã phát hiện |
| Xóa URL spam | SEO/Developer | Status và nội dung phù hợp |
| Kiểm tra redirect theo referrer/device | QA | Không còn chuyển hướng độc hại |
| Quét và xác minh toàn site | Security | Kết quả kiểm tra sau làm sạch |
| Gửi Security Review | Search Console owner | Request được ghi nhận |

### Tiêu chí hoàn thành

- Lỗ hổng đã được đóng.
- Tài khoản và quyền truy cập được bảo vệ.
- Không còn URL hoặc nội dung độc hại trong phạm vi kiểm tra.
- Không còn redirect hoặc script trái phép.
- Các trang mẫu và trang tương tự đã được kiểm tra.
- Security Issues report được xem lại trước khi gửi.

Nếu đồng thời có manual action do spam, cần xử lý và yêu cầu review riêng trong Manual Actions report.

## 23. Phân biệt khắc phục với phục hồi traffic

Khắc phục chính sách và phục hồi hiệu suất là hai mục tiêu khác nhau.

### Khắc phục

- Website không còn vi phạm được nêu.
- Nội dung hoặc hành vi đã được sửa.
- Bảo mật được khôi phục.
- Search Console review được chấp thuận khi có áp dụng.

### Phục hồi hiệu suất

Sau khi vấn đề được giải quyết, traffic có thể chưa trở lại vì:

- Google cần crawl và xử lý lại URL.
- Trang đã bị xóa hoặc hợp nhất.
- Nội dung mới khác với nội dung cũ.
- Đối thủ đã cải thiện.
- Nhu cầu tìm kiếm thay đổi.
- Thuật toán và hệ thống đánh giá đã thay đổi.
- Các lỗi kỹ thuật khác vẫn tồn tại.

Theo dõi riêng:

- Trạng thái manual action/security issue.
- Số URL được crawl và index.
- Organic impressions và clicks.
- Query và landing page.
- Referral và conversion.
- Tốc độ phục hồi theo thời gian.

Không hứa rằng được gỡ manual action đồng nghĩa traffic sẽ trở lại một mức cụ thể.

## 24. Tạo evidence log xuyên suốt quá trình

Một evidence log thống nhất giúp tránh việc mỗi nhóm lưu tài liệu ở nơi khác nhau.

### Mẫu evidence log

| ID | Ngày | Phạm vi | Hành động | Bằng chứng | Người thực hiện | Reviewer |
|---|---|---|---|---|---|---|
| E-001 | Ngày phát hiện | URL mẫu | Ghi nhận cảnh báo | Screenshot report | SEO | Incident owner |
| E-002 | Ngày audit | Thư mục A | Kiểm tra nội dung | Crawl export | SEO | Editor |
| E-003 | Ngày sửa | Template A | Thay generator | Deployment record | Developer | QA |
| E-004 | Ngày test | Thư mục A | Crawl lại | Post-fix crawl | QA | SEO lead |
| E-005 | Ngày gửi | Toàn phạm vi | Request review | Confirmation message | Owner | SEO lead |

### Quy tắc quản lý bằng chứng

- Mỗi bằng chứng có mã và ngày.
- Ghi rõ môi trường production hay staging.
- Lưu URL và phạm vi.
- Phân biệt kết quả kiểm tra với nhận định.
- Không sửa ảnh chụp hoặc log theo cách làm thay đổi ý nghĩa.
- Giới hạn quyền truy cập vào dữ liệu bảo mật.
- Lưu phiên bản remediation plan.

## 25. Báo cáo cho quản lý và khách hàng

Báo cáo cần cho biết trạng thái thật, phạm vi còn lại và rủi ro.

### Cấu trúc báo cáo

1. Tóm tắt sự cố.
2. Loại cảnh báo.
3. Phạm vi ảnh hưởng.
4. Nguyên nhân đã xác minh.
5. Hành động đã hoàn tất.
6. Hành động còn mở.
7. Kết quả kiểm tra.
8. Bằng chứng.
9. Trạng thái Request Review.
10. Rủi ro còn lại.
11. Kế hoạch phòng ngừa.
12. Người chịu trách nhiệm và mốc tiếp theo.

### Không báo cáo sai trạng thái

Phân biệt:

- Fix deployed.
- Fix technically verified.
- All affected scope reviewed.
- Request submitted.
- Review in progress.
- Review approved.
- Manual action/security issue removed.
- Organic performance recovering.

Không dùng từ “đã được Google gỡ phạt” khi mới gửi request.

## 26. KPI cho quy trình xử lý

Có thể theo dõi hiệu quả vận hành bằng các chỉ số sau.

| Nhóm | Chỉ số |
|---|---|
| Triage | Thời gian từ cảnh báo đến phân loại |
| Scope | Tỷ lệ URL/pattern đã xác định |
| Remediation | Tỷ lệ task hoàn tất |
| Coverage | Tỷ lệ phạm vi bị ảnh hưởng đã kiểm tra |
| Validation | Tỷ lệ fix được reviewer xác nhận |
| Security | Số lỗ hổng còn mở, số tài khoản lạ còn hoạt động |
| Evidence | Tỷ lệ hành động có bằng chứng trước/sau |
| Review | Thời gian từ fix hoàn tất đến gửi request |
| Outcome | Trạng thái review và quyết định cuối |
| Prevention | Số lỗi tái diễn và thời gian phát hiện |

Không dùng tỷ lệ request được chấp thuận làm KPI duy nhất vì kết quả phụ thuộc vào loại sự cố, phạm vi và đánh giá của Google.

## 27. Phòng ngừa tái diễn

Sau khi khắc phục, cần chuyển bài học thành kiểm soát vận hành.

### Kiểm soát nội dung

- Có tiêu chuẩn chất lượng trước xuất bản.
- Kiểm tra nguồn, tác giả và tính nguyên bản.
- Kiểm soát nội dung bên thứ ba.
- Kiểm tra trang được tạo hàng loạt.
- Theo dõi nội dung do người dùng tạo.
- Rà soát định kỳ các template.

### Kiểm soát liên kết

- Không mua link truyền ranking credit.
- Kiểm tra hợp đồng PR và tài trợ.
- Qualify paid links bằng thuộc tính phù hợp.
- Theo dõi nhà cung cấp SEO.
- Lưu hồ sơ outreach và link acquisition.
- Kiểm tra anchor text và pattern bất thường.

### Kiểm soát kỹ thuật và bảo mật

- Cập nhật CMS, plugin và dependency.
- Bật xác thực đa yếu tố khi phù hợp.
- Dùng quyền tối thiểu.
- Thu hồi tài khoản không còn sử dụng.
- Theo dõi file và cấu hình thay đổi.
- Backup và thử khôi phục.
- Giám sát URL mới, redirect và traffic bất thường.
- Thiết lập cảnh báo trong Search Console.

### Kiểm soát quản trị

- Chỉ định owner cho Search Console.
- Có người nhận thông báo.
- Lưu incident playbook.
- Định kỳ diễn tập quy trình.
- Review quyền truy cập.
- Có quy trình phê duyệt nội dung và deployment.

## 28. Các sai lầm thường gặp

- **Cho rằng mọi traffic drop là manual action:** gửi yêu cầu xem xét sai quy trình.
- **Không đọc toàn bộ thông báo:** bỏ sót phạm vi và hướng dẫn chi tiết.
- **Chỉ sửa URL mẫu:** các URL cùng template vẫn vi phạm.
- **Chỉ xử lý triệu chứng:** nguyên nhân gốc còn tồn tại.
- **Gửi request quá sớm:** chưa xác minh toàn bộ phạm vi.
- **Viết request chung chung:** không có ví dụ và kết quả kiểm tra.
- **Không lưu bằng chứng:** khó chứng minh hành động đã thực hiện.
- **Nhầm manual action với security issue:** gửi sai báo cáo.
- **Disavow toàn bộ backlink:** xử lý quá mức và có thể gây hại.
- **Mở trang malware trực tiếp:** tăng nguy cơ cho thiết bị kiểm tra.
- **Chỉ xóa trang bị hack:** không đóng lỗ hổng hoặc backdoor.
- **Chặn robots.txt trước khi cần Google xác minh:** crawler không thể kiểm tra nội dung hoặc chỉ thị cần thiết.
- **Gửi lại request khi đang chờ:** không tuân thủ quy trình review.
- **Hứa traffic phục hồi ngay:** nhầm quyết định review với kết quả xếp hạng.
- **Không sửa quy trình nội bộ:** lỗi tái diễn sau vài tuần hoặc tháng.
- **Không phân biệt request submitted và approved:** báo cáo sai tiến độ.

## 29. Checklist nghiệm thu trước khi Request Review

### Phân loại và phạm vi

- Đã xác định đúng Manual Actions hoặc Security Issues.
- Đã đọc đầy đủ thông báo.
- Đã ghi nhận issue type.
- Đã xác định phạm vi URL.
- Đã kiểm tra các URL cùng pattern.
- Đã xác định nguyên nhân gốc.

### Khắc phục

- Đã dừng hành vi vi phạm.
- Đã xử lý toàn bộ phạm vi.
- Đã sửa template hoặc quy trình tạo lỗi.
- Đã xử lý nguyên nhân gốc.
- Đã cập nhật quy trình phòng ngừa.
- Không còn task bắt buộc đang mở.

### Xác minh

- Đã kiểm tra URL mẫu.
- Đã kiểm tra URL tương tự.
- Đã crawl hoặc test toàn phạm vi.
- Nội dung và response phù hợp.
- Google có thể truy cập trang cần đánh giá.
- Không có noindex hoặc robots block ngoài ý muốn.
- Không còn malware, redirect hoặc link vi phạm trong phạm vi.
- Có reviewer độc lập xác nhận.

### Bằng chứng

- Có thông báo gốc.
- Có remediation plan.
- Có log trước/sau.
- Có ví dụ URL đã sửa.
- Có tài liệu gỡ link nếu liên quan.
- Có kết quả kiểm thử.
- Có bằng chứng ngăn tái diễn.
- Không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.

### Gửi và theo dõi

- Đã chọn đúng báo cáo.
- Request mô tả đúng vấn đề.
- Request nêu hành động và kết quả.
- Có xác nhận gửi.
- Có owner theo dõi.
- Không gửi lặp khi request đang chờ.
- Có kế hoạch nếu review chưa được chấp thuận.

## 30. Quy trình tổng thể

~~~mermaid
flowchart TD
    A["Nhận thông báo hoặc phát hiện sự cố"] --> B["Kiểm tra Search Console và bằng chứng"]
    B --> C{"Loại sự cố?"}
    C -->|Manual action| D["Đọc loại vi phạm và phạm vi URL"]
    C -->|Security issue| E["Ưu tiên bảo vệ người dùng và điều tra"]
    C -->|Không có cảnh báo| F["Điều tra thuật toán, crawl, index và kỹ thuật"]
    D --> G["Lập remediation plan và owner"]
    E --> G
    F --> H["Sửa nguyên nhân phù hợp, không gửi manual review"]
    G --> I["Khắc phục toàn bộ phạm vi và nguyên nhân gốc"]
    I --> J["Kiểm thử độc lập và lưu bằng chứng"]
    J --> K{"Đã xử lý hết và xác minh đạt?"}
    K -->|Chưa| I
    K -->|Đạt| L{"Có quy trình Request Review?"}
    L -->|Manual action| M["Gửi trong Manual Actions report"]
    L -->|Security issue| N["Gửi trong Security Issues report"]
    M --> O["Theo dõi quyết định"]
    N --> O
    O --> P{"Được chấp thuận?"}
    P -->|Có| Q["Theo dõi Search và duy trì kiểm soát"]
    P -->|Chưa| R["Đọc phản hồi, bổ sung khắc phục và bằng chứng"]
    R --> I
~~~

## 31. Nguồn tham khảo chính thức

- Google Search Central – [Spam policies for Google web search](https://developers.google.com/search/docs/essentials/spam-policies): các nhóm vi phạm chính sách và cách Google xử lý spam.
- Google Search Console Help – [Manual actions report](https://support.google.com/webmasters/answer/9044175): phạm vi manual action, cách sửa và gửi Request Review.
- Google Search Console Help – [Security issues report](https://support.google.com/webmasters/answer/9044101): hacked content, malware, phishing, quy trình làm sạch và security review.
- Google Search Console Help – [Reconsideration requests](https://support.google.com/webmasters/answer/35843): mục đích của reconsideration request sau khi sửa manual action hoặc security issue.
- Google Search Console Help – [Disavow links to your site](https://support.google.com/webmasters/answer/2648487): điều kiện và cách dùng công cụ Disavow.
- Google Search Central – [Submit feedback about ranking changes](https://developers.google.com/search/docs/ranking/submit-feedback): cách phân biệt thay đổi thứ hạng và quy trình phản hồi phù hợp.

## Kết luận

Xử lý vi phạm chính sách tìm kiếm cần bắt đầu bằng việc phân loại đúng manual action, security issue, thay đổi tự động hoặc lỗi kỹ thuật. Đọc thông báo, xác định phạm vi, tìm nguyên nhân gốc và lập remediation plan có owner, deadline cùng bằng chứng rõ ràng.

Chỉ gửi reconsideration request hoặc security review khi Search Console có đúng quy trình và toàn bộ vấn đề trong phạm vi đã được khắc phục, kiểm tra độc lập. Một yêu cầu tốt giải thích vấn đề, hành động đã thực hiện và kết quả có thể xác minh. Sau khi gửi, theo dõi quyết định và không gửi lặp khi request còn đang xử lý.

Việc được chấp thuận không bảo đảm traffic hoặc thứ hạng phục hồi ngay. Tiếp tục theo dõi crawl, index, hiệu suất và các kiểm soát phòng ngừa để bảo đảm vấn đề không tái diễn.
