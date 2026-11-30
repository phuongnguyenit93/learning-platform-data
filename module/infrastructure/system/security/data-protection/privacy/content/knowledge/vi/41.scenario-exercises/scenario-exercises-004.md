# Chia sẻ báo cáo cho đối tác

## 1. Mục tiêu tình huống

Chia sẻ báo cáo cho đối tác là hoạt động thường gặp trong vận hành dịch vụ: doanh nghiệp gửi báo cáo hiệu quả, chất lượng, mức sử dụng, tiến độ, sự cố hoặc kết quả chiến dịch cho một đơn vị bên ngoài. Báo cáo có thể chỉ chứa số liệu tổng hợp, nhưng cũng có thể chứa tên, mã tài khoản, email, nội dung yêu cầu hỗ trợ, vị trí, thông tin sức khỏe, lịch sử giao dịch hoặc dữ liệu được suy ra từ hành vi.

Một file Excel có vài dòng dữ liệu không tự động là an toàn. Một báo cáo tổng hợp theo nhóm nhỏ có thể cho phép đối tác suy ra một cá nhân; một mã đã thay tên có thể nối lại với hồ sơ nguồn; một bản PDF không có tên người vẫn có thể lộ qua metadata hoặc phần ghi chú. Chia sẻ đúng nội dung nhưng gửi nhầm người, mở liên kết công khai hoặc để quyền tải tồn tại lâu hơn mục đích cũng có thể gây rủi ro.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, bài thực hành này kết nối các nguyên tắc bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, thực thi quyền của chủ thể dữ liệu, **Privacy by Design**, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể xác định mục đích và vai trò các bên; giảm trường dữ liệu; đánh giá khả năng tái nhận diện; thiết kế phê duyệt, truyền, cấp quyền, lưu giữ và xóa báo cáo; xử lý gửi nhầm; đồng thời ghi bằng chứng có thể kiểm tra lại.

## 2. Tình huống xuyên suốt: báo cáo hiệu quả dịch vụ LearnBridge

### 2.1. Bối cảnh

LearnBridge là một nền tảng học tập giả lập. Công ty vận hành nền tảng ký hợp đồng với BrightPath, đối tác cung cấp chương trình hỗ trợ học tập cho một số trường. Theo kế hoạch đánh giá quý, BrightPath yêu cầu báo cáo gồm:

- Số học viên đăng ký và hoàn tất khóa học.
- Tỷ lệ hoàn thành bài tập theo khóa và nhóm lớp.
- Danh sách học viên cần hỗ trợ do không hoạt động gần đây.
- Điểm đánh giá, số lần đăng nhập và ghi chú của giáo viên.
- Email và số điện thoại để BrightPath chủ động liên hệ.

Nhóm sản phẩm dự kiến xuất CSV từ data warehouse rồi gửi qua email. File có thể có vài nghìn dòng. Đội dữ liệu đề xuất thêm tên, mã học viên, trường, lớp và lịch sử bài làm để đối tác tiện phân tích. Bộ phận quyền riêng tư nhận yêu cầu rà soát trước khi chia sẻ.

Đây là **tình huống hoàn toàn giả lập**. Tên tổ chức, đối tác, dữ liệu và yêu cầu không mô tả hệ thống hoặc hợp đồng thật.

### 2.2. Vì sao yêu cầu cần xem xét?

Yêu cầu trộn nhiều mục đích:

| Nội dung yêu cầu | Mục đích có thể có | Vấn đề cần làm rõ |
| --- | --- | --- |
| Số đăng ký và hoàn tất | Đo kết quả chương trình | Có thể dùng số liệu tổng hợp thay danh sách từng học viên? |
| Tỷ lệ hoàn thành bài tập | Đánh giá tiến độ | Nhóm lớp nhỏ có làm lộ kết quả cá nhân? |
| Danh sách không hoạt động | Liên hệ hỗ trợ | Đối tác có trách nhiệm liên hệ không; cần trường nào? |
| Điểm và lịch sử đăng nhập | Phân tích hiệu quả | Có cần điểm chi tiết và dấu thời gian? |
| Ghi chú giáo viên | Hiểu bối cảnh cần hỗ trợ | Ghi chú tự do có thể chứa thông tin nhạy cảm. |
| Email/số điện thoại | Liên hệ người học | Có thể dùng luồng liên hệ có kiểm soát thay file đại trà? |

**Không nên phê duyệt cả gói dữ liệu chỉ vì một phần báo cáo có ích.** Tách từng mục đích, người nhận, trường dữ liệu và kết quả mong muốn. Một phần có thể chia sẻ dưới dạng tổng hợp; phần khác cần quy trình riêng; có phần không cần thiết và nên loại bỏ.

## 3. Bước đầu tiên: xác định vai trò của các bên

Trước khi chọn định dạng báo cáo, cần xác định ai quyết định mục đích và phương tiện của từng hoạt động. Tên gọi “đối tác”, “nhà cung cấp” hoặc “đơn vị triển khai” không tự quyết định vai trò xử lý dữ liệu.

