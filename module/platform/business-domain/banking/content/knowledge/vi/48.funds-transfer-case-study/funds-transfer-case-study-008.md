# Tái lập bút toán khi kết quả thành công đến sau quyết định hoàn tiền

Một lệnh chuyển tiền liên ngân hàng có thể đã được ghi Nợ tại ngân hàng khởi tạo và được ngân hàng nhận quyết toán, nhưng phản hồi cuối từ đối tác đến chậm. Trong thời gian chưa biết kết quả, ngân hàng có thể quyết định hoàn tạm tiền cho khách hàng theo chính sách xử lý giao dịch chưa rõ kết quả. Nếu sau đó đối tác xác nhận lệnh gốc đã thành công, ngân hàng phải tái lập đúng chuỗi bút toán: tất toán clearing theo bằng chứng settlement, chuyển khoản hoàn tạm sang khoản phải thu khách hàng nếu có quyền thu hồi, rồi thu hồi theo thỏa thuận và thẩm quyền.

Điểm cần giữ nhất quán là giao dịch gốc, quyết định hoàn tiền, bút toán hoàn tạm và giao dịch thu hồi là các sự kiện riêng. Kết quả thành công đến muộn không tạo một lệnh chuyển mới và cũng không cho phép xóa bút toán hoàn tạm đã ghi. Ngân hàng phải nối từng sự kiện bằng mã tham chiếu, dựng lại số dư theo thời gian và xác định rõ căn cứ được phép ghi Nợ lại tài khoản khách hàng.

Tình huống dưới đây giả định khoản hoàn ban đầu là khoản ghi Có tạm thời theo điều khoản đã công bố, khách hàng đã được thông báo và hợp đồng cho phép ngân hàng thu hồi khoản ghi Có tạm nếu sau đó xác minh lệnh gốc đã thành công. Nếu khoản hoàn là quyết định cuối cùng, không có quyền thu hồi hoặc không có căn cứ pháp lý để ghi Nợ lại, ngân hàng không được tự động trừ tiền khách hàng; phải xử lý theo quy trình khiếu nại, tổn thất vận hành và chính sách kế toán áp dụng.

## 1. Mục tiêu thực hành

Từ hồ sơ tình huống, hãy:
- Dựng lại số dư tài khoản khách hàng sau từng sự kiện.
- Phân biệt trạng thái giao dịch gốc với trạng thái yêu cầu hoàn tạm và thu hồi.
- Xác định bút toán khi ghi Nợ lệnh gốc, ghi Có hoàn tạm và nhận kết quả thành công muộn.
- Tất toán clearing và ghi giảm tài khoản Nostro theo xác nhận settlement.
- Tái phân loại khoản hoàn tạm thành phải thu khách hàng khi có căn cứ thu hồi.
- Ghi nhận thu hồi theo đúng số dư khả dụng và quyền được ủy quyền.
- Chứng minh không ghi Nợ hai lần cho cùng lệnh và không nhầm lệnh mới độc lập với retry.
- Đối soát sổ phụ khách hàng, GL, clearing, Nostro và dữ liệu đối tác.

## 2. Phạm vi và giả định của tình huống

Ngân hàng A phục vụ khách hàng An. An có tài khoản thanh toán A-001 bằng VND. Người thụ hưởng B có tài khoản tại ngân hàng P. Nhà cung cấp Q có tài khoản tại ngân hàng A.

| Thông tin | Giá trị |
|---|---:|
| Số dư sổ A-001 lúc 08:00 | 150.000.000 đồng |
| Phong tỏa/khoản giữ ban đầu | 0 đồng |
| Hạn mức thấu chi | Không có |
| Lệnh gốc TRF-501 chuyển cho B | 40.000.000 đồng |
| Phí và thuế TRF-501 | Miễn phí trong tình huống |
| Khoản hoàn tạm RF-501 | 40.000.000 đồng |
| Lệnh độc lập TRF-502 chuyển cho Q | 70.000.000 đồng |
| Phí và thuế TRF-502 | Miễn phí trong tình huống |

Giả định nghiệp vụ:
- Tất cả số tiền bằng VND.
- Không có giao dịch khác ngoài các sự kiện nêu trong bài.
- TRF-501 đã được xác thực, ngân hàng A ghi Nợ khách hàng và ghi Có phải trả thanh toán/clearing trước khi kênh timeout.
- Khách hàng gửi lại TRF-501 cùng mã và cùng nội dung; đây là retry để tra cứu, không phải lệnh mới.
- Sau thời gian tra soát theo SLA, ngân hàng phê duyệt và đã ghi Có tạm 40 triệu cho An qua RF-501.
- Điều khoản tài khoản cho phép thu hồi khoản ghi Có tạm nếu lệnh gốc được xác minh thành công; việc thu hồi vẫn phải có hồ sơ, thông báo và phê duyệt theo chính sách.
- TRF-502 là lệnh độc lập: mã riêng, chỉ thị riêng, xác thực riêng và người nhận khác.
- TRF-502 được thực hiện sau khi An đã nhận khoản hoàn tạm.
- Đối tác P xác nhận TRF-501 đã quyết toán và ghi Có người thụ hưởng B; sự kiện settlement thực tế xảy ra lúc 09:25 nhưng báo cáo chính thức chỉ đến ngân hàng A lúc 13:00.
- Khi nhận xác nhận, ngân hàng A tất toán clearing của TRF-501 và ghi giảm tài sản Nostro.
- Trong kịch bản chính, sau khi ghi nhận TRF-502, An vẫn có đủ số dư để thu hồi toàn bộ 40 triệu.
- Không tính phí, thuế, lãi hoặc bồi thường để tập trung vào bút toán gốc và khoản hoàn tạm.

