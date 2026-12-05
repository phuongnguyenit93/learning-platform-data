# Autoscaling theo tín hiệu bão hòa và giới hạn downstream

## Mục tiêu

Autoscaling điều chỉnh số replica theo nhu cầu tải. Với ứng dụng JVM, scale theo CPU đơn lẻ thường chưa đủ: service có thể bão hòa ở executor queue, connection pool, heap, request concurrency hoặc thời gian chờ; trong khi CPU vẫn thấp vì thread đang block. Ngược lại, CPU cao có thể đến từ một dependency chậm hoặc retry storm, và thêm replica sẽ tạo thêm request xuống dependency đang quá tải.

Một chiến lược an toàn phải quan sát hai phía:

- **Saturation của service**: service còn khả năng nhận thêm công việc hay đang cạn worker, queue, connection, CPU hoặc memory?
- **Headroom của downstream**: database, HTTP dependency, broker hoặc quota bên ngoài còn nhận thêm tải hay không?

Autoscaling chỉ nên tăng replica khi capacity bổ sung có thể xử lý thêm công việc mà không vượt giới hạn tài nguyên và quota ở các tầng sau.

Sau bài học, người học có thể:

- Phân biệt utilization, saturation, throughput và latency.
- Chọn metric autoscaling phù hợp với bottleneck.
- Hiểu HPA control loop, metric types và cách tính desired replicas.
- Scale theo queue depth, queue age, concurrency và request rate.
- Kết hợp CPU/memory metrics với custom hoặc external metrics.
- Tính tổng downstream concurrency và connection budget theo replica.
- Nhận diện khi scale out làm khuếch đại overload.
- Thiết kế scale-up/scale-down policy có stabilization.
- Xử lý JVM startup, JIT warm-up, cache warm-up và readiness.
- Phối hợp HPA với admission control, bulkhead, circuit breaker và retry budget.
- Kiểm thử autoscaling dưới tải tăng, giảm và dependency degradation.

Các ví dụ dùng Kubernetes HPA v2 và metric giả định. Tên metric, adapter và hành vi cụ thể phụ thuộc cluster, monitoring stack, JDK và workload; phải xác minh trên môi trường thực tế.

## 1. Autoscaling giải quyết bài toán nào?

Một service cần đủ replica để xử lý tải hiện tại và đủ headroom cho burst. Quá ít replica làm latency và queue tăng; quá nhiều replica làm tăng chi phí, connection, memory và tải lên dependency.

Autoscaling cố gắng duy trì một tín hiệu vận hành quanh target bằng cách thay đổi replica count:

~~~text
Incoming load
     |
     v
Service replicas
     |
     +----> Observe saturation metrics
     |
     +----> Observe downstream headroom
                    |
                    v
             Scaling controller
                    |
                    v
          Desired replica count
                    |
                    v
          Scheduler / new Pods
                    |
                    v
             Added capacity
~~~

Autoscaling là vòng điều khiển có độ trễ. Metric phải được thu thập, tổng hợp, đánh giá, Pod phải được schedule, image phải khởi động và ứng dụng phải sẵn sàng. Không thể xem scale out là phản ứng tức thời với từng request.

## 2. Utilization, saturation, throughput và latency

Các tín hiệu này mô tả những khía cạnh khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Utilization | Tài nguyên đang được dùng bao nhiêu? | CPU 70%, heap 65% |
| Saturation | Có bao nhiêu công việc không được phục vụ ngay? | Queue depth 200, pending connection 30 |
| Throughput | Service xử lý được bao nhiêu công việc? | 800 request/giây |
| Latency | Một công việc mất bao lâu? | p99 900 ms |
| Errors/rejections | Có bao nhiêu công việc thất bại hoặc bị từ chối? | 429, 503, timeout |

CPU utilization thấp không chứng minh service còn capacity. Worker có thể đang chờ connection, lock hoặc downstream. CPU cao cũng không chứng minh cần thêm replica nếu CPU tăng do retry hoặc một dependency đã quá tải.

Saturation thường là tín hiệu sớm hữu ích: queue wait, pending acquisition, in-flight count gần cap hoặc số request bị reject tăng.

## 3. Chọn metric phản ánh bottleneck thật

Chọn metric theo loại công việc:

| Bottleneck | Metric gợi ý |
| --- | --- |
| CPU-bound request | CPU usage, CPU throttling, runnable threads |
| Blocking executor | Active workers, queue depth, queue wait |
| Async dependency calls | In-flight calls, semaphore permits còn lại |
| Database | Pending connection, active connections, acquisition wait |
| Message consumer | Queue lag, oldest message age, processing concurrency |
| Memory/GC | Heap occupancy sau GC, allocation rate, GC pause |
| Downstream quota | Rate quota usage, 429/503, dependency latency |
| Ingress | Accepted request rate, concurrency và latency |

Không chọn metric chỉ vì nó có sẵn trong dashboard. Metric phải liên hệ với khả năng phục vụ thêm công việc và có semantics ổn định.

## 4. CPU autoscaling có giới hạn

HPA thường dùng CPU utilization so với CPU request của Pod. Ví dụ target 70% nghĩa là HPA so sánh mức CPU usage trung bình với request được khai báo, không phải với CPU limit.

