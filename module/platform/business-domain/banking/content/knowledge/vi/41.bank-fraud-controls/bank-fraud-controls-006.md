# Nhiều cảnh báo cùng liên quan một giao dịch

## 1. Bản chất nghiệp vụ

Một giao dịch ngân hàng có thể đồng thời kích hoạt nhiều cảnh báo gian lận. Ví dụ, lệnh chuyển tiền có người thụ hưởng mới, phát sinh từ thiết bị vừa đăng ký, có giá trị lớn hơn thói quen của khách hàng và xuất hiện sau nhiều giao dịch liên tiếp. Mỗi quy tắc có thể tạo một alert riêng, nhưng các alert đó có thể cùng mô tả một giao dịch duy nhất.

Ngân hàng phải phân biệt ba đối tượng:

- **Giao dịch (transaction):** chỉ thị tài chính của khách hàng, có mã nghiệp vụ, số tiền, tài khoản nguồn, người thụ hưởng và trạng thái ghi sổ.
- **Cảnh báo (alert):** tín hiệu rủi ro do một quy tắc hoặc nguồn giám sát tạo ra. Một giao dịch có thể có nhiều cảnh báo.
- **Hồ sơ xử lý (case):** tập hợp cảnh báo, dữ kiện và quyết định xử lý mà nhân viên kiểm soát gian lận theo dõi.

Nhiều cảnh báo cùng liên quan một giao dịch không có nghĩa là khách hàng đã thực hiện nhiều giao dịch. Số lượng alert không được dùng thay cho số lượng chỉ thị tài chính. Ngân hàng cần liên kết alert với mã giao dịch gốc, tổng hợp bằng chứng, đánh giá rủi ro theo các tín hiệu độc lập và chỉ áp dụng một bộ tác động tài chính cho giao dịch đó.

Đồng thời, không được gộp hai giao dịch hợp lệ thành một chỉ vì chúng cùng tài khoản, cùng số tiền, cùng người thụ hưởng hoặc phát sinh gần nhau. Một lệnh chuyển tiền bị gửi lại là cùng một chỉ thị; hai lệnh được khách xác nhận độc lập có thể cùng trừ tiền trên một tài khoản nếu mỗi lệnh đáp ứng điều kiện số dư, hạn mức và phê duyệt.

Bài này tập trung vào quản lý nhiều cảnh báo cho một giao dịch, cách phân loại tín hiệu trùng/lặp và độc lập, trạng thái kiểm soát trước/sau ghi sổ, khoản giữ tiền, quyết định của nhân viên, bút toán và đối soát. Các ngưỡng điểm và SLA là giả định đào tạo; ngân hàng phải phê duyệt chính sách phù hợp sản phẩm, khẩu vị rủi ro và quy định áp dụng.

## 2. Phân biệt giao dịch, cảnh báo và hồ sơ xử lý

### 2.1. Giao dịch

Một giao dịch chuyển tiền có thể có các thuộc tính:

| Thuộc tính | Ví dụ |
|---|---|
| Mã giao dịch nghiệp vụ | TRF-MP-20270615-0042 |
| Mã khách hàng | CUS-MP-038 |
| Tài khoản nguồn | 100-200-300 |
| Người thụ hưởng | CTY Vận tải Minh Long |
| Tài khoản thụ hưởng | 220-330-440 |
| Số tiền | 45.000.000 VND |
| Kênh | Mobile Banking |
| Thời điểm xác nhận | 15/06/2027 10:14:25 |
| Trạng thái | Chờ kiểm soát gian lận |
| Ngày giá trị dự kiến | 15/06/2027 |

Mã giao dịch nghiệp vụ phải tiếp tục được dùng để tra cứu từ lúc khách xác nhận đến khi giao dịch hoàn tất, bị từ chối hoặc bị đảo. Mã phiên kênh và mã thông điệp có thể khác nhau qua các lần gửi, nhưng không làm thay đổi danh tính của chỉ thị tài chính gốc.

### 2.2. Cảnh báo

Alert là một bản ghi rủi ro. Mỗi alert cần có:

- Mã alert riêng.
- Mã giao dịch liên quan nếu xác định được.
- Mã quy tắc/nguồn phát hiện.
- Thời điểm phát hiện và thời điểm dữ liệu được cập nhật.
- Tín hiệu quan sát được và giá trị tham chiếu.
- Mức độ nghiêm trọng hoặc điểm rủi ro.
- Trạng thái xử lý.
- Liên kết đến bằng chứng và quyết định.

Alert không phải bút toán. Việc tạo thêm alert không được tự động ghi Nợ tài khoản, giữ thêm tiền hoặc trừ thêm hạn mức giao dịch.

### 2.3. Hồ sơ xử lý

Một case có thể liên kết:

- Một giao dịch với nhiều alert.
- Nhiều giao dịch có liên quan trong cùng một chuỗi hành vi.
- Một hoặc nhiều khách hàng/tài khoản nếu có căn cứ nghiệp vụ và quyền truy cập phù hợp.

Case có mã riêng và trạng thái riêng. Việc đóng case không xóa giao dịch hoặc alert nguồn. Nếu case chứa nhiều giao dịch, từng giao dịch vẫn cần quyết định và kết quả tài chính riêng.

### 2.4. Quan hệ một-nhiều

Ví dụ một giao dịch TRF-MP-20270615-0042 tạo ba alert:

| Mã alert | Quy tắc | Tín hiệu |
|---|---|---|
| ALT-1001 | Người thụ hưởng mới | Người nhận chưa từng có giao dịch trước đó với khách |
| ALT-1002 | Thiết bị mới | Thiết bị vừa được đăng ký trước khi chuyển tiền |
| ALT-1003 | Giá trị bất thường | Số tiền cao hơn mức giao dịch thông thường |

Ba alert cùng liên kết mã giao dịch TRF-MP-20270615-0042. Đây là một giao dịch 45 triệu, không phải ba giao dịch 45 triệu.

## 3. Hồ sơ khách hàng và giao dịch mẫu

### 3.1. Hồ sơ khách hàng

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | CUS-MP-038 |
| Tên khách hàng | Nguyễn Minh Phát |
| Phân khúc | Cá nhân |
| Tài khoản thanh toán | 100-200-300 |
| Đồng tiền | VND |
| Trạng thái tài khoản | Hoạt động, được phép ghi Nợ |
| Số dư kế toán trước giao dịch | 120.000.000 |
| Khoản đang giữ cho nghĩa vụ khác | 15.000.000 |
| Số dư khả dụng trước giao dịch | 105.000.000 |
| Hạn mức chuyển trong ngày | 100.000.000 |
| Hạn mức đã sử dụng trước giao dịch | 20.000.000 |
| Hạn mức còn lại | 80.000.000 |
| Người thụ hưởng mới | CTY Vận tải Minh Long |

Ví dụ không có thấu chi và không tính phí chuyển tiền. Khoản giữ 15 triệu thuộc một nghĩa vụ khác, không được sử dụng cho giao dịch đang xét.

### 3.2. Giao dịch cần đánh giá

Ngày 15/06/2027 lúc 10:14, khách xác nhận chuyển 45.000.000 VND đến CTY Vận tải Minh Long:

| Thuộc tính | Giá trị |
|---|---|
| Mã giao dịch | TRF-MP-20270615-0042 |
| Tài khoản nguồn | 100-200-300 |
| Tài khoản nhận | 220-330-440 |
| Số tiền | 45.000.000 VND |
| Kênh | Mobile Banking |
| Người thụ hưởng | Mới đăng ký |
| Thiết bị | Mới đăng ký trong ngày |
| Nội dung | Thanh toán hợp đồng ML-0615 |
| Hạn mức còn lại trước lệnh | 80.000.000 |

Giao dịch nằm trong hạn mức còn lại 80 triệu và số dư khả dụng 105 triệu. Tuy nhiên, các tín hiệu rủi ro có thể khiến ngân hàng yêu cầu xác thực tăng cường hoặc giữ giao dịch để kiểm tra trước khi ghi Nợ.

### 3.3. Ba cảnh báo ban đầu

| Mã alert | Thời điểm | Nội dung | Điểm minh họa |
|---|---|---|---:|
| ALT-1001 | 10:14:25 | Người thụ hưởng mới | 25 |
| ALT-1002 | 10:14:26 | Thiết bị mới | 20 |
| ALT-1003 | 10:14:27 | Số tiền bất thường | 30 |
| **Tổng tín hiệu độc lập** | | | **75** |

Điểm chỉ để minh họa cách tổng hợp rủi ro. Alert không tự chứng minh gian lận. Nhân viên cần xem tín hiệu độc lập, dữ liệu nền, kết quả xác thực và phản hồi khách hàng trước khi quyết định.

## 4. Nhận diện alert cùng giao dịch

### 4.1. Khóa liên kết ưu tiên

Ưu tiên liên kết alert bằng mã giao dịch nghiệp vụ đã được Core Banking hoặc kênh giao dịch cấp. Các trường có thể dùng để xác minh thêm:

- Mã khách hàng và tài khoản nguồn.
- Số tiền và đồng tiền.
- Người thụ hưởng.
- Thời điểm tạo lệnh và ngày giá trị.
- Kênh và mã phiên.
- Mã tham chiếu của hệ thống thanh toán.

Nếu alert không có mã giao dịch, chỉ được ghép bằng các thuộc tính khác khi độ tin cậy đạt chính sách. Nếu có nhiều giao dịch có thể khớp, giữ alert ở trạng thái chưa liên kết và yêu cầu xác minh; không tự chọn giao dịch gần nhất chỉ vì số tiền giống nhau.

### 4.2. Không dùng thuộc tính yếu làm khóa duy nhất

Không kết luận hai alert cùng một giao dịch chỉ vì:

- Cùng khách hàng.
- Cùng tài khoản nguồn.
- Cùng số tiền.
- Cùng người thụ hưởng.
- Cùng ngày hoặc cách nhau vài giây.
- Cùng kênh.

Các trường này là dữ kiện hỗ trợ. Mã giao dịch và quan hệ giữa các lần gửi mới xác định được một chỉ thị gốc.

### 4.3. Phân loại cảnh báo

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Alert trùng do sự kiện gửi lại | Cùng một sự kiện được phát lại hai lần | Giữ một tín hiệu logic, lưu dấu vết các lần nhận |
| Alert khác quy tắc cùng giao dịch | Người nhận mới và thiết bị mới | Liên kết nhiều alert vào một giao dịch/case |
| Alert cập nhật cùng quy tắc | Điểm rủi ro được tính lại khi dữ liệu bổ sung | Cập nhật phiên bản đánh giá, không tạo hành động tài chính lặp |
| Alert liên quan giao dịch khác | Cùng khách có giao dịch thứ hai với mã khác | Giữ giao dịch riêng; có thể liên kết vào case khách hàng |
| Alert không đủ dữ liệu ghép | Thiếu mã giao dịch, nhiều ứng viên | Chờ xác minh, không tự gộp |

### 4.4. Alert trùng và tín hiệu độc lập

Nếu một sự kiện “thiết bị mới” được chuyển đến hệ thống hai lần, hai bản ghi không phải hai bằng chứng độc lập. Hệ thống có thể giữ hai mã alert để kiểm toán, nhưng chỉ tính một tín hiệu thiết bị mới trong đánh giá rủi ro.

Nếu cùng giao dịch có ba tín hiệu độc lập: người thụ hưởng mới, thiết bị mới và giá trị bất thường, cả ba có thể đóng góp vào đánh giá. Việc cộng điểm phải tuân theo chính sách đã phê duyệt, tránh cộng nhiều lần cùng một nguyên nhân.

## 5. Tổng hợp mức rủi ro và quyết định kiểm soát

### 5.1. Ví dụ thang điểm

Thang điểm đào tạo:

| Mức | Điểm | Ý nghĩa | Hành động tham khảo |
|---|---:|---|---|
| Thấp | 0–29 | Tín hiệu yếu, ít dấu hiệu bất thường | Tiếp tục xử lý và giám sát |
| Trung bình | 30–59 | Có một hoặc vài tín hiệu cần xác minh | Xác thực tăng cường hoặc kiểm tra bổ sung |
| Cao | 60–100 | Nhiều tín hiệu độc lập hoặc một tín hiệu nghiêm trọng | Giữ xử lý và chuyển nhân viên kiểm soát |

Ngưỡng này không phải chuẩn chung của ngành. Ngân hàng phải phê duyệt trọng số, ngưỡng, quy tắc chặn cứng và cách xử lý theo từng sản phẩm. Không dùng một điểm số duy nhất để thay thế quy định pháp lý hoặc phê duyệt bắt buộc.

### 5.2. Không cộng điểm lặp

Trong ca mẫu:

- ALT-1001: người thụ hưởng mới, 25 điểm.
- ALT-1002: thiết bị mới, 20 điểm.
- ALT-1003: giá trị bất thường, 30 điểm.
- Tổng điểm minh họa: 75, mức cao.

Nếu hệ thống nhận thêm ALT-1004 chỉ vì sự kiện thiết bị mới bị phát lại, không cộng thêm 20 điểm lần nữa. Alert mới được gắn vào cùng giao dịch và đánh dấu trùng nguồn/tín hiệu.

### 5.3. Quyết định không chỉ dựa vào điểm

Nhân viên cần kiểm tra:

- Khách có xác nhận đã thực hiện giao dịch không.
- Người thụ hưởng có đúng hợp đồng/hóa đơn hoặc quan hệ thương mại không.
- Thiết bị mới có được đăng ký hợp lệ không.
- Xác thực tăng cường có thành công không.
- Có dấu hiệu chiếm quyền tài khoản, lừa đảo hoặc ép buộc không.
- Tài khoản nguồn có bị cảnh báo, phong tỏa hoặc hạn chế không.
- Lệnh đã giữ tiền, đã ghi Nợ hay đã gửi ra hệ thống thanh toán chưa.

Điểm cao là căn cứ đưa giao dịch vào kiểm tra, không tự động là kết luận khách hàng gian lận.

### 5.4. Các quyết định nghiệp vụ

