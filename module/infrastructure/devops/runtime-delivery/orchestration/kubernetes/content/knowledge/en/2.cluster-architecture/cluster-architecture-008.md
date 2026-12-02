# Vai trò CNI, CSI, DNS và tích hợp nhà cung cấp hạ tầng

> **Chương:** Kiến trúc cụm  
> **Ngữ cảnh:** Trong Kubernetes, Pod, Deployment và Service mô tả workload và trạng thái mong muốn, nhưng một cluster vận hành được còn cần **mạng Pod**, **khả năng phân giải tên**, **lưu trữ bền vững** và **tích hợp với hạ tầng thực tế**. Các lớp đó thường được hiện thực bởi CNI, DNS, CSI và cloud controller hoặc các giải pháp tương đương. Hiểu đúng ranh giới của chúng giúp triển khai, cập nhật, giám sát và khắc phục sự cố theo bằng chứng, tránh nhầm lỗi ứng dụng với lỗi hạ tầng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **CNI (Container Network Interface)**, **CSI (Container Storage Interface)**, **DNS trong cluster** và **tích hợp nhà cung cấp hạ tầng** theo mục đích, thành phần thực thi và tài nguyên liên quan.
2. Giải thích đường đi của một Pod từ lúc được schedule đến khi có IP, truy cập Service, phân giải tên và gắn volume.
3. Mô tả vai trò của `kubelet`, container runtime, CNI plugin, CoreDNS, kube-proxy hoặc dataplane thay thế, CSI driver, `cloud-controller-manager` và các controller bổ trợ.
4. Phân tích tác động của `NetworkPolicy`, `StorageClass`, `PersistentVolumeClaim`, `VolumeSnapshot` và Service `LoadBalancer`, cùng các giới hạn phụ thuộc môi trường.
5. Thực hành các lệnh `kubectl` để quan sát, xác minh và khoanh vùng sự cố mạng, DNS, storage, cân bằng tải hạ tầng.
6. Đánh giá tính di động của manifest và phân công trách nhiệm giữa đội ứng dụng, đội vận hành cluster và nhà cung cấp.

---

## 1. Bốn năng lực khác nhau trong cùng một cluster

Một Pod thường cần ít nhất bốn loại năng lực:

- **Kết nối:** Có địa chỉ IP và giao tiếp với Pod khác hoặc dịch vụ bên ngoài. Lớp này liên quan đến CNI và hạ tầng mạng.
- **Khám phá dịch vụ:** Từ tên như `orders.default.svc.cluster.local` tìm được địa chỉ cần liên hệ. Lớp này liên quan đến DNS, thường do CoreDNS cung cấp.
- **Lưu trữ:** Gắn một volume vào container, có thể sử dụng dữ liệu sau khi Pod bị thay thế. Lớp này thường do Kubernetes volume controllers và CSI driver phối hợp.
- **Tài nguyên hạ tầng:** Cung cấp hoặc quản lý node, route, load balancer và dịch vụ cloud tương ứng. Lớp này có thể liên quan đến `cloud-controller-manager`, node provisioner hoặc integration riêng của nhà cung cấp.

| Công nghệ/cơ chế | Câu hỏi nó giải quyết | Đầu vào/đối tượng liên quan | Điều nó **không** tự giải quyết |
| --- | --- | --- | --- |
| **CNI** | Pod được nối vào mạng ra sao? | Pod sandbox, cấu hình mạng và plugin CNI | Tên DNS, lưu lượng HTTP đúng, Service API tự hoạt động |
| **DNS trong cluster** | Tên Service/Pod phân giải thành địa chỉ nào? | Service, EndpointSlice, chính sách DNS Pod, CoreDNS | Routing, firewall, bảo đảm ứng dụng ở đích khỏe |
| **CSI** | Volume được cấp phát, attach và mount như thế nào? | StorageClass, PV, PVC, Pod volume, CSI driver | Backup nhất quán giao dịch, replication ứng dụng |
| **Cloud/infrastructure integration** | Ai cấp node, địa chỉ ngoài, load balancer và kết nối với hạ tầng? | Node, Service `LoadBalancer`, cloud controller, provider API | Logic nghiệp vụ, mọi loại autoscaling hoặc quản trị dữ liệu |
| **Service dataplane** | Lưu lượng tới Service IP đi vào endpoint nào? | Service, EndpointSlice, kube-proxy hoặc cơ chế tương đương | CNI, DNS hoặc cân bằng tải HTTP tự động thay thế nhau |

Các lớp **phối hợp** nhưng không thay thế nhau. Ví dụ, `nslookup` trả đúng IP không chứng minh Pod có thể mở TCP tới IP đó; PVC `Bound` không chứng minh dữ liệu đã được sao lưu; Service có `EXTERNAL-IP` không chứng minh chứng chỉ TLS và ứng dụng đều hoạt động.

### 1.1. Sơ đồ phân lớp kiến trúc

```mermaid
flowchart TB
    C["Client bên ngoài"] --> LB["Load balancer / Gateway của hạ tầng"]
    LB --> SVC["Service và dataplane"]
    subgraph CLUSTER["Kubernetes cluster"]
        API["API server / controllers / scheduler"]
        subgraph NODE["Worker node"]
            K["kubelet + container runtime"]
            CNI["CNI plugin và mạng Pod"]
            APP["Pod: ứng dụng"]
            K --> APP
            CNI <--> APP
        end
        DNS["CoreDNS / DNS cluster"]
        CSI["CSI controller + CSI node plugin"]
        STORE["Volume / storage backend"]
        API --> K
        API --> DNS
        API --> CSI
        CSI --> STORE
        STORE --> APP
        SVC --> CNI
        APP -. truy vấn tên .-> DNS
    end
    CLOUD["Provider API / cloud controller / hạ tầng"] -. hiện thực LB, node, storage .-> LB
    CLOUD -. tích hợp .-> API
```

Sơ đồ mang tính khái niệm: đường nét không thể hiện toàn bộ các gói tin hay lời gọi API. Nhiều add-on chạy dưới dạng Pod; DNS, CSI controller hoặc LoadBalancer có thể được quản lý bởi dịch vụ bên ngoài cluster.

### 1.2. Nhớ ba ranh giới quan trọng

1. **Control plane khai báo và điều phối; dataplane thực thi.** Đối tượng Service được lưu qua API server, nhưng gói tin đi qua cơ chế chuyển tiếp mạng đang dùng; PV/PVC được khai báo qua API, nhưng I/O cuối cùng do filesystem, driver và hệ thống lưu trữ thực hiện.
2. **Chuẩn giao diện không đồng nghĩa một bản cài đặt cụ thể.** CNI và CSI là giao diện/tập quy ước tích hợp; plugin/driver như các giải pháp mạng hoặc lưu trữ mới hiện thực chức năng. Các triển khai khác nhau có tính năng và giới hạn khác nhau.
3. **Managed cluster không có cấu hình giống nhau.** Nhà cung cấp có thể quản lý control plane, CNI, CSI hoặc load balancer tùy dịch vụ. Không thể suy ra mọi khả năng chỉ từ việc cluster chạy trên cloud.

---

## 2. CNI: kết nối Pod với mạng của cluster

### 2.1. CNI là gì?

**Container Network Interface (CNI)** là tập đặc tả để phần mềm thực thi container yêu cầu plugin thiết lập và dọn dẹp kết nối mạng. Trong Kubernetes, kubelet phối hợp với **container runtime tương thích CRI**; runtime và phần tích hợp mạng sử dụng cấu hình/plugin CNI để tạo network namespace, interface, địa chỉ và route cần thiết cho Pod sandbox.

CNI không phải tên một sản phẩm cụ thể. Các giải pháp mạng Kubernetes có thể dùng CNI để kết nối Pod, đồng thời triển khai route, overlay, NetworkPolicy hoặc Service dataplane bằng các thành phần bổ sung. Ví dụ thường thấy là Calico, Cilium, Flannel và các plugin của nhà cung cấp; **không được mặc định** chúng có cùng khả năng bảo mật hoặc cùng cơ chế Service.

### 2.2. Mô hình mạng Pod của Kubernetes

Các giả định mạng nền tảng thường dùng:

- Mỗi Pod có một địa chỉ IP trong mạng Pod tại một thời điểm; container **trong cùng Pod** chia sẻ network namespace, IP và cổng mạng, có thể giao tiếp bằng `localhost`.
- Pod khác nhau có thể giao tiếp qua IP theo mô hình mạng của cluster, nếu routing và chính sách cho phép. Cơ chế thực tế phụ thuộc CNI, firewall, route và cấu hình hạ tầng.
- Pod có thể bị xóa và tạo lại với **IP khác**; client nên dùng Service hoặc cơ chế discovery ổn định thay vì lưu cứng Pod IP.
- NetworkPolicy, firewall, hệ thống mesh hay cấu hình mạng khác có thể giới hạn lưu lượng. Địa chỉ tồn tại không đảm bảo mọi kết nối đều thành công.

