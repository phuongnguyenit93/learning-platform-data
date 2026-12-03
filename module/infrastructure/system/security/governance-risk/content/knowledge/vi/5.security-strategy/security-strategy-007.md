# Chiến lược công nghệ và dữ liệu

## Mở đầu: lựa chọn công nghệ và cách quản lý dữ liệu định hình rủi ro

Một doanh nghiệp muốn chuyển hệ thống bán hàng lên nền tảng đám mây để mở rộng nhanh, kết nối với đối tác và phân tích dữ liệu khách hàng tốt hơn. Nếu chỉ lựa chọn dịch vụ có chi phí thấp hoặc triển khai nhanh, doanh nghiệp có thể tạo ra nhiều bản sao dữ liệu, quyền truy cập khó kiểm soát, phụ thuộc lớn vào nhà cung cấp và khó khôi phục khi dịch vụ gặp sự cố. Ngược lại, nếu có chiến lược rõ ràng, tổ chức sẽ xác định trước dữ liệu nào được đưa lên đám mây, ai sở hữu dữ liệu, yêu cầu bảo vệ nào phải đáp ứng, kiến trúc nào phù hợp và cách đánh giá nhà cung cấp.

**Chiến lược công nghệ và dữ liệu** là định hướng dài hạn về cách tổ chức lựa chọn, xây dựng, vận hành và thay đổi công nghệ; đồng thời quản lý dữ liệu trong toàn bộ vòng đời để hỗ trợ mục tiêu hoạt động và kiểm soát rủi ro. Trong quản trị an toàn thông tin, chiến lược này giúp chuyển mục tiêu bảo vệ thành các lựa chọn cụ thể về kiến trúc, nền tảng, ứng dụng, hạ tầng, luồng dữ liệu, quyền truy cập, lưu trữ, chia sẻ và hủy dữ liệu.

Trong module **SECURITY_GOVERNANCE_RISK**, chiến lược công nghệ và dữ liệu phải gắn với nhận diện tài sản, khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Các quyết định cần có chủ sở hữu, tiêu chí, lý do và bằng chứng để lãnh đạo giám sát, đơn vị triển khai thực hiện và kiểm toán có thể kiểm chứng.

## 1. Chiến lược công nghệ và dữ liệu là gì?

Chiến lược công nghệ xác định tổ chức sẽ sử dụng những năng lực, nền tảng và kiến trúc công nghệ nào để đạt mục tiêu; chiến lược dữ liệu xác định dữ liệu được quản trị, bảo vệ, khai thác và chia sẻ như thế nào trong suốt vòng đời. Hai chiến lược liên quan chặt chẽ: công nghệ tạo ra và xử lý dữ liệu, còn yêu cầu dữ liệu ảnh hưởng đến lựa chọn công nghệ.

Một chiến lược có chất lượng trả lời được các câu hỏi:

- Những mục tiêu hoạt động nào cần được công nghệ và dữ liệu hỗ trợ?
- Hệ thống, nền tảng và dữ liệu nào là trọng yếu đối với dịch vụ?
- Kiến trúc công nghệ sẽ được tổ chức theo nguyên tắc nào?
- Dữ liệu được phân loại, sở hữu, lưu trữ, truy cập, chia sẻ và hủy ra sao?
- Tổ chức tự xây dựng, mua dịch vụ hay thuê ngoài năng lực nào?
- Các yêu cầu về bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư và tuân thủ được tích hợp ở đâu?
- Rủi ro từ nhà cung cấp, đám mây, hệ thống cũ và công nghệ mới được kiểm soát thế nào?
- Năng lực nào cần đầu tư trước, ai chịu trách nhiệm và hiệu quả được đo bằng gì?

Chiến lược không phải danh sách sản phẩm cần mua hoặc kế hoạch triển khai từng dự án. Nó xác định các lựa chọn và nguyên tắc dài hạn để nhiều dự án có thể đưa ra quyết định nhất quán. Kế hoạch kiến trúc, tiêu chuẩn kỹ thuật, chính sách dữ liệu, lộ trình đầu tư và kế hoạch vận hành sẽ cụ thể hóa chiến lược.

### Phân biệt chiến lược, kiến trúc, chính sách và lộ trình

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Chiến lược | Nêu mục tiêu, lựa chọn ưu tiên và nguyên tắc dài hạn | Dữ liệu khách hàng phải được quản lý tập trung, truy cập theo mục đích và có thể kiểm toán. |
| Kiến trúc | Mô tả cấu trúc hệ thống, thành phần và luồng kết nối | Dịch vụ định danh tập trung, cổng API, kho dữ liệu và vùng mạng tách biệt. |
| Chính sách và tiêu chuẩn | Đặt yêu cầu bắt buộc và giới hạn | Dữ liệu nhạy cảm phải mã hóa khi truyền và khi lưu trữ; quyền truy cập phải có chủ sở hữu phê duyệt. |
| Lộ trình (roadmap) | Xác định các giai đoạn, nguồn lực và mốc triển khai | Kiểm kê dữ liệu, phân loại, triển khai quản lý danh tính, rồi chuyển các hệ thống ưu tiên. |
| Vận hành | Duy trì năng lực và kiểm soát hằng ngày | Giám sát truy cập, vá lỗi, sao lưu, rà soát quyền và xử lý sự cố. |

Các thành phần này cần nhất quán. Nếu chiến lược yêu cầu kiểm soát tập trung nhưng mỗi dự án tự triển khai danh tính riêng, tổ chức sẽ khó đạt mục tiêu. Nếu chính sách yêu cầu phân loại dữ liệu nhưng kiến trúc không có khả năng gắn nhãn và thực thi quyền, chính sách khó đi vào thực tế.

## 2. Bắt đầu từ mục tiêu hoạt động và bối cảnh rủi ro

Chiến lược cần xuất phát từ mục tiêu tổ chức thay vì bắt đầu bằng một công nghệ đang thịnh hành. Tổ chức nên xác định dịch vụ nào cần tăng trưởng, quy trình nào cần duy trì, dữ liệu nào tạo ra giá trị và nghĩa vụ nào phải đáp ứng.

Một quy trình phân tích bối cảnh có thể gồm:

1. Xác định mục tiêu kinh doanh, dịch vụ, khách hàng và kế hoạch thay đổi trong trung hạn.
2. Xác định tài sản công nghệ và dữ liệu hỗ trợ các mục tiêu đó.
3. Xác định yêu cầu về tính bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, lưu giữ và khả năng phục hồi.
4. Nhận diện mối đe dọa, điểm yếu, phụ thuộc và rủi ro từ môi trường bên ngoài.
5. Xác định nghĩa vụ pháp lý, hợp đồng, quy định ngành và cam kết với khách hàng.
6. So sánh rủi ro với khẩu vị rủi ro và năng lực kiểm soát hiện tại.
7. Xác định khoảng cách năng lực, ưu tiên đầu tư và chủ sở hữu quyết định.

Ví dụ, một tổ chức xử lý dữ liệu thanh toán và dữ liệu định danh sẽ có yêu cầu bảo vệ khác với một nhóm phát triển phần mềm thử nghiệm. Hệ thống thanh toán có thể cần kiểm soát truy cập đặc quyền nghiêm ngặt, phân tách môi trường, giám sát giao dịch, khả năng phục hồi cao và quy trình thay đổi được kiểm soát. Môi trường thử nghiệm có thể linh hoạt hơn, nhưng cần dùng dữ liệu giả lập hoặc dữ liệu đã được xử lý phù hợp để tránh lộ dữ liệu thật.

### Khẩu vị rủi ro định hình lựa chọn công nghệ

Khẩu vị rủi ro thể hiện mức và loại rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. Nó ảnh hưởng đến quyết định như:

- Có thể sử dụng dịch vụ đám mây công cộng cho loại dữ liệu nào?
- Hệ thống trọng yếu cần bao nhiêu vùng dự phòng và mức độ độc lập ra sao?
- Có chấp nhận phụ thuộc vào một nhà cung cấp cho năng lực thiết yếu không?
- Những loại dữ liệu nào không được đưa vào môi trường thử nghiệm hoặc công cụ bên ngoài?
- Thời gian khắc phục lỗ hổng nghiêm trọng tối đa là bao lâu?
- Trường hợp ngoại lệ nào cần lãnh đạo phê duyệt?

Khẩu vị rủi ro cần được cụ thể hóa thành tiêu chí và ngưỡng có thể áp dụng. Nếu tổ chức đặt mức chấp nhận rất thấp cho việc mất dữ liệu khách hàng, chiến lược phải tính đến sao lưu độc lập, kiểm soát truy cập, mã hóa, giám sát và kiểm thử khôi phục. Nếu phụ thuộc nhà cung cấp là rủi ro đáng kể, tổ chức cần có kế hoạch thoát, khả năng xuất dữ liệu và phương án thay thế.

## 3. Xây dựng chiến lược công nghệ an toàn

### 3.1. Nguyên tắc kiến trúc

Kiến trúc công nghệ mô tả cách các ứng dụng, dữ liệu, nền tảng, mạng và dịch vụ liên kết để hỗ trợ hoạt động. Các nguyên tắc an toàn nên được đưa vào từ lúc thiết kế:

- **An toàn theo thiết kế (security by design):** yêu cầu bảo mật được xem xét ngay khi xác định mục tiêu và kiến trúc, thay vì chỉ bổ sung trước khi đưa hệ thống vào vận hành.
- **Phòng thủ nhiều lớp:** kết hợp kiểm soát danh tính, thiết bị, mạng, ứng dụng, dữ liệu, giám sát và phục hồi để giảm phụ thuộc vào một lớp duy nhất.
- **Quyền tối thiểu cần thiết:** người dùng, dịch vụ và ứng dụng chỉ có quyền cần cho nhiệm vụ, trong phạm vi và thời gian phù hợp.
- **Phân tách môi trường và trách nhiệm:** môi trường phát triển, kiểm thử và sản xuất có ranh giới và quyền truy cập phù hợp; hoạt động phát triển và phê duyệt thay đổi được kiểm soát.
- **Chuẩn hóa và tự động hóa:** cấu hình chuẩn, hạ tầng dưới dạng mã và kiểm tra tự động giúp giảm sai lệch cấu hình và tăng khả năng lặp lại.
- **Khả năng quan sát:** nhật ký, chỉ số và cảnh báo được thiết kế để hỗ trợ phát hiện, điều tra và giải trình.
- **Khả năng phục hồi:** hệ thống được thiết kế để duy trì hoặc khôi phục dịch vụ khi thành phần gặp lỗi, bị tấn công hoặc mất kết nối.
- **Tương thích và khả năng thoát:** dữ liệu, giao diện và cấu hình cần có phương án chuyển đổi để giảm khóa chặt vào một nền tảng hoặc nhà cung cấp.

Các nguyên tắc cần được chuyển thành tiêu chuẩn kiến trúc và tiêu chí phê duyệt dự án. Nếu không có cơ chế đánh giá ngoại lệ, từng dự án có thể diễn giải nguyên tắc theo cách khác nhau.

### 3.2. Lựa chọn nền tảng và mô hình cung cấp

Tổ chức có thể tự vận hành hạ tầng, sử dụng dịch vụ đám mây, thuê dịch vụ quản lý hoặc kết hợp nhiều mô hình. Không có mô hình nào an toàn trong mọi trường hợp. Lựa chọn cần dựa trên yêu cầu dữ liệu, năng lực nội bộ, nghĩa vụ, khả năng giám sát và mức phụ thuộc.

| Mô hình | Lợi ích có thể có | Rủi ro và câu hỏi cần đánh giá |
| --- | --- | --- |
| Tự vận hành (on-premises) | Kiểm soát trực tiếp hạ tầng và một số yêu cầu vị trí dữ liệu | Cần đủ nhân lực, ngân sách, năng lực vá lỗi, dự phòng và giám sát; không tự động an toàn hơn đám mây. |
| Đám mây công cộng | Mở rộng linh hoạt, sử dụng dịch vụ quản lý và triển khai nhanh | Cần hiểu mô hình trách nhiệm chia sẻ, cấu hình, vị trí dữ liệu, quyền quản trị, nhật ký, chi phí và khả năng thoát. |
| Đám mây riêng hoặc môi trường chuyên biệt | Có thể đáp ứng yêu cầu kiểm soát hoặc cô lập cụ thể | Chi phí và độ phức tạp vận hành có thể cao; cần xác định rõ ai chịu trách nhiệm từng lớp. |
| Mô hình lai (hybrid) | Giữ một số hệ thống tại chỗ và dùng dịch vụ đám mây cho phần phù hợp | Tăng độ phức tạp kết nối, đồng bộ danh tính, giám sát, phân loại dữ liệu và khôi phục xuyên môi trường. |
| Thuê ngoài dịch vụ quản lý | Tiếp cận năng lực chuyên môn và hỗ trợ liên tục | Phụ thuộc nhà cung cấp, quyền truy cập của nhân viên bên thứ ba, chất lượng dịch vụ, thông báo sự cố và quyền kiểm toán. |

