# Thỏa thuận giữa ngân hàng với đơn vị thu hộ hoặc chi hộ

Thỏa thuận thu hộ hoặc chi hộ xác định cách ngân hàng tiếp nhận tiền từ người nộp, quản lý khoản tiền phải trả cho đơn vị, hoặc thực hiện chi tiền cho người nhận theo chỉ thị của đơn vị. Đây là căn cứ để xác định ai được ra lệnh, tiền thuộc nghĩa vụ của bên nào ở từng thời điểm, khi nào ngân hàng được ghi Có/ghi Nợ, phí do ai chịu và cách xử lý khi một khoản thu/chi sai, thiếu hoặc chưa rõ kết quả.

Đơn vị sử dụng dịch vụ có thể là doanh nghiệp bán hàng, công ty điện/nước, trường học, bệnh viện, doanh nghiệp bảo hiểm, đơn vị quản lý khoản vay, nền tảng thương mại hoặc tổ chức trả lương. Ngân hàng có thể cung cấp dịch vụ thu hộ, chi hộ hoặc cả hai. Thỏa thuận phải mô tả rõ từng dịch vụ và luồng tiền, vì việc ngân hàng nhận tiền thay đơn vị không đồng nghĩa ngân hàng chịu trách nhiệm về hàng hóa/dịch vụ hoặc khoản nợ cơ sở giữa đơn vị với khách hàng.

Trong phân tích nghiệp vụ ngân hàng, thỏa thuận cần nối được bốn lớp: **quyền và chỉ thị**, **tiền thực nhận/tiền được cấp để chi**, **bút toán và số dư**, **đối soát và trách nhiệm xử lý ngoại lệ**. Một tệp lệnh chi được gửi lại không được làm chi tiền lần hai; hai lệnh chi hợp lệ, độc lập có thể cùng trừ một tài khoản nếu có đủ thẩm quyền và số dư. Tương tự, một thông điệp thu tiền bị truyền lại không tạo khoản thu thứ hai, nhưng hai lần thanh toán thực tế độc lập có thể cùng được ghi nhận và cần quy tắc xử lý nếu khách hàng thanh toán trùng hóa đơn.

Các điều khoản, mẫu biểu, phí, thời hạn và nghĩa vụ tuân thủ phải được rà soát theo pháp luật, quy định thanh toán, bảo vệ dữ liệu, phòng chống rửa tiền và chính sách ngân hàng có hiệu lực. Nội dung dưới đây là khung nghiệp vụ để thiết kế và kiểm tra thỏa thuận, không thay thế hợp đồng pháp lý được phê duyệt.

## 1. Các bên và phạm vi quan hệ

### 1.1. Các chủ thể tham gia

| Chủ thể | Vai trò | Quyền/trách nhiệm chính |
|---|---|---|
| Ngân hàng | Cung cấp dịch vụ thu hộ/chi hộ, quản lý tài khoản, xử lý chỉ thị và ghi sổ | Kiểm tra điều kiện giao dịch, tiếp nhận tiền, thực hiện chi, quản lý tài khoản, cung cấp báo cáo và xử lý tra soát theo thỏa thuận. |
| Đơn vị sử dụng dịch vụ | Bên ủy quyền/đặt dịch vụ thu hộ hoặc chi hộ | Cung cấp dữ liệu đúng, chỉ định tài khoản, người được phép gửi lệnh, quy tắc phân bổ, người nhận và nguồn tiền; chịu trách nhiệm về nghĩa vụ cơ sở với khách hàng/người nhận. |
| Người nộp tiền | Khách hàng thanh toán cho đơn vị | Cung cấp mã hóa đơn/mã khách hàng và tiền thanh toán; nhận biên lai hoặc xác nhận theo kênh. |
| Người thụ hưởng khoản chi | Cá nhân/tổ chức nhận tiền do đơn vị yêu cầu ngân hàng chi | Nhận tiền nếu thông tin hợp lệ và chỉ thị được ngân hàng chấp nhận. |
| Ngân hàng khác/hệ thống thanh toán | Tham gia khi người nộp hoặc người nhận ở ngân hàng khác | Chuyển tiền, quyết toán, trả trạng thái hoặc xử lý hoàn trả theo quy tắc hệ thống. |
| Đơn vị đối soát/đại diện được ủy quyền | Nhân sự hoặc bộ phận được hai bên đăng ký | Tra cứu, xác nhận sai lệch và gửi yêu cầu điều chỉnh trong phạm vi được cấp quyền. |

Một tổ chức có thể vừa là đơn vị thu hộ vừa là đơn vị chi hộ. Tuy nhiên, mỗi vai trò phải có phạm vi tài khoản, quyền gửi lệnh, cơ chế tài trợ và quy tắc quyết toán riêng. Không mặc định người được quyền gửi bảng kê thu hộ cũng được quyền tạo lệnh chi hộ.

### 1.2. Phạm vi dịch vụ phải được mô tả cụ thể

Thỏa thuận cần xác định:

- Dịch vụ nào được cung cấp: thu hộ, chi hộ hay cả hai.
- Khoản thu/chi thuộc loại nghĩa vụ nào: hóa đơn, học phí, viện phí, phí dịch vụ, hoàn tiền, bồi thường, lương, hoa hồng hoặc khoản khác.
- Đối tượng nộp tiền và người nhận tiền được phép.
- Kênh thực hiện: quầy, chuyển khoản, mã thanh toán, QR, tài khoản định danh/virtual account, API, tệp lệnh hoặc kênh khác.
- Loại tiền, phạm vi địa lý, ngân hàng tham gia và giới hạn giao dịch.
- Tài khoản nhận tiền thu hộ, tài khoản tài trợ chi hộ và tài khoản nhận quyết toán.
- Thời điểm ngân hàng coi khoản thu là đã nhận, khoản chi là đã hoàn tất.
- Cách tính phí, chu kỳ đối soát, lịch quyết toán và thời hạn tra soát.

Không dùng một mô tả chung “ngân hàng hỗ trợ thu/chi” cho mọi kênh. Ví dụ, thu tiền qua tài khoản định danh có thể tự động nhận diện hóa đơn; thu tại quầy có thể cần nhân viên xác nhận mã; chi hộ qua tệp lệnh có thể yêu cầu phê duyệt hai cấp. Mỗi kênh phải có điều kiện chấp nhận và trạng thái kết quả riêng.

### 1.3. Quan hệ với nghĩa vụ cơ sở

Thỏa thuận cần xác định ngân hàng thực hiện việc thu/chi theo ủy quyền và dữ liệu của đơn vị. Ngân hàng không tự xác nhận rằng hàng hóa đã giao, dịch vụ đã hoàn thành, khoản nợ cơ sở là đúng hoặc người nhận có quyền hưởng tiền, trừ khi có dịch vụ kiểm tra riêng được quy định.

Đơn vị chịu trách nhiệm về tính chính xác của hóa đơn, khoản phải thu, danh sách người nhận, căn cứ hoàn tiền và việc phân bổ tiền vào công nợ của mình. Ngân hàng chịu trách nhiệm xử lý tiền và chỉ thị trong phạm vi dịch vụ, kiểm soát tài khoản và tuân thủ nghĩa vụ của ngân hàng.

## 2. Điều khoản ủy quyền và quyền gửi chỉ thị

### 2.1. Người có quyền yêu cầu dịch vụ

Thỏa thuận hoặc phụ lục phải xác định người đại diện ký kết, người quản trị dịch vụ và danh sách người được phép thực hiện từng hành động. Cần phân biệt:

- Quyền ký thỏa thuận và thay đổi điều khoản.
- Quyền đăng ký/sửa tài khoản thu hộ và tài khoản tài trợ chi hộ.
- Quyền tạo yêu cầu thu hoặc tệp lệnh chi.
- Quyền phê duyệt lệnh chi và thay đổi danh sách người thụ hưởng.
- Quyền tra cứu báo cáo, sao kê và dữ liệu người nộp/người nhận.
- Quyền yêu cầu hủy, hoàn, tra soát hoặc điều chỉnh giao dịch.

Người được quyền tải tệp lệnh không nhất thiết có quyền phê duyệt chi. Người được quyền nhận báo cáo không mặc nhiên có quyền thay đổi tài khoản quyết toán. Ma trận quyền phải được đăng ký và xác nhận bởi ngân hàng trước khi có hiệu lực.

### 2.2. Quy tắc lập và phê duyệt lệnh chi

Với dịch vụ chi hộ, thỏa thuận cần quy định:

- Người lập lệnh và người phê duyệt độc lập nếu mô hình kiểm soát yêu cầu.
- Số lượng chữ ký/phê duyệt theo giá trị lệnh hoặc hạn mức ngày.
- Hạn mức trên mỗi lệnh, mỗi người nhận, mỗi tài khoản nguồn và toàn đơn vị.
- Quy tắc xử lý lệnh vượt hạn mức hoặc thiếu phê duyệt.
- Cách thay đổi/hủy lệnh trước và sau khi ngân hàng chấp nhận.
- Cách xử lý người ký nghỉ việc, bị thu hồi ủy quyền hoặc thay đổi chức vụ.

Ngân hàng chỉ xử lý lệnh theo quyền đã đăng ký và còn hiệu lực. Một chỉ thị được xác thực hợp lệ nhưng vượt hạn mức vẫn phải bị từ chối hoặc chuyển phê duyệt bổ sung; xác thực người gửi không thay thế kiểm tra hạn mức và số dư.

### 2.3. Phạm vi ủy quyền không thay thế nghĩa vụ kiểm soát của ngân hàng

Đơn vị có thể chịu trách nhiệm xác minh danh sách người nhận và mục đích chi, nhưng ngân hàng vẫn phải thực hiện các kiểm tra thuộc nghĩa vụ của mình như xác thực chỉ thị, kiểm tra tài khoản, kiểm soát giao dịch và nghĩa vụ tuân thủ. Không được dùng điều khoản “đơn vị tự chịu mọi trách nhiệm” để bỏ qua kiểm soát bắt buộc của ngân hàng.

## 3. Thỏa thuận về dịch vụ thu hộ

### 3.1. Cách nhận diện khoản thu

Đơn vị và ngân hàng cần thống nhất khóa nhận diện để ghép khoản tiền với nghĩa vụ phải thu. Có thể sử dụng:

- Mã khách hàng/mã hợp đồng.
- Mã hóa đơn hoặc mã kỳ thanh toán.
- Tài khoản định danh riêng cho khách hàng/hóa đơn.
- Mã QR hoặc mã thanh toán chứa số tiền và tham chiếu.
- Nội dung chuyển khoản theo định dạng quy định.

Khóa nhận diện phải đủ để phân biệt các hóa đơn của cùng khách hàng và các khoản thu cùng số tiền. Không nên chỉ dựa vào tên người nộp hoặc số tiền, vì nhiều khách hàng có thể thanh toán cùng số tiền và một khách hàng có thể có nhiều hóa đơn giống nhau.

### 3.2. Quy tắc chấp nhận số tiền

Thỏa thuận phải nêu rõ:

- Chỉ nhận đúng số tiền hóa đơn hay chấp nhận thanh toán thiếu/thừa.
- Có cho phép thanh toán một phần và nhiều lần không.
- Có cho phép một lần chuyển tiền thanh toán nhiều hóa đơn không.
- Có cho phép một hóa đơn được thanh toán bởi nhiều người nộp không.
- Xử lý tiền thừa, thiếu, không có mã tham chiếu hoặc sai mã ra sao.
- Thời điểm ghi nhận khoản phải thu đã được thanh toán.

Nếu đơn vị chấp nhận thanh toán một phần, báo cáo phải chỉ rõ số tiền đã thu, số tiền còn phải thu và số tiền chưa phân bổ. Nếu không chấp nhận, khoản tiền sai số tiền cần chuyển xử lý ngoại lệ hoặc hoàn trả theo thỏa thuận; không tự gán sang hóa đơn khác.

### 3.3. Thời điểm ngân hàng xác nhận đã thu

Thỏa thuận phải phân biệt các mốc:

| Mốc | Ý nghĩa |
|---|---|
| Người nộp khởi tạo thanh toán | Người nộp bắt đầu giao dịch; ngân hàng chưa chắc đã nhận tiền. |
| Ngân hàng tiếp nhận chỉ thị | Có dữ liệu thanh toán nhưng chưa chắc đã quyết toán. |
| Tiền được ghi nhận vào tài khoản ngân hàng | Có bằng chứng tiền thực nhận hoặc bút toán ghi Có phù hợp. |
| Khoản thu được phân bổ cho đơn vị | Mã khách hàng/hóa đơn được ghép đúng và khoản thu được ghi nhận vào báo cáo. |
| Ngân hàng quyết toán cho đơn vị | Tiền được chuyển vào tài khoản quyết toán hoặc được bù trừ theo thỏa thuận. |

Biên lai thanh toán cho người nộp phải phản ánh đúng trạng thái. Nếu tiền mới được tiếp nhận nhưng chưa quyết toán, không phát hành xác nhận như thể nghĩa vụ đã được tất toán hoàn toàn nếu cơ chế thanh toán không cho phép.

### 3.4. Phân bổ khoản thu và sai lệch

Đơn vị cần cung cấp danh mục hóa đơn/mã khách hàng và quy tắc phân bổ. Ngân hàng trả lại tối thiểu mã giao dịch, mã tham chiếu, số tiền, đồng tiền, thời điểm, trạng thái và mã hóa đơn đã ghép. Nếu không ghép được, khoản tiền phải được đưa vào danh sách chờ phân bổ.

Các trường hợp phải có quy tắc riêng:

- Không có mã hóa đơn hoặc mã không tồn tại.
- Mã hợp lệ nhưng hóa đơn đã thanh toán đủ.
- Một khoản tiền khớp nhiều hóa đơn.
- Số tiền lớn hơn hoặc nhỏ hơn số phải thu.
- Một hóa đơn nhận nhiều khoản thanh toán độc lập.
- Khoản thu bị trả lại hoặc đảo sau khi đã báo cáo cho đơn vị.

## 4. Thỏa thuận về dịch vụ chi hộ

### 4.1. Nguồn tiền chi hộ

Thỏa thuận phải nêu ngân hàng chi tiền từ nguồn nào:

- Ghi Nợ trực tiếp tài khoản thanh toán của đơn vị cho từng lệnh.
- Đơn vị nộp tiền trước vào tài khoản tài trợ/tiền gửi chuyên dùng.
- Ngân hàng sử dụng hạn mức đã cấp theo hợp đồng tín dụng hoặc thỏa thuận riêng.
- Kết hợp nhiều nguồn theo thứ tự ưu tiên đã xác định.

Không được hiểu ngân hàng có nghĩa vụ chi hộ vô điều kiện chỉ vì đơn vị đã gửi tệp lệnh. Ngân hàng chỉ thực hiện khi lệnh hợp lệ, tài khoản nguồn/hạn mức đủ điều kiện và các kiểm tra bắt buộc đã đạt.

### 4.2. Tài khoản nguồn và số dư khả dụng

Nếu chi trực tiếp từ tài khoản đơn vị, ngân hàng kiểm tra số dư khả dụng sau khoản giữ, phong tỏa và các lệnh đã dành tiền. Nếu dùng tài khoản tài trợ, thỏa thuận cần xác định thời điểm tiền được coi là đã vào nguồn chi, số dư tối thiểu và cách xử lý thiếu tiền.

