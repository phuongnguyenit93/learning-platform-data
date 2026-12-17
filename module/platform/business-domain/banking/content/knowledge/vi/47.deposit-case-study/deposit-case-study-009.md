# Hoàn tất đóng tài khoản có phí tồn và tiền chuyển đến muộn

Đóng tài khoản tiền gửi thanh toán doanh nghiệp không chỉ là đổi trạng thái tài khoản sang “đóng”. Ngân hàng phải xử lý các khoản tiền đang giữ, giao dịch đi chưa có kết quả cuối, phí đã phát sinh nhưng chưa thu, số dư còn lại và các khoản tiền đến sau thời điểm đóng. Hồ sơ đóng chỉ hoàn tất khi số dư, bút toán, hold, nghĩa vụ phí và trạng thái giao dịch khớp với bằng chứng.

**Yêu cầu cốt lõi của case study này là xác định đúng thời điểm được phép đóng tài khoản và xử lý đúng khoản tiền đến muộn sau khi đóng.** Một lệnh chuyển đi đang pending có thể khiến tài khoản chưa đủ điều kiện đóng. Phí đã ghi nhận phải thu không được bỏ sót hoặc ghi nhận doanh thu lần hai khi thu. Tiền chuyển đến sau khi tài khoản đã đóng không được tự động ghi Có vào tài khoản đã đóng hoặc làm tài khoản tự mở lại.

Case sử dụng tài khoản tiền gửi thanh toán của doanh nghiệp, có một lệnh chuyển tiền đi đang giữ 5 triệu VND, ba kỳ phí quản lý còn phải thu và một khoản chuyển đến 8 triệu VND được ngân hàng nhận sau thời điểm đóng. Các chính sách và số liệu được nêu rõ là giả định của tình huống để người học phân tích; ngân hàng thực tế phải áp dụng hợp đồng, biểu phí, quy định pháp luật và quy trình sản phẩm đang có hiệu lực.

## 1. Bối cảnh và quy tắc áp dụng trong case

Công ty ABC đề nghị đóng tài khoản tiền gửi thanh toán VND tại Ngân hàng Sao Việt. Công ty có một tài khoản thay thế cùng chủ sở hữu tại chính ngân hàng để nhận số dư còn lại.

| Thuộc tính | Giá trị |
|---|---|
| Khách hàng | Công ty ABC |
| CIF | CIF-ABC-047 |
| Tài khoản đề nghị đóng | AC-0471 |
| Loại tài khoản | Tiền gửi thanh toán doanh nghiệp, VND |
| Tài khoản thay thế | AC-0820, cùng CIF, cùng chủ sở hữu |
| Ngày yêu cầu đóng | 27/11/2026 |
| Ngày dự kiến đóng hoàn tất | 30/11/2026 |
| Số dư sổ phụ khách hàng lúc bắt đầu | 18.450.000 VND |
| Hold đang tồn tại | 5.000.000 VND cho lệnh PAY-9910 |
| Phí quản lý tồn | 3 kỳ, tổng 165.000 VND |
| Phí đóng tài khoản | 110.000 VND theo biểu phí giả định của case |
| Khoản tiền đến muộn | 8.000.000 VND, ngân hàng nhận sau thời điểm đóng |
| Đồng tiền | VND |

Trong bài, số dư được trình bày theo góc nhìn tài khoản khách hàng. Trên sổ kế toán ngân hàng, tiền gửi khách hàng là nghĩa vụ của ngân hàng và có số dư Có. Khi tài khoản khách hàng bị trích tiền, bút toán ngân hàng ghi Nợ nghĩa vụ tiền gửi.

### 1.1. Các giả định nghiệp vụ

Để các nhánh xử lý có kết quả xác định, case áp dụng các quy tắc sau:

1. Tài khoản chỉ được đóng chính thức khi mọi lệnh đi đã có kết quả cuối, hold đã được tất toán/giải phóng, phí đến hạn đã được xử lý và số dư còn lại đã được chuyển theo chỉ thị hợp lệ.
2. Trong thời gian **CLOSURE_PENDING_RECONCILIATION**, tài khoản chưa đóng. Giao dịch đến được ngân hàng tiếp nhận trước thời điểm đóng hiệu lực vẫn phải được phân loại và hạch toán theo quy tắc tài khoản.
3. Lệnh PAY-9910 đã được ngân hàng chấp nhận và giữ 5 triệu. Khi có settlement, hold được chuyển thành debit posted một lần.
4. Ba khoản phí quản lý đã được đánh giá và ghi nhận thành khoản phải thu trên sổ ngân hàng; chưa khoản nào được thu từ AC-0471.
5. Phí đóng tài khoản 110.000 VND được đánh giá khi ngân hàng phê duyệt hoàn tất đóng. Số tiền là mức gross theo biểu phí giả định; phần thuế (nếu có) đã được xác định bằng tax code và chứng từ của fee engine, không tính lại trong case.
6. Khi thu khoản phí đã ghi nhận phải thu, ngân hàng ghi giảm tiền gửi khách hàng và giảm phải thu phí; không ghi nhận thu nhập phí lần thứ hai.
7. Số dư còn lại được chuyển nội bộ sang AC-0820. Không phát sinh phí chuyển số dư trong case.
8. Sau thời điểm AC-0471 được xác nhận CLOSED, khoản incoming chuyển đến tài khoản cũ không được tự động ghi Có vào subledger của tài khoản đã đóng. Nếu tiền đã vào tài khoản thanh toán của ngân hàng, ghi nhận vào suspense liability và xử lý trả lại người gửi theo chính sách case.
9. Khoản tiền đến sau đóng không tự động kích hoạt mở lại AC-0471.
10. Không có khoản vay, thấu chi, cầm cố, phong tỏa pháp lý, lệnh tòa án hoặc nghĩa vụ bảo đảm khác gắn với AC-0471. Quyền yêu cầu đóng và tài khoản thay thế đã được xác minh hợp lệ.

Nếu một ngân hàng có chính sách khác về incoming credit đến muộn, cần thay thế giả định 8–9 bằng quy tắc được phê duyệt và mô tả rõ bút toán tương ứng.

