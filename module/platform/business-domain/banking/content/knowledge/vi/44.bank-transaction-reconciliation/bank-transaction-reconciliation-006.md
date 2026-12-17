# Một bên có giao dịch trong khi bên còn lại chưa ghi nhận

## 1. Bản chất nghiệp vụ

Trong thanh toán ngân hàng, một giao dịch thường được ghi nhận ở nhiều nơi: sổ tài khoản khách hàng, sổ cái ngân hàng, tài khoản thanh toán/Nostro, hệ thống bù trừ và sổ của ngân hàng đối tác. Các bên không nhất thiết ghi nhận cùng thời điểm. Một bên có thể đã ghi Nợ hoặc ghi Có trong khi bên còn lại chưa có dòng tương ứng.

Chênh lệch này có thể là:

- **Khác thời điểm ghi nhận:** giao dịch hợp lệ đã được gửi/được chấp nhận nhưng sao kê đối tác chưa đến hoặc chưa ghi sổ.
- **Thiếu bút toán nội bộ:** sao kê đối tác đã có dòng tiền nhưng sổ cái ngân hàng chưa ghi nhận.
- **Thiếu ghi nhận ở đối tác:** ngân hàng đã ghi sổ và gửi lệnh, nhưng đối tác chưa xác nhận hoặc chưa hạch toán.
- **Sai lệch thực sự:** sai số tiền, tài khoản, đồng tiền, ngày giá trị, mã tham chiếu hoặc giao dịch không có căn cứ.
- **Giao dịch trùng:** một chỉ thị bị gửi lại và tạo nhiều lần ghi nhận tài chính, hoặc một bản sao sao kê bị nhập nhiều lần.

Không phải mọi dòng chưa khớp đều là lỗi. Cũng không được coi mọi chênh lệch là timing difference để tự động bỏ qua. Mỗi khoản phải có mã giao dịch, bằng chứng từ từng bên, trạng thái, ngày giá trị, số tiền và người chịu trách nhiệm xử lý.

Khi đối soát phải phân biệt:

1. **Giao dịch đã ghi ở ngân hàng mình, đối tác chưa ghi:** giữ trạng thái chờ, tra cứu cùng mã, không gửi lệnh mới.
2. **Đối tác đã ghi, ngân hàng mình chưa ghi:** xác minh sao kê và chứng từ, sau đó bổ sung bút toán đúng kỳ.
3. **Một lệnh bị gửi lại:** cùng chỉ thị nghiệp vụ, chỉ một hiệu lực tài chính.
4. **Hai lệnh độc lập:** hai mã chỉ thị và xác nhận riêng, mỗi lệnh có thể làm thay đổi số dư nếu đủ điều kiện.

Bài này tập trung vào đối soát giao dịch ngân hàng giữa sổ nội bộ, tài khoản thanh toán và ngân hàng đối tác; phân loại chênh lệch, xử lý khoản đang chuyển, bút toán điều chỉnh và kiểm tra cuối ngày. Không dùng thời điểm nhận file hoặc số tiền gần giống làm căn cứ duy nhất để kết luận giao dịch trùng.

## 2. Các sổ và nguồn dữ liệu cần đối chiếu

### 2.1. Sổ tài khoản khách hàng

Sổ phụ khách hàng thể hiện giao dịch đã tác động đến nghĩa vụ tiền gửi của ngân hàng:

- Ghi Nợ tài khoản tiền gửi làm giảm số dư kế toán khách hàng.
- Ghi Có tài khoản tiền gửi làm tăng số dư kế toán khách hàng.
- Khoản giữ/phong tỏa làm giảm số dư khả dụng nhưng không nhất thiết làm thay đổi số dư kế toán.
- Giao dịch đảo/hoàn có bút toán riêng và tham chiếu giao dịch gốc.

Sổ khách hàng cần khớp với sổ cái kiểm soát tiền gửi theo tổng hợp tài khoản, đồng tiền và ngày hạch toán.

### 2.2. Sổ cái và tài khoản trung gian

Sổ cái ghi nhận tài sản, nghĩa vụ phải trả, phải thu, phí, lãi và các khoản chờ. Một giao dịch chuyển tiền đi có thể tạo:

- Nợ tiền gửi khách hàng.
- Có phải trả hệ thống thanh toán/ngân hàng đối tác.
- Sau đó Nợ phải trả và Có tài khoản thanh toán khi quyết toán.

Khoản phải trả chỉ được tất toán khi có bằng chứng thanh toán hợp lệ. Nếu đã ghi Nợ khách hàng nhưng chưa có xác nhận quyết toán, số dư phải trả phải còn được theo dõi.

### 2.3. Tài khoản thanh toán/Nostro

Đây là tài sản tiền của ngân hàng tại ngân hàng thanh toán hoặc ngân hàng đại lý. Sao kê bên giữ tài khoản cho biết dòng tiền thực tế theo góc nhìn của họ.

Khi đối chiếu:

- Chuẩn hóa chiều Nợ/Có theo góc nhìn ngân hàng mình.
- Ghép mã tham chiếu, số tiền, đồng tiền và ngày giá trị.
- Phân biệt số dư kế toán với số dư khả dụng.
- Theo dõi phí, lãi, phong tỏa và giao dịch chưa rõ.

Không sao chép trực tiếp chữ Debit/Credit trên sao kê đối tác vào sổ nội bộ nếu góc nhìn tài khoản khác nhau.

### 2.4. Hệ thống thanh toán/bù trừ

Báo cáo hệ thống thanh toán có thể thể hiện:

- Đã nhận thông điệp.
- Đã kiểm tra và chấp nhận.
- Đã đưa vào chu kỳ bù trừ.
- Đã xác định vị thế ròng.
- Đã quyết toán.
- Bị từ chối hoặc trả về.

“Đã nhận thông điệp” không đồng nghĩa “đã quyết toán”. “Đã quyết toán” cũng không nhất thiết chứng minh ngân hàng thụ hưởng đã ghi Có tài khoản khách hàng nếu còn bước phân bổ hoặc kiểm soát riêng.

### 2.5. Sao kê ngân hàng đối tác

Sao kê đối tác là bằng chứng về các khoản đã ghi nhận trên tài khoản do đối tác quản lý. Cần xác định:

- Đúng tài khoản và đúng pháp nhân.
- Đúng đồng tiền.
- Số dư đầu/cuối và thứ tự giao dịch.
- Ngày giao dịch, ngày hạch toán, ngày giá trị.
- Mã tham chiếu của ngân hàng gửi/nhận.
- Dòng phí, lãi, điều chỉnh và giao dịch đảo.
- Phiên bản file, số thứ tự bản ghi hoặc dấu hiệu file tải lại.

Không dùng một file sao kê cũ để kết luận trạng thái hiện tại nếu đã có bản cập nhật hoặc thông điệp mới hơn.

## 3. Mã định danh và khóa đối chiếu

### 3.1. Các mã cần phân biệt

| Mã | Mục đích |
|---|---|
| Business transaction ID | Mã chỉ thị nghiệp vụ duy nhất trong ngân hàng |
| End-to-end ID | Mã xuyên suốt hành trình thanh toán nếu hệ thống hỗ trợ |
| Clearing/payment reference | Mã do hệ thống thanh toán hoặc đối tác cấp |
| Bank statement reference | Mã tham chiếu xuất hiện trên sao kê |
| Channel request ID | Mã yêu cầu kỹ thuật của từng lần gửi từ kênh |
| Batch ID | Mã lô/chu kỳ thanh toán |
| Reversal/return ID | Mã giao dịch đảo hoặc trả về |

