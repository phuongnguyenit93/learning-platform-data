# Trách nhiệm của chủ dịch vụ, hỗ trợ khách hàng và đại diện nghiệp vụ

Một sự cố dịch vụ không kết thúc khi biểu đồ HTTP 5xx trở về màu xanh. Có thể người dùng vẫn không hoàn tất thanh toán, đơn hàng còn treo, khách hàng doanh nghiệp chưa nhận được dữ liệu hoặc một quyết định tạm ngừng tính năng đang ảnh hưởng doanh thu. Vì thế, **Incident Command** cần sự tham gia đúng lúc của ba nhóm có góc nhìn bổ sung cho đội ứng cứu kỹ thuật: **chủ dịch vụ (Service Owner)**, **hỗ trợ khách hàng (Customer Support, CS)** và **đại diện nghiệp vụ (Business Representative)**.

Chủ dịch vụ hiểu hệ thống được thiết kế để cung cấp điều gì, phụ thuộc vào đâu, mục tiêu độ tin cậy và rủi ro kỹ thuật dài hạn. Hỗ trợ khách hàng nhìn thấy sự cố qua trải nghiệm thật, trường hợp cụ thể và câu hỏi mà khách hàng đang cần giải đáp. Đại diện nghiệp vụ giúp xác định chức năng nào có tác động lớn nhất đến hoạt động kinh doanh, quyết định nào cần người có quyền chấp nhận rủi ro và những cam kết nào với khách hàng hoặc đối tác đang bị ảnh hưởng. Ba góc nhìn này giúp **Incident Commander (IC)** ưu tiên chính xác, **Technical Lead (TL)** lựa chọn biện pháp phù hợp và **Communications Lead** đưa ra thông tin đáng tin cậy.

Bài học nằm trong phần **Tổ chức chỉ huy** của module **DEVOPS_INCIDENT_MANAGEMENT**: xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp tác động và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời học truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Các mẫu phân quyền, ngưỡng và thời gian trong bài mang tính tham khảo. **Thẩm quyền thực tế luôn phải theo chính sách và ủy quyền của tổ chức.**

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt trách nhiệm, nguồn dữ kiện và giới hạn thẩm quyền của Service Owner, Customer Support và Business Representative trong một incident.
2. Phối hợp ba vai với IC, TL, người thực thi thay đổi và Communications Lead để xác nhận phạm vi tác động, đánh giá phương án giảm thiểu và kiểm chứng khôi phục.
3. Thu thập phản ánh của khách hàng an toàn, chuyển chúng thành tín hiệu điều tra có thể kiểm chứng và cung cấp hướng dẫn nhất quán cho tuyến hỗ trợ.
4. Định lượng tác động kỹ thuật và nghiệp vụ mà không đánh đồng tỷ lệ request lỗi với tỷ lệ khách hàng bị ảnh hưởng.
5. Xử lý các quyết định về hạn chế chức năng, rủi ro dữ liệu, cam kết khách hàng và việc còn tồn đọng sau khi dịch vụ được phục hồi.
6. Lập checklist, gói bàn giao và đầu vào postmortem không đổ lỗi để cải tiến runbook và diễn tập.

## 1. Ba góc nhìn cùng phục vụ mục tiêu khôi phục

Hãy hình dung người dùng báo “đã thanh toán nhưng không thấy đơn hàng”. Đội kỹ thuật có thể thấy API trả về lỗi, nhưng chỉ số đó chưa đủ trả lời khách hàng có mất tiền hay không. Khi ấy:

| Vai trò | Góc nhìn chính | Câu hỏi trọng tâm |
| --- | --- | --- |
| **Service Owner** | Dịch vụ, cấu trúc phụ thuộc, mức độ tin cậy, tính đúng đắn của dữ liệu và vận hành sau sự cố. | “Dịch vụ đang không đáp ứng cam kết nào? Có thể khôi phục phần nào an toàn? Còn rủi ro nào chưa được giải quyết?” |
| **Customer Support (CS)** | Trải nghiệm thật, số và loại phản ánh, khách hàng cụ thể, khả năng tiếp cận hỗ trợ và nhu cầu hướng dẫn. | “Khách hàng gặp điều gì? Câu trả lời nào có thể đưa ra ngay mà không khiến họ gặp rủi ro thêm?” |
| **Business Representative** | Luồng nghiệp vụ quan trọng, ảnh hưởng vận hành/tài chính, cam kết đối tác, ưu tiên sản phẩm và quyền chấp nhận rủi ro đã được giao. | “Tác động nào cần ưu tiên trước? Những quyết định nào có đánh đổi về khách hàng, tiền, pháp lý hoặc hoạt động kinh doanh?” |

Ba vai trò **không phải ba người đồng chỉ huy**. IC giữ trách nhiệm điều phối toàn sự cố; TL dẫn dắt giải pháp kỹ thuật; người thực thi có quyền thao tác mới triển khai thay đổi; Communications Lead điều phối nội dung và kênh công bố. Service Owner, CS và đại diện nghiệp vụ cung cấp dữ liệu, khuyến nghị, xác nhận và phê duyệt **trong phần quyền hạn được trao**.

Một người có thể kiêm hai vai ở tổ chức nhỏ. Tuy nhiên, **việc kiêm nhiệm không tự tạo thẩm quyền** để phê duyệt thay đổi production, chấp nhận mất dữ liệu, cam kết bồi thường hoặc phát ngôn pháp lý.

## 2. Chủ dịch vụ (Service Owner): trách nhiệm với khả năng phục vụ và rủi ro tồn dư

**Service Owner** là vai trò chịu trách nhiệm về vòng đời và mức phục vụ của một dịch vụ, có thể là một cá nhân hoặc một nhóm có đầu mối cụ thể. Tùy tổ chức, đây có thể là người quản lý kỹ thuật, nhóm phát triển sở hữu dịch vụ, Platform Owner hoặc người được chỉ định trong service catalog. **Không mặc định Service Owner là IC, TL hay người được quyền đăng nhập production.**

### 2.1. Trước sự cố: chuẩn bị để đội khác có thể ứng cứu

Chủ dịch vụ có trách nhiệm thúc đẩy việc chuẩn bị và bảo trì thông tin tối thiểu:

- **Service catalog và ownership:** tên dịch vụ, luồng người dùng chính, owner chính/dự phòng, lịch trực, đường chuyển cấp, cấp độ quan trọng.
- **Bản đồ phụ thuộc:** API, database, hàng đợi, cache, nền tảng mạng, định danh, đối tác thanh toán, vùng triển khai và các điểm có thể gây lỗi dây chuyền.
- **Chỉ số và mục tiêu độ tin cậy:** SLI/SLO và dashboard; cách đọc error rate, latency, throughput, saturation, tỷ lệ giao dịch hoàn tất và độ trễ dữ liệu. SLO là mục tiêu vận hành, không tự động là cam kết SLA trong hợp đồng.
- **Runbook:** cách nhận biết lỗi, kiểm tra sức khỏe, rollback an toàn, failover, giới hạn thay đổi, quyền phê duyệt, phương án dự phòng và tiêu chí dừng.
- **Rủi ro dữ liệu:** khả năng tương thích schema, đặc tính idempotency, retry, RPO/RTO nếu có, tính nhất quán và cách đối soát khi sự cố đi qua luồng tài chính.
- **Khả năng xác minh khôi phục:** synthetic checks, kiểm thử hành trình người dùng, dashboard backlog, khả năng xác nhận giao dịch và các tín hiệu sau thay đổi.
- **Kịch bản diễn tập:** mất một vùng, lỗi phụ thuộc, queue backlog, rollback không tương thích hoặc tín hiệu dữ liệu bị ghi trùng.

Chủ dịch vụ không nhất thiết tự xây dựng mọi thành phần. Trách nhiệm là bảo đảm có **owner thực hiện, hạn hoàn thành và cơ chế kiểm chứng**; lỗ hổng về runbook hay khả năng quan sát phải được đưa vào công việc cải tiến.

### 2.2. Trong sự cố: xác nhận giới hạn của dịch vụ và hỗ trợ lựa chọn

Khi được triệu tập, Service Owner nên nhanh chóng cung cấp cho IC/TL:

1. **Phạm vi phục vụ:** chức năng nào quan trọng nhất, vùng/tenant/API nào liên quan, hợp đồng hoặc luồng dữ liệu nào cần lưu ý.
2. **Kiến trúc và phụ thuộc:** các điểm nghẽn, thứ tự khôi phục hợp lý, những thao tác có thể làm lỗi lan rộng.
3. **Trạng thái thay đổi gần đây:** release, cấu hình, migration, feature flag, thay đổi hạ tầng và các liên kết chứng cứ; không biến việc trùng thời điểm thành kết luận nguyên nhân.
4. **Ranh giới an toàn:** tính tương thích khi rollback, nguyên tắc chống trùng giao dịch, nguy cơ mất dữ liệu, giới hạn năng lực vùng dự phòng và điều kiện failover.
5. **Tiêu chí kiểm chứng:** metric và hành trình người dùng nào phải bình thường để coi dịch vụ phục hồi; cần quan sát thêm những backlog nào.
6. **Rủi ro còn lại:** vùng có thể lỗi, giao dịch treo, dữ liệu cần đối soát, tính năng đang bị tắt; ai sẽ chịu trách nhiệm sau khi IC đóng incident.

