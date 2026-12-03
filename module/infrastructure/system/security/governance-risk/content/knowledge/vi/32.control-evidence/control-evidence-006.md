# Evidence retention

Một tổ chức có thể thiết kế chính sách, triển khai kiểm soát và phân công trách nhiệm rõ ràng, nhưng khi cần kiểm toán hoặc điều tra sự cố lại không chứng minh được kiểm soát đã thực sự hoạt động. Nhật ký đã bị ghi đè, hồ sơ phê duyệt không còn, báo cáo rà soát quyền chỉ lưu ở hộp thư cá nhân, hoặc nhà cung cấp đã xóa dữ liệu trước khi tổ chức hoàn tất xác minh. Những tình huống này làm suy yếu khả năng giải trình và có thể khiến tổ chức không đáp ứng nghĩa vụ lưu giữ.

**Evidence retention (lưu giữ bằng chứng)** là hoạt động xác định, thu thập, bảo vệ, lưu trữ, duy trì khả năng truy xuất và hủy bằng chứng kiểm soát theo thời hạn, mục đích và điều kiện được phê duyệt. Bằng chứng có thể là chính sách, bản ghi cấu hình, nhật ký hệ thống, phê duyệt, ticket, báo cáo giám sát, kết quả kiểm thử, biên bản diễn tập hoặc hồ sơ xử lý sự cố.

Trong SECURITY_GOVERNANCE_RISK, lưu giữ bằng chứng giúp tổ chức chứng minh việc thiết kế và vận hành kiểm soát, hỗ trợ đánh giá rủi ro, kiểm toán, điều tra và thực hiện nghĩa vụ pháp lý hoặc hợp đồng. Việc lưu giữ phải cân bằng giữa khả năng chứng minh, nhu cầu vận hành, quyền riêng tư, bảo mật thông tin và chi phí. Giữ mọi dữ liệu vô thời hạn không phải là một chiến lược lưu giữ phù hợp.

## 1. Bằng chứng kiểm soát và lưu giữ bằng chứng

Bằng chứng kiểm soát (control evidence) là thông tin có thể xác minh, được dùng để chứng minh một kiểm soát đã được thiết kế, triển khai hoặc vận hành theo yêu cầu. Bằng chứng cần có nguồn gốc, ngữ cảnh, thời điểm và phạm vi rõ ràng để người khác có thể hiểu và kiểm tra.

Ví dụ:

- Chính sách quản lý truy cập được phê duyệt chứng minh yêu cầu và trách nhiệm đã được xác lập.
- Danh sách tài khoản cùng ticket phê duyệt chứng minh việc cấp quyền được xem xét.
- Nhật ký IAM/PAM chứng minh hoạt động đăng nhập hoặc thay đổi quyền đã được ghi nhận.
- Báo cáo rà soát quyền cùng xác nhận của chủ sở hữu hệ thống chứng minh hoạt động rà soát đã diễn ra trong kỳ.
- Kết quả kiểm thử khôi phục chứng minh quy trình khôi phục được thực hành và có kết quả cụ thể.
- Ticket xử lý lỗ hổng chứng minh phát hiện, phân công, khắc phục và xác minh.

Lưu giữ bằng chứng là phần quản lý vòng đời của những thông tin đó. Nó trả lời:

- Bằng chứng nào cần được giữ?
- Ai chịu trách nhiệm tạo, thu thập và quản lý?
- Bằng chứng phải được giữ ở đâu, theo định dạng nào?
- Thời hạn bắt đầu từ thời điểm nào và kéo dài bao lâu?
- Ai được truy cập, sửa, xuất hoặc hủy?
- Làm sao phát hiện bằng chứng bị thiếu, sai lệch hoặc thay đổi?
- Khi nào cần tạm dừng việc hủy do kiểm toán, điều tra hoặc tranh chấp?
- Hủy bằng chứng bằng cách nào và lưu lại xác nhận ra sao?

Một tài liệu còn tồn tại chưa chắc là bằng chứng tốt. Nếu thiếu kỳ thời gian, phạm vi, nguồn tạo hoặc thông tin người xác nhận, tài liệu có thể không chứng minh được kiểm soát đã hoạt động như yêu cầu.

## 2. Mục tiêu của evidence retention

Chương trình lưu giữ bằng chứng hỗ trợ nhiều mục tiêu quản trị:

- **Chứng minh kiểm soát:** xác nhận kiểm soát được thiết kế, triển khai và vận hành.
- **Hỗ trợ kiểm toán:** cung cấp hồ sơ có thể truy xuất, có ngữ cảnh và đúng kỳ đánh giá.
- **Điều tra sự cố:** tái dựng diễn biến, xác định nguyên nhân và đánh giá tác động.
- **Đáp ứng nghĩa vụ:** thực hiện yêu cầu lưu trữ, báo cáo, thông báo hoặc cung cấp hồ sơ theo quy định và hợp đồng.
- **Hỗ trợ quyết định rủi ro:** cung cấp dữ liệu để đánh giá kiểm soát, ngoại lệ, acceptance và rủi ro còn lại.
- **Bảo vệ quyền lợi:** hỗ trợ giải quyết khiếu nại, tranh chấp và yêu cầu của khách hàng hoặc đối tác.
- **Duy trì tri thức tổ chức:** giữ lại lịch sử quyết định, thay đổi và bài học cần thiết.
- **Kiểm soát chi phí và dữ liệu:** tránh lưu quá lâu những thông tin không còn mục đích hoặc không có căn cứ.

Lưu giữ phải có mục đích cụ thể. Không nên thu thập hoặc giữ dữ liệu chỉ vì có thể hữu ích trong tương lai mà không xác định căn cứ, phạm vi, quyền truy cập và thời hạn.

## 3. Phân biệt evidence retention với các hoạt động liên quan

Một số hoạt động có thể cùng sử dụng kho lưu trữ nhưng có mục đích và quy tắc khác nhau.

| Khái niệm | Mục đích | Đặc điểm |
|---|---|---|
| Evidence retention | Giữ bằng chứng kiểm soát có thể truy xuất và xác minh | Có danh mục, thời hạn, chủ sở hữu, bảo vệ và quy trình hủy |
| Data retention | Giữ dữ liệu theo mục đích vận hành hoặc nghĩa vụ | Phạm vi có thể rộng hơn bằng chứng kiểm soát |
| Backup | Tạo bản sao để khôi phục dữ liệu hoặc dịch vụ | Tập trung vào khả năng khôi phục, không tự động đáp ứng yêu cầu bằng chứng |
| Archive | Lưu trữ dài hạn để tham chiếu hoặc đáp ứng nghĩa vụ | Có thể tối ưu chi phí và truy cập ít thường xuyên |
| Log management | Thu thập, chuẩn hóa, lưu trữ và phân tích nhật ký | Là một nguồn bằng chứng quan trọng, cần chính sách lưu giữ riêng |
| Legal hold | Tạm dừng hủy hoặc thay đổi hồ sơ liên quan đến vấn đề pháp lý | Có phạm vi và thời điểm bắt đầu/kết thúc được kiểm soát |
| Records management | Quản lý hồ sơ chính thức trong toàn vòng đời | Bao gồm phân loại, lập hồ sơ, lưu trữ, truy xuất và hủy |

