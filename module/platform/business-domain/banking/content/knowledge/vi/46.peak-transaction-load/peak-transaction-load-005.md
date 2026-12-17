# Hai lệnh hợp lệ cạnh tranh phần tiền khả dụng cuối cùng

Khi hai lệnh chuyển tiền độc lập cùng được gửi trên một tài khoản trong thời gian rất ngắn, mỗi lệnh có thể đều đúng thông tin, đúng quyền phê duyệt và nằm trong hạn mức giao dịch riêng. Tuy nhiên, nếu tổng số tiền cần chi vượt phần tiền khả dụng còn lại, ngân hàng không thể chấp nhận cả hai chỉ vì từng lệnh đã vượt qua bước kiểm tra riêng lẻ. Quyết định cuối cùng phải dựa trên số dư và khoản giữ đã được cập nhật tại thời điểm ngân hàng cam kết tiền cho lệnh.

Ví dụ, tài khoản A có 100 triệu VND khả dụng. Lệnh T1 yêu cầu chuyển 70 triệu và lệnh T2 yêu cầu chuyển 50 triệu. Nếu hai luồng cùng đọc số dư 100 triệu trước khi luồng nào giữ tiền, cả hai có thể cùng thấy đủ tiền; tổng cam kết 120 triệu sẽ vượt 100 triệu. Ngân hàng phải có một quy tắc xử lý cạnh tranh dùng chung cho mọi kênh: một lệnh được giữ tiền trước theo thứ tự/ưu tiên đã quy định, lệnh còn lại phải được từ chối, chờ hoặc xử lý theo chính sách sản phẩm. Không được tạo hai lần ghi nợ vượt số dư và cũng không được gộp hai chỉ thị độc lập thành một.

Nội dung này tập trung vào nghiệp vụ ngân hàng: tiền khả dụng, khoản giữ, hạn mức, quyền phê duyệt, thứ tự cam kết tiền, bút toán, trạng thái giao dịch và đối soát. Mỗi quyết định phải giải thích được tài khoản nào bị ảnh hưởng, bao nhiêu tiền được giữ/ghi nợ, lệnh nào tiếp tục và lệnh nào không thể thực hiện.

## 1. Phân biệt lệnh hợp lệ với lệnh có đủ tiền để thực hiện

Một lệnh có thể hợp lệ về mặt chỉ thị nhưng chưa chắc có thể được thực hiện cùng lúc với lệnh khác.

| Điều kiện | Ý nghĩa | Ví dụ |
|---|---|---|
| Hợp lệ về chỉ thị | Có mã lệnh, tài khoản, người nhận, số tiền, đồng tiền và nội dung được chấp nhận. | T1 chuyển 70 triệu từ A đến B. |
| Hợp lệ về quyền | Người lập/khách hàng có quyền sử dụng tài khoản và loại giao dịch. | Người lập được phép tạo lệnh; người duyệt đúng vai trò. |
| Hợp lệ về hạn mức | Số tiền nằm trong hạn mức từng giao dịch và hạn mức theo ngày/kỳ. | Mỗi lệnh đều dưới hạn mức 100 triệu. |
| Đủ điều kiện thực hiện | Tài khoản hoạt động, không bị chặn, đủ tiền khả dụng/hạn mức thấu chi và các điều kiện thanh toán. | A có 100 triệu khả dụng tại thời điểm cam kết. |
| Được cam kết tiền | Ngân hàng đã giữ/đặt trước số tiền cho lệnh theo chính sách. | T1 đã reserve 70 triệu; số dư khả dụng còn 30 triệu. |
| Đã ghi sổ | Bút toán ghi nợ/ghi có đã phát sinh. | T1 đã ghi nợ A 70 triệu. |

Hai lệnh T1 và T2 có thể đều hợp lệ về chỉ thị, quyền và hạn mức riêng. Nhưng nếu T1 đã giữ 70 triệu thì T2 chỉ còn 30 triệu khả dụng; T2 không đủ điều kiện thực hiện toàn phần 50 triệu nếu không có thấu chi hoặc nguồn tiền hợp lệ khác. Việc một lệnh bị từ chối vì thiếu tiền không đồng nghĩa lệnh đó được tạo sai hoặc khách hàng không có quyền lập lệnh.

## 2. Các khái niệm số dư phải dùng thống nhất

Trước khi xử lý cạnh tranh, phải phân biệt số dư sổ cái với số dư khả dụng và các khoản tiền đang bị giữ.

| Khái niệm | Ý nghĩa |
|---|---|
| Số dư sổ cái (ledger balance) | Tổng số tiền đã ghi sổ vào tài khoản tại thời điểm chốt. |
| Số dư khả dụng (available balance) | Phần tiền khách hàng có thể sử dụng sau khi tính khoản giữ, phong tỏa, reservation và thấu chi được phép. |
| Khoản giữ (hold) | Số tiền tạm thời bị hạn chế sử dụng; thường chưa làm thay đổi số dư sổ cái. |
| Reservation | Khoản tiền được dành riêng cho một lệnh đang chờ bước tiếp theo. |
| Ghi nợ chờ (pending debit) | Lệnh đã được tiếp nhận/đang xử lý và có thể đã reserve, nhưng chưa có bút toán ghi nợ cuối cùng. |
| Hạn mức thấu chi khả dụng | Phần hạn mức được cấp còn có thể dùng, sau khi trừ phần đã sử dụng/đặt giữ. |
| Hạn mức giao dịch | Giới hạn số tiền mỗi lệnh hoặc tổng giao dịch theo ngày/kỳ. |

Với tài khoản tiền gửi, công thức minh họa:

\[
Available = Ledger - Holds - Blocks - Reserved\ Debits + Available\ Overdraft
\]

Chỉ trừ khoản giữ/reservation nếu khoản đó chưa được tính trong số dư khả dụng do hệ thống cung cấp. Không trừ cùng một khoản hai lần. Hạn mức giao dịch và số dư khả dụng là hai điều kiện khác nhau: một lệnh có thể dưới hạn mức nhưng vẫn thiếu tiền.

## 3. Tình huống cạnh tranh hai lệnh độc lập

Giả định:

- Tài khoản nguồn A có số dư sổ cái 100.000.000 VND.
- Không có khoản giữ, phong tỏa, thấu chi hoặc giao dịch chờ nào khác.
- T1 là chỉ thị riêng chuyển 70.000.000 VND cho B.
- T2 là chỉ thị riêng chuyển 50.000.000 VND cho C.
- Hai lệnh có đủ xác thực, quyền và phê duyệt; mỗi lệnh nằm trong hạn mức từng giao dịch.
- Cả hai được gửi gần như đồng thời từ hai kênh khác nhau.

Tổng số tiền yêu cầu là:

\[
70.000.000 + 50.000.000 = 120.000.000\ VND
\]

Tổng này lớn hơn 100 triệu khả dụng. Không thể cam kết cả hai lệnh toàn phần nếu không có nguồn thấu chi hoặc khoản tiền khác được phép sử dụng.

