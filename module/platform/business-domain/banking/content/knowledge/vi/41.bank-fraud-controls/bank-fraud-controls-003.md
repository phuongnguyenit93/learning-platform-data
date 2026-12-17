# Giao dịch đang thực hiện cần được rà soát bổ sung

Trong quá trình nhận và xử lý giao dịch, ngân hàng có thể phát hiện dấu hiệu cần kiểm tra thêm trước khi cho phép tiền rời tài khoản hoặc trước khi xác nhận giao dịch hoàn tất. Dấu hiệu này có thể đến từ hồ sơ khách hàng, người thụ hưởng, thiết bị, cách thức xác thực, lịch sử giao dịch, thay đổi hành vi hoặc thông tin cảnh báo. Giao dịch được đưa vào rà soát bổ sung để ngân hàng xác minh và quyết định tiếp tục, từ chối, hủy, tra soát hoặc chuyển cấp xử lý.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Kiểm soát gian lận**. Nội dung tập trung vào trạng thái giao dịch đang chờ rà soát, tín hiệu rủi ro, bằng chứng cần kiểm tra, phạm vi giữ tiền và hạn mức, quyền của chuyên viên và cấp phê duyệt, cách thông báo cho khách hàng, quyết định giải phóng/từ chối/thu hồi, bút toán và đối soát. Phân biệt rà soát trước khi ghi Nợ với rà soát sau khi lệnh đã được gửi sang ngân hàng nhận, vì khả năng dừng và cách xử lý tiền khác nhau.

Trạng thái đang rà soát không đồng nghĩa giao dịch đã được xác nhận gian lận. Ngân hàng phải giữ trạng thái trung lập cho đến khi có đủ căn cứ. Một lệnh chuyển tiền bị gửi lại do timeout phải tiếp tục dùng kết quả của lệnh gốc; hai lệnh độc lập do khách hàng chủ động tạo vẫn là hai giao dịch và phải được kiểm tra riêng, đồng thời cộng dồn số dư và hạn mức. Trong tải cao, việc rà soát phải có SLA, không làm mất tính đúng của số dư và phải có quy trình xử lý giao dịch chưa rõ kết quả.

## 1. Rà soát bổ sung giao dịch là gì?

Rà soát bổ sung là bước kiểm tra tăng cường được áp dụng khi giao dịch có tín hiệu rủi ro hoặc thiếu thông tin cần thiết để ngân hàng đưa ra quyết định xử lý an toàn. Giao dịch có thể được giữ lại ở một trạng thái chờ trong thời gian xác minh, tùy theo kênh và giai đoạn xử lý.

Mục tiêu:

- Xác minh giao dịch có đúng ý chí của chủ tài khoản hoặc người được ủy quyền không.
- Kiểm tra người thụ hưởng, tài khoản nhận và mục đích giao dịch.
- Xác định có dấu hiệu chiếm quyền tài khoản, giả mạo, lừa đảo hoặc sử dụng tài khoản làm trung gian nhận/chuyển tiền hay không.
- Ngăn ghi Nợ hoặc chuyển tiền khi rủi ro chưa được giải quyết và ngân hàng còn khả năng kiểm soát.
- Bảo vệ khách hàng, ngân hàng và các bên tham gia thanh toán.
- Lưu bằng chứng, quyết định và người chịu trách nhiệm.
- Hạn chế từ chối nhầm giao dịch hợp lệ và tránh giữ tiền quá thời hạn cần thiết.

Rà soát có thể phát sinh trước khi ghi Nợ, sau khi ghi Nợ nhưng trước khi settlement, hoặc sau khi tiền đã được chuyển đến ngân hàng nhận. Mỗi thời điểm có khả năng can thiệp khác nhau.

### Rà soát bổ sung khác với từ chối giao dịch

| Trạng thái | Ý nghĩa | Tác động tiền |
|---|---|---|
| Đang rà soát | Cần xác minh thêm trước khi quyết định | Có thể giữ chỗ hoặc giữ trạng thái; chưa mặc nhiên ghi Nợ |
| Chờ xác thực tăng cường | Chờ khách hàng hoàn tất yếu tố xác thực được yêu cầu | Có thể giữ chỗ tạm thời theo chính sách |
| Đã giải phóng | Rà soát kết luận có thể tiếp tục | Lệnh quay lại luồng xử lý phù hợp |
| Bị từ chối trước ghi Nợ | Không cho thực hiện giao dịch | Giải phóng giữ chỗ, không ghi Nợ |
| Đã hủy hợp lệ | Lệnh được hủy khi còn khả năng hủy | Giải phóng phần giữ chỗ chưa sử dụng |
| Đã ghi Nợ/đang thanh toán | Hiệu ứng tài chính đã phát sinh | Muốn dừng phải xử lý theo trạng thái thanh toán; không thể chỉ xóa lệnh |
| Đã gửi ngân hàng nhận | Lệnh đã rời ngân hàng chuyển | Có thể cần recall/tra soát; không đảm bảo thu hồi được |
| Đã hoàn trả/đảo | Tiền đã quay lại hoặc giao dịch đã được đảo theo căn cứ | Ghi nhận hoàn trả và cập nhật số dư/hạn mức |

## 2. Hai thời điểm rà soát và khả năng can thiệp

### 2.1. Rà soát trước khi ghi Nợ

Giao dịch chưa làm giảm số dư sổ cái của tài khoản nguồn. Ngân hàng có thể:

- Giữ chỗ số tiền cần chuyển.
- Tạm dừng bước ghi Nợ hoặc gửi lệnh thanh toán.
- Yêu cầu khách hàng xác minh lại theo kênh hợp lệ.
- Chuyển hồ sơ cho chuyên viên kiểm soát gian lận.
- Giải phóng giữ chỗ nếu kết luận giao dịch hợp lệ hoặc bị từ chối.

Trong giai đoạn này, giữ chỗ thường làm giảm số dư khả dụng nhưng không nhất thiết tạo bút toán tiền trên sổ cái.

### 2.2. Rà soát sau khi đã ghi Nợ

Nếu tài khoản nguồn đã bị ghi Nợ, số dư sổ cái đã thay đổi. Rà soát bổ sung không tự động đảo bút toán. Cần xác định tiền đang ở trạng thái nào:

- Đã ghi Nợ nhưng chưa gửi ra hệ thống thanh toán.
- Đã gửi ra nhưng chưa có xác nhận từ ngân hàng nhận.
- Đã được ngân hàng nhận ghi Có.
- Đã settlement cuối cùng.
- Đã bị trả lại hoặc có yêu cầu recall.

Nếu tiền chưa rời ngân hàng chuyển và quy tắc cho phép, ngân hàng có thể hủy/đảo theo quy trình. Nếu tiền đã sang ngân hàng nhận, việc thu hồi phụ thuộc trạng thái thanh toán, quy tắc tuyến, phản hồi ngân hàng nhận và căn cứ pháp lý. Không được hứa chắc chắn thu hồi chỉ vì đã gửi yêu cầu recall.

### 2.3. Rà soát sau khi giao dịch hoàn tất

Ngân hàng có thể phát hiện tín hiệu gian lận sau khi giao dịch đã settlement. Khi đó cần mở hồ sơ điều tra, bảo toàn bằng chứng, đánh giá các giao dịch liên quan và thực hiện biện pháp tiếp theo trong phạm vi được phép. Việc điều tra sau giao dịch không làm thay đổi ngày giá trị hoặc tự động ghi giảm tiền đã chuyển.

