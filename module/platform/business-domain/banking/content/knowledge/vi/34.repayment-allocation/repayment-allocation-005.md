# Số tiền khách hàng nộp lớn hơn nghĩa vụ cần thu

Khi khách hàng chuyển hoặc nộp tiền để trả khoản vay, số tiền ngân hàng thực nhận có thể lớn hơn tổng nghĩa vụ đến hạn. Phần vượt có thể do khách chủ động nộp thêm, thanh toán trước một phần gốc, dùng số tiền theo thông báo cũ, trả gộp nhiều kỳ, trả cho nhiều khoản vay hoặc gửi lặp một lệnh sau khi chưa nhận được phản hồi. Mỗi nguyên nhân dẫn đến cách xử lý khác nhau.

**Tiền đã nhận không đồng nghĩa toàn bộ số tiền đã được phân bổ vào dư nợ gốc.** Ngân hàng phải xác định đúng nghĩa vụ mà khách yêu cầu thanh toán, tính lại số phải thu tại ngày giá trị có hiệu lực, phân bổ phần đến hạn theo hợp đồng và xử lý phần dư theo chỉ thị, thỏa thuận và chính sách. Phần tiền chưa được phân bổ phải được theo dõi riêng, không tự ghi nhận thành thu nhập, không tự cấn trừ sang khoản vay khác và không tự giảm gốc nếu chưa có căn cứ.

Bài này tập trung vào cách xử lý khi số tiền khách hàng nộp lớn hơn nghĩa vụ cần thu: xác định số tiền đến hạn, tính phần nộp thừa, phân biệt trả trước với tiền chưa phân bổ, hoàn trả hoặc giữ tiền, xử lý nhiều khoản vay, ghi sổ, tác động số dư, retry, timeout và đối soát. Các tỷ lệ, số tiền và quy tắc trong ví dụ là giả định để minh họa; phải áp dụng hợp đồng tín dụng, chỉ thị thanh toán, thỏa thuận với khách hàng và chính sách đang có hiệu lực.

## 1. Xác định đúng nghĩa vụ được thanh toán

Trước khi kết luận có tiền nộp thừa, cần xác định khoản thanh toán được gửi cho nghĩa vụ nào và số phải thu tại thời điểm có hiệu lực. Một khách hàng có thể có nhiều khoản vay, nhiều kỳ đến hạn và nhiều loại nghĩa vụ trên cùng một tài khoản.

| Phạm vi nghĩa vụ | Nội dung cần xác định |
|---|---|
| Một kỳ trả nợ | Gốc, lãi, phí và khoản đến hạn của đúng Schedule ID/Installment ID. |
| Nhiều kỳ của một khoản vay | Các kỳ quá hạn, kỳ hiện tại và kỳ tương lai có nằm trong chỉ thị thanh toán không. |
| Một khoản vay/facility | Tổng nghĩa vụ thuộc đúng hợp đồng tín dụng. |
| Nhiều khoản vay | Chỉ phân bổ qua nhiều khoản nếu khách đã chỉ định hoặc có điều khoản/quyền cấn trừ phù hợp. |
| Khoản vay và phí ngoài khoản vay | Xác định phí nào thuộc nghĩa vụ thanh toán, phí nào là khoản thu hộ hoặc dịch vụ riêng. |
| Khoản thanh toán tất toán | Gốc còn lại, lãi đến ngày tất toán, phí và nghĩa vụ khác theo bảng quyết toán. |

### 1.1. Phạm vi thanh toán không được suy ra chỉ từ CIF

Một khách hàng có thể có ba khoản vay nhưng lệnh chuyển tiền chỉ ghi mã khoản vay A. Không được tự lấy phần vượt của khoản A để trả khoản B nếu hợp đồng, chỉ thị khách hàng hoặc quyền cấn trừ không cho phép.

Nếu nội dung chuyển tiền không xác định rõ khoản vay, khoản tiền phải được tra soát hoặc đưa vào trạng thái chờ phân bổ theo quy trình. Không chọn khoản vay có dư nợ lớn nhất, đến hạn sớm nhất hoặc có khả năng thu hồi cao nhất chỉ vì hệ thống cần phân bổ tiền.

### 1.2. Tính nghĩa vụ tại ngày có hiệu lực

Số phải thu có thể khác số tiền trong thông báo cũ do khách đã trả một phần, lãi tiếp tục phát sinh, phí được miễn/điều chỉnh hoặc ngày giá trị thay đổi. Trước khi tính phần nộp thừa, phải xác định:

- Ngày giá trị thanh toán được dùng theo hợp đồng và kênh.
- Gốc còn phải thu tại thời điểm đó.
- Lãi trong hạn và lãi quá hạn đã phát sinh.
- Phí đến hạn và khoản thu hợp lệ khác.
- Khoản khách đã thanh toán trước đó cho cùng nghĩa vụ.
- Khoản miễn, giảm, hoàn hoặc điều chỉnh đã được phê duyệt.
- Thứ tự phân bổ khoản thanh toán theo hợp đồng.

Không dùng số phải thu tại thời điểm lập thông báo nếu đã có giao dịch hoặc thay đổi nghĩa vụ trước khi tiền được ghi nhận.

## 2. Phân biệt số tiền nhận, số phải thu và phần nộp thừa

Gọi:

- \(P\): số tiền ngân hàng đã nhận và xác nhận có hiệu lực cho khoản thanh toán.
- \(D\): tổng nghĩa vụ được phép thu cho phạm vi thanh toán tại ngày giá trị.
- \(A\): phần tiền được phân bổ để tất toán nghĩa vụ đó.
- \(E\): phần tiền vượt nghĩa vụ, chưa được phân bổ.

Trong trường hợp tiền nhận được dùng để thanh toán đầy đủ nghĩa vụ đã xác định:

\[
A=\min(P,D)
\]

\[
E=\max(0,P-D)
\]

Nếu khách thanh toán thiếu:

\[
S=\max(0,D-P)
\]

Trong đó \(S\) là phần nghĩa vụ còn thiếu sau khoản tiền đã nhận. Các công thức này chỉ dùng sau khi đã xác định đúng phạm vi nghĩa vụ, ngày giá trị và thứ tự phân bổ.

### 2.1. Ví dụ tính phần nộp thừa

Giả sử tại ngày giá trị thanh toán, khoản vay A có nghĩa vụ:

| Thành phần | Số phải thu |
|---|---:|
| Gốc đến hạn | 15.000.000 VND |
| Lãi đến hạn | 3.500.000 VND |
| Phí hợp lệ đến hạn | 250.000 VND |
| **Tổng nghĩa vụ D** | **18.750.000 VND** |

Khách chuyển 22.000.000 VND và ngân hàng đã xác nhận nhận đủ tiền:

\[
E=22.000.000-18.750.000=3.250.000\ \text{VND}
\]

Kết quả ban đầu:

- 18.750.000 VND được dùng để thanh toán nghĩa vụ đã xác định.
- 3.250.000 VND là phần vượt cần xử lý.
- Dư nợ gốc giảm 15.000.000 VND nếu thứ tự phân bổ và bút toán xác nhận phần gốc này đã được thanh toán.
- Không tự động giảm gốc thêm 3.250.000 VND chỉ vì tiền đã vào ngân hàng.

### 2.2. Phân biệt phần nộp thừa với khoản phải thu chưa xác định

Nếu khách chuyển 22 triệu nhưng nội dung chuyển tiền không có mã khoản vay, ngân hàng chưa biết 18,75 triệu thuộc nghĩa vụ nào. Không thể kết luận 3,25 triệu là tiền thừa cho đến khi xác định đúng khoản nợ và nghĩa vụ được chỉ định. Có thể phải ghi nhận toàn bộ 22 triệu vào tài khoản chờ phân bổ/tiền khách hàng chưa xác định.

### 2.3. Phần vượt chỉ được xác định sau khi xử lý các khoản đến hạn hợp lệ

Nếu khoản vay có kỳ quá hạn và kỳ hiện tại, phải xác định hợp đồng yêu cầu thu kỳ nào trước. Nếu khách chỉ định thanh toán toàn bộ khoản vay, phạm vi nghĩa vụ có thể gồm các kỳ quá hạn, kỳ hiện tại, lãi và phí đủ điều kiện. Không lấy một kỳ riêng lẻ làm D trong khi chỉ thị thanh toán bao gồm nhiều kỳ.

## 3. Các cách xử lý phần tiền nộp thừa

Phần vượt có thể được hoàn lại, giữ như khoản tiền khách chưa phân bổ, dùng làm khoản trả trước hoặc phân bổ cho nghĩa vụ khác nếu có căn cứ. Đây là các trạng thái khác nhau.

