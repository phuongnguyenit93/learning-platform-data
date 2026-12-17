# Theo dõi yêu cầu giữa ngân hàng gửi và ngân hàng nhận

Khi khách hàng chuyển tiền liên ngân hàng nhưng người thụ hưởng chưa nhận được tiền, ngân hàng gửi và ngân hàng nhận phải phối hợp tra soát theo cùng một giao dịch gốc. Khách hàng có thể hỏi tiền đang ở đâu, yêu cầu kiểm tra người nhận đã được ghi có hay chưa, hoặc đề nghị thu hồi lệnh chuyển nhầm. Đây là những yêu cầu khác nhau và không có cùng tác động tài chính.

**Inquiry/tra soát** là yêu cầu tìm hiểu trạng thái hoặc làm rõ dữ liệu của giao dịch. **Recall/đề nghị thu hồi** là yêu cầu ngân hàng nhận xem xét ngăn chặn hoặc trả lại tiền nếu còn đủ điều kiện. **Return/hoàn trả** là kết quả tiền thực tế được chuyển ngược về ngân hàng gửi theo quy tắc tuyến. Một yêu cầu inquiry không tự động hủy lệnh; một yêu cầu recall không bảo đảm thu hồi được tiền; và một thông điệp return chỉ được xem là hoàn tất tài chính khi tiền hoàn được xác nhận, hạch toán và đối chiếu.

Bài này theo dõi một giao dịch 12.000.000 VND giữa hai ngân hàng, từ khi khách hàng bị ghi nợ đến khi ngân hàng nhận xác nhận ghi có hoặc trả tiền. Trọng tâm là mã tham chiếu, trạng thái hai phía, thời hạn phản hồi, bằng chứng, bút toán và biến động số dư. Mỗi tuyến thanh toán có thể quy định mã thông điệp, thời hạn và khả năng recall khác nhau; các mốc trong ví dụ là giả định học tập.

## 1. Phân biệt các yêu cầu và sự kiện

| Thuật ngữ | Mục đích | Có tự làm thay đổi số dư không? | Kết quả cần theo dõi |
|---|---|---|---|
| Inquiry/tra soát | Hỏi trạng thái, xác minh người nhận, ngày ghi có, lý do chậm hoặc sai lệch. | Không. Đây là yêu cầu thông tin. | Phản hồi trạng thái và bằng chứng từ ngân hàng nhận/tuyến thanh toán. |
| Recall/đề nghị thu hồi | Đề nghị ngăn chặn hoặc thu hồi giao dịch đã gửi. | Không, chỉ gửi yêu cầu chưa làm tiền quay về. | Ngân hàng nhận chấp thuận, từ chối hoặc không thể thu hồi; có thể cần sự đồng ý người nhận. |
| Cancellation/hủy | Hủy lệnh trước khi giao dịch trở nên không thể hủy theo quy tắc tuyến. | Nếu lệnh chưa ghi nợ thì có thể giải phóng hold; nếu đã ghi nợ phải có xử lý tài chính tương ứng. | Xác nhận hủy cuối cùng và trạng thái hold/bút toán. |
| Reject/từ chối | Ngân hàng hoặc hệ thống thanh toán từ chối lệnh trước khi hoàn tất. | Có thể chưa ghi nợ hoặc có thể phát sinh hoàn tiền nếu đã ghi nợ trước đó. | Lý do từ chối, khoản tiền đã/đang hoàn và phí. |
| Return/hoàn trả | Chuyển tiền trở lại ngân hàng gửi sau khi lệnh không thể ghi có hoặc có căn cứ hoàn trả. | Có, khi khoản hoàn thực sự được quyết toán và hạch toán. | Mã tham chiếu return, số tiền, phí, ngày quyết toán và ghi có lại khách hàng. |
| Complaint/khiếu nại | Khách hàng phản ánh quyền lợi bị ảnh hưởng và yêu cầu xử lý theo quy trình khiếu nại. | Không tự tạo bút toán hoàn tiền. | Kết luận, trách nhiệm, biện pháp khắc phục và thông báo. |

Không dùng trạng thái “đang tra soát” thay cho trạng thái giao dịch thanh toán. Một lệnh có thể đã quyết toán nhưng hồ sơ inquiry vẫn đang mở vì ngân hàng nhận chưa xác nhận ghi có. Ngược lại, inquiry có thể đã được trả lời nhưng giao dịch vẫn đang chờ quyết toán.

## 2. Hồ sơ tình huống và dữ kiện ban đầu

Ngày 15/12/2026, khách hàng Nguyễn An chuyển 12.000.000 VND từ Ngân hàng A sang tài khoản của Trần Bình tại Ngân hàng B. An nhập đúng số tiền nhưng sau đó cho biết người nhận chưa thấy tiền. Ngân hàng A đã ghi nợ tài khoản An và gửi lệnh qua tuyến thanh toán.