| Vai trò khái quát | Cách hiểu | Câu hỏi kiểm tra |
| --- | --- | --- |
| Bên quyết định mục đích và phương tiện (controller trong một số khuôn khổ pháp lý) | Quyết định vì sao và các phương tiện cơ bản nào được dùng | Ai quyết định mục đích báo cáo, nhóm người, trường, người nhận và thời hạn? |
| Bên xử lý theo chỉ dẫn (processor) | Xử lý thay mặt bên quyết định theo chỉ dẫn và thỏa thuận | Đối tác chỉ thực hiện dịch vụ được giao hay tự quyết mục đích độc lập? |
| Bên nhận độc lập | Nhận dữ liệu và tự quyết một hoạt động xử lý riêng | Đối tác dùng báo cáo cho phân tích hoặc liên hệ theo mục đích riêng? |
| Bên cùng quyết định | Hai hay nhiều bên cùng quyết định mục đích/phương tiện thiết yếu | Các bên cùng thiết kế hoạt động hay mỗi bên quyết định phần riêng? |

Tên và định nghĩa pháp lý chính xác phụ thuộc quy định áp dụng. Cần phân tích **theo hoạt động cụ thể**, không chỉ theo tên công ty hoặc điều khoản hợp đồng mẫu.

### 3.1. Áp dụng vào LearnBridge

Hãy đặt các câu hỏi:

1. Hai bên cùng quyết định chỉ tiêu đánh giá chương trình hay BrightPath tự yêu cầu sau khi hợp đồng bắt đầu?
2. BrightPath chỉ liên hệ hỗ trợ theo chỉ dẫn hay tự chọn học viên, nội dung liên hệ và kênh?
3. Dữ liệu học tập có được BrightPath dùng cho báo cáo riêng hoặc kết hợp nguồn khác?
4. Ai trả lời yêu cầu truy cập, sửa hoặc xóa dữ liệu của học viên đã được chia sẻ?
5. Ai chịu trách nhiệm thông báo, bảo mật, lưu giữ, xử lý sự cố và xóa?

Một đối tác có thể là bên xử lý cho công việc hỗ trợ, nhưng là bên quyết định độc lập cho thống kê sản phẩm của chính họ. Cần lập mapping vai trò **theo từng mục đích** và được người có thẩm quyền xác nhận.

**Không tự kết luận BrightPath là processor hay controller** chỉ từ mô tả tình huống. Đề bài chưa cung cấp hợp đồng, quyết định thực tế và luật áp dụng; đó là thông tin cần xác minh.

## 4. Bước hai: xác định mục đích và điều kiện chia sẻ

Chia sẻ dữ liệu là một hoạt động xử lý. Cần xác định mục đích cụ thể, căn cứ hoặc điều kiện xử lý, nhóm chủ thể dữ liệu, phạm vi dữ liệu, người nhận, cách sử dụng, thời hạn, minh bạch và quyền liên quan.

| Mục đích | Dữ liệu dự kiến tối thiểu | Quyết định sơ bộ |
| --- | --- | --- |
| Báo cáo số đăng ký/hoàn tất | Khóa học, kỳ báo cáo, số lượng tổng hợp | Ưu tiên tổng hợp; kiểm nhóm nhỏ. |
| Tỷ lệ hoàn thành | Khóa, nhóm đủ lớn, số lượng và tỷ lệ | Chỉ chia sẻ sau khi đánh giá nguy cơ suy ra cá nhân. |
| Xác định người cần hỗ trợ | Mã tham chiếu và trạng thái hỗ trợ | Cần mục đích rõ, thẩm quyền người nhận, dữ liệu tối thiểu. |
| Chia sẻ điểm chi tiết | Có thể không cần cho báo cáo tổng thể | Chưa phê duyệt; xem mức tổng hợp. |
| Ghi chú giáo viên | Có thể chứa thông tin riêng tư của trẻ/gia đình | Không đưa vào báo cáo chung; xem riêng nhu cầu và điều kiện. |
| Email/số điện thoại | Kênh liên hệ cá nhân | Chưa phê duyệt đến khi làm rõ điều kiện và người liên hệ. |

Không dùng một căn cứ chung cho mọi mục đích. Điều kiện chia sẻ số liệu tổng hợp có thể khác điều kiện chuyển email để đối tác liên hệ từng học viên. Việc có hợp đồng dịch vụ không tự cho phép gửi mọi dữ liệu khác. Sự đồng ý cũng không phải công cụ mặc định để hợp thức hóa yêu cầu vượt quá cần thiết.

## 5. Bước ba: giảm dữ liệu trước khi xuất

**Data minimization** giới hạn dữ liệu ở mức phù hợp và cần thiết cho mục đích. Không phải đối tác muốn trường nào cũng nên được đưa vào báo cáo; cũng không phải dữ liệu có sẵn trong data warehouse thì có thể sử dụng.

| Trường được yêu cầu | Có cần cho báo cáo tổng thể? | Phương án ưu tiên |
| --- | --- | --- |
| Tên học viên | Thường không | Loại bỏ. |
| Mã học viên | Không cần cho tổng số; có thể cần cho danh sách hỗ trợ đã duyệt | Chỉ dùng mã tham chiếu giới hạn nếu thực sự cần. |
| Trường/lớp | Có thể cần phân nhóm | Dùng cấp nhóm đủ lớn; tránh tổ hợp quá chi tiết. |
| Khóa học | Thường cần | Giữ mã/tên khóa ở mức cần. |
| Ngày đăng nhập chính xác | Thường không cần | Dùng khoảng thời gian hoặc trạng thái chuẩn hóa. |
| Điểm từng bài | Có thể quá chi tiết | Dùng tỷ lệ, dải điểm hoặc chỉ báo tổng hợp. |
| Ghi chú tự do | Thường không cần cho KPI | Loại khỏi báo cáo; nếu có nhu cầu hỗ trợ riêng thì rà soát độc lập. |
| Email/số điện thoại | Chỉ cần cho luồng liên hệ được phê duyệt | Dùng cổng liên hệ hoặc quy trình chuyển giao có kiểm soát. |
| IP/ID thiết bị | Không cần cho báo cáo hiệu quả học tập thông thường | Loại khỏi file. |

