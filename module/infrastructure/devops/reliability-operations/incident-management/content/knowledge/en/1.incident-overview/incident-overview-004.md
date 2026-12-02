# Mục tiêu khôi phục dịch vụ và bảo vệ người dùng khi xảy ra sự cố

Giả sử hệ thống thanh toán đang trả lỗi cho nhiều khách hàng. Đội kỹ thuật đã tìm thấy một thay đổi cấu hình đáng nghi và có thể rollback trong vài phút. Tuy nhiên, một số yêu cầu thanh toán trước đó chưa rõ đã được nhà cung cấp xử lý thành công hay chưa. Nếu khôi phục lưu lượng mà không kiểm tra trạng thái giao dịch, người dùng có thể bị trừ tiền hai lần hoặc nhận đơn hàng sai. Nếu chỉ tập trung điều tra nguyên nhân mà không giảm lỗi đang diễn ra, thêm nhiều người tiếp tục chịu ảnh hưởng.

Tình huống này thể hiện hai mục tiêu không thể tách rời của **quản lý sự cố (incident management)**:

1. **Khôi phục khả năng phục vụ:** đưa dịch vụ và những hành trình quan trọng của người dùng trở về trạng thái hoạt động chấp nhận được nhanh và an toàn.
2. **Bảo vệ người dùng trong suốt quá trình:** giảm thiệt hại đang phát sinh, ngăn tác động lan rộng, bảo vệ tính đúng đắn của dữ liệu và giao dịch, thông tin minh bạch và xử lý hậu quả còn tồn đọng.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, từ phát hiện, phân cấp tác động và Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập đều nhằm phục vụ hai mục tiêu này. Incident không được coi là thành công chỉ vì máy chủ đã chạy lại hoặc biểu đồ cảnh báo đã trở về màu xanh.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Xác định **điều cần bảo vệ** và **mục tiêu ưu tiên** ngay từ lúc khai báo incident.
- Phân biệt các mốc **giảm thiểu ảnh hưởng (mitigation)**, **khôi phục khả năng phục vụ (service restoration)**, **phục hồi toàn bộ hậu quả (full recovery)** và **sửa triệt để nguyên nhân (permanent fix)**.
- Dùng trải nghiệm người dùng, chỉ số dịch vụ và rủi ro dữ liệu để chọn hành động khôi phục phù hợp.
- Lập tiêu chí khôi phục đo được trước khi tuyên bố dịch vụ đã ổn định.
- Cân nhắc các đánh đổi như rollback, tắt tính năng, giảm tải, failover hoặc khôi phục dữ liệu.
- Thiết kế thông điệp sự cố và biện pháp hỗ trợ giúp người dùng hành động an toàn.
- Bàn giao phần ảnh hưởng còn lại, viết postmortem không đổ lỗi và chuyển bài học thành cải tiến có thể kiểm chứng.

## 2. Cần khôi phục điều gì?

**Khôi phục dịch vụ** là tái lập khả năng cung cấp các kết quả quan trọng mà người dùng kỳ vọng, với mức chất lượng và tính đúng đắn được chấp nhận. Các thành phần hạ tầng hoạt động lại là điều kiện hỗ trợ, chưa đủ để kết luận nhiệm vụ hoàn tất.

Ví dụ, đối với một nền tảng thương mại điện tử, người dùng cần:

- Xem chính xác trạng thái giỏ hàng và đơn hàng.
- Đặt hàng và biết rõ kết quả thanh toán.
- Không bị ghi nhận trùng đơn, trùng thanh toán hoặc mất giao dịch.
- Nhận thông tin đáng tin cậy nếu một hành động chưa hoàn tất.

Máy chủ checkout có thể trả HTTP 200 nhưng không tạo đơn; cơ sở dữ liệu có thể sẵn sàng nhưng dữ liệu đang chậm 20 phút; trang đăng nhập có thể tải được nhưng người dùng không nhận token hợp lệ. Các tình huống này đều có thể là **dịch vụ chưa phục hồi ở góc nhìn người dùng**.

### 2.1. Chuyển từ trạng thái thành phần sang hành trình người dùng

| Quan sát kỹ thuật | Câu hỏi cần bổ sung trước khi kết luận |
|---|---|
| CPU và bộ nhớ của tất cả pod bình thường | Người dùng có thực hiện được giao dịch chính không? |
| API trả HTTP 200 | Payload có hợp lệ, kết quả nghiệp vụ có đúng và được lưu không? |
| Kết nối cơ sở dữ liệu đã khôi phục | Dữ liệu có nhất quán, đủ mới và không bị mất trong quá trình failover không? |
| Tỷ lệ lỗi 5xx giảm | Có lỗi nghiệp vụ, timeout phía client hoặc yêu cầu bị bỏ qua khỏi mẫu đo không? |
| Hàng đợi đang nhận message mới | Message cũ có bị tồn đọng, xử lý trùng hoặc thất bại không? |
| Alert đã resolved | Luồng người dùng, hậu quả dữ liệu và độ ổn định đã được xác nhận chưa? |

Trong lúc ứng phó, hãy diễn đạt mục tiêu dưới dạng **“người dùng có thể làm gì, với độ đúng và chất lượng nào”**, chẳng hạn “khách hàng có thể hoàn tất một lần thanh toán và nhận đúng trạng thái đơn hàng”, thay vì “đưa pod về Ready”.

### 2.2. Bảo vệ người dùng bao gồm những gì?

Tùy hệ thống, các dạng tác hại cần ngăn ngừa hoặc giảm gồm:

1. **Mất khả năng sử dụng:** người dùng không đăng nhập, đặt hàng, xem dữ liệu hoặc hoàn tất công việc.
2. **Kết quả sai hoặc không rõ ràng:** hệ thống báo thành công khi chưa ghi nhận, hoặc trả lỗi khi giao dịch đã thực hiện.
3. **Mất, hỏng hoặc ghi trùng dữ liệu:** có thể khó khôi phục hơn thời gian downtime ban đầu.
4. **Ảnh hưởng tài chính và nghĩa vụ nghiệp vụ:** thanh toán trùng, bỏ lỡ thời hạn, phát sinh chi phí hoặc sai báo cáo.
5. **Rủi ro về bảo mật/quyền riêng tư:** dữ liệu bị lộ, phân quyền sai hoặc nhật ký truyền thông chứa thông tin nhạy cảm.
6. **Ảnh hưởng do phản ứng sai:** yêu cầu người dùng thử lại một thao tác không an toàn, chuyển tuyến gây ghi trùng, rollback phá vỡ tương thích dữ liệu.

Vì thế, “khôi phục càng nhanh càng tốt” phải được hiểu cùng với điều kiện **không gây ra tác hại lớn hơn**. Một biện pháp chậm hơn vài phút nhưng giữ dữ liệu đúng và có đường hoàn tác rõ ràng có thể tốt hơn biện pháp nhanh nhưng khiến giao dịch không thể đối soát.

## 3. Bốn mốc thường bị nhầm trong quá trình khôi phục

