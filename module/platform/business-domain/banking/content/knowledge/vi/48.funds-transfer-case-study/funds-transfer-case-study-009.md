# Phân loại khoản chưa rõ kết quả qua thời điểm khóa ngày

Trong nghiệp vụ chuyển tiền, thời điểm khóa ngày không làm cho mọi giao dịch đang mở tự động thành công hoặc thất bại. Một lệnh có thể đã ghi Nợ khách hàng nhưng còn chờ quyết toán; một lệnh khác có thể đã được giữ tiền nhưng chưa xác định bút toán đã được ghi hay chưa; một khoản tiền đến có thể đã về ngân hàng nhưng chưa đủ thông tin để ghi Có người hưởng. Nếu phân loại sai tại thời điểm khóa ngày, ngân hàng có thể ghi Nợ hai lần, giải phóng tiền đang thực sự được chuyển, ghi Có sai người hưởng hoặc làm sai số dư đầu ngày tiếp theo.

Bài thực hành này yêu cầu theo dõi một tài khoản doanh nghiệp qua hai ngày nghiệp vụ D0 và D1. Người học phải phân biệt trạng thái tiếp nhận, phê duyệt, reservation, posting, settlement và suspense; xác định bằng chứng nào đủ để kết luận; tính số dư sổ cái, số dư khả dụng, hạn mức đã dùng/còn lại và nghĩa vụ clearing; đồng thời giải thích cách xử lý late posting và ngày giá trị.

Các quy tắc cut-off và late posting trong bài là giả định của ngân hàng X để luyện tập. Trong thực tế, Business Date, Posting Date, Value Date, thời gian grace period và quyền mở lại ngày phải theo lịch nghiệp vụ, chính sách kế toán và phê duyệt của từng ngân hàng.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:
- Phân loại một giao dịch tại snapshot khóa ngày theo trạng thái thực tế và bằng chứng sẵn có.
- Phân biệt POSTED nhưng chưa SETTLED với UNKNOWN ở bước posting.
- Phân biệt retry cùng Transaction ID với một lệnh độc lập có Transaction ID khác.
- Xác định reservation nào phải tiếp tục giữ qua ngày và reservation nào được chuyển thành bút toán.
- Xử lý một bút toán được xác nhận ghi muộn sau thời điểm cut-off.
- Phân biệt tiền đến đã vào clearing nhưng chưa xác định người hưởng với tiền đã ghi Có tài khoản khách hàng.
- Tính lại số dư D0 khi có late posting theo chính sách được phê duyệt.
- Xác định khoản clearing payable, suspense và reservation còn tồn khi mở D1.
- Giải thích tác động của Posting Date và Value Date khác nhau.
- Đưa ra tiêu chí nghiệm thu cho việc tra soát, ghi sổ và chuyển tiếp nghĩa vụ qua ngày.

## 2. Quy ước và chính sách của ngân hàng X

### 2.1. Lịch nghiệp vụ

- Đồng tiền tài khoản: VND.
- Múi giờ: Asia/Ho_Chi_Minh.
- Cut-off D0: 17:00.
- Grace period cho hàng đợi đã được tiếp nhận, phê duyệt và giữ chỗ trước cut-off: đến 17:15.
- Giao dịch đủ điều kiện trong grace period có thể giữ Business Date D0 dù Posting Date là D1.
- Việc ghi muộn phải có Journal ID, thời điểm commit, mã lý do, phê duyệt và phiên bản snapshot điều chỉnh.
- Giao dịch mới được tiếp nhận sau 17:00, chưa đủ điều kiện trong D0, được gán Business Date D1.
- Cuối D0 có snapshot provisional; sau khi tra soát late posting, ngân hàng tạo snapshot final có version và audit trail. Không sửa âm thầm bản snapshot đã công bố.

### 2.2. Số dư và hạn mức

Tài khoản doanh nghiệp AC-900 có:
- Số dư sổ cái đầu D0: 300.000.000 VND.
- Một khoản hold cũ: 20.000.000 VND, hết hiệu lực lúc 08:00 D1.
- Không có biến động nào khác ngoài các giao dịch trong bài.
- Hạn mức chuyển liên ngân hàng D0: 200.000.000 VND.
- Hạn mức chuyển liên ngân hàng D1: 150.000.000 VND.
- Hạn mức được tính theo Business Date.
- Khoản đã POSTED tiêu thụ hạn mức đã dùng; reservation hợp lệ chưa POSTED vẫn chiếm hạn mức còn lại.
- Retry cùng Transaction ID không tiêu thụ hạn mức lần thứ hai.
- Hai Transaction ID độc lập tiêu thụ hạn mức riêng.

Với mục đích bài tập, số dư khả dụng được tính:

\[
\text{Available}
=
\text{Ledger}
-
\text{Active Holds}
-
\text{Active Reservations}
\]

Không có thấu chi hoặc hạn chế khác trong tình huống.

### 2.3. Bằng chứng được dùng để phân loại

Một giao dịch chỉ được xác nhận POSTED khi tìm thấy bút toán trong sổ phụ có Journal ID và kiểm tra được kết quả ghi sổ. Một thông báo đã nhận lệnh, một Message ID, một phản hồi timeout hoặc việc người dùng không nhìn thấy lỗi không đủ để kết luận đã ghi sổ.

Một giao dịch chỉ được xác nhận SETTLED khi có bằng chứng quyết toán từ clearing/đối tác và đối chiếu được reference, số tiền, đồng tiền, ngày giá trị. Trạng thái SENT hoặc ACK nhận thông điệp chưa đồng nghĩa đã quyết toán.

## 3. Đề bài: hồ sơ giao dịch D0 và D1

### 3.1. Tài khoản và số dư đầu kỳ

