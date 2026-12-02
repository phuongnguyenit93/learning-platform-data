# Vai trò của nền tảng điều phối container

Trong vòng đời triển khai ứng dụng, container đóng gói ứng dụng cùng các thành phần cần thiết để chạy, còn nền tảng điều phối container quản lý cách các container được tạo, đặt lên máy, kết nối, mở rộng và thay thế khi có lỗi. Khi một ứng dụng có nhiều thành phần hoặc cần chạy trên nhiều máy chủ, việc tự khởi động và theo dõi từng container bằng lệnh thủ công nhanh chóng trở nên khó kiểm soát. Nền tảng điều phối cung cấp một lớp quản lý tập trung để đội ngũ mô tả trạng thái mong muốn và để hệ thống tự đưa môi trường chạy tiến gần đến trạng thái đó.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, người học tìm hiểu toàn bộ vòng đời triển khai từ artifact, cấu hình và môi trường đích đến kiểm tra sức khỏe, điều phối lưu lượng và xác minh sau phát hành. Nền tảng điều phối là một mắt xích quan trọng trong vòng đời này: nó nhận thông tin về phiên bản cần chạy, phân bổ tài nguyên, duy trì số lượng bản chạy, cung cấp mạng và lưu trữ, hỗ trợ rollout, đồng thời phát ra trạng thái để pipeline và hệ thống quan sát có thể xác minh kết quả.

Nền tảng điều phối không thay thế CI/CD và cũng không tự bảo đảm ứng dụng đúng về nghiệp vụ. CI/CD thường chịu trách nhiệm tạo, kiểm thử và chuyển artifact đến môi trường đích; nền tảng điều phối chịu trách nhiệm quản lý workload tại môi trường đó. Hai phần phối hợp thông qua manifest, API, image registry, cấu hình, chính sách và tín hiệu sức khỏe.

## 1. Từ container riêng lẻ đến workload được điều phối

Một container thường chạy một tiến trình chính trong một môi trường được cô lập. Container runtime như containerd hoặc CRI-O chịu trách nhiệm tạo và quản lý container trên một máy. Runtime có thể tải image, tạo filesystem, thiết lập namespace và cgroup, khởi chạy tiến trình rồi dừng container khi được yêu cầu.

Runtime trên một máy chưa giải quyết đầy đủ các bài toán khi ứng dụng cần chạy trên nhiều máy:

- Chọn máy nào có đủ CPU, memory, dung lượng và điều kiện phù hợp để chạy workload.
- Duy trì số bản chạy khi máy hoặc tiến trình gặp lỗi.
- Phân phối lưu lượng đến các bản chạy đang sẵn sàng.
- Thay phiên bản theo từng bước để hạn chế gián đoạn.
- Mở rộng hoặc thu hẹp số bản chạy theo nhu cầu.
- Quản lý cấu hình, secret, mạng và lưu trữ cho nhiều thành phần.
- Cung cấp trạng thái nhất quán để người vận hành biết hệ thống đang ở đâu trong quá trình triển khai.

Nền tảng điều phối container giải quyết các bài toán này ở cấp cụm (cluster). Nó quản lý nhiều máy tính như một tài nguyên triển khai chung, tiếp nhận khai báo workload và phối hợp các thành phần để đưa workload vào trạng thái mong muốn.

| Thành phần | Trách nhiệm chính |
|---|---|
| Container image | Đóng gói ứng dụng, runtime và dependency cần thiết |
| Container runtime | Tạo, chạy, giám sát và dừng container trên một máy |
| Node | Máy vật lý hoặc máy ảo cung cấp CPU, memory, mạng và lưu trữ |
| Orchestrator | Lập lịch, duy trì trạng thái, phối hợp mạng, lưu trữ và rollout trên toàn cụm |
| CI/CD | Build, kiểm thử, đóng gói, phê duyệt và phát hành artifact |
| Monitoring/logging/tracing | Thu thập tín hiệu vận hành để đánh giá sức khỏe và điều tra sự cố |

