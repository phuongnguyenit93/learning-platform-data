# Phối hợp tự động mở rộng quy mô với các bước tăng lưu lượng

Khi triển khai theo Canary hoặc Blue-Green, đội phát hành thường tăng dần tỷ lệ traffic tới phiên bản mới. Nếu traffic tăng nhanh hơn khả năng mở rộng của nhóm máy hoặc function, phiên bản mới có thể quá tải ngay cả khi code không có lỗi. Ngược lại, nếu autoscaler chỉ phản ứng sau khi tải tăng, độ trễ đo metric, tạo Pod/VM, tải image và warm-up có thể khiến hệ thống vi phạm SLO trước khi capacity mới sẵn sàng.

Bài học này thuộc chương **Năng lực và chi phí** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ phối hợp autoscaling với các bước traffic ramp, ước lượng capacity theo tải và SLO, tính độ trễ scale-out, pre-scale nhóm candidate, thiết lập gate giữa các bước tăng traffic, kiểm soát scale-down và chi phí trên Kubernetes hoặc cloud.

## 1. Vì sao autoscaling phải phối hợp với traffic ramp?

Traffic ramp là quá trình tăng dần phần lưu lượng được gửi tới phiên bản mới. Autoscaling là quá trình tăng hoặc giảm số instance/replica/concurrency dựa trên tải hoặc lịch dự báo. Hai cơ chế có mục tiêu khác nhau nhưng ảnh hưởng trực tiếp tới nhau:

- Traffic ramp quyết định tải nào được chuyển tới candidate và vào thời điểm nào.
- Autoscaler quyết định cần bao nhiêu capacity để xử lý tải đó.
- Health gate xác nhận candidate có đủ instance Ready và hoạt động đúng.
- Load balancer/gateway quyết định traffic thực tế được phân phối tới backend nào.
- Cluster/VM provisioning cung cấp hạ tầng để chạy capacity mới.

Nếu traffic được tăng trước khi candidate scale-out và warm-up xong, latency và error rate có thể tăng đột ngột. Nếu scale-out quá sớm hoặc quá nhiều, chi phí tăng và tài nguyên có thể bị bỏ không. Mục tiêu là **capacity sẵn sàng trước hoặc đồng thời với mỗi bước tăng traffic**, có đủ headroom và có thể dừng tăng khi các tín hiệu không đạt.

### Hai vòng điều khiển cần phối hợp

~~~text
             Release controller
                    |
             Traffic ramp step
                    |
                    v
             Traffic router
                    |
                    v
             Candidate workload
                    |
          +---------+----------+
          |                    |
          v                    v
      Load metrics         Health / SLO
          |                    |
          v                    v
       Autoscaler         Promotion gate
          |                    |
          v                    |
    Add/remove capacity         |
          |                    |
          +------ Ready -------+
                    |
                    v
             Next traffic step
~~~

Autoscaler có thể tăng số replica nhưng release controller vẫn cần quyết định có mở thêm traffic hay không. Ngược lại, release controller không nên tăng traffic chỉ vì số replica mong muốn đã tăng; phải chờ instance thực sự Ready, warm và có đủ capacity.

## 2. Phân biệt các loại autoscaling

Autoscaling có thể diễn ra ở nhiều lớp. Tăng số Pod không đồng nghĩa cluster có đủ node; tăng số VM không đồng nghĩa load balancer đã đưa máy vào backend pool.

| Lớp | Đối tượng được mở rộng | Cơ chế thường gặp | Độ trễ cần tính |
| --- | --- | --- | --- |
| Application/workload | Pod, container hoặc worker replica | Kubernetes HPA, KEDA, custom controller | Metrics, scheduling, startup, readiness |
| Node/compute | Node, VM hoặc instance group | Cluster Autoscaler, cloud Auto Scaling Group | Provision VM, boot, join cluster, image/cache |
| Serverless concurrency | Số invocation chạy đồng thời | Platform-managed concurrency, provisioned concurrency | Concurrency allocation, cold start, event polling |
| Database/cache | Connection, read replica, shard hoặc capacity tier | Provider autoscaling hoặc điều chỉnh có kế hoạch | Replication, warm-up, rebalancing |
| Traffic routing | Backend weight, target pool hoặc region | Gateway, load balancer, service mesh | Control-plane propagation, connection draining |

Một rollout có thể bị giới hạn bởi bất kỳ lớp nào. Ví dụ HPA tăng từ 4 lên 10 Pod nhưng cluster không có node trống; Pod mới ở trạng thái Pending cho tới khi Cluster Autoscaler tạo node. Nếu node mất vài phút để boot, tăng traffic ngay sẽ khiến candidate thiếu capacity trong khoảng đó.

### Horizontal và vertical scaling

- **Horizontal scaling:** thêm/bớt Pod, VM hoặc worker. Đây là cách thường dùng để hấp thụ traffic ramp.
- **Vertical scaling:** tăng CPU/memory cho instance hiện tại. Có thể cần restart hoặc thay node/VM và không phải lúc nào cũng diễn ra nhanh.
- **Predictive/scheduled scaling:** chuẩn bị capacity trước thời điểm dự kiến có tải hoặc release.

Không coi vertical scaling là thay thế trực tiếp cho horizontal scaling. Một instance lớn hơn vẫn có giới hạn throughput, connection và failure domain.

## 3. Mô hình capacity theo traffic share

