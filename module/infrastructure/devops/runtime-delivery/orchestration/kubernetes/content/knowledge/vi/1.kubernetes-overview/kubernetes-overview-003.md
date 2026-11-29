# Mối quan hệ giữa container image, container, Pod, node và cluster

> **Bối cảnh:** Đây là bài nền tảng của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** về điều phối workload trên Kubernetes. Hiểu đúng năm khái niệm này giúp bạn đọc manifest, theo dõi quá trình triển khai, cập nhật, giám sát và tìm nguyên nhân sự cố trước khi đi sâu vào Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **container image** (gói phần mềm), **container** (lần chạy), **Pod** (đơn vị triển khai), **node** (máy thực thi) và **cluster** (hệ thống điều phối).
- Giải thích quan hệ **một–nhiều** giữa image, container, Pod và node; biết thành phần nào được Kubernetes lên lịch.
- Mô tả đường đi từ khai báo workload đến lúc container chạy và ứng dụng nhận lưu lượng.
- Đọc một manifest Deployment/Service, dùng `kubectl` kiểm tra Pod nằm trên node nào và xử lý lỗi ở đúng lớp.
- Nhận ra hệ quả của Pod bị thay thế, node gặp sự cố, image thay đổi hoặc ứng dụng cần lưu dữ liệu lâu dài.

## 1. Bức tranh tổng thể

Hãy hình dung bạn có một ứng dụng web. Bạn đóng gói ứng dụng thành **container image**, chạy image thành **container**, đặt container trong **Pod**, Kubernetes xếp Pod lên một **node** có đủ điều kiện, và nhiều node được quản lý trong một **cluster**.

~~~text
Container image
    │ dùng để tạo một hoặc nhiều lần chạy
    ▼
Container (tiến trình ứng dụng đang chạy)
    │ là thành phần của
    ▼
Pod (đơn vị Kubernetes triển khai và lên lịch)
    │ được gán cho đúng một node tại một thời điểm
    ▼
Node (máy vật lý hoặc máy ảo chạy Pod)
    │ thuộc về
    ▼
Cluster (control plane + các node cùng được quản lý)
~~~

Đây là chuỗi **quan hệ**, không phải năm lớp bao bọc có kích thước bằng nhau: image là **hiện vật phần mềm** có thể nằm trong registry ngoài cluster; container là **lần thực thi**; Pod là **đối tượng API của Kubernetes**; node là **tài nguyên tính toán**; cluster là **phạm vi điều phối**. Trong thực tế, một image có thể tạo hàng trăm container, một Pod có thể chứa nhiều container, một node chứa nhiều Pod và cluster có nhiều node.

Ví dụ, khi chạy ứng dụng với ba bản sao (replica), ta có thể có **một phiên bản image → ba container ứng dụng → ba Pod → phân bố trên một hoặc nhiều node → cùng một cluster**. Kubernetes *có thể* đặt cả ba Pod trên một node nếu đủ tài nguyên và không có quy tắc phân tán; số replica không tự động đồng nghĩa với số node.

## 2. Năm khái niệm ở đúng cấp độ

| Thành phần | Bản chất | Ai tạo/quản lý chính? | Quan hệ với thành phần khác |
| --- | --- | --- | --- |
| **Container image** | Gói chỉ đọc gồm các lớp filesystem, mã ứng dụng, thư viện, metadata và cấu hình khởi chạy | Quy trình build/CI, registry; container runtime tải image | Một image có thể dùng cho nhiều container; image không tự chạy |
| **Container** | Một lần thực thi tiến trình được tạo từ image, với môi trường và giới hạn tài nguyên | Container runtime (thường là containerd hoặc CRI-O) theo yêu cầu của kubelet | Mỗi container trong Pod có image riêng; container chạy trên node |
| **Pod** | Đơn vị triển khai/lên lịch nhỏ nhất của Kubernetes, gom một hoặc nhiều container phối hợp | Kubernetes API và các controller; kubelet duy trì trên node | Các container trong cùng Pod cùng node, chia sẻ không gian mạng và có thể dùng chung volume |
| **Node** | Máy vật lý hoặc máy ảo có CPU, bộ nhớ, đĩa và hệ điều hành để chạy Pod | Hệ điều hành, kubelet, runtime; control plane giám sát | Một node chạy nhiều Pod tùy năng lực và chính sách |
| **Cluster** | Tập hợp control plane và các node được điều phối thống nhất | Kubernetes control plane và nền tảng hạ tầng | Quản lý trạng thái mong muốn, scheduling, networking và vòng đời workload |

