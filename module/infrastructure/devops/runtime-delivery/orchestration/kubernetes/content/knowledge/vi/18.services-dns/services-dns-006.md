# Service LoadBalancer và yêu cầu tích hợp bộ cân bằng tải

## Mục tiêu bài học

Một ứng dụng Kubernetes có thể chạy ổn định sau Service `ClusterIP` nhưng vẫn **không thể được truy cập từ mạng bên ngoài cluster**. Chuyển Service sang `type: LoadBalancer` là cách phổ biến để yêu cầu hạ tầng cung cấp điểm vào ở tầng mạng, nhưng **đổi loại Service không tự tạo một bộ cân bằng tải vật lý hoặc cloud load balancer**. Kubernetes cần một thành phần tích hợp phù hợp để cấp phát địa chỉ, cấu hình listener, backend, health check và đường đi của traffic.

Bài thuộc chương **Service và DNS** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung kết nối cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, theo nguyên tắc **trạng thái mong muốn, triển khai và vận hành an toàn**.

Sau bài học, bạn có thể:

1. Phân biệt Service `ClusterIP`, `NodePort`, `LoadBalancer`, `Ingress`/`Gateway` và LoadBalancer của hạ tầng.
2. Giải thích Kubernetes Service controller, cloud-controller-manager (CCM), load balancer controller và dataplane kube-proxy/eBPF phối hợp ra sao.
3. Vẽ hai kiểu đường dữ liệu thường gặp: **external LB → NodePort → Service dataplane → Pod** và **external LB → backend trực tiếp theo cách provider hỗ trợ**.
4. Hiểu trạng thái `EXTERNAL-IP <pending>`, `status.loadBalancer.ingress` và lý do một Service có ClusterIP nhưng chưa có điểm vào từ bên ngoài.
5. Đọc các trường quan trọng: `type`, `ports`, `nodePort`, `allocateLoadBalancerNodePorts`, `loadBalancerClass`, `externalTrafficPolicy`, `healthCheckNodePort`, `loadBalancerSourceRanges` và IP families.
6. Phân biệt **địa chỉ LB**, **Service ClusterIP**, **Node IP**, **Pod IP**, **DNS công khai** và tên DNS nội bộ.
7. Giải thích lựa chọn endpoint, SNAT/DNAT, việc giữ client source IP và hệ quả của `externalTrafficPolicy: Cluster` hoặc `Local`.
8. Hiểu yêu cầu bổ sung cho môi trường cloud, bare-metal và local cluster như kind.
9. Chẩn đoán sự cố provision LB, DNS, firewall, health check, Service selector, EndpointSlice và ứng dụng backend theo từng lớp.
10. Thực hành trên kind **không tự cài LB controller**, quan sát trạng thái Pending hợp lệ và kiểm tra forwarding nội bộ; nếu đã có hạ tầng LB được quản trị cung cấp, thực hiện thêm phép thử external có điều kiện.

**Phạm vi an toàn:** Các ví dụ chỉ dùng ứng dụng HTTP giả trong cluster lab. Không tạo Service `LoadBalancer` trên production hoặc cloud account thật để thử một cách tùy tiện: thao tác có thể **công khai một endpoint, phát sinh chi phí, cấp IP và thay đổi firewall/routing**. Bài không yêu cầu cài MetalLB, thay CNI, tắt kube-proxy, chỉnh iptables hay mở firewall trên hạ tầng đang phục vụ.

## 1. Vì sao ClusterIP chưa đủ cho client bên ngoài?

Giả sử hệ thống bán hàng có Deployment `orders-api` với ba Pod:

```text
orders-api Deployment
  ├── Pod A  10.244.1.11:8080
  ├── Pod B  10.244.2.25:8080
  └── Pod C  10.244.3.19:8080

Service ClusterIP
  orders-api.shop.svc.cluster.local
  10.96.20.30:80 -> PodIP:8080
```

Các địa chỉ chỉ để minh họa; không dùng làm IP thật. Một client Pod bên trong cluster có thể gọi `http://orders-api.shop.svc.cluster.local/` và kube-proxy hoặc Service dataplane thay thế chuyển traffic tới backend.

Nhưng browser của khách hàng trên Internet không tự:

- Phân giải tên DNS nội bộ `orders-api.shop.svc.cluster.local`.
- Có route tới dải **Service CIDR** hoặc **Pod CIDR** nội bộ.
- Được phép đi qua firewall của Node/cloud/VPC.
- Biết Node/Pod nào hiện đang sống và Ready.

Cần một **điểm vào mạng được định tuyến, bảo vệ và giám sát** ở ranh giới cluster. LoadBalancer Service mô tả yêu cầu đó thông qua API của Kubernetes, nhưng việc hiện thực phụ thuộc hạ tầng.

### 1.1. Ba địa chỉ dễ bị nhầm

| Địa chỉ | Ví dụ minh họa | Ai quản lý? | Client nào thường dùng? |
|---|---|---|---|
| Pod IP | `10.244.2.25` | CNI/cluster Pod networking | Pod hoặc thành phần có route tới mạng Pod |
| Service ClusterIP | `10.96.20.30` | Kubernetes Service allocation và Service dataplane | Client nội bộ cluster |
| LoadBalancer ingress address | `203.0.113.25` hoặc tên host do provider cấp | LB controller/provider và mạng ngoài | Client có đường tới điểm vào LB |

Địa chỉ `203.0.113.25` nằm trong dải **dành cho ví dụ tài liệu**, không phải endpoint thật. LoadBalancer ingress address có thể là **IP hoặc hostname**, IPv4/IPv6, public hoặc private tùy cấu hình.

### 1.2. LoadBalancer không nhất thiết public

Một Service `LoadBalancer` có thể được cung cấp:

- **Public/internet-facing LB:** nhận traffic từ Internet nếu mạng, firewall, ACL và chính sách cho phép.
- **Internal/private LB:** chỉ có route từ VPC/VNet, VPN, mạng doanh nghiệp hoặc vùng kết nối riêng.
- **On-prem/VIP:** địa chỉ được công bố trong mạng vật lý/bare-metal qua ARP/NDP, BGP hoặc giải pháp khác.
- **LB chỉ định theo lớp:** một controller cụ thể xử lý Service theo `loadBalancerClass`.

Vì vậy `kubectl get svc` hiện `EXTERNAL-IP` không đồng nghĩa địa chỉ đó **truy cập công khai từ mọi nơi**. Tên cột là cách kubectl hiển thị địa chỉ ingress của LoadBalancer, không phải cam kết Internet connectivity.

### 1.3. LoadBalancer khác Ingress và Gateway

| Tài nguyên/cơ chế | Bài toán | Lớp thường liên quan |
|---|---|---|
| `ClusterIP` | Một điểm vào ổn định nội bộ | Service L4 |
| `NodePort` | Nhận trên Node IP và một cổng theo dải cấu hình | Service L4 |
| `LoadBalancer` | Yêu cầu LB bên ngoài hoặc điểm vào mạng được tích hợp | Thường L4, provider có thể thêm tính năng |
| `Ingress` | Định tuyến HTTP/HTTPS theo host/path qua Ingress controller | L7 |
| `Gateway API` | Mô hình gateway/route mở rộng, tùy controller hỗ trợ | L4/L7 theo loại route và implementation |
| External LB appliance/cloud LB | Listener, frontend, backend, health check, routing | Tùy sản phẩm: L4 hoặc L7 |

**Ingress/Gateway không tự hoạt động chỉ nhờ khai báo object**: cũng cần controller tương ứng. Ingress controller có thể được đưa ra ngoài cluster **thông qua một Service LoadBalancer**, nhưng đây là mô hình kiến trúc, không phải yêu cầu bắt buộc cho mọi sản phẩm.

## 2. Kiến trúc điều khiển và đường dữ liệu của LoadBalancer Service

Khi bạn apply một Service `type: LoadBalancer`, có hai nhóm công việc tách biệt:

**Control plane:** xác định mong muốn và làm cho hạ tầng cung cấp điểm vào LB phù hợp.  
**Data plane:** thực sự chuyển từng kết nối/gói tin từ client tới Pod backend.

```mermaid
flowchart TD
    U["Người vận hành / GitOps"] -->|"apply Service type LoadBalancer"| API["Kubernetes API server"]
    API --> S["Service object và status"]
    API --> EP["EndpointSlice controller<br/>theo selector, Pod readiness"]
    S --> CTRL["Cloud/controller LB<br/>theo dõi Service"]
    CTRL -->|"Provision/reconcile"| LB["LB của cloud / on-prem<br/>frontend, listener, backend"]
    CTRL -->|"Cập nhật status.loadBalancer.ingress"| S
    EP --> DP["Service dataplane<br/>kube-proxy hoặc eBPF"]
    S --> DP
    Client["Client bên ngoài"] --> LB
    LB -->|"NodePort hoặc direct path<br/>tùy provider"| DP
    DP --> P["Backend Pod Ready"]
```

**Sơ đồ là mô hình logic**, không phải packet bắt buộc đi qua đúng từng hộp. Một provider có thể chuyển trực tiếp tới Pod IP, dùng target group tới Node, dùng direct server return (DSR), hoặc có gateway/dataplane riêng. Trường hợp direct-to-Pod có thể không đi qua kube-proxy/Service VIP theo cách truyền thống.

### 2.1. API server: lưu spec và status

Service có hai phần cần tách:

- `spec`: người dùng/controller khai báo **mong muốn** như `type: LoadBalancer`, cổng, selector, traffic policy, class.
- `status`: controller thích hợp cập nhật **địa chỉ LB đã được cung cấp** và các thông tin ingress.

Bạn thường không tự set `status.loadBalancer` trong manifest `kubectl apply`. Đây là trạng thái do controller báo cáo sau quá trình provision.

### 2.2. Service/EndpointSlice controller: xác định backend logic

Với Service có selector, một controller của Kubernetes tạo/cập nhật các EndpointSlice liên kết bằng nhãn `kubernetes.io/service-name`. Các EndpointSlice phản ánh địa chỉ backend, cổng và những condition như `ready`, `serving`, `terminating` khi thích hợp.

Nếu selector không khớp Pod hoặc Pod chưa Ready, EndpointSlice có thể không có backend phù hợp **dù LoadBalancer đã có IP**.

### 2.3. Load balancer controller: biến yêu cầu thành tài nguyên hạ tầng

Một thành phần tích hợp nhận biết Service cần LB, sau đó tùy sản phẩm có thể:

1. Kiểm tra type, class, annotations, quyền và quota.
2. Chọn network/subnet, internal/public scheme, IP family.
3. Cấp IP hoặc hostname/virtual IP, tạo frontend listener trên port/protocol.
4. Cấu hình backend là Node, Pod IP, target group hoặc gateway tương ứng.
5. Thiết lập health check và chính sách cân bằng theo nhà cung cấp.
6. Cấu hình hoặc tham chiếu firewall/security group/LB rules theo policy.
7. Ghi địa chỉ đạt được vào `status.loadBalancer.ingress`.
8. Reconcile khi Service/Pod/Node thay đổi hoặc resource bị xóa.

Các bước chính xác khác nhau theo **controller được cài và loại LB**. Kubernetes API không bắt buộc mọi provider dùng một thiết kế hoặc cung cấp mọi tính năng.

### 2.4. kube-proxy/eBPF: chuyển từ Service/NodePort tới Pod khi kiến trúc cần

Ở kiểu LB target là các Node thông qua NodePort, kube-proxy hoặc dataplane thay thế trên Node giúp chuyển tiếp traffic tới backend Pod được chọn theo EndpointSlice, traffic policy và protocol.

Ở kiểu direct-to-Pod IP, LB có thể thực hiện lựa chọn Pod backend ở hạ tầng ngoài, phối hợp controller/discovery; **không giả định kube-proxy luôn nằm trong data path bên ngoài**.

Kube-proxy và LB controller là hai vai trò khác nhau:

| Thành phần | Trách nhiệm điển hình |
|---|---|
| LB controller/CCM | Provision LB bên ngoài, frontend/backend, health check, cập nhật status |
| kube-proxy hoặc replacement | Hiện thực Kubernetes Service forwarding trên Node trong topology tương ứng |
| CoreDNS | Phân giải tên Service nội bộ |
| CNI | Kết nối Pod-to-Pod, cấu hình mạng Pod và các tính năng theo sản phẩm |
| Ứng dụng/Pod | Listen đúng cổng, xác thực, readiness, xử lý request |

## 3. Vòng đời một Service type LoadBalancer

### 3.1. Manifest tối thiểu

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-public
  namespace: shop
spec:
  type: LoadBalancer
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

Đây là **manifest minh họa**, không apply lên cluster có Internet-facing LB nếu chưa kiểm tra bảo mật/phí. Ý nghĩa:

| Trường | Vai trò |
|---|---|
| `type: LoadBalancer` | Yêu cầu controller LB tương ứng cung cấp external ingress |
| `selector: app=orders-api` | Xác định backend logic nếu Service có selector |
| `ports[].port: 80` | Cổng của Service/frontend (theo implementation) |
| `ports[].targetPort: 8080` | Cổng trên backend Pod |
| `ports[].protocol: TCP` | Loại traffic |
| `metadata.namespace` | Service và Pod được selector chọn cần cùng namespace |

Với kiểu phổ biến, Kubernetes cấp `spec.clusterIP` và có thể cấp một `nodePort` cho cổng Service LoadBalancer, ngay cả khi manifest không khai báo số nodePort.

### 3.2. Trạng thái ngay sau khi apply

Khi cluster chưa provision xong:

```text
NAME            TYPE           CLUSTER-IP    EXTERNAL-IP   PORT(S)
orders-public   LoadBalancer   10.96.20.30   <pending>     80:3xxxx/TCP
```

Đây là ví dụ, không phải kết quả được bảo đảm ở mọi cluster. Service object **đã tồn tại**, ClusterIP có thể hoạt động trong cluster, nhưng `EXTERNAL-IP <pending>` cho biết chưa có địa chỉ ingress được controller công bố.

Trên một cluster **không có LB controller**, trạng thái này có thể tồn tại vô hạn; chỉ đợi lâu hơn hoặc restart kube-proxy sẽ không tự sinh load balancer.

### 3.3. Khi controller provision thành công

Ví dụ sau khi provider cấp LB:

```yaml
status:
  loadBalancer:
    ingress:
      - ip: 203.0.113.25
```

