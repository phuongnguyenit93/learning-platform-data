# Lựa chọn kind, minikube hoặc cụm được quản lý theo mục tiêu học

## 1. Vì sao phải chọn môi trường Kubernetes trước khi thực hành?

Kubernetes điều phối ứng dụng theo **trạng thái mong muốn**: người vận hành khai báo số replica, image, tài nguyên, cấu hình mạng và lưu trữ; các controller liên tục quan sát trạng thái thực tế rồi điều chỉnh để tiến gần đến khai báo. Ta có thể học phần cốt lõi này trên laptop, nhưng không phải mọi môi trường đều mô phỏng được các thành phần của hạ tầng cloud.

Trong chương **Thiết lập cụm**, lựa chọn môi trường là một quyết định về **mục tiêu học tập, nguồn lực và mức độ giống môi trường vận hành**, chứ không chỉ là chọn công cụ cài đặt nhanh nhất. Bài này giúp lựa chọn giữa:

- **kind** (*Kubernetes IN Docker*): chạy các node Kubernetes dưới dạng container, thuận tiện để tạo/xóa cụm, kiểm tra manifest và thử nghiệm nhiều node.
- **minikube**: cung cấp môi trường Kubernetes cục bộ để khám phá cluster, addon và thao tác vận hành bằng `kubectl`.
- **Cụm được quản lý** (*managed Kubernetes*), ví dụ Amazon EKS, Azure AKS hoặc Google GKE: nhà cung cấp cloud quản lý một phần hoặc phần lớn control plane; người học làm việc với danh tính, mạng, tài nguyên và dịch vụ cloud thực tế.

Sau bài học, bạn cần có thể giải thích vì sao một bài lab phù hợp với môi trường đã chọn; dựng một cụm phù hợp với nguồn lực sẵn có; triển khai, cập nhật, theo dõi và dọn dẹp workload an toàn; đồng thời nhận ra giới hạn của lab cục bộ khi học networking, storage, scheduling, RBAC và autoscaling.

## 2. Phân biệt phần Kubernetes chung và phần phụ thuộc môi trường

Mỗi môi trường đều có Kubernetes API để `kubectl` gửi yêu cầu, scheduler để chọn node cho Pod và các controller để duy trì trạng thái mong muốn. Các đối tượng như `Pod`, `Deployment`, `Service`, `ConfigMap`, `Secret` và `RoleBinding` vẫn sử dụng các API Kubernetes tương ứng.

Sự khác biệt chủ yếu nằm ở **vị trí và cách vận hành node**, **đường đi của lưu lượng mạng**, **khả năng cấp phát tài nguyên bên ngoài cluster**, **tích hợp nhận dạng/quyền truy cập** và **chi phí**.

```mermaid
flowchart TD
    A[Chọn mục tiêu thực hành] --> B{Cần tích hợp hạ tầng cloud thật?}
    B -->|Có| C[Cụm Kubernetes được quản lý]
    B -->|Không| D{Ưu tiên lab tái tạo nhanh, CI hoặc nhiều node?}
    D -->|Có| E[kind]
    D -->|Không| F[minikube]
    E --> G[Thực hành API, workload, scheduling]
    F --> H[Thực hành tương tác, addon, mạng cục bộ]
    C --> I[Thực hành IAM, load balancer, storage, vận hành cloud]
```

Sơ đồ là điểm xuất phát, không phải quy tắc cứng: kind có thể chạy addon; minikube cũng có thể chạy nhiều node; và một số khái niệm vận hành vẫn học tốt trên cả ba môi trường.

