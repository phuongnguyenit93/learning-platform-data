# Thực hành đối chiếu số dư trước khóa ngày và đầu ngày tiếp theo

Đối chiếu cuối ngày ngân hàng phải chứng minh được số dư cuối ngày được hình thành từ số dư đầu ngày và các giao dịch đã ghi sổ hợp lệ. Khi mở ngày nghiệp vụ tiếp theo, số dư đầu ngày phải nối đúng với số dư cuối ngày trước đó; các khoản giữ chỗ, phong tỏa, giao dịch đang chờ và giao dịch chưa rõ kết quả phải được chuyển tiếp theo đúng trạng thái.

Một giao dịch được tiếp nhận hoặc phê duyệt trước khi khóa ngày chưa chắc đã làm thay đổi số dư sổ cái. Lệnh chỉ giữ chỗ làm giảm số dư khả dụng theo chính sách, còn bút toán ghi Nợ/Ghi Có chỉ phát sinh khi đạt mốc ghi sổ của sản phẩm. Ngược lại, giao dịch đã ghi sổ nhưng phản hồi thanh toán bị timeout vẫn phải được tính vào số dư một lần; không được gửi lại rồi ghi Nợ lần hai.

Bài thực hành này sử dụng một tài khoản thanh toán doanh nghiệp VND qua hai ngày nghiệp vụ liên tiếp. Tình huống có giao dịch nhận tiền, chuyển nội bộ, thu phí, thu nợ, chuyển liên ngân hàng, khoản giữ chỗ qua ngày, thông điệp retry và một khoản nhận tiền UNKNOWN. Mục tiêu là tính lại số dư sổ cái, số dư khả dụng, hạn mức, đối chiếu sổ phụ với GL và xác định cách mở ngày kế tiếp.

Các số tiền, giờ cut-off, tên khách hàng và quy tắc dưới đây là giả định để thực hành. Khi áp dụng vào ngân hàng thực tế, phải dùng hợp đồng sản phẩm, lịch thanh toán, sơ đồ tài khoản kế toán và chính sách khóa ngày đã được phê duyệt.

## 1. Phạm vi và quy ước của bài thực hành

### 1.1. Tài khoản được đối chiếu

Công ty An Bình có tài khoản thanh toán VND tại Ngân hàng X. Bài tập chỉ tính số dư tài khoản này; số dư các tài khoản đối ứng khác được dùng để kiểm tra bút toán kép và clearing.

| Thuộc tính | Giá trị giả định |
|---|---:|
| Chủ tài khoản | Công ty An Bình |
| Tài khoản | 001-889900 |
| Đồng tiền | VND |
| Ngày nghiệp vụ D0 | 30/12/2026 |
| Ngày nghiệp vụ D1 | 31/12/2026 |
| Số dư sổ cái đầu D0 | 500.000.000 |
| Khoản phong tỏa/giữ chỗ tồn tại đầu D0 | 40.000.000 |
| Số dư khả dụng đầu D0 | 460.000.000 |
| Hạn mức chuyển liên ngân hàng D0 | 250.000.000 |
| Hạn mức chuyển liên ngân hàng D1 | 250.000.000 |
| Cut-off chuyển liên ngân hàng VND | 16:00 giờ Việt Nam |
| Mốc xác định phiên D0 | Lệnh phải được phê duyệt đủ cấp trước 16:00 |

Khoản giữ chỗ 40 triệu đã tồn tại từ trước D0 và vẫn còn hiệu lực đến 09:00 D1. Khoản này làm giảm số dư khả dụng, nhưng không làm giảm số dư sổ cái.

### 1.2. Quy tắc nghiệp vụ được giả định

Để có một kết quả duy nhất, bài tập áp dụng các quy tắc sau:

- Số dư sổ cái thay đổi khi giao dịch được ghi sổ.
- Reservation/hold làm giảm số dư khả dụng nhưng không tự tạo bút toán tiền gửi.
- Lệnh chuyển liên ngân hàng phải hoàn tất phê duyệt trước cut-off mới được gửi trong phiên D0.
- Lệnh được phê duyệt sau cut-off được gán ngày xử lý D1. Nếu chính sách yêu cầu, ngân hàng giữ tiền và giữ hạn mức của ngày xử lý dự kiến.
- TX-301 được gán D1 và giữ 60 triệu tiền cùng hạn mức chuyển liên ngân hàng D1 ngay khi được duyệt.
- Hạn mức 250 triệu trong bài là hạn mức chuyển liên ngân hàng; giao dịch chuyển nội bộ INT-001 dùng hạn mức riêng và không được tính vào hạn mức này.
- Khi TX-301 thực thi, reservation 60 triệu được chuyển thành ghi Nợ; không được tính giữ chỗ và ghi Nợ như hai lần giảm khả dụng.
- Hạn mức chuyển liên ngân hàng tính theo ngày nghiệp vụ. Reservation của lệnh đã gán D1 được tính vào hạn mức D1; khi ghi sổ chỉ chuyển từ “đang giữ” sang “đã sử dụng”, không tiêu thụ thêm lần nữa.
- Lệnh retry phải giữ Transaction ID gốc. Message ID/attempt mới không tạo giao dịch tiền mới.
- Hai Transaction ID khác nhau có chỉ thị thanh toán độc lập là hai giao dịch riêng, kể cả cùng tài khoản nguồn, người hưởng và số tiền.
- Giao dịch nhận tiền có ngày giá trị D0 nhưng chỉ được xác minh và ghi sổ D1 có thể được hạch toán ngày ghi sổ D1, ngày giá trị D0 nếu chính sách kế toán và sản phẩm cho phép. Không tự mở lại ngày D0.
- Phí và khoản thu nợ được ghi sổ theo đúng cấu phần, không gộp toàn bộ vào dư nợ gốc.

### 1.3. Các khái niệm phải giữ riêng

| Khái niệm | Ý nghĩa trong bài |
|---|---|
| Số dư sổ cái | Số dư tài khoản đã ghi sổ |
| Số dư khả dụng | Số tiền có thể sử dụng sau khi trừ hold/reservation và hạn chế |
| Hold 40 triệu | Khoản giữ chỗ tồn tại từ đầu D0, được giải phóng lúc 09:00 D1 |
| Reservation TX-301 60 triệu | Khoản giữ cho lệnh đã duyệt, chờ thực hiện D1 |
| Hạn mức ngày | Giới hạn chuyển tiền theo ngày nghiệp vụ |
| Transaction ID | Định danh giao dịch nghiệp vụ gốc |
| Message ID/Attempt | Định danh từng lần truyền thông điệp |
| Journal ID | Định danh bút toán ghi sổ |
| Value Date | Ngày giá trị dùng theo điều khoản sản phẩm |
| Posting Date | Ngày bút toán được ghi vào sổ |

## 2. Đề bài: dữ liệu giao dịch trong hai ngày

### 2.1. Các giao dịch được ghi sổ trong D0

| STT | Thời điểm | Mã giao dịch | Nội dung | Số tiền | Trạng thái cuối D0 |
|---:|---|---|---|---:|---|
| 1 | 09:15 | IN-001 | Nhận tiền chuyển đến đã xác nhận | +80.000.000 | POSTED |
| 2 | 10:30 | INT-001 | Chuyển nội bộ cho Công ty Bình Minh | -120.000.000 | POSTED |
| 3 | 13:45 | FEE-001 | Thu phí quản lý tài khoản theo biểu phí | -22.000 | POSTED |
| 4 | 14:20 | LOAN-001 | Thu nợ tự động: gốc 42 triệu, lãi 7 triệu, phí 1 triệu | -50.000.000 | POSTED |
| 5 | 15:10 | TX-201 | Chuyển liên ngân hàng cho Nhà cung cấp A | -20.000.000 | POSTED, phản hồi mạng timeout |

