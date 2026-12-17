# Viết tiêu chí nghiệm thu từ hồ sơ, bút toán và số dư cuối kỳ

## 1. Mục tiêu case study

Case study này mô tả vòng đời một khoản tiền gửi có kỳ hạn từ lúc kiểm tra hồ sơ khách hàng, nhận tiền từ tài khoản thanh toán, ghi nhận tiền gốc, tính và hạch toán lãi, đến tất toán khi đáo hạn. Người học phải dùng hồ sơ sản phẩm, sổ phụ khách hàng, bút toán GL và số dư cuối kỳ để viết tiêu chí nghiệm thu có thể kiểm tra được.

Trọng tâm là chứng minh mỗi trạng thái nghiệp vụ có một tác động tài chính xác định:

- Tiền được chuyển từ tài khoản thanh toán sang tiền gửi có kỳ hạn đúng một lần.
- Số dư kế toán và số dư khả dụng của tài khoản nguồn thay đổi đúng.
- Tiền gốc của khoản tiền gửi được theo dõi riêng với lãi dự thu/phải trả.
- Lãi được tính theo đúng số ngày, lãi suất, cơ sở ngày và quy tắc làm tròn đã công bố.
- Tất toán chuyển đúng tiền gốc và lãi đến tài khoản nhận theo chỉ thị đáo hạn.
- Bút toán cân Nợ/Có, khớp sổ phụ và có tham chiếu hồ sơ.
- Một yêu cầu mở tiền gửi bị gửi lại không tạo thêm khoản tiền gửi hoặc trừ tiền lần hai.
- Hai yêu cầu tiền gửi độc lập, có mã và xác nhận riêng, được xử lý như hai khoản riêng nếu đủ số dư và hạn mức.

Các con số, mã hồ sơ, lãi suất và SLA dưới đây là dữ liệu giả định để thực hành, không phải biểu phí hay chính sách chung của mọi ngân hàng. Khi triển khai thực tế, phải thay bằng điều khoản sản phẩm và quy định đã được ngân hàng phê duyệt. Bài tập không dạy lại phương pháp BA tổng quát; mọi tiêu chí đều gắn với hồ sơ tiền gửi, bút toán và biến động số dư.

## 2. Hồ sơ khách hàng và tài khoản nguồn

### 2.1. Hồ sơ khách hàng

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | CUS-AP-081 |
| Tên khách hàng | Nguyễn Minh Phát |
| Phân khúc | Cá nhân |
| Trạng thái KYC | Đã xác minh, còn hiệu lực |
| Tình trạng khách hàng | Đang hoạt động |
| Quyền mở tiền gửi | Được phép |
| Danh sách cảnh báo/hạn chế | Không có hạn chế ngăn mở khoản tiền gửi trong ca mẫu |
| Chủ sở hữu tài khoản nguồn | CUS-AP-081 |

Ngân hàng đã có hồ sơ khách hàng và tài khoản thanh toán. Trước khi mở khoản tiền gửi, nhân viên/hệ thống phải kiểm tra hồ sơ còn hiệu lực, người yêu cầu đúng chủ thể hoặc người được ủy quyền và tài khoản nguồn được phép ghi Nợ.

### 2.2. Tài khoản thanh toán nguồn

| Thuộc tính | Giá trị |
|---|---:|
| Mã tài khoản | 111-222-333 |
| Chủ tài khoản | CUS-AP-081 |
| Đồng tiền | VND |
| Số dư kế toán đầu ngày 01/01/2027 | 700.000.000 |
| Khoản giữ/phong tỏa cho nghĩa vụ khác | 50.000.000 |
| Số dư khả dụng đầu ngày | 650.000.000 |
| Trạng thái | Hoạt động, được phép ghi Nợ |
| Thấu chi | Không có |

Số dư khả dụng được xác định:

\[
700.000.000-50.000.000=650.000.000\text{ VND}
\]

Khoản giữ 50 triệu thuộc một nghĩa vụ khác và vẫn tồn tại trong toàn bộ ca mẫu. Khoản này không được dùng để tài trợ tiền gửi.

## 3. Hồ sơ sản phẩm tiền gửi

### 3.1. Điều khoản sản phẩm

| Thuộc tính | Giá trị |
|---|---|
| Mã sản phẩm | TD6M-FIXED-VND |
| Tên sản phẩm | Tiền gửi có kỳ hạn 6 tháng |
| Đồng tiền | VND |
| Kỳ hạn | 6 tháng |
| Lãi suất danh nghĩa năm | 4,8%/năm |
| Cơ sở tính lãi | Actual/365 |
| Phương pháp | Lãi đơn trên tiền gốc |
| Ngày bắt đầu | 01/01/2027 |
| Ngày đáo hạn | 01/07/2027 |
| Trả lãi | Cuối kỳ |
| Tái tục tự động | Không |
| Xử lý khi đáo hạn | Chuyển tiền gốc và lãi vào tài khoản thanh toán nguồn |
| Rút trước hạn trong ca ngoại lệ | Tất toán toàn bộ; áp dụng lãi suất không kỳ hạn giả định 0,2%/năm cho toàn bộ thời gian thực gửi |
| Thuế/khấu trừ | Không tính trong ví dụ; xử lý theo quy định và hồ sơ thực tế nếu phát sinh |
| Quy tắc làm tròn | Làm tròn đến đồng VND gần nhất ở từng kỳ ghi nhận lãi |

Ngày bắt đầu không tính là một ngày lãi; số ngày tính lãi bằng chênh lệch ngày thực tế giữa ngày bắt đầu và ngày kết thúc kỳ. Với khoảng 01/01/2027 đến 01/07/2027, số ngày là 181.

### 3.2. Điều kiện mở khoản tiền gửi

Ngân hàng chỉ chấp nhận mở khoản tiền gửi khi:

- Khách hàng đủ điều kiện theo hồ sơ và sản phẩm.
- Tài khoản nguồn thuộc khách hàng hoặc người được ủy quyền hợp lệ.
- Tài khoản nguồn đang hoạt động và được phép ghi Nợ.
- Số dư khả dụng đủ 500 triệu VND.
- Hạn mức giao dịch/kênh và quyền phê duyệt đáp ứng.
- Khách hàng đã xác nhận số tiền, kỳ hạn, lãi suất, ngày đáo hạn và chỉ thị nhận tiền.
- Không có phong tỏa hoặc yêu cầu pháp lý ngăn giao dịch.

Việc tạo hồ sơ tiền gửi ở trạng thái nháp chưa làm thay đổi số dư. Tác động tài chính chỉ phát sinh khi ngân hàng chấp nhận nguồn tiền và ghi sổ theo quy trình.

## 4. Hồ sơ khoản tiền gửi mẫu

### 4.1. Chỉ thị mở tiền gửi