Hoặc có thể là hostname:

```yaml
status:
  loadBalancer:
    ingress:
      - hostname: lb-orders.example.invalid
```

Hai đoạn chỉ là **trích status minh họa**, không khai báo như spec để apply. Địa chỉ có thể public hoặc private tùy cấu hình. Ở một số phiên bản/API, ingress entry còn có thuộc tính mô tả cách IP được sử dụng (ví dụ `ipMode`); không nên phụ thuộc vào trường tùy chọn khi chưa kiểm tra cluster đích.

### 3.4. Xóa Service có thể làm mất tài nguyên hạ tầng

Khi xóa Service, controller thường cần deprovision tài nguyên LB mà nó quản lý. Nhưng:

- Có thể tồn tại **finalizer** để bảo đảm cleanup.
- Việc xóa cloud resource có thể bất đồng bộ hoặc lỗi do IAM/quota/network.
- Static IP, DNS record, firewall rule hoặc resource tạo thủ công có thể có vòng đời khác.
- Một LB dùng chung cho nhiều đối tượng có semantics cleanup riêng.

**Không dùng `kubectl delete service` để “thử cấp IP mới” trên production** khi chưa biết tác động downtime, thay địa chỉ, chi phí và cleanup.

## 4. Hai kiểu chuyển tiếp quan trọng của LoadBalancer

### 4.1. Kiểu A: LB → NodePort → Pod

Một cấu trúc phổ biến:

```mermaid
flowchart LR
    C["Client ngoài cluster"] -->|"80/TCP"| LB["External LB<br/>203.0.113.25:80"]
    LB -->|"NodeIP:NodePort<br/>ví dụ 30080"| N["Node có Service dataplane"]
    N -->|"DNAT/chọn backend<br/>theo policy"| P["PodIP:8080"]
    ES["EndpointSlice"] -.-> N
```

Ở kiểu này:

1. Provider đưa IP hoặc hostname cho client.
2. LB listener nhận kết nối ở cổng 80.
3. LB chuyển tới một Node IP và NodePort của Service.
4. Service dataplane trên Node chọn backend hợp lệ.
5. Gói tin tới Pod IP/targetPort qua mạng Pod.

**NodePort không tự tạo LB bên ngoài.** Nó chỉ là một điểm vào trên Node theo cấu hình; một controller khác phải chuẩn bị LB, target và đường mạng nếu yêu cầu `LoadBalancer`.

### 4.2. Kiểu B: LB → Pod trực tiếp hoặc dataplane riêng

Một số cloud/network controller có thể cấu hình LB hoặc target group chuyển trực tiếp tới Pod IP hoặc endpoint thay thế:

```mermaid
flowchart LR
    C["Client ngoài cluster"] --> LB["LB của provider"]
    API["Kubernetes API<br/>EndpointSlice/Pod state"] -.-> CT["LB controller"]
    CT -.-> LB
    LB -->|"backend PodIP:targetPort<br/>hoặc cơ chế native"| P["Pod backend"]
```

Kiểu này có thể **không cần NodePort**, nếu provider và mạng cho phép truy cập backend trực tiếp, route, health check và policy tương ứng.

Không suy từ `allocateLoadBalancerNodePorts: false` rằng **tự nhiên** đã có LB direct-to-Pod; đó chỉ là khai báo không phân bổ NodePort mới cho LoadBalancer tương thích. Provider vẫn phải hỗ trợ kiểu triển khai không phụ thuộc NodePort.

### 4.3. So sánh hai kiến trúc

| Khía cạnh | NodePort targets | Pod/IP hoặc target trực tiếp |
|---|---|---|
| Điểm backend LB thường dùng | NodeIP:nodePort | PodIP:targetPort hoặc đích khác theo provider |
| Cần NodePort | Thường có | Có thể không |
| Service dataplane trên Node | Thường có vai trò rõ rệt | Có thể bypass một phần Service VIP/NodePort |
| Backend health | LB có thể health check Node; dataplane chọn Pod | LB/controller có thể theo dõi health Pod/backend |
| Source IP của client | Phụ thuộc LB SNAT, externalTrafficPolicy và dataplane | Phụ thuộc provider, routing, SNAT/DSR |
| Giới hạn/điều kiện | NodePort range, firewall, Node health | IP Pod reachability, controller integration, CNI/network |

Đây là cách phân loại **theo đường dữ liệu**, không phải hai tiêu chuẩn chính thức duy nhất. Một cluster thực có thể dùng nhiều lớp proxy/overlay khác hoặc sử dụng direct server return.

## 5. Điều kiện tích hợp với cloud, on-premises và local cluster

### 5.1. Cloud-controller-manager và controller của nhà cung cấp

Trong môi trường cloud, việc tạo LB thường cần **cloud integration**. Mô hình có thể bao gồm:

- `cloud-controller-manager` (CCM) với phần điều khiển Service được hỗ trợ.
- Một controller chuyên dụng, ví dụ controller cho network/load balancer của provider.
- Quyền IAM/service account của controller đối với các API cấp LB, IP, listener, target và health check.
- Subnet/VPC/VNet, route, security group/firewall, public/private address pools.
- Cấu hình tags/labels/annotations, resource quotas và vùng khả dụng.

Một Service có YAML hợp lệ nhưng controller bị thiếu quyền cloud API vẫn có thể `EXTERNAL-IP <pending>`. Kubernetes API đã nhận yêu cầu; **hạ tầng chưa hiện thực được**.

Không mặc định mọi cloud provider dùng cùng một controller: có provider quản lý LB qua CCM, có provider dùng controller bổ sung, có thể có nhiều class LB cho public/private hoặc loại LB khác nhau.

### 5.2. On-premises hoặc bare-metal

Trên bare-metal, Kubernetes không tự có một nhà cung cấp địa chỉ LB như cloud. Để `LoadBalancer` Service hoạt động, nền tảng cần một giải pháp cấp/phát hành địa chỉ và kết nối với mạng vật lý, ví dụ:

- **MetalLB** được triển khai và cấu hình với address pool, cơ chế quảng bá L2 hoặc BGP phù hợp.
- Một LB controller/appliance khác tương tác với switch/router hoặc load balancer vật lý.
- Một CNI/dataplane có thành phần LB IPAM và công bố VIP nếu hỗ trợ.
- Giải pháp hạ tầng của nhà cung cấp cụm bare-metal.

Nếu dùng L2 announcement, cần hiểu subnet/VLAN, ARP/NDP và sự hiện diện của địa chỉ VIP trên mạng. Với BGP, cần router peer, ASN, route policy và xử lý failover. **Không thể cấp một IP bất kỳ rồi cho rằng mạng bên ngoài đã route tới nó.**

Ví dụ nếu address pool cấp IP `192.0.2.25` nhưng router của LAN không có đường đến địa chỉ đó, Service vẫn có thể hiện địa chỉ ingress mà client ngoài không kết nối được. Dải `192.0.2.0/24` ở đây chỉ dùng cho ví dụ.

### 5.3. Kind, Minikube và các môi trường học tập

Cluster **kind mặc định** không nhất thiết có bộ điều khiển LB ngoài cluster. Bạn có thể tạo Service `type: LoadBalancer`, thấy `ClusterIP`, `NodePort` được cấp theo cấu hình, nhưng `EXTERNAL-IP <pending>` là kết quả hoàn toàn có thể dự đoán.

Một số công cụ hoặc add-on như **cloud-provider-kind**, tính năng/tunnel do môi trường local cung cấp hoặc MetalLB cấu hình đúng có thể bổ sung LB implementation. Nhưng:

- Phải kiểm tra **phiên bản, kiểu mạng host và hướng dẫn chính thức** của giải pháp được chọn.
- Không cài hai controller cùng tranh một Service khi chưa xác định cơ chế chọn class.
- Không dùng các lệnh nâng quyền mạng/route mà không hiểu ảnh hưởng tới máy cá nhân hoặc VPN doanh nghiệp.
- Địa chỉ được công bố trong Docker network có thể **không truy cập được từ thiết bị bên ngoài máy host**.

Lab ở phần sau cố ý **không đòi LB add-on**: hiện tượng `Pending` được dùng để học về ranh giới giữa Kubernetes Service API và hạ tầng. Có một phần thử nghiệm mở rộng nếu cluster đã được cung cấp LB controller.

### 5.4. Bốn loại phụ thuộc phải cùng đúng

| Điều kiện | Cần có gì? | Lỗi thường gặp |
|---|---|---|
| Kubernetes control plane | Service API và EndpointSlice controller vận hành | Selector sai, không có backend Ready |
| LB controller | Có controller đúng class và đủ quyền/API access | Không cấp được IP, IAM deny, controller không watch Service |
| Mạng và security | Địa chỉ có route, firewall mở đúng nguồn/port, health check phù hợp | EXTERNAL-IP có nhưng timeout |
| Backend/app | Pod Ready, listen đúng targetPort/protocol, không bị policy chặn | LB khỏe ở hạ tầng nhưng HTTP 503/timeout |

**Có IP không chứng minh có route. Có route không chứng minh backend khỏe. Backend khỏe không chứng minh LB được phép nhận traffic từ bên ngoài.** Hãy kiểm tra riêng từng lớp.

## 6. Các trường quan trọng trong spec LoadBalancer

### 6.1. type, ports, targetPort và protocol

Ví dụ:

```yaml
spec:
  type: LoadBalancer
  selector:
    app: inventory-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: web
```

Nếu Pod khai báo:

```yaml
ports:
  - name: web
    containerPort: 8080
```

thì Service port 80 có thể chuyển tới cổng 8080 của Pod. **Named targetPort phải trùng tên port backend** theo cấu hình hợp lệ. NodePort, LB listener và Pod target port có thể là **ba số cổng khác nhau**.

Không khẳng định `containerPort` tự mở firewall hay khởi động server; ứng dụng phải lắng nghe cổng đó.

### 6.2. nodePort và mặc định phân bổ NodePort

Trong nhiều cluster, Service `type: LoadBalancer` sẽ được cấp NodePort như một phần của semantics Service nếu không cấu hình loại bỏ:

```yaml
spec:
  type: LoadBalancer
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
      # nodePort được cấp tự động nếu cần
```

Khi xem:

```text
PORT(S): 80:31234/TCP
```

đây là **ví dụ cách hiển thị**: Service port 80, nodePort 31234. Dải NodePort mặc định thường là **30000–32767**, nhưng administrator có thể thay đổi dải; không gắn cứng giá trị vào runbook cho mọi cluster.

Nếu tự chọn:

```yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
    nodePort: 30080
```

phải bảo đảm 30080 nằm trong dải của cluster, chưa bị chiếm và được provider cho phép. Một số tổ chức không cho người dùng tự quyết định nodePort; dùng giá trị được cấp tự động thường đơn giản hơn.

### 6.3. allocateLoadBalancerNodePorts

Với provider hỗ trợ đường dữ liệu **không cần NodePort**, có thể xem xét:

```yaml
spec:
  type: LoadBalancer
  allocateLoadBalancerNodePorts: false
```

Điều quan trọng:

- Chỉ dùng khi LB implementation thực sự **không cần NodePort** để chuyển tới backend.
- Đặt `false` không cài controller, không tạo Pod routing và không bảo đảm IP sẽ được cấp.
- Nếu Service trước đó đã được cấp NodePort, việc đổi trường này sang false **không tự giải phóng** mọi `nodePort` đã cấp; cần quy trình xóa trường nodePort tương ứng khi thích hợp, sau khi hiểu provider và tránh gián đoạn.
- Đừng đổi ở production chỉ để “giảm số port mở” mà chưa xác minh thiết kế LB.

### 6.4. loadBalancerClass: chọn implementation được giao

Trong cluster có nhiều implementation LB, trường:

```yaml
spec:
  type: LoadBalancer
  loadBalancerClass: example.com/internal-lb
```

cho phép Service chỉ định **class mà một controller tương thích sẽ quản lý**. Giá trị ở đây là placeholder, **không phải class có sẵn**.

Quy tắc vận hành:

- Khi không khai báo, implementation mặc định của cluster có thể xử lý Service.
- Khi khai báo class, cần controller đã được cấu hình để nhận class đó; controller mặc định thông thường không được tự chiếm Service thuộc class khác.
- Class không tự tạo một cloud account, LB pool hay quyền IAM.
- Sau khi đặt class, API có ràng buộc về việc thay đổi; hãy coi lựa chọn class là quyết định cần review từ đầu, thay vì kỳ vọng patch qua lại tùy ý.

Đặt class không tồn tại là một nguyên nhân điển hình khiến Service ở `<pending>` ngay cả khi cluster có LB controller mặc định đang hoạt động.

### 6.5. loadBalancerIP và nhu cầu IP cố định

Một số tài liệu cũ có:

```yaml
spec:
  loadBalancerIP: 192.0.2.50
```

Trường `spec.loadBalancerIP` **đã bị deprecated** và không có cách triển khai nhất quán trên mọi provider. Đừng dựa vào nó cho một giải pháp cấp IP tĩnh mới. Nhiều provider dùng annotation, resource địa chỉ riêng, IP pool hoặc cơ chế LB controller chuyên dụng.

Nếu cần VIP cố định hoặc allowlist đối tác, phải xác định:

1. Ai sở hữu địa chỉ và vòng đời reservation?
2. Controller nào biết cách gắn địa chỉ đã đặt trước?
3. IP public hay private, một hay nhiều IP family?
4. Khi xóa/tạo lại Service, địa chỉ có được giữ không?
5. Có DNS TTL, failover và quota/chi phí phát sinh không?

Không copy một IP tĩnh từ ví dụ vào production hoặc address pool của người khác.

### 6.6. loadBalancerSourceRanges

Để hạn chế nguồn truy cập ở lớp LB theo **khả năng thực thi của provider**, có trường:

```yaml
spec:
  type: LoadBalancer
  loadBalancerSourceRanges:
    - 198.51.100.0/24
```

Dải `198.51.100.0/24` là dải ví dụ tài liệu; không phải CIDR nguồn được phép trong tổ chức của bạn.

**Không coi trường này là firewall tuyệt đối trong mọi cluster.** Việc enforce, hỗ trợ IPv4/IPv6, cách cấu hình rule và tương tác với NodePort/đường direct-to-Pod phụ thuộc provider/dataplane. Ngoài nó vẫn cần firewall/security groups, NetworkPolicy và authn/authz theo lớp.

