# Đối soát các lệnh chưa rõ kết quả sau đợt cao điểm

Sau một đợt giao dịch cao điểm, một số lệnh có thể ở trạng thái chưa rõ kết quả: khách hàng đã bấm chuyển tiền nhưng ứng dụng timeout; core banking đã ghi Nợ nhưng chưa nhận phản hồi thanh toán; hệ thống thanh toán đã nhận lệnh nhưng ngân hàng chưa có thông tin settlement; hoặc batch đã xử lý một phần rồi dừng. Trạng thái “không rõ” không đồng nghĩa giao dịch thất bại, cũng không đồng nghĩa giao dịch đã thành công hoàn toàn.

Ngân hàng phải đối soát từng lệnh theo mã gốc và theo từng chặng: chỉ thị khách hàng, trạng thái tại core banking, sổ phụ, journal GL, hold, payment instruction, clearing/settlement, tài khoản nostro và xác nhận của ngân hàng nhận nếu có. Chỉ khi xác định được kết quả tài chính mới quyết định giữ nguyên, tiếp tục xử lý, giải phóng hold, ghi bút toán hoàn/đảo hoặc yêu cầu tra soát.

Nguyên tắc quan trọng là không tạo tác động tài chính lần hai cho cùng một yêu cầu chỉ vì timeout hoặc phản hồi đến chậm. Đồng thời, hai lệnh hợp lệ độc lập cùng trừ tiền trên một tài khoản phải được giữ riêng, kể cả khi có cùng số tiền, cùng người nhận và được tạo gần nhau.

Bài này tập trung vào đối soát các lệnh chưa rõ kết quả sau đợt cao điểm. Các trạng thái, tài khoản kế toán và ngưỡng thời gian là ví dụ; quy tắc thực tế phải theo sản phẩm, kênh, scheme thanh toán, hợp đồng và chính sách vận hành của ngân hàng.

## 1. Vì sao kết quả giao dịch có thể chưa rõ?

Trong giờ cao điểm, các thành phần xử lý có thể hoàn tất ở những thời điểm khác nhau. Khách hàng nhận timeout không có nghĩa giao dịch chưa được ghi sổ. Một hệ thống đã gửi lệnh có thể chưa nhận phản hồi; đối tác có thể đã nhận lệnh nhưng thông điệp xác nhận bị chậm; batch có thể đã ghi thành công một số dòng trước khi dừng.

Các tình huống thường gặp:

- Ứng dụng gửi yêu cầu nhưng mất kết nối trước khi nhận phản hồi.
- Core banking đã tạo giao dịch/journal nhưng kênh chưa nhận được kết quả.
- Core banking giữ tiền nhưng chưa ghi Nợ chính thức.
- Đã ghi Nợ sổ phụ và GL nhưng chưa rõ lệnh đã được gửi sang hệ thống thanh toán hay chưa.
- Payment rail đã chấp nhận lệnh nhưng trạng thái settlement chưa có.
- Settlement đã hoàn tất nhưng callback bị trễ hoặc gửi lặp.
- Ngân hàng nhận chưa xác nhận ghi Có người thụ hưởng.
- Batch có nhiều dòng đã thành công, bị từ chối và đang chờ.
- Đối tác gửi lại file hoặc thông điệp do không nhận được ACK.
- Giao dịch đã bị trả lại nhưng tiền chưa được ghi Có lại tài khoản khách hàng.

Mỗi tình huống có điểm dừng khác nhau. Cần xác định chính xác hệ thống cuối cùng đã xác nhận điều gì, thời điểm nào và bằng mã tham chiếu nào.

## 2. Phân biệt trạng thái “chưa rõ” với trạng thái giao dịch

“Chưa rõ kết quả” là trạng thái điều tra/đối soát, không nên thay thế trạng thái nghiệp vụ chi tiết. Một lệnh có thể đang chờ tại một chặng cụ thể:

| Trạng thái/chặng | Bằng chứng hiện có | Điều chưa được chứng minh |
|---|---|---|
| Đã tiếp nhận | Có Request ID và thời điểm nhận | Chưa chắc đã qua kiểm tra hoặc ghi sổ |
| Đã xác thực | Khách hàng qua bước xác thực | Chưa chắc đã đủ số dư/quyền |
| Đã phê duyệt | Có Approval ID hợp lệ | Chưa chắc đã ghi Nợ hoặc gửi thanh toán |
| Đã giữ chỗ | Có Hold ID, khả dụng giảm | Chưa chắc đã có journal ghi Nợ |
| Đã ghi sổ | Có sổ phụ entry và Journal ID | Chưa chắc đã gửi hoặc quyết toán |
| Đã gửi | Có Payment Instruction ID và bằng chứng gửi | Chưa chắc hệ thống thanh toán đã chấp nhận |
| Đã chấp nhận/định tuyến | Có phản hồi chấp nhận | Chưa chắc đã settlement |
| Đã settlement | Có settlement reference/sao kê phù hợp | Chưa chắc người hưởng cuối cùng đã được ghi Có |
| Đã ghi Có người nhận | Có xác nhận ngân hàng nhận theo phạm vi được phép | Không nhất thiết chứng minh người nhận đã sử dụng tiền |
| Đã trả lại | Có thông điệp return và/hoặc tiền về | Chưa chắc khách hàng đã được hoàn tiền |

Không gộp các trạng thái thành một nhãn “success” hoặc “failed” nếu chặng thực tế khác nhau. Màn hình cho khách hàng có thể dùng thông điệp đơn giản, nhưng hồ sơ vận hành và đối soát phải giữ trạng thái chi tiết.

## 3. Phân biệt timeout, pending và unknown