## 3. Các tín hiệu có thể đưa giao dịch vào rà soát

Một tín hiệu riêng lẻ không nhất thiết chứng minh gian lận. Quyết định rà soát nên dựa trên tổ hợp tín hiệu, bối cảnh khách hàng, độ tin cậy của dữ liệu và hậu quả tiềm tàng.

| Nhóm tín hiệu | Ví dụ dữ liệu nghiệp vụ | Câu hỏi cần xác minh |
|---|---|---|
| Hồ sơ khách hàng | Thông tin định danh thay đổi, hồ sơ chưa cập nhật, trạng thái hạn chế | Người thực hiện có đúng chủ thể và quyền không? |
| Thiết bị/phiên | Thiết bị mới, thay đổi thông tin xác thực, phiên đăng nhập bất thường | Có phải khách hàng đang kiểm soát phiên giao dịch không? |
| Hành vi giao dịch | Giá trị/tần suất khác đáng kể lịch sử phù hợp của khách hàng | Có lý do kinh doanh hoặc nhu cầu hợp lệ giải thích không? |
| Người thụ hưởng | Người nhận mới, thông tin vừa thay đổi, người nhận có cảnh báo | Người nhận có đúng theo chỉ thị của khách hàng không? |
| Tốc độ giao dịch | Nhiều lệnh liên tiếp, nhiều tài khoản nhận hoặc thay đổi nhanh | Có giao dịch độc lập hợp lệ hay dấu hiệu bị điều khiển? |
| Kênh và tuyến | Kênh ít sử dụng, chuyển sang tuyến khác, giao dịch ngoài lịch thường lệ | Kênh có được khách hàng đăng ký và sử dụng hợp lệ không? |
| Xác thực | Xác thực thất bại lặp lại, thay đổi yếu tố xác thực gần thời điểm chuyển tiền | Yếu tố xác thực có bị chiếm quyền không? |
| Thông tin cảnh báo | Khách hàng báo mất thiết bị, tài khoản nhận bị cảnh báo, yêu cầu từ đơn vị có thẩm quyền | Cảnh báo còn hiệu lực và liên quan đúng giao dịch không? |
| Nội dung giao dịch | Nội dung chuyển tiền không khớp mục đích hoặc hồ sơ | Có chứng từ hoặc giải thích phù hợp không? |
| Quan hệ giao dịch | Nhiều tài khoản có luồng tiền liên quan hoặc giao dịch vòng | Có bản chất kinh tế hợp lệ và bên chịu trách nhiệm rõ ràng không? |

Không đưa ra ngưỡng, tổ hợp hoặc quy tắc phát hiện chi tiết trong giao diện khách hàng. Nhân viên xử lý cần xem lý do phù hợp với vai trò, còn quy tắc nhạy cảm được quản lý theo chính sách truy cập và kiểm soát nội bộ.

## 4. Phân biệt tín hiệu, cảnh báo và kết luận

| Khái niệm | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tín hiệu | Một dữ kiện có thể liên quan đến rủi ro | Được ghi nhận, đánh giá trong bối cảnh |
| Cảnh báo | Kết quả từ quy tắc hoặc mô hình cho biết cần chú ý | Có thể tạo hồ sơ rà soát |
| Điểm rủi ro | Mức đánh giá tổng hợp từ các dữ kiện theo chính sách | Hỗ trợ ưu tiên và quyết định, không tự thay thế thẩm quyền |
| Hồ sơ rà soát | Tập hợp giao dịch, tín hiệu, bằng chứng và lịch sử xử lý | Làm cơ sở quyết định |
| Kết luận | Nhận định có căn cứ của người/cấp được giao | Dẫn đến giải phóng, từ chối, tra soát hoặc chuyển cấp |
| Báo cáo gian lận đã xác minh | Kết quả sau điều tra theo quy trình | Có thể kích hoạt biện pháp khắc phục, bồi hoàn hoặc báo cáo theo quy định |

Một giao dịch bị cảnh báo không đồng nghĩa khách hàng có hành vi gian lận. Chuyên viên phải ghi rõ dữ kiện nào đã xác minh, dữ kiện nào còn thiếu và lý do quyết định.

## 5. Hồ sơ giao dịch cần cung cấp cho chuyên viên rà soát

Hồ sơ phải đủ để chuyên viên hiểu giao dịch, xác định chủ thể và đánh giá tác động tài chính mà không phải tìm kiếm tùy tiện trên nhiều màn hình.

| Nhóm dữ liệu | Trường thông tin cần có |
|---|---|
| Nhận diện giao dịch | Mã giao dịch nghiệp vụ, mã lệnh, mã request, khóa chống gửi trùng |
| Chủ tài khoản | CIF, tài khoản nguồn, tên chủ tài khoản, trạng thái tài khoản |
| Người thực hiện | Người dùng, vai trò, phương thức ủy quyền, trạng thái quyền |
| Người thụ hưởng | Tên, tài khoản nhận, ngân hàng nhận, trạng thái người nhận |
| Giá trị | Số tiền, đồng tiền, phí, số tiền quy đổi nếu có |
| Thời gian | Thời điểm tạo, xác thực, giữ chỗ, ghi Nợ, gửi đi, nhận phản hồi, ngày giá trị |
| Kênh | Mobile, Internet, quầy, API, ATM/POS hoặc kênh liên quan |
| Xác thực | Phương thức, kết quả và thời điểm xác thực |
| Trạng thái tiền | Số dư sổ cái, số dư khả dụng, số tiền giữ chỗ, trạng thái settlement |
| Rủi ro | Mã lý do cảnh báo, tín hiệu liên quan, mức ưu tiên và lịch sử cảnh báo |
| Bằng chứng | Chứng từ, xác nhận khách hàng, thông tin ngân hàng nhận, ghi chú có kiểm soát |
| Quyết định | Kết quả rà soát, người quyết định, cấp phê duyệt, thời điểm và căn cứ |
| Liên kết | Giao dịch liên quan, lệnh retry, lệnh độc lập và hồ sơ tra soát |

Thông tin hiển thị phải theo quyền truy cập. Dữ liệu nhạy cảm không liên quan đến quyết định rà soát không nên được mở rộng cho người xử lý.

## 6. Trạng thái nghiệp vụ của giao dịch đang rà soát

