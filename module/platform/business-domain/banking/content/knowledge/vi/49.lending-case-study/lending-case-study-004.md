# Dựng bút toán giải ngân trực tiếp cho nhà cung cấp

## 1. Mục tiêu case study

Case study mô tả khoản vay phục vụ mua máy móc sản xuất. Ngân hàng phê duyệt hạn mức tín dụng cho doanh nghiệp, khách hàng đã thanh toán phần vốn tự có theo hợp đồng mua bán, và ngân hàng giải ngân phần còn lại trực tiếp vào tài khoản nhà cung cấp. Tiền vay không đi qua tài khoản thanh toán tự do của bên vay.

Người học phải dựng được mối liên hệ giữa:

- Hồ sơ vay, hợp đồng tín dụng và quyết định phê duyệt.
- Hợp đồng mua bán, hóa đơn, chứng từ vốn tự có và thông tin nhà cung cấp.
- Điều kiện giải ngân và số tiền được phép giải ngân.
- Mã đợt giải ngân, mã thanh toán và tài khoản người thụ hưởng.
- Bút toán tăng khoản cho vay và nghĩa vụ thanh toán.
- Bút toán quyết toán qua ngân hàng thanh toán.
- Dư nợ, hạn mức đã sử dụng và cam kết chưa giải ngân.
- Lãi dự thu, lịch trả nợ và đối soát cuối ngày.

Nguyên tắc trọng tâm: giải ngân trực tiếp cho nhà cung cấp làm tăng khoản phải thu cho vay của ngân hàng và thanh toán cho nhà cung cấp theo đúng hồ sơ. Không ghi Có tài khoản thanh toán của bên vay nếu tiền không được chuyển vào tài khoản đó. Việc phê duyệt hạn mức chưa tự làm phát sinh dư nợ; dư nợ tăng khi đợt giải ngân có hiệu lực theo hợp đồng và được ghi sổ.

Các mã, số tiền, lãi suất và thời gian trong bài là dữ liệu giả định để thực hành. Khi triển khai thực tế phải dùng điều khoản hợp đồng, biểu lãi suất, lịch trả nợ, hệ thống tài khoản và quy định phê duyệt của ngân hàng. Bài chỉ tập trung vào nghiệp vụ tín dụng, bút toán, số dư và tiêu chí nghiệm thu; không dạy lại BA cơ bản hay kỹ thuật hệ thống chung.

## 2. Hồ sơ khách hàng vay

### 2.1. Thông tin doanh nghiệp

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | CUS-AP-204 |
| Tên khách hàng | Công ty TNHH Cơ khí Minh An |
| Phân khúc | Doanh nghiệp vừa và nhỏ |
| Mã hồ sơ vay | CR-AP-2027-014 |
| Mục đích vay | Mua máy cắt CNC phục vụ sản xuất |
| Trạng thái KYC | Đã xác minh, còn hiệu lực |
| Trạng thái quan hệ tín dụng | Được phép giao dịch theo hồ sơ đã phê duyệt |
| Tài khoản thanh toán | 123-456-789 |
| Ngân hàng quản lý khoản vay | BANK-A — Ngân hàng An Phát |

Người ký hồ sơ là đại diện hợp pháp theo hồ sơ khách hàng. Người lập yêu cầu giải ngân phải có quyền theo phân quyền doanh nghiệp và không được thay thế bước phê duyệt giải ngân của ngân hàng.

### 2.2. Tài khoản thanh toán của bên vay

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư kế toán đầu ngày 12/03/2027 | 250.000.000 VND |
| Khoản giữ cho nghĩa vụ khác | 20.000.000 VND |
| Số dư khả dụng đầu ngày | 230.000.000 VND |
| Vốn tự có khách hàng phải tham gia | 200.000.000 VND |

Ngày 12/03/2027, khách hàng đã chuyển 200 triệu VND từ tài khoản 123-456-789 cho nhà cung cấp. Giao dịch này đã được ghi sổ và có chứng từ ngân hàng. Vì vậy, sau khoản thanh toán vốn tự có:

| Chỉ tiêu | Trước thanh toán vốn tự có | Biến động | Sau thanh toán |
|---|---:|---:|---:|
| Số dư kế toán CASA | 250.000.000 | -200.000.000 | 50.000.000 |
| Khoản giữ khác | 20.000.000 | 0 | 20.000.000 |
| Số dư khả dụng | 230.000.000 | -200.000.000 | 30.000.000 |

Khoản giữ 20 triệu vẫn còn. Ngân hàng không được dùng khoản giữ này để chứng minh khách hàng đã góp vốn tự có hoặc để tài trợ khoản giải ngân.

## 3. Hồ sơ khoản vay và hạn mức được phê duyệt

### 3.1. Điều khoản tín dụng

| Thuộc tính | Giá trị |
|---|---|
| Mã hạn mức tín dụng | FAC-AP-2027-004 |
| Mã hợp đồng tín dụng | LN-AP-2027-008 |
| Khách hàng vay | CUS-AP-204 |
| Hạn mức được phê duyệt | 1.200.000.000 VND |
| Mục đích | Mua máy móc, thiết bị sản xuất |
| Thời hạn khoản vay | 12 tháng kể từ ngày giải ngân đầu tiên |
| Lãi suất giả định | 9%/năm |
| Cơ sở tính lãi | Actual/365, lãi đơn |
| Kỳ thu lãi | Hàng tháng |
| Phương thức giải ngân | Trả trực tiếp cho nhà cung cấp |
| Tài sản bảo đảm | Máy móc và tài sản khác theo hồ sơ bảo đảm đã được xác nhận |
| Phí giải ngân | Không tính trong ví dụ |
| Tình trạng hạn mức trước đợt này | Chưa giải ngân |

Hạn mức 1,2 tỷ là số tiền tối đa ngân hàng cam kết cho vay theo điều kiện phê duyệt. Trước khi giải ngân, dư nợ gốc của hợp đồng bằng 0. Phần chưa giải ngân được theo dõi là cam kết tín dụng còn lại theo chính sách kế toán và quản trị hạn mức; không được tự coi toàn bộ 1,2 tỷ là dư nợ khách hàng.

### 3.2. Điều kiện trước giải ngân

Trong case mẫu, các điều kiện sau đã được xác nhận:

- Hợp đồng tín dụng LN-AP-2027-008 đã được ký hợp lệ.
- Quyết định cấp tín dụng còn hiệu lực.
- Tài sản bảo đảm đã hoàn tất các điều kiện đăng ký/kiểm soát theo hồ sơ phê duyệt.
- Mục đích vay phù hợp với phương án mua máy CNC.
- Hợp đồng mua bán với nhà cung cấp còn hiệu lực.
- Hóa đơn và chứng từ giao hàng/đề nghị thanh toán phù hợp điều kiện giải ngân.
- Khách hàng đã góp đủ 20% vốn tự có theo thỏa thuận.
- Tài khoản nhận tiền thuộc đúng nhà cung cấp.
- Số tiền đề nghị nằm trong hạn mức còn lại và trong giá trị hợp đồng/hóa đơn chưa thanh toán.
- Không có lệnh phong tỏa, dừng giải ngân hoặc điều kiện tín dụng chưa hoàn tất.

