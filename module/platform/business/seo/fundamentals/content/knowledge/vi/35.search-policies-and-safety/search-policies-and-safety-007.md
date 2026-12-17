## Phân tích cảnh báo bảo mật và thông báo trong công cụ quản trị

Thông báo trong Google Search Console giúp chủ website nhận biết sự kiện có thể ảnh hưởng đến khả năng xuất hiện trên Google Search, độ an toàn của người truy cập hoặc quyền quản lý tài sản. Một thông báo có thể chỉ là cập nhật về lập chỉ mục, thay đổi quyền truy cập hay một báo cáo mới; nhưng cũng có thể là cảnh báo website bị xâm nhập, phân phối phần mềm độc hại, lừa đảo người dùng hoặc vi phạm chính sách spam.

SEO cần biết đọc đúng loại thông báo, xác minh tài sản và phạm vi ảnh hưởng, phân biệt vấn đề bảo mật với Manual Action, phối hợp với đội kỹ thuật và ghi nhận bằng chứng xử lý. Nếu nhầm một cảnh báo bảo mật thành lỗi SEO thông thường, website có thể tiếp tục gây hại cho người dùng. Nếu nhầm biến động traffic hoặc một email giả mạo thành cảnh báo chính thức, đội ngũ có thể thực hiện thay đổi không cần thiết hoặc để lộ quyền truy cập.

Bài học này hướng dẫn cách đọc Message panel và email notification, phân tích Security Issues report, nhận diện hacked content, malware, unwanted software và social engineering, phân biệt Security Issues với Manual Actions và thông báo lập chỉ mục, đánh giá URL mẫu, tổ chức quy trình ứng phó, phối hợp làm sạch website, kiểm thử và gửi Request Review. Nội dung cũng trình bày cách cấu hình người nhận thông báo, lưu hồ sơ sự cố, xây dựng checklist giám sát và phòng ngừa để SEO, quản trị website và bảo mật cùng sử dụng một quy trình thống nhất.

## 1. Vì sao SEO phải theo dõi cảnh báo bảo mật?

Website có thể vẫn hoạt động bình thường với quản trị viên nhưng hiển thị nội dung lạ cho Googlebot hoặc một nhóm khách truy cập. Kẻ tấn công có thể thêm trang spam, chèn JavaScript, tạo chuyển hướng, giả giao diện đăng nhập hoặc phân phối tệp tải xuống nguy hiểm. Một số thay đổi chỉ xuất hiện khi người dùng đến từ Google Search, dùng thiết bị cụ thể hoặc truy cập qua một referrer nhất định.

Hệ quả có thể gồm:

- Người dùng nhìn thấy cảnh báo nguy hiểm trong Google Search hoặc trình duyệt.
- Trang bị ẩn khỏi kết quả tìm kiếm hoặc bị hạn chế hiển thị.
- Khách truy cập bị dẫn đến trang lừa đảo hoặc tải phần mềm không mong muốn.
- Thương hiệu mất niềm tin và bộ phận hỗ trợ phải xử lý khiếu nại.
- Nội dung SEO bị thay đổi, mất quyền kiểm soát hoặc bị chèn liên kết spam.
- Dữ liệu, tài khoản quản trị và thông tin khách hàng có nguy cơ bị lộ.
- Đội SEO mất thời gian phân tích traffic mà không nhận ra nguyên nhân là sự cố bảo mật.

SEO không nhất thiết trực tiếp sửa mã máy chủ, nhưng cần phát hiện tín hiệu, đánh giá phạm vi, thông báo đúng người, theo dõi tiến độ và xác minh kết quả trên Search Console.

## 2. Phân biệt thông báo, cảnh báo và sự cố

Các từ này thường bị dùng thay thế nhau trong trao đổi nội bộ, nhưng nên được phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Notification | Thông tin hệ thống gửi về một sự kiện hoặc thay đổi | Có vấn đề lập chỉ mục mới |
| Alert/warning | Thông báo cần chú ý hoặc hành động | Security issue được phát hiện |
| Security issue | Tình trạng nội dung hoặc hành vi có thể gây hại cho người dùng | Malware, phishing, hacked content |
| Manual action | Biện pháp thủ công của Google do vi phạm chính sách Search | Unnatural links |
| Indexing issue | Vấn đề Google không thể crawl, index hoặc phục vụ trang như dự kiến | Server error, noindex ngoài ý muốn |
| Incident | Sự kiện vận hành được đội ngũ xác nhận và đang xử lý | Website bị chiếm quyền quản trị |

Một notification không tự động đồng nghĩa có sự cố. Cần đọc nội dung, kiểm tra tài sản liên quan và đối chiếu báo cáo gốc trước khi phân loại.

## 3. Các nơi nhận thông báo trong Search Console

Search Console cung cấp nhiều nơi để xem thông tin:

- **Message panel:** bảng thông báo trong giao diện Search Console.
- **Email:** thông báo được gửi đến địa chỉ của người dùng theo tùy chọn email.
- **Overview/dashboard:** một số trạng thái quan trọng có thể được hiển thị ở trang tổng quan tài sản.
- **Report cụ thể:** Security Issues, Manual Actions, Page indexing hoặc báo cáo liên quan cung cấp chi tiết.

Không nên chỉ dựa vào email hoặc ảnh chụp màn hình do người khác chuyển tiếp. Mở Search Console bằng tài khoản có quyền truy cập, chọn đúng property rồi kiểm tra thông báo và báo cáo nguồn.

## 4. Message panel: thông báo thuộc property và thông báo người dùng

Message panel có thể hiển thị hai nhóm:

| Loại message | Đối tượng nhận | Ví dụ |
|---|---|---|
| Property message | Những người dùng phù hợp của property | Cảnh báo vấn đề lập chỉ mục hoặc bảo mật |
| User message | Một người dùng cụ thể | Thay đổi quyền truy cập hoặc trạng thái tài khoản |

Lịch sử property message được lưu trong panel khi property có verified owner. Panel có thể hiển thị thông báo của property trong khoảng thời gian lịch sử được Google hỗ trợ, kể cả khi người xem chưa có quyền trên property vào thời điểm thông báo được gửi. Một message chỉ hiển thị với người có quyền phù hợp. Panel có giới hạn số lượng message lưu trữ; vì vậy, với sự cố quan trọng, đội ngũ nên lưu mã message, thời gian, ảnh chụp hoặc bản ghi nội bộ theo chính sách.

### 4.1. Cách đọc một message

Khi mở message, ghi lại:

- Property hoặc tài sản được nhắc đến.
- Loại message và tiêu đề.
- Thời điểm phát hành.
- Báo cáo hoặc đường dẫn chi tiết.
- Mô tả vấn đề và phạm vi được nêu.
- Hành động Google yêu cầu hoặc khuyến nghị.
- Người phụ trách nội bộ và thời điểm xử lý tiếp theo.

Đọc kỹ xem message gửi cho property hay cho tài khoản người dùng. Thay đổi quyền của một cá nhân không nhất thiết là vấn đề của toàn bộ website; ngược lại, một property message có thể liên quan đến nhiều người quản trị.

## 5. Email preferences và nguy cơ bỏ lỡ cảnh báo

Người dùng có thể quản lý loại email Search Console muốn nhận tại User settings, mục Email preferences. Tùy chọn này được thiết lập ở cấp người dùng và áp dụng cho các property của tài khoản đó, không phải một cấu hình riêng cho từng website.

Các điểm quan trọng:

- Có thể bật hoặc tắt email theo loại message.
- Có thể tắt toàn bộ email notification.
- Khi tắt email, message vẫn xuất hiện trong Message panel.
- Tùy chọn email của một người không bảo đảm người quản trị khác cũng nhận hoặc không nhận cùng thông báo.
- Nếu người dùng unsubscribe một loại message, có thể quản lý lại trạng thái trong Email preferences.

Với website quan trọng, cần có nhiều người chịu trách nhiệm giám sát hợp lý. Không để một tài khoản cá nhân duy nhất nhận mọi cảnh báo rồi nghỉ việc hoặc mất quyền truy cập mà không có bàn giao.

### 5.1. Kiểm tra khi không nhận được email

Nếu đội ngũ cho biết không thấy email:

1. Mở Message panel của đúng property.
2. Kiểm tra Email preferences của tài khoản nhận.
3. Kiểm tra thư rác, bộ lọc, rule chuyển tiếp và địa chỉ nhận.
4. Kiểm tra người dùng còn quyền phù hợp trên property không.
5. Xác nhận có thông báo thực sự được tạo hay không.

Không kết luận Google không gửi cảnh báo chỉ vì một cá nhân không thấy email trong hộp thư.

## 6. Xác minh tính xác thực của email cảnh báo

Email giả mạo có thể bắt chước thông báo Search Console để dụ người nhận đăng nhập hoặc cấp quyền. Khi nhận email bất ngờ:

- Không nhấp ngay vào liên kết đăng nhập trong email.
- Mở Search Console từ bookmark hoặc địa chỉ quen thuộc.
- Chọn property đúng và kiểm tra Message panel.
- Đối chiếu domain người gửi và nội dung với thông báo trong tài khoản.
- Không gửi mật khẩu, mã xác minh hoặc thông tin khôi phục qua email.
- Không cấp quyền owner cho người lạ chỉ vì email nói website đang nguy hiểm.
- Chuyển email nghi giả mạo cho bộ phận bảo mật theo quy trình nội bộ.

Nếu message xuất hiện trong Search Console nhưng email có dấu hiệu lạ, vẫn xử lý cảnh báo qua báo cáo chính thức; đồng thời điều tra email như một sự kiện riêng.

## 7. Security Issues report là gì?

Security Issues report hiển thị các phát hiện của Google khi hệ thống đánh giá website đã bị xâm nhập hoặc có hành vi có thể gây hại cho khách truy cập hay thiết bị của họ. Các trang bị ảnh hưởng có thể xuất hiện cảnh báo trong kết quả tìm kiếm hoặc trang cảnh báo xen giữa của trình duyệt.

Báo cáo tập trung vào ba nhóm lớn:

1. Hacked content.
2. Malware và unwanted software.
3. Social engineering.

Nếu không có vấn đề được phát hiện, báo cáo hiển thị trạng thái sạch, thường kèm dấu kiểm xanh. Trạng thái này có nghĩa Google hiện không ghi nhận security issue trong báo cáo; nó không thay thế việc giám sát bảo mật, vá lỗ hổng và kiểm tra log của website.

## 8. Hacked content: nội dung được thêm trái phép

Hacked content là nội dung được đặt lên website mà chủ sở hữu không cho phép, thường do lỗ hổng trong CMS, plugin, tài khoản hoặc cấu hình máy chủ.

Các hình thức thường gặp:

- **Code injection:** mã độc được chèn vào HTML, template, JavaScript hoặc iframe.
- **Page injection:** kẻ tấn công tạo URL mới chứa nội dung spam hoặc lừa đảo.
- **Content injection:** thêm từ khóa, liên kết ẩn hoặc đoạn văn không liên quan vào trang có sẵn.
- **URL injection:** tạo hàng loạt URL mới mà chủ website không biết.
- **Malicious redirect:** chuyển một số khách truy cập đến trang độc hại.
- **Cloaking:** chỉ hiển thị nội dung độc hại cho một nhóm user agent, referrer, thiết bị hoặc crawler.

Website có thể không có dấu hiệu rõ trên trang chủ. Trang bị chèn có thể nằm sâu trong thư mục, chỉ xuất hiện qua Google Search hoặc chỉ được trả về khi có điều kiện nhất định.

### 8.1. Dấu hiệu nhận biết hacked content

- URL lạ xuất hiện trong kết quả tìm kiếm.
- Trang có từ khóa không thuộc lĩnh vực website.
- Trang cũ có liên kết ẩn hoặc đoạn văn không do đội nội dung tạo.
- Người dùng bị chuyển đến domain lạ.
- Có file hoặc tài khoản quản trị mới không rõ nguồn.
- Log ghi nhận thay đổi tệp hoặc yêu cầu bất thường.
- Search Console liệt kê các URL mà đội ngũ không tạo.

Một dấu hiệu riêng lẻ chưa đủ xác định nguyên nhân. Cần đối chiếu thời điểm, quyền truy cập, mã nguồn, log và bản sao lưu.

## 9. Malware và unwanted software

Malware là phần mềm được thiết kế để gây hại cho thiết bị, phần mềm hoặc người dùng. Unwanted software có thể thực hiện hành vi gây hiểu lầm, bất ngờ hoặc bất lợi cho người dùng, dù không phải mọi trường hợp đều giống virus truyền thống.

Website có thể:

- Lưu trữ tệp độc hại để người dùng tải xuống.
- Tải script hoặc iframe từ nguồn độc hại.
- Chạy mã gây chuyển hướng hoặc hành vi không mong muốn.
- Phân phối phần mềm giả dạng bản cập nhật hoặc tiện ích cần thiết.
- Bị lợi dụng để lưu trữ tệp do kẻ tấn công tải lên.

