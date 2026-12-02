# Tính chi phí giữ môi trường Blue-Green và thời gian dự phòng quay lui

> **Phạm vi bài học:** Năng lực và chi phí trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn ước tính chi phí tăng thêm khi duy trì đồng thời môi trường Blue và Green, lựa chọn mức capacity dự phòng cho môi trường cũ và xác định thời gian giữ rollback window. Trọng tâm là liên hệ chi phí với RTO/RPO, mức sẵn sàng cần thiết, dữ liệu dùng chung, khả năng scale-up và điều kiện retire môi trường cũ trên Kubernetes hoặc cloud.

## 1. Vì sao Blue-Green làm tăng chi phí?

Blue-Green giữ hai môi trường có thể chạy ứng dụng song song:

- **Blue:** phiên bản đang phục vụ trước release.
- **Green:** phiên bản mới được triển khai, kiểm tra rồi nhận traffic sau cutover.

Trước khi chuyển traffic, Blue vẫn phục vụ production còn Green cần được cấp tài nguyên để khởi động, warm-up và kiểm thử. Sau cutover, Green trở thành môi trường chính. Blue thường được giữ lại một khoảng thời gian để có thể chuyển traffic quay lại nếu phát hiện lỗi.

Khoảng thời gian chạy đồng thời và thời gian giữ môi trường cũ tạo ra chi phí tăng thêm:

- Compute cho VM, Pod, container instance hoặc function capacity.
- Bộ nhớ, CPU, disk, snapshot và image storage.
- Load Balancer, gateway, service mesh và routing.
- Database connection, read replica, cache và queue.
- Network transfer, replication và cross-zone/cross-region traffic.
- Logs, metrics, traces, alerting và retention.
- License theo instance/core/host hoặc môi trường.
- Nhân lực vận hành, diễn tập rollback và kiểm tra dữ liệu.

~~~text
Trước cutover                    Sau cutover
---------------                  -------------------------
Blue: 100% traffic               Green: 100% traffic
Green: warm/test, 0%             Blue: standby/rollback
       |                                  |
       +---- dual capacity ----+          +-- reserve capacity
                               |             for rollback window
                               v
                         Traffic cutover
                               |
                         Observe release
                               |
                   +-----------+-----------+
                   |                       |
                 Stable                  Regression
                   |                       |
                   v                       v
             Retire Blue             Route back to Blue
~~~

Chi phí Blue-Green không nhất thiết gấp đôi toàn bộ hệ thống trong suốt tháng. Mức tăng phụ thuộc thời gian hai môi trường chạy đồng thời, capacity giữ lại cho rollback, cách dùng chung stateful dependency và cách tính phí của provider.

## 2. Phân biệt chi phí nền và chi phí tăng thêm

Khi lập ngân sách, cần trả lời rõ đang tính tổng chi phí vận hành hay phần chi phí tăng thêm do Blue-Green.

- **Baseline:** chi phí của một môi trường đang phục vụ production.
- **Overlap cost:** phần chi phí tăng thêm khi tạo và chạy Green trong lúc Blue vẫn phục vụ.
- **Rollback reserve cost:** chi phí giữ Blue sau khi Green đã nhận traffic.
- **Shared dependency delta:** phần tăng thêm do tải, replication, connection hoặc capacity dự phòng ở hệ thống dùng chung.
- **Retirement cost:** chi phí drain, snapshot, lưu artifact/log và cleanup sau khi kết thúc rollback window.

Ví dụ, sau cutover Green là môi trường production chính. Compute của Green là chi phí vận hành bình thường của release mới. Phần compute Blue được giữ lại là chi phí dự phòng tăng thêm. Trong giai đoạn trước cutover, Green là môi trường thứ hai nên compute Green là phần overlap tăng thêm so với baseline chỉ có Blue.

### 2.1. Không nhân đôi mọi thành phần một cách máy móc

Có thể cần hai application pool nhưng vẫn dùng chung:

- Database cluster.
- Object storage bucket.
- Message broker.
- DNS zone.
- Monitoring backend.
- Artifact registry.

Các thành phần dùng chung không nhất thiết phải nhân đôi. Tuy nhiên, chúng có thể cần thêm capacity, connection limit, replication hoặc isolation để chịu tải từ hai version.

Ngược lại, nếu Blue và Green dùng database/cache/queue riêng, chi phí có thể tăng đáng kể và cần tính thêm đồng bộ dữ liệu cùng vận hành.

### 2.2. Phân loại trước khi tính

| Thành phần | Cách tính thường gặp |
| --- | --- |
| Application compute | Instance/Pod/CPU/memory × thời gian |
| Disk/storage | GB-month, snapshot, IOPS hoặc provisioned volume |
| Load Balancer/gateway | Giờ hoạt động, rule, request hoặc capacity unit |
| Database | Instance size, replica, storage, IOPS, connection headroom |
| Cache | Node/instance, memory size, replication |
| Queue/event | Throughput, storage, partition hoặc request |
| Network | GB truyền, cross-zone/cross-region, NAT/egress |
| Observability | Ingested logs, metrics, traces và retention |
| License | Theo host, core, instance, request hoặc environment |
| Operations | Giờ kỹ sư, change window, kiểm thử và diễn tập |