| Quyết định | Điều kiện ví dụ | Tác động |
|---|---|---|
| Cho phép tiếp tục | Xác minh đạt, không còn căn cứ chặn | Giao dịch đi tiếp và ghi sổ một lần |
| Yêu cầu xác thực tăng cường | Cần xác minh thêm chủ tài khoản | Chưa ghi Nợ đến khi xác thực đạt |
| Giữ để kiểm tra | Rủi ro cao, cần nhân viên xem xét | Giữ số tiền/hạn mức theo chính sách |
| Từ chối | Có căn cứ từ chối theo chính sách/quy định | Không ghi Nợ; giải phóng khoản giữ nếu có |
| Hủy theo yêu cầu khách | Khách yêu cầu hủy và giao dịch còn ở trạng thái có thể hủy | Hủy lệnh và giải phóng giữ theo quy tắc |
| Chuyển điều tra sau giao dịch | Giao dịch đã ghi sổ, cảnh báo đến muộn | Mở case, xem xét hạn chế/thu hồi theo căn cứ |

Không dùng trạng thái “đã đóng alert” để suy ra giao dịch được phép ghi sổ. Quyết định giao dịch phải được ghi riêng và có người/căn cứ chịu trách nhiệm.

## 6. Trạng thái giao dịch và trạng thái alert

### 6.1. Trạng thái giao dịch

| Trạng thái | Ý nghĩa tài chính | Xử lý |
|---|---|---|
| Nháp | Khách chưa xác nhận | Chưa giữ tiền, chưa ghi Nợ |
| Đã xác thực | Đã đáp ứng bước xác thực | Chưa chắc đã ghi sổ |
| Chờ kiểm soát | Có cảnh báo cần đánh giá | Có thể giữ tiền theo chính sách |
| Đã giữ tiền | Số tiền được dành cho giao dịch | Số dư khả dụng giảm, số dư kế toán chưa giảm |
| Được phép xử lý | Đã có quyết định cho phép | Chờ ghi sổ |
| Đã ghi Nợ | Tài khoản nguồn đã bị trích | Không ghi Nợ lại |
| Chờ thanh toán ngoài | Đã ghi Nợ/gửi đi, chờ đối tác hoặc hệ thống thanh toán | Tra cứu cùng mã |
| Thành công | Đạt điều kiện hoàn tất theo loại giao dịch | Cập nhật kết quả cuối |
| Bị từ chối | Có quyết định cuối cùng, chưa có hiệu lực tài chính | Giải phóng giữ |
| Đã đảo/hoàn | Có giao dịch đảo hoặc hoàn tham chiếu giao dịch gốc | Ghi nhận bút toán liên kết |
| Chưa rõ kết quả | Chưa đủ bằng chứng về hiệu lực tài chính | Đối soát, không gửi lệnh mới |

### 6.2. Trạng thái alert

| Trạng thái | Ý nghĩa |
|---|---|
| Mới | Alert vừa được tạo |
| Đã liên kết | Đã gắn với giao dịch hoặc case |
| Đang đánh giá | Đang xem xét dữ liệu và bằng chứng |
| Cần thông tin | Chờ xác minh từ khách hàng/đơn vị liên quan |
| Được xác nhận | Tín hiệu có căn cứ và cần hành động |
| Dương tính giả | Đã xác minh không có rủi ro theo tiêu chí |
| Trùng tín hiệu | Cùng một nguyên nhân/sự kiện đã được ghi nhận |
| Đã xử lý | Đã có quyết định và bằng chứng |
| Đã đóng | Hoàn tất xử lý alert, giữ lịch sử |

Một case có thể có ba alert, trong đó hai alert đã xử lý và một alert chờ bổ sung thông tin. Case chỉ đóng khi đáp ứng điều kiện đóng hồ sơ; giao dịch có thể đã thành công, bị từ chối hoặc vẫn đang chờ đối soát tùy kết quả tài chính.

## 7. Tác động đến số dư và hạn mức

### 7.1. Trước khi giữ tiền

Tài khoản mẫu:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư kế toán | 120.000.000 |
| Khoản giữ khác | 15.000.000 |
| Số dư khả dụng | 105.000.000 |
| Hạn mức ngày còn lại | 80.000.000 |
| Giao dịch đang xét | 45.000.000 |

Giao dịch 45 triệu nằm trong số dư khả dụng và hạn mức còn lại. Alert rủi ro không tự thay đổi số dư. Chỉ khi chính sách quyết định giữ tiền thì số dư khả dụng mới giảm.

### 7.2. Khi nhiều alert cùng kích hoạt một khoản giữ

Giả sử ngân hàng quyết định giữ 45 triệu để kiểm tra:

| Chỉ tiêu | Trước giữ | Biến động | Sau giữ |
|---|---:|---:|---:|
| Số dư kế toán | 120.000.000 | 0 | 120.000.000 |
| Khoản giữ khác | 15.000.000 | 0 | 15.000.000 |
| Khoản giữ giao dịch | 0 | +45.000.000 | 45.000.000 |
| Tổng khoản giữ | 15.000.000 | +45.000.000 | 60.000.000 |
| Số dư khả dụng | 105.000.000 | -45.000.000 | 60.000.000 |

Ba alert ALT-1001, ALT-1002 và ALT-1003 cùng liên quan TRF-MP-20270615-0042. Chỉ tạo một khoản giữ 45 triệu cho giao dịch. Không giữ 45 triệu ba lần thành 135 triệu.

### 7.3. Khi được duyệt và ghi Nợ

Sau khi xác minh, nhân viên cho phép giao dịch. Khoản giữ 45 triệu được chuyển thành ghi Nợ:

| Chỉ tiêu | Trước ghi Nợ | Biến động | Sau ghi Nợ |
|---|---:|---:|---:|
| Số dư kế toán | 120.000.000 | -45.000.000 | 75.000.000 |
| Khoản giữ khác | 15.000.000 | 0 | 15.000.000 |
| Khoản giữ giao dịch | 45.000.000 | -45.000.000 | 0 |
| Tổng khoản giữ | 60.000.000 | -45.000.000 | 15.000.000 |
| Số dư khả dụng | 60.000.000 | 0 | 60.000.000 |

Khi ghi Nợ, số dư kế toán giảm 45 triệu và khoản giữ cho chính giao dịch được giải phóng. Số dư khả dụng không giảm thêm lần thứ hai vì số tiền đã bị loại khỏi khả dụng từ lúc giữ.

Hạn mức ngày:

| Chỉ tiêu | Sau khi giữ tiền | Sau khi ghi Nợ |
|---|---:|---:|
| Hạn mức ngày | 100.000.000 | 100.000.000 |
| Hạn mức đã dùng | 20.000.000 | 65.000.000 |
| Hạn mức đang giữ | 45.000.000 | 0 |
| Tổng hạn mức đã dùng và đang giữ | 65.000.000 | 65.000.000 |
| Hạn mức còn lại | 35.000.000 | 35.000.000 |

Khi giao dịch hoàn tất, 45 triệu được chuyển từ phần hạn mức đang giữ sang phần hạn mức đã dùng. Tổng mức sử dụng không thay đổi tại thời điểm ghi sổ.

### 7.4. Khi bị từ chối

