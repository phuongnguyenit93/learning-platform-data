# Dựng hồ sơ chuyển tiền qua hai ngân hàng và một bên trung gian

Một hồ sơ chuyển tiền liên ngân hàng cần mô tả được chỉ thị của người chuyển, ngân hàng gửi, bên trung gian định tuyến/bù trừ, ngân hàng nhận, người thụ hưởng, các mốc trạng thái, dòng tiền và bút toán ở từng bên. Hồ sơ phải cho phép người kiểm tra lần theo giao dịch từ chứng từ khách hàng đến thông điệp thanh toán, xác nhận quyết toán, ghi Có người nhận và đối soát cuối ngày.

Tình huống dưới đây sử dụng ba vai trò: Bank A là ngân hàng phục vụ người chuyển; Trung tâm T là bên trung gian chuyển mạch và bù trừ; Bank B là ngân hàng phục vụ người thụ hưởng. T tiếp nhận và định tuyến thông điệp, trả ACK/trạng thái và cung cấp tham chiếu bù trừ/quyết toán. T không mở tài khoản tiền gửi cho người chuyển hoặc người nhận trong tình huống này. Tiền quyết toán được phản ánh trên tài khoản thanh toán của các ngân hàng thành viên theo quy tắc hệ thống; không coi việc T nhận thông điệp là bằng chứng tiền đã đến tài khoản người thụ hưởng.

Hồ sơ có hai lệnh 150 triệu đồng cùng đi từ một tài khoản tại Bank A đến cùng một tài khoản tại Bank B. Hai lệnh này là hai chỉ thị độc lập, mỗi lệnh có mã và xác thực riêng. Lệnh thứ nhất bị timeout ở kênh khách hàng và được gửi lại bằng cùng mã chỉ thị; lần gửi lại là retry, không tạo giao dịch thứ ba. Một lệnh khác 80 triệu đồng được gửi đến tài khoản đã đóng và bị từ chối. Một trong hai lệnh hợp lệ được Bank B ghi Có trong ngày, lệnh còn lại đã quyết toán nhưng Bank A chỉ nhận được xác nhận vào ngày làm việc tiếp theo. Tình huống giúp phân tích đồng thời retry, hai nghĩa vụ thanh toán độc lập, trạng thái chưa rõ kết quả, ngày giá trị, ngày ghi sổ, số dư khả dụng và đối soát.

Các tên tổ chức, tài khoản, mã giao dịch, ngày giờ, phí và số tiền trong bài là dữ liệu giả định để học tập. Quy tắc pháp lý, giờ cắt, phí, thời điểm quyết toán, sơ đồ tài khoản và trách nhiệm của bên trung gian trong thực tế phải theo sản phẩm, hợp đồng và quy định của hệ thống thanh toán áp dụng.

## 1. Mục tiêu và phạm vi hồ sơ

### 1.1. Mục tiêu

Hồ sơ phải trả lời được:

- Ai là người ra lệnh, ai là chủ tài khoản nguồn và ai được quyền xác thực?
- Ai là người thụ hưởng, tài khoản nhận ở ngân hàng nào và trạng thái tài khoản tại ngày giao dịch?
- Bank A đã nhận, kiểm tra, giữ tiền và gửi lệnh khi nào?
- Bên trung gian T đã tiếp nhận, định tuyến, trả ACK và xác nhận kết quả ra sao?
- Bank B đã kiểm tra tài khoản nhận, ghi Có, từ chối hoặc trả lại tiền như thế nào?
- Tiền đã quyết toán hay mới chỉ có thông báo đã gửi/đã nhận?
- Số dư sổ cái, số dư khả dụng, khoản giữ, phí và hạn mức thay đổi ở từng thời điểm ra sao?
- Một lần gửi lại có phải cùng chỉ thị gốc hay là một lệnh mới?
- Giao dịch chưa rõ kết quả được theo dõi, tra soát và mang sang ngày sau như thế nào?
- Cuối cùng, sổ phụ, sổ cái, thông điệp trung gian và sao kê có khớp không?

### 1.2. Phạm vi

Case tập trung vào chuyển khoản nội địa bằng VND giữa hai ngân hàng qua một trung tâm chuyển mạch/bù trừ. Phạm vi bao gồm hồ sơ người chuyển và người thụ hưởng; tài khoản, trạng thái, quyền giao dịch và xác thực; ba chỉ thị thanh toán và các lần truyền lại; kiểm tra số dư, giữ tiền và phí; định tuyến qua bên trung gian; ACK, trạng thái cuối, quyết toán và ghi sổ; tài khoản nhận hợp lệ và tài khoản đã đóng; giao dịch timeout, xác nhận muộn và ngày giá trị/ngày posting; đối soát, sai lệch và tiêu chí nghiệm thu.

Không giả định T là ngân hàng thụ hưởng hoặc là chủ sở hữu tiền. Nếu một mô hình thực tế dùng ngân hàng đại lý/settlement bank làm trung gian giữ tiền, hồ sơ phải bổ sung vai trò, tài khoản nostro/vostro và bút toán của bên đó.

### 1.3. Sơ đồ các bên

Người chuyển: Công ty An Phát
→ Bank A: ngân hàng phục vụ người chuyển
→ Trung tâm T: chuyển mạch/bù trừ
→ Bank B: ngân hàng phục vụ người thụ hưởng
→ Người nhận: Công ty Minh Phát hoặc Công ty Đông Hà

T định tuyến thông điệp và cung cấp dữ liệu bù trừ/quyết toán. Bank A và Bank B chịu trách nhiệm về tài khoản khách hàng của mình, bút toán và thông báo cho khách hàng theo vai trò được quy định.

## 2. Hồ sơ các bên tham gia

### 2.1. Người chuyển tiền

| Thuộc tính | Dữ liệu hồ sơ |
|---|---|
| Tên pháp lý | Công ty TNHH An Phát |
| Mã khách hàng | CUS-A-771 |
| Loại khách hàng | Doanh nghiệp |
| Ngành nghề khai báo | Phân phối thiết bị văn phòng |
| Mục đích giao dịch | Thanh toán công nợ nhà cung cấp |
| Nguồn tiền | Doanh thu bán hàng và số dư tiền gửi |
| Ngân hàng phục vụ | Bank A |
| Tài khoản nguồn | 100-771-001 |
| Đồng tiền tài khoản | VND |
| Trạng thái KYC | Đã hoàn tất theo giả định của case |
| Người lập lệnh | Nguyễn Văn H, kế toán thanh toán |
| Người duyệt | Trần Thị K, giám đốc tài chính |
| Cơ chế xác thực | Người lập tạo lệnh; người duyệt xác thực riêng theo hạn mức doanh nghiệp |