**Điểm mấu chốt:** Kubernetes **lên lịch Pod lên node**, chứ không lên lịch từng container của Pod một cách độc lập. Bạn thường khai báo image trong phần mô tả container của Pod, nhưng khi nói "triển khai hai bản sao ứng dụng", đối tượng được tạo và phân bố là **hai Pod**, mỗi Pod có container theo cùng một mẫu.

## 3. Container image → container: từ bản đóng gói đến lần chạy

### 3.1. Image là gì?

Container image được tạo khi build ứng dụng, chẳng hạn từ `Dockerfile`. Image có thể chứa hệ điều hành tối giản, runtime, thư viện, tệp ứng dụng, lệnh khởi động và các lớp filesystem. Image thường được lưu tại **container registry** như Docker Hub, một registry riêng của doanh nghiệp hoặc registry của nhà cung cấp đám mây.

Một image thường được tham chiếu bằng:

~~~text
nginx:stable-alpine
│     └─ tag: nhãn phiên bản hoặc kênh phát hành
└─────── tên repository

registry.example.com/team/web@sha256:<digest-hex>
└───────────────────────┘ └────────────────┘
       repository          digest nội dung
~~~

- **Tag** như `stable-alpine` rất dễ đọc nhưng có thể được gán lại cho image khác theo thời gian.
- **Digest** `sha256:...` xác định nội dung image cụ thể; dùng digest trong môi trường cần tái lập và kiểm soát phiên bản chặt chẽ.
- Image **không phải** Pod và không có IP mạng hay trạng thái Running. Nó chỉ trở thành workload khi runtime tạo container từ image.

### 3.2. Container là gì?

Container là môi trường thực thi một hoặc nhiều tiến trình ứng dụng từ image. Container có tiến trình riêng, vùng filesystem có thể ghi trong thời gian chạy và cơ chế cô lập/tài nguyên do hệ điều hành cung cấp (ví dụ namespace và cgroup trên Linux).

Cùng một image có thể sinh ra nhiều container **độc lập về vòng đời**:

~~~text
Image web:v1
  ├── Container web (Pod web-1)
  ├── Container web (Pod web-2)
  └── Container web (Pod web-3)
~~~

Các container có thể dùng chung các lớp image đã được lưu đệm trên node, nhưng **không dùng chung tiến trình hay phần filesystem ghi tạm** của nhau. Thay đổi dữ liệu trong một container không tự truyền sang các container còn lại. Khi container bị tạo lại, phần ghi tạm trong filesystem của container thường mất; dữ liệu cần bền vững phải đặt vào volume thích hợp.

**Kubernetes không tự build ứng dụng thành image.** Thông thường CI build và đẩy image lên registry; khi Pod được khởi chạy, kubelet yêu cầu runtime lấy image (hoặc dùng bản đã có nếu phù hợp chính sách kéo image) rồi tạo container.

## 4. Container → Pod: vì sao Kubernetes cần Pod?

Nếu container là một lần chạy, **Pod là đơn vị Kubernetes theo dõi, cấp mạng và lên lịch**. Pod chứa một hoặc nhiều container có quan hệ chặt, cần được triển khai cùng nhau.

### 4.1. Một Pod thường có những gì?

Một Pod có các thành phần chính:

- **Container ứng dụng**: ví dụ container chạy nginx hoặc API.
- **Container hỗ trợ (nếu có)**: ví dụ sidecar thu thập log hoặc proxy, cùng hoạt động với ứng dụng.
- **Init container (nếu có)**: hoàn tất công việc khởi tạo trước khi các container ứng dụng khởi chạy; cách dùng sidecar kiểu init có quy tắc vòng đời riêng.
- **Pod network**: thường là một địa chỉ IP cho Pod; trong cluster dual-stack, Pod có thể có cả IPv4 và IPv6.
- **Volume (nếu khai báo)**: nơi các container trong Pod có thể cùng gắn kết để trao đổi dữ liệu hoặc lưu trữ.

