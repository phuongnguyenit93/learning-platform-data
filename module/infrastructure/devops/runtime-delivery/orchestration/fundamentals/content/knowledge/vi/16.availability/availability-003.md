# Xác định số bản sao cần thiết theo tải và mục tiêu sẵn sàng

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, số replica của một workload cần đáp ứng đồng thời hai mục tiêu: xử lý được tải dự kiến và duy trì khả năng phục vụ khi một phần hạ tầng gặp sự cố. Chọn ba replica chỉ vì đó là con số thường thấy không bảo đảm hệ thống đủ capacity; chọn replica theo CPU trung bình hiện tại cũng có thể khiến dịch vụ thiếu năng lực khi tải tăng hoặc một node mất.

Muốn xác định số bản sao hợp lý, cần biết tải đỉnh, năng lực xử lý an toàn của từng Pod, số lỗi cần chịu được, cách phân bố replica qua node/zone và mục tiêu availability của dịch vụ. Sau đó mới chuyển kết quả thành số replica, minReplicas, topology spread, resource requests, PDB và chính sách rollout.

## 1. Availability được đo ở cấp dịch vụ

Availability (tính sẵn sàng) mô tả tỷ lệ thời gian hoặc số request mà dịch vụ có thể đáp ứng theo tiêu chí đã định. Pod ở trạng thái Running chưa đủ chứng minh dịch vụ sẵn sàng. Pod cần Ready, có endpoint phù hợp, nhận được traffic qua Service/Gateway và xử lý request trong ngưỡng latency/error rate đã cam kết.

Một SLI có thể đo tỷ lệ request hợp lệ thành công:

\[
\text{Availability} =
\frac{\text{Số request hợp lệ thành công}}
{\text{Tổng số request hợp lệ}}
\times 100\%
\]

Một số hệ thống đo availability theo thời gian phục vụ, số phút downtime hoặc số giao dịch hoàn tất. Cần thống nhất định nghĩa trước khi chọn replica. Ví dụ, nếu API trả HTTP 200 nhưng giao dịch không được ghi bền vững, chỉ đếm mã 2xx có thể đánh giá availability cao hơn trải nghiệm thực tế.

| Mục tiêu | Ý nghĩa |
|---|---|
| 99% | Cho phép khoảng 1% thời gian/request lỗi theo cách đo đã chọn |
| 99.9% | Cho phép khoảng 0.1% lỗi |
| 99.95% | Cho phép khoảng 0.05% lỗi |
| 99.99% | Cho phép khoảng 0.01% lỗi |

Nếu đo theo thời gian trong tháng 30 ngày, ngân sách downtime lý thuyết là:

| SLO availability | Downtime tối đa trong 30 ngày |
|---:|---:|
| 99% | 7 giờ 12 phút |
| 99.9% | 43 phút 12 giây |
| 99.95% | 21 phút 36 giây |
| 99.99% | 4 phút 19 giây |

Đây là ngân sách toán học cho cửa sổ 30 ngày; cách tính SLO thực tế có thể dựa trên request, loại trừ bảo trì hoặc quy tắc hợp đồng riêng. Replica là một biện pháp hỗ trợ availability, không phải bản thân SLO.

## 2. Bắt đầu từ tải và năng lực an toàn của một Pod

Không nên chọn replica chỉ theo số người dùng hoặc CPU trung bình. Hãy xác định tải cần xử lý ở thời điểm cao điểm và đo throughput mà một Pod có thể duy trì trong khi vẫn đạt mục tiêu latency/error rate.

Các đầu vào chính:

- **Tải đỉnh**: request/giây, message/giây, job đồng thời, kết nối hoặc lượng dữ liệu cần xử lý.
- **Năng lực an toàn mỗi Pod**: throughput duy trì được trong điều kiện gần production mà vẫn đáp ứng SLO.
- **Mức sử dụng mục tiêu**: phần capacity muốn dùng ở trạng thái bình thường để còn headroom cho burst và biến động.
- **Hành vi tải**: burst ngắn, tăng đều, theo giờ, theo lịch hoặc phụ thuộc queue depth.
- **Tài nguyên và dependency**: CPU, memory, connection pool, database, broker, network và giới hạn của dịch vụ bên ngoài.

Đặt:

- \(L_{\text{peak}}\): tải đỉnh cần xử lý.
- \(C_{\text{safe}}\): năng lực an toàn của một Pod tại cấu hình tài nguyên đã chọn.
- \(N_{\text{load}}\): số Pod tối thiểu để đáp ứng tải khi tất cả đều khỏe.

Công thức cơ bản:

\[
N_{\text{load}} =
\left\lceil \frac{L_{\text{peak}}}{C_{\text{safe}}} \right\rceil
\]

\(C_{\text{safe}}\) nên lấy từ benchmark hoặc load test ở mức latency/error rate chấp nhận được, không phải throughput cực đại trước khi hệ thống quá tải. Nếu đã đưa safety margin vào \(C_{\text{safe}}\), không nhân thêm cùng một hệ số dự phòng lần nữa.

## 3. Ví dụ tính replica theo tải

Giả sử API cần xử lý 1.200 request/giây ở giờ cao điểm. Load test cho thấy một Pod có thể duy trì 200 request/giây trong ngưỡng latency mục tiêu, với CPU/memory và connection pool đã được cấu hình như production.

\[
N_{\text{load}} = \left\lceil \frac{1200}{200} \right\rceil = 6
\]

Vậy cần tối thiểu sáu Pod khỏe để đáp ứng tải đỉnh trong điều kiện bình thường. Nếu chỉ triển khai sáu replica, mất một Pod sẽ còn năm Pod, năng lực chỉ khoảng 1.000 request/giây theo benchmark. Dịch vụ có thể vẫn sống nhưng không còn đủ capacity cho tải 1.200 request/giây.

Để chịu được một Pod lỗi mà vẫn đáp ứng tải, cần ít nhất:

\[
N_{\text{total}} = N_{\text{load}} + F_{\text{pod}}
\]

Với \(F_{\text{pod}}=1\), cần bảy replica. Khi một Pod lỗi, sáu Pod còn lại vẫn có thể xử lý tải đỉnh. Công thức này giả định các Pod có năng lực tương đương và lỗi Pod độc lập; nếu một node chứa nhiều Pod, cần tính theo số Pod mất cùng lúc khi node đó hỏng.

## 4. Tính dự phòng theo node và zone

Một Pod lỗi và một node lỗi có mức ảnh hưởng khác nhau. Nếu một node chạy hai replica, mất node đó làm mất cả hai Pod cùng lúc. Muốn duy trì sáu Pod phục vụ sau khi mất node này, cần đủ số Pod dự phòng theo số replica có thể mất trên một node, đồng thời phải có node khác còn capacity để chạy workload.

Với nhiều zone, có thể tính theo phần capacity bị mất. Nếu ba zone được phân bố gần cân bằng và mục tiêu là chịu được mất một zone, phần capacity còn lại xấp xỉ 2/3 tổng số replica:

\[
N_{\text{total}} \ge
\left\lceil \frac{N_{\text{required after failure}}}
{1 - Z_{\text{failed fraction}}} \right\rceil
\]

Ví dụ, nếu cần sáu Pod khỏe sau khi mất một trong ba zone:

\[
N_{\text{total}} \ge \left\lceil \frac{6}{2/3} \right\rceil = 9
\]

Chín replica có thể phân bố ba Pod mỗi zone; khi một zone mất, sáu Pod ở hai zone còn lại vẫn đáp ứng số lượng mục tiêu. Nếu ngoài mất một zone còn muốn chịu thêm một Pod lỗi ở hai zone còn lại, số Pod cần sống sau các lỗi là bảy:

\[
N_{\text{total}} \ge \left\lceil \frac{7}{2/3} \right\rceil = 11
\]

Phép tính này là mô hình capacity đơn giản. Cần kiểm tra phân bố nguyên replica, node capacity, giới hạn quota, storage topology và việc các zone còn lại có thực sự nhận được traffic hay không. Nếu zone có năng lực khác nhau, dùng capacity thực tế của từng zone thay vì giả định chia đều.

## 5. Replica count không tự tạo ra redundancy

Chạy nhiều Pod trên cùng một node không bảo vệ dịch vụ trước node failure. Chạy nhiều node trong cùng một zone cũng không bảo vệ trước mất zone. Replica cần được phân tán qua failure domain phù hợp với mục tiêu.

Các failure domain thường gặp:

- **Container/process:** lỗi trong một container hoặc tiến trình.
- **Pod:** lỗi Pod sandbox, cấu hình, image hoặc một Pod bị xóa.
- **Node:** mất máy ảo, máy vật lý, kubelet hoặc kết nối node.
- **Rack/host group:** lỗi nguồn điện, switch hoặc hạ tầng dùng chung.
- **Zone:** sự cố một vùng availability của nhà cung cấp cloud.
- **Region:** sự cố diện rộng ảnh hưởng nhiều zone.
- **Dependency chung:** database, DNS, identity provider, broker hoặc gateway dùng chung.

Nếu mục tiêu là chịu node failure, cần phân tán Pod theo hostname. Nếu mục tiêu là chịu zone failure, cần phân tán theo zone và bảo đảm backend, storage, network cùng có khả năng hoạt động ở các zone còn lại.

## 6. Phân bố Pod bằng topology spread constraints

Kubernetes hỗ trợ topologySpreadConstraints để phân phối Pod qua các miền topology. Ví dụ sau yêu cầu ba replica API được phân bố cân bằng theo zone:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: catalog-api
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
~~~~

maxSkew bằng 1 giới hạn độ lệch số Pod giữa các topology domain theo quy tắc spread. DoNotSchedule khiến Pod mới Pending nếu không thể thỏa constraint. Đây là lựa chọn bảo vệ phân bố cứng; nếu cluster cần tiếp tục scheduling khi thiếu zone, có thể cân nhắc ScheduleAnyway và chấp nhận độ lệch lớn hơn.

Có thể thêm constraint theo kubernetes.io/hostname để phân tán trong từng zone. Tuy nhiên, cần kiểm tra label topology của node, số node khả dụng, minDomains nếu sử dụng và hành vi khi một zone biến mất. Constraint không tạo node hoặc capacity mới.

Pod anti-affinity cũng có thể ngăn các replica cùng nằm trên một node. Anti-affinity requiredDuringSchedulingIgnoredDuringExecution bảo vệ placement mạnh nhưng có thể làm Pod Pending khi số node không đủ. Topology spread thường dễ kiểm soát mức cân bằng hơn khi có nhiều domain.

## 7. Resource requests quyết định khả năng giữ capacity

Scheduler sử dụng requests để đánh giá Pod có thể đặt lên node hay không. Nếu request mỗi Pod quá thấp so với nhu cầu thực tế, scheduler có thể xếp quá nhiều Pod lên một node và các Pod sẽ cạnh tranh CPU/memory khi tải tăng. Nếu request quá cao, Pod có thể Pending dù node còn usage thực tế thấp.

Để sizing đáng tin cậy:

- Benchmark với CPU/memory requests và limits giống cấu hình production.
- Đo throughput cùng p95/p99 latency, không chỉ CPU utilization.
- Theo dõi CPU throttling, memory working set, GC và số connection.
- Tính cả sidecar, init container và overhead của Pod.
- Kiểm tra node allocatable sau khi trừ system reservation và DaemonSet.
- Giữ headroom cho rollout, autoscaling và node maintenance.

CPU limit quá thấp có thể gây throttling làm giảm năng lực mỗi Pod. Memory limit quá thấp có thể gây OOMKilled và làm số replica Ready giảm. Tăng replica mà không xử lý giới hạn database connection hoặc broker throughput có thể chuyển nút thắt từ ứng dụng sang dependency.

## 8. Availability theo xác suất và giả định độc lập

Nếu mỗi replica có xác suất sẵn sàng \(p\), và các lỗi độc lập, xác suất có ít nhất một replica khỏe trong nhóm \(n\) là:

\[
P(\text{ít nhất một replica khỏe}) = 1 - (1-p)^n
\]

Ví dụ, nếu một replica có availability 99% và ba replica có lỗi độc lập, xác suất ít nhất một replica khỏe theo mô hình là:

\[
1 - (1-0.99)^3 = 99.9999\%
\]

Con số này chỉ là minh họa toán học, không phải cam kết availability thực tế. Nó giả định lỗi độc lập và bất kỳ một replica khỏe nào cũng đủ phục vụ toàn bộ tải. Nếu một Pod còn lại không đủ capacity, dịch vụ vẫn suy giảm dù còn Pod khỏe.

Nếu cần ít nhất \(k\) trong \(n\) replica khỏe để đủ capacity, xác suất theo mô hình độc lập là:

\[
P(\text{đủ capacity}) =
\sum_{i=k}^{n} {n \choose i}p^i(1-p)^{n-i}
\]

Trong thực tế, lỗi thường có tương quan: cùng image lỗi, cùng cấu hình Secret sai, cùng database mất kết nối, cùng zone gặp sự cố hoặc cùng rollout phát hành bug. Vì vậy, tăng replica trong cùng failure domain không cải thiện availability như mô hình độc lập dự đoán.

## 9. SLO, error budget và mục tiêu phục hồi

SLO giúp chuyển mong muốn “dịch vụ luôn sẵn sàng” thành mục tiêu đo được. Khi chọn replica, cần làm rõ:

- Availability đo theo request thành công hay thời gian phục vụ?
- Cửa sổ đo là 7 ngày, 30 ngày hay theo quý?
- Có loại trừ bảo trì đã thông báo không?
- Request lỗi do client có được tính không?
- Một request chậm vượt latency objective có được xem là không thành công không?
- Mục tiêu cần duy trì khi mất Pod, node hay cả zone?

Error budget là phần lỗi được phép trong cửa sổ SLO. Khi đã tiêu thụ nhiều error budget, tổ chức có thể ưu tiên giảm thay đổi rủi ro và tăng độ tin cậy. Số replica nên được xem xét cùng tốc độ tiêu thụ error budget, không chỉ dựa trên một snapshot CPU.

RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận. Replica stateless giúp khôi phục capacity; replica database cần replication, commit policy và backup để đáp ứng RPO. Tăng số Pod API không tự giảm RPO của database.

## 10. Tính số replica cho ví dụ API hoàn chỉnh

Giả sử yêu cầu như sau:

| Đầu vào | Giá trị |
|---|---:|
| Tải đỉnh | 1.200 request/giây |
| Throughput an toàn mỗi Pod | 200 request/giây |
| Số Pod cần khi bình thường | 6 |
| Mục tiêu chịu lỗi Pod | 1 Pod |
| Mục tiêu chịu lỗi zone | 1 trong 3 zone |
| Số Pod cần sau một Pod lỗi | 7 |
| Số Pod để chịu mất zone và vẫn còn 7 Pod | 11 |

Với yêu cầu chỉ chịu một Pod lỗi, bảy replica là điểm bắt đầu. Nếu yêu cầu phải chịu mất một zone trong ba zone và vẫn còn bảy Pod phục vụ, cần khoảng 11 replica được phân bố đều qua ba zone. Con số cuối cùng cần kiểm tra bằng load test sau khi mô phỏng mất zone, vì network, database và cache cũng có thể bị ảnh hưởng.

Không nên cấu hình 11 replica rồi mặc định dịch vụ đã đạt SLO. Cần xác minh mỗi zone còn lại có đủ node và quota để chạy Pod, load balancer có route tới hai zone còn lại, database có đủ connection và các dependency không cùng nằm trong zone bị mất.

## 11. HPA điều chỉnh replica theo tải

Horizontal Pod Autoscaler (HPA) điều chỉnh số replica của workload dựa trên metric. Với CPU utilization, HPA so sánh mức sử dụng CPU trung bình với CPU requests. Nếu không khai báo CPU requests phù hợp, metric utilization có thể không tính được cho container đó.

Ví dụ HPA:

~~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 7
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
~~~~

minReplicas bằng 7 giữ mức capacity cơ sở để chịu một Pod lỗi trong ví dụ sáu Pod cần phục vụ tải. HPA có thể scale lên khi CPU utilization tăng, tối đa 20 replica. Cấu hình thực tế phải kiểm tra khả năng node provision, quota, giới hạn database connection và metric collection.

HPA là cơ chế phản ứng theo metric, không phải capacity dự phòng tức thời. Khi tải tăng đột ngột, cần thời gian để metric được thu thập, HPA tính toán, Pod được tạo, scheduler đặt Pod, image được tải và ứng dụng startup/readiness thành công. Nếu burst đến nhanh hơn thời gian scale-up, cần giữ headroom hoặc dùng tín hiệu dự báo/queue-based scaling.

## 12. Chọn metric autoscaling phù hợp

CPU utilization phù hợp với workload bị giới hạn bởi CPU, nhưng không phải lúc nào cũng phản ánh nhu cầu. API có thể chờ database hoặc network nên CPU thấp dù request queue tăng. Worker có thể cần scale theo số message chưa xử lý hoặc độ tuổi message lâu nhất.