Hồ sơ KYC và phân quyền của An Phát là căn cứ xác định người lập/duyệt có quyền yêu cầu chuyển tiền. Không dùng tên người thao tác trên màn hình thay cho quyền ký đã đăng ký.

### 2.2. Ngân hàng gửi Bank A

Bank A quản lý tài khoản nguồn 100-771-001, số dư, khoản giữ, hạn mức chuyển khoản, phí, bút toán ghi Nợ và quan hệ thanh toán với hệ thống T. Bank A phải kiểm tra tài khoản đang hoạt động; người lập/duyệt còn hiệu lực và đúng hạn mức; chỉ thị đã được xác thực; số dư khả dụng đủ cho số tiền và phí; giao dịch không vượt hạn mức; mã chỉ thị chưa được xử lý trước đó.

### 2.3. Bên trung gian Trung tâm T

| Thuộc tính | Dữ liệu hồ sơ |
|---|---|
| Tên | Trung tâm thanh toán T |
| Vai trò | Chuyển mạch và bù trừ thanh toán liên ngân hàng |
| Thành viên gửi | Bank A |
| Thành viên nhận | Bank B |
| Dữ liệu định tuyến | Mã ngân hàng nhận, tài khoản nhận, loại dịch vụ |
| Tham chiếu thông điệp | Message ID và Original Message Reference |
| Tham chiếu thanh toán | End-to-end ID / Payment Reference |
| Thông tin trạng thái | ACK tiếp nhận, trạng thái xử lý, settlement confirmation, reject/return |
| Vai trò với tài khoản khách hàng | Không trực tiếp ghi Có tài khoản tiền gửi của khách hàng trong case này |

ACK của T có thể chỉ xác nhận thông điệp đã được tiếp nhận hoặc định tuyến. Chỉ trạng thái được quy định là quyết toán cuối mới chứng minh nghĩa vụ thanh toán đã hoàn tất theo kênh.

### 2.4. Người thụ hưởng thứ nhất

| Thuộc tính | Dữ liệu hồ sơ |
|---|---|
| Tên pháp lý | Công ty CP Minh Phát |
| Mã khách hàng tại Bank B | CUS-B-881 |
| Ngân hàng nhận | Bank B |
| Tài khoản nhận | 200-881-001 |
| Đồng tiền | VND |
| Trạng thái tài khoản | Đang hoạt động, được phép nhận tiền |
| Mục đích nhận | Thu tiền bán thiết bị văn phòng |
| Tham chiếu công nợ | INV-MP-0627 |

### 2.5. Người thụ hưởng thứ hai

| Thuộc tính | Dữ liệu hồ sơ |
|---|---|
| Tên khai báo | Công ty TNHH Đông Hà |
| Mã khách hàng dự kiến | Chưa xác định được do tài khoản đã đóng |
| Ngân hàng nhận | Bank B |
| Tài khoản nhận khai báo | 200-881-099 |
| Trạng thái tại ngày giao dịch | Đã đóng trước ngày 30/06/2027 |
| Mục đích chuyển | Thanh toán một khoản công nợ khác |
| Kết quả kiểm tra | Không đủ điều kiện ghi Có |

Bank B phải trả kết quả từ chối theo mã lý do và tham chiếu giao dịch. Không được tự chuyển tiền sang một tài khoản khác có tên gần giống.

## 3. Hồ sơ tài khoản và số dư ban đầu

### 3.1. Tài khoản nguồn tại Bank A

Tài khoản 100-771-001 của An Phát có số dư tại đầu ngày 30/06/2027:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái đầu ngày | 800.000.000 VND |
| Khoản giữ hợp lệ từ giao dịch trước | 50.000.000 VND |
| Số dư khả dụng ban đầu | 750.000.000 VND |

Khoản giữ 50 triệu đã có mã Hold ID riêng, vẫn còn hiệu lực và không thuộc ba chỉ thị trong case. Không được giải phóng khoản giữ này khi xử lý TX-501, TX-502 hoặc TX-503.

### 3.2. Hạn mức và phí

Giả định chính sách của Bank A:

- Hạn mức chuyển liên ngân hàng theo ngày của An Phát đủ cho cả ba chỉ thị nếu được xác thực.
- Người duyệt có quyền duyệt từng lệnh trong case.
- Phí chuyển khoản do An Phát chịu: 10.000 VND cho mỗi lệnh thành công.
- Phí được đặt chỗ cùng lúc với tiền chuyển khi lệnh được nhận.
- Phí chỉ được ghi nhận khi giao dịch thành công.
- Lệnh bị từ chối không bị thu phí.
- Không có phí riêng của T được tính cho khách hàng trong case.

Đây là giả định để tính số dư. Nếu biểu phí thực tế thu phí khi tiếp nhận, khi gửi hoặc khi quyết toán, hồ sơ phải thay đổi thời điểm ghi nhận và hoàn phí tương ứng.

### 3.3. Tài khoản người thụ hưởng tại Bank B

| Tài khoản | Chủ tài khoản | Trạng thái | Kết quả dự kiến |
|---|---|---|---|
| 200-881-001 | Công ty CP Minh Phát | Đang hoạt động | Có thể ghi Có nếu thông tin và settlement hợp lệ |
| 200-881-099 | Công ty TNHH Đông Hà | Đã đóng | Từ chối ghi Có; trả trạng thái về hệ thống thanh toán |

## 4. Ba chỉ thị thanh toán trong hồ sơ

### 4.1. Danh sách chỉ thị

| Trường | TX-501 | TX-502 | TX-503 |
|---|---|---|---|
| Instruction ID | INS-501 | INS-502 | INS-503 |
| Request key | KEY-501 | KEY-502 | KEY-503 |
| Người chuyển | An Phát | An Phát | An Phát |
| Tài khoản nguồn | 100-771-001 | 100-771-001 | 100-771-001 |
| Người thụ hưởng | Minh Phát | Minh Phát | Đông Hà |
| Tài khoản nhận | 200-881-001 | 200-881-001 | 200-881-099 |
| Số tiền | 150.000.000 | 150.000.000 | 80.000.000 |
| Đồng tiền | VND | VND | VND |
| Phí dự kiến | 10.000 | 10.000 | 10.000 |
| Người duyệt | Trần Thị K | Trần Thị K | Trần Thị K |
| Sự kiện xác thực | AUTH-501 | AUTH-502 | AUTH-503 |
| Tính chất | Chỉ thị độc lập thứ nhất | Chỉ thị độc lập thứ hai | Chỉ thị độc lập thứ ba |