Khi sử dụng đám mây, trách nhiệm bảo vệ thường được chia sẻ giữa nhà cung cấp và khách hàng. Nhà cung cấp có thể chịu trách nhiệm cho một số lớp hạ tầng, còn khách hàng vẫn phải quản lý dữ liệu, danh tính, quyền truy cập, cấu hình dịch vụ và cách sử dụng. Phạm vi chính xác phụ thuộc mô hình dịch vụ và hợp đồng; tổ chức cần lập ma trận trách nhiệm thay vì giả định nhà cung cấp chịu mọi rủi ro.

### 3.3. Quản lý vòng đời công nghệ

Chiến lược cần xem xét công nghệ từ lúc lựa chọn đến khi ngừng sử dụng:

1. **Đề xuất nhu cầu:** mô tả vấn đề hoạt động, yêu cầu bảo mật, dữ liệu xử lý và chủ sở hữu.
2. **Đánh giá và lựa chọn:** so sánh kiến trúc, khả năng bảo vệ, năng lực nhà cung cấp, tổng chi phí, rủi ro và phương án thay thế.
3. **Thiết kế và phát triển:** tích hợp yêu cầu bảo mật, mô hình hóa mối đe dọa, phân tách môi trường và kiểm soát mã nguồn.
4. **Kiểm thử và phê duyệt:** xác minh cấu hình, quyền truy cập, xử lý lỗi, khả năng phục hồi và tiêu chí nghiệm thu.
5. **Triển khai và vận hành:** quản lý cấu hình, vá lỗi, nhật ký, giám sát, sao lưu và thay đổi.
6. **Đánh giá định kỳ:** xem xét mức độ phù hợp, lỗ hổng, phụ thuộc, hiệu suất và rủi ro còn lại.
7. **Ngừng sử dụng:** thu hồi quyền, xử lý dữ liệu, hủy khóa, xóa bản sao và lưu bằng chứng theo chính sách.

Hệ thống hết hỗ trợ hoặc không còn được vá lỗi tạo ra rủi ro tích lũy. Tổ chức cần duy trì danh mục công nghệ, ngày kết thúc hỗ trợ, chủ sở hữu và kế hoạch nâng cấp hoặc thay thế. Nếu chưa thể thay thế ngay, cần đánh giá rủi ro, biện pháp bù đắp, thời hạn và cấp phê duyệt ngoại lệ.

### 3.4. Phát triển và thay đổi phần mềm an toàn

Đối với tổ chức tự phát triển phần mềm, chiến lược cần xác định cách tích hợp an toàn vào vòng đời phát triển:

- Yêu cầu bảo mật và quyền riêng tư được đưa vào tiêu chí sản phẩm.
- Mã nguồn được quản lý phiên bản và giới hạn quyền truy cập.
- Thành phần mã nguồn mở và thư viện bên thứ ba được kiểm kê, theo dõi phiên bản và lỗ hổng.
- Kiểm tra mã, thành phần, cấu hình và ứng dụng được thực hiện phù hợp với rủi ro.
- Bí mật như khóa API và thông tin xác thực được quản lý bằng cơ chế chuyên dụng, tránh lưu trực tiếp trong mã nguồn.
- Thay đổi quan trọng cần được xem xét, kiểm thử, phê duyệt và có phương án quay lui.
- Môi trường sản xuất được bảo vệ khỏi truy cập và thay đổi trái phép.

DevSecOps là cách tích hợp thực hành an toàn vào quy trình phát triển và vận hành, có thể dùng tự động hóa để kiểm tra mã, thư viện, cấu hình và triển khai. Công cụ tự động hỗ trợ phát hiện vấn đề nhưng không thay thế việc đánh giá thiết kế, kiểm tra logic nghiệp vụ hoặc trách nhiệm phê duyệt.

### 3.5. Danh tính, thiết bị, mạng và giám sát

Chiến lược công nghệ nên xác định năng lực nền tảng dùng chung:

- Quản lý danh tính và quyền truy cập tập trung, xác thực mạnh, rà soát quyền và quản lý tài khoản đặc quyền.
- Quản lý thiết bị đầu cuối, cấu hình chuẩn, mã hóa thiết bị, cập nhật và kiểm soát thiết bị không tuân thủ.
- Phân đoạn mạng và kiểm soát luồng kết nối theo nhu cầu, giảm quyền truy cập mặc định.
- Quản lý cấu hình và lỗ hổng theo mức độ nghiêm trọng, khả năng khai thác và mức quan trọng của tài sản.
- Thu thập, bảo vệ và phân tích nhật ký để phát hiện, điều tra và lưu bằng chứng.
- Sao lưu, khôi phục và diễn tập để xác minh khả năng phục hồi.

Các năng lực cần được ưu tiên theo rủi ro và mức độ phụ thuộc. Ví dụ, triển khai nền tảng giám sát tập trung sẽ không đạt mục tiêu nếu hệ thống trọng yếu không gửi nhật ký hoặc đồng hồ thời gian không đồng bộ.

## 4. Xây dựng chiến lược dữ liệu an toàn

### 4.1. Xem dữ liệu là tài sản cần được quản trị

Dữ liệu có thể là hồ sơ khách hàng, thông tin nhân viên, giao dịch, dữ liệu vận hành, mã nguồn, tài liệu nội bộ hoặc dữ liệu do đối tác cung cấp. Mỗi loại có giá trị, mức nhạy cảm, yêu cầu sử dụng và hậu quả khi bị lộ, sửa đổi hoặc mất khác nhau.

Một chiến lược dữ liệu cần xác định:

- Dữ liệu nào được tạo, thu thập, nhận từ bên thứ ba hoặc suy ra từ hoạt động?
- Dữ liệu phục vụ mục đích và quy trình nào?
- Ai là chủ sở hữu dữ liệu và ai quản lý chất lượng?
- Dữ liệu được phân loại theo mức nhạy cảm nào?
- Ai có quyền truy cập, sử dụng, chia sẻ hoặc thay đổi dữ liệu?
- Dữ liệu được lưu ở đâu, trong bao lâu và có bản sao nào?
- Khi dữ liệu không còn cần thiết, tổ chức xử lý hoặc hủy như thế nào?
- Làm sao chứng minh dữ liệu được bảo vệ và sử dụng đúng mục đích?

