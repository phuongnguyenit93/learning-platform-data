# Risk theo hệ thống

Một tổ chức có thể ghi nhận hàng trăm kịch bản rủi ro trong risk register: truy cập trái phép, cấu hình sai, mất dữ liệu, gián đoạn dịch vụ, thay đổi không được kiểm soát hoặc sự cố từ nhà cung cấp. Khi lãnh đạo muốn biết một hệ thống cụ thể đang đối mặt với những rủi ro nào, hồ sơ riêng lẻ cần được kết nối thành một bức tranh chung. Một ứng dụng có thể có rủi ro về danh tính, dữ liệu, hạ tầng, tích hợp và vận hành; mỗi rủi ro thuộc một nhóm khác nhau nhưng cùng ảnh hưởng đến khả năng hệ thống hỗ trợ mục tiêu kinh doanh.

**Risk theo hệ thống (system-based risk view)** là cách tổ chức nhóm, liên kết và phân tích các kịch bản rủi ro theo hệ thống hoặc nền tảng chịu ảnh hưởng, nhằm hiểu hồ sơ rủi ro tổng thể của hệ thống, các phụ thuộc và mức độ tập trung rủi ro. Cách nhìn này hỗ trợ system owner và risk owner xác định ưu tiên, phát hiện khoảng trống kiểm soát dùng chung, đánh giá tác động dây chuyền và báo cáo rủi ro theo tài sản công nghệ.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Tổng hợp risk theo hệ thống kết nối kết quả nhận diện và đánh giá ở từng kịch bản với bối cảnh kiến trúc, dịch vụ và phụ thuộc. Kết quả giúp tổ chức nhìn thấy nơi rủi ro đang tập trung, phân biệt rủi ro riêng của từng thành phần với rủi ro lan truyền, và đưa ra quyết định xử lý dựa trên phạm vi hệ thống thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích ý nghĩa của việc tổng hợp rủi ro theo hệ thống trong quản trị rủi ro an toàn thông tin.
- Xác định ranh giới hệ thống và các thành phần, dữ liệu, giao diện, môi trường cùng phụ thuộc liên quan.
- Liên kết từng risk record với hệ thống chính, hệ thống bị ảnh hưởng và thành phần hỗ trợ.
- Xây dựng hồ sơ rủi ro hệ thống từ các kịch bản riêng lẻ mà không đếm trùng hoặc làm mất ngữ cảnh.
- Phân tích rủi ro tập trung, phụ thuộc, tương quan và tác động dây chuyền giữa các hệ thống.
- Tổng hợp rủi ro vốn có và rủi ro còn lại theo thang đo nhất quán.
- Xác định vai trò của system owner, risk owner, asset owner và control owner trong việc duy trì hồ sơ.
- Trình bày báo cáo và chỉ số rủi ro theo hệ thống để hỗ trợ ưu tiên, đầu tư và giám sát.

## 1. Risk theo hệ thống là gì?

**Hệ thống (system)** trong bối cảnh này là một tập hợp có ranh giới xác định gồm ứng dụng, hạ tầng, dữ liệu, danh tính, giao diện, cấu hình, con người và quy trình vận hành phối hợp để cung cấp một hoặc nhiều chức năng. Hệ thống có thể là ứng dụng nghiệp vụ, nền tảng dùng chung, hệ thống công nghiệp, dịch vụ đám mây hoặc một giải pháp gồm nhiều thành phần do các đơn vị và nhà cung cấp khác nhau quản lý.

**Risk theo hệ thống** là cách xem xét toàn bộ các kịch bản rủi ro có liên quan đến một hệ thống, bao gồm:

- Rủi ro bắt nguồn trực tiếp từ thành phần của hệ thống.
- Rủi ro ở giao diện hoặc tích hợp với hệ thống khác.
- Rủi ro từ danh tính, dữ liệu, hạ tầng, nhà cung cấp và quy trình vận hành hỗ trợ.
- Rủi ro chung do nhiều hệ thống cùng phụ thuộc một thành phần hoặc kiểm soát.
- Rủi ro dây chuyền khi sự cố ở một hệ thống làm suy giảm dịch vụ hoặc hệ thống khác.

Ví dụ, hệ thống quản lý đơn hàng có thể có rủi ro tài khoản quản trị bị chiếm quyền, cơ sở dữ liệu bị sửa đổi, API gửi trùng giao dịch, dịch vụ định danh ngừng hoạt động và nhà cung cấp đám mây gặp sự cố. Nhìn từng risk record riêng lẻ giúp xử lý từng kịch bản; tổng hợp theo hệ thống giúp system owner hiểu toàn bộ mức phơi nhiễm và các điểm có thể gây ảnh hưởng đồng thời.

### Tổng hợp theo hệ thống không chỉ là lọc danh sách

Lọc risk register theo tên ứng dụng là bước đầu, nhưng chưa đủ. Một hồ sơ hệ thống cần giải thích mối quan hệ giữa các rủi ro, tài sản, kiểm soát, phụ thuộc và mục tiêu dịch vụ. Nó cần trả lời:

- Hệ thống đang có những kịch bản rủi ro trọng yếu nào?
- Rủi ro nào bắt nguồn từ chính hệ thống và rủi ro nào đến từ phụ thuộc bên ngoài?
- Có nhiều rủi ro cùng dựa vào một kiểm soát hoặc một thành phần không?
- Nếu một nguyên nhân chung xảy ra, những kịch bản nào có thể xuất hiện đồng thời?
- Kiểm soát nào bao phủ nhiều rủi ro và kiểm soát nào còn thiếu?
- Mức rủi ro còn lại có phù hợp với mức độ quan trọng và khẩu vị của tổ chức không?

### Đơn vị tổng hợp là hệ thống, không phải một điểm số duy nhất

Một hệ thống có thể có rủi ro rất cao ở một chiều và thấp ở chiều khác. Ví dụ, tính sẵn sàng có thể được bảo vệ tốt nhờ dự phòng, nhưng quyền truy cập đặc quyền vẫn chưa được kiểm soát đầy đủ. Hồ sơ tổng hợp cần giữ được các chiều tác động, mức độ nghiêm trọng và kịch bản riêng; một điểm tổng hợp chỉ được sử dụng khi phương pháp đã định nghĩa rõ và không che khuất rủi ro nghiêm trọng.

## 2. Phân biệt hệ thống, tài sản, dịch vụ và quy trình

Để tổng hợp chính xác, cần thống nhất đơn vị đang được dùng làm khóa nhóm. Các khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| System – Hệ thống | Tập hợp thành phần phối hợp để cung cấp chức năng | Hệ thống quản lý đơn hàng |
| Asset – Tài sản | Thành phần hoặc nguồn lực có giá trị cần bảo vệ | Cơ sở dữ liệu đơn hàng, máy chủ, khóa API |
| Service – Dịch vụ | Kết quả hoặc năng lực được cung cấp cho người dùng hoặc hoạt động | Dịch vụ tiếp nhận và theo dõi đơn hàng |
| Process – Quy trình | Chuỗi hoạt động và quyết định để đạt mục tiêu | Quy trình tiếp nhận, xác nhận và giao đơn |
| Application – Ứng dụng | Phần mềm thực hiện một hoặc nhiều chức năng | Ứng dụng web bán hàng |
| Platform – Nền tảng | Môi trường hoặc năng lực dùng chung cho nhiều ứng dụng | Nền tảng định danh hoặc nền tảng đám mây |