Đừng nhầm **Pod IP** với **Service ClusterIP**:

| Địa chỉ | Ai tạo/quản lý | Tính chất |
| --- | --- | --- |
| **Pod IP** | Mạng Pod/CNI và phần tích hợp cấp địa chỉ | Thuộc vòng đời Pod; thay đổi khi Pod thay thế |
| **Service ClusterIP** | Kubernetes cấp cho Service qua API; dataplane hiện thực chuyển tiếp | Địa chỉ logic ổn định khi Service tồn tại, không gắn vào một container |
| **External IP / địa chỉ LoadBalancer** | Provider, LB controller hoặc hệ thống mạng ngoài tùy cấu hình | Cho phép truy cập qua hạ tầng ngoài; không tự tồn tại trên mọi cluster |
| **Node IP** | Mạng và hạ tầng node | Địa chỉ của máy chạy kubelet/runtime; khác mạng Pod |

CNI chủ yếu giải quyết mạng Pod; việc hiện thực Service IP thường thuộc **kube-proxy hoặc một dataplane thay thế**. Một số giải pháp CNI cung cấp luôn dataplane Service, nhưng đó là năng lực **của sản phẩm triển khai**, không phải yêu cầu chung của giao diện CNI.

### 2.3. Pod nhận mạng vào thời điểm nào?

Một quy trình điển hình:

1. Deployment/ReplicaSet controller tạo đối tượng Pod.
2. Scheduler chọn node phù hợp; API server ghi binding.
3. Kubelet trên node thấy Pod được phân công và yêu cầu runtime chuẩn bị sandbox.
4. Runtime phối hợp phần CNI để tạo network namespace, gắn interface, cấp IP và route.
5. Runtime tạo container ứng dụng trong môi trường của Pod; kubelet chạy probe và báo trạng thái.
6. Khi Pod bị xóa, runtime/CNI thực hiện dọn cấu hình mạng theo cơ chế thích hợp.

```mermaid
sequenceDiagram
    participant API as API server
    participant SCH as Scheduler
    participant K as Kubelet
    participant CRI as Container runtime
    participant CNI as CNI / network plugin
    participant P as Pod container
    SCH->>API: Gán Pod vào node
    K->>API: Theo dõi Pod được phân công
    K->>CRI: Tạo Pod sandbox
    CRI->>CNI: Thiết lập mạng sandbox
    CNI-->>CRI: Interface, IP, route
    CRI->>P: Tạo và chạy container
    K->>API: Cập nhật Pod status
```

Đây là luồng khái niệm của triển khai CRI/CNI phổ biến; chi tiết thứ tự lệnh hoặc cách runtime quản lý sandbox thay đổi theo phiên bản và plugin.

**Nếu CNI hỏng, Pod có thể không vượt qua giai đoạn sandbox**, xuất hiện Events như `FailedCreatePodSandBox` hoặc node báo vấn đề về mạng. Lỗi này khác với container ứng dụng `CrashLoopBackOff`, nơi sandbox đã được tạo nhưng tiến trình ứng dụng liên tục thoát hoặc bị restart.

### 2.4. Mạng cùng node và khác node

Trong node, plugin có thể sử dụng cặp virtual Ethernet (`veth`), bridge hoặc cơ chế khác để nối Pod vào mạng. Qua nhiều node, triển khai có thể dùng:

- **Overlay/tunneling:** ví dụ đóng gói traffic qua VXLAN hoặc giải pháp tương đương.
- **Underlay/native routing:** tuyến mạng thực biết được subnet/IP của Pod thông qua routing và quảng bá tuyến thích hợp.
- **eBPF và tích hợp kernel:** có thể thay đổi cách xử lý gói tin và chính sách, tùy sản phẩm.

Cả ba chỉ là nhóm cách tiếp cận. Việc chọn giải pháp liên quan MTU, latency, khả năng quan sát, địa chỉ mạng, firewall, kết nối đa vùng và yêu cầu bảo mật. CNI được cài đặt không đồng nghĩa mọi node/vùng đã có route hoạt động.

**Ví dụ lỗi khác node:** hai Pod ở cùng node kết nối được, nhưng hai Pod trên hai node không thể liên hệ. Những nghi vấn chính gồm tunnel bị chặn, route thiếu, MTU không phù hợp, firewall giữa node, địa chỉ IP bị trùng hoặc lỗi agent CNI. DNS không phải nơi đầu tiên nên sửa nếu kết nối **trực tiếp Pod IP** cũng thất bại.

### 2.5. NetworkPolicy nằm ở đâu?

`NetworkPolicy` là **đối tượng Kubernetes API** khai báo chính sách được phép truy cập Pod nào, theo các loại ingress/egress, nguồn/đích và cổng được hỗ trợ. Chính sách chỉ được **thực thi khi CNI/network implementation hỗ trợ và kích hoạt NetworkPolicy**.

Ví dụ giới hạn ingress đến Pod `app: orders` trên cổng 8080, chỉ cho phép từ các Pod gắn nhãn `app: frontend` **trong cùng namespace**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: demo-architecture
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

**Điều cần hiểu:** Khi một Pod được chọn bởi policy có `policyTypes: [Ingress]`, các kết nối ingress vào Pod đó bị giới hạn theo các rule ingress cho phép, kết hợp với các NetworkPolicy khác có thể cũng chọn Pod. Ví dụ trên không cấu hình egress. `NetworkPolicy` dùng các rule **cho phép**, không dùng thứ tự rule kiểu firewall truyền thống.

Không áp dụng trực tiếp ví dụ cho ứng dụng thật trước khi xác nhận CNI hỗ trợ policy, namespace/labels, port, các luồng nội bộ và cơ chế kiểm thử. NetworkPolicy cũng **không thay** authentication/authorization của API nghiệp vụ.

### 2.6. Các lỗi CNI thường gặp

| Dấu hiệu | Điều cần phân biệt | Hướng kiểm tra |
| --- | --- | --- |
| Node `NotReady`, báo network plugin chưa sẵn sàng | Network agent hoặc runtime/CNI trên node | `kubectl describe node`, Pod của CNI, log agent/runtime theo quyền |
| `FailedCreatePodSandBox` | Chưa tạo được môi trường mạng cho Pod | Pod Events, trạng thái CNI ở node, địa chỉ IP còn khả dụng |
| Pod IP cùng node thông, khác node không thông | Route/tunnel/firewall/MTU liên node | Vị trí Pod, packet path, hạ tầng giữa các node |
| Pod IP thông nhưng Service IP không thông | Dataplane Service/EndpointSlice/NetworkPolicy | `get service,endpointslice`, kube-proxy hoặc thành phần tương đương |
| Kết nối IP thông nhưng hostname thất bại | DNS/resolver | `/etc/resolv.conf`, CoreDNS, `nslookup` |
| Chỉ vài luồng bị chặn | NetworkPolicy, firewall hoặc app | Policy selector, ingress/egress, port thực tế |

**Giới hạn suy luận:** Một thông báo `FailedCreatePodSandBox` còn có thể liên quan runtime hoặc lỗi node khác. Phải đọc Events và logs cụ thể trước khi kết luận.

---

## 3. DNS: từ tên Service đến địa chỉ cần kết nối

### 3.1. DNS làm gì trong Kubernetes?

Pod và Service có vòng đời động. Một tên như `orders.demo-architecture.svc.cluster.local` giúp ứng dụng khám phá Service mà không cần biết IP các Pod phía sau.

Phần lớn cluster cài **CoreDNS** làm DNS server nội bộ, thường được cung cấp qua một Service tên `kube-dns` trong namespace `kube-system`. Đây là **cách triển khai phổ biến**, không phải yêu cầu mọi cluster phải có đúng tên, địa chỉ, image hoặc domain.

Trong quá trình tạo Pod, kubelet thiết lập cấu hình resolver theo `dnsPolicy` và cấu hình cluster. Ứng dụng gửi DNS query tới địa chỉ nameserver được cấu hình. CoreDNS có thể quan sát tài nguyên Service/EndpointSlice qua Kubernetes API và trả bản ghi tên tương ứng.

```mermaid
sequenceDiagram
    participant APP as Ứng dụng trong Pod
    participant RES as Resolver trong Pod
    participant DNS as CoreDNS
    participant API as Kubernetes API
    participant NET as Mạng / Service dataplane
    participant SVC as Service backend
    APP->>RES: Phân giải orders
    RES->>DNS: DNS query theo search domains
    DNS->>API: Watch/cache Service và EndpointSlice
    DNS-->>RES: Service IP hoặc endpoint IP
    RES-->>APP: Trả địa chỉ
    APP->>NET: Kết nối TCP/HTTP tới địa chỉ
    NET->>SVC: Chuyển tới backend khi áp dụng
```

