# Nghiệm thu thời gian phản hồi và tính đúng của số dư trong giờ cao điểm

Giờ cao điểm của ngân hàng làm nhiều lệnh chuyển tiền cùng lúc kiểm tra và sử dụng một tài khoản nguồn. Nghiệm thu phải chứng minh hai điều cùng lúc: khách hàng nhận được phản hồi trong ngưỡng đã cam kết và mọi giao dịch được ghi nhận đúng vào số dư, hạn mức, hold và sổ kế toán.

**Phản hồi nhanh nhưng ghi Nợ trùng, giữ tiền trùng hoặc cho phép vượt số dư là không đạt.** Ngược lại, số dư đúng nhưng phản hồi quá chậm cũng không đạt SLA dịch vụ. Khi kênh timeout, trạng thái tài chính có thể đã thay đổi; hệ thống phải tra cứu cùng Payment ID và giữ nguyên tính duy nhất của giao dịch kinh tế.

Case study này mô phỏng một tài khoản doanh nghiệp có nhiều lệnh chuyển tiền trong cùng khoảng thời gian, gồm retry của một lệnh, hai lệnh hợp lệ có cùng người nhận và số tiền, một lệnh vượt hạn mức mỗi giao dịch, một lệnh vượt hạn mức ngày và một lệnh pending có hold. Người học dùng dữ liệu để nghiệm thu P95/P99, tính lại ledger/available, xác minh hạn mức, đối chiếu bút toán và phân loại các giao dịch chưa rõ kết quả. Các ngưỡng trong bài là giả định nghiệm thu của case, không phải SLA chung cho mọi ngân hàng.

## 1. Phạm vi và mục tiêu nghiệm thu

Bài chỉ xét nghiệp vụ chuyển tiền từ tài khoản thanh toán doanh nghiệp trong giờ cao điểm. Các điểm phải kiểm chứng:

- Lệnh đã được phê duyệt mới được tính vào SLA xử lý của ngân hàng.
- Phản hồi tiếp nhận, kết quả xử lý cuối, ghi sổ và settlement là các mốc khác nhau.
- Mỗi Payment ID chỉ tạo một tác động tài chính, kể cả khi có nhiều Message ID do retry.
- Hai Payment ID riêng, có phê duyệt riêng, vẫn là hai lệnh hợp lệ dù cùng số tiền và người nhận.
- Hold làm giảm available nhưng chưa làm giảm ledger.
- Khi hold chuyển thành debit posted, available không bị trừ lần hai.
- Các lệnh đồng thời phải được kiểm tra số dư và hạn mức trên cùng một thứ tự chấp nhận có thể kiểm chứng.
- Lệnh bị từ chối không tạo debit/hold và không tiêu thụ hạn mức theo quy tắc case.
- Timeout không tự chứng minh giao dịch thất bại; giao dịch chưa rõ kết quả phải có trạng thái và owner.
- SLA phải được đánh giá bằng P95/P99; không chỉ dùng thời gian trung bình.

### 1.1. Những mốc thời gian phải tách biệt

| Mốc | Ý nghĩa nghiệp vụ | Cách nghiệm thu |
|---|---|---|
| Instruction approved | Lệnh đã đủ phê duyệt của khách hàng. | Chỉ lệnh đủ quyền mới được gửi xử lý. |
| Bank received | Ngân hàng nhận được yêu cầu hợp lệ. | Ghi nhận thời điểm bắt đầu SLA theo hợp đồng. |
| Acknowledgement | Ngân hàng trả accepted, rejected hoặc processing. | Đo thời gian phản hồi đầu tiên. |
| Hold/reservation | Tiền được giữ và hạn mức được đặt chỗ. | Available và limit remaining phải thay đổi đúng. |
| Debit posted | Ledger tài khoản nguồn bị ghi Nợ. | Có booking reference và một debit cho Payment ID. |
| Settlement | Nghĩa vụ thanh toán giữa các bên hoàn tất theo kênh. | Đối chiếu clearing/settlement reference. |
| Final notification | Khách nhận trạng thái cuối hoặc cập nhật mới. | Nội dung phản ánh đúng bằng chứng tại thời điểm gửi. |

Không dùng thời gian settlement để thay cho SLA phản hồi đồng bộ. Một giao dịch liên ngân hàng có thể được accepted trong vài giây nhưng settlement hoàn tất sau đó theo lịch của hệ thống thanh toán.

### 1.2. Ngưỡng SLA của case

SLA được tính từ thời điểm ngân hàng nhận lệnh đã đủ phê duyệt đến khi trả phản hồi hợp lệ. Phản hồi hợp lệ gồm accepted, rejected hoặc processing có mã tham chiếu.

| Chỉ tiêu | P95 mục tiêu | P99 mục tiêu | Ghi chú |
|---|---:|---:|---|
| Acknowledgement chuyển tiền | ≤ 3 giây | ≤ 5 giây | Không yêu cầu phải settlement trong khoảng này. |
| Truy vấn số dư | ≤ 1 giây | ≤ 2 giây | Kết quả phải có snapshot/version và thời điểm dữ liệu. |
| Truy vấn trạng thái Payment ID | ≤ 2 giây | ≤ 4 giây | Trả trạng thái mới nhất có bằng chứng. |
| Ghi sổ chuyển nội bộ | ≤ 5 giây | ≤ 10 giây | Tính từ accepted đến debit/credit posting hoàn tất. |

Các quy tắc bổ sung:

- Một request chưa nhận được phản hồi sau 5 giây được ghi nhận là request vượt ngưỡng thời gian 5 giây; đưa request đó vào mẫu tính P99 và tỷ lệ quá SLA. Timeout ở kênh không tự kết luận trạng thái tài chính; phải tra cứu Payment ID.
- Nếu chưa có kết quả cuối, có thể trả PROCESSING/UNKNOWN trong SLA acknowledgement.
- Chuyển tiền liên ngân hàng không bị đánh giá là chậm settlement chỉ vì vượt 5 giây; settlement theo SLA riêng của rail/đối tác.
- P95/P99 được tính trên toàn bộ mẫu trong cửa sổ kiểm thử đã thống nhất, gồm cả phản hồi accepted, rejected và processing.
- Không loại request timeout, rejected hoặc request chậm khỏi mẫu để làm đẹp kết quả.

## 2. Bối cảnh kiểm thử giờ cao điểm

Ngân hàng Sao Việt kiểm thử dịch vụ chuyển tiền doanh nghiệp vào ngày 15/12/2026, trong cửa sổ 10:00–10:15 ICT.

| Thuộc tính kiểm thử | Giá trị |
|---|---|
| Tổng yêu cầu chuyển tiền | 18.000 request trong 15 phút |
| Tốc độ trung bình toàn cửa sổ | 20 request/giây |
| Burst cao nhất | 120 request/giây trong 60 giây |
| Kênh | Corporate Internet Banking/API |
| Loại giao dịch | Chuyển tiền liên ngân hàng VND |
| Đơn vị đo SLA | Từ bank received đến phản hồi đầu tiên |
| Cửa sổ đối chiếu số dư | Snapshot 10:10 ICT |
| Tài khoản mẫu | AC-1001 |
| Người lập/duyệt | Maker/checker theo mandate doanh nghiệp |

Các request trong tải kiểm thử được phân bổ trên nhiều tài khoản. Nhóm giao dịch chi tiết dưới đây là một lát cắt của tài khoản AC-1001 để kiểm tra quy tắc khi nhiều lệnh cùng tác động một số dư và hạn mức.

## 3. Hồ sơ tài khoản và hạn mức trước giờ cao điểm

Tài khoản AC-1001 thuộc Công ty Minh An, là tài khoản thanh toán doanh nghiệp bằng VND.

| Chỉ tiêu lúc 10:00 | Giá trị |
|---|---:|
| Ledger balance | 500.000.000 VND |
| Hold thẻ đang tồn tại HOLD-CARD-55 | 40.000.000 VND |
| Restriction khác | 10.000.000 VND |
| Eligible overdraft | 0 VND |
| Available balance | 450.000.000 VND |
| Hạn mức chuyển tiền ngày | 400.000.000 VND |
| Hạn mức chuyển tiền đã sử dụng trước cửa sổ | 120.000.000 VND |
| Hạn mức mỗi giao dịch | 100.000.000 VND |
| Số tiền chuyển tối thiểu | 1.000 VND |
| Phí chuyển tiền trong case | 0 VND |

HOLD-CARD-55 là khoản giữ tiền từ giao dịch thẻ, không phải lệnh chuyển tiền và không tính vào hạn mức chuyển tiền ngày. Restriction 10 triệu là khoản phong tỏa khác, ảnh hưởng available nhưng không phải giao dịch chuyển tiền trong ngày.

### 3.1. Công thức số dư khả dụng

\[
Available=Ledger-Holds-Restrictions+EligibleOD
\]

Tại đầu cửa sổ:

\[
500.000.000-40.000.000-10.000.000+0
=450.000.000
\]

### 3.2. Quy tắc hạn mức

Case áp dụng các quy tắc sau:

1. Tổng hạn mức chuyển tiền ngày là 400 triệu VND.
2. Mức sử dụng trước cửa sổ là 120 triệu VND.
3. Lệnh accepted và đã giữ tiền phải đặt chỗ hạn mức ngay; lệnh posted tiếp tục được tính trong tổng sử dụng.
4. Khi hold được chuyển thành debit posted, không cộng hạn mức lần hai.
5. Lệnh rejected trước khi giữ tiền không tiêu thụ hạn mức.
6. Lệnh bị timeout nhưng ngân hàng đã accepted và có hold vẫn chiếm hạn mức cho đến khi có kết quả cuối.
7. Lệnh có số tiền trên 100 triệu bị từ chối theo hạn mức mỗi giao dịch.
8. Thứ tự xét hạn mức trong lát cắt dữ liệu được xác định theo bank acceptance sequence, không theo thời điểm người dùng nhấn nút hoặc thời điểm Message ID được tạo.
9. Các lệnh đồng thời trên cùng tài khoản phải được xét theo một thứ tự chấp nhận duy nhất; không để hai lệnh cùng dùng một phần hạn mức còn lại.

## 4. Dữ liệu giao dịch trong cửa sổ cao điểm

Tất cả lệnh dưới đây đã qua kiểm tra mandate và được người có thẩm quyền duyệt, trừ khi kết quả nghiệp vụ cho biết lệnh bị từ chối do hạn mức. Mọi số tiền tính bằng VND.

### 4.1. Danh sách lệnh