Nếu một điều kiện bắt buộc chưa đạt, ngân hàng không được giải ngân chỉ vì hạn mức còn đủ.

## 4. Hợp đồng mua bán và nhà cung cấp

### 4.1. Hợp đồng và hóa đơn

| Thuộc tính | Giá trị |
|---|---|
| Nhà cung cấp | Công ty TNHH Thiết bị Đông Phát |
| Mã nhà cung cấp | SUP-DP-033 |
| Hợp đồng mua máy | PO-DP-2027-031 |
| Hóa đơn | INV-DP-2027-031 |
| Mặt hàng | Máy cắt CNC model CNC-800 |
| Giá trị thanh toán theo hóa đơn | 1.000.000.000 VND |
| Vốn tự có bên vay | 200.000.000 VND |
| Số tiền đề nghị ngân hàng tài trợ | 800.000.000 VND |
| Số tiền còn phải thanh toán sau hai nguồn | 0 VND |

Tỷ lệ tài trợ theo hồ sơ:

\[
\text{Tỷ lệ vốn tự có}=200.000.000/1.000.000.000=20\%
\]

\[
\text{Tỷ lệ ngân hàng tài trợ}=800.000.000/1.000.000.000=80\%
\]

### 4.2. Tài khoản nhận tiền nhà cung cấp

| Thuộc tính | Giá trị |
|---|---|
| Chủ tài khoản | Công ty TNHH Thiết bị Đông Phát |
| Ngân hàng nhận | BANK-B — Ngân hàng Bình Minh |
| Số tài khoản | 222-333-444 |
| Đồng tiền | VND |
| Tên người thụ hưởng trên lệnh | Công ty TNHH Thiết bị Đông Phát |
| Nội dung thanh toán | Thanh toán INV-DP-2027-031 theo PO-DP-2027-031 |

Tài khoản nhận đã được xác minh theo chứng từ do nhà cung cấp cung cấp và quy trình kiểm tra người thụ hưởng của ngân hàng. Không thay tài khoản nhận bằng một tài khoản mới chỉ dựa trên email hoặc điện thoại chưa được xác thực.

## 5. Yêu cầu giải ngân

### 5.1. Chỉ thị giải ngân

| Thuộc tính | Giá trị |
|---|---|
| Mã yêu cầu giải ngân | DSB-AP-20270315-001 |
| Mã hồ sơ vay | CR-AP-2027-014 |
| Hạn mức | FAC-AP-2027-004 |
| Hợp đồng tín dụng | LN-AP-2027-008 |
| Khách hàng vay | CUS-AP-204 |
| Nhà cung cấp | SUP-DP-033 |
| Hóa đơn | INV-DP-2027-031 |
| Số tiền | 800.000.000 VND |
| Ngày đề nghị | 15/03/2027 |
| Ngày giải ngân dự kiến | 15/03/2027 |
| Phương thức | Chuyển khoản trực tiếp đến BANK-B |
| Tài khoản nhận | 222-333-444 |
| Trạng thái ban đầu | Chờ kiểm tra điều kiện giải ngân |

### 5.2. Kiểm tra số tiền

Số tiền giải ngân phải là giá trị thấp nhất trong các giới hạn áp dụng:

- Hạn mức tín dụng còn khả dụng.
- Giá trị nghĩa vụ thanh toán còn lại trên hóa đơn/hợp đồng.
- Số tiền được phép giải ngân trong đợt theo quyết định.
- Giá trị đề nghị hợp lệ của khách hàng.

Trong ca mẫu:

| Kiểm tra | Giá trị |
|---|---:|
| Hạn mức còn lại trước giải ngân | 1.200.000.000 |
| Giá trị hóa đơn | 1.000.000.000 |
| Vốn tự có đã thanh toán | 200.000.000 |
| Giá trị còn phải trả | 800.000.000 |
| Số tiền được đề nghị | 800.000.000 |
| Số tiền tối đa được phép giải ngân | 800.000.000 |

Không giải ngân 1 tỷ chỉ vì hóa đơn có giá trị 1 tỷ; khách hàng đã thanh toán 200 triệu và ngân hàng chỉ tài trợ phần còn lại theo tỷ lệ được duyệt.

## 6. Vòng đời giải ngân trực tiếp

### 6.1. Tiếp nhận và kiểm tra

Ngân hàng nhận yêu cầu DSB-AP-20270315-001 và kiểm tra:

- Mã khách hàng, hồ sơ vay, hợp đồng và hạn mức.
- Tình trạng khoản vay và số dư dư nợ hiện tại.
- Số tiền đã giải ngân trước đó.
- Điều kiện giải ngân và hiệu lực quyết định.
- Hóa đơn, hợp đồng mua bán và số tiền còn phải trả.
- Bằng chứng khách hàng đã góp vốn tự có.
- Chủ tài khoản nhận và ngân hàng thụ hưởng.
- Quyền của người đề nghị, người phê duyệt và người thực hiện.
- Hạn mức giao dịch và thanh khoản thanh toán của ngân hàng.

### 6.2. Phê duyệt đợt giải ngân

Người có thẩm quyền chấp thuận:

- Mã đợt giải ngân DSB-AP-20270315-001.
- Số tiền tối đa 800 triệu VND.
- Tài khoản nhận 222-333-444 tại BANK-B.
- Mục đích thanh toán INV-DP-2027-031.
- Ngày giải ngân 15/03/2027.
- Điều kiện chứng từ và thời hạn hiệu lực.

Nếu thay đổi số tiền, nhà cung cấp hoặc tài khoản nhận sau phê duyệt, phải kiểm tra lại và phê duyệt theo thẩm quyền. Không dùng quyết định cũ để giải ngân sang người thụ hưởng khác.

### 6.3. Ghi nhận khoản vay và nghĩa vụ thanh toán

Khi ngân hàng phát hành lệnh thanh toán không thể tùy tiện thu hồi và khoản giải ngân có hiệu lực theo hợp đồng, ghi nhận:

- Dư nợ gốc khoản vay tăng 800 triệu.
- Phải trả hệ thống thanh toán/ngân hàng đối tác tăng 800 triệu.
- Cam kết tín dụng chưa giải ngân giảm từ 1,2 tỷ xuống 400 triệu.
- Tài khoản CASA của bên vay không được ghi Có 800 triệu.

### 6.4. Quyết toán với ngân hàng nhận

Khi CLEARING-X xác nhận tài khoản thanh toán của BANK-A bị ghi Nợ 800 triệu:

- Phải trả clearing giảm 800 triệu.
- Tài sản tiền gửi tại ngân hàng thanh toán giảm 800 triệu.
- Dư nợ gốc khoản vay vẫn là 800 triệu.
- Không ghi Nợ khoản vay thêm lần nữa.

