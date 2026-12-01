# Thiết lập điều kiện đánh giá lại khi hệ thống thay đổi

Một dịch vụ có thể đã vượt qua Operational Readiness Review (ORR) trước khi đưa vào production, nhưng trạng thái sẵn sàng đó không tự động đúng mãi mãi. Khi kiến trúc thay đổi, thêm một nhà cung cấp, chuyển vùng dữ liệu, tăng lưu lượng, thay đổi SLO hoặc chuyển quyền vận hành sang đội khác, những giả định đã được xác nhận trong lần đánh giá trước có thể không còn đúng.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mục tiêu là đánh giá mức sẵn sàng vận hành của dịch vụ từ quyền sở hữu, SLI/SLO, năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Bài học này tập trung vào cách thiết lập điều kiện để đánh giá lại readiness khi hệ thống thay đổi. Một quy trình rõ ràng giúp nhóm nhận biết thay đổi nào cần kiểm tra, ai có trách nhiệm quyết định, cần bằng chứng gì và khi nào phải hoàn tất đánh giá trước khi tiếp tục triển khai hoặc bàn giao.

## 1. Vì sao phải đánh giá lại readiness?

ORR xác nhận rằng tại một thời điểm, dịch vụ và đội ngũ có bằng chứng phù hợp để vận hành trong một phạm vi nhất định. Phạm vi đó bao gồm kiến trúc, cấu hình, lưu lượng dự kiến, dữ liệu, phụ thuộc, người chịu trách nhiệm và cách ứng phó sự cố.

Khi một trong các yếu tố này thay đổi, rủi ro vận hành cũng có thể thay đổi. Ví dụ:

- Dịch vụ chuyển từ một region sang nhiều region nhưng runbook chưa mô tả cách xử lý dữ liệu ghi đồng thời.
- Nhóm tăng gấp nhiều lần lưu lượng dự kiến nhưng chưa kiểm thử giới hạn của database và hàng đợi.
- Một dịch vụ xác thực bên ngoài được thêm vào luồng đăng nhập, nhưng cảnh báo và quy trình chuyển cấp chưa bao gồm phụ thuộc đó.
- Dữ liệu mới được đưa vào hệ thống log ở một khu vực khác, làm thay đổi phạm vi truy cập và yêu cầu lưu trữ.
- Đội vận hành được chuyển giao cho nhóm khác, nhưng lịch trực, quyền truy cập và quyền quyết định chưa được xác nhận.
- Sự cố gần đây cho thấy quy trình khôi phục không đạt RTO đã cam kết.

Nếu không đánh giá lại, nhóm có thể dựa vào tài liệu cũ để đưa ra quyết định mới. Kết quả là một thay đổi kỹ thuật nhỏ về hình thức có thể tạo ra khoảng trống lớn về khả năng quan sát, phục hồi hoặc trách nhiệm.

Đánh giá lại readiness là một hoạt động quản lý thay đổi có căn cứ. Nó giúp xác định phần nào của đánh giá trước vẫn còn hiệu lực, phần nào cần cập nhật và liệu rủi ro mới có được kiểm soát trước khi thay đổi đi vào vận hành hay không.

## 2. Phân biệt thay đổi thông thường và thay đổi làm thay đổi điều kiện vận hành

Không phải mọi lần phát hành đều cần tổ chức lại một ORR đầy đủ. Nếu mỗi bản vá nhỏ đều phải lặp lại toàn bộ quy trình, nhóm dễ tạo ra thủ tục nặng nề và xem nhẹ các bước kiểm tra. Ngược lại, nếu mọi thay đổi đều được coi là routine, những thay đổi làm đổi kiến trúc, dữ liệu hoặc trách nhiệm có thể lọt qua.

Điểm cần đánh giá là **thay đổi có làm mất hiệu lực một giả định, bằng chứng hoặc biện pháp kiểm soát quan trọng của lần ORR trước hay không**.

Ví dụ, nâng cấp một thư viện trong phạm vi tương thích đã kiểm thử có thể chỉ cần quy trình phát hành thông thường. Nhưng thay đổi giao thức xác thực, cách lưu dữ liệu, topology triển khai hoặc nhà cung cấp hạ tầng có thể ảnh hưởng đến bảo mật, SLO, phục hồi và quyền sở hữu; khi đó cần đánh giá readiness có mục tiêu hoặc đánh giá lại toàn diện.

### Phạm vi đánh giá theo mức thay đổi

Có thể tổ chức ba mức xử lý:

| Mức | Đặc điểm | Hành động |
|---|---|---|
| Mức 1 - Thay đổi thường lệ | Nằm trong phạm vi đã được đánh giá; không làm đổi rủi ro, phụ thuộc, dữ liệu, trách nhiệm hoặc kiểm soát quan trọng | Theo quy trình change/release hiện hành; lưu kết quả kiểm tra phù hợp |
| Mức 2 - Đánh giá lại có mục tiêu | Ảnh hưởng đến một hoặc một số miền readiness có thể khoanh vùng, chẳng hạn capacity, alerting, data flow hoặc runbook | Đánh giá các miền bị ảnh hưởng, cập nhật bằng chứng và đóng hành động trước hoặc theo điều kiện triển khai đã phê duyệt |
| Mức 3 - ORR đầy đủ | Làm thay đổi lớn phạm vi dịch vụ, kiến trúc, miền lỗi, dữ liệu, mức độ quan trọng hoặc mô hình vận hành | Thực hiện ORR đầy đủ hoặc đánh giá lại các miền liên quan trên toàn hệ thống trước khi go-live |

Tên mức và quyền phê duyệt có thể được điều chỉnh theo quy trình quản lý thay đổi của tổ chức. Điều quan trọng là tiêu chí phân loại phải rõ, có thể giải thích và áp dụng nhất quán.

## 3. Xác định các điều kiện kích hoạt đánh giá lại

Điều kiện kích hoạt (reevaluation trigger) là sự kiện hoặc thay đổi cho thấy một giả định vận hành có thể không còn đúng. Nên định nghĩa trigger theo miền rủi ro để người đề xuất thay đổi có thể nhận biết ngay từ đầu.

### Thay đổi kiến trúc và hạ tầng

Đánh giá lại khi:

- Thêm, bỏ hoặc thay đổi thành phần thiết yếu trong đường đi của yêu cầu.
- Chuyển từ monolith sang service tách rời, thay đổi giao tiếp đồng bộ/bất đồng bộ hoặc thay đổi ranh giới tin cậy.
- Thay đổi topology, cluster, runtime, nền tảng container, hệ điều hành hoặc cách phân bổ workload.
- Thêm hoặc thay đổi region, availability zone, network, DNS, load balancer hay cơ chế failover.
- Thay đổi database engine, mô hình replication, cache, queue, storage hoặc hệ thống quản lý khóa.
- Thay đổi có thể tạo điểm lỗi đơn, phụ thuộc chung hoặc miền lỗi mới.

Các thay đổi này có thể làm sai lệch sơ đồ kiến trúc, giả định về năng lực, kiểm soát truy cập, cảnh báo và phương án khôi phục.

### Thay đổi lưu lượng, năng lực và hành vi tải

Đánh giá lại khi:

- Dự báo lưu lượng, số người dùng, tốc độ tăng trưởng hoặc tải đỉnh thay đổi đáng kể so với giả định đã duyệt.
- Bắt đầu một chiến dịch, mùa cao điểm hoặc tích hợp mới làm tăng tải.
- Thay đổi kích thước dữ liệu, tốc độ ghi, số lượng thông điệp hoặc thời gian lưu giữ.
- Thay đổi autoscaling, quota, connection pool, timeout, retry, rate limit hoặc concurrency.
- Kiểm thử tải, canary hoặc vận hành thực tế phát hiện điểm nghẽn mới.
- Error budget bị tiêu thụ nhanh hoặc SLO liên tục không đạt.

Ngưỡng “đáng kể” cần được định nghĩa theo từng dịch vụ, dựa trên capacity headroom, giới hạn đã kiểm thử, mô hình tăng trưởng và mức ảnh hưởng đến SLO. Không nên dùng một tỷ lệ tăng tải chung cho mọi hệ thống.

### Thay đổi dữ liệu và yêu cầu bảo vệ

Đánh giá lại khi:

- Thu thập loại dữ liệu mới hoặc thay đổi phân loại/độ nhạy cảm của dữ liệu.
- Thay đổi vị trí lưu trữ, xử lý, truy cập, replication, backup hoặc retention.
- Thêm nhà cung cấp hoặc bên thứ ba có thể nhận dữ liệu.
- Thay đổi mã hóa, key management, quyền truy cập, danh tính dịch vụ hoặc luồng chia sẻ dữ liệu.
- Thay đổi schema hoặc quy trình migration có thể ảnh hưởng khả năng tương thích và khôi phục.
- Phát hiện dữ liệu nhạy cảm xuất hiện trong log, trace, cache hoặc môi trường non-production.

Những thay đổi này cần được xem xét cùng chủ sở hữu dữ liệu, bảo mật và các bên có trách nhiệm về chính sách áp dụng.

### Thay đổi phụ thuộc và nhà cung cấp

Đánh giá lại khi:

- Thêm, thay thế hoặc nâng cấp một dịch vụ bên ngoài quan trọng.
- Nhà cung cấp thay đổi API, giới hạn, vùng phục vụ, SLA, chính sách hỗ trợ hoặc cơ chế xác thực.
- Thay đổi phiên bản giao thức, certificate, endpoint hoặc network route.
- Phụ thuộc mới trở thành điểm bắt buộc trong hành trình người dùng.
- Một dịch vụ dùng chung được chuyển owner hoặc thay đổi mô hình hỗ trợ.

Hãy kiểm tra cách hệ thống phản ứng khi phụ thuộc chậm, lỗi, từ chối kết nối hoặc hết quota; xác định timeout, retry, circuit breaker, fallback và thông báo cho người dùng.

### Thay đổi quyền sở hữu và trách nhiệm

Đánh giá lại khi:

- Chuyển dịch vụ cho đội vận hành khác hoặc thay đổi mô hình on-call.
- Thay đổi owner sản phẩm, owner kỹ thuật, data owner hoặc incident commander.
- Thay đổi giờ hỗ trợ, kênh liên hệ, quy trình chuyển cấp hoặc quyền quyết định.
- Đội ngũ không còn quyền truy cập cần thiết hoặc một vai trò quan trọng không có người thay thế.
- Hợp đồng hỗ trợ, mức hỗ trợ của nhà cung cấp hoặc ranh giới trách nhiệm giữa các nhóm thay đổi.

Thay đổi nhân sự không nhất thiết làm thay đổi kiến trúc, nhưng có thể khiến runbook, quyền truy cập và quy trình ứng phó không còn thực hiện được.

### Sự cố, suy giảm và bằng chứng vận hành

Đánh giá lại khi:

- Sự cố nghiêm trọng hoặc sự cố lặp lại cho thấy một biện pháp kiểm soát không hiệu quả.
- Khôi phục thực tế vượt RTO hoặc mất dữ liệu vượt RPO.
- Cảnh báo bỏ sót tác động, đến sai người hoặc tạo quá nhiều cảnh báo không hành động được.
- Diễn tập DR, restore, failover hoặc incident response không đạt tiêu chí.
- SLI/SLO, phản hồi người dùng hoặc dữ liệu hỗ trợ cho thấy rủi ro tăng.
- Kiểm toán, review bảo mật hoặc đánh giá nhà cung cấp phát hiện khoảng trống quan trọng.

Sự cố là một trigger quan trọng vì nó cung cấp bằng chứng thực tế về cách hệ thống và đội ngũ hoạt động. Sau sự cố, cần xác định bài học nào làm thay đổi readiness và cập nhật hồ sơ, runbook hoặc kiểm soát liên quan.

## 4. Đặt ngưỡng định lượng và ngưỡng định tính

Trigger có thể là một sự kiện rõ ràng, như thay database hoặc chuyển owner. Một số trigger khác cần ngưỡng để tránh quyết định tùy ý, chẳng hạn tải tăng, độ trễ xấu đi hoặc dung lượng dự phòng giảm.

### Ngưỡng định lượng

Ngưỡng định lượng nên dựa trên baseline và giới hạn riêng của dịch vụ. Ví dụ:

- Lưu lượng dự báo vượt mức đã được kiểm thử và phê duyệt.
- Capacity headroom giảm xuống dưới ngưỡng nội bộ đã định nghĩa.
- Độ trễ p95/p99, tỷ lệ lỗi hoặc queue lag vượt ngưỡng trong cửa sổ thời gian quy định.
- Error budget burn rate vượt chính sách cảnh báo hoặc mức cần xem xét phát hành.
- Thời gian restore/failover thực tế vượt RTO.
- Độ trễ replication khiến RPO không còn được đáp ứng.
- Tỷ lệ lỗi từ phụ thuộc vượt giới hạn đã thỏa thuận.

Không sao chép một con số mẫu vào mọi dịch vụ. Ngưỡng phải được thiết lập dựa trên SLO, kiểm thử tải, đặc tính nghiệp vụ, mức độ quan trọng và khả năng phục hồi. Cần ghi đơn vị, cửa sổ đo, nguồn dữ liệu, người phê duyệt và hành động khi vượt ngưỡng.

### Ngưỡng định tính

Một số thay đổi không thể biểu diễn đầy đủ bằng số:

- Một thành phần mới nằm trên đường đi thiết yếu của giao dịch.
- Dữ liệu nhạy cảm được dùng cho một mục đích mới.
- Một nhóm mới được cấp quyền quản trị production.
- Nhà cung cấp thay đổi điều khoản hoặc cơ chế hỗ trợ.
- Quy trình khôi phục phải có một quyết định thủ công mới.
- Một thay đổi tạo ra chế độ hoạt động chưa từng được diễn tập.