| Dữ kiện | Giá trị giả định |
|---|---|
| Người chuyển | Nguyễn An, CIF A-10025 |
| Ngân hàng gửi | Ngân hàng A |
| Tài khoản nguồn | A-10025-01, VND |
| Số dư sổ cái trước lệnh | 25.000.000 VND |
| Số dư khả dụng trước lệnh | 25.000.000 VND |
| Người thụ hưởng | Trần Bình |
| Ngân hàng nhận | Ngân hàng B |
| Tài khoản thụ hưởng | B-20040-02, VND |
| Số tiền chuyển | 12.000.000 VND |
| Phí chuyển tiền | 5.000 VND, thu riêng |
| Tổng ghi nợ khách hàng | 12.005.000 VND |
| Mã yêu cầu khách hàng | PAY-20261215-014 |
| Mã giao dịch Ngân hàng A | A-TRF-20261215-014 |
| Mã tham chiếu thanh toán | RAIL-884201 |
| Thời điểm tiếp nhận | 15/12/2026, 10:02 |
| Thời điểm ghi nợ nguồn | 15/12/2026, 10:03 |
| Thời điểm gửi sang tuyến | 15/12/2026, 10:04 |

Giả định của tình huống:

- Lệnh đã qua kiểm tra quyền, tài khoản nguồn, hạn mức và thông tin người nhận ở mức ngân hàng gửi.
- Ngân hàng A đã ghi nợ 12.005.000 VND, gồm tiền gốc 12.000.000 VND và phí 5.000 VND.
- Tuyến thanh toán xác nhận đã chuyển nghĩa vụ thanh toán đến Ngân hàng B.
- Ngân hàng B nhận được khoản tiền nhưng giao dịch chưa được phân bổ vào tài khoản Bình do cần xác minh một trường dữ liệu.
- Sau đó An đề nghị tra soát; chưa có yêu cầu recall trong bước đầu.
- Phí và thời hạn phản hồi cụ thể phụ thuộc điều khoản sản phẩm và quy tắc tuyến.

Mục tiêu của việc tra soát là xác định khoản tiền đã đến đâu, vì sao chưa ghi có, bên nào đang xử lý, cần bổ sung dữ liệu gì và khi nào có thể kết luận. Trong suốt quá trình, An không bị ghi nợ thêm và Bình không được ghi có giả định khi chưa đủ căn cứ.

## 3. Các bên tham gia và trách nhiệm

| Bên tham gia | Trách nhiệm chính | Bằng chứng cần cung cấp |
|---|---|---|
| Khách hàng/người chuyển | Cung cấp mã giao dịch, chứng từ, nội dung chuyển và mô tả vấn đề. | Biên nhận, thời điểm lập lệnh, tài khoản nguồn và thông tin người nhận. |
| Ngân hàng gửi (A) | Tiếp nhận inquiry/recall, xác minh lệnh gốc, gửi yêu cầu đúng tuyến, cập nhật khách hàng và hạch toán khi có kết quả. | Lệnh gốc, bút toán ghi nợ/phí, mã thông điệp, trạng thái gửi và quyết toán. |
| Hệ thống thanh toán/trung gian | Chuyển thông điệp, clearing/settlement, cung cấp mã và trạng thái theo quy tắc tuyến. | Mã phiên, mã tham chiếu, thời điểm nhận, trạng thái quyết toán, thông điệp trả về. |
| Ngân hàng nhận (B) | Tra cứu tiền đến, xác minh người thụ hưởng, tài khoản, khoản chờ phân bổ và kết quả ghi có/hoàn trả. | Bằng chứng nhận tiền, trạng thái tài khoản đích, bút toán ghi có hoặc lý do chưa phân bổ. |
| Người thụ hưởng | Xác nhận thông tin hoặc phối hợp hoàn trả nếu quy trình và căn cứ yêu cầu. | Xác nhận nhận tiền, thông tin tài khoản hoặc chấp thuận thu hồi khi cần. |
| Đơn vị xử lý tra soát | Theo dõi hạn phản hồi, phân loại nguyên nhân, điều phối các bên và đóng hồ sơ. | Nhật ký trao đổi, mốc thời gian, kết luận và phê duyệt. |

Ngân hàng A là đầu mối tiếp nhận yêu cầu của An nếu An giao dịch qua A. A không được yêu cầu khách hàng tự liên hệ ngân hàng B để giải quyết một giao dịch do A khởi tạo, trừ khi quy trình cụ thể quy định khách hàng cần phối hợp bổ sung chứng từ. Trao đổi nghiệp vụ giữa hai ngân hàng phải sử dụng kênh được chấp nhận và người gửi có thẩm quyền.

## 4. Dữ liệu bắt buộc để lần theo giao dịch

Tra soát phải bám theo định danh giao dịch gốc, không chỉ tìm theo tên người chuyển hoặc số tiền. Hồ sơ tối thiểu gồm:

| Nhóm dữ liệu | Trường cần có | Mục đích |
|---|---|---|
| Định danh lệnh | Mã yêu cầu, mã giao dịch ngân hàng gửi, mã tham chiếu tuyến, mã món nếu là giao dịch theo lô. | Nối yêu cầu khách hàng với thông điệp và bút toán ở hai ngân hàng. |
| Người chuyển | CIF, tài khoản nguồn, tên chủ tài khoản. | Xác minh đúng khách hàng và tài khoản đã ghi nợ. |
| Người nhận | Tên, ngân hàng, số tài khoản, đồng tiền. | Tra cứu đúng tài khoản đích. |
| Giá trị | Tiền gốc, phí, tổng ghi nợ, đồng tiền. | Đối chiếu số tiền giữa lệnh, quyết toán và ghi có. |
| Thời gian | Ngày giờ tạo, xác thực, ghi nợ, gửi, clearing, settlement, nhận và ghi có. | Xác định giao dịch đang dừng ở chặng nào. |
| Thông điệp | Loại thông điệp, mã tham chiếu, mã phản hồi, lý do reject/return. | Phân biệt inquiry, recall, reject và return. |
| Hạch toán | Bút toán nguồn, tài khoản phải trả/chờ thanh toán, tài khoản quyết toán, bút toán hoàn nếu có. | Chứng minh tiền đã bị ghi nợ, đã quyết toán hoặc đã hoàn. |
| Tra soát | Mã hồ sơ, loại yêu cầu, ngày gửi, hạn trả lời, bên xử lý, lịch sử nhắc/escalation. | Quản lý tiến độ và trách nhiệm. |

Nếu mã tham chiếu tuyến bị thiếu hoặc sai, ngân hàng gửi phải tra cứu bằng các trường bổ trợ theo quy tắc của tuyến, sau đó xác nhận lại mã chính xác. Không dùng riêng số tiền và thời điểm gần nhau để ghép một khoản thanh toán với một yêu cầu tra soát.

## 5. Dòng thời gian và trạng thái của giao dịch gốc

| Ngày/giờ | Sự kiện | Trạng thái giao dịch | Tác động tài chính |
|---|---|---|---|
| 15/12, 10:02 | An xác nhận lệnh 12.000.000 VND | Đã tiếp nhận | Chưa có thay đổi nếu chưa ghi nợ/giữ tiền. |
| 15/12, 10:03 | A ghi nợ nguồn và thu phí | Đã ghi nợ | Số dư An giảm 12.005.000 VND. |
| 15/12, 10:04 | A gửi thông điệp thanh toán | Đã gửi | Theo dõi nghĩa vụ chuyển tiền đi. |
| 15/12, 10:05 | Tuyến xác nhận quyết toán đến B | Đã quyết toán giữa các ngân hàng | Nghĩa vụ thanh toán của A được tất toán theo xác nhận tuyến. |
| 15/12, 10:06 | B nhận tiền nhưng chưa phân bổ | Đã nhận, chờ phân bổ | B theo dõi khoản phải trả chờ phân bổ; Bình chưa được ghi có. |
| 15/12, 11:20 | An hỏi tiền chưa đến | Inquiry mở | Không tạo bút toán mới. |
| 15/12, 13:00 | A gửi inquiry cho B | Đang chờ phản hồi | Không làm thay đổi số dư. |
| 15/12, 15:10 | B phản hồi thiếu thông tin xác minh người hưởng | Đã có phản hồi một phần | Khoản tiền tiếp tục chờ phân bổ. |
| 16/12, 09:30 | A bổ sung dữ liệu hợp lệ theo xác nhận của An | Đang xác minh | Chưa ghi có cho đến khi B xác nhận đủ điều kiện. |
| 16/12, 10:15 | B xác nhận ghi có cho Bình | Đã ghi có người nhận | Giao dịch hoàn tất theo mục tiêu ban đầu; inquiry có thể đóng. |

Các trạng thái thanh toán và trạng thái tra soát được quản lý riêng. Tại 15/12 lúc 15:10, giao dịch đã quyết toán giữa các ngân hàng nhưng inquiry vẫn mở và người thụ hưởng chưa nhận được tiền. Không được đánh dấu lệnh gốc thất bại hoặc ghi có lại cho An chỉ vì Bình chưa thấy tiền.

## 6. Phân biệt trạng thái thông điệp với trạng thái tiền

Thông điệp có thể đã được gửi hoặc được xác nhận mà tiền chưa đến trạng thái khách hàng có thể sử dụng. Cần theo dõi riêng:

| Trạng thái thông điệp | Trạng thái tiền | Cách hiểu |
|---|---|---|
| Đã tạo, chưa gửi | Chưa rời ngân hàng gửi | Lệnh có thể còn hủy được theo quy tắc nội bộ. |
| Đã gửi, chưa có phản hồi | Chưa xác định | Không được kết luận thất bại; phải tra cứu theo mã thông điệp. |
| Đã nhận tại hệ thống thanh toán | Đang clearing/settlement | Tuyến đã tiếp nhận nhưng chưa chắc nghĩa vụ đã quyết toán. |
| Đã quyết toán | Tiền đã chuyển giữa các ngân hàng | Ngân hàng nhận có thể còn bước phân bổ hoặc kiểm tra. |
| Ngân hàng nhận đã ghi có | Số dư khách hàng nhận tăng | Có thể thông báo đã ghi có nếu bằng chứng đủ. |
| Có thông điệp return | Chưa chắc tiền đã về ngân hàng gửi | Cần xác nhận quyết toán khoản return và hạch toán hoàn. |
| Return đã quyết toán | Tiền đã quay lại ngân hàng gửi | Ngân hàng gửi ghi có lại khách hàng theo quy tắc. |

Không dùng thông điệp “accepted” để khẳng định người nhận đã có tiền. Không dùng thông điệp “return initiated” để khẳng định tiền đã về tài khoản ngân hàng gửi. Cần kiểm tra kết quả thanh toán và bút toán tương ứng.

