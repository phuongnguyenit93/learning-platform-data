# Tài khoản chuyên thu và nhận diện người nộp tiền

Tài khoản chuyên thu giúp doanh nghiệp tập trung tiền khách hàng thanh toán vào một hoặc một nhóm tài khoản ngân hàng, đồng thời nhận đủ thông tin để xác định ai đã trả, trả cho nghĩa vụ nào và còn thiếu hay thừa bao nhiêu. Trong mô hình có tài khoản ảo, nhiều số tài khoản hoặc định danh thanh toán có thể cùng quy về một tài khoản chuyên thu thực tế. Số tài khoản ảo giúp định tuyến và nhận diện, nhưng không mặc nhiên là một tài khoản tiền gửi độc lập có số dư pháp lý riêng.

Nghiệp vụ phải trả lời được hai câu hỏi riêng:

- **Tiền đã vào tài khoản chưa?** Căn cứ vào dòng tiền, trạng thái ngân hàng nhận, ngày giá trị và sao kê.
- **Đã xác định được người nộp và nghĩa vụ phải thu chưa?** Căn cứ vào tài khoản ảo, mã thanh toán, nội dung chuyển tiền, thông tin người trả và quy tắc phân bổ.

Một khoản tiền có thể đã được ghi Có vào tài khoản chuyên thu nhưng chưa thể gắn với hóa đơn. Ngược lại, thông tin người nộp/hóa đơn có thể đã được gửi trước nhưng tiền chưa đến. Không được đánh dấu hóa đơn đã thanh toán chỉ từ thông báo lệnh chuyển; cũng không được coi tiền đã nhận là khoản phải thu đã tất toán nếu chưa xác định được nghĩa vụ và phân bổ đúng.

Các tên tài khoản, mã giao dịch và số tiền trong bài là giả định học tập. Quy tắc nhận tiền bên thứ ba, hoàn trả, phí, ngoại tệ, ngày giá trị và thời hạn tra soát phải theo hợp đồng dịch vụ thu hộ, thỏa thuận với doanh nghiệp và quy định áp dụng.

## 1. Tài khoản chuyên thu là gì?

### 1.1. Tài khoản chuyên thu thực tế

Tài khoản chuyên thu là tài khoản thanh toán của doanh nghiệp được dùng chủ yếu để nhận tiền từ khách hàng, đại lý, đối tác hoặc người mua hàng. Doanh nghiệp có thể mở một tài khoản cho toàn bộ khoản thu hoặc nhiều tài khoản theo:

- Đơn vị kinh doanh/chi nhánh.
- Kênh bán hàng hoặc nền tảng thương mại.
- Nhóm khách hàng hoặc loại sản phẩm.
- Loại tiền.
- Đơn vị thu hộ hoặc đối tác thanh toán.
- Mục đích thu như học phí, viện phí, phí dịch vụ, tiền hàng hoặc khoản vay.

Tài khoản chuyên thu có số dư tiền gửi thực tế. Khi ngân hàng ghi Có một khoản chuyển tiền hợp lệ, số dư tài khoản tăng theo số tiền và ngày giá trị được ghi nhận. Việc doanh nghiệp đã xác định được hóa đơn hay chưa là bước đối chiếu công nợ riêng.

### 1.2. Tài khoản ảo (virtual account)

Tài khoản ảo là định danh thanh toán được ngân hàng hoặc đơn vị cung cấp dịch vụ gắn với một khách hàng, hợp đồng, hóa đơn hoặc đơn hàng. Người trả sử dụng định danh này khi chuyển tiền; ngân hàng dựa vào mapping để chuyển/ghi nhận tiền vào tài khoản chuyên thu thực tế và gửi dữ liệu nhận diện cho doanh nghiệp.

Một tài khoản ảo có thể được cấp:

- Theo khách hàng: mọi khoản thanh toán của một khách hàng dùng chung một mã.
- Theo hợp đồng: định danh gắn với một hợp đồng cụ thể.
- Theo hóa đơn: mỗi hóa đơn có một định danh riêng, giúp đối chiếu tự động.
- Theo đơn hàng/giao dịch: mã có thời hạn ngắn và được đóng sau khi thu xong.

Tài khoản ảo có thể chỉ là một số định tuyến, không phải tài khoản tiền gửi thực tế đứng tên khách hàng cuối. Doanh nghiệp cần hiểu hợp đồng dịch vụ để biết tiền được ghi Có vào tài khoản nào, ai là chủ tài khoản pháp lý và ai chịu trách nhiệm xử lý giao dịch sai.

### 1.3. Mã nội dung thanh toán

Nếu không dùng tài khoản ảo riêng cho từng nghĩa vụ, doanh nghiệp có thể yêu cầu người trả nhập mã hóa đơn hoặc mã khách hàng trong nội dung chuyển tiền. Mã này phải có cấu trúc đủ rõ, ví dụ INV-27042, và cần quy định:

- Độ dài, ký tự hợp lệ và cách chuẩn hóa.
- Có phân biệt chữ hoa/chữ thường hay không.
- Mã có duy nhất toàn doanh nghiệp hay chỉ duy nhất trong một đơn vị.
- Thời hạn hiệu lực và quy tắc tái sử dụng.
- Cách xử lý khi thiếu, sai hoặc có nhiều mã trong một lệnh.

Nội dung chuyển tiền tự do có thể bị ngân hàng hoặc ứng dụng cắt ngắn, bỏ dấu, thay ký tự hoặc không chuyển tiếp đầy đủ. Vì vậy, mã cấu trúc cần được thiết kế để tồn tại qua các kênh thanh toán.

## 2. Phân biệt các đối tượng trong nghiệp vụ thu tiền

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Người nộp tiền (payer) | Chủ thể thực hiện chuyển tiền | Công ty hoặc cá nhân đứng tên tài khoản nguồn. |
| Khách hàng/đối tượng phải trả | Chủ thể có nghĩa vụ thanh toán theo hợp đồng | Khách mua hàng C001. |
| Người thụ hưởng | Chủ thể nhận tiền theo chỉ thị chuyển tiền | Doanh nghiệp sở hữu tài khoản chuyên thu. |
| Tài khoản nguồn | Tài khoản bị ghi Nợ khi chuyển tiền | Tài khoản thanh toán của payer. |
| Tài khoản chuyên thu | Tài khoản tiền gửi thực tế nhận tiền | CA-001 của doanh nghiệp. |
| Tài khoản ảo | Định danh định tuyến đến tài khoản chuyên thu | VA-C001 gắn với khách hàng C001. |
| Mã hóa đơn/khoản phải thu | Xác định nghĩa vụ được thanh toán | INV-27042. |
| Payment reference | Mã nhận diện giao dịch thanh toán | Mã giao dịch ngân hàng hoặc end-to-end reference. |
| Mã đối chiếu nội bộ | Mã do doanh nghiệp dùng để liên kết dòng tiền với công nợ | Receipt ID/Collection ID. |

