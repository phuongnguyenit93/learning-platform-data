# Mô hình địa chỉ node, Pod và Service cùng các luồng giao tiếp

> **Chương: Mạng trong cụm.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Chủ đề này giải thích các loại địa chỉ **Node IP, Pod IP, Service IP**, sự khác nhau giữa một địa chỉ đích và backend thực sự nhận gói tin, cùng đường đi của lưu lượng **nội bộ Pod, giữa node, qua Service, từ bên ngoài và ra bên ngoài cluster**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **địa chỉ node**, **địa chỉ Pod**, **ClusterIP của Service** và tên DNS; biết thành phần nào sở hữu, cấp phát và cập nhật chúng.
2. Giải thích vì sao các container trong cùng Pod chia sẻ network namespace/IP/port, giao tiếp qua `localhost`; còn hai Pod khác nhau dùng Pod IP hoặc Service.
3. Mô tả luồng **Pod → Pod** trên cùng node và giữa hai node, vai trò của **CNI**, mạng underlay/overlay, định tuyến và điều kiện thông mạng.
4. Mô tả luồng **Pod → Service → EndpointSlice → Pod backend**, phân biệt `port`, `targetPort`, `containerPort` và trạng thái readiness.
5. Mô tả các luồng **client ngoài → NodePort/LoadBalancer/Ingress/Gateway → backend** và **Pod → Internet/dịch vụ bên ngoài**, kể cả NAT khi phù hợp.
6. Đọc các biểu hiện sai khác của Service DNS, kube-proxy/dataplane, EndpointSlice, NetworkPolicy và ứng dụng chỉ bind `127.0.0.1`.
7. Thực hành triển khai Deployment/Service và kiểm tra bằng `kubectl` mà không thay đổi hạ tầng mạng cluster hoặc can thiệp vào node production.

## 1. Mô hình mạng cơ bản: ba lớp địa chỉ và một tên DNS

Kubernetes trừu tượng hóa mạng để ứng dụng không phải biết Pod chạy trên node nào. Trong cluster điển hình, ta gặp:

- **Node IP:** địa chỉ của máy worker/control-plane trong mạng hạ tầng; node có thể có `InternalIP`, `ExternalIP` hoặc nhiều giao diện.
- **Pod IP:** địa chỉ mạng dành cho một Pod cụ thể; các container thông thường trong Pod dùng chung địa chỉ đó.
- **Service IP (ClusterIP):** địa chỉ ảo ổn định tương đối của một Service; dataplane ánh xạ request tới **một trong các endpoint backend**.
- **Service DNS name:** tên tra cứu qua DNS của cluster, ví dụ `web.net-lab.svc.cluster.local`, thường trả về ClusterIP đối với Service ClusterIP thông thường.

**Điểm mấu chốt:** Node IP là địa chỉ của **máy**, Pod IP là địa chỉ của **workload instance**, ClusterIP là địa chỉ **dịch vụ logic**. Đừng dùng các loại địa chỉ này thay thế nhau.

```mermaid
flowchart LR
    A["Client Pod<br/>Pod IP: 10.244.1.10"] -->|"DNS: web.net-lab.svc"| DNS["CoreDNS / DNS của cluster"]
    DNS -->|"ClusterIP: 10.96.20.50"| A
    A -->|"TCP tới 10.96.20.50:8080"| S["Service web:8080<br/>ClusterIP ảo"]
    S -->|"Dataplane chọn endpoint"| E["EndpointSlice<br/>PodIP:80"]
    E --> B["Pod web-1<br/>10.244.1.21:80"]
    E --> C["Pod web-2<br/>10.244.2.31:80"]
    N1["Node worker-1<br/>192.168.10.11"] --- A
    N1 --- B
    N2["Node worker-2<br/>192.168.10.12"] --- C
```

**Tất cả IP trong sơ đồ chỉ là ví dụ giả định** và không phải kết quả đọc cluster thực. Sơ đồ dùng ký hiệu “Service → EndpointSlice → Pod” để mô tả **logic chọn backend**; **EndpointSlice là đối tượng dữ liệu điều khiển, không phải một máy/proxy mà gói tin phải đi xuyên qua**. Dataplane trên node hoặc eBPF xử lý chuyển tiếp gói tin dựa trên thông tin endpoint đã đồng bộ.

### 1.1 Bảng nhận diện địa chỉ

| Thuộc tính | Node IP | Pod IP | Service ClusterIP |
|---|---|---|---|
| Đại diện cho | Một node hoặc giao diện của node. | Một Pod và network namespace của nó. | Một Service logic. |
| Nơi xem | `Node.status.addresses`. | `Pod.status.podIP/podIPs`. | `Service.spec.clusterIP/clusterIPs`. |
| Ai quyết định | Hạ tầng/node cloud/provider, kubelet cập nhật trạng thái. | Thành phần network/CNI cấp phát và cấu hình theo kiến trúc cluster. | Kubernetes API/control plane cấp trong Service CIDR theo cấu hình. |
| Có thay đổi khi Pod bị thay? | Thường không liên quan vòng đời Pod, nhưng node có thể thay IP. | **Có thể đổi** khi tạo Pod mới; không coi IP Pod là định danh bền vững. | Thường giữ trong vòng đời Service; **không** nhất thiết giữ sau khi xóa/tạo lại Service. |
| Gắn với cổng | Cổng tiến trình host, kubelet, NodePort... | Cổng tiến trình trong Pod network namespace. | `Service.spec.ports[].port` rồi chuyển tới `targetPort`. |
| Client nên dùng | Khi muốn đến hạ tầng/node hoặc NodePort trong mô hình thích hợp. | Khi cần liên hệ **chính instance Pod** và mạng cho phép. | Khi muốn đến backend logic qua Service. |

### 1.2 IP không đồng nghĩa endpoint hoạt động

Một địa chỉ IP tồn tại không bảo đảm ứng dụng đã sẵn sàng. Pod có thể có `podIP` khi container còn đang khởi động hoặc readiness probe chưa đạt. Service có thể có ClusterIP dù **không có backend Ready**. Node có IP nhưng đang `NotReady` hoặc chịu chính sách mạng.

Để xác nhận lưu lượng, phải kiểm tra **listener của tiến trình**, nhãn Service selector, readiness/EndpointSlice, dataplane, DNS, NetworkPolicy và **request thử nghiệm thực**.

## 2. Network namespace: các container trong cùng Pod chia sẻ gì?

Với Pod bình thường **không dùng `hostNetwork`**, tất cả container ứng dụng trong Pod chia sẻ cùng **network namespace**. Điều này bao gồm:

- **Một tập giao diện/IP** của Pod (hoặc cả IPv4/IPv6 khi cluster dual-stack).
- **Một không gian cổng** TCP/UDP của Pod; hai container không thể đồng thời bind cùng một địa chỉ/cổng/protocol theo cách xung đột.
- **Loopback `127.0.0.1`** (và `::1` nếu có IPv6): container A có thể gọi tiến trình trong container B của **cùng Pod** qua loopback.
- Cùng bảng định tuyến của network namespace; Pod có thể có các network interface/phương thức bổ sung nếu nền tảng hỗ trợ.

Ví dụ một Pod có container `app` nghe `127.0.0.1:9000` và container `sidecar` cùng Pod. Sidecar có thể gọi `http://127.0.0.1:9000`. Nhưng một Pod khác gọi `http://<PodIP>:9000` có thể **không kết nối được**, vì tiến trình chỉ bind loopback thay vì IP giao diện Pod.

