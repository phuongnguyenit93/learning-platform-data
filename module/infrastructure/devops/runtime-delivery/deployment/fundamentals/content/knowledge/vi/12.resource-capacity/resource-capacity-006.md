# Ảnh hưởng của tự động co giãn trong lúc thay đổi phiên bản

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai một phiên bản mới thường diễn ra đồng thời với hoạt động phục vụ traffic và điều chỉnh tài nguyên. Khi tải thay đổi, hệ thống tự động co giãn có thể tăng hoặc giảm số instance, Pod, worker hoặc node. Nếu autoscaling và rollout không phối hợp, nền tảng có thể thiếu capacity đúng lúc cần tạo phiên bản mới, loại bỏ instance trước khi công việc hoàn tất hoặc làm số lượng bản sao dao động khiến rollout kéo dài.

Tự động co giãn (autoscaling) và thay đổi phiên bản (deployment rollout) giải quyết hai mục tiêu khác nhau. Autoscaling điều chỉnh capacity theo nhu cầu hoặc chính sách tài nguyên; rollout thay thế phiên bản đang chạy bằng phiên bản mới. Hai bộ điều khiển có thể cùng tác động đến số lượng workload và vị trí chạy, vì vậy kế hoạch triển khai phải tính đến cả tải hiện tại, capacity dự phòng, thời gian khởi động, readiness, giới hạn tài nguyên và cách scale-down.

Bài học này giải thích tương tác giữa Horizontal Pod Autoscaler (HPA), Cluster Autoscaler, nhóm máy ảo tự động co giãn và các chiến lược rolling, canary, blue-green. Người học sẽ biết cách đặt giới hạn surge/unavailable, chuẩn bị resource request, giữ đủ capacity trong giai đoạn chuyển phiên bản và phát hiện tình trạng autoscaling làm rollout không tiến triển.

Sau bài học này, người học có thể:

- Phân biệt autoscaling workload với autoscaling hạ tầng và vai trò của từng bộ điều khiển.
- Giải thích cách HPA và rollout cùng tác động đến số lượng replica.
- Ước lượng capacity cần có khi rolling, canary hoặc blue-green.
- Thiết kế resource request/limit, min/max replica và chính sách scale-down phù hợp.
- Nhận diện các vấn đề do startup, readiness, metric, quota, scheduling và node scale-up gây ra.
- Thiết lập quan sát và quy tắc phối hợp để rollout ổn định khi tải biến động.

## 1. Autoscaling và rollout có mục tiêu khác nhau

**Autoscaling** điều chỉnh lượng tài nguyên đang chạy để đáp ứng tải, độ trễ, queue backlog hoặc chính sách vận hành. **Rollout** thay thế dần phiên bản cũ bằng phiên bản mới theo một chiến lược được chọn.

| Cơ chế | Đối tượng điều chỉnh | Mục tiêu | Ví dụ |
|---|---|---|---|
| Horizontal Pod Autoscaler (HPA) | Số Pod của workload | Tăng/giảm bản sao theo metric | Tăng checkout API từ 4 lên 8 Pod khi CPU cao |
| Workload autoscaler của nền tảng khác | Số instance hoặc worker | Đáp ứng tải theo metric hoặc lịch | Tăng worker theo queue backlog |
| Cluster Autoscaler | Số node trong cluster | Cung cấp node khi Pod không thể schedule hoặc giảm node nhàn rỗi | Thêm node khi Pod mới ở trạng thái Pending do thiếu CPU |
| Cloud Auto Scaling Group | Số VM/instance | Điều chỉnh capacity hạ tầng | Tăng nhóm VM chạy Kubernetes worker |
| Vertical Pod Autoscaler (VPA) | CPU/memory request của Pod | Điều chỉnh lượng tài nguyên mỗi Pod cần | Đề xuất tăng memory request sau khi quan sát usage |

Các cơ chế này không thay thế nhau. HPA có thể yêu cầu thêm Pod nhưng không tự tạo đủ node; Cluster Autoscaler hoặc cloud autoscaling cần cung cấp máy để các Pod mới được schedule. VPA có thể thay đổi resource request và trong một số chế độ cần khởi động lại Pod, do đó cần phối hợp riêng với rollout.

Trong Kubernetes, Deployment controller quản lý quá trình thay ReplicaSet và HPA điều chỉnh số replica mong muốn thông qua scale interface của workload. Hai controller hoạt động độc lập nhưng cùng ảnh hưởng đến trạng thái cuối. Khi HPA thay đổi desired replicas trong lúc rollout, Deployment controller phải tiếp tục phân bổ replica giữa phiên bản cũ và mới theo chiến lược cập nhật.

## 2. Vì sao autoscaling làm thay đổi rollout?

