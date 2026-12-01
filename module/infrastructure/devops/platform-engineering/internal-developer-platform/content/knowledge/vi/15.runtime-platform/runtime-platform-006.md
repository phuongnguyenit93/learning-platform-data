# Cung cấp lựa chọn mở rộng và giới hạn năng lực theo môi trường

## 1. Vấn đề: cùng một workload nhưng không phải môi trường nào cũng cần khả năng mở rộng giống nhau

Trong **Internal Developer Platform (IDP)**, đội lập trình viên muốn có thể tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn mà không phải tự xây cơ chế điều phối, đo tải hoặc quản trị quota. Một trong những năng lực cốt lõi của **nền tảng thực thi (runtime platform)** là cung cấp **các lựa chọn mở rộng (scaling)** cùng **giới hạn năng lực (capacity limits)** phù hợp với từng môi trường.

Giả sử đội Checkout vận hành ba workload:

- `orders-api` là HTTP API nhận request theo giờ cao điểm; thời gian đáp ứng và mức lỗi quan trọng hơn số pod.
- `payment-events-worker` tiêu thụ sự kiện từ queue, có lúc dồn hàng nghìn message; tăng consumer phải đi đôi với giới hạn tải database và cơ chế xử lý message lặp.
- `daily-reconciliation` chạy một lần mỗi ngày, xử lý một kỳ dữ liệu rồi kết thúc; “giữ ba replica luôn chạy” không đúng ý nghĩa của scheduled job.

Trong **development**, đội ứng dụng cần khởi tạo nhanh, chi phí thấp, đôi khi chấp nhận scale-to-zero. Trong **staging**, mục tiêu là kiểm tra hành vi tương thích production với một mức tải và ngân sách hữu hạn. Trong **production**, việc mở rộng phải bám theo SLO, tránh làm mất dữ liệu, bảo vệ dependency và duy trì khả năng phục hồi khi node hoặc zone lỗi.

Nếu IDP cho mọi workload tự điền `replicas: 1000`, một request có thể chiếm tài nguyên chung và gây ảnh hưởng các đội khác. Nếu IDP chỉ cho mọi dịch vụ tối đa hai replica thì một API quan trọng có thể không vượt qua đỉnh tải. **Nền tảng cần cung cấp các cơ chế mở rộng đã được kiểm chứng trong một hợp đồng có quota, ranh giới, bằng chứng vận hành và đường ngoại lệ rõ ràng.**

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **scaling policy**, **sizing**, **provisioned capacity**, **quota** và **khả năng chịu tải thực tế**.
2. Chọn giữa mở rộng ngang, mở rộng dọc, mở rộng theo sự kiện/lịch và scale-to-zero.
3. Thiết kế cấu hình riêng cho online service, queue worker và scheduled job.
4. Đặt resource limits, namespace/team quotas, maximum concurrency, capacity reservations và guardrails theo dev/staging/production.
5. Hiểu quan hệ HPA, event scaler, vertical tuning, node autoscaling, managed runtime và downstream capacity.
6. Xây self-service API, runtime profiles có version, preview/diff, audit và kiểm tra quyền tại điểm apply.
7. Kiểm thử khả năng mở rộng, failover, chi phí và độ tin cậy trước khi công bố golden path.

## 2. Năm khái niệm không nên nhập làm một

| Khái niệm | Định nghĩa | Ví dụ | Điều không chứng minh |
| --- | --- | --- | --- |
| **Sizing** | Tài nguyên được cấp/đặt cho mỗi instance | Request 250m CPU, 512Mi RAM | Không đảm bảo application đạt SLO |
| **Scaling** | Thay đổi số instance hoặc cỡ instance theo tín hiệu/chính sách | Tăng API từ 2 lên 6 replica | Không đảm bảo dependency chịu được tải |
| **Quota** | Ngân sách tài nguyên hoặc số đối tượng mà một scope được phép sử dụng | Team có 12 CPU requests trong namespace | Không phải số CPU vật lý đã giữ trước |
| **Capacity** | Năng lực thực sự có thể cấp/phục vụ của cluster/provider/downstream | Node pool còn chỗ cho 4 pod | Không tự bảo đảm request latency |
| **Concurrency/backpressure** | Số việc chạy song song và cách giảm nhận việc khi quá tải | Worker tối đa 40 task in-flight | Không tự tạo thêm CPU hay database throughput |

Một **maxReplicas** là mức trên mà scaler được phép hướng tới, **không phải lời hứa** rằng luôn có đủ node, quota, IP, pod slot, storage hoặc database connections để đạt mức đó. Một **CPU limit** giới hạn tiêu thụ CPU của container theo cơ chế runtime, không phải “cluster chỉ được chạy từng ấy pod”. Một **ResourceQuota** giới hạn tổng một số resource trong namespace theo API semantics, không phải cơ chế tự scale và cũng không tính toàn bộ chi phí cloud.

### Scaling có nhiều tầng

~~~mermaid
flowchart TD
    W[Nhu cầu workload: traffic, queue, lịch] --> S[Workload scaling policy]
    S --> R[Desired replicas / per-instance sizing]
    R --> Q[Team, environment quota]
    Q --> N[Scheduler, node/VM/provider capacity]
    N --> D[Actual running instances]
    D --> B[Downstream: DB, broker, external API]
    D --> O[SLI: latency, lag, deadlines, errors]
    O -.->|Tín hiệu có kiểm soát| S
    P[Identity, budget, admission policy] -.-> Q
    P -.-> S
~~~

Nếu HPA muốn tăng 10 replica nhưng quota chỉ cho thêm 2, observed state là 2 replica mới chạy hoặc còn pod Pending, **không phải 10 replica sẵn sàng**. Portal phải hiển thị desired và observed riêng.

## 3. Bắt đầu bằng workload contract thay vì ngưỡng CPU chung

Mỗi loại workload có tín hiệu và tiêu chí thành công khác nhau:

| Loại | Tín hiệu chính | Mục tiêu scale | Hạn chế đặc thù |
| --- | --- | --- | --- |
| **HTTP/gRPC online service** | Traffic, concurrent requests, CPU và latency/saturation | Đáp ứng request trong SLO | Startup, load balancer, connection pooling, sticky/session state |
| **Background queue worker** | Backlog, oldest message age, partition lag, throughput | Giảm thời gian chờ và xử lý message đúng | Idempotency, broker partitions, ack, downstream limits |
| **Scheduled/batch job** | Số job đang chạy, khối lượng công việc, deadline, backlog của các kỳ | Hoàn tất kỳ dữ liệu đúng thời hạn | Concurrency policy, checkpoint, dữ liệu và replay |
| **Stateful service** | Requests/IOPS, storage, replication/leader state | Tăng năng lực mà giữ consistency | Sharding, replication, data migration, durability |
| **Specialized workload** | GPU utilization, memory footprint, job queue | Tận dụng accelerator/capacity hiếm | Node pool, image/driver, licensing, scheduling |

Không nên buộc một job chỉ chạy lúc 02:00 mỗi ngày phải có `minReplicas=2`. Cũng không nên áp quy tắc “scale worker dựa trên CPU” cho message backlog nếu CPU thấp do worker đang chờ I/O và queue tiếp tục tăng.

### Những câu hỏi bắt buộc trước khi mở một cơ chế scale

- Workload có **stateless** và an toàn khi chạy song song nhiều instance không?
- Tăng concurrency có tạo side effect trùng hay phá thứ tự message không?
- Mỗi instance mở bao nhiêu connection tới database/broker?
- Khi bị dừng giữa request/message/job, ứng dụng có graceful drain và retry/idempotency đúng không?
- Tín hiệu điều khiển scale có đủ chính xác, mới và không bị thao túng không?
- SLO đo ở application hay chỉ ở infrastructure?
- Môi trường có quota, vùng đặt, capacity và approval phù hợp không?

**Ứng dụng phải có khả năng mở rộng về mặt hành vi trước khi mở rộng số lượng tiến trình.**

## 4. Các lựa chọn mở rộng mà IDP có thể cung cấp

| Lựa chọn | Nguyên lý | Phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| **Horizontal scaling** | Tăng/giảm số instance/pod/VM | Stateless API, nhiều worker độc lập | Connection churn, scheduling, coordination |
| **Vertical scaling** | Đổi CPU/RAM/số tài nguyên mỗi instance | Workload bị giới hạn bởi một instance | Có thể restart/recreate, giới hạn phần cứng |
| **Event-driven scaling** | Scale dựa queue depth/lag hoặc event source | Queue worker, một số jobs | Metrics/trigger, cold start, backlog delay |
| **Scheduled/predictive scaling** | Đặt mức tối thiểu hoặc capacity trước giờ cao điểm | Traffic có chu kỳ dự đoán | Dễ overprovision khi dự báo sai |
| **Scale-to-zero** | Cho phép không có instance hoạt động khi idle | Dev/preview, một số managed services/workers | Cold start, đánh thức từ event/request |
| **Node/cluster autoscaling** | Thay số lượng node/compute để đáp ứng pods | Cluster đa workload | Cần thời gian cấp node, quota provider |
| **Managed-service scaling** | Chọn concurrency/instance tier mà provider hỗ trợ | PaaS, functions, managed DB/queue | Giới hạn nhà cung cấp, chi phí và lock-in |

