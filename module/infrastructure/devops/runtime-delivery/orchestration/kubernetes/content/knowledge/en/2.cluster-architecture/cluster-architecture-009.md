# Luồng xử lý từ gửi manifest đến Pod được chạy và phục vụ lưu lượng

Một file manifest Kubernetes chỉ là **bản khai báo trạng thái mong muốn**. Từ lúc chạy `kubectl apply` đến lúc người dùng nhận được phản hồi HTTP, nhiều thành phần của cluster phải phối hợp: **kube-apiserver** tiếp nhận yêu cầu, các **controller** tạo tài nguyên phụ thuộc, **scheduler** chọn node, **kubelet** khởi chạy container, và các thành phần mạng cập nhật đường đi tới Pod sẵn sàng phục vụ.

Trong chương **Kiến trúc cụm** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, hiểu luồng này là nền tảng để triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc trạng thái mong muốn. Bài học tập trung vào ví dụ **Deployment + Service**, đồng thời chỉ ra vị trí tham gia của networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu không chỉ là “chạy được Pod” mà còn là hiểu **ai làm việc gì, tín hiệu nào xác nhận từng chặng đã thành công, và lưu lượng thật đi qua đâu**.

Sau khi học, bạn có thể:

- Mô tả quá trình từ manifest, API request và dữ liệu trong etcd đến Deployment, ReplicaSet và Pod.
- Phân biệt vai trò của controller-manager, scheduler, kubelet, container runtime, CNI, CSI, CoreDNS và hệ thống thực thi Service.
- Giải thích vì sao Pod `Running` chưa chắc đã `Ready` và vì sao Service có thể tồn tại mà vẫn chưa nhận được request thành công.
- Dùng `kubectl` để xác định vấn đề nằm ở bước tạo resource, scheduling, khởi chạy container, readiness hay đường đi của traffic.

## 1. Bản đồ kiến trúc: control plane và data plane

Kubernetes có hai nhóm thành phần chính:

| Nhóm | Thành phần | Vai trò trong bài toán |
| --- | --- | --- |
| **Control plane** | `kube-apiserver` | Cổng giao tiếp để đọc/ghi tài nguyên; thực hiện xác thực, phân quyền, admission và kiểm tra yêu cầu |
| **Control plane** | `etcd` | Kho dữ liệu khóa–giá trị lưu trạng thái API của cluster; các thành phần thông thường tương tác qua API server, không ghi trực tiếp vào etcd |
| **Control plane** | `kube-controller-manager` | Chạy các vòng lặp điều khiển, gồm Deployment/ReplicaSet và các controller khác nhằm đưa thực tế về trạng thái mong muốn |
| **Control plane** | `kube-scheduler` | Phát hiện Pod chưa gán node, lọc/chấm điểm node phù hợp rồi gán Pod vào node |
| **Worker node** | `kubelet` | Nhận các Pod đã được gán cho node và phối hợp khởi chạy, giám sát, báo trạng thái |
| **Worker node** | Container runtime (ví dụ containerd) | Kéo image, tạo và quản lý container thông qua giao diện CRI |
| **Mạng** | CNI plugin | Thiết lập kết nối mạng cho Pod, cấp địa chỉ/định tuyến tùy triển khai |
| **Mạng** | CoreDNS | Trả lời truy vấn DNS, chẳng hạn tên Service nội bộ |
| **Mạng** | `kube-proxy` hoặc dataplane thay thế | Hiện thực hóa cách chuyển tiếp lưu lượng đến các Pod phía sau Service; một số CNI/eBPF thay thế chức năng này |
| **Lưu trữ** | CSI driver / storage backend | Cấp phát hoặc gắn volume khi Pod cần lưu trữ bền vững, nếu cấu hình |

Sơ đồ sau nhấn mạnh hai luồng khác nhau: **luồng điều khiển tạo tài nguyên** và **luồng dữ liệu phục vụ request**.

