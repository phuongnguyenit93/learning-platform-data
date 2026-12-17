# Phân biệt chặn lệnh, giữ tiền và hạn chế tài khoản

## 1. Mục tiêu nghiệp vụ

Trong hoạt động ngân hàng, hệ thống kiểm soát gian lận có thể ngăn một chỉ thị thanh toán, tạm giữ một khoản tiền hoặc hạn chế một phần/toàn bộ hoạt động của tài khoản. Ba biện pháp này có thể cùng xuất hiện trong một vụ việc nhưng khác nhau về đối tượng tác động, thời điểm, căn cứ, hiệu lực và ảnh hưởng đến số dư.

- **Chặn lệnh (transaction block/decline):** ngăn một chỉ thị hoặc giao dịch cụ thể tiếp tục được xử lý. Thông thường, lệnh bị chặn trước khi ghi Nợ; nếu đã có khoản giữ hoặc bút toán trước đó thì phải xử lý riêng.
- **Giữ tiền (funds hold/reservation):** dành riêng một khoản tiền cho một mục đích hoặc để chờ xác minh/quyết toán. Số dư khả dụng giảm, trong khi số dư sổ cái có thể chưa thay đổi.
- **Hạn chế tài khoản (account restriction):** giới hạn một hay nhiều loại hoạt động trên tài khoản hoặc quan hệ khách hàng, chẳng hạn tạm dừng ghi Nợ, chuyển tiền ra, rút tiền hoặc thay đổi thông tin. Phạm vi có thể áp dụng toàn tài khoản, một kênh, một sản phẩm hoặc một nhóm chức năng.

Không dùng ba thuật ngữ thay thế nhau. Chặn một lệnh chuyển tiền không đồng nghĩa tài khoản bị khóa. Giữ 5 triệu đồng cho một giao dịch thẻ không đồng nghĩa toàn bộ tài khoản bị phong tỏa. Hạn chế giao dịch ghi Nợ không nhất thiết ngăn tài khoản nhận tiền nếu quy định và phạm vi hạn chế cho phép.

Phân tích nghiệp vụ phải xác định:

- Đối tượng bị kiểm soát là chỉ thị, khoản tiền, tài khoản, thẻ, kênh hay toàn bộ quan hệ khách hàng?
- Căn cứ nào kích hoạt biện pháp: cảnh báo gian lận, yêu cầu khách hàng, nghĩa vụ pháp lý, chỉ thị cơ quan có thẩm quyền hay quy tắc sản phẩm?
- Ai hoặc hệ thống nào được quyền áp dụng, gia hạn, điều chỉnh và gỡ biện pháp?
- Biện pháp bắt đầu và kết thúc lúc nào; có thời hạn hay điều kiện giải tỏa không?
- Số dư sổ cái, số dư khả dụng, khoản giữ và hạn mức thay đổi thế nào?
- Các giao dịch đang chờ, đã ghi Nợ, đã ghi Có hoặc đang clearing được xử lý ra sao?
- Khách hàng được thông báo nội dung gì và qua kênh nào?
- Làm sao phân biệt một lệnh bị gửi lại với hai lệnh hợp lệ cùng trừ tiền?
- Khi tải cao hoặc kết quả chưa rõ, ngân hàng bảo vệ tính đúng của số dư và đối soát như thế nào?

Nội dung tập trung vào kiểm soát gian lận trong nghiệp vụ ngân hàng. Căn cứ pháp lý, thẩm quyền phong tỏa, bảo mật thông tin tra soát và thời hạn xử lý phải theo quy định hiện hành, hợp đồng và chính sách của ngân hàng. Các ngưỡng và thời gian trong ví dụ là giả định minh họa, không phải chuẩn áp dụng chung.

## 2. Ba biện pháp và đối tượng tác động

| Tiêu chí | Chặn lệnh | Giữ tiền | Hạn chế tài khoản |
|---|---|---|---|
| Đối tượng | Một chỉ thị/giao dịch cụ thể | Một số tiền cụ thể | Tài khoản, thẻ, kênh hoặc nhóm chức năng |
| Mục đích | Ngăn giao dịch đáng ngờ/không hợp lệ tiếp tục | Bảo toàn khoản tiền trong thời gian chờ | Ngăn hoạt động thuộc phạm vi rủi ro hoặc nghĩa vụ |
| Thời điểm | Thường trước khi hoàn tất xử lý | Trước hoặc trong khi chờ ghi sổ/quyết toán | Có thể áp dụng trước khi có giao dịch mới |
| Số dư sổ cái | Thường không đổi nếu chưa ghi sổ | Thường không đổi | Không tự thay đổi chỉ vì hạn chế |
| Số dư khả dụng | Không đổi nếu không có khoản giữ; có thể đã giảm nếu hold tồn tại | Giảm theo khoản giữ | Có thể giảm phần được phép sử dụng theo phạm vi hạn chế |
| Phạm vi | Một giao dịch | Một phần tiền | Nhiều giao dịch hoặc chức năng |
| Gỡ bỏ | Hủy quyết định chặn hoặc xử lý yêu cầu mới | Giải phóng/chuyển thành ghi Nợ/điều chỉnh | Gỡ hạn chế theo thẩm quyền và căn cứ |
| Dấu vết | Mã giao dịch, lý do, quyết định | Mã hold, số tiền, thời hạn | Mã hạn chế, phạm vi, căn cứ, người duyệt |

Một giao dịch có thể đồng thời bị chặn và khoản giữ cũ vẫn tồn tại. Ví dụ giao dịch thẻ đã được cấp phép và giữ tiền, sau đó phát hiện rủi ro nên chặn clearing tiếp theo. Khi đó ngân hàng phải xác định khoản giữ được duy trì hay giải phóng; không được cho rằng chặn clearing tự động xóa hold.

## 3. Chặn lệnh (transaction block)

### 3.1. Bản chất

Chặn lệnh là quyết định không cho một yêu cầu cụ thể tiếp tục đến bước xử lý tiếp theo. Lệnh có thể bị chặn khi mới được gửi, sau bước xác thực, trước khi ghi Nợ, trước khi gửi sang mạng thanh toán hoặc trong một trạng thái chờ mà quy tắc cho phép dừng.

Các kết quả thường gặp:

- Từ chối ngay khi kiểm tra đầu vào.
- Tạm dừng để xác minh thêm.
- Chờ kiểm soát viên hoặc bộ phận chuyên trách quyết định.
- Hủy lệnh theo yêu cầu hợp lệ trước khi giao dịch không thể hủy.
- Chuyển sang quy trình tra soát nếu tiền đã ghi Nợ hoặc đã gửi đi.

“Block” không tự xác định kết quả tài chính. Cần kiểm tra giao dịch đã tạo khoản giữ, đã ghi Nợ, đã ghi Có hoặc đã vào clearing chưa.

### 3.2. Các trường hợp có thể kích hoạt chặn

Ví dụ tín hiệu nghiệp vụ ở mức khái quát:

- Giao dịch khác thường so với lịch sử sử dụng tài khoản.
- Người thụ hưởng mới hoặc thay đổi thông tin nhận tiền ngay trước giao dịch.
- Nhiều chỉ thị liên tiếp trong thời gian ngắn.
- Thiết bị, kênh hoặc cách xác thực có dấu hiệu bị chiếm quyền.
- Tài khoản nguồn/đích có cảnh báo gian lận hoặc bị báo cáo liên quan.
- Giao dịch vượt điều kiện sản phẩm, hạn mức hoặc thẩm quyền.
- Thông tin giao dịch không nhất quán với chỉ thị khách hàng.
- Có yêu cầu kiểm tra tuân thủ, cấm vận hoặc nghĩa vụ pháp lý.

Không phải mọi cảnh báo đều chứng minh có gian lận. Cảnh báo là căn cứ để áp dụng mức kiểm soát phù hợp và xác minh theo chính sách.

### 3.3. Tác động số dư

Nếu chặn trước khi giữ tiền và trước khi ghi Nợ:

- Không phát sinh bút toán ghi Nợ giao dịch chính.
- Số dư sổ cái không đổi.
- Số dư khả dụng không đổi, trừ phí hợp lệ hoặc khoản giữ khác đã tồn tại.
- Lệnh không được gửi tiếp sang thanh toán.

Nếu trước đó đã tạo hold:

- Chặn lệnh không tự giải phóng hold.
- Phải có quyết định riêng về duy trì, giảm hoặc giải phóng khoản giữ.
- Nếu đã ghi Nợ, không xử lý như trường hợp chặn trước ghi sổ; cần xác minh khả năng đảo/return.

### 3.4. Thông báo cho khách hàng

Thông báo nên nêu trạng thái phù hợp, ví dụ “Giao dịch chưa được thực hiện và đang được ngân hàng kiểm tra” hoặc “Yêu cầu không được chấp nhận”. Không khẳng định tiền đã hoàn nếu hold chưa được giải phóng hoặc bút toán hoàn chưa ghi Có.

Với trường hợp có yêu cầu pháp lý hoặc điều tra, nội dung thông báo phải tuân theo giới hạn tiết lộ thông tin. Không cung cấp chi tiết cảnh báo, quy tắc phát hiện hoặc thông tin có thể ảnh hưởng đến quá trình xử lý.

## 4. Giữ tiền (funds hold/reservation)

### 4.1. Bản chất

Giữ tiền là dành riêng một phần số dư để bảo đảm một giao dịch hoặc nghĩa vụ có thể được thực hiện. Khoản giữ làm giảm số dư khả dụng, nhưng không nhất thiết làm giảm số dư sổ cái.

Các trường hợp thường gặp:

- Authorization giao dịch thẻ tại POS hoặc trực tuyến.
- Rút tiền ATM đã được phê duyệt nhưng đang chờ xác nhận nhả tiền.
- Đặt cọc/đặt chỗ theo thỏa thuận.
- Khoản tiền chờ xác minh theo quy trình hợp lệ.
- Khoản bảo đảm nghĩa vụ hoặc ký quỹ theo sản phẩm.

Không phải mọi hold đều là biện pháp chống gian lận. Cần phân biệt hold thương mại theo sản phẩm với hold do rủi ro, tra soát hoặc yêu cầu pháp lý.

### 4.2. Dữ liệu của khoản giữ

Một khoản giữ cần có tối thiểu:

- Mã hold duy nhất.
- Mã giao dịch/chỉ thị gốc.
- Tài khoản và đồng tiền.
- Số tiền ban đầu và số tiền còn giữ.
- Lý do và loại hold.
- Thời điểm tạo, ngày giá trị và thời điểm hết hạn.
- Chủ thể/đơn vị tạo và thẩm quyền.
- Điều kiện chuyển thành ghi Nợ, gia hạn, giảm hoặc giải phóng.
- Bút toán/sự kiện liên quan nếu có.

Không tạo hold không có mã tham chiếu và không có điều kiện giải tỏa. Hold tồn tại lâu hơn dự kiến phải được đưa vào hàng đợi xử lý.

### 4.3. Tác động số dư

Ví dụ tài khoản có số dư sổ cái 30.000.000 VND, không có thấu chi. Ngân hàng giữ 8.000.000 VND:

| Chỉ tiêu | Trước giữ | Sau giữ |
|---|---:|---:|
| Số dư sổ cái | 30.000.000 | 30.000.000 |
| Khoản giữ | 0 | 8.000.000 |
| Số dư khả dụng | 30.000.000 | 22.000.000 |

Khi hold 8 triệu được chuyển thành ghi Nợ 7,5 triệu và giải phóng phần còn lại:

| Chỉ tiêu | Trước ghi sổ | Sau ghi sổ và giải phóng |
|---|---:|---:|
| Số dư sổ cái | 30.000.000 | 22.500.000 |
| Khoản giữ | 8.000.000 | 0 |
| Số dư khả dụng | 22.000.000 | 22.500.000 |

Số dư khả dụng tăng 500.000 VND vì số tiền cuối cùng thấp hơn khoản giữ. Không được ghi Nợ 7,5 triệu mà vẫn giữ nguyên 8 triệu, làm giảm khả dụng thành 14,5 triệu.

### 4.4. Thời hạn và giải phóng

Hold có thể được:

- Chuyển thành ghi Nợ khi giao dịch hoàn tất.
- Giảm xuống số tiền quyết toán cuối.
- Giải phóng toàn bộ khi giao dịch bị hủy/từ chối.
- Gia hạn khi có căn cứ, đúng thẩm quyền và thông báo phù hợp.
- Chuyển sang trạng thái tranh chấp/tra soát nếu kết quả chưa rõ.

Thời hạn hold phụ thuộc loại giao dịch, mạng thanh toán, hợp đồng và quy tắc sản phẩm. Không tự đặt một thời hạn chung cho mọi hold.

### 4.5. Hold do kiểm soát gian lận

Nếu giữ tiền do nghi ngờ gian lận, phải xác định căn cứ, phạm vi số tiền, thời hạn xem xét và người có thẩm quyền. Không dùng hold để thay thế một lệnh phong tỏa toàn tài khoản nếu căn cứ chỉ cho phép giữ một khoản cụ thể. Ngược lại, nếu có căn cứ pháp lý hạn chế toàn bộ tài khoản, một hold nhỏ không đủ để thực hiện yêu cầu đó.

## 5. Hạn chế tài khoản (account restriction)

### 5.1. Bản chất

Hạn chế tài khoản là trạng thái kiểm soát áp dụng ở cấp tài khoản hoặc một phạm vi chức năng của tài khoản. Biện pháp có thể ngăn một số giao dịch hoặc thay đổi quyền sử dụng tài khoản trong một khoảng thời gian.

Ví dụ:

- Tạm dừng giao dịch ghi Nợ.
- Hạn chế chuyển tiền ra ngoài nhưng vẫn cho phép nhận tiền.
- Tạm khóa kênh số trong khi tài khoản vẫn hoạt động tại quầy theo điều kiện.
- Tạm dừng rút tiền mặt/thanh toán thẻ.
- Hạn chế thay đổi thông tin định danh hoặc người thụ hưởng.
- Phong tỏa toàn bộ hoặc một phần số dư theo căn cứ pháp lý/hợp đồng.

Các trạng thái này không đồng nghĩa. “Khóa Mobile Banking” không nhất thiết là “phong tỏa tài khoản”. “Chặn chuyển tiền ra” không nhất thiết ngăn tiền lương chuyển vào.

### 5.2. Phạm vi hạn chế

Quyết định phải xác định:

- Đối tượng: CIF, tài khoản, thẻ, hợp đồng, kênh hoặc sản phẩm.
- Hành động bị hạn chế: ghi Nợ, ghi Có, rút tiền, chuyển tiền, thanh toán, thay đổi thông tin.
- Phạm vi tiền: toàn bộ số dư, một số tiền cụ thể hay chỉ giao dịch mới.
- Thời điểm bắt đầu và thời hạn.
- Căn cứ áp dụng và đơn vị chịu trách nhiệm.
- Người/cấp có quyền áp dụng và gỡ.
- Điều kiện xem xét lại hoặc chấm dứt.

Không ghi chung “tài khoản bị khóa” nếu thực tế chỉ hạn chế một kênh hoặc một loại giao dịch.

### 5.3. Tác động số dư

Hạn chế tài khoản tự nó thường là trạng thái quyền sử dụng, không phải bút toán. Tác động lên số dư khả dụng phụ thuộc phạm vi:

- Chỉ khóa kênh: số dư sổ cái và khả dụng có thể không đổi; khách không thể giao dịch qua kênh đó.
- Chặn ghi Nợ: tiền vẫn nằm trong sổ cái nhưng khách không thể sử dụng phần bị hạn chế theo phạm vi.
- Phong tỏa một phần: số dư sổ cái không đổi; phần phong tỏa bị trừ khỏi khả dụng.
- Phong tỏa toàn bộ: toàn bộ số tiền thuộc phạm vi phong tỏa không khả dụng; số dư sổ cái vẫn được theo dõi.
- Hạn chế ghi Có: chỉ áp dụng nếu có căn cứ và hệ thống xác định được cách xử lý tiền đến; có thể phải chuyển vào tài khoản chờ hoặc trả lại.