TX-201 đã được ghi Nợ tài khoản An Bình trong D0 và đã tạo khoản phải trả clearing. Phản hồi cuối từ mạng thanh toán chưa đến trước EOD, vì vậy trạng thái kết quả thanh toán được đánh dấu UNKNOWN. Không được loại TX-201 khỏi số dư chỉ vì chưa có phản hồi.

### 2.2. Lệnh được phê duyệt sau cut-off

Lúc 15:50 D0, An Bình tạo lệnh chuyển liên ngân hàng TX-301 trị giá 60.000.000 VND cho Nhà cung cấp B. Người duyệt cuối cùng hoàn tất phê duyệt lúc 16:10, sau cut-off 16:00.

Theo quy tắc giả định:
- TX-301 được gán ngày xử lý D1.
- Ngân hàng giữ chỗ 60 triệu để bảo đảm khả năng thực hiện.
- 60 triệu không bị ghi Nợ tài khoản trong D0.
- Reservation được mang sang D1.
- Hạn mức D1 được giữ 60 triệu.
- Trạng thái tại EOD D0 là APPROVED/EXECUTION_PENDING, chưa phải POSTED hoặc SETTLED.

### 2.3. Giao dịch nhận tiền chưa rõ kết quả

Lúc 16:40 D0, ngân hàng nhận thông điệp báo có 15.000.000 VND, tham chiếu IN-009. Kênh phản hồi timeout sau khi gửi thông điệp. Tại thời điểm EOD:
- Chưa xác định được thông điệp đã tạo Journal ID hay chưa.
- Chưa có bằng chứng trong sổ phụ tài khoản An Bình rằng tiền đã được ghi Có.
- Giao dịch được đưa vào danh sách UNKNOWN.
- Không được ghi Có thêm một lần chỉ để thử lại thông điệp.

Sáng D1, sao kê hệ thống thanh toán/Nostro xác nhận khoản 15 triệu đã quyết toán trong D0. Tra cứu sổ phụ và GL cho thấy chưa có Journal ID ghi Có vào tài khoản An Bình. Theo giả định của bài tập, ngân hàng được phép ghi sổ D1 với ngày giá trị D0 sau khi hoàn tất kiểm tra và phê duyệt điều chỉnh ngày giá trị.

### 2.4. Các sự kiện trong D1

| Thời điểm | Mã/sự kiện | Nội dung | Số tiền | Kết quả |
|---|---|---|---:|---|
| 08:30 | RECON-TX-201 | Mạng thanh toán xác nhận TX-201 đã quyết toán | 20.000.000 | Đối soát giao dịch gốc |
| 09:00 | HOLD-REL-001 | Hết hiệu lực khoản giữ chỗ tồn tại đầu D0 | 40.000.000 | Giải phóng hold |
| 09:10 | RETRY-TX-201 | Nhận lại thông điệp TX-201 với Message ID mới | 20.000.000 | Retry cùng Transaction ID |
| 10:00 | TX-301 | Thực hiện lệnh đã được duyệt sau cut-off D0 | -60.000.000 | POSTED |
| 10:20 | SETTLE-TX-301 | Nhận xác nhận quyết toán TX-301 | 60.000.000 | Tất toán clearing |
| 11:00 | TX-202 | Lệnh độc lập chuyển 20 triệu cho cùng Nhà cung cấp A | -20.000.000 | POSTED |
| 11:30 | IN-009 | Ghi Có khoản nhận tiền 15 triệu sau khi đối soát | +15.000.000 | POSTED D1, Value Date D0 |

TX-202 có Transaction ID riêng, chỉ thị thanh toán riêng và xác nhận trừ tiền riêng. Dù số tiền và người hưởng giống TX-201, TX-202 là một giao dịch độc lập.

### 2.5. Yêu cầu người học giải quyết

1. Tính số dư sổ cái và số dư khả dụng cuối D0.
2. Xác định số tiền chuyển đã sử dụng và còn lại của hạn mức D0.
3. Xác định reservation và hạn mức D1 mang sang từ TX-301.
4. Tính số dư đầu D1 và giải thích vì sao phải nối với số dư cuối D0.
5. Tính tác động của việc giải phóng hold 40 triệu đến số dư sổ cái và số dư khả dụng.
6. Xác định TX-301 làm thay đổi số dư khả dụng thế nào khi reservation chuyển thành ghi Nợ.
7. Xác định retry TX-201 có tạo thêm bút toán hoặc tiêu thụ hạn mức D1 không.
8. Phân biệt TX-202 với retry TX-201.
9. Xác định cách ghi sổ IN-009 sau khi xác nhận tiền đã quyết toán nhưng chưa có Journal ID.
10. Tính số dư sổ cái và số dư khả dụng cuối D1.
11. Xác định số dư GL, sổ phụ, clearing và Nostro cần đối chiếu.
12. Xác định các giao dịch nào được giữ ở UNKNOWN và điều kiện để đóng trạng thái này.

## 3. Cách lập bảng đối chiếu số dư

### 3.1. Bảng số dư tài khoản

Mỗi dòng cần thể hiện tối thiểu:
- Số dư trước giao dịch.
- Transaction ID.
- Ngày giao dịch/ngày nghiệp vụ.
- Ngày ghi sổ.
- Ngày giá trị.
- Số tiền Nợ/Có.
- Số dư sau giao dịch.
- Reservation/hold đang còn hiệu lực.
- Số dư khả dụng sau giao dịch.
- Journal ID hoặc trạng thái chưa có Journal ID.

Không cộng giao dịch pending chưa ghi sổ vào số dư sổ cái. Không bỏ qua giao dịch đã ghi sổ chỉ vì thông điệp phản hồi timeout.

### 3.2. Công thức kiểm tra số dư sổ cái

Theo góc nhìn tài khoản tiền gửi khách hàng:

\[
\text{Số dư cuối ngày}
=
\text{Số dư đầu ngày}
+
\text{Tổng ghi Có đã ghi sổ}
-
\text{Tổng ghi Nợ đã ghi sổ}
\]

Công thức này không cộng reservation hoặc hold chưa ghi sổ. Nếu có bút toán điều chỉnh cuối ngày, phải liệt kê riêng và liên kết với giao dịch gốc.

### 3.3. Công thức số dư khả dụng

Với các giả định đơn giản của bài tập:

\[
\text{Khả dụng}
=
\text{Số dư sổ cái}
-
\text{Hold còn hiệu lực}
-
\text{Reservation còn hiệu lực}
\]

Không trừ lại một khoản đã được chuyển từ reservation sang ghi Nợ. Không cộng khoản nhận tiền UNKNOWN vào khả dụng trước khi tiền được ghi Có và đáp ứng điều kiện sử dụng.

### 3.4. Công thức hạn mức ngày

Theo giả định reservation của lệnh đã gán D1 được tính vào hạn mức D1:

\[
\text{Hạn mức còn lại}
=
\text{Hạn mức ngày}
-
\text{Hạn mức đã sử dụng}
-
\text{Hạn mức đang giữ}
\]

Khi TX-301 thực thi, 60 triệu chuyển từ hạn mức đang giữ sang hạn mức đã sử dụng. Tổng mức chiếm dụng vẫn là 60 triệu, không tăng thành 120 triệu.

## 4. Lời giải: khóa ngày D0

### 4.1. Tính số dư sổ cái cuối D0

Số dư đầu D0 là 500.000.000 VND. Các khoản đã ghi sổ:

| Mã | Nội dung | Ghi Có | Ghi Nợ | Số dư sau giao dịch |
|---|---|---:|---:|---:|
| OPEN-D0 | Số dư đầu ngày | | | 500.000.000 |
| IN-001 | Nhận tiền chuyển đến | 80.000.000 | | 580.000.000 |
| INT-001 | Chuyển nội bộ | | 120.000.000 | 460.000.000 |
| FEE-001 | Thu phí tài khoản | | 22.000 | 459.978.000 |
| LOAN-001 | Thu nợ tự động | | 50.000.000 | 409.978.000 |
| TX-201 | Chuyển liên ngân hàng đã ghi Nợ | | 20.000.000 | 389.978.000 |
| TX-301 | Chỉ giữ chỗ, chưa ghi sổ | 0 | 0 | 389.978.000 |
| IN-009 | UNKNOWN, chưa có Journal ID ghi Có | 0 | 0 | 389.978.000 |
| CLOSE-D0 | **Số dư sổ cái cuối D0** | | | **389.978.000** |

Phép tính:

\[
500.000.000 + 80.000.000
- 120.000.000
- 22.000
- 50.000.000
- 20.000.000
= 389.978.000
\]

TX-301 không làm giảm số dư sổ cái trong D0 vì chỉ mới được giữ chỗ. IN-009 chưa được xác minh đã ghi Có nên chưa được cộng vào số dư.

TX-201 phải được tính vào số dư vì bút toán ghi Nợ đã có Journal ID. Trạng thái UNKNOWN ở chặng thanh toán không làm bút toán ghi Nợ biến mất.

### 4.2. Tính số dư khả dụng cuối D0

Các khoản làm giảm khả dụng:
- Hold tồn tại đầu ngày: 40.000.000 VND.
- Reservation TX-301: 60.000.000 VND.

Do đó:

\[
389.978.000 - 40.000.000 - 60.000.000
= 289.978.000\ \text{VND}
\]

Không có khoản giữ chỗ nào khác trong giả định của bài tập.

Số dư sổ cái cuối D0 là 389.978.000 VND; số dư khả dụng cuối D0 là 289.978.000 VND. Không được báo cáo số dư sổ cái là 289.978.000 vì đó là số dư sau khi trừ các khoản giữ chỗ.

### 4.3. Đối chiếu hạn mức D0

Hạn mức chuyển liên ngân hàng D0 là 250.000.000 VND. TX-201 được thực hiện trong D0 và sử dụng 20 triệu. TX-301 được gán D1 vì phê duyệt cuối sau cut-off, nên không tiêu thụ hạn mức D0 theo giả định. Giao dịch INT-001 là chuyển nội bộ và dùng hạn mức riêng.

| Chỉ tiêu D0 | Số tiền |
|---|---:|
| Hạn mức được cấp | 250.000.000 |
| Đã sử dụng: TX-201 | 20.000.000 |
| Đang giữ cho lệnh D0 | 0 |
| Còn khả dụng | **230.000.000** |

Không tính retry TX-201 vào hạn mức thêm lần nữa. Không tính TX-301 vào hạn mức D0 khi hồ sơ đã được gán ngày xử lý D1.

### 4.4. Bút toán D0

Các bút toán dưới đây là bút toán khái niệm. Tài khoản GL thực tế phải theo sơ đồ tài khoản của Ngân hàng X.

**IN-001 – nhận tiền 80 triệu**

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Nostro/clearing phải thu | 80.000.000 | |
| Tiền gửi phải trả Công ty An Bình | | 80.000.000 |

**INT-001 – chuyển nội bộ 120 triệu**

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả Công ty An Bình | 120.000.000 | |
| Tiền gửi phải trả Công ty Bình Minh | | 120.000.000 |

**FEE-001 – thu phí 22.000 VND**

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả Công ty An Bình | 22.000 | |
| Thu nhập phí dịch vụ | | 22.000 |

**LOAN-001 – thu nợ 50 triệu**

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả Công ty An Bình | 50.000.000 | |
| Dư nợ gốc khoản vay | | 42.000.000 |
| Lãi phải thu | | 7.000.000 |
| Phí phải thu | | 1.000.000 |

Không ghi toàn bộ 50 triệu vào giảm dư nợ gốc. Dư nợ gốc giảm 42 triệu; khoản lãi và phí phải thu được tất toán theo cấu phần.

**TX-201 – chuyển liên ngân hàng 20 triệu**

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả Công ty An Bình | 20.000.000 | |
| Phải trả thanh toán liên ngân hàng/clearing | | 20.000.000 |

TX-201 có Journal ID ghi Nợ tiền gửi và Journal ID/chi tiết clearing tương ứng. Phản hồi mạng timeout không cho phép tạo bút toán ghi Nợ thứ hai.

**TX-301 – giữ chỗ 60 triệu**

Trong mô hình reservation ngoài GL của bài tập, chưa có bút toán Nợ/Có tiền gửi. Hệ thống quản lý hold ghi nhận:
- Transaction ID: TX-301.
- Reservation ID riêng.
- Số tiền: 60.000.000 VND.
- Ngày xử lý dự kiến: D1.
- Hạn mức D1 đang giữ: 60.000.000 VND.
- Trạng thái: ACTIVE.

**IN-009 – UNKNOWN 15 triệu**

Chưa ghi Có tài khoản An Bình trong D0 vì chưa xác minh được Journal ID và trạng thái ghi sổ. Khoản này nằm trong danh sách đối soát chưa rõ. Khi sao kê Nostro/clearing xác nhận, ngân hàng phải kiểm tra liệu bút toán đã tồn tại hay chưa trước khi ghi nhận.

### 4.5. Trạng thái cuối D0

| Mã | Trạng thái cuối ngày | Số dư tài khoản An Bình | Reservation/clearing |
|---|---|---:|---|
| IN-001 | POSTED | Đã cộng 80 triệu | Đã đối chiếu |
| INT-001 | POSTED | Đã trừ 120 triệu | Chuyển nội bộ hoàn tất |
| FEE-001 | POSTED | Đã trừ 22.000 | Phí có căn cứ |
| LOAN-001 | POSTED | Đã trừ 50 triệu | Phân bổ gốc/lãi/phí |
| TX-201 | UNKNOWN ở chặng mạng, POSTED ở sổ phụ | Đã trừ 20 triệu | Clearing phải trả đang chờ xác nhận |
| TX-301 | EXECUTION_PENDING | Chưa trừ sổ cái | Giữ chỗ 60 triệu |
| IN-009 | UNKNOWN | Chưa cộng sổ phụ | Chờ xác nhận clearing/Nostro |

Cần thể hiện riêng trạng thái sổ phụ và trạng thái thanh toán. TX-201 có thể đã POSTED trên tài khoản khách hàng nhưng vẫn UNKNOWN đối với kết quả thanh toán liên ngân hàng.

## 5. Mở ngày nghiệp vụ D1

### 5.1. Kiểm tra số dư đầu ngày

Theo quy tắc chuyển ngày, số dư sổ cái đầu D1 phải bằng số dư sổ cái cuối D0:

\[
\text{Opening Ledger D1}
=
\text{Closing Ledger D0}
=
389.978.000\ \text{VND}
\]

Không cộng TX-301 vào số dư đầu D1 vì TX-301 vẫn chỉ là reservation tại thời điểm mở ngày. Không cộng IN-009 trước khi xác minh và ghi sổ.

### 5.2. Kiểm tra số dư khả dụng đầu D1

Hai khoản giữ chỗ còn hiệu lực lúc mở ngày:
- Hold cũ: 40 triệu.
- Reservation TX-301: 60 triệu.

\[
389.978.000 - 40.000.000 - 60.000.000
= 289.978.000\ \text{VND}
\]

Số dư khả dụng đầu D1 bằng số dư khả dụng cuối D0 nếu chưa có sự kiện giải phóng hoặc thay đổi hạn chế tại thời điểm chuyển ngày.

### 5.3. Kiểm tra hạn mức D1

Hạn mức D1 được reset theo ngày nghiệp vụ D1, không theo giờ thiết bị khách hàng. Theo giả định, TX-301 đã giữ 60 triệu hạn mức D1.

