# Security requirement

Một sản phẩm phần mềm có thể đáp ứng đầy đủ chức năng nghiệp vụ nhưng vẫn không an toàn nếu người dùng có thể truy cập dữ liệu của người khác, thông tin xác thực bị lộ, nhật ký không đủ để điều tra hoặc dịch vụ không thể phục hồi sau sự cố. Những vấn đề này thường khó sửa và tốn kém hơn khi chỉ được phát hiện sau khi hệ thống đã vận hành. Vì vậy, yêu cầu an toàn thông tin cần được xác định từ sớm, gắn với rủi ro và theo dõi xuyên suốt vòng đời phát triển phần mềm.

**Security requirement (yêu cầu an toàn thông tin)** là một điều kiện, năng lực hoặc ràng buộc có thể kiểm chứng mà hệ thống, phần mềm, dịch vụ hoặc quy trình phát triển phải đáp ứng để bảo vệ tài sản, dữ liệu và hoạt động trước các rủi ro an toàn thông tin. Yêu cầu có thể quy định hệ thống phải làm gì, phải ngăn chặn điều gì, phải phát hiện hoặc phản ứng ra sao, hoặc phải duy trì thuộc tính bảo mật nào.

Trong chương Secure SDLC governance của module SECURITY_GOVERNANCE_RISK, yêu cầu an toàn là đầu vào quan trọng để quản trị rủi ro trong phát triển và thay đổi hệ thống. Yêu cầu cần xuất phát từ mục tiêu nghiệp vụ, phân loại dữ liệu, kịch bản rủi ro, nghĩa vụ áp dụng, kiến trúc và môi trường vận hành. Chúng cần được viết rõ, có chủ sở hữu, có tiêu chí chấp nhận, có bằng chứng xác minh và được truy vết đến thiết kế, mã nguồn, kiểm thử và vận hành.

## 1. Yêu cầu an toàn thông tin là gì?

Yêu cầu an toàn mô tả kết quả bảo vệ mà hệ thống hoặc quy trình cần đạt. Yêu cầu có thể áp dụng cho một chức năng, một thành phần kỹ thuật, toàn bộ sản phẩm, quy trình phát triển, nhà cung cấp hoặc hoạt động vận hành.

Ví dụ:

- Hệ thống phải xác thực người dùng trước khi cho phép truy cập dữ liệu không công khai.
- Người dùng chỉ được xem và thay đổi bản ghi thuộc phạm vi quyền đã được cấp.
- Dữ liệu nhạy cảm phải được bảo vệ khi truyền qua mạng và khi lưu trữ theo tiêu chuẩn mã hóa của tổ chức.
- Mọi thao tác quản trị quan trọng phải được ghi nhật ký để có thể truy vết người thực hiện, thời điểm và đối tượng bị tác động.
- Bí mật dùng bởi ứng dụng phải được lưu trong cơ chế quản lý bí mật được phê duyệt và không được đưa vào mã nguồn hoặc log.
- Bản phát hành phải vượt qua các kiểm tra bảo mật bắt buộc trước khi triển khai vào môi trường sản xuất.

Một yêu cầu tốt mô tả điều kiện có thể kiểm tra được. Câu “hệ thống phải an toàn” thể hiện ý định nhưng không cho biết cần xây dựng hoặc kiểm thử điều gì. Cần chuyển ý định đó thành yêu cầu cụ thể như xác thực, phân quyền, bảo vệ dữ liệu, giám sát, phục hồi hoặc xử lý lỗ hổng.

## 2. Vai trò của security requirement trong Secure SDLC

Secure SDLC (vòng đời phát triển phần mềm an toàn) tích hợp hoạt động an toàn thông tin vào các giai đoạn từ khởi tạo, phân tích, thiết kế, phát triển, kiểm thử, phát hành đến vận hành và kết thúc hệ thống.

Yêu cầu an toàn kết nối các giai đoạn này:

1. **Khởi tạo và lập kế hoạch:** xác định mục tiêu bảo vệ, phạm vi, dữ liệu, nghĩa vụ và mức độ rủi ro.
2. **Phân tích yêu cầu:** thu thập yêu cầu từ nghiệp vụ, chủ sở hữu dữ liệu, an toàn thông tin, pháp chế/tuân thủ và vận hành.
3. **Thiết kế:** chuyển yêu cầu thành kiến trúc, luồng dữ liệu, mô hình tin cậy và lựa chọn kiểm soát.
4. **Phát triển:** triển khai yêu cầu trong mã nguồn, cấu hình, thư viện và quy trình CI/CD.
5. **Kiểm thử:** xác minh hệ thống đáp ứng tiêu chí bảo mật bằng kiểm thử chức năng, kiểm thử âm tính, phân tích mã và đánh giá phù hợp.
6. **Phát hành:** kiểm tra điều kiện phát hành, ngoại lệ, bằng chứng và phê duyệt rủi ro còn lại.
7. **Vận hành:** giám sát, xử lý sự cố, quản lý lỗ hổng, rà soát quyền và kiểm tra định kỳ.
8. **Thay đổi hoặc ngừng hệ thống:** đánh giá lại yêu cầu khi phạm vi thay đổi, thu hồi quyền, lưu trữ hoặc xóa dữ liệu theo quy định.

Nếu yêu cầu chỉ xuất hiện ở giai đoạn kiểm thử cuối, nhóm phát triển có thể phải thiết kế lại kiến trúc hoặc thay đổi quy trình nghiệp vụ. Xác định sớm giúp phát hiện xung đột, ước tính chi phí và phân công trách nhiệm trước khi phụ thuộc kỹ thuật trở nên khó thay đổi.

## 3. Phân biệt yêu cầu an toàn với chính sách, kiểm soát và giải pháp thiết kế

Các khái niệm có quan hệ với nhau nhưng có vai trò khác nhau.

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Policy – chính sách | Nêu nguyên tắc và yêu cầu quản trị cấp tổ chức | Truy cập dữ liệu phải dựa trên nhu cầu công việc và được cấp quyền phù hợp |
| Security requirement | Chuyển nguyên tắc thành điều kiện hệ thống hoặc quy trình có thể xác minh | API phải kiểm tra quyền của người gọi đối với từng tài nguyên trước khi trả dữ liệu |
| Control – kiểm soát | Biện pháp được vận hành để xử lý rủi ro | Cơ chế kiểm tra quyền truy cập ở API gateway và lớp dịch vụ |
| Design decision – quyết định thiết kế | Cách cụ thể được chọn để đáp ứng yêu cầu | Sử dụng token có thời hạn và kiểm tra scope tại dịch vụ |
| Test case – trường hợp kiểm thử | Cách xác minh yêu cầu có được đáp ứng không | Gửi token của người dùng A để đọc bản ghi chỉ thuộc người dùng B và xác nhận yêu cầu bị từ chối |

