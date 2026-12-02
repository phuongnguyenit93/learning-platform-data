# Vẽ mô hình cụm và luồng từ khai báo đến workload chạy trên nút

Bài thực hành này giúp người học mô tả một cụm Kubernetes ở mức kiến trúc và lần theo đường đi của một workload từ file khai báo đến khi container chạy trên một node. Sau khi hoàn thành, bạn có thể giải thích thành phần nào tiếp nhận yêu cầu, thành phần nào duy trì số lượng Pod mong muốn, thành phần nào chọn node và thành phần nào thực sự tạo container.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, cụm được nhìn như một hệ thống điều phối liên tục so sánh trạng thái thực tế với trạng thái mong muốn. Người vận hành khai báo workload; các thành phần điều khiển phối hợp để đưa cụm về trạng thái đó, đồng thời cập nhật trạng thái để người dùng quan sát và xử lý sự cố.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Vẽ được mô hình gồm control plane, các worker node và những thành phần chính bên trong mỗi vùng.
- Phân biệt vai trò của API server, etcd, controller manager, scheduler, kubelet và container runtime.
- Trình bày được luồng từ `kubectl apply` qua các controller, scheduler đến kubelet và runtime.
- Dùng `kubectl` để quan sát Deployment, ReplicaSet, Pod, node được gán và trạng thái container.
- Giải thích được vì sao một Pod có thể ở trạng thái `Pending`, `ContainerCreating`, `Running` hoặc `ImagePullBackOff`.

## 2. Chuẩn bị môi trường

Bạn cần một cụm Kubernetes có quyền tạo Namespace, Deployment và Service; `kubectl` đã được cấu hình để truy cập cụm. Có thể dùng cụm học tập cục bộ hoặc cụm thử nghiệm do đơn vị đào tạo cung cấp. Không chạy bài thực hành trên cụm sản xuất.

Kiểm tra kết nối và tài nguyên node:

```bash
kubectl cluster-info
kubectl get nodes -o wide
```

Ghi lại số node, tên node, trạng thái `Ready` và phiên bản Kubernetes hiển thị. Nếu lệnh không kết nối được, kiểm tra context hiện tại bằng `kubectl config current-context` và xác nhận quyền truy cập trước khi tiếp tục.

## 3. Phần A — Vẽ mô hình tổng thể của cụm

Một cụm Kubernetes thường có control plane và một hoặc nhiều worker node. Control plane tiếp nhận và điều phối trạng thái của tài nguyên. Worker node cung cấp môi trường để Pod chạy. Trong một số cụm nhỏ, control plane và workload có thể cùng nằm trên một máy; mô hình logic vẫn phân biệt hai vai trò này.

```mermaid
flowchart TB
    User[Người vận hành / kubectl]
    subgraph CP[Control plane]
        API[kube-apiserver]
        API <--> ETCD[(etcd - trạng thái cụm)]
        CM[kube-controller-manager]
        SCH[kube-scheduler]
        API <--> CM
        API <--> SCH
    end
    subgraph W1[Worker node A]
        K1[kubelet]
        CR1[Container runtime]
        P1[Pod / container]
        NET1[CNI - mạng Pod]
        VOL1[CSI - volume nếu cần]
        K1 --> CR1 --> P1
        CR1 --> NET1
        K1 --> VOL1
    end
    subgraph W2[Worker node B]
        K2[kubelet]
        CR2[Container runtime]
        P2[Pod / container]
        NET2[CNI - mạng Pod]
        K2 --> CR2 --> P2
        K2 --> NET2
    end
    User --> API
    API <--> K1
    API <--> K2
```

Khi hoàn thiện sơ đồ của bạn, hãy thêm mũi tên thể hiện chiều trao đổi chính và ghi chú những thành phần có thể được triển khai theo cách khác nhau tùy bản phân phối Kubernetes. Không phải mọi cụm đều có cùng số lượng máy control plane hoặc cùng loại plugin mạng và lưu trữ.

### 3.1. Vai trò của các thành phần

