# Thực hành đối chiếu giao dịch gốc với chuỗi hoàn trả

## 1. Mục tiêu nghiệp vụ

Tra soát chuyển tiền không kết thúc ở việc tìm thấy một thông báo hoàn trả. Ngân hàng phải nối được toàn bộ chuỗi từ chỉ thị gốc của khách hàng, bút toán ghi Nợ, thông điệp chuyển tiền, clearing/settlement, phản hồi của ngân hàng nhận, chỉ thị hoàn trả, tiền hoàn thực nhận và bút toán ghi Có lại khách hàng.

Mỗi mắt xích có định danh và bằng chứng riêng. Một thông điệp hoàn trả bị gửi lại không tạo thêm một khoản hoàn. Hai giao dịch gốc độc lập có thể cùng số tiền và cùng người thụ hưởng; nếu mỗi giao dịch có mã chỉ thị riêng và được khách hàng xác nhận riêng, cả hai đều có thể làm giảm số dư tài khoản nguồn. Nếu cả hai bị trả lại, phải đối chiếu hai chuỗi hoàn trả riêng.

Bài thực hành này giúp người học:

- Phân biệt giao dịch gốc, lần truyền lại, thông điệp từ chối, chỉ thị hoàn trả và settlement hoàn trả.
- Đối chiếu mã tham chiếu xuyên suốt giữa ngân hàng chuyển, hệ thống thanh toán và ngân hàng nhận.
- Xác định bút toán nào đã phát sinh, khoản phải trả/phải thu nào còn tồn và số dư khách hàng phải là bao nhiêu.
- Phân biệt retry cùng mã hoàn trả với hai khoản hoàn trả hợp lệ.
- Xử lý tiền hoàn chưa về, hoàn một phần, hoàn trùng hoặc dữ liệu đối tác không khớp.
- Đưa ra kết luận tra soát có căn cứ và tiêu chí nghiệm thu kiểm chứng được.

Phạm vi là nghiệp vụ chuyển tiền và hoàn trả. Quy tắc hủy, tính chung cuộc của settlement, phí, thời hạn tra soát và thẩm quyền điều chỉnh phải theo hợp đồng, quy định pháp luật và quy tắc hệ thống thanh toán đang áp dụng.

## 2. Mô hình hồ sơ và chuỗi tham chiếu

### 2.1. Các hồ sơ phải liên kết

| Hồ sơ/sự kiện | Nội dung cần giữ | Liên kết bắt buộc |
|---|---|---|
| Chỉ thị gốc của khách hàng | Chủ tài khoản, tài khoản nguồn, người nhận, tài khoản đích, số tiền, đồng tiền, phí, xác thực và phê duyệt | Mã chỉ thị khách hàng |
| Giao dịch tại ngân hàng chuyển | Mã giao dịch nội bộ, thời điểm tiếp nhận, trạng thái và mã bút toán ghi Nợ | Mã chỉ thị gốc |
| Thông điệp thanh toán đi | Mã tham chiếu end-to-end, mã hệ thống, dữ liệu người nhận và số tiền | Mã giao dịch ngân hàng chuyển |
| Clearing/settlement gốc | Kết quả xử lý, mã settlement, số tiền quyết toán và ngày giá trị | Mã thông điệp thanh toán |
| Thông điệp đến tại ngân hàng nhận | Mã giao dịch đến, kết quả xác minh người thụ hưởng, trạng thái ghi Có | Mã tham chiếu gốc |
| Thông báo từ chối/không thể ghi Có | Mã lý do, thời điểm, bên phát hành và căn cứ | Mã giao dịch gốc |
| Chỉ thị hoàn trả | Mã hoàn trả nghiệp vụ, mã giao dịch gốc, số tiền, đồng tiền và lý do | Mã giao dịch gốc và mã từ chối |
| Settlement hoàn trả | Mã settlement hoàn, số tiền thực chuyển về, ngày giá trị và tài khoản quyết toán | Mã hoàn trả nghiệp vụ |
| Bút toán hoàn tiền khách hàng | Mã bút toán ghi Có lại, tài khoản nguồn, số tiền và thời điểm | Mã giao dịch gốc và mã hoàn trả |

Không dùng một mã duy nhất thay thế toàn bộ các định danh. Mã lần truyền có thể thay đổi khi gửi lại thông điệp; mã giao dịch gốc và mã hoàn trả nghiệp vụ phải ổn định để nhận diện cùng một nghĩa vụ.

### 2.2. Chuỗi tham chiếu chuẩn

Chuỗi đối chiếu điển hình:

1. Mã chỉ thị khách hàng.
2. Mã giao dịch nội bộ tại ngân hàng chuyển.
3. Mã tham chiếu end-to-end và mã clearing.
4. Mã settlement của khoản tiền đi.
5. Mã giao dịch đến tại ngân hàng nhận.
6. Mã từ chối hoặc mã yêu cầu hoàn trả.
7. Mã hoàn trả nghiệp vụ tại ngân hàng nhận.
8. Mã settlement của khoản tiền quay về.
9. Mã bút toán ghi Có lại tài khoản khách hàng.

Nếu một hệ thống không hỗ trợ cùng một mã xuyên suốt, hồ sơ phải lưu bảng ánh xạ giữa các mã và bảo đảm truy ngược hai chiều. Tra soát chỉ dựa vào tên khách hàng, số tiền và ngày giao dịch là chưa đủ để kết luận hai bản ghi thuộc cùng một giao dịch.

### 2.3. Phân biệt mã giao dịch gốc và mã hoàn trả

- Mã giao dịch gốc định danh nghĩa vụ chuyển tiền ban đầu.
- Mã hoàn trả định danh một yêu cầu trả lại tiền gắn với giao dịch gốc.
- Mã thông điệp định danh một lần truyền dữ liệu; cùng một mã hoàn trả có thể được truyền qua nhiều thông điệp.
- Mã settlement hoàn trả chứng minh tiền đã thực sự được quyết toán về ngân hàng chuyển theo quy tắc của tuyến thanh toán.