Một yêu cầu có thể được đáp ứng bằng nhiều thiết kế khác nhau. Yêu cầu nên mô tả kết quả bảo vệ cần đạt, còn thiết kế chọn cách triển khai phù hợp với kiến trúc và bối cảnh. Khi yêu cầu chỉ định một công nghệ cụ thể mà không có lý do, tổ chức có thể vô tình giới hạn giải pháp hoặc tạo phụ thuộc không cần thiết.

## 4. Nguồn hình thành yêu cầu an toàn

Yêu cầu không nên chỉ được tạo từ danh sách kiểm tra kỹ thuật. Cần tổng hợp từ nhiều nguồn để phản ánh đúng mục tiêu, rủi ro và nghĩa vụ của hệ thống.

### Mục tiêu và quy trình nghiệp vụ

Xác định hoạt động cần bảo vệ, hậu quả nếu chức năng bị lạm dụng hoặc gián đoạn, người dùng và bên liên quan, mức dịch vụ cần duy trì.

### Phân loại tài sản và dữ liệu

Xác định dữ liệu công khai, nội bộ, mật, dữ liệu cá nhân, thông tin xác thực, hồ sơ tài chính và dữ liệu có yêu cầu xử lý đặc biệt. Mức phân loại ảnh hưởng đến yêu cầu truy cập, mã hóa, lưu trữ, truyền, sao lưu và xóa dữ liệu.

### Đánh giá rủi ro và mô hình mối đe dọa

Sử dụng kịch bản rủi ro, bề mặt tấn công, ranh giới tin cậy, tác nhân, điểm yếu và tác động để xác định yêu cầu cần thiết. Các yêu cầu cần ưu tiên xử lý rủi ro có khả năng và tác động đáng kể.

### Nghĩa vụ pháp lý, quy định và hợp đồng

Xác định yêu cầu áp dụng đối với dữ liệu, dịch vụ, lưu trữ, quyền truy cập, thông báo sự cố, lưu giữ hồ sơ và kiểm toán. Pháp chế/tuân thủ cần xác nhận cách diễn giải và phạm vi áp dụng; nhóm phát triển không nên tự suy diễn nghĩa vụ pháp lý từ một nhãn chung.

### Kiến trúc và phụ thuộc kỹ thuật

Xem xét tích hợp, API, nền tảng đám mây, thư viện bên thứ ba, danh tính, mạng, môi trường triển khai, nhà cung cấp và các thành phần dùng chung.

### Sự cố, kiểm toán và bài học trước đây

Phát hiện kiểm toán, sự cố, near miss, lỗi cấu hình và lỗ hổng tái diễn có thể cho thấy yêu cầu đang thiếu, chưa đủ cụ thể hoặc không thể xác minh.

### Yêu cầu từ nhà cung cấp và chuỗi cung ứng phần mềm

Xem xét nguồn gốc thư viện, thành phần mã nguồn mở, quy trình xây dựng, ký và phân phối artifact, quyền truy cập của nhà thầu, cũng như yêu cầu bảo mật trong hợp đồng.

## 5. Phân loại yêu cầu an toàn

Phân loại giúp bảo đảm các khía cạnh bảo vệ quan trọng không bị bỏ sót và giúp giao yêu cầu cho đúng người.

| Nhóm yêu cầu | Nội dung | Ví dụ |
|---|---|---|
| Authentication | Xác minh danh tính | Tài khoản quản trị phải dùng MFA |
| Authorization | Kiểm soát quyền | Dịch vụ phải kiểm tra quyền trên từng đối tượng dữ liệu |
| Identity lifecycle | Cấp, sửa, thu hồi danh tính và quyền | Tài khoản phải bị vô hiệu hóa khi quan hệ lao động hoặc hợp đồng kết thúc theo quy trình |
| Data protection | Bảo vệ dữ liệu | Dữ liệu nhạy cảm phải được mã hóa khi truyền và lưu trữ |
| Privacy | Giới hạn và quản lý dữ liệu cá nhân | Chỉ thu thập dữ liệu cần thiết cho mục đích đã xác định |
| Cryptography and secrets | Mật mã, khóa và bí mật | Khóa phải được quản lý, luân chuyển và thu hồi có kiểm soát |
| Logging and monitoring | Ghi nhận và giám sát | Sự kiện quản trị và truy cập dữ liệu nhạy cảm phải có log phù hợp |
| Secure configuration | Cấu hình an toàn | Môi trường sản xuất phải dùng baseline cấu hình được phê duyệt |
| Vulnerability management | Phát hiện và xử lý điểm yếu | Lỗ hổng nghiêm trọng phải được xử lý theo SLA dựa trên rủi ro |
| Secure development | Bảo vệ quy trình phát triển | Mã nguồn và pipeline phải có kiểm soát truy cập và review |
| API and interface security | Bảo vệ giao diện và tích hợp | API phải xác thực, phân quyền, giới hạn lưu lượng và kiểm tra đầu vào |
| Availability and resilience | Khả dụng và phục hồi | Dịch vụ phải đáp ứng mục tiêu RTO/RPO đã phê duyệt |
| Incident response | Phát hiện và ứng phó | Hệ thống phải cung cấp dữ liệu cần thiết cho điều tra và khoanh vùng |
| Supply chain security | Bảo vệ phụ thuộc phần mềm/nhà cung cấp | Artifact phát hành phải truy xuất được nguồn và phiên bản thành phần |
| Governance and compliance | Trách nhiệm, bằng chứng và nghĩa vụ | Mỗi yêu cầu trọng yếu phải có owner và bằng chứng xác minh |

Một yêu cầu có thể thuộc nhiều nhóm. Nên có taxonomy và quy tắc gắn nhãn thống nhất để lọc, báo cáo và truy vết.

## 6. Yêu cầu chức năng và yêu cầu phi chức năng về bảo mật

### Yêu cầu chức năng bảo mật