| Trường | Giá trị |
|---|---:|
| Account ID | AC-900 |
| Loại tài khoản | Tài khoản thanh toán doanh nghiệp |
| Currency | VND |
| Opening Ledger D0 | 300.000.000 |
| Hold cũ | 20.000.000 |
| Thời điểm hết hold cũ | 08:00 D1 |
| Limit D0 | 200.000.000 |
| Limit D1 | 150.000.000 |
| Cut-off D0 | 17:00 |

### 3.2. Các lệnh chuyển đi

| Transaction ID | Số tiền | Thời điểm và dữ kiện | Trạng thái nhìn thấy tại cut-off |
|---|---:|---|---|
| TX-101 | 30.000.000 | D0 16:40 được duyệt; 16:42 POSTED; 16:45 gửi clearing | POSTED, chờ settlement |
| TX-102 | 20.000.000 | D0 16:45 được duyệt; 16:46 POSTED; 16:55 đối tác xác nhận settlement; ứng dụng timeout sau posting và gửi lại hai lần | POSTED, SETTLED; có ba attempt cùng một Transaction ID |
| TX-103 | 20.000.000 | D0 16:53 được lập với Transaction ID riêng; cùng người hưởng và cùng số tiền TX-102; 16:56 POSTED; 16:59 SETTLED | POSTED, SETTLED; lệnh độc lập |
| TX-104 | 50.000.000 | D0 16:55 được duyệt và giữ reservation; 16:58 gửi yêu cầu posting; 16:59 timeout; snapshot 17:00 chưa tìm thấy Journal ID, chưa thấy debit trong sổ phụ và chưa có xác nhận gửi ra đối tác | UNKNOWN ở bước posting; reservation vẫn active |
| TX-105 | 40.000.000 | D0 17:05 mới được gửi và duyệt; lịch xử lý D1 08:00; chưa tạo reservation trong D0 | Được gán Business Date D1 |

TX-102 được gửi tổng cộng ba attempt: attempt ban đầu và hai lần retry. Cả ba cùng tham chiếu TX-102. TX-103 có Transaction ID khác, có chỉ thị riêng và chứng từ riêng, dù cùng người hưởng và cùng số tiền TX-102.

TX-104 đã được duyệt và reserve trước cut-off. Tại snapshot provisional chưa có bằng chứng đủ để kết luận đã POSTED hoặc FAILED. Không được tự giải phóng reservation chỉ vì timeout.

TX-105 được tiếp nhận sau cut-off và không thuộc hàng đợi đủ điều kiện ghi muộn của D0. Lệnh này thuộc D1.

### 3.3. Khoản tiền đến

IN-201 có số tiền 35.000.000 VND:
- D0 lúc 16:58, ngân hàng nhận được xác nhận tiền vào tài khoản clearing/Nostro.
- Thông tin tên người hưởng không khớp hồ sơ tài khoản AC-900.
- Ngân hàng ghi nhận khoản tiền vào tài khoản suspense theo quy tắc, chưa ghi Có tài khoản khách hàng.
- D1 lúc 08:30, bộ phận vận hành xác minh được người hưởng và căn cứ phân bổ.
- D1 lúc 08:45, ngân hàng ghi Có AC-900.
- Posting Date là D1; Value Date là D0 theo chính sách áp dụng cho khoản tiền đã nhận trong D0 nhưng được phân bổ muộn.

### 3.4. Kết quả tra soát TX-104 vào D1

Lúc 08:10 D1, tra soát tập trung phát hiện:
- TX-104 đã được core banking ghi nhận tại thời điểm commit 17:03 D0.
- Journal ID là JRN-104.
- Không có bút toán nào khác cho TX-104.
- Hàng đợi late posting xác nhận TX-104 được tiếp nhận, phê duyệt và reserve trước cut-off.
- Giao dịch nằm trong grace period đến 17:15.
- Posting Date là D1 do thời điểm ghi sổ sau 17:00.
- Business Date và Value Date là D0 theo chính sách late posting.
- Lệnh đã được gửi clearing lúc 17:06 D0.
- Đối tác xác nhận settlement lúc 09:20 D1.

Theo chính sách của bài, TX-104 đủ điều kiện late posting D0. Ngân hàng phải chuyển reservation thành bút toán, cập nhật snapshot D0 từ provisional sang final có version mới và giữ nguyên dấu vết snapshot cũ.

### 3.5. Các sự kiện D1 còn lại

- 08:00 D1: hold cũ 20.000.000 VND hết hiệu lực và được giải phóng.
- 08:05 D1: TX-105 được giữ reservation, ghi Nợ AC-900 và gửi clearing.
- 08:15 D1: TX-101 được đối tác xác nhận settlement.
- 08:30 D1: IN-201 được xác minh người hưởng.
- 08:45 D1: IN-201 được ghi Có AC-900, Posting Date D1, Value Date D0.
- 09:20 D1: TX-104 được đối tác xác nhận settlement.
- Cuối D1: TX-105 vẫn POSTED nhưng chưa có xác nhận settlement.
- Không có giao dịch khác trong ngày.

## 4. Yêu cầu người học phải giải quyết

Trước khi xem lời giải, hãy lập bảng trạng thái tại 17:00 D0 cho từng Transaction ID và IN-201. Với mỗi dòng, nêu:
1. Trạng thái nghiệp vụ.
2. Có Journal ID hay chưa.
3. Có tác động đến sổ cái AC-900 hay chưa.
4. Có tác động đến số dư khả dụng hay không.
5. Có tiêu thụ hoặc giữ hạn mức D0 hay không.
6. Có tạo clearing payable hoặc khoản suspense hay không.
7. Bằng chứng còn thiếu để kết luận trạng thái cuối.

Sau đó tính:
- Số dư sổ cái provisional tại 17:00 D0.
- Số dư khả dụng provisional tại 17:00 D0.
- Hạn mức D0 đã dùng, đang giữ và còn lại.
- Clearing payable đã xác nhận còn mở tại snapshot D0 provisional.
- Giá trị IN-201 đang ở suspense.