| Thuộc tính | Giá trị |
|---|---|
| Mã chỉ thị nghiệp vụ | DEP-AP-20270101-001 |
| Mã yêu cầu kênh đầu tiên | MOB-DEP-7001 |
| Khách hàng | CUS-AP-081 |
| Tài khoản nguồn | 111-222-333 |
| Sản phẩm | TD6M-FIXED-VND |
| Tiền gốc | 500.000.000 VND |
| Ngày mở | 01/01/2027 |
| Ngày đáo hạn | 01/07/2027 |
| Lãi suất | 4,8%/năm |
| Chỉ thị nhận tiền đáo hạn | Tài khoản 111-222-333 |
| Tái tục | Không |
| Trạng thái sau xác nhận | Chờ ghi sổ |

### 4.2. Hồ sơ khoản tiền gửi sau khi ghi sổ

| Thuộc tính | Giá trị |
|---|---|
| Mã khoản tiền gửi | TD-AP-2027000123 |
| Mã chỉ thị gốc | DEP-AP-20270101-001 |
| Mã khách hàng | CUS-AP-081 |
| Tài khoản tiền gửi | TD-AP-2027000123 |
| Tiền gốc | 500.000.000 VND |
| Lãi suất | 4,8%/năm |
| Ngày bắt đầu | 01/01/2027 |
| Ngày đáo hạn | 01/07/2027 |
| Lãi đã dự thu đến 31/01 | 2.038.356 VND |
| Lãi đã dự thu đến 28/02 | 3.879.452 VND |
| Lãi đã dự thu đến 31/03 | 5.917.808 VND |
| Lãi đã dự thu đến 30/04 | 7.890.411 VND |
| Lãi đã dự thu đến 31/05 | 9.928.767 VND |
| Lãi đã dự thu đến 30/06 | 11.901.370 VND |
| Trạng thái tại ngày đáo hạn | Đến hạn, chờ tất toán |

Lãi dự thu trong bảng là số lũy kế; không cộng các số lũy kế với nhau. Mỗi tháng chỉ ghi nhận phần tăng thêm so với số đã dự thu kỳ trước.

## 5. Tác động số dư khi mở tiền gửi

### 5.1. Kiểm tra trước khi mở

Số tiền gốc 500 triệu nhỏ hơn số dư khả dụng 650 triệu. Không có thấu chi và không có phí trong ví dụ.

| Chỉ tiêu | Trước giao dịch |
|---|---:|
| Số dư kế toán tài khoản nguồn | 700.000.000 |
| Khoản giữ khác | 50.000.000 |
| Số dư khả dụng | 650.000.000 |
| Tiền gốc yêu cầu mở | 500.000.000 |
| Khả dụng còn lại dự kiến | 150.000.000 |

### 5.2. Bút toán chuyển tiền gốc

Khi ngân hàng mở khoản tiền gửi và trích 500 triệu từ tài khoản thanh toán cùng khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng — GL-CASA | 500.000.000 | |
| Tiền gửi có kỳ hạn khách hàng — GL-TD | | 500.000.000 |
| **Tổng** | **500.000.000** | **500.000.000** |

Đây là chuyển đổi giữa hai nghĩa vụ tiền gửi của ngân hàng đối với cùng khách hàng. Không có dòng tiền ra khỏi ngân hàng và không ghi Có tài khoản thanh toán của ngân hàng đối tác.

### 5.3. Số dư sau khi mở

| Chỉ tiêu | Trước | Biến động | Sau mở |
|---|---:|---:|---:|
| CASA — số dư kế toán | 700.000.000 | -500.000.000 | 200.000.000 |
| Khoản giữ khác trên CASA | 50.000.000 | 0 | 50.000.000 |
| CASA — số dư khả dụng | 650.000.000 | -500.000.000 | 150.000.000 |
| Tiền gốc tiền gửi có kỳ hạn | 0 | +500.000.000 | 500.000.000 |
| Tổng tiền gửi khách hàng (CASA + TD) | 700.000.000 | 0 | 700.000.000 |

Số dư kế toán CASA còn 200 triệu; số dư khả dụng còn 150 triệu. Tiền gốc tiền gửi có kỳ hạn là 500 triệu. Tổng nghĩa vụ tiền gửi với khách hàng chưa thay đổi tại thời điểm mở.

### 5.4. Hồ sơ và sổ phụ phải thể hiện

Sổ phụ tài khoản nguồn phải có một dòng ghi Nợ 500 triệu, tham chiếu DEP-AP-20270101-001. Sổ phụ tiền gửi có kỳ hạn phải có một khoản ghi Có tiền gốc 500 triệu với mã TD-AP-2027000123. Hai dòng phải liên kết được và cùng ngày hạch toán theo quy tắc sản phẩm.

Không được tạo khoản tiền gửi có số dư 500 triệu nếu tài khoản nguồn chưa bị trích hoặc nếu bút toán chuyển tiền gốc thất bại. Không được trích tiền nguồn hai lần khi phản hồi mở khoản tiền gửi bị timeout.

## 6. Tính lãi tiền gửi đến ngày đáo hạn

### 6.1. Công thức

Với lãi đơn Actual/365:

\[
\text{Lãi}=\text{Tiền gốc}\times\text{Lãi suất năm}\times
\frac{\text{Số ngày thực gửi}}{365}
\]

Thay số:

\[
500.000.000\times4,8\%\times\frac{181}{365}
=11.901.369,86
\]

Làm tròn đến đồng VND gần nhất, tổng lãi cuối kỳ là **11.901.370 VND**.

### 6.2. Phân bổ số ngày

| Kỳ tính | Số ngày | Cách tính |
|---|---:|---|
| 01/01 đến 01/02 | 31 | Actual days |
| 01/02 đến 01/03 | 28 | Actual days |
| 01/03 đến 01/04 | 31 | Actual days |
| 01/04 đến 01/05 | 30 | Actual days |
| 01/05 đến 01/06 | 31 | Actual days |
| 01/06 đến 01/07 | 30 | Actual days |
| **Tổng** | **181** | |

### 6.3. Lãi từng kỳ

| Kỳ | Số ngày | Lãi kỳ (VND) | Lãi lũy kế (VND) |
|---|---:|---:|---:|
| Tháng 01 | 31 | 2.038.356 | 2.038.356 |
| Tháng 02 | 28 | 1.841.096 | 3.879.452 |
| Tháng 03 | 31 | 2.038.356 | 5.917.808 |
| Tháng 04 | 30 | 1.972.603 | 7.890.411 |
| Tháng 05 | 31 | 2.038.356 | 9.928.767 |
| Tháng 06 | 30 | 1.972.603 | 11.901.370 |
| **Tổng** | **181** | **11.901.370** | **11.901.370** |

Mỗi kỳ ghi nhận lãi được làm tròn đến đồng. Với dữ liệu này, tổng các kỳ sau làm tròn bằng số lãi tính toàn kỳ sau làm tròn. Nếu chính sách làm tròn khác, ngân hàng phải xác định quy tắc xử lý phần chênh do làm tròn và áp dụng nhất quán.

### 6.4. Không nhập lãi vào tiền gốc

Sản phẩm trả lãi cuối kỳ và không nhập lãi vào gốc. Vì vậy:

- Tiền gốc luôn là 500 triệu trong suốt kỳ hạn.
- Lãi được theo dõi ở tài khoản lãi phải trả/dự chi.
- Lãi không sinh lãi kép trong ca mẫu.
- Số dư hiển thị trên bảng thông tin khách hàng có thể trình bày tiền gốc và lãi tạm tính thành hai dòng.

Không tính lãi trên 500 triệu cộng với lãi đã dự thu nếu điều khoản sản phẩm không quy định nhập lãi.

## 7. Bút toán dự thu lãi hàng tháng

### 7.1. Tài khoản kế toán minh họa

| Mã tài khoản | Tên | Bản chất |
|---|---|---|
| GL-CASA | Tiền gửi thanh toán khách hàng | Nợ phải trả khách hàng |
| GL-TD | Tiền gửi có kỳ hạn khách hàng | Nợ phải trả khách hàng |
| GL-INT-PAY | Lãi tiền gửi phải trả/dự chi | Nợ phải trả |
| GL-INT-EXP | Chi phí lãi tiền gửi | Chi phí |

Mã tài khoản chỉ là ví dụ. Ngân hàng phải ánh xạ vào hệ thống tài khoản đã phê duyệt.

### 7.2. Bút toán dự thu từng tháng

Cuối mỗi kỳ tháng, ngân hàng ghi:

| Kỳ | Nợ GL-INT-EXP | Có GL-INT-PAY |
|---|---:|---:|
| Tháng 01 | 2.038.356 | 2.038.356 |
| Tháng 02 | 1.841.096 | 1.841.096 |
| Tháng 03 | 2.038.356 | 2.038.356 |
| Tháng 04 | 1.972.603 | 1.972.603 |
| Tháng 05 | 2.038.356 | 2.038.356 |
| Tháng 06 | 1.972.603 | 1.972.603 |
| **Tổng** | **11.901.370** | **11.901.370** |

Mỗi bút toán tháng phải tham chiếu mã khoản tiền gửi TD-AP-2027000123, kỳ tính lãi, số ngày, lãi suất và số tiền. Tổng Có GL-INT-PAY tại 30/06 là 11.901.370 VND.

### 7.3. Kiểm tra lãi dự thu lũy kế

| Thời điểm | GL-INT-PAY lũy kế |
|---|---:|
| 31/01/2027 | 2.038.356 |
| 28/02/2027 | 3.879.452 |
| 31/03/2027 | 5.917.808 |
| 30/04/2027 | 7.890.411 |
| 31/05/2027 | 9.928.767 |
| 30/06/2027 | 11.901.370 |

Số dư lãi phải trả cuối kỳ phải bằng tổng lãi đã dự thu chưa thanh toán. Không ghi nhận lại toàn bộ lãi lũy kế ở mỗi kỳ; chỉ ghi phần tăng thêm của kỳ hiện tại.

## 8. Số dư cuối kỳ trước khi tất toán

### 8.1. Tại 30/06/2027

| Khoản mục | Số dư |
|---|---:|
| CASA kế toán | 200.000.000 |
| Khoản giữ khác trên CASA | 50.000.000 |
| CASA khả dụng | 150.000.000 |
| Tiền gốc tiền gửi có kỳ hạn | 500.000.000 |
| Lãi tiền gửi phải trả/dự chi | 11.901.370 |
| Chi phí lãi tiền gửi lũy kế | 11.901.370 |
| Tổng CASA + tiền gốc TD | 700.000.000 |

Lãi phải trả là nghĩa vụ riêng, không được cộng vào tiền gốc khi sản phẩm không nhập lãi. Chi phí lãi là khoản chi phí đã ghi nhận trong kỳ, không phải số dư tiền gửi khách hàng.

### 8.2. Kiểm tra tổng nghĩa vụ tiền gửi

Tại 30/06:

- CASA: 200.000.000 VND.
- Tiền gốc tiền gửi có kỳ hạn: 500.000.000 VND.
- Tổng tiền gửi gốc của khách hàng: 700.000.000 VND.
- Lãi phải trả: 11.901.370 VND.

Tổng nghĩa vụ tiền gửi và lãi phải trả liên quan đến khách hàng là 711.901.370 VND. Trong đó, 700 triệu là tiền gửi gốc và 11.901.370 là lãi đã phát sinh chưa trả.

## 9. Tất toán khi đáo hạn

### 9.1. Điều kiện tất toán

Ngày 01/07/2027, hệ thống kiểm tra:

- Khoản tiền gửi TD-AP-2027000123 đã đến ngày đáo hạn.
- Tiền gốc còn 500 triệu.
- Lãi phải trả đã được dự thu đủ 11.901.370.
- Chỉ thị đáo hạn yêu cầu chuyển cả gốc và lãi vào tài khoản 111-222-333.
- Tài khoản nhận còn hoạt động và thuộc đúng khách hàng.
- Khoản tiền gửi chưa bị tất toán hoặc phong tỏa.
- Không có lệnh xử lý khác đang chờ gây xung đột.

### 9.2. Bút toán tất toán

Tổng số tiền trả:

\[
500.000.000+11.901.370=511.901.370\text{ VND}
\]

Bút toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-TD — Tiền gửi có kỳ hạn khách hàng | 500.000.000 | |
| GL-INT-PAY — Lãi tiền gửi phải trả | 11.901.370 | |
| GL-CASA — Tiền gửi thanh toán khách hàng | | 511.901.370 |
| **Tổng** | **511.901.370** | **511.901.370** |

Sau bút toán:

- Tiền gốc tiền gửi có kỳ hạn về 0.
- Lãi phải trả về 0.
- CASA tăng 511.901.370.
- Khoản giữ khác trên CASA vẫn là 50 triệu.
- Khoản tiền gửi có trạng thái đã tất toán.

### 9.3. Số dư sau tất toán

| Khoản mục | Trước tất toán | Biến động | Sau tất toán |
|---|---:|---:|---:|
| CASA kế toán | 200.000.000 | +511.901.370 | 711.901.370 |
| Khoản giữ khác | 50.000.000 | 0 | 50.000.000 |
| CASA khả dụng | 150.000.000 | +511.901.370 | 661.901.370 |
| Tiền gốc TD | 500.000.000 | -500.000.000 | 0 |
| Lãi phải trả | 11.901.370 | -11.901.370 | 0 |
| Tổng CASA + tiền gốc TD | 700.000.000 | +11.901.370 | 711.901.370 |

Số dư khả dụng sau tất toán:

\[
711.901.370-50.000.000=661.901.370\text{ VND}
\]

Tổng tiền gửi gốc của khách hàng tăng thêm đúng bằng lãi được trả. Không được ghi Có CASA 511.901.370 nhưng vẫn giữ nguyên tiền gốc TD 500 triệu hoặc lãi phải trả 11.901.370.

## 10. Nhánh ngoại lệ: khách hàng tất toán trước hạn

### 10.1. Điều kiện giả định