Nếu xác minh cho thấy giao dịch không hợp lệ và ngân hàng từ chối trước khi ghi Nợ:

- Số dư kế toán vẫn là 120 triệu.
- Khoản giữ 45 triệu được giải phóng.
- Khoản giữ khác vẫn là 15 triệu.
- Số dư khả dụng trở lại 105 triệu.
- Phần hạn mức đang giữ 45 triệu được trả lại; hạn mức đã dùng trước đó vẫn là 20 triệu.
- Giao dịch có trạng thái bị từ chối; các alert giữ nguyên lịch sử và liên kết quyết định.

Không tạo bút toán hoàn tiền vì chưa có bút toán ghi Nợ. Giải phóng khoản giữ là thay đổi số dư khả dụng, không phải một giao dịch ghi Có mới.

### 7.5. Khi cảnh báo đến sau khi giao dịch đã ghi Nợ

Nếu giao dịch đã ghi Nợ trước khi alert được phát ra:

- Không tạo thêm lệnh ghi Nợ hoặc giữ lại chính số tiền đã trích.
- Ghi nhận case điều tra sau giao dịch.
- Kiểm tra số dư còn lại và các giao dịch liên quan.
- Áp dụng hạn chế tài khoản hoặc biện pháp bảo toàn tiền chỉ khi có căn cứ và thẩm quyền.
- Nếu có giao dịch hoàn/thu hồi, phải có mã giao dịch riêng và tham chiếu lệnh gốc.

Không đảo giao dịch đã ghi sổ chỉ vì có alert. Đảo/hoàn cần kết quả xác minh và căn cứ nghiệp vụ hợp lệ.

## 8. Xử lý nhiều alert cùng một giao dịch

### 8.1. Tạo hồ sơ tổng hợp

Khi nhiều alert liên kết cùng mã giao dịch:

1. Gắn tất cả alert vào một hồ sơ giao dịch hoặc case phù hợp.
2. Giữ nguyên mã alert, quy tắc phát hiện và thời điểm tạo.
3. Nhận diện alert trùng do cùng một sự kiện được gửi lại.
4. Phân biệt tín hiệu độc lập với tín hiệu có quan hệ nguyên nhân.
5. Tính mức rủi ro theo chính sách, không cộng điểm trùng.
6. Xác định trạng thái giao dịch và tác động tài chính hiện tại.
7. Chọn hành động cho giao dịch một lần, ghi rõ người duyệt và lý do.
8. Cập nhật kết quả xử lý cho từng alert và case.

### 8.2. Không tạo nhiều hành động tài chính

Với một giao dịch 45 triệu:

- Ba alert không tạo ba khoản giữ.
- Ba alert không tạo ba lần ghi Nợ.
- Ba alert không tiêu thụ hạn mức ba lần.
- Ba alert không tạo ba phí kiểm soát nếu sản phẩm không quy định.
- Ba alert có thể yêu cầu nhiều bước xác minh, nhưng kết quả phải gắn với một giao dịch gốc.

Nếu một quyết định giữ tiền đã được áp dụng, alert mới cùng giao dịch chỉ cập nhật hồ sơ rủi ro. Không tạo thêm khoản giữ bằng cùng số tiền.

### 8.3. Alert cập nhật sau khi có quyết định

Nếu giao dịch đã được duyệt nhưng một alert đến muộn:

- Kiểm tra alert có thuộc cùng mã giao dịch và cùng phiên bản dữ liệu không.
- Nếu là tín hiệu mới độc lập, đánh giá lại theo chính sách.
- Nếu cần thay đổi quyết định, ghi nhận quyết định mới và căn cứ.
- Không âm thầm ghi đè quyết định cũ.
- Nếu giao dịch đã ghi Nợ, xử lý theo luồng sau giao dịch; không coi như lệnh chưa chạy.

## 9. Phân biệt retry và hai giao dịch hợp lệ

### 9.1. Một lệnh chuyển tiền bị gửi lại

Khách tạo lệnh TRF-MP-20270615-0042 chuyển 45 triệu. Ứng dụng timeout và gửi lại yêu cầu cùng mã nghiệp vụ. Hệ thống giám sát nhận thêm một sự kiện và tạo alert mới.

Đây vẫn là một giao dịch:

- Cùng mã chỉ thị nghiệp vụ.
- Cùng tài khoản nguồn, số tiền và người thụ hưởng theo bản gốc.
- Các mã phiên/thông điệp có thể khác nhau.
- Alert mới được liên kết với giao dịch gốc.
- Nếu giao dịch đã ghi Nợ, trả trạng thái gốc; không ghi Nợ thêm.
- Nếu trạng thái chưa rõ, tra cứu sổ giao dịch và hệ thống thanh toán trước khi gửi lại.

### 9.2. Hai lệnh hợp lệ cùng trừ một tài khoản

Khách hàng xác nhận hai lệnh riêng:

| Thuộc tính | Giao dịch A | Giao dịch B |
|---|---|---|
| Mã giao dịch | TRF-MP-20270615-0042 | TRF-MP-20270615-0043 |
| Số tiền | 20.000.000 | 20.000.000 |
| Tài khoản nguồn | 100-200-300 | 100-200-300 |
| Người thụ hưởng | CTY Vận tải Minh Long | CTY Vận tải Minh Long |
| Nội dung | Hợp đồng ML-A | Hợp đồng ML-B |
| Xác nhận | Riêng | Riêng |

Đây là hai chỉ thị độc lập dù cùng tài khoản và người thụ hưởng. Nếu cả hai được xác thực, được phép và đủ số dư/hạn mức, mỗi lệnh được ghi Nợ một lần. Hệ thống có thể tạo alert velocity cho giao dịch B vì khách thực hiện hai lần gần nhau; alert đó không có nghĩa giao dịch B là retry.

### 9.3. Tính biến động cho hai lệnh độc lập

Giả sử số dư kế toán ban đầu là 120 triệu, khoản giữ khác 15 triệu, số dư khả dụng 105 triệu. Hai giao dịch mỗi giao dịch 20 triệu được cho phép và ghi Nợ:

| Chỉ tiêu | Ban đầu | Sau A | Sau B |
|---|---:|---:|---:|
| Số dư kế toán | 120.000.000 | 100.000.000 | 80.000.000 |
| Khoản giữ khác | 15.000.000 | 15.000.000 | 15.000.000 |
| Số dư khả dụng | 105.000.000 | 85.000.000 | 65.000.000 |
| Hạn mức đã dùng trước đó | 20.000.000 | 40.000.000 | 60.000.000 |
| Hạn mức còn lại | 80.000.000 | 60.000.000 | 40.000.000 |

Mỗi giao dịch có mã riêng và một bút toán ghi Nợ riêng. Nếu A được gửi lại cùng mã, không có lần ghi Nợ thứ ba.

### 9.4. Không deduplicate theo số tiền hoặc alert

Không gộp hai giao dịch chỉ vì:

- Cùng số tiền và cùng người thụ hưởng.
- Cùng tài khoản nguồn.
- Cùng một quy tắc gian lận đã tạo alert.
- Cùng một nhân viên đang xử lý.
- Cùng ngày hoặc gần nhau về thời gian.