Mô tả hành vi bảo vệ cụ thể mà hệ thống phải thực hiện. Ví dụ:

- Hệ thống phải yêu cầu xác thực trước khi người dùng truy cập trang quản trị.
- Dịch vụ phải từ chối yêu cầu khi người gọi không có quyền trên tài nguyên được yêu cầu.
- Người có quyền phê duyệt không được đồng thời tự phê duyệt giao dịch của chính mình nếu quy trình yêu cầu phân tách nhiệm vụ.
- Hệ thống phải cho phép chủ sở hữu thu hồi phiên đăng nhập khi phát hiện tài khoản bị xâm phạm.

### Yêu cầu phi chức năng về bảo mật

Mô tả thuộc tính hoặc mức chất lượng bảo mật cần đạt, thường liên quan đến hiệu năng, khả năng mở rộng, độ tin cậy, khả năng kiểm toán và vận hành.

Ví dụ:

- Kiểm tra quyền truy cập không được làm vượt ngưỡng độ trễ đã thống nhất trong điều kiện tải mục tiêu.
- Nhật ký bảo mật phải được chuyển đến kho tập trung trong thời gian quy định và bảo vệ khỏi sửa đổi trái phép.
- Dịch vụ phải phục hồi trong RTO và giới hạn mất dữ liệu theo RPO đã được chủ sở hữu nghiệp vụ phê duyệt.
- Cơ chế khóa tài khoản phải hạn chế việc dò mật khẩu nhưng không tạo điều kiện dễ dàng gây từ chối dịch vụ cho người dùng hợp lệ.

Yêu cầu phi chức năng cần có điều kiện đo, môi trường, ngưỡng và cách xác minh. Các từ như “nhanh”, “mạnh”, “đầy đủ” hoặc “an toàn cao” cần được chuyển thành tiêu chí cụ thể.

## 7. Cách viết một security requirement tốt

Yêu cầu cần đủ rõ để business owner, kiến trúc sư, nhà phát triển, người kiểm thử và người vận hành hiểu cùng một kết quả cần đạt.

Một cấu trúc tham khảo:

> **[ID] [Hệ thống/thành phần] phải [hành vi hoặc điều kiện bảo vệ] đối với [đối tượng/phạm vi] trong [điều kiện áp dụng], để [mục tiêu/rủi ro được xử lý]. Việc đáp ứng được xác minh bằng [tiêu chí/phương pháp/bằng chứng].**

### Đặc tính của yêu cầu tốt

- **Cụ thể:** nêu rõ thành phần, đối tượng và hành vi.
- **Không mơ hồ:** tránh từ ngữ chung như “đầy đủ”, “phù hợp”, “mạnh” nếu không có định nghĩa.
- **Có thể kiểm thử:** xác định được cách kiểm tra đạt hay không đạt.
- **Có thể truy vết:** liên kết với nguồn, mục tiêu, rủi ro, thiết kế và test case.
- **Có thể thực hiện:** phù hợp kiến trúc, nguồn lực và giới hạn kỹ thuật; nếu chưa khả thi cần nêu phụ thuộc.
- **Cần thiết:** xử lý một rủi ro, nghĩa vụ hoặc mục tiêu bảo vệ có căn cứ.
- **Không trùng lặp:** không tạo nhiều yêu cầu khác nhau nhưng cùng một ý nghĩa mà không có lý do.
- **Có thể duy trì:** có owner và cơ chế cập nhật khi bối cảnh thay đổi.
- **Độc lập giải pháp khi phù hợp:** tập trung vào kết quả bảo vệ, trừ khi công nghệ hoặc tiêu chuẩn đã được tổ chức bắt buộc.

### Ví dụ chuyển yêu cầu mơ hồ thành yêu cầu kiểm chứng được

| Câu chưa tốt | Vấn đề | Cách viết tốt hơn |
|---|---|---|
| Hệ thống phải có bảo mật mạnh | Không xác định hành vi hoặc cách kiểm tra | Hệ thống phải yêu cầu MFA với mọi tài khoản quản trị trước khi cấp quyền truy cập vào môi trường sản xuất |
| Dữ liệu phải được bảo vệ | Không nêu loại dữ liệu, trạng thái hoặc phạm vi | Dữ liệu khách hàng thuộc phân loại Confidential phải được mã hóa khi truyền qua mạng không tin cậy và khi lưu trữ theo baseline mật mã được phê duyệt |
| Log phải đầy đủ | Không nêu sự kiện và trường dữ liệu cần có | Mỗi lần thay đổi quyền phải ghi nhận actor, target, thời điểm, kết quả và nguồn yêu cầu vào kho log tập trung |
| Lỗ hổng phải được sửa nhanh | Không có mức độ và thời hạn | Lỗ hổng được phân loại Critical phải có biện pháp xử lý hoặc giảm thiểu theo SLA đã phê duyệt; mọi gia hạn phải có risk owner và lý do |
| API phải an toàn | Không có điều kiện kiểm thử | API phải xác thực request và kiểm tra quyền của principal đối với từng resource trước khi trả dữ liệu hoặc thực hiện thay đổi |

## 8. Mẫu thông tin cho một yêu cầu an toàn

Một yêu cầu có thể được lưu trong công cụ quản lý backlog, hệ thống yêu cầu hoặc kho tài liệu. Các trường gợi ý:

| Trường | Ý nghĩa |
|---|---|
| Requirement ID | Mã duy nhất, ổn định qua các phiên bản |
| Title | Tên ngắn nêu mục tiêu bảo vệ |
| Requirement statement | Nội dung yêu cầu có thể kiểm chứng |
| Category | Nhóm như IAM, data protection, logging, resilience |
| Source | Nguồn nghiệp vụ, rủi ro, chính sách, pháp lý, kiến trúc hoặc sự cố |
| Rationale | Vì sao cần yêu cầu và rủi ro nào được xử lý |
| Scope | Hệ thống, thành phần, dữ liệu, người dùng và môi trường áp dụng |
| Priority | Mức ưu tiên theo rủi ro và nghĩa vụ |
| Owner | Người chịu trách nhiệm xác nhận và duy trì yêu cầu |
| Acceptance criteria | Điều kiện để kết luận yêu cầu đạt |
| Verification method | Cách xác minh: test, review, scan, inspection hoặc evidence review |
| Trace links | Risk ID, policy/control ID, design item, code change và test case |
| Dependencies | Thành phần, nhà cung cấp hoặc quyết định cần có trước |
| Status | Proposed, Approved, Implemented, Verified, Accepted exception hoặc Retired |
| Version/change history | Phiên bản, người sửa, thời điểm và lý do thay đổi |