Người nộp tiền không nhất thiết là người có nghĩa vụ thanh toán. Công ty mẹ có thể trả thay công ty con; người thân có thể nộp hộ khách hàng; đại lý có thể thu và chuyển tiền theo hợp đồng. Ngân hàng và doanh nghiệp phải nhận diện riêng payer, debtor/customer và beneficiary, sau đó áp dụng quy tắc chấp nhận thanh toán bên thứ ba.

Không dùng tên người chuyển để tự động thay đổi chủ thể của hóa đơn hoặc hợp đồng. Nếu khoản thanh toán từ bên thứ ba cần xác nhận quan hệ, ủy quyền hoặc mục đích, khoản tiền phải ở trạng thái chờ xử lý cho đến khi đủ căn cứ.

## 3. Dữ liệu cần có để nhận diện khoản thu

### 3.1. Dữ liệu từ ngân hàng/kênh thanh toán

Tối thiểu cần thu thập:

- Mã giao dịch duy nhất của ngân hàng hoặc payment rail.
- Payment reference/end-to-end ID nếu có.
- Tài khoản nguồn và tên người chuyển theo dữ liệu ngân hàng cung cấp.
- Tài khoản nhận hoặc tài khoản ảo được sử dụng.
- Số tiền, đồng tiền và phí bị khấu trừ nếu có.
- Thời điểm khởi tạo, thời điểm nhận, ngày giá trị và ngày ghi sổ.
- Nội dung chuyển tiền/remittance information.
- Trạng thái: đã nhận, đang xử lý, bị trả lại, đảo hoặc điều chỉnh.
- Mã ngân hàng gửi, ngân hàng nhận và kênh thanh toán.

Tên người chuyển có thể bị viết tắt, không dấu hoặc khác tên trên hợp đồng. Tài khoản nguồn có thể thuộc bên trả hộ. Vì vậy, tên và tài khoản nguồn là dấu hiệu đối chiếu, không phải lúc nào cũng đủ để xác định hóa đơn.

### 3.2. Dữ liệu mapping của doanh nghiệp

Doanh nghiệp cần duy trì:

- Customer ID và mã khách hàng trên hợp đồng.
- Danh sách tài khoản ảo được cấp và trạng thái hoạt động.
- Mã hợp đồng, hóa đơn, đơn hàng và số tiền phải thu.
- Ngày phát hành, ngày đến hạn và thời hạn hiệu lực của mã thu.
- Danh sách payer được phép thanh toán thay nếu có.
- Quy tắc thanh toán một lần/nhiều lần, trả gộp hoặc trả trước.
- Trạng thái công nợ, số đã thu, số còn thiếu và số dư có.
- Lịch sử thay đổi mapping, người phê duyệt và ngày hiệu lực.

Không tái sử dụng tài khoản ảo hoặc mã hóa đơn khi vẫn còn giao dịch đến muộn có thể tham chiếu đến mapping cũ. Nếu phải tái sử dụng, cần quy tắc phân biệt theo thời gian, mã giao dịch hoặc phiên bản mapping.

### 3.3. Dữ liệu phải giữ xuyên suốt

Mỗi khoản thu nên có một bản ghi liên kết được:

Bank Transaction ID -> Collection Account/Virtual Account -> Payer -> Customer -> Invoice/Receivable -> Allocation -> Receipt

Nếu một mắt xích chưa xác định, ghi rõ trạng thái thiếu và dữ liệu cần tra soát. Không tự điền mã khách hàng hoặc hóa đơn chỉ vì số tiền trùng với một khoản phải thu.

## 4. Quy tắc nhận diện người nộp và nghĩa vụ

### 4.1. Thứ tự ưu tiên dấu hiệu nhận diện

Một quy tắc tham khảo:

1. **Tài khoản ảo duy nhất còn hiệu lực:** xác định khách hàng/hợp đồng được mapping; kiểm tra ngày hiệu lực và trạng thái.
2. **Mã hóa đơn hoặc payment reference có cấu trúc:** xác định nghĩa vụ cụ thể; kiểm tra mã có tồn tại, chưa bị đóng hoặc thanh toán đủ.
3. **Tài khoản nguồn đã được xác minh và đăng ký:** dùng để đối chiếu payer hoặc hỗ trợ nhận diện khách hàng.
4. **Tên người chuyển:** dùng làm dấu hiệu bổ trợ; chuẩn hóa dấu, khoảng trắng và viết tắt nhưng không tự kết luận nếu trùng tên.
5. **Số tiền, thời điểm và lịch thanh toán dự kiến:** dùng để tìm ứng viên tra soát, không dùng đơn độc để tự động phân bổ.

Nếu tài khoản ảo và mã hóa đơn chỉ đến hai khách hàng khác nhau, phải đưa giao dịch vào ngoại lệ. Không tự chọn một trong hai dấu hiệu. Nếu mã hóa đơn hợp lệ nhưng tài khoản nguồn khác người mua, kiểm tra chính sách bên thứ ba trước khi phân bổ.

### 4.2. Mức độ tin cậy

| Mức | Dữ liệu | Hành động |
|---|---|---|
| Cao | Tài khoản ảo duy nhất còn hiệu lực và mã hóa đơn hợp lệ cùng khớp | Có thể tự động nhận diện nếu không có dấu hiệu rủi ro khác. |
| Khá | Mã hóa đơn duy nhất khớp, payer khác nhưng thuộc danh sách trả hộ đã xác minh | Phân bổ theo chính sách và lưu payer thực tế. |
| Trung bình | Tài khoản ảo khớp khách hàng nhưng thiếu mã hóa đơn | Xác định khách hàng, chờ chỉ thị phân bổ nếu có nhiều hóa đơn. |
| Thấp | Chỉ khớp tên, số tiền hoặc thời điểm | Đưa vào danh sách chờ tra soát; không tự động tất toán công nợ. |
| Mâu thuẫn | Tài khoản ảo, mã hóa đơn và hồ sơ chỉ đến các đối tượng khác nhau | Tạm dừng phân bổ tự động, yêu cầu xử lý ngoại lệ. |

Mức tin cậy là quy tắc nghiệp vụ do ngân hàng/doanh nghiệp phê duyệt. Không nên đặt một ngưỡng điểm tùy ý rồi tự động phân bổ khi dữ liệu định danh mâu thuẫn.

### 4.3. Một người nộp thanh toán nhiều hóa đơn

Nếu một lệnh chuyển có mã khách hàng nhưng không có mã hóa đơn, doanh nghiệp có thể phân bổ vào nhiều hóa đơn theo chỉ thị hoặc thứ tự đã thỏa thuận, ví dụ hóa đơn đến hạn trước. Phải lưu số tiền phân bổ từng hóa đơn và phần chưa phân bổ.

Không tự chọn hóa đơn có tuổi nợ cao nhất nếu hợp đồng yêu cầu người trả chỉ định cụ thể hoặc có quy tắc khác.

### 4.4. Nhiều khoản thanh toán cho một hóa đơn

Một hóa đơn có thể được thanh toán thành nhiều lần. Mỗi dòng tiền độc lập được ghi nhận riêng; tổng phân bổ không vượt số phải thu, trừ phần trả thừa được xử lý như số dư có/tiền ứng trước.