| Thành phần | Vai trò trong luồng điều phối | Điều cần nhớ |
|---|---|---|
| `kubectl` | Gửi yêu cầu khai báo tới API server | Là công cụ phía người dùng, không trực tiếp tạo container trên node |
| `kube-apiserver` | Cung cấp Kubernetes API; xác thực, phân quyền, áp dụng admission và xử lý yêu cầu tài nguyên | Là điểm giao tiếp trung tâm của control plane |
| `etcd` | Lưu trữ dữ liệu trạng thái của cụm | Các thành phần truy cập trạng thái thông qua API server theo mô hình Kubernetes thông thường |
| `kube-controller-manager` | Chạy các controller để so sánh trạng thái thực tế với trạng thái mong muốn và tạo hành động điều chỉnh | Controller liên tục reconcile; không phải một bước chạy một lần |
| `kube-scheduler` | Chọn node phù hợp cho Pod chưa được gán node | Scheduler quyết định Pod đặt ở đâu; không trực tiếp khởi động container |
| `kubelet` | Đại diện node, theo dõi Pod được gán cho node và yêu cầu runtime thực hiện trạng thái mong muốn | Là thành phần chính trên node phối hợp vòng đời Pod |
| Container runtime | Tải image khi cần, tạo môi trường thực thi và chạy container thông qua CRI | Ví dụ thường gặp là containerd hoặc CRI-O |
| CNI plugin | Cấu hình kết nối mạng cho Pod theo triển khai của cụm | Là phần tích hợp mạng, không phải scheduler |
| CSI driver | Cung cấp và gắn volume khi workload yêu cầu lưu trữ | Chỉ tham gia khi Pod cần volume do CSI quản lý |

Một Deployment không được scheduler đặt trực tiếp lên node. Deployment controller quản lý ReplicaSet; ReplicaSet controller bảo đảm số Pod phù hợp với số replica khai báo. Scheduler sau đó chọn node cho từng Pod chưa được gán. Kubelet trên node được chọn mới phối hợp runtime để khởi tạo Pod.

### 3.2. Vòng điều khiển trạng thái mong muốn

Kubernetes vận hành theo mô hình khai báo. Người dùng mô tả kết quả cần có, ví dụ một Deployment duy trì ba bản sao. Các controller quan sát tài nguyên qua API server và liên tục đối chiếu trạng thái thực tế. Nếu chỉ còn hai Pod do một Pod bị xóa, controller sẽ tạo Pod thay thế để tiến gần lại trạng thái mong muốn.

Vòng lặp này có thể tóm tắt như sau:

```mermaid
flowchart LR
    D[Trạng thái mong muốn] --> C[Controller quan sát API]
    A[Trạng thái thực tế] --> C
    C -->|Phát hiện sai lệch| R[Thực hiện điều chỉnh]
    R --> A
    A -->|Cập nhật trạng thái| C
```

Controller không cần được người dùng gọi lại mỗi khi có sai lệch. Nó tiếp tục quan sát và điều chỉnh khi có thay đổi. Vì vậy, xóa một Pod do Deployment quản lý thường khiến Pod khác được tạo ra để duy trì số replica.

## 4. Phần B — Lần theo luồng từ khai báo đến Pod chạy

Sử dụng Deployment làm ví dụ. File YAML mô tả ba replica của một web server. Khi chạy `kubectl apply`, client gửi yêu cầu tới API server. API server xác thực người gọi, kiểm tra quyền, xử lý admission và xác nhận đối tượng hợp lệ trước khi lưu trạng thái mong muốn vào etcd.

```mermaid
sequenceDiagram
    actor User as Người vận hành
    participant K as kubectl
    participant API as kube-apiserver
    participant DB as etcd
    participant DC as Deployment controller
    participant RC as ReplicaSet controller
    participant S as kube-scheduler
    participant KL as kubelet trên node
    participant CR as Container runtime
    participant CNI as CNI plugin
    participant CSI as CSI driver nếu cần
    User->>K: kubectl apply -f web-demo.yaml
    K->>API: Gửi yêu cầu tạo/cập nhật Deployment
    API->>API: Xác thực, phân quyền, admission, validation
    API->>DB: Lưu đối tượng Deployment
    DB-->>API: Xác nhận lưu
    API-->>K: Trả kết quả yêu cầu
    DC->>API: Quan sát Deployment
    DC->>API: Tạo hoặc cập nhật ReplicaSet
    RC->>API: Tạo Pod theo số replica
    S->>API: Quan sát Pod chưa được gán node
    S->>API: Ghi node được chọn (bind Pod)
    KL->>API: Quan sát Pod được gán cho node
    KL->>CSI: Chuẩn bị volume nếu Pod yêu cầu
    KL->>CR: Yêu cầu tạo Pod/container qua CRI
    CR->>CNI: Cấu hình mạng cho Pod sandbox
    CNI-->>CR: Hoàn tất cấu hình mạng
    CR->>CR: Chuẩn bị image và khởi chạy container
    KL->>API: Cập nhật trạng thái Pod và container
```