### 5.1. Ví dụ báo cáo tổng hợp sau giảm thiểu

~~~csv
quarter,course_ref,learner_group,registered_count,completed_count,completion_rate
2026-Q3,COURSE-A,GROUP-LARGE-01,240,198,82.5
2026-Q3,COURSE-B,GROUP-LARGE-02,180,135,75.0
~~~

Giá trị là giả lập. Bảng vẫn cần kiểm xem learner_group có đủ lớn và có thể liên kết với roster mà BrightPath đã biết hay không. Nếu nhóm chỉ có một học viên, tỷ lệ 100% có thể tiết lộ kết quả cá nhân dù không có tên.

### 5.2. Một báo cáo không nhất thiết phải là một file

Nếu đối tác chỉ cần liên hệ một số học viên:

- LearnBridge có thể giữ dữ liệu liên hệ và gửi lời mời theo quy trình được phê duyệt.
- Đối tác gửi yêu cầu hỗ trợ kèm mã tham chiếu; LearnBridge kiểm tra phạm vi rồi điều phối.
- Cổng đối tác có thể hiển thị trường đã giới hạn theo vai trò.
- Báo cáo tổng hợp được chia riêng khỏi danh sách định danh, với owner và quyền khác nhau.

Giảm số bản sao giúp thu hẹp bề mặt rủi ro và đơn giản hóa quản lý quyền, lưu giữ và xóa.

## 6. Bước bốn: đánh giá tổng hợp, giả danh hóa và nguy cơ tái nhận diện

### 6.1. Tổng hợp không đồng nghĩa luôn vô danh

Một bảng không có tên vẫn có thể nhận diện cá nhân khi nhóm chỉ có một hoặc hai người; tổ hợp trường lớp, khóa học, thời gian và sự kiện đủ đặc thù; đối tác có roster để đối chiếu; hoặc các kỳ báo cáo liên tiếp cho phép tính hiệu số và suy ra người mới tham gia.

Đánh giá báo cáo cùng với **nguồn dữ liệu khác người nhận có thể biết**, tần suất báo cáo, mức độ chi tiết và khả năng yêu cầu nhiều lát cắt chồng lấn.

### 6.2. Giả danh hóa không xóa nghĩa vụ quản trị

Thay tên bằng mã LEARNER-001 giảm lộ định danh trực tiếp, nhưng đối tác có thể nối lại nếu có bảng mapping hoặc nguồn khác. Mã ổn định cũng cho phép theo dõi cùng một người qua nhiều kỳ.

Nếu cần đối soát theo thời gian, hãy xác định lý do dùng cùng mã; cân nhắc mã riêng theo đối tác hoặc mục đích; giữ bảng ánh xạ ở hệ thống riêng có thẩm quyền; giới hạn người tra cứu; audit thao tác và xác định thời hạn tồn tại của mã.

**Pseudonymized data vẫn có thể là dữ liệu cá nhân** nếu có thể liên kết lại theo bối cảnh. Không ghi là anonymous chỉ vì xóa tên hoặc thay ID.

### 6.3. Chọn ngưỡng nhóm theo rủi ro

Không có kích thước nhóm chung bảo đảm vô danh cho mọi dữ liệu. Ngưỡng phù hợp phụ thuộc tính nhạy cảm, kiến thức nền của người nhận, mức chi tiết, khả năng liên kết và các truy vấn có thể lặp lại.

Quy trình thận trọng:

1. Xác định nhóm nhỏ nhất có thể xuất hiện.
2. Kiểm tra người nhận có roster hoặc nguồn khác để nhận diện thành viên không.
3. Gộp nhóm, giảm độ chi tiết thời gian hoặc bỏ chiều phân tích rủi ro.
4. Giới hạn truy vấn chồng lấn và tần suất xuất nếu có thể suy ra thông tin.
5. Kiểm thử trường hợp nhóm nhỏ và cá nhân nổi bật.

Không chỉ kiểm ngưỡng số lượng. Một nhóm nhiều người vẫn có thể làm lộ một người nếu thuộc tính của hầu hết thành viên đã biết và chỉ còn một cá nhân chưa biết.

## 7. Bước năm: kiểm soát nơi nhận và cách truyền báo cáo

Khi nội dung được duyệt, cần kiểm soát **ai nhận, nhận qua kênh nào, ai có thể mở, có thể tải/chuyển tiếp không và quyền còn hiệu lực bao lâu**.

### 7.1. Kiểm người nhận

- Xác minh người nhận đại diện đúng tổ chức và đang làm nhiệm vụ liên quan.
- Không dùng danh sách email cũ trong chuỗi thư làm bằng chứng duy nhất.
- Kiểm tra nhóm phân phối, quyền trong cổng chia sẻ và tài khoản dịch vụ.
- Tách quyền xem báo cáo tổng hợp khỏi quyền xem danh sách hỗ trợ định danh.
- Khi đầu mối thay đổi, thu hồi quyền cũ và xác nhận quyền mới.

### 7.2. Chọn kênh chia sẻ