### 6.5. Xác nhận nhà cung cấp nhận tiền

BANK-B xác nhận tài khoản SUP-DP-033 đã được ghi Có 800 triệu. Đây là bằng chứng hoàn tất phía người thụ hưởng. Xác nhận này cập nhật trạng thái thanh toán và hồ sơ giải ngân; không tạo thêm bút toán tăng dư nợ nếu khoản vay đã được ghi nhận khi phát hành lệnh thanh toán.

## 7. Bút toán giải ngân trực tiếp cho nhà cung cấp

### 7.1. Tài khoản kế toán minh họa

| Mã tài khoản | Tên tài khoản | Bản chất |
|---|---|---|
| GL-LOAN-PRIN | Cho vay khách hàng — dư nợ gốc | Tài sản |
| GL-CLR-PAY | Phải trả hệ thống thanh toán | Nợ phải trả |
| GL-SETTLE-CASH | Tiền gửi tại ngân hàng thanh toán | Tài sản |
| GL-INT-REC | Lãi cho vay phải thu/dự thu | Tài sản |
| GL-INT-INCOME | Thu nhập lãi cho vay | Thu nhập |
| GL-LOAN-FEE | Thu nhập phí cho vay | Thu nhập |
| GL-DISB-SUSP | Giải ngân chờ xác định/đối chiếu | Tài khoản trung gian theo chính sách |

Tên và mã tài khoản chỉ để minh họa. Ngân hàng phải ánh xạ vào hệ thống tài khoản được phê duyệt và phân loại đúng kỳ hạn, đồng tiền, nhóm nợ, sản phẩm và pháp nhân.

### 7.2. Bút toán khi giải ngân được phát hành

Với khoản giải ngân trực tiếp 800 triệu qua hệ thống thanh toán liên ngân hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-LOAN-PRIN — Cho vay khách hàng | 800.000.000 | |
| GL-CLR-PAY — Phải trả hệ thống thanh toán | | 800.000.000 |
| **Tổng** | **800.000.000** | **800.000.000** |

Ý nghĩa:

- Ngân hàng có quyền thu nợ gốc 800 triệu theo hợp đồng.
- Ngân hàng có nghĩa vụ thanh toán 800 triệu qua hệ thống clearing.
- Tiền chưa nhất thiết đã rời tài khoản settlement tại thời điểm này.
- Bên vay không nhận 800 triệu vào CASA.

### 7.3. Bút toán khi clearing quyết toán

Khi CLEARING-X xác nhận đã trừ 800 triệu khỏi tài khoản settlement của BANK-A:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-CLR-PAY — Phải trả hệ thống thanh toán | 800.000.000 | |
| GL-SETTLE-CASH — Tiền gửi tại ngân hàng thanh toán | | 800.000.000 |
| **Tổng** | **800.000.000** | **800.000.000** |

Sau bút toán:

- Phải trả clearing của đợt giải ngân về 0.
- Tài khoản settlement giảm 800 triệu.
- Dư nợ gốc vẫn là 800 triệu.
- Không ghi Có tài khoản thanh toán của bên vay.

### 7.4. Nếu nhà cung cấp có tài khoản tại BANK-A

Nếu nhà cung cấp nhận tiền tại chính BANK-A, bút toán có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-LOAN-PRIN — Cho vay khách hàng | 800.000.000 | |
| Tiền gửi thanh toán nhà cung cấp — GL-CASA-SUP | | 800.000.000 |
| **Tổng** | **800.000.000** | **800.000.000** |

Trong trường hợp này không phát sinh bước thanh toán qua GL-CLR-PAY/GL-SETTLE-CASH cho khoản tiền gốc này. Sổ phụ của nhà cung cấp phải ghi Có 800 triệu và tham chiếu cùng mã đợt giải ngân.

Không dùng đồng thời cả hai phương án bút toán cho cùng một lần giải ngân. Chọn đúng theo ngân hàng nhận tiền của nhà cung cấp.

## 8. Dư nợ và cam kết tín dụng sau giải ngân

### 8.1. Hạn mức trước và sau giải ngân

| Chỉ tiêu | Trước giải ngân | Biến động | Sau giải ngân |
|---|---:|---:|---:|
| Hạn mức được phê duyệt | 1.200.000.000 | 0 | 1.200.000.000 |
| Dư nợ gốc | 0 | +800.000.000 | 800.000.000 |
| Hạn mức đã sử dụng | 0 | +800.000.000 | 800.000.000 |
| Cam kết chưa giải ngân | 1.200.000.000 | -800.000.000 | 400.000.000 |
| Hạn mức còn khả dụng | 1.200.000.000 | -800.000.000 | 400.000.000 |

Cam kết chưa giải ngân 400 triệu được theo dõi theo quyết định cấp tín dụng và quy tắc kế toán/quản trị cam kết. Nó không phải tiền gửi của khách hàng và không phải dư nợ gốc.

### 8.2. Dư nợ gốc theo khoản vay

| Chỉ tiêu | Giá trị |
|---|---:|
| Dư nợ trước đợt giải ngân | 0 |
| Giải ngân đợt DSB-AP-20270315-001 | 800.000.000 |
| Thu nợ gốc trong ngày giải ngân | 0 |
| Dư nợ gốc cuối ngày | 800.000.000 |
| Hạn mức chưa giải ngân | 400.000.000 |

Không cộng khoản phải trả clearing vào dư nợ gốc. Đó là nghĩa vụ thanh toán của ngân hàng phát sinh từ việc thực hiện giải ngân, trong khi dư nợ gốc là khoản phải thu khách hàng.

## 9. Tác động đến tài khoản bên vay và nhà cung cấp

### 9.1. Tài khoản CASA bên vay

Khách hàng đã thanh toán 200 triệu vốn tự có ngày 12/03. Việc ngân hàng giải ngân trực tiếp 800 triệu vào tài khoản nhà cung cấp không làm phát sinh dòng Có 800 triệu trên CASA của bên vay.

| Chỉ tiêu | Sau khi khách trả vốn tự có | Khi ngân hàng giải ngân trực tiếp |
|---|---:|---:|
| CASA ledger | 50.000.000 | 50.000.000 |
| Khoản giữ khác | 20.000.000 | 20.000.000 |
| CASA available | 30.000.000 | 30.000.000 |
| Dư nợ vay | 0 | 800.000.000 |

Nếu ngân hàng ghi Có 800 triệu vào CASA bên vay rồi lại ghi Nợ chuyển 800 triệu cho nhà cung cấp, sẽ tạo thêm một dòng tiền không thuộc phương án giải ngân trực tiếp và có thể làm sai sổ phụ/đối soát.

### 9.2. Tài khoản nhà cung cấp

Sau khi BANK-B xác nhận:

- Nhà cung cấp đã nhận 200 triệu từ vốn tự có của khách hàng.
- Nhà cung cấp nhận thêm 800 triệu từ BANK-A.
- Tổng tiền nhận cho hóa đơn INV-DP-2027-031 là 1 tỷ.
- Số tiền còn phải trả trên hóa đơn là 0.