Không phải yêu cầu nào cũng cần cùng mức chi tiết. Yêu cầu trọng yếu, yêu cầu liên quan dữ liệu nhạy cảm hoặc nghĩa vụ bắt buộc cần hồ sơ và bằng chứng chặt chẽ hơn. Trường bắt buộc phải được quy định trong quy trình của tổ chức.

## 9. Ưu tiên yêu cầu theo rủi ro

Nguồn lực phát triển và kiểm thử có giới hạn. Tổ chức cần ưu tiên yêu cầu dựa trên rủi ro được xử lý, tác động nếu thiếu yêu cầu, khả năng khai thác, phạm vi tài sản và nghĩa vụ áp dụng.

Các yếu tố xem xét:

- Mức độ trọng yếu của dữ liệu và dịch vụ.
- Khả năng xảy ra và tác động của kịch bản rủi ro.
- Mức phơi nhiễm Internet, API công khai và quyền truy cập từ bên ngoài.
- Quyền đặc quyền, khả năng thay đổi dữ liệu hoặc thực hiện giao dịch.
- Số lượng người dùng, khách hàng hoặc hệ thống bị ảnh hưởng.
- Nghĩa vụ pháp lý, quy định, hợp đồng hoặc cam kết đã phê duyệt.
- Mức độ khó phát hiện và phục hồi nếu sự kiện xảy ra.
- Phụ thuộc của yêu cầu vào thành phần hoặc nhà cung cấp khác.

### Mức ưu tiên tham khảo

| Mức | Đặc điểm | Cách quản lý gợi ý |
|---|---|---|
| P0 – Critical | Xử lý rủi ro nghiêm trọng, yêu cầu bắt buộc hoặc điều kiện phát hành trọng yếu | Phải được đáp ứng trước khi phát hành; nếu không đạt phải chuyển cấp và quyết định theo thẩm quyền |
| P1 – High | Rủi ro cao hoặc phạm vi ảnh hưởng lớn | Ưu tiên trong release; mọi trì hoãn cần có owner và phương án xử lý được phê duyệt |
| P2 – Medium | Rủi ro có thể quản lý, có kiểm soát khác hỗ trợ | Lập kế hoạch theo milestone và xác minh trước mốc đã định |
| P3 – Low | Tác động thấp, không tạo khoảng trống trọng yếu trong bối cảnh hiện tại | Có thể đưa vào backlog theo kế hoạch và rà soát khi bối cảnh thay đổi |

Thang ưu tiên chỉ là ví dụ. Không nên dùng điểm ưu tiên để hạ thấp nghĩa vụ bắt buộc. Nếu yêu cầu liên quan pháp luật, quy định hoặc hợp đồng, người có trách nhiệm phải xác nhận cách đáp ứng và giới hạn ngoại lệ được phép.

## 10. Từ rủi ro đến yêu cầu: truy vết hai chiều

Yêu cầu cần có lý do và liên kết với rủi ro hoặc mục tiêu bảo vệ. Truy vết hai chiều giúp trả lời vì sao yêu cầu tồn tại và rủi ro nào còn lại nếu yêu cầu chưa được đáp ứng.

Một chuỗi truy vết thường gặp:

**Mục tiêu nghiệp vụ → Tài sản/dữ liệu → Kịch bản rủi ro → Yêu cầu an toàn → Quyết định thiết kế → Thành phần triển khai → Test case → Bằng chứng → Đánh giá rủi ro còn lại.**

Ví dụ:

| Mắt xích | Nội dung minh họa |
|---|---|
| Mục tiêu | Bảo vệ hồ sơ khách hàng và ngăn truy cập trái phép |
| Tài sản | Cơ sở dữ liệu khách hàng và API hồ sơ |
| Kịch bản | Người dùng hợp lệ truy cập được hồ sơ của người khác bằng cách thay đổi ID trong request |
| Risk ID | RISK-API-012 |
| Security requirement | API phải xác minh quyền trên từng hồ sơ theo principal hiện tại trước khi trả dữ liệu |
| Design item | Kiểm tra ownership/authorization ở service layer |
| Test case | Dùng token của tài khoản A yêu cầu hồ sơ của tài khoản B và xác nhận không trả dữ liệu |
| Evidence | Kết quả test tự động, log kiểm thử và review thiết kế |
| Residual risk | Đánh giá lại sau khi kiểm tra phạm vi endpoint và xác minh triển khai |

Truy vết ngược cũng rất quan trọng. Khi một yêu cầu thay đổi hoặc bị loại bỏ, nhóm cần biết rủi ro, thiết kế, mã nguồn, kiểm thử và tài liệu nào bị ảnh hưởng. Nếu không có liên kết, thay đổi nhỏ có thể làm mất một lớp bảo vệ mà không ai nhận ra.

## 11. Xác định yêu cầu bằng threat modeling và abuse case

Threat modeling giúp nhóm hiểu hệ thống, ranh giới tin cậy, tài sản, luồng dữ liệu, tác nhân và đường tấn công có thể xảy ra. Kết quả là nguồn quan trọng để xây dựng yêu cầu an toàn.

Một quy trình đơn giản:

1. Xác định hệ thống, thành phần, người dùng, dịch vụ và tài sản cần bảo vệ.
2. Vẽ luồng dữ liệu, điểm vào/ra và ranh giới tin cậy.
3. Xác định mối đe dọa, hành vi lạm dụng và giả định về môi trường.
4. Đánh giá tác động và khả năng xảy ra theo phương pháp tổ chức.
5. Chọn yêu cầu phòng ngừa, phát hiện, ứng phó hoặc phục hồi.
6. Gắn yêu cầu với rủi ro, thiết kế và test case.
7. Rà soát lại khi kiến trúc hoặc bối cảnh thay đổi.

### Abuse case

Abuse case mô tả cách một chức năng có thể bị lạm dụng. Ví dụ, chức năng “đặt lại mật khẩu” có thể bị lạm dụng để chiếm tài khoản nếu token đặt lại không có thời hạn, có thể dùng nhiều lần hoặc không gắn với đúng tài khoản.

Từ abuse case, nhóm có thể tạo yêu cầu:

- Token đặt lại mật khẩu phải gắn với một tài khoản và chỉ được sử dụng một lần.
- Token phải hết hiệu lực sau thời gian đã xác định trong tiêu chuẩn xác thực của tổ chức.
- Hệ thống phải giới hạn số lần yêu cầu đặt lại để giảm nguy cơ lạm dụng.
- Người dùng phải được thông báo khi thông tin xác thực được thay đổi.
- Các sự kiện đặt lại mật khẩu phải được ghi nhận để hỗ trợ phát hiện hành vi bất thường.

Threat modeling không chỉ thực hiện một lần ở đầu dự án. Các thay đổi về API, tích hợp, dữ liệu, quyền hoặc nhà cung cấp có thể tạo ra đường tấn công mới và cần đánh giá lại.

## 12. Ví dụ nhóm yêu cầu an toàn theo miền

Các yêu cầu sau là ví dụ tham khảo. Tiêu chí và cấu hình cụ thể phải dựa trên phân loại dữ liệu, rủi ro, kiến trúc và tiêu chuẩn nội bộ.

### Danh tính và xác thực

- Tài khoản quản trị phải dùng MFA trước khi truy cập môi trường sản xuất.
- Hệ thống phải khóa hoặc làm chậm các lần xác thực thất bại theo chính sách chống dò mật khẩu.
- Phiên xác thực phải hết hạn theo thời gian không hoạt động và giới hạn thời gian tối đa đã phê duyệt.
- Tài khoản dịch vụ phải có chủ sở hữu, mục đích, phạm vi quyền và quy trình luân chuyển bí mật.

### Phân quyền

- Mọi thao tác đọc, tạo, sửa hoặc xóa dữ liệu phải được kiểm tra quyền theo vai trò và phạm vi tài nguyên.
- Hệ thống phải từ chối mặc định khi không xác định được quyền.
- Quyền đặc quyền phải được cấp theo nhu cầu, có thời hạn khi phù hợp và có thể thu hồi.
- Người dùng không được tự phê duyệt hành động mà chính họ khởi tạo nếu quy trình yêu cầu phân tách nhiệm vụ.

### Bảo vệ dữ liệu và quyền riêng tư

- Dữ liệu phải được phân loại và xử lý theo quy tắc tương ứng.
- Dữ liệu nhạy cảm phải được mã hóa khi truyền và lưu trữ theo baseline được phê duyệt.
- Hệ thống không được ghi thông tin xác thực hoặc dữ liệu nhạy cảm không cần thiết vào log.
- Dữ liệu cá nhân chỉ được thu thập và sử dụng cho mục đích đã xác định, với quyền truy cập giới hạn.
- Quy trình xóa hoặc lưu giữ dữ liệu phải thực hiện theo thời hạn và nghĩa vụ áp dụng.

### API và tích hợp

- API phải xác thực caller và kiểm tra quyền đối với từng resource/action.
- API phải xác thực định dạng và giới hạn kích thước đầu vào theo schema.
- API phải có cơ chế giới hạn lưu lượng và xử lý lỗi không làm lộ thông tin nội bộ.
- Giao tiếp giữa dịch vụ phải xác minh danh tính thành phần và bảo vệ tính toàn vẹn dữ liệu.

### Nhật ký và giám sát

- Sự kiện xác thực, thay đổi quyền, thay đổi cấu hình và truy cập dữ liệu nhạy cảm phải được ghi nhận theo chính sách log.
- Log cần có thời điểm, actor, hành động, đối tượng và kết quả phù hợp với mục đích điều tra.
- Log bảo mật phải được chuyển đến kho tập trung và bảo vệ khỏi sửa đổi trái phép.
- Khi nguồn log quan trọng mất kết nối, hệ thống phải tạo cảnh báo cho owner trong thời hạn đã xác định.

### Quản lý lỗ hổng và phát hành

- Mã nguồn phải được kiểm tra theo quy trình secure code review và các công cụ phù hợp với rủi ro.
- Artifact phát hành phải truy xuất được phiên bản mã nguồn, phụ thuộc và quy trình build.
- Lỗ hổng được phân loại theo mức độ và phải có thời hạn xử lý hoặc biện pháp giảm thiểu.
- Release phải đáp ứng điều kiện bảo mật đã phê duyệt; mọi ngoại lệ phải có risk owner, thời hạn và quyết định đúng thẩm quyền.

### Khả dụng và phục hồi

- Dịch vụ trọng yếu phải có mục tiêu RTO/RPO được chủ sở hữu nghiệp vụ phê duyệt.
- Bản sao lưu phải được bảo vệ khỏi truy cập hoặc sửa đổi trái phép.
- Khả năng khôi phục phải được kiểm thử theo chu kỳ và sau thay đổi trọng yếu.
- Dịch vụ phải có cơ chế phát hiện suy giảm và thông báo theo quy trình vận hành.

## 13. Viết acceptance criteria và xác minh yêu cầu

Mỗi yêu cầu cần tiêu chí chấp nhận (acceptance criteria) để xác định kết quả đạt hay không đạt. Tiêu chí có thể gồm điều kiện trước, hành động, kết quả mong đợi, phạm vi kiểm thử và bằng chứng.

### Cấu trúc Given–When–Then

- **Given:** bối cảnh hoặc điều kiện ban đầu.
- **When:** hành động hoặc sự kiện được thực hiện.
- **Then:** kết quả cần quan sát.

Ví dụ cho yêu cầu phân quyền API:

```text
Given: Người dùng A đã đăng nhập và chỉ có quyền đọc hồ sơ của A.
When: Người dùng A gửi request đọc hồ sơ thuộc người dùng B.
Then: API từ chối request, không trả dữ liệu của B và ghi nhận sự kiện theo chính sách log.
```

### Phương pháp xác minh

| Phương pháp | Mục đích | Ví dụ |
|---|---|---|
| Inspection | Kiểm tra cấu hình, tài liệu hoặc artifact | Kiểm tra baseline cấu hình và chính sách quyền |
| Analysis | Phân tích thiết kế, luồng dữ liệu hoặc kết quả đo | Phân tích luồng xác thực và ranh giới tin cậy |
| Demonstration | Quan sát hành vi hệ thống | Thực hiện thu hồi phiên và xác nhận phiên không còn hợp lệ |
| Test | Kiểm thử với đầu vào và kết quả xác định | Kiểm thử truy cập chéo tenant hoặc tài nguyên |
| Code review | Rà soát triển khai trong mã nguồn | Kiểm tra xử lý authorization tại service layer |
| Security testing | Đánh giá điểm yếu và hành vi tấn công | SAST, DAST, kiểm thử API hoặc penetration test theo phạm vi |
| Evidence review | Kiểm tra hồ sơ vận hành | Xem log, báo cáo rà soát quyền và kết quả restore test |

