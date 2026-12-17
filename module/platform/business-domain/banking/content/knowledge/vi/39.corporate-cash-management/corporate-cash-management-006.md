# Duy trì số dư mục tiêu và xử lý phần thiếu hụt

Trong quản lý dòng tiền doanh nghiệp, số dư mục tiêu là mức tiền cần duy trì trên từng tài khoản hoặc nhóm tài khoản tại một thời điểm xác định để đáp ứng thanh toán, giữ vùng đệm thanh khoản và hạn chế tiền nhàn rỗi. Khi dự báo số dư thấp hơn mức cần thiết, doanh nghiệp phải xác định phần thiếu hụt, chọn nguồn bù phù hợp và thực hiện chuyển tiền hoặc sử dụng hạn mức tín dụng theo đúng quyền phê duyệt.

Quản lý số dư mục tiêu không chỉ là so sánh số dư hiện tại với một con số cố định. Ngân hàng và doanh nghiệp phải phân biệt số dư sổ cái, số dư khả dụng, tiền vào đã xác nhận, khoản chi đã cam kết, lệnh đang giữ chỗ, tiền bị phong tỏa và hạn mức tín dụng còn được sử dụng. Nếu tính sai các trạng thái này, doanh nghiệp có thể chuyển thiếu tiền khiến thanh toán thất bại, hoặc chuyển thừa tiền làm phát sinh chi phí vốn và lãi vay không cần thiết.

Bài này tập trung vào xác định số dư mục tiêu, dự báo số dư theo dòng tiền, cơ chế sweep/cash pooling, tính phần thiếu hụt, chọn nguồn bù, phê duyệt, bút toán, xử lý nhiều lệnh trên cùng tài khoản, retry/timeout, tải cao và đối soát. Các mức tiền, ngưỡng và SLA trong ví dụ là giả định để học tập; chính sách quản lý ngân quỹ, hợp đồng tài khoản, hạn mức tín dụng và quy định áp dụng quyết định thực tế.

## 1. Số dư mục tiêu là gì?

Số dư mục tiêu (target balance) là số tiền doanh nghiệp muốn có trên một tài khoản tại một mốc thời gian, thường là cuối ngày hoặc trước giờ thanh toán quan trọng. Mức này được xác định theo nhu cầu chi trả, độ biến động của dòng tiền, thời gian tiền chuyển đến, rủi ro thanh toán và chi phí giữ tiền.

Ba mức cần phân biệt:

| Mức số dư | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Số dư tối thiểu (minimum/floor) | Mức thấp nhất cần bảo vệ để tránh thiếu tiền cho nghĩa vụ thiết yếu hoặc điều kiện tài khoản. | Nếu dự báo thấp hơn floor, phải có hành động bù tiền hoặc xử lý nghĩa vụ theo thẩm quyền. |
| Số dư mục tiêu (target) | Mức doanh nghiệp muốn duy trì để có vùng đệm vận hành. | Dùng để tính lượng tiền cần chuyển vào hoặc lượng tiền dư có thể chuyển ra. |
| Số dư tối đa (maximum/cap) | Mức trên mà doanh nghiệp không muốn giữ vượt quá do chi phí cơ hội, rủi ro hoặc giới hạn nội bộ. | Phần vượt cap có thể được sweep sang tài khoản trung tâm hoặc dùng cho nhu cầu khác. |

Target thường cao hơn minimum vì doanh nghiệp cần vùng đệm cho khoản chi phát sinh, chênh lệch thời điểm nhận tiền và sai số dự báo. Không được đồng nhất target với số dư tối thiểu bắt buộc tại ngân hàng.

## 2. Phân loại tài khoản trong quản lý dòng tiền

Doanh nghiệp có thể quản lý nhiều tài khoản theo vai trò:

- Tài khoản vận hành: nhận doanh thu và thanh toán nhà cung cấp, lương, thuế.
- Tài khoản thu hộ: nhận tiền từ khách hàng hoặc đơn vị bán hàng.
- Tài khoản chi hộ: thực hiện thanh toán tập trung.
- Tài khoản trung tâm (header/master): tập trung tiền thừa và phân bổ tiền cho tài khoản thiếu.
- Tài khoản ký quỹ/phong tỏa: tiền bị hạn chế sử dụng cho bảo lãnh, LC hoặc nghĩa vụ khác.
- Tài khoản vay/thấu chi: ghi nhận khoản tiền vay hoặc số dư thấu chi theo hợp đồng.

Target cần được xác định riêng theo tài khoản, đồng tiền, ngân hàng, pháp nhân sở hữu và vai trò vận hành. Không cộng số dư của hai tài khoản khác đồng tiền hoặc khác pháp nhân thành một nguồn có thể sử dụng ngay nếu chưa có cơ chế chuyển đổi và chuyển tiền hợp lệ.

## 3. Các yếu tố quyết định số dư mục tiêu

Mức target nên dựa trên:

1. Tổng giá trị và lịch thanh toán dự kiến trong khoảng thời gian bảo vệ.
2. Số tiền phải trả có ngày đến hạn cố định như lương, thuế, khoản vay và nhà cung cấp.
3. Mức biến động của khoản thu và độ tin cậy của dự báo thu tiền.
4. Thời gian chuyển tiền giữa các ngân hàng, chi nhánh hoặc quốc gia.
5. Giờ cut-off và lịch nghỉ của ngân hàng.
6. Số dư tối thiểu theo hợp đồng tài khoản hoặc điều kiện tín dụng.
7. Mức đệm cho giao dịch bị trả về, phí, tỷ giá và chi phí phát sinh.
8. Chi phí giữ tiền nhàn rỗi so với chi phí vay ngắn hạn.
9. Giới hạn chuyển tiền, hạn mức thanh toán và quyền phê duyệt.
10. Nhu cầu thanh khoản riêng của từng đơn vị kinh doanh.

Target có thể thay đổi theo ngày trong tuần, mùa vụ, ngày trả lương, kỳ nộp thuế hoặc chu kỳ nhập hàng. Nếu doanh nghiệp đặt một mức cố định cho mọi ngày, mức đó có thể quá cao trong ngày ít thanh toán và quá thấp vào ngày có nhiều nghĩa vụ.

## 4. Số dư sổ cái, số dư khả dụng và số dư dự báo

Ba khái niệm này phục vụ ba mục đích khác nhau:

| Loại số dư | Nội dung | Dùng để |
|---|---|---|
| Số dư sổ cái (ledger balance) | Tổng số tiền đã được hạch toán vào tài khoản tại thời điểm chốt dữ liệu. | Đối chiếu sao kê và bút toán đã ghi sổ. |
| Số dư khả dụng (available balance) | Số tiền có thể sử dụng sau khi áp dụng phong tỏa, giữ chỗ và hạn chế theo quy tắc tài khoản. | Xác định khả năng thực hiện lệnh chuyển tiền ngay. |
| Số dư dự báo (projected balance) | Số dư ước tính tại một thời điểm tương lai sau khi cộng dòng tiền vào đủ điều kiện và trừ dòng tiền ra chưa phản ánh trong số dư hiện tại. | Tính target gap, nguồn cần bổ sung và tiền có thể sweep. |

Không lấy số dư sổ cái làm số tiền có thể chuyển nếu tài khoản đang có khoản phong tỏa hoặc lệnh Nợ đã giữ chỗ. Cũng không trừ một khoản giữ chỗ hai lần nếu khoản đó đã được loại khỏi số dư khả dụng do ngân hàng cung cấp.

Một số ngân hàng hiển thị số dư khả dụng đã bao gồm phần thấu chi còn được phép sử dụng. Khi lập dự báo ngân quỹ, doanh nghiệp cần tách **tiền của mình** khỏi **hạn mức tín dụng chưa sử dụng**; nếu số dư khả dụng đã cộng hạn mức thấu chi thì không cộng hạn mức đó thêm lần nữa như một nguồn độc lập. Báo cáo nên thể hiện riêng tiền khả dụng không vay, phần tín dụng có thể rút và tổng sức chi trả.

## 5. Công thức dự báo số dư

Khi bắt đầu từ số dư khả dụng tại thời điểm chụp dữ liệu:

\[
\text{Số dư dự báo}
= \text{Số dư khả dụng hiện tại}
+ \text{Tiền vào dự kiến đủ điều kiện}
- \text{Tiền ra chưa hạch toán hoặc chưa giữ chỗ}
\]

Tiền vào dự kiến chỉ nên được cộng khi có căn cứ và xác suất phù hợp với chính sách ngân quỹ. Tiền ra đã hạch toán hoặc đã được phản ánh trong số dư khả dụng không được trừ thêm lần nữa. Nếu doanh nghiệp bắt đầu từ số dư sổ cái, phải điều chỉnh các khoản phong tỏa, giữ chỗ và giao dịch chờ theo cách nhất quán trước khi tính.

Các chỉ số:

\[
\text{Thiếu hụt so với target}
= \max(0,\ \text{Target} - \text{Số dư dự báo})
\]

\[
\text{Thiếu hụt so với minimum}
= \max(0,\ \text{Minimum} - \text{Số dư dự báo})
\]

\[
\text{Tiền dư có thể xem xét sweep}
= \max(0,\ \text{Số dư dự báo} - \text{Target})
\]

Thiếu hụt so với minimum cho biết mức cần bù để tránh xuống dưới ngưỡng bảo vệ. Thiếu hụt so với target cho biết mức cần bù để đạt số dư mong muốn. Hai con số có thể khác nhau và không nên dùng thay thế nhau.

## 6. Phân loại dòng tiền đầu vào

Trước khi cộng tiền vào dự báo, phải xác định trạng thái:

| Trạng thái tiền vào | Cách đưa vào dự báo |
|---|---|
| Đã ghi Có và khả dụng | Đã nằm trong số dư khả dụng; không cộng lần nữa. |
| Đã xác nhận sẽ ghi Có trong ngày, có mã tham chiếu và thời gian dự kiến | Có thể cộng vào projected balance theo mức tin cậy và chính sách. |
| Đã gửi lệnh nhưng ngân hàng nhận chưa xác nhận | Để ở trạng thái pending; không coi là tiền chắc chắn có thể sử dụng. |
| Tiền đang bị phong tỏa hoặc giữ chỗ | Không cộng vào phần có thể sử dụng. |
| Khoản thu dự kiến từ khách hàng nhưng chưa có xác nhận | Đưa vào kịch bản dự báo, không dùng như nguồn tiền chắc chắn cho lệnh gấp. |
| Khoản hoàn tiền/hoàn giao dịch đang điều tra | Chưa cộng vào nguồn khả dụng cho đến khi xác nhận. |

Nếu cùng một khoản thu xuất hiện trong file dự báo, thông báo ngân hàng và sao kê, phải ghép theo mã giao dịch để tránh cộng trùng. Mỗi dòng tiền cần có nguồn, đồng tiền, ngày giá trị, thời điểm dự kiến và trạng thái xác nhận.

## 7. Phân loại dòng tiền đầu ra

Tiền ra cần được chia theo mức độ cam kết:

- Đã hạch toán: đã làm giảm số dư hiện tại.
- Đã giữ chỗ hoặc đã được ngân hàng chấp nhận: thường đã làm giảm số dư khả dụng.
- Đã phê duyệt nhưng chưa gửi: phải đưa vào dự báo để chuẩn bị tiền.
- Dự kiến nhưng chưa được phê duyệt: đưa vào kịch bản, không coi là lệnh phải thực hiện.
- Có thể trì hoãn theo hợp đồng và được người có thẩm quyền cho phép: đưa vào phương án điều phối riêng.
- Bắt buộc theo ngày đến hạn như lương, thuế, trả nợ: không tự ý dời ngày chỉ để đạt target.

Nếu dự báo được tính từ số dư khả dụng, chỉ trừ các khoản chi chưa hạch toán và chưa giữ chỗ. Không trừ thêm lệnh đã giữ chỗ. Nếu dữ liệu lấy từ sổ cái, cần trừ các khoản chi đã cam kết/giữ chỗ để ra mức tiền có thể sử dụng.

## 8. Thiết lập target theo thời điểm

Một tài khoản có thể có nhiều target:

| Mốc | Mục đích |
|---|---|
| Đầu ngày | Bảo đảm tiền cho giao dịch mở cửa và các lệnh thanh toán sớm. |
| Trước cut-off thanh toán | Có đủ tiền cho các lệnh cần gửi trong ngày. |
| Cuối ngày | Giữ vùng đệm cho ngày làm việc kế tiếp. |
| Trước ngày trả lương/thuế | Tăng target theo tổng nghĩa vụ đã lên lịch. |
| Cuối tuần/ngày nghỉ dài | Tăng vùng đệm cho các ngày không thể bổ sung tiền nhanh. |

Target phải gắn với múi giờ, lịch làm việc và giờ cut-off của ngân hàng liên quan. Nếu có nhiều ngân hàng, một khoản chuyển ra khỏi ngân hàng A sau cut-off có thể chỉ đến ngân hàng B vào ngày làm việc kế tiếp.

## 9. Sweep và cash pooling