| Tiêu chí | kind | minikube | Cụm được quản lý |
| --- | --- | --- | --- |
| Hạ tầng chạy cluster | Container trên máy cá nhân/CI | Máy ảo hoặc container, tùy driver | Hạ tầng của nhà cung cấp cloud |
| Nhu cầu phù hợp nhất | Test manifest, lab có thể tái tạo, thử nhiều node | Học tương tác trên laptop, thử addon, debug | Học tích hợp cloud và quy trình vận hành gần thực tế |
| Tạo/xóa môi trường | Nhanh và dễ tự động hóa | Thuận tiện qua profile và CLI | Cần cấu hình tài khoản, mạng, quyền và tài nguyên |
| Network và `LoadBalancer` | Phải cấu hình thêm nếu muốn mô phỏng ingress/LB | Có tiện ích và addon cho truy cập cục bộ | Tích hợp LB, DNS, gateway/VPC tùy nền tảng |
| Lưu trữ | Chủ yếu phục vụ thử nghiệm; phụ thuộc provisioner bổ sung | Có cơ chế/addon storage phục vụ local lab | Thường tích hợp CSI và dịch vụ disk/file cloud |
| Danh tính và RBAC | Thử được RBAC Kubernetes | Thử được RBAC Kubernetes | Còn có IAM/workload identity và chính sách cloud |
| Autoscaling | Học HPA nếu cài metrics; thêm node thật không tự động theo kiểu cloud | Học HPA với metrics addon; node scaling bị giới hạn local | Có thể học HPA cùng node autoscaling khi cấu hình phù hợp |
| Nguồn lực và chi phí | Tốn CPU/RAM/disk của máy chạy | Tốn CPU/RAM/disk của máy chạy | Có thể tính phí cluster, máy, đĩa, LB, IP, lưu lượng... |
| Giới hạn tiêu biểu | Networking và storage không giống cloud mặc định | Driver/addon và tài nguyên laptop ảnh hưởng trải nghiệm | Chi phí, thời gian provisioning và quyền truy cập tăng độ phức tạp |

**Điểm dễ nhầm:** `Service` có `type: LoadBalancer` là một yêu cầu tới cơ chế tích hợp hạ tầng. Trên kind hoặc minikube, không nên mặc định rằng địa chỉ IP bên ngoài sẽ được cấp như trên cloud. Trên cụm managed, việc cấp LB còn phụ thuộc controller, subnet, quota và quyền cấu hình.

## 3. Chọn môi trường theo năng lực muốn đạt được

| Bạn muốn học hoặc kiểm chứng | Nên bắt đầu từ đâu? | Vì sao? | Khi nào cần mở rộng? |
| --- | --- | --- | --- |
| Viết YAML, `kubectl apply`, Deployment/Service, rolling update, sửa lỗi Pod | **kind** hoặc **minikube** | Cùng Kubernetes API; dễ làm lại từ đầu | Chỉ cần cloud khi bài yêu cầu tích hợp nền tảng |
| Chạy nhiều node để xem scheduler, node affinity, taint/toleration | **kind nhiều node** | Tạo cấu trúc node dễ lặp lại | Chuyển cloud để quan sát loại máy, zone và autoscaler thực |
| Dùng addon, dashboard, ingress và metrics trong một lab cá nhân | **minikube** | Có CLI quản lý profile và addon phục vụ học | Dùng cloud để thấy ingress/LB/metrics của hệ vận hành thực |
| Học `PersistentVolumeClaim`, StorageClass, volume mount | **minikube** hoặc kind có provisioner thích hợp | Hiểu PVC/PV trước khi gắn với dịch vụ lưu trữ | Dùng managed cluster để kiểm tra CSI, disk attach, topology và durability |
| Học `Role`, `ClusterRole`, `RoleBinding`, `ServiceAccount` | **kind** hoặc **minikube** | RBAC là tính năng chung của Kubernetes | Dùng managed cluster để học IAM, workload identity và phân quyền cloud |
| HPA dựa trên CPU/metrics của Pod | **minikube** với metrics-server hoặc kind có metrics-server | Quan sát HPA mà chưa phải trả phí cloud | Dùng cloud để phân biệt HPA với mở rộng node |
| Node pool, node autoscaling, nhiều availability zone, LB/DNS cloud, chính sách bảo mật cloud | **Cụm được quản lý** | Các yếu tố này phụ thuộc hạ tầng thực | Nên dùng tài khoản/lab cô lập, ngân sách và quy trình cleanup |
| Chạy bài kiểm tra Kubernetes trong CI | **kind** | Dễ khởi tạo và xóa cụm theo từng lần chạy | Nếu cần test tích hợp cloud, tạo một môi trường cloud riêng |