Một rollout thường giả định có một số lượng replica mục tiêu và một lượng capacity dự phòng để tạo Pod mới trước khi loại bỏ Pod cũ. Autoscaling khiến số replica mục tiêu thay đổi trong khi rollout đang diễn ra.

Ví dụ, một Deployment đang có 6 replica. Rolling update được cấu hình để tạo tối đa 2 Pod vượt mức mong muốn và cho phép tối đa 1 Pod không sẵn sàng trong quá trình thay thế. Trong lúc cập nhật, tải tăng và HPA nâng desired replicas lên 10. Bộ điều khiển rollout phải làm việc với mục tiêu mới; tổng số Pod có thể tăng đáng kể vì vừa cần đạt 10 replica, vừa có thể cần capacity surge để thay thế an toàn.

Ngược lại, nếu tải giảm và HPA hạ desired replicas từ 6 xuống 3 khi rollout chưa hoàn tất, số lượng Pod có thể giảm trong lúc hai phiên bản đang cùng tồn tại. Điều này có thể làm giảm số Pod sẵn sàng, thay đổi tỷ lệ traffic thực tế và kéo dài quá trình xác minh.

Các tương tác cần lưu ý:

- Desired replica count thay đổi giữa rollout.
- Pod phiên bản mới cần thời gian tải image, khởi động và đạt readiness.
- HPA có thể đánh giá metric trên tập Pod gồm cả phiên bản cũ và mới.
- Pod mới chưa có metric hoặc chưa Ready có thể ảnh hưởng cách tính autoscaling.
- Node chưa đủ capacity khiến Pod mới Pending dù HPA đã yêu cầu tăng replica.
- Scale-down có thể chấm dứt Pod đang xử lý request hoặc job nếu shutdown không được thiết kế tốt.
- Rolling, canary và blue-green có mức tiêu thụ capacity khác nhau.

Vì vậy, rollout cần được kiểm tra dưới cả tải bình thường và tình huống autoscaling tăng/giảm trong lúc thay phiên bản.

## 3. HPA hoạt động như thế nào khi đang rollout?

HPA quan sát một hoặc nhiều metric rồi điều chỉnh số replica mục tiêu trong giới hạn minReplicas và maxReplicas. Metric có thể là CPU, memory, custom metric hoặc external metric như request rate và queue backlog.

Với CPU utilization, tỷ lệ sử dụng thường được tính dựa trên mức CPU usage so với CPU request của container. Nếu request không được khai báo phù hợp, HPA có thể không tính được utilization có ý nghĩa hoặc đưa ra quyết định không phản ánh capacity thực tế.

Trong rollout, tập Pod có thể bao gồm:

- Pod cũ đang phục vụ đầy đủ traffic.
- Pod mới đang khởi động và chưa Ready.
- Pod mới đã Ready nhưng chưa nhận nhiều traffic.
- Pod cũ đang draining và chờ kết thúc.
- Pod bị lỗi hoặc không thu thập được metric.

HPA có thể quan sát metric của các Pod này theo cơ chế của metric provider và trạng thái Pod. Pod mới chưa có metric, metric thiếu hoặc readiness chưa ổn định có thể làm phản ứng scale khác với kỳ vọng. Không nên giả định rằng HPA chỉ nhìn phiên bản đang nhận traffic hoặc rằng mọi Pod đều có tải tương đương.

Các nguyên tắc nên áp dụng:

1. Khai báo CPU/memory request thực tế cho workload để metric utilization có ý nghĩa.
2. Dùng minReplicas đủ lớn để bảo đảm capacity tối thiểu trong rollout.
3. Đặt maxReplicas phù hợp với quota, database connection limit và capacity hạ tầng.
4. Dùng stabilization window hoặc behavior policy để hạn chế scale dao động quá nhanh.
5. Theo dõi metric theo version/revision để phân biệt tải của phiên bản cũ và mới.
6. Kiểm tra thời gian startup và readiness để Pod mới không bị tính là capacity sẵn sàng quá sớm.
7. Với canary, đo metric riêng cho phiên bản canary hoặc backend pool của nó.

HPA điều chỉnh số lượng bản sao theo metric, nhưng không tự xác minh phiên bản mới hoạt động đúng về nghiệp vụ. Rollout controller và release gate vẫn cần health check, smoke test và tiêu chí tiếp tục/dừng riêng.

## 4. Capacity surge và giới hạn unavailable trong rolling update

Rolling update tạo Pod mới trước khi giảm Pod cũ hoặc kết hợp hai thao tác theo giới hạn đã cấu hình. Hai tham số thường gặp trong Kubernetes Deployment là:

- **maxSurge:** số Pod bổ sung tối đa được phép vượt desired replicas trong quá trình rollout.
- **maxUnavailable:** số Pod tối đa có thể không sẵn sàng so với desired replicas trong quá trình rollout.

