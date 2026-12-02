# Kiểm tra dung lượng chuyển tải khi một vùng tạm thời không phục vụ

Triển khai đa vùng (multi-region deployment) giúp dịch vụ tiếp tục hoạt động khi một region gặp sự cố hoặc cần bảo trì. Tuy nhiên, có nhiều region không tự động đồng nghĩa với khả năng chịu lỗi. Khi một vùng ngừng phục vụ, traffic của vùng đó phải được chuyển sang các vùng còn lại. Nếu những vùng sống sót không đủ CPU, memory, connection, database throughput, queue capacity hoặc quota, việc failover có thể biến một sự cố cục bộ thành sự cố toàn hệ thống.

Vì vậy, trước khi tuyên bố kiến trúc multi-region có khả năng failover, cần kiểm tra **dung lượng N-1**: sau khi mất một region, các region còn lại có thể tiếp nhận tải cần thiết trong giới hạn SLO hay không. Việc kiểm tra phải xét tải đỉnh, headroom, dependency dùng chung, thời gian scale-up, khả năng chuyển traffic, dữ liệu và mức tải cần ưu tiên khi hệ thống ở chế độ suy giảm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích N-1 capacity và phân biệt dung lượng danh nghĩa với dung lượng bền vững theo SLO.
2. Tính tải chuyển sang từng region còn sống khi một region ngừng phục vụ.
3. Đánh giá headroom, autoscaling, quota và thời gian khởi tạo capacity dự phòng.
4. Kiểm tra các dependency đa vùng như database, queue, cache, identity và external API.
5. Xác định hành vi failover, traffic shifting, RTO/RPO và degraded mode.
6. Thiết kế bài kiểm tra failover và xác minh năng lực phục vụ trong điều kiện mất region.
7. Xây dựng runbook để chuyển traffic, giới hạn tải, khôi phục và failback an toàn.

## 1. Dung lượng N-1 là gì?

### 1.1. Từ trạng thái bình thường đến mất một region

Giả sử dịch vụ chạy ở ba region:

- Region A nhận 40% traffic.
- Region B nhận 35% traffic.
- Region C nhận 25% traffic.

Khi A tạm thời không phục vụ, 40% traffic của A phải được chuyển sang B và C, hoặc được xử lý theo chính sách degraded mode. Nếu B và C chỉ có đủ capacity cho tải bình thường của riêng chúng, chúng có thể quá tải ngay sau khi traffic chuyển tới.

**N-1 capacity** là khả năng duy trì tải đã cam kết khi một đơn vị hạ tầng được tính trong thiết kế bị mất. Với multi-region, phép kiểm tra phổ biến là loại một region khỏi mô hình và tính lại tải, capacity cùng các giới hạn của những region còn lại. Nếu yêu cầu chịu được nhiều region cùng lúc, cần kiểm tra N-2 hoặc failure scenario tương ứng.

### 1.2. Capacity không chỉ là số Pod hoặc số máy ảo

Một region chỉ thực sự có thể nhận thêm traffic khi toàn bộ đường xử lý có đủ năng lực:

- Compute: CPU, memory, Pod/instance, thread và connection pool.
- Network: bandwidth, packet rate, load balancer capacity và cross-region path.
- Data: database read/write throughput, connection, replication và storage IOPS.
- Messaging: queue partition, consumer, broker quota và backlog.
- Cache: memory, hit rate, eviction và khả năng warm-up.
- Platform: node quota, IP address, load balancer quota, autoscaling limit và cloud service quota.
- External dependency: API quota, payment provider, identity provider và dịch vụ bên thứ ba.

Nếu API server có đủ Pod nhưng database đã chạm giới hạn connection, region vẫn không có khả năng nhận thêm tải bền vững. Capacity phải được đánh giá theo toàn bộ request path và bottleneck thực tế.

### 1.3. Phân biệt capacity danh nghĩa và sustainable capacity

Dung lượng danh nghĩa thường là giới hạn tối đa theo cấu hình hoặc benchmark ngắn. Sustainable capacity là mức tải có thể duy trì trong thời gian cần thiết mà vẫn đáp ứng SLO, không gây queue tăng liên tục, không cạn connection và không làm dependency mất ổn định.

Ví dụ, một region có thể xử lý 10.000 request/giây trong bài test ngắn nhưng chỉ duy trì 7.000 request/giây với p95 latency dưới SLO trong thời gian dài. Khi lập kế hoạch failover, nên dùng mức 7.000 request/giây hoặc mức bảo thủ hơn đã được xác minh, không dùng con số đỉnh 10.000.