| Kênh | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Email đính kèm | Gửi nhầm, forward, lưu bản sao, mailbox bị chiếm | Kiểm recipient, bảo vệ file phù hợp, phê duyệt và giới hạn dữ liệu. |
| Liên kết chia sẻ | Quyền anyone-with-link, tải hoặc truy cập sau khi hết mục đích | Chỉ định danh người nhận, expiration, thu hồi và audit. |
| Cổng đối tác | Tài khoản chung, quyền quá rộng, export ngoài kiểm soát | SSO/MFA theo rủi ro, RBAC, tenant isolation, log và review. |
| API | Token dài hạn, endpoint sai, payload vượt schema | Authentication, authorization từng đối tượng, TLS, allowlist và audit. |
| SFTP/kênh truyền tệp | Credential dùng chung, thư mục sai, tệp tồn tại lâu | Danh tính riêng, folder scope, mã hóa, retention và xác nhận nhận/xóa. |

Không có kênh nào tự an toàn chỉ nhờ tên gọi. Cần kiểm cả cấu hình và cách sử dụng.

### 7.3. Metadata và nội dung phụ của báo cáo

Trước khi gửi, kiểm tra tên file, tên sheet, tab/hàng/cột ẩn, công thức, comment, tracked changes, metadata tác giả, đường dẫn nội bộ, pivot cache, chart data, external links, trang phụ và header/footer.

Một file đã xóa cột email nhưng sheet ẩn hoặc pivot cache vẫn giữ email. Nên xuất từ nguồn sạch hoặc kiểm tra các thành phần phụ trước khi phát hành.

## 8. Bước sáu: retention và xóa sau chia sẻ

Mỗi báo cáo phải có **mục đích, owner và thời hạn**. Không nên gửi file rồi để người nhận giữ vô thời hạn.

Trước khi chia sẻ, xác định:

1. Đối tác được giữ báo cáo đến khi nào hoặc đến sự kiện nào?
2. Bản sao trong email, download, cache, BI và backup được xử lý ra sao?
3. Đối tác có được dùng báo cáo cho mục đích khác hoặc chuyển cho bên khác không?
4. Ai xác nhận xóa hoặc hạn chế sử dụng khi mục đích kết thúc?
5. Nếu phải giữ một phần dữ liệu vì nghĩa vụ hoặc tranh chấp, phần nào, lý do và quyền được giới hạn ra sao?

### 8.1. Xác nhận xóa có bằng chứng

Một lời nhắn “đã xóa file” có thể chưa đủ nếu báo cáo còn trong thư mục tải xuống, mailbox của nhiều người, kho tệp, BI, backup, email chuyển tiếp hoặc bản xuất mới tạo từ báo cáo cũ. Quy trình phải được xác định trong thỏa thuận và năng lực hệ thống. Có thể yêu cầu xác nhận xóa hoặc bằng chứng phù hợp, đồng thời hiểu rõ bản sao mà đối tác có nghĩa vụ phải giữ.

Không cam kết “xóa hoàn toàn khỏi mọi hệ thống ngay lập tức” nếu backup, hệ thống nhận hoặc nghĩa vụ giữ chưa được kiểm soát. Mô tả chính xác chính sách, phạm vi, mốc thời gian và ngoại lệ.

## 9. Quyền của chủ thể dữ liệu và minh bạch

Khi báo cáo có dữ liệu cá nhân, tổ chức cần xem xét cách cá nhân được thông tin về mục đích, bên nhận, lựa chọn và quyền liên quan theo quy định áp dụng.

Hãy kiểm tra:

- Người học đã được thông tin về việc chia sẻ cho đối tác hoặc nhóm đối tác phù hợp chưa?
- Mục đích liên hệ hỗ trợ có được giải thích riêng với mục đích báo cáo tổng hợp không?
- Có cần lựa chọn hoặc sự đồng ý cho hoạt động nào không?
- Khi người học yêu cầu truy cập, sửa hoặc xóa, ai điều phối dữ liệu đã chia sẻ?
- Nếu người học là trẻ em, ai có thẩm quyền đại diện và cách bảo vệ lợi ích/an toàn của trẻ ra sao?
- Người nhận có thể dùng báo cáo để quyết định ảnh hưởng cá nhân không; rủi ro và quyền liên quan đã được xem xét chưa?

Thông báo chung “chúng tôi có thể chia sẻ dữ liệu với đối tác” có thể chưa giải thích đủ. Nội dung cần phù hợp hoạt động thực tế: nhóm người nhận, mục đích, loại dữ liệu, cách sử dụng và kênh thực hiện quyền. Nội dung cuối cần được rà soát theo vai trò, hợp đồng, loại dữ liệu và luật liên quan.

## 10. Bước bảy: đánh giá rủi ro trước phê duyệt

| Yếu tố | Câu hỏi | Ví dụ rủi ro |
| --- | --- | --- |
| Tính nhạy cảm | Có dữ liệu sức khỏe, trẻ em, tài chính hoặc đánh giá cá nhân? | Tiết lộ có hậu quả lớn. |
| Độ chi tiết | Cấp người, lớp, nhóm hay tổng hợp? | Nhóm nhỏ làm lộ cá nhân. |
| Khả năng liên kết | Người nhận có roster hoặc dữ liệu ngoài để đối chiếu? | Mã giả danh bị nối về danh tính. |
| Phạm vi người nhận | Một đầu mối hay nhiều nhóm/tài khoản? | Nhiều bản sao, khó thu hồi. |
| Quyền sử dụng | Có được xem, xuất, chuyển tiếp hoặc kết hợp? | Dùng dữ liệu cho mục đích mới. |
| Kênh truyền | Có kiểm danh tính, mã hóa, expiration và audit? | Gửi nhầm hoặc liên kết công khai. |
| Retention | Có bao nhiêu bản sao và thời hạn? | File tồn tại sau khi kết thúc dịch vụ. |
| Tác động cá nhân | Báo cáo có thể dẫn đến đánh giá hoặc quyết định bất lợi? | Học viên bị phân loại sai. |

