# Tránh giả định tự phục hồi sẽ tự sửa lỗi logic hoặc phục hồi dữ liệu

Kubernetes có nhiều cơ chế tự phục hồi: kubelet khởi động lại container, Deployment tạo Pod thay thế, scheduler đặt Pod mới lên node phù hợp, Service loại endpoint không sẵn sàng và controller liên tục đưa tài nguyên về trạng thái mong muốn. Những cơ chế này giúp workload tiếp tục chạy khi gặp một số lỗi hạ tầng hoặc tiến trình.

Tuy nhiên, **tự phục hồi workload không đồng nghĩa với sửa được lỗi logic hoặc khôi phục dữ liệu đã mất**. Nếu ứng dụng tính sai giá tiền, ghi nhầm trạng thái đơn hàng, xóa nhầm bản ghi hoặc ghi dữ liệu hỏng, việc restart Pod thường chỉ chạy lại cùng đoạn code và cùng dữ liệu bị ảnh hưởng. Nếu một lệnh xóa được replication sang mọi replica database, việc tạo lại Pod hoặc gắn lại PVC không tự đưa dữ liệu cũ trở về.

Muốn vận hành đáng tin cậy, cần phân biệt ba mục tiêu:

1. **Khôi phục khả năng chạy:** đưa tiến trình, Pod và endpoint về trạng thái phục vụ.
2. **Khôi phục tính đúng đắn:** sửa lỗi code, cấu hình hoặc quy trình nghiệp vụ khiến hệ thống tạo ra kết quả sai.
3. **Khôi phục dữ liệu:** lấy lại dữ liệu bị xóa, ghi đè hoặc hỏng từ backup, log giao dịch hay nguồn có thẩm quyền.

Một hệ thống có thể đạt mục tiêu thứ nhất nhưng vẫn thất bại ở hai mục tiêu còn lại. Ví dụ, API có ba Pod `Ready` sau một lần rollout nhưng cả ba vẫn trả kết quả sai vì cùng chạy phiên bản có bug.

## 1. Tự phục hồi trong Kubernetes thực sự làm gì?

Self-healing của Kubernetes chủ yếu là các vòng điều khiển quan sát trạng thái hiện tại rồi thực hiện hành động để tiến gần trạng thái khai báo. Controller và kubelet xử lý tài nguyên, vòng đời tiến trình và vị trí chạy workload. Chúng không hiểu ý nghĩa nghiệp vụ của đơn hàng, số dư hoặc dữ liệu khách hàng.

| Cơ chế | Hành động có thể thực hiện | Điều không tự bảo đảm |
| --- | --- | --- |
| Kubelet restart container | Khởi động lại container khi tiến trình kết thúc hoặc liveness/startup probe thất bại | Sửa bug khiến tiến trình lỗi hoặc khôi phục dữ liệu trong bộ nhớ đã mất |
| Deployment/ReplicaSet | Tạo Pod thay thế khi số Pod thực tế thấp hơn số replica mong muốn | Sửa code sai hoặc bảo đảm Pod mới xử lý nghiệp vụ đúng |
| StatefulSet | Tạo lại Pod với ordinal ổn định và gắn claim tương ứng theo cấu hình | Tạo lại dữ liệu đã bị xóa, khôi phục database nhất quán hoặc tự bầu leader đúng trong mọi tình huống |
| Scheduler | Chọn node cho Pod chưa được gán node | Di chuyển mọi Pod đang chạy khỏi node quá tải hoặc bảo đảm node mới có dữ liệu hợp lệ |
| Service/EndpointSlice | Cập nhật tập endpoint dựa trên Pod và trạng thái sẵn sàng | Kiểm tra logic nghiệp vụ của request hoặc sửa response sai |
| Node controller/kubelet | Phát hiện node mất liên lạc, cập nhật condition và phối hợp xử lý Pod theo chính sách | Bảo đảm ứng dụng trên node cũ đã dừng an toàn hoặc volume đã được fencing |
| HPA/Cluster Autoscaler | Điều chỉnh replica hoặc số node theo metrics và điều kiện scale | Sửa thuật toán, dữ liệu sai hoặc phụ thuộc đang lỗi |

Các hành động này hoạt động trong phạm vi cấu hình và điều kiện của cluster. Chúng có thể bị giới hạn bởi quota, tài nguyên, affinity, taint, volume topology, PodDisruptionBudget, thời gian phát hiện node lỗi hoặc trạng thái control plane.

### 1.1. Restart container không phải sửa nguyên nhân