Ngân hàng lưu chứng từ thanh toán 800 triệu và xác nhận người thụ hưởng; không ghi nhận khoản phải thu từ nhà cung cấp nếu không có căn cứ riêng.

## 10. Tính lãi sau giải ngân

### 10.1. Điều khoản tính lãi mẫu

- Dư nợ gốc: 800.000.000 VND.
- Lãi suất: 9%/năm.
- Cơ sở ngày: Actual/365.
- Lãi đơn trên dư nợ gốc thực tế.
- Ngày giải ngân: 15/03/2027.
- Ngày chốt ví dụ: 31/03/2027.
- Quy ước: không tính ngày giải ngân, tính đến hết ngày 31/03; số ngày thực tế là 16.
- Làm tròn đến đồng VND gần nhất.

### 10.2. Lãi dự thu kỳ đầu

\[
\text{Lãi dự thu}
=800.000.000\times9\%\times\frac{16}{365}
=3.156.164,38
\]

Làm tròn, lãi dự thu đến 31/03/2027 là **3.156.164 VND**.

### 10.3. Bút toán dự thu lãi

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-INT-REC — Lãi cho vay phải thu/dự thu | 3.156.164 | |
| GL-INT-INCOME — Thu nhập lãi cho vay | | 3.156.164 |
| **Tổng** | **3.156.164** | **3.156.164** |

Lãi dự thu là khoản phải thu lãi, không làm tăng dư nợ gốc 800 triệu nếu hợp đồng không quy định nhập lãi vào gốc. Khi khách trả lãi:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu nợ | 3.156.164 | |
| GL-INT-REC — Lãi cho vay phải thu/dự thu | | 3.156.164 |

Nếu lãi được thu trực tiếp từ tài khoản khách hàng, cần kiểm tra tài khoản nguồn, quyền thu nợ, số dư khả dụng và ngày đến hạn. Không ghi giảm dư nợ gốc khi khoản thu chỉ là tiền lãi.

## 11. Lịch trả nợ minh họa

### 11.1. Điều khoản trả gốc giả định

Để minh họa cách tách gốc và lãi, giả sử hợp đồng quy định:

- Kỳ hạn 12 tháng từ 15/03/2027.
- Thu lãi hàng tháng vào ngày 15.
- Trả gốc 200 triệu vào các ngày 15/06/2027, 15/09/2027, 15/12/2027 và 15/03/2028.
- Không ân hạn gốc ngoài lịch nêu trên.
- Không tính phí và phạt trong bảng minh họa.

Đây là lịch giả định để thực hành; lịch thực tế phải theo hợp đồng đã ký và ngày làm việc/giá trị đã thỏa thuận.

### 11.2. Dư nợ gốc theo lịch

| Mốc | Gốc trả | Dư nợ sau trả |
|---|---:|---:|
| 15/03/2027 — giải ngân | 0 | 800.000.000 |
| 15/06/2027 | 200.000.000 | 600.000.000 |
| 15/09/2027 | 200.000.000 | 400.000.000 |
| 15/12/2027 | 200.000.000 | 200.000.000 |
| 15/03/2028 | 200.000.000 | 0 |

Khi thu gốc, bút toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán/tiền thu nợ | 200.000.000 | |
| GL-LOAN-PRIN — Cho vay khách hàng | | 200.000.000 |

Thu gốc làm giảm dư nợ gốc và làm giảm số dư tiền của khách hàng nếu thu từ CASA. Thu lãi được hạch toán riêng vào khoản lãi phải thu.

### 11.3. Phân biệt ngày đến hạn và ngày thực thu

Nếu ngày 15/06 rơi vào ngày nghỉ theo điều khoản hợp đồng:

- Xác định ngày thu theo quy tắc ngày làm việc.
- Lưu ngày đến hạn gốc và ngày thu thực tế riêng.
- Tính lãi theo quy tắc ngày giá trị đã thỏa thuận.
- Không tự đổi ngày đến hạn hoặc miễn lãi/phạt nếu không có căn cứ.

## 12. Điều kiện và giới hạn giải ngân

### 12.1. Kiểm tra hạn mức

Trước khi ghi sổ, hệ thống phải tính:

\[
\text{Hạn mức còn lại}
=\text{Hạn mức phê duyệt}-\text{Dư nợ đã sử dụng}-\text{Khoản đã giữ/đang giải ngân}
\]

Trong ca mẫu, trước đợt giải ngân:

\[
1.200.000.000-0=1.200.000.000
\]

Sau khi dành/ghi nhận đợt 800 triệu:

\[
1.200.000.000-800.000.000=400.000.000
\]

Nếu có yêu cầu giải ngân khác đang được giữ hạn mức, phải trừ phần đó trước khi chấp nhận lệnh mới.

### 12.2. Kiểm tra hóa đơn và vốn tự có

Ngân hàng cần xác minh:

- Hóa đơn chưa được thanh toán đủ trước khi giải ngân.
- Phần vốn tự có 200 triệu đã thực sự được thanh toán và khớp nhà cung cấp.
- Khoản 800 triệu là phần còn phải thanh toán, không trùng với một đợt giải ngân trước.
- Tài khoản thụ hưởng là tài khoản hợp lệ của nhà cung cấp.
- Hợp đồng mua bán, hóa đơn và đề nghị giải ngân thống nhất về bên bán, mặt hàng và giá trị.

Nếu khách hàng chỉ cung cấp lệnh chuyển vốn tự có nhưng giao dịch chưa được ghi Nợ hoặc chưa có bằng chứng nhà cung cấp nhận, ngân hàng phải kiểm tra theo điều kiện hồ sơ; không tự coi chỉ thị chưa thực hiện là vốn tự có đã thanh toán.

### 12.3. Kiểm tra hạn chế và quyền

Trước khi phát hành lệnh:

- Khoản vay không bị dừng giải ngân.
- Không có vi phạm điều kiện tín dụng làm mất quyền giải ngân.
- Người lập có quyền tạo yêu cầu.
- Người phê duyệt có quyền theo hạn mức và loại tài sản.
- Người thực hiện giải ngân không tự phê duyệt hồ sơ của mình khi maker-checker áp dụng.
- Tài khoản nhà cung cấp không bị thay đổi ngoài quy trình xác minh.

## 13. Retry và hai đợt giải ngân độc lập

### 13.1. Một đợt giải ngân bị gửi lại

Yêu cầu DSB-AP-20270315-001 giải ngân 800 triệu được gửi từ kênh doanh nghiệp. Kênh timeout nên người dùng gửi lại. Lần gửi lại có thể có channel request ID mới nhưng phải giữ cùng business drawdown ID.

Đây là một đợt giải ngân:

- Chỉ có một khoản tăng dư nợ gốc 800 triệu.
- Chỉ có một nghĩa vụ thanh toán 800 triệu.
- Chỉ có một lần ghi Nợ tài khoản settlement khi clearing quyết toán.
- Chỉ giảm cam kết chưa giải ngân 800 triệu một lần.
- Retry trả lại trạng thái của DSB-AP-20270315-001.
- Nếu chưa rõ kết quả, tra cứu loan account, GL và clearing reference trước khi gửi lại.

Không tạo khoản vay/đợt giải ngân mới chỉ vì không nhận được phản hồi từ kênh.

### 13.2. Hai đợt giải ngân độc lập

Giả sử cùng hợp đồng tín dụng còn hạn mức 400 triệu sau đợt đầu, khách hàng có một hóa đơn khác INV-DP-2027-032 trị giá 375 triệu. Khách hàng đã thanh toán vốn tự có 75 triệu và đề nghị ngân hàng giải ngân 300 triệu. Đợt thứ hai có:

| Thuộc tính | Đợt thứ nhất | Đợt thứ hai |
|---|---|---|
| Drawdown ID | DSB-AP-20270315-001 | DSB-AP-20270402-002 |
| Hóa đơn | INV-DP-2027-031 | INV-DP-2027-032 |
| Số tiền ngân hàng giải ngân | 800.000.000 | 300.000.000 |
| Xác nhận/phê duyệt | Riêng | Riêng |
| Mục đích | Máy CNC | Thiết bị phụ trợ |

Hai đợt có hồ sơ, hóa đơn, mã giải ngân và phê duyệt riêng. Nếu các điều kiện đều hợp lệ:

- Dư nợ gốc tăng tổng cộng 1,1 tỷ.
- Hạn mức đã sử dụng là 1,1 tỷ.
- Cam kết chưa giải ngân còn 100 triệu.
- Mỗi đợt có bút toán cho vay và thanh toán riêng.

Đây là hai đợt giải ngân hợp lệ trong cùng hạn mức, không phải retry của đợt đầu. Không cộng đợt thứ hai vào hồ sơ chính khi kiểm tra các số dư ở mục 8-10; đây là nhánh độc lập để phân biệt.

### 13.3. Không nhận diện trùng chỉ bằng số tiền/người thụ hưởng

Không kết luận hai đợt là trùng chỉ vì:

- Cùng khách hàng vay.
- Cùng nhà cung cấp hoặc tài khoản thụ hưởng.
- Cùng số tiền.
- Cùng hợp đồng tín dụng.
- Gửi gần nhau về thời gian.

Phải kiểm tra drawdown ID, hóa đơn, phần nghĩa vụ còn phải trả, bằng chứng xác nhận và quyết định phê duyệt. Một drawdown ID bị gửi lại chỉ có một hiệu lực tài chính; hai drawdown ID độc lập có thể làm tăng dư nợ riêng nếu hạn mức còn đủ.

## 14. Giải ngân đang chờ, từ chối và trả về

### 14.1. Chưa phát hành lệnh thanh toán

Nếu hồ sơ chưa đủ điều kiện hoặc chưa được phê duyệt:

- Không ghi tăng dư nợ.
- Không ghi Có phải trả clearing.
- Không ghi Nợ tài khoản settlement.
- Hạn mức có thể được giữ tạm theo chính sách nhưng phải có thời hạn và mã yêu cầu.
- Khi từ chối, giải phóng phần hạn mức đang giữ.

### 14.2. Đã ghi nhận khoản vay và phải trả, clearing chưa quyết toán

Nếu ngân hàng đã phát hành lệnh thanh toán và ghi:

- Nợ GL-LOAN-PRIN 800 triệu.
- Có GL-CLR-PAY 800 triệu.

Nhưng chưa có xác nhận quyết toán:

- Dư nợ gốc là 800 triệu theo thời điểm hiệu lực giải ngân đã quy định.
- Phải trả clearing còn 800 triệu.
- Tài khoản settlement chưa được ghi Có giảm 800 triệu nếu chưa có bằng chứng.
- Trạng thái là đang chờ/chưa rõ kết quả.
- Không phát hành thêm một đợt giải ngân cùng ID.

### 14.3. Lệnh bị từ chối cuối cùng trước quyết toán

Nếu CLEARING-X xác nhận lệnh bị từ chối và tiền chưa rời tài khoản settlement, đồng thời hợp đồng/quy trình xác định đợt giải ngân không còn hiệu lực:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-CLR-PAY — Phải trả hệ thống thanh toán | 800.000.000 | |
| GL-LOAN-PRIN — Cho vay khách hàng | | 800.000.000 |
| **Tổng** | **800.000.000** | **800.000.000** |

Sau bút toán đảo:

- Dư nợ gốc của đợt này về 0.
- Phải trả clearing về 0.
- Cam kết chưa giải ngân được khôi phục theo điều khoản/hạn mức còn hiệu lực.
- Hồ sơ ghi nhận lý do từ chối và mã tham chiếu.

Chỉ thực hiện khi có kết quả từ chối cuối cùng. Timeout hoặc chưa có sao kê không đủ để đảo dư nợ.

### 14.4. Tiền bị trả về sau khi đã quyết toán

Nếu tiền đã được quyết toán qua clearing rồi ngân hàng thụ hưởng trả lại:

- Ghi nhận tiền hoàn về tài khoản settlement theo sao kê.
- Đưa khoản tiền vào tài khoản chờ/thu hồi phù hợp trong lúc xác minh.
- Xác định việc hoàn tiền có làm giảm dư nợ theo hợp đồng hay chỉ là tiền hoàn đang chờ phân bổ.
- Chỉ điều chỉnh dư nợ gốc khi có căn cứ và quyết định hợp lệ.
- Giữ liên kết với drawdown ID, payment reference và chứng từ return.

Không dùng bút toán “từ chối trước quyết toán” cho trường hợp tiền đã rời tài khoản settlement rồi mới được trả về. Đây là hai trạng thái dòng tiền khác nhau.

## 15. Đối soát giải ngân trực tiếp

### 15.1. Các nguồn phải khớp

| Nguồn | Nội dung cần kiểm tra |
|---|---|
| Hồ sơ tín dụng | Khách hàng, mục đích vay, hạn mức, điều kiện |
| Hợp đồng tín dụng | Lãi suất, thời hạn, lịch trả nợ, phương thức giải ngân |
| Quyết định giải ngân | Số tiền, người thụ hưởng, tài khoản nhận, hiệu lực |
| Hợp đồng mua bán/hóa đơn | Giá trị hàng hóa và số tiền còn phải trả |
| Chứng từ vốn tự có | Số tiền khách hàng đã thanh toán |
| Loan subledger | Dư nợ gốc và lịch sử giải ngân |
| GL | Khoản cho vay, phải trả clearing, tài khoản settlement, lãi |
| Clearing | Tiếp nhận, chấp nhận, quyết toán, từ chối/trả về |
| Sao kê BANK-B | Xác nhận người thụ hưởng nhận tiền |
| Tài khoản CASA khách hàng | Chứng minh không ghi Có sai vào tài khoản bên vay |

### 15.2. Đối chiếu số tiền hóa đơn