```mermaid
flowchart TD
    U["Người vận hành: kubectl apply"] --> API["kube-apiserver"]
    API <--> ETCD[("etcd: trạng thái API")]
    API -. "watch tài nguyên" .-> DC["Deployment controller"]
    DC --> RS["ReplicaSet"]
    RS --> POD["Pod được tạo, chưa gán node"]
    POD -. "được scheduler quan sát" .-> SCH["kube-scheduler"]
    SCH --> BIND["Gán Pod vào node"]
    BIND --> KUB["kubelet trên worker node"]
    KUB --> RT["CRI: image và container"]
    KUB --> CNI["CNI: mạng Pod"]
    KUB --> READY["Trạng thái Pod / readiness"]
    API -. "watch Service và Pod" .-> ES["EndpointSlice controller"]
    READY -. "trạng thái được cập nhật qua API" .-> ES
    ES --> ENDPOINTS["EndpointSlice: địa chỉ endpoint đủ điều kiện"]
    CL["Client"] --> DNS["DNS hoặc địa chỉ Service"]
    DNS --> SVC["Service VIP / dataplane"]
    ENDPOINTS -. "dữ liệu backend" .-> SVC
    SVC --> TARGET["Pod Ready được chọn"]
```

Sơ đồ mang tính khái niệm: controller, scheduler và kubelet chủ yếu quan sát/cập nhật **đối tượng API** qua API server. Các mũi tên nối tài nguyên giúp nhìn rõ quan hệ nhân quả, không có nghĩa thành phần đó gọi trực tiếp sang thành phần kế bên. Khi client gửi request, **API server không nằm trên đường đi HTTP của ứng dụng**.

## 2. Bước 1 — Từ manifest đến trạng thái được lưu trong API

Giả sử người vận hành khai báo hai đối tượng:

- **Deployment**: duy trì hai bản sao của một ứng dụng HTTP.
- **Service**: tạo tên và địa chỉ ổn định để truy cập các Pod có nhãn tương ứng.

Khi chạy:

```bash
kubectl apply -f web-demo.yaml
```

quy trình ở mức khái quát là:

1. `kubectl` đọc file YAML, xác định context hiện tại (cluster, thông tin xác thực, namespace) rồi gửi yêu cầu qua HTTPS đến **kube-apiserver**.
2. API server thực hiện **authentication** (bạn là ai), **authorization** (RBAC hoặc cơ chế cấp quyền có cho phép thao tác không), xử lý **admission** và kiểm tra hợp lệ của tài nguyên. Admission có thể đặt giá trị mặc định, bổ sung thuộc tính hoặc từ chối theo chính sách.
3. Nếu yêu cầu được chấp nhận, trạng thái mới được lưu thông qua API server vào **etcd**. `metadata`, `spec` và sau đó `status` là các phần quan trọng khi quan sát resource.
4. API server phản hồi về việc yêu cầu tạo/cập nhật resource đã được xử lý. **Phản hồi thành công ở bước này không đồng nghĩa Pod đã chạy hoặc ứng dụng đã nhận được traffic.**

`kubectl apply` mặc định sử dụng cơ chế khai báo client-side apply; cũng có thể sử dụng server-side apply bằng `kubectl apply --server-side`, với cách quản lý quyền sở hữu field khác nhau. Cả hai đều dựa vào API Kubernetes và không biến quá trình triển khai thành một giao dịch đồng bộ từ đầu đến cuối.

### `spec` và `status` là hai chiều thông tin

| Phần dữ liệu | Ai chủ yếu tác động | Ví dụ |
| --- | --- | --- |
| `spec` | Người dùng, hệ thống GitOps hoặc controller có thẩm quyền | Deployment cần `replicas: 2`, image, Pod template, selector |
| `status` | Controller và kubelet cập nhật qua API | Số replica sẵn sàng, `PodScheduled`, `Ready`, lý do lỗi |
| `metadata` | Hệ thống API và các actor được phép | Tên, namespace, labels, owner references, generation, resourceVersion |

Các vòng **reconciliation** liên tục so sánh trạng thái mong muốn với thực tế và sửa sai lệch. Nếu một Pod bị mất, controller sẽ tìm cách tạo Pod khác. Tuy nhiên, thiếu CPU, sai image, lỗi volume hoặc chính sách bảo mật có thể khiến hệ thống chưa đạt được trạng thái mong muốn dù API đã nhận manifest.

**Lưu ý về thứ tự:** Nếu file có nhiều đối tượng, `kubectl apply -f` gửi các thao tác riêng đến API. Đừng giả định Deployment, Service, Pod và endpoint xuất hiện tức thời theo một trình tự cứng nhắc hoặc được commit nguyên tử cùng nhau. Các controller xử lý sự kiện bất đồng bộ.

## 3. Bước 2 — Deployment controller tạo ReplicaSet, ReplicaSet tạo Pod

Sau khi Deployment có mặt trong API:

1. **Deployment controller** quan sát Deployment, tạo hoặc cập nhật một **ReplicaSet** tương ứng Pod template được khai báo.
2. **ReplicaSet controller** đảm bảo số Pod do nó quản lý tiến tới số replica yêu cầu. Nếu thiếu, nó tạo đối tượng Pod mới qua API server.
3. Pod mới có thông tin `metadata.ownerReferences` giúp Kubernetes nhận biết quan hệ sở hữu. Quan hệ thường là **Deployment → ReplicaSet → Pod**.

Ở thời điểm này, **Pod có thể đã tồn tại trong API nhưng vẫn chưa gán node**, chưa có container và chưa thể phục vụ request.

Ví dụ với `replicas: 2`, kết quả mong muốn là một ReplicaSet có hai Pod đang hoạt động. Khi thay đổi Pod template, chẳng hạn đổi image, Deployment controller thường tạo **ReplicaSet mới**, tăng/giảm replica của các ReplicaSet theo chiến lược rolling update. Một cập nhật thành công còn phụ thuộc Pod mới thật sự sẵn sàng, không chỉ vào việc ReplicaSet được tạo.

Nhận diện chuỗi tài nguyên:

```bash
kubectl get deployment
kubectl get replicasets
kubectl get pods -o wide
kubectl describe deployment web-demo
```

Chú ý các chỉ số `DESIRED`, `CURRENT`, `READY`, `AVAILABLE` hoặc `UP-TO-DATE` tùy loại resource và cách hiển thị. Khi một Deployment mong muốn hai replica nhưng chưa có Pod sẵn sàng, nguyên nhân có thể nằm ở các bước tiếp theo.

## 4. Bước 3 — Scheduler tìm node phù hợp

Scheduler quan sát những Pod chưa có `spec.nodeName`. Nó tìm node **đủ điều kiện** trước, rồi xếp hạng các node còn lại để chọn vị trí cho Pod.

Những yếu tố điển hình ảnh hưởng tới quyết định:

| Yếu tố | Câu hỏi của scheduler |
| --- | --- |
| `resources.requests` | Node còn đủ CPU/memory có thể cấp phát theo yêu cầu không? |
| `nodeSelector`, node affinity | Pod có bắt buộc chạy trên nhóm node có nhãn phù hợp không? |
| Taints và tolerations | Pod có được phép chạy trên node bị taint không? |
| Pod affinity/anti-affinity, topology spread | Có yêu cầu đặt gần hoặc tách xa Pod khác, phân bố theo zone/node không? |
| Volume topology | Volume có được truy cập từ node/zone được chọn không? |
| Ràng buộc node | Node có sẵn sàng và phù hợp với Pod không? |

Nếu có node hợp lệ, scheduler **bind Pod vào node**, thường thể hiện bằng `spec.nodeName`. Nếu không, Pod có thể tiếp tục `Pending` và xuất hiện sự kiện `FailedScheduling`. Tăng `replicas` hay thêm Service **không giải quyết** một Pod thiếu vị trí chạy.

Ví dụ giả định: Pod yêu cầu `cpu: 1000m` nhưng toàn bộ node chỉ còn 500 millicore allocatable khả dụng theo cơ chế scheduling; Pod không được xếp lịch dù mức sử dụng CPU tức thời đo được có vẻ thấp. Scheduler nhìn vào yêu cầu tài nguyên và ràng buộc, không đơn thuần cộng mức CPU đang sử dụng tại thời điểm hiện tại.

Kiểm tra:

```bash
kubectl get pods -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
```

Nếu workload dùng **PVC**, việc chọn node còn phụ thuộc StorageClass, cách cấp phát và topology của volume. Với storage có `volumeBindingMode: WaitForFirstConsumer`, việc chọn vị trí và binding volume có thể được phối hợp với scheduling thay vì cấp phát volume ngay khi tạo PVC.

## 5. Bước 4 — Kubelet khởi chạy Pod trên worker node

Sau khi Pod được gán node, **kubelet** trên node đó quan sát đặc tả Pod từ API server và tổ chức việc thực thi:

1. Xử lý những volume cần thiết; có thể phối hợp CSI driver để attach/mount volume từ storage backend.
2. Yêu cầu **container runtime** qua **CRI** chuẩn bị Pod sandbox, kéo image nếu cần và tạo container.
3. Sử dụng hạ tầng **CNI** để thiết lập mạng và địa chỉ IP của Pod theo implementation của cluster.
4. Chạy init container (nếu có), tiếp theo là các container chính; áp dụng cấu hình environment, command, tài nguyên và các chính sách liên quan.
5. Chạy probe, theo dõi container và gửi trạng thái Pod về API server.

Thứ tự kỹ thuật cụ thể giữa chuẩn bị sandbox, mạng, image và volume có thể khác theo runtime/CNI/CSI. Điểm cần nắm: **scheduler không tự kéo image hay chạy container; kubelet và runtime trên node mới làm việc đó**.

Các trạng thái/lý do thường gặp:

| Điều quan sát được | Ý nghĩa phổ biến | Nơi cần xem |
| --- | --- | --- |
| `Pending`, `FailedScheduling` | Chưa có node phù hợp | `kubectl describe pod` và Events |
| `ContainerCreating` | Đang chuẩn bị sandbox, network, volume hoặc container | Events, thông tin node/CNI/CSI nếu có quyền |
| `ErrImagePull` / `ImagePullBackOff` | Kéo image thất bại hoặc đang chờ retry | Tên image, registry, credentials, quyền mạng |
| `CrashLoopBackOff` | Container khởi động rồi thoát/lỗi lặp lại, có backoff | `kubectl logs --previous`, command, config, probe |
| `Running`, `READY 0/1` | Container có thể đang chạy nhưng chưa đủ điều kiện Ready | `readinessProbe` và `kubectl describe pod` |
| `Running`, `READY 1/1` | Container trong Pod đơn container được đánh giá Ready | Tiếp tục kiểm tra Service và luồng request thật |

`Running` là **phase** của Pod, còn `ContainerCreating`, `ImagePullBackOff` hay `CrashLoopBackOff` là các **reason**/trạng thái hiển thị liên quan container. Cột `STATUS` của `kubectl get pods` là tóm tắt tiện dụng, không phải một danh sách phase thống nhất.

### Readiness, liveness và startup có chức năng khác nhau

- **Readiness probe** trả lời: *Container đã có thể nhận request chưa?* Nếu readiness thất bại, Pod thường không được đưa vào tập backend sẵn sàng của Service.
- **Liveness probe** trả lời: *Container có cần được khởi động lại không?* Cấu hình sai có thể gây restart lặp lại; nó không phải công cụ chặn traffic thay cho readiness.
- **Startup probe** hữu ích cho ứng dụng khởi động chậm: khi startup probe chưa thành công, kubelet chưa thực thi liveness/readiness probe như bình thường.

Không có readiness probe thì Kubernetes thường coi container đã sẵn sàng sau khi khởi chạy thành công, dù ứng dụng thực tế có thể chưa xử lý được yêu cầu. Vì vậy, thiết kế probe cần phản ánh khả năng phục vụ thật và tránh làm quá tải endpoint kiểm tra.

## 6. Bước 5 — Service phát hiện Pod đủ điều kiện và tạo đường đi lưu lượng

**Service** là đối tượng mô tả một điểm truy cập ổn định cho nhóm Pod. Service thường có `selector` dựa trên **labels** của Pod, chẳng hạn `app: web-demo`. Deployment và Service có thể được tạo ở hai thời điểm khác nhau; Service tồn tại trước khi có Pod Ready vẫn là một đối tượng API hợp lệ.

Luồng phổ biến cho `type: ClusterIP`:

1. Service được tạo và nhận địa chỉ **ClusterIP** ảo; CoreDNS cung cấp tên như `web-demo.demo-k8s-flow.svc.cluster.local`.
2. **EndpointSlice controller** theo dõi Service và các Pod có label phù hợp rồi duy trì các **EndpointSlice** mô tả endpoint và điều kiện của chúng.
3. Khi Pod đã được scheduler gán node, có IP và đáp ứng điều kiện readiness cần thiết, địa chỉ Pod trở thành backend đủ điều kiện phục vụ. EndpointSlice có các điều kiện như `ready`, `serving` và `terminating`; việc xử lý endpoint đang kết thúc có chi tiết phụ thuộc implementation.
4. Client nội bộ gọi tên Service; DNS trả về địa chỉ phù hợp (với Service ClusterIP thường là IP ảo). Lớp thực thi Service — thường `kube-proxy` hoặc dataplane eBPF thay thế — sử dụng thông tin Service/EndpointSlice để chuyển tiếp lưu lượng đến một endpoint.
5. Container trong Pod nhận packet/request ở `targetPort` và trả phản hồi về client qua hạ tầng mạng cluster.