Nếu một nguồn không thuộc dải trên, điều kiện mong muốn là bị chặn ở đường LB tương ứng; nhưng phải **kiểm thử thật từ nguồn được phép và nguồn bị chặn** trong staging trước khi dựa vào đó để công bố dịch vụ nhạy cảm.

### 6.7. Annotations của provider

Các nhà cung cấp thường có **annotations riêng** để chọn:

- Internet-facing hay internal scheme.
- Loại LB/network tier, shared hoặc dedicated.
- Subnet, security group/firewall, address pool.
- Idle timeout, health-check protocol/port/path.
- Protocol TCP/UDP/TLS, target type Node/Pod.
- IP reservation, cross-zone behavior và tags.

**Không có một tập annotation chung cho mọi provider.** Một annotation đúng ở một cloud có thể bị bỏ qua ở cloud khác. Một số controller dùng CRD/Ingress/Gateway thay vì annotations để cấu hình thêm. Kiểm tra tài liệu **theo controller và phiên bản cluster thực tế**; không tự suy ra từ những ví dụ của provider khác.

### 6.8. IP family: IPv4, IPv6 và dual-stack

Một Service có thể cần cấu hình `ipFamilyPolicy` và `ipFamilies` trong cluster hỗ trợ:

```yaml
spec:
  ipFamilyPolicy: PreferDualStack
```

Đây chỉ là trích, không phải cam kết mọi cloud LB hỗ trợ public IPv6. Cần kiểm tra:

- Cluster đã cấu hình dual-stack chưa.
- Service CIDR và Pod network hỗ trợ IP family nào.
- LB controller có cấp ingress IPv4 và/hoặc IPv6 theo yêu cầu không.
- Firewall, health check, DNS A/AAAA và client connectivity.
- EndpointSlice `addressType` và backend reachability.

Không khẳng định Service có hai ClusterIPs thì external LB cũng có hai địa chỉ public.

## 7. externalTrafficPolicy: Cluster và Local

Trường `externalTrafficPolicy` ảnh hưởng đáng kể tới đường traffic **đi vào Service từ bên ngoài** theo semantics Kubernetes. Hai giá trị cơ bản là `Cluster` và `Local`.

### 7.1. Cluster: có thể chuyển tới backend ở Node khác

```yaml
spec:
  type: LoadBalancer
  externalTrafficPolicy: Cluster
```

Với cách triển khai qua NodePort phổ biến, khi LB gửi traffic tới Node A, Node A có thể chuyển tới một endpoint hợp lệ **trên Node B/C**. Điều này làm tập backend rộng hơn, ít phụ thuộc việc Node nhận traffic có Pod local hay không.

Nhưng việc chuyển liên Node và masquerade có thể ảnh hưởng **IP nguồn mà backend nhìn thấy**. Nếu yêu cầu bảo toàn client source IP, phải đo trên kiến trúc cụ thể; không thể suy từ Service YAML rằng backend nhất định nhận IP client gốc.

### 7.2. Local: chỉ chọn backend local tại Node nhận traffic

```yaml
spec:
  type: LoadBalancer
  externalTrafficPolicy: Local
```

Trong kiểu NodePort, traffic ngoại vi đến Node A thường chỉ được đưa đến những endpoint **local trên chính Node A**, nếu chúng đủ điều kiện. Nếu không có endpoint local, Node đó không thể phục vụ theo phạm vi Local như bình thường.

Tác dụng thường gặp:

- Giảm forwarding liên Node trên đường traffic bên ngoài.
- Có thể bảo toàn client source IP tốt hơn khi external LB không tự SNAT.
- Khi đi kèm health check phù hợp, LB có thể loại Node không có endpoint local.

Những rủi ro:

- LB không health check đúng có thể gửi request tới Node không có endpoint local.
- Replica chỉ phân bố trên vài Node, tạo nguy cơ hot spot/traffic skew.
- Pod bị reschedule làm thay đổi Node nào có local backend.
- Local policy **không tự yêu cầu scheduler trải Pod đều trên mọi Node**.

### 7.3. Sơ đồ minh họa

```mermaid
flowchart TB
    C["Client"] --> LB["External LB"]
    LB --> NA["Node A<br/>không có Pod backend"]
    LB --> NB["Node B<br/>có Pod B"]
    NB --> PB["Pod B"]
    NA -.->|"Cluster: có thể chuyển liên Node"| PB
    NA -.->|"Local: không chọn Pod xa"| X["Không có backend local"]
```

Hai mũi tên từ Node A là **hai kịch bản cấu hình khác nhau**. Không dùng sơ đồ như kết luận rằng một packet trong cùng Service đồng thời theo cả hai.

### 7.4. So sánh

| Câu hỏi | Cluster | Local |
|---|---|---|
| Node không có Pod local có thể nhận traffic và chuyển tiếp? | Thường có thể, nếu còn endpoint hợp lệ toàn cluster | Thường không có backend hợp lệ cho traffic đó |
| Có thể chuyển liên Node? | Có | Không chọn endpoint xa theo Local |
| Có thể giữ client source IP tới Pod? | Phụ thuộc kiến trúc/NAT, có thể mất | Thường thuận lợi hơn, nhưng LB phía trước vẫn có thể SNAT |
| Yêu cầu LB health check theo local endpoint? | Ít phụ thuộc phân bố local hơn | **Rất quan trọng** với Node targets |
| Cần quan sát placement/backend readiness? | Có | Càng quan trọng |

**Local không phải chỉ thị scheduling.** Nếu muốn mỗi Node có một backend, xem xét DaemonSet hoặc chiến lược phân bố phù hợp (khi kiến trúc ứng dụng cho phép), không mong Service tự tạo replica.

### 7.5. internalTrafficPolicy là phạm vi khác

`internalTrafficPolicy` kiểm soát phạm vi endpoint được chọn cho **traffic nội bộ Service** trong các điều kiện được hỗ trợ:

```yaml
spec:
  internalTrafficPolicy: Cluster
```

hoặc `Local` khi cần backend cùng Node cho client nội bộ. Đừng nhầm với `externalTrafficPolicy`; một Service có thể dùng kết hợp hai chính sách. Điều kiện `Local` có thể khiến client trên Node không có endpoint local không nhận được response dù cluster có endpoint Ready ở Node khác.

## 8. Health check của LB khác readiness probe của Pod

Một hệ thống cân bằng tải ổn định cần biết **đích nào có thể nhận request**. Nhưng trong Kubernetes có nhiều lớp kiểm tra sức khỏe:

| Lớp | Cơ chế | Đối tượng được kiểm tra |
|---|---|---|
| Ứng dụng | Readiness probe hoặc readiness gates | Pod có sẵn sàng phục vụ không |
| Kubernetes discovery | EndpointSlice condition `ready`/`serving`/`terminating` | Endpoint đủ điều kiện theo trạng thái Kubernetes |
| External LB | Health check TCP/HTTP/HTTPS/protocol riêng | Target Node, Pod, proxy hoặc target group do provider cấu hình |
| Node status | Node Ready, taints, controller conditions | Node đủ điều kiện vận hành ở mức cluster |
| Quan sát nghiệp vụ | SLO/latency/error rate/transaction check | Request thực tế có thành công không |

**Những tín hiệu này không mặc định giống nhau.** Một Node có thể được LB coi là healthy nhưng backend app trên Pod lại NotReady, hoặc một Pod Ready dù API phụ thuộc bên ngoài đang lỗi.

### 8.1. healthCheckNodePort

Với Service `type: LoadBalancer` và `externalTrafficPolicy: Local`, Kubernetes có cơ chế **healthCheckNodePort** trong những cấu hình hỗ trợ để external LB kiểm tra Node có đủ điều kiện nhận traffic local.

Ví dụ trích status/spec quan sát sau khi API server cấp:

```yaml
spec:
  type: LoadBalancer
  externalTrafficPolicy: Local
  healthCheckNodePort: 31081
```

Con số chỉ minh họa. Trường này có giới hạn sử dụng theo type/policy; không tự khai báo tùy tiện trên Service khác. Cách provider health check đến Node, protocol, đường kiểm tra, nguồn IP và việc có sử dụng cổng đó hay không phụ thuộc implementation.

**Phân biệt:** `healthCheckNodePort` giúp đánh giá Node làm LB target trong thiết kế tương ứng; nó **không thay thế readiness probe của ứng dụng** và không bảo đảm database/service dependency phía sau khỏe.

### 8.2. Chuỗi hội tụ khi Pod thay đổi trạng thái

Giả sử Pod A đang Ready rồi bị yêu cầu terminate:

```text
Pod lifecycle / readiness
    ↓
EndpointSlice controller cập nhật condition/backend
    ↓
kube-proxy hoặc dataplane thay thế đồng bộ Service state
    ↓
LB controller/target health cơ chế riêng cập nhật nếu cần
    ↓
Kết nối mới chọn tập backend mới
```

Trong mọi bước có thể có **độ trễ bất đồng bộ**. Vì vậy:

- Pod mới Ready không bảo đảm external LB đã lập tức coi backend healthy.
- Pod Terminating không bảo đảm kết nối cũ đã biến mất hoặc chuyển sang Pod mới.
- Kết nối TCP cũ không tự được di chuyển khi backend bị xóa.
- Liveness probe không nên được dùng làm cơ chế cắt traffic quá nhạy, gây restart liên tục.

### 8.3. Graceful shutdown khi thay Pod

Ứng dụng nên phối hợp:

1. Ngừng nhận công việc mới hoặc chuyển readiness đúng thời điểm.
2. Xử lý SIGTERM và `terminationGracePeriodSeconds` phù hợp.
3. Drain keep-alive, HTTP/2, gRPC connection hoặc WebSocket theo hành vi ứng dụng.
4. Cho EndpointSlice, dataplane và external LB hội tụ trước khi tắt listener nếu kiến trúc cần.
5. Client có retry an toàn, timeout, idempotency key cho các thao tác tạo side effects.

Không có một flag Kubernetes đơn lẻ bảo đảm **zero dropped requests**. Phải kiểm thử cả đường từ client ngoài cluster tới backend qua LB.

### 8.4. Health check không được hiểu nhầm là policy bảo mật

LB có thể gửi health check từ địa chỉ nguồn riêng. Firewall/NetworkPolicy cần cho phép nguồn đó khi thích hợp, nhưng **không mở toàn bộ dải Internet** chỉ để health check thành công.

Nếu backend xác thực tất cả URL, hãy thiết kế endpoint health an toàn, không lộ dữ liệu nhạy cảm, nhưng đủ phản ánh khả năng phục vụ. Một HTTP `200` tĩnh không chứng minh đầy đủ nghiệp vụ.

## 9. Cân bằng tải, NAT, lưu giữ IP nguồn và kết nối lâu sống

### 9.1. LB hoạt động ở mức nào?

Một external LB có thể cân bằng ở tầng 4 (TCP/UDP) hoặc tầng 7 (HTTP/HTTPS), tùy loại và cấu hình sản phẩm. Trong khi đó Kubernetes Service forwarding thông thường là **lớp 4/flow**.

Ví dụ nếu LB là TCP load balancer:

```text
Client connection
  -> frontend LB IP:443
  -> LB chọn target NodeIP:NodePort
  -> Service dataplane chọn Pod backend
  -> TCP flow được duy trì theo trạng thái kết nối
```

Ở mô hình này có thể có **hai lớp cân bằng** (LB chọn Node, Service dataplane chọn Pod). Vì vậy không nên suy ra từ một rule LB đơn giản rằng mỗi backend Pod nhận đúng tỷ lệ request của một Node.

### 9.2. DNAT

Ở cơ chế NAT thường gặp, packet đích tới NodePort/ClusterIP được chuyển tới PodIP:targetPort bằng **DNAT** hoặc cơ chế chuyển tiếp tương đương.

```text
Đích ban đầu: LB hoặc NodeIP:30080
Đích sau Service forwarding (ví dụ):
             10.244.2.25:8080
```

Không phải provider nào cũng thực hiện tất cả bước DNAT này; direct-to-Pod và eBPF socket load balancing có thể có đường xử lý khác.

### 9.3. SNAT và địa chỉ client thật

**SNAT/masquerade** có thể xảy ra ở external LB, Node, Service dataplane hoặc NAT thiết bị biên. Backend thấy IP nào phụ thuộc **từng lớp**.

`externalTrafficPolicy: Local` thường giúp bảo toàn IP nguồn khi Node nhận traffic trực tiếp và LB không đổi IP nguồn. Tuy nhiên, nếu external LB **đã là HTTP reverse proxy/TCP proxy thực hiện SNAT**, backend vẫn có thể thấy IP của LB.

Trong ứng dụng L7, header `X-Forwarded-For` hoặc PROXY protocol có thể được dùng **nếu LB và backend cùng hỗ trợ**. Không tin bất cứ client nào tự gửi header này; chỉ chấp nhận thông tin forwarded từ **proxy được cấu hình tin cậy**, để tránh giả mạo IP và bypass rate limit.

### 9.4. Conntrack/flow state và backend thay đổi

Ở dataplane NAT truyền thống, **conntrack** giúp duy trì ánh xạ kết nối. Với các implementation khác, có thể tồn tại bảng state tương đương.

Một request HTTP mới trên kết nối TCP mới có thể được chọn backend khác. Nhưng một HTTP keep-alive connection hoặc gRPC channel dài sống có thể tiếp tục nói chuyện với **cùng backend** qua rất nhiều request.

Khi Deployment rollout:

- EndpointSlice có thể chuyển sang backend mới.
- Connection cũ vẫn gắn với backend cũ cho đến khi kết thúc/timeout hoặc xảy ra lỗi.
- LB có thể có idle timeout, drain timeout hoặc sticky session riêng.
- Client cần khả năng reconnect và retry phù hợp.

Không đòi mỗi HTTP request luân phiên Pod trong một test chỉ dùng một TCP connection.

### 9.5. Session affinity và load distribution

Service có thể đặt `sessionAffinity: ClientIP` để những kết nối từ cùng client IP được giữ với một backend trong cửa sổ thích hợp. External LB cũng có thể có affinity/stickiness của riêng nó.

Khi có **hai lớp affinity**, phân phối traffic có thể lệch. Đừng dùng kết quả “Pod A nhận nhiều request hơn” như bằng chứng duy nhất rằng LB controller sai.

