# Đọc chuỗi bút toán để tái lập số dư tại một thời điểm

Muốn xác định số dư của một tài khoản tại một thời điểm, cần đọc được số dư đầu kỳ, từng bút toán đã ghi sổ, các khoản đang giữ hoặc bị hạn chế và trạng thái giao dịch chưa hoàn tất. Một con số hiển thị trên kênh ngân hàng chỉ có ý nghĩa khi biết đó là số dư sổ cái, số dư khả dụng, số dư đã thanh toán hay một loại số dư riêng của sản phẩm.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Các loại số dư**. Nội dung tập trung vào cách tái lập số dư từ chuỗi bút toán và hồ sơ giao dịch; phân biệt số dư sổ cái với số dư khả dụng; xử lý khoản giữ, giao dịch chờ, bút toán đảo/hoàn; xác định mốc thời gian và đối soát kết quả. Ví dụ dùng tài khoản tiền gửi thanh toán để minh họa, sau đó mở rộng sang tiền gửi có kỳ hạn, khoản vay và thẻ tín dụng. Quy tắc cụ thể phải theo sản phẩm, hợp đồng và chính sách kế toán của ngân hàng.

## 1. Những loại số dư cần phân biệt

Không có một loại số dư duy nhất trả lời được mọi câu hỏi nghiệp vụ. Khi yêu cầu “số dư tài khoản lúc 12 giờ”, trước hết phải xác định đang hỏi số dư đã ghi sổ, số tiền có thể sử dụng hay số dư phục vụ tính lãi.

| Loại số dư | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| Số dư đầu kỳ (opening balance) | Số dư được chuyển tiếp từ kỳ trước tại mốc bắt đầu kỳ | Tài khoản bắt đầu ngày/kỳ với bao nhiêu tiền? |
| Số dư sổ cái (ledger/book balance) | Số dư hình thành từ các bút toán đã ghi sổ đến thời điểm xác định | Ngân hàng đã ghi nhận bao nhiêu trên sổ tài khoản? |
| Số dư cuối kỳ (closing balance) | Số dư sổ cái tại mốc kết thúc ngày/kỳ sau khi áp dụng các bút toán thuộc kỳ | Số dư được chốt trên sao kê hoặc báo cáo là bao nhiêu? |
| Số dư khả dụng (available balance) | Số tiền có thể sử dụng theo quy tắc sản phẩm sau khi tính các khoản giữ, phong tỏa và hạn mức được phép | Khách hàng có thể rút hoặc chuyển tối đa bao nhiêu tại thời điểm đó? |
| Số dư đã thanh toán/đã thu tiền (cleared/collected balance) | Phần tiền đã đáp ứng điều kiện thanh toán hoặc thu tiền theo quy tắc sản phẩm | Khoản ghi Có nào đã thực sự được phép sử dụng? |
| Khoản đang giữ (hold/reservation) | Số tiền dành trước cho giao dịch hoặc nghĩa vụ đang chờ | Bao nhiêu tiền đang bị dành và vì lý do gì? |
| Số dư bị hạn chế/phong tỏa | Phần số dư không được sử dụng do căn cứ pháp lý, hợp đồng hoặc kiểm soát tài khoản | Bao nhiêu tiền không thể sử dụng và căn cứ hạn chế là gì? |
| Số dư bình quân | Giá trị bình quân của số dư theo các mốc/ngày trong kỳ | Cơ sở tính lãi, phí hoặc điều kiện duy trì là gì? |
| Số dư tính lãi | Số dư được chọn theo quy tắc tính lãi, ngày giá trị và kỳ tính lãi | Lãi được tính trên cơ sở số dư nào? |

Một số kênh có thể dùng nhãn “số dư hiện tại” hoặc “current balance”. Tên gọi này không thống nhất giữa các ngân hàng. Cần tra định nghĩa sản phẩm để biết nó đang chỉ số dư sổ cái, số dư khả dụng hay số dư khác. Không suy luận loại số dư chỉ từ tên hiển thị.

### Số dư sổ cái và số dư khả dụng

Với tài khoản tiền gửi thanh toán, có thể dùng công thức khái quát:

**Số dư sổ cái tại thời điểm T = Số dư đầu kỳ + Tổng ghi Có đã ghi sổ đến T − Tổng ghi Nợ đã ghi sổ đến T.**

**Số dư khả dụng = Số dư sổ cái − Khoản giữ đang hiệu lực − Phần số dư bị hạn chế chưa nằm trong khoản giữ − Phần ghi Có tạm đã ghi sổ nhưng chưa được phép sử dụng + Hạn mức thấu chi còn khả dụng.**

Đây là công thức minh họa. Các thành phần bị trừ phải tách biệt, không chồng lấn: nếu một khoản phong tỏa đã nằm trong khoản giữ thì không trừ lần nữa; nếu một nghĩa vụ ghi Nợ đang chờ đã được dành tiền thì không tiếp tục trừ như một khoản riêng. Hạn mức thấu chi chỉ được cộng nếu hợp đồng cho phép và phần hạn mức đó còn khả dụng. Một khoản ghi Có đang chờ chưa được ghi sổ thì không cộng vào số dư sổ cái; nếu sản phẩm ghi Có tạm thời nhưng chưa cho sử dụng, phần đã ghi Có tạm phải được loại khỏi số dư khả dụng theo quy tắc.

Ví dụ, số dư sổ cái là 100.000.000 VND, khoản giữ thẻ 8.000.000 VND, khoản phong tỏa 5.000.000 VND và không có thấu chi. Số dư khả dụng là 87.000.000 VND. Khách hàng có 100 triệu trên sổ nhưng chỉ có thể sử dụng 87 triệu tại thời điểm đó.

## 2. Xác định đúng tài khoản, loại số dư và mốc thời gian

Trước khi cộng bút toán, phải xác định đối tượng và mốc cần tái lập. Cùng một tài khoản có thể có nhiều loại tiền, nhiều tiểu khoản hoặc nhiều trạng thái số dư.

Thông tin cần có:

- Mã khách hàng (CIF), mã tài khoản và chủ tài khoản.
- Loại tài khoản/sản phẩm: thanh toán, tiền gửi có kỳ hạn, khoản vay, thẻ tín dụng hoặc tài khoản chuyên dùng.
- Loại tiền của tài khoản.
- Số dư đầu kỳ và thời điểm số dư đầu kỳ có hiệu lực.
- Ngày, giờ chốt cần tái lập và múi giờ áp dụng.
- Loại số dư cần tính: sổ cái, khả dụng, đã thanh toán, bình quân hay số dư tính lãi.
- Phạm vi bút toán: giao dịch đã ghi sổ, giao dịch đảo/hoàn, điều chỉnh và các khoản giữ.

Một yêu cầu “số dư cuối ngày 15/05” cần làm rõ ngày nghiệp vụ và giờ khóa sổ. Nếu ngân hàng có giờ chốt riêng hoặc xử lý giao dịch cuối ngày theo lô, giao dịch tạo trước nửa đêm có thể được ghi sổ vào ngày làm việc tiếp theo. Cần dùng quy tắc ngày hạch toán và thời điểm ghi sổ của ngân hàng.

### Các mốc thời gian trong hồ sơ giao dịch

| Mốc | Ý nghĩa | Tác động khi tái lập |
|---|---|---|
| Thời điểm khách hàng tạo lệnh | Khi khách hàng bắt đầu/yêu cầu giao dịch | Chứng minh ý định; chưa chắc làm thay đổi số dư |
| Thời điểm ngân hàng tiếp nhận | Khi ngân hàng nhận được yêu cầu hợp lệ về mặt kênh | Có thể bắt đầu kiểm tra hoặc giữ tiền theo sản phẩm |
| Thời điểm phê duyệt | Khi lệnh được người có quyền chấp thuận | Không mặc nhiên là thời điểm ghi sổ |
| Thời điểm ghi sổ (posting timestamp) | Khi bút toán được ghi nhận vào sổ tài khoản | Là căn cứ chính để tái lập số dư sổ cái theo thời điểm thực tế |
| Ngày hạch toán (posting date) | Ngày nghiệp vụ mà bút toán được ghi vào sổ | Dùng cho sao kê, báo cáo và khóa sổ theo quy tắc ngân hàng |
| Ngày giá trị (value date) | Ngày có hiệu lực cho việc tính lãi hoặc quyền lợi liên quan theo sản phẩm | Có thể khác ngày ghi sổ; ảnh hưởng số dư tính lãi hoặc báo cáo theo ngày giá trị |
| Thời điểm quyết toán | Khi nghĩa vụ thanh toán giữa các bên/hệ thống được xác nhận | Cần thiết cho giao dịch liên ngân hàng hoặc giao dịch qua đối tác |
| Thời điểm đảo/hoàn | Khi bút toán bù trừ hoặc hoàn trả được ghi nhận | Tạo biến động mới; không xóa lịch sử ban đầu |

Phải phân biệt hai câu hỏi:

1. **Số dư ngân hàng đã ghi nhận tại thời điểm T**: dùng bút toán có thời điểm ghi sổ không muộn hơn T và các điều chỉnh đã ghi nhận đến T.
2. **Số dư theo ngày giá trị tại ngày D**: dùng quy tắc ngày giá trị và cách tính lãi/báo cáo của sản phẩm; một bút toán ghi sổ sau đó nhưng có ngày giá trị trước có thể làm thay đổi kết quả tính lãi hoặc báo cáo hồi tố.

Ví dụ, một khoản ghi Có được ghi sổ lúc 09:00 ngày 03/06 nhưng có ngày giá trị 02/06. Khi tái lập số dư đã ghi nhận lúc 18:00 ngày 02/06, khoản này chưa tồn tại trên sổ tại thời điểm đó. Khi tính lãi theo ngày giá trị, khoản tiền có thể được tính từ 02/06 nếu điều khoản và quy tắc sản phẩm cho phép. Không dùng ngày giá trị thay cho thời điểm ghi sổ trong mọi báo cáo.

## 3. Đọc một dòng bút toán

Một dòng bút toán tối thiểu cần xác định được tài khoản, loại tiền, số tiền, chiều Nợ/Có, thời điểm ghi sổ, ngày hạch toán, ngày giá trị, mã giao dịch và trạng thái. Khi có điều chỉnh hoặc đảo, cần có liên kết với bút toán gốc.

| Trường | Cách đọc |
|---|---|
| Account ID | Tài khoản mà dòng bút toán tác động |
| Journal ID | Định danh chứng từ hoặc dòng ghi sổ |
| Transaction ID | Định danh giao dịch nghiệp vụ; một giao dịch có thể sinh nhiều dòng bút toán |
| Debit/Credit | Chiều Nợ/Có trên tài khoản kế toán |
| Amount/Currency | Số tiền và loại tiền; không cộng các loại tiền khác nhau như cùng một đơn vị |
| Posting timestamp/date | Khi nào bút toán được ghi nhận và thuộc ngày hạch toán nào |
| Value date | Ngày giá trị dùng cho quy tắc tính lãi hoặc nghiệp vụ liên quan |
| Status | Đã ghi sổ, đang chờ, bị từ chối, đảo, hoàn trả hoặc trạng thái khác |
| Reversal/parent reference | Liên kết bút toán đảo/hoàn với bút toán gốc |
| Description/fee code | Nội dung giao dịch, loại phí hoặc mã nghiệp vụ |
| Sequence number | Thứ tự ghi sổ khi nhiều bút toán có cùng dấu thời gian |

### Quy ước Nợ/Có phụ thuộc loại tài khoản

Đối với tài khoản tiền gửi của khách hàng, số dư tiền gửi là khoản nợ phải trả của ngân hàng:

- Ghi Có tài khoản tiền gửi làm tăng số dư khách hàng.
- Ghi Nợ tài khoản tiền gửi làm giảm số dư khách hàng.

Đối với khoản vay, khoản phải thu cho vay là tài sản của ngân hàng:

- Ghi Nợ tài khoản cho vay thường làm tăng khoản phải thu gốc/giải ngân theo cấu trúc hạch toán.
- Ghi Có tài khoản cho vay thường làm giảm khoản phải thu khi khách hàng trả gốc hoặc khi có điều chỉnh phù hợp.

Trên giao diện khách hàng, khoản vay có thể hiển thị “dư nợ tăng” khi giải ngân và “dư nợ giảm” khi trả gốc. Không áp dụng máy móc quy ước số dư tiền gửi cho tài khoản khoản vay. Cần xác định tài khoản đang xem là tài khoản tiền gửi, tài khoản kế toán nội bộ hay tài khoản dư nợ.

