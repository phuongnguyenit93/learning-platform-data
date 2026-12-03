# Đánh giá thay đổi phạm vi

## 1. Đánh giá thay đổi phạm vi là gì?

**Đánh giá thay đổi phạm vi (scope change assessment)** là quá trình xem xét có cấu trúc tác động của một đề xuất bổ sung, loại bỏ hoặc điều chỉnh nội dung dự án hay sản phẩm trước khi quyết định chấp thuận và triển khai. Việc đánh giá xác định thay đổi làm biến đổi mục tiêu, chức năng, người dùng, dữ liệu, hệ thống, tích hợp, nhà cung cấp, địa điểm, thời hạn hoặc trách nhiệm như thế nào; từ đó xem xét ảnh hưởng đến rủi ro, kiểm soát, nghĩa vụ, nguồn lực và tiêu chí nghiệm thu.

Trong quản trị rủi ro an toàn thông tin, một thay đổi phạm vi có thể làm xuất hiện rủi ro mới hoặc làm thay đổi mức độ của rủi ro đã biết. Ví dụ, một dự án ban đầu chỉ xây dựng cổng nội bộ cho nhân viên, sau đó bổ sung truy cập cho khách hàng và đối tác. Thay đổi này có thể làm mở rộng bề mặt tấn công, bổ sung loại dữ liệu cá nhân, tạo nhu cầu xác thực bên ngoài, phát sinh tích hợp mới và thay đổi yêu cầu giám sát. Nếu chỉ cập nhật danh sách chức năng mà không đánh giá những tác động đó, tổ chức có thể triển khai một phạm vi chưa được kiểm soát đầy đủ.

Đánh giá thay đổi phạm vi giúp tổ chức trả lời:

- Chính xác điều gì đang được thêm, bỏ hoặc sửa?
- Mục tiêu và lợi ích nghiệp vụ có thay đổi không?
- Ai, hệ thống, dữ liệu và nhà cung cấp nào bị ảnh hưởng?
- Rủi ro, nghĩa vụ và kiểm soát nào bị tác động?
- Kế hoạch, ngân sách, năng lực và phụ thuộc có còn khả thi?
- Cần bổ sung điều kiện, kiểm thử hoặc bằng chứng nào trước khi đưa thay đổi vào sử dụng?
- Ai có thẩm quyền chấp thuận và ai chịu trách nhiệm theo dõi?

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá thay đổi phạm vi kết nối quản trị dự án và sản phẩm với quản lý rủi ro, thiết kế kiểm soát, quản lý nhà cung cấp, ngoại lệ, phê duyệt và theo dõi rủi ro còn lại. Mục tiêu là bảo đảm quyết định thay đổi có căn cứ và có thể truy vết.

## 2. Phạm vi dự án và phạm vi sản phẩm

Hai khái niệm có liên hệ nhưng cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Project scope – Phạm vi dự án | Công việc, sản phẩm bàn giao, hoạt động và ranh giới cần thiết để hoàn thành dự án | Thiết kế, xây dựng, kiểm thử và triển khai cổng dịch vụ khách hàng |
| Product scope – Phạm vi sản phẩm | Chức năng, đặc tính, người dùng, dịch vụ và hành vi mà sản phẩm cung cấp | Khách hàng đăng nhập, xem hồ sơ, gửi yêu cầu và tải tài liệu |
| Scope baseline – Đường cơ sở phạm vi | Phiên bản phạm vi đã được phê duyệt làm căn cứ kiểm soát thay đổi | Danh sách chức năng, yêu cầu, sản phẩm bàn giao và tiêu chí nghiệm thu |
| Change request – Yêu cầu thay đổi | Đề xuất chính thức điều chỉnh đường cơ sở hoặc nội dung đã cam kết | Bổ sung API cho đối tác và cho phép tải dữ liệu hàng loạt |

Một thay đổi sản phẩm thường kéo theo thay đổi dự án: thêm chức năng có thể cần thêm thiết kế, phát triển, kiểm thử và nguồn lực. Ngược lại, thay đổi cách triển khai dự án có thể làm thay đổi rủi ro của sản phẩm dù chức năng không đổi, chẳng hạn chuyển dữ liệu sang nhà cung cấp cloud mới hoặc thuê ngoài vận hành.

Đánh giá cần xem cả hai góc độ. Chỉ kiểm tra phạm vi công việc mà không kiểm tra hành vi sản phẩm có thể bỏ sót rủi ro trong sử dụng thực tế. Chỉ kiểm tra chức năng mà không xem cách triển khai có thể bỏ sót rủi ro từ môi trường, nhà cung cấp, tích hợp và chuyển đổi dữ liệu.

## 3. Điều gì được xem là thay đổi phạm vi?

Thay đổi phạm vi có thể xuất hiện ở nhiều chiều:

1. **Chức năng:** thêm, sửa hoặc bỏ chức năng; thay đổi luồng nghiệp vụ hoặc quyền thao tác.
2. **Người dùng và đối tượng:** mở rộng từ nhân viên sang khách hàng, đối tác, nhà cung cấp hoặc người dùng ẩn danh.
3. **Dữ liệu:** thu thập thêm trường dữ liệu, thay đổi mục đích sử dụng, tăng thời gian lưu, xuất dữ liệu hoặc xử lý dữ liệu nhạy cảm hơn.
4. **Hệ thống và kiến trúc:** thêm dịch vụ, môi trường, vùng mạng, API, thiết bị, nền tảng cloud hoặc thành phần dùng chung.
5. **Tích hợp:** kết nối hệ thống nội bộ, đối tác, cổng thanh toán, dịch vụ định danh hoặc nền tảng phân tích.
6. **Nhà cung cấp:** bổ sung vendor, subprocessor, dịch vụ thuê ngoài hoặc thay đổi trách nhiệm vận hành.
7. **Địa điểm và pháp nhân:** chuyển nơi lưu trữ, mở thị trường, thay đổi đơn vị cung cấp hoặc đơn vị xử lý dữ liệu.
8. **Vận hành:** thay đổi giờ hỗ trợ, mô hình trực, quy trình khôi phục, mức dịch vụ hoặc cách xử lý sự cố.
9. **Thời gian và nguồn lực:** thay đổi mốc triển khai, ngân sách, năng lực, nhân sự hoặc phụ thuộc.
10. **Tiêu chí nghiệm thu:** thay đổi điều kiện bảo mật, hiệu năng, khả năng sẵn sàng hoặc bằng chứng cần cung cấp.

