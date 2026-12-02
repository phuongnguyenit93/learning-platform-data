# Kiểm chứng mạng Pod, DNS và lưu trữ sau khi khởi tạo

Một cụm Kubernetes có thể báo các node ở trạng thái `Ready` nhưng ứng dụng vẫn không liên lạc được với nhau, không phân giải được tên Service hoặc không gắn được ổ lưu trữ. Lý do là **node sẵn sàng chỉ chứng minh một phần** của hệ thống: đường truyền giữa Pod, dịch vụ DNS, cơ chế định tuyến Service và trình điều khiển lưu trữ còn có các phụ thuộc riêng.

Sau khi tạo cluster bằng kubeadm, công cụ chạy Kubernetes tại máy cá nhân hoặc dịch vụ Kubernetes được quản lý, ta cần **kiểm chứng bằng workload thực tế** trước khi triển khai ứng dụng có người dùng. Bài học trong chương **Thiết lập cụm** hướng dẫn một quy trình có thể lặp lại, dùng công cụ `kubectl` để kiểm tra từ Pod networking, Service, DNS đến PersistentVolumeClaim (PVC). Đây là bước nền để tiếp tục học Deployment, networking, storage, scheduling, RBAC, autoscaling, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn**.

## 1. Mục tiêu và tiêu chí nghiệm thu

Hoàn thành bài học, bạn sẽ:

1. Xác nhận cluster đang dùng là cluster dự định kiểm thử và node đủ điều kiện chạy Pod.
2. Chạy được các Pod thử nghiệm, xác minh chúng giao tiếp với nhau qua **Pod IP**.
3. Truy cập được ứng dụng qua **Service ClusterIP** và nhận diện đúng EndpointSlice.
4. Phân giải được tên DNS của Service trong cùng namespace và ở namespace khác.
5. Tạo được PVC và Pod sử dụng volume; ghi file rồi xóa, tạo lại Pod để xác minh dữ liệu được giữ trên volume.
6. Phân biệt lỗi scheduling, CNI, Service, CoreDNS, NetworkPolicy và CSI/storage qua triệu chứng và sự kiện.

**Tiêu chí PASS có điều kiện:** mỗi phép thử cần có đầu ra quan sát được. Với môi trường không có StorageClass hoặc bộ cấp phát volume, phần thử PVC có thể phải dừng ở trạng thái **BLOCKED — thiếu hạ tầng lưu trữ**; không được báo PASS chỉ vì YAML hợp lệ. Tương tự, muốn xác nhận **Pod-to-Pod xuyên node**, thực tế phải đặt được client và server trên **hai node khác nhau**.

### Bản đồ phụ thuộc

~~~mermaid
flowchart TD
    A["Cluster API và Node Ready"] --> B["CNI cấp IP và kết nối Pod"]
    B --> C["Pod-to-Pod bằng IP"]
    C --> D["Service → EndpointSlice → Pod"]
    B --> E["Pod truy cập CoreDNS"]
    E --> F["DNS tên Service"]
    D --> G["Ứng dụng truy cập qua tên Service"]
    F --> G
    A --> H["StorageClass / CSI / PV"]
    H --> I["PVC Bound và Pod mount được"]
    I --> J["Ghi, đọc, tạo lại Pod và đọc lại"]
~~~

Sơ đồ thể hiện các phụ thuộc logic thường gặp. Trên cluster thực, Service có thể do kube-proxy hoặc data plane khác (ví dụ eBPF) cung cấp; tên thành phần mạng cụ thể phụ thuộc bản phân phối. Vì vậy, **không coi sự hiện diện của một DaemonSet có tên cố định là điều kiện PASS chung**.

## 2. Chuẩn bị: phạm vi kiểm thử và quyền truy cập

Cần có:

- `kubectl` đã cấu hình kubeconfig trỏ tới cluster cần nghiệm thu.
- Quyền tạo/xóa Pod, Deployment, Service và PVC trong một namespace thử nghiệm.
- Quyền đọc node và một số tài nguyên hạ tầng, nếu cần chẩn đoán; cluster hạn chế RBAC có thể không cho xem `kube-system` hoặc StorageClass.
- Ít nhất **một node có thể chạy workload**; cần từ **hai node phù hợp** trở lên nếu muốn kiểm chứng lưu lượng qua các node khác nhau.
- Đường tải được image thử nghiệm `nginx:1.27-alpine` và `busybox:1.36` từ registry, hoặc image mirror tương đương nếu môi trường không có Internet.

Ví dụ sử dụng namespace `cluster-verify`, được tạo riêng cho bài thử. **Đừng xóa namespace đã có tài nguyên của người khác.** Các lệnh bên dưới giả định namespace này chưa tồn tại.

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespaces
kubectl create namespace cluster-verify
~~~

Nếu lệnh trả `Forbidden`, đó là thông tin về **RBAC**, không nhất thiết là lỗi mạng. Hãy dùng quyền thử nghiệm được cấp thay vì tăng quyền cluster tùy tiện.

Một kiểm tra quyền sơ bộ:

~~~bash
kubectl auth can-i create pods -n cluster-verify
kubectl auth can-i create services -n cluster-verify
kubectl auth can-i create persistentvolumeclaims -n cluster-verify
kubectl auth can-i get nodes
~~~

