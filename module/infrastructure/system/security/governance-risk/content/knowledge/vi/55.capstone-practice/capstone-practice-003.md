# Xây risk register

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích mục đích và vai trò của risk register (sổ đăng ký rủi ro) trong quản trị rủi ro an toàn thông tin.
- Phân biệt rủi ro, sự kiện, sự cố, vấn đề, phát hiện kiểm toán và hành động khắc phục.
- Xây dựng phát biểu rủi ro rõ ràng theo quan hệ nguyên nhân, sự kiện và tác động.
- Thu thập thông tin từ tài sản, quy trình, dữ liệu, mối đe dọa, điểm yếu, kiểm soát và các nguồn phát hiện.
- Thiết kế cấu trúc risk register có định danh, phân loại, chủ sở hữu, đánh giá, xử lý, phê duyệt và bằng chứng.
- Đánh giá rủi ro vốn có và rủi ro còn lại theo phương pháp nhất quán.
- Liên kết rủi ro với khẩu vị, kiểm soát, kế hoạch xử lý và quyết định chấp nhận.
- Vận hành, rà soát và báo cáo risk register như một công cụ quản trị sống.

## 1. Risk register là gì?

**Risk register (sổ đăng ký rủi ro) là hồ sơ có cấu trúc dùng để ghi nhận, mô tả, phân loại, đánh giá, phân công trách nhiệm, theo dõi và báo cáo các rủi ro có thể ảnh hưởng đến mục tiêu của tổ chức.** Trong quản trị rủi ro an toàn thông tin, register giúp tổ chức nhìn thấy những tình huống có thể làm suy giảm tính bảo mật, toàn vẹn hoặc sẵn sàng của dữ liệu và hệ thống, đồng thời liên kết chúng với hoạt động kinh doanh, kiểm soát và quyết định quản trị.

Risk register không chỉ là một bảng liệt kê các điểm yếu kỹ thuật. Một lỗ hổng, phát hiện kiểm toán hoặc sự cố có thể là đầu vào để nhận diện rủi ro, nhưng hồ sơ rủi ro cần diễn tả tình huống có thể xảy ra và hậu quả đối với mục tiêu. Ví dụ, phát hiện một máy chủ chưa vá là thông tin về điểm yếu; rủi ro có thể là kẻ tấn công khai thác điểm yếu trên máy chủ có thể truy cập từ Internet, dẫn đến truy cập trái phép dữ liệu khách hàng hoặc gián đoạn dịch vụ.

Register giúp trả lời các câu hỏi quản trị:

- Tổ chức đang đối mặt với những rủi ro an toàn thông tin nào?
- Rủi ro liên quan đến mục tiêu, tài sản, dữ liệu, dịch vụ hoặc đơn vị nào?
- Nguyên nhân và sự kiện có thể xảy ra là gì?
- Tác động và khả năng xảy ra được đánh giá ra sao?
- Kiểm soát nào đang giảm rủi ro và bằng chứng hiệu lực ở đâu?
- Rủi ro còn lại có nằm trong khẩu vị đã được phê duyệt không?
- Ai sở hữu rủi ro, ai thực hiện hành động và ai có thẩm quyền quyết định?
- Kế hoạch xử lý nào đang quá hạn hoặc cần nguồn lực?
- Khi nào phải đánh giá lại hoặc chuyển cấp?

Một register tốt giúp lãnh đạo ưu tiên nguồn lực, chủ sở hữu rủi ro theo dõi trách nhiệm và bộ phận an toàn thông tin cung cấp thông tin nhất quán. Register cũng tạo dấu vết cho kiểm toán, đánh giá tuân thủ và xem xét của ban quản lý.

## 2. Phân biệt risk register với các hồ sơ liên quan

Các hệ thống GRC thường có nhiều loại hồ sơ. Chúng cần liên kết với nhau nhưng không nên gộp thành một loại.

| Hồ sơ | Nội dung chính | Quan hệ với risk register |
|---|---|---|
| Risk register | Tình huống rủi ro, đánh giá, owner, kiểm soát, xử lý và rủi ro còn lại. | Hồ sơ trung tâm để quản lý rủi ro. |
| Asset inventory/CMDB | Tài sản, hệ thống, dữ liệu, chủ sở hữu và quan hệ phụ thuộc. | Cung cấp đối tượng và bối cảnh chịu rủi ro. |
| Vulnerability register | Điểm yếu, lỗ hổng, mức độ, tài sản và trạng thái khắc phục. | Một lỗ hổng có thể làm tăng khả năng của một hoặc nhiều rủi ro. |
| Incident register | Sự cố đã xảy ra, thời điểm, phạm vi, tác động và phản ứng. | Sự cố có thể là bằng chứng, nguyên nhân hoặc tín hiệu để đánh giá lại rủi ro. |
| Issue/action log | Vấn đề đã hiện hữu hoặc nhiệm vụ cần khắc phục. | Hành động xử lý có thể được liên kết với một rủi ro. |
| Control register | Mục tiêu kiểm soát, mô tả, owner, tần suất và bằng chứng. | Kiểm soát làm thay đổi khả năng hoặc tác động và hỗ trợ đánh giá rủi ro còn lại. |
| Audit finding register | Phát hiện, tiêu chí, bằng chứng, nguyên nhân và khuyến nghị kiểm toán. | Phát hiện có thể cho thấy kiểm soát thiếu hiệu lực hoặc rủi ro chưa được ghi nhận. |
| Business continuity register | Hoạt động trọng yếu, phụ thuộc và mục tiêu khôi phục. | Cung cấp thông tin về tác động gián đoạn và yêu cầu phục hồi. |

Ví dụ, một sự cố lộ dữ liệu là sự kiện đã xảy ra. Risk register có thể được cập nhật để ghi nhận rủi ro tái diễn do quyền chia sẻ quá rộng hoặc thiếu giám sát. Kế hoạch khắc phục được theo dõi trong action log; kiểm soát mới được quản lý trong control register; bằng chứng và quyết định được liên kết về hồ sơ rủi ro.

Không nên tạo một risk record riêng cho mỗi cảnh báo hoặc ticket nếu chúng phản ánh cùng một tình huống rủi ro. Cũng không nên gộp các tình huống có nguyên nhân, tác động hoặc chủ sở hữu khác nhau chỉ để giảm số lượng hồ sơ.

## 3. Phân biệt rủi ro, sự kiện, sự cố, vấn đề và phát hiện

Việc dùng thuật ngữ nhất quán giúp register không trở thành danh sách mọi công việc chưa hoàn thành.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk (rủi ro) | Khả năng một sự kiện trong tương lai xảy ra và ảnh hưởng đến mục tiêu. | Tài khoản đặc quyền bị chiếm đoạt có thể dẫn đến thay đổi cấu hình và truy cập dữ liệu. |
| Event (sự kiện) | Điều đã xảy ra hoặc được quan sát, chưa nhất thiết gây tác động. | Có một lần đăng nhập từ vị trí bất thường. |
| Incident (sự cố) | Sự kiện hoặc chuỗi sự kiện đã gây hoặc có khả năng gây ảnh hưởng cần ứng phó theo quy trình. | Tài khoản bị sử dụng trái phép để tải dữ liệu. |
| Issue (vấn đề) | Tình trạng bất lợi đã tồn tại và cần được giải quyết. | Máy chủ đang chạy phiên bản phần mềm không còn được hỗ trợ. |
| Finding (phát hiện) | Kết quả kiểm tra cho thấy tiêu chí hoặc yêu cầu chưa được đáp ứng. | Kiểm toán xác định hồ sơ phê duyệt quyền truy cập thiếu bằng chứng. |
| Action (hành động) | Công việc được giao để xử lý nguyên nhân, hậu quả hoặc khoảng cách kiểm soát. | Bật MFA và rà soát toàn bộ tài khoản quản trị. |

Một phát hiện có thể dẫn đến một issue và làm tăng một risk. Một incident có thể cho thấy rủi ro đã hiện thực hóa hoặc cần đánh giá lại khả năng/tác động. Register nên liên kết các hồ sơ này bằng mã tham chiếu thay vì làm mất ngữ cảnh khi chuyển thông tin.

## 4. Cấu trúc phát biểu rủi ro

Phát biểu rủi ro (risk statement) là phần cốt lõi của một risk record. Một phát biểu tốt mô tả được nguyên nhân, sự kiện có thể xảy ra và tác động đến mục tiêu.

### Mẫu nguyên nhân – sự kiện – tác động

Có thể dùng cấu trúc:

**Do [nguyên nhân/điều kiện], [sự kiện không mong muốn] có thể xảy ra, dẫn đến [tác động đối với tài sản, dữ liệu, dịch vụ hoặc mục tiêu].**

Ví dụ:

“Do tài khoản quản trị dùng mật khẩu không được bảo vệ bằng MFA và có quyền truy cập từ Internet, kẻ tấn công có thể chiếm đoạt tài khoản, dẫn đến thay đổi cấu hình hệ thống và truy cập trái phép dữ liệu khách hàng.”

Phát biểu này chỉ ra:

- Nguyên nhân: tài khoản quản trị thiếu MFA và có bề mặt truy cập từ Internet.
- Sự kiện: tài khoản có thể bị chiếm đoạt.
- Tác động: thay đổi cấu hình và truy cập trái phép dữ liệu khách hàng.

### Viết nguyên nhân đủ cụ thể

Nguyên nhân có thể là:

- Điểm yếu kỹ thuật: cấu hình sai, phần mềm lỗi thời, thiếu mã hóa hoặc phân quyền quá rộng.
- Điểm yếu quy trình: thiếu phê duyệt, không rà soát định kỳ, không có bước xác minh.
- Yếu tố con người: thiếu kỹ năng, nhầm lẫn, áp lực hoặc hành vi cố ý.
- Yếu tố bên ngoài: mối đe dọa, nhà cung cấp, gián đoạn hạ tầng hoặc thay đổi môi trường.
- Thiếu năng lực: thiếu nhân sự, công cụ, dữ liệu hoặc khả năng giám sát.

Không nên ghi nguyên nhân quá chung như “con người”, “công nghệ” hoặc “thiếu bảo mật”. Cần mô tả điều kiện cụ thể có thể được kiểm tra hoặc xử lý.

### Mô tả sự kiện có thể xảy ra

Sự kiện nên là điều có thể xảy ra trong tương lai, không phải chỉ nhắc lại một điểm yếu. Dùng động từ cụ thể như bị truy cập trái phép, bị thay đổi, bị xóa, bị gián đoạn, bị tiết lộ, bị sử dụng sai mục đích hoặc không thể khôi phục.

### Nêu tác động đến mục tiêu

Tác động có thể gồm:

- Mất tính bảo mật, toàn vẹn hoặc sẵn sàng.
- Gián đoạn quy trình hoặc dịch vụ.
- Thiệt hại tài chính, chi phí khôi phục hoặc bồi thường.
- Ảnh hưởng quyền lợi khách hàng, nhân viên hoặc đối tác.
- Không đáp ứng nghĩa vụ pháp lý, quy định hoặc hợp đồng.
- Mất niềm tin, ảnh hưởng uy tín hoặc mục tiêu chiến lược.
- Mất khả năng chứng minh quyết định và kiểm soát.

Tác động cần gắn với bối cảnh. “Ảnh hưởng uy tín” đơn lẻ thường chưa đủ; cần nêu khách hàng, dịch vụ, nghĩa vụ hoặc hoạt động nào có thể bị ảnh hưởng.

### Tránh phát biểu rủi ro mơ hồ

| Phát biểu chưa tốt | Vấn đề | Cách viết rõ hơn |
|---|---|---|
| Có nguy cơ bị hacker tấn công. | Không nêu tài sản, điều kiện, sự kiện cụ thể hoặc tác động. | Do cổng quản trị có thể truy cập công khai và thiếu MFA, kẻ tấn công có thể chiếm đoạt tài khoản quản trị, dẫn đến thay đổi cấu hình và gián đoạn dịch vụ. |
| Nhân viên không tuân thủ chính sách. | Gán nhãn hành vi, không mô tả tình huống và hậu quả. | Do quy trình chia sẻ dữ liệu không có bước kiểm tra người nhận và công cụ mặc định cho phép liên kết công khai, nhân viên có thể chia sẻ nhầm hồ sơ khách hàng ra ngoài phạm vi được phép. |
| Hệ thống có lỗ hổng. | Đây là phát hiện kỹ thuật, chưa phải phát biểu rủi ro. | Do máy chủ Internet-facing chưa được vá lỗ hổng có thể khai thác, kẻ tấn công có thể thực thi mã trái phép, dẫn đến truy cập dữ liệu và gián đoạn dịch vụ. |
| Nhà cung cấp có rủi ro cao. | Không nêu dịch vụ phụ thuộc hoặc kịch bản tác động. | Do dịch vụ lưu trữ của nhà cung cấp chưa có bằng chứng kiểm thử khôi phục và phụ thuộc vào một vùng triển khai, gián đoạn kéo dài có thể làm tổ chức không truy cập được hồ sơ khách hàng. |

Một phát biểu không cần chứa mọi chi tiết điều tra. Có thể bổ sung bằng chứng, giả định và thông tin chưa xác định trong các trường riêng.

## 5. Xác định phạm vi và bối cảnh trước khi lập register

Register chỉ hữu ích khi xác định rõ phạm vi tổ chức, đơn vị, quy trình, tài sản và loại rủi ro được quản lý.

### Xác định phạm vi

Trước khi ghi nhận rủi ro, cần xác định:

- Đơn vị, công ty con, địa điểm hoặc dịch vụ thuộc phạm vi.
- Mục tiêu kinh doanh và mục tiêu an toàn thông tin cần bảo vệ.
- Hệ thống, ứng dụng, dữ liệu, hạ tầng và nhà cung cấp liên quan.
- Ranh giới trách nhiệm giữa tổ chức và bên thứ ba.
- Khoảng thời gian đánh giá và tần suất rà soát.
- Phương pháp đánh giá và thang đo được phê duyệt.

Phạm vi có thể bắt đầu từ một chương trình, dịch vụ hoặc đơn vị, sau đó mở rộng. Nếu phạm vi chưa bao phủ toàn bộ tổ chức, register cần ghi rõ giới hạn để người đọc không hiểu nhầm là danh mục đầy đủ.

### Hiểu bối cảnh và mục tiêu

Rủi ro chỉ có ý nghĩa khi liên kết với mục tiêu có thể bị ảnh hưởng. Ví dụ, mục tiêu “duy trì dịch vụ thanh toán trong giờ hoạt động” có thể chịu rủi ro từ mất kết nối, lỗi dữ liệu, chiếm quyền quản trị hoặc sự cố nhà cung cấp.

### Xác định tiêu chí rủi ro

Trước khi đánh giá, cần thống nhất:

- Thang khả năng xảy ra và tác động.
- Cách kết hợp thành mức rủi ro.
- Ngưỡng thấp, trung bình, cao và nghiêm trọng.
- Khẩu vị và giới hạn rủi ro.
- Quy tắc xử lý bất định và thiếu dữ liệu.
- Thẩm quyền phê duyệt phương án và chấp nhận rủi ro.
- Thời hạn đánh giá lại và chuyển cấp.

Không nên thay đổi thang điểm giữa các đơn vị mà không có quy tắc quy đổi. Nếu phải dùng nhiều phương pháp, cần ghi rõ phương pháp của từng hồ sơ.

## 6. Nguồn nhận diện rủi ro

Risk register nên được cập nhật từ nhiều nguồn để tránh phụ thuộc vào một cuộc workshop hoặc một nhóm chuyên môn.

| Nguồn | Thông tin có thể khai thác | Ví dụ rủi ro |
|---|---|---|
| Asset inventory/CMDB | Tài sản, chủ sở hữu, mức quan trọng, cấu hình và phụ thuộc. | Máy chủ trọng yếu thiếu bản vá hoặc không có owner. |
| Data inventory | Loại dữ liệu, phân loại, vị trí, luồng và quyền truy cập. | Dữ liệu khách hàng được sao chép sang môi trường thử nghiệm. |
| Threat intelligence | Mối đe dọa, chiến thuật, xu hướng khai thác và mục tiêu. | Tài khoản từ xa có nguy cơ bị lừa đảo chiếm đoạt. |
| Vulnerability assessment | Điểm yếu, lỗ hổng, mức độ và khả năng khai thác. | Lỗ hổng nghiêm trọng trên dịch vụ công khai. |
| Incident/near miss | Sự cố đã xảy ra, dấu hiệu tái diễn và điểm yếu kiểm soát. | Email giả mạo nhiều lần nhắm vào nhóm tài chính. |
| Audit/assessment | Phát hiện, tiêu chí không đạt và thiếu bằng chứng. | Quyền đặc quyền chưa được rà soát theo kỳ. |
| Change management | Thay đổi hệ thống, ứng dụng, dữ liệu và quy trình. | Triển khai thay đổi chưa đánh giá phụ thuộc hoặc quay lui. |
| Vendor management | Dịch vụ thuê ngoài, SLA, nhà thầu phụ và phát hiện. | Nhà cung cấp không thông báo sự cố theo điều khoản. |
| Business continuity/BIA | Hoạt động trọng yếu, MTPD, RTO, RPO và phụ thuộc. | Dịch vụ định danh không có phương án khôi phục phù hợp. |
| IAM/PAM | Tài khoản, quyền, xung đột SoD và hoạt động đặc quyền. | Tài khoản dịch vụ có quyền rộng nhưng không có chủ sở hữu. |
| Phản hồi của nhân viên/khách hàng | Khó khăn quy trình, hành vi bất thường và nhu cầu. | Nhân viên dùng kênh chia sẻ cá nhân vì công cụ được phê duyệt khó dùng. |