CPU target phù hợp khi:

- CPU là bottleneck chính.
- Request CPU phản ánh tương đối đúng nhu cầu.
- Workload có quan hệ ổn định giữa CPU và throughput.
- Node còn capacity để schedule Pod mới.

CPU target có thể gây hiểu nhầm khi:

- Request CPU quá thấp hoặc quá cao.
- Workload chủ yếu block I/O.
- CPU limit thấp gây throttling.
- Retry storm làm CPU tăng mà downstream đã bão hòa.
- JVM startup/JIT warm-up tạo CPU spike ngắn.

Kết hợp CPU với queueing, latency và downstream signals để xác định hành động scale.

## 5. HPA control loop

Horizontal Pod Autoscaler đọc metric định kỳ, tính số replica mong muốn rồi cập nhật scale subresource của workload. Controller không trực tiếp tạo Pod; Deployment/ReplicaSet và scheduler thực hiện các bước tiếp theo.

~~~text
Metrics API / Custom Metrics / External Metrics
                    |
                    v
             HPA controller
                    |
                    v
        Calculate desired replicas
                    |
                    v
          Update scale subresource
                    |
                    v
          Deployment / ReplicaSet
                    |
                    v
              New Pods
                    |
                    v
       Scheduler and kubelet startup
                    |
                    v
          Readiness / serving traffic
~~~

HPA là feedback controller, không phải predictive scheduler. Nó phản ứng với metric đã quan sát; thời gian scrape, metrics adapter, reconciliation, scheduling và startup đều góp phần vào response time.

## 6. Công thức desired replicas

Với metric dạng average value hoặc utilization, công thức cơ bản:

\[
N_{\text{desired}} =
\left\lceil
N_{\text{current}} \times
\frac{M_{\text{current}}}{M_{\text{target}}}
\right\rceil
\]

Trong đó:

- N_current: số replica hiện tại.
- M_current: metric hiện tại theo semantics của HPA.
- M_target: metric target.

Ví dụ hiện có 4 Pod, CPU utilization trung bình 90%, target 60%:

\[
N_{\text{desired}} =
\left\lceil 4 \times \frac{90}{60} \right\rceil
= 6
\]

HPA có tolerance, stabilization, scaling policies, min/max replicas và cách xử lý metric thiếu dữ liệu. Công thức là mô hình cơ bản để hiểu hướng điều chỉnh, không thay thế hành vi controller của phiên bản Kubernetes đang chạy.

## 7. Resource, Pods, Object và External metrics

HPA v2 hỗ trợ nhiều loại metric:

| Metric type | Dùng khi | Ví dụ |
| --- | --- | --- |
| Resource | Metric tài nguyên chuẩn của Pod | CPU, memory |
| ContainerResource | Tài nguyên của một container trong Pod | CPU của container app, bỏ qua sidecar |
| Pods | Metric custom có giá trị theo từng Pod | In-flight requests per Pod |
| Object | Metric của một object Kubernetes | Requests trên Ingress hoặc Service |
| External | Metric ngoài object/Pod cụ thể | Queue lag, broker backlog, global quota usage |

Resource metrics thường được cung cấp qua Metrics Server. Custom và external metrics cần API adapter hoặc integration tương ứng, chẳng hạn Prometheus Adapter hoặc hệ thống metrics hỗ trợ HPA.

Đừng giả định chỉ cần khai báo metric trong HPA là metric tự xuất hiện. Kiểm tra API discovery, adapter availability và query semantics trước khi triển khai.

## 8. Ví dụ HPA theo CPU và queue metric

HPA có thể đánh giá nhiều metric; desired replica từ từng metric được tính riêng và controller chọn giá trị lớn nhất trong các kết quả hợp lệ.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: runtime-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: runtime-api
  minReplicas: 3
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
    - type: Pods
      pods:
        metric:
          name: http_in_flight_requests
        target:
          type: AverageValue
          averageValue: "40"
~~~

Ví dụ giả định metric http_in_flight_requests được expose theo từng Pod. Nếu metric adapter không cung cấp đúng label/series hoặc không có dữ liệu cho Pod, HPA có thể không tính được metric như mong đợi.

## 9. HPA theo queue depth

Queue depth hữu ích khi service xử lý message hoặc job bất đồng bộ. Nhưng queue depth tổng phải được diễn giải cùng số consumer và throughput.

Ví dụ:

- 1.000 message đang chờ.
- 10 consumer replica.
- Mỗi replica xử lý 20 message đồng thời.

Queue depth 1.000 có thể là backlog đáng kể, nhưng quyết định scale cần xem tốc độ đến, tốc độ xử lý, message age và downstream capacity.

Nếu queue depth chỉ tăng trong một burst ngắn rồi giảm, scale có thể đến quá muộn. Nếu message age liên tục tăng, service đang không theo kịp arrival rate.

Đối với queue, oldest message age hoặc estimated time to drain thường phản ánh urgency tốt hơn chỉ một snapshot depth.

## 10. Queue age và estimated drain time

Queue age cho biết công việc cũ nhất đã chờ bao lâu. Estimated drain time có thể ước lượng:

\[
T_{\text{drain}} =
\frac{Q_{\text{backlog}}}
{\mu_{\text{total}} - \lambda_{\text{arrival}}}
\]

Trong đó:

- Q_backlog: số công việc đang chờ.
- mu_total: tổng service rate của các consumer.
- lambda_arrival: arrival rate.

Công thức chỉ có ý nghĩa khi mu_total lớn hơn lambda_arrival và các rate tương đối ổn định. Nếu arrival rate bằng hoặc vượt service rate, queue không tự drain.

Scale consumer có ích khi downstream còn headroom và service rate tăng theo số replica. Nếu consumer bị giới hạn bởi một database có connection quota cố định, tăng consumer count có thể chỉ tăng pending connection.

## 11. Scale theo in-flight concurrency

Với request service, in-flight count phản ánh lượng công việc đang giữ tài nguyên. Có thể đặt target trung bình mỗi Pod:

~~~text
desired replicas =
ceil(total in-flight requests / target in-flight per Pod)
~~~

Ví dụ 600 request đang chạy và target 40 request/Pod:

\[
N_{\text{desired}} = \lceil 600 / 40 \rceil = 15
\]

Metric cần được định nghĩa nhất quán: tính request đã được admission, request đang thực thi hay cả request chờ queue? Không trộn các trạng thái khác nhau.

Nếu request giữ resource lâu vì downstream chậm, in-flight tăng có thể là dấu hiệu dependency saturation. Đừng tự động scale chỉ dựa trên in-flight mà không kiểm tra downstream.

## 12. Scale theo latency và SLO

Latency p95/p99 là tín hiệu gần với trải nghiệm người dùng, nhưng thường có nhiễu và có thể tăng do downstream. HPA cần metric có khả năng tổng hợp ổn định, trong khi percentile có thể thay đổi mạnh theo sample size.

Có thể dùng:

- Queue wait duration.
- Request concurrency.
- SLO burn rate hoặc latency threshold đã làm mượt.
- Accepted throughput so với capacity.
- Rejection rate.

Latency phù hợp làm guardrail hoặc tín hiệu bổ sung. Không nhất thiết scale trực tiếp từ một percentile ngắn nếu sample ít hoặc traffic dao động.

## 13. Saturation phải được đọc cùng throughput

Một service có queue depth cao nhưng throughput cũng tăng nhanh có thể đang hấp thụ burst thành công. Một service có queue depth tăng và throughput đi ngang cho thấy capacity không theo kịp.

Theo dõi cùng lúc:

- Arrival rate.
- Accepted rate.
- Completed rate.
- Queue depth và queue age.
- In-flight operations.
- Rejection/timeout rate.
- Service time.

Nếu arrival rate cao hơn completed rate trong thời gian dài, backlog sẽ tăng. Scale out chỉ hữu ích nếu thêm replica làm completed rate tăng mà không đẩy downstream vượt capacity.

## 14. Downstream headroom là điều kiện trước khi scale out

Một service có thể còn capacity nhưng dependency đã bão hòa. Ví dụ:

- Database connection pool đã đầy.
- Database CPU hoặc I/O latency tăng.
- HTTP provider trả 429.
- Search service có queue wait cao.
- Message broker throttling producer.

Nếu tăng replica trong tình huống này, tổng số request tới dependency có thể tăng và làm sự cố nặng hơn.

~~~text
                  Service saturation?
                         |
                 +-------+-------+
                 |               |
                No              Yes
                 |               |
          Do not scale       Check downstream
                                 |
                         +-------+-------+
                         |               |
                      Headroom         Saturated
                         |               |
                     Scale out      Shed / limit /
                                    circuit break
~~~

Downstream headroom phải được đánh giá theo quota và tổng caller, không chỉ theo một replica.

## 15. Tính tổng downstream concurrency

Nếu mỗi replica có thể tạo tối đa C operation đồng thời tới dependency và có N replica:

\[
C_{\text{downstream total}} =
N \times C_{\text{per replica}}
\]

Nếu một request tạo fan-out F operation đồng thời, giới hạn theo request có thể tạo:

\[
C_{\text{downstream total}} \leq
N \times C_{\text{request}} \times F
\]

Ví dụ:

- 12 replica.
- 20 request đồng thời mỗi replica.
- Mỗi request gọi tối đa 3 downstream operation song song.

Tổng potential có thể lên tới:

\[
12 \times 20 \times 3 = 720
\]

Nếu dependency chỉ hỗ trợ 200 operation đồng thời, scale out tới 12 replica mà không thay đổi bulkhead sẽ vượt capacity.

## 16. Connection pool budget khi replica tăng

Mỗi replica có thể tạo connection pool riêng. Tổng connection tối đa:

\[
K_{\text{total}} =
N_{\text{replicas max}} \times
K_{\text{pool per replica}}
\]

Phải tính cả:

- Deployment rollout surge.
- Worker hoặc migration job dùng chung database.
- Service khác dùng cùng database.
- Read/write pool riêng.
- Admin/monitoring connections.

Ví dụ 20 replica với pool max 30 có thể mở tối đa 600 connection. Nếu database chỉ dành 250 connection cho service, cấu hình này không an toàn dù mỗi Pod riêng lẻ có vẻ hợp lý.