## 7. Quy trình inquiry giữa ngân hàng gửi và ngân hàng nhận

Quy trình tra soát một khoản chưa được người nhận ghi có:

1. **Tiếp nhận từ khách hàng:** A ghi nhận nội dung phản ánh, mã giao dịch, ngày giờ, số tiền, tài khoản nhận và chứng từ khách hàng có.
2. **Xác minh giao dịch gốc:** A kiểm tra lệnh, quyền, số tiền, bút toán ghi nợ/phí và trạng thái gửi.
3. **Xác định chặng hiện tại:** kiểm tra trạng thái tại hệ thống thanh toán, tài khoản quyết toán và phản hồi từ B.
4. **Mở hồ sơ inquiry:** cấp mã tra soát riêng nhưng liên kết mã giao dịch gốc; xác định câu hỏi cụ thể cần B trả lời.
5. **Gửi yêu cầu qua kênh hợp lệ:** chuyển mã tham chiếu, số tiền, ngày, tài khoản nhận và loại câu hỏi theo định dạng tuyến.
6. **Theo dõi hạn phản hồi:** ghi nhận thời điểm gửi, hạn phản hồi, trạng thái đã nhận/đang xử lý và nhắc/escalation khi quá hạn.
7. **Đánh giá phản hồi:** kiểm tra bằng chứng ghi có, chờ phân bổ, reject, return hoặc yêu cầu bổ sung.
8. **Cập nhật khách hàng:** thông báo trạng thái thực tế, phần còn chưa xác định và thời hạn cập nhật tiếp theo.
9. **Đóng inquiry:** chỉ đóng khi có kết luận đủ căn cứ, các hành động tài chính cần thiết đã hoàn tất hoặc hồ sơ được chuyển sang quy trình khiếu nại/tra soát tiếp theo.

Yêu cầu inquiry cần đặt câu hỏi cụ thể, ví dụ: “Ngân hàng B đã nhận khoản 12.000.000 VND theo tham chiếu RAIL-884201 chưa?”, “Tài khoản B-20040-02 đã được ghi có chưa?”, “Nếu chưa, khoản tiền đang ở trạng thái chờ nào và cần bổ sung thông tin gì?”. Tránh câu hỏi chung chung như “kiểm tra giao dịch” vì khó xác định kết quả cần trả.

## 8. Quy trình recall và giới hạn thu hồi

Recall là đề nghị thu hồi lệnh đã gửi. Ngân hàng A có thể tiếp nhận đề nghị từ An, nhưng phải xác định giao dịch đang ở trạng thái nào:

| Trạng thái khi nhận yêu cầu recall | Khả năng xử lý |
|---|---|
| Lệnh chưa gửi khỏi A | Có thể hủy theo quy tắc nội bộ; giải phóng hold nếu có. |
| Đã gửi nhưng tuyến chưa quyết toán | Gửi yêu cầu hủy/recall theo quy tắc; chờ xác nhận cuối cùng trước khi giải phóng tiền. |
| Đã quyết toán, B chưa ghi có | A gửi recall; B kiểm tra khoản tiền và có thể chặn phân bổ nếu quy tắc cho phép. |
| B đã ghi có người thụ hưởng | Không thể mặc nhiên thu hồi đơn phương; có thể cần sự đồng ý người nhận hoặc căn cứ pháp lý/quy định tuyến. |
| Người nhận đã sử dụng tiền | Khả năng thu hồi phụ thuộc số dư, quyền thu hồi và sự hợp tác; có thể phải xử lý tranh chấp/thu hồi công nợ. |

Một yêu cầu recall phải nêu lý do, chẳng hạn nhập sai tài khoản, sai số tiền, giao dịch nghi ngờ gian lận hoặc gửi trùng. Mỗi lý do có thể có mã yêu cầu và chứng từ riêng. Ngân hàng A không được hứa chắc chắn hoàn tiền trước khi B xác nhận có thể thu hồi và tiền thực tế quay về.

Nếu recall bị từ chối vì người nhận không đồng ý hoặc tiền không còn khả dụng, giao dịch gốc vẫn có thể hợp lệ và đã hoàn tất. Khi đó inquiry/complaint có thể tiếp tục để xử lý tranh chấp, nhưng không được ghi có lại cho An như một khoản hoàn tiền chưa nhận.

## 9. Return: khi tiền thực sự được chuyển về

Return là sự kiện tài chính khác với inquiry hoặc recall. Return có thể phát sinh khi ngân hàng nhận không thể ghi có, tài khoản không tồn tại/đã đóng, thông tin người hưởng không hợp lệ hoặc có căn cứ hoàn trả theo tuyến.

Hồ sơ return cần có:

- Mã tham chiếu giao dịch gốc.
- Mã tham chiếu return.
- Ngân hàng gửi và ngân hàng nhận.
- Số tiền gốc, số tiền hoàn thực tế, đồng tiền.
- Lý do return và bên khởi tạo.
- Ngày gửi return, ngày quyết toán return và ngày hạch toán ghi có lại khách hàng.
- Phí/khấu trừ, tỷ giá và số tiền ròng được hoàn nếu có.
- Trạng thái khoản tiền tại ngân hàng gửi và trạng thái thông báo khách hàng.