Trạng thái giao dịch cần thể hiện rõ lệnh đang ở bước nào, tiền đã bị giữ hay ghi Nợ, và ai đang chịu trách nhiệm xử lý.

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Đã tiếp nhận | Ngân hàng nhận lệnh | Đủ dữ liệu nhận diện ban đầu |
| Đang xác thực | Kiểm tra khách hàng/người dùng | Xác thực đạt hoặc thất bại |
| Đang kiểm tra rủi ro | Đang đánh giá tín hiệu tự động | Không có cảnh báo cần xử lý hoặc tạo hồ sơ rà soát |
| Chờ rà soát bổ sung | Giao dịch được giữ để kiểm tra | Có chuyên viên nhận xử lý |
| Chờ khách hàng xác minh | Cần xác nhận từ khách hàng qua kênh hợp lệ | Nhận được phản hồi hoặc hết thời hạn |
| Đang chờ phê duyệt | Chuyên viên đã đề xuất kết quả cần cấp duyệt | Người có thẩm quyền quyết định |
| Được giải phóng | Rà soát cho phép tiếp tục | Giao dịch trở lại luồng xử lý |
| Bị từ chối | Không thực hiện giao dịch | Đã giải phóng giữ chỗ nếu chưa ghi Nợ |
| Đang tra soát thanh toán | Lệnh đã có hiệu ứng tài chính nhưng kết quả chưa rõ | Nhận kết quả từ tuyến/ngân hàng liên quan |
| Đã recall/đề nghị thu hồi | Đã gửi yêu cầu thu hồi | Chờ phản hồi, không đồng nghĩa đã thu hồi |
| Đã trả lại/đã đảo | Tiền đã về hoặc bút toán đã được đảo hợp lệ | Cập nhật số dư và đóng phần xử lý tài chính |
| Đóng hồ sơ | Hoàn tất rà soát và đối soát | Có quyết định, bằng chứng và trạng thái tài chính cuối |

Không dùng một trạng thái chung “bị chặn” cho tất cả các trường hợp. Cần phân biệt giao dịch bị giữ, tài khoản bị hạn chế, lệnh bị từ chối và tiền đã bị ghi Nợ.

## 7. Phạm vi giữ chỗ và biện pháp hạn chế

Ngân hàng cần chọn biện pháp hẹp nhất đủ để kiểm soát rủi ro, theo chính sách và căn cứ áp dụng.

| Biện pháp | Phạm vi | Tác động |
|---|---|---|
| Giữ chỗ giao dịch | Một lệnh cụ thể | Giảm số dư khả dụng tương ứng; không nhất thiết giảm số dư sổ cái |
| Tạm dừng một kênh | Giao dịch qua một kênh | Khách hàng có thể vẫn sử dụng kênh khác nếu không bị hạn chế |
| Hạn chế người thụ hưởng | Một người nhận/tài khoản nhận | Chặn hoặc rà soát các lệnh đến người nhận đó |
| Hạn chế chức năng | Một loại giao dịch | Ví dụ tạm dừng chuyển tiền nhưng vẫn cho truy vấn |
| Hạn chế tài khoản | Một tài khoản | Ảnh hưởng nhiều giao dịch; cần căn cứ và phê duyệt tương ứng |
| Hạn chế quan hệ người dùng | Người dùng/ủy quyền | Ngăn người không còn quyền lập hoặc ký lệnh |
| Phong tỏa theo căn cứ pháp lý | Phạm vi theo quyết định hợp lệ | Thực hiện theo nội dung, thời hạn và chủ thể được nêu |

Rà soát gian lận một giao dịch không tự động cho phép phong tỏa toàn bộ tài khoản. Nếu cần hạn chế rộng hơn, phải có căn cứ, phạm vi, thẩm quyền, thời hạn và cơ chế rà soát lại.

### Giữ chỗ giao dịch

Khi lệnh 30 triệu được đưa vào rà soát trước ghi Nợ, ngân hàng có thể giữ chỗ 30 triệu để ngăn khách hàng dùng cùng số tiền cho lệnh khác. Giữ chỗ phải có mã lệnh, thời điểm bắt đầu, lý do, thời hạn và người chịu trách nhiệm.

Nếu quyết định giải phóng, khoản giữ chỗ được bỏ. Nếu quyết định từ chối, giữ chỗ được giải phóng và lệnh đóng. Nếu quyết định tiếp tục, khoản giữ chỗ chuyển sang bước ghi Nợ mà không tạo một khoản giữ chỗ thứ hai.

## 8. Tác động đến số dư khả dụng và số dư sổ cái

Cần thể hiện riêng tiền đã ghi sổ và tiền đang bị giữ chỗ.

### Ví dụ giữ chỗ trước ghi Nợ

Tài khoản có số dư sổ cái 100 triệu, đang có giữ chỗ hợp lệ khác 10 triệu. Khách hàng tạo lệnh chuyển 30 triệu và lệnh được đưa vào rà soát:

| Chỉ tiêu | Trước lệnh mới | Khi lệnh 30 triệu đang rà soát |
|---|---:|---:|
| Số dư sổ cái | 100.000.000 | 100.000.000 |
| Giữ chỗ cũ | 10.000.000 | 10.000.000 |
| Giữ chỗ rà soát | 0 | 30.000.000 |
| Tổng giữ chỗ | 10.000.000 | 40.000.000 |
| Số dư khả dụng | 90.000.000 | 60.000.000 |

Nếu kết luận không cần giữ giao dịch và giải phóng hold, số dư sổ cái vẫn 100 triệu, giữ chỗ còn 10 triệu và khả dụng trở lại 90 triệu.

Nếu quyết định cho tiếp tục và ghi Nợ thành công, số dư sổ cái còn 70 triệu; giữ chỗ cũ 10 triệu; số dư khả dụng là 60 triệu.

Nếu từ chối trước ghi Nợ, số dư sổ cái không đổi; giữ chỗ 30 triệu được giải phóng; số dư khả dụng trở lại 90 triệu.

### Không ghi Nợ chỉ để biểu thị đang rà soát

Nếu ngân hàng chỉ cần giữ tiền, không nên tạo bút toán ghi Nợ thực tế rồi dùng một bút toán đảo giả định khi chưa có căn cứ. Cách giữ chỗ và bút toán phải theo sản phẩm, sổ cái và quy tắc kế toán của ngân hàng.

## 9. Tác động đến hạn mức giao dịch

Giao dịch đang rà soát có thể đã tiêu thụ hoặc đang giữ chỗ hạn mức. Cần quy định rõ cách tính theo từng bucket: hạn mức mỗi giao dịch, ngày, kênh, CIF, tài khoản, người thụ hưởng hoặc nhóm khách hàng.

| Sự kiện | Hạn mức |
|---|---|
| Lệnh được tiếp nhận nhưng chưa giữ chỗ | Chưa sử dụng hoặc chưa giữ theo chính sách |
| Lệnh được giữ chỗ để rà soát | Giảm hạn mức còn khả dụng |
| Lệnh được giải phóng và tiếp tục | Chuyển giữ chỗ sang đã sử dụng khi đạt sự kiện ghi nhận |
| Lệnh bị từ chối trước hiệu lực | Giải phóng hạn mức đã giữ |
| Timeout chưa rõ kết quả | Giữ trạng thái chờ, không tự giải phóng |
| Giao dịch hoàn tất rồi được return | Khôi phục hạn mức theo chính sách và sự kiện return đã xác nhận |
| Retry cùng lệnh | Không giữ/tiêu thụ hạn mức lần hai |
| Hai lệnh độc lập | Mỗi lệnh giữ/tiêu thụ hạn mức riêng, cộng dồn cùng bucket |

### Ví dụ

Hạn mức CIF trong ngày là 100 triệu. Khách hàng đã sử dụng 40 triệu và có một lệnh 30 triệu đang rà soát, đã giữ chỗ:

\[
100-40-30=30\text{ triệu VND}
\]