Tiếp theo, dùng kết quả tra soát TX-104 tại 08:10 D1 để xác định:
- Vì sao TX-104 không còn UNKNOWN.
- Vì sao được phép ghi nhận Business Date D0 nhưng Posting Date D1.
- Reservation 50 triệu phải được xử lý thế nào.
- Số dư sổ cái D0 final và số dư khả dụng D0 final.
- Hạn mức D0 final đã dùng và còn lại.
- Clearing payable D0 final.

Cuối cùng, tính số dư và nghĩa vụ tại cuối D1:
- Opening Ledger D1.
- Các biến động thực sự thuộc ledger D1.
- Closing Ledger và Available D1.
- Hạn mức D1 đã dùng/còn lại.
- Clearing payable còn mở.
- Suspense còn lại.
- Các trạng thái cần chuyển tiếp sang ngày sau.

## 5. Lời giải và đối chiếu

### 5.1. Phân loại tại 17:00 D0

| Mã | Trạng thái tại snapshot | Journal ID | Tác động ledger AC-900 | Tác động available | Hạn mức D0 | Nghĩa vụ cần theo dõi |
|---|---|---|---|---|---|---|
| TX-101 | POSTED, settlement pending | Có | Ghi Nợ 30 triệu | Giảm 30 triệu qua ledger | Đã dùng 30 triệu | Clearing payable 30 triệu |
| TX-102 | POSTED, SETTLED | Có | Ghi Nợ 20 triệu một lần | Giảm 20 triệu qua ledger | Đã dùng 20 triệu | Không còn clearing payable |
| TX-103 | POSTED, SETTLED | Có | Ghi Nợ 20 triệu riêng | Giảm 20 triệu qua ledger | Đã dùng 20 triệu riêng | Không còn clearing payable |
| TX-104 | UNKNOWN posting, reservation active | Chưa thấy tại snapshot provisional | Chưa đưa vào ledger provisional | Giảm 50 triệu qua reservation | Đang giữ 50 triệu | Tra cứu Journal ID, posting và clearing |
| TX-105 | Business Date D1 | Chưa có | Không ảnh hưởng ledger D0 | Không ảnh hưởng available D0 | Không dùng limit D0 | Theo dõi lịch xử lý D1 |
| IN-201 | Tiền vào đã xác nhận, suspense do sai thông tin người hưởng | Có bút toán suspense, chưa có Journal ID ghi Có AC-900 | Không tăng ledger AC-900 | Không tăng available AC-900 | Không dùng hạn mức chuyển đi | Suspense 35 triệu |

TX-102 và TX-103 phải được ghi nhận thành hai lần ghi Nợ. Việc TX-102 có ba attempt không tạo thêm hai bút toán; TX-103 là lệnh độc lập nên có bút toán riêng.

TX-101 đã POSTED nhưng chưa settlement. Số dư khách hàng đã giảm 30 triệu và ngân hàng có khoản phải trả clearing 30 triệu. Không được giữ reservation thêm lần nữa nếu reservation ban đầu đã được tiêu thụ khi POSTED.

TX-104 ở trạng thái UNKNOWN. Tại snapshot provisional chưa có Journal ID hoặc debit trong sổ phụ, nên chưa đưa vào ledger. Tuy nhiên reservation 50 triệu vẫn phải giữ để ngăn khách hàng sử dụng số tiền có thể đã được cam kết. Không coi timeout là FAILED.

IN-201 đã có tiền vào clearing/Nostro nhưng chưa đủ căn cứ phân bổ cho AC-900. Tiền được theo dõi ở suspense; không ghi Có tài khoản khách hàng và không tăng available.

### 5.2. Số dư sổ cái provisional D0

Các khoản đã POSTED trong D0 tại snapshot 17:00:
- TX-101: 30.000.000 VND.
- TX-102: 20.000.000 VND.
- TX-103: 20.000.000 VND.

TX-104 chưa xuất hiện trong sổ phụ tại snapshot provisional; TX-105 thuộc D1; IN-201 chưa ghi Có AC-900.

\[
\text{Ledger D0 Provisional}
=
300.000.000 - 30.000.000 - 20.000.000 - 20.000.000
=
230.000.000
\]

Số dư sổ cái provisional là 230.000.000 VND.

### 5.3. Số dư khả dụng provisional D0

Các khoản giữ khả dụng:
- Hold cũ: 20.000.000 VND.
- Reservation TX-104: 50.000.000 VND.

\[
\text{Available D0 Provisional}
=
230.000.000 - 20.000.000 - 50.000.000
=
160.000.000
\]

Số dư khả dụng provisional là 160.000.000 VND.

Không trừ thêm 30 triệu TX-101 vì số tiền đó đã giảm ledger. Không trừ thêm reservation của TX-102 hoặc TX-103 vì các reservation đã được consume khi giao dịch POSTED.

### 5.4. Hạn mức D0 tại snapshot provisional

| Thành phần | Số tiền |
|---|---:|
| Hạn mức chuyển liên ngân hàng D0 | 200.000.000 |
| TX-101 đã POSTED | 30.000.000 |
| TX-102 đã POSTED | 20.000.000 |
| TX-103 đã POSTED | 20.000.000 |
| TX-104 đang RESERVED/UNKNOWN | 50.000.000 |
| Tổng đã dùng và đang giữ | 120.000.000 |
| Còn có thể sử dụng | 80.000.000 |

TX-102 retry không làm tăng mức đã dùng. TX-103 độc lập làm tăng mức đã dùng thêm 20 triệu. TX-104 vẫn chiếm hạn mức D0 trong khi chưa xác định kết quả.

### 5.5. Clearing payable và suspense tại D0 provisional

Clearing payable:
- TX-101 đã POSTED và chưa settlement: 30.000.000 VND.
- TX-102 và TX-103 đã settlement: 0 VND còn mở.
- TX-104 chưa có bằng chứng posting/gửi clearing tại snapshot: chưa cộng vào clearing payable đã xác nhận.
- TX-105 thuộc D1: chưa phát sinh.