Malware có thể do hacker cài đặt hoặc do chính chủ website đưa lên mà không hiểu rõ hành vi của phần mềm. Vì vậy, cần kiểm tra cả mã do bên thứ ba cung cấp, quảng cáo, tiện ích, tệp tải xuống và các tích hợp đang hoạt động.

## 10. Social engineering: lừa người dùng thực hiện hành động nguy hiểm

Social engineering là nội dung hoặc giao diện đánh lừa khách truy cập để họ thực hiện hành động có rủi ro, chẳng hạn:

- Nhập mật khẩu hoặc thông tin thanh toán vào trang giả.
- Tải phần mềm không mong muốn.
- Gọi số hỗ trợ kỹ thuật giả.
- Tin rằng trình duyệt hoặc hệ điều hành cần cập nhật thông qua một popup giả.
- Nhầm quảng cáo với nút điều khiển hoặc thành phần giao diện của website.

Một website hợp pháp vẫn có thể bị gắn cờ nếu quảng cáo, ảnh, iframe hoặc tài nguyên bên thứ ba nhúng vào trang hiển thị nội dung lừa đảo. Vì thế, không nên chỉ kiểm tra mã nguồn do đội nội bộ viết.

### 10.1. Dịch vụ bên thứ ba

Nếu website dùng một dịch vụ bên thứ ba để xử lý thanh toán, quyên góp, đăng nhập hoặc đặt lịch, người dùng cần hiểu ai đang vận hành trang và mối quan hệ giữa hai bên.

Thực hành:

- Hiển thị thương hiệu của bên thứ ba rõ ràng trên trang do họ vận hành.
- Nêu rõ dịch vụ được cung cấp thay mặt tổ chức nào.
- Có liên kết giải thích mối quan hệ khi cần.
- Không làm trang bên thứ ba trông như trang đăng nhập chính thức của website nếu không phải vậy.

Người dùng cần nhận biết họ đang ở website nào và ai chịu trách nhiệm cho biểu mẫu hoặc giao dịch.

## 11. Các loại phát hiện trong Security Issues report

Tên issue có thể thay đổi theo loại sự cố và giao diện hiện hành. Các nhóm được Google mô tả có thể bao gồm:

| Nhóm phát hiện | Ví dụ nội dung | Việc cần kiểm tra |
|---|---|---|
| Hacked: Malware | Trang bị nhiễm hoặc lưu trữ malware | Tệp, script, iframe, máy chủ và bản sao lưu |
| Hacked: Code injection | Mã độc được chèn vào trang hoặc cấu hình | Template, file, redirect, tài nguyên ngoài |
| Hacked: Content injection | Spam text hoặc link được thêm vào trang | Nội dung, cơ sở dữ liệu, plugin và quyền ghi |
| Hacked: URL injection | URL mới được tạo trái phép | Router, CMS, database và file tạo trang |
| Deceptive pages | Trang giả mạo hoặc lừa người dùng | Nội dung, form, login, popup và redirect |
| Deceptive embedded resources | Quảng cáo hoặc tài nguyên nhúng gây lừa đảo | Ad network, widget, iframe và script bên thứ ba |
| Harmful downloads | Tệp tải xuống bị đánh giá nguy hiểm | Tệp, nguồn phát hành và quy trình phân phối |
| Links to harmful downloads | Liên kết dẫn đến tải xuống nguy hiểm | Liên kết ngoài và nội dung do người dùng tạo |
| Possible phishing | Trang có dấu hiệu giả mạo đăng nhập | Form, thương hiệu, hostname và luồng xác thực |

Báo cáo có thể phân loại issue thành error hoặc warning. Hãy đọc mô tả cụ thể của issue trong property thay vì tự suy ra mức độ chỉ từ tên.

## 12. Phân biệt Security Issues với Manual Actions

Hai báo cáo có thể cùng liên quan đến nội dung website nhưng trả lời hai câu hỏi khác nhau:

| Tiêu chí | Security Issues | Manual Actions |
|---|---|---|
| Mục tiêu | Bảo vệ người dùng và thiết bị | Bảo vệ chất lượng kết quả tìm kiếm |
| Nguyên nhân | Website bị hack hoặc có hành vi nguy hiểm | Người đánh giá của Google xác định vi phạm chính sách Search |
| Ví dụ | Malware, phishing, hacked pages | Unnatural links, cloaking, spam content |
| Hệ quả có thể có | Cảnh báo, chặn truy cập, hạn chế hiển thị | Trang hoặc website giảm thứ hạng hay bị loại khỏi kết quả |
| Nơi kiểm tra | Security Issues report | Manual Actions report |
| Hành động | Làm sạch, bảo vệ website, Request Review | Sửa vi phạm spam, Request Review |

Security issue không đồng nghĩa manual action. Manual action cũng không nhất thiết có nghĩa website bị hack hoặc đang phát tán malware. Có thể tồn tại đồng thời cả hai, vì vậy cần kiểm tra riêng từng báo cáo.

## 13. Phân biệt cảnh báo bảo mật với thông báo lập chỉ mục

Search Console có thể gửi thông báo về vấn đề lập chỉ mục, hiệu suất, dữ liệu có cấu trúc hoặc thay đổi quyền truy cập. Một thông báo về lỗi server không tự động chứng minh website bị xâm nhập.

| Thông báo | Câu hỏi cần trả lời |
|---|---|
| New indexing issue | URL nào bị ảnh hưởng và nguyên nhân crawl/index là gì? |
| Security issue | Có nội dung hoặc hành vi gây hại không? |
| Manual action | Chính sách Search nào bị vi phạm và phạm vi ra sao? |
| User permission | Quyền truy cập nào vừa thay đổi, có được ủy quyền không? |
| Performance change | Traffic thay đổi do nhu cầu, thứ hạng, kỹ thuật hay sự cố khác? |

Đừng dùng Request Review của Security Issues cho lỗi lập chỉ mục thông thường. Cũng không gửi yêu cầu xem xét Manual Action nếu báo cáo Manual Actions không có hành động nào.

## 14. Đọc phạm vi ảnh hưởng trong báo cáo

Khi mở một issue, mở rộng phần mô tả để xem:

- Loại phát hiện.
- Ngày Google phát hiện lần đầu.
- Mô tả ngắn và hướng dẫn chi tiết.
- Các URL mẫu bị ảnh hưởng nếu có.
- Hành động cần thực hiện.

URL mẫu không phải danh sách đầy đủ. Google có thể chỉ hiển thị một phần URL hoặc không tạo được URL mẫu. Không có URL mẫu không có nghĩa website không có trang bị ảnh hưởng.

### 14.1. Không chỉ sửa URL mẫu