| Cách xử lý | Bản chất | Điều kiện cần có |
|---|---|---|
| Hoàn trả khách hàng | Trả lại phần tiền không cần dùng để thanh toán nghĩa vụ. | Xác nhận nguồn tiền, người thụ hưởng, số tiền, giao dịch nhận đã hoàn tất và phê duyệt theo quy trình. |
| Giữ tiền chờ chỉ thị | Theo dõi khoản tiền chưa phân bổ, chờ khách xác nhận cách xử lý. | Có mã khoản tiền, chủ thể, số dư còn giữ và trạng thái tra soát. |
| Ghi nhận tiền trả trước kỳ sau | Dùng tiền cho nghĩa vụ tương lai theo điều khoản/chỉ thị. | Xác định kỳ, ngày áp dụng, cách tính lãi và cách phân bổ. |
| Trả trước một phần gốc | Giảm dư nợ gốc ngoài lịch trả nợ thông thường. | Có yêu cầu/chấp thuận, tính lãi và phí trả trước nếu có, phê duyệt và cập nhật lịch. |
| Tất toán khoản vay | Dùng tiền để thanh toán toàn bộ nghĩa vụ còn lại. | Bảng quyết toán, ngày giá trị, phí/lãi và xác nhận tất toán. |
| Phân bổ sang khoản vay khác | Dùng phần tiền cho nghĩa vụ khác của khách. | Chỉ thị hoặc quyền cấn trừ hợp lệ, xác định đúng khoản vay và thứ tự ưu tiên. |

Không tự mặc định phần vượt phải được dùng trả gốc trước hạn. Cũng không tự mặc định phải hoàn tiền ngay nếu hợp đồng quy định giữ tiền để thanh toán nghĩa vụ đã được chỉ định hoặc còn khoản phải thu chưa được đối chiếu.

## 4. Phân biệt tiền trả trước, tiền chưa phân bổ và tiền chờ hoàn

Ba trạng thái này không thể thay thế cho nhau.

| Trạng thái | Ý nghĩa | Tác động đến dư nợ gốc |
|---|---|---|
| Tiền trả trước gốc | Khách yêu cầu dùng phần vượt để giảm gốc trước lịch. | Giảm gốc sau khi hoàn tất điều kiện và hạch toán. |
| Tiền ứng trước kỳ sau | Khách nộp tiền để thanh toán một hoặc nhiều kỳ tương lai. | Không nhất thiết giảm gốc ngay; ghi nhận khoản ứng trước và phân bổ theo kỳ/điều khoản. |
| Tiền chưa phân bổ | Chưa xác định được khoản vay/kỳ hoặc chưa có chỉ thị xử lý. | Không giảm gốc, lãi hay phí. |
| Tiền chờ hoàn | Đã xác định phải trả lại khách nhưng lệnh hoàn chưa hoàn tất. | Không giảm gốc; theo dõi khoản phải trả khách hàng. |
| Tiền đã hoàn | Khoản tiền đã được chuyển trả và xác nhận thành công. | Không ảnh hưởng dư nợ nếu khoản tiền đó chưa được phân bổ vào nghĩa vụ. |

### 4.1. Không ghi giảm gốc khi tiền còn ở trạng thái chờ

Nếu 3,25 triệu đang nằm trong tài khoản chờ phân bổ, dư nợ gốc chỉ giảm theo phần gốc đã được phân bổ từ 18,75 triệu. Nếu ghi giảm gốc trước khi có chỉ thị hoặc căn cứ trả trước, hệ thống có thể làm sai lãi, lịch trả nợ, tài sản bảo đảm và báo cáo dư nợ.

### 4.2. Tiền ứng trước kỳ sau không đồng nghĩa trả trước gốc

Nếu khách yêu cầu giữ 3,25 triệu để trả kỳ tháng sau, khoản tiền được ghi nhận là khoản ứng trước/tiền khách chờ phân bổ theo quy tắc kế toán. Khi kỳ sau đến hạn, hệ thống mới phân bổ vào gốc, lãi, phí theo thứ tự và số tiền thực tế. Không tự giảm dư nợ gốc ngay ngày nhận tiền nếu khách không yêu cầu trả trước gốc và hợp đồng không quy định như vậy.

### 4.3. Trả trước gốc có thể làm thay đổi lịch trả nợ

Nếu khách yêu cầu dùng phần vượt để trả trước gốc:

- Xác định số gốc được phép trả trước.
- Tính lãi đến ngày giá trị trả trước.
- Xác định phí trả nợ trước hạn nếu có.
- Xác định khoản vay cho phép giảm kỳ hạn hay giảm số tiền trả mỗi kỳ.
- Phê duyệt theo thẩm quyền và điều kiện hợp đồng.
- Ghi giảm gốc và cập nhật lịch trả nợ.
- Thông báo dư nợ và lịch mới cho khách hàng.

Không tự giảm kỳ thanh toán hoặc rút ngắn thời hạn khoản vay chỉ vì số dư gốc đã giảm.

## 5. Thứ tự phân bổ khoản tiền nhận được

Thứ tự phân bổ phụ thuộc hợp đồng và chính sách sản phẩm. Có thể có thứ tự thu phí, chi phí, lãi quá hạn, lãi trong hạn rồi đến gốc; sản phẩm khác có thể quy định thứ tự khác. Không tự giả định một waterfall dùng chung cho mọi khoản vay.

Một bảng phân bổ cần thể hiện:

| Thành phần | Nghĩa vụ trước thanh toán | Số tiền phân bổ | Còn phải thu |
|---|---:|---:|---:|
| Phí hợp lệ | 250.000 | 250.000 | 0 |
| Lãi đến hạn | 3.500.000 | 3.500.000 | 0 |
| Gốc đến hạn | 15.000.000 | 15.000.000 | 0 |
| **Tổng nghĩa vụ** | **18.750.000** | **18.750.000** | **0** |
| Tiền nhận | 22.000.000 |  |  |
| **Phần vượt** |  | **3.250.000** | Chờ xử lý |

Bảng trên minh họa thứ tự phí-lãi-gốc. Nếu hợp đồng quy định thu gốc trước hoặc có khoản quá hạn, phải lập bảng theo đúng điều khoản.

### 5.1. Không phân bổ vượt số phải thu của từng thành phần

Nếu phí phải thu là 250.000 VND, không phân bổ 300.000 VND vào phí chỉ để dùng hết số tiền nhận. Phần dư 50.000 VND vẫn phải được ghi nhận là tiền vượt hoặc được phân bổ vào thành phần khác chỉ khi có căn cứ.

### 5.2. Phân bổ nhiều kỳ

Nếu chỉ thị của khách bao gồm kỳ quá hạn và kỳ hiện tại, lập bảng riêng cho từng Schedule ID. Phần tiền nhận được được phân bổ theo thứ tự trong hợp đồng và chỉ thị. Phần vượt sau khi tất toán các kỳ được xác định ở cấp khoản vay hoặc facility.

### 5.3. Phân bổ nhiều khoản vay

Nếu khách có A và B nhưng lệnh chỉ định A, không dùng phần vượt của A để trả B nếu chưa có căn cứ. Nếu lệnh ghi rõ thanh toán A và B, phải ghi nhận hai phần phân bổ riêng, từng phần có mã khoản vay, kỳ và cấu phần gốc/lãi/phí.

## 6. Ví dụ đầy đủ: khách nộp 22 triệu cho nghĩa vụ 18,75 triệu

Dữ kiện giả định:

- Khoản vay A có kỳ đến hạn với gốc 15.000.000 VND.
- Lãi đến hạn 3.500.000 VND.
- Phí hợp lệ 250.000 VND.
- Tổng nghĩa vụ đến hạn là 18.750.000 VND.
- Khách chuyển 22.000.000 VND vào tài khoản thu nợ.
- Ngân hàng xác nhận giao dịch nhận tiền hoàn tất.
- Hợp đồng không tự động dùng tiền vượt để trả trước gốc.
- Khách chưa gửi chỉ thị cho phần 3.250.000 VND.

### 6.1. Xác định phần được phân bổ

\[
22.000.000-18.750.000=3.250.000\ \text{VND}
\]

| Khoản mục | Số tiền |
|---|---:|
| Tiền nhận | 22.000.000 VND |
| Nghĩa vụ đến hạn | 18.750.000 VND |
| Đã phân bổ | 18.750.000 VND |
| Tiền vượt chưa có chỉ thị | 3.250.000 VND |

### 6.2. Trạng thái sau khi phân bổ nghĩa vụ đến hạn

- Kỳ đến hạn được thanh toán đủ.
- Dư nợ gốc giảm 15.000.000 VND.
- Lãi phải thu giảm 3.500.000 VND.
- Phí phải thu giảm 250.000 VND.
- 3.250.000 VND vẫn là khoản tiền khách chưa phân bổ/chờ chỉ thị.
- Không ghi nhận 3.250.000 VND là thu nhập.
- Không giảm thêm dư nợ gốc khi chưa có chỉ thị hoặc căn cứ.