## 2. Tính tải khi một region ngừng phục vụ

### 2.1. Công thức phân bổ traffic

Gọi:

- (D): tổng nhu cầu traffic toàn hệ thống trong kịch bản cần bảo vệ.
- (w_i): tỷ trọng traffic bình thường của region (i), tổng các tỷ trọng bằng 1.
- (C_i): sustainable capacity của region (i) theo SLO.
- (f): region bị lỗi.
- (q_i): tỷ trọng traffic được chuyển tới region sống sót (i), với tổng (q_i=1) trên các region nhận traffic.

Khi region (f) ngừng phục vụ và toàn bộ traffic cần tiếp tục được xử lý, tải mới của region sống sót (i) là:

\[
L_i = D \times q_i
\]

Nếu router chia lại theo tỷ trọng capacity hoặc policy, (q_i) có thể khác tỷ trọng bình thường (w_i). Điều kiện cơ bản là:

\[
L_i \leq C_i
\]

Để có headroom cho burst và sai số dự báo, thường cần giới hạn tải thấp hơn sustainable capacity:

\[
L_i \leq C_i \times U_{target}
\]

Trong đó (U_{target}) là mức sử dụng mục tiêu, ví dụ 0,7 hoặc 0,8 tùy dịch vụ và cách đo. Đây là hệ số lập kế hoạch, không phải giá trị mặc định áp dụng cho mọi hệ thống.

### 2.2. Ví dụ phân bổ lại theo tỷ trọng hiện có

Tổng tải đỉnh là 12.000 request/giây. Khi cả ba region hoạt động, traffic chia theo tỷ lệ A/B/C = 40/35/25. Nếu A mất và router phân bổ phần tải bị mất cho B và C theo tỷ lệ tương đối hiện tại của hai vùng:

\[
q_B = \frac{35}{35+25} = 58,33\%
\]

\[
q_C = \frac{25}{35+25} = 41,67\%
\]

Tải mới:

| Region | Tải bình thường | Tải sau khi A mất | Sustainable capacity |
| --- | ---: | ---: | ---: |
| A | 4.800 RPS | 0 RPS | 7.000 RPS |
| B | 4.200 RPS | 7.000 RPS | 8.500 RPS |
| C | 3.000 RPS | 5.000 RPS | 6.500 RPS |

B và C có đủ sustainable capacity theo ví dụ. Nếu đặt mục tiêu sử dụng tối đa 80% capacity, giới hạn mục tiêu của B là 6.800 RPS và C là 5.200 RPS; tải sau failover vẫn nằm trong giới hạn này nhưng headroom còn lại không lớn ở B. Cần kiểm tra thêm peak burst và chi phí của request.

### 2.3. Kiểm tra từng failure scenario

Không chỉ kiểm tra một region bất kỳ. Với mỗi region (f), tính lại tải của tất cả region còn sống và kiểm tra:

1. Region còn lại có đủ sustainable capacity không?
2. Load balancer/DNS có thể chuyển đúng traffic không?
3. Database và queue có chịu được tổng tải mới không?
4. Network liên vùng có đủ bandwidth và latency chấp nhận được không?
5. Có quota hoặc giới hạn dịch vụ cloud nào ngăn scale-up không?
6. Hệ thống có giữ được SLO khi tải dồn về không?

Nếu mỗi region có vai trò hoặc capacity khác nhau, phải tính riêng từng kịch bản. Region có dung lượng lớn nhất không nhất thiết là region có thể nhận toàn bộ traffic do khác biệt về dữ liệu, residency, network hoặc dependency.

### 2.4. Hai region active-active

Với hai region A và B cùng nhận traffic, nếu mỗi vùng chỉ được cấp capacity vừa đủ cho tải bình thường 50/50, khi một vùng mất, vùng còn lại phải xử lý gấp đôi tải và có thể quá tải. Để chịu được mất một vùng mà không giảm tải người dùng, mỗi vùng phải có sustainable capacity đủ cho tổng tải cần bảo vệ, hoặc hệ thống phải chấp nhận degraded mode/load shedding.

Đây là lý do active-active không đồng nghĩa mỗi vùng chỉ cần 50% capacity. Capacity phải được thiết kế theo failure mode, không chỉ theo traffic share khi bình thường.

## 3. Headroom và capacity dự phòng

### 3.1. Headroom là phần năng lực chưa sử dụng

Headroom là khoảng cách giữa tải hiện tại và giới hạn sustainable capacity. Có thể tính mức headroom theo phần trăm:

\[
Headroom = \frac{C-L}{C} \times 100\%
\]