Với lệnh chi theo lô, cần quy định:

- Lô được xử lý tất cả hoặc không có gì hay cho phép thành công một phần.
- Nếu thiếu tiền, ngân hàng từ chối cả lô, dừng từ một dòng cụ thể hay chi theo thứ tự ưu tiên.
- Cách xác định thứ tự ưu tiên và cách thông báo các dòng chưa chi.
- Khoản tiền đã dành cho lô có được giải phóng khi lô thất bại không.
- Thời điểm ghi Nợ tài khoản đơn vị và thời điểm người nhận được ghi Có.

Không tự ý lấy tiền từ tài khoản khác của cùng đơn vị nếu thỏa thuận không cho phép và người có thẩm quyền chưa phê duyệt nguồn thay thế.

### 4.3. Danh sách người nhận và kiểm tra trước khi chi

Đơn vị phải cung cấp dữ liệu người nhận đủ để thực hiện chi: tên, số tài khoản/IBAN nếu có, ngân hàng, loại tiền, số tiền, nội dung và mã tham chiếu. Thỏa thuận cần xác định trách nhiệm cập nhật danh sách, xác minh thay đổi tài khoản và kiểm soát người thụ hưởng mới.

Ngân hàng kiểm tra định dạng, trạng thái tài khoản, điều kiện nhận tiền và các kiểm soát bắt buộc. Việc ngân hàng chấp nhận tệp không có nghĩa mọi dòng đều đã được chi; kết quả phải được trả theo từng dòng và theo trạng thái tổng thể của lô.

### 4.4. Thời điểm hoàn tất chi hộ

Thỏa thuận cần phân biệt:

- Lệnh đã được tiếp nhận.
- Lệnh đã được xác thực và chấp nhận.
- Tiền đã được dành hoặc ghi Nợ tài khoản nguồn.
- Lệnh đã gửi đến hệ thống thanh toán/ngân hàng nhận.
- Ngân hàng nhận đã ghi Có người thụ hưởng.
- Lệnh thất bại, bị từ chối hoặc đang tra soát.

Không coi một lệnh là “đã chi thành công” chỉ vì ngân hàng đã ghi Nợ tài khoản đơn vị. Nếu tiền đang trên đường thanh toán hoặc chưa có xác nhận cuối cùng, trạng thái phải phản ánh rõ chặng đang xử lý.

## 5. Luồng tiền và tài khoản quyết toán

### 5.1. Luồng thu hộ

Một luồng thu hộ điển hình:

```text
Người nộp tiền
    -> Ngân hàng tiếp nhận khoản thu
    -> Tài khoản phải trả/thu hộ chờ quyết toán (nếu cần)
    -> Đối soát mã khách hàng/hóa đơn
    -> Tài khoản của đơn vị thu hộ
    -> Đơn vị ghi giảm công nợ khách hàng
```

Nếu khoản thu được ghi Có trực tiếp vào tài khoản đơn vị, có thể không cần tài khoản chờ riêng. Nếu ngân hàng nhận tiền trước rồi mới quyết toán theo lô, phải theo dõi nghĩa vụ phải trả đơn vị và từng khoản thu chưa phân bổ.

### 5.2. Luồng chi hộ

Một luồng chi hộ điển hình:

```text
Đơn vị lập và phê duyệt lệnh chi
    -> Ngân hàng xác thực quyền, hạn mức và nguồn tiền
    -> Dành tiền/ghi Nợ tài khoản đơn vị
    -> Hệ thống thanh toán hoặc ngân hàng nhận
    -> Ghi Có người thụ hưởng
    -> Trả kết quả từng dòng và đối soát với đơn vị
```

Nếu lệnh thất bại sau khi ghi Nợ, tiền phải được theo dõi trên tài khoản chuyển tiền chờ hoặc khoản phải trả hoàn theo chính sách. Chỉ ghi Có lại tài khoản đơn vị khi có bằng chứng tiền được hoàn hoặc có căn cứ hoàn ứng được phê duyệt.

### 5.3. Tài khoản chuyên dùng và tách biệt tiền

Nếu sử dụng tài khoản thu hộ hoặc tài khoản tài trợ chi hộ riêng, thỏa thuận cần xác định:

- Chủ tài khoản pháp lý và người có quyền giao dịch.
- Mục đích sử dụng, phạm vi ghi Nợ/Ghi Có và giới hạn giao dịch.
- Tiền thuộc quyền lợi của đơn vị, người nộp hay người thụ hưởng tại từng giai đoạn.
- Cách tách tiền của nhiều đơn vị hoặc nhiều chương trình.
- Cơ chế phong tỏa, giữ lại, dự phòng hoặc bù trừ nếu có.
- Cách xử lý khi hợp đồng chấm dứt nhưng vẫn còn tiền chờ phân bổ/chi trả.

Không dùng số dư tổng của tài khoản chung để thay thế sổ chi tiết theo từng đơn vị. Mỗi khoản thu/chi phải truy nguyên được về mã đơn vị, mã khách hàng/người nhận và chỉ thị tương ứng.

## 6. Bút toán kế toán và biến động số dư

Tên tài khoản dưới đây mang tính mô tả. Hệ thống tài khoản thực tế phụ thuộc phương thức thanh toán, cấu trúc tài khoản khách hàng và chính sách kế toán của ngân hàng.

### 6.1. Thu hộ: nhận tiền và ghi nhận khoản phải trả đơn vị

Giả sử khách hàng thanh toán hóa đơn 2.000.000 đồng cho Công ty Điện lực X qua tài khoản tại cùng ngân hàng. Ngân hàng ghi Nợ nghĩa vụ tiền gửi của người nộp và ghi Có khoản phải trả đơn vị thu hộ:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả người nộp | Phải trả đơn vị thu hộ | 2.000.000 |

Nếu người nộp chuyển từ ngân hàng khác, tài khoản đối ứng Nợ có thể là tài khoản quyết toán/tiền gửi tại ngân hàng đại lý thay vì nghĩa vụ tiền gửi của người nộp tại ngân hàng nhận. Bản chất là ngân hàng ghi nhận tài sản tiền đã nhận và nghĩa vụ phải trả đơn vị khi đủ điều kiện.

### 6.2. Thu hộ: quyết toán ròng sau phí

Giả sử ngân hàng thu hộ 2.000.000 đồng, phí dịch vụ do đơn vị chịu là 10.000 đồng và thuế trên phí minh họa là 1.000 đồng. Ngân hàng quyết toán ròng 1.989.000 đồng vào tài khoản đơn vị:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả đơn vị thu hộ | | 2.000.000 |
| | Nghĩa vụ tiền gửi phải trả đơn vị | 1.989.000 |
| | Doanh thu phí dịch vụ | 10.000 |
| | Thuế phải nộp | 1.000 |
| **Tổng** | | **2.000.000** |

Đơn vị cần nhận báo cáo thể hiện tổng thu 2 triệu, phí 10.000, thuế 1.000 và tiền thực quyết toán 1.989.000. Không chỉ gửi số ròng mà bỏ mất khả năng đối chiếu số tiền khách hàng đã thanh toán.

### 6.3. Chi hộ từ tài khoản của đơn vị

Đơn vị Y yêu cầu ngân hàng chuyển 30.000.000 đồng cho ba người nhận, mỗi người 10.000.000 đồng. Nếu các tài khoản nhận đều ở cùng ngân hàng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả đơn vị Y | | 30.000.000 |
| | Nghĩa vụ tiền gửi phải trả người nhận 1 | 10.000.000 |
| | Nghĩa vụ tiền gửi phải trả người nhận 2 | 10.000.000 |
| | Nghĩa vụ tiền gửi phải trả người nhận 3 | 10.000.000 |
| **Tổng Nợ** | **Tổng Có** | **30.000.000** |