TX-501 và TX-502 có cùng tài khoản nguồn, người nhận, số tiền, đồng tiền và nội dung công nợ. Tuy nhiên, chúng có Instruction ID riêng, Request key riêng, sự kiện xác thực riêng và hai lần khách hàng chủ động xác nhận. Vì vậy, đây là hai nghĩa vụ thanh toán độc lập.

### 4.2. Các lần truyền của TX-501

| Attempt | Request key | Nội dung | Ý nghĩa |
|---|---|---|---|
| ATT-501-01 | KEY-501 | Chuyển 150m đến 200-881-001 | Lần gửi ban đầu |
| ATT-501-02 | KEY-501 | Giống hoàn toàn chỉ thị gốc | Retry sau timeout |
| ATT-501-03 | KEY-501 | Giống hoàn toàn chỉ thị gốc | Retry tiếp theo để tra cứu trạng thái |

Ba attempt trên cùng trỏ đến INS-501. Bank A chỉ tạo một Bank Transaction ID, một hold cho 150 triệu và phí 10.000, một nghĩa vụ thanh toán và một bộ bút toán khi thành công.

### 4.3. TX-502 là lệnh riêng, không phải retry của TX-501

TX-502 được An Phát tạo sau TX-501 với ý định thanh toán thêm một khoản 150 triệu theo chứng từ công nợ khác. Người duyệt xác thực TX-502 riêng và hệ thống cấp KEY-502. Mặc dù dữ liệu người nhận và số tiền giống TX-501, TX-502 là một chỉ thị mới.

Không được gộp TX-502 vào TX-501 theo quy tắc chống trùng chỉ vì cùng tài khoản, số tiền và người nhận. Cũng không được dùng KEY-501 cho TX-502.

### 4.4. TX-503 là lệnh riêng nhưng người nhận không hợp lệ

TX-503 có chỉ thị và xác thực riêng. Bank A có thể tiếp nhận và giữ tiền sau khi kiểm tra sơ bộ, nhưng Bank B xác định tài khoản 200-881-099 đã đóng. TX-503 bị từ chối trước khi hoàn tất quyết toán. Bank A phải giải phóng khoản giữ và phí dự kiến đúng một lần, không ghi Nợ cuối cùng cho lệnh này.

## 5. Hồ sơ chứng từ và bằng chứng

### 5.1. Bộ hồ sơ người chuyển

| Mã chứng từ | Nội dung | Mục đích kiểm tra |
|---|---|---|
| DOC-A-01 | Hồ sơ pháp lý và KYC doanh nghiệp An Phát | Xác định khách hàng và ngành nghề |
| DOC-A-02 | Hồ sơ tài khoản 100-771-001 | Xác định chủ tài khoản, trạng thái và đồng tiền |
| DOC-A-03 | Danh sách người lập/người duyệt | Kiểm tra thẩm quyền |
| DOC-A-04 | Chỉ thị chuyển INS-501 | Xác định ý định thanh toán thứ nhất |
| DOC-A-05 | Chỉ thị chuyển INS-502 | Xác định ý định thanh toán thứ hai |
| DOC-A-06 | Chỉ thị chuyển INS-503 | Xác định ý định thanh toán thứ ba |
| DOC-A-07 | Bằng chứng xác thực AUTH-501/502/503 | Chứng minh từng lệnh được duyệt riêng |
| DOC-A-08 | Sao kê tài khoản nguồn | Đối chiếu số dư và bút toán |
| DOC-A-09 | Bảng phí chuyển khoản | Kiểm tra phí 10.000/lệnh thành công |

### 5.2. Bộ hồ sơ Bank A

- Log tiếp nhận từng Instruction ID và Request key.
- Kết quả kiểm tra KYC, tài khoản, số dư, hạn mức và quyền duyệt.
- Hold ID cho từng lệnh và thời điểm tạo/giải phóng.
- Bank Transaction ID cho từng chỉ thị.
- Bản tin thanh toán gửi T.
- ACK và trạng thái trả về từ T.
- Bút toán Nợ/Có và Posting ID.
- Danh sách giao dịch unknown/late confirmation.
- Biên nhận đã trả cho khách hàng.

### 5.3. Bộ hồ sơ bên trung gian T

- Message ID và Original Message Reference.
- Sender Participant ID của Bank A.
- Receiver Participant ID của Bank B.
- End-to-end ID tương ứng INS-501/502/503.
- Thời điểm tiếp nhận và định tuyến.
- ACK tiếp nhận.
- Trạng thái xử lý và mã từ chối nếu có.
- Settlement reference, ngày giá trị và thời điểm quyết toán.
- Lịch sử gửi lại thông điệp/status.

### 5.4. Bộ hồ sơ Bank B

- Kết quả tra cứu tài khoản nhận tại ngày giao dịch.
- Trạng thái tài khoản và thông tin người thụ hưởng.
- Kết quả kiểm tra điều kiện ghi Có.
- Bút toán ghi Có tài khoản 200-881-001.
- Mã từ chối cho tài khoản 200-881-099.
- Sao kê tài khoản người thụ hưởng và settlement account.
- Biên nhận/thông báo cho khách hàng nhận theo quy trình.

### 5.5. Nguyên tắc dùng chứng từ

Chỉ thị khách hàng chứng minh ý định; xác thực chứng minh người có quyền đã chấp thuận; ACK chứng minh thông điệp đã được tiếp nhận ở một bước; settlement confirmation và sao kê chứng minh kết quả thanh toán theo quy tắc kênh; bút toán chứng minh ngân hàng đã ghi sổ. Không dùng một loại chứng từ thay cho tất cả các loại bằng chứng còn lại.

## 6. Dòng thời gian xử lý

Ngày nghiệp vụ D là 30/06/2027. Giờ cắt giả định của kênh là 16:30; Bank A chốt ảnh chụp cuối ngày lúc 17:00. Mọi thời gian trong case dùng múi giờ Việt Nam.