Không gộp nhiều giao dịch thành một dòng tiền duy nhất làm mất ngày giá trị, payer, reference hoặc chứng từ của từng lần nộp.

## 5. Vòng đời của khoản thu

| Trạng thái | Điều kiện | Tác động đến công nợ |
|---|---|---|
| Expected | Có hóa đơn/khoản phải thu, chưa có tiền | Chưa giảm công nợ. |
| Payment initiated | Người trả đã tạo lệnh | Chưa giảm công nợ. |
| Received/settled | Ngân hàng xác nhận tiền đã nhận hợp lệ | Ghi nhận dòng tiền; chờ nhận diện/phân bổ nếu cần. |
| Identified | Xác định được payer/customer hoặc tài khoản ảo | Có thể vẫn chưa biết hóa đơn cụ thể. |
| Matched | Xác định được khoản phải thu phù hợp | Chờ hoặc thực hiện phân bổ theo quy tắc. |
| Allocated | Tiền đã được phân bổ vào hóa đơn/khoản phải thu | Giảm số dư phải thu tương ứng. |
| Partially allocated | Một phần đã phân bổ, phần còn lại chưa rõ hoặc thừa | Theo dõi riêng phần chưa phân bổ. |
| Suspense/unapplied | Tiền đã nhận nhưng chưa xác định được chủ thể/nghĩa vụ hoặc chưa được phép phân bổ | Không tự giảm công nợ. |
| Returned/reversed | Tiền bị trả lại hoặc bút toán bị đảo | Khôi phục phần công nợ đã giảm tương ứng. |

Một khoản thu có thể đã Received nhưng chưa Identified; có thể Identified nhưng chưa Matched; hoặc đã Matched nhưng chưa Allocated do cần phê duyệt. Không gộp các trạng thái thành một cờ “đã thanh toán”.

## 6. Phân bổ tiền và biến động công nợ

### 6.1. Số tiền có thể phân bổ

Số tiền có thể dùng để thanh toán hóa đơn phải dựa trên tiền thực nhận hợp lệ, sau khi xử lý phí và các khoản khấu trừ theo hợp đồng:

\[
NetReceipt = GrossTransfer - ChargesDeducted
\]

Nếu ngân hàng ghi Có số tiền ròng, doanh nghiệp phải xác định người trả có nghĩa vụ thanh toán số gộp hay số ròng theo thỏa thuận. Không tự coi phí chuyển tiền bị khấu trừ là khách hàng đã trả đủ nếu hợp đồng yêu cầu người mua chịu đủ số tiền hóa đơn.

### 6.2. Phân bổ một khoản tiền vào nhiều hóa đơn

Với một giao dịch thu:

\[
ReceiptAmount = \sum AllocatedAmount_i + UnappliedAmount
\]

Mỗi khoản phân bổ cần có Invoice ID, số tiền, ngày giá trị, quy tắc phân bổ và người/phê duyệt nếu xử lý thủ công. Tổng phân bổ không được vượt số tiền thực nhận hợp lệ.

### 6.3. Nhiều khoản tiền vào một hóa đơn

Với một hóa đơn:

\[
OutstandingInvoice = InvoiceAmount - \sum ValidAllocatedReceipts
\]

Nếu hóa đơn 80 triệu được thanh toán 50 triệu và 25 triệu, số còn thiếu là 5 triệu. Một giao dịch retry 25 triệu cùng mã giao dịch ngân hàng không làm số đã thu tăng thành 100 triệu.

### 6.4. Trả thiếu

Nếu nhận thấp hơn số phải trả:

- Phân bổ theo chỉ thị hoặc thứ tự đã thỏa thuận.
- Giữ phần còn thiếu trong công nợ.
- Cập nhật trạng thái hóa đơn một phần.
- Không phát hành xác nhận thanh toán đủ.
- Theo dõi ngày giá trị và nghĩa vụ còn thiếu để tính phí/lãi chậm trả nếu hợp đồng cho phép.

### 6.5. Trả thừa

Nếu nhận vượt số phải thu:

- Phân bổ tối đa số nghĩa vụ hợp lệ.
- Ghi nhận phần vượt là tiền ứng trước/số dư có hoặc khoản phải trả theo chính sách.
- Không ghi tăng doanh thu chỉ vì khách hàng nộp thừa.
- Không tự động bù trừ sang hóa đơn/khoản vay khác nếu không có chỉ thị hoặc quyền bù trừ.
- Xác định hoàn trả, giữ lại hoặc phân bổ kỳ sau theo thỏa thuận.

### 6.6. Thu gộp cho nhiều khách hàng

Một đại lý/đơn vị thu hộ có thể chuyển một khoản tổng cho nhiều khách hàng. Phải có bảng kê chi tiết hoặc dữ liệu phân bổ được chấp nhận, tổng các dòng phải khớp tiền thực nhận. Nếu bảng kê thiếu dòng hoặc tổng không khớp, chỉ phân bổ phần xác định chắc chắn; phần chênh lệch để chờ tra soát.

## 7. Tình huống thực hành: tài khoản chuyên thu CA-001

### 7.1. Hồ sơ doanh nghiệp

Công ty An Phú dùng một tài khoản chuyên thu thực tế CA-001. Ngân hàng cấp tài khoản ảo VA-C001 cho khách hàng C001. Tài khoản ảo này nhận diện khách hàng; mã hóa đơn trong nội dung chuyển tiền xác định nghĩa vụ cụ thể.

| Hồ sơ | Giá trị |
|---|---|
| Tài khoản chuyên thu | CA-001 |
| Tài khoản ảo | VA-C001 |
| Khách hàng | C001 |
| Hóa đơn INV-27041 | 120.000.000 VND |
| Hóa đơn INV-27042 | 80.000.000 VND |
| Tổng công nợ | 200.000.000 VND |
| Ngày đến hạn giả định | 15/05/2027 |

### 7.2. Các khoản tiền vào tài khoản

| Bank Txn ID | Số tiền | Tài khoản ảo/nội dung | Người nộp | Kết quả ban đầu |
|---|---:|---|---|---|
| TX-001 | 120.000.000 | VA-C001 / INV-27041 | Tài khoản đã đăng ký của C001 | Khớp hóa đơn A. |
| TX-002 | 50.000.000 | VA-C001 / INV-27042 | Tài khoản đã đăng ký của C001 | Thanh toán một phần hóa đơn B. |
| TX-003 | 25.000.000 | VA-C001 / INV-27042 | Tài khoản đã đăng ký của C001 | Thanh toán thêm hóa đơn B. |
| TX-004 | 10.000.000 | Không có VA, nội dung thiếu mã | Người nộp tên gần giống một khách hàng khác | Chưa xác định được người nộp/nghĩa vụ. |
| TX-005 | 5.000.000 | VA-C001 / INV-27042 | Tài khoản bên thứ ba | Khớp khách hàng/hóa đơn nhưng chờ xác nhận trả hộ. |