Có thể xem container runtime là thành phần thực thi tại từng node, còn orchestrator là lớp điều phối ở cấp cụm. Nền tảng điều phối gọi hoặc phối hợp với runtime thông qua giao diện phù hợp; nó không tự thực thi mọi tiến trình container.

## 2. Kiến trúc cơ bản của nền tảng điều phối

Nhiều nền tảng điều phối có kiến trúc gồm **control plane** và **data plane**. Tên gọi, cách triển khai và mức độ phân tách có thể khác nhau, nhưng hai nhóm trách nhiệm này là mô hình hữu ích để hiểu cách hệ thống vận hành.

### 2.1. Control plane: nơi quản lý trạng thái cụm

Control plane tiếp nhận yêu cầu từ người dùng hoặc pipeline, lưu trạng thái khai báo, lập lịch workload và điều phối các controller. Trong Kubernetes, các thành phần điển hình gồm:

- **API server:** cổng giao tiếp để client, pipeline và các thành phần khác đọc hoặc thay đổi đối tượng trong cụm.
- **State store:** lưu trạng thái mong muốn và trạng thái đã quan sát. Trong Kubernetes, etcd là kho dữ liệu nhất quán của control plane.
- **Scheduler:** chọn node phù hợp cho Pod chưa được gán node, dựa trên tài nguyên, ràng buộc và chính sách.
- **Controller manager:** chạy các controller để so sánh trạng thái thực tế với trạng thái mong muốn và thực hiện hành động điều chỉnh.
- **Cloud controller manager** (khi có): tích hợp các chức năng của nền tảng cloud như load balancer, route hoặc volume.

Control plane không nhất thiết chạy trên cùng node với workload ứng dụng. Trong môi trường production, các thành phần quan trọng thường được triển khai có dự phòng để giảm nguy cơ một máy lỗi làm mất khả năng quản lý cụm.

### 2.2. Data plane: nơi workload thực sự chạy

Data plane gồm các node thực thi workload và những thành phần hỗ trợ kết nối, lưu lượng, lưu trữ. Với Kubernetes, một node thường có:

- **Kubelet:** agent trên node, nhận Pod được giao và phối hợp với container runtime để bảo đảm container chạy theo khai báo.
- **Container runtime:** tải image và thực thi container thông qua giao diện runtime phù hợp.
- **Network components:** thiết lập kết nối mạng cho Pod và hỗ trợ Service hoặc chính sách mạng theo giải pháp của cụm.
- **Workload containers:** tiến trình ứng dụng và các container phụ trợ được khai báo trong Pod.

Control plane quyết định workload nên chạy ở đâu và cần đạt trạng thái nào; data plane thực thi yêu cầu và báo lại trạng thái. Cụm có thể có nhiều node worker để phân tán workload và tăng khả năng chịu lỗi.

~~~mermaid
flowchart TB
    U["Người vận hành / CI/CD"] --> API["API của nền tảng điều phối"]
    subgraph CP["Control plane"]
        API --> STORE["Kho trạng thái cụm"]
        API --> SCHED["Scheduler"]
        API --> CTRL["Controllers"]
        STORE <--> SCHED
        STORE <--> CTRL
    end
    SCHED --> K1["Node agent"]
    CTRL --> K1
    SCHED --> K2["Node agent"]
    CTRL --> K2
    subgraph DP["Data plane"]
        K1 --> R1["Container runtime"]
        R1 --> P1["Pod / Container"]
        K2 --> R2["Container runtime"]
        R2 --> P2["Pod / Container"]
        P1 <--> NET["Mạng dịch vụ"]
        P2 <--> NET
    end
    API --> OBS["Trạng thái và sự kiện"]
    K1 --> OBS
    K2 --> OBS
~~~