Giá trị `yes` cho biết quyền tương ứng trong ngữ cảnh hiện tại. `no` cần được xử lý bằng quy trình cấp quyền phù hợp trước khi chạy bài thử; không đổi RoleBinding/ClusterRoleBinding trong bài này.

### 2.1. Kiểm tra node và các Pod hạ tầng

~~~bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get services
~~~

Thay `NODE_NAME` bằng tên node từ `kubectl get nodes`. Cần phân biệt:

| Dấu hiệu | Ý nghĩa | Hướng kiểm tra |
| --- | --- | --- |
| Node `Ready` | Kubelet và các điều kiện thiết yếu để tham gia cluster đang được báo là sẵn sàng | Chưa đủ chứng minh Pod nối mạng, DNS hoặc volume hoạt động |
| Node `NotReady` / `Unknown` | Node hoặc đường liên lạc/control plane có vấn đề | Xem `Conditions`, kubelet, container runtime, CNI và sự kiện của node |
| Pod mạng trong `kube-system` gặp lỗi | Có thể ảnh hưởng cấp Pod IP và định tuyến | Nhận diện CNI thực tế (Calico, Cilium, Flannel hoặc giải pháp khác), xem log và Events có quyền |
| Pod DNS lỗi hoặc không ready | Có thể ảnh hưởng phân giải Service name | Xác định Deployment/Pod DNS thật trên cluster và kiểm tra Service DNS |
| `Forbidden` khi xem `kube-system` | Thiếu quyền đọc tài nguyên hệ thống | Ghi nhận giới hạn quan sát; tiếp tục với bài thử chức năng trong namespace được cấp quyền |

Một số bản phân phối dùng cơ chế mạng tích hợp hoặc không triển khai kube-proxy theo cách truyền thống. Hãy kiểm tra theo **hành vi mạng** rồi mới suy ra thành phần gây lỗi.

## 3. Tạo bộ workload kiểm chứng