Nếu hoạt động đáp ứng tiêu chí phải đánh giá tác động quyền riêng tư theo luật/chính sách áp dụng, cần thực hiện quy trình tương ứng trước khi triển khai. Không kết luận mọi báo cáo đều bắt buộc DPIA; cũng không bỏ qua đánh giá khi bối cảnh cho thấy rủi ro cao.

## 11. Quy trình quyết định chia sẻ

~~~mermaid
flowchart TD
    A[Đối tác gửi yêu cầu] --> B[Xác định mục đích và vai trò]
    B --> C{Mục đích và điều kiện đã rõ?}
    C -- Chưa --> X[Giữ yêu cầu chờ làm rõ]
    C -- Rõ --> D[Kiểm kê trường và nguồn]
    D --> E[Giảm thiểu, tổng hợp hoặc giả danh hóa]
    E --> F[Đánh giá tái nhận diện và tác động]
    F --> G{Phạm vi phù hợp?}
    G -- Không --> H[Loại trường, đổi định dạng hoặc từ chối phần yêu cầu]
    H --> E
    G -- Có --> I[Phê duyệt nội dung và người nhận]
    I --> J[Truyền qua kênh được kiểm soát]
    J --> K[Theo dõi truy cập, retention và quyền dữ liệu]
    K --> L[Hết mục đích: thu hồi và xử lý bản sao]
    L --> M[Đối soát và lưu bằng chứng]
~~~

### 11.1. Quyết định sơ bộ cho LearnBridge

| Hạng mục | Quyết định sơ bộ | Việc cần hoàn thành |
| --- | --- | --- |
| Số đăng ký/hoàn tất | Có thể chia sẻ tổng hợp | Kiểm nhóm nhỏ, kỳ và chiều phân tích. |
| Tỷ lệ theo nhóm lớp | Có điều kiện | Gộp nhóm hoặc giảm chi tiết. |
| Danh sách không hoạt động | Tách luồng xem xét | Xác minh mục đích, vai trò, dữ liệu tối thiểu và quyền liên hệ. |
| Điểm từng bài | Chưa đủ cơ sở | Chứng minh tính cần thiết; xem mức tổng hợp. |
| Ghi chú giáo viên | Không đưa vào báo cáo chung | Nếu cần riêng, rà soát dữ liệu nhạy cảm và thẩm quyền. |
| Email/số điện thoại | Chưa phê duyệt | Làm rõ điều kiện, người nhận và phương án liên hệ. |

Đây là kết luận sơ bộ trên thông tin tình huống, không phải quyết định pháp lý. Chỉ phát hành sau khi các điểm cần xác minh và phê duyệt đã được xử lý.

## 12. Mẫu manifest cho một lần chia sẻ

~~~yaml
share_id: SHARE-EXAMPLE-2026-Q3-01
activity_id: partner_learning_summary
report_ref: report-aggregate-v1
purpose: đánh giá kết quả chương trình học tập theo nhóm
sender_owner: learnbridge-data-owner
recipient_org: BrightPath
recipient_contact_role: approved-program-reviewer
data_scope:
  - quarter
  - course_ref
  - learner_group
  - registered_count
  - completed_count
  - completion_rate
excluded_fields:
  - learner_name
  - email
  - phone
  - free_text_teacher_notes
  - exact_login_timestamp
delivery_channel: authenticated-partner-portal
access_expiry: "2026-12-31"
retention_policy_ref: RET-PARTNER-EXAMPLE-02
approval_ref: APPROVAL-EXAMPLE-17
status: approved-for-example
~~~

Tất cả dữ liệu là giả lập. Manifest phân biệt file được tạo, file được duyệt và file thực tế đã gửi. Khi tạo file mới sau chỉnh sửa, cần xác minh checksum/phiên bản hoặc cơ chế tương đương để bảo đảm đúng bản đã duyệt được truyền đi.

Manifest không thay hợp đồng, vai trò pháp lý, căn cứ xử lý, thông báo hoặc nghĩa vụ theo luật. Nó giúp truy vết nội dung nào được phép chia sẻ, với ai, vì sao, khi nào và trong giới hạn nào.

## 13. Thỏa thuận và điều kiện xử lý với đối tác

Khi hoạt động cần thỏa thuận hoặc điều khoản xử lý dữ liệu, nội dung được xác định theo vai trò và luật áp dụng. Các chủ đề có thể cần đề cập:

- Mục đích, loại dữ liệu, nhóm chủ thể và thao tác được phép.
- Chỉ dẫn xử lý và giới hạn dùng cho mục đích khác.
- Người được phép truy cập, yêu cầu bảo mật và quản lý tài khoản.
- Bên xử lý tiếp theo, phê duyệt và cơ chế quản lý thay đổi.
- Vị trí xử lý, chuyển dữ liệu và biện pháp liên quan.
- Hỗ trợ thực hiện quyền của chủ thể dữ liệu.
- Thông báo/phối hợp khi có sự cố.
- Retention, hoàn trả, xóa và bằng chứng khi kết thúc.
- Quyền kiểm tra, cung cấp thông tin và xử lý vi phạm thỏa thuận.