Một chỉ thị có thể có nhiều channel request ID do gửi lại, nhưng phải giữ nguyên liên kết với business transaction ID. Mã clearing/payment reference có thể chỉ xuất hiện sau khi lệnh được hệ thống thanh toán tiếp nhận.

### 3.2. Thứ tự ưu tiên khi ghép

Ưu tiên ghép theo:

1. Mã giao dịch nghiệp vụ hoặc end-to-end ID đã được các bên truyền xuyên suốt.
2. Mã tham chiếu thanh toán/clearing reference.
3. Tài khoản nguồn, tài khoản đích và ngân hàng đối tác.
4. Số tiền, đồng tiền và chiều Nợ/Có.
5. Ngày giá trị, ngày hạch toán và thời điểm.

Các thuộc tính tài khoản, số tiền và thời gian chỉ là khóa hỗ trợ khi mã tham chiếu bị thiếu. Nếu có nhiều ứng viên, không tự ghép theo giao dịch gần nhất; chuyển trạng thái cần xác minh.

### 3.3. Không deduplicate theo thuộc tính yếu

Không kết luận hai giao dịch trùng chỉ vì:

- Cùng tài khoản nguồn.
- Cùng số tiền.
- Cùng người thụ hưởng.
- Cùng ngân hàng đối tác.
- Cùng ngày hoặc thời điểm gần nhau.
- Cùng nội dung chuyển tiền.

Hai lệnh độc lập có thể giống toàn bộ các thuộc tính trên nhưng có mã nghiệp vụ và xác nhận riêng. Ngược lại, một lệnh bị gửi lại có thể có mã phiên kênh khác nhau.

## 4. Hồ sơ ngân hàng và giao dịch mẫu

### 4.1. Các bên tham gia

| Bên | Mã | Vai trò |
|---|---|---|
| Ngân hàng An Phát | BANK-A | Ngân hàng ghi sổ và khởi tạo thanh toán |
| Ngân hàng Bình Minh | BANK-B | Ngân hàng thụ hưởng |
| Hệ thống thanh toán | CLEARING-X | Tiếp nhận, bù trừ và quyết toán |
| Khách hàng chuyển tiền | CUS-AP-081 | Chủ tài khoản nguồn tại BANK-A |
| Khách hàng nhận tiền | CUS-BM-122 | Người thụ hưởng tại BANK-B |

### 4.2. Tài khoản khách hàng và tài khoản thanh toán

| Thuộc tính | Giá trị |
|---|---:|
| Tài khoản nguồn | 111-222-333 |
| Số dư kế toán đầu ngày | 200.000.000 VND |
| Khoản giữ khác | 20.000.000 VND |
| Số dư khả dụng đầu ngày | 180.000.000 VND |
| Hạn mức chuyển trong ngày | 100.000.000 VND |
| Hạn mức đã dùng trước giao dịch | 15.000.000 VND |
| Hạn mức còn lại trước giao dịch | 85.000.000 VND |
| Tài khoản thanh toán BANK-A tại CLEARING-X | SETTLE-A-001 |
| Số dư kế toán đầu ngày tài khoản thanh toán | 500.000.000 VND |

Ví dụ không có thấu chi và không tính phí để tập trung vào số tiền gốc.

### 4.3. Giao dịch chuyển tiền đi

| Thuộc tính | Giá trị |
|---|---|
| Business transaction ID | RECON-AP-20270630-004 |
| End-to-end ID | E2E-AP-20270630-004 |
| Channel request ID đầu | MOB-REQ-8001 |
| Tài khoản nguồn | 111-222-333 |
| Tài khoản thụ hưởng | 444-555-666 |
| Ngân hàng thụ hưởng | BANK-B |
| Số tiền | 40.000.000 VND |
| Ngày giao dịch | 30/06/2027 |
| Ngày giá trị dự kiến | 30/06/2027 |
| Mục đích | Thanh toán hóa đơn DV-0630 |

BANK-A đã ghi Nợ khách hàng và ghi Có phải trả thanh toán lúc 09:02. CLEARING-X gửi xác nhận đã trừ 40 triệu khỏi tài khoản SETTLE-A-001 lúc 09:07, nhưng bút toán tương ứng chưa xuất hiện trên sổ cái BANK-A. BANK-B chưa xác nhận đã ghi Có tài khoản người thụ hưởng tại thời điểm tra cứu.

Đây là tình huống một bên đã có giao dịch trong khi bên còn lại chưa ghi nhận. Phải tách ba sự kiện: ghi Nợ khách hàng, quyết toán tài khoản BANK-A và ghi Có người thụ hưởng tại BANK-B.

## 5. Xác định trạng thái của một giao dịch qua các mốc

### 5.1. Trạng thái chỉ thị

| Trạng thái | Ý nghĩa | Tác động |
|---|---|---|
| Đã tạo | Có chỉ thị nhưng chưa xác thực | Chưa ghi sổ |
| Đã xác thực | Chủ thể và nội dung đã được xác thực | Chưa chắc đã ghi Nợ |
| Đã tiếp nhận | Ngân hàng nhận chỉ thị | Chưa chứng minh quyết toán |
| Đã ghi Nợ khách hàng | Số dư kế toán khách hàng giảm | Phát sinh nghĩa vụ thanh toán theo quy trình |
| Đang chờ clearing | Đã gửi lệnh, chờ hệ thống thanh toán | Theo dõi mã gốc |
| Đã chấp nhận clearing | Hệ thống thanh toán nhận/chấp nhận lệnh | Chưa nhất thiết đã quyết toán |
| Đã quyết toán | Nghĩa vụ được thanh toán theo hệ thống | Cập nhật tài khoản thanh toán |
| Chờ ngân hàng thụ hưởng | Đang chờ xác nhận/phân bổ phía nhận | Không ghi Nợ lại |
| Đã ghi Có người thụ hưởng | Tài khoản nhận đã tăng | Hoàn tất theo bằng chứng |
| Bị từ chối | Có kết quả từ chối cuối cùng | Xử lý giải phóng/hoàn theo trạng thái |
| Đã trả về/đảo | Có giao dịch hoàn hoặc đảo liên kết | Ghi nhận bút toán riêng |
| Chưa rõ kết quả | Thiếu bằng chứng kết luận | Đưa vào đối soát |

### 5.2. Phân biệt các mốc xác nhận

- **Đã gửi:** thông điệp rời kênh nội bộ.
- **Đã nhận:** hệ thống tiếp nhận thông điệp.
- **Đã chấp nhận:** thông điệp qua kiểm tra ban đầu.
- **Đã quyết toán:** nghĩa vụ thanh toán đã được thực hiện theo quy tắc hệ thống.
- **Đã ghi Có người thụ hưởng:** ngân hàng nhận đã cập nhật tài khoản cuối cùng.

Không dùng thông báo “đã nhận” hoặc “đã chấp nhận” thay cho xác nhận quyết toán. Không dùng xác nhận quyết toán thay cho bằng chứng người thụ hưởng đã được ghi Có nếu quy trình có bước phân bổ riêng.

## 6. Ghi nhận ban đầu trên sổ BANK-A

### 6.1. Ghi Nợ khách hàng và ghi nhận phải trả

Khi BANK-A chấp nhận giao dịch 40 triệu và ghi Nợ tài khoản khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng — CUS-AP-081 | 40.000.000 | |
| Phải trả hệ thống thanh toán — CLEARING-X | | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Tác động:

- Số dư kế toán khách hàng giảm từ 200 triệu xuống 160 triệu.
- Khoản giữ khác vẫn là 20 triệu.
- Số dư khả dụng giảm từ 180 triệu xuống 140 triệu.
- Hạn mức đã dùng tăng từ 15 triệu lên 55 triệu.
- Hạn mức còn lại giảm từ 85 triệu xuống 45 triệu.
- Tài khoản thanh toán BANK-A tại CLEARING-X chưa đổi nếu chưa có bút toán quyết toán.
- Phải trả clearing tăng 40 triệu.

### 6.2. Bảng biến động số dư

| Chỉ tiêu | Trước lệnh | Biến động | Sau ghi Nợ khách hàng |
|---|---:|---:|---:|
| Số dư kế toán khách hàng | 200.000.000 | -40.000.000 | 160.000.000 |
| Khoản giữ khác | 20.000.000 | 0 | 20.000.000 |
| Số dư khả dụng | 180.000.000 | -40.000.000 | 140.000.000 |
| Hạn mức đã dùng | 15.000.000 | +40.000.000 | 55.000.000 |
| Hạn mức còn lại | 85.000.000 | -40.000.000 | 45.000.000 |
| Phải trả clearing phát sinh | 0 | +40.000.000 | 40.000.000 |

### 6.3. Khi chưa có dòng đối ứng từ clearing

Nếu tại thời điểm 09:05 BANK-A đã ghi Nợ khách hàng nhưng CLEARING-X chưa xác nhận tiếp nhận:

- Giữ số dư phải trả 40 triệu.
- Ghi nhận trạng thái đã gửi/đang chờ.
- Kiểm tra mã giao dịch và channel request.
- Không gửi một chỉ thị mới với mã khác chỉ để thử lại.
- Không ghi Có tài khoản thanh toán vì chưa có bằng chứng bị trừ.
- Nếu timeout, tra cứu cùng mã trước khi quyết định gửi lại.

Chênh lệch giữa sổ khách hàng và hệ thống thanh toán ở thời điểm này là khoản đang chờ xử lý, chưa đủ căn cứ kết luận mất tiền hoặc ghi sổ sai.

## 7. Đối tác/tài khoản thanh toán đã ghi nhận nhưng sổ nội bộ chưa ghi

### 7.1. Tình huống chính

Lúc 09:07, sao kê hoặc xác nhận chính thức của CLEARING-X thể hiện:

| Thuộc tính | Giá trị |
|---|---|
| Tài khoản | SETTLE-A-001 |
| Mã tham chiếu | CLX-20270630-9918 |
| Business transaction ID | RECON-AP-20270630-004 |
| Chiều theo BANK-A | Tiền ra |
| Số tiền | 40.000.000 VND |
| Ngày giá trị | 30/06/2027 |
| Số dư đầu theo sao kê | 500.000.000 |
| Số dư sau giao dịch | 460.000.000 |

Trong khi đó, sổ cái BANK-A vẫn đang thể hiện tài khoản thanh toán 500 triệu và phải trả clearing 40 triệu. Đây là dòng sao kê đã có nhưng bút toán quyết toán nội bộ còn thiếu.

### 7.2. Xác minh trước khi bổ sung bút toán

Trước khi ghi bút toán, kế toán/vận hành phải xác minh:

- Sao kê thuộc đúng tài khoản SETTLE-A-001 và đúng pháp nhân BANK-A.
- Mã tham chiếu CLX-20270630-9918 thuộc đúng giao dịch RECON-AP-20270630-004.
- Số tiền và đồng tiền là 40 triệu VND.
- Chiều giao dịch theo góc nhìn BANK-A là tiền ra.
- Ngày giá trị và thời điểm phù hợp.
- Dòng sao kê không phải bản tải lại hoặc giao dịch đã được ghi nhận bằng mã tham chiếu khác.
- Có bằng chứng CLEARING-X đã quyết toán, không chỉ tiếp nhận thông điệp.

### 7.3. Bút toán bổ sung

Sau khi xác minh, bổ sung bút toán còn thiếu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hệ thống thanh toán — CLEARING-X | 40.000.000 | |
| Tiền gửi tại CLEARING-X — SETTLE-A-001 | | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Sau bút toán:

- Phải trả clearing của giao dịch về 0.
- Số dư tài khoản thanh toán theo sổ BANK-A giảm từ 500 triệu xuống 460 triệu.
- Số dư theo sao kê CLEARING-X là 460 triệu.
- Sổ khách hàng vẫn giữ số dư kế toán 160 triệu; không ghi Nợ lần hai.
- Trạng thái nghĩa vụ với clearing là đã quyết toán.
- Trạng thái ghi Có người thụ hưởng tại BANK-B vẫn được theo dõi riêng.

### 7.4. Nếu chưa đủ bằng chứng

Nếu sao kê có dòng trừ 40 triệu nhưng thiếu mã tham chiếu và có nhiều lệnh cùng số tiền:

- Đưa dòng vào danh sách giao dịch chưa ghép.
- Không tự gán cho RECON-AP-20270630-004 chỉ vì số tiền khớp.
- Yêu cầu chi tiết từ CLEARING-X.
- Kiểm tra các lệnh cùng tài khoản, ngày giá trị và trạng thái.
- Giữ khoản chênh lệch ở trạng thái chờ điều tra.
- Chỉ ghi bút toán điều chỉnh khi xác định được bản chất và tài khoản đối ứng.

Không ghi giảm một khoản phải trả bất kỳ để làm khớp tổng số dư nếu chưa xác định đúng giao dịch.

## 8. Trường hợp ngân hàng mình đã ghi nhưng đối tác chưa ghi

### 8.1. Sổ nội bộ có, sao kê đối tác chưa có

Giả sử BANK-A đã:

- Ghi Nợ tài khoản khách hàng 40 triệu.
- Ghi Có phải trả clearing 40 triệu.
- Gửi lệnh có mã CLX-20270630-9918.

Nhưng sao kê tài khoản thanh toán chưa có dòng ghi Nợ 40 triệu.

Nếu lệnh đang trong thời hạn xử lý và có trạng thái chấp nhận/đang chờ:

- Giữ số dư phải trả 40 triệu.
- Không ghi Có giảm tài khoản thanh toán.
- Không ghi lại Nợ khách hàng.
- Theo dõi mã lệnh đến khi quyết toán hoặc bị từ chối cuối cùng.
- Đối chiếu theo ngày giá trị dự kiến, không chỉ ngày tạo lệnh.

### 8.2. Khi đối tác ghi nhận vào ngày tiếp theo

Ngày 01/07, sao kê CLEARING-X có dòng ghi Nợ 40 triệu với cùng mã tham chiếu và ngày giá trị 30/06 hoặc 01/07 theo xác nhận chính thức.

Kế toán phải:

- Xác định ngày hạch toán theo chính sách đóng/mở kỳ.
- Lưu ngày giá trị do hệ thống thanh toán xác nhận.
- Ghi bút toán Nợ phải trả/Có tài khoản thanh toán đúng kỳ.
- Giữ lịch sử khoản chờ và ngày thực tế nhận sao kê.
- Không tạo thêm giao dịch khách hàng.

Nếu kỳ kế toán đã đóng, xử lý điều chỉnh theo quy trình được phê duyệt; không tự sửa số dư kỳ đã khóa.

### 8.3. Khi đối tác từ chối cuối cùng

Nếu CLEARING-X xác nhận lệnh bị từ chối và không có quyết toán:

- Hủy nghĩa vụ phải trả theo căn cứ từ chối.
- Nếu khách hàng đã bị ghi Nợ, hoàn lại tiền theo bút toán đảo.
- Giải phóng hạn mức/ khoản giữ theo chính sách.
- Gắn mã từ chối với giao dịch gốc.