## 3. Dòng thời gian và hồ sơ sự kiện

| Thời điểm | Mã/sự kiện | Dữ liệu nhận được | Trạng thái nghiệp vụ |
|---|---|---|---|
| 08:00 | Số dư đầu kỳ | A-001 có 150.000.000 đồng. | Số dư sổ và khả dụng bằng nhau. |
| 09:00 | TRF-501 | An chuyển 40.000.000 đồng cho B tại P; ngân hàng A ghi Nợ A-001 và Có clearing. | Đã ghi Nợ tại ngân hàng A; chờ kết quả đối tác. |
| 09:01 | Timeout TRF-501 | Kênh không nhận được phản hồi cuối. | Unknown/pending; không kết luận thất bại. |
| 09:03 | Retry TRF-501 | Cùng mã và payload gốc được gửi lại. | Tra cứu giao dịch gốc; không tạo thêm bút toán. |
| 09:25 | Settlement tại P | P thực hiện quyết toán và ghi Có tài khoản B. | TRF-501 thực tế đã thành công; ngân hàng A chưa nhận báo cáo cuối. |
| 10:00 | Quyết định RF-501 | Sau SLA tra soát, ngân hàng duyệt hoàn tạm 40.000.000 đồng. | Được duyệt hoàn tạm, chưa đủ bằng chứng kết luận giao dịch gốc thất bại. |
| 10:05 | Ghi Có RF-501 | Ngân hàng A ghi Có tạm 40.000.000 đồng vào A-001. | Khách hàng đã nhận khoản hoàn tạm; khoản phải theo dõi chờ kết quả. |
| 11:00 | TRF-502 | An chuyển độc lập 70.000.000 đồng cho Q tại ngân hàng A. | Giao dịch nội bộ mới, được xác thực và ghi sổ riêng. |
| 13:00 | Báo cáo P đến | Báo cáo settlement và sao kê Nostro xác nhận TRF-501 đã quyết toán lúc 09:25. | Kết quả thành công của lệnh gốc đến sau quyết định hoàn tạm. |
| 13:15 | REC-501 | Sau thông báo và phê duyệt, ngân hàng thu hồi khoản hoàn tạm 40.000.000 đồng từ A-001. | Khoản phải thu do hoàn tạm được tất toán. |

Điểm thời gian cần phân biệt:
- 09:25 là thời điểm settlement thực tế theo dữ liệu đối tác.
- 13:00 là thời điểm ngân hàng A nhận được bằng chứng settlement.
- 10:00 là thời điểm ra quyết định hoàn tạm dựa trên dữ liệu có sẵn lúc đó.
- Quyết định hoàn tạm không thay đổi sự kiện settlement đã xảy ra tại P.
- TRF-501 không trở thành giao dịch thất bại chỉ vì ngân hàng A đã tạm ghi Có tiền cho An.

## 4. Bài toán cần giải

Hãy tự lập bảng số dư và bút toán trước khi xem phần tự đối chiếu.

### 4.1. Bảng số dư cần hoàn thiện

| Sự kiện | Phát sinh A-001 | Số dư A-001 sau sự kiện | Clearing còn phải trả | Khoản hoàn tạm chờ xử lý | Phải thu khách hàng |
|---|---:|---:|---:|---:|---:|
| Đầu kỳ | | | | | |
| Ghi Nợ TRF-501 | | | | | |
| Retry TRF-501 | | | | | |
| Ghi Có hoàn tạm RF-501 | | | | | |
| Ghi Nợ TRF-502 | | | | | |
| Nhận kết quả settlement TRF-501 | | | | | |
| Tái phân loại khoản hoàn tạm | | | | | |
| Thu hồi REC-501 | | | | | |

### 4.2. Câu hỏi nghiệp vụ

