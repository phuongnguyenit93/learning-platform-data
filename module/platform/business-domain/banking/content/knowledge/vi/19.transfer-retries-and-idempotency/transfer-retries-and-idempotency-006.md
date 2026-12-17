# Cùng số tiền và người nhận nhưng khác ý định thanh toán

Hai lệnh chuyển có cùng tài khoản nguồn, cùng người nhận, cùng số tiền và được tạo gần nhau chưa chắc là một lệnh bị gửi lặp. Khách hàng có thể đang thanh toán hai hóa đơn khác nhau, hai kỳ nghĩa vụ khác nhau hoặc hai khoản phải trả độc lập có giá trị bằng nhau. Ngược lại, một lệnh duy nhất có thể được gửi lại nhiều lần do timeout, người dùng bấm lại hoặc kênh tự retry. Ngân hàng phải phân biệt dựa trên ý định/chỉ thị thanh toán và mã định danh của lệnh, không chỉ dựa trên việc các trường dữ liệu giống nhau.

Một lần gửi lại cùng chỉ thị chỉ được tạo một lần giữ tiền, một lần ghi Nợ, một lần ghi Có/đưa vào thanh toán và một lần thu phí theo quy tắc. Hai chỉ thị độc lập phải được xử lý như hai giao dịch riêng nếu cả hai được khách hàng ủy quyền và đáp ứng số dư, hạn mức, xác thực, phê duyệt. Điều này vẫn đúng khi số tiền và người nhận giống hệt nhau.

Bài này tập trung vào phân tích nghiệp vụ khi cùng số tiền và người nhận nhưng có thể tồn tại nhiều ý định thanh toán khác nhau. Cần dùng hồ sơ nghĩa vụ, hóa đơn, hợp đồng, kỳ thanh toán, chỉ thị của khách hàng, mã giao dịch và biến động số dư để xác định bản chất. Không tự kết luận một giao dịch là trùng chỉ vì các thuộc tính bề mặt giống nhau; cũng không coi hai mã khác nhau là bằng chứng đầy đủ rằng khách hàng đã chủ ý thanh toán hai lần.

## 1. Bản chất của ý định thanh toán

### 1.1. Giao dịch thanh toán gắn với một nghĩa vụ hoặc mục đích

Một lệnh chuyển tiền thường được lập để thực hiện một mục đích cụ thể: thanh toán hóa đơn, trả tiền hàng, trả nợ, nộp học phí, thanh toán phí dịch vụ, chuyển tiền hỗ trợ hoặc chuyển tiền giữa các tài khoản của chính khách hàng. Ý định thanh toán trả lời các câu hỏi:

- Khách hàng muốn thực hiện nghĩa vụ nào hoặc mục đích nào?
- Người hưởng được chọn để nhận khoản tiền đó là ai?
- Số tiền và loại tiền nào được ủy quyền?
- Khoản thanh toán thuộc kỳ, hóa đơn, hợp đồng, đơn hàng hoặc lần trả nào?
- Khách hàng đã xác nhận một lần hay nhiều lần cho các chỉ thị độc lập?
- Nếu lệnh chưa rõ kết quả, khách hàng muốn tra cứu lệnh cũ hay thực sự lập một khoản thanh toán mới?

Hai khoản nghĩa vụ độc lập có thể cùng người hưởng và cùng số tiền. Ví dụ một doanh nghiệp có hai hóa đơn dịch vụ, mỗi hóa đơn 5.000.000 VND, cùng phải trả cho một nhà cung cấp trong cùng ngày. Hai lệnh thanh toán có cùng số tiền và tài khoản nhận nhưng khác mã hóa đơn, do đó có thể là hai ý định riêng.

Ngược lại, một hóa đơn 5.000.000 VND có thể bị gửi lệnh hai lần do người dùng không nhận được phản hồi. Nếu cùng một chỉ thị bị retry, ngân hàng phải nhận diện đó là cùng ý định dù số lần gửi yêu cầu là nhiều.

### 1.2. Không đồng nhất dữ liệu không có nghĩa là ý định khác nhau

Một lần retry có thể có một số trường kỹ thuật khác nhau như thời điểm gửi, mã attempt, số lần thử hoặc kênh truyền, trong khi vẫn tham chiếu cùng chỉ thị gốc. Ví dụ ứng dụng gửi lần đầu lúc 10:00, timeout, sau đó gửi lại lúc 10:01 với cùng mã yêu cầu và cùng nội dung. Hai bản tin không phải hai lệnh thanh toán.

Ngược lại, hai chỉ thị độc lập có thể giống toàn bộ trường hiển thị: cùng tài khoản nguồn, tài khoản đích, số tiền, loại tiền, nội dung chung và cùng ngày. Nếu khách hàng xác nhận hai nghĩa vụ riêng, chúng vẫn là hai giao dịch. Cần có dữ liệu phân biệt ở cấp chỉ thị hoặc chứng từ, không thể dựa vào khác biệt số tiền/thời gian để nhận diện.

### 1.3. Bốn khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Ý định/nghĩa vụ thanh toán | Khoản khách hàng thực sự muốn thanh toán | Hóa đơn INV-101 của tháng 6 |
| Chỉ thị thanh toán | Lệnh khách hàng đã tạo và xác nhận để thực hiện ý định đó | Chuyển 5.000.000 VND tới tài khoản nhà cung cấp |
| Lần gửi/thử (attempt) | Một lần kênh truyền hoặc gửi lại chỉ thị | Lần gửi đầu và retry sau timeout |
| Giao dịch hạch toán/thanh toán | Giao dịch ngân hàng thực sự ghi Nợ và xử lý thanh toán | Một lần ghi Nợ nguồn và một lần ghi Có/clearing |

Một chỉ thị có thể có nhiều attempt nhưng chỉ tạo một giao dịch thanh toán thành công. Một khách hàng có thể có nhiều chỉ thị độc lập cùng số tiền và người hưởng; mỗi chỉ thị có thể tạo một giao dịch riêng.

## 2. Dữ liệu để phân biệt hai ý định độc lập

### 2.1. Mã định danh của chỉ thị

Mỗi chỉ thị thanh toán cần có mã duy nhất, ổn định trong suốt vòng đời xử lý. Mã này được dùng để nhận diện retry. Nếu khách hàng thực sự lập một lệnh độc lập khác, ngân hàng cấp mã chỉ thị mới.

Mã chỉ thị không nên được tạo lại mỗi lần ứng dụng gửi request. Kênh phải giữ cùng mã khi thử lại do timeout hoặc mất phản hồi. Ngân hàng cần lưu phạm vi duy nhất của mã, chẳng hạn theo khách hàng/kênh hoặc theo tổ chức khởi tạo, để không nhầm hai khách hàng dùng cùng một chuỗi mã.

### 2.2. Mã nghĩa vụ/chứng từ

Ngoài mã chỉ thị, có thể cần mã nghĩa vụ để xác định khoản phải trả mà lệnh thanh toán đang thực hiện:

- Mã hóa đơn và kỳ hóa đơn.
- Mã hợp đồng, phụ lục hoặc đợt thanh toán.
- Mã đơn hàng, phiếu giao hàng hoặc hồ sơ dịch vụ.
- Mã khoản vay, kỳ trả nợ hoặc lịch thu nợ.
- Mã học viên/kỳ học/phần học phí.
- Mã hồ sơ viện phí hoặc yêu cầu hoàn trả.
- Mã kỳ định kỳ, mã dòng trong lô hoặc mã yêu cầu của doanh nghiệp.

Hai lệnh có thể cùng người hưởng và số tiền nhưng khác mã nghĩa vụ. Đây là bằng chứng quan trọng để xác định ý định riêng, tuy nhiên ngân hàng vẫn cần kiểm tra chỉ thị và xác thực của khách hàng. Một mã hóa đơn khác nhau do lỗi nhập liệu không tự động chứng minh có hai nghĩa vụ thực tế.

### 2.3. Thông tin nội dung thanh toán

Nội dung chuyển tiền có thể mô tả mục đích, kỳ, hóa đơn hoặc mã khách hàng. Nội dung tự do hữu ích cho đối soát nhưng không phải lúc nào cũng đáng tin cậy: khách hàng có thể bỏ trống, nhập sai hoặc dùng cùng nội dung cho nhiều khoản thanh toán.

Ngân hàng nên ưu tiên trường tham chiếu có cấu trúc khi sản phẩm hỗ trợ, ví dụ `invoice_id`, `installment_id`, `billing_period`, `contract_id` hoặc `schedule_period`. Nội dung tự do chỉ là dữ liệu bổ trợ, không nên dùng một mình để quyết định chặn/gộp hai giao dịch.

### 2.4. Bằng chứng khách hàng đã xác nhận

Để chứng minh hai lệnh là hai ý định riêng, cần lưu bằng chứng cho từng chỉ thị:

- Mã chỉ thị và thời điểm tạo.
- Người lập lệnh, tài khoản nguồn và kênh.
- Người hưởng, số tiền, loại tiền và mục đích.
- Mã hóa đơn/nghĩa vụ hoặc kỳ thanh toán nếu có.
- Kết quả xác thực và thời điểm khách hàng xác nhận.
- Người phê duyệt, cấp phê duyệt và nội dung được duyệt nếu là tài khoản doanh nghiệp.
- Lịch sử sửa đổi trước khi lệnh được gửi đi.

Hai lệnh được tạo riêng nhưng chỉ một lần xác thực không nhất thiết là hai chỉ thị hợp lệ nếu chính sách yêu cầu xác thực riêng cho từng lệnh. Ngược lại, một lệnh theo lô có thể được xác thực một lần ở cấp file nhưng vẫn chứa nhiều dòng nghĩa vụ độc lập nếu thỏa thuận cho phép.

### 2.5. Các thuộc tính không đủ để kết luận trùng

Các thuộc tính sau có thể giúp phát hiện bất thường nhưng không đủ để kết luận hai lệnh là cùng ý định:

- Cùng tài khoản nguồn.
- Cùng tài khoản hoặc tên người hưởng.
- Cùng số tiền và loại tiền.
- Cùng nội dung chuyển tiền.
- Cùng ngày hoặc cách nhau vài giây/phút.
- Cùng kênh hoặc thiết bị.
- Cùng mã hóa đơn nếu hóa đơn cho phép thanh toán nhiều đợt hoặc trả một phần.

Không nên đặt quy tắc “cùng số tiền + cùng người nhận trong 5 phút = giao dịch trùng” rồi tự động xóa một lệnh. Quy tắc như vậy có thể làm mất khoản thanh toán độc lập. Có thể dùng điều kiện tương tự để phát cảnh báo yêu cầu khách hàng xác nhận, nhưng quyết định cuối phải dựa trên mã chỉ thị, nghĩa vụ và trạng thái giao dịch.

## 3. Nhận diện retry của cùng một chỉ thị

### 3.1. Dấu hiệu của retry

Một yêu cầu thường là retry khi:

- Giữ nguyên mã chỉ thị/idempotency key.
- Giữ nguyên tài khoản nguồn, người hưởng, số tiền, loại tiền và nội dung có tính quyết định.
- Được gửi lại do timeout, mất kết nối, lỗi phản hồi hoặc thao tác thử lại trên cùng phiên.
- Không có xác nhận mới thể hiện khách hàng muốn thực hiện một nghĩa vụ độc lập.
- Giao dịch gốc đang xử lý, đã hoàn tất hoặc có trạng thái chưa rõ kết quả.

Khi nhận retry, ngân hàng tra cứu chỉ thị gốc và trả trạng thái hiện tại. Nếu lệnh đã hoàn tất, trả mã tham chiếu giao dịch gốc. Nếu đang chờ, trả trạng thái chờ. Nếu chưa từng được tiếp nhận và chưa có giao dịch, có thể tiếp tục xử lý cùng mã theo quy tắc.

### 3.2. Cùng mã nhưng nội dung thay đổi

Nếu cùng mã chỉ thị nhưng số tiền, tài khoản nguồn, người hưởng, loại tiền hoặc mục đích trọng yếu thay đổi, đây là xung đột. Ngân hàng không được âm thầm cập nhật giao dịch gốc bằng dữ liệu mới.

Trước khi gửi đi, một số trường có thể được sửa theo quy trình và phải xác thực/phê duyệt lại. Sau khi giao dịch đã được gửi hoặc ghi sổ, thay đổi trọng yếu thường cần một nghiệp vụ amendment/cancel/recall hoặc chỉ thị mới. Hệ thống cần trả lỗi xung đột rõ ràng và giữ bản gốc.

### 3.3. Retry sau timeout không phải chỉ thị mới

Timeout chỉ cho biết kênh chưa nhận được phản hồi trong thời gian chờ; không chứng minh lệnh chưa được xử lý. Nếu ứng dụng tạo mã mới mỗi lần người dùng bấm “thử lại”, ngân hàng có thể hiểu nhầm thành lệnh mới và ghi Nợ hai lần.

Do đó, thao tác “kiểm tra trạng thái” hoặc “gửi lại” phải giữ mã chỉ thị gốc. Nếu người dùng muốn chuyển thêm một khoản độc lập, giao diện phải tạo một chỉ thị mới và yêu cầu khách hàng xác nhận ý định mới.

### 3.4. Cùng lệnh được gửi qua hai kênh

Khách hàng có thể lập lệnh trên ứng dụng, sau đó gọi tổng đài hoặc tới quầy vì chưa thấy kết quả. Nhân viên không được lập lệnh mới ngay khi khách hàng nói “chưa thấy tiền”. Trước hết phải tra cứu theo tài khoản, người hưởng, số tiền, thời gian và tham chiếu để xác định lệnh đang tồn tại.

Nếu khách hàng muốn lập một khoản chuyển độc lập thứ hai, nhân viên phải xác nhận rõ mục đích/nghĩa vụ khác hoặc xác nhận chủ ý thanh toán thêm, giải thích rủi ro nếu lệnh trước có thể đã hoàn tất và lưu bằng chứng theo quy trình. Nếu chưa rõ trạng thái lệnh trước, cần tra soát trước khi tạo lệnh mới, trừ trường hợp khách hàng có chỉ thị mới rõ ràng và ngân hàng có quy tắc xử lý rủi ro phù hợp.

