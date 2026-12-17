# Thực hành đối chiếu dòng tiền tập trung với sao kê từng đơn vị

## 1. Bản chất nghiệp vụ

Quản lý dòng tiền tập trung (cash management/cash pooling) cho phép doanh nghiệp điều phối tiền giữa tài khoản của công ty mẹ và các đơn vị thành viên. Ngân hàng có thể tự động chuyển phần tiền vượt số dư mục tiêu từ tài khoản đơn vị về tài khoản chủ, hoặc cấp tiền từ tài khoản chủ xuống đơn vị thiếu hụt. Mục tiêu là tập trung thanh khoản, giảm tiền nhàn rỗi và theo dõi được nghĩa vụ của từng pháp nhân.

Đối chiếu dòng tiền tập trung phải trả lời đồng thời ba câu hỏi:

1. **Từng đơn vị đã bị ghi Nợ hoặc được ghi Có bao nhiêu?** Căn cứ sao kê tài khoản tham gia cash pool của đơn vị.
2. **Tài khoản chủ đã nhận hoặc cấp tiền bao nhiêu?** Căn cứ sao kê tài khoản master.
3. **Ngân hàng đã thực hiện những lệnh sweep nào, theo ngày giá trị và trạng thái nào?** Căn cứ báo cáo cash pool và mã tham chiếu của từng lệnh.

Không thể chỉ lấy tổng tiền vào tài khoản master để kết luận mọi đơn vị đã được đối chiếu. Một khoản sweep có thể đã ghi Nợ ở tài khoản đơn vị nhưng chưa ghi Có ở master do cut-off, xử lý qua đêm hoặc lỗi thanh toán. Ngược lại, một file sao kê có thể được tải lại nhiều lần nhưng chỉ chứa một giao dịch tài chính.

Phải phân biệt:

- **Một lệnh sweep được gửi lại:** cùng chỉ thị nghiệp vụ và cùng mã tham chiếu; chỉ có một hiệu lực tài chính.
- **Hai lệnh sweep hợp lệ:** hai chỉ thị độc lập, có mã lệnh riêng và được phê duyệt riêng; có thể cùng trừ tiền một tài khoản nếu số dư, hạn mức và quy tắc cash pool cho phép.

Bài này tập trung vào cash pool vật lý, số dư mục tiêu, tài khoản chủ, tài khoản đơn vị, sao kê, bút toán giữa các pháp nhân, tiền đang chuyển, phí/lãi và đối soát cuối ngày. Các dữ kiện là giả định đào tạo; thỏa thuận cash pool, hợp đồng tài khoản, ủy quyền và chính sách kế toán của doanh nghiệp/ngân hàng quyết định cách xử lý thực tế.

## 2. Mô hình dòng tiền tập trung

### 2.1. Cash pool vật lý

Cash pool vật lý chuyển tiền thật giữa các tài khoản:

- Tài khoản đơn vị tham gia được gọi là tài khoản participant.
- Tài khoản trung tâm nhận tiền hoặc cấp tiền được gọi là tài khoản master/header.
- Lệnh sweep chuyển phần tiền vượt hoặc thiếu so với số dư mục tiêu.
- Sao kê từng participant phản ánh giao dịch Nợ/Có ở đơn vị.
- Sao kê master phản ánh các khoản nhận/cấp tiền của nhóm.

Ví dụ, đơn vị A có số dư cuối ngày trước sweep là 70 triệu và số dư mục tiêu 20 triệu. Ngân hàng chuyển 50 triệu từ A về master. Sau sweep, tài khoản A còn 20 triệu.

### 2.2. Zero balancing

Zero balancing đưa số dư participant về 0 tại thời điểm sweep theo thỏa thuận. Nếu participant có số dư dương, ngân hàng chuyển toàn bộ về master; nếu thiếu hụt, master cấp tiền xuống participant.

Zero balancing không có nghĩa doanh nghiệp không còn tiền tại đơn vị trong cả ngày. Đơn vị vẫn có thể nhận/chi tiền trong ngày; số dư được đưa về mức quy định tại thời điểm sweep.

### 2.3. Target balancing

Target balancing giữ lại một số dư mục tiêu tại mỗi participant. Phần vượt mục tiêu được chuyển về master; phần thiếu mục tiêu có thể được master cấp xuống nếu hợp đồng cho phép.

\[
\text{Sweep thu về master}
= \max(0,\text{Số dư trước sweep}-\text{Số dư mục tiêu})
\]

\[
\text{Sweep cấp cho đơn vị}
= \max(0,\text{Số dư mục tiêu}-\text{Số dư trước sweep})
\]

Hai công thức trên chỉ mô tả số tiền mục tiêu trong ví dụ đơn giản. Thực tế còn phải xét hạn mức, khoản giữ, lệnh đang chờ, đồng tiền, ngày nghỉ và điều kiện tài khoản.

### 2.4. Notional pooling

Notional pooling tính toán số dư hoặc lãi trên cơ sở tổng hợp theo thỏa thuận, nhưng không nhất thiết chuyển tiền vật lý giữa các tài khoản. Vì không có dòng tiền sweep thực tế, đối chiếu sẽ tập trung vào số dư tài khoản, phạm vi tham gia, quy tắc tính lãi và phí bù trừ.

Bài thực hành này dùng cash pool vật lý theo mô hình target balancing. Không áp dụng bút toán chuyển tiền vật lý cho notional pooling nếu không có giao dịch tiền thực tế.

## 3. Hồ sơ cash pool mẫu

### 3.1. Nhóm doanh nghiệp

Nhóm Minh Phát có một công ty mẹ và ba đơn vị thành viên:

| Đơn vị | Mã pháp nhân | Tài khoản tham gia | Vai trò |
|---|---|---|---|
| Công ty mẹ Minh Phát | MP-HQ | 900-000-001 | Tài khoản master |
| Công ty Logistics Minh Phát | MP-LOG | 900-100-001 | Participant A |
| Công ty Bán lẻ Minh Phát | MP-RET | 900-200-001 | Participant B |
| Công ty Dịch vụ Minh Phát | MP-SVC | 900-300-001 | Participant C |

Các pháp nhân có tài khoản riêng và thỏa thuận cash pool cho phép ngân hàng thực hiện sweep tự động. Ví dụ giả định các tài khoản đều bằng VND, cùng một ngân hàng, không có thấu chi và không có giao dịch ngoại tệ.

### 3.2. Chính sách số dư mục tiêu

| Tài khoản | Số dư mục tiêu | Giới hạn sweep vào master mỗi ngày | Cho phép sweep xuống |
|---|---:|---:|---|
| MP-LOG | 20.000.000 | 200.000.000 | Có, theo hạn mức được duyệt |
| MP-RET | 10.000.000 | 150.000.000 | Có, theo hạn mức được duyệt |
| MP-SVC | 15.000.000 | 100.000.000 | Có, theo hạn mức được duyệt |
| MP-HQ | Tài khoản chủ | Theo thỏa thuận | Cấp tiền cho participant |

Ngân hàng chỉ thực hiện sweep trong phạm vi tài khoản đã đăng ký, thời điểm cut-off, giới hạn giao dịch và ủy quyền còn hiệu lực. Số dư mục tiêu không phải hạn mức tín dụng. Nếu tài khoản participant thiếu tiền và chưa được cấp hạn mức tài trợ, ngân hàng không tự động tạo số dư âm.