Nếu người nhận ở ngân hàng khác, chân Có ban đầu có thể là phải trả chuyển tiền/clearing; khi quyết toán, ngân hàng ghi Nợ tài khoản thanh toán liên ngân hàng/Nostro và ghi Có tài khoản clearing tương ứng. Trạng thái chi thành công phải dựa trên bằng chứng theo quy tắc của kênh thanh toán.

### 6.4. Phí chi hộ

Nếu đơn vị chịu phí 5.000 đồng cho lô chi, ngân hàng có thể ghi Nợ tài khoản đơn vị 30.005.000 đồng và ghi Có 30 triệu cho người nhận, 5.000 đồng vào doanh thu phí (cộng thuế nếu có). Nếu phí thu theo từng dòng, tổng phí phải bằng số phí của từng dòng được tính theo biểu phí.

Phí dịch vụ của ngân hàng phải tách khỏi số tiền chi cho người thụ hưởng. Không giảm số tiền người nhận nếu hợp đồng quy định đơn vị chịu phí toàn bộ. Nếu người nhận chịu phí, số tiền thực nhận và khoản khấu trừ phải được thể hiện rõ trên báo cáo.

### 6.5. Lệnh chi thất bại sau khi đã ghi Nợ

Nếu ngân hàng đã ghi Nợ đơn vị nhưng ngân hàng nhận từ chối, khoản tiền có thể được ghi Có vào tài khoản chuyển tiền chờ hoặc khoản phải trả hoàn. Khi tiền thực sự quay về, ngân hàng ghi Nợ khoản chờ và ghi Có lại nghĩa vụ tiền gửi của đơn vị theo số tiền được hoàn.

Không xóa bút toán ghi Nợ ban đầu. Bút toán hoàn phải có mã tham chiếu lệnh chi gốc, lý do, số tiền, phí bị khấu trừ và thời điểm tiền thực nhận. Nếu hoàn một phần, phần còn lại tiếp tục ở trạng thái chờ hoặc tra soát.

## 7. Phí, thuế và cách quyết toán

### 7.1. Cấu phần phí phải thống nhất

Thỏa thuận cần xác định phí theo:

- Mỗi giao dịch thu/chi.
- Mỗi hóa đơn hoặc mã thanh toán.
- Mỗi dòng trong tệp chi.
- Mỗi lô giao dịch.
- Tỷ lệ trên số tiền giao dịch, có mức tối thiểu/tối đa.
- Gói dịch vụ hoặc mức phí theo sản lượng.

Phải quy định cách làm tròn, loại tiền tính phí, thuế, phí của ngân hàng khác, phí tra soát, phí hoàn và điều kiện miễn/giảm. Không được tự thay đổi phí giữa kỳ nếu không có cơ chế thông báo và chấp thuận theo hợp đồng.

### 7.2. Ai chịu phí?

Đối với thu hộ, phí có thể do đơn vị chịu, người nộp chịu hoặc được chia theo thỏa thuận. Đối với chi hộ, phí thường được trích từ tài khoản đơn vị hoặc khấu trừ từ khoản chi nếu đơn vị đã chỉ định và người nhận được thông báo rõ.

Thỏa thuận cần chỉ rõ:

- Tài khoản nào bị ghi Nợ phí.
- Phí được thu trước, cùng lúc hay cuối kỳ.
- Phí có được trừ trực tiếp khỏi khoản phải trả đơn vị không.
- Phí của ngân hàng trung gian/đối tác có được khấu trừ không.
- Cách xử lý khi giao dịch thất bại hoặc hoàn tiền.

### 7.3. Quyết toán gộp hay từng giao dịch

Ngân hàng và đơn vị có thể thỏa thuận quyết toán từng giao dịch, theo lô, theo ngày hoặc theo chu kỳ. Dù quyết toán gộp, báo cáo chi tiết phải giữ được từng khoản thu/chi. Tổng tiền ròng cần giải thích được từ tổng tiền gốc, phí, thuế, hoàn trả, điều chỉnh và các khoản giữ lại được phép.

Nếu có khoản dự phòng hoặc giữ lại để xử lý hoàn/tra soát, cần nêu tỷ lệ/số tiền, căn cứ, thời hạn giải phóng và điều kiện sử dụng. Không giữ tiền vô thời hạn mà không có căn cứ trong thỏa thuận hoặc pháp luật.

## 8. Đối soát và báo cáo giữa hai bên

### 8.1. Dữ liệu báo cáo thu hộ

Báo cáo thu hộ nên có:

- Mã giao dịch ngân hàng và mã tham chiếu người nộp.
- Mã đơn vị, mã khách hàng, mã hóa đơn/kỳ thanh toán.
- Số tiền, loại tiền, phí/thuế và số tiền ròng.
- Thời điểm nhận tiền, ngày giá trị và thời điểm phân bổ.
- Kênh thanh toán, tài khoản nhận và ngân hàng nguồn nếu có.
- Trạng thái: đã nhận, chờ phân bổ, đã quyết toán, hoàn/đảo hoặc tra soát.

### 8.2. Dữ liệu báo cáo chi hộ

Báo cáo chi hộ nên có:

- Mã lô, mã dòng và mã chỉ thị gốc.
- Tài khoản nguồn, người lập, người duyệt và thời điểm phê duyệt.
- Tên/số tài khoản/ngân hàng người nhận.
- Số tiền yêu cầu, phí, số tiền thực chi và loại tiền.
- Trạng thái từng dòng: chờ, được chấp nhận, đã ghi Nợ, đã gửi, thành công, thất bại, hoàn hoặc tra soát.
- Mã tham chiếu thanh toán và bút toán liên quan.
- Lý do từ chối/hoàn và thời hạn xử lý.

### 8.3. Quy tắc khớp dữ liệu

Đối soát cần so sánh ít nhất ba nguồn: báo cáo giao dịch của ngân hàng, sao kê tài khoản quyết toán và sổ công nợ/sổ chi của đơn vị. Các tổng số phải cân bằng theo loại tiền và chu kỳ:

\[
ClosingPayable = OpeningPayable + Collections - Settlements - Refunds - AuthorizedAdjustments
\]

Đối với chi hộ:

\[
ClosingUnpaid = OpeningFunding + NewFunding - SuccessfulDisbursements - Fees - ReturnedFunds
\]

Đây là công thức quản lý số dư theo nghiệp vụ; cần điều chỉnh theo cách ngân hàng ghi nhận tiền tài trợ, khoản chi đang chờ và khoản hoàn. Không cộng khoản đã ghi Nợ/đã chi thành công vào số tiền chưa chi.

### 8.4. Thời hạn đối soát và xử lý sai lệch

Thỏa thuận cần quy định thời điểm ngân hàng gửi báo cáo, thời hạn đơn vị xác nhận, thời gian khiếu nại và cấp xử lý. Mỗi sai lệch phải có mã giao dịch, số tiền, loại tiền, nguyên nhân dự kiến, tài liệu chứng minh, người phụ trách và thời hạn.

Không tự bù trừ khoản thừa của giao dịch này với khoản thiếu của giao dịch khác nếu chưa có căn cứ và phê duyệt. Nếu báo cáo ngân hàng và sổ đơn vị khác nhau, phải xác định khoản nào đã nhận tiền, khoản nào đã ghi sổ, khoản nào đang chờ phân bổ hoặc hoàn trả.

## 9. Quy tắc xử lý giao dịch trùng, gửi lại và thanh toán nhiều lần

### 9.1. Gửi lại cùng chỉ thị chi hộ

Đơn vị gửi tệp lệnh PAY-100 gồm 100 dòng. Ngân hàng đã xử lý thành công 100 dòng nhưng đơn vị không nhận được phản hồi và gửi lại PAY-100 với cùng mã lô và nội dung.