Đơn vị tính cần theo đúng hợp đồng và pricing model của provider. Một số dịch vụ tính theo giây/phút, một số theo giờ hoặc theo mức provisioned capacity; có thể có minimum charge, reservation discount hoặc quota riêng.

## 3. Mô hình chi phí tổng quát

Đặt các biến:

- \(T_o\): thời gian overlap, khi Blue và Green cùng được provision trước/sau cutover.
- \(T_r\): thời gian giữ rollback reserve sau cutover.
- \(C_g\): chi phí mỗi giờ để chạy Green ở capacity cần thiết trong overlap.
- \(C_b(q)\): chi phí mỗi giờ giữ Blue ở mức reserve \(q\).
- \(C_{route}\): chi phí tăng thêm cho routing/LB/gateway.
- \(C_{state}\): chi phí tăng thêm cho database, cache, queue hoặc replication.
- \(C_{network}\): chi phí network/data transfer tăng thêm.
- \(C_{obs}\): chi phí telemetry tăng thêm.
- \(C_{storage}\): chi phí image, disk, snapshot và artifact retention.
- \(C_{license}\): license tăng thêm.
- \(C_{ops}\): chi phí nhân lực/maintenance được phân bổ.

Chi phí tăng thêm so với chỉ chạy một môi trường production có thể ước tính:

\[
\Delta C_{BG} =
C_g T_o +
C_b(q) T_r +
C_{route} +
C_{state} +
C_{network} +
C_{obs} +
C_{storage} +
C_{license} +
C_{ops}
\]

Trong công thức, \(C_g\) và \(C_b(q)\) là rate theo giờ; các thành phần còn lại là tổng chi phí tăng thêm trong toàn bộ khoảng release đang xét. Nếu muốn biểu diễn mọi thành phần dưới dạng rate, hãy nhân từng rate với đúng khoảng thời gian phát sinh rồi cộng lại. Nếu một thành phần chỉ phát sinh trong overlap, không nhân nó với rollback window. Nếu một replica database được giữ cả tháng, tính theo thời gian thực tế của replica đó. Khi rollback thực sự xảy ra, cộng thêm chi phí scale-up, warm-up, routing và thời gian hai pool cùng tồn tại trong giai đoạn failback.

### 3.1. Công thức compute theo instance

Với môi trường có \(n\) instance, mỗi instance có rate \(r\) trên giờ và chạy \(h\) giờ:

\[
C_{compute} = n \times r \times h
\]

Nếu instance thay đổi size hoặc số lượng theo thời gian, chia thành từng khoảng:

\[
C_{compute} = \sum_{i=1}^{k} n_i \times r_i \times h_i
\]

Với Kubernetes, có thể dùng request/capacity đã cấp phát làm cơ sở phân bổ chi phí nội bộ; bill cloud thực tế còn phụ thuộc node utilization, node pool, autoscaling, reservation và phần tài nguyên nhàn rỗi. Không lấy CPU utilization trung bình làm đại diện duy nhất cho chi phí nếu cluster vẫn phải giữ node capacity.

Trong cluster dùng chung, thêm Pod vào node còn dư capacity có thể chưa làm tăng hóa đơn cloud ngay lập tức. Tuy vậy, workload vẫn chiếm phần capacity có thể dùng cho service khác và có thể làm node pool scale-out sớm hơn. Tách rõ provider bill, chi phí phân bổ cho service và opportunity cost của capacity bị giữ.

### 3.2. Chi phí thực tế và chi phí phân bổ

- **Provider bill:** số tiền nhà cung cấp tính theo resource và usage.
- **Allocated cost:** chi phí nội bộ phân bổ cho service/environment.
- **Opportunity cost:** capacity bị giữ cho rollback nên không dùng được cho workload khác.
- **Engineering cost:** thời gian chuẩn bị, vận hành và diễn tập.

Không cộng trùng cùng một node cost vào cả compute trực tiếp và allocated cluster overhead. Ghi rõ phương pháp phân bổ.

## 4. Xác định capacity cần giữ cho môi trường rollback

Không nên chọn tỷ lệ reserve chỉ vì muốn giảm bill. Capacity Blue phải đủ để đáp ứng RTO và tải cần phục vụ nếu phải failback.

Có ba mức phổ biến:

| Mức giữ Blue | Trạng thái | Thời gian phục hồi dự kiến | Chi phí |
| --- | --- | --- | --- |
| **Hot standby** | Blue giữ gần/full capacity, app và dependency đã warm | Nhanh nhất; chủ yếu chuyển route và verify | Cao |
| **Warm standby** | Giữ một phần replica/instance, image/config sẵn, có thể scale-up | Cần thời gian scale-up, warm-up và health check | Trung bình |
| **Cold standby** | Chỉ giữ artifact, config, dữ liệu/backup cần thiết; compute đã dừng hoặc gần 0 | Chậm hơn; cần provision/start/warm/validate | Thấp hơn |

### 4.1. Hot standby

Chọn khi:

- RTO rất ngắn.
- Ứng dụng có tải lớn hoặc peak không thể chờ scale-up.
- Scale từ zero hoặc tạo VM mới mất nhiều phút.
- Có giới hạn quota/capacity có thể khiến scale-up thất bại.
- Blue cần giữ connection, cache hoặc session để tiếp tục phục vụ ngay.