Hạn mức còn khả dụng là 30 triệu. Nếu lệnh rà soát bị từ chối trước ghi Nợ, phần 30 triệu được giữ sẽ được giải phóng theo quy tắc. Nếu lệnh được thực hiện, khoản giữ chỗ chuyển thành sử dụng, không trừ thêm lần nữa.

## 10. Quy trình rà soát và ra quyết định

Quy trình phải có điểm bắt đầu, thời hạn, người nhận xử lý, quyền phê duyệt và kết quả rõ ràng.

1. Nhận tín hiệu và tạo hồ sơ rà soát gắn với mã giao dịch.
2. Xác định giao dịch đang ở giai đoạn nào: trước ghi Nợ, sau ghi Nợ hay đã settlement.
3. Xác định số tiền đã giữ chỗ, số tiền đã ghi Nợ và hạn mức đã sử dụng.
4. Xác minh chủ tài khoản, người dùng, vai trò và ủy quyền.
5. Kiểm tra người thụ hưởng, kênh, phương thức xác thực và bối cảnh giao dịch.
6. Đối chiếu tín hiệu với lịch sử phù hợp và thông tin khách hàng cung cấp.
7. Thu thập bằng chứng qua kênh được phép, lưu người cung cấp và thời điểm.
8. Đánh giá rủi ro còn lại và tác động nếu tiếp tục hoặc dừng.
9. Đề xuất giải phóng, từ chối, hủy, tra soát, recall hoặc chuyển cấp.
10. Xin phê duyệt nếu quyết định vượt quyền chuyên viên.
11. Thực hiện đúng quyết định và cập nhật trạng thái tiền/hạn mức.
12. Thông báo khách hàng theo nội dung được phép.
13. Đối soát journal, số dư, settlement và giao dịch liên quan.
14. Đóng hồ sơ hoặc chuyển điều tra tiếp theo với người chịu trách nhiệm.

Không để giao dịch ở trạng thái chờ vô thời hạn. Nếu không có đủ dữ liệu trước thời hạn xử lý, áp dụng quyết định an toàn theo chính sách, quy tắc tuyến và căn cứ pháp lý.

## 11. Xác minh khách hàng và người thực hiện giao dịch

Chuyên viên phải xác định ai đã ra lệnh và người đó có quyền sử dụng tài khoản.

### Đối với khách hàng cá nhân

- Kiểm tra trạng thái tài khoản và thông tin liên hệ đã đăng ký.
- Xác minh khách hàng qua kênh chính thức.
- Kiểm tra lịch sử thay đổi thông tin xác thực và thiết bị ở mức cần thiết.
- Hỏi xác nhận về người thụ hưởng, số tiền và mục đích theo quy trình.
- Ghi nhận kết quả, thời điểm và kênh xác minh.

### Đối với khách hàng doanh nghiệp

- Kiểm tra pháp nhân đứng tên tài khoản.
- Kiểm tra người lập lệnh, người duyệt và người ký.
- Đối chiếu ma trận chữ ký và hiệu lực ủy quyền.
- Kiểm tra nghị quyết/chứng từ khi giao dịch cần quyết định cấp pháp nhân.
- Xác minh lệnh có đúng tài khoản, người thụ hưởng và mục đích được phê duyệt.

Một người dùng có quyền truy cập Internet Banking không mặc nhiên có quyền ký mọi giao dịch của pháp nhân. Quyền lập lệnh, quyền duyệt và quyền ký tại ngân hàng phải được phân biệt.

## 12. Xác minh người thụ hưởng và mục đích thanh toán

Người nhận tiền là một phần quan trọng của hồ sơ rà soát. Cần xác định thông tin người nhận có khớp chỉ thị của khách hàng và chứng từ không.

Thông tin cần đối chiếu:

- Tên người thụ hưởng và số tài khoản.
- Ngân hàng nhận và tuyến thanh toán.
- Người thụ hưởng mới hay đã được lưu.
- Thời điểm tạo/sửa thông tin người nhận.
- Hóa đơn, hợp đồng, đơn hàng hoặc chứng từ hợp lệ nếu phù hợp giao dịch.
- Mối quan hệ giữa người chuyển và người nhận.
- Kết quả xác nhận qua kênh chính thức.

Nếu khách hàng xác nhận đã nhập nhầm tài khoản, cần xử lý theo khả năng hủy/recall và trạng thái thanh toán. Không tự sửa người thụ hưởng trên lệnh đã ghi Nợ hoặc đã gửi đi.

## 13. Quyền của chuyên viên rà soát và cấp phê duyệt

Quyền xử lý phải phân theo mức độ tác động đến tiền và phạm vi hạn chế.

| Vai trò | Quyền có thể được cấp | Giới hạn |
|---|---|---|
| Chuyên viên rà soát | Xem hồ sơ được phân công, thu thập bằng chứng, ghi nhận nhận định | Không tự ý giải phóng/từ chối nếu vượt quyền |
| Kiểm soát viên | Kiểm tra chất lượng bằng chứng và đề xuất | Không tự phê duyệt quyết định thuộc cấp cao hơn |
| Người phê duyệt | Quyết định giải phóng, từ chối hoặc chuyển cấp trong hạn mức được giao | Phải độc lập với người lập đề xuất khi chính sách yêu cầu |
| Quản lý gian lận | Phê duyệt biện pháp rộng hơn, chuyển điều tra, phối hợp đơn vị liên quan | Chỉ trong phạm vi được giao |
| Bộ phận vận hành thanh toán | Thực hiện hủy/tra soát/recall theo quyết định hợp lệ | Không thay đổi kết luận rủi ro |
| Bộ phận pháp chế/tuân thủ | Tư vấn căn cứ và nghĩa vụ báo cáo/biện pháp pháp lý | Không thay thế quyết định tài chính nếu không có thẩm quyền |

### Phân tách nhiệm vụ

- Người tạo hồ sơ không tự sửa bằng chứng để hợp thức hóa kết quả.
- Người đề xuất không tự phê duyệt khi quy trình yêu cầu kiểm soát độc lập.
- Người thực hiện thao tác giải phóng tiền phải dựa trên quyết định có thể truy vết.
- Thay đổi phạm vi hạn chế tài khoản cần quyền và căn cứ riêng.
- Mọi override phải có lý do, người duyệt, thời điểm và phạm vi.

## 14. Các kết quả xử lý có thể có

| Kết quả | Điều kiện | Hành động |
|---|---|---|
| Giải phóng và tiếp tục | Bằng chứng đủ, không còn căn cứ giữ giao dịch | Bỏ hold và tiếp tục luồng ban đầu |
| Yêu cầu xác minh bổ sung | Thiếu thông tin nhưng còn khả năng xác minh | Liên hệ khách hàng qua kênh chính thức, đặt thời hạn |
| Từ chối trước ghi Nợ | Không đáp ứng điều kiện hoặc rủi ro không chấp nhận | Từ chối lệnh, giải phóng hold theo quy tắc |
| Hủy trước khi gửi đi | Lệnh còn trong phạm vi có thể hủy | Hủy lệnh, giải phóng hold và cập nhật trạng thái |
| Chuyển tra soát | Đã có hiệu ứng tài chính hoặc cần xác minh tuyến | Mở tra soát, giữ tham chiếu và theo dõi SLA |
| Đề nghị recall | Tiền đã gửi đi và có căn cứ yêu cầu thu hồi | Gửi yêu cầu đến ngân hàng nhận, chờ phản hồi |
| Hạn chế giao dịch liên quan | Có căn cứ và được duyệt | Áp dụng đúng phạm vi, thời hạn |
| Chuyển điều tra gian lận | Có bằng chứng hoặc dấu hiệu cần điều tra sâu | Mở hồ sơ điều tra và bảo toàn chứng cứ |
| Đóng cảnh báo không có vi phạm | Xác minh cho thấy giao dịch hợp lệ | Ghi lý do đóng, giải phóng tiền nếu còn giữ |