Nếu B trả lại đủ 12.000.000 VND, A ghi nhận khoản tiền về theo thông điệp và quyết toán thực tế, sau đó ghi có lại tài khoản An theo quy tắc. Phí 5.000 VND có được hoàn hay không phụ thuộc biểu phí và lý do return; không tự động cộng phí vào tiền hoàn nếu chưa có căn cứ.

Nếu B chỉ gửi thông điệp return nhưng tiền chưa quyết toán về A, A phải theo dõi khoản hoàn đang chờ. Không ghi có tiền cho An trước khi có căn cứ cho phép ghi có tạm thời theo chính sách.

## 10. Bút toán và biến động số dư trong tình huống

### Khi Ngân hàng A ghi nợ An

Với phí thu riêng:

| Bút toán tại A | Nợ | Có |
|---|---:|---:|
| Ghi nợ tiền gốc và phí tài khoản An | Tiền gửi thanh toán của An: 12.005.000 | — |
| Ghi nhận nghĩa vụ chuyển tiền đi | — | Phải trả thanh toán/chuyển tiền đi: 12.000.000 |
| Ghi nhận phí dịch vụ | — | Thu nhập phí dịch vụ: 5.000 |
| **Tổng** | **12.005.000** | **12.005.000** |

Số dư An:

| Chỉ tiêu | Trước lệnh | Sau ghi nợ |
|---|---:|---:|
| Số dư sổ cái | 25.000.000 VND | 12.995.000 VND |
| Số dư khả dụng | 25.000.000 VND | 12.995.000 VND |

### Khi A quyết toán với tuyến thanh toán

| Bút toán tại A | Nợ | Có |
|---|---:|---:|
| Tất toán nghĩa vụ chuyển tiền đi | Phải trả thanh toán/chuyển tiền đi: 12.000.000 | — |
| Giảm tài khoản quyết toán | — | Tài khoản thanh toán/quyết toán: 12.000.000 |

Sau mốc này, tiền đã được quyết toán sang ngân hàng nhận theo giả định. Số dư An vẫn là 12.995.000 VND; không ghi nợ thêm khi B đang xác minh người nhận.

### Khi Ngân hàng B nhận tiền nhưng chưa phân bổ

| Bút toán khái quát tại B | Nợ | Có |
|---|---:|---:|
| Nhận tiền quyết toán | Tài khoản thanh toán/quyết toán: 12.000.000 | — |
| Theo dõi nghĩa vụ chờ phân bổ | — | Khoản phải trả chờ phân bổ: 12.000.000 |

Số dư tài khoản Bình chưa thay đổi. Khoản phải trả chờ phân bổ là nghĩa vụ của B đối với khoản tiền đã nhận, không phải tiền gửi của Bình.

### Khi B xác minh và ghi có Bình

| Bút toán tại B | Nợ | Có |
|---|---:|---:|
| Phân bổ tiền đến cho Bình | Khoản phải trả chờ phân bổ: 12.000.000 | Tiền gửi thanh toán của Bình: 12.000.000 |

Nếu số dư Bình trước đó là 3.000.000 VND, số dư sau ghi có là 15.000.000 VND, giả định không có giao dịch khác và tài khoản không bị hạn chế.

### Nếu B hoàn trả và A nhận lại tiền

Khi B thực sự quyết toán return 12.000.000 VND về A:

| Bút toán khái quát tại A | Nợ | Có |
|---|---:|---:|
| Nhận tiền hoàn từ tuyến | Tài khoản thanh toán/quyết toán: 12.000.000 | — |
| Ghi có lại tài khoản An | — | Tiền gửi thanh toán của An: 12.000.000 |

Sau hoàn gốc, số dư An trở lại 25.000.000 VND nếu không có giao dịch khác. Phí 5.000 VND chỉ được hoàn thêm khi chính sách quy định hoặc ngân hàng chấp thuận hoàn phí. Nếu phí được hoàn, cần ghi một bút toán riêng có tham chiếu phí gốc.

## 11. Phân biệt inquiry, recall và return qua cùng một ví dụ

| Hành động | Tình huống | Trạng thái giao dịch gốc | Tác động số dư |
|---|---|---|---|
| An hỏi tiền đã đến chưa | A gửi inquiry tới B | Vẫn đang quyết toán/chờ phân bổ tùy trạng thái | Không đổi số dư An hoặc Bình. |
| An yêu cầu thu hồi do nhập sai người nhận | A gửi recall tới B | Vẫn là giao dịch gốc cho đến khi có kết quả recall | Không tự ghi có lại An; không tự ghi nợ Bình. |
| B xác nhận có thể chặn tiền và trả lại | B xử lý recall, khởi tạo return | Chờ tiền hoàn thực tế | Theo dõi khoản return; chưa ghi có An nếu tiền chưa về theo chính sách. |
| A nhận và hạch toán tiền hoàn | Return đã quyết toán | Giao dịch gốc được liên kết với kết quả hoàn | Ghi có lại An theo số tiền thực nhận; phí xử lý riêng. |
| B xác nhận đã ghi có Bình, recall không thành công | Giao dịch gốc hoàn tất | Recall bị từ chối/không thể thu hồi | Không hoàn tiền cho An; xử lý khiếu nại/tranh chấp nếu có. |