Ta cần một web server để nhận kết nối, một Service cung cấp endpoint ổn định và một Pod client để gọi các địa chỉ từ **bên trong cluster**. Tạo file cục bộ tên `network-check.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: net-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: net-web
  template:
    metadata:
      labels:
        app: net-web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: net-web
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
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
  name: net-web
spec:
  type: ClusterIP
  selector:
    app: net-web
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: net-client
  labels:
    app: net-client
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          memory: 64Mi
~~~

Ý nghĩa:

- Deployment duy trì **hai** Pod web; việc phân bố chúng lên nhiều node được **ưu tiên**, không được bảo đảm, vì `ScheduleAnyway` không chặn scheduling.
- Service `net-web` chọn các Pod có nhãn `app: net-web`, không phụ thuộc tên Pod cụ thể.
- Readiness probe giúp tránh gửi lưu lượng tới web container chưa sẵn sàng.
- Pod `net-client` có các tiện ích `nslookup` và `wget` của BusyBox để thử DNS/HTTP ngay trong mạng Pod.
- Tất cả tài nguyên thuộc namespace `cluster-verify` do lệnh `kubectl -n` chỉ định; không đưa `metadata.namespace` vào manifest để thuận tiện đọc ví dụ.

Áp dụng và quan sát:

~~~bash
kubectl -n cluster-verify apply -f network-check.yaml
kubectl -n cluster-verify rollout status deployment/net-web --timeout=180s
kubectl -n cluster-verify wait --for=condition=Ready pod/net-client --timeout=180s
kubectl -n cluster-verify get pods -o wide
kubectl -n cluster-verify get deployment,service
~~~

**PASS bước khởi tạo workload:** có hai Pod `net-web` ở trạng thái `Running` và `Ready`, Pod `net-client` cũng sẵn sàng, mỗi Pod có IP và được gán một Node. Nếu không đạt, chưa chuyển sang phép thử networking:

~~~bash
kubectl -n cluster-verify describe deployment net-web
kubectl -n cluster-verify describe pod net-client
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
~~~

| Triệu chứng | Nguyên nhân thường gặp | Việc cần làm |
| --- | --- | --- |
| `Pending` với `FailedScheduling` | Node thiếu CPU/RAM requests, taint, quota, selector/topology | Xem Events và điều kiện Node; không kết luận CNI lỗi khi Pod chưa được xếp node |
| `ContainerCreating` kéo dài | CNI chưa cấp mạng, image/volume đang xử lý hoặc sandbox không tạo được | `describe pod` để phân biệt `FailedCreatePodSandBox` với pull image |
| `ImagePullBackOff` | Registry/image/tag, DNS hoặc mạng tới registry, quyền kéo image | Xác minh đường tải image; thay bằng mirror cho môi trường bị chặn registry |
| `Running` nhưng `0/1 Ready` | Readiness probe lỗi, web chưa phục vụ trên cổng 80 | Kiểm tra `describe pod` và log container |

## 4. Kiểm chứng Pod IP và kết nối trực tiếp

### 4.1. Đọc địa chỉ IP và vị trí Pod

~~~bash
kubectl -n cluster-verify get pods -o wide
kubectl -n cluster-verify get pods -l app=net-web -o wide
kubectl -n cluster-verify get pod net-client -o wide
~~~

Trong kết quả, tìm cột:

- **IP**: địa chỉ Pod được cấp bởi mạng cluster; có thể là IPv4, IPv6 hoặc kết hợp tùy cấu hình.
- **NODE**: node đang chạy Pod; dùng để chứng minh phép thử là cùng node hay xuyên node.
- **READY**: cho biết container có sẵn sàng nhận lưu lượng hay không.

Chọn IP thực của **một Pod web ready** và thay `POD_IP` trong lệnh sau:

~~~bash
kubectl -n cluster-verify exec net-client -- wget -qO- http://POD_IP:80/
~~~

Kết quả kỳ vọng là nội dung HTML của trang mặc định NGINX và exit code 0. Lệnh chạy **từ net-client bên trong cluster**, vì Pod IP thường không thể được định tuyến trực tiếp từ laptop hoặc mạng công cộng.

**PASS Pod-to-Pod:** từ Pod client, có thể mở kết nối TCP cổng 80 tới Pod web và nhận HTTP response. Phép thử có ý nghĩa hơn dùng `ping` đơn thuần: ICMP có thể bị chặn dù lưu lượng TCP ứng dụng hoạt động.

### 4.2. Phân biệt cùng node và xuyên node

Đối chiếu cột `NODE` của `net-client` và Pod web được gọi:

- **Khác node:** phép thử xác nhận đường truyền Pod-to-Pod xuyên các node đó hoạt động với giao thức/cổng đang kiểm tra.
- **Cùng node:** chỉ xác nhận kết nối trong phạm vi node tương ứng; **chưa đủ** để kết luận tuyến overlay/underlay xuyên node hoạt động.

Nếu cluster có nhiều worker nhưng scheduler xếp tất cả Pod ở cùng một node, có thể kiểm thử bổ sung bằng một Pod client khác với `nodeSelector` chỉ tới node **khác** nơi có Pod web. Ví dụ sau là **mẫu cần thay** tên node theo `kubectl get nodes --show-labels`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-client-other-node
spec:
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_ACTUAL_NODE_LABEL
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Tạo Pod từ mẫu này chỉ sau khi thay `REPLACE_WITH_ACTUAL_NODE_LABEL` bằng **giá trị label `kubernetes.io/hostname` thực tế** của node được chọn. Nếu node đó có taint hoặc không đủ tài nguyên, Pod có thể `Pending`; không gỡ taint bảo vệ node chỉ để làm cho bài thử chạy. Khi Pod bổ sung ready, gọi tới Pod IP của một web Pod trên node khác:

~~~bash
kubectl -n cluster-verify exec net-client-other-node -- wget -qO- http://POD_IP:80/
~~~

Không có node thứ hai thì đánh dấu `NOT TESTED: cross-node`; tuyệt đối không suy ra PASS từ phép thử cùng node.

### 4.3. Khám phá lỗi đường truyền

Nếu `wget` tới IP trực tiếp bị timeout, refused hoặc no route:

1. Xác nhận IP đúng và Pod đích `Ready`; kiểm tra NGINX có nghe cổng 80.
2. Kiểm tra client và server nằm ở node nào; chỉ phép thử xuyên node mới liên quan trực tiếp đến đường truyền giữa hai node.
3. Kiểm tra NetworkPolicy trong cả namespace nguồn và đích; policy có thể chặn ingress hoặc egress.
4. Xem Events của Pod và các tác nhân CNI thực tế trên node; lỗi tạo sandbox/cấp Pod IP khác với lỗi HTTP của ứng dụng.
5. Nếu lỗi chỉ xuất hiện với gói lớn, cân nhắc MTU, encapsulation và đường truyền underlay; phép thử HTTP trang nhỏ chưa khẳng định mọi kích cỡ gói hoạt động.

~~~bash
kubectl -n cluster-verify get networkpolicies
kubectl -n cluster-verify describe pod net-client
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

**Không giả định mọi CNI đều thực thi NetworkPolicy.** Kubernetes định nghĩa tài nguyên NetworkPolicy, còn việc áp dụng chính sách phụ thuộc khả năng của network plugin và cấu hình triển khai.

## 5. Kiểm chứng Service ClusterIP

Pod IP không được thiết kế làm địa chỉ cố định cho ứng dụng khác sử dụng lâu dài: Pod thay thế thường có IP khác. **Service** cung cấp một địa chỉ ảo và tên truy cập ổn định cho nhóm Pod do selector chọn.

~~~bash
kubectl -n cluster-verify get service net-web -o wide
kubectl -n cluster-verify describe service net-web
kubectl -n cluster-verify get endpointslices -l kubernetes.io/service-name=net-web
kubectl -n cluster-verify get pods -l app=net-web --show-labels -o wide
~~~

Đối chiếu:

1. `Service.spec.selector` là `app: net-web`.
2. Nhãn của các Pod web khớp selector.
3. EndpointSlice có địa chỉ Pod tương ứng và tình trạng endpoint phản ánh readiness của các Pod.
4. Service có `CLUSTER-IP` và cổng 80. Với cluster hỗ trợ dual-stack, có thể có nhiều IP/family; dùng địa chỉ thực tế được cấp.

Thay `SERVICE_CLUSTER_IP` bằng ClusterIP ghi trong kết quả:

~~~bash
kubectl -n cluster-verify exec net-client -- wget -qO- http://SERVICE_CLUSTER_IP:80/
~~~

**PASS Service:** kết nối qua ClusterIP trả HTTP response như kết nối Pod IP, và có endpoint phù hợp với Pod ready.

### 5.1. Nếu Pod IP hoạt động nhưng ClusterIP không hoạt động

Đây là dấu hiệu giá trị để khoanh vùng:

- **Selector không khớp** → Service có thể không có endpoint; sửa nhãn/selector hợp lệ.
- **Pod không ready** → endpoint không sẵn sàng nhận lưu lượng thông thường.
- **EndpointSlice đúng, ClusterIP vẫn lỗi** → kiểm tra data plane triển khai Service (kube-proxy hoặc giải pháp thay thế), routing, NetworkPolicy và node nơi client chạy.
- **Service port khác targetPort** → xác nhận mapping cổng đúng với cổng ứng dụng thực sự nghe.

Không vội kết luận “DNS hỏng” khi gọi **trực tiếp ClusterIP** đã thất bại: thử nghiệm bằng IP không sử dụng tên DNS.

## 6. Kiểm chứng DNS nội bộ

DNS của cluster giúp Pod tìm Service bằng tên. Với `dnsPolicy: ClusterFirst` (mặc định với Pod thông thường), tên Service ngắn có thể được giải quyết dựa trên DNS search suffix của namespace.

### 6.1. Kiểm tra cấu hình resolver trong Pod

~~~bash
kubectl -n cluster-verify exec net-client -- cat /etc/resolv.conf
kubectl -n cluster-verify exec net-client -- nslookup kubernetes.default.svc
kubectl -n cluster-verify exec net-client -- nslookup net-web
kubectl -n cluster-verify exec net-client -- nslookup net-web.cluster-verify.svc
~~~

Các điểm cần quan sát:

- `nameserver` trỏ về DNS server mà Pod được cấu hình sử dụng; trên cluster phổ biến đây là Service IP của DNS.
- `search` thường có các hậu tố theo namespace và domain cluster.
- `nslookup kubernetes.default.svc` nên trả về địa chỉ của Service `kubernetes` trong namespace `default` khi DNS cluster hoạt động bình thường.
- `nslookup net-web` trong **cùng namespace** nên tìm được Service `net-web`.
- `net-web.cluster-verify.svc` cho thấy cách gọi Service kèm namespace; hậu tố domain đầy đủ phụ thuộc cấu hình cluster.

Tên FQDN thường được mô tả dưới dạng `net-web.cluster-verify.svc.cluster.local`, nhưng **`cluster.local` chỉ là domain mặc định phổ biến, không phải giá trị bắt buộc**. Hãy xem `/etc/resolv.conf` hoặc cấu hình CoreDNS của cluster trước khi khẳng định domain. Tương tự, cluster có thể cấu hình DNS khác CoreDNS.

### 6.2. Kiểm chứng DNS và kết nối ứng dụng cùng lúc

~~~bash
kubectl -n cluster-verify exec net-client -- wget -qO- http://net-web:80/
kubectl -n cluster-verify exec net-client -- wget -qO- http://net-web.cluster-verify.svc:80/
~~~

**PASS DNS + Service:** `nslookup` phân giải được tên và `wget` dùng **tên** nhận được response. Khi `nslookup` trả IP nhưng `wget` lỗi, cần phân biệt lỗi kết nối tới Service, port, endpoint hoặc ứng dụng với lỗi phân giải.

### 6.3. Kiểm tra dịch vụ DNS của cluster khi cần

Với nhiều cluster Kubernetes mặc định, Service DNS có tên `kube-dns` dù triển khai hiện thực bằng CoreDNS:

~~~bash
kubectl -n kube-system get service kube-dns
kubectl -n kube-system get deployments
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get events --sort-by=.lastTimestamp
~~~

Không nên gán cứng tên Deployment hay label Pod DNS cho mọi bản phân phối. Nếu Service `kube-dns` không tồn tại, cần xác định **giải pháp DNS thật** qua tài liệu cấu hình cluster và Pod resolver; không tự tạo Service mới để “sửa” mà chưa hiểu cấu trúc hiện hành.

| Triệu chứng | Phép thử phân biệt | Khả năng cần điều tra |
| --- | --- | --- |
| `nslookup net-web` không được, gọi ClusterIP thành công | Gọi `nslookup kubernetes.default.svc` | DNS server, DNS search path, DNS policy, network đến DNS |
| `nslookup kubernetes.default.svc` cũng timeout | Xem resolver và Pod/Service DNS | DNS Pod chưa ready, Service/data plane, policy chặn UDP/TCP 53 |
| `nslookup` trả `NXDOMAIN` cho tên ngắn | Thử tên có namespace và xem `search` | Sai namespace, sai tên Service, search suffix hoặc cluster domain |
| Tên phân giải đúng, HTTP thất bại | Gọi ClusterIP/Pod IP, xem EndpointSlice | Mạng, NetworkPolicy, Service/endpoint hoặc ứng dụng |
| Chỉ Pod chạy `hostNetwork` hoặc đặt `dnsPolicy` riêng bị lỗi | So sánh `spec.dnsPolicy` và `/etc/resolv.conf` | Cấu hình DNS của Pod khác mặc định; với hostNetwork thường cần `ClusterFirstWithHostNet` nếu muốn DNS cluster |

DNS đôi khi trả bản ghi từ cache; một truy vấn thành công tại một thời điểm chưa chứng minh các kết nối được định tuyến đúng sau rollout. Kiểm tra DNS **và** HTTP, đặc biệt khi xử lý lỗi phát sinh không liên tục.

## 7. Kiểm chứng lưu trữ: StorageClass, PVC và dữ liệu sau khi thay Pod

Pod chạy được chưa chứng minh cluster có **persistent storage**. Hệ thống lưu trữ thường dựa trên:

- **StorageClass:** mô tả lớp và thông số cấp phát lưu trữ; có thể đánh dấu mặc định.
- **CSI driver/provisioner:** tích hợp Kubernetes với hệ thống lưu trữ; tên và khả năng phụ thuộc hạ tầng.
- **PersistentVolume (PV):** tài nguyên đại diện dung lượng lưu trữ đã cấp hoặc được tạo sẵn.
- **PersistentVolumeClaim (PVC):** yêu cầu của ứng dụng về dung lượng, access mode và lớp lưu trữ.
- **Pod volume mount:** cách container truy cập dữ liệu qua PVC.

Phần này xác nhận **persistence qua vòng đời Pod**, không xác nhận dữ liệu an toàn khi cả thiết bị lưu trữ hỏng, khi mất zone hoặc khi PVC bị xóa. Những mức bảo đảm đó cần thiết kế replication, snapshot và backup riêng.

### 7.1. Khảo sát khả năng cấp phát

~~~bash
kubectl get storageclass
kubectl get csidrivers
kubectl -n cluster-verify get pvc
kubectl get persistentvolumes
~~~

Hãy xác định:

1. Có StorageClass dùng được không? Có StorageClass mặc định hay không (thường thể hiện bằng đánh dấu `(default)` trong đầu ra)?
2. Provisioner của StorageClass có hoạt động và hỗ trợ cluster/node hiện tại không?
3. Có VolumeBindingMode `Immediate` hay `WaitForFirstConsumer`? Với loại sau, PVC có thể chờ tới khi Pod tiêu thụ volume mới được provision/bind; **PVC Pending trước khi có Pod chưa chắc là lỗi**.
4. Có chính sách dung lượng, quota hoặc giới hạn access mode nào ảnh hưởng việc tạo volume không?

Nếu không có StorageClass hoặc thiếu quyền đọc cluster-scoped resources, hãy ghi nhận đây là **giới hạn hạ tầng/quyền truy cập**. Có thể cần PV được tạo sẵn hoặc lớp lưu trữ do quản trị viên cung cấp. **Không tự cài một CSI driver ngẫu nhiên lên cluster production** chỉ để vượt qua bài kiểm thử.

### 7.2. Tạo PVC và Pod ghi dữ liệu

Ví dụ giả định cluster đã có **StorageClass mặc định** hỗ trợ cấp phát PVC dạng `ReadWriteOnce` với dung lượng 1Gi. Tạo file `storage-check.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: verify-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: storage-check
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: persistent-data
          mountPath: /data
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: verify-data
~~~