Khi container kết thúc, kubelet có thể khởi động lại nó theo `restartPolicy`. Với ứng dụng trong Deployment, chính sách thường là `Always`. Nếu tiến trình bị crash do null pointer, lỗi parse dữ liệu hoặc bug trong một nhánh xử lý, lần chạy mới có thể gặp lại đúng lỗi đó.

Nếu lỗi xảy ra ngay khi khởi động, container có thể lặp lại chu kỳ start/crash và xuất hiện `CrashLoopBackOff`. Backoff làm chậm các lần thử tiếp theo; nó không sửa code hay cấu hình gây lỗi.

### 1.2. Pod thay thế không phải phiên bản đã sửa

ReplicaSet duy trì số Pod theo Pod template. Khi một Pod bị xóa, controller tạo Pod khác từ cùng template. Pod mới thường dùng cùng image, cùng cấu hình và cùng các phụ thuộc đã khai báo. Nếu image có bug hoặc ConfigMap/Secret chứa giá trị sai, Pod thay thế có thể lặp lại lỗi.

Pod mới có UID mới và có thể được đặt trên node khác. Điều đó thay đổi môi trường chạy, không tự động thay đổi logic ứng dụng hay nội dung dữ liệu nghiệp vụ.

### 1.3. Readiness chỉ kiểm soát traffic

Readiness probe thất bại làm Pod không được xem là sẵn sàng; endpoint tương ứng thường bị loại khỏi traffic mới qua Service. Container không nhất thiết bị restart.

Readiness có thể phát hiện ứng dụng chưa kết nối được database hoặc chưa hoàn tất bootstrap nếu endpoint được thiết kế để kiểm tra các điều kiện đó. Nhưng một endpoint trả `200` không chứng minh phép tính nghiệp vụ chính xác, transaction không bị ghi trùng hoặc dữ liệu không bị hỏng.

## 2. Các loại sự cố và phạm vi tự phục hồi

| Loại sự cố | Ví dụ | Cơ chế điều phối có thể giúp | Cần cơ chế riêng nào? |
| --- | --- | --- | --- |
| Tiến trình bị crash | Segmentation fault, process exit bất thường | Restart container | Sửa bug, xử lý lỗi và kiểm thử hồi quy |
| Pod bị xóa | Pod bị xóa nhầm hoặc node bị thay thế | Controller tạo Pod mới | Bảo vệ thao tác xóa, khôi phục dữ liệu nếu bị ảnh hưởng |
| Node mất kết nối | Worker node mất điện hoặc network partition | Phát hiện node lỗi, tạo Pod thay thế theo chính sách | Fencing, kiểm tra volume và bảo đảm không có hai writer |
| Probe phát hiện không khỏe | Deadlock hoặc ứng dụng chưa sẵn sàng | Restart hoặc loại endpoint khỏi traffic tùy loại probe | Sửa nguyên nhân gốc và kiểm tra probe có false positive không |
| Thiếu tài nguyên | Memory pressure, disk pressure | Eviction, rescheduling, autoscaling nếu được cấu hình | Điều chỉnh requests/limits, capacity, log và storage |
| Lỗi cấu hình | Endpoint sai, credential hết hạn | Có thể rollout lại Pod theo template | Sửa cấu hình/credential và xác minh nguồn sự thật |
| Bug nghiệp vụ | Tính sai thuế, chuyển trạng thái đơn hàng sai | Thường không có cơ chế tự sửa | Sửa code/rule, rollback hoặc bù trừ nghiệp vụ |
| Dữ liệu bị xóa/hỏng | `DELETE` nhầm, ghi đè, corruption | Có thể tiếp tục chạy với dữ liệu hiện có | Backup, point-in-time recovery, log và quy trình restore |
| Dữ liệu bị ghi sai nhưng hợp lệ về cấu trúc | Giá trị sai, trạng thái không hợp lệ | Probe thường vẫn xanh | Validation, invariant checks, audit và sửa dữ liệu có kiểm soát |
| Phụ thuộc bên ngoài ngừng hoạt động | Payment provider hoặc DNS ngoài lỗi | Readiness/degraded mode có thể giảm tác động | Retry có giới hạn, circuit breaker, failover hoặc quy trình nhà cung cấp |

Điểm cần nhớ: một cơ chế có thể khôi phục đường phục vụ nhưng không khôi phục trạng thái nghiệp vụ đã bị thay đổi.

## 3. Desired state không phải business correctness

Kubernetes quản lý trạng thái mong muốn của tài nguyên. Ví dụ Deployment khai báo ba replica với image `order-api:v2`. Nếu một Pod biến mất, ReplicaSet cố gắng tạo Pod thay thế để đạt đủ ba replica.

