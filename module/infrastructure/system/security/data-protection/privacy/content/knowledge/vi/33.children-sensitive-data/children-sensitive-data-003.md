# Dữ liệu tài chính và định danh chính thức: Bảo vệ thông tin có rủi ro cao, đặc biệt khi liên quan đến trẻ em

## 1. Vì sao nhóm dữ liệu này cần được bảo vệ đặc biệt?

Một ứng dụng giáo dục có thể cần thu học phí, xác minh danh tính người giám hộ và quản lý tài khoản của học sinh. Nếu thiết kế không cẩn thận, cùng một hồ sơ có thể chứa **họ tên trẻ**, **ngày sinh**, **thông tin giấy tờ tùy thân của trẻ hoặc phụ huynh**, **tài khoản ngân hàng**, **lịch sử thanh toán** và **mối quan hệ gia đình**. Sự kết hợp này có thể tạo điều kiện cho gian lận danh tính, mạo danh, chiếm đoạt tiền, phân biệt đối xử hoặc theo dõi quá mức.

**Dữ liệu tài chính** bao gồm thông tin về phương tiện thanh toán, tài khoản, giao dịch và tình trạng tài chính của cá nhân. **Định danh chính thức** là các số, giấy tờ hoặc thông tin nhận dạng do cơ quan có thẩm quyền cấp hoặc quản lý nhằm xác định một cá nhân, chẳng hạn thông tin căn cước, hộ chiếu hay giấy khai sinh theo ngữ cảnh quốc gia. Hai nhóm có thể liên kết trực tiếp hoặc gián tiếp với một người.

Đây là bài học thuộc chương **Trẻ em và dữ liệu nhạy cảm** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Mục tiêu của module là bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích, giảm thu thập, minh bạch, bảo đảm quyền của chủ thể, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư**. Những nguyên tắc này càng quan trọng khi dữ liệu liên quan đến trẻ em hoặc có thể bị lạm dụng để xác minh, mạo danh và thực hiện giao dịch tài chính.

Sau bài học, người học có thể:

1. Nhận diện và phân loại dữ liệu tài chính, định danh chính thức và dữ liệu dẫn xuất liên quan.
2. Đánh giá rủi ro riêng khi thông tin thuộc về trẻ em, người đại diện hợp pháp hoặc nhiều thành viên gia đình.
3. Thiết kế luồng thu thập, xác minh và thanh toán theo nguyên tắc **ít dữ liệu nhất có thể**.
4. Áp dụng phân quyền từng trường, mã hóa, tokenization, masking, kiểm soát API và nhật ký không lộ bí mật.
5. Thiết kế thời hạn lưu, chia sẻ, quyền truy cập/chỉnh sửa/xóa và quy trình ứng phó sự cố có thể kiểm chứng.

> **Phạm vi pháp lý:** Mức độ phân loại thành “dữ liệu cá nhân nhạy cảm”, điều kiện xử lý dữ liệu trẻ em, tuổi áp dụng, căn cứ xử lý và nghĩa vụ lưu giữ khác nhau theo từng khuôn khổ pháp luật, sản phẩm và nơi cung cấp dịch vụ. Bài học dùng cách tiếp cận **phân loại theo rủi ro**; không mặc định tất cả thông tin tài chính hoặc tất cả số giấy tờ đều thuộc cùng một danh mục pháp lý tại mọi quốc gia. Khi triển khai phải đối chiếu quy định hiện hành và chính sách của tổ chức.

## 2. Nhận diện dữ liệu tài chính và định danh chính thức

### 2.1. Dữ liệu tài chính

| Nhóm | Ví dụ minh họa | Rủi ro chính | Hướng xử lý ban đầu |
|---|---|---|---|
| Tài khoản thanh toán | Số tài khoản ngân hàng, tên chủ tài khoản, định danh ví điện tử | Chuyển tiền nhầm, gian lận, lộ quan hệ tài chính | Chỉ lưu khi cần hoàn tiền/đối soát; che khi hiển thị |
| Dữ liệu thẻ | Số thẻ (PAN), ngày hết hạn, tên chủ thẻ, mã xác thực thẻ | Gian lận giao dịch, lạm dụng thông tin thẻ | Ưu tiên nhà cung cấp thanh toán/token; kiểm soát theo chuẩn liên quan |
| Giao dịch | Mã giao dịch, số tiền, thời gian, bên nhận, khoản hoàn/đặt cọc | Suy luận thói quen, điều kiện kinh tế và các mối quan hệ | Giảm trường; tách nghiệp vụ khỏi báo cáo phân tích |
| Thông tin tài chính khác | Thu nhập, khoản vay, công nợ, chấm điểm rủi ro, sao kê | Phân biệt đối xử, ảnh hưởng tín dụng, gian lận danh tính | Chỉ thu khi mục đích được xác định và có cơ sở phù hợp |
| Dữ liệu dẫn xuất | Tình trạng “quá hạn học phí”, mức chi tiêu, dự đoán khả năng thanh toán | Gán nhãn nhạy cảm hoặc gây bất lợi cho cá nhân | Giới hạn mục đích, người nhận và thời hạn áp dụng |

**Lưu ý về dữ liệu thẻ:** Khi thuộc phạm vi các tiêu chuẩn bảo vệ dữ liệu thẻ như **PCI DSS**, yêu cầu chi tiết phải được xác định theo vai trò và kiến trúc thực tế. Đặc biệt, **không được lưu mã xác thực thẻ (CVV/CVC) sau khi hoàn tất ủy quyền thanh toán, kể cả khi đã mã hóa** theo yêu cầu PCI DSS áp dụng. Giải pháp thông thường cho sản phẩm không cần trực tiếp xử lý số thẻ là **hosted payment page** hoặc phương thức token hóa từ nhà cung cấp thanh toán.

### 2.2. Dữ liệu định danh chính thức

| Nhóm | Ví dụ minh họa | Rủi ro chính | Điều cần đặt câu hỏi |
|---|---|---|---|
| Số định danh cá nhân | Số căn cước/định danh do nhà nước cấp, mã định danh thuế khi gắn với cá nhân | Mạo danh, liên kết hồ sơ ở nhiều hệ thống | Có thật sự cần lưu **số đầy đủ** không? |
| Giấy tờ nhận dạng | Ảnh căn cước, hộ chiếu, giấy chứng minh danh tính | Tiết lộ ảnh, chữ ký, ngày sinh, địa chỉ và mã máy đọc | Có thể xác minh một lần rồi xóa ảnh gốc không? |
| Hồ sơ khai sinh/gia đình | Trích lục hoặc giấy khai sinh, thông tin cha mẹ/người giám hộ | Lộ quan hệ gia đình, tuổi, nơi sinh, thông tin trẻ | Chỉ trích xuất thuộc tính cần kiểm chứng, hạn chế lưu tài liệu gốc |
| Giấy tờ xác minh tư cách | Giấy tờ về người đại diện, quyền giám hộ hoặc quan hệ pháp lý | Lộ thông tin nhiều người; giả mạo quyền đại diện | Xác minh nguồn và phạm vi quyền, không suy đoán từ họ tên |
| Dấu vết định danh | Ảnh OCR, kết quả so khớp, log xác minh, số tham chiếu | Có thể tái định danh hoặc khôi phục thông tin nhạy cảm | Không lưu bản rõ trong log; giới hạn thời gian và quyền truy cập |