Để phối hợp traffic ramp, cần ước lượng tải candidate sẽ nhận ở mỗi bước. Ký hiệu:

- \(\lambda\): tổng tốc độ request tới service, tính bằng request/giây.
- \(p\): tỷ lệ traffic được route tới candidate, từ 0 đến 1.
- \(\lambda_c\): tải dự kiến của candidate.
- \(q_{SLO}\): throughput bền vững của một instance khi vẫn đạt SLO.
- \(m\): phần headroom dự phòng.

Tải candidate:

\[
\lambda_c = \lambda \times p
\]

Số instance cơ sở:

\[
N_{base} = \left\lceil \frac{\lambda_c}{q_{SLO}} \right\rceil
\]

Số instance đã cộng headroom:

\[
N_{target} = \left\lceil N_{base} \times (1+m) \right\rceil
\]

Trong công thức, \(q_{SLO}\) phải được đo bằng load test hoặc production baseline tại mức latency/error mục tiêu. Không lấy throughput cực đại trong benchmark ngắn làm capacity an toàn. Headroom có thể bao gồm burst, biến động request mix, retry và sai số dự báo; không cộng trùng nếu \(q_{SLO}\) đã được định nghĩa với headroom.

### Ví dụ đơn giản

Giả sử service nhận 10.000 request/giây. Một instance candidate xử lý ổn định 400 request/giây trong giới hạn SLO. Nhóm đặt thêm 25% headroom.

| Traffic candidate | Tải candidate | Instance cơ sở | Instance mục tiêu có headroom |
| ---: | ---: | ---: | ---: |
| 5% | 500 req/s | 2 | 3 |
| 20% | 2.000 req/s | 5 | 7 |
| 50% | 5.000 req/s | 13 | 17 |
| 100% | 10.000 req/s | 25 | 32 |

Các số đã làm tròn lên. Đây là mô hình ước lượng để lập kế hoạch, không phải sizing production cuối cùng. Thực tế cần xét request mix, concurrency, cache hit ratio, dependency latency, vùng địa lý và giới hạn của từng instance.

### Công suất không chia đều tuyệt đối

Traffic weight 20% không đảm bảo candidate luôn nhận đúng 20% request hoặc 20% chi phí xử lý. Sai lệch có thể do:

- Sticky session hoặc consistent hashing.
- Request có thời gian xử lý và payload khác nhau.
- Một số tenant tạo tải cao hơn phần còn lại.
- Long-lived connection, WebSocket hoặc gRPC.
- Retry dồn vào candidate.
- Traffic theo region/zone không đồng đều.

Do đó, đo traffic và saturation thực tế theo release/target group. Không chỉ suy ra tải từ weight cấu hình.

## 4. Capacity theo concurrency và thời gian xử lý

Với API, worker và serverless function, số request đồng thời có thể quan trọng hơn RPS đơn thuần. Theo định luật Little:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang ở trong hệ thống (in-flight concurrency).
- \(\lambda\): tốc độ request đến.
- \(W\): thời gian xử lý trung bình, tính bằng giây.

Ví dụ candidate nhận 2.000 req/s và thời gian xử lý trung bình 0,15 giây:

\[
L = 2.000 \times 0,15 = 300
\]

Candidate cần khả năng xử lý khoảng 300 request đồng thời ở mức trung bình. Đỉnh tải, tail latency và thời gian chờ dependency có thể làm concurrency thực tế cao hơn.

Với serverless function, concurrency cần thiết thường được ước lượng từ invocation rate nhân với duration trung bình. Với queue worker, cần xét batch size, thời gian xử lý mỗi message, số worker và tốc độ message đến.

Không sizing chỉ dựa vào CPU. Một function có CPU thấp vẫn có thể bị giới hạn bởi connection pool, memory, file descriptor, rate limit hoặc concurrency quota.

## 5. Độ trễ scale-out và lý do cần pre-scale

Autoscaler không tạo capacity tức thì. Thời gian từ lúc metric phát hiện tải tới lúc instance mới phục vụ được traffic gồm nhiều bước:

1. Thu thập metric và chờ cửa sổ đo.
2. Controller tính toán desired capacity.
3. Scheduler tìm node hoặc cloud control plane yêu cầu VM.
4. Node/VM boot, cấu hình network và đăng ký vào cluster.
5. Pod/container được schedule.
6. Image được pull và process khởi động.
7. Ứng dụng load config/secret, kết nối dependency và warm-up.
8. Readiness/health check đạt và router đưa instance vào backend.

Tổng thời gian:

\[
T_{ready} =
T_{metric} + T_{decision} + T_{provision} +
T_{startup} + T_{warmup} + T_{routing}
\]

Các thành phần có thể chồng lấp một phần, nhưng phép cộng giúp lập ngân sách bảo thủ. Đo p50 và p95 scale-out time trong môi trường thật; không chỉ dùng thời gian boot lý tưởng.

### Nguyên tắc pre-scale

Nếu traffic step tiếp theo cần 12 instance nhưng hiện chỉ có 7 instance Ready, hãy yêu cầu scale-out trước khi tăng weight. Chờ tới khi đủ instance Ready, warm-up hoàn tất và metric ổn định rồi mới mở bước tiếp theo.

Pre-scale đặc biệt hữu ích khi:

- Cluster Autoscaler phải tạo node mới.
- VM cần tải image lớn hoặc chạy initialization lâu.
- Function có cold start cao.
- Candidate cần warm cache hoặc tạo connection pool.
- Traffic ramp có thời điểm đã lên lịch.
- Rollback cần giữ nhóm stable có đủ capacity.

Không dùng trạng thái desired replicas làm bằng chứng đã có capacity. Phải kiểm tra Ready/Available instance và backend health thực tế.

## 6. Tách autoscaling của Stable và Candidate

Trong Canary hoặc Blue-Green, nên có thể quan sát và điều chỉnh capacity của từng nhóm riêng. Nếu stable và candidate dùng chung một autoscaling target hoặc metric tổng hợp, autoscaler có thể không nhận ra candidate đang thiếu capacity.

Ví dụ:

| Pool | Vai trò | Tín hiệu scale chính | Cần theo dõi riêng |
| --- | --- | --- | --- |
| Stable | Phục vụ traffic hiện tại và rollback | RPS/Pod, CPU, concurrency, latency | Headroom để nhận lại traffic |
| Candidate | Nhận traffic ramp | RPS/instance, in-flight, CPU, queue lag | Desired/Ready count, error và saturation |
| Shared dependency | Phục vụ cả hai pool | Connection, query latency, queue depth | Tổng tải từ stable + candidate |

Nếu candidate chỉ nhận 5% traffic, metric CPU trung bình toàn service có thể vẫn thấp dù một số candidate instance đã bão hòa. Gắn label release, pool, region và route vào metric để quan sát đúng.

### Không dùng metric tổng để quyết định promote

Giả sử stable nhận 95% traffic và hoạt động tốt, candidate nhận 5% nhưng trả lỗi 20%. Error rate toàn service có thể vẫn nhỏ và che giấu regression. Gate phải phân tích candidate riêng, đồng thời theo dõi tác động lên shared dependency.

## 7. Phối hợp HPA với traffic ramp trên Kubernetes

HorizontalPodAutoscaler (HPA) điều chỉnh số replica của workload dựa trên resource metrics hoặc custom/external metrics. HPA có thể giúp candidate scale theo CPU, memory hoặc metric như request rate và queue depth nếu hệ thống metrics cung cấp.

### Ví dụ HPA riêng cho candidate

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-canary
  namespace: checkout
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-canary
  minReplicas: 3
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

Ví dụ đặt tối thiểu 3 replica để candidate có capacity warm trước khi nhận traffic, scale-up nhanh và scale-down thận trọng. Giá trị thực tế phải dựa trên load test, resource requests, cluster quota và khả năng chịu tải của dependency.

### CPU utilization phụ thuộc requests

HPA target CPU utilization được tính tương quan với CPU requests của container. Nếu requests đặt quá cao, utilization có thể thấp và HPA scale chậm; nếu requests quá thấp, HPA có thể scale liên tục dù CPU tuyệt đối chưa cao. Đặt requests gần với nhu cầu thực tế và kiểm tra metric theo Pod.

CPU không phải tín hiệu duy nhất. Với API I/O-bound, requests per second per Pod, in-flight requests hoặc queue depth có thể phản ánh tải tốt hơn. Dùng custom/external metrics khi đã có pipeline metric đáng tin cậy.

### HPA và RollingUpdate

HPA scale Deployment trong khi Deployment controller đang thay ReplicaSet. Số replica mong muốn có thể thay đổi đồng thời với maxSurge. Vì vậy, tổng Pod thực tế trong rollout có thể lớn hơn số replica do HPA yêu cầu. Tính capacity theo desired replicas hiện tại cộng surge và Pod terminating còn tiêu thụ tài nguyên.

### HPA và Canary riêng

Nếu stable và canary là hai Deployment, tạo HPA riêng cho từng Deployment. Điều này giúp candidate scale theo tải của chính nó và stable giữ headroom riêng. Không để HPA của candidate thay đổi replicas của stable hoặc dùng cùng một target ngoài ý muốn.

## 8. Phối hợp KEDA và autoscaling theo queue

Với worker xử lý queue/event, CPU có thể không phản ánh backlog đủ nhanh. KEDA có thể scale workload dựa trên external event source như queue length, lag hoặc metric tương ứng.

Các tín hiệu quan trọng:

- Queue depth.
- Oldest message age.
- Consumer lag hoặc stream offset lag.
- Arrival rate và completion rate.
- Thời gian xử lý trung bình mỗi message.
- Retry rate và DLQ.
- Concurrency và giới hạn downstream.

### Không scale worker chỉ theo queue depth

Queue depth lớn có thể do batch đã được lên lịch; tăng worker đột ngột có thể làm database quá tải. Kết hợp queue depth với oldest age, completion rate và dependency headroom.

Trong lúc đổi phiên bản worker:

- Giữ schema message tương thích giữa worker cũ/mới.
- Tách consumer group/target nếu cần quan sát candidate.
- Kiểm soát concurrency để tránh xử lý trùng hoặc vượt quota.
- Dùng idempotency cho message retry.
- Không scale-down worker khi đang có message in-flight chưa được xử lý an toàn.

Scale-to-zero giúp tiết kiệm khi queue rỗng nhưng có cold-start delay. Trong traffic ramp cần latency chặt, đặt minReplica hoặc warm pool phù hợp.

## 9. Autoscaling cho VM và cloud Auto Scaling Group

Với VM/server, autoscaling thường tăng số instance trong một Auto Scaling Group (ASG), Managed Instance Group hoặc scale set.