## 4. Nhận diện hai ý định thanh toán độc lập

### 4.1. Hai hóa đơn khác nhau cùng số tiền

Doanh nghiệp có thể nhận hai hóa đơn 5.000.000 VND từ cùng nhà cung cấp, ví dụ hóa đơn phí bảo trì và hóa đơn thuê thiết bị. Hai hóa đơn có mã, ngày, nội dung hoặc kỳ dịch vụ khác nhau. Nếu doanh nghiệp lập và phê duyệt hai chỉ thị riêng, ngân hàng xử lý hai giao dịch riêng.

Việc người hưởng, số tiền và ngày thanh toán giống nhau không biến hai hóa đơn thành một. Mỗi lệnh phải có mã chỉ thị, tham chiếu hóa đơn, trạng thái và bút toán riêng.

### 4.2. Hai kỳ nghĩa vụ khác nhau

Khách hàng có thể thanh toán phí thuê văn phòng tháng 6 và tháng 7 trong cùng ngày, mỗi kỳ 12.000.000 VND. Cùng người hưởng và cùng số tiền nhưng hai kỳ nghĩa vụ độc lập. Dữ liệu kỳ thanh toán và chứng từ giúp xác định hai ý định.

Với lệnh định kỳ, mã kỳ (ví dụ `schedule_id + period`) là dấu hiệu quan trọng. Retry cùng mã kỳ là một lần thực hiện bị gửi lại; kỳ tháng sau là giao dịch mới, dù số tiền và người hưởng không thay đổi.

### 4.3. Hai đợt thanh toán theo hợp đồng

Một hợp đồng có thể quy định thanh toán nhiều đợt bằng nhau: đợt 1 khi ký, đợt 2 khi giao hàng, đợt 3 khi nghiệm thu. Mỗi đợt là nghĩa vụ riêng nếu hợp đồng và hồ sơ xác định được mốc phát sinh. Không gộp các đợt chỉ vì số tiền giống nhau.

Nếu hợp đồng chỉ có một nghĩa vụ nhưng khách hàng muốn chia thành hai lần chuyển, cần phân biệt hai lần thực hiện một nghĩa vụ với hai nghĩa vụ riêng. Cả hai có thể là hai giao dịch hạch toán, nhưng tham chiếu nghĩa vụ có thể giống nhau và tổng số đã trả không được vượt số phải trả nếu không có căn cứ.

### 4.4. Một hóa đơn thanh toán nhiều phần

Một hóa đơn có thể được trả một phần theo thỏa thuận. Hai lần chuyển 5.000.000 VND cùng người hưởng trong hai ngày khác nhau có thể là hai phần thanh toán của cùng một hóa đơn, nếu tổng số tiền, lịch trả và số dư còn phải trả phù hợp. Đây là hai chỉ thị thực hiện độc lập nhưng cùng tham chiếu một nghĩa vụ.

Vì vậy, “mã nghĩa vụ giống nhau” cũng không đủ để kết luận trùng. Cần biết nghĩa vụ có cho phép thanh toán nhiều lần, mỗi lần đã được xác nhận chưa và tổng tiền đã thanh toán/đang chờ có vượt nghĩa vụ không.

### 4.5. Thanh toán lặp do khách hàng chủ ý

Khách hàng có thể chủ ý chuyển hai lần cùng số tiền cho cùng người nhận, ví dụ gửi hai khoản hỗ trợ riêng hoặc thanh toán thêm một đơn hàng khác. Nếu khách hàng lập hai chỉ thị, xác thực và đáp ứng các điều kiện, ngân hàng không được tự gộp thành một giao dịch. Nếu giao dịch có dấu hiệu bất thường hoặc có khả năng trả trùng một hóa đơn, ngân hàng có thể cảnh báo và yêu cầu xác nhận bổ sung theo chính sách.

## 5. Ma trận phân biệt theo dữ liệu và ý định

| Tiêu chí | Retry cùng chỉ thị | Hai ý định độc lập |
|---|---|---|
| Mã chỉ thị | Giữ nguyên | Mỗi lệnh có mã riêng |
| Idempotency key | Giữ nguyên | Khác nhau |
| Mã nghĩa vụ | Thường cùng mã | Có thể khác hoặc cùng mã nếu một nghĩa vụ được trả nhiều lần |
| Xác nhận của khách hàng | Không có ý định mới; chỉ thử lại/tra cứu | Có xác nhận riêng cho khoản chuyển mới |
| Số lần gửi request | Có thể nhiều | Mỗi chỉ thị có request/luồng riêng; mỗi luồng vẫn có thể retry |
| Số lần ghi Nợ | Một lần tối đa cho chỉ thị | Một lần cho mỗi chỉ thị hợp lệ |
| Số lần ghi Có/đưa thanh toán | Một lần cho chỉ thị | Một lần cho mỗi chỉ thị |
| Hold | Một khoản hold cho chỉ thị | Hold riêng cho từng chỉ thị |
| Phí | Theo một giao dịch gốc | Theo từng giao dịch theo biểu phí/thỏa thuận |
| Hạn mức | Không tiêu thụ thêm do retry | Mỗi lệnh được tính theo quy tắc hạn mức; có thể cộng dồn theo ngày |
| Đối soát | Các attempt quy về một giao dịch | Mỗi giao dịch riêng, có thể cùng tham chiếu nghĩa vụ |

### 5.1. Ví dụ cùng số tiền, cùng người nhận, khác hóa đơn

Doanh nghiệp A có hai hóa đơn của nhà cung cấp B:

| Thông tin | Lệnh 1 | Lệnh 2 |
|---|---|---|
| Mã chỉ thị | PAY-801 | PAY-802 |
| Hóa đơn | INV-1001 | INV-1002 |
| Nội dung | Phí bảo trì tháng 6 | Thuê thiết bị tháng 6 |
| Tài khoản nguồn | 001-ABC | 001-ABC |
| Tài khoản đích | 009-B | 009-B |
| Số tiền | 5.000.000 VND | 5.000.000 VND |
| Xác nhận | Người duyệt xác nhận lệnh 1 | Người duyệt xác nhận lệnh 2 |

Hai lệnh là hai ý định độc lập. Nếu A có đủ khả dụng và hạn mức, ngân hàng có thể ghi Nợ tổng 10.000.000 VND, mỗi lệnh 5.000.000 VND, đồng thời ghi Có tài khoản B tổng 10.000.000 VND. Không loại PAY-802 chỉ vì giống số tiền và người nhận.

### 5.2. Ví dụ cùng chỉ thị bị gửi lại

Khách hàng cá nhân lập lệnh `TRF-550` chuyển 3.000.000 VND cho người thân. Ngân hàng đã ghi Nợ và gửi lệnh; ứng dụng timeout nên khách hàng bấm gửi lại. Yêu cầu retry giữ nguyên `TRF-550` và dữ liệu thanh toán.