### Backup không thay thế kho bằng chứng

Bản sao lưu có thể không giữ nguyên metadata, quyền truy cập, lịch sử thay đổi hoặc chuỗi quản lý bằng chứng. Mục tiêu của backup là phục hồi; mục tiêu của evidence retention là duy trì khả năng chứng minh. Một bản backup chỉ có thể được dùng làm bằng chứng khi tổ chức xác minh được tính toàn vẹn, nguồn gốc, khả năng truy xuất và phạm vi phù hợp.

### Archive không đồng nghĩa với legal hold

Archive là phương thức lưu trữ dài hạn theo chính sách. Legal hold là chỉ thị tạm dừng hủy hồ sơ liên quan đến một vụ việc, yêu cầu hoặc tranh chấp. Một hồ sơ đang archive vẫn có thể thuộc legal hold; khi đó phải ngăn quy trình hủy thông thường tác động đến hồ sơ đó.

## 4. Các loại bằng chứng cần xem xét lưu giữ

Danh mục bằng chứng cần dựa trên kiểm soát, rủi ro, nghĩa vụ và mục đích sử dụng. Một số nhóm phổ biến:

| Nhóm | Ví dụ | Giá trị chứng minh |
|---|---|---|
| Chính sách và tiêu chuẩn | Chính sách an toàn thông tin, tiêu chuẩn cấu hình, quy trình quản lý truy cập | Yêu cầu và cách thức kiểm soát được xác lập |
| Phê duyệt và quyết định | Phê duyệt quyền, acceptance, ngoại lệ, thay đổi, phân quyền | Người có thẩm quyền đã quyết định và trên căn cứ nào |
| Nhật ký hệ thống | IAM, PAM, hệ điều hành, ứng dụng, cloud audit, firewall | Hoạt động và sự kiện đã diễn ra |
| Hồ sơ vận hành | Ticket, checklist, biên bản, lịch trực, báo cáo xử lý | Kiểm soát được thực hiện theo quy trình |
| Giám sát và cảnh báo | SIEM, EDR, DLP, cảnh báo cấu hình, báo cáo KRI | Hoạt động theo dõi và phát hiện |
| Đánh giá và kiểm thử | Kiểm thử xâm nhập, quét lỗ hổng, đánh giá cấu hình, kiểm thử khôi phục | Hiệu quả hoặc điểm yếu được kiểm tra |
| Đào tạo và nhận thức | Danh sách tham gia, kết quả kiểm tra, xác nhận đào tạo | Hoạt động nâng cao nhận thức được thực hiện |
| Nhà cung cấp | Hợp đồng, báo cáo kiểm soát, SLA, thông báo sự cố, biên bản đánh giá | Nghĩa vụ và kiểm soát của bên thứ ba |
| Sự cố và điều tra | Timeline, log gốc, biên bản thu thập, kết quả phân tích | Diễn biến, phạm vi và quyết định ứng phó |
| Khắc phục và cải tiến | Kế hoạch hành động, bằng chứng hoàn thành, xác minh sau sửa lỗi | Vấn đề đã được xử lý và kiểm tra lại |

### Bằng chứng thiết kế, triển khai và vận hành

Khi đánh giá kiểm soát, cần phân biệt ba loại bằng chứng:

- **Thiết kế:** chính sách, tiêu chuẩn, quy trình, mô tả vai trò và tiêu chí kiểm soát.
- **Triển khai:** cấu hình, danh mục hệ thống, danh sách người dùng, bằng chứng cài đặt hoặc bật chức năng.
- **Vận hành:** log, ticket, báo cáo theo kỳ, kết quả rà soát, xác nhận và kết quả kiểm thử.

Ví dụ, chính sách yêu cầu rà soát quyền hàng quý chỉ chứng minh yêu cầu được thiết kế. Danh sách quyền và cấu hình công cụ cho thấy một phần triển khai. Báo cáo rà soát có xác nhận, ticket thu hồi quyền và bằng chứng kiểm tra lại mới hỗ trợ chứng minh kiểm soát vận hành trong kỳ.

## 5. Nguyên tắc thiết kế chính sách lưu giữ

Một chính sách evidence retention cần có nguyên tắc nhất quán và áp dụng được trong thực tế.

### Có mục đích và căn cứ

Mỗi loại bằng chứng cần có mục đích lưu giữ, căn cứ pháp lý hoặc hợp đồng nếu có, nhu cầu vận hành và người chịu trách nhiệm. Nếu mục đích không còn, cần xem xét hủy theo quy trình.

### Đủ thời hạn nhưng không lưu quá mức

Thời hạn phải đủ để đáp ứng nghĩa vụ, chu kỳ kiểm toán, điều tra, khiếu nại và nhu cầu vận hành hợp lý. Đồng thời, không nên giữ dữ liệu lâu hơn cần thiết nếu không có căn cứ.

### Bảo đảm tính toàn vẹn

Bằng chứng phải được bảo vệ khỏi sửa đổi, xóa hoặc thay thế trái phép. Cần có kiểm soát truy cập, log hoạt động, kiểm tra tính toàn vẹn và phương thức lưu trữ phù hợp.

### Dễ truy xuất và hiểu được

Hồ sơ cần có mã, tên, nguồn, ngày, kỳ thời gian, phạm vi, chủ sở hữu và metadata cần thiết. Việc tìm kiếm phải thực hiện được trong thời gian đáp ứng yêu cầu kiểm toán hoặc điều tra.

### Giới hạn truy cập

Chỉ người có nhiệm vụ mới được truy cập. Bằng chứng có thể chứa dữ liệu cá nhân, thông tin xác thực, bí mật kinh doanh hoặc chi tiết cấu hình nhạy cảm.

### Có thể kiểm chứng độc lập

Người kiểm tra cần xác định được bằng chứng đến từ đâu, được tạo khi nào, có bị thay đổi không và có liên hệ với kiểm soát nào.

### Hủy có kiểm soát

Khi hết thời hạn và không có legal hold hoặc nghĩa vụ tiếp tục lưu, bằng chứng cần được hủy an toàn. Việc hủy phải được ghi nhận và có thể xác minh.

### Phù hợp với kiến trúc và khả năng vận hành

Chính sách cần tính đến hệ thống cloud, SaaS, thiết bị đầu cuối, hệ thống cũ, kho lưu trữ, nhà cung cấp và các bản sao. Quy định không thể thực hiện hoặc không thể kiểm chứng sẽ không tạo ra kiểm soát hiệu quả.

## 6. Xác định thời hạn lưu giữ

Không có một thời hạn chung cho mọi loại bằng chứng. Thời hạn phải được xác định theo loại hồ sơ, mục đích, nghĩa vụ, rủi ro, khả năng truy xuất và chi phí.

