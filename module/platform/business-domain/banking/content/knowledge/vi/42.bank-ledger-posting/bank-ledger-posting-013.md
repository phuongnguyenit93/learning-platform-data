# Thực hành dựng bộ bút toán cho chuyển tiền, giải ngân và thu nợ

Ghi sổ ngân hàng phải phản ánh đúng bản chất tài sản, nợ phải trả, thu nhập, chi phí và nghĩa vụ thanh toán phát sinh từ từng giao dịch. Một giao dịch ngân hàng thường có nhiều mốc: khách hàng tạo lệnh, ngân hàng tiếp nhận, kiểm tra điều kiện, giữ tiền hoặc hạn mức, phê duyệt, ghi sổ, chuyển qua clearing, nhận xác nhận và đối soát. Không phải mốc nào cũng tạo bút toán kế toán.

Bài này dựng bộ bút toán theo góc nhìn sổ cái của ngân hàng. Điểm quan trọng là phân biệt:

- Tiền gửi khách hàng là **nợ phải trả** của ngân hàng.
- Khoản cho vay khách hàng là **tài sản** của ngân hàng.
- Tiền mặt, tiền gửi tại ngân hàng khác và tài khoản thanh toán là **tài sản**.
- Khoản phải trả qua clearing là **nợ phải trả**; khoản phải thu qua clearing là **tài sản**.
- Lãi/phí phải thu là tài sản; thu nhập lãi/phí là thu nhập.
- Lệnh đang chờ hoặc khoản giữ chỗ có thể ảnh hưởng số dư khả dụng mà chưa làm thay đổi sổ cái.

Tên tài khoản và sơ đồ hạch toán cụ thể phải theo hệ thống tài khoản, chính sách kế toán, sản phẩm và quy định áp dụng tại ngân hàng. Các ví dụ dưới đây là mô hình nghiệp vụ minh họa; điều quan trọng là hiểu tài khoản nào tăng/giảm và tổng Nợ luôn bằng tổng Có trong cùng đồng tiền và cùng bút toán.

## 1. Đọc Nợ/Có theo góc nhìn ngân hàng

Nợ/Có trong sổ cái của ngân hàng không đồng nghĩa với tiền ra/vào theo cách khách hàng nhìn trên sao kê. Tiền gửi thanh toán của khách hàng là khoản ngân hàng phải trả lại khách hàng, nên số dư tiền gửi tăng thì ngân hàng tăng nợ phải trả và ghi Có; số dư tiền gửi giảm thì ngân hàng giảm nợ phải trả và ghi Nợ.

### 1.1. Quy tắc tăng/giảm của nhóm tài khoản

| Nhóm tài khoản | Tăng ghi | Giảm ghi | Ví dụ |
|---|---|---|---|
| Tài sản | Nợ | Có | Tiền mặt, Nostro, khoản cho vay, lãi phải thu |
| Nợ phải trả | Có | Nợ | Tiền gửi khách hàng, tiền chờ phân bổ, phải trả clearing |
| Vốn chủ sở hữu | Có | Nợ | Vốn góp, lợi nhuận giữ lại |
| Thu nhập | Có | Nợ | Thu nhập lãi, thu nhập phí |
| Chi phí | Nợ | Có | Chi phí lãi tiền gửi, chi phí dịch vụ thanh toán |

Ví dụ ngân hàng ghi Nợ tài khoản tiền gửi của khách hàng 100 triệu đồng có nghĩa nghĩa vụ tiền gửi của ngân hàng giảm 100 triệu. Trên sao kê khách hàng, đó là khoản tiền bị trừ.

Ngược lại, khi ngân hàng giải ngân 500 triệu vào tài khoản thanh toán của khách hàng, ngân hàng tăng tài sản cho vay 500 triệu và đồng thời tăng nợ phải trả tiền gửi khách hàng 500 triệu. Trên sao kê khách hàng, đó là khoản tiền vào.

### 1.2. Phương trình cân đối bút toán

Mỗi bút toán phải thỏa:

\[
\sum \text{Nợ} = \sum \text{Có}
\]

Nếu một giao dịch có nhiều cấu phần, có thể có nhiều dòng Nợ/Có nhưng tổng hai bên phải cân bằng. Không được bỏ phần phí, lãi, thuế, tỷ giá hoặc khoản chờ phân bổ để làm cho số tiền tổng khớp giả tạo.

Đối với giao dịch đa tiền tệ, từng đồng tiền và tài khoản quy đổi phải được xử lý theo chính sách tỷ giá. Không cộng trực tiếp số tiền VND với USD để kiểm tra cân bằng.

## 2. Những tài khoản thường gặp trong ba nghiệp vụ

| Tài khoản nghiệp vụ | Bản chất | Khi tăng | Khi giảm |
|---|---|---|---|
| Tiền gửi thanh toán khách hàng | Nợ phải trả | Có | Nợ |
| Tiền gửi tiết kiệm/tiền gửi có kỳ hạn | Nợ phải trả | Có | Nợ |
| Tiền mặt tại quỹ | Tài sản | Nợ | Có |
| Tiền gửi tại ngân hàng khác (Nostro) | Tài sản | Nợ | Có |
| Phải thu thanh toán liên ngân hàng | Tài sản | Nợ | Có |
| Phải trả thanh toán liên ngân hàng | Nợ phải trả | Có | Nợ |
| Tài khoản clearing trung gian | Tài sản hoặc nợ phải trả tùy chiều và sơ đồ | Theo bản chất số dư | Theo bản chất số dư |
| Cho vay khách hàng - gốc | Tài sản | Nợ | Có |
| Lãi phải thu trong hạn | Tài sản | Nợ | Có |
| Lãi phải thu quá hạn | Tài sản | Nợ | Có |
| Phí phải thu | Tài sản | Nợ | Có |
| Tiền nhận chưa phân bổ | Nợ phải trả | Có | Nợ |
| Phải trả tiền nhận lại chờ hoàn cho khách hàng | Nợ phải trả | Có | Nợ |
| Thu nhập lãi | Thu nhập | Có | Nợ |
| Thu nhập phí | Thu nhập | Có | Nợ |
| Chi phí lãi tiền gửi | Chi phí | Nợ | Có |
| Tài khoản suspense/chờ xử lý | Có thể là tài sản hoặc nợ phải trả tùy bản chất | Theo sơ đồ được duyệt | Theo sơ đồ được duyệt |