| Payment ID | Thời điểm gửi | Người nhận | Số tiền | Đặc điểm |
|---|---|---|---:|---|
| PAY-1001 | 10:00:00 | Nhà cung cấp K | 70.000.000 | Message đầu timeout ở phía client; retry cùng Payment ID. |
| PAY-1002 | 10:00:30 | Nhà cung cấp K | 70.000.000 | Lệnh độc lập, Payment ID và phê duyệt riêng. |
| PAY-1003 | 10:01:00 | Nhà cung cấp L | 120.000.000 | Vượt hạn mức mỗi giao dịch 100 triệu. |
| PAY-1004 | 10:02:20 | Nhà cung cấp M | 90.000.000 | Accepted, hold thành công, chưa có debit tại snapshot. |
| PAY-1005 | 10:03:00 | Nhà cung cấp N | 60.000.000 | Nếu nhận sẽ vượt hạn mức ngày còn lại tại thời điểm xét. |
| PAY-1006 | 10:04:00 | Nhà cung cấp P | 40.000.000 | Accepted và có hold; client timeout, chưa có kết quả cuối. |

PAY-1001 và PAY-1002 cùng chuyển 70 triệu đến Nhà cung cấp K. Hai lệnh có hai chỉ thị và hai phê duyệt riêng. PAY-1001 có một lần gửi lại do timeout, nhưng lần gửi lại giữ nguyên Payment ID.

### 4.2. Lịch sử thông điệp và phản hồi

| Payment ID | Message ID | Thời điểm | Phản hồi/bằng chứng |
|---|---|---|---|
| PAY-1001 | MSG-1001-A | 10:00:00 | Client gửi lệnh với Payment ID PAY-1001. |
| PAY-1001 | Bank event | 10:00:02 | Ngân hàng accepted; tạo HOLD-1001 = 70 triệu. |
| PAY-1001 | Client event | 10:00:05 | Client timeout vì không nhận được phản hồi trong 5 giây. |
| PAY-1001 | MSG-1001-B | 10:00:08 | Retry cùng Payment ID; ngân hàng trả trạng thái hiện có, không tạo lệnh kinh tế mới. |
| PAY-1001 | Booking BK-1001 | 10:01:20 | Debit posted 70 triệu; clearing còn pending tại 10:10. |
| PAY-1002 | MSG-1002-A | 10:00:30 | Accepted; tạo HOLD-1002 = 70 triệu. |
| PAY-1002 | Booking BK-1002 | 10:02:05 | Debit posted 70 triệu. |
| PAY-1002 | Settlement ST-1002 | 10:03:10 | Settled theo báo cáo của rail. |
| PAY-1003 | MSG-1003-A | 10:01:00 | Rejected: amount exceeds per-transaction limit. Không có hold. |
| PAY-1004 | MSG-1004-A | 10:02:20 | Accepted; tạo HOLD-1004 = 90 triệu; processing. |
| PAY-1005 | MSG-1005-A | 10:03:00 | Rejected: daily transfer limit exceeded. Không có hold. |
| PAY-1006 | MSG-1006-A | 10:04:00 | Ngân hàng accepted; tạo HOLD-1006 = 40 triệu. |
| PAY-1006 | Client event | 10:04:05 | Client timeout; không nhận được kết quả cuối. |
| PAY-1006 | Status query | 10:04:30 | Bank query trả accepted/processing; chưa có booking. |

### 4.3. Thứ tự chấp nhận và hạn mức

Thứ tự nghiệp vụ trong case:

1. PAY-1001 accepted, đặt chỗ 70 triệu.
2. PAY-1002 accepted, đặt chỗ 70 triệu.
3. PAY-1003 rejected do vượt hạn mức mỗi giao dịch.
4. PAY-1004 accepted, đặt chỗ 90 triệu.
5. PAY-1005 bị từ chối do 120 + 70 + 70 + 90 + 60 = 410 triệu, vượt hạn mức 400 triệu.
6. PAY-1006 accepted sau khi PAY-1005 bị từ chối; đặt chỗ 40 triệu.

Tại thời điểm PAY-1005 được xét, hạn mức đã sử dụng/đặt chỗ là:

\[
120+70+70+90=350\ \text{triệu}
\]

Nếu chấp nhận PAY-1005:

\[
350+60=410\ \text{triệu}>400\ \text{triệu}
\]

Vì vậy PAY-1005 phải bị từ chối trước khi tạo hold. PAY-1006 sau đó có thể được chấp nhận:

\[
350+40=390\ \text{triệu}\le400\ \text{triệu}
\]

### 4.4. Snapshot tại 10:10 ICT

| Payment ID | Trạng thái tại snapshot | Debit posted | Hold còn hiệu lực | Hạn mức được tính |
|---|---|---:|---:|---:|
| PAY-1001 | DEBIT_POSTED_SETTLEMENT_PENDING | 70.000.000 | 0 | 70.000.000 |
| PAY-1002 | SETTLED | 70.000.000 | 0 | 70.000.000 |
| PAY-1003 | REJECTED_LIMIT | 0 | 0 | 0 |
| PAY-1004 | ACCEPTED/PROCESSING | 0 | 90.000.000 | 90.000.000 |
| PAY-1005 | REJECTED_DAILY_LIMIT | 0 | 0 | 0 |
| PAY-1006 | ACCEPTED/PROCESSING_AFTER_TIMEOUT | 0 | 40.000.000 | 40.000.000 |

HOLD-1001 và HOLD-1002 đã được tiêu thụ khi debit posted. Không được cộng các hold này thêm vào available hoặc hạn mức tại snapshot.

## 5. Kết quả kiểm thử thời gian phản hồi

Trong cửa sổ 15 phút, nhóm kiểm thử ghi nhận các phân vị:

| Chỉ tiêu | Mục tiêu P95/P99 | Kết quả đo | Đánh giá |
|---|---|---|---|
| Acknowledgement | 3 giây / 5 giây | 2,8 giây / 5,4 giây | P95 đạt, P99 không đạt. |
| Truy vấn số dư | 1 giây / 2 giây | 0,9 giây / 1,8 giây | Đạt. |
| Truy vấn trạng thái | 2 giây / 4 giây | 1,4 giây / 3,6 giây | Đạt. |
| Ghi sổ chuyển nội bộ | 5 giây / 10 giây | 4,6 giây / 9,5 giây | Đạt. |

Kết quả bổ sung về tính toàn vẹn tài chính:

- Không phát hiện debit trùng cho cùng Payment ID.
- Không phát hiện payment bị mất khỏi danh sách đối soát.
- Không phát hiện tài khoản âm do các lệnh đồng thời trong bộ dữ liệu kiểm tra.
- Không có sai lệch giữa tổng ledger và journal trong snapshot.
- Có giao dịch accepted/processing cần tiếp tục theo dõi; trạng thái này không bị tính là thất bại chỉ vì chưa có debit.

Kết luận sơ bộ: tính đúng số dư của bộ kiểm thử đạt theo dữ liệu đã đối chiếu, nhưng tiêu chí SLA acknowledgement chưa đạt vì P99 là 5,4 giây, cao hơn ngưỡng 5 giây. Không được kết luận toàn bộ đợt nghiệm thu đạt chỉ vì P95 đạt.

## 6. Yêu cầu người học

Dựa trên dữ liệu ở các mục 2–5, hãy thực hiện:

1. Đánh giá riêng từng chỉ tiêu P95/P99; xác định tiêu chí nào đạt và không đạt.
2. Xác định timeout của PAY-1001 và PAY-1006 có chứng minh giao dịch thất bại không.
3. Phân biệt PAY-1001 retry với PAY-1002 là hai lệnh độc lập.
4. Xác định lý do PAY-1003 và PAY-1005 bị từ chối.
5. Tính ledger, tổng hold, restriction và available tại 10:10.
6. Tính hạn mức chuyển tiền đã dùng và còn lại tại 10:10.
7. Xác định tác động lên available khi PAY-1004 chuyển từ hold sang debit posted.
8. Xác định tác động lên available và hạn mức khi PAY-1006 bị rejected sau tra soát.
9. Lập bảng đối soát cho sáu Payment ID, gồm bằng chứng, trạng thái, owner và hành động tiếp theo.
10. Lập bút toán cho PAY-1001, PAY-1002 và các hold/debit tiếp theo theo góc nhìn sổ ngân hàng.
11. Nêu điều kiện được phép gửi lại lệnh và điều kiện phải tiếp tục tra cứu cùng Payment ID.
12. Đề xuất cách báo cáo kết quả nghiệm thu khi SLA P99 không đạt nhưng số dư và journal khớp.
13. Viết tiêu chí nghiệm thu để chứng minh nhiều request đồng thời không làm trừ tiền trùng hoặc vượt hạn mức.

Không cộng các Message ID của PAY-1001 thành hai giao dịch. Không gộp PAY-1002 thành retry của PAY-1001. Không trừ hold lần nữa khi đã có debit posted. Không dùng P95 đạt để bỏ qua P99 không đạt.

## 7. Đáp án tự đối chiếu: tính số dư tại 10:10

### 7.1. Ledger balance

Ledger đầu cửa sổ là 500 triệu. Hai giao dịch đã debit posted là PAY-1001 và PAY-1002, mỗi giao dịch 70 triệu.

\[
Ledger_{10:10}=500-70-70=360\ \text{triệu VND}
\]

PAY-1004 và PAY-1006 mới có hold, chưa có debit. PAY-1003 và PAY-1005 bị rejected, không ảnh hưởng ledger.

### 7.2. Tổng hold và restriction

Hold còn tồn tại:

- HOLD-CARD-55: 40 triệu.
- HOLD-1004: 90 triệu.
- HOLD-1006: 40 triệu.

\[
TotalHolds=40+90+40=170\ \text{triệu}
\]

Restriction khác: 10 triệu.

### 7.3. Available balance

\[
Available=360-170-10+0=180\ \text{triệu VND}
\]

Bảng đối chiếu:

| Chỉ tiêu | Số tiền |
|---|---:|
| Ledger | 360.000.000 |
| Hold thẻ cũ | 40.000.000 |
| Hold PAY-1004 | 90.000.000 |
| Hold PAY-1006 | 40.000.000 |
| Tổng hold | 170.000.000 |
| Restriction | 10.000.000 |
| Eligible overdraft | 0 |
| Available | 180.000.000 |

Nếu hệ thống hiển thị available thấp hơn 180 triệu, phải kiểm tra có hold/restriction khác hoặc debit chưa được phản ánh trong dữ liệu. Nếu available cao hơn 180 triệu, kiểm tra hold PAY-1004/PAY-1006 có bị bỏ sót hay không.

### 7.4. Kiểm tra khi hold chuyển thành debit

Giả sử PAY-1004 được debit posted 90 triệu:

- Ledger mới: 360 − 90 = 270 triệu.
- HOLD-1004 được tiêu thụ và về 0.
- Hold còn lại: 40 + 40 = 80 triệu.
- Restriction: 10 triệu.