Với trigger định tính, cần mô tả sự kiện và miền rủi ro bị ảnh hưởng, thay vì chỉ ghi “thay đổi lớn”. Điều này giúp người review hiểu tại sao trigger cần kích hoạt đánh giá.

### Kết hợp ngưỡng và đánh giá rủi ro

Không nên phụ thuộc duy nhất vào điểm số rủi ro tự động. Có thể dùng ma trận định tính để hỗ trợ phân loại:

| Tác động tiềm tàng | Khả năng phát hiện/khôi phục | Hướng xử lý gợi ý |
|---|---|---|
| Thấp, phạm vi hẹp | Có thể phát hiện và quay lui nhanh | Đánh giá theo quy trình thay đổi thường lệ |
| Trung bình, ảnh hưởng một miền readiness | Có kiểm soát nhưng cần cập nhật bằng chứng | Đánh giá lại có mục tiêu |
| Cao, ảnh hưởng hành trình thiết yếu hoặc dữ liệu quan trọng | Khó phát hiện, khôi phục chậm hoặc chưa diễn tập | ORR đầy đủ hoặc dừng triển khai đến khi có bằng chứng |
| Chưa rõ tác động hoặc chưa xác định được phạm vi | Thiếu dữ liệu để đánh giá | Tạm nâng mức đánh giá, thu thập bằng chứng trước khi quyết định |

Nếu tổ chức sử dụng risk score, cần ghi rõ cách chấm, trọng số và người chịu trách nhiệm. Điểm số hỗ trợ thảo luận, không thay thế quyết định của người có thẩm quyền và các điều kiện bắt buộc như bảo vệ dữ liệu hoặc khả năng khôi phục.

## 5. Quy trình đánh giá lại từ lúc đề xuất đến khi đóng

Một quy trình có thể tích hợp vào change management, release management và incident management. Quy trình tham khảo gồm các bước sau.

### Bước 1: Khai báo thay đổi và trigger

Người đề xuất ghi rõ:

- Mục tiêu, phạm vi và lý do thay đổi.
- Thành phần, môi trường và người dùng bị ảnh hưởng.
- Thời điểm dự kiến, kế hoạch triển khai và phương án quay lui.
- Các trigger có liên quan.
- Tài liệu kiến trúc, dữ liệu, dependency hoặc vận hành cần cập nhật.

Form thay đổi nên có trường để người đề xuất xác nhận liệu thay đổi có tác động đến SLI/SLO, capacity, data flow, security, ownership, alerting, runbook hoặc DR hay không.

### Bước 2: Sàng lọc tác động

Service owner phối hợp với change owner và các chuyên gia liên quan để so sánh trạng thái hiện tại với trạng thái dự kiến. Cần xác định:

1. Giả định nào của lần ORR trước bị thay đổi?
2. Miền readiness nào bị ảnh hưởng?
3. Có phụ thuộc, miền lỗi hoặc luồng dữ liệu mới không?
4. Bằng chứng cũ nào không còn phù hợp?
5. Có thể khoanh vùng đánh giá hay cần xem xét toàn dịch vụ?

Nếu chưa đủ thông tin để xác định tác động, hãy yêu cầu bổ sung thiết kế hoặc thử nghiệm. Không nên mặc định “không ảnh hưởng” chỉ vì chưa tìm thấy bằng chứng ảnh hưởng.

### Bước 3: Phân loại mức đánh giá

Dựa trên trigger, tác động, khả năng phát hiện và phục hồi, chọn một trong các mức:

- Thay đổi thường lệ.
- Đánh giá lại có mục tiêu.
- ORR đầy đủ.

Ghi lại lý do phân loại và người phê duyệt. Nếu có bất đồng giữa change owner và service owner, chuyển cấp theo quy trình quản trị thay đổi; các rủi ro chưa được giải quyết không nên bị bỏ qua bằng cách chọn mức thấp hơn.

### Bước 4: Xác định bằng chứng và hành động cần hoàn thành

Với từng miền readiness bị ảnh hưởng, xác định bằng chứng cụ thể. Ví dụ:

| Miền readiness | Bằng chứng cần xem xét khi có thay đổi |
|---|---|
| Ownership | Owner mới, lịch trực, kênh liên hệ, quyền quyết định và xác nhận bàn giao |
| Kiến trúc/phụ thuộc | Sơ đồ cập nhật, danh sách dependency, failure mode và ranh giới tin cậy |
| SLI/SLO | Định nghĩa chỉ số, baseline, mục tiêu, dashboard và error budget |
| Capacity | Dự báo tải, kết quả load test, headroom, quota và scaling policy |
| Monitoring/alerting | Dashboard, ngưỡng cảnh báo, routing, người nhận và kiểm tra cảnh báo |
| Runbook/incident response | Hướng dẫn xử lý mới, escalation path, diễn tập và xác nhận người trực |
| Data/security | Data flow, vị trí lưu, phân loại, quyền, mã hóa, retention và đánh giá bảo mật |
| Backup/DR | RPO/RTO, replica, backup location, restore/failover test và kết quả |
| Release/rollback | Kế hoạch phát hành, canary, tiêu chí dừng, rollback và kiểm tra sau triển khai |

Mỗi hành động cần có owner, thời hạn, tiêu chí hoàn thành và bằng chứng đóng. Tránh dùng trạng thái “đã xem xét” nếu chưa chỉ ra kết quả hoặc tài liệu xác minh.

### Bước 5: Thực hiện đánh giá và xử lý khoảng trống

Người phụ trách thu thập bằng chứng, chạy thử nghiệm cần thiết và ghi nhận kết quả. Nếu phát hiện rủi ro, hãy xác định biện pháp giảm thiểu, người chấp nhận rủi ro và điều kiện triển khai.

Một số khoảng trống có thể được đóng bằng thay đổi kỹ thuật; một số cần diễn tập, bổ sung năng lực trực, cập nhật hợp đồng hoặc thay đổi phạm vi phát hành. Với rủi ro ảnh hưởng nghiêm trọng đến người dùng, dữ liệu hoặc khả năng khôi phục, phải có quyết định rõ ràng trước khi cho phép triển khai.

### Bước 6: Ra quyết định và đặt điều kiện

Kết quả có thể là:

- **Go:** bằng chứng liên quan đã đạt và rủi ro còn lại được chấp nhận.
- **Conditional go:** cho phép trong phạm vi/điều kiện cụ thể; mỗi điều kiện có owner, deadline, tiêu chí đóng và người giám sát.
- **No-go:** chưa có biện pháp kiểm soát đủ tin cậy; cần hoãn hoặc thu hẹp thay đổi.

Quyết định phải ghi rõ mức đánh giá đã thực hiện, miền readiness được xem xét, bằng chứng tham chiếu, rủi ro còn lại và người phê duyệt.

### Bước 7: Xác minh sau thay đổi và cập nhật hồ sơ

Sau khi triển khai, kiểm tra các giả định và kiểm soát mới trong môi trường thực tế:

- Workload chạy đúng ở môi trường/region dự kiến.
- SLI/SLO, dashboard và alert phản ánh hành vi mới.
- Capacity, latency và error rate nằm trong giới hạn đã duyệt.
- Data flow, quyền truy cập và vị trí lưu đúng với hồ sơ.
- Runbook, rollback và escalation có thể thực hiện.
- Người trực nhận cảnh báo và biết cách xử lý.

Nếu kết quả không đạt, kích hoạt rollback hoặc phương án giảm thiểu đã phê duyệt. Cập nhật hồ sơ dịch vụ, bản đồ kiến trúc, inventory, runbook và danh sách rủi ro để lần đánh giá tiếp theo dùng thông tin mới nhất.

## 6. Trách nhiệm của các vai trò

Đánh giá lại readiness là trách nhiệm phối hợp. Người đề xuất thay đổi có thể hiểu kỹ nội dung kỹ thuật nhưng không nhất thiết có quyền chấp nhận rủi ro vận hành; service owner chịu trách nhiệm về dịch vụ nhưng cần chuyên gia dữ liệu, bảo mật hoặc hạ tầng khi thay đổi chạm đến miền của họ.

| Vai trò | Trách nhiệm chính |
|---|---|
| Change owner | Mô tả thay đổi, khai báo trigger, chuẩn bị kế hoạch triển khai/quay lui và cung cấp bằng chứng kỹ thuật |
| Service owner | Xác định tác động tới dịch vụ, bảo đảm readiness được đánh giá và phối hợp các nhóm liên quan |
| SRE/Operations | Đánh giá độ tin cậy, capacity, monitoring, alerting, runbook, on-call và khả năng khôi phục |
| Security/Data owner | Đánh giá quyền truy cập, dữ liệu, mã hóa, retention, data flow và yêu cầu bảo vệ liên quan |
| Platform/Infrastructure owner | Đánh giá hạ tầng, region/zone, network, runtime, quota, phụ thuộc nền tảng và DR |
| Incident manager/Operations lead | Cung cấp bài học từ sự cố, kiểm tra quy trình ứng phó và chuyển cấp |
| Change approver/Review authority | Phê duyệt mức đánh giá và quyết định go/conditional go/no-go theo thẩm quyền |