```mermaid
flowchart TB
    subgraph P["Pod A — network namespace chung"]
        APP["Container app<br/>listen 127.0.0.1:9000"]
        SIDE["Container sidecar"]
        LO["Loopback 127.0.0.1"]
        IP["Pod IP: 10.244.1.10"]
        SIDE --> LO --> APP
    end
    EXT["Pod B hoặc Service client"] -->|"Gọi 10.244.1.10:9000"| IP
    IP -. "Không tới socket chỉ bind localhost" .-> APP
```

### 2.1 Bind `0.0.0.0` khác bind `127.0.0.1`

| Ứng dụng bind | Trong cùng Pod gọi `127.0.0.1:8080` | Pod khác gọi `<PodIP>:8080` |
|---|---|---|
| `127.0.0.1:8080` | Thường được, nếu tiến trình chạy. | Thường **không**, vì listener chỉ ở loopback. |
| `0.0.0.0:8080` | Thường được. | Có thể được nếu mạng và policy cho phép, vì listener nhận trên các IPv4 interface. |
| `<PodIP>:8080` | Không nhất thiết nhận kết nối vào `127.0.0.1`. | Có thể được qua IP Pod đó. |

Đây là kiểm tra đầu tiên khi `kubectl exec ... curl localhost` thành công nhưng Service không truy cập được Pod: **không phải lúc nào lỗi cũng nằm ở Service**.

### 2.2 `containerPort` là metadata, không mở listener

Trong YAML:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

Khai báo này **không khiến tiến trình tự nghe TCP/8080**. Ứng dụng phải mở socket thực tế; Service cũng có thể dùng `targetPort` dạng số kể cả container không khai báo `containerPort`. Khai báo named port giúp cấu hình Service/probe rõ ràng hơn và được kiểm tra tên.

### 2.3 Ngoại lệ `hostNetwork: true`

Pod có `spec.hostNetwork: true` dùng **network namespace của node** thay vì namespace mạng Pod tách biệt như thông thường. Điều này có thể khiến IP hiển thị của Pod trùng Node IP và gây va chạm cổng với tiến trình trên host hoặc hostNetwork Pod khác.

Chỉ dùng khi thành phần node-level thật sự cần (ví dụ một số agent hạ tầng), vì:

- Chia sẻ không gian port với node làm tăng xung đột và phạm vi tác động.
- Quy tắc NetworkPolicy/CNI có thể khác hoặc khó bảo đảm tương tự Pod thông thường.
- Cần đánh giá bảo mật, Pod Security, DNS policy và quyền host.
- **Không** bật hostNetwork để “chữa nhanh” lỗi Service/DNS của ứng dụng web.

Nếu Pod hostNetwork cần phân giải tên DNS cluster, có thể cần `dnsPolicy: ClusterFirstWithHostNet` tùy cấu hình; không giả định `ClusterFirst` mặc định xử lý đúng mọi môi trường.

## 3. Pod IP, Pod CIDR và CNI: điều kiện để Pod liên lạc giữa node

### 3.1 Mô hình mạng Pod-to-Pod của Kubernetes

Trong mạng Kubernetes điển hình, các Pod có địa chỉ IP riêng trong phạm vi cluster. **Mô hình mạng Pod** yêu cầu rằng:

1. Pod trên cùng node có thể giao tiếp với Pod khác qua địa chỉ Pod IP theo các điều kiện mạng/policy.
2. Pod trên **những node khác nhau** có thể giao tiếp trực tiếp qua địa chỉ Pod IP **mà không phải NAT địa chỉ Pod thành Node IP** trên đường Pod-to-Pod thông thường.
3. Các agent trên node (ví dụ kubelet) có thể giao tiếp với các Pod trên node của mình theo mô hình networking của cluster.

Câu “không NAT giữa các Pod” mô tả **mô hình địa chỉ cơ bản**; không cấm dataplane dùng encapsulation, forwarding, NAT cho các đường **khác** như Service hoặc lưu lượng ra Internet. Cũng không có nghĩa NetworkPolicy mặc định cho phép mọi traffic trong mọi cluster: policy hoặc firewall có thể chặn.

### 3.2 CNI chịu trách nhiệm điều gì?

Kubernetes không tự triển khai mọi công đoạn mạng Pod. Một **CNI plugin/triển khai mạng** được dùng để cấu hình mạng khi Pod được tạo, ví dụ:

- Cấp/thiết lập Pod IP, interface trong network namespace Pod.
- Kết nối interface Pod với đường mạng của node.
- Hỗ trợ chuyển gói tin tới Pod trên node khác bằng **định tuyến native**, **overlay encapsulation** (VXLAN/Geneve...), cơ chế eBPF hay tích hợp cloud VPC tùy plugin.
- Một số plugin cũng cung cấp **NetworkPolicy** hoặc thay thế dataplane cho Service; không phải mọi CNI đều có cùng tính năng.

Ví dụ triển khai phổ biến gồm Cilium, Calico, Flannel và một số CNI của cloud provider, nhưng **cách hoạt động cụ thể phải kiểm tra cluster đang dùng**. Không suy rằng mọi cluster có VXLAN, `kube-proxy` hoặc một Pod CIDR giống nhau.

### 3.3 Pod CIDR và Service CIDR khác nhau

| Dải mạng | Đối tượng điển hình | Lưu ý |
|---|---|---|
| **Pod CIDR / dải Pod IP** | Địa chỉ của Pod. | Có thể được chia theo node hoặc phân phối từ CNI/IPAM; một số mô hình cloud dùng IP trực tiếp từ VPC. |
| **Service CIDR / dải ClusterIP** | Địa chỉ ảo của Service. | Thường không phải địa chỉ được gán vào card mạng vật lý nào. |
| **Node subnet** | InternalIP hoặc interface node. | Dùng cho đường dưới (underlay), quản trị và giao tiếp node; có thể trùng logic routing với VPC tùy thiết kế. |

**Ví dụ giả định, không phải cấu hình thật:** Node subnet `192.168.10.0/24`, Pod CIDR `10.244.0.0/16`, Service CIDR `10.96.0.0/12`. Việc chọn dải phải tránh chồng lấn với mạng on-prem/VPC/VPN hoặc mạng mà client Pod cần truy cập. Dải chồng lấn có thể làm route tới mạng ngoài bị “hút” vào cluster.

### 3.4 Hai đường Pod-to-Pod

**Trên cùng node:** Pod A gửi gói từ `PodIP_A` tới `PodIP_B`. Các interface ảo/bridge/eBPF dataplane của CNI đưa gói tới network namespace Pod B trong node; không cần chuyển qua một NodePort/Service nếu client gọi trực tiếp Pod IP.

**Khác node:** Pod A trên node X gửi tới Pod B trên node Y. Hệ thống CNI/underlay phải có route hoặc encapsulation để đưa gói giữa node, rồi chuyển vào network namespace Pod B. Node IP có thể được dùng ở **lớp vận chuyển underlay**, nhưng ứng dụng ở Pod vẫn nhìn địa chỉ nguồn/đích Pod theo mô hình không NAT Pod-to-Pod.

```mermaid
flowchart LR
    subgraph N1["Node X — 192.168.10.11"]
      PA["Pod A<br/>10.244.1.10"]
      C1["CNI / routing node X"]
      PA --> C1
    end
    subgraph N2["Node Y — 192.168.10.12"]
      C2["CNI / routing node Y"]
      PB["Pod B<br/>10.244.2.20"]
      C2 --> PB
    end
    C1 -->|"Underlay route hoặc overlay tunnel"| C2
```