Đây là nhánh thay thế, không cộng dồn với ca tất toán đáo hạn ở mục 9. Giả sử khách yêu cầu tất toán toàn bộ vào ngày 15/04/2027. Điều khoản giả định của sản phẩm quy định khi rút trước hạn toàn bộ, lãi suất áp dụng cho toàn bộ thời gian thực gửi là 0,2%/năm.

Số ngày từ 01/01/2027 đến 15/04/2027 là 104 ngày. Tiền gốc vẫn là 500 triệu.

### 10.2. Lãi được hưởng khi rút trước hạn

\[
500.000.000\times0,2\%\times\frac{104}{365}
=284.931,51
\]

Làm tròn, lãi khách hàng được hưởng là **284.932 VND**.

Nếu hệ thống đã dự thu lãi theo lãi suất kỳ hạn 4,8% đến ngày 15/04:

\[
500.000.000\times4,8\%\times\frac{104}{365}
=6.838.356,16
\]

Lãi đã dự thu theo lãi suất kỳ hạn là 6.838.356 VND. Phần lãi phải giảm:

\[
6.838.356-284.932=6.553.424\text{ VND}
\]

### 10.3. Điều chỉnh lãi dự thu

Trước khi trả tiền, giảm lãi phải trả và giảm chi phí lãi đã ghi nhận:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-INT-PAY — Lãi tiền gửi phải trả | 6.553.424 | |
| GL-INT-EXP — Chi phí lãi tiền gửi | | 6.553.424 |
| **Tổng** | **6.553.424** | **6.553.424** |

Sau điều chỉnh, lãi phải trả còn 284.932 VND. Việc điều chỉnh phải có hồ sơ tất toán trước hạn, điều khoản lãi suất áp dụng và quyết định theo quyền.

### 10.4. Bút toán tất toán trước hạn

| Tài khoản | Nợ | Có |
|---|---:|---:|
| GL-TD — Tiền gửi có kỳ hạn khách hàng | 500.000.000 | |
| GL-INT-PAY — Lãi tiền gửi phải trả | 284.932 | |
| GL-CASA — Tiền gửi thanh toán khách hàng | | 500.284.932 |
| **Tổng** | **500.284.932** | **500.284.932** |

Nhánh này chỉ áp dụng khi sản phẩm và hợp đồng cho phép tất toán trước hạn. Nếu sản phẩm có cơ chế rút một phần hoặc mức lãi khác, phải tính theo điều khoản riêng và không dùng con số của ví dụ này.

Nếu không có giao dịch CASA nào khác trong nhánh ngoại lệ:

| Chỉ tiêu | Trước tất toán sớm | Sau tất toán sớm |
|---|---:|---:|
| CASA kế toán | 200.000.000 | 700.284.932 |
| Khoản giữ khác | 50.000.000 | 50.000.000 |
| CASA khả dụng | 150.000.000 | 650.284.932 |
| Tiền gốc TD | 500.000.000 | 0 |
| Lãi phải trả | 284.932 sau điều chỉnh | 0 |

Tổng tiền chuyển về CASA trong nhánh này là 500.284.932 VND. Khoản giữ 50 triệu vẫn còn; không được coi toàn bộ số dư CASA là khả dụng.

## 11. Phân biệt retry với hai khoản tiền gửi độc lập

### 11.1. Một yêu cầu mở tiền gửi bị gửi lại

Khách gửi yêu cầu DEP-AP-20270101-001 để mở khoản 500 triệu. Mobile Banking timeout và gửi lại từ cùng kênh hoặc Internet Banking. Mã yêu cầu kỹ thuật có thể thay đổi, nhưng business transaction ID vẫn là DEP-AP-20270101-001.

Đây vẫn là một yêu cầu:

- Chỉ tạo một khoản tiền gửi TD-AP-2027000123.
- Chỉ ghi Nợ CASA 500 triệu một lần.
- Chỉ ghi Có tiền gốc TD 500 triệu một lần.
- Lần gửi lại trả trạng thái của yêu cầu gốc.
- Không tạo khoản giữ mới hoặc tiêu thụ hạn mức thêm lần nữa.
- Nếu kết quả chưa rõ, tra cứu sổ và mã giao dịch trước khi gửi lại.

### 11.2. Hai yêu cầu tiền gửi hợp lệ độc lập

Để phân biệt, giả sử khách có số dư khả dụng 650 triệu và chủ động xác nhận hai yêu cầu riêng, mỗi yêu cầu 200 triệu:

| Thuộc tính | Khoản A | Khoản B |
|---|---|---|
| Business transaction ID | DEP-AP-20270101-101 | DEP-AP-20270101-102 |
| Số tiền | 200.000.000 | 200.000.000 |
| Kỳ hạn | 6 tháng | 6 tháng |
| Xác nhận | Riêng | Riêng |
| Tài khoản tiền gửi | TD-AP-A | TD-AP-B |

Nếu số dư, hạn mức và quyền đều đủ, hai yêu cầu có thể được chấp nhận. Khi đó, CASA bị ghi Nợ tổng 400 triệu và hai khoản tiền gửi được ghi Có riêng 200 triệu mỗi khoản.

Đây là ví dụ độc lập để phân biệt hai chỉ thị; không cộng 400 triệu vào hồ sơ 500 triệu ở các mục trước.

### 11.3. Quy tắc đối chiếu

Không kết luận hai yêu cầu trùng chỉ vì:

- Cùng khách hàng và tài khoản nguồn.
- Cùng số tiền hoặc cùng kỳ hạn.
- Cùng sản phẩm và ngày mở.
- Cùng tài khoản nhận lãi.
- Các yêu cầu được gửi cách nhau vài giây.

Phải kiểm tra business transaction ID, bằng chứng xác nhận riêng, mã khoản tiền gửi được tạo và bút toán nguồn. Một yêu cầu retry chỉ có một hiệu lực tài chính; hai yêu cầu độc lập có thể có hai lần ghi Nợ hợp lệ.

## 12. Hồ sơ, chứng từ và trường dữ liệu phải lưu

### 12.1. Hồ sơ mở khoản tiền gửi

Hồ sơ phải lưu:

- Mã khách hàng và thông tin định danh đã xác minh.
- Mã tài khoản nguồn và chủ tài khoản.
- Mã sản phẩm và phiên bản điều khoản.
- Business transaction ID và channel request ID.
- Tiền gốc, đồng tiền, kỳ hạn, lãi suất và cơ sở ngày.
- Ngày bắt đầu, ngày đáo hạn và phương thức trả lãi.
- Chỉ thị đáo hạn/tái tục.
- Kết quả kiểm tra số dư, hạn mức và quyền.
- Bằng chứng xác nhận của khách hàng.
- Mã khoản tiền gửi và mã bút toán.

### 12.2. Hồ sơ tính lãi

Mỗi kỳ tính lãi phải lưu:

- Mã khoản tiền gửi.
- Tiền gốc làm cơ sở.
- Lãi suất áp dụng và thời gian hiệu lực.
- Ngày bắt đầu/kết thúc kỳ.
- Số ngày tính lãi.
- Cơ sở ngày 365.
- Công thức và số tiền trước làm tròn.
- Quy tắc làm tròn và số tiền ghi nhận.
- Mã bút toán dự thu.

Nếu lãi suất thay đổi theo điều khoản hợp đồng, phải lưu từng khoảng thời gian và áp dụng đúng mức lãi suất có hiệu lực; không dùng một mức lãi cho toàn kỳ khi hợp đồng quy định khác.

### 12.3. Hồ sơ tất toán

Hồ sơ tất toán phải có:

- Mã khoản tiền gửi và mã chỉ thị tất toán.
- Ngày đến hạn hoặc căn cứ tất toán trước hạn.
- Tiền gốc còn lại.
- Lãi đã dự thu và lãi được hưởng cuối cùng.
- Khoản điều chỉnh lãi nếu có.
- Tài khoản nhận tiền.
- Phê duyệt theo quyền nếu cần.
- Bút toán tất toán và trạng thái cuối.
- Xác nhận số dư sau tất toán.

## 13. Ma trận đối chiếu hồ sơ, bút toán và số dư

| Đối tượng hồ sơ | Bằng chứng sổ/bút toán | Số dư cần khớp | Kết luận nghiệp vụ |
|---|---|---|---|
| Chỉ thị mở tiền gửi 500m | Nợ CASA 500m/Có TD 500m | CASA 200m, TD 500m | Mở khoản một lần |
| Khoản giữ khác 50m | Sổ khoản giữ | CASA available 150m sau mở | Không bị giải phóng nhầm |
| Lịch tính lãi tháng 01 | Nợ chi phí/Có lãi phải trả 2.038.356 | Lãi phải trả lũy kế 2.038.356 | Đúng 31 ngày |
| Lịch tính lãi tháng 02 | Nợ chi phí/Có lãi phải trả 1.841.096 | Lũy kế 3.879.452 | Đúng 28 ngày |
| Lịch tính lãi đến 30/06 | Sáu bút toán dự thu | Lãi phải trả 11.901.370 | Đúng 181 ngày |
| Chỉ thị đáo hạn | Nợ TD 500m, Nợ lãi phải trả 11.901.370, Có CASA 511.901.370 | TD 0, lãi phải trả 0, CASA 711.901.370 | Tất toán đủ gốc và lãi |
| Nhánh rút trước hạn | Điều chỉnh lãi về 284.932 và bút toán tất toán | TD 0, lãi phải trả 0 | Áp dụng đúng lãi suất trước hạn |
| Retry cùng mã | Một bộ bút toán mở tiền gửi | Một khoản TD 500m | Không ghi Nợ lặp |
| Hai chỉ thị độc lập | Hai bộ bút toán có mã riêng | Hai khoản TD riêng | Không gộp nhầm |

## 14. Kiểm tra đối soát cuối ngày và cuối kỳ

### 14.1. Đối soát sau mở khoản

Đối chiếu:

- Chỉ thị mở tiền gửi đã xác nhận.
- Dòng ghi Nợ CASA 500 triệu.
- Dòng ghi Có TD 500 triệu.
- Mã khoản tiền gửi TD-AP-2027000123.
- Số dư CASA và số dư khả dụng.
- Số dư tiền gốc tiền gửi.

Nếu CASA đã bị ghi Nợ nhưng khoản TD chưa được tạo, phải đưa vào danh sách lỗi ghi sổ và xử lý theo trạng thái bút toán. Không yêu cầu khách gửi thêm 500 triệu.

### 14.2. Đối soát lãi

Đối chiếu:

- Điều khoản lãi suất và cơ sở ngày.
- Số ngày từng kỳ.
- Tiền gốc làm cơ sở.
- Số lãi từng kỳ và số lũy kế.
- Bút toán Nợ chi phí/Có lãi phải trả.
- Số dư GL-INT-PAY và thông tin lãi trên sổ phụ tiền gửi.

Không cộng số lãi lũy kế của các tháng với nhau. Tổng lãi cuối kỳ bằng tổng số lãi phát sinh từng tháng sau làm tròn theo chính sách.

### 14.3. Đối soát tất toán

Đối chiếu:

- Chỉ thị đáo hạn và tài khoản nhận.
- Tiền gốc được giải phóng.
- Lãi phải trả được thanh toán.
- Bút toán Có CASA bằng tổng tiền gốc và lãi.
- Số dư TD và lãi phải trả về 0.
- Trạng thái khoản tiền gửi là đã tất toán.
- Không còn khoản giữ hoặc lệnh tất toán treo không có căn cứ.

### 14.4. Số dư kiểm soát cuối cùng

Với nhánh đáo hạn ngày 01/07/2027:

| Chỉ tiêu | Số dư cuối |
|---|---:|
| CASA kế toán | 711.901.370 |
| Khoản giữ khác | 50.000.000 |
| CASA khả dụng | 661.901.370 |
| Tiền gốc TD | 0 |
| Lãi phải trả | 0 |
| Chi phí lãi lũy kế | 11.901.370 |
| Tổng tiền gửi gốc CASA + TD | 711.901.370 |

Các số dư phải cùng phản ánh một kết quả: tiền gốc 500 triệu được chuyển từ TD về CASA, lãi 11.901.370 được trả, khoản giữ 50 triệu vẫn còn, khoản TD và lãi phải trả đã tất toán.

## 15. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý | Tác động số dư |
|---|---|---|
| KYC hết hiệu lực trước mở khoản | Từ chối hoặc yêu cầu cập nhật hồ sơ | Không ghi Nợ CASA |
| Tài khoản nguồn bị phong tỏa | Không mở nếu không có quyền giải tỏa | Không trích tiền |
| Available thấp hơn tiền gốc | Từ chối hoặc yêu cầu số tiền khác theo xác nhận mới | Không tạo khoản TD thiếu nguồn |
| Timeout sau khi đã ghi Nợ CASA | Tra cứu business transaction ID và bút toán | Không ghi Nợ lần hai |
| Retry cùng mã từ kênh khác | Trả kết quả khoản TD gốc | Một khoản tiền gửi |
| Hai mã chỉ thị riêng | Kiểm tra riêng số dư/hạn mức và xác nhận | Có thể tạo hai khoản TD |
| Sai kỳ hạn/lãi suất trên xác nhận | Dừng ghi sổ, yêu cầu xác nhận lại | Không tự sửa điều khoản |
| Lãi suất thay đổi giữa kỳ theo hợp đồng | Chia kỳ tính theo từng mức có hiệu lực | Lãi theo từng khoảng |
| Bút toán dự thu tháng bị chạy lặp | Kiểm tra kỳ và mã khoản TD | Không ghi lãi hai lần |
| Ngày đáo hạn rơi vào ngày nghỉ | Áp dụng điều khoản lịch đáo hạn/ngày giá trị | Tính ngày và lãi theo hợp đồng |
| Tài khoản nhận đáo hạn đóng | Chuyển tiền vào tài khoản chờ/ xử lý theo hợp đồng | Không đánh dấu đã trả khách |
| Khách chọn tái tục | Tạo kỳ mới theo chỉ thị và lãi suất mới được công bố | Gốc/lãi phân bổ theo lựa chọn |
| Khách tất toán trước hạn | Tính lại lãi theo điều khoản trước hạn | Điều chỉnh lãi phải trả |
| Chỉ thị tất toán bị gửi lại | Tra cứu trạng thái tất toán gốc | Không trả gốc/lãi lần hai |
| Tất toán thành công nhưng phản hồi timeout | Tra cứu mã bút toán/tất toán | Không tạo lệnh chi trả mới |
| Khoản TD đã tất toán nhưng vẫn còn số dư | Đưa vào điều tra chênh lệch | Không đóng hồ sơ |