Một dịch vụ có thể phụ thuộc nhiều hệ thống; một hệ thống có thể hỗ trợ nhiều dịch vụ; một tài sản có thể là thành phần của nhiều hệ thống. Vì vậy, không nên mặc định mỗi risk record chỉ có thể liên kết với một tên hệ thống duy nhất.

### Chọn cấp độ hệ thống phù hợp

Tổ chức có thể phân tích theo các cấp:

- **Thành phần:** máy chủ, cơ sở dữ liệu, API, cụm thiết bị hoặc dịch vụ định danh.
- **Ứng dụng hoặc hệ thống:** CRM, ERP, quản lý đơn hàng, hệ thống thanh toán.
- **Nền tảng:** IAM, hạ tầng đám mây, mạng, nền tảng dữ liệu hoặc giám sát.
- **Dịch vụ nghiệp vụ:** thanh toán, chăm sóc khách hàng, xử lý đơn hàng hoặc vận hành sản xuất.

Cấp độ cần đủ cụ thể để gắn owner và kiểm soát, đồng thời đủ rộng để phản ánh phụ thuộc. Nếu phạm vi quá rộng như “toàn bộ CNTT”, báo cáo khó xác định hành động. Nếu quá hẹp đến từng máy ảo mà không có quan hệ với dịch vụ, tổ chức có thể bỏ qua tác động nghiệp vụ.

### Xác định ranh giới và ngoại vi

Mỗi hệ thống cần ghi rõ thành phần nằm trong phạm vi, thành phần dùng chung, giao diện bên ngoài và trách nhiệm của nhà cung cấp. Ranh giới không chỉ dựa trên sơ đồ mạng; cần xét cả luồng dữ liệu, danh tính, quản trị, hỗ trợ từ xa, sao lưu và vận hành.

## 3. Dữ liệu nền cần có cho hồ sơ rủi ro hệ thống

Hồ sơ rủi ro hệ thống cần liên kết risk register với danh mục hệ thống, tài sản, kiến trúc, dịch vụ và kiểm soát. Các trường dưới đây là gợi ý; tổ chức có thể tham chiếu dữ liệu từ CMDB, danh mục ứng dụng hoặc hệ thống GRC.

| Nhóm thông tin | Thuộc tính nên có | Mục đích |
|---|---|---|
| Định danh | System ID, tên, mô tả, phiên bản, trạng thái vòng đời | Nhận diện duy nhất và phân biệt môi trường |
| Mục tiêu | Chức năng, dịch vụ và quy trình được hỗ trợ | Liên kết rủi ro với tác động nghiệp vụ |
| Ownership | System owner, service owner, asset owner, đơn vị vận hành | Xác định trách nhiệm và tuyến báo cáo |
| Phạm vi | Thành phần, môi trường, địa điểm, pháp nhân, người dùng | Xác định giới hạn đánh giá |
| Dữ liệu | Loại dữ liệu, phân loại, nơi lưu, luồng và thời hạn lưu giữ | Đánh giá bí mật, toàn vẹn, quyền riêng tư và nghĩa vụ |
| Kiến trúc | Ứng dụng, hạ tầng, mạng, API, danh tính và cấu hình | Xác định bề mặt tấn công và điểm phụ thuộc |
| Phụ thuộc | Hệ thống dùng chung, nhà cung cấp, kết nối và dịch vụ ngoài | Phân tích tác động dây chuyền và tập trung |
| Trọng yếu | Mức quan trọng, RTO, RPO, thời gian gián đoạn có thể chấp nhận | Hỗ trợ ưu tiên và đánh giá tác động |
| Kiểm soát | Kiểm soát chính, control owner, tần suất và bằng chứng | Xem xét độ bao phủ và hiệu lực |
| Rủi ro | Risk ID, kịch bản, mức vốn có, mức còn lại, trạng thái | Xây dựng hồ sơ rủi ro hệ thống |
| Vòng đời | Ngày triển khai, thay đổi lớn, kế hoạch nâng cấp hoặc ngừng | Kích hoạt rà soát theo thay đổi |

### Dùng mã định danh ổn định

Tên hệ thống có thể thay đổi khi đổi sản phẩm, tái cấu trúc hoặc chuyển nhà cung cấp. System ID ổn định giúp giữ liên kết giữa risk register, CMDB, ticket, kiểm toán và báo cáo qua thời gian. Không nên chỉ liên kết theo tên hiển thị nếu tên có thể trùng hoặc thay đổi.

### Phân biệt môi trường

Sản xuất, thử nghiệm, phát triển và khôi phục thảm họa có thể có cấu hình, dữ liệu và mức phơi nhiễm khác nhau. Cần ghi rõ risk record áp dụng cho môi trường nào. Không nên mặc định kiểm soát ở môi trường sản xuất cũng tồn tại trong môi trường thử nghiệm.

## 4. Liên kết risk record với hệ thống

Mỗi risk record cần có quan hệ rõ với một hoặc nhiều hệ thống. Cách liên kết nên cho biết hệ thống nào là nơi phát sinh kịch bản, hệ thống nào bị ảnh hưởng và thành phần nào đóng vai trò phụ thuộc.

### Các kiểu quan hệ

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Primary system | Hệ thống chính nơi kịch bản được quản lý hoặc phát sinh | CRM có cấu hình phân quyền sai |
| Affected system | Hệ thống chịu tác động từ kịch bản | ERP không nhận được dữ liệu khách hàng đúng |
| Supporting system | Hệ thống hỗ trợ hoặc cung cấp năng lực | IAM cấp danh tính cho CRM |
| Shared dependency | Thành phần dùng chung nhiều hệ thống | Dịch vụ DNS hoặc nền tảng định danh |
| External dependency | Dịch vụ bên ngoài phạm vi kiểm soát trực tiếp | Cổng thanh toán hoặc nhà cung cấp đám mây |
| Interface / integration | Kênh trao đổi dữ liệu hoặc lệnh giữa hệ thống | API đồng bộ đơn hàng |

### Mô hình nhiều-nhiều

Một hệ thống có thể có nhiều risk record; một risk record có thể ảnh hưởng nhiều hệ thống. Mô hình dữ liệu nên hỗ trợ quan hệ nhiều-nhiều và có loại quan hệ, vai trò, phạm vi cùng mức độ ảnh hưởng.

Ví dụ:

```text
Risk R-021: Tài khoản đặc quyền bị chiếm quyền
  ├── Primary system: IAM
  ├── Affected system: CRM
  ├── Affected system: ERP
  └── Affected system: Cloud Console

Risk R-034: API đồng bộ đơn hàng gửi lặp giao dịch
  ├── Primary system: Order Management
  ├── Affected system: Warehouse Management
  └── Affected system: Payment Integration
```

### Tránh gán rủi ro cho mọi hệ thống theo cách giống nhau