Nếu **không có StorageClass mặc định nhưng có một lớp lưu trữ phù hợp**, thêm `storageClassName: TEN_STORAGE_CLASS` vào phần `spec` của PVC **trước khi apply**, với giá trị lấy từ `kubectl get storageclass`. Nếu không có lớp phù hợp hoặc PV thủ công, cần dừng và đánh dấu **BLOCKED: storage provisioning**. Không dùng `storageClassName: ""` trừ khi bạn chủ đích yêu cầu PVC chỉ bind với PV phù hợp đã tồn tại.

~~~bash
kubectl -n cluster-verify apply -f storage-check.yaml
kubectl -n cluster-verify get pvc,pods -o wide
kubectl -n cluster-verify describe pvc verify-data
kubectl -n cluster-verify describe pod storage-check
kubectl -n cluster-verify wait --for=condition=Ready pod/storage-check --timeout=180s
~~~

**PASS cấp phát/mount:** PVC có trạng thái `Bound` và Pod `storage-check` có trạng thái `Ready`; volume được mount tại `/data`. Với StorageClass `WaitForFirstConsumer`, việc Pod được scheduler lựa chọn node có thể kích hoạt quá trình cấp phát volume rồi Pod mới chạy. Nếu cluster không cấp được PVC, tiếp tục xem Events; không được coi việc tạo tài nguyên PVC thành công qua API là đã cấp phát volume.