Trong ca mẫu:

\[
200.000.000\text{ vốn tự có}
+800.000.000\text{ tiền ngân hàng}
=1.000.000.000\text{ hóa đơn}
\]

Số tiền còn phải thanh toán:

\[
1.000.000.000-200.000.000-800.000.000=0
\]

Không giải ngân vượt phần nghĩa vụ chưa thanh toán. Nếu hóa đơn đã được thanh toán một phần khác ngoài vốn tự có nêu trên, phải trừ phần đó trước khi xác định số tiền được giải ngân.

### 15.3. Đối chiếu khoản vay và thanh toán

Với đợt DSB-AP-20270315-001:

- Loan subledger ghi tăng dư nợ 800 triệu.
- GL-LOAN-PRIN ghi Nợ 800 triệu.
- GL-CLR-PAY ghi Có 800 triệu khi phát hành thanh toán.
- Clearing xác nhận quyết toán 800 triệu.
- GL-CLR-PAY ghi Nợ 800 triệu.
- GL-SETTLE-CASH ghi Có 800 triệu.
- Sao kê settlement giảm 800 triệu.
- BANK-B xác nhận tài khoản SUP-DP-033 nhận 800 triệu.

Mỗi nguồn chứng minh một mốc khác nhau. Không dùng xác nhận clearing thay cho sao kê khách hàng thụ hưởng nếu quy trình yêu cầu cả hai.

### 15.4. Phương trình kiểm soát

**Dư nợ gốc:**

\[
\text{Dư nợ cuối}
=\text{Dư nợ đầu}+\text{Giải ngân}-\text{Thu gốc}-\text{Điều chỉnh hợp lệ}
\]

**Cam kết chưa giải ngân:**

\[
\text{Cam kết còn lại}
=\text{Hạn mức được duyệt}-\text{Đã giải ngân}-\text{Phần bị hủy/giảm hợp lệ}
\]

**Phải trả clearing:**

\[
\text{Phải trả cuối}
=\text{Phải trả đầu}+\text{Lệnh đã phát hành}-\text{Đã quyết toán}-\text{Đảo hợp lệ}
\]

**Giá trị hóa đơn còn phải trả:**

\[
\text{Còn phải trả}
=\text{Giá trị hóa đơn}-\text{Vốn tự có đã trả}-\text{Ngân hàng đã thanh toán}
\]

Các phương trình phải được đối chiếu theo từng mã giao dịch, đồng tiền và ngày giá trị; tổng hợp toàn bộ khách hàng không đủ để chứng minh một đợt giải ngân đúng.

## 16. Quyền phê duyệt và trách nhiệm

### 16.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Người đề nghị phía khách hàng | Gửi yêu cầu giải ngân và chứng từ |
| Maker ngân hàng | Kiểm tra hồ sơ, lập đợt giải ngân |
| Reviewer tín dụng | Xác minh điều kiện, hạn mức và mục đích |
| Approver | Chấp thuận số tiền, tài khoản nhận và điều kiện |
| Executor | Phát hành thanh toán và ghi nhận theo quyết định |
| Reconciler | Đối chiếu dư nợ, GL, clearing và xác nhận nhà cung cấp |

### 16.2. Kiểm soát maker-checker

- Người lập không tự phê duyệt yêu cầu của mình nếu quy định maker-checker áp dụng.
- Approver chỉ được duyệt trong thẩm quyền về số tiền, sản phẩm và loại tài sản.
- Executor chỉ thực hiện đúng số tiền và người thụ hưởng đã duyệt.
- Thay đổi tài khoản nhận hoặc số tiền sau phê duyệt phải được thẩm định lại.
- Người đối soát phải kiểm tra kết quả độc lập theo quy định.
- Mọi quyết định, từ chối, thu hồi và thay đổi phải có dấu thời gian và người chịu trách nhiệm.

### 16.3. Quyền giải ngân không đồng nghĩa quyền sửa hợp đồng

Người được phép phát hành đợt giải ngân không mặc nhiên được:

- Tăng hạn mức tín dụng.
- Thay đổi mục đích vay.
- Thay đổi lãi suất hoặc kỳ hạn.
- Thay nhà cung cấp/tài khoản thụ hưởng.
- Miễn điều kiện vốn tự có.
- Thay lịch trả nợ.

Các thay đổi này cần quyết định riêng theo thẩm quyền tín dụng.

## 17. Tải cao và yêu cầu độ trễ

Trong ngày cuối tháng hoặc thời điểm nhiều doanh nghiệp giải ngân, ngân hàng có thể nhận nhiều yêu cầu cùng lúc. Yêu cầu nghiệp vụ:

- Mỗi drawdown ID chỉ tạo một hiệu lực tăng dư nợ.
- Retry cùng ID không tạo thêm khoản phải trả hoặc lệnh thanh toán.
- Hai drawdown ID độc lập được kiểm tra riêng theo hạn mức còn lại và hóa đơn.
- Nhiều yêu cầu trên cùng hạn mức phải nhìn thấy phần hạn mức đã giữ/đang giải ngân mới nhất.
- Một hóa đơn không được tài trợ vượt giá trị còn phải trả.
- Tài khoản nhà cung cấp phải được xác minh trước khi phát hành lệnh.
- Bút toán khoản vay, clearing và settlement phải khớp từng đợt.
- Giao dịch timeout phải được tra cứu theo drawdown ID/payment reference trước khi gửi lại.
- Đối soát cuối ngày phải tách đã ghi nhận dư nợ, đã quyết toán và đã xác nhận nhà cung cấp nhận tiền.

Mục tiêu tham chiếu để kiểm thử:

| Chỉ số | Mục tiêu minh họa |
|---|---:|
| Phản hồi tiếp nhận yêu cầu giải ngân p95 | ≤ 1 giây |
| Phản hồi tiếp nhận p99 | ≤ 3 giây |
| Tra cứu trạng thái đợt giải ngân p95 | ≤ 2 giây |
| Tra cứu chi tiết dư nợ/bút toán p99 | ≤ 5 giây |
| Cập nhật trạng thái nội bộ sau xác nhận clearing | ≤ 5 giây |

Đây là giả định SLA đào tạo, không phải chuẩn chung. Thời gian ngân hàng đối tác quyết toán phụ thuộc cut-off, loại thanh toán và thỏa thuận. Không được đánh đổi tính đúng của dư nợ, hạn mức hoặc người thụ hưởng để đạt tốc độ tiếp nhận.

## 18. Đề bài thực hành

### 18.1. Dữ kiện

Ngân hàng An Phát phê duyệt cho Công ty TNHH Cơ khí Minh An hạn mức tín dụng 1,2 tỷ VND để mua máy móc. Khách hàng ký hợp đồng tín dụng LN-AP-2027-008 và đề nghị giải ngân trực tiếp cho Công ty TNHH Thiết bị Đông Phát:

1. Hóa đơn INV-DP-2027-031 có giá trị 1.000.000.000 VND.
2. Khách hàng đã thanh toán vốn tự có 200.000.000 VND ngày 12/03/2027.
3. Ngân hàng xác minh tài khoản nhà cung cấp tại BANK-B là 222-333-444.
4. Yêu cầu DSB-AP-20270315-001 đề nghị giải ngân 800.000.000 VND ngày 15/03/2027.
5. Hạn mức được phê duyệt là 1.200.000.000 VND và chưa có đợt giải ngân trước.
6. Lãi suất 9%/năm, Actual/365, lãi đơn.
7. CLEARING-X xác nhận đã quyết toán 800.000.000 VND.
8. BANK-B xác nhận nhà cung cấp đã nhận tiền.

### 18.2. Yêu cầu

- Xác định điều kiện hồ sơ trước giải ngân.
- Xác định số tiền ngân hàng được phép giải ngân.
- Dựng bút toán tăng dư nợ và phải trả clearing.
- Dựng bút toán khi clearing quyết toán.
- Tính dư nợ gốc và cam kết chưa giải ngân.
- Xác định biến động tài khoản CASA bên vay.
- Tính lãi dự thu từ 15/03 đến 31/03.
- Đối chiếu tổng tiền nhà cung cấp nhận với hóa đơn.
- Phân biệt retry cùng drawdown ID với đợt giải ngân độc lập.
- Nêu cách xử lý nếu clearing timeout hoặc từ chối.

### 18.3. Nhánh độc lập

Giả sử khách có hóa đơn khác INV-DP-2027-032 trị giá 375 triệu, đã trả vốn tự có 75 triệu và đề nghị ngân hàng giải ngân 300 triệu bằng mã DSB-AP-20270402-002. Xác định dư nợ và cam kết còn lại sau hai đợt nếu đợt thứ hai được phê duyệt riêng.

Không cộng nhánh này vào kết quả của ca chính khi tính dư nợ 800 triệu ở mục 8.

## 19. Hướng dẫn tự đối chiếu

### 19.1. Số tiền giải ngân

\[
1.000.000.000-200.000.000=800.000.000\text{ VND}
\]

Ngân hàng giải ngân trực tiếp 800 triệu cho SUP-DP-033.

### 19.2. Bút toán

Khi phát hành giải ngân:

- Nợ GL-LOAN-PRIN 800 triệu.
- Có GL-CLR-PAY 800 triệu.

Khi clearing quyết toán:

- Nợ GL-CLR-PAY 800 triệu.
- Có GL-SETTLE-CASH 800 triệu.

Không ghi Có CASA của bên vay 800 triệu.

### 19.3. Hạn mức và dư nợ

- Dư nợ gốc: 800 triệu.
- Hạn mức đã sử dụng: 800 triệu.
- Cam kết chưa giải ngân: 400 triệu.
- Phải trả clearing sau quyết toán: 0.
- Tài khoản settlement giảm 800 triệu.

### 19.4. Lãi dự thu

\[
800.000.000\times9\%\times\frac{16}{365}
=3.156.164,38
\]

Làm tròn: 3.156.164 VND.

### 19.5. Nhánh độc lập

Nếu đợt thứ hai 300 triệu được phê duyệt và thanh toán hợp lệ:

- Dư nợ tổng: 800 + 300 = 1.100 triệu.
- Hạn mức đã sử dụng: 1.100 triệu.
- Cam kết còn lại: 100 triệu.

Retry đợt đầu không làm tăng dư nợ lên 1,6 tỷ.

## 20. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| CUS-01 | Hồ sơ CUS-AP-204 | Khách hàng đúng pháp nhân và trạng thái KYC hợp lệ |
| CUS-02 | Người đề nghị giải ngân | Có quyền theo hồ sơ doanh nghiệp |
| FAC-01 | Hạn mức FAC-AP-2027-004 | Hạn mức phê duyệt 1.200.000.000 VND |
| FAC-02 | Trước đợt đầu | Dư nợ gốc bằng 0, cam kết còn 1,2 tỷ |
| FAC-03 | Sau giải ngân 800m | Dư nợ 800m, cam kết còn 400m |
| DOC-01 | Hợp đồng tín dụng | Đã ký và còn hiệu lực |
| DOC-02 | Hợp đồng mua bán/hóa đơn | INV-DP-2027-031 trị giá 1 tỷ |
| DOC-03 | Vốn tự có 200m | Có bằng chứng đã thanh toán cho đúng nhà cung cấp |
| DOC-04 | Tài khoản thụ hưởng | Khớp SUP-DP-033 tại BANK-B |
| DOC-05 | Điều kiện giải ngân | Tất cả điều kiện bắt buộc đã đạt |
| AMT-01 | Hóa đơn1 tỷ, vốn tự có200m | Phần ngân hàng tài trợ tối đa800m |
| AMT-02 | Đề nghị giải ngân800m | Không vượt phần còn phải trả |
| AMT-03 | Có khoản đã thanh toán khác | Trừ khỏi nghĩa vụ hóa đơn còn lại |
| DSB-01 | Yêu cầu DSB-AP-20270315-001 | Liên kết đúng hồ sơ, hợp đồng, hóa đơn và nhà cung cấp |
| DSB-02 | Yêu cầu chưa phê duyệt | Không ghi tăng dư nợ |
| DSB-03 | Phê duyệt 800m | Lưu số tiền, tài khoản nhận và điều kiện |
| DSB-04 | Đổi tài khoản nhận sau duyệt | Yêu cầu thẩm định/phê duyệt lại |
| GL-01 | Phát hành giải ngân trực tiếp | Nợ loan principal800m/Có clearing payable800m |
| GL-02 | Clearing quyết toán | Nợ clearing payable800m/Có settlement cash800m |
| GL-03 | Bên vay không nhận tiền qua CASA | Không ghi Có CASA bên vay800m |
| GL-04 | Nhà cung cấp cùng ngân hàng | Nợ loan principal/Có CASA nhà cung cấp nếu áp dụng |
| GL-05 | Bút toán giải ngân | Tổng Nợ bằng tổng Có |
| BAL-01 | Dư nợ trước giải ngân | 0 |
| BAL-02 | Dư nợ sau giải ngân | 800.000.000 |
| BAL-03 | Phải trả clearing sau phát hành | 800.000.000 |
| BAL-04 | Phải trả clearing sau quyết toán | 0 |
| BAL-05 | Tài khoản settlement | Giảm800.000.000 theo sao kê |
| BAL-06 | CASA bên vay sau giải ngân trực tiếp | Không phát sinh biến động từ khoản giải ngân800m |
| BAL-07 | Tổng tiền nhà cung cấp nhận | 200m vốn tự có +800m ngân hàng =1 tỷ |
| INT-01 | Lãi 9%/năm, 16 ngày, principal800m | Dự thu3.156.164 VND |
| INT-02 | Bút toán lãi | Nợ interest receivable/Có interest income |
| INT-03 | Thu lãi | Nợ tiền thu/Có interest receivable |
| INT-04 | Lãi dự thu | Không tự cộng vào dư nợ gốc nếu không nhập lãi |
| SCH-01 | Lịch trả gốc giả định | Bốn kỳ200m, dư nợ giảm theo lịch |
| SCH-02 | Thu gốc | Nợ tiền thu/Có loan principal |
| SCH-03 | Thu lãi | Hạch toán riêng với thu gốc |
| IDEM-01 | Retry cùng drawdown ID | Chỉ một lần tăng dư nợ |
| IDEM-02 | Retry sau khi clearing đã quyết toán | Trả trạng thái gốc, không gửi thanh toán lần hai |
| IDEM-03 | Hai drawdown ID độc lập và hóa đơn riêng | Đánh giá và ghi sổ riêng |
| IDEM-04 | Cùng nhà cung cấp nhưng khác hóa đơn/đợt duyệt | Không deduplicate chỉ theo người thụ hưởng |
| IDEM-05 | Cùng số tiền nhưng mã đợt khác | Kiểm tra hồ sơ và xác nhận riêng |
| PEND-01 | Đã ghi khoản vay, clearing chưa quyết toán | Giữ phải trả clearing, trạng thái chờ |
| PEND-02 | Timeout sau gửi clearing | Tra cứu cùng mã, không tạo drawdown mới |
| PEND-03 | Từ chối cuối cùng trước quyết toán | Đảo loan principal và clearing payable khi đủ căn cứ |
| PEND-04 | Tiền trả về sau quyết toán | Theo dõi tiền hoàn riêng, không dùng nhánh từ chối trước settlement |
| REC-01 | Loan subledger và GL | Dư nợ khớp theo từng drawdown ID |
| REC-02 | Clearing và settlement | Khớp số tiền, mã tham chiếu và ngày giá trị |
| REC-03 | Hóa đơn và thanh toán | Tổng vốn tự có + ngân hàng không vượt hóa đơn |
| REC-04 | Xác nhận BANK-B | Đúng tài khoản nhà cung cấp và số tiền |
| REC-05 | Cam kết chưa giải ngân | Hạn mức duyệt trừ phần đã giải ngân/giảm hợp lệ |
| REC-06 | Đóng hồ sơ giải ngân | Có bút toán, chứng từ và kết quả đối soát |
| AUTH-01 | Maker tạo yêu cầu | Không tự duyệt nếu maker-checker áp dụng |
| AUTH-02 | Approver | Đủ thẩm quyền số tiền và loại giao dịch |
| AUTH-03 | Executor | Chỉ thanh toán đúng người thụ hưởng và số tiền được duyệt |
| AUTH-04 | Thay đổi điều khoản/hạn mức | Có quyết định tín dụng riêng |
| PERF-01 | Nhiều yêu cầu trên cùng hạn mức | Không vượt hạn mức khi xử lý đồng thời |
| PERF-02 | Retry trong tải cao | Không tạo dư nợ hoặc payment duplicate |
| PERF-03 | Tra cứu trạng thái | Đạt SLA p95/p99 đã thống nhất |
| PERF-04 | Clearing chưa rõ kết quả cuối ngày | Có mã, tuổi tồn, chủ xử lý và trạng thái |