Nếu muốn cân bằng theo HTTP request/path/header, cần cân nhắc Ingress/Gateway, reverse proxy hoặc client-side LB phù hợp, thay vì mong Service L4 tự đọc nội dung HTTP/gRPC.

## 10. DNS nội bộ, DNS công khai và TLS trong thiết kế LoadBalancer

Một Service có thể có **hai tên DNS hoàn toàn khác nhau**:

1. Tên Service nội bộ, ví dụ `orders-public.shop.svc.cluster.local`.
2. Tên miền công khai/do doanh nghiệp quản lý, ví dụ `api.shop.example`.

Đây không phải hai alias mà Kubernetes tự động bảo đảm đồng bộ.

### 10.1. Kubernetes DNS cho Service

Với Service có ClusterIP trong namespace `shop`, DNS bên trong cluster thường có dạng:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Trong nhiều cluster, cluster domain là `cluster.local`, nhưng có thể khác. CoreDNS phục vụ record theo thông tin Service; record thường trỏ về **ClusterIP**, không mặc định trỏ về địa chỉ public LoadBalancer.

Vì vậy, từ Pod nội bộ:

```text
orders-public.shop.svc.cluster.local
  -> 10.96.20.30      (minh họa ClusterIP)
```

Còn client Internet thường dùng DNS được quản lý ngoài cluster:

```text
api.shop.example
  -> 203.0.113.25     (minh họa LB ingress IP)
```

hoặc record trỏ tới hostname do provider cấp.

### 10.2. Không mặc định có public DNS khi tạo LoadBalancer

Kubernetes cập nhật `status.loadBalancer.ingress` khi controller provision thành công, nhưng nó **không bắt buộc tạo record cho tên miền của doanh nghiệp**. Việc tạo public DNS thường cần:

- Quản lý DNS thủ công có kiểm soát.
- GitOps/IaC của tổ chức.
- Một controller như ExternalDNS nếu được cài và cấu hình để đọc đúng resource/provider.
- Chính sách phê duyệt zone, ownership, TTL và cleanup.

Nếu dùng ExternalDNS, nó vẫn cần credential/permissions tới DNS provider và cấu hình owner/filter phù hợp. **Không cài DNS controller với quyền sửa toàn bộ zone production** chỉ để demo.

### 10.3. Public IP có thể thay khi tái tạo LB

Nếu địa chỉ LB không được reserve:

- Xóa/tạo lại Service hoặc LB có thể làm IP/hostname thay.
- DNS cache/TTL có thể khiến client còn dùng địa chỉ cũ một thời gian.
- Firewall allowlist của đối tác có thể chưa cập nhật.
- Chuyển private/public LB có thể cần hostname và route khác.

Với hệ thống cần endpoint ổn định, nên quản lý **IP/hostname reservation** theo khả năng provider và thiết kế cutover DNS với khả năng quan sát.

### 10.4. TLS termination có thể nằm ở nhiều lớp

```text
Mô hình A: TCP passthrough
  Client TLS --> L4 LB --> Pod TLS listener

Mô hình B: TLS termination tại LB
  Client TLS --> LB giải mã --> HTTP/TCP tới backend

Mô hình C: TLS termination tại Gateway/Ingress
  Client TLS --> External LB --> Gateway/Ingress --> Service backend

Mô hình D: Re-encryption
  Client TLS --> LB/Gateway giải mã --> TLS mới tới backend
```

**Service type LoadBalancer tự nó không khai báo một giao thức TLS termination phổ quát.** Các tùy chọn certificate, listener TLS và backend protocol phụ thuộc LB controller/provider hoặc Ingress/Gateway đứng sau.

Nếu LB terminate TLS:

- Chứng chỉ phải khớp tên miền qua SAN.
- Private key phải được quản lý đúng nguồn/secret manager và rotation.
- Backend protocol/port phải tương thích.
- Có kế hoạch bảo vệ đường LB → backend nếu đi qua mạng không đáng tin.
- Client IP/forwarded headers được tin cậy theo proxy chain, không tin header tự khai.

Nếu TLS passthrough, ứng dụng backend cần biết xử lý TLS/SNI, certificate và policy trực tiếp; LB không hiểu HTTP Host/path theo cách tương tự reverse proxy L7.

### 10.5. NetworkPolicy và firewall là những lớp khác nhau

Một LoadBalancer Service có địa chỉ public **không biến NetworkPolicy thành firewall perimeter**. Trong hệ thống thực tế có thể có:

```text
Internet
  -> Cloud firewall / WAF / DDoS layer
  -> LB listener / target group
  -> Node firewall / host routing
  -> CNI NetworkPolicy
  -> Pod TLS/auth/application
```

Không phải mọi lớp đều hiện diện trong mọi cluster. Cần xác định **chính xác lớp nào thực thi policy nào** và kiểm tra traffic thật.

NetworkPolicy có thể áp dụng trước hoặc sau một số bước NAT tùy CNI/dataplane, làm IP nguồn/đích được policy nhìn thấy khác nhau. Không copy một NetworkPolicy bất kỳ rồi kết luận đã hạn chế toàn bộ đường LB.

### 10.6. Có LoadBalancer Service không đồng nghĩa mở cổng Internet vô điều kiện

Một LB private có thể được cấp địa chỉ từ dải nội bộ. Ngược lại, Service LB public tạo endpoint reachable nhưng vẫn cần firewall/auth/TLS.

Kiểm tra:

- Public/private scheme thực theo provider.
- Source CIDR và LB listener được phê duyệt.
- Security group/VPC firewall/hệ thống mạng on-prem.
- TLS/SNI, certificate, authn/authz, rate limiting và audit.
- LB health check có được phép đi tới target không.
- Logging có bảo vệ PII/token và chống truy cập trái phép không.

Trên production, **chỉ một dòng `type: LoadBalancer` có thể làm thay đổi bề mặt tấn công và chi phí đáng kể**.

## 11. Manifest minh họa cho ứng dụng và LoadBalancer

Ví dụ ứng dụng `catalog-api` lắng nghe HTTP port 8080, Service yêu cầu LB nhận port 80.

### 11.1. Deployment backend

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog
  labels:
    app.kubernetes.io/name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example.invalid/catalog-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

**Chưa phải manifest chạy được:** image `example.invalid` và endpoint `/ready` chỉ là placeholder; ứng dụng phải thực sự cung cấp chúng. Mục tiêu là thấy mối liên hệ Deployment labels → EndpointSlice → Service target.

### 11.2. Service LoadBalancer tương ứng

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-public
  namespace: catalog
  labels:
    app.kubernetes.io/name: catalog-api
spec:
  type: LoadBalancer
  selector:
    app: catalog-api
  externalTrafficPolicy: Cluster
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Khi apply, controller EndpointSlice sử dụng selector `app=catalog-api`; controller LB xem `type: LoadBalancer` để provision. Hai việc này **không thay thế lẫn nhau**.

Nếu Pod `Ready=0/1` vì endpoint `/ready` chưa tồn tại, LB vẫn có thể được cấp IP nhưng thiếu backend phù hợp. Nếu controller LB không tồn tại, Pods có thể `Ready=3/3`, ClusterIP hoạt động, nhưng `EXTERNAL-IP <pending>`.

### 11.3. Cấu hình cần xem lại trước production

| Mục | Câu hỏi review |
|---|---|
| DNS | Ai tạo/duy trì record public? TTL và cutover ra sao? |
| LB class | Service được controller nào xử lý? Có cần class provider riêng? |
| Network | LB public/private? VPC/subnet, IP range, firewall có đúng? |
| Security | TLS termination ở đâu? Auth/WAF/rate limits/NetworkPolicy? |
| Source IP | Cần giữ IP client? `externalTrafficPolicy`/proxy headers có được kiểm chứng? |
| Backend | EndpointSlice/port/readiness/graceful shutdown đúng chưa? |
| Operations | LB health check, metrics, audit, rollback, cost/quota? |
| Capacity | Có đủ replicas/Node capacity cho rollout và peak traffic? |
| IP | Có yêu cầu static IP/dual-stack/allowlist đối tác không? |

Không sử dụng `kubectl expose deployment --type=LoadBalancer` như đường tắt để bỏ qua review; nó có thể tạo resource phơi ra mạng nếu cluster có provider hỗ trợ.

## 12. Lab kind: Service LoadBalancer khi chưa tích hợp provider

Lab này minh họa chính xác ranh giới **Kubernetes Service vs external LB** mà không cài phần mềm mạng có ảnh hưởng cấp cluster.

Mục tiêu:

1. Tạo cluster kind riêng và namespace lab.
2. Chạy Deployment có hai Pod HTTP trả về hostname backend.
3. Tạo **hai Service cùng selector**: một `ClusterIP` và một `LoadBalancer`.
4. Kiểm tra Service VIP, port, NodePort (nếu được cấp), EndpointSlice và trạng thái ingress.
5. Từ Pod client, gọi cả hai Service bằng DNS và ClusterIP.
6. Nhận diện `EXTERNAL-IP <pending>` là kết quả có thể bình thường khi không có LB controller.
7. Thử LoadBalancer external **chỉ nếu controller đã được cung cấp và địa chỉ thực sự reachable**.
8. Dọn đúng phạm vi sở hữu, không xóa kube-proxy/CNI hay tự mở firewall.

### 12.1. Điều kiện và phạm vi

Máy thực hành cần:

- `kubectl` và `kind` đã cài.
- Container engine được kind hỗ trợ.
- CPU/RAM đủ cho cluster kind và tối thiểu hai Pod backend.
- Mạng có thể kéo `busybox:1.36`.
- Quyền tạo/xóa **cluster local của chính bạn**, không dùng kubeconfig production.

Tên bài:

```text
Kind cluster:  lb-integration-lab
Kubectl context: kind-lb-integration-lab
Namespace:     lb-integration-lab
Deployment:    demo-backend
ClusterIP Svc: demo-internal
LoadBalancer:  demo-loadbalancer
Client Pod:    lb-client
```

**Không cài MetalLB hoặc cloud-provider-kind vào cluster khác chỉ để thoát trạng thái Pending.** Thực nghiệm không phụ thuộc các add-on đó và không yêu cầu truy cập Internet vào dịch vụ.

### 12.2. Preflight công cụ và cluster

```bash
kubectl version --client
kind version
kind get clusters
```

Nếu đã có cluster `lb-integration-lab` không thuộc quyền bạn, **không xóa, không chỉnh**. Chọn tên mới và cập nhật toàn bộ context/manifest tương ứng.

Chỉ khi tên trống và bạn được phép tạo:

```bash
kind create cluster --name lb-integration-lab

kubectl config get-contexts
kubectl --context kind-lb-integration-lab cluster-info
kubectl --context kind-lb-integration-lab get nodes -o wide
```

Tài nguyên kind mặc định có thể chỉ có một control-plane Node, nhưng điều đó không ngăn chúng ta quan sát chức năng Service nội bộ. Nếu muốn kiểm tra HA hoặc cross-node routing, cần thiết kế riêng cluster nhiều worker, ngoài phạm vi tối thiểu của lab này.

### 12.3. Tạo namespace

```bash
kubectl --context kind-lb-integration-lab \
  get namespace lb-integration-lab
```

Nếu kết quả là `NotFound` trên cluster đúng của bạn:

```bash
kubectl --context kind-lb-integration-lab \
  create namespace lb-integration-lab
```

Nếu namespace đã tồn tại và chứa tài nguyên nhóm khác, hãy chọn tên khác, sửa namespace trong manifest và **mọi lệnh**; không xóa namespace để “làm lại từ đầu”.

### 12.4. Manifest Deployment và hai Service

Lưu vào file local `lb-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-backend
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-integration-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lb-demo
  template:
    metadata:
      labels:
        app: lb-demo
        app.kubernetes.io/name: lb-integration-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              hostname > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-internal
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-integration-demo
spec:
  type: ClusterIP
  selector:
    app: lb-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: demo-loadbalancer
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-integration-demo
spec:
  type: LoadBalancer
  selector:
    app: lb-demo
  externalTrafficPolicy: Cluster
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Hai Service đều chọn Pod bằng `app=lb-demo` và gửi tới port có tên `http` trên backend (8080). Trong mọi kết quả, **HTTP response là hostname của Pod**; không có database, Secret hay kết nối thật ra ngoài.

Những điểm an toàn của lab:

- Không dùng image ứng dụng từ nguồn tùy ý; BusyBox chỉ dành cho học tập.
- Tắt tự mount token ServiceAccount vì server không cần Kubernetes API.
- Requests thấp để tránh Pending do thiếu capacity.
- Không yêu cầu LoadBalancer public; nếu cluster có LB controller bất ngờ, phải **xác minh exposure** trước khi tiếp tục.

### 12.5. Dry-run và kiểm tra trước apply

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply --dry-run=server -f lb-demo.yaml -o name

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  diff -f lb-demo.yaml
```

Lệnh `kubectl diff` có thể trả **exit code 1** khi có khác biệt. Server-side dry-run kiểm tra API validation/admission, nhưng **không thực sự provision LB, không cấp external IP và không kiểm thử network**.

Chỉ sau khi xác minh context và manifest:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply -f lb-demo.yaml

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  rollout status deployment/demo-backend --timeout=180s

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get deployments,pods,services -o wide
```

Nếu Deployment chưa Ready, đọc Events trước khi chẩn đoán Service. ImagePullBackOff, process crash hoặc readiness không đạt có thể khiến EndpointSlice chưa có backend khỏe dù Service API tồn tại.

### 12.6. Đọc cả ClusterIP và EXTERNAL-IP

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-internal demo-loadbalancer -o wide

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  describe svc demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer -o yaml
```

Ví dụ kết quả trong kind **chưa có LB controller**:

```text
NAME                TYPE           CLUSTER-IP    EXTERNAL-IP   PORT(S)
demo-internal       ClusterIP      10.96.10.10   <none>        80/TCP
demo-loadbalancer   LoadBalancer   10.96.10.20   <pending>     80:31234/TCP
```

**Các IP/port chỉ minh họa.** Hãy dùng giá trị thật từ cluster. Nếu cluster có add-on/controller, kết quả có thể khác, kể cả được cấp ingress IP. Giá trị `<none>` của ClusterIP Service không cần external address, còn `<pending>` của LoadBalancer phản ánh chưa có external ingress.