Không tự ghi giảm dư nợ hoặc giảm số dư tiền gửi chỉ vì tài khoản bị hạn chế.

### 5.4. Giao dịch đang chờ khi áp dụng hạn chế

Khi tài khoản bị hạn chế, phải rà soát:

- Lệnh đã được tiếp nhận nhưng chưa phê duyệt.
- Lệnh đã được phê duyệt nhưng chưa ghi Nợ.
- Lệnh đã ghi Nợ nhưng chưa quyết toán.
- Lệnh đã gửi clearing nhưng chưa có phản hồi.
- Giao dịch thẻ đã authorization nhưng chưa clearing.
- Khoản ghi Có đang chờ xác nhận.
- Lệnh trích nợ tự động và batch đang chạy.

Không mặc định biện pháp hạn chế mới có thể hủy hồi tố giao dịch đã thực thi. Xử lý phụ thuộc trạng thái và căn cứ pháp lý/hợp đồng.

## 6. Phân biệt hạn chế tài khoản với phong tỏa tiền

Phong tỏa tiền là một dạng hạn chế quyền sử dụng một số tiền cụ thể, thường gắn với căn cứ pháp lý, hợp đồng hoặc quyết định có thẩm quyền. Hạn chế tài khoản có thể rộng hơn hoặc hẹp hơn:

- Khóa một kênh mà không phong tỏa tiền.
- Hạn chế một loại giao dịch mà không giữ một khoản tiền xác định.
- Phong tỏa một phần số dư nhưng vẫn cho phép giao dịch khác với phần còn lại.
- Phong tỏa toàn bộ số dư trong phạm vi quyết định.

Khi nhận yêu cầu phong tỏa, ngân hàng cần xác định đúng chủ thể, tài khoản, số tiền/phạm vi, thời điểm, căn cứ và thẩm quyền. Nếu yêu cầu chỉ nêu một số tiền, không tự phong tỏa toàn bộ tài khoản nếu không có căn cứ. Nếu yêu cầu áp dụng toàn bộ, không chỉ tạo hold bằng một phần số dư.

## 7. Thứ tự đánh giá trước khi áp dụng biện pháp

Một luồng kiểm soát có thể thực hiện theo trình tự:

1. Nhận chỉ thị hoặc tín hiệu rủi ro.
2. Xác định khách hàng, tài khoản, giao dịch và kênh.
3. Xác định giao dịch đang ở bước nào: tiếp nhận, xác thực, giữ tiền, ghi Nợ, clearing, ghi Có.
4. Kiểm tra căn cứ: cảnh báo nội bộ, yêu cầu khách hàng, hợp đồng, quy định hoặc quyết định có thẩm quyền.
5. Chọn biện pháp tối thiểu đủ đáp ứng mục đích và đúng phạm vi.
6. Xác định số tiền bị ảnh hưởng và tác động lên số dư khả dụng.
7. Kiểm tra các lệnh khác đang chờ trên cùng tài khoản.
8. Trình đúng cấp phê duyệt nếu biện pháp cần quyết định của con người.
9. Ghi nhận biện pháp và gửi thông báo phù hợp.
10. Theo dõi thời hạn, kết quả xác minh và điều kiện gỡ bỏ.
11. Gỡ, gia hạn, chuyển trạng thái hoặc xử lý giao dịch theo quyết định.
12. Đối soát bút toán, khoản giữ, số dư và thông báo.

Biện pháp phải tương xứng với căn cứ và phạm vi. Một cảnh báo về một giao dịch không tự động là căn cứ khóa toàn bộ tài khoản nếu chính sách không cho phép.

## 8. Nguồn kích hoạt và mức độ kiểm soát

| Nguồn | Ví dụ | Biện pháp có thể xem xét |
|---|---|---|
| Hệ thống phát hiện gian lận | Giao dịch khác thường, dấu hiệu chiếm quyền | Chặn lệnh, xác thực bổ sung, tạm hạn chế kênh |
| Khách hàng báo mất thiết bị/thẻ | Nghi ngờ lộ thông tin xác thực | Khóa thẻ/kênh, chặn giao dịch mới |
| Đơn vị chấp nhận/ngân hàng đối tác | Cảnh báo giao dịch thẻ hoặc thanh toán | Chặn giao dịch liên quan, tra soát |
| Bộ phận vận hành | Lỗi xử lý, giao dịch trùng hoặc sai lệch | Tạm dừng luồng liên quan, kiểm tra |
| Tuân thủ/phòng chống rửa tiền | Cảnh báo cần xem xét theo quy định | Hạn chế/giữ theo thẩm quyền và nghĩa vụ pháp lý |
| Cơ quan có thẩm quyền | Quyết định phong tỏa/hạn chế hợp lệ | Áp dụng đúng đối tượng, số tiền và phạm vi |
| Hợp đồng/sản phẩm | Ký quỹ, tài sản bảo đảm, điều kiện tài khoản | Giữ tiền hoặc hạn chế theo điều khoản |

Phải lưu nguồn kích hoạt và căn cứ. Không dùng cùng một lý do chung “rủi ro” cho mọi loại hạn chế nếu cần chứng minh tính hợp lệ và phạm vi quyết định.

## 9. Vai trò và thẩm quyền áp dụng

| Vai trò | Trách nhiệm |
|---|---|
| Hệ thống giám sát | Phát hiện tín hiệu, chấm điểm/cảnh báo và đề xuất biện pháp theo cấu hình được duyệt |
| Nhân viên vận hành/giao dịch | Tiếp nhận yêu cầu, tra cứu trạng thái và lập hồ sơ |
| Checker | Kiểm tra căn cứ, tài khoản, số tiền, phạm vi và trạng thái giao dịch |
| Approver | Quyết định chặn/giữ/hạn chế trong phạm vi thẩm quyền |
| Bộ phận gian lận | Đánh giá dấu hiệu, điều phối xác minh và đề xuất xử lý |
| Tuân thủ/pháp chế | Đánh giá nghĩa vụ pháp lý, cấm vận, yêu cầu cơ quan có thẩm quyền |
| Bộ phận tài khoản/thanh toán | Thực hiện hạn chế, ghi sổ, giải phóng hold hoặc xử lý return |
| Đối soát | Kiểm tra hiệu lực biện pháp, số dư, bút toán và trạng thái giao dịch |

Hệ thống có thể tự động chặn giao dịch theo quy tắc đã được phê duyệt. Việc tự động áp dụng hạn chế tài khoản rộng hoặc phong tỏa tiền phải theo phạm vi ủy quyền, căn cứ và kiểm soát được ngân hàng phê duyệt. Không trao quyền gỡ hạn chế rộng cho người không có thẩm quyền.

## 10. Hồ sơ kiểm soát cần lưu

### 10.1. Hồ sơ tín hiệu

- Mã cảnh báo/vụ việc.
- Thời điểm và nguồn phát hiện.
- Khách hàng, tài khoản, thẻ hoặc giao dịch liên quan.
- Loại rủi ro ở mức phân loại nội bộ.
- Mức độ ưu tiên và trạng thái xử lý.
- Dữ liệu giao dịch liên quan và bằng chứng có thể truy vết.

### 10.2. Hồ sơ biện pháp

- Loại biện pháp: block, hold, restriction hoặc kết hợp.
- Đối tượng/phạm vi áp dụng.
- Số tiền và đồng tiền nếu là hold/phong tỏa.
- Lý do và căn cứ.
- Người lập, người kiểm soát, người phê duyệt.
- Thời điểm bắt đầu và hết hạn.
- Điều kiện rà soát/gỡ.
- Giao dịch đang chờ bị ảnh hưởng.
- Thông báo khách hàng và giới hạn tiết lộ.

### 10.3. Hồ sơ xử lý kết quả

- Kết quả xác minh.
- Quyết định duy trì, mở rộng, thu hẹp hoặc gỡ.
- Mã bút toán giữ/giải phóng/đảo/hoàn.
- Trạng thái clearing và phản hồi đối tác.
- Người chịu trách nhiệm.
- Thời điểm thông báo.
- Kết quả đối soát cuối ngày.