1. Sau khi ghi Nợ TRF-501, số dư A-001 còn bao nhiêu và clearing tăng bao nhiêu?
2. Retry TRF-501 có tạo thêm lần ghi Nợ hoặc khoản phải trả không?
3. Sau khi RF-501 được ghi Có tạm, số dư A-001 thay đổi thế nào?
4. TRF-502 có phải retry của TRF-501 không? Vì sao?
5. Sau TRF-502, số dư A-001 còn bao nhiêu?
6. Báo cáo P đến lúc 13:00 xác nhận điều gì? Vì sao không thể dùng thời điểm nhận báo cáo thay cho thời điểm settlement thực tế?
7. Khi biết TRF-501 thành công, clearing và Nostro phải được hạch toán thế nào?
8. Khoản hoàn tạm RF-501 phải được xử lý ra sao để không ghi Có khách hàng thêm lần nữa?
9. Căn cứ nào cho phép ghi Nợ thu hồi 40 triệu từ A-001?
10. Nếu An chỉ còn 25 triệu khả dụng hoặc không có quyền thu hồi theo hợp đồng, ngân hàng phải xử lý thế nào?
11. Trạng thái cuối của TRF-501, RF-501, TRF-502 và REC-501 là gì?
12. Cần những chứng từ nào để kiểm toán có thể dựng lại toàn bộ chuỗi sự kiện?

### 4.3. Bộ bút toán cần lập

Lập riêng bộ bút toán cho:
- TRF-501: ghi Nợ tiền gửi An, ghi Có clearing.
- RF-501: ghi nhận khoản hoàn tạm và ghi Có tiền gửi An.
- TRF-502: ghi Nợ tiền gửi An, ghi Có tiền gửi Q.
- SET-501: tất toán clearing và ghi giảm Nostro khi đối tác xác nhận settlement.
- RECLASS-501: chuyển khoản hoàn tạm sang phải thu khách hàng.
- REC-501: thu hồi khoản hoàn tạm từ tiền gửi An.

Retry TRF-501 không có bộ bút toán mới. Việc nhận báo cáo thành công muộn cũng không tạo một lệnh chuyển mới.

## 5. Tự đối chiếu kết quả

Phần này là đáp án kiểm tra sau khi đã tự dựng bảng và bút toán.

### 5.1. Bảng số dư sau từng sự kiện

| Sự kiện | Phát sinh A-001 | Số dư A-001 | Clearing còn phải trả | Hoàn tạm chờ xử lý | Phải thu khách hàng |
|---|---:|---:|---:|---:|---:|
| Đầu kỳ | — | 150.000.000 | 0 | 0 | 0 |
| Ghi Nợ TRF-501 | -40.000.000 | 110.000.000 | 40.000.000 | 0 | 0 |
| Retry TRF-501 | 0 | 110.000.000 | 40.000.000 | 0 | 0 |
| Ghi Có tạm RF-501 | +40.000.000 | 150.000.000 | 40.000.000 | 40.000.000 | 0 |
| Ghi Nợ TRF-502 | -70.000.000 | 80.000.000 | 40.000.000 | 40.000.000 | 0 |
| Nhận kết quả settlement | 0 | 80.000.000 | 0 | 40.000.000 | 0 |
| Tái phân loại RECLASS-501 | 0 | 80.000.000 | 0 | 0 | 40.000.000 |
| Thu hồi REC-501 | -40.000.000 | 40.000.000 | 0 | 0 | 0 |

Diễn giải:
- TRF-501 làm giảm số dư An 40 triệu và tạo nghĩa vụ clearing 40 triệu.
- Retry không thay đổi số dư, clearing, phí hoặc trạng thái tài chính của lệnh gốc.
- RF-501 tạm tăng số dư An 40 triệu; khoản hoàn tạm được theo dõi riêng.
- TRF-502 là lệnh độc lập, làm giảm thêm 70 triệu.
- Báo cáo settlement muộn không tự thay đổi số dư khách hàng.
- Khi xác minh lệnh gốc thành công, khoản hoàn tạm được chuyển thành phải thu khách hàng theo quyền thu hồi đã thỏa thuận.
- REC-501 thu hồi 40 triệu một lần; A-001 còn 40 triệu.

Kiểm tra số dư cuối:

150.000.000 − 40.000.000 + 40.000.000 − 70.000.000 − 40.000.000 = 40.000.000 đồng.

Kiểm tra clearing:

0 + 40.000.000 − 40.000.000 = 0 đồng.

Kiểm tra khoản hoàn tạm:

0 + 40.000.000 − 40.000.000 = 0 đồng.

Kiểm tra phải thu khách hàng:

0 + 40.000.000 − 40.000.000 = 0 đồng.

## 6. Bút toán chi tiết

### 6.1. TRF-501 — Ghi Nợ lệnh chuyển gốc

Khi ngân hàng A tiếp nhận lệnh hợp lệ và ghi Nợ tài khoản An, đồng thời ghi nhận nghĩa vụ thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 40.000.000 | |
| Phải trả thanh toán/clearing | | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Kết quả:
- Số dư A-001 giảm từ 150 triệu xuống 110 triệu.
- Clearing có số dư Có 40 triệu.
- TRF-501 đã ghi Nợ tại ngân hàng A.
- Chưa có bằng chứng settlement cuối tại thời điểm timeout.

### 6.2. Retry TRF-501 — Không tạo bút toán mới

