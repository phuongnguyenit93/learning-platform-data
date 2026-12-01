# Resource requests, limits và kế hoạch số bản sao

## Mục tiêu và phạm vi

Kubernetes có thể tạo lại Pod Keycloak khi một Pod lỗi, nhưng không tự bảo đảm còn đủ năng lực phục vụ trong lúc chờ phục hồi. Requests quá thấp có thể làm việc bố trí tài nguyên không phản ánh tải thật. Limits quá chặt có thể gây throttling hoặc hết bộ nhớ. Số replica đủ cho ngày thường vẫn có thể thiếu khi mất node hoặc zone.

Bài học thuộc chương **Triển khai Kubernetes**, giúp bạn:

- Phân biệt requests, limits và mức sử dụng thực.
- Chọn CPU/memory từ hỗn hợp tải, cold start và mục tiêu latency.
- Tính số bản sao cho trạng thái bình thường, N-1, mất zone và bảo trì.
- Kết hợp số replica với topology spread, PDB, rollout và ngân sách phụ thuộc.
- Dùng HPA theo khả năng Keycloak Operator mà không tạo hai bên cùng điều khiển replicas.
- Kiểm chứng kế hoạch bằng scheduling, tải, failover và phục hồi.

Các ví dụ minh họa Keycloak phục vụ portal, API và client máy của nền tảng học tập. Nội dung tập trung hạ tầng bảo mật chung, không đi vào tuning riêng của ngôn ngữ/framework. Mọi giá trị số là giả định để phân tích, không phải sizing mặc định của Keycloak.

## 1. Requests và limits trả lời những câu hỏi khác nhau

### 1.1. Bảng ý nghĩa

| Khái niệm | Vai trò | Không nên hiểu là |
|---|---|---|
| CPU request | Đầu vào cho scheduling và cấp chia CPU theo cơ chế nền tảng | Luôn tiêu đúng lượng CPU đó hoặc luôn có thể tăng tới limit |
| CPU limit | Ràng buộc mức CPU được dùng theo cơ chế cưỡng chế | Tài nguyên đã được dành sẵn trên node |
| Memory request | Đầu vào bố trí tài nguyên và quản lý theo cơ chế Kubernetes | Trần memory hoặc bằng mức dùng lúc rảnh |
| Memory limit | Giới hạn memory của phạm vi được cấu hình | Cơ chế tự tối ưu cache và hàng đợi |
| Actual usage | Tài nguyên quan sát tại một thời điểm/khoảng đo | Chỉ số đủ để quyết định mọi tình huống tương lai |