DNS **chỉ trả thông tin tên**. Bước kết nối tiếp theo phụ thuộc CNI, routing, Service dataplane, NetworkPolicy và tiến trình ứng dụng.

### 3.2. Tên DNS thường dùng

Với Service tên `orders` ở namespace `demo-architecture` và cluster domain mặc định `cluster.local`:

| Tên dùng từ client | Điều kiện/ý nghĩa |
| --- | --- |
| `orders` | Thường được phân giải như Service trong cùng namespace nhờ DNS search domain của Pod |
| `orders.demo-architecture` | Có thể phân giải nhờ search suffix trong cấu hình Pod |
| `orders.demo-architecture.svc.cluster.local` | Tên đầy đủ theo quy ước của cluster domain mặc định |
| `orders.demo-architecture.svc.cluster.local.` | Tên tuyệt đối, dấu chấm cuối chỉ rõ không áp dụng DNS search suffix |

`cluster.local` **có thể được thay đổi** khi cài cluster. Hãy quan sát `/etc/resolv.conf` thay vì đưa một domain cố định vào mọi môi trường.

Ví dụ `/etc/resolv.conf` trong Pod thường trông tương tự:

```text
nameserver 10.x.y.z
search demo-architecture.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Địa chỉ nameserver và cấu hình có thể khác; khi dùng NodeLocal DNSCache, nameserver có thể trỏ đến địa chỉ cache cục bộ. `ndots` quyết định khi nào resolver thử tên đầy đủ hay thêm các search suffix, có thể ảnh hưởng số lượng query và độ trễ khi ứng dụng gọi tên bên ngoài cluster. Không phải mọi thư viện DNS đều có hành vi hoàn toàn giống nhau.

### 3.3. `ClusterIP`, headless Service và `ExternalName`

**Service loại `ClusterIP`:** truy vấn tên Service thông thường trả ClusterIP (A cho IPv4, AAAA cho IPv6 khi áp dụng). Dataplane Service chọn endpoint phù hợp cho kết nối.

**Headless Service (`clusterIP: None`):** không cấp ClusterIP. DNS có thể trả địa chỉ các endpoint/Pod liên quan để client tự lựa chọn, tùy selector, readiness và cấu hình. Đây là cơ chế thường dùng cho service discovery của workload stateful; không có cùng đường chuyển tiếp qua ClusterIP như Service thông thường.

**`ExternalName`:** Kubernetes DNS trả alias kiểu CNAME đến một tên DNS bên ngoài được cấu hình; không tạo proxy hay ánh xạ cổng như Service có endpoint thông thường. Khi dùng HTTP/TLS, phải lưu ý hostname trong yêu cầu và chứng chỉ có thể không khớp với bí danh Service nội bộ.

Ví dụ headless Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database-headless
  namespace: demo-architecture
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: tcp
      port: 5432
      targetPort: 5432
```

Một Service có port đặt tên cũng có thể tạo bản ghi DNS kiểu SRV. Ví dụ với port tên `tcp`, tên SRV theo dạng `_tcp._tcp.database-headless.demo-architecture.svc.cluster.local` (phần đầu là **tên port**, phần sau là **giao thức TCP**). Cần tra loại bản ghi mà ứng dụng/client hỗ trợ; đa số ứng dụng phổ thông chỉ cần bản ghi A/AAAA.

### 3.4. Các chính sách DNS cho Pod

Một số `dnsPolicy` thường gặp:

| Chính sách | Tác dụng chính | Khi dùng |
| --- | --- | --- |
| `ClusterFirst` | Ưu tiên DNS cluster cho tên nội bộ, chuyển tiếp truy vấn khác theo cấu hình | Mặc định điển hình với Pod thông thường |
| `Default` | Kế thừa cách cấu hình DNS từ node theo hành vi kubelet | Khi muốn sử dụng resolver node |
| `None` | Tự khai báo cấu hình DNS của Pod với `dnsConfig` | Trường hợp yêu cầu DNS tùy chỉnh |
| `ClusterFirstWithHostNet` | Dùng DNS cluster khi Pod sử dụng `hostNetwork: true` | Khi hostNetwork Pod cần truy vấn tên Service nội bộ |

Tùy chọn `dnsConfig` cho phép bổ sung nameserver, searches và options trong giới hạn được hỗ trợ. Thay DNS tùy tiện có thể làm hỏng discovery Service, nên phải xác nhận yêu cầu rồi kiểm thử.

### 3.5. Caching, readiness và các tình huống dễ nhầm

- **DNS cache:** CoreDNS hoặc NodeLocal DNSCache có thể cache bản ghi; client/runtime cũng có thể cache. Vì vậy khi IP thay đổi, query có thể chưa phản ánh ngay tại mọi nơi tùy TTL và cache.
- **Pod readiness:** thông tin endpoint của headless Service thường liên quan readiness, ngoại trừ các cấu hình đặc biệt như `publishNotReadyAddresses`. Có DNS name không nghĩa backend đang nhận request.
- **Thay đổi Service selector:** nếu Service không tìm được Pod phù hợp, ClusterIP có thể vẫn phân giải nhưng không có endpoint để chuyển tiếp.
- **DNS lỗi với IP vẫn thông:** nếu truy cập trực tiếp IP thành công còn hostname thất bại, ưu tiên xem DNS policy, DNS server, search suffix, cache và đường mạng tới DNS. Đừng sửa lệnh `kubectl apply` hoặc CSI trước khi có bằng chứng.

### 3.6. Lệnh kiểm tra DNS

Trên cluster có quyền tạo Pod debug:

```bash
# Tên Service DNS thường dùng; tùy cluster có thể khác
kubectl -n kube-system get service kube-dns
kubectl -n kube-system get pods -o wide

# Tạo Pod debug trong namespace có sẵn (ví dụ default)
kubectl -n default run dns-check \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n default wait --for=condition=Ready pod/dns-check --timeout=90s
kubectl -n default exec dns-check -- cat /etc/resolv.conf
kubectl -n default exec dns-check -- nslookup kubernetes.default.svc
kubectl -n default exec dns-check -- nslookup kubernetes.default.svc.cluster.local

kubectl -n default delete pod dns-check
```

Nếu `cluster.local` đã được thay đổi, phép thử FQDN cần sửa theo cluster domain thực. Nếu Pod debug không `Ready`, hãy kiểm tra CNI/scheduling/runtime trước khi kết luận DNS lỗi. Nếu Service `kube-dns` không tồn tại, phải xác minh giải pháp DNS mà cluster đang dùng.

---

## 4. CSI: đưa dữ liệu bền vững vào Pod

### 4.1. CSI là gì?

**Container Storage Interface (CSI)** là giao diện chuẩn để Kubernetes tích hợp hệ thống lưu trữ thông qua driver bên ngoài. Driver có thể làm việc với cloud block storage, network filesystem, hệ thống lưu trữ tại data center hoặc sản phẩm lưu trữ phân tán.

CSI tạo ra sự phân tách:

- **Kubernetes API** mô tả yêu cầu lưu trữ: `StorageClass`, `PersistentVolumeClaim` (PVC), `PersistentVolume` (PV).
- **CSI controller và các thành phần hỗ trợ** xử lý những thao tác theo nhu cầu như cấp phát, xóa, attach/detach hoặc snapshot, tùy khả năng driver.
- **CSI node plugin và kubelet** phối hợp chuẩn bị, stage/publish và mount volume cho Pod trên node.
- **Storage backend** thực sự lưu dữ liệu, cung cấp throughput, độ bền vững, replication và các giới hạn kỹ thuật theo sản phẩm.

CSI không phải database. CSI cũng không tự biết transaction nào đang mở để đảm bảo ứng dụng có thể khôi phục nhất quán.

### 4.2. Các đối tượng lưu trữ liên quan

| Đối tượng | Vai trò | Ai khai báo/quản lý |
| --- | --- | --- |
| `StorageClass` | Mô tả loại lưu trữ, provisioner, tham số, `reclaimPolicy`, `volumeBindingMode`... | Thường do platform/storage admin cung cấp |
| `PersistentVolumeClaim` (PVC) | Yêu cầu dung lượng, access mode và StorageClass | Thường do ứng dụng hoặc StatefulSet tạo |
| `PersistentVolume` (PV) | Tài nguyên volume mà Kubernetes biết, với thông tin storage backend | Cấp sẵn hoặc do provisioner động tạo |
| `CSIDriver` / `CSINode` | Công bố driver và thông tin tích hợp CSI | CSI driver cùng các thành phần quản lý |
| `VolumeAttachment` | Theo dõi attach volume vào node nếu driver dùng attach | Thành phần volume/CSI liên quan |
| `VolumeSnapshotClass` / `VolumeSnapshot` | Mô tả snapshot nếu cluster có Snapshot API/controller hỗ trợ | Admin cung cấp class; ứng dụng/backup tạo yêu cầu |