### 3.3. Thông tin lệnh sweep

Mỗi lệnh sweep phải có tối thiểu:

- Mã nhóm cash pool.
- Mã pháp nhân và tài khoản nguồn.
- Tài khoản đích.
- Mã lệnh sweep duy nhất.
- Ngày kinh doanh và ngày giá trị.
- Số tiền, đồng tiền, chiều Nợ/Có.
- Số dư trước sweep, số dư mục tiêu và cơ sở tính số tiền sweep.
- Trạng thái phê duyệt và căn cứ ủy quyền.
- Mã tham chiếu ngân hàng và mã giao dịch trên sao kê.
- Trạng thái cuối cùng hoặc lý do chưa hoàn tất.

Không dùng riêng số tiền và ngày giao dịch làm khóa nhận diện lệnh. Hai đơn vị có thể cùng sweep 20 triệu trong một ngày; một đơn vị cũng có thể có hai lệnh sweep hợp lệ độc lập.

## 4. Tính số dư trước sweep và số tiền tập trung

### 4.1. Dữ liệu đầu ngày và giao dịch trong ngày

Ngày kinh doanh 30/06/2027, nhóm có số dư đầu ngày và giao dịch:

| Đơn vị | Số dư đầu ngày | Tiền vào trong ngày | Tiền ra trong ngày | Số dư trước sweep |
|---|---:|---:|---:|---:|
| MP-LOG | 120.000.000 | 40.000.000 | 90.000.000 | 70.000.000 |
| MP-RET | 30.000.000 | 80.000.000 | 45.000.000 | 65.000.000 |
| MP-SVC | 100.000.000 | 20.000.000 | 85.000.000 | 35.000.000 |
| MP-HQ | 200.000.000 | 5.000.000 | 30.000.000 | 175.000.000 |

Số dư trước sweep được tính:

\[
\text{Số dư trước sweep}
= \text{Số dư đầu ngày}+\text{Tiền vào}-\text{Tiền ra}
\]

Số dư trong bảng là số dư kế toán trước sweep, giả định không có khoản giữ, phong tỏa hoặc lệnh đang chờ làm giảm số dư khả dụng. Nếu có các khoản này, ngân hàng phải dùng đúng số dư đủ điều kiện theo hợp đồng cash pool.

### 4.2. Tính sweep theo số dư mục tiêu

| Đơn vị | Số dư trước sweep | Mục tiêu | Sweep về master | Số dư sau sweep |
|---|---:|---:|---:|---:|
| MP-LOG | 70.000.000 | 20.000.000 | 50.000.000 | 20.000.000 |
| MP-RET | 65.000.000 | 10.000.000 | 55.000.000 | 10.000.000 |
| MP-SVC | 35.000.000 | 15.000.000 | 20.000.000 | 15.000.000 |
| **Tổng participant** | **170.000.000** | **45.000.000** | **125.000.000** | **45.000.000** |

Tổng tiền sweep dự kiến về master là:

\[
50.000.000+55.000.000+20.000.000=125.000.000\text{ VND}
\]

Mỗi lệnh phải được kiểm tra riêng với giới hạn sweep và số dư khả dụng. Tổng 125 triệu không thay thế việc xác minh ba lệnh thành phần.

### 4.3. Số dư tài khoản master dự kiến

Tài khoản master có:

- Số dư đầu ngày: 200.000.000 VND.
- Tiền vào từ giao dịch bên ngoài: 5.000.000 VND.
- Tiền ra thanh toán bên ngoài: 30.000.000 VND.
- Sweep nhận từ ba participant: 125.000.000 VND.

Số dư master dự kiến sau khi cả ba sweep hoàn tất:

\[
200.000.000+5.000.000-30.000.000+125.000.000
=300.000.000\text{ VND}
\]

Số dư cuối ngày dự kiến của nhóm:

| Thành phần | Số dư cuối ngày |
|---|---:|
| Master MP-HQ | 300.000.000 |
| Participant MP-LOG | 20.000.000 |
| Participant MP-RET | 10.000.000 |
| Participant MP-SVC | 15.000.000 |
| **Tổng tiền tại ngân hàng** | **345.000.000** |

Kiểm tra theo góc nhìn nhóm:

\[
\text{Tiền cuối nhóm}
=450.000.000+145.000.000-250.000.000
=345.000.000\text{ VND}
\]

Trong đó 450 triệu là tổng số dư đầu ngày của bốn tài khoản; 145 triệu là tiền vào từ bên ngoài; 250 triệu là tiền ra bên ngoài. Sweep nội bộ không làm tăng hoặc giảm tổng tiền của nhóm.

## 5. Nguồn dữ liệu dùng để đối chiếu

### 5.1. Sao kê từng đơn vị

Sao kê của mỗi participant cần có:

- Số dư đầu ngày và cuối ngày.
- Giao dịch tiền vào/ra trong ngày.
- Giao dịch sweep riêng với mã tham chiếu.
- Ngày giao dịch, ngày hạch toán và ngày giá trị.
- Số tiền, đồng tiền, chiều Nợ/Có.
- Số dư sau từng giao dịch nếu ngân hàng cung cấp.
- Trạng thái giao dịch bị đảo, trả về hoặc điều chỉnh.

Sao kê phải được xác định đúng tài khoản và đúng pháp nhân. Không ghép sao kê của hai đơn vị chỉ vì cùng chủ sở hữu tập đoàn.

### 5.2. Sao kê tài khoản master

Sao kê master phản ánh:

- Số dư đầu ngày.
- Các khoản thu/chi bên ngoài của công ty mẹ.
- Tiền sweep nhận từ participant.
- Tiền cấp xuống participant nếu có.
- Phí cash pool, lãi hoặc khoản điều chỉnh.
- Số dư cuối ngày.

Nếu ngân hàng gộp nhiều sweep thành một dòng tổng, cần báo cáo chi tiết đi kèm để phân rã dòng tổng về từng participant và mã lệnh.

### 5.3. Báo cáo cash pool của ngân hàng

Báo cáo cash pool là nguồn giải thích quy tắc tính sweep và trạng thái xử lý:

| Trường dữ liệu | Ý nghĩa |
|---|---|
| Pool ID | Nhận diện nhóm cash pool |
| Participant ID | Pháp nhân/tài khoản đơn vị |
| Master account | Tài khoản trung tâm |
| Sweep instruction ID | Mã chỉ thị nghiệp vụ |
| Bank transaction reference | Mã giao dịch ngân hàng |
| Opening/available balance | Số dư dùng để tính sweep |
| Target balance | Số dư mục tiêu |
| Sweep amount | Số tiền dự kiến hoặc thực tế chuyển |
| Debit/credit status | Trạng thái ghi Nợ/Ghi Có |
| Booking date | Ngày hạch toán |
| Value date | Ngày giá trị |
| Return/reversal reference | Mã giao dịch trả về/đảo nếu có |

### 5.4. Nhật ký lệnh và phê duyệt của doanh nghiệp

Treasury cần lưu:

- Lệnh sweep dự kiến và phiên bản tham số mục tiêu.
- Người lập, người duyệt và thời điểm duyệt.
- Giới hạn theo participant và giới hạn tổng.
- Thời điểm cut-off.
- Mã lệnh gửi ngân hàng.
- Kết quả phản hồi và các lần gửi lại.
- Điều chỉnh thủ công, lý do và người phê duyệt.

Nhật ký lệnh của doanh nghiệp giúp giải thích vì sao số tiền sweep được tính như vậy; sao kê ngân hàng mới là bằng chứng về dòng tiền thực tế.

## 6. Quy trình đối chiếu dòng tiền tập trung với sao kê từng đơn vị

### 6.1. Chốt đúng phạm vi đối chiếu

Trước khi ghép giao dịch, xác định:

- Ngày kinh doanh và múi giờ.
- Ngày hạch toán và ngày giá trị.
- Đồng tiền.
- Tài khoản master và danh sách participant có hiệu lực.
- Thời điểm cut-off.
- Loại cash pool và số dư mục tiêu áp dụng trong ngày.
- Phiên bản sao kê và số thứ tự file/bản ghi.

Không đối chiếu số dư cuối ngày của đơn vị với báo cáo cash pool trước cut-off nếu hai nguồn dùng mốc thời gian khác nhau.

### 6.2. Kiểm tra số dư đầu và cuối từng participant

Với mỗi đơn vị:

1. Đối chiếu số dư đầu ngày trên sao kê với số dư cuối ngày trước.
2. Cộng các khoản ghi Có và trừ các khoản ghi Nợ trong ngày.
3. Xác định số dư ngay trước sweep.
4. Trừ số tiền sweep đã ghi Nợ thực tế.
5. Đối chiếu số dư sau sweep với số dư mục tiêu.
6. Giải thích khoản chênh lệch do giao dịch sau cut-off, khoản giữ, phí hoặc giao dịch chưa rõ.

Không dùng số tiền sweep dự kiến để thay cho số tiền sweep đã ghi sổ.

### 6.3. Đối chiếu từng lệnh sweep

Với mỗi chỉ thị, ghép ba nguồn:

| Nguồn | Bằng chứng cần khớp |
|---|---|
| Nhật ký treasury | Mã lệnh, participant, master, số tiền dự kiến, ngày và phê duyệt |
| Sao kê participant | Dòng ghi Nợ hoặc ghi Có của tài khoản đơn vị |
| Sao kê master | Dòng ghi Có hoặc ghi Nợ đối ứng trên tài khoản chủ |
| Báo cáo cash pool | Trạng thái, mã ngân hàng, ngày giá trị và chi tiết lệnh |

Một lệnh sweep thu về master thường có:

- Sao kê participant: ghi Nợ tài khoản đơn vị.
- Sao kê master: ghi Có tài khoản master.
- Báo cáo cash pool: trạng thái hoàn tất hoặc trạng thái trung gian có giải thích.

Một lệnh cấp tiền xuống participant có chiều ngược lại:

- Sao kê master: ghi Nợ tài khoản chủ.
- Sao kê participant: ghi Có tài khoản đơn vị.
- Báo cáo cash pool: ghi nhận lệnh cấp tiền và participant nhận.

### 6.4. Kiểm tra tổng tiền

Sau khi ghép từng lệnh:

\[
\text{Tổng sweep theo participant}
=\text{Tổng sweep theo master}
\]

Đẳng thức này áp dụng cho cùng phạm vi giao dịch đã hoàn tất và cùng ngày giá trị. Nếu có giao dịch đang chuyển, giao dịch chờ qua đêm, phí hoặc điều chỉnh, phải tách thành các dòng đối chiếu riêng thay vì ép tổng hai sao kê bằng nhau.

### 6.5. Phân loại chênh lệch

Mỗi chênh lệch phải có một trạng thái:

- Khớp.
- Chờ ghi sổ phía participant.
- Chờ ghi sổ phía master.
- Tiền đang chuyển.
- Sai số tiền.
- Sai tài khoản/pháp nhân.
- Sai ngày giá trị.
- Thiếu giao dịch.
- Giao dịch trùng.
- Giao dịch bị đảo/trả về.
- Phí/lãi chưa được phân loại.
- Chờ ngân hàng xác nhận.

Không gộp mọi chênh lệch vào một khoản “sai lệch cash pool” mà không có mã lệnh, chủ xử lý và thời hạn.

## 7. Ca đối chiếu mẫu ngày 30/06/2027

### 7.1. Nhật ký lệnh dự kiến

Treasury lập ba lệnh sweep theo target balancing:

| Mã lệnh | Participant | Tài khoản đích | Số tiền | Số dư mục tiêu |
|---|---|---|---:|---:|
| SWP-LOG-3006-01 | MP-LOG | MP-HQ | 50.000.000 | 20.000.000 |
| SWP-RET-3006-01 | MP-RET | MP-HQ | 55.000.000 | 10.000.000 |
| SWP-SVC-3006-01 | MP-SVC | MP-HQ | 20.000.000 | 15.000.000 |
| **Tổng** | | | **125.000.000** | |

Mỗi lệnh có mã riêng, dù cùng nhóm pool và cùng tài khoản master. Người duyệt đã phê duyệt ba lệnh theo chính sách cash pool.

### 7.2. Sao kê participant

Sao kê cuối ngày của ba đơn vị:

| Participant | Số dư đầu | Thu/chi hoạt động thuần | Sweep ghi Nợ | Số dư cuối |
|---|---:|---:|---:|---:|
| MP-LOG | 120.000.000 | -50.000.000 | -50.000.000 | 20.000.000 |
| MP-RET | 30.000.000 | +35.000.000 | -55.000.000 | 10.000.000 |
| MP-SVC | 100.000.000 | -65.000.000 | -20.000.000 | 15.000.000 |

Thu/chi hoạt động thuần bằng tiền vào trừ tiền ra trong ngày. Ví dụ MP-LOG có 40 triệu tiền vào và 90 triệu tiền ra, nên hoạt động thuần là âm 50 triệu.

### 7.3. Sao kê master và trạng thái sweep

Giả sử sao kê master ngày 30/06 thể hiện:

Số dư đầu ngày: **200.000.000 VND**

| Nội dung | Ghi Nợ | Ghi Có |
|---|---:|---:|
| Thu tiền khách hàng bên ngoài | | 5.000.000 |
| Thanh toán nhà cung cấp | 30.000.000 | |
| Nhận sweep MP-LOG | | 50.000.000 |
| Nhận sweep MP-SVC | | 20.000.000 |

Số dư cuối ngày theo sao kê: **245.000.000 VND**.

Sao kê master chưa có dòng ghi Có 55 triệu của MP-RET. Báo cáo cash pool cho thấy:

| Mã lệnh | Participant đã ghi Nợ | Master đã ghi Có | Trạng thái |
|---|---:|---:|---|
| SWP-LOG-3006-01 | 50.000.000 | 50.000.000 | Hoàn tất |
| SWP-RET-3006-01 | 55.000.000 | 0 | Đã ghi Nợ participant, chờ ghi Có master |
| SWP-SVC-3006-01 | 20.000.000 | 20.000.000 | Hoàn tất |
| **Tổng** | **125.000.000** | **70.000.000** | **55.000.000 đang chuyển** |

