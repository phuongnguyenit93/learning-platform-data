# Tập trung số dư về tài khoản đầu mối theo thỏa thuận

Tập trung số dư là dịch vụ ngân hàng cho phép doanh nghiệp điều chuyển tiền từ các tài khoản tham gia về một tài khoản đầu mối (header/master account) theo lịch và quy tắc đã thỏa thuận. Mục đích thường là gom thanh khoản để quản lý tập trung, giảm tiền nhàn rỗi phân tán, hỗ trợ thanh toán tập trung và theo dõi nhu cầu vốn của các đơn vị trong cùng nhóm.

Ngân hàng không được hiểu việc “tập trung số dư” là tự động lấy toàn bộ tiền trên mọi tài khoản có cùng chủ sở hữu hoặc cùng nhóm doanh nghiệp. Mỗi tài khoản nguồn, tài khoản đầu mối, pháp nhân sở hữu, chiều chuyển, số dư tối thiểu, hạn mức, thời điểm chạy và cách xử lý thiếu/thừa phải được xác định trong thỏa thuận. Giao dịch sweep chỉ được thực hiện khi tài khoản và người ra lệnh có quyền, tiền đủ điều kiện sử dụng, hạn mức còn đủ và các điều kiện pháp lý/kiểm soát đã đạt.

## 1. Tập trung số dư và giao dịch sweep là gì?

Tập trung số dư (cash concentration) là mô hình điều chuyển tiền vật lý từ một hoặc nhiều tài khoản tham gia về tài khoản đầu mối. Giao dịch chuyển tiền làm thay đổi số dư trên tài khoản nguồn và tài khoản đầu mối; mỗi lần chuyển phải có mã giao dịch, ngày giá trị, bút toán và trạng thái riêng.

| Thuật ngữ | Ý nghĩa nghiệp vụ |
|---|---|
| Tài khoản nguồn/participant account | Tài khoản của đơn vị tham gia, được đưa vào phạm vi sweep. |
| Tài khoản đầu mối/header account | Tài khoản nhận tiền tập trung và thường được bộ phận ngân quỹ quản lý. |
| Pool/cash pool | Nhóm tài khoản cùng chịu một bộ quy tắc tập trung số dư. |
| Sweep | Lệnh chuyển tiền tự động hoặc theo yêu cầu để đưa số dư về mức mục tiêu. |
| Sweep-in | Chuyển tiền từ tài khoản nguồn vào tài khoản đầu mối. |
| Sweep-out/top-up | Chuyển tiền từ tài khoản đầu mối sang tài khoản nguồn để bổ sung thiếu hụt theo thỏa thuận. |
| Cut-off | Thời điểm chốt dữ liệu và nhận lệnh cho một chu kỳ sweep. |
| Target balance | Số dư mục tiêu cần giữ lại ở tài khoản nguồn sau sweep. |
| Threshold | Ngưỡng kích hoạt sweep hoặc ngưỡng số dư cần duy trì; phải xác định rõ cách áp dụng. |
| Sweep cycle | Một chu kỳ xử lý có ngày kinh doanh, giờ chạy, phạm vi tài khoản và mã định danh riêng. |

Với physical cash pooling, tiền thực sự được chuyển giữa các tài khoản. Một số ngân hàng cung cấp notional pooling, trong đó số dư các tài khoản được tính gộp để tính lãi/đánh giá thanh khoản nhưng không chuyển tiền vật lý. Hai dịch vụ có cơ chế số dư, quyền, phí và rủi ro khác nhau; không dùng quy tắc hạch toán của notional pooling cho giao dịch sweep vật lý.

## 2. Mục tiêu nghiệp vụ và phạm vi dịch vụ

Doanh nghiệp có thể dùng sweep để tập trung tiền thu bán hàng, tiền từ các đơn vị thành viên hoặc số dư cuối ngày; sau đó bộ phận ngân quỹ dùng tài khoản đầu mối để thanh toán nhà cung cấp, thuế, lương hoặc điều phối vốn nội bộ.

| Mục tiêu | Quy tắc nghiệp vụ cần xác định |
|---|---|
| Gom tiền nhàn rỗi | Số tiền nào được phép chuyển; số dư tối thiểu nào phải để lại cho hoạt động hàng ngày. |
| Quản lý thanh khoản tập trung | Tài khoản đầu mối nào nhận tiền; ai được xem và điều phối tiền. |
| Bổ sung tiền cho đơn vị | Có cho phép sweep-out khi tài khoản nguồn thiếu tiền không; điều kiện và thứ tự ưu tiên là gì. |
| Giảm chi phí vốn | Cách tính lãi, phí và chi phí điều chuyển; có phát sinh khoản vay nội bộ giữa pháp nhân không. |
| Kiểm soát tiền của công ty con | Quyền của chủ tài khoản, nghị quyết/ủy quyền và phạm vi ngân hàng được phép thực hiện. |
| Đối chiếu tập trung | Báo cáo phải chỉ ra tài khoản nguồn, số tiền, tài khoản đầu mối, ngày giá trị và chu kỳ. |

Phạm vi phải nêu rõ các tài khoản tham gia, loại tiền, pháp nhân, tần suất, chiều sweep, mức giữ lại, hạn mức và phương thức xử lý ngoại lệ. Không mặc định tất cả tài khoản thanh toán của tập đoàn đều tham gia.

## 3. Cấu trúc tài khoản trong một pool

Một pool có thể gồm một tài khoản đầu mối và nhiều tài khoản nguồn. Cần xác định mối quan hệ giữa chủ tài khoản, đơn vị sử dụng tiền và pháp nhân chịu nghĩa vụ.

| Thành phần | Thông tin cần quản lý |
|---|---|
| Tập đoàn/nhóm doanh nghiệp | Mã nhóm, phạm vi công ty mẹ/công ty con và cơ sở tham gia. |
| Pháp nhân sở hữu | Tên pháp nhân, mã khách hàng, người đại diện và quyền đối với từng tài khoản. |
| Tài khoản đầu mối | Số tài khoản, đồng tiền, chủ tài khoản, trạng thái và người quản lý ngân quỹ. |
| Tài khoản nguồn | Số tài khoản, pháp nhân sở hữu, loại tiền, số dư tối thiểu và quy tắc sweep. |
| Pool | Mã pool, ngày hiệu lực, trạng thái và các tài khoản thành viên. |
| Thỏa thuận sweep | Phạm vi, lịch, chiều chuyển, ngưỡng, hạn mức, phí/lãi và quy tắc ngoại lệ. |
| Người vận hành | Người lập, người duyệt, người quản trị và người được xem báo cáo. |

Một tài khoản nguồn chỉ được thuộc pool khi có căn cứ tham gia và được liên kết đúng. Nếu một tài khoản được yêu cầu tham gia hai pool có lịch trùng nhau, ngân hàng phải xác định thứ tự/ưu tiên hoặc từ chối cấu hình xung đột; không để hai pool cùng sử dụng một số dư ban đầu.

## 4. Phân biệt zero-balance, target-balance và threshold sweep

Các mô hình này khác nhau ở số dư được giữ lại và điều kiện kích hoạt. Thỏa thuận cần mô tả rõ công thức, không chỉ ghi tên sản phẩm.