Inquiry giúp biết sự thật về trạng thái; recall đề nghị thay đổi kết quả; return là dòng tiền quay về. Một hồ sơ có thể có cả ba loại sự kiện theo trình tự, nhưng không được gộp thành một trạng thái duy nhất.

## 12. Thời hạn phản hồi và quản lý hồ sơ tra soát

Thời hạn tra soát phụ thuộc loại giao dịch, tuyến, quy định thanh toán, hợp đồng và tính chất yêu cầu. Ngân hàng cần lưu thời điểm bắt đầu tính hạn và quy tắc ngày làm việc để tránh tính sai khi yêu cầu được gửi cuối ngày, cuối tuần hoặc ngày nghỉ.

Hồ sơ nên có các mốc:

| Mốc | Nội dung cần lưu |
|---|---|
| Tiếp nhận từ khách hàng | Ngày giờ nhận, kênh, loại yêu cầu, mã hồ sơ. |
| Xác minh nội bộ | Thời điểm kiểm tra lệnh gốc và bằng chứng hạch toán. |
| Gửi ngân hàng nhận/tuyến | Ngày giờ gửi, mã thông điệp, kênh và hạn phản hồi. |
| Bên nhận xác nhận | Thời điểm nhận yêu cầu và trạng thái xử lý. |
| Phản hồi sơ bộ | Nội dung đã xác minh, thông tin còn thiếu và thời hạn cập nhật. |
| Phản hồi cuối cùng | Kết luận ghi có/không ghi có/return/không thể recall và bằng chứng. |
| Hành động tài chính | Ngày quyết toán, ngày hạch toán, số tiền và phí hoàn/không hoàn. |
| Đóng hồ sơ | Người phê duyệt kết luận, thời điểm và thông báo khách hàng. |

Nếu quá hạn, A cần nhắc hoặc escalates theo cấp xử lý của tuyến, đồng thời thông báo cho An rằng hồ sơ đang chờ bên nào và bước tiếp theo là gì. Không cập nhật lặp lại “đang xử lý” mà không nêu trạng thái đã xác minh, dữ liệu còn thiếu hoặc thời hạn tiếp theo.

Một số trường hợp cần chuyển cấp:

- Ngân hàng nhận không phản hồi trong thời hạn tuyến.
- Có chênh lệch giữa clearing/settlement và sổ phụ.
- Tiền đã quyết toán nhưng không tìm thấy khoản phải trả chờ phân bổ.
- Người nhận khẳng định chưa nhận trong khi ngân hàng nhận báo đã ghi có.
- Recall có dấu hiệu gian lận, lệnh giả mạo hoặc tranh chấp quyền sở hữu tiền.
- Số tiền hoàn không khớp số tiền gốc hoặc có phí/khấu trừ không giải thích được.

## 13. Ngoại lệ và cách xử lý

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| A đã ghi nợ nhưng chưa gửi được lệnh | Kiểm tra trạng thái thực; nếu chắc chắn chưa gửi, hủy theo quy tắc và ghi có lại/giải phóng hold. |
| A timeout sau khi gửi, chưa biết tuyến đã nhận chưa | Tra cứu cùng mã thông điệp; không gửi lệnh mới với mã khác. |
| Tuyến đã quyết toán nhưng B chưa phân bổ | B tra cứu khoản phải trả chờ phân bổ và xác minh dữ liệu người nhận. |
| B đã ghi có nhưng người nhận chưa thấy trên ứng dụng | Xác minh thời điểm ghi có, trạng thái tài khoản, giao dịch bị giữ/hạn chế và kênh hiển thị; không ghi có lần hai. |
| Sai số tài khoản nhưng tài khoản tồn tại | Không tự chuyển tiền; gửi inquiry/recall và yêu cầu xử lý theo quy tắc tuyến. |
| B trả lời cần thêm thông tin người chuyển | A xác minh với An, chỉ gửi dữ liệu cần thiết qua kênh được phép. |
| Recall đến sau khi B đã ghi có | B đánh giá khả năng thu hồi theo quy định; không cam kết hoàn tiền trước kết quả. |
| B gửi thông điệp return nhưng tiền chưa về A | Theo dõi return đang chờ; không ghi có lại An khi chưa đủ căn cứ. |
| Return về thiếu phí hoặc sai đồng tiền | Đối chiếu thông điệp, thỏa thuận phí, tỷ giá và quyết toán; ghi nhận chênh lệch riêng. |
| B không tìm thấy giao dịch theo mã tham chiếu | Đối chiếu mã tuyến, ngày, số tiền và ngân hàng trung gian; không ghép theo số tiền đơn lẻ. |
| Có hai giao dịch cùng số tiền và cùng người nhận | So sánh mã giao dịch và chứng từ; tra soát riêng từng lệnh. |
| Có yêu cầu phong tỏa hoặc cảnh báo tuân thủ | Chuyển đúng đơn vị có thẩm quyền; không tự hoàn trả hoặc ghi có trái quyết định. |
| Khách hàng gửi nhiều inquiry giống nhau | Liên kết các yêu cầu vào một hồ sơ chính nếu cùng giao dịch gốc; tránh mở nhiều hồ sơ độc lập gây trả lời mâu thuẫn. |

## 14. Phân biệt retry cùng yêu cầu với hai giao dịch độc lập