Các phương thức này **có thể kết hợp**. HPA tăng số pod, còn cluster autoscaler cấp thêm node khi pod chưa schedule được; một workload có thể vừa có resource profile phù hợp vừa dùng event scaler. Việc tích hợp phải tránh **nhiều controller cùng tranh quyền điều khiển một trường**.

### Không có một cơ chế “thông minh nhất” cho mọi ứng dụng

CPU autoscaling đơn giản dễ giải thích khi CPU tương quan với tải. Queue-based scaling có thể tốt hơn cho worker. Scheduled pre-warming có thể hữu ích cho API với peak xác định và cold start chậm. Vertical tuning giúp xử lý memory pressure nhưng không tự giải quyết một SQL query chậm. Nền tảng nên **công bố các profile đã kiểm chứng**, không bật mọi phương thức cho mọi developer.

## 5. Phân tầng năng lực theo môi trường: dev, staging và production

**Environment** là một phần của policy context, không chỉ tiền tố trong tên namespace. Cùng một runtime profile logic có thể có giới hạn và cách kiểm tra khác nhau theo môi trường.

| Tiêu chí | Development | Staging / pre-production | Production |
| --- | --- | --- | --- |
| Mục tiêu | Vòng phản hồi nhanh, chi phí kiểm soát | Kiểm thử behavior giống prod | SLO, khả dụng, an toàn dữ liệu |
| Replica min | Có thể 0–1 nếu workload cho phép | Theo acceptance/load test | Theo SLO và failure domains |
| Replica max | Hạn chế để bảo vệ cluster dùng chung | Đủ cho bài thử đã duyệt | Theo peak/forecast, quotas, downstream |
| Scale-to-zero | Có thể bật cho preview/dev | Chỉ nếu bài test yêu cầu | Không mặc định bật cho service latency-sensitive |
| Vertical overrides | Dải nhỏ hoặc sandbox profile | Gần prod nhưng có quota | Dải được kiểm chứng, có rollout policy |
| GPU/VM chuyên dụng | Theo quota thử nghiệm | Khi cần test tương thích | Approval/capacity reservation nếu hiếm |
| Scheduled capacity | Có thể giới hạn giờ hoạt động | Bám lịch test | Theo business deadline |
| Quota burst | Có thể thấp và thu hồi tự động | Có thể yêu cầu test window | Có kế hoạch capacity và ưu tiên |
| Approval | Tự động cho việc rủi ro thấp | Review khi test tác động chung | Theo mức thay đổi và blast radius |
| Chi phí | Ưu tiên idle/ephemeral cleanup | Budget theo đợt test | Tối ưu TCO với SLO và resilience |

**Các giá trị min/max cụ thể phải được xác định từ khả năng thực tế của tổ chức.** Không có một quy tắc phổ quát như “production luôn min=3” hoặc “dev luôn scale-to-zero”. Một worker không idempotent có thể phải giữ concurrency=1 ở mọi môi trường cho tới khi sửa ứng dụng.

### Cảnh báo với staging

Nếu staging dùng quota quá thấp và một instance duy nhất, bài test có thể không phát hiện lỗi rebalancing, rolling update, connection storms hay autoscaling ở production. Nên có **production-like test profile** hoặc load-testing window riêng với capacity/reservation thích hợp, nhưng không nhất thiết duy trì toàn bộ chi phí production 24/7.

## 6. Xác định ranh giới theo owner, environment và failure domain

Một chính sách chỉ có `maxReplicas` cho từng workload không đủ. Nếu 50 service cùng đạt max, tổng tài nguyên có thể vượt capacity cluster hoặc ngân sách nhóm.

### Các scope quản trị

1. **Per container/process:** CPU, memory, ephemeral storage và giới hạn tiến trình/kết nối.
2. **Per workload:** min/max replicas, max concurrent tasks, deadlines, scale-to-zero.
3. **Per owner/team:** CPU/RAM requests, số workload, kết nối, quota broker, ngân sách.
4. **Per environment:** dev/staging/prod có pool, quota, policy và mức ưu tiên riêng.
5. **Per cluster/region:** node quota, IP addresses, zones, network/GPU/storage capacity.
6. **Per downstream:** database max connections, API rate limit, broker throughput, external quota.
7. **Per organization:** tổng chi phí, data residency, approved regions, security controls.

Một workload có thể hợp lệ ở từng tầng riêng nhưng không hợp lệ khi xét tất cả. Ví dụ `orders-api` muốn `maxReplicas=8`, mỗi replica có CPU request 500m. Về request CPU, tám replica tương đương 4 CPU **chưa kể sidecar và rollout surge**. Nếu team quota chỉ còn 2 CPU, scaler có thể không đưa hệ thống tới 8 replica.

### Quota không tự động đặt trước capacity tương lai

Hầu hết quota resource trong Kubernetes kiểm soát mức sử dụng hiện tại theo ngữ nghĩa API, **không nhất thiết reserve trước tài nguyên cho maxReplicas**. IDP có thể dùng chính sách capacity planning hay reservation riêng cho production service quan trọng, nhưng phải nói rõ đây là **cơ chế của nền tảng**, không phải tác dụng mặc định của HPA hoặc ResourceQuota.

## 7. Horizontal scaling cho online service

API thường mở rộng bằng cách tăng số instance đứng sau Service/Gateway/load balancer. Để có hiệu quả, application phải được thiết kế cho nhiều instance cùng phục vụ request.

### Điều kiện để scale ngang có nghĩa

- Các instance không phụ thuộc vào state chỉ có trong RAM của một pod; session/state được xử lý bằng cơ chế hợp lệ.
- Mỗi instance có readiness, startup và graceful shutdown thực sự hoạt động.
- Request retry có timeout/backoff/idempotency khi thao tác có side effect.
- Load balancer chỉ định tuyến tới backends sẵn sàng theo semantics đã kiểm thử.
- Số connection/worker thread tới database và external APIs được giới hạn.
- Có metrics/SLI để kiểm tra scale có cải thiện latency, throughput hay tỷ lệ lỗi.

Nếu ứng dụng chỉ xử lý một request tại một thời điểm vì khóa toàn cục trong database, tăng replica có thể không tăng throughput. Nếu mỗi replica mở 100 DB connections, tăng từ 2 lên 20 replica có thể gây connection exhaustion.

### Không đo scale chỉ bằng số pod

Một sự kiện scale thành công cần ít nhất bốn bằng chứng:

1. Scaler xác định desired replica count hợp lý từ tín hiệu có độ mới phù hợp.
2. Runtime có đủ quota/node capacity để schedule.
3. Replicas mới khởi động, đạt readiness và nhận traffic.
4. SLI ứng dụng cải thiện hoặc giữ trong ngưỡng mục tiêu mà downstream không bị quá tải.

`HPA currentReplicas=10` nhưng chỉ ba instance ready hoặc p99 tăng vẫn là một tình huống cần điều tra.

## 8. HPA: autoscale dựa trên metrics và requests

Với Kubernetes, **HorizontalPodAutoscaler (HPA)** có thể điều chỉnh replica count của workload hỗ trợ scale subresource theo resource, custom hoặc external metrics tùy hệ thống metrics được cài đặt.

### Ví dụ HPA cho API

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: checkout-prod
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 2
  maxReplicas: 8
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
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 50
          periodSeconds: 60
~~~

Đây là cấu hình **minh họa**, chưa phải mức phù hợp production. HPA cần metrics API hoạt động, target Deployment và resource requests phù hợp. Ngưỡng `averageUtilization: 65` là **tỷ lệ sử dụng CPU so với CPU request theo semantics HPA**, không phải 65% khả năng CPU của node. Cấu hình `behavior` giới hạn tốc độ scale và thời gian ổn định theo khả năng phiên bản controller; cần thử với tải thực.

### Sự tương tác với CPU request

Nếu app có request 100m nhưng thường dùng 250m, HPA có thể thấy utilization rất cao và scale dù node còn CPU. Ngược lại, request đặt quá lớn có thể làm utilization thấp hơn và tín hiệu scale yếu, trong khi quota/scheduling lãng phí. Cần xem request, target, workload concurrency và SLI **như một hệ thống**.

### HPA không chữa mọi lỗi