Controller không biết rằng phiên bản `v2` đang tính sai tổng tiền hoặc ghi nhầm trạng thái đơn. Từ góc nhìn điều phối, ba Pod `Ready` có thể là trạng thái đúng. Tính đúng đắn của nghiệp vụ phải được xác minh bởi ứng dụng, kiểm thử và các kiểm soát dữ liệu.

### 3.1. Reconciliation của cluster và reconciliation nghiệp vụ

Hai loại vòng điều khiển có thể tồn tại song song:

- **Cluster reconciliation:** controller quan sát Deployment, Pod, Service, PVC và các tài nguyên khác rồi điều chỉnh để đạt trạng thái khai báo.
- **Application reconciliation:** ứng dụng hoặc operator nghiệp vụ đọc trạng thái dữ liệu và áp dụng quy tắc để sửa sai lệch có thể xác định, ví dụ đối soát trạng thái thanh toán hoặc phát lại một sự kiện còn thiếu.

Application reconciliation cần quy tắc nghiệp vụ rõ ràng, tính idempotent, dấu vết kiểm toán và giới hạn tác động. Nếu thiếu các điều kiện này, một vòng tự sửa có thể làm sai lệch dữ liệu nhiều hơn, ví dụ tự động ghi lại giao dịch mà không biết lần trước đã commit hay chưa.

### 3.2. Rollback code không tự rollback dữ liệu

Deployment rollback có thể đưa Pod template về image hoặc cấu hình trước đó. Nó không tự hoàn tác transaction đã commit, bản ghi đã xóa hoặc migration database đã chạy.

Ví dụ phiên bản mới đổi schema từ `amount` sang `total_amount` rồi ghi dữ liệu theo định dạng mới. Rollback image về phiên bản cũ có thể khiến ứng dụng cũ không đọc được schema đã thay đổi. Cần thiết kế migration tương thích ngược, chiến lược expand/contract và kế hoạch khôi phục dữ liệu riêng.

## 4. Probe xanh không chứng minh dữ liệu đúng

Startup, readiness và liveness probe phục vụ các quyết định khác nhau:

- Startup xác nhận quá trình khởi tạo đã hoàn tất.
- Readiness xác nhận workload có thể nhận traffic.
- Liveness xác nhận tiến trình còn hoạt động theo tiêu chí nội bộ.

Một database có thể mở port, trả lời health endpoint và vẫn chứa dữ liệu sai. Một API có thể trả HTTP `200` nhưng áp dụng sai quy tắc chiết khấu. Một worker có thể nhận message và ghi trạng thái `processed` dù side effect đã xảy ra hai lần.

Để kiểm tra chất lượng nghiệp vụ, cần bổ sung:

- Functional tests cho các luồng quan trọng.
- Business invariants như tổng tiền, trạng thái hợp lệ, số dư và quan hệ tham chiếu.
- Idempotency cho thao tác có thể retry.
- Audit log cho thay đổi dữ liệu quan trọng.
- Đối soát định kỳ giữa các hệ thống nguồn và đích.
- Synthetic monitoring dùng dữ liệu thử nghiệm, không gây side effect thật.

Không nên đưa mọi kiểm tra dữ liệu vào liveness. Một truy vấn đối soát lớn hoặc một dịch vụ ngoài bị lỗi có thể làm probe timeout, khiến workload restart liên tục dù tiến trình vẫn có thể phục vụ một phần chức năng.

## 5. Replication không phải backup

Replication giúp nhiều node hoặc replica có bản sao dữ liệu để tăng khả năng sẵn sàng và có thể hỗ trợ failover. Tuy nhiên, replication thường truyền cả thao tác hợp lệ lẫn thao tác sai.

Ví dụ:

- Người vận hành xóa nhầm một bảng; thao tác xóa được replication tới replica.
- Bug ứng dụng cập nhật sai số dư; giá trị sai được ghi và đồng bộ.
- Ransomware mã hóa tệp trên volume; thay đổi có thể được đồng bộ tới bản sao.
- Một migration lỗi làm hỏng schema; các replica tiếp tục phản ánh trạng thái mới.

Replica khỏe về mặt replication không đồng nghĩa dữ liệu có thể khôi phục về thời điểm trước sự cố.

| Cơ chế | Mục tiêu chính | Giới hạn |
| --- | --- | --- |
| Replication | Duy trì bản sao và khả năng tiếp tục phục vụ khi một thành viên lỗi | Có thể sao chép lỗi logic, xóa nhầm và corruption |
| Snapshot | Chụp trạng thái volume hoặc dữ liệu tại một thời điểm | Có thể không nhất quán ứng dụng nếu không phối hợp freeze/quiesce; snapshot cùng backend không luôn chống được mất toàn bộ vùng |
| Backup | Giữ bản sao có retention để phục hồi sau mất/hỏng dữ liệu | Chỉ hữu ích khi có thể truy cập, giải mã và restore thành công |
| Point-in-time recovery (PITR) | Khôi phục tới thời điểm trước thao tác lỗi bằng backup nền và log/WAL | Phụ thuộc chuỗi backup, log liên tục, thời gian lưu và quy trình replay |
| Export/archival | Giữ dữ liệu ở định dạng hoặc hệ thống lưu trữ khác | Có thể thiếu metadata, transaction context hoặc quan hệ nếu export không đầy đủ |