**Số nội bộ của sản phẩm** như customer ID hay student ID không nhất thiết là định danh chính thức, nhưng vẫn có thể là **dữ liệu cá nhân** khi liên kết được tới một người. Ngược lại, một ảnh giấy tờ có thể chứa nhiều loại dữ liệu cùng lúc; việc che mỗi số định danh không chắc loại bỏ hết thông tin nhận dạng.

### 2.3. Không chỉ bản rõ mới có rủi ro

Các dạng sau vẫn cần đánh giá:

- Số định danh đã cắt ngắn, ví dụ chỉ còn 4 chữ số cuối, có thể trở thành dữ liệu nhận dạng khi kết hợp tên/ngày sinh.
- Hash không có khóa của số tài khoản hoặc số giấy tờ có thể bị đoán qua không gian giá trị nhỏ hoặc cấu trúc xác định.
- Token, mã giao dịch, ID xác minh và số tham chiếu có thể liên kết về một chủ thể nếu tồn tại bảng ánh xạ.
- Bản sao ảnh giấy tờ trong email hỗ trợ, storage, công cụ OCR hoặc hệ thống thử nghiệm vẫn là dữ liệu cần quản trị.
- “Điểm rủi ro” hoặc kết quả phân loại tài chính được suy luận có thể gây hậu quả đáng kể dù không chứa số tài khoản gốc.

Vì vậy, phân loại phải xét **khả năng liên kết, suy luận và tác hại**, không chỉ kiểu dữ liệu trong schema.

## 3. Rủi ro khi dữ liệu liên quan đến trẻ em

Trẻ em có thể khó hiểu đầy đủ việc dữ liệu được thu, chia sẻ, lưu bao lâu hoặc dùng để lập hồ sơ. Dữ liệu định danh có thể tồn tại rất lâu; hậu quả của một lần lộ thông tin có thể kéo dài khi trẻ trưởng thành.

Trong sản phẩm phục vụ trẻ em, cần phân biệt:

1. **Dữ liệu của trẻ:** họ tên, tuổi, giấy khai sinh, mã định danh, lịch sử hoạt động gắn với trẻ.
2. **Dữ liệu của người đại diện hợp pháp:** giấy tờ xác minh, tài khoản dùng đóng học phí, thông tin liên hệ và quyền đại diện.
3. **Dữ liệu về quan hệ giữa hai bên:** ai là phụ huynh/người giám hộ của trẻ nào, quyền xem và thực hiện hành động được phép.
4. **Dữ liệu thuộc bên thứ ba:** trường học, đơn vị thanh toán, ngân hàng, đơn vị xác minh hoặc nhà cung cấp dịch vụ.

Một ứng dụng có thể cần số tài khoản **của phụ huynh** để hoàn học phí nhưng không có lý do giữ số tài khoản đó trong hồ sơ hiển thị cho giáo viên. Tương tự, giấy khai sinh phục vụ xác minh độ tuổi có thể không cần lưu vĩnh viễn; chỉ kết quả “đã xác minh nhóm tuổi” và thông tin bằng chứng tối thiểu có thể đủ cho một số quy trình.

### 3.1. Các nguyên tắc bổ sung khi thiết kế cho trẻ em

- Cung cấp thông tin dễ hiểu, phù hợp độ tuổi; có kênh giải thích cho người đại diện khi cần.
- Xác định ai có quyền quyết định hoặc đại diện theo **quy định áp dụng, độ tuổi và tình trạng pháp lý**, không mặc định mọi người tự xưng phụ huynh đều có quyền.
- Không dùng ảnh giấy tờ và dữ liệu thanh toán để quảng cáo hành vi, xây dựng hồ sơ tiếp thị hoặc mục đích mới chưa được đánh giá.
- Giới hạn việc hiển thị, tải hoặc chia sẻ thông tin trẻ, kể cả với nhân sự nội bộ và các tài khoản gia đình.
- Rà soát thay đổi quyền đại diện theo thời gian: thay đổi người giám hộ, yêu cầu tách tài khoản, trẻ đạt độ tuổi có quyền tự thực hiện một số quyết định theo luật.
- Ưu tiên kiểm tra độ tuổi hoặc tư cách đại diện **theo kết quả xác minh** thay vì giữ nguyên toàn bộ giấy tờ.

Không có “tuổi đồng ý” hoặc “quyền phụ huynh” duy nhất áp dụng cho mọi nước và mọi nghiệp vụ. Tổ chức cần tư vấn pháp lý và thiết kế quy tắc theo từng thị trường trước khi đưa vào code.

## 4. Bắt đầu từ mục đích, cơ sở xử lý và giảm thu thập

Nguyên tắc **data minimization** đặt câu hỏi trước cả lựa chọn thuật toán mã hóa: **Nếu không có dữ liệu này, chức năng có còn hoạt động an toàn và hợp lệ không?**

### 4.1. Bảng quyết định thu thập

| Nhu cầu nghiệp vụ | Dữ liệu thường bị đề xuất thu | Phương án giảm dữ liệu | Điều kiện cần đánh giá |
|---|---|---|---|
| Xác minh người dùng đủ điều kiện tuổi | Ảnh căn cước/giấy khai sinh | Xác minh thuộc tính “đủ/không đủ tuổi” hoặc nhóm tuổi | Độ tin cậy, giới hạn kết quả, nghĩa vụ lưu bằng chứng |
| Xác minh người giám hộ | Bản sao toàn bộ giấy tờ của hai người | Kết quả xác minh tư cách, mã yêu cầu và bằng chứng tối thiểu | Cách xác minh quyền, ngăn giả mạo và tranh chấp |
| Thu học phí | PAN, CVV, ngày hết hạn, tên chủ thẻ | Thanh toán qua đối tác; lưu payment token và trạng thái | Hợp đồng, PCI DSS nếu thuộc phạm vi, bảo mật token |
| Hoàn tiền | Số tài khoản ngân hàng của phụ huynh | Thu qua kênh an toàn khi cần hoàn; chỉ giữ trong thời hạn cần thiết | Đúng chủ tài khoản, xác minh thay đổi người nhận |
| Xuất hóa đơn/chứng từ | Thông tin người trả tiền, mã số thuế khi pháp luật yêu cầu | Lưu đúng trường bắt buộc; tách chứng từ và hồ sơ trẻ | Nghĩa vụ lưu trữ, người xem chứng từ |
| Chăm sóc khách hàng | Ảnh giấy tờ hoặc sao kê gửi qua email | Quy trình xác minh danh tính chuyên dụng; không yêu cầu gửi tài liệu qua email thường | Khả năng xác minh và xóa tài liệu tạm |