Bút toán đảo ví dụ:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hệ thống thanh toán — CLEARING-X | 40.000.000 | |
| Tiền gửi khách hàng — CUS-AP-081 | | 40.000.000 |

Chỉ đảo khi có xác nhận cuối cùng lệnh chưa quyết toán. Timeout hoặc chưa có sao kê không đủ để kết luận từ chối.

## 9. Phân loại chênh lệch

### 9.1. Chênh lệch thời điểm

Đặc điểm:

- Có mã giao dịch và bằng chứng gửi/nhận.
- Một bên đã ghi sổ, bên kia chưa ghi.
- Số tiền, đồng tiền, tài khoản và chiều giao dịch phù hợp.
- Ngày giá trị hoặc cut-off giải thích được thời điểm khác nhau.
- Giao dịch còn trong SLA xử lý.

Xử lý:

- Ghi nhận khoản đang chuyển/đang chờ.
- Theo dõi mã và tuổi tồn.
- Không tạo bút toán đối ứng giả.
- Không gửi lệnh mới thay thế.
- Đóng chênh lệch khi nhận được bằng chứng phía còn lại ghi nhận hoặc có kết quả từ chối/đảo.

### 9.2. Thiếu bút toán nội bộ

Đặc điểm:

- Sao kê đối tác có dòng đã ghi nhận.
- Sổ nội bộ chưa có bút toán tương ứng.
- Có thể xác định đúng tài khoản, số tiền, ngày giá trị và mã tham chiếu.

Xử lý:

- Xác minh sao kê và chứng từ.
- Kiểm tra chưa được ghi ở tài khoản GL khác.
- Lập bút toán bổ sung đúng tài khoản, đúng ngày.
- Có phê duyệt nếu vượt quyền điều chỉnh.
- Ghi liên kết với mã giao dịch gốc.

### 9.3. Thiếu ghi nhận từ đối tác

Đặc điểm:

- Sổ nội bộ đã ghi nhận hợp lệ.
- Đã gửi lệnh và có mã tham chiếu.
- Sao kê hoặc xác nhận đối tác chưa có.
- Có thể đang chờ cut-off hoặc xử lý.

Xử lý:

- Giữ số dư phải thu/phải trả phù hợp.
- Tra cứu trạng thái đối tác.
- Gửi tra soát khi vượt SLA.
- Không ghi bút toán thanh toán nếu chưa có bằng chứng.

### 9.4. Sai số tiền hoặc đồng tiền

Đặc điểm:

- Mã tham chiếu có thể khớp nhưng số tiền/đồng tiền không khớp.
- Có thể do phí, tỷ giá, thanh toán một phần hoặc lỗi dữ liệu.

Xử lý:

- Tách tiền gốc, phí và chênh lệch tỷ giá.
- Kiểm tra thông điệp thanh toán và biểu phí.
- Không tự điều chỉnh số tiền khách hàng nếu chưa có căn cứ.
- Ghi khoản chênh lệch vào tài khoản chờ phù hợp khi chính sách yêu cầu.

### 9.5. Giao dịch trùng

Đặc điểm:

- Cùng một chỉ thị nghiệp vụ có nhiều dòng ghi nhận tài chính.
- Có thể do retry tạo thêm lệnh mới, nhập lại file sao kê hoặc ghi sổ lặp.

Xử lý:

- Xác định giao dịch gốc và các bản ghi lặp.
- Kiểm tra bút toán và dòng tiền thực tế.
- Không xóa dòng đã ghi sổ; lập bút toán đảo/hoàn có tham chiếu.
- Kiểm tra tác động số dư khách hàng và nghĩa vụ đối tác.
- Điều tra nguyên nhân để tránh tái diễn.

### 9.6. Sai tài khoản hoặc sai người thụ hưởng

Nếu tiền được ghi nhận vào tài khoản khác:

- Không tự chuyển số dư giữa khách hàng để làm khớp.
- Xác minh thông tin lệnh và quy tắc thanh toán.
- Tra soát đối tác hoặc ngân hàng thụ hưởng.
- Chỉ ghi điều chỉnh khi có căn cứ, thẩm quyền và chứng từ.
- Lưu bút toán gốc và bút toán điều chỉnh riêng.

## 10. Bảng phân loại và hành động

| Tình huống | Bên đã có giao dịch | Bên chưa có | Phân loại ban đầu | Hành động |
|---|---|---|---|---|
| BANK-A ghi Nợ khách hàng, clearing chưa nhận | Sổ khách hàng/GL | Clearing | Chờ gửi/tiếp nhận | Tra cứu mã lệnh |
| Clearing đã trừ tài khoản, GL chưa ghi | Sao kê clearing | Sổ GL tài khoản thanh toán | Thiếu bút toán nội bộ | Xác minh rồi bổ sung |
| BANK-A đã ghi phải trả, đối tác chưa ghi Nợ tài khoản thanh toán | Sổ GL | Sao kê đối tác | Timing difference | Theo dõi qua cut-off |
| BANK-B đã ghi Có khách, BANK-A chưa nhận xác nhận | Sổ ngân hàng nhận | Trạng thái nội bộ | Thiếu xác nhận/đồng bộ | Tra cứu bằng end-to-end ID |
| BANK-A nhận tiền, chưa xác định người nhận | Tài khoản thanh toán | Sổ khách hàng | Chờ phân bổ | Ghi tài khoản chờ |
| Hai bên có cùng mã nhưng khác số tiền | Hai nguồn | Số tiền không khớp | Sai lệch dữ liệu/phí | Điều tra chi tiết |
| Một mã có hai bút toán Nợ | Sổ nội bộ | Một chỉ thị gốc | Nghi trùng ghi sổ | Xác minh và đảo/hoàn nếu đúng |
| File sao kê được tải lại | File sao kê | Sổ đã nhập | Bản sao file | Chống nhập lặp |
| Hai lệnh khác mã, hai xác nhận | Hai chỉ thị | Mỗi lệnh có trạng thái riêng | Hai giao dịch độc lập | Đối chiếu riêng từng lệnh |

## 11. Đối chiếu theo từng chiều nghiệp vụ

### 11.1. Chuyển tiền đi

Đối chiếu lần lượt:

1. Chỉ thị khách hàng và bằng chứng xác thực.
2. Bút toán Nợ tiền gửi khách hàng.
3. Bút toán Có phải trả thanh toán/đối tác.
4. Thông điệp gửi đi và mã clearing reference.
5. Trạng thái tiếp nhận, chấp nhận và quyết toán.
6. Dòng Nợ tài khoản thanh toán/Nostro.
7. Xác nhận ngân hàng thụ hưởng và kết quả cuối.

Nếu khách đã bị ghi Nợ nhưng clearing chưa quyết toán, phải trả còn số dư. Nếu clearing đã quyết toán nhưng sổ tài khoản thanh toán chưa giảm, bổ sung bút toán sau xác minh.

### 11.2. Chuyển tiền đến

Đối chiếu:

1. Thông điệp thanh toán đến.
2. Mã tham chiếu và ngân hàng gửi.
3. Dòng Có tài khoản thanh toán/Nostro.
4. Quyền nhận tiền và thông tin người thụ hưởng.
5. Khoản tiền đến chờ phân bổ.
6. Bút toán Có tài khoản khách hàng.
7. Xác nhận/tra soát nếu sai người nhận hoặc thiếu thông tin.

Nếu tài khoản thanh toán đã được ghi Có nhưng chưa xác định được khách hàng, giữ tiền ở tài khoản chờ phân bổ. Không ghi Có một khách hàng chỉ vì tên gần giống hoặc số tài khoản có vài ký tự trùng.