Một ClusterIP đã được cấp và có backend nhưng LoadBalancer Pending là **điều hợp lý** khi thiếu LB integration.

### 12.7. Xem trực tiếp các trường quan trọng bằng JSONPath

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{.metadata.name}{"\n"}{.spec.type}{"\n"}{.spec.clusterIP}{"\n"}'

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{range .spec.ports[*]}{.port}{" => "}{.targetPort}{" nodePort="}{.nodePort}{"\n"}{end}'

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{range .status.loadBalancer.ingress[*]}{.ip}{" "}{.hostname}{"\n"}{end}'
```

Nếu chưa được cấp địa chỉ, JSONPath ingress **có thể không in gì**. Không nhầm output rỗng với “IP bằng 0” hoặc “kubectl lỗi”. Nếu NodePort không được cấp do cluster/provider hoặc cài đặt phù hợp, trường nodePort có thể rỗng/0.

### 12.8. EndpointSlice dùng chung backend logic

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get pods -l app=lb-demo -o wide

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices -l kubernetes.io/service-name=demo-internal

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices -l kubernetes.io/service-name=demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices -l kubernetes.io/service-name=demo-loadbalancer -o yaml
```

Kỳ vọng hai Service đều có EndpointSlice liên kết với backend `demo-backend` nếu Pods Ready. Không nhất thiết hai Service tạo **cùng một object EndpointSlice**: chúng được quản lý/liên kết riêng theo Service name.

Khi EndpointSlice có backend Ready, **ClusterIP routing có thể hoạt động độc lập với việc external LB chưa được provision**.

### 12.9. Pod client để kiểm tra nội bộ

Lưu `lb-client.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lb-client
  namespace: lb-integration-lab
  labels:
    app.kubernetes.io/name: lb-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Kiểm tra và áp dụng:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply --dry-run=server -f lb-client.yaml -o name

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  apply -f lb-client.yaml

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  wait --for=condition=Ready pod/lb-client --timeout=120s
```

Client chỉ gọi những Service trong namespace lab. Không cần công khai port ra máy host hoặc Internet.

### 12.10. DNS Service nội bộ

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- cat /etc/resolv.conf

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- nslookup demo-internal

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- nslookup demo-loadbalancer
```

Trong namespace lab, DNS thường trả **ClusterIP tương ứng** cho cả hai Service. Điều đó **không có nghĩa** DNS đang trả public LB IP, cũng không chứng minh cloud controller đã cấp địa chỉ.

### 12.11. Gọi cả hai Service khi LB còn Pending

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- wget -qO- http://demo-internal/

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- wget -qO- http://demo-loadbalancer/
```

Kỳ vọng response là hostname của một backend Pod. Kể cả khi `EXTERNAL-IP <pending>`, request nội bộ qua `demo-loadbalancer` **có thể thành công** vì Service vẫn có ClusterIP và dataplane nội bộ.

Gửi nhiều kết nối mới:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- sh -c \
  'for i in 1 2 3 4 5 6 7 8 9 10; do wget -qO- http://demo-loadbalancer/; done'
```

Có thể thấy hostname của hai Pod ở các lần gọi. Nhưng **không bắt buộc chia đều 5–5**: thuật toán, lựa chọn flow, trạng thái endpoint và keep-alive ảnh hưởng phân phối. Nếu chỉ thấy một backend, chưa đủ bằng chứng LB/Service hỏng.

### 12.12. Gọi ClusterIP trực tiếp

Đọc IP thực:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Giả sử trả `10.96.10.20`, chạy từ client Pod (thay IP thực):

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  exec lb-client -- wget -qO- http://10.96.10.20/
```

Nếu gọi ClusterIP thành công nhưng DNS tên Service thất bại, cần kiểm tra **CoreDNS/resolver**, không nên quy lỗi external LB. Nếu cả ClusterIP và tên lỗi trong khi Pod backend Ready, xem EndpointSlice, targetPort, Service dataplane và NetworkPolicy.

### 12.13. Kiểm tra port-forward có giới hạn gì?

Bạn có thể chạy:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  port-forward deployment/demo-backend 18080:8080
```

Rồi từ một terminal khác thử `http://127.0.0.1:18080/`. Nhưng **port-forward đi tới một Pod được chọn qua đường API/kubelet theo cơ chế kubectl**; nó **không chứng minh LoadBalancer bên ngoài hoặc Service VIP routing hoạt động**.

Đặc biệt, port-forward thành công **không thay thế** kiểm thử LB frontend, firewall, target group hoặc health check nếu bạn có LB thật.

### 12.14. Khi nào mới thử IP/hostname bên ngoài?

Trong kind chưa tích hợp LB provider, **không có external ingress để gọi**, và kết quả `<pending>` là một kết quả học tập hợp lệ. Không tự đoán IP từ ClusterIP/NodePort hoặc dùng IP Node như thể đó là external load balancer.

Nếu **cluster lab/staging do bạn sở hữu đã có LB controller được phê duyệt**, kiểm tra:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer -o wide

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  describe svc demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get svc demo-loadbalancer \
  -o jsonpath='{range .status.loadBalancer.ingress[*]}{.ip}{" "}{.hostname}{"\n"}{end}'
```

Khi ingress có địa chỉ được cấp, tiếp tục xác minh **đường mạng thực**:

1. Địa chỉ là public hay private? Máy client có route tới đó không?
2. Listener port 80/TCP đã được controller cấu hình chưa?
3. Firewall/source ranges cho phép client thử nghiệm không?
4. LB targets/health checks có backend khỏe không?
5. Có TLS proxy/hostname/Host header cần đặt không?

Chỉ khi những điều kiện đó đúng, từ một máy trong **mạng được phép**, gọi địa chỉ được cấp:

```bash
# THAY <LB_ADDRESS> bằng IP hoặc hostname thật được controller trả.
# Chỉ chạy từ mạng lab/staging được phép kiểm thử.
curl --connect-timeout 5 --max-time 10 \
  http://<LB_ADDRESS>/
```

Với hostname có TLS, **không đổi tùy tiện sang IP** nếu certificate/SNI/Host có ràng buộc. Phép thử từ máy laptop thành công không bảo đảm mọi region/client đều truy cập được; cần biết khu vực network, LB scheme, DNS và policy của hệ thống.

Nếu local kind có LB plugin, địa chỉ có thể nằm trong mạng container host và **không route được từ máy khác**. Đây là giới hạn topology, không nhất thiết là lỗi controller.

### 12.15. Khi thiếu controller: thu thập bằng chứng, không sửa đại

Nếu `EXTERNAL-IP <pending>`:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  describe service demo-loadbalancer

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get endpointslices \
  -l kubernetes.io/service-name=demo-loadbalancer
```

Nếu Service có EndpointSlice Ready, thử ClusterIP thành công nhưng ingress còn rỗng, đó là bằng chứng mạnh rằng **Service forwarding nội bộ ổn**, còn cần xác định **LB integration/provisioning**. Events có thể có thông báo provider, quota hoặc authorization, nhưng nếu không có controller thì cũng có thể không xuất hiện thông tin cấp phát hữu ích.

**Không chờ vô hạn** và không tự động sửa `type` qua lại trong loop. Muốn có LB thật, phải dùng một môi trường có controller tương thích được thiết lập đúng.

### 12.16. Không cài add-on LB bằng lệnh ngẫu nhiên

Để thử MetalLB hoặc cloud-provider-kind sâu hơn, cần một **bài lab hạ tầng riêng** với:

- Address pool được phê duyệt, không trùng subnet hoặc IP đã sử dụng.
- Cơ chế route/L2/BGP tương thích host và mạng.
- Quyền cài controller/CRD và quản lý network.
- Tài liệu cài đặt theo **version cụ thể**; bảo đảm rollback và cleanup.
- Mô hình mạng hiểu rõ địa chỉ VIP có thể truy cập từ đâu.

Bài này chỉ mô tả điều kiện tích hợp, **không đưa lệnh cài add-on trên Node hoặc chỉnh router** vì có thể ảnh hưởng network bên ngoài bài học. Việc quan sát `Pending` trên kind mặc định đã chứng minh Kubernetes API **không tương đương tài nguyên LB của provider**.

### 12.17. Dọn dẹp an toàn

Trước khi xóa:

```bash
kubectl --context kind-lb-integration-lab cluster-info

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  get deployments,pods,services
```

Chỉ khi các resource thuộc lab của bạn:

```bash
kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  delete -f lb-client.yaml

kubectl --context kind-lb-integration-lab -n lb-integration-lab \
  delete -f lb-demo.yaml
```

Nếu cluster lab tình cờ có LB controller, xóa Service có thể kích hoạt **deprovision tài nguyên LB**. Hãy kiểm tra owner, DNS và địa chỉ được cấp trước khi xóa, để không làm mất một endpoint dùng chung.

Chỉ khi namespace và cluster thực sự **thuộc riêng bài thực hành** và không còn dữ liệu/người dùng khác:

```bash
kubectl --context kind-lb-integration-lab \
  delete namespace lb-integration-lab

# Thao tác cuối: xóa toàn bộ cluster kind, không chỉ Namespace.
kind delete cluster --name lb-integration-lab
```

Không dùng những lệnh này trên cluster dùng chung. `kind delete cluster` hủy toàn bộ cluster có tên chỉ định và các workload/storage cục bộ phụ thuộc trong phạm vi đó.

### 12.18. Kết quả cần ghi vào báo cáo lab

| Quan sát | Kết quả cần ghi | Kết luận phù hợp |
|---|---|---|
| Pod Ready | 2/2 hay giá trị thực | Backend có đủ điều kiện theo readiness không? |
| EndpointSlice | Danh sách địa chỉ/conditions | Selector và Pod ports có khớp không? |
| ClusterIP nội bộ | Hai giá trị VIP | API cấp địa chỉ nội bộ cho từng Service |
| NodePort | Giá trị được cấp hoặc vắng mặt | Cluster có cấp NodePort cho LB không? |
| EXTERNAL-IP | Pending, IP, hostname thực | LB controller đã công bố địa chỉ hay chưa? |
| Client gọi `demo-internal` | Hostname backend | ClusterIP Service có xử lý được HTTP không? |
| Client gọi `demo-loadbalancer` | Hostname backend | LB Service cũng có đường nội bộ khi backend/dataplane đúng |
| Client ngoài gọi LB | Thành công/thất bại/n/a | Chỉ có ý nghĩa khi provider và route có thật |

**Kết luận trung tâm của lab:** Một LoadBalancer Service tồn tại, có ClusterIP và backend Ready **không có nghĩa** đã có external load balancer. Mặt khác, **chưa được cấp external IP không có nghĩa Service nội bộ bị hỏng**.

## 13. Troubleshooting: phân biệt Pending, No Backend và Network Unreachable

Khi external client không gọi được một LoadBalancer Service, hãy tìm xem **lỗi xảy ra trước hay sau bước cấp LB**.

### 13.1. Cây quyết định

```mermaid
flowchart TD
    A["Client không gọi được LoadBalancer Service"] --> B["Đúng context/namespace/Service?"]
    B --> C{"status.loadBalancer.ingress<br/>có IP/hostname?"}
    C -->|Chưa có| D["LB controller/class/IAM/quota<br/>subnet/address pool/Events"]
    C -->|Có| E{"Địa chỉ có route/listener/<br/>firewall từ client?"}
    E -->|Không| F["Public/private scheme, DNS,<br/>LB frontend, network/firewall"]
    E -->|Có| G{"LB target/health check<br/>có healthy?"}
    G -->|Không| H["externalTrafficPolicy Local,<br/>NodePort/direct target, health port"]
    G -->|Có| I{"Service EndpointSlice<br/>có backend Ready?"}
    I -->|Không| J["Selector, Pod labels, readiness,<br/>targetPort, controller"]
    I -->|Có| K{"Client trong cluster gọi<br/>ClusterIP và PodIP?"}
    K -->|Không| L["CNI, Service dataplane,<br/>NetworkPolicy, app listener"]
    K -->|Có| M["TLS/Host/SNI, source policy,<br/>conntrack, client/app timeouts"]
```

Cây quyết định có tính **định hướng**, không phải một hệ chẩn đoán tự động hoàn toàn. Một lỗi firewall hoặc NetworkPolicy có thể tác động nhiều lớp; kết quả thử nghiệm cần được ghi kèm vị trí máy client, IP family, protocol và thời điểm.

### 13.2. Bước 1 — Service spec và status

Lệnh đọc:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get svc <SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe svc <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get svc <SERVICE_NAME> -o yaml
```

Đọc:

- `type: LoadBalancer` đúng không?
- `loadBalancerClass` có được một controller xử lý không?
- `status.loadBalancer.ingress` có IP/hostname không?
- `port`/`targetPort`/`protocol` đúng ứng dụng không?
- `externalTrafficPolicy` và `healthCheckNodePort` phù hợp không?
- `loadBalancerSourceRanges`/annotations có giới hạn kết nối không?
- `ipFamilies` và public IPv4/IPv6 có phù hợp không?

Không đổi Service class hoặc xóa/tạo lại LB chỉ vì thấy `<pending>` khi chưa đọc Event/provider logs.

### 13.3. Bước 2 — Kiểm tra controller và hạ tầng

Nếu chưa được cấp ingress, kiểm tra theo quyền được cấp:

- Cluster có LB controller/CCM nào thực sự quản lý loại Service này?
- Controller có chạy khỏe và watch đúng namespace/class không?
- Service `loadBalancerClass` có khớp với controller nào không?
- Tài khoản controller có quyền cloud API/IAM phù hợp không?
- Subnet/zone/address pool còn IP trống không?
- Quota số LB/listener/target/health check có bị vượt không?
- Public/private scheme và route đã được khai báo đúng chưa?
- Event/controller log có báo lỗi tạo listener, target hoặc firewall không?

Nếu controller không có quyền đọc hoặc ghi tài nguyên provider, người vận hành ứng dụng không nên tự tìm token cluster-admin; hãy chuyển bằng chứng tới đội nền tảng/cloud quản lý controller.

### 13.4. Bước 3 — Nếu đã có ingress nhưng client timeout

Tập trung vào external path:

- DNS public trả đúng IP/hostname LB không? Cache/TTL còn giữ địa chỉ cũ không?
- Địa chỉ LB là private hay public? Client có route tới subnet đó không?
- Listener cổng và protocol được cấu hình đúng không?
- Firewall/security group/source CIDR có chặn client không?
- LB health check có target healthy không?
- NodePort được cấp/chuyển tới Node đúng không, hoặc target type là Pod IP?
- Nếu `Local`, Node nhận traffic có endpoint local Ready không?
- Backend TLS/HTTP mode có khớp LB termination và Host/SNI không?

**Không kết luận LoadBalancer được provision thành công có nghĩa mọi client đều tới được nó.** LB có thể sống nhưng đường từ client bị policy hoặc route chặn.

### 13.5. Bước 4 — Nếu ClusterIP nội bộ cũng thất bại

Từ Pod client thuộc mạng/namespace kiểm thử phù hợp:

```text
GET http://<service-name>.<namespace>.svc.<cluster-domain>:<port>/
GET http://<service-clusterip>:<port>/
GET http://<backend-podip>:<target-port>/
```

Đây là **khuôn mẫu**, không phải URL chạy nguyên xi. Nếu DNS lỗi nhưng ClusterIP hoạt động, điều tra CoreDNS; nếu Pod IP hoạt động mà ClusterIP không, điều tra Service selector/EndpointSlice/dataplane/policy; nếu Pod IP cũng lỗi, điều tra app listener/CNI/NetworkPolicy.

Đừng dùng port-forward để kết luận LB external khỏe, vì port-forward có thể bypass đường Service VIP và LB provider.

### 13.6. EndpointSlice và trạng thái readiness

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <BACKEND_POD_NAME>
```