Một giao dịch gốc có thể có một yêu cầu hoàn toàn phần hoặc nhiều yêu cầu hoàn một phần nếu hệ thống và hợp đồng cho phép. Vì vậy, không được dùng riêng mã giao dịch gốc để tự động loại bỏ mọi yêu cầu hoàn tiếp theo. Phải kiểm tra mã hoàn trả, số tiền đã hoàn, số tiền còn có thể hoàn và quy tắc hoàn từng phần.

## 3. Tình huống thực hành

### 3.1. Bối cảnh và giả định

Ngân hàng X phục vụ khách hàng A. Ngân hàng Y phục vụ người thụ hưởng B. Hai ngân hàng xử lý chuyển tiền nội tệ qua một hệ thống thanh toán có xác nhận settlement riêng cho từng giao dịch.

Các giả định của bài:

- Đơn vị tiền là VND.
- Không có phí chuyển tiền, phí hoàn trả hoặc chênh lệch tỷ giá trong tình huống chính.
- Ngân hàng X ghi Nợ tài khoản A khi chấp nhận lệnh.
- Settlement gốc hoàn tất trước khi ngân hàng Y xử lý ghi Có người thụ hưởng.
- Ngân hàng X chỉ ghi Có lại A sau khi xác nhận đã nhận tiền hoàn trả trong settlement.
- Tài khoản B1 đã đóng nên không thể nhận ghi Có; tài khoản B2 đang hoạt động và nhận tiền được.
- Các thời điểm và mã bên dưới là dữ liệu mô phỏng để thực hành đối chiếu, không phải mã giao dịch thực tế.

### 3.2. Số dư ban đầu

| Chủ thể | Tài khoản | Số dư ghi sổ đầu kỳ | Số dư khả dụng đầu kỳ |
|---|---|---:|---:|
| Khách hàng A tại X | A-001 | 40.000.000 | 40.000.000 |
| Người thụ hưởng B tại Y | B-001 (đã đóng) | 0 | 0 |
| Người thụ hưởng B tại Y | B-002 (đang hoạt động) | 3.000.000 | 3.000.000 |

Không có khoản giữ, phong tỏa hoặc giao dịch nào khác ảnh hưởng đến số dư trong ví dụ.

### 3.3. Hai chỉ thị gốc của khách hàng

| Thuộc tính | Lệnh thứ nhất | Lệnh thứ hai |
|---|---|---|
| Mã chỉ thị khách hàng | TX-701 | TX-702 |
| Thời điểm khách xác nhận | 09:00 | 09:05 |
| Tài khoản nguồn | A-001 | A-001 |
| Người thụ hưởng | B | B |
| Tài khoản đích | B-001 | B-002 |
| Số tiền | 12.000.000 | 12.000.000 |
| Bằng chứng xác nhận | Xác nhận riêng lần 1 | Xác nhận riêng lần 2 |
| Ý định | Một lần chuyển đến B-001 | Một lần chuyển độc lập đến B-002 |

Lệnh TX-701 bị timeout ở kênh sau khi ngân hàng X ghi Nợ. Khách hàng gửi lại cùng mã TX-701 để hỏi/tiếp tục lệnh cũ. Ngân hàng X tra cứu được bút toán đã tồn tại và không ghi Nợ lần thứ hai.

Sau đó, khách hàng chủ động xác nhận TX-702 với mã mới. Đây là một lệnh hợp lệ độc lập, dù cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền 12 triệu đồng. Ngân hàng X kiểm tra số dư sau lệnh TX-701 rồi ghi Nợ thêm cho TX-702.

### 3.4. Dữ liệu xử lý tại ngân hàng X và Y

| Mốc | Tham chiếu | Sự kiện | Số tiền | Kết quả |
|---|---|---|---:|---|
| 09:00 | TX-701 / X-9001 | X ghi Nợ A-001 | 12.000.000 | Thành công |
| 09:01 | TX-701 / REQ-02 | Kênh gửi lại cùng chỉ thị do timeout | 12.000.000 | X trả trạng thái lệnh gốc, không ghi Nợ lại |
| 09:05 | TX-702 / X-9002 | X nhận chỉ thị mới, xác thực riêng | 12.000.000 | Chấp nhận |
| 09:05 | TX-702 / X-9002 | X ghi Nợ A-001 | 12.000.000 | Thành công |
| 09:10 | SYS-701 / SET-701 | Lệnh TX-701 được quyết toán sang Y | 12.000.000 | Settlement hoàn tất |
| 09:11 | SYS-702 / SET-702 | Lệnh TX-702 được quyết toán sang Y | 12.000.000 | Settlement hoàn tất |
| 09:12 | SYS-701 | Y xác minh B-001 đã đóng | 12.000.000 | Không thể ghi Có |
| 09:13 | SYS-702 | Y ghi Có B-002 | 12.000.000 | Thành công |
| 09:20 | RT-901 / SYS-701 | Y phát hành chỉ thị hoàn trả TX-701 | 12.000.000 | Chờ settlement hoàn |
| 09:21 | MSG-RT-01 / RT-901 | Y gửi thông báo hoàn trả | 12.000.000 | X tiếp nhận |
| 09:22 | MSG-RT-02 / RT-901 | Y gửi lại cùng thông báo do chưa nhận ACK | 12.000.000 | Bản truyền lặp của RT-901 |
| 10:00 | RSET-901 / RT-901 | Settlement tiền hoàn từ Y về X | 12.000.000 | X nhận tiền một lần |
| 10:05 | REFUND-701 / TX-701 | X ghi Có lại tài khoản A-001 | 12.000.000 | Hoàn tiền thành công |

Hai thông điệp MSG-RT-01 và MSG-RT-02 có mã lần truyền khác nhau nhưng cùng mã hoàn trả nghiệp vụ RT-901, cùng giao dịch gốc TX-701 và cùng số tiền. Đây là một yêu cầu hoàn trả bị truyền lại, không phải hai khoản hoàn trả.

### 3.5. Chứng từ cuối ngày

Các chứng từ trích xuất để đối chiếu:

| Chứng từ | Dữ liệu |
|---|---|
| Sổ phụ A-001 tại X | Hai dòng ghi Nợ 12 triệu; một dòng ghi Có hoàn tiền 12 triệu |
| Sổ theo dõi chuyển tiền tại X | TX-701, TX-702; mỗi lệnh có mã ngân hàng riêng |
| Báo cáo thanh toán đi | SET-701 12 triệu; SET-702 12 triệu |
| Báo cáo đến tại Y | SYS-701 bị từ chối ghi Có; SYS-702 đã ghi Có B-002 |
| Thông báo hoàn trả | RT-901 xuất hiện trong hai lần truyền MSG-RT-01 và MSG-RT-02 |
| Sao kê quyết toán tại X | Một khoản tiền hoàn về 12 triệu, tham chiếu RSET-901 |
| Sổ phụ A-001 sau hoàn tiền | Một dòng ghi Có 12 triệu tham chiếu REFUND-701 |

## 4. Đề bài thực hành

Sử dụng dữ liệu ở mục 3. Không giả định có thêm phí, giao dịch khác hoặc bút toán chưa được nêu.

**Yêu cầu 1 — Nhận diện giao dịch gốc**

- Xác định có bao nhiêu chỉ thị chuyển tiền hợp lệ do A xác nhận.
- Xác định lần gửi lại nào chỉ là retry.
- Giải thích vì sao TX-702 không phải retry của TX-701 dù cùng số tiền và cùng người thụ hưởng.

**Yêu cầu 2 — Đối chiếu chuỗi tham chiếu**

- Nối TX-701 với X-9001, SYS-701, SET-701, RT-901, RSET-901 và REFUND-701.
- Nối TX-702 với X-9002, SYS-702 và bút toán ghi Có B-002.
- Xác định vai trò của MSG-RT-01 và MSG-RT-02.

**Yêu cầu 3 — Tính biến động số dư**

- Tính số dư A-001 sau từng lần ghi Nợ.
- Tính số dư A-001 sau khi nhận tiền hoàn và ghi Có lại.
- Tính số dư cuối của B-002.
- Xác định giao dịch nào làm phát sinh số dư B-001.

**Yêu cầu 4 — Xác định bút toán**

- Liệt kê bút toán tại X khi ghi Nợ TX-701 và TX-702.
- Liệt kê bút toán tại X khi settlement gốc hoàn tất.
- Liệt kê bút toán tại Y khi nhận hai khoản settlement, ghi Có TX-702 và lập khoản phải trả hoàn TX-701.
- Liệt kê bút toán tại Y khi settlement hoàn trả và tại X khi nhận/ghi Có lại cho A.

**Yêu cầu 5 — Kết luận tra soát**

- Kết luận TX-701 đã được hoàn trả đến đâu và TX-702 đã hoàn tất đến đâu.
- Nêu vì sao không được ghi Có A hai lần khi nhận hai thông điệp RT-901.
- Nêu bằng chứng cần có trước khi chuyển TX-701 sang trạng thái hoàn tiền thành công.

**Yêu cầu 6 — Phát hiện sai lệch**

Giả sử một báo cáo đối tác ghi hai dòng hoàn trả 12 triệu cùng mã RT-901, trong khi sao kê settlement chỉ có một khoản 12 triệu. Xác định cách xử lý và bút toán nào không được phép ghi thêm.

## 5. Hướng dẫn tự đối chiếu và lời giải

### 5.1. Kết luận về số lượng chỉ thị

Có hai chỉ thị chuyển tiền hợp lệ:

- TX-701 là lệnh thứ nhất. REQ-02 chỉ là lần gửi lại để tra cứu/tiếp tục cùng lệnh TX-701.
- TX-702 là lệnh thứ hai. Khách hàng xác nhận riêng, có mã chỉ thị mới, tài khoản đích B-002 và bằng chứng xác thực riêng.

Do đó, tài khoản A-001 phải bị ghi Nợ hai lần, tổng cộng 24.000.000 VND. Không được ghi Nợ lần thứ ba do retry TX-701.

Điểm quyết định không phải là số tiền hay tên người nhận giống nhau. Phải dựa trên mã chỉ thị gốc, xác nhận của khách hàng, tài khoản đích và hồ sơ độc lập. Nếu hai chỉ thị riêng được khách xác nhận và đều hợp lệ, chúng là hai giao dịch riêng.

### 5.2. Đối chiếu chuỗi TX-701

| Mắt xích | Giá trị cần khớp | Kết luận |
|---|---|---|
| Chỉ thị khách hàng | TX-701, 12.000.000, A-001 → B-001 | Lệnh gốc hợp lệ |
| Giao dịch ngân hàng X | X-9001, ghi Nợ một lần | Đã ghi Nợ |
| Lần truyền lại | REQ-02 tham chiếu TX-701 | Retry; không có bút toán Nợ thứ hai |
| Thông điệp thanh toán | SYS-701 | Cùng lệnh gốc |
| Settlement đi | SET-701, 12.000.000 | X đã chuyển tiền sang Y |
| Kết quả tại Y | B-001 đã đóng | Không thể ghi Có người thụ hưởng |
| Chỉ thị hoàn trả | RT-901, gắn SYS-701, 12.000.000 | Một nghĩa vụ hoàn trả |
| Thông điệp hoàn | MSG-RT-01 và MSG-RT-02 | Hai lần truyền của cùng RT-901 |
| Settlement hoàn | RSET-901, 12.000.000 | X nhận tiền hoàn một lần |
| Hoàn tiền khách hàng | REFUND-701, ghi Có A-001 12.000.000 | Hoàn tất nghĩa vụ với khách hàng |

TX-701 đã được hoàn trả về X và ghi Có lại cho A theo dữ liệu đề bài. Việc Y phát hành thông báo hoàn trả chưa đủ để kết luận khách đã được hoàn tiền; bằng chứng quyết định là settlement hoàn về và bút toán ghi Có REFUND-701.

### 5.3. Đối chiếu chuỗi TX-702

