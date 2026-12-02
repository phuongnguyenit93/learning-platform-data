# Ngăn cấu hình số bản sao cố định xung đột với bộ điều khiển tự mở rộng

## Vì sao cấu hình replicas có thể xung đột với autoscaler?

Trong Kubernetes, trường **spec.replicas** của Deployment hoặc StatefulSet biểu diễn số Pod mà controller cần duy trì. Khi số lượng bản sao được đặt cố định trong manifest, hệ thống khai báo như Helm hoặc GitOps có thể liên tục áp dụng lại giá trị đó. Trong khi đó, bộ điều khiển tự mở rộng như **HorizontalPodAutoscaler (HPA)** cũng điều chỉnh số bản sao dựa trên tải và metric.

Nếu cả manifest triển khai và autoscaler cùng cố gắng điều khiển số lượng replica, hai vòng lặp có thể ghi đè lẫn nhau. Ví dụ, Git khai báo 3 replicas, HPA tăng lên 6 khi tải cao, rồi GitOps đồng bộ lại và đưa Deployment về 3. HPA lại thấy tải cao và tăng lại lên 6. Kết quả là số Pod dao động, autoscaling không giữ được quyết định hoặc hệ thống liên tục tạo và xóa Pod.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu quyền sở hữu trường replicas giữa workload manifest và bộ điều khiển tự mở rộng, cách HPA cập nhật scale subresource, và cách cấu hình Helm/GitOps để tránh hai bộ điều khiển cùng quản lý một giá trị.

## Cơ chế scale trong Kubernetes

Deployment và StatefulSet cung cấp **scale subresource** để đọc hoặc cập nhật số bản sao mong muốn. HPA theo dõi metric và điều chỉnh giá trị scale của workload mục tiêu thông qua subresource này. Khi giá trị replicas thay đổi, Deployment controller hoặc StatefulSet controller thực hiện reconciliation để tạo hoặc xóa Pod nhằm đạt số lượng mong muốn.

HPA không thay thế controller quản lý Pod. HPA chỉ tính toán số replica mong muốn; controller của workload mới chịu trách nhiệm tạo, cập nhật và xóa Pod.

~~~mermaid
flowchart TD
    Metrics[Resource metrics / custom metrics] --> HPA[HorizontalPodAutoscaler]
    HPA -->|Cập nhật scale subresource| Scale[Deployment hoặc StatefulSet scale]
    Scale --> Spec[spec.replicas]
    Spec --> Controller[Workload controller]
    Controller --> Pods[Pod được tạo hoặc xóa]
    Git[Git / Helm / GitOps manifest] --> Apply[Apply hoặc reconcile]
    Apply --> Spec
~~~

Trong sơ đồ, cả HPA và hệ thống apply manifest đều có thể tác động đến số replica. Cần thiết kế để chỉ một cơ chế có quyền quyết định số lượng replica trong giai đoạn autoscaling đang hoạt động.

### HPA tính số replica như thế nào?

Với metric sử dụng tài nguyên như CPU, HPA so sánh mức sử dụng hiện tại với mục tiêu cấu hình. Công thức khái niệm thường dùng:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas} \times
\frac{\text{currentMetric}}{\text{targetMetric}}
\right\rceil
\]

Ví dụ, Deployment hiện có 4 Pod, CPU trung bình ở mức 80% trong khi mục tiêu là 50%. HPA có thể tính số replica mong muốn:

\[
\left\lceil 4 \times \frac{80}{50} \right\rceil = 7
\]

Kết quả cuối cùng còn bị giới hạn bởi minReplicas, maxReplicas, tolerance, stabilization window, scale policies và khả năng lấy metric. Công thức giúp hiểu hướng điều chỉnh, không phải cam kết HPA luôn scale ngay đến con số đó.

Với CPU utilization theo phần trăm, container cần khai báo CPU requests để HPA có cơ sở tính mức sử dụng tương đối. Nếu thiếu requests phù hợp, metric utilization có thể không xác định được cho container và HPA có thể không tính được desired replicas như mong đợi.

## Vì sao hai bộ điều khiển ghi đè nhau?