Các kiểu policy phổ biến:

- **Target tracking:** giữ một metric gần target, ví dụ CPU hoặc request count per instance.
- **Step scaling:** tăng số instance theo các ngưỡng metric.
- **Scheduled scaling:** tăng capacity trước thời điểm release hoặc traffic peak đã biết.
- **Predictive scaling:** dự báo pattern tải và chuẩn bị capacity trước.

### Gắn autoscaling với từng backend pool

Trong Blue-Green, Blue và Green nên có capacity policy riêng hoặc nhóm compute riêng. Khi Green chưa nhận traffic, đặt min capacity đủ cho smoke test và warm-up. Trước cutover, scale Green tới mức có thể nhận traffic mục tiêu. Sau cutover, giữ Blue ở mức standby đủ đáp ứng RTO rollback đã cam kết.

Trong Canary, candidate ASG nên scale theo metric riêng của candidate. Nếu cả hai nhóm cùng nằm trong một ASG và không phân biệt release, việc scale có thể thêm máy vào sai pool hoặc làm mất khả năng đo riêng.

### Instance warm-up và cooldown

Cloud autoscaling có thể hỗ trợ thời gian warm-up/cooldown để tránh đánh giá instance mới như thể đã phục vụ đầy đủ ngay lập tức. Cần cấu hình phù hợp với thời gian boot, application initialization và health check.

Không đặt cooldown dài đến mức ngăn scale-out khi tải tăng nhanh. Không đặt quá ngắn khiến controller liên tục thêm/bớt instance theo metric nhiễu.

### Scale node và scale application là hai việc khác nhau

Nếu ASG thêm VM nhưng application chưa cài, chưa join cluster hoặc chưa healthy, capacity phục vụ vẫn chưa tăng. Nếu Pod scale-up nhưng không có node, Pod vẫn Pending. Dashboard cần hiển thị cả:

- Desired/Ready application replicas.
- Pending Pod và scheduling failure.
- Desired/InService/Healthy VM.
- Node allocatable capacity.
- Backend target health.

## 10. Serverless concurrency khi tăng traffic

Function serverless có thể scale concurrency tự động, nhưng tốc độ và giới hạn phụ thuộc provider, trigger và cấu hình. Khi traffic ramp:

- Kiểm tra account/function concurrency quota.
- Đặt reserved concurrency để giới hạn blast radius hoặc bảo vệ dependency.
- Dùng provisioned concurrency/warm instances nếu cần giảm cold start.
- Với queue trigger, điều chỉnh batch size, maximum concurrency và polling/scaling behavior.
- Kiểm tra function timeout, memory, duration và downstream connection limit.
- Theo dõi throttles, concurrent executions, iterator age/queue age và retry.

Nếu candidate dùng weighted alias, traffic weight không đảm bảo concurrency luôn tăng tuyến tính. Invocation duration của v2 có thể dài hơn v1, làm concurrency tăng nhanh hơn dự kiến.

### Ước lượng concurrency

Với candidate nhận \(\lambda_c\) invocation/giây và duration trung bình \(d\) giây:

\[
C_{avg} \approx \lambda_c \times d
\]

Ví dụ candidate nhận 300 invocation/giây, duration trung bình 0,4 giây:

\[
C_{avg} \approx 300 \times 0,4 = 120
\]

Đây là concurrency trung bình ước lượng. Để sizing cần xét p95 duration, burst, retry và concurrency quota. Nếu v2 tăng duration gấp đôi, concurrency cần thiết có thể tăng gần gấp đôi dù invocation rate không đổi.

## 11. Thiết kế các bước traffic ramp

Các mức 1%, 5%, 10%, 25%, 50% và 100% là ví dụ thường gặp, không phải lịch bắt buộc. Mỗi bước cần được chọn theo traffic volume, mức rủi ro, capacity candidate và thời gian đủ mẫu.

Một quy trình:

1. Xác định baseline và SLO.
2. Ước lượng capacity cho từng traffic step.
3. Pre-scale candidate tới capacity mục tiêu của bước tiếp theo.
4. Chờ instance Ready, health check đạt và warm-up hoàn tất.
5. Chuyển traffic theo tỷ lệ đã định.
6. Chờ soak window và đủ số request/job để đánh giá.
7. Kiểm tra candidate metrics và shared dependency.
8. Promote bước tiếp theo, giữ nguyên, pause hoặc rollback.

### Bảng ramp minh họa

| Bước | Candidate traffic | Gate capacity trước khi chuyển | Gate sau chuyển |
| --- | ---: | --- | --- |
| 0 | 0% | Candidate được dựng, smoke test và warm-up | Không nhận production traffic |
| 1 | 1–5% | Đủ instance Ready cho tải dự kiến và burst nhỏ | Error/latency, saturation và business journey đạt |
| 2 | 10–20% | Autoscaler ổn định, backend healthy, dependency còn headroom | Đủ mẫu, queue/connection không tăng bất thường |
| 3 | 25–50% | Capacity đã pre-scale cho bước tiếp theo | SLO và data correctness đạt qua soak window |
| 4 | 75–100% | Candidate đủ capacity nhận tải đầy đủ | Theo dõi sau promote và giữ rollback capacity |

Không tăng tỷ lệ chỉ vì hết một khoảng thời gian cố định. Nếu traffic quá thấp để có đủ mẫu, tiếp tục quan sát hoặc dùng synthetic test phù hợp; không coi “không thấy lỗi” là bằng chứng candidate an toàn.