Nếu một sự cố IAM ảnh hưởng năm ứng dụng, không nên tạo năm risk record hoàn toàn độc lập nếu chúng cùng một nguyên nhân và cùng cách xử lý. Có thể duy trì một kịch bản gốc tại IAM và liên kết các ứng dụng bị ảnh hưởng. Nếu mỗi ứng dụng có điều kiện, hậu quả hoặc kiểm soát khác nhau đáng kể, có thể tạo kịch bản riêng và liên kết chúng bằng mã nguyên nhân chung.

### Ghi vai trò và mức độ liên quan

Quan hệ cần trả lời hệ thống là nơi phát sinh, nơi bị ảnh hưởng hay phụ thuộc hỗ trợ. Nếu chỉ có một trường “System” không phân biệt vai trò, báo cáo dễ đếm trùng hoặc gán sai ownership. Có thể dùng trường quan hệ hoặc bảng liên kết riêng.

## 5. Phân loại kịch bản rủi ro trong một hệ thống

Để hồ sơ không chỉ tập trung vào lỗ hổng kỹ thuật, cần xem xét các nhóm rủi ro khác nhau theo chức năng và bối cảnh của hệ thống.

| Nhóm rủi ro | Câu hỏi phân tích | Ví dụ |
|---|---|---|
| Danh tính và truy cập | Ai có thể truy cập, quyền có đúng nhu cầu và được thu hồi không? | Tài khoản đặc quyền dùng chung hoặc còn hiệu lực sau nghỉ việc |
| Cấu hình và lỗ hổng | Thành phần có được cấu hình, vá và hỗ trợ đúng không? | Dịch vụ quản trị mở rộng hoặc phần mềm hết hỗ trợ |
| Dữ liệu | Dữ liệu có thể bị lộ, sửa, xóa hoặc lưu sai nơi không? | Bản xuất dữ liệu khách hàng không được bảo vệ |
| Ứng dụng và logic | Chức năng có thể bị lạm dụng hoặc xử lý sai không? | API không chống gửi lặp hoặc thiếu kiểm tra quyền đối tượng |
| Tích hợp | Dữ liệu và lệnh giữa các hệ thống có được xác thực, kiểm tra và đối soát không? | Thông điệp bị sửa hoặc xử lý hai lần |
| Sẵn sàng và phục hồi | Hệ thống có thể gián đoạn hoặc không khôi phục đúng mục tiêu không? | Sao lưu không thể khôi phục hoặc thiếu dự phòng |
| Thay đổi và phát hành | Cấu hình, mã nguồn và thay đổi có được phê duyệt, kiểm thử không? | Thay đổi trực tiếp môi trường sản xuất |
| Vận hành và con người | Quy trình, năng lực và phân công có tạo ra sai sót hoặc lạm dụng không? | Bàn giao ca thiếu thông tin hoặc phụ thuộc một chuyên gia |
| Nhà cung cấp | Dịch vụ bên ngoài có đáp ứng bảo mật và liên tục không? | Nhà cung cấp xử lý dữ liệu không thông báo sự cố đúng hạn |
| Tuân thủ và quyền riêng tư | Hệ thống có đáp ứng nghĩa vụ và mục đích xử lý không? | Lưu dữ liệu quá thời hạn hoặc truy cập sai mục đích |
| An toàn vật lý | Sự cố hệ thống có thể ảnh hưởng đến con người hoặc thiết bị không? | Mất cảnh báo trong hệ thống giám sát công nghiệp |

Danh mục nhóm rủi ro cần phù hợp taxonomy của tổ chức. Một kịch bản có thể thuộc nhiều nhóm, nhưng nên có một phân loại chính để báo cáo nhất quán và các nhãn bổ sung để phân tích.

## 6. Xây dựng hồ sơ rủi ro hệ thống

**System risk profile** là bức tranh tổng hợp về các kịch bản rủi ro, kiểm soát, phụ thuộc, mức rủi ro còn lại và hành động liên quan đến một hệ thống trong phạm vi xác định.

Hồ sơ nên có:

- Định danh, mục tiêu, phạm vi và mức trọng yếu của hệ thống.
- System owner, service owner và các đơn vị vận hành.
- Danh sách thành phần, dữ liệu, giao diện và phụ thuộc.
- Các risk record liên quan cùng quan hệ với hệ thống.
- Mức rủi ro vốn có và còn lại theo cùng phương pháp.
- Kiểm soát dùng chung, control owner và kết quả xác minh.
- Hành động xử lý, action owner, hạn và trạng thái.
- Sự cố, phát hiện, ngoại lệ và thay đổi quan trọng.
- Rủi ro tập trung, phụ thuộc chung và kịch bản dây chuyền.
- Quyết định, mức chấp nhận, ngày rà soát và trigger cập nhật.

### Hồ sơ theo hệ thống và risk register liên kết

Risk register vẫn là nơi quản lý kịch bản rủi ro theo ID và ownership. System risk profile là một góc nhìn được tạo từ các risk record cùng dữ liệu hệ thống. Không nên duy trì hai bộ dữ liệu độc lập cho cùng một rủi ro nếu không có cơ chế đồng bộ; nếu không, mức rủi ro và trạng thái hành động có thể mâu thuẫn.

### Chọn thời điểm chốt dữ liệu

Báo cáo cần ghi thời điểm trích xuất và phạm vi. Risk record có thể thay đổi sau khi đánh giá, xử lý hoặc xảy ra sự cố. Nếu so sánh giữa các kỳ, cần dùng cùng định nghĩa, cùng phạm vi và ghi rõ các hệ thống mới, hệ thống đã ngừng hoặc thay đổi ranh giới.

## 7. Các cách tổng hợp rủi ro theo hệ thống

Không có một phương pháp tổng hợp phù hợp cho mọi quyết định. Có thể kết hợp nhiều cách nhìn thay vì ép tất cả rủi ro thành một điểm.

### Nhóm và phân tích theo kịch bản

Nhóm các risk record theo hệ thống, loại sự kiện, tài sản, mục tiêu và trạng thái. Sau đó phân tích các kịch bản có nguyên nhân chung, hậu quả tương tự hoặc phụ thuộc lẫn nhau. Cách này giữ được ngữ cảnh và phù hợp khi số lượng rủi ro chưa quá lớn.

### Hồ sơ theo mức độ

Trình bày số lượng rủi ro theo mức thấp, trung bình, cao và rất cao; tách rủi ro vốn có và còn lại. Cần kèm danh sách kịch bản trọng yếu để số lượng không che khuất từng trường hợp nghiêm trọng.

### Bản đồ nhiệt hệ thống

Có thể xây dựng bản đồ nhiệt theo nhóm tác động và khả năng xảy ra, hoặc theo loại rủi ro và thành phần. Bản đồ giúp nhận diện cụm rủi ro nhưng phải có thang đo, ngưỡng và cách gán đã được định nghĩa. Không nên dùng màu sắc như một kết luận nếu người xem không biết phương pháp.

### Phân tích phụ thuộc và kịch bản chung