Một lộ trình hợp lý cho người mới là **kind → minikube (khi cần addon tương tác) → cụm được quản lý (khi mục tiêu đòi hỏi cloud)**. Không bắt buộc học đủ cả ba trước khi làm Deployment hay Service; chọn ít công cụ nhất đáp ứng mục tiêu hiện tại.

## 4. Điều kiện chuẩn bị và nguyên tắc an toàn chung

Trước khi tạo cluster:

1. Cài `kubectl` tương thích với phiên bản API server của cluster. Với môi trường local, cần thêm kind và container runtime tương thích, hoặc minikube và driver đã chọn. Kiểm tra Docker/Podman hoặc trình ảo hóa thực sự hoạt động.
2. Dành đủ CPU, RAM và dung lượng đĩa cho node, image, workload; lab nhiều node cần nhiều tài nguyên hơn lab một node.
3. Nếu dùng cloud, cần tài khoản, quyền tạo cluster/node/network, hạn mức và ngân sách thử nghiệm; chuẩn bị cách thu hồi tài nguyên sau lab.
4. Liệt kê các context trước mọi thao tác ghi để tránh dùng nhầm cluster, đặc biệt khi `kubeconfig` chứa cả context production:

   ```bash
   kubectl config get-contexts
   kubectl config current-context
   ```

5. Trong bài thực hành, các lệnh tác động cluster sẽ chỉ rõ `--context`. Thay tên context bằng giá trị **vừa xác minh** trên máy của bạn. Không đưa kubeconfig, token, khóa cloud hoặc Secret thực lên kho mã nguồn.

> `kubectl config use-context` thay đổi context mặc định cho các lệnh sau. Khi có nhiều cluster, ưu tiên `kubectl --context TEN_CONTEXT ...` để thể hiện rõ đích thao tác.

## 5. Lab A — kind: cụm nhiều node để học workload và scheduling

### Khi nào dùng?

Chọn kind khi muốn dựng lại môi trường có thể dự đoán, thử YAML trong CI, hoặc nhìn cách Kubernetes đặt Pod lên những node khác nhau mà không cần máy ảo riêng cho mỗi node. Node kind thực chất là container mô phỏng một node Kubernetes; vì vậy quan sát được scheduler và controller nhưng không suy ra được đặc tính hiệu năng/khả dụng của các máy chủ production.

### Tạo cụm

Tạo file `kind-cluster.yaml` cho **bài lab của riêng bạn**:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Sau khi container runtime và kind chạy được:

```bash
kind create cluster --name k8s-lab --config kind-cluster.yaml
kind get clusters
kubectl config get-contexts
kubectl --context kind-k8s-lab get nodes -o wide
kubectl --context kind-k8s-lab get pods -A
```

Kết quả mong đợi là context `kind-k8s-lab`, ba node (một control-plane và hai worker) chuyển sang `Ready` sau khi hệ thống khởi động xong, và các Pod hệ thống xuất hiện ở namespace như `kube-system`. Nếu thiếu RAM/CPU, tạo cụm ít node hơn rồi tăng số node khi máy đủ khả năng.

### Quan sát điều phối

Sau khi triển khai manifest ở mục 8, chạy:

```bash
kubectl --context kind-k8s-lab -n k8s-lab get pods -o wide
kubectl --context kind-k8s-lab describe nodes
kubectl --context kind-k8s-lab -n k8s-lab describe deployment web
```

Hãy trả lời: Pod nào đang ở node nào? Scheduler dựa vào các điều kiện gì để nhận hoặc từ chối node? Thử tăng số replica trong manifest từ `2` thành `3`, áp dụng lại và xem phân bố Pod. **Không mặc định rằng ba replica sẽ nằm trên ba node khác nhau**: scheduler còn xét tài nguyên, affinity, taint và các ràng buộc khác; nếu muốn phân tán bắt buộc cần khai báo chính sách scheduling phù hợp.

Kết thúc lab kind:

```bash
kind delete cluster --name k8s-lab
```

Lệnh này xóa cụm kind có đúng tên đã chỉ định; xác minh trước nếu trên máy có nhiều lab.

## 6. Lab B — minikube: khám phá addon và vận hành cluster trên laptop

### Khi nào dùng?