Danh mục dữ liệu cần kết nối với danh mục tài sản công nghệ. Một tập dữ liệu có thể được sao chép qua ứng dụng, kho dữ liệu, bản sao lưu, máy tính cá nhân, môi trường thử nghiệm và dịch vụ của nhà cung cấp. Nếu chỉ kiểm kê cơ sở dữ liệu chính, tổ chức có thể bỏ sót nơi dữ liệu đang được sử dụng.

### 4.2. Phân loại và gắn nhãn dữ liệu

Phân loại dữ liệu giúp xác định yêu cầu bảo vệ tương ứng. Mô hình dưới đây chỉ là ví dụ; tổ chức cần dùng hệ thống phân loại đã được phê duyệt:

| Mức phân loại | Ví dụ | Yêu cầu bảo vệ có thể áp dụng |
| --- | --- | --- |
| Công khai | Thông tin sản phẩm đã công bố, nội dung website | Kiểm soát tính toàn vẹn, phê duyệt trước khi công bố. |
| Nội bộ | Quy trình nội bộ, tài liệu vận hành thông thường | Truy cập dành cho người có nhu cầu công việc, hạn chế chia sẻ ra ngoài. |
| Mật | Dữ liệu khách hàng, hồ sơ nhân sự, hợp đồng, báo cáo tài chính chưa công bố | Mã hóa, kiểm soát truy cập theo vai trò và mục đích, ghi nhật ký và quản lý chia sẻ. |
| Rất nhạy cảm | Thông tin xác thực, khóa mã hóa, dữ liệu đặc biệt nhạy cảm, bí mật kinh doanh cốt lõi | Phân quyền rất hạn chế, quản lý khóa chuyên biệt, giám sát tăng cường và kiểm soát sao chép. |

Phân loại phải có tiêu chí rõ để người tạo và người sử dụng áp dụng nhất quán. Nhãn dữ liệu cần được duy trì khi dữ liệu được sao chép, xuất, chuyển đổi hoặc đưa vào hệ thống khác. Nếu công cụ không hỗ trợ nhãn tự động, tổ chức cần quy định cách xử lý và kiểm tra phù hợp.

### 4.3. Quản lý vòng đời dữ liệu

Dữ liệu cần được bảo vệ xuyên suốt vòng đời:

| Giai đoạn | Câu hỏi quản trị | Biện pháp thường gặp |
| --- | --- | --- |
| Tạo hoặc thu thập | Có mục đích hợp lệ và phạm vi cần thiết không? | Xác định mục đích, tối thiểu hóa dữ liệu, thông báo và phê duyệt phù hợp. |
| Tiếp nhận | Nguồn dữ liệu có đáng tin cậy và được phép sử dụng không? | Xác minh nguồn, hợp đồng, định dạng, tính toàn vẹn và quyền sử dụng. |
| Lưu trữ | Dữ liệu được lưu ở đâu, ai có thể truy cập? | Phân loại, mã hóa, kiểm soát quyền, sao lưu và giám sát. |
| Sử dụng và xử lý | Dữ liệu có được dùng đúng mục đích và trong phạm vi quyền không? | Quyền tối thiểu, ghi nhật ký, kiểm tra truy vấn và xử lý dữ liệu an toàn. |
| Chia sẻ hoặc chuyển giao | Bên nhận có thẩm quyền và biện pháp bảo vệ phù hợp không? | Thỏa thuận, mã hóa truyền tải, giới hạn trường dữ liệu và giám sát truy cập. |
| Lưu giữ | Cần giữ dữ liệu trong bao lâu và vì lý do gì? | Lịch lưu giữ, khóa lưu trữ và rà soát nhu cầu tiếp tục lưu. |
| Hủy hoặc ẩn danh | Làm sao xử lý dữ liệu khi hết mục đích? | Xóa an toàn, hủy khóa, xử lý bản sao và lưu bằng chứng phù hợp. |

Tổ chức cần chú ý các bản sao và dữ liệu dẫn xuất. Xóa một bản ghi trong ứng dụng có thể chưa xóa dữ liệu trong kho phân tích, bản sao lưu, tệp xuất hoặc hệ thống của nhà cung cấp. Chính sách cần nêu rõ phạm vi xóa, thời hạn áp dụng cho bản sao lưu và cách xử lý khi có yêu cầu bảo toàn hồ sơ theo nghĩa vụ pháp lý.

### 4.4. Quyền truy cập và sử dụng dữ liệu

Quyền truy cập cần dựa trên vai trò, mục đích công việc, mức nhạy cảm và thời hạn. Tổ chức có thể kết hợp:

- RBAC (Role-Based Access Control): cấp quyền theo vai trò công việc đã xác định.
- ABAC (Attribute-Based Access Control): quyết định quyền dựa trên thuộc tính như đơn vị, loại dữ liệu, thiết bị, vị trí hoặc ngữ cảnh.
- Quyền tối thiểu và phân tách nhiệm vụ: tránh một người vừa tạo, phê duyệt và tự xác nhận giao dịch nhạy cảm.
- Quyền tạm thời: giới hạn thời gian cho truy cập đặc biệt và thu hồi khi hết nhu cầu.
- Rà soát định kỳ: chủ sở hữu dữ liệu xác nhận quyền còn phù hợp.
- Ghi nhật ký: lưu hoạt động truy cập quan trọng để điều tra và kiểm toán.

Quyền truy cập cần áp dụng cho cả người dùng, tài khoản dịch vụ, ứng dụng và nhà cung cấp. Tài khoản không còn sử dụng, tài khoản dùng chung hoặc quyền đặc quyền không được rà soát có thể tạo ra điểm yếu lớn.

### 4.5. Mã hóa, bảo vệ và quản lý khóa

Mã hóa giúp giảm nguy cơ dữ liệu bị đọc khi bị truy cập trái phép hoặc thất lạc, nhưng hiệu quả phụ thuộc vào quản lý khóa và cách ứng dụng sử dụng dữ liệu.

Chiến lược cần xác định:

- Khi nào dữ liệu phải mã hóa khi truyền và khi lưu trữ?
- Thuật toán và giao thức nào được phép sử dụng theo tiêu chuẩn nội bộ?
- Ai có quyền tạo, sử dụng, luân chuyển, sao lưu và thu hồi khóa?
- Khóa được lưu trữ và bảo vệ ở đâu?
- Làm sao xử lý khi khóa bị lộ hoặc không còn an toàn?
- Dữ liệu có cần mã hóa hoặc che giấu khi sử dụng trong môi trường phân tích, kiểm thử không?