Hot standby có thể gần bằng chi phí một môi trường đầy đủ trong toàn bộ rollback window. Đây là chi phí mua thời gian phục hồi nhanh.

### 4.2. Warm standby

Giữ một phần capacity tối thiểu, ví dụ 20–40% tùy workload, đồng thời bảo đảm có thể tăng lên capacity mục tiêu trong RTO.

Trước khi chọn, cần đo:

- Thời gian scale-up thực tế.
- Quota và capacity theo zone/region.
- Image pull, startup và warm-up duration.
- Thời gian tạo connection pool/cache.
- Khả năng tăng database/cache/queue capacity.
- Thời gian LB health check và routing propagation.

Tỷ lệ 25% không tự động có nghĩa phục hồi 25% traffic. Cần kiểm tra request mix, concurrency và khả năng xử lý của từng instance.

Có thể ước lượng số instance cần giữ từ peak demand:

\[
N_{reserve} \geq
\left\lceil
\frac{D_{rollback} \times H}{C_{instance}}
\right\rceil
\]

Trong đó \(D_{rollback}\) là demand dự kiến Blue phải nhận khi failback, \(C_{instance}\) là capacity bền vững đã đo của một instance với request mix đại diện, và \(H\) là hệ số headroom. Sau đó kiểm chứng bằng load test và diễn tập; không dùng throughput quảng cáo hoặc CPU trung bình làm capacity an toàn.

### 4.3. Cold standby

Chỉ phù hợp khi RTO cho phép provision và warm-up lại. Cần giữ artifact, image digest, config revision, secret references, infrastructure definition và dữ liệu đủ để khởi động.

Không gọi một bản backup chưa được restore test là rollback-ready. Cold standby cần được diễn tập để chứng minh có thể provision và phục hồi trong thời gian mục tiêu.

## 5. Liên hệ reserve capacity với RTO

RTO là thời gian tối đa chấp nhận để khôi phục dịch vụ. Khi Blue bị scale down, RTO phải tính toàn bộ thời gian cần để Blue nhận lại traffic:

\[
T_{recovery} =
T_{detect} +
T_{decision} +
T_{scale} +
T_{startup} +
T_{warmup} +
T_{health} +
T_{route} +
T_{verify}
\]

Trong đó:

- \(T_{detect}\): phát hiện regression.
- \(T_{decision}\): xác nhận rollback và người có thẩm quyền.
- \(T_{scale}\): tăng capacity Blue.
- \(T_{startup}\): khởi động instance/Pod.
- \(T_{warmup}\): nạp cache, mở pool và khởi tạo runtime.
- \(T_{health}\): chờ health/readiness ổn định.
- \(T_{route}\): chuyển traffic.
- \(T_{verify}\): xác nhận SLI và business flow.

Nếu RTO là 2 phút nhưng scale-up, warm-up và health check mất 8 phút, warm reserve đó không đáp ứng RTO dù chi phí thấp.

### 5.1. Đo p95/p99 của thời gian phục hồi

Không dùng một lần scale-up thành công làm bằng chứng. Diễn tập nhiều lần trong các điều kiện khác nhau và đo p95/p99 của thời gian phục hồi. Tính cả tình huống node/zone thiếu capacity, image pull chậm hoặc dependency đang tải cao.

### 5.2. Quota là một phần của RTO

Provider có thể có quota instance, vCPU, concurrency, IP hoặc regional capacity. Khi Green đang chạy full và Blue đã scale down, việc scale Blue lên có thể bị giới hạn. Kiểm tra quota trước release; không giả định cloud luôn cấp ngay mọi capacity yêu cầu.

## 6. Xác định rollback window bao lâu?

Rollback window là khoảng thời gian giữ Blue sau khi Green nhận traffic, để phát hiện lỗi trễ và có thể quay lại nếu điều kiện tương thích còn cho phép.

Không chọn thời gian chỉ theo thói quen. Hãy xét các cửa sổ rủi ro:

- Thời gian đủ để đi qua peak traffic.
- Chu kỳ batch, cron, billing hoặc reconciliation.
- Thời gian người dùng hoàn tất hành trình.
- Thời gian event/queue được xử lý.
- Attribution window của business metric.
- Thời gian replication/consistency ổn định.
- Thời gian quan sát lỗi hiếm hoặc theo vùng.
- Thời gian cần để stakeholder xác nhận release.

Ví dụ, một API stateless ít side effect có thể cần rollback window ngắn hơn một hệ thống thanh toán có đối soát cuối ngày. Một service chỉ có traffic giờ hành chính cần quan sát qua giờ cao điểm trước khi retire Blue.

### 6.1. Window không thay thế sample size

Cần đồng thời có minimum observation time và minimum sample size. Nếu đã giữ Blue 24 giờ nhưng Green chỉ nhận vài chục request, vẫn có thể thiếu bằng chứng. Ngược lại, đủ hàng triệu request trong 10 phút không chứng minh batch job đêm đã chạy ổn.

### 6.2. Window bắt đầu khi nào?