Đây vẫn là một ý định và một giao dịch. Ngân hàng tra cứu trạng thái gốc, trả kết quả đã xử lý hoặc đang chờ. Không ghi Nợ thêm 3.000.000 VND, không tạo hold mới và không thu phí lần hai.

### 5.3. Ví dụ cùng nghĩa vụ nhưng hai lần thanh toán

Một hóa đơn 10.000.000 VND cho phép thanh toán hai đợt, mỗi đợt 5.000.000 VND. Khách hàng lập hai lệnh riêng với hai mã `PAY-901` và `PAY-902`, tham chiếu cùng hóa đơn nhưng ghi rõ đợt 1 và đợt 2. Đây là hai chỉ thị độc lập để thực hiện hai phần nghĩa vụ. Hệ thống cần theo dõi tổng đã thanh toán là 10.000.000 VND và không cho phép một retry của PAY-901 tạo thêm khoản thanh toán thứ ba.

## 6. Kiểm tra số dư, hold, hạn mức và phê duyệt

### 6.1. Kiểm tra từng lệnh độc lập

Khi khách hàng lập hai lệnh hợp lệ, ngân hàng kiểm tra số dư khả dụng và hạn mức cho tổng nghĩa vụ tiền ra. Không kiểm tra từng lệnh riêng dựa trên cùng số dư ban đầu rồi chấp nhận cả hai nếu tổng vượt khả dụng.

Ví dụ tài khoản A có 12.000.000 VND khả dụng. Hai chỉ thị độc lập, mỗi chỉ thị 5.000.000 VND, cùng người nhận. Sau khi chấp nhận lệnh thứ nhất và giữ 5.000.000 VND, khả dụng còn 7.000.000 VND. Lệnh thứ hai được kiểm tra trên số dư mới và có thể được giữ thêm 5.000.000 VND; khả dụng còn 2.000.000 VND. Nếu lệnh thứ hai là retry cùng mã của lệnh thứ nhất, không giữ thêm và khả dụng vẫn 7.000.000 VND.

### 6.2. Công thức số dư khả dụng

Mô hình khái quát:

```text
Số dư khả dụng
  = Số dư sổ cái
  - Các khoản hold đang hiệu lực
  - Phong tỏa/hạn chế sử dụng
  - Số dư tối thiểu phải duy trì
  + Hạn mức thấu chi còn hiệu lực (nếu được phép)
```

Khi retry cùng chỉ thị, hold đã tồn tại phải được nhận diện và không trừ thêm. Khi có hai chỉ thị độc lập, mỗi chỉ thị có hold riêng. Khi hold được chuyển thành bút toán ghi Nợ, phải giải phóng/chuyển hóa đúng khoản hold để không giảm khả dụng hai lần.

### 6.3. Hạn mức giao dịch và hạn mức ngày

Retry cùng chỉ thị không tiêu thụ thêm hạn mức giao dịch/ngày. Hai chỉ thị độc lập có thể được tính là hai giao dịch và cộng vào hạn mức ngày theo chính sách, ngay cả khi cùng số tiền/người nhận.

Nếu hai lệnh độc lập được lập để chia nhỏ một khoản thanh toán lớn, ngân hàng cần đánh giá quy tắc hạn mức tổng và dấu hiệu né tránh kiểm soát. Không tự coi mọi khoản thanh toán nhiều phần là gian lận; cần căn cứ nghĩa vụ, lịch thanh toán, người phê duyệt và chính sách.

### 6.4. Phê duyệt maker-checker

Với tài khoản doanh nghiệp, mỗi chỉ thị độc lập phải đáp ứng cơ chế phê duyệt theo vai trò và hạn mức. Nếu lệnh 1 đã được duyệt, việc retry lệnh 1 không yêu cầu một giao dịch mới nhưng phải giữ liên kết với quyết định duyệt gốc. Lệnh 2 có mã riêng cần được duyệt theo quy tắc của lệnh 2.

Nếu sửa số tiền, người nhận hoặc nghĩa vụ sau khi phê duyệt, cần xác định phê duyệt cũ còn hiệu lực không. Không tái sử dụng một lần phê duyệt cho lệnh mới chỉ vì các trường hiển thị giống nhau.

### 6.5. Phí và thuế

Một lệnh bị retry không được thu phí chuyển tiền lần hai. Hai lệnh độc lập có thể phát sinh hai khoản phí, trừ khi biểu phí quy định miễn/thu theo lô hoặc theo gói. Phí phải gắn đúng mã giao dịch và thể hiện rõ bên chịu phí.

Nếu ngân hàng thu phí riêng ngay khi tạo lệnh rồi lệnh bị từ chối, cách hoàn phí phụ thuộc điều khoản. Khi hai lệnh độc lập được xử lý, phí của lệnh thứ hai không được miễn chỉ vì giống lệnh thứ nhất, trừ khi có chính sách ưu đãi.

## 7. Tác động bút toán và số dư khách hàng

### 7.1. Một chỉ thị được thực hiện một lần

Với một lệnh chuyển 5.000.000 VND giữa hai tài khoản tiền gửi, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 5.000.000 VND | |
| Tiền gửi phải trả người hưởng B | | 5.000.000 VND |

Số dư A giảm 5.000.000 VND và B tăng 5.000.000 VND. Retry cùng chỉ thị không tạo thêm bút toán.

### 7.2. Hai chỉ thị độc lập cùng số tiền

Nếu A lập hai lệnh riêng, mỗi lệnh 5.000.000 VND tới B, tổng bút toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 10.000.000 VND | |
| Tiền gửi phải trả người hưởng B | | 10.000.000 VND |

Sổ chi tiết vẫn phải có hai giao dịch riêng 5.000.000 VND, liên kết với hai mã chỉ thị và hai nghĩa vụ/chứng từ. Không chỉ ghi một dòng tổng 10.000.000 VND làm mất dấu vết của hai ý định.

### 7.3. Giao dịch đã giữ tiền nhưng chưa ghi Nợ

Nếu hai chỉ thị độc lập đều được chấp nhận và đặt hold, số dư sổ cái chưa đổi nhưng số dư khả dụng giảm theo tổng hold. Nếu một chỉ thị là retry, chỉ có một hold. Khi một lệnh bị từ chối, giải phóng đúng hold của lệnh đó; không giải phóng hold của lệnh độc lập còn lại.

### 7.4. Phí theo từng giao dịch

Giả sử phí mỗi lệnh là 5.000 VND và khách hàng chịu phí. Hai chỉ thị độc lập 5.000.000 VND có thể làm nguồn giảm tổng 10.010.000 VND, người hưởng tăng 10.000.000 VND và ngân hàng ghi nhận phí 10.000 VND (bỏ qua thuế trong ví dụ). Nếu lệnh thứ hai chỉ là retry, tổng phí vẫn là 5.000 VND.

### 7.5. Chuyển vào khoản vay hoặc nghĩa vụ chuyên biệt