Xét manifest Deployment được lưu trong Git:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

HPA có thể tăng Deployment lên 6 replicas khi tải tăng. Nhưng lần đồng bộ tiếp theo của GitOps hoặc lần triển khai Helm có thể áp dụng lại manifest với replicas: 3. Sau đó HPA tiếp tục đánh giá metric và có thể tăng lại.

~~~mermaid
sequenceDiagram
    participant Git as Git / Helm
    participant API as Kubernetes API
    participant HPA as HPA controller
    participant Deploy as Deployment controller

    Git->>API: Apply replicas=3
    API->>Deploy: Desired replicas=3
    HPA->>API: Scale replicas=6
    API->>Deploy: Desired replicas=6
    Deploy->>API: Tạo thêm Pod
    Git->>API: Reconcile replicas=3
    API->>Deploy: Desired replicas=3
    Deploy->>API: Xóa Pod dư
    HPA->>API: Metric vẫn cao, scale lên 6
~~~

Đây là xung đột quyền sở hữu trạng thái. HPA phản ứng với metric, còn GitOps phản ứng với khác biệt giữa trạng thái trong Git và trạng thái cluster. Mỗi bên đều thực hiện đúng nhiệm vụ riêng, nhưng cấu hình cho phép cả hai cùng điều khiển một trường.

Xung đột cũng có thể xuất hiện khi:

- Helm chart luôn render **spec.replicas** dù autoscaling đã bật.
- Pipeline chạy **kubectl apply** với manifest có replicas cố định sau mỗi lần HPA scale.
- Một script định kỳ chạy **kubectl scale** để đặt số replica thủ công trong khi HPA vẫn hoạt động.
- Nhiều công cụ quản lý cùng một Deployment với cấu hình replicas khác nhau.
- Một người vận hành chỉnh replicas trực tiếp, rồi lần đồng bộ tiếp theo đưa nó về giá trị trong Git.

## Nguyên tắc: chỉ một nguồn quyết định số replica

Khi HPA đang quản lý workload, nên để HPA là nguồn quyết định số lượng replica. Manifest của Deployment hoặc StatefulSet vẫn khai báo image, selector, template, resources, volumes và các cấu hình khác; nhưng không nên tiếp tục áp đặt một giá trị replicas cố định.

Khi autoscaling không được bật, cấu hình replicas trong manifest vẫn phù hợp vì manifest là nguồn quyết định số lượng Pod.

| Chế độ vận hành | Nguồn quyết định replicas | Cấu hình nên dùng |
| --- | --- | --- |
| Không autoscaling | Manifest triển khai | Khai báo spec.replicas trong Deployment/StatefulSet |
| HPA đang hoạt động | HPA thông qua scale subresource | Loại bỏ replicas khỏi manifest được reconcile |
| HPA tạm ngừng theo quy trình | Người vận hành hoặc manifest theo quy trình đã thống nhất | Điều chỉnh min/max hoặc tạm chuyển quyền sở hữu có kiểm soát |
| KEDA quản lý autoscaling | KEDA tạo/quản lý HPA và scale target | Tránh công cụ khác ghi replicas cố định |

Không có một giá trị cố định trong manifest nào có thể vừa giữ nguyên số Pod vừa cho phép HPA tự do thay đổi số lượng. Cần chọn rõ một chế độ vận hành và cấu hình công cụ triển khai tương ứng.

## Cách cấu hình Deployment khi dùng HPA

Khi HPA đã được tạo và quản lý Deployment, hãy bỏ trường replicas khỏi manifest. Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Khi tạo Deployment mới mà không khai báo replicas, API server mặc định số lượng ban đầu là 1; HPA sẽ điều chỉnh theo minReplicas và metric khi controller bắt đầu reconcile. Khi chuyển một Deployment đang chạy từ manifest có replicas cố định sang HPA, thao tác bỏ trường này khỏi manifest có thể khiến API server áp dụng giá trị mặc định trước khi HPA cập nhật lại. Hãy thực hiện chuyển đổi trong một lần triển khai có kiểm soát, theo dõi HPA và số Pod, đồng thời đặt minReplicas phù hợp để hạn chế gián đoạn.