Kết quả đúng:

- Ngân hàng tra cứu mã lô PAY-100 và trả trạng thái/báo cáo đã có.
- Không ghi Nợ tài khoản đơn vị lần thứ hai.
- Không chuyển tiền lại cho 100 người nhận.
- Không thu phí giao dịch lần hai.
- Nếu lô đang xử lý một phần, tiếp tục xử lý các dòng chưa hoàn tất theo mã gốc; không tạo lại các dòng đã thành công.

### 9.2. Hai lệnh chi độc lập

Đơn vị gửi PAY-101 chi 10 triệu cho nhân viên A và PAY-102 chi 10 triệu cho nhân viên A, với hai kỳ thanh toán hoặc hai nghĩa vụ riêng, mỗi lệnh có phê duyệt và mã riêng. Đây là hai khoản chi độc lập. Nếu tài khoản nguồn đủ số dư và các điều kiện đạt, ngân hàng có thể ghi Nợ tổng 20 triệu và chuyển hai khoản riêng.

Không gộp hai lệnh chỉ vì cùng người nhận và cùng số tiền. Ngược lại, không coi PAY-100 gửi lại là lệnh chi mới chỉ vì ngân hàng nhận được tệp thêm lần nữa.

### 9.3. Gửi lại thông điệp thu hộ và hai lần thanh toán thật

Một thông điệp xác nhận thu hộ có thể được gửi lại do lỗi kết nối. Nếu cùng mã giao dịch và chỉ có một khoản tiền thực nhận, ngân hàng chỉ ghi nhận một khoản thu. Tuy nhiên, người nộp có thể thực sự thanh toán hai lần cho cùng một hóa đơn, mỗi lần có mã giao dịch và khoản tiền quyết toán riêng. Khi đó:

- Ngân hàng ghi nhận hai khoản tiền thực nhận, không tự gộp hoặc xóa một khoản.
- Đơn vị nhận báo cáo hai lần thanh toán và áp dụng quy tắc thanh toán thừa/hoàn tiền.
- Nếu hóa đơn đã tất toán sau lần thứ nhất, lần thứ hai được phân loại là tiền thừa/chưa phân bổ hoặc khoản cần hoàn, theo thỏa thuận.
- Không ghi Có lại cho cùng một khoản tiền chỉ vì một thông điệp được truyền lại.

### 9.4. Khóa nhận diện giao dịch

Thỏa thuận cần định nghĩa mã lô, mã dòng, mã giao dịch ngân hàng, mã hóa đơn và khóa chống xử lý lặp. Không dùng duy nhất tổ hợp tên người nhận + số tiền + ngày giao dịch để nhận diện trùng, vì có thể có hai khoản hợp lệ giống nhau. Nếu mã lô giống nhưng nội dung khác, ngân hàng phải từ chối hoặc chuyển xác minh; không ghi đè dữ liệu lệnh đã được chấp nhận.

## 10. Ngoại lệ và trách nhiệm xử lý

| Tình huống | Trách nhiệm chính | Cách xử lý cần quy định |
|---|---|---|
| Người nộp thiếu/sai mã hóa đơn | Đơn vị cung cấp quy tắc phân bổ; ngân hàng cung cấp dữ liệu nhận tiền | Đưa vào danh sách chờ phân bổ, yêu cầu đơn vị xác minh; không tự gán sang hóa đơn khác. |
| Thu thiếu hoặc thừa tiền | Hai bên theo quy tắc số tiền | Ghi nhận số thực nhận, báo cáo phần chênh và xử lý công nợ/hoàn theo thỏa thuận. |
| Một hóa đơn được thanh toán hai lần | Đơn vị xác nhận nghĩa vụ và quyết định phân bổ/hoàn; ngân hàng xử lý tiền theo chỉ thị hợp lệ | Giữ hai giao dịch riêng, không xóa khoản thứ hai; mở hồ sơ tiền thừa/hoàn. |
| Tệp chi sai định dạng | Đơn vị chịu trách nhiệm dữ liệu gửi; ngân hàng trả lỗi cụ thể | Từ chối tệp hoặc các dòng lỗi theo quy tắc; không âm thầm sửa dữ liệu. |
| Tài khoản người nhận không hợp lệ | Đơn vị cung cấp dữ liệu; ngân hàng kiểm tra khả năng nhận | Từ chối dòng, giữ/giải phóng tiền theo trạng thái và trả mã lỗi. |
| Tài khoản nguồn thiếu tiền | Đơn vị tài trợ nguồn; ngân hàng kiểm tra khả dụng | Từ chối toàn lô hoặc xử lý từng dòng theo cơ chế đã thỏa thuận. |
| Lệnh chi bị gửi lại | Ngân hàng đối chiếu mã lô/mã dòng | Trả trạng thái gốc, không chi tiền lần hai. |
| Hai lệnh chi độc lập cùng người nhận | Đơn vị xác nhận nghĩa vụ và phê duyệt riêng | Xử lý riêng từng mã; kiểm tra cộng dồn số dư và hạn mức. |
| Ngân hàng đã ghi Nợ nhưng người nhận chưa được ghi Có | Ngân hàng theo dõi clearing và trạng thái đối tác; đơn vị phối hợp khi cần | Không báo hoàn tất; tra soát theo mã gốc. |
| Lệnh chi thất bại, tiền hoàn về | Ngân hàng đối soát tiền thực nhận; đơn vị xác nhận cách xử lý tiếp | Ghi Có lại nguồn theo căn cứ, báo số tiền/phí và trạng thái. |
| Báo cáo thu hộ khác sao kê | Hai bên cùng đối chiếu | Tách khoản đã nhận, khoản chờ, khoản hoàn và phí; không tự bù trừ. |
| Ngân hàng gửi báo cáo trễ | Ngân hàng | Cảnh báo theo SLA, gửi báo cáo thay thế có phiên bản và lưu lịch sử. |
| Đơn vị gửi khiếu nại quá hạn | Hai bên theo điều khoản | Xử lý theo thời hạn khiếu nại; trường hợp ngoại lệ theo pháp luật/hợp đồng. |
| Nghi ngờ gian lận hoặc giao dịch bất thường | Mỗi bên theo nghĩa vụ của mình; ngân hàng thực hiện kiểm soát ngân hàng | Tạm dừng/giữ giao dịch theo căn cứ, chuyển cấp và lưu bằng chứng. |
| Rò rỉ dữ liệu người nộp/người nhận | Bên phát sinh sự cố và bên nhận thông báo | Kích hoạt quy trình sự cố, giới hạn truy cập, thông báo theo nghĩa vụ pháp lý/hợp đồng. |

Thỏa thuận cần có cơ chế phân định trách nhiệm nhưng không nên quy định mọi sai lệch mặc nhiên do một bên chịu. Trách nhiệm cần dựa trên nguyên nhân: dữ liệu đầu vào, xác thực chỉ thị, lỗi xử lý ngân hàng, lỗi hệ thống đối tác, gian lận, thông tin người nhận sai hoặc nghĩa vụ cơ sở của đơn vị.

## 11. SLA, vận hành và quản lý thay đổi

### 11.1. SLA cần đo theo từng chặng

Thỏa thuận nên quy định các chỉ tiêu:

- Thời gian tiếp nhận và xác nhận tệp/chỉ thị.
- Thời gian kiểm tra định dạng, quyền, số dư và hạn mức.
- Thời gian ghi nhận khoản thu và trả trạng thái cho đơn vị.
- Thời gian thực hiện chi sau khi lệnh hợp lệ và nguồn tiền sẵn sàng.
- Thời gian gửi báo cáo, đối soát và phản hồi tra soát.
- Thời gian xử lý hoàn trả và giải phóng khoản tiền chờ.
- Tỷ lệ sẵn sàng kênh/API, tỷ lệ xử lý đúng hạn và tỷ lệ giao dịch cần xử lý thủ công.