Nếu người nhận là tài khoản thu nợ, hai khoản cùng số tiền có thể trả hai kỳ nợ khác nhau hoặc trả hai phần của cùng kỳ. Hệ thống phải phân bổ theo mã khoản vay, kỳ đến hạn và thứ tự thu nợ. Không chỉ nhìn số dư tài khoản đích để xác định nghĩa vụ đã được thanh toán; cần xác nhận khoản tiền đã được phân bổ vào gốc/lãi/phí đúng kỳ.

## 8. Cảnh báo giao dịch có khả năng trùng

### 8.1. Khi nào nên cảnh báo

Ngân hàng có thể tạo cảnh báo khi hai chỉ thị gần giống nhau, đặc biệt nếu cùng người nhận, số tiền, loại tiền, nội dung và khoảng thời gian ngắn. Cảnh báo giúp khách hàng kiểm tra xem họ có định thanh toán thêm hay vô tình gửi lại.

Ví dụ cảnh báo phù hợp: “Bạn vừa tạo một lệnh cùng số tiền và người nhận. Đây có phải khoản thanh toán khác không?” Cần hiển thị thông tin phân biệt như mã hóa đơn/kỳ thanh toán nếu có. Khách hàng phải có lựa chọn xác nhận lệnh mới hoặc quay lại tra cứu lệnh trước.

### 8.2. Cảnh báo không được tự động gộp/xóa

Nếu chỉ có dữ liệu trùng bề mặt, ngân hàng không tự động xóa lệnh thứ hai, gộp hai lệnh hoặc từ chối mà không cho khách hàng biết lý do. Có thể tạm dừng để xác nhận khi chính sách quy định, nhưng cần lưu quyết định và không làm mất chỉ thị.

Ngược lại, nếu mã chỉ thị trùng và nội dung giống, không cần tạo cảnh báo giao dịch mới như thể khách hàng vừa lập một lệnh độc lập. Hệ thống nên trả trạng thái gốc theo cơ chế idempotency.

### 8.3. Cảnh báo theo nghĩa vụ

Với hóa đơn có mã, hệ thống có thể phát hiện một hóa đơn đã được thanh toán hoặc đang có lệnh pending. Nếu khách hàng tiếp tục lập lệnh mới cùng mã hóa đơn, cần kiểm tra:

- Hóa đơn cho phép trả nhiều lần hay không.
- Số tiền còn phải trả.
- Tổng đã thanh toán và đang chờ.
- Hai lệnh có phải hai phần được ủy quyền hay không.
- Có khoản hoàn/đảo trước đó làm nghĩa vụ mở lại hay không.

Nếu tổng số tiền đã trả và đang chờ vượt số phải trả, cảnh báo mạnh hoặc chặn theo quy tắc sản phẩm. Nếu hóa đơn cho phép trả góp/nhiều đợt, chấp nhận các phần thanh toán có chỉ thị riêng.

### 8.4. Không suy đoán ý định từ hành vi bất thường

Hai lệnh cùng người hưởng có thể là thanh toán hợp lệ, nhưng cũng có thể là dấu hiệu tài khoản bị chiếm quyền hoặc người dùng thao tác nhầm. Ngân hàng đánh giá theo dữ liệu xác thực, thiết bị, lịch sử, hồ sơ nghĩa vụ và quy tắc gian lận. Không kết luận khách hàng gian lận chỉ vì có hai giao dịch giống nhau.

## 9. Xử lý khi đã thanh toán trùng thực sự

### 9.1. Xác định có phải trùng nghĩa vụ

Trước khi đề nghị thu hồi, ngân hàng cần xác minh cả hai giao dịch có cùng một nghĩa vụ hay là hai nghĩa vụ riêng. Kiểm tra hóa đơn, hợp đồng, kỳ thanh toán, xác nhận của khách hàng và người hưởng. Nếu hai khoản thuộc hai hóa đơn khác nhau, không gọi là thanh toán trùng dù cùng số tiền và người nhận.

Nếu cùng một hóa đơn nhưng hợp đồng cho phép hai lần trả riêng, tổng số tiền có thể vẫn đúng. Nếu một nghĩa vụ chỉ cần trả một lần nhưng hai giao dịch đều đã hoàn tất, có thể là thanh toán trùng thực sự.

### 9.2. Một giao dịch hoàn tất, một giao dịch retry

Nếu cùng chỉ thị bị ghi Nợ hai lần do lỗi, đây là sai sót xử lý. Ngân hàng cần xác định bút toán nào trùng, bảo toàn dấu vết, xử lý đảo/hoàn và điều chỉnh phí/hạn mức. Không yêu cầu khách hàng tự liên hệ người nhận trước khi ngân hàng tra cứu lỗi của mình.

### 9.3. Hai chỉ thị độc lập nhưng khách hàng xác nhận nhầm

Nếu hai mã lệnh riêng đã được khách hàng xác thực, nhưng sau đó khách hàng nói chỉ muốn thanh toán một lần, ngân hàng phải tra soát từng giao dịch. Nếu giao dịch thứ hai chưa gửi/chưa ghi sổ, có thể hủy theo trạng thái. Nếu đã được ngân hàng nhận ghi Có, việc thu hồi phụ thuộc quy tắc thanh toán, sự đồng ý của người hưởng và căn cứ pháp lý.

Không tự động ghi Nợ tài khoản người nhận để hoàn khoản thứ hai. Nếu người nhận đồng ý hoàn, ghi nhận giao dịch hoàn riêng, liên kết lệnh ban đầu và cập nhật số dư theo giá trị thực nhận.

### 9.4. Người hưởng đã sử dụng tiền

Nếu người hưởng đã rút hoặc chuyển tiếp tiền, khả năng thu hồi có thể bị hạn chế. Ngân hàng gửi cần gửi yêu cầu recall/tra soát, theo dõi phản hồi và thông báo thực tế cho khách hàng. Không cam kết chắc chắn thu hồi được tiền chỉ vì ngân hàng xác định khách hàng không muốn thanh toán hai lần.

### 9.5. Điều chỉnh phí và hạn mức

Nếu ngân hàng gây ra ghi Nợ trùng cùng một chỉ thị, điều chỉnh phí và hạn mức theo chính sách xử lý sai sót; khách hàng không nên bị tính như hai lệnh hợp lệ. Nếu hai chỉ thị độc lập đã được xác thực và thực hiện, phí/hạn mức áp dụng theo điều khoản, kể cả khi khách hàng sau đó yêu cầu thu hồi do thay đổi ý định.

## 10. Lệnh định kỳ, lệnh theo lô và nhiều kỳ cùng số tiền

### 10.1. Kỳ định kỳ là ý định riêng

Một lệnh định kỳ 3.000.000 VND mỗi tháng tới cùng người hưởng tạo ra nhiều kỳ thực hiện. Mỗi kỳ có mã kỳ riêng gắn với chỉ thị định kỳ gốc. Retry của kỳ tháng 6 giữ mã kỳ tháng 6; kỳ tháng 7 có mã mới. Không coi kỳ tháng 7 là retry chỉ vì số tiền và người hưởng giống kỳ tháng 6.

Nếu kỳ tháng 6 đã bị timeout và chưa rõ kết quả, cần tra cứu kỳ tháng 6 trước khi cho chạy lại. Không tạo một kỳ bổ sung mới để thay thế một kỳ cũ đang chưa rõ.