### Các yếu tố cần xem xét

- Yêu cầu pháp luật và quy định có liên quan.
- Điều khoản hợp đồng, SLA và cam kết với khách hàng.
- Yêu cầu của giấy phép, tiêu chuẩn ngành hoặc chương trình đánh giá.
- Chu kỳ kiểm toán và thời gian cần chứng minh kiểm soát.
- Nhu cầu điều tra, xử lý khiếu nại và tranh chấp.
- Mức độ trọng yếu của hệ thống và dữ liệu.
- Thời gian phát hiện sự cố có thể kéo dài.
- Khả năng lưu trữ, chi phí và mức nhạy cảm của bằng chứng.
- Nghĩa vụ bảo vệ dữ liệu cá nhân và nguyên tắc giới hạn lưu trữ.
- Yêu cầu bảo toàn hồ sơ khi có legal hold.

### Xác định mốc bắt đầu tính thời hạn

Thời hạn có thể bắt đầu từ:

- Ngày tạo hồ sơ.
- Ngày kết thúc kỳ kiểm soát.
- Ngày kết thúc hợp đồng hoặc dịch vụ.
- Ngày đóng sự cố hoặc hoàn thành điều tra.
- Ngày kết thúc năm tài chính hoặc kỳ báo cáo.
- Ngày hoàn tất giao dịch hoặc quyết định.

Mốc bắt đầu cần được ghi rõ trong lịch lưu giữ. Nếu chỉ ghi “lưu 5 năm” mà không nói tính từ ngày nào, các đơn vị có thể áp dụng khác nhau.

### Ví dụ lịch lưu giữ minh họa

Bảng sau chỉ là ví dụ về cách tổ chức cấu trúc lịch lưu giữ, không phải thời hạn pháp lý áp dụng chung. Thời hạn thực tế phải được pháp chế, tuân thủ và chủ sở hữu hồ sơ xác minh theo quy định, hợp đồng và ngành nghề.

| Loại hồ sơ | Mốc bắt đầu minh họa | Cách xác định thời hạn |
|---|---|---|
| Chính sách và tiêu chuẩn | Ngày thay thế hoặc hết hiệu lực | Giữ phiên bản hiện hành và lịch sử theo nhu cầu quản trị/kiểm toán |
| Phê duyệt quyền truy cập | Ngày kết thúc quyền hoặc kỳ rà soát | Theo nghĩa vụ, chu kỳ kiểm toán và nhu cầu truy vết |
| Log bảo mật | Thời điểm tạo log hoặc kết thúc kỳ | Theo rủi ro, khả năng điều tra, nghĩa vụ và dung lượng |
| Báo cáo rà soát quyền | Ngày kết thúc kỳ rà soát | Đủ để chứng minh chu kỳ kiểm soát và xử lý phát hiện |
| Kết quả kiểm thử | Ngày hoàn thành kiểm thử | Theo chu kỳ đánh giá, khắc phục và yêu cầu hợp đồng |
| Hồ sơ sự cố | Ngày đóng vụ việc hoặc kết thúc điều tra | Theo nghĩa vụ, tranh chấp tiềm tàng và chính sách hồ sơ |
| Hồ sơ nhà cung cấp | Ngày kết thúc hợp đồng | Theo yêu cầu hợp đồng, kiểm toán và nghĩa vụ liên quan |
| Bằng chứng đào tạo | Ngày hoàn thành khóa hoặc kỳ đào tạo | Theo yêu cầu quản trị nhân sự và kiểm toán |

### Thời hạn tối thiểu và tối đa

Một số loại hồ sơ có thể có thời hạn tối thiểu theo quy định hoặc hợp đồng. Tổ chức cũng có thể đặt giới hạn tối đa để tránh lưu quá mức. Nếu nhiều yêu cầu áp dụng, cần xác định yêu cầu nào có hiệu lực và cách xử lý xung đột. Không tự động chọn thời hạn dài nhất nếu việc lưu giữ thêm không có căn cứ hoặc tạo rủi ro quyền riêng tư.

### Bằng chứng liên quan nhiều nghĩa vụ

Một log có thể đồng thời hỗ trợ kiểm toán, điều tra và nghĩa vụ hợp đồng. Lịch lưu giữ cần xác định mục đích nào yêu cầu thời hạn dài hơn và ai có thẩm quyền quyết định. Khi một mục đích kết thúc, cần xem liệu còn mục đích hợp lệ khác hay không.

## 7. Lịch lưu giữ và phân loại hồ sơ

Lịch lưu giữ (retention schedule) chuyển chính sách thành quy tắc vận hành. Mỗi loại hồ sơ cần có định nghĩa, chủ sở hữu, thời hạn, nơi lưu và cách hủy.

### Trường thông tin nên có

| Trường | Nội dung |
|---|---|
| Mã loại hồ sơ | Định danh loại bằng chứng |
| Tên và mô tả | Nội dung và mục đích |
| Kiểm soát liên quan | Mã kiểm soát, rủi ro hoặc nghĩa vụ |
| Chủ sở hữu hồ sơ | Người chịu trách nhiệm |
| Nguồn tạo | Hệ thống, đơn vị hoặc nhà cung cấp |
| Phân loại thông tin | Công khai, nội bộ, mật hoặc mức tương ứng của tổ chức |
| Dữ liệu nhạy cảm | Dữ liệu cá nhân, thông tin xác thực, bí mật kinh doanh |
| Vị trí lưu | Kho, vùng, hệ thống hoặc nhà cung cấp |
| Định dạng | Tệp, log, bản ghi cơ sở dữ liệu, báo cáo hoặc bản xuất |
| Mốc bắt đầu | Sự kiện bắt đầu tính thời hạn |
| Thời hạn | Khoảng thời gian và căn cứ |
| Quyền truy cập | Nhóm được xem, xuất, sửa hoặc hủy |
| Bảo vệ toàn vẹn | Hash, chữ ký, WORM, log truy cập hoặc kiểm soát tương ứng |
| Legal hold | Cách đánh dấu và tạm dừng hủy |
| Cách hủy | Phương pháp, phê duyệt và xác nhận |
| Ngày rà soát | Mốc xem xét lại lịch lưu giữ |

### Phân loại theo mức độ nhạy cảm

Bằng chứng có thể chứa:

- Thông tin cá nhân của nhân viên, khách hàng hoặc người dùng.
- Tên tài khoản, định danh, địa chỉ mạng và thông tin phiên.
- Cấu hình bảo mật, sơ đồ mạng và chi tiết lỗ hổng.
- Nội dung trao đổi nội bộ hoặc tư vấn pháp lý.
- Dữ liệu kinh doanh và bí mật của khách hàng.
- Khóa, token hoặc thông tin xác thực vô tình xuất hiện trong log.

Tổ chức cần loại bỏ hoặc che dữ liệu không cần thiết trước khi lưu, nếu điều đó không làm mất giá trị chứng minh. Những thông tin cần thiết để điều tra phải được bảo vệ ở mức phù hợp và chỉ cung cấp theo thẩm quyền.