Clearing payable đã xác nhận còn mở tại snapshot provisional là 30.000.000 VND.

Suspense:
- IN-201 có tiền vào 35.000.000 VND.
- Chưa xác định người hưởng nên chưa ghi Có AC-900.
- Suspense còn 35.000.000 VND, có reference và chủ sở hữu tra soát.

### 5.6. Phân loại lại TX-104 sau tra soát D1

Kết quả tra soát xác nhận TX-104 đã commit lúc 17:03 D0 và được phép late posting trong grace period. Có Journal ID JRN-104, Business Date D0, Posting Date D1, Value Date D0 và bằng chứng gửi clearing.

Vì vậy:
- TX-104 chuyển từ UNKNOWN sang POSTED.
- Reservation 50 triệu được consume; không còn active.
- Ghi Nợ khách hàng 50 triệu trong sổ phụ theo Business Date D0.
- Clearing payable 50 triệu được ghi nhận cho đến khi settlement được xác nhận.
- Hạn mức D0 chuyển 50 triệu từ reserved sang used; tổng used + reserved không thay đổi ở thời điểm chuyển trạng thái.
- Snapshot D0 provisional phải được giữ nguyên để kiểm toán; tạo snapshot D0 final mới có version và lý do late posting.

Không được ghi Nợ khách hàng thêm lần nữa khi nhận settlement D1. Settlement chỉ tất toán nghĩa vụ clearing.

### 5.7. Số dư D0 final sau late posting

\[
\text{Ledger D0 Final}
=
230.000.000 - 50.000.000
=
180.000.000
\]

Số dư sổ cái D0 final là 180.000.000 VND.

Reservation TX-104 đã chuyển thành ghi Nợ. Hold cũ 20 triệu vẫn còn hiệu lực đến 08:00 D1:

\[
\text{Available D0 Final}
=
180.000.000 - 20.000.000
=
160.000.000
\]

Số dư khả dụng D0 final vẫn là 160.000.000 VND. Giá trị không đổi so với snapshot provisional vì 50 triệu chuyển từ reservation sang debit ledger: ledger giảm 50 triệu đồng thời reservation giảm 50 triệu.

### 5.8. Hạn mức và clearing payable D0 final

| Thành phần | Số tiền |
|---|---:|
| Hạn mức D0 | 200.000.000 |
| TX-101 đã POSTED | 30.000.000 |
| TX-102 đã POSTED | 20.000.000 |
| TX-103 đã POSTED | 20.000.000 |
| TX-104 late posted, Business Date D0 | 50.000.000 |
| Tổng đã dùng | 120.000.000 |
| Reservation còn active trong D0 | 0 |
| Hạn mức còn lại | 80.000.000 |

Clearing payable D0 final:
- TX-101: 30.000.000 VND chưa settlement.
- TX-104: 50.000.000 VND đã gửi clearing, chưa settlement tại cuối D0.
- TX-102 và TX-103: đã settlement.

Tổng clearing payable D0 final còn mở là 80.000.000 VND.

IN-201 vẫn ở suspense 35 triệu; không được cộng vào số dư khách hàng D0.

### 5.9. Mở ngày D1

Opening Ledger D1 lấy theo D0 final:

\[
\text{Opening Ledger D1}=180.000.000
\]

Lúc 08:00 D1, hold cũ 20 triệu hết hiệu lực:
- Ledger không đổi.
- Available tăng từ 160 triệu lên 180 triệu.
- Hold được đánh dấu RELEASED, không tạo bút toán Nợ/Có.

TX-104 không được ghi Nợ lại trong D1 vì bút toán JRN-104 đã được tính vào D0 final theo Business Date D0. Posting Date D1 chỉ thể hiện ngày hệ thống thực hiện ghi sổ muộn; không có nghĩa khoản tiền phải trừ thêm lần nữa vào ledger D1.

### 5.10. Xử lý TX-101 và TX-104 khi settlement D1

TX-101 settlement lúc 08:15:
- Clearing payable giảm 30 triệu.
- Nostro/tiền thanh toán giảm theo bút toán settlement.
- Không ghi Nợ AC-900 thêm lần nữa.

TX-104 settlement lúc 09:20:
- Clearing payable giảm 50 triệu.
- Nostro/tiền thanh toán giảm theo bút toán settlement.
- Không ghi Nợ AC-900 thêm lần nữa.
- Không thay đổi hạn mức D0 đã dùng 120 triệu.

Sau hai settlement này, clearing payable của D0 bằng 0.

### 5.11. Xử lý IN-201

Khi xác minh người hưởng lúc 08:30:
- Đối chiếu incoming reference, số tiền 35 triệu, đồng tiền và thông tin tài khoản.
- Xác nhận tiền đã về clearing/Nostro từ D0.
- Ghi bút toán phân bổ: Nợ incoming suspense payable 35 triệu; Có tiền gửi phải trả khách hàng AC-900 35 triệu.
- Journal ID ghi Có AC-900 có Posting Date D1, Value Date D0.
- Suspense IN-201 giảm về 0.
- Số dư ledger AC-900 tăng 35 triệu trong D1.

Value Date D0 không có nghĩa được tự ý sửa số dư sổ cái D0 đã khóa. Theo giả định bài tập, D0 final được giữ theo các bút toán có Business Date D0; khoản phân bổ IN-201 ghi sổ D1 với Value Date D0. Nếu chính sách lãi/giá trị yêu cầu tính lại lãi từ D0, phải có xử lý accrual hoặc adjustment riêng, không âm thầm sửa snapshot.

### 5.12. Xử lý TX-105

TX-105 được tiếp nhận sau cut-off, nên:
- Business Date D1.
- Hạn mức sử dụng thuộc D1.
- Reservation 40 triệu được tạo lúc 08:00 D1.
- Khi POSTED lúc 08:05, ledger giảm 40 triệu và reservation được consume.
- Clearing payable 40 triệu được tạo.
- Cuối D1 chưa có settlement nên khoản payable 40 triệu tiếp tục mở.
- Không đưa TX-105 vào ledger hoặc limit D0.