### 7.4. Xử lý khoản 55 triệu đang chuyển

Không kết luận lệnh MP-RET thất bại chỉ vì master chưa có dòng ghi Có trong sao kê cùng ngày. Cần:

1. Tra cứu mã SWP-RET-3006-01 trên báo cáo cash pool.
2. Kiểm tra sao kê MP-RET có bút toán Nợ 55 triệu hay không.
3. Kiểm tra trạng thái xử lý và mã tham chiếu ngân hàng.
4. Xác nhận ngày giá trị dự kiến của khoản ghi Có tại master.
5. Ghi nhận khoản 55 triệu là tiền đang chuyển/đối chiếu chờ nếu quy định kế toán cho phép.
6. Không tạo lại một lệnh sweep mới chỉ để làm cho số liệu master bằng báo cáo participant.

Ngày 01/07, master ghi Có 55 triệu với cùng mã tham chiếu. Khi đó:

- Khoản tiền đang chuyển được tất toán.
- Lệnh SWP-RET-3006-01 chuyển sang hoàn tất.
- Không ghi nhận thêm một khoản sweep mới.
- Báo cáo ngày 30/06 vẫn giữ dấu vết giao dịch chờ; báo cáo ngày 01/07 ghi nhận việc hoàn tất theo ngày giá trị/hạch toán thực tế.

### 7.5. Đối chiếu tổng tiền của nhóm

Cuối ngày 30/06:

| Thành phần | Số tiền |
|---|---:|
| Master theo sao kê | 245.000.000 |
| MP-LOG | 20.000.000 |
| MP-RET | 10.000.000 |
| MP-SVC | 15.000.000 |
| Tiền đang chuyển từ MP-RET về master | 55.000.000 |
| **Tổng tiền và tiền đang chuyển** | **345.000.000** |

Tổng này khớp với số tiền cuối ngày theo hoạt động bên ngoài:

\[
450.000.000+145.000.000-250.000.000
=345.000.000\text{ VND}
\]

Ngày 01/07 khi master nhận 55 triệu, số dư master tăng lên 300 triệu nếu không có giao dịch khác; khoản tiền đang chuyển giảm về 0. Tổng tiền của nhóm không tăng thêm 55 triệu lần nữa.

## 8. Đối chiếu số dư từng đơn vị

### 8.1. Công thức số dư participant

\[
\begin{aligned}
\text{Số dư cuối participant}={}&
\text{Số dư đầu ngày}\\
&+\text{Tiền vào bên ngoài}\\
&-\text{Tiền ra bên ngoài}\\
&-\text{Sweep về master}\\
&+\text{Sweep nhận từ master}\\
&\pm\text{Điều chỉnh hợp lệ}
\end{aligned}
\]

Với MP-LOG:

\[
120.000.000+40.000.000-90.000.000-50.000.000
=20.000.000
\]

Với MP-RET:

\[
30.000.000+80.000.000-45.000.000-55.000.000
=10.000.000
\]

Với MP-SVC:

\[
100.000.000+20.000.000-85.000.000-20.000.000
=15.000.000
\]

### 8.2. So sánh với số dư mục tiêu

| Đơn vị | Số dư cuối theo sao kê | Mục tiêu | Chênh lệch |
|---|---:|---:|---:|
| MP-LOG | 20.000.000 | 20.000.000 | 0 |
| MP-RET | 10.000.000 | 10.000.000 | 0 |
| MP-SVC | 15.000.000 | 15.000.000 | 0 |

Nếu số dư participant không bằng mục tiêu, kiểm tra:

- Giao dịch đến sau cut-off.
- Khoản giữ hoặc phong tỏa không được sweep.
- Lệnh sweep bị từ chối hoặc chưa ghi sổ.
- Lệnh sweep một phần do giới hạn.
- Giao dịch chuyển tiền ngoài được ghi sổ đồng thời.
- Sai ngày giá trị hoặc sai phiên bản số dư mục tiêu.

Không điều chỉnh số dư tài khoản chỉ để ép khớp mục tiêu nếu chưa có giao dịch và căn cứ hợp lệ.

## 9. Đối chiếu sao kê master

### 9.1. Công thức số dư master

\[
\begin{aligned}
\text{Số dư master cuối ngày}={}&
\text{Số dư đầu ngày}\\
&+\text{Thu bên ngoài}\\
&-\text{Chi bên ngoài}\\
&+\text{Sweep nhận từ participant}\\
&-\text{Sweep cấp cho participant}\\
&-\text{Phí/lãi bị ghi Nợ}\\
&+\text{Lãi được ghi Có}\\
&\pm\text{Điều chỉnh hợp lệ}
\end{aligned}
\]

Trong ví dụ ngày 30/06, master nhận 70 triệu đã ghi sổ, chưa nhận 55 triệu đang chuyển:

\[
200.000.000+5.000.000-30.000.000+70.000.000
=245.000.000\text{ VND}
\]

Nếu cả ba sweep đã ghi Có, số dư master là 300 triệu.

### 9.2. Khi master ghi một dòng tổng

Ngân hàng có thể ghi một dòng Có tổng 125 triệu trên sao kê master, trong khi báo cáo chi tiết có ba lệnh 50, 55 và 20 triệu.

Khi đó:

- Ghép dòng tổng với batch ID hoặc mã tổng hợp của ngân hàng.
- Đối chiếu báo cáo chi tiết để phân bổ về ba participant.
- Kiểm tra tổng các lệnh chi tiết bằng dòng tổng 125 triệu.
- Không ghép toàn bộ dòng 125 triệu với một participant duy nhất.

### 9.3. Khi master có nhiều dòng giống số tiền

Hai đơn vị có thể sweep cùng 20 triệu hoặc cùng 50 triệu. Cần dùng mã tham chiếu, tài khoản nguồn, tài khoản đích và ngày giá trị để phân biệt. Không ghép theo số tiền gần nhất hoặc theo thứ tự dòng sao kê nếu chưa có khóa đối chiếu đáng tin cậy.

## 10. Phân biệt giao dịch sweep bị gửi lại và hai sweep hợp lệ

### 10.1. Một lệnh bị gửi lại

Treasury gửi lệnh SWP-LOG-3006-01 chuyển 50 triệu từ MP-LOG về MP-HQ. Kênh phản hồi timeout, nên hệ thống gửi lại cùng lệnh và cùng mã tham chiếu.

Đây vẫn là một lệnh sweep:

- Nếu participant đã bị ghi Nợ 50 triệu và master đã ghi Có 50 triệu, trả trạng thái hoàn tất; không chuyển thêm.
- Nếu participant đã bị ghi Nợ nhưng master chưa ghi Có, tiếp tục tra cứu lệnh gốc; không phát hành lệnh thứ hai.
- Nếu ngân hàng xác nhận lệnh chưa thực hiện và chưa có bút toán, có thể gửi lại cùng chỉ thị theo quy trình.
- Nếu kết quả chưa rõ, giữ trạng thái đang đối soát; không tạo mã mới để thử lại.

### 10.2. Hai lệnh sweep hợp lệ cùng trừ một tài khoản

MP-LOG có thể có hai chỉ thị độc lập:

| Thuộc tính | Lệnh A | Lệnh B |
|---|---|---|
| Mã lệnh | SWP-LOG-3006-01 | SWP-LOG-3006-02 |
| Mục đích | Sweep phần vượt mục tiêu lúc cut-off chính | Sweep khoản thu bổ sung sau cut-off theo thỏa thuận |
| Số tiền | 20.000.000 | 15.000.000 |
| Phê duyệt | Đã duyệt riêng | Đã duyệt riêng |
| Tài khoản nguồn | 900-100-001 | 900-100-001 |
| Tài khoản đích | 900-000-001 | 900-000-001 |

Nếu hai lệnh thực sự độc lập, nằm trong ủy quyền, hạn mức và số dư khả dụng, ngân hàng ghi Nợ tổng 35 triệu. Mỗi lệnh có bút toán và tham chiếu riêng.

Ngược lại, nếu lệnh A được gửi lại ba lần cùng mã SWP-LOG-3006-01, chỉ có một hiệu lực ghi Nợ 20 triệu.

### 10.3. Không nhận diện trùng chỉ bằng số tiền và tài khoản

Không kết luận trùng chỉ vì:

- Cùng tài khoản participant.
- Cùng tài khoản master.
- Cùng số tiền.
- Cùng ngày.
- Cùng chiều chuyển.

Phải đối chiếu mã chỉ thị, batch ID, người duyệt, mục đích, ngày giá trị và kết quả ghi sổ. Hai lệnh 20 triệu khác mã và được phê duyệt riêng có thể là hai lệnh hợp lệ.

## 11. Quyền phê duyệt và hạn mức cash pool

### 11.1. Quyền tạo và duyệt lệnh

Thỏa thuận cash pool cần xác định:

- Pháp nhân nào được tham gia.
- Tài khoản nào được sweep.
- Ai được lập lệnh và ai được duyệt.
- Có yêu cầu hai cấp duyệt hay không.
- Có được sweep tự động theo tham số đã ký hay phải duyệt từng lần.
- Ai được thay đổi số dư mục tiêu và thời điểm cut-off.
- Ai được tạm dừng hoặc hủy cash pool.

Người có quyền tra cứu sao kê không mặc nhiên có quyền tạo hoặc duyệt lệnh sweep. Một thay đổi tài khoản đích hoặc số dư mục tiêu phải được phê duyệt theo thẩm quyền.

### 11.2. Hạn mức

Ngân hàng cần kiểm tra đồng thời:

- Hạn mức mỗi lệnh.
- Hạn mức tổng theo participant trong ngày.
- Hạn mức tổng của cash pool.
- Hạn mức cấp tiền từ master xuống participant.
- Số dư khả dụng tại tài khoản nguồn.
- Hạn mức thấu chi hoặc tài trợ nếu được cấp riêng.

Không lấy số dư mục tiêu làm hạn mức cấp tín dụng. Nếu participant thiếu 40 triệu so với mục tiêu nhưng không có hạn mức cấp tiền, ngân hàng không tự động cho vay 40 triệu.

### 11.3. Thay đổi tham số giữa ngày

Nếu treasury đổi số dư mục tiêu MP-LOG từ 20 triệu lên 30 triệu:

- Xác định người yêu cầu và người duyệt thay đổi.
- Xác định thời điểm bắt đầu hiệu lực.
- Giữ phiên bản tham số đã dùng để tính lệnh trước đó.
- Lệnh đã được tạo/phê duyệt không tự thay đổi số tiền nếu chưa có quy trình sửa/hủy.
- Đối chiếu các lệnh sau thay đổi theo mục tiêu mới.

Không áp dụng hồi tố tham số mới cho lệnh đã ghi sổ.

## 12. Bút toán và quan hệ giữa các pháp nhân

### 12.1. Sweep từ participant về master

Giả sử MP-LOG sweep 50 triệu về MP-HQ. Nếu đây là hai pháp nhân riêng và thỏa thuận quy định ghi nhận số dư phải thu/phải trả nội bộ:

**Sổ MP-LOG:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu công ty mẹ/tài khoản cash pool | 50.000.000 | |
| Tiền gửi ngân hàng | | 50.000.000 |

**Sổ MP-HQ:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi ngân hàng | 50.000.000 | |
| Phải trả MP-LOG/tài khoản cash pool | | 50.000.000 |

Khoản sweep không phải doanh thu của công ty mẹ hoặc chi phí của công ty con. Đây là biến động tiền và số dư phải thu/phải trả nội bộ theo thỏa thuận.

Nếu các tài khoản thuộc cùng một pháp nhân, không ghi nhận khoản phải thu/phải trả giữa hai pháp nhân. Chỉ ghi nhận chuyển dịch giữa các tài khoản ngân hàng và mã đơn vị quản lý nội bộ.

### 12.2. Sweep từ master xuống participant

Khi MP-HQ cấp 25 triệu cho MP-SVC:

**Sổ MP-HQ:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu MP-SVC/tài khoản cash pool | 25.000.000 | |
| Tiền gửi ngân hàng | | 25.000.000 |

**Sổ MP-SVC:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi ngân hàng | 25.000.000 | |
| Phải trả MP-HQ/tài khoản cash pool | | 25.000.000 |

### 12.3. Phí và lãi cash pool

Phí quản lý cash pool, lãi trên số dư nội bộ hoặc lãi tài trợ phải được ghi riêng:

- Có hợp đồng/biểu phí hoặc thỏa thuận nội bộ.
- Có cơ sở tính và kỳ tính.
- Có lãi suất, số ngày và số dư tính lãi nếu áp dụng.
- Có phê duyệt và chứng từ.
- Được đối chiếu giữa bên thu và bên trả.

Không gộp phí/lãi vào số tiền sweep gốc nếu sao kê thể hiện chúng là giao dịch riêng. Nếu ngân hàng khấu trừ phí trực tiếp, phải có dòng phí hoặc thông tin tham chiếu để giải thích chênh lệch.

### 12.4. Loại trừ nội bộ khi hợp nhất

Trong báo cáo hợp nhất của tập đoàn:

- Số dư tiền gửi ở các tài khoản ngân hàng vẫn là tiền của nhóm.
- Khoản phải thu của participant và khoản phải trả của master được đối chiếu và loại trừ nội bộ theo chính sách hợp nhất.
- Sweep không làm tăng tổng tiền của nhóm.
- Phí/lãi giữa các pháp nhân cần được xử lý theo quy tắc hợp nhất và thỏa thuận liên quan.

Không cộng số tiền sweep vào doanh thu hoặc tổng dòng tiền bên ngoài của tập đoàn.

## 13. Phí, lãi và đồng tiền

### 13.1. Phí ngân hàng

Nếu ngân hàng thu phí sweep 100.000 VND từ master:

- Sao kê master có dòng ghi Nợ phí 100.000.
- Báo cáo cash pool hoặc biểu phí xác định dịch vụ và kỳ thu.
- Sổ kế toán ghi nhận chi phí phí ngân hàng theo chính sách.
- Số dư master giảm 100.000.
- Không phân bổ ngược khoản phí vào participant nếu thỏa thuận quy định công ty mẹ chịu phí.