Ví dụ, TL đề xuất rollback ứng dụng thanh toán từ phiên bản r42 về r41. Service Owner giúp kiểm tra liệu r42 đã ghi cấu trúc dữ liệu mới hoặc có migration không tương thích ngược hay chưa; nếu có, cần phối hợp DBA/data owner trước khi thao tác. Service Owner **không tự động phê duyệt rollback** chỉ vì hiểu hệ thống. Cấp phê duyệt phải theo emergency change policy và quyền được ủy quyền.

### 2.3. Quyền đưa ra khuyến nghị và giới hạn phê duyệt

| Quyết định | Service Owner có thể đóng góp gì? | Ranh giới thẩm quyền |
| --- | --- | --- |
| Cần mở rộng điều tra sang hệ thống phụ thuộc? | Xác định dependency và mời chuyên gia. | IC điều phối người và mức độ ưu tiên toàn sự cố. |
| Tạm tắt một feature flag? | Đánh giá tác động kỹ thuật, khả năng hoàn tác và chức năng bị mất. | Chỉ người được quyền mới thực thi; approval vẫn áp dụng nếu chính sách yêu cầu. |
| Cho phép ứng dụng chạy ở chế độ chỉ đọc? | Xác nhận tác động dữ liệu, tải và giới hạn của dịch vụ. | Cần đánh giá và quyền chấp thuận ảnh hưởng nghiệp vụ khi thay đổi chức năng khách hàng. |
| Chuyển vùng cơ sở dữ liệu? | Cung cấp khả năng replication, tính nhất quán, RPO/RTO, runbook. | Data owner/DBA, Security hoặc approver khác có thể phải quyết định. |
| Tuyên bố “đã khôi phục”? | Xác nhận tiêu chí phục hồi của dịch vụ đã đạt hay chưa. | IC đóng incident theo quy trình, dựa trên dữ kiện kỹ thuật và nghiệp vụ. |
| Chấp nhận tồn đọng sau sự cố? | Liệt kê rủi ro, owner, hạn xử lý, biện pháp giám sát. | Rủi ro lớn/vượt hạn mức cần người có thẩm quyền chấp nhận; không được tự bỏ qua. |

Nếu Service Owner chính không thể tham gia, phải có **người dự phòng** hoặc đường escalation tới nhóm sở hữu. Không để sự cố bị tắc chỉ vì sơ đồ ownership không cập nhật.

## 3. Customer Support: tiếng nói của người dùng và đầu mối hỗ trợ an toàn

CS thường là nơi đầu tiên nhìn thấy những triệu chứng mà dashboard tổng hợp bỏ sót: một nhóm khách hàng không đăng nhập được, thanh toán hiển thị trạng thái mơ hồ hoặc một đối tác không nhận webhook. Tuy nhiên, **số ticket không trực tiếp bằng số người bị ảnh hưởng**: một khách hàng có thể mở nhiều ticket, một ticket có thể đại diện cho hàng nghìn người dùng, và có nhiều khách hàng không gửi phản ánh.

### 3.1. Phát hiện, phân loại và báo sự cố

CS cần có tiêu chí để nhận biết **tín hiệu cần báo on-call/IC**, chẳng hạn:

- Nhiều yêu cầu giống nhau trong một cửa sổ thời gian ngắn, đặc biệt với luồng nghiệp vụ quan trọng.
- Một khách hàng doanh nghiệp báo toàn bộ tích hợp API không hoạt động hoặc giao dịch dữ liệu bị thiếu.
- Khách hàng phản ánh **mất tiền, ghi trùng đơn, sai lệch số dư, mất dữ liệu** hoặc khả năng truy cập trái phép.
- Một workaround được áp dụng theo hướng dẫn cũ bắt đầu tạo kết quả bất thường.
- Ticket mới có phạm vi, vùng hoặc đối tượng chưa xuất hiện trong bản công bố của incident.

Đường chuyển cấp cần rõ: hệ thống ticket → Support Lead → on-call hoặc IC theo SEV/runbook. Với nghi vấn bảo mật và dữ liệu cá nhân, dùng luồng **Security/Privacy escalation** phù hợp; không chờ chứng minh đầy đủ mới báo tín hiệu ban đầu.

### 3.2. Thông tin nên thu thập từ phản ánh

| Trường | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| Thời điểm và múi giờ | 10:07 ICT, hoặc ISO 8601 có offset | Ghi thời điểm khách quan sát và thời điểm tiếp nhận riêng nếu khác. |
| Luồng khách hàng | Đăng nhập, thanh toán, tạo đơn, webhook, tải báo cáo | Mô tả hành vi và kết quả mong đợi/thực tế. |
| Triệu chứng | “Trạng thái đang xử lý không đổi”; mã lỗi đã được phép chia sẻ | Không tự diễn giải thành root cause. |
| Phạm vi có thể phân đoạn | Ứng dụng di động, trình duyệt, vùng, phiên bản client, loại tài khoản | Tránh gắn nhãn “tất cả” khi chưa có bằng chứng. |
| Mã tương quan | Request ID, transaction ID hoặc ticket ID được hệ thống cấp | Sử dụng công cụ/quyền phù hợp; tham chiếu ID thay vì sao chép dữ liệu nhạy cảm. |
| Ảnh hưởng nghiệp vụ | Không thể hoàn tất giao dịch; một đối tác bị dừng đồng bộ | Chỉ ghi điều đã được xác nhận. |
| Hướng dẫn đã đưa | Đã đề nghị chờ đối soát; chưa yêu cầu thao tác lại | Giúp TL đánh giá tác động thứ cấp từ hỗ trợ. |
| Trạng thái phản hồi | Đã trả lời / chờ xác minh / đã chuyển cấp | Có owner và giờ cập nhật cho khách hàng. |

**Không yêu cầu khách gửi mật khẩu, mã OTP, token, thông tin thẻ đầy đủ, khóa API hoặc dữ liệu nhạy cảm vào chat/ticket.** Nếu cần dữ liệu để xác minh danh tính/giao dịch, dùng luồng thu thập đã được tổ chức phê duyệt và phân quyền. Khi chia sẻ lên kênh incident, ưu tiên ID tham chiếu có kiểm soát, dữ liệu tổng hợp hoặc dữ liệu đã giảm thiểu định danh.

### 3.3. Từ ticket thành tín hiệu điều tra

CS nên tổng hợp theo **mẫu lỗi và thời gian** thay vì chuyển nguyên hàng loạt nội dung hội thoại cá nhân. Một cập nhật tốt cho TL/IC có dạng:

~~~text
10:15 ICT | Support signal | INC-042
Trong 10 phút qua: 24 ticket về checkout không hoàn tất.
Phần lớn phản ánh ở ứng dụng di động; phạm vi người dùng thực chưa xác định.
7 trường hợp báo giao dịch đã bị trừ tiền nhưng đơn hàng chưa hiện trạng thái.
Không kết luận giao dịch bị mất/nhân đôi; đã chuyển luồng đối soát được cấp quyền.
Request/transaction IDs mẫu: [liên kết ticket hạn chế quyền].
Tác động mới khác bản incident trước: có thể có nhóm giao dịch trạng thái mơ hồ.
Đề nghị TL xác minh payment state và IC xem xét mức độ ảnh hưởng.
~~~

CS nên **loại bỏ bản ghi trùng** khi đếm ticket, phân loại theo symptom và cập nhật lúc có tình huống mới. Nếu TL phát hiện một lớp lỗi khác từ telemetry mà CS chưa nhận được ticket, đó vẫn là tín hiệu cần theo dõi: **im lặng của khách hàng không chứng minh dịch vụ khỏe**.

### 3.4. Trả lời khách hàng và kiểm soát workaround

CS dùng **FAQ, macro trả lời và status page đã được kiểm chứng** từ Communications Lead/IC/TL. CS có thể giải thích tác động và các bước hỗ trợ trong phạm vi chính sách, nhưng:

- Không cam kết ETA, root cause, bồi thường hoặc “không có mất dữ liệu” khi chưa được xác minh và duyệt.
- Không tự nghĩ ra workaround như “thử thanh toán 3 lần”, “xóa lịch sử giao dịch” hoặc “đổi tài khoản” nếu có nguy cơ làm sai lệch/trùng dữ liệu.
- Không bảo khách hàng khởi tạo lại giao dịch khi trạng thái giao dịch trước chưa rõ, trừ khi đã có hướng dẫn an toàn được xác nhận.
- Không công bố thông tin người dùng khác hoặc chi tiết hạ tầng nhạy cảm.
- Khi thông báo thay đổi, rà soát các macro đang dùng để tránh câu trả lời cũ vẫn lưu hành.