Nếu đối tác là bên quyết định độc lập cho mục đích riêng, thỏa thuận và thông báo phải phản ánh đúng quan hệ đó. Không gọi một bên là processor chỉ để né việc làm rõ mục đích và trách nhiệm.

## 14. Tình huống sai sót: báo cáo được gửi nhầm

### 14.1. Diễn biến

Một nhân viên LearnBridge xuất báo cáo hỗ trợ có mã học viên và email. Nhân viên gửi tới địa chỉ có tên gần giống đầu mối BrightPath nhưng thuộc tổ chức khác. Email đã được gửi; chưa biết người nhận đã mở hoặc tải file chưa.

### 14.2. Hành động ngay

1. Báo qua kênh ứng cứu nội bộ; ghi thời điểm phát hiện, người báo, file/phiên bản, người nhận và kênh.
2. Nếu dùng liên kết, thu hồi quyền hoặc vô hiệu hóa trong phạm vi kiểm soát. Nếu là tệp đính kèm, liên hệ người nhận qua quy trình được duyệt để yêu cầu không mở/chuyển tiếp và xóa; không giả định họ chưa xem.
3. Bảo toàn bằng chứng tối thiểu: email header, share audit, checksum file và log liên quan.
4. Xác định nhóm chủ thể, loại dữ liệu, số bản ghi, độ nhạy cảm và khả năng gây ảnh hưởng.
5. Đánh giá đây có phải sự cố dữ liệu cá nhân không, nghĩa vụ thông báo cho ai và mốc thời gian nào theo luật/vai trò áp dụng.
6. Phối hợp qua đầu mối được xác minh; giới hạn chia sẻ thêm trong thời gian điều tra.
7. Sửa quy trình recipient verification, review file và cơ chế chia sẻ sau xử lý.

### 14.3. Điều không nên làm

- Không xóa email hoặc log để che dấu sai sót.
- Không gửi file khác chứa thêm dữ liệu để “giải thích” khi chưa được phê duyệt.
- Không khẳng định “không có rủi ro vì file có mật khẩu” khi chưa đánh giá mật khẩu, người nhận và dữ liệu.
- Không chờ biết chắc người nhận đã mở file mới báo quy trình sự cố.
- Không tự đặt hạn thông báo chung; xác định nghĩa vụ thực tế theo vai trò và quy định.

### 14.4. Bản ghi timeline mẫu

| Thời điểm | Sự kiện | Bằng chứng cần giữ |
| --- | --- | --- |
| 09:05 | Nhân viên phát hiện email gửi sai | Incident ref, email header, file version |
| 09:12 | Báo sự cố tới đầu mối nội bộ | Ticket và người tiếp nhận |
| 09:18 | Thu hồi link chia sẻ nếu có | Share audit và kết quả xác minh |
| 09:25 | Xác minh người nhận thực tế | Directory/recipient validation |
| 09:40 | Bắt đầu đánh giá dữ liệu và chủ thể bị ảnh hưởng | Data manifest và nguồn |
| Sau đó | Quyết định xử lý/thông báo/đóng | Người phê duyệt, căn cứ và bằng chứng |

Các thời điểm chỉ minh họa. Timeline thực tế phải phân biệt **lúc gửi, lúc phát hiện, lúc tiếp nhận, lúc xác minh và lúc biện pháp có hiệu lực**.

## 15. Phân vai trong quy trình chia sẻ

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| Business owner | Giải thích mục đích nghiệp vụ và nhu cầu của đối tác. |
| Data owner/steward | Xác định trường, nguồn, phân loại và tính tối thiểu. |
| Privacy/legal owner | Rà vai trò, điều kiện xử lý, minh bạch, quyền và rủi ro. |
| Security | Xem kênh truyền, quyền, mã hóa, logging và ứng phó sự cố. |
| Partner/vendor manager | Xác minh tổ chức, đầu mối, hợp đồng và quyền bên nhận. |
| Engineering/data platform | Tạo báo cáo theo data contract, hạn chế field và cung cấp bằng chứng. |
| Approver | Phê duyệt đúng thẩm quyền, phạm vi và ngoại lệ. |
| Sender/operator | Kiểm phiên bản cuối, người nhận, kênh và manifest. |

Người tạo file không nên tự quyết tất cả khía cạnh. Với dữ liệu nhạy cảm hoặc chia sẻ quy mô lớn, nên phân tách vai trò tạo, rà soát và phê duyệt theo rủi ro.

## 16. Ma trận kiểm tra trước khi gửi