| Thời điểm | T1 | T2 | Số dư khả dụng A |
|---|---|---|---:|
| Ban đầu | Chưa reserve | Chưa reserve | 100.000.000 |
| Sau khi một lệnh reserve trước | Reserve 70 triệu nếu T1 thắng | Chờ kiểm tra lại | 30.000.000 |
| Kiểm tra T2 sau đó | Đã giữ 70 triệu | Yêu cầu 50 triệu, chỉ còn 30 triệu | 30.000.000 |
| Kết quả nếu không có thấu chi | Tiếp tục theo quy trình | Từ chối/để chờ theo chính sách | Không âm |

Nếu T2 được xử lý trước, kết quả có thể đảo ngược: T2 giữ 50 triệu, T1 chỉ còn 50 triệu khả dụng nên không thể chuyển 70 triệu toàn phần. Quy tắc thứ tự/ưu tiên phải được công bố và áp dụng nhất quán, tránh để kết quả phụ thuộc ngẫu nhiên vào kênh hoặc dữ liệu cũ.

## 4. Bất biến nghiệp vụ khi nhiều lệnh cùng cạnh tranh

Ngân hàng cần bảo đảm các quy tắc sau cho mọi giao dịch ghi nợ trên cùng một tài khoản:

1. Tổng các khoản đã reserve và các khoản ghi nợ mới được cam kết không vượt số dư khả dụng cộng phần thấu chi còn được phép.
2. Mỗi lệnh chỉ có tối đa một reservation đang hiệu lực cho cùng phiên bản và cùng ý định nghiệp vụ.
3. Khi reservation được chuyển thành bút toán ghi nợ, không tiếp tục trừ reservation đó lần thứ hai.
4. Khi lệnh thất bại hoặc bị hủy hợp lệ trước ghi sổ, reservation được giải phóng đúng một lần.
5. Khi trạng thái chưa rõ, không giải phóng tiền chỉ vì hết thời gian chờ phản hồi; phải tra cứu kết quả lệnh gốc.
6. Hai chỉ thị độc lập có mã và bằng chứng riêng phải được đánh giá riêng, kể cả khi cùng tài khoản nguồn, người nhận và số tiền.
7. Retry cùng một chỉ thị không được tạo reservation, ghi nợ, phí hoặc tiêu thụ hạn mức lần thứ hai.
8. Tất cả kênh ghi nợ cùng dùng một quy tắc số dư và reservation cho cùng tài khoản/đồng tiền.

Không chấp nhận kết quả mà tổng reservation cộng ghi nợ vượt nguồn tiền được phép, dù từng yêu cầu đã qua kiểm tra riêng ở một thời điểm trước đó.

## 5. Trình tự kiểm tra trước khi cam kết tiền

Mỗi lệnh cần được kiểm tra theo một trình tự nhất quán. Việc kiểm tra phải diễn ra trên trạng thái mới nhất có thể cam kết, không dựa vào snapshot đã cũ.

1. Xác định lệnh gốc và kiểm tra có phải retry của một yêu cầu đã tồn tại không.
2. Kiểm tra tài khoản nguồn, đồng tiền, trạng thái hoạt động, hạn chế ghi nợ và quyền của chủ tài khoản/người được ủy quyền.
3. Kiểm tra chỉ thị, người thụ hưởng, mục đích, loại giao dịch và các bước xác thực cần thiết.
4. Kiểm tra hạn mức từng giao dịch, tổng hạn mức ngày/kỳ và hạn mức theo kênh.
5. Tính số tiền cần cam kết, gồm phí và phần dự phòng FX nếu chính sách yêu cầu.
6. Lấy số dư khả dụng đã phản ánh các reservation/hold khác và các giao dịch ghi nợ được chấp nhận trước đó.
7. Cam kết tiền cho lệnh theo quy tắc ưu tiên và kiểm soát cạnh tranh của tài khoản.
8. Nếu cam kết thành công, gắn reservation với mã lệnh và phiên bản lệnh; tiếp tục phê duyệt/thực hiện theo quy trình.
9. Nếu không đủ tiền, trả kết quả thiếu số dư hoặc đưa vào hàng chờ nếu sản phẩm cho phép; không ghi nợ.
10. Khi ghi sổ, chuyển reservation thành bút toán ghi nợ và cập nhật số dư theo một kết quả nghiệp vụ nhất quán.

Nếu ngân hàng chọn kiểm tra quyền/phê duyệt trước khi reserve, bước cam kết tiền vẫn phải kiểm tra lại số dư tại thời điểm cuối cùng trước khi ghi nợ hoặc gửi thanh toán. Hai lệnh được duyệt độc lập không được mặc nhiên bảo đảm cả hai đều có tiền nếu chưa có cơ chế reservation.

## 6. Cơ chế giữ tiền trước và sau phê duyệt

Ngân hàng có thể thiết kế thời điểm reserve khác nhau theo sản phẩm, nhưng phải xác định rõ trạng thái và trách nhiệm.

| Mô hình | Khi nào giữ tiền | Ưu điểm | Điểm phải kiểm soát |
|---|---|---|---|
| Reserve khi tiếp nhận hợp lệ | Sau khi kiểm tra đầu vào, trước hoặc trong khi chờ duyệt. | Giảm nguy cơ nhiều lệnh cùng tiêu một số dư; thể hiện rõ tiền đã dành cho lệnh. | Reservation có thời hạn; lệnh bị từ chối/hết hạn phải giải phóng. |
| Reserve sau khi đủ duyệt | Khi lệnh đã được phê duyệt và chuẩn bị thực hiện. | Không giữ tiền cho lệnh chưa được chấp thuận. | Nhiều lệnh có thể cùng được duyệt; phải cạnh tranh lại số dư trước khi reserve. |
| Ghi nợ trực tiếp khi chấp nhận thực hiện | Không giữ riêng; thực hiện kiểm tra và ghi nợ trong một bước nghiệp vụ. | Ít trạng thái giữ kéo dài. | Phải bảo đảm kiểm tra số dư và ghi nợ là một quyết định không thể bị chen lệnh khác. |

Không được mô tả “đã duyệt” là “đã giữ tiền” nếu quy trình thực tế chưa reserve. Nếu lệnh đã đủ duyệt nhưng mất khả năng thanh toán do một giao dịch khác được cam kết trước, phải trả trạng thái rõ ràng như `insufficient_funds_at_execution` hoặc đưa vào chờ theo chính sách; không âm thầm sửa số tiền.

## 7. Thứ tự ưu tiên khi các lệnh cạnh tranh

Khi nhiều lệnh cùng yêu cầu phần tiền cuối, ngân hàng cần có quy tắc xác định lệnh nào được xét trước. Không nên dựa vào thời gian trên thiết bị khách hàng vì đồng hồ thiết bị có thể sai và các kênh không đồng bộ.

Các lựa chọn chính sách có thể gồm:

- Thứ tự ngân hàng tiếp nhận hợp lệ và cấp sequence trên cùng tài khoản.
- Ưu tiên theo loại giao dịch đã được công bố, ví dụ nghĩa vụ trích nợ có thứ tự ưu tiên hợp đồng.
- Ưu tiên theo lịch thực hiện hoặc cut-off đã cam kết với khách hàng.
- Hàng đợi xử lý theo nhóm khách hàng/sản phẩm, với thứ tự ổn định trong từng nhóm.
- Quy tắc ưu tiên pháp lý/hợp đồng đối với phong tỏa, thu nợ hoặc nghĩa vụ được pháp luật quy định.