Sweep là việc chuyển tiền tự động hoặc theo lệnh giữa các tài khoản để đưa số dư về mức đã định. Cash pooling là cơ chế quản lý tập trung số dư hoặc lợi ích thanh khoản của nhiều tài khoản trong một nhóm.

Các hình thức thường gặp:

| Hình thức | Cách vận hành | Tác động |
|---|---|---|
| Zero balancing | Cuối kỳ sweep toàn bộ số dư của tài khoản con về tài khoản trung tâm hoặc bù tài khoản con về 0. | Tiền được tập trung; tài khoản con cần được cấp lại tiền khi có nhu cầu. |
| Target balancing | Sweep để số dư tài khoản con bằng target. | Tài khoản con giữ lại vùng đệm; phần thừa chuyển đi, phần thiếu nhận tiền. |
| Threshold sweeping | Chỉ sweep khi số dư vượt ngưỡng trên hoặc thấp hơn ngưỡng dưới. | Giảm số lượng giao dịch nhỏ và tránh chuyển tiền liên tục. |
| Notional pooling | Ngân hàng tính lãi trên số dư ròng của nhóm theo thỏa thuận, không nhất thiết chuyển tiền vật lý. | Số dư từng tài khoản vẫn riêng; lợi ích lãi được tính theo cơ chế pooling. |

Không mặc định notional pooling là chuyển tiền giữa các tài khoản. Cũng không mặc định một sweep giữa hai tài khoản khác pháp nhân chỉ là điều chuyển nội bộ không phát sinh nghĩa vụ liên công ty.

## 10. Quy tắc tài khoản trung tâm và tài khoản con

Trong mô hình header/sub-account:

- Tài khoản trung tâm nhận tiền thừa từ các tài khoản con.
- Tài khoản con giữ target hoặc minimum đã định.
- Khi tài khoản con thiếu tiền, hệ thống tính số cần bổ sung.
- Tài khoản trung tâm chỉ cấp tiền trong phạm vi số dư có thể chuyển sau khi giữ lại target của chính nó.
- Nếu tài khoản trung tâm không đủ, chuyển sang nguồn bù khác đã được phê duyệt.

Một tài khoản trung tâm không được phân bổ cùng một phần tiền cho nhiều tài khoản con đồng thời. Tổng tiền sweep ra phải nằm trong số dư khả dụng và phần thặng dư có thể chuyển của tài khoản trung tâm.

## 11. Tình huống thực hành: duy trì target cho tài khoản vận hành

Công ty Minh Phát quản lý hai tài khoản VND tại cùng ngân hàng:

| Thuộc tính | Tài khoản vận hành OPS-01 | Tài khoản trung tâm HDR-01 |
|---|---:|---:|
| Số dư khả dụng đầu kỳ dự báo | 120.000.000 VND | 260.000.000 VND |
| Tiền vào đã xác nhận, chưa ghi Có | 40.000.000 VND | 0 VND |
| Tiền ra đã cam kết, chưa giữ chỗ/hạch toán | 210.000.000 VND | 40.000.000 VND |
| Target cuối ngày | 60.000.000 VND | 100.000.000 VND |
| Minimum | 30.000.000 VND | 80.000.000 VND |

Giả định các khoản tiền vào/ra nêu trên chưa được phản ánh trong số dư khả dụng, không có khoản phong tỏa hoặc lệnh khác, và các khoản tiền vào 40 triệu VND đã được xác nhận sẽ khả dụng trước thời điểm cần thanh toán.

### Dự báo OPS-01 trước khi bổ sung tiền

\[
120.000.000 + 40.000.000 - 210.000.000
= -50.000.000\text{ VND}
\]

Thiếu hụt so với minimum:

\[
30.000.000 - (-50.000.000)
= 80.000.000\text{ VND}
\]

Thiếu hụt so với target:

\[
60.000.000 - (-50.000.000)
= 110.000.000\text{ VND}
\]

Để bảo vệ minimum, cần ít nhất 80 triệu VND. Để đạt target cuối ngày, cần bổ sung 110 triệu VND.

### Dự báo HDR-01 trước khi sweep

\[
260.000.000 - 40.000.000
= 220.000.000\text{ VND}
\]

Phần có thể chuyển mà vẫn giữ target 100 triệu VND:

\[
220.000.000 - 100.000.000
= 120.000.000\text{ VND}
\]

HDR-01 có thể cấp 110 triệu VND cho OPS-01 mà vẫn còn 110 triệu VND, cao hơn target 100 triệu VND. Sau sweep:

| Chỉ tiêu | OPS-01 | HDR-01 |
|---|---:|---:|
| Dự báo trước sweep | -50.000.000 | 220.000.000 |
| Chuyển tiền | +110.000.000 | -110.000.000 |
| Dự báo sau sweep | 60.000.000 | 110.000.000 |
| Target | 60.000.000 | 100.000.000 |
| Kết quả | Đạt target | Cao hơn target 10 triệu |

Tổng số dư dự báo của hai tài khoản không đổi do đây là chuyển tiền nội bộ cùng pháp nhân. Sweep chỉ phân bổ lại vị trí tiền.

## 12. Nếu nguồn trung tâm không đủ phần thặng dư

Giả sử HDR-01 chỉ có thể chuyển 90 triệu VND sau khi giữ target và các nghĩa vụ đã cam kết. Khi đó:

- OPS-01 nhận 90 triệu VND.
- Số dư dự báo OPS-01 tăng từ âm 50 triệu lên 40 triệu VND.
- Minimum 30 triệu VND được đáp ứng.
- Target 60 triệu VND chưa đạt, còn thiếu 20 triệu VND.

Doanh nghiệp phải quyết định có cần bù thêm 20 triệu VND từ nguồn khác để đạt target hay chỉ cần bảo vệ minimum trong ngày. Nếu các khoản chi ngày kế tiếp yêu cầu đủ target, cần tiếp tục tìm nguồn bù. Nếu chỉ cần tránh vi phạm minimum và không có khoản chi bổ sung, có thể giữ trạng thái dưới target theo chính sách được phê duyệt.

Không được rút HDR-01 xuống dưới target/minimum của chính nó chỉ để làm đẹp số dư OPS-01. Mọi chuyển tiền phải kiểm tra đồng thời điều kiện của tài khoản nguồn và tài khoản đích.

## 13. Xác định số tiền cần chuyển

Số tiền bổ sung thực tế không nhất thiết bằng toàn bộ target gap. Cần xét:

- Số dư dự báo tại tài khoản đích.
- Target và minimum của tài khoản đích.
- Phần thặng dư có thể chuyển của tài khoản nguồn.
- Hạn mức chuyển tiền trong ngày và giới hạn theo kênh.
- Hạn mức tín dụng có thể sử dụng nếu phải vay.
- Phí chuyển tiền, tỷ giá và thời điểm tiền đến.
- Số tiền đã được giữ chỗ cho các lệnh bổ sung khác.
- Phê duyệt đã có và số tiền được phê duyệt.