Không dùng một tài khoản suspense chung để che mọi chênh lệch. Mỗi khoản chờ phải có loại nghiệp vụ, đồng tiền, chủ sở hữu, ngày phát sinh, mã tham chiếu, người xử lý và thời hạn đóng.

## 3. Phân biệt lệnh, giữ chỗ và bút toán ghi sổ

Một giao dịch có thể ảnh hưởng số dư khả dụng trước khi tạo bút toán sổ cái. Cần phân biệt:

| Trạng thái | Sổ cái | Số dư khả dụng | Cách theo dõi |
|---|---|---|---|
| Nháp, chưa gửi | Không đổi | Không đổi | Hồ sơ lệnh |
| Đã tiếp nhận, chờ duyệt | Thường không đổi | Có thể giảm nếu chính sách giữ tiền | Reservation/hold |
| Đã duyệt, chưa giải phóng | Chưa ghi Nợ/Có chính thức | Tiếp tục giữ theo chính sách | Hồ sơ phê duyệt và reservation |
| Đã gửi đi, kết quả chưa rõ | Có thể đã ghi Nợ hoặc đang giữ; phải biết đúng trạng thái | Phản ánh khoản đã ghi Nợ/đang giữ, không trừ hai lần | Clearing và hồ sơ tra soát |
| Đã ghi sổ | Thay đổi theo bút toán | Hold được tiêu thụ hoặc điều chỉnh | Journal/subledger |
| Bị từ chối trước ghi sổ | Không có bút toán giao dịch | Giải phóng hold khi xác nhận không thể thực hiện | Trạng thái từ chối |
| Đã ghi sổ rồi bị trả lại | Có bút toán hoàn/đảo riêng | Tăng lại khi bút toán hoàn có hiệu lực | Liên kết giao dịch gốc và giao dịch hoàn |

Nếu ngân hàng chỉ giữ 20 triệu đồng để chờ phê duyệt, số dư khả dụng có thể giảm 20 triệu nhưng số dư sổ cái không đổi. Không ghi Nợ tiền gửi khách hàng chỉ vì đã tạo hold.

Khi hold được chuyển thành giao dịch ghi sổ, phải tiêu thụ đúng hold đã có. Không vừa giữ 20 triệu vừa trừ thêm 20 triệu khỏi số dư khả dụng như hai nghĩa vụ riêng.

## 4. Dựng bút toán cho chuyển tiền nội bộ

Chuyển tiền nội bộ là chuyển giữa hai tài khoản cùng ngân hàng. Khi giao dịch được ghi sổ, ngân hàng giảm nghĩa vụ tiền gửi với người chuyển và tăng nghĩa vụ tiền gửi với người nhận.

### 4.1. Ví dụ chuyển 120 triệu đồng

Khách hàng A chuyển 120.000.000 đồng từ tài khoản thanh toán A sang tài khoản B. Bỏ qua phí và giả định hai tài khoản cùng đồng tiền.

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 120.000.000 | |
| Tiền gửi thanh toán khách hàng B | | 120.000.000 |
| **Tổng** | **120.000.000** | **120.000.000** |

Tác động:

- Nghĩa vụ tiền gửi với A giảm 120 triệu.
- Nghĩa vụ tiền gửi với B tăng 120 triệu.
- Tổng nợ phải trả tiền gửi của ngân hàng không đổi nếu bỏ qua phí và các yếu tố khác.
- Không phát sinh Nostro hoặc clearing liên ngân hàng.
- Hai tài khoản khách hàng phải được cập nhật theo cùng giao dịch kế toán; không để A bị trừ mà B không được ghi Có như một trạng thái hoàn tất.

### 4.2. Thu phí chuyển tiền

Giả sử ngân hàng thu phí 5.000 đồng từ tài khoản A, chưa xét thuế:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 5.000 | |
| Thu nhập phí dịch vụ thanh toán | | 5.000 |

Nếu phí đã được ghi nhận phải thu trước đó, khi thu tiền phải ghi Nợ tiền gửi khách hàng và ghi Có phí phải thu; không ghi nhận thu nhập phí lần thứ hai. Nếu có thuế gián thu hoặc khoản thu hộ, phải tách tài khoản thuế/phải trả theo chính sách.

## 5. Dựng bút toán cho chuyển tiền liên ngân hàng đi

Khi khách hàng chuyển tiền đến ngân hàng khác, ngân hàng nguồn có thể ghi nhận nghĩa vụ phải trả qua hệ thống thanh toán trước khi tiền thực sự được quyết toán trên tài khoản Nostro. Tách hai mốc giúp phân biệt khoản đã trừ của khách hàng với khoản thanh toán liên ngân hàng chưa hoàn tất.

### 5.1. Ghi Nợ khách hàng và ghi nhận phải trả clearing