- CPU thấp không chứng minh app nhàn rỗi: nó có thể đang chờ I/O hoặc bị giới hạn connection pool.
- Memory usage cao có thể do cache hợp lệ hoặc leak; memory-based HPA cần được đánh giá cẩn thận.
- Metrics mất hoặc stale có thể khiến controller không scale như mong đợi.
- Scale-up từ 2 lên 8 cần thời gian kéo image, startup, readiness và node capacity.
- Giảm replica quá nhanh có thể làm gián đoạn kết nối đang hoạt động nếu draining sai.

Không coi một cấu hình HPA hợp lệ là bằng chứng đã có **capacity headroom** cho peak.

## 9. Vertical scaling và sizing: tăng kích thước một instance

**Vertical scaling** thay đổi CPU, memory hoặc tài nguyên mỗi instance thay vì tăng số instance. Nó có thể cần thiết khi workload dùng nhiều RAM, không thể chia nhỏ dễ dàng hoặc cần tài nguyên phần cứng đặc thù.

### Khi nào hữu ích?

- Một tiến trình JVM/ML cần memory footprint tối thiểu để chạy.
- Một tác vụ batch có peak RAM lớn nhưng parallelism thấp.
- Worker có concurrency thấp do business constraint, tăng CPU/RAM giúp rút ngắn thời gian xử lý.
- Legacy service chạy trên VM với ứng dụng khó scale ngang.

### Các giới hạn

- Instance/VM có giới hạn kích thước và availability theo region/node pool.
- Tăng memory request có thể khiến pod **khó schedule**, dù memory limit được nâng.
- Giảm memory limit không sửa memory leak và có thể gây OOM.
- Thay requests/limits thường có tác động rollout/restart hoặc update theo khả năng cụ thể của runtime/controller; không nên giả định cập nhật in-place luôn khả dụng.
- Một VM resize có thể cần restart/downtime; phải kiểm tra provider và OS/driver.
- Stateful service có thể cần backup/restore hoặc data migration chứ không chỉ “đổi VM size”.

### VPA và runtime recommendation

Một số hệ thống Kubernetes dùng **Vertical Pod Autoscaler (VPA)** hoặc công cụ sizing recommendation để đề xuất CPU/memory. VPA là thành phần/add-on tùy môi trường; cách áp recommendation và khả năng update in-place phụ thuộc phiên bản, controller và policy. **Không bật VPA tự sửa cùng trường resource mà công cụ khác hoặc workflow deployment đang sở hữu khi chưa thiết kế phối hợp**.

Có thể bắt đầu với chế độ **recommendation-only**: thu metrics theo thời gian, đối chiếu peak/SLO, phát PR cập nhật profile rồi rollout có kiểm soát. Đây thường là lộ trình dễ audit hơn cho service nhạy cảm.

## 10. Event-driven scaling cho queue worker

Với worker, nguồn tín hiệu thường có ý nghĩa hơn CPU là **queue backlog, oldest message age, partition lag hoặc số task còn chờ**. Một số hệ sinh thái dùng KEDA hoặc event-driven scaler tương đương để đưa external metrics tới HPA/runtime.

### Suy luận công suất từ thông điệp

Giả sử một worker xử lý trung bình 5 message/giây trong điều kiện đo và có 1.000 message tồn đọng. Ở điều kiện lý tưởng, 5 worker song song cung cấp throughput khoảng 25 message/giây, nhưng thời gian dọn backlog còn phụ thuộc message mới đến, sai lệch kích thước nhiệm vụ, broker partitions và downstream. Đây **không phải công thức bảo đảm**; phải đo thực tế và xét giới hạn.

Một công thức tham khảo trong một hệ thống hàng đợi ổn định là:

\[
L = \lambda W
\]

Trong đó `L` là số việc trung bình trong hệ thống theo phạm vi đo, `λ` là tốc độ đến trung bình, `W` là thời gian trung bình trong hệ thống. Đây là **Little's Law** trong điều kiện phù hợp; nó không trực tiếp tính replica mong muốn khi tải đang thay đổi đột ngột. Với queue scaling, phải xét backlog, thời gian chờ mục tiêu, service time, arrival rate và số consumer song song thực sự có ích.

### Các field của worker scaling profile

| Field | Ví dụ | Lưu ý |
| --- | --- | --- |
| `eventBindingRef` | Queue đã được cấp quyền | Không cho caller tự nối broker của nhóm khác |
| `backlogMetric` | Visible messages hoặc lag | Định nghĩa metrics phụ thuộc broker |
| `targetBacklogPerReplica` | Số đo để điều chỉnh | Cần calibration theo thời gian xử lý |
| `minReplicas` | 0 hoặc 1 khi phù hợp | Scale-to-zero có trigger và cold-start |
| `maxReplicas` | Giới hạn quota/capacity | Không vượt downstream connections |
| `maxInFlightPerReplica` | Trần task đồng thời | Bảo vệ correctness và bộ nhớ |
| `retryPolicy` | Bounded retries/backoff | Ngăn poison message làm tăng vô hạn |
| `drainPolicy` | Stop polling + graceful completion | Không mất/nhân đôi side effect |

### Đừng mở rộng chỉ vì lag tăng

Lag lớn có thể xuất phát từ downstream outage, poison message, lock contention hoặc partition imbalance. Tăng worker trong các tình huống này có thể làm database tê liệt và tăng chi phí. Cần có **backpressure và circuit breaker**, giới hạn consumer group/partition, retry budget và cảnh báo nguyên nhân.

### KEDA và các adapter

KEDA là một lựa chọn phổ biến cho event-driven scaling trên Kubernetes, nhưng cần xác minh **phiên bản controller, scaler type, authentication, trigger semantics và quyền truy cập broker** thực tế. Không cấp một `ScaledObject` tùy ý cho mọi nhóm rồi coi đã có quota; scale target, namespace policies và provider permissions vẫn phải được kiểm soát bởi IDP.

## 11. Scale-to-zero: tiết kiệm idle nhưng có giá thành độ trễ

Scale-to-zero nghĩa là một workload có thể về không instance khi không có việc. Đây là công cụ có giá trị với dev/preview, một số event-driven worker và managed runtimes hỗ trợ đánh thức theo request/queue.

### Điều kiện cần

- Có **cơ chế đánh thức hợp lệ**: gateway, event trigger hoặc queue scaler vẫn hoạt động khi instance bằng 0.
- Có startup time/latency budget đã được consumer chấp nhận.
- Không có state chỉ tồn tại trong RAM/pod cần giữ.
- Có metrics/trigger đủ tin cậy để phân biệt “idle thật” với “mất metrics”.
- Worker xử lý at-least-once hoặc semantics thực của broker, chống message lặp.
- Có cách giới hạn các lần khởi động ồ ạt và quota khi tải quay lại.

**Không phải HPA tiêu chuẩn nào cũng hỗ trợ minReplicas=0 trong mọi điều kiện**, và chức năng phụ thuộc phiên bản, feature gates, external metrics hoặc các controller chuyên dụng. Nên dùng một **capability profile có kiểm chứng**, không tự giả định chỉ sửa `minReplicas: 0` là sẽ hoạt động.

### Phù hợp theo môi trường

| Workload | Dev/preview | Staging | Production |
| --- | --- | --- | --- |
| HTTP service bình thường | Có thể khi startup không thành vấn đề | Tùy mục tiêu test | Cân nhắc cold start và SLO |
| HTTP có yêu cầu latency chặt | Thử nghiệm có điều kiện | Thường cần warm capacity để test | Không mặc định scale-to-zero |
| Queue worker | Có thể nếu broker trigger hỗ trợ | Kiểm tra redelivery/cold start | Có thể nếu lag SLO/retention đạt |
| Scheduled job | Chạy theo lịch, không cần idle pod | Tương tự | Tương tự, nhưng cần bảo đảm deadline |
| Stateful singleton | Thường không thích hợp | Đánh giá riêng | Đánh giá rất chặt về dữ liệu |

Một lựa chọn tiết kiệm khi idle có thể làm chậm request đầu hoặc tăng độ trễ dọn backlog. **Chi phí và SLO phải được đánh giá đồng thời**, không phải hai mục tiêu độc lập.

## 12. Scheduled/predictive scaling và pre-warming

Khi traffic có quy luật, có thể đặt capacity trước một đỉnh tải dự kiến thay vì chờ HPA nhận thấy CPU tăng. Ví dụ hệ thống bán hàng có peak rõ vào một giờ cụ thể, hoặc service báo cáo được gọi hàng loạt sau khi batch hoàn tất.

### Một quy trình có kiểm soát

1. Dựa trên dữ liệu lịch sử và lịch sản phẩm, xác định thời điểm và hình dạng peak.
2. Chọn mức pre-warming không vượt quota/scope đã duyệt.
3. Tăng capacity trước peak với đủ thời gian image pull/startup/readiness.
4. Trong peak, giữ autoscaling động trong giới hạn và theo dõi SLO.
5. Sau peak, giảm capacity qua stabilization/draining, không cắt request đang chạy.
6. So sánh kết quả với forecast và chi phí để điều chỉnh.