## 17. Downstream signals cần theo dõi

| Downstream | Tín hiệu headroom |
| --- | --- |
| Database | Active/pending connections, query latency, CPU, lock wait, pool timeout |
| HTTP API | In-flight calls, 429/503, latency, quota remaining |
| Search | Queue wait, concurrent search, CPU/memory, rejection |
| Message broker | Consumer lag, broker throttling, partition throughput |
| Object storage | Request rate, in-flight transfer, 429/5xx, bandwidth |

Không chỉ dùng error rate. Dependency có thể chưa trả lỗi nhưng latency và queueing đã tăng đáng kể.

## 18. Downstream saturation nên làm gì?

Khi dependency chạm quota hoặc latency vượt ngưỡng:

- Giữ hoặc giảm concurrency gọi dependency.
- Dùng bulkhead và bounded queue.
- Từ chối sớm hoặc shed low-priority work.
- Mở circuit breaker khi failure/slow-call policy thỏa điều kiện.
- Cache hoặc trả degraded response nếu semantics cho phép.
- Giảm retry và áp retry budget.
- Giữ deadline end-to-end.
- Scale worker chỉ khi dependency có capacity bổ sung.

Autoscaler có thể scale service theo queue backlog trong khi một controller khác giới hạn downstream concurrency. Nhưng hai controller phải được thiết kế cùng nhau để không tạo vòng phản hồi đối nghịch.

## 19. Per-replica bulkhead và global quota

Semaphore trong mỗi JVM chỉ giới hạn replica đó. Nếu mỗi Pod có 20 permit và số Pod tăng từ 5 lên 20, tổng permit tăng từ 100 lên 400.

Các cách giữ global bound:

- Chia quota tĩnh theo số replica tối đa.
- Distributed limiter hoặc coordinator.
- Gateway áp quota chung.
- Cấp lease/token theo từng replica.
- Dùng downstream pool/quota thực sự là shared bottleneck.

Quota tĩnh đơn giản nhưng có thể lãng phí khi replica ít tải. Distributed quota linh hoạt hơn nhưng thêm latency và failure mode. Dù chọn cách nào, scale controller phải biết global downstream budget.

## 20. HPA và CPU request

CPU utilization target của HPA dựa trên CPU request. Nếu request quá thấp, usage/request có thể cao và HPA scale mạnh dù container còn limit headroom. Nếu request quá cao, utilization có thể thấp và HPA không scale dù CPU usage tuyệt đối đáng kể.

Ví dụ:

| CPU usage | CPU request | Utilization |
| ---: | ---: | ---: |
| 500m | 500m | 100% |
| 500m | 1000m | 50% |
| 500m | 250m | 200% |

Request cần phản ánh mức CPU hợp lý để scheduler và HPA có tín hiệu ổn định. Không điều chỉnh request chỉ để làm HPA đạt target mong muốn.

## 21. CPU throttling và HPA

CPU throttling có thể làm CPU usage tiến gần quota nhưng không cho biết đầy đủ mức độ chờ. HPA CPU utilization và cgroup throttling counters trả lời các câu hỏi khác nhau.

Nếu CPU limit thấp:

- CPU utilization có thể gần 100% hoặc cao tùy request.
- cgroup throttling tăng.
- Latency và queue wait tăng.
- HPA có thể scale out nếu CPU metric tăng.

Scale out có thể giúp khi mỗi Pod có quota đủ và node còn capacity. Nếu mỗi Pod vẫn có limit quá thấp hoặc node đã hết CPU, scale out không giải quyết bottleneck.

Cân nhắc custom metric throttled-period ratio hoặc throttled time làm tín hiệu cảnh báo/scale có kiểm soát, nhưng không dùng một mình. Tỷ lệ period bị throttled không phải phần trăm CPU capacity bị mất.

## 22. Memory autoscaling cần thận trọng

Memory usage không giảm ngay khi scale out vì:

- Mỗi JVM cần heap và metaspace riêng.
- Cache được nhân bản theo replica.
- Direct buffer và thread stack tăng theo process count.
- Class metadata và JIT code cache tồn tại ở từng JVM.
- Mỗi Pod có baseline memory khi idle.

Scale theo memory có thể làm tổng cluster memory tăng gần tuyến tính theo replica. Nếu memory cao do leak hoặc cache không bounded, scale out chỉ nhân bản vấn đề.

Dùng memory metrics để bảo vệ Pod và điều tra; scale theo memory chỉ phù hợp khi workload memory có quan hệ rõ với lượng request được phân bổ và cluster có headroom.

## 23. JVM startup và warm-up

Pod JVM mới chưa chắc có throughput bằng Pod đã chạy lâu:

- Class loading và verification.
- JIT compilation và profile collection.
- Cache warm-up.
- Connection pool initialization.
- TLS/session establishment.
- Framework initialization.
- Metadata hoặc query plan loading.

Nếu HPA tạo nhiều Pod mới, traffic dồn vào Pod lạnh có thể làm latency tăng và tạo thêm tải. Warm-up phải được đo và readiness chỉ bật khi Pod có thể phục vụ đúng contract.