| Thời điểm | Sự kiện | TX-501 | TX-502 | TX-503 |
|---|---|---|---|---|
| 15:50 | Khách hàng tạo chỉ thị | INS-501 | Chưa tạo | Chưa tạo |
| 15:54 | Người duyệt xác thực | AUTH-501 | — | — |
| 15:58 | Bank A tiếp nhận và giữ tiền | Hold150m + fee10k | — | — |
| 16:00 | Ứng dụng timeout | Chưa nhận phản hồi cuối | — | — |
| 16:02 | Retry cùng KEY-501 | Trả trạng thái đang xử lý; không giữ thêm | — | — |
| 16:05 | Khách hàng tạo chỉ thị riêng | Đang xử lý | INS-502 | — |
| 16:08 | Người duyệt xác thực TX-502 | — | AUTH-502 | — |
| 16:10 | Bank A tiếp nhận và giữ tiền | — | Hold150m + fee10k | — |
| 16:12 | Khách hàng tạo TX-503 | — | — | INS-503 |
| 16:14 | Người duyệt xác thực TX-503 | — | — | AUTH-503 |
| 16:16 | Bank A tiếp nhận và giữ tiền | — | — | Hold80m + fee10k |
| 16:20 | Bank A gửi ba lệnh qua T | Sent | Sent | Sent |
| 16:21 | T trả ACK tiếp nhận | ACK, chưa phải settlement | ACK, chưa phải settlement | ACK, chưa phải settlement |
| 16:24 | Bank B xử lý TX-501 | Tài khoản nhận hợp lệ | — | — |
| 16:25 | Bank B xử lý TX-503 | — | — | Tài khoản đã đóng, reject |
| 16:27 | T xác nhận TX-501 quyết toán | Settled | — | — |
| 16:28 | Bank A nhận kết quả TX-501 | Posted | — | — |
| 16:29 | T và Bank B hoàn tất TX-502 | — | Settled/đã ghi Có tại Bank B | — |
| 16:30 | Đến giờ cắt | Thành công | Bank A chưa nhận xác nhận cuối | Bị từ chối |
| 17:00 | Bank A chốt EOD | Posted | Unknown tại Bank A, hold còn hiệu lực | Rejected, hold đã giải phóng |
| 09:10 ngày 01/07 | T gửi xác nhận muộn TX-502 | — | Bank A nhận settlement confirmation cho giao dịch ngày D | — |
| 09:15 ngày 01/07 | Bank A xử lý late posting | — | Post với value date D, posting date D+1 theo chính sách | — |

Điểm cần phân tích: TX-502 đã được T/Bank B quyết toán vào ngày D, nhưng Bank A chưa nhận được xác nhận cuối khi chốt sổ. Tại thời điểm EOD, Bank A phải giữ trạng thái unknown và reservation theo chính sách, đồng thời mở open item. Khi xác nhận đến ngày D+1, Bank A cập nhật đúng giao dịch gốc, giữ ngày giá trị D và ghi nhận ngày posting thực tế D+1 theo quy tắc late posting.

## 7. Kết quả xử lý tại từng bên

### 7.1. Bank A tiếp nhận và giữ tiền

Khi nhận mỗi chỉ thị hợp lệ, Bank A kiểm tra tài khoản nguồn 100-771-001 đang hoạt động; người lập và người duyệt đúng quyền; request key chưa gắn với chỉ thị khác; số tiền, đồng tiền và người nhận hợp lệ về mặt dữ liệu; số dư khả dụng và hạn mức đủ; phí dự kiến theo biểu phí.

Bank A tạo một hold cho số tiền và phí của từng chỉ thị. Retry TX-501 cùng KEY-501 chỉ truy xuất trạng thái INS-501, không tạo thêm hold. TX-502 có KEY-502 và AUTH-502 riêng nên được kiểm tra và giữ tiền như một lệnh độc lập.

### 7.2. T xử lý thông điệp

T kiểm tra định dạng, thành viên gửi/nhận, tham chiếu, khả năng định tuyến và trạng thái của thông điệp. T trả ACK cho các thông điệp được tiếp nhận. ACK không đồng nghĩa Bank B đã ghi Có.

T phải bảo đảm thông điệp retry TX-501 được liên kết với Original Message Reference của INS-501. TX-502 có End-to-end ID riêng. Không gộp hai lệnh độc lập thành một chỉ vì chúng có cùng số tiền và tài khoản nhận.

### 7.3. Bank B ghi Có và từ chối

Với TX-501 và TX-502, Bank B kiểm tra tài khoản 200-881-001 đang hoạt động, thông tin nhận phù hợp và không có hạn chế ngăn ghi Có. Khi settlement hoàn tất, Bank B ghi Có mỗi giao dịch 150 triệu cho Công ty Minh Phát.

Với TX-503, Bank B xác định tài khoản 200-881-099 đã đóng. Bank B không ghi Có cho tài khoản này và trả mã từ chối. Không tự chuyển 80 triệu sang tài khoản khác hoặc coi đây là tiền của Bank B.

### 7.4. Thông báo cho khách hàng

Bank A phải hiển thị TX-501 thành công sau khi có kết quả cuối; TX-502 ở trạng thái đang tra soát/chưa rõ kết quả tại EOD, sau đó cập nhật thành công khi có xác nhận; TX-503 bị từ chối và khoản giữ được giải phóng. Không thông báo TX-502 thất bại chỉ vì phản hồi đến muộn.

## 8. Tính số dư và khoản giữ tại Bank A

### 8.1. Tổng số tiền đặt giữ

Ba chỉ thị được giữ cả phí dự kiến:

| Chỉ thị | Tiền chuyển | Phí dự kiến | Tổng hold |
|---|---:|---:|---:|
| TX-501 | 150.000.000 | 10.000 | 150.010.000 |
| TX-502 | 150.000.000 | 10.000 | 150.010.000 |
| TX-503 | 80.000.000 | 10.000 | 80.010.000 |
| Hold cũ | — | — | 50.000.000 |
| **Tổng** | **380.000.000** | **30.000** | **430.030.000** |

Số dư khả dụng sau khi nhận ba chỉ thị:

\[
Available = 800.000.000 - 430.030.000 = 369.970.000\ VND
\]

Retry TX-501 không làm tăng tổng hold. Nếu ngân hàng giữ thêm 150.010.000 cho mỗi retry, số dư khả dụng sẽ bị tính sai.

### 8.2. Ảnh chụp EOD ngày D

TX-501 đã post; TX-503 bị từ chối và hold được giải phóng; TX-502 vẫn unknown ở Bank A và hold còn hiệu lực. Hold cũ 50 triệu vẫn giữ.

Số dư sổ cái sau TX-501:

\[
Ledger_D = 800.000.000 - 150.010.000 = 649.990.000\ VND
\]

Tổng hold còn lại:

\[
Holds_D = 50.000.000 + 150.010.000 = 200.010.000\ VND
\]

Số dư khả dụng cuối ngày:

\[
Available_D = 649.990.000 - 200.010.000 = 449.980.000\ VND
\]

| Chỉ tiêu | EOD ngày D |
|---|---:|
| Số dư sổ cái | 649.990.000 |
| Hold cũ | 50.000.000 |
| Hold TX-501 | 0 |
| Hold TX-502 | 150.010.000 |
| Hold TX-503 | 0 |
| Tổng hold còn lại | 200.010.000 |
| Số dư khả dụng | 449.980.000 |
| TX-502 | Unknown/open item |

TX-503 không còn hold vì đã có xác nhận từ chối. TX-502 vẫn giữ tiền vì Bank A chưa biết kết quả cuối; không giải phóng hold chỉ vì đã hết giờ cắt.

### 8.3. Sau khi TX-502 được xác nhận ngày D+1

Ngày 01/07, Bank A nhận settlement confirmation cho TX-502, với value date 30/06 và posting date 01/07. Bank A ghi Nợ tiền gửi khách hàng 150 triệu và ghi nhận phí 10.000; đồng thời giải phóng hold TX-502 đúng một lần.

\[
Ledger_{D+1} = 649.990.000 - 150.010.000 = 499.980.000\ VND
\]

Sau khi giải phóng hold TX-502, chỉ còn hold cũ 50 triệu:

\[
Available_{D+1} = 499.980.000 - 50.000.000 = 449.980.000\ VND
\]

| Chỉ tiêu | EOD ngày D | Sau late posting ngày D+1 |
|---|---:|---:|
| Số dư sổ cái | 649.990.000 | 499.980.000 |
| Hold cũ | 50.000.000 | 50.000.000 |
| Hold TX-502 | 150.010.000 | 0 |
| Số dư khả dụng | 449.980.000 | 449.980.000 |

Số dư khả dụng không đổi khi TX-502 chuyển từ hold sang posting vì khoản 150.010.000 đã bị loại khỏi khả dụng từ trước; khi post, ledger giảm đúng bằng khoản hold được giải phóng. Đây là kiểm tra quan trọng để phát hiện trừ tiền hai lần.

## 9. Bút toán tại Bank A

Các tài khoản dưới đây là tên mô tả cho case. Bank A phải dùng sơ đồ tài khoản thực tế.

### 9.1. TX-501 thành công ngày D

Ghi Nợ tài khoản tiền gửi khách hàng 150 triệu, ghi Có nghĩa vụ thanh toán liên ngân hàng 150 triệu và ghi Có thu nhập phí 10.000:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng An Phát | | 150.010.000 |
| | Phải trả thanh toán liên ngân hàng/clearing payable | 150.000.000 |
| | Thu nhập phí chuyển khoản | 10.000 |

Khi nghĩa vụ thanh toán được quyết toán qua tài khoản thanh toán thành viên:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing payable | | 150.000.000 |
| | Tài sản tiền tại tài khoản thanh toán/settlement account | 150.000.000 |

Bút toán thực tế có thể được thiết kế theo sơ đồ tài khoản và thời điểm quyết toán của hệ thống. Điểm bắt buộc là chỉ ghi nhận một lần cho TX-501.

### 9.2. TX-502 được xác nhận muộn

Khi Bank A nhận xác nhận vào ngày D+1 và ghi sổ:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán khách hàng An Phát | | 150.010.000 |
| | Phải trả thanh toán liên ngân hàng/clearing payable | 150.000.000 |
| | Thu nhập phí chuyển khoản | 10.000 |

Sau đó đối chiếu settlement reference ngày D và ghi nhận/đối chiếu tài khoản thanh toán theo chính sách late posting. Không tạo bút toán thứ hai chỉ vì cùng một settlement xuất hiện trong thông điệp trạng thái và sao kê.

Bút toán đối ứng cho phần quyết toán 150 triệu đã xảy ra ngày D nhưng được ghi nhận tại Bank A vào D+1:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing payable | | 150.000.000 |
| | Tài sản tiền tại tài khoản thanh toán/settlement account | 150.000.000 |

Giữ value date 30/06/2027 và posting date 01/07/2027 theo chính sách. Nếu sơ đồ tài khoản thực tế dùng tài khoản clearing/suspense cho chênh lệch thời điểm, hồ sơ phải thể hiện rõ tài khoản đó và cách tất toán khi nhận sao kê.

### 9.3. TX-503 bị từ chối

TX-503 bị từ chối trước settlement. Không ghi Nợ tiền gửi khách hàng và không ghi Có phí. Chỉ cập nhật hold TX-503 từ active sang released/cancelled:

| Chỉ tiêu | Trước từ chối | Sau từ chối |
|---|---:|---:|
| Ledger do TX-503 | Không thay đổi | Không thay đổi |
| Hold TX-503 | 80.010.000 | 0 |
| Available tăng | — | 80.010.000 |
| Phí thu | 0 | 0 |

## 10. Bút toán tại Bank B và vai trò của T

### 10.1. Bank B ghi Có TX-501

Khi nhận settlement 150 triệu và xác định tài khoản 200-881-001 hợp lệ:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tài sản tiền tại tài khoản thanh toán/settlement account | | 150.000.000 |
| | Tiền gửi thanh toán Công ty Minh Phát | 150.000.000 |

### 10.2. Bank B ghi Có TX-502

TX-502 là chỉ thị riêng, nên Bank B ghi Có thêm 150 triệu với settlement reference riêng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tài sản tiền tại tài khoản thanh toán/settlement account | | 150.000.000 |
| | Tiền gửi thanh toán Công ty Minh Phát | 150.000.000 |

Tổng tiền gửi của Minh Phát tăng 300 triệu từ hai giao dịch độc lập.

### 10.3. Bank B từ chối TX-503

Do tài khoản 200-881-099 đã đóng, Bank B không ghi Có tiền gửi khách hàng. Bank B trả mã từ chối về T/Bank A. Nếu tiền chưa được quyết toán vào Bank B thì không tạo bút toán tiền gửi hoặc tài sản nhận cuối cùng. Nếu quy tắc kênh đã có bút toán clearing trung gian, phải đảo/đóng đúng tài khoản clearing theo bằng chứng; không ghi Có tài khoản khách hàng đã đóng.

### 10.4. Trung tâm T

T lưu các sự kiện:

- Nhận thông điệp từ Bank A.
- Kiểm tra thành viên gửi/nhận và định dạng.
- Gắn Message ID/Original Message Reference.
- Định tuyến sang Bank B.
- Nhận ACK và trạng thái của Bank B.
- Cung cấp settlement reference và dữ liệu quyết toán.
- Trả lại trạng thái cho Bank A.