### 11.3. Tài khoản Nostro

Đối chiếu:

- Số dư đầu theo sổ ngân hàng mình và sao kê đối tác.
- Dòng tăng/giảm theo từng mã tham chiếu.
- Phí/lãi và điều chỉnh.
- Giao dịch ngân hàng mình đã ghi nhưng đối tác chưa ghi.
- Giao dịch đối tác đã ghi nhưng ngân hàng mình chưa ghi.
- Số dư cuối sau các khoản đang chuyển và chênh lệch chưa giải quyết.

Phải chuẩn hóa chiều Nợ/Có của sao kê theo góc nhìn Nostro của ngân hàng mình.

### 11.4. Thanh toán bù trừ ròng

Nếu hệ thống thanh toán bù trừ nhiều giao dịch thành vị thế ròng:

- Đối chiếu danh sách giao dịch gộp và tổng tiền.
- Đối chiếu các khoản bị loại/từ chối/trả về.
- Tính vị thế ròng phải trả hoặc phải thu.
- Đối chiếu số tiền thực tế trên tài khoản thanh toán.
- Giữ từng giao dịch gốc để tra soát và hoàn trả.

Không so sánh tổng giao dịch gộp trực tiếp với một dòng thanh toán ròng mà không có báo cáo phân rã.

## 12. Tính số dư và kiểm tra sổ

### 12.1. Số dư tài khoản thanh toán

\[
\text{Số dư cuối}
=\text{Số dư đầu}+\text{Tiền vào}-\text{Tiền ra}\pm\text{Điều chỉnh hợp lệ}
\]

Với tài khoản SETTLE-A-001:

- Số dư đầu: 500 triệu.
- Dòng tiền ra đã có trên sao kê: 40 triệu.
- Số dư theo sao kê: 460 triệu.
- Số dư GL trước bổ sung: 500 triệu.
- Chênh lệch cần điều tra: 40 triệu.
- Sau bút toán bổ sung, số dư GL: 460 triệu.

### 12.2. Số dư phải trả thanh toán

\[
\text{Phải trả cuối}
=\text{Phải trả đầu}+\text{Nghĩa vụ phát sinh}-\text{Đã quyết toán}-\text{Đảo hợp lệ}
\]

Với giao dịch mẫu:

- Phải trả phát sinh: 40 triệu.
- CLEARING-X đã quyết toán: 40 triệu.
- Phải trả còn lại: 0.

### 12.3. Số dư khách hàng

\[
\text{Số dư kế toán cuối}
=\text{Số dư đầu}+\text{Tiền vào}-\text{Tiền ra}\pm\text{Điều chỉnh}
\]

\[
\text{Số dư khả dụng}
=\text{Số dư kế toán}-\text{Khoản giữ/phong tỏa hợp lệ}
\]

Với giao dịch mẫu:

- Số dư kế toán đầu: 200 triệu.
- Ghi Nợ chuyển tiền: 40 triệu.
- Số dư kế toán sau: 160 triệu.
- Khoản giữ khác: 20 triệu.
- Số dư khả dụng: 140 triệu.

Không ghi Nợ khách hàng lần nữa khi chỉ bổ sung bút toán quyết toán trên tài khoản thanh toán.

### 12.4. Kiểm tra cân đối bút toán

Mỗi bút toán phải thỏa:

\[
\sum \text{Nợ}=\sum \text{Có}
\]

Đối chiếu cân đối từng chứng từ và tổng hợp theo mã giao dịch. Một chứng từ cân Nợ/Có vẫn có thể sai nghiệp vụ nếu dùng sai tài khoản, sai ngày giá trị hoặc gắn nhầm giao dịch.

## 13. Giao dịch đang chuyển và tuổi tồn

### 13.1. Danh sách theo dõi

Mỗi khoản chưa khớp cần lưu:

- Mã giao dịch nghiệp vụ.
- Mã tham chiếu thanh toán.
- Tài khoản nguồn/đích.
- Ngân hàng đối tác.
- Số tiền và đồng tiền.
- Ngày giao dịch, ngày hạch toán, ngày giá trị.
- Bên đã ghi nhận và bên còn thiếu.
- Trạng thái cuối cùng đã biết.
- Chủ xử lý và thời hạn.
- Bằng chứng liên hệ/tra soát.

### 13.2. Phân nhóm tuổi tồn

| Tuổi tồn | Hành động |
|---|---|
| Trong SLA cùng ngày | Theo dõi trạng thái tự động và mã tham chiếu |
| Qua cut-off | Kiểm tra lịch thanh toán và ngày giá trị |
| Sang ngày làm việc tiếp theo | Đối chiếu sao kê mới và xác nhận đối tác |
| Vượt SLA đối tác | Gửi tra soát chính thức, chỉ định người xử lý |
| Tồn nhiều ngày | Chuyển cấp quản lý, đánh giá rủi ro và báo cáo |
| Có kết quả cuối | Ghi bút toán/điều chỉnh cần thiết và đóng khoản tồn |

Thời hạn cụ thể phụ thuộc kênh thanh toán, đồng tiền, lịch làm việc và thỏa thuận với đối tác. Không tự đóng khoản tồn chỉ vì hết một số ngày.

### 13.3. Đóng chênh lệch

Chỉ đóng khi có một trong các kết quả:

- Bên còn lại đã ghi nhận cùng giao dịch, mã tham chiếu và số tiền.
- Có xác nhận từ chối cuối cùng và các bút toán liên quan đã được đảo/hoàn.
- Có điều chỉnh hợp lệ với chứng từ, phê duyệt và bút toán cân đối.
- Xác định dòng còn lại là phí/lãi hoặc giao dịch riêng và đã phân loại đúng.

Ghi chú “đã liên hệ đối tác” hoặc “đã gửi tra soát” chưa phải kết quả đóng chênh lệch.

## 14. Phân biệt retry và hai giao dịch độc lập

### 14.1. Một chỉ thị được gửi lại

Khách hàng tạo giao dịch RECON-AP-20270630-004 chuyển 40 triệu. Kênh timeout nên gửi lại yêu cầu với channel request ID mới nhưng cùng business transaction ID.

Đây vẫn là một giao dịch:

- Cùng mã RECON-AP-20270630-004.
- Cùng nội dung tài khoản nguồn, người thụ hưởng, số tiền và đồng tiền.
- Các lần gửi được liên kết về chỉ thị gốc.
- Một lần ghi Nợ khách hàng 40 triệu.
- Một khoản phải trả clearing 40 triệu.
- Một lần quyết toán 40 triệu.
- Nếu đã quyết toán, lần retry chỉ trả trạng thái gốc.

Nếu trạng thái chưa rõ, phải tra cứu mã giao dịch và mã clearing trước khi gửi lại. Không tạo mã nghiệp vụ mới để vượt qua timeout.

### 14.2. Hai giao dịch độc lập cùng trừ một tài khoản

Khách hàng tạo hai chỉ thị riêng:

| Thuộc tính | Giao dịch A | Giao dịch B |
|---|---|---|
| Business transaction ID | RECON-AP-20270630-101 | RECON-AP-20270630-102 |
| Tài khoản nguồn | 111-222-333 | 111-222-333 |
| Người thụ hưởng | CUS-BM-122 | CUS-BM-122 |
| Số tiền | 20.000.000 | 20.000.000 |
| Nội dung | Hóa đơn 0630-A | Hóa đơn 0630-B |
| Xác nhận | Riêng | Riêng |