### 7.3. Ghi dữ liệu, xóa Pod, tạo lại và đọc lại

Ghi một dấu mốc thời gian **chỉ một lần**:

~~~bash
kubectl -n cluster-verify exec storage-check -- sh -c 'date -u > /data/created-at.txt; sync; cat /data/created-at.txt'
kubectl -n cluster-verify get pod storage-check -o wide
kubectl -n cluster-verify get pvc verify-data
~~~

Ghi lại kết quả trong file, ví dụ `Sun Nov 29 ... UTC 2026`. Sau đó xóa **Pod nhưng giữ PVC**:

~~~bash
kubectl -n cluster-verify delete pod storage-check
kubectl -n cluster-verify get pvc verify-data
~~~

Đợi thao tác xóa Pod hoàn tất rồi **áp dụng lại cùng manifest** để tạo Pod mới với **cùng tên nhưng UID khác**:

~~~bash
kubectl -n cluster-verify apply -f storage-check.yaml
kubectl -n cluster-verify wait --for=condition=Ready pod/storage-check --timeout=180s
kubectl -n cluster-verify exec storage-check -- cat /data/created-at.txt
kubectl -n cluster-verify get pvc verify-data
~~~

**PASS persistence:** nội dung `/data/created-at.txt` sau khi tạo lại Pod phải **giống hệt** dấu mốc đã ghi từ trước, trong khi Pod đã được tạo lại. Lệnh apply thứ hai **không tự ghi đè file**, nên kết quả chứng minh dữ liệu đến từ volume gắn lại, không phải từ quá trình khởi động container.