Một chiến lược dữ liệu thường kết hợp replication để duy trì dịch vụ và backup/PITR để phục hồi lịch sử dữ liệu.

## 6. PersistentVolume không thay thế backup

PVC/PV giúp dữ liệu tồn tại qua vòng đời container hoặc Pod theo backend và chính sách lưu trữ. Nếu Pod bị thay thế, volume có thể được gắn lại cho Pod mới. Điều đó không bảo vệ trước mọi tình huống:

- Người vận hành xóa nhầm PVC/PV hoặc backend storage.
- Ứng dụng ghi dữ liệu sai lên volume.
- Database corruption lan tới file dữ liệu.
- Storage backend hoặc vùng lưu trữ gặp sự cố.
- Ransomware hoặc tài khoản bị xâm nhập xóa cả volume và snapshot có thể truy cập.
- Reclaim policy hoặc retention policy khiến tài nguyên bị xóa ngoài dự kiến.

Backup nên có vòng đời, quyền truy cập và failure domain đủ độc lập với dữ liệu nguồn. Cần kiểm tra retention, encryption, immutable/offline copy nếu phù hợp, và thường xuyên thực hiện restore test.

## 7. Xây dựng chiến lược backup và phục hồi dữ liệu

### 7.1. Xác định RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc dữ liệu về trạng thái sử dụng được.

RPO/RTO cần xác định theo loại dữ liệu và mức độ quan trọng của nghiệp vụ. Database giao dịch, tệp người dùng, cache và báo cáo có thể có mục tiêu khác nhau.

Ví dụ, một hệ thống có RPO 15 phút cần backup hoặc log recovery đủ để phục hồi tới thời điểm gần nhất cách sự cố không quá 15 phút. RTO 2 giờ nghĩa là quy trình khôi phục phải đưa dữ liệu và dịch vụ về trạng thái có thể sử dụng trong vòng hai giờ. Đây là mục tiêu thiết kế; cần diễn tập để biết thời gian thực tế.

### 7.2. Các thành phần cần bảo vệ

Một kế hoạch khôi phục có thể cần bao gồm:

- Database backup đầy đủ và incremental/differential tùy công nghệ.
- WAL/binlog/transaction log để PITR hoặc replay.
- Snapshot volume phối hợp với ứng dụng để đạt consistency.
- Object storage versioning/retention cho tệp và tài liệu.
- Message broker retention, offset và dead-letter queue.
- Cấu hình ứng dụng, schema, migration và manifest triển khai.
- Khóa mã hóa, credential khôi phục và tài liệu truy cập khẩn cấp.
- Backup etcd hoặc phương thức tái tạo trạng thái cluster phù hợp với nền tảng.

Backup etcd phục vụ khôi phục trạng thái Kubernetes; nó không thay thế backup database nghiệp vụ. Ngược lại, database backup không khôi phục Deployment, Service, RBAC hoặc cấu hình cluster.

### 7.3. Restore phải được kiểm thử

Một file backup tồn tại không chứng minh hệ thống có thể khôi phục. Restore test cần xác minh:

1. Bản backup đọc được, giải mã được và có đủ metadata.
2. Chuỗi backup/log liên tục tới điểm khôi phục mong muốn.
3. Database có thể khởi động và hoàn tất recovery.
4. Schema, index, sequence và quan hệ dữ liệu được phục hồi đúng.
5. Ứng dụng tương thích với phiên bản schema được khôi phục.
6. Các kiểm tra nghiệp vụ và đối soát sau restore đạt yêu cầu.
7. Thời gian thực hiện nằm trong RTO đã cam kết.

Nên diễn tập trong môi trường cô lập, tránh restore đè lên dữ liệu production khi chưa xác định rõ nguồn và phạm vi.

## 8. Logic bug cần quy trình sửa lỗi riêng

Khi phát hiện lỗi logic, quy trình xử lý thường gồm:

1. Xác định chức năng, phiên bản và nhóm dữ liệu bị ảnh hưởng.
2. Dừng hoặc giới hạn luồng gây thêm sai lệch nếu cần, ví dụ tắt feature flag hoặc ngừng consumer.
3. Thu thập log, trace, request mẫu và dấu vết dữ liệu trước khi thay đổi.
4. Tái hiện lỗi bằng test có dữ liệu an toàn.
5. Sửa code/rule và bổ sung regression test cho trường hợp lỗi.
6. Triển khai canary hoặc rollout có kiểm soát.
7. Đối chiếu kết quả nghiệp vụ sau triển khai.
8. Xác định dữ liệu đã sai có cần sửa hoặc bù trừ riêng không.

Rollback phiên bản có thể ngăn bug tiếp tục phát sinh nhưng không tự sửa các bản ghi đã bị ghi sai. Nếu thao tác đã gây side effect bên ngoài như gửi tiền, phát hành hóa đơn hoặc gửi thông báo, cần quy trình compensation phù hợp và audit.

## 9. Thiết kế ứng dụng để chịu được restart và retry

### 9.1. Idempotency

Một thao tác idempotent có thể được thực hiện lại mà không tạo thêm tác động ngoài mong muốn sau lần đầu. Ví dụ API tạo đơn hàng nhận một idempotency key; nếu client retry cùng key, API trả lại kết quả của lần xử lý trước thay vì tạo đơn mới.

Idempotency đặc biệt quan trọng khi Pod bị dừng giữa lúc xử lý request. Client có thể không biết transaction đã commit hay chưa và gửi lại. Ứng dụng cần khóa duy nhất, transaction hoặc bảng idempotency để phân biệt request mới với retry.

### 9.2. Transaction và outbox pattern

Nếu một nghiệp vụ vừa ghi database vừa phát message, hai thao tác có thể không cùng thành công. Database commit nhưng publish message thất bại sẽ làm worker không biết có việc cần xử lý; publish trước rồi database rollback có thể tạo message không hợp lệ.

Outbox pattern ghi thay đổi nghiệp vụ và sự kiện cần phát trong cùng transaction database. Một publisher đọc outbox và gửi message; consumer xử lý idempotent để chịu được giao nhận lặp. Pattern này giúp phục hồi luồng sự kiện, nhưng vẫn cần retention, retry và giám sát backlog.

### 9.3. Retry có giới hạn

Retry giúp vượt qua lỗi tạm thời, nhưng retry vô hạn hoặc đồng loạt có thể làm dịch vụ phụ thuộc quá tải. Dùng timeout, exponential backoff, jitter, giới hạn số lần thử và dead-letter queue khi phù hợp. Với thao tác có side effect, retry phải kết hợp idempotency.

### 9.4. Business reconciliation

Một tiến trình đối soát có thể phát hiện trạng thái không nhất quán giữa các hệ thống, ví dụ đơn hàng đã thanh toán nhưng chưa được đánh dấu paid. Tiến trình này cần biết nguồn nào là authoritative, quy tắc chuyển trạng thái nào hợp lệ và cách xử lý xung đột.

Không nên tự động ghi đè mọi khác biệt. Một số sai lệch cần đưa vào hàng đợi review hoặc quy trình bù trừ để tránh sửa nhầm một giao dịch hợp lệ.

## 10. Tránh tự phục hồi làm sự cố lan rộng

Tự động restart, retry hoặc scale có thể khuếch đại sự cố nếu chính sách không phù hợp:

- Liveness kiểm tra database ngoài và restart toàn bộ API khi database lỗi.
- Nhiều worker retry đồng thời khiến queue hoặc database quá tải.
- Autoscaler tăng replica trong khi dependency đã hết connection capacity.
- Rollout thay tất cả Pod cùng lúc và đưa bug logic tới toàn bộ traffic.
- Controller tạo Pod thay thế liên tục trong khi cấu hình sai chưa được sửa.

Các biện pháp giảm tác động:

- Dùng readiness để ngừng gửi traffic tới Pod không thể phục vụ.
- Giữ liveness tập trung vào trạng thái tiến trình có thể tự phục hồi.
- Giới hạn retry và dùng backoff/jitter.
- Dùng circuit breaker hoặc bulkhead cho dependency dễ lỗi.
- Rollout theo canary/rolling update và theo dõi error rate, latency, business metrics.
- Dùng feature flag để tắt chức năng lỗi mà vẫn giữ các chức năng khác hoạt động.
- Đặt giới hạn scale và bảo đảm dependency có capacity tương ứng.
- Có cơ chế pause rollout khi chỉ số kỹ thuật hoặc nghiệp vụ vượt ngưỡng.

## 11. Ví dụ tổng hợp: API vẫn khỏe nhưng dữ liệu đơn hàng sai