Không để startup probe/readiness chỉ kiểm tra process còn sống. Cần kiểm tra các dependency thiết yếu và trạng thái initialization, nhưng tránh readiness phụ thuộc mọi downstream không bắt buộc khiến toàn bộ Pod bị rút khỏi service cùng lúc.

## 24. Readiness, startup và scale-out delay

Thời gian để capacity mới thực sự sẵn sàng gồm:

\[
T_{\text{capacity}} =
T_{\text{metrics}} +
T_{\text{HPA}} +
T_{\text{schedule}} +
T_{\text{startup}} +
T_{\text{warmup}} +
T_{\text{ready}}
\]

Các thành phần có thể chồng lấp một phần, nhưng công thức nhắc rằng scale-out có độ trễ đáng kể.

Để giảm:

- Giữ minimum replicas đủ cho baseline.
- Dùng image nhỏ và startup path gọn.
- Khởi tạo connection có giới hạn.
- Warm-up có kiểm soát.
- Đặt readiness đúng thời điểm.
- Dùng scaling policy cho burst.

Không đánh dấu Ready trước khi handler có thể nhận request an toàn. Cũng không đợi mọi cache đầy nếu cache có thể được warm dần trong khi phục vụ.

## 25. Scale-up behavior và stabilization

HPA v2 cho phép cấu hình behavior:

- Scale-up policies giới hạn tốc độ tăng replica.
- Scale-down policies giới hạn tốc độ giảm.
- Stabilization window giúp tránh dao động do metric ngắn hạn.

Ví dụ:

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Percent
        value: 100
        periodSeconds: 60
      - type: Pods
        value: 4
        periodSeconds: 60
    selectPolicy: Max
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Percent
        value: 25
        periodSeconds: 60
    selectPolicy: Max
~~~

Ví dụ cho phép tăng theo policy lớn hơn trong các giới hạn đã nêu và giảm chậm hơn. Cần kiểm tra semantics của Kubernetes version và điều chỉnh theo startup time, workload burst và downstream budget.

## 26. Scale-down và graceful draining

Khi giảm replica, Pod bị chọn termination có thể vẫn đang xử lý request hoặc message.

Quy trình nên:

1. Đánh dấu Pod không nhận traffic mới.
2. Chờ endpoint/routing cập nhật.
3. Drain request đang chạy trong grace period.
4. Dừng consumer nhận message mới.
5. Hoàn tất hoặc trả lại message theo acknowledgment semantics.
6. Đóng executor, client và connection pool.
7. Kết thúc process trước termination deadline.

Graceful shutdown phải phù hợp với terminationGracePeriodSeconds, preStop và framework lifecycle. Nếu giảm replica quá nhanh, request bị reset và message có thể bị redeliver.

## 27. Scale-to-zero và workload nền

Với worker xử lý queue, scale-to-zero có thể tiết kiệm tài nguyên khi không có backlog. Nhưng có thể có:

- Cold start latency.
- Không có consumer để nhận metric theo Pod.
- Metric queue cần lấy từ broker/external system.
- Polling hoặc event source cần giữ controller hoạt động.
- Burst lớn đến trước khi Pod mới sẵn sàng.

KEDA hoặc event-driven scaler có thể scale theo queue metric nếu được cài và cấu hình. Hãy phân biệt chức năng scaler với HPA và xác minh adapter/control loop trong cluster.

Không scale-to-zero cho request path yêu cầu latency thấp nếu cold start vượt SLO.

## 28. Cluster capacity và Pending Pods

HPA có thể tăng desired replicas nhưng scheduler không tìm được node đủ tài nguyên. Pod ở trạng thái Pending không tạo capacity phục vụ request.

Kiểm tra:

- Node allocatable CPU/memory.
- Pod requests và tổng requested resources.
- Pod topology/affinity/anti-affinity.
- Taints/tolerations.
- Zone capacity.
- Cluster Autoscaler hoặc node provisioning delay.
- Quota namespace và giới hạn số Pod.

Autoscaling application và autoscaling cluster là hai vòng điều khiển khác nhau. Cần bảo đảm cluster có thể cung cấp node capacity trong khoảng thời gian workload chấp nhận.

## 29. Scale-out có thể làm downstream overload nặng hơn

Giả sử mỗi Pod tạo tối đa 50 database calls đồng thời. Khi tăng từ 4 lên 12 Pod, tổng potential tăng từ 200 lên 600 calls.

Nếu database chỉ chịu được 250 concurrent calls, scale-out vượt giới hạn.

Trong trường hợp database bão hòa:

- Không tăng per-Pod connection cap.
- Giữ global database concurrency budget.
- Giảm queue hoặc từ chối request nặng.
- Cache read phù hợp.
- Tối ưu query và transaction duration.
- Scale service chỉ khi nó giúp giảm CPU per request hoặc phân tán bottleneck mà không tăng DB load vượt cap.

Scale-out không phải lúc nào cũng làm giảm tải trên mỗi dependency. Nó thường tăng số caller có khả năng phát sinh downstream operation.

## 30. Capacity model end-to-end

Một model đơn giản:

\[
N_{\text{service}} \leq
\min(
N_{\text{CPU}},
N_{\text{memory}},
N_{\text{database}},
N_{\text{HTTP}},
N_{\text{queue}}
)
\]