Trong đó (C) là sustainable capacity và (L) là tải hiện tại. Nếu region có capacity 8.000 RPS và đang xử lý 5.000 RPS, headroom là 37,5%.

Không nên coi CPU còn trống là headroom tổng thể. Một region có CPU thấp nhưng database pool, network hoặc queue đã gần giới hạn thì vẫn không thể nhận thêm traffic.

### 3.2. Warm capacity và cold capacity

- **Warm capacity:** instance/Pod đã chạy hoặc có thể nhận traffic gần như ngay lập tức; thường tiêu tốn tài nguyên khi chưa có sự cố nhưng giảm thời gian phục hồi.
- **Cold capacity:** capacity cần scale hoặc khởi tạo sau khi sự cố xảy ra; tiết kiệm chi phí bình thường nhưng có thời gian chờ image pull, node provisioning, startup, warm-up và kiểm tra readiness.

Nếu RTO ngắn, chỉ dựa vào cold capacity có thể không đáp ứng. Cần giữ sẵn một phần replica/node hoặc capacity dự phòng đủ để xử lý tải trong khi autoscaler mở rộng.

### 3.3. Autoscaling không thay thế capacity plan

Autoscaler cần thời gian để:

1. Nhận metric phản ánh tải tăng.
2. Đưa ra quyết định scale.
3. Yêu cầu node hoặc instance mới nếu cluster thiếu capacity.
4. Kéo image và khởi động container.
5. Chờ startup/readiness probe.
6. Cập nhật endpoint và load balancer.

Trong thời gian đó, request có thể bị queue, timeout hoặc lỗi nếu không có warm capacity. Autoscaling cũng bị giới hạn bởi quota, subnet IP, node pool max size, cloud capacity và rate limit của control plane.

Hãy xác định mức tải cần phục vụ ngay sau failover và phần tải có thể chờ scale-up. Nếu không thể giữ đủ capacity ấm, cần dùng queue, admission control, rate limit hoặc degraded mode để bảo vệ hệ thống.

### 3.4. Tính capacity theo concurrency và thời gian xử lý

RPS không phải chỉ số duy nhất. Với thời gian xử lý trung bình (T) giây, số request đồng thời gần đúng theo định luật Little:

\[
Concurrency \approx ArrivalRate \times AverageLatency
\]

Ví dụ 5.000 request/giây với thời gian xử lý trung bình 0,2 giây tạo khoảng 1.000 request đang xử lý đồng thời. Khi latency tăng lên 0,8 giây mà arrival rate giữ nguyên, concurrency có thể tăng lên khoảng 4.000. Điều này làm tăng thread, memory, socket và connection pool, tạo vòng lặp quá tải.

Khi lập kế hoạch N-1, hãy đo concurrency, queue depth và connection cùng với RPS. Hệ thống có thể chạm giới hạn concurrency trước khi CPU đạt 100%.

## 4. Kiểm tra dependency dùng chung giữa các region

### 4.1. Database và quyền ghi

Failover compute không có ý nghĩa nếu region còn sống không thể đọc/ghi dữ liệu. Cần xác định:

- Database active-active, primary/replica hay single-writer multi-region?
- Region nào có quyền ghi sau khi region chính mất?
- Replication lag hiện tại và dữ liệu tối đa có thể mất (RPO) là bao nhiêu?
- Failover có cần promote replica hoặc đổi connection string không?
- Có nguy cơ split-brain hoặc hai region cùng nhận quyền ghi không?
- Database có đủ connection, IOPS, CPU và throughput khi tải dồn không?

Một database primary ở region A có thể trở thành điểm lỗi đơn dù API chạy ở B và C. Nếu replica ở B được promote, phải hiểu quy trình fencing/leader election và bảo đảm A không tiếp tục ghi khi kết nối trở lại.

### 4.2. Queue và event processing

Nếu queue chỉ có broker ở một region, các consumer ở region khác có thể không xử lý được message khi region đó mất. Với queue đa vùng, cần kiểm tra replication, ordering, duplicate delivery, consumer offset và khả năng chuyển quyền xử lý.

Khi nhiều region cùng consume, thiết kế idempotency để message lặp không tạo side effect trùng. Kiểm tra throughput partition, consumer concurrency, backlog và thời gian drain sau failover.

### 4.3. Cache và session

Cache tại region bị mất có thể khiến region còn lại nhận một đợt cache miss lớn. Database có thể quá tải dù RPS API không tăng. Cần cân nhắc cache warm-up, request coalescing, TTL jitter, giới hạn concurrency và cơ chế fallback khi cache không sẵn sàng.