Mã hóa không thay thế phân quyền. Người có quyền hợp lệ vẫn có thể xuất hoặc lạm dụng dữ liệu. Vì vậy, cần kết hợp quản lý danh tính, giám sát, giới hạn mục đích và kiểm soát sao chép.

### 4.6. Chất lượng, toàn vẹn và nguồn gốc dữ liệu

Dữ liệu sai hoặc bị thay đổi trái phép có thể dẫn đến quyết định kinh doanh và đánh giá rủi ro sai. Chiến lược cần quy định ai chịu trách nhiệm về độ chính xác, tính đầy đủ, tính nhất quán và cập nhật của dữ liệu.

Đối với dữ liệu quan trọng, tổ chức nên lưu nguồn gốc (lineage): dữ liệu đến từ đâu, được biến đổi qua bước nào, ai hoặc hệ thống nào thực hiện và được sử dụng ở đâu. Nhật ký thay đổi, kiểm tra đối chiếu, chữ ký số hoặc cơ chế xác thực tính toàn vẹn có thể được dùng tùy mức độ quan trọng.

### 4.7. Quyền riêng tư và sử dụng dữ liệu có trách nhiệm

Khi dữ liệu liên quan đến cá nhân, tổ chức cần xem xét mục đích xử lý, tính cần thiết, phạm vi thu thập, quyền của chủ thể dữ liệu, thời hạn lưu giữ, bên nhận và nghĩa vụ áp dụng. Dữ liệu chỉ nên được thu thập và sử dụng trong phạm vi cần thiết cho mục đích hợp lệ.

Các biện pháp như giả danh hóa (pseudonymization), ẩn danh hóa (anonymization), che dữ liệu (masking) hoặc tổng hợp có thể giảm mức độ phơi lộ trong phân tích và thử nghiệm. Những biện pháp này có đặc tính và giới hạn khác nhau; dữ liệu giả danh hóa vẫn có thể được liên kết lại với cá nhân nếu còn thông tin bổ sung.

Khi dùng dữ liệu cho phân tích nâng cao hoặc hệ thống AI, tổ chức cần đánh giá nguồn gốc, quyền sử dụng, dữ liệu nhạy cảm, khả năng suy luận thông tin cá nhân, lưu giữ đầu vào/đầu ra, quyền truy cập và cách xử lý dữ liệu được gửi đến nhà cung cấp. Không đưa dữ liệu mật hoặc dữ liệu cá nhân vào công cụ bên ngoài khi chưa được cho phép và chưa có biện pháp bảo vệ phù hợp.

## 5. Quản trị dữ liệu và phân định vai trò

Một mô hình quản trị dữ liệu cần làm rõ ai quyết định, ai quản lý và ai vận hành:

| Vai trò | Trách nhiệm thường gặp |
| --- | --- |
| Chủ sở hữu dữ liệu (data owner) | Quyết định mục đích sử dụng, phân loại, quyền truy cập và yêu cầu bảo vệ của tập dữ liệu. |
| Người quản lý dữ liệu (data steward) | Duy trì định nghĩa, chất lượng, metadata, quy tắc và phối hợp xử lý vấn đề dữ liệu. |
| Người quản trị nền tảng (platform administrator) | Vận hành hạ tầng, cấu hình kỹ thuật, sao lưu và kiểm soát nền tảng theo phân quyền. |
| Chủ sở hữu hệ thống | Chịu trách nhiệm về hệ thống, phụ thuộc, thay đổi và kiểm soát trong phạm vi hệ thống. |
| CISO hoặc chức năng an toàn thông tin | Đề xuất tiêu chuẩn, tư vấn rủi ro, giám sát chương trình và báo cáo vấn đề trọng yếu. |
| Pháp chế, quyền riêng tư và tuân thủ | Tư vấn nghĩa vụ, giới hạn xử lý, chia sẻ, lưu giữ và thông báo. |
| Chủ sở hữu rủi ro | Theo dõi tình huống rủi ro, phương án ứng phó và rủi ro còn lại. |
| Kiểm toán hoặc chức năng bảo đảm độc lập | Đánh giá độc lập việc thiết kế và vận hành cơ chế quản trị. |

Chủ sở hữu dữ liệu và người quản trị nền tảng là hai vai trò khác nhau. Nhóm hạ tầng có thể quản lý cơ sở dữ liệu về mặt kỹ thuật nhưng không tự quyết định mục đích kinh doanh hoặc ai được phép sử dụng dữ liệu khách hàng. Quyền quyết định cần thuộc về vai trò được giao và có thẩm quyền.

Đối với các quyết định liên phòng ban, ma trận RACI có thể làm rõ người thực hiện (R), người chịu trách nhiệm cuối cùng (A), người được tham vấn (C) và người được thông báo (I). Mỗi công việc nên có một đầu mối chịu trách nhiệm cuối cùng rõ ràng; ma trận cần phù hợp với cơ cấu và không thay thế quy định phân quyền chính thức.

## 6. Đánh giá nhà cung cấp và phụ thuộc công nghệ

Chiến lược công nghệ thường bao gồm dịch vụ thuê ngoài, nền tảng đám mây, thư viện phần mềm và đối tác xử lý dữ liệu. Rủi ro từ bên thứ ba có thể ảnh hưởng trực tiếp đến tính bảo mật, toàn vẹn, sẵn sàng và khả năng phục hồi của tổ chức.

Trước khi lựa chọn hoặc gia hạn nhà cung cấp, cần đánh giá:

- Dịch vụ hỗ trợ mục tiêu và xử lý loại dữ liệu nào?
- Nhà cung cấp có năng lực bảo mật, quản lý nhân sự, ứng phó sự cố và duy trì dịch vụ ra sao?
- Dữ liệu được lưu trữ, xử lý, sao lưu và chuyển đến đâu?
- Ai có quyền truy cập dữ liệu và quyền quản trị?
- Nhật ký, bằng chứng kiểm soát và kết quả đánh giá có được cung cấp không?
- Thời gian thông báo sự cố, hỗ trợ điều tra và trách nhiệm khắc phục được quy định thế nào?
- Có quyền kiểm toán hoặc cơ chế bảo đảm độc lập phù hợp không?
- Khi chấm dứt hợp đồng, dữ liệu được xuất, hoàn trả và xóa ra sao?
- Tổ chức có thể chuyển sang nhà cung cấp khác nếu dịch vụ ngừng hoặc điều kiện thay đổi không?