Sự tồn tại của một đối tượng API không bảo đảm backend đã sẵn sàng. PVC có thể còn `Pending`; Pod có thể bị chặn ở `ContainerCreating` nếu volume không attach/mount được dù PVC đã `Bound`.

### 4.3. Luồng cấp phát và sử dụng volume

```mermaid
sequenceDiagram
    participant APP as PVC / Pod manifest
    participant API as API server
    participant PROV as CSI external-provisioner
    participant BACK as Storage backend
    participant SCH as Scheduler
    participant ATT as Attach/detach controller + CSI
    participant K as Kubelet + CSI node plugin
    APP->>API: Tạo PVC và Pod
    API-->>PROV: PVC cần provision
    PROV->>BACK: Yêu cầu tạo volume
    BACK-->>PROV: Volume được cấp
    PROV->>API: Tạo/cập nhật PV-PVC binding
    SCH->>API: Chọn node theo ràng buộc
    ATT->>BACK: Attach volume nếu cần
    K->>BACK: Stage/publish hoặc mount volume
    K->>API: Pod trạng thái chạy
```

Sơ đồ mô tả **một trường hợp thường gặp**. Thứ tự provision và chọn node có thể thay đổi theo `volumeBindingMode`; không phải driver nào cũng cần attach; volume dạng filesystem hay block có các bước chuẩn bị khác nhau. Không nên xem sơ đồ là một chuỗi RPC đồng bộ cố định.

### 4.4. `volumeBindingMode`: vì sao PVC có thể chờ mà không bị lỗi?

Hai chế độ thường gặp trong StorageClass:

- **`Immediate`:** provision/bind volume sau khi PVC được tạo, không nhất thiết đợi Pod dùng PVC.
- **`WaitForFirstConsumer`:** trì hoãn quyết định bind/provision đến khi có Pod sử dụng PVC để scheduler xét ràng buộc node, topology, zone, affinity và storage.

Ví dụ một cluster có storage volume ràng buộc theo availability zone. Nếu cấp volume quá sớm ở zone A nhưng scheduler đặt Pod ở zone B, Pod có thể không mount được. `WaitForFirstConsumer` cho phép thông tin vị trí Pod tham gia quyết định tạo/chọn volume.

Khi dùng `WaitForFirstConsumer`, PVC `Pending` **trước khi có Pod tiêu thụ** có thể là hành vi dự kiến. Hãy xem `kubectl describe pvc`, StorageClass, Events và Pod trước khi gọi đó là sự cố. Cơ chế cụ thể còn tùy scheduler và driver.

### 4.5. Access mode và hiểu lầm phổ biến

| Mode | Ý nghĩa chính | Cần nhớ |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Mount read-write theo một node tại một thời điểm | Không nhất thiết chỉ một Pod trên node đó |
| `ReadOnlyMany` (ROX) | Có thể mount chỉ đọc bởi nhiều node | Cần storage driver/backend hỗ trợ |
| `ReadWriteMany` (RWX) | Có thể mount read-write bởi nhiều node | Không phải block storage nào cũng hỗ trợ |
| `ReadWriteOncePod` (RWOP) | Ràng buộc để một Pod duy nhất dùng PVC read-write trong các điều kiện hỗ trợ | Có yêu cầu hỗ trợ CSI/phiên bản và không thay thế khóa dữ liệu ứng dụng |

Đừng chọn `ReadWriteMany` chỉ vì muốn scale lên nhiều replica: filesystem dùng chung không tự làm ứng dụng/database an toàn khi nhiều process cùng ghi. Ngược lại, RWO không có nghĩa nhiều Pod trên cùng node luôn bị cấm mount. Phải đọc access mode **và** giới hạn driver.

### 4.6. Vòng đời volume, xóa và mở rộng

Một PV có **reclaim policy** như:

- `Delete`: xóa tài nguyên volume của backend khi PV được thu hồi theo cơ chế provisioner.
- `Retain`: giữ tài nguyên backend để được xử lý thủ công sau khi claim không còn sử dụng.

Giá trị thực tế chịu ảnh hưởng StorageClass, PV và driver. **Xóa PVC có thể dẫn đến xóa dữ liệu vật lý** nếu PV được cấu hình thu hồi theo `Delete`. Cần xác nhận policy và backup trước thao tác xóa tài nguyên liên quan dữ liệu.

Một số StorageClass cho phép `allowVolumeExpansion`; quy trình mở rộng PVC phụ thuộc driver và filesystem, có thể cần thao tác bổ sung. Không tự giả định mọi PVC có thể thu nhỏ hoặc mở rộng tức thời.

### 4.7. Snapshot khác backup như thế nào?

Nếu cluster đã cài **VolumeSnapshot API, snapshot-controller và CSI snapshot support**, người vận hành có thể yêu cầu snapshot qua `VolumeSnapshot`. Tuy nhiên:

- Snapshot có thể chỉ phản ánh dữ liệu ở thời điểm lưu trữ, **chưa bảo đảm transaction-consistent** với database.
- Snapshot thường phụ thuộc backend hoặc vòng đời lưu trữ gốc; không mặc nhiên là bản sao ngoại tuyến độc lập.
- Phục hồi phải được kiểm thử, bao gồm schema, secret/key, data format, quyền truy cập và RPO/RTO.

Với database, backup có thể yêu cầu quiesce, dump logic, WAL/binlog hoặc cơ chế phối hợp ứng dụng. Đó là việc cần thiết kế thêm ngoài PVC/CSI.

### 4.8. YAML minh họa PVC và Pod gắn volume

Ví dụ sau dùng **StorageClass mặc định** nếu cluster có. Nếu không có mặc định, phải chọn một tên thực từ `kubectl get storageclass` và thêm `storageClassName` trong PVC trước khi apply.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: sample-data
  namespace: demo-architecture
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
  namespace: demo-architecture