Ví dụ, Deployment có 10 replica, maxSurge là 2 và maxUnavailable là 1. Trong giai đoạn cập nhật, controller có thể tạo thêm tối đa 2 Pod vượt mục tiêu và cho phép tối đa 1 Pod không sẵn sàng theo quy tắc rollout. Những giá trị này tạo ra sự cân bằng giữa tốc độ thay thế, capacity tạm thời và mức gián đoạn chấp nhận được.

| Cấu hình | Tác động | Khi phù hợp |
|---|---|---|
| Surge cao, unavailable thấp | Giữ nhiều capacity hơn nhưng cần thêm CPU/memory/node | Dịch vụ cần duy trì availability và có đủ quota |
| Surge thấp, unavailable thấp | Rollout chậm hơn, ít capacity bổ sung | Cluster hạn chế tài nguyên |
| Surge thấp, unavailable cao hơn | Tiết kiệm tài nguyên nhưng có thể giảm capacity phục vụ | Dịch vụ chấp nhận giảm công suất trong cửa sổ bảo trì |
| Surge bằng 0 | Không tạo Pod vượt desired replicas | Cần đánh giá kỹ nguy cơ thiếu capacity trong thay thế |

Khi HPA tăng desired replicas trong rollout, số lượng Pod tuyệt đối có thể lớn hơn dự tính ban đầu. Vì vậy, capacity planning nên tính đến desired replicas lớn nhất dự kiến trong cửa sổ rollout, cộng phần surge và phần dự phòng cho hệ thống khác.

Một ước lượng đơn giản cho số Pod cần có ở đỉnh rollout:

\[
N_{peak} \approx N_{desired,max} + N_{surge}
\]

Đây là ước lượng capacity cho workload trong giai đoạn rollout, chưa tính Pod lỗi, DaemonSet, hệ thống phụ trợ hoặc nhu cầu dự phòng của node. Cần tính thêm CPU/memory request của mỗi Pod và khả năng phân bố theo zone.

## 5. Cluster Autoscaler và thời gian cung cấp node

HPA có thể tăng replica nhanh hơn tốc độ hạ tầng tạo node mới. Khi cluster không còn đủ CPU, memory hoặc tài nguyên khác, Pod mới ở trạng thái Pending. Cluster Autoscaler có thể nhận diện Pod không schedule được và yêu cầu thêm node, nhưng việc tạo VM, bootstrap node, tải image và khởi động workload cần thời gian.

Chuỗi sự kiện có thể là:

1. Tải tăng, HPA tăng desired replicas.
2. Deployment rollout đồng thời cần tạo Pod phiên bản mới.
3. Scheduler không tìm được node phù hợp nên Pod Pending.
4. Cluster Autoscaler yêu cầu node group mở rộng.
5. Cloud provider tạo VM, node tham gia cluster và sẵn sàng.
6. Scheduler đặt Pod lên node mới.
7. Pod tải image, khởi động và thực hiện readiness check.
8. Pod mới bắt đầu nhận traffic khi endpoint được công bố.

Khoảng thời gian từ bước 1 đến bước 8 có thể dài hơn thời gian rollout dự kiến. Nếu release gate chỉ chờ một timeout ngắn, rollout có thể bị đánh dấu thất bại dù hạ tầng đang scale đúng quy trình. Ngược lại, nếu chờ vô hạn, release có thể bị treo khi quota hoặc giới hạn cloud không cho phép tạo node.

Các biện pháp:

- Duy trì node headroom cho rollout quan trọng.
- Đặt giới hạn node group và quota cloud đủ cho surge dự kiến.
- Theo dõi Pod Pending, unschedulable reason và thời gian node provisioning.
- Chọn instance type phù hợp với resource request và topology.
- Dùng image cache hoặc registry gần cluster để giảm thời gian pull.
- Đặt timeout rollout dựa trên startup time và node provisioning thực tế.
- Xác minh Cluster Autoscaler không bị giới hạn bởi max node hoặc policy scale-down.

Cluster Autoscaler thường không tạo node chỉ vì dự báo sẽ cần capacity; nó phản ứng theo trạng thái scheduling và cấu hình. Nếu cần capacity chắc chắn trước một đợt phát hành lớn, có thể chủ động tăng node group hoặc dùng cơ chế capacity reservation theo khả năng nền tảng.

## 6. Resource request, limit và khả năng lập lịch

Autoscaling chỉ hữu ích khi mỗi workload khai báo tài nguyên phù hợp. Scheduler dùng request để quyết định Pod có thể đặt lên node hay không; HPA có thể dùng request làm mẫu số cho CPU utilization. Limit kiểm soát mức tiêu thụ tối đa ở runtime, nhưng limit không thay thế request.