URL mẫu giúp tìm ra dạng lỗi và đường dẫn liên quan. Sau khi xác định nguyên nhân, cần tìm tất cả trang, template, thư mục, plugin hoặc tài nguyên bị tác động. Google yêu cầu khắc phục toàn bộ phạm vi được báo cáo; sửa vài URL mẫu không bảo đảm vấn đề đã được giải quyết.

### 14.2. Ghi phạm vi nội bộ

Lập bảng:

| Trường | Nội dung |
|---|---|
| Issue ID | Mã issue hoặc mã tham chiếu nội bộ |
| Issue type | Hacked content, malware, social engineering |
| First detected | Ngày phát hiện trong Search Console |
| Sample URLs | URL mẫu Google cung cấp |
| Affected patterns | Template, thư mục, loại trang hoặc thành phần liên quan |
| Owner | Người xử lý kỹ thuật/bảo mật |
| Status | New, investigating, contained, fixed, review requested, resolved |
| Evidence | Log, ảnh chụp, hash, commit hoặc ticket liên quan |

## 15. Quy trình xác minh trước khi sửa

Khi nhận cảnh báo:

1. Mở Search Console bằng tài khoản đáng tin cậy.
2. Chọn đúng property và xác minh hostname/protocol.
3. Đọc Security Issues report và message liên quan.
4. Ghi loại issue, thời gian phát hiện và URL mẫu.
5. Kiểm tra Manual Actions report riêng biệt.
6. Xác minh quyền owner và user mới được thêm.
7. Ghi nhận thông tin với đội bảo mật hoặc hosting.
8. Xác định mức độ khẩn cấp và người điều phối.

Không xóa nội dung hoặc thay đổi cấu hình ngay khi chưa ghi lại bằng chứng cần thiết. Với sự cố nghiêm trọng, đội bảo mật có thể cần giữ log, bản sao dữ liệu và dấu vết truy cập để điều tra nguyên nhân.

## 16. Kiểm tra an toàn khi trang có thể bị nhiễm

Không nên mở trực tiếp một URL nghi chứa malware trên máy tính làm việc thông thường chỉ để xem có cảnh báo hay không. Trang bị nhiễm có thể khai thác lỗ hổng trình duyệt hoặc tải tài nguyên nguy hiểm; kẻ tấn công cũng có thể ẩn nội dung với chủ website.

Các cách kiểm tra an toàn hơn:

- Dùng URL Inspection để xem cách Google tải và hiển thị trang.
- Nhờ đội bảo mật hoặc kỹ thuật kiểm tra trong môi trường cách ly.
- Dùng công cụ HTTP request và log phân tích theo quy trình an toàn.
- So sánh phản hồi ở các user agent, referrer hoặc thiết bị khi cần điều tra cloaking.
- Kiểm tra cả desktop và mobile vì nội dung nhúng có thể khác nhau.

Nếu đội ngũ không có năng lực điều tra mã độc hoặc máy chủ, hãy nhờ nhà cung cấp hosting hoặc chuyên gia xử lý sự cố. SEO không nên tự chạy thử tệp độc hại trên máy cá nhân.

## 17. Tìm nội dung lạ bằng tìm kiếm giới hạn site

Toán tử site: có thể giúp phát hiện URL đã được Google biết đến:

    site:example.com

Có thể kết hợp từ khóa không thuộc lĩnh vực website:

    site:example.com pharmacy
    site:example.com loans
    site:example.com casino

Đây là phương pháp rà soát bổ sung, không phải kiểm tra bảo mật toàn diện. Kết quả tìm kiếm có thể không đầy đủ, chậm cập nhật hoặc không hiển thị nội dung đã bị ẩn. Cần đối chiếu với Security Issues report, sitemap, CMS, database và log.

## 18. Xác định nguyên nhân và điểm xâm nhập

Khi đã xác nhận nội dung trái phép, phối hợp với đội kỹ thuật để điều tra:

- Tài khoản quản trị bị chiếm quyền.
- Mật khẩu yếu hoặc dùng lại.
- Plugin, theme, CMS hoặc thư viện chưa vá.
- Quyền ghi thư mục quá rộng.
- Máy chủ hoặc bảng điều khiển hosting bị lộ.
- Script, quảng cáo hoặc widget bên thứ ba bị xâm phạm.
- Tài khoản FTP/SFTP hoặc khóa truy cập bị lộ.
- Endpoint upload hoặc form có lỗ hổng.
- Quyền truy cập của nhân viên hoặc agency cũ chưa bị thu hồi.

Không chỉ xóa trang spam. Nếu điểm xâm nhập vẫn còn, nội dung độc hại có thể xuất hiện trở lại sau khi dọn dẹp.

## 19. Ứng phó sự cố: phân vai và ưu tiên

Một quy trình ứng phó nên có:

| Vai trò | Trách nhiệm |
|---|---|
| Incident lead | Điều phối, quyết định mức độ và cập nhật trạng thái |
| Security/IT | Điều tra, cô lập, làm sạch và khắc phục lỗ hổng |
| Hosting/platform | Hỗ trợ log, bản sao lưu, cấu hình và hạ tầng |
| SEO | Ghi nhận URL, báo cáo Google, theo dõi crawl/index và review |
| Content | Xác minh nội dung hợp lệ, khôi phục bản chính xác |
| Legal/communications | Đánh giá nghĩa vụ thông báo và trao đổi với khách hàng khi cần |

Nếu website đang gây hại cho người dùng, ưu tiên giảm rủi ro trước khi tối ưu SEO. Có thể cần tạm ngưng website hoặc cô lập thành phần bị ảnh hưởng theo quyết định của đội bảo mật.

## 20. Cô lập và bảo toàn bằng chứng

Trước hoặc trong quá trình làm sạch, đội kỹ thuật có thể cần:

- Chụp snapshot hoặc tạo bản sao phục vụ điều tra.
- Lưu log máy chủ, CDN, WAF, CMS và xác thực.
- Ghi thời điểm phát hiện và thời điểm thay đổi.
- Lưu danh sách URL, file, tài khoản và thành phần liên quan.
- Hạn chế quyền truy cập bị nghi ngờ.
- Cô lập hệ thống bị ảnh hưởng khi cần.
- Ghi lại thao tác khắc phục và người thực hiện.

Không lưu bản sao chứa mã độc ở nơi nhân viên vô tình mở hoặc chạy. Tuân thủ quy trình bảo mật nội bộ khi xử lý dữ liệu và bằng chứng.

## 21. Làm sạch hacked content

Tùy loại xâm nhập, đội kỹ thuật có thể:

- Khôi phục file từ bản sao lưu sạch đã xác minh.
- Gỡ nội dung, URL, link hoặc script được chèn trái phép.
- Loại bỏ mã tạo URL spam hoặc chuyển hướng.
- Sửa template và thành phần CMS bị sửa đổi.
- Kiểm tra database và nội dung lưu trong CMS.
- Thu hồi tài khoản, token hoặc khóa bị lộ.
- Vá lỗ hổng và cập nhật phần mềm.
- Kiểm tra các thư mục, subdomain và môi trường khác dùng chung thông tin xác thực.

Khôi phục bản sao lưu cần bảo đảm bản sao thực sự sạch và không đưa lỗ hổng cũ trở lại. Chỉ xóa các URL mẫu trong Search Console mà không xử lý cơ chế tạo chúng sẽ không giải quyết nguyên nhân.

## 22. Xử lý code injection và redirect độc hại

Code injection có thể nằm trong HTML, file template, JavaScript, PHP, cấu hình server hoặc tài nguyên bên ngoài. Redirect có thể phụ thuộc vào:

- Referrer từ Google Search.
- User agent hoặc loại thiết bị.
- Cookie hoặc trạng thái đăng nhập.
- URL parameter.
- Vị trí địa lý hoặc thời điểm.

Vì vậy, kiểm tra trang chỉ bằng một lần mở trình duyệt có thể bỏ sót vấn đề. Đội kỹ thuật cần so sánh mã nguồn, response headers, redirect chain, template và log. Khi đã xác định thành phần bị sửa, loại bỏ mã trái phép và sửa điểm xâm nhập để ngăn tái diễn.

## 23. Xử lý content injection và URL injection

Content injection thường thêm spam text, liên kết ẩn hoặc nội dung không liên quan vào trang hiện có. URL injection tạo các trang mới mà đội nội dung không hề xuất bản.

Các bước kiểm tra:

1. So sánh nội dung trang với bản hợp lệ hoặc lịch sử phiên bản.
2. Kiểm tra CMS/database để tìm nội dung được tạo bất thường.
3. Tìm URL lạ trong sitemap, log và kết quả site:.
4. Xác định cơ chế tự sinh trang hoặc tài khoản đã tạo chúng.
5. Xóa nội dung và file trái phép sau khi bảo toàn bằng chứng.
6. Sửa quyền ghi, plugin hoặc endpoint bị khai thác.
7. Đảm bảo URL không còn nội dung độc hại và trả trạng thái phù hợp.

Nếu trang không còn tồn tại và không có nội dung hợp lệ thay thế, đội kỹ thuật có thể trả 404 hoặc 410 phù hợp. Không chuyển tất cả URL spam về trang chủ chỉ để tránh lỗi 404.

## 24. Xử lý malware và tệp tải xuống

Kiểm tra tất cả tệp có thể tải xuống và thành phần nhúng:

- Xác minh nguồn phát hành và người sở hữu tệp.
- Quét tệp bằng công cụ bảo mật phù hợp.
- Kiểm tra checksum hoặc chữ ký khi nhà phát hành cung cấp.
- Gỡ tệp trái phép hoặc không còn cần thiết.
- Kiểm tra script, iframe và tài nguyên bên thứ ba.
- Xem xét các trang liên kết đến domain phân phối malware.
- Xác minh quy trình upload và quyền lưu trữ tệp.

Một kết quả quét sạch từ một công cụ không bảo đảm tệp an toàn tuyệt đối. Google Safe Browsing áp dụng quy trình đánh giá riêng. Nếu website phân phối phần mềm hợp pháp, cần cung cấp thông tin nguồn gốc và bảo đảm trải nghiệm tải xuống minh bạch.

## 25. Xử lý social engineering và tài nguyên bên thứ ba

Khi issue liên quan đến deceptive content:

- Kiểm tra form đăng nhập, thanh toán, quyên góp và popup.
- Kiểm tra quảng cáo được phân phối luân phiên.
- Kiểm tra iframe, ảnh, widget và script nhúng.
- Kiểm tra trang trên desktop và mobile.
- Xác minh thương hiệu và chủ thể vận hành dịch vụ bên thứ ba.
- Gỡ quảng cáo hoặc tài nguyên gây lừa đảo.
- Làm rõ quan hệ giữa website chính và nhà cung cấp dịch vụ.

Một mạng quảng cáo có thể hiển thị quảng cáo khác nhau theo thiết bị hoặc thời điểm. Do đó, việc không nhìn thấy quảng cáo xấu trong một lần kiểm tra không chứng minh thành phần đã sạch. Cần phối hợp với nhà cung cấp và kiểm tra nhiều mẫu phù hợp.

## 26. Khóa lại quyền truy cập và phòng ngừa tái xâm nhập

Sau khi làm sạch nội dung, xử lý nguyên nhân:

- Đổi mật khẩu tài khoản quản trị và tài khoản liên quan.
- Bật xác thực nhiều yếu tố nếu nền tảng hỗ trợ.
- Thu hồi session, token, API key và khóa bị lộ.
- Xóa tài khoản lạ và tài khoản không còn cần thiết.
- Cập nhật CMS, plugin, theme, thư viện và hệ điều hành.
- Rà soát quyền file và thư mục.
- Giới hạn quyền theo vai trò và nguyên tắc tối thiểu.
- Bảo vệ khu vực quản trị và endpoint upload.
- Kiểm tra máy tính quản trị và tài khoản email liên quan.
- Xác minh hosting đã vá các thành phần hạ tầng.

Không dùng chung một mật khẩu giữa Search Console, hosting, CMS và email. Search Console owner access cần được quản lý như quyền nhạy cảm vì người có quyền cao có thể ảnh hưởng đến tài sản tìm kiếm.

## 27. Kiểm thử sau khi làm sạch

Trước khi yêu cầu Google xem xét:

- Kiểm tra toàn bộ URL mẫu trong báo cáo.
- Tìm các URL cùng pattern hoặc cùng template.
- Kiểm tra trang đích bằng URL Inspection.
- Xem nội dung trên mobile và desktop.
- Kiểm tra redirect và tài nguyên bên thứ ba.
- Kiểm tra mã nguồn và database theo phạm vi điều tra.
- Xác nhận các trang hợp lệ vẫn hoạt động.
- Kiểm tra không còn tài khoản hoặc file trái phép.
- Xác nhận lỗ hổng gốc đã được xử lý.
- Chạy lại các kiểm tra bảo mật nội bộ.

Không gửi Request Review chỉ vì trang chủ mở được hoặc cảnh báo tạm thời biến mất trong trình duyệt.

## 28. Request Review cho Security Issues