| Mô hình | Quy tắc sau sweep | Ví dụ |
|---|---|---|
| Zero-balance sweep | Chuyển số tiền đủ điều kiện để số dư nguồn về 0, hoặc về mức giữ lại được quy định nếu tài khoản cần khoản đệm vận hành. | Số dư khả dụng 120 triệu, mức giữ lại 0: chuyển 120 triệu. |
| Target-balance sweep | Đưa số dư nguồn về một số tiền mục tiêu cụ thể. Nếu vượt mục tiêu thì sweep-in; nếu thấp hơn có thể sweep-out nếu được phép. | Số dư khả dụng 180 triệu, target 30 triệu: sweep-in 150 triệu. |
| Threshold-triggered sweep | Chỉ kích hoạt khi số dư vượt ngưỡng; cần quy định chuyển toàn bộ hay chỉ phần vượt ngưỡng. | Ngưỡng 100 triệu, số dư 160 triệu: có thể chuyển 160 triệu hoặc chỉ 60 triệu tùy thỏa thuận. |
| Periodic/manual sweep | Chạy theo giờ/lịch hoặc theo yêu cầu được duyệt. | Sweep cuối ngày hoặc sweep thủ công trước đợt thanh toán. |

Zero balance không có nghĩa phải ghi nợ vượt số dư khả dụng hoặc sử dụng thấu chi mặc định. Nếu thỏa thuận yêu cầu để lại khoản dự phòng, công thức phải coi khoản dự phòng là target/minimum balance.

## 5. Công thức xác định số tiền sweep-in

Để tránh nhầm lẫn giữa số dư sổ cái và số tiền có thể chuyển, cần tính trên số dư được phép sử dụng theo quy tắc sản phẩm.

Một công thức minh họa:

\[
\text{Sweep-in} = \min\left(\max(0, A - T), L\right)
\]

Trong đó:

- `A`: số dư khả dụng đủ điều kiện sweep tại thời điểm chốt.
- `T`: số dư mục tiêu/mức giữ lại tại tài khoản nguồn.
- `L`: hạn mức sweep-in còn lại trong chu kỳ/ngày.

Nếu không có hạn mức riêng thì `L` có thể được cấu hình đủ lớn theo thỏa thuận, nhưng hệ thống vẫn phải kiểm tra hạn mức ghi nợ, quyền và giới hạn tài khoản. Công thức trên chưa bao gồm các điều kiện như tiền bị giữ, tiền chưa quyết toán, khoản phong tỏa, giao dịch chờ hoặc số dư tối thiểu bắt buộc; các yếu tố này phải được xử lý trước khi xác định `A`.

### Ví dụ

Tài khoản nguồn có số dư sổ cái 250 triệu VND, khoản giữ 20 triệu, phong tỏa 10 triệu, khoản ghi nợ chờ 15 triệu và số dư tối thiểu theo thỏa thuận 30 triệu. Giả định các khoản giữ/phong tỏa/giao dịch chờ chưa được phản ánh trong số dư khả dụng, số dư đủ điều kiện trước target là:

\[
250 - 20 - 10 - 15 = 205\text{ triệu VND}
\]

Nếu target là 30 triệu và hạn mức sweep còn lại 200 triệu, số tiền sweep-in là:

\[
\min(205 - 30, 200) = 175\text{ triệu VND}
\]

Sau giao dịch, tài khoản nguồn còn 30 triệu theo giả định; tài khoản đầu mối tăng 175 triệu. Nếu một khoản giữ đã nằm trong số dư khả dụng do hệ thống đã trừ trước, không được trừ khoản đó lần thứ hai.

## 6. Xác định số dư đủ điều kiện sweep

Không phải mọi khoản có trong số dư sổ cái đều được chuyển. Ngân hàng phải xác định loại số dư và các khoản không được sử dụng.

| Thành phần | Cách xem xét |
|---|---|
| Số dư sổ cái | Số dư đã ghi sổ; dùng để đối chiếu, không mặc nhiên là số tiền có thể sweep. |
| Số dư khả dụng | Cơ sở chính để xem xét ghi nợ, sau khi áp dụng quy tắc sản phẩm. |
| Khoản phong tỏa | Không được chuyển nếu nằm trong phạm vi phong tỏa. |
| Khoản giữ/ủy quyền | Phải loại khỏi số dư có thể dùng nếu chưa được giải phóng. |
| Giao dịch ghi nợ chờ xử lý | Phải được tính đến để tránh sweep vượt số dư thực có. |
| Tiền đến chưa quyết toán | Không đưa vào sweep-in nếu chưa có quyền sử dụng theo quy tắc thanh toán. |
| Số dư tối thiểu | Phải để lại theo thỏa thuận hoặc điều kiện tài khoản. |
| Thấu chi khả dụng | Chỉ dùng khi thỏa thuận cho phép sweep sử dụng hạn mức thấu chi. |
| Lệnh thu nợ/thuế/lương sắp đến hạn | Có thể cần giữ lại theo lịch thanh toán đã đăng ký. |

Nếu hệ thống tài khoản đã tính các khoản giữ vào số dư khả dụng, sweep engine phải dùng đúng số dư đó và không trừ lần nữa. Cần định nghĩa nguồn dữ liệu số dư duy nhất và thời điểm chốt cho từng chu kỳ.

## 7. Sweep một chiều và sweep hai chiều

Thỏa thuận cần xác định tài khoản nguồn chỉ chuyển tiền về đầu mối hay còn được bổ sung tiền từ đầu mối khi thiếu hụt.

| Mô hình | Chiều chuyển | Điều kiện |
|---|---|---|
| One-way sweep | Chỉ nguồn → đầu mối. | Tài khoản nguồn có tiền vượt target; không tự động bù thiếu. |
| Two-way sweep | Nguồn → đầu mối khi thừa; đầu mối → nguồn khi thiếu. | Có quyền sweep-out, hạn mức cấp vốn, số dư đầu mối đủ và thứ tự ưu tiên. |
| Sweep-in only with manual funding | Thu gom tự động; bù tiền thiếu theo lệnh riêng. | Lệnh bổ sung cần quyền và phê duyệt riêng. |
| Target maintenance | Cố gắng duy trì tài khoản nguồn ở target. | Cần quy tắc khi đầu mối không đủ tiền hoặc tài khoản nguồn bị hạn chế. |

Không suy ra quyền sweep-out từ quyền sweep-in. Việc chuyển tiền từ tài khoản đầu mối về công ty con có thể là một khoản cấp vốn nội bộ, cần thẩm quyền, hạn mức và chứng từ khác với việc gom tiền.

## 8. Quy tắc target-balance và top-up

Với target-balance, số dư nguồn sau xử lý hướng tới mức `T`. Nếu `A > T`, sweep-in phần vượt. Nếu `A < T`, chỉ sweep-out phần thiếu khi thỏa thuận cho phép và tài khoản đầu mối có đủ số dư khả dụng.

Ví dụ: target của tài khoản X là 50 triệu VND.

| Số dư đủ điều kiện trước sweep | Hành động | Số tiền | Số dư nguồn sau xử lý |
|---:|---|---:|---:|
| 140 triệu | Sweep-in | 90 triệu | 50 triệu |
| 50 triệu | Không chuyển | 0 | 50 triệu |
| 25 triệu, two-way được phép và đầu mối đủ tiền | Sweep-out | 25 triệu | 50 triệu |
| 25 triệu, one-way | Không tự bù | 0 | 25 triệu |

Nếu đầu mối chỉ có 10 triệu trong khi nguồn thiếu 25 triệu, cách xử lý phải được quy định: cấp 10 triệu một phần, không chuyển gì, hoặc ưu tiên tài khoản nguồn theo danh sách. Không tự ghi nhận nguồn đã đạt target khi chỉ chuyển được một phần.