| Nhóm | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Mục đích | Báo cáo phục vụ mục đích cụ thể đã xác định? | Request, owner approval, activity ref |
| Vai trò | Vai trò từng bên được xác định theo hoạt động? | Hợp đồng, mô tả công việc, quyết định |
| Điều kiện xử lý | Đã xác minh điều kiện chia sẻ phù hợp? | Policy/legal review ref |
| Data minimization | Mỗi trường có cần cho mục đích? | Data dictionary, field review, export schema |
| Tái nhận diện | Nhóm nhỏ/tổ hợp có thể lộ cá nhân? | Risk assessment, test mẫu |
| Người nhận | Danh tính, tổ chức, vai trò và quyền đã kiểm? | Recipient validation, access list |
| Kênh | Truyền và tải có được kiểm soát? | Channel config, link expiry, API policy |
| File hygiene | Sheet/metadata/comment/hidden data đã kiểm? | Export check hoặc scan result |
| Retention | Có thời hạn và phương pháp xử lý bản sao? | Retention policy, agreement, deletion plan |
| Quyền dữ liệu | Có đường xử lý yêu cầu hợp lệ? | DSR workflow, owner mapping |
| Vendor/transfer | Bên nhận và vị trí xử lý phù hợp? | Vendor review, transfer assessment khi áp dụng |
| Phê duyệt | Đúng người duyệt đúng phiên bản? | Approval record và manifest |

**Điều kiện dừng:** chưa rõ mục đích/vai trò, chưa xác định được người nhận, phát hiện dữ liệu vượt phạm vi, nguy cơ tái nhận diện chưa xử lý hoặc thiếu phê duyệt cần thiết thì không phát hành theo luồng dự kiến.

## 17. Các lỗi phổ biến và bài học

| Sai lầm | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Gửi toàn bộ dữ liệu vì đối tác nói “cần phân tích” | Chia sẻ quá mức | Hỏi đầu ra nghiệp vụ và kiểm từng trường. |
| Gọi đối tác là processor theo tên hợp đồng | Vai trò thực tế có thể khác | Phân tích ai quyết định mục đích/phương tiện. |
| Xóa tên nhưng giữ mã ổn định | Có thể nối lại cá nhân | Đánh giá giả danh hóa và nguồn liên kết. |
| Chỉ kiểm tổng số dòng | Nhóm nhỏ có thể làm lộ cá nhân | Kiểm nhóm nhỏ, knowledge nền và truy vấn chồng lấn. |
| Gửi email tới danh sách dài | Khó thu hồi, nhiều bản sao | Cổng xác thực, quyền tối thiểu và thời hạn. |
| Không kiểm sheet ẩn/metadata | Dữ liệu đã loại vẫn có thể tồn tại | Xuất bản sạch và kiểm toàn file. |
| Không có ngày hết hạn | Báo cáo bị giữ vô thời hạn | Retention policy và đối soát xóa. |
| Chỉ sửa thông báo thay vì sửa luồng sai | Hành vi vẫn không phù hợp | Đánh giá lại mục đích, điều kiện, quyền và thiết kế. |
| Không theo dõi yêu cầu xóa của đối tác | Không biết bản sao đã được xử lý | Xác nhận và lưu bằng chứng. |
| Không ghi người duyệt/phiên bản | Không truy vết nội dung đã gửi | Manifest, version/checksum và approval record. |

## 18. Bài tập ra quyết định

Hãy chọn một hướng: **chia sẻ tổng hợp**, **chia sẻ có điều kiện sau rà soát**, **tách quy trình**, **yêu cầu thêm thông tin** hoặc **từ chối phần không cần thiết**.

### Tình huống A — KPI theo nhóm lớn

BrightPath chỉ cần số đăng ký và hoàn tất theo khóa, quý và khu vực. Không cần danh sách cá nhân.

**Gợi ý:** Có thể chia sẻ tổng hợp nếu kiểm nhóm nhỏ, khả năng đối chiếu, mục đích và người nhận. Giảm trường và ghi rõ kỳ/phạm vi.

### Tình huống B — Danh sách học viên không hoạt động

Đối tác muốn biết học viên nào chưa đăng nhập để gọi điện hỗ trợ.

**Gợi ý:** Tách thành hoạt động liên hệ hỗ trợ; xác minh vai trò/điều kiện, người được phép liên hệ, dữ liệu tối thiểu và minh bạch áp dụng. Cân nhắc LearnBridge thực hiện liên hệ mà không chuyển email/điện thoại.

### Tình huống C — Ghi chú giáo viên

Đối tác muốn mọi ghi chú để “hiểu hoàn cảnh từng học viên”.

**Gợi ý:** Chưa chia sẻ. Ghi chú tự do có thể chứa thông tin sức khỏe, gia đình hoặc dữ liệu của người khác. Cần xác định nhu cầu cụ thể, trường cần thiết, điều kiện, thẩm quyền và phương án giảm dữ liệu.

### Tình huống D — Một nhóm có hai học viên

Báo cáo không có tên, nhưng một nhóm chỉ có hai người và đối tác đã biết một người nghỉ học.

**Gợi ý:** Có thể suy ra trạng thái người còn lại. Gộp nhóm, bỏ chiều phân tích hoặc trì hoãn chia sẻ cho đến khi rủi ro được xử lý.

### Tình huống E — Dùng báo cáo để huấn luyện mô hình

BrightPath muốn dùng điểm và lịch sử bài làm trong báo cáo quý để huấn luyện mô hình gợi ý khóa học riêng.

**Gợi ý:** Đây là mục đích mới. Đánh giá lại mục đích, vai trò, điều kiện xử lý, minh bạch, độ nhạy cảm, quyền và tác động. Phê duyệt báo cáo KPI không đồng nghĩa chấp thuận training.

### Tình huống F — Gửi nhầm email

Nhân viên gửi báo cáo có mã học viên và email tới một tổ chức khác do nhập sai địa chỉ.

**Gợi ý:** Kích hoạt quy trình sự cố, thu hồi link nếu có, bảo toàn bằng chứng, xác định phạm vi và đánh giá nghĩa vụ thông báo. Không xóa dấu vết hoặc mặc định người nhận chưa mở.