Khách hàng có thể gửi lại inquiry vì chưa nhận được phản hồi. Ngân hàng A cũng có thể gửi lại thông điệp tra soát nếu chưa nhận xác nhận từ B. Retry cùng yêu cầu phải giữ mã hồ sơ hoặc định danh tương quan với yêu cầu gốc; nó không tạo thêm giao dịch thanh toán, không ghi nợ khách hàng và không tạo thêm yêu cầu recall/return độc lập.

Hai giao dịch chuyển tiền độc lập có thể cùng người chuyển, cùng người nhận và cùng số tiền. Mỗi giao dịch có mã lệnh, mã tham chiếu tuyến, thời điểm xác nhận và bút toán riêng. Mỗi giao dịch có thể cần inquiry riêng nếu cả hai đều có vấn đề.

| Tiêu chí | Gửi lại cùng yêu cầu tra soát | Hai giao dịch chuyển tiền độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã hồ sơ/định danh yêu cầu gốc | Mỗi giao dịch có mã lệnh và mã tham chiếu riêng |
| Mục đích | Tiếp tục hỏi trạng thái của cùng giao dịch | Thực hiện hai chỉ thị thanh toán khác nhau |
| Bút toán nguồn | Không tạo thêm | Mỗi giao dịch có thể ghi nợ riêng |
| Hồ sơ ngân hàng nhận | Một hồ sơ giao dịch gốc, có thể có nhiều lần trao đổi | Hai giao dịch cần được tra cứu riêng |
| Return | Một yêu cầu return không được thực hiện hai lần cho cùng khoản | Mỗi khoản có thể có kết quả return riêng |

Ví dụ An chuyển 12.000.000 VND hai lần cho Bình, mỗi lần có mã giao dịch khác nhau và An xác nhận riêng. Đây là hai giao dịch độc lập, dù dữ liệu người nhận và số tiền giống nhau. Nếu An chỉ nhấn gửi lại cùng lệnh vì ứng dụng timeout, ngân hàng phải tra cứu mã gốc và trả trạng thái hiện có; không ghi nợ thêm 12.005.000 VND.

Không chỉ dựa vào số tiền, tên người nhận hoặc khoảng cách thời gian để kết luận giao dịch trùng. Phải đối chiếu mã yêu cầu, mã thanh toán, ý chí xác nhận và bút toán nguồn.

## 15. Tải cao, độ trễ và chất lượng tra soát

Trong thời điểm cao điểm, nhiều inquiry, recall và return có thể phát sinh đồng thời. Ngân hàng cần xác định mục tiêu độ trễ cho tiếp nhận yêu cầu, xác minh nội bộ, gửi yêu cầu sang ngân hàng nhận, nhận phản hồi, cập nhật trạng thái và hoàn tất hạch toán. Theo dõi p95/p99 theo từng chặng giúp phát hiện chậm ở khâu nội bộ, tuyến thanh toán hoặc ngân hàng nhận.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi inquiry/recall/return được liên kết với một giao dịch gốc bằng mã tham chiếu duy nhất.
- Retry cùng yêu cầu không tạo thêm hồ sơ tài chính, bút toán ghi nợ/ghi có hoặc lần hoàn tiền.
- Hai giao dịch độc lập được tra soát và đối chiếu riêng.
- Trạng thái thông điệp, trạng thái clearing/settlement, trạng thái tài khoản người nhận và trạng thái hồ sơ tra soát được lưu tách biệt.
- Không báo thành công hoặc thất bại khi kết quả chưa được xác minh.
- Không ghi có lại khách hàng chỉ dựa trên thông điệp return chưa quyết toán.
- Thời hạn phản hồi, tuổi hồ sơ và escalation phải được theo dõi; hồ sơ quá hạn có người chịu trách nhiệm.
- Bằng chứng từ ngân hàng nhận phải chỉ ra đã ghi có, đang chờ phân bổ, bị từ chối hay đã hoàn; phản hồi chung chung không đủ để đóng hồ sơ.
- Số dư khách hàng, tài khoản phải trả, tài khoản quyết toán và khoản hoàn phải khớp theo từng mã giao dịch.

### Đối soát giao dịch chưa rõ kết quả

Nếu A timeout sau khi gửi inquiry hoặc thông điệp thanh toán, A phải tra cứu mã thông điệp gốc, trạng thái tại tuyến và nhật ký gửi/nhận. Nếu B đã nhận inquiry, gửi lại cùng yêu cầu hoặc hỏi trạng thái hiện tại theo mã tương quan; không tạo một giao dịch chuyển tiền mới.

Nếu A chưa rõ tiền gốc đã quyết toán hay chưa, đối chiếu báo cáo clearing/settlement và tài khoản quyết toán trước khi điều chỉnh số dư khách hàng. Nếu tiền đã quyết toán sang B nhưng chưa ghi có, B phải tìm khoản phải trả chờ phân bổ. Nếu B đã ghi có, lưu bằng chứng ghi có và thông báo cho An. Nếu B đã khởi tạo return nhưng A chưa nhận tiền, theo dõi khoản hoàn đang chờ. Chỉ khi tiền hoàn thực nhận và đủ điều kiện hạch toán mới ghi có lại An, trừ trường hợp chính sách cho phép ghi có tạm thời có kiểm soát.

## 16. Đối soát cuối ngày và đóng hồ sơ