## 9. Quy tắc threshold

“Threshold” có thể được dùng theo hai nghĩa khác nhau; thỏa thuận phải chọn một cách rõ ràng.

| Cách hiểu | Quy tắc | Ví dụ ngưỡng 100 triệu, số dư 160 triệu |
|---|---|---|
| Trigger threshold | Khi số dư vượt 100 triệu, chuyển toàn bộ số dư hoặc đưa về target khác. | Có thể chuyển 160 triệu nếu target bằng 0. |
| Excess threshold | Chỉ chuyển phần vượt 100 triệu và giữ lại 100 triệu. | Chuyển 60 triệu. |

Nếu số dư đúng bằng ngưỡng, cần xác định có kích hoạt hay không (`>` hay `>=`). Nếu số dư dao động quanh ngưỡng, có thể cần ngưỡng kích hoạt và ngưỡng dừng khác nhau để tránh sweep liên tục; các mức này phải được thể hiện trong hợp đồng/cấu hình được duyệt.

## 10. Điều kiện tham gia pool và quyền của từng pháp nhân

Tập trung tiền có thể liên quan nhiều pháp nhân trong cùng nhóm. Ngân hàng cần xác nhận ai sở hữu tài khoản, ai có quyền ra lệnh và cơ sở cho phép chuyển tiền giữa các pháp nhân.

| Nội dung | Bằng chứng/kiểm tra |
|---|---|
| Chủ tài khoản nguồn | Hồ sơ mở tài khoản và người đại diện có thẩm quyền. |
| Chủ tài khoản đầu mối | Pháp nhân sở hữu, người quản lý và quyền nhận tiền. |
| Chấp thuận tham gia | Hợp đồng/thỏa thuận sweep và chấp thuận của từng chủ tài khoản cần thiết. |
| Quyền điều chuyển | Phạm vi ngân hàng được phép ghi nợ, chuyển tiền và xử lý khi có thay đổi. |
| Quan hệ giữa các pháp nhân | Cơ sở pháp lý, thỏa thuận tài trợ nội bộ, bảo lãnh hoặc cơ chế ghi nhận công nợ nếu cần. |
| Thẩm quyền doanh nghiệp | Nghị quyết, quyết định, ủy quyền, hạn mức và người ký. |
| Nghĩa vụ thuế/kế toán | Cách ghi nhận khoản phải thu/phải trả nội bộ, lãi và phí theo quy định áp dụng. |

Không mặc định công ty mẹ có quyền rút tiền của công ty con chỉ vì có quan hệ sở hữu. Nếu sweep làm phát sinh khoản cho vay/ứng vốn giữa các pháp nhân, cần hồ sơ và cách ghi nhận phù hợp; ngân hàng phải xác định rõ vai trò của mình trong việc thực hiện và cung cấp báo cáo.

## 11. Nội dung bắt buộc trong thỏa thuận sweep

Thỏa thuận cần đủ chi tiết để ngân hàng có thể tính đúng số tiền, xác định quyền, xử lý ngoại lệ và giải thích từng giao dịch.

| Nhóm điều khoản | Nội dung cần ghi |
|---|---|
| Phạm vi pool | Mã pool, tài khoản nguồn, tài khoản đầu mối, chủ tài khoản và đồng tiền. |
| Mô hình sweep | Zero balance, target, threshold, one-way/two-way hoặc kết hợp. |
| Công thức | Số dư dùng tính, số tiền giữ lại, cách xác định phần vượt/thiếu. |
| Lịch chạy | Tần suất, ngày kinh doanh, giờ, cut-off và múi giờ. |
| Hạn mức | Mỗi lần, mỗi tài khoản, tổng pool, tổng ngày và giới hạn sweep-out. |
| Thứ tự | Thứ tự xử lý tài khoản nguồn khi hạn mức/tiền đầu mối không đủ. |
| Phí và lãi | Phí sweep, phí chuyển tiền, lãi trên số dư và cách phân bổ nội bộ. |
| Thấu chi | Có/không dùng thấu chi; hạn mức, thứ tự sử dụng và lãi/phí. |
| Xử lý ngoại lệ | Tài khoản khóa, phong tỏa, thiếu số dư, lỗi, timeout, ngày nghỉ và giao dịch chờ. |
| Quyền thay đổi | Người được yêu cầu thêm/bớt tài khoản, đổi target, dừng pool hoặc thu hồi ủy quyền. |
| Hiệu lực | Ngày bắt đầu, ngày kết thúc, thời gian báo trước và xử lý lệnh đang chờ. |
| Báo cáo/đối soát | Nội dung file, mã giao dịch, thời điểm, số dư trước/sau và quy trình tra soát. |

Nếu có thay đổi tài khoản hoặc target, cần quản lý phiên bản và thời điểm hiệu lực. Không dùng một cấu hình mới cho các giao dịch có ngày giá trị thuộc phiên bản cũ nếu không có căn cứ.

## 12. Lịch sweep, cut-off và ngày nghỉ

Sweep có thể chạy nhiều lần trong ngày, cuối ngày hoặc theo lịch riêng. Mỗi chu kỳ cần có thời điểm chốt số dư và quy tắc giao dịch đến sau cut-off.

| Quy tắc lịch | Câu hỏi cần xác định |
|---|---|
| Intraday sweep | Chạy mấy lần/ngày; có cho phép nhiều lần trên cùng tài khoản không? |
| End-of-day sweep | Chốt sau khi nào; giao dịch nào phải được ghi nhận trước khi tính số dư? |
| Ngày nghỉ/cuối tuần | Chạy, bỏ qua hay dời sang ngày làm việc kế tiếp? |
| Ngày lễ khác nhau giữa pháp nhân | Dùng lịch ngân hàng, lịch quốc gia hay lịch của pháp nhân nào? |
| Múi giờ | Mốc cut-off dùng giờ địa phương hay giờ của ngân hàng đầu mối? |
| Giao dịch sau cut-off | Thuộc chu kỳ tiếp theo hay được xử lý ngoại lệ? |
| Tài khoản mới tham gia | Bắt đầu sweep từ ngày hiệu lực nào? |
| Dừng pool | Có dừng ngay hay sau khi xử lý xong các lệnh đã tiếp nhận? |

Ví dụ: sweep cuối ngày chạy lúc 17:00. Khoản ghi có 50 triệu được nhận sau cut-off và chưa có ngày giá trị trong ngày. Không tự đưa khoản này vào sweep 17:00; phải áp dụng quy tắc ngày giá trị và chu kỳ tiếp theo. Nếu tiền có ngày giá trị trong ngày nhưng thông tin cập nhật đến muộn, cần xử lý theo chính sách late posting và đối soát, không tạo hai lần sweep.

## 13. Thứ tự xử lý nhiều tài khoản nguồn

Khi nhiều tài khoản cùng tham gia, ngân hàng cần xác định tài khoản nào được xử lý trước, nhất là khi tài khoản đầu mối có hạn mức nhận, tổng pool có giới hạn hoặc nguồn cần giữ tiền vận hành.