Kiểm tra Service selector vs Pod labels, EndpointSlice address/port vs backend, readiness và Pod terminating. Một Service có external IP hợp lệ **vẫn có thể không có endpoint để chuyển tiếp**.

### 13.7. NetworkPolicy, firewall và NAT

Nếu Node targets healthy nhưng backend bị timeout, kiểm tra:

- NetworkPolicy ingress tới Pod backend.
- CNI/kernel dataplane đang thực thi policy ở vị trí nào.
- Source IP mà backend thấy sau LB/NAT.
- Firewall Node security group, route Pod CIDR và targetPort.
- HostNetwork hoặc direct-to-Pod mode có tương thích provider không.

Không copy một NetworkPolicy “allow all” vào production để thử; thay policy có thể phá ranh giới bảo mật. Dùng test có phạm vi hẹp, log flow/metric thích hợp và quy trình approval.

### 13.8. Bảng triệu chứng và hướng chẩn đoán

| Triệu chứng | Nguyên nhân cần xét | Bằng chứng cần lấy |
|---|---|---|
| Service LoadBalancer `EXTERNAL-IP <pending>` rất lâu | Không có LB controller, sai class, IAM/quota/subnet/address pool | Service Events, controller logs, provider API status |
| Service ClusterIP dùng được nhưng ingress Pending | Internal Service dataplane hoạt động, LB provisioning chưa hoàn tất | Pod client gọi ClusterIP, trạng thái LB controller |
| IP ingress có nhưng ngoài mạng timeout | Private LB, route, firewall, listener hoặc target health | DNS, LB listener/health, firewall, scheme |
| Browser báo DNS NXDOMAIN cho domain công khai | Public DNS chưa tạo hoặc record sai | DNS zone, TTL, external DNS controller |
| DNS công khai đúng, TCP connect refused | Listener/port/protocol/firewall, LB target routing | LB configuration, packet path, provider logs |
| HTTPS báo certificate mismatch | Chứng chỉ không khớp hostname/SNI hoặc TLS termination sai lớp | Client TLS handshake, SAN, LB/Gateway config |
| `NodePort` có nhưng từ laptop không truy cập được | Node IP không route từ laptop, Docker bridge, firewall | Vị trí laptop và mạng Node, network topology |
| `externalTrafficPolicy: Local` làm một phần client lỗi | LB gửi tới Node không có backend local Ready | Node targets, health check, Pod placement |
| Backend thấy source IP của LB/Node | SNAT ở LB, Node hoặc proxy | LB target mode, traffic policy, trusted proxy info |
| Deployment 3/3 Ready nhưng LB health check fail | Health-check protocol/path/port/source sai hoặc thiếu route | LB target health reasons, NodePort/direct Pod reachability |
| Service có IP ingress nhưng EndpointSlice trống | Selector/labels không khớp hoặc backend chưa Ready | Service selector, EndpointSlice, Pod conditions |
| Backend PodIP gọi được, Service ClusterIP lỗi | Service forwarding/EndpointSlice/policy/conntrack | Pod client tests, kube-proxy/eBPF health |
| Một Node/zone lỗi, Node khác được | Node-local dataplane, NodePort, firewall, route | Client/target theo Node, CNI/Node Events |
| LB được tạo nhưng không có traffic | Source ranges, firewall, DNS/route sai hoặc listener chưa mở | Cloud LB access logs, firewall flow logs |
| IP đổi sau recreate Service | Chưa reserve static IP, controller reprovision | LB lifecycle, provider resource ID, DNS record |
| LB vẫn bị tính phí sau khi xóa Service | Cloud resource chưa cleanup, finalizer/manual resource | Provider inventory/billing, Service finalizers, audit |
| `loadBalancerClass` được đặt nhưng không có controller nhận | Class sai/mismatch | Service spec, installed controller class config |
| `allocateLoadBalancerNodePorts: false` và LB không vào Pod | Controller cần NodePort hoặc không có direct backend path | Provider target type, CNI/Pod routability, Events |
| HTTP/2/gRPC chỉ vào một backend | Long-lived connection, affinity, proxy policy | Active connections, LB L4 vs L7 architecture |
| LoadBalancer có IPv4 nhưng client IPv6 lỗi | Controller/Service/family/DNS AAAA chưa hỗ trợ | `ipFamilies`, LB ingress, DNS, IPv6 route |
| Gọi từ ngoài hoạt động nhưng client trong cluster lỗi | Hai đường khác nhau, internal ClusterIP/NetworkPolicy | Test DNS/VIP từ Pod và external path |

### 13.9. Không thực hiện những thao tác rủi ro để “sửa nhanh”

Tránh:

- Xóa/tạo lại LoadBalancer Service liên tục với hy vọng controller “cấp lại IP may mắn”.
- Tắt kube-proxy hoặc xóa toàn bộ rules iptables/nftables/conntrack khi chưa chứng minh lỗi.
- Tự mở NodePort/firewall ra Internet để bỏ qua một LB chưa hoạt động.
- Xóa `externalTrafficPolicy: Local` mà chưa hiểu yêu cầu preserve source IP.
- Sửa `loadBalancerClass`/annotations sang giá trị của một cloud khác không được hỗ trợ.
- Gắn địa chỉ public cho LB nội bộ khi chưa có phê duyệt bảo mật.
- Force-delete finalizer/service khi cloud controller đang cleanup mà chưa hiểu tài nguyên phụ thuộc.
- Dùng quyền admin hoặc token cloud cá nhân để thay IAM của controller không qua quy trình.

Những hành động này có thể **làm gián đoạn nhiều dịch vụ hoặc tạo lỗ hổng mạng**. Khi Service Internal vẫn dùng được nhưng LB pending, chuyển đúng vấn đề tới đội quản lý LB integration thường an toàn hơn.

## 14. Runbook triển khai LoadBalancer Service trong production

### 14.1. Bước 0 — Chọn mô hình công bố dịch vụ

Trước khi apply Service type LoadBalancer, nhóm cần biết:

1. Đây là API HTTP/HTTPS, TCP stream, UDP, gRPC hay workload khác?
2. Có cần một LB riêng cho từng Service hay một Ingress/Gateway dùng chung?
3. Endpoint chỉ phục vụ nội bộ doanh nghiệp hay Internet?
4. Có cần WAF, mTLS, JWT/auth, path routing, canary, rate limit ở L7?
5. Source IP có được bảo toàn tới Pod theo yêu cầu logging/quy định không?
6. Có yêu cầu IP cố định, private link, multi-zone hoặc dual-stack không?
7. Controller LB nào đã được tổ chức quản trị và chi trả?

Ví dụ: nếu có 50 HTTP microservice chung một domain, tạo **50 external L4 LB** có thể tăng chi phí và số public entrypoints; một Ingress/Gateway dùng chung (có LB frontend phù hợp) đôi khi tốt hơn. Nhưng các giao thức TCP/UDP hay isolation yêu cầu LB riêng có thể dẫn tới quyết định khác.

### 14.2. Bước 1 — Kiểm tra nền tảng

| Điều kiện | Bằng chứng |
|---|---|
| Có LB controller/CCM cho Service này | Tài liệu nền tảng, trạng thái controller, class được hỗ trợ |
| Controller có IAM/quyền phù hợp | Audit/quyền cloud API, không có AccessDenied |
| Subnet/address pool đúng | Network topology và IP pool còn capacity |
| Public/private route đúng | Bản thiết kế VPC/VNet/VLAN/BGP, client reachability |
| Firewall/security group và source CIDR | Rule được phê duyệt, thử nguồn hợp lệ/bị chặn |
| NodePort vs direct-to-Pod đã được chọn | LB target type, CNI, Pod routing, `allocateLoadBalancerNodePorts` |
| IP reservation/DNS được chuẩn bị | Địa chỉ cố định nếu cần, DNS zone/TTL |
| Observability và cleanup owner | Metric, log, cost tagging, lifecycle/finalizer |

Nếu điều kiện nền tảng còn thiếu, **dừng trước khi apply production**, không thử các annotation ngẫu nhiên tới khi controller “chịu hoạt động”.

### 14.3. Bước 2 — Kiểm tra workload nội bộ

Trước khi thêm public entrypoint:

- Deployment/StatefulSet có đủ replica Ready và tài nguyên?
- Backend process listen trên `targetPort` và đúng protocol?
- Readiness có ý nghĩa với nghiệp vụ?
- EndpointSlice khớp với selector và chứa backend Ready?
- Client trong cluster gọi Service ClusterIP thành công?
- NetworkPolicy, Pod routing, storage dependencies và Node placement có ổn định?
- App có xử lý SIGTERM, connection draining, retry/idempotency không?

Nếu backend chưa ổn định, tạo LB public sẽ chỉ **công khai một ứng dụng chưa sẵn sàng**.

### 14.4. Bước 3 — Review manifest và quyền

Ví dụ kiểm tra **đọc trước khi sửa**:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment <BACKEND_DEPLOYMENT> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME>
```

Nếu chưa tồn tại Service, lệnh get có thể trả NotFound; đây là thông tin preflight, không phải lý do bỏ qua review.

Với manifest đã được duyệt:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-loadbalancer.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-loadbalancer.yaml
```

Khi làm việc với các Service thật, YAML/annotations có thể chứa thông tin nội bộ hoặc sai lầm chứa Secret; không gửi nguyên output lên ticket công khai mà chưa kiểm tra. Dry-run **không provision** LB.

### 14.5. Bước 4 — Apply có kiểm soát

Sau phê duyệt thay đổi, áp dụng đúng namespace/context:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply -f approved-loadbalancer.yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get svc <SERVICE_NAME> -w
```

Dừng watch bằng `Ctrl+C`. Một Service có thể mất thời gian provision do provider; **không đặt deadline ngắn tùy tiện rồi xóa/tạo lại liên tục**. Khi `<pending>` kéo dài vượt SLO provisioning của tổ chức, xem controller/Events/cloud API chứ không chỉ chờ.

### 14.6. Bước 5 — Kiểm thử đường ngoài trước DNS cutover

Khi ingress sẵn sàng:

1. Kiểm tra IP/hostname đúng loại public/private đã duyệt.
2. Kiểm tra LB listener và target group healthy.
3. Dùng client ở **mạng được phép** thử TCP/TLS/HTTP với Host/SNI đúng.
4. Kiểm tra client từ nguồn **không được phép** thực sự bị chặn theo policy.
5. So sánh response của endpoint với backend app, không chỉ TCP SYN thành công.
6. Thử failover khi một backend được drain **chỉ trong staging/canary được phê duyệt**.
7. Theo dõi latency/error rate/traffic distribution, source IP và resource consumption.

Đừng đổi DNS public trước khi ingress có thể phục vụ theo SLO, trừ khi kế hoạch đã có phương án brownout/rollback được duyệt.

### 14.7. Bước 6 — DNS và TLS

Nếu public DNS được quản lý bởi ExternalDNS/IaC:

- Đảm bảo record trỏ đúng ingress được cấp.
- Xem TTL, ownership của record, static IP/hostname lifecycle.
- Phân biệt public DNS zone với private split-horizon DNS.
- Xác minh certificate SAN/chain và TLS termination đúng vị trí.
- Theo dõi hết hạn certificate và rotation.
- Kiểm tra Host header/SNI từ client thực và backend protocol của LB.

Nếu DNS record đang được dịch chuyển từ LB cũ sang LB mới, giữ LB cũ hoạt động đủ lâu trong cửa sổ TTL/cache và connection draining theo thiết kế. Không xóa resource cũ tức thì khi vừa apply DNS record mới.

### 14.8. Bước 7 — Quan sát và quản trị chi phí

Một LB có thể phát sinh chi phí theo giờ, lượng dữ liệu hoặc cấu hình provider, ngoài chi phí Node/Pod.

Các chỉ số nên theo dõi:

- LB provision/deprovision failures, thời gian Pending.
- Ingress IP/hostname, controller reconcile errors và quota use.
- Frontend new/active connections, traffic bytes/packets, reset, drop.
- LB healthy/unhealthy target counts, health check failures.
- HTTP status code (nếu LB hoạt động L7) hoặc application error rate nếu L4.
- Backend latency, Pod readiness/rollout, Node pressure.
- Firewall denied traffic, WAF/DDoS alerts nếu có.
- Chi phí LB, số VIP/NodePort/listener/target và địa chỉ IP không còn owner.

Chọn metric **thật sự do provider/dataplane cung cấp**; Kubernetes không có sẵn cùng tên metric LB cho mọi nhà cung cấp.

### 14.9. Bước 8 — Rollback và cleanup

Nếu LB vừa provision nhưng traffic lỗi, có thể:

- Dừng chuyển DNS/canary hoặc khôi phục DNS theo phương án.
- Sửa listener, target, security group hoặc backend nếu đã xác định nguyên nhân.
- Khôi phục Service manifest revision tương thích.
- Giữ LB cũ trong cửa sổ drain và DNS TTL.
- Kiểm tra IP reservation và tài nguyên provider được cleanup đúng.

**Rollback Service YAML không luôn rollback toàn bộ LB/firewall/DNS**. Cần IaC/runbook của hạ tầng và người chịu trách nhiệm chi phí, IP, domain, TLS.

Không xóa Service LoadBalancer đang là điểm vào production chỉ để buộc controller tạo lại, trừ khi đã tính downtime/đổi IP và có phương án phục hồi được duyệt.

## 15. Tình huống tổng hợp trong vận hành

### 15.1. Tình huống A — Kind có LoadBalancer Service nhưng Pending

Một nhóm dùng kind:

```text
kubectl get svc
demo-loadbalancer  LoadBalancer  10.96.12.30  <pending>  80:31080/TCP