| Mốc | Câu hỏi được trả lời | Ví dụ | Điều chưa thể suy ra |
|---|---|---|---|
| **Mitigated – Đã giảm thiểu** | Mức ảnh hưởng đã giảm đáng kể chưa? | Tắt tính năng gây lỗi; phần lớn luồng thanh toán hoạt động trở lại | Chưa chắc mọi luồng đều hoạt động hoặc dữ liệu đã được đối soát |
| **Restored – Đã khôi phục khả năng phục vụ** | Dịch vụ quan trọng đã đạt tiêu chí hoạt động và ổn định chưa? | Giao dịch mới được xử lý đúng, SLI phục hồi, thử nghiệm đầu cuối đạt | Chưa chắc tất cả hậu quả phát sinh trong thời gian lỗi đã được xử lý |
| **Recovered – Đã phục hồi hậu quả** | Phần công việc, dữ liệu và tác động còn tồn đã được giải quyết tới mức chấp nhận được chưa? | Các đơn hàng treo đã đối soát; khách hàng nhận hướng xử lý | Chưa chắc nguyên nhân nền đã được sửa vĩnh viễn |
| **Permanently fixed – Đã khắc phục nguyên nhân** | Điều kiện gây lỗi/tái diễn đã được xử lý và kiểm chứng chưa? | Sửa timeout, thêm kiểm thử tải và canary, triển khai an toàn | Không thay thế việc phải xử lý hậu quả riêng của người dùng |

Các từ *restored* và *recovered* có thể được định nghĩa khác nhau theo công cụ hoặc chính sách. Quan trọng hơn tên gọi là **tuyên bố có phạm vi, thời điểm và bằng chứng cụ thể**.

Ví dụ đúng: “Từ 10:42, luồng thanh toán mới đã hoạt động ổn định tại tất cả khu vực kiểm tra; 120 giao dịch trong khoảng lỗi đang được đối soát và sẽ được cập nhật riêng.” Câu này chính xác hơn “đã xử lý xong sự cố” khi vẫn còn giao dịch chưa rõ trạng thái.

### 3.1. Khôi phục không nhất thiết phải đi sau tìm nguyên nhân gốc

Một thay đổi mới có thể tương quan mạnh với tình trạng lỗi. Nếu rollback an toàn và có thể phục hồi dịch vụ, đội ứng phó có thể thực hiện khi nguyên nhân chi tiết chưa rõ. Điều tra nguyên nhân được tiếp tục sau khi người dùng đã bớt bị ảnh hưởng.

Ngược lại, nếu rollback có nguy cơ phá vỡ schema mới, xóa dữ liệu hoặc dẫn tới giao dịch trùng, cần cân nhắc phương án thay thế như tắt tính năng, giới hạn luồng hoặc chuyển sang chế độ chỉ đọc. **Tốc độ quan trọng nhưng an toàn và tính đúng đắn là ràng buộc bắt buộc.**

## 4. Xác định ưu tiên dựa trên tác động thực tế

Trước khi điều tra sâu, Incident Commander (IC) và nhóm kỹ thuật cần hình thành một **bức tranh tác động** có thể cập nhật liên tục:

- **Ai bị ảnh hưởng?** Toàn bộ người dùng, một khu vực, một nhóm tài khoản, khách hàng quan trọng hay người dùng nội bộ?
- **Luồng nào hỏng?** Đăng nhập, thanh toán, tìm kiếm, ghi dữ liệu, báo cáo, xuất dữ liệu?
- **Hỏng theo cách nào?** Không hoạt động, chậm, sai kết quả, không rõ trạng thái, có nguy cơ mất dữ liệu?
- **Bắt đầu từ khi nào?** Phân biệt thời điểm ảnh hưởng bắt đầu, được phát hiện và được khai báo.
- **Quy mô và xu hướng?** Tỷ lệ yêu cầu lỗi, số giao dịch, backlog, số vùng, mức tiêu hao ngân sách lỗi có tăng không?
- **Có phương án tạm nào an toàn?** Người dùng có thể tiếp tục hành trình theo cách khác mà không tăng rủi ro?
- **Điều gì có thể xấu đi tiếp theo?** Sự cố lan sang dịch vụ phụ thuộc, cạn dung lượng, dữ liệu lệch hoặc retry storm?

Không nên định nghĩa mức nghiêm trọng chỉ bằng một máy chủ hoặc một ngưỡng cảnh báo. Một lỗi ảnh hưởng 1% lưu lượng tổng thể nhưng khiến toàn bộ một nhóm khách hàng không thể nộp báo cáo đúng hạn có thể cần leo thang. Cũng không nên lấy số ticket hỗ trợ làm mẫu số thay cho tổng số người dùng chịu ảnh hưởng.

### 4.1. Gắn phân cấp SEV với hành động

Mỗi tổ chức phải quy định tiêu chí và quyền huy động riêng. Bảng dưới là **ví dụ tham khảo**:

| Mức | Dấu hiệu điển hình | Mục tiêu điều phối |
|---|---|---|
| **SEV1 – Rất nghiêm trọng** | Gián đoạn rộng đối với chức năng thiết yếu; nguy cơ lớn về dữ liệu hoặc hậu quả kinh doanh | Kích hoạt IC, technical lead, communications lead; huy động liên nhóm và cập nhật thường xuyên |
| **SEV2 – Nghiêm trọng** | Một phân khúc/chức năng quan trọng suy giảm đáng kể, có thể có workaround | Điều phối người xử lý, theo dõi xu hướng và mốc leo thang; liên lạc các bên bị ảnh hưởng |
| **SEV3 – Ảnh hưởng hạn chế** | Phạm vi hẹp, ít cấp bách, xử lý theo on-call với nhịp phù hợp | Đảm bảo có chủ sở hữu, theo dõi và nâng SEV nếu rủi ro thay đổi |

SEV có thể tăng hoặc giảm khi có dữ liệu mới. Nếu rủi ro mất tính toàn vẹn dữ liệu cao nhưng chưa đo được số người ảnh hưởng, hãy ghi rõ mức độ không chắc chắn và cân nhắc **khai báo sớm**, không chờ đợi sự cố lan rộng.

### 4.2. Không dùng một chỉ số đơn lẻ để kết luận

SLI (Service Level Indicator) mô tả chất lượng thực đo, như tỷ lệ giao dịch thành công, độ trễ ở phân vị cao hoặc độ tươi dữ liệu. SLO (Service Level Objective) là mục tiêu cho SLI trong một cửa sổ thời gian. *Error budget* là phần sai lệch cho phép so với SLO.

Ví dụ, SLO tỷ lệ thành công **99,9% trên 30 ngày** tương ứng tối đa **0,1% các yêu cầu hợp lệ** có thể thất bại trong phạm vi phép đo. Tuy vậy:

- Một số lỗi nghiệp vụ có thể không biểu hiện là HTTP 5xx.
- Chỉ số tổng hợp có thể che giấu một khu vực đang mất khả năng phục vụ.
- Phần yêu cầu bị loại khỏi mẫu đo phải được định nghĩa chính xác.
- Trong một hệ thống ít lưu lượng, tỷ lệ từ vài mẫu có độ bất định lớn.

Để quyết định khôi phục, cần kết hợp **SLI, kiểm tra hành trình đầu cuối, bằng chứng dữ liệu và phản ánh thực tế**.

## 5. Xây dựng mục tiêu khôi phục cụ thể và kiểm chứng được

Tuyên bố “sửa checkout càng sớm càng tốt” không giúp nhóm biết khi nào hoàn thành. Hãy chuyển mục tiêu thành điều kiện có thể quan sát:

> Trong các khu vực bị ảnh hưởng, khách hàng có thể tạo đơn và thanh toán một lần với kết quả được xác nhận; tỷ lệ giao dịch hợp lệ thành công và độ trễ trở về mức vận hành chấp nhận được trong khoảng quan sát đã thống nhất; không còn phát sinh giao dịch trùng; các giao dịch trong khoảng gián đoạn được ghi nhận để đối soát.

Một mục tiêu khôi phục tốt có bốn phần:

1. **Phạm vi:** dịch vụ, hành trình, khu vực, nhóm người dùng, loại dữ liệu.
2. **Ngưỡng chất lượng:** SLI và kiểm tra nghiệp vụ cần đạt, bám vào mức vận hành bình thường hoặc SLO phù hợp.
3. **Điều kiện an toàn:** không ghi dữ liệu sai, không mở rộng mất mát, không để retry gây tác dụng phụ.
4. **Bằng chứng và người xác nhận:** dashboard, giao dịch thử an toàn, kiểm tra đối soát, thời gian quan sát và vai trò quyết định.

Các ngưỡng minh họa dưới đây **không phải tiêu chuẩn chung cho mọi dịch vụ**:

| Hành trình | Tiêu chí phục hồi ví dụ | Bằng chứng |
|---|---|---|
| Đăng nhập | Đăng nhập thành công bằng tài khoản thử hợp lệ ở các khu vực đã bị ảnh hưởng; tỷ lệ thành công trở lại ngưỡng nội bộ | Synthetic check, audit log không chứa bí mật, SLI theo khu vực |
| Tạo đơn | Mỗi yêu cầu hợp lệ tạo đúng một đơn; các đơn mới không mắc kẹt | Kiểm tra đầu cuối, metric đơn hàng, kiểm tra khóa idempotency |
| Thanh toán | Mỗi yêu cầu trả trạng thái rõ ràng; không có xác nhận trùng | Kiểm tra an toàn trên môi trường phù hợp, số liệu đối soát và tình trạng nhà cung cấp |
| Xử lý hàng đợi | Message mới được xử lý; backlog cũ giảm theo tốc độ dự kiến | Queue age, throughput, retry/dead-letter queue và kiểm tra kết quả |
| Báo cáo | Kết quả có độ tươi và tính đúng đắn chấp nhận được | Timestamps, đối chiếu bản ghi nguồn, kiểm tra nhóm khách hàng |

**Một mốc “đã khôi phục” phải nói rõ cái gì đã đạt và cái gì vẫn còn theo dõi.**

### 5.1. RTO, RPO và giới hạn sử dụng

Ở dịch vụ có kế hoạch duy trì hoạt động/khôi phục thảm họa, có thể gặp:

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục một chức năng/dịch vụ sau gián đoạn, theo định nghĩa của tổ chức.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận được **tính theo thời gian** khi phải khôi phục dữ liệu về một điểm trước sự cố.

Ví dụ, RTO 30 phút và RPO 5 phút là **mục tiêu kế hoạch** cho một kịch bản cụ thể, không phải bảo đảm tự động đạt và không có nghĩa doanh nghiệp chấp nhận mất dữ liệu của mọi giao dịch. Với tiền và dữ liệu có nghĩa vụ pháp lý, hệ thống có thể yêu cầu khôi phục, đối soát hoặc tái dựng đầy đủ hơn mức RPO chung.

RTO/RPO không thay thế SEV, SLI/SLO hay xác minh trải nghiệm người dùng: chúng trả lời những câu hỏi khác nhau. Không được hứa giờ khôi phục công khai chỉ vì có con số RTO trên tài liệu nếu chưa có bằng chứng tiến độ thực tế.

## 6. Thứ tự hành động để giảm tác hại cho người dùng

Một khung quyết định hữu ích trong ứng phó là:

1. **Chặn tác hại đang tiếp diễn:** cô lập thành phần lỗi, tạm dừng thao tác có thể làm sai dữ liệu, ngăn tự động retry gây trùng.
2. **Giữ các chức năng an toàn hoạt động:** duy trì đường đọc hợp lệ, cho phép xem trạng thái, áp dụng chế độ suy giảm có kiểm soát.
3. **Giảm quy mô ảnh hưởng:** rollback, tắt feature flag, chuyển tuyến, giảm lưu lượng hoặc mở rộng năng lực sau khi đánh giá rủi ro.
4. **Khôi phục các hành trình quan trọng:** xác minh giao dịch đầu cuối, SLI, kết quả ghi và thông tin trả về.
5. **Xử lý tác động còn tồn:** đối soát, chạy lại tác vụ an toàn, hỗ trợ khách hàng và sửa nguyên nhân lâu dài.

Các bước có thể xảy ra song song. Nhóm kỹ thuật nghiên cứu rollback trong khi communications lead gửi bản cập nhật và support thu thập những trường hợp bị ảnh hưởng. **Không trì hoãn thông báo chỉ vì chưa biết nguyên nhân gốc.**

### 6.1. Một bảng đánh đổi khi chọn biện pháp giảm thiểu

| Biện pháp | Có thể giúp gì? | Cần kiểm tra trước và sau |
|---|---|---|
| **Rollback phiên bản/cấu hình** | Trở lại hành vi đã ổn định trước thay đổi | Tương thích schema/dữ liệu, thay đổi phụ thuộc, cách hoàn tác, SLI và luồng nghiệp vụ |
| **Feature flag / tắt một nhánh** | Cô lập chức năng gây lỗi để giữ luồng chính | Tác động tới quyền truy cập, trạng thái dữ liệu và thông báo cho người dùng |
| **Rate limiting / load shedding** | Tránh hệ thống sập dây chuyền, dành năng lực cho yêu cầu quan trọng | Chính sách ưu tiên công bằng, mã lỗi và hướng dẫn retry, nguy cơ loại nhầm giao dịch |
| **Failover sang vùng/nhà cung cấp dự phòng** | Khôi phục năng lực khi phụ thuộc chính ngừng hoạt động | Độ mới dữ liệu, chống ghi hai nơi, năng lực dự phòng, trình tự chuyển tuyến |
| **Chế độ chỉ đọc / tạm dừng ghi** | Tránh dữ liệu hỏng thêm khi tính nhất quán chưa chắc chắn | Những thao tác bị khóa, trải nghiệm thông báo và tiêu chí mở ghi trở lại |
| **Tạm dừng worker hoặc retry** | Ngăn vòng lặp làm nặng sự cố | Message có bị mất/hết hạn không, khả năng xử lý lại đúng một lần theo ngữ nghĩa nghiệp vụ |
| **Khôi phục dữ liệu từ backup** | Phục hồi sau mất/hỏng dữ liệu | Điểm khôi phục, RPO, bản ghi phát sinh sau đó, thứ tự phục hồi và kiểm tra đối soát |