### Một giao dịch có nhiều dòng bút toán

Chuyển tiền nội bộ 10.000.000 VND từ tài khoản A sang tài khoản B có thể tạo:

| Dòng | Tài khoản | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| 1 | Tiền gửi khách hàng A | 10.000.000 |  |
| 2 | Tiền gửi khách hàng B |  | 10.000.000 |

Nếu thu phí 3.000 VND, có thêm một cặp bút toán:

| Dòng | Tài khoản | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| 3 | Tiền gửi khách hàng A | 3.000 |  |
| 4 | Thu nhập phí dịch vụ |  | 3.000 |

Khi tái lập số dư tài khoản A, chỉ lấy hai dòng ghi Nợ trên A; không cộng dòng ghi Có của B hoặc thu nhập phí như thể chúng cũng tác động đến A. Khi kiểm tra cân bằng chứng từ, cần xem tất cả dòng thuộc cùng journal. Tổng Nợ bằng tổng Có theo từng loại tiền và quy tắc hạch toán.

## 4. Quy trình tái lập số dư tại một thời điểm

Để tái lập đúng số dư, cần đi theo thứ tự:

1. **Chốt đối tượng**: xác định đúng CIF, tài khoản, loại tiền và sản phẩm.
2. **Chốt câu hỏi**: cần số dư sổ cái, khả dụng, đã thanh toán hay số dư tính lãi; chốt thời điểm và múi giờ.
3. **Xác nhận số dư đầu kỳ**: lấy số dư cuối kỳ trước đã được đối soát, cùng loại số dư và loại tiền.
4. **Lấy chuỗi bút toán**: thu thập các dòng có tác động đến tài khoản trong phạm vi thời gian; lấy cả mã giao dịch, journal, ngày giá trị và trạng thái.
5. **Lọc theo trạng thái và thời điểm**: chỉ đưa bút toán đã ghi sổ vào phép tính sổ cái; loại lệnh nháp, chờ duyệt, bị từ chối hoặc chưa ghi sổ. Bút toán đảo/hoàn chỉ được tính khi chính bút toán đó đã ghi sổ; vẫn giữ dòng gốc trong lịch sử.
6. **Sắp xếp**: dùng thời điểm ghi sổ và số thứ tự ghi sổ; nếu trùng thời điểm, không tự sắp xếp theo mô tả hoặc mã giao dịch nếu ngân hàng có sequence number.
7. **Chuẩn hóa chiều biến động**: với tài khoản tiền gửi, ghi Có là cộng, ghi Nợ là trừ; với tài khoản khác phải theo bản chất tài khoản.
8. **Tính số dư chạy**: cộng/trừ lần lượt từng bút toán và lưu số dư sau từng dòng.
9. **Tính các thành phần ngoài sổ**: áp dụng khoản giữ, phong tỏa, ghi Có chưa được phép sử dụng và hạn mức theo quy tắc sản phẩm để ra số dư khả dụng.
10. **Kiểm tra đảo/hoàn**: giữ nguyên bút toán gốc và cộng/trừ bút toán đảo/hoàn theo thời điểm ghi sổ thực tế.
11. **Đối chiếu**: so sánh số dư tính được với sao kê, số dư lõi, báo cáo kế toán và dữ liệu thanh toán liên quan.
12. **Ghi nhận sai lệch**: mọi dòng không khớp phải có mã tra soát, nguyên nhân, người xử lý và thời hạn.

Không lấy trạng thái giao dịch trên màn hình thay cho trạng thái bút toán. Một lệnh có thể hiển thị “đang xử lý” trong khi khoản tiền đã được giữ; một giao dịch có thể đã ghi Nợ nhưng chưa có xác nhận cuối từ ngân hàng nhận. Phải đọc riêng trạng thái lệnh, trạng thái ghi sổ và trạng thái thanh toán.

## 5. Ví dụ tái lập số dư tài khoản tiền gửi thanh toán

Các dữ liệu dưới đây là giả định minh họa, dùng VND. Tài khoản không có thấu chi, không có khoản phong tỏa khác và số dư đầu ngày đã được đối soát.

**Thông tin đầu vào**

| Trường | Giá trị |
|---|---|
| Tài khoản | A |
| Loại tài khoản | Tiền gửi thanh toán VND |
| Số dư đầu ngày lúc 08:00 | 100.000.000 VND |
| Thời điểm cần tái lập | 12:00 cùng ngày |
| Loại số dư cần tính | Số dư sổ cái và số dư khả dụng |

**Chuỗi sự kiện**

| Thời điểm | Mã tham chiếu | Sự kiện | Trạng thái | Tác động lên sổ cái |
|---|---|---|---|---:|
| 08:00 | OPEN-01 | Số dư đầu ngày | Đã đối soát | 100.000.000 |
| 09:00 | TX-101/JRN-101 | Khách hàng nộp tiền mặt | Đã ghi sổ | +20.000.000 |
| 10:00 | TX-102/JRN-102 | Chuyển tiền ra | Đã ghi sổ | -30.000.000 |
| 10:05 | TX-103/JRN-103 | Thu phí chuyển tiền | Đã ghi sổ | -5.000 |
| 11:00 | TX-104 | Chuyển tiền đến đang chờ xác nhận | Chưa ghi sổ | 0 |
| 11:30 | HOLD-105 | Giữ tiền cho giao dịch thẻ | Đang hiệu lực | 0 |

**Tính số dư sổ cái tại 12:00**

\[
100.000.000 + 20.000.000 - 30.000.000 - 5.000
= 89.995.000\text{ VND}
\]

Giao dịch TX-104 chưa ghi sổ nên không được cộng 15.000.000 VND vào số dư. Khoản giữ HOLD-105 không phải bút toán nên cũng không làm thay đổi số dư sổ cái.

Giả sử khoản giữ thẻ là 8.000.000 VND và không có khoản hạn chế khác:

\[
\text{Số dư khả dụng} = 89.995.000 - 8.000.000
= 81.995.000\text{ VND}
\]

| Thành phần tại 12:00 | Số tiền |
|---|---:|
| Số dư sổ cái | 89.995.000 VND |
| Khoản giữ thẻ | 8.000.000 VND |
| Chuyển tiền đến đang chờ, chưa ghi sổ | 15.000.000 VND |
| Số dư khả dụng | 81.995.000 VND |