```mermaid
sequenceDiagram
    participant C as Client trong cluster
    participant D as CoreDNS
    participant V as Service dataplane
    participant P as Pod Ready
    C->>D: Tra tên web-demo
    D-->>C: ClusterIP của Service
    C->>V: HTTP đến ClusterIP:80
    V->>P: Chuyển tiếp đến PodIP:80
    P-->>C: Phản hồi HTTP qua đường mạng
```

Đường đi ở sơ đồ là mô hình logic; cơ chế chuyển tiếp thực tế có thể dùng iptables, IPVS hoặc eBPF, và đường phản hồi phụ thuộc cấu hình mạng. **CoreDNS giúp phân giải tên, không trực tiếp cân bằng tải HTTP; kube-apiserver không proxy toàn bộ request ứng dụng.**

### Truy cập từ bên ngoài cluster là một chặng bổ sung

- **ClusterIP**: điểm truy cập chủ yếu trong cluster. Tạo Service kiểu này không tự mở ứng dụng ra internet.
- **NodePort**: mở cổng trên node theo cơ chế hỗ trợ của cluster; còn phụ thuộc firewall, tuyến mạng và khả năng tiếp cận node.
- **LoadBalancer**: yêu cầu bộ điều khiển/nhà cung cấp hạ tầng tương ứng cấp endpoint hoặc bộ cân bằng tải ngoài; không phải cluster nào cũng tự có load balancer.
- **Ingress** hoặc **Gateway API**: định nghĩa quy tắc HTTP/HTTPS hoặc định tuyến nâng cao, nhưng cần controller/implementation và cấu hình TLS, DNS, địa chỉ công khai phù hợp.

Ví dụ đường đi HTTP từ internet:

```text
Browser → DNS công khai → Load Balancer → Ingress/Gateway controller
        → Service (ClusterIP) → Pod Ready → ứng dụng
```

Với NetworkPolicy, firewall hoặc CNI, packet có thể bị chặn dù Pod Ready và EndpointSlice đã chính xác. Các đối tượng routing chỉ mô tả và điều phối đường đi; chúng không thay thế cấu hình mạng thực tế.

## 7. Thực hành: theo dõi một Deployment và Service từ đầu đến cuối

Ví dụ dưới đây dành cho một cluster thử nghiệm có `kubectl` được cấu hình, quyền tạo namespace/Deployment/Service/Pod và khả năng kéo image. Namespace riêng giúp dễ quan sát và dọn dẹp. Không đưa ví dụ chưa kiểm thử vào môi trường production.

### 7.1. Manifest mẫu

Tạo file `web-demo.yaml` với nội dung:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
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
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Các chỗ cần đối chiếu:

| Trường | Tác dụng | Lỗi dễ mắc |
| --- | --- | --- |
| `Deployment.spec.selector.matchLabels` | Chỉ định Pod do Deployment quản lý | Không khớp `template.metadata.labels`; API từ chối Deployment không hợp lệ |
| `template.metadata.labels` | Nhãn trên các Pod được tạo | Không khớp selector của Service, dẫn đến không có backend |
| `replicas: 2` | Trạng thái mong muốn của Deployment | Tưởng hai replica chắc chắn phân bố trên hai node |
| `resources.requests` | Cơ sở quan trọng cho scheduling | Khai báo quá lớn làm Pod Pending; quá thấp dễ tranh chấp tài nguyên |
| `readinessProbe` | Xác định thời điểm container đủ điều kiện nhận traffic | Probe sai đường dẫn/port khiến Pod Running nhưng không Ready |
| `Service.spec.ports[].port` | Cổng client gọi trên Service | Nhầm với `containerPort` |
| `targetPort: http` | Cổng đích có tên trên container | Container không khai báo đúng tên/cổng, traffic không đến ứng dụng |

Image dùng tag phiên bản để dễ làm ví dụ. Trong triển khai có yêu cầu tái lập và bảo mật chặt chẽ, nên dùng image đã kiểm chứng, ghim theo digest và có quy trình cập nhật bản vá.

### 7.2. Áp dụng và theo dõi từng bước