An gửi lại cùng mã TRF-501 lúc 09:03:
- Ngân hàng tra cứu mã gốc và nội dung đã lưu.
- Nếu mã và payload khớp, trả lại trạng thái gốc: đã ghi Nợ tại ngân hàng A, đang chờ kết quả đối tác.
- Không ghi Nợ A-001 thêm 40 triệu.
- Không ghi Có clearing thêm 40 triệu.
- Không thu phí lần thứ hai.
- Không tạo một mã chuyển tiền mới.

Nếu cùng mã nhưng đổi số tiền hoặc người nhận, phải báo xung đột nội dung và giữ nguyên chỉ thị gốc. Không coi yêu cầu đổi payload là retry hợp lệ.

### 6.3. RF-501 — Ghi Có hoàn tạm cho khách hàng

Theo giả định, ngân hàng đã phê duyệt và ghi Có tạm 40 triệu trong lúc chưa có kết quả cuối. Tài khoản theo dõi khoản hoàn tạm là tài khoản tài sản trung gian được chính sách kế toán cho phép sử dụng trong trường hợp này:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản chờ xử lý khoản hoàn tạm | 40.000.000 | |
| Tiền gửi khách hàng A-001 | | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Kết quả:
- Số dư A-001 tăng từ 110 triệu lên 150 triệu.
- Khoản hoàn tạm 40 triệu được theo dõi riêng.
- TRF-501 vẫn là giao dịch gốc đang chờ xác minh; không đổi thành Cancelled hoặc Returned.
- RF-501 là yêu cầu hoàn tạm riêng, chưa phải bằng chứng tiền đã được đối tác trả lại.

Không được dùng tài khoản phải thu đối tác nếu ngân hàng chưa có căn cứ về quyền đòi tiền từ đối tác. Tên tài khoản và cách ghi nhận tài sản tạm phải theo chính sách kế toán đã được phê duyệt.

### 6.4. TRF-502 — Lệnh độc lập 70 triệu

Sau khi nhận khoản hoàn tạm, An tạo một chỉ thị mới chuyển 70 triệu cho Q tại ngân hàng A. Lệnh có mã riêng và xác thực riêng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 70.000.000 | |
| Tiền gửi khách hàng Q | | 70.000.000 |
| **Tổng** | **70.000.000** | **70.000.000** |

Kết quả:
- A-001 giảm từ 150 triệu xuống 80 triệu.
- Q được ghi Có 70 triệu.
- TRF-502 là giao dịch độc lập, không phải retry của TRF-501.
- TRF-502 không được gộp với khoản hoàn tạm RF-501.

### 6.5. SET-501 — Ghi nhận kết quả settlement đến muộn

Lúc 13:00, ngân hàng A nhận báo cáo chính thức của P xác nhận:
- TRF-501 đã được quyết toán lúc 09:25.
- Tài khoản người thụ hưởng B đã được ghi Có theo xác nhận của P.
- Sao kê Nostro có dòng Nợ 40 triệu.
- Partner transaction ID và settlement reference khớp với TRF-501.

Ngân hàng A tất toán nghĩa vụ clearing và ghi giảm tài sản Nostro:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing | 40.000.000 | |
| Tiền gửi thanh toán tại P (Nostro) | | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Kết quả:
- Clearing TRF-501 về 0.
- Nostro giảm 40 triệu.
- Không ghi Nợ A-001 lần nữa tại bước settlement.
- Không ghi Có B thêm lần nữa nếu bằng chứng cho thấy B đã được ghi Có.
- TRF-501 được cập nhật trạng thái Settled/Beneficiary credited theo đúng mức bằng chứng của đối tác.

### 6.6. RECLASS-501 — Tái phân loại khoản hoàn tạm thành phải thu khách hàng

Khi đã xác minh TRF-501 thành công, ngân hàng không còn cơ sở xem khoản ghi Có tạm cho An là khoản chờ đối tác trả lại. Theo điều khoản đã thỏa thuận cho phép thu hồi khoản hoàn tạm khi lệnh gốc thành công, ngân hàng chuyển số tiền này thành phải thu khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu khách hàng từ khoản hoàn tạm | 40.000.000 | |
| Tài sản chờ xử lý khoản hoàn tạm | | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Kết quả:
- Khoản hoàn tạm chờ xử lý về 0.
- Phải thu khách hàng tăng 40 triệu.
- Số dư tiền gửi A-001 chưa thay đổi.
- Hồ sơ phải lưu báo cáo settlement, quyết định hoàn tạm, điều khoản thu hồi, thông báo cho khách hàng và phê duyệt tái phân loại.

Không ghi Nợ tiền gửi khách hàng ngay trong bút toán tái phân loại. Việc xác định khoản phải thu và việc thu tiền là hai sự kiện riêng.

### 6.7. REC-501 — Thu hồi khoản hoàn tạm