Không dùng kết quả “đóng cảnh báo” để xóa lịch sử. Lịch sử rà soát phải giữ để phục vụ kiểm toán và phân tích chất lượng cảnh báo.

## 15. Khách hàng không phản hồi hoặc không thể xác minh

Nếu khách hàng không phản hồi, ngân hàng phải căn cứ trạng thái giao dịch và chính sách để quyết định.

- Nếu lệnh chưa ghi Nợ và chưa gửi đi, có thể từ chối/hủy sau thời hạn quy định và giải phóng giữ chỗ.
- Nếu lệnh đã ghi Nợ nhưng chưa gửi đi, cần áp dụng quy trình hủy/đảo phù hợp; không chỉ xóa trạng thái.
- Nếu lệnh đã gửi ngân hàng nhận, chuyển tra soát/recall nếu có căn cứ và còn khả năng xử lý.
- Nếu tài khoản hoặc kênh có rủi ro độc lập, xem xét biện pháp riêng theo thẩm quyền.
- Nếu khách hàng không thể xác minh do mất thiết bị/số điện thoại, hướng dẫn quy trình khôi phục quyền truy cập; không hạ chuẩn xác thực chỉ để hoàn tất lệnh.

Thời hạn phản hồi cần được công bố phù hợp sản phẩm và tuyến thanh toán. Hết thời hạn không đồng nghĩa tự động xác nhận gian lận; đó là điều kiện để ngân hàng chọn phương án xử lý theo chính sách.

## 16. Thông báo cho khách hàng

Thông báo cần đủ để khách hàng biết giao dịch đang được xử lý và cách cung cấp thông tin, đồng thời không tiết lộ quy tắc phát hiện nhạy cảm hoặc thông tin của bên khác.

Nội dung có thể gồm:

- Mã tham chiếu giao dịch.
- Trạng thái hiện tại và việc giao dịch có đang bị giữ xử lý hay không.
- Số tiền và tài khoản liên quan ở mức được phép hiển thị.
- Thông tin cần khách hàng xác nhận.
- Kênh liên hệ chính thức và thời hạn phản hồi.
- Cách tra cứu trạng thái.
- Thông báo kết quả khi đã có quyết định.

Không yêu cầu khách hàng cung cấp mật khẩu, mã OTP, PIN hoặc thông tin bí mật qua điện thoại/email. Nhân viên không được hướng dẫn khách hàng đọc mã xác thực để “mở khóa” giao dịch.

## 17. Tác động đến bút toán và số dư khi giải phóng, từ chối hoặc hoàn trả

### 17.1. Giữ chỗ trước ghi Nợ

Giữ chỗ thường là một bản ghi kiểm soát số dư khả dụng, không phải bút toán tiền. Ví dụ tài khoản có 100 triệu, giữ chỗ giao dịch rà soát 30 triệu:

| Chỉ tiêu | Trước giữ chỗ | Sau giữ chỗ |
|---|---:|---:|
| Số dư sổ cái | 100.000.000 | 100.000.000 |
| Giữ chỗ | 0 | 30.000.000 |
| Số dư khả dụng | 100.000.000 | 70.000.000 |

Khi giải phóng, số dư khả dụng trở lại 100 triệu. Không tạo bút toán thu/chi chỉ để biểu diễn việc giữ chỗ nếu sổ cái của sản phẩm không yêu cầu.

### 17.2. Ghi Nợ sau khi giải phóng

Nếu lệnh được giải phóng và thực hiện 30 triệu, bút toán minh họa:

| Journal | Tài khoản | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FRAUD-TRF-001 | Tiền gửi thanh toán khách hàng | 30.000.000 |  |
| JRN-FRAUD-TRF-001 | Tài khoản thanh toán/clearing |  | 30.000.000 |
| **Tổng** |  | **30.000.000** | **30.000.000** |

Tài khoản đối ứng cụ thể tùy tuyến thanh toán và sơ đồ kế toán. Giữ chỗ 30 triệu được chuyển sang sử dụng chính thức; không giữ chỗ thêm 30 triệu lần nữa.

### 17.3. Từ chối trước ghi Nợ

Nếu lệnh bị từ chối trước khi ghi Nợ:

- Không phát sinh bút toán giảm tiền gửi.
- Giải phóng giữ chỗ 30 triệu.
- Hạn mức đã giữ được trả lại theo bucket và chu kỳ.
- Lưu mã lý do và quyết định.

### 17.4. Đã ghi Nợ rồi mới return

Nếu tiền đã ghi Nợ và sau đó ngân hàng nhận trả lại, phải ghi nhận dòng tiền hoàn về và đảo/điều chỉnh theo tham chiếu giao dịch gốc.

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FRAUD-RETURN-001 | Tiền thanh toán/clearing nhận lại | 30.000.000 |  |
| JRN-FRAUD-RETURN-001 | Tiền gửi thanh toán khách hàng |  | 30.000.000 |
| **Tổng** |  | **30.000.000** | **30.000.000** |

Bút toán minh họa giả định tiền đã quay lại và được ghi Có cho khách hàng. Nếu tiền chưa về, chỉ có yêu cầu recall hoặc đang tra soát, không được ghi Có giả định.

## 18. Retry một lệnh bị gửi lại và hai lệnh hợp lệ độc lập

Rà soát gian lận thường diễn ra khi khách hàng hoặc kênh gửi lại yêu cầu vì không nhận được phản hồi. Cần phân biệt lần gửi lại cùng một lệnh với một chỉ thị mới.

### 18.1. Một lệnh bị gửi lại

Khách hàng tạo lệnh PAY-001 chuyển 40 triệu. Lệnh được giữ chỗ và đã ghi Nợ, nhưng ứng dụng bị timeout nên gửi lại:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | PAY-001 | PAY-001 |
| Khóa chống gửi trùng | IDEM-PAY-001 | IDEM-PAY-001 |
| Request ID | REQ-01 | REQ-02 |
| Tài khoản nguồn | ACC-01 | ACC-01 |
| Tài khoản nhận | ACC-02 | ACC-02 |
| Số tiền | 40.000.000 VND | 40.000.000 VND |
| Mã tham chiếu ngân hàng | BANK-REF-001 | BANK-REF-001 |
| Giữ chỗ/ghi Nợ | Một lần 40 triệu | 0 bổ sung |
| Hồ sơ rà soát | Gắn với PAY-001 | Mở lại/trả kết quả hồ sơ gốc |

Lần gửi lại phải trả trạng thái PAY-001 và trạng thái rà soát đang có. Không tạo hold thứ hai, không ghi Nợ thêm, không tiêu thụ hạn mức thêm và không tạo hồ sơ giao dịch độc lập.

### 18.2. Hai lệnh độc lập hợp lệ

Khách hàng chủ động tạo hai lệnh:

- PAY-101: chuyển 25 triệu cho người thụ hưởng A.
- PAY-102: chuyển 15 triệu cho người thụ hưởng B.

Hai lệnh có mã nghiệp vụ, chỉ thị, người nhận và tham chiếu riêng. Nếu tài khoản có 40 triệu khả dụng và các kiểm tra đều đạt, cả hai lệnh có thể được giữ chỗ; khi ghi Nợ, phần giữ chỗ tương ứng được chuyển thành sử dụng:

| Chỉ tiêu | Sau khi giữ chỗ PAY-101 | Sau khi giữ chỗ cả hai lệnh |
|---|---:|---:|
| Tổng giữ chỗ lũy kế | 25.000.000 | 40.000.000 |
| Số dư khả dụng còn lại từ 40 triệu | 15.000.000 | 0 |
| Hạn mức ngày đã dùng/đang giữ | 25.000.000 | 40.000.000 |

Hai lệnh độc lập phải được đánh giá rủi ro riêng và đồng thời kiểm tra tổng cộng dồn. Không được coi lệnh thứ hai là retry chỉ vì cùng tài khoản nguồn hoặc cùng ngày.

### 18.3. Hai lệnh đồng thời vượt số dư

Tài khoản có số dư khả dụng 30 triệu. Hai lệnh độc lập 20 triệu và 15 triệu đến gần như đồng thời:

- Nếu lệnh 20 triệu giữ chỗ trước, còn 10 triệu; lệnh 15 triệu không được giữ chỗ.
- Nếu lệnh 15 triệu giữ chỗ trước, còn 15 triệu; lệnh 20 triệu không được giữ chỗ.
- Không chấp nhận cả hai dựa trên cùng số dư 30 triệu.
- Nếu một lệnh bị từ chối và hold được giải phóng, lệnh còn lại có thể được xét lại.

### Dấu hiệu nhận diện

- Mã lệnh nghiệp vụ và khóa chống gửi trùng.
- Mã tham chiếu thanh toán.
- Tài khoản nguồn/đích, người thụ hưởng, số tiền và đồng tiền.
- Chỉ thị khách hàng hoặc chứng từ doanh nghiệp.
- Thời điểm tạo, giữ chỗ, ghi Nợ và settlement.
- Lịch sử retry và hồ sơ rà soát liên quan.

Request ID khác nhau không chứng minh đó là hai lệnh độc lập. Hai lệnh cùng số tiền cũng không chứng minh là retry. Phải xác định có một chỉ thị bị gửi lại hay hai chỉ thị độc lập được khách hàng xác nhận.

## 19. Giao dịch bị từ chối, return, recall và khiếu nại

Các trạng thái này không thể dùng thay thế cho nhau.

| Thuật ngữ | Ý nghĩa | Tác động |
|---|---|---|
| Từ chối | Ngân hàng không chấp nhận thực hiện lệnh | Nếu trước ghi Nợ, giải phóng hold; nếu đã ghi Nợ phải xử lý trạng thái tài chính riêng |
| Hủy | Lệnh được dừng khi còn khả năng hủy | Giải phóng phần hold chưa chuyển thành ghi Nợ |
| Recall | Ngân hàng chuyển yêu cầu thu hồi đến ngân hàng nhận | Chờ phản hồi; chưa chứng minh tiền đã về |
| Return | Giao dịch/tiền được ngân hàng nhận trả lại theo quy tắc | Ghi nhận tiền về và cập nhật nghĩa vụ/số dư |
| Reversal | Bút toán hoặc hiệu ứng giao dịch được đảo theo căn cứ | Phải tham chiếu giao dịch gốc và số tiền được đảo |
| Khiếu nại | Khách hàng yêu cầu xem xét giao dịch | Mở hồ sơ xử lý; chưa tự động hoàn tiền |
| Bồi hoàn | Ngân hàng thực hiện khoản hoàn theo quyết định/chính sách | Ghi nhận riêng và không nhầm với return của ngân hàng nhận |

### Return một phần

Nếu lệnh 40 triệu chỉ được trả lại 15 triệu, ngân hàng phải:

- Ghi nhận số tiền thực nhận lại 15 triệu.
- Đối chiếu tham chiếu với lệnh gốc.
- Xác định 25 triệu còn lại đang ở trạng thái nào.
- Cập nhật số dư, hạn mức và phí theo phần được trả.
- Giữ hồ sơ mở cho đến khi phần còn lại được xử lý.

Không đảo toàn bộ 40 triệu nếu chỉ nhận lại 15 triệu.

## 20. Tình huống có nhiều giao dịch liên quan

Một hồ sơ rà soát có thể liên quan nhiều lệnh. Chuyên viên phải phân biệt giao dịch có chung chủ thể nhưng độc lập với giao dịch có cùng chỉ thị bị gửi lại.

### Nhiều lệnh đến cùng một người nhận

Khách hàng có thể hợp lệ khi thanh toán nhiều hóa đơn cho cùng nhà cung cấp. Cần đối chiếu hóa đơn, kỳ thanh toán, mã lệnh và tổng số tiền. Không tự động gộp mọi giao dịch cùng người nhận thành một lệnh.

### Một lệnh bị gửi lại nhiều lần

Nhiều request có thể tham chiếu cùng mã lệnh và cùng chỉ thị. Hồ sơ rà soát phải gắn vào một giao dịch gốc, thể hiện số lần retry và bảo đảm chỉ có một hiệu ứng tài chính.

### Một lệnh gốc và một lệnh mới

Nếu khách hàng xác nhận muốn thanh toán thêm một khoản mới, phải tạo lệnh mới với mã nghiệp vụ mới, xác thực và kiểm tra số dư/hạn mức lại. Không tái sử dụng mã idempotency của lệnh cũ.

## 21. Tải cao, độ trễ rà soát và giao dịch chưa rõ kết quả

Khi tải tăng, nhiều giao dịch có thể đồng thời bị đưa vào rà soát, nhiều chuyên viên cùng xem một hồ sơ hoặc nhiều lệnh cùng giữ chỗ trên một tài khoản. Yêu cầu nghiệp vụ là không mất cảnh báo, không xử lý trùng và không làm sai số dư.

### Độ trễ cần đo

- Thời gian từ khi nhận lệnh đến khi phát hiện tín hiệu cần rà soát.
- Thời gian tạo hồ sơ và đưa vào hàng đợi.
- Thời gian từ khi phân công đến khi chuyên viên nhận hồ sơ.
- Thời gian hoàn tất xác minh khách hàng.
- Thời gian phê duyệt quyết định.
- Thời gian giải phóng hold hoặc chuyển sang ghi Nợ.
- Thời gian gửi tra soát/recall và nhận phản hồi.
- Thời gian đối soát giao dịch chưa rõ.

Ví dụ mục tiêu nội bộ minh họa: giao dịch nội bộ có đủ dữ liệu có thể đặt P95 không quá 2 giây để tạo trạng thái pending review và giữ chỗ; P99 không quá 5 giây ở tải mục tiêu. Hồ sơ rủi ro cao cần SLA tiếp nhận của chuyên viên riêng, ví dụ P95 dưới 5 phút trong giờ trực. Các mốc này là ví dụ thiết kế SLA, không phải chuẩn chung; cần tách SLA ngân hàng kiểm soát khỏi thời gian phản hồi của khách hàng và ngân hàng nhận.