| Chỉ tiêu D1 khi mở ngày | Số tiền |
|---|---:|
| Hạn mức D1 | 250.000.000 |
| Đang giữ cho TX-301 | 60.000.000 |
| Đã sử dụng khác | 0 |
| Còn khả dụng | **190.000.000** |

Hạn mức D0 còn 230 triệu không được cộng sang D1 nếu sản phẩm quy định reset hàng ngày. TX-201 thuộc D0 và retry của nó trong D1 không được tiêu thụ hạn mức D1.

### 5.4. Kiểm tra danh sách giao dịch chuyển tiếp

Trước khi mở xử lý D1, ngân hàng phải có danh sách:
- TX-201: đã ghi Nợ D0, clearing đang chờ xác nhận.
- TX-301: đã phê duyệt, reservation 60 triệu, chờ thực hiện D1.
- IN-009: UNKNOWN, chưa ghi Có tài khoản khách hàng.
- Hold 40 triệu: còn hiệu lực đến 09:00 D1.

Mỗi mục cần giữ Transaction ID, Journal ID nếu có, Reservation ID, số tiền, đồng tiền, ngày giá trị, trạng thái và người phụ trách.

## 6. Lời giải: các sự kiện trong D1

### 6.1. 09:00 – giải phóng hold 40 triệu

Hold-REL-001 kết thúc hiệu lực. Hệ thống giải phóng đúng khoản giữ chỗ 40 triệu.

Tác động:
- Số dư sổ cái: không đổi, vẫn 389.978.000 VND.
- Hold đang hoạt động giảm từ 40 triệu về 0.
- Reservation TX-301 vẫn còn 60 triệu.
- Số dư khả dụng tăng từ 289.978.000 lên 329.978.000 VND.
- Hạn mức chuyển liên ngân hàng D1: không đổi.
- Không tạo bút toán ghi Có tiền gửi chỉ vì giải phóng hold.

### 6.2. 09:10 – nhận retry TX-201

Thông điệp mới có Message ID mới nhưng cùng Transaction ID TX-201. Tra cứu cho thấy:
- TX-201 đã ghi Nợ 20 triệu trong D0.
- Journal ID gốc tồn tại.
- Clearing reference gốc tồn tại.
- Mạng thanh toán xác nhận giao dịch đã quyết toán.

Kết quả:
- Không ghi Nợ tài khoản An Bình lần hai.
- Không tạo Journal ID ghi Nợ mới.
- Không tạo reservation mới.
- Không tiêu thụ hạn mức D1.
- Cập nhật trạng thái thanh toán của TX-201 từ UNKNOWN sang SETTLED/COMPLETED.
- Tất toán khoản clearing phải trả gốc theo xác nhận settlement.

Bút toán quyết toán clearing khái niệm:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng/clearing | 20.000.000 | |
| Nostro/tiền tại ngân hàng trung ương | | 20.000.000 |

Bút toán này tất toán nghĩa vụ thanh toán đã phát sinh từ TX-201. Nó không làm giảm thêm tiền gửi khách hàng.

### 6.3. 10:00 – thực hiện TX-301

TX-301 có reservation 60 triệu và hạn mức D1 đã được giữ. Khi thực thi:
- Ghi Nợ tiền gửi An Bình 60 triệu.
- Ghi Có phải trả thanh toán/clearing 60 triệu.
- Chuyển reservation 60 triệu từ ACTIVE sang CONSUMED/RELEASED_FOR_POSTING.
- Chuyển hạn mức 60 triệu từ “đang giữ” sang “đã sử dụng”.
- Không trừ thêm 60 triệu khả dụng ngoài khoản reservation đã giữ.

Sau khi ghi Nợ:
- Số dư sổ cái: 389.978.000 - 60.000.000 = 329.978.000 VND.
- Hold cũ đã được giải phóng.
- Reservation TX-301 không còn ở trạng thái giữ.
- Số dư khả dụng: 329.978.000 VND.

Trước khi TX-301 thực thi, khả dụng sau khi giải phóng hold là 329.978.000 VND. Sau khi thực thi, sổ cái giảm 60 triệu nhưng reservation 60 triệu cũng được tiêu thụ. Vì vậy, số dư khả dụng không giảm thêm một lần nữa.

### 6.4. 10:20 – quyết toán TX-301

Khi có xác nhận settlement, tất toán khoản phải trả clearing:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng/clearing | 60.000.000 | |
| Nostro/tiền tại ngân hàng trung ương | | 60.000.000 |

Số dư tiền gửi An Bình không đổi do bút toán clearing này. Giao dịch chuyển trạng thái từ đã ghi sổ/chờ quyết toán sang đã quyết toán theo bằng chứng đối tác.

### 6.5. 11:00 – thực hiện TX-202 độc lập 20 triệu

TX-202 có Transaction ID khác TX-201 và chỉ thị riêng. Cùng số tiền và cùng người hưởng không làm hai lệnh trở thành retry.

Tác động:
- Ghi Nợ tiền gửi An Bình 20 triệu.
- Ghi Có khoản phải trả clearing 20 triệu.
- Tạo Journal ID và tham chiếu thanh toán riêng.
- Tiêu thụ 20 triệu hạn mức D1.
- Số dư sổ cái giảm từ 329.978.000 xuống 309.978.000 VND.
- Số dư khả dụng giảm tương ứng xuống 309.978.000 VND.
- Không thay đổi trạng thái hoặc bút toán gốc TX-201.

Nếu TX-202 chưa có xác nhận settlement tại EOD, khoản phải trả clearing 20 triệu tiếp tục mở và phải có tuổi khoản/người phụ trách.

### 6.6. 11:30 – ghi Có IN-009 sau đối soát

Sao kê hệ thống thanh toán/Nostro xác nhận IN-009 đã quyết toán 15 triệu trong D0. Tra cứu:
- Không có Journal ID ghi Có IN-009.
- Không có dòng ghi Có trong sổ phụ An Bình.
- Không có bút toán tương ứng trong GL.
- Tham chiếu thanh toán và tài khoản đích khớp hồ sơ An Bình.

Theo giả định, ngân hàng được phép ghi sổ D1 với ngày giá trị D0. Bút toán:

| Tài khoản khái niệm | Nợ | Có |
|---|---:|---:|
| Nostro/clearing phải thu | 15.000.000 | |
| Tiền gửi phải trả Công ty An Bình | | 15.000.000 |

Tác động:
- Số dư sổ cái tăng từ 309.978.000 lên 324.978.000 VND.
- Số dư khả dụng tăng tương ứng nếu không có hạn chế khác.
- Posting Date là D1.
- Value Date là D0 theo quyết định được phê duyệt.
- Trạng thái IN-009 chuyển từ UNKNOWN sang POSTED/RECONCILED.
- Lưu lý do ghi sổ muộn và tham chiếu xác nhận settlement.

Nếu tra cứu phát hiện Journal ID đã tồn tại, không tạo bút toán trên; chỉ đối chiếu và cập nhật trạng thái. Nếu settlement chưa được xác nhận hoặc tài khoản đích chưa khớp, giữ UNKNOWN và tiếp tục tra soát.

### 6.7. Bảng biến động số dư D1

| Sự kiện | Ghi Có | Ghi Nợ | Số dư sổ cái | Hold/reservation còn lại | Khả dụng |
|---|---:|---:|---:|---:|---:|
| Mở D1 | | | 389.978.000 | 100.000.000 | 289.978.000 |
| Giải phóng hold 40 triệu | | | 389.978.000 | 60.000.000 | 329.978.000 |
| Retry TX-201 | 0 | 0 | 389.978.000 | 60.000.000 | 329.978.000 |
| Ghi Nợ TX-301 | | 60.000.000 | 329.978.000 | 0 | 329.978.000 |
| Quyết toán TX-301 | 0 | 0 | 329.978.000 | 0 | 329.978.000 |
| Ghi Nợ TX-202 | | 20.000.000 | 309.978.000 | 0 | 309.978.000 |
| Ghi Có IN-009 | 15.000.000 | | 324.978.000 | 0 | 324.978.000 |
| **Cuối D1** | | | **324.978.000** | **0** | **324.978.000** |