Không phải mọi thay đổi đều làm tăng rủi ro. Loại bỏ một giao diện không còn sử dụng có thể giảm bề mặt tấn công; chuyển sang cơ chế xác thực mạnh hơn có thể cải thiện kiểm soát. Tuy vậy, cả thay đổi có lợi cũng cần được đánh giá để xác nhận tác động, phụ thuộc, điều kiện triển khai và các kiểm soát cần cập nhật.

## 4. Phân biệt thay đổi phạm vi với sai lệch và yêu cầu làm rõ

| Tình huống | Ý nghĩa | Cách xử lý |
|---|---|---|
| Scope change | Điều chỉnh nội dung đã được phê duyệt | Tạo change request, đánh giá tác động và xin phê duyệt |
| Clarification | Làm rõ yêu cầu đã có mà không thay đổi kết quả hoặc cam kết | Ghi nhận cách diễn giải và xác nhận với chủ sở hữu yêu cầu |
| Defect correction | Sửa lỗi để sản phẩm đáp ứng yêu cầu đã phê duyệt | Quản lý qua quy trình lỗi và kiểm thử; đánh giá rủi ro nếu ảnh hưởng an toàn |
| Scope creep | Phạm vi tăng dần không qua đánh giá và phê duyệt chính thức | Đưa thay đổi vào kiểm soát, đánh giá tác động và cập nhật baseline |
| De-scope | Loại bỏ hoặc trì hoãn một phần phạm vi | Đánh giá ảnh hưởng đến mục tiêu, nghĩa vụ, kiểm soát và tiêu chí nghiệm thu |
| Emergency change | Thay đổi khẩn cấp để xử lý sự cố hoặc nguy cơ tức thời | Dùng quy trình khẩn cấp có giới hạn, ghi nhận và hậu kiểm |

Một yêu cầu làm rõ có thể trở thành thay đổi phạm vi nếu câu trả lời làm thay đổi chức năng, dữ liệu, người dùng, kiến trúc hoặc nghĩa vụ. Đội dự án không nên tự phân loại thay đổi là “nhỏ” chỉ để bỏ qua phê duyệt.

## 5. Vì sao thay đổi phạm vi có thể làm thay đổi rủi ro?

Rủi ro phụ thuộc vào bối cảnh, tài sản, nguồn đe dọa, điểm yếu, kiểm soát và hậu quả. Khi phạm vi thay đổi, một hoặc nhiều yếu tố này có thể thay đổi:

- Tài sản mới làm tăng số đối tượng cần bảo vệ.
- Người dùng mới làm xuất hiện danh tính, quyền và hành vi truy cập mới.
- Dữ liệu mới làm thay đổi mức độ nhạy cảm, nghĩa vụ và hậu quả nếu bị lộ.
- Tích hợp mới tạo thêm đường truyền, thông tin xác thực và điểm phụ thuộc.
- Nhà cung cấp mới làm thay đổi ranh giới tin cậy và trách nhiệm.
- Môi trường hoặc địa điểm mới làm thay đổi kiểm soát kỹ thuật và yêu cầu áp dụng.
- Tiến độ bị rút ngắn có thể làm giảm thời gian thiết kế, kiểm thử hoặc xử lý phát hiện.
- Loại bỏ một thành phần có thể làm mất kiểm soát hoặc chức năng cần thiết ở thành phần khác.

Ví dụ, thêm chức năng xuất dữ liệu hàng loạt có thể không làm thay đổi loại dữ liệu đang lưu, nhưng làm tăng tốc độ và quy mô dữ liệu có thể bị lấy đi trong một lần chiếm quyền. Rủi ro rò rỉ dữ liệu vì thế có thể tăng dù kiến trúc lưu trữ không đổi.

## 6. Các chiều tác động cần đánh giá

Đánh giá thay đổi phạm vi cần xem xét đồng thời nhiều chiều, không chỉ ngân sách và thời gian.

| Chiều tác động | Câu hỏi cần xem xét | Ví dụ bằng chứng hoặc đầu ra |
|---|---|---|
| Mục tiêu nghiệp vụ | Thay đổi có làm đổi mục tiêu, lợi ích hoặc nhóm hưởng lợi không? | Business case cập nhật, phê duyệt chủ sở hữu |
| Yêu cầu và chức năng | Có yêu cầu mới, yêu cầu bị bỏ hoặc tiêu chí mới không? | Requirement traceability, backlog, đặc tả |
| Tài sản và dữ liệu | Có thêm dữ liệu, hệ thống, thiết bị hoặc mức phân loại mới không? | Danh mục tài sản, data flow, phân loại dữ liệu |
| Bảo mật và quyền riêng tư | Có thay đổi đe dọa, điểm yếu, quyền truy cập hoặc mục đích xử lý dữ liệu không? | Threat model, privacy assessment, risk assessment |
| Kiến trúc và tích hợp | Có thêm API, kết nối, vùng mạng hoặc phụ thuộc kỹ thuật không? | Sơ đồ kiến trúc, API inventory, security design |
| Kiểm soát | Control hiện tại còn phù hợp và bao phủ đủ không? | Control crosswalk, control design assessment |
| Pháp lý và hợp đồng | Có nghĩa vụ, giấy phép, điều khoản hoặc cam kết mới không? | Legal/compliance review, hợp đồng, phụ lục |
| Nhà cung cấp | Có vendor hoặc subprocessor mới, thay đổi quyền và dữ liệu không? | Vendor assessment, evidence, hợp đồng |
| Vận hành và liên tục | Có thay đổi hỗ trợ, giám sát, sao lưu, RTO/RPO hoặc ứng phó không? | Runbook, BCP/DR, lịch trực, SLA |
| Nguồn lực và tiến độ | Có đủ ngân sách, kỹ năng, thời gian và năng lực kiểm thử không? | Kế hoạch, ước lượng, phân công |
| Kiểm thử và nghiệm thu | Cần thêm kiểm thử nào và ai xác nhận? | Test plan, acceptance criteria, security test |
| Rủi ro còn lại | Sau thay đổi, rủi ro nào vẫn tồn tại và ai chấp nhận? | Risk register, treatment plan, approval record |