| Mắt xích | Giá trị cần khớp | Kết luận |
|---|---|---|
| Chỉ thị khách hàng | TX-702, 12.000.000, A-001 → B-002 | Lệnh độc lập |
| Giao dịch ngân hàng X | X-9002, ghi Nợ một lần | Đã ghi Nợ |
| Thông điệp thanh toán | SYS-702 | Đã gửi |
| Settlement đi | SET-702, 12.000.000 | Đã quyết toán |
| Kết quả tại Y | Ghi Có B-002 12.000.000 | Thành công |

TX-702 không liên quan đến RT-901. Không dùng khoản hoàn TX-701 để bù hoặc thay thế trạng thái TX-702.

### 5.4. Tính số dư khách hàng A

| Sự kiện | Biến động | Số dư A-001 |
|---|---:|---:|
| Số dư đầu kỳ | — | 40.000.000 |
| Ghi Nợ TX-701 | -12.000.000 | 28.000.000 |
| Retry TX-701 | 0 | 28.000.000 |
| Ghi Nợ TX-702 | -12.000.000 | 16.000.000 |
| Settlement gốc | 0 đối với sổ phụ A | 16.000.000 |
| Nhận thông báo RT-901 lần đầu | 0 | 16.000.000 |
| Nhận thông báo RT-901 lần hai | 0 | 16.000.000 |
| Nhận settlement hoàn RSET-901 | Chưa ghi Có khách hàng | 16.000.000 |
| Ghi Có hoàn tiền REFUND-701 | +12.000.000 | 28.000.000 |

Số dư cuối của A-001 là **28.000.000 VND**. Tài khoản A giảm ròng 12 triệu đồng vì TX-702 thành công; TX-701 đã được hoàn lại.

Nếu ngân hàng X ghi Có A ngay khi nhận thông báo RT-901, số dư có thể tăng trước khi tiền hoàn thực sự về. Nếu sau đó settlement hoàn không xảy ra hoặc bị từ chối, ngân hàng có thể ghi Có khách hàng trong khi chưa thu hồi được tiền. Trong tình huống này, chính sách đã quy định chỉ ghi Có khách hàng sau khi nhận settlement hoàn.

### 5.5. Số dư người thụ hưởng

- B-001 đã đóng: không phát sinh bút toán ghi Có; số dư vẫn bằng 0.
- B-002: số dư đầu kỳ 3.000.000 VND, được ghi Có 12.000.000 VND từ TX-702, nên số dư cuối kỳ là 15.000.000 VND.

Không được ghi Có B-001 chỉ để khớp với settlement gốc. Tiền của TX-701 được ghi nhận ở khoản chờ/hoàn trả tại Y và chuyển ngược về X.

## 6. Bút toán minh họa tại ngân hàng chuyển X

Các bút toán dưới đây giả định không có phí và ngân hàng X ghi Nợ khách hàng trước khi settlement. Tên tài khoản kế toán thực tế phụ thuộc hệ thống tài khoản của ngân hàng.

### 6.1. Ghi Nợ hai chỉ thị gốc

TX-701:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 12.000.000 | |
| Phải trả chuyển tiền/chờ quyết toán | | 12.000.000 |

TX-702:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 12.000.000 | |
| Phải trả chuyển tiền/chờ quyết toán | | 12.000.000 |

Sau hai bút toán, số dư A-001 còn 16.000.000 VND. Retry TX-701 không phát sinh bút toán mới.

### 6.2. Settlement hai giao dịch gốc

SET-701:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả chuyển tiền/chờ quyết toán - TX-701 | 12.000.000 | |
| Tiền gửi thanh toán tại ngân hàng quyết toán | | 12.000.000 |

SET-702:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả chuyển tiền/chờ quyết toán - TX-702 | 12.000.000 | |
| Tiền gửi thanh toán tại ngân hàng quyết toán | | 12.000.000 |

Hai khoản phải trả được tất toán theo hai tham chiếu settlement riêng. Việc TX-701 sau đó bị hoàn không làm thay đổi sự kiện settlement gốc đã xảy ra; nó tạo một chuỗi hoàn trả mới.

### 6.3. Nhận settlement hoàn trả

Khi X nhận tiền hoàn 12.000.000 VND theo RSET-901:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán tại ngân hàng quyết toán | 12.000.000 | |
| Phải trả tiền hoàn chuyển tiền/chờ ghi Có khách hàng | | 12.000.000 |

Thông báo RT-901 không tự tạo bút toán tiền nhận. Bút toán này chỉ được ghi nhận khi tiền hoàn thực sự được xác nhận trong settlement hoặc theo căn cứ ghi nhận khác được hợp đồng/chính sách cho phép.

### 6.4. Ghi Có lại khách hàng A

Khi đủ điều kiện và ghi Có REFUND-701:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả tiền hoàn chuyển tiền/chờ ghi Có khách hàng | 12.000.000 | |
| Tiền gửi khách hàng A-001 | | 12.000.000 |

Khoản phải trả tiền hoàn giảm về 0. Số dư A-001 tăng từ 16 triệu lên 28 triệu đồng.

### 6.5. Bút toán sai không được tạo

Không được ghi thêm một bút toán Nợ settlement/Có phải trả tiền hoàn 12 triệu lần thứ hai chỉ vì nhận MSG-RT-02. Nếu làm vậy, ngân hàng X sẽ ghi nhận khoản phải trả hoàn 24 triệu trong khi chỉ nhận 12 triệu settlement.

Không được ghi Có A-001 lần thứ hai. Một khoản hoàn trả nghiệp vụ RT-901 và một settlement RSET-901 chỉ hỗ trợ một lần hoàn tiền khách hàng 12 triệu trong tình huống này.

## 7. Bút toán minh họa tại ngân hàng nhận Y

### 7.1. Nhận hai khoản settlement gốc

SET-701 và SET-702 đều được quyết toán sang Y, mỗi khoản 12.000.000 VND.

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán tại ngân hàng quyết toán | 24.000.000 | |
| Phải trả chuyển tiền đến/chờ phân phối | | 24.000.000 |