| Cách sắp xếp | Cách áp dụng |
|---|---|
| Theo thứ tự cố định | Xử lý theo danh sách tài khoản được doanh nghiệp chỉ định. |
| Theo mức ưu tiên | Tài khoản ưu tiên cao được xử lý trước; phải có thứ tự và lý do. |
| Theo tỷ lệ | Phân bổ hạn mức sweep theo tỷ lệ/nhóm tài khoản nếu thỏa thuận quy định. |
| Theo mức vượt target | Tài khoản có số dư vượt target lớn hơn được xử lý trước hoặc theo thứ tự khác được xác nhận. |
| Theo loại tiền/nhóm | Xử lý từng pool/đồng tiền độc lập. |

Ví dụ: tài khoản đầu mối chỉ còn khả năng nhận thêm 100 triệu theo hạn mức pool. Nguồn A có thể chuyển 80 triệu, nguồn B 70 triệu. Nếu A ưu tiên trước, A chuyển 80 triệu và B chỉ chuyển tối đa 20 triệu nếu cho phép sweep một phần. Nếu không cho phép một phần, B bị bỏ qua và báo ngoại lệ. Không được chuyển tổng 150 triệu vượt hạn mức.

## 14. Hạn mức sweep và kiểm soát số dư đầu mối

Hạn mức có thể áp dụng ở nhiều cấp. Cần kiểm tra đồng thời hạn mức ghi nợ nguồn, hạn mức ghi có đầu mối, hạn mức pool và hạn mức theo chu kỳ.

| Loại hạn mức | Ý nghĩa |
|---|---|
| Mỗi lần sweep | Số tiền tối đa cho một lệnh chuyển. |
| Tài khoản nguồn/ngày | Tổng số tiền được chuyển từ một nguồn trong ngày. |
| Tài khoản đầu mối/ngày | Tổng số tiền được nhận hoặc chuyển đi trong ngày. |
| Tổng pool | Tổng giá trị sweep của tất cả tài khoản tham gia. |
| Sweep-out | Giới hạn cấp tiền từ đầu mối sang nguồn. |
| Số dư tối thiểu đầu mối | Khoản phải giữ lại để đáp ứng thanh toán tập trung. |
| Hạn mức thấu chi | Mức âm được phép nếu thỏa thuận cho phép sử dụng. |

Nếu đầu mối cần giữ lại 200 triệu để thanh toán lương, sweep-out không được làm số dư khả dụng xuống dưới mức này trừ khi có phê duyệt ngoại lệ. Hạn mức pool không thay thế kiểm tra số dư khả dụng thực tế.

## 15. Sử dụng thấu chi trong sweep

Thấu chi có thể xuất hiện ở tài khoản nguồn hoặc tài khoản đầu mối. Không mặc định sweep được phép tạo dư nợ thấu chi.

| Tình huống | Quy tắc cần xác định |
|---|---|
| Nguồn có số dư âm | Có được sweep-out tiếp hoặc dùng hạn mức thấu chi để duy trì target không? |
| Nguồn có số dư dương nhưng bị giữ | Chỉ dùng phần khả dụng; không dùng phần bị giữ. |
| Đầu mối thiếu tiền cho sweep-out | Không chuyển nếu không có hạn mức/nguồn cấp vốn được phép. |
| Đầu mối có thấu chi | Có được dùng thấu chi để cấp vốn cho các nguồn không; ai phê duyệt? |
| Nhiều nguồn cùng yêu cầu top-up | Áp dụng thứ tự ưu tiên và giới hạn tổng; không vượt hạn mức đầu mối. |

Ví dụ: đầu mối có số dư khả dụng 300 triệu, mức giữ lại 100 triệu và hạn mức sweep-out còn 150 triệu. Tổng nhu cầu top-up của các nguồn là 250 triệu. Số tiền có thể cấp tối đa là 150 triệu theo hạn mức, đồng thời không làm số dư đầu mối thấp hơn 100 triệu. Cách chia 150 triệu giữa các nguồn phải theo thứ tự/tỷ lệ trong thỏa thuận.

## 16. Đồng tiền và chuyển đổi ngoại tệ

Pool thường được thiết lập theo từng đồng tiền. Nếu tài khoản nguồn và đầu mối khác đồng tiền, cần xác định dịch vụ có hỗ trợ chuyển đổi hay phải dùng pool riêng.

| Tình huống | Kiểm soát |
|---|---|
| Cùng đồng tiền | Chuyển đúng số tiền, không phát sinh quy đổi. |
| Khác đồng tiền, không hỗ trợ FX | Không thực hiện sweep; báo tài khoản không phù hợp pool. |
| Khác đồng tiền, có FX | Xác định tỷ giá, nguồn tỷ giá, thời điểm, phí và số tiền nhận. |
| Tỷ giá thay đổi trong ngày | Xác định thời điểm khóa tỷ giá cho từng lệnh. |
| Ngày nghỉ thị trường FX | Áp dụng quy tắc không chạy/dùng tỷ giá được phép; không tự suy diễn. |
| Chênh lệch làm tròn | Ghi nhận theo chính sách và hiển thị trong báo cáo. |

Không cộng trực tiếp số dư USD và VND để xác định target chung nếu chưa quy đổi theo phương pháp được thỏa thuận. Nếu có chuyển đổi, số tiền ghi nợ nguồn, số tiền ghi có đầu mối, tỷ giá và phí phải khớp nhau.

## 17. Lãi, phí và ghi nhận khoản điều chuyển nội bộ

Tập trung tiền có thể làm phát sinh lãi trên tài khoản đầu mối, phí sweep và quan hệ phải thu/phải trả nội bộ giữa các pháp nhân. Cần xác định ngân hàng chỉ thực hiện chuyển tiền hay còn cung cấp cơ chế tính lãi/tài trợ nội bộ.

| Nội dung | Cần xác định |
|---|---|
| Lãi tiền gửi đầu mối | Pháp nhân nào được hưởng; cách phân bổ về các đơn vị nguồn. |
| Lãi trên số dư nguồn | Có tiếp tục tính trên tài khoản nguồn sau khi sweep không? |
| Lãi nội bộ | Có tính lãi giữa pháp nhân nguồn và pháp nhân đầu mối; mức và kỳ tính nào? |
| Phí sweep | Thu theo lệnh, tài khoản, pool hoặc gói dịch vụ; bên nào chịu phí? |
| Phí chuyển tiền | Có thu cho từng lần sweep hay miễn theo gói? |
| Phí FX | Ai chịu và khấu trừ ở bước nào? |
| Thuế/kế toán | Cách ghi nhận lãi, phí và khoản phải thu/phải trả giữa các pháp nhân theo quy định. |

Nếu tiền từ công ty con chuyển về công ty mẹ, doanh nghiệp có thể cần ghi nhận khoản phải thu/phải trả nội bộ hoặc khoản vay nội bộ. Ngân hàng không nên tự suy ra bản chất pháp lý/kế toán; thỏa thuận và chỉ thị khách hàng phải xác định rõ cách báo cáo và bên chịu chi phí.

## 18. Bút toán sweep-in giữa hai tài khoản cùng ngân hàng

Định khoản cụ thể phụ thuộc sơ đồ tài khoản kế toán. Ở mức nghiệp vụ, sweep-in vật lý làm giảm tiền gửi của tài khoản nguồn và tăng tiền gửi của tài khoản đầu mối với cùng số tiền, đồng tiền và ngày giá trị nếu không có phí/FX.

Ví dụ chuyển 150 triệu VND từ tài khoản nguồn S sang tài khoản đầu mối H:

```text
Nợ: Tiền gửi thanh toán của pháp nhân sở hữu tài khoản S   150.000.000
  Có: Tiền gửi thanh toán của pháp nhân sở hữu tài khoản H 150.000.000
```

Nếu có phí 10.000 VND thu riêng:

```text
Nợ: Tài khoản nguồn S                                      10.000
  Có: Thu phí dịch vụ                                      10.000
```

Không gộp phí vào số tiền sweep nếu hợp đồng quy định thu riêng. Nếu hai tài khoản thuộc hai pháp nhân khác nhau, bút toán ngân hàng phản ánh hai tài khoản tiền gửi; doanh nghiệp có thể cần bút toán nội bộ riêng để ghi nhận khoản tài trợ/điều chuyển giữa các pháp nhân.

## 19. Sweep-out/top-up và bút toán chiều ngược

Khi tài khoản đầu mối chuyển tiền bổ sung cho tài khoản nguồn, phải kiểm tra quyền sweep-out, hạn mức cấp vốn, số dư đầu mối và target của nguồn.

Ví dụ chuyển 25 triệu VND từ H về S:

```text
Nợ: Tiền gửi thanh toán của pháp nhân sở hữu tài khoản H  25.000.000
  Có: Tiền gửi thanh toán của pháp nhân sở hữu tài khoản S 25.000.000
```

Sau sweep-out, số dư khả dụng đầu mối giảm 25 triệu; số dư nguồn tăng 25 triệu. Nếu đầu mối thiếu tiền, không ghi có nguồn trước khi có căn cứ nguồn tiền/clearing hoặc hạn mức được phép. Nếu chỉ cấp được một phần, báo rõ số tiền đã cấp và số tiền thiếu.

## 20. Trạng thái giao dịch và tác động số dư

Sweep là tập hợp nhiều lệnh có thể thành công/thất bại độc lập. Trạng thái pool tổng thể không được che mất trạng thái từng tài khoản nguồn.

| Trạng thái | Tài khoản nguồn | Tài khoản đầu mối | Hạn mức |
|---|---|---|---|
| Được lập kế hoạch | Chưa đổi số dư. | Chưa đổi số dư. | Có thể chưa giữ hạn mức. |
| Đã kiểm tra điều kiện | Chưa ghi nợ; có thể giữ khoản/giữ hạn mức theo chính sách. | Chưa ghi có. | Cập nhật phần hạn mức đã giữ nếu áp dụng. |
| Đang gửi/đang xử lý | Có thể có khoản giữ hoặc trạng thái chờ ghi nợ. | Chưa chắc đã ghi có. | Theo dõi hạn mức đang sử dụng. |
| Ghi nợ nguồn thành công | Giảm số dư theo bút toán hoặc chuyển sang trạng thái clearing. | Chờ ghi có nếu chưa hoàn tất nội bộ. | Tiêu thụ hạn mức theo quy tắc. |
| Ghi có đầu mối thành công | Giao dịch hoàn tất; số dư nguồn giảm. | Số dư đầu mối tăng. | Hạn mức được chốt theo số thực hiện. |
| Thất bại trước ghi nợ | Không giảm số dư; giải phóng giữ nếu có. | Không tăng số dư. | Giải phóng phần giữ. |
| Đã ghi nợ nhưng ghi có lỗi/chưa rõ | Giữ trạng thái chờ tra soát; không chạy lại bằng mã mới. | Chưa tăng hoặc đang chờ đối chiếu. | Không tiêu thụ lần hai. |
| Đảo/hoàn | Ghi bút toán đảo có tham chiếu. | Điều chỉnh tương ứng theo trạng thái. | Khôi phục theo quy tắc. |

Với sweep nội bộ trong cùng ngân hàng, ghi nợ và ghi có thường được xử lý trong cùng giao dịch hạch toán; nếu có trạng thái không đồng bộ, cần cơ chế treo và đối soát. Không đánh dấu toàn bộ pool thành công khi một nguồn bị từ chối hoặc chưa rõ kết quả.

## 21. Nhiều tài khoản nguồn cùng sweep về một đầu mối

Khi nhiều nguồn được xử lý cùng lúc, mỗi nguồn cần có mã giao dịch riêng và tổng tiền ghi có đầu mối phải bằng tổng các lệnh nguồn thành công, sau khi tính phí/FX theo quy tắc.

Ví dụ: pool có ba tài khoản nguồn A, B, C; số tiền sweep-in lần lượt là 100 triệu, 80 triệu và 50 triệu. Nếu A và B thành công, C bị phong tỏa, tài khoản đầu mối chỉ tăng 180 triệu. Báo cáo phải chỉ ra C thất bại và số dư của C không đổi; không hiển thị pool thành công đủ 230 triệu.

Nếu đầu mối có giới hạn nhận 200 triệu, ngân hàng phải áp dụng thứ tự/tỷ lệ đã thỏa thuận. Không để ba giao dịch đồng thời cùng đọc hạn mức còn 200 triệu rồi tổng cộng ghi có 230 triệu.

## 22. Nhiều tài khoản đầu mối hoặc nhiều pool

Doanh nghiệp có thể thiết lập pool theo đơn vị, đồng tiền, vùng hoặc mục đích. Cần tránh một tài khoản nguồn bị đưa vào nhiều pool hoặc tiền bị điều chuyển nhầm giữa các tài khoản đầu mối.

| Trường hợp | Quy tắc |
|---|---|
| Một nguồn, một đầu mối | Sweep theo cấu hình duy nhất. |
| Nhiều nguồn, một đầu mối | Xác định thứ tự/tỷ lệ và giới hạn tổng. |
| Một nhóm có nhiều đầu mối | Gắn từng nguồn vào đúng pool và đầu mối; xác định quyền chuyển giữa pool nếu có. |
| Nhiều pool cùng khách hàng | Mỗi pool có đồng tiền, lịch, hạn mức và phiên bản riêng. |
| Tài khoản đổi pool | Kết thúc hiệu lực cấu hình cũ trước khi áp dụng cấu hình mới theo mốc đã duyệt. |

Không tự động bù trừ số dư giữa hai pool chỉ vì cùng CIF hoặc cùng tập đoàn. Cần thỏa thuận và quyền cụ thể cho giao dịch chéo pool.

## 23. Thay đổi cấu hình, thêm/bớt tài khoản và dừng sweep

Mọi thay đổi phải có người yêu cầu, người phê duyệt, bằng chứng chấp thuận của chủ tài khoản và thời điểm hiệu lực.

| Sự kiện | Kiểm soát |
|---|---|
| Thêm tài khoản nguồn | Xác minh chủ tài khoản, đồng tiền, quyền ghi nợ, target, hạn mức và ngày bắt đầu. |
| Thay tài khoản đầu mối | Xác minh quyền nhận tiền, cập nhật lệnh đang chờ và thông báo các bên. |
| Đổi target/threshold | Lưu giá trị cũ/mới, người duyệt và ngày hiệu lực. |
| Đổi lịch/cut-off | Xác định tác động đến chu kỳ đang chạy và lệnh đã lập. |
| Tăng/giảm hạn mức | Kiểm tra thẩm quyền doanh nghiệp và ngân hàng; áp dụng đúng thời điểm. |
| Tạm dừng pool | Dừng tạo lệnh mới; xử lý lệnh đã tiếp nhận theo trạng thái. |
| Rút tài khoản khỏi pool | Chốt giao dịch cuối, giải phóng giữ/hạn mức và cập nhật cấu hình. |
| Chấm dứt thỏa thuận | Xử lý số dư còn tập trung, phí/lãi, lệnh chờ và nghĩa vụ nội bộ. |