### Nguy cơ

- Forecast sai làm tốn idle capacity hoặc thiếu tài nguyên đúng thời điểm.
- Giờ mùa hè (DST), timezone và lịch business có thể thay đổi.
- Scheduled scaler và HPA có thể tranh quyền điều khiển replicas nếu không có một nguồn quyết định duy nhất.
- Thêm warm replicas nhưng không có node headroom vẫn dẫn đến Pending.
- Nếu đỉnh tải gắn với DB/query bottleneck, pre-warming API không xử lý nguyên nhân.

**Một profile scale theo lịch phải chỉ rõ người sở hữu lịch, timezone, precedence với dynamic autoscaling và cách thoát khi schedule lỗi.**

## 13. Batch job: mở rộng bằng parallelism, không chỉ replica count

Scheduled/batch workload có thể được chia thành nhiều task chạy song song hoặc giữ một job duy nhất tùy dữ liệu và business contract.

| Điều chỉnh | Ý nghĩa | Nguy cơ |
| --- | --- | --- |
| `parallelism` | Số pod/task xử lý đồng thời | Tăng áp lực DB/storage/network |
| `completions` | Số đơn vị công việc phải hoàn tất theo semantics job | Task bị lặp hoặc không chia đúng phần |
| `concurrencyPolicy` | Cho lịch chạy chồng nhau hay không | Double writes, overlap |
| `activeDeadlineSeconds` | Ngân sách thời gian thực thi job | Run bị dừng khi chưa commit đầy đủ |
| `backoffLimit` | Số lần retry ở tầng job | Có thể lặp side effects |
| `priorityClass` hoặc pool | Mức ưu tiên scheduler theo policy | Starvation workload khác |
| `nodePool/profile` | Compute chuyên batch/GPU | Quota, cost, availability |

Một CronJob với `concurrencyPolicy: Forbid` có thể bỏ lịch mới khi run trước còn active, chứ **không tự xếp hàng mọi kỳ**. Nếu cần đảm bảo xử lý mọi logical period, ứng dụng hoặc workflow coordinator phải lưu backlog các kỳ chưa hoàn tất và hỗ trợ backfill có kiểm soát.

### Deadline nghiệp vụ và deadline của controller

Giả sử đối soát cần hoàn tất trước 06:00 UTC. Một `activeDeadlineSeconds=1800` chỉ đặt giới hạn chạy mỗi Job, không bảo đảm scheduler bắt đầu đúng giờ, có node ngay hay dữ liệu không lỗi. Cần đo **scheduled time → actual start → completion**, và liên kết với business period key để tránh kết quả trùng.

## 14. Node/cluster autoscaling và provisioning capacity

Workload autoscaler muốn thêm pod nhưng không quyết định liệu cluster có tài nguyên để chạy chúng. **Cluster/node autoscaling** thay đổi số node hoặc compute capacity dựa vào tín hiệu scheduling và chính sách provider.

### Ba vòng điều khiển thường phối hợp

~~~mermaid
flowchart TD
    M[HPA / Event scaler] -->|Desired replicas| D[Deployment/Job pods]
    D --> S[Scheduler]
    S -->|Có chỗ| R[Running + Ready workloads]
    S -->|Pod unschedulable| N[Node/cluster autoscaler]
    N --> P[Cloud/VM/node pool provisioning]
    P --> S
    Q[ResourceQuota / limit / policy] -.-> D
    C[Provider quotas / regional stock] -.-> P
    O[SLI + saturation + costs] -.-> M
~~~

Cấp thêm node có thể mất thời gian và bị chặn bởi **cloud quota, thiếu IP, vùng không có loại VM, topology, taints/tolerations, affinity, storage topology hoặc quyền provider**. Tăng số node cũng không sửa được một pod đòi nhiều RAM hơn kích thước node lớn nhất.

### Capacity planning cho production

Một chiến lược capacity cần xét:

- Peak và tăng trưởng có bằng chứng, không chỉ mức trung bình ngày.
- Headroom để rollout `maxSurge`, thay node và zone disruption.
- Khả năng failover qua vùng/zone theo SLO và data residency.
- Pod scheduling constraints, GPU/storage và network/IP capacity.
- Độ trễ khởi động node, pull image, warm dependencies và readiness.
- Ngân sách, reserved/spot capacity và chính sách eviction theo criticality.

Nếu một cluster được tối ưu ở 100% resource requests khi bình thường, nó có thể **thiếu chỗ ngay khi cần rollout hoặc thay node bị lỗi**. Ngược lại, đặt headroom vô hạn làm chi phí tăng. Cần giải thích và đo đánh đổi.

## 15. Công bằng giữa các đội: quota, LimitRange và mức ưu tiên

Một IDP có nhiều team phải bảo vệ **multi-tenancy**: một workload scale sai không được làm cạn tài nguyên của mọi người.

### Các lớp bảo vệ

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| **Quota per namespace/team** | Giới hạn tổng requests/limits/counts | `requests.cpu`, `requests.memory`, `pods` |
| **LimitRange** | Default/min/max tài nguyên per container/pod | Bắt request/limit phù hợp |
| **Admission policy** | Bắt schema/identity, security và allowed profiles | Không privileged, không bypass quota |
| **Priority/preemption policy** | Xử lý khi thiếu capacity theo mức quan trọng | Critical production workloads được ưu tiên có kiểm soát |
| **Disruption budgets** | Giới hạn một số voluntary evictions | Bảo vệ deploy/maintenance theo khả năng |
| **Workload max settings** | Giới hạn replica/concurrency | Tránh scale quá mức |
| **Budget/cost controls** | Kiểm soát tổ chức và thông báo | Budget theo owner/environment |

Một `PriorityClass` quá cao được phép dùng tùy ý có thể làm các ứng dụng khác liên tục bị preempt. Nên gắn priority với **service class và policy có chủ sở hữu**, không cho caller tự chọn arbitrary value.

### PDB và sự thật về availability

**PodDisruptionBudget (PDB)** ảnh hưởng một số eviction tự nguyện theo cơ chế Kubernetes; nó không ngăn lỗi node, crash, OOM hoặc mọi loại controller update. Availability phải được thiết kế cùng topology, replicas, readiness, capacity reserve, traffic draining và ứng dụng đúng behavior. Không dùng PDB làm bằng chứng “zero downtime”.

## 16. Ví dụ Kubernetes ResourceQuota và LimitRange

Đây là **ví dụ cấu trúc dành cho namespace thử nghiệm**, không phải quota phải áp trên mọi cụm.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: checkout-dev-budget
  namespace: checkout-dev
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.memory: 32Gi
    pods: "40"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: checkout-container-bounds
  namespace: checkout-dev
spec:
  limits:
    - type: Container
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "2"
        memory: 4Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
~~~

### Những điều cần hiểu

- `ResourceQuota` ở namespace kiểm soát việc tạo/cập nhật các đối tượng theo resource quota semantics. Nó **không chia CPU công bằng lúc chạy**, không tạo node và không đảm bảo workload đạt maxReplica.
- `LimitRange` có thể áp default và giới hạn các resource của container/pod; kết quả còn phụ thuộc các admission controllers và policy đang bật.
- Nếu namespace có quota cho `limits.memory` nhưng các workloads không khai limit phù hợp, việc tạo có thể bị từ chối theo cấu hình/admission. Hãy dùng profile để cung cấp giá trị rõ.
- Tổng CPU requests tính cả các container liên quan theo cách Kubernetes tính resource của pod; init containers và pod overhead cần được hiểu theo phiên bản/semantics runtime.
- Một HPA có thể muốn thêm replicas nhưng pod mới bị quota deny; phải quan sát sự kiện và phân biệt với lỗi ứng dụng.
- `pods: "40"` không giới hạn mọi kiểu tài nguyên cloud hoặc chi phí của database/queue, cần quota/provider controls riêng.

**Không sử dụng các con số trên làm default production khi chưa có capacity plan và benchmark.**

## 17. Concurrency, connection budget và bảo vệ downstream

Một vấn đề thường bị bỏ qua: dù đủ CPU/RAM, hệ thống có thể không chịu được số request hoặc task đồng thời do database/queue/API downstream.

### Ví dụ connection budget

Giả sử mỗi instance của `orders-api` giữ tối đa 30 kết nối database. Nếu tăng từ 3 lên 12 instance, tổng giới hạn cấu hình có thể đạt 360 kết nối, chưa kể job và các consumer khác. Nếu database chỉ có 200 kết nối hữu dụng cho toàn bộ hệ thống, scale API có thể **làm tăng lỗi kết nối** thay vì cải thiện latency.