Trong case này T không ghi Nợ tài khoản An Phát và không ghi Có tài khoản Minh Phát. T cũng không tạo một khoản tiền gửi khách hàng của riêng mình. Nếu T thu phí dịch vụ theo hợp đồng, phí đó phải được ghi nhận riêng và không được tự khấu trừ vào tiền gốc của người thụ hưởng khi chưa có căn cứ.

## 11. Phân biệt retry và hai lệnh hợp lệ cùng số tiền

### 11.1. TX-501 retry

ATT-501-01, ATT-501-02 và ATT-501-03 đều có KEY-501 và cùng nội dung INS-501. Chúng là ba lần truyền của một chỉ thị:

- Một Bank Transaction ID.
- Một hold 150.010.000.
- Một settlement 150.000.000.
- Một phí 10.000.
- Một lần ghi Nợ tiền gửi khách hàng.

### 11.2. TX-502 độc lập

TX-502 có INS-502, KEY-502 và AUTH-502 riêng. Khách hàng đã chủ động xác nhận thanh toán thêm 150 triệu. TX-502 phải được kiểm tra số dư/hạn mức riêng và tạo một hold riêng. Khi thành công, Bank A ghi Nợ thêm 150.010.000, Bank B ghi Có thêm 150 triệu.

### 11.3. Bảng so sánh

| Tiêu chí | Retry TX-501 | Lệnh độc lập TX-502 |
|---|---|---|
| Instruction ID | INS-501 | INS-502 |
| Request key | KEY-501 | KEY-502 |
| Xác thực | AUTH-501 | AUTH-502 |
| Ý định khách hàng | Một ý định, nhiều lần truyền | Ý định thanh toán thứ hai |
| Hold | Một hold | Một hold riêng |
| Settlement | Một dòng | Một dòng riêng |
| Posting tại Bank A | Một lần | Một lần riêng |
| Ghi Có tại Bank B | Một lần | Một lần riêng |

Không dùng cặp tài khoản/số tiền giống nhau làm khóa chống trùng duy nhất. Không dùng một request key cho hai chỉ thị độc lập. Khi hai chỉ thị có mã khác nhau nhưng thiếu bằng chứng xác thực riêng, phải tra soát ý định thay vì tự động gộp hoặc tự động ghi Nợ.

## 12. Đối soát giữa ba bên

### 12.1. Đối soát Bank A

Bank A đối chiếu:

- INS-501/502/503 và các Request key.
- Các lần truyền của TX-501.
- Hold ID, số tiền và trạng thái giải phóng.
- Bank Transaction ID và Payment Reference.
- Bản tin gửi T và phản hồi từ T.
- Settlement confirmation và sao kê tài khoản thanh toán.
- Bút toán tiền gửi, clearing payable và phí.
- Số dư sổ cái và số dư khả dụng.

### 12.2. Đối soát T

T đối chiếu:

- Thông điệp nhận từ Bank A.
- Thông điệp định tuyến sang Bank B.
- ACK và trạng thái từ Bank B.
- Original Message Reference của retry TX-501.
- End-to-end ID riêng của TX-502.
- Reject code TX-503.
- Settlement reference và tổng tiền quyết toán.

### 12.3. Đối soát Bank B

Bank B đối chiếu:

- Hai khoản nhận 150 triệu cho tài khoản 200-881-001.
- Một yêu cầu 80 triệu đến tài khoản 200-881-099 đã đóng và bị từ chối.
- Settlement reference từng giao dịch.
- Bút toán ghi Có và sao kê khách hàng Minh Phát.
- Không có bút toán ghi Có cho tài khoản Đông Hà đã đóng.

### 12.4. Bảng kiểm tra cuối cùng

| Chỉ tiêu | Bank A | T | Bank B |
|---|---|---|---|
| TX-501 | Một lần debit/fee | Một settlement reference | Một credit 150m |
| Retry TX-501 | Không phát sinh debit/hold mới | Cùng original reference | Không phát sinh credit mới |
| TX-502 | Một debit/fee, late posting D+1 | Một settlement reference riêng | Một credit 150m |
| TX-503 | Release hold, không debit/fee | Một trạng thái reject | Không credit tài khoản đóng |
| Tổng tiền chuyển thành công | 300m principal | 300m settled | 300m credited |
| Tổng phí Bank A | 20.000 | Không thu trong case | Không thu trong case |

Nếu T báo 300 triệu đã quyết toán nhưng Bank A chỉ ghi nhận 150 triệu tại EOD ngày D, đây là open item do xác nhận TX-502 đến muộn. Không tự ghi thêm một debit chưa có bằng chứng; giữ hold, mở tra soát và hoàn tất late posting ngày D+1.

## 13. Giao dịch chưa rõ kết quả và xử lý qua ngày

### 13.1. Trạng thái tại EOD ngày D

TX-502 đã được Bank B ghi Có và T xác nhận settlement vào 16:29 ngày D, nhưng Bank A chưa nhận được thông điệp kết quả cuối. Tại góc nhìn của Bank A lúc 17:00:

- Giao dịch gốc INS-502 đã được tiếp nhận và gửi đi.
- Có ACK tiếp nhận từ T.
- Chưa có settlement confirmation cuối tại Bank A.
- Hold 150.010.000 vẫn active.
- Trạng thái là unknown/open item.
- Không tạo retry bằng KEY mới.
- Không giải phóng hold khi chưa có bằng chứng lệnh không còn khả năng thanh toán.

### 13.2. Xử lý ngày D+1

Khi T gửi xác nhận muộn:

1. Đối chiếu INS-502, Bank Transaction ID và settlement reference.
2. Xác minh ngày/giờ settlement thực tế là 16:29 ngày D.
3. Đối chiếu sao kê và dữ liệu quyết toán.
4. Chuyển trạng thái gốc từ unknown sang settled.
5. Ghi sổ theo chính sách late posting, giữ value date D và posting date D+1.
6. Giải phóng hold TX-502 đúng một lần.
7. Cập nhật biên nhận cho khách hàng.
8. Đóng open item sau khi GL, sổ phụ và sao kê khớp.

### 13.3. Nếu kết quả muộn là từ chối

Nếu T/Bank B xác nhận TX-502 bị từ chối:

- Không ghi Nợ tiền gửi cho TX-502.
- Giải phóng hold 150.010.000.
- Không thu phí 10.000 theo giả định của case.
- Cập nhật rejection code và thời điểm.
- Trả kết quả từ chối cho khách hàng.
- Đóng open item sau khi số dư khả dụng và sao kê khớp.