### Workshop nhận diện rủi ro

Một workshop có thể gồm các bước:

1. Chọn mục tiêu hoặc hoạt động cần đánh giá.
2. Xác định tài sản, dữ liệu, dịch vụ và phụ thuộc.
3. Xem xét mối đe dọa và điểm yếu.
4. Mô tả các sự kiện không mong muốn có thể xảy ra.
5. Xác định hậu quả đối với mục tiêu.
6. Xem xét kiểm soát hiện tại và bằng chứng.
7. Ghi giả định, thông tin chưa biết và nguồn cần xác minh.
8. Gán người chịu trách nhiệm và bước tiếp theo.

Nên có đại diện nghiệp vụ, chủ sở hữu tài sản/dữ liệu, vận hành, an toàn thông tin và các chức năng liên quan. Không nên để một nhóm kỹ thuật tự đánh giá toàn bộ tác động nghiệp vụ nếu họ không có đủ thông tin.

## 7. Thiết kế cấu trúc risk register

Một risk register cần đủ trường để quản lý vòng đời nhưng không nên yêu cầu mọi thông tin ngay khi tiếp nhận. Có thể chia trường thành nhóm định danh, mô tả, đánh giá, kiểm soát, xử lý, phê duyệt và giám sát.

### Nhóm định danh và quản lý

| Trường | Mục đích |
|---|---|
| Risk ID | Mã duy nhất, ổn định để liên kết hồ sơ. |
| Title | Tiêu đề ngắn, nêu tình huống rủi ro. |
| Status | Trạng thái như mới, đang đánh giá, đang xử lý, giám sát, chấp nhận hoặc đóng. |
| Date identified | Ngày nhận diện hoặc ghi nhận. |
| Source | Nguồn phát hiện: audit, incident, vulnerability, change, workshop hoặc vendor review. |
| Business unit/process | Đơn vị hoặc quy trình bị ảnh hưởng. |
| Category/taxonomy | Nhóm rủi ro theo taxonomy đã thống nhất. |
| Related records | Mã tài sản, sự cố, phát hiện, lỗ hổng, kiểm soát hoặc hành động liên quan. |

### Nhóm mô tả và bối cảnh

| Trường | Mục đích |
|---|---|
| Risk statement | Phát biểu nguyên nhân – sự kiện – tác động. |
| Cause | Nguyên nhân hoặc điều kiện làm rủi ro phát sinh. |
| Threat/event | Mối đe dọa hoặc sự kiện có thể xảy ra. |
| Vulnerability/condition | Điểm yếu hoặc điều kiện dễ bị tác động. |
| Impact/objective | Mục tiêu, tài sản, dữ liệu hoặc hoạt động có thể bị ảnh hưởng. |
| Assumptions/uncertainty | Giả định, giới hạn và thông tin chưa xác định. |
| Asset/data/service | Đối tượng chịu rủi ro và mức quan trọng. |

### Nhóm đánh giá

| Trường | Mục đích |
|---|---|
| Assessment method | Phương pháp và phiên bản thang đo. |
| Inherent likelihood | Khả năng xảy ra trước khi tính hiệu lực kiểm soát. |
| Inherent impact | Tác động trước khi tính hiệu lực kiểm soát. |
| Inherent risk rating | Mức rủi ro vốn có theo phương pháp. |
| Existing controls | Kiểm soát hiện có và phạm vi áp dụng. |
| Control effectiveness | Đánh giá thiết kế và vận hành kiểm soát. |
| Residual likelihood/impact | Khả năng và tác động còn lại sau kiểm soát. |
| Residual risk rating | Mức rủi ro còn lại. |
| Risk appetite comparison | So sánh với khẩu vị hoặc giới hạn được phê duyệt. |

### Nhóm trách nhiệm và xử lý

| Trường | Mục đích |
|---|---|
| Risk owner | Người chịu trách nhiệm quản lý rủi ro. |
| Control owner | Người chịu trách nhiệm kiểm soát liên quan. |
| Action owner | Người thực hiện từng hành động xử lý. |
| Treatment option | Giảm thiểu, tránh, chuyển giao/chia sẻ hoặc chấp nhận. |
| Treatment plan | Các hành động, phụ thuộc và kết quả mong đợi. |
| Due date | Hạn xử lý hoặc mốc kiểm tra. |
| Resources/dependencies | Nguồn lực, ngân sách, hệ thống hoặc nhà cung cấp phụ thuộc. |
| Approval | Người phê duyệt, thẩm quyền, thời điểm, điều kiện và lý do. |
| Acceptance expiry/review date | Ngày hết hạn hoặc rà soát quyết định chấp nhận. |

### Nhóm giám sát và bằng chứng

| Trường | Mục đích |
|---|---|
| Key risk indicator | Chỉ số hoặc điều kiện theo dõi rủi ro. |
| Trigger/reassessment event | Sự kiện kích hoạt đánh giá lại. |
| Last reviewed/next review | Ngày rà soát gần nhất và kế tiếp. |
| Evidence references | Liên kết đến bằng chứng và hồ sơ nguồn. |
| Action status | Trạng thái từng hành động. |
| Closure rationale | Căn cứ đóng hồ sơ. |
| Change history | Lịch sử cập nhật và quyết định. |

Không nhất thiết tất cả trường đều nằm trong một bảng phẳng. Có thể tách risk record, assessment, treatment action, approval và evidence thành các bảng hoặc thực thể liên kết. Điều quan trọng là có mã định danh và quan hệ rõ ràng.

## 8. Phân loại rủi ro bằng taxonomy

Risk taxonomy (hệ phân loại rủi ro) giúp tổ chức nhóm rủi ro theo một cách nhất quán để phân tích xu hướng, xác định owner và tổng hợp báo cáo.

Các nhóm tham khảo:

- Quản trị và chiến lược an toàn thông tin.
- Quản lý tài sản và dữ liệu.
- Quản lý định danh và truy cập.
- Bảo mật ứng dụng và phát triển phần mềm.
- Hạ tầng, mạng và cấu hình.
- Vận hành, thay đổi và quản lý bản vá.
- Sự cố và giám sát an toàn thông tin.
- Liên tục kinh doanh và khôi phục.
- Nhà cung cấp và chuỗi cung ứng.
- Quyền riêng tư và bảo vệ dữ liệu.
- Tuân thủ, pháp lý và hợp đồng.
- Con người, văn hóa và đào tạo.
- Quản lý vật lý và môi trường.

Một rủi ro có thể liên quan nhiều nhóm. Nên chọn một nhóm chính để báo cáo và cho phép thêm nhãn phụ khi cần. Nếu taxonomy quá chi tiết, người dùng khó chọn đúng; nếu quá chung, báo cáo không chỉ ra khu vực cần cải thiện.

Taxonomy cần có định nghĩa, owner, quy tắc gán nhóm và quy trình cập nhật. Thay đổi taxonomy cần xem xét ảnh hưởng đến báo cáo lịch sử và so sánh giữa các kỳ.

## 9. Đánh giá rủi ro vốn có

Inherent risk (rủi ro vốn có) là mức rủi ro trước khi xét đến hiệu lực của các kiểm soát đang áp dụng. Nó giúp thể hiện mức phơi lộ nền tảng nếu chưa tính tác dụng giảm thiểu của kiểm soát.

### Đánh giá khả năng xảy ra

Khả năng xảy ra có thể dựa trên:

- Tần suất hoặc xu hướng sự kiện tương tự.
- Mức độ phơi lộ của tài sản và bề mặt tấn công.
- Mức độ hấp dẫn của mục tiêu đối với mối đe dọa.
- Khả năng khai thác điểm yếu.
- Mức độ phổ biến của phương thức tấn công.
- Hiệu quả của các biện pháp phòng ngừa đã biết, nếu phương pháp đánh giá cho phép xét ở phần rủi ro vốn có hay phần kiểm soát.
- Mức độ không chắc chắn của thông tin.

### Đánh giá tác động

Tác động có thể được đánh giá theo:

- Bảo mật: dữ liệu có thể bị xem hoặc tiết lộ trái phép.
- Toàn vẹn: dữ liệu, cấu hình hoặc giao dịch có thể bị sửa đổi.
- Sẵn sàng: dịch vụ hoặc dữ liệu có thể không truy cập được.
- Khách hàng và con người: quyền lợi, trải nghiệm hoặc an toàn bị ảnh hưởng.
- Vận hành: quy trình, năng lực và mục tiêu kinh doanh bị gián đoạn.
- Tài chính: chi phí, tổn thất hoặc nghĩa vụ bồi thường.
- Pháp lý/tuân thủ: nghĩa vụ có thể không được đáp ứng.
- Uy tín: niềm tin của khách hàng và đối tác có thể suy giảm.