Không phải mọi chiều đều cần một báo cáo riêng. Mức độ phân tích cần tương xứng với quy mô và rủi ro của thay đổi. Tuy nhiên, phải ghi nhận rõ chiều nào đã được xem xét, chiều nào không liên quan và căn cứ cho kết luận đó.

## 7. Đánh giá ảnh hưởng đến an toàn thông tin

### 7.1. Tài sản, dữ liệu và phân loại

Xác định dữ liệu và tài sản mới hoặc bị ảnh hưởng. Kiểm tra:

- Dữ liệu nào được thu thập, tạo, nhận, lưu, truyền, xuất hoặc xóa?
- Dữ liệu có chứa thông tin cá nhân, tài chính, xác thực, bí mật kinh doanh hoặc dữ liệu nhạy cảm khác không?
- Mục đích xử lý, đối tượng truy cập và thời gian lưu có thay đổi không?
- Có bản sao, log, cache, bản xuất hoặc dữ liệu thử nghiệm mới không?
- Ai sở hữu tài sản và ai chịu trách nhiệm phân loại?

Nếu thay đổi làm tăng độ nhạy cảm hoặc khối lượng dữ liệu, cần xem lại yêu cầu mã hóa, phân quyền, giám sát, lưu giữ, xóa và xử lý sự cố.

### 7.2. Danh tính và quyền truy cập

Khi thêm người dùng, đối tác hoặc chức năng quản trị, cần xem:

- Cơ chế xác thực và liên kết danh tính.
- Phân quyền theo vai trò và nguyên tắc quyền tối thiểu.
- MFA, tài khoản đặc quyền và tài khoản dịch vụ.
- Cấp, thay đổi, rà soát và thu hồi quyền.
- Truy cập khẩn cấp và xử lý ngoại lệ.
- Giám sát hoạt động của người dùng và nhà cung cấp.

Thêm một nhóm người dùng bên ngoài thường đòi hỏi thiết kế onboarding, xác minh danh tính, điều khoản sử dụng, thu hồi quyền và hỗ trợ tài khoản riêng.

### 7.3. Kiến trúc, kết nối và bề mặt tấn công

Xem xét thành phần mới, luồng dữ liệu, cổng mạng, API, giao thức, vùng tin cậy và phụ thuộc. Cần cập nhật sơ đồ kiến trúc và threat model khi thay đổi ảnh hưởng đến đường truy cập hoặc ranh giới tin cậy.

Một tích hợp mới có thể tạo rủi ro từ khóa API, xác thực giữa dịch vụ, cấu hình sai, dữ liệu truyền qua bên thứ ba hoặc xử lý lỗi không an toàn. Kiểm tra cả chiều kết nối vào và ra, quyền của tài khoản tích hợp, cơ chế xoay vòng bí mật và giám sát.

### 7.4. Vòng đời phát triển và phát hành

Thay đổi có thể ảnh hưởng đến nhánh mã, thư viện, pipeline build, kho chứa, môi trường thử nghiệm và quy trình phát hành. Cần xem xét kiểm soát mã nguồn, rà soát thay đổi, kiểm tra phụ thuộc, quét bảo mật, quản lý bí mật, phân tách môi trường và khả năng rollback.

Nếu phạm vi được mở rộng sát ngày phát hành, cần xác định liệu kiểm thử và phê duyệt bảo mật có còn đủ thời gian. Không nên loại bỏ bước kiểm tra trọng yếu để giữ nguyên ngày phát hành mà không có quyết định rủi ro phù hợp.

### 7.5. Giám sát, ứng phó và khôi phục

Chức năng mới cần được đưa vào phạm vi log, cảnh báo, giám sát và quy trình ứng phó. Xem liệu đội vận hành có thể nhận biết sự cố, xác định chủ sở hữu, cô lập thành phần và khôi phục dịch vụ hay không.

Nếu thay đổi làm tăng mức độ phụ thuộc vào vendor hoặc dịch vụ cloud, cần xem lại phương án dự phòng, sao lưu, RTO/RPO và khả năng thoát khỏi nhà cung cấp.

## 8. Đánh giá tác động đến yêu cầu và nghĩa vụ

Một thay đổi có thể làm phát sinh hoặc thay đổi nghĩa vụ pháp lý, hợp đồng, chính sách hoặc tiêu chuẩn mà tổ chức đã cam kết áp dụng. Ví dụ:

- Bắt đầu xử lý một loại dữ liệu cá nhân mới.
- Chuyển dữ liệu sang địa điểm hoặc nhà cung cấp khác.
- Mở dịch vụ cho người dùng ở khu vực mới.
- Thêm nhà thầu phụ có quyền truy cập dữ liệu.
- Thay đổi thời hạn lưu giữ hoặc quy trình xóa dữ liệu.
- Thay đổi dịch vụ có ảnh hưởng đến cam kết SLA hoặc điều khoản thông báo sự cố.

Nhóm dự án không nên tự kết luận rằng một quy định cụ thể có hoặc không áp dụng nếu cần diễn giải chuyên môn. Hãy chuyển thông tin thay đổi cho pháp chế hoặc tuân thủ, nêu rõ pháp nhân, dịch vụ, loại dữ liệu, khu vực và vai trò xử lý để xác định nghĩa vụ.

Kết quả cần được phản ánh trong requirement register hoặc regulatory mapping. Nếu một yêu cầu mới xuất hiện, cần xác định control hiện tại có đáp ứng không, bằng chứng nào cần có và gap nào phải xử lý trước khi thay đổi có hiệu lực.

## 9. Phân loại mức độ thay đổi

Tổ chức có thể phân loại thay đổi để quyết định mức độ đánh giá và thẩm quyền phê duyệt. Một mô hình tham khảo:

| Mức | Đặc điểm | Cách xử lý |
|---|---|---|
| Minor – Nhỏ | Không làm thay đổi mục tiêu, dữ liệu nhạy cảm, ranh giới tin cậy hoặc kiểm soát trọng yếu; tác động hạn chế và có thể đảo ngược | Đánh giá nhanh, ghi nhận lý do phân loại và phê duyệt theo quyền được giao |
| Moderate – Trung bình | Thay đổi một số chức năng, người dùng, tích hợp hoặc quy trình; có tác động kiểm soát nhưng có thể quản lý trong phạm vi hiện tại | Đánh giá liên chức năng, cập nhật risk/control và kế hoạch kiểm thử |
| Major – Lớn | Thay đổi đáng kể về dữ liệu, kiến trúc, vendor, nghĩa vụ, quyền truy cập hoặc mục tiêu; có thể làm thay đổi hồ sơ rủi ro | Đánh giá chuyên sâu, phê duyệt cấp phù hợp và xác minh trước phát hành |
| Emergency – Khẩn cấp | Cần thay đổi nhanh để xử lý sự cố, lỗ hổng đang bị khai thác hoặc duy trì dịch vụ thiết yếu | Phê duyệt khẩn cấp, giới hạn phạm vi, ghi log và hậu kiểm bắt buộc |

Các tiêu chí và ngưỡng phải được tổ chức chuẩn hóa. Không nên chỉ dùng giá trị ngân sách hoặc số ngày trễ để phân loại. Một thay đổi nhỏ về chi phí vẫn có thể là Major nếu mở dữ liệu nhạy cảm cho đối tượng mới.

### 9.1. Dấu hiệu cần đánh giá chuyên sâu

- Thêm hoặc thay đổi dữ liệu cá nhân, dữ liệu tài chính hoặc dữ liệu nhạy cảm.
- Mở truy cập Internet hoặc thêm nhóm người dùng bên ngoài.
- Thêm API, tích hợp, tài khoản dịch vụ hoặc quyền quản trị.
- Thay đổi nơi lưu trữ, xử lý hoặc truyền dữ liệu.
- Thêm vendor, subprocessor hoặc thay đổi mô hình shared responsibility.
- Ảnh hưởng đến kiểm soát trọng yếu hoặc yêu cầu bắt buộc.
- Thay đổi RTO/RPO, mô hình vận hành hoặc khả năng khôi phục.
- Có phát hiện kiểm toán, sự cố hoặc ngoại lệ chưa đóng liên quan.

## 10. Quy trình đánh giá thay đổi phạm vi

### Bước 1. Ghi nhận đề xuất và lý do

Người đề nghị tạo change request, nêu mục tiêu, vấn đề cần giải quyết, lợi ích, thời điểm mong muốn và lý do không thể giữ phạm vi hiện tại. Gắn mã yêu cầu để theo dõi xuyên suốt.

### Bước 2. So sánh với baseline

Mô tả rõ phần được thêm, bỏ hoặc sửa so với phạm vi đã phê duyệt. Nêu yêu cầu, sản phẩm bàn giao, tiêu chí nghiệm thu, kiến trúc và mốc thời gian bị ảnh hưởng. Không dùng các cụm chung như “cải thiện trải nghiệm” mà không xác định nội dung thay đổi.

### Bước 3. Xác định phạm vi ảnh hưởng

Lập danh sách người dùng, dữ liệu, hệ thống, quy trình, nhà cung cấp, pháp nhân và địa điểm liên quan. Xác định các nhóm cần tham gia đánh giá.

### Bước 4. Phân loại mức độ thay đổi

Áp dụng tiêu chí minor, moderate, major hoặc emergency. Ghi lý do phân loại và người xác nhận. Nếu chưa đủ thông tin, không tự xếp mức thấp; yêu cầu bổ sung hoặc dùng mức thận trọng phù hợp.

### Bước 5. Đánh giá tác động đa chiều

Đánh giá mục tiêu, yêu cầu, bảo mật, quyền riêng tư, kiến trúc, vendor, vận hành, ngân sách, tiến độ, kiểm thử và nghĩa vụ. Mỗi chiều cần kết luận, căn cứ và người chịu trách nhiệm.

### Bước 6. Cập nhật risk và control

Xác định risk scenario mới hoặc bị thay đổi; cập nhật khả năng, tác động, control, coverage và residual risk. Xác định control gap và biện pháp tạm thời nếu cần.

### Bước 7. Xây dựng phương án và điều kiện

So sánh phương án chấp thuận toàn bộ, chấp thuận có điều kiện, triển khai theo giai đoạn, thu hẹp phạm vi, trì hoãn hoặc từ chối. Nêu chi phí, phụ thuộc, lợi ích, rủi ro và điều kiện nghiệm thu.

### Bước 8. Xác định owner và nguồn lực

Giao người chịu trách nhiệm cho từng hành động, kiểm soát và rủi ro. Xác nhận ngân sách, năng lực, thời gian, nhà cung cấp và quyền quyết định.

### Bước 9. Phê duyệt trước khi triển khai

Trình đúng cấp theo mức độ thay đổi và ma trận phân quyền. Quyết định phải nêu phạm vi được duyệt, điều kiện, ngoại lệ, người chịu trách nhiệm và thời điểm hiệu lực.

### Bước 10. Triển khai, kiểm thử và cập nhật hồ sơ

Thực hiện theo phạm vi được duyệt; cập nhật yêu cầu, thiết kế, kế hoạch, risk register, control crosswalk, vendor register và tài liệu vận hành. Kiểm thử các tác động mới, xác minh tiêu chí và lưu bằng chứng trước khi phát hành hoặc đưa vào sử dụng.

### Bước 11. Theo dõi sau thay đổi

Theo dõi chỉ số, sự cố, lỗi, ngoại lệ và phản hồi người dùng sau triển khai. Đánh giá lại nếu kết quả khác giả định, có sự cố hoặc thay đổi tiếp theo. Đóng change request khi đầu ra và điều kiện đã được xác minh.

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi] --> B[So sánh với scope baseline]
    B --> C[Xác định phạm vi ảnh hưởng]
    C --> D[Phân loại mức độ]
    D --> E[Đánh giá tác động đa chiều]
    E --> F[Cập nhật risk, control và gap]
    F --> G[Chọn phương án và điều kiện]
    G --> H[Phân công owner, nguồn lực]
    H --> I[Phê duyệt]
    I --> J[Triển khai và kiểm thử]
    J --> K[Cập nhật hồ sơ và theo dõi]
    K --> L[Đóng hoặc mở lại yêu cầu]
~~~

## 11. Đánh giá phương án và quyết định thay đổi

Sau khi đánh giá tác động, không phải lúc nào phương án duy nhất cũng là chấp thuận hoặc từ chối. Có thể so sánh:

| Phương án | Khi phù hợp | Điều kiện cần xem xét |
|---|---|---|
| Approve – Chấp thuận | Tác động được hiểu, rủi ro nằm trong ngưỡng và nguồn lực sẵn sàng | Phạm vi, owner, tiêu chí và lịch kiểm thử được xác nhận |
| Approve with conditions – Chấp thuận có điều kiện | Có thể quản lý rủi ro bằng điều kiện trước hoặc sau triển khai | Điều kiện phải đo được, có owner, thời hạn và cơ chế chặn phát hành nếu chưa đạt |
| Phase – Chia giai đoạn | Phạm vi lớn hoặc phụ thuộc chưa sẵn sàng | Giai đoạn đầu giới hạn chức năng, dữ liệu và người dùng; mỗi giai đoạn có cổng phê duyệt |
| Defer – Trì hoãn | Cần thêm bằng chứng, nguồn lực hoặc xử lý gap trước | Có biện pháp quản lý trong thời gian chờ và ngày xem xét lại |
| Reduce scope – Thu hẹp | Một phần thay đổi có rủi ro hoặc chưa khả thi | Xác định phần bị loại, tác động mục tiêu và cách xử lý phụ thuộc |
| Reject – Từ chối | Rủi ro không thể quản lý, vi phạm nghĩa vụ hoặc không có nguồn lực phù hợp | Ghi căn cứ, thông báo quyết định và phương án thay thế |

Chấp thuận có điều kiện không nên trở thành cách bỏ qua điều kiện bảo mật. Nếu điều kiện là bắt buộc trước khi đưa dịch vụ vào sử dụng, phải có cổng kiểm tra và người xác nhận rõ ràng. Không được đưa thay đổi vào production trước rồi mới dự kiến hoàn tất kiểm soát trọng yếu mà không có quyết định khẩn cấp hợp lệ.

## 12. Tích hợp đánh giá thay đổi với quản trị rủi ro

Thay đổi phạm vi cần được liên kết với các thành phần quản trị rủi ro:

- **Risk register:** tạo hoặc cập nhật risk scenario, owner, mức đánh giá và ngày rà soát.
- **Control library:** xác định control mới, control bị ảnh hưởng hoặc control cần thiết kế lại.
- **Risk-control mapping:** cập nhật quan hệ giữa risk và control, phạm vi bao phủ và bằng chứng.
- **Treatment plan:** tạo hành động xử lý gap, owner, thời hạn và tiêu chí hoàn thành.
- **Risk exception:** ghi nhận sai lệch có giới hạn nếu được phép và có thẩm quyền chấp thuận.
- **Vendor register:** cập nhật vendor, subprocessor, dịch vụ, dữ liệu và mức trọng yếu.
- **Regulatory mapping:** xem xét requirement và applicability mới.
- **Project/product records:** cập nhật baseline, backlog, kiến trúc, kế hoạch kiểm thử và tài liệu phát hành.

Một thay đổi có thể tác động đến nhiều risk. Ví dụ, chuyển hệ thống sang cloud mới có thể ảnh hưởng đến tính bảo mật, tính sẵn sàng, quản lý khóa, quyền truy cập, nhà cung cấp và khôi phục. Cần ghi liên kết để tránh mỗi nhóm đánh giá một phần mà không có kết luận tổng thể.

## 13. Ví dụ thực tế: mở rộng cổng dịch vụ khách hàng

### 13.1. Phạm vi ban đầu

Một dự án xây dựng cổng nội bộ để nhân viên chăm sóc khách hàng tra cứu hồ sơ và cập nhật trạng thái yêu cầu. Phạm vi đã được phê duyệt gồm:

- Người dùng là nhân viên đã xác thực qua hệ thống định danh nội bộ.
- Dữ liệu hiển thị gồm tên khách hàng, mã yêu cầu và trạng thái xử lý.
- Không có chức năng tải dữ liệu hàng loạt.
- Cổng chỉ truy cập qua mạng nội bộ.
- Log truy cập được gửi về hệ thống giám sát.

### 13.2. Thay đổi được đề xuất

Đơn vị kinh doanh đề nghị mở cổng cho khách hàng và đối tác, bổ sung chức năng tải tài liệu và cho phép đối tác cập nhật trạng thái qua API. Mục tiêu là giảm thời gian xử lý và cho phép tự phục vụ.

Thay đổi này ảnh hưởng đến người dùng, xác thực, phân quyền, dữ liệu, kết nối, kiểm thử, hỗ trợ và nghĩa vụ hợp đồng. Vì vậy, nhóm đánh giá xếp thay đổi ở mức Major theo tiêu chí nội bộ.

### 13.3. Bảng so sánh phạm vi

| Thành phần | Baseline | Đề xuất mới | Tác động |
|---|---|---|---|
| Người dùng | Nhân viên nội bộ | Khách hàng và đối tác | Cần quản lý danh tính bên ngoài, onboarding và thu hồi |
| Truy cập | Mạng nội bộ | Internet | Tăng bề mặt tấn công và yêu cầu bảo vệ biên |
| Dữ liệu | Trạng thái và mã yêu cầu | Thêm tài liệu đính kèm | Có thể phát sinh dữ liệu nhạy cảm và yêu cầu lưu giữ |
| Chức năng | Tra cứu và cập nhật nội bộ | Tải tài liệu, cập nhật qua API | Cần kiểm soát xuất dữ liệu, xác thực API và giới hạn tốc độ |
| Tích hợp | Hệ thống định danh nội bộ | API đối tác | Tạo thông tin xác thực máy-máy và phụ thuộc mới |
| Giám sát | Log nhân viên | Log khách hàng, đối tác và API | Cần mở rộng nguồn log và quy tắc cảnh báo |
| Hỗ trợ | Giờ làm việc nội bộ | Có thể cần hỗ trợ ngoài giờ | Thay đổi trực, SLA và ứng phó |

### 13.4. Đánh giá risk và control

Các risk scenario cần xem xét:

1. Tài khoản khách hàng bị chiếm quyền dẫn đến xem hoặc tải hồ sơ của người khác.
2. API đối tác bị lạm dụng hoặc thông tin xác thực bị lộ.
3. Tài liệu đính kèm chứa dữ liệu nhạy cảm được chia sẻ sai đối tượng.
4. Dịch vụ Internet-facing bị tấn công làm gián đoạn cổng.
5. Log không bao phủ hoạt động bên ngoài nên tổ chức phát hiện chậm.