## 12. Đặt gate giữa capacity và traffic

Trước mỗi lần tăng traffic, kiểm tra hai nhóm điều kiện:

### Gate trước khi tăng traffic

- Desired capacity của candidate đủ cho bước tiếp theo.
- Ready/healthy capacity thực tế đạt yêu cầu.
- Pod/VM mới đã warm và được router nhận diện.
- Autoscaler không bị chặn bởi quota, maxReplicas hoặc node shortage.
- Shared dependency còn headroom.
- Stable pool còn capacity để tiếp tục phục vụ phần traffic chưa chuyển.
- Rollback pool còn đủ capacity theo RTO.

### Gate sau khi tăng traffic

- Candidate error rate/timeout trong ngưỡng.
- p95/p99 latency đạt SLO.
- CPU, memory, throttling và connection pool ổn định.
- Queue age/lag không tăng liên tục.
- Business success rate và data invariants đạt.
- Autoscaler không dao động liên tục hoặc scale chạm max.
- Cost/instance count nằm trong budget của release.

Nếu gate không đạt, pause traffic ramp. Có thể giữ tỷ lệ hiện tại trong lúc điều tra, scale thêm nếu chỉ thiếu capacity, hoặc rollback nếu lỗi do regression/behavior.

### Phân biệt thiếu capacity và lỗi code

| Dấu hiệu | Có thể là thiếu capacity | Có thể là regression |
| --- | --- | --- |
| CPU/concurrency | Cao, tăng theo traffic | Có thể bình thường |
| Queue age | Tăng vì consumer không theo kịp | Có thể tăng do handler lỗi |
| Latency | Tăng khi saturation cao | Tăng dù resource còn headroom |
| Error | Timeout/throttling/resource exhaustion | Business error, validation hoặc exception mới |
| Scale-out | Thêm capacity cải thiện rõ | Thêm capacity không sửa lỗi |
| So sánh v1/v2 | Cả hai có thể cùng bị ảnh hưởng khi dependency quá tải | Chỉ v2 xấu hơn ở cùng điều kiện |

Không tự động tăng capacity khi candidate có lỗi logic. Scale-out có thể khuếch đại số side effect sai và tăng chi phí.

## 13. Tăng traffic theo khả năng xử lý, không chỉ theo phần trăm

Một bước tăng từ 5% lên 10% không luôn là bước nhỏ. Nếu tổng traffic tăng theo giờ cao điểm cùng lúc, tải candidate có thể tăng nhiều hơn gấp đôi. Hãy tính tải tuyệt đối:

\[
\lambda_{candidate,next} =
\lambda_{total,forecast} \times p_{next}
\]

Ví dụ tổng traffic dự báo tăng từ 10.000 lên 16.000 req/s. Tăng candidate từ 10% lên 20% làm tải candidate tăng từ 1.000 lên 3.200 req/s, tức 3,2 lần, không phải 2 lần.

Traffic ramp cần xét forecast và burst. Nếu đang trong giờ cao điểm hoặc có campaign, tăng phần trăm nhỏ vẫn có thể tạo tải tuyệt đối lớn.

### Giới hạn bước tăng

Có thể đặt:

- Max absolute RPS increment mỗi bước.
- Max concurrency increment.
- Max queue arrival rate.
- Max CPU/utilization target.
- Max percentage weight increment.
- Max duration trong trạng thái thiếu capacity.

Release controller có thể từ chối bước traffic mới nếu candidate chưa đạt capacity hoặc shared dependency đang gần ngưỡng.

## 14. Scale-down và tránh autoscaling flapping

Sau khi traffic giảm hoặc candidate bị rollback, autoscaler có thể scale-down. Nếu giảm quá nhanh, capacity dự phòng có thể biến mất trước khi rollback window kết thúc.

Các biện pháp:

- Dùng scale-down stabilization window.
- Giới hạn tỷ lệ giảm replicas trong mỗi khoảng thời gian.
- Giữ minReplicas đủ cho health check và RTO.
- Không scale-down Blue ngay sau cutover nếu cần rollback nhanh.
- Chờ queue drain và request in-flight kết thúc trước khi giảm worker.
- Tách scale-down policy của stable và candidate.
- Tránh thay đổi traffic weight và autoscaling target liên tục trong cùng một thời điểm.

### Hysteresis

Hysteresis tạo khoảng cách giữa điều kiện scale-up và scale-down để tránh dao động. Ví dụ, scale-up khi utilization vượt 70% đủ lâu nhưng chỉ scale-down khi utilization thấp hơn 40% trong một cửa sổ dài hơn. Ngưỡng minh họa cần được hiệu chỉnh theo workload.

### Cooldown không phải soak time

Cooldown/stabilization là cơ chế autoscaler tránh thay đổi capacity quá thường xuyên. Soak time là thời gian quan sát release để quyết định promote/rollback. Hai khoảng thời gian có mục tiêu khác nhau; không dùng cooldown làm bằng chứng release khỏe.

## 15. Capacity và chi phí theo từng deployment strategy

Các chiến lược có profile capacity khác nhau:

| Strategy | Capacity trong lúc deploy | Chi phí nổi bật | Điểm cần kiểm soát |
| --- | --- | --- | --- |
| Recreate | Có thể dừng nhóm cũ rồi mới chạy nhóm mới; có thể cần standby ngoài | Ít overlap compute nhưng có thể mất doanh thu do downtime | Pre-provision nếu startup lâu; tránh thiếu capacity sau restart |
| Rolling Update | Cũ và mới overlap theo maxSurge, Pod terminating có thể vẫn dùng tài nguyên | Chi phí tăng tạm thời theo surge | Tính peak Pod/node/connection và HPA interaction |
| Blue-Green | Duy trì gần hai nhóm có capacity độc lập | Có thể gần gấp đôi compute trong rollback window | Scale Green trước cutover; giữ Blue theo RTO |
| Canary | Candidate bổ sung một phần capacity bên cạnh stable | Tăng theo candidate pool và thời gian soak | Candidate autoscaling riêng và capacity theo traffic share |

### Chi phí không chỉ là compute

Tính cả:

- VM/Pod/node compute và license.
- Disk, snapshot, image storage và network egress.
- Load balancer, gateway, NAT và connection.
- Database connection, read replica và query load.
- Cache warm-up, broker throughput và queue storage.
- Logging, metrics, traces và retention tăng trong rollout.
- Chi phí retry, DLQ, replay và xử lý sự cố.
- Chi phí downtime hoặc giảm conversion nếu thiếu capacity.

### Công thức chi phí overlap

Nếu một pool bổ sung có \(N\) instance, đơn giá \(c\) mỗi giờ và được giữ trong \(t\) giờ:

\[
Cost_{extra} = N \times c \times t
\]

Đây là ước lượng compute trực tiếp. Cần cộng chi phí phụ trợ và áp dụng đơn giá thực tế của cloud/provider.

Ví dụ giả định candidate cần 7 VM, mỗi VM có giá 0,10 đơn vị tiền/giờ và giữ 30 phút:

\[
7 \times 0,10 \times 0,5 = 0,35
\]

Chi phí compute bổ sung là 0,35 đơn vị tiền trong nửa giờ. Đây chỉ là số minh họa để hiểu cách tính, không phải giá cloud thực tế.

### Tối ưu chi phí nhưng giữ rollback

- Scale candidate theo từng traffic step thay vì dựng full size quá sớm nếu startup nhanh và đã có kế hoạch.
- Pre-scale đủ trước bước traffic, không scale vượt xa dự báo mà không có lý do.
- Giữ Blue ở standby nhỏ hơn chỉ khi chấp nhận RTO tăng và đã kiểm thử scale-up.
- Scale-down candidate sau rollback khi đã giữ lại evidence và không còn in-flight work.
- Dùng scheduled/predictive scaling cho release có lịch.
- Theo dõi cost per successful request thay vì chỉ nhìn tổng compute.

Không giảm capacity rollback xuống 0 nếu mục tiêu yêu cầu quay lại trong vài phút và thời gian tạo máy thực tế dài hơn cam kết đó.

## 16. Tính capacity cho shared dependency

Candidate không hoạt động độc lập. Stable và candidate có thể cùng dùng database, cache, broker hoặc downstream API. Autoscaling candidate có thể làm shared dependency quá tải dù mỗi instance vẫn còn CPU.

### Ví dụ database connection

Tổng connection ước lượng:

\[
C_{db,total} =
N_s \times P_s + N_c \times P_c + C_{other}
\]

Trong đó:

- \(N_s\): số stable instance.
- \(P_s\): pool size tối đa mỗi stable instance.
- \(N_c\): số candidate instance.
- \(P_c\): pool size tối đa mỗi candidate instance.
- \(C_{other}\): connection từ worker, admin, migration và service khác.

Nếu stable có 20 instance × 10 connection, candidate có 8 instance × 10 connection và các workload khác dùng 50 connection, tổng tiềm năng là 330 connection. Nếu database giới hạn 300, rollout cần giảm pool, giảm candidate concurrency hoặc tăng capacity database trước.

### Các dependency cần budget

- Database: connection, query rate, lock, write IOPS và replication.
- Cache: connection, memory, hit ratio, eviction và warm-up.
- Queue/broker: publish/consume rate, partition và consumer group.
- External API: quota, rate limit, concurrency và cost per call.
- Storage: IOPS, throughput, object request rate và egress.

Đừng để autoscaler chỉ nhìn CPU của function trong khi dependency đã bão hòa. Thêm instance lúc đó có thể làm lỗi nặng hơn.

## 17. Capacity gate cho từng deployment strategy

### Recreate

- Nếu dừng toàn bộ Pod/VM cũ, xác nhận thời gian tạo mới và capacity đã sẵn sàng.
- Nếu có standby hoặc failover pool, xác nhận pool đó đủ tải và routing hoạt động.
- Pre-scale node/VM trước cửa sổ bảo trì nếu boot time dài.
- Không đưa traffic vào khi readiness và dependency chưa đạt.

### Rolling Update

- Tính desired replicas cộng maxSurge và Pod terminating.
- Kiểm tra HPA có thay đổi replicas trong lúc rollout không.
- Bảo đảm node capacity và dependency connection đủ cho overlap.
- Chờ Pod mới Available trước khi giảm Pod cũ theo policy.

### Blue-Green

- Scale Green đủ capacity nhận traffic mục tiêu trước cutover.
- Giữ Blue đủ capacity để nhận lại traffic trong rollback window.
- Giới hạn warm-up của Green để tránh làm shared dependency quá tải.
- Sau cutover, scale Blue xuống theo kế hoạch RTO và state compatibility.