Thứ tự ưu tiên không được tự phát sinh chỉ vì một kênh có tốc độ xử lý nhanh hơn. Nếu áp dụng FIFO, phải xác định mốc bắt đầu FIFO (thời điểm tiếp nhận hợp lệ hay thời điểm đủ duyệt), cách xử lý lệnh thiếu dữ liệu và cách xử lý lệnh bị tạm dừng. Nếu lệnh ưu tiên bị lỗi, lệnh sau chỉ được xét sau khi trạng thái lệnh trước được xác định rõ.

## 8. Kiểm soát đồng thời trên cùng tài khoản

Các giao dịch có thể đến từ Mobile Banking, Internet Banking, quầy, API doanh nghiệp, thẻ, ATM, lệnh định kỳ hoặc thu nợ. Tất cả cùng làm giảm nguồn tiền của tài khoản phải được tính vào một trạng thái khả dụng chung.

| Nguồn giao dịch | Khoản có thể cạnh tranh |
|---|---|
| Chuyển tiền Mobile | Reservation/ghi nợ chuyển tiền. |
| Chuyển tiền tại quầy | Lệnh do nhân viên lập/duyệt và thực hiện. |
| API doanh nghiệp | Nhiều lệnh trong một batch hoặc nhiều batch song song. |
| Authorization thẻ | Khoản giữ làm giảm số dư/hạn mức khả dụng. |
| ATM | Ghi nợ/rút tiền hoặc khoản giữ đang chờ xác nhận. |
| Lệnh định kỳ | Khoản trích nợ đến hạn theo lịch. |
| Thu nợ khoản vay | Khoản thu gốc/lãi/phí từ tài khoản thanh toán. |
| Phí dịch vụ | Khoản phí đến hạn được phép thu. |

Không được có một quy tắc kiểm tra riêng cho Mobile và một quy tắc khác cho API nếu cả hai cùng trừ một tài khoản. Nếu thẻ đã giữ 30 triệu, lệnh chuyển tiền mới phải thấy số dư khả dụng sau khoản giữ đó. Nếu một lệnh định kỳ có ưu tiên hợp đồng, thứ tự trích nợ phải được áp dụng nhất quán và có dấu vết.

## 9. Tính số tiền phải reserve

Số tiền reserve phải phản ánh số tiền tối đa có thể bị ghi nợ theo chỉ thị và điều khoản.

| Thành phần | Cách xử lý |
|---|---|
| Tiền chuyển gốc | Reserve theo số tiền khách hàng yêu cầu. |
| Phí thu riêng từ tài khoản nguồn | Cộng phí vào tổng cần reserve nếu phí được thu cùng lúc. |
| Phí khấu trừ từ tiền người nhận | Xác định rõ số tiền ghi nợ nguồn và số tiền ghi có đích. |
| FX | Dùng tỷ giá khóa hoặc reserve dự phòng theo quy tắc; công bố cách xử lý chênh lệch. |
| Thuế/phí bổ sung | Cộng vào phần cần reserve nếu có nghĩa vụ thu chắc chắn. |
| Lệnh thanh toán một phần | Chỉ reserve phần được khách hàng cho phép thực hiện; ghi rõ phần còn lại. |

Ví dụ, lệnh chuyển 70 triệu và phí 10.000 VND thu riêng cần reserve 70.010.000 VND. Nếu tài khoản chỉ còn 70.005.000 VND khả dụng, lệnh không đủ tiền dù tiền chuyển gốc 70 triệu nằm trong số dư. Không được reserve 70 triệu rồi thu thêm phí khiến số dư âm ngoài hạn mức.

## 10. Tác động của reservation đến số dư và hạn mức

Reservation thường làm giảm số dư khả dụng nhưng chưa làm giảm số dư sổ cái. Khi bút toán ghi nợ được ghi, reservation được chuyển thành khoản ghi nợ và không được tính hai lần.

Ví dụ tài khoản A có 100 triệu sổ cái và khả dụng:

| Sự kiện | Số dư sổ cái | Reservation T1 | Số dư khả dụng |
|---|---:|---:|---:|
| Ban đầu | 100.000.000 | 0 | 100.000.000 |
| T1 reserve 70 triệu | 100.000.000 | 70.000.000 | 30.000.000 |
| T1 ghi nợ 70 triệu và reservation được tất toán | 30.000.000 | 0 | 30.000.000 |

Không được giữ reservation 70 triệu sau khi ghi nợ 70 triệu nếu công thức available balance tiếp tục trừ cả hai; điều đó sẽ làm khả dụng hiển thị còn âm 40 triệu. Việc chuyển từ hold sang posted debit phải được phản ánh nhất quán.

Hạn mức ngày cũng cần có trạng thái riêng: phần đang reserve có thể được tính vào hạn mức đã cam kết; khi giao dịch bị hủy, phần hạn mức được giải phóng theo chính sách; khi giao dịch hoàn tất, phần đã sử dụng vẫn được tính theo quy tắc kỳ hạn mức.

## 11. Điều kiện phê duyệt và cam kết tiền

Phê duyệt xác nhận người có thẩm quyền chấp thuận chỉ thị; reservation xác nhận tiền được dành cho chỉ thị. Hai sự kiện có thể xảy ra theo thứ tự khác nhau tùy sản phẩm.

| Tình huống | Điều kiện cần làm rõ |
|---|---|
| Lệnh chưa đủ duyệt | Có reserve trước không? Nếu có, thời hạn giữ là bao lâu? |
| Lệnh đã đủ duyệt | Có phải kiểm tra/reserve lại trước thực hiện không? |
| Người duyệt sửa số tiền | Reservation cũ được điều chỉnh thế nào; lượt duyệt nào phải làm lại? |
| Người duyệt thu hồi quyền | Lệnh đã đủ duyệt có tiếp tục không theo quy tắc hiệu lực quyền? |
| Reservation hết hạn khi đang chờ duyệt | Lệnh có bị hủy, chờ reserve lại hay yêu cầu khách hàng xác nhận? |
| Nhiều lệnh cùng đủ duyệt | Thứ tự reserve được xác định theo chính sách nào? |

Nếu reservation hết hạn, lệnh không được tự động ghi nợ theo số dư đã kiểm tra từ trước. Phải kiểm tra lại số dư và hạn mức tại thời điểm cam kết mới. Nếu số dư không còn đủ, trả kết quả phù hợp hoặc xin xác nhận theo sản phẩm.

## 12. Hai lệnh độc lập không phải là giao dịch trùng

Hai lệnh có thể cùng tài khoản nguồn, cùng người nhận, cùng số tiền và được tạo gần nhau nhưng vẫn là hai ý định hợp lệ riêng.

| Tiêu chí | Hai lệnh độc lập | Retry cùng lệnh |
|---|---|---|
| Ý định khách hàng | Hai lần chuyển tiền riêng, có xác nhận riêng. | Một lần chuyển tiền được gửi lại do chưa nhận phản hồi. |
| Request/Idempotency key | Hai mã nghiệp vụ riêng. | Cùng mã gốc/idempotency key. |
| Chỉ thị | Hai instruction ID và hai nội dung được xác nhận riêng. | Một instruction ID gốc, nhiều lần gửi/nhận thông điệp. |
| Số lượng giao dịch | Hai giao dịch nếu cả hai được chấp nhận. | Một giao dịch gốc. |
| Reservation | Mỗi lệnh có reservation riêng nếu chính sách giữ tiền. | Retry dùng lại trạng thái/reservation gốc, không tạo khoản giữ mới. |
| Ghi nợ | Có thể hai lần, nếu tổng tiền khả dụng đủ và cả hai lệnh được thực hiện. | Chỉ một lần cho cùng ý định. |
| Hạn mức | Mỗi lệnh tiêu thụ hạn mức theo quy tắc. | Không tiêu thụ thêm do gửi lại. |