Nếu phí được phân bổ cho từng participant, cần bảng phân bổ, căn cứ tính và tổng phân bổ bằng phí ngân hàng đã thu.

### 13.2. Lãi trên số dư

Nếu ngân hàng tính lãi trên số dư master hoặc số dư ròng của pool:

- Xác định số dư đủ điều kiện theo từng ngày giá trị.
- Phân biệt số dư thực tế với tiền đang chuyển.
- Áp dụng lãi suất và bậc số dư theo thỏa thuận.
- Đối chiếu kỳ tính, số ngày và cách làm tròn.
- Không tính lãi trùng trên cùng một khoản tiền ở cả participant và master nếu quy tắc pooling quy định chỉ tính ở cấp nhóm.

### 13.3. Cash pool nhiều đồng tiền

Nếu các participant có tài khoản VND, USD và EUR:

- Đối chiếu riêng số dư và giao dịch theo từng đồng tiền.
- Không cộng trực tiếp số tiền khác đồng tiền.
- Ghi nhận tỷ giá, thời điểm tỷ giá và quy tắc quy đổi nếu có chuyển đổi.
- Tách chênh lệch tỷ giá khỏi chênh lệch số tiền sweep.
- Kiểm tra tài khoản đích có được phép nhận đồng tiền đó không.

Ví dụ, 10.000 USD được sweep vào tài khoản USD master là giao dịch USD; chỉ khi có giao dịch chuyển đổi sang VND mới phát sinh số VND tương ứng theo tỷ giá áp dụng. Không tự quy đổi khi đối chiếu tổng số dư.

## 14. Ngoại lệ và cách xử lý

| Tình huống | Cách xử lý | Tác động/đầu ra |
|---|---|---|
| Participant ghi Nợ, master chưa ghi Có | Tra cứu mã lệnh, xác nhận trạng thái và ngày giá trị | Theo dõi tiền đang chuyển |
| Master ghi Có, participant chưa ghi Nợ | Kiểm tra giao dịch đảo chiều hoặc nguồn tiền | Không tự ghép với lệnh khác |
| Sweep bị từ chối trước ghi sổ | Giữ nguyên số dư participant, ghi lý do từ chối | Không ghi nhận sweep hoàn tất |
| Sweep bị gửi lại cùng mã | Tra cứu lệnh gốc và trả trạng thái | Không ghi Nợ/Có lần hai |
| Hai sweep khác mã cùng số tiền | Kiểm tra hai chỉ thị và phê duyệt riêng | Có thể là hai giao dịch hợp lệ |
| Số dư sau sweep không bằng target | Kiểm tra giao dịch sau cut-off, hold, limit và lệnh lỗi | Ghi nhận chênh lệch có nguyên nhân |
| Participant vượt giới hạn sweep | Từ chối hoặc chỉ xử lý phần được phép nếu hợp đồng cho phép | Phần còn lại ở participant |
| Tài khoản bị phong tỏa | Dừng sweep theo phạm vi phong tỏa | Không chuyển tiền trái căn cứ |
| Ủy quyền cash pool hết hạn | Không tạo lệnh mới | Chờ gia hạn hợp lệ |
| Tham số target bị thay đổi | Dùng phiên bản có hiệu lực tại thời điểm lệnh | Giữ lịch sử tham số |
| Sao kê master gộp nhiều sweep | Dùng batch ID và báo cáo chi tiết | Phân rã dòng tổng theo participant |
| File sao kê được tải lại | Dùng số thứ tự file và mã giao dịch để nhận diện bản sao | Không nhân đôi dòng tiền |
| Giao dịch bị trả về | Ghi bút toán hoàn/đảo có tham chiếu | Khôi phục số dư theo ngày giá trị |
| Phí bị khấu trừ nhưng thiếu thông tin | Yêu cầu chi tiết phí từ ngân hàng | Theo dõi khoản chưa phân loại |
| Sai pháp nhân/tài khoản đích | Dừng phân bổ, tra soát và điều chỉnh có phê duyệt | Không tự sửa dòng sao kê |
| Khác ngày giá trị | Đối chiếu theo ngày giá trị và trạng thái chuyển tiền | Có thể phát sinh khoản đang chuyển |
| Lệnh hai lần cùng tài khoản và cùng ngày | Kiểm tra mã, mục đích, phê duyệt và số dư | Phân biệt retry với lệnh độc lập |

## 15. Đối soát cuối ngày

### 15.1. Bộ đối chiếu tối thiểu

Cuối ngày, treasury và kế toán phải đối chiếu:

1. Số dư đầu/cuối ngày của từng participant.
2. Tiền vào/ra bên ngoài của từng participant.
3. Số tiền sweep dự kiến theo target.
4. Số tiền sweep đã ghi Nợ ở participant.
5. Số tiền sweep đã ghi Có ở master.
6. Các lệnh đang chuyển hoặc chờ qua ngày.
7. Số dư đầu/cuối ngày của master.
8. Phí/lãi/điều chỉnh trên master.
9. Số dư phải thu/phải trả nội bộ giữa các pháp nhân.
10. Mã giao dịch bị đảo, trả về hoặc gửi lại.

### 15.2. Bảng đối chiếu mẫu

| Mã lệnh | Đơn vị ghi Nợ | Master ghi Có | Chênh lệch | Trạng thái |
|---|---:|---:|---:|---|
| SWP-LOG-3006-01 | 50.000.000 | 50.000.000 | 0 | Khớp |
| SWP-RET-3006-01 | 55.000.000 | 0 | 55.000.000 | Đang chuyển, chờ master |
| SWP-SVC-3006-01 | 20.000.000 | 20.000.000 | 0 | Khớp |
| **Tổng** | **125.000.000** | **70.000.000** | **55.000.000** | **Còn tiền đang chuyển** |

Khoản 55 triệu không được ghi nhận là thất thoát hoặc sweep thất bại khi ngân hàng xác nhận đang xử lý và có mã tham chiếu. Tuy nhiên, khoản này vẫn phải nằm trong danh sách chờ đến khi có bút toán đối ứng hoặc kết quả từ chối/hoàn.

### 15.3. Kiểm tra số dư tiền và tiền đang chuyển

\[
\begin{aligned}
\text{Tổng tiền nhóm cuối ngày}={}&
\text{Số dư master}\\
&+\sum\text{Số dư participant}\\
&+\text{Tiền đang chuyển về master}\\
&-\text{Tiền đang chuyển xuống participant}
\end{aligned}
\]

Khi tính tổng tài sản tiền của nhóm, chỉ cộng tiền đang chuyển nếu có căn cứ ghi nhận phù hợp và tránh cộng trùng với số dư đã ghi sổ ở tài khoản nguồn/đích.

### 15.4. Kiểm tra tài khoản nội bộ

Với các pháp nhân khác nhau:

- Số dư phải thu của participant từ master phải khớp số dư phải trả của master cho participant, sau khi xét tiền đang chuyển và các khoản điều chỉnh.
- Số dư phải thu của master từ participant phải khớp số dư phải trả của participant cho master khi có sweep cấp xuống.
- Chênh lệch phải được phân loại theo mã giao dịch, ngày giá trị, phí/lãi hoặc điều chỉnh.

