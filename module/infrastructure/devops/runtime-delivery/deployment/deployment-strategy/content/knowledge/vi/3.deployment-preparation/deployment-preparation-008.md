# Phân công người thực thi, người phê duyệt và người ứng phó sự cố

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, chuẩn bị triển khai không chỉ là chuẩn bị image, manifest và lệnh phát hành. Nhóm cần xác định rõ ai thực hiện từng bước, ai có quyền cho phép thay đổi đi tiếp, và ai điều phối khi bản phát hành gây ảnh hưởng đến dịch vụ. Ba trách nhiệm này phải được thống nhất trước khi mở cửa sổ triển khai.

Việc phân vai đặc biệt quan trọng khi lựa chọn Recreate, Rolling Update, Blue-Green hoặc Canary. Mỗi chiến lược có cách chuyển lưu lượng, mức tiêu thụ tài nguyên và phạm vi ảnh hưởng khác nhau. Nếu không xác định người theo dõi sức khỏe, người ra quyết định dừng rollout và người thực hiện rollback, nhóm có thể mất thời gian tranh luận ngay trong lúc dịch vụ đang suy giảm.

Sau bài học, người học có thể phân biệt trách nhiệm của người thực thi, người phê duyệt và người ứng phó sự cố; lập ma trận RACI; xác định quyền go/no-go, dừng rollout và rollback; tổ chức bàn giao và phối hợp xử lý sự cố trên Kubernetes hoặc cloud.

## 1. Vì sao phải phân công trước khi triển khai?

Một bản phát hành thường gồm nhiều hoạt động: xác nhận phạm vi thay đổi, kiểm tra tương thích dữ liệu, duyệt kế hoạch, triển khai tài nguyên, chuyển lưu lượng, theo dõi metric, quyết định tiếp tục hoặc rollback, rồi xác nhận dịch vụ ổn định. Những hoạt động này có thể do nhiều người hoặc nhiều nhóm phụ trách.

Nếu quyền hạn không rõ, một số tình huống dễ xảy ra:

- Người thực thi tự quyết định tiếp tục dù tỷ lệ lỗi đã vượt ngưỡng đã thống nhất.
- Người phê duyệt không biết ai đang thao tác trên cluster hoặc cloud, nên không thể xác nhận trạng thái thực tế.
- Người trực ứng phó sự cố phát hiện vấn đề nhưng không biết ai có quyền dừng rollout hoặc chuyển route về phiên bản cũ.
- Nhiều người cùng sửa cấu hình hoặc chạy rollback, làm các thao tác xung đột và khó xác định thay đổi nào đã có hiệu lực.
- Người có quyền truy cập hoặc kiến thức cần thiết không có mặt trong cửa sổ triển khai; nhóm phải chờ tìm người thay thế.

Phân công tốt giúp mỗi quyết định có một người chịu trách nhiệm cuối cùng, mỗi thao tác có người thực hiện, và các bên liên quan biết khi nào cần được thông báo. Nó cũng tạo dấu vết kiểm toán: ai phê duyệt, ai triển khai, ai quan sát, ai quyết định rollback và kết quả cuối cùng là gì.

## 2. Ba trách nhiệm cốt lõi

### 2.1. Người thực thi (Implementer / Operator)

Người thực thi trực tiếp triển khai thay đổi theo kế hoạch đã được duyệt. Vai trò này có thể là kỹ sư DevOps, SRE, platform engineer hoặc kỹ sư dịch vụ được phân quyền thao tác trên môi trường đích.

Trước triển khai, người thực thi cần:

- Xác nhận đúng dịch vụ, môi trường, namespace, phiên bản image, manifest và phạm vi thay đổi.
- Kiểm tra quyền truy cập, công cụ, kết nối và tài nguyên cần thiết; biết cách quay lại phiên bản trước.
- Đọc runbook, các bước chuyển lưu lượng, health check, điều kiện dừng và lệnh rollback.
- Xác nhận với người phê duyệt rằng các điều kiện bắt đầu đã đạt; không tự ý mở rộng phạm vi so với change đã duyệt.

Trong khi triển khai, người thực thi:

- Thực hiện từng bước theo thứ tự và thông báo các checkpoint quan trọng.
- Theo dõi kết quả thao tác, trạng thái Pod hoặc instance, endpoint, health check và cảnh báo.
- Ghi lại thời điểm, phiên bản, lệnh hoặc thao tác chính, kết quả và sai lệch so với kế hoạch.
- Tạm dừng rollout khi phát hiện điều kiện dừng đã định trước hoặc khi trạng thái thực tế khác đáng kể so với kế hoạch.
- Chỉ tiếp tục, chuyển lưu lượng hoặc rollback theo quyền đã được giao và quy trình đã thống nhất.

Người thực thi không nên che giấu lỗi thao tác hoặc tự thay đổi ngưỡng chấp nhận rủi ro trong lúc phát hành. Khi gặp lỗi ngoài runbook, cần báo cho người điều phối và người có quyền quyết định, đồng thời giữ lại bằng chứng cần thiết để chẩn đoán.

### 2.2. Người phê duyệt (Approver)

Người phê duyệt đánh giá thay đổi có đủ điều kiện để bắt đầu hoặc chuyển sang giai đoạn tiếp theo hay không. Tùy quy trình tổ chức, người này có thể là service owner, change manager, engineering lead hoặc người được ủy quyền.

Người phê duyệt cần kiểm tra:

- Mục tiêu, phạm vi, môi trường, thời điểm và mức độ ảnh hưởng của thay đổi.
- Kết quả kiểm thử, đánh giá rủi ro, tương thích API và dữ liệu, kế hoạch migration và backup nếu cần.
- Chiến lược triển khai có phù hợp với yêu cầu downtime, tài nguyên và khả năng rollback không.
- Người thực thi, người theo dõi, người ứng phó sự cố và người thay thế đã được xác nhận.
- Dashboard, cảnh báo, SLO, ngưỡng dừng, tiêu chí thành công và quy trình thông báo đã sẵn sàng.

Người phê duyệt đưa ra quyết định **Go / No-Go** tại thời điểm đã định. Go có nghĩa là các điều kiện bắt buộc đã được đáp ứng và có thể bắt đầu trong phạm vi được duyệt. No-Go có nghĩa là hoãn hoặc hủy thay đổi cho đến khi các điều kiện còn thiếu được giải quyết. Nếu dữ liệu, sức khỏe hệ thống hoặc năng lực rollback chưa được xác minh, quyết định hoãn là một kết quả hợp lệ.

Người phê duyệt cũng xác định trước những thay đổi nào cần phê duyệt lại, chẳng hạn đổi image, mở rộng phạm vi người dùng, thay đổi migration, vượt ngưỡng downtime hoặc bỏ qua một bước kiểm tra. Không nên yêu cầu phê duyệt lại cho mọi thao tác nhỏ đã nằm trong runbook, vì điều đó làm chậm phản ứng mà không tăng kiểm soát thực chất.

### 2.3. Người ứng phó sự cố (Incident Responder)

Người ứng phó sự cố là người được gọi khi bản phát hành làm giảm chất lượng hoặc tính sẵn sàng của dịch vụ. Đây có thể là kỹ sư on-call của dịch vụ, SRE, platform engineer, DBA hoặc chuyên gia của thành phần bị ảnh hưởng.

Trong thực tế nên phân biệt hai trách nhiệm thường được gộp dưới tên gọi này:

- **Incident Commander (IC):** điều phối sự cố, xác định mức độ nghiêm trọng, phân công người xử lý, giữ một kênh thông tin thống nhất, theo dõi tác động và điều phối quyết định khôi phục. IC chịu trách nhiệm về nhịp điều hành và trạng thái chung của sự cố.
- **Technical Responder:** điều tra và xử lý kỹ thuật ở thành phần được giao, ví dụ ứng dụng, Kubernetes, mạng, database, queue hoặc cloud load balancer. Người này thu thập bằng chứng, đề xuất biện pháp và thực hiện hành động kỹ thuật theo quyền được cấp.

Ở nhóm nhỏ, một người có thể kiêm cả hai trách nhiệm. Với dịch vụ quan trọng hoặc sự cố lớn, nên tách người điều phối khỏi người trực tiếp sửa hệ thống để IC giữ được bức tranh tổng thể và tránh bỏ sót liên lạc.

Người ứng phó sự cố cần biết cách nhận diện tác động, kích hoạt runbook, yêu cầu dừng rollout, chuyển sang phương án giảm thiểu và xác nhận dịch vụ hồi phục. Họ cần có quyền truy cập phù hợp hoặc biết rõ cách gọi đúng người có quyền. Không nên cấp quyền quản trị rộng cho tất cả người trực; hãy dùng quyền tối thiểu cần thiết và quy trình nâng quyền khẩn cấp đã được chuẩn bị.