Deployment: 2/2 Ready
EndpointSlice: hai Pod Ready
Client trong cluster: wget http://demo-loadbalancer/ -> thành công
```

**Giải thích:** API server đã tạo Service, Service dataplane nội bộ chuyển tiếp được tới Pod, nhưng không có bằng chứng LB controller đã cấp ingress bên ngoài. Trong kind không cài provider, `<pending>` có thể là kết quả bình thường.

**Không nên:** restart CoreDNS, xóa kube-proxy, xóa Pod hàng loạt, hoặc mở NodePort ra Internet để “thay thế” LB mà không đánh giá security.

**Hướng phù hợp:** nếu chỉ học Service thì dừng ở kết quả này; nếu thật sự cần external LB trong lab, lên kế hoạch cài provider/controller được phê duyệt trên cluster riêng, xác minh IP pool và route.

### 15.2. Tình huống B — Cloud controller bị IAM AccessDenied

Service hợp lệ:

```yaml
spec:
  type: LoadBalancer
  ports:
    - port: 443
      targetPort: 8443
```

Nhưng `EXTERNAL-IP <pending>` và controller log báo không được tạo target group/listener.

Điểm cần kiểm tra:

- Tài khoản identity của controller, không phải identity ứng dụng.
- Quyền API cloud chính xác, resource scope/condition.
- Quota LB, listener, subnet, security group, IAM policy hoặc organization policy.
- Controller có watch đúng class/namespace và quyền Kubernetes API cần thiết không.

**Sai lầm:** gán quyền cluster-admin cho người triển khai ứng dụng. Quyền Kubernetes admin không tự cấp quyền cloud API cho controller; và tăng quyền bừa bãi có thể vi phạm least privilege.

### 15.3. Tình huống C — Địa chỉ LB có nhưng chỉ truy cập từ VPN

Service đã có ingress IP, nhưng laptop ngoài công ty không mở được. Một client trong VPC hoặc qua VPN gọi thành công.

Khả năng cao:

- LB là **internal/private** theo annotation/class/provider scheme.
- Địa chỉ không có Internet route.
- Firewall cho phép chỉ nguồn nội bộ.

Không nên sửa kube-proxy khi đường nội bộ hoạt động. Nếu endpoint cần public, phải thay **thiết kế exposure và policy**, không đơn giản “thêm public DNS record trỏ vào private IP”.

### 15.4. Tình huống D — externalTrafficPolicy Local, chỉ một số Node có backend

Một LoadBalancer target ba Node A/B/C. Service dùng:

```yaml
spec:
  externalTrafficPolicy: Local
```

Deployment chỉ có Pod trên A và B. LB vẫn coi C healthy vì health check bị cấu hình sai và gửi request tới C.

Kết quả: một phần traffic thất bại dù hai Pod Ready.

**Khắc phục theo nguyên nhân:** kiểm tra healthCheckNodePort/target health, cách LB đánh giá local backend, Pod placement và SLO. Có thể cần sửa health check, tăng/điều chỉnh replicas hoặc cân nhắc `Cluster` nếu hợp yêu cầu source IP. Không mặc định local backend sẽ tự được tạo trên C.

### 15.5. Tình huống E — Source IP dùng cho audit không còn đúng

Một API ghi nhận IP nguồn từ socket backend, nhưng sau khi chuyển qua LB nó thấy IP của proxy thay vì IP client.

Phải kiểm tra:

1. LB hoạt động ở L4 passthrough hay L7 termination/proxy?
2. LB có SNAT không?
3. NodePort/Service forwarding có masquerade không?
4. Có dùng `externalTrafficPolicy: Local` được không, và có đáp ứng health/placement?
5. Nếu dùng `X-Forwarded-For` hoặc PROXY protocol, **proxy đáng tin cậy** và backend parser có đúng không?

**Không tin header X-Forwarded-For từ client trực tiếp** để đưa vào audit/rate-limit nếu đường truy cập cho phép client tự điền header đó.

### 15.6. Tình huống F — Từ LoadBalancer vào app HTTP 503, ClusterIP cũng 503

LB target healthy và public DNS đúng, nhưng ứng dụng trả 503. Thử ClusterIP từ Pod client cũng trả 503.

Gợi ý **lỗi đã nằm ở ứng dụng hoặc dependency**, không nhất thiết LB. Kiểm tra:

- EndpointSlice conditions và Pod readiness.
- App logs, database/queue/cache health.
- Timeout/circuit breaker và resource pressure.
- Target port/TLS mode.

Đừng thay LoadBalancer class khi mọi đường tới app đều trả lỗi nghiệp vụ giống nhau.

### 15.7. Tình huống G — 443/TCP đến LB nhưng TLS SNI lỗi

Frontend LB đã nhận TCP ở port 443, nhưng client HTTPS báo certificate name mismatch.

Cần biết TLS terminate ở đâu. Nếu ở LB, kiểm tra certificate được gắn listener và tên miền/SAN; nếu passthrough, kiểm tra cert/key ở backend Pod/Gateway. Nếu external DNS trỏ qua LB khác, kiểm tra DNS cache/host/SNI.

**TCP connect thành công không chứng minh HTTPS request hợp lệ.**

### 15.8. Tình huống H — Không có public IP vì sai loadBalancerClass

Cluster có LB controller mặc định, nhưng Service mới đặt:

```yaml
spec:
  type: LoadBalancer
  loadBalancerClass: example.com/lb-that-does-not-exist
```

Controller mặc định không nhận Service có class này, và không có controller nào khác. Service có thể Pending dù hàng trăm Service khác được cấp IP bình thường.

**Hướng điều tra:** hỏi đội nền tảng class nào được hỗ trợ, đối chiếu cấu hình controller và lifecycle của class. Không liên tục patch class trên Service đang được dùng vì field có các ràng buộc cập nhật.

### 15.9. Tình huống I — allocateLoadBalancerNodePorts false với backend kiểu Node

Một nhóm đặt `allocateLoadBalancerNodePorts: false` để “tiết kiệm port”, nhưng LB controller của họ yêu cầu target NodeIP:nodePort.

Kết quả có thể là provisioning/traffic error do thiếu NodePort phù hợp, dù Service YAML hợp lệ.

**Kết luận:** Cờ này chỉ phù hợp khi controller **thực sự hỗ trợ kiến trúc không cần NodePort**. Đừng sao chép cấu hình của cloud provider direct-to-Pod sang kiến trúc Node target nếu chưa đổi backend mode và routing.

### 15.10. Tình huống J — IP đổi sau khi GitOps thay Service

Một chart/manifest mới khiến Service LB bị xóa và tạo lại. Địa chỉ ingress mới khác cũ, DNS chưa kịp cập nhật và đối tác đang allowlist IP cũ.

Cần:

- Xem quá trình thay đổi có thực sự phải recreate Service không.
- Có static IP/address reservation hay không.
- Bảo đảm DNS/public IP lifecycle, TTL và cơ chế cutover.
- Tài liệu hóa IP allowlist phụ thuộc.
- Nếu thay IP là không thể tránh, tạo kế hoạch thông báo/overlap/failback trước.

**Không coi IP của LB là vĩnh viễn chỉ vì Service name không đổi.**

### 15.11. Tình huống K — Service LoadBalancer bị xóa nhưng cloud LB vẫn còn

Service biến mất khỏi API, nhưng cloud console vẫn hiển thị LB bị tính phí.

Khả năng:

- Controller cleanup lỗi hoặc thiếu IAM.
- Finalizer bị can thiệp hoặc resource được tạo thủ công ngoài controller.
- External DNS/Static IP/target group có owner riêng.
- Controller reconciliation và xóa cloud resources cần thời gian.

Kiểm tra audit, resource tags/owner references ở provider, controller logs và billing. Không xóa ngẫu nhiên LB chỉ vì tên gần giống Service nếu nó có thể đang phục vụ workload khác.

### 15.12. Tình huống L — Dual-stack khác kỳ vọng

Service có `ipFamilyPolicy: PreferDualStack` trong cluster dual-stack nhưng external LB chỉ cung cấp IPv4. IPv6 client không truy cập được qua hostname có DNS AAAA cũ.

Phải đối chiếu:

- Service IP families và ingress addresses đã thực sự được cấp.
- LB controller có hỗ trợ public IPv6 không.
- DNS A/AAAA hiện đang trỏ tới đâu.
- Firewall, LB listener và IPv6 route.
- Backend network/EndpointSlice addressType tương ứng.

Không suy rằng cấu hình dual-stack của Service **buộc mọi provider tạo cả public IPv4 lẫn public IPv6**.

## 16. Những sai lầm phổ biến cần tránh

**Sai:** “`type: LoadBalancer` tự sinh public IP trên mọi Kubernetes cluster.”  
**Đúng:** cần LB integration/controller và mạng tương ứng; local kind có thể Pending.

**Sai:** “Có `EXTERNAL-IP` thì ai trên Internet cũng truy cập được.”  
**Đúng:** LB có thể internal, bị firewall chặn hoặc địa chỉ không có route từ client.

**Sai:** “LoadBalancer và kube-proxy là một thành phần.”  
**Đúng:** controller LB provision ingress hạ tầng; kube-proxy/replacement xử lý Service forwarding trong topology cần.

**Sai:** “Không có kube-proxy DaemonSet nghĩa là LoadBalancer không thể chạy.”  
**Đúng:** có thể có eBPF replacement hoặc direct-to-Pod dataplane; phải biết kiến trúc thực.

**Sai:** “Service có ClusterIP và NodePort thì chắc chắn LB đã được tạo.”  
**Đúng:** NodePort/ClusterIP có thể có khi `status.loadBalancer.ingress` còn rỗng.

**Sai:** “Thấy IP trong `status.loadBalancer.ingress` là ứng dụng đã Ready.”  
**Đúng:** phải kiểm tra EndpointSlice, Pod readiness, target health và request thật.

**Sai:** “Cần LB thì mọi Service phải dùng NodePort.”  
**Đúng:** nhiều kiến trúc dùng NodePort, một số provider hỗ trợ direct-to-Pod hoặc dạng tương đương.

**Sai:** “`allocateLoadBalancerNodePorts: false` sẽ tự kích hoạt direct-to-Pod.”  
**Đúng:** đó chỉ là lựa chọn cấp NodePort; implementation LB vẫn phải hỗ trợ đường direct.

**Sai:** “`loadBalancerClass` bất kỳ đều được cluster xử lý.”  
**Đúng:** cần controller đã đăng ký/quản lý class đó; class sai có thể Pending.

**Sai:** “Đặt `loadBalancerIP` là cách chuẩn dùng mọi cloud để giữ static IP.”  
**Đúng:** trường này đã deprecated và không được triển khai thống nhất; dùng cơ chế IP reservation của provider phù hợp.

**Sai:** “`externalTrafficPolicy: Local` làm Kubernetes tự tạo Pod trên Node nào nhận traffic.”  
**Đúng:** chỉ điều chỉnh lựa chọn endpoint; scheduling vẫn độc lập.

**Sai:** “externalTrafficPolicy Local luôn bảo toàn IP client ngay cả sau L7 proxy.”  
**Đúng:** nếu LB phía trước đã SNAT/proxy, backend vẫn có thể thấy IP của LB.

**Sai:** “LB health check OK đồng nghĩa mọi request nghiệp vụ OK.”  
**Đúng:** health check có thể chỉ kiểm tra Node/port/đường dẫn đơn giản; app vẫn có thể lỗi.

**Sai:** “Public DNS tự xuất hiện khi Service được cấp EXTERNAL-IP.”  
**Đúng:** thường cần DNS controller/IaC hoặc thao tác quản trị DNS riêng.

**Sai:** “Port-forward thành công chứng minh LB public và Service VIP hoạt động.”  
**Đúng:** port-forward đi qua đường khác, có thể bypass LB và Service dataplane.

**Sai:** “LoadBalancer Service tự terminate HTTPS và đọc Host/path như Ingress.”  
**Đúng:** TLS/L7 tùy LB controller/provider; Service type chỉ không đủ để khẳng định điều đó.

**Sai:** “Nếu LoadBalancer Pending, restart tất cả Node là bước đầu tiên.”  
**Đúng:** bắt đầu từ controller/class/IAM/network/quota trước khi động vào dataplane.

**Sai:** “Xóa Service là chắc chắn mọi cloud resource, IP và DNS bị dọn tức thì.”  
**Đúng:** cleanup có thể bất đồng bộ hoặc lỗi và DNS/IP resource có thể có owner khác.

**Sai:** “NetworkPolicy tự thay firewall LB.”  
**Đúng:** chúng là các lớp có ranh giới khác nhau; cần kiểm tra cả đường mạng và ứng dụng.

## 17. Câu hỏi và bài tập thực hành

### 17.1. Câu hỏi nền tảng

1. Vì sao một Service `ClusterIP` thường không trực tiếp truy cập được từ Internet?
2. `type: LoadBalancer` yêu cầu controller nào hoặc loại tích hợp nào để có ingress address?
3. Service object và tài nguyên LB của cloud provider là hai đối tượng khác nhau như thế nào?
4. `status.loadBalancer.ingress` cho biết gì? Vì sao thông thường không tự sửa phần status khi apply?
5. `EXTERNAL-IP <pending>` có luôn là lỗi của kube-proxy không?
6. ClusterIP, NodePort, Pod IP và LoadBalancer ingress IP khác nhau ở vị trí nào?
7. Vì sao có một NodePort không có nghĩa đã có external load balancer?
8. Khi nào LoadBalancer có thể không cần NodePort?
9. `loadBalancerClass` dùng để làm gì? Điều gì xảy ra nếu class không có controller xử lý?
10. Tại sao `spec.loadBalancerIP` không nên được coi là giải pháp static IP portable?
11. DNS công khai trỏ tới LB có được CoreDNS tự tạo không?
12. LoadBalancer có phải luôn là Internet-facing LB không?
13. L4 LoadBalancer và HTTP Ingress/Gateway khác nhau như thế nào?
14. Nếu ứng dụng dùng TLS, ai có thể terminate TLS trong những kiến trúc khác nhau?
15. Vì sao một LB được cấp IP vẫn có thể có 0 backend Ready?
16. Vì sao external LB health check thành công vẫn chưa chứng minh nghiệp vụ thành công?
17. `externalTrafficPolicy: Local` có tự schedule Pod vào mọi Node không?
18. Tại sao một client dùng gRPC channel duy nhất có thể dồn traffic vào một backend?
19. Những lớp nào có thể SNAT làm backend không thấy IP client gốc?
20. Vì sao xóa một Service có thể vẫn còn tài nguyên IP/DNS hoặc cloud billing?

### 17.2. Bài tập vẽ đường traffic

Giả sử:

```text
Client Internet: 198.51.100.10
LoadBalancer:    203.0.113.25:80
Node A:          10.0.1.5:31234
Node B:          10.0.1.6:31234
Pod X:           10.244.1.11:8080
Pod Y:           10.244.2.22:8080
Service:         catalog-public, port 80, targetPort 8080
```

Địa chỉ chỉ dùng cho ví dụ. Vẽ hai sơ đồ:

**Sơ đồ A:** LB chọn Node A, Service dataplane ở Node A chọn Pod Y (trên Node khác), khi `externalTrafficPolicy: Cluster` và các điều kiện khác cho phép.

**Sơ đồ B:** LB chọn Node B, nhưng Node B không có Pod local, còn Service sử dụng `externalTrafficPolicy: Local`.

Hãy giải thích trường hợp nào có thể thất bại, backend có thể thấy IP nguồn nào, và health check LB cần đánh giá gì.

### 17.3. Bài tập suy luận Pending

Cho kết quả:

```text
Deployment/backend  Ready: 3/3
EndpointSlice/backend  Ready endpoints: 3
Service type: LoadBalancer
Service ClusterIP: 10.96.40.50
Service EXTERNAL-IP: <pending>
Pod client GET http://backend/ -> HTTP 200
```

Trả lời:

- Có thể kết luận ứng dụng backend chết không?
- Có thể kết luận Kubernetes Service VIP nội bộ hỏng không?
- Những điều kiện bên ngoài nào còn thiếu?
- Cần xem controller, class, IAM, subnet, quota và Events thế nào?
- Có nên tạo một Pod mới hoặc restart Deployment để “làm xuất hiện EXTERNAL-IP” không?

**Đáp án định hướng:** Backend và Service nội bộ đang phục vụ; chưa có bằng chứng LB provider đã provision được. Điều tra LB integration/provisioning.

### 17.4. Bài tập phân biệt NodePort và ClusterIP

Service có:

```yaml
spec:
  type: LoadBalancer
  clusterIP: 10.96.40.50
  ports:
    - port: 80
      targetPort: 8080
      nodePort: 31234