## 16. Quyền phê duyệt và kiểm soát

### 16.1. Quyền mở tiền gửi

Tùy kênh và ngưỡng sản phẩm:

- Khách hàng cá nhân xác nhận giao dịch qua phương thức xác thực được chấp nhận.
- Nhân viên quầy chỉ lập giao dịch trong phạm vi quyền được cấp.
- Giao dịch doanh nghiệp có thể cần người lập và người duyệt riêng.
- Tăng hạn mức hoặc miễn điều kiện sản phẩm cần phê duyệt riêng.

### 16.2. Quyền điều chỉnh lãi và tất toán

Không được tùy tiện thay đổi:

- Lãi suất hợp đồng.
- Ngày bắt đầu hoặc ngày đáo hạn.
- Số tiền gốc.
- Lãi đã dự thu.
- Tài khoản nhận khi đáo hạn.
- Điều kiện rút trước hạn.

Nếu có sai lệch, phải có hồ sơ đề nghị, bằng chứng, quyết định và bút toán điều chỉnh theo thẩm quyền. Người lập không tự phê duyệt điều chỉnh của mình khi quy tắc maker-checker áp dụng.

### 16.3. Tách biệt quyết định và ghi sổ

Phê duyệt mở/tất toán không đồng nghĩa bút toán đã thành công. Trạng thái hồ sơ, trạng thái quyết định và trạng thái bút toán phải được theo dõi riêng. Nếu ghi sổ thất bại, không hiển thị khoản tiền gửi đã mở hoặc đã tất toán thành công.

## 17. Tải cao và yêu cầu độ trễ

Trong ngày trả lương, cuối tháng hoặc chiến dịch huy động vốn, nhiều khách hàng có thể mở tiền gửi đồng thời. Các yêu cầu nghiệp vụ:

- Mỗi chỉ thị mở tiền gửi có mã nghiệp vụ duy nhất.
- Retry cùng mã không tạo thêm khoản tiền gửi, khoản giữ hoặc bút toán.
- Hai chỉ thị độc lập được kiểm tra số dư khả dụng và hạn mức riêng.
- Số dư CASA phải được kiểm tra tại thời điểm dành tiền/ghi sổ, không chỉ tại thời điểm hiển thị ban đầu.
- Lãi dự thu chỉ ghi một lần cho mỗi khoản tiền gửi và kỳ tính.
- Tất toán chỉ thực hiện một lần; phản hồi timeout phải tra cứu bút toán gốc.
- Số dư CASA, TD, lãi phải trả và tài khoản chi trả phải nhất quán.
- Giao dịch chưa rõ kết quả phải có trạng thái, mã tham chiếu, tuổi tồn và chủ xử lý.

Mục tiêu tham chiếu để kiểm thử:

| Chỉ số | Mục tiêu minh họa |
|---|---:|
| Phản hồi tiếp nhận chỉ thị mở tiền gửi p95 | ≤ 1 giây |
| Phản hồi tiếp nhận p99 | ≤ 3 giây |
| Kiểm tra số dư/hạn mức p95 | ≤ 500 ms |
| Tra cứu trạng thái khoản tiền gửi p95 | ≤ 2 giây |
| Tra cứu trạng thái p99 | ≤ 5 giây |
| Phản ánh số dư sau ghi sổ thành công | ≤ 5 giây |

Đây là mục tiêu ví dụ, không phải SLA chung của mọi ngân hàng. Khi vượt SLA, hệ thống phải trả trạng thái đang xử lý/chưa rõ; không báo thành công nếu bút toán chưa được xác nhận. Tính đúng của số dư và không ghi trùng luôn là điều kiện bắt buộc.

## 18. Đề bài thực hành

### 18.1. Dữ kiện

Ngân hàng An Phát tiếp nhận yêu cầu mở tiền gửi của khách hàng CUS-AP-081:

1. Tài khoản nguồn 111-222-333 có số dư kế toán 700.000.000 VND.
2. Khoản giữ khác là 50.000.000 VND, số dư khả dụng 650.000.000 VND.
3. Khách yêu cầu mở tiền gửi 500.000.000 VND, kỳ hạn 6 tháng.
4. Lãi suất là 4,8%/năm, Actual/365, lãi đơn, trả cuối kỳ.
5. Ngày mở 01/01/2027, ngày đáo hạn 01/07/2027.
6. Chỉ thị đáo hạn chuyển cả gốc và lãi về tài khoản nguồn.
7. Không tái tục tự động và không tính phí/thuế trong bài.
8. Lãi được dự thu cuối mỗi tháng, làm tròn đến đồng VND.

### 18.2. Yêu cầu

- Xác định điều kiện hồ sơ và tài khoản nguồn cần kiểm tra.
- Lập bút toán mở khoản tiền gửi.
- Tính số dư CASA kế toán, khả dụng và tiền gốc TD sau khi mở.
- Tính lãi từng tháng và lãi lũy kế đến ngày 30/06.
- Lập bút toán dự thu lãi.
- Lập bút toán tất toán ngày 01/07.
- Tính số dư CASA kế toán/khả dụng, tiền gốc TD và lãi phải trả sau tất toán.
- Viết tiêu chí nghiệm thu từ dữ liệu hồ sơ, bút toán và số dư cuối.
- Nêu cách xử lý nếu kênh timeout sau khi ghi Nợ CASA.
- Phân biệt retry cùng mã với hai chỉ thị mở tiền gửi độc lập.

### 18.3. Nhánh ngoại lệ tự kiểm tra

Giả sử khách tất toán toàn bộ ngày 15/04/2027 và lãi suất trước hạn là 0,2%/năm cho 104 ngày thực gửi:

- Tính lãi được hưởng.
- Tính phần lãi dự thu theo 4,8% cần điều chỉnh giảm.
- Lập bút toán điều chỉnh lãi và bút toán tất toán.
- Xác định số dư khoản TD, lãi phải trả và CASA sau tất toán.

Không cộng kết quả nhánh này với số liệu tất toán đáo hạn ngày 01/07.

## 19. Hướng dẫn tự đối chiếu

### 19.1. Mở khoản tiền gửi