Trong tình huống chính, An còn 80 triệu khả dụng và có điều khoản hợp lệ cho phép ngân hàng thu hồi khoản hoàn tạm. Sau thông báo và phê duyệt, ngân hàng ghi Nợ 40 triệu để tất toán khoản phải thu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 40.000.000 | |
| Phải thu khách hàng từ khoản hoàn tạm | | 40.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Kết quả:
- A-001 giảm từ 80 triệu xuống 40 triệu.
- Phải thu khách hàng về 0.
- Không tạo lệnh chuyển tiền thứ hai cho B.
- Không ghi Nợ clearing thêm lần nữa.
- Không tạo một bút toán hoàn mới cho RF-501.

## 7. Tổng hợp số dư và đối tượng thanh toán

| Đối tượng | Số dư/giá trị đầu | Biến động | Kết quả cuối |
|---|---:|---:|---:|
| Tiền gửi An A-001 | 150.000.000 | -40m + 40m - 70m - 40m | 40.000.000 |
| Tiền gửi B tại P | 0 theo dữ liệu minh họa | +40m theo settlement/ghi Có của P | 40.000.000 đã nhận |
| Tiền gửi Q tại A | 0 theo dữ liệu minh họa | +70m từ TRF-502 | 70.000.000 |
| Phải trả thanh toán/clearing | 0 | +40m - 40m | 0 |
| Nostro tại P | Số dư đầu kỳ chưa cần giả định | -40m | Giảm 40.000.000 |
| Tài sản chờ xử lý khoản hoàn tạm | 0 | +40m - 40m | 0 |
| Phải thu khách hàng | 0 | +40m - 40m | 0 |

Tổng tiền ra theo hai lệnh đã thực hiện:
- TRF-501 đến B: 40 triệu.
- TRF-502 đến Q: 70 triệu.
- Tổng tiền chuyển thực tế: 110 triệu.

Số dư An cuối kỳ 40 triệu phù hợp với phép tính:

150 triệu − 40 triệu − 70 triệu = 40 triệu.

Khoản hoàn tạm 40 triệu chỉ làm số dư tăng tạm thời rồi được thu hồi; nó không làm giảm nghĩa vụ thực tế của An đối với lệnh TRF-501 đã thành công.

## 8. Nếu số dư không đủ để thu hồi toàn bộ

Giả sử thay vì còn 80 triệu sau TRF-502, An chỉ còn 25 triệu khả dụng khi kết quả TRF-501 thành công đến muộn. Khoản phải thu từ hoàn tạm vẫn là 40 triệu.

Ngân hàng phải:
- Kiểm tra điều khoản và quyền thu hồi trước khi ghi Nợ.
- Không tự tạo thấu chi 15 triệu nếu An không có hạn mức.
- Chỉ thu một phần 25 triệu nếu điều khoản cho phép thu từng phần và có phê duyệt.
- Giữ lại khoản phải thu 15 triệu, theo dõi tuổi nợ và quy trình thu hồi.
- Thông báo cho khách hàng và cung cấp căn cứ giao dịch gốc đã thành công.
- Không ghi giảm phải thu toàn bộ 40 triệu khi mới thu được 25 triệu.

Bút toán thu hồi một phần minh họa:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 25.000.000 | |
| Phải thu khách hàng từ khoản hoàn tạm | | 25.000.000 |
| **Tổng** | **25.000.000** | **25.000.000** |

Sau đó:
- Phải thu còn 15 triệu.
- Số dư khách hàng giảm đúng 25 triệu.
- Không được ghi Nợ vượt số dư khả dụng hoặc hạn mức thấu chi hợp lệ.

Nếu điều khoản không cho phép ngân hàng thu hồi từ tài khoản, không được tự ý ghi Nợ. Ngân hàng xử lý khoản này theo quy trình khiếu nại, thỏa thuận với khách hàng, khoản phải thu có căn cứ hoặc tổn thất vận hành theo chính sách.

## 9. Nếu mới có quyết định hoàn nhưng chưa ghi Có khách hàng

Cần phân biệt quyết định phê duyệt hoàn với việc thực hiện bút toán:
- Nếu RF-501 mới được duyệt nhưng chưa ghi Có A-001, và kết quả settlement thành công đến trước khi thực hiện hoàn, ngân hàng dừng bước ghi Có tạm.
- Hủy/đóng yêu cầu hoàn theo quy trình, lưu lý do và bằng chứng settlement.
- Không tạo bút toán RF-501, không tạo tài sản hoàn tạm và không phát sinh khoản phải thu khách hàng.
- Giao dịch gốc được cập nhật Settled theo bằng chứng đối tác.

Không được ghi Có khách hàng rồi mới lập bút toán thu hồi chỉ vì quy trình phê duyệt hoàn đã được duyệt nhưng chưa thực hiện.

## 10. Nếu khoản hoàn đã là quyết định cuối cùng, không có quyền thu hồi