Giả sử một bản phát hành mới có bug làm áp dụng chiết khấu hai lần. API process vẫn chạy, liveness trả `200`, readiness thành công và cả ba replica đều Ready. Người dùng tạo đơn hàng thành công về mặt HTTP nhưng tổng tiền bị tính thấp hơn đúng quy tắc.

Kubernetes không phát hiện sai lệch nếu probe chỉ kiểm tra process và khả năng nhận traffic. ReplicaSet cũng không thay Pod vì số replica vẫn đủ. HPA có thể tăng replica khi tải tăng, nhưng các Pod mới đều chạy cùng image lỗi và tiếp tục tạo đơn sai.

Quy trình xử lý cần:

1. Dùng business metric hoặc đối soát để phát hiện tổng tiền sai.
2. Tắt feature hoặc rollback phiên bản nếu việc đó an toàn với schema hiện tại.
3. Triển khai code đã sửa và regression test cho trường hợp áp dụng chiết khấu.
4. Xác định các đơn hàng bị ảnh hưởng trong khoảng thời gian lỗi.
5. Tính lại giá trị theo nguồn dữ liệu và quy tắc có thẩm quyền.
6. Thực hiện điều chỉnh/bù trừ qua quy trình có audit, không sửa trực tiếp hàng loạt khi chưa kiểm chứng.
7. Theo dõi synthetic checkout và business invariants sau khắc phục.

Ví dụ này cho thấy khôi phục trạng thái Pod không sửa được kết quả nghiệp vụ sai đã ghi vào database.

## 12. Ví dụ tổng hợp: Pod được tạo lại nhưng dữ liệu đã bị xóa

Một database chạy trong StatefulSet dùng PVC. Người vận hành chạy nhầm lệnh xóa một nhóm bản ghi; thao tác commit và replication tới các replica. Sau đó Pod database bị lỗi và StatefulSet tạo Pod mới với ordinal cũ, gắn lại PVC.

Pod mới có thể khởi động bình thường, database phục hồi log và các replica đồng bộ. Tuy nhiên, các bản ghi đã xóa vẫn không xuất hiện vì lệnh xóa là một thay đổi hợp lệ đã được ghi và replication. PVC vẫn tồn tại, replica vẫn khỏe, nhưng dữ liệu cần phục hồi đã mất khỏi trạng thái hiện tại.

Quy trình cần xác định thời điểm trước thao tác xóa, dùng backup nền và WAL/binlog để PITR vào môi trường phục hồi riêng, kiểm tra dữ liệu, rồi áp dụng phương án merge/restore có kiểm soát. Cần xác định rõ có thể phục hồi toàn database, một bảng hay một tập bản ghi và ảnh hưởng tới các transaction hợp lệ phát sinh sau thời điểm backup.

## 13. Sơ đồ phân lớp phục hồi

```mermaid
flowchart TD
    A[Phát hiện sự cố] --> B{Loại sự cố?}
    B -->|Process/Pod/Node| C[Self-healing của Kubernetes]
    C --> D[Restart / replace / reschedule]
    D --> E[Probe và service xác nhận khả năng phục vụ]
    B -->|Logic hoặc cấu hình| F[Chẩn đoán và sửa code/config]
    F --> G[Test, canary hoặc rollback]
    G --> H[Kiểm chứng nghiệp vụ]
    B -->|Dữ liệu bị mất/hỏng| I[Khoanh vùng và dừng ghi nếu cần]
    I --> J[Backup / snapshot / log / PITR]
    J --> K[Restore cô lập và kiểm tra tính nhất quán]
    K --> L[Phục hồi dữ liệu có kiểm soát]
    E --> M[Theo dõi SLO và business invariants]
    H --> M
    L --> M
```

Không phải mọi sự cố chỉ thuộc một nhánh. Ví dụ node failure có thể đồng thời làm mất một phần dữ liệu chưa được replicate; bug logic có thể vừa cần rollback code vừa cần sửa bản ghi. Phân loại ban đầu giúp chọn đúng quy trình, nhưng vẫn phải đánh giá các tác động liên quan.

## 14. Chẩn đoán: hệ thống đã tự phục hồi đến đâu?

Khi một Pod hoặc dịch vụ gặp lỗi, hãy kiểm tra riêng trạng thái điều phối và kết quả nghiệp vụ.

### 14.1. Kiểm tra trạng thái workload