Trước một thao tác quan trọng, kỹ sư nên nêu rõ: **dự kiến giảm tác động nào, trong bao lâu có thể quan sát kết quả, rủi ro mới là gì, khi nào dừng hoặc đảo ngược, ai có thẩm quyền quyết định**. Sau thao tác, nhóm phải so sánh tín hiệu trước và sau thay vì dựa vào cảm giác “đã ổn”.

### 6.2. Biện pháp nhanh nhất không phải lúc nào cũng tốt nhất

Giả sử thanh toán bị treo và nhóm có hai phương án:

- **A:** Yêu cầu tất cả khách hàng bấm thanh toán lại ngay. Tỷ lệ hoàn tất nhìn bề ngoài có thể tăng, nhưng một số giao dịch cũ đang ở trạng thái không rõ nên có nguy cơ trừ tiền hai lần.
- **B:** Tạm thời ngăn retry tự động cho giao dịch chưa rõ kết quả, cho người dùng xem thông báo “đang xác minh”, truy vấn tình trạng từ nhà cung cấp bằng mã giao dịch và chỉ cho thử lại khi an toàn.

Nếu hệ thống không đảm bảo idempotency hoặc không xác nhận được trạng thái giao dịch cũ, **B bảo vệ người dùng tốt hơn** dù tiến độ xử lý ban đầu chậm hơn. Sau khi giải quyết trạng thái không chắc chắn, mới mở lại đường thanh toán bình thường.

## 7. Bảo vệ tính đúng đắn của dữ liệu và giao dịch

Một sự cố hiệu năng có thể biến thành sự cố dữ liệu nếu phản ứng thiếu kiểm soát. Cần phân biệt ba tình huống:

1. **Yêu cầu chắc chắn thất bại:** không tạo tác dụng phụ, có thể thử lại theo quy tắc đã kiểm chứng.
2. **Yêu cầu chắc chắn thành công:** kết quả đã được xác nhận, không thực hiện lại tác dụng phụ.
3. **Yêu cầu không rõ trạng thái:** client timeout nhưng backend hoặc nhà cung cấp có thể đã hoàn tất; **không suy luận thất bại chỉ từ timeout phía client**.

Trong tình huống thứ ba, việc người dùng bấm lại hoặc hệ thống tự retry có thể tạo giao dịch trùng. Những biện pháp cần thiết tùy kiến trúc:

- Sử dụng **idempotency key** cho thao tác có tác dụng phụ và đảm bảo phía xử lý duy trì kết quả nhất quán cho cùng một yêu cầu trong phạm vi được thiết kế.
- Lưu correlation ID/transaction ID để truy vấn kết quả và nối dữ liệu giữa các dịch vụ.
- Thiết lập quy tắc retry có giới hạn, exponential backoff và chỉ retry các lỗi đủ an toàn.
- Có quy trình **đối soát** trạng thái với nguồn có thẩm quyền, ví dụ nhà cung cấp thanh toán.
- Kiểm tra DLQ, backlog, giao dịch “pending” hoặc “unknown” sau khôi phục.
- Giữ bản ghi audit theo chính sách để điều tra mà không sao chép dữ liệu cá nhân vào kênh incident công khai.

**Idempotency không có nghĩa mọi side effect tự động an toàn:** cần xác định phạm vi khóa, thời hạn lưu kết quả, tính duy nhất và hành vi khi cùng khóa nhưng payload khác. Với chuyển tiền hoặc giao dịch có hậu quả lớn, phải bám vào cơ chế bảo đảm của chính hệ thống và đối tác.

### 7.1. Khi nào nên suy giảm chức năng có kiểm soát?

Đôi khi chưa thể khôi phục đầy đủ ngay. Thay vì để người dùng nhận một kết quả sai, tổ chức có thể chọn:

- Chỉ cho phép **xem đơn hàng**, tạm khóa tạo đơn mới.
- Cho phép đăng nhập và tra cứu nhưng tạm dừng thao tác ghi có rủi ro.
- Xếp yêu cầu vào hàng đợi với trạng thái **đang xử lý**, không báo thành công trước khi hoàn tất.
- Tạm ẩn chức năng phụ để giải phóng tài nguyên cho luồng quan trọng.

Chế độ suy giảm phải có **giới hạn rõ ràng**, thông điệp dễ hiểu cho người dùng, điều kiện kết thúc và giám sát riêng. Nếu tắt một tính năng làm thay đổi kỳ vọng hợp đồng hoặc nghĩa vụ pháp lý, cần phối hợp với đầu mối có thẩm quyền theo quy trình của tổ chức.

## 8. Bảo vệ thông tin và quyền riêng tư trong ứng phó

Khẩn cấp thường khiến mọi người có xu hướng chia sẻ nhiều log, ảnh chụp hoặc dữ liệu khách hàng để xử lý nhanh. Điều này có thể gây thêm tác hại ngoài sự cố ban đầu.

Nguyên tắc thực hành:

- Không gửi token, mật khẩu, khóa API, chi tiết thanh toán hoặc dữ liệu cá nhân lên kênh incident rộng rãi.
- Giới hạn quyền truy cập vào dashboard, ticket và bản dump theo vai trò; chỉ chia sẻ phần dữ liệu cần để ra quyết định.
- Dùng mã tham chiếu ẩn danh/correlation ID khi trao đổi tình huống khách hàng.
- Nếu có nghi ngờ lộ dữ liệu, phân quyền sai hoặc xâm nhập, kích hoạt quy trình bảo mật tương ứng song song với incident; giữ bằng chứng theo hướng dẫn có thẩm quyền.
- Tránh thao tác “dọn log”, xóa hàng đợi hay xóa dữ liệu để làm sạch chỉ số khi chưa đánh giá khả năng mất bằng chứng hoặc ảnh hưởng đến người dùng.

Sự minh bạch với người dùng **không đòi hỏi công bố chi tiết nội bộ nhạy cảm**. Cần nói đúng phạm vi và hậu quả đã xác nhận, trạng thái đang xử lý và khi nào sẽ có thông tin mới.

## 9. Incident Command giữ mục tiêu phục hồi nhất quán

Khi nhiều đội tham gia, IC cần làm rõ một câu hỏi chung: **“Hành động nào lúc này giảm rủi ro cho người dùng và đưa dịch vụ về trạng thái an toàn nhất?”**