- **Timeout:** hệ thống không nhận được phản hồi trong thời gian chờ. Timeout mô tả việc thiếu phản hồi, không xác định kết quả tiền.
- **Pending:** giao dịch đã được nhận và còn một bước xử lý hợp lệ chưa hoàn tất.
- **Unknown outcome:** ngân hàng chưa có đủ bằng chứng để kết luận giao dịch đã ghi sổ, đã gửi, đã settlement hay bị từ chối.
- **Rejected:** có bằng chứng hệ thống có thẩm quyền đã từ chối giao dịch ở một chặng cụ thể.
- **Failed before posting:** giao dịch dừng trước khi tạo bút toán ghi Nợ/Có; hold phải được giải phóng theo quy tắc.
- **Returned:** lệnh/tiền đã bị trả lại; phải kiểm tra tiền thực tế về và bút toán hoàn.

Một timeout có thể đi kèm một giao dịch đã ghi sổ thành công. Một pending có thể tồn tại hợp lệ trong thời gian settlement. Một rejected ở payment rail không tự động chứng minh hold đã được giải phóng hoặc khách hàng đã được hoàn tiền.

## 4. Những mã cần có để truy vết một lệnh

Đối soát sau cao điểm phải bắt đầu bằng mã định danh, không bắt đầu bằng tìm kiếm theo số tiền gần đúng.

| Mã | Vai trò |
|---|---|
| Channel Request ID | Yêu cầu do ứng dụng, quầy, API hoặc kênh doanh nghiệp gửi |
| Idempotency Key | Nhận diện lần gửi lại của cùng một yêu cầu theo hợp đồng kênh |
| Transaction ID | Giao dịch nghiệp vụ tại core banking |
| Journal ID | Bộ bút toán sổ phụ/GL |
| Hold ID | Khoản tiền giữ chỗ/phong tỏa gắn với lệnh |
| Payment Instruction ID | Lệnh thanh toán gửi đến hệ thống thanh toán/đối tác |
| Network/End-to-End Reference | Mã tham chiếu xuyên mạng hoặc end-to-end nếu scheme cung cấp |
| Clearing/Settlement Reference | Bằng chứng xử lý và quyết toán |
| Statement Reference | Dòng sao kê nostro/đối tác |
| Return/Recall ID | Yêu cầu thu hồi hoặc thông điệp trả lại |
| Case/Discrepancy ID | Hồ sơ tra soát và chênh lệch |

Một giao dịch có thể có nhiều Journal ID: ghi Nợ khách hàng, thu phí, clearing settlement và hoàn trả. Các journal phải liên kết về cùng Transaction ID. Không coi mỗi Journal ID là một lệnh khách hàng độc lập.

## 5. Trình tự đối soát sau đợt cao điểm

Một trình tự xử lý tham khảo:

1. Chốt danh sách lệnh chưa rõ kết quả theo kênh, thời gian và sản phẩm.
2. Gán Case/Discrepancy ID cho từng lệnh hoặc nhóm có cùng nguyên nhân.
3. Tra cứu Request ID, Idempotency Key và Transaction ID gốc.
4. Kiểm tra sổ phụ, GL, hold và Journal ID.
5. Kiểm tra Payment Instruction ID và phản hồi từ payment rail.
6. Đối chiếu clearing, settlement và sao kê nostro.
7. Tra soát ngân hàng nhận nếu cần xác nhận ghi Có người thụ hưởng.
8. Phân loại: chưa ghi sổ, đã ghi sổ chưa gửi, đã gửi pending, đã settlement, bị từ chối, bị trả lại hoặc trùng.
9. Chọn hành động phù hợp: chờ, tiếp tục, giải phóng hold, bổ sung journal, đảo/hoàn hoặc tra soát.
10. Kiểm tra số dư trước/sau và hạn mức bị sử dụng.
11. Đối soát lại sau hành động và lưu bằng chứng.
12. Chỉ đóng hồ sơ khi trạng thái tài chính cuối cùng đã rõ hoặc ngoại lệ được chấp thuận theo chính sách.

Không gửi lại lệnh mới trước khi kiểm tra lệnh gốc. Không giải phóng hold hoặc ghi Có hoàn tiền chỉ vì kênh báo timeout.

## 6. Xác định giao dịch đã ghi Nợ hay mới giữ chỗ

Đây là bước đầu tiên vì nó quyết định số dư khách hàng có thay đổi hay không.

| Dữ liệu | Diễn giải |
|---|---|
| Hold ID còn hiệu lực, không có sổ phụ entry | Tiền đang bị giữ; số dư sổ cái chưa giảm |
| Sổ phụ có dòng ghi Nợ đã post và Journal ID | Tiền gửi khách hàng đã giảm |
| Chỉ có yêu cầu tạo giao dịch, chưa có hold/journal | Chưa có tác động tiền; kiểm tra trạng thái yêu cầu |
| Sổ phụ ghi Nợ nhưng GL thiếu | Ngoại lệ đồng bộ/ghi sổ; không ghi Nợ khách hàng lần hai |
| GL ghi Nợ tiền gửi nhưng sổ phụ thiếu | Ngoại lệ subledger; xác minh journal và phục hồi entry đúng |
| Có cả hold và journal ghi Nợ cùng số tiền | Kiểm tra hold đã được giải phóng chưa; tránh giảm khả dụng hai lần |

Ví dụ tài khoản có số dư sổ cái 100.000.000 VND. Lệnh chuyển 20.000.000 VND được giữ chỗ:

| Giai đoạn | Số dư sổ cái | Hold | Số dư khả dụng |
|---|---:|---:|---:|
| Trước lệnh | 100.000.000 | 0 | 100.000.000 |
| Đã giữ chỗ | 100.000.000 | 20.000.000 | 80.000.000 |
| Ghi Nợ và giải phóng hold | 80.000.000 | 0 | 80.000.000 |
| Thất bại trước ghi Nợ, giải phóng hold | 100.000.000 | 0 | 100.000.000 |

Nếu đã ghi Nợ 20 triệu nhưng hold vẫn còn, số dư khả dụng có thể bị giảm thành 60 triệu. Đó là hold treo cần giải phóng theo trạng thái, không phải lý do ghi Có lại 20 triệu nếu journal ghi Nợ đúng.

## 7. Kiểm tra lệnh đã được gửi ra chưa