Một Pod **có thể** chứa nhiều container nhưng không có nghĩa lúc nào cũng nên gộp nhiều dịch vụ vào một Pod. Các thành phần trong cùng Pod phải có lý do để **chia sẻ vòng đời, vị trí và tài nguyên mạng**. Hai dịch vụ cần triển khai hay mở rộng độc lập thường nên ở **hai Pod riêng**.

### 4.2. Những gì container trong một Pod chia sẻ?

Giả sử Pod có container `api` lắng nghe cổng 8080 và container `proxy` lắng nghe cổng 15000:

~~~text
Pod orders-abc (Pod IP: 10.244.1.42)
├── Container api   (port 8080)
├── Container proxy (port 15000)
└── Volume shared-data (chỉ container nào mount mới truy cập được)
~~~

Container `proxy` có thể gọi `http://localhost:8080` để đến `api` vì các container trong một Pod dùng chung **network namespace**. Hệ quả là chúng cũng chia sẻ tập cổng TCP/UDP của Pod: hai container không thể cùng bind một địa chỉ/cổng theo cách xung đột.

Các container trong Pod có thể dùng chung **volume nếu cùng khai báo mount volume đó**. Tuy nhiên, chúng **không mặc nhiên dùng chung** filesystem gốc, toàn bộ tiến trình, hay bộ nhớ ứng dụng; việc chia sẻ process namespace là cấu hình riêng. Mỗi container vẫn có image, lệnh chạy, resource limits, health check và trạng thái riêng.

### 4.3. Vòng đời Pod khác vòng đời container

Pod được lập lịch lên node và có UID riêng. Trong một Pod đang tồn tại, kubelet có thể **khởi động lại container** khi nó thoát tùy `restartPolicy`; điều này không nhất thiết tạo Pod mới. Trái lại, nếu Pod bị xóa hoặc được controller thay thế, Kubernetes tạo **Pod mới với UID mới**, có thể có tên/IP khác và được xếp lên node khác.

Các trạng thái thường gặp cần phân biệt:

| Quan sát | Ý nghĩa thực tế |
| --- | --- |
| Pod phase `Pending` | Pod chưa thể hoàn tất quá trình chuẩn bị/chạy; có thể đang chờ scheduler, kéo image hoặc khởi tạo |
| Pod phase `Running` | Pod đã gắn node, các container đã được tạo và ít nhất một container đang chạy hoặc đang khởi động/khởi động lại; **chưa chắc Ready** |
| Điều kiện `Ready=True` | Pod đáp ứng điều kiện sẵn sàng nhận lưu lượng theo cấu hình và readiness của container |
| `CrashLoopBackOff` | Trạng thái chờ thử lại của một container bị thoát liên tiếp; **không phải** một Pod phase |
| `ImagePullBackOff` | Container chưa được tạo thành công vì việc lấy image gặp lỗi và runtime đang chờ thử lại |

**Đừng đánh đồng "Pod Running" với "ứng dụng phục vụ bình thường".** Khi có readiness probe, Kubernetes chỉ coi Pod sẵn sàng sau khi kiểm tra đạt; Service thông thường chọn những endpoint sẵn sàng để gửi lưu lượng.

## 5. Pod → node: Kubernetes đặt workload vào máy nào?

**Node** là máy tính tham gia cluster, có thể là máy vật lý hoặc VM. Node thường chạy:

- **kubelet**: agent nhận thông tin Pod được giao cho node và yêu cầu container runtime duy trì trạng thái cần có.
- **Container runtime**: triển khai container qua giao diện CRI, ví dụ containerd hoặc CRI-O.
- **Thành phần mạng node**: CNI plugin và các thành phần dataplane cần thiết tùy cách triển khai cluster.
- Các tiến trình hệ thống và có thể có các Pod hệ thống như thành phần giám sát/mạng.