Đọc lại file **không** chứng minh dữ liệu sống sót sau xóa PVC hoặc mất thiết bị vật lý. Thao tác xóa PVC có thể kích hoạt xóa volume vật lý theo **reclaim policy** của PV và hành vi CSI driver, nên không thực hiện phép thử đó trên dữ liệu cần giữ.

### 7.4. Những giới hạn phải hiểu khi kết luận

| Khái niệm | Điều có thể kết luận | Điều chưa được chứng minh |
| --- | --- | --- |
| `emptyDir` | Dữ liệu có thể tồn tại qua restart container trong cùng Pod | Không bền qua việc Pod bị xóa |
| PVC `Bound` | Đã bind với PV phù hợp | Chưa chắc Pod đã mount thành công hoặc ứng dụng ghi được |
| Ghi và đọc trong một Pod | Container truy cập được volume tại thời điểm kiểm tra | Chưa chứng minh persistence qua Pod thay thế |
| Xóa và tạo lại Pod, đọc lại file | Volume giữ được dữ liệu qua vòng đời Pod trong tình huống vừa thử | Chưa chứng minh backup, replication, khả năng chịu mất node/zone |
| `ReadWriteOnce` | Volume có thể được mount read-write bởi một node tại một thời điểm theo semantics access mode | Không bảo đảm chỉ một Pod được mount; không đồng nghĩa volume đọc/ghi đồng thời trên nhiều node |
| `ReadWriteOncePod` | Khi hỗ trợ bởi CSI và phiên bản cluster phù hợp, giới hạn gắn read-write ở mức một Pod | Không đồng nghĩa driver hỗ trợ mọi loại workload hoặc mọi bản phân phối |

Nếu sau khi xóa Pod và tạo lại mà volume bị kẹt `Multi-Attach`, cần xem PVC/PV, sự kiện attach/detach, node cũ, `VolumeAttachment` (nếu có quyền), CSI controller và khả năng unmount trên node. Với local PV có `nodeAffinity`, Pod dùng volume thường phải chạy trên node chứa volume; không thể mặc định sử dụng volume đó để kiểm chứng khả năng chuyển workload giữa node.

### 7.5. Chẩn đoán PVC Pending hoặc Pod mount lỗi

~~~bash
kubectl -n cluster-verify get pvc verify-data -o wide
kubectl -n cluster-verify describe pvc verify-data
kubectl -n cluster-verify describe pod storage-check
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
kubectl get storageclass
~~~

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| PVC `Pending` và không có StorageClass mặc định | Chọn lớp lưu trữ hợp lệ hoặc nhờ quản trị viên provision PV |
| PVC `Pending` cùng cảnh báo external provisioner | CSI driver/controller, quyền, quota, backend storage, Events |
| PVC `Pending` với `WaitForFirstConsumer` | Kiểm tra đã có Pod sử dụng PVC chưa và Pod có thể được scheduler xét hay không |
| PVC `Bound` nhưng Pod `Pending` | Node affinity của PV, taints, requests, topology, khả năng attach volume |
| Pod `ContainerCreating` với `FailedMount` | Driver CSI node, mount path, quyền, secret/storage backend, sự kiện kubelet |
| Pod chạy nhưng ghi file báo `Permission denied` | UID/GID ứng dụng, `fsGroup`, securityContext và quyền filesystem của volume |
| Tạo lại Pod khác node bị `Multi-Attach` | Access mode, trạng thái attach/detach, khả năng di chuyển volume và driver |

Không giải quyết sự cố storage bằng cách xóa PVC/PV trước khi xác định loại volume và reclaim policy: đây có thể là hành động làm mất dữ liệu hoặc khiến volume khó phục hồi.

## 8. Ma trận nghiệm thu tổng hợp

Sau khi chạy các phép thử, nên lưu kết quả tối thiểu vào nhật ký nghiệm thu bằng bảng sau (điền giá trị thực tế của cluster):