Session lưu trong memory hoặc local disk của region lỗi có thể mất. Dùng session store đa vùng, token stateless hoặc cơ chế reconnect phù hợp. Nếu failover làm user phải đăng nhập lại, đó là tác động availability/UX cần ghi trong kế hoạch.

### 4.4. Identity, secrets và cấu hình

Region sống sót cần truy cập được identity provider, key management, secret store, configuration service và certificate. Nếu các dịch vụ này chỉ tồn tại ở region bị lỗi, ứng dụng có thể không xác thực được user hoặc không khởi động được Pod mới.

Kiểm tra cache credential, quyền truy cập liên vùng, key rotation, DNS nội bộ và khả năng lấy secret trong trạng thái degraded. Không lưu bản sao secret rộng rãi chỉ để phòng failover; cần kiểm soát quyền và audit.

### 4.5. External dependency và quota toàn cục

Một số nhà cung cấp giới hạn request theo account toàn cục hoặc theo region. Khi traffic chuyển vùng, quota có thể không tự tăng. Payment provider, SMS, email, fraud detection và API đối tác có thể trở thành bottleneck chung. Xác nhận quota, endpoint region, rate limit, allowlist IP và quy trình chuyển credential trước khi diễn tập.

## 5. Traffic shifting và failover

### 5.1. DNS và global load balancing

DNS-based failover hoặc global traffic manager có thể chuyển người dùng sang endpoint của region còn sống. Cần tính:

- Health check phát hiện region lỗi nhanh và chính xác đến đâu.
- TTL và cache của resolver/client.
- Kết nối đang mở và client giữ IP cũ.
- Weighted/geo policy có chuyển đúng tỷ lệ không.
- Health check có kiểm tra application readiness và dependency hay chỉ TCP port.

DNS failover thường không tức thời ở mọi client. Nếu RTO yêu cầu thấp, cân nhắc global load balancer hoặc edge proxy có health-based routing và connection management phù hợp. Dù chọn công nghệ nào, cần kiểm thử hành vi thật từ client và resolver.

### 5.2. Active-active

Trong mô hình active-active, nhiều region đồng thời nhận traffic. Khi một region mất, router tăng tỷ trọng traffic ở các region còn lại. Ưu điểm là capacity đã được khởi động và traffic có thể chuyển nhanh hơn. Đổi lại, dữ liệu, conflict, cache, quota và routing phức tạp hơn; các region phải được giữ đủ headroom cho failure scenario.

### 5.3. Active-passive

Trong active-passive, một region phục vụ chính và region dự phòng giữ một phần hoặc toàn bộ capacity ở trạng thái chờ. Chi phí bình thường có thể thấp hơn, nhưng cold start, data promotion, DNS/route update và warm-up có thể kéo dài RTO. Cần xác định standby là warm, pilot light hay cold standby; mỗi mức có thời gian phục hồi và chi phí khác nhau.

### 5.4. Chuyển toàn bộ hay chuyển từng phần?

Không phải sự cố nào cũng cần chuyển toàn bộ traffic ngay lập tức. Có thể:

- Chuyển toàn bộ khi region đã được xác định không an toàn và các vùng còn lại đã có capacity.
- Chuyển dần khi region bị suy giảm một phần và router có thể phân phối có kiểm soát.
- Chỉ chuyển các luồng quan trọng, đồng thời từ chối hoặc trì hoãn workload ít ưu tiên.
- Dùng degraded mode để tắt chức năng tốn tài nguyên như báo cáo nặng, recommendation hoặc batch không khẩn cấp.

Tránh chuyển traffic sang region đang bị quá tải hoặc có dependency chưa sẵn sàng. Failover phải có guardrail capacity và quyền quyết định rõ ràng.

## 6. RTO, RPO và mức dịch vụ khi mất region

### 6.1. RTO

Recovery Time Objective (RTO) là thời gian mục tiêu để khôi phục dịch vụ sau sự cố. Với failover region, RTO có thể gồm:

\[
T_{RTO} \approx T_{detect} + T_{decision} + T_{route} + T_{data} + T_{warmup} + T_{verify}
\]

Trong đó:

- `T_detect`: thời gian phát hiện region không phục vụ.
- `T_decision`: thời gian quyết định failover nếu cần phê duyệt thủ công.
- `T_route`: thời gian chuyển traffic và cập nhật DNS/load balancer.
- `T_data`: thời gian promote/đổi quyền database hoặc đồng bộ trạng thái cần thiết.
- `T_warmup`: thời gian scale, startup và warm cache.
- `T_verify`: thời gian smoke test và xác nhận SLO.