Một trường “bắt buộc” trong form chỉ là quyết định sản phẩm; nó chưa chứng minh trường đó **cần thiết và có căn cứ xử lý**. Phải có owner giải thích cho từng trường, xem xét cả dữ liệu dùng để suy ra thông tin nhạy cảm.

### 4.2. Mục đích phải gắn với từng luồng

Ví dụ có ba mục đích tách biệt:

- **Xác minh tư cách người đại diện** để cấp quyền sử dụng dịch vụ cho trẻ.
- **Xử lý thanh toán/hoàn tiền** theo yêu cầu giao dịch.
- **Phân tích hiệu quả dịch vụ** bằng dữ liệu tổng hợp không cần số giấy tờ hoặc tài khoản ngân hàng.

Không nên lấy dữ liệu thu cho mục đích thanh toán rồi chia sẻ sang hệ thống analytics với lập luận “cùng là dữ liệu khách hàng”. Nếu muốn dùng cho mục đích mới, phải đánh giá tính hợp lệ, thông báo và quyền của chủ thể theo luật áp dụng.

## 5. Mô hình đe dọa và hậu quả có thể xảy ra

| Mối đe dọa | Ví dụ | Hậu quả | Biện pháp chính |
|---|---|---|---|
| Mạo danh, chiếm tài khoản | Kẻ xấu dùng thông tin giấy tờ bị lộ để thử khôi phục tài khoản | Đánh cắp hồ sơ, thay đổi thông tin hoàn tiền | Xác minh mạnh theo rủi ro, không dùng số giấy tờ làm “bí mật” duy nhất |
| Gian lận hoàn tiền | Thay số tài khoản nhận tiền mà không có bước xác minh bổ sung | Chuyển tiền cho sai người | Phân quyền, xác minh thay đổi đích, nhật ký và cảnh báo |
| Lộ ảnh giấy tờ | Link tải công khai, lưu ở bucket sai quyền | Tiết lộ số định danh, ảnh, quan hệ gia đình | Kho riêng, quyền ngắn hạn, dọn bản gốc |
| Truy cập nội bộ quá rộng | Nhân viên hỗ trợ xem đầy đủ số tài khoản/giấy tờ | Rủi ro lạm dụng, sao chép, tiết lộ | Phân quyền trường, masking, just-in-time access |
| Ghép dữ liệu trẻ và tài chính | Xuất chung thông tin trẻ, phụ huynh và học phí | Profiling gia đình, tái định danh, kỳ thị | Tách miền dữ liệu, giảm trường và giới hạn consumer |
| API đổi ID | Một tài khoản phụ huynh xem/chỉnh hồ sơ trẻ khác | Lộ danh tính và dữ liệu trẻ | BOLA/IDOR testing, kiểm tra quan hệ đại diện theo từng bản ghi |
| Log và công cụ hỗ trợ | Debug ghi toàn bộ nội dung OCR/PAN vào trace hoặc ticket | Bản sao khó kiểm soát, lưu giữ kéo dài | Redaction tại nguồn, kiểm thử rò rỉ log |
| Tài khoản đối tác bị lộ | Token cổng thanh toán hoặc đơn vị xác minh bị lạm dụng | Xuất dữ liệu vượt phạm vi, giả mạo tác vụ | Scope token, hạn mức, đối soát, cơ chế thu hồi |
| Lưu quá hạn | Giữ ảnh giấy khai sinh sau khi xác minh xong nhiều năm | Tăng bề mặt lộ dữ liệu | Retention theo mục đích, xóa và kiểm toán |

Một hệ thống có thể được mã hóa toàn bộ ổ đĩa nhưng vẫn bị lộ qua **API có quyền**, màn hình hỗ trợ, file export hoặc log. Phân tích phải đặt câu hỏi “ai có thể xem bản rõ ở đâu” và “sau khi được chia sẻ, dữ liệu đi đến đâu”.

## 6. Kiến trúc đề xuất: tách miền dữ liệu và giới hạn quyền

~~~mermaid
flowchart TD
    A[Người dùng hoặc người giám hộ] --> B[Ứng dụng / API Gateway]
    B --> C[Xác thực và kiểm tra quan hệ đại diện]
    C --> D{Mục đích và quyền theo trường}
    D -->|Xác minh| E[Dịch vụ xác minh danh tính]
    D -->|Thanh toán| F[Dịch vụ thanh toán]
    D -->|Quản lý trẻ| G[Dịch vụ hồ sơ trẻ]
    E --> H[(Kho xác minh hạn chế)]
    F --> I[Nhà cung cấp thanh toán / vault]
    F --> J[(Token và chứng từ tối thiểu)]
    G --> K[(Hồ sơ trẻ tối thiểu)]
    E --> L[Audit metadata đã giảm dữ liệu]
    F --> L
    G --> L
    M[KMS / HSM] --> H
    M --> J
    M --> K
~~~

Sơ đồ mang tính tham chiếu; không có nghĩa KMS tự động kiểm tra mọi quyền. Từng dịch vụ phải:

1. Xác thực actor hoặc workload ở cả biên người dùng và liên service.
2. Kiểm tra **mục đích, tenant, bản ghi, trường và quan hệ đại diện hiện hành**.
3. Chỉ truy cập nguồn dữ liệu cần thiết; trả **DTO được cho phép** thay vì toàn bộ thực thể trong DB.
4. Hạn chế giải mã hoặc lấy dữ liệu từ vault theo quyền; không truyền bản rõ sang event broker dùng chung.
5. Ghi metadata kiểm toán đủ giải trình nhưng không ghi số tài khoản, số định danh hay ảnh gốc.

### 6.1. Tách chức năng đọc và giải mã

Một dịch vụ có quyền xem trạng thái giao dịch không nên tự động có quyền đọc toàn bộ số tài khoản ngân hàng. Tương tự, giáo viên được xem tình trạng “đã đóng học phí” không cần xem số tài khoản phụ huynh. Nếu một API cần cả hai loại dữ liệu, thiết kế trường phản hồi theo **ngữ cảnh người gọi**.

## 7. Bảo vệ kỹ thuật: mã hóa, tokenization, masking và kiểm soát truy cập