### 10.2. Lệnh theo lô có các dòng cùng số tiền/người hưởng

Một file lô có thể có hai dòng cùng người hưởng và số tiền nhưng tham chiếu hai hóa đơn hoặc hai đơn vị nội bộ. Mỗi dòng phải có mã dòng/ID chỉ thị riêng và trạng thái riêng. Tải lại cùng file/mã lô sau timeout không được tạo lại dòng đã hoàn tất.

Nếu hai file lô khác mã có dòng giống nhau, cần xác minh đó là lô mới độc lập hay file cũ được gửi lại với mã mới do lỗi. Không tự động loại dòng chỉ vì nội dung giống; đối chiếu mã lô, mã dòng, xác thực người gửi và nghĩa vụ.

### 10.3. Xử lý một phần trong lô

Nếu chính sách cho phép xử lý một phần, mỗi dòng có kết quả riêng. Một dòng bị từ chối do thiếu số dư không làm dòng khác bị ghi lại lần hai. Tổng số tiền thành công phải khớp các dòng thực sự được ghi sổ; dòng pending chưa được cộng vào tổng hoàn tất.

### 10.4. Thay đổi chỉ thị định kỳ

Nếu khách hàng sửa số tiền, người hưởng, ngày đến hạn hoặc tài khoản nguồn, cần xác định thay đổi có hiệu lực từ kỳ nào. Không sửa lệnh của kỳ đã hoàn tất. Nếu một kỳ đã được tạo nhưng chưa xử lý, việc sửa có thể cần hủy kỳ cũ và tạo kỳ mới theo quy tắc; lưu lịch sử trước/sau.

## 11. Trạng thái chưa rõ và đối soát giao dịch

### 11.1. Timeout không phải thất bại

Nếu khách hàng không nhận được phản hồi sau khi xác nhận, ngân hàng không thể kết luận lệnh thất bại. Trước khi cho tạo lệnh mới, tra cứu:

- Mã chỉ thị và idempotency key.
- Trạng thái trong hệ thống giao dịch lõi.
- Hold hoặc khoản giữ trên tài khoản nguồn.
- Bút toán ghi Nợ và bút toán đối ứng.
- Mã thanh toán/clearing/settlement nếu đã gửi ra ngoài.
- Trạng thái ngân hàng thụ hưởng nếu có thể tra cứu.

Nếu lệnh đã hoàn tất, trả trạng thái gốc. Nếu đang xử lý, tiếp tục theo dõi. Nếu chưa có bản ghi và chưa có hold/bút toán, có thể cho gửi lại cùng mã. Nếu trạng thái không xác định được, đưa vào hàng đợi tra soát và không tự tạo một lệnh mới thay thế.

### 11.2. Đối chiếu chỉ thị, giao dịch và nghĩa vụ

Đối soát cần ba lớp:

1. **Chỉ thị:** khách hàng đã ủy quyền bao nhiêu lệnh, mỗi lệnh có mã nào và xác thực ra sao.
2. **Giao dịch ngân hàng:** ngân hàng đã giữ tiền, ghi Nợ, ghi Có/clearing, thu phí và gửi thanh toán bao nhiêu lần.
3. **Nghĩa vụ:** các lệnh tương ứng với hóa đơn/kỳ/hợp đồng nào, tổng số đã thanh toán và số còn phải trả.

Ba lớp này giúp phát hiện cả hai loại sai lệch: một chỉ thị bị ghi nhận hai lần; hoặc hai chỉ thị độc lập bị hệ thống gộp nhầm thành một.

### 11.3. Bảng tình huống đối soát

| Tình huống | Chỉ thị | Bút toán/thanh toán | Kết luận |
|---|---|---|---|
| Một lệnh, hai request do retry | Một mã | Một lần ghi Nợ/thanh toán | Đúng, chỉ cần trả trạng thái gốc |
| Một lệnh, hai lần ghi Nợ | Một mã | Hai lần ghi Nợ | Lỗi ghi nhận trùng, cần điều chỉnh |
| Hai lệnh độc lập, hai lần ghi Nợ | Hai mã và hai xác nhận | Hai lần ghi Nợ | Có thể đúng nếu nghĩa vụ/số dư/hạn mức hợp lệ |
| Hai lệnh độc lập nhưng chỉ một lần ghi Nợ | Hai mã | Một lần ghi Nợ | Có thể bị mất một lệnh; tra cứu và xử lý lệnh còn thiếu |
| Một lệnh bị từ chối, một lệnh độc lập hoàn tất | Hai mã | Một lệnh không ghi sổ, một lệnh ghi sổ | Hai trạng thái riêng, không gộp |
| Hai lần thanh toán cùng một hóa đơn cho phép trả nhiều đợt | Hai mã, cùng nghĩa vụ | Hai lần ghi Nợ | Hợp lệ nếu tổng và lịch trả không vượt điều khoản |

### 11.4. Đối soát cuối ngày

Cuối ngày, ngân hàng đối chiếu tổng số chỉ thị, số lần attempt, số giao dịch ghi sổ, số lệnh gửi ra hệ thống thanh toán, số phí và số giao dịch pending. Mỗi chỉ thị phải có tối đa một kết quả thanh toán thành công cho cùng một lần thực hiện, trừ khi sản phẩm cho phép thanh toán nhiều phần và đã định danh từng phần.

Đối chiếu riêng các trường hợp cùng số tiền/người nhận trong khoảng thời gian gần nhau. Báo cáo phải cho thấy mã chỉ thị, mã nghĩa vụ, trạng thái xác thực, số lần retry, bút toán, mã thanh toán và người xử lý. Không chỉ so tổng số tiền theo người nhận vì hai nghĩa vụ riêng có thể cùng số tiền.

## 12. Yêu cầu khi tải cao và nhiều lệnh đồng thời

### 12.1. Độ trễ theo từng mốc

Đo riêng thời gian:

- Tiếp nhận chỉ thị và kiểm tra idempotency key.
- Tra cứu giao dịch gốc khi nhận retry.
- Kiểm tra nghĩa vụ/chứng từ và cảnh báo có khả năng trùng.
- Kiểm tra số dư khả dụng, hạn mức và quyền phê duyệt.
- Đặt hold, ghi Nợ/Có và cập nhật số dư.
- Gửi phản hồi tới kênh và đồng bộ trạng thái.
- Đối soát giao dịch chưa rõ kết quả và đóng ngoại lệ.

Theo dõi thông lượng đỉnh, độ trễ p95/p99, tỷ lệ timeout, số lệnh cùng người hưởng/số tiền, số cảnh báo trùng và tuổi giao dịch pending. Chỉ tiêu cụ thể phải theo cam kết của kênh/sản phẩm; không đặt một ngưỡng chung cho mọi loại chuyển tiền.

### 12.2. Không để nhiều lệnh dùng chung một số dư