Không lưu chỉ một ghi chú tự do như “đã khóa vì nghi ngờ” mà thiếu loại hạn chế, phạm vi, thời hạn và người phê duyệt.

## 11. Trạng thái nghiệp vụ

### 11.1. Trạng thái chặn lệnh

| Trạng thái | Ý nghĩa |
|---|---|
| Flagged | Có tín hiệu cần xem xét |
| Pending Review | Chờ người/đơn vị kiểm tra |
| Blocked | Lệnh bị ngăn tiếp tục |
| Declined | Lệnh bị từ chối theo kết quả |
| Released | Quyết định chặn được gỡ; lệnh có thể cần tạo lại theo quy tắc |
| Cancelled | Chỉ thị được hủy hợp lệ |
| Unknown Outcome | Chưa rõ lệnh đã đi tiếp hoặc đã ghi sổ chưa |

### 11.2. Trạng thái giữ tiền

| Trạng thái | Ý nghĩa |
|---|---|
| Requested | Có yêu cầu tạo hold |
| Active | Khoản tiền đang được giữ |
| Partially Captured | Một phần hold đã chuyển thành ghi Nợ |
| Captured | Hold đã chuyển thành giao dịch ghi Nợ theo số tiền cuối |
| Partially Released | Một phần hold được giải phóng |
| Released | Toàn bộ hold đã giải phóng |
| Expired | Hết thời hạn theo quy tắc |
| Disputed | Đang có tranh chấp/tra soát |

### 11.3. Trạng thái hạn chế tài khoản

| Trạng thái | Ý nghĩa |
|---|---|
| Requested | Có yêu cầu áp dụng hạn chế |
| Pending Approval | Chờ phê duyệt |
| Active | Hạn chế đang có hiệu lực |
| Partially Lifted | Một phần phạm vi đã được gỡ |
| Suspended | Tạm dừng theo quyết định |
| Expired | Hết thời hạn nếu loại hạn chế có thời hạn |
| Lifted | Đã gỡ hạn chế |
| Superseded | Được thay thế bằng quyết định/phạm vi mới |

Một hồ sơ có thể có trạng thái khác nhau ở ba lớp. Ví dụ lệnh chuyển tiền bị Blocked, hold của giao dịch trước vẫn Active và tài khoản bị Restriction chỉ cho phép ghi Có.

## 12. Tình huống 1: Chặn một lệnh chuyển tiền

### 12.1. Dữ kiện giả định

Khách A có tài khoản thanh toán số dư sổ cái 40.000.000 VND, số dư khả dụng 40.000.000 VND. Khách tạo lệnh chuyển 12.000.000 VND đến người thụ hưởng mới. Hệ thống phát hiện tín hiệu cần xác minh và chặn lệnh trước khi tạo hold hoặc ghi Nợ.

### 12.2. Xử lý

- Lưu chỉ thị gốc và mã giao dịch.
- Đặt trạng thái Blocked/Pending Review theo quy trình.
- Không gửi lệnh thanh toán.
- Không ghi Nợ tài khoản.
- Không tạo hold nếu không cần giữ tiền theo căn cứ riêng.
- Chuyển hồ sơ cho bộ phận được giao xác minh.
- Gửi thông báo phù hợp với chính sách.

### 12.3. Biến động số dư

| Chỉ tiêu | Trước | Sau chặn |
|---|---:|---:|
| Số dư sổ cái | 40.000.000 | 40.000.000 |
| Khoản giữ | 0 | 0 |
| Số dư khả dụng | 40.000.000 | 40.000.000 |
| Số tiền đã ghi Nợ | 0 | 0 |

Nếu sau xác minh giao dịch hợp lệ, việc gỡ chặn không tự động đồng nghĩa lệnh cũ được gửi đi. Ngân hàng kiểm tra thời hạn, xác thực, số dư và chỉ thị còn hiệu lực; có thể yêu cầu khách xác nhận lại hoặc tạo lệnh mới theo quy tắc.

## 13. Tình huống 2: Giữ một khoản tiền

### 13.1. Dữ kiện giả định

Khách B có số dư sổ cái 25.000.000 VND. Một giao dịch thẻ có authorization 6.000.000 VND và tạo hold. Chưa có clearing.

### 13.2. Biến động

| Chỉ tiêu | Trước | Sau authorization |
|---|---:|---:|
| Số dư sổ cái | 25.000.000 | 25.000.000 |
| Hold | 0 | 6.000.000 |
| Số dư khả dụng | 25.000.000 | 19.000.000 |

Thông báo cần nói rõ đây là khoản tiền đang giữ/đặt chỗ, chưa phải ghi Nợ cuối cùng. Nếu đơn vị chấp nhận gửi clearing 5.800.000 VND, ngân hàng ghi Nợ 5,8 triệu và giải phóng 0,2 triệu còn lại. Nếu giao dịch bị hủy hợp lệ, ngân hàng giải phóng 6 triệu theo quy tắc.

## 14. Tình huống 3: Hạn chế ghi Nợ tài khoản

### 14.1. Dữ kiện giả định

Tài khoản C có số dư sổ cái 50.000.000 VND. Có căn cứ hợp lệ để tạm hạn chế giao dịch ghi Nợ trong phạm vi quyết định; quyết định không yêu cầu ngăn ghi Có.

### 14.2. Phạm vi

- Ngăn chuyển tiền ra và rút tiền từ tài khoản.
- Không cho tất toán hoặc đóng tài khoản trong thời gian hạn chế.
- Cho phép nhận tiền vào nếu quy định và quyết định cho phép.
- Không tự tạo bút toán giảm số dư.

### 14.3. Tác động

Số dư sổ cái vẫn 50 triệu. Số dư khả dụng có thể hiển thị 0 hoặc không cho phép sử dụng tùy cách hệ thống biểu diễn hạn chế; quan trọng là mọi lệnh ghi Nợ trong phạm vi bị cấm phải bị ngăn. Nếu tài khoản nhận 10 triệu và ghi Có được phép, số dư sổ cái có thể tăng lên 60 triệu nhưng tiền vẫn thuộc phạm vi hạn chế ghi Nợ.

### 14.4. Kiểm soát

Lưu quyết định, căn cứ, thời điểm hiệu lực, phạm vi, người phê duyệt và điều kiện gỡ. Không thông báo chi tiết nội bộ nếu có giới hạn pháp lý/bảo mật.

## 15. Tình huống 4: Kết hợp chặn lệnh và giữ tiền

Khách D có 18.000.000 VND. Một giao dịch thẻ 4.000.000 VND đã được authorization và hold. Sau đó phát hiện tín hiệu rủi ro liên quan đến giao dịch; ngân hàng chặn bước clearing tiếp theo để xác minh.

Phân tích:

- Lệnh/luồng clearing bị chặn.
- Hold 4 triệu vẫn Active cho đến khi có quyết định riêng.
- Số dư sổ cái vẫn 18 triệu nếu chưa posting.
- Số dư khả dụng là 14 triệu trong thời gian hold.
- Nếu xác minh giao dịch hợp lệ và clearing 3,8 triệu được chấp nhận, ghi Nợ 3,8 triệu, giải phóng 0,2 triệu.
- Nếu giao dịch không tiếp tục và hold được giải phóng, số dư khả dụng trở về 18 triệu.

Không kết luận số dư khả dụng trở về 18 triệu chỉ vì lệnh clearing bị chặn. Phải có sự kiện giải phóng hold.

## 16. Phân biệt chặn lệnh với hạn chế tài khoản theo phạm vi