Không bù trừ chéo số dư phải thu/phải trả của hai participant nếu thỏa thuận không cho phép.

### 15.5. Kiểm soát tồn đọng

Mỗi khoản đang chuyển hoặc chưa đối chiếu phải có:

- Mã lệnh sweep.
- Participant và master liên quan.
- Số tiền/đồng tiền.
- Ngày tạo, ngày hạch toán, ngày giá trị.
- Trạng thái ngân hàng.
- Bằng chứng sao kê.
- Đơn vị/người xử lý.
- Thời hạn xử lý.
- Kết quả cuối cùng và mã bút toán điều chỉnh nếu có.

## 16. Tải cao và yêu cầu độ trễ

Cuối ngày, hàng trăm hoặc hàng nghìn participant có thể cùng chạy sweep. Yêu cầu nghiệp vụ gồm:

- Tính target từ số dư đúng tại thời điểm cut-off.
- Không dùng số dư cũ nếu đã có giao dịch hoặc khoản giữ mới.
- Mỗi lệnh sweep có mã duy nhất và tra cứu được trên tất cả báo cáo.
- Retry cùng mã không tạo bút toán lần hai.
- Hai lệnh độc lập có mã khác nhau được kiểm tra số dư và hạn mức riêng.
- Tổng sweep theo participant phải giải thích được tổng ghi Có ở master cộng các khoản đang chuyển.
- File sao kê tải lại không nhân đôi giao dịch.
- Trạng thái ghi Nợ participant và ghi Có master phải được cập nhật riêng.
- Tiền đang chuyển qua ngày phải được đưa vào danh sách theo dõi và đối soát tiếp.
- Việc chốt sổ không được tự coi giao dịch chưa rõ là thất bại hoặc thành công.

Có thể đặt mục tiêu tham chiếu p95 dưới 3 giây cho truy vấn trạng thái một lệnh sweep và p99 dưới 8 giây cho tra cứu chi tiết cash pool trong điều kiện tải bình thường. Có thể đặt mục tiêu hoàn tất sweep batch trong cửa sổ cut-off đã thỏa thuận, ví dụ 15 phút cho nhóm mẫu. Đây là giả định SLA đào tạo, không phải chuẩn chung cho mọi ngân hàng; SLA thực tế phụ thuộc số participant, kênh thanh toán và thỏa thuận.

Nếu batch chưa hoàn tất khi đến giờ chốt, báo cáo phải tách số đã ghi sổ, số đang chuyển và số chưa gửi. Không điều chỉnh số dư hoặc tạo lệnh sweep thay thế chỉ để báo cáo tổng master khớp ngay.

## 17. Tình huống thực hành

### 17.1. Đề bài

Dựa trên nhóm cash pool Minh Phát ngày 30/06/2027:

1. MP-HQ có số dư đầu ngày 200 triệu, tiền vào bên ngoài 5 triệu, tiền ra bên ngoài 30 triệu.
2. MP-LOG có số dư đầu 120 triệu, thu 40 triệu, chi 90 triệu, target 20 triệu.
3. MP-RET có số dư đầu 30 triệu, thu 80 triệu, chi 45 triệu, target 10 triệu.
4. MP-SVC có số dư đầu 100 triệu, thu 20 triệu, chi 85 triệu, target 15 triệu.
5. Ba participant được phép sweep về master theo thỏa thuận.
6. Sao kê master có dòng nhận 50 triệu từ MP-LOG và 20 triệu từ MP-SVC.
7. Sao kê MP-RET ghi Nợ 55 triệu, nhưng sao kê master chưa có dòng ghi Có; báo cáo ngân hàng thể hiện lệnh đang chờ ghi Có.

Yêu cầu:

- Tính số dư trước sweep của từng participant.
- Tính số tiền sweep theo target và số dư sau sweep.
- Tính số dư master theo sao kê hiện có và số dư master dự kiến khi sweep hoàn tất.
- Xác định khoản chênh lệch 55 triệu thuộc trạng thái nào.
- Đối chiếu tổng tiền của nhóm cuối ngày, bao gồm khoản đang chuyển.
- Nêu bằng chứng cần có trước khi đóng khoản chênh lệch.
- Phân biệt việc gửi lại lệnh MP-RET cùng mã với một lệnh sweep độc lập mới.

### 17.2. Hướng dẫn tự đối chiếu

Số dư trước sweep:

- MP-LOG: 120 + 40 - 90 = 70 triệu.
- MP-RET: 30 + 80 - 45 = 65 triệu.
- MP-SVC: 100 + 20 - 85 = 35 triệu.

Sweep:

- MP-LOG: 70 - 20 = 50 triệu.
- MP-RET: 65 - 10 = 55 triệu.
- MP-SVC: 35 - 15 = 20 triệu.
- Tổng sweep dự kiến: 125 triệu.

Master:

- Đã nhận 70 triệu theo sao kê.
- 55 triệu MP-RET đã ghi Nợ participant nhưng chờ ghi Có master.
- Số dư master theo sao kê ngày 30/06: 245 triệu.
- Số dư master khi nhận đủ sweep, giả định không có giao dịch khác: 300 triệu.

Tổng tiền cuối nhóm:

- Master theo sao kê: 245 triệu.
- Ba participant: 45 triệu.
- Tiền đang chuyển: 55 triệu.
- Tổng: 345 triệu.