### 7.1. Lớp bảo vệ phù hợp

| Lớp | Vai trò | Giới hạn |
|---|---|---|
| TLS và kết nối an toàn | Bảo vệ dữ liệu khi truyền giữa client, service và đối tác | Không ngăn ứng dụng ghi bản rõ vào log sau khi nhận |
| Mã hóa lưu trữ và backup | Giảm rủi ro thất thoát ổ đĩa, snapshot | Query có quyền vẫn có thể đọc bản rõ |
| **Field-level encryption** | Mã hóa chọn lọc số tài khoản/định danh trong DB | Quyền giải mã, khóa và thời điểm giải mã phải được kiểm soát |
| **Tokenization** | Thay dữ liệu nhạy cảm bằng token do vault/đối tác quản lý | Token vẫn có thể dùng để thực hiện giao dịch; phải giới hạn phạm vi |
| Masking | Chỉ hiển thị phần tối thiểu cho người dùng/nhân viên | Không bảo vệ bản rõ nếu backend hoặc log vẫn phát ra |
| Kiểm soát đối tượng và trường | Giới hạn ai xem/sửa/xuất loại dữ liệu nào | Phải thực thi ở server, không tin vào ẩn trường trên UI |
| Audit và phát hiện bất thường | Theo dõi truy cập/giải mã/xuất trái bối cảnh | Audit bản thân có thể chứa dữ liệu cá nhân |

Với dữ liệu phải khôi phục, dùng cơ chế mã hóa có xác thực (**AEAD**, chẳng hạn AES-GCM khi được triển khai đúng) và hệ thống quản lý khóa như KMS/HSM; không tự thiết kế thuật toán. Tách khóa theo môi trường/mục đích/phạm vi phù hợp, giới hạn quyền giải mã, hỗ trợ xoay khóa và kiểm toán. Không để khóa trong mã nguồn, log hoặc cùng bảng dữ liệu.

### 7.2. Token thanh toán là gì?

Khi người dùng trả học phí qua nhà cung cấp thanh toán, luồng tốt thường là:

1. Người dùng nhập dữ liệu thẻ trong giao diện do nhà cung cấp thanh toán kiểm soát hoặc được thiết kế theo mô hình giảm phạm vi xử lý dữ liệu thẻ.
2. Nhà cung cấp xác thực/xử lý và trả về **payment token**, trạng thái giao dịch và mã tham chiếu được phép lưu.
3. Ứng dụng chỉ dùng token trong phạm vi merchant, nghiệp vụ, người nhận và quyền phù hợp.
4. Không lưu CVV sau ủy quyền; hạn chế việc lưu PAN hoặc các dữ liệu nhạy cảm khác khi không cần.

**Token không luôn là dữ liệu vô danh.** Token có thể liên kết với tài khoản, đơn hàng hoặc người dùng; có thể được sử dụng để tạo giao dịch. Nó phải được xem là một bí mật hoặc dữ liệu cá nhân có rủi ro tùy chức năng, được phân quyền và giám sát tương ứng.

### 7.3. Hashing không thay cho mã hóa

Số căn cước, mã số thuế hay số tài khoản thường có cấu trúc và miền giá trị tương đối dự đoán được. Hash không khóa như SHA-256 của dữ liệu đã chuẩn hóa có thể bị dò bằng từ điển hoặc thử giá trị. Nếu cần tra cứu khớp chính xác, có thể đánh giá **blind index bằng HMAC với khóa riêng**; dù vậy, chỉ mục này vẫn lộ khả năng hai bản ghi có cùng giá trị và cần bảo vệ khóa, mục đích và vòng đời. Không coi mọi dạng hash là ẩn danh.

### 7.4. Quyền tối thiểu theo ngữ cảnh

| Vai trò | Thông tin học phí | Số tài khoản hoàn tiền | Giấy tờ trẻ / người giám hộ |
|---|---|---|---|
| Trẻ, theo thiết kế phù hợp độ tuổi | Thông tin cần dùng, dễ hiểu | Thông thường không hiển thị | Chỉ phạm vi mà trẻ có quyền truy cập theo chính sách |
| Người đại diện đã được xác minh | Lịch sử thuộc quyền quản lý | Chỉ thông tin cần xem/sửa sau xác minh phù hợp | Truy cập theo quan hệ và quyền pháp lý hiện hành |
| Giáo viên | Trạng thái nghiệp vụ nếu thật sự cần | Không | Không |
| Bộ phận kế toán | Chứng từ và giao dịch cần đối soát | Bản đã che; đọc đủ khi thực sự cần và được ủy quyền | Không mặc nhiên |
| Nhân viên hỗ trợ | Trạng thái, mã tham chiếu | Chỉ phần đã che, quy trình truy cập đặc biệt nếu cần | Không tải ảnh gốc để kiểm tra tùy ý |
| Dịch vụ thanh toán | Trường tối thiểu cho giao dịch/hoàn tiền | Theo hợp đồng và phạm vi thao tác | Không |
| Quản trị DB | Quản trị hạ tầng, không tự động được giải mã | Không mặc nhiên có khóa | Không mặc nhiên có khóa |