Khách hàng A chuyển 120.000.000 đồng đến ngân hàng B. Khi lệnh đủ điều kiện ghi sổ và ngân hàng ghi Nợ khách hàng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 120.000.000 | |
| Phải trả thanh toán liên ngân hàng/clearing | | 120.000.000 |
| **Tổng** | **120.000.000** | **120.000.000** |

Sau bút toán này:

- Số dư tiền gửi sổ cái của A giảm 120 triệu.
- Ngân hàng ghi nhận nghĩa vụ thanh toán 120 triệu qua clearing.
- Chưa được kết luận người nhận ở ngân hàng B đã có tiền nếu chưa có bằng chứng quyết toán/ghi Có theo quy tắc của kênh.

### 5.2. Quyết toán qua Nostro

Khi hệ thống thanh toán quyết toán và tiền rời tài khoản Nostro của ngân hàng nguồn:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng/clearing | 120.000.000 | |
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 120.000.000 |
| **Tổng** | **120.000.000** | **120.000.000** |

Nghĩa vụ clearing giảm; tài sản Nostro giảm. Nếu hệ thống thanh toán sử dụng tài khoản phải thu thay vì phải trả ở chiều cụ thể, tài khoản đối ứng sẽ khác. Phải căn cứ sơ đồ thanh toán và chiều số dư thực tế, không cố định tên tài khoản.

### 5.3. Phí chuyển tiền liên ngân hàng

Nếu thu 5.000 đồng phí từ khách hàng tại thời điểm ghi Nợ, hạch toán riêng như mục 4.2. Nếu phí đối tác/ngân hàng đại lý bị thu từ Nostro, ghi nhận chi phí dịch vụ thanh toán hoặc khoản phải thu khách hàng theo hợp đồng; không tự động gộp phí đối tác vào tiền chuyển cho người nhận.

## 6. Dựng bút toán cho chuyển tiền liên ngân hàng đến

Khi nhận tiền từ ngân hàng khác, ngân hàng thụ hưởng cần phân biệt thông báo chuyển tiền với việc đã nhận được tiền có hiệu lực. Nếu tiền đã quyết toán và xác định đúng người nhận, ngân hàng tăng tài sản thanh toán và tăng nghĩa vụ tiền gửi khách hàng.

### 6.1. Tiền đã quyết toán, người nhận đã xác định

Ngân hàng nhận được 120.000.000 đồng cho khách hàng B:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại ngân hàng đại lý/tiền thanh toán nhận về | 120.000.000 | |
| Tiền gửi thanh toán khách hàng B | | 120.000.000 |
| **Tổng** | **120.000.000** | **120.000.000** |

### 6.2. Tiền đã nhận nhưng chưa xác định được người thụ hưởng

Nếu tiền đã về nhưng thiếu thông tin để ghi Có đúng tài khoản, ngân hàng có thể ghi nhận tài sản tiền nhận về đối ứng với khoản phải trả chưa phân bổ:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại ngân hàng đại lý/tiền thanh toán nhận về | 120.000.000 | |
| Tiền nhận chưa phân bổ/chờ xác minh người thụ hưởng | | 120.000.000 |

Khi xác minh được người nhận B, chuyển khoản chờ sang tiền gửi khách hàng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền nhận chưa phân bổ/chờ xác minh người thụ hưởng | 120.000.000 | |
| Tiền gửi thanh toán khách hàng B | | 120.000.000 |

Không ghi Có tài khoản khách hàng dựa trên thông điệp chưa được quyết toán hoặc dữ liệu người nhận chưa đủ tin cậy. Nếu sản phẩm có cơ chế ghi Có tạm thời, phải nêu rõ tính chất tạm thời, khả năng thu hồi và cách xử lý khi bị trả lại.

## 7. Dựng bút toán cho giải ngân khoản vay

Giải ngân làm tăng khoản phải thu cho vay của ngân hàng. Đối ứng phụ thuộc tiền được chuyển vào tài khoản khách hàng hay thanh toán thẳng cho nhà cung cấp.

### 7.1. Giải ngân vào tài khoản thanh toán của khách hàng

Ngân hàng giải ngân 500.000.000 đồng cho khách hàng C vào tài khoản thanh toán tại chính ngân hàng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng - gốc | 500.000.000 | |
| Tiền gửi thanh toán khách hàng C | | 500.000.000 |
| **Tổng** | **500.000.000** | **500.000.000** |

Tác động:

- Tài sản cho vay tăng 500 triệu.
- Nợ phải trả tiền gửi khách hàng tăng 500 triệu.
- Dư nợ gốc của khoản vay tăng theo ngày giá trị giải ngân.
- Hạn mức tín dụng đã được duyệt giảm phần còn khả dụng theo cách tính của sản phẩm; không được ghi nhận vừa toàn bộ hạn mức chưa sử dụng vừa khoản giải ngân như cùng một phần exposure.

Phê duyệt khoản vay hoặc phê duyệt hạn mức chưa làm tăng dư nợ. Dư nợ chỉ tăng khi khoản tiền được giải ngân và ghi nhận theo quy tắc.

### 7.2. Giải ngân thẳng cho nhà cung cấp

Nếu khách hàng vay 500 triệu để thanh toán trực tiếp cho nhà cung cấp ở ngân hàng khác, không ghi Có tài khoản tiền gửi khách hàng nếu tiền không đi qua tài khoản đó. Ví dụ ngân hàng ghi nhận khoản vay và nghĩa vụ thanh toán:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng - gốc | 500.000.000 | |
| Phải trả thanh toán nhà cung cấp/clearing | | 500.000.000 |