### 1.2. Trạng thái vòng đời đóng tài khoản

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| ACTIVE | Tài khoản đang hoạt động. | Nhận yêu cầu đóng hợp lệ. |
| CLOSURE_REQUESTED | Đã nhận yêu cầu, đang kiểm tra hồ sơ và quyền. | Hồ sơ hợp lệ, chuyển sang kiểm tra nghĩa vụ. |
| CLOSURE_PENDING_RECONCILIATION | Còn hold, lệnh pending, phí phải thu hoặc giao dịch chưa rõ. | Từng ngoại lệ được xử lý và số dư được xác định. |
| CLOSURE_READY | Không còn điều kiện cản trở; đã tính số dư tất toán. | Phê duyệt và thực hiện chuyển số dư cuối. |
| CLOSED | Số dư tài khoản bằng 0 theo quy tắc, không còn hold/nghĩa vụ chưa xử lý và hồ sơ đóng đã hoàn tất. | Trạng thái cuối; incoming muộn xử lý theo luồng riêng. |
| CLOSURE_REJECTED/WITHDRAWN | Yêu cầu bị từ chối hoặc khách rút yêu cầu. | Tài khoản tiếp tục ACTIVE hoặc theo trạng thái đã được phê duyệt. |

Không chuyển trực tiếp từ CLOSURE_REQUESTED sang CLOSED khi còn lệnh pending hoặc hold. Không coi “đã nhận yêu cầu đóng” là “đã đóng tài khoản”.

## 2. Hồ sơ tài khoản và phí còn tồn

### 2.1. Hồ sơ khách hàng

| Hồ sơ | Dữ kiện trong case | Kết quả kiểm tra |
|---|---|---|
| Yêu cầu đóng tài khoản | Văn bản do người đại diện hợp pháp ký ngày 27/11/2026. | Hợp lệ. |
| Mandate/chữ ký | Người ký còn hiệu lực và đủ quyền yêu cầu đóng. | Đạt. |
| Chủ sở hữu tài khoản thay thế | AC-0820 thuộc cùng CIF-ABC-047. | Đạt. |
| Sản phẩm/dịch vụ gắn tài khoản | Không còn thẻ, lệnh định kỳ, direct debit hoặc dịch vụ thu nợ đang hoạt động. | Đạt. |
| Nghĩa vụ bảo đảm | Không có hold pháp lý, cầm cố hoặc bảo lãnh còn hiệu lực trên AC-0471. | Đạt. |
| Thông tin liên hệ | Email và số điện thoại đã đăng ký còn hiệu lực. | Dùng để thông báo kết quả. |

Hồ sơ pháp lý và mandate chỉ chứng minh người yêu cầu có quyền yêu cầu đóng. Chúng không chứng minh tài khoản đã hết nghĩa vụ tài chính. Ngân hàng vẫn phải kiểm tra giao dịch, hold, phí và số dư.

### 2.2. Các khoản phí quản lý chưa thu

Ba kỳ phí đã được đánh giá theo biểu phí và ghi nhận phải thu:

| Fee event ID | Kỳ phí | Ngày đến hạn | Số tiền gross | Trạng thái |
|---|---|---|---:|---|
| FEE-SEP-0471 | 09/2026 | 05/10/2026 | 55.000 | Đã ghi nhận phải thu, chưa thu |
| FEE-OCT-0471 | 10/2026 | 05/11/2026 | 55.000 | Đã ghi nhận phải thu, chưa thu |
| FEE-NOV-0471 | 11/2026 | 25/11/2026 | 55.000 | Đã ghi nhận phải thu, chưa thu |
| **Tổng** | | | **165.000** | **Còn phải thu** |

Các khoản phí này đã được ghi nhận vào tài khoản phải thu phí và doanh thu/thuế tương ứng theo tax code lúc đánh giá phí. Vì vậy, khi thu từ AC-0471, bút toán thu phải giảm khoản phải thu phí. Không tạo doanh thu phí mới lần nữa.

Phí đóng tài khoản FEE-CLOSE-0471 là 110.000 VND, được đánh giá khi chuyển sang bước đóng hoàn tất. Phí này cũng được ghi nhận thành phải thu trước khi thu. Tổng phí cần thu tại thời điểm tất toán là:

\[
165.000+110.000=275.000\ \text{VND}
\]

### 2.3. Vì sao phí tồn không tự động làm giảm ledger?

Số dư tài khoản khách hàng 18.450.000 VND chưa bao gồm khoản phí phải thu 165.000 VND. Phí đã được ghi nhận trên tài khoản phải thu của ngân hàng, chưa có bút toán Ghi Nợ AC-0471. Do đó:

- Ledger AC-0471 vẫn là 18.450.000 VND.
- Phí phải thu trên sổ ngân hàng là 165.000 VND.
- Không được tự trừ 165.000 khỏi ledger khi lập số dư đầu bài.
- Khi thực thu phí, mới ghi Nợ tiền gửi khách hàng và Có phải thu phí.

Nếu một hệ thống hiển thị số dư “sau phí dự kiến”, phải ghi rõ đây là số dư mô phỏng sau nghĩa vụ, không phải ledger đã ghi sổ.

## 3. Lệnh chuyển tiền đi đang pending

### 3.1. Hồ sơ PAY-9910

| Thuộc tính | Giá trị |
|---|---|
| Payment ID | PAY-9910 |
| Message ID đầu | MSG-9910-A |
| Tài khoản nguồn | AC-0471 |
| Người thụ hưởng | Nhà cung cấp M |
| Số tiền | 5.000.000 VND |
| Thời điểm gửi | 27/11/2026 13:40 ICT |
| Phản hồi ngân hàng | ACCEPTED/PROCESSING |
| Hold ID | HOLD-9910 |
| Hold amount | 5.000.000 VND |
| Booking reference | Chưa có tại thời điểm yêu cầu đóng |
| Settlement reference | Chưa có tại thời điểm yêu cầu đóng |

PAY-9910 đã được ngân hàng tiếp nhận và giữ tiền. Tại thời điểm 27/11/2026 13:55, tài khoản có:

| Chỉ tiêu | Số tiền |
|---|---:|
| Ledger balance | 18.450.000 |
| Hold PAY-9910 | 5.000.000 |
| Restriction khác | 0 |
| Eligible overdraft | 0 |
| Available balance | 13.450.000 |

Công thức theo giả định:

\[
Available=Ledger-Holds-Restrictions+EligibleOD
\]

\[
Available=18.450.000-5.000.000=13.450.000
\]

Hold làm giảm số dư khả dụng nhưng chưa làm giảm ledger. Vì vậy, ngân hàng chưa thể xác định số dư cuối để chuyển sang AC-0820.

### 3.2. Quyết định tại thời điểm nhận yêu cầu đóng

Ngày 27/11 lúc 14:00, ngân hàng nhận yêu cầu đóng hợp lệ. Tuy nhiên, PAY-9910 vẫn đang accepted/processing và HOLD-9910 còn hiệu lực.

Quyết định nghiệp vụ:

- Chấp nhận yêu cầu đóng về mặt hồ sơ.
- Chuyển tài khoản sang CLOSURE_PENDING_RECONCILIATION.
- Giữ nguyên hold 5 triệu.
- Không ghi Nợ tài khoản lần nữa.
- Không giải phóng hold chỉ vì khách yêu cầu đóng.
- Không thu số dư cuối cùng và không chuyển AC-0471 sang CLOSED.
- Tra cứu PAY-9910 theo cùng Payment ID và chờ kết quả cuối.

Nếu ngân hàng xác nhận PAY-9910 bị rejected/cancelled, phải kiểm tra không có debit booking rồi mới release hold. Nếu PAY-9910 settled, ghi nhận debit đúng một lần và tiếp tục tính số dư còn lại.

## 4. Dòng thời gian sự kiện

Tình huống được cung cấp theo thứ tự sau:

| Thời điểm ICT | Sự kiện | Bằng chứng/trạng thái |
|---|---|---|
| 27/11/2026 13:40 | ABC gửi PAY-9910 chuyển 5 triệu. | MSG-9910-A. |
| 27/11/2026 13:42 | Ngân hàng accepted và tạo hold. | HOLD-9910 = 5 triệu; chưa có booking. |
| 27/11/2026 13:55 | Snapshot số dư trước yêu cầu đóng. | Ledger 18,45 triệu; available 13,45 triệu. |
| 27/11/2026 14:00 | Ngân hàng nhận yêu cầu đóng. | Hồ sơ và mandate hợp lệ. |
| 27/11/2026 14:10 | Kiểm tra nghĩa vụ. | Phí quản lý còn phải thu 165.000; PAY-9910 pending. |
| 27/11/2026 14:15 | Chuyển trạng thái đóng. | CLOSURE_PENDING_RECONCILIATION. |
| 30/11/2026 09:20 | PAY-9910 được settlement. | Booking BK-9910; debit 5 triệu; hold được tiêu thụ. |
| 30/11/2026 10:00 | Đánh giá phí đóng tài khoản. | FEE-CLOSE-0471 = 110.000; tổng phải thu 275.000. |
| 30/11/2026 10:05 | Thu các khoản phí. | AC-0471 bị ghi Nợ 275.000; phải thu phí giảm về 0. |
| 30/11/2026 14:30 | Chuyển số dư còn lại sang AC-0820. | Transfer CLOSE-XFER-0471 = 13.175.000. |
| 30/11/2026 14:35 | Chuyển nội bộ hoàn tất. | AC-0471 còn 0; AC-0820 tăng 13.175.000. |
| 30/11/2026 14:50 | Ngân hàng của người gửi tạo lệnh chuyển 8 triệu vào AC-0471. | Sender reference IN-8801; thời điểm tạo trước khi đóng. |
| 30/11/2026 15:00 | Đóng tài khoản chính thức. | Trạng thái CLOSED. |
| 30/11/2026 15:20 | Ngân hàng Sao Việt nhận tiền đến sau thời điểm đóng. | AC-0471 đã CLOSED; tiền đã vào nostro; không được ghi Có tài khoản đã đóng. |
| 30/11/2026 15:25 | Ghi nhận khoản tiền chưa phân bổ. | IN-8801 vào incoming suspense liability 8 triệu. |
| 30/11/2026 16:10 | Ngân hàng trả tiền về ngân hàng gửi. | Return reference RT-IN-8801; suspense được tất toán. |

Lưu ý: dòng lệnh của người gửi được tạo lúc 14:50 nhưng ngân hàng nhận chỉ thị/tiền lúc 15:20. Thời điểm người gửi tạo lệnh không đồng nghĩa ngân hàng nhận đã có tiền trước thời điểm AC-0471 đóng. Case quy định căn cứ xử lý là thời điểm ngân hàng nhận và trạng thái tài khoản tại thời điểm nhận.

## 5. Yêu cầu người học

Dựa trên hồ sơ và dòng thời gian, hãy hoàn thành các phần sau:

1. Xác định trạng thái AC-0471 tại từng mốc: khi nhận yêu cầu, khi còn PAY-9910 pending, sau settlement, sau khi thu phí, sau khi chuyển số dư và sau khi đóng.
2. Tính ledger và available tại 27/11 13:55.
3. Xác định điều kiện nào khiến ngân hàng chưa thể đóng ngay ngày 27/11.
4. Tính tổng phí phải thu, số dư còn lại sau PAY-9910 và sau khi thu phí.
5. Xác định số tiền phải chuyển sang AC-0820 để tất toán AC-0471.
6. Lập các bút toán cho PAY-9910, thu phí tồn, phí đóng tài khoản và chuyển số dư.
7. Xác định cách xử lý IN-8801 khi ngân hàng nhận tiền lúc 15:20, sau thời điểm tài khoản đã CLOSED.
8. Lập danh sách đối soát cho khoản tiền đến muộn, nêu bằng chứng, trạng thái, owner, hành động tiếp theo và điều kiện đóng case.
9. Phân biệt trường hợp IN-8801 đến trước thời điểm đóng với trường hợp đến sau thời điểm đóng.
10. Xác định khi nào được phép gửi lệnh mới, khi nào phải tiếp tục tra cứu cùng Payment ID và khi nào không được tự động mở lại tài khoản.
11. Soạn nội dung thông báo cho ABC về việc đóng tài khoản và khoản tiền đến muộn.
12. Nêu các điều kiện nghiệm thu để chứng minh tài khoản đã đóng đúng, không còn số dư/hold/phí tồn và khoản incoming được xử lý không trùng.