## 8. Tính toàn vẹn và xác thực nguồn gốc bằng chứng

Bằng chứng chỉ đáng tin khi tổ chức có thể chứng minh nó chưa bị thay đổi trái phép và có nguồn gốc rõ ràng.

### Metadata tối thiểu

Một hồ sơ nên có:

- Mã định danh duy nhất.
- Tên loại bằng chứng và kiểm soát liên quan.
- Hệ thống hoặc người tạo.
- Thời điểm tạo và thời điểm thu thập.
- Kỳ thời gian và phạm vi.
- Người thu thập hoặc xuất dữ liệu.
- Phiên bản, định dạng và kích thước.
- Mã kiểm tra tính toàn vẹn nếu áp dụng.
- Vị trí lưu và quyền truy cập.
- Lịch sử chuyển giao hoặc xử lý.

### Hash và chữ ký số

Hash mật mã có thể giúp phát hiện thay đổi nội dung của tệp. Khi tạo hash, cần ghi thuật toán, giá trị, thời điểm và quy trình xác minh. Hash không chứng minh nội dung ban đầu là đúng hoặc người tạo có thẩm quyền; nó chỉ hỗ trợ xác minh nội dung có thay đổi so với bản đã được băm hay không.

Chữ ký số hoặc dấu thời gian tin cậy có thể hỗ trợ xác minh người ký và thời điểm theo điều kiện của hệ thống được sử dụng. Cần quản lý chứng thư, khóa và quy trình xác minh trong suốt thời gian lưu giữ.

### Lưu trữ bất biến

WORM (Write Once, Read Many), object lock hoặc kho lưu trữ bất biến có thể hạn chế sửa/xóa trong thời gian được cấu hình. Tuy nhiên, cần kiểm tra:

- Ai có quyền đặt hoặc thay đổi thời hạn khóa?
- Có thể xóa bằng quyền quản trị đặc biệt không?
- Cơ chế khóa có áp dụng cho mọi bản sao không?
- Thời gian lưu có phù hợp với lịch và legal hold không?
- Cách khôi phục khi kho lưu trữ lỗi là gì?

Không nên mặc định công nghệ bất biến tự động bảo đảm tuân thủ. Cấu hình, quyền quản trị, giám sát và quy trình vẫn cần được kiểm tra.

### Đồng bộ thời gian

Log từ nhiều hệ thống cần dùng nguồn thời gian đáng tin cậy và có quy tắc xử lý múi giờ, độ lệch đồng hồ và thay đổi cấu hình. Nếu thời gian không nhất quán, việc tái dựng sự kiện có thể sai.

## 9. Chuỗi quản lý bằng chứng (chain of custody)

Với bằng chứng dùng trong điều tra hoặc tranh chấp, tổ chức cần ghi nhận ai đã thu thập, truy cập, chuyển giao và xử lý bằng chứng. Chuỗi quản lý giúp chứng minh bằng chứng được kiểm soát từ lúc thu thập đến khi sử dụng.

### Nội dung cần ghi

- Mã bằng chứng và mô tả.
- Nguồn hệ thống hoặc thiết bị.
- Thời điểm, múi giờ và phương pháp thu thập.
- Người thực hiện và người chứng kiến nếu cần.
- Công cụ, phiên bản và lệnh hoặc thao tác liên quan.
- Hash hoặc phương thức xác minh tính toàn vẹn.
- Vị trí lưu ban đầu và bản sao làm việc.
- Mỗi lần bàn giao: người giao, người nhận, thời điểm và mục đích.
- Mỗi lần truy cập hoặc xử lý.
- Sự cố hoặc sai lệch trong quá trình bảo quản.

### Bản gốc và bản làm việc

Khi cần phân tích, nên bảo toàn bản gốc hoặc bản thu thập ban đầu theo quy trình và tạo bản sao làm việc. Các thao tác phân tích thực hiện trên bản sao khi phù hợp. Mọi chuyển đổi định dạng hoặc trích xuất cần ghi nhận để người khác hiểu nội dung đã được xử lý như thế nào.

### Mẫu nhật ký chain of custody

| Thời điểm | Người thực hiện | Hành động | Vị trí trước/sau | Xác minh | Ghi chú |
|---|---|---|---|---|---|
| Thời điểm thu thập | Người thu thập | Xuất log hoặc sao chép hồ sơ | Nguồn → kho tiếp nhận | Hash hoặc kiểm tra tương ứng | Phạm vi và công cụ |
| Khi bàn giao | Người giao/nhận | Chuyển quyền quản lý | Kho A → kho B | Đối chiếu mã bằng chứng | Lý do bàn giao |
| Khi phân tích | Điều tra viên | Tạo bản làm việc | Bản gốc → bản sao | Xác minh trước/sau | Công cụ và phiên bản |
| Khi cung cấp | Người được ủy quyền | Xuất bản sao cho bên nhận | Kho → kênh cung cấp | Xác nhận nội dung | Căn cứ và người phê duyệt |

Không phải mọi báo cáo vận hành thông thường đều cần chain of custody ở mức điều tra pháp chứng. Tổ chức nên xác định mức kiểm soát theo mục đích, độ nhạy cảm và khả năng sử dụng bằng chứng.

## 10. Lưu giữ log và bằng chứng kỹ thuật

Log là nguồn bằng chứng quan trọng nhưng có khối lượng lớn, định dạng đa dạng và thường chứa dữ liệu nhạy cảm.

### Nguồn log phổ biến

- Hệ thống định danh và quản lý truy cập.
- PAM và phiên quản trị.
- Hệ điều hành, máy chủ và thiết bị đầu cuối.
- Ứng dụng, API gateway và cơ sở dữ liệu.
- Firewall, proxy, VPN và thiết bị mạng.
- Cloud audit log và nền tảng SaaS.
- EDR, DLP, SIEM và công cụ giám sát.
- Hệ thống sao lưu, khôi phục và quản lý thay đổi.

### Yêu cầu vận hành

- Xác định nguồn log thuộc phạm vi và sự kiện cần ghi.
- Chuẩn hóa trường dữ liệu và định dạng thời gian.
- Theo dõi tình trạng nguồn log và cảnh báo khi ngừng gửi.
- Bảo vệ log khỏi sửa đổi hoặc xóa trái phép.
- Kiểm soát quyền truy cập và xuất dữ liệu.
- Xác định thời hạn lưu theo loại sự kiện và mức độ rủi ro.
- Kiểm tra dung lượng, khả năng truy vấn và tốc độ truy xuất.
- Bảo đảm bản sao và kho lưu trữ được kiểm thử.
- Ghi nhận thay đổi cấu hình thu thập và quy tắc lọc.

### Lưu dữ liệu thô và dữ liệu đã xử lý