```bash
kubectl get nodes
kubectl get deployments,statefulsets,replicasets -n <namespace>
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Các câu hỏi cần trả lời:

- Số replica mong muốn và thực tế có khớp không?
- Pod đang Running, Pending, NotReady, Evicted hay CrashLoopBackOff?
- Container restart bao nhiêu lần và exit code/reason là gì?
- Pod mới có cùng image/config revision với Pod lỗi không?
- Node có `MemoryPressure`, `DiskPressure`, `NotReady` hoặc taint bất thường không?
- PVC/PV có mount đúng và backend storage hoạt động không?

### 14.2. Kiểm tra khả năng phục vụ

```bash
kubectl get service,endpointslice -n <namespace>
kubectl get pods -n <namespace> -o wide
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
```

Xác minh endpoint Ready, tỷ lệ lỗi, latency và khả năng truy cập từ client. Một Pod Running nhưng NotReady không nên được tính là đã phục hồi khả năng phục vụ.

### 14.3. Kiểm tra tính đúng đắn nghiệp vụ

Đối chiếu metrics và kết quả thực tế:

- Tỷ lệ request thành công có đi cùng tỷ lệ giao dịch nghiệp vụ hoàn tất không?
- Có sai lệch tổng tiền, trạng thái, số lượng hoặc quan hệ dữ liệu không?
- Message backlog hoặc dead-letter queue có tăng không?
- Có request retry gây ghi trùng không?
- Các bản ghi có correlation ID và audit trail để xác định phiên bản xử lý không?
- Kết quả synthetic transaction và business invariants có đạt không?

### 14.4. Kiểm tra khả năng phục hồi dữ liệu

Nếu nghi ngờ mất hoặc hỏng dữ liệu, kiểm tra backup catalog, thời điểm snapshot, WAL/binlog, retention, quyền truy cập và kết quả restore gần nhất. Không ghi đè nguồn dữ liệu production bằng bản restore trước khi xác định phạm vi và có bản sao bảo toàn hiện trạng.

## 15. Tự động hóa remediation có kiểm soát

Một số hành động khắc phục có thể tự động hóa, nhưng cần xác định điều kiện kích hoạt và giới hạn:

| Hành động tự động | Điều kiện phù hợp | Guardrail cần có |
| --- | --- | --- |
| Restart container | Tiến trình kẹt và restart có khả năng khôi phục | Probe đúng mục tiêu, backoff, giới hạn restart và cảnh báo |
| Thay Pod | Pod mất hoặc không thể phục vụ | Controller, PDB cho disruption tự nguyện, readiness và capacity |
| Failover database | Primary không còn hoạt động và hệ thống xác nhận leader mới an toàn | Quorum, fencing, replication lag và chống split-brain |
| Retry message | Lỗi tạm thời có khả năng hết | Idempotency, backoff, retry limit và dead-letter queue |
| Rollback release | Chỉ số sau triển khai vượt ngưỡng và phiên bản trước tương thích dữ liệu | Migration tương thích, kiểm soát rollout và kiểm tra sau rollback |
| Restore dữ liệu | Có bằng chứng mất/hỏng dữ liệu và điểm phục hồi được xác định | Phê duyệt phù hợp, restore thử, bảo toàn nguồn và kiểm tra nghiệp vụ |

Restore dữ liệu thường có tác động lớn và có thể ghi đè trạng thái hiện tại. Không nên kích hoạt tự động chỉ từ một probe hoặc một cảnh báo đơn lẻ. Cần quy trình xác minh, quyền hạn và audit rõ ràng.

## 16. Kiểm thử khả năng tự phục hồi và phục hồi dữ liệu

Một hệ thống chỉ nên được xem là có khả năng phục hồi khi các kịch bản đã được diễn tập và đo lường.

### 16.1. Kiểm thử self-healing của workload

- Dừng một container trong namespace lab và xác nhận kubelet restart theo chính sách.
- Xóa một Pod do Deployment quản lý và xác nhận ReplicaSet tạo Pod thay thế.
- Đánh dấu node lab không schedulable rồi drain theo quy trình để quan sát Pod mới được lập lịch.
- Làm readiness thất bại và xác nhận endpoint không còn nhận traffic mới.
- Làm liveness thất bại có kiểm soát và xác nhận container restart.

### 16.2. Kiểm thử lỗi logic

- Tạo test tái hiện bug trong môi trường không có dữ liệu production.
- Xác nhận health probes có thể vẫn xanh dù business assertion thất bại.
- Kiểm tra canary/alert phát hiện sai lệch nghiệp vụ.
- Thử rollback code và xác minh tương thích schema.
- Kiểm tra quy trình sửa dữ liệu bị ảnh hưởng bằng script có dry-run và audit.

### 16.3. Diễn tập backup/restore

- Chọn một bản backup và điểm khôi phục rõ ràng.
- Restore vào môi trường cô lập.
- Replay log tới thời điểm yêu cầu.
- Chạy integrity checks và business reconciliation.
- Đo RTO và lượng dữ liệu mất so với RPO.
- Ghi nhận các bước thiếu, quyền truy cập và phụ thuộc cần cải thiện.

Không gây lỗi node, OOM, xóa dữ liệu hoặc failover trên production để thực hành nếu chưa có kế hoạch thử nghiệm được kiểm soát.

## 17. Các nhầm lẫn thường gặp

- **Pod mới Ready nghĩa là dữ liệu đã được phục hồi.** Readiness chỉ phản ánh điều kiện phục vụ do ứng dụng định nghĩa; nó không chứng minh dữ liệu đã trở lại trạng thái trước sự cố.
- **Restart sẽ sửa bug.** Restart chạy lại cùng image và thường cùng cấu hình; bug deterministic có thể lặp lại.
- **Replica khỏe nghĩa là dữ liệu đúng.** Replication có thể sao chép thao tác xóa hoặc dữ liệu sai.
- **PVC tồn tại nghĩa là có backup.** PVC là tài nguyên lưu trữ đang dùng; nó không tự tạo bản sao độc lập để phục hồi.
- **Rollback Deployment đảo ngược migration.** Rollback Pod template không hoàn tác transaction hoặc schema change đã commit.
- **Autoscaling giải quyết mọi sự cố tải.** Thêm Pod có thể làm database hoặc dịch vụ phụ thuộc quá tải hơn.
- **PDB ngăn mọi Pod bị mất.** PDB chủ yếu kiểm soát disruption tự nguyện qua eviction API; nó không bảo vệ trước mọi lỗi node hoặc xóa cưỡng bức.
- **Self-healing bảo đảm không mất dữ liệu.** Khả năng chạy lại workload và độ bền dữ liệu là hai thuộc tính riêng.
- **Có backup là đủ.** Chỉ restore test mới chứng minh backup có thể sử dụng trong thời gian mục tiêu.

## 18. Bài tập tự kiểm tra

1. Deployment yêu cầu ba replica; một Pod crash và được tạo lại. Kubernetes đã phục hồi điều gì? Những gì chưa thể kết luận về tính đúng đắn của kết quả API?
2. Một bug tính sai chiết khấu được triển khai tới mọi replica. Vì sao liveness/readiness có thể vẫn xanh? Cần tín hiệu nào để phát hiện?
3. Database có ba replica và một bản ghi bị xóa nhầm. Vì sao replication không khôi phục bản ghi đó?
4. PVC vẫn tồn tại sau khi Pod bị thay thế. Những rủi ro dữ liệu nào vẫn còn?
5. Vì sao rollback Deployment không tự hoàn tác migration database?
6. Hãy thiết kế một quy trình PITR sau khi phát hiện xóa nhầm dữ liệu, bao gồm điểm phục hồi, môi trường restore và bước xác minh.
7. Một worker retry message sau timeout. Làm thế nào để bảo đảm một side effect nghiệp vụ không xảy ra hai lần?
8. Phân biệt restart container, thay Pod, reschedule, failover database và restore backup.
9. Những guardrail nào cần có trước khi tự động hóa remediation hoặc restore dữ liệu?

## 19. Checklist vận hành

- [ ] Đã xác định sự cố thuộc tiến trình, Pod/node, cấu hình, logic hay dữ liệu chưa?
- [ ] Đã phân biệt restart, Pod replacement, rescheduling và eviction chưa?
- [ ] Workload có đạt Ready và endpoint có phục vụ request mới không?
- [ ] Có kiểm chứng chức năng nghiệp vụ ngoài probe kỹ thuật không?
- [ ] Có business invariants, audit log và đối soát để phát hiện dữ liệu sai không?
- [ ] Ứng dụng có idempotency, transaction và retry có giới hạn không?
- [ ] Replication có được phân biệt rõ với backup/PITR không?
- [ ] Backup có retention, quyền truy cập và failure domain phù hợp không?
- [ ] Restore test đã chứng minh RPO/RTO chưa?
- [ ] Rollback code có tương thích schema và dữ liệu hiện tại không?
- [ ] Quy trình sửa hoặc phục hồi dữ liệu có dry-run, kiểm tra và audit không?
- [ ] Tự động remediation có guardrail, backoff và giới hạn tác động không?
- [ ] Đã diễn tập node failure, logic bug và data recovery riêng biệt chưa?

Người học nắm vững chủ đề khi có thể giải thích chính xác Kubernetes tự phục hồi phần nào của workload, nhận biết vì sao bug logic và dữ liệu sai vẫn tồn tại sau restart hoặc replacement, và thiết kế được quy trình riêng cho sửa code, đối soát nghiệp vụ, backup/PITR và restore. Mục tiêu là khôi phục dịch vụ mà vẫn bảo toàn tính đúng đắn và khả năng truy vết dữ liệu.