Không kết luận trùng chỉ vì số tiền và người nhận giống nhau. Cũng không kết luận độc lập chỉ vì message ID khác nhau; phải đối chiếu mã ý định gốc, chỉ thị khách hàng, xác nhận, idempotency key và trạng thái giao dịch trước.

## 13. Trường hợp hai lệnh có tổng tiền không vượt khả dụng

Nếu tổng hai lệnh cùng nằm trong số dư khả dụng, cả hai có thể được thực hiện khi từng lệnh đáp ứng quyền, hạn mức và quy tắc sản phẩm.

Ví dụ tài khoản A có 100 triệu khả dụng:

| Lệnh | Số tiền |
|---|---:|
| T1 | 60.000.000 |
| T2 | 40.000.000 |
| Tổng | 100.000.000 |

Nếu T1 reserve 60 triệu trước, khả dụng còn 40 triệu. T2 sau đó có thể reserve đúng 40 triệu. Kết quả sau hai reservation là 0 khả dụng; sau khi cả hai ghi nợ, số dư sổ cái còn 0. Không được từ chối T2 chỉ vì T1 đã reserve nếu phần còn lại vẫn đủ cho T2.

Nếu phí được thu riêng, phải cộng phí vào số tiền cam kết. Ví dụ T1 60 triệu phí 10.000 và T2 40 triệu phí 10.000 sẽ cần tổng 100.020.000 VND; tài khoản 100 triệu không đủ để thực hiện cả hai toàn phần.

## 14. Trường hợp một lệnh được ưu tiên

Nếu chính sách quy định một loại lệnh được ưu tiên, cần xác định căn cứ và cách xử lý lệnh còn lại.

Ví dụ:

- Một khoản thu nợ đến hạn có thứ tự ưu tiên theo hợp đồng.
- Một lệnh thanh toán lương có lịch đã cam kết và được reserve trước theo quy tắc doanh nghiệp.
- Một khoản phong tỏa hợp lệ làm giảm số dư có thể sử dụng trước khi lệnh chuyển tiền được xét.
- Một lệnh chuyển tiền đã reserve hợp lệ trước khi lệnh sau được tiếp nhận.

Không tự ý ưu tiên lệnh có số tiền nhỏ hơn, lệnh đến từ kênh nhanh hơn hoặc lệnh của nhân viên nội bộ nếu chính sách không quy định. Quyết định ưu tiên phải có mã quy tắc, thời điểm hiệu lực và khả năng giải thích cho khách hàng/doanh nghiệp.

## 15. Hạn mức thấu chi và nguồn tiền bổ sung

Nếu tài khoản có thấu chi được cấp, hai lệnh có thể được thực hiện vượt số dư tiền gửi nhưng không vượt hạn mức thấu chi còn khả dụng và các điều kiện tín dụng.

Ví dụ A có 100 triệu tiền gửi khả dụng và 30 triệu thấu chi còn được phép. Tổng nguồn có thể dùng là 130 triệu. Hai lệnh 70 triệu và 50 triệu có tổng 120 triệu có thể được cam kết nếu:

- Thấu chi còn hiệu lực và loại giao dịch được phép sử dụng.
- Không có khoản giữ/thấu chi khác chưa tính.
- Hạn mức từng giao dịch và hạn mức tổng ngày còn đủ.
- Quyền phê duyệt và điều kiện tín dụng được đáp ứng.
- Phí và các khoản thu bắt buộc đã được tính.

Nếu không có thấu chi hoặc hạn mức đã bị sử dụng, không được dùng số dư kế toán của hạn mức tín dụng khác để giả định có tiền trong tài khoản thanh toán.

## 16. Hạn mức giao dịch và hạn mức ngày khi nhiều lệnh đồng thời

Ngoài số dư, ngân hàng phải kiểm tra hạn mức giao dịch theo từng lệnh và tổng hạn mức đã sử dụng/đặt giữ trong kỳ.

| Loại hạn mức | Cách tính trong cạnh tranh |
|---|---|
| Hạn mức từng lệnh | Kiểm tra số tiền của từng chỉ thị. |
| Hạn mức ngày của khách hàng | Cộng các lệnh đã sử dụng và phần đang reserve nếu chính sách tính vào hạn mức. |
| Hạn mức người lập/người duyệt | Tính theo phạm vi vai trò, tài khoản và loại giao dịch. |
| Hạn mức kênh | Tổng các lệnh qua kênh trong kỳ; không thay thế hạn mức tài khoản. |
| Hạn mức thấu chi | Trừ phần đã sử dụng/đặt giữ; chỉ dùng cho giao dịch được phép. |

Hai lệnh mỗi lệnh 60 triệu có thể đều dưới hạn mức từng lệnh 100 triệu, nhưng tổng 120 triệu có thể vượt hạn mức ngày 100 triệu. Tương tự, cả hai có thể nằm trong hạn mức ngày nhưng không đủ số dư. Phải báo đúng nguyên nhân từ chối: thiếu số dư, vượt hạn mức ngày, thiếu quyền hoặc tài khoản bị hạn chế.

## 17. Xử lý lệnh chờ khi phần tiền khả dụng đã được lệnh khác sử dụng

Nếu một lệnh được đưa vào hàng chờ, phải xác định lệnh đó có giữ tiền hay không và điều kiện tiếp tục.

| Cách xử lý | Điều kiện | Tác động |
|---|---|---|
| Từ chối ngay | Không đủ tiền và sản phẩm không hỗ trợ hàng chờ. | Không reserve/ghi nợ; trả lý do rõ ràng. |
| Chờ tiền vào | Sản phẩm cho phép chờ và khách hàng đã đồng ý. | Không ghi nợ; không hứa thời điểm nếu chưa có tiền. |
| Reserve một phần | Chỉ khi sản phẩm/chỉ thị cho phép thanh toán một phần. | Ghi rõ phần được giữ và phần chưa thực hiện. |
| Đợi lệnh trước giải phóng | Lệnh sau nằm trong hàng chờ theo chính sách ưu tiên. | Chỉ kiểm tra lại khi có sự kiện giải phóng; tránh giữ chỗ giả định. |
| Yêu cầu khách hàng xác nhận lại | Giá trị/ngày thực hiện hoặc số tiền thay đổi. | Lưu xác nhận mới; không tự sửa chỉ thị gốc. |

Không giữ lệnh ở trạng thái “đã đảm bảo thanh toán” nếu chưa reserve được tiền. Không tự chia nhỏ lệnh hoặc thay đổi người nhận/số tiền nếu khách hàng chưa cho phép.

## 18. Thanh toán một phần và chia lệnh

Thanh toán một phần chỉ hợp lệ khi sản phẩm và chỉ thị cho phép. Nếu khách hàng yêu cầu chuyển đúng 50 triệu, ngân hàng không tự chuyển 30 triệu còn lại chỉ vì số dư khả dụng hiện tại chỉ đủ 30 triệu.