Nếu nhà cung cấp có tài khoản tại cùng ngân hàng và được ghi Có trực tiếp, tài khoản Có có thể là tiền gửi thanh toán của nhà cung cấp thay cho phải trả clearing.

Khi thanh toán qua Nostro:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán nhà cung cấp/clearing | 500.000.000 | |
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 500.000.000 |

Hồ sơ giải ngân cần liên kết hợp đồng tín dụng, lần rút vốn, điều kiện giải ngân, tài khoản nhận, hóa đơn/chứng từ mục đích và mã thanh toán. Nếu khoản giải ngân bị hủy trước khi tiền được chuyển, phải xử lý theo trạng thái thực tế và không để dư nợ tăng nếu chưa phát sinh giải ngân.

## 8. Ghi nhận lãi cho vay phát sinh

Lãi phát sinh theo thời gian trên dư nợ chịu lãi. Khi ngân hàng ghi nhận lãi phải thu theo cơ sở dồn tích, bút toán minh họa:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Lãi phải thu cho vay | 4.931.507 | |
| Thu nhập lãi cho vay | | 4.931.507 |

Ví dụ số tiền trên được tính từ dư nợ chịu lãi 500.000.000 đồng, lãi suất năm 12%, 30 ngày và cơ sở 365 ngày:

\[
500.000.000\times12\%\times\frac{30}{365}
=4.931.506,85\text{ đồng}
\]

Làm tròn đến đồng ở cuối kỳ cho kết quả 4.931.507 đồng. Đây là ví dụ giả định; hợp đồng có thể quy định cơ sở 360/365 ngày, quy tắc tính ngày đầu/cuối kỳ, lãi suất thay đổi hoặc dư nợ thay đổi trong kỳ.

Nếu lãi được theo dõi riêng cho phần trong hạn, quá hạn hoặc chậm trả, phải ghi nhận vào đúng tài khoản chi tiết. Không ghi nhận lãi trên gốc quá hạn và lãi trong hạn trên cùng phần gốc/ngày nếu điều khoản quy định một mức thay thế.

Đối với khoản vay đã chuyển nhóm nợ hoặc có dấu hiệu không còn khả năng thu hồi đầy đủ, việc tiếp tục ghi nhận lãi phải thu và thu nhập lãi có thể bị giới hạn hoặc phải theo dõi ngoài thu nhập theo quy định/chính sách kế toán áp dụng. Không tự động áp dụng cách hạch toán lãi của khoản vay bình thường cho mọi trạng thái khoản vay.

## 9. Dựng bút toán cho thu nợ gốc, lãi và phí

Khi thu nợ, phải phân bổ số tiền thực nhận vào đúng cấu phần nghĩa vụ theo hợp đồng, lịch trả nợ, quy định và quyết định được duyệt. Không được giảm toàn bộ khoản thu vào gốc nếu khách hàng còn lãi/phí đến hạn và quy tắc yêu cầu thu các khoản đó trước.

### 9.1. Ví dụ thu một phần 60 triệu đồng

Giả sử khách hàng C thanh toán 60.000.000 đồng từ tài khoản tiền gửi tại ngân hàng. Sau khi tính theo hợp đồng, khoản phải thu tại ngày giá trị gồm:

| Cấu phần | Số tiền phải thu |
|---|---:|
| Phí đến hạn đã ghi nhận phải thu | 1.000.000 |
| Lãi trên gốc quá hạn | 2.000.000 |
| Lãi trong hạn đã phát sinh | 4.931.507 |
| Gốc còn phải trả | Phần còn lại của khoản thu |
| **Tổng tiền nhận** | **60.000.000** |

Số tiền phân bổ vào gốc:

\[
60.000.000-1.000.000-2.000.000-4.931.507
=52.068.493\text{ đồng}
\]

Bút toán:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng C | 60.000.000 | |
| Phí phải thu | | 1.000.000 |
| Lãi phải thu trên gốc quá hạn | | 2.000.000 |
| Lãi phải thu trong hạn | | 4.931.507 |
| Cho vay khách hàng - gốc | | 52.068.493 |
| **Tổng** | **60.000.000** | **60.000.000** |

Sau ghi sổ:

- Tiền gửi khách hàng C giảm 60 triệu.
- Phí phải thu giảm 1 triệu.
- Lãi phải thu quá hạn giảm 2 triệu.
- Lãi phải thu trong hạn giảm 4.931.507 đồng.
- Dư nợ gốc giảm 52.068.493 đồng.

Nếu phí chưa từng được ghi nhận phải thu mà được ghi nhận tại thời điểm thu, tài khoản Có có thể là thu nhập phí theo chính sách. Không được vừa ghi Có phí phải thu vừa ghi Có thu nhập phí cho cùng một khoản phí.

### 9.2. Thu nợ từ ngân hàng khác

Nếu khách hàng trả nợ từ ngân hàng khác, khi tiền đã quyết toán và được phân bổ trực tiếp cho khoản vay, bút toán có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại ngân hàng đại lý/tiền thanh toán nhận về | 60.000.000 | |
| Phí phải thu | | 1.000.000 |
| Lãi phải thu trên gốc quá hạn | | 2.000.000 |
| Lãi phải thu trong hạn | | 4.931.507 |
| Cho vay khách hàng - gốc | | 52.068.493 |
| **Tổng** | **60.000.000** | **60.000.000** |