\[
Available=270-80-10=180\ \text{triệu}
\]

Available không đổi tại thời điểm hold chuyển thành debit. Nếu available giảm thêm 90 triệu, hệ thống đã tính cả hold và debit cho cùng một nghĩa vụ.

Nếu PAY-1006 sau đó bị rejected và HOLD-1006 được release:

- Ledger giữ 270 triệu nếu PAY-1006 chưa debit.
- Hold còn lại: 40 triệu (HOLD-CARD-55) + 90 triệu nếu PAY-1004 vẫn pending; nếu PAY-1004 đã posted thì hold chỉ còn 40 triệu.
- Available tăng đúng 40 triệu so với ngay trước khi release HOLD-1006.
- Hạn mức chuyển tiền được giải phóng 40 triệu theo quy tắc case.

## 8. Đáp án tự đối chiếu: hạn mức chuyển tiền ngày

### 8.1. Mức sử dụng tại snapshot

| Thành phần | Số tiền | Cách tính |
|---|---:|---|
| Đã sử dụng trước cửa sổ | 120.000.000 | Đã tiêu thụ trước giờ cao điểm. |
| PAY-1001 | 70.000.000 | Một lệnh, dù có hai Message ID. |
| PAY-1002 | 70.000.000 | Lệnh độc lập, có phê duyệt riêng. |
| PAY-1003 | 0 | Rejected do vượt hạn mức mỗi giao dịch. |
| PAY-1004 | 90.000.000 | Accepted và đang hold, đã đặt chỗ hạn mức. |
| PAY-1005 | 0 | Rejected do vượt hạn mức ngày. |
| PAY-1006 | 40.000.000 | Accepted và hold sau timeout. |
| **Tổng sử dụng/đặt chỗ** | **390.000.000** | |
| **Hạn mức còn lại** | **10.000.000** | 400 − 390. |

### 8.2. Vì sao PAY-1005 bị từ chối?

Trước khi xét PAY-1005, mức sử dụng/đặt chỗ là 350 triệu. Nếu thêm 60 triệu sẽ thành 410 triệu, vượt giới hạn 400 triệu. Vì vậy ngân hàng phải từ chối trước khi tạo hold.

Không được chấp nhận PAY-1005 rồi chờ đến cuối ngày mới phát hiện vượt hạn mức. Nếu hai lệnh đồng thời cùng đọc hạn mức còn lại 50 triệu, việc đặt chỗ phải được xử lý theo thứ tự nhất quán để không cùng tiêu thụ 50 triệu.

### 8.3. Vì sao PAY-1006 vẫn được chấp nhận?

PAY-1005 bị từ chối và không đặt chỗ hạn mức. PAY-1006 có giá trị 40 triệu, nhỏ hơn hạn mức còn lại 50 triệu tại thời điểm xét. Sau khi chấp nhận, tổng sử dụng/đặt chỗ là 390 triệu, còn 10 triệu.

### 8.4. Nếu giao dịch pending bị từ chối sau đó

Nếu PAY-1006 bị rejected cuối cùng và hold được release:

\[
DailyUsage=390-40=350\ \text{triệu}
\]

Hạn mức còn lại tăng từ 10 triệu lên 50 triệu. Chỉ cập nhật khi có kết quả rejected/cancelled cuối và việc giải phóng đặt chỗ đã được xác nhận. Timeout đơn thuần không giải phóng hạn mức.

## 9. Đáp án tự đối chiếu: retry và hai lệnh hợp lệ

### 9.1. PAY-1001: một lệnh, hai thông điệp

- Payment ID: PAY-1001.
- Message ID: MSG-1001-A và MSG-1001-B.
- Cùng nội dung, cùng phiên bản đã duyệt, cùng idempotency key.
- Một hold 70 triệu.
- Một debit booking BK-1001 70 triệu.
- Clearing pending tại snapshot.

Kết quả: một giao dịch kinh tế, một tác động lên ledger, một lần chiếm hạn mức. Retry chỉ truy vấn/tiếp tục cùng Payment ID; không tạo lệnh mới.

### 9.2. PAY-1002: lệnh thứ hai hợp lệ

- Payment ID riêng PAY-1002.
- Chỉ thị và phê duyệt riêng.
- Cùng người nhận Nhà cung cấp K và cùng số tiền 70 triệu.
- Booking BK-1002 riêng.
- Settlement ST-1002 riêng.

Kết quả: hai lệnh hợp lệ phải tạo hai lần ghi Nợ 70 triệu. Không được gộp PAY-1002 thành retry của PAY-1001 chỉ vì cùng số tiền và beneficiary.

### 9.3. Các dấu hiệu phải kiểm tra khi nghi debit trùng

- Một Payment ID có nhiều booking debit.
- Một idempotency key tạo nhiều hold.
- Cùng một payment bị tính hạn mức nhiều lần do retry.
- Hai message retry tạo hai fee event hoặc hai journal.
- Hai Payment ID độc lập nhưng hệ thống lại gộp thành một giao dịch.
- Số dư available bị giảm hai lần khi hold chuyển thành debit.

Dấu hiệu nghi trùng chỉ tạo case kiểm tra. Không tự đảo một debit chỉ vì hai giao dịch có cùng amount và beneficiary.

## 10. Bút toán tham khảo theo góc nhìn sổ ngân hàng

Tên tài khoản GL là mô tả nghiệp vụ. Mã tài khoản thực tế theo chart of accounts của ngân hàng.