Không phải yêu cầu nào cũng được xác minh bằng một loại kiểm thử. Ví dụ, yêu cầu về trách nhiệm và phê duyệt cần xem xét quy trình cùng hồ sơ; yêu cầu mã hóa cần kiểm tra cả cấu hình, phạm vi và cách quản lý khóa.

## 14. Phân biệt verification và validation

Hai hoạt động bổ trợ nhau:

- **Verification – xác minh:** hệ thống hoặc sản phẩm có được xây dựng đúng theo yêu cầu đã ghi không? Ví dụ, test xác nhận API từ chối truy cập khi người dùng không có quyền.
- **Validation – thẩm định:** yêu cầu và kết quả có thực sự đáp ứng nhu cầu bảo vệ và mục tiêu nghiệp vụ không? Ví dụ, dù API đã kiểm tra quyền theo thiết kế, nhóm vẫn cần xác nhận thiết kế bao phủ mọi luồng dữ liệu và trường hợp sử dụng thực tế.

Một yêu cầu có thể được triển khai đúng nhưng bản thân yêu cầu lại chưa đủ. Nếu nhóm chỉ kiểm tra đúng/sai theo tài liệu mà không rà soát bối cảnh và rủi ro, một lỗ hổng trong đặc tả có thể đi xuyên qua toàn bộ quy trình.

## 15. Tích hợp yêu cầu vào các giai đoạn SDLC

Yêu cầu an toàn cần được quản lý như một phần của backlog và tiêu chí phát hành, đồng thời có hoạt động tương ứng ở từng giai đoạn.

| Giai đoạn | Hoạt động với yêu cầu | Đầu ra/bằng chứng |
|---|---|---|
| Initiation | Xác định phạm vi, dữ liệu, mục tiêu và mức rủi ro | Security scope, risk assessment sơ bộ |
| Requirements | Thu thập, phân loại, ưu tiên và phê duyệt yêu cầu | Security requirement baseline |
| Architecture/design | Threat modeling, phân rã yêu cầu và lựa chọn kiểm soát | Architecture decision, threat model, control mapping |
| Development | Triển khai, review mã và quản lý phụ thuộc | Pull request, code review, dependency records |
| Build/CI | Kiểm tra tự động, secrets, dependency và artifact | Pipeline result, SBOM hoặc artifact provenance khi áp dụng |
| Testing | Kiểm thử tiêu chí chấp nhận và đánh giá bảo mật | Test report, finding, evidence |
| Release | Kiểm tra gate, ngoại lệ và residual risk | Release approval, exception record, sign-off |
| Operations | Giám sát, xử lý lỗ hổng và rà soát quyền | Log, alert, vulnerability record, access review |
| Change/retirement | Đánh giá yêu cầu bị ảnh hưởng, thu hồi quyền và xử lý dữ liệu | Change record, decommission evidence |

### Security gate và điều kiện phát hành

Security gate là điểm kiểm tra trước khi chuyển sang giai đoạn tiếp theo hoặc phát hành. Gate cần nêu rõ:

- Yêu cầu nào bắt buộc phải đạt.
- Bằng chứng nào được chấp nhận.
- Ai xác minh và ai phê duyệt.
- Điều kiện nào khiến release bị chặn.
- Cách xử lý finding, ngoại lệ và residual risk.
- Cách lưu quyết định và liên kết với phiên bản phát hành.

Không nên dùng một kết quả scan “không có finding” làm bằng chứng duy nhất rằng mọi yêu cầu bảo mật đã đạt. Công cụ chỉ kiểm tra được những loại vấn đề và phạm vi mà nó được cấu hình để phát hiện.

## 16. Quản lý thay đổi yêu cầu

Yêu cầu có thể thay đổi khi nghiệp vụ, dữ liệu, kiến trúc, mối đe dọa, nhà cung cấp hoặc nghĩa vụ thay đổi. Mọi thay đổi quan trọng cần được đánh giá tác động.

Quy trình thay đổi nên gồm:

1. Ghi nhận lý do và yêu cầu thay đổi.
2. Xác định yêu cầu, rủi ro, thiết kế, mã nguồn, test case và tài liệu bị ảnh hưởng.
3. Đánh giá tác động đến phạm vi, chi phí, tiến độ, khả năng tương thích và residual risk.
4. Rà soát với owner và chức năng chuyên môn liên quan.
5. Phê duyệt phiên bản mới và cập nhật baseline.
6. Cập nhật truy vết, test case, tiêu chí release và tài liệu vận hành.
7. Xác minh thay đổi đã được triển khai và không làm suy giảm kiểm soát khác.

Không nên xóa yêu cầu cũ mà không giữ lịch sử. Khi yêu cầu được thay thế hoặc retire, cần ghi lý do, ngày hiệu lực, người phê duyệt và yêu cầu thay thế nếu có.

## 17. Xử lý yêu cầu chưa đáp ứng và ngoại lệ

Nếu một yêu cầu không thể đáp ứng, nhóm cần ghi rõ nguyên nhân, rủi ro còn lại và phương án xử lý. Các lựa chọn có thể gồm:

- Thiết kế lại hoặc thay đổi kiến trúc.
- Bổ sung kiểm soát kỹ thuật hoặc quy trình khác.
- Thu hẹp phạm vi, giới hạn dữ liệu hoặc quyền truy cập.
- Trì hoãn phát hành đến khi yêu cầu được đáp ứng.
- Chấp nhận rủi ro hoặc phê duyệt ngoại lệ theo đúng thẩm quyền và thời hạn, nếu loại yêu cầu cho phép.
- Từ chối hoặc dừng chức năng/quan hệ nếu rủi ro không thể chấp nhận.

Ngoại lệ cần có requirement ID, lý do, phạm vi, risk ID, mức residual risk, kiểm soát bù đắp, owner, ngày hết hạn và người phê duyệt. Không được xem yêu cầu bắt buộc theo pháp luật hoặc hợp đồng là có thể miễn trừ chỉ bằng quyết định nội bộ.