Sau đó ngân hàng gửi lại thông báo của TX-003 do lần phản hồi đầu bị timeout. Thông báo gửi lại vẫn có cùng Bank Txn ID TX-003, cùng số tiền và cùng giao dịch gốc; đây là retry, không phải khoản tiền thứ sáu.

### 7.3. Nhận diện và phân bổ

| Giao dịch | Số tiền nhận | Số phân bổ | Số chưa phân bổ | Lý do |
|---|---:|---:|---:|---|
| TX-001 | 120.000.000 | 120.000.000 vào INV-27041 | 0 | VA và mã hóa đơn khớp; payer đã đăng ký. |
| TX-002 | 50.000.000 | 50.000.000 vào INV-27042 | 0 | Thanh toán một phần. |
| TX-003 | 25.000.000 | 25.000.000 vào INV-27042 | 0 | Giao dịch độc lập có ID riêng. |
| TX-004 | 10.000.000 | 0 | 10.000.000 | Không đủ dữ liệu định danh; không dựa riêng vào tên/số tiền. |
| TX-005 | 5.000.000 | 0 tạm thời | 5.000.000 | Bên thứ ba trả thay, chờ xác minh/ủy quyền. |
| **Tổng** | **210.000.000** | **195.000.000** | **15.000.000** | |

Kết quả công nợ:

- INV-27041 đã thu đủ 120 triệu, số còn phải thu bằng 0.
- INV-27042 đã được phân bổ 75 triệu, còn phải thu 5 triệu.
- 10 triệu TX-004 đang chờ xác định người nộp và nghĩa vụ.
- 5 triệu TX-005 đã nhận nhưng chờ xác minh người trả thay trước khi phân bổ.
- Tổng tiền vào CA-001 là 210 triệu; tổng phân bổ công nợ là 195 triệu; tổng tiền chưa phân bổ là 15 triệu.

Nếu TX-005 được xác minh hợp lệ là khoản trả thay theo chính sách, phân bổ 5 triệu vào INV-27042. Khi đó hóa đơn B được thanh toán đủ 80 triệu, tổng phân bổ thành 200 triệu và chỉ còn 10 triệu TX-004 chờ tra soát. Số dư tiền trong CA-001 không thay đổi khi chỉ chuyển trạng thái phân bổ nội bộ.

### 7.4. Vì sao TX-003 retry không phải khoản thu thứ tư?

TX-003 đã có một dòng tiền thực tế 25 triệu, đã được ghi nhận và phân bổ. Khi thông báo cùng Bank Txn ID đến lại:

- Tra cứu giao dịch gốc TX-003.
- Xác nhận đã có một lần ghi Có CA-001 và một lần phân bổ INV-27042.
- Trả lại trạng thái đã xử lý.
- Không tăng tiền vào tài khoản thêm 25 triệu.
- Không giảm công nợ INV-27042 thêm 25 triệu.

Nếu khách hàng chuyển thêm 25 triệu với Bank Txn ID khác và một dòng tiền ghi Nợ/ghi Có riêng, đó là khoản độc lập. Cần ghi nhận khoản mới; nếu hóa đơn đã đủ, phần vượt thành số dư có/tiền ứng trước theo chính sách.

### 7.5. Đối chiếu số tiền cuối kỳ

Theo ví dụ, chưa tính phí ngân hàng:

\[
CashReceived = 120 + 50 + 25 + 10 + 5 = 210\ triệu
\]

\[
ARApplied = 120 + 50 + 25 = 195\ triệu
\]

\[
Unapplied = 10 + 5 = 15\ triệu
\]

\[
CashReceived = ARApplied + Unapplied = 210\ triệu
\]

Sau khi xác minh TX-005 và phân bổ 5 triệu:

\[
ARApplied = 200\ triệu,\quad Unapplied = 10\ triệu
\]

Phép đối chiếu này phải khớp với sao kê CA-001 và sổ phụ công nợ. Không cộng retry TX-003 thêm lần nữa.

## 8. Người nộp khác người có nghĩa vụ thanh toán

### 8.1. Các trường hợp hợp lệ có thể gặp

- Công ty mẹ thanh toán hóa đơn cho công ty con.
- Đại lý thu tiền từ nhiều người mua rồi chuyển gộp.
- Người thân nộp tiền cho khách hàng cá nhân.
- Đơn vị bảo hiểm/đối tác thanh toán thay theo thỏa thuận.
- Bên mua hàng thanh toán từ tài khoản của đơn vị được ủy quyền.

Mỗi trường hợp cần có căn cứ chấp nhận payer bên thứ ba và xác định rõ hóa đơn/khoản phải thu được thanh toán.

### 8.2. Thông tin cần xác minh

- Payer thực tế và chủ tài khoản nguồn theo dữ liệu ngân hàng.
- Customer/debtor có nghĩa vụ theo hợp đồng.
- Mối quan hệ giữa payer và debtor.
- Chỉ thị hoặc ủy quyền thanh toán thay nếu cần.
- Mã hóa đơn, hợp đồng và mục đích thanh toán.
- Có dấu hiệu trả nhầm, gian lận, tranh chấp hoặc yêu cầu hoàn tiền không.

Không thay đổi chủ thể khách hàng trên hóa đơn chỉ vì payer là bên thứ ba. Không hoàn trả tiền cho người khác với người có quyền nhận nếu chưa xác minh căn cứ và quyền sở hữu.

### 8.3. Khi không chấp nhận thanh toán bên thứ ba

Nếu chính sách hoặc hợp đồng không cho phép khoản trả thay, doanh nghiệp/ngân hàng cần:

- Giữ khoản tiền ở trạng thái chờ xác minh theo quy trình.
- Không phân bổ vào hóa đơn để đánh dấu đã thanh toán.
- Yêu cầu chứng từ hoặc chỉ thị bổ sung.
- Nếu phải trả lại, xác minh đúng tài khoản nguồn và người có quyền nhận.
- Lưu mã giao dịch gốc và mã hoàn trả liên kết.

Không giữ tiền vô thời hạn mà không có trạng thái, thời hạn xử lý và người phụ trách.

## 9. Quản lý mapping tài khoản ảo và vòng đời mã thu

### 9.1. Cấp mới

Khi cấp tài khoản ảo:

- Xác định đối tượng mapping: khách hàng, hợp đồng, hóa đơn hay đơn hàng.
- Kiểm tra mã chưa được cấp cho đối tượng khác trong khoảng thời gian chồng lấn.
- Ghi ngày bắt đầu hiệu lực, ngày hết hiệu lực và trạng thái.
- Kiểm tra tài khoản chuyên thu đích.
- Gửi hướng dẫn thanh toán đúng cho khách hàng.

### 9.2. Thay đổi mapping

Nếu tài khoản ảo được chuyển từ khách hàng này sang khách hàng khác, phải xử lý giao dịch đến muộn có thể còn tham chiếu mapping cũ. Cần ngày hiệu lực, phiên bản mapping và quy tắc tra cứu lịch sử. Không thay mapping hiện tại rồi áp ngược cho mọi giao dịch cũ.

### 9.3. Đóng mã

Khi hóa đơn đã thu đủ hoặc mã hết hạn:

- Ngừng nhận diện tự động cho khoản thu mới nếu quy tắc yêu cầu.
- Giữ khả năng tra cứu lịch sử.
- Xác định cách xử lý tiền đến muộn.
- Không tái sử dụng mã ngay khi đóng nếu còn thời gian giao dịch có thể đến.

### 9.4. Sai tài khoản ảo

Nếu payer nhập nhầm VA nhưng nội dung chuyển có mã hóa đơn đúng, giao dịch cần được đánh giá theo quy tắc đối chiếu. Nếu hai dấu hiệu mâu thuẫn, không tự phân bổ. Nếu có đủ căn cứ xác nhận sai sót nhập liệu và người có thẩm quyền duyệt, ghi nhận điều chỉnh có audit trail.

## 10. Phí, ngoại tệ và ngày giá trị

### 10.1. Phí chuyển tiền

Phải xác định người chịu phí và số tiền hóa đơn cần nhận. Nếu hóa đơn 100 triệu nhưng ngân hàng ghi Có 99,9 triệu sau phí 100.000 đồng:

- Nếu hợp đồng yêu cầu người mua chịu phí và doanh nghiệp phải nhận đủ 100 triệu, công nợ còn thiếu 100.000 đồng.
- Nếu hợp đồng quy định người bán chịu phí, số tiền 99,9 triệu có thể được coi là thanh toán đủ theo điều khoản.

Không tự kết luận trả thiếu chỉ từ số tiền ròng mà chưa kiểm tra điều khoản phí.

### 10.2. Thu bằng ngoại tệ

Nếu hóa đơn bằng VND nhưng người trả chuyển ngoại tệ, phải xác định:

- Đồng tiền tài khoản chuyên thu được phép nhận.
- Tỷ giá và thời điểm quy đổi.
- Phí ngân hàng trung gian và phí chuyển đổi.
- Số tiền ròng được ghi Có.
- Ngày giá trị và cách xử lý chênh lệch tỷ giá.

Không dùng tỷ giá hiện tại để sửa lại một giao dịch đã được ghi nhận theo ngày giá trị trước đó nếu không có căn cứ điều chỉnh.

### 10.3. Ngày giá trị và ngày ghi sổ

Ngày khách hàng khởi tạo lệnh, ngày ngân hàng nhận tiền, ngày giá trị và ngày ghi sổ có thể khác nhau. Việc xác định hóa đơn thanh toán đúng hạn phải dựa trên mốc nhận tiền được công nhận trong hợp đồng/kênh thanh toán và ngày giá trị, không chỉ theo thời gian hiển thị ở ứng dụng.

Nếu tiền đã vào CA-001 đúng hạn nhưng file sao kê hoặc thông báo thu hộ đến muộn, doanh nghiệp phải đối chiếu lại ngày giá trị. Không tính phí chậm trả cho khách hàng chỉ vì dữ liệu đồng bộ nội bộ bị trễ.

## 11. Bút toán và biến động số dư

Tên tài khoản dưới đây mang tính mô tả. Cần phân biệt bút toán tại ngân hàng cung cấp tài khoản với bút toán kế toán của doanh nghiệp thụ hưởng.

### 11.1. Bút toán ở ngân hàng

Khi ngân hàng nhận một khoản chuyển tiền hợp lệ 120 triệu vào tài khoản chuyên thu của doanh nghiệp:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền thanh toán/clearing/tiền gửi tại ngân hàng thanh toán | | 120.000.000 |
| | Tiền gửi thanh toán của doanh nghiệp – CA-001 | 120.000.000 |

Nếu payer và doanh nghiệp cùng mở tài khoản tại một ngân hàng, bút toán nội bộ có thể là giảm tiền gửi payer và tăng tiền gửi doanh nghiệp. Cấu trúc tài khoản cụ thể phụ thuộc hệ thống và quy định kế toán.

Ngân hàng ghi nhận tiền vào tài khoản doanh nghiệp; việc doanh nghiệp phân bổ 120 triệu vào hóa đơn INV-27041 là bước quản lý công nợ ở sổ doanh nghiệp/dịch vụ thu hộ.

### 11.2. Bút toán tại doanh nghiệp khi nhận tiền và phân bổ

Theo ví dụ, tổng tiền nhận 210 triệu, trong đó 195 triệu được phân bổ và 15 triệu chưa phân bổ:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi ngân hàng – CA-001 | | 210.000.000 |
| | Phải thu khách hàng – INV-27041 | 120.000.000 |
| | Phải thu khách hàng – INV-27042 | 75.000.000 |
| | Tiền nhận chưa phân bổ/số dư có chờ xác minh | 15.000.000 |

Tổng Nợ và Có đều là 210 triệu. Phần 15 triệu phải có chi tiết theo từng giao dịch: 10 triệu TX-004 chưa rõ người nộp và 5 triệu TX-005 chờ xác minh thanh toán bên thứ ba.

### 11.3. Khi xác minh và phân bổ 5 triệu TX-005

Khi có đủ căn cứ chấp nhận thanh toán bên thứ ba:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền nhận chưa phân bổ – TX-005 | Phải thu khách hàng – INV-27042 | 5.000.000 |

Bút toán này chỉ chuyển trạng thái phân bổ công nợ; không tạo thêm dòng tiền vào ngân hàng. Công nợ INV-27042 giảm thêm 5 triệu và hóa đơn được thanh toán đủ.

### 11.4. Khi tìm được người nộp TX-004

Nếu tra soát xác định TX-004 thuộc khách hàng C002 và khách hàng chỉ định trả hóa đơn INV-27050, phân bổ 10 triệu theo chỉ thị và số phải thu thực tế. Nếu không xác định được nghĩa vụ hoặc khách hàng yêu cầu hoàn tiền, xử lý theo quy trình tiền nhận chưa phân bổ/hoàn trả.

### 11.5. Giao dịch bị trả lại

Nếu một khoản thu đã được phân bổ nhưng sau đó ngân hàng trả lại:

- Đối chiếu mã giao dịch gốc và mã reversal/return.
- Đảo đúng số tiền đã được ghi nhận là đã thu.
- Khôi phục công nợ tương ứng.
- Điều chỉnh số dư tiền ngân hàng theo dòng tiền trả lại.
- Lưu lịch sử nhận, phân bổ và trả lại.

Không xóa dòng tiền gốc hoặc chỉ sửa trạng thái hóa đơn mà không có bút toán điều chỉnh.

## 12. Phân biệt retry cùng giao dịch với hai khoản thu độc lập

### 12.1. Retry thông báo của cùng giao dịch

Ngân hàng đã ghi Có 25 triệu với Bank Txn ID TX-003 và gửi thông báo. Do timeout, thông báo được gửi lại cùng TX-003.

Kết quả đúng:

- Nhận diện TX-003 là giao dịch đã tồn tại.
- Trả lại trạng thái đã nhận/đã phân bổ của giao dịch gốc.
- Không tăng số dư CA-001 thêm 25 triệu.
- Không giảm công nợ hóa đơn thêm 25 triệu.
- Không tạo receipt ID thứ hai cho cùng dòng tiền.
- Lưu lần truyền lại để phục vụ tra soát, nhưng không tạo bút toán tiền mới.