Nhóm các hệ thống cùng phụ thuộc vào một nền tảng, nhà cung cấp, danh tính, mạng hoặc nguồn dữ liệu. Mô phỏng hoặc phân tích kịch bản chung giúp hiểu điều gì xảy ra nếu thành phần đó bị gián đoạn hoặc bị chiếm quyền.

### Tổng hợp định lượng khi có dữ liệu phù hợp

Nếu có dữ liệu và mô hình đáng tin cậy, tổ chức có thể tổng hợp tần suất, tổn thất hoặc phân phối kết quả theo hệ thống. Cần xử lý tương quan, đếm trùng, phạm vi và bất định. Không nên cộng đơn giản các ước tính nếu các kịch bản dùng chung một nguyên nhân hoặc cùng khoản tổn thất.

### Phân tích xu hướng

So sánh mức rủi ro, sự cố, phát hiện, ngoại lệ và hành động qua các kỳ. Xu hướng có thể cho thấy rủi ro tăng do mở rộng phạm vi, thay đổi nhà cung cấp, số lượng người dùng hoặc giảm hiệu lực kiểm soát. Cần tách thay đổi thực chất khỏi thay đổi do cải thiện phát hiện hoặc thay đổi cách ghi nhận.

## 8. Tổng hợp điểm số: nguyên tắc và giới hạn

Việc tổng hợp điểm số cần thận trọng vì risk score thường là thang thứ bậc hoặc thang định tính được quy đổi. Cộng hoặc lấy trung bình các điểm không tự động tạo ra một đại lượng có ý nghĩa.

### Không cộng trực tiếp điểm thứ bậc

Nếu thang điểm 1–5 chỉ biểu thị mức thấp đến rất cao, tổng 4 rủi ro có điểm 5 không có nghĩa rủi ro hệ thống bằng 20. Các điểm có thể không có khoảng cách bằng nhau và không đại diện cho tổn thất tiền tệ.

### Trung bình có thể che khuất rủi ro nghiêm trọng

Một hệ thống có chín rủi ro thấp và một rủi ro rất cao. Điểm trung bình có thể thấp, khiến người đọc bỏ qua kịch bản có hậu quả nghiêm trọng. Nếu dùng trung bình có trọng số, cần giải thích trọng số, lý do và cách bảo đảm rủi ro vượt ngưỡng vẫn được hiển thị riêng.

### Có thể dùng nhiều chỉ số song song

Thay vì một điểm duy nhất, báo cáo có thể trình bày:

- Số lượng rủi ro theo từng mức.
- Số kịch bản vượt khẩu vị hoặc ngưỡng.
- Mức cao nhất và các rủi ro trọng yếu.
- Tỷ lệ rủi ro có kế hoạch xử lý và tỷ lệ hành động quá hạn.
- Mức bao phủ kiểm soát và kết quả xác minh.
- Số lượng phụ thuộc trọng yếu và ngoại lệ đang hiệu lực.
- Tác động tiềm tàng theo các chiều tài chính, vận hành, dữ liệu và an toàn.

### Giữ riêng rủi ro vốn có và rủi ro còn lại

Không nên trộn rủi ro vốn có của một kịch bản với rủi ro còn lại của kịch bản khác trong cùng một chỉ số mà không ghi rõ. System profile cần cho biết mức rủi ro trước kiểm soát và sau kiểm soát, đồng thời ghi trạng thái kiểm soát đã được xác minh hay mới được đề xuất.

### Khi nào có thể dùng chỉ số tổng hợp?

Chỉ số tổng hợp có thể hữu ích nếu tổ chức có phương pháp được phê duyệt, dữ liệu nhất quán, quy tắc xử lý phụ thuộc và hướng dẫn diễn giải. Cần giữ khả năng truy ngược từ chỉ số đến risk record và kịch bản gốc. Điểm tổng hợp không thay thế ngưỡng bắt buộc hoặc quyết định của người có thẩm quyền.

## 9. Phụ thuộc, tương quan và tác động dây chuyền

Rủi ro theo hệ thống cần xem xét quan hệ giữa các thành phần. Một sự cố có thể tạo ra nhiều tác động đồng thời và lan qua ranh giới kỹ thuật hoặc tổ chức.

### Phụ thuộc kỹ thuật

Ứng dụng có thể phụ thuộc vào DNS, mạng, cơ sở dữ liệu, dịch vụ định danh, nền tảng đám mây, khóa mật mã, hệ thống giám sát và sao lưu. Sự cố tại một thành phần dùng chung có thể làm nhiều hệ thống không hoạt động hoặc mất khả năng kiểm soát.

### Phụ thuộc nghiệp vụ

Một hệ thống có thể cung cấp dữ liệu hoặc kết quả cho quy trình khác. Ví dụ, hệ thống đơn hàng cung cấp thông tin cho kho, thanh toán, vận chuyển và chăm sóc khách hàng. Dữ liệu sai ở nguồn có thể lan đến nhiều quy trình ngay cả khi các hệ thống nhận vẫn hoạt động bình thường.

### Phụ thuộc tổ chức và nhà cung cấp

Nhiều hệ thống có thể cùng do một nhóm quản trị, một nhà cung cấp hoặc một trung tâm dữ liệu vận hành. Thiếu nhân sự, mất quyền truy cập quản trị hoặc sự cố nhà cung cấp có thể ảnh hưởng đồng thời đến nhiều dịch vụ.

### Nguyên nhân chung và tương quan

Hai rủi ro có thể có quan hệ vì cùng phụ thuộc một nguyên nhân, chẳng hạn tài khoản đặc quyền trung tâm, một vùng đám mây hoặc một quy trình thay đổi. Nếu giả định chúng độc lập, tổ chức có thể đánh giá thấp khả năng nhiều hệ thống cùng bị ảnh hưởng.

### Bản đồ phụ thuộc

Ví dụ một dịch vụ bán hàng trực tuyến:

```text
Dịch vụ bán hàng
  ├── Order Management
  │    ├── Order Database
  │    └── Order API
  ├── Identity and Access Management
  ├── Cloud Infrastructure
  ├── Payment Gateway (external)
  ├── Warehouse Management
  ├── Customer CRM
  └── Monitoring / Backup
```

Sơ đồ này giúp xác định các đường lan truyền. Nếu IAM ngừng hoạt động, nhân viên có thể không truy cập được nhiều hệ thống; nếu cơ sở dữ liệu đơn hàng sai, kho và thanh toán có thể nhận dữ liệu không chính xác; nếu nền tảng đám mây gặp sự cố vùng, cả ứng dụng và một phần dịch vụ giám sát có thể bị ảnh hưởng.

### Đánh giá tính độc lập của dự phòng

Không nên kết luận hệ thống có dự phòng chỉ vì có hai máy chủ hoặc hai bản sao. Cần kiểm tra chúng có cùng nguồn điện, mạng, danh tính, vùng đám mây, khóa, nhà cung cấp hoặc cấu hình không. Một nguyên nhân chung có thể làm cả chính và dự phòng cùng thất bại.

## 10. Tránh đếm trùng và phân bổ tác động

Khi một risk record liên quan nhiều hệ thống, việc tổng hợp có thể đếm một kịch bản nhiều lần. Cần quy định cách ghi nhận và phân bổ để báo cáo theo hệ thống, dịch vụ và doanh nghiệp không mâu thuẫn.