Không suy đoán thành công hoặc thất bại từ việc khách hàng chưa thấy tiền; phải dùng kết quả chính thức.

## 14. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| TX-501 được gửi lại cùng KEY-501 | Instruction ID và payload | Một giao dịch gốc, không tạo hold/debit/credit mới |
| TX-502 cùng số tiền/người nhận với TX-501 | Instruction ID và AUTH riêng | Hai lệnh độc lập |
| Cùng key nhưng đổi tài khoản nhận | Payload fingerprint | Từ chối xung đột, không ghi đè lệnh gốc |
| T nhận ACK nhưng chưa có settlement | Loại ACK và settlement reference | Giữ pending/unknown |
| Bank B đã ghi Có nhưng Bank A chưa nhận kết quả | Statement và reference | Open item/late confirmation; không retry bằng mã mới |
| T gửi lại settlement message | Original Message Reference | Chỉ một settlement/posting |
| Bank B từ chối tài khoản đã đóng | Account status và reject code | Không ghi Có; giải phóng hold tại Bank A sau xác nhận |
| Lệnh bị từ chối sau giờ cắt | Ngày/giờ và kết quả cuối | Ghi nhận ngày xử lý thực tế; release đúng một lần |
| Hold đã chuyển sang posted nhưng chưa release | Hold ID và Posting ID | Giải phóng hold tương ứng, tránh trừ khả dụng hai lần |
| Phí bị thu cho TX-503 dù bị từ chối | Fee posting và policy | Hoàn/đảo phí sai |
| Sao kê và realtime message cùng mô tả TX-501 | Settlement reference | Một lần ghi nhận dòng tiền |
| TX-502 xác nhận sang ngày sau | Value date và posting date | Late posting có liên kết giao dịch gốc |
| Tài khoản nhận có tên gần giống nhưng số tài khoản sai | Account number và định danh | Không tự chuyển sang tài khoản khác |
| Khách hàng phủ nhận TX-502 | AUTH-502 và chứng từ | Mở tra soát; không tự gộp vào TX-501 |
| Hai lệnh cùng nguồn và số tiền nhưng một lệnh không có xác thực | Authorization evidence | Dừng lệnh thiếu căn cứ, không coi là lệnh độc lập hợp lệ |

## 15. Câu hỏi thực hành cho người học

Sử dụng hồ sơ và dữ liệu trong phần 2 đến phần 6 để trả lời. Khi tính số dư, ghi rõ số dư sổ cái, hold, số dư khả dụng, ngày giá trị và ngày posting. Không cộng dồn các lần retry thành giao dịch mới.

1. Xác định các bên tham gia và trách nhiệm của Bank A, Trung tâm T, Bank B, người chuyển và người thụ hưởng.
2. Lập danh sách chứng từ tối thiểu để chứng minh chỉ thị, xác thực, tiếp nhận, định tuyến, settlement và posting của TX-501.
3. Giải thích vì sao ATT-501-01, ATT-501-02 và ATT-501-03 chỉ là một chỉ thị.
4. Giải thích vì sao TX-502 là lệnh độc lập dù cùng nguồn, người nhận và số tiền với TX-501.
5. Tính tổng hold sau khi Bank A tiếp nhận ba lệnh, bao gồm phí dự kiến và hold cũ.
6. Tính số dư khả dụng ngay sau khi cả ba lệnh được giữ.
7. Xác định bút toán của Bank A cho TX-501 và TX-502 khi mỗi lệnh thành công.
8. Xác định kết quả và tác động số dư khi TX-503 bị từ chối do tài khoản nhận đã đóng.
9. Tại EOD ngày D, TX-502 có trạng thái gì ở Bank A? Vì sao không được giải phóng hold hoặc kết luận thất bại?
10. Tính ledger, tổng hold và available của Bank A tại EOD ngày D.
11. Khi xác nhận TX-502 đến ngày D+1, cần giữ lại những mốc ngày nào và thực hiện những bước đối soát nào?
12. Tính ledger và available sau khi TX-502 được ghi sổ muộn.
13. Bank B cần có bao nhiêu khoản ghi Có cho Minh Phát? Có ghi Có cho Đông Hà không?
14. T có thể dùng ACK tiếp nhận làm bằng chứng cuối cùng về việc người thụ hưởng đã nhận tiền không? Giải thích.
15. Đề xuất các trường hợp kiểm thử để phát hiện duplicate hold, duplicate debit, duplicate credit và bỏ sót lệnh độc lập.

## 16. Tự đối chiếu kết quả

Phần này dùng để kiểm tra cách lập hồ sơ và số liệu sau khi người học đã hoàn thành câu hỏi.

### 16.1. Phân loại chỉ thị

- TX-501 có ba lần truyền nhưng một Instruction ID INS-501, một Request key KEY-501 và một AUTH-501: một chỉ thị, một nghĩa vụ.
- TX-502 có INS-502, KEY-502 và AUTH-502 riêng: chỉ thị độc lập thứ hai.
- TX-503 có INS-503, KEY-503 và AUTH-503 riêng: chỉ thị độc lập thứ ba, nhưng bị từ chối do tài khoản nhận đã đóng.

### 16.2. Tính hold và available sau khi nhận ba lệnh

\[
Hold_{new} = 150.010.000 + 150.010.000 + 80.010.000 = 380.030.000
\]

\[
TotalHolds = 50.000.000 + 380.030.000 = 430.030.000
\]

\[
Available = 800.000.000 - 430.030.000 = 369.970.000
\]

Ba lần truyền của TX-501 không làm phát sinh thêm 150.010.000. Nếu cộng retry thành lệnh mới, kết quả khả dụng sẽ sai.

### 16.3. Số dư tại EOD ngày D

TX-501 đã ghi Nợ 150.010.000; TX-503 bị từ chối nên release 80.010.000; TX-502 vẫn unknown và giữ 150.010.000:

\[
Ledger_D = 800.000.000 - 150.010.000 = 649.990.000
\]

\[
Holds_D = 50.000.000 + 150.010.000 = 200.010.000
\]

\[
Available_D = 649.990.000 - 200.010.000 = 449.980.000
\]

### 16.4. Số dư sau late posting TX-502

\[
Ledger_{D+1} = 649.990.000 - 150.010.000 = 499.980.000
\]

\[
Available_{D+1} = 499.980.000 - 50.000.000 = 449.980.000
\]