Control cần xem xét gồm MFA hoặc xác thực phù hợp theo rủi ro, xác minh danh tính, phân quyền theo đối tượng và hồ sơ, kiểm tra quyền truy cập tài liệu, giới hạn tốc độ API, quản lý khóa, WAF, giám sát, kiểm thử xâm nhập và quy trình ứng phó.

Nhóm cũng cần xác định yêu cầu pháp lý và hợp đồng liên quan đến dữ liệu khách hàng, thời gian lưu, thông báo sự cố và bên xử lý dữ liệu. Nếu cần vendor mới để lưu tài liệu, phải thực hiện đánh giá nhà cung cấp trước khi truyền dữ liệu.

### 13.5. Quyết định và điều kiện

Giả sử nhóm đề xuất chấp thuận theo giai đoạn:

- Giai đoạn 1 chỉ mở tra cứu cho khách hàng đã xác minh, chưa bật tải tài liệu.
- MFA hoặc cơ chế xác thực tăng cường được triển khai theo phân loại rủi ro.
- API đối tác chỉ được kích hoạt sau khi hoàn thành kiểm thử xác thực, phân quyền và giới hạn tốc độ.
- Log hoạt động khách hàng, đối tác và API phải được gửi về hệ thống giám sát.
- Kiểm thử bảo mật và rà soát quyền phải đạt tiêu chí trước mỗi lần mở rộng.
- Risk owner xác nhận residual risk và cấp có thẩm quyền phê duyệt trước phát hành.

Quyết định cần có ngày, owner, điều kiện chặn phát hành và bằng chứng nghiệm thu. Nếu một điều kiện trọng yếu không đạt, giai đoạn tương ứng phải được trì hoãn hoặc thu hẹp.

## 14. Quản lý thay đổi khẩn cấp

Thay đổi khẩn cấp có thể cần thiết khi phát hiện lỗ hổng đang bị khai thác, xảy ra sự cố, có nguy cơ mất dữ liệu hoặc cần khôi phục dịch vụ. Quy trình khẩn cấp có thể rút ngắn bước phê duyệt nhưng vẫn phải giữ các nguyên tắc:

- Chỉ thay đổi phần cần thiết để xử lý tình huống.
- Xác định người có thẩm quyền phê duyệt khẩn cấp.
- Ghi lý do, phạm vi, thời gian và rủi ro chấp nhận tạm thời.
- Thực hiện kiểm tra tối thiểu phù hợp với mức độ khẩn cấp.
- Lưu log và bằng chứng triển khai.
- Có phương án rollback hoặc cô lập nếu thay đổi gây tác động ngoài dự kiến.
- Hậu kiểm, cập nhật tài liệu và đánh giá lại rủi ro trong thời hạn quy định.

Không nên dùng nhãn Emergency để hợp thức hóa thay đổi bị trì hoãn do lập kế hoạch kém. Việc sử dụng quy trình khẩn cấp cần được theo dõi và phân tích xu hướng để cải thiện quản trị.

## 15. Quản lý thay đổi bị từ chối, hoãn hoặc thu hẹp

Ngay cả khi không chấp thuận thay đổi, tổ chức vẫn cần lưu quyết định và đánh giá ảnh hưởng:

- Ghi rõ phần thay đổi bị từ chối hoặc hoãn.
- Nêu căn cứ như rủi ro vượt khẩu vị, nghĩa vụ chưa được đáp ứng, thiếu nguồn lực hoặc phụ thuộc chưa sẵn sàng.
- Xác định tác động đến mục tiêu nghiệp vụ và các cam kết hiện tại.
- Ghi phương án thay thế hoặc điều kiện để xem xét lại.
- Xác định thời hạn xem xét lại nếu quyết định là tạm thời.
- Cập nhật baseline và thông báo cho các nhóm liên quan.

Nếu thu hẹp phạm vi làm mất một chức năng hoặc kiểm soát quan trọng, cần đánh giá xem mục tiêu ban đầu còn đạt được không. Không nên xóa yêu cầu bảo mật khỏi backlog chỉ vì thay đổi bị từ chối; cần giữ lý do và trạng thái quyết định.

## 16. Tiêu chí nghiệm thu sau thay đổi

Trước khi đóng change request, cần xác định thay đổi đã đạt mục tiêu và các điều kiện kiểm soát. Tiêu chí có thể gồm:

- Chức năng mới đáp ứng yêu cầu đã phê duyệt.
- Danh mục tài sản, dữ liệu, người dùng và tích hợp được cập nhật.
- Thiết kế bảo mật và threat model được cập nhật khi cần.
- Control được triển khai trong đúng phạm vi.
- Kiểm thử chức năng, bảo mật, quyền riêng tư và vận hành đạt yêu cầu.
- Các phát hiện nghiêm trọng được xử lý hoặc có quyết định rủi ro đúng thẩm quyền.
- Log, cảnh báo, hỗ trợ, sao lưu và khôi phục được xác minh.
- Hợp đồng, vendor evidence và nghĩa vụ liên quan đã được cập nhật.
- Runbook, tài liệu người dùng và đào tạo đã sẵn sàng.
- Risk owner xác nhận rủi ro còn lại và lịch rà soát.

Tiêu chí cần được xác định trước khi triển khai để tránh thay đổi được coi là hoàn thành chỉ vì mã nguồn đã phát hành hoặc chức năng đã xuất hiện.

## 17. Theo dõi sau triển khai

Một thay đổi có thể tạo tác động chỉ xuất hiện khi có người dùng hoặc tải thực tế. Sau triển khai, cần theo dõi:

- Lỗi bảo mật, cảnh báo bất thường và sự cố liên quan chức năng mới.
- Tỷ lệ người dùng hoặc tài khoản nằm ngoài phạm vi kiểm soát.
- Số quyền truy cập ngoại lệ và thời gian tồn tại.
- Tải, lỗi, thời gian phản hồi và tính sẵn sàng.
- Tỷ lệ log được gửi và xử lý đúng.
- Phát hiện từ quét lỗ hổng, kiểm thử hoặc rà soát cấu hình.
- Sự kiện liên quan đến vendor và tích hợp.
- Khiếu nại, yêu cầu hỗ trợ hoặc sai lệch quy trình.