Công thức tham khảo:

\[
\text{Số tiền chuyển từ nguồn nội bộ}
= \min(
\text{Target gap},
\text{Surplus nguồn sau khi giữ target},
\text{Giới hạn chuyển còn lại}
)
\]

Nếu phần thiếu sau sweep vẫn còn, mới xem xét nguồn tín dụng hoặc nguồn khác. Không cộng hạn mức tín dụng vào số dư khả dụng trước khi khoản vay/thấu chi thực sự được giải ngân hoặc được sử dụng theo cơ chế hợp đồng.

## 14. Xử lý phần thiếu hụt bằng các nguồn khác nhau

Thứ tự lựa chọn nguồn phụ thuộc chính sách doanh nghiệp và điều khoản ngân hàng. Các nguồn có thể gồm:

1. Tiền thặng dư ở tài khoản khác cùng pháp nhân.
2. Tiền từ tài khoản trung tâm/cash pool được phép điều chuyển.
3. Tiền thu được từ khách hàng đã xác nhận và kịp ngày giá trị.
4. Khoản vay ngắn hạn hoặc hạn mức thấu chi đã được phê duyệt.
5. Hạn mức tài trợ vốn lưu động phù hợp mục đích.
6. Điều chỉnh lịch thanh toán có thể thay đổi hợp pháp và được bên có thẩm quyền chấp thuận.

Không tự ý trì hoãn lương, thuế, nghĩa vụ nợ hoặc khoản thanh toán đã cam kết để giữ target ở một tài khoản khác. Nếu phải ưu tiên thanh toán, cần theo chính sách ưu tiên và thẩm quyền đã ban hành.

## 15. Kiểm tra hạn mức tín dụng trước khi sử dụng

Nếu dùng thấu chi hoặc khoản vay để bù thiếu hụt, cần kiểm tra:

- Hạn mức được phê duyệt và thời hạn hiệu lực.
- Số dư đã sử dụng.
- Phần hạn mức đã giữ chỗ cho giao dịch khác.
- Phần còn khả dụng theo hợp đồng.
- Đồng tiền và tài khoản được phép sử dụng.
- Mục đích vay, thời hạn, lãi suất, phí và ngày giá trị.
- Tài sản bảo đảm và điều kiện giải ngân.
- Sự kiện vi phạm hoặc điều kiện dừng sử dụng hạn mức.
- Người có quyền phê duyệt việc sử dụng vốn.

Công thức khái quát:

\[
\text{Hạn mức còn khả dụng}
= \text{Hạn mức được duyệt}
- \text{Dư nợ đã sử dụng}
- \text{Phần đã giữ chỗ/chưa giải ngân}
\]

Chỉ trừ phần giữ chỗ nếu nó chưa nằm trong dư nợ đã sử dụng. Không trừ hai lần cùng một khoản cam kết. Cần dùng định nghĩa hạn mức khả dụng theo hợp đồng cụ thể của ngân hàng.

Ví dụ hạn mức thấu chi 500 triệu VND, đã sử dụng 280 triệu VND và đã giữ chỗ 70 triệu VND cho lệnh thanh toán chưa hạch toán. Phần còn khả dụng theo cách tính giả định là 150 triệu VND. Nếu cần bù 110 triệu VND và mọi điều kiện khác đáp ứng, hạn mức có thể đủ; nếu cần 180 triệu VND, còn thiếu 30 triệu VND phải tìm nguồn khác hoặc xin phê duyệt tăng hạn mức.

## 16. Phân biệt sweep nội bộ, thấu chi và khoản vay ngắn hạn

| Nguồn bù | Bản chất | Tác động |
|---|---|---|
| Sweep từ tài khoản khác cùng pháp nhân | Điều chuyển tiền sẵn có giữa các tài khoản. | Tổng tiền của pháp nhân không tăng; không phát sinh dư nợ vay. |
| Cash pool giữa các tài khoản cùng nhóm | Tập trung/phân bổ tiền theo thỏa thuận pooling. | Có thể phát sinh số dư liên công ty nếu khác pháp nhân; cần theo dõi theo hợp đồng. |
| Thấu chi | Sử dụng hạn mức cho phép tài khoản có số dư âm trong giới hạn. | Tăng dư nợ thấu chi, giảm hạn mức khả dụng và phát sinh lãi/phí. |
| Khoản vay ngắn hạn | Ngân hàng cấp khoản vay theo hợp đồng và mục đích cụ thể. | Tăng dư nợ vay, tạo lịch trả nợ và chi phí lãi. |
| Tiền thu khách hàng | Dòng tiền hoạt động của doanh nghiệp. | Tăng tiền khả dụng khi đã nhận và ghi Có; không phải khoản vay. |

Không ghi nhận sweep nội bộ thành doanh thu hoặc khoản vay. Ngược lại, nếu dùng thấu chi hoặc khoản vay, phải ghi nhận nợ phải trả và theo dõi chi phí vốn. Cash pool giữa các pháp nhân có thể tạo khoản phải thu/phải trả liên công ty tùy cấu trúc pháp lý.

## 17. Quy tắc sweep và ngưỡng chống dao động

Để tránh chuyển tiền liên tục khi số dư thay đổi nhỏ, doanh nghiệp có thể đặt:

- Target: mức muốn đạt.
- Lower threshold: dưới mức này thì yêu cầu bổ sung.
- Upper threshold: trên mức này thì sweep phần dư.
- Minimum transfer amount: số tiền tối thiểu để tạo lệnh.
- Maximum transfer amount: giới hạn mỗi lệnh/ngày.
- Buffer: vùng đệm cho sai số dự báo và phí.

Ví dụ target 60 triệu VND, lower threshold 40 triệu, upper threshold 80 triệu. Nếu dự báo cuối ngày 35 triệu, yêu cầu bổ sung có thể là 25 triệu để đạt target. Nếu số dư là 75 triệu, chưa sweep nếu chưa vượt upper threshold. Nếu số dư 100 triệu, có thể sweep 40 triệu để đưa về target 60 triệu.

Ngưỡng phải được xác định theo đồng tiền và thời điểm áp dụng. Không dùng một ngưỡng chung cho tài khoản có lịch thanh toán hoặc rủi ro dòng tiền khác nhau.

## 18. Thứ tự ưu tiên khi nhiều tài khoản cùng thiếu tiền