### Các biện pháp bảo vệ

- Đặt pool size per instance theo tổng connection budget và maxReplicas.
- Cung cấp connection proxy/pooling khi phù hợp, nhưng vẫn giữ giới hạn downstream.
- Dùng request concurrency limit, queue length và overload responses có retry hints phù hợp.
- Với worker, đặt max in-flight tasks và rate limit tới external API.
- Với batch, giới hạn parallelism và partitioning để tránh I/O burst.
- Theo dõi saturation ở tầng dependency, không chỉ tại workload được scale.
- Kiểm thử ứng dụng với peak load và degraded dependency.

### Backpressure phải có trong contract

Khi không còn capacity, hệ thống cần **từ chối/hoãn công việc có kiểm soát** chứ không tiếp tục nhận vô hạn rồi timeout. Với HTTP, có thể trả lỗi quá tải theo contract và bảo vệ retry storm. Với queue worker, có thể giảm polling/concurrency và để broker giữ backlog trong retention hợp lệ. Với scheduled jobs, có thể tạm hoãn/backfill theo business deadline.

**Mở rộng có trách nhiệm là tăng throughput hữu ích trong khi giữ khả năng phục hồi**, không chỉ làm số replica trên dashboard lớn lên.

## 18. Giới hạn compute không thay thế guardrail chi phí

Chi phí scale thường đến từ compute, storage, network, observability và downstream. Một workload tăng replicas cũng có thể tăng số log/traces, egress, DB connections hoặc số lần gọi dịch vụ tính phí.

### Bản đồ chi phí

| Nguồn | Khi scale tác động | Cần đo |
| --- | --- | --- |
| Compute containers/VM | Replica count × resource × thời gian | Idle, typical, peak và node overhead |
| Serverless/managed execution | Invocation, CPU/memory time, warm instances | Cold-start trade-off và pricing tier |
| Storage | Queue backlog, logs, temp files, snapshots | Retention, IOPS và data lifecycle |
| Network | Cross-zone/region, LB, egress, NAT | Đường đi và data transfer |
| Downstream | Database tier, external API usage, broker | Quyền, capacity và unit cost |
| Observability | Log/traces/metrics ingestion | Sampling/retention và cardinality |
| GPU/accelerators | Giữ capacity và time-to-start | Utilization, quotas, licensing |

**Quota không đồng nghĩa budget cap.** Trong một số mô hình compute, cloud bill có thể tăng do network, managed database hoặc requests ngay cả khi CPU requests được giữ nguyên. Nên kết hợp quotas, budget alerts, forecast và report theo team/environment với FinOps.

### Scale policy nên công bố giả định chi phí

Ví dụ một preview có thể nói: “nếu giữ tối đa 8 replicas trong một giờ, tổng CPU requests tương ứng là 4 CPU, chưa bao gồm sidecar, node overhead hoặc egress”. Đây là **ước lượng có điều kiện**, không phải đơn giá/chi phí chắc chắn.

## 19. Managed runtimes, functions và VM cũng cần các giới hạn tương đương

Không phải IDP nào cũng chạy toàn bộ workload trên Kubernetes. Mục tiêu là giữ **hợp đồng ngữ nghĩa** qua các runtime, đồng thời công bố khả năng khác nhau.

| Khía cạnh | Kubernetes/container orchestrator | Managed execution | VM/scale group |
| --- | --- | --- | --- |
| Scale ngang | Deployment/HPA, event scalers | Min/max instances hoặc concurrency theo provider | VM autoscaling group/instance pool |
| Scale dọc | CPU/memory profile, VPA/rollout | Instance size/tier nếu có | VM resize/image migration |
| Trigger | Resource/custom/external metrics | Request/event/queue theo service | Metrics hoặc orchestration riêng |
| Scale-to-zero | Cần controller/capability hỗ trợ | Tùy dịch vụ và dạng workload | Thường cần tự động hóa start/stop riêng |
| Quota | Namespace/team + cloud quota | Account/service/concurrency quotas | VM count, vCPU quota, resource group |
| Startup latency | Pod scheduling/image pull/node provisioning | Cold start/warm instances | VM boot/agent/app startup |
| Drain | Pod termination + app behavior | Termination semantics của provider | LB drain + process supervisor |

### Những câu hỏi phải kiểm chứng khi dùng managed service

- Service có hỗ trợ min/max instances và scale-to-zero không? Trong region/mức giá nào?
- Timeout của request/job/worker và startup budget là bao nhiêu?
- Maximum concurrency có được đảm bảo hay chỉ là cấu hình mục tiêu?
- Private networking, identity, secret manager và DNS endpoint có hoạt động theo policy?
- Khi vượt quota, request/task bị reject, queue hay throttle? Có thể xảy ra retry storm không?
- Loại instance, memory/CPU tier, availability và capacity có cố định theo region không?

Không ghi vào catalog “supports autoscaling” chỉ vì nhà cung cấp dùng từ serverless. **Support profile cần có version, capability và giới hạn đã kiểm thử.**

## 20. Thiết kế gói scaling profile theo môi trường

Đội nền tảng nên công bố **ScalingProfile** hoặc năng lực tương đương. Đây là một schema nội bộ minh họa; nó không phải Kubernetes CRD hoặc API tiêu chuẩn có sẵn.

~~~yaml
apiVersion: idp.example/v1
kind: ScalingProfile
metadata:
  id: http-balanced
  version: 2.1.0
  ownerRef: group:default/platform-team
spec:
  supportedKinds: [onlineService]
  policies:
    development:
      minReplicasDefault: 1
      maxReplicasDefault: 2
      maxReplicasHard: 4
      allowedSignals: [cpu]
      allowScaleToZero: false
    staging:
      minReplicasDefault: 2
      maxReplicasDefault: 4
      maxReplicasHard: 8
      allowedSignals: [cpu, requestRate]
      allowScaleToZero: false
    production:
      minReplicasDefault: 2
      maxReplicasDefault: 8
      maxReplicasHard: 16
      allowedSignals: [cpu, requestRate]
      allowScaleToZero: false
  resourceBounds:
    cpuRequestMin: 100m
    cpuRequestMax: 2000m
    memoryRequestMin: 128Mi
    memoryLimitMax: 4Gi
  guardrails:
    quotaPolicyRef: owner-environment-budget
    requireReadiness: true
    requireGracefulTermination: true
    prohibitUnapprovedPublicExposure: true
  observability:
    scalingDashboardProfile: http-scaling-standard
~~~

Các con số chỉ có ý nghĩa **ví dụ thiết kế**. Khi hiện thực cần có validation `minReplicas <= maxReplicas`, quota/capacity theo owner, SLO, provider capability và compatibility tests. Một profile có `maxReplicasHard=16` vẫn không có quyền vượt namespace/cloud quota hoặc được bảo đảm capacity đủ 16 replicas.

### Tách profile khỏi quyền của người gọi

- **Profile** định nghĩa lựa chọn/giới hạn đã được team platform kiểm chứng.
- **Owner quota** xác định ngân sách cụ thể của nhóm và environment.
- **Caller authorization** xác định ai được đổi cấu hình workload.
- **Policy/security** bảo vệ environment, dữ liệu và mức ưu tiên.
- **Provider** xác định khả năng thật để thực thi.
- **Observed runtime** cho biết kết quả sau khi áp.

Chỉ khi các tầng đều phù hợp mới cho Apply.

## 21. WorkloadIntent: developer chọn mục tiêu nhưng không cần biết hạ tầng bên dưới

Một interface self-service có thể chỉ yêu cầu loại workload, môi trường, profile và một số override được cho phép.

~~~yaml
# Schema IDP minh họa; không dùng nguyên văn như Kubernetes manifest
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  kind: onlineService
  environment: production
  artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_DIGEST
  runtimeProfileRef: http-standard@3.2.0
  scaling:
    profileRef: http-balanced@2.1.0
    minReplicas: 3
    maxReplicas: 8
    signal:
      type: cpuUtilization
      targetPercentOfRequest: 65
  resources:
    cpuRequest: 500m
    memoryRequest: 512Mi
    memoryLimit: 1Gi
  dependencies:
    - bindingRef: database:checkout-prod/orders
  availability:
    serviceClass: business-critical
~~~

**Đây là hợp đồng minh họa, không phải field được hỗ trợ sẵn bởi mọi IDP.** `business-critical` không nên tự nâng priority hoặc nhận capacity reserved nếu chưa được phê duyệt. `ownerRef` trong payload cũng không phải bằng chứng caller thuộc team đó.

### Validate liên trường

