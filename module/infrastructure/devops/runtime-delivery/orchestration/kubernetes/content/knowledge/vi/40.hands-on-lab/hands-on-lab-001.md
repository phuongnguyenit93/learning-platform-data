# Tạo cụm thực hành và xác minh context, node, mạng cùng DNS

## Mục tiêu và phạm vi

Trong chương **Thực hành tổng hợp**, người học sẽ tạo một cụm Kubernetes cục bộ, kiểm tra kubeconfig/context, xác minh Node và thành phần mạng, sau đó triển khai một ứng dụng mẫu để thử **Pod-to-Pod, Pod-to-Service và DNS nội bộ**. Đây là nền tảng cho các phần Deployment, Service, networking, storage, scheduling, RBAC, autoscaling và khắc phục sự cố workload theo **trạng thái mong muốn** của Kubernetes.

Sau bài, bạn có thể:

- Tạo cụm **kind** gồm một control-plane và hai worker từ cấu hình rõ ràng.
- Phân biệt `cluster`, `user`, `context` và `current-context` trong kubeconfig; chạy lệnh tới đúng cụm bằng `--context`.
- Xem Node `Ready`, role, IP, kubelet version, các Pod `kube-system` và thành phần CoreDNS.
- Phân biệt Node IP, Pod IP, Service ClusterIP, EndpointSlice và tên DNS.
- Kiểm thử Pod-to-Pod **giữa hai Node**, gọi HTTP qua Service và phân giải tên `*.svc.cluster.local`.
- Khoanh vùng lỗi DNS, CNI, readiness, selector và `targetPort` bằng bằng chứng riêng biệt.
- Dọn tài nguyên chỉ trong **cụm lab đã tự tạo**, không xóa hoặc thay đổi cụm khác.