| Thiết lập | Ý nghĩa | Rủi ro khi đặt sai |
|---|---|---|
| CPU request | Mức CPU dùng để lập lịch và có thể làm cơ sở tính utilization | Quá cao gây Pending; quá thấp làm utilization cao giả tạo |
| Memory request | Mức memory scheduler dành chỗ | Quá cao lãng phí; quá thấp có thể gây tranh chấp và khó lập lịch |
| CPU limit | Giới hạn CPU runtime | Quá thấp có thể throttling và tăng latency |
| Memory limit | Giới hạn memory runtime | Quá thấp có thể khiến container bị OOMKilled |
| Pod count | Số bản sao mong muốn | Quá thấp thiếu capacity; quá cao gây quá tải dependency |
| Topology constraints | Phân bố Pod theo zone/node | Constraint quá chặt có thể làm Pod không schedule được |

Ví dụ, nếu CPU request đặt quá thấp, HPA có thể thấy utilization cao và scale out mạnh dù tổng CPU thực tế của node vẫn còn. Điều này có thể tạo thêm Pod, làm rollout surge lớn hơn và tăng áp lực lên database. Nếu request đặt quá cao, scheduler có thể không tìm được node để đặt Pod mới dù CPU thực tế đang nhàn rỗi.

Cần kiểm tra request/limit bằng số liệu production hoặc load test, sau đó kiểm chứng trong môi trường staging có tải tương tự.

## 7. Autoscaling và readiness trong quá trình thay phiên bản

Pod mới không nên được tính là capacity phục vụ cho đến khi nó thực sự sẵn sàng. Startup probe, readiness probe và liveness probe có vai trò khác nhau:

- Startup probe cho phép ứng dụng có thời gian khởi động mà không bị kiểm tra liveness quá sớm.
- Readiness probe xác định Pod có thể nhận traffic hay chưa.
- Liveness probe phát hiện tiến trình bị kẹt và có thể kích hoạt restart.

Nếu readiness quá nông, Pod có thể được đưa vào Service trước khi cache, connection pool hoặc dependency sẵn sàng. Nếu readiness quá nghiêm ngặt và phụ thuộc vào một dịch vụ ngoài đang chậm, nhiều Pod có thể bị rút khỏi traffic cùng lúc.

Trong rollout kết hợp autoscaling, cần theo dõi:

- Thời gian từ Pod creation đến Ready.
- Số Pod mới đang Starting, Pending, Ready và NotReady.
- Số endpoint được công bố cho Service.
- Số request thực tế đến từng revision.
- Error rate và latency của Pod mới so với Pod cũ.
- Số lần restart và OOMKilled.
- Mức sử dụng CPU/memory sau khi Pod nhận traffic.

Readiness đạt không đồng nghĩa với capacity đủ. Một Pod có thể Ready nhưng chưa được warm cache hoặc chưa có connection pool ổn định. Với workload nhạy latency, có thể cần bước warm-up hoặc pre-traffic check trước khi đưa Pod vào pool.

## 8. Scale-down trong lúc rollout: rủi ro và kiểm soát

Scale-down có thể xảy ra vì tải giảm, HPA điều chỉnh desired replicas hoặc Cluster Autoscaler loại bỏ node nhàn rỗi. Nếu diễn ra trong lúc thay phiên bản, việc giảm capacity có thể ảnh hưởng rollout và request đang xử lý.

Các rủi ro thường gặp:

- HPA giảm số replica trong lúc Pod mới chưa Ready, làm số Pod phục vụ thấp hơn dự kiến.
- Cluster Autoscaler chọn node có Pod đang draining hoặc Pod mới, khiến eviction và rescheduling làm rollout chậm.
- Pod bị terminate trước khi request/job hoàn tất.
- Worker bị scale xuống khi đang giữ message hoặc lease.
- PodDisruptionBudget làm node drain chờ lâu hơn dự kiến.
- Connection pool đóng đột ngột gây lỗi request hoặc transaction.

Một số kiểm soát hữu ích:

1. Dùng HPA behavior với stabilization window để tránh scale-down quá nhanh khi metric giảm ngắn hạn.
2. Thiết lập scale-down policy theo từng bước để giảm replica từ từ.
3. Dùng readiness và graceful shutdown để ngừng nhận việc mới, drain và checkpoint trước khi process thoát.
4. Xác định minReplicas đủ cho availability và rollout.
5. Theo dõi eviction, drain duration và Pod termination.
6. Tránh để autoscaler loại bỏ node có stateful workload hoặc Pod quan trọng mà chưa có phương án di chuyển.
7. Kiểm tra PDB và giới hạn disruption của node drain.