Mỗi N là số replica tối đa mà giới hạn tương ứng có thể hỗ trợ.

Ví dụ:

| Ràng buộc | Replica tối đa theo budget |
| --- | ---: |
| CPU/node capacity | 20 |
| Memory/cluster capacity | 16 |
| Database global concurrency | 10 |
| HTTP provider quota | 14 |
| Queue partition parallelism | 12 |

Replica cap an toàn không vượt 10 nếu các con số đã được tính trên cùng workload assumptions. Đây là mô hình đơn giản; cần tính cả các caller khác, surge và headroom.

## 31. Replica max và rollout surge

HPA maxReplicas không phải lúc nào cũng là số Pod tối đa tồn tại trong mọi thời điểm. Deployment rolling update có thể tạo thêm Pod theo maxSurge trong khi Pod cũ chưa kết thúc.

Tính downstream budget theo:

- HPA maxReplicas.
- Deployment maxSurge.
- Pod termination/draining overlap.
- Job, cronjob và migration.
- Các service khác dùng chung dependency.

Nếu maxReplicas là 20 và maxSurge cho phép thêm 25%, có thể có thêm Pod trong rollout. Connection pool hoặc bulkhead local phải được tính trên số Pod đồng thời tối đa, không chỉ desired replicas.

## 32. Autoscaling và tenant fairness

Scale theo tổng traffic có thể phục vụ tenant lớn tốt hơn nhưng cũng có thể làm tenant nhỏ chịu ảnh hưởng nếu một tenant tạo backlog lớn.

Kết hợp:

- Per-tenant rate/concurrency limits.
- Weighted fair queue.
- Reserved capacity cho critical workload.
- Queue partition theo tenant class.
- Autoscaling theo tổng saturation nhưng giữ global tenant quotas.

Không tạo một Deployment cho từng tenant trừ khi có yêu cầu isolation rõ ràng; điều đó có thể làm cluster object count và baseline resource tăng lớn.

## 33. Scale theo signal nào khi có nhiều metric?

Có thể kết hợp:

- CPU utilization.
- Queue depth/age.
- In-flight requests.
- Request rate.
- Worker utilization.
- Downstream saturation guardrail.

Với HPA nhiều metric, controller thường tính desired replicas cho từng metric và chọn mức lớn nhất. Điều đó có nghĩa một metric tăng có thể scale out ngay cả khi một dependency đang bão hòa.

Do đó, downstream saturation thường nên được dùng làm guardrail cho admission/concurrency hoặc controller logic riêng, không nhất thiết là metric thứ hai để tăng replicas. Có thể xây dựng external metric thể hiện capacity khả dụng, nhưng phải định nghĩa rõ semantics và cách nó ảnh hưởng desired replicas.

## 34. Guardrail khi downstream chạm ngưỡng

Một chiến lược thực tế:

1. HPA tăng replica theo service saturation khi downstream còn headroom.
2. Bulkhead giữ tổng concurrent calls tới dependency trong budget.
3. Rate limiter bảo vệ quota theo giây.
4. Circuit breaker ngăn tiếp tục gọi dependency khi failure/slow-call tăng.
5. Admission control từ chối hoặc shed low-priority work.
6. Retry budget tránh tạo thêm tải.

Guardrail nên áp dụng gần nơi resource bị tiêu thụ. Đừng chỉ dựa vào một HPA metric để điều khiển mọi loại tài nguyên.

## 35. Hysteresis và chống flapping

Nếu target quá nhạy, HPA có thể scale up/down liên tục:

- Scale up làm queue giảm.
- Metric giảm ngay.
- Scale down quá sớm.
- Queue lại tăng.

Biện pháp:

- Scale-down stabilization window.
- Scale-up/down policies.
- Metric window phù hợp.
- Min replicas cho baseline.
- Queue age hoặc latency làm tín hiệu ổn định hơn.
- Cooldown/warm-up period theo workload.

Không làm metric smoothing quá dài khiến scale phản ứng muộn. Chọn window theo burst duration, startup time và SLO.

## 36. Missing metrics và metric pipeline failure

Nếu custom metric không có dữ liệu:

- HPA có thể không tính được desired replicas.
- Một metric có lỗi có thể làm controller xử lý scale khác dự kiến.
- Metric adapter có thể unavailable hoặc trả stale value.
- Pod mới có thể chưa có series vì chưa nhận traffic.

Thiết kế fallback:

- Giữ min replicas đủ an toàn.
- Alert khi metrics API/adapter lỗi.
- Không diễn giải missing metric thành zero load.
- Kiểm tra label matching và series lifecycle.
- Có CPU/resource metric dự phòng nếu phù hợp.

Metric pipeline là một dependency của autoscaling. Cần monitor chính nó.

## 37. Metric cardinality và aggregation

Không tạo metric autoscaling theo raw user ID, tenant ID hoặc request ID. Cardinality cao làm monitoring tốn memory và query chậm.

Aggregate theo:

- Service.
- Route template.
- Workload class.
- Dependency name.
- Tenant tier.
- Queue hoặc partition group.