Bài dùng [kind](https://kind.sigs.k8s.io/) (*Kubernetes IN Docker*) vì có thể tạo nhiều Node trên một máy và xóa cụm khi kết thúc. Các ví dụ lệnh dùng shell kiểu Bash trên Linux/macOS hoặc môi trường tương đương; với Windows PowerShell cần điều chỉnh cú pháp nối dòng/quote phù hợp.

> **Quy tắc an toàn:** Toàn bộ lệnh Kubernetes trong bài chỉ rõ context `kind-k8s-lab`. Không chạy lệnh `apply` hoặc `delete` nếu chưa kiểm tra context. Không xóa cụm tên `k8s-lab` nếu đó là tài nguyên đã có từ trước hay đang được người khác sử dụng.

## 1. Kiến trúc lab và tiêu chí thành công

```mermaid
flowchart TB
    H["Máy thực hành<br/>Docker + kind + kubectl"] -->|"kubeconfig / context"| A["Kubernetes API<br/>control-plane"]
    subgraph K["kind: ba Node chạy trong Docker"]
      A --> W1["worker 1<br/>web Pod A"]
      A --> W2["worker 2<br/>web Pod B"]
      N["netcheck Pod<br/>BusyBox"] -->|"nslookup web"| D["CoreDNS / kube-dns"]
      D -->|"Service ClusterIP"| N
      N -->|"wget http://web"| S["web Service<br/>ClusterIP:80"]
      S -->|"EndpointSlice, dataplane"| W1
      S -->|"EndpointSlice, dataplane"| W2
    end
```

| Tài nguyên | Tên trong lab | Vai trò |
| --- | --- | --- |
| Cluster | `k8s-lab` | Cụm kind mới và tách biệt |
| Context | `kind-k8s-lab` | Chọn đúng cluster/user bằng kubectl |
| Nodes | Một control-plane, hai worker | Điều phối và chạy Pod |
| Namespace | `k8s-lab-demo` | Chứa workload thử nghiệm |
| Deployment | `web`, 2 replica | Tạo Pod Nginx |
| Service | `web`, `ClusterIP` | Địa chỉ và cổng ổn định |
| EndpointSlice | Gắn với Service `web` | Ghi các backend Pod IP và điều kiện readiness |
| Pod kiểm thử | `netcheck` | Kiểm tra DNS và HTTP bên trong cluster |
| DNS | CoreDNS sau Service `kube-dns` | Phân giải Service name |

**Mục tiêu PASS cuối bài:** ba Node Ready; hai Pod web Ready và có thể nằm trên hai worker; Service web có hai endpoint sẵn sàng; `nslookup web` trả ClusterIP; `wget http://web/` trả HTML Nginx; một thử nghiệm HTTP trực tiếp qua **Pod IP trên Node khác** thành công.

IP, tên Node và hậu tố tên Pod sẽ khác nhau giữa các lần tạo cụm. Không sao chép IP giả định để làm bằng chứng thực tế.

## 2. Tiền kiểm môi trường

### 2.1. Công cụ cần có

Máy học cần:

1. Docker Engine hoặc Docker Desktop đang chạy, đủ quyền tạo container.
2. `kind` và `kubectl` đã cài theo hướng dẫn chính thức, tương thích với phiên bản Kubernetes dự định dùng.
3. CPU, RAM và disk đủ cho **ba container Node** cùng các Pod hệ thống và Pod thử nghiệm. Nếu máy yếu có thể giảm xuống một worker để học context/DNS, nhưng khi đó **không thể chứng minh cross-node giữa hai worker** theo bài đầy đủ.
4. Truy cập được container registry hoặc sử dụng mirror/cache đã được tổ chức cho phép.
5. Một thư mục làm việc riêng để lưu `kind-lab.yaml` và `lab-workload.yaml`; không cần đọc/sửa repository Kubernetes của người khác.

Kiểm tra:

```bash
docker version
docker info

kind version
kubectl version --client

kubectl config get-contexts
kind get clusters
```

Nếu `docker info` không kết nối được Docker daemon, xử lý Docker trước; đó chưa phải lỗi Kubernetes. Nếu thiếu `kind` hoặc `kubectl`, cài từ nguồn chính thức thay vì chạy script không rõ nguồn với quyền quản trị.

### 2.2. Giữ an toàn cho kubeconfig đang có

Trước khi tạo cluster:

```bash
kubectl config current-context
kubectl config get-contexts
kind get clusters
```

Lưu lại tên context cũ (nếu có). Máy mới chưa có kubeconfig có thể báo lỗi với `current-context`; điều đó bình thường.

**Điều kiện GO:** `kind get clusters` chưa liệt kê `k8s-lab`. Nếu tên đã tồn tại, **không xóa hoặc ghi đè**; xác nhận quyền sở hữu và dùng tên lab khác khi được phép. Trong bài này chúng ta giả định tên `k8s-lab` chưa sử dụng.

Không chụp/chia sẻ `kubectl config view --raw` lên ticket hoặc chat vì có thể chứa token, private key và thông tin xác thực.

## 3. Tạo cụm kind nhiều Node

### 3.1. Tạo file cấu hình kind

Lưu nội dung này trong `kind-lab.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Đây là **cấu hình đầu vào của kind**, không phải tài nguyên Kubernetes áp dụng qua `kubectl apply`. Trong kind, Node thường là Docker container giả lập môi trường Node, không phải VM vật lý độc lập. Cụm có hai worker để thử kết nối giữa Pod đặt trên các Node khác nhau.

### 3.2. Tạo cluster

```bash
kind create cluster \
  --name k8s-lab \
  --config kind-lab.yaml \
  --wait 180s
```

Kind tải node image tương ứng, tạo container Node/mạng Docker, khởi tạo control plane và ghi kubeconfig. Thời gian tạo tùy cấu hình máy, tốc độ tải image và phiên bản các công cụ. `--wait` giới hạn thời gian đợi của lệnh; **không bảo đảm mọi Pod hệ thống và workload tương lai đã Ready**.

Sau khi tạo:

```bash
kind get clusters
kubectl config get-contexts
kubectl config current-context

kubectl --context kind-k8s-lab cluster-info
kubectl --context kind-k8s-lab get nodes -o wide
```

Context theo quy ước của kind có dạng `kind-<cluster-name>`. Khi cluster tên `k8s-lab`, context thường là `kind-k8s-lab`. Kind có thể đổi current-context lúc tạo cụm, nhưng ta vẫn ghi `--context kind-k8s-lab` ở mọi lệnh tiếp theo.

**Checkpoint A:** `kind get clusters` có `k8s-lab`; `kubectl config get-contexts` có `kind-k8s-lab`; `cluster-info` kết nối được tới API server của cụm đó. Nếu context không tồn tại, dừng và kiểm tra kubeconfig, không chuyển lệnh sang cluster production.

## 4. Hiểu kubeconfig, context và namespace

```mermaid
flowchart LR
    CTX["Context kind-k8s-lab"] --> CL["Cluster: URL API + TLS CA"]
    CTX --> U["User: chứng thực API"]
    CTX --> NS["Namespace mặc định (nếu có)"]
```

| Thành phần kubeconfig | Ý nghĩa | Lỗi khi dùng nhầm |
| --- | --- | --- |
| `clusters` | Địa chỉ server và TLS trust | Không kết nối được hoặc lỗi TLS |
| `users` | Chứng chỉ, token hoặc exec authentication | `401 Unauthorized` hoặc lỗi xác thực |
| `contexts` | Ghép cluster, user, namespace | Lệnh chạy sai môi trường |
| `current-context` | Context mặc định nếu lệnh không nêu rõ | Nguy cơ thay đổi nhầm cluster |

Ví dụ chỉ đọc:

```bash
kubectl config get-contexts
kubectl config current-context

kubectl --context kind-k8s-lab get namespaces
kubectl --context kind-k8s-lab -n kube-system get pods
```

`--context` là lựa chọn **cho từng lệnh**, không thay đổi default vĩnh viễn. `-n`/`--namespace` chọn namespace cho tài nguyên namespaced; Node là tài nguyên toàn cluster nên không cần namespace.

Không tự động `kubectl config use-context kind-k8s-lab` nếu máy còn sử dụng nhiều cluster khác; giữ `--context` giúp lệnh dễ được kiểm tra khi sao chép vào runbook.

## 5. Xác minh Node và thành phần hệ thống

### 5.1. Đợi Node sẵn sàng

```bash
kubectl --context kind-k8s-lab \
  wait --for=condition=Ready nodes --all --timeout=180s

kubectl --context kind-k8s-lab get nodes -o wide
kubectl --context kind-k8s-lab get nodes -L kubernetes.io/hostname
kubectl --context kind-k8s-lab describe nodes
```

Dự kiến có một Node role `control-plane` và hai Node role `worker`, condition `Ready=True`. Cột `ROLES` mô tả vai trò; tên và IP do kind cấp tự động.

Kiểm tra condition Node cụ thể:

```bash
kubectl --context kind-k8s-lab get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\n"}{end}'
```

Thay `<node-name>` bằng tên xuất hiện trong `kubectl get nodes`. Chú ý `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure` và `NetworkUnavailable` nếu condition được cung cấp. `Ready=True` không cam kết mọi Pod tương lai sẽ schedule được: còn phụ thuộc requests, taints, affinity và volume.

### 5.2. Kiểm tra Pod hệ thống, DNS và CNI

```bash
kubectl --context kind-k8s-lab \
  -n kube-system get pods -o wide

kubectl --context kind-k8s-lab \
  -n kube-system get deployments

kubectl --context kind-k8s-lab \
  -n kube-system get daemonsets

kubectl --context kind-k8s-lab \
  -n kube-system get service kube-dns
```

Trên kind mặc định thường có CoreDNS, kube-proxy và CNI mặc định hoặc thành phần tương ứng. Tên Pod và số replica có thể khác theo Kubernetes/kind/CNI; không bắt buộc mọi cluster có đúng một danh sách tên cố định.

Ghi trạng thái CoreDNS, Service `kube-dns` và DaemonSet mạng. Nếu Pod hệ thống chưa Ready, kiểm tra `describe`/Event trước khi triển khai ứng dụng mới.

**Checkpoint B:** Node Ready; không có lỗi kéo dài ở thành phần mạng/DNS quan trọng; `kube-dns` có Service ClusterIP và backend sẵn sàng. Nếu chưa đạt, chưa coi kết quả DNS sau này là tin cậy.

## 6. Mô hình mạng Kubernetes cần nhớ

| Khái niệm | Địa chỉ/tên | Ý nghĩa |
| --- | --- | --- |
| **Node IP** | `InternalIP` của Node | Đường mạng Node/hạ tầng, khác Pod IP |
| **Pod IP** | IP từ CNI cấp cho một Pod | Pod khác trong cluster có thể kết nối trực tiếp khi mạng/chính sách cho phép |
| **Service ClusterIP** | IP ảo của `Service` | Điểm truy cập ổn định, định tuyến tới backend theo Service/EndpointSlice |
| **DNS Service name** | `web.k8s-lab-demo.svc.cluster.local` | Tên ổn định để client tìm Service |
| **EndpointSlice** | Danh sách địa chỉ endpoint và condition | Liên kết Service với các Pod backend |
| **CoreDNS** | DNS backend qua Service `kube-dns` | Phân giải `web` hoặc FQDN thành ClusterIP |

```mermaid
flowchart LR
    P["netcheck Pod"] -->|"DNS query"| D["CoreDNS"]
    D -->|"ClusterIP web"| P
    P -->|"HTTP ClusterIP:80"| S["Service web"]
    S -->|"dataplane / EndpointSlice"| A["web Pod A"]
    S -->|"dataplane / EndpointSlice"| B["web Pod B"]
```

**CoreDNS không cân bằng các HTTP request**; nó phân giải tên. Việc chọn backend do cơ chế Service và dataplane thực hiện (ví dụ kube-proxy hoặc triển khai khác). Pod IP có thể đổi khi Pod tạo lại, còn Service ClusterIP thường ổn định trong vòng đời Service.

Với kind, host bên ngoài cluster **không nhất thiết route trực tiếp được tới Pod IP hoặc ClusterIP**. Vì vậy các phép thử quan trọng sẽ chạy từ một Pod bên trong cluster.

Để kiểm tra cross-node thật, phải xác nhận client Pod và server Pod nằm ở **hai Node khác nhau**; nếu gọi giữa hai Pod cùng Node, chỉ kiểm tra được đường mạng Pod cục bộ.

## 7. Triển khai Deployment và Service mẫu

### 7.1. Tạo `lab-workload.yaml`

Lưu manifest:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: k8s-lab-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: k8s-lab-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: lab-web
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: k8s-lab-demo
spec:
  type: ClusterIP
  selector:
    app: lab-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Vì sao manifest này phù hợp:

- Deployment yêu cầu **2 replica**, ReplicaSet cố duy trì trạng thái mong muốn.
- `app: lab-web` xuất hiện nhất quán trong Deployment selector, Pod labels, topology spread selector và Service selector.
- `topologySpreadConstraints` với `kubernetes.io/hostname` và `DoNotSchedule` giúp Pod trải theo Node khi có đủ miền hợp lệ. Nếu thiếu Node/capacity, Pod có thể `Pending`; đây là vấn đề scheduling, chưa chứng minh CNI hỏng.
- Container tên `nginx` lắng nghe port 80; Service `targetPort: http` tham chiếu tên port của Pod.
- Readiness probe HTTP `/` giúp Service chỉ có backend được đánh dấu sẵn sàng.
- Image `nginx:stable-alpine` phục vụ lab và tag có thể đổi theo thời gian; production cần artifact phiên bản/digest đã kiểm chứng.

Đây **không** phải mẫu triển khai production hardened; mục tiêu của nó là thử đường mạng và DNS. Không mở NodePort hoặc LoadBalancer public.

### 7.2. Áp dụng đúng context

Trước khi tạo, xác minh namespace chưa tồn tại trên **cụm lab**:

```bash
kubectl --context kind-k8s-lab get namespace k8s-lab-demo
```

`NotFound` là kết quả mong đợi trên cluster mới. Nếu namespace đã có dữ liệu, dừng để xác nhận quyền sở hữu thay vì ghi đè.

```bash
kubectl --context kind-k8s-lab apply -f lab-workload.yaml

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo rollout status deployment/web --timeout=180s

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get deployment,pods,service -o wide
```

Dự kiến Deployment có `READY 2/2`, hai Pod `Running` và `Ready`. Nếu `rollout status` timeout, kiểm tra Pod, Event và Node trước khi thay đổi Service.

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo describe deployment web

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get events --sort-by=.metadata.creationTimestamp
```

### 7.3. Xác nhận hai backend được đặt trên Node

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide
```

Ghi cột `POD IP` và `NODE` của mỗi Pod. Nếu cả hai vô tình nằm cùng Node, chưa đạt phần kiểm chứng trải Node; xem `describe pod` và cấu hình topology trước khi kết luận.

**Checkpoint C:** hai backend đều Ready; biết chính xác Pod IP và Node của từng backend.

## 8. Kiểm chứng Service và EndpointSlice

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get service web -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo describe service web

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
```

So sánh:

| Đối tượng/field | Giá trị mong đợi |
| --- | --- |
| Service `spec.type` | `ClusterIP` |
| Service `spec.selector` | `app: lab-web` |
| `spec.ports[].port` | 80 |
| `spec.ports[].targetPort` | `http` |
| Backend Pod labels | Có `app: lab-web` |
| EndpointSlice address | Trùng Pod IP của web |
| EndpointSlice condition | Endpoint backend đang Ready (nếu condition được hiển thị) |

Có thể in gọn địa chỉ và readiness:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get endpointslices \
  -l kubernetes.io/service-name=web \
  -o jsonpath='{range .items[*].endpoints[*]}{.addresses[0]}{" ready="}{.conditions.ready}{"\n"}{end}'
```

**Phân biệt quan trọng:** Service tồn tại và DNS phân giải được ClusterIP không đồng nghĩa có endpoint Ready. EndpointSlice trống thường gợi ý selector/Pod readiness. Ngược lại, `targetPort` **dạng số sai** có thể khiến endpoint vẫn tồn tại nhưng HTTP thất bại, nên không gom mọi lỗi cổng vào nguyên nhân “endpoint rỗng”.

## 9. Tạo Pod kiểm thử mạng `netcheck`

### 9.1. Khởi tạo Pod BusyBox

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo run netcheck \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sh -c 'sleep 86400'

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo wait --for=condition=Ready \
  pod/netcheck --timeout=180s

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -o wide
```

`sleep 86400` giữ Pod chạy để có thời gian kiểm tra, không phải mẫu quản lý workload lâu dài. Nếu Pod `ImagePullBackOff`, xem registry/DNS host và Pod Event trước khi cho rằng CNI lỗi.

### 9.2. Đọc resolver config của Pod

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- cat /etc/resolv.conf
```

Với kind mặc định, thường gặp cấu hình tương tự:

```text
nameserver <ClusterIP-cua-kube-dns>
search k8s-lab-demo.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Các giá trị IP và search suffix thực tế do cluster cấu hình; `cluster.local` là mặc định thông dụng, **không phải bắt buộc cho mọi cluster**.

- `nameserver` là DNS server mà Pod hỏi.
- `search` giúp phân giải tên ngắn `web` trong namespace hiện tại.
- `ndots` ảnh hưởng thứ tự thử tên tương đối/tuyệt đối.

Không thay DNS trong Pod thành public resolver như `8.8.8.8` để “sửa lỗi” phân giải `*.svc.cluster.local`; public DNS thường không biết các tên nội bộ.

## 10. Xác minh DNS Service qua tên ngắn và FQDN

### 10.1. Thử phân giải

```bash
# Cùng namespace: tên ngắn
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- nslookup web

# Tên đầy đủ trong kind mặc định
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  nslookup web.k8s-lab-demo.svc.cluster.local

# Tên Service của Kubernetes API
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  nslookup kubernetes.default.svc.cluster.local
```

Đối chiếu ClusterIP của Service `web`:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get service web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Kỳ vọng `nslookup web` trả về đúng Service ClusterIP, **không phải** trực tiếp hai Pod IP backend. Nếu cluster domain không phải `cluster.local`, sửa FQDN theo suffix thực tế được hiển thị trong `resolv.conf`.

### 10.2. DNS đúng chưa có nghĩa HTTP đúng

Giả sử `nslookup web` thành công nhưng `wget http://web/` báo connection refused. Điều này chỉ ra lớp phân giải tên có thể đang hoạt động; cần kiểm tra Service port, backend EndpointSlice, readiness, ứng dụng thực sự listen và dataplane.

**Checkpoint D:** DNS tên ngắn và FQDN đúng với ClusterIP của Service. Ghi lại output làm bằng chứng; không tuyên bố thành công HTTP ở bước này.

## 11. Kiểm tra HTTP qua Service

### 11.1. Từ Pod tới Service name

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://web/

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://web.k8s-lab-demo.svc.cluster.local/
```

Nếu Nginx đã Ready, kết quả thường là HTML trang mặc định. Khi tên DNS phân giải nhưng response không nhận được, xem Event/readiness/targetPort và trạng thái dataplane.

### 11.2. Bỏ qua DNS, thử trực tiếp ClusterIP

Thay `<service-cluster-ip>` bằng IP thực từ lệnh `get service web`:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://<service-cluster-ip>:80/
```

Đây là phép thử **Service ClusterIP** mà **không phụ thuộc DNS**. So sánh:

- DNS name lỗi, ClusterIP trực tiếp chạy: ưu tiên DNS/resolver.
- Cả hai thất bại nhưng Pod IP trực tiếp chạy: ưu tiên Service selector/port/dataplane.
- Cả Pod IP cũng thất bại: ưu tiên CNI/routing, app listen, Pod readiness hoặc NetworkPolicy.

### 11.3. Tùy chọn: port-forward từ host

Terminal A:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo port-forward service/web 18080:80
```

Terminal B:

```bash
curl --fail --silent --show-error http://127.0.0.1:18080/
```

Dừng port-forward bằng `Ctrl+C` khi xong.

**Không suy diễn quá mức:** `kubectl port-forward service/web` thường chọn một Pod backend và chuyển tiếp qua kết nối API/kubelet; nó **không chứng minh** đường dataplane của Service ClusterIP hoạt động giống client Pod trong cluster.

**Checkpoint E:** HTTP từ `netcheck` tới `http://web/` hoạt động; gọi ClusterIP trực tiếp cũng thành công.

## 12. Kiểm tra Pod-to-Pod giữa hai Node

### 12.1. Xác định Node của client và server

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pod netcheck -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide
```

Điền bảng theo output thực:

| Pod | Node | Pod IP |
| --- | --- | --- |
| `netcheck` | Ghi từ `-o wide` | Ghi IP thật |
| `web` thứ nhất | Ghi từ `-o wide` | Ghi IP thật |
| `web` thứ hai | Ghi từ `-o wide` | Ghi IP thật |

Chọn một `web` **nằm trên Node khác `netcheck`**. Nếu không có, bạn chưa chứng minh được cross-node; hãy kiểm tra topology spread/scheduler và tài nguyên, không báo PASS thiếu bằng chứng.

### 12.2. Gọi trực tiếp Pod IP trên Node khác

Thay placeholder bằng Pod IP thật:

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- \
  wget -qO- http://<pod-ip-node-khac>:80/
```

Thử nghiệm này bỏ qua cả DNS và Service ClusterIP:

```mermaid
flowchart LR
    A["netcheck Pod<br/>Node 1"] -->|"HTTP tới Pod IP:80"| B["web Pod<br/>Node 2"]
```

Nếu trả HTML Nginx, đã có bằng chứng kết nối TCP/HTTP **giữa Pod trên hai Node**. Để ghi nhận chính xác, phải lưu kèm **Pod IP của backend** và **Node của cả client và server**. Không dùng `ping` làm kiểm chứng duy nhất vì ICMP có thể bị chặn trong khi TCP vẫn hoạt động.

**Checkpoint F:** chọn được backend trên Node khác và HTTP tới Pod IP của backend thành công. Đây là bước chứng minh CNI cross-node ở mức connectivity cơ bản.

## 13. CoreDNS, Service discovery và cách kiểm tra

### 13.1. Luồng DNS nội bộ

```mermaid
sequenceDiagram
    participant P as netcheck Pod
    participant D as CoreDNS
    participant K as API/Cache
    participant S as Service web
    P->>D: DNS query web.k8s-lab-demo.svc.cluster.local
    Note over D,K: CoreDNS theo dõi/cached dữ liệu Service từ Kubernetes
    D-->>P: ClusterIP của Service web
    P->>S: HTTP tới ClusterIP:80
    S-->>P: Response từ backend web
```

CoreDNS thường dùng dữ liệu được đồng bộ từ API qua watch/cache, **không phải gọi API server cho mọi DNS query**. Khi đã có IP, đường HTTP tới Service không đi “qua” CoreDNS.

### 13.2. Xem Service DNS và backend

```bash
kubectl --context kind-k8s-lab \
  -n kube-system get service kube-dns -o wide

kubectl --context kind-k8s-lab \
  -n kube-system get deployment coredns

kubectl --context kind-k8s-lab \
  -n kube-system get pods -o wide

kubectl --context kind-k8s-lab \
  -n kube-system get endpointslices \
  -l kubernetes.io/service-name=kube-dns -o yaml
```

Kind mặc định thường có Deployment `coredns` và Service `kube-dns`. Cluster tùy biến có thể dùng tên/triển khai khác; không kết luận DNS lỗi chỉ vì một tên Deployment không tồn tại khi chưa xem danh sách thành phần.

Khi DNS thực sự có vấn đề, có thể đọc log (lệnh chỉ đọc):

```bash
kubectl --context kind-k8s-lab \
  -n kube-system logs deployment/coredns --tail=100
```

Nguyên nhân DNS thường gặp:

- CoreDNS Pod không Ready hoặc Service DNS không có backend.
- `dnsPolicy`/`dnsConfig` của Pod khác cấu hình ClusterFirst dự kiến.
- Sai namespace hoặc cluster domain.
- CNI/NetworkPolicy chặn kết nối UDP hoặc TCP port 53 đến DNS Service.
- CoreDNS không đồng bộ được dữ liệu từ Kubernetes API.
- Pod không có mạng hoặc Node bị NotReady.

Không dùng thao tác restart CoreDNS, sửa ConfigMap DNS hoặc đổi public resolver làm bước đầu khi chưa có bằng chứng.

## 14. Bảng phân biệt các đường kiểm thử

| Phép thử | Nó chứng minh | Nó **không** chứng minh |
| --- | --- | --- |
| `kubectl cluster-info` | API reachable qua context/chứng thực đã chọn | Node/Pod networking tốt |
| `kubectl get nodes`, Ready | Node báo sẵn sàng | Service và ứng dụng khỏe |
| `cat /etc/resolv.conf` | Pod đã được cấu hình nameserver/search | CoreDNS thực sự trả lời |
| `nslookup web` | DNS Service discovery hoạt động | Backend HTTP sẵn sàng |
| `wget http://<ClusterIP>:80` | Đường Service/dataplane + HTTP | DNS tên web đúng |
| `wget http://web/` | DNS + Service + HTTP end-to-end từ client Pod | Tất cả backend đều phục vụ tốt ở mọi thời điểm |
| `wget http://<PodIP>:80` | Kết nối trực tiếp tới Pod cụ thể | Service/DNS hoạt động |
| `port-forward service/web` | Có thể mở tunnel tới backend được chọn | ClusterIP dataplane được kiểm chứng |
| Pod IP trên Node khác | Connectivity cross-node nếu xác minh Node | NetworkPolicy enforcement an toàn |

Một phép thử thành công chỉ cho phép kết luận về **đường đi đã được thử**, không phải toàn bộ cluster. Đây là nguyên tắc cốt lõi khi troubleshooting Kubernetes.

## 15. Runbook khi một checkpoint thất bại

### 15.1. Tạo cluster lỗi

| Triệu chứng | Nguồn kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Docker daemon không chạy | `docker info` | Khôi phục Docker và quyền kết nối daemon |
| Không pull được kind node image | Registry, DNS host, proxy | Dùng mirror/cấu hình mạng được phép |
| Node container khởi tạo lỗi | CPU/RAM/disk, Docker logs | Khôi phục tài nguyên host, giảm số worker nếu cần |
| Context không có trong kubeconfig | `kubectl config get-contexts` | Xác minh kind tạo đúng tên, kubeconfig được cập nhật |
| API không phản hồi | `cluster-info`, kind/Docker | Xem API/host, không chuyển sang cluster khác |

Nếu không tạo được cụm, dừng và ghi **BLOCKED**; không tự báo đã kiểm thử DNS hay CNI.

### 15.2. Node NotReady

```bash
kubectl --context kind-k8s-lab get nodes -o wide
kubectl --context kind-k8s-lab describe node <node-name>

kubectl --context kind-k8s-lab \
  -n kube-system get pods -o wide
```

Quan sát `Ready`/`NetworkUnavailable`, Event và tình trạng Pod mạng. Phân biệt `Ready=False` (Node báo lỗi) với `Ready=Unknown` (control plane không có cập nhật tin cậy). Áp lực Docker host có thể ảnh hưởng nhiều Node kind cùng lúc.

### 15.3. Pod Pending hoặc chưa Ready

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo describe deployment web

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -o wide

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get events --sort-by=.metadata.creationTimestamp
```

- `FailedScheduling`: kiểm tra resources, Node taints, topology spread.
- `ImagePullBackOff`: registry/image, không vội sửa DNS trong Pod.
- `CrashLoopBackOff`: logs Nginx/container runtime.
- `Readiness probe failed`: port/path, ứng dụng hoặc Node networking.

### 15.4. DNS thất bại

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- cat /etc/resolv.conf

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo exec pod/netcheck -- nslookup web

kubectl --context kind-k8s-lab \
  -n kube-system get service kube-dns

kubectl --context kind-k8s-lab \
  -n kube-system get endpointslices \
  -l kubernetes.io/service-name=kube-dns
```

Nếu `web` không giải được nhưng FQDN giải được, xem `search`/`dnsPolicy`. Nếu cả hai không giải được, kiểm tra DNS Service, Pod CoreDNS, API sync, UDP/TCP 53 và CNI. Nếu `nslookup` thành công nhưng HTTP thất bại, chuyển sang Service/EndpointSlice/application thay vì tiếp tục quy lỗi DNS.

### 15.5. DNS đúng nhưng HTTP hoặc cross-node lỗi

```bash
kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get service web -o yaml

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get endpointslices \
  -l kubernetes.io/service-name=web -o yaml

kubectl --context kind-k8s-lab \
  -n k8s-lab-demo get pods -l app=lab-web -o wide
```

| Tình huống | Ưu tiên chẩn đoán |
| --- | --- |
| EndpointSlice không có backend Ready | Service selector, Pod labels, Pod readiness |
| EndpointSlice có backend nhưng ClusterIP lỗi | `port/targetPort`, app listen, dataplane |
| Pod IP trực tiếp chạy, Service IP lỗi | Service/dataplane/targetPort |
| DNS tên web lỗi, ClusterIP HTTP chạy | DNS nameserver/search/cluster domain |
| Cùng Node giao tiếp được, khác Node lỗi | CNI route, Docker networking, Node-to-Node, firewall |
| Chỉ port-forward chạy | Đường tunnel khác Service dataplane; chưa đủ kết luận |
| Kết quả không ổn định | Readiness thay đổi, restart, endpoint hội tụ, app behavior |

Không tự gỡ taint NotReady, restart CoreDNS/kube-proxy hoặc sửa CNI khi chưa phân loại lỗi. Khắc phục ở **tầng có bằng chứng lỗi**.

### 15.6. Cảnh báo về NetworkPolicy

CNI mặc định trong một số phiên bản/thiết lập kind **không enforcement NetworkPolicy**. Việc tạo NetworkPolicy thành công chỉ chứng minh API nhận object, không bảo đảm lưu lượng đã bị chặn. Vì vậy bài lab này kiểm tra **connectivity cơ bản**, không tuyên bố đánh giá khả năng cô lập mạng. Muốn kiểm thử NetworkPolicy phải dùng CNI có hỗ trợ và môi trường riêng với kế hoạch thử nghiệm phù hợp.

## 16. Biên bản xác minh và tiêu chí đạt

| Mã | Kết quả cần ghi | Tiêu chí PASS |
| --- | --- | --- |
| A | `kind get clusters`, `kubectl config get-contexts` | Có đúng `k8s-lab` và `kind-k8s-lab` |
| B1 | `get nodes -o wide` | Một control-plane + hai worker, ba Node Ready |
| B2 | `get pods -n kube-system`, `get svc kube-dns` | Thành phần DNS và mạng cần thiết Ready |
| C | Deployment/Pod status | `web` 2/2 Ready, có Pod IP/Node |
| D1 | Service và EndpointSlice | ClusterIP và hai endpoint sẵn sàng |
| D2 | `nslookup web`, `nslookup FQDN` | Phân giải ra đúng Service ClusterIP |
| E | HTTP `wget http://web/` | Nhận HTML Nginx từ trong cluster |
| E2 | HTTP tới ClusterIP trực tiếp | Thành công, không cần DNS |
| F | HTTP tới Pod IP khác Node | Thành công và có bằng chứng hai Node khác nhau |

Mẫu ghi nhận:

```text
Cluster name:
Context:
Kubernetes/kind/kubectl versions:
Nodes (names/roles/Ready):
CoreDNS Ready:
web deployment replicas Ready:
web Pod A -> Node / Pod IP:
web Pod B -> Node / Pod IP:
netcheck -> Node / Pod IP:
web Service ClusterIP:
web EndpointSlice ready addresses:
DNS short/FQDN results:
HTTP via DNS:
HTTP via ClusterIP:
HTTP cross-node direct Pod IP:
Failed checks / diagnostics:
Cleanup status:
```

Chỉ đánh dấu **PASS** khi có kết quả thật. Nếu chưa được chạy hoặc bị giới hạn quyền/tài nguyên, ghi **NOT TESTED** hoặc **BLOCKED**; IP minh họa không được coi là bằng chứng.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `kubectl --context kind-k8s-lab` an toàn hơn việc dựa vào `current-context` khi máy có nhiều cluster?
2. `Node Ready=True` có bảo đảm scheduler đặt mọi Pod lên Node được không? Những điều kiện nào còn ngăn cản?
3. Vì sao thay Pod web cũ bằng Pod mới không bắt buộc client sửa `http://web`?
4. `nslookup web` thành công nhưng `wget http://web` lỗi: ba đối tượng bạn sẽ kiểm tra tiếp là gì?
5. Phép thử `wget http://<PodIP>:80` phân biệt lỗi Service và CNI như thế nào?
6. Cần ghi lại thông tin gì để chứng minh một yêu cầu HTTP là **cross-node**?
7. Tại sao `kubectl port-forward service/web` không thay thế phép thử Service ClusterIP?
8. Tại sao không nên thay public DNS vào `/etc/resolv.conf` để sửa tên `*.svc.cluster.local`?
9. Nếu có EndpointSlice nhưng endpoint `ready=false`, nên ưu tiên CoreDNS hay readiness/app?
10. Việc tạo NetworkPolicy API thành công có bảo đảm CNI đang thực thi chính sách không?

Kết quả tốt cần gắn câu trả lời với **bằng chứng** và nêu đúng tầng lỗi: context/API, Node/CNI, Service/dataplane, DNS hay ứng dụng.

## 18. Dọn dẹp an toàn

### Giữ cluster để làm bài tiếp theo

Nếu muốn tái sử dụng cụm kind cho Deployment/RBAC/storage ở các bài khác, chỉ xóa namespace lab **khi chắc chắn chính bạn tạo và quản lý**:

```bash
kubectl --context kind-k8s-lab \
  delete namespace k8s-lab-demo
```

Không xóa `kube-system` hoặc thay đổi Pod hệ thống để dọn lab.

### Xóa toàn bộ cluster lab

Trước khi xóa, kiểm tra lại tên cụm và xác nhận không có dữ liệu cần giữ:

```bash
kind get clusters
kubectl config get-contexts
```

**Chỉ khi `k8s-lab` chắc chắn là cụm do chính bạn tạo cho lab:**

```bash
kind delete cluster --name k8s-lab
```

Thao tác xóa cluster làm mất trạng thái/tài nguyên Kubernetes trong các Node container liên quan. Sau cleanup:

```bash
kind get clusters
kubectl config get-contexts
kubectl config current-context
```

Nếu trước lab có context khác, chọn lại bằng tên đã ghi trước khi tạo:

```bash
# Thay placeholder bằng tên context cũ đã xác minh
kubectl config use-context <context-truoc-lab>
```

`use-context` thay đổi mặc định trong kubeconfig. **Không** chọn một context production chỉ vì tên trông quen thuộc.

## Kết luận

Một cụm Kubernetes dùng được để học không chỉ là cluster có API server phản hồi. Bài thực hành được coi là hoàn chỉnh khi bạn đã kiểm chứng **context đúng, Node Ready, hệ thống DNS sẵn sàng, Service có backend, DNS phân giải và kết nối Pod-to-Pod/Pod-to-Service hoạt động thực tế**.

Trình tự nhớ lâu nhất là **kiểm tra context → Node/CNI → Pod/EndpointSlice → DNS → Service HTTP → cross-node Pod IP**. Mỗi bước trả lời một câu hỏi khác nhau, giúp tránh nhầm lỗi kubeconfig với lỗi mạng, nhầm DNS với Service selector hay nhầm Service dataplane với readiness của ứng dụng. Đây là nền tảng để vận hành Kubernetes theo trạng thái mong muốn một cách an toàn.

### Tài liệu chính thức

- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [kind — Configuration](https://kind.sigs.k8s.io/docs/user/configuration/)
- [Kubernetes — Organizing Cluster Access with kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/)
- [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/)
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