Xác định đường cơ sở và ngưỡng cảnh báo trước khi mở rộng. Nếu chỉ số vượt ngưỡng hoặc giả định đánh giá không còn đúng, cần mở lại đánh giá thay đổi hoặc tạo change request tiếp theo.

## 18. Vai trò và trách nhiệm

- **Change requester:** mô tả thay đổi, lý do, lợi ích, phạm vi và thời điểm mong muốn.
- **Project manager:** điều phối đánh giá, tác động tiến độ, nguồn lực, phụ thuộc và baseline.
- **Product owner:** xác nhận mục tiêu, chức năng, người dùng, ưu tiên và tiêu chí nghiệm thu.
- **Risk owner:** đánh giá rủi ro, quyết định xử lý trong thẩm quyền và theo dõi residual risk.
- **Control owner:** xác nhận control bị ảnh hưởng, thiết kế, triển khai và bằng chứng.
- **Security architect/nhóm an toàn thông tin:** đánh giá kiến trúc, mối đe dọa, kiểm soát và kiểm thử bảo mật.
- **Data owner:** xác nhận phân loại, mục đích, phạm vi truy cập và vòng đời dữ liệu.
- **Legal/Compliance:** xem xét nghĩa vụ pháp lý, hợp đồng và phạm vi áp dụng.
- **Vendor manager/procurement:** đánh giá nhà cung cấp, hợp đồng, subprocessor và phụ thuộc.
- **Operations owner:** xác nhận năng lực vận hành, giám sát, hỗ trợ, sao lưu và khôi phục.
- **Change authority/steering committee:** quyết định thay đổi theo thẩm quyền và mức độ ảnh hưởng.

Ở dự án nhỏ, một người có thể kiêm nhiều vai trò nhưng cần ghi rõ trách nhiệm và quyền phê duyệt. Người đề xuất không nên tự phê duyệt thay đổi có rủi ro trọng yếu nếu cơ chế quản trị yêu cầu rà soát độc lập.

## 19. Mẫu change request và đánh giá tác động

Mẫu YAML sau minh họa cách ghi nhận thay đổi phạm vi. Dữ liệu, mã và ngày là ví dụ để học tập, cần thay bằng thông tin thực tế.

~~~yaml
change_id: CHG-PRODUCT-EXAMPLE-01
title: Mở rộng cổng dịch vụ khách hàng cho đối tác
requester: Chủ sở hữu sản phẩm
project_id: PRJ-CUSTOMER-PORTAL-01
product: Cổng dịch vụ khách hàng
request_date: 2026-12-03
change_type: Major

baseline:
  users:
    - Nhân viên nội bộ
  access: Mạng nội bộ
  data:
    - Mã yêu cầu
    - Trạng thái xử lý
  functions:
    - Tra cứu hồ sơ
    - Cập nhật trạng thái nội bộ

proposed_change:
  additions:
    - Khách hàng đăng nhập từ Internet
    - Đối tác cập nhật trạng thái qua API
    - Tải tài liệu đính kèm
  removals: []
  modifications:
    - Mở rộng cơ chế xác thực và phân quyền
    - Mở rộng log và giám sát

business_rationale: Giảm thời gian xử lý và hỗ trợ tự phục vụ
affected_scope:
  users:
    - Khách hàng
    - Đối tác
  data:
    - Hồ sơ khách hàng
    - Tài liệu đính kèm
  systems:
    - Cổng dịch vụ
    - API gateway
    - Hệ thống định danh
  vendors:
    - Nhà cung cấp lưu trữ tài liệu nếu được lựa chọn

impact_assessment:
  security: Major
  privacy: Requires review
  compliance: Requires applicability review
  architecture: Major
  operations: Moderate
  schedule: Requires re-estimation
  budget: Requires approval
  testing: Expanded security and integration tests

risks:
  - risk_id: RSK-EXTERNAL-ACCESS-01
    scenario: Chiếm quyền tài khoản khách hàng và truy cập hồ sơ không được phép
    owner: Chủ sở hữu dịch vụ
    treatment_required: true
  - risk_id: RSK-PARTNER-API-01
    scenario: Lạm dụng API đối tác hoặc lộ thông tin xác thực tích hợp
    owner: Chủ sở hữu tích hợp
    treatment_required: true

controls_to_review:
  - MFA and identity verification
  - Authorization and object-level access checks
  - API authentication and rate limiting
  - Logging and alerting
  - Data retention and secure file handling
  - Incident response and recovery

conditions:
  - Kiểm thử API và phân quyền đạt tiêu chí
  - Log của người dùng bên ngoài được gửi về hệ thống giám sát
  - Vendor evidence được đánh giá trước khi truyền dữ liệu
  - Risk owner xác nhận residual risk

owners:
  requester: Chủ sở hữu sản phẩm
  project_manager: Quản lý dự án
  risk_owner: Chủ sở hữu dịch vụ
  security_reviewer: Nhóm an toàn thông tin
  data_owner: Chủ sở hữu dữ liệu khách hàng

decision:
  status: Pending
  approver: Change authority theo ma trận phân quyền
  date: null
  conditions: []

implementation:
  target_release: Chờ phê duyệt
  acceptance_criteria:
    - Chức năng đáp ứng yêu cầu đã duyệt
    - Kiểm soát bảo mật được xác minh
    - Bằng chứng và tài liệu vận hành được cập nhật
  rollback_plan: Cần xác định trước phát hành

review_triggers:
  - Thay đổi loại dữ liệu hoặc nhóm người dùng
  - Thêm vendor hoặc API
  - Phát hiện bảo mật nghiêm trọng
  - Điều kiện phê duyệt không đạt
~~~

Hồ sơ thực tế cần liên kết đến risk register, control, requirement, vendor assessment và bằng chứng có thể truy xuất. Không dùng trạng thái Pending hoặc giá trị minh họa như kết luận phê duyệt.