### Một kịch bản, nhiều hệ thống bị ảnh hưởng

Nếu một tài khoản IAM bị chiếm quyền và ảnh hưởng ba ứng dụng, có thể có một risk record gốc liên kết đến cả ba hệ thống. Khi xem theo hệ thống, mỗi hệ thống hiển thị quan hệ ảnh hưởng nhưng báo cáo cấp doanh nghiệp không được cộng ba lần cùng một tổn thất.

### Nhiều kịch bản, cùng một nguyên nhân

Một lỗ hổng thư viện dùng chung có thể tạo ra kịch bản riêng ở nhiều ứng dụng nếu mức phơi nhiễm, hậu quả hoặc cách xử lý khác nhau. Có thể liên kết chúng với một mã nguyên nhân chung để phân tích tập trung và theo dõi việc khắc phục gốc.

### Phân biệt hệ thống phát sinh và hệ thống chịu ảnh hưởng

Nên có trường primary system hoặc source system để xác định nơi quản lý kịch bản, cùng danh sách affected systems. Nếu báo cáo dùng cùng một risk record trong nhiều system profile, phải phân biệt số lượng rủi ro “liên quan” với số lượng rủi ro “duy nhất”.

### Phân bổ tổn thất khi cần

Nếu tổ chức cần phân bổ tổn thất theo hệ thống hoặc đơn vị, phải có quy tắc rõ: hệ thống chịu chi phí trực tiếp, hệ thống tạo nguyên nhân, dịch vụ bị gián đoạn hoặc đơn vị chịu tác động. Không nên chia đều tổn thất chỉ để tổng các báo cáo khớp nhau. Có thể ghi một khoản tổn thất ở cấp sự kiện chung và tham chiếu trong các hồ sơ hệ thống liên quan.

### Ví dụ quy tắc đếm

| Góc nhìn | Cách đếm phù hợp |
|---|---|
| System profile | Hiển thị risk record nếu hệ thống là primary, affected hoặc supporting theo bộ lọc |
| Risk register cấp tổ chức | Đếm một lần theo Risk ID duy nhất |
| Báo cáo sự cố | Đếm theo incident ID duy nhất và liên kết các risk record liên quan |
| Tổn thất tài chính | Ghi nhận theo sự kiện và quy tắc phân bổ đã thống nhất, tránh cộng trùng |
| Hành động khắc phục chung | Đếm một action ID duy nhất, liên kết đến nhiều hệ thống nếu bao phủ nhiều nơi |

## 11. Tổng hợp kiểm soát theo hệ thống

Hồ sơ rủi ro hệ thống cần cho biết kiểm soát nào bảo vệ hệ thống, kiểm soát nào dùng chung và liệu kiểm soát có bao phủ các kịch bản trọng yếu hay không.

### Lập bản đồ kiểm soát – rủi ro

Liên kết risk record với kiểm soát ngăn ngừa, phát hiện và khắc phục. Ghi control owner, phạm vi, tần suất, tiêu chí, bằng chứng và kết quả kiểm tra. Một kiểm soát có thể hỗ trợ nhiều kịch bản, nhưng không nên giả định rằng nó xử lý mọi rủi ro trong hệ thống.

### Kiểm soát dùng chung

Ví dụ, IAM, quản lý khóa, giám sát tập trung và sao lưu có thể bảo vệ nhiều hệ thống. Nếu kiểm soát dùng chung không hiệu quả, mức rủi ro của nhiều hệ thống có thể tăng cùng lúc. System profile cần thể hiện phụ thuộc này và chỉ ra owner của kiểm soát chung.

### Độ bao phủ không đồng nghĩa hiệu quả

Một hệ thống có thể được liệt kê trong phạm vi chính sách MFA nhưng vẫn có tài khoản dịch vụ, tài khoản khẩn cấp hoặc ứng dụng cũ không được bao phủ. Cần kiểm tra bằng chứng về phạm vi thực tế, ngoại lệ, tài khoản không tương tác và đường truy cập thay thế.

### Phân biệt kiểm soát đã triển khai và dự kiến

Khi báo cáo, cần phân biệt kiểm soát đang hoạt động, đang triển khai, được phê duyệt nhưng chưa thực hiện và mới là đề xuất. Chỉ kiểm soát đã được triển khai và xác minh phù hợp mới được dùng để kết luận mức rủi ro còn lại.

## 12. Ưu tiên hệ thống theo hồ sơ rủi ro

Không nên xếp ưu tiên chỉ dựa trên số lượng risk record. Một hệ thống có ít rủi ro nhưng một kịch bản có thể gây hậu quả nghiêm trọng có thể cần ưu tiên cao hơn hệ thống có nhiều rủi ro nhỏ.

### Các yếu tố ưu tiên

- Mức độ trọng yếu của dịch vụ và quy trình được hỗ trợ.
- Số lượng và mức nghiêm trọng của kịch bản rủi ro còn lại.
- Mức độ nhạy cảm và khối lượng dữ liệu được xử lý.
- Quyền truy cập đặc quyền và mức phơi nhiễm bên ngoài.
- Số lượng hệ thống phụ thuộc và phạm vi lan truyền.
- Mức tập trung vào một nhà cung cấp, nền tảng hoặc nhóm vận hành.
- Tình trạng hỗ trợ, lỗ hổng, thay đổi và ngoại lệ.
- Khả năng khôi phục, RTO/RPO và kết quả kiểm thử.
- Nghĩa vụ pháp lý, hợp đồng và tác động đến con người.
- Hành động quá hạn và hiệu lực của kiểm soát dùng chung.

### Bảng ưu tiên minh họa

| Mức ưu tiên | Dấu hiệu | Hướng quản lý |
|---|---|---|
| Rất cao | Có rủi ro còn lại vượt ngưỡng, tác động nghiêm trọng hoặc phụ thuộc chung có thể làm nhiều dịch vụ thất bại | Chuyển cấp, xác định hành động khẩn cấp và giám sát cấp lãnh đạo |
| Cao | Nhiều kịch bản quan trọng, kiểm soát trọng yếu chưa được xác minh hoặc hệ thống trọng yếu có điểm lỗi đơn | Lập kế hoạch xử lý có owner, nguồn lực và thời hạn ưu tiên |
| Trung bình | Rủi ro nằm trong giới hạn nhưng còn khoảng trống hoặc phụ thuộc cần theo dõi | Xử lý theo kế hoạch và rà soát theo chu kỳ |
| Thấp | Rủi ro còn lại thấp, hệ thống ít trọng yếu và kiểm soát phù hợp | Duy trì kiểm soát, theo dõi thay đổi và đánh giá lại khi có trigger |

Đây là cách phân nhóm minh họa. Tổ chức cần dùng tiêu chí, ngưỡng và thẩm quyền đã phê duyệt. Một nghĩa vụ bắt buộc hoặc nguy cơ đối với con người có thể làm hệ thống cần ưu tiên cao dù số điểm tổng hợp thấp.

## 13. Quy trình tổng hợp risk theo hệ thống