| Trường hợp | Quy tắc |
|---|---|
| Chỉ thị cho phép partial | Ghi rõ số tiền tối đa, số tiền thực hiện, phần còn lại và trạng thái. |
| Chỉ thị yêu cầu full amount | Nếu không đủ, từ chối/để chờ theo chính sách; không tự giảm số tiền. |
| Chia thành nhiều leg | Tổng leg không vượt số tiền được chấp thuận; mỗi leg có tham chiếu. |
| Phí tối thiểu theo giao dịch | Tính phí cho mỗi leg theo biểu phí; không chia lệnh để né phí/hạn mức. |
| Hạn mức từng lệnh | Không tách lệnh trái chính sách nhằm vượt hạn mức. |

Nếu khách hàng chủ động tạo hai lệnh riêng 30 triệu và 20 triệu, đó có thể là hai chỉ thị độc lập. Nếu ngân hàng tự chia một lệnh 50 triệu thành hai leg mà không có căn cứ/chỉ thị, phải xác định đó là xử lý một phần hay vi phạm chỉ thị.

## 19. Hủy, từ chối và giải phóng reservation

Khi lệnh không thể tiếp tục, reservation phải được giải phóng đúng một lần và đúng thời điểm. Không giải phóng chỉ vì kênh không nhận được phản hồi.

| Trạng thái | Xử lý reservation |
|---|---|
| Bị từ chối trước reserve | Không có reservation để giải phóng. |
| Bị từ chối sau reserve, chưa ghi sổ | Giải phóng hold/reservation theo mã gốc. |
| Khách hàng hủy trước khi gửi clearing | Xác nhận lệnh đã dừng; sau đó giải phóng reservation. |
| Hủy yêu cầu đang clearing | Chờ phản hồi cancel/recall; không tự giải phóng khi chưa rõ tiền đã đi chưa. |
| Reservation hết hạn | Chỉ giải phóng nếu lệnh không còn được phép thực hiện; kiểm tra trạng thái thực tế. |
| Giao dịch đã ghi nợ | Không giải phóng reservation thay cho bút toán; dùng return/reversal/adjustment khi phù hợp. |

Nếu lệnh T1 reserve 70 triệu rồi bị từ chối trước ghi sổ, số dư khả dụng A có thể tăng lại 70 triệu. Lệnh T2 đang chờ phải được kiểm tra lại theo quy tắc hàng đợi; không tự động thực hiện nếu lệnh T2 đã hết hạn hoặc cần khách hàng xác nhận.

## 20. Timeout và kết quả chưa rõ

Timeout không chứng minh lệnh thất bại. Ngân hàng có thể đã reserve hoặc ghi nợ nhưng phản hồi chưa đến kênh khách hàng.

Quy trình xử lý:

1. Tra cứu Request ID/idempotency key và Transaction ID gốc.
2. Kiểm tra reservation/hold đang hiệu lực trên tài khoản.
3. Kiểm tra bút toán ghi nợ/ghi có và Journal ID.
4. Kiểm tra thông điệp clearing/settlement và phản hồi ngân hàng nhận.
5. Nếu đã xử lý, trả trạng thái giao dịch gốc cho kênh gửi lại.
6. Nếu chắc chắn chưa được tiếp nhận và chưa có reservation/bút toán, mới cho phép gửi lại theo quy tắc.
7. Nếu vẫn chưa rõ, giữ trạng thái unknown và tiếp tục tra soát; không tạo mã mới cho cùng ý định.

Không giải phóng reservation T1 khi timeout nếu T1 có thể đã ghi nợ/được gửi đi. Nếu giải phóng sớm rồi nhận kết quả T1 thành công, ngân hàng có thể chấp nhận T2 dựa trên số dư đã được mở lại và gây ghi nợ vượt số dư.

## 21. Bút toán và biến động số dư

Reservation và ghi sổ là hai sự kiện khác nhau. Ví dụ tài khoản A chuyển 70 triệu cho B:

### 21.1. Khi reserve

```text
Memo/hold: Giữ 70.000.000 VND cho lệnh T1 trên tài khoản A
```

Số dư sổ cái A chưa đổi; số dư khả dụng giảm 70 triệu. B chưa được ghi có.

### 21.2. Khi ghi sổ thành công

```text
Nợ: Tiền gửi thanh toán khách hàng A       70.000.000
  Có: Tiền gửi thanh toán khách hàng B     70.000.000
```

Reservation T1 được tất toán/chuyển thành bút toán ghi nợ. Số dư sổ cái A giảm 70 triệu; không tiếp tục trừ thêm 70 triệu reservation.

### 21.3. Khi T1 bị từ chối trước ghi sổ

```text
Memo release: Giải phóng reservation T1   70.000.000 VND
```

Số dư sổ cái không đổi; số dư khả dụng tăng lại 70 triệu. Không tạo bút toán ghi có 70 triệu vì chưa từng ghi nợ.

### 21.4. Khi đã ghi nợ nhưng giao dịch được return

```text
Nợ: Tài khoản clearing/tiền nhận hoàn      70.000.000
  Có: Tiền gửi thanh toán khách hàng A     70.000.000
```

Bút toán return/hoàn phải tham chiếu T1 và chỉ ghi nhận khi tiền thực về hoặc có cơ chế kế toán được phê duyệt. Không thay return bằng thao tác release reservation.

## 22. Ví dụ chi tiết: T1 thắng quyền reserve

Giả định tài khoản A có 100 triệu khả dụng, T1 chuyển 70 triệu, T2 chuyển 50 triệu. Cả hai lệnh độc lập, đủ quyền/hạn mức, không có phí và không có thấu chi. Quy tắc ưu tiên là lệnh reserve thành công trước được giữ tiền.

| Mốc | Số dư sổ cái | Hold T1 | Hold T2 | Số dư khả dụng | Trạng thái |
|---|---:|---:|---:|---:|---|
| Ban đầu | 100.000.000 | 0 | 0 | 100.000.000 | Cả hai chưa reserve |
| T1 reserve | 100.000.000 | 70.000.000 | 0 | 30.000.000 | T1 reserved |
| T2 kiểm tra | 100.000.000 | 70.000.000 | 0 | 30.000.000 | T2 thiếu 20 triệu |
| T1 ghi nợ | 30.000.000 | 0 | 0 | 30.000.000 | T1 posted/tiếp tục clearing |
| T2 kết thúc | 30.000.000 | 0 | 0 | 30.000.000 | T2 rejected hoặc queued không reserve tiền |

Tổng số tiền cam kết và ghi nợ là 70 triệu, không phải 120 triệu. T2 vẫn là một chỉ thị hợp lệ riêng nhưng không được thực hiện toàn phần vì số dư không đủ tại thời điểm xét.

## 23. Ví dụ chi tiết: T2 reserve trước

Nếu T2 được ưu tiên theo thứ tự tiếp nhận hợp lệ hoặc quy tắc sản phẩm, T2 có thể reserve 50 triệu trước.