## 3. Vai trò phối hợp và người chịu trách nhiệm cuối cùng

Ba vai trò cốt lõi thường cần thêm một người điều phối phát hành hoặc chủ sở hữu dịch vụ. Người này giữ kế hoạch, tập hợp bằng chứng, xác nhận các bên có mặt và tổng kết kết quả. Họ không nhất thiết phải là người chạy lệnh hoặc người phê duyệt.

Một cấu trúc điển hình gồm:

| Vai trò | Trách nhiệm chính | Quyết định hoặc đầu ra |
|---|---|---|
| Release Owner / Service Owner | Điều phối kế hoạch, xác nhận phạm vi và mức sẵn sàng, theo dõi kết quả phát hành | Kế hoạch phát hành, đề xuất Go/No-Go, xác nhận hoàn tất |
| Implementer / Operator | Thực hiện thay đổi và ghi lại kết quả | Thao tác triển khai, chuyển lưu lượng, dừng rollout hoặc rollback theo ủy quyền |
| Approver | Đánh giá rủi ro và cho phép thay đổi trong phạm vi chính sách | Quyết định Go/No-Go và phê duyệt ngoại lệ cần thiết |
| Incident Commander | Điều phối ứng phó khi có sự cố | Phân công xử lý, xác định nhịp cập nhật, điều phối khôi phục |
| Technical Responder | Điều tra và sửa thành phần kỹ thuật | Bằng chứng chẩn đoán, biện pháp giảm thiểu, xác nhận kỹ thuật |
| Observer / Scribe / Communications | Theo dõi dashboard, ghi nhật ký quyết định, cập nhật bên liên quan | Timeline, số liệu quan sát và thông báo trạng thái |

Một người có thể đảm nhận nhiều vai trò khi quy mô nhóm nhỏ, nhưng phải nói rõ họ đang hành động trong vai trò nào tại từng thời điểm. Với thay đổi có rủi ro cao, nên có phê duyệt độc lập với người thực thi theo chính sách quản lý thay đổi của tổ chức.

## 4. Dùng ma trận RACI để tránh bỏ sót trách nhiệm

RACI là cách mô tả trách nhiệm cho từng hoạt động:

- **R — Responsible:** người trực tiếp thực hiện công việc.
- **A — Accountable:** người chịu trách nhiệm cuối cùng về kết quả của hoạt động và có quyền quyết định tương ứng. Mỗi hoạt động nên có đúng một A.
- **C — Consulted:** người được hỏi ý kiến trước khi quyết định hoặc thực hiện.
- **I — Informed:** người cần được thông báo về tiến độ hoặc kết quả.

Ví dụ ma trận cho một lần triển khai production:

| Hoạt động | Release Owner | Implementer | Approver | Incident Commander | Technical Responder / Observer |
|---|---|---|---|---|---|
| Xác định phạm vi và kế hoạch | A/R | C | C | I | C |
| Kiểm tra manifest, kiểm thử và tương thích dữ liệu | A | R | C | I | C |
| Xác nhận dashboard, ngưỡng dừng và rollback | A | R | C | C | C |
| Quyết định Go/No-Go | R | C | A | I | I |
| Thực hiện triển khai theo kế hoạch | A | R | I | I | C |
| Theo dõi sức khỏe và báo cáo checkpoint | A | R | I | C | R |
| Điều phối khi phát sinh sự cố | C | R | I | A/R | R |
| Chẩn đoán thành phần bị ảnh hưởng | I | C | I | A | R |
| Quyết định rollback trong phạm vi đã ủy quyền | C | C | I | A | C |
| Thực hiện rollback theo quyết định | I | R | I | A | C |
| Xác nhận dịch vụ hồi phục và đóng sự cố | A | C | I | R | R |
| Tổng kết phát hành và bài học | A/R | C | I | C | C |

Ma trận trên là ví dụ để điều chỉnh theo cơ cấu thực tế. Với hoạt động “theo dõi”, có thể phân công một observer độc lập để đọc dashboard trong khi implementer thao tác. Với hoạt động chẩn đoán, IC chịu trách nhiệm điều phối tổng thể còn technical responder chịu trách nhiệm thực hiện điều tra chuyên môn. Nếu tổ chức dùng quy trình phê duyệt hoặc phân quyền khác, hãy sửa ma trận để phản ánh đúng chính sách, không sao chép máy móc.