Available không đổi khi TX-502 chuyển từ hold sang posted vì ledger giảm đúng số tiền hold được giải phóng. Nếu available giảm thêm 150.010.000 thì có thể hold chưa được giải phóng; nếu available tăng 150.010.000 trước khi có kết quả cuối thì có thể hold đã bị giải phóng quá sớm.

### 16.5. Kết quả tại Bank B và T

- Bank B ghi Có Minh Phát hai lần, mỗi lần 150 triệu, tổng 300 triệu.
- Bank B không ghi Có Đông Hà 80 triệu vì tài khoản đã đóng.
- T có hai settlement thành công TX-501/TX-502 và một reject TX-503.
- Các retry của TX-501 cùng tham chiếu giao dịch gốc, không tạo settlement thứ hai.
- Bank A có một open item TX-502 tại EOD ngày D; đóng sau khi nhận xác nhận muộn và đối chiếu xong.

## 17. Tiêu chí nghiệm thu hồ sơ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FT-01 | Hồ sơ có người chuyển, chủ tài khoản nguồn và ngân hàng gửi | Xác định được Công ty An Phát, CUS-A-771, Bank A |
| FT-02 | Hồ sơ có người thụ hưởng và ngân hàng nhận | Xác định được Minh Phát/Đông Hà và Bank B |
| FT-03 | Hồ sơ mô tả rõ vai trò bên trung gian T | T định tuyến/bù trừ; ACK không đồng nghĩa settlement |
| FT-04 | Có KYC, trạng thái tài khoản và quyền lập/duyệt | Chứng minh được quyền tạo và xác thực lệnh |
| FT-05 | TX-501 có ba attempt cùng key và payload | Chỉ một Instruction ID/Bank Transaction ID |
| FT-06 | TX-502 có key và AUTH riêng | Được phân loại là lệnh độc lập |
| FT-07 | TX-501 và TX-502 cùng số tiền/người nhận | Không tự gộp theo payload giống nhau |
| FT-08 | TX-503 gửi đến tài khoản đã đóng | Bank B từ chối; không ghi Có Đông Hà |
| FT-09 | Hold cũ50m và ba hold mới | Tổng hold430.030.000 |
| FT-10 | Sau khi giữ cả ba lệnh | Available369.970.000 |
| FT-11 | Retry TX-501 khi lệnh gốc đang xử lý | Không tạo hold hoặc phí dự kiến lần hai |
| FT-12 | TX-501 thành công | Bank A ghi Nợ150.010.000; Bank B ghi Có150.000.000 |
| FT-13 | TX-502 thành công | Có một bộ bút toán riêng150m principal và10k fee |
| FT-14 | TX-503 bị từ chối | Release80.010.000; không debit và không thu phí |
| FT-15 | EOD ngày D, TX-502 chưa có kết quả cuối ở Bank A | Giữ unknown/open item và hold150.010.000 |
| FT-16 | EOD ngày D sau TX-501 post | Ledger649.990.000 |
| FT-17 | EOD ngày D sau release TX-503 | Holds còn200.010.000 |
| FT-18 | EOD ngày D | Available449.980.000 |
| FT-19 | ACK từ T nhưng chưa settlement | Không đánh dấu giao dịch thành công cuối |
| FT-20 | TX-502 được xác nhận ngày D+1, value date D | Giữ value date D và posting date D+1 theo chính sách |
| FT-21 | TX-502 late posting | Ledger499.980.000; hold cũ50m; available449.980.000 |
| FT-22 | Bank B xử lý TX-501 và TX-502 | Minh Phát tăng tiền gửi tổng300m |
| FT-23 | Bank B xử lý TX-503 | Không ghi Có tài khoản đã đóng |
| FT-24 | T gửi lại status/settlement message TX-501 | Không tạo posting hoặc settlement lần hai |
| FT-25 | Bank A nhận statement và realtime message cùng settlement | Chỉ ghi nhận một dòng tiền |
| FT-26 | TX-502 chưa rõ kết quả tại EOD | Có owner, hold, reference, tuổi tồn và hạn tra soát |
| FT-27 | Phí của hai giao dịch thành công | Tổng phí Bank A20.000 |
| FT-28 | Phí TX-503 bị từ chối | Không ghi nhận phí theo giả định case |
| FT-29 | Sổ phụ, GL, clearing và settlement reference | Đối chiếu được từng giao dịch và tổng300m thành công |
| FT-30 | Đóng hồ sơ | Có đủ chứng từ, bút toán, trạng thái cuối và người phê duyệt |

## 18. Checklist hoàn thiện hồ sơ chuyển tiền

- [ ] Xác định rõ người chuyển, người thụ hưởng và chủ tài khoản.
- [ ] Có hồ sơ KYC và trạng thái tài khoản tại ngày giao dịch.
- [ ] Có danh sách người lập/người duyệt và bằng chứng xác thực.
- [ ] Có Instruction ID và Request key riêng cho từng chỉ thị.
- [ ] Có lịch sử từng lần truyền và liên kết retry với chỉ thị gốc.
- [ ] Có dữ liệu Bank Transaction ID, Message ID và Settlement Reference.
- [ ] Phân biệt ACK tiếp nhận với settlement confirmation.
- [ ] Có kết quả kiểm tra tài khoản nhận tại Bank B.
- [ ] Có trạng thái hold, phí, ledger và available theo từng mốc.
- [ ] Có bút toán Nợ/Có tại Bank A và Bank B.
- [ ] Có mã từ chối cho tài khoản đã đóng.
- [ ] Có hồ sơ open item cho giao dịch unknown.
- [ ] Có value date và posting date khi kết quả đến muộn.
- [ ] Có đối soát giữa Bank A, T, Bank B và sao kê.
- [ ] Có người phụ trách, thời hạn tra soát và bằng chứng đóng hồ sơ.

Một hồ sơ chuyển tiền qua hai ngân hàng và một bên trung gian chỉ hoàn chỉnh khi nối được chỉ thị khách hàng với lần tiếp nhận tại Bank A, thông điệp và trạng thái tại T, kết quả ghi Có/từ chối tại Bank B, bút toán và sao kê của từng ngân hàng. Nhiều lần gửi lại của một chỉ thị không tạo thêm nghĩa vụ; hai chỉ thị có mã và xác thực riêng phải được xử lý riêng dù cùng tài khoản nguồn, người nhận và số tiền. Khi kết quả chưa rõ, phải bảo toàn khoản giữ hợp lệ, ghi nhận open item và chỉ hoàn tất sau khi settlement, số dư và bút toán đã được đối soát.