Chọn minikube khi muốn khởi chạy cluster cục bộ qua một CLI, tương tác với addon như `metrics-server` hoặc ingress, và quan sát networking/truy cập Service từ máy cá nhân. minikube có nhiều driver; hành vi về IP, network và hỗ trợ đa node có thể khác nhau giữa hệ điều hành và driver.

Ví dụ dùng Docker driver, với giả định Docker đã hoạt động và tài nguyên máy đủ cho hai node:

```bash
minikube start --profile k8s-lab --driver=docker --nodes=2
minikube -p k8s-lab status
kubectl config get-contexts
kubectl --context k8s-lab get nodes -o wide
```

Nếu driver hoặc cấu hình máy không hỗ trợ nhiều node ổn định, giảm xuống `--nodes=1` để học workload và Service trước. Context thường cùng tên profile (`k8s-lab`), nhưng **phải kiểm tra output thực tế** thay vì giả định.

Để thực hành đọc metrics:

```bash
minikube -p k8s-lab addons enable metrics-server
kubectl --context k8s-lab -n kube-system get deployment metrics-server
kubectl --context k8s-lab top nodes
```

`kubectl top` có thể chưa hiển thị số liệu ngay sau khi bật addon vì metrics-server cần thời gian thu thập mẫu. Metrics-server là một điều kiện thường dùng khi thực hành HPA dựa trên tài nguyên, nhưng **bật metrics-server không tự khiến Deployment scale**: bạn còn cần cấu hình tài nguyên và đối tượng `HorizontalPodAutoscaler`, đồng thời tạo tải phù hợp.

Để truy cập workload `ClusterIP` ở mục 8, hãy dùng `kubectl port-forward` như trên mọi môi trường. Nếu muốn thử tiện ích truy cập Service của minikube, trước hết đổi `type: ClusterIP` trong `web-demo.yaml` thành `type: NodePort` và áp dụng lại manifest lên đúng context; sau đó chạy:

```bash
minikube -p k8s-lab service web --namespace k8s-lab --url
```

Địa chỉ URL, thời gian sống của tiến trình chuyển tiếp và hành vi mở mạng phụ thuộc driver/hệ điều hành. Lệnh `minikube service` không thay cho bước cấu hình kiểu Service phù hợp. Không coi URL local là địa chỉ public có thể truy cập từ Internet.

Kết thúc lab minikube:

```bash
minikube delete --profile k8s-lab
```

## 7. Lab C — cụm được quản lý: học điều phối gắn với hạ tầng cloud

### Khi nào dùng?

Chuyển sang cụm được quản lý nếu bài học thật sự cần quan sát **node pool, vùng khả dụng, cấp LoadBalancer cloud, CSI storage, RBAC kết hợp IAM, quyền workload hoặc autoscaling node**. API Kubernetes vẫn quen thuộc, nhưng cluster phụ thuộc tài khoản, mạng, driver và chính sách của nhà cung cấp.

Một quy trình lab có kiểm soát:

1. Tạo môi trường thử nghiệm cô lập trong tài khoản/project/subscription phù hợp. Chọn region, VPC/VNet, subnet, quyền truy cập và cấu hình node pool theo hướng dẫn **đúng nhà cung cấp và phiên bản hiện hành**.
2. Dùng node pool nhỏ, giới hạn quyền theo nguyên tắc tối thiểu, cấu hình nhãn (labels) và giới hạn chi phí/quota nếu tài khoản hỗ trợ. Không mặc định control plane, IP công cộng, LB hay disk sẽ miễn phí.
3. Nhận cấu hình truy cập cluster bằng cơ chế chính thức của nền tảng, kiểm tra context và quyền trước khi deploy:

   ```bash
   kubectl config get-contexts
   kubectl --context <managed-context> cluster-info
   kubectl --context <managed-context> get nodes -o wide
   kubectl --context <managed-context> auth can-i create deployments -n default
   ```

4. Áp dụng manifest tại mục 8 vào namespace riêng trên **cluster lab**. Kiểm tra `Service` loại `ClusterIP` trước; chỉ tạo `LoadBalancer`/Ingress, PVC hay HPA khi đó chính là mục tiêu bài học.
5. Ghi lại kết quả: node thuộc pool/zone nào, ai có quyền truy cập, hạ tầng nào được tạo khi yêu cầu LB hoặc PVC, autoscaling nào mở rộng Pod và autoscaling nào bổ sung node.
6. Xóa workload và các tài nguyên cloud phát sinh; sau đó xóa cluster theo quy trình của nhà cung cấp/IaC. Kiểm tra tiếp disk, LB, IP, NAT, logging và tài nguyên mạng còn tồn tại để tránh phát sinh phí.