Theo dõi P95/P99 cho các luồng có khối lượng lớn, đồng thời phân biệt thời gian xử lý nội bộ với thời gian phụ thuộc ngân hàng khác. Một khoản chi đã được ngân hàng gửi đi nhưng chờ ngân hàng nhận không nên được đo như thời gian xử lý nội bộ của ngân hàng gửi nếu hợp đồng đã tách rõ các chặng.

### 11.2. Cut-off, ngày nghỉ và lịch quyết toán

Thỏa thuận phải nêu giờ nhận lệnh cuối ngày, ngày làm việc, lịch nghỉ, ngày giá trị và cách xử lý tệp gửi sau cut-off. Nếu quyết toán theo ngày, cần quy định lệnh nhận sau cut-off được đưa vào chu kỳ nào. Nếu có nhiều loại tiền, mỗi loại tiền có thể có lịch và thời điểm quyết toán khác nhau.

### 11.3. Sự cố và gián đoạn dịch vụ

Hai bên cần thống nhất đầu mối liên hệ, cấp độ sự cố, cách thông báo, thời gian cập nhật, phương án xử lý giao dịch đang dở và cơ chế khôi phục. Khi kênh bị gián đoạn:

- Không gửi lại lệnh bằng mã mới khi chưa xác định trạng thái mã cũ.
- Giữ danh sách giao dịch đã nhận, đã ghi Nợ, đã chi hoặc đang chờ.
- Đối chiếu lại sau khi hệ thống phục hồi.
- Xác định giao dịch nào cần tiếp tục, giao dịch nào đã hoàn tất và giao dịch nào phải hoàn.

### 11.4. Thay đổi tài khoản, người ký và cấu hình

Thay đổi tài khoản quyết toán, tài khoản nguồn, người ký, người nhận báo cáo, biểu phí, mẫu tệp hoặc API phải có yêu cầu hợp lệ, xác minh người có thẩm quyền, thời điểm hiệu lực và kiểm thử theo thỏa thuận. Không áp dụng thay đổi tài khoản nhận tiền chỉ dựa trên email không xác thực hoặc yêu cầu từ người không có quyền.

## 12. Dữ liệu, bảo mật và tuân thủ

Thỏa thuận cần quy định loại dữ liệu được trao đổi, mục đích sử dụng, quyền truy cập, thời hạn lưu trữ, bảo mật, mã hóa, xử lý sự cố và xóa/hoàn trả dữ liệu khi chấm dứt. Dữ liệu có thể gồm tên, số tài khoản, mã khách hàng, hóa đơn, số tiền, nội dung giao dịch và thông tin định danh.

Hai bên cần xác định:

- Bên nào là bên kiểm soát/xử lý dữ liệu theo pháp luật áp dụng.
- Dữ liệu nào ngân hàng được nhận từ đơn vị và dữ liệu nào được trả lại.
- Người dùng nào được xem báo cáo và mức độ che thông tin tài khoản.
- Kênh truyền tệp/API, xác thực, mã hóa và kiểm soát truy cập.
- Thời hạn lưu chứng từ và cách cung cấp cho kiểm toán/cơ quan có thẩm quyền.
- Quy trình thông báo và phối hợp khi xảy ra rò rỉ hoặc truy cập trái phép.

Đơn vị phải cung cấp thông tin chính xác và phối hợp khi ngân hàng yêu cầu làm rõ giao dịch. Ngân hàng vẫn thực hiện nghĩa vụ KYC/AML, sàng lọc, lưu trữ và báo cáo theo quy định; không chuyển toàn bộ nghĩa vụ này sang đơn vị bằng điều khoản hợp đồng.

## 13. Kiểm soát rủi ro, tra soát và trách nhiệm bồi hoàn

### 13.1. Rủi ro thu hộ

Các rủi ro gồm ghi nhận nhầm hóa đơn, thu trùng, tiền chưa được quyết toán, tiền thừa chưa phân bổ, hoàn sai người nộp hoặc đơn vị ghi giảm công nợ trước khi có bằng chứng thu. Thỏa thuận cần xác định bằng chứng nào đủ để đơn vị ghi nhận khoản phải thu đã thanh toán và ai chịu trách nhiệm khi mã tham chiếu sai.

### 13.2. Rủi ro chi hộ

Các rủi ro gồm lệnh giả mạo, thay đổi tài khoản người nhận, chi trùng do gửi lại tệp, chi vượt số dư, người nhận không hợp lệ, hoàn tiền chậm và sai phân bổ phí. Cần quy định xác thực người gửi, phê duyệt, hạn mức, danh sách người nhận tin cậy, kiểm tra thay đổi dữ liệu và xử lý lệnh bất thường.

### 13.3. Cơ chế tra soát

Thỏa thuận cần xác định ai có quyền mở tra soát, thời hạn gửi, thông tin tối thiểu, đầu mối phản hồi và cấp giải quyết. Hồ sơ tra soát phải có mã giao dịch, mã lô/dòng, tài khoản, số tiền, ngày giờ, trạng thái, chứng từ và yêu cầu cụ thể.

Nếu giao dịch chưa rõ kết quả, không hoàn tiền hoặc ghi Nợ lại chỉ vì chưa nhận được phản hồi. Cần đối chiếu sổ cái, tài khoản thanh toán, clearing, sao kê và trạng thái ngân hàng nhận trước khi đưa ra kết luận.

### 13.4. Phân định trách nhiệm và giới hạn bồi hoàn

Điều khoản trách nhiệm cần làm rõ:

- Thiệt hại do đơn vị cung cấp sai dữ liệu hoặc chỉ thị không có thẩm quyền.
- Thiệt hại do ngân hàng xử lý sai chỉ thị hợp lệ hoặc ghi sổ sai.
- Thiệt hại do hệ thống/ngân hàng bên thứ ba và quy trình phối hợp tra soát.
- Trách nhiệm khi một bên chậm thông báo hoặc không cung cấp chứng từ.
- Cách tính tổn thất trực tiếp, chi phí tra soát và phí hoàn trả.
- Trường hợp miễn/giảm trách nhiệm theo pháp luật và hợp đồng.

Không dùng giới hạn trách nhiệm để loại trừ nghĩa vụ không được phép loại trừ theo pháp luật. Cơ chế bồi hoàn phải tách khỏi việc tự ý ghi Nợ/Ghi Có tài khoản khách hàng; mọi điều chỉnh tài chính cần có căn cứ và phê duyệt.

## 14. Chấm dứt thỏa thuận và xử lý giao dịch còn tồn

Thỏa thuận cần nêu thời hạn, gia hạn, quyền chấm dứt, thời gian báo trước và các trường hợp chấm dứt ngay theo căn cứ. Khi chấm dứt, hai bên cần xử lý:

- Dừng tiếp nhận lệnh mới từ thời điểm hiệu lực.
- Hoàn tất hoặc hủy các lệnh đang chờ theo trạng thái thực tế.
- Đối soát số dư phải trả thu hộ, tiền tài trợ chi hộ và khoản hoàn đang chờ.
- Trả lại hoặc chuyển số dư theo chỉ thị hợp lệ và căn cứ pháp lý.
- Giải phóng khoản giữ/dự phòng khi đủ điều kiện.
- Cung cấp báo cáo cuối cùng và lưu chứng từ theo thời hạn.
- Thu hồi quyền truy cập, chứng thư số, khóa API và tài khoản người dùng.
- Tiếp tục xử lý khiếu nại, tra soát và nghĩa vụ bảo mật sau chấm dứt.