Nếu tiền đã nhận nhưng chưa xác định được khoản vay hoặc chưa đủ căn cứ phân bổ, ghi nhận vào khoản tiền nhận chưa phân bổ theo sơ đồ được duyệt. Chỉ chuyển sang giảm gốc/lãi/phí khi xác minh được khách hàng, khoản vay, ngày giá trị và chỉ thị phân bổ.

## 10. Thu nợ không đủ tiền, thừa tiền và trả trước hạn

### 10.1. Khoản thu nhỏ hơn tổng nghĩa vụ đến hạn

Nếu khách hàng trả 10 triệu nhưng tổng phí/lãi/gốc đến hạn là 15 triệu, ngân hàng phân bổ 10 triệu theo thứ tự đã được quy định. Phần nghĩa vụ chưa thu tiếp tục tồn tại và phải được theo dõi riêng. Không tự đánh dấu kỳ trả nợ đã hoàn tất chỉ vì có một khoản tiền vào.

### 10.2. Khoản thu lớn hơn nghĩa vụ đến hạn

Nếu tiền nhận lớn hơn tổng nghĩa vụ, phần thừa có thể:

- Giảm gốc trước hạn nếu khách hàng có chỉ thị và hợp đồng cho phép.
- Được giữ như khoản tiền chưa phân bổ/chờ chỉ thị.
- Được hoàn trả cho khách hàng nếu có yêu cầu và đủ điều kiện.

Không tự ghi toàn bộ phần thừa vào gốc nếu việc trả trước hạn cần tính phí, thay đổi lịch trả hoặc phê duyệt.

### 10.3. Trả trước một phần

Khi khách hàng trả trước một phần gốc, ngân hàng phải:

- Tính lãi đến ngày giá trị thanh toán.
- Thu phí trả trước hạn nếu có căn cứ.
- Phân bổ phần còn lại vào gốc theo chỉ thị/hợp đồng.
- Cập nhật dư nợ gốc và lịch trả nợ.
- Tính lại lãi kỳ sau trên dư nợ mới.

Không giảm gốc theo ngày khách hàng tạo lệnh nếu tiền chỉ được nhận và có ngày giá trị sau đó theo quy tắc sản phẩm.

## 11. Bút toán khi khoản thanh toán bị từ chối, trả lại hoặc đảo

Phải phân biệt giao dịch chưa từng ghi sổ với giao dịch đã ghi sổ rồi mới bị trả lại.

### 11.1. Từ chối trước khi ghi Nợ

Nếu ngân hàng mới tạo hold 60 triệu nhưng lệnh bị từ chối trước khi ghi sổ:

- Không có bút toán ghi Nợ tiền gửi khách hàng.
- Giải phóng hold 60 triệu.
- Không ghi nhận bút toán hoàn tiền vì chưa có khoản tiền nào bị ghi Nợ.

### 11.2. Đã ghi Nợ khách hàng nhưng lệnh liên ngân hàng bị trả lại

Giả sử ngân hàng đã ghi Nợ tiền gửi khách hàng 120 triệu và ghi Có phải trả clearing. Sau đó ngân hàng nhận xác nhận khoản chuyển bị trả lại và tiền đã về tài khoản Nostro:

**Bước 1 — Nhận tiền trả lại:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại ngân hàng đại lý (Nostro) | 120.000.000 | |
| Phải trả tiền nhận lại chờ hoàn cho khách hàng | | 120.000.000 |

**Bước 2 — Hoàn tiền cho khách hàng khi đã xác minh giao dịch gốc:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả tiền nhận lại chờ hoàn cho khách hàng | 120.000.000 | |
| Tiền gửi thanh toán khách hàng | | 120.000.000 |

Khoản tiền đã về tạo nghĩa vụ hoàn lại cho khách hàng nên tài khoản chờ ở bước 1 là khoản phải trả, không phải khoản phải thu. Tên tài khoản cụ thể phụ thuộc sơ đồ thực tế; không ghi Có tiền gửi khách hàng trước khi có căn cứ và quyết định hoàn.

### 11.3. Đảo bút toán sai

Nếu bút toán đã ghi sai tài khoản hoặc sai số tiền, phải tạo bút toán đảo tham chiếu bút toán gốc rồi ghi lại đúng. Không sửa/xóa lịch sử bút toán đã ghi sổ để làm như lỗi chưa từng xảy ra.

Ví dụ bút toán gốc ghi Nợ tiền gửi A 100 triệu, Có clearing 100 triệu nhưng giao dịch thực tế chỉ 90 triệu:

**Đảo bút toán gốc:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Clearing | 100.000.000 | |
| Tiền gửi thanh toán khách hàng A | | 100.000.000 |

**Ghi bút toán đúng:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 90.000.000 | |
| Clearing | | 90.000.000 |

Nếu 90 triệu đã được quyết toán qua đối tác, phải đối soát thêm tài khoản thanh toán; ví dụ trên chỉ minh họa sửa sai ở bước ghi Nợ/ghi Có khách hàng và clearing. Bút toán đảo phải có lý do, người lập, người duyệt, ngày ghi sổ, ngày giá trị và mã giao dịch gốc.

## 12. Ngày giao dịch, ngày ghi sổ và ngày giá trị

Ba mốc thời gian có thể khác nhau:

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Ngày/giờ tạo lệnh | Khách hàng khởi tạo chỉ thị | 30/06 lúc 23:58 |
| Ngày ghi sổ (posting date) | Ngày bút toán vào sổ cái theo quy tắc kế toán | 01/07 sau cut-off |
| Ngày giá trị (value date) | Ngày dùng để tính lãi hoặc xác định hiệu lực tiền theo sản phẩm/kênh | Có thể là 30/06 hoặc 01/07 tùy quy tắc |