Sơ đồ mô tả luồng khái niệm. Một nền tảng thực tế có thể phân tách hoặc gộp các thành phần khác nhau, và các thành phần mạng/lưu trữ có thể đến từ plugin hoặc dịch vụ của nhà cung cấp.

## 3. Khai báo trạng thái mong muốn và vòng lặp điều hòa

Một chức năng cốt lõi của orchestrator là quản lý workload theo trạng thái mong muốn (desired state). Thay vì yêu cầu hệ thống thực hiện một chuỗi lệnh thủ công như tạo ba container, kiểm tra từng container và tạo lại container bị mất, người vận hành khai báo rằng ứng dụng cần có ba bản chạy. Controller liên tục quan sát trạng thái thực tế (observed state) và điều chỉnh khi hai trạng thái khác nhau.

~~~mermaid
flowchart TD
    A["Khai báo desired state"] --> B["API lưu trạng thái"]
    B --> C["Controller quan sát actual state"]
    C --> D{"Đã khớp mong muốn?"}
    D -->|Có| E["Tiếp tục theo dõi"]
    E --> C
    D -->|Chưa| F["Tạo hành động điều chỉnh"]
    F --> G["Scheduler / node agent / runtime"]
    G --> H["Cập nhật trạng thái thực tế"]
    H --> C
~~~

Vòng lặp này thường được gọi là reconciliation loop. Controller không chỉ chạy một lần khi nhận lệnh; nó tiếp tục quan sát để phát hiện sai lệch. Ví dụ, nếu workload khai báo ba replica nhưng một Pod bị xóa hoặc node gặp sự cố, controller có thể yêu cầu tạo Pod thay thế để trở lại số lượng mong muốn.

Mô hình khai báo giúp triển khai có tính lặp lại và hỗ trợ tự phục hồi. Tuy vậy, desired state chỉ có ý nghĩa khi manifest và cấu hình được quản lý đúng. Nếu pipeline gửi nhầm image, namespace hoặc số replica, controller sẽ kiên định đưa cụm đến trạng thái sai đã được khai báo.

## 4. Những chức năng chính của nền tảng điều phối container

### 4.1. Lập lịch workload lên node

Scheduler chọn node để chạy workload dựa trên các điều kiện như:

- CPU và memory còn khả dụng.
- Yêu cầu tài nguyên của container.
- Node selector, affinity và anti-affinity.
- Taints và tolerations.
- Vùng sẵn sàng, topology và yêu cầu phân tán.
- Chính sách ưu tiên, quota và giới hạn của namespace.
- Khả năng tiếp cận volume hoặc tài nguyên đặc thù.

Ví dụ, một workload xử lý dữ liệu lớn có thể yêu cầu nhiều memory; workload khác cần chạy trên node có GPU; hai replica của dịch vụ quan trọng có thể được phân tán sang các node hoặc zone khác nhau để tránh một sự cố đơn lẻ làm ngừng cả dịch vụ.

Scheduler thường chỉ đưa ra quyết định dựa trên thông tin và chính sách mà nền tảng biết. Nó không tự hiểu đầy đủ đặc tính nghiệp vụ hoặc mọi loại tranh chấp tài nguyên bên trong ứng dụng. Người thiết kế cần khai báo requests/limits hợp lý và quan sát mức sử dụng thực tế để tránh overcommit hoặc lãng phí tài nguyên.

### 4.2. Duy trì số lượng bản chạy và tự phục hồi

Controller có thể duy trì số replica được khai báo. Khi một container kết thúc bất thường, runtime và node agent có thể khởi động lại theo chính sách; khi Pod hoặc node không còn đáp ứng, controller cấp workload thay thế nếu điều kiện cho phép.

Khả năng tự phục hồi có giới hạn:

- Nếu ứng dụng khởi động nhưng liên tục lỗi nghiệp vụ, orchestrator có thể không nhận ra nếu health check không phản ánh lỗi đó.
- Nếu mọi node đều hết tài nguyên, Pod thay thế có thể ở trạng thái chờ lập lịch.
- Nếu volume hoặc dịch vụ phụ thuộc bị lỗi, khởi động lại container không giải quyết được nguyên nhân gốc.
- Nếu cấu hình sai được khai báo, controller có thể lặp lại việc tạo workload lỗi.

Vì vậy, self-healing cần đi cùng readiness/liveness/startup probes, metric, log, cảnh báo và kế hoạch xử lý lỗi ở tầng ứng dụng.

### 4.3. Khám phá dịch vụ và phân phối lưu lượng

Các Pod có thể được tạo mới, xóa hoặc chuyển node trong suốt vòng đời. Địa chỉ IP của một Pod thường không nên được xem là địa chỉ cố định mà client phải lưu lâu dài. Nền tảng điều phối cung cấp cơ chế định danh ổn định hơn như Service, DNS nội bộ hoặc endpoint registry.

Service thường cung cấp một điểm truy cập ổn định và tập hợp các backend đủ điều kiện nhận traffic. Khi Pod thay đổi, endpoint tương ứng được cập nhật theo trạng thái và readiness. Cơ chế dataplane hoặc proxy của nền tảng sẽ chuyển request đến backend phù hợp.

Đối với traffic từ bên ngoài, có thể cần Ingress, Gateway API, load balancer hoặc cơ chế tương đương để định tuyến theo host, path, TLS và chính sách truy cập. Tên gọi và khả năng hỗ trợ tùy nền tảng.

Service discovery không bảo đảm mọi request đều thành công. Ứng dụng vẫn cần timeout, retry có giới hạn, circuit breaker và xử lý lỗi phụ thuộc để tránh một dịch vụ chậm làm lan truyền sự cố.

### 4.4. Mở rộng và thu hẹp quy mô

Orchestrator có thể hỗ trợ mở rộng theo nhiều cách:

- **Horizontal scaling:** tăng hoặc giảm số replica.
- **Vertical scaling:** điều chỉnh CPU/memory cho từng workload, tùy khả năng nền tảng và chính sách.
- **Cluster/node scaling:** thêm hoặc loại node để cung cấp năng lực cho toàn cụm.
- **Event-driven scaling:** điều chỉnh theo hàng đợi, độ trễ hoặc tín hiệu ngoài CPU/memory nếu tích hợp bộ autoscaler phù hợp.

Horizontal Pod Autoscaler (HPA) trong Kubernetes là ví dụ về cơ chế điều chỉnh số replica dựa trên metric. Cluster Autoscaler hoặc cơ chế tương đương có thể điều chỉnh số node khi workload không thể được lập lịch do thiếu tài nguyên. Các bộ autoscaler cần metric đáng tin cậy, giới hạn min/max và thời gian ổn định để tránh dao động liên tục.

Scale out không phải lúc nào cũng làm ứng dụng nhanh hơn. Nếu nút thắt nằm ở database, giới hạn kết nối hoặc API bên ngoài, tăng số replica có thể làm áp lực lên dependency tăng thêm. Cần quan sát cả ứng dụng và các dịch vụ phụ thuộc khi đặt chính sách autoscaling.

### 4.5. Triển khai phiên bản mới và điều phối rollout

Nền tảng điều phối hỗ trợ thay đổi workload theo chiến lược như rolling update, recreate hoặc tích hợp với cơ chế canary/blue-green. Với rolling update, một số bản chạy mới được tạo trong khi bản cũ được thay dần theo giới hạn cấu hình. Readiness probe giúp nền tảng biết khi nào bản mới đủ điều kiện nhận traffic.

Các tham số quan trọng có thể gồm:

- Số bản chạy tối đa được tạo thêm trong quá trình cập nhật.
- Số bản chạy tối thiểu phải luôn sẵn sàng.
- Thời gian chờ ứng dụng khởi động.
- Readiness gate và điều kiện tiếp nhận traffic.
- Thời gian chờ rollout hoàn tất trước khi đánh dấu thất bại.
- Chính sách dừng, rollback hoặc chuyển sang bản sửa.

Nền tảng điều phối thường quản lý vòng đời workload và trạng thái rollout. Pipeline vẫn cần kiểm tra trước phát hành, phê duyệt, kiểm thử nghiệp vụ và xác minh sau phát hành. Đối với canary nâng cao, việc phân chia traffic theo phần trăm hoặc theo nhóm người dùng có thể cần service mesh, gateway hoặc công cụ progressive delivery bổ sung.

### 4.6. Quản lý cấu hình và secret

Ứng dụng cần cấu hình theo môi trường như endpoint, feature flag, timeout, giới hạn tài nguyên và thông tin xác thực. Orchestrator có thể cung cấp đối tượng ConfigMap, Secret hoặc tích hợp với hệ thống cấu hình bên ngoài.

Một số nguyên tắc cần giữ:

- Tách cấu hình khỏi image để cùng một artifact có thể được triển khai ở nhiều môi trường.
- Quản lý manifest và revision cấu hình trong hệ thống có version control.
- Hạn chế quyền đọc secret theo namespace, service account và workload.
- Không đưa secret dạng rõ vào repository, log, image hoặc output pipeline.
- Hiểu rõ cách nền tảng mã hóa secret khi lưu trữ và cách cấp phát secret cho container.
- Lập kế hoạch cập nhật hoặc xoay vòng secret; không giả định mọi ứng dụng tự nhận giá trị mới khi secret thay đổi.

Secret object không tự động đồng nghĩa với một hệ thống quản lý bí mật hoàn chỉnh. Mức bảo vệ còn phụ thuộc vào cấu hình mã hóa, RBAC, audit, chính sách backup và tích hợp với KMS hoặc secret manager.

### 4.7. Cấp phát lưu trữ và quản lý dữ liệu bền vững

Container có vòng đời có thể ngắn; filesystem bên trong container thường không phù hợp để lưu dữ liệu cần tồn tại sau khi container bị thay thế. Nền tảng điều phối có thể kết nối workload với volume bền vững thông qua PersistentVolume, PersistentVolumeClaim và StorageClass hoặc cơ chế tương đương.

Cần phân biệt:

- **Ephemeral storage:** dữ liệu tạm gắn với vòng đời Pod/container.
- **Persistent volume:** dữ liệu được lưu độc lập hơn với vòng đời workload.
- **Backup/snapshot:** bản sao phục vụ khôi phục dữ liệu theo mục tiêu RPO/RTO.

Gắn volume không tự tạo ra chiến lược backup. Ứng dụng có thể cần quiesce hoặc phối hợp transaction để snapshot nhất quán. Cũng cần kiểm tra access mode, hiệu năng IOPS, độ trễ, zone, chính sách retention và cách phục hồi khi node hoặc storage backend gặp sự cố.

### 4.8. Cung cấp mạng và chính sách bảo mật

Nền tảng điều phối thiết lập mô hình mạng cho workload: Pod-to-Pod, Pod-to-Service và kết nối ra ngoài. Plugin mạng hoặc thành phần tương đương chịu trách nhiệm cấp địa chỉ, định tuyến và thực thi một phần chính sách.

NetworkPolicy trong Kubernetes là ví dụ về cách giới hạn luồng kết nối giữa các Pod theo namespace, label, port hoặc hướng traffic, nếu plugin mạng hỗ trợ. Để bảo vệ dịch vụ, cần kết hợp phân đoạn mạng với TLS, xác thực service-to-service, quyền tối thiểu và quản lý danh tính workload.

Orchestrator cũng cung cấp các cơ chế như namespace, service account, RBAC, admission policy và security context. Chúng giúp giới hạn ai có thể thay đổi workload, workload chạy với quyền nào và cấu hình nào được phép đi vào cụm. Chính sách cần được thiết kế nhất quán từ pipeline đến runtime.