PDB và Deployment rollout điều khiển hai loại disruption khác nhau. PDB bảo vệ các thao tác eviction tự nguyện do công cụ như node drain; Deployment rolling update được điều khiển bởi maxUnavailable và maxSurge của Deployment. Không nên dựa vào PDB để thay thế chính sách rolling update.

## 9. HPA, VPA và thay đổi resource trong cùng cửa sổ phát hành

HPA điều chỉnh số Pod; VPA điều chỉnh request/limit được đề xuất hoặc áp dụng cho Pod tùy chế độ. Nếu cả hai thay đổi cùng lúc, việc lập lịch và autoscaling có thể dao động.

Ví dụ, VPA tăng CPU request sau khi quan sát workload. Nếu HPA dùng CPU utilization, mẫu số request tăng có thể làm utilization phần trăm giảm và HPA giảm replica. Nhưng mỗi Pod lại được cấp nhiều CPU hơn, nên capacity tổng thể thay đổi theo cách khó dự đoán nếu không phân tích đồng thời request và replica count.

Một số nguyên tắc:

- Không thay đổi lớn VPA recommendation và rollout cùng lúc nếu chưa thử nghiệm tương tác.
- Dùng VPA recommendation mode để thu thập đề xuất trước khi áp dụng.
- Nếu VPA cần restart Pod, phối hợp với rollout và disruption budget.
- Tránh để HPA và VPA cùng điều chỉnh cùng một tài nguyên theo cách xung đột.
- Theo dõi cả tổng CPU/memory request và mức sử dụng thực tế.
- Tách thay đổi cấu hình resource khỏi thay đổi ứng dụng khi cần khả năng quy kết nguyên nhân.

Không phải mọi nền tảng đều dùng HPA/VPA như Kubernetes. Nguyên tắc chung vẫn là hiểu bộ điều khiển nào thay đổi số lượng workload, bộ điều khiển nào thay đổi kích thước instance và cách các thay đổi ảnh hưởng đến scheduling, capacity và availability.

## 10. Tác động theo từng chiến lược rollout

### 10.1. Rolling deployment

Rolling thay từng nhóm Pod cũ bằng Pod mới. Autoscaling làm thay đổi desired replicas trong khi quá trình thay thế đang diễn ra.

Cần chuẩn bị:

- maxSurge và maxUnavailable phù hợp với capacity.
- minReplicas đủ để giữ công suất tối thiểu.
- Node headroom hoặc khả năng scale-up đủ nhanh.
- Readiness và startup time được đo thực tế.
- Scale-down stabilization để tránh giảm capacity đột ngột.
- Database connection budget cho cả Pod cũ và mới cùng tồn tại.

### 10.2. Canary deployment

Canary chỉ đưa một phần traffic đến phiên bản mới. Nếu autoscaling dựa trên metric tổng của cả service, tải canary có thể bị hòa lẫn với tải phiên bản cũ.

Cần chuẩn bị:

- Metric phân tách theo version, revision hoặc backend pool.
- Min replica của canary đủ để phục vụ tỷ lệ traffic thử nghiệm.
- Scale policy không scale canary về 0 khi cần giữ khả năng đánh giá.
- Đo error rate, latency và business metric riêng.
- Kiểm tra tỷ lệ traffic thực tế, đặc biệt khi dùng sticky session hoặc kết nối dài.
- Capacity dự phòng khi canary được tăng dần lên tỷ lệ cao hơn.

Nếu canary nhận 5% traffic nhưng chỉ có một Pod, một lỗi cục bộ có thể ảnh hưởng toàn bộ traffic canary. Cần đặt số replica tối thiểu dựa trên mức độ quan trọng và khả năng chịu lỗi, không chỉ dựa vào tỷ lệ traffic nhỏ.

### 10.3. Blue-green deployment

Blue-green duy trì hai môi trường hoặc hai nhóm workload. Trong thời gian overlap, capacity có thể gần gấp đôi nếu green được tạo đầy đủ trong khi blue vẫn hoạt động.

Cần chuẩn bị:

- Ngân sách compute, memory, IP, load balancer và database connection cho cả hai màu.
- Chính sách autoscaling riêng hoặc có phối hợp cho blue và green.
- Metric theo từng màu để không trộn tải và lỗi.
- Quy tắc giữ blue đủ lâu để có thể failback.
- Xác minh capacity green trước khi chuyển traffic.
- Kế hoạch scale-down blue sau khi thời gian xác minh hoàn tất.

Không nên giảm blue ngay sau khi traffic chuyển sang green nếu cần thời gian quan sát hoặc có khả năng failback. Ngược lại, giữ cả hai môi trường quá lâu có thể gây chi phí cao và tiêu thụ quota.