Cuối ngày, ngân hàng A cần đối chiếu:

1. Lệnh gốc và bút toán ghi nợ 12.005.000 VND của An.
2. Phần tiền gốc 12.000.000 VND đã chuyển vào nghĩa vụ thanh toán và xác nhận quyết toán.
3. Phí 5.000 VND được ghi nhận theo biểu phí.
4. Mã tham chiếu RAIL-884201 với thông điệp gửi, phản hồi và hồ sơ inquiry.
5. Trạng thái tại B: đã nhận, chờ phân bổ, đã ghi có hoặc đã return.
6. Nếu có return, số tiền, phí, đồng tiền, ngày quyết toán và bút toán ghi có lại khách hàng.
7. Các hồ sơ tra soát đang mở, tuổi hồ sơ, hạn phản hồi, bên chịu trách nhiệm và hành động tiếp theo.

Ngân hàng B cần đối chiếu khoản tiền nhận với khoản phải trả chờ phân bổ, bút toán ghi có khách hàng hoặc khoản return. Tổng tiền nhận phải được phân rã thành tiền đã ghi có, tiền đang chờ phân bổ, tiền đã hoàn và các khoản điều chỉnh có căn cứ. Không được để một khoản tiền vừa được tính là đã ghi có cho khách hàng vừa được tính là đã hoàn cho ngân hàng gửi.

Hồ sơ inquiry chỉ nên đóng khi:

- Có bằng chứng cuối cùng về trạng thái tiền và tài khoản thụ hưởng; hoặc
- Có kết luận chính thức về việc không thể xác định/thu hồi và hồ sơ đã chuyển đúng quy trình khiếu nại/tranh chấp; và
- Các bút toán tài chính phát sinh đã được hạch toán/đối chiếu hoặc được theo dõi ở trạng thái chờ rõ ràng; và
- Khách hàng đã được thông báo kết quả, số tiền, phí và hành động tiếp theo.

Nếu inquiry được trả lời nhưng return vẫn chưa quyết toán, có thể đóng phần hỏi thông tin và mở theo dõi khoản return riêng; phải giữ liên kết giữa các hồ sơ.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| An chuyển 12.000.000 VND, phí 5.000 VND | Tài khoản nguồn bị ghi nợ 12.005.000 VND; bút toán gốc và phí cân bằng. |
| Tuyến đã quyết toán sang B nhưng B chưa ghi có Bình | A không ghi có lại An; B theo dõi khoản phải trả chờ phân bổ và trả lời inquiry. |
| An gửi inquiry hỏi trạng thái | Có mã hồ sơ liên kết giao dịch gốc; inquiry không tạo bút toán hoặc thay đổi số dư. |
| B xác nhận thiếu thông tin người hưởng | Hồ sơ ghi rõ trường thiếu, đơn vị cần bổ sung và thời hạn; tiền tiếp tục ở trạng thái chờ phân bổ. |
| B xác minh và ghi có Bình | Có bằng chứng ghi có 12.000.000 VND; inquiry được cập nhật và có thể đóng. |
| An yêu cầu recall sau khi lệnh đã gửi | A gửi yêu cầu theo tuyến; không cam kết thu hồi và không ghi có An trước khi có kết quả tài chính. |
| B từ chối recall vì đã ghi có người nhận | Ghi nhận recall không thành công; không hoàn tiền cho An; chuyển khiếu nại/tranh chấp nếu cần. |
| B gửi return nhưng tiền chưa quyết toán về A | Theo dõi return đang chờ; không ghi có lại An khi chưa đủ căn cứ. |
| A nhận return 12.000.000 VND | Ghi nhận tiền hoàn và ghi có lại An theo quy tắc; phí 5.000 VND được xử lý riêng. |
| Cùng inquiry được gửi lại sau timeout | Trả trạng thái hồ sơ gốc; không mở thêm yêu cầu tài chính hoặc tạo bút toán. |
| Hai giao dịch chuyển độc lập cùng số tiền và người nhận | Mỗi giao dịch có mã tham chiếu/bút toán riêng; tra soát riêng, không gộp. |
| Mã tham chiếu thiếu hoặc sai | Tra cứu bằng trường bổ trợ theo quy tắc tuyến và xác nhận lại mã; không ghép theo số tiền đơn lẻ. |
| Quá hạn phản hồi của ngân hàng nhận | Có nhắc/escalation, tuổi hồ sơ và đơn vị chịu trách nhiệm; khách hàng được cập nhật trạng thái thực tế. |
| Đối soát cuối ngày | Ghi nợ nguồn, quyết toán, khoản chờ phân bổ, ghi có người nhận, return và hồ sơ tra soát khớp hoặc có sai lệch được phân công. |

Theo dõi yêu cầu giữa ngân hàng gửi và ngân hàng nhận được xem là đúng khi từng bên có thể chứng minh giao dịch đang ở chặng nào, tiền đã quyết toán hay chưa, tài khoản người nhận đã được ghi có hay chưa, yêu cầu inquiry/recall/return đã được xử lý đến đâu và số dư nào đã thay đổi. Mọi lần trao đổi phải nối về mã giao dịch gốc; retry không tạo giao dịch hoặc hoàn tiền trùng, còn hai giao dịch độc lập phải được theo dõi và hạch toán riêng.
