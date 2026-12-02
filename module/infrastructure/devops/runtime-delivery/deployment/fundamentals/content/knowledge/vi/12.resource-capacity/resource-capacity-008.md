# Chi phí tạm thời khi chạy song song nhiều phiên bản

Trong quá trình phát hành, phiên bản mới thường được khởi chạy trước khi phiên bản cũ dừng hoàn toàn. Cách làm này giúp kiểm tra bản mới, chuyển traffic từng bước và giữ đường quay lại khi có lỗi. Đổi lại, trong một khoảng thời gian, hệ thống phải vận hành nhiều phiên bản cùng lúc. Các instance bổ sung, tài nguyên dự phòng, cache khởi tạo, kết nối database, log, metric và hạ tầng mạng đều có thể làm tăng chi phí.

Chi phí này là một phần có chủ đích của chiến lược triển khai an toàn. Blue-green có thể cần duy trì hai nhóm workload gần như đầy đủ; canary cần một nhóm instance mới và năng lực để chạy song song với nhóm ổn định; rolling update thường chỉ cần một lượng tài nguyên tăng thêm theo giới hạn surge. Nếu không tính trước, rollout có thể bị thiếu quota, Pod không được lập lịch, autoscaler phải mở rộng đột ngột hoặc hóa đơn cloud tăng vượt dự kiến.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào cách ước lượng và kiểm soát chi phí tạm thời khi nhiều phiên bản chạy song song. Mục tiêu là giữ đủ capacity cho rollout, kiểm soát ảnh hưởng đến dependency và đặt giới hạn ngân sách phù hợp, đồng thời không làm giảm khả năng phục hồi của bản phát hành.

## 1. Vì sao chạy song song làm tăng chi phí?

Khi một phiên bản mới được triển khai, phiên bản cũ thường vẫn phải phục vụ traffic cho đến khi bản mới đạt readiness, vượt qua các kiểm tra và được chuyển đủ lưu lượng. Trong giai đoạn overlap này, cả hai phiên bản cùng tiêu thụ tài nguyên.

Các nguồn chi phí phát sinh có thể gồm:

| Nguồn | Vì sao tăng trong giai đoạn chạy song song |
|---|---|
| CPU và memory | Instance mới được tạo trong khi instance cũ vẫn còn hoạt động |
| Node/VM/container capacity | Cụm cần thêm node hoặc máy ảo để chứa workload surge |
| Storage | Image layer, volume tạm, snapshot, log và dữ liệu cache có thể tăng |
| Network | Image pull, đồng bộ dữ liệu, replication, health check và traffic giữa các phiên bản |
| Load balancer/gateway | Có thêm backend, listener, rule hoặc request được xử lý |
| Database | Hai phiên bản cùng mở connection pool; migration hoặc backfill làm tăng I/O |
| Cache | Bản mới cần warm cache hoặc dùng namespace/cache key riêng |
| Message broker | Consumer cũ và mới có thể cùng chạy, tạo thêm connection và xử lý message |
| Observability | Log, metric, trace và event tăng do có thêm instance và rollout telemetry |
| License và dịch vụ tính phí theo instance | Số instance, core hoặc agent được tính phí có thể tăng tạm thời |

Không phải tất cả khoản mục đều tăng gấp đôi. Một blue-green deployment có thể chỉ nhân đôi compute của ứng dụng trong khi dùng chung database và load balancer; một môi trường blue-green tách biệt hoàn toàn có thể nhân đôi nhiều thành phần hạ tầng hơn. Cần mô hình hóa kiến trúc thực tế thay vì lấy một hệ số cố định cho mọi lần phát hành.

### 1.1. Chi phí tăng thêm khác với tổng chi phí

Khi lập dự toán, cần tách:

- **Chi phí nền (baseline):** tài nguyên vốn đã cần để phục vụ traffic hiện tại.
- **Chi phí rollout:** tài nguyên bổ sung để chạy phiên bản mới, giữ phiên bản cũ và thực hiện kiểm tra.
- **Chi phí phục hồi dự phòng:** capacity cần giữ để có thể rollback hoặc xử lý sự cố trong cửa sổ phát hành.
- **Chi phí sau rollout:** tài nguyên còn tồn tại do autoscaling, replica chưa thu hẹp, log/trace hoặc dữ liệu tạm chưa được dọn.

Ví dụ, dịch vụ đang cần 10 Pod để phục vụ tải bình thường. Nếu blue-green tạo thêm 10 Pod cho phiên bản mới, tổng số Pod trong thời gian overlap có thể là 20. Chi phí tăng thêm của ứng dụng gần bằng một pool 10 Pod, nhưng tổng chi phí hệ thống còn phụ thuộc database, network, node và dịch vụ dùng chung.

### 1.2. Phân biệt tài nguyên yêu cầu, sử dụng và tính phí

Ba đại lượng này không giống nhau:

- **Resource request:** lượng tài nguyên khai báo để scheduler hoặc nền tảng dùng khi lập lịch và bảo đảm capacity.
- **Resource usage:** lượng CPU, memory, I/O hoặc network workload thực tế tiêu thụ.
- **Billable capacity:** đơn vị nhà cung cấp tính tiền, ví dụ node-hour, VM-hour, vCPU-hour, GB-month, request hoặc egress.

Một Pod có request CPU thấp nhưng usage tăng cao vẫn có thể làm node quá tải hoặc bị throttling. Ngược lại, request quá cao có thể buộc cụm mở thêm node dù workload thực tế chưa sử dụng hết. Dự toán cần xem cả request/limit, usage đo được và cách nền tảng tính phí.

## 2. Chi phí theo chiến lược rollout

Các chiến lược rollout tạo ra mức overlap khác nhau. Độ lớn thực tế còn phụ thuộc cách tách workload, số replica, tài nguyên mỗi phiên bản, thời gian giữ bản cũ và cách phân phối traffic.

### 2.1. Rolling update

Rolling update thay instance cũ bằng instance mới theo từng nhóm. Trong thời gian cập nhật, một số instance cũ và mới cùng chạy. Tham số surge quyết định số instance bổ sung tối đa vượt trên số replica mong muốn; tham số unavailable quyết định số instance tối đa có thể tạm thời không sẵn sàng.

Ví dụ, một Deployment có 20 replica, maxSurge 25% và maxUnavailable 0. Nền tảng có thể tạo thêm tối đa 5 Pod trong quá trình cập nhật, nên số Pod có thể đạt khoảng 25 ở đỉnh rollout. Đây là phần tăng thêm 25% so với số Pod mong muốn, không phải hai pool đầy đủ.

Ưu điểm về chi phí:

- Overlap thường nhỏ hơn blue-green.
- Có thể thay thế dần và thu hồi instance cũ khi bản mới sẵn sàng.
- Có thể giới hạn surge để kiểm soát capacity.

Điểm cần lưu ý:

- Nếu đặt maxSurge quá thấp, rollout kéo dài và thời gian overlap có thể tăng.
- Nếu đặt maxSurge quá cao, cụm cần thêm capacity trong thời gian ngắn.
- Nếu maxUnavailable lớn, năng lực phục vụ có thể giảm khi instance cũ bị loại trước khi bản mới sẵn sàng.
- Hai phiên bản cùng tồn tại nên phải tương thích với API, schema và message trong giai đoạn chuyển tiếp.

### 2.2. Blue-green

Blue-green chuẩn bị một nhóm workload mới bên cạnh nhóm hiện tại. Sau khi nhóm mới đạt yêu cầu, traffic được chuyển từ blue sang green. Nhóm cũ thường được giữ lại trong một khoảng thời gian để phục hồi nhanh nếu cần.

Nếu mỗi nhóm cần 20 Pod, thời gian overlap có thể có 40 Pod. Với môi trường tách biệt hoàn toàn, còn có thể phát sinh thêm node, load balancer, network, cache và dịch vụ phụ trợ. Chi phí tăng cao hơn rolling update, nhưng đổi lại có thể chuyển traffic nhanh và giữ một môi trường trước đó để quay lại.

Thời gian giữ blue sau cutover là một biến chi phí quan trọng. Giữ quá lâu làm tăng node-hour và chi phí vận hành; xóa ngay có thể làm mất đường rollback nhanh. Cần định nghĩa thời gian retention theo rủi ro, SLO, khả năng phục hồi và mức độ tương thích dữ liệu.

### 2.3. Canary

Canary đưa một phần nhỏ workload hoặc traffic đến phiên bản mới trước khi mở rộng. Nếu chỉ xét tỷ lệ traffic, có thể tưởng rằng canary 5% chỉ cần 5% tài nguyên. Điều này thường không đúng.

Phiên bản mới vẫn cần số instance tối thiểu để:

- Khởi động và đạt readiness.
- Phục vụ các request được định tuyến.
- Có đủ capacity khi traffic tăng đột ngột hoặc phân bố không đều.
- Chạy warm-up, health check và smoke test.
- Không bị quá tải khi một instance lỗi.

Vì vậy, một canary nhận 5% traffic vẫn có thể cần 1–3 replica hoặc một pool nhỏ có capacity lớn hơn 5% tùy kích thước request, tài nguyên mỗi request và chính sách HA.

Canary thường tiết kiệm hơn blue-green toàn phần, nhưng có thể kéo dài thời gian overlap do phải quan sát nhiều giai đoạn. Nếu mỗi giai đoạn giữ nguyên pool mới trong nhiều giờ, tổng chi phí tích lũy có thể đáng kể.

### 2.4. Recreate

Recreate dừng workload cũ trước khi tạo workload mới. Cách này giảm thời gian hai phiên bản cùng chạy và có thể tiết kiệm capacity, nhưng thường tạo downtime hoặc giảm khả năng phục vụ trong lúc chuyển đổi. Nếu yêu cầu sẵn sàng cao, khoản tiết kiệm compute có thể không bù được chi phí gián đoạn nghiệp vụ.