Ví dụ câu trả lời phù hợp khi checkout gián đoạn:

> “Chúng tôi đã ghi nhận tình trạng một số giao dịch không hoàn tất hoặc chưa hiển thị trạng thái cuối. Đội kỹ thuật đang xác minh. Nếu giao dịch của bạn chưa có trạng thái rõ ràng, vui lòng không thực hiện lại cho đến khi được hướng dẫn theo quy trình hỗ trợ đã xác nhận. Chúng tôi sẽ cập nhật thông tin tại [kênh chính thức] vào [thời điểm].”

Hướng dẫn dừng thao tác lặp lại trong ví dụ phải được đội nghiệp vụ và kỹ thuật xác minh là phù hợp với hệ thống thực tế. Mục tiêu của CS là **giảm bất định và tránh tăng thiệt hại**, không tự quyết định chính sách sản phẩm.

## 4. Đại diện nghiệp vụ: định lượng giá trị, mức ảnh hưởng và quyền quyết định

**Business Representative** là người đại diện cho sản phẩm, hoạt động kinh doanh hoặc quan hệ khách hàng chịu ảnh hưởng. Tùy cấu trúc, đó có thể là Product Owner, Operations Manager, Payments Lead, người phụ trách đơn hàng, chủ hợp đồng đối tác hoặc đầu mối vận hành được ủy quyền.

Vai trò này rất cần thiết khi một biện pháp kỹ thuật làm thay đổi **trải nghiệm khách hàng hoặc khả năng thực hiện hoạt động kinh doanh**: chuyển dịch vụ sang chỉ đọc, tạm dừng checkout, xếp hàng xử lý, trì hoãn đơn, vô hiệu hóa một tích hợp, hoặc xử lý lại giao dịch tồn đọng.

### 4.1. Xác định tác động nghiệp vụ thực tế

Một bản tóm tắt tốt có thể bao gồm:

- **Luồng bị ảnh hưởng:** checkout, xác thực, đặt hàng, đối soát, tạo báo cáo, giao hàng, API đối tác.
- **Ai bị ảnh hưởng:** người dùng mới/cũ, khách hàng trả phí, đối tác cụ thể, vùng hoặc gói sản phẩm; mức độ tin cậy của ước lượng.
- **Hệ quả tức thời:** không tạo được giao dịch, xử lý chậm, cần thao tác thủ công, tăng chi phí hỗ trợ, dừng vận hành.
- **Hệ quả còn kéo dài:** đơn tồn, giao dịch chưa đối soát, dữ liệu lệch, công việc thủ công sau khi hệ thống đã hoạt động lại.
- **Mốc thời gian nhạy cảm:** kỳ chốt sổ, cửa sổ thanh toán, chiến dịch, SLA/hợp đồng hoặc deadline nghiệp vụ thực sự có nguồn.
- **Rủi ro và quyết định cần người có quyền:** tiếp tục nhận đơn dù xử lý chậm, tắt chức năng để bảo vệ dữ liệu, sử dụng nhà cung cấp thay thế, bồi hoàn hoặc thay đổi mức phục vụ.

Không nên chỉ dùng một con số “doanh thu thất thoát” nếu chưa có cơ sở. Số yêu cầu lỗi, số checkout thất bại, số đơn chưa tạo và số tiền doanh thu thực sự mất **khác nhau**. Đại diện nghiệp vụ cần nêu phương pháp ước lượng, phần giả định và người kiểm chứng.

### 4.2. Đưa ra ưu tiên dựa trên hậu quả

Ví dụ: trong cùng lúc, trang tìm kiếm sản phẩm chậm và việc xác nhận thanh toán thất bại. Đại diện nghiệp vụ có thể nói:

> “Theo quan sát hiện tại, lỗi thanh toán làm giao dịch bị treo và có nguy cơ khiến khách thử lại; đề nghị ưu tiên xác minh tính đúng đắn của thanh toán trước việc tối ưu tìm kiếm. Đội Product/Payments sẽ cung cấp tỷ lệ giao dịch thành công và danh sách trường hợp cần đối soát.”

Đó là **khuyến nghị ưu tiên dựa trên tác động nghiệp vụ**. IC cân đối với rủi ro an toàn, phạm vi kỹ thuật, tình hình người dùng và năng lực thực thi; TL lựa chọn giải pháp kỹ thuật. Business Representative không ra lệnh trực tiếp cho operator thực thi một thay đổi vượt quy trình.

### 4.3. Chấp nhận rủi ro phải có người được ủy quyền

Một quyết định như “tạm tắt checkout để ngăn giao dịch trùng” có thể đúng về mặt an toàn dữ liệu nhưng gây mất doanh thu. Người ra quyết định cần xem cả **thiệt hại nếu tiếp tục** và **thiệt hại nếu dừng**. Đại diện nghiệp vụ có thể được ủy quyền phê duyệt một số đánh đổi; nếu không, phải gọi đúng người có quyền chấp nhận rủi ro.

| Đánh đổi | Dữ kiện cần đánh giá | Người cần tham gia |
| --- | --- | --- |
| Cho phép hệ thống nhận đơn nhưng xử lý chậm | Rủi ro trùng đơn, khả năng giữ trạng thái nhất quán, hàng đợi chịu được bao lâu. | TL, Service Owner, Business Representative, IC; approver nếu cần. |
| Chuyển sang chế độ chỉ đọc | Chức năng mất tạm thời, thông tin cần hiện cho người dùng, phương án quay lại. | Service Owner/TL đánh giá; người có quyền nghiệp vụ quyết định ảnh hưởng chức năng; IC điều phối. |
| Chuyển sang nhà cung cấp thanh toán dự phòng | Chi phí, hạn mức, tính tương thích giao dịch, tuân thủ, hợp đồng. | Payment Owner, Security/Compliance/Legal nếu cần, TL, approver được chỉ định. |
| Đưa dữ liệu dự phòng chưa đồng bộ đầy đủ vào hoạt động | RPO/replication lag, nguy cơ mất hoặc lệch dữ liệu, khả năng đối soát. | Data Owner/DBA, Service Owner, người chấp nhận rủi ro có thẩm quyền. |
| Hứa bồi thường hoặc gia hạn SLA | Điều khoản hợp đồng, phạm vi khách hàng, nghĩa vụ và chi phí. | Business/Account Owner, Legal/Finance theo chính sách, Communications Lead. |

**Tình trạng khẩn cấp không tự trao thêm quyền phê duyệt.** Nếu chưa tìm được người có quyền, ghi rõ blocker, chuyển cấp theo emergency policy và cân nhắc các phương án an toàn nằm trong phạm vi đã được phép.

## 5. Phối hợp với Incident Commander, TL và Communications Lead

Để tránh “nhiều đầu chỉ huy”, mỗi vai cần gửi đầu vào đúng nơi và nhận phản hồi theo vòng khép kín.

~~~mermaid
flowchart TD
    CS["Customer Support: tiếng nói khách hàng"] --> IMP["Dữ kiện ảnh hưởng đã xác minh"]
    SO["Service Owner: kiến trúc, độ tin cậy, giới hạn an toàn"] --> OPT["Phương án và rủi ro kỹ thuật"]
    BR["Business Representative: luồng quan trọng, cam kết, đánh đổi"] --> PRI["Ưu tiên nghiệp vụ và thẩm quyền"]
    IMP --> IC["Incident Commander: điều phối và ưu tiên"]
    OPT --> TL["Technical Lead: lựa chọn giải pháp kỹ thuật"]
    TL --> IC
    PRI --> IC
    IC --> DEC["Kế hoạch ứng cứu, owner, checkpoint và escalations"]
    DEC --> OP["Người có quyền/được duyệt thực hiện thay đổi"]
    OP --> VER["Kiểm chứng metric + hành trình khách hàng"]
    VER --> SO
    VER --> CS
    VER --> BR
    SO --> IC
    CS --> IC
    BR --> IC
    IC --> COMMS["Communications Lead: thông tin đã duyệt"]
    COMMS --> CS
    COMMS --> OUT["Stakeholder, đối tác và status page"]
~~~

Mô hình này nhấn mạnh **dòng thông tin và xác nhận**, không quy định mọi thao tác phải qua cùng một người duyệt. Quy trình emergency change và Security/Privacy vẫn được áp dụng nếu liên quan.

### Ma trận trách nhiệm tham khảo