Bảng này giả định không có hold/phong tỏa khác và không có khoản ghi Nợ chờ mới tại cuối D1.

### 6.8. Đối chiếu hạn mức D1

| Chỉ tiêu | Số tiền |
|---|---:|
| Hạn mức D1 | 250.000.000 |
| TX-301 đã giữ rồi chuyển sang đã sử dụng | 60.000.000 |
| TX-202 độc lập đã sử dụng | 20.000.000 |
| Retry TX-201 | 0 |
| Hạn mức còn khả dụng | **170.000.000** |

TX-301 không bị tính hai lần khi chuyển từ reservation sang ghi sổ. TX-201 không dùng hạn mức D1 vì là giao dịch gốc đã xử lý trong D0. TX-202 dùng hạn mức D1 vì là giao dịch độc lập mới.

## 7. Đối chiếu sổ phụ, GL và clearing

### 7.1. Đối chiếu sổ phụ tài khoản An Bình

Sổ phụ của An Bình phải khớp phép tính:

| Chỉ tiêu | D0 | D1 |
|---|---:|---:|
| Số dư đầu ngày | 500.000.000 | 389.978.000 |
| Tổng ghi Có đã ghi sổ | 80.000.000 | 15.000.000 |
| Tổng ghi Nợ đã ghi sổ | 190.022.000 | 80.000.000 |
| Số dư cuối ngày | **389.978.000** | **324.978.000** |

D0 ghi Nợ 190.022.000 gồm:
- Chuyển nội bộ: 120.000.000.
- Phí: 22.000.
- Thu nợ: 50.000.000.
- TX-201: 20.000.000.

D1 ghi Nợ 80.000.000 gồm:
- TX-301: 60.000.000.
- TX-202: 20.000.000.

D1 ghi Có 15.000.000 là IN-009. Retry TX-201 và các sự kiện giải phóng hold/quyết toán clearing không tạo biến động mới trên sổ phụ tài khoản An Bình.

### 7.2. Đối chiếu GL kiểm soát tiền gửi

GL kiểm soát tiền gửi khách hàng là số tổng hợp của ngân hàng. Số dư 324.978.000 VND của An Bình là số dư sổ phụ một khách hàng; không được mặc định đó là toàn bộ số dư tài khoản GL kiểm soát tiền gửi của ngân hàng.

Đối chiếu phải thực hiện theo cùng:
- Đồng tiền.
- Phạm vi tài khoản.
- Ngày ghi sổ.
- Trạng thái bút toán.
- Chi nhánh/đơn vị hạch toán nếu có phân đoạn.
- Quy tắc loại trừ bút toán treo hoặc tài khoản chờ.

Tổng số dư các sổ phụ tiền gửi thuộc phạm vi phải khớp tài khoản GL kiểm soát tiền gửi tương ứng sau khi xử lý các khoản chênh lệch hợp lệ. Mỗi Journal ID của giao dịch An Bình phải cân bằng giữa tài khoản Nợ và Có.

### 7.3. Đối chiếu clearing/Nostro

| Giao dịch | Bút toán trên tài khoản khách hàng | Trạng thái clearing cần đối chiếu |
|---|---|---|
| IN-001 | Ghi Có 80 triệu D0 | Nostro/clearing nhận 80 triệu |
| TX-201 | Ghi Nợ 20 triệu D0 | Phải trả clearing 20 triệu; D1 xác nhận settlement và tất toán |
| TX-301 | Ghi Nợ 60 triệu D1 | Phải trả clearing 60 triệu; D1 xác nhận settlement và tất toán |
| TX-202 | Ghi Nợ 20 triệu D1 | Phải trả clearing 20 triệu; nếu chưa settle thì tiếp tục theo dõi |
| IN-009 | Ghi Có 15 triệu D1, Value Date D0 | Nostro/clearing xác nhận tiền đến 15 triệu, khớp tham chiếu gốc |

Không đối chiếu bằng tổng số tiền đơn thuần. Phải đối chiếu theo Transaction ID, End-to-End Reference, Journal ID, số tiền, đồng tiền, tài khoản nguồn/đích, ngày giá trị và trạng thái settlement.

### 7.4. Đối chiếu khoản vay LOAN-001

Khoản thu nợ 50 triệu trong D0 phải được phân bổ:
- Dư nợ gốc giảm 42 triệu.
- Lãi phải thu giảm 7 triệu.
- Phí phải thu giảm 1 triệu.

Số tiền ghi Nợ trên tài khoản tiền gửi là 50 triệu. Tổng các cấu phần ghi Có đối ứng cũng là 50 triệu. Nếu bảng dư nợ chỉ giảm gốc 50 triệu, khoản vay và tài khoản phải thu lãi/phí sẽ sai dù tài khoản tiền gửi có thể khớp.

### 7.5. Đối chiếu reservation và khả dụng

| Reservation/hold | Đầu D0 | Cuối D0 | Đầu D1 | Cuối D1 |
|---|---:|---:|---:|---:|
| Hold cũ | 40.000.000 | 40.000.000 | 40.000.000 | 0 |
| TX-301 | 0 | 60.000.000 | 60.000.000 | 0 |
| Tổng | 40.000.000 | 100.000.000 | 100.000.000 | 0 |

Cần xác nhận:
- Hold 40 triệu có đúng chủ thể, căn cứ và ngày hết hiệu lực.
- TX-301 chỉ có một reservation ID đang hoạt động.
- Khi TX-301 ghi Nợ, reservation được tiêu thụ đúng một lần.
- Không có hold cũ còn treo sau khi đã giải phóng.
- Không có reservation TX-301 thứ hai do retry hoặc batch chạy lại.

## 8. Xử lý các giao dịch UNKNOWN và retry

### 8.1. TX-201: đã ghi Nợ, phản hồi timeout

Dữ kiện xác nhận:
- Sổ phụ có giao dịch ghi Nợ 20 triệu.
- Có Journal ID.
- Clearing payable tồn tại.
- Mạng thanh toán xác nhận đã quyết toán trong D1.

Hành động đúng:
1. Tra cứu Transaction ID TX-201.
2. Xác nhận Journal ID gốc và clearing reference.
3. Đối chiếu xác nhận settlement.
4. Tất toán clearing payable.
5. Cập nhật trạng thái thanh toán TX-201.
6. Không ghi Nợ khách hàng lần nữa.
7. Lưu Message ID mới như một attempt retry.

### 8.2. IN-009: tiền đến nhưng chưa rõ đã ghi Có

Tại D0, chưa có Journal ID và chưa có bằng chứng sổ phụ ghi Có. Đến D1, sao kê đối tác xác nhận tiền đã quyết toán. Hành động:
1. Tra cứu Transaction ID/tham chiếu IN-009.
2. Tìm Journal ID trong GL và sổ phụ.
3. Đối chiếu sao kê Nostro/clearing.
4. Xác minh tài khoản đích và đồng tiền.
5. Nếu đã có Journal ID, không ghi Có lại; chỉ cập nhật đối soát.
6. Nếu chưa có Journal ID và tiền đã quyết toán, xin/áp dụng phê duyệt ghi sổ muộn theo chính sách.
7. Ghi Có tài khoản khách hàng đúng một lần, lưu Posting Date D1 và Value Date D0 theo giả định.
8. Đóng UNKNOWN sau khi sổ phụ, GL và clearing cùng khớp.