Phải kiểm tra mã giao dịch, bằng chứng xác nhận riêng, nội dung chỉ thị, mã tham chiếu thanh toán và bút toán. Một alert velocity có thể bao phủ nhiều giao dịch độc lập; từng giao dịch vẫn phải có quyết định riêng.

## 10. Xử lý theo thời điểm cảnh báo

### 10.1. Cảnh báo trước khi ghi sổ

Nếu alert xuất hiện trước khi ghi Nợ:

- Kiểm tra giao dịch đã xác thực và đủ điều kiện chưa.
- Nếu cần giữ tiền, tạo một khoản giữ gắn với mã giao dịch.
- Không ghi Nợ khi đang chờ quyết định.
- Cho phép nhân viên xem xét bằng chứng và xác minh khách hàng.
- Khi duyệt, chuyển khoản giữ thành ghi Nợ.
- Khi từ chối, giải phóng khoản giữ.

### 10.2. Cảnh báo trong khi giao dịch đang xử lý

Nếu lệnh đã được tiếp nhận nhưng chưa biết đã ghi sổ hay chưa:

- Tra cứu Core Banking và tài khoản nguồn.
- Kiểm tra có khoản giữ hay bút toán Nợ không.
- Nếu chưa ghi Nợ nhưng đã giữ, duy trì khoản giữ theo chính sách.
- Nếu đã ghi Nợ, không giữ hoặc trừ thêm số tiền của cùng giao dịch.
- Nếu chưa rõ kết quả, đưa vào đối soát; không phát hành chỉ thị mới thay thế.

### 10.3. Cảnh báo sau khi ghi sổ

Nếu giao dịch đã ghi Nợ và sau đó xuất hiện nhiều alert:

- Tạo case sau giao dịch.
- Xem xét hành vi và giao dịch tiếp theo của khách hàng.
- Kiểm tra khả năng thu hồi/chặn tiền ở ngân hàng nhận theo quy trình.
- Áp dụng hạn chế tài khoản khi có căn cứ.
- Ghi nhận mọi giao dịch hoàn/đảo bằng mã riêng.
- Thông báo khách hàng theo quy định và chính sách.

Không sửa lịch sử giao dịch thành bị từ chối nếu tiền đã được ghi Nợ. Trạng thái tài chính và kết quả điều tra phải được lưu riêng.

## 11. Quyền phê duyệt và phân công xử lý

### 11.1. Vai trò nghiệp vụ

| Vai trò | Quyền/trách nhiệm |
|---|---|
| Hệ thống giám sát gian lận | Tạo alert, cung cấp quy tắc và dữ kiện phát hiện |
| Nhân viên kiểm soát tuyến đầu | Xem xét alert, xác minh thông tin theo quyền |
| Chuyên viên điều tra gian lận | Phân tích các tín hiệu liên quan, đề xuất quyết định |
| Người phê duyệt | Phê duyệt giữ, từ chối hoặc cho phép theo hạn mức thẩm quyền |
| Vận hành thanh toán | Kiểm tra trạng thái ghi sổ, thanh toán, hoàn/đảo |
| Quản lý quan hệ khách hàng | Hỗ trợ xác minh khách hàng, không tự quyết định bỏ cảnh báo |

Một người tạo alert không được tự ý xóa alert hoặc sửa kết quả điều tra nếu không có quyền. Quyết định giải phóng khoản giữ hoặc cho phép giao dịch cần theo ma trận thẩm quyền.

### 11.2. Phân cấp theo mức rủi ro

Ví dụ chính sách nội bộ:

- Mức thấp: hệ thống cho phép tự động nếu không có quy tắc chặn cứng.
- Mức trung bình: yêu cầu xác thực tăng cường hoặc xác minh bổ sung.
- Mức cao: chuyển nhân viên kiểm soát; giao dịch giữ chờ nếu chính sách cho phép.
- Trường hợp có căn cứ chặn bắt buộc: từ chối/giữ theo quy định và chuyển đúng đơn vị xử lý.

Không để nhân viên tự thay đổi ngưỡng điểm hoặc bỏ qua quy tắc chặn. Mọi ngoại lệ cần người phê duyệt, lý do và thời điểm hiệu lực.

### 11.3. Thông tin phải lưu khi quyết định

- Mã giao dịch và các mã alert liên quan.
- Điểm rủi ro trước/sau khi đánh giá.
- Tín hiệu độc lập và tín hiệu trùng đã loại khỏi tổng hợp.
- Bằng chứng khách hàng cung cấp và kết quả xác minh.
- Trạng thái số dư, khoản giữ và hạn mức tại thời điểm quyết định.
- Quyết định cho phép/giữ/từ chối/điều tra.
- Người đề xuất, người duyệt và thời điểm.
- Lý do và chính sách được áp dụng.
- Bút toán hoặc thao tác số dư phát sinh sau quyết định.

## 12. Bút toán và tác động tài chính

Các bút toán dưới đây là ví dụ giản lược. Tài khoản kế toán thực tế phụ thuộc sản phẩm và hệ thống tài khoản của ngân hàng.

### 12.1. Chỉ tạo alert, chưa giữ tiền

Khi hệ thống tạo ba alert cho giao dịch 45 triệu nhưng chưa có quyết định giữ:

- Không có bút toán Nợ/Có.
- Số dư kế toán vẫn là 120 triệu.
- Khoản giữ vẫn là 15 triệu.
- Số dư khả dụng vẫn là 105 triệu.
- Hạn mức chưa chuyển sang đã dùng nếu giao dịch chưa được ghi sổ.

### 12.2. Giữ tiền một lần cho giao dịch

Khoản giữ thường là một bản ghi kiểm soát số dư, không nhất thiết là bút toán kế toán. Khi giữ 45 triệu:

- Số dư kế toán không đổi.
- Số dư khả dụng giảm 45 triệu.
- Mã giữ liên kết với TRF-MP-20270615-0042.
- Ba alert tham chiếu cùng khoản giữ.

Nếu ngân hàng dùng tài khoản ngoại bảng/ghi nhớ cho khoản giữ, hạch toán theo chính sách riêng; không tự tạo bút toán giảm tiền gửi khách hàng.

### 12.3. Cho phép và ghi Nợ

Khi giao dịch được duyệt và ghi Nợ:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 45.000.000 | |
| Phải trả thanh toán/tiền gửi người thụ hưởng | | 45.000.000 |

Khoản giữ 45 triệu của chính giao dịch được giải phóng khi chuyển thành ghi Nợ. Không giữ lại 45 triệu sau khi đã trích tiền, trừ trường hợp một khoản giữ khác có căn cứ riêng.

### 12.4. Từ chối trước khi ghi Nợ

Nếu giao dịch bị từ chối khi đang giữ tiền:

- Không ghi bút toán hoàn tiền vì chưa có bút toán Nợ.
- Giải phóng khoản giữ 45 triệu.
- Số dư khả dụng trở lại 105 triệu.
- Lưu quyết định từ chối và lý do.

### 12.5. Đảo sau khi đã ghi Nợ