Tên lệnh tạo cluster, tham số và mô hình thanh toán khác nhau giữa EKS, AKS và GKE, thậm chí giữa chế độ cluster/node pool của cùng một nhà cung cấp. Vì vậy **không dùng một lệnh dựng cloud giả định chung cho cả ba**; thực hành provisioning phải theo tài liệu của nền tảng được chọn.

## 8. Thực hành chung: một manifest, nhiều môi trường

Điểm quan trọng là có thể áp dụng **cùng một khai báo Deployment và Service** lên cluster Kubernetes bất kỳ khi API, quyền và tài nguyên đáp ứng yêu cầu. Ví dụ lưu nội dung dưới đây thành `web-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: k8s-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: k8s-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: k8s-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

Ở ví dụ dưới đây, `kind-k8s-lab` là context kind vừa tạo. Với minikube, thay bằng context đã xác minh (thường là `k8s-lab`); với managed cluster, thay bằng context của **môi trường thử nghiệm đã được phép sử dụng**.

```bash
kubectl --context kind-k8s-lab apply -f web-demo.yaml
kubectl --context kind-k8s-lab -n k8s-lab rollout status deployment/web
kubectl --context kind-k8s-lab -n k8s-lab get deployments,pods,services -o wide
kubectl --context kind-k8s-lab -n k8s-lab describe deployment web
kubectl --context kind-k8s-lab -n k8s-lab logs deployment/web --tail=20
kubectl --context kind-k8s-lab -n k8s-lab port-forward service/web 8080:80
```

Khi lệnh `port-forward` đang chạy, truy cập `http://localhost:8080` từ chính máy thực hành; dùng `Ctrl+C` để kết thúc. `ClusterIP` dành cho giao tiếp nội bộ cluster, còn `port-forward` chỉ tạo đường truy cập tạm để kiểm tra. Nó không tương đương một ingress hoặc public load balancer phục vụ production.

Để thấy controller duy trì trạng thái mong muốn, mở một terminal khác và quan sát:

```bash
kubectl --context kind-k8s-lab -n k8s-lab get pods -w
```

Trong lab riêng, xóa **một** Pod `web` đã chọn:

```bash
kubectl --context kind-k8s-lab -n k8s-lab delete pod <ten-pod-web>
```

Deployment/ReplicaSet sẽ tạo Pod thay thế để tiếp tục đáp ứng `replicas: 2`. Khi thử cập nhật, sửa `replicas` hoặc image trong `web-demo.yaml` rồi `kubectl apply` lại, sau đó kiểm tra `rollout status`, `get replicasets` và `describe deployment`. Với triển khai thực tế, nên cố định image theo phiên bản/digest đã kiểm chứng thay vì dựa vào tag có thể thay đổi như `stable-alpine`.

Dọn workload và namespace sau khi quan sát xong, trên **đúng context lab**:

```bash
kubectl --context kind-k8s-lab delete -f web-demo.yaml
```

Chỉ xóa cluster bằng lệnh ở mục 5 hoặc 6 khi không còn bài lab nào cần dùng nó. Với cloud, xóa manifest **không đảm bảo** mọi tài nguyên cloud ngoài Kubernetes đã được thu hồi.

## 9. Lỗi thường gặp và cách xác định nguyên nhân