Hợp đồng và thỏa thuận dịch vụ cần phản ánh yêu cầu an toàn, quyền riêng tư, thời hạn thông báo, quyền kiểm tra, vị trí dữ liệu, xử lý sự cố, lưu giữ và xóa dữ liệu. Chứng chỉ hoặc báo cáo bảo đảm của nhà cung cấp là một nguồn thông tin; tổ chức vẫn cần đánh giá phạm vi, thời hạn, ngoại lệ và mức phù hợp với dịch vụ mình sử dụng.

### Giảm rủi ro phụ thuộc và khóa chặt nhà cung cấp

Phụ thuộc công nghệ có thể xuất hiện khi dữ liệu dùng định dạng độc quyền, ứng dụng gắn chặt với một nền tảng, nhân sự không có kỹ năng chuyển đổi hoặc hợp đồng khó chấm dứt. Để giảm rủi ro, chiến lược có thể yêu cầu:

- Chuẩn hóa giao diện và định dạng dữ liệu khi phù hợp.
- Duy trì bản sao dữ liệu có thể xuất và kiểm tra khả năng đọc.
- Tài liệu hóa kiến trúc, cấu hình và quy trình vận hành.
- Xác định chi phí, thời gian và điều kiện chuyển đổi.
- Đánh giá khả năng thay thế dịch vụ trọng yếu và kế hoạch thoát.
- Kiểm tra định kỳ khả năng khôi phục độc lập với nhà cung cấp chính.

Không nhất thiết phải sử dụng nhiều nhà cung cấp cho mọi dịch vụ. Đa dạng hóa có thể giảm một số phụ thuộc nhưng cũng làm tăng độ phức tạp và bề mặt tấn công. Quyết định cần dựa trên tác động, chi phí, năng lực vận hành và mức rủi ro còn lại.

## 7. Tích hợp khả năng phục hồi vào chiến lược

Chiến lược công nghệ và dữ liệu cần xác định cách duy trì dịch vụ và bảo vệ dữ liệu khi có sự cố, lỗi, tấn công hoặc gián đoạn nhà cung cấp.

Các quyết định thường bao gồm:

- Phân loại dịch vụ theo mức độ quan trọng và mức gián đoạn chấp nhận được.
- Xác định RTO (Recovery Time Objective) và RPO (Recovery Point Objective) cho từng dịch vụ hoặc tập dữ liệu.
- Thiết kế sao lưu, bản sao độc lập, phân tách quyền và bảo vệ bản sao khỏi bị mã hóa hoặc xóa trái phép.
- Xác định phụ thuộc giữa ứng dụng, danh tính, mạng, DNS, nền tảng dữ liệu và nhà cung cấp.
- Thiết lập quy trình khôi phục, thứ tự ưu tiên và người có thẩm quyền kích hoạt.
- Kiểm thử khôi phục và diễn tập tình huống theo chu kỳ.
- Đánh giá kết quả thực tế, cập nhật kế hoạch và theo dõi rủi ro còn lại.

Sao lưu thành công không đồng nghĩa khôi phục thành công. Tổ chức cần kiểm tra khả năng đọc dữ liệu, tính toàn vẹn, quyền truy cập, thời gian phục hồi và sự sẵn sàng của các thành phần phụ thuộc. Kết quả diễn tập cần lưu lại để lãnh đạo biết năng lực hiện tại có đáp ứng mục tiêu đã phê duyệt hay không.

## 8. Xây dựng lộ trình chiến lược

Sau khi xác định mục tiêu và khoảng cách năng lực, tổ chức cần chuyển chiến lược thành lộ trình có ưu tiên. Một lộ trình tham khảo có thể gồm bốn giai đoạn:

| Giai đoạn | Trọng tâm | Kết quả cần có |
| --- | --- | --- |
| 1. Hiểu và kiểm kê | Kiểm kê hệ thống, dữ liệu, phụ thuộc, nhà cung cấp và rủi ro hiện hữu | Danh mục tài sản, sơ đồ luồng dữ liệu, chủ sở hữu và đánh giá khoảng cách. |
| 2. Thiết lập nền tảng | Phê duyệt nguyên tắc kiến trúc, phân loại dữ liệu, danh tính, cấu hình chuẩn và yêu cầu nhà cung cấp | Chính sách, tiêu chuẩn, mô hình trách nhiệm và năng lực kiểm soát nền tảng. |
| 3. Ưu tiên triển khai | Xử lý hệ thống trọng yếu, cải thiện quản lý truy cập, giám sát, bảo vệ dữ liệu và phục hồi | Các kiểm soát ưu tiên được triển khai, có chỉ số và bằng chứng. |
| 4. Tối ưu và cải tiến | Tự động hóa, giảm công nghệ cũ, kiểm tra độc lập và cập nhật theo rủi ro | Lộ trình được điều chỉnh, ngoại lệ được xử lý và hiệu lực được đo lường. |

Không nên xem đây là lịch trình bắt buộc giống nhau cho mọi tổ chức. Một sự cố nghiêm trọng hoặc yêu cầu pháp lý mới có thể làm thay đổi thứ tự ưu tiên. Lộ trình cần có tiêu chí chuyển giai đoạn, nguồn lực, người chịu trách nhiệm, phụ thuộc và cách đo kết quả.

### Ưu tiên theo rủi ro và giá trị

Khi nhiều sáng kiến cạnh tranh ngân sách, có thể đánh giá theo các tiêu chí:

- Mức độ quan trọng của tài sản và dịch vụ được bảo vệ.
- Mức rủi ro hiện tại so với khẩu vị rủi ro.
- Tác động nếu không thực hiện hoặc trì hoãn.
- Nghĩa vụ pháp lý, hợp đồng và thời hạn bắt buộc.
- Hiệu quả giảm rủi ro dự kiến và khả năng đo lường.
- Chi phí vòng đời, năng lực vận hành và mức độ phức tạp.
- Phụ thuộc kỹ thuật, nhà cung cấp và rủi ro khi chuyển đổi.
- Khả năng tái sử dụng năng lực cho nhiều hệ thống.

Một sáng kiến có thể có lợi ích công nghệ lớn nhưng không nên được ưu tiên chỉ vì mới hoặc phổ biến. Quyết định cần giải thích giá trị, rủi ro được giảm, chi phí và phần rủi ro còn lại.

## 9. Đo lường hiệu quả chiến lược công nghệ và dữ liệu