Không giả định PAY-9910 thất bại chỉ vì trạng thái ban đầu là processing. Không ghi nhận IN-8801 vào AC-0471 nếu tiền chỉ đến ngân hàng sau khi trạng thái CLOSED đã có hiệu lực theo chính sách case.

## 6. Đối chiếu số dư và kết quả tài chính

### 6.1. Trước khi đóng

Tại 27/11/2026 13:55:

\[
Available=18.450.000-5.000.000=13.450.000
\]

- Ledger AC-0471: 18.450.000 VND.
- Hold: 5.000.000 VND.
- Available: 13.450.000 VND.
- Phí phải thu trên sổ ngân hàng: 165.000 VND.
- Số dư tài khoản không được tự giảm phí tồn trước khi thu.

### 6.2. Sau khi PAY-9910 settlement

Ngày 30/11 lúc 09:20, ngân hàng có booking BK-9910. Hold được chuyển thành debit posted:

\[
Ledger=18.450.000-5.000.000=13.450.000
\]

- Ledger: 13.450.000 VND.
- Hold PAY-9910: 0.
- Available: 13.450.000 VND nếu không có hạn chế khác.
- PAY-9910: SETTLED theo bằng chứng của case.

Không ghi Nợ 5 triệu lần thứ hai khi settlement report đến. Nếu quy trình ghi Nợ khách ở thời điểm accepted trước settlement, bút toán settlement chỉ tất toán clearing; nhưng trong case này mốc ghi Nợ khách được quy định tại 09:20.

### 6.3. Sau khi thu phí tồn và phí đóng

Tổng phí:

\[
FeeTotal=3\times55.000+110.000=275.000
\]

Số dư sau thu phí:

\[
13.450.000-275.000=13.175.000
\]

- Phí quản lý tồn: 165.000 VND.
- Phí đóng tài khoản: 110.000 VND.
- Tổng phí thu: 275.000 VND.
- Fee receivable sau thu: 0 VND.
- Ledger AC-0471: 13.175.000 VND.

### 6.4. Sau khi chuyển số dư cuối sang AC-0820

\[
ClosingBalance=13.175.000-13.175.000=0
\]

AC-0471 còn 0 VND. AC-0820 tăng 13.175.000 VND. Nếu chuyển nội bộ, tổng tiền gửi khách hàng của cùng CIF không đổi bởi riêng bút toán chuyển số dư; chỉ thay đổi tài khoản chứa tiền.

### 6.5. Khoản tiền đến muộn 8 triệu

IN-8801 đến lúc 15:20, sau khi AC-0471 đã CLOSED lúc 15:00. Theo chính sách case:

- Không ghi Có 8 triệu vào AC-0471.
- Không đổi trạng thái tài khoản thành ACTIVE.
- Ghi nhận tiền đã nhận vào incoming suspense liability nếu tiền đã vào nostro.
- Tra cứu người gửi, ngân hàng gửi và return reference.
- Trả tiền về ngân hàng gửi sau khi xác minh.
- Đóng case khi suspense đã về 0 và có bằng chứng tiền rời nostro.

Khoản incoming không làm thay đổi số dư khách hàng của AC-0471. Nếu tiền được trả lại đầy đủ, số dư AC-0471 vẫn là 0 và suspense cũng về 0.

## 7. Bút toán kế toán tham khảo

Tên tài khoản dưới đây là tên mô tả. Mã GL thực tế phải theo chart of accounts của ngân hàng. Các bút toán được trình bày theo góc nhìn sổ ngân hàng.

### 7.1. PAY-9910: ghi Nợ tài khoản khách hàng và ghi nhận clearing

Khi lệnh 5 triệu settlement và đủ điều kiện ghi sổ khách hàng:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng AC-0471 | 5.000.000 | |
| Phải trả thanh toán/clearing outgoing | | 5.000.000 |

Khi clearing được tất toán với tài khoản nostro:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả thanh toán/clearing outgoing | 5.000.000 | |
| Tiền gửi tại ngân hàng thanh toán/nostro | | 5.000.000 |

Hold HOLD-9910 được tiêu thụ/chuyển đổi đúng một lần theo sự kiện posting. Không tạo thêm debit chỉ vì nhận được settlement advice hoặc thông điệp retry.

### 7.2. Thu ba kỳ phí quản lý và phí đóng tài khoản

Tổng fee receivable trước khi thu:

| Fee event | Số tiền gross (VND) |
|---|---:|
| FEE-SEP-0471 | 55.000 |
| FEE-OCT-0471 | 55.000 |
| FEE-NOV-0471 | 55.000 |
| FEE-CLOSE-0471 | 110.000 |
| **Tổng** | **275.000** |

Khi thu phí từ AC-0471:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng AC-0471 | 275.000 | |
| Phải thu phí khách hàng | | 275.000 |

Bút toán thu chỉ giảm phải thu phí. Doanh thu và nghĩa vụ thuế đã được ghi nhận khi fee event được đánh giá theo giả định case. Không ghi Có thu nhập phí lần hai khi thu tiền.

Nếu một trong các fee event chưa từng được ghi nhận phải thu, phải đánh giá và hạch toán theo thời điểm phát sinh trước khi thu. Không dùng bút toán thu phí để che việc thiếu bước đánh giá phí.

### 7.3. Chuyển số dư còn lại sang tài khoản thay thế

AC-0471 chuyển 13.175.000 VND sang AC-0820 cùng CIF:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng AC-0471 | 13.175.000 | |
| Tiền gửi thanh toán khách hàng AC-0820 | | 13.175.000 |

Sau posting:

- AC-0471: 0 VND.
- AC-0820: tăng 13.175.000 VND.
- Transfer CLOSE-XFER-0471: POSTED/SETTLED theo trạng thái nội bộ của case.
- Không tạo phí chuyển số dư vì case giả định miễn khoản phí này.

### 7.4. IN-8801: tiền đến sau khi tài khoản đã đóng

Giả sử 8 triệu đã vào tài khoản nostro của ngân hàng nhưng tài khoản thụ hưởng AC-0471 đã CLOSED. Ngân hàng không ghi Có vào tài khoản khách hàng đã đóng; khoản tiền được ghi nhận tạm vào suspense liability:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi tại ngân hàng thanh toán/nostro | 8.000.000 | |
| Phải trả tiền nhận chưa phân bổ/incoming suspense | | 8.000.000 |