- CASA kế toán: 700.000.000 - 500.000.000 = 200.000.000.
- CASA khả dụng: 200.000.000 - 50.000.000 = 150.000.000.
- Tiền gốc TD: 500.000.000.
- Tổng CASA + TD: 700.000.000.

### 19.2. Tính lãi đáo hạn

- Số ngày: 181.
- Lãi toàn kỳ trước làm tròn: 11.901.369,86.
- Lãi ghi nhận: 11.901.370.
- Lãi phải trả tại 30/06: 11.901.370.

### 19.3. Tất toán đáo hạn

- Tổng tiền trả: 511.901.370.
- CASA kế toán sau tất toán: 711.901.370.
- CASA khả dụng: 661.901.370.
- Tiền gốc TD: 0.
- Lãi phải trả: 0.
- Khoản giữ khác: 50.000.000.

### 19.4. Rút trước hạn

- Lãi 0,2% cho 104 ngày: 284.932.
- Lãi đã dự thu theo 4,8%: 6.838.356.
- Điều chỉnh giảm: 6.553.424.
- Tổng trả khi tất toán trước hạn: 500.284.932.

## 20. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Dữ kiện/điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| PROF-01 | Khách hàng CUS-AP-081 có KYC còn hiệu lực | Được phép đi tiếp theo điều kiện sản phẩm |
| PROF-02 | Tài khoản nguồn thuộc đúng khách hàng | Không cho dùng tài khoản không có quyền |
| PROF-03 | Tài khoản nguồn đang hoạt động và được ghi Nợ | Đủ điều kiện kiểm tra số dư |
| PROF-04 | Tài khoản bị phong tỏa/hạn chế | Không mở tiền gửi nếu không có quyền giải tỏa |
| PROD-01 | Sản phẩm TD6M-FIXED-VND | Kỳ hạn 6 tháng, VND |
| PROD-02 | Điều khoản 4,8%/năm, Actual/365 | Lưu đúng lãi suất và cơ sở ngày |
| PROD-03 | Trả lãi cuối kỳ, không tái tục | Chỉ trả gốc/lãi về CASA theo chỉ thị |
| OPEN-01 | CASA ledger700m, hold50m | Available650m trước mở |
| OPEN-02 | Mở tiền gửi 500m | Đủ số dư khả dụng |
| OPEN-03 | Ghi sổ mở tiền gửi | Nợ CASA500m/Có TD500m |
| OPEN-04 | Sau mở | CASA ledger200m, available150m, TD principal500m |
| OPEN-05 | Tổng CASA + TD sau mở | Bằng700m, không đổi tổng tiền gửi gốc |
| OPEN-06 | Mở khoản tiền gửi thành công | Có mã TD-AP-2027000123 và tham chiếu chỉ thị |
| OPEN-07 | Bút toán mở khoản | Tổng Nợ bằng tổng Có |
| OPEN-08 | Ghi Nợ CASA thành công nhưng tạo TD thất bại | Chuyển xử lý lỗi, không báo mở thành công |
| IDEM-01 | Retry DEP-AP-20270101-001 cùng business ID | Trả trạng thái khoản gốc |
| IDEM-02 | Retry sau khi đã ghi Nợ CASA | Không ghi Nợ 500m lần hai |
| IDEM-03 | Retry sau khi đã tạo TD | Không tạo khoản TD thứ hai |
| IDEM-04 | Hai chỉ thị khác mã, mỗi lệnh200m và xác nhận riêng | Xử lý thành hai khoản riêng nếu đủ điều kiện |
| IDEM-05 | Cùng khách/tài khoản/sản phẩm/số tiền | Không tự deduplicate nếu có hai chỉ thị hợp lệ |
| INT-01 | Kỳ 01/01–01/02 | Tính31 ngày, lãi2.038.356 |
| INT-02 | Kỳ 01/02–01/03 | Tính28 ngày, lãi1.841.096 |
| INT-03 | Kỳ 01/03–01/04 | Tính31 ngày, lãi2.038.356 |
| INT-04 | Kỳ 01/04–01/05 | Tính30 ngày, lãi1.972.603 |
| INT-05 | Kỳ 01/05–01/06 | Tính31 ngày, lãi2.038.356 |
| INT-06 | Kỳ 01/06–01/07 | Tính30 ngày, lãi1.972.603 |
| INT-07 | Tổng kỳ tính | 181 ngày |
| INT-08 | Tổng lãi cuối kỳ | 11.901.370 VND |
| INT-09 | Lãi đơn, không nhập gốc | Cơ sở tính lãi luôn là500m |
| INT-10 | Lãi từng tháng | Chỉ ghi phần lãi phát sinh của kỳ |
| INT-11 | Lãi lũy kế 30/06 | 11.901.370, không cộng lũy kế nhiều lần |
| INT-12 | Bút toán dự thu | Nợ chi phí/Có lãi phải trả theo từng kỳ |
| INT-13 | Chạy lại xử lý dự thu cùng kỳ | Không ghi lãi hai lần |
| INT-14 | Lãi suất thay đổi theo hợp đồng | Chia kỳ theo từng mức có hiệu lực |
| MAT-01 | Ngày 01/07/2027 đến hạn | Khoản chuyển sang trạng thái chờ tất toán |
| MAT-02 | Chỉ thị nhận gốc/lãi về CASA | Kiểm tra đúng tài khoản nhận |
| MAT-03 | Tiền gốc đáo hạn | 500.000.000 |
| MAT-04 | Lãi phải trả đáo hạn | 11.901.370 |
| MAT-05 | Tổng tiền tất toán | 511.901.370 |
| MAT-06 | Bút toán tất toán | Nợ TD500m, Nợ lãi phải trả11.901.370, Có CASA511.901.370 |
| MAT-07 | Sau tất toán | TD principal0, lãi phải trả0 |
| MAT-08 | CASA sau tất toán | Ledger711.901.370 |
| MAT-09 | CASA available sau tất toán | 661.901.370 |
| MAT-10 | Khoản giữ khác | Vẫn50.000.000 |
| MAT-11 | Tất toán thành công | Có trạng thái cuối và mã bút toán |
| MAT-12 | Retry chỉ thị tất toán | Không trả gốc/lãi lần hai |
| EARLY-01 | Tất toán trước hạn ngày15/04 | Dùng104 ngày theo giả định |
| EARLY-02 | Lãi suất trước hạn0,2% | Lãi được hưởng284.932 |
| EARLY-03 | Lãi dự thu theo4,8% đến ngày tất toán | 6.838.356 |
| EARLY-04 | Điều chỉnh lãi trước hạn | Giảm lãi phải trả6.553.424 |
| EARLY-05 | Tất toán trước hạn | Tổng trả500.284.932 |
| EARLY-06 | Nhánh rút trước hạn | Không cộng với nhánh đáo hạn01/07 |
| EARLY-07 | Sau tất toán sớm, không có CASA movement khác | CASA ledger700.284.932, available650.284.932 |
| BAL-01 | Số dư CASA sau mở | 200m ledger, 150m available |
| BAL-02 | Số dư TD trong kỳ | Principal500m |
| BAL-03 | Lãi phải trả tại30/06 | 11.901.370 |
| BAL-04 | Số dư sau đáo hạn | CASA711.901.370, TD0, lãi payable0 |
| BAL-05 | Tổng tiền gửi gốc sau mở | 700m |
| BAL-06 | Tổng tiền gửi gốc sau tất toán | 711.901.370 CASA, không còn TD |
| GL-01 | Bút toán mở tiền gửi | Cân Nợ/Có500m |
| GL-02 | Bút toán dự thu lãi | Cân Nợ/Có theo từng tháng |
| GL-03 | Bút toán tất toán | Cân Nợ/Có511.901.370 |
| GL-04 | Bút toán điều chỉnh trước hạn | Cân Nợ/Có6.553.424 |
| GL-05 | Mã bút toán | Tham chiếu khoản TD, kỳ lãi và chỉ thị gốc |
| REC-01 | Sổ phụ CASA và GL-CASA | Khớp số dư và dòng ghi Nợ/Có |
| REC-02 | Sổ phụ TD và GL-TD | Khớp tiền gốc và trạng thái khoản |
| REC-03 | GL-INT-PAY và lịch lãi | Khớp lãi dự thu chưa thanh toán |
| REC-04 | Tất toán | TD và lãi phải trả về0 |
| REC-05 | Đối soát tổng CASA + TD | Khớp biến động gốc và lãi |
| REC-06 | Khoản giữ khác | Không bị giải phóng nhầm |
| AUTH-01 | Mở khoản tiền gửi | Có xác nhận đúng chủ thể và quyền |
| AUTH-02 | Điều chỉnh lãi/tất toán trước hạn | Có hồ sơ và phê duyệt theo thẩm quyền |
| AUTH-03 | Người lập và người duyệt | Tuân thủ maker-checker khi áp dụng |
| AUTH-04 | Thay đổi tài khoản nhận đáo hạn | Có xác nhận và kiểm soát quyền |
| AUD-01 | Hồ sơ mở khoản | Truy vết được khách hàng, sản phẩm, chỉ thị và bút toán |
| AUD-02 | Lịch tính lãi | Lưu ngày, số ngày, lãi suất, công thức và làm tròn |
| AUD-03 | Hồ sơ tất toán | Liên kết khoản TD, chỉ thị, quyết định và voucher |
| AUD-04 | Điều chỉnh lãi | Lưu lý do, người duyệt, giá trị trước/sau |
| PERF-01 | Mở nhiều khoản cùng lúc | Không sử dụng trùng số dư khả dụng |
| PERF-02 | Retry trong tải cao | Một business ID có một hiệu lực tài chính |
| PERF-03 | Phản hồi mở tiền gửi | Đạt SLA p95/p99 đã thống nhất |
| PERF-04 | Cập nhật số dư sau posting | Phản ánh trong SLA đã thống nhất |
| PERF-05 | Timeout khi tất toán | Tra cứu mã bút toán trước khi gửi lại |
| PERF-06 | Giao dịch chưa rõ kết quả | Có trạng thái, tuổi tồn và người xử lý |