### 5.13. Số dư sổ cái và khả dụng cuối D1

Opening Ledger D1: 180.000.000 VND.

Các biến động ledger thuộc D1:
- IN-201 ghi Có khách hàng: +35.000.000 VND.
- TX-105 ghi Nợ khách hàng: -40.000.000 VND.
- Settlement TX-101/TX-104: không thay đổi sổ cái khách hàng.
- Release hold cũ: không thay đổi sổ cái khách hàng.
- TX-104: đã được tính vào D0 final, không trừ lần hai trong D1.

\[
\text{Closing Ledger D1}
=
180.000.000 + 35.000.000 - 40.000.000
=
175.000.000
\]

Cuối D1 không còn hold hoặc reservation nào trong bài:
- Hold cũ đã release.
- Reservation TX-104 đã consume trong late posting D0.
- Reservation TX-105 đã consume khi POSTED.
- IN-201 đã được phân bổ khỏi suspense.

\[
\text{Available D1}=175.000.000
\]

Số dư sổ cái và số dư khả dụng cuối D1 đều là 175.000.000 VND.

### 5.14. Hạn mức D1

| Thành phần | Số tiền |
|---|---:|
| Hạn mức chuyển liên ngân hàng D1 | 150.000.000 |
| TX-105 đã POSTED | 40.000.000 |
| Reservation còn active | 0 |
| Hạn mức còn lại | 110.000.000 |

TX-101, TX-102, TX-103 và TX-104 thuộc Business Date D0 nên không tiêu thụ hạn mức D1. TX-104 có Posting Date D1 nhưng Business Date D0; hạn mức phải theo Business Date trong chính sách của bài.

### 5.15. Clearing payable và suspense cuối D1

| Khoản | Trước xử lý D1 | Biến động D1 | Còn mở cuối D1 |
|---|---:|---:|---:|
| TX-101 clearing payable | 30.000.000 | Settlement -30.000.000 | 0 |
| TX-104 clearing payable | 50.000.000 | Settlement -50.000.000 | 0 |
| TX-105 clearing payable | 0 | POSTED +40.000.000 | 40.000.000 |
| IN-201 suspense | 35.000.000 | Phân bổ -35.000.000 | 0 |

Cuối D1:
- Clearing payable còn mở: 40.000.000 VND của TX-105.
- Suspense IN-201: 0 VND.
- UNKNOWN trong ca này: 0 giao dịch sau khi TX-104 được xác định.
- TX-105 là POSTED, settlement pending; không phải UNKNOWN ở bước posting.
- Không còn reservation trong tình huống.

### 5.16. Bút toán khái niệm theo giao dịch

Các tài khoản dưới đây là tên tài khoản khái niệm để theo dõi tác động. Mã tài khoản GL thực tế phụ thuộc chart of accounts của ngân hàng.

| Giao dịch/sự kiện | Nợ | Có | Số tiền | Ghi chú |
|---|---|---|---:|---|
| TX-101 POSTED D0 | Tiền gửi phải trả AC-900 | Phải trả thanh toán/clearing | 30.000.000 | Tạo payable chờ settlement |
| TX-101 settlement D1 | Phải trả thanh toán/clearing | Nostro/tiền thanh toán | 30.000.000 | Không ghi Nợ AC-900 lần nữa |
| TX-102 POSTED D0 | Tiền gửi phải trả AC-900 | Phải trả thanh toán/clearing | 20.000.000 | Một Journal ID dù có ba attempt |
| TX-102 settlement D0 | Phải trả thanh toán/clearing | Nostro/tiền thanh toán | 20.000.000 | Đóng payable TX-102 |
| TX-103 POSTED D0 | Tiền gửi phải trả AC-900 | Phải trả thanh toán/clearing | 20.000.000 | Transaction ID riêng, debit riêng |
| TX-103 settlement D0 | Phải trả thanh toán/clearing | Nostro/tiền thanh toán | 20.000.000 | Đóng payable TX-103 |
| TX-104 late POSTED, Business Date D0 | Tiền gửi phải trả AC-900 | Phải trả thanh toán/clearing | 50.000.000 | Posting Date D1; consume reservation |
| TX-104 settlement D1 | Phải trả thanh toán/clearing | Nostro/tiền thanh toán | 50.000.000 | Tất toán payable, không debit khách hàng |
| TX-105 POSTED D1 | Tiền gửi phải trả AC-900 | Phải trả thanh toán/clearing | 40.000.000 | Settlement pending cuối D1 |
| IN-201 tiền về D0 | Nostro/tiền thanh toán | Phải trả tiền đến chưa phân bổ/suspense | 35.000.000 | Chưa ghi Có AC-900 |
| IN-201 phân bổ D1 | Phải trả tiền đến chưa phân bổ/suspense | Tiền gửi phải trả AC-900 | 35.000.000 | Posting Date D1; Value Date D0 |

Mỗi dòng có Journal ID riêng theo giao dịch/sự kiện và phải cân bằng Nợ/Có. TX-102 retry không tạo dòng posting hoặc settlement mới. TX-103 có Transaction ID khác nên có Journal ID riêng. Settlement chỉ tất toán tài khoản clearing; nó không ghi Nợ tiền gửi khách hàng lần thứ hai.

## 6. Bảng tổng hợp hai ngày

### 6.1. Số dư và hạn mức