Khoản chuyển đến đang chờ được liệt kê để tra cứu nhưng chưa được cộng vào sổ cái hoặc số dư khả dụng trong ví dụ này. Nếu một sản phẩm cho phép ghi Có tạm thời trước khi hoàn tất thanh toán, phải thể hiện riêng khoản ghi Có chưa được phép sử dụng và loại nó khỏi số dư khả dụng theo quy tắc.

### Số dư chạy sau từng bút toán

| Thứ tự | Bút toán | Biến động | Số dư sổ cái sau bút toán |
|---:|---|---:|---:|
| 0 | Số dư đầu ngày | — | 100.000.000 |
| 1 | JRN-101: ghi Có tiền mặt | +20.000.000 | 120.000.000 |
| 2 | JRN-102: ghi Nợ chuyển tiền | -30.000.000 | 90.000.000 |
| 3 | JRN-103: ghi Nợ phí | -5.000 | 89.995.000 |

Khi kiểm tra hồ sơ, số dư chạy phải khớp với số dư sau từng dòng trên sao kê hoặc sổ chi tiết. Nếu tổng cuối đúng nhưng một dòng giữa sai thứ tự, vẫn có thể tính sai số dư tại thời điểm giữa ngày.

## 6. Khoản giữ, phong tỏa và giao dịch chưa ghi sổ

Khoản giữ làm giảm số dư khả dụng nhưng chưa chắc làm thay đổi số dư sổ cái. Cần phân biệt khoản giữ do thẻ, chuyển tiền, bảo lãnh, ký quỹ hoặc nghĩa vụ khác.

| Thành phần | Có làm thay đổi số dư sổ cái? | Có thể ảnh hưởng số dư khả dụng? | Bằng chứng |
|---|---|---|---|
| Lệnh nháp | Không | Không | Hồ sơ nháp |
| Lệnh chờ phê duyệt | Thông thường không | Có thể, nếu sản phẩm dành trước tiền ở bước này | Trạng thái lệnh và mã giữ |
| Khoản giữ thẻ | Không, cho đến khi ghi sổ quyết toán | Có | Mã ủy quyền/hold, số tiền và thời hạn |
| Khoản giữ chuyển tiền | Không, nếu chưa ghi sổ | Có | Mã lệnh, trạng thái giữ và thời hạn |
| Phong tỏa tài khoản | Không nhất thiết tạo bút toán | Có | Căn cứ phong tỏa, phạm vi và số tiền |
| Giao dịch ghi Có chưa quyết toán | Có thể chưa; hoặc ghi Có tạm thời tùy sản phẩm | Thường chưa được sử dụng cho đến khi đủ điều kiện | Mã tham chiếu và trạng thái thanh toán |
| Giao dịch ghi Nợ đã ghi sổ | Có | Có, thông qua số dư sổ cái | Journal và sao kê |
| Giao dịch bị từ chối | Không nếu chưa ghi sổ | Khoản giữ phải được giải tỏa nếu đã tạo | Lý do từ chối và mã giải tỏa |

### Vòng đời khoản giữ

Một khoản giữ thường trải qua các trạng thái:

1. Được tạo khi giao dịch cần dành tiền.
2. Còn hiệu lực trong thời gian chờ thực hiện hoặc quyết toán.
3. Được chuyển thành bút toán ghi sổ khi giao dịch hoàn tất.
4. Được giải tỏa nếu giao dịch bị hủy, từ chối, hết hiệu lực hoặc số tiền quyết toán thấp hơn số tiền giữ.

Ví dụ, tài khoản có 50.000.000 VND khả dụng. Một giao dịch thẻ giữ 8.000.000 VND. Số dư sổ cái vẫn 50.000.000 VND, khả dụng còn 42.000.000 VND. Khi giao dịch được quyết toán 7.500.000 VND, ngân hàng ghi Nợ 7.500.000 VND và giải tỏa toàn bộ khoản giữ 8.000.000 VND. Số dư sổ cái còn 42.500.000 VND; khả dụng cũng là 42.500.000 VND. Phần chênh 500.000 VND được giải phóng, không được thu thêm hoặc giữ lại nếu không có căn cứ.

Nếu giao dịch bị từ chối, không tạo bút toán ghi Nợ tiền mua hàng; khoản giữ phải được giải tỏa. Nếu giao dịch chưa rõ kết quả, không giải tỏa quá sớm khi nghĩa vụ thanh toán vẫn có thể được xác nhận, cũng không để khoản giữ tồn tại vô thời hạn mà không có thời hạn xử lý.

## 7. Bút toán đảo, hoàn trả và điều chỉnh

Khi một giao dịch đã ghi sổ cần sửa sai, ngân hàng phải giữ dấu vết giao dịch ban đầu và ghi nhận bút toán đảo/hoàn hoặc điều chỉnh theo quy định. Không xóa dòng cũ rồi ghi lại số dư mới vì sẽ mất lịch sử và làm sai dấu vết kiểm toán.

### Đảo toàn bộ

Tài khoản A đã bị ghi Nợ 10.000.000 VND. Sau đó ngân hàng xác định giao dịch phải đảo và ghi Có lại 10.000.000 VND:

| Thời điểm | Bút toán | Biến động | Số dư |
|---|---|---:|---:|
| Đầu kỳ | Số dư đầu | — | 50.000.000 |
| 10:00 | JRN-201: ghi Nợ giao dịch gốc | -10.000.000 | 40.000.000 |
| 14:00 | JRN-202: ghi Có đảo giao dịch gốc | +10.000.000 | 50.000.000 |

Tại 11:00, số dư là 40.000.000 VND. Tại 15:00, số dư là 50.000.000 VND. Không thể dùng kết quả cuối ngày để trả lời số dư giữa ngày nếu bỏ qua thời điểm ghi nhận bút toán đảo.

### Hoàn trả một phần

Nếu khách hàng được hoàn 3.000.000 VND của giao dịch 10.000.000 VND, số dư tăng 3.000.000 VND khi bút toán hoàn được ghi sổ. Phần còn lại vẫn giữ nguyên tác động của giao dịch gốc. Cần liên kết khoản hoàn với giao dịch ban đầu và thể hiện rõ lý do, số tiền, ngày hạch toán.

### Điều chỉnh có ngày giá trị lùi