Với dịch vụ nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng trách nhiệm và quyền phê duyệt vẫn cần được ghi rõ. Các quyết định chấp nhận rủi ro quan trọng nên có sự tham gia của vai trò độc lập phù hợp với chính sách tổ chức.

### Ma trận RACI tham khảo

RACI giúp xác định người thực hiện (R), người chịu trách nhiệm cuối cùng (A), người cần tham vấn (C) và người cần được thông báo (I). Mỗi hoạt động nên có một vai trò A rõ ràng.

| Hoạt động | Change owner | Service owner | SRE/Operations | Security/Data/Platform | Approver |
|---|---|---|---|---|---|
| Khai báo thay đổi và trigger | R | A | C | C | I |
| Sàng lọc tác động | R | A | C | C | I |
| Phân loại mức đánh giá | C | R | C | C | A |
| Thu thập bằng chứng chuyên môn | R | A | R/C | R/C | I |
| Đóng hành động khắc phục | R | A | R/C | R/C | I |
| Quyết định triển khai | C | R | C | C | A |
| Xác minh sau triển khai | R | A | R | C | I |
| Cập nhật hồ sơ và bài học | R | A | R/C | C | I |

Ma trận này là ví dụ. Tổ chức cần điều chỉnh theo mô hình quản trị, nhưng không để trống trách nhiệm hoặc giao quyền chấp nhận rủi ro cho người không có thẩm quyền.

## 7. Tích hợp trigger vào quy trình kỹ thuật

Nếu việc đánh giá lại chỉ dựa vào trí nhớ của người đề xuất, trigger dễ bị bỏ sót. Hãy tích hợp câu hỏi và kiểm tra vào nơi thay đổi được tạo ra và phê duyệt.

### Change request và pull request

Change request hoặc pull request có thể chứa các câu hỏi:

- Có thay đổi kiến trúc, dependency hoặc miền lỗi không?
- Có thay đổi dữ liệu, quyền, secret, network hoặc vị trí triển khai không?
- Có thay đổi tải, quota, timeout, retry hoặc scaling không?
- Có thay đổi SLI/SLO, dashboard, alert hoặc runbook không?
- Có thay đổi owner, lịch trực hoặc quy trình hỗ trợ không?
- Có cần đánh giá lại readiness không? Nếu không, lý do là gì?

Không nên biến checklist thành các ô đánh dấu hình thức. Câu trả lời “có” cần dẫn đến owner và hành động; câu trả lời “không” cần có căn cứ khi thay đổi nằm gần một ranh giới rủi ro quan trọng.

### CI/CD và hạ tầng dưới dạng mã

Pipeline có thể hỗ trợ phát hiện thay đổi thông qua diff của IaC, manifest, policy, dependency và cấu hình. Ví dụ:

- Phát hiện region hoặc storage location mới.
- Phát hiện quyền IAM rộng hơn hoặc endpoint công khai mới.
- Phát hiện thay đổi database schema hoặc replication.
- Phát hiện quota, autoscaling, timeout và retry policy thay đổi.
- Yêu cầu tham chiếu change record hoặc bằng chứng review khi thay đổi chạm vào thành phần quan trọng.

Tự động hóa giúp phát hiện tín hiệu và yêu cầu review, nhưng không thể tự kết luận toàn bộ readiness. Một diff cấu hình không cho biết người trực có biết xử lý sự cố hay không; điều đó vẫn cần xác nhận bằng runbook, diễn tập và trách nhiệm cụ thể.

### Theo dõi tín hiệu vận hành

Một số trigger phát sinh sau khi triển khai. Có thể dùng SLI/SLO, error budget, capacity, queue lag, replication lag, incident và kết quả diễn tập để tạo yêu cầu đánh giá lại.

Ví dụ:

~~~yaml
readiness_reevaluation:
  service: "<service-name>"
  trigger:
    type: "slo-risk"
    signal: "error-budget-burn-rate"
    threshold_reference: "<approved-policy>"
    evaluation_window: "<defined-window>"
  affected_domains:
    - "reliability"
    - "alerting"
    - "incident-response"
  owner: "<service-owner>"
  required_action: "targeted-review"
  evidence:
    - "<slo-dashboard-reference>"
    - "<incident-or-change-record>"
  decision: "pending"
~~~

Đây là mẫu mô tả một trigger, không phải schema bắt buộc hay ngưỡng vận hành chung. Giá trị cụ thể phải tham chiếu chính sách đã phê duyệt của dịch vụ.

## 8. Ghi nhận trigger và quyết định để có thể kiểm toán