### Canary

- Tính capacity candidate theo tải tuyệt đối của mỗi traffic step.
- Duy trì minReplicas/warm concurrency để tránh cold start.
- Autoscale candidate riêng theo metric candidate.
- Không tăng traffic nếu Ready capacity hoặc shared dependency không đủ.
- Sau promote, tiếp tục quan sát và mở rộng candidate tới full capacity.

## 18. Observability cho autoscaling và traffic ramp

Dashboard cần nối được ba câu hỏi:

1. Traffic đang đi tới stable/candidate theo tỷ lệ nào?
2. Capacity mong muốn, capacity Ready và capacity thực tế là bao nhiêu?
3. Khi tăng traffic, SLO và dependency có còn đạt không?

### Metric gợi ý

| Metric | Phân nhóm | Mục đích |
| --- | --- | --- |
| Request rate/traffic weight | release, pool, region, route | Tải thực tế mỗi phiên bản |
| Ready replicas/healthy instances | pool, cluster, region | Capacity đã sẵn sàng |
| Desired replicas/instances | pool | Mục tiêu autoscaler |
| Pending/unschedulable pods | cluster, workload | Phát hiện thiếu node/quota |
| CPU/memory/throttling | pool, instance | Saturation compute |
| Requests per Pod/instance | pool | Đo tải phân bổ |
| In-flight/concurrency | function, pool | Nhu cầu xử lý đồng thời |
| Queue depth/oldest age/lag | consumer, version | Backlog và khả năng theo kịp |
| Scale event/duration | autoscaler, pool | Đo độ trễ phản ứng |
| Error/latency percentile | release, route, region | Gate chất lượng candidate |
| Dependency connection/latency | database/cache/API | Tác động shared dependency |
| Cost/instance hours | release, pool | Chi phí rollout |

### Phân biệt desired, scheduled và Ready

- Desired: autoscaler muốn có bao nhiêu instance.
- Scheduled/Provisioning: instance đã được tạo hoặc Pod đã được gán node.
- Ready/Healthy: instance có thể nhận traffic.
- Serving: router thực sự gửi request tới instance.

Không dùng Desired count để tính capacity phục vụ. Chỉ Ready/Healthy và Serving mới phản ánh năng lực thực tế.

### Alert có thể hành động

- Traffic weight tăng trong khi Ready capacity dưới ngưỡng.
- Candidate CPU/concurrency cao kéo dài hoặc chạm max replicas.
- Pending Pod/VM provisioning vượt thời gian dự kiến.
- Queue oldest age tăng sau khi tăng traffic.
- Candidate p95/p99 hoặc error rate vượt gate.
- Shared dependency connection/latency gần giới hạn.
- Scale-down xảy ra trong rollback window.
- Autoscaler liên tục scale up/down (flapping).
- Cost/instance hours vượt budget của release.

Gắn annotation cho từng lần traffic step và autoscaler event để điều tra theo timeline.

## 19. Runbook phối hợp autoscaling với traffic ramp

### Trước release

1. Lấy baseline traffic theo giờ/region/route.
2. Load test để xác định throughput/instance tại SLO.
3. Tính candidate capacity cho từng traffic step.
4. Xác định scale-out lead time p50/p95.
5. Đặt min/max replica, quota và node capacity.
6. Xác minh autoscaling metric và dashboard.
7. Kiểm tra shared dependency budget.
8. Xác định rollback capacity và RTO.

### Tại mỗi bước tăng traffic

1. Tính tải tuyệt đối dự kiến cho bước kế tiếp.
2. Yêu cầu pre-scale candidate tới target capacity.
3. Chờ Ready/Healthy và warm-up.
4. Xác nhận shared dependency còn headroom.
5. Tăng traffic weight.
6. Theo dõi error, latency, saturation, queue và business SLI trong soak window.
7. Chỉ promote khi đủ mẫu và mọi gate đạt.
8. Nếu gate không đạt, pause, scale thêm khi thiếu capacity hoặc rollback khi có regression.

### Sau promote hoặc rollback

1. Xác nhận traffic distribution thực tế.
2. Giữ rollback pool theo RTO đã cam kết.
3. Drain in-flight request/job trước khi scale-down.
4. Scale-down theo stabilization window.
5. Đối soát dữ liệu, queue và side effect.
6. Ghi cost, scale events, thời gian hội tụ và kết quả gate.

## 20. Các tình huống lỗi thường gặp