Ký hiệu: **ĐP** = điều phối; **CM** = chịu trách nhiệm chuyên môn; **TH** = thực thi trong quyền; **XN** = xác nhận dữ kiện; **TV** = tham vấn; **PD** = phê duyệt nếu được tổ chức ủy quyền. Không phải ma trận pháp lý hoặc RACI chính thức.

| Công việc | IC | TL / Operator | Service Owner | CS | Business Representative | Comms Lead |
| --- | --- | --- | --- | --- | --- | --- |
| Tuyên bố incident và phân cấp SEV | ĐP | XN kỹ thuật | TV | Cung cấp phản ánh | TV tác động | Nhận trạng thái để thông báo |
| Phân tích nguyên nhân và giải pháp | ĐP | CM / TH | CM về kiến trúc dịch vụ | Cung cấp tình huống thực | TV ưu tiên | Theo dõi nội dung đã xác minh |
| Ước lượng tác động người dùng | Tổng hợp | XN telemetry | XN phạm vi dịch vụ | XN phản ánh | XN nghiệp vụ | Diễn đạt theo đối tượng |
| Chọn biện pháp giảm thiểu | ĐP ưu tiên | CM, đề xuất và TH khi đủ quyền | Tư vấn rủi ro kỹ thuật | TV tác động khách | TV/PD theo ủy quyền | Chuẩn bị thông điệp |
| Phê duyệt change production | Điều phối quy trình | Không tự vượt quyền | PD chỉ khi được ủy quyền | — | PD chỉ khi đúng quyền | — |
| Hướng dẫn khách hàng | Thống nhất ưu tiên | XN workaround an toàn | XN giới hạn dịch vụ | TH theo playbook | XN ảnh hưởng nghiệp vụ | Soạn/phát nội dung được duyệt |
| Xác nhận phục hồi nghiệp vụ | ĐP tổng hợp | XN metric và kỹ thuật | XN sức khỏe dịch vụ | XN phản ánh/ticket | XN giao dịch và quy trình | Cập nhật trạng thái theo quyết định |
| Chuyển rủi ro tồn dư sang follow-up | ĐP owner | XN kỹ thuật | Nhận ownership dịch vụ | Nhận ticket hậu xử lý | Nhận nghiệp vụ/đối soát | Handoff cam kết thông tin |

Dấu **PD** chỉ có ý nghĩa **khi quyền đó thực sự được ghi nhận**. Trong nhiều tổ chức, người duyệt change, người phê duyệt thông báo pháp lý và người chấp nhận rủi ro tài chính là các vai khác nhau ngoài bảng này.

### Giao tiếp vòng khép kín (*closed-loop communication*)

1. CS báo: “Có thêm 12 ticket checkout không rõ trạng thái; 4 khách lo giao dịch bị trừ tiền”.
2. IC xác nhận đã nhận, giao TL/Service Owner kiểm tra trạng thái dữ liệu; Business Representative kiểm tra mức ưu tiên và tác động đơn hàng.
3. TL báo dữ kiện kỹ thuật với thời điểm và link; Service Owner xác minh điều kiện phục hồi an toàn.
4. Business Representative báo rủi ro khách hàng, khuyến nghị hạn chế thao tác hoặc escalations.
5. IC chốt ưu tiên, owner, checkpoint và người cần phê duyệt; Communications Lead chuẩn hóa thông điệp.
6. CS đọc lại hướng dẫn chính thức, áp dụng cho ticket; phản hồi các tình huống lệch giả thuyết vào incident record.

Mỗi vòng phải có **người chịu trách nhiệm và kết quả kỳ vọng**; tránh câu “đã chuyển nhóm kỹ thuật” rồi để vấn đề biến mất.

## 6. Đánh giá tác động: phân biệt tín hiệu kỹ thuật và trải nghiệm thật

Mức độ ảnh hưởng (severity) không nên chỉ dựa trên một đồ thị lỗi. Đội cần kết hợp **số liệu kỹ thuật, luồng nghiệp vụ, thời gian và mức chắc chắn** theo tiêu chí SEV của tổ chức.

### 6.1. Những thước đo không thể thay thế nhau

| Thước đo | Trả lời câu hỏi | Giới hạn diễn giải |
| --- | --- | --- |
| **Request error rate** | Bao nhiêu request thất bại trong tập đo? | Một khách hàng có thể gửi hàng trăm request; retry làm tăng số lần lỗi. |
| **Unique affected users** | Có bao nhiêu người dùng/tài khoản khác nhau chịu ảnh hưởng đã quan sát được? | Cần định nghĩa “bị ảnh hưởng”, loại bỏ trùng và tuân thủ quyền dữ liệu. |
| **Transaction success rate** | Bao nhiêu giao dịch nghiệp vụ hoàn tất đúng trạng thái? | Một response 200 không bảo đảm đơn hàng, thanh toán hay callback đã hoàn tất. |
| **Backlog/queue lag** | Bao nhiêu việc tồn và trễ xử lý? | Dịch vụ có thể nhận request mới bình thường nhưng còn công việc cũ. |
| **Support volume** | Khách đang phản ánh loại vấn đề gì, có tín hiệu mới không? | Ticket có thiên lệch mẫu, bị trùng, phụ thuộc việc khách có báo hay không. |
| **Business throughput** | Tốc độ tạo đơn, giao hàng, thanh toán, đối soát đang thay đổi thế nào? | Bị ảnh hưởng bởi mùa vụ, chiến dịch, chu kỳ hoạt động và yếu tố khác. |
| **Contractual/operational deadlines** | Cam kết hoặc mốc nghiệp vụ nào có nguy cơ bị vi phạm? | Cần xác minh điều khoản và mốc cụ thể, không tự suy ra nghĩa vụ pháp lý. |

Ví dụ: trong 10 phút có 10.000 lượt gọi API checkout, 2.000 lượt trả lỗi. **Request error rate = 20%** trong cửa sổ đó. Không thể từ con số này kết luận **20% khách hàng** đã bị ảnh hưởng hay **20% doanh thu** bị mất. Một khách có thể tự thử lại nhiều lần; có lỗi được xử lý lại thành công; một số đơn chưa rõ trạng thái.

### 6.2. Cách đưa ra ước lượng có trách nhiệm

Đại diện nghiệp vụ và CS cần kết hợp với Service Owner/TL để ghi:

- **Cửa sổ thời gian** và múi giờ: ví dụ 10:00–10:10 ICT, không dùng “lúc nãy”.
- **Đối tượng đo:** request, session, người dùng duy nhất, đơn hàng, giao dịch thanh toán hay webhook.
- **Nguồn và phương pháp:** dashboard, log có quyền phù hợp, hệ thống đơn hàng, đối soát, ticket tổng hợp.
- **Độ tin cậy:** đã xác minh, ước lượng sơ bộ hay đang kiểm chứng; dữ liệu thiếu/độ trễ nào có thể làm lệch kết luận.
- **Phạm vi:** vùng, phiên bản, tenant, khách hàng, nền tảng hoặc chức năng bị ảnh hưởng.
- **Hậu quả:** khả năng người dùng không hoàn tất luồng, dữ liệu cần đối soát và những điều cần làm tiếp.

Mẫu cập nhật:

~~~text
INC-042 | Đánh giá tác động lúc 10:18 ICT
Kỹ thuật: checkout-api region-a có 20% request 5xx (10:00–10:10).
Khách hàng: Support ghi 38 ticket về checkout trong 20 phút;
            số người dùng ảnh hưởng chưa được xác định đáng tin cậy.
Nghiệp vụ: tỷ lệ đơn hoàn tất giảm so với đường cơ sở cùng khoảng thời gian;
           số đơn chờ đối soát đang được Product/Payments kiểm tra.
Điều chưa rõ: đã có giao dịch nào bị ghi trùng/chưa ghi? Chưa thể khẳng định.
Owner xác minh: TL checkout (metric), CS Lead (ticket),
                Payments Owner (đối soát), Service Owner (sức khỏe dịch vụ).
Checkpoint kế tiếp: 10:30 ICT.
~~~

**Khi dữ kiện mâu thuẫn**, không chọn nguồn “đẹp” nhất. Ví dụ metric 5xx đã giảm nhưng Support còn báo checkout lỗi: cần xem phiên bản ứng dụng, vùng, độ trễ ticket, phân đoạn người dùng, retry và lỗi nghiệp vụ không hiện trong HTTP status.

## 7. Quy trình phối hợp theo vòng đời một incident