SIEM hoặc nền tảng phân tích có thể chuẩn hóa, làm giàu, lọc hoặc tổng hợp log. Nếu cần bằng chứng gốc, tổ chức phải xác định có lưu dữ liệu thô hay không, lưu ở đâu và trong bao lâu. Báo cáo tổng hợp có thể hỗ trợ phân tích nhưng không phải lúc nào cũng thay thế được bản ghi nguồn.

### Tránh lọc mất bằng chứng quan trọng

Quy tắc lọc để giảm chi phí có thể loại bỏ sự kiện cần điều tra. Cần phê duyệt thay đổi nguồn log, kiểm thử phạm vi và ghi nhận loại sự kiện bị loại. Với hệ thống trọng yếu, cần có cơ chế phát hiện khi nguồn log bị tắt hoặc bị thay đổi.

## 11. Quy trình evidence retention

Một quy trình vận hành có thể triển khai qua mười bước.

### Bước 1: Xác định nhu cầu bằng chứng

Liên kết từng kiểm soát với loại bằng chứng cần thiết để chứng minh thiết kế, triển khai và vận hành. Xác định nhu cầu kiểm toán, điều tra, hợp đồng và nghĩa vụ liên quan.

### Bước 2: Phân loại và lập danh mục

Gán loại hồ sơ, mức nhạy cảm, chủ sở hữu, nguồn tạo, phạm vi và kiểm soát liên quan. Xác định có dữ liệu cá nhân hoặc thông tin nhạy cảm nào cần bảo vệ đặc biệt không.

### Bước 3: Xác định căn cứ và thời hạn

Rà soát yêu cầu pháp lý, hợp đồng, chính sách, nhu cầu vận hành và thời gian cần chứng minh. Xác định mốc bắt đầu, thời hạn tối thiểu/tối đa và sự kiện làm thay đổi thời hạn.

### Bước 4: Xác định nơi lưu và định dạng

Chọn kho lưu phù hợp với độ nhạy cảm, dung lượng, khả năng truy xuất, yêu cầu bất biến, vị trí dữ liệu và phụ thuộc nhà cung cấp.

### Bước 5: Thu thập và kiểm tra

Thu thập bằng chứng theo lịch hoặc sự kiện. Kiểm tra nguồn, phạm vi, kỳ thời gian, metadata, tính đầy đủ và tính toàn vẹn. Ghi nhận nếu thiếu hoặc có sai lệch.

### Bước 6: Bảo vệ và kiểm soát truy cập

Mã hóa khi lưu và truyền nếu phù hợp, phân quyền theo vai trò, ghi log truy cập, quản lý khóa và bảo vệ bản sao. Tách quyền quản trị kho khỏi quyền tạo hoặc đánh giá kiểm soát khi cần.

### Bước 7: Duy trì và giám sát

Theo dõi khả năng đọc, truy xuất, tính toàn vẹn, dung lượng, lỗi sao chép, thời hạn và tình trạng legal hold. Kiểm tra định kỳ việc phục hồi và khả năng xuất bằng chứng.

### Bước 8: Xử lý yêu cầu truy xuất hoặc legal hold

Xác minh thẩm quyền, phạm vi, mục đích và thời hạn yêu cầu. Đánh dấu hồ sơ cần bảo toàn, tạm dừng hủy và lưu lịch sử cung cấp.

### Bước 9: Rà soát hết hạn và hủy

Xác định hồ sơ đã hết thời hạn, không còn mục đích hợp lệ và không thuộc legal hold. Xin phê duyệt theo quy trình và hủy an toàn.

### Bước 10: Lưu bằng chứng hủy và cải tiến

Lưu biên bản hoặc log hủy, danh mục hồ sơ, người phê duyệt, phương pháp và thời điểm. Rà soát sự cố lưu giữ, yêu cầu kiểm toán và thay đổi nghĩa vụ để cải thiện lịch.

### Luồng vòng đời

~~~text
Xác định nhu cầu và nghĩa vụ
             |
             v
Phân loại và lập danh mục bằng chứng
             |
             v
Đặt thời hạn và mốc bắt đầu
             |
             v
Thu thập, kiểm tra, lập metadata
             |
             v
Bảo vệ, lưu trữ và giám sát
             |
             v
Truy xuất / kiểm toán / điều tra
             |
             v
Rà soát hết hạn và legal hold
             |
             v
Hủy an toàn và lưu xác nhận
~~~

## 12. Legal hold và tạm dừng hủy hồ sơ

Legal hold là chỉ thị bảo toàn hồ sơ liên quan đến một vụ việc, tranh chấp, điều tra, yêu cầu chính thức hoặc quy trình pháp lý. Khi legal hold có hiệu lực, quy trình hủy thông thường phải được tạm dừng đối với phạm vi hồ sơ liên quan.

### Khi nào cần xem xét legal hold?

- Có khiếu nại hoặc tranh chấp đang được xem xét.
- Nhận được yêu cầu cung cấp hoặc bảo toàn hồ sơ từ cơ quan có thẩm quyền.
- Có điều tra nội bộ nghiêm trọng.
- Có dấu hiệu kiện tụng hoặc tranh chấp hợp đồng.
- Có yêu cầu từ tư vấn pháp lý về việc bảo toàn bằng chứng.
- Sự cố an toàn thông tin có khả năng dẫn đến khiếu nại hoặc nghĩa vụ pháp lý.

Quyết định áp dụng legal hold cần được thực hiện theo quy trình và thẩm quyền của tổ chức, với tư vấn pháp chế khi cần. Không nên tự suy đoán rằng mọi sự cố đều tự động tạo legal hold cho toàn bộ dữ liệu của tổ chức.

### Phạm vi legal hold

Chỉ định rõ:

- Vụ việc hoặc lý do bảo toàn.
- Loại hồ sơ và hệ thống liên quan.
- Khoảng thời gian và người liên quan.
- Vị trí lưu và bản sao cần giữ.
- Người chịu trách nhiệm thông báo và xác nhận.
- Quy trình tạm dừng xóa tự động, ghi đè log hoặc hết hạn backup nếu có liên quan.
- Cách xử lý bản sao tại nhà cung cấp.
- Điều kiện và người có thẩm quyền giải phóng hold.

### Thực hiện legal hold

1. Pháp chế hoặc vai trò được giao xác định phạm vi và căn cứ.
2. Gửi thông báo bảo toàn đến chủ sở hữu hệ thống và đơn vị liên quan.
3. Xác nhận các cơ chế xóa tự động, ghi đè và vòng đời backup đã được xem xét.
4. Đánh dấu hồ sơ và ngăn hủy ngoài ý muốn.
5. Theo dõi xác nhận của các bên nhận thông báo.
6. Lưu lịch sử thay đổi, truy cập và chuyển giao.
7. Rà soát phạm vi khi vụ việc tiến triển.
8. Chỉ giải phóng hold khi có quyết định đúng thẩm quyền.

### Giải phóng legal hold

Khi lý do bảo toàn kết thúc, người có thẩm quyền xác nhận giải phóng. Hồ sơ sau đó quay lại lịch lưu giữ thông thường. Nếu đã quá thời hạn lưu giữ, tổ chức có thể hủy theo quy trình sau khi xác minh không còn hold hoặc nghĩa vụ khác.