Khi mọi issue đã được xử lý trên toàn bộ phạm vi bị ảnh hưởng và đã kiểm thử, mở Security Issues report rồi chọn Request Review.

Một yêu cầu xem xét tốt cần:

1. Nêu rõ loại vấn đề và phạm vi đã phát hiện.
2. Mô tả các bước làm sạch cụ thể.
3. Nêu cách khắc phục nguyên nhân gốc.
4. Mô tả kết quả kiểm tra sau sửa.
5. Cung cấp ví dụ hoặc bằng chứng có liên quan.

Ví dụ nội dung giải trình:

    Issue: Hacked content / URL injection.
    Scope: Removed unauthorized URLs and the code path that generated them.
    Root cause: Updated the vulnerable CMS extension and restricted write permissions.
    Validation: Checked reported sample URLs, searched for related URL patterns,
    reviewed server logs, and confirmed that legitimate pages remain accessible.

Đây là mẫu trình bày để đội ngũ điều chỉnh theo sự cố thật. Không tuyên bố đã làm bước nào nếu chưa có bằng chứng.

### 28.1. Không gửi review quá sớm

Nếu vẫn còn URL độc hại, script nhúng hoặc điểm xâm nhập, yêu cầu review có thể bị từ chối và kéo dài thời gian xử lý. Google yêu cầu sửa toàn bộ issue được liệt kê và kiểm tra trước khi gửi.

Sau khi gửi, chờ kết quả trong Message panel hoặc email. Không gửi lặp lại yêu cầu khi một yêu cầu trước vẫn đang được xử lý.

## 29. Thời gian xem xét và độ trễ cảnh báo

Thời gian review có thể từ vài ngày đến vài tuần tùy loại vấn đề. Các vấn đề malware thường có thể được xem xét trong vài ngày; hacked spam có thể cần lâu hơn do điều tra thủ công hoặc xử lý lại trang.

Ngay cả khi review được chấp thuận, trạng thái cảnh báo ở Search, Chrome, Safe Browsing và Search Console có thể cập nhật lệch thời điểm. Một trình duyệt vẫn có thể hiển thị cảnh báo trong một khoảng thời gian ngắn sau khi báo cáo đã được cập nhật.

Theo dõi message kết quả và báo cáo chính thức. Không đánh giá việc xử lý thất bại chỉ vì một thiết bị vẫn còn cache cảnh báo trong thời gian ngắn.

## 30. Manual Actions: quy trình xử lý riêng

Manual Action được áp dụng khi người đánh giá của Google xác định một phần hoặc toàn bộ website không tuân thủ chính sách spam. Báo cáo hiển thị loại hành động, mô tả và phạm vi URL hoặc website bị ảnh hưởng.

Quy trình:

1. Mở Manual Actions report.
2. Đọc loại vi phạm và phạm vi.
3. Mở hướng dẫn cụ thể của issue.
4. Sửa vi phạm trên toàn bộ phạm vi bị ảnh hưởng.
5. Đảm bảo Google có thể truy cập trang đã sửa.
6. Chọn Request Review khi đã hoàn tất.
7. Mô tả vấn đề, hành động khắc phục và kết quả.
8. Theo dõi trạng thái review trong Search Console.

Manual Action thường liên quan đến hành vi thao túng kết quả tìm kiếm, không nhất thiết là rủi ro malware. Đừng dùng quy trình Security Issues để thay cho Manual Actions hoặc ngược lại.

## 31. Khi có cảnh báo nhưng không tái hiện được

Có thể xảy ra các tình huống:

- Chủ website không nhìn thấy nội dung độc hại.
- Cảnh báo chỉ xuất hiện trên thiết bị mobile.
- Nội dung chỉ được tải qua một quảng cáo luân phiên.
- Redirect chỉ xảy ra khi truy cập từ Google Search.
- Hacker ẩn hành vi với tài khoản quản trị.
- Cảnh báo trình duyệt và báo cáo Search Console cập nhật lệch nhau.

Trong trường hợp này:

1. Dùng Security Issues report làm nguồn xác định trạng thái của Google.
2. Kiểm tra URL mẫu bằng URL Inspection.
3. Nhờ đội kỹ thuật kiểm tra từ môi trường cách ly hoặc mạng ngoài.
4. Kiểm tra nhiều user agent và thiết bị theo quy trình an toàn.
5. Xem log, tài nguyên nhúng và lịch sử thay đổi.
6. Không kết luận cảnh báo là sai chỉ vì một lần kiểm tra không thấy vấn đề.

Nếu không có URL mẫu và đội ngũ có bằng chứng rằng website sạch, đọc hướng dẫn của issue và cân nhắc Request Review kèm giải thích cụ thể.

## 32. Khi không có cảnh báo trong Search Console nhưng traffic giảm

Không phải mọi vấn đề SEO hoặc mọi loại vi phạm đều tạo thông báo. Nếu Security Issues và Manual Actions đều sạch, tiếp tục điều tra:

- Search demand và mùa vụ.
- Thay đổi thuật toán hoặc hệ thống tìm kiếm.
- Lỗi crawl, server, robots hoặc canonical.
- Nội dung bị thay đổi hoặc mất khả năng index.
- Vấn đề kỹ thuật sau triển khai.
- Thay đổi đối thủ và SERP.
- Sự cố đo lường analytics.

Nếu có dấu hiệu trang nguy hiểm trong trình duyệt nhưng Search Console không có cảnh báo, kiểm tra Safe Browsing và quy trình báo cáo phù hợp. Cũng có trường hợp vấn đề được phát hiện theo cách tự động và website được đánh giá lại khi Google crawl tiếp; không phải mọi trường hợp đều cần manual reconsideration.

## 33. Cấu hình thông báo và quyền quản trị an toàn

Một quy trình giám sát tốt cần:

- Xác minh property chính xác trong Search Console.
- Duy trì danh sách owner và user có thẩm quyền.
- Thu hồi quyền của nhân sự hoặc agency đã kết thúc hợp đồng.
- Có ít nhất hai đầu mối chịu trách nhiệm giám sát khi phù hợp.
- Bật email notification cho người phụ trách sự cố.
- Kiểm tra Message panel định kỳ.
- Kiểm tra Email preferences của từng người nhận.
- Không chia sẻ tài khoản Google cá nhân giữa nhiều nhân viên.
- Bật bảo vệ tài khoản và xác thực nhiều yếu tố.

Không cấp quyền owner rộng rãi cho agency chỉ để họ xem một báo cáo. Cấp mức quyền tối thiểu cần thiết và rà soát định kỳ.

## 34. Mẫu ticket xử lý cảnh báo

Một ticket nội bộ có thể gồm:

| Trường | Nội dung |
|---|---|
| Incident ID | SEC-2026-001 |
| Property | Search Console property |
| Alert source | Security Issues / Manual Actions / Message panel |
| Message date | Thời điểm thông báo |
| Issue type | Hacked content, malware, social engineering... |
| Sample URLs | Các URL Google cung cấp |
| Scope | URL patterns, templates, hosts, components |
| Severity | Critical, High, Medium, Low theo quy ước nội bộ |
| Incident lead | Người điều phối |
| Technical owner | Người xử lý kỹ thuật |
| SEO owner | Người theo dõi Search Console |
| Containment | Hành động giảm rủi ro đã thực hiện |
| Root cause | Nguyên nhân được xác minh |
| Remediation | Việc đã sửa |
| Validation | Kiểm tra sau sửa |
| Review status | Not requested, requested, approved, rejected |
| Next update | Thời điểm cập nhật tiếp theo |

Severity nội bộ phải dựa trên mức nguy hiểm, phạm vi và ảnh hưởng đến người dùng; không sao chép máy móc nhãn error/warning của Google.

## 35. Ví dụ thực hành: URL spam xuất hiện trong kết quả tìm kiếm

**Tình huống:** Một website bán thiết bị gia dụng nhận Security Issues notification. Báo cáo liệt kê các URL mới dưới một thư mục không thuộc cấu trúc website. Các trang chứa từ khóa và liên kết đến sản phẩm không liên quan.

**Phân tích:**

- Đây có thể là URL injection hoặc content injection.
- URL mẫu chỉ là điểm bắt đầu, cần tìm toàn bộ pattern.
- Cần kiểm tra CMS, database, tài khoản quản trị, quyền ghi và log.
- Không chỉ xóa URL khỏi sitemap hoặc chặn bằng robots.txt.

**Hành động:**

1. Ghi nhận URL mẫu và thời điểm phát hiện.
2. Phối hợp kỹ thuật xác định cơ chế tạo trang.
3. Bảo toàn bằng chứng và làm sạch nội dung trái phép.
4. Xóa hoặc vô hiệu hóa cơ chế tạo URL bất thường.
5. Vá thành phần bị khai thác và thu hồi quyền truy cập lạ.
6. Kiểm tra các URL cùng pattern.
7. Xác nhận trạng thái URL phù hợp và gửi Request Review sau khi toàn bộ issue đã sạch.

## 36. Ví dụ thực hành: quảng cáo giả mạo cập nhật trình duyệt

**Tình huống:** Một trang tin hiển thị quảng cáo dạng popup thông báo trình duyệt đã lỗi thời và yêu cầu tải một trình cài đặt. Popup chỉ xuất hiện trên mobile và không phải lúc nào cũng xuất hiện.

**Phân tích:**

- Có thể là deceptive embedded resource thuộc social engineering.
- Nguồn có thể đến từ ad network, script hoặc widget bên thứ ba.
- Kiểm tra một lần không thấy quảng cáo không chứng minh vấn đề đã hết.

**Hành động:**

1. Kiểm tra URL mẫu bằng phương pháp an toàn trên desktop và mobile.
2. Rà soát ad network và tài nguyên nhúng.
3. Tạm dừng nguồn quảng cáo có rủi ro theo quy trình.
4. Làm việc với nhà cung cấp để xác định creative hoặc script gây vấn đề.
5. Xác minh không còn popup, pop-under hoặc redirect lừa đảo.
6. Gửi review sau khi các trang liên quan đã sạch.

## 37. Ví dụ thực hành: Manual Action bị nhầm với cảnh báo bảo mật

**Tình huống:** Traffic giảm mạnh và email Search Console nói website có unnatural links. Nhân viên gọi đây là “security warning”.

**Phân tích:**

- Cần mở Manual Actions report để xác nhận loại hành động.
- Unnatural links là vấn đề chính sách Search, không mặc định là website bị hack.
- Cần điều tra nguồn tạo link, hợp đồng và hoạt động SEO trước đây.

**Hành động:**

1. Ghi nhận loại Manual Action và phạm vi.
2. Rà soát các liên kết hoặc hoạt động vi phạm.
3. Gỡ hoặc qualify liên kết theo hướng dẫn Google.
4. Sửa quy trình và dừng hoạt động gây vi phạm.
5. Gửi Request Review với bằng chứng.
6. Theo dõi phản hồi trong Manual Actions report.

Không gửi Request Review trong Security Issues report cho sự cố này.

## 38. Giám sát thường xuyên và phòng ngừa

Một lịch giám sát có thể gồm:

**Hằng ngày hoặc theo mức rủi ro:**

- Xử lý email cảnh báo mới.
- Kiểm tra Message panel khi có sự kiện nghiêm trọng.
- Theo dõi ticket đang mở và các cam kết khắc phục.

**Hằng tuần:**

- Rà soát quyền owner/user mới.
- Kiểm tra thay đổi bất thường trong URL được index.
- Xem log máy chủ và traffic redirect bất thường.
- Kiểm tra cập nhật CMS, plugin và script bên thứ ba.

**Hằng tháng:**

- Kiểm tra Security Issues và Manual Actions.
- Rà soát Email preferences và người nhận cảnh báo.
- Kiểm tra tài khoản không còn cần thiết.
- Rà soát backup và khả năng phục hồi.
- Kiểm tra các thành phần cũ hoặc không còn được hỗ trợ.

Tần suất cần phù hợp quy mô, độ nhạy dữ liệu và mức rủi ro của website. Google khuyến nghị theo dõi website thường xuyên, nhưng không yêu cầu mọi chủ website phải đăng nhập Search Console mỗi ngày; các thông báo quan trọng có thể được gửi khi phát hiện sự kiện.

## 39. Chỉ số theo dõi sức khỏe bảo mật và SEO

Có thể kết hợp các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Time to acknowledge | Thời gian từ thông báo đến khi có người nhận xử lý |
| Time to contain | Thời gian giảm được rủi ro ban đầu |
| Time to remediate | Thời gian khắc phục hoàn chỉnh |
| Affected URL count | Số URL bị xác minh ảnh hưởng |
| Recurrence rate | Tỷ lệ sự cố tái diễn |
| Unauthorized owner changes | Số thay đổi quyền truy cập không được phê duyệt |
| Patch compliance | Tỷ lệ thành phần được cập nhật đúng hạn |
| Security review outcome | Kết quả Request Review |
| Organic clicks/impressions | Theo dõi tác động tìm kiếm trong và sau sự cố |
| Index recovery | Mức phục hồi của URL hợp lệ sau khi được crawl lại |