Sau khi xác định trạng thái sổ phụ/GL, kiểm tra payment instruction:

- Có Payment Instruction ID hay chưa?
- Thời điểm tạo và gửi lệnh là khi nào?
- Có bằng chứng hệ thống thanh toán đã nhận thông điệp không?
- Có phản hồi chấp nhận/từ chối không?
- Có Network/End-to-End Reference không?
- Lệnh có được gửi nhiều lần với cùng mã hay không?
- Các lần gửi có cùng nội dung, số tiền, tài khoản và người thụ hưởng không?
- Có callback hoặc thông điệp đối tác đến trễ không?

Nếu chỉ có trạng thái “send requested” hoặc hàng đợi gửi, chưa kết luận đối tác đã nhận. Nếu có ACK từ payment rail, phải kiểm tra ACK xác nhận nhận thông điệp hay xác nhận thanh toán thành công. Không dùng một mã phản hồi cho nhiều ý nghĩa.

### Gửi lại thông điệp không đồng nghĩa gửi lệnh thanh toán mới

Một số hệ thống gửi lại cùng thông điệp do không nhận được ACK. Nếu scheme hỗ trợ mã tham chiếu chống trùng, phải giữ nguyên tham chiếu theo quy tắc. Nếu gửi một Payment Instruction ID mới, cần kiểm tra liệu đó là retry kỹ thuật hợp lệ hay một lệnh thanh toán mới. Không tạo lệnh mới chỉ vì thông điệp cũ chưa có phản hồi.

## 8. Đối chiếu payment rail, clearing và nostro

Sau khi xác định lệnh đã gửi, đối chiếu:

1. Nhật ký gửi và phản hồi của payment rail.
2. Báo cáo clearing theo mã giao dịch.
3. Settlement reference và thời điểm quyết toán.
4. Sao kê nostro hoặc tài khoản thanh toán tương ứng.
5. Journal clearing/nostro trong GL.
6. Các khoản phí hoặc khấu trừ của hệ thống thanh toán.

### Chuyển tiền ra đã ghi Nợ nhưng chưa settlement

Ví dụ ngân hàng đã ghi Nợ khách hàng 20.000.000 VND và Có phải trả clearing:

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng | Nợ | 20.000.000 |
| Phải trả thanh toán liên ngân hàng/clearing | Có | 20.000.000 |

Nếu cuối ngày chưa có settlement, clearing còn số dư Có 20 triệu có thể là timing item hợp lệ. Không ghi Nợ clearing/Có nostro khi chưa có bằng chứng tiền đã đi. Không ghi Nợ khách hàng thêm lần nữa khi lệnh vẫn đang chờ.

### Settlement đã có trên sao kê nhưng GL clearing còn treo

Nếu sao kê nostro chứng minh tiền đã đi và đúng payment reference, nhưng journal settlement thiếu, bổ sung:

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/clearing | Nợ | 20.000.000 |
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Có | 20.000.000 |

Sổ phụ khách hàng không thay đổi thêm. Hồ sơ cần sao kê, payment reference, journal gốc, journal settlement bổ sung và kết quả đối chiếu clearing sau post.

## 9. Xác định trạng thái ở ngân hàng nhận

Settlement giữa các ngân hàng không phải lúc nào cũng chứng minh tài khoản người thụ hưởng đã được ghi Có. Khi khách hàng khiếu nại “người nhận chưa nhận tiền”, phải xác định phạm vi thông tin ngân hàng gửi có thể truy cập:

- Ngân hàng nhận đã nhận thông điệp.
- Lệnh được chấp nhận hay bị từ chối.
- Tiền settlement đã về ngân hàng nhận hay chưa.
- Ngân hàng nhận đã xác định được tài khoản thụ hưởng chưa.
- Tài khoản thụ hưởng đã được ghi Có chưa.
- Có lý do giữ tiền, kiểm tra bổ sung hoặc trả lại không.

Nếu ngân hàng gửi không có bằng chứng beneficiary credit, kết luận phải nêu rõ lệnh đã đi đến chặng nào và yêu cầu ngân hàng nhận xác minh. Không khẳng định người nhận đã được ghi Có chỉ dựa trên trạng thái “settled” trừ khi scheme định nghĩa trạng thái đó bao gồm việc ghi Có cuối cùng.

## 10. Phân biệt retry với hai giao dịch hợp lệ độc lập

Đây là kiểm soát trọng tâm khi một tài khoản bị ghi Nợ nhiều lần sau cao điểm.

| Dấu hiệu | Retry cùng yêu cầu | Hai lệnh hợp lệ độc lập |
|---|---|---|
| Request ID/Idempotency Key | Cùng mã theo cùng yêu cầu | Hai mã riêng |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại | Hai chỉ thị riêng |
| Nội dung | Cùng số tiền, tài khoản, người nhận và điều kiện | Có thể giống hoàn toàn nhưng được xác nhận riêng |
| Transaction ID | Một giao dịch gốc, lần gửi lại tham chiếu giao dịch đó | Hai Transaction ID |
| Journal | Một bộ tác động tài chính; các journal phụ liên kết cùng giao dịch | Hai bộ journal riêng |
| Kết quả | Không ghi Nợ lần hai | Cả hai được ghi Nợ nếu đủ điều kiện |

Không dùng duy nhất số tiền, người nhận hoặc khoảng cách thời gian để xác định trùng. Cần kiểm tra Request ID, chỉ thị, xác nhận khách hàng, transaction mapping và payment reference.

### Ví dụ hai lệnh hợp lệ

Khách hàng có 100.000.000 VND khả dụng và tạo hai lệnh độc lập:

- TX-501 chuyển 20.000.000 VND thanh toán hóa đơn A.
- TX-502 chuyển 20.000.000 VND thanh toán hóa đơn B.

Hai lệnh có Request ID, chỉ thị và xác nhận riêng. Kết quả đúng là ghi Nợ tổng 40.000.000 VND, còn 60.000.000 VND trước phí. Không gộp thành một lệnh 40 triệu và không đảo TX-502 vì TX-501 có cùng số tiền.