Legal hold không có nghĩa là giữ toàn bộ dữ liệu vô thời hạn. Phạm vi cần được giới hạn và rà soát để tránh thu thập, lưu giữ quá mức.

## 13. Truy xuất và cung cấp bằng chứng

Khả năng truy xuất là một phần của hiệu quả lưu giữ. Bằng chứng không thể tìm thấy hoặc không thể đọc trong thời hạn yêu cầu có thể không đáp ứng mục đích.

### Yêu cầu truy xuất

Mỗi yêu cầu nên ghi:

- Người yêu cầu và thẩm quyền.
- Mục đích và căn cứ.
- Mã kiểm soát, rủi ro hoặc vụ việc liên quan.
- Loại bằng chứng, phạm vi và kỳ thời gian.
- Thời hạn cần cung cấp.
- Mức độ nhạy cảm và người phê duyệt.
- Hình thức cung cấp và người nhận.

### Kiểm tra trước khi cung cấp

- Bằng chứng có đúng phạm vi và kỳ thời gian không?
- Nguồn và metadata có đầy đủ không?
- Có dữ liệu cá nhân hoặc bí mật không cần thiết cần che không?
- Có legal hold hoặc hạn chế chia sẻ không?
- Bản sao có được xác minh tính toàn vẹn không?
- Có cần ghi nhận người nhận và kênh chuyển giao không?

### Xuất bằng chứng

Khi xuất hồ sơ, nên giữ bản gốc, tạo bản sao được phê duyệt, ghi lại thời điểm và người thực hiện, phương thức chuyển giao, hash nếu phù hợp và xác nhận của bên nhận. Không nên gửi log hoặc hồ sơ nhạy cảm qua kênh không được phê duyệt.

## 14. Hủy bằng chứng an toàn

Hủy là một phần bắt buộc của vòng đời lưu giữ. Khi hết thời hạn, hồ sơ không còn mục đích hợp lệ và không có yêu cầu bảo toàn, tổ chức cần hủy theo cách phù hợp với loại phương tiện và mức nhạy cảm.

### Điều kiện trước khi hủy

- Thời hạn lưu giữ đã hết theo lịch.
- Không còn nghĩa vụ pháp lý, hợp đồng hoặc vận hành yêu cầu tiếp tục giữ.
- Không có legal hold hoặc yêu cầu bảo toàn đang hiệu lực.
- Chủ sở hữu hồ sơ đã xác nhận.
- Các bản sao và vị trí lưu đã được xác định.
- Phương pháp hủy phù hợp với phương tiện.
- Người có thẩm quyền đã phê duyệt nếu quy trình yêu cầu.

### Phương pháp hủy

Phương pháp có thể gồm xóa an toàn theo khả năng của thiết bị, crypto-erasure khi khóa mã hóa được quản lý phù hợp, hủy vật lý phương tiện hoặc yêu cầu nhà cung cấp thực hiện và xác nhận. Chỉ xóa tham chiếu hoặc xóa tệp khỏi giao diện người dùng chưa chắc loại bỏ dữ liệu khỏi bản sao, snapshot hoặc backup.

### Hủy tại nhà cung cấp

Hợp đồng cần quy định trách nhiệm, thời hạn, phạm vi và bằng chứng hủy. Tổ chức cần biết dữ liệu có nằm trong backup hoặc bản sao của nhà thầu phụ không, và khi nào các bản sao đó hết vòng đời. Chứng nhận hủy của nhà cung cấp cần nêu phạm vi và người xác nhận.

### Hồ sơ hủy

Biên bản hoặc log hủy nên có:

- Mã và loại hồ sơ.
- Phạm vi, số lượng hoặc vị trí dữ liệu.
- Căn cứ và ngày hết hạn.
- Xác nhận không có legal hold.
- Người đề xuất, người phê duyệt và người thực hiện.
- Phương pháp, công cụ và thời điểm.
- Nhà cung cấp hoặc bên thứ ba tham gia nếu có.
- Kết quả xác minh và sai lệch.

Không nên lưu bản sao nội dung đã hủy chỉ để chứng minh việc hủy. Hồ sơ hủy nên chứa metadata tối thiểu cần thiết để chứng minh hành động.

## 15. Bảo vệ quyền riêng tư và thông tin nhạy cảm

Bằng chứng kiểm soát có thể chứa dữ liệu cá nhân, thông tin hành vi, địa chỉ mạng, định danh thiết bị hoặc nội dung trao đổi. Lưu giữ quá lâu hoặc mở quyền truy cập quá rộng có thể tạo rủi ro mới.

Các nguyên tắc cần áp dụng:

- Chỉ thu thập trường dữ liệu cần thiết để chứng minh hoặc điều tra.
- Phân loại và giới hạn truy cập theo vai trò, mục đích.
- Che hoặc loại bỏ dữ liệu không cần thiết khi tạo bản báo cáo.
- Mã hóa khi lưu và truyền theo mức độ nhạy cảm.
- Ghi nhận truy cập, xuất, chia sẻ và hủy.
- Rà soát quyền định kỳ và thu hồi quyền khi thay đổi vai trò.
- Đặt thời hạn theo căn cứ hợp lệ và hủy khi hết mục đích.
- Xem xét vị trí lưu, chuyển dữ liệu và điều khoản nhà cung cấp.

Nếu log có thể vô tình ghi token, mật khẩu, khóa hoặc dữ liệu cá nhân, tổ chức cần điều chỉnh cấu hình để hạn chế thu thập và bảo vệ các bản ghi đã tồn tại. Không nên sao chép nguyên trạng thông tin xác thực vào báo cáo kiểm toán.

## 16. Lưu giữ bằng chứng trên cloud và qua nhà cung cấp

Cloud và SaaS có thể tạo nhiều bản sao, snapshot, log và bản xuất ở các vùng hoặc dịch vụ khác nhau. Trách nhiệm lưu giữ cần được xác định trong kiến trúc và hợp đồng.

### Những điểm cần xác minh

- Ai sở hữu dữ liệu và bằng chứng?
- Nhà cung cấp lưu ở vùng nào và trong bao lâu?
- Có thể cấu hình retention lock hoặc immutable storage không?
- Nhà cung cấp có thể xóa hoặc thay đổi log không?
- Tổ chức có quyền xuất dữ liệu khi chấm dứt dịch vụ không?
- Có nhà thầu phụ tham gia lưu trữ không?
- Backup, snapshot và bản sao có cùng thời hạn không?
- Nhà cung cấp có thông báo khi thay đổi chính sách lưu giữ không?
- Có SLA về khả năng truy xuất và cung cấp bằng chứng không?
- Cách xử lý legal hold và yêu cầu cơ quan có thẩm quyền là gì?

### Rủi ro phụ thuộc