### 6.3. Khách yêu cầu hoàn 3,25 triệu

Sau khi xác nhận khoản tiền nhận đã hoàn tất, người nộp và tài khoản nhận hoàn hợp lệ, ngân hàng thực hiện hoàn 3.250.000 VND. Kết quả:

- Nghĩa vụ kỳ A vẫn đã được thanh toán đủ.
- Dư nợ gốc vẫn giảm 15.000.000 VND.
- Khoản tiền chờ hoàn giảm về 0 sau khi hoàn thành.
- Tài khoản nhận tiền được ghi Có 3.250.000 VND.
- Lưu mã giao dịch nhận ban đầu và mã giao dịch hoàn.

### 6.4. Khách yêu cầu trả trước gốc 3,25 triệu

Nếu hợp đồng cho phép và khách có chỉ thị hợp lệ:

- Tính lãi đến ngày giá trị trả trước.
- Tính phí trả nợ trước hạn nếu điều khoản có quy định.
- Xác định số tiền thực sự dùng giảm gốc sau khi trừ khoản phải thu hợp lệ.
- Có phê duyệt theo thẩm quyền.
- Ghi giảm gốc thêm 3.250.000 VND nếu toàn bộ phần vượt được chấp nhận là tiền trả trước gốc.
- Lập lại lịch trả nợ theo lựa chọn được duyệt.

Trong trường hợp này, tổng gốc giảm là 18.250.000 VND nếu phần gốc đến hạn 15 triệu và khoản trả trước 3,25 triệu đều được ghi nhận vào gốc. Kết quả này khác hoàn tiền hoặc giữ tiền chờ kỳ sau.

### 6.5. Khách yêu cầu giữ làm khoản trả kỳ sau

Nếu ngân hàng và khách thống nhất dùng 3.250.000 VND để thanh toán kỳ tương lai:

- Ghi nhận khoản tiền ứng trước/chờ phân bổ cho đúng khoản vay A.
- Lưu kỳ dự kiến hoặc quy tắc phân bổ.
- Không giảm gốc ngay nếu chưa thực hiện nghiệp vụ trả trước.
- Đến kỳ tiếp theo, tính nghĩa vụ thực tế và phân bổ số tiền ứng trước.
- Nếu số ứng trước lớn hơn nghĩa vụ kỳ tiếp theo, tiếp tục xử lý phần còn lại theo chỉ thị và điều khoản.

## 7. Khi nào phần vượt được dùng để trả trước gốc?

Không phải khoản nộp thừa nào cũng được xem là trả nợ trước hạn. Cần xác định ý định khách hàng và điều khoản sản phẩm.

| Điều kiện | Câu hỏi kiểm tra |
|---|---|
| Chỉ thị khách hàng | Khách yêu cầu trả trước gốc, trả kỳ sau hay hoàn tiền? |
| Hợp đồng | Có cho phép trả trước một phần không? |
| Thời điểm | Ngày giá trị trả trước là ngày nào? |
| Phí trả trước | Có phí và cách tính ra sao? |
| Lãi | Lãi tính đến ngày nào và có điều chỉnh kỳ lãi không? |
| Phê duyệt | Cấp nào được duyệt miễn phí/ngoại lệ hoặc thay đổi lịch? |
| Lịch trả nợ | Giảm số tiền kỳ, rút ngắn thời hạn hay giữ nguyên lịch? |
| Tài sản bảo đảm | Có cần cập nhật coverage hoặc điều kiện giải chấp không? |

### 7.1. Ví dụ phí trả nợ trước hạn

Giả sử phần khách yêu cầu trả trước gốc là 3.250.000 VND và hợp đồng quy định phí trả trước 1% trên số gốc trả trước:

\[
3.250.000\times1\%=32.500\ \text{VND}
\]

Nếu phí được khấu trừ từ chính phần tiền vượt và không có khoản khác, số tiền dùng giảm gốc có thể còn 3.217.500 VND. Nếu hợp đồng yêu cầu khách nộp phí riêng, phần giảm gốc vẫn là 3.250.000 VND và phí được thu riêng. Không tự chọn cách khấu trừ nếu hợp đồng quy định khác.

### 7.2. Giảm kỳ hạn hay giảm số tiền trả mỗi kỳ

Sau khi trả trước gốc, ngân hàng có thể:

- Giữ ngày kết thúc khoản vay và giảm số tiền gốc/lãi các kỳ còn lại.
- Giữ số tiền kỳ trả và rút ngắn thời hạn.
- Áp dụng cách khác theo sản phẩm.

Phải xác nhận lựa chọn của khách và phê duyệt. Không tự chọn phương án có lợi cho ngân hàng hoặc khách hàng khi hợp đồng chưa quy định.

### 7.3. Trả trước không đủ điều kiện

Nếu sản phẩm không cho phép trả trước một phần, hoặc hồ sơ chưa đáp ứng điều kiện, phần vượt vẫn được giữ/hoàn theo quy trình. Không ghi giảm gốc rồi mới xin phê duyệt sau.

### 7.4. Tác động đến hạn mức và tài sản bảo đảm

Nếu khoản vay thuộc hạn mức quay vòng, phần gốc được thu hồi có thể làm tăng hạn mức còn được rút sau khi bút toán trả gốc có hiệu lực và đáp ứng điều kiện tái sử dụng. Phần lãi, phí hoặc khoản tiền còn chờ phân bổ không làm tăng hạn mức khả dụng.

Với hạn mức không quay vòng, thu gốc làm giảm dư nợ đã sử dụng nhưng không tự khôi phục quyền giải ngân. Nếu hạn mức đã hết hiệu lực, bị đình chỉ hoặc có điều kiện giải ngân chưa hoàn thành, không mở lại khả năng rút vốn chỉ vì khách nộp thêm tiền.

Có thể minh họa hạn mức còn khả dụng của facility quay vòng bằng công thức:

L_available = max(0, L_effective - P_used - H)

Trong đó L_effective là hạn mức còn hiệu lực, P_used là phần gốc đang sử dụng và H là phần hạn mức đã giữ cho các giải ngân được chấp thuận nhưng chưa hoàn tất. Chỉ cập nhật sau khi giao dịch thu gốc/giải ngân đã được xác nhận; định nghĩa thực tế phải theo sản phẩm.

Nếu khoản vay có tài sản bảo đảm, trả gốc làm giảm exposure và có thể cải thiện tỷ lệ bảo đảm. Điều đó không tự động giải chấp tài sản; phải kiểm tra nghĩa vụ còn được bảo đảm, điều kiện hợp đồng và phê duyệt giải chấp riêng.

## 8. Hoàn trả phần tiền nộp thừa

Hoàn tiền là một giao dịch tài chính riêng. Ngân hàng phải xác minh khoản tiền đã nhận, số dư còn được hoàn, người nộp, tài khoản nhận và quyền phê duyệt.

### 8.1. Điều kiện trước khi hoàn

- Giao dịch nhận tiền đã có kết quả cuối cùng.
- Phần tiền vượt chưa được phân bổ vào nghĩa vụ khác.
- Không có khoản thu hồi/đảo giao dịch đang chờ.
- Xác định đúng khách hàng/người nộp và chủ sở hữu tiền.
- Tài khoản nhận hoàn hợp lệ theo quy trình.
- Có chỉ thị hoặc căn cứ hoàn.
- Số tiền hoàn không vượt số dư tiền chưa phân bổ.
- Có phê duyệt theo hạn mức và quyền được giao.
- Kiểm tra giao dịch nhận gốc và các lần hoàn trước đó.

Không hoàn tiền chỉ dựa trên thông tin khách đọc qua điện thoại nếu quy trình yêu cầu xác nhận bằng kênh có kiểm soát.

### 8.2. Hoàn về tài khoản nguồn

Nếu chính sách yêu cầu hoàn về tài khoản nguồn, phải đối chiếu tài khoản đó với giao dịch nhận gốc. Nếu tài khoản nguồn đã đóng, bị khóa hoặc không nhận được tiền, xử lý theo quy trình ngoại lệ và xác minh tài khoản thay thế. Không tự chuyển phần tiền vượt sang tài khoản của bên thứ ba.

### 8.3. Hoàn một phần

Nếu khách yêu cầu hoàn 2 triệu trong tổng phần vượt 3,25 triệu:

- Hoàn 2 triệu sau khi phê duyệt.
- Còn 1,25 triệu tiếp tục ở trạng thái chưa phân bổ hoặc theo chỉ thị khác.
- Không ghi nhận đã hoàn toàn bộ phần vượt.
- Lưu số tiền đã hoàn, số còn giữ và mã giao dịch hoàn.

### 8.4. Hoàn sau khi đã phân bổ nhầm