## 21. Kết luận mẫu hồ sơ

Hồ sơ CR-AP-2027-014 của CUS-AP-204 được phê duyệt hạn mức 1,2 tỷ VND để mua máy cắt CNC. Hóa đơn INV-DP-2027-031 có giá trị 1 tỷ. Khách hàng đã thanh toán 200 triệu vốn tự có cho SUP-DP-033 và có chứng từ phù hợp. Phần nghĩa vụ còn phải thanh toán là 800 triệu, đúng bằng số tiền đề nghị giải ngân DSB-AP-20270315-001.

Sau khi điều kiện giải ngân, tài khoản nhà cung cấp và quyền phê duyệt được xác minh, BANK-A phát hành khoản giải ngân trực tiếp 800 triệu đến tài khoản 222-333-444 tại BANK-B. Bút toán ghi Nợ khoản cho vay 800 triệu và ghi Có phải trả clearing 800 triệu. Khi CLEARING-X xác nhận quyết toán, BANK-A ghi Nợ phải trả clearing và ghi Có tài khoản settlement 800 triệu. BANK-B xác nhận nhà cung cấp đã nhận tiền. Không có bút toán ghi Có CASA của bên vay cho khoản giải ngân này.

Sau đợt giải ngân, dư nợ gốc là 800 triệu, hạn mức đã sử dụng là 800 triệu và cam kết chưa giải ngân còn 400 triệu. Lãi dự thu từ 15/03 đến 31/03 theo Actual/365, 9%/năm và 16 ngày là 3.156.164 VND. Lãi dự thu được hạch toán riêng, không tự cộng vào dư nợ gốc.

Nếu DSB-AP-20270315-001 bị gửi lại do timeout, hệ thống phải trả trạng thái đợt gốc và không tăng dư nợ hoặc thanh toán lần hai. Một đợt giải ngân khác có mã, hóa đơn và quyết định riêng có thể được thực hiện nếu hạn mức còn đủ. Hồ sơ chỉ được đóng khi loan subledger, GL, clearing, settlement, hóa đơn và xác nhận nhà cung cấp cùng chứng minh một kết quả nhất quán.

## 22. Những điểm cần nhớ

- Hạn mức được phê duyệt chưa phải dư nợ; dư nợ tăng khi đợt giải ngân có hiệu lực.
- Giải ngân trực tiếp cho nhà cung cấp không ghi Có CASA bên vay.
- Bút toán phát hành giải ngân qua clearing: Nợ khoản cho vay/Có phải trả clearing.
- Bút toán quyết toán: Nợ phải trả clearing/Có tài khoản settlement.
- Dư nợ gốc, lãi dự thu và cam kết chưa giải ngân là các số dư khác nhau.
- Vốn tự có đã thanh toán phải được xác minh và trừ khỏi nghĩa vụ hóa đơn còn lại.
- Không giải ngân vượt số tiền còn phải trả hoặc hạn mức còn khả dụng.
- Tài khoản nhà cung cấp phải đúng pháp nhân, được xác minh và khớp quyết định.
- Retry cùng drawdown ID chỉ có một hiệu lực tài chính.
- Hai đợt giải ngân độc lập có mã, hóa đơn và phê duyệt riêng có thể cùng làm tăng dư nợ.
- Timeout sau khi phát hành thanh toán phải tra cứu cùng mã, không tạo đợt mới.
- Từ chối trước quyết toán khác với tiền bị trả về sau quyết toán.
- Lãi dự thu không tự làm tăng dư nợ gốc nếu hợp đồng không nhập lãi.
- Đối soát phải nối hồ sơ tín dụng, hóa đơn, vốn tự có, loan subledger, GL, clearing và sao kê nhà cung cấp.
- Không đóng hồ sơ chỉ vì lệnh đã gửi; cần bằng chứng quyết toán và kết quả người thụ hưởng theo quy trình.