| Tình huống | Chặn lệnh | Hạn chế tài khoản |
|---|---|---|
| Một lệnh chuyển tiền đáng ngờ | Ngăn đúng lệnh đó | Chỉ áp dụng nếu có căn cứ mở rộng |
| Nghi ngờ tài khoản bị chiếm quyền | Có thể chặn lệnh đang phát sinh | Có thể khóa kênh/đặt hạn chế chức năng |
| Thẻ bị báo mất | Chặn giao dịch thẻ mới | Khóa thẻ, không nhất thiết khóa tài khoản tiền gửi |
| Có quyết định phong tỏa tài khoản | Không đủ nếu chỉ chặn một lệnh | Áp dụng đúng phạm vi quyết định |
| Lệnh hợp lệ nhưng cần giữ tiền bảo đảm | Không phải biện pháp chính | Có thể dùng hold theo hợp đồng/sản phẩm |
| Tài khoản bị hạn chế ghi Nợ | Mọi lệnh ghi Nợ thuộc phạm vi bị ngăn | Quy tắc áp dụng ở cấp tài khoản |

Chọn biện pháp theo đúng đối tượng. Nếu chỉ cần ngăn một giao dịch cụ thể, không tự động khóa toàn bộ quan hệ khách hàng. Nếu có quyết định hạn chế toàn tài khoản, không chỉ chặn lệnh hiện tại rồi cho các kênh khác tiếp tục ghi Nợ.

## 17. Xử lý khi khách hàng khiếu nại hoặc yêu cầu gỡ

### 17.1. Khách cho rằng chặn nhầm

Ngân hàng tiếp nhận yêu cầu, xác minh khách hàng, tra cứu mã lệnh và lý do ở mức có thể cung cấp. Bộ phận được giao rà soát:

- Chỉ thị có đúng khách hàng không.
- Kênh/xác thực có hợp lệ không.
- Giao dịch đã ghi Nợ hoặc giữ tiền chưa.
- Có căn cứ pháp lý/hợp đồng khác không.
- Có giao dịch khác cùng tài khoản đang chờ không.

Nếu gỡ chặn, phải xác định lệnh cũ còn hiệu lực hay cần xác nhận lại. Không tự gửi lệnh cũ chỉ vì cảnh báo đã được gỡ.

### 17.2. Khách yêu cầu giải phóng hold

Kiểm tra:

- Hold có liên kết với giao dịch nào.
- Đơn vị chấp nhận đã gửi clearing chưa.
- Có reversal/void hay chưa.
- Hold còn trong thời hạn không.
- Có quy tắc mạng thanh toán hoặc hợp đồng yêu cầu duy trì không.

Nếu đủ điều kiện, giải phóng đúng số tiền còn giữ và gửi thông báo. Nếu không thể giải phóng ngay, nêu trạng thái và thời hạn xử lý theo quy tắc.

### 17.3. Khách yêu cầu gỡ hạn chế tài khoản

Chỉ gỡ khi đơn vị có thẩm quyền xác nhận căn cứ đã kết thúc hoặc quyết định mới cho phép. Nhân viên dịch vụ khách hàng không tự gỡ một hạn chế do cơ quan có thẩm quyền hoặc bộ phận tuân thủ ban hành.

### 17.4. Hạn chế một phần

Nếu quyết định mới chỉ gỡ một chức năng, hệ thống phải giữ các hạn chế còn lại. Ví dụ mở lại Mobile Banking nhưng vẫn duy trì hạn chế chuyển tiền ra. Thông báo cho khách phải phản ánh đúng phạm vi được mở.

## 18. Từ chối, hủy, đảo và hoàn trả sau biện pháp kiểm soát

| Sự kiện | Khi nào dùng | Tác động |
|---|---|---|
| Block/Decline | Lệnh chưa được chấp nhận tiếp tục | Không ghi Nợ mới; hold có thể cần giải phóng riêng |
| Cancel | Chỉ thị được hủy hợp lệ trước khi không thể hủy | Dừng xử lý; không tự đảo bút toán đã ghi |
| Release Hold | Không còn căn cứ giữ khoản tiền | Tăng số dư khả dụng |
| Capture/Posting | Giao dịch hoàn tất theo quy tắc | Chuyển hold thành ghi Nợ hoặc ghi sổ số tiền cuối |
| Reversal | Đảo tác động giao dịch gốc | Bút toán đối ứng có tham chiếu |
| Return | Khoản thanh toán bị trả lại từ ngân hàng/mạng | Tiền quay về theo luồng return |
| Refund | Bên bán/đơn vị chấp nhận hoàn tiền | Giao dịch ghi Có mới liên kết giao dịch mua |

Chặn một giao dịch sau khi tiền đã ghi Nợ không thể chỉ đổi trạng thái thành Blocked để làm mất bút toán. Cần tra cứu trạng thái thanh toán và thực hiện reversal/return/refund nếu có căn cứ.

## 19. Phân biệt retry cùng lệnh và hai lệnh hợp lệ cùng trừ tiền

### 19.1. Retry cùng chỉ thị

Khách E tạo lệnh chuyển 7.000.000 VND, mã yêu cầu FR-501. Hệ thống đã chặn lệnh do cần xác minh nhưng kênh bị timeout trước khi nhận kết quả. Kênh gửi lại cùng mã FR-501.

Đây là retry của cùng một chỉ thị:

- Tra cứu FR-501.
- Trả trạng thái Blocked/Pending Review hiện tại.
- Không tạo một lệnh mới.
- Không tạo thêm hold.
- Không ghi Nợ lần hai.
- Không gửi lệnh thanh toán lần hai.

Nếu lệnh gốc đã bị từ chối, retry cùng mã phải trả trạng thái từ chối của lệnh gốc. Nếu khách muốn gửi một chỉ thị mới sau khi xác minh, đó là giao dịch mới và phải qua kiểm tra/ủy quyền tương ứng.

### 19.2. Hai lệnh độc lập

Khách E chủ động tạo:

- FR-502: chuyển 7.000.000 VND cho nhà cung cấp A.
- FR-503: chuyển 7.000.000 VND cho nhà cung cấp B.

Hai lệnh có chỉ thị riêng và xác thực riêng. Nếu cả hai đáp ứng điều kiện, ngân hàng xử lý như hai giao dịch độc lập. Nếu cả hai được ghi Nợ, tổng biến động là 14 triệu VND. Việc cùng khách, cùng số tiền hoặc gần thời điểm không tự chứng minh gian lận hay giao dịch trùng.

### 19.3. Hai lệnh cùng người thụ hưởng

Nếu hai lệnh có cùng người thụ hưởng, cần kiểm tra khách có hai nghĩa vụ thanh toán riêng hay không. Hóa đơn định kỳ, trả góp hoặc thanh toán chia đợt có thể tạo các lệnh hợp lệ. Nếu dữ liệu cho thấy cùng một chỉ thị bị gửi lại, phải ngăn hiệu ứng tài chính trùng.

### 19.4. Bảng phân biệt

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Ý định khách hàng | Một chỉ thị | Hai chỉ thị |
| Mã yêu cầu | Cùng mã gốc hoặc liên kết cùng chỉ thị | Mã riêng |
| Xác thực | Một lần xác nhận gốc | Xác thực riêng |
| Hồ sơ | Một giao dịch | Hai giao dịch |
| Biện pháp chặn | Trả trạng thái gốc | Đánh giá từng lệnh và rủi ro tổng thể |
| Hold | Không tạo thêm | Có thể có hold riêng cho từng lệnh nếu sản phẩm quy định |
| Bút toán | Một hiệu ứng tài chính tối đa | Hai hiệu ứng nếu cả hai hợp lệ |

Không phân loại chỉ dựa vào số tiền, tài khoản hoặc thời điểm. Cần đối chiếu mã chỉ thị, tham chiếu kênh, xác thực, người thụ hưởng, mục đích và bút toán thực tế.

## 20. Giao dịch chưa rõ kết quả

### 20.1. Timeout sau khi chặn

Nếu kênh không nhận được phản hồi:

- Tra cứu mã lệnh gốc.
- Kiểm tra trạng thái chặn đã được ghi nhận chưa.
- Kiểm tra có hold hoặc bút toán Nợ trước đó không.
- Không tạo lệnh mới với mã khác chỉ để thử lại.
- Trả trạng thái mới nhất và thời điểm cập nhật.

### 20.2. Timeout khi tạo hold

Nếu yêu cầu tạo hold bị timeout:

- Tra cứu mã hold và giao dịch gốc.
- Kiểm tra số dư khả dụng và sổ sự kiện hold.
- Nếu hold đã tạo, trả trạng thái gốc.
- Nếu chưa tạo, thực hiện lại cùng yêu cầu theo kiểm soát.
- Không tạo hai khoản giữ cho một chỉ thị.

### 20.3. Timeout khi gỡ hold

Không hiển thị đã giải phóng nếu sự kiện release chưa được ghi nhận. Tra cứu mã hold, số tiền còn giữ và trạng thái sổ cái/khả dụng. Nếu release đã thực hiện nhưng thông báo thất bại, gửi lại thông báo theo sự kiện gốc.

### 20.4. Hạn chế tài khoản chưa đồng bộ

Nếu một hệ thống hiển thị Active nhưng kênh khác vẫn cho phép giao dịch:

- Xác định quyết định hạn chế và thời điểm hiệu lực.
- Kiểm tra phạm vi sản phẩm/kênh.
- Dừng giao dịch mới thuộc phạm vi bị hạn chế.
- Tra cứu các lệnh đã được chấp nhận trước thời điểm hiệu lực.
- Đối chiếu bút toán và thông báo.
- Ghi nhận sự cố đồng bộ và người xử lý.

Không tự giả định hạn chế đã áp dụng toàn hệ thống chỉ vì màn hình quản trị đã lưu quyết định.

### 20.5. Giao dịch đã ghi Nợ trước khi hạn chế có hiệu lực

Nếu lệnh đã ghi Nợ trước thời điểm hạn chế có hiệu lực, việc dừng/đảo phụ thuộc trạng thái thanh toán và căn cứ quyết định. Không tự động đảo giao dịch hợp lệ đã hoàn tất chỉ vì tài khoản bị hạn chế sau đó.

## 21. Tác động đến số dư, hạn mức và bút toán

### 21.1. Chặn lệnh trước ghi sổ

Không có bút toán giao dịch chính. Số dư sổ cái và khả dụng không đổi, trừ hold hoặc phí hợp lệ đã phát sinh độc lập.

### 21.2. Giữ tiền

Không làm giảm số dư sổ cái nếu chỉ là reservation. Số dư khả dụng giảm theo số tiền giữ. Khi capture, số tiền hold được chuyển thành ghi Nợ; phần dư được giải phóng.

### 21.3. Hạn chế tài khoản

Không tự tạo bút toán. Quyền sử dụng tài khoản bị giới hạn theo phạm vi; số dư sổ cái vẫn được theo dõi. Số dư khả dụng được tính theo quy tắc phong tỏa/giữ/hạn mức của sản phẩm.

### 21.4. Bút toán minh họa cho hold

Nếu hệ thống dùng tài khoản theo dõi ngoại bảng/ghi nhớ cho khoản giữ, cách ghi nhận tùy sơ đồ kế toán. Không được mặc định mọi hold đều tạo bút toán Nợ/Có sổ cái. Hệ thống phải có sự kiện giữ riêng để tính available balance và đối soát.

### 21.5. Bút toán ghi Nợ sau hold

Ví dụ hold 8.000.000 VND, giao dịch cuối 7.500.000 VND:

~~~text
Nợ  Tiền gửi khách hàng                  7.500.000
Có  Phải trả thanh toán/đơn vị chấp nhận  7.500.000
~~~

Đồng thời giải phóng 500.000 VND phần hold dư và đóng khoản giữ 8 triệu. Tên tài khoản cụ thể tùy sơ đồ kế toán và luồng thanh toán.

### 21.6. Phong tỏa một phần theo căn cứ

Nếu tài khoản có 50 triệu và quyết định phong tỏa 20 triệu:

- Số dư sổ cái vẫn 50 triệu.
- Số tiền bị phong tỏa 20 triệu không khả dụng.
- Số dư khả dụng tối đa còn 30 triệu trước khi tính các khoản giữ/phong tỏa khác.
- Không ghi giảm 20 triệu vào dư nợ hoặc chi phí.

### 21.7. Hạn mức tín dụng

Nếu hạn chế liên quan đến khoản vay/hạn mức:

- Có thể tạm dừng giải ngân mới.
- Cam kết chưa giải ngân tiếp tục được theo dõi.
- Dư nợ đã giải ngân không tự giảm.
- Hạn mức khả dụng có thể bị khóa hoặc đánh dấu không thể sử dụng theo quyết định.
- Việc khôi phục hạn mức cần phê duyệt và điều kiện hợp đồng.

Không nhầm hạn mức tín dụng bị tạm dừng với tiền gửi khách hàng bị phong tỏa.

## 22. Thông báo khách hàng và bảo mật

### 22.1. Nội dung cần thông báo

Tùy trường hợp, thông báo có thể nêu:

- Giao dịch bị chặn/chờ kiểm tra/từ chối.
- Khoản tiền đang giữ, số tiền và thời điểm dự kiến rà soát.
- Phạm vi chức năng tài khoản đang bị hạn chế.
- Mã tham chiếu và kênh tra cứu.
- Cách liên hệ hoặc cung cấp chứng từ bổ sung.
- Kết quả gỡ, giải phóng hoặc hoàn trả.

### 22.2. Không tiết lộ thông tin nhạy cảm

Không nhất thiết cung cấp quy tắc phát hiện gian lận, tín hiệu nội bộ, ngưỡng cảnh báo, danh sách kiểm soát hoặc chi tiết điều tra. Với yêu cầu pháp lý, ngân hàng phải tuân thủ giới hạn tiết lộ thông tin.

### 22.3. Thông báo không được vượt trạng thái thực tế

- Blocked không đồng nghĩa tiền đã hoàn.
- Hold Active không đồng nghĩa đã ghi Nợ.
- Restriction Active không đồng nghĩa số dư sổ cái bằng 0.
- Lifted không đồng nghĩa lệnh cũ tự động được thực thi.
- Released không đồng nghĩa giao dịch gốc đã được thanh toán.

### 22.4. Ví dụ thông báo

**Chặn lệnh:** “Yêu cầu chuyển tiền mã TX-701 chưa được thực hiện và đang được ngân hàng kiểm tra. Vui lòng tra cứu trạng thái trước khi gửi lại.”

**Giữ tiền:** “Khoản 6.000.000 VND đang được giữ cho giao dịch thẻ mã CD-702. Khoản giữ làm giảm số dư khả dụng; số tiền ghi Nợ cuối cùng sẽ được xác định theo kết quả quyết toán.”

**Hạn chế tài khoản:** “Một số chức năng giao dịch trên tài khoản của quý khách hiện đang bị hạn chế. Vui lòng liên hệ ngân hàng qua kênh chính thức để được hướng dẫn.” Nội dung cụ thể phải phù hợp căn cứ và giới hạn tiết lộ.

**Giải phóng hold:** “Khoản giữ 6.000.000 VND của giao dịch CD-702 đã được giải phóng. Số dư khả dụng được cập nhật theo thời điểm hạch toán.”