Các bước trên diễn ra bất đồng bộ. `kubectl apply` có thể trả về ngay sau khi API server chấp nhận và lưu đối tượng, trong khi Pod vẫn đang chờ scheduler hoặc đang được khởi tạo. Vì vậy, thông báo `deployment.apps/... configured` không có nghĩa là ứng dụng đã sẵn sàng phục vụ.

Khi cần thiết, kubelet chuẩn bị volume thông qua volume plugin hoặc CSI driver. Trong lúc tạo Pod sandbox, container runtime gọi CNI plugin để cấu hình mạng cho Pod. Sau khi container khởi động, kubelet tiếp tục theo dõi probe và cập nhật trạng thái. Pod chỉ được xem là sẵn sàng nhận traffic khi điều kiện readiness phù hợp đã đạt.

## 5. Phần C — Triển khai một workload và quan sát node

Tạo file `web-demo.yaml` với nội dung sau. Ví dụ gồm Namespace, Deployment và Service. Deployment yêu cầu ba replica; Service chọn Pod dựa trên nhãn `app: web-demo`.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orchestration-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: orchestration-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
  namespace: orchestration-lab
spec:
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Áp dụng khai báo:

```bash
kubectl apply -f web-demo.yaml
```

Lệnh này gửi các đối tượng trong file tới API server. Quan sát tài nguyên do các controller tạo ra:

```bash
kubectl get deployment,replicaset,pods -n orchestration-lab
kubectl get pods -n orchestration-lab -o wide
```

Ở kết quả `-o wide`, tìm cột `NODE`. Đây là node mà scheduler đã gán cho Pod. Ghi lại tên Pod, node, trạng thái và số container sẵn sàng. Có thể theo dõi quá trình thay đổi bằng:

```bash
kubectl get pods -n orchestration-lab -o wide --watch
```

Mở terminal khác để xem chi tiết một Pod:

```bash
kubectl describe pod <pod-name> -n orchestration-lab
```

Thay `<pod-name>` bằng tên thật lấy từ `kubectl get pods`. Trong phần Events, tìm các sự kiện như `Scheduled`, `Pulling`, `Pulled`, `Created`, `Started` hoặc thông báo lỗi. Tên và thứ tự sự kiện có thể khác tùy runtime và phiên bản cụm.

### 5.1. Quan sát Service tìm Pod đích

Service cung cấp địa chỉ truy cập ổn định cho nhóm Pod phù hợp với selector. EndpointSlice phản ánh các endpoint mà Service có thể sử dụng. Kiểm tra:

```bash
kubectl get service -n orchestration-lab
kubectl get endpointslices -n orchestration-lab -l kubernetes.io/service-name=web-demo
```

Nếu Pod đã chạy nhưng chưa Ready, endpoint tương ứng có thể chưa được đưa vào danh sách endpoint sẵn sàng. Điều này giúp phân biệt việc container chạy với việc ứng dụng đã đủ điều kiện nhận traffic.

Có thể thử truy cập Service từ máy có `kubectl` bằng port-forward:

```bash
kubectl port-forward service/web-demo 8080:80 -n orchestration-lab
```

Giữ lệnh trên chạy, sau đó mở `http://127.0.0.1:8080` trong trình duyệt hoặc dùng `curl http://127.0.0.1:8080` ở terminal khác. Port-forward phục vụ mục đích kiểm tra; nó không thay thế cấu hình Ingress hoặc cơ chế công bố dịch vụ cho người dùng thật.

## 6. Phần D — Quan sát cơ chế tự phục hồi

Deployment duy trì số replica thông qua ReplicaSet. Chọn một Pod trong namespace thử nghiệm rồi xóa Pod đó:

```bash
kubectl get pods -n orchestration-lab
kubectl delete pod <pod-name> -n orchestration-lab
kubectl get pods -n orchestration-lab -o wide --watch
```

Quan sát số Pod và tên Pod mới. Pod bị xóa không được khởi động lại nguyên trạng; ReplicaSet nhận thấy số Pod thấp hơn số mong muốn và yêu cầu tạo Pod thay thế. Scheduler có thể gán Pod mới lên cùng node hoặc node khác tùy tài nguyên và chính sách scheduling.

Thay đổi số replica để thấy controller điều chỉnh số Pod:

```bash
kubectl scale deployment/web-demo --replicas=4 -n orchestration-lab
kubectl get pods -n orchestration-lab -o wide
```

Giải thích vì sao số Pod thay đổi mà bạn không cần tạo từng Pod bằng tay. Sau đó đưa số replica về ba để giữ môi trường gọn:

```bash
kubectl scale deployment/web-demo --replicas=3 -n orchestration-lab
```

## 7. Phần E — Đọc trạng thái và tìm điểm nghẽn