Không xóa cấu hình cũ vì cần truy vết giao dịch lịch sử. Khi một tài khoản bị rút khỏi pool, các giao dịch đã hoàn tất vẫn phải tra cứu được theo cấu hình tại thời điểm chạy.

## 24. Phân biệt retry một lệnh sweep với hai đợt sweep độc lập

Sweep tự động có thể được gửi lại do timeout hoặc mất phản hồi. Hai chu kỳ sweep khác nhau hoặc hai chỉ thị riêng có thể hợp lệ và cùng làm giảm số dư một tài khoản, nếu mỗi lần được tính trên số dư cập nhật và nằm trong thỏa thuận.

| Tiêu chí | Retry cùng lệnh sweep | Hai đợt sweep độc lập |
|---|---|---|
| Ý định | Một lệnh của một chu kỳ được gửi lại vì chưa rõ phản hồi. | Hai chu kỳ hoặc hai chỉ thị được xác định riêng. |
| Định danh | Cùng mã pool, tài khoản nguồn, chu kỳ, ngày kinh doanh và mã lệnh gốc. | Khác chu kỳ/mã lệnh hoặc có hai chỉ thị riêng được chấp thuận. |
| Số dư đầu vào | Dùng kết quả của lệnh gốc; không tính lại như giao dịch mới. | Chu kỳ sau đọc số dư sau khi chu kỳ trước đã cập nhật. |
| Ghi nợ/ghi có | Chỉ một lần cho cùng ý định sweep. | Có thể ghi nợ/ghi có lần thứ hai theo số dư mới và quy tắc. |
| Hạn mức | Không tiêu thụ thêm do retry. | Mỗi chu kỳ tiêu thụ hạn mức theo quy tắc. |
| Báo cáo | Một giao dịch với các lần gửi lại được ghi nhận. | Hai giao dịch có mã, thời điểm và số tiền riêng. |

Ví dụ: chu kỳ EOD ngày 15 có lệnh `POOL-A-20261215-01` chuyển 100 triệu từ tài khoản A về H. Ngân hàng đã ghi nợ và ghi có nhưng phản hồi timeout. Khi bộ điều phối gửi lại cùng mã, ngân hàng trả trạng thái lệnh gốc; không ghi nợ thêm 100 triệu. Nếu sau đó có một chu kỳ intraday được thỏa thuận và A nhận thêm 40 triệu, lệnh `POOL-A-20261215-02` có thể chuyển phần vượt target theo số dư mới; đây là đợt sweep độc lập.

Không kết luận hai lệnh trùng chỉ vì cùng tài khoản nguồn và đầu mối. Cũng không kết luận độc lập chỉ vì thời gian gửi khác nhau hoặc mã kỹ thuật khác nhau nếu hệ thống tạo mã mới cho cùng chu kỳ. Cần đối chiếu mã pool, ngày kinh doanh, chu kỳ, cấu hình, số dư trước/sau, bút toán và bằng chứng thực hiện.

## 25. Hủy, đảo và hoàn giao dịch sweep

Không phải lệnh sweep nào cũng có thể hủy. Khả năng hủy phụ thuộc trạng thái ghi nợ/ghi có và quy tắc thanh toán.

| Trạng thái | Cách xử lý |
|---|---|
| Chưa gửi thực hiện | Có thể hủy theo quyền và lưu lý do. |
| Đã gửi nhưng chưa ghi nợ | Yêu cầu hủy; xác nhận trạng thái trước khi giải phóng hạn mức/giữ tiền. |
| Đã ghi nợ, chưa ghi có | Tra soát giao dịch; không tự tạo lệnh sweep ngược khi chưa rõ kết quả. |
| Đã ghi nợ và ghi có | Chỉ đảo/hoàn bằng giao dịch mới có căn cứ, tham chiếu lệnh gốc và phê duyệt. |
| Sweep sai tài khoản/nhầm số tiền | Xử lý điều chỉnh/hoàn theo quy trình; giữ dấu vết cả giao dịch gốc và giao dịch sửa. |
| Đảo một phần | Ghi rõ số tiền hoàn, cấu phần phí nếu có và số dư sau điều chỉnh. |

Nếu lệnh sweep-in đã hoàn tất, sweep-out ngược không phải thao tác hủy tự động. Cần xác định tiền đã được sử dụng ở tài khoản đầu mối chưa, quyền chuyển trả, nguồn tiền, ngày giá trị và tác động đến khoản tài trợ nội bộ.

## 26. Tải cao, độ trễ và tính đúng của số dư

Sweep cuối ngày hoặc intraday có thể xử lý hàng trăm/hàng nghìn tài khoản cùng lúc. Mỗi lệnh phải dùng số dư và hạn mức cập nhật mới nhất; không để các lệnh đồng thời cùng sử dụng một số dư cũ.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi lệnh gắn mã pool, tài khoản nguồn, tài khoản đầu mối, ngày kinh doanh, chu kỳ và phiên bản cấu hình.
- Số dư đầu vào là số dư đủ điều kiện sweep sau khi tính khoản giữ, phong tỏa, giao dịch chờ và target.
- Tổng sweep-in từ một nguồn không vượt số dư khả dụng trừ mức giữ lại; sweep-out không vượt tiền đầu mối có thể sử dụng và hạn mức.
- Nhiều lệnh trên cùng nguồn hoặc cùng đầu mối phải được kiểm soát tuần tự/đồng thời để không vượt số dư và hạn mức tổng.
- Lệnh retry cùng định danh không tạo bút toán hoặc tiêu thụ hạn mức lần hai.
- Hai chu kỳ độc lập phải tính trên số dư sau chu kỳ trước; không tái sử dụng snapshot cũ.
- Cấu hình thay đổi trong lúc chu kỳ chạy phải áp dụng theo phiên bản và ngày hiệu lực; không trộn target cũ/mới trong cùng lệnh.
- Lỗi một tài khoản không làm báo cáo toàn pool hiển thị thành công toàn bộ; cần kết quả từng tài khoản và tổng hợp chính xác.
- Mục tiêu p95/p99 cần quy định cho chốt số dư, tính sweep, ghi nợ/ghi có, phản hồi trạng thái và xuất báo cáo.
- Nếu hệ thống không xác định được kết quả ghi nợ/ghi có, giữ trạng thái chờ tra soát theo mã gốc; không tự gửi lệnh mới.
- Báo cáo phải tái lập được số dư trước/sau, khoản giữ, target, hạn mức, số tiền sweep và mã bút toán.

Ví dụ: hai tài khoản nguồn A và B cùng sweep về H. A có 100 triệu vượt target; B có 80 triệu vượt target. H chỉ còn hạn mức nhận 150 triệu. Nếu cả hai lệnh cùng đọc hạn mức 150 triệu, tổng 180 triệu có thể vượt. Ngân hàng phải áp dụng thứ tự/tỷ lệ đã thỏa thuận; sau lệnh đầu, lệnh sau phải đọc hạn mức còn lại. Nếu không cho phép sweep một phần, lệnh thứ hai phải được đánh dấu bỏ qua/thất bại theo quy tắc.

## 27. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Khi tài khoản nguồn đã bị ghi nợ nhưng tài khoản đầu mối chưa ghi có, hoặc phản hồi kênh timeout, ngân hàng cần tra soát mã giao dịch gốc trước khi chạy lại. Với pool nhiều tài khoản, đối soát phải ở cả cấp từng lệnh và cấp tổng pool.