| Mốc | Số dư sổ cái | Hold T1 | Hold T2 | Số dư khả dụng | Trạng thái |
|---|---:|---:|---:|---:|---|
| Ban đầu | 100.000.000 | 0 | 0 | 100.000.000 | Cả hai chưa reserve |
| T2 reserve | 100.000.000 | 0 | 50.000.000 | 50.000.000 | T2 reserved |
| T1 kiểm tra | 100.000.000 | 0 | 50.000.000 | 50.000.000 | T1 thiếu 20 triệu |
| T2 ghi nợ | 50.000.000 | 0 | 0 | 50.000.000 | T2 posted |
| T1 kết thúc | 50.000.000 | 0 | 0 | 50.000.000 | T1 rejected hoặc queued không reserve tiền |

Kết quả khác ví dụ trước nhưng vẫn đúng nếu quy tắc ưu tiên đã được xác định và áp dụng nhất quán. Nhật ký phải cho biết vì sao T2 được reserve trước.

## 24. Ví dụ cả hai lệnh có thể được thực hiện

Nếu A có 120 triệu khả dụng và T1/T2 lần lượt là 70 triệu/50 triệu, tổng đúng bằng 120 triệu. Nếu không có phí hoặc khoản giữ khác, cả hai có thể reserve lần lượt và thực hiện.

| Mốc | Số dư sổ cái | Reservation còn lại | Số dư khả dụng |
|---|---:|---:|---:|
| Ban đầu | 120.000.000 | 0 | 120.000.000 |
| T1 reserve 70 triệu | 120.000.000 | 70.000.000 | 50.000.000 |
| T2 reserve 50 triệu | 120.000.000 | 120.000.000 | 0 |
| T1 và T2 ghi nợ | 0 | 0 | 0 |

Điều kiện là từng lệnh vẫn hợp lệ tại thời điểm thực hiện, tổng hạn mức ngày đủ, không có khoản giữ khác và phí đã được tính. Không được áp dụng quy tắc “chỉ một lệnh mỗi tài khoản tại một thời điểm” nếu nghiệp vụ cho phép nhiều lệnh miễn tổng tiền không vượt nguồn khả dụng.

## 25. Xử lý lệnh chờ phê duyệt và nhiều người duyệt

Nếu lệnh cần nhiều cấp phê duyệt, phải xác định reservation được tạo ở mốc nào và có giữ trong suốt thời gian chờ hay không.

| Tình huống | Cách xử lý |
|---|---|
| Hai lệnh đều chờ duyệt, chưa reserve | Cả hai có thể được duyệt; bước reserve cuối phải phân xử theo số dư thực tế. |
| T1 reserve trước khi chờ duyệt | Số dư khả dụng giảm; T2 phải thấy phần tiền còn lại. |
| T1 đủ duyệt nhưng reservation hết hạn | Kiểm tra lại số dư và yêu cầu reserve mới; không dùng kết quả cũ. |
| Người duyệt sửa số tiền | Tạo phiên bản mới, tính lại số tiền cần reserve và duyệt lại trường trọng yếu. |
| Lệnh bị trả về để sửa | Xử lý hold cũ theo chính sách; không giữ tiền vô thời hạn. |
| Một người duyệt hai lệnh | Mỗi lệnh có lượt duyệt riêng; việc duyệt T1 không thay cho T2. |

Phê duyệt không thay thế kiểm tra số dư. Một người có thể hợp lệ duyệt cả T1 và T2 nhưng ngân hàng vẫn chỉ thực hiện được lệnh nào có đủ nguồn tiền theo thứ tự cam kết.

## 26. Lệnh doanh nghiệp và file nhiều giao dịch

Khách hàng doanh nghiệp có thể gửi hàng trăm lệnh từ cùng một tài khoản nguồn. Tổng số tiền của batch có thể vượt số dư dù từng dòng riêng lẻ đều hợp lệ.

Trước khi thực hiện batch, phải xác định:

- Tổng số dòng và tổng số tiền theo từng đồng tiền.
- Các dòng có phải chỉ thị độc lập hay một file được gửi lại.
- Thứ tự xử lý và chính sách partial batch (toàn batch hoặc từng dòng).
- Số dư khả dụng sau mỗi reservation/ghi nợ.
- Hạn mức từng dòng, hạn mức batch, hạn mức ngày và quyền duyệt doanh nghiệp.
- Cách xử lý một dòng thiếu tiền: từ chối riêng, dừng toàn batch hay chờ theo chính sách.
- Mã batch, phiên bản file và idempotency key của từng chỉ thị.

Không tự động coi batch là một giao dịch duy nhất nếu hợp đồng quy định từng dòng độc lập. Ngược lại, nếu doanh nghiệp yêu cầu all-or-nothing, không được xử lý một phần rồi mới báo thiếu tiền mà không có thỏa thuận.

## 27. Phí, ngoại tệ và số tiền cam kết

Số tiền cạnh tranh phải tính trên cùng đồng tiền của tài khoản nguồn. Nếu lệnh có phí hoặc FX, cần xác định số tiền tối đa sẽ bị ghi nợ trước khi reserve.

| Trường hợp | Kiểm soát |
|---|---|
| Phí thu riêng | Cộng phí vào reservation. |
| Phí khấu trừ từ người nhận | Xác định rõ số tiền nguồn và net credit; không tính phí hai lần. |
| Chuyển ngoại tệ | Dùng tỷ giá đã khóa hoặc mức reserve theo chính sách; lưu tỷ giá và thời điểm. |
| Tỷ giá thay đổi trước thực hiện | Tính lại số tiền nguồn; yêu cầu khách hàng/phê duyệt lại nếu vượt sai số cho phép. |
| Làm tròn | Áp dụng quy tắc đồng tiền và làm tròn đã công bố. |
| Nhiều đồng tiền trên cùng CIF | Không cộng số dư khác đồng tiền nếu chưa quy đổi theo tỷ giá và hạn mức được phép. |

Nếu lệnh FX cần reserve 70 triệu tương đương nhưng tỷ giá biến động khiến số tiền nguồn tăng lên 71 triệu, ngân hàng phải kiểm tra lại phần chênh. Không tự ghi nợ vượt reservation nếu không có điều khoản/ủy quyền cho phép.

## 28. Tài khoản bị hạn chế hoặc trạng thái thay đổi trong lúc cạnh tranh

Số dư đủ không có nghĩa lệnh chắc chắn được thực hiện nếu tài khoản bị thay đổi trạng thái.

| Thay đổi | Tác động đến lệnh đang chờ |
|---|---|
| Tài khoản bị phong tỏa ghi nợ | Không tiếp tục ghi nợ trong phạm vi bị cấm; kiểm tra căn cứ và thời điểm hiệu lực. |
| Tài khoản bị đóng | Dừng lệnh chưa thực hiện; xử lý reservation theo quy tắc. |
| Thay đổi quyền người lập/người duyệt | Kiểm tra hiệu lực quyền tại từng mốc hành động. |
| Hạn mức thấu chi bị giảm/thu hồi | Tính lại nguồn tiền khả dụng trước ghi nợ. |
| Có khoản giữ mới hợp lệ | Giảm số dư khả dụng trước khi xét lệnh sau. |
| Có tiền vào tài khoản | Chỉ tính khi được ghi có/được phép sử dụng theo ngày giá trị và quy tắc sản phẩm. |

Nếu một thay đổi trạng thái xảy ra sau khi lệnh đã reserve, cần xác định reservation còn hiệu lực không và có được phép tiếp tục thực hiện không. Không giải phóng hoặc ghi nợ chỉ dựa trên trạng thái cache cũ.