```

Trả lời:

1. Client trong cluster dùng địa chỉ nào/cổng nào?
2. External LB kiểu Node target thường gọi địa chỉ/cổng nào?
3. Backend Pod lắng nghe cổng nào?
4. Nếu Node IP chỉ là IP private trong Docker network, laptop khác có chắc vào được NodePort không?
5. Nếu controller hỗ trợ direct-to-Pod, NodePort có nhất thiết nằm trong data path không?

### 17.5. Bài tập về loadBalancerClass

Một cluster có hai loại LB:

```text
example.com/private
example.com/public
```

Đây là **tên giả** để luyện logic. Hãy thiết kế tiêu chí chọn class và trả lời:

- Nếu Service không khai báo class, controller nào có thể nhận?
- Nếu khai báo class chưa tồn tại, biểu hiện thường gặp là gì?
- Tại sao cần kiểm tra class có được hỗ trợ **trước khi tạo Service production**?
- Vì sao không nên patch qua lại class như cách debug tùy tiện?

### 17.6. Bài tập về allocateLoadBalancerNodePorts

Một Service hiện dùng NodePort target. Người vận hành đổi:

```yaml
spec:
  allocateLoadBalancerNodePorts: false
```

Hãy phân tích:

1. Có làm provider tự chuyển target mode sang Pod IP không?
2. NodePort đã cấp trước đó có luôn được giải phóng tự động không?
3. Những điều kiện CNI/LB controller nào cần để direct-to-Pod hoạt động?
4. Tại sao thay đổi này có thể gây mất traffic nếu provider còn cần NodePort?

### 17.7. Bài tập IP nguồn và traffic policy

Một ứng dụng phải ghi IP khách hàng để phát hiện gian lận. Sau khi sử dụng LoadBalancer Service, Pod chỉ nhìn thấy IP của Node.

Phân tích:

- Chính sách `externalTrafficPolicy` hiện là gì?
- LB có proxy/SNAT hay không?
- Có thể thử `Local` trong staging nhưng cần thay đổi gì về LB health check?
- Có cần dùng PROXY protocol hoặc header forwarded từ proxy đáng tin không?
- Tại sao không được tin `X-Forwarded-For` mà client tự gửi?

### 17.8. Bài tập DNS và TLS

Tên miền `api.shop.example` trỏ tới IP của LB mới. TCP port 443 mở nhưng client báo certificate mismatch.

Hãy phân biệt:

1. DNS đang trả địa chỉ nào?
2. LB terminate TLS hay passthrough?
3. Nếu terminate ở LB, certificate có SAN đúng hostname không?
4. Nếu passthrough, backend/Gateway có certificate và SNI đúng không?
5. Việc Service `port: 443` có tự cấp certificate không?

### 17.9. Bài tập Bare-metal

Một công ty có cluster bare-metal không tích hợp cloud. Họ muốn `type: LoadBalancer` cấp VIP nội bộ từ dải được mạng doanh nghiệp định tuyến.

Hãy lập danh sách yêu cầu:

- Ai quản lý pool địa chỉ và bảo đảm không trùng IP?
- L2 (ARP/NDP) hay BGP quảng bá VIP? Ai quản lý router?
- Có thể dùng MetalLB hay LB controller khác nào được duyệt?
- Nếu cần preserve source IP, topology/traffic policy ra sao?
- Khi Node/router failover, VIP có được công bố lại không?
- Làm sao quan sát cleanup và phát hiện IP orphan?

**Bài tập này không yêu cầu chạy lệnh cài MetalLB hoặc cấu hình BGP trực tiếp**; mục tiêu là thiết kế yêu cầu tích hợp đúng.

### 17.10. Bài tập source range

Một Service có:

```yaml
spec:
  type: LoadBalancer
  loadBalancerSourceRanges:
    - 198.51.100.0/24
```

Giải thích:

- Trường này hướng tới hạn chế traffic nguồn nào?
- Vì sao cần kiểm tra provider có enforce được không?
- NodePort, firewall, NetworkPolicy và ứng dụng còn cần biện pháp gì?
- Nếu LB là proxy/L7, backend có nhất thiết nhìn thấy đúng source IP gốc không?

### 17.11. Bài tập readiness và health check

Deployment có hai Pod; một Pod NotReady do database lỗi. LB health check tới Node vẫn OK.

- EndpointSlice có thể phản ánh condition nào?
- Tại sao LB target health và Pod readiness có thể khác nhau?
- Có trường hợp request mới còn tới backend cũ trong thời gian hội tụ không?
- Cần thiết kế graceful shutdown/retry và readiness thế nào?
- Tại sao dùng liveness quá nhạy có thể làm tình hình tệ hơn?

### 17.12. Bài tập chi phí và phạm vi công bố

Một nhóm đề xuất tạo 40 Service LoadBalancer public, mỗi Service cho một endpoint HTTP của cùng ứng dụng. Hãy so sánh:

- Một LB riêng cho mỗi Service.
- Một Ingress/Gateway controller với LB frontend dùng chung và định tuyến HTTP theo host/path.

Các tiêu chí: số public IP, isolation, WAF/auth/TLS, chi phí, team ownership, blast radius và quan sát. Không có đáp án duy nhất; giải pháp phải đáp ứng đúng **yêu cầu bảo mật và vận hành**, không chỉ ít object YAML hơn.

### 17.13. Bài tập lộ trình rollout

Bạn chuyển hệ thống public API từ LB v1 sang LB v2:

```text
LB v1: IP cũ đang nhận request
LB v2: IP mới, thử nghiệm thành công trong staging
DNS public: TTL 300 giây
Đối tác: có allowlist IP v1
```

Đề xuất từng bước:

1. Bảo đảm v2 có backend healthy và TLS đúng.
2. Cập nhật IP allowlist của đối tác trước cutover.
3. Điều chỉnh DNS/A/AAAA và quan sát cache/TTL.
4. Giữ v1 phục vụ trong thời gian transition và connection draining phù hợp.
5. Theo dõi lỗi/tỉ lệ traffic/health ở cả hai LB.
6. Chỉ xóa v1 sau khi chứng minh consumer đã chuyển.

Giải thích vì sao `kubectl delete svc v1` ngay sau DNS update có thể gây gián đoạn.

### 17.14. Bài tập từ lab kind

Sau khi thực hiện phần 12, ghi rõ:

1. Hai Service có IP ClusterIP giống hay khác nhau?
2. Service LoadBalancer có `nodePort` được cấp không?
3. Có `status.loadBalancer.ingress` hay đang Pending?
4. EndpointSlice của hai Service cùng trỏ tới những Pod backend nào?
5. Gọi DNS `demo-internal` và `demo-loadbalancer` từ Pod client cho kết quả gì?
6. Vì sao có thể gọi LoadBalancer Service **bên trong cluster** dù external ingress chưa có?
7. Vì sao port-forward tới Deployment không kiểm thử đường external LB?
8. Nếu một ngày cluster lab có controller và ingress IP, bạn sẽ kiểm tra route/firewall/TLS trước khi `curl` như thế nào?
9. Khi dọn dẹp, vì sao cần bảo đảm Service không đang dùng chung LB/IP của người khác?

### 17.15. Bài tập chọn nguyên nhân từ kết quả quan sát

Cho ba trường hợp:

| Trường hợp | DNS trong cluster | Gọi ClusterIP | External ingress | Gọi LB từ ngoài |
|---|---|---|---|---|
| A | OK | OK | Pending | Không có điểm vào |
| B | OK | OK | IP private | Từ Internet timeout, từ VPN OK |
| C | OK | Lỗi | IP public | HTTP timeout |

Hãy chỉ ra tầng ưu tiên điều tra:

- A: provisioning controller/class/IAM/network allocation.
- B: private scheme/routing/firewall/DNS exposure expectation.
- C: EndpointSlice/Service dataplane/NetworkPolicy/app và tiếp tục LB targets.

Giải thích vì sao **cùng triệu chứng “khách hàng không kết nối được” có thể là ba vấn đề hoàn toàn khác**.

### 17.16. Bài tập đánh giá bảo mật

Một Service LoadBalancer mới có:

```yaml
spec:
  type: LoadBalancer
  ports:
    - port: 80
      targetPort: 8080
```

Nhóm muốn công bố một API chứa dữ liệu khách hàng. Liệt kê tối thiểu 10 câu hỏi review: public/private exposure, TLS, authentication, firewall, source ranges, DDoS/WAF, NetworkPolicy, logging, PII, rate limiting, ownership, secret handling, audit, backup/rollout và cost.

**Không lấy sự tồn tại của Service API làm bằng chứng nó đã đủ an toàn để mở ra Internet.**

## 18. Tổng kết

**Service type LoadBalancer** là yêu cầu được thể hiện trong Kubernetes API để có một điểm vào mạng được cân bằng tải. Nó **không phải bộ cân bằng tải tự sinh ra từ YAML**. Để hiện thực hóa mong muốn này, cluster cần **cloud-controller-manager, load balancer controller hoặc giải pháp bare-metal/on-prem tương đương**, cùng quyền, subnet/address pool, route, firewall, health checks và dataplane phù hợp.

Ở kiến trúc phổ biến, client kết nối tới **IP/hostname của LB**, LB chuyển tới **NodePort** và kube-proxy/dataplane tiếp tục tới Pod backend. Ở kiến trúc khác, LB có thể chọn backend **Pod IP trực tiếp** hoặc dùng cơ chế dataplane riêng. **Không mặc định mọi LB bắt buộc dùng NodePort**, và không coi `allocateLoadBalancerNodePorts: false` là công cụ tự tạo direct-to-Pod routing.

Trong Kubernetes, `Service.spec` diễn tả mong muốn; `status.loadBalancer.ingress` phản ánh địa chỉ ingress được controller công bố. Khi thấy `EXTERNAL-IP <pending>`, trước tiên phải xem **LB controller, class, IAM/quota, address pool và mạng**. Service ClusterIP/EndpointSlice có thể vẫn hoạt động bình thường dù hạ tầng ngoài chưa provision xong.

Các trường `externalTrafficPolicy`, `healthCheckNodePort`, `loadBalancerClass`, `loadBalancerSourceRanges`, IP families và provider-specific annotations có ảnh hưởng thực tế tới lựa chọn backend, source IP, health check và exposure. DNS công khai, TLS termination, Ingress/Gateway, firewall, NetworkPolicy và ứng dụng readiness **là những trách nhiệm cần phối hợp**, không được tự động bảo đảm chỉ vì Service có IP.

Để triển khai và khắc phục sự cố an toàn, hãy kiểm tra theo thứ tự **API/selector → EndpointSlice/readiness → ClusterIP/dataplane → LB provisioning/target health → route/firewall/DNS/TLS → request thực tế**. Có runbook về phân quyền, chi phí, IP/DNS lifecycle, canary, rollback và cleanup. Khi hiểu đúng ranh giới giữa Kubernetes Service và bộ cân bằng tải bên ngoài, bạn có thể công bố dịch vụ, giám sát và xử lý sự cố theo **nguyên tắc trạng thái mong muốn**, có bằng chứng, ít gián đoạn và kiểm soát rủi ro.