### Tính đúng của số dư và hạn mức

- Mỗi lệnh chỉ giữ chỗ một lần.
- Một lệnh retry không tạo thêm hold hoặc ghi Nợ.
- Hai lệnh độc lập phải giữ chỗ riêng và cộng dồn trên cùng tài khoản.
- Không giải phóng hold khi kết quả thanh toán còn chưa rõ.
- Chuyển hold thành ghi Nợ đúng một lần.
- Từ chối trước ghi Nợ phải giải phóng đúng số tiền.
- Return một phần chỉ khôi phục đúng phần đã nhận.
- Hạn mức được giữ, tiêu thụ và khôi phục theo cùng mã giao dịch gốc.
- Quyết định rà soát phải gắn với đúng phiên bản giao dịch và trạng thái tiền.

### Timeout sau khi gửi lệnh

1. Giữ nguyên mã lệnh nghiệp vụ, khóa chống gửi trùng và mã tham chiếu.
2. Tra cứu trạng thái ghi Nợ và hold trên tài khoản nguồn.
3. Tra cứu journal và trạng thái gửi đến tuyến thanh toán.
4. Tra cứu phản hồi ngân hàng nhận/clearing/settlement.
5. Kiểm tra hồ sơ rà soát đã gắn với giao dịch gốc chưa.
6. Nếu giao dịch đã hoàn tất, trả trạng thái gốc; không tạo giao dịch mới.
7. Nếu chưa có hiệu ứng tài chính, tiếp tục xử lý lệnh gốc theo quyết định và trạng thái hiện tại.
8. Nếu đã ghi Nợ nhưng chưa rõ tiền đến đâu, giữ hồ sơ ở trạng thái tra soát; không gửi lại như lệnh mới.
9. Khi có kết quả, đối chiếu tiền, journal, hold, hạn mức và số dư.

### Quản lý hàng đợi rà soát

- Ưu tiên theo mức rủi ro, số tiền có thể mất, khả năng can thiệp và thời hạn tuyến thanh toán.
- Phân công một chủ hồ sơ chính để tránh hai người ra quyết định khác nhau.
- Khóa hoặc kiểm soát cập nhật đồng thời khi một hồ sơ đang được xử lý.
- Có cơ chế bàn giao ca và cảnh báo hồ sơ sắp quá SLA.
- Có quyền chuyển cấp khi thiếu bằng chứng hoặc có xung đột lợi ích.
- Không tự động giải phóng giao dịch chỉ vì hàng đợi quá tải.
- Có phương án xử lý an toàn khi dịch vụ rà soát không khả dụng.

## 22. Đối soát hồ sơ rà soát và kết quả tài chính

Đóng hồ sơ chỉ khi quyết định, trạng thái giao dịch và hiệu ứng tài chính khớp nhau.

### Dữ liệu đối chiếu

1. Mã giao dịch gốc và các request retry.
2. Chủ tài khoản và người thực hiện.
3. Người thụ hưởng, ngân hàng nhận và tuyến thanh toán.
4. Số tiền, đồng tiền, phí và ngày giá trị.
5. Tín hiệu/cảnh báo và bằng chứng đã xác minh.
6. Người rà soát, người kiểm soát và người phê duyệt.
7. Trạng thái hold và thời điểm giữ/giải phóng.
8. Số dư sổ cái và số dư khả dụng.
9. Hạn mức đã sử dụng, đang giữ và được khôi phục.
10. Journal ghi Nợ, clearing, return hoặc reversal.
11. Trạng thái ngân hàng nhận và settlement.
12. Yêu cầu recall/tra soát và phản hồi.
13. Thông báo khách hàng và kết quả xác minh.
14. Giao dịch liên quan, lệnh độc lập và hồ sơ khiếu nại.
15. Kết quả cuối cùng và lý do đóng hồ sơ.

### Câu hỏi đối soát

- Giao dịch có đúng mã lệnh và đúng chủ tài khoản không?
- Hold có khớp số tiền và trạng thái lệnh không?
- Số dư khả dụng có được khôi phục đúng sau giải phóng không?
- Giao dịch đã ghi Nợ chưa; nếu có, journal có tham chiếu đúng không?
- Lệnh đã rời ngân hàng chưa và ngân hàng nhận đã phản hồi chưa?
- Có lệnh retry bị ghi Nợ hoặc giữ chỗ hai lần không?
- Hai lệnh độc lập có bị gộp hoặc bỏ sót không?
- Return/recall đã có tiền thực nhận hay chỉ mới có yêu cầu?
- Hạn mức đã được giải phóng/khôi phục đúng bucket chưa?
- Quyết định có đúng người, đúng quyền và đúng thời điểm không?
- Thông báo khách hàng có khớp trạng thái thực tế không?
- Hồ sơ đã có đủ bằng chứng và lý do đóng chưa?

### Cầu nối số dư

Với tài khoản nguồn:

\[
\text{Khả dụng}
=\text{Sổ cái}
-\text{Giữ chỗ}
-\text{Phong tỏa hợp lệ}
\]

Với một giao dịch đã ghi Nợ:

\[
\text{Tác động ròng}
=\text{Ghi Nợ gốc}
-\text{Tiền return đã nhận và ghi Có}
\]

Không lấy yêu cầu recall làm tiền return. Không cộng lại hạn mức khi chưa đạt sự kiện khôi phục theo chính sách.