**Scheduler** thuộc control plane chọn một node phù hợp cho từng **Pod chưa được gán node**. Quyết định dựa trên yêu cầu tài nguyên, selector, affinity/anti-affinity, taints/tolerations, topology spread và các ràng buộc khác. Sau khi được gán, kubelet ở node đó chịu trách nhiệm làm Pod chạy.

Ví dụ cluster có hai worker node:

~~~text
Cluster demo
├── Control plane
├── Worker node A (4 CPU, 8 GiB RAM)
│   ├── Pod web-1 → container web
│   └── Pod api-1 → container api
└── Worker node B (2 CPU, 4 GiB RAM)
    ├── Pod web-2 → container web
    └── Pod worker-1 → container xử lý hàng đợi
~~~

Các số CPU/RAM ở đây chỉ là ví dụ. Pod `web-1` không chia một container sang node A và container còn lại sang node B: **mọi container của cùng một Pod luôn nằm trên cùng node**. Khi scheduler cân nhắc tài nguyên, nó tính nhu cầu tài nguyên của **cả Pod** (bao gồm quy tắc đặc biệt với init container), chứ không xếp riêng từng container sang các node khác nhau.

Một Pod được tạo rồi **không "di chuyển trực tiếp" sang node khác**. Nếu node mất kết nối nghiêm trọng, các cơ chế điều khiển có thể thay thế Pod bằng một Pod mới ở node khả dụng, tùy loại workload, thời gian phát hiện lỗi và điều kiện cluster. Dữ liệu chỉ ghi trong filesystem tạm hoặc `emptyDir` của Pod cũ không đi theo Pod mới.

## 6. Node → cluster: ai điều phối toàn bộ?

Một **Kubernetes cluster** gồm control plane và các node thực thi. Không phải mọi cụm đều có cách bố trí giống nhau: với Kubernetes được quản lý, nhà cung cấp có thể vận hành control plane thay người dùng.

| Thành phần | Trách nhiệm chính |
| --- | --- |
| **API server** | Cổng tiếp nhận và xác thực các khai báo/quan sát trạng thái tài nguyên Kubernetes |
| **etcd** | Kho lưu trạng thái cấu hình/đối tượng cluster của control plane |
| **Scheduler** | Chọn node thích hợp cho Pod chưa được xếp |
| **Controller manager** | Chạy các vòng điều khiển đối chiếu trạng thái hiện tại với trạng thái mong muốn |
| **kubelet trên node** | Duy trì các container của Pod đã được giao cho node |
| **Container runtime trên node** | Kéo image, tạo, khởi chạy và dừng container |

Ý tưởng cốt lõi của Kubernetes là **trạng thái mong muốn (desired state)**. Bạn khai báo muốn có *hai Pod của ứng dụng web* thông qua Deployment. Các controller quan sát cluster và tìm cách duy trì hai replica. Khi một Pod bị xóa, controller có thể tạo Pod thay thế. Khi cập nhật image của Deployment, controller triển khai bản mới theo chiến lược rollout thay vì yêu cầu bạn tự vào từng node chạy container.

~~~mermaid
flowchart TD
    M["Khai báo Deployment: replicas = 2"] --> API["API server lưu trạng thái mong muốn"]
    API --> C["Deployment/ReplicaSet controller tạo Pod cần thiết"]
    C --> S["Scheduler chọn node cho từng Pod"]
    S --> KA["Kubelet ở node A"]
    S --> KB["Kubelet ở node B"]
    R["Image registry"] --> KA
    R --> KB
    KA --> PA["Pod web-1: container web"]
    KB --> PB["Pod web-2: container web"]
~~~

Sơ đồ minh họa tình huống hai Pod được phân tán trên hai node; đây **không phải cam kết phân bố** của Deployment mặc định. Việc phân tán theo vùng/node cần ràng buộc phù hợp và đủ năng lực hạ tầng.

## 7. Khi triển khai ứng dụng, năm lớp liên kết ra sao?

Xét quy trình triển khai một ứng dụng web thực tế:

1. **Build image.** CI đóng gói source code và dependency thành image, gắn tag/digest rồi đẩy vào registry. Image là đầu vào đã đóng gói cho bước chạy.
2. **Khai báo workload.** Bạn gửi manifest Deployment đến API server, trong đó nêu số replica và `spec.template.spec.containers[].image`.
3. **Controller tạo Pod.** Deployment quản lý ReplicaSet, ReplicaSet tạo đúng số Pod cần thiết theo Pod template.
4. **Scheduler gán node.** Mỗi Pod được chọn một node đáp ứng ràng buộc; có thể nhiều Pod cùng node.
5. **Kubelet thực thi.** Kubelet trên node phối hợp runtime để kéo image nếu cần và tạo container; hệ thống mạng thiết lập kết nối cho Pod, volume được chuẩn bị theo cấu hình.
6. **Pod trở nên sẵn sàng.** Ứng dụng khởi động; readiness probe đạt thì Pod có thể nhận traffic qua Service phù hợp.
7. **Vận hành liên tục.** Controller điều chỉnh khi replica thiếu, triển khai phiên bản mới hoặc thay thế Pod hỏng; kubelet theo dõi và khởi động lại container theo chính sách.

Như vậy, **image mô tả cái gì sẽ chạy**, **container là lần chạy**, **Pod mô tả nhóm container cần chạy cùng nhau**, **node xác định chạy ở đâu**, còn **cluster điều phối để trạng thái thực gần với trạng thái mong muốn**.

## 8. Ví dụ manifest: một image tạo hai Pod trên cluster

Manifest dưới đây mô tả ứng dụng nginx đơn giản. Giả sử cluster đã có Kubernetes hoạt động và bạn có quyền tạo tài nguyên trong namespace đang dùng.

~~~yaml
# web.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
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
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

### 8.1. Đọc manifest theo đúng quan hệ

| Dòng cấu hình | Thuộc lớp nào? | Tác dụng |
| --- | --- | --- |
| `kind: Deployment` | Workload controller | Duy trì số Pod và điều phối cập nhật mẫu Pod |
| `replicas: 2` | Deployment → Pod | Mong muốn có hai bản sao Pod |
| `template.metadata.labels` | Pod | Gắn nhãn `app: web` cho từng Pod |
| `containers[].name: nginx` | Container | Tên container bên trong mỗi Pod |
| `containers[].image` | Image | Image runtime dùng để tạo container |
| `requests` / `limits` | Container/Pod → node | Công bố nhu cầu tài nguyên cho scheduler và giới hạn khi chạy |
| `readinessProbe` | Container → Pod readiness | Kiểm tra khả năng phục vụ trước khi coi container sẵn sàng |
| `kind: Service` với `selector` | Mạng trong cluster | Tạo điểm truy cập ổn định để tìm các Pod mang nhãn `app: web` |

Sau khi Deployment đạt hai replica, bạn có **hai Pod** với tên khác nhau; trong mỗi Pod có **một container nginx** dùng image `nginx:stable-alpine`. Node nào chạy từng Pod phụ thuộc vào scheduler và điều kiện thực tế. Service `web` tạo điểm truy cập DNS/VIP ổn định **trong cluster**, chuyển kết nối đến các endpoint Pod phù hợp và sẵn sàng; Service không phải container, Pod hay node.

**Lưu ý về image:** `nginx:stable-alpine` thích hợp để minh họa nhưng là **tag có thể thay đổi**. Với bản phát hành production, nên xác định phiên bản và ưu tiên pin **digest thật**, kiểm tra image và áp dụng quy trình rollout. Việc cập nhật nội dung sau một tag không có nghĩa mọi container đang chạy tự động dùng bản mới.

### 8.2. Áp dụng và quan sát

~~~bash
kubectl apply -f web.yaml

# Xem số replica theo Deployment
kubectl get deployment web

# Xem từng Pod và NODE đang chạy
kubectl get pods -l app=web -o wide

# Xem các node trong cluster
kubectl get nodes -o wide

# Kiểm tra Service và endpoint của nó
kubectl get service web
kubectl get endpointslices -l kubernetes.io/service-name=web

# Xem thông tin, sự kiện và logs
kubectl describe pod TEN_POD
kubectl logs deployment/web -c nginx
~~~

Trong lệnh `kubectl describe pod TEN_POD`, hãy thay `TEN_POD` bằng tên Pod từ lệnh `kubectl get pods`. Đầu ra `-o wide` cho biết cột **NODE** và **IP** của Pod; bạn sẽ thấy **image không phải node** và **tên Pod không phải tên container**.