```bash
# Kiểm tra cluster/context trước khi ghi tài nguyên
kubectl config current-context
kubectl cluster-info

# Tạo namespace dành riêng cho ví dụ
kubectl create namespace demo-k8s-flow

# Nhờ API server kiểm tra manifest, không tạo Deployment/Service
kubectl -n demo-k8s-flow apply --dry-run=server -f web-demo.yaml

# Gửi trạng thái mong muốn
kubectl -n demo-k8s-flow apply -f web-demo.yaml

# Theo dõi chuỗi Deployment → ReplicaSet → Pod
kubectl -n demo-k8s-flow get deploy,rs,pod -o wide
kubectl -n demo-k8s-flow rollout status deployment/web-demo

# Kiểm tra Service và endpoint được khám phá
kubectl -n demo-k8s-flow get service web-demo -o wide
kubectl -n demo-k8s-flow get endpointslices \
  -l kubernetes.io/service-name=web-demo

# Nhìn kỹ tình trạng Pod và Events
kubectl -n demo-k8s-flow get pods -l app=web-demo -o wide
kubectl -n demo-k8s-flow get events \
  --sort-by=.metadata.creationTimestamp
```

Các lệnh trên quan sát một hệ thống **hội tụ theo thời gian**. Trong vài giây đầu, có thể đã có Deployment và Service nhưng ReplicaSet chưa tạo đủ Pod, Pod còn Pending hoặc endpoint chưa Ready. Đây không nhất thiết là lỗi. Dùng `kubectl describe` và Events để xác định liệu quá trình đang tiến triển hay đã bị chặn.

### 7.3. Kiểm tra request nội bộ thực sự qua Service

Nếu chính sách cluster cho phép tạo Pod thử nghiệm và kéo được image khách HTTP, có thể gửi request bằng một Pod tạm trong cùng namespace:

```bash
kubectl -n demo-k8s-flow run curl-test \
  --image=curlimages/curl:8.11.1 \
  --restart=Never --rm -i \
  -- curl -fsS http://web-demo:80/
```

Lệnh này đi qua **DNS và Service nội bộ**; khi thành công sẽ thấy nội dung trang mặc định của nginx. Nếu muốn kiểm thử tên miền đầy đủ, có thể dùng `http://web-demo.demo-k8s-flow.svc.cluster.local:80/`. Nếu không có quyền tạo Pod thử nghiệm, sử dụng workload debug được đội vận hành phê duyệt thay thế.

Một cách khác để xem trang từ máy của người vận hành:

```bash
# Chạy và giữ terminal này mở
kubectl -n demo-k8s-flow port-forward svc/web-demo 8080:80

# Từ terminal khác
curl -fsS http://127.0.0.1:8080/
```

**Giới hạn của phép thử:** `port-forward svc/web-demo` chọn một Pod phía sau Service để chuyển tiếp kết nối, không kiểm chứng đầy đủ đường DNS → ClusterIP → Service dataplane. Để xác nhận Service routing thực sự, cần thử từ một client trong cluster như ví dụ `curl-test`.

Kết thúc thực hành, chỉ xóa namespace mẫu nếu nó do bạn tạo riêng cho bài này và không chứa tài nguyên của người khác:

```bash
kubectl delete namespace demo-k8s-flow
```

## 8. Gỡ lỗi theo đúng chặng của luồng

Cách nhanh nhất để tránh đoán mò là đi từ **đối tượng cha đến Pod, rồi đến endpoint và request**.