| Chỉ tiêu | D0 provisional 17:00 | D0 final sau late posting | D1 cuối ngày |
|---|---:|---:|---:|
| Opening Ledger | 300.000.000 | 300.000.000 | 180.000.000 |
| Posted Debits trong phạm vi ngày | 70.000.000 | 120.000.000 | 40.000.000 |
| Posted Credits khách hàng | 0 | 0 | 35.000.000 |
| Closing Ledger | 230.000.000 | 180.000.000 | 175.000.000 |
| Hold cũ còn active | 20.000.000 | 20.000.000 | 0 |
| Reservation TX-104 | 50.000.000 | 0 | 0 |
| Reservation TX-105 | 0 | 0 | 0 |
| Available Balance | 160.000.000 | 160.000.000 | 175.000.000 |
| Limit | 200.000.000 | 200.000.000 | 150.000.000 |
| Limit used + reserved | 120.000.000 | 120.000.000 | 40.000.000 |
| Limit remaining | 80.000.000 | 80.000.000 | 110.000.000 |

D0 provisional chỉ có ba lệnh đã POSTED, tổng 70 triệu. TX-104 được thể hiện bằng reservation 50 triệu. Khi xác nhận late posting, D0 final ghi nhận thêm debit 50 triệu và bỏ reservation 50 triệu. Do đó Available không thay đổi.

### 6.2. Nghĩa vụ còn tồn

| Nghĩa vụ | D0 provisional | D0 final | D1 cuối ngày |
|---|---:|---:|---:|
| Clearing payable đã xác nhận | 30.000.000 | 80.000.000 | 40.000.000 |
| Reservation TX-104 | 50.000.000 | 0 | 0 |
| Incoming suspense IN-201 | 35.000.000 | 35.000.000 | 0 |
| UNKNOWN posting TX-104 | 50.000.000 | Đã phân loại POSTED | 0 |
| Clearing payable TX-105 | 0 | 0 | 40.000.000 |

Các cột thể hiện những loại nghĩa vụ khác nhau, không được cộng thành một số nợ kế toán chung. Reservation là khoản giữ khả dụng; UNKNOWN là trạng thái chờ bằng chứng; clearing payable và suspense là các số dư tài khoản theo sơ đồ kế toán.

## 7. Các nhánh xử lý nếu kết quả tra soát khác

### 7.1. Nếu TX-104 được xác nhận chưa POSTED và chưa gửi đối tác

Nếu tra cứu D1 xác nhận:
- Không có Journal ID.
- Không có debit trong sổ phụ.
- Không có clearing payable.
- Đối tác xác nhận chưa nhận lệnh.
- Không có commit trong late posting queue.

Khi đó TX-104 được kết luận NOT_POSTED/FAILED theo trạng thái nghiệp vụ:
- Giải phóng reservation 50 triệu đúng một lần.
- Giải phóng phần hạn mức D0 đang giữ 50 triệu theo quy tắc.
- Không tạo bút toán hoàn tiền vì chưa có debit.
- Không ghi nhận clearing payable.
- Nếu khách hàng vẫn muốn chuyển, phải kiểm tra lại số dư, hạn mức và phê duyệt theo Business Date mới.
- Lưu kết quả tra soát và bằng chứng từ core banking/đối tác.

Không được tạo lệnh mới rồi để TX-104 cũ tiếp tục xử lý trong hàng đợi.

### 7.2. Nếu TX-104 đã POSTED nhưng đối tác chưa nhận

Khi có Journal ID và bút toán:
- TX-104 là POSTED, không còn UNKNOWN ở bước posting.
- Số dư khách hàng đã giảm.
- Reservation được consume.
- Clearing payable được theo dõi nếu đã ghi Có tài khoản clearing.
- Trạng thái settlement vẫn pending.
- Không ghi Nợ khách hàng lần hai.
- Nếu cần hủy/recall, tạo yêu cầu theo quy trình riêng và chờ kết quả đối tác.

### 7.3. Nếu đối tác đã settlement nhưng core banking chưa tìm thấy Journal ID

Đây là tình huống sai lệch trọng yếu:
- Không kết luận giao dịch thất bại.
- Tra cứu clearing reference, sao kê Nostro và dữ liệu đối tác.
- Xác minh khách hàng đã bị ghi Nợ hay chưa.
- Kiểm tra hàng đợi late posting và suspense/clearing.
- Thực hiện late posting theo quy trình có phê duyệt nếu đủ bằng chứng.
- Đảm bảo bút toán không tạo lần thứ hai nếu Journal ID gốc được tìm thấy sau đó.
- Lưu mối liên hệ giữa Transaction ID, reference đối tác và Journal ID được tạo.

### 7.4. Nếu tiền vào IN-201 vẫn không xác định được người hưởng

- Giữ tiền ở suspense theo chính sách.
- Không ghi Có AC-900.
- Giữ mã tham chiếu, số tiền, đồng tiền, ngày nhận và dữ liệu người gửi.
- Tra soát ngân hàng chuyển, khách hàng và chứng từ.
- Theo dõi tuổi suspense và người chịu trách nhiệm.
- Chỉ phân bổ hoặc hoàn trả khi có căn cứ và phê duyệt.
- Không xóa suspense để làm cân đối cuối ngày.

### 7.5. Nếu IN-201 được xác minh nhưng tài khoản khách hàng đang bị phong tỏa

Có thể đã xác định đúng người hưởng nhưng vẫn chưa được phép làm tiền khả dụng. Khi đó:
- Ghi nhận bút toán theo chính sách.
- Áp dụng hold/restriction hợp lệ lên khoản tiền.
- Tách số dư sổ cái khỏi số dư khả dụng.
- Không để trạng thái “đã phân bổ” đồng nghĩa “khách hàng được sử dụng ngay”.
- Theo dõi căn cứ và thời điểm giải tỏa.

## 8. Nguyên tắc phân loại tại thời điểm khóa ngày

### 8.1. Đã POSTED, chưa SETTLED

Dấu hiệu:
- Có Journal ID.
- Sổ phụ đã đổi số dư.
- Có tài khoản đối ứng clearing/payable.
- Chưa có bằng chứng settlement.

Xử lý:
- Ghi nhận debit/credit trong ledger theo Posting Date/Business Date hợp lệ.
- Theo dõi clearing payable.
- Không giữ reservation của cùng giao dịch sau khi đã consume.
- Không ghi sổ khách hàng lần nữa khi settlement.