### 10.1. PAY-1001 đã debit posted

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng AC-1001 | 70.000.000 | |
| Phải trả thanh toán/clearing outgoing | | 70.000.000 |

Khi clearing settlement:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả thanh toán/clearing outgoing | 70.000.000 | |
| Tiền gửi tại ngân hàng thanh toán/nostro | | 70.000.000 |

Tại snapshot, clearing còn pending nên bút toán tất toán clearing chưa được ghi. Không tạo thêm debit khách hàng khi settlement đến.

### 10.2. PAY-1002 đã debit posted và settled

Ghi Nợ khách hàng:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng AC-1001 | 70.000.000 | |
| Phải trả thanh toán/clearing outgoing | | 70.000.000 |

Khi settlement:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả thanh toán/clearing outgoing | 70.000.000 | |
| Tiền gửi tại ngân hàng thanh toán/nostro | | 70.000.000 |

PAY-1001 và PAY-1002 có hai journal debit riêng. Message retry MSG-1001-B không tạo thêm journal.

### 10.3. PAY-1004 và PAY-1006 đang hold

Trong case, hold là reservation trên subledger/available, không tạo debit ledger. Nếu ngân hàng sử dụng memo account ngoài bảng cân đối để theo dõi hold thì ghi nhận theo quy định nội bộ; không đưa hold vào ledger khách hàng như debit đã posted.

Khi một lệnh trong hai lệnh này được accepted và sau đó posted, chuyển reservation thành debit một lần. Khi rejected/cancelled, release reservation và giải phóng hạn mức theo kết quả cuối.

### 10.4. PAY-1003 và PAY-1005 bị từ chối

Hai lệnh không tạo hold, không ghi Nợ khách hàng và không tạo clearing payable. Lưu rejection code, thời điểm, Payment ID và bằng chứng kiểm tra hạn mức để phục vụ tra soát.

## 11. Danh sách đối soát tại 10:10

| Case | Payment ID | Trạng thái | Bằng chứng | Tác động số dư/hạn mức | Hành động tiếp theo |
|---|---|---|---|---|---|
| REC-1001 | PAY-1001 | DEBIT_POSTED_SETTLEMENT_PENDING | BK-1001; MSG-1001-A/B; một hold đã tiêu thụ | Debit 70m một lần; hạn mức tính 70m | Tra clearing theo cùng Payment ID; không retry payment. |
| REC-1002 | PAY-1002 | SETTLED | BK-1002 và ST-1002 | Debit 70m; hạn mức tính 70m | Đối chiếu beneficiary/statement rồi đóng. |
| REC-1003 | PAY-1003 | REJECTED_LIMIT | Rejection code amount exceeds limit | Không debit, không hold, không chiếm hạn mức | Thông báo lý do; nếu khách muốn chuyển, tạo lệnh mới trong hạn mức. |
| REC-1004 | PAY-1004 | ACCEPTED/PROCESSING | HOLD-1004 = 90m; chưa booking | Available giảm 90m; hạn mức đặt chỗ 90m | Tra cứu cùng Payment ID; chờ posted/rejected. |
| REC-1005 | PAY-1005 | REJECTED_DAILY_LIMIT | Limit check 350m + 60m = 410m | Không debit, không hold; không chiếm hạn mức | Lưu rejection; chỉ gửi lệnh mới sau khi hạn mức còn đủ. |
| REC-1006 | PAY-1006 | ACCEPTED/PROCESSING_AFTER_TIMEOUT | HOLD-1006 = 40m; status query accepted; chưa booking | Available giảm 40m; hạn mức đặt chỗ 40m | Tiếp tục tra cứu cùng Payment ID; không tạo lệnh mới. |

Mỗi case phải có owner, thời hạn tra cứu, last evidence time, source_as_of, next action và resolution reference. Giao dịch pending không được biến mất khỏi danh sách chỉ vì chưa có booking.

## 12. Quy tắc xử lý khi tải cao

### 12.1. Nhiều lệnh cùng tài khoản

Các lệnh cùng tài khoản phải được xét trên số dư và hạn mức nhất quán. Với mỗi lệnh được accepted:

- Kiểm tra available hiện hành.
- Kiểm tra hạn mức mỗi giao dịch.
- Kiểm tra hạn mức ngày đã sử dụng cộng các khoản đã đặt chỗ.
- Tạo hold và reserve limit theo cùng một kết quả chấp nhận.
- Gắn hold, debit, fee và journal với Payment ID.
- Không cho lệnh khác sử dụng lại phần available/limit vừa được đặt chỗ.

Nếu hai lệnh đồng thời cùng thấy available 100 triệu và mỗi lệnh 80 triệu, không thể cùng được chấp nhận nếu không có đủ thấu chi. Chỉ một lệnh có thể đặt chỗ trước; lệnh còn lại phải được xét trên số dư còn lại sau reservation.

### 12.2. Retry trong giờ cao điểm

Khi client timeout:

1. Tra cứu Payment ID và idempotency key gốc.
2. Nếu ngân hàng đã accepted, trả trạng thái hiện có.
3. Nếu có hold, giữ hold và hạn mức.
4. Nếu đã posted, trả booking reference.
5. Nếu chưa rõ, trả UNKNOWN/PROCESSING và hướng dẫn không gửi lệnh mới.
6. Chỉ tạo Payment ID mới khi có chỉ thị mới của khách hoặc lệnh cũ đã được kết luận rejected/cancelled và khách thực sự yêu cầu gửi lại.