Có thể áp dụng quy trình sau để xây dựng hoặc cập nhật system risk profile.

### Bước 1: Xác định hệ thống và mục tiêu

Chọn hệ thống, System ID, chức năng, dịch vụ và quy trình được hỗ trợ. Ghi system owner, phạm vi, môi trường, trạng thái vòng đời và thời điểm chốt dữ liệu.

### Bước 2: Xác nhận ranh giới và thành phần

Rà soát ứng dụng, dữ liệu, hạ tầng, danh tính, giao diện, thiết bị, nhà cung cấp và hoạt động vận hành. Phân biệt thành phần trong phạm vi với phụ thuộc ngoài phạm vi.

### Bước 3: Thu thập risk record liên quan

Lọc theo System ID, asset ID, service ID, process ID và quan hệ phụ thuộc. Bao gồm các kịch bản có hệ thống là primary, affected hoặc supporting; không chỉ dựa vào trường tên hệ thống.

### Bước 4: Kiểm tra chất lượng và tính duy nhất

Kiểm tra Risk ID, trạng thái, owner, ngày đánh giá, phạm vi, bằng chứng và bản ghi trùng. Xác định một kịch bản xuất hiện ở nhiều hồ sơ do nguyên nhân chung hay thực sự là các kịch bản khác nhau.

### Bước 5: Phân loại và liên kết quan hệ

Gắn nhóm rủi ro, tài sản, thành phần, kiểm soát, primary system, affected system và phụ thuộc. Ghi nguyên nhân chung hoặc incident liên quan nếu có.

### Bước 6: Tổng hợp mức rủi ro

Nhóm theo mức vốn có, mức còn lại, tác động, khả năng, trạng thái xử lý và loại kịch bản. Dùng cùng thang đo, cùng kỳ và cùng định nghĩa. Hiển thị riêng rủi ro vượt ngưỡng.

### Bước 7: Phân tích phụ thuộc và rủi ro tập trung

Xem xét thành phần dùng chung, nhà cung cấp, danh tính, mạng, dữ liệu và kiểm soát. Xây dựng kịch bản chung và đánh giá khả năng nhiều hệ thống bị ảnh hưởng đồng thời.

### Bước 8: Đánh giá độ bao phủ kiểm soát

Liên kết kiểm soát với từng kịch bản; xác định owner, phạm vi, bằng chứng, hiệu lực và khoảng trống. Làm rõ kiểm soát nào dùng chung và hậu quả nếu kiểm soát đó thất bại.

### Bước 9: Xác định ưu tiên và hành động

Ưu tiên theo tác động, mức rủi ro còn lại, trọng yếu dịch vụ, phụ thuộc và khẩu vị. Giao risk owner, action owner, nguồn lực, thời hạn và tiêu chí hoàn thành.

### Bước 10: Xác nhận, báo cáo và cập nhật

System owner và risk owner xác nhận hồ sơ; trình cấp có thẩm quyền nếu vượt ngưỡng; lưu phiên bản, bằng chứng và ngày rà soát. Cập nhật khi có thay đổi, sự cố, phát hiện hoặc hành động hoàn thành.

## 14. Tình huống thực hành: tổng hợp rủi ro hệ thống bán hàng trực tuyến

Một doanh nghiệp vận hành dịch vụ bán hàng trực tuyến. Dịch vụ gồm website, hệ thống quản lý đơn hàng, cơ sở dữ liệu, cổng thanh toán tích hợp, hệ thống kho, CRM và nền tảng định danh. Một số thành phần chạy trên nền tảng đám mây; thanh toán và vận chuyển do nhà cung cấp bên ngoài thực hiện.

### Xác định phạm vi hệ thống

System profile được lập cho hệ thống quản lý đơn hàng (Order Management System – OMS), mã hệ thống OMS-01. OMS tiếp nhận đơn, xác nhận trạng thái, gửi thông tin đến kho và nhận kết quả thanh toán. Nó phụ thuộc vào IAM, cơ sở dữ liệu, nền tảng đám mây, cổng thanh toán và hệ thống kho.

### Các risk record liên quan

| Risk ID | Kịch bản | Quan hệ với OMS | Mức rủi ro còn lại minh họa |
|---|---|---|---|
| R-OMS-01 | Tài khoản quản trị có thể bị chiếm quyền và sửa trạng thái đơn | Primary system | Cao |
| R-OMS-02 | API gửi lặp yêu cầu tạo đơn hoặc trừ tiền | Primary system / integration | Trung bình |
| R-IAM-04 | Dịch vụ định danh dùng chung có thể gián đoạn hoặc bị lạm dụng | Supporting dependency | Cao |
| R-DB-03 | Quyền truy cập cơ sở dữ liệu quá rộng có thể làm lộ hoặc sửa dữ liệu | Supporting component | Cao |
| R-CLD-02 | Sự cố vùng đám mây có thể làm OMS không sẵn sàng | External / infrastructure dependency | Trung bình |
| R-PAY-05 | Phản hồi từ cổng thanh toán không được xác minh đúng | External integration | Cao |

Các mức trong bảng chỉ minh họa cách trình bày. Khi áp dụng thực tế, cần dùng kết quả đánh giá và thang đo đã được tổ chức phê duyệt.

### Nhận diện rủi ro tập trung

R-OMS-01 và R-DB-03 cùng liên quan đến quyền truy cập đặc quyền và khả năng sửa dữ liệu. R-IAM-04 có thể ảnh hưởng cả OMS, CRM và hệ thống kho. R-CLD-02 có thể ảnh hưởng nhiều thành phần cùng vùng triển khai. Các quan hệ này cho thấy một số hành động dùng chung có thể giảm rủi ro cho nhiều hệ thống.

### Bản đồ kiểm soát và hành động

| Khoảng trống | Kiểm soát hoặc hành động | Owner dự kiến | Bằng chứng |
|---|---|---|---|
| Quyền quản trị quá rộng | Quản lý đặc quyền, phê duyệt theo yêu cầu và rà soát định kỳ | Control owner IAM / action owner triển khai | Danh sách tài khoản, nhật ký phiên, biên bản rà soát |
| API có thể xử lý lặp | Khóa idempotency, đối soát trạng thái và kiểm thử lỗi tích hợp | System owner OMS / nhóm API | Kết quả kiểm thử, log giao dịch và báo cáo đối soát |
| Quyền cơ sở dữ liệu rộng | Phân quyền theo vai trò, tách tài khoản ứng dụng và quản trị | Data owner / DBA lead | Ma trận quyền, cấu hình và kết quả kiểm tra |
| Phụ thuộc một vùng đám mây | Kiểm thử khôi phục và xác minh phương án chuyển vùng | Cloud service owner | Biên bản diễn tập, thời gian khôi phục và lỗi tồn tại |
| Phản hồi thanh toán chưa xác minh | Xác thực thông điệp, kiểm tra chữ ký và đối soát độc lập | Payment integration owner | Kết quả kiểm thử, cấu hình và nhật ký |

### Đánh giá hồ sơ hệ thống