Recreate chỉ phù hợp khi downtime được chấp nhận, có cửa sổ bảo trì hoặc workload không cần phục vụ liên tục. Cần kiểm tra dữ liệu, queue, kết nối đang mở và thời gian khởi động trước khi chọn chiến lược này.

### 2.5. So sánh nhanh

| Chiến lược | Mức overlap điển hình | Chi phí tạm thời | Đặc điểm |
|---|---|---|---|
| Rolling update | Một phần replica cũ/mới | Thấp đến trung bình | Có thể giới hạn surge; cần tương thích khi chạy hỗn hợp |
| Blue-green | Hai pool gần đầy đủ | Cao | Chuyển traffic nhanh; giữ đường rollback |
| Canary | Pool mới nhỏ cùng pool ổn định | Thấp đến trung bình, tùy thời gian | Giới hạn phạm vi traffic; cần quan sát nhiều bước |
| Recreate | Ít hoặc không overlap | Thấp hơn về compute | Có thể downtime hoặc giảm capacity |

Đây là so sánh định tính. Chi phí thực tế phụ thuộc số replica, kích thước instance, thời gian rollout, topology, dependency và mô hình tính phí.

## 3. Ước lượng capacity đỉnh trong thời gian overlap

Trước rollout, cần xác định số workload cũ, workload mới và tài nguyên mỗi replica. Một ước lượng cơ bản:

\[
C_{peak} = C_{old} + C_{new} + C_{rollout}
\]

Trong đó:

- \(C_{old}\): capacity của phiên bản cũ còn phải chạy.
- \(C_{new}\): capacity của phiên bản mới.
- \(C_{rollout}\): tài nguyên phụ trợ tăng thêm do warm-up, job, sidecar, migration, telemetry hoặc tác vụ chuyển đổi.

Đối với từng loại tài nguyên, tính riêng CPU, memory, storage, network và các giới hạn dependency. Không nên gộp mọi thứ thành một con số CPU duy nhất.

### 3.1. Tính theo replica và resource request

Nếu mỗi replica có request CPU là \(r_{cpu}\), request memory là \(r_{mem}\), số replica cũ là \(N_{old}\), số replica mới là \(N_{new}\), thì:

\[
CPU_{peak} = N_{old} \times r_{cpu,old} + N_{new} \times r_{cpu,new}
\]

\[
Memory_{peak} = N_{old} \times r_{mem,old} + N_{new} \times r_{mem,new}
\]

Ví dụ:

- Phiên bản cũ: 10 replica, mỗi replica request 0,5 vCPU và 1 GiB memory.
- Phiên bản mới: 10 replica, mỗi replica request 0,7 vCPU và 1,2 GiB memory.

Trong thời gian blue-green overlap:

\[
CPU_{peak} = 10 \times 0.5 + 10 \times 0.7 = 12\ vCPU
\]

\[
Memory_{peak} = 10 \times 1 + 10 \times 1.2 = 22\ GiB
\]

Capacity nền của phiên bản cũ là 5 vCPU và 10 GiB. Phần request bổ sung do phiên bản mới là 7 vCPU và 12 GiB, chưa tính hệ điều hành, daemon, sidecar hoặc workload khác trên node.

### 3.2. Tính rolling surge

Với rolling update, nếu số replica mong muốn là \(N\) và maxSurge là tỷ lệ \(s\), số Pod tối đa có thể cần trong giai đoạn rollout được ước lượng:

\[
N_{peak} \approx N + \lceil N \times s \rceil
\]

Ví dụ, 20 replica và maxSurge 25%:

\[
N_{peak} \approx 20 + \lceil 20 \times 0.25 \rceil = 25
\]

Đây là ước lượng theo Pod, chưa phản ánh khác biệt tài nguyên giữa phiên bản cũ và mới hoặc các Pod đang terminating. Cần tính thêm thời gian termination grace period, volume attach/detach, PodDisruptionBudget và điều kiện scheduler.

### 3.3. Canary không tỷ lệ thuận với traffic weight

Nếu phiên bản mới nhận tỷ lệ traffic \(p\), không thể mặc định số replica mới bằng \(p \times N\). Số replica tối thiểu cần dựa trên:

- Throughput mục tiêu mà mỗi replica xử lý an toàn.
- Mức CPU/memory của request đại diện.
- Số replica tối thiểu để chịu lỗi.
- Warm-up và cache requirement.
- Mức phân bố traffic và session affinity.
- Hệ số dự phòng khi một replica không sẵn sàng.

Ví dụ, nếu canary nhận 5% traffic nhưng cần ít nhất hai replica để tránh một điểm lỗi duy nhất, số replica mới vẫn là hai dù traffic weight nhỏ.