Nếu phần vượt đã bị phân bổ nhầm vào gốc hoặc kỳ khác, phải điều chỉnh phân bổ trước hoặc đồng thời với hoàn theo quy trình kế toán. Không vừa giữ khoản giảm gốc vừa hoàn toàn bộ số tiền tương ứng. Điều chỉnh phải liên kết với bút toán gốc, lý do và người phê duyệt.

## 9. Tiền nộp thừa và nhiều khoản vay của cùng khách hàng

Một khách hàng có thể có nhiều khoản vay tại cùng ngân hàng. Việc có cùng CIF không tự tạo quyền chuyển phần nộp thừa giữa các khoản vay.

| Tình huống | Cách xử lý |
|---|---|
| Khách chỉ định trả khoản A | Phân bổ nghĩa vụ A; phần vượt của A giữ/hoàn/trả trước theo chỉ thị. |
| Khách chỉ định trả A và B | Phân bổ từng phần theo chỉ thị; lưu mã khoản vay và kỳ. |
| Khách không ghi mã khoản vay | Tra soát theo nội dung, người nộp, tài khoản, số tiền và lịch đến hạn; chưa rõ thì chờ phân bổ. |
| Hợp đồng cho phép cấn trừ giữa các nghĩa vụ | Kiểm tra phạm vi, điều kiện và thứ tự cấn trừ trước khi thực hiện. |
| Một khoản vay quá hạn, khoản khác đang đúng hạn | Chỉ cấn trừ theo quyền hợp đồng/chỉ thị; không tự ưu tiên khoản quá hạn. |
| Khoản vay đã tất toán, khách vẫn chuyển tiền | Kiểm tra tiền nộp nhầm/nộp thừa và thực hiện hoàn hoặc xử lý theo chỉ thị. |

### 9.1. Ví dụ hai khoản vay

Khách có:

- Khoản A: nghĩa vụ đến hạn 18.750.000 VND.
- Khoản B: nghĩa vụ đến hạn 4.000.000 VND.
- Khách chuyển 22.000.000 VND và nội dung chỉ định khoản A.

Kết quả:

- 18.750.000 VND được phân bổ cho A.
- 3.250.000 VND là phần vượt của A.
- Khoản B vẫn còn nghĩa vụ 4.000.000 VND.
- Không tự lấy 3.250.000 VND trả một phần khoản B nếu chưa có chỉ thị/quyền cấn trừ.

Nếu khách chỉ định rõ thanh toán A 18.750.000 và B 3.250.000, hoặc có quyền cấn trừ được áp dụng hợp lệ, phải tạo hai dòng phân bổ riêng.

### 9.2. Không gộp nghĩa vụ chỉ vì cùng một CIF

Mỗi khoản vay có dư nợ, lãi, phí, kỳ trả và điều kiện riêng. Báo cáo theo CIF có thể tổng hợp, nhưng sổ chi tiết phải cho biết tiền đã được phân bổ vào khoản vay nào. Không dùng số tổng khách nộp để đánh dấu tất cả khoản vay đã thanh toán.

## 10. Thanh toán vượt do khách dùng thông báo cũ hoặc tính sai

Khách có thể chuyển theo số tiền thông báo trước đó, trong khi nghĩa vụ đã thay đổi. Ví dụ khách trả trước một phần nhưng vẫn chuyển số tiền cũ, hoặc lãi/phí được điều chỉnh trước ngày tiền có hiệu lực.

### 10.1. Thông báo cũ lớn hơn nghĩa vụ hiện tại

Nếu khách đã trả một phần trước khi chuyển tiền còn lại, phải tính lại nghĩa vụ tại ngày giá trị. Phần tiền vượt so với số phải thu hiện tại không được thu thêm vào gốc nếu chưa có chỉ thị.

### 10.2. Thông báo cũ nhỏ hơn nghĩa vụ hiện tại

Nếu lãi tiếp tục phát sinh hoặc có phí hợp lệ đến ngày thanh toán, số tiền nhận có thể vẫn thiếu dù bằng thông báo cũ. Không kết luận có nộp thừa chỉ dựa trên số tiền thông báo; tính lại D theo hợp đồng.

### 10.3. Phí hoặc lãi bị tính sai

Nếu khoản phí không có căn cứ hoặc lãi tính sai, phải sửa nghĩa vụ trước khi xác định phần nộp thừa. Không giữ lại tiền của khách để bù khoản phí không hợp lệ. Khoản điều chỉnh phải có lịch sử, lý do và phê duyệt.

## 11. Nộp thừa bằng ngoại tệ hoặc có chênh lệch tỷ giá

Nếu khách thanh toán bằng đồng tiền khác đồng tiền nghĩa vụ, phải xác định tỷ giá, thời điểm quy đổi, phí chuyển đổi và cách xử lý chênh lệch theo hợp đồng.

| Thành phần | Kiểm soát |
|---|---|
| Đồng tiền nghĩa vụ | Đồng tiền ghi trong hợp đồng tín dụng. |
| Đồng tiền nhận | Đồng tiền thực tế ngân hàng nhận. |
| Tỷ giá áp dụng | Tỷ giá và thời điểm quy đổi theo điều khoản/kênh. |
| Phí chuyển đổi | Phân biệt phí ngân hàng và chênh lệch tỷ giá. |
| Số tiền được ghi nhận | Số tiền quy đổi thực tế vào nghĩa vụ. |
| Phần vượt | Xác định sau quy đổi và sau khi trừ phí hợp lệ. |
| Hoàn tiền | Xác định đồng tiền hoàn và tỷ giá nếu khác đồng tiền nhận. |

Ví dụ khách chuyển 1.000 USD cho nghĩa vụ 24.000.000 VND. Nếu tỷ giá quy đổi hợp lệ là 24.500 VND/USD, số tiền quy đổi là 24.500.000 VND trước phí. Phần vượt danh nghĩa là 500.000 VND trước khi xử lý phí và quy tắc tỷ giá. Không hoàn 500.000 VND bằng USD theo tỷ giá tùy chọn; phải theo điều khoản chuyển đổi và hoàn tiền.

## 12. Tác động đến số dư và bút toán

Khi nhận tiền, cần phân biệt khoản tiền đã nhận với khoản đã phân bổ. Bút toán thực tế phụ thuộc kênh nhận, sơ đồ tài khoản và chính sách kế toán.

### 12.1. Nhận tiền từ ngân hàng khác, chưa phân bổ

Giả sử ngân hàng nhận 22.000.000 VND vào tài khoản thu nợ nhưng chưa phân bổ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại ngân hàng thanh toán/tiền chờ quyết toán | 22.000.000 |  |
| Tiền khách hàng nộp chưa phân bổ/phải trả khách hàng |  | 22.000.000 |

Bút toán này ghi nhận tiền nhận và nghĩa vụ đối với khoản tiền chưa phân bổ theo cách hạch toán minh họa. Không ghi Có cho vay khách hàng toàn bộ 22 triệu nếu chưa biết phần nào là gốc, lãi, phí hoặc tiền nộp thừa.

### 12.2. Phân bổ 18,75 triệu vào nghĩa vụ đến hạn

Sau khi xác định đúng kỳ và thứ tự phân bổ giả định phí-lãi-gốc:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền khách hàng nộp chưa phân bổ/phải trả khách hàng | 18.750.000 |  |
| Cho vay khách hàng – gốc |  | 15.000.000 |
| Phải thu lãi cho vay |  | 3.500.000 |
| Phải thu phí |  | 250.000 |

Sau phân bổ:

- Dư nợ gốc giảm 15.000.000 VND.
- Lãi phải thu giảm 3.500.000 VND.
- Phí phải thu giảm 250.000 VND.
- Tiền khách hàng nộp chưa phân bổ còn 3.250.000 VND.

Nếu lãi/phí chưa được ghi nhận phải thu trước đó, tài khoản Có có thể là thu nhập hoặc tài khoản khác theo chính sách. Không ghi nhận thu nhập lãi/phí hai lần.

### 12.3. Hoàn 3,25 triệu cho khách

Khi có căn cứ hoàn và lệnh hoàn đã thực hiện:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền khách hàng nộp chưa phân bổ/phải trả khách hàng | 3.250.000 |  |
| Tiền gửi tại ngân hàng thanh toán/tiền chi hoàn |  | 3.250.000 |

Số dư khoản tiền chưa phân bổ giảm về 0. Dư nợ gốc không thay đổi do khoản tiền này chưa được phân bổ vào gốc.

### 12.4. Dùng phần vượt để trả trước gốc

Nếu khách có chỉ thị trả trước gốc và đủ điều kiện, phần vượt được chuyển khỏi khoản tiền chưa phân bổ vào gốc:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền khách hàng nộp chưa phân bổ/phải trả khách hàng | 3.250.000 |  |
| Cho vay khách hàng – gốc |  | 3.250.000 |

Nếu có phí trả trước, ghi nhận/thu riêng theo hợp đồng. Sau bút toán, dư nợ gốc giảm thêm 3,25 triệu và phải cập nhật lịch trả nợ.