### 4.9. Quan sát trạng thái và hỗ trợ vận hành

Nền tảng điều phối cung cấp trạng thái và sự kiện như Pod pending, container restart, image pull failure, node pressure, rollout progress và volume mount error. Đây là tín hiệu quan trọng để xác định vấn đề xảy ra ở tầng lập lịch, node, mạng, lưu trữ hay ứng dụng.

Một hệ thống quan sát đầy đủ thường kết hợp:

- **Metrics:** số replica sẵn sàng, mức dùng CPU/memory, restart count, request rate, error rate và latency.
- **Logs:** log ứng dụng, container runtime, node agent và control plane.
- **Traces:** theo dõi request qua nhiều service.
- **Events:** ghi lại thay đổi trạng thái và hành động của controller.
- **Deployment metadata:** release ID, image digest, config revision và thời điểm rollout.

Nên liên kết tín hiệu này với bản ghi phát hành. Khi lỗi tăng sau rollout, đội ngũ có thể biết workload nào đang chạy digest nào, cấu hình nào đã được áp dụng và controller đã thực hiện hành động gì.

## 5. Ví dụ: triển khai một dịch vụ web trên Kubernetes

Giả sử một nhóm phát hành dịch vụ web tên là **catalog-api**. CI đã build image và đẩy lên registry với digest bất biến. Pipeline gửi manifest đến cụm Kubernetes để khai báo ba replica. Ví dụ rút gọn dưới đây minh họa Deployment và Service; các giá trị image, tài nguyên và probe cần được thay bằng thông số đã kiểm thử của ứng dụng thực tế.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
  labels:
    app: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example/catalog-api@sha256:0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Trong ví dụ:

1. Deployment khai báo ba replica và cách thay thế Pod theo rolling update.
2. Image được tham chiếu bằng digest để xác định chính xác nội dung đã build.
3. Requests giúp scheduler đánh giá tài nguyên cần thiết; limits đặt giới hạn sử dụng theo cơ chế của nền tảng.
4. Readiness probe cho biết khi nào Pod có thể nhận traffic; liveness probe hỗ trợ phát hiện tiến trình cần khởi động lại.
5. Service tạo địa chỉ truy cập ổn định trong cụm và chọn các Pod mang label phù hợp.

Khi pipeline cập nhật digest image, Deployment controller tạo ReplicaSet mới và thay thế Pod theo chiến lược đã khai báo. Scheduler chọn node cho Pod mới; node agent phối hợp runtime tải image và khởi chạy container. Khi readiness đạt, Pod được đưa vào tập endpoint phù hợp của Service. Pipeline theo dõi trạng thái rollout và chạy smoke test để xác minh luồng nghiệp vụ.

Manifest trên chỉ là ví dụ tối thiểu. Một triển khai production còn cần quản lý cấu hình và secret, ingress/gateway, NetworkPolicy, service account, RBAC, disruption budget, topology spread, autoscaling, logging/metrics, storage nếu có và các quy tắc bảo mật của tổ chức.

## 6. Nền tảng điều phối phối hợp với CI/CD như thế nào?

CI/CD và orchestrator có trách nhiệm khác nhau nhưng phải chia sẻ định danh phát hành và kết quả triển khai. Một luồng điển hình:

~~~mermaid
flowchart TD
    A["Commit mã nguồn"] --> B["CI: build và kiểm thử"]
    B --> C["Đóng gói image và tạo digest"]
    C --> D["Đẩy image lên registry"]
    D --> E["Tạo manifest / release record"]
    E --> F["CD gửi desired state đến orchestrator"]
    F --> G["Scheduler và node agent triển khai workload"]
    G --> H["Readiness và rollout status"]
    H --> I{"Rollout đạt?"}
    I -->|Có| J["Smoke test và xác minh nghiệp vụ"]
    I -->|Không| K["Dừng rollout / phục hồi"]
    J --> L["Ghi nhận release thành công"]
    K --> M["Rollback hoặc roll-forward theo kế hoạch"]
    M --> N["Xác minh dịch vụ và dữ liệu"]