## 29. Nhật ký và bằng chứng cho quyết định cạnh tranh

Khi một lệnh thắng và lệnh kia bị từ chối/chờ, ngân hàng phải giải thích được thứ tự xử lý và số dư được dùng để ra quyết định.

| Dữ liệu cần lưu | Mục đích |
|---|---|
| Account ID và currency | Xác định đúng nguồn tiền cạnh tranh. |
| Instruction ID/Request ID | Phân biệt lệnh độc lập với retry. |
| Thời điểm tiếp nhận và sequence ngân hàng | Xác định thứ tự xét lệnh. |
| Số dư sổ cái/khả dụng trước quyết định | Chứng minh nguồn tiền tại thời điểm xét. |
| Tổng hold/reservation trước quyết định | Giải thích số dư khả dụng còn lại. |
| Số tiền cần reserve, gồm phí/FX | Xác định tổng cam kết. |
| Kết quả reserve | Thành công/thất bại, số tiền và mã reservation. |
| Quy tắc ưu tiên | FIFO, lịch, loại giao dịch hoặc căn cứ hợp đồng. |
| Quyền/hạn mức | Người lập/người duyệt, hạn mức đã kiểm tra và kết quả. |
| Bút toán | Journal ID, số tiền Nợ/Có và thời điểm ghi sổ. |
| Trạng thái cuối | Posted, pending, rejected, cancelled, returned hoặc unknown. |
| Lý do và thông báo | Mã lý do thiếu tiền/vượt hạn mức và nội dung đã trả cho khách hàng. |

Không dùng riêng timestamp của client để chứng minh thứ tự. Dấu thời gian phải có múi giờ và nguồn phát sinh; sequence tiếp nhận/commit của ngân hàng là căn cứ phù hợp hơn nếu chính sách FIFO dựa trên thứ tự nhận.

## 30. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều lệnh có thể cùng đến từ các kênh khác nhau và cùng đọc một số dư trước khi trạng thái được cập nhật. Yêu cầu nghiệp vụ phải bảo đảm số dư không bị chi vượt và kết quả xử lý có thể giải thích/đối soát.

Yêu cầu cần xác định:

- Tất cả kênh ghi nợ cùng sử dụng một nguồn số dư khả dụng và khoản giữ có hiệu lực.
- Quyết định reserve phải được thực hiện như một hành động cam kết không thể đồng thời cấp cùng một phần tiền cho hai lệnh.
- Kiểm tra số dư và reserve/ghi nợ phải gắn với cùng phiên bản trạng thái tài khoản hoặc cùng thứ tự xử lý được kiểm soát.
- Mỗi lệnh có idempotency key; retry cùng mã trả trạng thái cũ và không giữ/ghi nợ lần hai.
- Hai lệnh độc lập phải được xét riêng theo thứ tự/ưu tiên, với số dư cập nhật sau mỗi lần cam kết.
- Reservation phải có thời hạn và trạng thái; timeout không được tự giải phóng khi kết quả ghi nợ/clearing chưa rõ.
- Khi chuyển reservation thành bút toán, available balance không được trừ cả hold lẫn debit.
- Lệnh bị từ chối/hủy phải giải phóng reservation đúng một lần; return sau ghi sổ phải có bút toán riêng.
- Batch doanh nghiệp phải có control total, trạng thái từng dòng và quy tắc all-or-nothing/partial rõ ràng.
- Mục tiêu p95/p99 cần quy định riêng cho kiểm tra số dư, reserve, phản hồi kênh, ghi sổ và truy vấn trạng thái.
- Trong thời gian cao tải, phản hồi chậm phải thể hiện `pending/unknown`; không được giả định thất bại rồi cho gửi lệnh mới bằng mã khác.
- Báo cáo cuối ngày phải khớp số dư đầu, bút toán, hold, reservation, giải phóng và số dư cuối theo từng tài khoản/đồng tiền.

Ví dụ: 2.000 lệnh độc lập cùng đến một tài khoản trong một giây. Hệ thống có thể xử lý tuần tự hoặc theo nhóm có kiểm soát, nhưng tổng reservation cộng ghi nợ không được vượt nguồn tiền hợp lệ. Nếu p95 reserve là 200 ms và p99 là 800 ms theo SLA giả định, các lệnh vượt thời gian phải được trả trạng thái đang xử lý/tra cứu; không được trả thất bại khi chưa xác định kết quả.

## 31. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Cuối ngày, cần đối chiếu các lệnh cạnh tranh để xác nhận không có hai lệnh cùng dùng một phần tiền, không có reservation bị treo và không có giao dịch đã ghi nợ nhưng chưa được phân loại.

Đối chiếu tối thiểu:

1. Account ID, đồng tiền, ngày nghiệp vụ và snapshot số dư.
2. Số dư sổ cái đầu/cuối, tổng ghi nợ/ghi có và số dư khả dụng.
3. Tất cả hold/reservation còn hiệu lực, mã lệnh và thời hạn.
4. Các chỉ thị độc lập cùng tài khoản, thời điểm nhận và thứ tự xét.
5. Request ID/idempotency key và mọi lần retry.
6. Hạn mức từng lệnh, hạn mức ngày, thấu chi và phần đã reserve/đã dùng.
7. Bút toán Nợ/Có, Journal ID và clearing/settlement reference.
8. Lệnh bị từ chối/hủy và bằng chứng giải phóng reservation.
9. Lệnh timeout/unknown và kết quả truy vấn trạng thái gốc.
10. Return/reversal sau ghi sổ và số tiền thực nhận.
11. Giao dịch từ Mobile, quầy, API, thẻ, ATM và lệnh định kỳ cùng dùng tài khoản nguồn.
12. Các khoản phí/FX/thuế được tính trong số tiền cam kết.

Sai lệch cần phát hiện:

- Hai lệnh cùng reserve trên một snapshot cũ khiến tổng cam kết vượt khả dụng.
- Một reservation bị tạo hai lần do retry.
- Reservation không được chuyển thành debit hoặc không được giải phóng sau khi lệnh thất bại.
- Reservation và debit cùng bị trừ vào số dư khả dụng.
- Một lệnh bị timeout được gửi lại bằng mã mới và ghi nợ lần hai.
- Hai lệnh độc lập cùng số tiền bị gộp thành một lệnh trùng.
- Lệnh sau được thực hiện dù lệnh trước đã sử dụng hết phần tiền được ưu tiên.
- Hạn mức ngày/thấu chi bị tiêu thụ vượt do hai luồng kiểm tra đồng thời.
- Phí/FX làm tổng số tiền ghi nợ cao hơn số tiền reserve.
- Hold bị giải phóng khi clearing vẫn có thể hoàn tất ghi nợ.
- Số dư sổ cái, số dư khả dụng, reservation và bút toán không khớp.

Nếu kết quả chưa rõ, giữ lệnh ở trạng thái pending/unknown và truy vấn mã gốc, reservation, Journal ID, clearing và tài khoản nguồn. Không gửi lệnh mới hoặc giải phóng khoản giữ trước khi xác định trạng thái. Mọi điều chỉnh phải có tham chiếu, lý do và người phê duyệt.