Mỗi lần đánh giá lại nên để lại dấu vết đủ để người khác hiểu vì sao việc đánh giá được kích hoạt và quyết định đã dựa trên bằng chứng nào.

Một bản ghi nên có:

- ID và thời điểm của thay đổi hoặc sự kiện.
- Mô tả trigger, nguồn phát hiện và người khai báo.
- Phiên bản dịch vụ, môi trường và thành phần bị ảnh hưởng.
- Giả định hoặc bằng chứng ORR cũ có thể bị tác động.
- Miền readiness cần đánh giá.
- Mức đánh giá được chọn và lý do.
- Owner, reviewer, approver và các bên được tham vấn.
- Bằng chứng được kiểm tra, kết quả và khoảng trống phát hiện.
- Hành động khắc phục, người phụ trách, deadline và tiêu chí đóng.
- Quyết định go/conditional go/no-go cùng điều kiện.
- Kết quả xác minh sau triển khai và liên kết hồ sơ đã cập nhật.

Nên liên kết bản ghi với change ticket, pull request, incident record, release và tài liệu kiến trúc liên quan. Không cần sao chép mọi tài liệu vào một biểu mẫu; cần có đường dẫn tham chiếu ổn định và quyền truy cập phù hợp.

## 9. Ví dụ: thay đổi luồng xử lý đơn hàng

Giả sử dịch vụ đặt hàng hiện xử lý giao dịch trong một region. API ghi đơn hàng vào database chính, worker đọc queue để xử lý thanh toán và người trực theo dõi SLI về tỷ lệ đơn hàng được xác nhận.

Nhóm đề xuất mở rộng sang region thứ hai để phục vụ người dùng gần hơn và tăng khả năng chịu lỗi. Thay đổi này kích hoạt nhiều trigger:

- **Kiến trúc:** xuất hiện region mới, cơ chế định tuyến và failover mới.
- **Dữ liệu:** database replication và cách xử lý ghi đồng thời có thể thay đổi.
- **Năng lực:** cần capacity ở region thứ hai và kiểm tra quota.
- **Quan sát:** dashboard cần phân tách theo region; cảnh báo cần nhận diện lỗi định tuyến hoặc replication lag.
- **Runbook:** quy trình chuyển vùng, chuyển traffic và xử lý giao dịch đang chạy cần cập nhật.
- **Trách nhiệm:** cần xác định đội nào trực cho từng region và ai quyết định failover.

Service owner phân loại đây là thay đổi cần ORR đầy đủ vì nó làm thay đổi miền lỗi, luồng dữ liệu và phương án phục hồi. Nhóm xác định bằng chứng cần có:

1. Sơ đồ kiến trúc và data flow mới.
2. Thiết kế consistency, replication, conflict handling và giới hạn dữ liệu.
3. Kết quả load test ở từng region và khi một region nhận tải thay region còn lại.
4. Dashboard/alert theo region, replication lag và kết quả giao dịch.
5. Runbook failover/failback cùng diễn tập có kiểm soát.
6. RPO/RTO được xác nhận bằng kết quả restore và chuyển vùng.
7. Lịch trực, escalation path và quyền quyết định đã được thống nhất.

Trong lần diễn tập, nhóm phát hiện worker ở region dự phòng có thể đọc lại một số thông điệp đã được xử lý trước khi chuyển vùng. Nhóm bổ sung cơ chế idempotency và bước đối soát giao dịch vào runbook, sau đó chạy lại thử nghiệm. Khi bằng chứng đạt tiêu chí đã duyệt, approver mới quyết định phạm vi phát hành.

Ví dụ này cho thấy trigger không chỉ là “thêm region”. Nó dẫn tới việc xác định các giả định cũ không còn đúng, những miền readiness bị ảnh hưởng và bằng chứng cần có trước khi thay đổi trở thành một phần của vận hành.

## 10. Xử lý trường hợp khẩn cấp

Một số thay đổi phải thực hiện nhanh để khắc phục lỗ hổng bảo mật hoặc khôi phục dịch vụ. Không phải lúc nào cũng có đủ thời gian hoàn tất một ORR trước khi hành động. Tuy nhiên, thay đổi khẩn cấp vẫn cần có kiểm soát phù hợp:

1. Ghi rõ lý do khẩn cấp, phạm vi và người có thẩm quyền cho phép.
2. Xác định rủi ro tối thiểu cần xem xét trước hành động, đặc biệt về dữ liệu, bảo mật, tính toàn vẹn và khả năng quay lui.
3. Giới hạn phạm vi thay đổi và theo dõi sát các tín hiệu quan trọng.
4. Ghi lại ai thực hiện, thời điểm, cấu hình trước/sau và kết quả.
5. Sau khi ổn định, thực hiện đánh giá lại readiness bổ sung trong thời hạn theo chính sách nội bộ.
6. Cập nhật runbook, inventory, quyền truy cập và bài học sau thay đổi.