Nếu sau ghi Nợ, giao dịch bị ngân hàng thụ hưởng trả về và có căn cứ hoàn:

| Tài khoản tại ngân hàng | Nợ | Có |
|---|---:|---:|
| Phải thu/tiền nhận hoàn từ hệ thống thanh toán | 45.000.000 | |
| Tiền gửi thanh toán của khách hàng | | 45.000.000 |

Bút toán hoàn có mã riêng, tham chiếu giao dịch gốc. Không xóa bút toán Nợ ban đầu hoặc chuyển lịch sử giao dịch thành “chưa từng phát sinh”.

## 13. Ngoại lệ và cách xử lý

| Tình huống | Xử lý nghiệp vụ | Tác động |
|---|---|---|
| Nhiều alert cùng mã giao dịch | Liên kết vào một giao dịch/case | Một bộ tác động tài chính |
| Cùng sự kiện phát lại nhiều lần | Đánh dấu alert trùng nguồn | Không cộng điểm hoặc giữ tiền lặp |
| Alert khác quy tắc nhưng cùng giao dịch | Tổng hợp các tín hiệu độc lập | Đánh giá chung một giao dịch |
| Alert thiếu mã giao dịch | Ghép theo bằng chứng có độ tin cậy; nếu mơ hồ thì chờ xác minh | Không tự gộp |
| Alert đến sau khi đã duyệt | Đánh giá lại và ghi quyết định mới nếu cần | Không ghi đè lịch sử |
| Alert đến sau khi đã ghi Nợ | Mở case sau giao dịch | Không trừ tiền lần hai |
| Giao dịch đang giữ tiền | Duy trì một khoản giữ gắn mã giao dịch | Giảm khả dụng một lần |
| Giao dịch bị từ chối khi đang giữ | Giải phóng khoản giữ | Khả dụng tăng lại |
| Giao dịch đã ghi Nợ nhưng chưa rõ kết quả ngoài | Đối soát cùng mã thanh toán | Không tự hoàn hoặc ghi Nợ lại |
| Khách phủ nhận giao dịch | Xác minh chủ thể, thiết bị, kênh và chứng từ | Chuyển điều tra theo chính sách |
| Khách xác nhận giao dịch hợp lệ | Lưu bằng chứng và quyết định cho phép | Ghi sổ một lần |
| Hai giao dịch cùng số tiền/người nhận | Kiểm tra hai mã và hai lần xác nhận | Có thể là hai lệnh hợp lệ |
| Retry cùng mã qua kênh khác | Trả trạng thái của giao dịch gốc | Không tạo lần ghi Nợ mới |
| Hai alert yêu cầu hai nhân viên xử lý | Chỉ định một case owner, lưu người tham gia | Tránh quyết định mâu thuẫn |
| Hai nhân viên đưa ra quyết định khác nhau | Dừng hành động tiếp theo, chuyển cấp phê duyệt | Không thực hiện hai lệnh giữ/giải phóng trái ngược |
| Số dư không đủ để giữ toàn bộ | Áp dụng quy tắc sản phẩm; không tự giữ một phần nếu chưa được phép | Ghi rõ số tiền giữ được và nghĩa vụ còn lại |
| Hạn mức bị giữ nhưng giao dịch bị từ chối | Trả lại phần hạn mức đang giữ | Không tăng hạn mức đã dùng |
| Có giao dịch đảo/hoàn | Liên kết mã gốc và mã đảo | Số dư thay đổi theo bút toán hoàn |

## 14. Đối soát cuối ngày

### 14.1. Các nguồn cần đối chiếu

| Nguồn | Nội dung |
|---|---|
| Nhật ký giao dịch | Mã giao dịch, tài khoản, số tiền, thời điểm và trạng thái |
| Kho alert | Mã alert, quy tắc, tín hiệu, điểm và trạng thái |
| Hồ sơ case | Các alert liên kết, bằng chứng, người xử lý và quyết định |
| Sổ tiền gửi | Số dư kế toán, số dư khả dụng, bút toán Nợ/Có |
| Sổ khoản giữ | Mã giữ, số tiền, giao dịch liên quan, trạng thái giải phóng |
| Sổ hạn mức | Đã dùng, đang giữ và phần được trả lại |
| Hệ thống thanh toán | Mã tham chiếu, trạng thái gửi, chấp nhận, từ chối hoặc trả về |
| Nhật ký phê duyệt | Người đề xuất, người duyệt, thời điểm và căn cứ |

### 14.2. Kiểm tra alert và giao dịch

Cuối ngày cần lập các nhóm:

- Giao dịch có nhiều alert đã liên kết.
- Alert chưa liên kết được giao dịch.
- Giao dịch đang chờ kiểm soát.
- Giao dịch đã giữ tiền nhưng chưa có quyết định.
- Giao dịch đã được duyệt nhưng chưa ghi sổ.
- Giao dịch đã ghi Nợ nhưng chờ kết quả thanh toán.
- Giao dịch bị từ chối và đã giải phóng giữ.
- Giao dịch đã đảo/hoàn.
- Case đã đóng nhưng giao dịch còn trạng thái tài chính chưa rõ.

Mỗi alert phải có liên kết hoặc lý do chưa liên kết, người xử lý và trạng thái. Không yêu cầu số alert bằng số giao dịch; một giao dịch có thể có nhiều alert.

### 14.3. Kiểm tra số dư và khoản giữ

\[
\text{Số dư kế toán cuối}
=\text{Số dư đầu}+\text{Tiền vào}-\text{Tiền ra}\pm\text{Điều chỉnh hợp lệ}
\]

\[
\text{Số dư khả dụng}
=\text{Số dư kế toán}-\text{Khoản giữ/phong tỏa hợp lệ}
\]

Với ca mẫu:

- Trước giao dịch: 120 triệu kế toán, giữ 15 triệu, khả dụng 105 triệu.
- Khi giữ giao dịch: kế toán 120 triệu, tổng giữ 60 triệu, khả dụng 60 triệu.
- Khi ghi Nợ: kế toán 75 triệu, giữ còn 15 triệu, khả dụng 60 triệu.
- Khi từ chối trước ghi Nợ và giải phóng: kế toán 120 triệu, giữ còn 15 triệu, khả dụng 105 triệu.

Không trừ khoản giữ 45 triệu thêm lần nữa sau khi nó đã chuyển thành ghi Nợ. Không để khoản giữ tồn tại sau khi giao dịch đã bị từ chối cuối cùng hoặc đã chuyển thành ghi Nợ nếu không có căn cứ giữ riêng.

### 14.4. Kiểm tra số lần ghi Nợ

Đối với từng mã giao dịch:

- Đếm số bút toán ghi Nợ có hiệu lực.
- Kiểm tra tổng tiền ghi Nợ và phí liên quan.
- Liên kết bút toán hoàn/đảo nếu có.
- Đối chiếu số lần gửi từ các kênh với số lần ghi sổ.
- Xác định giao dịch độc lập có mã riêng và xác nhận riêng.

Một giao dịch có nhiều alert hoặc nhiều lần gửi cùng mã không được có nhiều bút toán ghi Nợ cho cùng chỉ thị. Hai giao dịch độc lập có mã khác nhau có thể có hai bút toán ghi Nợ.