Một bút toán điều chỉnh có thể được ghi nhận hôm nay nhưng mang ngày giá trị của ngày trước. Khi đó:

- Báo cáo số dư theo thời điểm ghi sổ phải phản ánh thời điểm ngân hàng thực sự ghi nhận điều chỉnh.
- Báo cáo theo ngày giá trị hoặc tính lãi có thể cần tính lại theo quy tắc sản phẩm.
- Cần lưu cả ngày hạch toán, ngày giá trị, lý do điều chỉnh và người/cấp phê duyệt.

Không được dùng bút toán điều chỉnh lùi ngày để làm thay đổi lịch sử “ngân hàng đã biết gì tại thời điểm đó” nếu báo cáo đang hỏi số dư theo thời gian thực.

## 8. Tái lập số dư theo ngày giá trị và tính lãi

Số dư sổ cái theo thời điểm ghi sổ có thể khác số dư dùng để tính lãi. Với tài khoản tiền gửi có lãi, ngân hàng thường dựa trên số dư theo ngày giá trị hoặc quy tắc được ghi trong hợp đồng. Cần xác định rõ:

- Số dư tính lãi lấy từ số dư cuối ngày, số dư thấp nhất trong ngày hay phương pháp khác.
- Giao dịch ghi sổ muộn có ngày giá trị lùi được xử lý ra sao.
- Giao dịch ghi Nợ/Có có ngày giá trị khác nhau được phân bổ thế nào.
- Ngày nghỉ, ngày lễ và quy tắc ngày làm việc được áp dụng ra sao.
- Lãi được làm tròn, ghi nhận và trả vào ngày nào.

Ví dụ, số dư đầu ngày 01/07 là 100.000.000 VND. Một khoản ghi Nợ 20.000.000 VND được ghi sổ lúc 09:00 ngày 03/07 nhưng ngày giá trị là 02/07. Nếu hợp đồng tính lãi theo số dư cuối ngày giá trị, số dư dùng tính lãi có thể là 100.000.000 VND ngày 01/07 và 80.000.000 VND từ ngày 02/07, dù tại thời điểm cuối ngày 02/07 bút toán chưa được ghi nhận trên sổ thực tế. Khi lập báo cáo lịch sử giao dịch theo thời điểm, vẫn phải thể hiện bút toán ghi sổ ngày 03/07.

Số dư bình quân cũng cần công thức rõ. Nếu dùng số dư cuối ngày:

\[
\text{Số dư bình quân kỳ} =
\frac{\sum \text{Số dư cuối ngày trong kỳ}}{\text{Số ngày được tính trong kỳ}}
\]

Không thay thế số dư bình quân bằng số dư cuối ngày cuối cùng. Nếu chương trình phí yêu cầu duy trì số dư bình quân, cần dùng đúng ngày tính, loại số dư và cách xử lý ngày không hoạt động.

## 9. Số dư theo từng nhóm sản phẩm

Một số sản phẩm có nhiều cấu phần số dư. Khi tái lập, cần tách các thành phần thay vì cộng tất cả thành một con số.

| Sản phẩm | Các thành phần thường gặp | Điểm cần chú ý |
|---|---|---|
| Tài khoản thanh toán | Số dư sổ cái, khả dụng, khoản giữ, phong tỏa, thấu chi còn lại | Phân biệt tiền đã ghi sổ với tiền có thể sử dụng |
| Tiền gửi có kỳ hạn | Tiền gốc, lãi dự thu, lãi đã trả, giá trị tất toán/maturity value | Lãi dự thu không phải lúc nào cũng là tiền gốc có thể rút |
| Khoản vay | Dư nợ gốc, lãi trong hạn, lãi quá hạn, phí, khoản đến hạn và khoản đã thanh toán | Tổng nghĩa vụ phải trả không đồng nghĩa dư nợ gốc |
| Thẻ tín dụng | Dư nợ hiện tại, dư nợ sao kê, khoản đã chi nhưng chưa quyết toán, khoản thanh toán tối thiểu, hạn mức còn lại | Giao dịch được cấp phép có thể giảm hạn mức trước khi ghi nợ vào sao kê |
| Tài khoản ký quỹ/chuyên dùng | Số dư ghi sổ, số tiền bị ràng buộc theo mục đích, phần được phép sử dụng | Không coi toàn bộ số dư là khả dụng |

### Tiền gửi có kỳ hạn

Ví dụ khách hàng gửi 100.000.000 VND kỳ hạn 6 tháng. Khi mở khoản tiền gửi, tiền gốc được ghi nhận theo chứng từ gửi tiền; lãi dự thu được tính theo lãi suất, ngày giá trị và quy tắc hợp đồng. Nếu khách hàng tất toán trước hạn, tiền gốc được hoàn theo quy tắc và lãi có thể được tính lại. Không cộng lãi dự thu vào số dư gốc nếu sản phẩm chưa trả lãi hoặc chưa đến thời điểm ghi nhận.

### Khoản vay

Giả sử khoản vay được giải ngân 200.000.000 VND. Dư nợ gốc tăng 200.000.000 VND; lãi phát sinh được theo dõi riêng. Khi khách hàng trả 30.000.000 VND, cần phân bổ khoản thu theo thứ tự trong hợp đồng/chính sách: phí, lãi, gốc hoặc cấu trúc khác. Nếu 5.000.000 VND trả lãi và 25.000.000 VND trả gốc, dư nợ gốc giảm còn 175.000.000 VND; tổng nghĩa vụ có thể vẫn gồm lãi/phí còn phải trả. Không trừ toàn bộ 30 triệu khỏi dư nợ gốc nếu chứng từ phân bổ cho thấy chỉ 25 triệu trả gốc.

### Thẻ tín dụng

Hạn mức thẻ 100.000.000 VND, dư nợ đã ghi sổ 20.000.000 VND và giao dịch được cấp phép đang giữ 5.000.000 VND. Hạn mức còn có thể sử dụng theo ví dụ là 75.000.000 VND, nếu không có khoản điều chỉnh khác. Khi giao dịch 5 triệu quyết toán, dư nợ ghi sổ tăng và khoản giữ được giải phóng; hạn mức không bị trừ hai lần. Khoản thanh toán tối thiểu trên sao kê là một nghĩa vụ đến hạn, không phải số dư khả dụng.

## 10. Đối soát chuỗi bút toán