| Chặng | Triệu chứng | Kiểm tra có giá trị | Hướng xử lý thường gặp |
| --- | --- | --- | --- |
| Gửi manifest | `Forbidden`, `Unauthorized`, lỗi schema/admission | `kubectl auth can-i create deployments -n demo-k8s-flow`; xem thông báo API | Sửa quyền RBAC, namespace, YAML hoặc chính sách admission |
| Deployment → ReplicaSet | Deployment tồn tại nhưng không tạo Pod mong đợi | `kubectl describe deployment web-demo`, `kubectl get rs`, Events | Kiểm tra selector, quota, admission, lỗi controller |
| ReplicaSet → Pod | RS yêu cầu Pod nhưng không có Pod | `kubectl describe rs <rs-name>`, Events | Kiểm tra ResourceQuota, policy, quyền và thông báo lỗi tạo Pod |
| Scheduling | Pod `Pending`, `FailedScheduling` | `kubectl describe pod <pod-name>`, tài nguyên node | Điều chỉnh requests, taints/tolerations, affinity, node pool, volume topology |
| Runtime/volume/network | `ContainerCreating` lâu, `ErrImagePull`, mount thất bại | Pod Events, `kubectl describe pod` | Sửa imagePullSecret, registry, CSI volume, CNI, sức khỏe node |
| Ứng dụng/probe | `CrashLoopBackOff` hoặc `Running` nhưng không Ready | `kubectl logs <pod-name>`, `--previous`, `kubectl describe pod` | Xem crash, port, cấu hình, readiness/liveness, tài nguyên |
| Service → endpoint | Service tồn tại nhưng không có endpoint Ready | `kubectl get pods --show-labels`; `kubectl get endpointslices` | Sửa selector, chờ/khắc phục readiness, xác nhận namespace |
| Endpoint → request | Endpoint Ready nhưng request timeout/refused/5xx | Test từ Pod nội bộ, DNS, policy, port và log ứng dụng | Kiểm tra targetPort, listener, NetworkPolicy, CNI, Service dataplane và app |
| Lưu lượng ngoài cluster | Trong cluster truy cập được, ngoài internet không được | Ingress/Gateway, LB, DNS, TLS, firewall | Kiểm tra controller, địa chỉ public, certificate, routing và firewall |

Một chuỗi lệnh điều tra tối thiểu trong namespace bài thực hành:

```bash
kubectl -n demo-k8s-flow describe deployment web-demo
kubectl -n demo-k8s-flow get rs -l app=web-demo
kubectl -n demo-k8s-flow get pods -l app=web-demo -o wide
kubectl -n demo-k8s-flow describe service web-demo
kubectl -n demo-k8s-flow get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n demo-k8s-flow get events \
  --sort-by=.metadata.creationTimestamp
```

**Ví dụ phân tích:** `kubectl get pods` cho thấy hai Pod `Running` nhưng `READY 0/1`; Service `web-demo` có ClusterIP mà curl đến Service lỗi. Trước khi kiểm tra IP hoặc firewall, cần xem `readinessProbe`, log và Events của Pod. Khi readiness thất bại, endpoint thường không được chọn để nhận request; lỗi có thể nằm ở ứng dụng hoặc đường dẫn probe.

**Ví dụ khác:** Pod `Pending` và Events báo không đủ CPU. Service, DNS hay Ingress không thể sửa vấn đề này; phải giải quyết scheduling bằng capacity, kích thước Pod hoặc chính sách phân bổ tài nguyên.

## 9. Những thay đổi sau khi hệ thống đã chạy

Khi hệ thống ổn định, các controller vẫn hoạt động liên tục. Kubernetes không “hoàn thành một lần rồi dừng”.

### 9.1. Một Pod chết

Nếu Pod thuộc ReplicaSet bị xóa hoặc không còn tồn tại, ReplicaSet controller tạo Pod thay thế để tiến tới `replicas` mong muốn. Pod mới đi qua vòng scheduling → kubelet → readiness → endpoint như ban đầu. **Không có bảo đảm request đang xử lý dở sẽ tự động tiếp tục**; ứng dụng cần retry, graceful shutdown và idempotency khi thích hợp.

### 9.2. Cập nhật image của Deployment

```bash
kubectl -n demo-k8s-flow set image deployment/web-demo web=nginx:1.28-alpine
kubectl -n demo-k8s-flow rollout status deployment/web-demo
kubectl -n demo-k8s-flow rollout history deployment/web-demo
```

Lệnh trên chỉ minh họa cách chỉ định image; nếu dùng lại cùng image tag, Pod template có thể không thay đổi và sẽ không có rollout mới. Với tag/digest mới, Deployment controller tạo ReplicaSet tương ứng và thực hiện rolling update theo `maxSurge`, `maxUnavailable` và tình trạng readiness. Có thể dùng `kubectl rollout undo deployment/web-demo` khi cần quay lại revision trước, nhưng rollback manifest **không tự hoàn tác** thay đổi dữ liệu hoặc schema bên ngoài Deployment.

### 9.3. HPA tăng replica

Khi Horizontal Pod Autoscaler (HPA) được cấu hình đầy đủ, nó theo dõi metric và có thể cập nhật số replica mục tiêu của Deployment. ReplicaSet tạo Pod bổ sung, sau đó các Pod mới **vẫn phải** trải qua scheduling, khởi chạy và readiness. Nếu node hết tài nguyên, Pod bổ sung sẽ Pending cho tới khi có capacity; autoscaling node chỉ hỗ trợ nếu cluster có cấu hình controller phù hợp và còn giới hạn cấp phát.