Khi workload không đạt trạng thái mong muốn, hãy xác định nó đang dừng ở giai đoạn nào. Dùng các lệnh sau:

```bash
kubectl get pods -n orchestration-lab -o wide
kubectl describe deployment web-demo -n orchestration-lab
kubectl get events -n orchestration-lab --sort-by=.metadata.creationTimestamp
kubectl describe pod <pod-name> -n orchestration-lab
kubectl logs <pod-name> -n orchestration-lab
```

| Hiện tượng | Giai đoạn cần kiểm tra | Hướng tìm nguyên nhân |
|---|---|---|
| `Pending` và chưa có node | Scheduling | Kiểm tra requests, tài nguyên node, taint/toleration, nodeSelector hoặc affinity; xem Events |
| `Pending` dù đã có node | Chuẩn bị Pod | Kiểm tra volume, PVC, quyền gắn volume và tài nguyên phụ trợ |
| `ErrImagePull` hoặc `ImagePullBackOff` | Tải image | Kiểm tra tên/tag image, registry, imagePullSecret và kết nối mạng |
| `ContainerCreating` kéo dài | Khởi tạo Pod | Kiểm tra Events, CNI, CSI, volume và runtime trên node |
| `CrashLoopBackOff` | Tiến trình trong container | Xem log, lệnh khởi động, cấu hình, quyền file và probe |
| `Running` nhưng `0/1 Ready` | Kiểm tra readiness | Kiểm tra endpoint, port, path, thời gian khởi động và phụ thuộc ứng dụng |
| Service không có endpoint sẵn sàng | Chọn Pod cho Service | Đối chiếu selector với label Pod và trạng thái Ready |

`Running` chỉ cho biết Pod đang được gắn với node và có container đang chạy theo trạng thái được báo cáo. Nó không tự chứng minh ứng dụng hoạt động đúng về nghiệp vụ hoặc Service có thể chuyển traffic thành công.

## 8. Sản phẩm cần nộp

Hoàn thành bài thực hành bằng một hồ sơ ngắn gồm:

1. **Sơ đồ cụm:** có control plane, etcd, ít nhất hai worker node trong mô hình, kubelet, runtime và vị trí của Pod. Nếu môi trường thực tế chỉ có một worker node, ghi rõ đây là mô hình minh họa.
2. **Sơ đồ luồng:** thể hiện `kubectl` → API server → etcd → controller → ReplicaSet/Pod → scheduler → kubelet → runtime. Đánh dấu CNI và CSI ở bước chuẩn bị Pod khi cần.
3. **Bằng chứng triển khai:** kết quả `kubectl get nodes -o wide`, `kubectl get deployment,replicaset,pods -o wide -n orchestration-lab` và Events của ít nhất một Pod.
4. **Bằng chứng tự phục hồi:** ghi số replica trước và sau khi xóa một Pod, kèm giải thích controller đã tạo Pod thay thế.
5. **Nhận xét:** chỉ ra khác biệt giữa đối tượng được API server chấp nhận, Pod đã được scheduler gán node, container đang chạy và Pod đã Ready.

Không đưa token, kubeconfig, chứng thư hoặc thông tin xác thực vào hồ sơ nộp. Có thể che địa chỉ nội bộ và tên tài nguyên nhạy cảm theo quy định của môi trường học tập.

## 9. Câu hỏi tự kiểm tra

1. Vì sao `kubectl apply` trả về thành công nhưng Pod vẫn có thể ở trạng thái `Pending`?
2. Deployment controller và ReplicaSet controller có trách nhiệm gì khác nhau?
3. Thành phần nào quyết định Pod sẽ chạy trên node nào? Thành phần nào yêu cầu runtime tạo container?
4. Nếu xóa một Pod do Deployment quản lý, vì sao số replica thường được khôi phục?
5. Cần kiểm tra những thông tin nào khi Pod `Running` nhưng chưa `Ready`?
6. Service dùng selector và EndpointSlice như thế nào để hướng traffic tới Pod phù hợp?

Khi trả lời, hãy chỉ vào đúng thành phần trên sơ đồ và liên hệ với bằng chứng thu được từ `kubectl`, thay vì chỉ học thuộc tên các thành phần.

## 10. Dọn dẹp môi trường thực hành

Sau khi lưu sơ đồ và bằng chứng, xóa các tài nguyên của bài thực hành:

```bash
kubectl delete namespace orchestration-lab
```

Lệnh này xóa Deployment, Pod, Service và các tài nguyên namespaced trong `orchestration-lab`. Chỉ thực hiện trên namespace do bài thực hành tạo ra.