- `minReplicas <= maxReplicas`.
- Max/min nằm trong profile, quota, environment, provider và service class.
- CPU target chỉ có nghĩa khi metrics nguồn đủ và CPU request hợp lệ.
- Memory request/limit và CPU requests phù hợp policies.
- Loại workload hỗ trợ signal đã chọn; worker không được mặc định dùng HTTP requestRate.
- Dependency/binding có quyền và downstream budget đáp ứng maxConcurrency/replicas.
- Thay đổi có thể tạo rolling update hoặc dịch chuyển capacity; có plan phù hợp.

## 22. Preview: phân biệt requested, allowed, planned và available

Trước khi scale, developer nên nhìn thấy **điều mình yêu cầu** và **điều hệ thống thực tế có thể đáp ứng**.

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Requested replicas | Min=3, max=8 | Ý định app owner |
| Profile ceiling | Hard max=16 ở production | Dải nền tảng hỗ trợ |
| Team quota | Còn 5 CPU requests | Quyền sử dụng tài nguyên theo scope |
| Estimated peak requests | 8 × 500m = 4 CPU (chưa tính overhead) | Để đánh giá ngân sách |
| Capacity headroom | Node/zone resource khả dụng theo snapshot | Tín hiệu, không phải guarantee |
| Dependency limit | Database connections/quota | Trần concurrency thực tế |
| Rollout effect | HPA target thay, pod template có thể rollout khi đổi resources | Dự báo gián đoạn |
| Cost impact | Dải ước lượng idle/typical/peak | Quyết định TCO |
| Policy decision | ALLOW, DENY hoặc APPROVAL_REQUIRED | Được áp theo quyền nào |
| Validation evidence | Load test/SLO/capability revision | Vì sao cấu hình được hỗ trợ |

**Không trình bày số capacity tức thời từ provider như lời hứa bất biến.** Nếu cần capacity reservation, xây hợp đồng reservation/expiry riêng và xác minh nó được nhà cung cấp hoặc hệ thống resource allocator thực sự bảo đảm.

### JSON plan minh họa

~~~json
{
  "operationId": "op-scale-8127",
  "workloadRef": "component:default/orders-api",
  "environment": "production",
  "scalingProfile": "http-balanced@2.1.0",
  "requested": {"minReplicas": 3, "maxReplicas": 8},
  "resourceSizing": {"cpuRequest": "500m", "memoryRequest": "512Mi"},
  "estimatedMaxCpuRequests": "4",
  "quota": {"status": "WITHIN_DECLARED_BUDGET"},
  "capacity": {"status": "NOT_RESERVED", "observedAt": "2026-12-01T09:00:00Z"},
  "decision": "ALLOW",
  "policyVersion": "runtime-capacity-policy-v5",
  "status": "PREVIEW_ONLY"
}
~~~

Ví dụ trên **không phải dữ liệu thực**; nếu một plan chưa kiểm tra downstream, policy không nên ghi `ALLOW` cho apply production. Một hệ thống thực cần ghi chi tiết điều kiện và scope của `ALLOW`, các giả định chưa kiểm chứng, thời gian hiệu lực plan và revision của desired workload.

## 23. Self-service API, quota reservation và cạnh tranh đồng thời

Việc cho nhiều team scale cùng lúc đặt ra vấn đề **race condition**. Hai request đều nhìn thấy “còn 4 CPU” rồi cùng đặt 4 CPU có thể làm oversubscribe nguồn capacity đã được tổ chức hứa dành riêng.

### API tham khảo

~~~text
POST /v1/runtime-scaling/validate
POST /v1/runtime-scaling/plan
POST /v1/runtime-scaling/apply
GET  /v1/runtime-operations/{operationId}
GET  /v1/workloads/{workloadId}/capacity
~~~

Đường dẫn là **ví dụ nội bộ**, không phải API có sẵn. Trình tự hợp lý:

1. Xác thực caller và quyền thay workload thuộc owner/environment.
2. Resolve workload/profile/schema version, current desired/observed revision.
3. Validate signal, bounds, quota, policy và provider capabilities.
4. Tạo plan có before/after, expected revision, chi phí và tác động.
5. Tại Apply, **đánh giá lại** quyền và quota, tránh dùng preview cũ.
6. Nếu áp dụng reservation thực, đặt giữ chỗ nguyên tử với thời hạn và scope.
7. Ghi operation state, cập nhật desired state qua controller/provider có quyền hẹp.
8. Đọc lại HPA/Deployment/VM pool và quan sát ready instances, backlog, SLI.
9. Hoàn tất, chặn, retry hoặc chuyển partial failure với reason code rõ.

### Idempotency và revision control

Retry cùng idempotency key/payload phải trả lại cùng operation thay vì tạo resource/scale plan mới. Dùng key cũ với payload khác phải bị từ chối. Với optimistic concurrency, một plan cho revision R10 không được ghi đè thay đổi R11; API nên trả conflict và yêu cầu re-plan.

### Quota approval không nên là quyền vĩnh viễn

Một sự kiện traffic đặc biệt có thể cần tạm tăng maxReplicas hoặc quota trong 48 giờ. Approval phải gắn **resource, environment, diff, thời hạn, owner, policy version và rollback condition**. Sau hết hạn, hệ thống cần đánh giá trạng thái actual và giảm về ngưỡng bình thường **an toàn**, không xóa pod đang xử lý nghiệp vụ bất chấp draining.

## 24. Field ownership giữa HPA, GitOps, scheduler và các controller khác

Khi có nhiều controller, cùng một field như `spec.replicas` dễ bị tranh chấp.

| Trường | Chủ sở hữu thường gặp | Quy tắc |
| --- | --- | --- |
| Deployment pod template resources | GitOps/manifest owner | Đổi qua PR/controller, có rollout |
| Deployment replica count khi HPA bật | HPA qua scale subresource | GitOps cần cấu hình tránh ghi đè liên tục |
| HPA min/max và metric targets | Approved scaling intent/controller | Developer chỉnh trong dải và policy |
| Node pool size | Cluster autoscaler/provider control | Không cho app trực tiếp sửa tùy ý |
| KEDA ScaledObject/trigger | Event scaling control plane | Không chạy thêm controller conflict trên cùng target |
| CronJob concurrency/parallelism | Batch runtime profile | Chủ workflow kiểm tra side effects |
| Capacity reservation | Platform allocator nếu có | Gắn TTL, scope và atomicity riêng |

**Khuyến nghị:** một trường có một nguồn sự thật và một đường reconcile có thẩm quyền. Nếu portal patch trực tiếp Deployment replicas trong khi HPA còn quản chúng, số vừa nhập có thể biến mất ở vòng reconcile kế tiếp; đây là lỗi thiết kế self-service UX, không phải “developer chọn sai”.

### Drift hợp lệ hay vi phạm?

Một workload có HPA muốn 6 replica thay vì min=2 **không phải drift**. Desired scalable state gồm min/max/target, còn current replicas là kết quả điều khiển động. Drift thực xảy ra khi cấu hình HPA, quota, workload identity hoặc runtime profile bị sửa ngoài đường được phép hoặc observed không khớp desired config.

## 25. Chống dao động, scaling loops và những giới hạn ổn định

Tải có thể dao động nhanh. Một scaler phản ứng tức thì với mọi biến động có thể liên tục tăng/giảm instance, kéo theo cache misses, connection churn và chi phí.

### Các biện pháp thường dùng

- **Sampling windows:** metrics được tính qua một cửa sổ đủ đại diện.
- **Stabilization/hysteresis:** giảm replica chậm hơn tăng replica khi phù hợp SLO.
- **Step limits:** giới hạn số replica hoặc tỷ lệ thay đổi trong mỗi khoảng.
- **Cooldown:** tránh scale liên tục khi load biến động hoặc cold start kéo dài.
- **Readiness-aware control:** xem thời gian startup và số ready instances.
- **Downstream-aware ceiling:** áp giới hạn concurrency/pool size theo dependency.
- **Rate limiting:** bảo vệ ứng dụng khi burst vượt capacity có thể cấp.

Không có một ngưỡng cooldown đúng cho mọi runtime. Đặt quá dài có thể không theo kịp traffic; quá ngắn có thể dao động. Test với traffic burst, step change, traffic giảm nhanh và lỗi metrics/provider.

### Một chỉ số cần theo dõi

**Time to effective capacity** = từ lúc tín hiệu đủ điều kiện trigger tới lúc tài nguyên mới **thực sự sẵn sàng xử lý công việc**, không chỉ lúc HPA desired tăng. Bao gồm metrics delay, controller reconcile, node provisioning, image pull, startup và readiness; có thể lớn hơn đáng kể so với chu kỳ scaler.

## 26. Capacity, SLO và resilience: không đổi độ tin cậy lấy replica count

Một production workload quan trọng cần capacity để chịu failure domain và rollout, không chỉ đủ cho traffic trung bình.

### Thiết kế theo SLO và failure