Khi release, cần phân biệt trạng thái “Implemented”, “Verified”, “Accepted exception” và “Not met”. Việc yêu cầu đã được code không đồng nghĩa đã xác minh; việc được phê duyệt ngoại lệ không đồng nghĩa yêu cầu đã được đáp ứng.

## 18. Ví dụ xuyên suốt: yêu cầu bảo vệ API hồ sơ khách hàng

Một tổ chức phát triển API cho phép ứng dụng di động truy cập hồ sơ khách hàng. Hồ sơ chứa dữ liệu cá nhân và thông tin giao dịch. Threat modeling nhận diện nguy cơ người dùng đã xác thực có thể thay đổi mã hồ sơ trong request để xem dữ liệu của người khác.

### Bối cảnh và rủi ro

| Thành phần | Nội dung |
|---|---|
| Mục tiêu nghiệp vụ | Khách hàng chỉ truy cập hồ sơ thuộc quyền của mình |
| Tài sản | API hồ sơ, dữ liệu khách hàng và token xác thực |
| Kịch bản | Người dùng hợp lệ thay đổi resource ID để truy cập hồ sơ của người khác |
| Tác động | Lộ dữ liệu cá nhân, khiếu nại, chi phí xử lý và ảnh hưởng uy tín |
| Risk ID | RISK-API-012 |

### Yêu cầu và tiêu chí chấp nhận

| ID | Yêu cầu | Acceptance criteria |
|---|---|---|
| SEC-API-001 | API phải xác thực request trước khi xử lý dữ liệu hồ sơ không công khai | Request không có token hợp lệ bị từ chối và không trả dữ liệu hồ sơ |
| SEC-API-002 | API phải kiểm tra quyền của principal đối với từng hồ sơ được yêu cầu | Token của A không thể đọc hoặc sửa hồ sơ chỉ thuộc B |
| SEC-API-003 | API phải từ chối mặc định khi không xác định được quyền | Lỗi từ dịch vụ phân quyền không được chuyển thành cho phép truy cập |
| SEC-API-004 | Sự kiện truy cập bị từ chối theo tiêu chí giám sát phải được ghi nhận | Log có actor, resource, thời điểm, kết quả và correlation ID phù hợp |
| SEC-API-005 | Log không được chứa token hoặc dữ liệu hồ sơ nhạy cảm không cần thiết | Kiểm tra log sau các trường hợp thành công và thất bại không tìm thấy bí mật hoặc payload nhạy cảm bị cấm |

### Thiết kế, kiểm thử và bằng chứng

- Thiết kế kiểm tra quyền tại service layer và không chỉ dựa vào việc ẩn nút trên giao diện.
- Test case bao gồm người dùng đúng chủ sở hữu, người dùng khác, token hết hạn, thiếu scope và dịch vụ phân quyền không sẵn sàng.
- Kiểm thử xác nhận không có dữ liệu hồ sơ trong response khi bị từ chối.
- Rà soát log để xác nhận có sự kiện cần thiết nhưng không ghi token hoặc payload nhạy cảm.
- Liên kết test result với requirement ID và Risk ID.
- Trước phát hành, kiểm tra toàn bộ endpoint có thể truy cập hồ sơ và đánh giá residual risk nếu còn endpoint chưa được bao phủ.

Ví dụ này cho thấy yêu cầu an toàn có thể chuyển thành thiết kế, test case và bằng chứng. Nếu chỉ viết “API phải bảo mật”, nhóm sẽ khó xác định trường hợp kiểm thử nào chứng minh quyền truy cập được bảo vệ.

## 19. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm đối với yêu cầu an toàn |
|---|---|
| Product owner/business owner | Xác nhận mục tiêu nghiệp vụ, phạm vi, mức độ chấp nhận và ưu tiên |
| Data owner | Xác định phân loại dữ liệu, mục đích sử dụng và yêu cầu bảo vệ |
| Risk owner | Cung cấp kịch bản rủi ro, đánh giá residual risk và quyết định trong thẩm quyền |
| Security architect/AppSec | Tư vấn yêu cầu, threat modeling, tiêu chuẩn kỹ thuật và cách xác minh |
| Solution architect | Chuyển yêu cầu thành kiến trúc và quyết định thiết kế |
| Developer/engineering | Triển khai yêu cầu trong mã nguồn, cấu hình và pipeline |
| QA/security tester | Xây dựng test case, xác minh acceptance criteria và lưu bằng chứng |
| DevOps/SRE/Operations | Đáp ứng yêu cầu triển khai, giám sát, phục hồi và vận hành |
| Legal/Compliance/Privacy | Xác nhận nghĩa vụ pháp lý, hợp đồng và quyền riêng tư khi liên quan |
| GRC/secure SDLC governance | Duy trì quy trình, baseline, truy vết, gate và báo cáo |
| Approver/release authority | Quyết định release hoặc ngoại lệ theo thẩm quyền |
| Internal Audit | Đánh giá độc lập tính phù hợp và hiệu lực của governance và kiểm soát |

Yêu cầu an toàn không chỉ thuộc nhóm bảo mật. Product owner chịu trách nhiệm mục tiêu và ưu tiên; nhóm kỹ thuật chịu trách nhiệm triển khai; chức năng bảo mật hỗ trợ và phản biện; người có thẩm quyền quyết định các ngoại lệ và rủi ro còn lại theo quy định.

## 20. Chỉ số theo dõi chất lượng yêu cầu an toàn

Chỉ số cần phản ánh chất lượng và hiệu quả quản lý yêu cầu, không chỉ số lượng yêu cầu được tạo.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Requirement coverage | Yêu cầu được ánh xạ đến rủi ro/nguồn và test case trên tổng yêu cầu thuộc phạm vi | Đo khả năng truy vết |
| Test coverage | Yêu cầu có kiểm thử hoặc phương pháp xác minh được phê duyệt trên tổng yêu cầu cần xác minh | Đo mức độ kiểm chứng |
| Verification pass rate | Yêu cầu vượt xác minh trên số yêu cầu đã kiểm tra | Theo dõi chất lượng triển khai |
| Open security requirements | Số yêu cầu chưa hoàn thành theo mức ưu tiên | Nhận diện khoảng trống còn lại |
| Overdue requirements | Yêu cầu quá hạn theo milestone | Theo dõi chậm trễ và phụ thuộc |
| Exception rate | Yêu cầu được xử lý bằng ngoại lệ trên tổng yêu cầu áp dụng | Nhận diện khu vực thường xuyên không đáp ứng |
| Rework due to late security requirements | Số hoặc chi phí thay đổi do yêu cầu bảo mật phát hiện muộn | Đánh giá hiệu quả đưa bảo mật vào sớm |
| Escaped security defects | Lỗi bảo mật phát hiện sau release có liên quan đến yêu cầu thiếu hoặc chưa được xác minh | Đánh giá chất lượng đặc tả và kiểm thử |
| Requirement change rate | Tỷ lệ yêu cầu thay đổi sau baseline | Nhận diện bất ổn về phạm vi hoặc bối cảnh |