## 23. Ngoại lệ thường gặp

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Chặn lệnh nhưng vẫn ghi Nợ | Trạng thái và sổ cái mâu thuẫn | Tra cứu thời điểm chặn/posting, xử lý reversal/return nếu có căn cứ |
| Chặn lệnh nhưng hold còn tồn tại | Khách vẫn thiếu khả dụng | Xem xét và giải phóng hold riêng |
| Hold đã capture nhưng chưa giải phóng phần dư | Giảm khả dụng hai lần | Đối chiếu capture và release |
| Hold hết hạn nhưng chưa release | Tiền bị giữ quá lâu | Hàng đợi xử lý hết hạn, đối soát |
| Restriction chỉ khóa một kênh nhưng kênh khác vẫn giao dịch | Vượt phạm vi quyết định | Đồng bộ phạm vi và kiểm tra lệnh phát sinh |
| Khóa kênh bị hiểu là phong tỏa tài khoản | Hạn chế quá mức | Chuẩn hóa tên và phạm vi trạng thái |
| Quyết định phong tỏa một phần nhưng khóa toàn bộ | Ảnh hưởng sai quyền khách hàng | Áp dụng đúng số tiền/phạm vi |
| Quyết định toàn bộ nhưng chỉ tạo hold nhỏ | Không thực hiện đủ yêu cầu | Xác minh căn cứ và triển khai đúng phạm vi |
| Giao dịch đã ghi Nợ trước hạn chế | Đảo sai giao dịch hợp lệ | Kiểm tra mốc hiệu lực và trạng thái thanh toán |
| Giao dịch clearing chưa rõ | Gửi lại gây thanh toán trùng | Tra cứu mã gốc và đối tác |
| Khách gửi lại lệnh bị chặn | Tạo nhiều hồ sơ cùng chỉ thị | Nhận diện retry, trả trạng thái gốc |
| Hai lệnh độc lập cùng số tiền | Gộp nhầm hoặc chặn sai | Kiểm tra chỉ thị/xác thực riêng |
| Người không có quyền gỡ restriction | Mất hiệu lực kiểm soát | Kiểm tra thẩm quyền và audit |
| Hold không có ngày rà soát | Giữ tiền vô thời hạn | Bắt buộc thời hạn/điều kiện rà soát |
| Cảnh báo sai | Khách bị ảnh hưởng không cần thiết | Quy trình rà soát và khôi phục |
| Khách bị chiếm quyền nhưng chỉ chặn một giao dịch | Rủi ro tiếp diễn qua kênh khác | Đánh giá khóa kênh/tài khoản theo căn cứ |
| Thông báo nói đã hoàn nhưng chưa ghi Có | Khách hiểu sai số dư | Chỉ thông báo sau sự kiện release/return/refund |
| Tài khoản nhận tiền đang bị hạn chế ghi Có | Tiền treo hoặc trả sai | Xử lý theo quy tắc tài khoản nhận và clearing |
| Hạn mức bị khóa nhưng vẫn cho giải ngân | Vượt quyết định tín dụng | Kiểm tra hạn mức trước thực thi |
| Biện pháp hết hạn nhưng hệ thống chưa gỡ | Hạn chế kéo dài ngoài căn cứ | Job/đối soát hết hạn và xử lý có kiểm soát |

## 24. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều giao dịch trên cùng tài khoản có thể đồng thời bị đánh giá rủi ro, giữ tiền hoặc hạn chế. Mục tiêu là áp dụng đúng phạm vi và không tạo số dư sai khi các sự kiện đến không theo thứ tự.

### 24.1. Chỉ số vận hành

Theo dõi riêng:

- Thời gian từ tiếp nhận đến quyết định block.
- Thời gian từ yêu cầu đến khi hold có hiệu lực.
- Thời gian đồng bộ restriction đến các kênh.
- Thời gian giải phóng hold sau khi đủ điều kiện.
- Thời gian xử lý yêu cầu gỡ hạn chế.
- Thời gian tra cứu giao dịch đang clearing.
- Tuổi hàng đợi hồ sơ chờ xác minh.

Theo dõi p50, p95, p99, tỷ lệ timeout, tỷ lệ chặn nhầm, tỷ lệ hold quá hạn, tỷ lệ restriction không đồng bộ và tỷ lệ chênh lệch số dư. SLA cụ thể do ngân hàng quy định; ví dụ p95 đồng bộ khóa một kênh nội bộ dưới 5 giây là mục tiêu minh họa, không phải chuẩn chung.

### 24.2. Không dùng dữ liệu số dư cũ

Khi nhiều lệnh đồng thời:

- Mỗi lệnh kiểm tra số dư khả dụng mới nhất.
- Hold phải được tính vào available balance ngay khi có hiệu lực.
- Giao dịch đã block không được tiếp tục ghi Nợ ngoài quyết định.
- Giao dịch độc lập vẫn được xét riêng nhưng phải kiểm soát tổng khả dụng.
- Restriction có hiệu lực phải được kiểm tra trước khi chấp nhận lệnh ở mọi kênh thuộc phạm vi.

### 24.3. Sự kiện đến không theo thứ tự

Ví dụ authorization, clearing, reversal và callback có thể đến chậm hoặc đảo thứ tự. Ngân hàng phải đối chiếu mã sự kiện, thời điểm nghiệp vụ và trạng thái gốc để không:

- Giải phóng hold trước khi biết giao dịch đã capture.
- Ghi Nợ sau khi đã nhận reversal hợp lệ.
- Ghi Có hoàn tiền hai lần do callback lặp.
- Mở restriction cũ khi vẫn còn quyết định hạn chế mới hơn.

### 24.4. Đồng thời giữa block và posting

Nếu lệnh thanh toán đã được gửi đi trong lúc quyết định block được ban hành:

- Xác định thời điểm hiệu lực của quyết định.
- Xác định lệnh đã được đối tác chấp nhận/settle chưa.
- Nếu chưa thể dừng, chuyển sang tra soát/return theo quy tắc.
- Không ghi trạng thái Blocked như thể bút toán đã không xảy ra.
- Ghi nhận kết quả cuối và thông báo đúng thực tế.

### 24.5. Một nguồn trạng thái hiệu lực

Với mỗi tài khoản và loại hạn chế, hệ thống phải xác định trạng thái hiệu lực mới nhất theo quyết định hợp lệ. Các kênh cần áp dụng cùng phạm vi và thời điểm. Khi đồng bộ chậm, giao dịch thuộc phạm vi bị hạn chế phải được xử lý theo cơ chế an toàn đã phê duyệt và tạo cảnh báo vận hành.

## 25. Đối soát cuối ngày

### 25.1. Đối soát lệnh bị chặn

- Mã chỉ thị và mã giao dịch.
- Thời điểm tiếp nhận và chặn.
- Trạng thái xác thực/phê duyệt.
- Trạng thái hold.
- Trạng thái ghi Nợ/Có.
- Trạng thái clearing/settlement.
- Lý do, người/quy trình quyết định.
- Thông báo đã gửi.

### 25.2. Đối soát hold

- Mã hold và giao dịch gốc.
- Số tiền ban đầu, số tiền đã capture và số tiền còn giữ.
- Thời điểm tạo, hết hạn và gia hạn.
- Các sự kiện partial release/full release.
- Số dư khả dụng trước/sau.
- Bút toán capture/hoàn trả nếu có.
- Hold quá hạn hoặc không có giao dịch gốc.

### 25.3. Đối soát hạn chế tài khoản

- Mã quyết định và căn cứ.
- Đối tượng, tài khoản và chức năng bị hạn chế.
- Thời điểm hiệu lực và hết hạn.
- Người lập, kiểm soát, phê duyệt.
- Các kênh đã nhận trạng thái.
- Giao dịch bị từ chối/chờ trong thời gian hạn chế.
- Quyết định sửa đổi/gỡ và phạm vi được mở lại.

### 25.4. Đối soát sổ cái và số dư

- Số dư sổ cái.
- Số dư khả dụng.
- Tổng hold còn hiệu lực.
- Tổng tiền phong tỏa theo phạm vi.
- Giao dịch ghi Nợ/Có.
- Bút toán đảo/return/refund.
- Hạn mức tín dụng bị tạm dừng/khôi phục.
- Khoản chờ clearing và tài khoản treo.

### 25.5. Ngoại lệ cần xử lý

- Lệnh đã chặn nhưng vẫn ghi Nợ.
- Hold đã release nhưng available balance chưa tăng.
- Hold đã capture nhưng vẫn còn giữ toàn bộ.
- Restriction active trên một kênh nhưng không có ở kênh khác.
- Restriction đã hết hạn nhưng vẫn chặn giao dịch.
- Giao dịch gửi lại tạo thêm hold hoặc bút toán.
- Hai lệnh độc lập bị gộp thành một.
- Giao dịch đã ghi Nợ nhưng không có kết quả clearing.
- Return/refund không liên kết giao dịch gốc.
- Quyết định hạn chế thiếu căn cứ hoặc người phê duyệt.

Mỗi ngoại lệ phải có mã tài khoản/giao dịch/hold, số tiền, đồng tiền, thời điểm, đơn vị phụ trách, nguyên nhân và thời hạn xử lý. Không điều chỉnh số dư bằng tay để làm khớp báo cáo; mọi điều chỉnh phải có bút toán và căn cứ.