### 9.4. Mất node hoặc cần drain node

Khi node gặp sự cố hoặc được drain có kiểm soát, các controller có thể tạo Pod thay thế trên node khác sau khi điều kiện phù hợp được nhận diện. Tính sẵn sàng thực tế phụ thuộc số replica, topology, `PodDisruptionBudget` (đối với một số gián đoạn tự nguyện), tài nguyên còn dư, volume và thời gian phát hiện lỗi. Kubernetes hỗ trợ **phục hồi trạng thái mong muốn**, không hứa hẹn downtime bằng 0 trong mọi kịch bản.

## 10. Những hiểu lầm dễ gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “`kubectl apply` thành công nghĩa là ứng dụng đã online.” | API đã xử lý khai báo; cần quan sát Deployment, Pod readiness, EndpointSlice và thử request. |
| “Deployment trực tiếp chạy container.” | Deployment controller quản lý ReplicaSet; ReplicaSet tạo Pod; kubelet phối hợp runtime chạy container trên node. |
| “Scheduler khởi chạy Pod.” | Scheduler quyết định vị trí; kubelet và runtime thực thi Pod. |
| “Pod có phase `Running` thì chắc chắn nhận traffic.” | `Running` khác `Ready`, và Pod còn cần khớp selector Service, cổng và đường mạng. |
| “Service tạo ra Pod.” | Service chọn backend hiện có; Deployment/ReplicaSet hoặc controller workload khác tạo và quản lý Pod. |
| “Tên Service được DNS phân giải là đủ để gọi được.” | DNS chỉ là một chặng; vẫn cần endpoint phù hợp và kết nối mạng/port/ứng dụng hoạt động. |
| “Request ứng dụng đi qua API server.” | Thông thường traffic ứng dụng đi qua data plane, không qua API server. |
| “HPA tự tạo node ngay khi tăng replica.” | HPA điều chỉnh số Pod; node scaling là cơ chế riêng cần được cấu hình. |

## 11. Câu hỏi tự kiểm tra

1. Sau khi `kubectl apply` trả về thành công, vì sao `kubectl get pod` có thể chưa hiển thị Pod nào?
2. Phân biệt công việc của Deployment controller, ReplicaSet controller, scheduler và kubelet khi triển khai hai replica.
3. Pod đã có IP, phase `Running` nhưng readiness thất bại. Service sẽ thường xử lý backend này ra sao?
4. Nếu hai Pod đều Ready và Service có endpoint nhưng HTTP từ một namespace khác bị timeout, cần kiểm tra những lớp nào?
5. Khi HPA nâng số replica từ 2 lên 6, các thành phần nào cần phối hợp trước khi bốn Pod mới có thể nhận lưu lượng?
6. Vì sao `kubectl port-forward svc/web-demo` thành công vẫn chưa đủ chứng minh DNS và ClusterIP routing đang hoạt động?

**Gợi ý:** (1) Controller xử lý bất đồng bộ hoặc việc tạo Pod bị chặn bởi policy/quota. (2) Deployment quản lý ReplicaSet; ReplicaSet duy trì Pod; scheduler gán node; kubelet phối hợp runtime chạy Pod. (3) Endpoint chưa sẵn sàng thường bị loại khỏi đường phân phối lưu lượng thông thường. (4) Kiểm tra DNS, namespace/Service, selector và endpoint, Service dataplane, NetworkPolicy/CNI, port/listener và log ứng dụng. (5) HPA cập nhật replica, ReplicaSet tạo Pod, scheduler gán node, kubelet khởi chạy, readiness xác nhận và EndpointSlice/dataplane cập nhật. (6) Port-forward chọn Pod đích và đi qua cơ chế chuyển tiếp đặc biệt; nó không mô phỏng đường dữ liệu của client trong cluster.

**Chuỗi cần ghi nhớ:** **Manifest → API server/etcd → controller tạo ReplicaSet/Pod → scheduler chọn node → kubelet/runtime/CNI/CSI khởi chạy → Pod Ready → EndpointSlice/Service dataplane → client nhận phản hồi**. Mỗi mũi tên là một điểm kiểm chứng độc lập; đọc `spec`, `status`, Events và luồng mạng đúng thứ tự sẽ giúp tìm nguyên nhân thay vì sửa thử từng thành phần.