## 5. Quyền dừng, tiếp tục và rollback phải được định nghĩa trước

Go/No-Go trước khi triển khai và quyết định rollback trong khi triển khai là hai thời điểm khác nhau. Nhóm cần thống nhất quyền hạn cho từng loại quyết định.

| Quyết định | Người có trách nhiệm chính | Điều kiện cần thống nhất |
|---|---|---|
| Bắt đầu triển khai | Approver | Checklist đạt, đúng cửa sổ, đúng phạm vi và đủ người trực |
| Tạm dừng rollout | Implementer có quyền dừng an toàn; IC có thể yêu cầu dừng | Metric vượt ngưỡng, health check thất bại, rollout không tiến triển hoặc phát hiện sai lệch |
| Tiếp tục sau checkpoint | Release Owner theo điều kiện đã duyệt; xin Approver khi vượt phạm vi | Số liệu đạt ngưỡng, không có cảnh báo nghiêm trọng, các điều kiện tiếp tục được đáp ứng |
| Rollback theo ngưỡng đã định | IC điều phối; Implementer thực hiện | Runbook và quyền rollback đã được phê duyệt trước; điều kiện kích hoạt được ghi rõ |
| Ngoại lệ hoặc thay đổi vượt phạm vi | Approver hoặc người có thẩm quyền theo chính sách | Đánh giá lại rủi ro, dữ liệu, downtime và tác động kinh doanh |

Người thực thi nên được quyền dừng một thao tác đang diễn ra khi thấy nguy cơ rõ ràng. Dừng an toàn thường có thể đảo ngược và giúp nhóm có thời gian đánh giá. Việc tiếp tục rollout sau khi đã dừng cần dựa trên tiêu chí đã thống nhất.

Không nên buộc IC chờ một cuộc họp phê duyệt mới để thực hiện rollback khẩn cấp nếu điều kiện kích hoạt và quyền đó đã được duyệt trong runbook. Ngược lại, nếu hành động vượt phạm vi được ủy quyền, chẳng hạn thay đổi schema phá hủy hoặc ảnh hưởng đến nhiều dịch vụ, cần gọi đúng người có thẩm quyền. Hãy ghi rõ quy tắc này trong kế hoạch để không phải diễn giải quyền hạn giữa sự cố.

## 6. Phân vai theo chiến lược triển khai

### 6.1. Recreate

Recreate dừng phiên bản hiện tại trước khi tạo phiên bản mới cho cùng workload. Người phê duyệt phải xác nhận cửa sổ downtime, mức ảnh hưởng chấp nhận được và cách thông báo cho người dùng. Người thực thi kiểm tra image cũ, image mới, thứ tự dừng/khởi động, thời gian startup và health check. Người ứng phó sự cố cần sẵn sàng nếu phiên bản mới không khởi động hoặc dữ liệu sau migration không tương thích với phiên bản cũ.

Trước khi bắt đầu, cần chỉ định ai có quyền hủy phát hành nếu thời gian downtime vượt ngưỡng. Runbook phải có thời điểm quyết định khôi phục phiên bản cũ; không chờ vô thời hạn trong khi dịch vụ không có endpoint sẵn sàng.

### 6.2. Rolling Update

Rolling Update thay thế Pod theo từng phần, nên `v1` và `v2` có thể cùng phục vụ trong thời gian chuyển tiếp. Người thực thi chịu trách nhiệm cấu hình `maxSurge`, `maxUnavailable`, readiness probe và theo dõi tiến trình rollout. Người phê duyệt xác nhận hai phiên bản tương thích với database, API, message và cache trong thời gian cùng tồn tại.

Người quan sát hoặc người ứng phó theo dõi tỷ lệ lỗi, độ trễ, số Pod Ready/NotReady và tình trạng tài nguyên. Nếu rollout bị treo hoặc chất lượng giảm, IC yêu cầu dừng và điều phối quyết định tiếp tục hay rollback theo ngưỡng đã duyệt.

### 6.3. Blue-Green

Blue-Green giữ môi trường hiện tại và môi trường mới cùng tồn tại. Người thực thi triển khai và kiểm thử Green, xác nhận health check rồi chuyển route hoặc selector theo kế hoạch. Người phê duyệt xác nhận Green đã qua kiểm thử, đủ tài nguyên và tương thích với dữ liệu dùng chung trước khi chuyển lưu lượng production.