Đây là mô hình phân rã để lập kế hoạch; các giai đoạn có thể chồng lấp. Đo thời gian thực tế qua diễn tập để biết RTO có đạt hay không.

### 6.2. RPO

Recovery Point Objective (RPO) là lượng dữ liệu tối đa tổ chức chấp nhận mất theo thời gian hoặc điểm phục hồi. Nếu database replica trễ 30 giây, failover có thể mất những ghi nhận chưa replicate. RPO phải được xác định với chủ sở hữu dữ liệu và nghiệp vụ; không thể suy ra chỉ từ việc API có nhiều region.

### 6.3. Degraded mode

Nếu capacity còn lại không đủ phục vụ mọi tính năng, hệ thống cần chính sách giảm tải có chủ đích:

- Ưu tiên xác thực, đọc/ghi giao dịch cốt lõi và các luồng có cam kết cao.
- Tạm dừng báo cáo nặng, export, recommendation hoặc tác vụ nền không khẩn cấp.
- Giới hạn request theo user/tenant và áp dụng rate limit.
- Queue hoặc trả trạng thái retry sau cho tác vụ có thể trì hoãn.
- Tắt cache refresh hoặc background job gây tải đột biến.
- Hiển thị thông báo rõ ràng cho tính năng tạm thời không khả dụng.

Degraded mode phải được thiết kế và kiểm thử trước. Không nên đợi tới khi mất region mới quyết định chức năng nào được hy sinh.

## 7. Kiểm tra capacity trên Kubernetes đa cluster

### 7.1. Không giả định một Deployment tự chuyển sang region khác

Deployment Kubernetes quản lý Pod trong một cluster. Multi-region thường gồm nhiều cluster độc lập, mỗi cluster có node pool, quota, network, secrets, ingress/gateway và observability riêng. Việc chuyển traffic giữa cluster thường do global load balancer, DNS, Gateway hoặc một control plane fleet quản lý.

Khi kiểm tra N-1, cần xác minh:

- Mỗi cluster còn sống có đủ replica/Pod và node capacity.
- HPA/VPA hoặc autoscaler có giới hạn và metric phù hợp.
- Node pool max size và cloud quota đủ để scale.
- Subnet còn đủ IP cho Pod/LoadBalancer.
- Image registry, secret store và control plane truy cập được.
- Gateway/Ingress target health được cập nhật sau failover.
- Stateful workload có quy trình replication/failover riêng.

### 7.2. Resource requests và headroom

Ví dụ Deployment ở region B có 20 Pod, mỗi Pod request 500m CPU và 1 GiB memory. Tổng request là 10 vCPU và 20 GiB. Nếu khi mất region A, B phải scale lên 30 Pod, cần thêm 5 vCPU và 10 GiB request capacity, chưa kể system overhead và headroom.

Scheduler cần capacity ở node phù hợp với affinity, topology spread, taint/toleration và quota. Tổng CPU toàn cluster còn trống không đảm bảo Pod mới có thể lập lịch nếu tài nguyên phân mảnh hoặc subnet hết IP.

### 7.3. HPA và cluster autoscaler

HPA tăng replica theo metric của workload, còn cluster autoscaler hoặc node autoscaler bổ sung node khi cần. Cần kiểm tra:

- Metric có tăng đủ nhanh và phản ánh đúng bottleneck không?
- HPA min/max replica có cho phép mức cần thiết sau failover không?
- Node autoscaler có thể provision node trong thời gian RTO không?
- Quota và instance availability ở region còn sống có đủ không?
- Image pull, startup và readiness có gây chậm không?
- Có overprovisioning hoặc warm node để hấp thụ tải ngay không?

Không tăng `maxReplicas` trong HPA mà không kiểm tra node quota, database capacity và dependency. Autoscaler có thể tạo thêm Pod nhưng làm downstream quá tải nhanh hơn.

### 7.4. Tách workload theo mức ưu tiên

Có thể dùng namespace, ResourceQuota, PriorityClass và node pool để bảo đảm workload cốt lõi có tài nguyên trong tình huống failover. Đặt priority cho API giao dịch quan trọng cao hơn job batch; giới hạn tác vụ phân tích và background. Cần kiểm tra eviction/preemption và tác động tới workload bị đẩy xuống.

## 8. Ví dụ tính N-1 end-to-end

### 8.1. Giả định

Một dịch vụ có tổng tải peak 9.000 RPS, chạy ở ba region. Tải bình thường và sustainable capacity theo SLO:

| Region | Tải bình thường | Sustainable capacity | Mức sử dụng bình thường |
| --- | ---: | ---: | ---: |
| A | 3.600 RPS | 7.000 RPS | 51,4% |
| B | 3.150 RPS | 7.500 RPS | 42,0% |
| C | 2.250 RPS | 6.000 RPS | 37,5% |

Traffic chia lại tỷ lệ theo năng lực/tải bình thường giữa các region còn sống. Kiểm tra từng trường hợp:

### 8.2. Mất region A

B và C nhận tổng 9.000 RPS theo tỷ lệ 3.150:2.250, tức 58,33% và 41,67%:

| Region sống sót | Tải sau failover | Capacity | Mức sử dụng sau failover |
| --- | ---: | ---: | ---: |
| B | 5.250 RPS | 7.500 RPS | 70,0% |
| C | 3.750 RPS | 6.000 RPS | 62,5% |

Hai vùng còn đủ capacity theo ví dụ. Tuy nhiên, phải kiểm tra database, network và queue có thể xử lý tải tăng tương ứng.

### 8.3. Mất region B

A và C nhận 9.000 RPS theo tỷ lệ 3.600:2.250, tức khoảng 61,54% và 38,46%:

| Region sống sót | Tải sau failover | Capacity | Mức sử dụng sau failover |
| --- | ---: | ---: | ---: |
| A | 5.538 RPS | 7.000 RPS | 79,1% |
| C | 3.462 RPS | 6.000 RPS | 57,7% |

A gần mức sử dụng mục tiêu 80%. Cần tính thêm burst và độ lệch traffic; có thể giảm tải A bằng cách phân phối lại khác tỷ lệ hoặc bật degraded mode.

### 8.4. Mất region C

A và B nhận 9.000 RPS theo tỷ lệ 3.600:3.150, tức khoảng 53,33% và 46,67%:

| Region sống sót | Tải sau failover | Capacity | Mức sử dụng sau failover |
| --- | ---: | ---: | ---: |
| A | 4.800 RPS | 7.000 RPS | 68,6% |
| B | 4.200 RPS | 7.500 RPS | 56,0% |

Ba kịch bản cho thấy mất region B là trường hợp căng nhất với A. Thiết kế cần tối ưu cho failure scenario xấu nhất, không chỉ scenario trung bình.

## 9. Load shedding và bảo vệ hệ thống khi thiếu capacity

### 9.1. Ưu tiên request

Khi tổng capacity sống sót nhỏ hơn tổng demand, không thể xử lý mọi request như bình thường. Cần xác định:

- Luồng nào bắt buộc phải phục vụ.
- Luồng nào có thể queue hoặc xử lý sau.
- Luồng nào có thể tắt tạm thời.
- Tenant hoặc request class nào có mức ưu tiên khác nhau.
- Giới hạn concurrency và rate limit cho mỗi lớp.

Load shedding nên từ chối sớm request ít ưu tiên với response có thể retry phù hợp thay vì để mọi request chậm dần rồi timeout. Retry cần backoff và jitter để tránh tạo tải lặp.

### 9.2. Bulkhead và giới hạn concurrency

Tách connection pool, thread pool hoặc concurrency budget cho các nhóm dependency để một luồng nặng không chiếm hết tài nguyên. Giới hạn số request đồng thời tới database hoặc API ngoài; dùng queue bounded và timeout. Không để queue không giới hạn vì nó chỉ trì hoãn quá tải và làm tăng memory.

### 9.3. Circuit breaker và retry budget

Circuit breaker ngăn tiếp tục gọi dependency đang lỗi; retry budget giới hạn lượng retry thêm vào tải gốc. Khi region mất, nhiều client có thể đồng thời retry. Nếu mỗi request retry 3 lần ở nhiều lớp, tổng tải có thể tăng bội số. Chỉ định rõ lớp retry, số lần tối đa, backoff, jitter và idempotency.

### 9.4. Capacity cho failback

Khi region lỗi trở lại, không chuyển toàn bộ traffic về ngay nếu region vừa khởi động, cache lạnh hoặc data replication chưa bắt kịp. Failback cũng là một đợt chuyển tải có rủi ro. Cần:

- Xác minh data consistency và quyền ghi.
- Warm cache và scale workload trước khi nhận traffic lớn.
- Chuyển từng bước hoặc theo weight nếu router hỗ trợ.
- Theo dõi latency, error, queue và replication lag.
- Giữ đường quay lại region đang ổn định nếu có thể.

## 10. Kiểm thử và diễn tập failover

### 10.1. Kiểm thử bằng load test

Tạo workload đại diện cho peak traffic, bao gồm phân bố route, payload, tenant, read/write và dependency. Chạy baseline khi đủ region, sau đó loại một region khỏi traffic hoặc mô phỏng mất capacity. Đo:

- RPS và concurrency ở từng region.
- CPU, memory, throttling, network và Pod Pending.
- p95/p99 latency, 4xx/5xx và timeout.
- Database connections, throughput, IOPS và lock wait.
- Queue lag, duplicate message và consumer recovery.
- Tỷ lệ request bị shed và các chức năng degraded.
- Thời gian từ phát hiện tới khi đạt SLO ổn định.

Load test cần giới hạn trong môi trường được phép và có kiểm soát tác động. Không chủ động gây outage production ngoài phạm vi change/chaos exercise đã được phê duyệt.

### 10.2. Game day / chaos exercise

Một buổi diễn tập có thể thực hiện theo trình tự:

1. Xác nhận mục tiêu, phạm vi, thời gian, owner và điều kiện dừng diễn tập.
2. Ghi baseline metrics và trạng thái dữ liệu.
3. Cô lập một region khỏi traffic theo phương pháp đã duyệt.
4. Quan sát health check, routing, autoscaling và tải region còn sống.
5. Xác minh database/queue và các chức năng nghiệp vụ cốt lõi.
6. Đo RTO/RPO và so sánh với mục tiêu.
7. Khôi phục region, thực hiện failback có kiểm soát.
8. Ghi nhận điểm nghẽn, action item, owner và deadline.

### 10.3. Điều kiện dừng diễn tập

Diễn tập cần safety stop riêng, ví dụ:

- Error rate hoặc latency vượt giới hạn nghiêm trọng.
- Database/queue chạm hard limit hoặc có nguy cơ mất dữ liệu.
- Traffic chuyển sang region ngoài phạm vi hoặc làm ảnh hưởng tenant không tham gia.
- Không thể rollback routing hoặc phục hồi quyền ghi dữ liệu.
- Sự cố ảnh hưởng hệ thống production khác ngoài phạm vi.

Người điều phối phải có quyền dừng ngay và thao tác khôi phục đã được kiểm chứng trước khi bắt đầu.

## 11. Runbook failover region

| Bước | Hành động | Bằng chứng cần có |
| --- | --- | --- |
| 1. Detect | Xác nhận region không phục vụ hoặc đang suy giảm nghiêm trọng | Health check, alert, error và telemetry theo region |
| 2. Assess | Xác định phạm vi lỗi, dependency và capacity còn sống | N-1 capacity view và trạng thái data plane |
| 3. Protect | Bật degraded mode/load shedding nếu capacity không đủ | Tải ưu tiên và rate limit được áp dụng |
| 4. Route | Chuyển traffic theo policy đã duyệt | Global LB/DNS/Gateway target và traffic thực tế |
| 5. Scale | Mở warm/cold capacity trong giới hạn quota | Replica/node/instance Ready, dependency còn headroom |
| 6. Validate | Smoke test, kiểm tra giao dịch, latency và error | SLO, data consistency, queue và KPI đạt |
| 7. Stabilize | Giữ routing và capacity ổn định trong thời gian quan sát | Không còn tăng backlog hoặc lỗi bất thường |
| 8. Recover | Khôi phục region lỗi và chuẩn bị failback | Data sync, quyền ghi, cache và health check đạt |
| 9. Failback | Chuyển traffic từng bước nếu phù hợp | Metrics ổn định ở cả region cũ và mới |
| 10. Review | Đối chiếu RTO/RPO, capacity và action item | Incident report và kế hoạch cải thiện |

## 12. Checklist N-1 capacity

### Trước khi công bố khả năng multi-region

- [ ] Xác định failure unit: region, zone, cluster hay dependency.
- [ ] Tính tải peak và phân bố traffic theo region.
- [ ] Tính lại tải khi lần lượt loại từng region.
- [ ] Dùng sustainable capacity theo SLO, không chỉ capacity danh nghĩa.
- [ ] Có headroom cho burst, retry, warm-up và sai số dự báo.
- [ ] Kiểm tra compute, memory, network, IP, load balancer và quota.
- [ ] Kiểm tra database, queue, cache, identity, secrets và external API.
- [ ] Xác định RTO, RPO, quyền ghi và split-brain prevention.
- [ ] Kiểm tra warm/cold capacity và thời gian autoscaling thực tế.
- [ ] Có degraded mode, load shedding, rate limit và retry budget.
- [ ] Có kế hoạch failback riêng.

### Trong diễn tập