Nếu ngân hàng đã cam kết hoàn vô điều kiện hoặc quy định/hợp đồng không cho phép thu hồi khoản đã ghi Có:
- Không tự động ghi Nợ lại tài khoản khách hàng khi kết quả thành công đến.
- Không mặc định tạo khoản phải thu khách hàng nếu không có căn cứ.
- Ghi nhận kết quả settlement của TRF-501 và tất toán clearing/Nostro theo bằng chứng.
- Đánh giá khoản tiền hoàn đã trả là tổn thất, chi phí bồi hoàn hoặc khoản xử lý khiếu nại theo chính sách kế toán/pháp lý.
- Mở điều tra nguyên nhân chậm trạng thái và trách nhiệm đối tác/ngân hàng.
- Lưu quyết định hoàn cuối cùng và căn cứ không thu hồi.

Tình huống chính trong bài là hoàn tạm có quyền thu hồi được công bố trước. Không áp dụng bút toán thu hồi của tình huống chính cho một khoản hoàn cuối cùng không có quyền thu hồi.

## 11. Trạng thái của từng đối tượng

Không dùng một trạng thái duy nhất để mô tả cả giao dịch gốc và khoản hoàn.

| Đối tượng | Trạng thái trước báo cáo P | Trạng thái sau báo cáo P và thu hồi |
|---|---|---|
| TRF-501 | Đã ghi Nợ nội bộ; chưa rõ kết quả đối tác. | Settled; người thụ hưởng đã được ghi Có theo xác nhận P. |
| RF-501 | Đã duyệt và đã ghi Có tạm; chờ kết quả gốc. | Đã tái phân loại và thu hồi đủ; không còn số dư hoàn tạm. |
| TRF-502 | Đã ghi sổ chuyển nội bộ. | Đã hoàn tất; Q nhận 70 triệu. |
| SET-501 | Chưa có báo cáo settlement chính thức. | Đã đối chiếu; clearing tất toán và Nostro giảm 40 triệu. |
| RECLASS-501 | Chưa phát sinh. | Đã chuyển tài sản hoàn tạm thành phải thu khách hàng. |
| REC-501 | Chưa phát sinh. | Đã thu hồi đủ 40 triệu; phải thu về 0. |

Nếu chỉ có kết quả thành công nhưng chưa có xác nhận người thụ hưởng đã được ghi Có, trạng thái phải giới hạn ở mức đối tác/hệ thống thanh toán đã xác nhận; không tự nâng thành Beneficiary credited.

## 12. Kiểm soát retry và hai giao dịch độc lập

| Tiêu chí | Retry TRF-501 | Lệnh độc lập TRF-502 |
|---|---|---|
| Mã chỉ thị | Cùng mã TRF-501. | Mã riêng TRF-502. |
| Nội dung | Cùng nguồn, người nhận, số tiền và payload gốc. | Chỉ thị mới cho Q, số tiền 70 triệu. |
| Mục đích | Tra cứu/tiếp tục xử lý một lệnh đã gửi. | Một nghĩa vụ thanh toán mới. |
| Ghi Nợ | Không ghi thêm. | Ghi Nợ 70 triệu một lần. |
| Bút toán clearing | Không tăng thêm. | Không dùng clearing liên ngân hàng trong ví dụ nội bộ này. |
| Người nhận | B tại P, một lần nhận 40 triệu. | Q tại A, nhận 70 triệu. |
| Đối soát | Nối với TRF-501 và reference gốc. | Đối soát riêng TRF-502. |

Cùng số tiền hoặc cùng người nhận không đủ để kết luận retry. Phải dùng mã chỉ thị gốc, khóa chống lặp, nội dung trọng yếu và bằng chứng khách hàng đã xác nhận. Một lần retry không được tạo thêm bút toán; hai chỉ thị độc lập phải được ghi nhận riêng.

## 13. Chứng từ và dấu vết kiểm toán

| Nhóm | Chứng từ/dữ liệu cần lưu | Mục đích |
|---|---|---|
| TRF-501 | Chỉ thị gốc, xác thực, mã ngân hàng P, end-to-end reference và nội dung lệnh. | Chứng minh lệnh gốc hợp lệ và nhận diện xuyên hệ thống. |
| Ghi Nợ gốc | Bút toán A-001/Clearing, số dư trước/sau và thời điểm ghi sổ. | Chứng minh khách hàng đã bị ghi Nợ một lần. |
| Timeout/retry | Log gửi, timeout, request ID, idempotency key và phản hồi tra cứu. | Chứng minh retry cùng mã không tạo giao dịch mới. |
| Tra soát | Ticket, SLA, truy vấn đối tác và trạng thái tại thời điểm ra quyết định hoàn. | Chứng minh quyết định hoàn dựa trên thông tin có sẵn lúc đó. |
| RF-501 | Quyết định hoàn tạm, căn cứ chính sách, phê duyệt, thông báo khách hàng và bút toán ghi Có tạm. | Chứng minh khoản hoàn là tạm thời và có điều kiện thu hồi. |
| TRF-502 | Chỉ thị mới, mã riêng, người lập/duyệt, bút toán A-001/tiền gửi Q. | Chứng minh đây là giao dịch độc lập. |
| Báo cáo P | Partner transaction ID, settlement reference, timestamp settlement, value date, trạng thái và số tiền. | Xác nhận lệnh gốc đã quyết toán. |
| Nostro | Sao kê tài khoản tại P có dòng Nợ 40 triệu. | Bằng chứng dòng tiền quyết toán của ngân hàng A. |
| RECLASS-501 | Căn cứ thu hồi, điều khoản khách hàng, quyết định và bút toán tái phân loại. | Chứng minh quyền chuyển khoản hoàn tạm thành phải thu khách hàng. |
| REC-501 | Thông báo, phê duyệt, số dư trước/sau và bút toán ghi Nợ thu hồi. | Chứng minh thu hồi đúng số tiền, đúng một lần. |
| Đối soát | Bảng nối TRF-501, RF-501, TRF-502, SET-501, RECLASS-501 và REC-501. | Dựng lại toàn bộ chuỗi sự kiện và xác định trạng thái cuối. |