System owner OMS nhận thấy rủi ro còn lại cao ở quyền đặc quyền, dữ liệu và tích hợp thanh toán. Rủi ro IAM và nền tảng đám mây cần được xem xét ở cấp nền tảng dùng chung vì ảnh hưởng nhiều hệ thống. Risk owner phối hợp các đơn vị xác định thứ tự hành động, trong đó các kiểm soát dùng chung có thể được ưu tiên vì giảm phơi nhiễm trên nhiều dịch vụ.

Khi báo cáo cấp doanh nghiệp, mỗi Risk ID chỉ được đếm một lần trong tổng số rủi ro duy nhất. System profile của OMS vẫn có thể hiển thị R-IAM-04 và R-CLD-02 là phụ thuộc liên quan, nhưng không được cộng lại tổn thất của cùng một kịch bản khi tổng hợp toàn tổ chức.

## 15. Báo cáo và bảng điều khiển rủi ro theo hệ thống

Báo cáo nên phục vụ các đối tượng khác nhau. System owner cần chi tiết để hành động; lãnh đạo cần biết mức phơi nhiễm, xu hướng, ngoại lệ và quyết định cần đưa ra.

### Nội dung bảng điều khiển

- Danh sách hệ thống theo mức trọng yếu và trạng thái vòng đời.
- Số lượng risk record duy nhất theo hệ thống và vai trò quan hệ.
- Phân bố rủi ro vốn có và rủi ro còn lại.
- Kịch bản vượt khẩu vị hoặc ngưỡng.
- Rủi ro cao chưa có kế hoạch xử lý hoặc owner.
- Hành động quá hạn, bị chặn hoặc chờ xác minh.
- Ngoại lệ đang hiệu lực, sắp hết hạn và quá hạn.
- Kiểm soát trọng yếu chưa được xác minh hoặc có phát hiện.
- Phụ thuộc chung, nhà cung cấp tập trung và điểm lỗi đơn.
- Sự cố, near miss và thay đổi lớn kể từ kỳ báo cáo trước.

### Chỉ số tham khảo

| Chỉ số | Cách hiểu | Lưu ý |
|---|---|---|
| Rủi ro còn lại cao theo hệ thống | Số kịch bản có mức còn lại cao hoặc rất cao | Đếm theo Risk ID duy nhất trong từng góc nhìn |
| Tỷ lệ rủi ro có owner | Risk record có risk owner được xác nhận / tổng risk record thuộc phạm vi | Cần phân biệt owner rủi ro và system owner |
| Tỷ lệ hành động đúng hạn | Hành động đóng đúng hạn / hành động đến hạn trong kỳ | Không chứng minh hiệu quả nếu chưa xác minh kết quả |
| Độ bao phủ kiểm soát | Kịch bản có kiểm soát được liên kết và có bằng chứng / tổng kịch bản thuộc phạm vi | Kiểm tra hiệu lực và phạm vi thực tế |
| Ngoại lệ đang hiệu lực | Số ngoại lệ theo hệ thống, mức rủi ro và ngày hết hạn | Theo dõi ngoại lệ liên quan và rủi ro tích lũy |
| Mức tập trung phụ thuộc | Số hệ thống trọng yếu cùng phụ thuộc một thành phần hoặc nhà cung cấp | Cần đánh giá khả năng ảnh hưởng đồng thời |
| Sự cố lặp lại | Số sự cố hoặc kịch bản tái diễn theo hệ thống | Phân biệt tăng phát hiện với tăng rủi ro thực tế |
| Rà soát đúng hạn | Tỷ lệ system profile được owner xác nhận theo chu kỳ | Bảo đảm dữ liệu còn phù hợp |

### Tránh chỉ số gây hiểu nhầm

Không nên so sánh hệ thống chỉ theo số lượng risk record vì hệ thống lớn hoặc được giám sát tốt có thể ghi nhận nhiều rủi ro hơn. Không nên dùng số sự cố thấp làm bằng chứng duy nhất cho mức an toàn. Cần xem quy mô, độ phức tạp, mức phát hiện, dữ liệu, trọng yếu và chất lượng hồ sơ.

### Trình bày xu hướng có ngữ cảnh

Khi số rủi ro tăng, cần xác định do phạm vi mở rộng, phát hiện mới, thay đổi phân loại, sự cố tăng hay rủi ro thực sự cao hơn. Khi số rủi ro giảm, cần kiểm tra chúng đã được xử lý và xác minh hay chỉ bị đóng hồ sơ hoặc chuyển sang hệ thống khác.

## 16. Vai trò và trách nhiệm

Tổng hợp rủi ro theo hệ thống cần sự phối hợp giữa quản lý hệ thống, quản lý rủi ro, chủ sở hữu tài sản và các nhóm kiểm soát.

| Vai trò | Trách nhiệm |
|---|---|
| System owner | Xác nhận ranh giới, mục tiêu, thành phần, phụ thuộc và hồ sơ rủi ro hệ thống |
| Service / Process owner | Xác nhận tác động nghiệp vụ, mức trọng yếu và dịch vụ phụ thuộc |
| Risk owner | Quản lý từng kịch bản, đánh giá, lựa chọn xử lý, theo dõi và leo thang |
| Asset / Data owner | Xác nhận giá trị, phân loại, mục đích và yêu cầu bảo vệ tài sản |
| Control owner | Duy trì kiểm soát, phạm vi, tần suất và bằng chứng vận hành |
| Action owner | Triển khai hành động cụ thể, báo tiến độ và cung cấp bằng chứng |
| IT / Security architecture | Cung cấp kiến trúc, luồng dữ liệu, phụ thuộc và đánh giá thiết kế kỹ thuật |
| IT / OT operations | Cung cấp cấu hình, nhật ký, thay đổi, khả năng khôi phục và tình trạng vận hành |
| Third-party / Vendor manager | Quản lý phụ thuộc, hợp đồng, bằng chứng và rủi ro nhà cung cấp |
| Risk function / GRC | Duy trì phương pháp, taxonomy, quy tắc tổng hợp và báo cáo danh mục |
| Assurance / Internal audit | Đánh giá độc lập chất lượng hồ sơ, kiểm soát và bằng chứng theo kế hoạch |
| Lãnh đạo / Risk committee | Xem xét rủi ro vượt ngưỡng, ưu tiên nguồn lực và quyết định theo thẩm quyền |

### Phân biệt ownership ở cấp hệ thống và cấp rủi ro

System owner chịu trách nhiệm về hệ thống và môi trường vận hành; risk owner chịu trách nhiệm quản lý một kịch bản rủi ro cụ thể. Một system owner có thể quản lý nhiều risk record nhưng không nhất thiết là risk owner của tất cả. Một risk owner có thể quản lý rủi ro liên quan nhiều hệ thống. Hồ sơ cần giữ cả hai vai trò nếu chúng khác nhau.

### Xử lý rủi ro dùng chung

Với nền tảng dùng chung, cần chỉ định owner cho thành phần hoặc kiểm soát chung, đồng thời xác định risk owner ở các dịch vụ chịu tác động. Nếu không có một owner có quyền trên toàn bộ phụ thuộc, cần cơ chế phối hợp và tuyến leo thang ở cấp kiến trúc hoặc quản trị doanh nghiệp.