### 3.4. Capacity phải tính theo toàn cụm

Workload mới không chỉ cần tài nguyên của chính nó. Nó cạnh tranh với:

- Các service khác trên cùng node.
- System daemon, network plugin, logging agent và monitoring agent.
- Sidecar hoặc proxy.
- Job migration, backup hoặc batch chạy cùng thời điểm.
- Các workload có priority hoặc quota riêng.

Do đó, cần kiểm tra capacity còn lại ở từng node/zone, không chỉ tổng capacity lý thuyết của cluster. Nếu node còn CPU nhưng không đủ memory hoặc không thỏa affinity, Pod vẫn có thể ở trạng thái Pending.

## 4. Tính chi phí tạm thời

Chi phí rollout có thể được ước lượng bằng cách tính lượng tài nguyên bổ sung nhân với thời gian sử dụng và đơn giá. Với mỗi loại tài nguyên \(i\):

\[
Cost_{extra} = \sum_i Quantity_{extra,i} \times Duration_i \times UnitPrice_i
\]

Ví dụ các đơn vị:

- vCPU-hour hoặc VM-hour.
- GiB-hour cho memory nếu nhà cung cấp tính riêng.
- GB-month hoặc GB-hour cho storage.
- GB egress hoặc số request.
- Load balancer-hour, rule-hour hoặc connection-hour.
- License theo core, node hoặc instance-hour.

Nhiều nhà cung cấp cloud tính tiền theo node/VM hoặc gói dịch vụ thay vì tính riêng Pod. Trong trường hợp đó, cần quy đổi workload bổ sung thành số node/VM cần mở rộng và thời gian node tồn tại.

### 4.1. Công thức dự toán theo node

Nếu rollout cần thêm \(K\) node, mỗi node có đơn giá \(P\) mỗi giờ và tồn tại trong \(T\) giờ:

\[
Cost_{nodes} = K \times P \times T
\]

Ví dụ, cần thêm hai node với giá giả định 0,40 USD/node-giờ trong 3 giờ:

\[
Cost_{nodes} = 2 \times 0.40 \times 3 = 2.40\ USD
\]

Đây chỉ là ví dụ tính toán, chưa gồm storage, network, load balancer, observability, license, thuế hoặc phí của dependency.

### 4.2. Tính thời gian overlap

Thời gian overlap không chỉ là thời gian pipeline chạy lệnh deploy. Nó có thể bao gồm:

1. Thời gian kéo image và khởi động workload mới.
2. Thời gian warm-up cache hoặc đồng bộ dữ liệu.
3. Thời gian smoke test và kiểm tra sức khỏe.
4. Các cửa sổ quan sát canary.
5. Thời gian chuyển traffic và drain kết nối cũ.
6. Thời gian giữ phiên bản cũ để có thể rollback.
7. Thời gian dọn tài nguyên và scale node về mức nền.

Nếu canary kéo dài 45 phút nhưng phiên bản cũ được giữ thêm 2 giờ để theo dõi, phần chi phí overlap phải tính đủ 2 giờ 45 phút hoặc thời gian thực tế mà cả hai pool cùng tồn tại.

### 4.3. Chi phí trực tiếp và chi phí gián tiếp

Chi phí trực tiếp có thể nhìn thấy trên hóa đơn: compute, storage, load balancer, egress, license và dịch vụ managed. Chi phí gián tiếp gồm thời gian kỹ sư vận hành, độ phức tạp giám sát, rủi ro cạnh tranh tài nguyên với workload khác và chi phí cơ hội khi capacity dự phòng không thể dùng cho tác vụ khác.

Một rollout có thể không làm hóa đơn tăng nhiều nếu cụm đã có capacity dư, nhưng vẫn có chi phí cơ hội vì tài nguyên đó bị chiếm trong cửa sổ phát hành. Ngược lại, một surge ngắn có thể kích hoạt autoscaler mở node mới và phát sinh phí tối thiểu theo thời gian hoặc cam kết của nhà cung cấp.

## 5. Dependency có thể trở thành nút thắt trước compute

Hai phiên bản chạy song song có thể làm tăng tải lên các hệ thống dùng chung ngay cả khi số Pod không tăng nhiều.

### 5.1. Database connection pool

Nếu mỗi replica mở tối đa \(M\) kết nối và có \(N\) replica, số kết nối tiềm năng là:

\[
Connections_{max} = N \times M
\]

Khi hai phiên bản cùng chạy:

\[
Connections_{overlap} = N_{old}M_{old} + N_{new}M_{new}
\]

Ví dụ, 10 replica cũ và 10 replica mới, mỗi replica có pool tối đa 20 kết nối, có thể tạo nhu cầu tối đa 400 kết nối. Database có thể không đủ giới hạn hoặc bị tăng memory/CPU do nhiều session. Cần tính cả migration, admin connection, job và các service khác dùng chung database.

### 5.2. Cache warm-up và cache fragmentation