### Thang điểm minh họa

Một tổ chức có thể dùng thang năm mức cho khả năng và tác động. Bảng sau chỉ minh họa; cần điều chỉnh theo quy mô, ngành, dữ liệu và phương pháp đã được phê duyệt.

| Điểm | Khả năng xảy ra | Tác động |
|---:|---|---|
| 1 | Hiếm: ít có điều kiện xảy ra, chưa có dấu hiệu đáng kể trong bối cảnh đánh giá. | Không đáng kể: ảnh hưởng nhỏ, xử lý trong hoạt động thường lệ. |
| 2 | Ít khả năng: có thể xảy ra nhưng cần nhiều điều kiện đồng thời. | Nhỏ: ảnh hưởng giới hạn, có phương án thay thế và phục hồi đơn giản. |
| 3 | Có thể: đã có tiền lệ hoặc điều kiện xảy ra tương đối rõ. | Trung bình: một quy trình/nhóm bị ảnh hưởng, cần điều phối và nguồn lực bổ sung. |
| 4 | Có khả năng cao: điều kiện phơi lộ rõ hoặc sự kiện tương tự xảy ra thường xuyên. | Lớn: ảnh hưởng dịch vụ quan trọng, dữ liệu nhạy cảm hoặc nhiều đơn vị. |
| 5 | Gần như chắc chắn/rất thường xuyên trong bối cảnh đánh giá. | Rất nghiêm trọng: tác động diện rộng, kéo dài hoặc đe dọa mục tiêu trọng yếu/nghĩa vụ quan trọng. |

Điểm cần có căn cứ. Không nên chọn mức 3 chỉ vì thiếu dữ liệu; cần ghi nhận độ tin cậy, nguồn và giả định. Nếu tác động đến một chiều đặc biệt nghiêm trọng, phương pháp có thể quy định mức tối thiểu hoặc ngưỡng chuyển cấp bất kể điểm tổng.

### Tính mức rủi ro

Một mô hình đơn giản dùng tích của khả năng và tác động:

**Risk score = Likelihood × Impact**

Với thang 1–5, điểm số nằm trong khoảng 1 đến 25. Tổ chức có thể ánh xạ thành các dải thấp, trung bình, cao và nghiêm trọng. Dải cụ thể phải được phê duyệt; không có một cách chia duy nhất áp dụng cho mọi tổ chức.

Ví dụ minh họa:

| Điểm | Dải minh họa |
|---:|---|
| 1–4 | Thấp |
| 5–9 | Trung bình |
| 10–16 | Cao |
| 17–25 | Nghiêm trọng |

Không nên chỉ dựa vào phép nhân. Cần xem các ngưỡng bắt buộc, tác động đặc biệt, phụ thuộc và mức độ không chắc chắn. Một rủi ro có điểm số không quá cao nhưng liên quan đến an toàn con người, dữ liệu đặc biệt nhạy cảm hoặc nghĩa vụ quan trọng vẫn có thể cần chuyển cấp.

## 10. Ghi nhận kiểm soát hiện có

Sau khi đánh giá rủi ro vốn có, cần xác định các kiểm soát đang tồn tại và mức độ chúng thực sự làm giảm rủi ro.

### Thông tin của một kiểm soát

Mỗi kiểm soát liên quan nên có:

- Control ID và mục tiêu kiểm soát.
- Mô tả hoạt động, phạm vi và tần suất.
- Loại kiểm soát: phòng ngừa, phát hiện hoặc khắc phục.
- Chủ sở hữu và người vận hành.
- Hệ thống, dữ liệu và quy trình được bao phủ.
- Bằng chứng thiết kế và vận hành.
- Kết quả kiểm tra hoặc đánh giá hiệu lực.
- Các ngoại lệ, giới hạn và phụ thuộc.

### Hiệu lực thiết kế và hiệu lực vận hành

- **Design effectiveness:** kiểm soát có được thiết kế phù hợp để xử lý nguyên nhân hoặc giảm tác động của rủi ro không?
- **Operating effectiveness:** kiểm soát có được thực hiện nhất quán, đúng tần suất và có bằng chứng trong thực tế không?

Ví dụ, chính sách yêu cầu rà soát quyền mỗi quý có thể có thiết kế phù hợp. Nhưng nếu không có hồ sơ chứng minh các đợt rà soát đã diễn ra, hoặc các quyền không phù hợp không được thu hồi, hiệu lực vận hành chưa được chứng minh.

### Tránh tính kiểm soát không tồn tại hoặc không hiệu lực

Không nên ghi một kiểm soát vào register chỉ vì nó có trong chính sách. Cần xác minh kiểm soát đã được triển khai, có phạm vi bao phủ phù hợp và có bằng chứng. Nếu chưa có bằng chứng, ghi rõ trạng thái chưa xác minh hoặc chưa hiệu lực.

## 11. Đánh giá rủi ro còn lại

Residual risk (rủi ro còn lại) là mức rủi ro vẫn tồn tại sau khi xét các kiểm soát đang hoạt động và các điều kiện liên quan. Rủi ro còn lại không tự động bằng không khi có kiểm soát.

### Cách đánh giá

1. Xác định kiểm soát nào thực sự áp dụng cho rủi ro.
2. Xác minh phạm vi và hiệu lực thiết kế.
3. Xem xét bằng chứng vận hành trong kỳ phù hợp.
4. Đánh giá kiểm soát làm giảm khả năng, tác động hay cả hai.
5. Đánh giá lại khả năng và tác động còn lại.
6. Ghi giả định, giới hạn và mức độ tin cậy.
7. So sánh mức còn lại với khẩu vị và ngưỡng đã phê duyệt.

Không nên giảm điểm rủi ro theo một tỷ lệ tùy ý chỉ vì có nhiều kiểm soát. Các kiểm soát có thể phụ thuộc lẫn nhau, cùng thất bại do một nguyên nhân hoặc không bao phủ toàn bộ kịch bản.

### Ví dụ

Rủi ro vốn có: tài khoản quản trị có thể bị chiếm đoạt, dẫn đến thay đổi cấu hình và truy cập dữ liệu.

Kiểm soát hiện có:

- MFA cho tài khoản quản trị.
- PAM giới hạn quyền theo thời gian.
- Nhật ký phiên được lưu tập trung.
- Cảnh báo đăng nhập bất thường.

Nếu MFA và PAM được triển khai cho toàn bộ tài khoản trong phạm vi, có bằng chứng vận hành và được kiểm thử, khả năng xảy ra có thể giảm. Tuy nhiên, tác động nếu một tài khoản đặc quyền vẫn bị chiếm đoạt có thể còn lớn. Register cần thể hiện mức còn lại theo phương pháp, không tự động giảm cả khả năng và tác động như nhau.

### Rủi ro vốn có và rủi ro còn lại không phải hai tên cho cùng một điểm

Inherent risk giúp thấy mức phơi lộ trước kiểm soát. Residual risk phản ánh mức còn lại sau khi xét kiểm soát thực tế. Cần lưu cả hai để biết kiểm soát đã giảm rủi ro đến đâu và liệu phần còn lại có thể chấp nhận được không.

## 12. Liên kết với khẩu vị rủi ro

Risk appetite (khẩu vị rủi ro) thể hiện loại và mức rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. Risk register cần so sánh residual risk với khẩu vị, giới hạn và ngưỡng chuyển cấp.

Các trạng thái tham khảo:

- Trong khẩu vị: rủi ro còn lại nằm trong mức được phê duyệt và tiếp tục giám sát.
- Gần ngưỡng: cần theo dõi tăng cường hoặc xem xét biện pháp bổ sung.
- Vượt khẩu vị: cần kế hoạch xử lý hoặc quyết định chấp nhận ở cấp có thẩm quyền phù hợp.
- Chưa xác định: thiếu thông tin để kết luận; cần owner, kế hoạch xác minh và thời hạn.

Không nên coi “đã có người nhận trách nhiệm” là bằng chứng rủi ro đã nằm trong khẩu vị. Owner chịu trách nhiệm quản lý, nhưng việc chấp nhận cần đúng thẩm quyền và có căn cứ.

### Ngưỡng định tính và định lượng

Tổ chức có thể xác định ngưỡng theo:

- Điểm rủi ro hoặc mức độ phân loại.
- Loại dữ liệu hoặc hệ thống.
- Mức gián đoạn, tổn thất hoặc số người bị ảnh hưởng.
- Nghĩa vụ hợp đồng hoặc quy định.
- Số lượng ngoại lệ hoặc thời gian tồn tại.
- Điều kiện đặc biệt yêu cầu chuyển cấp.