### 14.5. Kiểm tra quyết định và alert

Đối chiếu:

- Mỗi quyết định có người đề xuất/người duyệt và căn cứ.
- Mỗi khoản giữ có một giao dịch và một lý do rõ ràng.
- Alert trùng không làm tăng điểm nhiều lần.
- Alert độc lập được đánh giá theo chính sách.
- Case đóng không làm mất lịch sử alert.
- Giao dịch chưa rõ kết quả không bị đóng tài chính chỉ vì case đã được chuyển đơn vị khác.

## 15. Tải cao và yêu cầu độ trễ

Trong thời điểm lương, cuối tháng hoặc chiến dịch thanh toán, một giao dịch có thể kích hoạt nhiều quy tắc gần như đồng thời. Yêu cầu nghiệp vụ:

- Các alert đến từ nhiều nguồn phải được liên kết về cùng mã giao dịch.
- Quy tắc trùng không nhân điểm hoặc nhân số khoản giữ.
- Quyết định giữ/cho phép/từ chối phải áp dụng nhất quán một lần cho giao dịch.
- Số dư khả dụng và hạn mức phải được kiểm tra lại tại thời điểm giữ hoặc ghi Nợ.
- Hai giao dịch độc lập trên cùng tài khoản phải được đánh giá riêng, không dùng chung kết quả xác thực hoặc kết quả quyết định.
- Retry cùng mã từ nhiều kênh không tạo thêm bút toán.
- Trạng thái giao dịch phải được phổ biến tới các kênh trong thời gian đã thỏa thuận.
- Alert chưa liên kết hoặc giao dịch chưa rõ kết quả phải được đưa vào danh sách đối soát.

Có thể đặt mục tiêu tham chiếu p95 dưới 300 ms và p99 dưới 800 ms cho quyết định rủi ro trực tuyến trong điều kiện tải bình thường; trạng thái giữ/cho phép được phản ánh tới kênh trong vòng 3 giây. Đây là giả định SLA đào tạo, không phải chuẩn chung cho mọi ngân hàng. Nếu cần nhân viên kiểm tra, thời gian xử lý thủ công phải có SLA riêng.

Khi không thể trả quyết định trong SLA, giao dịch phải ở trạng thái chờ hoặc chưa rõ kết quả theo chính sách. Không tự động cho qua chỉ vì hết thời gian phản hồi, cũng không tự động từ chối nếu chính sách yêu cầu xác minh. Số dư và khoản giữ phải nhất quán với trạng thái đã ghi nhận.

## 16. Tình huống thực hành

### 16.1. Đề bài

Dựa trên hồ sơ CUS-MP-038:

1. Số dư kế toán tài khoản 100-200-300 là 120.000.000 VND.
2. Có khoản giữ khác 15.000.000 VND; số dư khả dụng 105.000.000 VND.
3. Hạn mức chuyển trong ngày là 100.000.000 VND; đã dùng 20.000.000 VND.
4. Khách xác nhận chuyển 45.000.000 VND đến người thụ hưởng mới.
5. Giao dịch có mã TRF-MP-20270615-0042.
6. Hệ thống tạo ba alert: người thụ hưởng mới 25 điểm, thiết bị mới 20 điểm, giá trị bất thường 30 điểm.
7. Chính sách mẫu yêu cầu giữ giao dịch có tổng điểm từ 60 trở lên để nhân viên kiểm tra.

Yêu cầu:

- Liên kết ba alert với đúng giao dịch.
- Xác định điểm rủi ro và cách xử lý nếu có một alert thiết bị mới bị gửi lặp.
- Tính số dư kế toán và khả dụng khi giữ 45 triệu.
- Tính biến động khi duyệt và ghi Nợ.
- Tính biến động khi từ chối trước ghi Nợ.
- Phân biệt retry cùng mã với hai lệnh riêng 20 triệu có mã và xác nhận khác nhau.
- Nêu bằng chứng cần đối chiếu khi giao dịch timeout hoặc alert đến sau khi ghi sổ.

### 16.2. Hướng dẫn tự đối chiếu

Ba tín hiệu độc lập có tổng điểm minh họa 25 + 20 + 30 = 75, thuộc mức cao. Nếu sự kiện thiết bị mới bị phát lặp, không cộng thêm 20 điểm.

Khi giữ:

- Số dư kế toán vẫn 120 triệu.
- Tổng khoản giữ là 15 + 45 = 60 triệu.
- Số dư khả dụng là 60 triệu.

Khi duyệt và ghi Nợ:

- Số dư kế toán còn 75 triệu.
- Khoản giữ còn 15 triệu.
- Số dư khả dụng vẫn 60 triệu.
- Hạn mức đã dùng tăng từ 20 lên 65 triệu; còn 35 triệu.

Khi từ chối trước ghi Nợ:

- Số dư kế toán vẫn 120 triệu.
- Khoản giữ còn 15 triệu sau khi giải phóng 45 triệu.
- Số dư khả dụng trở lại 105 triệu.
- Hạn mức đã dùng vẫn 20 triệu.