Quy trình khẩn cấp không nên trở thành cách bỏ qua đánh giá thường lệ. Cần theo dõi số lần sử dụng, nguyên nhân và các hành động hậu kiểm chưa đóng để giảm nhu cầu thay đổi ngoài kế hoạch.

## 11. Duy trì chu kỳ rà soát và kiểm tra hiệu quả trigger

Trigger theo sự kiện cần được bổ sung bằng rà soát định kỳ. Rà soát định kỳ giúp phát hiện những thay đổi không được khai báo, tài liệu lỗi thời hoặc tín hiệu suy giảm diễn ra từ từ.

Chu kỳ phù hợp phụ thuộc vào mức độ quan trọng, tốc độ thay đổi và rủi ro của dịch vụ. Ngoài lịch định kỳ, nên rà soát sau các mốc như:

- Thay đổi lớn về kiến trúc hoặc nền tảng.
- Sự cố nghiêm trọng hoặc nhiều sự cố cùng nguyên nhân.
- Thay đổi owner, nhà cung cấp hoặc mô hình hỗ trợ.
- Diễn tập DR hoặc kiểm thử capacity không đạt.
- Thay đổi đáng kể về lưu lượng, dữ liệu hoặc yêu cầu nghiệp vụ.

Để biết trigger có hiệu quả hay không, theo dõi:

- Số thay đổi có trigger được khai báo trước khi triển khai.
- Số thay đổi quan trọng bị phát hiện muộn sau khi đã triển khai.
- Thời gian từ khi trigger xuất hiện đến khi đánh giá được phân loại.
- Tỷ lệ hành động readiness được đóng đúng hạn.
- Số lần phát hiện cảnh báo, runbook hoặc quyền sở hữu không còn phù hợp.
- Kết quả diễn tập và sự cố sau các lần đánh giá lại.

Các chỉ số này giúp cải thiện quy trình. Không nên tối ưu chỉ để giảm số lượng review hoặc thời gian phê duyệt nếu điều đó làm tăng rủi ro bị bỏ sót.

## 12. Checklist thiết lập điều kiện đánh giá lại

Khi xây dựng quy trình cho một dịch vụ, hãy xác nhận:

- [ ] Các miền thay đổi có thể tác động đến readiness đã được liệt kê: kiến trúc, hạ tầng, tải, dữ liệu, bảo mật, phụ thuộc, ownership và vận hành.
- [ ] Trigger định lượng có baseline, ngưỡng, cửa sổ đo, nguồn dữ liệu và người phê duyệt.
- [ ] Trigger định tính có mô tả sự kiện và miền rủi ro bị ảnh hưởng.
- [ ] Có tiêu chí phân biệt thay đổi thường lệ, đánh giá có mục tiêu và ORR đầy đủ.
- [ ] Change request/pull request yêu cầu khai báo trigger và tác động readiness.
- [ ] Có owner chịu trách nhiệm sàng lọc, reviewer chuyên môn và approver có thẩm quyền.
- [ ] Mỗi phát hiện có bằng chứng, hành động, deadline và tiêu chí đóng.
- [ ] Quyết định go/conditional go/no-go được lưu cùng rủi ro còn lại.
- [ ] Thay đổi khẩn cấp có quy trình hậu kiểm và đánh giá lại bổ sung.
- [ ] Hồ sơ, runbook, dashboard và bản đồ kiến trúc được cập nhật sau thay đổi.
- [ ] Quy trình được rà soát định kỳ và có chỉ số đánh giá hiệu quả.

## Kết luận

Điều kiện đánh giá lại readiness cần bao phủ những thay đổi có thể làm thay đổi giả định về kiến trúc, tải, dữ liệu, bảo mật, phụ thuộc, quyền sở hữu hoặc khả năng ứng phó sự cố. Trigger phải được mô tả rõ, kết hợp ngưỡng định lượng với sự kiện định tính và gắn với một quy trình phân loại mức đánh giá.

Khi change owner khai báo trigger, service owner sàng lọc tác động, các nhóm chuyên môn cung cấp bằng chứng và approver quyết định dựa trên rủi ro, việc đánh giá lại trở thành một phần tự nhiên của vòng đời thay đổi. Nhờ đó, readiness tiếp tục phản ánh hệ thống đang vận hành và đội ngũ có cơ sở để triển khai, bàn giao an toàn khi điều kiện thay đổi.