Hai giao dịch khác mã và có bằng chứng xác nhận riêng. Nếu số dư khả dụng, hạn mức và quyền cho phép, ngân hàng ghi Nợ hai lần, mỗi lần 20 triệu và tạo hai nghĩa vụ thanh toán riêng.

### 14.3. Biến động số dư cho hai giao dịch độc lập

Giả sử số dư kế toán ban đầu 200 triệu, khoản giữ khác 20 triệu, số dư khả dụng 180 triệu:

| Chỉ tiêu | Ban đầu | Sau A | Sau B |
|---|---:|---:|---:|
| Số dư kế toán | 200.000.000 | 180.000.000 | 160.000.000 |
| Khoản giữ khác | 20.000.000 | 20.000.000 | 20.000.000 |
| Số dư khả dụng | 180.000.000 | 160.000.000 | 140.000.000 |
| Nghĩa vụ phải trả phát sinh | 0 | 20.000.000 | 40.000.000 |

Hai lần ghi Nợ là hợp lệ khi mỗi lệnh được xác thực và chấp nhận riêng. Retry cùng mã của A không tạo lần ghi Nợ thứ ba.

### 14.4. Không gộp chỉ vì cùng số tiền

Nếu hai dòng sao kê cùng 20 triệu, cùng ngày và cùng ngân hàng thụ hưởng:

- Kiểm tra hai business transaction ID.
- Kiểm tra hai end-to-end ID hoặc clearing reference.
- Kiểm tra hai lần xác nhận và hai bút toán khách hàng.
- Kiểm tra mỗi lệnh có một nghĩa vụ thanh toán và kết quả riêng.

Không tự xóa một dòng vì nghĩ đó là duplicate. Nếu xác nhận hai lệnh độc lập, phải ghi nhận cả hai. Nếu cùng một chỉ thị bị ghi hai lần, phải điều tra và lập bút toán đảo/hoàn theo thẩm quyền.

## 15. Điều chỉnh và bút toán đảo

### 15.1. Bổ sung bút toán bị thiếu

Khi sao kê CLEARING-X đã ghi Nợ nhưng GL chưa ghi:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả clearing | 40.000.000 | |
| Tiền gửi tại CLEARING-X | | 40.000.000 |

Bút toán bổ sung phải lưu mã sao kê, mã giao dịch, người lập, người duyệt và ngày hạch toán/ngày giá trị.

### 15.2. Đảo giao dịch bị ghi Nợ trùng

Nếu cùng một chỉ thị bị ghi Nợ khách hàng hai lần và xác minh được lần thứ hai là bút toán trùng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu/tiền chờ thu hồi từ thanh toán | 40.000.000 | |
| Tiền gửi khách hàng | | 40.000.000 |

Bút toán cụ thể phụ thuộc việc tiền đã rời tài khoản thanh toán hay chưa. Nếu chưa thanh toán, có thể đảo khoản phải trả; nếu đã thanh toán, cần theo dõi khoản phải thu/thu hồi. Không dùng một bút toán chung khi trạng thái dòng tiền khác nhau.

### 15.3. Điều chỉnh sai ngày hoặc sai tài khoản

Nếu giao dịch được ghi đúng số tiền nhưng sai ngày giá trị hoặc sai tài khoản GL:

- Xác định ảnh hưởng đến số dư và báo cáo kỳ.
- Lập bút toán điều chỉnh có tham chiếu bút toán gốc.
- Giữ nguyên lịch sử ghi nhận ban đầu.
- Phê duyệt theo thẩm quyền.
- Đối chiếu số dư sau điều chỉnh và báo cáo liên quan.

Không sửa trực tiếp hoặc xóa bút toán đã ghi sổ nếu chính sách yêu cầu điều chỉnh bằng chứng từ riêng.

## 16. Ngoại lệ thường gặp

| Tình huống | Cách xử lý | Kết quả cần đạt |
|---|---|---|
| GL có, sao kê đối tác chưa có | Theo dõi timing difference và ngày giá trị | Không ghi lại giao dịch |
| Sao kê có, GL chưa có | Xác minh rồi bổ sung bút toán | GL khớp sao kê |
| Cùng mã nhưng khác số tiền | Tra cứu thông điệp gốc, phí và điều chỉnh | Xác định sai lệch cụ thể |
| Khác ngày giá trị | Kiểm tra cut-off, lịch nghỉ và timezone | Phân loại đúng kỳ |
| Sao kê đến muộn | Lưu thời điểm nhận và ngày giá trị | Không kết luận sai kỳ |
| File sao kê tải lại | Kiểm tra file ID, statement sequence và mã giao dịch | Không nhập trùng |
| Đối tác ghi Nợ nhưng ngân hàng chưa gửi lệnh | Yêu cầu chứng từ và tra soát | Không tự nhận là giao dịch hợp lệ |
| Giao dịch đã quyết toán nhưng chưa ghi Có người thụ hưởng | Tra cứu ngân hàng nhận | Tách trạng thái quyết toán khỏi ghi Có khách |
| Tiền đến thiếu thông tin | Ghi tài khoản chờ phân bổ | Chưa ghi Có khách hàng |
| Tiền đến bị trả về | Đối chiếu mã trả về và bút toán hoàn | Không để tồn tiền chờ sai |
| Một mã có nhiều bút toán | Xác định retry, posting duplicate hay các thành phần hợp lệ | Một hiệu lực tài chính cho một chỉ thị |
| Hai mã khác nhau cùng số tiền | Kiểm tra xác nhận và mã thanh toán riêng | Giữ cả hai nếu độc lập |
| Số dư Nostro lệch | Chuẩn hóa chiều sao kê, kiểm tra phí và timing | Có bảng giải thích số dư |
| Thanh toán ròng lệch tổng gộp | Đối chiếu báo cáo phân rã và chu kỳ | Khớp vị thế ròng |
| Phí đối tác chưa rõ | Đưa vào khoản chờ phân loại, yêu cầu chứng từ | Không phân bổ sai cho khách |
| Giao dịch bị từ chối sau khi đã giữ | Giải phóng giữ và trả hạn mức | Số dư khả dụng đúng |
| Giao dịch bị trả về sau quyết toán | Nhận tiền hoàn, sau đó hoàn khách theo căn cứ | Bút toán đảo liên kết |

## 17. Quy trình đối soát cuối ngày

### 17.1. Chốt dữ liệu

Chốt đúng:

- Ngày kinh doanh và múi giờ.
- Ngày hạch toán và ngày giá trị.
- Đồng tiền.
- Tài khoản khách hàng, tài khoản thanh toán/Nostro và đối tác.
- Chu kỳ thanh toán/bù trừ.
- Phiên bản sao kê cuối cùng.

Không ghép giao dịch từ hai kỳ khác nhau mà không xác định cut-off và ngày giá trị.

### 17.2. Ghép và phân loại

1. Lấy danh sách giao dịch đã ghi sổ ở sổ khách hàng và GL.
2. Lấy sao kê tài khoản thanh toán/Nostro.
3. Lấy báo cáo clearing và xác nhận đối tác.
4. Chuẩn hóa mã tham chiếu và chiều Nợ/Có.
5. Ghép giao dịch theo khóa ưu tiên.
6. Phân loại khớp, timing, thiếu GL, thiếu đối tác, sai số tiền, sai ngày, trùng hoặc chưa rõ.
7. Tính số dư đầu/cuối và các khoản đang chuyển.

### 17.3. Xử lý và phê duyệt

Với từng khoản không khớp:

- Xác định chủ xử lý.
- Thu thập bằng chứng.
- Đề xuất bổ sung, đảo, hoàn hoặc tiếp tục chờ.
- Kiểm tra ảnh hưởng số dư khách hàng, tài khoản thanh toán và nghĩa vụ đối tác.
- Phê duyệt theo thẩm quyền.
- Ghi bút toán và liên kết mã gốc.
- Cập nhật trạng thái đối soát.

### 17.4. Báo cáo cuối ngày

Báo cáo cần tách:

- Giao dịch khớp hoàn toàn.
- Giao dịch nội bộ đã ghi, đối tác chưa ghi.
- Đối tác đã ghi, nội bộ chưa ghi.
- Giao dịch đang chuyển/chờ quyết toán.
- Giao dịch bị từ chối/trả về/đảo.
- Giao dịch trùng đang điều tra.
- Phí/lãi/điều chỉnh chưa phân loại.
- Khoản tồn theo tuổi và đơn vị chịu trách nhiệm.

Không báo cáo một con số “chênh lệch ròng” duy nhất mà không có danh sách mã giao dịch và nguyên nhân.

## 18. Tải cao và yêu cầu độ trễ

Trong giờ cao điểm hoặc cuối ngày, số lượng giao dịch và sao kê tăng mạnh. Yêu cầu nghiệp vụ:

- Mỗi giao dịch có mã định danh xuyên suốt từ khách hàng đến clearing/đối tác.
- Trạng thái ghi Nợ khách hàng, chấp nhận clearing, quyết toán và ghi Có người thụ hưởng được phân biệt.
- Retry cùng mã không tạo bút toán hoặc nghĩa vụ lần hai.
- Hai chỉ thị độc lập được kiểm tra số dư và hạn mức riêng.
- Số dư khách hàng, phải thu/phải trả và tài khoản thanh toán phải nhất quán với các mốc đã ghi nhận.
- Sao kê tải lại không nhân đôi giao dịch.
- Giao dịch chưa rõ kết quả có trạng thái và tuổi tồn, không bị tự động đóng.
- Chênh lệch được phân loại và có người xử lý trước hạn SLA.

Có thể đặt mục tiêu tham chiếu p95 dưới 2 giây cho tra cứu trạng thái theo mã giao dịch, p99 dưới 5 giây cho truy vấn chi tiết đối soát và phổ biến trạng thái mới trong vòng 5 giây sau khi nhận xác nhận hợp lệ. Đây là giả định SLA đào tạo, không phải chuẩn chung cho mọi ngân hàng. Thời gian xử lý thủ công và tra soát đối tác cần SLA riêng.

Nếu chưa có bằng chứng đối tác, trạng thái phải là đang chờ/chưa rõ kết quả. Không đánh dấu thất bại chỉ vì timeout; không ghi Nợ hoặc Có lần hai để làm số liệu khớp; không giải phóng khoản giữ khi lệnh vẫn có thể được quyết toán.

## 19. Tình huống thực hành

### 19.1. Đề bài

Dựa trên giao dịch RECON-AP-20270630-004:

1. Tài khoản khách hàng có số dư kế toán 200 triệu VND.
2. Có khoản giữ khác 20 triệu; số dư khả dụng 180 triệu.
3. Hạn mức ngày 100 triệu; đã dùng 15 triệu.
4. Khách chuyển 40 triệu đến CUS-BM-122 tại BANK-B.
5. BANK-A ghi Nợ khách hàng và ghi Có phải trả clearing lúc 09:02.
6. CLEARING-X xác nhận tài khoản thanh toán SETTLE-A-001 bị ghi Nợ 40 triệu lúc 09:07.
7. Sổ GL tài khoản thanh toán của BANK-A vẫn chưa ghi bút toán quyết toán.
8. BANK-B chưa xác nhận ghi Có tài khoản người thụ hưởng tại thời điểm tra cứu.

Yêu cầu:

- Tính số dư kế toán, số dư khả dụng và hạn mức sau khi ghi Nợ khách hàng.
- Phân loại chênh lệch giữa sao kê CLEARING-X và GL BANK-A.
- Lập bút toán bổ sung quyết toán.
- Xác định số dư phải trả clearing sau bổ sung.
- Nêu trạng thái giao dịch khi BANK-B chưa xác nhận ghi Có.
- Phân biệt với trường hợp GL đã ghi phải trả nhưng sao kê CLEARING-X chưa ghi Nợ.
- Phân biệt retry cùng mã với hai lệnh độc lập 20 triệu.

### 19.2. Hướng dẫn tự đối chiếu

Sau khi ghi Nợ khách hàng:

- Số dư kế toán: 200 - 40 = 160 triệu.
- Số dư khả dụng: 160 - 20 = 140 triệu.
- Hạn mức đã dùng: 15 + 40 = 55 triệu.
- Hạn mức còn lại: 100 - 55 = 45 triệu.
- Phải trả clearing: 40 triệu.

Khi sao kê CLEARING-X đã ghi Nợ nhưng GL chưa ghi:

- Đây là thiếu bút toán nội bộ sau khi xác minh đúng mã và số tiền.
- Nợ phải trả clearing 40 triệu.
- Có tài khoản thanh toán 40 triệu.
- Số dư GL tài khoản thanh toán còn 460 triệu.
- Phải trả clearing của giao dịch về 0.

BANK-B chưa xác nhận ghi Có:

- BANK-A đã có bằng chứng quyết toán tại CLEARING-X.
- Trạng thái ghi Có người thụ hưởng vẫn chờ xác nhận/đối soát.
- Không ghi Nợ khách hàng hoặc tài khoản thanh toán lần hai.

Hai lệnh độc lập 20 triệu có hai mã và hai xác nhận riêng sẽ làm số dư kế toán giảm tổng 40 triệu; retry cùng mã chỉ có một hiệu lực ghi Nợ.