Một số rủi ro có thể không được chấp nhận dù điểm định lượng thấp, chẳng hạn hành vi trái pháp luật hoặc vi phạm nguyên tắc bảo vệ dữ liệu cốt lõi. Các trường hợp này cần được quy định rõ trong chính sách và tiêu chí.

## 13. Chọn phương án xử lý rủi ro

Sau khi đánh giá, risk owner đề xuất phương án xử lý. Bốn hướng thường gặp:

| Phương án | Ý nghĩa | Ví dụ |
|---|---|---|
| Avoid (tránh) | Dừng hoặc thay đổi hoạt động tạo ra rủi ro. | Không triển khai một tích hợp không đáp ứng yêu cầu bảo vệ dữ liệu. |
| Mitigate (giảm thiểu) | Triển khai hoặc cải thiện kiểm soát để giảm khả năng/tác động. | Bật MFA, giới hạn quyền, mã hóa và giám sát. |
| Transfer/share (chuyển giao/chia sẻ) | Chuyển một phần hậu quả hoặc trách nhiệm theo hợp đồng/bảo hiểm/cơ chế khác. | Mua bảo hiểm phù hợp hoặc quy định trách nhiệm nhà cung cấp. |
| Accept (chấp nhận) | Chấp nhận rủi ro còn lại trong phạm vi và thẩm quyền hợp lệ. | Chấp nhận tạm thời rủi ro thấp khi chi phí xử lý vượt lợi ích, kèm giám sát và ngày rà soát. |

Chuyển giao không loại bỏ toàn bộ rủi ro. Thuê ngoài dịch vụ có thể chuyển một số trách nhiệm vận hành nhưng tổ chức vẫn chịu rủi ro về dữ liệu, dịch vụ, giám sát và nghĩa vụ của mình.

### Thiết kế treatment plan

Một kế hoạch xử lý cần có:

- Hành động cụ thể và kết quả mong đợi.
- Rủi ro hoặc nguyên nhân được xử lý.
- Chủ sở hữu hành động.
- Thời hạn và mốc trung gian.
- Nguồn lực, ngân sách và phụ thuộc.
- Kiểm soát bù trừ trong thời gian chờ.
- Bằng chứng cần cung cấp.
- Tiêu chí xác minh và điều kiện hoàn tất.
- Cách đánh giá lại residual risk.

Hành động như “nâng cao bảo mật” hoặc “tăng cường giám sát” chưa đủ cụ thể. Cần chuyển thành công việc có thể kiểm chứng, chẳng hạn “bật MFA cho toàn bộ tài khoản quản trị thuộc phạm vi, xác minh qua báo cáo IAM và kiểm tra mẫu đăng nhập”.

## 14. Chủ sở hữu rủi ro và phân định trách nhiệm

Risk owner là người chịu trách nhiệm quản lý rủi ro trong phạm vi được giao. Họ không nhất thiết là người trực tiếp thực hiện mọi hành động kỹ thuật.

| Vai trò | Trách nhiệm |
|---|---|
| Risk owner | Hiểu rủi ro, duy trì hồ sơ, đánh giá, đề xuất xử lý và theo dõi rủi ro còn lại. |
| Asset/data/process owner | Cung cấp bối cảnh, mức quan trọng, tác động và nhu cầu nghiệp vụ. |
| Control owner | Vận hành kiểm soát, cung cấp bằng chứng và xử lý thiếu sót. |
| Action owner | Thực hiện hành động cụ thể theo kế hoạch và thời hạn. |
| Risk coordinator | Quản lý chất lượng register, điều phối, nhắc việc và báo cáo. |
| Security/risk function | Hướng dẫn phương pháp, thách thức đánh giá và giám sát mức độ nhất quán. |
| Legal/compliance/privacy | Đánh giá nghĩa vụ, hợp đồng, quyền riêng tư và yêu cầu liên quan. |
| Approver/risk acceptance authority | Phê duyệt phương án hoặc chấp nhận rủi ro trong thẩm quyền. |
| Assurance/internal audit | Đánh giá độc lập khi thuộc phạm vi và cung cấp phát hiện. |

### Tránh xung đột trách nhiệm

Người tạo hồ sơ không nên tự phê duyệt quyết định chấp nhận rủi ro nếu quy định yêu cầu độc lập. Người thực hiện kiểm soát không nên là người duy nhất xác nhận hiệu lực kiểm soát có rủi ro cao. Người có thẩm quyền cần được xác định theo loại rủi ro và mức còn lại, không chỉ theo chức danh.

### RACI minh họa

| Hoạt động | Risk owner | Asset/process owner | Control owner | Security/risk | Approver |
|---|---|---|---|---|---|
| Nhận diện rủi ro | A/R | C | C | C | I |
| Đánh giá tác động | A | R/C | C | C | I |
| Đánh giá kiểm soát | A | C | R | C | I |
| Đề xuất xử lý | A/R | C | C | C | I |
| Phê duyệt kế hoạch/chấp nhận | R | C | C | C | A |
| Thực hiện kiểm soát | A | C | R | C | I |
| Xác minh hiệu lực | A | C | C | R/C | I |
| Rà soát rủi ro còn lại | A/R | C | C | C | I |

RACI cần được điều chỉnh theo cơ cấu thực tế. Mỗi hoạt động nên có một vai trò Accountable rõ ràng; quyền phê duyệt phải khớp với ma trận thẩm quyền.

## 15. Trạng thái và vòng đời của risk record

Register cần thể hiện hồ sơ đang ở đâu trong quy trình. Bộ trạng thái có thể gồm:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Draft | Đang chuẩn bị thông tin. | Người tạo hoàn tất dữ liệu tối thiểu và gửi. |
| Submitted | Đã gửi vào quy trình. | Có nguồn, mô tả, tài sản/hoạt động và người gửi. |
| Triage | Đang kiểm tra tính hợp lệ, trùng lặp và phạm vi. | Chấp nhận, yêu cầu bổ sung hoặc loại có lý do. |
| Assessment | Đang nhận diện và đánh giá. | Có risk statement, đánh giá, kiểm soát và giả định. |
| Treatment planning | Đang xây dựng phương án và hành động. | Có lựa chọn, owner, deadline và tiêu chí. |
| Pending approval | Chờ người có thẩm quyền quyết định. | Hồ sơ đủ căn cứ và đúng tuyến phê duyệt. |
| In treatment | Kế hoạch đã được duyệt và đang thực hiện. | Có bằng chứng hoàn thành để xác minh. |
| Validation | Đang xác minh hành động/kiểm soát. | Đạt tiêu chí hoặc quay lại xử lý. |
| Monitoring | Rủi ro còn lại được theo dõi. | Có owner, chỉ số, trigger và ngày rà soát. |
| Accepted | Rủi ro được chấp nhận theo thẩm quyền. | Có điều kiện, thời hạn và ngày xem xét lại. |
| Closed | Hồ sơ đáp ứng tiêu chí đóng. | Có căn cứ, bằng chứng và quyết định cần thiết. |
| Reopened | Hồ sơ được mở lại do thay đổi hoặc bằng chứng mới. | Có lý do và người nhận trách nhiệm. |
| Rejected/duplicate | Hồ sơ ngoài phạm vi hoặc trùng lặp. | Có lý do và liên kết hồ sơ gốc nếu có. |

Trạng thái hồ sơ không đồng nghĩa với mức rủi ro. Một hồ sơ ở trạng thái Monitoring vẫn có thể là rủi ro cao; một hồ sơ ở trạng thái Closed không có nghĩa rủi ro bằng không. Cần quản lý riêng trạng thái công việc và trạng thái rủi ro.

## 16. Ví dụ risk register mẫu

Bảng dưới đây minh họa cách ghi nhận rủi ro trong một tổ chức cung cấp dịch vụ trực tuyến. Các mức và thời hạn là giả định để thực hành, không phải ngưỡng bắt buộc cho mọi tổ chức.