## 23. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| FR-REV-01 | Tạo cảnh báo rà soát | Có mã giao dịch gốc, lý do, thời điểm và trạng thái |
| FR-REV-02 | Phân biệt tín hiệu và kết luận | Cảnh báo không tự động được ghi là gian lận đã xác minh |
| FR-REV-03 | Hồ sơ giao dịch | Có chủ tài khoản, người thực hiện, người nhận, số tiền, kênh và trạng thái |
| FR-REV-04 | Xác định thời điểm rà soát | Phân biệt trước ghi Nợ, sau ghi Nợ và sau settlement |
| FR-REV-05 | Giữ chỗ trước ghi Nợ | Giảm số dư khả dụng đúng số tiền, không ghi Nợ sổ cái |
| FR-REV-06 | Giải phóng hold | Khôi phục số dư khả dụng và hạn mức đúng một lần |
| FR-REV-07 | Từ chối trước ghi Nợ | Không có bút toán ghi Nợ; hold được giải phóng |
| FR-REV-08 | Giao dịch được giải phóng | Tiếp tục đúng lệnh gốc, không tạo lệnh mới |
| FR-REV-09 | Rà soát sau ghi Nợ | Không tự xóa/đảo bút toán; xử lý theo trạng thái thanh toán |
| FR-REV-10 | Lệnh đã gửi ngân hàng nhận | Recall được theo dõi như yêu cầu, không coi là đã thu hồi |
| FR-REV-11 | Return đã xác nhận | Chỉ ghi Có/đảo theo tiền thực nhận và tham chiếu gốc |
| FR-REV-12 | Return một phần | Chỉ khôi phục phần tiền thực tế đã nhận |
| FR-REV-13 | Phạm vi hạn chế | Hold giao dịch không tự động phong tỏa toàn bộ tài khoản |
| FR-REV-14 | Xác minh khách hàng cá nhân | Có kết quả qua kênh chính thức và bằng chứng |
| FR-REV-15 | Xác minh doanh nghiệp | Kiểm tra pháp nhân, vai trò, ma trận ký và ủy quyền |
| FR-REV-16 | Xác minh người thụ hưởng | Đối chiếu tài khoản, ngân hàng, chỉ thị và chứng từ phù hợp |
| FR-REV-17 | Quyền chuyên viên | Chuyên viên chỉ thực hiện trong phạm vi được cấp |
| FR-REV-18 | Phê duyệt độc lập | Quyết định vượt quyền có người phê duyệt và dấu vết |
| FR-REV-19 | Khách hàng không phản hồi | Xử lý theo thời hạn và trạng thái tài chính, không kết luận gian lận tự động |
| FR-REV-20 | Thông báo khách hàng | Nêu trạng thái và kênh xác minh, không yêu cầu mật khẩu/OTP/PIN |
| FR-REV-21 | Một lệnh bị gửi lại | Không tạo hold, ghi Nợ, tiêu thụ hạn mức hoặc hồ sơ độc lập lần hai |
| FR-REV-22 | Hai lệnh độc lập | Đánh giá riêng và cộng dồn số dư/hạn mức |
| FR-REV-23 | Hai lệnh đồng thời | Tổng hold/ghi Nợ không vượt số dư khả dụng và hạn mức |
| FR-REV-24 | Timeout chưa rõ | Tra cứu hold, journal, tuyến và settlement trước retry |
| FR-REV-25 | Hàng đợi rà soát | Có phân công, SLA, ưu tiên và bàn giao |
| FR-REV-26 | Nhật ký quyết định | Lưu người thực hiện, thời điểm, bằng chứng, lý do và phiên bản |
| FR-REV-27 | Tài khoản bị hạn chế | Có căn cứ, phạm vi, thẩm quyền và thời hạn |
| FR-REV-28 | Hạn mức sau return | Khôi phục đúng bucket, số tiền và thời điểm |
| FR-REV-29 | Đối soát số dư | Sổ cái, hold, khả dụng, journal và settlement khớp hoặc có ngoại lệ |
| FR-REV-30 | Đóng hồ sơ | Quyết định, thông báo, trạng thái tài chính và bằng chứng nhất quán |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — rà soát trước ghi Nợ, giao dịch hợp lệ**

- Tài khoản có số dư sổ cái 100 triệu, hold cũ 10 triệu.
- Lệnh mới 30 triệu bị đưa vào rà soát và được giữ chỗ.
- Khách hàng xác minh hợp lệ, người có thẩm quyền giải phóng lệnh.
- Kết quả đạt: hold rà soát được chuyển sang xử lý; khi ghi Nợ, sổ cái còn 70 triệu, hold cũ còn 10 triệu, khả dụng 60 triệu.

**Tình huống 2 — từ chối trước ghi Nợ**

- Cùng trạng thái ban đầu, lệnh 30 triệu bị từ chối sau rà soát.
- Kết quả đạt: không ghi Nợ; hold 30 triệu được giải phóng; số dư khả dụng trở lại 90 triệu.

**Tình huống 3 — đã ghi Nợ, timeout và retry**

- PAY-001 trị giá 40 triệu đã ghi Nợ nhưng ứng dụng không nhận phản hồi.
- Kênh gửi lại PAY-001 với cùng khóa chống gửi trùng.
- Kết quả đạt: trả trạng thái lệnh gốc; không giữ chỗ/ghi Nợ/tiêu thụ hạn mức lần hai.

**Tình huống 4 — hai lệnh độc lập cùng tài khoản**

- Tài khoản có 40 triệu khả dụng.
- PAY-101 là 25 triệu và PAY-102 là 15 triệu, có hai chỉ thị riêng.
- Kết quả đạt: mỗi lệnh giữ chỗ và ghi Nợ một lần; tổng tiền là 40 triệu, khả dụng về 0.

**Tình huống 5 — hai lệnh đồng thời vượt số dư**

- Tài khoản có 30 triệu khả dụng; hai lệnh độc lập 20 triệu và 15 triệu đến cùng lúc.
- Kết quả đạt: chỉ một lệnh được giữ chỗ trước; tổng giữ chỗ không vượt 30 triệu.

**Tình huống 6 — đã gửi ngân hàng nhận, đang chờ recall**

- Lệnh 30 triệu đã ghi Nợ và được gửi đi; ngân hàng chuyển gửi yêu cầu recall do có khiếu nại.
- Kết quả đạt: trạng thái thể hiện recall đang chờ; không ghi Có cho khách hàng khi tiền chưa về.

**Tình huống 7 — return một phần**

- Lệnh gốc 40 triệu, ngân hàng nhận trả lại 15 triệu.
- Kết quả đạt: chỉ ghi nhận 15 triệu đã về; 25 triệu còn lại tiếp tục được tra soát; không đảo toàn bộ lệnh.

## 24. Checklist rà soát giao dịch đang thực hiện

Trước khi quyết định giải phóng, từ chối hoặc chuyển cấp, xác nhận:

1. Mã giao dịch gốc và khóa chống gửi trùng là gì?
2. Lệnh đang ở trước ghi Nợ, sau ghi Nợ hay đã settlement?
3. Chủ tài khoản và người thực hiện có đúng quyền không?
4. Người thụ hưởng và tài khoản nhận có khớp chỉ thị không?
5. Tín hiệu nào tạo cảnh báo và dữ kiện nào đã được xác minh?
6. Có yêu cầu xác thực tăng cường hoặc xác nhận khách hàng không?
7. Số dư sổ cái, số dư khả dụng và hold hiện tại là bao nhiêu?
8. Hạn mức đã sử dụng và đang giữ ở từng phạm vi là bao nhiêu?
9. Hold có gắn với đúng mã lệnh và đúng số tiền không?
10. Có giao dịch khác cùng tài khoản đang chờ hoặc đồng thời không?
11. Đây là retry cùng lệnh hay một chỉ thị độc lập?
12. Chuyên viên có đủ quyền đưa ra quyết định không?
13. Có cần kiểm soát viên hoặc cấp phê duyệt độc lập không?
14. Khách hàng đã được liên hệ qua kênh chính thức chưa?
15. Thời hạn xử lý và SLA của tuyến thanh toán là gì?
16. Nếu từ chối, hold và hạn mức được giải phóng như thế nào?
17. Nếu giải phóng, lệnh gốc sẽ tiếp tục ở bước nào?
18. Nếu đã ghi Nợ, có thể hủy hay chỉ có thể tra soát/recall?
19. Tiền return đã thực nhận chưa và là toàn bộ hay một phần?
20. Số dư, journal, settlement, hạn mức và hồ sơ đã đối soát trước khi đóng chưa?

Giao dịch đang thực hiện được xử lý đúng khi ngân hàng xác định rõ **thời điểm rà soát, trạng thái tiền, bằng chứng, quyền quyết định, phạm vi giữ chỗ và khả năng can thiệp của tuyến thanh toán**. Cảnh báo không phải kết luận gian lận; hold không phải ghi Nợ; recall không phải tiền đã thu hồi. Retry cùng lệnh chỉ có một hiệu ứng tài chính, còn hai lệnh độc lập phải được đánh giá và cộng dồn riêng.