Chỉ số cần liên kết với mục tiêu, tài sản, rủi ro và kết quả mong đợi. Một số chỉ số tham khảo:

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
| --- | --- | --- |
| Nắm được phạm vi công nghệ | Tỷ lệ hệ thống trọng yếu có chủ sở hữu, phân loại và phụ thuộc được cập nhật | Cho biết mức độ đầy đủ của danh mục tài sản. |
| Quản lý công nghệ cũ | Số hệ thống hết hỗ trợ chưa có kế hoạch thay thế hoặc biện pháp bù đắp được phê duyệt | Phản ánh rủi ro từ công nghệ không còn được hỗ trợ. |
| Bảo vệ danh tính | Tỷ lệ tài khoản đặc quyền được rà soát đúng kỳ và dùng xác thực mạnh | Theo dõi một phần hiệu lực kiểm soát truy cập. |
| Kiểm soát thay đổi | Tỷ lệ thay đổi trọng yếu có đánh giá, phê duyệt, kiểm thử và phương án quay lui | Cho biết quy trình thay đổi có được thực hiện đầy đủ không. |
| Bảo vệ dữ liệu | Tỷ lệ tập dữ liệu nhạy cảm có chủ sở hữu, phân loại và kiểm soát truy cập | Theo dõi phạm vi quản trị dữ liệu. |
| Quản lý vòng đời | Số tập dữ liệu hết thời hạn lưu giữ chưa được rà soát hoặc xử lý | Nhận diện nguy cơ lưu giữ vượt nhu cầu. |
| Quản lý nhà cung cấp | Tỷ lệ nhà cung cấp trọng yếu được đánh giá và có kế hoạch xử lý phát hiện | Theo dõi rủi ro bên thứ ba. |
| Khả năng phục hồi | Tỷ lệ kiểm thử khôi phục đạt RTO, RPO và tiêu chí toàn vẹn dữ liệu | Đánh giá năng lực khôi phục thực tế. |
| Khắc phục điểm yếu | Tỷ lệ lỗ hổng nghiêm trọng trên tài sản trọng yếu được xử lý đúng hạn | Theo dõi mức phơi nhiễm và hiệu quả khắc phục. |
| Cải tiến chiến lược | Tỷ lệ sáng kiến ưu tiên đạt mốc và kết quả giảm rủi ro được xác nhận | Kết nối tiến độ đầu tư với kết quả. |

Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, chủ sở hữu, tần suất, mục tiêu và ngưỡng hành động. Nên kết hợp chỉ số triển khai với chỉ số kết quả. Ví dụ, tỷ lệ dữ liệu đã gắn nhãn cho biết mức độ triển khai phân loại; số sự cố chia sẻ sai dữ liệu và kết quả kiểm tra quyền truy cập giúp đánh giá hiệu lực thực tế.

Tỷ lệ cao có thể che giấu một ngoại lệ rất nghiêm trọng. Vì vậy, báo cáo cần nêu cả số lượng tuyệt đối, nhóm tài sản trọng yếu, xu hướng và trường hợp vượt ngưỡng. Không nên dùng điểm trung bình để che khuất một rủi ro có tác động lớn.

## 10. Tình huống thực tế: xây chiến lược chuyển dữ liệu khách hàng lên đám mây

Một doanh nghiệp bán lẻ muốn chuyển ứng dụng và kho dữ liệu khách hàng lên nền tảng đám mây để mở rộng dịch vụ và phân tích nhu cầu. Dữ liệu bao gồm thông tin liên hệ, lịch sử đơn hàng và thông tin hỗ trợ khách hàng. Doanh nghiệp hiện có nhiều bản sao dữ liệu ở các hệ thống khác nhau.

**Bước 1 — Xác định mục tiêu và phạm vi.** Ban điều hành xác định mục tiêu cải thiện khả năng mở rộng, giảm thời gian triển khai và nâng chất lượng phân tích. Chủ sở hữu dữ liệu liệt kê tập dữ liệu, mục đích sử dụng, hệ thống nguồn và các bên nhận dữ liệu.

**Bước 2 — Lập sơ đồ luồng dữ liệu.** Nhóm kiến trúc mô tả dữ liệu đi từ ứng dụng bán hàng đến kho dữ liệu, công cụ phân tích, dịch vụ hỗ trợ và nhà cung cấp. Các bản sao, giao diện và tài khoản dịch vụ được ghi nhận.

**Bước 3 — Phân loại và xác định yêu cầu.** Dữ liệu được phân loại theo chính sách. Nhóm pháp chế và quyền riêng tư xác định nghĩa vụ, mục đích xử lý, thời hạn lưu giữ, vị trí xử lý và điều kiện chia sẻ. Dữ liệu thử nghiệm được thay bằng dữ liệu giả lập hoặc được xử lý phù hợp.

**Bước 4 — Đánh giá lựa chọn kiến trúc và nhà cung cấp.** Doanh nghiệp so sánh mô hình dịch vụ, khu vực lưu trữ, cơ chế mã hóa, quản lý khóa, danh tính, nhật ký, sao lưu, khả năng xuất dữ liệu, điều khoản sự cố và quyền kiểm tra. Ma trận trách nhiệm chia rõ việc nhà cung cấp thực hiện và việc doanh nghiệp phải cấu hình.

**Bước 5 — Thiết kế kiểm soát.** Kiến trúc dùng danh tính tập trung, quyền tối thiểu, phân đoạn môi trường, mã hóa, quản lý bí mật, ghi nhật ký và cảnh báo. Dữ liệu nhạy cảm được giới hạn trường, mã hóa và chỉ chia sẻ với dịch vụ có nhu cầu hợp lệ.

**Bước 6 — Triển khai theo giai đoạn.** Doanh nghiệp thử nghiệm với tập dữ liệu có phạm vi nhỏ, kiểm tra quyền, tính toàn vẹn, hiệu năng, khả năng khôi phục và quy trình xử lý sự cố. Chỉ mở rộng khi các tiêu chí nghiệm thu được đáp ứng.

**Bước 7 — Theo dõi và xem xét rủi ro còn lại.** Chủ sở hữu rủi ro theo dõi cấu hình, truy cập, nhà cung cấp, chi phí, sự cố và kết quả kiểm thử. Những rủi ro vượt khẩu vị được trình cấp có thẩm quyền quyết định. Kế hoạch thoát nhà cung cấp và khả năng xuất dữ liệu được kiểm tra định kỳ.

Tình huống cho thấy chiến lược công nghệ và dữ liệu là một tập hợp quyết định liên kết với nhau. Lựa chọn nền tảng phải dựa trên mục tiêu, loại dữ liệu, năng lực kiểm soát, trách nhiệm và khả năng thay đổi trong tương lai.