spec:
  restartPolicy: Never
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          echo "Kubernetes CSI storage test" >> /data/check.txt
          sleep 3600
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: sample-data
```

Lưu thành `storage-demo.yaml`, sau đó:

```bash
kubectl get storageclass
kubectl -n demo-architecture apply -f storage-demo.yaml
kubectl -n demo-architecture get pvc,pod
kubectl -n demo-architecture describe pvc sample-data
kubectl -n demo-architecture describe pod storage-check
kubectl -n demo-architecture exec storage-check -- cat /data/check.txt
```

Khi PVC được cấp và mount thành công, file được ghi vào volume. Nếu Pod `Pending` hoặc `ContainerCreating`, kiểm tra Events, StorageClass, CSI driver, attach/mount và topology. **Không dùng dữ liệu quan trọng** trong bài thử; hãy xác nhận reclaim policy trước khi xóa PVC.

---

## 5. Tích hợp nhà cung cấp hạ tầng: cầu nối giữa Kubernetes và tài nguyên bên ngoài

### 5.1. Mô hình cloud controller

Trong kiến trúc tích hợp cloud, `cloud-controller-manager` (CCM) là thành phần kết nối Kubernetes với API của hạ tầng để hiện thực các chức năng phù hợp. Tùy provider và cách triển khai, CCM có thể đảm nhiệm:

- **Node lifecycle:** lấy thông tin địa chỉ, vùng, loại node hoặc trạng thái node từ hạ tầng.
- **Service load balancer:** yêu cầu tạo/cập nhật/xóa load balancer theo Service `type: LoadBalancer`.
- **Route controller:** cấu hình tuyến trong những mô hình mạng/provider còn sử dụng chức năng này.
- Các vòng điều khiển khác được provider hiện thực.

Không phải provider nào cũng triển khai đầy đủ mọi nhánh trên. Ở các kiến trúc hiện đại, storage thường được tách sang **CSI driver**, mạng Pod sang **CNI**, DNS ngoài sang công cụ riêng; CCM không “ôm hết” các tích hợp cloud.

### 5.2. Service `LoadBalancer` hoạt động thế nào?

Khi khai báo:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-public
  namespace: demo-architecture
spec:
  type: LoadBalancer
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Kubernetes tạo đối tượng Service. Một controller có khả năng xử lý Service `LoadBalancer` sẽ liên hệ hệ thống cân bằng tải bên ngoài hoặc mô hình tương đương để cung cấp địa chỉ và cấu hình forward. Controller cập nhật `status.loadBalancer.ingress` nếu thành công; `kubectl get svc` có thể hiển thị giá trị ở cột `EXTERNAL-IP`.

**Tạo Service không bảo đảm địa chỉ ngoài xuất hiện.** Trong cluster local, bare-metal hoặc cluster thiếu quyền/tích hợp load balancer, `EXTERNAL-IP` có thể tiếp tục ở trạng thái `<pending>`. Cũng có cluster dùng `loadBalancerClass` hoặc một controller chuyên dụng thay vì cơ chế mặc định. Tạo LoadBalancer trên cloud có thể phát sinh chi phí; chỉ dùng trong bài thử khi đã được phép.

Các chi tiết cần phối hợp gồm subnet, firewall/security group, loại IP nội bộ hay công khai, health check, routing, quota, chính sách giữ IP và quyền gọi API provider. Ứng dụng vẫn phải quản lý HTTP protocol, TLS hoặc authentication ở đúng tầng thiết kế.

### 5.3. Cloud integration không đồng nghĩa mọi add-on được cài sẵn

Các mảng sau thường do thành phần **riêng** cung cấp:

| Năng lực | Thành phần có thể triển khai | Vì sao không đồng nhất với CCM |
| --- | --- | --- |
| Mạng Pod | CNI của provider hoặc bên thứ ba | Phụ trách dataplane/route/NetworkPolicy, không chỉ API cloud |
| Lưu trữ | CSI controller/node plugin của provider | Tích hợp volume, attach/mount và provision |
| DNS trong cluster | CoreDNS hoặc dịch vụ tương đương | Trả tên Service/Pod; không phải DNS công khai |
| DNS công khai | DNS provider và công cụ như ExternalDNS nếu triển khai | Quản lý domain ngoài theo các nguồn khai báo |
| Certificate TLS | cert-manager/CA và Ingress/Gateway integration | CCM không tự cấp/chọn chính sách certificate cho ứng dụng |
| Autoscale Pod | HPA và nguồn metrics | HPA điều chỉnh replica workload |
| Autoscale node | Cluster Autoscaler, Karpenter hoặc provider-specific provisioning | Bổ sung/thu hồi capacity node; khác scheduler và HPA |
| Quan sát | Metrics, logs, traces, alerting stack | Các hành vi và chính sách do tổ chức/provider cấu hình |

Việc managed Kubernetes có cài sẵn một công cụ cụ thể cần được kiểm chứng theo phiên bản/gói dịch vụ. Không đưa ra giả định “có cloud là có auto backup, autoscaling và security policy hoàn chỉnh”.

### 5.4. Managed, self-managed và bare-metal

| Kiểu triển khai | Thường có sẵn | Việc vẫn cần xác nhận |
| --- | --- | --- |
| **Managed Kubernetes** | Control plane do provider vận hành, một số tích hợp node/network/storage/LB | Quyền API, node pool, network policy, storage classes, loại LB, quota, SLA và chi phí |
| **Self-managed trên VM cloud** | VM, mạng và dịch vụ cloud API | CCM, CNI, CSI, LB integration, DNS, HA control plane, backup/upgrade |
| **Bare-metal/on-premises** | Phần cứng và mạng do tổ chức sở hữu | Pod networking, Service external IP, BGP/L2 LB nếu dùng, CSI/NFS/SAN, routing/firewall |
| **Local cluster** | Cấu hình thuận tiện cho học tập | Không mô phỏng đủ zone, network, storage hoặc LB production |

Một giải pháp như MetalLB có thể hiện thực cấp địa chỉ cho Service `LoadBalancer` trong một số mô hình bare-metal, nhưng cần cấu hình địa chỉ và mạng phù hợp. Nó không thay thế tất cả trách nhiệm CCM hoặc mọi tầng mạng.

### 5.5. Tính di động và sự phụ thuộc provider

Manifest dùng `Deployment`, `Service`, PVC thường có phần chung, nhưng những điểm như sau có thể khóa vào môi trường:

- `StorageClass.provisioner`, tham số backend, topology và loại access mode.
- Service annotations, `loadBalancerClass`, loại load balancer, chính sách IP, internal/external.
- Plugin CNI và khả năng NetworkPolicy, egress, multi-network, dual stack.
- `nodeSelector`, label region/zone, taint, volume topology.
- Cơ chế IAM/workload identity, quản lý Secret và quyền truy cập cloud API.
- DNS public, TLS certificate, chi phí truyền dữ liệu, route liên vùng.

Khi chuyển cloud hoặc chuyển giữa on-premises và cloud, hãy xem xét **capability contract** (những năng lực ứng dụng thật sự cần), không chỉ việc manifest YAML có hợp lệ.

---

## 6. Bốn lớp phối hợp trong một request thực tế

Giả sử triển khai API `orders` với Service nội bộ và PVC cho vùng dữ liệu cần lưu:

```text
Người dùng / hệ thống bên ngoài
  → DNS public (nếu dùng) → Load balancer / Gateway / Ingress
  → Service được định tuyến bởi dataplane
  → CNI / mạng Pod → orders Pod (IP có thể thay đổi)
                            │
                            ├── DNS cluster phân giải tên database/cache
                            │      → Service của database → endpoint database
                            │
                            └── Volume đã mount qua CSI → storage backend
```

Mỗi thao tác có một **hợp đồng độc lập**:

1. **Provisioning ngoài cluster:** cloud hoặc controller LB tạo đường vào thực tế; không có controller thì Service `LoadBalancer` chỉ là khai báo.
2. **Service discovery:** Pod dùng DNS để tìm tên. DNS trả địa chỉ; không tạo đường mạng.
3. **Packet delivery:** dataplane của Service và CNI chuyển lưu lượng đến Pod. NetworkPolicy, firewall và ứng dụng quyết định kết nối có được chấp nhận.
4. **Storage:** CSI giúp volume sẵn sàng trước khi container sử dụng; database/app vẫn chịu trách nhiệm consistency, locking, backup và hành vi khi I/O lỗi.
5. **Desired state:** Kubernetes controller tạo/thay thế Pod theo khai báo. Pod mới có thể nhận IP mới, cần gắn volume tại node khác và tham gia endpoint của Service khi đủ điều kiện.
6. **Quan sát và xử lý lỗi:** log/probe/Events và metrics từ mỗi lớp cung cấp bằng chứng để xác định đoạn nào chưa hoạt động.

### 6.1. Tại sao một Pod `Running` chưa đủ?

`Pod.phase=Running` không chứng minh:

- Tên `database` phân giải được qua DNS.
- Có route tới Pod database hoặc API bên ngoài.
- Service có backend `Ready`.
- Volume đã cung cấp mức durability cần thiết cho nghiệp vụ.
- Load balancer public đã có địa chỉ/TLS hợp lệ.
- Transaction ứng dụng trả đúng kết quả.

Một Pod có thể chạy bình thường và truy cập được qua ClusterIP nhưng khách hàng ngoài Internet vẫn lỗi vì public DNS hoặc LB. Ngược lại, URL public có thể trả HTTP 200 trong khi ghi dữ liệu bị lỗi. Kiểm tra phải bao phủ **đường đi thực tế của request và dữ liệu**, không chỉ số replica.

### 6.2. Thay Pod và tính liên tục

Khi Deployment rolling update tạo Pod mới:

1. Controller tạo Pod mới theo Pod template.
2. Scheduler xét resource, node và các ràng buộc volume/topology.
3. Kubelet/runtime phối hợp CNI cấp mạng Pod; CSI mount volume nếu có.
4. Kubelet chạy readiness; EndpointSlice controller quan sát backend phù hợp.
5. DNS Service thường giữ tên; dataplane chuyển lưu lượng đến backend thích hợp.
6. LB/Gateway bên ngoài tiếp tục gửi request theo cấu hình.

Pod cũ có thể còn xử lý request trong lúc Pod mới khởi động. Ứng dụng cần **graceful shutdown**, readiness phù hợp, connection draining khi cần, và khả năng dùng dữ liệu khi nhiều phiên bản cùng hoạt động. Kubernetes không tự kiểm tra tính tương thích schema hay hợp đồng API.

---

## 7. Bài thực hành 1: xác minh CNI, DNS và Service

> Sử dụng **cluster thử nghiệm** có quyền tạo Namespace, Deployment, Service và Pod. Các bước quan sát có thể yêu cầu quyền đọc namespace `kube-system`. Kiểm tra context trước khi apply để tránh thao tác nhầm.

### 7.1. Tạo workload mẫu

Lưu thành `architecture-network-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-architecture
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-architecture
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
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-architecture
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

`nginx:stable-alpine` phù hợp thử nghiệm nhưng là **tag có thể thay đổi**. Trong production, pin image bằng digest và kiểm chứng artifact từ pipeline của bạn. Không tạo LoadBalancer ngoài cluster trong bài này để tránh phụ thuộc hoặc chi phí hạ tầng.

```bash
kubectl config current-context
kubectl apply -f architecture-network-demo.yaml
kubectl -n demo-architecture rollout status deployment/web
kubectl -n demo-architecture get deployment,pod,service -o wide
kubectl -n demo-architecture get endpointslices \
  -l kubernetes.io/service-name=web
```

**Quan sát:**