Tái lập số dư không chỉ là phép cộng. Kết quả phải nối được với chứng từ và các hệ thống liên quan. Cần đối chiếu:

1. Số dư đầu kỳ với số dư cuối kỳ trước và trạng thái khóa sổ.
2. Tổng ghi Có/Nợ theo tài khoản với sổ chi tiết và sao kê.
3. Mã giao dịch với journal và từng dòng bút toán.
4. Khoản giữ với lệnh đang xử lý và thời hạn hiệu lực.
5. Giao dịch liên ngân hàng với mã tham chiếu, báo cáo quyết toán và tài khoản trung gian.
6. Bút toán đảo/hoàn với giao dịch gốc và căn cứ xử lý.
7. Số dư khả dụng với khoản phong tỏa, hạn mức và các khoản chưa được sử dụng.
8. Số dư theo ngày giá trị với dữ liệu tính lãi và điều khoản sản phẩm.

### Sai lệch thường gặp

| Sai lệch | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Số dư cuối ngày không khớp sao kê | Thiếu bút toán, sai ngày hạch toán hoặc sai số dư đầu kỳ | Đối chiếu từng journal và số dư chạy |
| Số dư khả dụng thấp hơn dự kiến | Có khoản giữ/phong tỏa hoặc khoản ghi Có chưa được sử dụng | Kiểm tra mã hold, căn cứ và thời hạn |
| Số dư khả dụng cao bất thường | Khoản giữ chưa được áp dụng hoặc giao dịch chờ bị bỏ sót | Đối chiếu lệnh đang xử lý và trạng thái giữ |
| Một giao dịch làm biến động hai lần | Lệnh gửi lại tạo bút toán trùng hoặc cùng giao dịch bị nhập lặp | So sánh mã lệnh, khóa chống gửi trùng, transaction ID và journal ID |
| Hai giao dịch hợp lệ bị gộp | Dùng số tiền/người thụ hưởng làm tiêu chí gộp | Kiểm tra hai chỉ thị và hai mã lệnh độc lập |
| Số dư theo ngày giá trị khác số dư theo ngày hạch toán | Bút toán ghi sổ muộn hoặc điều chỉnh lùi ngày giá trị | Tái lập riêng hai góc nhìn |
| Bút toán đảo không khớp giao dịch gốc | Sai số tiền, sai tài khoản hoặc thiếu liên kết | Kiểm tra parent reference và chứng từ phê duyệt |
| Giao dịch liên ngân hàng chưa rõ | Thiếu phản hồi từ đối tác hoặc dữ liệu quyết toán chậm | Tra cứu mã tham chiếu và tài khoản clearing |
| Cộng nhầm loại tiền | Cộng VND với ngoại tệ hoặc dùng tỷ giá không đúng | Tách sổ theo từng loại tiền và kiểm tra chứng từ quy đổi |
| Số dư khoản vay sai | Phân bổ khoản trả nợ nhầm giữa gốc, lãi và phí | Đối chiếu lịch trả nợ và chứng từ phân bổ |

Mỗi sai lệch phải có mã tra soát, tài khoản, loại tiền, thời điểm, loại số dư, số tiền chênh, mã giao dịch/journal liên quan, người phụ trách và thời hạn xử lý. Không sửa trực tiếp số dư để ép khớp báo cáo; mọi điều chỉnh phải có bút toán và chứng từ.

## 11. Giao dịch gửi lại và hai giao dịch độc lập khi tái lập số dư

Đây là điểm dễ gây sai số khi đọc chuỗi giao dịch.

### Một lệnh bị gửi lại

Khách hàng gửi lệnh chuyển 10.000.000 VND. Ngân hàng ghi sổ thành công nhưng phản hồi bị mất. Kênh gửi lại cùng mã lệnh và khóa chống gửi trùng. Hồ sơ có thể có hai request ID, nhưng chỉ một giao dịch lõi và một bộ bút toán:

| Dấu vết | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh | ORD-701 | ORD-701 |
| Khóa chống gửi trùng | IDEM-701 | IDEM-701 |
| Mã lần gửi | REQ-01 | REQ-02 |
| Mã giao dịch | TX-701 | Trả lại TX-701 |
| Mã bút toán | JRN-701 | Không tạo bộ mới |
| Biến động số dư | -10.000.000 VND và phí hợp lệ một lần | 0 |

Khi tái lập số dư, chỉ tính bút toán JRN-701 một lần. Không cộng thêm một lần biến động chỉ vì có request ID thứ hai.

### Hai lệnh hợp lệ cùng trừ một tài khoản

Nếu khách hàng tạo ORD-701 và ORD-702 như hai chỉ thị độc lập, mỗi lệnh có bằng chứng xác thực/phê duyệt riêng và đều được ghi sổ, tài khoản phải giảm theo tổng của cả hai:

| Dấu vết | Lệnh thứ nhất | Lệnh thứ hai |
|---|---|---|
| Mã lệnh | ORD-701 | ORD-702 |
| Khóa chống gửi trùng | IDEM-701 | IDEM-702 |
| Mã giao dịch | TX-701 | TX-702 |
| Mã bút toán | JRN-701 | JRN-702 |
| Biến động số dư | -10.000.000 VND | -10.000.000 VND |

Hai giao dịch này phải được tính thành hai biến động. Không được gộp chỉ vì cùng tài khoản nguồn, cùng người thụ hưởng, cùng số tiền hoặc thời điểm gần nhau. Cũng không được phân biệt chỉ bằng số lần gửi; cần đối chiếu mã lệnh gốc, khóa chống gửi trùng và bằng chứng chỉ thị độc lập.

## 12. Độ trễ, tải cao và tính đúng của số dư

Khi tải cao, nhiều lệnh có thể cùng kiểm tra số dư và được gửi đồng thời. Nếu mỗi lệnh đều đọc cùng số dư cũ mà không tính các khoản đã giữ hoặc giao dịch đã được chấp nhận, tổng tiền có thể vượt số dư khả dụng.

Ví dụ tài khoản có 30.000.000 VND khả dụng và nhận đồng thời hai lệnh độc lập, mỗi lệnh cần ghi Nợ 20.000.000 VND. Ngân hàng chỉ được chấp nhận tổng số tiền giữ/ghi Nợ trong phạm vi 30 triệu và hạn mức hợp lệ. Nếu một lệnh được chấp nhận trước, lệnh còn lại phải được đánh giá trên số dư khả dụng còn lại, không dùng lại số dư ban đầu.