**Đừng kết luận từ sơ đồ** rằng mọi gói Pod-to-Pod đều “đi qua kube-proxy”. Đường gọi **trực tiếp Pod IP** và đường gọi **Service ClusterIP** có vai trò khác nhau; kube-proxy hoặc Service dataplane chủ yếu giải quyết service-address mapping.

### 3.5 Pod IP không phải tên ổn định lâu dài

Pod do Deployment tạo có thể bị thay khi rollout, node drain hoặc rescheduling. Pod mới nhận UID/tên/IP mới. Vì vậy, ứng dụng khác không nên hard-code `PodIP:port` của một ReplicaSet để gọi dịch vụ nhiều replica. Hãy dùng **Service DNS/ClusterIP** để trừu tượng hóa thay đổi backend.

Có những trường hợp cố tình cần địa chỉ riêng từng Pod như StatefulSet, hệ thống phân tán hoặc scraping theo instance; khi đó dùng **headless Service** và cơ chế định danh ổn định tương ứng, không tự giả định Pod IP bền vững.

## 4. Service là địa chỉ logic: selector, EndpointSlice và dataplane

Service thường giải quyết câu hỏi: **“Làm sao client truy cập ứng dụng khi Pod có thể được tạo, xóa, thay IP?”** Một Service `ClusterIP` phổ biến có:

- **`metadata.name/namespace`:** định danh dịch vụ và ảnh hưởng tên DNS.
- **`spec.selector`:** chọn Pod backend **trong cùng namespace** theo labels.
- **`spec.ports[].port`:** cổng mà client dùng khi truy cập Service.
- **`spec.ports[].targetPort`:** cổng cuối cùng trên Pod (số hoặc tên cổng container).
- **`spec.clusterIP`:** địa chỉ ảo Service được cấp.
- **EndpointSlice:** tài nguyên controller thường cập nhật để mô tả địa chỉ/port backend và điều kiện sẵn sàng.

### 4.1 Ví dụ ánh xạ cổng

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: net-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

Với Pod backend khai báo:

```yaml
ports:
  - name: http
    containerPort: 80
    protocol: TCP
```

Client gọi `web.net-lab.svc:8080`; dataplane chuyển đến **PodIP:80** của một backend đủ điều kiện. `containerPort: 80` chỉ khai báo tên cổng cho Kubernetes và công cụ; **tiến trình web phải thật sự nghe ở port 80**.

| Trường | Giá trị ví dụ | Có ý nghĩa ở đâu? |
|---|---|---|
| `Service.spec.ports[].port` | 8080 | Client gửi tới `ServiceIP:8080` hoặc `DNS:8080`. |
| `Service.spec.ports[].targetPort` | `http` | Kubernetes tìm named port phù hợp ở Pod backend, ở đây port 80. |
| `containerPort` | 80 | Metadata Pod, dùng để ánh xạ named targetPort và probe. |
| `NodePort` (nếu có) | Ví dụ 30080 | Cổng truy cập tại Node IP trong phạm vi mạng cho phép. |
| Port thực tế ứng dụng bind | TCP/80 | Socket đích cuối cùng thật sự nhận request. |

Một Service có thể khai báo nhiều cổng hoặc giao thức, dùng tên cổng để tránh nhầm lẫn. `targetPort` có thể là một số trực tiếp, ví dụ `80`; trường đó **không cần** Pod khai báo `containerPort`, nhưng ứng dụng vẫn phải nghe đúng.

### 4.2 EndpointSlice lưu địa chỉ backend, không phải proxy

Đối với Service có selector, EndpointSlice controller theo dõi Pod phù hợp để tạo/cập nhật các EndpointSlice. Một Service có thể có **nhiều EndpointSlice**, nên cần kiểm tra tất cả.

Các trường thường gặp:

| Trường EndpointSlice | Ý nghĩa |
|---|---|
| `metadata.labels["kubernetes.io/service-name"]` | Liên kết EndpointSlice với tên Service. |
| `addressType` | IPv4/IPv6 hoặc loại địa chỉ được hỗ trợ. |
| `ports[].port` | Cổng của Pod endpoint cho Service port tương ứng. |
| `endpoints[].addresses` | Một hoặc các địa chỉ backend theo API. |
| `endpoints[].targetRef` | Thường tham chiếu Pod backend. |
| `endpoints[].conditions.ready` | Endpoint sẵn sàng theo ngữ nghĩa controller; có ngoại lệ đặc biệt. |
| `endpoints[].conditions.serving/terminating` | Biểu diễn khả năng còn phục vụ và trạng thái kết thúc. |

Với Service thông thường, **Pod Ready** là tín hiệu quan trọng để backend được chọn cho kết nối mới. Tuy nhiên:

- Pod `Running` **không chắc Ready**.
- Pod không Ready có thể vẫn xuất hiện trong EndpointSlice với `ready: false`.
- Endpoint đang terminating có thể còn trong slice nhưng thường `ready: false`; `serving` có thể mang thêm tín hiệu phục vụ trong lúc drain.
- Service có `publishNotReadyAddresses: true` là **ngoại lệ**: `ready: true` không còn là bằng chứng chặt rằng Pod đã đạt readiness; tính năng này hay dùng cho một số hệ thống khám phá peer.
- Service **không selector** có thể có EndpointSlice do controller/người quản trị tạo riêng; khi đó không suy luận bằng selector Pod tự động.

### 4.3 Dataplane chuyển gói như thế nào?

Khi client gửi TCP SYN tới ClusterIP:port, **thành phần xử lý Service của cluster** chuyển tiếp tới một endpoint backend. Tùy môi trường:

- `kube-proxy` dùng các cơ chế kernel như iptables/nftables (và trong cluster cũ/triển khai tương ứng có thể thấy IPVS);
- CNI/dataplane eBPF có thể thay thế hoặc kết hợp với kube-proxy;
- Nhà cung cấp managed Kubernetes có thể tích hợp cơ chế riêng cho Service và load balancing.

Về mặt khái niệm, việc chọn backend cho Service thường diễn ra ở **luồng/connection**, không phải bắt buộc mỗi HTTP request chọn Pod khác. **Keep-alive/HTTP2 connection** có thể tiếp tục dùng cùng backend, và kube-proxy không phải một **HTTP reverse proxy**. Không kỳ vọng Service tự thực hiện TLS termination, retry HTTP, circuit breaking, sticky session theo cookie hoặc routing dựa trên URL: những việc này cần Ingress/Gateway/service mesh/proxy nếu được triển khai.

Không bảo đảm cân bằng tải đều 50/50 khi có hai Pod. Kết quả còn phụ thuộc thuật toán dataplane, connection reuse, topology, sessionAffinity và endpoint readiness.

## 5. DNS trong cluster: từ tên Service tới địa chỉ đích

Trong cluster thông thường, **CoreDNS** (hoặc DNS tương đương) cung cấp tên cho Service. Tên đầy đủ thường theo dạng:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Ví dụ:

```text
web.net-lab.svc.cluster.local
```

**`cluster.local` chỉ là cluster domain phổ biến**, không phải bắt buộc; cluster có thể dùng domain khác. Pod thường được cấu hình `dnsPolicy: ClusterFirst` và một `/etc/resolv.conf` có search domains để dùng tên rút gọn.

| Client ở đâu? | Tên nên dùng để gọi Service `web` namespace `net-lab` | Lưu ý |
|---|---|---|
| Pod cùng namespace `net-lab` | `web` hoặc FQDN. | Search domain giúp phân giải tên ngắn. |
| Pod ở namespace `other-lab` | `web.net-lab` hoặc FQDN. | Chỉ `web` có thể tìm Service `web` của **namespace hiện tại**, không phải `net-lab`. |
| Máy ngoài cluster | FQDN `*.svc.cluster.local` thường **không tự phân giải/truy cập**. | Cần exposure/DNS routing phù hợp. |