## 26. Mẫu bảng quản lý biện pháp kiểm soát

| Trường | Nội dung |
|---|---|
| Case/Alert ID | Mã vụ việc/cảnh báo |
| Customer/CIF | Khách hàng |
| Account/Card ID | Tài khoản/thẻ liên quan |
| Transaction ID | Mã giao dịch |
| Request ID | Mã chỉ thị từ kênh |
| Control Type | Block/Hold/Account Restriction |
| Control Scope | Giao dịch, số tiền, tài khoản, kênh hoặc chức năng |
| Amount/Currency | Số tiền và đồng tiền nếu có |
| Reason/Basis | Lý do và căn cứ |
| Effective At | Thời điểm hiệu lực |
| Expiry/Review At | Hết hạn/thời điểm rà soát |
| Maker/Checker/Approver | Người lập/kiểm soát/quyết định |
| Decision Reference | Mã quyết định |
| Hold Reference | Mã khoản giữ |
| Ledger Balance | Số dư sổ cái |
| Available Balance | Số dư khả dụng |
| Posting Reference | Mã bút toán |
| Clearing Status | Trạng thái thanh toán |
| Release/Lift Reference | Mã giải phóng/gỡ hạn chế |
| Customer Notice | Nội dung và trạng thái thông báo |
| Reconciliation Status | Trạng thái đối soát |
| Case Owner | Người phụ trách xử lý |

Một vụ việc có thể có nhiều biện pháp theo thời gian. Mỗi lần thay đổi phải là một sự kiện riêng; không ghi đè quyết định cũ hoặc xóa lịch sử hold.

## 27. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra khả năng phân biệt và vận hành ba biện pháp kiểm soát. Căn cứ và thẩm quyền thực tế phải theo quy định, hợp đồng và chính sách ngân hàng.

### 27.1. Phân loại đúng biện pháp

1. **Chặn lệnh:** Chặn đúng chỉ thị/giao dịch cụ thể và lưu mã tham chiếu.
2. **Giữ tiền:** Ghi rõ số tiền, đồng tiền, tài khoản và thời hạn hold.
3. **Hạn chế tài khoản:** Ghi rõ tài khoản/kênh/chức năng bị hạn chế.
4. **Không đánh đồng:** Block không tự động được hiểu là account restriction.
5. **Không đánh đồng hold:** Hold không bị hiểu là ghi Nợ sổ cái.
6. **Phong tỏa:** Xác định rõ phong tỏa một phần hay toàn bộ.
7. **Phạm vi:** Biện pháp đúng đối tượng và đúng phạm vi quyết định.
8. **Căn cứ:** Mỗi biện pháp có lý do, nguồn kích hoạt và thẩm quyền.

### 27.2. Số dư và hiệu lực

9. **Block trước ghi sổ:** Không phát sinh bút toán Nợ giao dịch chính.
10. **Hold:** Số dư khả dụng giảm đúng số tiền giữ.
11. **Capture:** Hold chuyển thành ghi Nợ và giải phóng phần dư.
12. **Release:** Chỉ thông báo giải phóng sau khi sự kiện release được ghi nhận.
13. **Restriction:** Không tự tạo bút toán giảm số dư sổ cái.
14. **Restriction ghi Nợ:** Ngăn đúng giao dịch ghi Nợ thuộc phạm vi.
15. **Ghi Có:** Xử lý tiền đến theo đúng phạm vi cho phép.
16. **Hạn mức:** Phân biệt hạn mức tín dụng với số dư tiền gửi bị phong tỏa.

### 27.3. Thẩm quyền và trạng thái

17. **Người áp dụng:** Có quyền theo loại biện pháp và phạm vi.
18. **Người gỡ:** Có quyền tương ứng; không tự gỡ trái quyết định.
19. **Thời hạn:** Hold/restriction có thời điểm rà soát/hết hạn phù hợp.
20. **Gia hạn:** Có căn cứ, người duyệt và dấu vết.
21. **Một phần:** Gỡ một phần không làm mất các hạn chế còn hiệu lực.
22. **Hồ sơ:** Lưu cảnh báo, quyết định, bằng chứng và người phụ trách.
23. **Thông báo:** Nội dung không vượt quá trạng thái thực tế hoặc giới hạn tiết lộ.
24. **Khiếu nại:** Có quy trình rà soát và phản hồi khách hàng.

### 27.4. Retry và giao dịch chưa rõ

25. **Retry cùng lệnh:** Trả trạng thái gốc, không tạo block/hold/bút toán trùng.
26. **Hai lệnh hợp lệ:** Xử lý riêng nếu có hai chỉ thị/xác thực độc lập.
27. **Hai mã cùng ý định:** Tra cứu tham chiếu gốc trước khi tạo hiệu ứng mới.
28. **Timeout block:** Tra cứu trạng thái lệnh trước khi gửi lại.
29. **Timeout hold:** Không tạo hai khoản giữ cho cùng một chỉ thị.
30. **Timeout release:** Không báo đã giải phóng khi chưa có sự kiện xác nhận.
31. **Đã ghi Nợ:** Không chỉ đổi trạng thái thành Blocked để bỏ qua bút toán.
32. **Clearing:** Tra cứu đối tác/mạng trước khi kết luận thành công hoặc thất bại.

### 27.5. Tải cao và đối soát

33. **Đồng thời:** Hold và giao dịch mới dùng số dư khả dụng cập nhật.
34. **Đồng bộ:** Restriction được áp dụng đúng phạm vi trên mọi kênh.
35. **Độ trễ:** Có p50, p95, p99 cho block, hold, restriction, release và tra soát.
36. **Không trừ hai lần:** Capture và release không làm giảm khả dụng lặp.
37. **Sự kiện đến muộn:** Reversal/clearing/return được đối chiếu theo mã và thời điểm.
38. **Đối soát:** Lệnh, hold, restriction, sổ cái và clearing khớp.
39. **Ngoại lệ:** Có hàng đợi cho hold quá hạn, restriction lệch kênh và kết quả chưa rõ.
40. **Dấu vết:** Lưu đầy đủ quyết định, hiệu lực, người thực hiện, bút toán và thông báo.

## 28. Nguyên tắc vận hành xuyên suốt

Chặn lệnh ngăn một chỉ thị cụ thể tiếp tục được xử lý. Giữ tiền dành riêng một khoản và làm giảm số dư khả dụng, nhưng chưa nhất thiết làm giảm số dư sổ cái. Hạn chế tài khoản giới hạn một hoặc nhiều chức năng theo phạm vi quyết định; bản thân trạng thái hạn chế không phải bút toán. Phong tỏa tiền là một dạng kiểm soát số dư cần xác định rõ số tiền, căn cứ và thẩm quyền.

Trước khi áp dụng biện pháp, ngân hàng phải xác định giao dịch đã ở bước nào, có hold hay bút toán chưa, phạm vi nào được phép ngăn và ai có quyền quyết định. Khi giao dịch đã ghi Nợ hoặc đã vào clearing, không thể chỉ đổi trạng thái thành Blocked để xóa hiệu ứng tài chính; phải tra cứu và xử lý reversal/return theo quy tắc. Khi gỡ hold hoặc hạn chế, chỉ cập nhật số dư và quyền sau khi sự kiện giải phóng/gỡ có hiệu lực.

Retry cùng một chỉ thị chỉ trả trạng thái gốc, không tạo thêm hold hoặc bút toán. Hai chỉ thị độc lập có xác thực riêng có thể cùng làm giảm một tài khoản nếu mỗi lệnh đáp ứng số dư, hạn mức và kiểm soát. Trong tải cao, các kênh phải dùng trạng thái hạn chế và số dư khả dụng nhất quán; đối soát cuối ngày phải nối được cảnh báo, quyết định, lệnh, khoản giữ, bút toán, clearing và thông báo khách hàng. Mọi trạng thái chưa rõ cần có mã tra cứu, người phụ trách và thời hạn xử lý.