Không mặc định ngày tạo lệnh là ngày ghi sổ hoặc ngày giá trị. Một lệnh gửi sau cut-off có thể được ghi sổ ngày làm việc kế tiếp. Ngày giá trị phải theo điều khoản sản phẩm, quy tắc thanh toán và quy định áp dụng.

Nếu điều chỉnh ngày giá trị, phải có căn cứ, thẩm quyền và dấu vết vì việc thay đổi có thể làm thay đổi lãi tiền gửi, lãi cho vay, phí hoặc kỳ hạn nghĩa vụ.

## 13. Phân biệt tài khoản khách hàng, tài khoản trung gian và tài khoản suspense

Tài khoản khách hàng phản ánh số dư phải trả hoặc khoản vay phải thu theo từng khách hàng. Tài khoản trung gian phản ánh nghĩa vụ/ quyền đòi tiền đang đi qua clearing. Tài khoản suspense dùng cho khoản chưa xác định hoặc chênh lệch cần xử lý theo chính sách.

Không ghi thẳng một khoản tiền chưa rõ người nhận vào tài khoản khách hàng chỉ để làm cho giao dịch hiển thị thành công. Cũng không để tiền trong suspense vô thời hạn mà không có hồ sơ và người chịu trách nhiệm.

Mỗi khoản suspense cần tối thiểu:

- Mã giao dịch gốc và mã tham chiếu đối tác.
- Số tiền, đồng tiền và ngày phát sinh.
- Tài khoản đối ứng và lý do chưa phân bổ.
- Khách hàng/đơn vị có khả năng liên quan.
- Người/đơn vị xử lý và thời hạn.
- Bằng chứng đối soát, quyết định phân bổ/hoàn trả và bút toán đóng.

## 14. Xử lý retry và hai giao dịch hợp lệ

Một yêu cầu bị gửi lại do timeout không phải giao dịch kinh tế mới. Hai yêu cầu có mã riêng và được khách hàng chủ động xác nhận là hai giao dịch độc lập, dù cùng tài khoản, người nhận và số tiền.

| Trường hợp | Dấu hiệu | Cách ghi sổ |
|---|---|---|
| Retry cùng lệnh chuyển tiền | Cùng mã yêu cầu/khóa chống gửi trùng và nội dung không đổi | Chỉ một journal cho giao dịch gốc; retry trả trạng thái gốc |
| Hai lệnh chuyển tiền độc lập | Hai mã lệnh và hai lần xác nhận riêng | Hai journal riêng; cả hai có thể cùng ghi Nợ nếu hợp lệ |
| Cùng mã nhưng thay đổi số tiền/tài khoản nhận | Nội dung khác lệnh gốc | Báo xung đột; không thay thế lệnh gốc |
| Timeout sau khi đã ghi Nợ | Kênh không nhận phản hồi nhưng bút toán có thể đã được ghi | Tra cứu journal và trạng thái clearing; không ghi Nợ lần hai |
| Đối tác gửi lại thông điệp kết quả | Cùng mã tham chiếu đối tác | Cập nhật trạng thái; không tạo journal mới |

Ví dụ:

- Lệnh TR-100 chuyển 10 triệu được ghi Nợ và gửi sang clearing. Phản hồi bị timeout, kênh gửi lại TR-100. Sổ cái chỉ có một lần ghi Nợ 10 triệu.
- Khách hàng sau đó chủ động tạo TR-101 chuyển thêm 10 triệu cho cùng người nhận. Đây là giao dịch độc lập. Nếu đủ số dư và phê duyệt, ghi thêm một journal 10 triệu.

Không dùng riêng số tiền, tài khoản nguồn, người nhận hoặc thời điểm để xác định giao dịch trùng. Phải đối chiếu mã lệnh gốc, mã tham chiếu thanh toán, dấu xác nhận khách hàng và trạng thái bút toán.

## 15. Ghi sổ theo lô và bảo đảm mỗi giao dịch được ghi đúng một lần

Một lô thanh toán có thể chứa nhiều dòng chuyển tiền. Cần phân biệt:

- Mã lô và phiên bản tệp.
- Mã chỉ thị riêng của từng dòng.
- Tổng số dòng và tổng tiền.
- Trạng thái từng dòng: chờ, đã ghi sổ, từ chối, đang tra soát hoặc hoàn.
- Bút toán/journal ID tương ứng với từng dòng.
- Các khoản hold ở cấp lô hoặc cấp dòng.

Nếu 100 dòng đã được tiếp nhận và 60 dòng đã ghi sổ trước khi kênh timeout, việc gửi lại cùng lô không được tạo thêm 100 journal. Hệ thống phải tra cứu trạng thái từng dòng và chỉ tiếp tục các dòng chưa hoàn tất theo chính sách.

Hai lô độc lập có mã riêng và được khách hàng xác nhận riêng phải được xử lý riêng, kể cả khi có dòng cùng số tiền và cùng người nhận. Không tự loại bỏ một giao dịch hợp lệ chỉ vì dữ liệu giống một giao dịch trước.

## 16. Đối soát subledger, clearing và sổ cái tổng hợp

Đối soát phải kết nối được:

1. Chỉ thị khách hàng và trạng thái phê duyệt.
2. Mã giao dịch và mã chống gửi trùng.
3. Sổ chi tiết tài khoản tiền gửi hoặc khoản vay.
4. Journal ID và các dòng Nợ/Có.
5. Tài khoản clearing/Nostro.
6. Thông điệp thanh toán và xác nhận từ đối tác.
7. Ngày giao dịch, ngày ghi sổ và ngày giá trị.
8. Phí, lãi, thuế và khoản điều chỉnh.
9. Bút toán đảo, hoàn hoặc return.
10. Khoản chưa phân bổ/suspense và hồ sơ xử lý.