**Không nhầm:** tên DNS có thể phân giải thành IP nhưng kết nối tới IP đó vẫn có thể lỗi vì không có endpoint Ready, NetworkPolicy, dataplane hoặc app không nghe đúng cổng. DNS giải quyết **tên → địa chỉ**, không tự sửa cổng hay quyền mạng.

### 5.1 ClusterIP, headless Service và ExternalName

- **Service ClusterIP:** DNS thường trả một hoặc nhiều ClusterIP tương ứng với các IP family; client truy cập qua dataplane Service.
- **Headless Service** (`clusterIP: None`): không cấp virtual ClusterIP; DNS có thể trả địa chỉ **endpoint/Pod** trực tiếp theo điều kiện publish, phù hợp discovery từng instance. Client có thể tự chọn địa chỉ và phải xử lý thay đổi endpoint.
- **ExternalName Service:** trả DNS CNAME tới tên ngoài theo cấu hình; **không tạo proxy/load balancer của Kubernetes** cho tên đó. Không giả định `targetPort`/readiness/selector Pod hoạt động như Service nội bộ.
- **Dual-stack:** Service/Pod có thể dùng IPv4, IPv6 hoặc cả hai tùy cluster; đọc `clusterIPs`, `ipFamilies` và `podIPs` thay vì giả định chỉ có một IP.

Không khuyên dùng headless Service như “mẹo tránh kube-proxy để chữa mọi lỗi”; nó thay đổi ngữ nghĩa discovery/load balancing và trách nhiệm client.

## 6. Năm luồng giao tiếp thường gặp

### 6.1 Luồng A — Container ↔ container trong cùng Pod

**Ví dụ:** container `frontend` gọi sidecar `auth-proxy` qua `127.0.0.1:9000`.

```text
Container A trong Pod X
  → 127.0.0.1:9000 (loopback của network namespace Pod X)
  → container B trong chính Pod X
```

Không cần Service/DNS/NodePort cho luồng loopback này. Nếu container B không chạy hoặc bind nhầm cổng, kết nối vẫn lỗi. Và nếu port xung đột giữa hai container cùng Pod, runtime có thể không cho tiến trình thứ hai bind.

### 6.2 Luồng B — Pod ↔ Pod (same-node/cross-node)

**Ví dụ:** Pod API `10.244.1.10` kết nối trực tiếp tới Pod cache `10.244.2.20:6379`.

```text
Pod API:10.244.1.10 → CNI route/overlay/underlay → Pod cache:10.244.2.20:6379
```

Gọi trực tiếp Pod IP hữu ích khi debug, scrape instance hoặc hệ thống cần peer identity. Nhưng nếu Pod cache thuộc Deployment, IP có thể đổi khi rollout. Với dịch vụ ứng dụng thông thường, dùng Service `cache.namespace.svc` để tránh phụ thuộc Pod IP.

**Trục trặc đặc trưng:** Pod A gọi trực tiếp Pod B cùng node được nhưng khác node timeout. Hãy nghĩ tới **CNI route/tunnel, firewall giữa node, MTU, NetworkPolicy** chứ không vội sửa DNS của Service.

### 6.3 Luồng C — Pod → Service → một Pod backend

**Ví dụ:** Pod client gọi `http://web.net-lab.svc:8080/`.

```text
Pod client
  → DNS: web.net-lab.svc → ClusterIP
  → mở TCP tới ClusterIP:8080
  → dataplane Service chọn endpoint Ready, ví dụ 10.244.2.31:80
  → CNI chuyển gói tới Pod backend
  → container có ứng dụng lắng nghe TCP/80
```

Tại đường này:

1. DNS tra tên Service, không trả tên ReplicaSet.
2. Service selector/EndpointSlice định nghĩa **tập backend**.
3. Readiness quyết định endpoint sẵn sàng thông thường.
4. Dataplane thực hiện mapping IP/port; cách triển khai có thể dùng DNAT hoặc eBPF.
5. CNI đảm bảo gói tới Pod IP đích.
6. Ứng dụng thực sự trả HTTP hoặc lỗi theo trạng thái riêng.

Nếu thay Pod backend mà Service vẫn còn, client thường tiếp tục dùng cùng Service DNS/ClusterIP; kết nối cũ có thể bị ảnh hưởng do backend bị thay. **Một Service không bảo đảm zero-downtime nếu chỉ có một Pod, readiness sai hoặc graceful shutdown thiếu.**

### 6.4 Luồng D — Client bên ngoài → ứng dụng trong cluster

Những đường phổ biến:

| Cơ chế | Đích mà client ngoài dùng | Đường đi khái niệm | Lưu ý |
|---|---|---|---|
| **NodePort** | `NodeIP:nodePort`. | Gói vào node, Service dataplane tới backend Pod. | Thường trong dải NodePort được cấu hình (mặc định hay gặp `30000–32767`), cần firewall/security group/routing. |
| **LoadBalancer Service** | IP/hostname của load balancer do tích hợp cloud/on-prem cung cấp. | LB → node/dataplane hoặc Pod trực tiếp tùy provider → backend. | Kubernetes không tự cấp public IP nếu không có LB controller/provider phù hợp. |
| **Ingress** | Hostname/URL tới Ingress controller. | Edge LB/controller proxy HTTP(S) → Service/Pod. | Ingress resource tự nó không chuyển tiếp nếu không có controller. |
| **Gateway API** | Listener/Route do Gateway controller quản lý. | Gateway dataplane → backendRef/service/endpoint theo cấu hình. | Cần Gateway controller và CRD; kiểm tra tầng TLS/HTTP hoặc TCP tương ứng. |
| **port-forward** | `127.0.0.1:localPort` trên máy chạy `kubectl`. | Client local → Kubernetes API/kubelet → Pod được chọn. | **Không kiểm chứng đầy đủ** DNS/ClusterIP/kube-proxy/dataplane của client trong cluster. |

**Phân biệt ingress hướng kết nối và NetworkPolicy ingress:** “Ingress” (API resource) là cách cung cấp đường HTTP(S) từ bên ngoài; “ingress” trong NetworkPolicy là luật cho **traffic đi vào Pod**. Hai khái niệm không đồng nhất.

#### `externalTrafficPolicy` và địa chỉ nguồn

Ở Service kiểu NodePort/LoadBalancer, `externalTrafficPolicy: Cluster` (thường mặc định) cho phép phân phối tới backend trên node khác nhưng trong một số đường đi có thể **thay đổi source IP** do SNAT. Với `externalTrafficPolicy: Local`, đường external traffic được ưu tiên/chỉ gửi tới **local node endpoints** và thường **bảo toàn source IP** của client, nhưng phải có backend phù hợp trên node nhận traffic; cần health checks LB và chiến lược node selection.

Không hứa bảo toàn IP tuyệt đối qua mọi load balancer, proxy hoặc NAT phía trước. Nếu cần IP client thực cho audit/rate limit, phải hiểu toàn bộ chuỗi LB → Ingress/Gateway → ứng dụng, cách sử dụng `X-Forwarded-For` hoặc Proxy Protocol khi được cấu hình và ranh giới tin cậy của header.

### 6.5 Luồng E — Pod → dịch vụ ngoài cluster / Internet

**Ví dụ:** Pod API gọi `https://api.partner.example`. Đường đi có thể là:

```text
Pod IP:10.244.1.10
  → CNI / node route
  → egress NAT gateway hoặc cloud networking
  → Internet/VPN/private endpoint
  → API đối tác
```

Trên nhiều cluster, Pod IP không thể được định tuyến công khai trên Internet nên lưu lượng ra ngoài thường được **SNAT** thành Node IP hoặc IP của **NAT Gateway/egress gateway**. Nhưng không phải mọi cluster đều NAT giống nhau: Pod có địa chỉ VPC routable, IPv6, egress gateway hoặc đường private network có thể dùng mô hình khác.

Hệ quả quan trọng:

- Backend ngoài có thể nhìn **egress public IP**, không phải Pod IP, nên allowlist IP phải dựa trên thiết kế mạng thực.
- Địa chỉ egress có thể thay đổi khi node/route/NAT gateway thay, trừ khi được thiết kế ổn định.
- NetworkPolicy egress, firewall, proxy, DNS và TLS có thể chặn trước khi tới backend.
- Nếu gọi tên ngoài được nhưng kết nối HTTPS timeout, cần phân biệt DNS, egress policy, route/NAT, firewall và backend; không mặc định nguyên nhân là CoreDNS.

## 7. NetworkPolicy: mạng thông được theo mô hình chưa chắc được theo chính sách

Theo mô hình Kubernetes, Pod có thể giao tiếp với Pod mà không cần NAT trong cluster. **NetworkPolicy** là lớp tùy chọn để giới hạn traffic vào/ra Pod ở các network plugin hỗ trợ enforcement.

Những điểm cần nhớ:

- **Nếu không có NetworkPolicy chọn Pod**, traffic ở chiều liên quan thường được cho phép theo mô hình mặc định của Kubernetes; tuy nhiên firewall/mesh/CNI policy của nền tảng vẫn có thể chặn.
- Khi một Pod được chọn bởi NetworkPolicy thuộc loại `Ingress`, chỉ những nguồn/cổng được cho phép bởi **hợp của các policy ingress** mới có thể vào Pod; các policy này có ngữ nghĩa cộng dồn.
- Tương tự với `Egress`: Pod bị cô lập về egress khi có policy egress chọn nó.
- Traffic giữa hai Pod phải thỏa **ingress của Pod đích và egress của Pod nguồn** khi những chiều đó bị policy cô lập.
- NetworkPolicy tiêu chuẩn chủ yếu dùng Pod/namespace selectors, CIDR và port/protocol; không phải một firewall L7 mặc định có rule URL/TLS/username.
- Nếu CNI không hỗ trợ NetworkPolicy, API có thể **chấp nhận manifest mà không thực thi hạn chế**. Luôn kiểm tra dataplane.

### 7.1 Ví dụ policy chỉ cho Pod test gọi web

Mặc định ví dụ bên dưới chọn Pod có nhãn `app: web` ở namespace `net-lab`, chỉ cho phép ingress TCP/80 **từ Pod cùng namespace** có nhãn `role: tester`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-testers-to-web
  namespace: net-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: tester
      ports:
        - protocol: TCP
          port: 80
```

Policy này **không phải** điều kiện cần để Service hoạt động; đây là bài mở rộng về kiểm soát lưu lượng, **không áp vào lab cơ bản nếu chưa chủ động muốn kiểm tra chặn traffic**. Nó có thể chặn client không mang nhãn phù hợp. Với các hệ thống đặc biệt, đường probe từ node, hostNetwork và NAT/proxy có thể chịu cách thực thi CNI riêng; phải đo trước khi triển khai production.

**Không đánh đồng Service selector với NetworkPolicy selector:** Service selector xác định **backend**; NetworkPolicy selector xác định **Pod được áp luật**, và selector trong `from/to` mô tả những nguồn/đích được phép.

## 8. Thực hành lab: Node IP, Pod IP, ClusterIP và đường lưu lượng

**Mục tiêu:** tạo hai replica web, một Service ClusterIP và một Pod tester; kiểm chứng traffic qua DNS/Service và trực tiếp tới Pod IP. Lab này không yêu cầu chỉnh CNI, kube-proxy hoặc firewall. Chỉ thực hiện trên cluster được phép thay đổi.

### 8.1 Bước 1 — Kiểm tra context, namespace và địa chỉ (chỉ đọc)

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.addresses}{"\n"}{end}'
kubectl get namespace net-lab
kubectl get services --all-namespaces
```

Quan sát Node `InternalIP`/`ExternalIP`; không suy luận Kubernetes “có public IP” chỉ vì Node có InternalIP. Trên managed cluster, ExternalIP có thể không được công bố ở API.

Nếu `net-lab` chưa có và được phép tạo **trong lab**:

```bash
kubectl create namespace net-lab
```

Nếu không có quyền tạo namespace, dùng namespace lab đã được cấp và thay `metadata.namespace` trong mọi manifest tương ứng.

### 8.2 Bước 2 — Tạo Deployment và Service

Lưu manifest vào tệp `web-net-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: net-lab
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
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 1
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: net-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

**Lý do lựa chọn:** Nginx mặc định trong image ví dụ thường nghe port 80 trên giao diện được cấu hình; Service dùng port 8080 và named targetPort `http` trỏ tới 80. Với image/config Nginx khác, phải xác nhận listener. Image tag `nginx:1.27` chỉ dùng minh họa, nên pin digest và image registry được tổ chức duyệt trên môi trường thật.

Kiểm tra trước khi ghi:

```bash
kubectl apply --dry-run=server -f web-net-lab.yaml
kubectl diff -f web-net-lab.yaml
```

Nếu đã xác nhận context đúng **lab**, mới apply:

```bash
kubectl apply -f web-net-lab.yaml
kubectl rollout status deployment/web -n net-lab --timeout=180s
kubectl get deployment web -n net-lab
kubectl get pods -n net-lab -l app=web -o wide
kubectl get service web -n net-lab -o wide
```

Server-side dry-run chỉ kiểm tra schema/admission theo API, **không kiểm chứng** Pod sẽ được cấp IP, kéo image hay Service gửi traffic thành công. `kubectl diff` có thể trả exit code 1 khi có khác biệt dự kiến.

### 8.3 Bước 3 — Xác định Pod IP và ClusterIP

```bash
kubectl get pods -n net-lab -l app=web -o wide
kubectl get pods -n net-lab -l app=web -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.podIP}{"\t"}{.spec.nodeName}{"\n"}{end}'
kubectl get service web -n net-lab -o yaml
kubectl get endpointslices -n net-lab -l kubernetes.io/service-name=web -o yaml
```

So các giá trị:

1. Hai Pod có thể nằm trên **cùng hoặc khác node** tùy scheduler; không mặc định một replica/node.
2. Mỗi Pod thông thường có Pod IP riêng. Đừng dùng `containerPort` như một IP hoặc nhầm IP đó với Node IP.
3. Service có ClusterIP (vì `type: ClusterIP`) và port 8080.
4. EndpointSlice chứa địa chỉ backend, port 80 và trạng thái `ready`. **Không** mong EndpointSlice chứa ClusterIP làm backend.
5. Nếu EndpointSlice không có endpoint Ready dù Pod có IP, đọc readiness và selector trước khi kết luận CNI hỏng.

### 8.4 Bước 4 — Tạo Pod tester và kiểm tra DNS/HTTP

Tạo một Pod tester với nhãn `role: tester` chỉ trong lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-tester
  namespace: net-lab
  labels:
    role: tester
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Lưu thành `net-tester.yaml` rồi:

```bash
kubectl apply --dry-run=server -f net-tester.yaml