Tài khoản chờ phân phối cần được theo dõi chi tiết theo từng mã SYS-701 và SYS-702, không chỉ theo tổng số 24 triệu.

### 7.2. Ghi Có lệnh TX-702

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả chuyển tiền đến/chờ phân phối - SYS-702 | 12.000.000 | |
| Tiền gửi khách hàng B-002 | | 12.000.000 |

B-002 tăng từ 3 triệu lên 15 triệu đồng.

### 7.3. Từ chối ghi Có và lập khoản phải trả hoàn TX-701

Y xác minh B-001 đã đóng. Không ghi Có vào tài khoản này. Thay vào đó, chuyển khoản tiền đến của SYS-701 sang khoản phải trả hoàn:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả chuyển tiền đến/chờ phân phối - SYS-701 | 12.000.000 | |
| Phải trả hoàn chuyển tiền cho ngân hàng X - RT-901 | | 12.000.000 |

Khoản phải trả tiền đến/chờ phân phối được tất toán cho cả hai lệnh: TX-702 đã ghi Có B-002; TX-701 được chuyển sang nghĩa vụ hoàn trả.

### 7.4. Settlement khoản hoàn trả

Khi Y thực hiện settlement hoàn 12.000.000 VND:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả hoàn chuyển tiền cho ngân hàng X - RT-901 | 12.000.000 | |
| Tiền gửi thanh toán tại ngân hàng quyết toán | | 12.000.000 |

Khoản phải trả hoàn RT-901 được tất toán một lần. MSG-RT-02 chỉ là lần truyền lại thông báo, không tạo thêm nghĩa vụ phải trả.

## 8. Đối chiếu các tổng số

### 8.1. Tổng theo khách hàng A tại X

| Chỉ tiêu | Số tiền (VND) |
|---|---:|
| Số dư đầu kỳ | 40.000.000 |
| Tổng ghi Nợ theo chỉ thị độc lập | 24.000.000 |
| Ghi Nợ do retry | 0 |
| Tổng tiền hoàn thực nhận | 12.000.000 |
| Tổng ghi Có hoàn tiền cho A | 12.000.000 |
| Số dư cuối kỳ | 28.000.000 |

### 8.2. Tổng xử lý tại ngân hàng Y

| Chỉ tiêu | Số tiền (VND) |
|---|---:|
| Tổng settlement nhận từ X | 24.000.000 |
| Ghi Có người thụ hưởng B-002 | 12.000.000 |
| Chuyển sang khoản phải trả hoàn TX-701 | 12.000.000 |
| Tổng settlement hoàn về X | 12.000.000 |
| Khoản phải trả tiền đến/chờ phân phối cuối kỳ của hai lệnh | 0 |
| Khoản phải trả hoàn RT-901 cuối kỳ | 0 |

### 8.3. Kiểm tra bảo toàn giá trị

Trong tình huống không phí:

- X chuyển tổng cộng 24 triệu sang Y.
- Y giữ lại 12 triệu để ghi Có cho B-002.
- Y trả lại 12 triệu của TX-701 cho X.
- X hoàn 12 triệu cho A.

Giá trị ròng cuối cùng:

- A giảm ròng 12 triệu do TX-702.
- B-002 tăng 12 triệu.
- B-001 không thay đổi.
- Không còn khoản phải trả hoàn hoặc khoản tiền chờ phân phối cho hai giao dịch.

Không cộng thông báo hoàn trả hai lần vào tổng tiền hoàn. Chỉ tính một khoản settlement hoàn thực tế.

## 9. Xử lý sai lệch trong chuỗi hoàn trả

### 9.1. Hai thông điệp, một mã hoàn trả, một settlement

Đây là tình huống trong bài. Hai message ID khác nhau nhưng cùng RT-901, cùng giao dịch gốc TX-701, cùng số tiền và cùng lý do. Sao kê chỉ có một khoản settlement RSET-901.

Xử lý:

- Lưu cả hai lần nhận thông điệp để có dấu vết truyền tin.
- Liên kết cả hai về một hồ sơ hoàn trả RT-901.
- Chỉ ghi nhận một khoản phải trả hoàn và một settlement hoàn.
- Chỉ ghi Có A-001 một lần.

### 9.2. Hai mã hoàn trả khác nhau cho cùng giao dịch gốc

Nếu Y gửi RT-901 và RT-902 cùng tham chiếu TX-701, không tự động kết luận đây là hai khoản hoàn hợp lệ hoặc một khoản trùng. Cần kiểm tra:

- Hệ thống thanh toán có cho phép hoàn một phần nhiều lần không.
- Số tiền của từng chỉ thị hoàn.
- Tổng số tiền đã hoàn và đang chờ hoàn.
- Mỗi mã hoàn có một settlement thực tế riêng hay không.
- Mã lý do, trạng thái và xác nhận của đối tác.

Nếu hệ thống cho phép hoàn một phần, tổng lũy kế không được vượt quá số tiền gốc có thể hoàn sau khi trừ các khoản đã hoàn/điều chỉnh hợp lệ. Nếu hai mã đều yêu cầu hoàn toàn bộ 12 triệu cho cùng TX-701, phải đưa vào ngoại lệ trước khi ghi nhận khoản hoàn thứ hai.

### 9.3. Một mã hoàn trả nhưng hai khoản settlement

Nếu sao kê có hai khoản tiền về cùng tham chiếu RT-901, ngân hàng phải kiểm tra xem đó là hai lần thanh toán thực tế hay một khoản bị phản ánh lặp trong báo cáo. Không chỉ dựa trên hai dòng báo cáo; đối chiếu sao kê tài khoản quyết toán, ngày giá trị, số tiền, mã settlement và số dư thực tế.

Nếu thực sự nhận hai khoản 12 triệu cho một nghĩa vụ hoàn 12 triệu, khoản vượt phải được ghi nhận là tiền nhận thừa/chờ xử lý theo chính sách kế toán và tra soát với ngân hàng Y. Không ghi Có khách hàng lần hai nếu khách chỉ có quyền nhận lại 12 triệu.

### 9.4. Có thông báo hoàn nhưng chưa có tiền hoàn