Đối chiếu tối thiểu:

1. Mã pool, phiên bản thỏa thuận và danh sách tài khoản tham gia tại ngày chạy.
2. Chủ tài khoản nguồn/đầu mối, pháp nhân và quyền/ủy quyền có hiệu lực.
3. Mô hình sweep, chiều chuyển, target/threshold và công thức áp dụng.
4. Ngày kinh doanh, giờ cut-off, múi giờ và lịch ngày nghỉ.
5. Số dư sổ cái, số dư khả dụng, khoản giữ, phong tỏa và giao dịch chờ tại thời điểm chốt.
6. Hạn mức nguồn, đầu mối, pool và phần đã giữ/đã sử dụng.
7. Mã lệnh, mã giao dịch, mã tham chiếu và trạng thái retry.
8. Số tiền ghi nợ nguồn, số tiền ghi có đầu mối, đồng tiền, tỷ giá và phí.
9. Ngày hạch toán, ngày giá trị và bút toán từng tài khoản.
10. Trạng thái từng nguồn: thành công, thất bại, bỏ qua, chờ hoặc đảo.
11. Tổng tiền nguồn thành công so với tổng ghi có đầu mối, sau khi điều chỉnh phí/FX.
12. Các giao dịch sweep-out/top-up và số dư đầu mối trước/sau.
13. Giao dịch bị hủy/đảo/hoàn và tham chiếu giao dịch gốc.
14. Khoản chênh lệch chưa xác định, người xử lý và thời hạn tra soát.

Sai lệch cần phát hiện:

- Ghi nợ nguồn thành công nhưng đầu mối không được ghi có hoặc không có trạng thái clearing.
- Đầu mối ghi có nhưng không có nguồn ghi nợ tương ứng.
- Sweep vượt số dư khả dụng, target, threshold hoặc hạn mức.
- Tính sai số dư do trừ khoản giữ/phong tỏa hai lần hoặc bỏ sót giao dịch chờ.
- Hai pool cùng sweep một tài khoản trong cùng chu kỳ.
- Retry tạo lần ghi nợ/ghi có thứ hai.
- Chu kỳ sau dùng snapshot trước chu kỳ trước, làm chuyển vượt số dư.
- Phí/FX bị khấu trừ hai lần hoặc không có căn cứ.
- Sweep-out sử dụng thấu chi không được cấp phép hoặc vượt hạn mức đầu mối.
- Cấu hình mới được áp dụng trước ngày hiệu lực hoặc cấu hình cũ vẫn chạy sau khi rút tài khoản.
- Tổng pool báo thành công dù một số tài khoản bị bỏ qua/thất bại.

Nếu kết quả chưa rõ, giữ giao dịch ở trạng thái chờ và đối chiếu sổ tài khoản, clearing, mã giao dịch và bút toán. Không yêu cầu khách hàng chạy lại bằng mã mới khi chưa xác định lệnh gốc. Nếu ghi nợ/ghi có sai, tạo giao dịch đảo/điều chỉnh có tham chiếu và cập nhật lại số dư/hạn mức.

## 28. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Nguồn không đủ số dư khả dụng | Số dư, khoản giữ, phong tỏa và target. | Sweep phần được phép hoặc bỏ qua theo quy tắc; không ghi nợ vượt. |
| Nguồn có tiền đến chưa quyết toán | Ngày giá trị và trạng thái clearing. | Không đưa vào sweep trước khi đủ điều kiện. |
| Nguồn bị phong tỏa | Phạm vi phong tỏa và lệnh hợp lệ. | Không sweep phần bị hạn chế. |
| Đầu mối thiếu tiền để top-up | Số dư khả dụng, mức giữ lại và hạn mức. | Cấp một phần hoặc từ chối theo thứ tự đã thỏa thuận. |
| Đầu mối đạt hạn mức nhận | Tổng pool và hạn mức còn lại. | Không vượt hạn mức; áp dụng thứ tự/tỷ lệ. |
| Tài khoản nguồn đóng/khóa | Trạng thái tài khoản và ngày hiệu lực. | Bỏ qua/từ chối và thông báo; không tạo bút toán. |
| Tài khoản đổi chủ sở hữu | Hồ sơ pháp nhân và thỏa thuận pool. | Dừng cấu hình cũ; yêu cầu chấp thuận/cấu hình mới. |
| Target thay đổi giữa chu kỳ | Phiên bản và ngày hiệu lực. | Mỗi lệnh dùng một phiên bản xác định. |
| Cut-off rơi vào ngày nghỉ | Lịch ngân hàng và lịch hợp đồng. | Áp dụng đúng quy tắc chạy/dời/không chạy. |
| Khác đồng tiền | Cấu hình pool và quyền FX. | Từ chối hoặc quy đổi theo tỷ giá/phí được duyệt. |
| Sweep bị timeout sau ghi nợ | Mã gốc, tài khoản nguồn/đầu mối và clearing. | Tra soát; không gửi lệnh mới gây ghi nợ lần hai. |
| Hai chu kỳ sweep trong ngày | Mã chu kỳ và số dư sau lần đầu. | Chu kỳ sau chỉ chuyển phần còn đủ điều kiện. |
| Nhiều nguồn cùng tranh hạn mức đầu mối | Thứ tự/tỷ lệ và hạn mức còn lại. | Tổng chuyển không vượt hạn mức; báo rõ nguồn bị bỏ qua. |
| Pool dừng khi lệnh đang chạy | Thời điểm dừng và trạng thái từng lệnh. | Dừng lệnh mới; hoàn tất/tra soát lệnh đã nhận theo quy tắc. |
| Một tài khoản thuộc hai pool | Danh sách cấu hình và lịch chạy. | Chặn xung đột hoặc xác định thứ tự/ưu tiên được phê duyệt. |
| Giao dịch đã đảo nhưng báo cáo chưa cập nhật | Bút toán đảo và phiên bản báo cáo. | Báo cáo phản ánh đúng số dư sau đảo, giữ lịch sử. |

## 29. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Zero-balance sweep cuối ngày

Tài khoản nguồn A có số dư khả dụng 120 triệu VND, không có khoản giữ/phong tỏa, target bằng 0 và hạn mức đủ. Thỏa thuận zero-balance cho phép sweep toàn bộ. Ngân hàng ghi nợ A 120 triệu và ghi có tài khoản đầu mối H 120 triệu. Sau xử lý, số dư A về 0 và H tăng 120 triệu; hai bút toán phải có cùng mã tham chiếu.

### Ví dụ B: Target-balance sweep

Tài khoản B có số dư khả dụng 180 triệu VND, target 30 triệu, hạn mức sweep còn 200 triệu. Sweep-in là 150 triệu. B còn 30 triệu; H tăng 150 triệu. Nếu B chỉ có 120 triệu khả dụng thì chỉ sweep 90 triệu để giữ target 30 triệu.

### Ví dụ C: Threshold trigger và excess threshold

Ngưỡng được thỏa thuận là 100 triệu, số dư khả dụng 160 triệu. Nếu quy tắc là trigger threshold và target bằng 0, chuyển 160 triệu. Nếu quy tắc là excess threshold, chỉ chuyển 60 triệu và giữ lại 100 triệu. Cấu hình phải chỉ rõ cách hiểu để không tạo chênh lệch 100 triệu.