## 11. Bằng chứng phục vụ quản trị và kiểm toán

Tổ chức cần lưu bằng chứng để chứng minh chiến lược được xây dựng, phê duyệt, triển khai và giám sát có kiểm soát. Các hồ sơ có thể gồm:

- Tài liệu chiến lược, mục tiêu, nguyên tắc kiến trúc và lịch sử phê duyệt.
- Danh mục hệ thống, nền tảng, dữ liệu, chủ sở hữu và phụ thuộc.
- Sơ đồ kiến trúc và luồng dữ liệu, có phiên bản và người xác nhận.
- Hồ sơ phân loại dữ liệu, mục đích sử dụng, thời hạn lưu giữ và quyền truy cập.
- Đánh giá rủi ro, phân tích phương án công nghệ và quyết định ngoại lệ.
- Hồ sơ đánh giá nhà cung cấp, hợp đồng, ma trận trách nhiệm và kế hoạch thoát.
- Tiêu chuẩn cấu hình, kết quả kiểm thử, rà soát quyền và nhật ký thay đổi.
- Kết quả sao lưu, khôi phục, diễn tập và xử lý phát hiện.
- Chỉ số hiệu quả, báo cáo quản trị, kế hoạch hành động và xác nhận khắc phục.
- Hồ sơ ngừng sử dụng hệ thống, thu hồi quyền và xử lý dữ liệu.

Bằng chứng cần có nguồn gốc, thời điểm, chủ sở hữu, phiên bản và quyền truy cập phù hợp. Một sơ đồ kiến trúc cũ không phản ánh hệ thống hiện tại có thể gây hiểu nhầm; vì vậy cần có quy trình cập nhật khi thay đổi được phê duyệt.

## 12. Những sai lầm thường gặp

- **Bắt đầu bằng công nghệ thay vì mục tiêu.** Mua nền tảng mới mà chưa xác định vấn đề cần giải quyết có thể tạo thêm chi phí và rủi ro.
- **Xem dữ liệu chỉ là tài sản của bộ phận IT.** Chủ sở hữu nghiệp vụ cần chịu trách nhiệm về mục đích, chất lượng và quyền sử dụng dữ liệu.
- **Chỉ kiểm kê hệ thống chính.** Bản sao, tệp xuất, môi trường thử nghiệm, thiết bị đầu cuối và nhà cung cấp có thể chứa dữ liệu nhạy cảm.
- **Cho rằng dùng đám mây đồng nghĩa nhà cung cấp chịu trách nhiệm bảo mật.** Trách nhiệm phụ thuộc dịch vụ và hợp đồng; cấu hình và dữ liệu thường vẫn thuộc trách nhiệm của khách hàng.
- **Không tính đến công nghệ hết hỗ trợ.** Hệ thống cũ có thể không còn bản vá, khó tích hợp giám sát và làm tăng rủi ro vận hành.
- **Phân loại dữ liệu nhưng không thực thi.** Nhãn không có tác dụng nếu không gắn với quyền truy cập, mã hóa, chia sẻ và lưu giữ.
- **Bỏ qua dữ liệu thử nghiệm và dữ liệu dẫn xuất.** Dữ liệu đã sao chép hoặc biến đổi vẫn có thể chứa thông tin nhạy cảm.
- **Không có kế hoạch thoát nhà cung cấp.** Khi dịch vụ thay đổi hoặc ngừng hoạt động, tổ chức có thể mất khả năng truy cập dữ liệu hoặc duy trì dịch vụ.
- **Đầu tư kiểm soát mà không đo hiệu lực.** Triển khai công cụ không chứng minh kiểm soát hoạt động đúng hoặc rủi ro đã giảm.
- **Không lưu căn cứ quyết định.** Thiếu hồ sơ làm giảm khả năng giải trình và đánh giá lại khi bối cảnh thay đổi.

## 13. Tự kiểm tra chiến lược công nghệ và dữ liệu

Khi xem xét chiến lược của một tổ chức, hãy thử trả lời:

1. Chiến lược có bắt nguồn từ mục tiêu hoạt động, tài sản trọng yếu và khẩu vị rủi ro không?
2. Có danh mục cập nhật về hệ thống, dữ liệu, chủ sở hữu, nhà cung cấp và phụ thuộc không?
3. Nguyên tắc kiến trúc có bao gồm an toàn theo thiết kế, quyền tối thiểu, giám sát và khả năng phục hồi không?
4. Dữ liệu có được phân loại và quản lý xuyên suốt từ thu thập đến hủy không?
5. Quyền truy cập và chia sẻ dữ liệu có gắn với mục đích, vai trò và thời hạn không?
6. Rủi ro từ đám mây, nhà cung cấp, công nghệ cũ và công nghệ mới có được đánh giá không?
7. Có kế hoạch khôi phục, chuyển đổi và thoát khỏi dịch vụ trọng yếu không?
8. Lộ trình có ưu tiên theo rủi ro, nguồn lực, người chịu trách nhiệm và tiêu chí nghiệm thu không?
9. Chỉ số có đo kết quả và rủi ro còn lại, thay vì chỉ đếm hoạt động triển khai không?
10. Các quyết định, ngoại lệ và kết quả có bằng chứng đủ để kiểm tra và kiểm toán không?

Nếu chưa thể trả lời rõ, hãy xác định khoảng trống thông tin, chủ sở hữu cần tham gia và quyết định đang bị ảnh hưởng. Đây là cơ sở để điều chỉnh chiến lược và lộ trình.

## Kết luận

Chiến lược công nghệ và dữ liệu định hướng cách tổ chức xây dựng, lựa chọn và vận hành nền tảng công nghệ, đồng thời quản lý dữ liệu trong toàn bộ vòng đời. Một chiến lược phù hợp phải xuất phát từ mục tiêu hoạt động, khẩu vị rủi ro và nghĩa vụ của tổ chức; chuyển các yêu cầu đó thành nguyên tắc kiến trúc, kiểm soát dữ liệu, trách nhiệm nhà cung cấp, lộ trình đầu tư và chỉ số đo lường.

Khi danh mục tài sản và luồng dữ liệu rõ ràng, quyền quyết định được phân định, kiểm soát được kiểm chứng và rủi ro còn lại được báo cáo, lãnh đạo có thể lựa chọn công nghệ dựa trên bằng chứng và điều chỉnh chiến lược khi bối cảnh thay đổi. Điều đó giúp công nghệ và dữ liệu hỗ trợ mục tiêu của tổ chức trong khi rủi ro an toàn thông tin được quản lý có trách nhiệm.