Nếu tài khoản A có 9.000.000 VND khả dụng và đồng thời nhận hai chỉ thị độc lập 6.000.000 VND cùng người hưởng, không được chấp nhận cả hai dựa trên cùng số dư ban đầu. Ngân hàng cần xử lý kiểm tra/giữ nhất quán: có thể chấp nhận một lệnh 6.000.000 VND và từ chối lệnh còn lại vì chỉ còn 3.000.000 VND.

Nếu bản tin thứ hai là retry của lệnh thứ nhất, không thực hiện kiểm tra như một khoản tiền mới và không đặt hold thêm. Hệ thống phải phân biệt mã chỉ thị trước khi tiêu thụ số dư/hạn mức.

### 12.3. Tính nhất quán giữa cảnh báo trùng và xử lý lệnh

Khi hai lệnh độc lập cùng số tiền/người nhận đến đồng thời, hệ thống có thể phát cảnh báo cho lệnh thứ hai nhưng không được gắn nhầm lệnh thứ hai thành retry của lệnh thứ nhất. Nếu khách hàng xác nhận lệnh thứ hai độc lập, kiểm tra lại số dư và hạn mức theo trạng thái hiện tại.

Nếu cảnh báo yêu cầu xác minh bổ sung, lệnh ở trạng thái chờ và chưa ghi Nợ cho đến khi đủ điều kiện. Thời gian chờ, hold và cách giải phóng phải theo quy tắc; không để khoản giữ vô thời hạn.

### 12.4. Đối soát khi timeout hàng loạt

Khi kênh hoặc hệ thống thanh toán chậm, nhiều khách hàng có thể gửi lại yêu cầu. Ngân hàng phải dùng mã chỉ thị gốc để tra cứu, không cấp mã mới cho mỗi lần retry. Các lệnh đã ghi sổ nhưng mất phản hồi chỉ cần đồng bộ trạng thái. Các lệnh chưa rõ được đưa vào hàng đợi đối soát; không chạy lại toàn bộ danh sách giao dịch như các chỉ thị mới.

## 13. Hồ sơ và dấu vết kiểm toán

Mỗi khoản chuyển cần có đủ dữ liệu để chứng minh đó là retry hay một ý định độc lập. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Ý định/nghĩa vụ | Mã hóa đơn/hợp đồng/kỳ/đợt thanh toán, số tiền phải trả, tổng đã trả và còn lại |
| Chỉ thị | Mã chỉ thị, idempotency key, người lập, tài khoản nguồn, người hưởng, số tiền, loại tiền và nội dung |
| Xác thực | Kênh, thiết bị, phương thức xác thực, thời điểm, kết quả và xác nhận khách hàng |
| Phê duyệt | Người duyệt, cấp duyệt, hạn mức, thời điểm và nội dung đã duyệt |
| Attempts | Mã lần gửi, thời điểm, kênh, kết quả timeout/lỗi/phản hồi và mã request gốc |
| Số dư | Ledger/available trước và sau, hold, phong tỏa, hạn mức và phí |
| Hạch toán | Mã bút toán Nợ/Có, tài khoản clearing, phí/thuế, trạng thái thanh toán và settlement |
| Cảnh báo | Quy tắc phát hiện tương tự, dữ liệu so sánh, xác nhận của khách hàng và quyết định xử lý |
| Điều chỉnh | Lệnh hủy/đảo/hoàn, mã giao dịch gốc, lý do, số tiền và người phê duyệt |
| Đối soát | Mã giao dịch ngân hàng, mã đối tác, mã nghĩa vụ, trạng thái cuối và người xử lý ngoại lệ |