Các metric có thể dùng:

- CPU utilization so với requests.
- Memory utilization, nếu workload có quan hệ ổn định giữa memory và tải; cần cẩn trọng vì memory không giảm ngay khi tải giảm.
- Request rate hoặc concurrency từ hệ thống monitoring.
- Queue depth, số message đang chờ hoặc consumer lag.
- Số job pending và thời gian chờ job.
- Metric nghiệp vụ như số session hoặc task đang hoạt động.

Metric custom/external cần adapter và pipeline thu thập phù hợp. Metric phải có định nghĩa, đơn vị, độ trễ và hành vi khi mất dữ liệu rõ ràng. Nếu metric biến mất, HPA có thể không tính được desired replica như mong đợi.

## 13. HPA minReplicas phải phản ánh availability baseline

Nếu HPA được đặt minReplicas bằng 2 nhưng thiết kế yêu cầu bảy Pod để chịu lỗi và tải đỉnh, HPA có thể scale xuống dưới mức capacity dự phòng trong giờ thấp điểm. Khi tải tăng trở lại hoặc một Pod lỗi, hệ thống cần thời gian scale-up và có thể vi phạm SLO.

minReplicas nên dựa trên mức tải nền và mục tiêu failure tolerance, không đơn thuần đặt bằng một hoặc hai để tiết kiệm tài nguyên. Có thể dùng lịch scale hoặc metric phù hợp nếu tải theo giờ có thể dự báo, nhưng cần giữ capacity đủ cho burst bất ngờ trong giới hạn đã cam kết.

HPA chỉ điều khiển số replica. Nó không tự bảo đảm replica được phân bố qua zone; topology spread và scheduler mới quyết định placement. Cũng cần xác nhận maxReplicas không vượt quota namespace, node capacity, giới hạn IP Pod hoặc khả năng của dependency.

## 14. Cluster Autoscaler và thời gian có capacity mới

Cluster Autoscaler hoặc node autoscaling của nền tảng có thể thêm node khi Pod Pending do thiếu tài nguyên và có node group phù hợp. Tuy nhiên, node mới cần thời gian cấp phát, bootstrap, đăng ký vào cluster và sẵn sàng nhận Pod.

Không nên tính node autoscaling là capacity có sẵn ngay tại thời điểm lỗi. Nếu SLO yêu cầu duy trì tải ngay khi một node mất, phải có headroom trên các node còn lại hoặc capacity dự phòng được provision trước. Autoscaler hữu ích để phục hồi và đáp ứng tải tăng kéo dài, nhưng có độ trễ và giới hạn quota/zone.

Khi Pod Pending, kiểm tra lý do:

- Insufficient CPU/memory: node hiện tại không đủ requests.
- Untolerated taint hoặc affinity mismatch: node không đáp ứng ràng buộc.
- Volume topology conflict: volume chỉ khả dụng ở zone/node nhất định.
- Max node group hoặc cloud quota: autoscaler không thể thêm node.
- Pod IP/ENI limit: node không thể cấp thêm địa chỉ mạng.

## 15. Rolling update cũng cần capacity tạm thời

Trong rolling update, Deployment có thể tạo Pod mới trước khi xóa Pod cũ. maxSurge cho phép số Pod vượt replica count tạm thời; maxUnavailable giới hạn số Pod không khả dụng trong quá trình update.

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 7
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.1.0
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
~~~~

Với bảy replica, maxSurge bằng 1 có thể yêu cầu capacity cho tám Pod trong một giai đoạn. Nếu cluster chỉ đủ capacity cho bảy, Pod mới có thể Pending và rollout bị chậm. maxUnavailable bằng 0 yêu cầu giữ đủ số Pod khả dụng trong quá trình rollout; điều này cần readiness probe đúng và headroom phù hợp.

Deployment rolling update được điều khiển bởi strategy của Deployment. PDB chủ yếu bảo vệ voluntary disruption qua Eviction API, chẳng hạn kubectl drain; không nên dựa vào PDB để thay thế maxUnavailable/maxSurge khi thiết kế rollout.

## 16. PDB và bảo trì node

PodDisruptionBudget giới hạn số Pod khả dụng có thể bị gián đoạn bởi các thao tác eviction được hỗ trợ. Ví dụ:

~~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-api
spec:
  minAvailable: 6
  selector:
    matchLabels:
      app: catalog-api
~~~~

Với bảy replica và minAvailable bằng 6, PDB cho phép tối đa một Pod bị voluntary disruption tại một thời điểm nếu các điều kiện khác đáp ứng. PDB không ngăn node crash, liveness restart, node-pressure eviction hoặc mọi cách xóa Pod trực tiếp. Nếu workload đã chỉ còn sáu Pod Ready do một lỗi, drain có thể bị chặn để bảo vệ availability.

PDB cần được cân bằng với khả năng bảo trì. Nếu minAvailable quá cao và cluster thiếu capacity, node có thể không được drain trong thời gian mong muốn. Nếu quá thấp, một đợt bảo trì có thể làm dịch vụ mất quá nhiều replica.

## 17. Replica cho ứng dụng stateless và stateful khác nhau

Với stateless API, thêm replica thường tăng capacity xử lý nếu dependency và network còn đủ khả năng. Mỗi Pod có thể nhận request mới qua Service; khi một Pod lỗi, các Pod còn lại tiếp tục phục vụ.

Với ứng dụng stateful, số replica có thể gắn với replication factor, quorum và membership của database. Không thể tăng số replica chỉ bằng cách tăng spec.replicas nếu database yêu cầu quy trình thêm member, đồng bộ dữ liệu và thay đổi membership an toàn.

| Khía cạnh | Stateless workload | Stateful workload |
|---|---|---|
| Mục đích replica | Tăng throughput và redundancy | Sao chép dữ liệu, chịu lỗi và/hoặc phân vùng dữ liệu |
| Scale ngang | Thường có thể thêm Pod theo tải | Phụ thuộc giao thức và quy trình membership |
| Dữ liệu | Thường ở dịch vụ dùng chung hoặc kho ngoài | Có thể có PVC và log riêng cho từng member |
| Readiness | Có thể nhận request mới | Có thể cần phục hồi log, sync hoặc tham gia quorum |
| Mất một replica | Thường giảm capacity | Có thể giảm quorum hoặc mức redundancy dữ liệu |

Với majority quorum, số thành viên biểu quyết thường dùng số lẻ \(N=2f+1\) để chịu tối đa \(f\) thành viên lỗi. Nhóm ba thành viên cần hai phiếu và chịu được một thành viên lỗi; nhóm năm cần ba phiếu và chịu được hai thành viên lỗi. Đây là phép tính quorum, không phải công thức capacity cho stateless API.

Một database có thể cần ba voter dù chỉ có một leader phục vụ ghi; tăng lên năm voter làm tăng khả năng chịu lỗi nhưng cũng tăng chi phí replication và độ trễ. Hãy theo tài liệu của database/operator khi thay đổi membership.

## 18. Dependency chung có thể trở thành điểm lỗi đơn

Nhiều replica ứng dụng không giúp ích nếu tất cả cùng phụ thuộc một database đơn, một broker đơn, một DNS resolver lỗi hoặc một gateway duy nhất. Khi sizing, phải lập sơ đồ dependency và đánh giá failure domain của từng thành phần.

Ví dụ, ba API Pod ở ba zone nhưng chỉ có một database primary ở zone A. Nếu zone A mất, cả ba API có thể mất khả năng ghi dù hai zone còn lại có nhiều Pod khỏe. Cần xem xét database replication/failover, storage, connection routing và quorum để bảo đảm toàn chuỗi phục vụ.

Các câu hỏi cần đặt ra:

- Load balancer/Gateway có chạy đa zone và có health check đúng không?
- DNS/CoreDNS có đủ replica và placement phù hợp không?
- Database có primary/replica hoặc managed failover không?
- Broker có đủ partition/replica và ISR/quorum theo mục tiêu không?
- Secret provider, identity provider và certificate authority có sẵn sàng không?
- NetworkPolicy, firewall và route liên zone có cho phép traffic khi một zone mất không?

Availability end-to-end bị giới hạn bởi dependency cần thiết yếu nhất nếu dependency đó không có redundancy hoặc failover phù hợp.

## 19. Readiness và endpoint thực tế

Pod count không bằng số Pod có thể phục vụ. Một replica chỉ đóng góp capacity khi:

- Container đã khởi động và readiness probe thành công.
- Pod được chọn làm endpoint bởi Service/Gateway.
- Network path và policy cho phép traffic.
- Ứng dụng còn connection pool và dependency đủ khả năng xử lý.
- Pod không ở trạng thái draining hoặc terminating.

Khi tính capacity, nên dùng số replica Ready/serving thay vì desired replicas. Sau rollout, Pod mới có thể Running nhưng chưa Ready. Sau node failure, volume attach hoặc application recovery có thể kéo dài thời gian trước khi Pod mới phục vụ.

## 20. Ước lượng thời gian phục hồi

Thời gian phục hồi khi mất Pod hoặc node gồm nhiều thành phần:

\[
T_{\text{recover}} =
T_{\text{detect}} +
T_{\text{controller}} +
T_{\text{schedule}} +
T_{\text{start}} +
T_{\text{ready}}
\]

Trong đó:

- \(T_{\text{detect}}\): thời gian phát hiện container/node không còn hoạt động.
- \(T_{\text{controller}}\): thời gian controller tạo hoặc giải phóng Pod thay thế.
- \(T_{\text{schedule}}\): thời gian scheduler tìm node và bind Pod.
- \(T_{\text{start}}\): thời gian tải image, mount volume và khởi chạy process.
- \(T_{\text{ready}}\): thời gian ứng dụng phục hồi state, kết nối dependency và đạt readiness.

Nếu còn đủ replica khỏe để chịu tải trong toàn bộ khoảng phục hồi, người dùng có thể không thấy downtime dù redundancy tạm thời giảm. Nếu capacity còn lại thấp hơn tải, dịch vụ sẽ tăng latency hoặc trả lỗi trong khi chờ phục hồi.

Để đáp ứng RTO, hãy đo từng thành phần bằng thử nghiệm mất Pod/node/zone. Không lấy thời gian restart container làm đại diện cho thời gian phục hồi sau node failure; node failure còn có taint/toleration, eviction, scheduling và volume detach/attach.

## 21. Kiểm tra capacity bằng load test và failure test

Một quy trình sizing nên gồm:

1. Xác định SLI/SLO, cửa sổ đo và tải đỉnh.
2. Load test một Pod với resource requests/limits và dependency gần giống production.
3. Tìm throughput an toàn tại ngưỡng latency/error rate chấp nhận được.
4. Tính số Pod cần cho tải bình thường.
5. Cộng capacity để chịu số Pod/node/zone lỗi theo mục tiêu.
6. Kiểm tra topology spread và node capacity ở từng failure domain.
7. Kiểm tra rollout surge, PDB và maintenance capacity.
8. Kiểm thử scale-up delay và khả năng của Cluster Autoscaler.
9. Mô phỏng mất Pod, node hoặc zone trong môi trường kiểm soát.
10. Xác nhận request success, latency, queue depth và dependency sau sự cố.

Không chỉ kiểm thử tình huống một Pod bị kill. Cần kiểm thử lỗi tương quan như cùng node mất, cùng zone mất, rollout image lỗi hoặc dependency dùng chung không phản hồi.

## 22. Lệnh kiểm tra replica, capacity và placement

~~~~bash
# Desired/current/ready replicas
kubectl get deployment catalog-api

# Xem Pod, IP và node placement
kubectl get pods -l app=catalog-api -o wide

# Xem HPA và metric hiện tại
kubectl get hpa catalog-api
kubectl describe hpa catalog-api

# Xem node allocatable và resource requests
kubectl describe nodes

# Xem usage hiện tại nếu Metrics Server hoạt động
kubectl top nodes
kubectl top pods -l app=catalog-api

# Kiểm tra PDB
kubectl get pdb catalog-api
kubectl describe pdb catalog-api

# Xem Service endpoint và readiness
kubectl get endpointslice \
  -l kubernetes.io/service-name=catalog-api -o yaml

# Xem sự kiện scheduling và eviction
kubectl get events -A --sort-by=.lastTimestamp
~~~~

Để kiểm tra phân bố zone, xem label topology.kubernetes.io/zone trên node và đối chiếu với node placement của Pod. kubectl top cho biết usage hiện tại nhưng không thay thế load test, metric lịch sử, throttling hoặc đo latency theo tải.