| Giai đoạn | Service Owner | Customer Support | Business Representative | Kết nối với Incident Command |
| --- | --- | --- | --- | --- |
| **Phát hiện/đánh giá** | Xác định dịch vụ, dependency, dấu hiệu bất thường, người trực. | Nhận và phân loại phản ánh, báo tín hiệu theo runbook. | Xác định luồng nghiệp vụ và thời điểm quan trọng. | IC tổng hợp, xác nhận SEV/đối tượng cần triệu tập. |
| **Thiết lập chỉ huy** | Giao đầu mối hiểu dịch vụ, cung cấp runbook và dashboard. | Giao Support Lead và kênh ticket, gắn incident ID. | Giao đầu mối nghiệp vụ/approver phù hợp. | IC phân vai, owner, checkpoint, nhịp truyền thông. |
| **Điều tra** | Giải thích kiến trúc, đánh giá giả thuyết và rủi ro dữ liệu. | Tổng hợp symptom, request ID an toàn, phản ánh mới. | Kiểm chứng tác động theo luồng nghiệp vụ và cam kết. | TL dẫn kỹ thuật; IC đổi ưu tiên khi tác động thay đổi. |
| **Giảm thiểu** | Đánh giá blast radius, tính tương thích và fallback. | Cập nhật FAQ, không phát workaround chưa kiểm chứng. | Đề xuất đánh đổi có căn cứ, huy động quyền phê duyệt. | IC điều phối; operator được quyền thực thi; Comms gửi thông tin đã duyệt. |
| **Theo dõi khôi phục** | Xác nhận SLI, dependency, backlog và trạng thái dịch vụ. | Kiểm tra ticket mới, ca khách còn lỗi và kết quả hướng dẫn. | Xác nhận giao dịch/luồng nghiệp vụ, việc đối soát tồn đọng. | IC đánh giá tiêu chí resolved; phân công rủi ro còn lại. |
| **Đóng/hậu kiểm** | Nhận việc cải tiến dịch vụ và runbook. | Chốt luồng xử lý ticket tồn, cung cấp insight khách hàng. | Phê duyệt xử lý hậu quả theo quyền, ưu tiên follow-up. | Timeline, postmortem không đổ lỗi, owner/hạn và diễn tập tiếp. |

### Trình tự xác nhận trước khi công bố phục hồi

~~~mermaid
sequenceDiagram
    participant TL as Technical Lead
    participant SO as Service Owner
    participant CS as Customer Support
    participant BR as Business Representative
    participant IC as Incident Commander
    participant CL as Communications Lead
    TL->>SO: Metric, thay đổi đã làm, rủi ro kỹ thuật còn lại
    SO-->>IC: Xác nhận sức khỏe dịch vụ, phụ thuộc và giới hạn
    CS-->>IC: Ticket mới, mẫu lỗi còn tồn, trường hợp cần hỗ trợ
    BR-->>IC: Tình trạng luồng nghiệp vụ, giao dịch/đối soát, mức ảnh hưởng
    IC->>IC: Đối chiếu tiêu chí khôi phục và rủi ro tồn dư
    alt Đủ tiêu chí
        IC->>CL: Xác nhận trạng thái resolved và nội dung cần công bố
        CL->>CS: FAQ/status page đã cập nhật, hướng dẫn hỗ trợ
    else Chưa đủ tiêu chí
        IC->>TL: Giao tiếp việc xác minh hoặc giảm thiểu
        IC->>CL: Duy trì trạng thái phù hợp, hẹn cập nhật tiếp theo
    end
~~~

Trình tự là ví dụ điều phối. Một số bước có thể làm song song; **không cần chờ mọi ticket khách hàng đóng** mới có thể đóng incident nếu ảnh hưởng dịch vụ đã được xác nhận khôi phục và tồn đọng có owner/rủi ro được chấp nhận đúng thẩm quyền. Ngược lại, việc HTTP 5xx giảm chưa đủ khi giao dịch vẫn đang thất bại.

## 8. Những quyết định khó phải xử lý công khai và có thẩm quyền

### 8.1. Tạm tắt chức năng để bảo vệ dữ liệu

Hệ thống đang tiếp tục nhận thanh toán nhưng có dấu hiệu webhook bị phát lại và ghi trùng. TL có thể đề xuất **tạm ngừng nhận giao dịch mới** để ngăn hậu quả; Service Owner đánh giá cách tắt an toàn và khả năng duy trì truy cập dữ liệu; Business Representative lượng hóa tác động doanh thu, vận hành và khách hàng; CS xác định hướng dẫn phù hợp; IC điều phối quyết định và quyền phê duyệt.

Một đề xuất tốt cần có:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| **Tình huống hiện tại** | Đang có tác động và bằng chứng nào? Điều gì còn chưa biết? |
| **Nếu tiếp tục** | Có thể có giao dịch trùng, sai lệch dữ liệu, tác động lan rộng không? |
| **Nếu tạm dừng** | Chức năng, nhóm người dùng, thời hạn/cam kết nào bị ảnh hưởng? |
| **Phương án hạn chế** | Có thể chỉ chặn một luồng/tenant/vùng/loại giao dịch không? |
| **Quyền quyết định** | Ai được phê duyệt change kỹ thuật, ai được chấp nhận ảnh hưởng nghiệp vụ? |
| **Tiêu chí mở lại** | Dữ kiện nào bảo đảm có thể bật chức năng an toàn? |
| **Thông báo/hỗ trợ** | Khách hàng cần biết gì và làm gì trong lúc tạm dừng? |

Khi thiếu dữ liệu quan trọng, cần nêu độ bất định. Không suy rằng “cứ tiếp tục kinh doanh bình thường” luôn tốt hơn “tạm dừng có kiểm soát”, hoặc ngược lại.

### 8.2. Phục hồi một phần và xử lý tác động tồn đọng

Có thể API checkout mới đã hoạt động, nhưng **các đơn tạo trước lúc rollback chưa được đối soát**. Lúc đó:

- Service Owner và TL xác nhận đường xử lý mới ổn định, theo dõi metric và backlog.
- Business Representative xác định trách nhiệm đối soát, ưu tiên trường hợp có rủi ro mất tiền hoặc ảnh hưởng vận hành.
- CS giữ ticket theo nhóm, thông báo hướng dẫn đã duyệt và phân luồng khách hàng có giao dịch chưa rõ.
- IC quyết định tiếp tục incident hay chuyển việc còn lại sang follow-up theo **tiêu chí resolved và mức rủi ro** đã thống nhất.
- Comms Lead mô tả chính xác “chức năng mới đã khôi phục; chúng tôi tiếp tục xử lý giao dịch bị ảnh hưởng trước đó”, không nói “mọi giao dịch đều đã hoàn tất” nếu chưa đúng.

### 8.3. Sự cố liên quan Security/Privacy hoặc pháp lý

Nếu CS ghi nhận người dùng thấy dữ liệu của tài khoản khác, cần báo ngay đầu mối bảo mật và IC theo quy trình. Service Owner hỗ trợ khoanh vùng hệ thống, TL thu thập bằng chứng theo hướng dẫn bảo mật, Business Representative hỗ trợ đánh giá đối tượng/cam kết, CS bảo vệ dữ liệu cá nhân trong ticket. Việc thông báo ra ngoài, khẳng định phạm vi rò rỉ hay cam kết xử lý chịu kiểm soát của Security/Privacy/Legal và người được ủy quyền.

Không để Business Representative hoặc CS tự xác nhận “không bị rò rỉ” chỉ vì không thấy alert. Không chia sẻ bằng chứng nhạy cảm trên kênh rộng hoặc cố xóa log để “làm sạch” trước khi điều tra.

## 9. Tình huống xuyên suốt: checkout lỗi, đơn hàng treo và quyết định hạn chế giao dịch

*Tình huống giả định dùng cho thực hành; số liệu, cấp SEV, giờ và vai trò minh họa, không phải ngưỡng của một hệ thống thật.*

### 9.1. Bối cảnh