### Ví dụ retry

TX-503 chuyển 20.000.000 VND. Core banking đã ghi Nợ và tạo J-503 nhưng phản hồi ứng dụng timeout. Ứng dụng gửi lại cùng Idempotency Key. Kết quả đúng là trả trạng thái TX-503 gốc, không tạo Transaction ID/journal/payment instruction mới gây ghi Nợ lần hai.

## 11. Trạng thái cuối cùng và hành động tương ứng

Sau khi đối soát, phân loại từng lệnh:

| Kết quả xác minh | Hành động |
|---|---|
| Chưa ghi sổ, chưa gửi, chưa có hold | Có thể tiếp tục theo yêu cầu gốc nếu còn hiệu lực và đủ điều kiện |
| Chưa ghi sổ nhưng có hold | Xác định lệnh còn hợp lệ hay đã hết hạn; giữ hoặc giải phóng hold theo quy tắc |
| Đã ghi Nợ, chưa gửi | Xác định lỗi ở bước gửi; tiếp tục cùng giao dịch gốc hoặc xử lý hủy theo chính sách |
| Đã ghi Nợ, đã gửi, pending | Giữ trạng thái và tra soát; không tạo lệnh mới |
| Đã settlement | Không ghi Nợ lại; xác minh trạng thái ngân hàng nhận |
| Bị từ chối trước ghi Nợ | Không có bút toán hoàn tiền; giải phóng hold nếu có |
| Bị từ chối sau ghi Nợ | Kiểm tra clearing và ghi hoàn/đảo theo bằng chứng |
| Đã trả lại, tiền chưa về | Theo dõi return/nostro; chưa ghi Có khách hàng nếu chưa có căn cứ |
| Tiền đã về nhưng khách hàng chưa được ghi Có | Ghi nhận/đối chiếu tài khoản chờ và hoàn khách hàng theo quy trình |
| Ghi Nợ trùng cùng một yêu cầu | Xác định journal thừa và lập đảo/hoàn; kiểm tra tiền đã đi một hay hai lần |
| Hai giao dịch độc lập | Giữ cả hai nếu mỗi lệnh có chỉ thị và điều kiện hợp lệ |

Không dùng thao tác “retry” để thay cho hành động “continue” hoặc “reconcile”. Nếu giao dịch gốc đã tồn tại, tiếp tục xử lý trên mã gốc theo trạng thái thực tế.

## 12. Xử lý hold và số dư khả dụng

Sau cao điểm, hold có thể còn treo do callback thất lạc hoặc trạng thái giao dịch chưa đồng bộ. Mỗi hold phải nối được với Transaction ID và có trạng thái:

- Active: đang giữ chỗ.
- Consumed/posted: đã chuyển sang bút toán ghi Nợ.
- Released: đã giải phóng do thất bại/hủy/hết hiệu lực.
- Expired: hết thời gian hiệu lực theo chính sách, chờ xử lý giải phóng.
- Disputed/unknown: đang tra soát do kết quả chưa rõ.

Không giải phóng hold chỉ vì đã hết thời gian chờ phản hồi nếu lệnh có thể đã được gửi hoặc settlement. Cần kiểm tra trạng thái lệnh và quy tắc sản phẩm. Nếu đã ghi Nợ, hold phải được tiêu thụ/giải phóng đúng một lần. Nếu giao dịch thất bại trước ghi Nợ, giải phóng hold và xác nhận khả dụng được khôi phục.

### Ví dụ kiểm soát số dư

Tài khoản có 100.000.000 VND:

- TX-501 hold 20 triệu.
- TX-502 hold 20 triệu.
- Cả hai lệnh độc lập được ghi Nợ thành công.

Sau khi post cả hai, sổ cái còn 60 triệu. Tổng hold của hai lệnh phải về 0. Nếu một callback retry làm hold TX-501 còn tồn, số dư khả dụng bị giảm thêm 20 triệu dù sổ cái đã giảm. Đây là hold treo cần giải phóng sau khi xác minh J-501 đã post; không ghi Có tiền gửi để bù.

## 13. Batch xử lý một phần sau cao điểm

Batch không phải một giao dịch duy nhất. Mỗi dòng có trạng thái và tác động riêng.

Ví dụ batch 1.000 lệnh:

- 920 lệnh đã ghi sổ và settlement thành công.
- 30 lệnh bị từ chối trước ghi sổ.
- 20 lệnh đã ghi Nợ, đang chờ settlement.
- 15 lệnh đã ghi Nợ nhưng chưa rõ đã gửi hay chưa.
- 10 lệnh có callback trùng.
- 5 lệnh sai dữ liệu cần điều tra.

Tổng: 1.000 dòng.

Khi batch timeout hoặc chạy lại:

- 920 dòng thành công không được ghi sổ lại.
- 30 dòng từ chối giữ kết quả; giải phóng hold nếu có.
- 20 dòng pending tiếp tục theo dõi clearing/settlement.
- 15 dòng unknown được tra cứu bằng mã gốc trước mọi hành động.
- 10 callback trùng chỉ cập nhật trạng thái, không tạo journal mới.
- 5 dòng lỗi được tách hồ sơ, không làm dừng đối soát các dòng còn lại nếu chính sách cho phép.

Đối chiếu tổng số dòng, tổng tiền theo đồng tiền, tổng ghi Nợ/Có, số dòng từng trạng thái và mã giao dịch. Không chạy lại toàn batch như 1.000 lệnh mới.

## 14. Callback trùng hoặc đến không đúng thứ tự

Thông điệp trạng thái có thể đến trùng hoặc không theo thứ tự mong đợi. Ví dụ callback “accepted” đến sau callback “settled” do độ trễ truyền tin. Hệ thống không được lùi trạng thái giao dịch từ settled về accepted.

Quy tắc nghiệp vụ:

- Lưu từng callback với message ID, timestamp nguồn và timestamp nhận.
- Liên kết callback với Payment Instruction ID/Transaction ID.
- Nhận diện message ID trùng.
- Áp dụng trạng thái theo quy tắc chuyển trạng thái hợp lệ.
- Không tạo journal mới chỉ vì nhận callback.
- Nếu callback mâu thuẫn, chuyển tra soát thay vì tự chọn kết quả có lợi.
- Settlement phải có đối chiếu với clearing/nostro theo scheme.

Một callback “success” có thể chỉ xác nhận nhận lệnh. Phải biết ý nghĩa mã trạng thái của scheme trước khi cập nhật trạng thái tài chính.

## 15. Giao dịch bị từ chối hoặc trả lại sau khi đã ghi Nợ

Phải phân biệt từ chối trước ghi Nợ, từ chối sau ghi Nợ và trả lại sau settlement.

### Từ chối trước ghi Nợ

Không có journal ghi Nợ khách hàng. Nếu đã tạo hold, giải phóng hold theo quy tắc. Không tạo bút toán hoàn tiền vì chưa có tiền bị ghi Nợ.

### Từ chối sau ghi Nợ nhưng trước settlement

Kiểm tra clearing có đang giữ nghĩa vụ phải trả hay không. Khi có phản hồi từ chối hợp lệ và không có settlement, lập bút toán giải phóng clearing/ghi Có lại tiền gửi khách hàng theo mô hình hạch toán. Liên kết journal hoàn với journal gốc.

### Trả lại sau settlement

Phải có bằng chứng tiền đã quay về nostro/clearing. Khi tiền về, ghi nhận tài khoản nhận tiền/return clearing; sau đó ghi Có lại khách hàng theo quy trình. Không hoàn tiền chỉ dựa trên yêu cầu recall đã gửi.

Phí có được hoàn hay không tùy biểu phí và nguyên nhân trả lại. Không tự động hoàn phí cùng tiền gốc.

## 16. Giao dịch chưa rõ kết quả ở trạng thái cuối ngày

Nếu đến thời điểm chốt ngày vẫn chưa rõ, phải ghi nhận thành danh sách pending/unknown riêng:

- Case ID và Transaction ID.
- Request ID/Idempotency Key.
- Journal ID và trạng thái sổ phụ.
- Hold ID, số tiền hold còn lại.
- Payment Instruction ID và trạng thái gửi.
- Clearing/settlement reference.
- Số tiền, đồng tiền và ngày nghiệp vụ/value date.
- Thời điểm gửi, phản hồi gần nhất và nguồn phản hồi.
- Chủ xử lý, ngày dự kiến và SLA.
- Hành động tiếp theo và điều kiện đóng.

Không ép các lệnh unknown thành success hoặc failed để hoàn tất báo cáo. Báo cáo cuối ngày phải tách số lệnh đã ghi sổ, đã settlement, pending, unknown, rejected, returned và retry duplicate.

### Ảnh hưởng đến số dư cuối ngày

Nếu đã ghi Nợ khách hàng và Có clearing, số dư tiền gửi cuối ngày đã giảm; clearing phản ánh nghĩa vụ chưa quyết toán. Nếu mới hold, số dư sổ cái chưa giảm nhưng số dư khả dụng giảm. Nếu chưa ghi sổ và chưa hold, số dư không thay đổi. Báo cáo phải phản ánh đúng ba trường hợp này.

## 17. Tra soát ngân hàng đối tác

Khi payment rail hoặc ngân hàng nhận chưa có kết quả, hồ sơ tra soát phải chứa:

- Payment Instruction ID và end-to-end reference.
- Ngân hàng gửi/nhận và thông tin định tuyến.
- Số tiền, đồng tiền, ngày giá trị.
- Thời điểm gửi và phản hồi cuối cùng.
- Trạng thái core banking, sổ phụ và GL.
- Journal ID, clearing và sao kê nostro liên quan.
- Yêu cầu xác nhận: đã nhận, đã settlement, đã ghi Có, bị từ chối hay trả lại.
- Mã tra soát, thời điểm gửi, phản hồi và người phụ trách.

Không gửi tra soát mới cho cùng lệnh mà không liên kết hồ sơ trước. Không khẳng định ngân hàng nhận đã ghi Có nếu phản hồi chỉ xác nhận nhận thông điệp.

## 18. Giao dịch cùng tài khoản, cùng số tiền nhưng độc lập

Một tài khoản có thể phát sinh nhiều lệnh giống nhau trong thời gian cao điểm: trả hai hóa đơn cùng giá trị, chuyển cho cùng người nhận theo hai hợp đồng hoặc gửi hai lần theo chỉ thị riêng. Hệ thống phải bảo toàn từng lệnh.

Để xác định độc lập, kiểm tra:

- Hai chỉ thị khách hàng riêng.
- Hai Request ID hoặc mã tham chiếu nguồn riêng.
- Hai Transaction ID riêng.
- Nội dung và mục đích giao dịch được xác nhận riêng.
- Mỗi lệnh qua kiểm tra số dư, hạn mức và phê duyệt riêng.
- Hai Payment Instruction/settlement reference tương ứng nếu đều được gửi.

Ví dụ số dư khả dụng 50.000.000 VND, khách hàng tạo TX-A và TX-B mỗi lệnh 20.000.000 VND. Nếu cả hai được xác nhận riêng và hệ thống xử lý tuần tự, cả hai có thể thành công, còn 10.000.000 VND trước phí. Nếu TX-B chỉ là retry của TX-A, chỉ một lần ghi Nợ 20 triệu được phép xảy ra.

Không gộp hai lệnh độc lập để giảm số dòng đối soát; không coi retry là lệnh mới vì timestamp khác nhau.

## 19. Đối chiếu journal và tài khoản kế toán

Đối soát phải kiểm tra journal gốc và journal phụ:

- Journal ghi Nợ tiền gửi khách hàng.
- Journal thu phí/thuế.
- Journal Có clearing khi tạo nghĩa vụ thanh toán.
- Journal settlement clearing/nostro.
- Journal hoàn/đảo nếu có.
- Journal suspense khi chưa xác định người hưởng.

Mỗi journal phải cân bằng theo đồng tiền hoặc cơ chế quy đổi được quy định. Không cộng trực tiếp các đồng tiền khác nhau để cân journal.

### Ví dụ lệnh 20 triệu, phí 3 nghìn

Khi ghi Nợ:

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng | Nợ | 20.000.000 |
| Phải trả clearing | Có | 20.000.000 |
| Tiền gửi khách hàng | Nợ | 3.000 |
| Thu nhập phí | Có | 3.000 |

Khi settlement:

| Tài khoản GL minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả clearing | Nợ | 20.000.000 |
| Nostro | Có | 20.000.000 |

Nếu retry tạo journal ghi Nợ thứ hai, phải xác định đó là journal trùng hay lệnh độc lập bằng chỉ thị và mã gốc. Không đảo journal trước khi xác định tiền đã đi một hay hai lần.

## 20. Quy trình kết luận và đóng từng lệnh

Một lệnh chỉ được đóng khi:

1. Transaction ID gốc đã được nhận diện.
2. Chỉ thị và phê duyệt hợp lệ được xác định.
3. Trạng thái sổ phụ và GL rõ ràng.
4. Hold đã được tiêu thụ hoặc giải phóng đúng.
5. Payment instruction và trạng thái payment rail rõ ràng.
6. Clearing/nostro khớp trạng thái settlement.
7. Trạng thái ngân hàng nhận được xác minh đến mức bằng chứng cho phép.
8. Nếu bị trả lại, tiền về và bút toán hoàn được đối chiếu.
9. Retry và giao dịch độc lập đã được phân loại đúng.
10. Số dư trước/sau, phí, hạn mức và lãi liên quan được kiểm tra.
11. Hồ sơ có người xử lý, người duyệt, bằng chứng và kết luận.

Nếu một chặng ngoài quyền truy cập của ngân hàng gửi chưa được xác minh, hồ sơ phải giữ trạng thái tra soát hoặc kết luận có giới hạn. Không đóng như đã ghi Có người thụ hưởng nếu chỉ có xác nhận settlement.

## 21. Quản lý tuổi tồn và escalation

Mỗi lệnh unknown/pending cần có tuổi tồn tính từ thời điểm phù hợp theo loại giao dịch. Không dùng cùng một SLA cho chuyển khoản nội bộ, thanh toán nhanh, clearing theo lô và chuyển tiền quốc tế.

Thông tin theo dõi:

- Thời điểm bắt đầu unknown.
- Thời điểm gửi tra soát và phản hồi cuối.
- Tuổi tồn theo giờ/ngày làm việc.
- Số tiền và đồng tiền.
- Số dư/hold/clearing đang bị ảnh hưởng.
- Người phụ trách và đơn vị đối tác.
- Hạn xử lý và mức độ ưu tiên.
- Lần cập nhật gần nhất và hành động tiếp theo.

Escalate khi:

- Tài khoản khách hàng đã bị ghi Nợ nhưng không xác định được payment instruction.
- Có dấu hiệu ghi Nợ trùng hoặc hai payment instruction cùng một yêu cầu.
- Tiền đã settlement nhưng ngân hàng nhận không xác nhận ghi Có/trả lại.
- Hold tồn sau khi giao dịch đã post hoặc đã bị từ chối.
- Clearing/nostro lệch quá SLA.
- Batch có dòng không truy được transaction ID/journal.
- Giao dịch ảnh hưởng số dư, hạn mức, lãi/phí hoặc kỳ đã khóa.

Không tự động xóa lệnh khỏi danh sách unknown chỉ vì quá thời gian chờ.

## 22. Tải cao, độ trễ và tính đúng của số dư

Đợt cao điểm có thể làm tăng số lệnh pending, callback trùng, file gửi lại và batch xử lý một phần. Yêu cầu nghiệp vụ:

- Mỗi yêu cầu có Request ID/Idempotency Key và Transaction ID duy nhất theo phạm vi.
- Retry cùng yêu cầu không tạo hold, ghi Nợ, payment instruction hoặc journal trùng.
- Hai yêu cầu độc lập có mã riêng được kiểm tra và ghi sổ riêng.
- Mọi giao dịch có trạng thái chi tiết theo từng chặng.
- Số dư khả dụng tính đúng hold, phong tỏa, giao dịch đã post và hạn mức.
- Khi chuyển hold sang posting, hold được tiêu thụ/giải phóng đúng một lần.
- Sổ phụ và GL không được lệch không kiểm soát; ngoại lệ có mã và chủ xử lý.
- Batch có số dòng/tổng tiền theo đồng tiền và trạng thái từng dòng.
- Callback trùng hoặc đến sai thứ tự không làm lùi trạng thái hoặc tạo journal mới.
- Clearing/nostro được đối chiếu với payment rail và sao kê.
- Giao dịch unknown có tuổi tồn, người phụ trách và SLA.
- Kết quả đối soát có thể truy ngược từ báo cáo tổng đến từng lệnh/journal.

### Ví dụ đồng thời và timeout

Tài khoản có 50.000.000 VND khả dụng. Hai lệnh độc lập TX-A và TX-B mỗi lệnh 20.000.000 VND được tiếp nhận gần như đồng thời. Nếu cả hai đủ điều kiện và được xử lý tuần tự, tổng ghi Nợ là 40 triệu, còn 10 triệu trước phí. Nếu TX-A timeout và được gửi lại cùng idempotency key, lần gửi lại phải trả trạng thái TX-A; không tạo lệnh thứ ba. Nếu hệ thống chỉ còn 10 triệu khả dụng, một lệnh mới 20 triệu phải bị từ chối hoặc chờ theo chính sách, không được ghi Nợ vượt số dư/hạn mức.

### Độ trễ và SLA

Đo riêng:

1. p95/p99 từ tiếp nhận đến xác định trạng thái core banking.
2. p95/p99 từ ghi Nợ đến gửi payment instruction.
3. Thời gian nhận ACK/response từ payment rail.
4. Thời gian từ gửi lệnh đến settlement.
5. Thời gian cập nhật clearing/nostro sau settlement.
6. Thời gian tra soát ngân hàng nhận.
7. Thời gian giải phóng hold sau thất bại.
8. Tuổi tồn của lệnh unknown/pending.
9. Tỷ lệ retry tạo giao dịch/journal trùng.
10. Tỷ lệ lệch sổ phụ-GL và clearing-nostro sau batch.

SLA cần quy định theo kênh và loại thanh toán. Không đánh giá đạt chỉ bằng tốc độ phản hồi ứng dụng nếu tiền vẫn bị giữ sai, ghi Nợ trùng hoặc trạng thái thanh toán chưa rõ.

## 23. Tiêu chí đóng hồ sơ sau cao điểm

Hồ sơ tổng hợp sau cao điểm cần cho biết:

- Tổng số lệnh nhận trong đợt.
- Số lệnh ghi sổ thành công.
- Số lệnh đã gửi/chấp nhận/settlement.
- Số lệnh đã xác nhận ghi Có người thụ hưởng nếu có dữ liệu.
- Số lệnh rejected/returned.
- Số lệnh pending/unknown.
- Số lệnh retry duplicate và số giao dịch độc lập.
- Tổng tiền và phí theo từng đồng tiền.
- Tổng hold còn tồn.
- Số dư clearing/suspense và tuổi tồn.
- Số journal bổ sung/đảo/hoàn.
- Chênh lệch sổ phụ-GL và clearing-nostro.
- Vụ việc đã đóng/chưa đóng, chủ xử lý và SLA.

Tổng số lượng và số tiền phải đối chiếu được với file/kênh nguồn. Không cộng lệnh retry thành giao dịch mới; không bỏ lệnh độc lập vì cùng số tiền.