Nếu thiếu một trong các bằng chứng cần thiết, giữ UNKNOWN. Không tạo một lệnh nhận tiền mới để thử lại.

### 8.3. TX-201 retry và TX-202 độc lập

| Thuộc tính | TX-201 retry | TX-202 độc lập |
|---|---|---|
| Transaction ID | TX-201 | TX-202 |
| Message ID | Mới ở lần gửi lại | Mã thông điệp của lệnh mới |
| Chỉ thị khách hàng | Cùng lệnh gốc | Chỉ thị riêng |
| Số tiền | 20 triệu | 20 triệu |
| Người hưởng | Nhà cung cấp A | Nhà cung cấp A |
| Journal ID ghi Nợ | Dùng Journal ID gốc | Journal ID mới |
| Tác động số dư | 0 bổ sung | Giảm 20 triệu |
| Tác động hạn mức D1 | 0 | Sử dụng 20 triệu |
| Cách xử lý | Tra cứu và trả kết quả gốc | Xử lý như giao dịch mới |

Hai lệnh giống nhau về số tiền và người hưởng vẫn là hai giao dịch nếu có hai Transaction ID và hai chỉ thị độc lập. Một lệnh có nhiều attempt vẫn chỉ là một giao dịch tiền.

## 9. Các sai lệch thường gặp khi khóa ngày

| Sai lệch | Hệ quả | Cách xử lý |
|---|---|---|
| Cộng TX-301 vào số dư sổ cái D0 khi mới reserve | Số dư bị giảm sớm | Để reservation ở lớp khả dụng, chờ mốc ghi sổ |
| Không trừ reservation TX-301 khỏi khả dụng D0 | Khách hàng có thể chi vượt | Trừ reservation đúng một lần |
| Ghi Nợ TX-301 rồi vẫn giữ reservation 60 triệu | Giảm khả dụng hai lần | Chuyển reservation sang consumed khi ghi sổ |
| Giải phóng hold 40 triệu bằng bút toán Có tiền gửi | Tăng số dư sổ cái sai | Chỉ giải phóng hold, không tạo tiền mới |
| Bỏ TX-201 khỏi số dư vì timeout | Số dư sổ phụ sai | Nếu Journal ID tồn tại, giữ bút toán và tra cứu settlement |
| Ghi Nợ TX-201 lần hai khi retry | Trừ tiền khách hàng hai lần | Dùng Transaction ID gốc và Journal ID |
| Gộp TX-202 với TX-201 vì cùng số tiền/người hưởng | Bỏ sót lệnh hợp lệ | Xử lý riêng hai Transaction ID |
| Cộng IN-009 vào D0 trước khi có bằng chứng | Tăng số dư chưa có căn cứ | Giữ UNKNOWN, chờ clearing/Nostro |
| Ghi Có IN-009 hai lần sau khi tìm thấy sao kê | Tăng tiền gửi trùng | Kiểm tra Journal ID trước khi post |
| Ghi IN-009 D1 nhưng bỏ ngày giá trị D0 | Tính lãi có thể sai | Lưu Posting Date và Value Date riêng theo phê duyệt |
| Coi số dư khả dụng là số dư sổ cái | Báo cáo sai trạng thái tiền | Báo cáo hai loại số dư riêng |
| Cộng hạn mức D0 chưa dùng sang D1 khi chính sách reset | Vượt hạn mức ngày | Reset theo ngày nghiệp vụ |
| TX-301 bị tính hạn mức D1 lúc reserve và lần nữa khi post | Hạn mức khả dụng giảm hai lần | Chuyển từ reserved sang used |
| Chỉ đối chiếu tổng tiền, không đối chiếu mã giao dịch | Bỏ sót retry hoặc gộp nhầm lệnh | Đối chiếu theo ID, Journal ID, reference và trạng thái |
| Dùng số dư một khách hàng để so với toàn bộ GL control | Báo sai lệch giả | So tổng các sổ phụ trong cùng phạm vi với GL control |
| Đóng UNKNOWN khi chỉ có thông báo gửi đi | Kết luận sai giao dịch | Cần bằng chứng settlement và trạng thái ghi sổ |
| Mở D1 bằng số dư khả dụng thay cho số dư sổ cái | Sai số dư đầu ngày | Mở ledger từ closing ledger; tính available riêng |
| Không mang reservation qua ngày | Khách hàng chi vượt | Chuyển tiếp reservation còn hiệu lực |
| Mang hold đã hết hạn sang ngày mới | Giữ tiền quá thời hạn | Chạy quy tắc expiry và ghi nhận giải phóng |
| Sửa trực tiếp số dư để cân bằng | Mất dấu vết kiểm toán | Tạo bút toán điều chỉnh có căn cứ và tham chiếu |

## 10. Đóng ngày D0 và mở ngày D1

### 10.1. Trước khi khóa ngày

Ngân hàng cần chốt:
- Giao dịch đã POSTED và Journal ID hợp lệ.
- Reservation đang hoạt động.
- Hold/phong tỏa và ngày hết hiệu lực.
- Giao dịch đã gửi mạng nhưng chưa có kết quả.
- Giao dịch nhận tiền UNKNOWN.
- Bút toán clearing/Nostro chưa tất toán.
- Các khoản thu nợ và phí đã phân bổ đúng cấu phần.
- Các giao dịch có ngày giá trị khác ngày ghi sổ.

Không cần giả vờ mọi giao dịch đều hoàn tất mới được khóa ngày. Các giao dịch còn mở phải được liệt kê trong danh sách chuyển tiếp, có số tiền, trạng thái, người xử lý và hạn đối soát.

### 10.2. Snapshot cuối D0

Snapshot cuối ngày cần lưu:
- Ledger balance: 389.978.000 VND.
- Active hold: 40.000.000 VND.
- Active reservation TX-301: 60.000.000 VND.
- Available balance: 289.978.000 VND.
- D0 transfer limit used: 20.000.000 VND.
- D0 transfer limit remaining: 230.000.000 VND.
- TX-201: đã ghi Nợ, clearing UNKNOWN.
- TX-301: approved, assigned D1, reservation active.
- IN-009: incoming UNKNOWN, chưa ghi Có.
- Loan allocation LOAN-001: principal 42 triệu, interest 7 triệu, fee 1 triệu.

Snapshot phải có thời điểm chốt, ngày nghiệp vụ, đồng tiền, nguồn số dư và phiên bản lịch.

### 10.3. Mở ngày D1

Khi mở D1:
1. Đối chiếu số dư đầu D1 với số dư cuối D0.
2. Nạp hạn mức ngày D1.
3. Mang reservation TX-301 và hold còn hiệu lực sang D1.
4. Giữ nguyên trạng thái UNKNOWN của TX-201 và IN-009 cho đến khi tra cứu.
5. Không tạo lại các lệnh pending.
6. Xác định cut-off và phiên thanh toán D1.
7. Ghi nhận các sự kiện giải phóng hold, thực thi TX-301 và giao dịch mới theo thứ tự thời gian.
8. Lưu ngày ghi sổ và ngày giá trị riêng cho IN-009.

### 10.4. Late posting và ngày giá trị trước đó

Một giao dịch có thể được xác nhận vào D1 nhưng có ngày giá trị D0. Việc ghi sổ muộn phải:
- Có bằng chứng tiền đã quyết toán.
- Xác nhận chưa có Journal ID.
- Có căn cứ cho ngày giá trị D0.
- Có phê duyệt điều chỉnh nếu chính sách yêu cầu.
- Ghi Posting Date thực tế là D1.
- Ghi Value Date D0.
- Tính lại lãi hoặc các chỉ tiêu bị ảnh hưởng theo chính sách.
- Giữ lịch sử giao dịch và lý do ghi sổ muộn.