Chỉ kiểm tra \`role == "parent"\` là chưa đủ: actor phải có **quan hệ đại diện hợp lệ với đúng trẻ**, và quyền đó phải còn hiệu lực tại thời điểm yêu cầu.

## 8. Quy trình xác minh định danh và người đại diện

Trong hệ thống cần xác minh tuổi hoặc tư cách người giám hộ, thiết kế cần phân biệt **thu thập bằng chứng**, **xác minh**, **ra quyết định** và **lưu bằng chứng tối thiểu**.

### 8.1. Quy trình tham chiếu

1. **Xác định mục đích và mức độ bảo đảm:** hệ thống cần biết “đủ độ tuổi” hay cần xác minh danh tính chính xác để thực hiện một quyền hoặc giao dịch quan trọng?
2. **Chọn nguồn và phương pháp:** ưu tiên luồng xác minh đã được đánh giá, nhà cung cấp uy tín hoặc chứng thực phù hợp thay vì tự yêu cầu ảnh giấy tờ trong email/chat.
3. **Thông báo minh bạch:** giải thích dữ liệu cần thu, bên nhận, thời hạn lưu, quyền và cách yêu cầu hỗ trợ.
4. **Kiểm tra tính hợp lệ, tính toàn vẹn:** xác minh giấy tờ trong môi trường an toàn; tránh chỉ đối chiếu tên giống nhau để khẳng định quan hệ giám hộ.
5. **Kết luận có phạm vi:** ví dụ “actor X đã xác minh quyền đại diện cho child Y trong việc thanh toán dịch vụ Z đến thời điểm T”, không suy ra quyền vô hạn đối với mọi thông tin của trẻ.
6. **Giảm dữ liệu sau xác minh:** chỉ giữ trạng thái xác minh, định danh tham chiếu và bằng chứng tối thiểu nếu đáp ứng mục đích và nghĩa vụ lưu.
7. **Có cơ chế rà soát và thu hồi:** xử lý giấy tờ hết hạn, tranh chấp, quyền đại diện thay đổi, dữ liệu sai, hoặc người được đại diện đạt độ tuổi có quyền mới theo quy định.

Ảnh giấy tờ có thể có thông tin của **nhiều người**. Không tải về, gửi qua ticket hay hiển thị cho nhân viên không liên quan chỉ vì cần đối chiếu một thông tin.

### 8.2. Chống gian lận mà không thu thập quá mức

Biện pháp chống gian lận cũng phải được đánh giá về quyền riêng tư. Thay vì giữ bản gốc mọi giấy tờ “để đề phòng”, hãy kết hợp xác thực mạnh, rate limit, phát hiện sửa đổi đích hoàn tiền, kiểm tra thiết bị/phương thức xác thực theo rủi ro và một kho bằng chứng có thời hạn phù hợp. Nếu áp dụng nhận dạng khuôn mặt/sinh trắc học, đây là phạm vi rủi ro bổ sung cần đánh giá riêng, nhất là với trẻ em; không mặc định thu sinh trắc học để xác minh tuổi.

## 9. Thiết kế API: không làm lộ trường nhạy cảm

### 9.1. Hợp đồng phản hồi theo vai trò

Giả sử endpoint trả thông tin thanh toán của một học sinh:

~~~http
GET /v1/students/stu_demo_028/tuition/summary HTTP/1.1
Authorization: Bearer <test-token>
Accept: application/json
~~~

Một phản hồi tối thiểu cho người dùng được phép có thể là:

~~~json
{
  "studentRef": "stu_demo_028",
  "term": "2026-2027",
  "paymentStatus": "paid",
  "currency": "VND",
  "amountPaid": 1500000,
  "receiptRef": "receipt_demo_084",
  "paymentMethod": {
    "type": "card_token",
    "display": "Thẻ kết thúc bằng 1234"
  }
}
~~~

Đây là **dữ liệu tổng hợp giả định**, không chứa số thẻ, CVV, số tài khoản, số căn cước hoặc ảnh giấy tờ. Ngay cả mã học sinh và receiptRef cũng cần phân quyền theo đối tượng; biết được ID không phải là bằng chứng quyền truy cập.

Các kiểm thử cần có:

- Đổi \`studentRef\` sang trẻ khác (IDOR/BOLA) và giữa hai tenant.
- Cho tài khoản hỗ trợ/giáo viên gọi cùng endpoint: phản hồi phải phù hợp phạm vi trường.
- Thêm \`include=identityDocument\` hoặc \`fields=bankAccount,nationalId\`: không cho phép mở rộng ngoài quyền.
- Gửi payload cập nhật gồm \`guardianVerified=true\` hoặc \`refundDestination\` mà actor không được phép sửa: chặn **mass assignment**.
- Thay đổi quyền đại diện khi một session còn mở và gọi lại.
- Kiểm tra lỗi 4xx/5xx, header, URL, trace và cache không tiết lộ dữ liệu nhạy cảm.

### 9.2. Không dùng số định danh làm quyền truy cập

Không nên thiết kế endpoint dạng \`GET /children/by-national-id/{full-id}\` rồi cho phép bất kỳ actor đăng nhập nào truy vấn nếu biết mã định danh. Tránh đặt số giấy tờ trong URL vì URL có thể xuất hiện trong proxy, lịch sử trình duyệt, analytics, log và giám sát. Dùng mã nội bộ và kiểm tra quan hệ quyền ở server; nếu thật sự cần tra cứu theo định danh chính thức, giới hạn mục đích, phương thức, caller và log phù hợp.

### 9.3. Khi dữ liệu xuất qua event hoặc bên thứ ba

Event \`TuitionPaid\` thường chỉ cần **mã giao dịch, mã hồ sơ nội bộ, trạng thái và số tiền** cho consumer được phép; không cần phát PAN, số tài khoản hoặc ảnh giấy tờ tới topic chung. Với đối tác thanh toán/xác minh, chỉ gửi trường đã thống nhất, xác thực bên nhận, ký hoặc bảo vệ request khi cần, giới hạn quyền token và kiểm soát retry/định tuyến sai môi trường.

## 10. Đừng để log, phân tích và bản sao trở thành kho dữ liệu nhạy cảm

Một số luồng bị quên trong thiết kế:

- **Log API:** request body, response body, query string, header xác thực, lỗi xác minh chứa ảnh OCR.
- **APM và distributed tracing:** span attribute, baggage, attachment có PAN, số tài khoản hoặc tên trẻ.
- **Support ticket:** ảnh giấy tờ được nhân viên tải lên kèm lịch sử trao đổi.
- **Queue/dead-letter queue:** sự kiện thanh toán lỗi được giữ lâu hơn dữ liệu nguồn.
- **Data warehouse:** bản sao dữ liệu đủ định danh để tạo dashboard không cần thiết.
- **Backup, staging và test environment:** ảnh chụp dữ liệu thật chuyển sang vùng bảo vệ yếu hơn.
- **File export hoặc object storage:** signed URL dài hạn, quyền chia sẻ công khai hoặc file chưa dọn.

### 10.1. Quy tắc tối thiểu cho audit

Một sự kiện kiểm toán phù hợp có thể ghi **ai**, **mục đích**, **hồ sơ được truy cập**, **loại trường**, **kết quả cho phép/từ chối**, **thời điểm** và **mã tham chiếu giao dịch**. Không ghi bản rõ số giấy tờ, PAN, tài khoản hoặc nội dung ảnh. Mọi định danh trong audit vẫn có thể liên kết về người, nên cần giới hạn người xem, thời hạn lưu và bảo vệ tính toàn vẹn.

Ví dụ metadata:

~~~json
{
  "eventType": "FINANCIAL_FIELD_ACCESS",
  "actorRef": "staff_demo_17",
  "subjectRef": "parent_demo_45",
  "purpose": "verified_refund",
  "fieldCategory": "refund_account",
  "decision": "allowed",
  "approvalRef": "approval_demo_09",
  "requestRef": "req_demo_102",
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

Đây là thông tin minh họa. Quy tắc audit không thay thế phân quyền trước khi truy cập. Việc một nhân viên có thể xem log cũng phải có chính sách rõ ràng, tránh để log trở thành đường vòng đọc dữ liệu nhạy cảm.

### 10.2. Công cụ phân tích không nên nhận bản gốc

Thay vì gửi trường \`bankAccount\`, \`nationalId\` và \`childBirthDate\` sang BI để làm báo cáo doanh thu, có thể dùng dữ liệu **tổng hợp theo kỳ và sản phẩm**. Nếu cần phân tích theo độ tuổi, cân nhắc nhóm tuổi phù hợp, ngưỡng kích thước nhóm và hạn chế khả năng tái định danh; nhóm quá nhỏ có thể tiết lộ thông tin dù không chứa tên.

## 11. Chia sẻ dữ liệu với đối tác và kiểm soát bên nhận

Dữ liệu tài chính thường cần chia sẻ có giới hạn với tổ chức thanh toán, ngân hàng, đơn vị xuất hóa đơn hoặc bên xác minh. Các câu hỏi thiết kế:

1. Bên nhận có thật sự cần dữ liệu ở dạng bản rõ hay chỉ cần token/kết quả xác minh?
2. Có hợp đồng/quy định về **mục đích, phạm vi dữ liệu, thời hạn giữ, bảo mật, xử lý sự cố, nhà thầu phụ và xóa/trả dữ liệu** không?
3. Kênh gửi có mã hóa và xác thực bên nhận phù hợp không?
4. Có hạn chế việc bên nhận kết hợp dữ liệu cho mục đích khác hoặc chuyển tiếp ngoài phạm vi không?
5. Việc chuyển dữ liệu ra khu vực pháp lý khác có yêu cầu đánh giá hoặc thủ tục bổ sung không?
6. Khi người dùng phản đối/rút đồng ý hoặc yêu cầu xóa hợp lệ, ai chịu trách nhiệm thông báo và theo dõi trạng thái bên nhận?

**Không khẳng định dữ liệu đã xóa khỏi đối tác** chỉ vì service nguồn đã ngừng gửi. Cần theo dõi trạng thái **yêu cầu đã gửi**, **bên nhận xác nhận**, **đã xử lý** và **ngoại lệ được phê duyệt** nếu có.

## 12. Vòng đời dữ liệu: lưu giữ, chỉnh sửa và xóa

Một bản ghi tài chính có thể phải được giữ để đối soát hoặc đáp ứng nghĩa vụ pháp lý trong khi ảnh giấy tờ thu cho xác minh một lần không cần lưu lâu như vậy. **Mỗi loại dữ liệu phải có chính sách thời hạn riêng**, dựa trên mục đích và quy định thực tế.

| Dữ liệu | Câu hỏi về lưu giữ | Hành động khi hết nhu cầu hợp lệ |
|---|---|---|
| Ảnh giấy tờ xác minh | Có cần giữ bản ảnh hay chỉ kết quả xác minh? | Xóa bản gốc và bản sao tạm khi đủ điều kiện, giữ bằng chứng tối thiểu nếu có căn cứ |
| Mã định danh chính thức | Có còn nghiệp vụ phải dùng số đầy đủ? | Xóa/giảm dữ liệu, thu hồi quyền giải mã, dọn chỉ mục |
| Token thanh toán | Token có còn được phép dùng cho lần thanh toán sau? | Thu hồi/xóa token theo luồng của nhà cung cấp |
| Chứng từ giao dịch | Có nghĩa vụ kế toán/thuế hoặc giải quyết tranh chấp? | Giữ đúng thời hạn theo quy định; hạn chế sử dụng ngoài mục đích |
| Tài khoản hoàn tiền | Có còn khoản hoàn chưa xử lý? | Giảm thời gian giữ; dọn khỏi file export và hệ thống trung gian |
| Bản sao dữ liệu thử nghiệm | Có thực sự cần dùng dữ liệu thật không? | Ưu tiên không tạo; nếu có thì xóa theo lịch kiểm soát |
| Audit quyền truy cập | Cần phục vụ giải trình, sự cố trong bao lâu? | Giữ metadata tối thiểu, bảo vệ và xóa đúng chính sách |

### 12.1. Quyền của chủ thể dữ liệu

Quy trình cần hỗ trợ trong phạm vi luật áp dụng:

- **Được thông tin:** vì sao cần thu dữ liệu, ai có thể nhận, thời hạn và cách liên hệ.
- **Truy cập/cung cấp bản sao:** xác minh người yêu cầu, phân quyền giữa trẻ, người giám hộ và các bên liên quan.
- **Chỉnh sửa:** cập nhật thông tin tài khoản/giấy tờ và các hệ thống liên quan; tránh sửa chứng từ lịch sử theo cách làm sai lệch hồ sơ hợp lệ.
- **Phản đối, rút đồng ý hoặc giới hạn xử lý:** áp dụng đúng mục đích và cơ sở; không mặc định mọi giao dịch có thể bị hủy hồi tố.
- **Yêu cầu xóa:** đánh giá điều kiện, thông báo ngoại lệ có căn cứ, thực hiện dọn dữ liệu ở nguồn và bên nhận theo trách nhiệm.

Không phải lúc nào người giám hộ cũng được xem toàn bộ dữ liệu của trẻ hoặc ngược lại. Quyền tiếp cận có thể thay đổi theo độ tuổi, hoàn cảnh và khuôn khổ pháp luật.

### 12.2. Xóa có thể kiểm chứng

Kiểm tra DB chính là chưa đủ. Cần xem **replica, backup, object storage, hàng đợi, cache, hệ thống BI, log, export và đối tác**. Khi backup có chu kỳ hết hạn khác, phải kiểm soát việc khôi phục để không tái xuất hiện dữ liệu đã được yêu cầu xóa ngoài trường hợp hợp lệ. Hủy khóa (**cryptographic erasure**) chỉ có hiệu lực với phần dữ liệu và phạm vi khóa tương ứng, khi không còn bản rõ hoặc bản sao khóa có thể giải mã ở nơi khác.

## 13. Ứng phó sự cố liên quan đến dữ liệu tài chính và giấy tờ

Khi phát hiện xuất nhầm file chứa số tài khoản hoặc giấy tờ trẻ em, cần:

1. **Giảm thiểu tức thời theo quyền:** chặn đường tải, thu hồi token, tạm dừng tích hợp hoặc ngăn xuất tiếp.
2. **Xác định bản chất dữ liệu:** số tài khoản, PAN, CVV, tài liệu định danh, dữ liệu trẻ và quan hệ gia đình; đánh giá có bản rõ hay ciphertext và khóa liên quan không.
3. **Xác định phạm vi:** số chủ thể, bản ghi, bên nhận, thời gian, lượng dữ liệu và khả năng dữ liệu được truy cập thực sự.
4. **Bảo vệ bằng chứng:** giữ log và tham chiếu cần thiết trong vùng kiểm soát; hạn chế sao chép nội dung nhạy cảm vào ticket/chat.
5. **Kích hoạt trách nhiệm phù hợp:** đội an ninh, phụ trách quyền riêng tư, quản trị sản phẩm, pháp chế, đối tác thanh toán/xác minh và cơ quan/chủ thể có liên quan khi phải thông báo theo quy định áp dụng.
6. **Ngăn tái diễn:** sửa quyền object storage/API, thu hồi khóa hoặc token khi cần, bổ sung giới hạn xuất, giảm dữ liệu và kiểm thử hồi quy.
7. **Theo dõi hậu quả:** quản lý yêu cầu của chủ thể, phản hồi đối tác, trạng thái xóa/giảm thiểu và lưu hồ sơ sự cố đúng thời hạn.

Mức độ ưu tiên phải tính tới **tính chất dữ liệu, mức độ nhận dạng, trẻ em, khả năng gian lận và bối cảnh tiếp cận**, không chỉ dung lượng file. Không đưa ra một thời hạn thông báo chung cho tất cả quốc gia; thời hạn và nghĩa vụ cụ thể phải được xác định theo khuôn khổ thực tế.

## 14. Tình huống thiết kế: ứng dụng học phí cho gia đình

### 14.1. Yêu cầu

Một ứng dụng cho phép người giám hộ nộp học phí, nhận hóa đơn và hoàn tiền khi học sinh chuyển trường. Trường muốn biết đã thanh toán hay chưa; phụ huynh muốn xem biên lai; bộ phận kế toán cần đối soát và hoàn tiền. Một tính năng xác minh độ tuổi sử dụng thông tin khai sinh nhưng không cần toàn bộ bản sao giấy tờ để vận hành hằng ngày.

### 14.2. Thiết kế đề xuất

**Thu thập và xác minh**

- Đăng ký hồ sơ trẻ với trường dữ liệu cần thiết cho mục đích giáo dục; xác minh quan hệ người giám hộ bằng quy trình có kiểm soát.
- Nếu phải thu bản ảnh giấy tờ, sử dụng đường truyền an toàn, kho tạm quyền chặt và lịch xóa sau khi hoàn tất xác minh theo chính sách.
- Lưu **kết quả xác minh** và tham chiếu tối thiểu; tách hồ sơ trẻ khỏi dữ liệu tài chính của người thanh toán.

**Thanh toán**

- Sử dụng nhà cung cấp thanh toán để lấy payment token; không tự lưu CVV hoặc giữ dữ liệu thẻ ngoài phạm vi cần thiết.
- Lưu số tiền, trạng thái, mã giao dịch, biên lai và loại phương thức thanh toán được phép hiển thị.
- Giáo viên chỉ thấy cờ **đã thanh toán** khi chức năng yêu cầu, không thấy tài khoản ngân hàng hoặc giấy tờ phụ huynh.

**Hoàn tiền**

- Thu tài khoản nhận tiền vào thời điểm xử lý hoàn; xác minh người yêu cầu và thay đổi đích hoàn theo mức rủi ro.
- Nhân viên kế toán được cấp quyền xử lý khoản hoàn cụ thể; ghi audit danh tính/mục đích nhưng không ghi số tài khoản đầy đủ.
- Dọn tài khoản nhận tiền hoặc chuyển sang hình thức đã giảm dữ liệu khi hết căn cứ và thời hạn giữ.

**Quyền riêng tư**

- Giải thích cho phụ huynh và trẻ trong phạm vi phù hợp dữ liệu nào được thu và vì sao.
- Có lối thực hiện yêu cầu truy cập, chỉnh sửa, phản đối hoặc xóa theo quy định.
- Định kỳ rà soát quyền người giám hộ, quyền nhân viên, đối tác và bản sao lưu.

### 14.3. Ma trận kiểm thử

| Ca kiểm thử | Hành động | Kỳ vọng |
|---|---|---|
| Người giám hộ đúng hồ sơ | Xem lịch sử học phí của trẻ thuộc quyền đại diện | Trả đúng biên lai và trạng thái trong phạm vi được phép |
| Người khác đoán mã học sinh | Gọi API với \`studentRef\` không thuộc quyền | Từ chối, không tiết lộ dữ liệu hoặc sự tồn tại ngoài chính sách |
| Giáo viên xem học phí | Gọi summary của học sinh được giao | Chỉ trả trạng thái cần thiết, không chứa thông tin tài khoản/định danh |
| Nhân viên hỗ trợ tải giấy tờ | Gọi URL ảnh xác minh không được cấp quyền | Không tải được; audit phù hợp |
| Đổi tài khoản hoàn tiền | Nhập tài khoản mới trước khi hoàn | Áp dụng xác minh mạnh/duyệt theo rủi ro; không tự cập nhật từ trường không được phép |
| Lỗi thanh toán | Kích hoạt lỗi gateway trong môi trường test | Không lộ token, PAN, CVV hoặc ảnh giấy tờ trong error/log/trace |
| Hoàn tất xác minh | Đợi qua thời hạn giữ dữ liệu tạm trong test | Ảnh giấy tờ tạm được xóa nếu không còn căn cứ lưu |
| Chia sẻ báo cáo | Xuất báo cáo doanh thu của lớp | Không chứa số tài khoản, số giấy tờ và dữ liệu trẻ ngoài mục đích |
| Thay đổi người giám hộ | Thu hồi quan hệ đại diện đã xác minh | Truy cập mới bị chặn; các quyền và phiên liên quan được xử lý theo chính sách |

Trường hợp trên minh họa vì sao **mã hóa không phải biện pháp duy nhất**. Nếu API cho giáo viên trả thẳng số tài khoản hoặc file export chứa ảnh giấy tờ, lớp mã hóa lưu trữ không còn bảo vệ dữ liệu sau khi ứng dụng giải mã hợp lệ.

## 15. Kiểm tra thiết kế và đánh giá tác động quyền riêng tư

Các hoạt động xử lý liên quan đến trẻ em và dữ liệu có nguy cơ cao cần được xem xét trong quy trình đánh giá tác động quyền riêng tư (PIA/DPIA hoặc cơ chế tương ứng khi áp dụng). Một đánh giá hữu ích phải ghi nhận:

- **Mục đích và căn cứ:** vì sao thu đúng dữ liệu này, của ai, theo khuôn khổ nào?
- **Tính cần thiết:** có cách đạt mục tiêu mà không giữ số đầy đủ/ảnh gốc không?
- **Biện pháp cho trẻ:** xác minh người đại diện, minh bạch dễ hiểu, giới hạn truy cập, rà soát quyền khi thay đổi hoàn cảnh.
- **Luồng dữ liệu:** nguồn, từng service, DB, kho xác minh, bên xử lý thanh toán, đối tác và nơi lưu bản sao.
- **Rủi ro:** mạo danh, gian lận, lộ quan hệ gia đình, hồ sơ tài chính, rò rỉ qua log hoặc export, sai quyền người giám hộ.
- **Biện pháp giảm thiểu:** tokenization, encryption, ABAC/ReBAC, masking, audit, hạn mức, dọn bản gốc, kiểm thử.
- **Thời hạn:** dữ liệu nào được giữ bao lâu, cách xóa hoặc quản lý ngoại lệ và chứng cứ kiểm soát.
- **Trách nhiệm:** owner sản phẩm, bảo mật, quyền riêng tư, pháp chế, đối tác và người giải quyết yêu cầu của chủ thể.

Đánh giá không chỉ là một tài liệu được phê duyệt rồi bỏ qua. Khi thêm đối tác thanh toán, chuyển nhà cung cấp OCR, mở tính năng tải hồ sơ hoặc thay đổi luồng dữ liệu trẻ, cần cập nhật rủi ro và yêu cầu kiểm thử.

## 16. Checklist triển khai

- [ ] Đã phân loại từng trường tài chính, định danh chính thức và dữ liệu dẫn xuất theo **rủi ro và luật áp dụng**.
- [ ] Mỗi trường có mục đích, căn cứ xử lý, chủ sở hữu và thời hạn lưu rõ ràng.
- [ ] Đã đánh giá khả năng **không thu** hoặc chỉ lưu kết quả xác minh, token hay thuộc tính tối thiểu.
- [ ] Dữ liệu của trẻ, người giám hộ và dữ liệu thanh toán được phân biệt; quyền đại diện được kiểm chứng và cập nhật.
- [ ] Không lưu CVV/CVC sau ủy quyền nếu thuộc phạm vi yêu cầu PCI DSS; giảm phạm vi dữ liệu thẻ qua nhà cung cấp phù hợp.
- [ ] Số giấy tờ, tài khoản và dữ liệu thanh toán có bảo vệ khi truyền/lưu; khóa và quyền giải mã được tách và kiểm soát.
- [ ] API kiểm tra quyền theo **actor, tenant, bản ghi, trường, mục đích và quan hệ đại diện**.
- [ ] Giao diện hỗ trợ/giáo viên chỉ thấy dữ liệu cần thiết; số và ảnh gốc không bị trả qua DTO hoặc export ngoài quyền.
- [ ] Dữ liệu nhạy cảm không bị đưa vào log, trace, queue, ticket hỗ trợ, analytics và môi trường thử nghiệm không cần thiết.
- [ ] Bên nhận có giới hạn mục đích, trường dữ liệu, quyền, thời hạn, bảo mật và cơ chế xử lý yêu cầu/xóa.
- [ ] Có chính sách giữ và xóa riêng cho ảnh xác minh, dữ liệu tài khoản, token thanh toán, chứng từ, audit và backup.
- [ ] Có quy trình thực hiện quyền của chủ thể dữ liệu phù hợp với trẻ và người đại diện, kể cả khi quyền thay đổi.
- [ ] Đã kiểm thử BOLA/IDOR, mass assignment, cache, export, truy cập chéo tenant, thay đổi đích hoàn tiền và rò rỉ log.
- [ ] Có đầu mối ứng phó sự cố và đánh giá tác động quyền riêng tư khi cần; rủi ro còn lại có người chịu trách nhiệm.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Ứng dụng chỉ cần xác định trẻ thuộc nhóm tuổi được phép. Có nên yêu cầu và giữ ảnh giấy khai sinh vô thời hạn?

**Gợi ý:** Trước tiên cần đánh giá phương thức xác minh ít dữ liệu hơn; nếu phải thu giấy tờ, nên xem khả năng chỉ giữ kết quả xác minh và bằng chứng tối thiểu trong thời hạn phù hợp.

**Câu 2.** Bộ phận kế toán cần hoàn tiền. Có nên cấp cho mọi nhân viên hỗ trợ quyền xem số tài khoản đầy đủ?

**Gợi ý:** Không. Tách quyền theo nghiệp vụ; chỉ người được ủy quyền xử lý khoản hoàn cụ thể có thể truy cập phần cần thiết sau khi xác minh và có audit.

**Câu 3.** Một token thẻ do nhà cung cấp thanh toán cấp có mặc nhiên là dữ liệu vô danh và công khai được không?

**Gợi ý:** Không. Token có thể gắn với tài khoản/người dùng và có năng lực thực hiện giao dịch; phải kiểm soát quyền, phạm vi sử dụng và chia sẻ.

**Câu 4.** Hệ thống đã mã hóa DB nhưng log lỗi vẫn chứa ảnh OCR và số căn cước. Đã bảo vệ dữ liệu chưa?

**Gợi ý:** Chưa. Bản sao ở log có thể làm vô hiệu lợi ích của mã hóa lưu trữ. Cần lọc dữ liệu tại nguồn, giới hạn truy cập và kiểm thử đường lỗi.

**Câu 5.** Một tài khoản khai “Tôi là phụ huynh” và có số định danh của trẻ. Điều đó đủ để cho xem hồ sơ trẻ không?

**Gợi ý:** Không. Cần xác minh quyền đại diện theo quy trình phù hợp và kiểm tra quan hệ đó còn hiệu lực; biết định danh không phải bằng chứng quyền truy cập.

**Câu 6.** Khi người giám hộ yêu cầu xóa ảnh giấy tờ sau xác minh, có thể xóa cả hồ sơ thanh toán mà không xem nghĩa vụ lưu giữ không?

**Gợi ý:** Không tự động. Mỗi loại dữ liệu có mục đích và nghĩa vụ giữ khác nhau. Xử lý yêu cầu theo quy định và giải thích phạm vi dữ liệu được xóa hoặc còn phải lưu hợp lệ.

## 18. Ghi nhớ

**Dữ liệu tài chính và định danh chính thức là các nhóm dữ liệu có khả năng gây hậu quả đáng kể khi bị lộ hoặc sử dụng sai mục đích.** Khi liên quan đến trẻ em, cần bảo vệ cả danh tính trẻ, thông tin người đại diện và mối liên kết gia đình. Thiết kế bền vững bắt đầu bằng **không thu dữ liệu không cần thiết**, chỉ giữ kết quả xác minh/token khi đủ, tách quyền và miền dữ liệu, bảo vệ đường truyền/lưu trữ, giảm bản rõ trong API/log, giới hạn chia sẻ, thực hiện quyền của chủ thể và xóa đúng vòng đời. Các biện pháp này biến **Privacy by Design** thành quy trình kỹ thuật và nghiệp vụ có thể kiểm tra, thay vì chỉ là một cam kết trong chính sách quyền riêng tư.