Khi X nhận RT-901 nhưng chưa có RSET-901 hoặc sao kê xác nhận tiền về:

- Cập nhật trạng thái là đã nhận chỉ thị hoàn, đang chờ settlement.
- Không ghi Có tiền gửi thanh toán hoặc tiền gửi khách hàng chỉ dựa trên thông báo.
- Theo dõi khoản hoàn phải nhận/ngoại bảng theo quy định kế toán và hợp đồng.
- Tra soát khi quá thời hạn đối tác cam kết.

### 9.5. Tiền hoàn về nhưng chưa ghi Có khách hàng

Khi X đã nhận RSET-901 nhưng chưa ghi Có A:

- Ghi nhận tiền đã về và khoản phải trả hoàn khách hàng.
- Kiểm tra tài khoản A còn hoạt động và có thể nhận ghi Có không.
- Nếu tài khoản A đã đóng hoặc bị cấm ghi Có, xử lý theo căn cứ và quy trình trả tiền hợp lệ.
- Theo dõi tuổi khoản phải trả; không chuyển thành thu nhập chỉ vì chưa phân phối.

### 9.6. Đã hoàn khách hàng nhưng đối tác báo giao dịch gốc thành công

Nếu X đã ghi Có A theo hoàn trả nhưng sau đó nhận thông báo TX-701 đã được ghi Có cho B, đây là sai lệch nghiêm trọng giữa trạng thái hoàn và trạng thái gốc. Ngân hàng phải:

- Khóa xử lý tự động tiếp theo cho TX-701 và RT-901.
- Đối chiếu settlement gốc, settlement hoàn, sổ phụ Y và tài khoản người nhận.
- Xác định có phải Y đã ghi Có B sau khi đã phát hành hoàn trả hay không.
- Không tự ghi Nợ lại A khi chưa có căn cứ hợp đồng/pháp lý và phê duyệt.
- Ghi nhận khoản phải thu/thu hồi hoặc tổn thất theo kết luận và chính sách được duyệt.

## 10. Phân biệt retry và các giao dịch độc lập trong chuỗi

| Trường hợp | Dấu hiệu nhận diện | Cách xử lý |
|---|---|---|
| Khách gửi lại TX-701 | Cùng mã chỉ thị TX-701, cùng dữ liệu gốc | Một lần ghi Nợ; trả trạng thái lệnh gốc |
| Khách xác nhận TX-702 | Mã chỉ thị mới, xác nhận riêng, hồ sơ riêng | Một lệnh mới; kiểm tra số dư và ghi Nợ riêng |
| Y gửi lại thông điệp RT-901 | Cùng mã hoàn trả RT-901, khác message ID | Một nghĩa vụ hoàn; không ghi nhận hai lần |
| Y phát hành RT-902 cho một khoản hoàn một phần | Mã hoàn mới, cùng giao dịch gốc | Chỉ chấp nhận nếu quy tắc cho phép và tổng hoàn không vượt số tiền còn được hoàn |
| Y phát hành hoàn trả cho TX-702 | Mã gốc khác, có căn cứ từ chối/hoàn riêng | Đối chiếu như một chuỗi hoàn trả khác |

Không dùng mã khách hàng, mã message hay số tiền đơn lẻ làm tiêu chí duy nhất. Phải đối chiếu mã nghiệp vụ, nội dung bất biến, quan hệ với giao dịch gốc và bằng chứng settlement.

## 11. Hồ sơ tra soát và thẩm quyền xử lý

Một hồ sơ tra soát đủ để kết luận cần lưu:

- Mã chỉ thị khách hàng và bằng chứng xác nhận.
- Mã giao dịch ngân hàng chuyển và mã bút toán ghi Nợ.
- Tài khoản nguồn, tài khoản đích, số tiền và đồng tiền.
- Mã end-to-end, mã clearing và mã settlement gốc.
- Kết quả ngân hàng nhận, mã từ chối và lý do không ghi Có.
- Mã hoàn trả nghiệp vụ, các lần truyền và trạng thái ACK.
- Sao kê/tài liệu chứng minh settlement hoàn về.
- Bút toán nhận tiền hoàn và bút toán ghi Có lại khách hàng.
- Số dư trước/sau, thời điểm, người lập, người duyệt và kết luận tra soát.

Các hành động cần xác định thẩm quyền:

| Hành động | Kiểm soát nghiệp vụ |
|---|---|
| Xác nhận một thông điệp là retry | Đối chiếu mã gốc, mã hoàn và dữ liệu bất biến |
| Chuyển lệnh sang chờ tra soát | Ghi rõ lý do, người phụ trách và hạn xử lý |
| Ghi nhận tiền hoàn đã nhận | Căn cứ settlement/sao kê và mã tham chiếu |
| Ghi Có lại khách hàng | Kiểm tra quyền nhận, nguồn tiền hoàn và tránh hoàn trùng |
| Xử lý tiền nhận thừa | Phê duyệt theo quy định kế toán và quy trình tra soát |
| Điều chỉnh bút toán sai | Có chứng từ, người lập/duyệt và liên kết giao dịch gốc |
| Thu hồi tiền đã hoàn nhầm | Có căn cứ hợp đồng/pháp lý, phê duyệt và hồ sơ riêng |

Không để một người vừa xác nhận sai lệch, tự phê duyệt điều chỉnh và tự đóng hồ sơ nếu chính sách yêu cầu phân tách nhiệm vụ.

## 12. Tải cao, thời gian xử lý và đối soát cuối ngày

Trong thời điểm nhiều giao dịch bị timeout hoặc đối tác gửi lại batch thông điệp, một mã hoàn trả có thể xuất hiện nhiều lần. Ngân hàng phải giữ được trạng thái và số dư chính xác dù số lần truyền tăng.

Các chỉ tiêu nghiệp vụ cần theo dõi:

- Số lượng và giá trị giao dịch đã ghi Nợ nhưng chưa có kết quả cuối.
- Số thông điệp hoàn trả đã nhận, số mã hoàn trả nghiệp vụ duy nhất và số lần truyền lặp.
- Tổng số tiền hoàn đã được chỉ thị, đã settlement và đã ghi Có lại khách hàng.
- Số giao dịch có settlement hoàn nhưng chưa phân phối lại cho khách.
- Tuổi khoản phải trả/phải thu và thời gian tra soát theo từng đối tác.
- SLA p95/p99 cho tra cứu trạng thái, đối chiếu mã gốc và trả kết quả cho kênh.
- Thời gian xử lý ngoại lệ khi số tiền, mã tham chiếu hoặc sao kê không khớp.

Ví dụ SLA tham chiếu có thể đặt p95 dưới 2 giây cho truy vấn trạng thái nội bộ đã có dữ liệu và p99 dưới 5 giây cho việc tiếp nhận/ghi nhận thông điệp hoàn. Đây chỉ là mục tiêu giả định để thiết kế cam kết; thời gian settlement và phản hồi ngân hàng đối tác phụ thuộc tuyến thanh toán và lịch vận hành.

Khi tải cao:

- Nhiều lần truyền cùng mã gốc không tạo nhiều bút toán ghi Nợ.
- Nhiều lần truyền cùng mã hoàn không tạo nhiều khoản phải trả hoàn.
- Hai giao dịch gốc độc lập không bị gộp chỉ vì cùng số tiền và người nhận.
- Hai mã hoàn khác nhau phải được kiểm tra tổng số tiền hoàn còn được phép.
- Không ghi Có khách hàng trước khi có bằng chứng tiền hoàn về, trừ mô hình ứng trước được phê duyệt rõ.
- Giao dịch chưa rõ kết quả phải được giữ trong danh sách tra soát và đối chiếu theo mã gốc.

## 13. Bảng đối chiếu cuối ngày

Đối với mỗi giao dịch gốc, lập một dòng tổng hợp theo cấu trúc:

| Trường | Nội dung cần đối chiếu |
|---|---|
| Mã chỉ thị khách hàng | TX-701 hoặc TX-702 |
| Mã giao dịch ngân hàng | X-9001 hoặc X-9002 |
| Mã thanh toán/clearing | SYS-701 hoặc SYS-702 |
| Mã settlement gốc | SET-701 hoặc SET-702 |
| Số tiền gốc | 12.000.000 VND |
| Trạng thái ngân hàng nhận | Bị từ chối ghi Có hoặc đã ghi Có |
| Mã hoàn trả | RT-901 nếu có |
| Số lần truyền thông điệp hoàn | 2 cho RT-901 |
| Số tiền hoàn được chỉ thị | 12.000.000 VND |
| Mã settlement hoàn | RSET-901 |
| Số tiền hoàn thực nhận | 12.000.000 VND |
| Mã bút toán hoàn khách hàng | REFUND-701 |
| Số tiền ghi Có lại khách | 12.000.000 VND |
| Trạng thái cuối | Đã hoàn khách hoặc đã ghi Có người nhận |
| Chênh lệch | 0 VND trong tình huống chuẩn |

Các tổng phải khớp:

1. Tổng ghi Nợ theo các chỉ thị khách hàng độc lập.
2. Tổng settlement gốc đi.
3. Tổng ghi Có cho người thụ hưởng tại ngân hàng nhận.
4. Tổng chỉ thị hoàn trả theo mã hoàn nghiệp vụ duy nhất.
5. Tổng settlement hoàn thực nhận.
6. Tổng ghi Có lại cho khách hàng.
7. Số dư các tài khoản phải trả/phải thu và tài khoản chờ xử lý.