Khi nhiều tài khoản con cùng cần bổ sung nhưng tài khoản trung tâm không đủ tiền, doanh nghiệp cần quy định:

- Nghĩa vụ nào có hạn thanh toán gần nhất.
- Thanh toán lương, thuế, nợ đến hạn và nghĩa vụ pháp lý.
- Tài khoản nào có thể nhận tiền từ nguồn khác.
- Khoản nào có thể trì hoãn hợp pháp và đã được phê duyệt.
- Mức tối thiểu cần cấp cho từng tài khoản để tránh thanh toán thất bại.
- Có giới hạn theo đơn vị kinh doanh hoặc pháp nhân không.

Ví dụ HDR-01 chỉ có 100 triệu VND thặng dư nhưng OPS-01 cần 70 triệu, TAX-01 cần 50 triệu và PAYROLL-01 cần 40 triệu. Tổng nhu cầu là 160 triệu, thiếu 60 triệu. Không thể cấp đủ tất cả từ nguồn hiện có; phải áp dụng thứ tự ưu tiên, cấp mức tối thiểu theo nghĩa vụ, và trình phê duyệt nguồn bù còn thiếu.

## 19. Quyền phê duyệt và kiểm soát nguồn tiền

Hồ sơ lệnh sweep hoặc bù thiếu cần xác định:

| Vai trò | Quyền/trách nhiệm |
|---|---|
| Người lập dự báo | Cập nhật tiền vào, tiền ra và target theo tài khoản. |
| Người lập lệnh | Đề nghị sweep hoặc nguồn bù theo kết quả dự báo. |
| Người kiểm soát | Kiểm tra số dư nguồn, số dư đích, hạn mức, đồng tiền và ngày giá trị. |
| Người phê duyệt | Duyệt theo hạn mức tiền, loại nguồn, pháp nhân và rủi ro. |
| Người thực hiện | Gửi lệnh sau khi phê duyệt và theo dõi trạng thái. |
| Người đối soát | Đối chiếu sao kê, bút toán, trạng thái lệnh và số dư cuối ngày. |

Quyền phê duyệt có thể khác nhau theo:

- Số tiền một lệnh và tổng giá trị trong ngày.
- Chuyển nội bộ cùng pháp nhân hay chuyển giữa pháp nhân.
- Chuyển cùng đồng tiền hay có mua/bán ngoại tệ.
- Sử dụng tiền sẵn có hay sử dụng hạn mức tín dụng.
- Chuyển đến tài khoản thụ hưởng mới hay đã đăng ký.
- Lệnh thực hiện tự động theo cấu hình hay lệnh thủ công khẩn cấp.

Lệnh sử dụng thấu chi/khoản vay phải tuân theo thẩm quyền cấp tín dụng và điều kiện giải ngân; phê duyệt sweep từ tiền sẵn có không thay thế phê duyệt khoản vay.

## 20. Ngày giá trị, cut-off và lịch ngân hàng

Một lệnh sweep có thể được phê duyệt hôm nay nhưng tiền chỉ đến tài khoản đích vào ngày làm việc kế tiếp. Dự báo phải tính:

- Giờ cut-off của ngân hàng nguồn và ngân hàng đích.
- Ngày nghỉ tại cả hai ngân hàng và nơi thanh toán.
- Thời gian xử lý chuyển khoản nội bộ/liên ngân hàng.
- Ngày giá trị của tiền vào và tiền ra.
- Giờ chạy sweep tự động.
- Khả năng lệnh bị giữ để kiểm tra hoặc xác minh.
- Phí chuyển tiền và đồng tiền thanh toán.

Nếu tài khoản OPS-01 cần tiền trước 15:00 nhưng lệnh chuyển từ ngân hàng khác được tạo sau cut-off, không thể coi số tiền đó đã sẵn sàng. Phải dùng nguồn đến kịp hoặc có phương án dự phòng đã được phê duyệt.

## 21. Đồng tiền và rủi ro tỷ giá

Nếu tài khoản nguồn và tài khoản đích khác đồng tiền:

- Xác định đồng tiền target của từng tài khoản.
- Xác định tỷ giá mua/bán và thời điểm khóa tỷ giá.
- Xác định phí và bên chịu phí.
- Xác định số tiền ròng thực đến tài khoản đích.
- Xác định ngày giá trị của giao dịch ngoại tệ.
- Kiểm tra hạn mức giao dịch ngoại hối và quyền phê duyệt.
- Đối chiếu chênh lệch tỷ giá sau khi giao dịch hoàn tất.

Không lấy số tiền VND ở tài khoản nguồn bằng số tiền USD ở tài khoản đích theo tỷ lệ cố định nếu chưa có tỷ giá giao dịch. Target phải được so sánh cùng đồng tiền; nếu cần quy đổi để báo cáo tập đoàn, dùng tỷ giá báo cáo riêng và không thay thế số dư thực tế của tài khoản.

## 22. Bút toán khi sweep giữa hai tài khoản cùng pháp nhân

Trong tình huống Minh Phát, chuyển 110 triệu VND từ HDR-01 sang OPS-01:

| Bút toán tại sổ kế toán pháp nhân | Nợ | Có |
|---|---:|---:|
| Ghi tăng tiền tại OPS-01 | Tiền gửi ngân hàng – OPS-01: 110.000.000 | — |
| Ghi giảm tiền tại HDR-01 | — | Tiền gửi ngân hàng – HDR-01: 110.000.000 |

Đây là điều chuyển giữa hai tài khoản của cùng một pháp nhân. Tổng tiền gửi ngân hàng của pháp nhân không tăng hoặc giảm do sweep; chỉ thay đổi vị trí tiền.

Khi thanh toán 210 triệu VND nghĩa vụ đã cam kết từ OPS-01:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Tất toán khoản phải trả | Phải trả nhà cung cấp/chi phí/nghĩa vụ tương ứng: 210.000.000 | — |
| Ghi giảm tiền tại ngân hàng | — | Tiền gửi ngân hàng – OPS-01: 210.000.000 |

Tài khoản Nợ thực tế phụ thuộc nghĩa vụ đã ghi nhận trước đó; ví dụ chỉ minh họa tác động giảm tiền và tất toán khoản phải trả.

## 23. Bút toán khi sử dụng thấu chi hoặc khoản vay

Nếu HDR-01 không đủ tiền và ngân hàng cho phép OPS-01 sử dụng thêm 20 triệu VND thấu chi, giả định khoản tín dụng được giải ngân và ghi Có vào tài khoản tiền gửi trước khi thanh toán:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Ghi nhận tiền được cấp vào tài khoản | Tiền gửi ngân hàng – OPS-01: 20.000.000 | — |
| Ghi nhận dư nợ thấu chi | — | Vay/thấu chi ngân hàng: 20.000.000 |