| Vai trò | Đóng góp vào mục tiêu khôi phục |
|---|---|
| **Incident Commander (IC)** | Xác định ưu tiên, gán SEV, phân vai, chọn nhịp đánh giá, điều phối leo thang và đưa ra quyết định theo thẩm quyền |
| **Technical/Operations Lead** | Đánh giá biện pháp kỹ thuật, thiết kế kiểm chứng, báo rủi ro và điều phối người thực hiện |
| **Communications Lead** | Chuyển thông tin đã xác minh thành bản cập nhật nhất quán; thống nhất thời điểm cập nhật kế tiếp |
| **Scribe/Timeline Keeper** | Ghi lại các mốc, dữ kiện, quyết định, thay đổi, kết quả và phạm vi chưa rõ |
| **Support/Customer Liaison** | Tổng hợp triệu chứng phía người dùng, cung cấp trường hợp kiểm tra, theo dõi hỗ trợ/đối soát riêng |
| **SME (chuyên gia hệ thống)** | Điều tra và thực hiện nhiệm vụ được phân công, nhận diện rủi ro ẩn, báo tín hiệu kiểm chứng |

Trong đội nhỏ, một người có thể giữ nhiều vai nhưng cần ghi rõ ai chịu trách nhiệm. Nếu IC quá bận debug một nhánh, họ có thể bỏ sót việc leo thang, truyền thông hoặc các thao tác đối kháng đang xảy ra ở nhóm khác.

### 9.1. Đặt giới hạn và điểm ra quyết định

Một cách điều phối có thể áp dụng:

1. IC nêu **trạng thái hiện tại và kết quả mong muốn** bằng ngôn ngữ người dùng.
2. Technical lead đưa ra tối đa vài lựa chọn khả thi, với ảnh hưởng dự kiến, rủi ro và bằng chứng cần thu.
3. IC hoặc người có thẩm quyền chọn hướng hành động theo chính sách; ghi **ai làm gì** và khi nào xem xét lại.
4. Nhóm thực hiện một thay đổi có kiểm soát, theo dõi dữ liệu trước/sau.
5. IC cập nhật tình trạng; nếu không đạt mục tiêu, đổi giả thuyết hoặc phương án theo bằng chứng.

Quá trình này giúp **giảm thay đổi chồng chéo**, tránh tình trạng nhiều kỹ sư cùng thử thao tác sản xuất làm mất dấu nguyên nhân của kết quả quan sát.

## 10. Truyền thông cũng là biện pháp bảo vệ người dùng

Thông tin sai hoặc chậm có thể khiến người dùng lặp lại thao tác gây hại, không kịp chuyển công việc sang phương án dự phòng hoặc hiểu nhầm rằng dữ liệu đã được lưu.

Một bản cập nhật tốt thường gồm:

1. **Tình trạng:** đang điều tra, đã nhận diện biện pháp giảm thiểu, đang xác minh khôi phục, đã khôi phục có giới hạn hoặc đã khôi phục.
2. **Ảnh hưởng đã xác nhận:** chức năng, nhóm người dùng, thời điểm gần đúng; nêu rõ nếu vẫn còn đang xác định phạm vi.
3. **Hướng dẫn an toàn:** có nên thử lại hay tạm ngừng thao tác, có workaround đã kiểm chứng không.
4. **Hành động đang thực hiện:** chỉ mô tả ở mức đủ hữu ích, không suy đoán root cause.
5. **Mốc cập nhật tiếp theo:** thời điểm sẽ thông báo, ngay cả khi chưa có ETA khôi phục.

### 10.1. Ví dụ thông điệp khi giao dịch chưa rõ trạng thái

> **10:18 (UTC+7) — Đang xử lý.** Chúng tôi đã xác nhận một số giao dịch thanh toán có thể không hiển thị kết quả ngay. Nếu giao dịch của bạn đang ở trạng thái “đang xử lý”, vui lòng **không tạo lại cùng một đơn hàng** cho đến khi trạng thái được cập nhật hoặc bộ phận hỗ trợ xác nhận. Đội kỹ thuật đang giảm ảnh hưởng và kiểm tra kết quả giao dịch với các hệ thống liên quan. Chúng tôi sẽ cập nhật tiếp lúc **10:33 (UTC+7)**.

Thông điệp chỉ nên hướng dẫn “không tạo lại” khi đây là biện pháp phù hợp và đã được xác minh đối với sản phẩm thực tế. Nếu không thể đưa ra chỉ dẫn chung, hãy mô tả rõ nhóm bị ảnh hưởng và kênh hỗ trợ để tránh ngăn cản người dùng không liên quan.

### 10.2. Ví dụ cập nhật khi hệ thống đã phục vụ trở lại

> **10:52 (UTC+7) — Chức năng thanh toán đã khôi phục.** Chúng tôi đã xác nhận các giao dịch mới hoạt động bình thường qua giám sát và kiểm tra đầu cuối. Một số giao dịch tạo trong khoảng gián đoạn vẫn đang được đối soát; trạng thái các giao dịch này sẽ được cập nhật qua tài khoản hoặc kênh hỗ trợ phù hợp. Chúng tôi tiếp tục theo dõi tính ổn định của dịch vụ.

**Không khẳng định “tất cả giao dịch đã hoàn tất” khi còn dữ liệu cần xử lý.** Nếu phạm vi hoặc thời điểm chưa chắc chắn, sử dụng cách diễn đạt có điều kiện và tiếp tục điều tra.

### 10.3. Phối hợp với support và các bên liên quan

Support cần có nguồn thông tin thống nhất để trả lời từng khách hàng; họ cũng giúp phát hiện trường hợp còn lỗi sau khi dashboard đã phục hồi. Với nhóm nghiệp vụ, bản cập nhật nên nói rõ công việc nào tiếp tục được, công việc nào phải tạm dừng và ai xử lý hậu quả. Với khách hàng, ưu tiên điều cần biết và cách hành động an toàn; tránh xuất bản log hoặc giả thuyết kỹ thuật chưa kiểm chứng.

## 11. Vòng lặp giảm thiểu và xác minh khôi phục

~~~mermaid
flowchart TD
    A["Phát hiện tác động hoặc nguy cơ"] --> B["Đánh giá ảnh hưởng và biện pháp bảo vệ ngay"]
    B --> C["Khai báo incident, phân SEV, phân vai"]
    C --> D["Xác định mục tiêu, tiêu chí khôi phục và giới hạn rủi ro"]
    D --> E["Chọn và thực hiện biện pháp có kiểm soát"]
    E --> F["Đo SLI, kiểm tra hành trình và tính đúng đắn dữ liệu"]
    F --> G{"Đã đáp ứng tiêu chí khôi phục?"}
    G -- "Chưa" --> H["Cập nhật giả thuyết, phạm vi và phương án"]
    H --> E
    G -- "Đạt" --> I["Quan sát ổn định, xác nhận với IC"]
    I --> J{"Còn hậu quả người dùng chưa xử lý?"}
    J -- "Có" --> K["Giao chủ sở hữu, đối soát và hỗ trợ có theo dõi"]
    J -- "Không" --> L["Thông báo và đóng theo quy trình"]
    K --> L
    L --> M["Postmortem không đổ lỗi, cải tiến và diễn tập"]