Một nền tảng thương mại điện tử xử lý đơn hàng qua \`checkout-api\`, hàng đợi tạo đơn và nhà cung cấp thanh toán bên ngoài. Sau một thay đổi lúc **09:00 ICT**, tỷ lệ lỗi HTTP 5xx tăng từ **0,3% lên 24%** tại vùng A. Lúc **09:06**, Support bắt đầu nhận ticket “tiền đã trừ nhưng chưa thấy đơn”. IC tuyên bố **SEV-2 tạm thời** theo giả định runbook nội bộ, mở kênh incident và triệu tập TL, Service Owner, CS Lead, đại diện Payments/Product, Communications Lead, Scribe.

**Rủi ro cốt lõi:** chưa rõ thanh toán đã ghi nhận thành công tại nhà cung cấp nhưng bản ghi đơn hàng nội bộ chưa đồng bộ, hay chỉ là lỗi hiển thị; khách hàng có thể thử thanh toán lại.

### 9.2. Phối hợp theo thời gian

| Thời điểm (ICT) | Diễn biến và bằng chứng | Đóng góp của ba vai |
| --- | --- | --- |
| **09:06** | Support nhận nhiều phản ánh giao dịch không rõ trạng thái. | CS Lead phân nhóm ticket, lấy ID tham chiếu qua kênh có quyền và chuyển cấp; không yêu cầu khách gửi thông tin thẻ. |
| **09:09** | IC mở incident, yêu cầu đánh giá tác động. | Service Owner xác định luồng payment → order và các dependency; Payments Owner kiểm tra đối soát; CS cung cấp nhóm symptom. |
| **09:13** | 5xx vùng A 24%; chưa đủ chứng cứ root cause. | Service Owner cung cấp dashboard và trạng thái release; CS báo ticket tăng; Business Representative mô tả chức năng hoàn tất đơn bị ảnh hưởng. |
| **09:17** | TL phát hiện thay đổi timeout có tương quan với lỗi; đề xuất rollback. | Service Owner kiểm tra khả năng tương thích dữ liệu, retry và rollback. Business Representative đánh giá tác động nếu giao dịch mới tiếp tục đi qua vùng A. |
| **09:20** | Một số giao dịch có trạng thái mơ hồ; chưa chứng minh mất tiền hoặc trùng giao dịch. | CS đưa thông báo “không tự thử lại khi chưa kiểm tra trạng thái” sau khi được TL/Payments xác minh. Business Representative yêu cầu ưu tiên đối soát. |
| **09:24** | Đánh giá rollback giới hạn vùng A đủ điều kiện, có phê duyệt change theo quy trình. | Service Owner xác nhận rủi ro kỹ thuật; người được quyền thực thi; đại diện nghiệp vụ ghi nhận tác động tạm thời. |
| **09:32** | Rollback xong; tỷ lệ 5xx giảm còn 0,7%, nhưng backlog tạo đơn vẫn cao. | Service Owner yêu cầu kiểm tra queue lag và idempotency. CS tiếp tục ghi ticket trạng thái mơ hồ; Business Representative giữ việc đối soát là ưu tiên. |
| **09:50** | Giao dịch mới kiểm thử thành công, backlog đang giảm nhưng còn trường hợp tồn đọng. | Service Owner xác nhận SLI dịch vụ; Payments Owner xác nhận luồng mới đúng; CS chuẩn bị FAQ đối soát. |
| **10:10** | Tiêu chí khôi phục cho giao dịch mới đạt; các trường hợp cũ đã có luồng xử lý riêng và owner. | IC đánh giá điều kiện resolved; Business Representative chịu trách nhiệm kế hoạch đối soát; CS bảo đảm khách còn ticket có thời điểm phản hồi. |
| **10:15** | IC chuyển trạng thái theo chính sách và duyệt thông điệp. | Comms công bố khôi phục có giới hạn rõ; Service Owner nhận cải tiến kỹ thuật; CS và nghiệp vụ tiếp tục xử lý tồn đọng. |

Trong toàn bộ tình huống, **24% request lỗi không đồng nghĩa 24% khách hàng bị ảnh hưởng**. Cũng không thể nói “đã mất tiền” hoặc “không có mất tiền” trước khi đối soát đủ dữ liệu.

### 9.3. Một checkpoint có đủ ba tiếng nói

~~~text
IC: Tác động hiện tại là gì, và quyết định nào cần đưa ra trước 09:25?
TL: Checkout 5xx vùng A là 24%. Rollback có khả năng giảm lỗi,
    nhưng cần xác nhận tương thích dữ liệu và trạng thái giao dịch.
Service Owner: Release trước tương thích schema trong phạm vi đã kiểm tra.
               Cần giám sát queue và hành vi retry sau rollback.
CS Lead: Có 31 ticket về checkout trong 15 phút; 8 trường hợp nói
         trạng thái thanh toán chưa rõ. Chưa biết số người dùng ảnh hưởng.
Business Representative: Việc tạo đơn bị ảnh hưởng; ưu tiên ngăn
                         khách thử lại gây giao dịch trùng. Payments sẽ
                         đối soát các giao dịch mơ hồ và báo lúc 09:40.
IC: Tôi ưu tiên phương án rollback đã đánh giá. TL tiếp tục preflight,
    operator chỉ thực hiện khi đủ phê duyệt. Comms chuẩn bị cập nhật
    khách hàng dựa trên điều đã xác minh, không cam kết ETA.
Scribe: Ghi owner, quyền phê duyệt, rủi ro, điều kiện dừng và checkpoint.
~~~

Nếu không có CS, nhóm dễ bỏ sót giao dịch mơ hồ; nếu không có đại diện nghiệp vụ, đội có thể coi error rate giảm là đã xong; nếu không có Service Owner, nhóm có thể đánh giá thiếu tính tương thích dữ liệu khi rollback.

### 9.4. Bốn câu hỏi trước khi chuyển resolved

1. **Service Owner/TL:** checkout mới đã ổn định theo SLI và các phép kiểm thử chính chưa? Các dependency, queue và dữ liệu có tín hiệu bất thường nào?
2. **CS Lead:** còn phản ánh mới cùng triệu chứng không? Mẫu ticket mới có chỉ ra nhóm khách vẫn bị ảnh hưởng không? Hướng dẫn đang dùng có an toàn không?
3. **Business Representative/Payments:** giao dịch mới hoàn tất đúng không? Những trường hợp tồn đọng đã có owner, ưu tiên và quy trình đối soát/khắc phục rõ chưa?
4. **IC:** bằng chứng và rủi ro còn lại có đáp ứng tiêu chí đóng incident không; cần phê duyệt chấp nhận rủi ro nào; thông điệp cuối phải nêu giới hạn gì?

Nếu chưa đủ bằng chứng, giữ trạng thái đang theo dõi/giảm thiểu thích hợp. Nếu đã đủ và tác động tồn dư có người xử lý, việc đóng incident không xóa trách nhiệm hậu xử lý.

## 10. Thông tin truyền thông và bàn giao giữa các tuyến

**Communications Lead** sở hữu nhịp và quy trình biên tập/phát thông điệp đã được duyệt. Ba vai trong bài phải góp phần cho thông điệp chính xác:

- **Service Owner:** xác nhận dịch vụ nào, vùng nào, trạng thái thay đổi, mức độ phục hồi và các giới hạn kỹ thuật.
- **CS Lead:** câu hỏi khách đang hỏi, phản ánh mới, hướng dẫn và FAQ có phù hợp không.
- **Business Representative:** ảnh hưởng đến giao dịch, cam kết với đối tác, hành động người dùng có thể cần thực hiện, phần còn chờ xử lý.

### Mẫu cập nhật hỗ trợ khách hàng

~~~text
INCIDENT: INC-042 | 09:35 ICT | Trạng thái: đang theo dõi sau rollback
Đã xác minh: chức năng checkout đã cải thiện, tỷ lệ lỗi đang giảm.
Chưa xác minh: tình trạng cuối của một số giao dịch trước thời điểm thay đổi.
Hướng dẫn được TL/Payments xác nhận: không yêu cầu khách thực hiện lại
giao dịch chưa rõ trạng thái; sử dụng luồng kiểm tra đối soát chính thức.
Nhóm cần chuyển cấp: có dấu hiệu ghi trùng, sai số dư, dữ liệu người khác
hoặc khách hàng doanh nghiệp có hoạt động bị dừng.
Owner theo dõi ticket: Support Lead.
Owner đối soát: Payments/Product Owner.
Lần cập nhật tiếp: 09:50 ICT; status page [liên kết chính thức].
~~~

Thông điệp trên chỉ là minh họa. “Không thực hiện lại” phải dựa trên quyết định nghiệp vụ và kỹ thuật phù hợp, không dùng như khuyến nghị chung cho mọi hệ thống.

### Mẫu cập nhật cho lãnh đạo và nhóm nghiệp vụ

~~~text
INC-042 | 09:35 ICT | SEV-2 tạm thời
Tác động: lỗi checkout vùng A từ khoảng 09:00; 5xx đã giảm sau rollback.
Giới hạn: chưa có số người dùng ảnh hưởng chính xác; đang đối soát
giao dịch có trạng thái mơ hồ, chưa kết luận thiệt hại tài chính.
Ưu tiên: xác minh giao dịch mới, xử lý các trường hợp tồn đọng theo mức rủi ro.
Quyết định cần: nếu cần tạm hạn chế một luồng, xác định approver nghiệp vụ.
Owner: TL/Service Owner (kỹ thuật), Payments (đối soát), CS (ticket).
Checkpoint: 09:50 ICT; chưa có ETA đã được xác nhận cho toàn bộ hậu xử lý.
~~~

Không đưa số tiền ước tính hoặc tên khách hàng quan trọng vào kênh rộng nếu chưa được phép. Khi khách hàng có thỏa thuận thông báo riêng, phối hợp chủ tài khoản và quy trình contractual notification.

## 11. Bàn giao ca và rủi ro sau khi khôi phục

Ba vai trò phải bàn giao rõ **điều đã xác minh, điều còn chưa rõ và ai chịu trách nhiệm tiếp**. Thông điệp “sự cố đã xong” không đủ cho ca sau nếu còn dữ liệu cần khắc phục.

### Service Owner bàn giao

- Tình trạng phiên bản/config hiện tại, các thay đổi và link change đã được ghi.
- SLI, dashboard, khoảng ổn định, phụ thuộc còn rủi ro, hàng đợi/dữ liệu cần giám sát.
- Feature flag/chế độ vận hành tạm thời còn áp dụng và điều kiện bật lại.
- Việc kỹ thuật cần tiếp tục, owner, hạn, approval và phương án dừng nếu triệu chứng tái diễn.

### Customer Support bàn giao

- Số ticket đang mở theo **loại triệu chứng**, xu hướng ticket mới, nhóm khách còn cần phản hồi.
- Bản FAQ/macro hiện tại, thông báo đã gửi, những lời hứa cập nhật còn hiệu lực.
- Ticket rủi ro cao và luồng chuyển cấp có phân quyền; không chép dữ liệu nhạy cảm sang tài liệu rộng.
- Tiêu chí nào cho phép đóng ticket hoặc xác nhận khách đã được giải quyết.

### Business Representative bàn giao

- Ảnh hưởng nghiệp vụ đã xác minh, phép đo và giới hạn ước lượng.
- Quyết định rủi ro đã được duyệt, người duyệt và điều kiện hết hiệu lực.
- Công việc hậu xử lý: đối soát, hoàn tiền nếu có chính sách, báo cáo đối tác, xử lý đơn bị treo.
- Owner/hạn, luồng phê duyệt tiếp theo, lịch cập nhật lãnh đạo và hợp đồng có thể liên quan.

### Biểu mẫu handoff chung

~~~text
INCIDENT: [mã] | SEV: [mức] | Trạng thái: [...]
IC/TL/COMMS hiện tại: [...]
SERVICE OWNER: [người trực + dự phòng]
SUPPORT LEAD: [người trực + dự phòng]
BUSINESS REPRESENTATIVE: [vai trò + thẩm quyền]
TÁC ĐỘNG KHÁCH HÀNG ĐÃ XÁC MINH: [...]
TÁC ĐỘNG NGHIỆP VỤ / ƯỚC LƯỢNG CÓ GIỚI HẠN: [...]
THAY ĐỔI KỸ THUẬT ĐÃ THỰC HIỆN: [link, rủi ro tồn dư]
GIAO DỊCH/DỮ LIỆU/TICKET CHƯA XỬ LÝ: [số lượng, owner, ưu tiên]
CHỈ DẪN HỖ TRỢ KHÁCH HÀNG ĐƯỢC DUYỆT: [link FAQ]
PHÊ DUYỆT / CHẤP NHẬN RỦI RO CÒN HIỆU LỰC: [...]
CHECKPOINT / LỊCH CẬP NHẬT TIẾP: [giờ + múi giờ]
TIÊU CHÍ ĐÓNG PHẦN TỒN ĐỌNG: [...]
XÁC NHẬN NGƯỜI NHẬN BÀN GIAO: [...]
~~~

## 12. Postmortem không đổ lỗi: nhìn ra những lỗ hổng giữa các nhóm

Sau khi khôi phục, mỗi vai nên cung cấp bằng chứng giúp nhóm **hiểu điều kiện dẫn đến sự cố và sự chậm trễ ứng cứu**, thay vì tìm một người để quy trách nhiệm.

| Góc nhìn | Bằng chứng mang vào postmortem | Câu hỏi cải tiến |
| --- | --- | --- |
| **Service Owner** | Kiến trúc, dependency, alert, runbook, thay đổi, SLI và rủi ro phục hồi. | Tại sao hệ thống không phát hiện lệch trạng thái giao dịch? Runbook rollback cần kiểm tra tương thích nào? |
| **Customer Support** | Timeline phản ánh khách, nhóm ticket, FAQ đã dùng, các hướng dẫn gây hiểu nhầm hoặc bị chặn. | Vì sao khách hàng phát hiện một triệu chứng trước dashboard? CS thiếu tín hiệu/chỉ dẫn nào? |
| **Business Representative** | Diễn biến luồng nghiệp vụ, quyết định rủi ro, tác động kéo dài, deadline/đối soát. | Vì sao chưa có đường quyết định cho việc tạm tắt checkout hoặc xử lý giao dịch mơ hồ? |
| **IC/TL/Comms/Scribe** | Decision log, mốc escalations, kỹ thuật giảm thiểu, bản cập nhật và bằng chứng phục hồi. | Khâu phối hợp/approval nào gây chậm, thông điệp nào thiếu căn cứ, bước nào cần diễn tập lại? |

Ví dụ, thay nhận xét “CS báo quá chậm” bằng câu hỏi “Runbook chuyển cấp chưa có ngưỡng cho nhiều ticket cùng triệu chứng; cần tự động phát hiện xu hướng và bổ sung trực tiếp đường paging nào?”. Thay “Service Owner không có mặt” bằng việc bổ sung owner dự phòng và thực hành diễn tập khi người chính không trả lời.

### Chuyển phát hiện thành hành động có thể kiểm chứng

| Phát hiện | Action cụ thể | Cách kiểm chứng |
| --- | --- | --- |
| Metric 5xx giảm nhưng đơn vẫn treo | Bổ sung SLI “đơn hoàn tất”, queue lag và synthetic checkout vào tiêu chí recovered. | Game day giả lập lỗi webhook sau khi API đã khỏe. |
| CS hỏi từng kỹ sư vì không có FAQ | Tạo mẫu FAQ theo trạng thái, owner duyệt, kênh cập nhật tập trung. | Diễn tập 20 ticket giả lập, kiểm tra câu trả lời nhất quán. |
| Không rõ ai có quyền tạm dừng checkout | Ghi approver chính/dự phòng và phạm vi ủy quyền vào runbook. | Diễn tập khi approver chính vắng mặt. |
| Backlog đối soát không có owner sau resolved | Tạo action follow-up có owner, hạn, DoD và báo cáo tiến độ. | Xác minh ticket không biến mất khi đóng incident. |
| Tác động khách hàng ước lượng nhầm từ request | Chuẩn hóa phương pháp đếm người dùng/giao dịch, ghi nguồn và độ tin cậy. | Thử đối chiếu metric, support và dữ liệu giao dịch trong diễn tập. |

Mỗi action phải có **một người chịu trách nhiệm, hạn và tiêu chí hoàn thành**. Postmortem được hoàn thiện khi các bài học có thể chuyển thành thay đổi hệ thống và quy trình, không chỉ là bản tường thuật.

## 13. Những sai lệch thường gặp

| Sai lệch | Hậu quả | Cách sửa |
| --- | --- | --- |
| Service Owner tự coi mình là IC hoặc người phê duyệt mọi thay đổi. | Hai nguồn chỉ huy, vượt thẩm quyền. | Công bố vai trò; IC điều phối, approval theo policy, TL chịu chuyên môn kỹ thuật. |
| CS gửi mọi ticket thô lên kênh incident. | Nhiễu thông tin, rủi ro lộ dữ liệu, khó tìm xu hướng. | Tổng hợp symptom, thời gian, mức ảnh hưởng; liên kết ticket có quyền phù hợp. |
| Đếm ticket hoặc request lỗi thành người dùng bị ảnh hưởng. | Phóng đại/đánh giá thiếu tác động. | Xác định đơn vị đo và độ tin cậy; đối chiếu nhiều nguồn. |
| Đại diện nghiệp vụ yêu cầu “sửa xong trước 10:00” không có căn cứ. | Tạo ETA giả, đội kỹ thuật bị ép đổi an toàn lấy tốc độ. | Nêu deadline nghiệp vụ thực và yêu cầu phương án/độ bất định; không tự tạo ETA. |
| Đội kỹ thuật đóng khi health check xanh. | Bỏ sót giao dịch treo, dữ liệu lệch hoặc lỗi một nhóm khách. | Kiểm chứng hành trình người dùng và trạng thái nghiệp vụ. |
| CS tự bảo khách thử lại thanh toán. | Có thể tạo giao dịch/đơn trùng. | Chỉ dùng workaround đã được TL, Service Owner và nghiệp vụ xác minh. |
| Business Representative tự cho phép bỏ quy trình change. | Rủi ro mất dữ liệu và kiểm toán. | Tìm đúng change approver, data owner, Security/Legal theo chính sách. |
| Không công bố phạm vi chưa chắc chắn. | Người dùng hiểu rằng mọi thứ đã được xác minh. | Phân biệt xác minh, ước lượng và điều chưa biết; cập nhật theo thời gian. |
| Tình huống rò rỉ dữ liệu bị xử lý như lỗi ứng dụng thường. | Bỏ lỡ điều tra và nghĩa vụ thông báo chuyên biệt. | Kích hoạt Security/Privacy response và kiểm soát quyền thông tin. |
| Sau resolved không ai chịu trách nhiệm ticket tồn. | Khách hàng vẫn bị ảnh hưởng dù incident đã đóng. | Giao follow-up có owner, hạn, cách kiểm chứng, lịch trả lời. |

## 14. Checklist ứng cứu theo vai trò

### Service Owner

- [ ] Tôi biết dịch vụ, dependency, người trực và đường escalation đang liên quan.
- [ ] Tôi đã cung cấp dashboard, SLI/SLO áp dụng, runbook và tiêu chí kiểm chứng phục hồi.
- [ ] Tôi phân biệt giả thuyết kỹ thuật với dữ kiện đã xác minh.
- [ ] Tôi đã nêu rủi ro về dữ liệu, phiên bản, queue, retry, failover và blast radius cho TL/IC.
- [ ] Tôi đã xác nhận quyền phê duyệt/điều kiện tiên quyết của thay đổi thay vì suy từ chức danh.
- [ ] Tôi đã hỗ trợ kiểm tra tình trạng luồng nghiệp vụ, dependency và tác động phụ sau mitigation.
- [ ] Những rủi ro tồn dư có owner, hạn, cách giám sát và runbook follow-up.

### Customer Support

- [ ] Tôi đã báo tín hiệu nghi incident theo ngưỡng của runbook, gắn incident ID vào nhóm ticket.
- [ ] Ticket được phân loại theo symptom, thời gian và phạm vi; loại bỏ trùng khi thống kê.
- [ ] Tôi chỉ dùng ID tham chiếu/dữ liệu theo quyền; không thu thập secret hay dữ liệu thẻ trong chat.
- [ ] Tôi đã báo các trường hợp mất tiền, trùng đơn, mất dữ liệu hoặc nghi bảo mật đúng đường.
- [ ] Mọi hướng dẫn khách hàng được kiểm chứng và thống nhất với Comms/Product/TL.
- [ ] Tôi không tự hứa ETA, kết luận root cause hay chính sách bồi thường.
- [ ] Ticket còn mở có owner, hạn trả lời và cách xác nhận kết quả.

### Business Representative

- [ ] Tôi đã chỉ rõ chức năng và nhóm khách hàng/đối tác nào quan trọng, vì sao.
- [ ] Tôi nêu tác động có đơn vị đo, nguồn, thời gian và mức chắc chắn.
- [ ] Tôi đã làm rõ các deadline/cam kết thật có thể ảnh hưởng ưu tiên ứng cứu.
- [ ] Với phương án có đánh đổi nghiệp vụ, tôi đã nêu lợi ích, chi phí, rủi ro và approver.
- [ ] Tôi không thay người có quyền change kỹ thuật, Data Owner, Security hoặc Legal.
- [ ] Tôi đã xác minh luồng nghiệp vụ sau mitigation, cả giao dịch cũ lẫn mới nếu liên quan.
- [ ] Tôi đã nhận owner cho đối soát, xử lý tồn đọng, cam kết với đối tác và hành động sau incident.

### Checklist chung trước khi chuyển trạng thái khôi phục

- [ ] IC/TL/Service Owner thống nhất tình trạng kỹ thuật hiện tại và bằng chứng kèm theo.
- [ ] CS xác minh không có nhóm triệu chứng mới quan trọng chưa được điều tra.
- [ ] Business Representative xác nhận luồng nghiệp vụ chính hoạt động hoặc rủi ro tồn đọng đã được xử lý đúng thẩm quyền.
- [ ] Communications Lead biết chính xác phần đã khôi phục và phần còn tồn đọng.
- [ ] Owner và thời hạn của ticket, đối soát, điều tra hậu sự cố được ghi nhận.
- [ ] Tiêu chí resolved của tổ chức đã đạt; quyết định và thời điểm được ghi vào timeline.

## 15. Bài tập tình huống và gợi ý đánh giá

### Bài tập A — Ba nguồn dữ liệu mâu thuẫn

TL báo HTTP 5xx chỉ còn 0,4%. CS vẫn nhận phản ánh “không có đơn hàng”. Business Representative thấy số đơn tạo mới thấp hơn đường cơ sở. Service Owner cần kiểm tra gì và IC nên quyết định thế nào?

*Gợi ý:* Kiểm tra tỷ lệ giao dịch hoàn tất, queue lag, webhook, trạng thái payment/order, phân vùng/tenant và độ trễ của metric. CS cung cấp mẫu ticket an toàn; nghiệp vụ xác minh số đơn và so sánh theo cửa sổ tương ứng. IC giữ trạng thái theo dõi hoặc tiếp tục ứng cứu cho đến khi đủ tiêu chí; không đóng chỉ dựa vào 5xx.

### Bài tập B — Khách hàng hỏi có mất tiền không

CS nhận một ticket báo tiền đã bị trừ hai lần nhưng trên giao diện chỉ có một đơn. Chưa có kết quả đối soát. Hãy viết hai câu trả lời: một câu gửi khách hàng, một câu chuyển cấp nội bộ.

*Gợi ý cho khách:* “Chúng tôi đã tiếp nhận trường hợp giao dịch có trạng thái chưa nhất quán và đang chuyển bộ phận chuyên trách kiểm tra. Chúng tôi chưa đủ dữ liệu để xác nhận kết quả cuối; bạn sẽ nhận phản hồi qua [kênh hỗ trợ] theo [mốc cập nhật đã được duyệt].”

*Gợi ý nội bộ:* “Ticket [ID được phân quyền] có nghi vấn ghi trùng thanh toán; cần Payments/Data Owner đối soát, đánh giá mức độ rủi ro và báo IC nếu mẫu lỗi lan rộng.” Không chép số thẻ hoặc dữ liệu nhạy cảm vào kênh incident.

### Bài tập C — Dừng tính năng hay duy trì nhận đơn?

Checkout vẫn nhận được giao dịch nhưng xử lý trùng một số trường hợp. TL đề xuất tắt luồng thanh toán mới để bảo vệ dữ liệu; đại diện kinh doanh muốn tiếp tục vì đang có chiến dịch. Ai quyết định?

*Gợi ý:* TL/Service Owner trình bày rủi ro kỹ thuật, phạm vi và biện pháp giảm thiểu; Business Representative lượng hóa tác động nghiệp vụ và tìm người có **quyền chấp nhận rủi ro**; IC điều phối ưu tiên, thay đổi và escalations. Operator chỉ thao tác sau phê duyệt cần thiết. Không xem ý muốn của một vai là đủ để bỏ giới hạn an toàn.

### Bài tập D — Xác nhận khôi phục có phần tồn đọng

API hoạt động ổn định suốt khoảng giám sát được quy định, nhưng còn 65 giao dịch cần đối soát. Hãy xác định điều kiện có thể chuyển resolved và những trách nhiệm vẫn phải tiếp tục.

*Gợi ý:* Kiểm chứng giao dịch mới, tác động hiện tại và tiêu chí resolved của đội; đánh giá rủi ro/tác động của 65 giao dịch. Nếu chính sách cho phép resolved khi hệ thống đã ổn định và phần tồn có owner, hạn, luồng xử lý/phê duyệt, IC có thể đóng incident với thông báo rõ giới hạn. CS/Business/Payments vẫn chịu trách nhiệm xử lý và cập nhật khách hàng.

### Bài tập E — Diễn tập khoảng trống ownership

Trong game day, Service Owner chính không trả lời, CS có 30 ticket cùng triệu chứng, Product Owner đang nghỉ và một đối tác yêu cầu ETA. Hãy xây bảng ngắn cho: **vai trò dự phòng cần gọi**, **dữ kiện có thể công bố**, **điều chưa thể kết luận**, **giờ cập nhật tiếp** và **người có thẩm quyền cần tìm**.

*Gợi ý:* Mục tiêu là đánh giá liệu runbook có owner dự phòng, luồng Support escalation, business approver và Communications Lead hay không. Không cho người trực tự hứa ETA chỉ để trả lời đối tác; ghi quyết định thiếu quyền thành blocker cần IC xử lý.

## Ghi nhớ

**Service Owner bảo đảm dịch vụ có người hiểu và chịu trách nhiệm về độ tin cậy; Customer Support mang trải nghiệm khách hàng vào phòng ứng cứu và hướng dẫn người dùng an toàn; Business Representative làm rõ mức ảnh hưởng cùng các quyết định nghiệp vụ cần thẩm quyền.** IC dùng ba nguồn thông tin này để ưu tiên và điều phối, TL dẫn dắt giải pháp, người được phép thực hiện thay đổi, Communications Lead cập nhật người nhận. Khôi phục được xác nhận bằng **cả tín hiệu kỹ thuật lẫn kết quả nghiệp vụ**, trong khi các trường hợp khách hàng và rủi ro tồn đọng luôn có người tiếp tục theo đuổi sau sự cố.