| Tình huống | Nguyên nhân | Hành động |
| --- | --- | --- |
| Candidate quá tải ngay ở 5% | Traffic phân bổ lệch hoặc sizing dựa trên trung bình | Giảm weight, đo RPS/concurrency thực tế và pre-scale |
| HPA tăng replicas nhưng Pod Pending | Thiếu node, quota hoặc resource request quá cao | Kiểm tra scheduler/Cluster Autoscaler và capacity |
| Desired capacity đủ nhưng latency vẫn cao | Pod chưa warm hoặc dependency bão hòa | Kiểm tra Ready/Serving và shared dependency |
| Scale-out phản ứng quá chậm | Metric window/provision/startup dài | Pre-scale, scheduled scaling hoặc warm pool |
| Candidate HPA không scale | Metric tổng bị stable che hoặc metric adapter lỗi | Tách metric theo pool và kiểm tra pipeline |
| Queue backlog tăng dù CPU thấp | Worker bị I/O-bound hoặc concurrency thấp | Scale theo queue age/lag và kiểm tra downstream |
| Autoscaler flapping | Threshold nhạy, thiếu hysteresis | Dùng stabilization/cooldown và scale policy |
| Rollback không đủ capacity | Stable đã scale-down quá thấp | Giữ min capacity theo RTO hoặc pre-scale trước khi route |
| Database quá tải khi Green warm-up | Hai pool mở connection cùng lúc | Giới hạn warm-up và tính tổng connection budget |
| Chi phí vượt dự kiến | Giữ hai pool lâu hoặc scale max quá cao | Đặt budget, rollback window và cleanup gate |
| Promote khi candidate chưa đủ mẫu | Soak time cố định nhưng traffic thấp | Dùng minimum sample và tiếp tục quan sát |
| Scale-out làm regression nặng hơn | Lỗi code hoặc side effect bị nhân rộng | Pause/rollback; không tiếp tục tăng capacity mù quáng |

## 21. Thực hành: Canary Checkout API với autoscaling

**Bối cảnh:** Checkout API stable v4 nhận trung bình 10.000 req/s và chạy 25 instance. Candidate v5 được triển khai riêng. Load test cho thấy một instance candidate xử lý bền vững 400 req/s trong SLO. Nhóm muốn tăng traffic qua các mức 5%, 20%, 50% và 100%. Mỗi bước cần có capacity, health và soak gate.

### Phần A — Lập capacity plan

1. Tính tải candidate tuyệt đối ở mỗi mức traffic.
2. Dùng throughput/instance đo được để tính số instance cơ sở.
3. Cộng headroom theo chính sách release.
4. Tính tổng connection tới database từ stable và candidate.
5. Xác định scale-out lead time và min/max replicas.

### Phần B — Chuẩn bị autoscaling

1. Tạo HPA riêng cho candidate Deployment.
2. Đặt minReplicas đủ cho smoke test và traffic step đầu.
3. Cấu hình CPU/custom metric và scale-up policy.
4. Cấu hình scale-down stabilization để không mất capacity quá sớm.
5. Xác nhận Cluster Autoscaler hoặc node pool có đủ headroom.
6. Gắn release/pool/region vào metrics.

### Phần C — Thực hiện traffic ramp

1. Pre-scale candidate cho 5%, chờ Ready và warm-up.
2. Chuyển 5% traffic, theo dõi error, p95/p99, CPU, DB connection và business success.
3. Tính lại capacity theo traffic forecast trước khi chuyển 20%.
4. Pre-scale tới target, chờ convergence rồi mới tăng weight.
5. Lặp lại với 50% và 100% khi đủ mẫu và mọi gate đạt.
6. Pause nếu candidate chạm max capacity, queue/latency tăng hoặc dependency gần giới hạn.

### Phần D — Kiểm tra rollback và chi phí

1. Mô phỏng candidate regression trong môi trường thực hành.
2. Pause ramp và chuyển traffic về stable theo runbook.
3. Xác nhận stable đủ capacity nhận lại tải.
4. Theo dõi scale-down candidate và giữ stable trong rollback window.
5. Tính instance-hours tăng thêm trong từng giai đoạn.
6. Ghi lại thời gian scale-out, traffic convergence và cost per successful request.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Baseline | Total RPS, route mix, SLO và stable capacity |
| Per-instance capacity | Throughput tại SLO, duration và concurrency |
| Traffic steps | Weight, tải tuyệt đối và thời điểm từng bước |
| Autoscaling | Desired/Ready replicas, min/max, scale event và lead time |
| Infrastructure | Pending Pod, node capacity, VM provisioning và quota |
| Dependency | DB connection, query latency, cache và downstream headroom |
| Gate | Error, p95/p99, saturation, queue và business SLI |
| Rollback | Stable capacity, route switch, drain và RTO |
| Cost | Candidate/stable instance-hours, shared resource và cost per success |
| Closure | Soak result, cleanup time, owner và release record |

## 22. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích mối quan hệ giữa traffic ramp và autoscaling.
2. Phân biệt autoscaling ở workload, node, VM, serverless và dependency.
3. Ước lượng capacity theo RPS, throughput/instance, concurrency và queue lag.
4. Tính scale-out lead time và xác định khi nào cần pre-scale.
5. Tách autoscaling/metrics của stable và candidate.
6. Cấu hình HPA/KEDA hoặc cloud Auto Scaling theo tín hiệu phù hợp.
7. Phối hợp maxSurge, node capacity, warm-up và traffic weight.
8. Đặt gate trước/sau mỗi bước tăng traffic.
9. Kiểm soát scale-down, hysteresis và rollback headroom.
10. Tính chi phí overlap của RollingUpdate, Blue-Green và Canary.
11. Phát hiện retry, queue backlog và shared dependency saturation.
12. Lập runbook traffic ramp, pause, rollback và cleanup.

Autoscaling không thể thay thế việc lập capacity trước mỗi bước traffic ramp. Một quy trình an toàn phải dự báo tải tuyệt đối, chuẩn bị đủ instance và dependency capacity, chờ candidate Ready rồi mới tăng traffic, sau đó quan sát SLO và chi phí trước khi promote. Khi stable và candidate có metric cùng autoscaling policy phù hợp, nhóm có thể tăng lưu lượng theo từng bước mà vẫn giữ headroom để xử lý burst, regression và rollback.