Để truy cập Service từ máy cục bộ khi không có đường truy cập ngoài cluster:

~~~bash
# Terminal 1: giữ lệnh này chạy
kubectl port-forward service/web 8080:80

# Terminal 2: gửi HTTP request
curl http://localhost:8080/
~~~

`ClusterIP` chỉ có phạm vi truy cập mặc định **bên trong cluster**. Lệnh `port-forward` tạo đường truy cập tạm qua Kubernetes API đến một Pod được Service chọn; nó là cách kiểm tra chức năng, **không phải** cơ chế public dịch vụ production. Để nhận traffic bên ngoài cluster, thường cần Ingress/Gateway hoặc Service kiểu khác theo kiến trúc.

### 8.3. Thử thay đổi số bản sao

~~~bash
kubectl scale deployment/web --replicas=3
kubectl get pods -l app=web -o wide
~~~

Kubernetes sẽ cố tạo thêm Pod để đạt ba bản sao. Cùng một image có thể tạo thêm container trên node hiện có hoặc node khác. Nếu tài nguyên node không đủ hoặc vướng ràng buộc scheduling, Pod mới có thể ở `Pending`; việc tăng replica **không tự tạo node mới** trừ khi cluster có giải pháp autoscaling node được cấu hình.

Nếu muốn trả lại trạng thái ban đầu theo manifest, đặt `replicas` lại bằng `2` khi khai báo và áp dụng; lưu ý một số công cụ quản trị/triển khai có thể ghi đè số replica theo cơ chế riêng, chẳng hạn HPA.

## 9. Ba loại địa chỉ cần tránh nhầm lẫn

Khi ứng dụng giao tiếp qua mạng, năm lớp này dẫn đến các khái niệm IP khác nhau:

| Địa chỉ/đích | Gắn với | Tính ổn định và cách sử dụng |
| --- | --- | --- |
| **Node IP** | Máy node | Dùng để quản trị/liên lạc với node; không thay thế tên Service của workload |
| **Pod IP** | Môi trường mạng của Pod | Có thể đổi khi Pod bị thay thế; các container trong Pod thường dùng chung IP này |
| **Service ClusterIP + DNS** | Đối tượng Service trong cluster | Cấp điểm truy cập logic ổn định tới tập Pod được chọn; DNS thường có dạng `web.<namespace>.svc.cluster.local` |

Ví dụ: hai Pod của ứng dụng web có IP khác nhau và có thể nằm trên hai node. Một Pod khác trong cùng namespace có thể gọi `http://web` qua Service thay vì giữ danh sách Pod IP. Cơ chế networking thực tế phụ thuộc CNI, kube-proxy hoặc giải pháp dataplane thay thế; các Pod endpoint được cập nhật khi Pod trở nên sẵn sàng hoặc bị thay thế.

**`localhost` chỉ dùng để kết nối các tiến trình/container trong cùng network namespace của một Pod.** Từ Pod A, `localhost:8080` không tự trỏ tới container trong Pod B, dù hai Pod dùng cùng image hoặc cùng node.

## 10. Thay đổi và sự cố: lớp nào chịu trách nhiệm?