## 24. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra đối soát từng lệnh sau cao điểm, tác động đến số dư và cách xác nhận kết quả. Thời hạn pending/unknown phải lấy từ SLA thực tế của từng kênh/scheme.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| PL-01 | Ứng dụng timeout sau khi gửi lệnh | Trạng thái là timeout/unknown; không tự kết luận thất bại |
| PL-02 | Có Request ID nhưng chưa có Transaction ID | Xác định lệnh đã được core tiếp nhận hay chưa trước khi xử lý tiếp |
| PL-03 | Có Hold ID nhưng chưa có journal ghi Nợ | Số dư sổ cái giữ nguyên, khả dụng giảm theo hold |
| PL-04 | Sổ phụ có entry ghi Nợ và Journal ID | Xác nhận tiền gửi khách hàng đã giảm |
| PL-05 | Sổ phụ ghi Nợ nhưng GL thiếu | Tạo ngoại lệ subledger-GL; không ghi Nợ khách hàng lần hai |
| PL-06 | GL ghi Nợ nhưng sổ phụ thiếu | Xác minh journal; phục hồi entry hoặc xử lý journal theo căn cứ |
| PL-07 | Có journal ghi Nợ và hold vẫn active | Xác minh hold đã được tiêu thụ; giải phóng đúng một lần, không ghi Có tiền gửi |
| PL-08 | Đã ghi Nợ nhưng chưa có Payment Instruction ID | Xác định lỗi bước gửi; tiếp tục giao dịch gốc hoặc hủy theo chính sách |
| PL-09 | Có trạng thái send requested nhưng chưa có ACK | Chưa kết luận payment rail đã nhận lệnh |
| PL-10 | Payment rail đã chấp nhận nhưng chưa settlement | Giữ trạng thái pending và clearing phù hợp; không gửi lệnh mới |
| PL-11 | Có settlement reference và sao kê nostro khớp | Xác nhận tiền đã settlement; không ghi Nợ khách hàng lần hai |
| PL-12 | Chỉ có settlement, chưa có xác nhận beneficiary credit | Kết luận đúng phạm vi; tiếp tục tra soát ngân hàng nhận nếu cần |
| PL-13 | Callback settled đến trước callback accepted | Không làm lùi trạng thái; lưu cả hai message và áp dụng chuyển trạng thái hợp lệ |
| PL-14 | Cùng callback/message ID được gửi hai lần | Nhận diện trùng; không tạo journal settlement thứ hai |
| PL-15 | Retry cùng Request ID/Idempotency Key và cùng nội dung | Trả trạng thái giao dịch gốc; không tạo hold/journal/payment instruction mới |
| PL-16 | Cùng Idempotency Key nhưng payload đổi số tiền | Báo xung đột; không ghi đè giao dịch gốc |
| PL-17 | Hai lệnh độc lập mỗi lệnh 20 triệu trên 100 triệu khả dụng | Ghi nhận hai lệnh riêng nếu đủ điều kiện; còn 60 triệu trước phí |
| PL-18 | Một lệnh 20 triệu bị gửi lại cùng mã | Chỉ một tác động ghi Nợ 20 triệu |
| PL-19 | Hai lệnh cùng số tiền và người nhận nhưng hai chỉ thị riêng | Không gộp/đảo; giữ hai Transaction ID |
| PL-20 | Một lệnh bị từ chối trước ghi Nợ và có hold | Giải phóng hold; không tạo bút toán hoàn tiền |
| PL-21 | Lệnh bị từ chối sau khi đã ghi Nợ, chưa settlement | Xử lý clearing và ghi Có lại khách hàng theo phản hồi có thẩm quyền |
| PL-22 | Lệnh bị trả lại sau settlement | Chờ bằng chứng tiền về; ghi nhận return và hoàn khách hàng theo quy trình |
| PL-23 | Recall đã gửi nhưng chưa có phản hồi | Trạng thái recall pending; không coi đã thu hồi thành công |
| PL-24 | Tiền đã về nostro nhưng khách hàng chưa được hoàn | Đối chiếu return clearing và ghi Có khách hàng đúng một lần |
| PL-25 | Phí được thu riêng khi chuyển 20 triệu | Clearing phản ánh 20 triệu; phí được hạch toán riêng |
| PL-26 | Hold 20 triệu trên số dư 100 triệu | Số dư sổ cái 100 triệu, khả dụng 80 triệu |
| PL-27 | Hold được chuyển thành ghi Nợ 20 triệu | Sổ cái còn 80 triệu; hold về 0; khả dụng không bị giảm hai lần |
| PL-28 | Giao dịch thất bại trước ghi Nợ | Giải phóng hold và khôi phục khả dụng; không tạo journal hoàn gốc |
| PL-29 | Batch 1.000 dòng có 920 success, 30 rejected, 20 pending, 15 unknown, 10 callback duplicate, 5 lỗi | Phân loại đủ 1.000 dòng, không chạy lại như lệnh mới |
| PL-30 | Chạy lại batch có 920 dòng đã post | Không ghi sổ lại 920 dòng thành công |
| PL-31 | 15 dòng unknown trong batch | Tra cứu theo mã gốc trước retry; giữ tuổi tồn và chủ xử lý |
| PL-32 | 20 dòng đã ghi Nợ nhưng pending settlement | Clearing khớp 20 dòng; không ghi Nợ lại |
| PL-33 | 10 callback duplicate | Không tạo journal mới; lưu message ID và trạng thái trùng |
| PL-34 | 5 dòng lỗi dữ liệu | Có mã lỗi và hồ sơ riêng; không gộp vào unknown |
| PL-35 | Settlement đã có trên nostro nhưng clearing GL còn treo | Bổ sung journal settlement đúng số tiền; sổ phụ không đổi |
| PL-36 | Clearing còn treo và chưa có bằng chứng tiền đi | Giữ timing item, không tạo journal settlement giả |
| PL-37 | Tiền đến thiếu thông tin người hưởng | Ghi suspense và tra soát; không ghi Có tài khoản suy đoán |
| PL-38 | Ngân hàng nhận xác nhận đã ghi Có người thụ hưởng | Lưu xác nhận với payment reference và kết luận đúng phạm vi |
| PL-39 | Không có dữ liệu xác nhận beneficiary credit | Nêu giới hạn bằng chứng; không kết luận người nhận đã có tiền |
| PL-40 | Sổ phụ và GL lệch sau đợt cao điểm | Có danh sách transaction/journal gây lệch và chủ xử lý |
| PL-41 | Giao dịch có nhiều journal (gốc, phí, settlement) | Tất cả journal liên kết Transaction ID; không coi là nhiều lệnh khách hàng |
| PL-42 | Giao dịch có journal đảo/hoàn | Journal mới tham chiếu journal gốc; không xóa lịch sử |
| PL-43 | Hai giao dịch đồng thời trên cùng tài khoản | Số dư/hạn mức được kiểm tra tuần tự; không vượt khả dụng |
| PL-44 | Giao dịch pending qua business date | Giữ ngày gốc, trạng thái và clearing; cập nhật ngày theo quy tắc sản phẩm |
| PL-45 | Lệnh unknown cuối ngày | Có Case ID, mã gốc, số dư/hold/clearing và thời hạn tra soát |
| PL-46 | Lệnh unknown vượt SLA | Escalate; không tự xóa hoặc đổi thành failed |
| PL-47 | Đối soát tổng batch theo đồng tiền | Số dòng, tổng tiền, phí, Nợ/Có và trạng thái khớp file nguồn |
| PL-48 | Retry trong tải cao tạo nguy cơ ghi Nợ trùng | Chỉ một lần tác động tài chính cho cùng yêu cầu |
| PL-49 | Hai lệnh độc lập cùng số tiền và người nhận | Hai chuỗi chỉ thị/journal riêng được giữ nguyên |
| PL-50 | Báo cáo sau cao điểm | Phân biệt success, rejected, returned, pending, unknown, duplicate retry; có p95/p99, tuổi tồn và sai lệch |

### Những lỗi nghiệp vụ cần tránh

- Coi timeout là thất bại và gửi lệnh mới ngay.
- Coi đã ghi Nợ là đã settlement hoặc người nhận đã được ghi Có.
- Coi ACK nhận thông điệp là xác nhận thanh toán hoàn tất.
- Giải phóng hold khi lệnh có thể đã gửi/settlement mà chưa tra cứu.
- Giữ hold sau khi đã ghi Nợ hoặc giải phóng hold hai lần.
- Ghi Nợ khách hàng lần hai khi callback hoặc batch được gửi lại.
- Coi hai lệnh cùng số tiền/người nhận là trùng nếu có hai chỉ thị hợp lệ.
- Coi một Transaction ID có nhiều journal là nhiều giao dịch khách hàng.
- Ghi Có hoàn tiền khi tiền chưa về và chưa có căn cứ.
- Ghi journal settlement khi chưa có sao kê/phản hồi quyết toán.
- Gộp số liệu pending và unknown vào success để làm đẹp báo cáo.
- Đóng hồ sơ khi clearing/nostro chưa được đối chiếu.
- Không theo dõi tuổi tồn và người chịu trách nhiệm cho lệnh chưa rõ.
- Đánh giá SLA chỉ bằng tốc độ phản hồi ứng dụng mà bỏ qua tính đúng của số dư.

Một lệnh sau cao điểm chỉ được coi là đã rõ kết quả khi ngân hàng xác định được trạng thái tại từng chặng và đối chiếu được tác động tiền tương ứng. Retry cùng yêu cầu không được tạo tác động lần hai; hai lệnh độc lập phải được giữ riêng. Với lệnh chưa thể xác minh, cần giữ nguyên mã gốc, số dư/hold/clearing đúng trạng thái, mở hồ sơ tra soát có chủ xử lý và thời hạn, rồi chỉ đóng khi có bằng chứng hoặc quyết định ngoại lệ hợp lệ.