Nếu thấu chi được sử dụng trực tiếp để ngân hàng thanh toán một nghĩa vụ mà không ghi Có tiền vào tài khoản tiền gửi trước, bút toán ở sổ khách hàng có thể là Nợ khoản phải trả/chi phí/nghĩa vụ tương ứng và Có dư nợ thấu chi. Nếu hệ thống thể hiện thấu chi bằng số dư âm trên tài khoản thanh toán, phần âm được phân loại thành dư nợ thấu chi theo chính sách tài khoản. Không ghi nhận cả hai cách cho cùng một lần sử dụng vốn.

Trong phương án giải ngân vào tài khoản tiền gửi, khi OPS-01 thanh toán, số dư tiền giảm và dư nợ thấu chi vẫn còn cho đến khi được hoàn trả. Với phương án ngân hàng thanh toán trực tiếp, nghĩa vụ vay được ghi nhận cùng giao dịch chi theo cơ chế tài khoản. Trong cả hai trường hợp, hạn mức khả dụng giảm 20 triệu VND theo điều khoản.

Lãi thấu chi được ghi nhận theo dư nợ và ngày giá trị thực tế:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Ghi nhận lãi phải trả | Chi phí lãi vay | Lãi vay phải trả/tiền gửi ngân hàng |

Nếu khoản vay được giải ngân trực tiếp vào tài khoản trung tâm rồi chuyển sang tài khoản vận hành, phải lưu hai giao dịch liên kết và bảo đảm không ghi nhận hai lần dư nợ vay.

## 24. Cash pooling giữa các pháp nhân

Nếu tài khoản nguồn và tài khoản đích thuộc hai pháp nhân khác nhau, việc điều chuyển tiền có thể tạo khoản phải thu/phải trả nội bộ, khoản vay liên công ty hoặc giao dịch thanh toán tập trung. Cần xác định:

- Pháp nhân nào sở hữu tiền trước và sau giao dịch.
- Cơ sở pháp lý và hợp đồng pooling/cho vay nội bộ.
- Lãi suất nội bộ, phí và kỳ hạn nếu có.
- Giới hạn giao dịch liên công ty và phê duyệt.
- Quy định về ngoại hối, thuế, giao dịch liên kết và chuyển tiền xuyên biên giới.
- Cách ghi nhận công nợ và đối chiếu giữa hai pháp nhân.

Ví dụ pháp nhân A chuyển 110 triệu VND cho pháp nhân B theo thỏa thuận cho vay nội bộ:

| Sổ pháp nhân | Nợ | Có |
|---|---:|---:|
| A: ghi nhận khoản cho vay nội bộ | Phải thu nội bộ từ B: 110.000.000 | Tiền gửi ngân hàng: 110.000.000 |
| B: nhận tiền vay nội bộ | Tiền gửi ngân hàng: 110.000.000 | Phải trả nội bộ cho A: 110.000.000 |

Khi hợp nhất báo cáo tập đoàn, khoản phải thu/phải trả nội bộ có thể được loại trừ theo chính sách hợp nhất; nhưng tại sổ riêng của từng pháp nhân vẫn phải có số dư và chứng từ phù hợp. Không ghi nhận giao dịch này như sweep cùng pháp nhân.

## 25. Phân biệt retry cùng lệnh sweep với hai lệnh chuyển tiền hợp lệ

Một lệnh sweep hoặc thanh toán có thể bị gửi lại do timeout, mất phản hồi hoặc nhận thông báo lặp. Ngân hàng phải tra cứu lệnh gốc trước khi tạo lệnh mới.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập hợp lệ |
|---|---|---|
| Mã chỉ thị gốc | Cùng mã chỉ thị hoặc khóa nghiệp vụ gốc. | Hai chỉ thị riêng. |
| Mục đích | Một nhu cầu chuyển tiền được gửi lại. | Hai nhu cầu thanh toán/sweep riêng. |
| Tài khoản nguồn | Có thể cùng một tài khoản. | Có thể cùng một tài khoản. |
| Người thụ hưởng/tài khoản đích | Thường trùng, nhưng phải đối chiếu mã gốc. | Có thể giống hoặc khác. |
| Phê duyệt | Một phê duyệt cho chỉ thị gốc; retry trả trạng thái gốc. | Mỗi lệnh đáp ứng quyền và giới hạn phê duyệt riêng. |
| Ghi Nợ tài khoản | Tối đa một lần cho cùng lệnh gốc. | Mỗi lệnh ghi Nợ một lần nếu đủ tiền và hợp lệ. |
| Tác động target | Chỉ cập nhật theo một lần chuyển tiền thực tế. | Cập nhật theo tổng hai giao dịch độc lập. |

Ví dụ tài khoản OPS-01 có 100 triệu VND khả dụng:

| Lệnh | Mục đích | Số tiền |
|---|---|---:|
| PAY-101 | Thanh toán hóa đơn nhà cung cấp A | 20.000.000 VND |
| PAY-102 | Thanh toán hóa đơn nhà cung cấp B | 30.000.000 VND |

Hai lệnh có chứng từ, người thụ hưởng và phê duyệt riêng. Ngân hàng ghi Nợ OPS-01 hai lần, tổng 50 triệu VND, số dư còn 50 triệu VND. Đây là hai lệnh hợp lệ dù cùng trừ một tài khoản.

Nếu PAY-101 đã ghi Nợ thành công nhưng phản hồi timeout, gửi lại PAY-101 chỉ được tra cứu và trả kết quả gốc; không ghi Nợ thêm 20 triệu VND. Không kết luận hai lệnh trùng chỉ vì cùng tài khoản nguồn; phải xét chỉ thị, nghĩa vụ, người thụ hưởng, số tiền và mã tham chiếu.

## 26. Nhiều lệnh đồng thời trên cùng tài khoản

Khi hai hoặc nhiều lệnh cùng sử dụng một tài khoản nguồn, tổng số tiền phải được kiểm tra theo số dư khả dụng và các khoản giữ chỗ đã có. Ví dụ tài khoản có 100 triệu VND khả dụng, hai lệnh 70 triệu và 50 triệu đến gần như đồng thời:

- Không thể chấp nhận cả hai nếu tổng 120 triệu VND vượt số dư khả dụng và không có hạn mức thấu chi được phép.
- Nếu lệnh 70 triệu được giữ chỗ trước, lệnh 50 triệu chỉ còn tối đa 30 triệu có thể sử dụng từ số dư ban đầu.
- Nếu cả hai lệnh được xử lý đồng thời, kết quả phải tương đương một thứ tự tuần tự hợp lệ; không được để cả hai cùng đọc số dư 100 triệu rồi cùng ghi Nợ.
- Nếu một lệnh bị từ chối, phải giải phóng giữ chỗ tương ứng và cập nhật projected balance.