| Tình huống | Điều đang diễn ra | Hướng kiểm tra/ứng xử |
| --- | --- | --- |
| Sửa code rồi chỉ chạy lại manifest cũ | Container vẫn dùng image được chỉ định; code trong máy phát triển không tự đi vào image | Build/push image mới; cập nhật tham chiếu image/rollout của Deployment |
| `ErrImagePull` / `ImagePullBackOff` | Node không kéo được image, có thể do tên/tag, quyền registry hoặc kết nối | Xem `kubectl describe pod`, phần Events, image name và `imagePullSecrets` |
| Container `CrashLoopBackOff` | Container khởi động rồi lỗi lặp lại, trong khi Pod có thể vẫn tồn tại | Xem `kubectl logs POD -c CONTAINER --previous`, command, env, probes, tài nguyên |
| Pod `Pending` | Pod chưa hoàn tất bước chuẩn bị; thường do thiếu CPU/RAM, ràng buộc scheduler hoặc vấn đề tạo container | Xem `kubectl describe pod` và Events; đối chiếu requests, node selector, taints, PVC |
| Node `NotReady` | Node không đáp ứng điều kiện sẵn sàng, các Pod trên node có thể mất khả năng phục vụ | Kiểm tra trạng thái node, kubelet/runtime, tài nguyên; theo dõi controller thay thế Pod |
| Pod mới có tên/IP khác | Controller tạo Pod thay thế, **không chuyển nguyên Pod cũ** | Dùng Service/DNS để truy cập; giữ state bền vững trong hệ thống/volume phù hợp |
| Pod `Running` nhưng Service không có endpoint sẵn sàng | Label selector, readiness hoặc cổng ứng dụng có thể không khớp | Kiểm tra nhãn Pod, selector Service, readiness probe và EndpointSlice |
| Ứng dụng mất dữ liệu sau khi Pod bị thay thế | Dữ liệu nằm ở filesystem tạm hoặc `emptyDir` | Xem lại thiết kế lưu trữ; dùng PVC/PersistentVolume hoặc dịch vụ lưu trữ bên ngoài khi cần |

Khi điều tra, nên đi theo thứ tự **trạng thái khai báo → Pod và sự kiện → node được gán → trạng thái container/image → readiness và mạng Service → lưu trữ**. Cách nhìn này tránh lỗi phổ biến là xử lý nhầm lớp: ví dụ image pull thất bại không khắc phục được bằng cách thay đổi Service; Pod không xếp được node không khắc phục được chỉ bằng restart container.

### 10.1. Node hỏng có làm ứng dụng ngừng không?

Điều đó phụ thuộc số replica, vị trí Pod, readiness, khả năng thay thế Pod và năng lực hạ tầng. Nếu hai Pod cùng nằm trên node hỏng, cả hai có thể gián đoạn. Nếu chúng nằm trên các node khác nhau, replica còn khỏe có thể tiếp tục phục vụ trong khi hệ thống khôi phục. Để tăng khả năng chịu lỗi, ngoài số replica cần cân nhắc **topology spread constraints**, **pod anti-affinity**, **PodDisruptionBudget** và dung lượng node phù hợp. Không nên mặc định "có hai replica thì luôn chịu được lỗi một node".

### 10.2. HPA và cluster autoscaling tác động ở lớp nào?

**Horizontal Pod Autoscaler (HPA)** thường điều chỉnh **số replica Pod** của workload theo metric và cấu hình. HPA không trực tiếp sửa image hoặc tăng CPU của một container. **Node autoscaler**, nếu được triển khai, có thể thay đổi số node để đáp ứng nhu cầu Pod chưa xếp được. Hai cơ chế hoạt động ở **hai cấp khác nhau** và không phải cluster nào cũng cấu hình cả hai.

### 10.3. Quyền truy cập nằm ở đâu?

**RBAC** chủ yếu quyết định ai hoặc thành phần nào được thao tác trên Kubernetes API. Nó không biến Pod thành node hay giới hạn trực tiếp mọi kết nối mạng. Ứng dụng cần gọi Kubernetes API nên sử dụng **ServiceAccount** và quyền tối thiểu; giao tiếp mạng giữa Pod thường cần NetworkPolicy nếu muốn kiểm soát. Cấu hình bảo mật container và image là một lớp kiểm soát bổ sung.

## 11. Các ngộ nhận thường gặp

**"Image là container đang chạy."** Sai. Image là nội dung được đóng gói; container là phiên bản thực thi được tạo từ image. Một image có thể dùng cho rất nhiều container, và image ở registry không có trạng thái Running.

**"Pod luôn chỉ có một container."** Sai. Một container ứng dụng là trường hợp phổ biến; Pod còn có thể có nhiều container phối hợp, init container và các volume dùng chung theo khai báo.

**"Một Pod có thể rải container lên nhiều node."** Sai. Pod là đơn vị scheduling; tất cả container của nó được thực thi trên **một node**.

**"Ba replica nghĩa là ba node."** Sai. Replica biểu thị số Pod mong muốn. Scheduler có thể xếp nhiều Pod trên cùng node nếu đáp ứng chính sách/tài nguyên.