Ghi rõ mốc bắt đầu. Thông thường rollback window bắt đầu khi Green đã nhận traffic production ở mức mục tiêu hoặc sau cutover được xác nhận. Nếu rollout tăng dần nhiều giờ, có thể có observation window theo từng nấc và rollback retention tính từ lúc traffic cutover cuối cùng.

### 6.3. Window có thể thay đổi theo risk class

| Loại thay đổi | Cửa sổ cần cân nhắc |
| --- | --- |
| Static content, ít state | Qua smoke, peak và cache behavior |
| API stateless | Qua peak traffic và đủ request sample |
| Database query/index | Qua tải đọc/ghi đại diện và replication check |
| Queue/worker | Qua ít nhất một chu kỳ xử lý/retry phù hợp |
| Billing/payment | Qua chu kỳ giao dịch/đối soát liên quan |
| Multi-region routing | Qua failover/region traffic window cần thiết |

Đây là khung lựa chọn, không phải thời lượng mặc định. Release owner cần ghi lý do chọn window và điều kiện kết thúc.

## 7. Ví dụ tính chi phí: giữ Blue ở mức warm 25%

Giả sử dùng đơn vị chi phí giả định để minh họa, không phải bảng giá của nhà cung cấp:

- Mỗi môi trường full capacity có 8 instance.
- Mỗi instance có rate 0,10 credit/giờ.
- Một môi trường full capacity tốn \(8 \times 0,10 = 0,80\) credit/giờ.
- Thời gian Blue và Green cùng full capacity trước cutover: 4 giờ.
- Sau cutover, giữ Blue ở 25% capacity, tương đương 2 instance, trong 48 giờ.
- Chi phí routing/LB tăng thêm: 0,05 credit/giờ trong 52 giờ.

### 7.1. Tính phần chi phí tăng thêm

Trong 4 giờ overlap, Green là môi trường thứ hai:

\[
C_{overlap} = 8 \times 0,10 \times 4 = 3,20
\]

Sau cutover, giữ Blue ở 2 instance trong 48 giờ:

\[
C_{reserve} = 2 \times 0,10 \times 48 = 9,60
\]

Chi phí routing tăng thêm:

\[
C_{route} = 0,05 \times (4+48) = 2,60
\]

Tổng chi phí compute và routing tăng thêm:

\[
\Delta C = 3,20 + 9,60 + 2,60 = 15,40
\]

**15,40 credit**

Đây chỉ là ví dụ đơn giản để minh họa phương pháp. Chưa bao gồm database/cache capacity, storage, network, logs/traces, license, snapshot, data replication và công vận hành.

### 7.2. So sánh giữ Blue full capacity

Nếu giữ đủ 8 instance Blue trong 48 giờ:

\[
C_{reserve,full} = 8 \times 0,10 \times 48 = 38,40
\]

Tổng phần tăng thêm:

\[
\Delta C_{full} = 3,20 + 38,40 + 2,60 = 44,20
\]

Warm reserve 25% trong ví dụ tiết kiệm 28,80 credit compute so với giữ full capacity trong 48 giờ. Đổi lại, RTO sẽ dài hơn và cần chứng minh scale-up thành công.

### 7.3. Bảng so sánh

| Phương án | Compute overlap | Blue reserve 48h | Routing | Tổng minh họa |
| --- | ---: | ---: | ---: | ---: |
| Warm 25% | 3,20 | 9,60 | 2,60 | 15,40 |
| Hot 100% | 3,20 | 38,40 | 2,60 | 44,20 |
| Cold 0% compute | 3,20 | 0 | 2,60 | 5,80 |

Cold standby vẫn có thể tốn storage, snapshot, registry, backup, replication và chi phí khởi động khi rollback. Tổng 5,80 credit không đại diện cho toàn bộ chi phí cold standby.

## 8. Tính chi phí theo từng giai đoạn release

Chia release thành các giai đoạn để tránh tính trùng:

| Giai đoạn | Blue | Green | Chi phí tăng thêm chính |
| --- | --- | --- | --- |
| Provision | Full serving | Đang tạo | Compute/volume/image/automation của Green |
| Preflight/warm-up | Full serving | Warm/test | Compute, network, dependency load |
| Dual-run trước cutover | Full serving | Full candidate | Compute Green và shared dependency headroom |
| Traffic ramp | Giảm dần traffic | Tăng dần traffic | Routing, telemetry, capacity hai version |
| Post-cutover | Reserve | Full serving | Compute/storage của Blue reserve |
| Rollback xảy ra | Scale/enable lại | Drain/disable | Traffic shift, scale-up, warm-up, reconciliation |
| Window kết thúc | Retire | Full serving | Cleanup, snapshot retention, resource release |

### 8.1. Đừng nhầm traffic weight với capacity cost

Blue nhận 0% traffic không có nghĩa chi phí compute bằng 0. Nếu Blue vẫn có 8 VM đang chạy, compute vẫn bị tính dù CPU utilization thấp. Ngược lại, serverless hoặc autoscaled service có thể giảm chi phí khi không có request, nhưng minimum instances/provisioned concurrency vẫn có thể tạo chi phí.

### 8.2. Đo actual usage và provisioned capacity

Theo dõi riêng:

- Provisioned vCPU/memory/instance count.
- Actual CPU/memory utilization.
- Request/invocation và concurrency.
- Idle capacity.
- Storage/IOPS.
- Network egress.
- Database connection và replica utilization.