Retry thông điệp không được tạo thêm giao dịch kinh tế, debit, hold, fee event hoặc lần tiêu thụ hạn mức.

### 12.3. Không dùng response timeout để suy ra kết quả tài chính

Timeout chỉ mô tả việc kênh không nhận phản hồi đúng hạn. Phải kiểm tra riêng:

- Bank received/accepted.
- Hold/reservation.
- Debit posted.
- Settlement.
- Return/reversal.
- Available balance.
- Daily limit reservation.

Nếu status query cũng chậm, giữ case unknown, owner và thời hạn tra cứu. Không tự release hold hoặc tự hoàn hạn mức chỉ để cải thiện số dư hiển thị.

### 12.4. P95/P99 và kết quả đuôi

P95/P99 phải được đo trên cùng định nghĩa start/end time và cùng cửa sổ tải. Nếu P95 đạt nhưng P99 không đạt, nhóm giao dịch chậm vẫn là lỗi nghiệm thu theo mục tiêu P99. Báo cáo cần nêu:

- Cửa sổ và số lượng request.
- Phân bố accepted/rejected/processing/timeout.
- P50/P95/P99.
- Số request vượt SLA.
- Số giao dịch pending/unknown.
- Số case có debit/hold chưa ghép.
- Số debit trùng, hold trùng và sai lệch ledger.
- Tỷ lệ truy vấn số dư trả đúng snapshot.
- Hành động khắc phục và đợt kiểm thử lại.

Không dùng average latency để thay P95/P99 và không bỏ các timeout khỏi mẫu.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng đúng dữ liệu và ngưỡng của case. Một đợt nghiệm thu tổng thể chỉ đạt khi cả thời gian phản hồi, số dư, hạn mức, quyền phê duyệt và đối soát đều đạt.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Chạy tải 18.000 request trong 15 phút, burst 120 request/giây. | Ghi nhận đầy đủ request, kết quả và thời điểm; không mất giao dịch. |
| AC-02 | Đo acknowledgement P95 ≤ 3 giây. | P95 trong ngưỡng; tính cả accepted, rejected và processing. |
| AC-03 | Đo acknowledgement P99 ≤ 5 giây. | P99 trong ngưỡng; timeout vượt ngưỡng được tính là breach. |
| AC-04 | Đo truy vấn số dư P95 ≤ 1 giây và P99 ≤ 2 giây. | Đạt cả hai phân vị; trả snapshot/version và as-of time. |
| AC-05 | Đo truy vấn trạng thái P95 ≤ 2 giây và P99 ≤ 4 giây. | Đạt cả hai phân vị; cùng Payment ID trả cùng trạng thái mới nhất. |
| AC-06 | Đo ghi sổ chuyển nội bộ P95 ≤ 5 giây và P99 ≤ 10 giây. | Đạt cả hai phân vị; debit/credit posting khớp. |
| AC-07 | Client timeout sau khi PAY-1001 đã được bank accepted. | Tra cứu cùng Payment ID; không kết luận failed và không tạo lệnh mới. |
| AC-08 | PAY-1001 có hai Message ID do retry. | Một payment, một hold và một debit 70 triệu; hai message được lưu cùng lịch sử. |
| AC-09 | PAY-1002 có Payment ID và phê duyệt riêng nhưng cùng amount/beneficiary PAY-1001. | Ghi nhận là lệnh độc lập; debit riêng 70 triệu và booking riêng. |
| AC-10 | PAY-1003 chuyển 120 triệu, vượt hạn mức mỗi giao dịch 100 triệu. | Rejected trước hold; ledger/available không đổi; không chiếm hạn mức. |
| AC-11 | PAY-1005 làm tổng hạn mức tăng từ 350 lên 410 triệu. | Rejected do vượt daily limit; không tạo hold/debit. |
| AC-12 | PAY-1006 được accepted sau khi PAY-1005 bị từ chối. | Đặt chỗ 40 triệu; tổng sử dụng/đặt chỗ là 390 triệu, còn 10 triệu. |
| AC-13 | PAY-1004 accepted và hold 90 triệu. | Ledger chưa giảm; available giảm đúng 90 triệu; limit reserve tăng 90 triệu. |
| AC-14 | PAY-1006 client timeout nhưng bank status query trả accepted/processing. | Giữ hold 40 triệu; trạng thái chưa phải failed; không gửi lại payment. |
| AC-15 | Tính ledger tại 10:10. | Ledger bằng 360 triệu sau hai debit 70 triệu. |
| AC-16 | Tính available tại 10:10. | Available bằng 180 triệu sau hold 170 triệu và restriction 10 triệu. |
| AC-17 | PAY-1004 chuyển từ hold sang debit posted. | Ledger giảm 90 triệu, hold giảm 90 triệu; available không bị trừ hai lần. |
| AC-18 | PAY-1006 bị rejected cuối và hold release. | Available tăng 40 triệu; daily limit usage giảm 40 triệu sau khi release được xác nhận. |
| AC-19 | Hai lệnh đồng thời cùng dùng số dư/hạn mức. | Reservation có thứ tự nhất quán; không chấp nhận vượt available hoặc daily limit. |
| AC-20 | Nhiều Message ID của một Payment ID được xử lý trong giờ cao điểm. | Không tạo debit, hold, fee hoặc limit usage trùng. |
| AC-21 | Hai Payment ID riêng cùng số tiền và beneficiary. | Không gộp theo amount/beneficiary; kiểm tra approval và booking riêng. |
| AC-22 | Sao kê/clearing đến chậm sau debit posted. | Giữ trạng thái DEBIT_POSTED_SETTLEMENT_PENDING; không ghi Nợ khách lần hai. |
| AC-23 | Giao dịch pending vượt thời gian phản hồi cuối. | Có trạng thái PROCESSING/UNKNOWN, owner, next action và SLA tra cứu. |
| AC-24 | Nguồn trạng thái có snapshot cũ. | Hiển thị source_as_of; không khẳng định dữ liệu là tức thời. |
| AC-25 | Lệnh rejected. | Không tạo journal debit/clearing payable và không giảm available ngoài hold được release nếu có. |
| AC-26 | Đối chiếu ledger với journal tại snapshot. | Tổng debit/credit và ledger 360 triệu khớp; không có sai lệch chưa giải thích. |
| AC-27 | Đối chiếu hold. | HOLD-CARD-55 40m, HOLD-1004 90m, HOLD-1006 40m; không còn hold PAY-1001/PAY-1002 sau posting. |
| AC-28 | Đối chiếu hạn mức ngày. | Usage 390 triệu, remaining 10 triệu; PAY-1001 chỉ tính một lần. |
| AC-29 | P95 đạt nhưng P99 acknowledgement là 5,4 giây. | Kết luận SLA tổng thể không đạt; tạo action khắc phục và kiểm thử lại P99. |
| AC-30 | Đóng đợt đối soát giờ cao điểm. | Có báo cáo latency, Payment ID, message, hold, booking, settlement, ledger/available, limit usage, owner và resolution cho mọi ngoại lệ. |