### 12.5. Khách yêu cầu giữ cho kỳ sau

Nếu khoản tiền được giữ làm ứng trước kỳ sau, tiếp tục theo dõi ở tài khoản tiền khách chưa phân bổ/tiền ứng trước theo chính sách. Khi đến kỳ sau, chuyển sang phân bổ nghĩa vụ gốc, lãi, phí. Không ghi giảm gốc ngay nếu chưa thực hiện nghiệp vụ trả trước.

### 12.6. Thu trực tiếp từ tài khoản tiền gửi tại cùng ngân hàng

Nếu khách trả nợ bằng cách trích Nợ tài khoản tiền gửi nội bộ, bút toán có thể ghi Nợ nghĩa vụ tiền gửi khách hàng và ghi Có khoản cho vay/lãi/phí cho phần đã phân bổ. Phần vượt cần được ghi Có lại tài khoản tiền gửi hoặc ghi nhận khoản phải trả/tiền chưa phân bổ theo chỉ thị. Không vừa giảm tiền gửi toàn bộ vừa ghi nhận khoản tiền vượt như doanh thu.

## 13. Phê duyệt và quyền xử lý phần tiền vượt

Các hành động hoàn tiền, trả trước gốc, cấn trừ sang khoản vay khác và miễn/hoàn phí có thể có thẩm quyền khác nhau.

| Hành động | Nội dung phê duyệt cần có |
|---|---|
| Giữ tiền chưa phân bổ | Mã khách, nguồn tiền, số tiền, lý do và thời hạn tra soát. |
| Hoàn tiền | Người nhận, tài khoản nhận, số tiền, giao dịch gốc và lý do hoàn. |
| Trả trước gốc | Chỉ thị khách, số gốc trả trước, lãi, phí, ngày giá trị và lịch mới. |
| Ứng trước kỳ sau | Kỳ được ứng, cách phân bổ và thời hạn giữ tiền. |
| Cấn trừ sang khoản vay khác | Căn cứ hợp đồng/chỉ thị, khoản vay nhận tiền và thứ tự phân bổ. |
| Điều chỉnh khoản thu sai | Khoản gốc, nguyên nhân, bút toán đảo/điều chỉnh và cấp duyệt. |

### 13.1. Phân tách quyền lập và quyền duyệt

Người tiếp nhận yêu cầu có thể lập đề nghị hoàn hoặc trả trước nhưng không tự phê duyệt nếu vượt hạn mức. Hồ sơ cần lưu người lập, người duyệt, thời điểm duyệt, số tiền, lý do và chứng từ.

### 13.2. Không sửa số dư trực tiếp để xử lý nộp thừa

Không thay đổi dư nợ hoặc số dư tiền chưa phân bổ bằng thao tác ghi đè. Phải có giao dịch phân bổ, hoàn, điều chỉnh hoặc đảo bút toán liên kết với giao dịch gốc. Lịch sử phải thể hiện số tiền nhận, số đã phân bổ, số đã hoàn và số còn giữ.

## 14. Phân biệt retry một lần nộp với hai lần nộp hợp lệ

Một lệnh chuyển tiền bị gửi lại sau timeout có thể tạo cảm giác khách đã nộp hai lần. Ngược lại, khách có thể chủ động chuyển hai khoản riêng biệt cùng số tiền cho cùng một khoản vay. Phải phân biệt theo chỉ thị thanh toán, mã giao dịch nguồn và bằng chứng quyết toán.

**Retry cùng một lệnh** là cùng một chỉ thị chuyển tiền được gửi lại do không nhận được phản hồi. Các lần gửi phải liên kết cùng mã lệnh gốc và chỉ tạo một khoản tiền nhận có hiệu lực.

**Hai lần nộp hợp lệ** là hai chỉ thị độc lập, có mã giao dịch nguồn hoặc bằng chứng thanh toán riêng. Cả hai khoản đều là tiền thực nhận; nếu tổng lớn hơn nghĩa vụ, phần dư được xử lý như tiền nộp thừa.

| Tình huống | Dấu hiệu | Cách xử lý |
|---|---|---|
| Cùng lệnh chuyển tiền gửi lại | Cùng mã chỉ thị, mã tham chiếu gốc và nội dung kinh tế. | Tra cứu trạng thái gốc; không ghi Có tiền nhận lần hai. |
| Hai lệnh riêng cùng số tiền | Hai chỉ thị và hai mã giao dịch nguồn khác nhau. | Ghi nhận hai khoản nhận; phân bổ nghĩa vụ một lần và xác định phần vượt. |
| Hai khoản tiền về cùng ngày, cùng người nộp | Chỉ cùng người và ngày chưa đủ để kết luận trùng. | Đối chiếu mã tham chiếu, lệnh và sao kê nguồn. |
| Một khoản tiền nhận bị gửi lại thông điệp từ ngân hàng gửi | Cùng giao dịch settlement được truyền lại. | Chỉ ghi nhận một khoản nhận theo mã giao dịch. |
| Khách nộp lần hai sau khi kỳ đã thanh toán đủ | Giao dịch mới có bằng chứng tiền về riêng. | Ghi nhận tiền nộp thừa; không tự giảm gốc. |
| Một khoản nhận được phân bổ hai lần | Cùng payment ID liên kết hai bút toán phân bổ. | Dừng phân bổ, đảo/điều chỉnh phần trùng và đối soát. |
| Hai khoản nhận hợp lệ được phân bổ cùng một kỳ | Có hai payment ID riêng nhưng cùng một Schedule ID. | Cộng số đã phân bổ; không vượt nghĩa vụ; phần còn lại là tiền vượt. |

### 14.1. Ví dụ retry cùng lệnh

Khách có nghĩa vụ 18.750.000 VND và gửi lệnh PAY-1001 với số tiền 22.000.000 VND. Ngân hàng đã nhận tiền nhưng phản hồi bị timeout. Kênh gửi lại PAY-1001.

Kết quả đúng:

- Chỉ một khoản tiền nhận 22.000.000 VND.
- Chỉ một lần phân bổ 18.750.000 VND vào nghĩa vụ.
- Chỉ một phần vượt 3.250.000 VND.
- Lần gửi lại trả trạng thái của PAY-1001.
- Không tạo thêm 22 triệu tiền nhận hoặc thêm một khoản tiền vượt 3,25 triệu.

### 14.2. Ví dụ hai lần nộp hợp lệ

Khách có nghĩa vụ 18.750.000 VND. Khách gửi hai lệnh độc lập:

- PAY-2001: 18.750.000 VND.
- PAY-2002: 3.250.000 VND.

Hai lệnh có mã giao dịch nguồn riêng và đều đã quyết toán. Kết quả:

- Tổng tiền nhận: 22.000.000 VND.
- Nghĩa vụ đến hạn được phân bổ đủ 18.750.000 VND.
- Phần vượt 3.250.000 VND được ghi nhận riêng.
- Không loại bỏ PAY-2002 chỉ vì số tiền bằng phần vượt tính được.
- Xử lý PAY-2002 theo chỉ thị hoàn, giữ hoặc trả trước gốc.

### 14.3. Không chống trùng chỉ bằng số tiền

Hai giao dịch cùng người gửi, cùng tài khoản, cùng số tiền và cùng ngày vẫn có thể là hai lệnh hợp lệ. Ngược lại, cùng một lệnh có thể được truyền nhiều lần với thời điểm gửi khác nhau. Cần dựa vào mã chỉ thị, mã giao dịch nguồn, mã settlement, nội dung và bằng chứng tài khoản.

## 15. Timeout và giao dịch nộp thừa chưa rõ kết quả

Timeout không chứng minh tiền chưa đến. Trước khi tạo lệnh hoàn, phân bổ lại hoặc gửi lại yêu cầu, phải tra cứu giao dịch nhận gốc và trạng thái sổ.

| Điểm timeout | Bằng chứng cần tra cứu | Xử lý |
|---|---|---|
| Sau khi khách gửi lệnh | Mã lệnh nguồn, trạng thái ngân hàng gửi và tham chiếu. | Chờ kết quả cuối; không ghi nhận tiền chỉ từ màn hình khởi tạo. |
| Sau khi ngân hàng nhận tiền | Sao kê tài khoản nhận, settlement reference và payment ID. | Xác nhận một khoản tiền nhận; không tạo khoản nhận thứ hai. |
| Sau khi tính số phải thu | Schedule ID, ngày giá trị, gốc/lãi/phí và các khoản đã trả. | Tính lại với cùng dữ liệu; không tạo nghĩa vụ mới. |
| Sau khi phân bổ nghĩa vụ | Sổ khoản vay, sổ tiền chưa phân bổ và mã phân bổ. | Kiểm tra phân bổ đã ghi nhận chưa; không phân bổ lần hai. |
| Sau khi tạo yêu cầu hoàn | Mã hoàn, trạng thái gửi và tài khoản nhận. | Tra cứu lệnh hoàn gốc; không hoàn lần hai. |
| Sau khi tài khoản khách bị ghi Có tiền hoàn | Sao kê tài khoản nhận và mã giao dịch. | Xác nhận hoàn thành; không tạo khoản hoàn mới. |
| Sau khi trả trước gốc | Sổ khoản vay, bút toán gốc và lịch trả nợ mới. | Xác nhận gốc đã giảm và lịch đã cập nhật; không ghi giảm lần hai. |
| Sau khi chuyển phần vượt sang kỳ sau | Sổ ứng trước và Schedule ID tương lai. | Xác nhận khoản ứng trước đã được gắn một lần; không tạo số dư ứng trước trùng. |