| ID | Nhóm | Phát biểu rủi ro tóm tắt | Tài sản/hoạt động | Inherent | Kiểm soát hiện có | Residual | Owner | Hướng xử lý |
|---|---|---|---|---|---|---|---|---|
| R-001 | IAM | Do một số tài khoản quản trị chưa được bảo vệ bằng MFA và có quyền rộng, kẻ tấn công có thể chiếm đoạt tài khoản, dẫn đến thay đổi cấu hình và truy cập dữ liệu khách hàng. | Nền tảng đám mây, dữ liệu khách hàng | 4×5 = 20, nghiêm trọng | MFA một phần, nhật ký đăng nhập, rà soát quyền chưa đầy đủ | 3×5 = 15, cao | Chủ sở hữu nền tảng | Giảm thiểu: bao phủ MFA, PAM/JIT, rà soát quyền và giám sát. |
| R-002 | Data governance | Do dữ liệu thử nghiệm được sao chép từ môi trường thật mà chưa ẩn danh đầy đủ, người không có nhu cầu có thể truy cập dữ liệu khách hàng, dẫn đến tiết lộ thông tin. | Môi trường phát triển/kiểm thử | 4×4 = 16, cao | Quyền truy cập theo nhóm, hướng dẫn xử lý dữ liệu | 3×4 = 12, cao | Chủ sở hữu dữ liệu | Giảm thiểu: dữ liệu giả lập/ẩn danh, kiểm soát export và rà soát quyền. |
| R-003 | Vulnerability | Do máy chủ Internet-facing chưa được vá lỗ hổng nghiêm trọng, kẻ tấn công có thể khai thác máy chủ, dẫn đến thực thi mã trái phép hoặc gián đoạn dịch vụ. | Máy chủ ứng dụng | 4×4 = 16, cao | Quét lỗ hổng định kỳ, firewall, giám sát | 3×4 = 12, cao | Chủ sở hữu ứng dụng | Giảm thiểu: vá lỗi theo SLA, kiểm tra lại và giới hạn bề mặt tấn công. |
| R-004 | Vendor | Do dịch vụ lưu trữ phụ thuộc vào một nhà cung cấp và chưa có bằng chứng kiểm thử khôi phục phù hợp, gián đoạn của nhà cung cấp có thể làm tổ chức không truy cập được hồ sơ. | Dịch vụ lưu trữ hồ sơ | 3×5 = 15, cao | SLA cơ bản, backup do nhà cung cấp quản lý | 3×4 = 12, cao | Chủ sở hữu dịch vụ | Giảm thiểu/chia sẻ: xác minh DR, quyền xuất dữ liệu và phương án thay thế. |
| R-005 | Incident | Do nhân viên chưa có quy trình báo cáo email đáng ngờ dễ sử dụng và phản hồi chưa nhất quán, email lừa đảo có thể không được phát hiện sớm, dẫn đến chiếm đoạt tài khoản. | Email doanh nghiệp, định danh người dùng | 3×4 = 12, cao | Bộ lọc email, đào tạo định kỳ | 2×4 = 8, trung bình | Chủ sở hữu an toàn thông tin | Giảm thiểu: cải thiện nút báo cáo, phản hồi và đào tạo theo vai trò. |
| R-006 | Business continuity | Do dịch vụ định danh là phụ thuộc chung nhưng chưa có phương án khôi phục được kiểm thử, sự cố định danh có thể làm nhiều ứng dụng trọng yếu không thể truy cập. | IAM, các ứng dụng nghiệp vụ | 3×5 = 15, cao | Backup cấu hình, hỗ trợ nhà cung cấp | 3×5 = 15, cao | Chủ sở hữu IAM | Giảm thiểu: xây phương án dự phòng, diễn tập và xác minh RTO/RPO. |

Bảng rút gọn giúp xem tổng quan. Mỗi hồ sơ thực tế cần mô tả đầy đủ căn cứ, phạm vi, phương pháp, kiểm soát, hành động, người phê duyệt, thời hạn và bằng chứng. Điểm số trong ví dụ chỉ minh họa cách trình bày; không nên sử dụng trực tiếp làm kết quả đánh giá của tổ chức.

## 17. Một risk record hoàn chỉnh: tài khoản quản trị

Ví dụ sau minh họa cách mở rộng một dòng register thành hồ sơ có thể quản lý và kiểm toán.

### Thông tin nhận diện

- Risk ID: R-001.
- Tiêu đề: Chiếm đoạt tài khoản quản trị nền tảng đám mây.
- Nguồn: rà soát IAM và kiểm tra cấu hình truy cập.
- Tài sản: nền tảng đám mây lưu trữ dữ liệu khách hàng.
- Chủ sở hữu: chủ sở hữu nền tảng.
- Phát biểu: Do một số tài khoản quản trị chưa được bảo vệ bằng MFA và có quyền truy cập rộng, kẻ tấn công có thể chiếm đoạt tài khoản, dẫn đến thay đổi cấu hình, truy cập trái phép dữ liệu khách hàng hoặc gián đoạn dịch vụ.

### Đánh giá vốn có

- Khả năng: 4 – có khả năng cao, do tài khoản đặc quyền có bề mặt truy cập lớn và thiếu một lớp xác thực.
- Tác động: 5 – rất nghiêm trọng, vì tài khoản có thể thay đổi cấu hình và truy cập nhiều dữ liệu/dịch vụ.
- Mức vốn có: 20/25 theo thang minh họa.
- Giả định: tài khoản còn hoạt động và có quyền trên môi trường sản xuất; cần xác minh số lượng tài khoản và lịch sử truy cập.

### Kiểm soát hiện có

| Kiểm soát | Phạm vi | Bằng chứng cần kiểm tra | Nhận định |
|---|---|---|---|
| MFA | Một phần tài khoản quản trị | Báo cáo bao phủ tài khoản và cấu hình xác thực | Chưa bao phủ toàn bộ. |
| Nhật ký đăng nhập | Nền tảng đám mây | Log xác thực, thời gian lưu và quyền truy cập | Cần kiểm tra độ đầy đủ và khả năng truy vết. |
| Rà soát quyền | Theo chu kỳ | Hồ sơ xác nhận của owner và quyết định thu hồi | Có đợt rà soát quá hạn. |
| PAM/JIT | Một số nhóm quản trị | Cấu hình cấp quyền, thời hạn và log phiên | Chưa áp dụng nhất quán. |

### Đánh giá còn lại

Do MFA, PAM và rà soát quyền chưa bao phủ đầy đủ, khả năng còn lại được đánh giá ở mức 3. Tác động vẫn ở mức 5 vì nếu một tài khoản đặc quyền bị chiếm đoạt, hậu quả tiềm tàng vẫn lớn. Residual risk minh họa là 15/25, mức cao và vượt ngưỡng giả định của tổ chức.

### Kế hoạch xử lý

| Hành động | Owner | Hạn minh họa | Bằng chứng hoàn thành |
|---|---|---|---|
| Lập danh sách đầy đủ tài khoản quản trị và chủ sở hữu. | IAM owner | 2 tuần | Báo cáo đối chiếu với danh mục tài sản và danh tính. |
| Bật MFA cho toàn bộ tài khoản quản trị trong phạm vi. | Cloud platform team | 30 ngày | Báo cáo cấu hình và kết quả kiểm tra mẫu. |
| Triển khai PAM/JIT cho thao tác quản trị trọng yếu. | IAM/PAM owner | 60 ngày | Cấu hình, phê duyệt và nhật ký phiên. |
| Rà soát và thu hồi quyền không cần thiết. | System owner | 30 ngày | Hồ sơ recertification và nhật ký thu hồi. |
| Kiểm tra cảnh báo đăng nhập bất thường. | SOC owner | 30 ngày | Quy tắc cảnh báo, kết quả kiểm thử và ticket. |

### Phê duyệt và theo dõi

Vì residual risk còn cao, risk owner cần trình cấp có thẩm quyền xem xét kế hoạch, nguồn lực và biện pháp tạm thời. Nếu cần chấp nhận rủi ro trong thời gian triển khai, hồ sơ phải nêu phạm vi, lý do, biện pháp bù trừ, người phê duyệt, thời hạn và ngày xem xét lại.

Chỉ đóng kế hoạch xử lý sau khi bằng chứng được xác minh và đánh giá lại residual risk. Nếu mức còn lại vẫn vượt khẩu vị, hồ sơ cần tiếp tục xử lý hoặc được chấp nhận theo đúng thẩm quyền; không được hạ mức chỉ vì các task đã đóng.

## 18. Quản trị register như một quy trình sống

Risk register cần được duy trì thường xuyên. Nếu chỉ cập nhật trước kỳ kiểm toán, dữ liệu dễ lỗi thời và không phản ánh trạng thái rủi ro thực tế.

### Khi nào tạo hoặc cập nhật rủi ro?

- Có hệ thống, sản phẩm, dịch vụ hoặc quy trình mới.
- Có thay đổi kiến trúc, quyền, nhà cung cấp hoặc luồng dữ liệu.
- Có sự cố, near miss hoặc dấu hiệu tấn công mới.
- Có phát hiện kiểm toán hoặc kiểm tra kiểm soát.
- Có lỗ hổng hoặc sai lệch cấu hình trọng yếu.
- Có thay đổi nghĩa vụ, hợp đồng hoặc yêu cầu khách hàng.
- Kết quả diễn tập không đạt mục tiêu.
- Chỉ số rủi ro vượt ngưỡng hoặc xu hướng xấu đi.
- Kiểm soát thất bại hoặc ngoại lệ hết hạn.