Chi phí thường gắn với resource được provision hoặc usage được tính bill, không đơn thuần với CPU utilization hiển thị trên dashboard.

## 9. Chi phí stateful dependency khi Blue và Green cùng chạy

Application pool có thể tách biệt nhưng stateful dependency thường dùng chung. Đây là nơi dễ bỏ sót chi phí và rủi ro.

### 9.1. Database dùng chung

Nếu cả hai version dùng chung database:

- Có thể cần tăng connection limit hoặc compute headroom.
- Hai version có thể tạo query pattern khác nhau.
- Migration phải backward-compatible.
- Connection pool của hai pool cộng dồn.
- Query mới có thể làm tăng CPU/IOPS.
- Không được để Green ghi schema mà Blue không đọc được nếu muốn rollback app.

Chi phí tăng thêm nên tính theo phần capacity database thực sự phải tăng, không nhân đôi toàn bộ database nếu vẫn dùng chung và không cần replica riêng.

### 9.2. Database riêng hoặc replica riêng

Nếu Green có database/replica riêng để thử nghiệm hoặc tách biệt:

- Tính compute, storage, IOPS và backup.
- Tính data replication/CDC.
- Tính network cross-zone/region.
- Tính lag và consistency monitoring.
- Tính thời gian bootstrap/snapshot restore.
- Xác định write ownership và cách reconcile khi cutover.

Không giả định hai database có thể nhận write độc lập rồi merge an toàn. Blue-Green database cần thiết kế replication, fencing và consistency riêng.

### 9.3. Cache

Hai version có thể chia sẻ cache hoặc dùng cache riêng. Nếu share, kiểm tra key/schema compatibility và cache stampede khi hai version warm-up. Nếu tách, tính thêm memory/node và thời gian preload.

### 9.4. Queue và event broker

Hai version có thể cùng consume hoặc publish event. Cần kiểm tra consumer group, duplicate processing, event schema và backlog. Nếu giữ worker Blue để rollback, nó có thể tiếp tục tiêu thụ queue; phải xác định version nào là consumer active và cách pause/drain an toàn.

## 10. Chi phí network, routing và observability

### 10.1. Network

Blue-Green có thể tăng network cost khi:

- Green tải artifact/image.
- Warm-up nạp cache/reference data.
- Database replication hoặc CDC chạy.
- Traffic đi qua gateway/service mesh.
- Blue và Green ở zone/region khác nhau.
- Log/trace được gửi từ hai pool.
- Snapshot/backup được copy.

Phân biệt traffic nội vùng và egress liên vùng/liên cloud. Network cost có thể vượt compute nếu warm-up hoặc replication truyền lượng dữ liệu lớn.

### 10.2. Routing

Tính phí theo:

- Load Balancer/gateway giờ hoạt động.
- Rule/listener/target group.
- Request count hoặc capacity unit.
- Data processed.
- Health check và cross-zone routing.

Một Load Balancer có thể dùng chung, nhưng cấu hình target/rule bổ sung vẫn có thể tạo phí hoặc làm tăng capacity requirement.

### 10.3. Observability

Trong thời gian dual-run, logs/traces có thể tăng gần theo tổng request của cả hai version cộng warm-up/synthetic traffic. Cần:

- Gắn release/version để tách candidate và stable.
- Sampling hợp lý nhưng vẫn giữ đủ evidence cho incident.
- Retention phù hợp rollback/audit window.
- Tránh metric label có cardinality cao.
- Tính phí ingest và query dashboard/alert.

Không giảm observability quá mức để tiết kiệm trong giai đoạn release rủi ro cao. Thiếu dữ liệu có thể kéo dài rollback window hoặc khiến không dám retire Blue.

## 11. License và chi phí môi trường song song

Một số phần mềm tính license theo:

- Số VM/host.
- CPU core/vCPU.
- Socket.
- Instance hoặc node.
- Môi trường production/non-production.
- Concurrent user hoặc throughput.

Blue-Green có thể làm tăng license trong thời gian overlap dù Green chưa nhận production traffic. Kiểm tra điều khoản license và quyền dùng staging/standby. Không giả định môi trường standby được miễn phí.

Nếu license theo host, việc giữ Blue full capacity có thể đắt hơn phần compute. Đưa license vào mô hình từ đầu để tránh ngân sách thiếu.

## 12. Chọn rollback window theo risk và chi phí

Rollback window dài giúp phát hiện lỗi trễ nhưng làm tăng chi phí giữ Blue. Window ngắn giảm chi phí nhưng có thể retire mất đường quay lại trước khi đủ bằng chứng.

Một cách chọn có hệ thống:

1. Phân loại release risk.
2. Liệt kê lỗi trễ có thể xuất hiện.
3. Xác định chu kỳ tải/nghiệp vụ cần quan sát.
4. Xác định minimum observation time và sample.
5. Xác định RTO/RPO.
6. Chọn hot/warm/cold reserve phù hợp RTO.
7. Tính chi phí từng phương án.
8. Chốt điều kiện giữ, scale down và retire Blue.

### 12.1. Risk class thấp