Kubernetes mô tả cách scheduler dùng requests và cách CPU/memory limits được áp dụng trong [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

CPU có thể bị throttling khi chạm giới hạn. Với memory, vượt giới hạn có thể dẫn tới xử lý hết bộ nhớ và kết thúc container; không có cơ chế “chạy chậm hơn một cách an toàn” tương đương cho mọi tình huống.

### 1.2. Đơn vị và lỗi dễ gặp

```text
1000m CPU = 1 CPU theo đơn vị Kubernetes
500m CPU  = 0,5 CPU
Mi/Gi     = đơn vị bộ nhớ nhị phân
M/G       = đơn vị thập phân, không cùng giá trị Mi/Gi
```

Chỉ dùng đơn vị đúng và rõ. Không nhầm `m` của CPU với đơn vị memory. Kiểm tra object sau admission vì LimitRange, policy hoặc controller có thể thêm/chỉnh mặc định.

### 1.3. Tính toàn Pod, không chỉ container Keycloak

Sidecar proxy, agent secret, logging và các container khác cũng dùng tài nguyên. Cần tính cả Pod/node theo cách nền tảng áp dụng, cùng overhead và workload khác.

Không nhìn một khối `resources` của container chính rồi kết luận node đã có đủ chỗ. Một Pod có thể Pending vì tổng requests, affinity, taint hoặc quota, dù dashboard node còn nhiều tài nguyên dùng thực.

## 2. Chọn tài nguyên từ tải và SLO

### 2.1. Hỗn hợp thao tác quyết định chi phí

| Loại tải | Điểm cần đo |
|---|---|
| Password login | CPU và chi phí xác minh credential theo chính sách |
| Refresh token | Tần suất, dữ liệu phiên, pool và database |
| Client credentials | Client authentication, token và kết nối |
| SSO hiện hữu | Đọc trạng thái và cấu hình giao thức |
| LDAP/IdP ngoài | Độ trễ phụ thuộc, kết nối và request chờ |
| Quản trị/đồng bộ | Query/transaction, số đối tượng và tải ghi |
| Cold start/cold cache | CPU, memory và đỉnh truy cập database |
| Mất node/zone | Tải dồn sang Pod còn lại và recovery |

Không sizing chỉ từ số tài khoản trong realm. Không dùng một benchmark grant type để đại diện cho mọi luồng đăng nhập.

### 2.2. Đo steady state và đỉnh

CPU request cần phản ánh nhu cầu đã được chọn cho bố trí/tải, còn CPU headroom phải phù hợp khả năng node thật. Nếu kế hoạch cần burst lên limit nhưng tất cả workload trên node cùng burst, tài nguyên đó có thể không tồn tại như dự kiến.

Memory phải bao phủ chi phí nền, cache/state, request đang xử lý/chờ, buffer/kết nối và các đỉnh đã biết. Không lấy một snapshot lúc hệ thống rảnh làm memory limit sát nút.

Hướng dẫn [Keycloak: Concepts for sizing CPU and memory resources](https://www.keycloak.org/high-availability/single-cluster/concepts-memory-and-cpu-sizing) cung cấp điểm xuất phát có giả định tải cụ thể. Cần thử lại trên artifact, chính sách credential và topology của mình.

### 2.3. Không lấy giảm bảo mật làm tuning

Giữ TLS, MFA, chính sách password và kiểm tra giao thức trong phép đo đại diện. Nếu tắt chúng khi thử, số capacity không còn mô tả cấu hình production dự kiến.

Nếu cần giới hạn tải, dùng admission/rate limit, queue hữu hạn và chính sách client phù hợp. Không đổi sang chấp nhận token chưa xác minh hoặc bỏ bước xác thực để đáp ứng latency.

## 3. Ví dụ resources qua Keycloak Operator

Operator cho phép cấu hình tài nguyên container chính qua `spec.resources` và số instance qua `spec.instances`. Ví dụ phần CR:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: learning-sso
  namespace: identity-prod
spec:
  instances: 4
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "3"
      memory: 3Gi
```

Đây là phần cấu hình minh họa, chưa bao gồm database, TLS và các trường cần thiết khác. `apiVersion` và field phải khớp CRD đã cài. Xem [Keycloak Operator: Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

Bộ số trên thể hiện request/limit khác nhau, không chứng minh 1 CPU/2 Gi đủ cho tải của bạn. Capacity được dùng trong kế hoạch phải được đo dưới điều kiện tài nguyên có thể đáp ứng khi hệ thống cạnh tranh, không chỉ khi node rảnh và Pod được burst tới 3 CPU.

Nếu dùng Operator, sửa CR/nguồn được quản lý thay vì chỉnh trực tiếp tài nguyên nó sinh ra. Với Pod tự quản, khối resources thuộc container trong Pod template theo schema Kubernetes; không sao chép nguyên CR sang StatefulSet rồi mong controller hiểu.

## 4. Số replica cho tải bình thường và N-1

### 4.1. Dùng năng lực bền vững đã đo

Đặt:

- `lambda_peak`: tốc độ tới ở đỉnh cần phục vụ cho hỗn hợp đã định.
- `c_safe`: năng lực bền vững mỗi Pod vẫn đáp ứng SLO trong điều kiện được kiểm chứng.
- `N`: số Pod đủ khỏe/ready có thể thực sự nhận tải.

Điều kiện đơn giản cho trạng thái bình thường:

```text
N × c_safe >= lambda_peak
```

Nó giả định phân phối tải đủ đều và phụ thuộc chung chưa là nút thắt. Không dùng throughput cực đại ngay trước khi hệ thống sập làm `c_safe`.

### 4.2. Tính chịu mất một Pod

Nếu cam kết tiếp tục phục vụ khi mất một Pod mà chưa có Pod thay thế:

```text
(N - 1) × c_safe >= lambda_peak
```

Ví dụ giả định mỗi Pod đã được đo phục vụ an toàn 120 thao tác/giây và đỉnh là 300 thao tác/giây:

| Số Pod | Bình thường | Còn lại sau mất một Pod | Đánh giá theo giả định |
|---:|---:|---:|---|
| 3 | 360 | 240 | Đủ bình thường, thiếu cho N-1 |
| 4 | 480 | 360 | Đủ cho cả hai phép tính |

Kết quả 4 là một điểm lập kế hoạch trong ví dụ, không phải số replica tối ưu chung. Phải thử latency, pool, cache và database khi tải thực dồn vào ba Pod còn lại.

### 4.3. HPA không thay dự phòng tức thời

HPA cần quan sát metric, quyết định, tạo Pod, chờ scheduling/startup/readiness và làm nóng. Nếu sự cố cần phản ứng ngay, số Pod tối thiểu đang chạy phải đủ theo mục tiêu đã chọn.

Đừng coi Pod Pending hoặc vừa tạo nhưng chưa ready là capacity đã có. Cũng không giả định autoscaler node sẽ luôn thêm máy đủ nhanh và đúng zone trong sự cố.

## 5. Failure domain: mất node hoặc zone có thể mất nhiều Pod

```mermaid
flowchart TB
    L[Load balancer] --> A[Zone A: K1, K2]
    L --> B[Zone B: K3]
    L --> C[Zone C: K4]
    A --> D[Database HA theo kiến trúc]
    B --> D
    C --> D
```

Trong sơ đồ bốn Pod phân bố 2-1-1, mất zone A làm mất hai Pod. Với capacity giả định 120 mỗi Pod, chỉ còn 240, không đáp ứng đỉnh 300 của ví dụ trước.

### 5.1. Công thức theo miền lỗi lớn nhất

```text
(N - số Pod mất trong failure domain cần chịu) × c_safe >= lambda_peak
```

Nếu năm Pod phân bố 2-2-1 trên ba zone và mất một zone có tối đa hai Pod, còn ba Pod, tương ứng 360 theo giả định. Nhưng còn phải có database, ingress, network và nguồn bí mật chịu được lỗi đó.

Không chỉ phân bố replica rồi gọi là đa zone HA. Nếu database writer không có phương án phục hồi, mọi Pod còn sống có thể cùng mất khả năng phục vụ.

### 5.2. Anti-affinity và topology spread

Kubernetes có thể dùng affinity/anti-affinity và topology spread để kiểm soát phân bố. Hard constraint giúp giữ ranh giới nhưng có thể làm Pod Pending khi không đủ node/zone; soft constraint linh hoạt hơn nhưng không bảo đảm cách ly mong muốn.

Cần kiểm tra label selector, nhãn topology, node đủ điều kiện và sự phân bố thực. Xem [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/).

Operator có field scheduling và một số mặc định theo phiên bản. Dùng field hỗ trợ, xem tài nguyên sinh ra và kiểm tra thực tế, không mặc định mọi bản Operator có cùng policy.

### 5.3. Mạng liên zone vẫn phải đạt yêu cầu

Trải Pod qua zone không được làm vi phạm yêu cầu độ trễ/network của topology Keycloak và database. Tách failure domain cần đi cùng điều kiện nhất quán, replication và thời gian phục hồi của kiến trúc được hỗ trợ.

## 6. Số replica tối đa bị ràng buộc bởi database và hạ tầng

### 6.1. Tính ngân sách kết nối toàn cụm

```text
Kết nối DB dự kiến tối đa
= tổng pool max của mọi Pod có thể cùng tồn tại
+ job/công cụ khác
+ dự phòng quản trị/phục hồi
```

Ví dụ HPA max 6 Pod, rollout có thể thêm 1 Pod và pool max 25:

```text
7 × 25 = 175 kết nối, trước job và phần dự phòng
```

Nếu database chỉ dành được 150 cho phạm vi này, phải điều chỉnh số Pod/pool hoặc capacity phụ thuộc, không đợi tới lúc rollout mới xử lý.

Tính cả Pod đang terminating còn giữ kết nối nếu cơ chế rollout có thể làm chúng tồn tại cùng Pod mới. Không xem desired replicas cộng một con số surge là cận chắc chắn trong mọi controller/kịch bản.

### 6.2. Ngân sách CPU/memory cho scheduler

Với 4 Pod, mỗi Pod request 1 CPU và 2 Gi theo ví dụ:

```text
Requests container Keycloak: 4 CPU và 8 Gi tổng
```

Đó chưa gồm sidecar, Pod overhead, hệ thống node và các workload khác. Với rollout/scale-out, cần chỗ cho trạng thái đồng thời cao nhất theo kế hoạch.

Tổng node allocatable đủ trên giấy vẫn chưa đủ nếu tài nguyên bị phân mảnh hoặc hard affinity/taint làm các Pod không đặt được vào node còn chỗ. Cần kiểm tra chỗ trống theo từng failure domain.

### 6.3. Quota và policy

ResourceQuota, LimitRange, admission và policy bảo mật có thể ảnh hưởng giá trị cuối cùng hoặc ngăn tạo Pod. Kiểm tra namespace và tài nguyên đã được chấp nhận, không chỉ manifest nguồn.

Giới hạn max replicas nên gắn với DB, outbound service, network và khả năng node pool. Thêm Pod có thể làm nhiều kết nối/đồng bộ hơn mà throughput không tăng nếu phụ thuộc đã bão hòa.

## 7. PDB và kế hoạch bảo trì

### 7.1. PDB điều khiển loại gián đoạn nào?

PodDisruptionBudget giúp giới hạn những voluntary eviction sử dụng cơ chế tương ứng, chẳng hạn trong quy trình drain. Nó không ngăn máy chủ crash, OOM hoặc mất zone, và không tự tạo capacity mới.

Các thay đổi rollout của controller cũng có cơ chế riêng; không coi PDB là bộ điều khiển chung cho mọi lần Pod bị dừng. Xem [Kubernetes: Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

### 7.2. Ví dụ theo số Pod còn cần

Với bốn Pod và yêu cầu ít nhất ba ready để phục vụ theo tải đã đo, một PDB có thể chọn `minAvailable: 3`. Đây mới là ý định; phải dùng selector đúng tập server Pod và xem controller/Operator có quản lý PDB tương ứng không.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-sso-maintenance
  namespace: identity-prod
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: learning-sso-server
```

Label trên là minh họa, không phải cam kết label mặc định của Operator. Nó phải khớp Pod thật được quản lý; không tạo một PDB có selector sai hoặc trùng controller rồi coi đã được bảo vệ.

PDB đếm Pod, không đo throughput. Ba ready có thể vẫn thiếu nếu Pod bị throttling hoặc database chậm. Ngược lại, đặt `minAvailable` bằng toàn bộ replicas có thể chặn bảo trì mà không tạo khả năng chịu lỗi cao hơn.

### 7.3. Drain, readiness và graceful shutdown

Để dừng có kiểm soát, cần ngừng nhận request mới, cho load balancer cập nhật và drain theo cơ chế Keycloak/proxy hỗ trợ. Ngân sách termination phải khớp các khoảng chờ của quy trình.

Nếu Pod bị kill trước khi drain xong, kết quả rollout có thể giống crash. Nếu Pod mới được đánh ready quá sớm, traffic có thể tới trước khi nó sẵn sàng phục vụ phụ thuộc cần thiết.

Thử bảo trì một node và đo login/refresh, không chỉ kiểm tra lệnh drain kết thúc.

## 8. HPA: chọn tín hiệu và một chủ thể sở hữu scale

### 8.1. Nhắm đúng tài nguyên của Operator

Hướng dẫn Keycloak hiện hành hỗ trợ HPA nhắm vào Keycloak CR có khả năng scale, thay vì tự ý điều khiển replica của tài nguyên do Operator sinh ra. Cần xác nhận CRD/release cài đặt có khả năng đó. Xem [Keycloak: Scaling](https://www.keycloak.org/getting-started/getting-started-scaling-and-tuning).

Ví dụ cấu trúc:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: learning-sso
  namespace: identity-prod
spec:
  scaleTargetRef:
    apiVersion: k8s.keycloak.org/v2beta1
    kind: Keycloak
    name: learning-sso
  minReplicas: 4
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

Các giá trị 4, 6, 70 và 300 chỉ để minh họa. Chúng cần xuất phát từ phép tính capacity, startup time, phụ thuộc và tải biến động.

### 8.2. CPU utilization phụ thuộc requests

Với CPU utilization theo request, cùng mức dùng 500m có thể tương đương:

```text
Request 1000m -> khoảng 50%
Request  500m -> khoảng 100%
```

Vì vậy, đổi CPU request có thể làm HPA quyết định khác dù workload chưa đổi. Không giảm request chỉ để làm scheduler đặt được Pod rồi ngạc nhiên vì autoscaler scale mạnh.

Cơ chế HPA còn xử lý metric thiếu, Pod chưa ready và các quy tắc ổn định/scale. Đối chiếu [Kubernetes: Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) thay vì dùng một công thức tỷ lệ đơn giản như bảo đảm chính xác.

### 8.3. CPU không nhìn thấy mọi nút thắt

Nếu Keycloak chờ database/LDAP, CPU có thể không cao nhưng latency và queue vẫn xấu. Cần quan sát SLO, active/queued requests, pool và phụ thuộc; custom metrics nếu dùng phải có ý nghĩa và được tích hợp đúng.

Memory tăng không luôn được giải quyết tốt bằng thêm Pod. Nó có thể đến từ queue, cache, payload hoặc cấu hình của từng Pod; scale-out còn tạo thêm overhead. Chẩn đoán nguyên nhân trước.

### 8.4. Tránh hai bên cùng đặt replicas

Nếu HPA quản lý scale, GitOps/controller khác không nên liên tục ép `spec.instances` về một số cố định khác. Cấu hình quyền sở hữu trường/ignore rule phù hợp công cụ và chính sách, không để hai vòng reconcile đánh nhau.

Scale-down cần giữ khả năng cluster/state theo release và thời gian drain, tránh Pod ra/vào liên tục theo nhiễu metric. Đặt min replicas dựa trên HA cần ngay, không chỉ tải trung bình ban đêm.

## 9. Vertical scaling và thay đổi resources

### 9.1. Khi nào tăng tài nguyên mỗi Pod?

Có thể cân nhắc khi CPU/memory của Pod là nút thắt và phụ thuộc còn khả năng. Thay resource có thể cần rollout/restart theo nền tảng và phương thức được hỗ trợ; đánh giá ảnh hưởng như một thay đổi vận hành.

Không để công cụ tự điều chỉnh và restart nhiều Pod cùng lúc mà không hiểu tác động tới phiên, request và capacity. Theo dõi cả rollout, scheduling và quá trình làm nóng.

### 9.2. Khi nào tăng số Pod?

Thử khi có nhu cầu thêm throughput/HA và hệ thống có thể scale ngang trong topology đã chọn. Cần ngân sách DB, cluster network, secret, storage/tác vụ và node phù hợp.

Không giả định throughput luôn tăng tuyến tính theo replicas. Overhead giao tiếp, phân phối tải, cache và datastore có thể giới hạn mức tăng.

### 9.3. Một lựa chọn có thể thay đổi lựa chọn kia

Pod lớn hơn cần node có khoảng trống lớn hơn; Pod nhỏ hơn nhiều hơn làm tăng số kết nối và overhead. Chọn đồng thời requests/limits/replicas/placement, không tối ưu từng thứ độc lập.

Có thể đặt những cấu hình khác nhau cho môi trường, nhưng giữ bằng chứng tải đại diện và không mang secret hoặc dữ liệu production sang nơi thử chỉ để benchmark.

## 10. Kế hoạch đo và nghiệm thu

### 10.1. Các trạng thái bắt buộc cân nhắc

| Trạng thái | Mục tiêu kiểm chứng |
|---|---|
| Tải bình thường | SLO đạt với phân bổ dự kiến, không dựa vào may mắn node rảnh |
| Đỉnh hợp lệ | CPU/memory/queue/pool trong ngưỡng đã chọn |
| Burst ngắn | Không OOM/retry storm, từ chối có kiểm soát nếu cần |
| Cold start/cold cache | Pod mới đủ tài nguyên, readiness đúng và DB không bị sốc |
| Mất một Pod/node | Pod còn lại đạt mục tiêu theo N-1/failure domain |
| Mất zone nếu cam kết | Còn capacity và phụ thuộc đúng topology |
| Rolling update/secret rollout | Có chỗ schedule, pool budget đúng, drain an toàn |
| HPA scale-up/down | Không oscillation, không xung đột Operator/GitOps |
| Thiếu node/quota | Cảnh báo Pending và giới hạn phục hồi rõ |
| Phụ thuộc chậm | CPU thấp không che lỗi latency/queue |

Thử nghiệm phải trong phạm vi được phép, dùng dữ liệu thử và điểm dừng rõ. Không gây outage production tùy ý chỉ vì PDB đã tồn tại.

### 10.2. Metric cần theo dõi

- SLO login, token/refresh và error/timeout theo flow.
- CPU usage/throttling, memory thực, OOM và restart.
- Desired/current/ready/available replicas theo controller thực tế.
- Pending reason, scheduling event, quota và phân bố node/zone.
- HPA current/desired và tính sẵn có của metric.
- DB active/available/waiter, commit latency và giới hạn kết nối.
- Queue, cold cache/reconnect và thời gian phục hồi sau burst/failure.

Không đưa token, email hoặc user ID vào label metrics. Đối chiếu tên metric và khả năng thu thập theo release/công cụ đang dùng.

### 10.3. Phân biệt đạt tài nguyên và đạt dịch vụ

CPU dưới limit không chứng minh login nhanh. Pod ready không chứng minh mọi flow IdP hoạt động. Memory không OOM chưa chứng minh còn headroom cho failover.

Nghiệm thu cần cả dữ liệu tài nguyên lẫn kết quả người dùng. Ghi giới hạn đã biết và trạng thái nào chưa được thử.

## 11. Bài tập áp dụng

Một nhóm có ba Pod Keycloak. Mỗi Pod được đo đạt 120 thao tác/giây trong SLO với tài nguyên bảo đảm theo kế hoạch; đỉnh là 300 thao tác/giây. Họ đặt:

- CPU request rất thấp nhưng limit cao.
- Memory limit chỉ nhỉnh hơn mức dùng khi rảnh.
- Ba Pod có thể cùng nằm trên một node.
- HPA min 2, max 8; DB pool max 30 mỗi Pod.
- Database dành được 220 kết nối, còn job/công cụ cần 20.

**Yêu cầu:** đánh giá khả năng chịu lỗi và lập lại ngân sách.

**Hướng phân tích:**

1. Ba Pod đủ tải bình thường theo giả định, nhưng mất một chỉ còn 240, thiếu đỉnh 300. N-1 cần ít nhất bốn Pod trong mô hình đơn giản.
2. HPA min 2 càng không đủ cho yêu cầu tức thời. Autoscaling có độ trễ và không thay headroom sẵn có.
3. CPU request thấp không phản ánh điều kiện đã dùng đo capacity; cần thử cạnh tranh tài nguyên và đặt request có lý do.
4. Memory phải đo burst/cold start/failover; mức rảnh không đủ chọn limit.
5. Phân bố Pod phải theo node/zone được chọn, tránh mất một node kéo theo mọi instance.
6. Max 8 Pod tạo `8 × 30 + 20 = 260` kết nối trước rollout/terminating reserve, vượt 220. Cần giảm pool/max replicas, tăng ngân sách hoặc thay sizing dựa trên đo, không tự tăng DB limit nếu DB không đủ sức.
7. Nếu cam kết mất zone, tính theo số Pod có thể mất trong zone lớn nhất và khả năng database/ingress còn lại.

Mẫu kế hoạch capacity:

```text
Release/Operator/CRD và topology:
Hỗn hợp tải, peak, burst và SLO:
Capacity an toàn mỗi Pod và điều kiện đo:
CPU/memory requests/limits, sidecar và overhead:
Replicas bình thường/min/max:
N-1, node/zone failure và số Pod còn lại:
Placement/affinity/spread và chỗ schedule theo domain:
PDB, drain, rollout và Pod terminating:
Ngân sách DB/outbound/cluster cho đỉnh đồng thời:
HPA target, signals, stabilization và chủ thể sở hữu scale:
Kết quả kiểm thử và điều kiện phải đánh giá lại:
```

Kế hoạch tốt đặt requests, limits và số replica trong cùng một bài toán: có thể bố trí đủ tài nguyên, phục vụ tải hợp lệ và giữ năng lực cần thiết khi bảo trì hoặc có lỗi. Kubernetes cung cấp cơ chế điều phối; bằng chứng capacity, failure domain và phụ thuộc mới cho biết dịch vụ danh tính đạt mức sẵn sàng nào.