### Chu kỳ rà soát

Tần suất cần dựa trên mức rủi ro, mức quan trọng và tốc độ thay đổi. Rủi ro cao hoặc vượt khẩu vị có thể cần rà soát thường xuyên hơn rủi ro thấp ổn định. Ngoài rà soát định kỳ, cần có đánh giá lại theo sự kiện.

### Kiểm tra chất lượng register

Risk coordinator có thể kiểm tra:

- Hồ sơ có phát biểu rủi ro rõ và không trùng lặp không?
- Tài sản, đơn vị và owner có còn đúng không?
- Đánh giá có căn cứ và đúng phương pháp không?
- Kiểm soát có bằng chứng hiệu lực không?
- Residual risk có phản ánh kiểm soát thực tế không?
- Hành động có owner, hạn và tiêu chí hoàn thành không?
- Quyết định chấp nhận có đúng thẩm quyền và còn hiệu lực không?
- Hồ sơ có ngày rà soát và trigger tiếp theo không?
- Liên kết đến incident, finding, control và evidence có hoạt động không?

### Quản lý thay đổi và lịch sử

Mọi thay đổi quan trọng về điểm số, owner, trạng thái, phương án hoặc quyết định cần có lịch sử. Không ghi đè giá trị cũ mà không lưu người sửa, thời điểm và lý do. Khi thay đổi phương pháp đánh giá, cần ghi phiên bản và đánh giá ảnh hưởng đến khả năng so sánh lịch sử.

## 19. Bằng chứng và khả năng kiểm toán

Risk register là một hồ sơ quản trị, vì vậy mỗi kết luận cần có nguồn và bằng chứng phù hợp.

| Nội dung cần chứng minh | Bằng chứng tham khảo |
|---|---|
| Rủi ro được nhận diện từ nguồn hợp lệ | Báo cáo quét, incident ID, audit finding, biên bản workshop hoặc change record. |
| Tài sản và chủ sở hữu chính xác | CMDB, data inventory, hồ sơ phân công và xác nhận owner. |
| Phát biểu rủi ro có căn cứ | Mô tả nguyên nhân, mối đe dọa, điểm yếu, tác động và nguồn dữ liệu. |
| Đánh giá nhất quán | Phương pháp, thang đo, giả định, dữ liệu và người đánh giá. |
| Kiểm soát tồn tại và hoạt động | Chính sách, cấu hình, log, mẫu kiểm tra, báo cáo vận hành và kết quả test. |
| Kế hoạch được phê duyệt | Quyết định, người phê duyệt, thẩm quyền, điều kiện và thời điểm. |
| Hành động hoàn thành | Ticket, cấu hình, kết quả quét lại, biên bản và xác nhận owner. |
| Residual risk được đánh giá | Kết quả kiểm soát, đánh giá sau xử lý và so sánh với khẩu vị. |
| Rủi ro được chấp nhận hợp lệ | Hồ sơ acceptance, lý do, phạm vi, thời hạn, điều kiện và ngày rà soát. |
| Rủi ro được đóng đúng điều kiện | Bằng chứng xác minh, căn cứ đóng và phê duyệt nếu cần. |

Không nên lưu mọi tài liệu bằng cách đính kèm bản sao vào từng risk record. Có thể dùng tham chiếu đến kho bằng chứng được kiểm soát, bảo đảm người có thẩm quyền truy cập và hồ sơ không mất liên kết khi tài liệu được cập nhật.

## 20. Báo cáo từ risk register

Register là nguồn dữ liệu cho báo cáo quản trị. Báo cáo nên tổng hợp trạng thái và chỉ ra quyết định cần đưa ra, không chỉ đếm số dòng.

### Báo cáo cho lãnh đạo

Thông tin thường cần gồm:

- Số lượng và xu hướng rủi ro theo mức.
- Rủi ro cao/nghiêm trọng và rủi ro vượt khẩu vị.
- Rủi ro mới, tăng mức hoặc tái mở.
- Hành động quá hạn và phụ thuộc cần tháo gỡ.
- Ngoại lệ/chấp nhận rủi ro sắp hết hạn.
- Rủi ro tập trung theo hệ thống, dữ liệu, đơn vị hoặc nhà cung cấp.
- Rủi ro còn lại và quyết định cần phê duyệt.

### Báo cáo cho risk owner

Owner cần xem danh sách rủi ro được giao, đánh giá, hành động, deadline, bằng chứng, ngoại lệ, trigger và ngày rà soát. Báo cáo cần hỗ trợ quản lý công việc hằng ngày.

### Báo cáo cho chức năng an toàn thông tin/GRC

Nhóm GRC cần theo dõi chất lượng dữ liệu, hồ sơ thiếu owner, đánh giá quá hạn, rủi ro vượt khẩu vị, trạng thái kiểm soát, phát hiện lặp lại và xu hướng theo taxonomy.

### Chỉ số chất lượng register

| Chỉ số | Cách hiểu |
|---|---|
| Tỷ lệ rủi ro có owner | Rủi ro đang mở có owner / tổng rủi ro đang mở. |
| Tỷ lệ hồ sơ có risk statement đầy đủ | Hồ sơ đạt cấu trúc nguyên nhân – sự kiện – tác động / hồ sơ được lấy mẫu. |
| Tỷ lệ đánh giá còn hiệu lực | Hồ sơ được rà soát trong chu kỳ / hồ sơ đến hạn rà soát. |
| Rủi ro cao quá hạn | Số rủi ro cao có hành động quá hạn. |
| Tỷ lệ hành động được xác minh | Hành động hoàn thành có bằng chứng xác minh / tổng hành động được báo hoàn thành. |
| Ngoại lệ chấp nhận quá hạn | Số quyết định acceptance hết hạn nhưng chưa tái phê duyệt hoặc xử lý. |
| Tỷ lệ hồ sơ liên kết bằng chứng | Hồ sơ có nguồn/bằng chứng phù hợp / hồ sơ thuộc phạm vi. |
| Tỷ lệ tái mở | Hồ sơ tái mở / hồ sơ đã đóng trong kỳ. |

Chỉ số cần có định nghĩa, nguồn dữ liệu, owner, tần suất và giới hạn. Không nên đặt mục tiêu giảm số lượng rủi ro bằng cách xóa hoặc gộp hồ sơ không có căn cứ. Số lượng rủi ro tăng có thể phản ánh khả năng nhận diện tốt hơn chứ không nhất thiết trạng thái bảo mật xấu đi.

## 21. Lỗi thường gặp khi xây risk register

- **Biến register thành danh sách lỗ hổng:** ghi điểm yếu kỹ thuật mà không nêu sự kiện và tác động đến mục tiêu.
- **Phát biểu rủi ro quá chung:** không thể xác định owner, kiểm soát hoặc hành động phù hợp.
- **Gộp nhiều rủi ro khác bản chất:** làm mất khác biệt về nguyên nhân, tác động và trách nhiệm.
- **Tạo quá nhiều hồ sơ trùng:** mỗi ticket hoặc cảnh báo trở thành một risk record riêng mà không xét tình huống chung.
- **Không liên kết tài sản và quy trình:** không biết rủi ro ảnh hưởng đến dịch vụ hoặc dữ liệu nào.
- **Đánh giá theo cảm nhận:** điểm số không có tiêu chí, dữ liệu hoặc giả định.
- **Nhầm inherent với residual:** tính điểm sau kiểm soát nhưng ghi là rủi ro vốn có hoặc ngược lại.
- **Coi kiểm soát trên giấy là hiệu lực:** không xác minh phạm vi và hoạt động thực tế.
- **Giảm residual risk theo số lượng kiểm soát:** không đánh giá kiểm soát có xử lý đúng nguyên nhân hay không.
- **Không so sánh với khẩu vị:** rủi ro cao không có quyết định hoặc kế hoạch phù hợp.
- **Không có owner hoặc owner chỉ mang tính hình thức:** hồ sơ không có người chịu trách nhiệm thực sự.
- **Kế hoạch không đo được:** hành động chung chung, không có deadline hoặc tiêu chí xác minh.
- **Chấp nhận rủi ro vô thời hạn:** không có điều kiện, ngày hết hạn hoặc trigger đánh giá lại.
- **Đóng hồ sơ khi ticket đóng:** chưa xác minh hiệu lực và rủi ro còn lại.
- **Không cập nhật sau sự cố hoặc thay đổi:** register không phản ánh bối cảnh mới.
- **Chỉ báo cáo màu sắc và số lượng:** lãnh đạo không biết cần quyết định hoặc cấp nguồn lực gì.
- **Không giữ lịch sử:** không thể giải thích vì sao điểm số, owner hoặc quyết định đã thay đổi.