Người ứng phó cần biết route nào đưa lưu lượng về Blue, ai có quyền đổi route và điều kiện nào kích hoạt chuyển ngược. Blue chỉ là phương án rollback khi môi trường đó còn khỏe, đủ tài nguyên và vẫn đọc được dữ liệu mà Green có thể đã ghi.

### 6.4. Canary

Canary đưa phiên bản mới đến một phần lưu lượng rồi tăng dần khi số liệu đạt yêu cầu. Người phê duyệt thống nhất các bước tăng tỷ lệ, thời gian quan sát, metric và ngưỡng dừng. Người thực thi cấu hình weighted routing hoặc công cụ rollout, xác minh tỷ lệ thực tế và ghi lại từng checkpoint.

Người ứng phó theo dõi khác biệt giữa nhóm canary và nhóm ổn định, bao gồm tỷ lệ lỗi, độ trễ và chỉ số nghiệp vụ. Khi canary vượt ngưỡng, IC yêu cầu đưa trọng số về phiên bản ổn định; implementer thực hiện và technical responder điều tra nguyên nhân. Không tăng tỷ lệ chỉ vì Pod đang `Ready` nếu metric nghiệp vụ chưa đạt.

## 7. Chuẩn bị bàn giao và liên lạc trong cửa sổ triển khai

Trước cửa sổ phát hành, Release Owner nên gửi một bản tóm tắt ngắn cho tất cả người tham gia. Bản tóm tắt cần có:

- Tên dịch vụ, môi trường, change ID, phiên bản hiện tại và phiên bản đích.
- Thời gian bắt đầu, thời gian kết thúc dự kiến, thời gian downtime được phép và kênh liên lạc chính.
- Tên người thực thi, người phê duyệt, IC, technical responder, observer và người thay thế; xác nhận họ đã sẵn sàng.
- Các bước triển khai, checkpoint, metric, ngưỡng dừng, tiêu chí thành công và lệnh hoặc thao tác rollback.
- Các phụ thuộc có thể bị ảnh hưởng: database, queue, cache, API, DNS, ingress, load balancer hoặc dịch vụ bên thứ ba.
- Quy tắc cập nhật trạng thái và người chịu trách nhiệm thông báo cho nhóm hỗ trợ hoặc người dùng.

Trong lúc triển khai, dùng một kênh điều phối chính để tránh thông tin phân tán. Người thực thi thông báo trước các thao tác có tác động lớn như dừng Pod, migration hoặc chuyển route. Observer ghi lại thời gian và kết quả. IC phát thông báo khi sự cố được kích hoạt, cập nhật mức độ ảnh hưởng và điều phối các nhóm xử lý. Release Owner giữ liên lạc với chủ sở hữu dịch vụ và các bên kinh doanh.

Khi đổi ca, người bàn giao phải nói rõ phiên bản nào đang nhận lưu lượng, rollout đang ở bước nào, metric có bất thường gì, hành động nào đã thực hiện, quyết định nào đang chờ và điều kiện rollback còn hiệu lực hay không. Không bàn giao chỉ bằng câu “đang deploy”.

## 8. Ví dụ thực hành: triển khai `v2` của dịch vụ checkout trên Kubernetes

Giả sử nhóm chuẩn bị phát hành `checkout:v2` cho một Deployment sáu replica. `v2` có thay đổi schema database và được triển khai bằng Rolling Update. Nhóm phân công như sau:

| Người / vai trò | Phân công trong ví dụ |
|---|---|
| Linh — Release Owner | Điều phối lịch, xác nhận checklist, giữ liên lạc với chủ sở hữu dịch vụ |
| Minh — Implementer | Kiểm tra manifest, chạy rollout, theo dõi Pod và thực hiện rollback khi được chỉ đạo |
| An — Approver | Xem xét migration, tương thích `v1`/`v2`, ngưỡng dừng và quyết định Go/No-Go |
| Huy — Incident Commander | Điều phối nếu tỷ lệ lỗi hoặc độ trễ vượt ngưỡng; gọi thêm chuyên gia khi cần |
| Nhóm Database và SRE — Technical Responders | Kiểm tra migration, connection pool, metric và khả năng phục hồi |

**Trước phát hành:** An xác nhận migration dùng cách mở rộng tương thích, `v1` vẫn đọc được schema sau khi thêm trường mới, backup và kế hoạch phục hồi đã được kiểm tra. Minh xác minh image, namespace, replica, probes, `maxSurge`, `maxUnavailable` và revision trước đó. Linh xác nhận mọi người có mặt, dashboard hoạt động và thời gian triển khai đã được thông báo. An đưa ra quyết định Go.