Nếu cần fairness theo tenant, limiter giữ state theo tenant ở hệ thống phù hợp; autoscaler thường nên dùng metric aggregate để quyết định capacity tổng.

## 38. JVM warm-up và autoscaling loop

JVM mới có thể cần thời gian để:

- Load class và initialize framework.
- JIT compile hot methods.
- Warm cache và connection pool.
- Build profile và optimize code.
- Hoàn tất initial GC cycles.

Trong warm-up, CPU usage có thể tăng nhưng throughput chưa cao. Nếu HPA chỉ nhìn CPU, có thể tiếp tục scale thêm Pod mới và tạo nhiều JVM cùng warm-up, làm CPU burst lớn hơn.

Có thể:

- Đặt startup/readiness probe phù hợp.
- Đo warm-up duration.
- Dùng minReplicas cho baseline.
- Dùng startup CPU metric riêng nếu cần phân biệt warm-up.
- Không gửi traffic lớn trước khi Pod Ready.

Không loại bỏ toàn bộ CPU metric chỉ vì warm-up; hãy dùng stabilization và readiness để tránh phản ứng quá mức.

## 39. Connection pool warm-up và thundering herd

Khi nhiều Pod mới khởi động cùng lúc, chúng có thể đồng loạt:

- Mở connection tới database.
- Tạo TLS sessions.
- Load cache.
- Gọi config/identity service.
- Thực hiện health checks.

Đây là startup thundering herd. Nó có thể làm dependency quá tải ngay khi autoscaler đang cố phục hồi.

Biện pháp:

- Giới hạn initial connection creation.
- Lazy initialization có kiểm soát.
- Warm-up theo batch hoặc jitter.
- Giữ global connection budget.
- Cache shared data ở tầng phù hợp.
- Dùng readiness để chỉ nhận traffic khi đủ điều kiện.

## 40. Scale-out và scale-down theo loại workload

Interactive API:

- Scale theo concurrency, queue wait và latency.
- Giữ min replicas để đáp ứng cold-start.
- Scale down chậm để tránh churn.

Queue worker:

- Scale theo queue age, lag và drain rate.
- Giới hạn consumer concurrency theo downstream.
- Có thể scale-to-zero nếu cold start chấp nhận được.

Batch:

- Scale theo số job và capacity của storage/database.
- Giới hạn parallelism và tenant fairness.
- Tránh tăng replica nếu job cùng tranh một lock hoặc một bảng nóng.

## 41. Adaptive concurrency và autoscaling

Autoscaling thay đổi số process; adaptive concurrency thay đổi số operation đồng thời mỗi process hoặc toàn service.

Hai cơ chế có thể phối hợp:

- HPA điều chỉnh replica dựa trên saturation.
- Adaptive concurrency giảm in-flight limit khi latency downstream tăng.
- Global quota bảo vệ dependency.
- Khi headroom trở lại, concurrency tăng từ từ.

Không để HPA tăng replica trong khi mỗi replica cũng tự tăng concurrency mà không có global cap. Tổng potential load có thể tăng theo tích của hai bộ điều khiển.

## 42. Circuit breaker không phải autoscaler

Circuit breaker tạm dừng call tới dependency khi failure/slow-call vượt threshold. Nó không thêm capacity và không thay thế HPA.

Khi breaker mở:

- HPA theo queue có thể muốn scale thêm consumer.
- Nhưng consumer mới cũng sẽ gặp cùng dependency đã mở breaker.
- Nếu queue chứa job có thể retry sau, giữ backlog có thể hợp lý.
- Nếu request interactive, trả degraded response hoặc fail fast có thể tốt hơn queue.

Định nghĩa rõ queue retention, retry schedule và admission trong thời gian breaker mở.

## 43. Capacity signal và SLO

Autoscaling nên hướng tới SLO nhưng không dùng một ngưỡng latency đơn lẻ làm chân lý.

Ví dụ:

- p99 latency vượt SLO trong 5 phút.
- Queue age vượt 2 phút.
- Worker utilization trên 85%.
- Downstream latency vẫn dưới ngưỡng.
- Node capacity còn đủ để schedule.

Khi đủ điều kiện, tăng replicas theo policy. Nếu downstream latency vượt ngưỡng hoặc quota gần cạn, giữ global cap và shed load.

Có thể dùng burn rate để phát hiện SLO đang bị tiêu thụ nhanh, nhưng scale action vẫn cần phân loại nguyên nhân.

## 44. Ví dụ cấu hình HPA có stabilization

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: runtime-worker
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: runtime-worker
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 5
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 20
          periodSeconds: 60
      selectPolicy: Max
~~~

Đây là cấu hình minh họa. Chọn min/max và policies dựa trên cluster capacity, downstream quota, startup time và workload profile. HPA không tự biết giới hạn database hoặc provider; phải đặt cap và guardrail ở tầng tương ứng.

## 45. Runbook khi HPA scale nhưng latency không giảm