| Chiến lược | Tác động capacity của autoscaling | Kiểm soát quan trọng |
|---|---|---|
| Rolling | Surge thay đổi cùng desired replicas | Tính peak Pod và node capacity |
| Canary | Tải và metric của canary chỉ là một phần traffic | Tách metric, min replica và policy riêng |
| Blue-green | Hai phiên bản có thể cùng cần full capacity | Dự trù overlap và thời điểm scale-down màu cũ |

## 11. Giới hạn của dependency khi autoscaling tăng replica

Tăng số Pod không đảm bảo hệ thống xử lý được nhiều request hơn. Mỗi Pod có thể tạo thêm connection đến database, broker, cache hoặc API ngoài. Nếu dependency có giới hạn cố định, autoscaling có thể đẩy hệ thống vào tình trạng quá tải.

Ví dụ, một database cho phép tối đa 500 connection. Mỗi Pod mở pool tối đa 40 connection. Khi HPA tăng từ 8 lên 16 Pod, tổng connection tiềm năng tăng từ 320 lên 640, vượt giới hạn database.

Cần kiểm tra:

- Tổng connection pool tối đa theo số replica max.
- Rate limit và quota của API bên ngoài.
- Throughput và partition của message broker.
- Cache connection, memory và eviction behavior.
- Database CPU, IOPS, lock contention và query throughput.
- Network bandwidth, NAT port và load balancer capacity.
- Chi phí theo request hoặc theo instance của dịch vụ phụ thuộc.

Một công thức ước lượng connection tối đa:

\[
C_{max} = N_{replicas,max} \times C_{pool,pod}
\]

Công thức này chưa tính connection của job, migration, monitoring và các service khác. Cần cộng thêm headroom và kiểm chứng bằng load test.

Autoscaling cần có upper bound dựa trên khả năng của dependency. Nếu không, HPA có thể khuếch đại sự cố: tải tăng làm tăng Pod, Pod mới mở thêm connection, database chậm hơn, request retry tăng và tải lại tăng.

## 12. Ví dụ cấu hình Kubernetes cho rollout có HPA

Ví dụ dưới đây minh họa Deployment có rolling update và HPA. Các giá trị chỉ là điểm bắt đầu để thảo luận; cần hiệu chỉnh bằng load test và capacity của cluster.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example/checkout-api:3.8.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
      terminationGracePeriodSeconds: 45
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 4
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
~~~

Các điểm cần chú ý:

- Deployment khai báo maxSurge và maxUnavailable để điều khiển tốc độ thay Pod.
- CPU request được khai báo để scheduler và HPA có cơ sở tính toán.
- HPA giữ tối thiểu 4 Pod và giới hạn tối đa 20 Pod.
- Scale-down có stabilization window để giảm phản ứng quá nhanh khi metric hạ tạm thời.
- Startup/readiness probe giúp phân biệt ứng dụng đang khởi động với ứng dụng có thể nhận traffic.
- Cần xác minh tổng capacity node đủ cho tối đa 20 Pod cộng surge và workload khác.

Trong Kubernetes, terminationGracePeriodSeconds thuộc Pod spec, không phải container spec. Khi triển khai thật, cần kiểm tra schema YAML theo API version và cấu hình graceful shutdown trong ứng dụng.

## 13. Quy trình lập kế hoạch capacity trước rollout

Một quy trình thực tế có thể gồm:

1. **Xác định baseline:** số replica hiện tại, CPU/memory usage, request rate, latency và dependency usage.
2. **Xác định dải autoscaling:** min/max replica, metric, stabilization window và behavior.
3. **Ước lượng đỉnh rollout:** desired replicas tối đa trong cửa sổ triển khai cộng surge.
4. **Tính resource request:** CPU/memory tổng cho workload và phần overhead của hệ thống.
5. **Kiểm tra node capacity:** node hiện tại, quota, instance type, zone và tốc độ scale-up.
6. **Kiểm tra dependency budget:** database connections, broker throughput, API quota và network.
7. **Chọn rollout strategy:** rolling, canary hoặc blue-green dựa trên availability và capacity.
8. **Đặt release gates:** điều kiện readiness, metric theo version, thời gian quan sát và ngưỡng dừng.
9. **Kiểm tra scale-down:** graceful shutdown, drain, PDB, lease và checkpoint.
10. **Theo dõi và điều chỉnh:** quan sát HPA decision, Pending Pod, node scale event, rollout status và SLI.

Một bảng capacity plan nên lưu cả số liệu hiện tại và kịch bản xấu nhất hợp lý:

| Thông số | Giá trị ví dụ | Cần xác minh |
|---|---:|---|
| Desired replicas hiện tại | 8 | Số Pod thực sự Ready |
| HPA maxReplicas | 20 | Quota và dependency có chịu được không |
| maxSurge | 25% | Peak Pod count trong rollout |
| CPU request mỗi Pod | 500m | Được xác nhận qua load test |
| Memory request mỗi Pod | 512Mi | Không gây Pending hoặc OOM |
| Node headroom | 4 vCPU, 8 GiB | Có thể schedule Pod surge |
| Database pool mỗi Pod | 15 | Tổng connection dưới giới hạn |
| Node provisioning time | 3–5 phút | Release timeout có tính đến thời gian này |

Số liệu minh họa cần thay bằng số liệu đo của dịch vụ. Không nên xem HPA maxReplicas là capacity có thể đạt được nếu quota hoặc cluster không đủ tài nguyên.

## 14. Điều kiện dừng rollout khi autoscaling bất thường

Rollout nên tạm dừng hoặc dừng hẳn khi autoscaling tạo ra tình trạng không thể kiểm soát hoặc làm giảm độ tin cậy của dịch vụ.

Các dấu hiệu cần quan sát:

- Pod Pending kéo dài do thiếu CPU, memory, quota hoặc node không phù hợp.
- HPA liên tục tăng/giảm replica trong thời gian ngắn.
- Số Pod Ready giảm dưới ngưỡng an toàn.
- Node scale-up không thành công hoặc chạm max node.
- Database connection, queue lag hoặc API quota vượt ngưỡng.
- Phiên bản mới có CPU/memory usage khác biệt đáng kể so với baseline.
- Canary error rate hoặc latency xấu hơn phiên bản cũ.
- Scale-down evict Pod khi còn request/job đang chạy.
- Rollout không tiến triển dù desired replicas đã tăng.

Một flow quyết định:

~~~mermaid
flowchart TD
    A["Bắt đầu rollout"] --> B["Theo dõi rollout và autoscaling"]
    B --> C{"Capacity đủ và Pod mới Ready?"}
    C -->|Có| D["Kiểm tra metric theo version"]
    D --> E{"SLI và dependency trong ngưỡng?"}
    E -->|Có| F["Tiếp tục rollout"]
    E -->|Không| G["Dừng tăng traffic và điều tra"]
    C -->|Không| H["Kiểm tra HPA, Pending Pod, node và quota"]
    H --> I{"Có thể bổ sung capacity an toàn?"}
    I -->|Có| J["Scale node hoặc điều chỉnh rollout"]
    J --> B
    I -->|Không| K["Pause rollout hoặc giảm surge"]
    K --> L["Giữ phiên bản ổn định và đánh giá lại"]
    G --> L
~~~

Không nên chỉ tăng maxReplicas để xử lý mọi tình huống. Nếu dependency đã quá tải, tăng Pod có thể làm sự cố nặng hơn. Nếu node quota đã hết, HPA tăng desired replicas chỉ tạo thêm Pod Pending. Hành động cần dựa trên nguyên nhân cụ thể.

## 15. Quan sát autoscaling và rollout bằng cùng một timeline

Để điều tra, cần tương quan sự kiện autoscaling với release event. Nếu dashboard chỉ hiển thị số replica hiện tại, đội ngũ khó biết sự thay đổi đến từ HPA, Deployment controller hay Cluster Autoscaler.

Nên ghi nhận các tín hiệu:

| Nhóm | Tín hiệu | Câu hỏi |
|---|---|---|
| HPA | Desired/current replicas, metric value, scaling event | Vì sao HPA tăng hoặc giảm Pod? |
| Deployment | Desired replicas, updated/available replicas, rollout revision | Rollout đang tiến đến đâu? |
| Pod | Pending, Starting, Ready, NotReady, Restart, OOMKilled | Pod mới có thực sự trở thành capacity? |
| Cluster | Node count, allocatable CPU/memory, unschedulable Pod | Có đủ node để đặt Pod không? |
| Cloud | VM provisioning time, quota, capacity error | Hạ tầng có scale kịp không? |
| Traffic | Request rate, error rate, latency theo version | Phiên bản mới xử lý traffic thế nào? |
| Dependency | DB connection, queue lag, API quota, cache saturation | Autoscaling có làm quá tải dependency? |
| Shutdown | Drain duration, termination timeout, in-flight work | Scale-down có làm mất công việc? |