# LỆNH GHI trong lab:
kubectl apply -f net-tester.yaml

kubectl get pod net-tester -n net-lab -o wide
kubectl describe pod net-tester -n net-lab
```

Chỉ tiếp tục khi Pod tester Running. Dùng công cụ đã có trong BusyBox:

```bash
# DNS Service cùng namespace:
kubectl exec -n net-lab net-tester -- nslookup web

# DNS tên có namespace:
kubectl exec -n net-lab net-tester -- nslookup web.net-lab.svc.cluster.local

# HTTP qua Service port 8080:
kubectl exec -n net-lab net-tester -- wget -qO- http://web:8080/

# Xem cấu hình resolver:
kubectl exec -n net-lab net-tester -- cat /etc/resolv.conf
```

Nếu cluster dùng domain khác `cluster.local`, truy vấn FQDN mẫu có thể thất bại trong khi tên `web` thành công; xem search domain thật trong `/etc/resolv.conf`. Có thể busybox image tối giản thiếu một công cụ tùy build; khi đó dùng image debug được tổ chức duyệt, không cài gói mạng thủ công trong production Pod.

**Phân tích kết quả:** `nslookup web` chứng minh DNS tra tên; `wget http://web:8080/` kiểm tra DNS + Service dataplane + Pod backend + app HTTP theo đường client trong cluster.

### 8.5 Bước 5 — So luồng trực tiếp Pod IP với luồng Service

Lấy Pod IP thực tế từ bước 3, **không copy IP ví dụ trong tài liệu**. Thay `<ip-web-pod>`:

```bash
# Gọi thẳng endpoint Pod IP:80, bỏ qua Service VIP.
kubectl exec -n net-lab net-tester -- wget -qO- http://<ip-web-pod>:80/

# Gọi lại Service:
kubectl exec -n net-lab net-tester -- wget -qO- http://web:8080/
```

Hai lệnh đi qua **những đường logic khác nhau**. Nếu gọi trực tiếp Pod IP thành công nhưng gọi Service lỗi, ưu tiên kiểm tra Service selector, targetPort, EndpointSlice, kube-proxy/Service dataplane và chính sách liên quan. Nếu **cả hai lỗi**, kiểm tra Pod readiness/listener, network policy, route/CNI giữa Pod hoặc firewall. Nếu chỉ một Pod IP lỗi, xem riêng Pod đó và node chứa nó.

### 8.6 Bước 6 — Dọn dẹp đúng phạm vi

Chỉ xóa những tài nguyên lab do bạn tạo, không xóa namespace dùng chung:

```bash
kubectl delete pod net-tester -n net-lab --ignore-not-found
kubectl delete deployment web -n net-lab --ignore-not-found
kubectl delete service web -n net-lab --ignore-not-found
```

Các lệnh `delete` là **lệnh ghi**; luôn kiểm tra context và quyền sở hữu trước. Không đụng trực tiếp CNI/Service CIDR, NodePort firewall, kube-proxy DaemonSet hoặc NetworkPolicy của hệ thống production khi thực hành bài này.

## 9. Quy trình chẩn đoán theo đường đi gói tin

### 9.1 Tách “DNS không giải được” khỏi “DNS được nhưng TCP lỗi”

| Quan sát | Tầng nên kiểm tra đầu tiên |
|---|---|
| `nslookup web` báo NXDOMAIN | Sai namespace, Service chưa tồn tại, tên sai, search domain/cluster domain không đúng. |
| `nslookup web` timeout | Pod DNS config, CoreDNS, Service `kube-dns`, network policy cho UDP/TCP 53, CNI/dataplane. |
| DNS trả ClusterIP nhưng `wget web:8080` timeout | Service port, endpoint Ready, NetworkPolicy, dataplane, CNI route hoặc Pod app. |
| ClusterIP gọi được nhưng FQDN không được | DNS/service discovery là nghi vấn chính, không phải listener Pod. |
| Gọi thẳng Pod IP:80 được, ClusterIP:8080 lỗi | Selector, EndpointSlice, Service targetPort hoặc Service dataplane. |
| Gọi cùng-node được, cross-node lỗi | CNI inter-node routing/tunnel, underlay firewall, MTU, network policy, node health. |
| Gọi Service được trong cluster nhưng Internet không vào được | Chưa expose, LB/NodePort/Ingress/Gateway controller, firewall, external DNS hoặc routing ngoài. |
| Pod gọi Internet được nhưng đối tác không thấy đúng IP allowlist | SNAT/egress gateway/cloud NAT, multi-node egress, externalTrafficPolicy **không** điều khiển egress thông thường. |

**Không chỉ dựa vào mã lỗi:** timeout, connection refused, HTTP 404/503 có thể đến từ các lớp khác nhau tùy proxy, CNI hoặc ứng dụng. Lấy log/trace/packet capture được phép để định vị, và không dump payload nhạy cảm.

### 9.2 Đọc từng tài nguyên theo thứ tự

```bash
# Context và đối tượng:
kubectl config current-context
kubectl get pods -n net-lab -o wide
kubectl get service -n net-lab
kubectl get endpointslices -n net-lab

# Selector và port:
kubectl get service web -n net-lab -o yaml
kubectl get pods -n net-lab -l app=web --show-labels
kubectl get endpointslices -n net-lab -l kubernetes.io/service-name=web -o yaml

# Pod và network policy:
kubectl describe pod -n net-lab <ten-pod>
kubectl get networkpolicy -n net-lab
kubectl get events -n net-lab --sort-by=.metadata.creationTimestamp
```

Đọc đúng ba địa chỉ ở cùng thời điểm: **Node IP**, **Pod IP**, **ClusterIP**. Nếu Service đang được rollout và Pod IP vừa đổi, kết quả quan sát ở hai thời điểm có thể khác; chụp snapshot metadata/trạng thái hợp lệ khi phân tích.

### 9.3 Ma trận lỗi thực tế

| Triệu chứng | Giả thuyết thường gặp | Bằng chứng ưu tiên |
|---|---|---|
| `Service ClusterIP` tồn tại, không backend | Selector không khớp, Pod chưa Ready, service/Pod khác namespace. | `Service.spec.selector`, `Pod.labels`, EndpointSlice conditions. |
| Pod `Running` nhưng không nhận traffic | Readiness thất bại, app chỉ bind localhost, sai port/path. | `describe pod`, app logs, listener thực và Pod Ready. |
| Service `port: 8080` nhưng app nghe 80 | Cần `targetPort: 80` hoặc named port trỏ 80. | Service ports và container listener. |
| Pod A ping/tcp tới Pod B same-node được, cross-node lỗi | Route/encapsulation/underlay/CNI; policy theo node/namespace. | Node mapping, CNI health, events và packet path theo quyền. |
| DNS Service có đáp án nhưng HTTP 503 | Backend có thể không Ready, Ingress/mesh proxy báo lỗi, app trả 503. | Đọc EndpointSlice, app/Ingress logs, HTTP response headers. |
| NodePort truy cập từ ngoài timeout | Node firewall/security group, LB routing, không có local endpoint với policy Local. | Service type/nodePort/externalTrafficPolicy, LB node health. |
| `LoadBalancer EXTERNAL-IP <pending>` | Provider/controller chưa cấp LB hoặc thiếu quyền/địa chỉ. | Service events, LB controller/provider config. |
| Service headless trả nhiều Pod IP | Đây là hành vi discovery endpoint, không phải ClusterIP VIP. | `Service.spec.clusterIP: None`, DNS answers/endpoint conditions. |
| `kubectl port-forward` được nhưng Service không được | Port-forward dùng đường API/kubelet khác. | So test từ Pod client qua DNS/ClusterIP, EndpointSlice, policies. |
| Ingress đã apply nhưng không vào được | Không có ingress controller, class/host/TLS/routing sai. | `IngressClass`, controller status/log, LB/DNS. |
| Pod không gọi được Internet bằng tên | Có thể DNS, egress NetworkPolicy, NAT/route, proxy hoặc TLS. | Phân biệt truy vấn DNS và TCP tới địa chỉ đã biết, theo chính sách bảo mật. |
| Cùng Service nhưng request thường tới một Pod | Keep-alive/connection-level balancing hoặc affinity. | Connection reuse, `sessionAffinity`, dataplane/provider. |
| Chỉ vài Pod bị lỗi sau rollout | Pod bị thay IP, một số endpoint chưa Ready, node-specific CNI/route. | Pod age, EndpointSlice, per-node health và readiness. |