## 20. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| SRC-01 | Đối chiếu sổ khách hàng với GL tiền gửi | Tổng hợp theo tài khoản/đồng tiền khớp |
| SRC-02 | Đối chiếu GL với sao kê tài khoản thanh toán | Có khóa ghép và phân loại chênh lệch |
| SRC-03 | Đối chiếu với báo cáo clearing | Phân biệt nhận, chấp nhận và quyết toán |
| SRC-04 | Đối chiếu sao kê ngân hàng đối tác | Chuẩn hóa chiều Nợ/Có và ngày giá trị |
| ID-01 | Có business transaction ID và clearing reference | Liên kết được các nguồn |
| ID-02 | Channel request ID khác nhau nhưng cùng business ID | Xác định là các lần gửi của cùng chỉ thị |
| ID-03 | Thiếu mã tham chiếu, có nhiều ứng viên cùng số tiền | Chờ xác minh, không tự ghép |
| ID-04 | Hai giao dịch cùng tài khoản/số tiền/người nhận nhưng mã riêng | Không tự deduplicate |
| ST-01 | Đã ghi Nợ khách hàng, clearing chưa quyết toán | Giữ phải trả, trạng thái đang chờ |
| ST-02 | Clearing đã ghi Nợ, GL chưa ghi | Phân loại thiếu bút toán nội bộ |
| ST-03 | GL đã ghi, sao kê đối tác chưa ghi | Theo dõi timing difference theo SLA |
| ST-04 | Clearing đã quyết toán, BANK-B chưa xác nhận ghi Có | Tách trạng thái quyết toán khỏi ghi Có người thụ hưởng |
| ST-05 | Giao dịch timeout | Không kết luận thất bại chỉ từ timeout |
| BAL-01 | Số dư đầu 200m, giữ 20m | Số dư khả dụng 180m |
| BAL-02 | Ghi Nợ 40m | Số dư kế toán còn 160m |
| BAL-03 | Sau ghi Nợ 40m, giữ 20m | Số dư khả dụng còn 140m |
| BAL-04 | Hạn mức 100m, đã dùng 15m, chuyển 40m | Hạn mức còn 45m |
| GL-01 | Ghi Nợ khách hàng 40m | Có phải trả clearing 40m |
| GL-02 | Clearing đã trừ tài khoản 40m | Nợ phải trả/Có tài khoản thanh toán 40m |
| GL-03 | Sau quyết toán | Phải trả clearing của giao dịch về 0 |
| GL-04 | Bút toán bổ sung | Tổng Nợ bằng tổng Có |
| GL-05 | Dòng sao kê không đủ bằng chứng | Không ghi bút toán vào tài khoản đối ứng tùy đoán |
| TIM-01 | Sao kê đến sau cut-off | Lưu ngày nhận, ngày hạch toán và ngày giá trị |
| TIM-02 | Đối tác ghi nhận ngày tiếp theo | Theo dõi timing difference và đóng khi khớp |
| TIM-03 | Lệnh vượt SLA | Có tra soát, chủ xử lý và thời hạn |
| IN-01 | Tiền đến đã ghi Có tài khoản thanh toán nhưng chưa rõ người nhận | Ghi tiền chờ phân bổ |
| IN-02 | Đã xác minh người thụ hưởng | Nợ tiền chờ/Có tiền gửi khách hàng |
| IDEM-01 | Retry cùng business transaction ID | Một hiệu lực tài chính |
| IDEM-02 | Retry sau khi đã quyết toán | Trả trạng thái gốc, không trừ lần hai |
| IDEM-03 | Hai lệnh riêng 20m, hai mã và xác nhận riêng | Hai lần ghi Nợ hợp lệ nếu đủ điều kiện |
| IDEM-04 | Một lệnh được gửi lại nhiều lần | Không tạo nhiều phải trả hoặc clearing debit |
| DUP-01 | Sao kê được tải lại | Không nhập trùng dòng giao dịch |
| DUP-02 | Một mã có hai bút toán Nợ | Đưa vào điều tra duplicate posting |
| DUP-03 | Hai mã khác nhau, hai giao dịch có căn cứ | Giữ cả hai và đối chiếu riêng |
| REV-01 | Lệnh bị từ chối trước quyết toán | Đảo phải trả và hoàn khách nếu đã ghi Nợ |
| REV-02 | Lệnh đã quyết toán bị trả về | Có bút toán nhận hoàn và hoàn khách riêng |
| REV-03 | Bút toán đảo | Tham chiếu giao dịch gốc, không xóa lịch sử |
| REC-01 | Đối chiếu tài khoản thanh toán | Số dư đầu + vào - ra ± điều chỉnh = cuối |
| REC-02 | Đối chiếu phải trả | Phát sinh - quyết toán - đảo = số dư cuối |
| REC-03 | Đối chiếu phải thu | Phát sinh - thu/điều chỉnh = số dư cuối |
| REC-04 | Đối chiếu số dư khách hàng | Ledger và available giải thích đúng khoản giữ |
| REC-05 | Đóng chênh lệch | Có bằng chứng đối ứng hoặc điều chỉnh hợp lệ |
| REC-06 | Báo cáo EOD | Tách khớp, timing, thiếu GL, thiếu đối tác, duplicate và chưa rõ |
| PERF-01 | Tra cứu trạng thái theo mã | Đạt SLA p95/p99 đã thống nhất |
| PERF-02 | Nhiều giao dịch đồng thời | Không sử dụng trùng số dư/hạn mức |
| PERF-03 | Retry cùng mã khi tải cao | Không tạo bút toán lần hai |
| PERF-04 | Sao kê đến muộn hoặc tải lại | Không nhân đôi, trạng thái được cập nhật có kiểm soát |
| PERF-05 | Chênh lệch chưa rõ khi chốt ngày | Có trạng thái, tuổi tồn và người xử lý |

## 21. Kết luận mẫu hồ sơ

Giao dịch RECON-AP-20270630-004 có giá trị 40 triệu VND. BANK-A đã ghi Nợ tài khoản khách hàng từ 200 triệu xuống 160 triệu và ghi Có phải trả clearing 40 triệu. Khoản giữ khác 20 triệu không đổi nên số dư khả dụng còn 140 triệu; hạn mức đã dùng tăng lên 55 triệu và còn 45 triệu.

CLEARING-X xác nhận tài khoản SETTLE-A-001 bị ghi Nợ 40 triệu, số dư theo sao kê giảm từ 500 triệu xuống 460 triệu. Sổ GL BANK-A chưa có bút toán tương ứng, vì vậy đây là thiếu bút toán nội bộ sau khi xác minh đúng tài khoản, mã tham chiếu, số tiền, đồng tiền và ngày giá trị. Bút toán bổ sung là Nợ phải trả clearing 40 triệu/Có tài khoản thanh toán 40 triệu. Sau đó phải trả clearing của giao dịch về 0 và số dư GL tài khoản thanh toán còn 460 triệu.

BANK-B chưa xác nhận ghi Có tài khoản người thụ hưởng. Trạng thái này được theo dõi riêng với trạng thái quyết toán tại CLEARING-X. BANK-A không ghi Nợ khách hàng hoặc tài khoản thanh toán lần hai. Nếu khách gửi lại cùng mã RECON-AP-20270630-004, hệ thống trả trạng thái giao dịch gốc. Nếu khách tạo hai chỉ thị độc lập có mã và xác nhận riêng, mỗi chỉ thị được kiểm tra và ghi sổ riêng khi đủ điều kiện.

Chênh lệch chỉ được đóng khi có bằng chứng ghi nhận ở bên còn lại, xác nhận từ chối cuối cùng hoặc bút toán điều chỉnh hợp lệ. Mọi khoản đang chờ phải có mã tham chiếu, ngày giá trị, tuổi tồn và người xử lý; việc đã gửi tra soát chưa phải bằng chứng giao dịch đã hoàn tất.

## 22. Những điểm cần nhớ

- Một bên ghi nhận trước, bên còn lại chưa ghi có thể là chênh lệch thời điểm; cần kiểm tra mã và ngày giá trị.
- Sao kê đối tác đã có nhưng GL chưa có là dấu hiệu thiếu bút toán nội bộ cần xác minh.
- Sổ khách hàng, GL phải thu/phải trả, tài khoản thanh toán/Nostro và báo cáo clearing phản ánh các mốc khác nhau.
- Đã gửi, đã nhận, đã chấp nhận và đã quyết toán là các trạng thái khác nhau.
- Mã giao dịch nghiệp vụ và mã clearing giúp liên kết nhiều nguồn.
- Không ghép chỉ bằng số tiền, tài khoản hoặc thời gian khi có nhiều ứng viên.
- Một retry cùng mã chỉ có một hiệu lực tài chính.
- Hai lệnh độc lập có mã và xác nhận riêng có thể cùng trừ tiền nếu đủ số dư, hạn mức và quyền.
- Bổ sung bút toán đối tác không làm thay đổi số dư khách hàng lần nữa.
- Tiền đến chưa rõ người nhận phải được theo dõi chờ phân bổ.
- Giao dịch chưa rõ kết quả cần có tuổi tồn, chủ xử lý và hạn tra soát.
- Bút toán điều chỉnh/đảo phải cân Nợ/Có, tham chiếu giao dịch gốc và giữ lịch sử.
- Đóng chênh lệch cần bằng chứng, không chỉ cần thông báo đã gửi tra soát.