### 15.1. Tiền đã nhận nhưng khoản vay chưa được giảm

Nếu tài khoản thu nợ đã nhận tiền nhưng sổ khoản vay chưa cập nhật, phải liên kết giao dịch nhận với khoản vay và kỳ trả nợ. Không yêu cầu khách chuyển lại và không tạo khoản tiền nhận thứ hai. Nếu phần nghĩa vụ đã được phân bổ nhưng phản hồi bị mất, truy vấn trạng thái phân bổ gốc.

### 15.2. Tiền chưa rõ đã nhận hay chưa

Giữ trạng thái pending/unknown. Tra cứu tài khoản nhận, clearing, mã tham chiếu và ngân hàng gửi. Chỉ xác nhận số tiền thực nhận sau khi có bằng chứng. Không tạo khoản phải hoàn cho một khoản tiền chưa được xác nhận đã nhận.

### 15.3. Hoàn tiền chưa rõ kết quả

Nếu lệnh hoàn timeout, không gửi thêm lệnh hoàn mới trước khi tra cứu lệnh gốc. Nếu tiền đã ghi Có tài khoản khách nhưng trạng thái hoàn chưa cập nhật, cập nhật từ bằng chứng giao dịch gốc. Nếu lệnh thất bại rõ ràng và chưa có dòng tiền, mới tạo lần hoàn mới có liên kết tới yêu cầu ban đầu.

### 15.4. Phân bổ gốc đã ghi nhưng lịch chưa cập nhật

Nếu bút toán giảm gốc đã thành công nhưng lịch trả nợ chưa tái lập, không ghi giảm gốc lần hai. Đối chiếu bút toán, số dư gốc và yêu cầu trả trước; sau đó cập nhật lịch với cùng mã sự kiện trả trước.

## 16. Nhiều khoản nộp, thanh toán một phần và số dư còn lại

Một kỳ có thể được thanh toán bằng nhiều lần nộp. Ngân hàng phải cộng số tiền đã nhận và phân bổ cho cùng kỳ, sau đó xác định số còn thiếu hoặc phần vượt.

### 16.1. Một kỳ nhận nhiều lần thanh toán

Ví dụ nghĩa vụ là 18.750.000 VND:

- Lần 1: nhận 10.000.000 VND.
- Lần 2: nhận 12.000.000 VND.
- Tổng nhận: 22.000.000 VND.

Nếu cả hai khoản là hai giao dịch độc lập đã quyết toán:

- Phân bổ tối đa 18.750.000 VND vào nghĩa vụ theo thứ tự hợp đồng.
- Phần còn thiếu sau lần 1 là 8.750.000 VND.
- Sau lần 2, kỳ được thanh toán đủ.
- Phần vượt cuối cùng là 3.250.000 VND.

Không phân bổ toàn bộ lần 1 và lần 2 vào gốc; phải phân bổ theo gốc, lãi, phí và thứ tự quy định.

### 16.2. Nhiều kỳ cùng được thanh toán bằng một khoản

Nếu khách chuyển 30 triệu để trả kỳ quá hạn và kỳ hiện tại, cần có phạm vi chỉ định hoặc căn cứ hợp đồng. Lập bảng phân bổ theo từng kỳ. Sau khi tất toán các kỳ được chỉ định, phần còn lại mới được xem là tiền vượt.

### 16.3. Số tiền nhận nhỏ hơn nghĩa vụ

Nếu khách chuyển 17 triệu cho nghĩa vụ 18,75 triệu, số còn thiếu là 1,75 triệu. Không coi khoản thanh toán là nộp thừa chỉ vì khách đã chuyển một số tiền lớn. Kỳ có thể được thanh toán một phần theo thứ tự hợp đồng; trạng thái quá hạn và lãi/phí được xác định theo quy tắc.

## 17. Tải cao, độ trễ và tính đúng của số dư

Vào ngày đến hạn, nhiều khách có thể nộp tiền lớn hơn số phải thu. Một tài khoản có thể nhận nhiều lệnh thanh toán trong thời gian ngắn, đồng thời có batch phân bổ, hoàn tiền hoặc trả trước gốc. Ngân hàng phải đảm bảo mỗi khoản nhận và mỗi nghĩa vụ chỉ được xử lý đúng một lần.

### 17.1. Không phân bổ cùng một khoản tiền nhiều lần

Một payment ID đã được phân bổ 18,75 triệu vào kỳ A thì lần xử lý lại không được phân bổ thêm 18,75 triệu. Nếu có hai payment ID hợp lệ, tổng tiền nhận có thể được cộng nhưng tổng phân bổ vào một kỳ không vượt nghĩa vụ được phép thu.

### 17.2. Không hoàn vượt số dư chưa phân bổ

Nếu phần vượt ban đầu là 3,25 triệu, khách đã được hoàn 2 triệu và 1 triệu đã được dùng trả trước gốc theo phê duyệt, số còn có thể hoàn tối đa là 250.000 VND. Không dùng số tiền vượt ban đầu để tính hoàn nếu đã có các giao dịch xử lý một phần.

### 17.3. Không dùng số dư cũ để quyết định phần vượt

Nếu một khoản thanh toán khác đã được phân bổ vào cùng kỳ trước khi giao dịch thứ hai được xử lý, số nghĩa vụ còn lại phải được cập nhật. Ví dụ kỳ 18,75 triệu đã nhận và phân bổ 10 triệu; khoản nhận tiếp theo 12 triệu chỉ cần 8,75 triệu để tất toán kỳ, phần vượt là 3,25 triệu.

### 17.4. Độ trễ và SLA

Cần xác định SLA cho:

- Xác nhận tiền nhận từ kênh thanh toán.
- Tra cứu nghĩa vụ cần thu theo ngày giá trị.
- Tính phần vượt sau khi trừ các khoản đã phân bổ.
- Cập nhật số dư khoản vay và tiền chưa phân bổ.
- Tạo yêu cầu hoàn và xác nhận kết quả.
- Ghi nhận trả trước gốc và lập lại lịch.
- Tra cứu trạng thái timeout/unknown.
- Đối soát tài khoản nhận, sổ khoản vay và sổ tiền khách.

Theo dõi P95/P99 thời gian xác nhận nhận tiền, thời gian phân bổ, thời gian hoàn, số khoản tiền chưa phân bổ, số yêu cầu hoàn pending, số lần phân bổ trùng, số dư khách chưa xử lý và tuổi khoản chưa đối soát. Ngưỡng SLA cụ thể do ngân hàng xác định theo kênh và sản phẩm; không đánh đồng phản hồi kỹ thuật với tiền đã được nhận hoặc hoàn.

## 18. Đối soát khoản nộp thừa

Đối soát phải nối được giao dịch nhận tiền với nghĩa vụ, phân bổ, số tiền vượt và cách xử lý phần còn lại.

| Nguồn | Dữ liệu cần đối chiếu | Mục tiêu |
|---|---|---|
| Chỉ thị thanh toán | Người nộp, khoản vay/kỳ, số tiền, nội dung và mã lệnh. | Xác định ý định thanh toán. |
| Sao kê/settlement | Số tiền thực nhận, ngày giá trị, mã tham chiếu và trạng thái. | Xác nhận tiền thực nhận. |
| Sổ khoản vay | Gốc, lãi, phí và nghĩa vụ tại ngày giá trị. | Tính đúng số phải thu. |
| Sổ phân bổ | Mã phân bổ, Schedule ID, cấu phần và số tiền. | Xác định số đã dùng cho nghĩa vụ. |
| Sổ tiền chưa phân bổ | Số tiền còn giữ, khách hàng, nguồn tiền và trạng thái. | Theo dõi phần vượt. |
| Sổ hoàn tiền | Mã hoàn, số tiền, tài khoản nhận và trạng thái. | Xác nhận tiền đã hoàn. |
| Sổ trả trước gốc | Chỉ thị, phê duyệt, ngày giá trị, số gốc giảm. | Xác nhận nghiệp vụ trả trước. |
| Lịch trả nợ | Lịch cũ/mới, kỳ còn lại và ngày hiệu lực. | Kiểm tra tác động trả trước. |
| Sổ kế toán | Bút toán nhận, phân bổ, hoàn và điều chỉnh. | Đảm bảo Nợ/Có và số dư khớp. |