Thứ tự ưu tiên có thể dựa trên thời điểm nhận, mức ưu tiên thanh toán, ngày đến hạn hoặc chính sách ngân quỹ. Quy tắc phải được xác định trước và nhất quán giữa kênh ngân hàng điện tử, host-to-host và lệnh sweep tự động.

## 27. Xử lý timeout và trạng thái chuyển tiền chưa rõ

Timeout không đồng nghĩa lệnh thất bại. Khi chưa rõ lệnh đã được ghi Nợ hay tiền đã đến tài khoản đích:

1. Tra cứu mã lệnh gốc, tài khoản nguồn, tài khoản đích, số tiền và ngày giá trị.
2. Kiểm tra trạng thái chấp nhận, giữ chỗ, ghi Nợ và thông báo thanh toán.
3. Kiểm tra sao kê tài khoản nguồn và tài khoản đích.
4. Kiểm tra mã tham chiếu liên ngân hàng hoặc mã giao dịch nội bộ.
5. Xác định tiền đã bị ghi Nợ, đang trên đường chuyển hay đã bị trả về.
6. Nếu thành công, cập nhật target và trả trạng thái gốc; không gửi lại.
7. Nếu thất bại rõ ràng, giải phóng giữ chỗ và cho phép tạo lại theo quy tắc.
8. Nếu chưa rõ, giữ trạng thái pending và không tạo lệnh mới cho cùng chỉ thị.

Nếu tài khoản nguồn đã bị ghi Nợ nhưng tài khoản đích chưa được ghi Có, khoản tiền phải được theo dõi trong trạng thái chuyển tiền đang đi/clearing. Không tính tiền đó vừa còn ở nguồn vừa đã có ở đích. Nếu tiền bị trả về, cập nhật số dư và target theo ngày giá trị thực tế.

## 28. Sai lệch giữa dự báo và thực tế

Cuối ngày, so sánh số dư dự báo với số dư thực tế:

\[
\text{Sai lệch dự báo}
= \text{Số dư thực tế cuối ngày}
- \text{Số dư dự báo trước điều chỉnh}
\]

Phân loại sai lệch theo nguyên nhân:

- Khoản thu đến muộn hoặc không đến.
- Khoản chi phát sinh ngoài dự báo.
- Giao dịch bị từ chối hoặc trả về.
- Phí ngân hàng hoặc chênh lệch tỷ giá.
- Ngày giá trị khác dự kiến.
- Lệnh bị giữ chỗ nhưng chưa hạch toán.
- Dữ liệu bị trùng hoặc bị bỏ sót.
- Lệnh sweep bị timeout/chưa rõ kết quả.

Sai lệch phải được gắn với giao dịch hoặc nhóm nguyên nhân, người xử lý và thời hạn xử lý. Không chỉ sửa target để làm cho báo cáo cuối ngày khớp mà không xử lý nguyên nhân sai lệch.

## 29. Đối soát cuối ngày

Đối soát tối thiểu gồm:

- Số dư sổ cái và số dư khả dụng từng tài khoản.
- Target, minimum, maximum và ngưỡng sweep có hiệu lực.
- Danh sách tiền vào đã ghi Có, tiền vào xác nhận và tiền vào pending.
- Danh sách tiền ra đã hạch toán, giữ chỗ, được phê duyệt và chưa gửi.
- Lệnh sweep giữa tài khoản nguồn/đích và mã tham chiếu.
- Tổng tiền chuyển ra không vượt surplus của tài khoản nguồn.
- Tổng tiền chuyển vào và số dư cuối ngày của tài khoản đích.
- Hạn mức tín dụng được duyệt, đã sử dụng, đã giữ chỗ và còn khả dụng.
- Bút toán vay/thấu chi, lãi và phí.
- Giao dịch liên công ty và công nợ nội bộ nếu có.
- Các lệnh retry, timeout, pending, trả về và đảo.
- Chênh lệch dự báo/thực tế và người chịu trách nhiệm xử lý.

Với tình huống Minh Phát sau sweep 110 triệu VND:

| Chỉ tiêu | OPS-01 | HDR-01 |
|---|---:|---:|
| Dự báo trước sweep | -50.000.000 VND | 220.000.000 VND |
| Sweep | +110.000.000 VND | -110.000.000 VND |
| Dự báo sau sweep | 60.000.000 VND | 110.000.000 VND |
| Target | 60.000.000 VND | 100.000.000 VND |
| Chênh lệch so với target | 0 VND | +10.000.000 VND |

Tổng tiền dự báo hai tài khoản sau sweep là 170 triệu VND, bằng tổng trước sweep. Nếu tổng này không khớp, phải kiểm tra lệnh chuyển, phí, giao dịch ngoài dự kiến hoặc việc ghi nhận tiền vào/ra chưa đồng bộ.

## 30. Tải cao, độ trễ và tính đúng của số dư

Trong ngày trả lương, trả thuế hoặc cuối tháng, hàng nghìn tài khoản có thể đồng thời phát sinh tiền vào, tiền ra và yêu cầu sweep. Đơn vị nghiệp vụ cần đặt SLA riêng cho:

- Độ trễ cập nhật số dư khả dụng sau khi ghi Có/Nợ.
- Độ trễ nhận sao kê và trạng thái chuyển tiền.
- Thời gian tính lại projected balance sau mỗi sự kiện.
- Thời gian phát hiện target gap và phát lệnh sweep.
- Thời gian phê duyệt và xử lý nguồn bù.
- Thời gian đối soát các lệnh pending/timeout.

Có thể đặt mục tiêu tham khảo cho sweep nội bộ tự động: p95 hoàn tất trong 5 giây và p99 trong 30 giây kể từ khi sự kiện đủ điều kiện được ghi nhận. Đây là SLA minh họa để đơn vị nghiệp vụ phê duyệt, không phải chuẩn chung cho mọi ngân hàng. Chuyển liên ngân hàng hoặc giao dịch ngoại tệ có thể cần ngưỡng khác.

Các yêu cầu về tính đúng:

- Không chuyển vượt số dư khả dụng của nguồn sau khi giữ lại minimum/target.
- Không cấp cùng một phần thặng dư cho nhiều tài khoản đích.
- Không dùng tiền vào pending làm nguồn chắc chắn cho lệnh đã đến hạn.
- Không tính trùng khoản giữ chỗ hoặc khoản đã hạch toán.
- Không sử dụng hạn mức tín dụng khi chưa đủ điều kiện và phê duyệt.
- Hai lệnh độc lập được ghi Nợ riêng nếu tổng số tiền và hạn mức cho phép.
- Retry cùng lệnh không tạo thêm bút toán hoặc giảm số dư lần hai.
- Dữ liệu target và balance phải dùng cùng đồng tiền, pháp nhân và ngày giá trị.
- Mọi lệnh pending phải có trạng thái, mã tham chiếu và quy trình đối soát.
- Số dư nguồn, số dư đích, sổ kế toán và sao kê ngân hàng phải khớp.

## 31. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Tiền vào dự kiến không đến | Loại khỏi nguồn chắc chắn, tính lại gap và tìm nguồn bù. |
| Tiền vào đã ghi Có nhưng bị phong tỏa | Không cộng vào số dư khả dụng. |
| Khoản chi đã giữ chỗ | Không trừ lần hai khi dự báo từ số dư khả dụng; không dùng phần đã giữ chỗ cho sweep khác. |
| Tài khoản nguồn chỉ còn minimum | Không sweep phần tiền bảo vệ. |
| Nguồn trung tâm không đủ | Phân bổ theo ưu tiên; xem xét nguồn khác hoặc phê duyệt vay. |
| Hạn mức tín dụng còn nhưng chưa đủ điều kiện giải ngân | Không tự động sử dụng; trình phê duyệt theo hợp đồng. |
| Hai lệnh cùng lúc vượt số dư | Xử lý theo thứ tự ưu tiên; từ chối/giữ chờ phần vượt. |
| Retry cùng mã lệnh | Tra cứu trạng thái gốc; không ghi Nợ lần hai. |
| Hai lệnh hợp lệ cùng trừ một tài khoản | Ghi nhận riêng nếu có chỉ thị, nghĩa vụ và phê duyệt độc lập; kiểm tra tổng tiền. |
| Lệnh chuyển liên ngân hàng sau cut-off | Dự báo tiền đến ngày làm việc kế tiếp; tìm nguồn đến kịp nếu cần. |
| Tài khoản nguồn và đích khác pháp nhân | Kiểm tra thỏa thuận pooling/cho vay nội bộ và ghi nhận công nợ. |
| Khác đồng tiền | Áp dụng tỷ giá, ngày giá trị và giới hạn ngoại hối được duyệt. |
| Lệnh bị trả về | Hoàn nhập/ghi nhận lại tiền theo ngày giá trị; tính lại target. |
| Phí ngân hàng làm số tiền nhận thiếu | Đối chiếu phí và điều khoản; bổ sung phần thiếu nếu cần. |
| Target thay đổi đột xuất | Ghi nhận người phê duyệt, thời điểm hiệu lực và lý do. |
| Dữ liệu số dư cũ | Không phát lệnh sweep dựa trên snapshot quá hạn; làm mới số dư trước khi thực hiện. |

## 32. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| OPS-01 có 120 triệu khả dụng, 40 triệu tiền vào xác nhận, 210 triệu chi cam kết, target 60 triệu | Dự báo trước sweep là âm 50 triệu; target gap 110 triệu. |
| OPS-01 minimum 30 triệu | Minimum gap là 80 triệu, khác target gap 110 triệu. |
| HDR-01 có 260 triệu, 40 triệu chi cam kết, target 100 triệu | Dự báo 220 triệu; surplus có thể chuyển 120 triệu. |
| Sweep 110 triệu từ HDR-01 sang OPS-01 | OPS-01 đạt 60 triệu; HDR-01 còn 110 triệu; tổng tiền hai tài khoản không đổi. |
| HDR-01 chỉ có surplus 90 triệu | OPS-01 đạt 40 triệu, trên minimum nhưng thấp hơn target 20 triệu; ghi nhận phần thiếu còn lại. |
| Tiền vào chưa được xác nhận | Không dùng như số dư khả dụng chắc chắn. |
| Khoản chi đã giữ chỗ | Không tính trùng khoản chi trong công thức projected balance. |
| Hạn mức thấu chi 500 triệu, đã dùng 280 triệu, giữ chỗ 70 triệu | Hạn mức còn khả dụng theo giả định là 150 triệu. |
| Sweep giữa hai tài khoản cùng pháp nhân | Ghi Nợ tài khoản nguồn, ghi Có tài khoản đích theo sổ ngân hàng; tổng tiền pháp nhân không đổi. |
| Giải ngân 20 triệu thấu chi vào tài khoản tiền gửi | Ghi tăng tiền gửi 20 triệu và tăng dư nợ thấu chi 20 triệu; hạn mức còn lại giảm tương ứng. Nếu ngân hàng thanh toán trực tiếp bằng thấu chi thì ghi nhận nghĩa vụ vay theo cơ chế tài khoản, không tạo thêm một lần tăng tiền gửi. |
| Hai lệnh PAY-101 20 triệu và PAY-102 30 triệu cùng trừ OPS-01 có 100 triệu | Ghi Nợ hai lần, tổng 50 triệu, số dư còn 50 triệu. |
| PAY-101 bị gửi lại sau timeout | Tra cứu mã gốc; không ghi Nợ thêm 20 triệu. |
| Hai lệnh 70 triệu và 50 triệu cùng yêu cầu từ tài khoản có 100 triệu | Không để tổng ghi Nợ vượt 100 triệu nếu không có hạn mức được phép. |
| Lệnh sweep liên ngân hàng sau cut-off | Không coi tiền đã đến tài khoản đích trong ngày nếu ngày giá trị là ngày sau. |
| Cash pool giữa hai pháp nhân | Ghi nhận khoản phải thu/phải trả nội bộ theo hợp đồng, không coi là điều chuyển cùng pháp nhân. |
| Đối soát cuối ngày | Số dư, sweep, hạn mức, bút toán và sao kê khớp hoặc có sai lệch truy nguyên được. |

Duy trì số dư mục tiêu đúng khi doanh nghiệp dự báo được số dư khả dụng tại đúng thời điểm, phân biệt target với minimum, xác định chính xác phần thiếu hoặc thừa, chỉ sử dụng nguồn tiền/hạn mức đã được phép và giữ lại vùng đệm cho tài khoản nguồn. Sweep nội bộ không làm tăng tổng tiền của cùng pháp nhân; sử dụng thấu chi hoặc khoản vay làm tăng dư nợ và chi phí vốn. Hai lệnh độc lập có thể cùng ghi Nợ một tài khoản nếu mỗi lệnh có nghĩa vụ và phê duyệt riêng; retry cùng lệnh không được tạo lần ghi Nợ thứ hai. Cuối ngày, số dư, bút toán, hạn mức và trạng thái lệnh phải đối soát được.