### Ví dụ D: Nhiều nguồn nhưng hạn mức đầu mối có giới hạn

Nguồn A vượt target 80 triệu, B vượt target 70 triệu; hạn mức nhận còn 100 triệu. Thỏa thuận ưu tiên A trước và cho phép sweep một phần. A chuyển 80 triệu; B chuyển 20 triệu; 50 triệu còn vượt target ở B được giữ lại và báo cáo là chưa sweep do hết hạn mức. Tổng H nhận 100 triệu.

### Ví dụ E: Sweep-out bù thiếu

Nguồn C có target 50 triệu nhưng số dư khả dụng chỉ 25 triệu. Đầu mối H có số dư khả dụng 300 triệu, phải giữ 100 triệu và hạn mức sweep-out còn 150 triệu. Two-way sweep được phép. Ngân hàng chuyển 25 triệu từ H về C; C đạt 50 triệu, H còn 275 triệu, vẫn cao hơn mức giữ lại.

### Ví dụ F: Retry và chu kỳ độc lập

Chu kỳ EOD có lệnh `POOL-A-20261215-01` chuyển 100 triệu từ A sang H, đã ghi nợ/ghi có nhưng phản hồi timeout. Retry cùng mã chỉ trả trạng thái gốc, không ghi nợ lần hai. Sau đó A nhận thêm 40 triệu; chu kỳ intraday tiếp theo có mã `POOL-A-20261215-02` và có thể sweep phần vượt target theo số dư mới. Đây là giao dịch độc lập.

## 30. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận dịch vụ tập trung số dư chạy theo đúng thỏa thuận, quyền pháp nhân, số dư khả dụng, hạn mức và trạng thái từng lệnh. Công thức target/threshold, lịch, thứ tự xử lý, phí/lãi và phạm vi pháp lý phải lấy từ hợp đồng có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Tạo pool và liên kết tài khoản. | Đúng chủ tài khoản, pháp nhân, tài khoản nguồn/đầu mối, đồng tiền và ngày hiệu lực. |
| AC-02 | Kích hoạt sweep. | Có thỏa thuận/ủy quyền và phê duyệt đúng thẩm quyền của các bên cần thiết. |
| AC-03 | Zero-balance sweep. | Chuyển đúng số dư đủ điều kiện và giữ lại khoản tối thiểu đã thỏa thuận. |
| AC-04 | Target-balance sweep. | Tính đúng phần vượt target; sweep-out chỉ khi được cấp quyền và đủ tiền/hạn mức. |
| AC-05 | Threshold-triggered sweep. | Phân biệt rõ trigger threshold và excess threshold; xử lý đúng điều kiện `>`/`>=`. |
| AC-06 | Tính số dư đủ điều kiện. | Loại đúng khoản giữ, phong tỏa, giao dịch chờ và tiền chưa quyết toán; không trừ hai lần. |
| AC-07 | One-way/two-way sweep. | Không tự suy ra quyền sweep-out từ quyền sweep-in; chiều chuyển tuân thủ thỏa thuận. |
| AC-08 | Nhiều nguồn cùng sweep. | Áp dụng đúng thứ tự/tỷ lệ; tổng không vượt hạn mức đầu mối/pool. |
| AC-09 | Nhiều pool/tài khoản đầu mối. | Không sweep trùng hoặc chuyển nhầm giữa pool; xung đột cấu hình được chặn/xử lý. |
| AC-10 | Lịch và cut-off. | Chạy đúng tần suất, múi giờ, ngày nghỉ và quy tắc giao dịch đến sau cut-off. |
| AC-11 | Tài khoản nguồn bị hạn chế. | Bỏ qua/từ chối phần không đủ điều kiện; không ghi nợ trái lệnh phong tỏa/khóa. |
| AC-12 | Sweep-out từ tài khoản đầu mối. | Kiểm tra số dư, mức giữ lại, hạn mức và thứ tự cấp vốn; không tạo thấu chi ngoài thỏa thuận. |
| AC-13 | Hạn mức theo nguồn/đầu mối/pool. | Kiểm tra tổng hợp và giữ hạn mức cho lệnh đang xử lý theo chính sách. |
| AC-14 | Khác đồng tiền. | Từ chối nếu không hỗ trợ; nếu hỗ trợ FX thì tỷ giá, phí, số tiền ghi nợ/ghi có khớp. |
| AC-15 | Thu phí/lãi. | Thu đúng loại, mức, bên chịu và kỳ; không thu trùng hoặc tự tạo khoản phí. |
| AC-16 | Sweep-in thành công. | Nguồn giảm và đầu mối tăng đúng số tiền/đồng tiền/ngày giá trị, có mã tham chiếu chung. |
| AC-17 | Sweep-out thành công. | Đầu mối giảm và nguồn tăng đúng số tiền; số dư đầu mối không thấp hơn mức giữ trái quy tắc. |
| AC-18 | Một nguồn thất bại trong pool. | Trạng thái từng nguồn chính xác; tổng pool chỉ tính các giao dịch thành công. |
| AC-19 | Retry cùng lệnh/chu kỳ. | Chỉ một lần ghi nợ/ghi có và tiêu thụ hạn mức; trả trạng thái giao dịch gốc. |
| AC-20 | Hai chu kỳ sweep độc lập. | Có mã/chu kỳ riêng; chu kỳ sau tính trên số dư đã cập nhật sau chu kỳ trước. |
| AC-21 | Hủy/đảo/hoàn sweep. | Có căn cứ, tham chiếu lệnh gốc, bút toán đối ứng và cập nhật số dư/hạn mức đúng. |
| AC-22 | Thay đổi/rút tài khoản khỏi pool. | Có người yêu cầu/phê duyệt, phiên bản và ngày hiệu lực; lệnh đang chạy được xử lý rõ. |
| AC-23 | Tải cao, nhiều nguồn cùng tranh hạn mức. | Độ trễ p95/p99 đạt mục tiêu; không dùng snapshot cũ để chuyển vượt số dư/hạn mức. |
| AC-24 | Giao dịch timeout/chưa rõ kết quả. | Tra cứu mã gốc, tài khoản nguồn/đầu mối, clearing và bút toán; không gửi lệnh mới tùy tiện. |
| AC-25 | Đối soát cuối ngày. | Khớp từng lệnh và tổng pool: số dư trước/sau, tiền ghi nợ/ghi có, phí/FX, hạn mức và trạng thái. |
| AC-26 | Báo cáo khách hàng doanh nghiệp. | Hiển thị tài khoản nguồn, đầu mối, chu kỳ, target, số tiền, ngày giá trị, mã giao dịch và ngoại lệ. |

Một chu kỳ tập trung số dư chỉ được coi là hoàn tất khi từng tài khoản nguồn đã được kiểm tra theo đúng phiên bản thỏa thuận, số dư đủ điều kiện và hạn mức; các lệnh thành công có bút toán ghi nợ/ghi có khớp nhau; lệnh thất bại/chờ được nêu rõ; tổng tiền về tài khoản đầu mối khớp với các nguồn sau khi tính phí/FX. Gửi lại cùng lệnh chỉ trả trạng thái giao dịch gốc, còn chu kỳ độc lập phải tính trên số dư đã cập nhật. Khi kết quả chưa rõ, cần đối soát tài khoản nguồn, tài khoản đầu mối, clearing, ngày giá trị và mã lệnh trước khi chạy lại hoặc điều chỉnh số dư.