### 18.1. Phương trình đối chiếu phần tiền nhận

Với một khoản tiền nhận đã quyết toán:

\[
P=A_d+A_p+A_f+A_x+R+U
\]

Trong đó:

- \(P\): tổng tiền nhận đã xác nhận.
- \(A_d\): phần phân bổ vào các nghĩa vụ đã đến hạn trong phạm vi được chỉ định.
- \(A_p\): phần dùng trả trước gốc đã được chấp thuận và hạch toán.
- \(A_f\): phần được ghi nhận là tiền ứng trước cho kỳ tương lai theo thỏa thuận.
- \(A_x\): phần được cấn trừ vào nghĩa vụ khác theo chỉ thị hoặc quyền hợp đồng hợp lệ.
- \(R\): phần đã hoàn cho khách.
- \(U\): phần còn giữ chưa phân bổ/chờ xử lý.

Các thành phần phải loại trừ lẫn nhau: một đồng chỉ được ghi nhận ở một trạng thái tại cùng thời điểm. Nếu tiền đã chuyển thành khoản ứng trước hoặc đã cấn trừ sang nghĩa vụ khác, không tiếp tục tính số đó trong U. Tổng các thành phần phải bằng P theo cùng đồng tiền và cùng phạm vi giao dịch.

### 18.2. Các phép đối chiếu bắt buộc

- Số tiền nhận khớp sao kê và settlement.
- Mỗi payment ID chỉ được ghi nhận một lần.
- Nghĩa vụ được xác định đúng khoản vay và kỳ.
- Số phải thu dùng đúng ngày giá trị và cấu phần gốc/lãi/phí.
- Tổng phân bổ không vượt số tiền nhận và không vượt nghĩa vụ được phép thu.
- Phần vượt bằng số nhận trừ số phân bổ hợp lệ.
- Số đã hoàn không vượt số tiền chưa phân bổ còn lại.
- Phần trả trước gốc có chỉ thị và phê duyệt.
- Tiền ứng trước kỳ sau gắn với đúng khoản vay/kỳ.
- Không tự cấn trừ sang khoản vay khác nếu thiếu căn cứ.
- Sổ tiền chưa phân bổ khớp tài khoản kế toán.
- Lịch trả nợ khớp dư nợ sau trả trước gốc.
- Retry không tạo thêm dòng tiền hoặc phân bổ.
- Hai khoản nộp độc lập đều được ghi nhận, kể cả khi cùng số tiền.
- Giao dịch pending/unknown có mã tham chiếu và người xử lý.

### 18.3. Phân loại sai lệch

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Nhận tiền nhưng chưa xác định khoản vay | Không có mã khoản vay hoặc nội dung không rõ. | Giữ chờ phân bổ, tra soát người nộp và chỉ thị. |
| Phần vượt bị ghi vào gốc | Gốc giảm lớn hơn phần được phân bổ hợp lệ. | Kiểm tra chỉ thị trả trước; điều chỉnh nếu ghi nhầm. |
| Phần vượt bị ghi nhận là thu nhập | Không có căn cứ doanh thu phí/lãi. | Đưa về khoản tiền khách chưa phân bổ/phải trả theo quy trình. |
| Phân bổ vượt nghĩa vụ | Tổng phân bổ lớn hơn D. | Dừng phân bổ và điều chỉnh phần vượt. |
| Hoàn tiền vượt số dư còn lại | Đã có hoàn/trả trước nhưng vẫn dùng số ban đầu. | Đối chiếu lịch sử xử lý và thu hồi/điều chỉnh theo quy trình. |
| Hai khoản vay bị cấn trừ tự động | Tiền chỉ định A nhưng lại giảm B. | Khôi phục phân bổ đúng, kiểm tra quyền cấn trừ. |
| Retry tạo hai khoản nhận | Cùng payment ID có hai bút toán nhận. | Giữ một khoản hợp lệ, đảo khoản trùng và đối soát settlement. |
| Hai khoản nộp hợp lệ bị coi là trùng | Hai payment ID riêng nhưng một khoản bị bỏ qua. | Ghi nhận đủ hai khoản và xác định phần vượt đúng. |
| Tiền hoàn đã đi nhưng sổ chưa cập nhật | Sao kê có Ghi Có cho khách nhưng sổ hoàn pending. | Liên kết giao dịch hoàn gốc và cập nhật trạng thái. |
| Trả trước gốc nhưng lịch chưa đổi | Dư nợ giảm nhưng kỳ tương lai vẫn theo số cũ. | Tái lập lịch theo quyết định trả trước, không giảm gốc lần nữa. |
| Sổ tiền chưa phân bổ lệch tài khoản | Số dư khoản phải trả khách không khớp tiền nhận trừ phân bổ/hoàn. | Tái lập phương trình đối chiếu theo payment ID. |

## 19. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Cách xử lý |
|---|---|---|
| Khách nộp tiền cho khoản vay đã tất toán | Không còn nghĩa vụ đến hạn. | Xác minh khoản nhận và hoàn/giữ theo chỉ thị; không tạo dư nợ âm. |
| Không rõ người nộp | Nội dung chuyển tiền thiếu thông tin. | Giữ chờ phân bổ và tra soát theo mã nguồn. |
| Người nộp khác người vay | Người thân/doanh nghiệp khác chuyển tiền. | Xác minh phạm vi thanh toán và ghi nhận đúng bên nộp/bên vay. |
| Khách muốn trả trước gốc nhưng sản phẩm hạn chế | Không đủ điều kiện trả trước một phần. | Giữ/hoàn phần vượt theo quy trình; không giảm gốc trước phê duyệt. |
| Khách muốn trả kỳ sau | Chưa đến hạn nhưng có tiền vượt. | Ghi nhận ứng trước theo đúng kỳ và điều khoản; không tự giảm gốc. |
| Có khoản quá hạn khác | Cùng khách có nhiều nghĩa vụ. | Áp dụng phạm vi chỉ định và quyền cấn trừ; không tự chuyển tiền. |
| Phí trả trước chưa xác định | Hợp đồng có điều khoản nhưng số tiền chưa tính. | Tính phí theo ngày giá trị và điều khoản trước khi xác nhận số gốc trả trước. |
| Thanh toán ngoại tệ | Đồng tiền nhận khác đồng tiền nghĩa vụ. | Quy đổi theo tỷ giá, ngày và phí được quy định. |
| Khoản nhận bị đảo/chargeback | Tiền đã ghi nhận nhưng ngân hàng gửi đảo giao dịch. | Đối chiếu trạng thái cuối, đảo phân bổ liên quan và tính lại nghĩa vụ. |
| Tiền nhận bị phong tỏa hoặc tranh chấp | Chưa thể sử dụng/hoàn ngay. | Giữ trạng thái phù hợp và xử lý theo căn cứ pháp lý/quy trình. |
| Tài khoản nguồn đóng | Không thể hoàn về tài khoản ban đầu. | Xác minh phương thức hoàn thay thế theo quy trình; không tự đổi người nhận. |
| Khách yêu cầu hoàn một phần | Chỉ một phần tiền vượt được hoàn. | Cập nhật số hoàn và số còn giữ chính xác. |
| Nhiều giao dịch cùng số tiền | Có thể là retry hoặc hai khoản nộp riêng. | Dựa vào mã lệnh và settlement, không chỉ số tiền/ngày. |
| Lãi phát sinh sau khi lập thông báo | Số phải thu thay đổi trước ngày giá trị. | Tính lại nghĩa vụ theo hợp đồng trước khi kết luận phần vượt. |
| Bút toán phân bổ thành công nhưng phản hồi mất | Kênh không nhận được kết quả cuối. | Tra cứu mã phân bổ gốc; không phân bổ lại. |