**Trong rollout:** Minh bắt đầu cập nhật và thông báo từng checkpoint. Nhóm SRE quan sát số Pod Ready, tỷ lệ lỗi và p95 latency; nhóm Database theo dõi kết nối và truy vấn. Linh ghi lại thời gian và kết quả. Nếu một Pod `v2` liên tục không Ready hoặc tỷ lệ lỗi vượt ngưỡng, Minh dừng rollout và báo Huy.

**Khi phát sinh sự cố:** Huy xác nhận sự cố, phân công SRE kiểm tra log và Database kiểm tra migration, đồng thời yêu cầu giữ nguyên trạng thái rollout để tránh tăng thêm mức ảnh hưởng. Theo runbook đã duyệt, Huy quyết định rollback trong phạm vi được ủy quyền; Minh thực hiện `kubectl rollout undo deployment/checkout` nếu revision trước còn phù hợp. Nhóm Database xác minh `v1` đọc được dữ liệu mà `v2` đã ghi. Linh cập nhật trạng thái cho các bên liên quan.

**Sau khôi phục:** Huy xác nhận các chỉ số đã trở về ngưỡng chấp nhận và đóng điều phối sự cố. Linh tổng kết phiên bản cuối cùng, timeline và hành động đã thực hiện. Nhóm kỹ thuật tạo công việc theo dõi nguyên nhân gốc và sửa migration hoặc ứng dụng trước lần phát hành tiếp theo.

Lệnh minh họa để người thực thi theo dõi rollout:

```bash
kubectl rollout status deployment/checkout
```

Lệnh rollback minh họa:

```bash
kubectl rollout undo deployment/checkout
```

Chỉ chạy lệnh rollback khi đúng deployment, namespace, quyền hạn và điều kiện trong runbook đã được xác nhận. `rollout undo` khôi phục revision của workload; nó không tự hoàn tác migration database hoặc khôi phục dữ liệu đã bị ghi theo định dạng mới.

## 9. Checklist phân công trước khi bấm nút triển khai

### Con người và quyền hạn

- [ ] Đã chỉ định một người thực thi chính và người thay thế.
- [ ] Đã chỉ định người phê duyệt có thẩm quyền với môi trường và mức rủi ro tương ứng.
- [ ] Đã chỉ định IC và technical responder on-call; xác nhận họ có thể được liên hệ trong toàn bộ cửa sổ triển khai.
- [ ] Đã xác định ai được quyền dừng rollout, ai quyết định rollback và ai thực hiện rollback.
- [ ] Các quyền truy cập cần thiết đã được kiểm tra; không phụ thuộc vào tài khoản cá nhân không sẵn sàng.

### Kế hoạch và bằng chứng

- [ ] Change có phạm vi, phiên bản, môi trường, thời gian và tác động rõ ràng.
- [ ] Kết quả kiểm thử, health check và tương thích dữ liệu đã được xem xét.
- [ ] Có dashboard, baseline, cảnh báo và ngưỡng dừng phù hợp.
- [ ] Có runbook cho chuyển lưu lượng, dừng rollout và rollback.
- [ ] Có cách xác nhận phiên bản cũ vẫn hoạt động với dữ liệu mới trong thời gian rollback.
- [ ] Kênh liên lạc, lịch cập nhật và người thông báo cho bên liên quan đã được xác định.

### Go/No-Go và kết thúc

- [ ] Approver đã ghi nhận quyết định Go/No-Go.
- [ ] Mọi checkpoint quan trọng đều có người theo dõi và người quyết định tiếp tục.
- [ ] Nếu có sự cố, IC biết cách kích hoạt quy trình và gọi đúng chuyên gia.
- [ ] Sau phát hành, người chịu trách nhiệm xác nhận dịch vụ ổn định, cập nhật change và tổng kết kết quả đã được chỉ định.

Nếu thiếu người thực thi, người phê duyệt hoặc người ứng phó có thể được gọi trong cửa sổ triển khai, hãy hoãn thay đổi có rủi ro phù hợp với chính sách của tổ chức. Một kế hoạch kỹ thuật tốt vẫn có thể thất bại nếu không có người chịu trách nhiệm cho quyết định và hành động tại thời điểm cần thiết.