| Kịch bản | Câu hỏi về capacity |
| --- | --- |
| Mất một instance | Số instance còn lại có xử lý tải trong SLO không? |
| Mất một zone | Region/zone còn lại có đủ tài nguyên và route được phép không? |
| Rollout cần thêm pod | Quota/node headroom có cho `maxSurge` không? |
| Scale-up chậm | Buffer/backpressure hoặc warm capacity có giữ SLO không? |
| Broker outage | Worker có retry/backoff và queue retention phù hợp không? |
| DB degraded | Scale thêm app có làm DB xấu hơn không? |
| Managed provider quota hit | Khi throttle/deny thì hệ thống xử lý ra sao? |
| Metric pipeline outage | Scaler dùng giá trị nào, có cảnh báo và fallback có kiểm soát không? |

**Thêm replicas không tự mang lại HA** nếu toàn bộ đặt trên cùng node/zone, dùng một database duy nhất hoặc có lỗi logic chung. Cần topology placement, readiness, traffic routing, storage durability và runbooks.

### PDB có vai trò giới hạn

PDB có thể giới hạn một số voluntary disruptions, nhưng **không bảo đảm** cluster luôn có đủ capacity. Nếu chính sách vừa yêu cầu mọi replica luôn available vừa không có node headroom, maintenance có thể không tiến hành được. Cần phối hợp SLO, disruption policy và kế hoạch capacity.

## 27. Hợp đồng quota, denied request và ngoại lệ cần giải thích được

Một developer nhận `403 Forbidden` khi tăng maxReplicas có thể không biết vì sao. API/portal nên trả **reason code và đường xử lý**.

| Reason code minh họa | Nguyên nhân | Hành động developer |
| --- | --- | --- |
| `PROFILE_MAX_EXCEEDED` | Vượt dải profile đã hỗ trợ | Chọn profile khác hoặc yêu cầu review |
| `TEAM_QUOTA_INSUFFICIENT` | Thiếu quota theo owner/environment | Giảm sizing/replicas, xin quota |
| `PROVIDER_CAPACITY_UNAVAILABLE` | Runtime không có capacity theo constraint | Đổi pool/region được phép hoặc chờ/assessment |
| `UNSUPPORTED_SCALING_SIGNAL` | Metrics/controller không hỗ trợ | Chọn signal được duyệt |
| `DEPENDENCY_CAPACITY_RISK` | DB/broker/API có giới hạn bị đe dọa | Giảm concurrency hoặc capacity plan |
| `MIN_MAX_CONFLICT` | Min lớn hơn max | Sửa intent |
| `SCALE_TO_ZERO_NOT_SUPPORTED` | Runtime/loại workload thiếu trigger | Dùng profile khác |
| `PRODUCTION_APPROVAL_REQUIRED` | Thay đổi blast radius lớn | Nộp plan/evidence |
| `OWNER_NOT_AUTHORIZED` | Caller thiếu quyền với workload | Yêu cầu quyền đúng |
| `STALE_PLAN_REVISION` | Desired revision đã đổi | Re-plan trước apply |

Không cho phép developer “khắc phục” bằng cách tự dùng token quản trị để sửa HPA, node pool hoặc quota. Golden path phải cung cấp **đường tăng năng lực chính thức** mà vẫn giữ audit và quyền hạn.

## 28. Quan sát autoscaling: nhìn vào quyết định, tài nguyên và kết quả

Một dashboard chỉ vẽ `currentReplicas` không đủ để điều tra. Cần theo dõi các tín hiệu ở cả control plane và data plane.

| Nhóm metric | Ví dụ | Điều cần phân tích |
| --- | --- | --- |
| Scaler decision | Current/desired replicas, target metric, decision reason | Vì sao scale hoặc không scale? |
| Readiness | Ready replicas, startup duration, Pending pods | Scale có hiệu lực không? |
| Utilization | CPU/memory working set, throttling, OOM | Sizing và limit có phù hợp? |
| Queue worker | Backlog, oldest message age, processing rate, retries/DLQ | Work đã xử lý kịp chưa? |
| Scheduled job | Queue wait, active jobs, run duration, missed deadline | Hoàn tất theo kỳ nghiệp vụ không? |
| Downstream | DB connections, 429, broker throttle, external quota | Scale có đẩy lỗi sang nơi khác không? |
| Capacity | Node allocatable/requests, unschedulable, IP/GPU availability | Có thiếu nguồn lực không? |
| Cost | Compute hours, network/egress, managed-service units | Giá của lựa chọn mở rộng |
| Policy | Quota denies, approval lead time, out-of-range requests | Có ma sát DX và fairness issues? |

Với số liệu từ Kubernetes, cần phân biệt **requests/limits**, **actual utilization** và **allocatable node capacity**. Với cloud managed runtimes, chỉ số capacity và concurrency có thể có semantics khác; không nên trộn vào dashboard mà không chuẩn hóa.

### Độ mới dữ liệu quan trọng

Khi scaler nhìn thấy metrics 5 phút trước nhưng UI hiển thị như thời gian thực, developer có thể đưa ra kết luận sai. Telemetry nên có observed timestamp và báo missing/stale data. Không đưa user email, random operation IDs, message IDs hay secret vào metric labels high-cardinality.

## 29. Test mở rộng: tải bình thường chưa đủ

Một platform chỉ thử scale từ 1 lên 2 replica trong điều kiện ổn định chưa đủ để tuyên bố hỗ trợ workload production.

### Bộ test theo kịch bản

| Test | Mục tiêu |
| --- | --- |
| Baseline load | Xác định throughput/latency/saturation của mỗi instance |
| Sudden burst | Đo time-to-effective-capacity và error behavior |
| Prolonged peak | Kiểm tra maxReplicas, resource limits và chi phí |
| Downstream saturation | Xác minh backpressure, không tạo retry storm |
| Scale-down under load | Kiểm tra graceful shutdown, connection draining |
| Queue redelivery | Worker idempotent khi crash sau commit trước ack |
| Poison messages | Retry giới hạn, DLQ có alert |
| Scheduler overlap | Job không nhân đôi logical period |
| Quota exhaustion | API/scaler trả reason, không ảnh hưởng tenant khác |
| Node shortage / slow provision | Pod Pending, alert và fallback phù hợp |
| Metrics outage | Không điều khiển theo dữ liệu lỗi một cách nguy hiểm |
| Wrong signal | HPA CPU không phù hợp được phát hiện bằng SLI |
| Capacity burst in neighboring tenant | Fairness và resource contention được xử lý |
| Scale-to-zero wakeup | Trigger, cold-start latency và business contract |
| Multi-zone failure | Topology/capacity/failover và dữ liệu được xác minh |
| Managed provider throttle | Hệ thống giới hạn concurrency/retry hợp lý |

### BDD: HTTP peak

~~~text
Given: orders-api dùng approved http-balanced scaling profile
And:   mỗi instance có resource request, readiness và graceful drain
And:   team-checkout có quota phù hợp mức test
When:  tải HTTP tăng tới ngưỡng đã đo
Then:  scaler tăng desired replicas trong bounds đã duyệt
And:   runtime chỉ route tới ready instances
And:   các chỉ số latency/error, DB connections và capacity được ghi
And:   nếu quota/capacity thiếu thì operation hiển thị lý do thật
~~~

### BDD: worker redelivery

~~~text
Given: payment-events-worker scale theo queue backlog và bị giới hạn concurrency
And:   message E có business idempotency key K
When:  worker commit side effect nhưng crash trước khi ack
Then:  broker có thể redeliver E theo semantics đã công bố
And:   xử lý lặp không gây side effect trùng với K
And:   scaler không vượt downstream và quota guardrails
~~~

### BDD: quota theo môi trường

~~~text
Given: developer có quyền quản lý orders-api trong dev
And:   profile dev chỉ cho một dải replicas hẹp
When:  developer gửi request vượt hard max của profile
Then:  API từ chối trước khi tạo tài nguyên ngoài quota
And:   giải thích PROFILE_MAX_EXCEEDED kèm lựa chọn hợp lệ
And:   không chỉnh quota hoặc node pool bằng quyền admin dự phòng
~~~

Chạy các phép thử trên **sandbox/tenant có hạn mức và dữ liệu đã làm sạch**. Fault injection lên production phải thuộc một chương trình riêng có review, không phải yêu cầu ngầm của một project template.

## 30. Vận hành profile khi nhu cầu thay đổi

Một runtime scaling profile là **sản phẩm có vòng đời**. Nó cần owner, version, support window, changelog, migration path và telemetry phản hồi.

### Một vòng phát hành an toàn

1. Thu thập metrics: quota denial, saturation, cold start, OOM, cost và feedback developer.
2. Đề xuất thay đổi: signal mới, maxReplicas, quota per env hoặc stabilization period.
3. Kiểm tra compatibility với HPA/event scaler, runtime provider, node pool và ứng dụng đại diện.
4. Chạy load/failure tests cho dev/staging/production-like scenarios.
5. Canary theo cohort được duyệt, đo time-to-ready, error budget và cost.
6. Publish version mới kèm dải hỗ trợ, override và nguyên nhân thay đổi.
7. Inventory consumers của version cũ và kế hoạch migration/exception.
8. Kiểm chứng observed revision của workload đã nhận thay đổi.