~~~

Để quy trình có thể truy vết, pipeline nên lưu ít nhất:

- Commit ID và CI run ID.
- Artifact image cùng digest.
- Phiên bản manifest và cấu hình.
- Cluster, namespace và workload đích.
- Release/deployment ID.
- Thời điểm bắt đầu, tiến độ và kết quả rollout.
- Kết quả smoke test, metric gate và quyết định phục hồi nếu có.

Pipeline có thể gửi manifest trực tiếp qua API, dùng Helm chart, Kustomize, GitOps controller hoặc công cụ CD khác. Dù chọn cách nào, cần xác định rõ nguồn sự thật của desired state. Nếu cả pipeline và GitOps controller cùng sửa một đối tượng mà không có quy ước ownership, hai bên có thể liên tục ghi đè thay đổi của nhau.

## 7. Giới hạn và rủi ro khi sử dụng nền tảng điều phối

Nền tảng điều phối giảm nhiều thao tác thủ công nhưng bổ sung một lớp hệ thống cần vận hành và bảo vệ. Một số rủi ro thường gặp:

| Rủi ro | Biểu hiện | Hướng kiểm soát |
|---|---|---|
| Khai báo tài nguyên sai | Pod pending, bị OOMKilled hoặc node quá tải | Đo mức dùng thực tế, đặt requests/limits và quota |
| Probe thiết kế sai | Pod bị restart liên tục hoặc nhận traffic quá sớm | Phân biệt startup, readiness và liveness; kiểm thử ngưỡng |
| Phụ thuộc control plane | Không thể thay đổi trạng thái khi control plane mất khả năng hoạt động | Dự phòng control plane, backup state và diễn tập khôi phục |
| Cấu hình mạng sai | Service không truy cập được hoặc traffic bị mở quá rộng | Kiểm tra DNS, endpoint, NetworkPolicy và luồng mạng |
| Lưu trữ không sẵn sàng | Pod không mount được volume hoặc dữ liệu không bền vững | Kiểm tra StorageClass, access mode, backup và restore |
| Secret bị lộ | Token xuất hiện trong manifest, log hoặc image | Dùng secret manager, RBAC, audit và redaction |
| Rollout không tương thích | Phiên bản mới và cũ không thể cùng chạy | Thiết kế API/schema tương thích và kiểm soát migration |
| Autoscaling dao động | Replica tăng giảm liên tục hoặc làm quá tải dependency | Chọn metric, cooldown, min/max và quan sát dependency |
| Drift giữa Git và cụm | Trạng thái thực tế khác cấu hình được review | Xác định nguồn sự thật, audit và cơ chế reconcile |

Orchestrator cũng không loại bỏ nhu cầu thiết kế ứng dụng tốt. Ứng dụng nên xử lý tín hiệu dừng, đóng kết nối có kiểm soát, không lưu trạng thái quan trọng trong filesystem tạm, hỗ trợ health endpoint có ý nghĩa và có timeout cho lời gọi phụ thuộc.

## 8. Chọn nền tảng điều phối phù hợp

Không phải mọi hệ thống đều cần một cụm Kubernetes tự quản lý. Lựa chọn nền tảng cần dựa trên yêu cầu vận hành và mức độ phức tạp:

- **Nền tảng container managed:** nhà cung cấp quản lý phần lớn control plane và một phần vận hành hạ tầng. Phù hợp khi đội ngũ muốn tập trung vào workload và chấp nhận mô hình dịch vụ của nhà cung cấp.
- **Kubernetes tự quản lý:** cho phép kiểm soát sâu cấu hình và hạ tầng, nhưng đội ngũ phải chịu trách nhiệm nâng cấp, HA, bảo mật, backup và vận hành control plane.
- **Container platform đơn giản hoặc PaaS:** có thể phù hợp với ứng dụng ít thành phần, nhu cầu triển khai tiêu chuẩn và đội ngũ không cần tùy biến sâu.
- **Orchestrator khác:** có thể đáp ứng tốt một số mô hình workload hoặc môi trường cụ thể; cần đánh giá hệ sinh thái, khả năng tích hợp và kỹ năng vận hành hiện có.

Các tiêu chí lựa chọn nên gồm quy mô workload, yêu cầu sẵn sàng, mô hình mạng và lưu trữ, bảo mật, khả năng mở rộng, chi phí, tính di động, mức độ khóa nhà cung cấp, kỹ năng đội ngũ và tổng chi phí vận hành. Chi phí không chỉ là giá node; còn gồm thời gian quản trị, giám sát, nâng cấp, xử lý sự cố và đào tạo.

## 9. Bộ kiểm tra khi đưa workload lên nền tảng điều phối

### Trước khi triển khai

- [ ] Image đã được kiểm thử và định danh bằng digest.
- [ ] Namespace, cluster và môi trường đích đã được xác định chính xác.
- [ ] Requests/limits phản ánh nhu cầu tài nguyên đã đo hoặc ước lượng có căn cứ.
- [ ] Readiness, liveness và startup probe phù hợp với hành vi khởi động của ứng dụng.
- [ ] Cấu hình và secret được cấp qua cơ chế có kiểm soát quyền.
- [ ] Service, DNS, ingress/gateway và chính sách mạng đã được kiểm tra.
- [ ] Storage và backup được xác định nếu workload lưu dữ liệu bền vững.
- [ ] Chính sách rollout, dừng và phục hồi đã được chuẩn bị.
- [ ] Pipeline có release ID và lưu được manifest/config revision.

### Trong khi triển khai

- [ ] Pod được scheduler gán node và container khởi động thành công.
- [ ] Readiness đạt trước khi tăng traffic.
- [ ] Số replica sẵn sàng và tiến độ rollout được theo dõi.
- [ ] Log, metric và event không cho thấy lỗi tăng bất thường.
- [ ] Pipeline dừng hoặc giới hạn rollout khi vượt ngưỡng đã định.

### Sau khi triển khai

- [ ] Digest image và cấu hình thực tế khớp release record.
- [ ] Service có endpoint sẵn sàng và luồng truy cập hoạt động đúng.
- [ ] Smoke test xác minh các chức năng quan trọng.
- [ ] Error rate, latency và tài nguyên ở mức chấp nhận được.
- [ ] Không còn Pod lỗi, rollout dở dang hoặc drift chưa giải thích.
- [ ] Sự kiện phát hành và kết quả xác minh đã được lưu để truy vết.

## 10. Kết luận

Nền tảng điều phối container quản lý workload ở cấp cụm: lập lịch lên node, duy trì trạng thái mong muốn, tự phục hồi, khám phá dịch vụ, phân phối lưu lượng, mở rộng, rollout và kết nối với cấu hình, mạng, lưu trữ cùng hệ thống quan sát. Control plane điều phối quyết định và trạng thái; data plane thực thi workload trên các node.

Trong một quy trình triển khai hoàn chỉnh, CI/CD tạo và xác minh artifact, còn orchestrator đưa artifact đó vào môi trường chạy theo manifest đã kiểm soát. Đội ngũ cần liên kết image digest, config revision, release ID và rollout event để tái lập, truy vết và phục hồi được mỗi lần phát hành. Khi kết hợp desired state với health check, metric gate và kế hoạch rollback/roll-forward, nền tảng điều phối trở thành lớp thực thi giúp triển khai ứng dụng nhất quán và có thể kiểm soát trên nhiều máy.