Mỗi chỉ số cần có định nghĩa, mẫu số, nguồn dữ liệu, tần suất và owner. Không nên đặt mục tiêu đạt 100% test coverage nếu việc đó khuyến khích tạo test hình thức; cần đánh giá mức bao phủ theo rủi ro và chất lượng test.

## 21. Những sai lệch thường gặp

- **Viết yêu cầu chung chung:** không có phạm vi, điều kiện hoặc tiêu chí đạt.
- **Chỉ dựa vào checklist:** bỏ qua bối cảnh, tài sản, threat model và luồng dữ liệu riêng của hệ thống.
- **Viết quá sớm nhưng không cập nhật:** yêu cầu không còn phản ánh kiến trúc, dữ liệu hoặc mối đe dọa mới.
- **Chỉ định giải pháp khi chưa cần:** khóa thiết kế vào một công nghệ mà không nêu mục tiêu bảo vệ.
- **Không có owner:** không ai xác nhận ý nghĩa, ưu tiên hoặc thay đổi yêu cầu.
- **Không gắn với rủi ro:** không giải thích vì sao yêu cầu cần thiết và mức ưu tiên dựa trên đâu.
- **Không có acceptance criteria:** nhóm triển khai tự diễn giải và QA không biết kiểm tra gì.
- **Chỉ kiểm thử tích cực:** không kiểm tra truy cập trái phép, dữ liệu sai, lỗi phụ thuộc hoặc hành vi lạm dụng.
- **Đồng nhất implemented với verified:** code đã viết nhưng chưa có bằng chứng hoạt động đúng.
- **Không truy vết hai chiều:** thay đổi rủi ro hoặc yêu cầu không cập nhật các test và thành phần liên quan.
- **Dùng scan làm bằng chứng duy nhất:** bỏ qua yêu cầu về quy trình, quyền, thiết kế, phục hồi và vận hành.
- **Ngoại lệ không thời hạn:** yêu cầu chưa đạt tiếp tục tồn tại mà không có owner và kế hoạch khắc phục.
- **Không kiểm tra sau phát hành:** yêu cầu chỉ được xác minh trong môi trường test nhưng cấu hình production khác biệt.

## 22. Liên hệ với các khung và tiêu chuẩn

Các khung và tiêu chuẩn dưới đây có thể hỗ trợ xây dựng và quản trị yêu cầu an toàn trong Secure SDLC. Tổ chức cần đối chiếu phiên bản, phạm vi và nghĩa vụ áp dụng trước khi chuyển thành yêu cầu nội bộ.

- **ISO/IEC 27001** cung cấp yêu cầu đối với hệ thống quản lý an toàn thông tin, bao gồm quản lý rủi ro, trách nhiệm, kiểm soát và cải tiến. Các yêu cầu an toàn của sản phẩm cần liên kết với mục tiêu và rủi ro trong ISMS.
- **ISO/IEC 27002** cung cấp hướng dẫn về các biện pháp kiểm soát an toàn thông tin, có thể hỗ trợ xác định yêu cầu về truy cập, dữ liệu, vận hành, nhà cung cấp và giám sát.
- **ISO/IEC 27034** tập trung vào an toàn ứng dụng và có thể hỗ trợ tích hợp yêu cầu, kiểm soát và hoạt động bảo đảm vào vòng đời ứng dụng.
- **NIST Secure Software Development Framework (SSDF), SP 800-218** cung cấp thực hành phát triển phần mềm an toàn, hỗ trợ tổ chức xác định hoạt động và kết quả cần tích hợp vào quy trình phát triển.
- **NIST Cybersecurity Framework 2.0** giúp liên kết yêu cầu với quản trị, nhận diện, bảo vệ, phát hiện, ứng phó và phục hồi theo bối cảnh rủi ro.
- **OWASP ASVS** cung cấp yêu cầu xác minh bảo mật ứng dụng có cấu trúc, có thể dùng làm nguồn tham khảo để xây dựng tiêu chí kỹ thuật phù hợp với loại ứng dụng.
- **OWASP SAMM** hỗ trợ đánh giá và cải thiện năng lực bảo mật trong vòng đời phát triển phần mềm.

Không nên sao chép nguyên một danh sách yêu cầu từ tiêu chuẩn mà không xem xét bối cảnh. Cần chọn, điều chỉnh và truy vết yêu cầu theo tài sản, rủi ro, nghĩa vụ, kiến trúc và mức độ trưởng thành của tổ chức.

## Kết luận

Security requirement chuyển mục tiêu bảo vệ và kết quả đánh giá rủi ro thành điều kiện cụ thể mà sản phẩm, hệ thống và quy trình phát triển phải đáp ứng. Yêu cầu có chất lượng cần rõ ràng, có thể kiểm chứng, có nguồn và owner, được ưu tiên theo rủi ro, truy vết đến thiết kế và kiểm thử, đồng thời được quản lý khi bối cảnh thay đổi.

Trong Secure SDLC, yêu cầu an toàn phải được xem xét từ giai đoạn khởi tạo và duy trì qua thiết kế, phát triển, kiểm thử, phát hành, vận hành và ngừng hệ thống. Acceptance criteria cùng bằng chứng xác minh giúp phân biệt yêu cầu đã triển khai với yêu cầu thực sự đạt hiệu lực. Khi có khoảng trống, tổ chức cần đánh giá residual risk, xử lý hoặc phê duyệt ngoại lệ đúng thẩm quyền và theo dõi đến khi kết thúc. Cách làm này giúp quản trị rủi ro an toàn thông tin gắn với hoạt động phát triển phần mềm và mục tiêu kinh doanh.