Phiên bản mới có thể bắt đầu với cache rỗng. Trong giai đoạn warm-up, nó tạo thêm truy vấn đến database hoặc dependency. Nếu cache key hoặc schema thay đổi, hai phiên bản có thể không dùng chung cache hiệu quả, làm tăng memory và cache miss.

Biện pháp kiểm soát:

- Warm cache theo tốc độ giới hạn.
- Tránh đồng thời xóa toàn bộ cache khi rollout.
- Theo dõi hit ratio, eviction và backend query rate.
- Đánh giá cache key compatibility giữa hai phiên bản.
- Đặt giới hạn cho job prefetch hoặc cache rebuild.

### 5.3. Message consumer và background job

Hai phiên bản cùng chạy có thể cùng consume message hoặc cùng thực hiện cron/background job. Nếu không có consumer group, distributed lock hoặc cơ chế leader election phù hợp, hệ thống có thể xử lý trùng công việc.

Cần xác định:

- Consumer cũ và mới có cùng đọc một queue không?
- Có thể chạy song song mà không xử lý trùng không?
- Message schema có tương thích ngược không?
- Cron job có được chạy ở cả hai phiên bản không?
- Có idempotency key, deduplication hoặc lease để tránh thực hiện trùng không?

Một chiến lược rollout an toàn có thể chỉ cho một phiên bản thực hiện scheduler job, trong khi cả hai phiên bản vẫn phục vụ request. Việc phân quyền này cần được thể hiện trong cấu hình hoặc cơ chế điều phối, không dựa vào giả định ngầm.

### 5.4. Network và downstream API

Phiên bản mới có thể tạo thêm request do retry, warm-up, đồng bộ hoặc thay đổi thuật toán. Điều này làm tăng egress, quota sử dụng API ngoài và áp lực lên hệ thống phụ thuộc. Cần theo dõi request rate, retry rate, timeout, rate-limit response và chi phí tính theo request.

## 6. Capacity headroom và quota

Capacity headroom là phần năng lực còn dư sau khi phục vụ tải hiện tại và các workload đã lên kế hoạch. Phần này cần đủ để chứa workload mới trong giai đoạn overlap mà không làm hệ thống vượt ngưỡng.

### 6.1. Xác định headroom theo từng tài nguyên

Không nên chỉ tính tổng CPU. Cần kiểm tra:

- CPU allocatable và mức usage.
- Memory allocatable và working set.
- Ephemeral storage và disk I/O.
- Network bandwidth, conntrack và số kết nối.
- IP address/pod CIDR capacity.
- GPU hoặc accelerator nếu workload cần.
- Persistent volume và quota storage.
- Database connections, IOPS và transaction throughput.
- API quota, load balancer target limit và cloud service quota.

Một cụm có thể còn CPU nhưng hết IP Pod, hết quota load balancer hoặc không còn node phù hợp với zone/affinity. Preflight cần kiểm tra các giới hạn này trước khi bắt đầu.

### 6.2. Dự phòng cho biến động và lỗi

Không nên sử dụng toàn bộ headroom danh nghĩa cho rollout. Cần giữ một phần capacity cho tải tăng đột biến, node lỗi, autoscaling delay và workload hệ thống. Mức dự phòng phụ thuộc SLO và đặc tính tải; không có tỷ lệ phần trăm chung phù hợp cho mọi cụm.

Đánh giá:

- Năng lực sau khi mất một node hoặc một zone có còn đủ không?
- Autoscaler cần bao lâu để thêm node?
- Cloud quota có cho phép thêm node trong thời điểm đó không?
- Có thể pre-scale trước rollout để tránh chờ cấp phát không?
- Các workload quan trọng có priority và disruption budget phù hợp không?

### 6.3. Pre-scale và scale sau rollout

Pre-scale tăng capacity trước khi rollout để workload mới được lập lịch ngay. Điều này giảm thời gian Pod Pending và rủi ro rollout kéo dài. Sau khi phiên bản cũ được drain và xóa, có thể scale node pool về mức nền.

Pre-scale làm chi phí node phát sinh sớm hơn; scale down quá sớm có thể làm Pod bị dồn hoặc tạo thêm lần scale-up. Cần phối hợp thời gian khởi động node, image pull, rollout và cooldown của autoscaler.

### 6.4. Quota và giới hạn nhà cung cấp

Quota có thể áp dụng cho số VM, vCPU, địa chỉ IP, load balancer, volume, public IP hoặc API request. Một rollout cần capacity về lý thuyết nhưng vẫn thất bại nếu quota không đủ.

Trước phát hành quan trọng:

- Kiểm tra quota hiện tại và phần đang sử dụng.
- Ước lượng surge tối đa và capacity cho rollback.
- Yêu cầu tăng quota trước nếu cần.
- Xác minh giới hạn theo region/account/subscription.
- Không phụ thuộc vào việc quota sẽ tự được tăng trong lúc rollout.