- Pod có IP và cột `NODE` cho biết vị trí scheduler chọn. Hai Pod có thể ở cùng node; ví dụ không ép phân bố đa node.
- Service có ClusterIP khác với Pod IP.
- EndpointSlice chứa thông tin backend; readiness ảnh hưởng tính sẵn sàng của endpoint.
- Nếu Pod `Pending`, cần kiểm tra scheduler/capacity; nếu sandbox fail, kiểm tra runtime/CNI; nếu container lỗi, kiểm tra image/app.

### 7.2. Truy vấn DNS và gọi Service

Tạo Pod debug:

```bash
kubectl -n demo-architecture run network-check \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n demo-architecture wait \
  --for=condition=Ready pod/network-check --timeout=90s

kubectl -n demo-architecture exec network-check -- cat /etc/resolv.conf
kubectl -n demo-architecture exec network-check -- nslookup web
kubectl -n demo-architecture exec network-check -- nslookup web.demo-architecture.svc
kubectl -n demo-architecture exec network-check -- wget -qO- http://web
```

Ghi nhận ba lớp riêng:

1. `nslookup` thành công → **DNS discovery** có dữ liệu phù hợp.
2. `wget http://web` thành công → **DNS + Service dataplane + mạng Pod + ứng dụng** cùng hoạt động cho đường thử này.
3. `kubectl get pods -o wide` và thử Pod IP (nếu quyền/chính sách cho phép) → giúp khoanh vùng **kết nối trực tiếp Pod**; đây chưa phải kiểm thử đầy đủ routing khác node nếu các Pod đều cùng node.

Để thử kết nối trực tiếp Pod IP, trước tiên ghi lại một Pod IP thực:

```bash
kubectl -n demo-architecture get pods -l app=web -o wide
# Thay <pod-ip> bằng địa chỉ vừa quan sát, không dùng dấu < >
kubectl -n demo-architecture exec network-check -- wget -qO- http://<pod-ip>/
```

Nếu `nslookup web` thành công nhưng `wget` vào tên Service thất bại, cần xem EndpointSlice, dataplane, policy và ứng dụng. Nếu kết nối Pod IP hoạt động nhưng ClusterIP không, hãy tập trung vào Service/dataplane; nếu cả Pod IP không hoạt động, kiểm tra CNI và chính sách trước khi kết luận.

### 7.3. Đối chiếu tên đầy đủ và domain thực

```bash
kubectl -n demo-architecture exec network-check -- cat /etc/resolv.conf
kubectl -n demo-architecture get service web -o wide
kubectl -n demo-architecture get pods -l app=web --show-labels
kubectl -n demo-architecture get endpointslices \
  -l kubernetes.io/service-name=web -o wide
```

Nếu domain của cluster không phải `cluster.local`, các tên đầy đủ cần sửa theo search suffix đã được quan sát. Tên ngắn trong cùng namespace thường thuận tiện nhưng khi client chuyển namespace, nên dùng tên có namespace để tránh phân giải sai Service cùng tên.

### 7.4. Dọn riêng Pod debug

```bash
kubectl -n demo-architecture delete pod network-check
```

Giữ lại Deployment/Service nếu bạn muốn làm tiếp phần quan sát storage và xác nhận đường Service sau cập nhật. Không cần xóa workload ngay giữa bài để tránh mất đối tượng đang so sánh.

---

## 8. Bài thực hành 2: quan sát CSI và StorageClass

Bài này **chỉ chạy khi cluster có storage provisioner phù hợp**. Tạo namespace `demo-architecture` ở bài trước hoặc xác minh đã tồn tại.

### 8.1. Khám phá năng lực lưu trữ hiện có

```bash
kubectl get storageclass
kubectl get csidrivers
kubectl get csinodes
kubectl get persistentvolumes
```

Nếu không được phép xem tài nguyên toàn cluster, bạn có thể nhờ đội platform cung cấp tên StorageClass và đặc tính của nó. Khi `kubectl get csidrivers` trống, không tự kết luận mọi volume đều không hoạt động: cluster có thể dùng driver/cơ chế đặc thù; kiểm tra thực tế và khả năng đã được hỗ trợ.

Hãy xác định trước:

- Có **StorageClass mặc định** hay không; nếu không, PVC phải chỉ rõ `storageClassName` phù hợp.
- Provisioner/CSI driver có hỗ trợ access mode, dung lượng, topology theo bài thử không.
- `reclaimPolicy` thực tế là gì; thử nghiệm dữ liệu không quan trọng.
- Node/zone của Pod có phù hợp với volume đã provision không.

### 8.2. Áp dụng PVC và Pod

Sử dụng mẫu ở **mục 4.8**, lưu thành `storage-demo.yaml`. Namespace trong mẫu là `demo-architecture`. Nếu cần StorageClass cụ thể, sửa PVC:

```yaml
spec:
  storageClassName: TEN_STORAGECLASS_DA_XAC_NHAN
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
```

Đoạn trên là **phần `spec` thay thế**, không phải manifest độc lập. Thay `TEN_STORAGECLASS_DA_XAC_NHAN` bằng tên thực trước khi áp dụng.

```bash
kubectl -n demo-architecture apply -f storage-demo.yaml
kubectl -n demo-architecture get pvc,pod -o wide
kubectl -n demo-architecture describe pvc sample-data
kubectl -n demo-architecture describe pod storage-check
kubectl -n demo-architecture exec storage-check -- cat /data/check.txt
```

Nếu PVC ở `Pending`, đừng vội sửa Pod: xem `volumeBindingMode`, StorageClass, provisioner, capacity và Events. Với `WaitForFirstConsumer`, một giai đoạn chờ có thể là dự kiến cho đến khi scheduler đủ dữ liệu để đặt Pod.

Nếu PVC đã `Bound` nhưng Pod vẫn `ContainerCreating`, xem `FailedAttachVolume`, `FailedMount`, CSI node plugin, node zone và quyền gọi API/storage backend. PVC được bind chỉ giải quyết **một phần** của đường tới volume sẵn sàng sử dụng.

### 8.3. Dữ liệu sống qua thay thế Pod như thế nào?

Khi dùng cùng PVC, Pod mới trên node được phép mount có thể đọc dữ liệu đã ghi. Tuy nhiên, quyền attach/mount phụ thuộc driver, access mode và topology. Không thử xóa PVC để kiểm chứng tính bền vững: **xóa PVC có thể kích hoạt xóa volume backend**.

Với dữ liệu thật, phép kiểm tra cần mở rộng sang backup và restore trên môi trường kiểm thử riêng, xác nhận RPO/RTO và consistency của ứng dụng. Việc nhìn thấy file trong `/data` sau một lần ghi chỉ chứng minh đường mount đang hoạt động ở thời điểm thử nghiệm.

---

## 9. Bài thực hành 3: quan sát tích hợp hạ tầng mà không tự cấp tài nguyên ngoài

Các lệnh đọc sau giúp hiểu cluster hỗ trợ gì; một số có thể cần quyền đọc tài nguyên toàn cluster.

```bash
# Quan sát Node và label về topology (nếu được cung cấp)
kubectl get nodes -o wide --show-labels

# Xem các Service có địa chỉ/loại đặc biệt
kubectl get services --all-namespaces

# Tìm những controller đang chạy (tên, namespace tùy triển khai)
kubectl get pods --all-namespaces -o wide

# Xem StorageClass và IngressClass nếu có
kubectl get storageclass
kubectl get ingressclass
```

**Cần xác minh theo bằng chứng:**

- Service `LoadBalancer` nào có external IP/hostname, và controller nào cấp phát nó?
- CNI đang chạy theo mô hình nào; NetworkPolicy có được thực thi không?
- CSI driver nào cung cấp volume và có ràng buộc zone nào?
- Cluster có node autoscaling và DNS ngoài tự động không, hay người vận hành quản lý thủ công?
- Load balancer/volume nào được tính phí theo tài nguyên hoặc lượng sử dụng?

Nếu cần thử tạo Service `LoadBalancer`, phải có môi trường, quyền và dự trù chi phí phù hợp. Đối với bài nền tảng này, quan sát các đối tượng có sẵn là đủ để học được cách phân tách API Kubernetes với hạ tầng bên ngoài.

### 9.1. Dọn tài nguyên bài thực hành

Sau khi xác minh đúng context và namespace `demo-architecture` chỉ chứa tài nguyên thử nghiệm của mình:

```bash
kubectl -n demo-architecture get all
kubectl -n demo-architecture get pvc
# Chỉ thực hiện nếu đã xác nhận không có dữ liệu cần giữ:
kubectl delete namespace demo-architecture
```

Xóa namespace còn có thể xóa PVC và kéo theo xử lý PV/volume theo reclaim policy; vì vậy không dùng lệnh dọn dẹp nếu namespace được dùng chung hoặc storage cần giữ.

---

## 10. Troubleshooting: xác định đúng lớp trước khi sửa

### 10.1. Bảng triệu chứng → thành phần