~~~

Sơ đồ là khung định hướng; thực tế các nhánh điều tra, truyền thông và bảo vệ dữ liệu chạy **song song**. Nếu hậu quả còn lại nghiêm trọng hoặc tiếp tục làm suy giảm dịch vụ, IC có thể phải **giữ incident mở** thay vì chỉ bàn giao. Quyết định đóng phải dựa vào tiêu chí quản trị sự cố của tổ chức, không phải chỉ vì đã giao ticket.

### 11.1. “Ổn định” cần quan sát trong bao lâu?

Không có một khoảng cố định áp dụng cho mọi hệ thống. Thời gian quan sát nên dựa trên:

- Độ trễ từ yêu cầu đến kết quả cuối cùng của nghiệp vụ.
- Chu kỳ retry, batch, queue và cache có thể làm lỗi bộc lộ chậm.
- Đặc tính tự hồi phục hoặc dao động của các biện pháp vừa áp dụng.
- Quy mô, mức nghiêm trọng và chi phí nếu đóng incident quá sớm.

Ví dụ, API đồng bộ thời gian thực có thể đo ảnh hưởng gần như tức thời, nhưng đồng bộ báo cáo theo chu kỳ 15 phút cần kiểm tra thêm dữ liệu của ít nhất một chu kỳ phù hợp. **Khoảng ổn định nên được định nghĩa và ghi nhận**, không chọn ngẫu nhiên sau khi thấy biểu đồ đẹp.

### 11.2. Bằng chứng để tuyên bố phục hồi

Một gói bằng chứng có thể gồm:

| Loại bằng chứng | Kiểm tra cụ thể |
|---|---|
| SLI/giám sát | Tỷ lệ thành công, độ trễ, throughput, saturation, lỗi theo khu vực/chức năng và trend |
| Hành trình người dùng | Kiểm tra đầu cuối an toàn với các đường đi đã bị ảnh hưởng; hành vi thực tế và kết quả nghiệp vụ |
| Dữ liệu | Không mất/trùng dữ liệu mới; kiểm tra giao dịch pending, tính nhất quán hoặc độ tươi |
| Hàng đợi và tác vụ | Backlog, tuổi message, DLQ, khả năng chạy lại an toàn và mức xử lý hoàn tất |
| Phụ thuộc | Nhà cung cấp, vùng dự phòng, database replication, tài nguyên còn đủ dự trữ |
| Phản ánh thực tế | Ticket mới, nhóm khách hàng còn báo lỗi, xác minh từ support |
| Thay đổi đã làm | Mã deployment/rollback, người thực hiện, thời điểm và kết quả trước/sau |

Không phải mọi loại bằng chứng đều bắt buộc trong mọi incident. Chọn các chỉ số phản ánh **những cách dịch vụ có thể vẫn đang làm hại người dùng**.

## 12. Case study: khôi phục thanh toán nhưng vẫn còn giao dịch cần đối soát

**Bối cảnh giả định:** Dịch vụ checkout gọi nhà cung cấp thanh toán. Một thay đổi timeout làm nhiều yêu cầu phía client kết thúc sớm, trong khi một số thanh toán có thể đã hoàn tất ở phía nhà cung cấp. Tất cả thời điểm, số lượng và giá trị dưới đây là dữ liệu minh họa để học quy trình.

### 12.1. Diễn biến và quyết định

| Thời điểm (UTC+7) | Bằng chứng / quyết định | Mục tiêu bảo vệ người dùng |
|---|---|---|
| **10:00** | Rollout cấu hình timeout mới | Ghi lại thay đổi để đối chiếu timeline |
| **10:05** | Người dùng bắt đầu gặp timeout; một số đơn có kết quả chưa rõ | Nhận diện nguy cơ giao dịch trùng khi retry |
| **10:09** | Alert tỷ lệ thất bại tăng và support nhận các ticket tương tự | Xác minh ảnh hưởng bằng SLI, kiểm tra đầu cuối, ticket |
| **10:12** | Khai báo incident SEV1 theo tiêu chí giả định vì thanh toán cốt lõi bị ảnh hưởng rộng | IC phân vai, thống nhất trạng thái và ưu tiên giảm hại |
| **10:18** | Thông báo khách hàng về giao dịch pending và hướng dẫn an toàn đã xác minh | Tránh thao tác lặp có nguy cơ tạo kết quả trùng |
| **10:23** | Technical lead chọn rollback sau khi đánh giá tương thích dữ liệu | Khôi phục giao dịch mới bằng biện pháp có thể đảo ngược |
| **10:28** | Rollback hoàn tất, tỷ lệ lỗi bắt đầu giảm | Chưa tuyên bố phục hồi vì còn cần đo luồng và kiểm tra dữ liệu |
| **10:39** | Giao dịch mới qua kiểm tra đầu cuối; SLI theo khu vực về mức chấp nhận được | Xác minh chức năng quan trọng hoạt động đúng |
| **10:45** | Phát hiện 120 giao dịch trong khoảng lỗi có trạng thái chưa đối soát | Tạo danh sách theo dõi, không yêu cầu thử lại hàng loạt |
| **10:50** | IC xác nhận luồng thanh toán mới đã khôi phục sau quan sát | Công bố trạng thái với giới hạn rõ ràng |
| **11:10** | Nhóm đối soát kiểm tra kết quả từ nhà cung cấp theo transaction ID | Giảm nguy cơ sai/trùng giao dịch; xác định người cần hỗ trợ |
| **Sau sự cố** | Phân tích nguyên nhân, kiểm tra alert/canary/runbook | Ngăn lỗi tái diễn và rút ngắn thời gian ứng phó lần sau |

Lưu ý rằng cùng một sự cố có ít nhất ba kết quả:

1. **Luồng thanh toán mới đã hoạt động lại** lúc 10:50 theo tiêu chí giả định.
2. **120 giao dịch cũ cần đối soát**, chưa thể tuyên bố tất cả người dùng đã hết ảnh hưởng.
3. **Nguyên nhân và điều kiện góp phần** vẫn cần sửa sau incident thông qua bug/problem và change request phù hợp.

Việc đóng incident tại mốc 10:50 hay giữ mở đến khi đối soát xong phụ thuộc mức độ hậu quả còn lại và chính sách tổ chức. Trong cả hai trường hợp, **không được để 120 giao dịch tự biến mất khỏi hệ thống theo dõi công việc**.

### 12.2. Nếu đội chỉ tối ưu một chỉ số

Nếu chỉ nhìn tỷ lệ HTTP 5xx, nhóm có thể tuyên bố đã xong khi rollback thành công. Nếu chỉ nhìn tốc độ khôi phục, nhóm có thể gợi ý người dùng thử lại mọi giao dịch. Cả hai đều bỏ qua **tính đúng đắn trạng thái thanh toán**.

Một mục tiêu tốt hơn phải nói rõ:

> “Phục hồi giao dịch mới về chất lượng chấp nhận được, không tăng nguy cơ giao dịch trùng và đối soát tất cả giao dịch chưa rõ trạng thái với chủ sở hữu cụ thể.”

### 12.3. Chọn cải tiến sau sự cố

Từ tình huống giả định, các action item có thể gồm:

| Hành động | Trách nhiệm theo vai trò | Bằng chứng hoàn thành |
|---|---|---|
| Kiểm thử timeout theo phân phối độ trễ thực tế | Nhóm checkout | Bài test thất bại với cấu hình gây lỗi trong điều kiện tải đại diện |
| Canary và tự dừng rollout khi tỷ lệ thanh toán thất bại vượt ngưỡng | Nhóm phát hành | Diễn tập lỗi canary và hệ thống ngừng rollout đúng quy tắc |
| Runbook “payment status unknown” với cách truy vấn đối soát | Nhóm vận hành và thanh toán | Diễn tập xử lý một giao dịch pending không tạo trùng |
| Tăng giám sát cho tỷ lệ lỗi nghiệp vụ, tách theo khu vực | Observability/on-call | Tình huống giả định được phát hiện trước mốc mục tiêu |
| Mẫu thông báo và quy trình bàn giao support | Communications/support | Bài diễn tập cho thấy support gửi hướng dẫn thống nhất, đúng thời điểm |

Không nên thay postmortem bằng kết luận “người triển khai đã chọn timeout sai”. Cần phân tích **vì sao cấu hình ấy được chấp nhận, kiểm thử và guardrail thiếu gì, việc phát hiện/truyền thông có chậm không**, rồi gán hành động có thể kiểm chứng.

## 13. Mẫu runbook ngắn cho mục tiêu khôi phục

Một runbook phải chứa hành động có thể thực hiện, đường dẫn tới nguồn dữ liệu và cảnh báo về thao tác rủi ro. Mẫu dưới đây là **khung minh họa**, cần tùy biến theo hệ thống thật:

~~~text
RUNBOOK: Giao dịch thanh toán thất bại hoặc chưa rõ trạng thái

Kích hoạt:
- SLI thất bại/tỷ lệ timeout vượt ngưỡng nội bộ; hoặc
- Support xác nhận nhiều trường hợp không hoàn tất được thanh toán.

Mục tiêu:
- Giảm tỷ lệ giao dịch lỗi, giữ an toàn cho giao dịch đã phát sinh.
- Không làm phát sinh charge/order trùng do retry thiếu kiểm soát.
- Chỉ công bố restored khi luồng mới và dữ liệu có bằng chứng phù hợp.

Triage:
1. Ghi thời điểm phát hiện, impact start ước tính, khu vực và nhóm bị ảnh hưởng.
2. Kiểm tra SLI thanh toán, log/trace, trạng thái provider, queue, DLQ.
3. Đánh giá nguy cơ dữ liệu và chỉ định IC nếu đạt tiêu chí khai báo.

Biện pháp:
4. Xác định thay đổi gần nhất; đánh giá rollback/feature flag/load shedding.
5. Với giao dịch trạng thái unknown, kiểm tra idempotency và phương án đối soát.
6. Ghi người thực hiện, thời gian, mục tiêu, rủi ro và rollback của thao tác.

Xác minh:
7. Kiểm tra luồng thanh toán đầu cuối an toàn, SLI theo khu vực và độ ổn định.
8. Xác định số giao dịch pending/unknown, owner và kế hoạch đối soát.
9. IC xác nhận trạng thái thực, truyền thông và mốc cập nhật tiếp.

Điểm dừng/leo thang:
- Nguy cơ giao dịch trùng, mất dữ liệu, sai lệch sổ thanh toán
  => dừng thao tác tăng rủi ro; liên hệ người chịu trách nhiệm dữ liệu/đối soát.
- Biện pháp không cải thiện hoặc rủi ro lan rộng
  => đánh giá lại SEV, nguồn lực và phương án.

Link cần điền: Dashboard / Trace / Deployment / Idempotency / Provider / Support
Người kiểm chứng và thời gian cập nhật cuối: ...
~~~

Không nên sao chép lệnh thao tác môi trường production vào runbook mà thiếu điều kiện thực hiện, quyền truy cập, phương án kiểm chứng và đường hoàn tác. Runbook cần được **diễn tập và cập nhật** khi cấu trúc hệ thống thay đổi.

## 14. Đo kết quả ứng phó sao cho phản ánh được việc bảo vệ người dùng

Một tổ chức có thể theo dõi:

| Chỉ số | Mục đích | Lưu ý |
|---|---|---|
| **Time to detect** | Từ khi ảnh hưởng bắt đầu đến lúc phát hiện, theo định nghĩa được thống nhất | Phải phân biệt impact start với alert firing |
| **Time to acknowledge** | Từ tín hiệu cần xử lý đến lúc người trực xác nhận tiếp nhận | Không đo trực tiếp tốc độ giảm tác hại |
| **Time to mitigate** | Từ lúc ảnh hưởng bắt đầu đến khi tác động giảm đáng kể | Định nghĩa rõ “giảm đáng kể”, nguồn đo |
| **Time to restore** | Từ lúc ảnh hưởng bắt đầu đến khi dịch vụ đáp ứng tiêu chí khôi phục | Không đồng nghĩa hoàn thành root cause fix |
| **Ảnh hưởng người dùng** | Số/tỷ lệ giao dịch lỗi, thời lượng, phân khúc, các hành trình bị chặn | Tránh lấy số ticket làm toàn bộ quy mô |
| **Hậu quả còn tồn** | Số đơn/giao dịch pending, mức backlog, thời gian đối soát, ticket chưa xử lý | Giúp không bỏ quên tác hại sau khi dịch vụ đã hoạt động |
| **Chất lượng truyền thông** | Thời gian tới thông báo đầu tiên, mức độ nhất quán, việc cập nhật đúng nhịp | Không khuyến khích công bố ETA chưa có cơ sở |
| **Hiệu quả cải tiến** | Hành động sau sự cố được kiểm chứng, diễn tập thành công, giảm tái diễn | Tránh chỉ đếm số postmortem/runbook đã viết |

Thuật ngữ **MTTR** có nhiều cách mở rộng (*mean time to restore/repair/recover*). Mỗi báo cáo nên nêu rõ định nghĩa và cách xác định mốc thay vì dùng chữ viết tắt đơn độc. Các metric phục vụ cải tiến hệ thống, **không nên dùng để quy trách nhiệm cá nhân** hoặc khuyến khích giấu incident nhằm làm đẹp thống kê.

### 14.1. Error budget có quyết định cách ứng phó không?

Tốc độ tiêu hao error budget giúp xác định mức độ lệch khỏi SLO và ưu tiên công việc độ tin cậy. Tuy vậy, khi có nguy cơ gây sai dữ liệu, mất tiền hoặc vi phạm nghĩa vụ quan trọng, không thể viện dẫn “còn error budget” để trì hoãn ứng phó. **Error budget là công cụ ra quyết định kỹ thuật dài hạn, không phải giấy phép gây hại cho người dùng.**