### 12.2. Hai khoản thu độc lập từ cùng một tài khoản

Nếu payer chuyển 25 triệu bằng TX-003, sau đó chủ động chuyển thêm 25 triệu bằng TX-006:

- Hai giao dịch có hai Bank Txn ID riêng.
- Có hai dòng tiền ghi Nợ/ghi Có thực tế.
- Tổng tiền nhận tăng 50 triệu.
- Mỗi giao dịch có receipt/allocation riêng.
- Nếu hóa đơn đã thanh toán đủ sau TX-003, TX-006 trở thành khoản trả thừa/ứng trước hoặc được phân bổ theo chỉ thị hợp lệ.

Không coi TX-006 là retry chỉ vì cùng tài khoản nguồn, cùng số tiền, cùng người nộp và gần thời điểm TX-003.

### 12.3. Hai khoản thanh toán cùng số tiền và cùng mã hóa đơn

Một hóa đơn có thể được thanh toán hai lần do người trả không biết giao dịch đầu đã thành công. Nếu hai dòng tiền thực tế và hai mã ngân hàng riêng, cả hai khoản phải được ghi nhận. Khoản đầu thanh toán nghĩa vụ; khoản thứ hai là tiền thừa hoặc số dư có, trừ khi hóa đơn còn số dư đủ để nhận.

Ngược lại, cùng Bank Txn ID được gửi lại nhiều lần chỉ có một lần ghi nhận tiền và một lần phân bổ. Không deduplicate chỉ theo số tiền, tài khoản nguồn hoặc mã hóa đơn vì có thể làm mất một khoản thu độc lập hợp lệ.

### 12.4. Bảng phân biệt

| Dấu hiệu | Retry cùng giao dịch | Hai khoản thu độc lập |
|---|---|---|
| Bank Txn ID | Cùng ID gốc hoặc thông điệp retry liên kết | Hai ID riêng |
| Dòng tiền thực tế | Một lần ghi Nợ/ghi Có | Hai lần ghi Nợ/ghi Có |
| Số dư tài khoản chuyên thu | Tăng một lần | Tăng theo cả hai khoản |
| Receipt ID | Một receipt gốc | Hai receipt riêng |
| Phân bổ công nợ | Một lần | Mỗi khoản một lần |
| Phần vượt | Không tăng do retry | Có thể phát sinh số dư có nếu tổng tiền vượt nghĩa vụ |
| Đối soát | Một giao dịch gốc, nhiều lần truyền | Hai giao dịch và hai chứng từ riêng |

## 13. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Không có tài khoản ảo và thiếu mã hóa đơn | Tra cứu payer, tài khoản nguồn và chứng từ | Đưa vào chờ tra soát; không tự phân bổ theo tên/số tiền. |
| Tài khoản ảo khớp nhưng mã hóa đơn không khớp | Kiểm tra mapping và nội dung chuyển | Tạm dừng phân bổ tự động; xử lý mâu thuẫn. |
| Mã hóa đơn đúng nhưng tài khoản ảo thuộc khách hàng khác | Kiểm tra phiên bản mapping và ngày hiệu lực | Không tự chọn một dấu hiệu; xác minh trước khi phân bổ. |
| Tên người chuyển khác khách hàng | Kiểm tra payer bên thứ ba và ủy quyền | Chỉ phân bổ khi chính sách/căn cứ cho phép. |
| Tên người chuyển giống khách hàng khác | Đối chiếu VA, reference và tài khoản nguồn | Không nhận diện chỉ theo tên. |
| Một khoản chuyển trả nhiều hóa đơn | Kiểm tra chỉ thị/bảng kê và tổng tiền | Phân bổ từng hóa đơn; phần thiếu/thừa theo dõi riêng. |
| Nhiều khoản chuyển cho một hóa đơn | Đối chiếu từng Bank Txn ID | Cộng các giao dịch độc lập; không gộp mất dấu vết. |
| Trả thiếu | Kiểm tra thứ tự phân bổ | Giảm công nợ theo số hợp lệ; phần còn lại vẫn phải thu. |
| Trả thừa | Kiểm tra hóa đơn và chỉ thị | Ghi nhận số dư có/ứng trước; không ghi doanh thu tự động. |
| Đại lý chuyển gộp nhưng thiếu bảng kê | Đối chiếu tổng tiền và danh sách người mua | Chỉ phân bổ phần xác định; phần còn lại chờ bảng kê. |
| Tiền đến sai tài khoản chuyên thu | Kiểm tra người thụ hưởng và yêu cầu chuyển nhầm | Tra soát/chuyển trả theo quyền; không tự ghi vào công nợ. |
| Mã tài khoản ảo hết hiệu lực | Kiểm tra lịch sử mapping và ngày giá trị | Tra cứu mapping tại thời điểm giao dịch; không áp mapping mới ngược thời gian. |
| Tài khoản ảo được tái sử dụng | Kiểm tra phiên bản và thời gian | Phân biệt giao dịch đến muộn của chủ thể cũ và giao dịch mới. |
| Phí chuyển tiền bị khấu trừ | Kiểm tra điều khoản người chịu phí | Xác định số nghĩa vụ còn thiếu theo số gộp/ròng được thỏa thuận. |
| Chuyển ngoại tệ | Kiểm tra tỷ giá, phí và ngày giá trị | Quy đổi theo chính sách; lưu chênh lệch tỷ giá. |
| Tiền đã nhận nhưng file sao kê đến muộn | Đối chiếu giao dịch ngân hàng và ngày giá trị | Không tạo quá hạn do chậm file nội bộ. |
| Giao dịch bị trả lại sau phân bổ | Đối chiếu reversal/return | Khôi phục công nợ và điều chỉnh tiền theo đúng số bị trả. |
| Cùng Bank Txn ID được gửi lại | Tra cứu giao dịch gốc | Một lần ghi nhận tiền và một lần phân bổ. |
| Cùng tài khoản, cùng số tiền nhưng Bank Txn ID khác | Kiểm tra hai dòng tiền thực tế | Ghi nhận hai khoản độc lập nếu hợp lệ. |
| Không xác định được chủ thể nhận hoàn trả | Tra soát ngân hàng gửi và chứng từ | Giữ trạng thái chờ có thời hạn và người phụ trách. |
| Hóa đơn đã đóng nhưng tiền đến muộn | Kiểm tra ngày giá trị và trạng thái hóa đơn | Xác định trả thừa/ứng trước hoặc giao dịch thuộc kỳ khác. |
| Nhiều hóa đơn cùng số tiền | Đối chiếu mã hóa đơn/VA | Không phân bổ chỉ theo số tiền trùng. |

## 14. Tải cao, độ trễ và tính đúng của số dư

Trong ngày chốt công nợ, hàng nghìn khoản chuyển có thể cùng vào tài khoản chuyên thu. Ngân hàng và doanh nghiệp cần cập nhật tiền nhận, nhận diện payer, phân bổ hóa đơn và số dư công nợ nhanh nhưng không được đánh đổi tính đúng của dòng tiền.