Các event cần có timestamp và release ID hoặc revision để ghép trên cùng timeline. Điều này giúp trả lời liệu lỗi bắt đầu sau khi image mới chạy, sau khi HPA tăng replica, sau khi node scale-up hoặc sau khi scale-down loại bỏ instance.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ tính capacity theo desired replicas ban đầu | Không đủ chỗ cho HPA scale-up và surge | Tính peak replicas trong cửa sổ rollout |
| Cho rằng HPA tự tạo node | Pod Pending khi cluster hết capacity | Phối hợp HPA với Cluster Autoscaler và cloud quota |
| Đặt CPU request quá thấp | HPA scale quá mạnh hoặc metric sai lệch | Hiệu chỉnh request bằng load test |
| Đặt minReplicas quá thấp | Capacity tối thiểu không đủ trong rollout | Chọn min dựa trên availability và warm capacity |
| Để scale-down quá nhanh | Pod bị loại khi đang phục vụ hoặc rollout chưa ổn định | Stabilization window và graceful shutdown |
| Dùng metric tổng cho canary | Lỗi canary bị hòa vào metric phiên bản cũ | Phân tách metric theo revision/backend |
| Tăng maxReplicas khi database đã quá tải | Tăng connection và làm dependency suy giảm thêm | Giới hạn theo dependency budget |
| Bỏ qua thời gian node provisioning | Rollout timeout dù HPA quyết định đúng | Đo provisioning time và giữ node headroom |
| Dùng PDB thay cho maxUnavailable | Hiểu sai phạm vi bảo vệ của PDB | Cấu hình rollout strategy riêng |
| Chạy VPA và rollout lớn đồng thời | Request thay đổi gây scheduling/scale dao động | Tách giai đoạn hoặc diễn tập tương tác |
| Scale down blue quá sớm | Mất khả năng failback nhanh | Giữ môi trường cũ qua cửa sổ xác minh |
| Không quan sát scale event | Khó xác định controller gây thay đổi | Correlate HPA, Deployment, node và release events |

## 17. Checklist trước khi rollout có autoscaling

### Workload và metric

- [ ] CPU/memory request phản ánh nhu cầu thực tế.
- [ ] HPA minReplicas và maxReplicas được xác định.
- [ ] Metric phù hợp với workload và có thể quan sát theo version.
- [ ] Scale-up/scale-down behavior có stabilization và giới hạn phù hợp.
- [ ] Startup và readiness probe phản ánh đúng khả năng nhận traffic.

### Capacity và hạ tầng

- [ ] Đã tính peak replicas gồm desired max và rollout surge.
- [ ] Node headroom hoặc khả năng scale-up đủ cho peak capacity.
- [ ] Cloud quota và node group max không chặn scale-up.
- [ ] Instance type và topology phù hợp với resource request.
- [ ] Thời gian node provisioning được tính vào rollout timeout.

### Dependency và dữ liệu

- [ ] Database connection budget đủ cho max replicas cộng phiên bản overlap.
- [ ] Broker, cache và API ngoài có quota/throughput phù hợp.
- [ ] Queue backlog và retry không tăng bất thường khi rollout.
- [ ] Worker có checkpoint, ACK/requeue và graceful shutdown.
- [ ] Có cơ chế tránh scale-out khuếch đại quá tải dependency.

### Rollout và phục hồi

- [ ] maxSurge/maxUnavailable phù hợp với availability và capacity.
- [ ] Canary có metric và min replica riêng.
- [ ] Blue-green có capacity cho hai phiên bản trong thời gian overlap.
- [ ] PDB được cấu hình cho node drain; rollout strategy được cấu hình riêng.
- [ ] Có điều kiện pause/stop khi Pod Pending hoặc dependency quá tải.
- [ ] Có phương án rollback và xác minh traffic sau phục hồi.

### Quan sát

- [ ] Dashboard hiển thị HPA decision, Pod status và node scale event.
- [ ] Metric được phân tách theo release/revision.
- [ ] Có cảnh báo khi HPA chạm maxReplicas hoặc node group chạm giới hạn.
- [ ] Theo dõi termination, drain duration và forced kill.
- [ ] Release ID liên kết được với sự kiện autoscaling trong cùng timeline.

## 18. Kết luận

Autoscaling giúp workload thích ứng với tải, còn rollout thay thế phiên bản đang chạy. Khi hai hoạt động diễn ra đồng thời, desired replicas, surge capacity, node provisioning, readiness và scale-down có thể ảnh hưởng lẫn nhau. Một rollout an toàn cần tính capacity ở đỉnh, khai báo request phù hợp, phối hợp HPA với Cluster Autoscaler, giới hạn scale dao động và bảo vệ công việc đang xử lý khi Pod bị loại bỏ.

Điều quan trọng là đánh giá capacity ở toàn bộ chuỗi từ Pod đến node và dependency. Tăng số replica chỉ có ích khi cluster có thể schedule chúng và database, broker, cache cùng các dịch vụ phụ thuộc vẫn chịu được tải. Khi metric được phân tách theo phiên bản, release event được tương quan với scaling event và có điều kiện pause rõ ràng, đội ngũ có thể thay phiên bản trong lúc tải biến động mà vẫn kiểm soát được độ tin cậy và chi phí.