## 20. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra xử lý số tiền khách hàng nộp lớn hơn nghĩa vụ cần thu. Phạm vi thanh toán, thứ tự phân bổ, điều kiện trả trước, hoàn tiền và quyền cấn trừ phải lấy từ hợp đồng/chỉ thị có hiệu lực.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Nghĩa vụ 18,75 triệu, khách nộp 22 triệu. | Phân bổ tối đa 18,75 triệu vào nghĩa vụ; xác định phần vượt 3,25 triệu. |
| AC-02 | Nghĩa vụ gồm gốc 15 triệu, lãi 3,5 triệu, phí 250 nghìn. | Phân bổ từng cấu phần theo thứ tự hợp đồng; dư nợ gốc chỉ giảm 15 triệu nếu chưa có trả trước. |
| AC-03 | Khách chưa chỉ thị phần vượt. | Giữ phần vượt ở trạng thái tiền chưa phân bổ/chờ chỉ thị; không tự ghi giảm gốc hoặc thu nhập. |
| AC-04 | Khách yêu cầu hoàn toàn bộ phần vượt. | Hoàn đúng số dư chưa phân bổ sau khi xác nhận nguồn tiền, người nhận và phê duyệt. |
| AC-05 | Khách yêu cầu hoàn một phần 2 triệu trong phần vượt 3,25 triệu. | Hoàn 2 triệu; còn giữ 1,25 triệu, không đánh dấu đã hoàn toàn bộ. |
| AC-06 | Khách yêu cầu trả trước gốc phần vượt. | Kiểm tra điều kiện, phí, ngày giá trị, phê duyệt; giảm gốc và cập nhật lịch sau khi hoàn tất. |
| AC-07 | Khách yêu cầu giữ tiền trả kỳ sau. | Ghi nhận khoản ứng trước cho đúng khoản vay/kỳ; không tự giảm gốc ngay. |
| AC-08 | Khách chỉ định trả khoản A nhưng có khoản B cùng CIF. | Không tự cấn trừ phần vượt sang B nếu thiếu chỉ thị/quyền hợp đồng. |
| AC-09 | Chỉ thị thanh toán bao gồm A và B. | Tạo phân bổ riêng theo từng khoản vay/kỳ và cấu phần. |
| AC-10 | Số tiền thông báo cũ lớn hơn nghĩa vụ tại ngày giá trị. | Tính lại D và xác định phần vượt từ nghĩa vụ hiện tại, không dùng thông báo cũ. |
| AC-11 | Số tiền thông báo cũ nhỏ hơn nghĩa vụ hiện tại. | Tính đúng phần còn thiếu; không kết luận nộp thừa. |
| AC-12 | Hai khoản nộp độc lập 18,75 triệu và 3,25 triệu. | Ghi nhận hai payment ID riêng; phân bổ nghĩa vụ một lần và xác định phần vượt 3,25 triệu. |
| AC-13 | Cùng một lệnh 22 triệu được gửi lại sau timeout. | Chỉ một khoản tiền nhận 22 triệu; không ghi nhận thêm phần vượt. |
| AC-14 | Cùng payment ID bị ghi nhận hai lần. | Phát hiện trùng, giữ một khoản nhận hợp lệ và đảo khoản trùng. |
| AC-15 | Hai khoản cùng số tiền/người nộp/ngày nhưng mã giao dịch riêng. | Không tự loại một khoản; xác minh hai chỉ thị và ghi nhận cả hai nếu hợp lệ. |
| AC-16 | Tiền nhận chưa xác định khoản vay. | Ghi nhận chờ phân bổ; không tự giảm dư nợ bất kỳ khoản vay nào. |
| AC-17 | Tiền nhận 22 triệu, phân bổ 18,75 triệu. | Số dư tiền chưa phân bổ còn 3,25 triệu và khớp sổ kế toán. |
| AC-18 | Hoàn 3,25 triệu sau khi nghĩa vụ đã phân bổ đủ. | Giảm tiền chưa phân bổ về 0; dư nợ gốc không thay đổi do khoản hoàn. |
| AC-19 | Trả trước gốc 3,25 triệu được duyệt. | Giảm gốc thêm 3,25 triệu; cập nhật lịch và lãi theo ngày giá trị. |
| AC-20 | Phí trả trước 1% trên gốc 3,25 triệu. | Tính phí 32.500 VND theo giả định; xử lý khấu trừ/thu riêng theo hợp đồng. |
| AC-21 | Tiền ứng trước kỳ sau 3,25 triệu. | Theo dõi ứng trước; đến kỳ sau mới phân bổ nghĩa vụ theo quy tắc. |
| AC-22 | Khoản vay đã tất toán nhưng khách tiếp tục nộp tiền. | Không tạo dư nợ âm; ghi nhận khoản tiền khách và xử lý hoàn/giữ theo chỉ thị. |
| AC-23 | Hai khoản vay cùng đến hạn, khách chỉ định một khoản. | Phân bổ đúng khoản được chỉ định; không tự dùng phần vượt trả khoản còn lại. |
| AC-24 | Tiền nhận bằng ngoại tệ. | Quy đổi theo tỷ giá/ngày/chi phí hợp lệ; tính phần vượt sau quy đổi. |
| AC-25 | Tiền nhận bị đảo sau khi đã phân bổ. | Đảo/điều chỉnh phân bổ liên quan, tính lại nghĩa vụ và giữ dấu vết. |
| AC-26 | Lệnh hoàn timeout sau khi đã Ghi Có tài khoản khách. | Tra cứu lệnh hoàn gốc; không hoàn lần hai. |
| AC-27 | Phân bổ gốc thành công nhưng lịch chưa cập nhật. | Cập nhật lịch theo sự kiện gốc; không giảm dư nợ lần hai. |
| AC-28 | Nhiều khoản thanh toán cùng vào một kỳ trong thời gian ngắn. | Tổng phân bổ không vượt nghĩa vụ; phần vượt được tính theo số đã nhận và đã phân bổ mới nhất. |
| AC-29 | Tải cao với nhiều lệnh retry và hai khoản nộp độc lập. | Không mất giao dịch hợp lệ, không ghi nhận retry trùng; P95/P99 đạt SLA. |
| AC-30 | Đối soát cuối ngày tiền nhận, phân bổ, hoàn và tiền chưa phân bổ. | Phương trình P = A_d + A_p + A_f + A_x + R + U khớp; sai lệch có mã, nguyên nhân và người xử lý. |

Một ca nghiệm thu phải lưu mã khách hàng, mã khoản vay/facility, Schedule ID, payment ID, mã tham chiếu nguồn, số tiền nhận, ngày giá trị, nghĩa vụ tại ngày đó, cấu phần gốc/lãi/phí, số đã phân bổ, phần vượt, chỉ thị xử lý, phê duyệt, bút toán và trạng thái hoàn/giữ/trả trước. Với retry, phải chứng minh cùng một lệnh chỉ tạo một khoản tiền nhận và một lần phân bổ. Với hai khoản nộp độc lập, phải chứng minh hai giao dịch nguồn riêng được ghi nhận đầy đủ và phần vượt được xử lý theo chỉ thị.

## 21. Checklist xử lý khoản nộp lớn hơn nghĩa vụ

- Tiền đã thực nhận và có trạng thái cuối chưa?
- Payment ID và mã tham chiếu nguồn là gì?
- Khoản tiền thuộc khách hàng/người nộp nào?
- Khách chỉ định khoản vay và kỳ nào?
- Số phải thu được tính tại ngày giá trị nào?
- Có khoản trả trước hoặc miễn/giảm/hoàn đã cập nhật chưa?
- Gốc, lãi, phí và nghĩa vụ khác có được tách riêng không?
- Thứ tự phân bổ đã theo hợp đồng chưa?
- Tổng phân bổ có vượt nghĩa vụ không?
- Phần vượt còn bao nhiêu sau các lần phân bổ/hoàn trước?
- Khách muốn hoàn, giữ cho kỳ sau hay trả trước gốc?
- Trả trước gốc có được phép và có phí không?
- Hoàn tiền có đúng người nhận/tài khoản và đã được phê duyệt chưa?
- Có khoản vay khác cùng CIF nhưng không thuộc chỉ thị không?
- Có quyền cấn trừ giữa các nghĩa vụ không?
- Tiền nhận có đang pending, bị đảo hoặc bị tranh chấp không?
- Cùng payment ID đã được ghi nhận hoặc phân bổ trước đó chưa?
- Hai giao dịch cùng số tiền có mã nguồn riêng hay là retry?
- Bút toán nhận, phân bổ, hoàn và số dư chưa phân bổ có khớp không?
- Lịch trả nợ đã được cập nhật nếu có trả trước gốc chưa?
- Số dư tài khoản và dư nợ có nhất quán sau giao dịch không?
- Các khoản chờ xử lý có mã tham chiếu, tuổi khoản và người phụ trách không?

Khi khách hàng nộp nhiều hơn nghĩa vụ cần thu, ngân hàng phải phân bổ đúng phần đến hạn và theo dõi riêng phần vượt. Tiền vượt chỉ trở thành khoản trả trước gốc, khoản ứng trước kỳ sau, khoản cấn trừ nghĩa vụ khác hoặc khoản hoàn khi có căn cứ và chỉ thị phù hợp. Bút toán phải phân biệt tiền nhận, tiền đã phân bổ và tiền còn phải trả/giữ cho khách. Một lệnh chuyển tiền gửi lại chỉ tạo một khoản nhận; hai lệnh độc lập đã quyết toán đều là tiền thực nhận, dù cùng số tiền và cùng ngày. Đối soát theo payment ID, Schedule ID, sổ khoản vay, sổ tiền chưa phân bổ và sao kê giúp bảo đảm không thu trùng, không giảm gốc sai và không giữ/hoàn tiền vượt số dư thực tế.