Dấu thời gian sự kiện và dấu thời gian nhận dữ liệu phải được lưu riêng. Báo cáo P đến 13:00 nhưng settlement xảy ra lúc 09:25; nếu chỉ lưu thời điểm nhận file, báo cáo sẽ làm sai thứ tự sự kiện và không giải thích được vì sao quyết định hoàn tạm được đưa ra lúc 10:00.

## 14. Đối soát cuối ngày

Đối soát phải trả lời được:
- TRF-501 đã ghi Nợ A-001 đúng một lần chưa?
- Có bao nhiêu lần retry và có lần nào tạo thêm bút toán không?
- Clearing của TRF-501 đã được tất toán đúng một lần theo SET-501 chưa?
- Nostro giảm đúng 40 triệu theo sao kê P chưa?
- RF-501 đã ghi Có tạm 40 triệu và được theo dõi riêng chưa?
- RECLASS-501 có chuyển đúng 40 triệu từ tài sản hoàn tạm sang phải thu khách hàng không?
- REC-501 đã thu hồi đúng 40 triệu và phải thu về 0 chưa?
- TRF-502 có mã và bộ bút toán riêng không?
- Số dư cuối A-001 có bằng 40 triệu không?
- Q có được ghi Có 70 triệu và B có được P xác nhận ghi Có 40 triệu không?

Không chỉ đối chiếu tổng Nợ/Có toàn ngày. Phải nối từng mã giao dịch với từng bộ bút toán và bằng chứng đối tác. Nếu clearing bằng 0 nhưng không có dòng Nợ Nostro hoặc settlement reference tương ứng, không được coi là đã đối soát thành công.

## 15. Tải cao, giao dịch chưa rõ kết quả và độ trễ

Trong giờ cao điểm, báo cáo đối tác có thể đến sau khi ngân hàng đã ra quyết định hoàn tạm. Cần theo dõi:
- Thời gian từ khi gửi lệnh đến khi nhận ACK.
- Thời gian từ settlement thực tế đến khi ngân hàng nhận báo cáo.
- Độ trễ p95/p99 của callback và file settlement.
- Số giao dịch unknown vượt SLA.
- Số khoản hoàn tạm đang mở.
- Số kết quả thành công đến sau quyết định hoàn.
- Số khoản phải thu phát sinh từ hoàn tạm.
- Số khoản thu hồi thành công, một phần và quá hạn.
- Số lần retry bị chặn trùng.
- Chênh lệch giữa sổ phụ, GL, clearing và Nostro.

Kiểm soát bắt buộc:
- Không coi timeout là thất bại.
- Không phát lệnh mới bằng mã khác để thay thế một lệnh chưa rõ kết quả.
- Không hoàn tiền cuối cùng nếu chưa có bằng chứng hoặc căn cứ ứng hoàn.
- Nếu đã ghi Có hoàn tạm, phải có mã riêng và tài khoản theo dõi riêng.
- Khi kết quả gốc đến muộn, không ghi Nợ khách hàng ngay trong bút toán settlement; tách tái phân loại khoản hoàn và thu hồi.
- Chỉ thu hồi khi có căn cứ hợp đồng/pháp lý, thông báo và thẩm quyền.
- Không ghi Nợ vượt số dư khả dụng hoặc hạn mức hợp lệ.
- Retry cùng mã không tạo thêm bút toán, khoản giữ hoặc phí.
- Hai lệnh độc lập vẫn được ghi nhận riêng.
- Mọi giao dịch unknown và khoản hoàn tạm phải có SLA, người xử lý và bằng chứng đóng.