### 9.4 Không nhầm đường API với đường dữ liệu

Lệnh `kubectl get pod` thành công chứng minh **máy vận hành truy cập được Kubernetes API server**, **không chứng minh** Pod đã có đường mạng tới backend hoặc client có thể đi qua ClusterIP. Tương tự:

- `kubectl logs` và `kubectl exec` hoạt động qua cơ chế API/kubelet và các thành phần hỗ trợ; có thể vẫn dùng được khi Service networking lỗi.
- `kubectl port-forward` kết nối qua một đường riêng; kết quả của nó không thay thế test từ **Pod client** đi tới DNS/Service.
- `ping`/ICMP có thể bị chặn hoặc image thiếu công cụ; ứng dụng dùng TCP/UDP nên hãy test đúng **protocol/port**.
- `curl 127.0.0.1` trong Pod chỉ kiểm tra loopback, không đảm bảo tiến trình bind Pod IP.

## 10. Bảo mật và vận hành an toàn

### 10.1 Phân tách mạng và quyền

- **RBAC** giới hạn ai có thể đọc/sửa tài nguyên Kubernetes API; nó **không** thay NetworkPolicy cho traffic giữa Pod.
- **NetworkPolicy/CNI policy** giới hạn đường lưu lượng theo nhãn/IP/port, không mặc nhiên kiểm soát quyền gọi Kubernetes API từ user.
- **TLS/mTLS**, kiểm tra danh tính dịch vụ và xác thực ứng dụng cần được áp ở tầng phù hợp; Service IP/ClusterIP **không cung cấp TLS tự động**.
- **Namespace** tổ chức tài nguyên và phạm vi của Service selector/NetworkPolicy selector, **không tự động cô lập network** nếu thiếu policy.
- **Node firewall/cloud security group** tác động underlay/external traffic; một rule sai có thể ảnh hưởng CNI inter-node, NodePort hoặc egress.

### 10.2 Không dùng IP cố định cho dữ liệu có vòng đời ngắn

Nên lưu cấu hình endpoint của backend ứng dụng bằng **Service DNS**, không ghi Pod IP tĩnh vào code. Khi workload cần identity ổn định theo Pod, dùng StatefulSet/headless Service và hiểu DNS của từng replica; lưu ý Pod IP có thể đổi khi Pod được tạo lại dù tên ổn định.

Với external provider allowlist IP, quản trị **egress gateway/NAT IP** theo kiến trúc có thay vì dùng danh sách Pod IP. Các IP ví dụ trong bài không được copy vào production network rules.

### 10.3 Kiểm thử thay đổi mạng theo chiều gói tin

Nếu phải thay NetworkPolicy, Ingress/Gateway, CNI hoặc Service:

1. Xác định các luồng hợp lệ: source, destination, protocol/port, DNS, và loại workload.
2. Kiểm tra ảnh hưởng chéo namespace, health probes, metrics, kubelet/node agents và sidecars.
3. Cấu hình theo GitOps/manifest đã review, triển khai trên lab/pool nhỏ nếu khả thi.
4. Đo request thật và trạng thái EndpointSlice, không chỉ trạng thái Applied của API.
5. Có rollback cho policy/routing/config độc lập với rollback Pod image; xác nhận gói tin sau khi revert.

Không sửa trực tiếp iptables/eBPF/CNI trên node khi chưa có quy trình platform: nhiều hệ thống liên tục đối soát và sẽ ghi đè thay đổi, hoặc làm gián đoạn cả cluster.

## 11. Tình huống áp dụng

### Tình huống A — Pod frontend gọi được localhost nhưng Service không vào

Ứng dụng trong Pod trả lời `curl 127.0.0.1:8080`, nhưng Service chuyển đến `PodIP:8080` và bị refused. Nguyên nhân có thể là tiến trình chỉ bind `127.0.0.1`. Cần xác nhận listener, cấu hình bind `0.0.0.0` hoặc Pod IP phù hợp và kiểm thử lại từ **Pod client khác**. Không sửa `containerPort` để “mở” cổng.

### Tình huống B — Service có ClusterIP nhưng mọi Pod backend đều NotReady

Client vẫn tra DNS ra ClusterIP; tuy nhiên EndpointSlice thiếu endpoint Ready, hoặc endpoints có `ready: false`. Đây không phải lỗi DNS. Cần chẩn đoán readiness, startup/sidecar, nhãn selector, config app và tài nguyên.

### Tình huống C — Pod truy cập nội bộ cùng node được nhưng khác node timeout

Khả năng lỗi nằm ở CNI routing giữa node, encapsulation, firewall underlay, MTU hoặc network policy. Hãy đối chiếu Pod/node IP và thử đúng port/protocol. Nếu lỗi xuất hiện sau đổi network overlay/VPC, liên hệ nhóm nền tảng; không vô hiệu hóa toàn bộ firewall để thử.

### Tình huống D — NodePort chỉ hoạt động trên một số node

Tìm `Service.spec.externalTrafficPolicy`, local endpoint Ready, firewall/security group, load balancer health check và mô hình dataplane. Với `Local`, node thiếu local endpoint có thể không xử lý external traffic như node có backend; đây có thể là chủ đích bảo toàn source IP, không phải tất cả node cùng bị lỗi.

### Tình huống E — Client ngoài không phân giải tên `web.net-lab.svc.cluster.local`

DNS này dành cho phân giải trong cluster theo cấu hình thông thường. Muốn public/private client ngoài truy cập, cần thiết kế đường LoadBalancer/Ingress/Gateway hoặc DNS/routing private được phê duyệt. Không public hóa CoreDNS chỉ để client ngoài tra được tên nội bộ.

### Tình huống F — Dịch vụ ngoài chỉ thấy một IP NAT

Pod có IP 10.x nhưng API đối tác thấy IP gateway. Đó là hành vi SNAT egress thông thường, không chứng minh Pod mất IP riêng. Cần dùng egress IP/gateway được quản trị cho allowlist và xác minh path thực; đừng dùng `externalTrafficPolicy` để giải quyết **lưu lượng outbound**.

## 12. Bài tập và câu hỏi tự kiểm tra

### 12.1 Bài tập phân biệt địa chỉ

Cho một hệ thống giả định:

| Thành phần | Giá trị |
|---|---|
| Node A InternalIP | `192.168.10.11` |
| Node B InternalIP | `192.168.10.12` |
| Pod frontend trên Node A | `10.244.1.10` |
| Pod web-1 trên Node A | `10.244.1.21:80` |
| Pod web-2 trên Node B | `10.244.2.31:80` |
| Service web | `10.96.20.50:8080`, `targetPort: 80` |