| Triệu chứng quan sát | Lớp cần ưu tiên | Bằng chứng/lệnh cần xem | Hướng xử lý phù hợp |
| --- | --- | --- | --- |
| Node `NotReady`, Pod chưa có network sandbox | CNI/runtime/node | `kubectl describe node`, Pod Events, logs plugin | Kiểm tra CNI agent, network config, IPAM, node networking |
| `FailedCreatePodSandBox` | Runtime/CNI | `kubectl describe pod`, node và runtime Events | Phân biệt plugin timeout với lỗi tạo sandbox khác |
| Pod IP khác node không liên lạc được | CNI/routing/firewall/MTU | Vị trí Pod, test trực tiếp IP, route/hạ tầng | Kiểm tra tunnel/underlay/firewall trước DNS |
| Pod IP thông, ClusterIP không | Service dataplane, EndpointSlice | Service selector, EndpointSlice, cơ chế proxy/eBPF | Kiểm tra rule/data plane, policy và port |
| Service có ClusterIP, endpoint rỗng | Workload selector/readiness | Pod labels, `get endpointslices`, readiness | Sửa selector hoặc lỗi readiness của app |
| `nslookup` trả NXDOMAIN | DNS tên/namespace, Service, resolver | `/etc/resolv.conf`, tên Service, CoreDNS | Kiểm tra spelling, namespace, FQDN, search domains |
| DNS truy vấn timeout/SERVFAIL | DNS server, mạng tới DNS, upstream | CoreDNS logs/health, Service DNS, network policies | Khoanh vùng đường DNS trong/ngoài cluster |
| PVC `Pending`, Pod chờ | StorageClass/provisioner/binding | `describe pvc`, SC, Events, topology | Kiểm tra provisioner, volume binding, quota/capacity |
| PVC `Bound`, Pod `FailedMount` | CSI/node/storage backend | `describe pod`, VolumeAttachment nếu có, CSI logs | Kiểm tra attach, mount, filesystem, quyền node |
| Ghi volume lỗi nhưng Pod `Running` | Backend storage hoặc ứng dụng | App logs, mount, filesystem, latency/IO error | Xác minh storage health và cách app xử lý I/O |
| Service `LoadBalancer` có `<pending>` | Cloud/LB controller/provider/quota | `describe svc`, controller logs, quyền API | Kiểm tra tích hợp LB và giới hạn hạ tầng |
| External IP có nhưng domain không truy cập được | DNS public, firewall, TLS, LB, gateway, app | DNS ngoài, đường request, logs controller | Test từng đoạn từ bên ngoài vào tới Pod |
| HPA tăng replicas nhưng Pod mới `Pending` | Scheduler, node capacity, autoscaler | Pod Events, requests, node allocatable | Phân biệt tăng replica với cấp thêm node |

Không nên coi bảng là quy tắc loại trừ tuyệt đối: ví dụ `DNS timeout` cũng có thể do CNI hoặc NetworkPolicy chặn kết nối tới CoreDNS. **Thông báo lỗi và đường kết nối thử thực tế** quyết định nhánh xử lý tiếp theo.

### 10.2. Quy trình kiểm tra theo chiều từ dưới lên

1. **API và đối tượng:** `kubectl get` có hoạt động không? Tài nguyên tồn tại đúng namespace và selector không?
2. **Node và Pod:** Pod có được schedule, có Pod IP, sandbox chạy và container `Ready` không?
3. **Kết nối IP:** thử trực tiếp Pod IP (khi cho phép) để phân biệt routing/CNI với Service/DNS.
4. **Service dataplane:** kiểm tra Service, EndpointSlice, port, targetPort và chính sách.
5. **DNS:** truy vấn tên ngắn, tên có namespace, FQDN; xem nameserver và CoreDNS.
6. **Storage:** PVC/PV, StorageClass, attach/mount, node topology, storage backend.
7. **Đường ngoài:** LoadBalancer/Ingress/Gateway, DNS public, firewall/security group và TLS.
8. **Ứng dụng:** request logs, tracing, business metrics, dependency, retries, schema và transaction.

Thứ tự trên là gợi ý để **thu hẹp giả thuyết**, không phải bắt buộc khi đã có lỗi cụ thể như `FailedMount` hoặc `Forbidden`. Tập trung ngay vào bằng chứng trực tiếp là hiệu quả hơn.

### 10.3. Bộ lệnh tra cứu

```bash
# Pod và node
kubectl get nodes -o wide
kubectl -n demo-architecture get pods -o wide
kubectl -n demo-architecture describe pod <pod-name>
kubectl -n demo-architecture get events --sort-by=.lastTimestamp

# Service và endpoint
kubectl -n demo-architecture get services
kubectl -n demo-architecture get endpointslices
kubectl -n demo-architecture describe service web

# DNS trong cluster (tùy deployment)
kubectl -n kube-system get service kube-dns
kubectl -n kube-system get pods -o wide

# Storage
kubectl get storageclass
kubectl get csidrivers
kubectl -n demo-architecture get pvc
kubectl -n demo-architecture describe pvc <pvc-name>

# Service LoadBalancer nếu có
kubectl -n demo-architecture describe service <loadbalancer-service>
```

Các chỗ `<pod-name>`, `<pvc-name>` và `<loadbalancer-service>` phải được thay bằng tên thật, không gõ cả dấu `< >` vào shell. Quyền RBAC có thể giới hạn một số lệnh đọc node/storage/kube-system. Trên managed cluster, log control plane và một số controller thường phải xem qua cơ chế quan sát của provider.

---

## 11. Tình huống phân tích tổng hợp

### Tình huống A: Service phân giải được tên, nhưng API trả timeout

**Bối cảnh:** Ứng dụng gọi `http://orders.demo-architecture.svc` và nhận timeout, nhưng `nslookup` trả ClusterIP.

Các bước suy luận:

1. DNS đã trả địa chỉ, nên **chưa có bằng chứng lỗi DNS**.
2. Kiểm tra `Service.selector`, EndpointSlice và trạng thái `Ready` của Pod.
3. Nếu không có endpoint sẵn sàng, điều tra readiness, image, container và dependency ứng dụng.
4. Nếu có endpoint, thử kết nối trực tiếp Pod IP và kiểm tra `port/targetPort`; so sánh với truy cập ClusterIP.
5. Nếu Pod IP thông còn ClusterIP lỗi, tập trung dataplane Service, NetworkPolicy hoặc đường NAT/forward tương ứng.
6. Nếu cả Pod IP lỗi, xem CNI, policy và việc ứng dụng có lắng nghe đúng địa chỉ/cổng.

**Bài học:** DNS resolution và connectivity là hai phép thử khác nhau.

### Tình huống B: PVC `Bound` nhưng Pod chờ `ContainerCreating`

**Bối cảnh:** `kubectl get pvc` cho `Bound`, Pod Events ghi `FailedMount`.

Các bước:

1. Xem nội dung `FailedMount`, CSI driver và node Pod đang được gán.
2. Kiểm tra driver có chạy trên node, volume có bị gắn ở nơi khác hoặc vi phạm topology/access mode không.
3. Kiểm tra trạng thái backend storage, credentials, quota, thời gian attach/mount.
4. Nếu lỗi chỉ xuất hiện khi Pod chuyển node, xem zone và cấu hình `WaitForFirstConsumer` hoặc volume đã được provision cố định.
5. Khi mount thành công mới kiểm tra permission filesystem và lỗi I/O của ứng dụng.

**Bài học:** PVC/PV binding và volume mounting là **hai giai đoạn khác nhau**.

### Tình huống C: Local cluster không có `EXTERNAL-IP`

**Bối cảnh:** Service `type: LoadBalancer` mãi hiển thị `<pending>`.

Các bước:

1. Kiểm tra cluster có controller hỗ trợ `LoadBalancer` không; bare-metal/local thường không tự cấp external IP.
2. Xem Events của Service và cấu hình `loadBalancerClass` (nếu dùng).
3. Nếu dùng cloud, kiểm tra controller, cloud permissions, subnet, quota và thông báo lỗi từ provider.
4. Nếu cluster dành cho học tập, có thể dùng `kubectl port-forward` để kiểm tra ứng dụng hoặc triển khai giải pháp LB được hỗ trợ nếu đó là mục tiêu thực hành.

**Bài học:** Service API không tự tạo load balancer bên ngoài nếu không có tích hợp.

### Tình huống D: Stateful workload hoạt động ở zone A nhưng Pod mới bị `Pending` ở zone B

**Bối cảnh:** PV gắn với topology của zone A, trong khi node phù hợp với CPU/memory chỉ còn ở zone B.

Các bước:

1. Xem điều kiện `FailedScheduling` và ràng buộc PV/PVC.
2. Kiểm tra `StorageClass.volumeBindingMode`, node affinity/zone và topology constraints của Pod.
3. Xem khả năng node capacity ở zone phù hợp, khả năng tạo volume khác hoặc phương án replication/restore dữ liệu.
4. Không tùy tiện xóa PV/PVC để Pod “chạy được”, vì có thể mất dữ liệu.