Ngưỡng SLA cụ thể theo sản phẩm và thỏa thuận đối tác. Ví dụ minh họa: 95% trạng thái callback được cập nhật trong 2 giây từ khi nhận; 99% file settlement hợp lệ được kiểm tra control total trong 30 giây; mọi kết quả thành công đến sau quyết định hoàn tạm phải tạo cảnh báo và hồ sơ xử lý trong chu kỳ vận hành. Không đánh đổi tính đúng của số dư để rút ngắn thời gian phản hồi.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Số dư đầu kỳ | A-001 có 150 triệu. | Số dư sổ và khả dụng bằng 150 triệu. |
| Ghi Nợ lệnh gốc | TRF-501 chuyển 40 triệu. | A-001 còn 110 triệu; clearing Có 40 triệu; bộ bút toán cân. |
| Timeout lệnh gốc | Kênh không nhận phản hồi cuối. | TRF-501 ở unknown/pending; không tự kết luận thất bại. |
| Retry cùng mã | Gửi lại TRF-501 cùng payload. | Không ghi Nợ thêm, không tăng clearing, không thu phí lần hai. |
| Quyết định hoàn tạm | RF-501 được duyệt sau SLA tra soát. | Lưu căn cứ, quyền duyệt và điều kiện thu hồi; không đổi trạng thái gốc thành Returned. |
| Ghi Có hoàn tạm | Ghi Có An 40 triệu. | A-001 từ 110 lên 150 triệu; ghi Nợ tài sản chờ xử lý hoàn tạm 40 triệu. |
| Lệnh độc lập | TRF-502 chuyển 70 triệu cho Q. | A-001 từ 150 xuống 80 triệu; Q được ghi Có 70 triệu; mã và bộ bút toán riêng. |
| Settlement xảy ra trước khi báo cáo đến | P settlement lúc 09:25, báo cáo đến 13:00. | Lưu riêng event time và received time; không nhầm 13:00 là thời điểm tiền được quyết toán. |
| Kết quả thành công đến muộn | Báo cáo P khớp TRF-501 và sao kê Nostro. | TRF-501 được cập nhật Settled theo bằng chứng; không tạo lệnh chuyển mới. |
| Tất toán clearing | SET-501 xác nhận 40 triệu. | Nợ clearing 40 triệu, Có Nostro 40 triệu; clearing về 0. |
| Tái phân loại hoàn tạm | Có quyền thu hồi theo điều khoản. | Nợ phải thu khách hàng 40 triệu, Có tài sản hoàn tạm 40 triệu; số dư A không đổi. |
| Thu hồi toàn bộ | A còn 80 triệu và được phép thu hồi 40 triệu. | Nợ tiền gửi A 40 triệu, Có phải thu 40 triệu; A còn 40 triệu; phải thu về 0. |
| Thu hồi một phần | A chỉ còn 25 triệu khả dụng, khoản phải thu 40 triệu. | Chỉ thu 25 triệu nếu được phép; còn phải thu 15 triệu; không tạo thấu chi trái phép. |
| Không có quyền thu hồi | Khoản hoàn là quyết định cuối cùng, không có điều khoản khấu trừ. | Không ghi Nợ lại khách hàng; xử lý theo chính sách khiếu nại/tổn thất. |
| Chỉ duyệt hoàn, chưa ghi Có | Settlement đến trước khi thực hiện RF-501. | Dừng thực hiện hoàn; không tạo bút toán hoàn tạm hoặc khoản phải thu. |
| Không đủ bằng chứng beneficiary credit | Chỉ có thông báo settlement giữa thành viên. | Không tự gán trạng thái Beneficiary credited nếu nguồn không xác nhận sự kiện này. |
| TRF-502 trùng người nhận? | Hai mã chỉ thị riêng, hai lần xác thực. | Xử lý riêng; không gộp thành retry TRF-501. |
| Báo cáo đối tác trùng | Cùng settlement reference/file version được gửi lại. | Không tất toán clearing hoặc ghi giảm Nostro lần hai. |
| Đối soát số dư cuối | Hoàn tạm đã thu hồi đủ, clearing và phải thu đã tất toán. | A-001 còn 40 triệu; clearing 0; tài sản hoàn tạm 0; phải thu khách hàng 0; Nostro giảm 40 triệu. |
| Đối soát toàn chuỗi | Có TRF-501, RF-501, TRF-502, SET-501, RECLASS-501 và REC-501. | Mọi sự kiện có tham chiếu, thời điểm, chứng từ, bút toán và người xử lý; không ghi Nợ/Có trùng. |
| Tải cao | Nhiều timeout, retry và settlement callback đến dồn dập. | Không duplicate, số dư chính xác, p95/p99 theo SLA, unknown có hàng đợi xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng tái lập được đầy đủ thứ tự sự kiện; phân biệt thời điểm settlement với thời điểm nhận kết quả; giữ riêng giao dịch gốc, quyết định hoàn, bút toán hoàn tạm và lệnh độc lập; tất toán clearing/Nostro theo bằng chứng; tái phân loại khoản hoàn tạm có căn cứ; chỉ thu hồi trong phạm vi quyền và số dư cho phép; retry không tạo bút toán thứ hai; và số dư cuối cùng có thể tính lại từ số dư đầu kỳ cùng toàn bộ bút toán có chứng từ.