Trả lời:

1. Pod frontend gọi `http://web.net-lab.svc:8080/` thì DNS thường trả địa chỉ nào?
2. Dataplane có thể chọn những địa chỉ đích backend nào khi cả hai Pod Ready?
3. Khi web-2 bị xóa và tạo lại với Pod IP mới, client dùng Service DNS có cần sửa code không?
4. Nếu frontend gọi `10.244.2.31:80` trực tiếp, Service selector có tham gia chọn backend không?
5. Nếu node B có IP hạ tầng riêng, có nghĩa web-2 phải nghe ở `192.168.10.12:80` không?
6. Vì sao `containerPort: 80` không chứng minh Nginx thực sự đã bind socket?

**Gợi ý:** (1) ClusterIP 10.96.20.50 trong mô hình IPv4 giả định. (2) 10.244.1.21:80 hoặc 10.244.2.31:80. (3) Không, nếu Service/EndpointSlice được cập nhật đúng; kết nối đang tồn tại vẫn có thể gián đoạn. (4) Không, gọi trực tiếp Pod IP bỏ qua Service VIP. (5) Không, Pod thông thường có network namespace/IP riêng. (6) Đây chỉ là khai báo metadata.

### 12.2 Bài tập đường lưu lượng

**Bài A:** Client ở namespace `billing` gọi Service `web` trong `net-lab`. Viết tên DNS nên dùng; nêu vì sao chỉ `web` không chắc tới đúng Service.

**Bài B:** Từ Pod client, `nslookup web.net-lab.svc` thành công nhưng `wget web.net-lab.svc:8080` timeout. Lập cây kiểm tra từ Service port → selector → EndpointSlice Ready → listener Pod → NetworkPolicy → dataplane.

**Bài C:** Service có `type: ClusterIP`, user muốn truy cập từ máy cá nhân. Chọn giữa `kubectl port-forward` để debug tạm và một cấu hình LoadBalancer/Ingress/Gateway được cấp phép để phục vụ thực; so sánh phạm vi kiểm chứng.

**Bài D:** Sau khi bật NetworkPolicy default-deny egress trên Pod frontend, ứng dụng không phân giải DNS Service. Cần xem rule nào tới DNS và các đường Service/backend? Vì sao không nên mở toàn bộ egress vô hạn?

**Bài E:** Trong cluster dual-stack, Service có thể có cả IPv4/IPv6. Lệnh nào đọc `clusterIPs/ipFamilies` và `podIPs`? Nếu client chỉ hỗ trợ IPv4, cần kiểm tra điều gì về cách DNS/service trả lời?

### 12.3 Câu hỏi kiểm tra kiến thức

1. Node IP, Pod IP và ClusterIP khác nhau về vòng đời và mục đích ra sao?
2. Container trong cùng Pod có chia sẻ Pod IP và port namespace không?
3. Khi nào có thể gọi container B qua `127.0.0.1` từ container A?
4. Vì sao app bind `127.0.0.1` có thể khiến Service không truy cập được?
5. Điều kiện Pod-to-Pod không NAT giữa node có cấm CNI dùng overlay tunnel không?
6. CNI thường chịu trách nhiệm những gì, còn Service dataplane xử lý phần nào?
7. ClusterIP có phải một IP được bind trên interface mạng vật lý của một Pod không?
8. EndpointSlice chứa những trường quan trọng nào để Service chọn backend?
9. Pod `Running` nhưng `Ready=False` có luôn là backend được chọn cho traffic mới không?
10. Vì sao Service có `publishNotReadyAddresses: true` là ngoại lệ khi đọc `ready`?
11. `port`, `targetPort` và `containerPort` có thể là ba giá trị khác nhau không?
12. Gọi `kubectl port-forward` thành công chứng minh được và không chứng minh được điều gì?
13. Vì sao Service name `web` có thể khác nhau giữa hai namespace?
14. Khi nào nên dùng headless Service thay vì ClusterIP?
15. Các điều kiện khiến NodePort/LoadBalancer Service từ bên ngoài không kết nối được?
16. `externalTrafficPolicy: Local` ảnh hưởng source IP và local endpoint thế nào?
17. Vì sao egress từ Pod ra Internet có thể hiện IP NAT gateway?
18. NetworkPolicy có thay thế TLS/RBAC và kiểm tra danh tính ứng dụng không?
19. Vì sao `kubectl get pods` thành công không bảo đảm Pod-to-Pod traffic hoạt động?
20. Vì sao không nên hard-code Pod IP của Deployment vào cấu hình của client khác?

**Đáp án ngắn:** (1) Node IP thuộc máy, Pod IP thuộc instance, ClusterIP thuộc Service logic. (2) Có, Pod bình thường chia sẻ network namespace. (3) Khi B nghe trong cùng Pod namespace. (4) Listener loopback không nhận kết nối gửi tới Pod IP. (5) Không, underlay có thể mang gói encapsulated. (6) CNI định tuyến/kết nối Pod; Service dataplane map VIP tới endpoint. (7) Không, ClusterIP là địa chỉ ảo. (8) Addresses, ports, ready/serving/terminating, targetRef. (9) Thông thường không. (10) Có thể công bố endpoint chưa Ready với ready=true theo cấu hình Service. (11) Có; containerPort metadata, targetPort là backend port. (12) Kiểm tra đường API/kubelet tới Pod, không test toàn bộ ClusterIP. (13) DNS/search namespace, Service namespaced. (14) Khi cần discovery từng endpoint/identity, không muốn VIP. (15) LB/controller/firewall/node route/endpoint. (16) Đường Local dùng local backend, thường giữ client source IP nhưng giảm tập node có thể nhận. (17) Cơ chế SNAT egress. (18) Không. (19) Đường API khác đường dataplane. (20) Pod có thể bị thay IP khi reschedule/rollout.

## Tài liệu tham khảo chính thức

- [Kubernetes: Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — các thành phần network và mô hình kết nối trong cluster.
- [Kubernetes: Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Service, DNS, Ingress/Gateway, network policy.
- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer, headless, port/targetPort.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — địa chỉ backend và điều kiện endpoint.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — tên DNS, namespace và Pod search domains.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — pod/namespace selectors, ingress/egress và yêu cầu CNI enforcement.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — thứ tự kiểm tra DNS, Service, Endpoints và Pod.
- [Kubernetes: Pod Networking](https://kubernetes.io/docs/concepts/services-networking/) — cơ chế chuyển gói Pod-to-Pod và plugin mạng.

## Kết luận

Hãy xem **Node IP** là địa chỉ hạ tầng, **Pod IP** là địa chỉ của một phiên bản workload, còn **Service ClusterIP/DNS** là địa chỉ logic giúp client không phụ thuộc sự thay đổi của backend. **CNI** tạo đường mạng để Pod giao tiếp trong và giữa các node; **Service dataplane** dùng EndpointSlice để chuyển lưu lượng từ ClusterIP/Service port tới Pod IP/targetPort; **DNS** biến tên Service thành địa chỉ phù hợp, còn **readiness và NetworkPolicy** ảnh hưởng endpoint nào đủ điều kiện phục vụ và traffic nào được phép. Lưu lượng **vào cluster** qua NodePort/LoadBalancer/Ingress/Gateway và lưu lượng **ra ngoài** qua route/NAT/egress gateway là những đường khác nhau, cần debug đúng tầng. Khi vận hành, kiểm tra **context → địa chỉ → DNS → Service selector → EndpointSlice → listener → CNI/dataplane → policy → request thực** trước khi thay đổi network production.