### 14.1. Độ trễ cần theo dõi

- P95/P99 từ khi ngân hàng nhận tiền đến khi giao dịch xuất hiện trong sao kê/thông báo.
- P95/P99 từ khi nhận dữ liệu đến khi xác định được payer/customer.
- P95/P99 từ khi khớp hóa đơn đến khi công nợ được phân bổ.
- Tuổi tồn đọng tiền đã nhận nhưng chưa xác định người nộp.
- Tuổi tồn đọng giao dịch đã xác định khách hàng nhưng chưa xác định hóa đơn.
- Thời gian xử lý khoản trả bên thứ ba chờ xác minh.
- Thời gian xử lý giao dịch trả lại, reversal và hoàn tiền.
- Tỷ lệ retry, giao dịch trùng, phân bổ sai và tiền chờ quá hạn xử lý.

SLA phải phân biệt độ trễ ngân hàng/clearing với độ trễ file sao kê, mapping, phê duyệt bên thứ ba và cập nhật công nợ nội bộ.

### 14.2. Quy tắc bảo đảm tính đúng

- Một Bank Txn ID chỉ tạo một dòng tiền trong sổ nhận.
- Một dòng tiền chỉ được phân bổ tổng cộng tối đa bằng số tiền hợp lệ đã nhận.
- Hai Bank Txn ID riêng có hai dòng tiền thực tế phải được ghi nhận riêng.
- Không deduplicate chỉ theo payer, tài khoản nguồn, số tiền hoặc mã hóa đơn.
- Một hóa đơn không được giảm công nợ vượt số phải thu; phần thừa phải tách ra.
- Tiền chờ phân bổ không được dùng để đánh dấu hóa đơn đã thanh toán.
- Mapping tài khoản ảo phải đúng phiên bản và ngày hiệu lực.
- Số dư tài khoản chuyên thu phải khớp sao kê ngân hàng.
- Tổng phân bổ công nợ cộng tiền chưa phân bổ phải khớp tổng tiền nhận, sau khi xét phí/điều chỉnh hợp lệ.
- Reversal phải đảo đúng giao dịch và đúng phần đã phân bổ.

### 14.3. Giao dịch chưa rõ kết quả

Nếu payer báo đã bị trừ tiền nhưng CA-001 chưa thấy ghi Có, tra cứu Bank Txn ID, trạng thái clearing, ngân hàng gửi/nhận và ngày giá trị. Không yêu cầu khách hàng gửi lại bằng mã mới trước khi xác định giao dịch cũ thành công hay thất bại.

Nếu CA-001 đã được ghi Có nhưng file chi tiết không có mã nhận diện, ghi nhận tiền theo sao kê và đưa vào danh sách chưa phân bổ. Tra soát theo số tiền, thời gian, tài khoản nguồn, tên người chuyển, remittance information và ngân hàng gửi. Không tự phân bổ vào hóa đơn gần bằng số tiền.

Nếu thông báo cùng Bank Txn ID đến lại, trả trạng thái gốc. Nếu hai ID riêng cùng đến, đối chiếu hai dòng tiền và xử lý tuần tự trên số dư công nợ còn lại sau từng lần phân bổ.

## 15. Đối soát cuối ngày

### 15.1. Đối soát tiền vào tài khoản chuyên thu

Đối chiếu:

1. Số dư đầu ngày CA-001.
2. Tổng ghi Có theo sao kê ngân hàng.
3. Tổng ghi Nợ, phí, hoàn trả và giao dịch đảo.
4. Số dư cuối ngày theo sao kê.
5. Danh sách Bank Txn ID và payment reference.
6. Giao dịch đang clearing, bị trả lại hoặc chưa rõ kết quả.

### 15.2. Đối soát nhận diện và phân bổ

Đối chiếu:

- Tổng tiền nhận đã xác định khách hàng.
- Tổng tiền đã khớp hóa đơn.
- Tổng tiền đã phân bổ vào công nợ.
- Tổng tiền chưa phân bổ/chờ xác minh.
- Tổng tiền ứng trước/số dư có.
- Tổng tiền bên thứ ba chờ xác nhận.
- Số tiền bị trả lại hoặc đảo.

Theo ví dụ CTM-2027, tổng ghi Có CA-001 là 210 triệu; 195 triệu đã phân bổ; 15 triệu chưa phân bổ. Sau khi TX-005 được chấp nhận và phân bổ, tổng phân bổ là 200 triệu và tiền chưa phân bổ là 10 triệu. Tổng tiền vẫn là 210 triệu.

### 15.3. Đối soát công nợ

Đối chiếu số phải thu đầu kỳ, hóa đơn phát sinh, khoản thu đã phân bổ, điều chỉnh/miễn giảm và số phải thu cuối kỳ. Hóa đơn INV-27041 phải còn 0; INV-27042 còn 5 triệu trước khi TX-005 được xác minh và còn 0 sau khi phân bổ 5 triệu hợp lệ.

### 15.4. Sai lệch cần phát hiện

- Sao kê có tiền vào nhưng sổ nhận không có giao dịch.
- Một Bank Txn ID được ghi nhận hai lần do retry.
- Hai giao dịch độc lập bị gộp vì cùng tài khoản nguồn và số tiền.
- Tài khoản ảo được mapping sai khách hàng.
- Mã hóa đơn hợp lệ nhưng bị gán sang hóa đơn khác.
- Tiền chờ phân bổ bị ghi giảm công nợ.
- Tổng phân bổ vượt tiền thực nhận.
- Hóa đơn đã tất toán nhưng tiếp tục nhận phân bổ làm số dư âm.
- Tiền trả bên thứ ba được phân bổ khi chưa đủ căn cứ.
- Tiền bị trả lại nhưng công nợ không được khôi phục.
- Phí ngân hàng bị xử lý sai người chịu phí.
- Chênh lệch tỷ giá hoặc ngày giá trị làm số tiền phân bổ sai.
- Tổng tiền nhận không bằng tổng phân bổ cộng tiền chưa phân bổ sau điều chỉnh.