## 7. Giảm chi phí mà vẫn giữ khả năng phục hồi

Mục tiêu không phải loại bỏ mọi chi phí overlap. Cần giảm phần lãng phí trong khi vẫn giữ đủ thời gian và capacity để xác minh, chuyển traffic và phục hồi.

### 7.1. Chọn chiến lược theo rủi ro và capacity

- Rolling update phù hợp khi ứng dụng tương thích khi chạy hỗn hợp và muốn giới hạn surge.
- Canary phù hợp khi cần quan sát bản mới với một phần traffic và có thể giữ pool nhỏ.
- Blue-green phù hợp khi cần chuyển traffic nhanh và có capacity dự phòng cho hai nhóm.
- Recreate phù hợp với workload chấp nhận downtime và cần tối giản overlap.

Không nên chọn chiến lược chỉ theo chi phí compute. Cần xét dữ liệu, khả năng rollback, thời gian phục hồi và tác động của downtime.

### 7.2. Đặt giới hạn surge và concurrency

Đặt maxSurge, số canary replica, số rollout đồng thời và giới hạn job migration theo capacity thực tế. Tránh triển khai nhiều service lớn cùng lúc nếu chúng dùng chung node pool hoặc database.

Có thể chia release thành các đợt, ví dụ theo region hoặc nhóm service, để dàn đều nhu cầu compute và tránh đỉnh tài nguyên trùng nhau.

### 7.3. Rút ngắn thời gian overlap một cách an toàn

Thời gian overlap giảm khi:

- Image nhỏ và cache image được chuẩn bị hợp lý.
- Readiness và startup probe phản ánh đúng thời gian khởi động.
- Smoke test có phạm vi rõ và thời gian dự kiến.
- Metric gate được chuẩn bị trước, tránh chờ tạo dashboard trong rollout.
- Quyết định continue/pause có tiêu chí và owner rõ.
- Connection draining và cleanup được tự động hóa.

Không nên rút ngắn cửa sổ quan sát đến mức không đủ request hoặc không bao phủ chu kỳ tải. Một lần rollout nhanh nhưng bỏ sót lỗi có thể tạo chi phí sự cố lớn hơn khoản tiết kiệm overlap.

### 7.4. Tách tác vụ nặng khỏi thời điểm rollout

Nếu có thể, chạy migration backfill, rebuild index, cache prewarm hoặc scan lớn theo lịch riêng và có giới hạn tốc độ. Tránh để nhiều tác vụ I/O nặng cùng chạy khi traffic đang chuyển phiên bản.

Các tác vụ này vẫn cần phối hợp với release vì chúng có thể ảnh hưởng tương thích dữ liệu. Tách thời điểm không có nghĩa tách rời kiểm soát.

### 7.5. Dọn tài nguyên tạm sau phát hành

Sau khi release ổn định:

- Xóa hoặc scale down pool phiên bản cũ theo retention policy.
- Thu hồi node tạm hoặc giảm node pool về baseline.
- Dọn volume, snapshot và file artifact tạm không còn cần.
- Dừng job warm-up, migration hoặc test còn chạy.
- Xóa canary route và backend tạm khi đã hoàn tất.
- Giảm log/trace debug về mức vận hành bình thường.
- Xác minh không còn autoscaler hoặc minimum replica giữ capacity cao ngoài dự kiến.

Cleanup phải dựa trên release state và điều kiện phục hồi. Không xóa phiên bản cũ khi cửa sổ rollback chưa kết thúc hoặc khi chưa xác minh dữ liệu.

## 8. Lập ngân sách rollout và guardrail

Một release plan nên có ước lượng tài nguyên và chi phí tạm thời. Với dịch vụ quan trọng, nên có budget guardrail và hành động khi vượt ngưỡng.

### 8.1. Những thông tin cần có trong dự toán

- Số replica cũ và mới, resource request/limit của từng phiên bản.
- Số node/VM bổ sung dự kiến và loại instance.
- Thời gian overlap và thời gian giữ phiên bản cũ.
- Storage, snapshot, image transfer và egress bổ sung.
- Load balancer/gateway, target, connection và request volume.
- Database connection, IOPS, storage và migration workload.
- Observability, license và dịch vụ tính phí theo usage.
- Phần capacity dự phòng cho lỗi node hoặc rollback.
- Giả định về traffic, warm-up và thời gian chờ phê duyệt.

### 8.2. Ví dụ bảng dự toán

| Hạng mục | Mức tăng giả định | Thời gian | Cách tính |
|---|---:|---:|---|
| Compute node | 2 node | 3 giờ | 2 × đơn giá node/giờ × 3 |
| Storage tạm | 100 GiB | 3 giờ | 100 × đơn giá GiB-giờ |
| Egress/image pull | 20 GiB | Theo phát sinh | GB truyền × đơn giá egress |
| Load balancer | 1 target group bổ sung | 3 giờ | Theo đơn giá dịch vụ |
| Observability | 5 GiB log tăng | Theo retention | Dung lượng ingest/lưu trữ |
| Database | 100 connection tăng | 3 giờ | Kiểm tra giới hạn và pricing model |