**Bài học:** Scheduling và storage topology phối hợp; CPU rảnh không đủ nếu volume không thể truy cập từ node.

---

## 12. Thiết kế an toàn và vận hành bền vững

### 12.1. Networking

- Quản lý Pod CIDR/Service CIDR tránh chồng lấn với mạng nhà cung cấp hoặc hệ thống kết nối qua VPN.
- Xác minh cross-node/cross-zone routing và MTU bằng test thực tế; không giả định mọi plugin hoạt động giống nhau.
- Áp dụng NetworkPolicy có kiểm thử, bắt đầu từ luồng thực sự cần thiết; chú ý DNS egress và các dependency.
- Phân biệt firewall/security group ở hạ tầng, NetworkPolicy và quyền của ứng dụng; mỗi loại kiểm soát một tầng khác nhau.
- Quan sát packet loss, connection resets, DNS timeout, endpoint count, CNI logs và các sự kiện node.

### 12.2. DNS

- Ưu tiên truy cập Service bằng tên có namespace khi client ở namespace khác.
- Không lưu cứng IP Pod vào cấu hình ứng dụng; tránh phụ thuộc vào `cluster.local` nếu cluster domain tùy biến.
- Theo dõi CoreDNS availability, query latency, error ratio và capacity; cân nhắc caching theo nhu cầu thực.
- Hiểu tác động của TTL, `ndots`, search domains và caching của thư viện/ngôn ngữ client.
- DNS name tồn tại không phải bằng chứng backend `Ready`; cần kết hợp probe, endpoint và request test.

### 12.3. Storage

- Chọn StorageClass theo durability, availability zone, IOPS/throughput, latency, access mode và giá thành.
- Xác minh reclaim policy, quy trình xóa PVC, backup, restore và chính sách encryption trước khi lưu dữ liệu quan trọng.
- Với database, thiết kế transaction consistency, WAL/log shipping, replication, RPO/RTO và phục hồi được kiểm thử; CSI không thay thế các yêu cầu này.
- Dùng requests dung lượng có cơ sở, giám sát capacity của volume/backend và lỗi attach/mount.
- Tránh coi việc mount cùng filesystem từ nhiều Pod là an toàn ghi đồng thời nếu ứng dụng không hỗ trợ.

### 12.4. Hạ tầng và quyền

- Cấp quyền hạ tầng tối thiểu cho cloud controller, CSI controller, CNI agent và các integration khác.
- Kiểm soát tài nguyên ngoài phát sinh từ Service, PVC, snapshot và node autoscaler để tránh chi phí/quota bất ngờ.
- Xác nhận SLA/backup của managed control plane **riêng** với trách nhiệm bảo vệ dữ liệu ứng dụng.
- Theo dõi phiên bản/kênh hỗ trợ của plugin và tính tương thích Kubernetes theo quy trình nâng cấp; tránh nâng đồng thời nhiều lớp mà không có rollback plan.
- Dùng runbook theo lớp: DNS, CNI, Service dataplane, CSI, provider API; ghi rõ ai sở hữu và log nằm ở đâu.

---

## 13. Bài kiểm tra kiến thức

**Câu 1.** Vì sao lệnh `nslookup payments.default.svc` thành công nhưng `curl` đến Service vẫn timeout?

*Gợi ý:* DNS chỉ phân giải tên. Kiểm tra EndpointSlice, readiness, Service dataplane, CNI, NetworkPolicy, port và ứng dụng.

**Câu 2.** `NetworkPolicy` đã được tạo thành công nhưng lưu lượng vẫn đi qua. Nguyên nhân có thể là gì?

*Gợi ý:* CNI có hỗ trợ và thực thi policy không? Label selector và `policyTypes` có chọn đúng Pod/chiều lưu lượng không? Có policy khác đang cho phép không?

**Câu 3.** PVC ở `Pending` dù Pod cũng chờ, có thể là trạng thái hợp lệ khi nào?

*Gợi ý:* Xem `StorageClass.volumeBindingMode: WaitForFirstConsumer`, ràng buộc topology và quá trình scheduler chọn node.

**Câu 4.** Phân biệt `ReadWriteOnce` với `ReadWriteOncePod`.

*Gợi ý:* RWO giới hạn mount read-write theo node; RWOP theo một Pod trong điều kiện hỗ trợ. Cả hai không tự giải quyết dữ liệu nhất quán của ứng dụng.

**Câu 5.** Tạo `Service type: LoadBalancer` trên bare-metal có thể nhận `<pending>` mãi vì sao?

*Gợi ý:* Thiếu controller/giải pháp hạ tầng cấp external IP hoặc mạng chưa được cấu hình phù hợp; đối tượng Kubernetes hợp lệ không đủ.

**Câu 6.** Nếu Pod khác node không kết nối qua Pod IP dù DNS hoạt động, nên xem lớp nào trước?

*Gợi ý:* CNI, routing/tunnel, firewall, MTU, node network, chính sách; chưa có lý do ưu tiên sửa CoreDNS.

**Câu 7.** Có `VolumeSnapshot` rồi thì có bảo đảm phục hồi database chính xác tuyệt đối không?

*Gợi ý:* Snapshot có thể không nhất quán với transaction, có thể phụ thuộc backend. Cần kiểm thử restore và cơ chế backup database phù hợp.

**Câu 8.** HPA tăng replica nhưng nhiều Pod `Pending` trong lúc PVC ràng buộc theo zone. Có thể liên quan những lớp nào?

*Gợi ý:* Scheduler cần node đủ tài nguyên và đáp ứng topology của volume; node autoscaler (nếu có), CSI/StorageClass và workload constraints phải phối hợp.

**Câu 9.** CCM và CSI driver khác nhau thế nào?

*Gợi ý:* CCM tích hợp một số chức năng cloud như node và load balancer; CSI hiện thực thao tác volume. Một provider có thể cung cấp cả hai dưới các thành phần tách biệt.

**Câu 10.** Nếu thay CNI, StorageClass và cơ chế LB khi chuyển cloud, cần kiểm thử gì dù Deployment YAML giữ nguyên?

*Gợi ý:* IP/routing/policy, service reachability, DNS, volume topology/access modes, dữ liệu/backup, IAM, địa chỉ ngoài/TLS và khối lượng tải.

---

## 14. Bảng ghi nhớ nhanh

| Câu hỏi vận hành | Nhìn vào lớp nào trước? |
| --- | --- |
| Pod không có IP hoặc không tạo được network sandbox | CNI, runtime và mạng node |
| Pod IP thông nhưng Service IP không thông | Service selector, EndpointSlice, kube-proxy/dataplane |
| Tên `orders` không phân giải được | DNS Pod, CoreDNS, Service/namespace |
| Tên phân giải được nhưng TCP timeout | CNI, Service dataplane, policy, ứng dụng |
| PVC mãi `Pending` | StorageClass, provisioner, topology, CSI |
| PVC `Bound` nhưng không mount được | Kubelet, CSI node/controller, backend storage |
| Muốn dữ liệu giữ qua thay thế Pod | PVC/PV phù hợp, CSI, durability ứng dụng; cần backup riêng |
| Service `LoadBalancer` không có IP ngoài | Cloud/LB controller, provider API, quota và mạng ngoài |
| Muốn chuyển cluster/provider an toàn | Xác minh capability contract của CNI, DNS, CSI, LB và security |

**Kết luận:** CNI đưa Pod vào mạng; DNS biến tên thành địa chỉ; Service dataplane chuyển lưu lượng đến endpoint; CSI đưa volume vào vòng đời Pod; tích hợp nhà cung cấp hiện thực các tài nguyên hạ tầng mà cluster cần. Mỗi lớp có **đối tượng khai báo, thành phần thực thi, dấu hiệu lỗi và chủ sở hữu vận hành** riêng. Khi triển khai Kubernetes theo nguyên tắc trạng thái mong muốn, sự cố được giải quyết nhanh hơn nếu trước tiên xác định **đường đi của gói tin hoặc dữ liệu**, rồi đối chiếu trạng thái ở đúng lớp.

### Tài liệu tham khảo

- [Kubernetes Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — Yêu cầu và phạm vi mạng cluster.
- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) — Các thành phần control plane, node và add-on.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service IP và phân phối lưu lượng.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Policy cho ingress/egress.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — Tên DNS của Service và Pod.
- [Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/) — Quan sát DNS trong cluster.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — Provisioner, reclaim và binding.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, access mode và lifecycle.
- [Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — Snapshot qua CSI.
- [Cloud Controller Manager](https://kubernetes.io/docs/concepts/architecture/cloud-controller/) — Tích hợp Kubernetes với cloud API.
- [Container Storage Interface (CSI) documentation](https://kubernetes-csi.github.io/docs/) — Kiến trúc CSI và các thành phần hỗ trợ.