## 21. Kết luận mẫu hồ sơ

Hồ sơ CUS-AP-081 đủ điều kiện mở khoản tiền gửi 500 triệu VND từ tài khoản 111-222-333. Tài khoản nguồn có số dư kế toán 700 triệu, khoản giữ khác 50 triệu và số dư khả dụng 650 triệu. Sau khi ghi Nợ 500 triệu để mở khoản TD-AP-2027000123, CASA còn 200 triệu kế toán và 150 triệu khả dụng; tiền gốc TD là 500 triệu. Tổng tiền gửi gốc của khách hàng vẫn là 700 triệu.

Khoản tiền gửi có kỳ hạn 6 tháng, lãi suất 4,8%/năm, Actual/365, lãi đơn, trả cuối kỳ. Từ 01/01 đến 01/07 có 181 ngày. Lãi phải trả là 11.901.370 VND sau làm tròn. Sáu kỳ dự thu được ghi Nợ chi phí lãi và Có lãi phải trả, tổng lũy kế đến 30/06 là 11.901.370 VND.

Ngày đáo hạn, ngân hàng ghi Nợ tiền gửi có kỳ hạn 500 triệu, Nợ lãi phải trả 11.901.370 và Có CASA 511.901.370. Sau tất toán, tiền gốc TD và lãi phải trả về 0; CASA kế toán là 711.901.370, khoản giữ khác vẫn 50 triệu và CASA khả dụng là 661.901.370.

Nếu khách tất toán trước hạn ngày 15/04 theo lãi suất 0,2%/năm cho 104 ngày, lãi được hưởng là 284.932 VND. Ngân hàng phải điều chỉnh giảm phần lãi dự thu 6.553.424 trước khi trả 500.284.932 VND. Nhánh này là phương án thay thế cho tất toán đáo hạn.

Một lần gửi lại DEP-AP-20270101-001 chỉ tạo một khoản tiền gửi và một lần ghi Nợ CASA. Hai yêu cầu khác mã, được xác nhận riêng có thể tạo hai khoản tiền gửi độc lập nếu đủ số dư, hạn mức và quyền. Hồ sơ chỉ được nghiệm thu khi sổ phụ CASA, sổ phụ TD, GL tiền gốc, GL lãi phải trả, bút toán tất toán và số dư cuối kỳ cùng chứng minh một kết quả nhất quán.

## 22. Những điểm cần nhớ

- Hồ sơ khách hàng, tài khoản nguồn và điều khoản sản phẩm là căn cứ mở tiền gửi.
- Chuyển tiền từ CASA sang TD làm giảm một nghĩa vụ tiền gửi và tăng nghĩa vụ tiền gửi khác; tổng tiền gửi gốc không đổi tại thời điểm mở.
- Số dư kế toán và số dư khả dụng khác nhau khi có khoản giữ/phong tỏa.
- Tiền gốc, lãi dự thu và lãi đã trả phải được theo dõi riêng.
- Lãi phải được tính đúng số ngày, lãi suất, cơ sở ngày và quy tắc làm tròn.
- Sản phẩm lãi đơn không nhập lãi vào gốc nếu hợp đồng không quy định.
- Khi đáo hạn, bút toán phải tất toán cả tiền gốc và lãi phải trả.
- Rút trước hạn phải tính lại lãi theo đúng điều khoản và điều chỉnh phần dự thu chênh lệch.
- Retry cùng mã chỉ có một hiệu lực tài chính; hai chỉ thị độc lập có mã và xác nhận riêng có thể tạo hai khoản tiền gửi.
- Timeout sau ghi sổ phải tra cứu mã giao dịch/bút toán trước khi gửi lại.
- Tiêu chí nghiệm thu phải nối hồ sơ, chỉ thị, bút toán, số dư CASA, số dư TD, lãi phải trả và số dư cuối kỳ.
- Không đánh dấu tất toán thành công khi bút toán chưa ghi sổ hoặc tài khoản nhận chưa được cập nhật.