Các con số chỉ minh họa cách lập danh mục. Một số nhà cung cấp không tính phí trực tiếp theo connection hoặc target group; khi đó cần quy đổi theo gói dịch vụ và pricing thực tế.

### 8.3. Budget guardrail

Có thể đặt các ngưỡng:

- Giới hạn số node hoặc replica bổ sung.
- Giới hạn thời gian tồn tại của canary/blue-green pool.
- Giới hạn concurrency của rollout.
- Cảnh báo khi node pool scale vượt dự toán.
- Dừng mở rộng rollout khi quota hoặc capacity không đủ.
- Yêu cầu phê duyệt khi chi phí dự kiến vượt ngân sách release.

Không nên tự động xóa workload mới chỉ vì chi phí tăng vượt ngưỡng nếu hành động đó có thể gây gián đoạn. Guardrail cần chọn hành động an toàn như pause rollout, thông báo owner hoặc yêu cầu phê duyệt. Hành động cleanup phải theo trạng thái và kế hoạch phục hồi.

## 9. Ví dụ: tính chi phí overlap cho blue-green

Giả sử dịch vụ **inventory-api** đang chạy 12 replica. Mỗi replica cũ request 0,5 vCPU và 1 GiB memory. Phiên bản mới cần 0,75 vCPU và 1,25 GiB memory mỗi replica. Blue-green giữ cả hai pool trong 90 phút để xác minh và giữ đường rollback.

Capacity của pool cũ:

\[
CPU_{old} = 12 \times 0.5 = 6\ vCPU
\]

\[
Memory_{old} = 12 \times 1 = 12\ GiB
\]

Capacity của pool mới:

\[
CPU_{new} = 12 \times 0.75 = 9\ vCPU
\]

\[
Memory_{new} = 12 \times 1.25 = 15\ GiB
\]

Trong thời gian overlap, riêng hai pool ứng dụng cần:

\[
CPU_{peak} = 6 + 9 = 15\ vCPU
\]

\[
Memory_{peak} = 12 + 15 = 27\ GiB
\]

So với baseline của pool cũ, phần capacity request tăng thêm là 9 vCPU và 15 GiB. Nếu đơn giá quy đổi của capacity bổ sung là 0,12 USD/vCPU-giờ và 0,01 USD/GiB-giờ, phần compute/memory quy đổi trong 1,5 giờ là:

\[
Cost = (9 \times 0.12 + 15 \times 0.01) \times 1.5
= 1.845\ USD
\]

Đây là mô hình quy đổi giả định để học cách tính, không phải bảng giá của nhà cung cấp. Nếu hạ tầng tính phí theo node-hour, phải tính số node cần mở thêm dựa trên bin packing, allocatable capacity và loại node thực tế. Ngoài ra, cần cộng chi phí network, load balancer, log/trace, storage, database connection và các tác vụ warm-up nếu chúng phát sinh.

Giả sử đội ngũ giữ pool cũ thêm 4 giờ sau khi cutover thay vì 90 phút, phần chi phí overlap sẽ tăng theo thời gian. Vì vậy, thời hạn giữ phiên bản cũ cần được quyết định từ mục tiêu rollback và rủi ro, sau đó được theo dõi như một tài nguyên có thời hạn.

## 10. Những rủi ro khi chỉ tối ưu chi phí

| Cách tối ưu sai | Hậu quả | Cách kiểm soát |
|---|---|---|
| Đặt surge bằng 0 trong mọi rollout | Bản mới phải chờ instance cũ dừng, giảm capacity hoặc kéo dài downtime | Chọn surge theo SLO và capacity |
| Giữ blue-green quá lâu không có giới hạn | Chi phí compute và license tích lũy | Đặt retention window và owner quyết định cleanup |
| Canary chỉ có một replica quá nhỏ | Một lỗi instance làm canary mất khả năng phục vụ; metric không đại diện | Đặt minimum replica và capacity tối thiểu |
| Scale down node ngay sau cutover | Có thể evict workload, làm rollback chậm hoặc gây thiếu capacity | Chờ xác minh và dùng cooldown |
| Giảm thời gian quan sát quá mức | Bỏ sót lỗi xuất hiện muộn hoặc theo chu kỳ tải | Dùng cửa sổ đủ mẫu và business signal |
| Hai phiên bản cùng chạy job không idempotent | Xử lý trùng message, giao dịch hoặc batch | Single leader, lock, deduplication và ownership |
| Không tính database connection | Database quá tải dù compute còn dư | Ước lượng pool tổng và giới hạn connection |
| Không tính image pull/egress | Tăng thời gian rollout và phí truyền dữ liệu | Cache image hợp lý, registry gần cluster |
| Autoscaler mở node nhưng quota không đủ | Pod Pending, rollout không tiến triển | Kiểm tra quota và pre-scale trước |
| Dọn phiên bản cũ trước khi đối soát | Mất đường rollback hoặc dữ liệu chưa nhất quán | Chỉ cleanup sau gate và retention policy |