Yêu cầu nghiệp vụ khi tải cao:

- Mỗi lệnh nghiệp vụ chỉ tạo một hiệu ứng tài chính dù có nhiều lần gửi lại đồng thời.
- Hai lệnh độc lập được xử lý riêng và phải cạnh tranh số dư/hạn mức đúng quy tắc.
- Khoản giữ và bút toán phải được phản ánh nhất quán vào số dư khả dụng.
- Không để hai giao dịch cùng sử dụng một phần số dư vượt quá số tiền được phép.
- Số dư sổ cái phải khớp tổng bút toán đã ghi sổ; số dư khả dụng phải khớp các khoản giữ và hạn chế đang hiệu lực.
- Trạng thái giao dịch chưa rõ kết quả phải được lưu và tra cứu bằng mã lệnh gốc.
- Sau gián đoạn, đối soát phải tìm được giao dịch đã ghi sổ, giao dịch chỉ mới giữ tiền và giao dịch chưa được thực hiện.

### Độ trễ cần đo theo mốc

Không gộp toàn bộ thời gian thành một chỉ tiêu “tính số dư”. Cần đo:

1. Độ trễ đọc số dư sổ cái.
2. Độ trễ cập nhật số dư khả dụng sau khi giữ tiền.
3. Độ trễ cập nhật số dư sau khi ghi sổ.
4. Độ trễ giải tỏa khoản giữ sau từ chối/hủy/hoàn tất.
5. Thời gian tra cứu kết quả giao dịch chưa rõ.
6. Thời gian đối soát và xử lý sai lệch cuối ngày.

SLA nên xác định ngưỡng P95/P99 theo kênh, tải đỉnh và loại giao dịch. Ví dụ minh họa, truy vấn số dư sau khi bút toán đã ghi sổ có thể đặt mục tiêu P95 không quá 1 giây, P99 không quá 3 giây; cập nhật trạng thái thanh toán liên ngân hàng có thời hạn riêng theo cam kết của mạng thanh toán. Đây không phải chuẩn chung; ngưỡng chính thức phải được thống nhất theo sản phẩm và năng lực ngân hàng.

Tốc độ phản hồi nhanh nhưng trả sai số dư hoặc bỏ sót khoản giữ là không đạt. Nghiệm thu tải cao phải kiểm tra đồng thời độ trễ, tính đúng số dư, tính duy nhất của hiệu ứng tài chính và khả năng đối soát giao dịch chưa rõ kết quả.

### Xử lý giao dịch chưa rõ kết quả

Nếu ngân hàng gửi lệnh nhưng không nhận được phản hồi cuối cùng, không thể kết luận giao dịch thất bại chỉ vì kênh hết thời gian chờ. Cần:

1. Giữ nguyên mã lệnh nghiệp vụ và khóa chống gửi trùng.
2. Ghi lại thời điểm gửi, tài khoản, số tiền, loại tiền, người thụ hưởng và mã tham chiếu.
3. Kiểm tra giao dịch lõi, bút toán đã ghi sổ, khoản giữ và sao kê.
4. Tra cứu hệ thống thanh toán/đối tác nếu giao dịch ra ngoài ngân hàng.
5. Nếu đã thực hiện, cập nhật kết quả cho lệnh gốc; không ghi sổ lần hai.
6. Nếu có bằng chứng chưa thực hiện, tiếp tục theo quy tắc kênh bằng mã lệnh gốc.
7. Nếu chưa xác định được, giữ trong danh sách ngoại lệ có người chịu trách nhiệm và thời hạn.

Khi đối soát xong, số dư phải được tái lập lại theo các bút toán thực tế và trạng thái khoản giữ. Không tự ghi Có hoặc ghi Nợ để “làm khớp” khi chưa có căn cứ thanh toán hoặc chứng từ điều chỉnh.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| BAL-01 | Có số dư đầu kỳ đã đối soát | Số dư đầu kỳ khớp số dư cuối kỳ trước cùng tài khoản, loại tiền và loại số dư |
| BAL-02 | Tái lập số dư sổ cái tại thời điểm T | Chỉ cộng/trừ bút toán đã ghi sổ không muộn hơn T theo mốc thời gian đã chọn |
| BAL-03 | Nhiều bút toán có cùng timestamp | Dùng sequence/thứ tự ghi sổ để tái lập số dư chạy nhất quán |
| BAL-04 | Có lệnh nháp/chờ duyệt/chờ xác nhận chưa ghi sổ | Không đưa vào số dư sổ cái; xử lý riêng nếu có khoản giữ |
| BAL-05 | Có khoản giữ thẻ/chuyển tiền | Số dư sổ cái không đổi; số dư khả dụng giảm đúng số tiền giữ |
| BAL-06 | Khoản giữ được quyết toán thấp hơn số đã giữ | Ghi sổ đúng số tiền quyết toán và giải phóng phần giữ thừa |
| BAL-07 | Giao dịch bị từ chối/hủy trước ghi sổ | Không có bút toán ghi Nợ trái quy tắc; khoản giữ được giải tỏa |
| BAL-08 | Có khoản phong tỏa | Số dư khả dụng phản ánh đúng số tiền và phạm vi bị hạn chế |
| BAL-09 | Có giao dịch ghi Có chưa được phép sử dụng | Phân biệt số dư sổ cái (nếu đã ghi Có tạm) với số dư khả dụng |
| BAL-10 | Có bút toán đảo toàn bộ | Giữ bút toán gốc và ghi bút toán đối ứng; số dư thay đổi tại đúng thời điểm đảo |
| BAL-11 | Có hoàn trả một phần | Chỉ cộng/trừ số tiền hoàn thực tế; liên kết với giao dịch gốc |
| BAL-12 | Ngày hạch toán khác ngày giá trị | Tái lập đúng theo góc nhìn thời điểm ghi sổ hoặc ngày giá trị đã yêu cầu |
| BAL-13 | Tài khoản có nhiều loại tiền | Tái lập riêng từng loại tiền; không cộng gộp khi chưa có quy tắc quy đổi |
| BAL-14 | Tài khoản khoản vay | Tách dư nợ gốc, lãi, phí và phân bổ tiền trả theo hợp đồng |
| BAL-15 | Giao dịch bị gửi lại cùng mã lệnh/khóa | Chỉ tính một bộ bút toán và một hiệu ứng số dư |
| BAL-16 | Hai giao dịch độc lập cùng số tiền/người thụ hưởng | Tính đủ hai biến động nếu cả hai lệnh được ghi sổ hợp lệ |
| BAL-17 | Số dư sau tái lập được đối chiếu với sao kê | Số dư và số dư chạy khớp; sai lệch có mã tra soát và người phụ trách |
| BAL-18 | Giao dịch liên ngân hàng chưa rõ kết quả | Tra cứu mã gốc và dữ liệu đối tác; không ghi nhận trùng hoặc tự kết luận thất bại |
| BAL-19 | Nhiều lệnh đồng thời cạnh tranh số dư | Tổng tiền giữ/ghi Nợ không vượt số dư khả dụng và hạn mức hợp lệ |
| BAL-20 | Tải cao | P95/P99 đáp ứng SLA đã chốt; không sai số dư, mất bút toán hoặc mất dấu vết đối soát |
| BAL-21 | Điều chỉnh ghi sổ sau với ngày giá trị lùi | Báo cáo theo thời điểm và báo cáo theo ngày giá trị thể hiện đúng hai góc nhìn |
| BAL-22 | Số dư bình quân dùng tính lãi/phí | Tính đúng theo số dư và số ngày của kỳ; không dùng nhầm số dư cuối kỳ |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — tái lập số dư sổ cái và khả dụng**