HPA khai báo khoảng replica và metric mục tiêu:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 75
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

Trong ví dụ:

- HPA quản lý Deployment tên catalog trong namespace shop.
- Số replica được giới hạn từ 2 đến 12.
- CPU utilization mục tiêu là 60% và memory utilization mục tiêu là 75% so với requests tương ứng.
- Scale up có thể tăng nhanh theo policy; scale down dùng stabilization window 300 giây để giảm dao động.
- Hành vi thực tế còn phụ thuộc metric có sẵn, requests của container, thuật toán HPA và trạng thái cluster.

Khi có nhiều metric, HPA tính số replica cần thiết cho từng metric rồi thường chọn kết quả lớn nhất trong các kết quả hợp lệ, sau đó áp dụng giới hạn và hành vi scale. Nếu một metric không lấy được, kết quả có thể bị ảnh hưởng; cần kiểm tra trạng thái HPA thay vì giả định metric lỗi sẽ được bỏ qua theo một cách cố định trong mọi trường hợp.

## Cấu hình Helm chart để không render replicas khi autoscaling bật

Nhiều Helm chart có hai giá trị như replicaCount và autoscaling.enabled. Template Deployment cần render replicas chỉ khi autoscaling tắt.

Ví dụ values.yaml:

~~~yaml
replicaCount: 3

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 12
  targetCPUUtilizationPercentage: 60
~~~

Trong template Deployment, có thể dùng điều kiện:

~~~yaml
spec:
{{ if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
{{ end }}
  selector:
    matchLabels:
      app: {{ include "catalog.selectorLabels" . | nindent 8 }}
~~~

Template HPA chỉ được render khi autoscaling bật:

~~~yaml
{{- if .Values.autoscaling.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ include "catalog.fullname" . }}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {{ include "catalog.fullname" . }}
  minReplicas: {{ .Values.autoscaling.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.maxReplicas }}
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: {{ .Values.autoscaling.targetCPUUtilizationPercentage }}
{{- end }}
~~~

Khi autoscaling.enabled là true, Helm render HPA và không render spec.replicas trong Deployment. Khi autoscaling tắt, chart render số lượng từ replicaCount. Cách này giúp cùng một chart hỗ trợ cả hai chế độ mà không tạo hai nguồn ghi replicas.

Sau khi thay đổi template, cần kiểm tra manifest đầu ra trước khi triển khai:

~~~bash
helm template catalog ./chart -n shop -f values-production.yaml
helm diff upgrade catalog ./chart -n shop -f values-production.yaml
~~~

Kiểm tra rằng Deployment không có spec.replicas khi autoscaling bật và HPA trỏ đúng Deployment. Không chỉ kiểm tra file values vì template có thể vẫn render trường replicas bất kể autoscaling.enabled.

## GitOps: giữ quyền tự động reconcile mà không ghi đè scale

GitOps controller liên tục so sánh trạng thái cluster với cấu hình trong Git và có thể sửa drift. Nếu GitOps tiếp tục coi spec.replicas là trường cần quản lý, nó sẽ hoàn nguyên thay đổi do HPA tạo ra.

Cách ưu tiên vẫn là loại bỏ spec.replicas khỏi manifest được render khi HPA hoạt động. Khi không thể thay đổi manifest nguồn ngay, có thể dùng cơ chế ignore field của công cụ GitOps, nhưng cần hiểu rõ cách công cụ đó áp dụng thay đổi.

Ví dụ với Argo CD, có thể bỏ qua khác biệt ở JSON pointer /spec/replicas:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: catalog
      namespace: shop
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
~~~

ignoreDifferences giúp Argo CD không coi thay đổi replicas do HPA tạo ra là drift cần sửa. Tùy cách đồng bộ, RespectIgnoreDifferences=true yêu cầu sync tôn trọng cấu hình ignore khi áp dụng tài nguyên. Cần kiểm tra phiên bản Argo CD và hành vi sync thực tế của tổ chức trước khi dùng cấu hình này.

Không nên đặt ignore rộng cho mọi Deployment nếu chỉ một số workload dùng HPA. Giới hạn theo group, kind, name và namespace giúp giảm nguy cơ bỏ qua một thay đổi replicas đáng lẽ cần quản lý bằng Git.

Với công cụ GitOps khác, hãy tìm cơ chế tương đương để bỏ quyền reconcile trường replicas hoặc cấu hình manifest render không chứa trường đó. Đừng giả định một annotation hoặc cấu hình dành cho Argo CD có tác dụng với Flux, Helm controller hay công cụ khác.

## Server-Side Apply và field ownership

Kubernetes Server-Side Apply (SSA) lưu thông tin field manager trong metadata.managedFields. Cơ chế này giúp quan sát manager nào đã khai báo quyền sở hữu các trường của object và phát hiện một số xung đột khi nhiều manager cùng apply.

Tuy nhiên, managedFields không tự giải quyết mọi xung đột giữa HPA và công cụ triển khai. HPA cập nhật scale subresource; công cụ khác có thể dùng client-side apply, update hoặc cơ chế đồng bộ khác. Tùy cách gọi API, một bên có thể ghi đè giá trị mà không tạo ra lỗi conflict như người vận hành mong đợi.

Các nguyên tắc cần giữ:

- Không ép field ownership bằng tùy chọn force-conflicts chỉ để bỏ qua xung đột mà chưa xác định manager nào nên sở hữu replicas.
- Kiểm tra managedFields khi cần hiểu công cụ nào đang quản lý object và trường liên quan.
- Xác nhận công cụ triển khai dùng client-side apply, server-side apply hay update.
- Chọn một nguồn quyết định replicas và cấu hình các manager khác bỏ trường này.
- Không coi việc có nhiều field manager tự động đồng nghĩa có xung đột; cần đọc ownership và cách cập nhật thực tế.

Có thể xem managed fields:

~~~bash
kubectl get deployment catalog -n shop -o yaml --show-managed-fields
kubectl get deployment catalog -n shop -o jsonpath='{.spec.replicas}'
kubectl get hpa catalog -n shop -o yaml
~~~

Khi xem YAML có managedFields, output có thể dài. Chỉ chia sẻ phần cần thiết và tránh đưa Secret hoặc thông tin nhạy cảm vào log.

## Các thao tác thủ công khi HPA đang hoạt động

Lệnh kubectl scale thay đổi số replica tại thời điểm thực hiện:

~~~bash
kubectl scale deployment/catalog -n shop --replicas=5
~~~

Nếu HPA vẫn hoạt động, HPA có thể điều chỉnh số replica trở lại theo metric và giới hạn min/max trong lần đánh giá tiếp theo. Lệnh scale không tạo một cam kết lâu dài rằng workload sẽ giữ đúng 5 replicas.

Nếu cần thay đổi mức sàn hoặc mức trần, hãy sửa HPA:

~~~bash
kubectl patch hpa catalog -n shop --type merge -p '{"spec":{"minReplicas":4,"maxReplicas":16}}'
~~~

Trong môi trường production, thay đổi HPA cũng nên đi qua nguồn cấu hình được tổ chức quản lý, ví dụ GitOps hoặc Helm values, để tránh drift. Chỉ tạm ngừng HPA khi có quy trình rõ ràng về thời điểm bàn giao quyền điều khiển replicas và cách bật lại autoscaling.

Không nên vừa chạy kubectl scale thủ công, vừa để HPA và GitOps cùng điều khiển replicas mà không có quy ước. Điều đó khiến kết quả phụ thuộc thứ tự reconcile và thời điểm HPA lấy metric.

## Những điều kiện để HPA hoạt động đúng

Loại bỏ replicas khỏi manifest chỉ giải quyết xung đột quyền sở hữu. HPA vẫn cần metric và workload được cấu hình phù hợp.

### Resource metrics và requests

Với metric CPU/memory dạng utilization, container cần khai báo requests. Metrics Server hoặc nguồn resource metrics tương thích phải hoạt động để HPA lấy được dữ liệu sử dụng.

Kiểm tra:

~~~bash
kubectl top pods -n shop
kubectl describe hpa catalog -n shop
kubectl get apiservices
~~~

Nếu HPA báo FailedGetResourceMetric, cần kiểm tra Metrics API, Metrics Server, quyền truy cập kubelet, trạng thái node và dữ liệu metric. Nếu thiếu requests, utilization có thể là unknown cho container tương ứng.

### Min, max và hành vi scale

HPA chỉ điều chỉnh trong khoảng minReplicas và maxReplicas. Nếu workload đã ở maxReplicas mà tải vẫn cao, HPA không thể tiếp tục tăng. Nếu tải thấp, nó không giảm dưới minReplicas.

behavior.scaleUp và behavior.scaleDown giúp điều chỉnh tốc độ scale, giới hạn số Pod thay đổi trong một khoảng thời gian và giảm dao động. Stabilization window cho scale down đặc biệt hữu ích khi tải thay đổi nhanh nhưng không nên chọn thời gian quá dài nếu workload cần thu hẹp nhanh để tiết kiệm tài nguyên.

### Readiness và startup của ứng dụng

Pod mới cần thời gian khởi động và có thể chưa Ready. HPA có một số xử lý để giảm ảnh hưởng của Pod chưa sẵn sàng đến tính toán CPU, nhưng cấu hình readiness/startup probe và thời gian khởi động vẫn quan trọng. Nếu Pod mới liên tục chưa Ready, tăng replicas không đồng nghĩa năng lực phục vụ đã tăng.

### Giới hạn tài nguyên của cluster

HPA có thể yêu cầu nhiều Pod hơn nhưng scheduler vẫn cần node đủ CPU, memory, GPU hoặc topology phù hợp. Nếu cluster hết capacity, Pod mới có thể Pending. Khi cần, Cluster Autoscaler hoặc cơ chế node autoscaling có thể bổ sung node, nhưng đó là lớp mở rộng khác với HPA.

Cần phân biệt:

- **HPA:** tăng/giảm số Pod của workload.
- **Cluster Autoscaler / node autoscaler:** tăng/giảm số node trong cluster dựa trên nhu cầu scheduling.
- **VPA:** đề xuất hoặc điều chỉnh requests/limits của container theo chính sách; có thể tương tác với HPA nếu cùng dùng metric CPU/memory utilization và cần thiết kế cẩn thận.

## Chẩn đoán số replica bị đặt lại liên tục

Khi số replica liên tục tăng rồi giảm, hãy quan sát đồng thời HPA, Deployment, sự kiện và công cụ triển khai.

~~~bash
# Quan sát HPA và lý do scale
kubectl get hpa -n shop -w
kubectl describe hpa catalog -n shop

# Quan sát số replica của Deployment
kubectl get deployment catalog -n shop -w
kubectl describe deployment catalog -n shop

# Xem lịch sử event
kubectl get events -n shop --sort-by=.lastTimestamp

# Xem cấu hình HPA và replicas hiện tại
kubectl get hpa catalog -n shop -o yaml
kubectl get deployment catalog -n shop -o yaml --show-managed-fields
~~~

Đối chiếu thời điểm replicas thay đổi với:

- HPA condition và event như SuccessfulRescale hoặc FailedGetResourceMetric.
- Lần sync của Argo CD, Flux hoặc pipeline triển khai.
- Thời điểm chạy Helm upgrade hoặc kubectl apply.
- Thay đổi thủ công qua kubectl scale.
- Giá trị replicas trong manifest đã render và trong Git.

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| HPA tăng replicas, sau đó Deployment giảm về con số trong Git | GitOps reconcile lại spec.replicas cố định | Bỏ replicas khỏi manifest hoặc cấu hình ignore field có giới hạn |
| Sau mỗi Helm upgrade số Pod trở về replicaCount | Helm template vẫn render spec.replicas khi autoscaling bật | Điều kiện hóa template theo autoscaling.enabled |
| HPA không thay đổi replicas | Metric lỗi, thiếu requests, HPA chưa có target hợp lệ hoặc đã chạm min/max | Kiểm tra HPA conditions, Metrics API, requests và giới hạn |
| Pod tăng nhưng nhiều Pod Pending | Cluster thiếu capacity hoặc ràng buộc scheduling không phù hợp | Kiểm tra scheduler events, quota, node capacity và node autoscaler |
| Replica dao động tăng/giảm liên tục | Metric biến động, stabilization hoặc policy chưa phù hợp | Điều chỉnh HPA behavior, metric và thời gian quan sát |
| kubectl scale bị HPA đổi lại | HPA vẫn là bộ điều khiển hoạt động | Thay đổi HPA min/max hoặc thực hiện quy trình bàn giao quyền điều khiển |

Không nên xử lý bằng cách tăng maxReplicas hoặc xóa HPA ngay khi thấy số Pod bị đặt lại. Trước tiên xác định manager nào đang ghi replicas, manifest nào được render và thời điểm reconcile xảy ra.

## Thực hành: loại bỏ xung đột replicas

Giả sử Deployment catalog đang có 3 replicas trong Git. HPA có minReplicas 2, maxReplicas 10 và CPU target 60%. Khi tải tăng, HPA nâng số Pod lên 7, nhưng Argo CD đồng bộ lại về 3.

Thực hành theo trình tự:

1. Kiểm tra HPA đang trỏ đúng Deployment và đọc trạng thái metric.
2. Kiểm tra manifest nguồn và output render của Helm/Kustomize để xác định spec.replicas có còn xuất hiện không.
3. Sửa nguồn cấu hình để không render replicas khi HPA bật.
4. Nếu công cụ GitOps chưa thể sửa manifest ngay, cấu hình ignore riêng trường /spec/replicas cho đúng workload.
5. Đồng bộ cấu hình và quan sát HPA cùng Deployment qua nhiều chu kỳ.
6. Tạo tải thử nghiệm có kiểm soát để xác nhận HPA tăng số Pod.
7. Giảm tải và quan sát scale down theo stabilization window.
8. Kiểm tra GitOps không hoàn nguyên replicas trong lúc HPA hoạt động.

Tiêu chí hoàn tất:

- HPA trỏ đúng workload và có metric hợp lệ.
- Deployment manifest không còn khai báo replicas cố định khi autoscaling bật, hoặc GitOps bỏ qua trường đó theo cấu hình đã kiểm chứng.
- HPA có thể tăng/giảm trong minReplicas và maxReplicas.
- Các lần sync GitOps hoặc Helm upgrade không đặt lại số replica do HPA quản lý.
- Pod mới được lập lịch và đạt Ready trong giới hạn tài nguyên cluster.
- Khi autoscaling tắt, manifest có thể quản lý replicas theo chế độ đã định nghĩa.

## Nguyên tắc vận hành

- Chỉ để một nguồn quyết định số lượng replicas tại một thời điểm.
- Khi HPA hoạt động, loại spec.replicas khỏi manifest được reconcile nếu có thể.
- Với Helm, chỉ render replicas khi autoscaling tắt.
- Với GitOps, giới hạn ignore field vào đúng workload và xác minh cả diff lẫn sync behavior.
- Không dựa vào managedFields như cơ chế tự động giải quyết mọi xung đột; kiểm tra cách từng công cụ ghi API.
- Không dùng kubectl scale như cấu hình lâu dài khi HPA vẫn hoạt động.
- Điều chỉnh min/max và HPA behavior theo năng lực cluster, thời gian khởi động và biến động tải.
- Bảo đảm metrics, requests, readiness và node capacity đủ để HPA tạo ra năng lực phục vụ thực tế.
- Theo dõi HPA, Deployment, event và lịch sử GitOps/Helm cùng lúc khi replicas thay đổi bất thường.

HPA điều chỉnh số replica qua scale subresource dựa trên metric. Manifest, Helm và GitOps lại có thể áp dụng lại số replica đã khai báo. Khi hai phía cùng ghi trường này, hệ thống có thể liên tục tăng rồi giảm số Pod. Xác định một nguồn sở hữu replicas, bỏ trường cố định khỏi manifest khi autoscaling bật và kiểm tra hành vi reconcile giúp HPA hoạt động ổn định, có thể dự đoán và phù hợp với trạng thái mong muốn của workload.