## 11. Checklist capacity và chi phí trước rollout

### Workload và chiến lược

- [ ] Đã chọn rolling, blue-green, canary hoặc recreate theo rủi ro và SLO.
- [ ] Số replica cũ/mới và resource request/limit đã được xác định.
- [ ] Surge, minimum replica và thời gian overlap đã được tính.
- [ ] Đã tính cả Pod terminating, sidecar, system daemon và workload dùng chung.
- [ ] Đã xác định thời điểm và điều kiện cleanup phiên bản cũ.

### Capacity và dependency

- [ ] CPU, memory, storage, network và IP capacity đủ cho peak.
- [ ] Node/zone placement và affinity có thể đáp ứng.
- [ ] Autoscaler, node provisioning và cloud quota đã được kiểm tra.
- [ ] Database connection, IOPS, queue throughput và API quota đủ cho hai phiên bản.
- [ ] Cache warm-up, image pull, migration và background job có giới hạn tốc độ.
- [ ] Job/consumer/scheduler không bị chạy trùng ngoài dự kiến.

### Chi phí và guardrail

- [ ] Dự toán compute, storage, network, load balancer, observability và license.
- [ ] Thời gian overlap và retention window có owner.
- [ ] Budget/capacity threshold và hành động khi vượt ngưỡng được xác định.
- [ ] Có cảnh báo khi autoscaler mở rộng hoặc tài nguyên tạm tồn tại quá hạn.
- [ ] Đã tính chi phí cơ hội và phần capacity cần giữ cho rollback.

### Sau rollout

- [ ] Phiên bản mới đã qua health, metric và business gate.
- [ ] Traffic đã chuyển theo kế hoạch và kết nối cũ được drain.
- [ ] Phiên bản cũ chỉ bị xóa sau khi cửa sổ rollback kết thúc.
- [ ] Node/replica/volume/route tạm được thu hồi đúng thời điểm.
- [ ] Log, trace và cache debug được đưa về mức vận hành bình thường.
- [ ] Chi phí thực tế được so sánh với dự toán và ghi nhận sai lệch.

## 12. Đo lường chi phí và hiệu quả rollout

Một số chỉ số giúp đánh giá mức sử dụng tài nguyên trong giai đoạn phát hành:

- **Peak capacity ratio:** capacity đỉnh trong rollout so với baseline.
- **Surge duration:** thời gian tài nguyên bổ sung tồn tại.
- **Temporary resource cost:** chi phí của node, volume, network và dịch vụ tạm.
- **Capacity utilization:** mức sử dụng CPU/memory so với request và allocatable capacity.
- **Pod pending time:** thời gian workload mới chờ tài nguyên.
- **Autoscaler response time:** thời gian từ lúc thiếu capacity đến khi node mới sẵn sàng.
- **Dependency saturation:** mức sử dụng database connection, IOPS, queue và API quota trong rollout.
- **Cleanup delay:** thời gian từ lúc release hoàn tất đến khi tài nguyên tạm được thu hồi.
- **Rollback readiness:** khả năng giữ đủ capacity để quay lại phiên bản trước trong cửa sổ đã cam kết.

Đo lường theo release ID giúp so sánh chi phí giữa các lần phát hành. Nếu một rollout có thời gian overlap dài bất thường, cần tìm nguyên nhân như image pull chậm, readiness sai, metric gate thiếu dữ liệu, approval chờ lâu hoặc cleanup thủ công.

Không nên chỉ xem chi phí thấp là thành công. Một lần rollout tốn thêm capacity nhưng giảm đáng kể downtime hoặc rủi ro dữ liệu có thể là lựa chọn kinh tế hơn. Cần cân bằng chi phí phát hành với chi phí sự cố và yêu cầu sẵn sàng.

## 13. Kết luận

Chạy song song nhiều phiên bản tạo ra chi phí tạm thời về compute, memory, storage, network, database, cache, queue, load balancer và observability. Mức tăng phụ thuộc chiến lược rollout: rolling thường giới hạn surge, canary duy trì một pool nhỏ nhưng cần đủ replica tối thiểu, còn blue-green có thể cần hai pool gần đầy đủ trong thời gian overlap.

Trước khi triển khai, cần tính peak capacity theo từng tài nguyên, kiểm tra quota và dependency, ước lượng thời gian overlap và dự toán chi phí theo đơn vị tính phí thực tế. Sau khi phát hành ổn định, thu hồi tài nguyên tạm theo retention policy và xác minh chi phí thực tế. Cách tiếp cận này giúp đội ngũ giữ đủ capacity để rollout và phục hồi an toàn, đồng thời kiểm soát được phần chi phí tăng thêm.