Khi xác minh và trả lại ngân hàng gửi:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả tiền nhận chưa phân bổ/incoming suspense | 8.000.000 | |
| Tiền gửi tại ngân hàng thanh toán/nostro | | 8.000.000 |

Sau return:

- Incoming suspense: 0 VND.
- Nostro tăng khi nhận và giảm khi trả; tác động ròng của khoản 8 triệu bằng 0.
- AC-0471: vẫn CLOSED, số dư 0.
- Không tạo customer deposit liability mới trên AC-0471.
- Không tự động mở lại tài khoản.

Nếu ngân hàng nhận được thông điệp từ chối trước khi tiền vào nostro, có thể không phát sinh hai bút toán suspense ở trên. Phải dùng đúng bằng chứng settlement và sơ đồ kế toán thực tế.

## 8. Danh sách đối soát và hồ sơ đóng

Mỗi sự kiện tài chính phải liên kết được với tài khoản, fee event, payment ID hoặc closure event tương ứng.

### 8.1. Danh sách đối soát mẫu

| Case ID | Đối tượng | Số tiền | Trạng thái | Bằng chứng | Hành động/điều kiện đóng |
|---|---|---:|---|---|---|
| CLS-0471 | Yêu cầu đóng AC-0471 | — | CLOSURE_PENDING_RECONCILIATION rồi CLOSED | Hồ sơ yêu cầu, mandate, checklist đóng | Đóng sau khi mọi điều kiện và số dư được xác nhận. |
| PAY-9910 | Chuyển tiền đi | 5.000.000 | SETTLED | Payment ID, HOLD-9910, BK-9910, settlement reference | Một debit; hold về 0; clearing tất toán. |
| FEE-0471 | Ba kỳ phí quản lý | 165.000 | COLLECTED | FEE-SEP/OCT/NOV, receivable ledger, debit reference | Phải thu về 0; không thu lại. |
| FEE-CLOSE-0471 | Phí đóng tài khoản | 110.000 | COLLECTED | Fee assessment, approval, debit reference | Thu đúng một lần; phải thu về 0. |
| CLOSE-XFER-0471 | Chuyển số dư còn lại | 13.175.000 | SETTLED | Journal, AC-0820 credit reference | AC-0471 bằng 0; AC-0820 tăng đúng số tiền. |
| IN-8801 | Tiền đến sau đóng | 8.000.000 | SUSPENSE rồi RETURNED | Incoming message, nostro statement, suspense journal, RT-IN-8801 | Suspense về 0; không ghi Có AC-0471; giữ tài khoản CLOSED. |

### 8.2. Hồ sơ tối thiểu để đóng AC-0471

- Yêu cầu đóng và bằng chứng người ký có thẩm quyền.
- Kết quả kiểm tra mandate và chủ sở hữu.
- Kết quả rà soát sản phẩm/dịch vụ gắn tài khoản.
- Danh sách hold, phong tỏa và lệnh pending tại thời điểm kiểm tra.
- Kết quả cuối PAY-9910 và booking/settlement reference.
- Danh sách fee event tồn, fee assessment và bằng chứng thu.
- Phê duyệt/ghi nhận phí đóng tài khoản.
- Tính toán số dư cuối.
- Chỉ thị chuyển số dư và xác nhận AC-0820 nhận tiền.
- Ledger/available cuối bằng 0 theo quy tắc.
- Xác nhận không còn hold hoặc debit pending.
- Thời điểm đóng hiệu lực và người thực hiện/kiểm tra.
- Thông báo kết quả cho khách hàng.

### 8.3. Hồ sơ riêng cho incoming muộn

- Incoming ID IN-8801.
- Tài khoản thụ hưởng được ghi trong thông điệp.
- Thời điểm sender tạo lệnh và thời điểm ngân hàng nhận.
- Trạng thái AC-0471 tại thời điểm ngân hàng nhận.
- Giá trị, đồng tiền, sender bank reference và nostro reference.
- Suspense journal ID.
- Lý do không phân bổ vào tài khoản đã đóng.
- Return reference và bằng chứng tiền rời nostro.
- Kết quả suspense reconciliation.
- Thông báo cho khách hàng theo kênh đã đăng ký.

Không gộp incoming muộn vào hồ sơ đóng cũ mà làm mất mốc thời gian. Nên liên kết IN-8801 với CIF và closure case CLS-0471 nhưng quản lý nó như một case đối soát riêng.

## 9. Nhánh xử lý nếu tiền đến trước thời điểm đóng

Trong case chính, ngân hàng nhận tiền lúc 15:20, sau khi AC-0471 đóng lúc 15:00. Nếu ngân hàng nhận tiền trước thời điểm đóng hiệu lực, cách xử lý thay đổi.

Giả sử IN-8801 được ngân hàng nhận lúc 14:55, khi AC-0471 vẫn ở trạng thái CLOSURE_READY nhưng chưa CLOSED:

1. Ngân hàng phải kiểm tra incoming credit theo tài khoản và trạng thái tại 14:55.
2. Theo quy tắc case, tài khoản vẫn nhận credit trong thời gian closure pending.
3. Ghi Có 8 triệu vào AC-0471 theo booking/value date hợp lệ.
4. Hủy bước chốt số dư đã tính trước đó và tính lại final balance.
5. Nếu 13.175.000 đã được chuyển sang AC-0820 lúc 14:30, số dư 8 triệu đến sau phải được xử lý bằng một lần chuyển bổ sung sau khi xác nhận.
6. Chỉ chuyển trạng thái CLOSED khi AC-0471 bằng 0 và không còn giao dịch/hold chưa rõ.

Nếu incoming 8 triệu được ghi Có trước khi chuyển số dư cuối, số tiền chuyển sang AC-0820 sẽ là:

\[
13.175.000+8.000.000=21.175.000\ \text{VND}
\]

Nếu số dư 13.175.000 đã chuyển lúc 14:30, sau đó incoming 8 triệu được ghi Có lúc 14:55, cần thực hiện một transfer bổ sung 8 triệu hoặc phương án tất toán được phê duyệt. Không đóng tài khoản lúc 15:00 với ledger còn 8 triệu.