Nếu toàn bộ log, bản sao lưu và bằng chứng đều nằm trong cùng một tài khoản quản trị hoặc cùng nhà cung cấp, một sự cố có thể làm mất đồng thời cả dữ liệu vận hành và bằng chứng. Tổ chức cần xem xét bản sao độc lập, tách quyền quản trị, cơ chế xuất định kỳ và kiểm thử truy xuất.

### Kết thúc hợp đồng

Khi chuyển nhà cung cấp hoặc chấm dứt dịch vụ, cần xác định:

- Bằng chứng nào phải xuất trước khi quyền truy cập kết thúc.
- Định dạng và metadata cần giữ.
- Cách xác minh tính toàn vẹn sau khi xuất.
- Trách nhiệm lưu giữ sau khi chuyển giao.
- Thời hạn và bằng chứng hủy bản sao tại nhà cung cấp.
- Cách xử lý legal hold đang hiệu lực.

## 17. Vai trò và trách nhiệm

Evidence retention là trách nhiệm liên chức năng. Chủ sở hữu kiểm soát hiểu bằng chứng cần thiết; bộ phận records hoặc quản trị rủi ro quản lý lịch; CNTT vận hành kho; pháp chế và tuân thủ xác minh nghĩa vụ.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Chủ sở hữu kiểm soát | Xác định bằng chứng cần thiết, kỳ tạo và tiêu chí đầy đủ |
| Chủ sở hữu hồ sơ | Chịu trách nhiệm về phân loại, thời hạn và khả năng truy xuất |
| Quản trị rủi ro | Liên kết bằng chứng với rủi ro, kiểm soát và kế hoạch xử lý |
| An toàn thông tin/CISO | Xác định log, yêu cầu bảo vệ và bằng chứng kỹ thuật |
| CNTT/vận hành | Vận hành kho, sao lưu, phân quyền, giám sát và truy xuất |
| Records management | Duy trì taxonomy, lịch lưu giữ, hồ sơ hủy và quản lý vòng đời |
| Pháp chế | Tư vấn nghĩa vụ, tranh chấp, legal hold và phạm vi cung cấp |
| Tuân thủ | Theo dõi yêu cầu ngành, hợp đồng và nghĩa vụ lưu trữ |
| Quyền riêng tư/chủ sở hữu dữ liệu | Xem xét mục đích, tính cần thiết và giới hạn lưu dữ liệu |
| Quản lý nhà cung cấp | Đảm bảo điều khoản lưu giữ, truy xuất và hủy được thực hiện |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ và hiệu quả của quy trình |
| Người phê duyệt | Phê duyệt ngoại lệ, legal hold hoặc hủy theo thẩm quyền |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Chủ sở hữu hồ sơ/kiểm soát | CNTT/ATTT | Records | Pháp chế/tuân thủ | Quyền riêng tư | Cấp phê duyệt |
|---|---|---|---|---|---|---|
| Xác định loại bằng chứng | R | C | A/C | C | C | I |
| Xác định thời hạn | C | C | R | A/C | C | I |
| Vận hành kho lưu | I | R | A/C | I | C | I |
| Truy xuất và cung cấp | R | R | A/C | C | C | I |
| Áp dụng legal hold | C | R | R | A | C | I |
| Phê duyệt hủy | R | C | R | C | C | A theo quy chế |
| Xác minh hủy | C | R | A/C | I | C | I |
| Rà soát chính sách | C | C | R | C | C | A |

Ma trận cần được điều chỉnh theo cơ cấu tổ chức. Người vận hành kho không mặc nhiên có quyền quyết định mục đích hoặc thời hạn pháp lý của hồ sơ.

## 18. Ví dụ thực tế: lưu giữ bằng chứng rà soát quyền truy cập

Một tổ chức yêu cầu chủ sở hữu hệ thống rà soát quyền truy cập vào các ứng dụng trọng yếu mỗi quý. Kết quả rà soát được dùng để chứng minh kiểm soát quản lý truy cập và hỗ trợ kiểm toán.

### Bằng chứng cần tạo

- Danh sách tài khoản và quyền tại thời điểm bắt đầu kỳ.
- Phạm vi ứng dụng, hệ thống và nhóm tài khoản.
- Người thực hiện và người phê duyệt rà soát.
- Kết quả xác nhận quyền cần giữ, sửa hoặc thu hồi.
- Ticket xử lý quyền không phù hợp.
- Bằng chứng hoàn tất thu hồi hoặc điều chỉnh.
- Báo cáo ngoại lệ và quyết định chấp nhận nếu có.
- Thời điểm kết thúc và người xác nhận kỳ rà soát.

### Thiết kế lưu giữ

Chủ sở hữu kiểm soát xác định loại bằng chứng và kỳ thời gian. Records phối hợp pháp chế, tuân thủ và quản trị rủi ro để xác định thời hạn theo nghĩa vụ, chu kỳ kiểm toán và chính sách. Hồ sơ được lưu trong kho kiểm soát truy cập, có mã kỳ rà soát, metadata và log truy cập.

### Truy xuất kiểm toán

Khi kiểm toán chọn mẫu một ứng dụng, tổ chức có thể truy xuất hồ sơ của kỳ tương ứng, kiểm tra danh sách quyền, xác nhận của chủ sở hữu và ticket khắc phục. Nếu báo cáo chỉ có kết luận “đã rà soát” nhưng không có danh sách, phạm vi hoặc bằng chứng xử lý, hồ sơ chưa đủ để chứng minh toàn bộ hoạt động.

### Hết hạn và hủy

Khi hồ sơ hết thời hạn theo lịch, hệ thống đưa vào danh sách chờ hủy. Chủ sở hữu xác nhận không còn nhu cầu hoặc yêu cầu bảo toàn; records kiểm tra legal hold và nghĩa vụ còn lại; người có thẩm quyền phê duyệt hủy. Log hủy được lưu để chứng minh hồ sơ đã được xử lý theo chính sách.

## 19. Ví dụ thực tế: bảo toàn log khi có sự cố

Một hệ thống phát hiện tài khoản quản trị đăng nhập bất thường và truy cập dữ liệu khách hàng. Log IAM, VPN, máy chủ, cơ sở dữ liệu và SIEM có thể liên quan đến việc xác định phạm vi.

Đội ứng phó mở hồ sơ sự cố, xác định khoảng thời gian, tài khoản và hệ thống liên quan. Các nguồn log được bảo toàn trước khi hết vòng đời ghi đè. Người thu thập ghi thời điểm, công cụ, nguồn, phạm vi và hash nếu phù hợp. Bản gốc được lưu ở kho có quyền hạn chế; nhóm điều tra sử dụng bản sao làm việc.

Pháp chế và chủ sở hữu sự cố đánh giá có cần legal hold hay không. Nếu cần, thông báo được gửi đến các đơn vị và nhà cung cấp có dữ liệu liên quan, đồng thời tạm dừng tác vụ xóa tự động trong phạm vi. Mọi lần truy cập, xuất và bàn giao được ghi lại.

Sau khi điều tra và các nghĩa vụ kết thúc, hồ sơ được rà soát theo lịch. Những bản ghi không còn mục đích được hủy theo quy trình; hồ sơ hủy được lưu để chứng minh quyết định và hành động.