Khi master ghi Có 55 triệu cùng mã tham chiếu vào ngày tiếp theo, tất toán khoản đang chuyển; không tạo thêm một lệnh sweep.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| POOL-01 | Participant có target balance | Tính đúng phần vượt/thiếu so với mục tiêu |
| POOL-02 | Zero balancing | Đưa số dư về 0 theo phạm vi thỏa thuận |
| POOL-03 | Notional pooling | Không tạo bút toán chuyển tiền vật lý nếu không có dòng tiền |
| POOL-04 | Participant không có ủy quyền hiệu lực | Không thực hiện sweep |
| POOL-05 | Thay đổi target balance | Có người duyệt, thời điểm hiệu lực và phiên bản tham số |
| BAL-01 | MP-LOG: 120 + 40 - 90 | Số dư trước sweep 70 triệu |
| BAL-02 | MP-RET: 30 + 80 - 45 | Số dư trước sweep 65 triệu |
| BAL-03 | MP-SVC: 100 + 20 - 85 | Số dư trước sweep 35 triệu |
| BAL-04 | MP-LOG target 20 triệu | Sweep 50 triệu, còn 20 triệu |
| BAL-05 | MP-RET target 10 triệu | Sweep 55 triệu, còn 10 triệu |
| BAL-06 | MP-SVC target 15 triệu | Sweep 20 triệu, còn 15 triệu |
| BAL-07 | Tổng sweep ba participant | Tổng dự kiến 125 triệu |
| BAL-08 | Master đã nhận đủ sweep | Số dư master 300 triệu nếu không có giao dịch khác |
| BAL-09 | Tổng tiền nhóm | Tổng tiền cuối ngày 345 triệu |
| STMT-01 | Sao kê participant | Có số dư đầu/cuối và giao dịch sweep riêng |
| STMT-02 | Sao kê master gộp sweep thành dòng tổng | Phân rã theo batch ID và chi tiết participant |
| STMT-03 | File sao kê tải lại | Không nhân đôi giao dịch tài chính |
| MATCH-01 | Participant ghi Nợ 50 triệu, master ghi Có 50 triệu cùng mã | Khớp lệnh MP-LOG |
| MATCH-02 | Participant ghi Nợ 20 triệu, master ghi Có 20 triệu cùng mã | Khớp lệnh MP-SVC |
| MATCH-03 | MP-RET ghi Nợ 55 triệu, master chưa ghi Có | Ghi nhận tiền đang chuyển, chưa đóng chênh lệch |
| MATCH-04 | Master nhận 55 triệu ngày tiếp theo cùng mã | Tất toán khoản đang chuyển, không tạo sweep mới |
| MATCH-05 | Hai participant sweep cùng số tiền | Ghép theo mã, tài khoản nguồn/đích và ngày giá trị |
| MATCH-06 | Sai ngày giá trị giữa hai sao kê | Phân loại timing, xác minh ngày giá trị |
| MATCH-07 | Phí cash pool bị ghi Nợ riêng | Đối chiếu biểu phí và ghi nhận riêng |
| IDEM-01 | Retry cùng mã lệnh sweep | Chỉ một hiệu lực tài chính |
| IDEM-02 | Hai lệnh sweep khác mã, phê duyệt riêng | Xử lý độc lập nếu đủ số dư và hạn mức |
| IDEM-03 | Cùng tài khoản, cùng số tiền, cùng ngày nhưng mã khác | Không tự kết luận trùng |
| IDEM-04 | Timeout sau khi participant đã bị ghi Nợ | Tra cứu lệnh gốc, không sweep lần hai |
| AUTH-01 | Người lập không có quyền duyệt | Không thực hiện trước khi đủ phê duyệt |
| AUTH-02 | Hạn mức participant bị vượt | Từ chối hoặc xử lý phần được phép theo hợp đồng |
| AUTH-03 | Participant thiếu tiền và không có hạn mức cấp | Không tự tạo số dư âm |
| LED-01 | Sweep giữa hai pháp nhân | Ghi phải thu/phải trả nội bộ theo thỏa thuận |
| LED-02 | Tài khoản thuộc cùng một pháp nhân | Không tạo phải thu/phải trả giữa hai pháp nhân |
| LED-03 | Sweep không có giao dịch bên ngoài | Không ghi thành doanh thu/chi phí |
| LED-04 | Phí/lãi cash pool | Có cơ sở tính và bút toán riêng |
| REC-01 | Đối chiếu số dư participant | Đầu + thu - chi - sweep về + sweep nhận ± điều chỉnh = cuối |
| REC-02 | Đối chiếu số dư master | Đầu + thu - chi + sweep nhận - sweep cấp ± phí/lãi = cuối |
| REC-03 | Tổng sweep participant và master | Khớp theo giao dịch hoàn tất, tách tiền đang chuyển |
| REC-04 | Đối chiếu nội bộ giữa các pháp nhân | Phải thu và phải trả khớp theo participant |
| REC-05 | Tiền đang chuyển qua ngày | Có mã, chủ xử lý, thời hạn và bằng chứng |
| REC-06 | Tổng tiền nhóm | Không cộng trùng khoản đã ghi sổ và tiền đang chuyển |
| PERF-01 | Nhiều participant sweep cùng cut-off | Từng lệnh được định danh và đối chiếu riêng |
| PERF-02 | Retry cùng mã trong batch | Không tạo bút toán lần hai |
| PERF-03 | Hai sweep độc lập cùng tài khoản | Kiểm tra lại số dư và hạn mức cho từng lệnh |
| PERF-04 | Batch chưa hoàn tất lúc chốt ngày | Tách số đã ghi sổ, đang chuyển và chưa gửi |
| PERF-05 | Tra cứu trạng thái cash pool | Đạt SLA p95/p99 đã thống nhất |

## 19. Kết luận mẫu đối chiếu

Ngày 30/06/2027, nhóm Minh Phát có ba participant với số dư trước sweep lần lượt là MP-LOG 70 triệu, MP-RET 65 triệu và MP-SVC 35 triệu. Theo target balance 20 triệu, 10 triệu và 15 triệu, số tiền sweep dự kiến về master lần lượt là 50 triệu, 55 triệu và 20 triệu, tổng 125 triệu.

Sao kê participant xác nhận cả ba tài khoản đã ghi Nợ tổng 125 triệu. Sao kê master mới ghi Có 70 triệu từ MP-LOG và MP-SVC; lệnh MP-RET 55 triệu có trạng thái đã ghi Nợ participant, đang chờ ghi Có master. Khoản 55 triệu được phân loại là tiền đang chuyển, có mã tham chiếu và tiếp tục theo dõi đến khi master ghi Có hoặc ngân hàng trả kết quả cuối cùng.

Số dư master theo sao kê ngày 30/06 là 245 triệu. Khi sweep hoàn tất, số dư master dự kiến là 300 triệu. Tổng tiền nhóm cuối ngày gồm master 245 triệu, participant 45 triệu và tiền đang chuyển 55 triệu, bằng 345 triệu; khớp với số dư đầu nhóm 450 triệu cộng tiền vào bên ngoài 145 triệu trừ tiền ra bên ngoài 250 triệu.

Lệnh sweep MP-RET được gửi lại cùng mã không tạo thêm một lần ghi Nợ. Nếu treasury tạo một lệnh sweep mới có mã riêng, được phê duyệt riêng và đủ số dư/hạn mức, đó là giao dịch độc lập phải đối chiếu riêng. Hồ sơ chỉ được đóng khi sao kê participant, sao kê master, báo cáo cash pool và số dư nội bộ giải thích cùng một kết quả.

## 20. Những điểm cần nhớ

- Cash pool vật lý tạo dòng tiền thực; notional pooling không mặc nhiên tạo bút toán chuyển tiền.
- Số dư mục tiêu là mức tiền giữ lại, không phải hạn mức tín dụng.
- Phải tính sweep từ số dư đủ điều kiện tại đúng thời điểm cut-off.
- Sao kê participant, sao kê master và báo cáo cash pool phải được đối chiếu theo mã lệnh.
- Participant ghi Nợ nhưng master chưa ghi Có có thể là tiền đang chuyển; cần giữ mã và theo dõi qua ngày.
- Không ép số dư master khớp bằng cách tạo lệnh sweep thay thế khi kết quả lệnh gốc chưa rõ.
- Một lệnh gửi lại cùng mã chỉ có một hiệu lực tài chính.
- Hai lệnh độc lập khác mã và có phê duyệt riêng có thể cùng trừ một tài khoản nếu đủ điều kiện.
- Không deduplicate chỉ theo số tiền, tài khoản hoặc ngày.
- Sweep giữa các pháp nhân cần đối chiếu phải thu/phải trả nội bộ; sweep không phải doanh thu/chi phí.
- Phí, lãi và tiền đang chuyển phải được phân loại riêng.
- Tổng tiền nhóm phải tính cả participant, master và tiền đang chuyển nhưng không cộng trùng.
- Chốt ngày phải tách giao dịch hoàn tất, đang chuyển và chưa gửi; mọi khoản tồn đọng có chủ xử lý và thời hạn.