| Hiện tượng | Kiểm tra trước | Hướng xử lý theo nguyên nhân |
| --- | --- | --- |
| `kubectl` báo không kết nối được API server | `kubectl config get-contexts`, `cluster-info`, trạng thái driver/cluster | Chọn đúng context, xác nhận cluster chạy; kiểm tra mạng/VPN/quyền cloud |
| Node `NotReady`, Pod `Pending` | `get nodes`, `describe node`, `describe pod`, events | Kiểm tra CPU/RAM, taint, requests, image, CNI và khả năng cấp node |
| Pod `ImagePullBackOff` | `describe pod` và Events | Kiểm tra tên/tag image, mạng đến registry, image pull secret nếu cần |
| `Service` không truy cập được | `get svc`, `get endpointslices`, nhãn của Pod, trạng thái Pod | Phân biệt `ClusterIP`, `NodePort`, `LoadBalancer`, `port-forward`; kiểm tra selector và target port |
| `kubectl top` báo thiếu metrics | `get deployment -n kube-system`, trạng thái metrics-server | Cài/bật metrics-server phù hợp và chờ dữ liệu; kiểm tra quyền đọc metrics |
| HPA không tăng Pod hoặc Pod tăng nhưng vẫn `Pending` | `describe hpa`, `top pods`, `describe pod`, tài nguyên node | HPA cần metric/requests phù hợp; thêm Pod **không tự tạo node** nếu không có node autoscaler |
| Truy cập cloud bị `Forbidden` | `kubectl auth can-i ...`, thông tin principal/context | Phân biệt RBAC Kubernetes và IAM/quyền cloud; cấp đúng quyền cần thiết |
| Xóa cluster nhưng chi phí chưa về 0 | Danh sách LB, disk, IP, gateway, log và tài nguyên mạng | Kiểm kê và xóa tài nguyên còn lại theo hệ thống quản lý cloud |

Các lệnh quan sát hữu ích khi chưa biết nguyên nhân:

```bash
kubectl --context kind-k8s-lab -n k8s-lab get pods -o wide
kubectl --context kind-k8s-lab -n k8s-lab describe pods
kubectl --context kind-k8s-lab -n k8s-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context kind-k8s-lab -n k8s-lab logs deployment/web --tail=100
```

Khi thực hành trên minikube hay managed cluster, nhớ thay context. Đọc **Events và trạng thái** trước khi tăng tài nguyên hoặc xóa Pod hàng loạt; một Pod `Pending` vì PVC chưa bind cần cách xử lý khác Pod `Pending` vì thiếu CPU.

## 10. Bài tập quyết định môi trường

Hãy chọn môi trường và giải thích bằng **mục tiêu, năng lực cần quan sát và giới hạn**:

1. Một nhóm muốn mỗi lần chạy CI khởi tạo cluster mới, áp dụng manifest và xóa toàn bộ sau kiểm thử. **Đề xuất:** kind; có thể định nghĩa cluster bằng file cấu hình và hủy sau job.
2. Bạn muốn thử addon metrics-server, xem `kubectl top` và truy cập ứng dụng thử từ laptop. **Đề xuất:** minikube; kind cũng làm được nếu tự cài và cấu hình thành phần tương ứng.
3. Bạn cần kiểm tra IAM của workload, LB cloud, CSI disk theo vùng và node autoscaling. **Đề xuất:** cụm được quản lý; môi trường local không thể đại diện đầy đủ cho các tích hợp này.
4. Bạn muốn chứng minh scheduler có thể đặt Pod trên nhiều node và thử taint/toleration. **Đề xuất:** kind nhiều node; chưa cần chi phí cloud.

**Bài thực hành đạt yêu cầu** khi bạn có thể: (a) nói rõ vì sao chọn cluster đó; (b) xác minh đúng context và node `Ready`; (c) áp dụng `web-demo.yaml` và truy cập được ứng dụng; (d) quan sát controller tạo lại Pod hoặc triển khai thay đổi replica; (e) nêu một điểm khác biệt về networking, storage, RBAC hoặc autoscaling; và (f) thu hồi workload/cluster/tài nguyên cloud trong phạm vi lab.

### Ghi nhớ

- **kind** phù hợp cho lab ngắn, nhiều node và quy trình tự động hóa có thể tái tạo.
- **minikube** thuận tiện cho thực hành tương tác trên máy cá nhân và addon cục bộ.
- **Cụm được quản lý** phù hợp khi mục tiêu phụ thuộc tích hợp cloud, bảo mật danh tính, mở rộng node hoặc vận hành gần production.
- Dù môi trường nào, thói quen cốt lõi vẫn là **xác minh context → khai báo trạng thái mong muốn → quan sát/khắc phục → dọn dẹp có kiểm soát**.