Ví dụ này cho thấy thời hạn log thông thường có thể không đủ cho một sự cố. Tổ chức cần khả năng kích hoạt bảo toàn kịp thời và có quy trình làm việc với nhà cung cấp.

## 20. Giám sát hiệu quả chương trình evidence retention

Các chỉ số giúp đánh giá liệu bằng chứng có được tạo, lưu, truy xuất và hủy theo chính sách hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ loại bằng chứng có lịch lưu giữ được phê duyệt | Mức độ bao phủ của chính sách | Cần xác định mẫu số từ danh mục kiểm soát |
| Tỷ lệ hồ sơ có metadata bắt buộc | Khả năng truy vết | Không chỉ đo số lượng tệp |
| Tỷ lệ bằng chứng truy xuất thành công | Khả năng đáp ứng kiểm toán và điều tra | Kiểm tra cả tính đọc được và đúng phạm vi |
| Thời gian trung bình tìm và cung cấp hồ sơ | Hiệu quả truy xuất | Phân tích theo loại và mức nhạy cảm |
| Tỷ lệ hồ sơ hết hạn được xử lý đúng hạn | Quản lý vòng đời | Phân biệt hủy và legal hold |
| Số hồ sơ bị mất hoặc thiếu | Chất lượng vận hành | Phân tích nguyên nhân và phạm vi |
| Số sai lệch tính toàn vẹn | Hiệu quả bảo vệ | Điều tra thay đổi trái phép hoặc lỗi hệ thống |
| Tỷ lệ legal hold được xác nhận bởi các bên liên quan | Khả năng bảo toàn | Theo dõi phản hồi và phạm vi |
| Tỷ lệ nhà cung cấp đáp ứng yêu cầu lưu giữ/hủy | Kiểm soát bên thứ ba | Dựa trên bằng chứng và điều khoản |
| Tỷ lệ hủy có xác nhận | Khả năng chứng minh việc hủy | Kiểm tra chất lượng hồ sơ hủy |

Không nên đặt mục tiêu giữ lại càng nhiều hồ sơ càng tốt. Chất lượng chương trình nằm ở việc giữ đúng bằng chứng, đúng thời hạn, đúng quyền và có thể truy xuất; đồng thời hủy có kiểm soát khi không còn căn cứ.

## 21. Rủi ro và sai lầm thường gặp

- **Không có lịch lưu giữ:** mỗi đơn vị tự quyết định, dẫn đến mất hồ sơ hoặc lưu quá mức.
- **Thời hạn không có mốc bắt đầu:** cùng một quy tắc được hiểu khác nhau giữa các đơn vị.
- **Coi backup là bằng chứng:** không kiểm tra metadata, tính toàn vẹn và khả năng truy xuất.
- **Lưu log nhưng không bảo vệ:** người có quyền cao có thể sửa hoặc xóa dấu vết.
- **Không giám sát nguồn log:** tổ chức không biết khi nguồn ngừng gửi hoặc bị thay đổi.
- **Chỉ lưu báo cáo tổng hợp:** mất dữ liệu nguồn cần thiết để xác minh.
- **Không lưu bối cảnh:** tệp không có kỳ, phạm vi, chủ sở hữu hoặc kiểm soát liên quan.
- **Không có legal hold:** hồ sơ bị xóa theo lịch khi đang có yêu cầu bảo toàn.
- **Legal hold quá rộng hoặc không được giải phóng:** lưu giữ quá mức và tạo rủi ro quyền riêng tư.
- **Không kiểm tra bản sao:** dữ liệu vẫn tồn tại trong snapshot, backup hoặc nhà thầu phụ sau khi xóa bản chính.
- **Quyền truy cập quá rộng:** bằng chứng nhạy cảm bị xem hoặc xuất trái phép.
- **Không kiểm thử truy xuất:** phát hiện kho lưu không đọc được khi cần kiểm toán.
- **Không ghi chain of custody:** khó chứng minh nguồn gốc và quá trình xử lý trong điều tra.
- **Không có bằng chứng hủy:** không thể chứng minh hồ sơ được xử lý đúng chính sách.
- **Phụ thuộc nhà cung cấp:** mất quyền truy xuất khi hợp đồng kết thúc hoặc nhà cung cấp thay đổi dịch vụ.
- **Lưu mọi thứ vô thời hạn:** làm tăng chi phí, bề mặt rủi ro và khả năng vi phạm nguyên tắc giới hạn lưu trữ.

## 22. Danh sách kiểm tra evidence retention

Trước khi phê duyệt hoặc rà soát chương trình lưu giữ, có thể xác nhận:

- Các loại bằng chứng cần thiết đã được xác định theo kiểm soát và nghĩa vụ.
- Mục đích, căn cứ và chủ sở hữu hồ sơ được ghi rõ.
- Lịch lưu giữ có mốc bắt đầu và thời hạn cụ thể.
- Phân loại thông tin và dữ liệu nhạy cảm đã được xem xét.
- Vị trí lưu, định dạng và metadata được xác định.
- Quyền truy cập, xuất, sửa và hủy được kiểm soát.
- Tính toàn vẹn, nguồn gốc và thời gian được bảo vệ.
- Bằng chứng kỹ thuật có nguồn thô hoặc bản sao phù hợp khi cần.
- Có quy trình legal hold và giải phóng hold.
- Có quy trình truy xuất, cung cấp và ghi nhận bàn giao.
- Có phương pháp hủy an toàn và hồ sơ xác nhận.
- Bản sao, backup và dữ liệu tại nhà cung cấp được quản lý.
- Khả năng truy xuất và khôi phục được kiểm thử.
- KPI và sai lệch được theo dõi, báo cáo.
- Lịch lưu giữ được rà soát khi nghĩa vụ hoặc hệ thống thay đổi.

## 23. Kết luận

Evidence retention bảo đảm bằng chứng kiểm soát được giữ đúng mục đích, đúng thời hạn, có thể truy xuất và được bảo vệ trong suốt vòng đời. Chương trình cần bắt đầu từ việc xác định kiểm soát nào cần chứng minh, loại bằng chứng nào phù hợp, nghĩa vụ nào áp dụng và ai chịu trách nhiệm.

Tổ chức cần duy trì lịch lưu giữ có mốc bắt đầu rõ ràng, bảo vệ tính toàn vẹn và nguồn gốc, giới hạn quyền truy cập, quản lý legal hold, kiểm soát nhà cung cấp và hủy an toàn khi hết mục đích. Backup không tự động thay thế bằng chứng; một tệp còn tồn tại cũng không đủ nếu thiếu phạm vi và ngữ cảnh. Khi lưu giữ được tích hợp với quản trị kiểm soát, quản lý hồ sơ, ứng phó sự cố và kiểm toán, tổ chức có thể giải trình bằng bằng chứng đáng tin cậy đồng thời giảm rủi ro do lưu trữ thiếu kiểm soát.