Thay đổi stateless, không thay schema và dễ route về version cũ có thể dùng rollback window ngắn hơn, nếu đã qua peak và sample đủ.

### 12.2. Risk class trung bình

Thay đổi query, cache, dependency hoặc config cần quan sát tải đại diện, kiểm tra error/latency và giữ Blue đủ để failback theo RTO.

### 12.3. Risk class cao

Payment, authorization, billing, data migration hoặc event semantics cần window bao phủ chu kỳ nghiệp vụ liên quan và có data reconciliation. Dù compute reserve đắt, retire Blue quá sớm có thể làm tăng thời gian phục hồi hoặc buộc phải roll-forward.

### 12.4. Không giữ Blue vô thời hạn

Đặt expiry/owner cho rollback reserve. Nếu cần giữ artifact cũ lâu dài, có thể giữ image/config/manifest và backup thay vì giữ full compute. Chuyển từ hot sang warm rồi cold khi rủi ro giảm và RTO cho phép.

## 13. Tối ưu chi phí mà vẫn đáp ứng RTO

Một số lựa chọn:

- Giảm Blue từ full capacity xuống warm reserve sau khi Green ổn định.
- Giữ một số instance warm và scale-up capacity đã được quota-reserve.
- Tách stateful dependency dùng chung khi tương thích và có capacity headroom.
- Dùng autoscaling với min capacity phù hợp.
- Giảm retention của log/trace trùng lặp nhưng giữ release evidence.
- Dừng synthetic/load generator sau khi gate hoàn tất.
- Xóa resource tạm sau khi rollback window hết.
- Dùng artifact immutable để không cần giữ toàn bộ VM.
- Lập lịch rollback window theo chu kỳ nghiệp vụ, tránh giữ dư thừa cuối tuần nếu không có traffic và risk phù hợp.
- Dùng reservation/commitment discount khi capacity standby tồn tại thường xuyên, sau khi kiểm tra điều khoản và mức sử dụng.

### 13.1. Cẩn thận với scale-to-zero

Scale-to-zero có thể giảm compute cost nhưng tăng RTO do cold start, image pull và dependency initialization. Nếu cần rollback trong vài phút, phải đo thời gian thực tế và tính cả quota/capacity.

### 13.2. Capacity reservation không đồng nghĩa instance luôn warm

Một số provider có thể giữ quota/capacity nhưng không giữ process, cache hoặc connection pool. Phân biệt:

- Capacity được bảo đảm.
- Compute instance đang chạy.
- Process đã sẵn sàng.
- Application đã warm.
- Target đã healthy trong LB.

Mỗi cấp có cost và RTO khác nhau.

## 14. Điều kiện kết thúc rollback window và retire Blue

Chỉ retire Blue khi các điều kiện đã định trước đạt:

- Green ổn định qua observation window.
- Minimum sample size đạt cho các route/operation quan trọng.
- Peak/batch/cron window cần thiết đã qua.
- SLI/SLO và business guardrail đạt.
- Không có incident hoặc data reconciliation đang mở.
- Event/queue/backlog đã được xử lý theo policy.
- Schema/config đã qua giai đoạn cần backward compatibility.
- Release owner chấp thuận kết thúc rollback window.
- Artifact/config/manifest/backup cần thiết vẫn được giữ theo retention policy.

Retire Blue có thể gồm deregister target, drain connection, stop compute, xóa ephemeral volume và giữ snapshot/artifact theo policy. Trước khi xóa, xác minh Blue không còn là consumer, writer hoặc dependency của job nền.

### 14.1. Sau khi retire, rollback có thể đổi thành roll-forward

Nếu Blue đã bị xóa hoặc schema không còn tương thích, phục hồi có thể cần dựng lại từ artifact/config hoặc triển khai forward fix. Cập nhật runbook để phản ánh thay đổi này; không ghi rollback RTO như lúc Blue còn hot.

### 14.2. Giữ bằng chứng sau khi xóa compute

Giữ release manifest, image digest, config revision, migration state, test report, deployment event và snapshot cần thiết. Không giữ secret value trong artifact hoặc log. Retention phải tuân theo policy bảo mật và dữ liệu.

## 15. Ví dụ bảng tính chi phí Blue-Green

Có thể lập spreadsheet với các cột:

| Resource | Blue overlap | Green overlap | Blue reserve | Đơn giá | Số giờ | Chi phí tăng thêm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| App instances | 8 | 8 | 2 | 0,10/instance-hour | Theo phase | Tính theo số lượng × rate × giờ |
| LB/routing | Dùng chung | Rule/target bổ sung | Giữ route rollback | 0,05/hour | 52 | 2,60 |
| Database headroom | Shared | Tải tăng trong dual-run | Theo mức tải | Theo provider | Theo phase | Delta so với baseline |
| Cache | Shared hoặc riêng | Warm candidate | Có thể giảm reserve | Theo node/GB-hour | Theo phase | Delta |
| Network | Image/warm-up | Replication/traffic | Snapshot/standby | Theo GB | Theo usage | Delta |
| Logs/traces | Stable | Candidate | Retention rollback | Theo ingest/GB | Theo phase | Delta |
| License | Host/core | Host/core | Host/core standby | Theo hợp đồng | Theo phase | Delta |

Tách sheet hoặc nhóm dữ liệu theo:

- Resource inventory.
- Unit price và billing unit.
- Phase duration.
- Capacity profile.
- Rollback window.
- Cost baseline.
- Incremental cost.
- RTO measurement.
- Actual vs forecast.

Không đưa giá giả định vào ngân sách chính thức. Lấy rate từ billing export/pricing contract của đúng region và loại resource.

## 16. Runbook lập kế hoạch capacity và chi phí

### Trước release

- Ghi capacity Blue hiện tại và capacity Green mục tiêu.
- Xác định overlap duration dự kiến.
- Xác định rollback window và lý do.
- Chọn hot/warm/cold reserve theo RTO.
- Kiểm tra quota và khả năng scale-up.
- Liệt kê stateful dependency dùng chung/riêng.
- Tính compute, storage, network, routing, observability và license.
- Xác định owner và điều kiện retire.
- Ghi baseline cost và incremental budget.

### Trong release

1. Ghi actual resource count và provisioned capacity.
2. Theo dõi thời gian provision, warm-up và validation.
3. Ghi traffic weight theo từng bước.
4. Theo dõi cost/usage của Blue và Green.
5. Xác nhận capacity Blue còn đủ cho rollback target.
6. Nếu lỗi, đo thời gian scale-up/route/verify.
7. Nếu stable, chuyển Blue về reserve đã phê duyệt.

### Khi rollback

- Dừng traffic ramp.
- Xác minh Blue artifact/config/schema tương thích.
- Scale Blue theo capacity cần thiết.
- Warm-up và chờ health check.
- Chuyển traffic về Blue.
- Reconcile data/event/side effect.
- Ghi actual RTO và cost phát sinh.
- Không retire Green cho đến khi incident được kiểm soát.

### Khi kết thúc window

- Kiểm tra mọi gate và owner approval.
- Xác nhận không còn request, worker hoặc queue consumer cần Blue.
- Deregister/drain Blue.
- Dừng compute và giải phóng resource không còn cần.
- Giữ artifact, manifest, config metadata và evidence theo retention.
- Cập nhật chi phí thực tế và giả định cho release sau.

## 17. Bài thực hành: chọn mức reserve và tính chi phí rollback

### Mục tiêu

- Tính chi phí overlap và rollback window.
- So sánh hot, warm và cold standby.
- Liên hệ reserve capacity với RTO.
- Tính chi phí stateful dependency và routing.
- Xác định thời điểm retire Blue.
- Đối chiếu forecast với actual cost trong một lần diễn tập.

### Điều kiện lab

- Kubernetes cluster sandbox hoặc cloud account thử nghiệm.
- Blue/Green deployment riêng biệt.
- Metrics cho instance/Pod count, CPU/memory, latency và readiness.
- Billing estimate hoặc đơn giá giả định của lab.
- Database/cache sandbox có thể dùng chung hoặc tách riêng.
- Load Balancer/gateway có weighted routing.
- Không thay đổi capacity production trong lab.

### Thực hành A — Lập baseline

1. Ghi số instance/Pod và resource request của Blue.
2. Ước tính compute cost mỗi giờ.
3. Ghi storage, LB, database/cache và observability baseline.
4. Chọn Green capacity mục tiêu.
5. Ghi thời gian provision và warm-up dự kiến.

### Thực hành B — Tính ba mức reserve

1. Tính overlap khi Blue và Green cùng full capacity.
2. Tính Blue hot reserve 100%.
3. Tính Blue warm reserve 25% hoặc mức lab chọn.
4. Tính Blue cold reserve 0% compute nhưng giữ artifact/config/storage.
5. Cộng routing, network, database/cache và observability delta.
6. So sánh incremental cost của từng phương án.

### Thực hành C — Đo RTO

1. Để Blue ở hot reserve và giả lập rollback.
2. Đo thời gian từ alert đến khi request mới đi về Blue và SLI phục hồi.
3. Giảm Blue xuống warm reserve.
4. Scale-up và lặp lại diễn tập.
5. Thử cold start trong môi trường lab.
6. So sánh p95/p99 recovery time với RTO mục tiêu.
7. Nếu không đạt RTO, tăng reserve hoặc thay đổi capacity strategy.

### Thực hành D — Xác định rollback window

1. Chọn release risk class.
2. Xác định peak window và chu kỳ batch/queue.
3. Đặt minimum observation time và sample size.
4. Mô phỏng lỗi trễ sau cutover.
5. Xác định window có đủ phát hiện lỗi không.
6. Điều chỉnh thời gian giữ Blue và tính lại cost.

### Thực hành E — Retire và đối chiếu chi phí

1. Xác nhận gate hoàn tất.
2. Drain và deregister Blue.
3. Dừng compute nhưng giữ artifact/snapshot theo policy.
4. Đối chiếu actual usage với forecast.
5. Ghi khoản tăng thêm do network, logs, DB headroom hoặc license.
6. Cập nhật mô hình cho release tiếp theo.

### Nhật ký lab