### 8.2. RESERVED, chưa POSTED

Dấu hiệu:
- Có Reservation ID.
- Chưa có Journal ID.
- Chưa có bút toán tiền.
- Tiền/hạn mức bị giữ theo chính sách.

Xử lý:
- Không đưa vào ledger.
- Trừ khỏi available.
- Giữ hạn mức.
- Khi POSTED, consume reservation.
- Khi FAILED/REJECTED/CANCELLED có căn cứ, release đúng một lần.
- Nếu UNKNOWN, tiếp tục giữ đến khi có bằng chứng.

### 8.3. UNKNOWN ở bước posting

Dấu hiệu:
- Timeout hoặc mất phản hồi.
- Chưa xác định Journal ID.
- Có thể đã commit hoặc chưa.
- Có thể đã gửi ra ngoài hoặc chưa.

Xử lý:
- Giữ nguyên Transaction ID và Reservation ID.
- Tra cứu sổ phụ, GL, hàng đợi posting và clearing.
- Không gửi lại như một giao dịch mới.
- Không giải phóng reservation dựa trên timeout.
- Phân loại lại khi có bằng chứng đủ.

### 8.4. Tiền vào suspense

Dấu hiệu:
- Có bằng chứng tiền đã về ngân hàng.
- Chưa xác định được tài khoản/người hưởng hoặc chưa đủ căn cứ phân bổ.
- Có số dư suspense theo sơ đồ kế toán.

Xử lý:
- Không ghi Có tài khoản khách hàng chưa xác minh.
- Theo dõi số dư suspense riêng.
- Có người phụ trách và thời hạn xử lý.
- Khi xác minh, chuyển từ suspense sang tài khoản khách hàng hoặc hoàn trả theo căn cứ.

### 8.5. Đã SETTLED

Dấu hiệu:
- Có xác nhận quyết toán từ đối tác/clearing.
- Reference, số tiền, đồng tiền và ngày giá trị khớp.
- Nghĩa vụ clearing được tất toán theo bút toán.

Xử lý:
- Đóng clearing payable tương ứng.
- Không ghi Nợ khách hàng thêm lần nữa.
- Lưu bằng chứng settlement.
- Giữ lịch sử giao dịch gốc và mọi attempt.

## 9. Hồ sơ và dấu vết phải lưu

Mỗi giao dịch cần đủ thông tin để tái dựng trạng thái tại snapshot:
- Transaction ID và các Message ID/attempt.
- Account ID nguồn và tài khoản/người hưởng.
- Số tiền, đồng tiền, loại giao dịch.
- Thời điểm nhận, phê duyệt, reservation, posting, gửi clearing và settlement.
- Business Date, Posting Date, Value Date, Settlement Date.
- Reservation ID, Journal ID, Clearing Reference, End-to-End ID.
- Số dư trước/sau và số dư khả dụng.
- Hạn mức đã dùng, đang giữ và còn lại.
- Trạng thái từng chặng.
- Bằng chứng truy vấn core banking và đối tác.
- Người lập, người duyệt, người tra soát và người xác nhận.
- Lý do late posting, phiên bản snapshot provisional/final và phê duyệt.
- Lịch sử thay đổi trạng thái, không ghi đè kết quả cũ.

Đối với snapshot khóa ngày, cần lưu:
- Thời điểm chốt.
- Phạm vi giao dịch.
- Phiên bản dữ liệu.
- Các giao dịch UNKNOWN.
- Reservation đang mở.
- Clearing payable.
- Suspense.
- Các bút toán late posting được đưa vào snapshot final.
- Chênh lệch giữa provisional và final cùng lý do.