- [ ] Ghi baseline trước khi cô lập region.
- [ ] Xác minh routing và traffic distribution thực tế.
- [ ] Theo dõi tải trên từng region còn sống và mọi shared dependency.
- [ ] Kiểm tra SLO, data integrity, queue lag và user-facing workflow.
- [ ] Đo RTO/RPO và kích hoạt safety stop nếu vượt giới hạn.
- [ ] Không mở rộng traffic vượt capacity đã được xác minh.

### Sau diễn tập

- [ ] Region được khôi phục và failback hoàn tất có kiểm soát.
- [ ] Dữ liệu, queue và quyền ghi được đối soát.
- [ ] Ghi nhận bottleneck, quota và thời gian scale-up.
- [ ] Cập nhật capacity model, dashboard, runbook và owner action item.
- [ ] Lập lịch diễn tập lại sau khi sửa các điểm nghẽn quan trọng.

## 13. Bài tập thực hành

### Bài tập 1 — Tính tải sau khi mất region

Một dịch vụ có tổng peak 10.000 RPS. Region A/B/C nhận lần lượt 50%, 30%, 20%. Khi A mất, router chia lại traffic cho B và C theo tỷ trọng tương đối hiện tại. Hãy tính tải mới của B và C. Nếu sustainable capacity của B là 6.000 RPS và C là 5.000 RPS, hệ thống có đủ capacity không?

**Gợi ý:** B nhận (30/(30+20)=60\%\), tương đương 6.000 RPS; C nhận 40%, tương đương 4.000 RPS. B chạm capacity 100%, không có headroom; cần phân phối lại, thêm capacity hoặc load shed để đáp ứng mục tiêu an toàn.

### Bài tập 2 — Kiểm tra autoscaling và RTO

Region B cần thêm 10 Pod sau failover. Node provisioning mất 90 giây, image pull/startup mất 45 giây và readiness mất 15 giây. Nếu RTO là 60 giây, chỉ dựa vào autoscaling sau sự cố có đáp ứng không? Đề xuất cách chuẩn bị.

**Gợi ý:** thời gian cold scale tối thiểu khoảng 150 giây nếu các giai đoạn nối tiếp, chưa tính phát hiện và routing. Cần warm capacity, overprovision node/Pod, hoặc degraded mode trong khi scale.

### Bài tập 3 — Dependency là bottleneck

API ở ba region có đủ capacity N-1, nhưng tất cả cùng kết nối tới một database primary ở region A. Khi A mất, API ở B/C không thể ghi. Hãy xác định phần thiết kế còn thiếu.

**Gợi ý:** cần database replication/failover, quyền ghi, fencing/leader election, RPO và quy trình connection switch. Compute multi-region không giải quyết single-region database dependency.

### Bài tập 4 — Quyết định degraded mode

Sau khi mất region, hai region còn lại chỉ xử lý được 75% tải bình thường mà vẫn giữ SLO. Hãy đề xuất cách ưu tiên workload và cách thông báo cho người dùng.

**Gợi ý:** ưu tiên giao dịch cốt lõi, xác thực và luồng có cam kết; trì hoãn report/export/batch, áp dụng queue/rate limit và trả lỗi retry có backoff cho request ít ưu tiên. Nêu rõ tính năng tạm thời bị giới hạn.

### Bài tập 5 — Lập kế hoạch failback

Region A đã phục hồi sau 40 phút. Cache còn lạnh, database replica đang bắt kịp và load balancer có thể chuyển traffic theo weight. Hãy đề xuất trình tự failback.

**Gợi ý:** xác minh replication lag và quyền ghi, warm cache, scale workload, health check và smoke test; chuyển một phần traffic, theo dõi SLO/queue rồi mới tăng dần. Giữ đường quay lại trạng thái hiện tại nếu có regression.

## Ghi nhớ

- Multi-region chỉ chịu lỗi khi các region sống sót và dependency của chúng có đủ sustainable capacity trong failure scenario.
- N-1 phải được tính cho từng region bị mất, dùng tải peak và capacity theo SLO.
- Headroom, warm capacity, autoscaling delay, quota và concurrency quan trọng không kém số Pod hoặc CPU.
- Database, queue, cache, identity, secrets và external API có thể là điểm lỗi đơn dù compute đã đa vùng.
- DNS/global load balancing, connection reuse và health check quyết định tốc độ chuyển traffic thực tế.
- RTO/RPO, quyền ghi và degraded mode cần được xác định trước khi sự cố xảy ra.
- Khi capacity thiếu, dùng load shedding, rate limit, queue và retry budget để bảo vệ luồng quan trọng.
- Failover và failback đều cần kiểm chứng traffic, dữ liệu, SLO và capacity bằng diễn tập thực tế.