Không tự mở lại ngày D0 hoặc sửa snapshot cuối ngày nếu chưa có quyền và quy trình mở lại kỳ. Nếu ngân hàng cho phép reopen, phải có phê duyệt, phiên bản snapshot và báo cáo điều chỉnh trước/sau.

## 11. Yêu cầu khi tải cao và gần giờ khóa ngày

### 11.1. Độ trễ cần đo

Theo dõi riêng:
- Thời gian tiếp nhận lệnh trước cut-off.
- Thời gian xác thực và phê duyệt cuối.
- Thời gian tạo reservation.
- Thời gian ghi sổ sổ phụ.
- Thời gian ghi sổ GL.
- Thời gian gửi thanh toán.
- Thời gian nhận xác nhận settlement.
- Thời gian giải phóng hold.
- Thời gian xử lý UNKNOWN.
- Thời gian hoàn tất EOD và tạo snapshot D1.

Báo cáo throughput, tỷ lệ timeout, tỷ lệ pending/UNKNOWN, tuổi khoản clearing, tỷ lệ mismatch và p95/p99 theo kênh/sản phẩm/đồng tiền. SLA cần quy định mốc bắt đầu và kết thúc cụ thể; không chỉ đo thời gian phản hồi giao diện.

### 11.2. Tính đúng của số dư khi nhiều lệnh đến đồng thời

Nếu tài khoản có 100 triệu khả dụng và hai lệnh độc lập mỗi lệnh 70 triệu đến gần cut-off, ngân hàng phải kiểm tra tổng reservation/ghi Nợ theo cùng tài khoản. Không thể chấp nhận cả hai chỉ vì chúng nằm ở hai phiên xử lý khác nhau nếu không có hạn mức thấu chi hoặc ngoại lệ hợp lệ.

Mỗi lệnh độc lập phải có kết quả riêng. Một lệnh có thể được chấp nhận và lệnh còn lại bị từ chối/chờ theo quy tắc. Nếu cùng một Transaction ID được gửi lại, attempt mới phải trả trạng thái của lệnh gốc.

### 11.3. Không để batch EOD ghi trùng

Batch chốt ngày có thể được chạy lại sau timeout hoặc sự cố. Mỗi dòng giao dịch phải gắn với Transaction ID gốc và trạng thái ghi sổ. Chạy lại EOD không được:
- Ghi Nợ/Có lại giao dịch đã POSTED.
- Tạo thêm Journal ID cho cùng giao dịch.
- Giải phóng reservation đã giải phóng.
- Tính lãi hoặc thu phí hai lần.
- Tạo thêm kỳ thu nợ.
- Gộp hai Transaction ID độc lập thành một.

### 11.4. Không đánh đổi số dư đúng để đạt giờ khóa sổ

Nếu một giao dịch chưa rõ kết quả, đưa vào hàng đợi UNKNOWN với số tiền và người phụ trách. Không tạo bút toán cân bằng giả, không xóa giao dịch và không tự giải phóng hold. EOD phải thể hiện rõ số dư đã ghi sổ, số dư khả dụng, reservation và khoản chờ đối soát.

### 11.5. Tiêu chí hiệu năng và độ chính xác

SLA minh họa cần được ngân hàng xác định theo sản phẩm:
- p95/p99 tiếp nhận và kiểm tra lệnh.
- p95/p99 ghi sổ sổ phụ/GL.
- Thời gian hoàn tất snapshot cuối ngày.
- Thời gian xác minh giao dịch UNKNOWN.
- Tỷ lệ giao dịch có Journal ID nhưng thiếu dòng đối ứng.
- Tỷ lệ chênh lệch số dư GL/sổ phụ.
- Tỷ lệ reservation treo quá SLA.

Mục tiêu độ trễ không thay thế yêu cầu mọi giao dịch phải được ghi nhận đúng một lần và số dư phải đối chiếu được.

## 12. Hồ sơ kiểm toán cần lưu

| Nhóm dữ liệu | Trường thông tin tối thiểu |
|---|---|
| Tài khoản | Account ID, Customer ID, đồng tiền, trạng thái |
| Ngày nghiệp vụ | Business Date, ngày giao dịch, Posting Date, Value Date |
| Số dư | Opening Ledger, Closing Ledger, Available Balance |
| Giao dịch | Transaction ID, loại giao dịch, số tiền, đồng tiền |
| Thông điệp | Message ID, attempt, thời điểm gửi/nhận, mã phản hồi |
| Bút toán | Journal ID, tài khoản Nợ/Có, số tiền, ngày ghi sổ |
| Clearing | Clearing Reference, End-to-End Reference, trạng thái settlement |
| Reservation | Reservation ID, số tiền, thời điểm tạo, expiry, release/consume |
| Hạn mức | Hạn mức ngày, số đã dùng, số đang giữ, số còn lại |
| Khoản vay | Loan ID, principal, interest, fee và thứ tự phân bổ |
| UNKNOWN | Lý do, tuổi khoản, bằng chứng đang thiếu, người xử lý |
| Đối soát | Nguồn đối chiếu, chênh lệch, kết quả, người xác nhận |
| Điều chỉnh | Lý do late posting, Value Date, Posting Date, phê duyệt |
| EOD | Snapshot ID, thời điểm khóa, phiên bản lịch, trạng thái hoàn tất |