Nếu một tổng không khớp, giữ lại hồ sơ ở trạng thái ngoại lệ. Không tự tạo bút toán để ép tổng khớp khi chưa xác định nguồn chênh lệch.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| INV-01 | Nhận chỉ thị gốc hợp lệ TX-701 | Tạo một hồ sơ gốc và một mã giao dịch nội bộ |
| INV-02 | Kênh gửi lại cùng TX-701 sau timeout | Tra cứu lệnh gốc; không ghi Nợ lần hai |
| INV-03 | Khách xác nhận TX-702 bằng mã mới | Tạo hồ sơ độc lập và kiểm tra số dư riêng |
| INV-04 | TX-701 và TX-702 cùng số tiền/người nhận | Không gộp hai lệnh vì mỗi lệnh có xác nhận riêng |
| INV-05 | Hai lệnh gốc được ghi Nợ | A-001 giảm tổng cộng 24.000.000 VND |
| INV-06 | Retry TX-701 được nhận sau hai lệnh | Số dư A-001 không thay đổi |
| REF-01 | TX-701 settlement thành công nhưng B-001 đã đóng | Không ghi Có B-001; chuyển xử lý từ chối/hoàn trả |
| REF-02 | TX-702 có tài khoản B-002 hợp lệ | Ghi Có B-002 đúng 12.000.000 VND |
| REF-03 | Y phát hành RT-901 cho TX-701 | Lưu quan hệ RT-901 → SYS-701 → TX-701 |
| REF-04 | Y gửi lại RT-901 bằng message ID khác | Hai lần truyền liên kết một mã hoàn; không tạo nghĩa vụ hoàn thứ hai |
| REF-05 | RT-901 chưa có settlement hoàn | Chưa ghi Có lại khách hàng theo giả định bài |
| REF-06 | RSET-901 xác nhận hoàn 12 triệu về X | Ghi nhận tiền hoàn nhận một lần |
| REF-07 | X ghi Có REFUND-701 cho A | A-001 tăng đúng 12.000.000 VND một lần |
| REF-08 | Nhận lại MSG-RT-02 sau khi đã xử lý MSG-RT-01 | Không ghi nhận thêm khoản phải trả hoặc bút toán hoàn |
| REF-09 | Hai mã hoàn khác nhau cùng tham chiếu TX-701 | Kiểm tra quy tắc hoàn một phần và tổng lũy kế trước khi ghi nhận |
| REF-10 | Hai settlement hoàn cùng tham chiếu một nghĩa vụ hoàn 12 triệu | Phát hiện tiền nhận thừa; không ghi Có khách hàng vượt quyền |
| LED-01 | Ghi Nợ TX-701 | Nợ tiền gửi A/Có phải trả chuyển tiền 12 triệu |
| LED-02 | Ghi Nợ TX-702 | Tạo cặp bút toán riêng 12 triệu |
| LED-03 | Settlement gốc SET-701 và SET-702 | Tất toán hai khoản phải trả theo hai mã settlement |
| LED-04 | Y nhận settlement gốc 24 triệu | Ghi nhận khoản tiền đến chờ phân phối 24 triệu, chi tiết theo hai lệnh |
| LED-05 | Y ghi Có TX-702 | Nợ khoản chờ phân phối/Có tiền gửi B-002 12 triệu |
| LED-06 | Y chuyển TX-701 sang hoàn trả | Nợ khoản chờ phân phối/Có phải trả hoàn RT-901 12 triệu |
| LED-07 | Y settlement hoàn RSET-901 | Tất toán khoản phải trả hoàn đúng một lần |
| LED-08 | X nhận settlement hoàn | Nợ tiền thanh toán/Có phải trả hoàn khách hàng 12 triệu |
| LED-09 | X ghi Có lại A | Nợ phải trả hoàn/Có tiền gửi A-001 12 triệu |
| BAL-01 | Kết thúc tình huống chuẩn | A-001 có số dư 28 triệu; B-002 có số dư 15 triệu; B-001 không đổi |
| BAL-02 | Hai thông điệp RT-901 nhưng một settlement hoàn | Tổng tiền hoàn nhận và ghi Có A vẫn là 12 triệu |
| REC-01 | Đối chiếu mã gốc với mã clearing/settlement | Có thể truy ngược từng mắt xích bằng tham chiếu |
| REC-02 | Báo cáo đối tác có hai dòng RT-901 | Phân biệt số lần truyền với số nghĩa vụ hoàn |
| REC-03 | Sao kê chỉ có một RSET-901 | Chỉ ghi nhận một khoản tiền hoàn 12 triệu |
| REC-04 | Thiếu settlement hoàn nhưng có thông báo hoàn | Giữ chờ; không ghi Có khách hàng theo giả định bài |
| REC-05 | Settlement hoàn đã về nhưng chưa ghi Có khách | Theo dõi khoản phải trả hoàn và tuổi khoản |
| REC-06 | Trạng thái đối tác mâu thuẫn với sổ phụ | Chuyển tra soát; không tự sửa trạng thái hoặc ghi thêm |
| PERF-01 | Nhiều thông điệp cùng mã hoàn đến đồng thời | Chỉ một nghĩa vụ hoàn và một tác động tài chính |
| PERF-02 | Hai giao dịch gốc độc lập cùng số tiền | Xử lý riêng, không gộp và không bỏ sót ghi Nợ |
| PERF-03 | Tải cao làm chậm phản hồi | Đạt SLA p95/p99 đã thống nhất; không mất hoặc nhân đôi bút toán |
| PERF-04 | Hồ sơ chờ vượt thời hạn tra soát | Đưa vào hàng đợi có người phụ trách và thời hạn xử lý |

## 15. Kết luận mẫu cho hồ sơ tình huống

TX-701 và TX-702 là hai chỉ thị chuyển tiền độc lập, mỗi lệnh 12.000.000 VND, được khách hàng xác nhận riêng. TX-701 được gửi lại qua REQ-02 nhưng chỉ phát sinh một lần ghi Nợ. TX-702 là lệnh mới và phát sinh lần ghi Nợ thứ hai. Tổng ghi Nợ ban đầu của A-001 là 24.000.000 VND.

Ngân hàng Y đã ghi Có 12.000.000 VND cho B-002 theo TX-702. TX-701 không thể ghi Có do B-001 đã đóng; Y phát hành một chỉ thị hoàn trả RT-901 trị giá 12.000.000 VND. Hai thông điệp MSG-RT-01 và MSG-RT-02 là hai lần truyền của cùng RT-901, không phải hai nghĩa vụ hoàn trả.

Y đã settlement hoàn 12.000.000 VND theo RSET-901. X xác nhận tiền hoàn về và ghi Có lại A-001 một lần theo REFUND-701. Số dư cuối A-001 là 28.000.000 VND; B-002 là 15.000.000 VND; B-001 không phát sinh ghi Có. Không còn khoản phải trả hoàn RT-901 hoặc khoản chờ phân phối của hai lệnh trong tình huống chuẩn.

Kết luận chỉ được đóng khi mã chỉ thị, mã clearing/settlement, mã hoàn trả, sao kê tiền hoàn, bút toán hoàn khách hàng và số dư cuối đã khớp. Nếu thiếu settlement hoàn hoặc bút toán ghi Có khách hàng, trạng thái phải phản ánh đúng mắt xích còn thiếu và hồ sơ tiếp tục được tra soát.

## 16. Những điểm cần nhớ

- Đối chiếu theo chuỗi tham chiếu từ chỉ thị gốc đến settlement hoàn và bút toán ghi Có lại khách hàng.
- Một mã hoàn trả có thể được truyền qua nhiều message ID; các lần truyền lặp không tạo nhiều khoản hoàn.
- Hai chỉ thị gốc riêng được khách hàng xác nhận là hai giao dịch độc lập dù cùng số tiền và người nhận.
- Mã hoàn trả khác nhau cho cùng giao dịch gốc cần được kiểm tra theo quy tắc hoàn toàn phần/hoàn một phần và số tiền lũy kế.
- Thông báo hoàn trả chưa chứng minh tiền đã về; settlement hoàn và bút toán ghi Có khách hàng là các mốc riêng.
- Không ghi Có khách hàng hai lần, không hoàn vượt số tiền có quyền hoàn và không dùng bút toán để ép khớp báo cáo.
- Khi tải cao hoặc trạng thái mâu thuẫn, giữ mã gốc, đối chiếu sổ phụ hai ngân hàng, clearing, settlement và hồ sơ hoàn trả trước khi điều chỉnh.