Không dùng số ngày hết cảnh báo làm chỉ số duy nhất. Website có thể đã sạch nhưng cần thời gian để Google và các trình duyệt cập nhật trạng thái.

## 40. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý đúng |
|---|---|---|
| Chỉ đọc email, không mở Search Console | Có thể nhầm email giả hoặc thiếu phạm vi | Xác minh trong property |
| Nhầm Security Issues với Manual Actions | Chọn sai quy trình khắc phục | Kiểm tra hai report riêng |
| Chỉ sửa URL mẫu | Còn trang hoặc template bị ảnh hưởng | Tìm và sửa toàn bộ pattern |
| Không có URL mẫu thì cho rằng không có lỗi | Bỏ qua phát hiện chưa tạo được sample | Kiểm tra mô tả issue và phạm vi |
| Mở trực tiếp trang nghi nhiễm trên máy cá nhân | Có nguy cơ phơi nhiễm malware | Dùng URL Inspection hoặc môi trường cách ly |
| Chỉ xóa nội dung spam | Lỗ hổng vẫn còn, nội dung có thể quay lại | Khắc phục nguyên nhân gốc |
| Chỉ quét malware một lần | Bỏ sót code injection hoặc nội dung ẩn | Kiểm tra nhiều lớp và tài nguyên |
| Bỏ qua quảng cáo bên thứ ba | Social engineering có thể tiếp tục xuất hiện | Kiểm tra ad network và widget |
| Gửi review ngay sau khi sửa vài trang | Review bị từ chối, kéo dài sự cố | Sửa toàn bộ và kiểm thử trước |
| Gửi review lặp khi đang chờ | Gây nhiễu quy trình | Chờ quyết định hiện tại |
| Không lưu bằng chứng | Khó tìm nguyên nhân và bàn giao | Ghi log, phạm vi, thay đổi và kết quả |
| Chỉ một người nhận email | Có thể bỏ lỡ cảnh báo khi người đó vắng mặt | Thiết lập nhiều đầu mối phù hợp |
| Không thu hồi quyền agency cũ | Tài khoản không cần thiết vẫn có quyền | Rà soát owner/user định kỳ |
| Coi trạng thái sạch là bảo đảm an toàn tuyệt đối | Bỏ qua lỗ hổng chưa bị phát hiện | Duy trì phòng ngừa và monitoring |

## 41. Mẫu báo cáo sự cố cho đội SEO

    Incident ID:
    Property:
    Alert/report:
    First detected:
    Issue category:
    Sample URLs:
    Verified scope:
    User impact:
    Search impact:
    Incident lead:
    Technical owner:
    Containment:
    Root cause:
    Remediation:
    Validation evidence:
    Security review requested:
    Review result:
    Remaining risks:
    Next update:

Mẫu này giúp SEO báo cáo rõ tình trạng mà không tự kết luận kỹ thuật khi chưa có bằng chứng.

## 42. Checklist đọc và xử lý thông báo

- [ ] Đã mở đúng Search Console property.
- [ ] Đã xác minh message trong Message panel.
- [ ] Đã phân biệt property message và user message.
- [ ] Đã ghi thời gian, loại thông báo và nguồn.
- [ ] Đã xác định đây là Security Issue, Manual Action hay thông báo khác.
- [ ] Đã đọc mô tả và hướng dẫn chi tiết của issue.
- [ ] Đã ghi URL mẫu và hiểu rằng danh sách có thể không đầy đủ.
- [ ] Đã đánh giá phạm vi ảnh hưởng ngoài URL mẫu.
- [ ] Đã phối hợp đúng người phụ trách bảo mật/kỹ thuật.
- [ ] Đã kiểm tra an toàn, tránh mở trực tiếp trang nghi nhiễm.
- [ ] Đã lưu bằng chứng và lịch sử thay đổi.
- [ ] Đã xử lý nguyên nhân gốc và toàn bộ phạm vi.
- [ ] Đã kiểm thử trên desktop, mobile và các tài nguyên liên quan.
- [ ] Đã kiểm tra quyền truy cập, plugin, hosting và script bên thứ ba.
- [ ] Chỉ gửi Request Review khi toàn bộ issue đã được xử lý.
- [ ] Đã ghi nội dung review dựa trên hành động thực tế.
- [ ] Đã chờ kết quả và không gửi lặp yêu cầu đang chờ.
- [ ] Đã theo dõi trạng thái sau review và độ trễ cập nhật.
- [ ] Đã cập nhật ticket, owner và bài học phòng ngừa.

## 43. Kết luận

Phân tích thông báo trong công cụ quản trị bắt đầu bằng việc xác minh đúng property và đọc message trong Search Console, sau đó phân loại chính xác sự kiện. Security Issues tập trung vào hacked content, malware/unwanted software và social engineering; Manual Actions phản ánh vi phạm chính sách Search được người đánh giá xác định; các thông báo lập chỉ mục và quyền truy cập cần quy trình riêng. URL mẫu chỉ là một phần của phạm vi, vì vậy cần điều tra toàn bộ template, thành phần, tài khoản và tài nguyên liên quan. Khi có dấu hiệu nguy hiểm, ưu tiên bảo vệ người dùng, phối hợp đội bảo mật, bảo toàn bằng chứng, làm sạch toàn bộ website và xử lý nguyên nhân gốc. Chỉ Request Review sau khi đã kiểm thử đầy đủ và mô tả trung thực các bước khắc phục. Cuối cùng, duy trì nhiều đầu mối nhận cảnh báo, quản lý quyền truy cập, cập nhật phần mềm, giám sát log và tài nguyên bên thứ ba. Một quy trình tốt giúp SEO theo dõi tác động tìm kiếm mà vẫn đặt an toàn người dùng và khả năng phục hồi website lên trước.

## 44. Tài liệu tham khảo chính thức

- Google Search Console Help — Security issues report: https://support.google.com/webmasters/answer/9044101
- Google Search Console Help — Manual actions report: https://support.google.com/webmasters/answer/9044175
- Google Search Console Help — Message panel: https://support.google.com/webmasters/answer/9388335
- Google Search Console Help — Email Preferences page: https://support.google.com/webmasters/answer/140528
- Google Search Console Help — Why is my site labeled as dangerous in Google Search?: https://support.google.com/webmasters/answer/6347750
- Google Search Central — Social engineering (phishing and deceptive sites): https://developers.google.com/search/docs/monitor-debug/security/social-engineering
- Google Search Central — Preventing malware infection: https://developers.google.com/search/docs/monitor-debug/security/prevent-malware
- Google Search Central — Spam policies for Google Web Search: https://developers.google.com/search/docs/essentials/spam-policies