## 17. Rà soát và cập nhật hồ sơ rủi ro hệ thống

System risk profile thay đổi khi hệ thống được nâng cấp, di chuyển, tích hợp, mở rộng hoặc ngừng sử dụng. Không nên chờ đến kỳ đánh giá hằng năm nếu có thay đổi trọng yếu.

### Sự kiện kích hoạt rà soát

- Triển khai ứng dụng, thành phần hoặc môi trường mới.
- Thay đổi kiến trúc, luồng dữ liệu, giao diện hoặc quyền truy cập.
- Di chuyển vùng đám mây, trung tâm dữ liệu hoặc nhà cung cấp.
- Thay đổi system owner, service owner hoặc đơn vị vận hành.
- Sự cố nghiêm trọng, near miss, lỗ hổng mới hoặc phát hiện kiểm toán.
- Thay đổi phân loại dữ liệu, nghĩa vụ, hợp đồng hoặc mức trọng yếu.
- Thay đổi kiểm soát, hết hỗ trợ hoặc kết quả kiểm thử khôi phục không đạt.
- Ngoại lệ được cấp mới, gia hạn, thu hồi hoặc hết hạn.

### Rà soát theo chu kỳ

Tần suất nên dựa trên mức trọng yếu, tốc độ thay đổi và mức rủi ro. Hệ thống trọng yếu hoặc có nhiều ngoại lệ cần được rà soát thường xuyên hơn. Việc rà soát cần xác nhận dữ liệu hệ thống, risk record, owner, kiểm soát, phụ thuộc và hành động.

### Quản lý phiên bản và lịch sử

Lưu ngày chốt, người xác nhận, phiên bản kiến trúc, nguồn dữ liệu và thay đổi kể từ kỳ trước. Nếu phạm vi hệ thống thay đổi, cần giải thích vì sao số rủi ro tăng hoặc giảm để tránh so sánh sai giữa các kỳ.

### Hệ thống ngừng sử dụng

Khi hệ thống ngừng, không nên tự động xóa hồ sơ rủi ro. Cần xác minh dữ liệu, bản sao, tài khoản, khóa, kết nối, nhật ký và nghĩa vụ còn tồn tại. Rủi ro của quá trình ngừng và hệ thống thay thế cần được quản lý cho đến khi các điều kiện kết thúc được xác minh.

## 18. Những sai lầm thường gặp

**Chỉ lọc risk register theo tên ứng dụng.** Cách này bỏ sót rủi ro từ IAM, hạ tầng, nhà cung cấp hoặc hệ thống hỗ trợ. Cần liên kết theo System ID, tài sản, dịch vụ và phụ thuộc.

**Coi một hệ thống là một tài sản duy nhất.** Hệ thống có nhiều thành phần, dữ liệu và giao diện với rủi ro khác nhau. Cần xác định ranh giới và thành phần đủ chi tiết.

**Gán mọi rủi ro liên quan cho một owner.** System owner và risk owner có trách nhiệm khác nhau. Cần ghi rõ ai quản lý hệ thống và ai quản lý từng kịch bản.

**Đếm một rủi ro nhiều lần khi ảnh hưởng nhiều hệ thống.** Cần dùng Risk ID duy nhất, phân biệt primary system và affected system, đồng thời quy định cách tổng hợp ở cấp hệ thống và cấp doanh nghiệp.

**Cộng hoặc lấy trung bình điểm rủi ro một cách máy móc.** Điểm định tính không nhất thiết là đại lượng cộng được. Cần hiển thị phân bố, rủi ro vượt ngưỡng và kịch bản trọng yếu.

**Bỏ qua phụ thuộc chung.** Nhiều hệ thống có thể cùng dựa vào IAM, DNS, nhà cung cấp hoặc vùng đám mây. Cần phân tích nguyên nhân chung và khả năng ảnh hưởng đồng thời.

**Giả định kiểm soát dùng chung bao phủ mọi hệ thống.** Phạm vi thực tế có thể thiếu tài khoản dịch vụ, môi trường thử nghiệm hoặc tích hợp cũ. Cần xác minh bằng chứng theo từng hệ thống.

**Trộn rủi ro vốn có và còn lại.** So sánh không nhất quán làm sai bức tranh tổng hợp. Cần ghi rõ trạng thái kiểm soát và thời điểm đánh giá.

**Xếp hạng theo số lượng rủi ro.** Hệ thống lớn hoặc được giám sát tốt có thể có nhiều bản ghi hơn. Cần xét mức độ nghiêm trọng, trọng yếu, phụ thuộc và chất lượng phát hiện.

**Không cập nhật khi hệ thống thay đổi.** Sơ đồ cũ và owner cũ làm báo cáo mất giá trị. Cần gắn rà soát với quản lý thay đổi, sự cố và vòng đời tài sản.

**Duy trì system profile tách rời risk register.** Hai nguồn dữ liệu dễ mâu thuẫn. Nên tạo góc nhìn tổng hợp từ bản ghi chuẩn và giữ liên kết truy xuất.

## 19. Câu hỏi tự kiểm tra

1. Risk theo hệ thống là gì và khác việc lọc risk register theo tên ứng dụng như thế nào?
2. Phân biệt system, asset, service và process bằng một ví dụ trong hệ thống bán hàng.
3. Vì sao một risk record có thể liên quan nhiều hệ thống?
4. Những trường thông tin nào cần có để xây dựng system risk profile?
5. Phân biệt primary system, affected system và supporting system.
6. Vì sao không nên cộng trực tiếp hoặc lấy trung bình các điểm rủi ro định tính?
7. Một sự cố IAM có thể tạo ra rủi ro dây chuyền như thế nào đối với nhiều ứng dụng?
8. Làm thế nào để tránh đếm trùng khi một kịch bản ảnh hưởng nhiều hệ thống?
9. Vì sao kiểm soát dùng chung cần được đánh giá cả phạm vi và hiệu lực?
10. Những thay đổi nào cần kích hoạt cập nhật hồ sơ rủi ro hệ thống?
11. Hãy đề xuất các chỉ số phù hợp để báo cáo rủi ro của một nền tảng dùng chung.
12. Phân biệt trách nhiệm của system owner và risk owner trong một system risk profile.

## Kết luận

Risk theo hệ thống giúp tổ chức nhìn thấy toàn bộ các kịch bản rủi ro gắn với một hệ thống, từ thành phần bên trong đến giao diện, nền tảng dùng chung và nhà cung cấp phụ thuộc. Một hồ sơ có giá trị cần xác định ranh giới, mục tiêu, owner, tài sản, dữ liệu, risk record, kiểm soát và quan hệ giữa các hệ thống. Khi tổng hợp, tổ chức phải giữ nguyên ngữ cảnh từng kịch bản, phân biệt rủi ro vốn có với rủi ro còn lại, phân tích nguyên nhân chung và tránh đếm trùng. System risk profile được liên kết với risk register và cập nhật theo thay đổi sẽ giúp system owner, risk owner và lãnh đạo ưu tiên hành động, quản lý rủi ro tập trung và giải trình quyết định dựa trên bằng chứng.