Tổng phát sinh của subledger phải khớp tài khoản kiểm soát trên sổ cái tổng hợp theo cùng kỳ, đồng tiền và quy tắc cut-off. Mọi chênh lệch phải truy được đến giao dịch, tài khoản, ngày giá trị, journal và người xử lý.

Không dùng một bút toán tổng cuối ngày không có chi tiết để che giao dịch thiếu hoặc ghi trùng. Nếu có bút toán tổng hợp hợp lệ, vẫn phải giữ được bảng kê chi tiết và quan hệ một-nhiều với các giao dịch gốc.

## 17. Tải cao, ghi sổ đồng thời và tính đúng số dư

Vào ngày trả lương, ngày đáo hạn hoặc giờ cao điểm, nhiều giao dịch có thể cùng kiểm tra một số dư hoặc hạn mức. Quy tắc nghiệp vụ cần bảo đảm:

- Mỗi giao dịch có mã định danh ổn định và chỉ tạo một journal có hiệu lực.
- Tổng Nợ bằng tổng Có trong từng journal và đồng tiền.
- Hai lệnh độc lập vẫn có hai journal riêng nếu cả hai hợp lệ.
- Retry cùng mã không tạo thêm bút toán, hold, phí hoặc sử dụng hạn mức.
- Nhiều giao dịch đồng thời không được cùng dùng một số dư khả dụng cũ để chi vượt số tiền thực có.
- Khoản giữ được chuyển thành ghi sổ đúng một lần, không làm giảm khả dụng hai lần.
- Số dư sổ cái, số dư khả dụng và số dư khoản vay được cập nhật theo cùng trạng thái hiệu lực.
- Clearing và Nostro được đối soát với thông điệp đối tác; giao dịch chưa rõ không bị coi là hoàn tất.
- Bút toán đảo/hoàn có liên kết với journal gốc và không xóa dấu vết.

Đo p95/p99 cho thời gian từ tiếp nhận lệnh đến ghi sổ, từ ghi sổ đến cập nhật số dư trên kênh, và từ xác nhận đối tác đến khi đóng clearing. Độ trễ không được đánh đổi bằng ghi Nợ trùng, mất bút toán hoặc số dư không cân bằng.

## 18. Checklist dựng bộ bút toán

Với mỗi giao dịch chuyển tiền, giải ngân hoặc thu nợ, xác định lần lượt:

1. Ai là khách hàng và tài khoản nào bị ảnh hưởng?
2. Giao dịch làm tăng/giảm tài sản hay nợ phải trả của ngân hàng?
3. Tiền đang ở tài khoản khách hàng, Nostro, clearing hay suspense?
4. Đã đủ điều kiện ghi sổ chưa, hay mới là hold/reservation?
5. Bút toán Nợ/Có nào phản ánh đúng sự kiện đã xảy ra?
6. Có phí, lãi, thuế, tỷ giá hoặc khoản chờ phân bổ nào phải tách riêng?
7. Ngày ghi sổ và ngày giá trị là ngày nào?
8. Nếu có nhiều cấu phần, thứ tự phân bổ theo hợp đồng/quy định là gì?
9. Nếu lệnh bị trả lại/đảo, bút toán gốc và bút toán đối ứng liên kết thế nào?
10. Nếu retry, làm sao chứng minh không tạo journal lần hai?
11. Nếu hai lệnh độc lập, làm sao giữ hai mã và hai journal riêng?
12. Số dư sau ghi sổ và số dư clearing có đối soát được không?