1. Kiểm tra desired replicas và actual ready replicas.
2. Xem Pod Pending và node capacity.
3. Kiểm tra startup/warm-up duration.
4. Xem CPU, throttling, queue và in-flight theo Pod.
5. Kiểm tra downstream latency, quota, connection pool và rejection.
6. Tính tổng downstream concurrency theo actual replica count và surge.
7. Kiểm tra HPA metric có stale/missing hoặc sai aggregation không.
8. Kiểm tra retry amplification và duplicate work.
9. Giữ bulkhead/global cap và shed low-priority load nếu dependency bão hòa.
10. Chỉ tăng maxReplicas hoặc concurrency sau khi capacity end-to-end được xác nhận.

Nếu actual ready replicas thấp hơn desired, tăng maxReplicas không giải quyết được vấn đề schedule/startup.

## 46. Runbook khi autoscaling dao động

1. Xem metric window và scrape interval.
2. Kiểm tra scale-up/down events theo timeline.
3. Đối chiếu stabilization window và scaling policies.
4. Xem warm-up, readiness và Pod termination duration.
5. Kiểm tra queue depth có phản ánh backlog thật hay chỉ burst ngắn.
6. Xem HPA metrics missing hoặc adapter delay.
7. Điều chỉnh smoothing/stabilization từng bước.
8. Load test với ramp-up/ramp-down lặp lại.

Không tăng stabilization window quá dài để che giấu metric sai. Sửa semantics và pipeline trước.

## 47. Runbook khi downstream bão hòa trong lúc scale out

1. Xác định dependency nào chạm quota.
2. Xem latency, error, 429/503, in-flight và connection wait.
3. Tính tổng potential calls từ actual replicas và fan-out.
4. Giữ hoặc giảm global downstream concurrency.
5. Giảm per-replica permit nếu global quota bị nhân theo replica.
6. Dừng retry không cần thiết và kiểm tra circuit breaker.
7. Giới hạn admission hoặc shed workload best-effort.
8. Scale service chỉ khi workload có thể xử lý mà không gọi dependency quá budget.
9. Kiểm tra dependency phục hồi trước khi mở quota dần.

## 48. Kiểm thử autoscaling end-to-end

Kiểm thử nên bao gồm:

- Ramp-up từ tải thấp tới peak.
- Burst ngắn vượt baseline.
- Ramp-down kéo dài.
- CPU-bound workload có throttling.
- Blocking I/O workload với CPU thấp.
- Queue backlog và oldest message age.
- Database connection cap bị chạm.
- HTTP downstream trả 429/503 hoặc latency tăng.
- HPA scale-out trong khi Pod startup chậm.
- Rolling update surge cùng lúc HPA tăng.
- Node thiếu capacity và Pod Pending.
- Metric adapter unavailable hoặc trả missing series.
- Scale-down trong lúc request/message đang chạy.
- JVM warm-up và cache initialization.
- Retry storm và circuit breaker open.

Đo accepted/completed throughput, p95/p99 latency, ready replica count, queue age, downstream saturation, connection count, CPU throttling, GC pause và rejection. Chạy đủ lâu để quan sát cả warm-up và scale-down.

## 49. Checklist autoscaling theo saturation và downstream limits

- [ ] Metric phản ánh bottleneck thật, không chỉ CPU trung bình.
- [ ] Đã phân biệt utilization, saturation, throughput và latency.
- [ ] HPA metric type và adapter được xác minh trên cluster.
- [ ] CPU utilization target được hiểu theo CPU request.
- [ ] Queue metric có semantics rõ: depth, age hoặc drain time.
- [ ] In-flight metric phân biệt queued và executing work.
- [ ] Downstream headroom được đo trước khi tăng capacity.
- [ ] Tổng downstream concurrency tính theo replicas, fan-out và surge.
- [ ] Connection pool budget không vượt database/provider capacity.
- [ ] Global quota không bị nhân lên theo số Pod.
- [ ] Bulkhead, rate limiter, circuit breaker và retry budget phối hợp.
- [ ] Min/max replicas dựa trên baseline và end-to-end capacity.
- [ ] Scale policies và stabilization tránh flapping.
- [ ] Startup/readiness phản ánh warm-up thực tế của JVM.
- [ ] Connection/cache warm-up không tạo thundering herd.
- [ ] Cluster có node capacity để schedule Pod mới.
- [ ] Scale-down drain request/message và đóng resource đúng lifecycle.
- [ ] Missing metrics và adapter failure có alert/fallback.
- [ ] Metric cardinality được kiểm soát.
- [ ] Có runbook cho scale không cải thiện latency và downstream saturation.
- [ ] Load test bao gồm surge, warm-up, throttling và dependency degradation.

Autoscaling theo saturation cần biết service đang thiếu capacity ở đâu và downstream còn nhận thêm tải hay không. HPA có thể dùng CPU, custom hoặc external metrics, nhưng queue age, in-flight, pending acquisition và rejection thường phản ánh saturation rõ hơn CPU đơn lẻ. Trước khi scale out, tính tổng downstream concurrency, connection pool và fan-out theo số replica tối đa cùng rollout surge. Nếu dependency đã bão hòa, giữ global quota, dùng bulkhead/circuit breaker, giảm retry và shed load thay vì tạo thêm caller. JVM mới cần startup và warm-up; scale-down phải drain công việc. Một autoscaling policy tốt phối hợp metric đúng semantics, stabilization, cluster capacity, downstream headroom và load test end-to-end.