| Phương án | Blue reserve | Rollback RTO đo được | Chi phí tăng thêm | Đạt mục tiêu? |
| --- | --- | --- | --- | --- |
| Hot | 100% | Đo trong lab | Cao | Đánh giá theo RTO |
| Warm | 25% (ví dụ) | Gồm scale-up/warm-up | Trung bình | Đánh giá theo RTO |
| Cold | 0% compute | Gồm provision/start/warm | Thấp hơn | Đánh giá theo RTO |
| Retired | 0% runtime | Cần redeploy/rebuild | Thấp nhất sau window | Không còn rollback nhanh |

Không điền RTO hoặc cost bằng số giả định vào kết quả lab. Ghi actual timestamps, provider bill/estimate, resource count, traffic và metric evidence.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi Blue-Green luôn tốn gấp đôi | Ước tính sai do không phân chia phase/shared resource | Tính incremental cost theo từng giai đoạn |
| Chỉ tính compute | Thiếu DB, network, LB, logs, license và storage | Lập inventory đầy đủ |
| Coi 0% traffic là 0 cost | Blue vẫn có instance/disk/license provisioned | Dùng billing unit và resource count |
| Scale Blue xuống thấp nhưng yêu cầu RTO rất ngắn | Không kịp phục hồi | Đo scale-up/warm-up p95/p99 |
| Không kiểm tra quota | Scale-up rollback bị từ chối | Kiểm tra và reserve quota/capacity |
| Chọn rollback window tùy ý | Giữ quá lâu hoặc retire quá sớm | Gắn với risk, sample và chu kỳ nghiệp vụ |
| Chỉ chờ đủ giờ mà không xét sample | Thiếu bằng chứng | Dùng cả time và sample gate |
| Nhân đôi database không cần thiết | Tăng chi phí và consistency risk | Phân biệt shared dependency và isolated copy |
| Dùng chung DB nhưng không tính tải | Candidate làm quá tải database | Capacity headroom và query monitoring |
| Không tính network replication | Bill vượt forecast | Đo GB và đường truyền thực tế |
| Giữ Blue nhưng không kiểm tra data compatibility | Rollback app không đọc được dữ liệu Green | Expand–Migrate–Contract và compatibility test |
| Retire Blue khi queue còn xử lý | Mất worker/consumer hoặc khó replay | Drain và reconcile queue trước |
| Giữ full Blue vô thời hạn | Chi phí dự phòng không có điểm kết thúc | Owner, expiry và retire criteria |
| Xóa Blue mà không giữ release evidence | Khó tái lập hoặc điều tra | Giữ digest, manifest, config và reports |
| Dùng CPU utilization làm cost duy nhất | Bỏ sót provisioned capacity và license | Đối chiếu provider bill và allocation model |

## 19. Tự kiểm tra kiến thức

1. Phân biệt baseline cost, overlap cost và rollback reserve cost.
2. Vì sao không nên mặc định Blue-Green làm mọi thành phần hạ tầng tăng gấp đôi?
3. Khi nào nên giữ Blue ở hot standby?
4. Warm standby cần đo những gì để chứng minh đáp ứng RTO?
5. Vì sao cold standby không thể được xem là rollback nhanh nếu chưa diễn tập?
6. Những thành phần nào cần có trong mô hình chi phí ngoài compute?
7. Tại sao traffic weight bằng 0 không có nghĩa chi phí Blue bằng 0?
8. Rollback window cần bao phủ những chu kỳ nghiệp vụ nào?
9. Minimum observation time và minimum sample size có vai trò gì?
10. Vì sao database dùng chung vẫn có thể tăng chi phí khi chạy hai version?
11. Khi nào cần tính chi phí database replica và data replication riêng?
12. Vì sao scale-to-zero có thể giảm bill nhưng làm tăng RTO?
13. Những điều kiện nào phải đạt trước khi retire Blue?
14. Sau khi retire Blue, hướng phục hồi có thể thay đổi thế nào?

**Gợi ý đối chiếu:** (1) một là chi phí môi trường chính, một là chi phí chạy song song trước cutover, một là chi phí giữ môi trường cũ sau cutover; (2) database, storage, queue và monitoring có thể dùng chung; (3) khi RTO ngắn, scale-up không kịp hoặc quota/capacity không chắc chắn; (4) scale-up, startup, warm-up, readiness, routing và verify; (5) thời gian provision và dependency recovery chưa được đo; (6) storage, network, LB, database/cache, queue, observability, license và operations; (7) instance/disk/license vẫn được provision; (8) peak, batch, billing, queue, attribution và consistency; (9) bảo đảm cả chu kỳ quan sát lẫn lượng bằng chứng; (10) connection, query load và capacity headroom cộng dồn; (11) khi cần tách state hoặc tăng resilience/replication; (12) cold start và provisioning làm kéo dài recovery; (13) gate, sample, business reconciliation, queue, compatibility và approval; (14) có thể phải redeploy hoặc roll-forward thay vì failback tức thời.

---

**Nguyên tắc vận hành:** tính chi phí Blue-Green theo từng giai đoạn và phần tài nguyên thực sự tăng thêm. Chọn mức Blue reserve từ RTO đã đo, chọn rollback window theo risk và chu kỳ nghiệp vụ, rồi chỉ retire khi đủ sample, thời gian quan sát, compatibility và owner approval. Tiết kiệm compute bằng cách scale down chỉ có ý nghĩa khi thời gian scale-up vẫn đáp ứng mục tiêu phục hồi.