## 19. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| GL-01 | Chuyển tiền nội bộ 120 triệu từ A sang B | Nợ tiền gửi A 120 triệu, Có tiền gửi B 120 triệu; tổng Nợ bằng tổng Có. |
| GL-02 | Thu phí chuyển tiền 5.000 đồng đã được ghi nhận ngay khi thu | Nợ tiền gửi khách hàng, Có thu nhập phí; không gộp vào số tiền chuyển. |
| GL-03 | Phí đã được ghi nhận phải thu trước đó | Khi thu, Nợ tiền gửi khách hàng và Có phí phải thu; không ghi nhận thu nhập phí lần hai. |
| GL-04 | Chuyển tiền liên ngân hàng đi, khách hàng đã bị ghi Nợ | Nợ tiền gửi khách hàng, Có phải trả clearing; chưa khẳng định người nhận đã được ghi Có. |
| GL-05 | Clearing quyết toán qua Nostro | Nợ phải trả clearing, Có Nostro; số dư clearing giảm và tài sản Nostro giảm. |
| GL-06 | Nhận tiền liên ngân hàng đã quyết toán và xác định đúng người nhận | Nợ tài khoản thanh toán nhận về, Có tiền gửi người thụ hưởng. |
| GL-07 | Tiền đã nhận nhưng chưa xác định được người thụ hưởng | Nợ tiền thanh toán nhận về, Có tiền nhận chưa phân bổ; chưa ghi Có tài khoản khách hàng tùy tiện. |
| GL-08 | Xác minh được người nhận của khoản chưa phân bổ | Nợ tiền nhận chưa phân bổ, Có tiền gửi khách hàng đúng người nhận. |
| GL-09 | Giải ngân 500 triệu vào tài khoản khách hàng | Nợ cho vay khách hàng - gốc, Có tiền gửi khách hàng; dư nợ tăng 500 triệu. |
| GL-10 | Giải ngân thẳng cho nhà cung cấp | Nợ cho vay khách hàng, Có phải trả thanh toán; khi quyết toán Nợ phải trả, Có Nostro. |
| GL-11 | Hạn mức tín dụng được duyệt nhưng chưa giải ngân | Chưa tăng dư nợ gốc; chỉ theo dõi hạn mức/cam kết theo chính sách. |
| GL-12 | Ghi nhận lãi 30 ngày trên dư nợ 500 triệu, 12%/năm, cơ sở 365 ngày | Lãi phải thu và thu nhập lãi tăng 4.931.507 đồng sau làm tròn; journal cân bằng. |
| GL-13 | Thu nợ 60 triệu gồm phí 1 triệu, lãi quá hạn 2 triệu, lãi trong hạn 4.931.507 đồng và gốc còn lại | Nợ tiền gửi 60 triệu; Có phí phải thu 1 triệu, lãi quá hạn 2 triệu, lãi trong hạn 4.931.507 đồng, gốc 52.068.493 đồng. |
| GL-14 | Thu nợ từ ngân hàng khác và tiền đã quyết toán | Nợ tài khoản thanh toán nhận về, Có các khoản phải thu lãi/phí và dư nợ gốc theo phân bổ; tổng cân bằng. |
| GL-15 | Tiền trả nợ đã nhận nhưng chưa xác định khoản vay | Ghi nhận tiền nhận chưa phân bổ; chưa giảm gốc/lãi/phí cho đến khi xác minh. |
| GL-16 | Khoản thu nhỏ hơn tổng nghĩa vụ đến hạn | Phân bổ theo thứ tự hợp đồng/quy định; phần còn thiếu tiếp tục được theo dõi. |
| GL-17 | Khoản thu lớn hơn nghĩa vụ đến hạn | Phần thừa được xử lý theo chỉ thị trả trước/tiền chưa phân bổ/hoàn trả; không tự giảm gốc trái điều kiện. |
| GL-18 | Lệnh mới chỉ có hold và bị từ chối trước ghi sổ | Giải phóng hold; không tạo bút toán hoàn tiền khi chưa ghi Nợ. |
| GL-19 | Đã ghi Nợ khách hàng và tiền bị ngân hàng nhận trả lại | Ghi nhận tiền trả lại và bút toán hoàn cho khách hàng có tham chiếu giao dịch gốc. |
| GL-20 | Journal ghi sai tài khoản hoặc số tiền | Tạo journal đảo tham chiếu journal gốc rồi ghi journal đúng; không sửa/xóa lịch sử đã ghi sổ. |
| GL-21 | Lệnh tạo trước cut-off nhưng ghi sổ ngày kế tiếp | Ngày giao dịch, ngày ghi sổ và ngày giá trị được xác định riêng theo quy tắc. |
| GL-22 | Ngày giá trị bị điều chỉnh | Có căn cứ, thẩm quyền và dấu vết; tính lại lãi/phí liên quan theo chính sách. |
| GL-23 | Retry cùng mã lệnh sau timeout | Chỉ một journal có hiệu lực; trả trạng thái gốc và không ghi Nợ lần hai. |
| GL-24 | Hai lệnh chuyển tiền độc lập cùng số tiền/người nhận | Hai journal riêng nếu hai chỉ thị được xác nhận và hợp lệ; không tự gộp. |
| GL-25 | Thông điệp đối tác gửi lại cùng mã tham chiếu | Cập nhật trạng thái giao dịch gốc; không tạo journal mới. |
| GL-26 | 100 dòng trong một lô, 60 dòng đã ghi sổ rồi lô bị gửi lại | Tra cứu trạng thái từng dòng; không tạo lại 60 journal đã có hiệu lực. |
| GL-27 | Hold chuyển thành bút toán ghi Nợ | Tiêu thụ hold đúng một lần; số dư khả dụng không bị giảm hai lần. |
| GL-28 | Nhiều giao dịch đồng thời sử dụng cùng tài khoản nguồn | Kiểm tra/giữ trên số dư khả dụng mới nhất; không cho chi vượt số dư/hạn mức. |
| GL-29 | Tổng Nợ/Có của một journal không cân bằng | Không ghi sổ; đưa vào lỗi xử lý và không cập nhật số dư tài khoản. |
| GL-30 | Đối soát subledger với sổ cái cuối ngày | Tổng phát sinh theo tài khoản/đồng tiền/kỳ khớp; chênh lệch có mã giao dịch, journal và người xử lý. |
| GL-31 | Tài khoản suspense còn số dư cuối ngày | Có chủ sở hữu, nguyên nhân, tuổi khoản, mã tham chiếu, hạn xử lý và kế hoạch phân bổ/hoàn trả. |
| GL-32 | Giao dịch chưa rõ kết quả tại cut-off | Giữ trạng thái chờ/tra soát, phản ánh đúng hold hoặc bút toán đã ghi; không ghi nhận hoàn tất theo suy đoán. |

Thực hành dựng bộ bút toán cho chuyển tiền, giải ngân và thu nợ đạt yêu cầu khi mỗi sự kiện được phản ánh bằng các tài khoản đúng bản chất, tổng Nợ bằng tổng Có, số dư tiền gửi và dư nợ thay đổi đúng thời điểm, khoản giữ không bị tính trùng, lãi/phí được phân bổ đúng, clearing và suspense có thể đối soát, retry không tạo journal lần hai và hai giao dịch hợp lệ độc lập vẫn được ghi nhận đầy đủ.