## 15. Bài tập diễn tập tình huống

### Tình huống A — API xanh, dữ liệu không đúng

Sau khi khôi phục một dịch vụ báo cáo, dashboard HTTP 5xx đã về 0. Tuy nhiên, độ tươi dữ liệu của một nhóm khách hàng trễ 45 phút so với cam kết nội bộ 10 phút.

**Câu hỏi:** Có thể công bố restored không? Cần kiểm tra thêm gì?

**Gợi ý:** Chưa thể khẳng định dịch vụ báo cáo đã khôi phục toàn diện. Cần kiểm tra SLI về độ tươi, phạm vi người dùng, backlog và tiến độ đồng bộ. Nếu tính năng tra cứu vẫn hoạt động nhưng dữ liệu cũ, truyền thông rõ tình trạng **suy giảm còn tồn** và kế hoạch xử lý; xác nhận restored khi tiêu chí độ tươi đã đạt.

### Tình huống B — Rollback nhanh nhưng có khả năng mất dữ liệu

Phiên bản mới thay schema và gây lỗi ghi. Nhóm vận hành có thể rollback ứng dụng cũ trong hai phút, nhưng ứng dụng cũ không hiểu một số trường mới vừa ghi trong database.

**Câu hỏi:** Có nên rollback ngay không?

**Gợi ý:** Đánh giá rủi ro tương thích và tác động dữ liệu trước. Có thể cần khóa ghi, tắt tính năng lỗi, dùng bản tương thích chuyển tiếp hoặc chọn phương án khôi phục khác. Ghi rõ người quyết định, điều kiện dừng và cách kiểm chứng. Không hy sinh dữ liệu để đạt mốc khôi phục ngắn mà chưa đánh giá hậu quả.

### Tình huống C — Người dùng được đề nghị thử lại thanh toán

Client timeout nhưng provider có thể đã xử lý tiền. Support định gửi thông điệp “vui lòng bấm thanh toán lại ngay”.

**Câu hỏi:** Rủi ro chính là gì và phải làm gì?

**Gợi ý:** Nguy cơ giao dịch hoặc đơn hàng trùng. Cần xác minh trạng thái từ nguồn có thẩm quyền, cơ chế idempotency và hướng dẫn an toàn phù hợp. Support sử dụng thông điệp do incident/communications lead xác nhận; ưu tiên thông báo tình trạng chưa rõ và cách theo dõi giao dịch hiện tại.

### Tình huống D — Dịch vụ chạy lại, backlog vẫn còn

Sau khi restart worker, các yêu cầu mới xử lý thành công. Có 50.000 message cũ trong queue, thời gian dự kiến xử lý còn nhiều giờ; một phần dữ liệu chưa có trên dashboard khách hàng.

**Câu hỏi:** Đã phục hồi hoàn toàn chưa? Cần giao đầu việc gì?

**Gợi ý:** Mới phục hồi một phần khả năng phục vụ. Cần theo dõi tuổi và tốc độ giảm backlog, ưu tiên xử lý an toàn, kiểm tra retry/DLQ và bảo đảm không xử lý trùng. Nếu ảnh hưởng còn lớn, tiếp tục incident; nếu đủ điều kiện bàn giao, phải chỉ định owner, tiêu chí hoàn thành và cập nhật tới khách hàng bị ảnh hưởng.

### Tình huống E — Đánh đổi giữa uptime và tính đúng

Một cụm lưu trữ gặp lỗi đồng bộ. Chuyển sang vùng dự phòng có thể khôi phục API ghi nhanh nhưng replication lag chưa rõ, có nguy cơ thiếu các bản ghi cuối.

**Câu hỏi:** Mục tiêu nào cần ưu tiên và dữ kiện nào phải thu thập?

**Gợi ý:** Cần đánh giá tính nhất quán và điểm khôi phục trước khi kích hoạt ghi ở vùng dự phòng. Xem RPO, khả năng đối soát, nguy cơ ghi hai nơi và yêu cầu nghiệp vụ của dữ liệu. Có thể chọn chế độ chỉ đọc để ngăn sai lệch trong lúc xác nhận. Các quyết định có tác động dữ liệu cao cần đúng quyền phê duyệt.

## 16. Checklist xác nhận khôi phục dành cho IC và đội vận hành

Trước khi tuyên bố restored hoặc đóng incident, xác nhận:

- [ ] **Người dùng:** Những nhóm/hành trình nào đã hoạt động bình thường? Nhóm nào còn bị ảnh hưởng?
- [ ] **Tính đúng đắn:** Có bằng chứng không phát sinh sai/trùng/mất dữ liệu mới không?
- [ ] **SLI và nghiệp vụ:** Các chỉ số quan trọng cùng kiểm tra đầu cuối đã đạt ngưỡng phù hợp chưa?
- [ ] **Độ ổn định:** Đã quan sát đủ lâu với tính chất retry, batch, cache và phụ thuộc chưa?
- [ ] **Hệ thống phụ thuộc:** Có dịch vụ/vùng/nhà cung cấp nào còn suy giảm khiến lỗi tái diễn không?
- [ ] **Backlog và hậu quả:** Mọi giao dịch unknown, ticket, tác vụ tồn đọng đều có phạm vi, owner và kế hoạch xử lý?
- [ ] **Quyết định kỹ thuật:** Thay đổi đã được ghi vào timeline, xác minh trước/sau và có kế hoạch hoàn tác khi cần?
- [ ] **Truyền thông:** Các bên liên quan được thông báo tình trạng đúng, phạm vi còn hạn chế và lần cập nhật tiếp theo?
- [ ] **Đóng/bàn giao:** IC xác nhận theo chính sách; phần việc chưa xong không bị mất khi thay ca hoặc đóng incident?
- [ ] **Cải tiến:** Postmortem không đổ lỗi, runbook, bài học diễn tập và action items được lên kế hoạch với tiêu chí kiểm chứng?

Hãy kết thúc một cuộc ứng phó bằng ba câu hỏi thực dụng:

> **Dịch vụ đã giúp người dùng hoàn tất công việc đúng cách chưa?**  
> **Chúng ta đã ngăn và quản lý hết những tác hại phát sinh hoặc còn tồn chưa?**  
> **Có bằng chứng đủ rõ để tuyên bố trạng thái hiện tại và có người chịu trách nhiệm cho phần việc tiếp theo chưa?**

Độ tin cậy không chỉ được đo bằng việc hệ thống nhanh chóng trở lại phục vụ, mà còn bằng **khả năng khôi phục an toàn, giảm thiệt hại và giữ niềm tin của người dùng**. Khi mục tiêu ứng phó được gắn với kết quả nghiệp vụ, dữ liệu đúng, truyền thông rõ ràng và bằng chứng xác minh, đội DevOps sẽ ra quyết định tốt hơn cả trong những phút căng thẳng nhất của sự cố.