### 9.1. Nếu incoming đến sau đóng nhưng khách yêu cầu giữ tiền

Theo chính sách case, ngân hàng vẫn giữ AC-0471 ở trạng thái CLOSED. Khách hàng có thể cung cấp chỉ thị hợp lệ để ngân hàng chuyển khoản suspense sang AC-0820 nếu chính sách và quy định cho phép, hoặc ngân hàng trả lại người gửi. Nếu chuyển sang AC-0820, bút toán là:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Incoming suspense liability | 8.000.000 | |
| Tiền gửi thanh toán khách hàng AC-0820 | | 8.000.000 |

Đây là một nhánh thay thế cho việc return, không được vừa chuyển sang AC-0820 vừa trả lại ngân hàng gửi cùng một khoản 8 triệu.

### 9.2. Nếu ngân hàng chưa nhận được tiền

Nếu người gửi chỉ thông báo đã lập lệnh nhưng ngân hàng Sao Việt chưa nhận tiền và không có settlement/nostro evidence, không ghi nhận suspense liability. Chỉ lưu thông tin tra cứu nếu cần. Không tạo bút toán tiền vào khi chưa có dòng tiền hoặc nghĩa vụ phải trả được xác nhận.

## 10. Thông báo cho khách hàng

### 10.1. Thông báo nhận yêu cầu đóng

Nội dung nên xác nhận ngân hàng đã nhận yêu cầu, hồ sơ hợp lệ và tài khoản đang chờ xử lý các nghĩa vụ còn lại. Không xác nhận đã đóng khi PAY-9910 còn pending.

Ví dụ:

> Ngân hàng đã tiếp nhận yêu cầu đóng tài khoản AC-0471 của Công ty ABC ngày 27/11/2026. Yêu cầu đang được xử lý do còn một giao dịch chuyển tiền đang chờ kết quả và các khoản phí chưa thu. Tài khoản chưa được đóng chính thức. Ngân hàng sẽ cập nhật sau khi các khoản này được đối soát và số dư cuối được tất toán.

### 10.2. Thông báo đóng hoàn tất

Sau khi PAY-9910 settled, phí đã thu, số dư 13.175.000 được chuyển sang AC-0820 và AC-0471 bằng 0:

> Tài khoản AC-0471 của Công ty ABC đã được đóng hiệu lực lúc 15:00 ngày 30/11/2026. Các khoản phí đến hạn đã được thu theo biểu phí và số dư còn lại 13.175.000 VND đã được chuyển sang tài khoản thay thế AC-0820. Vui lòng ngừng sử dụng thông tin AC-0471 cho các giao dịch mới.

### 10.3. Thông báo về khoản tiền đến sau đóng

Ví dụ:

> Sau thời điểm đóng AC-0471, ngân hàng nhận được khoản chuyển đến 8.000.000 VND có tham chiếu IN-8801 vào ngày 30/11/2026. Do tài khoản đã đóng trước thời điểm ngân hàng nhận khoản tiền, giao dịch không được ghi Có vào AC-0471. Khoản tiền đã được ghi nhận để tra soát và được trả lại ngân hàng gửi theo tham chiếu RT-IN-8801. Tài khoản AC-0471 vẫn giữ trạng thái đã đóng.

Thông báo chỉ được gửi sau khi có bằng chứng return. Nếu tiền mới vào suspense nhưng chưa trả, phải nói đang tra soát/đang chờ xử lý; không thông báo đã hoàn.