Không đóng tài khoản chuyên dùng hoặc xóa cấu hình khi còn khoản tiền chưa phân bổ, khoản chi chưa rõ kết quả hoặc nghĩa vụ hoàn trả chưa tất toán.

## 15. Ví dụ thực hành: thỏa thuận thu hộ hóa đơn và chi hộ hoàn tiền

### 15.1. Bối cảnh

Ngân hàng A ký thỏa thuận với Công ty Dịch vụ Đô thị X để thu hộ hóa đơn dịch vụ và chi hộ các khoản hoàn tiền cho khách hàng. Hai bên thống nhất các giả định sau:

| Thuộc tính | Điều khoản giả định |
|---|---|
| Dịch vụ thu hộ | Thu hóa đơn theo mã khách hàng và mã hóa đơn qua chuyển khoản/QR/tài khoản định danh. |
| Dịch vụ chi hộ | Hoàn tiền cho khách hàng theo tệp lệnh được hai cấp của công ty phê duyệt. |
| Tài khoản quyết toán thu | Tài khoản VND đứng tên Công ty X tại Ngân hàng A. |
| Tài khoản nguồn chi | Tài khoản VND của Công ty X; chỉ chi khi số dư khả dụng đủ. |
| Chu kỳ quyết toán thu | Mỗi ngày làm việc, sau khi đối soát giao dịch và phí. |
| Lệnh chi | Theo lô; mỗi dòng có mã hoàn và mã khách hàng riêng. |
| Xử lý lô chi | Cho phép xử lý từng dòng; dòng lỗi được trả trạng thái riêng, không chặn các dòng hợp lệ khác. |
| Phí thu hộ | 0,5% số tiền thu, đơn vị chịu; thuế minh họa 10% trên phí. |
| Phí chi hộ | 2.000 đồng/dòng thành công, đơn vị chịu; thuế minh họa 10% trên phí. |
| SLA | Báo cáo giao dịch trong chu kỳ cuối ngày; lệnh chi hợp lệ được xử lý trong thời hạn dịch vụ đã thống nhất, không tính thời gian chờ ngân hàng ngoài. |
| Chống trùng | Mã giao dịch thu và mã lô/mã dòng chi duy nhất; retry cùng mã trả trạng thái gốc. |

Đây là giả định học tập, không phải biểu phí hay SLA chuẩn của thị trường.

### 15.2. Ca thu hộ

Trong ngày, ngân hàng nhận ba khoản thanh toán đã quyết toán:

| Mã thu | Mã hóa đơn | Người nộp | Số tiền |
|---|---|---|---:|
| COL-01 | INV-101 | Khách hàng A | 1.000.000 |
| COL-02 | INV-102 | Khách hàng B | 2.000.000 |
| COL-03 | INV-103 | Khách hàng C | 1.000.000 |
| **Tổng** | | | **4.000.000** |

Phí thu hộ là 0,5% × 4.000.000 = 20.000 đồng. Thuế giả định là 2.000 đồng. Tiền quyết toán ròng cho Công ty X là 3.978.000 đồng.

| Cấu phần | Số tiền |
|---|---:|
| Tổng tiền thu hộ | 4.000.000 |
| Phí ngân hàng | 20.000 |
| Thuế trên phí | 2.000 |
| Tiền quyết toán ròng | **3.978.000** |

Ngân hàng gửi báo cáo ba giao dịch riêng, không chỉ gửi tổng 3.978.000 đồng. Công ty X đối chiếu từng mã hóa đơn và ghi giảm công nợ tương ứng. Nếu COL-02 được gửi lại do mất phản hồi, báo cáo vẫn chỉ có một khoản thu 2 triệu. Nếu khách hàng B thực sự thanh toán hai lần, phải có hai mã giao dịch và hai khoản tiền thực nhận; khoản thứ hai được đưa vào quy trình tiền thừa/hoàn theo chính sách của Công ty X.

### 15.3. Ca chi hộ

Ngày tiếp theo, Công ty X gửi lô PAY-501 gồm ba khoản hoàn tiền:

| Mã dòng | Người nhận | Tài khoản | Số tiền | Kết quả |
|---|---|---|---:|---|
| PAY-501-01 | Khách hàng A | A-001 | 500.000 | Thành công |
| PAY-501-02 | Khách hàng B | B-002 | 300.000 | Thành công |
| PAY-501-03 | Khách hàng C | C-003 | 200.000 | Tài khoản không hợp lệ, từ chối |
| **Tổng yêu cầu** | | | **1.000.000** | **800.000 thành công, 200.000 thất bại** |

Phí chi hộ 2.000 đồng/dòng thành công × 2 = 4.000 đồng; thuế giả định 400 đồng. Nếu phí và thuế được trích riêng từ Công ty X, tổng giảm tài khoản nguồn là 804.400 đồng, gồm 800.000 đồng tiền hoàn, 4.000 đồng phí và 400 đồng thuế. Khoản 200.000 đồng của dòng thất bại không được coi là đã chi; nếu đã dành tiền thì phải giải phóng.