**Nâng project template không tự cập nhật các runtime scaling profiles của service đã sinh trước đây.** Một số cấu hình nằm trong repository, một số ở GitOps/control plane; cần xác định source of truth và đưa thay đổi tới consumers qua PR, controller rollout hoặc quy trình khác có thẩm quyền.

### Thay đổi breaking cần xử lý riêng

Giả sử profile cũ cho `maxReplicas=20`, profile mới giảm còn 8 do bảo vệ database. Không được tự sửa production workload vào thời điểm bất kỳ rồi giả định không ảnh hưởng SLO. Cần hiểu tải, thông báo owner, cấp capacity/connection alternatives, canary và lịch chuyển. Nếu thay đổi vì rủi ro bảo mật nghiêm trọng, có thể cần enforcement gấp theo quyết định incident/policy; vẫn phải có audit và hành động giảm ảnh hưởng.

## 31. Tình huống tổng hợp: Checkout scale đúng theo từng môi trường

**Bối cảnh:** IDP có container runtime cho API và worker, cùng scheduler cho job đối soát. Đội platform hỗ trợ ba environment và các profiles đã phê duyệt.

### A. `orders-api` trong development

Developer chọn `http-balanced` ở dev, min=1/max=2, CPU request theo profile. Do traffic thử nghiệm thấp, tốc độ phản hồi quan trọng hơn khả năng xử lý peak. Nếu muốn scale-to-zero cho preview, portal chỉ cho chọn profile có trigger/wakeup đã được kiểm thử; không tự đưa min về 0 khi controller không hỗ trợ.

**Khi test tăng tải:** nếu CPU usage cao nhưng DB bị giới hạn connection, developer nhìn dashboard cả API và DB, không tăng replicas bừa bãi.

### B. `orders-api` trong production

Application owner cung cấp SLO, peak traffic, load test và ngân sách dependency. Platform chọn min replicas phù hợp topology/failure domains và một max đã được đo. HPA theo CPU hoặc request metrics đã được kiểm chứng; có stabilization và node headroom để rollout. Nếu maxReplicas chạm trần, alert chỉ rõ bottleneck và phương án tăng quota/connection.

**Không hứa “scale lên 8 là xong”**: phải thử mất zone, backend readiness, DB saturation và p95/p99 theo traffic.

### C. `payment-events-worker` trong staging và production

Worker dùng backlog/lag scaling profile; maxReplicas bị chặn bởi tổng in-flight tasks và database throughput. Trong staging, fault test tạo message trùng và worker crash; hệ thống phải idempotent. Trong production, scaler có quyền dùng external metric được broker cung cấp, nhưng không có quyền sửa queue của team khác.

Khi lag tăng vì database outage, policy/backpressure giảm xử lý thay vì cố khởi chạy 100 consumers.

### D. `daily-reconciliation` đúng deadline

Job chạy mỗi ngày, profile định nghĩa concurrency, parallelism, timeout và retry. Ngày bình thường job dùng một worker; trong đợt backfill nhiều kỳ, team đề xuất parallelism cao hơn nhưng phải kiểm tra database IOPS, idempotency và quota. Nếu deadline không đạt vì chờ node, platform đánh giá capacity/priority và lịch; không chỉ tăng `activeDeadlineSeconds` để che lỗi.

### E. Bảng lựa chọn theo môi trường (minh họa)

| Workload | Dev | Staging | Production | Bằng chứng quan trọng |
| --- | --- | --- | --- | --- |
| `orders-api` | Min nhỏ, cost bounded | Tải thử + rollout | SLO-based min/max, HA, headroom | Latency/error và ready replicas |
| `payment-events-worker` | Consumer hạn chế | Test duplicate/rebalance | Queue lag scaling + downstream cap | Oldest age, DLQ, idempotency |
| `daily-reconciliation` | Manual/test runs | Schedule/overlap test | Deadline + logical period + capacity | Last success, missed periods |

**Đây không phải quota thực tế của một công ty.** Các lựa chọn cần được điền bằng approved capability profiles, owner quotas và dữ liệu benchmark của môi trường triển khai thật.

### Khi một request vượt khả năng

Developer tăng worker maxReplicas từ 8 lên 40. API nhận diện yêu cầu vượt profile và kiểm tra downstream; portal hiển thị `PROFILE_MAX_EXCEEDED` và `DEPENDENCY_CAPACITY_RISK`, cho chọn profile chuyên biệt hoặc tạo assessment có kế hoạch thử tải. Đây là **self-service có ranh giới hỗ trợ**, không phải thất bại của platform engineering.

## 32. Checklist nghiệm thu lựa chọn mở rộng và giới hạn năng lực

### Workload và scaling contract

- [ ] Workload được phân loại online API, queue worker, batch/scheduled, stateful hoặc specialized.
- [ ] Có lựa chọn mở rộng ngang/dọc/event/scheduled/scale-to-zero được **runtime provider** hỗ trợ và thử nghiệm.
- [ ] Scaling signal có định nghĩa, đơn vị, độ mới và quan hệ thực với tải/SLI.
- [ ] Min/max, stabilization, cooldown, startup và draining được nêu rõ.
- [ ] Worker có retry/idempotency, max in-flight và downstream backpressure.
- [ ] Job có deadline, parallelism, concurrency, logical period và retry semantics.

### Chính sách theo môi trường

- [ ] Mỗi environment có quota, supported profiles, approval và cost budget riêng.
- [ ] Quota per workload/team/environment/cluster không mâu thuẫn nhau.
- [ ] Các môi trường có dữ liệu nhạy cảm không dùng cùng quyền cloud/secret với sandbox.
- [ ] Profile chỉ hỗ trợ các vùng, provider, node pools và capability có bằng chứng.
- [ ] Priority và capacity reservations không tự cấp từ dữ liệu do caller khai.
- [ ] Production đã xét zone/node failure và rollout headroom.

### Tự phục vụ và kiểm chứng

- [ ] API xác thực người gọi và owner, kiểm tra schema/semantics/quota tại apply.
- [ ] Preview thể hiện requested, policy allowed, capacity headroom, cost assumptions và provider limitations.
- [ ] Idempotency, optimistic concurrency, operation states và provider readback có mặt.
- [ ] GitOps/HPA/event scaler/node autoscaler có field ownership rõ, không tranh replicas.
- [ ] Catalog hiển thị profile version, scaling bounds, owner, desired/ready và links quan sát.
- [ ] Test load burst, queue lag, metrics outage, node shortage, quota deny và scale-down.
- [ ] Theo dõi time-to-effective-capacity, error/latency, backlog, deadline và cost.
- [ ] Profile nâng version có test, migration, inventory consumers và support window.

### Câu hỏi tự luyện

1. Vì sao HPA `maxReplicas=20` không chứng minh cluster có đủ capacity cho 20 pod?
2. Khi CPU của worker thấp nhưng backlog tăng, nên dùng tín hiệu nào và kiểm tra downstream ra sao?
3. Trường hợp nào scale-to-zero giúp giảm chi phí nhưng vi phạm latency SLO?
4. ResourceQuota và LimitRange khác nhau thế nào? Chúng có thay node autoscaler không?
5. Vì sao thay CPU request có thể ảnh hưởng HPA CPU utilization ngay cả khi traffic không đổi?
6. Nếu API tăng replicas nhưng số kết nối database vượt trần, khắc phục ở tầng nào?
7. Tại sao cần tách business deadline của job khỏi activeDeadlineSeconds của controller?
8. HPA và GitOps cùng sửa `spec.replicas` có thể gây hiện tượng gì?
9. Một quota exception production hết hạn có nên tự kill mọi pod vượt trần không?
10. Khi staging quá nhỏ so với production, các loại lỗi scaling nào có thể bị bỏ sót?

**Kết luận:** cung cấp lựa chọn mở rộng và giới hạn năng lực theo môi trường là cách Internal Developer Platform biến autoscaling, quota và capacity planning thành **một hợp đồng tự phục vụ có kiểm chứng**. Developer được chọn profile và tham số phù hợp tải ứng dụng; nền tảng kiểm soát quyền, tài nguyên dùng chung, môi trường và chi phí; service catalog cùng observability cho thấy cấu hình mong muốn và hiệu quả thực tế. Thành công của golden path không nằm ở việc tăng được bao nhiêu replica, mà ở **khả năng xử lý công việc đúng hạn, giữ SLO, không làm quá tải downstream và không vượt phạm vi được tổ chức hỗ trợ**.