## 10. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-CASE-01 | Chốt snapshot lúc 17:00 D0 | Ghi rõ thời điểm, múi giờ và trạng thái từng giao dịch |
| BANK-CASE-02 | TX-101 đã POSTED nhưng chưa settlement | Ledger giảm 30 triệu; clearing payable còn 30 triệu |
| BANK-CASE-03 | TX-102 có ba attempt cùng Transaction ID | Chỉ một debit 20 triệu và một lần tiêu thụ limit |
| BANK-CASE-04 | TX-103 có Transaction ID riêng, cùng người hưởng và số tiền TX-102 | Ghi nhận debit độc lập 20 triệu |
| BANK-CASE-05 | TX-102 retry sau timeout | Trả trạng thái gốc, không tạo Journal ID tiền mới |
| BANK-CASE-06 | TX-104 timeout sau khi gửi posting | Chuyển UNKNOWN; không kết luận FAILED |
| BANK-CASE-07 | TX-104 chưa có Journal ID tại provisional snapshot | Chưa đưa debit vào ledger provisional |
| BANK-CASE-08 | TX-104 còn reservation 50 triệu | Available và limit remaining giảm đúng 50 triệu |
| BANK-CASE-09 | TX-104 chưa rõ kết quả qua cut-off | Reservation được chuyển tiếp và tiếp tục tra soát |
| BANK-CASE-10 | TX-104 được tìm thấy trong late posting queue | Đối chiếu Journal ID, commit time và Business Date |
| BANK-CASE-11 | TX-104 commit trong grace period | Áp Business Date D0 theo chính sách bài tập |
| BANK-CASE-12 | TX-104 Posting Date D1, Business Date D0 | Không trừ ledger D1 lần thứ hai |
| BANK-CASE-13 | Late posting TX-104 được xác nhận | Consume reservation và ghi Nợ đúng một lần |
| BANK-CASE-14 | Snapshot D0 provisional có late posting | Giữ snapshot cũ và tạo snapshot final có version |
| BANK-CASE-15 | TX-104 gửi clearing nhưng chưa settlement tại D0 final | Clearing payable tăng 50 triệu |
| BANK-CASE-16 | TX-104 settlement D1 | Clearing payable giảm 50 triệu; không ghi Nợ khách hàng lần nữa |
| BANK-CASE-17 | TX-105 nhận sau cut-off | Gán Business Date D1 |
| BANK-CASE-18 | TX-105 chưa tạo reservation trong D0 | Không ảnh hưởng available và limit D0 |
| BANK-CASE-19 | TX-105 POSTED D1 | Ledger D1 giảm 40 triệu và reservation được consume |
| BANK-CASE-20 | TX-105 chưa settlement cuối D1 | Clearing payable 40 triệu được chuyển tiếp |
| BANK-CASE-21 | IN-201 tiền đã về nhưng sai thông tin người hưởng | Theo dõi suspense 35 triệu, không ghi Có AC-900 |
| BANK-CASE-22 | IN-201 được xác minh D1 | Có căn cứ phân bổ và người xác nhận |
| BANK-CASE-23 | IN-201 ghi Có D1, Value Date D0 | Ledger D1 tăng 35 triệu; lưu riêng Posting Date/Value Date |
| BANK-CASE-24 | IN-201 được phân bổ khỏi suspense | Suspense giảm đúng 35 triệu, không ghi Có hai lần |
| BANK-CASE-25 | Hold cũ hết hạn D1 08:00 | Release đúng một lần, ledger không đổi |
| BANK-CASE-26 | Tính ledger D0 provisional | Kết quả 230 triệu |
| BANK-CASE-27 | Tính available D0 provisional | Kết quả 160 triệu |
| BANK-CASE-28 | Tính ledger D0 final sau late posting | Kết quả 180 triệu |
| BANK-CASE-29 | Tính available D0 final | Kết quả 160 triệu |
| BANK-CASE-30 | Tính hạn mức D0 final | Used 120 triệu, remaining 80 triệu |
| BANK-CASE-31 | Tính ledger D1 | Kết quả 175 triệu |
| BANK-CASE-32 | Tính available D1 | Kết quả 175 triệu khi không còn hold/reservation |
| BANK-CASE-33 | Tính hạn mức D1 | Used 40 triệu, remaining 110 triệu |
| BANK-CASE-34 | Clearing payable cuối D1 | Còn 40 triệu của TX-105 |
| BANK-CASE-35 | Suspense cuối D1 | Còn 0 sau phân bổ IN-201 |
| BANK-CASE-36 | TX-101 settlement D1 | Đóng payable 30 triệu, không ghi Nợ AC-900 lần nữa |
| BANK-CASE-37 | TX-102 và TX-103 cùng người hưởng, cùng số tiền | Giữ hai giao dịch riêng theo Transaction ID |
| BANK-CASE-38 | Một giao dịch UNKNOWN chưa có bằng chứng cuối | Không release hold hoặc tạo lệnh thay thế |
| BANK-CASE-39 | UNKNOWN được xác nhận chưa post và chưa gửi | Release reservation/limit theo quy tắc, lưu bằng chứng |
| BANK-CASE-40 | UNKNOWN được xác nhận đã post | Giữ Journal ID, consume reservation và theo dõi clearing |
| BANK-CASE-41 | UNKNOWN được xác nhận đã settlement | Đóng nghĩa vụ clearing theo reference |
| BANK-CASE-42 | Tổng Nợ/Có từng Journal ID | Cân bằng theo đồng tiền và sơ đồ tài khoản |
| BANK-CASE-43 | Đối chiếu sổ phụ với GL | Khớp phạm vi, ngày ghi sổ và tài khoản kiểm soát |
| BANK-CASE-44 | Reservation đã POSTED | Không còn active sau khi bút toán được xác nhận |
| BANK-CASE-45 | Clearing pending qua ngày | Chuyển tiếp số tiền, reference, tuổi khoản và chủ sở hữu |
| BANK-CASE-46 | Khoản suspense qua ngày | Chuyển tiếp đúng số dư, không tự ghi Có khách hàng |
| BANK-CASE-47 | Late posting sau cut-off | Có grace period, phê duyệt, Journal ID và audit trail |
| BANK-CASE-48 | Thay đổi snapshot provisional sang final | Có version, thời điểm và lý do thay đổi |
| BANK-CASE-49 | Retry cùng Transaction ID nhưng payload thay đổi | Báo xung đột, không ghi đè giao dịch gốc |
| BANK-CASE-50 | Đối soát cuối D1 | Ledger, available, limit, clearing, suspense và UNKNOWN giải thích được |

## 11. Kết luận kiểm tra

Tại khóa ngày, giao dịch phải được phân loại theo bằng chứng của từng chặng. POSTED chưa SETTLED làm thay đổi số dư khách hàng và tạo nghĩa vụ clearing còn mở. RESERVED chưa POSTED chỉ giữ khả dụng và hạn mức. UNKNOWN không được mặc định là thất bại; phải giữ nguyên mã giao dịch và reservation cho đến khi tra cứu được kết quả. Tiền đã về nhưng chưa xác định người hưởng phải ở suspense, không được ghi Có nhầm tài khoản.

Trong ca thực hành, D0 provisional có ledger 230 triệu và available 160 triệu. Khi TX-104 được xác nhận late posting hợp lệ thuộc Business Date D0, D0 final có ledger 180 triệu, available vẫn 160 triệu, hạn mức D0 đã dùng 120 triệu và còn 80 triệu. D1 mở với ledger 180 triệu; sau khi ghi Có IN-201 35 triệu và ghi Nợ TX-105 40 triệu, ledger và available cuối D1 là 175 triệu. Clearing payable còn 40 triệu của TX-105; suspense IN-201 đã được phân bổ hết.

Retry TX-102 không tạo thêm debit. TX-103 là giao dịch độc lập nên phải ghi Nợ riêng. TX-104 có Posting Date D1 nhưng Business Date D0 theo chính sách late posting trong bài, vì vậy không được ghi Nợ khách hàng lần thứ hai trong D1. Mọi kết luận phải có Journal ID, reference, số dư, ngày nghiệp vụ và dấu vết phê duyệt đủ để tái dựng sau khóa ngày.