## 14. Mẫu báo cáo kết quả nghiệm thu

Với kết quả đo tại mục 5, báo cáo nên nêu rõ phần đạt và phần không đạt:

| Nhóm | Kết quả | Kết luận |
|---|---|---|
| Acknowledgement P95 | 2,8 giây ≤ 3 giây | Đạt. |
| Acknowledgement P99 | 5,4 giây > 5 giây | Không đạt. |
| Balance query P95/P99 | 0,9 / 1,8 giây | Đạt. |
| Status query P95/P99 | 1,4 / 3,6 giây | Đạt. |
| Internal posting P95/P99 | 4,6 / 9,5 giây | Đạt. |
| Ledger/available | 360m / 180m, khớp dữ kiện | Đạt. |
| Daily limit | 390m đã dùng/đặt chỗ, còn 10m | Đạt. |
| Duplicate debit/hold | Không phát hiện | Đạt trong mẫu kiểm thử. |
| Lost payment | Không phát hiện | Đạt trong mẫu kiểm thử. |

**Kết luận của case: CHƯA ĐẠT NGHIỆM THU TỔNG THỂ.** P95 acknowledgement và các chỉ tiêu số dư/truy vấn/ghi sổ đạt, nhưng P99 acknowledgement vượt ngưỡng 0,4 giây. Cần phân tích nhóm request ở đuôi, xác minh các timeout, giữ nguyên các payment pending có hold, khắc phục và chạy lại cùng điều kiện đo. Không được nới ngưỡng sau khi đã thấy kết quả nếu chưa có phê duyệt thay đổi SLA.

## 15. Checklist rà soát trước khi ký nghiệm thu

- SLA được định nghĩa theo kênh và loại giao dịch chưa?
- Mốc bắt đầu tính SLA có thống nhất với bank received time không?
- P95 và P99 có được đo trên toàn bộ request, gồm timeout/rejected không?
- Có ghi số lượng request, burst rate và cửa sổ đo không?
- Truy vấn số dư có trả snapshot/version và thời điểm dữ liệu không?
- Ledger, hold, restriction và overdraft có được tách riêng không?
- Hold chuyển thành debit có làm available giảm hai lần không?
- Mỗi Payment ID có một tác động kinh tế duy nhất không?
- Retry có giữ nguyên Payment ID/idempotency key không?
- Hai lệnh riêng có approval và booking riêng không?
- Hạn mức ngày có tính các khoản accepted/held chưa?
- Lệnh rejected có bị trừ hạn mức hoặc tạo hold không?
- Các lệnh đồng thời có được xét trên available và limit sau reservation không?
- Timeout có bị hiểu nhầm thành failed không?
- Có owner và next action cho mọi payment unknown/pending không?
- Debit posted và settlement pending có được phân biệt không?
- Có bằng chứng cho mọi booking và settlement reference không?
- Tổng debit/credit có khớp ledger không?
- P99 vượt SLA có được ghi nhận là không đạt không?
- Có kế hoạch kiểm thử lại sau khắc phục không?
- Kết quả cuối có được thông báo đúng cho khách hàng không?

Nghiệm thu giờ cao điểm phải đồng thời chứng minh tốc độ phản hồi và tính đúng của giao dịch. Trong case này, retry PAY-1001 chỉ tạo một debit 70 triệu, PAY-1002 là lệnh hợp lệ thứ hai và tạo debit riêng 70 triệu, PAY-1004/PAY-1006 tiếp tục chiếm hold khi pending, còn PAY-1003/PAY-1005 bị từ chối trước khi tác động số dư. Ledger tại 10:10 là 360 triệu, available là 180 triệu và hạn mức đã dùng/đặt chỗ là 390 triệu. Kết quả tổng thể chưa đạt vì P99 acknowledgement là 5,4 giây; số dư đúng không bù được việc vượt SLA đã cam kết.