## 23. Những sai lầm thường gặp khi chọn replica

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng số replica mặc định hoặc con số quen thuộc | Không biết có đủ capacity hay không | Tính từ peak load và throughput an toàn mỗi Pod |
| Chỉ dựa trên CPU trung bình | Bỏ qua burst, latency và bottleneck khác | Đo request rate, p95/p99, queue và dependency |
| Tăng replica nhưng đặt cùng node/zone | Không chịu được lỗi failure domain chung | Dùng topology spread/anti-affinity và capacity đa zone |
| HPA minReplicas quá thấp | Scale-up trễ làm vi phạm SLO | Đặt baseline theo capacity và failure tolerance |
| Coi Cluster Autoscaler là capacity tức thời | Pod Pending trong lúc node mới bootstrap | Duy trì headroom hoặc node dự phòng |
| Chỉ kiểm tra desired replicas | Pod chưa Ready vẫn bị tính như capacity | Theo dõi Ready/serving endpoints |
| Tăng replica stateful tùy ý | Membership/quorum hoặc dữ liệu có thể mất an toàn | Theo quy trình database/operator |
| Bỏ qua dependency chung | Nhiều Pod khỏe nhưng dịch vụ vẫn lỗi | Thiết kế redundancy end-to-end |
| Không tính maxSurge khi rollout | Pod mới Pending hoặc rollout kéo dài | Dành capacity tạm thời cho update |
| Coi PDB là bảo vệ mọi lỗi | Hiểu sai phạm vi disruption | Kết hợp PDB, rollout strategy và failure testing |

## 24. Checklist xác định số bản sao

- Tải đỉnh và mô hình burst đã được xác định chưa?
- Throughput an toàn mỗi Pod được đo ở cấu hình tài nguyên production chưa?
- Mục tiêu latency/error rate có được dùng để xác định \(C_{\text{safe}}\) không?
- Số Pod tối thiểu đáp ứng tải đã được tính chưa?
- Cần chịu lỗi bao nhiêu Pod, node và zone cùng lúc?
- Replica có phân bố qua các failure domain độc lập không?
- Node còn lại có đủ CPU, memory, Pod IP và quota sau sự cố không?
- Storage topology và khả năng attach/failover có phù hợp không?
- HPA min/max, metric và scale-up delay có đáp ứng mục tiêu không?
- Rolling update có đủ capacity cho maxSurge không?
- PDB có bảo vệ maintenance mà không chặn vận hành quá mức không?
- Dependency chung có redundancy và failover không?
- Load test và failure test đã xác nhận SLO sau khi mất Pod/node/zone chưa?

## 25. Những điểm cần nắm vững

- Số replica cần bắt đầu từ tải đỉnh và throughput an toàn mỗi Pod, không chỉ từ một con số mặc định.
- \(N_{\text{load}}=\lceil L_{\text{peak}}/C_{\text{safe}}\rceil\) cho biết số Pod khỏe tối thiểu để đáp ứng tải trong điều kiện giả định.
- Muốn chịu lỗi, phải cộng hoặc phân bố thêm capacity cho số Pod/node/zone có thể mất; replica đặt cùng failure domain không tạo redundancy độc lập.
- Availability cần đo ở cấp dịch vụ bằng request thành công hoặc thời gian phục vụ; Pod Running không đồng nghĩa dịch vụ đạt SLO.
- Topology spread và anti-affinity giúp phân tán Pod, nhưng không tạo node hoặc capacity.
- HPA điều chỉnh replica theo metric; minReplicas phải giữ baseline availability và autoscaling có độ trễ.
- Cluster Autoscaler bổ sung node khi có thể, nhưng không thay thế headroom tức thời.
- Rolling update cần tính maxSurge; PDB bảo vệ một số voluntary eviction qua Eviction API.
- Stateless replica thường tăng throughput; stateful replica còn chịu ràng buộc replication, quorum và membership.
- Dependency chung, storage, network và gateway phải được tính vào availability end-to-end.
- Cần kiểm thử mất Pod, node và zone để xác minh capacity, RTO và SLO thay vì chỉ dựa vào công thức.

Khi xác định replica từ tải, failure tolerance và mục tiêu availability, người vận hành có thể giữ đủ capacity khi một phần cluster gặp sự cố, lập kế hoạch autoscaling và bảo trì, đồng thời tránh lãng phí tài nguyên do đặt số bản sao thiếu căn cứ.