## 22. Bài tập tổng hợp: xây risk register cho dịch vụ trực tuyến

### Bối cảnh

Một doanh nghiệp cung cấp nền tảng đặt hàng trực tuyến đang mở rộng sang nhiều khu vực. Dịch vụ xử lý thông tin tài khoản, dữ liệu liên hệ, đơn hàng và giao dịch thanh toán. Hệ thống chạy trên hạ tầng đám mây, sử dụng một nhà cung cấp thanh toán, một nền tảng gửi email và dịch vụ định danh tập trung.

Trong quá trình rà soát, nhóm ghi nhận:

- Một số tài khoản quản trị chưa bật MFA.
- Máy chủ ứng dụng có lỗ hổng nghiêm trọng chưa được vá.
- Dữ liệu khách hàng được sao chép sang môi trường kiểm thử để điều tra lỗi.
- Nhà cung cấp thanh toán chưa cung cấp bằng chứng diễn tập khôi phục gần nhất.
- Nhân viên hỗ trợ có thể xem nhiều hồ sơ khách hàng hơn phạm vi công việc.
- Chưa có quy trình thống nhất để báo cáo email đáng ngờ.
- Dịch vụ định danh tập trung chưa được kiểm thử khôi phục toàn chuỗi.
- Một số hành động từ kiểm toán trước đã quá hạn.

### Nhiệm vụ

1. Xác định phạm vi và mục tiêu cần bảo vệ của dịch vụ.
2. Phân nhóm các phát hiện thành rủi ro, issue, finding hoặc hành động; giải thích cách liên kết hồ sơ.
3. Xây dựng ít nhất sáu risk statement theo cấu trúc nguyên nhân – sự kiện – tác động.
4. Gán taxonomy, tài sản/dữ liệu/quy trình và nguồn phát hiện cho từng rủi ro.
5. Đề xuất thang khả năng và tác động; đánh giá inherent risk có nêu căn cứ và giả định.
6. Xác định kiểm soát hiện có, phạm vi và bằng chứng cần kiểm tra.
7. Đánh giá residual risk và so sánh với khẩu vị rủi ro giả định đã được phê duyệt trong bài tập.
8. Chọn phương án xử lý và xây treatment plan có owner, deadline, nguồn lực và tiêu chí xác minh.
9. Xác định người phê duyệt đối với kế hoạch và các trường hợp cần chấp nhận rủi ro.
10. Thiết kế ngày rà soát, KRI hoặc trigger cho từng rủi ro trọng yếu.
11. Xây báo cáo tóm tắt cho lãnh đạo và danh sách công việc cho risk owner.

### Mẫu bảng làm việc

| ID | Risk statement | Asset/process | Inherent L×I | Controls/evidence | Residual L×I | Owner | Treatment/action | Due/review |
|---|---|---|---|---|---|---|---|---|
| R-01 | Ghi phát biểu nguyên nhân – sự kiện – tác động. | Ghi tài sản và hoạt động. | Ghi điểm và căn cứ. | Ghi kiểm soát, phạm vi, bằng chứng. | Ghi điểm sau kiểm soát. | Ghi vai trò chịu trách nhiệm. | Ghi phương án và hành động. | Ghi hạn và ngày rà soát. |
| R-02 |  |  |  |  |  |  |  |  |
| R-03 |  |  |  |  |  |  |  |  |
| R-04 |  |  |  |  |  |  |  |  |
| R-05 |  |  |  |  |  |  |  |  |
| R-06 |  |  |  |  |  |  |  |  |

### Gợi ý phân tích

- Tài khoản quản trị thiếu MFA có thể dẫn đến chiếm đoạt quyền và ảnh hưởng rộng; cần xác minh số lượng, phạm vi quyền và cơ chế PAM.
- Lỗ hổng máy chủ là đầu vào kỹ thuật; phát biểu rủi ro cần nêu khả năng khai thác, tài sản và hậu quả đối với dịch vụ/dữ liệu.
- Dữ liệu thật trong môi trường kiểm thử cần được xem xét theo loại dữ liệu, quyền truy cập, mục đích và biện pháp ẩn danh.
- Rủi ro nhà cung cấp thanh toán cần xét tính phụ thuộc, SLA, khả năng phục hồi, phương án thay thế và bằng chứng diễn tập.
- Quyền xem hồ sơ khách hàng cần được đánh giá theo need-to-know, least privilege và xung đột nhiệm vụ.
- Thiếu quy trình báo cáo email đáng ngờ có thể làm chậm phát hiện; cần xét cả công cụ, văn hóa và phản hồi.
- Dịch vụ định danh là phụ thuộc chung; cần liên kết với các ứng dụng sử dụng dịch vụ và mục tiêu RTO/RPO.
- Hành động kiểm toán quá hạn cần truy về rủi ro và kiểm soát liên quan; không chỉ tạo một rủi ro mới cho mỗi task quá hạn.
- Nếu residual risk vượt khẩu vị, cần có quyết định xử lý hoặc chấp nhận đúng thẩm quyền, thời hạn và điều kiện.

## 23. Checklist rà soát một risk register

Trước khi đưa register vào báo cáo quản trị, có thể rà soát theo checklist sau:

- [ ] Phạm vi register và kỳ đánh giá được xác định.
- [ ] Mỗi hồ sơ có Risk ID duy nhất và tiêu đề dễ hiểu.
- [ ] Risk statement nêu nguyên nhân, sự kiện và tác động.
- [ ] Tài sản, dữ liệu, dịch vụ hoặc quy trình liên quan đã được xác định.
- [ ] Nguồn nhận diện và bằng chứng có thể truy vết.
- [ ] Taxonomy được gán nhất quán.
- [ ] Phương pháp và phiên bản thang đo được ghi nhận.
- [ ] Inherent likelihood, impact và rating có căn cứ.
- [ ] Kiểm soát hiện có có owner, phạm vi và bằng chứng.
- [ ] Residual risk phản ánh hiệu lực kiểm soát thực tế.
- [ ] Rủi ro được so sánh với khẩu vị/ngưỡng đã phê duyệt.
- [ ] Risk owner và action owner được phân công rõ.
- [ ] Treatment plan có hành động cụ thể, deadline và tiêu chí xác minh.
- [ ] Quyết định phê duyệt/chấp nhận đúng thẩm quyền và có điều kiện.
- [ ] Có KRI, trigger hoặc ngày rà soát tiếp theo.
- [ ] Lịch sử thay đổi và bằng chứng được lưu phù hợp.
- [ ] Điều kiện đóng/tái mở được xác định.

Checklist này hỗ trợ kiểm tra chất lượng hồ sơ, không thay thế đánh giá chuyên môn hoặc kiểm tra độc lập khi mức rủi ro yêu cầu.

## Ghi nhớ

- Risk register là hồ sơ có cấu trúc để nhận diện, đánh giá, phân công, xử lý và giám sát rủi ro.
- Risk statement nên mô tả nguyên nhân, sự kiện có thể xảy ra và tác động đến mục tiêu.
- Phân biệt rủi ro với sự kiện, sự cố, issue, finding và action; liên kết hồ sơ thay vì gộp mọi thứ vào một bảng.
- Cấu trúc register cần có định danh, mô tả, tài sản, đánh giá, kiểm soát, owner, treatment, approval, evidence và ngày rà soát.
- Inherent risk phản ánh rủi ro trước kiểm soát; residual risk phản ánh phần còn lại sau khi xét kiểm soát thực tế.
- Điểm số cần có phương pháp, căn cứ, giả định và quy tắc ngưỡng; không dùng phép tính máy móc để thay thế nhận định.
- Risk owner chịu trách nhiệm quản lý rủi ro; action owner thực hiện hành động; người phê duyệt quyết định trong thẩm quyền.
- Phương án xử lý gồm tránh, giảm thiểu, chuyển giao/chia sẻ và chấp nhận; mỗi phương án cần có căn cứ và trách nhiệm.
- Rủi ro vượt khẩu vị cần được xử lý hoặc chuyển cấp; chấp nhận phải có thẩm quyền, điều kiện và thời hạn.
- Register phải được cập nhật theo sự kiện, rà soát định kỳ và liên kết với kiểm soát, sự cố, phát hiện, hành động và bằng chứng.

Xây dựng risk register tốt giúp tổ chức biến các phát hiện rời rạc thành bức tranh rủi ro có cấu trúc, có chủ sở hữu và có quyết định. Khi phát biểu rủi ro rõ ràng, đánh giá nhất quán, kiểm soát được xác minh và kế hoạch xử lý có thể kiểm chứng, register trở thành công cụ quản trị liên tục, hỗ trợ ưu tiên nguồn lực và giải trình trước lãnh đạo, kiểm toán và các bên liên quan.