| Mã | Điều cần kiểm chứng | Bằng chứng PASS | Khi không đạt |
| --- | --- | --- | --- |
| C1 | Node và workload chạy được | Node phù hợp `Ready`; hai web Pod và client Pod `Ready` | Dừng kiểm tra mạng; xem scheduling, runtime, CNI, image |
| N1 | Pod-to-Pod cùng node hoặc không xác định | `wget` tới Pod IP trả HTTP 200/nội dung NGINX | Kiểm tra Pod IP, port, chính sách mạng và CNI |
| N2 | Pod-to-Pod **xuyên node** | Client và server ở **hai node khác nhau**, `wget` tới Pod IP thành công | Ghi `NOT TESTED` nếu không sắp xếp được topology; nếu lỗi xem mạng liên node |
| S1 | Service và endpoint | Service có endpoint ready, `wget` tới ClusterIP thành công | Selector, readiness, EndpointSlice, data plane |
| D1 | DNS của cluster | `nslookup kubernetes.default.svc` thành công | Resolver, DNS Service/Pod, policy UDP/TCP 53 |
| D2 | DNS của ứng dụng | `nslookup net-web` và `wget http://net-web:80/` thành công | Tên, namespace, DNS search, Service |
| V1 | Cấp phát và mount storage | PVC `Bound`; Pod gắn PVC `Ready` | StorageClass, CSI, quota, scheduler, attach/mount |
| V2 | Dữ liệu qua Pod thay thế | Đọc lại đúng `created-at.txt` sau xóa và tạo lại Pod | PVC/PV, mount path, storage backend |

**Ba trạng thái cần ghi rõ:** `PASS` (có bằng chứng), `FAIL` (đã thử và không đạt), `NOT TESTED/BLOCKED` (chưa thử hoặc bị chặn do thiếu điều kiện/quyền). Không nên gộp `NOT TESTED` thành `PASS` vì sẽ che giấu khoảng trống nghiệm thu.

### Ví dụ nhận định từ ma trận

**Trường hợp A:** N1 PASS, N2 FAIL; S1 PASS trên client cùng node. Đây là dấu hiệu cần kiểm tra tuyến Pod giữa các node, MTU, định tuyến, firewall và cấu hình CNI. DNS chưa phải nghi phạm đầu tiên nếu Pod IP xuyên node đã lỗi.

**Trường hợp B:** N1 PASS, S1 PASS, D1 FAIL và D2 FAIL. Đường truyền IP và Service hoạt động trong phép thử đã chạy, nhưng DNS có vấn đề. Kiểm tra `/etc/resolv.conf`, DNS Service/Pod, khả năng client tới DNS IP và NetworkPolicy.

**Trường hợp C:** N1/S1/D1/D2 PASS, V1 FAIL. Mạng của workload thử nghiệm có thể vận hành nhưng cluster chưa sẵn sàng cho workload cần persistent storage. Xem StorageClass, CSI, quota, volume binding và Events.

**Trường hợp D:** V1 PASS, V2 FAIL. Việc bind/mount chưa chứng minh persistence; kiểm tra lại Pod có dùng đúng PVC, file được ghi trong volume mount, PVC không bị xóa và storage backend có duy trì dữ liệu hay không.

## 9. Khắc phục sự cố theo đường đi từ client đến ứng dụng

Khi một yêu cầu `http://net-web:80/` thất bại, đi từ các phép thử ít phụ thuộc nhất đến phép thử nhiều phụ thuộc hơn:

~~~mermaid
flowchart TD
    A["Pod client và server đều Ready?"] -->|Không| B["Pod Events, scheduler, image, kubelet"]
    A -->|Có| C["Gọi trực tiếp Pod IP:80 thành công?"]
    C -->|Không| D["Container port, Pod IP, CNI, NetworkPolicy"]
    C -->|Có| E["Gọi Service ClusterIP:80 thành công?"]
    E -->|Không| F["Selector, EndpointSlice, readiness, Service data plane"]
    E -->|Có| G["nslookup net-web thành công?"]
    G -->|Không| H["DNS search, CoreDNS/dịch vụ DNS, network policy"]
    G -->|Có| I["wget http://net-web:80/"]
    I -->|Lỗi| J["Kiểm tra timeout, kết nối, DNS cache, ứng dụng"]
    I -->|Thành công| K["Đường web nội bộ đã PASS"]
~~~

Với storage, bắt đầu theo chuỗi khác: `StorageClass → PVC → PV → scheduling/attach → mount → ghi/đọc → tạo lại Pod và đọc lại`. Đây là hai đường kiểm chứng riêng; một lỗi lưu trữ có thể giữ Pod ở `Pending` hoặc `ContainerCreating`, từ đó tạo cảm giác “mạng hỏng” dù network plugin vẫn hoạt động.

Các công cụ trọng tâm:

~~~bash
kubectl -n cluster-verify get pods -o wide
kubectl -n cluster-verify get services,endpointslices
kubectl -n cluster-verify get pvc
kubectl -n cluster-verify get events --sort-by=.lastTimestamp
kubectl -n cluster-verify describe pod net-client
kubectl -n cluster-verify describe service net-web
~~~

Khi cần đọc log của Pod web:

~~~bash
kubectl -n cluster-verify logs deployment/net-web --all-containers=true --tail=50
~~~

Lệnh đọc log theo Deployment có thể chọn một Pod đại diện. Nếu chỉ một replica lỗi, cần đọc log từng Pod theo tên cụ thể thay vì suy từ output đại diện. Nếu Events cũ đã bị dọn theo chính sách lưu sự kiện, cần xem log hệ thống và giải pháp quan sát tập trung của cluster.

## 10. Những kết luận không nên vội đưa ra

| Quan sát | Kết luận sai thường gặp | Cách kết luận đúng |
| --- | --- | --- |
| `kubectl get nodes` đều `Ready` | Mạng Pod, DNS, Service và PVC chắc chắn tốt | Chỉ xác nhận điều kiện node; phải kiểm thử từng lớp bằng workload |
| Hai Pod giao tiếp được trên cùng node | Đã xác nhận overlay/underlay xuyên node | Cần một phép thử thực sự giữa hai node |
| Gọi Pod IP được | Service và DNS đều tốt | Phải kiểm tra thêm Service ClusterIP, endpoint và tên DNS |
| `nslookup` thành công | HTTP sẽ thành công | DNS chỉ trả lời tên; TCP, NetworkPolicy, port và ứng dụng còn phải hoạt động |
| `kubectl apply` PVC thành công | Volume đã được cấp phát | Phải thấy `Bound`, Pod mount được và thực hiện ghi/đọc |
| File còn sau restart container | Dữ liệu sống qua xóa Pod | Có thể chỉ nằm trong `emptyDir`; kiểm tra với PVC qua Pod mới |
| PVC dữ liệu còn sau tạo lại Pod | Đã có backup và disaster recovery | Mới kiểm tra persistence qua Pod; còn phải kiểm tra backup/restore và failure domain |
| Pod chạy được trên một node | Pod sẽ chạy được trên node bất kỳ | Scheduling, volume topology, taint, affinity và node capacity có thể giới hạn |

## 11. Bài tập vận dụng

1. **Kiểm chứng tối thiểu:** chạy bộ workload của bài, ghi IP/node của từng Pod, kết quả HTTP qua Pod IP và ClusterIP, cùng kết quả DNS qua tên Service.
2. **Kiểm chứng nhiều node:** cố gắng chạy client và server trên node khác nhau. Nếu không được, giải thích rõ đây là vấn đề node capacity, taint/selector hay cluster chỉ có một node.
3. **Lỗi selector:** trong namespace thử nghiệm, thay `Service.spec.selector` bằng nhãn không có Pod khớp; quan sát EndpointSlice và kết quả gọi ClusterIP. Phục hồi selector rồi xác nhận Service hoạt động lại.
4. **Lỗi DNS:** so sánh `nslookup net-web` và `nslookup net-web.cluster-verify.svc`. Quan sát resolver của Pod, giải thích vì sao tên ngắn phụ thuộc namespace/search path.
5. **Lưu trữ:** tạo PVC, ghi một dấu mốc thời gian, xóa và tạo lại Pod, xác nhận dữ liệu còn. Phân biệt kết quả này với khả năng khôi phục khi PVC hoặc storage backend bị mất.
6. **Sổ nghiệm thu:** điền ma trận PASS/FAIL/BLOCKED và nêu ít nhất hai giới hạn còn chưa kiểm thử (ví dụ mất node, mất zone, dữ liệu backup, lưu lượng lớn, kết nối xuyên node).

## 12. Dọn dẹp an toàn

Sau khi đã lưu bằng chứng và xác nhận namespace `cluster-verify` chỉ chứa tài nguyên của bài thực hành, có thể xóa:

~~~bash
kubectl -n cluster-verify get all
kubectl -n cluster-verify get pvc
kubectl delete namespace cluster-verify
~~~

**Cảnh báo thực hành:** xóa namespace sẽ xóa các Pod, Service và PVC bên trong. Với một số StorageClass, xóa PVC có thể kéo theo **xóa volume bên dưới** do reclaim policy `Delete`. Chỉ dọn khi chắc chắn dữ liệu là dữ liệu thử nghiệm; không áp dụng với namespace dùng chung hoặc volume cần lưu giữ. Nếu dùng PV có policy `Retain`, một số tài nguyên lưu trữ có thể cần được xử lý riêng theo quy trình quản trị.

## Ghi nhớ

Kiểm chứng cluster sau khi khởi tạo cần đi xa hơn trạng thái `Ready` của node. Hãy kiểm tra lần lượt: **Pod khởi chạy và có IP → Pod-to-Pod bằng IP (ghi rõ cùng node hay xuyên node) → Service ClusterIP và EndpointSlice → DNS và truy cập bằng tên Service → PVC Bound, mount, ghi/đọc và đọc lại sau khi tạo Pod mới**. Với mỗi phép thử, lưu bằng chứng và phân biệt `PASS`, `FAIL`, `NOT TESTED` và `BLOCKED`. Cách nghiệm thu theo lớp giúp phát hiện đúng vị trí lỗi CNI, Service, DNS hoặc CSI trước khi đưa workload vào sử dụng và là cơ sở cho vận hành Kubernetes an toàn, có thể kiểm chứng.