Hai lệnh độc lập 20 triệu có hai mã riêng và xác nhận riêng có thể cùng ghi Nợ nếu hợp lệ. Retry cùng mã chỉ có một hiệu lực ghi Nợ.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| TX-01 | Một giao dịch tạo ba alert khác quy tắc | Ba alert liên kết cùng một mã giao dịch |
| TX-02 | Alert có mã giao dịch gốc | Liên kết chính xác theo mã |
| TX-03 | Alert thiếu mã, có nhiều giao dịch cùng số tiền | Chờ xác minh, không tự ghép |
| TX-04 | Nhiều alert cùng giao dịch | Không coi số alert là số giao dịch |
| AL-01 | Một sự kiện được phát lại tạo alert trùng | Giữ dấu vết nhưng không tính tín hiệu độc lập lần hai |
| AL-02 | Người nhận mới, thiết bị mới, giá trị bất thường | Tổng hợp theo chính sách, không tự kết luận gian lận |
| AL-03 | Alert mới đến sau quyết định | Đánh giá lại có lưu lịch sử, không ghi đè |
| AL-04 | Alert velocity liên quan hai giao dịch khác mã | Giữ từng giao dịch riêng, có thể cùng case |
| SCORE-01 | Ba alert độc lập 25+20+30 | Điểm minh họa 75 |
| SCORE-02 | Alert thiết bị mới bị phát lặp | Không cộng thêm 20 điểm |
| SCORE-03 | Điểm cao nhưng chưa có bằng chứng kết luận | Chuyển kiểm tra theo chính sách, không kết luận gian lận tự động |
| DEC-01 | Điểm cao theo chính sách mẫu | Chuyển nhân viên kiểm soát/giữ giao dịch |
| DEC-02 | Xác minh hợp lệ và được duyệt | Cho phép giao dịch đi tiếp |
| DEC-03 | Từ chối trước ghi Nợ | Không phát sinh bút toán Nợ; giải phóng khoản giữ |
| DEC-04 | Alert đến sau ghi Nợ | Mở case sau giao dịch, không trừ tiền lần hai |
| DEC-05 | Quyết định giữ/giải phóng | Có người duyệt, lý do và thời điểm |
| ST-01 | Chỉ tạo alert, chưa giữ | Số dư kế toán/khả dụng không đổi |
| ST-02 | Giữ 45 triệu một lần | Số dư kế toán 120m, khả dụng 60m |
| ST-03 | Ba alert cùng giao dịch | Chỉ một khoản giữ 45m |
| ST-04 | Duyệt và ghi Nợ 45m | Số dư kế toán 75m, khả dụng 60m |
| ST-05 | Ghi Nợ sau khi đã giữ | Không giảm khả dụng thêm lần hai |
| ST-06 | Từ chối trước ghi Nợ | Số dư kế toán 120m, khả dụng 105m |
| ST-07 | Alert sau khi đã ghi Nợ | Không tạo khoản giữ/ghi Nợ lặp cho chính số tiền đó |
| LIM-01 | Hạn mức ngày 100m, đã dùng 20m | Còn 80m trước giao dịch |
| LIM-02 | Giữ 45m và sau đó duyệt | Chuyển phần hạn mức giữ thành đã dùng; còn 35m |
| LIM-03 | Từ chối trước ghi Nợ | Trả lại 45m hạn mức đang giữ; đã dùng vẫn 20m |
| IDEM-01 | Retry cùng mã giao dịch | Chỉ một hiệu lực ghi Nợ |
| IDEM-02 | Retry cùng mã qua kênh khác | Trả trạng thái giao dịch gốc |
| IDEM-03 | Hai giao dịch khác mã, mỗi lệnh 20m | Xử lý riêng nếu đủ điều kiện |
| IDEM-04 | Cùng tài khoản/người nhận/số tiền nhưng hai xác nhận riêng | Không tự deduplicate |
| IDEM-05 | Một alert velocity liên quan hai giao dịch | Không gộp hai giao dịch thành một |
| LED-01 | Giao dịch được duyệt và ghi Nợ | Ghi Nợ tiền gửi đúng một lần |
| LED-02 | Từ chối khi mới giữ tiền | Không ghi bút toán hoàn tiền |
| LED-03 | Giao dịch đã ghi Nợ bị trả về | Bút toán hoàn/đảo có mã tham chiếu riêng |
| CASE-01 | Một case có nhiều alert | Mỗi alert giữ mã và lịch sử riêng |
| CASE-02 | Một case có nhiều giao dịch | Mỗi giao dịch có quyết định tài chính riêng |
| CASE-03 | Đóng case | Không xóa alert hoặc giao dịch nguồn |
| REC-01 | Đối chiếu alert với giao dịch | Mỗi alert được liên kết hoặc có lý do chưa liên kết |
| REC-02 | Đối chiếu số dư và khoản giữ | Không có khoản giữ trùng hoặc tồn sau khi đã giải phóng |
| REC-03 | Đối chiếu số lần ghi Nợ | Retry cùng mã không có bút toán Nợ thứ hai |
| REC-04 | Hai giao dịch độc lập | Hai mã và hai bút toán riêng được giải thích |
| REC-05 | Alert đến sau khi ghi sổ | Có case sau giao dịch và trạng thái tài chính đúng |
| REC-06 | Giao dịch chưa rõ kết quả | Đưa vào đối soát, không tự kết luận thất bại |
| PERF-01 | Nhiều alert cùng đến cho một giao dịch | Một quyết định tài chính nhất quán |
| PERF-02 | Alert bị phát lặp khi tải cao | Không nhân điểm hoặc nhân khoản giữ |
| PERF-03 | Hai giao dịch độc lập đồng thời | Kiểm tra số dư/hạn mức riêng, không sử dụng trùng tiền |
| PERF-04 | Quyết định rủi ro trực tuyến | Đạt SLA p95/p99 đã thống nhất |
| PERF-05 | Trạng thái giữ/cho phép được cập nhật | Phản ánh tới kênh trong SLA đã thống nhất |

## 18. Kết luận mẫu hồ sơ

Giao dịch TRF-MP-20270615-0042 của khách hàng CUS-MP-038 có số tiền 45 triệu VND và phát sinh ba cảnh báo: người thụ hưởng mới, thiết bị mới và giá trị bất thường. Ba alert được liên kết cùng một mã giao dịch. Theo thang điểm minh họa, ba tín hiệu độc lập có tổng 75 điểm và được chuyển kiểm tra. Nếu alert thiết bị mới bị phát lặp, không cộng điểm lần hai.

Tài khoản có số dư kế toán 120 triệu, khoản giữ khác 15 triệu và số dư khả dụng 105 triệu. Khi giữ giao dịch 45 triệu, số dư kế toán vẫn 120 triệu và khả dụng giảm còn 60 triệu. Khi được duyệt và ghi Nợ, số dư kế toán còn 75 triệu, khoản giữ giao dịch được giải phóng và khả dụng vẫn 60 triệu. Nếu bị từ chối trước ghi Nợ, giải phóng khoản giữ, số dư kế toán vẫn 120 triệu và khả dụng trở lại 105 triệu.

Retry cùng mã TRF-MP-20270615-0042 không tạo lần ghi Nợ thứ hai. Hai lệnh riêng 20 triệu có mã khác và xác nhận độc lập có thể cùng trừ tài khoản nếu đủ số dư, hạn mức và phê duyệt. Alert velocity có thể liên quan cả hai giao dịch nhưng không biến chúng thành một giao dịch.

Hồ sơ chỉ được đóng khi các alert có kết quả xử lý, quyết định được phê duyệt đúng thẩm quyền, khoản giữ và hạn mức được cập nhật đúng, bút toán khớp với trạng thái giao dịch và các kết quả chưa rõ đã được đối soát. Đóng alert không thay thế việc xác nhận hiệu lực tài chính.

## 19. Những điểm cần nhớ

- Một giao dịch có thể tạo nhiều alert; số alert không phải số giao dịch.
- Alert là tín hiệu rủi ro, không phải bút toán và không tự làm thay đổi số dư.
- Liên kết alert bằng mã giao dịch nghiệp vụ; không chỉ dựa vào số tiền, tài khoản hoặc thời điểm.
- Phân biệt alert trùng do sự kiện phát lại với các tín hiệu rủi ro độc lập.
- Không cộng điểm lặp hoặc tạo nhiều khoản giữ cho cùng một giao dịch.
- Điểm rủi ro hỗ trợ quyết định; không tự chứng minh gian lận.
- Giữ tiền làm giảm số dư khả dụng; ghi Nợ làm giảm số dư kế toán.
- Khi chuyển khoản giữ thành ghi Nợ, không trừ khả dụng lần thứ hai.
- Retry cùng mã chỉ có một hiệu lực tài chính; hai lệnh hợp lệ có mã và xác nhận riêng có thể cùng trừ tiền.
- Alert sau ghi sổ cần luồng điều tra sau giao dịch, không tự đảo bút toán.
- Case, alert và giao dịch có trạng thái riêng; đóng case không xóa lịch sử giao dịch.
- Đối soát phải nối alert, case, quyết định, khoản giữ, hạn mức, sổ tiền gửi và hệ thống thanh toán.