## 19. Checklist vận hành theo từng lần chia sẻ

Trước khi nhấn Send hoặc bật quyền:

- [ ] Có yêu cầu chia sẻ và business owner chịu trách nhiệm.
- [ ] Mục đích, phạm vi và vai trò từng bên được xác định.
- [ ] Điều kiện xử lý và nghĩa vụ minh bạch được rà soát.
- [ ] Danh mục field giới hạn cho mục đích; không có dữ liệu thừa hoặc secret.
- [ ] Báo cáo tổng hợp được đánh giá nhóm nhỏ và khả năng liên kết.
- [ ] Dữ liệu giả danh có kiểm soát mã và mapping; không mô tả sai là anonymous.
- [ ] Người nhận, tổ chức, vai trò, nhóm truy cập và quyền tải được xác minh.
- [ ] Kênh truyền có xác thực, bảo vệ, thời hạn và audit phù hợp.
- [ ] Sheet ẩn, comment, metadata, external link và dữ liệu phụ đã kiểm.
- [ ] Có phê duyệt đúng phiên bản, sharing manifest và bằng chứng phát hành.
- [ ] Retention, xử lý bản sao, bên nhận tiếp theo và xóa khi hết mục đích đã rõ.
- [ ] Quyền của chủ thể dữ liệu và cách phối hợp yêu cầu đã xác định.
- [ ] Có đầu mối báo sự cố và cách thu hồi quyền khi sai sót.
- [ ] Có lịch review khi đổi mục đích, trường, đối tác, người nhận hoặc kênh.

Sau khi gửi:

- [ ] Đối chiếu người nhận thực tế và thời điểm gửi.
- [ ] Kiểm tra quyền truy cập đúng scope.
- [ ] Ghi xác nhận nhận file hoặc hoàn tất truyền theo quy trình.
- [ ] Theo dõi thời hạn, thu hồi link/tài khoản khi hết nhu cầu.
- [ ] Đối soát xóa hoặc xử lý bản sao theo chính sách/thỏa thuận.
- [ ] Cập nhật finding nếu có sai lệch; giữ evidence trong kho được bảo vệ.

## 20. Câu hỏi tự kiểm tra

1. Vì sao “đối tác yêu cầu” chưa đủ để chia sẻ mọi trường trong báo cáo?
2. Điều gì quyết định vai trò của mỗi bên: tên trên hợp đồng hay hoạt động thực tế?
3. Một bảng tổng hợp có thể tiết lộ cá nhân bằng cách nào?
4. Mã học viên thay bằng token ổn định có tự động thành dữ liệu vô danh không?
5. Vì sao nên tách luồng liên hệ học viên khỏi báo cáo KPI?
6. Vì sao kiểm sheet ẩn, metadata và pivot cache trước khi gửi?
7. Báo cáo hết mục đích; cần xem xét những bản sao nào?
8. Phải làm gì khi phát hiện file gửi nhầm người nhận?
9. Phê duyệt KPI có cho phép dùng file để huấn luyện mô hình không?
10. Khi nào cần đánh giá tác động quyền riêng tư?

**Gợi ý đáp án:** (1) Phải chứng minh mục đích, điều kiện, sự cần thiết, phạm vi và quyền người nhận. (2) Hoạt động thực tế quyết định ai xác lập mục đích/phương tiện; hợp đồng là bằng chứng cần đối chiếu. (3) Nhóm rất nhỏ, kiến thức nền, tổ hợp thuộc tính hoặc truy vấn chồng lấn. (4) Không; nếu có thể liên kết/tái định danh thì vẫn cần quản trị phù hợp. (5) Liên hệ cá nhân có mục đích, người nhận, dữ liệu và biện pháp khác KPI tổng hợp. (6) Dữ liệu đã loại có thể còn trong thành phần phụ. (7) Email, download, BI, kho tệp, cache, backup, export và bản sao bên nhận. (8) Báo ứng cứu, thu hồi quyền nếu có, bảo toàn bằng chứng, xác định phạm vi và đánh giá nghĩa vụ theo luật/vai trò. (9) Không; đó là mục đích mới cần đánh giá riêng. (10) Khi luật/chính sách và mức rủi ro của hoạt động yêu cầu.

## 21. Ghi nhớ

Chia sẻ báo cáo cho đối tác là một hoạt động xử lý dữ liệu cá nhân cần được thiết kế và kiểm soát từ trước khi xuất file. Bắt đầu bằng **mục đích và vai trò**, sau đó giảm dữ liệu tới mức cần thiết, đánh giá khả năng tái nhận diện, kiểm người nhận và kênh truyền, rồi quản lý quyền, retention, xóa và bằng chứng sau chia sẻ.

Theo **Privacy by Design**, không biến một yêu cầu báo cáo thành lý do gửi toàn bộ hồ sơ. Báo cáo tổng hợp vẫn cần kiểm nhóm nhỏ và khả năng liên kết; mã giả danh vẫn có thể là dữ liệu cá nhân; bỏ tên khỏi giao diện không xóa các bản sao trong file, log hoặc hệ thống đối tác. Khi thiếu thông tin về mục đích, vai trò, người nhận hoặc điều kiện xử lý, hãy giữ phần chia sẻ ở trạng thái chờ rà soát và chỉ phát hành phiên bản đã được phê duyệt.