- Số dư đầu ngày là 100.000.000 VND.
- Ghi Có tiền mặt 20.000.000 VND; ghi Nợ chuyển tiền 30.000.000 VND; ghi Nợ phí 5.000 VND.
- Có khoản giữ thẻ 8.000.000 VND và một khoản chuyển đến 15.000.000 VND đang chờ, chưa ghi sổ.
- Kết quả đạt: số dư sổ cái 89.995.000 VND; số dư khả dụng 81.995.000 VND theo giả định không có thấu chi và khoản hạn chế khác.

**Tình huống 2 — khoản giữ được quyết toán thấp hơn**

- Số dư sổ cái 50.000.000 VND; khoản giữ thẻ 8.000.000 VND.
- Giao dịch quyết toán 7.500.000 VND.
- Kết quả đạt: ghi Nợ 7.500.000 VND, giải tỏa toàn bộ khoản giữ 8.000.000 VND; số dư sổ cái và khả dụng còn 42.500.000 VND.

**Tình huống 3 — bút toán đảo ghi nhận sau**

- Số dư đầu 50.000.000 VND; ghi Nợ giao dịch 10.000.000 VND lúc 10:00; ghi Có đảo 10.000.000 VND lúc 14:00.
- Kết quả đạt: số dư lúc 11:00 là 40.000.000 VND; lúc 15:00 là 50.000.000 VND; lịch sử hai bút toán được giữ.

**Tình huống 4 — gửi lại cùng lệnh và hai lệnh độc lập**

- Trường hợp A: cùng mã lệnh và khóa chống gửi trùng được gửi hai lần nhưng chỉ có một journal.
- Trường hợp B: hai mã lệnh khác nhau, có hai chỉ thị độc lập và hai journal hợp lệ.
- Kết quả đạt: A chỉ tạo một biến động; B tạo hai biến động; không gộp theo số tiền hoặc người thụ hưởng.

**Tình huống 5 — hai lệnh đồng thời cạnh tranh số dư**

- Tài khoản có 30.000.000 VND khả dụng; hai lệnh độc lập mỗi lệnh 20.000.000 VND được gửi đồng thời.
- Kết quả đạt: tổng số tiền được giữ/ghi Nợ không vượt 30.000.000 VND và hạn mức; từng lệnh có trạng thái rõ, không để số dư âm ngoài thỏa thuận.

**Tình huống 6 — ghi sổ muộn, ngày giá trị lùi**

- Một khoản ghi Nợ được ghi sổ ngày 03/07 nhưng có ngày giá trị 02/07.
- Kết quả đạt: báo cáo số dư tại thời điểm cuối ngày 02/07 không coi bút toán đã được ghi sổ trước thời điểm thực tế; phép tính lãi theo ngày giá trị áp dụng quy tắc hợp đồng và thể hiện điều chỉnh phù hợp.

## 14. Checklist tái lập số dư

Khi nhận yêu cầu xác định số dư tại một thời điểm, hãy xác nhận:

1. Đúng CIF, tài khoản, loại sản phẩm và loại tiền chưa?
2. Cần số dư sổ cái, khả dụng, đã thanh toán, bình quân hay số dư tính lãi?
3. Thời điểm chốt, ngày hạch toán, ngày giá trị và múi giờ đã được xác định chưa?
4. Số dư đầu kỳ có khớp số dư cuối kỳ trước và đã được đối soát chưa?
5. Đã lấy đủ bút toán ghi sổ, bút toán điều chỉnh, đảo và hoàn chưa?
6. Đã loại lệnh nháp, chờ duyệt, bị từ chối và giao dịch chưa ghi sổ khỏi phép tính sổ cái chưa?
7. Các bút toán có được sắp theo thời điểm và thứ tự ghi sổ đúng không?
8. Chiều Nợ/Có có được hiểu đúng theo loại tài khoản không?
9. Khoản giữ, phong tỏa và ghi Có chưa được phép sử dụng có được tính riêng không?
10. Có nguy cơ trừ hai lần một khoản giữ hoặc tính trùng một lần gửi lại không?
11. Hai giao dịch độc lập có được tính đủ hai lần không?
12. Ngày giá trị có khác ngày hạch toán và ảnh hưởng đến tính lãi không?
13. Số dư chạy, sao kê, journal và dữ liệu thanh toán có khớp không?
14. Sai lệch có mã tra soát, người xử lý và thời hạn không?

Một kết quả tái lập số dư có thể kiểm chứng phải chỉ ra được **số dư đầu kỳ, từng bút toán tác động, thời điểm ghi nhận, khoản giữ/hạn chế, quy tắc sản phẩm và phép tính dẫn đến số dư cuối tại mốc yêu cầu**. Khi các thành phần được tách bạch, ngân hàng có thể giải thích chênh lệch giữa số dư sổ cái và khả dụng, xử lý giao dịch chưa rõ kết quả và bảo đảm số dư đúng ngay cả khi nhiều giao dịch phát sinh đồng thời.