Mỗi sai lệch cần có Bank Txn ID, tài khoản chuyên thu, VA, payer, Customer ID, Invoice ID, số tiền, đồng tiền, ngày giá trị, trạng thái, bút toán và người xử lý. Không sửa số dư công nợ bằng tay nếu chưa xác định dòng tiền hoặc quy tắc phân bổ tạo ra chênh lệch.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để kiểm tra tài khoản chuyên thu và nhận diện người nộp tiền. Quy tắc payer bên thứ ba, phí, ngoại tệ, ngày giá trị và thứ tự phân bổ phải theo thỏa thuận thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CM-01 | VA-C001 được mapping duy nhất với C001 trong thời hạn hiệu lực | Nhận diện khách hàng C001; không coi VA là tài khoản tiền gửi độc lập nếu mô hình chỉ dùng định tuyến. |
| CM-02 | VA-C001 và INV-27041 cùng khớp | Có thể tự động nhận diện hóa đơn nếu không có dấu hiệu rủi ro khác. |
| CM-03 | VA chỉ xác định khách hàng, không có mã hóa đơn | Không tự chọn một hóa đơn nếu khách hàng có nhiều khoản phải thu. |
| CM-04 | Chỉ có tên payer và số tiền trùng | Không tự động xác định khách hàng/hóa đơn. |
| CM-05 | VA và mã hóa đơn mâu thuẫn | Đưa vào ngoại lệ, không tự chọn một dấu hiệu. |
| CM-06 | Payer khác debtor nhưng có ủy quyền hợp lệ | Ghi nhận đúng payer và phân bổ cho debtor theo chỉ thị. |
| CM-07 | Payer bên thứ ba chưa được xác minh | Tiền nhận được theo dõi chờ; chưa phân bổ công nợ. |
| CM-08 | Một khoản tiền có chỉ thị phân bổ cho hai hóa đơn | Tổng phân bổ bằng tiền hợp lệ; lưu số tiền riêng từng hóa đơn. |
| CM-09 | Một hóa đơn 80m nhận 50m và 25m qua hai Bank Txn ID | Đã thu 75m, còn phải thu 5m. |
| CM-10 | Hóa đơn 100m nhận 110m | Phân bổ tối đa 100m; 10m còn lại là số dư có/ứng trước theo chính sách. |
| CM-11 | Ngân hàng ghi Có 99,9m sau khi khấu trừ phí 100k trên nghĩa vụ 100m | Xác định phần thiếu theo điều khoản người chịu phí. |
| CM-12 | Tiền nhận đúng ngày giá trị nhưng file sao kê đến muộn | Không đánh dấu chậm thanh toán chỉ do file nội bộ đến trễ. |
| CM-13 | Mapping VA thay đổi ngày 01/06 | Giao dịch ngày trước đó tra theo phiên bản mapping cũ. |
| CM-14 | VA hết hạn nhưng giao dịch đến muộn có ngày giá trị trước khi hết hạn | Tra cứu mapping theo ngày giá trị và chính sách giao dịch đến muộn. |
| CM-15 | Hai giao dịch cùng tài khoản nguồn, cùng số tiền, hai Bank Txn ID | Ghi nhận hai khoản độc lập nếu có hai dòng tiền thực tế. |
| CM-16 | Cùng Bank Txn ID TX-003 được gửi lại | Một dòng tiền, một receipt và một lần phân bổ. |
| CM-17 | TX-003 đã được phân bổ 25m, retry cùng ID | Không tăng tiền nhận hoặc giảm công nợ thêm 25m. |
| CM-18 | TX-006 là khoản chuyển riêng 25m sau TX-003 | Ghi nhận thêm 25m; nếu hóa đơn đã đủ thì xử lý số dư có. |
| CM-19 | TX-004 10m không có VA/mã hóa đơn | Theo dõi chưa phân bổ; không gán theo tên gần giống. |
| CM-20 | TX-005 5m vào VA-C001 nhưng payer bên thứ ba | Chờ xác minh; sau khi chấp nhận mới phân bổ vào INV-27042. |
| CM-21 | CTM-2027 nhận 210m, phân bổ 195m | Còn 15m chưa phân bổ; tổng tiền phải đối chiếu bằng 210m. |
| CM-22 | TX-005 được xác minh và phân bổ 5m | Tổng AR applied 200m, unapplied 10m; tiền CA-001 không tăng thêm. |
| CM-23 | Đại lý chuyển gộp 1 tỷ nhưng bảng kê chỉ giải thích 950m | Chỉ phân bổ 950m; 50m chờ bảng kê/tra soát. |
| CM-24 | Một khoản thu bị ngân hàng trả lại sau phân bổ | Đảo đúng số đã thu và khôi phục công nợ tương ứng. |
| CM-25 | Tiền ngoại tệ dùng thanh toán hóa đơn VND | Dùng tỷ giá/ngày giá trị và phí theo chính sách; lưu chênh lệch. |
| CM-26 | Hóa đơn đã tất toán nhưng nhận khoản tiền độc lập mới | Không làm số dư hóa đơn âm; ghi nhận số dư có/ứng trước hoặc chờ chỉ thị. |
| CM-27 | Một VA bị cấp trùng cho hai khách hàng trong cùng thời gian | Từ chối/đưa lỗi mapping xử lý; không tự phân bổ giao dịch. |
| CM-28 | Hàng nghìn khoản thu đến đồng thời | Không vượt số phải thu; không bỏ giao dịch độc lập; P95/P99 được theo dõi theo SLA. |
| CM-29 | Sổ CA-001 khác sao kê ngân hàng | Tạo sai lệch theo Bank Txn ID, số tiền, ngày giá trị và người xử lý. |
| CM-30 | Cuối ngày còn giao dịch chưa rõ người nộp/kết quả | Có trạng thái chờ, reference, số tiền, người phụ trách và hạn tra soát; không tự phân bổ. |

## 17. Checklist trước khi xác nhận khoản thu

- [ ] Đúng tài khoản chuyên thu và người thụ hưởng.
- [ ] Đúng Bank Txn ID/payment reference và trạng thái tiền thực nhận.
- [ ] Đã xác định ngày giá trị, ngày ghi sổ và đồng tiền.
- [ ] Tài khoản ảo đúng mapping và phiên bản hiệu lực.
- [ ] Mã khách hàng, hợp đồng và hóa đơn không mâu thuẫn.
- [ ] Payer thực tế được ghi nhận riêng với debtor/customer.
- [ ] Thanh toán bên thứ ba có căn cứ/ủy quyền nếu cần.
- [ ] Số tiền ròng, phí và quy tắc người chịu phí đã được kiểm tra.
- [ ] Thứ tự phân bổ và số tiền vào từng hóa đơn được xác định.
- [ ] Phần thiếu, phần thừa và tiền chưa phân bổ được theo dõi riêng.
- [ ] Retry cùng giao dịch không tạo thêm dòng tiền hoặc receipt.
- [ ] Hai giao dịch độc lập được ghi nhận theo hai Bank Txn ID/dòng tiền.
- [ ] Reversal/return được liên kết với giao dịch gốc.
- [ ] Sổ tiền ngân hàng, sổ nhận và sổ công nợ đối chiếu được.
- [ ] Giao dịch chưa rõ kết quả có người phụ trách và hạn tra soát.

Tài khoản chuyên thu cho biết tiền được tập trung ở đâu; tài khoản ảo và mã thanh toán giúp nhận diện người nộp hoặc nghĩa vụ; sổ công nợ xác định khoản nào đã được thanh toán. Ba lớp này phải đối chiếu được nhưng không thay thế nhau. Tiền chỉ làm giảm công nợ sau khi đã được nhận hợp lệ, xác định đúng khách hàng/hóa đơn và phân bổ theo quy tắc. Retry cùng Bank Txn ID chỉ là lần gửi lại một giao dịch; hai khoản chuyển độc lập từ cùng tài khoản phải được ghi nhận riêng theo hai dòng tiền thực tế.