**"Đổi tag image trong registry sẽ tự cập nhật mọi container."** Sai. Container đang chạy không tự biến thành phiên bản khác. Muốn rollout đáng tin cậy, cần phát hành image bất biến và cập nhật Pod template/Deployment để tạo Pod mới theo phiên bản đó.

**"Pod IP là địa chỉ ứng dụng cố định."** Sai. Pod thường là tài nguyên có thể thay thế; địa chỉ IP có thể đổi. Service/DNS là cách truy cập ổn định hơn cho workload nhiều replica.

**"Pod Running thì chắc chắn nhận được traffic."** Sai. Readiness, Service selector, port và mạng vẫn phải đúng; một Pod có thể Running mà chưa Ready.

**"Node chết thì Kubernetes chuyển nguyên container sang máy khác."** Sai. Thông thường controller/kubelet sẽ xử lý và có thể **tạo Pod mới** ở node khác; trạng thái tạm tại node/Pod cũ không tự được chuyển theo.

## 12. Tự kiểm tra kiến thức

**Bài tập 1 — Đếm đúng đối tượng.** Một Deployment có `replicas: 4`, mỗi Pod template chứa hai container (`api` và `sidecar`) dùng hai image khác nhau. Giả sử đủ tài nguyên và cả bốn Pod đã chạy, có bao nhiêu Pod và container? Có bắt buộc bốn node không?

**Gợi ý đáp án:** Có **4 Pod** và **8 container** ứng dụng/sidecar đang chạy; chỉ cần **một hoặc nhiều node phù hợp**, không bắt buộc bốn node. Mỗi Pod có hai container cùng node, cùng môi trường mạng Pod.

**Bài tập 2 — Phân tích lỗi.** `kubectl get pods -o wide` cho thấy một Pod `Pending`, cột NODE trống. Đây là lỗi image, container, Pod hay node? Bạn sẽ chạy lệnh nào trước?

**Gợi ý đáp án:** Đây là vấn đề ở bước **Pod chưa được gán node** hoặc đang chờ chuẩn bị; bắt đầu với `kubectl describe pod TEN_POD`, đặc biệt xem Events về scheduling và tài nguyên. Khi NODE chưa có, không nên kết luận container khởi động lỗi.

**Bài tập 3 — Thiết kế truy cập.** Một Deployment có ba Pod, mỗi Pod có IP riêng và Pod có thể bị thay thế. Một dịch vụ khác cần gọi API này lâu dài. Nên lưu danh sách Pod IP trong cấu hình hay truy cập Service theo DNS?

**Gợi ý đáp án:** Dùng **Service/DNS** phù hợp, vì endpoint của Service được cập nhật khi Pod thay đổi. Việc truy cập còn phụ thuộc Pod Ready, nhãn selector và chính sách mạng.

## 13. Ghi nhớ để học các phần tiếp theo

Điểm nối giữa năm lớp có thể nhớ bằng một câu: **"Đóng gói bằng image, thực thi bằng container, triển khai theo Pod, chạy trên node, điều phối trong cluster."**

Khi mở rộng sang các chủ đề khác của Kubernetes, hãy luôn quay lại mô hình này:

- **Deployment** thay đổi và duy trì tập **Pod** theo trạng thái mong muốn.
- **Service/networking** giúp những **Pod** thay đổi địa chỉ vẫn được tìm thấy qua endpoint ổn định.
- **Storage** quyết định dữ liệu nào sống lâu hơn vòng đời **container/Pod**.
- **Scheduling** chọn **node** cho từng **Pod** dựa trên tài nguyên và ràng buộc.
- **RBAC** kiểm soát thao tác với API của **cluster**; **autoscaling** có thể tăng **Pod** và, nếu được cấu hình, tăng **node**.

Nắm được các ranh giới này giúp bạn giải thích chính xác **cái gì được build, cái gì đang chạy, cái gì được Kubernetes quản lý, lỗi xuất hiện ở đâu** và tại sao vận hành an toàn phải dựa vào trạng thái mong muốn thay vì thao tác thủ công trên từng container.