## 20. Sai lầm thường gặp khi đánh giá thay đổi phạm vi

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đánh giá chi phí và tiến độ | Bỏ sót tác động bảo mật, dữ liệu và nghĩa vụ | Dùng đánh giá đa chiều và có owner chuyên môn |
| Không so sánh với baseline | Không nhận diện được phần thực sự thay đổi | Ghi rõ additions, removals và modifications |
| Coi thay đổi nhỏ về chức năng là rủi ro nhỏ | Có thể mở rộng dữ liệu, người dùng hoặc bề mặt tấn công | Phân loại theo tác động, không chỉ theo kích thước công việc |
| Đánh giá sau khi đã triển khai | Khó ngăn rủi ro và chi phí sửa đổi tăng | Đánh giá và phê duyệt trước khi thực hiện, trừ quy trình khẩn cấp |
| Bỏ qua vendor và tích hợp | Không rõ ranh giới tin cậy và trách nhiệm | Cập nhật vendor assessment, kiến trúc và hợp đồng |
| Không cập nhật risk register | Hồ sơ rủi ro không phản ánh phạm vi mới | Tạo hoặc cập nhật risk scenario và owner |
| Coi chấp thuận có điều kiện là có thể phát hành ngay | Điều kiện trọng yếu có thể chưa đạt | Thiết lập gate và người xác minh trước phát hành |
| Không kiểm tra tiêu chí nghiệm thu | Chức năng hoàn thành nhưng control chưa đạt | Gắn acceptance criteria với kiểm thử và evidence |
| Không quản lý thay đổi khẩn cấp | Ngoại lệ trở thành lối đi thường xuyên | Ghi lý do, phê duyệt, hậu kiểm và theo dõi xu hướng |
| Không theo dõi sau triển khai | Bỏ lỡ tác động chỉ xuất hiện trong vận hành | Xác định KRI, ngưỡng và điều kiện mở lại đánh giá |

## 21. Bài tập thực hành

Một dự án triển khai nền tảng quản lý hồ sơ nhân sự ban đầu chỉ phục vụ bộ phận nhân sự nội bộ. Sau khi hoàn thành phần lớn chức năng, ban điều hành đề xuất mở quyền truy cập cho quản lý các chi nhánh, tích hợp với nhà cung cấp dịch vụ tính lương và cho phép tải báo cáo nhân sự về máy tính cá nhân.

Hãy thực hiện các yêu cầu:

1. So sánh phạm vi ban đầu và phạm vi đề xuất, liệt kê phần thêm, bỏ và sửa.
2. Phân loại mức độ thay đổi và giải thích căn cứ.
3. Xác định dữ liệu, người dùng, hệ thống và vendor bị ảnh hưởng.
4. Phân tích tác động đến xác thực, phân quyền, xuất dữ liệu, log và bảo vệ thiết bị.
5. Xác định nghĩa vụ hoặc điều khoản cần pháp chế/tuân thủ xác minh.
6. Đề xuất risk scenario, control gap và biện pháp tạm thời.
7. So sánh chấp thuận toàn bộ, chia giai đoạn, thu hẹp hoặc trì hoãn.
8. Xây dựng điều kiện phê duyệt, owner, tiêu chí nghiệm thu và bằng chứng.
9. Đề xuất chỉ số theo dõi sau triển khai và điều kiện mở lại đánh giá.

**Gợi ý phân tích:** Mở rộng cho quản lý chi nhánh làm tăng số danh tính và phạm vi truy cập; tích hợp nhà cung cấp tính lương tạo luồng dữ liệu và phụ thuộc mới; tải báo cáo về máy cá nhân làm tăng nguy cơ mất thiết bị, sao chép và lưu trữ ngoài kiểm soát. Thay đổi có thể được phân loại Major nếu dữ liệu nhạy cảm và vendor mới thuộc phạm vi. Cần xác minh quyền theo vai trò, MFA, mã hóa thiết bị, DLP hoặc biện pháp tương đương, log tải dữ liệu, hợp đồng xử lý dữ liệu và thu hồi quyền. Phương án chia giai đoạn có thể giới hạn quyền quản lý theo chi nhánh, chỉ cho tải báo cáo đã được phê duyệt và trì hoãn tích hợp vendor cho đến khi hoàn tất đánh giá. Chỉ phát hành khi kiểm thử quyền, log, xuất dữ liệu và điều kiện vendor đạt yêu cầu; risk owner xác nhận residual risk theo thẩm quyền.

## 22. Checklist trước khi phê duyệt thay đổi phạm vi

- [ ] Change request có mục tiêu, lý do và người đề nghị.
- [ ] Baseline đã được xác định và phần thêm/bỏ/sửa được mô tả rõ.
- [ ] Phạm vi dự án và phạm vi sản phẩm đều được xem xét.
- [ ] Người dùng, dữ liệu, tài sản, hệ thống, tích hợp và vendor bị ảnh hưởng đã được liệt kê.
- [ ] Mức độ thay đổi có căn cứ và đúng thẩm quyền.
- [ ] Tác động bảo mật, quyền riêng tư, nghĩa vụ và vận hành đã được đánh giá.
- [ ] Risk scenario, control và residual risk được cập nhật.
- [ ] Control gap có hành động, owner, thời hạn và tiêu chí đóng.
- [ ] Nguồn lực, ngân sách, tiến độ và phụ thuộc được xác nhận.
- [ ] Phương án thay thế, chia giai đoạn hoặc thu hẹp đã được xem xét.
- [ ] Điều kiện phê duyệt và gate trước phát hành được ghi rõ.
- [ ] Kế hoạch kiểm thử, rollback, giám sát và hỗ trợ đã sẵn sàng.
- [ ] Quyết định được phê duyệt và lưu dấu vết.
- [ ] Hồ sơ dự án, sản phẩm, risk register và control mapping được cập nhật.
- [ ] Có KRI, lịch rà soát và điều kiện mở lại đánh giá sau triển khai.

## 23. Kết luận

Đánh giá thay đổi phạm vi giúp tổ chức hiểu đầy đủ tác động của việc thêm, bỏ hoặc điều chỉnh nội dung dự án và sản phẩm trước khi triển khai. Quá trình cần so sánh với baseline, xác định phạm vi ảnh hưởng, phân loại mức độ, đánh giá bảo mật, dữ liệu, nghĩa vụ, nhà cung cấp, vận hành, nguồn lực và kiểm thử. Kết quả phải được liên kết với risk register, control, treatment plan và quyết định phê duyệt. Khi điều kiện nghiệm thu, owner, bằng chứng và hoạt động theo dõi được xác định rõ, tổ chức có thể kiểm soát thay đổi mà vẫn đạt mục tiêu dự án và sản phẩm trong giới hạn rủi ro được chấp nhận.