Không ghi đè mã chỉ thị hoặc nội dung đã xác thực. Khi khách hàng tạo một lệnh mới, cấp mã mới và giữ liên kết với nghĩa vụ nếu có. Khi retry, giữ nguyên mã chỉ thị và ghi thêm attempt. Khi đảo/hoàn, tạo giao dịch đối ứng riêng tham chiếu giao dịch gốc.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng phân biệt đúng retry với hai ý định thanh toán độc lập, đồng thời bảo đảm số dư, hạn mức và chứng từ được xử lý đúng. Quy tắc cảnh báo, phê duyệt, phí và hạn mức phải theo sản phẩm/kênh được phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-IDEM-01 | Cùng mã chỉ thị và cùng dữ liệu được gửi lại sau timeout | Trả trạng thái giao dịch gốc; chỉ một hold, một lần ghi Nợ/Có và một lần thu phí |
| BANK-IDEM-02 | Cùng mã chỉ thị nhưng số tiền thay đổi | Báo xung đột; không ghi đè lệnh gốc hoặc tạo thanh toán mới |
| BANK-IDEM-03 | Cùng mã chỉ thị nhưng người hưởng/tài khoản đích thay đổi | Báo xung đột; yêu cầu chỉ thị mới hoặc amendment hợp lệ |
| BANK-IDEM-04 | Hai mã chỉ thị riêng, hai hóa đơn khác nhau, cùng người nhận và số tiền | Xử lý hai giao dịch độc lập nếu cả hai được xác thực và đủ điều kiện |
| BANK-IDEM-05 | Hai mã riêng, cùng hóa đơn cho phép thanh toán hai đợt | Ghi nhận hai lần thanh toán theo từng đợt; tổng không vượt nghĩa vụ |
| BANK-IDEM-06 | Hai mã riêng, cùng một hóa đơn chỉ cho phép trả một lần | Phát cảnh báo/chặn theo chính sách; yêu cầu xác minh trước khi ghi sổ |
| BANK-IDEM-07 | Hai lệnh cùng người nhận/số tiền/nội dung nhưng có hai xác nhận độc lập | Không tự gộp hoặc xóa lệnh thứ hai chỉ vì dữ liệu giống nhau |
| BANK-IDEM-08 | Một lệnh được gửi qua ứng dụng rồi nhân viên quầy nhận yêu cầu tương tự | Tra cứu lệnh gốc trước; không lập lệnh mới nếu khách hàng chỉ muốn kiểm tra trạng thái |
| BANK-IDEM-09 | Khách hàng xác nhận rõ muốn lập khoản chuyển độc lập thứ hai | Tạo mã chỉ thị mới, xác thực/phê duyệt riêng và kiểm tra số dư/hạn mức |
| BANK-IDEM-10 | Cùng mã nghĩa vụ nhưng hai phần thanh toán được ủy quyền | Ghi nhận riêng từng chỉ thị và cập nhật tổng đã trả/còn lại |
| BANK-IDEM-11 | Cùng số tiền/người hưởng nhưng khác kỳ định kỳ | Mỗi kỳ có mã thực hiện riêng; retry của một kỳ không tạo kỳ mới |
| BANK-IDEM-12 | Hai dòng lô cùng số tiền/người hưởng nhưng khác mã dòng/hóa đơn | Xử lý độc lập theo từng dòng; tổng và trạng thái lô chính xác |
| BANK-IDEM-13 | Tải lại cùng file/mã lô sau timeout | Không tạo lại dòng đã hoàn tất; trả trạng thái của lô/dòng gốc |
| BANK-IDEM-14 | Hai lệnh độc lập đồng thời, mỗi lệnh 6.000.000 VND, khả dụng 9.000.000 VND | Không chấp nhận tổng giữ/ghi Nợ 12.000.000 VND; áp dụng thứ tự/quy tắc phân bổ |
| BANK-IDEM-15 | Một retry đến sau khi lệnh gốc đã hoàn tất | Không giảm số dư nguồn hoặc tăng số dư đích lần hai |
| BANK-IDEM-16 | Một retry đến khi lệnh gốc đang pending | Trả trạng thái pending; không tạo giao dịch/hold mới |
| BANK-IDEM-17 | Timeout nhưng chưa rõ lệnh đã ghi sổ chưa | Tra cứu ledger/hold/clearing; không tạo mã mới thay thế khi chưa rõ |
| BANK-IDEM-18 | Một lệnh có hai lần ghi Nợ do lỗi | Phát hiện cùng chỉ thị nhưng nhiều bút toán; mở xử lý sai sót và điều chỉnh có tham chiếu |
| BANK-IDEM-19 | Hai lệnh độc lập đều được ghi Nợ thành công | Hai giao dịch và hai bút toán riêng; số dư giảm đúng tổng số tiền và phí |
| BANK-IDEM-20 | Retry cùng lệnh sau khi đã thu phí | Không thu phí lần hai |
| BANK-IDEM-21 | Hai lệnh độc lập có phí theo từng giao dịch | Thu phí riêng theo biểu phí/thỏa thuận; gắn đúng mã giao dịch |
| BANK-IDEM-22 | Lệnh thứ hai bị từ chối sau khi đã giữ tiền | Chỉ giải phóng hold của lệnh thứ hai; lệnh thứ nhất không bị ảnh hưởng |
| BANK-IDEM-23 | Hai lệnh độc lập cần maker-checker | Mỗi lệnh đáp ứng đúng phê duyệt; không tái sử dụng phê duyệt sai phạm vi |
| BANK-IDEM-24 | Retry cùng lệnh đã được phê duyệt | Giữ liên kết phê duyệt gốc; không tiêu thụ hạn mức/phê duyệt như một lệnh mới |
| BANK-IDEM-25 | Cùng người nhận/số tiền trong thời gian ngắn nhưng khác hóa đơn | Cảnh báo có thể xuất hiện nhưng cho phép xác nhận hai nghĩa vụ riêng theo chính sách |
| BANK-IDEM-26 | Cùng hóa đơn đã thanh toán đủ, khách hàng tạo lệnh mới | Cảnh báo/chặn theo quy tắc nghĩa vụ; không tự động thanh toán vượt số phải trả |
| BANK-IDEM-27 | Hai giao dịch độc lập bị hệ thống gộp thành một | Phát hiện thiếu chỉ thị/bút toán; khôi phục giao dịch còn thiếu theo xác nhận |
| BANK-IDEM-28 | Khách hàng báo đã thanh toán trùng sau khi hai lệnh độc lập hoàn tất | Tra soát từng lệnh; không tự ghi Nợ tài khoản người nhận để thu hồi |
| BANK-IDEM-29 | Người hưởng đồng ý hoàn một khoản thanh toán trùng | Ghi nhận giao dịch hoàn riêng, tham chiếu lệnh gốc và cập nhật số dư theo tiền thực nhận |
| BANK-IDEM-30 | Đối soát cuối ngày các lệnh giống số tiền/người nhận | Phân biệt theo mã chỉ thị, nghĩa vụ, attempts, bút toán và settlement; không gộp chỉ theo fingerprint |
| BANK-IDEM-31 | Tải giao dịch đạt đỉnh đã thống nhất | Đạt p95/p99; không ghi Nợ/Có trùng và không làm mất chỉ thị độc lập |
| BANK-IDEM-32 | Tra cứu lịch sử một lệnh có nhiều lần retry | Tái dựng được một chỉ thị, nhiều attempts và tối đa một kết quả thanh toán thành công |
| BANK-IDEM-33 | Tra cứu hai lệnh độc lập cùng số tiền/người hưởng | Tái dựng được hai xác nhận, hai mã, hai nghĩa vụ và hai kết quả riêng |

### Ví dụ kiểm tra tổng hợp

Doanh nghiệp A có hai hóa đơn hợp lệ của nhà cung cấp B, mỗi hóa đơn 5.000.000 VND, cùng đến hạn trong ngày. A tạo hai lệnh độc lập: `PAY-801` tham chiếu `INV-1001` và `PAY-802` tham chiếu `INV-1002`. Tài khoản nguồn có 12.000.000 VND khả dụng; phí chuyển tiền là 5.000 VND mỗi lệnh, do A chịu. Người lập và người duyệt đã xác nhận riêng từng lệnh theo quyền doanh nghiệp. Sau khi ngân hàng ghi nhận `PAY-801`, phản hồi về ứng dụng bị timeout và ứng dụng gửi lại cùng mã `PAY-801`. Sau đó `PAY-802` được gửi lần đầu.

Kết quả cần quan sát:

1. `PAY-801` và `PAY-802` là hai chỉ thị độc lập vì có mã riêng, hai hóa đơn riêng và hai lần xác nhận/phê duyệt.
2. Lần gửi lại `PAY-801` là retry; ngân hàng tra cứu giao dịch gốc và không đặt hold, ghi Nợ, gửi thanh toán hoặc thu phí lần hai.
3. Sau khi giữ cả hai lệnh, tổng hold là 10.000.000 VND; số dư khả dụng còn 2.000.000 VND. Nếu lệnh thứ hai chỉ là retry của lệnh thứ nhất, hold chỉ là 5.000.000 VND và khả dụng còn 7.000.000 VND.
4. Khi cả hai lệnh độc lập hoàn tất, tài khoản A giảm tổng cộng 10.010.000 VND (gồm 10.000.000 VND tiền chuyển và 10.000 VND phí); tài khoản B tăng 10.000.000 VND. Mỗi lệnh có bút toán và mã thanh toán riêng.
5. Nếu `PAY-802` bị từ chối trước ghi sổ, chỉ giải phóng hold và xử lý phí của `PAY-802` theo điều khoản; `PAY-801` vẫn giữ trạng thái hoàn tất.
6. Nếu hệ thống ghi Nợ `PAY-801` hai lần do lỗi dù chỉ có một chỉ thị, đây là lỗi xử lý trùng; ngân hàng phải điều chỉnh và xử lý phí/hạn mức theo chính sách sai sót.
7. Đối soát cuối ngày phải thể hiện hai nghĩa vụ, hai chỉ thị, ba lần gửi request (gồm một retry), hai giao dịch thanh toán tối đa và không có bút toán trùng.

Khi nghiệm thu, cần đối chiếu hóa đơn/hợp đồng, mã nghĩa vụ, mã chỉ thị, idempotency key, xác thực/phê duyệt, số dư khả dụng, hold, phí, bút toán và mã thanh toán. Chỉ dựa vào việc hai lệnh có cùng số tiền và người nhận để gộp hoặc từ chối là chưa đủ; chỉ dựa vào hai mã khác nhau để khẳng định ý định độc lập cũng chưa đủ nếu thiếu bằng chứng chỉ thị của khách hàng.