Ngân hàng trả báo cáo PAY-501 với trạng thái từng dòng, mã lỗi dòng 03 và chứng từ ghi Nợ/ghi Có tương ứng. Công ty X không được ghi nhận dòng 03 đã hoàn tiền cho khách hàng. Nếu Công ty X sửa tài khoản của khách hàng C và gửi lệnh mới, phải có mã dòng/lệnh mới được phê duyệt; không sửa đè PAY-501-03 đã bị từ chối.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra khả năng thực hiện thỏa thuận thu hộ/chi hộ. Phí, thuế, cut-off, SLA, hạn mức và tên tài khoản phải thay bằng điều khoản đã được hai bên phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CD-01 | Đăng ký đơn vị thu hộ và phạm vi dịch vụ | Chỉ các dịch vụ, kênh, loại tiền và tài khoản đã thỏa thuận được kích hoạt. |
| CD-02 | Người dùng đơn vị gửi lệnh nhưng không có quyền tương ứng | Từ chối; không tạo giao dịch thu/chi hoặc thay đổi số dư. |
| CD-03 | Người lập lệnh chi có quyền tạo nhưng chưa có phê duyệt cần thiết | Lệnh ở trạng thái chờ phê duyệt; chưa ghi Nợ. |
| CD-04 | Lệnh chi vượt hạn mức mỗi giao dịch/ngày | Từ chối hoặc yêu cầu phê duyệt bổ sung theo ma trận quyền. |
| CD-05 | Khoản thu có mã hóa đơn hợp lệ và đúng số tiền | Ghi nhận khoản thu, ghép đúng hóa đơn và trả mã tham chiếu. |
| CD-06 | Khoản thu thiếu mã hóa đơn | Đưa vào chờ phân bổ; không tự gán vào hóa đơn gần giống. |
| CD-07 | Khoản thu thấp hơn số phải thu, đơn vị cho phép thu một phần | Ghi nhận số thực thu và số dư công nợ còn lại. |
| CD-08 | Khoản thu cao hơn số phải thu | Ghi nhận tiền thực nhận; phần thừa vào trạng thái chờ/hoàn theo thỏa thuận. |
| CD-09 | Cùng thông điệp thu hộ được gửi lại cùng mã | Một khoản thu và một lần ghi nhận; retry trả trạng thái gốc. |
| CD-10 | Khách hàng thực sự thanh toán hai lần cho cùng hóa đơn bằng hai giao dịch riêng | Ghi nhận hai khoản tiền thực nhận; khoản thứ hai xử lý theo quy tắc thanh toán thừa/hoàn. |
| CD-11 | Quyết toán thu hộ tổng 4 triệu, phí 20.000 và thuế 2.000 | Tiền ròng cho đơn vị 3.978.000; báo cáo thể hiện đủ cấu phần và từng giao dịch. |
| CD-12 | Đơn vị yêu cầu quyết toán trước khi tiền thực sự được nhận | Chưa quyết toán; trả trạng thái chờ theo bằng chứng thanh toán. |
| CD-13 | Tài khoản nguồn chi hộ không đủ số dư khả dụng | Từ chối toàn lô hoặc dòng theo đúng quy tắc đã ký; không ghi Nợ vượt khả dụng. |
| CD-14 | Tệp chi có một dòng tài khoản không hợp lệ, chính sách xử lý từng dòng | Dòng hợp lệ được xử lý; dòng lỗi bị từ chối và báo lý do; tổng tiền chi đúng. |
| CD-15 | Tệp chi được gửi lại cùng mã lô PAY-501 | Trả trạng thái từng dòng đã có; không chi lại dòng thành công hoặc thu phí lần hai. |
| CD-16 | Hai lệnh chi độc lập cùng người nhận và cùng số tiền | Xử lý riêng nếu có mã, phê duyệt và nghĩa vụ độc lập; mỗi lệnh ghi Nợ một lần. |
| CD-17 | Một lệnh chi bị từ chối sau khi đã dành tiền | Giải phóng khoản dành theo trạng thái; không báo đã chi thành công. |
| CD-18 | Lệnh chi đã ghi Nợ nhưng ngân hàng nhận chưa xác nhận | Theo dõi clearing/tra soát; không ghi Nợ lại hoặc tự hoàn tiền. |
| CD-19 | Lệnh chi thất bại và tiền thực tế hoàn về | Ghi Có lại nguồn theo số tiền thực nhận/căn cứ; phí hoàn được tách riêng. |
| CD-20 | Phí chi hộ tính theo dòng thành công | Chỉ tính phí cho dòng thành công theo biểu phí; dòng thất bại không bị thu nếu điều khoản quy định như vậy. |
| CD-21 | Thay đổi tài khoản quyết toán | Chỉ áp dụng sau xác minh người có thẩm quyền, phê duyệt và ngày hiệu lực. |
| CD-22 | Người ký của đơn vị bị thu hồi ủy quyền | Từ thời điểm hiệu lực, lệnh của người đó bị từ chối. |
| CD-23 | Báo cáo ngân hàng khác sổ công nợ đơn vị | Tạo sai lệch theo mã giao dịch, số tiền, trạng thái và thời hạn; không tự bù trừ. |
| CD-24 | Khoản thu chưa phân bổ tồn qua ngày | Có mã hồ sơ, số tiền, đơn vị phụ trách và SLA xử lý; không mất khỏi báo cáo. |
| CD-25 | Nhiều lệnh thu/chi xử lý đồng thời | Báo cáo P95/P99 theo SLA; số dư, phí và trạng thái từng dòng chính xác. |
| CD-26 | Hệ thống gián đoạn sau khi nhận tệp chi | Tra cứu mã lô gốc; xác định dòng đã xử lý; không gửi lại bằng mã mới trước khi đối soát. |
| CD-27 | Hợp đồng chấm dứt còn khoản thu chờ phân bổ | Tiếp tục theo dõi và quyết toán/hoàn theo điều khoản; không đóng tài khoản treo khi chưa xử lý. |
| CD-28 | Hợp đồng chấm dứt còn lệnh chi chưa rõ kết quả | Giữ hồ sơ và đối soát đến kết quả cuối; thu hồi quyền gửi lệnh mới theo ngày hiệu lực. |
| CD-29 | Có sự cố dữ liệu người nộp/người nhận | Kích hoạt quy trình thông báo, hạn chế truy cập và phối hợp xử lý theo nghĩa vụ. |
| CD-30 | Đối soát cuối ngày giữa ngân hàng và đơn vị | Tổng thu, tổng chi, phí, thuế, hoàn và số dư chờ khớp theo từng loại tiền. |

### 16.1. Tự đối chiếu ca thu hộ

Với ba khoản COL-01, COL-02 và COL-03:

1. Tổng tiền thực nhận là 1.000.000 + 2.000.000 + 1.000.000 = 4.000.000 đồng.
2. Phí 0,5% là 20.000 đồng.
3. Thuế giả định 10% trên phí là 2.000 đồng.
4. Tiền quyết toán ròng cho Công ty X là 4.000.000 - 20.000 - 2.000 = 3.978.000 đồng.
5. Báo cáo phải giữ ba mã thu và ba mã hóa đơn riêng.
6. Retry COL-02 không tạo thêm khoản thu; thanh toán thực tế lần hai phải có bằng chứng tiền và mã giao dịch riêng.

### 16.2. Tự đối chiếu ca chi hộ

Với lô PAY-501:

1. Tổng lệnh chi yêu cầu là 1.000.000 đồng.
2. Hai dòng thành công tổng 800.000 đồng; một dòng 200.000 đồng bị từ chối.
3. Phí hai dòng thành công là 4.000 đồng.
4. Thuế giả định là 400 đồng.
5. Tổng giảm tài khoản nguồn nếu phí/thuế thu riêng cùng lúc là 804.400 đồng.
6. Dòng bị từ chối không được ghi nhận là đã chi; khoản tiền dành cho dòng đó phải được giải phóng nếu đã tạo.
7. Gửi lại PAY-501 không chi lại hai dòng thành công và không thu phí lần hai.

## 17. Checklist trước khi ký và vận hành thỏa thuận

Trước khi kích hoạt dịch vụ, hai bên cần xác nhận:

- [ ] Phạm vi thu hộ/chi hộ, kênh, loại tiền và đối tượng được mô tả rõ.
- [ ] Vai trò ngân hàng, đơn vị, người nộp và người thụ hưởng được phân định.
- [ ] Tài khoản thu hộ, tài khoản quyết toán và nguồn tiền chi hộ đã được đăng ký.
- [ ] Chủ tài khoản, người đại diện, người lập lệnh và người phê duyệt đã được xác minh.
- [ ] Hạn mức mỗi lệnh, mỗi dòng, mỗi lô và theo ngày đã được thống nhất.
- [ ] Khóa nhận diện giao dịch, mã hóa đơn, mã lô và mã dòng đã được định nghĩa.
- [ ] Quy tắc thu thiếu/thừa, thanh toán nhiều lần và khoản chưa phân bổ đã rõ.
- [ ] Quy tắc chi toàn lô/từng dòng, thiếu nguồn tiền và dòng lỗi đã rõ.
- [ ] Thời điểm ghi nhận đã thu, đã chi và hoàn tất quyết toán đã được định nghĩa.
- [ ] Phí, thuế, người chịu phí, thời điểm thu và quyết toán ròng đã được thống nhất.
- [ ] Báo cáo, sao kê, chu kỳ đối soát và thời hạn tra soát đã được quy định.
- [ ] Quy tắc retry cùng mã và hai giao dịch độc lập đã được kiểm tra.
- [ ] Trách nhiệm dữ liệu, bảo mật, KYC/AML và xử lý sự cố được phân định.
- [ ] SLA, cut-off, ngày nghỉ, phương án gián đoạn và đầu mối hỗ trợ đã rõ.
- [ ] Cơ chế chấm dứt và xử lý khoản thu/chi còn tồn đã được quy định.

Thỏa thuận chỉ đủ cơ sở vận hành khi quyền gửi lệnh, nguồn tiền, thời điểm ghi sổ, quy tắc quyết toán, phí và đối soát có thể kiểm tra được bằng chứng từ và số dư. Nếu chưa rõ một khoản thu đã thuộc nghĩa vụ phải trả cho đơn vị hay một khoản chi đã thực sự đến người nhận, phải giữ trạng thái chờ và tra soát; không tự kết luận từ việc tệp đã được nhận hoặc thông báo đã được gửi.