## 32. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Hai lệnh cùng đọc số dư 100 triệu | Reservation/ghi nợ và thứ tự cam kết. | Chỉ cam kết tổng không vượt nguồn tiền. |
| Hai lệnh cùng số tiền/người nhận | Chỉ thị, Request ID, xác nhận khách hàng. | Phân biệt hai lệnh độc lập với retry. |
| T1 reserve nhưng phê duyệt bị từ chối | Trạng thái lệnh và hold. | Giải phóng hold đúng một lần. |
| T1 timeout sau ghi nợ | Journal ID, clearing và Request ID. | Không gửi lại bằng mã mới; trả trạng thái gốc. |
| Hold thẻ phát sinh giữa T1 và T2 | Thời điểm hold và available balance. | T2 phải thấy hold hợp lệ trước khi reserve. |
| Phí chưa được tính khi reserve | Biểu phí và tổng debit. | Bổ sung phí hoặc từ chối nếu tổng vượt khả dụng; không ghi nợ âm. |
| Hạn mức ngày bị vượt đồng thời | Tổng đã dùng/đang reserve. | Chỉ chấp nhận trong hạn mức theo chính sách. |
| Thấu chi bị giảm | Phiên bản hạn mức và số dư sau thay đổi. | Tính lại nguồn tiền trước thực hiện. |
| Lệnh cho phép partial | Chỉ thị/ủy quyền và phí từng phần. | Chỉ xử lý một phần khi có căn cứ. |
| Batch doanh nghiệp vượt số dư | Tổng batch, thứ tự dòng, chính sách partial. | Xử lý đúng all-or-nothing hoặc từng dòng theo hợp đồng. |
| Reservation hết hạn | Lệnh còn được thực hiện không; kết quả clearing. | Không ghi nợ dựa trên hold đã hết hiệu lực. |
| Hai yêu cầu cùng hủy | Mã yêu cầu và trạng thái gốc. | Chỉ một lần hủy/giải phóng; lần gửi lại nhận trạng thái gốc. |
| Tài khoản bị phong tỏa trong lúc chờ | Căn cứ và thời điểm hiệu lực phong tỏa. | Dừng/tiếp tục theo phạm vi pháp lý và chính sách. |
| Số dư khả dụng bị trừ hai lần | Ledger, hold, pending debit và công thức available. | Khôi phục hiển thị chính xác; không tạo bút toán thừa. |

## 33. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng xử lý đúng hai lệnh độc lập cạnh tranh phần tiền khả dụng cuối cùng.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Hai lệnh độc lập đến cùng tài khoản gần như đồng thời. | Mỗi lệnh có Instruction ID/Request ID riêng và được đánh giá độc lập. |
| AC-02 | Tổng hai lệnh vượt số dư khả dụng. | Tổng tiền reserve/ghi nợ không vượt nguồn tiền và thấu chi được phép. |
| AC-03 | Cả hai lệnh cùng đọc số dư cũ. | Chỉ một quyết định reserve được cam kết trước; lệnh sau dùng số dư mới. |
| AC-04 | Hai lệnh có tổng bằng số dư khả dụng. | Cả hai có thể reserve/ghi nợ nếu phí, hold, hạn mức và quyền đều đủ. |
| AC-05 | Một lệnh thắng theo quy tắc ưu tiên. | Lưu sequence, thời điểm, căn cứ ưu tiên và kết quả reserve. |
| AC-06 | Lệnh còn lại thiếu tiền. | Từ chối/chờ theo chính sách; không ghi nợ và trả đúng lý do. |
| AC-07 | Lệnh có phí thu riêng. | Tổng tiền reserve bao gồm phí theo biểu phí. |
| AC-08 | Tài khoản có hold/phong tỏa. | Số dư khả dụng phản ánh đúng khoản giữ trước khi xét lệnh mới. |
| AC-09 | Tài khoản có thấu chi. | Chỉ dùng hạn mức còn hiệu lực và được phép cho loại giao dịch. |
| AC-10 | Hai lệnh cùng dưới hạn mức từng giao dịch nhưng vượt hạn mức ngày. | Hệ thống từ chối/chờ theo hạn mức tổng; nêu đúng nguyên nhân. |
| AC-11 | Reservation tạo trước ghi sổ. | Ledger không đổi; available giảm đúng số tiền giữ. |
| AC-12 | Reservation chuyển thành ghi nợ. | Hold được tất toán; available không trừ hai lần. |
| AC-13 | Lệnh thất bại trước ghi sổ. | Reservation được giải phóng đúng một lần; ledger không có bút toán ghi có giả. |
| AC-14 | Lệnh timeout sau khi có thể đã ghi nợ. | Giữ unknown/pending; tra cứu mã gốc trước khi retry hoặc giải phóng hold. |
| AC-15 | Retry cùng lệnh. | Cùng idempotency key chỉ có một reservation, một lần ghi nợ và một bộ bút toán. |
| AC-16 | Hai lệnh độc lập cùng số tiền/người nhận. | Không gộp chỉ vì trường giống nhau; xử lý riêng theo số dư còn lại. |
| AC-17 | Lệnh chờ duyệt có reservation. | Thời hạn hold, xử lý từ chối/hết hạn và giải phóng được xác định. |
| AC-18 | Lệnh được duyệt nhưng chưa reserve. | Kiểm tra số dư lại trước thực hiện; phê duyệt không tự bảo đảm nguồn tiền. |
| AC-19 | Reservation hết hạn. | Không thực hiện dựa trên số dư cũ; reserve lại sau khi kiểm tra trạng thái. |
| AC-20 | Nhiều kênh cùng ghi nợ tài khoản. | Mobile, quầy, API, thẻ, ATM và thu nợ dùng chung nguồn số dư/hold. |
| AC-21 | Thanh toán một phần. | Chỉ thực hiện nếu chỉ thị/sản phẩm cho phép; lưu phần đã thực hiện và còn lại. |
| AC-22 | Hủy/return sau ghi nợ. | Phân biệt release hold với bút toán reversal/return; có tham chiếu gốc. |
| AC-23 | Batch doanh nghiệp. | Tổng tiền, số dòng, chính sách partial/all-or-nothing và retry được kiểm soát. |
| AC-24 | Tải cao. | Độ trễ p95/p99 đạt SLA; không có overspend, reservation trùng hoặc trạng thái mất dấu. |
| AC-25 | Đối soát cuối ngày. | Ledger, available, hold, reservation, hạn mức, bút toán và trạng thái clearing khớp; unknown có owner. |

Hai lệnh độc lập cạnh tranh số dư phải được xét trên cùng trạng thái tài khoản đã cập nhật. Ngân hàng chỉ cam kết tổng số tiền nằm trong số dư khả dụng cộng nguồn thấu chi hợp lệ; lệnh được reserve trước theo quy tắc ưu tiên có thể tiếp tục, lệnh còn lại phải được từ chối hoặc chờ theo chính sách. Reservation phải chuyển thành bút toán hoặc được giải phóng đúng một lần. Retry cùng mã chỉ là một ý định và không được tạo lần giữ/ghi nợ thứ hai; hai chỉ thị độc lập phải giữ mã, trạng thái và bút toán riêng. Khi timeout hoặc kết quả chưa rõ, phải tra cứu giao dịch gốc, reservation, sổ tài khoản và clearing trước khi gửi lại hay giải phóng tiền.