## 11. Ngoại lệ và cách xử lý

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| PAY-9910 timeout nhưng ngân hàng đã accepted | Gửi lại lệnh gây debit trùng. | Tra cứu cùng Payment ID; giữ hold và không tạo payment mới. |
| PAY-9910 rejected nhưng hold chưa release | Available bị giảm dù lệnh đã bị từ chối. | Xác nhận rejection, giải phóng hold theo quyền và kiểm tra available. |
| PAY-9910 debit posted nhưng clearing chưa settled | Đóng tài khoản khi nghĩa vụ thanh toán còn mở. | Giữ closure pending cho đến khi đạt điều kiện đóng theo chính sách. |
| Phí tồn chưa ghi nhận phải thu | Thu phí không có căn cứ hoặc ghi nhận sai kỳ. | Xác minh fee event, đánh giá và ghi nhận phải thu đúng kỳ trước khi thu. |
| Phí đã thu nhưng fee receivable chưa giảm | Phải thu bị treo và có nguy cơ thu lần hai. | Ghép debit với fee event, cập nhật receivable và đối soát GL. |
| Thu phí hai lần do batch retry | Khách bị trừ hai lần. | Giữ một fee event, xác minh debit trùng và hoàn/đảo theo phê duyệt. |
| Phí đóng tài khoản bị thu nhưng yêu cầu đóng bị từ chối | Khách bị thu phí không đúng điều kiện. | Xác định điều khoản hoàn phí và tạo refund event nếu đủ căn cứ. |
| Số dư còn lại không đủ trả phí | Tài khoản âm hoặc phí còn treo sau đóng. | Không đóng hoàn tất; xử lý khoản phải thu/thu bổ sung theo hợp đồng và chính sách. |
| Có hold pháp lý hoặc cầm cố | Chuyển tiền trái nghĩa vụ bảo đảm. | Dừng đóng, xác minh giải chấp/giải tỏa và thẩm quyền. |
| Incoming đến trước thời điểm đóng | Bỏ sót credit trong số dư cuối. | Ghi Có tài khoản đang closure pending, tính lại final balance. |
| Incoming đến sau thời điểm đóng | Ghi Có vào tài khoản đã đóng hoặc tự mở lại. | Ghi suspense nếu đã nhận tiền; return hoặc chuyển theo chỉ thị hợp lệ. |
| Incoming value date trước nhưng received time sau đóng | Nhầm ngày giá trị với thời điểm ngân hàng nhận. | Lưu riêng value date/received time; áp dụng chính sách late incoming credit và có phê duyệt. |
| Người gửi retry cùng IN-8801 | Ghi nhận suspense hai lần hoặc return hai lần. | Nhận diện cùng incoming reference; một lần ghi nhận và một kết quả return. |
| Hai incoming độc lập cùng số tiền | Gộp nhầm hai khoản tiền hợp lệ. | Đối chiếu từng bank reference, sender và message ID. |
| AC-0820 không thuộc cùng CIF | Chuyển số dư sai chủ thể. | Dừng chuyển; xác minh chủ tài khoản và chỉ thị mới. |
| Chuyển số dư cuối timeout | Không rõ tiền đã chuyển hay chưa. | Tra cứu transfer ID/booking; không gửi transfer mới trước khi kết luận. |
| Đã chuyển số dư nhưng tài khoản chưa CLOSED | Hồ sơ và số dư không đồng bộ. | Hoàn tất kiểm tra hold/fee/pending, sau đó ghi nhận trạng thái đóng đúng thời điểm. |
| Đã CLOSED nhưng còn ledger balance | Tài khoản đóng không đúng điều kiện. | Mở case điều chỉnh; không tự đổi status thành active hoặc xóa số dư. |
| Batch đóng tài khoản chạy lại | Chuyển số dư/thu phí/đóng tài khoản hai lần. | Kiểm tra closure event ID và journal; tiếp tục từ checkpoint. |
| Thông báo đã đóng gửi trước khi hoàn tất | Khách sử dụng thông tin sai hoặc hiểu nhầm. | Đính chính, lưu audit và chỉ gửi xác nhận cuối sau khi đủ điều kiện. |

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận đóng tài khoản có phí tồn và tiền đến muộn. Số tiền và thời điểm dùng đúng theo case; biểu phí, tax code và quy tắc return thực tế phải theo sản phẩm được triển khai.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Nhận yêu cầu đóng với người ký đủ thẩm quyền. | Tạo closure case, lưu hồ sơ/mandate và chuyển CLOSURE_REQUESTED. |
| AC-02 | Tài khoản còn PAY-9910 accepted và hold 5 triệu. | Chuyển CLOSURE_PENDING_RECONCILIATION; không đóng tài khoản. |
| AC-03 | Ledger 18,45 triệu, hold 5 triệu, không có restriction/OD. | Available bằng 13,45 triệu; ledger không bị giảm bởi hold. |
| AC-04 | Ba kỳ phí quản lý 55.000 mỗi kỳ đã ghi nhận phải thu. | Tổng receivable là 165.000; chưa tự trừ khỏi ledger. |
| AC-05 | PAY-9910 timeout nhưng cùng Payment ID được tra cứu lại. | Không tạo debit/hold mới; tiếp tục tra cứu giao dịch gốc. |
| AC-06 | PAY-9910 settlement thành công với booking BK-9910. | Ghi Nợ khách 5 triệu đúng một lần; hold về 0; clearing được tất toán. |
| AC-07 | PAY-9910 bị rejected thay vì settled. | Không ghi Nợ khách; release hold sau xác nhận cuối; tính lại số dư trước khi đóng. |
| AC-08 | Phí đóng tài khoản 110.000 được đánh giá. | Tạo fee event riêng, đúng biểu phí và tax code; không thu trước khi có căn cứ. |
| AC-09 | Thu ba kỳ phí tồn và phí đóng, tổng 275.000. | Ghi Nợ AC-0471 275.000 và giảm fee receivable tương ứng. |
| AC-10 | Thu khoản phí đã ghi nhận phải thu. | Không ghi nhận thu nhập phí lần hai. |
| AC-11 | Sau PAY-9910 và thu phí, số dư còn lại. | Ledger AC-0471 bằng 13.175.000 VND. |
| AC-12 | Chuyển số dư cuối sang AC-0820 cùng CIF. | Ghi Nợ AC-0471, Ghi Có AC-0820 13.175.000; không sai chủ thể. |
| AC-13 | Sau chuyển số dư, tài khoản nguồn không còn hold/phí/pending. | Ledger và available AC-0471 bằng 0; điều kiện đóng được đánh giá lại. |
| AC-14 | Hoàn tất đóng lúc 15:00 ngày 30/11. | Ghi closure event, status CLOSED và lưu người/thời điểm xác nhận. |
| AC-15 | Người gửi tạo IN-8801 lúc 14:50 nhưng ngân hàng nhận lúc 15:20. | Phân loại incoming nhận sau thời điểm đóng; không chỉ dựa vào thời điểm người gửi tạo lệnh. |
| AC-16 | IN-8801 8 triệu đã vào nostro sau khi AC-0471 CLOSED. | Ghi Nợ nostro, Có incoming suspense; không ghi Có AC-0471. |
| AC-17 | IN-8801 được return đầy đủ 8 triệu. | Ghi Nợ suspense, Có nostro; suspense về 0 và có return reference. |
| AC-18 | Tiền đến sau đóng và đã được return. | AC-0471 vẫn CLOSED; không tự động reopen. |
| AC-19 | IN-8801 đến trước thời điểm đóng hiệu lực. | Ghi Có vào tài khoản còn closure pending, tính lại số dư cuối và chỉ đóng sau khi tất toán. |
| AC-20 | Incoming đến sau khi đã chuyển số dư cuối nhưng trước khi đóng hiệu lực. | Dừng xác nhận CLOSED, ghi nhận credit hợp lệ và chuyển bổ sung số dư trước khi đóng. |
| AC-21 | Incoming chưa vào ngân hàng, chỉ có thông tin người gửi đã tạo lệnh. | Không tạo suspense journal khi chưa có bằng chứng tiền nhận/settlement. |
| AC-22 | Incoming có value date trước nhưng received time sau đóng. | Lưu riêng hai mốc; xử lý theo chính sách late incoming, không tự ghi Có tài khoản đóng. |
| AC-23 | Hai thông điệp retry cùng incoming reference. | Một khoản suspense/return về mặt kinh tế; không ghi nhận tiền hai lần. |
| AC-24 | Hai incoming reference độc lập cùng số tiền. | Đối chiếu và xử lý riêng; không gộp chỉ theo số tiền/người gửi. |
| AC-25 | Chuyển số dư cuối bị timeout. | Tra cứu cùng transfer ID/booking; không tạo lệnh chuyển mới khi chưa rõ. |
| AC-26 | Batch đóng tài khoản chạy lại sau khi đã ghi journal. | Không thu phí/chuyển số dư/đóng tài khoản lần hai. |
| AC-27 | Phát hiện còn hold hoặc debit pending trước thời điểm đóng. | Không chuyển CLOSURE_READY/CLOSED; tiếp tục reconciliation. |
| AC-28 | Phát hiện AC-0820 không thuộc cùng CIF hoặc chỉ thị không hợp lệ. | Dừng chuyển số dư; yêu cầu xác minh/chỉ thị hợp lệ. |
| AC-29 | Đóng tài khoản thành công và gửi thông báo khách hàng. | Thông báo số dư chuyển, phí đã thu, thời điểm đóng và hướng dẫn ngừng dùng số tài khoản cũ. |
| AC-30 | Đóng case cuối cùng. | Có hồ sơ, fee events, payment/booking, journal, số dư 0, hold 0, incoming suspense/return khớp, owner và resolution reference. |