Không xóa bản ghi gốc hoặc thay đổi số dư trực tiếp. Điều chỉnh phải có Journal ID, lý do, phê duyệt và tham chiếu giao dịch liên quan.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-EOD-01 | Mở D0 với số dư sổ cái 500 triệu | Sổ phụ hiển thị đúng số dư đầu ngày |
| BANK-EOD-02 | Tài khoản có hold 40 triệu | Số dư khả dụng giảm 40 triệu, số dư sổ cái không đổi |
| BANK-EOD-03 | Nhận IN-001 80 triệu đã xác nhận | Ghi Có sổ phụ đúng một lần |
| BANK-EOD-04 | Chuyển nội bộ INT-001 120 triệu | Ghi Nợ An Bình và ghi Có đúng tài khoản người nhận |
| BANK-EOD-05 | Thu FEE-001 22.000 | Có căn cứ biểu phí và bút toán phí đúng |
| BANK-EOD-06 | Thu nợ LOAN-001 50 triệu | Phân bổ 42 triệu gốc, 7 triệu lãi, 1 triệu phí |
| BANK-EOD-07 | TX-201 đã ghi Nợ nhưng phản hồi timeout | Số dư vẫn giảm một lần và clearing được theo dõi |
| BANK-EOD-08 | TX-301 được duyệt sau cut-off | Gán ngày xử lý D1 theo quy tắc |
| BANK-EOD-09 | TX-301 được giữ 60 triệu | Khả dụng giảm 60 triệu; ledger không đổi |
| BANK-EOD-10 | TX-301 gán D1 | Hạn mức D1 được giữ 60 triệu theo giả định |
| BANK-EOD-11 | IN-009 nhận thông điệp timeout | Giữ UNKNOWN khi chưa rõ đã ghi Có |
| BANK-EOD-12 | Tính số dư cuối D0 | Kết quả là 389.978.000 VND |
| BANK-EOD-13 | Tính khả dụng cuối D0 | Kết quả là 289.978.000 VND |
| BANK-EOD-14 | Tính hạn mức còn lại D0 | Kết quả là 230.000.000 VND |
| BANK-EOD-15 | Đóng ngày D0 có TX-201 UNKNOWN | Giao dịch được đưa vào danh sách chuyển tiếp |
| BANK-EOD-16 | Đóng ngày D0 có TX-301 pending | Reservation và ngày xử lý D1 được bảo toàn |
| BANK-EOD-17 | Mở D1 | Opening ledger bằng Closing ledger D0 |
| BANK-EOD-18 | Mở D1 khi reservation còn hiệu lực | Tính khả dụng sau khi trừ đúng các hold/reservation |
| BANK-EOD-19 | Reset hạn mức D1 | Dùng hạn mức D1 và quy tắc ngày nghiệp vụ |
| BANK-EOD-20 | Giải phóng hold 40 triệu | Khả dụng tăng 40 triệu; ledger không đổi |
| BANK-EOD-21 | Giải phóng hold được gửi retry | Chỉ giải phóng một lần |
| BANK-EOD-22 | Retry TX-201 có Message ID mới | Tra cứu Transaction ID gốc và không ghi Nợ lần hai |
| BANK-EOD-23 | TX-201 được xác nhận settlement | Tất toán clearing payable gốc |
| BANK-EOD-24 | Quyết toán TX-201 | Không làm giảm thêm tiền gửi khách hàng |
| BANK-EOD-25 | TX-301 chuyển từ reservation sang POSTED | Ledger giảm 60 triệu; reservation được tiêu thụ |
| BANK-EOD-26 | TX-301 đã POSTED | Không tiếp tục trừ reservation 60 triệu khỏi khả dụng |
| BANK-EOD-27 | TX-301 được settlement | Tất toán clearing theo xác nhận đối tác |
| BANK-EOD-28 | TX-202 có Transaction ID riêng | Ghi nhận như giao dịch độc lập |
| BANK-EOD-29 | TX-202 cùng số tiền/người hưởng TX-201 | Không tự loại bỏ hoặc gộp với TX-201 |
| BANK-EOD-30 | Retry TX-201 trong D1 | Không tiêu thụ hạn mức D1 |
| BANK-EOD-31 | TX-202 trong D1 | Tiêu thụ 20 triệu hạn mức D1 |
| BANK-EOD-32 | TX-301 đã giữ hạn mức D1 rồi được post | Chuyển reserved sang used, không tính hai lần |
| BANK-EOD-33 | Đối soát xác nhận IN-009 settled nhưng chưa có Journal ID | Có thể ghi sổ một lần theo quy trình late posting |
| BANK-EOD-34 | IN-009 đã có Journal ID | Không tạo bút toán ghi Có mới |
| BANK-EOD-35 | IN-009 chưa xác nhận settlement | Giữ UNKNOWN, không ghi Có |
| BANK-EOD-36 | IN-009 ghi sổ D1, Value Date D0 | Lưu riêng hai ngày và phê duyệt điều chỉnh |
| BANK-EOD-37 | Tính số dư cuối D1 | Kết quả là 324.978.000 VND |
| BANK-EOD-38 | Tính khả dụng cuối D1 | Kết quả là 324.978.000 VND khi không còn hold |
| BANK-EOD-39 | Tính hạn mức còn lại D1 | Kết quả là 170.000.000 VND |
| BANK-EOD-40 | Đối chiếu sổ phụ An Bình | Opening + posted credits - posted debits khớp closing |
| BANK-EOD-41 | Đối chiếu GL control tiền gửi | Tổng sổ phụ cùng phạm vi khớp GL control |
| BANK-EOD-42 | Đối chiếu từng Journal ID | Tổng Nợ bằng tổng Có |
| BANK-EOD-43 | Đối chiếu clearing TX-201 | Khớp Transaction ID, số tiền và settlement reference |
| BANK-EOD-44 | Đối chiếu clearing TX-202 | Theo dõi khoản phải trả riêng nếu chưa settlement |
| BANK-EOD-45 | Đối chiếu Nostro IN-009 | Khớp số tiền, đồng tiền, ngày giá trị và tham chiếu |
| BANK-EOD-46 | Đối chiếu khoản vay LOAN-001 | Gốc/lãi/phí giảm đúng từng cấu phần |
| BANK-EOD-47 | Đối chiếu hold và reservation cuối D1 | Không còn khoản đã giải phóng/đã tiêu thụ ở trạng thái active |
| BANK-EOD-48 | EOD chạy lại sau timeout | Không ghi sổ, thu phí hoặc giải phóng reservation lần hai |
| BANK-EOD-49 | Hai giao dịch độc lập cùng trừ tài khoản | Ghi nhận riêng và kiểm tra khả dụng tổng hợp |
| BANK-EOD-50 | Giao dịch UNKNOWN qua ngày | Có Transaction ID, tuổi khoản, người xử lý và bằng chứng đối soát |
| BANK-EOD-51 | Dữ liệu opening D1 không khớp closing D0 | Không tự tạo bút toán cân bằng; lập chênh lệch điều tra |
| BANK-EOD-52 | Late posting có Value Date trước Posting Date | Có căn cứ, phê duyệt và xử lý lãi theo chính sách |
| BANK-EOD-53 | Giao dịch có ngày giá trị khác ngày ghi sổ | Báo cáo và tính lãi theo đúng ngày tương ứng |
| BANK-EOD-54 | Hold hết hạn lúc chuyển ngày | Giải phóng theo expiry; không giữ vô thời hạn |
| BANK-EOD-55 | Lệnh pending được chuyển sang D1 | Giữ Transaction ID, trạng thái và reservation gốc |
| BANK-EOD-56 | Hạn mức ngày D0 chưa dùng | Không tự cộng sang D1 nếu chính sách reset hàng ngày |
| BANK-EOD-57 | Tải cao gần cut-off | Không bỏ sót lệnh hợp lệ hoặc nhận trùng cùng Transaction ID |
| BANK-EOD-58 | Tải cao khi retry đồng thời | Chỉ một bút toán tiền và một lần tiêu thụ hạn mức có hiệu lực |
| BANK-EOD-59 | EOD dưới tải cao | p95/p99 đạt SLA đã thống nhất, snapshot đầy đủ |
| BANK-EOD-60 | Tra cứu giao dịch qua D0 và D1 | Tái dựng được số dư, Journal ID, reservation, clearing, Value Date và kết quả cuối |

## 14. Kết quả đối chiếu cuối cùng

Theo các giả định của bài tập:

| Chỉ tiêu | Cuối D0 | Đầu D1 | Cuối D1 |
|---|---:|---:|---:|
| Số dư sổ cái | 389.978.000 | 389.978.000 | 324.978.000 |
| Hold cũ | 40.000.000 | 40.000.000 | 0 |
| Reservation TX-301 | 60.000.000 | 60.000.000 | 0 |
| Số dư khả dụng | 289.978.000 | 289.978.000 | 324.978.000 |
| Hạn mức chuyển liên ngân hàng còn lại | 230.000.000 | 190.000.000 | 170.000.000 |

Hạn mức đầu D1 còn 190 triệu vì TX-301 đã giữ 60 triệu của hạn mức 250 triệu. Cuối D1 còn 170 triệu sau khi TX-202 sử dụng thêm 20 triệu. TX-201 retry không dùng hạn mức D1.

Số dư cuối D0 và đầu D1 đều là 389.978.000 VND. Việc giải phóng hold không làm thay đổi số dư sổ cái. TX-301 chỉ làm giảm sổ cái khi thực hiện D1; reservation được tiêu thụ cùng thời điểm. TX-202 là lệnh độc lập nên ghi Nợ thêm 20 triệu. IN-009 được ghi Có một lần sau khi đối chiếu xác nhận settlement, với ngày ghi sổ D1 và ngày giá trị D0 theo giả định.

Đối chiếu hoàn tất khi sổ phụ tài khoản An Bình, GL control trong cùng phạm vi, clearing/Nostro, trạng thái giao dịch, reservation và hạn mức đều giải thích được cùng một chuỗi sự kiện. Giao dịch chưa rõ kết quả phải giữ UNKNOWN cho đến khi có bằng chứng; retry cùng Transaction ID không tạo thêm bút toán, còn hai Transaction ID độc lập phải được ghi nhận đầy đủ.