## 13. Kết quả đối chiếu tham khảo

Phần này dùng để tự kiểm tra phép tính và kết luận sau khi người học hoàn thành yêu cầu ở mục 5.

### 13.1. Kết quả số dư

| Mốc | Ledger AC-0471 | Hold | Available | Phí phải thu còn lại |
|---|---:|---:|---:|---:|
| 27/11 13:55 | 18.450.000 | 5.000.000 | 13.450.000 | 165.000 |
| 30/11 09:20 sau PAY-9910 | 13.450.000 | 0 | 13.450.000 | 165.000 |
| 30/11 10:05 sau thu phí | 13.175.000 | 0 | 13.175.000 | 0 |
| 30/11 14:35 sau chuyển số dư | 0 | 0 | 0 | 0 |
| 30/11 15:00 sau đóng | 0 | 0 | 0 | 0 |
| 30/11 15:25 sau khi IN-8801 vào suspense | 0 | 0 | 0 | 0 |
| 30/11 16:10 sau return IN-8801 | 0 | 0 | 0 | 0 |

Khoản incoming 8 triệu không xuất hiện trong ledger AC-0471 vì được nhận sau khi tài khoản đã đóng và được xử lý qua suspense/return theo chính sách case.

### 13.2. Đối chiếu tổng dòng tiền trên tài khoản

\[
18.450.000-5.000.000-275.000-13.175.000=0
\]

Các cấu phần:

- Số dư ban đầu: 18.450.000 VND.
- PAY-9910: 5.000.000 VND.
- Phí tồn và phí đóng: 275.000 VND.
- Chuyển số dư sang AC-0820: 13.175.000 VND.
- Số dư AC-0471 sau đóng: 0 VND.

Phí 275.000 là khoản phải thu được thu từ tài khoản; không cộng thêm vào thu nhập lần nữa khi collection. Khoản 8 triệu đến muộn là giao dịch riêng và không được cộng vào phép tính đóng AC-0471 trong nhánh chính.

### 13.3. Trạng thái cuối của các case

| Case | Trạng thái cuối | Điều kiện đã đạt |
|---|---|---|
| CLS-0471 | CLOSED | Hồ sơ hợp lệ, PAY-9910 resolved, fee receivable 0, ledger/available 0, closure event hoàn tất. |
| PAY-9910 | SETTLED | Một debit 5 triệu, một hold được tiêu thụ, clearing reference khớp. |
| FEE-0471 | COLLECTED | Ba fee event tổng 165.000 đã thu, receivable giảm đúng. |
| FEE-CLOSE-0471 | COLLECTED | Phí đóng 110.000 được đánh giá và thu đúng một lần. |
| CLOSE-XFER-0471 | SETTLED | 13.175.000 được ghi Nợ AC-0471 và Ghi Có AC-0820. |
| IN-8801 | RETURNED | 8 triệu được ghi nhận suspense và trả về đầy đủ; AC-0471 không reopen. |

## 14. Checklist trước khi xác nhận đóng tài khoản

- Yêu cầu đóng có chữ ký/người đại diện hợp lệ không?
- Mandate có còn hiệu lực và đủ quyền không?
- Tài khoản có khoản vay, thấu chi, cầm cố, phong tỏa hoặc nghĩa vụ bảo đảm không?
- Có thẻ, direct debit, lệnh định kỳ, sweep hoặc dịch vụ thu nợ đang hoạt động không?
- Có lệnh outgoing accepted/processing hoặc hold chưa xử lý không?
- Có giao dịch timeout/unknown chưa được tra cứu không?
- Có incoming credit đã được ngân hàng nhận nhưng chưa ghi Có không?
- Ledger và available đã được đối chiếu riêng chưa?
- Phí tồn có fee event và căn cứ biểu phí không?
- Phí đã ghi nhận phải thu có bị thu/ghi nhận doanh thu trùng không?
- Phí đóng đã được đánh giá đúng thời điểm và thẩm quyền chưa?
- Tax code và cách tách phí/thuế có đúng không?
- PAY-9910 đã có trạng thái cuối, booking và settlement reference chưa?
- Hold đã được tiêu thụ hoặc release đúng chưa?
- Số dư sau phí đã được tính lại chưa?
- Tài khoản thay thế có đúng CIF/chủ sở hữu và có chỉ thị chuyển hợp lệ không?
- Transfer số dư cuối đã posted/settled chưa?
- AC-0471 đã có ledger 0, available 0 và hold 0 chưa?
- Có pending debit/credit hoặc clearing chưa đối soát không?
- Thời điểm CLOSED có sau mọi điều kiện hoàn tất không?
- Có lưu closure event, người thực hiện và người kiểm tra không?
- Incoming đến sau đóng có được tách khỏi customer subledger không?
- Suspense incoming có owner, tuổi khoản và return reference không?
- Có phân biệt received time với sender initiated time/value date không?
- Thông báo khách hàng có đúng trạng thái và đúng thời điểm không?

Đóng tài khoản chỉ hoàn tất khi hồ sơ và quyền hợp lệ, mọi giao dịch đi/đến đã được phân loại, hold và phí đã xử lý, số dư cuối được tất toán và tài khoản không còn nghĩa vụ chưa giải quyết. Trong case này, AC-0471 chỉ được đóng sau khi PAY-9910 settlement, thu 275.000 VND phí và chuyển 13.175.000 VND sang AC-0820. IN-8801 được ngân hàng nhận sau thời điểm đóng nên đi vào suspense rồi được trả lại; nó không làm phát sinh số dư trên tài khoản đã đóng và không tự động mở lại tài khoản.

