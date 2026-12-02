# Tổng quan IPv4, IPv6, dual-stack và điều kiện hỗ trợ của hạ tầng

Một cluster Kubernetes có thể dùng địa chỉ **IPv4**, **IPv6** hoặc **dual-stack** (cả hai họ địa chỉ). Nhưng “cluster hỗ trợ dual-stack” không chỉ có nghĩa API server chấp nhận hai dải CIDR. Để Pod thực sự giao tiếp bằng hai họ địa chỉ, nhiều lớp phải khớp nhau: dải IP của Pod và Service, CNI/IPAM và tuyến mạng, node/kernel, dataplane cho Service, DNS, NetworkPolicy, ingress/load balancer và hệ thống quan sát. **Một lớp hoạt động bằng IPv6 không chứng minh toàn bộ đường truyền end-to-end đã hỗ trợ IPv6.**

Trong chương **Mạng trong cụm** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài này liên kết Pod, Deployment, Service với networking, scheduling, RBAC, autoscaling, storage và vận hành an toàn theo trạng thái mong muốn. Bạn sẽ học cách đọc cấu hình mạng, hiểu giới hạn của mỗi họ IP, kiểm tra khả năng hỗ trợ thực tế và khắc phục sự cố mà không thay đổi mạng của cluster một cách tùy tiện.

Sau bài học, bạn có thể:

- Phân biệt **IPv4**, **IPv6**, **single-stack** và **dual-stack** trong mạng Kubernetes.
- Giải thích địa chỉ **Pod IP**, **Service ClusterIP**, **Node IP** và **địa chỉ ngoài cluster** là những lớp khác nhau.
- Đọc đúng `spec.ipFamilyPolicy`, `spec.ipFamilies`, `spec.clusterIPs` của Service và `status.podIPs` của Pod.
- Phân tích vai trò của CNI/IPAM, kube-proxy hoặc dataplane thay thế, CoreDNS, EndpointSlice, NetworkPolicy và load balancer.
- Nhận biết điều kiện hỗ trợ của node, đường định tuyến, MTU, ICMPv6, firewall, DNS và ingress/egress.
- Thực hành tạo Service `PreferDualStack` trong namespace lab, đọc hai họ IP nếu cluster có hỗ trợ, và phân biệt **cấu hình khai báo** với **kết nối đã hoạt động**.
- Xây checklist nâng cấp từ IPv4 sang dual-stack, kiểm tra bằng chứng và xử lý các lỗi thường gặp.

## 1. IPv4, IPv6 và dual-stack ở mức nền tảng

### 1.1. IPv4

IPv4 sử dụng địa chỉ dài **32 bit**, thường viết bằng bốn số thập phân tách dấu chấm, ví dụ `192.0.2.10`. Trong cluster, những dải riêng như `10.0.0.0/8`, `172.16.0.0/12` hoặc `192.168.0.0/16` thường được dùng cho Pod/node tùy thiết kế mạng.

Ví dụ một địa chỉ và mạng:

```text
Địa chỉ IPv4:     10.244.1.12
Mạng IPv4 CIDR:   10.244.0.0/16
Service VIP:      10.96.12.30
```

Đây là **giá trị minh họa**, không phải địa chỉ của cluster thực. CIDR `/16` mô tả số bit tiền tố mạng, không phải một lệnh Kubernetes hay giới hạn số Pod mà scheduler tự áp đặt.

### 1.2. IPv6

IPv6 sử dụng địa chỉ dài **128 bit**, thường biểu diễn bằng các nhóm hexadecimal có dấu hai chấm, ví dụ `2001:db8::25`. Ký hiệu `::` được dùng để rút gọn một dãy nhóm bằng 0 theo quy tắc IPv6.

```text
IPv6 dùng cho tài liệu: 2001:db8::25
Ví dụ ULA:          fd00:10:244:1::25
IPv6 loopback:      ::1
IPv6 link-local:    fe80::/10
```

Dải `2001:db8::/32` được dành cho **tài liệu và ví dụ**, không dùng làm định tuyến Internet thực. Dải ULA `fc00::/7` (trên thực tế thường gặp prefix `fd...`) phục vụ địa chỉ nội bộ theo kế hoạch tổ chức; **ULA không tự tạo kết nối Internet IPv6**. Link-local chỉ có phạm vi liên kết và thường cần thông tin interface khi sử dụng.

IPv6 không chỉ là “IPv4 nhưng có nhiều địa chỉ hơn”. Nó kéo theo các điểm vận hành như Neighbor Discovery, ICMPv6, Path MTU Discovery, định tuyến IPv6 của hạ tầng, và cách ứng dụng chọn địa chỉ từ DNS.

### 1.3. Single-stack và dual-stack

| Mô hình | Pod IP thông thường | Service IP thông thường | Phụ thuộc hạ tầng |
| --- | --- | --- | --- |
| **IPv4-only** | Một địa chỉ IPv4 | Một ClusterIP IPv4 | CNI, route, DNS A và dataplane IPv4 |
| **IPv6-only** | Một địa chỉ IPv6 | Một ClusterIP IPv6 | CNI, route, DNS AAAA và dataplane IPv6 |
| **Dual-stack** | Có thể có cả IPv4 và IPv6 | Service có thể được cấp một hoặc hai ClusterIP tùy policy | Cả hai họ IP ở những lớp cần thiết |

**Dual-stack không nhất thiết có nghĩa mọi Service đều phải có hai ClusterIP.** Trong cluster hỗ trợ hai họ IP, một Service vẫn có thể chủ động là `SingleStack`; cũng có những workload/hạ tầng chỉ hỗ trợ một họ tại một lớp cụ thể.

### 1.4. IPv6 trong URL và log

Với địa chỉ IPv6 literal trong URL HTTP, đặt địa chỉ trong **dấu ngoặc vuông** để không nhầm dấu hai chấm của địa chỉ với cổng:

```text
IPv4 URL:   http://192.0.2.10:8080/
IPv6 URL:   http://[2001:db8::25]:8080/
```

Hai địa chỉ đều là **ví dụ tài liệu**, không dùng để thử Internet. Ứng dụng, proxy, logging, firewall rule và metric label phải parse địa chỉ đúng dạng; không tách IP/port bằng cách đơn giản lấy đoạn trước/sau dấu hai chấm đầu tiên.

## 2. Mô hình mạng Kubernetes: phân biệt bốn lớp địa chỉ

Trong Kubernetes, các địa chỉ có mục đích khác nhau:

1. **Node IP**: địa chỉ máy chạy kubelet; có thể có một hoặc nhiều địa chỉ ở một/hai họ IP.
2. **Pod IP**: địa chỉ mà CNI cung cấp cho network namespace của Pod; các container trong cùng Pod thường chia sẻ networking.
3. **Service ClusterIP**: IP ảo ổn định của Service, được dataplane chuyển đến endpoint Pod phù hợp.
4. **Địa chỉ truy cập ngoài**: IP/DNS của LoadBalancer, Ingress, Gateway hoặc reverse proxy nằm trước cluster.

```mermaid
flowchart LR
    Client["Client IPv4 / IPv6"] --> EDGE["Ingress / Gateway / LoadBalancer"]
    EDGE --> SVC["Service ClusterIP (1 hoặc 2 họ IP)"]
    DNS["CoreDNS: A và/hoặc AAAA"] -. "Tên Service" .-> SVC
    SVC --> EP["EndpointSlice IPv4 / IPv6"]
    EP --> PA["Pod A: Pod IP(s)"]
    EP --> PB["Pod B: Pod IP(s)"]
    NODE["Node + CNI/IPAM + dataplane"] -. "Vận chuyển gói tin" .-> PA
    NODE -. "Vận chuyển gói tin" .-> PB
```

Sơ đồ là cấu trúc **logic**. Địa chỉ Service không phải một NIC vật lý mặc định gắn vào Pod; việc chuyển tiếp có thể do kube-proxy hoặc dataplane tương thích như eBPF/mesh thực hiện theo cấu hình nền tảng.

### 2.1. Pod IP và `status.podIPs`

Pod có các trường status liên quan:

| Trường | Ý nghĩa |
| --- | --- |
| `status.podIP` | Địa chỉ Pod **chính** được công bố, thường là địa chỉ đầu tiên |
| `status.podIPs[]` | Danh sách IP được cấp cho Pod theo các họ được hỗ trợ |
| `spec.nodeName` | Node mà Pod được scheduler gán |
| `status.hostIP` / `hostIPs[]` nếu được cluster hỗ trợ | Địa chỉ node được công bố trong Pod status |

Trong môi trường dual-stack được cấu hình phù hợp, `status.podIPs` có thể chứa **một IPv4 và một IPv6**. Không kết luận “Pod đã dual-stack” từ một Service có hai ClusterIP; cần xem Pod thực tế.

```bash
# Thay namespace/label theo workload thật hoặc dùng lab ở phần sau
kubectl -n network-families-lab get pods -l app=web-families -o wide
kubectl -n network-families-lab get pods -l app=web-families \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.podIPs[*]}{.ip}{" "}{end}{"\n"}{end}'
```

Các lệnh này chỉ có dữ liệu sau khi lab được triển khai. `kubectl get pods -o wide` thường chỉ hiển thị một IP chính, nên **không đủ để xác nhận có hai địa chỉ**.

### 2.2. CNI/IPAM quyết định địa chỉ Pod

Container Network Interface (CNI) và hệ thống IP Address Management (IPAM) của nền tảng chịu trách nhiệm cấp địa chỉ và thiết lập đường kết nối Pod. Đối với dual-stack:

- Phải có **dải Pod IPv4 và IPv6** được thiết kế không chồng lấn sai cách, có thể phân bổ theo node/pool.
- CNI/IPAM phải hỗ trợ cấp và quản lý **hai họ địa chỉ** trên Pod cần dual-stack.
- Routing giữa node, overlay/underlay, firewall và chính sách mạng phải xử lý được cả IPv4 lẫn IPv6.
- Kiến trúc nền tảng có thể dùng bridge, overlay, BGP, VPC-native IPAM, eBPF hoặc công nghệ khác; cách triển khai phụ thuộc sản phẩm.

**Không phải cứ bật IPv6 trên hệ điều hành node thì Pod tự có IPv6.** CNI, IPAM và cấu hình cluster phải phối hợp; một số nền tảng managed Kubernetes có giới hạn riêng theo region, cluster type hoặc plugin.

## 3. Service IP family: ba trường cấu hình quan trọng

Đối với Service phù hợp, Kubernetes dùng ba trường chính:

| Trường | Ví dụ | Vai trò |
| --- | --- | --- |
| `spec.ipFamilyPolicy` | `SingleStack`, `PreferDualStack`, `RequireDualStack` | Policy chọn một hoặc hai họ IP |
| `spec.ipFamilies[]` | `["IPv4", "IPv6"]` | Các họ IP của Service, theo **thứ tự** |
| `spec.clusterIPs[]` | Một IPv4 và một IPv6 | Danh sách ClusterIP được cấp; thứ tự khớp `ipFamilies` |

Trường `spec.clusterIP` (số ít) vẫn tồn tại để tương thích với cấu hình Service trước đây và thường thể hiện **ClusterIP đầu tiên/primary**. Vì thế, chỉ đọc `kubectl get svc` có thể bỏ sót ClusterIP thứ hai.

### 3.1. `SingleStack`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-ipv4-only
spec:
  type: ClusterIP
  ipFamilyPolicy: SingleStack
  ipFamilies:
    - IPv4
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

Mẫu này yêu cầu Service IPv4 single-stack khi cluster có Service CIDR IPv4. **Không apply nguyên trạng nếu cluster chỉ có Service CIDR IPv6**. Trong nhiều cluster, Service mặc định `SingleStack`; họ mặc định phụ thuộc cấu hình primary service IP family.

Nếu dùng `ipFamilies: [IPv6]` trên cluster hỗ trợ IPv6, Service có thể được cấp **một IPv6 ClusterIP**. Khả năng phục vụ traffic còn phụ thuộc Pod endpoints cùng họ và dataplane.

### 3.2. `PreferDualStack`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-prefer-dual
spec:
  type: ClusterIP
  ipFamilyPolicy: PreferDualStack
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

Trên cluster hỗ trợ dual-stack với cấu hình Service CIDR phù hợp, policy này **ưu tiên** cấp hai họ địa chỉ. Nếu cluster chỉ có một họ được hỗ trợ, mục đích của `PreferDualStack` là **chấp nhận vận hành single-stack** thay vì bắt buộc phải có hai họ.

Ở môi trường cụ thể, kết quả vẫn phải đọc từ **Service đã được API server lưu**; đừng khẳng định một Service đã có hai địa chỉ chỉ vì file YAML ghi `PreferDualStack`.

### 3.3. `RequireDualStack`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-require-dual
spec:
  type: ClusterIP
  ipFamilyPolicy: RequireDualStack
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

Policy `RequireDualStack` chỉ phù hợp khi cluster có khả năng cấp **cả IPv4 và IPv6 cho Service**. Trên cluster không có đủ điều kiện, việc tạo/cập nhật Service có thể bị từ chối hoặc không cấp được IP theo yêu cầu. **Không dùng nó như một công tắc tự kích hoạt dual-stack cho CNI, node hay mạng cloud.**

### 3.4. Bảng quyết định

| Yêu cầu sản phẩm | Policy thường cân nhắc | Cần kiểm chứng |
| --- | --- | --- |
| Bắt buộc một họ IP xác định | `SingleStack` với `ipFamilies` tương ứng | Họ IP được cluster hỗ trợ và Pod/backend có đường tương ứng |
| Muốn dùng hai họ nếu hạ tầng có, vẫn cho phép fallback | `PreferDualStack` | Số ClusterIP thực tế; DNS và endpoint theo từng họ |
| Release không chấp nhận thiếu bất kỳ họ nào | `RequireDualStack` | Cluster Service CIDRs, CNI, dataplane và đường end-to-end |
| Không cần thay đổi kiến trúc, ưu tiên giữ tương thích | Single-stack hiện tại hoặc chuyển dần có kiểm soát | Không ngắt client cũ, không mất chính sách mạng |

**Thứ tự họ IP có ý nghĩa:** phần tử đầu là **primary family**, tương ứng ClusterIP chính. Khi chuyển đổi Service đã tồn tại, không tự ý thay họ primary bằng cách sửa tay `clusterIPs` hoặc đảo thứ tự; những trường này có ràng buộc API và quy trình thay đổi tùy trường hợp.

## 4. Pod IP, Service IP và EndpointSlice phải đồng bộ

Một Service được cấp hai ClusterIP chưa tự chứng minh nó có endpoint dùng được trên cả hai họ.

### 4.1. EndpointSlice có `addressType`

Kubernetes dùng EndpointSlice để biểu diễn endpoint của Service, với trường:

```yaml
# Dạng rút gọn để giải thích, không phải manifest cần apply
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
addressType: IPv6
metadata:
  labels:
    kubernetes.io/service-name: web-prefer-dual
ports:
  - name: http
    port: 80
    protocol: TCP
endpoints:
  - addresses:
      - "fd00:10:244:1::25"
```

Với Service có backend dual-stack, controller có thể tạo EndpointSlice **riêng theo họ IP**, thường thấy cả `addressType: IPv4` và `addressType: IPv6`. Địa chỉ là ví dụ; Kubernetes controller thực tế còn quản lý nhiều metadata/conditions.

### 4.2. Vì sao hai ClusterIP không đủ?

Cần phân biệt:

```text
Service ClusterIPs: [IPv4, IPv6]       ← frontend
             ↓
EndpointSlice IPv4 và EndpointSlice IPv6
             ↓
Pod IP IPv4 / IPv6 và tiến trình đang listen
             ↓
NetworkPolicy + CNI + dataplane + routes thực tế
```

Nếu Pod chỉ có IPv4, không thể **mặc nhiên giả định** IPv6 Service VIP vẫn hoạt động qua một cơ chế NAT64 vô hình. Kubernetes không cung cấp một bảo đảm tổng quát rằng mọi đường IPv6-to-IPv4 được dịch địa chỉ; cơ chế chuyển đổi, nếu cần, phải được thiết kế riêng trong hạ tầng/proxy.

Nếu Pod có IPv6 nhưng ứng dụng chỉ bind `127.0.0.1` hoặc `0.0.0.0` theo cách không nhận IPv6, kết nối IPv6 cũng có thể thất bại. **Network capability, endpoint availability và socket listening** là ba kiểm tra riêng.

### 4.3. Các trường nên đọc

```bash
kubectl -n network-families-lab get service web-families -o yaml
kubectl -n network-families-lab get endpointslices \
  -l kubernetes.io/service-name=web-families -o yaml
kubectl -n network-families-lab get pods -l app=web-families -o wide
```

Đừng dựa riêng vào danh sách `Endpoints` đời cũ hoặc một cột `CLUSTER-IP` để kết luận toàn bộ trạng thái dual-stack. EndpointSlice giúp đọc rõ **addressType** và điều kiện endpoint.

## 5. DNS: khi nào có bản ghi A và AAAA?

CoreDNS hoặc DNS cluster tương đương cung cấp tên Service. Với **Service ClusterIP** thông thường:

- **A** là bản ghi địa chỉ IPv4.
- **AAAA** là bản ghi địa chỉ IPv6.
- Một Service single-stack chỉ có thể công bố họ tương ứng theo cấu hình và trạng thái Service.
- Một Service dual-stack được cấp hai ClusterIP có thể được công bố bằng **cả A và AAAA** cho tên Service.

Ví dụ lý tưởng:

```text
web-families.network-families-lab.svc.cluster.local.   A     10.96.12.30
web-families.network-families-lab.svc.cluster.local.   AAAA  fd00:10:96::30
```

Đây là **địa chỉ minh họa**, không phải kết quả truy vấn thật. Cluster domain có thể **khác `cluster.local`**; trong cùng namespace, có thể thử tên ngắn `web-families` thay vì tự giả định DNS suffix.

### 5.1. DNS trả hai địa chỉ chưa chắc ứng dụng kết nối được cả hai

Ứng dụng hoặc thư viện có thể:

- Ưu tiên IPv6 hoặc IPv4 tùy OS resolver, cấu hình và cơ chế Happy Eyeballs.
- Chỉ tạo socket IPv4, dù DNS trả AAAA.
- Gặp lỗi đường IPv6 khiến kết nối đầu tiên chậm rồi mới fallback sang IPv4.
- Cache DNS lâu hơn TTL hoặc giữ connection pool tới một địa chỉ đã cũ.

Phải kiểm tra **phân giải tên và kết nối TCP/HTTP thực tế qua từng họ**. Lệnh `nslookup` chỉ xác nhận DNS, không chứng minh tuyến mạng/Service dataplane/backend hoạt động.

### 5.2. Headless Service là trường hợp khác

Với `clusterIP: None`, Service **không cấp VIP ClusterIP** theo cách Service thông thường; DNS có thể công bố địa chỉ Pod/endpoint phù hợp. Trong cluster dual-stack, có thể có cả A và AAAA cho endpoint hỗ trợ. Cần kiểm tra `EndpointSlice.addressType` và DNS cụ thể, nhất là với StatefulSet hoặc discovery trực tiếp Pod.

Đừng dùng một headless Service làm bằng chứng rằng Service VIP dual-stack hay kube-proxy đã được kiểm chứng, vì đường đi mạng có thể bỏ qua chính VIP/proxy ấy.

## 6. Điều kiện hỗ trợ từ control plane đến CNI

Để triển khai dual-stack đáng tin cậy, cần kế hoạch **end-to-end**:

| Lớp | Điều kiện/điểm cần xác minh | Ví dụ lỗi nếu thiếu |
| --- | --- | --- |
| Kubernetes/API server | Phiên bản/feature hỗ trợ dual-stack, dải Service IPv4+IPv6, trường ipFamilyPolicy được phục vụ | Service không được cấp hai ClusterIP |
| Controller quản lý IP/CIDR | Dải Pod CIDR và phân bổ node phù hợp, cấu hình controller/IPAM | Node hoặc Pod không có IPv6 |
| Node/kernel | IPv6 được bật và cấu hình đúng, địa chỉ/tuyến/veth/bridge phù hợp | Pod có IPv6 nhưng liên node không truyền được |
| CNI/IPAM | Có khả năng cấp IPv4/IPv6 và liên thông các node; policy tương thích | Chỉ một Pod IP, route lỗi |
| Service dataplane | kube-proxy hoặc giải pháp thay thế lập trình VIP và backend cho cả họ | DNS đúng nhưng kết nối Service IPv6 thất bại |
| DNS | CoreDNS/cluster DNS xử lý A và AAAA theo trạng thái Service | Lookup AAAA không có hoặc sai |
| NetworkPolicy | CNI thực thi đúng chính sách cho IPv4 và IPv6 | IPv6 đi vòng qua rule IPv4-only hoặc bị chặn nhầm |
| Node/underlay routing | Đường IPv6 từ node tới node, tunnel/MTU, firewall/ICMPv6 | Pod liên node timeout, lỗi gói lớn |
| Ingress/Gateway/LB | Controller/provider hỗ trợ listener và frontend IPv6 khi cần | Cluster dùng IPv6 nội bộ nhưng client IPv6 ngoài không vào được |
| Egress/NAT/DNS ngoài | IPv6 route tới dependency và firewall hoặc proxy thích hợp | Pod có AAAA nhưng không ra được Internet |
| Monitoring/CI | Log, metric, probe và bài test có cả hai họ | Sự cố IPv6 bị che bởi kết nối IPv4 thành công |

### 6.1. Kế hoạch dải Pod CIDR và Service CIDR

Một kiến trúc minh họa:

```text
Pod IPv4 CIDR:      10.244.0.0/16
Pod IPv6 CIDR:      fd00:10:244::/56
Service IPv4 CIDR:  10.96.0.0/12
Service IPv6 CIDR:  fd00:10:96::/112
```

Đây là dải **minh họa**, không phải cấu hình mặc định bắt buộc. Cần chọn prefix IPv6 theo kế hoạch địa chỉ và nền tảng; dải Pod/Service phải tránh trùng hoặc xung đột với VPC, VPN, on-prem, địa chỉ khách hàng và hệ thống khác. Không dùng các dải ví dụ làm cấu hình production mà chưa thiết kế/rà soát.

Ở các cluster tự quản lý, control plane có các cấu hình liên quan tới **service cluster IP range**, **cluster CIDR** và việc phân bổ địa chỉ cho node; có thể khai báo hai dải với mỗi họ một dải khi phiên bản/thành phần hỗ trợ. **Không tự sửa cờ API server/controller manager trên cluster đang chạy** theo một ví dụ tổng quan: thay đổi CIDR cluster là công việc hạ tầng có rủi ro cao và có thể đòi tạo cluster mới/migration theo quy trình của nền tảng.

### 6.2. Node dual-stack không đồng nghĩa Pod dual-stack

Node có thể công bố một IPv4 và một IPv6 nhưng CNI vẫn chỉ cấp địa chỉ IPv4 cho Pod. Ngược lại, một giải pháp overlay có thể cho Pod dùng IPv6 trong khi underlay và node có cấu hình truyền tải đặc thù.

Hãy xác nhận cả:

```bash
kubectl get nodes -o wide
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.addresses[*]}{.type}={.address}{" "}{end}{"\n"}{end}'
```

Sau đó so với **`status.podIPs`** của Pod thực tế và đường truyền liên node. Một địa chỉ InternalIP IPv6 trên node **không phải chứng chỉ CNI hỗ trợ dual-stack**.

### 6.3. Kube-proxy và dataplane thay thế

Nhiều cluster dùng `kube-proxy` để quản lý Service VIP qua iptables/IPVS/nftables tùy phiên bản và chế độ, nhưng cũng có nền tảng thay thế một phần hoặc toàn bộ bằng dataplane eBPF hoặc cơ chế riêng.

Do đó, kiểm tra hạ tầng đang dùng **dataplane nào**, chính sách hỗ trợ dual-stack trong đúng chế độ đó và tương thích với Service/EndpointSlice. **Không xóa hoặc sửa DaemonSet mạng** chỉ vì ví dụ tài liệu nhắc `kube-proxy`: một cluster chạy dataplane thay thế có thể không có thành phần này theo kiến trúc hợp lệ.

### 6.4. Managed Kubernetes có thể có ràng buộc riêng

Nhà cung cấp cloud/managed Kubernetes có thể giới hạn dual-stack theo loại cluster, region, VPC/subnet, node image, CNI mode, load balancer hoặc Kubernetes version. Có nền tảng cho Pod/Service dual-stack nội bộ nhưng **không cung cấp external IPv6 LoadBalancer giống hệt IPv4**.

Không giả định mọi cluster cùng hành vi chỉ vì đều chạy Kubernetes. Cần tham khảo capability matrix và tài liệu **đúng nhà cung cấp, phiên bản, chế độ mạng** trước khi chọn manifest sản xuất.

## 7. Định tuyến IPv6, MTU và ICMPv6

### 7.1. Có địa chỉ nhưng chưa chắc có route

Một Pod có IPv6 `fd00:...` nhưng muốn kết nối tới Pod IPv6 ở node khác cần tuyến mạng được CNI/underlay xử lý. Với overlay, còn có tunnel encapsulation và MTU; với route trực tiếp/BGP, cần quảng bá prefix và route phù hợp.

Các vấn đề thường gặp:

- Node có IPv6 address nhưng default IPv6 route chưa đúng.
- Security group/firewall chỉ cho IPv4 traffic, IPv6 bị drop.
- Prefix Pod IPv6 không được quảng bá giữa node hoặc không có đường quay về.
- CNI thiết lập IPv6 trên một node nhưng không liên thông cross-node.
- Hệ thống upstream chặn gói đáp ứng hoặc thiếu NAT64/proxy khi truy cập dịch vụ chỉ IPv4.

### 7.2. MTU và Path MTU Discovery

IPv6 yêu cầu cơ chế Path MTU Discovery và có **minimum link MTU 1280 byte** trong đặc tả IPv6. Nếu CNI dùng encapsulation, MTU hiệu dụng của Pod thấp hơn MTU physical interface do overhead tunnel.

Một mạng có thể hoạt động cho gói nhỏ nhưng treo khi truyền payload lớn nếu:

- MTU của Pod/tunnel không phù hợp.
- ICMPv6 **Packet Too Big** bị firewall chặn.
- Proxy hoặc thiết bị mạng xử lý fragmented/PMTU sai.

**Không chặn toàn bộ ICMPv6 theo tư duy “ICMP chỉ phục vụ ping”.** Neighbor Discovery, Router Advertisement (tùy thiết kế) và Path MTU Discovery phụ thuộc những thông điệp ICMPv6 nhất định. Cần firewall policy cụ thể, không mở tràn lan cũng không cấm tuyệt đối.

### 7.3. Không mặc định IPv6 cần NAT66

IPv4 thường dùng NAT ở biên mạng riêng, còn IPv6 có thể dùng địa chỉ global hoặc ULA với chiến lược route/NAT/proxy phù hợp. Kubernetes **không bảo đảm** Pod IPv6 có egress Internet chỉ vì được cấp IPv6. Nếu Pod dùng ULA, tổ chức cần định tuyến riêng, proxy hoặc cơ chế dịch/egress được thiết kế nếu muốn tới mạng ngoài.

Đặc biệt, truy cập dependency **chỉ có IPv4** từ môi trường **IPv6-only** có thể cần NAT64/DNS64 hoặc proxy tương thích; đây **không phải** thành phần được Kubernetes tự triển khai cho mọi cluster.

## 8. NetworkPolicy và bảo mật ở môi trường dual-stack

Một chính sách mạng chỉ được thiết kế/kiểm thử cho IPv4 có thể **không che phủ chính xác traffic IPv6** sau khi bật dual-stack.

### 8.1. Hai họ địa chỉ cần được xét riêng

Ví dụ minh họa các dải **dành cho tài liệu**, không phải mạng production:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-egress-cidrs
spec:
  podSelector:
    matchLabels:
      app: example-client
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
        - ipBlock:
            cidr: 2001:db8:abcd::/48
```

Các prefix `203.0.113.0/24` và `2001:db8::/32` là vùng địa chỉ **tài liệu**, không thể dùng làm “allowlist ứng dụng thật”. Manifest này cũng **không cho phép DNS egress** và không nên apply nguyên trạng: nó chỉ minh họa rằng rule theo `ipBlock` phải xét **cả hai họ** theo nhu cầu.

Việc thực thi `NetworkPolicy` phụ thuộc CNI/dataplane. Cần kiểm chứng việc triển khai hỗ trợ IPv6 policy, nhất là khi CNI dùng eBPF, kube-proxy replacement hoặc VPC-native networking.

### 8.2. Quy tắc không thể chỉ dựa vào IP

- NetworkPolicy có `podSelector`/`namespaceSelector` thường thuận tiện hơn CIDR cứng khi phân quyền workload nội bộ.
- Egress tới DNS, registry, API server, logging, metadata endpoint và dependency ngoài cần được phân tích đủ hai họ nếu chính sách có default deny.
- Nếu workload có cả IPv4 và IPv6, phải bảo đảm **một đường không vô tình đi vòng qua chính sách của đường kia**.
- IPv6 firewall ngoài cluster và Kubernetes NetworkPolicy là **hai lớp khác nhau**; không có cái nào mặc nhiên thay thế cái kia.
- Pod có `hostNetwork: true` hoặc các đường traffic đặc biệt có thể chịu cách thực thi policy khác tùy CNI; cần kiểm thử thực tế.

### 8.3. RBAC và Secret không thay thế policy mạng

RBAC quyết định ai được tạo/sửa API object; NetworkPolicy quyết định traffic giữa các endpoint được CNI hỗ trợ. Việc user có quyền tạo Pod không tự nói rằng IPv6 egress đã bị hạn chế. Tương tự, Secret được bảo vệ bằng RBAC không có nghĩa Pod đã được cấp credential sẽ không truyền dữ liệu qua IPv6.

Trong quy trình phát hành an toàn, nên cùng kiểm tra **RBAC/admission, NetworkPolicy, firewall cloud, Secret, ServiceAccount và đường mạng hai họ** thay vì coi IPv6 chỉ là bài toán địa chỉ.

## 9. Ingress, Gateway, LoadBalancer và kết nối tới mạng ngoài

### 9.1. Frontend dual-stack khác backend dual-stack

Một ứng dụng có thể có Service nội bộ dual-stack nhưng endpoint **công khai** vẫn chỉ có IPv4 nếu load balancer/Ingress controller không hỗ trợ IPv6 listener. Ngược lại, một gateway có thể tiếp nhận IPv6 bên ngoài rồi proxy tới backend IPv4 trong một kiến trúc cho phép, dù Service/backend không dual-stack end-to-end.

```text
Client IPv6 ──> Public IPv6 LB/Gateway ──> proxy layer ──> IPv4 Pod
                                                    hoặc
Client IPv6 ──> Public IPv6 LB/Gateway ──> IPv6 Service ──> IPv6 Pod
```

Hai luồng này **không tương đương** về kiến trúc và fault domain. Cần xác định lớp nào thực hiện termination, translation hoặc proxy, và địa chỉ nguồn client có được truyền qua header/protocol phù hợp hay không.

### 9.2. Những câu hỏi trước khi mở IPv6 public

1. DNS ngoài có công bố AAAA tới listener IPv6 có thật không?
2. Load balancer/Gateway/Ingress controller có hỗ trợ IPv6 ở **frontend**, **backend** hoặc cả hai?
3. Security group, ACL, DDoS/WAF, firewall và TLS có bao phủ IPv6 tương đương IPv4 không?
4. Health check của LB kiểm tra họ IP nào, có phát hiện backend IPv6 lỗi không?
5. Client thực có dùng AAAA và kết nối thành công không, hay fallback về IPv4?
6. Log, rate limit và phân tích bảo mật có lưu/parse IPv6 đúng không?
7. Nếu cần NodePort, node listener và implementation có thực sự phục vụ được họ IPv6 mong muốn không?

**Không tự thêm bản ghi AAAA public** nếu chưa xác nhận listener IPv6 hoạt động; client có thể ưu tiên IPv6 và thấy lỗi dù IPv4 vẫn khỏe.

### 9.3. Egress cũng cần kiểm tra

Pod có địa chỉ IPv6 không đồng nghĩa kết nối được API hoặc database có AAAA bên ngoài. Cần xem outbound policy, default route, proxy, firewall, nguồn DNS, IPv6 từ VPC và khả năng endpoint đích. Nhiều sự cố chỉ xuất hiện ở **chiều đi** hoặc **chiều về**, nên test TCP hai phía cần đọc cùng network flow.

## 10. Thực hành an toàn: kiểm tra Service `PreferDualStack`

Lab chỉ tạo một namespace, Deployment nginx, Service ClusterIP và Pod client đơn giản. **Không chỉnh CIDR, CNI, kube-proxy, route, IPv6 sysctl, firewall hoặc hạ tầng cloud.** Mục tiêu là đọc được kết quả thực tế của cluster hiện có và hiểu tại sao `PreferDualStack` có thể cấp **một hoặc hai IP**.

**Điều kiện:** có `kubectl`, quyền tạo namespace/Deployment/Service/Pod và đọc Pod, EndpointSlice, node (quyền node có thể chỉ read-only hoặc bị RBAC từ chối). Node kéo được image `nginx:stable-alpine` và `busybox:1.36`. Trên cluster áp dụng Pod Security Restricted, image nginx thường cần bản unprivileged và cổng thích hợp; không tắt chính sách bảo mật để chạy lab.

### 10.1. Xác nhận cluster và capability

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources | grep -E 'services|endpointslices'
```

`grep` là lệnh theo shell Unix/Bash. Với PowerShell, có thể dùng:

```powershell
kubectl api-resources | Select-String "services|endpointslices"
```

**Không suy ra cluster hỗ trợ dual-stack chỉ vì API có resource Service/EndpointSlice.** Những resource ấy có cả trên cluster single-stack. Phải kiểm tra Service IP đã cấp, Pod IP và đường kết nối.

Tạo namespace riêng:

```bash
kubectl create namespace network-families-lab
kubectl auth can-i create deployments.apps -n network-families-lab
kubectl auth can-i create services -n network-families-lab
kubectl auth can-i create pods -n network-families-lab
```

Nếu namespace đã tồn tại hoặc do người khác quản lý, chọn tên namespace riêng được cấp quyền và thay nhất quán trong tất cả manifest/lệnh. Không dùng `kube-system` cho bài tập.

### 10.2. Lưu manifest `network-families-lab.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-families
  labels:
    app: web-families
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-families
  template:
    metadata:
      labels:
        app: web-families
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-families
spec:
  type: ClusterIP
  ipFamilyPolicy: PreferDualStack
  selector:
    app: web-families
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-tool
  labels:
    app: lab-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 1800"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Giải thích:

- Deployment tạo **một nginx Pod** để quan sát Pod IP và endpoint.
- Service yêu cầu `PreferDualStack` nhưng **không ép cụ thể `ipFamilies`**, cho API server chọn họ primary và cấp họ còn lại khi có thể.
- Service dùng selector khớp Pod của Deployment; nếu Pod Ready, EndpointSlice thường thể hiện endpoint tương ứng.
- Pod `dns-tool` chỉ dùng để hỏi DNS và HTTP nội bộ, không cần ServiceAccount API token hay quyền host.
- Cấu hình nginx mặc định có thể khác nhau theo image/version; readiness HTTP cơ bản **không kiểm tra độc lập cả IPv4 và IPv6**. Phần đo end-to-end cần test từng họ nếu cluster hỗ trợ.

### 10.3. Kiểm tra và triển khai

```bash
# Kiểm tra yêu cầu bằng API server, chưa lưu resource
kubectl -n network-families-lab apply --dry-run=server \
  -f network-families-lab.yaml

# Chỉ triển khai khi dry-run phù hợp và cluster là môi trường thử nghiệm
kubectl -n network-families-lab apply -f network-families-lab.yaml
kubectl -n network-families-lab rollout status deployment/web-families --timeout=180s
kubectl -n network-families-lab wait --for=condition=Ready \
  pod/dns-tool --timeout=120s

kubectl -n network-families-lab get deployments,pods,services -o wide
```

Nếu API server từ chối `ipFamilyPolicy`, kiểm tra phiên bản/supported schema và chính sách nền tảng. **Không sửa hạ tầng cluster để ép mẫu dual-stack chạy được.** Nếu Pod Pending/ImagePullBackOff, xử lý image, node, quota và sự cố scheduling riêng trước khi kiểm tra DNS.

### 10.4. Xem Service IP thực được cấp

```bash
kubectl -n network-families-lab get service web-families -o yaml

kubectl -n network-families-lab get service web-families \
  -o jsonpath='{.spec.ipFamilyPolicy}{"\n"}{range .spec.ipFamilies[*]}{.}{" "}{end}{"\n"}{range .spec.clusterIPs[*]}{.}{" "}{end}{"\n"}'
```

Kỳ vọng **nếu Service nhận hai họ IP**:

```text
PreferDualStack
IPv4 IPv6
10.96.12.30 fd00:10:96::30
```

Đây là **ví dụ giả định**, không phải output thực tế, và họ primary có thể là IPv6 trước IPv4. Trên single-stack cluster, có thể chỉ thấy **một** họ/một ClusterIP dù policy là `PreferDualStack`. Xác nhận sự thật qua dữ liệu do API server trả về.

### 10.5. Xem địa chỉ Pod và EndpointSlice

```bash
kubectl -n network-families-lab get pods -l app=web-families -o wide

kubectl -n network-families-lab get pods -l app=web-families \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.podIPs[*]}{.ip}{" "}{end}{"\n"}{end}'

kubectl -n network-families-lab get endpointslices \
  -l kubernetes.io/service-name=web-families -o yaml
```

Hãy ghi lại ba điều **độc lập**:

1. **Service có mấy ClusterIP và thuộc những họ nào?**
2. **Pod có mấy Pod IP và thuộc những họ nào?**
3. **EndpointSlice có `addressType` nào và endpoint Ready tương ứng hay chưa?**

Chỉ khi các lớp phù hợp mới chuyển sang kiểm tra kết nối. Nếu chỉ có một họ ở Pod hoặc Service, đó là **bằng chứng hạn chế về mức dual-stack**, chưa đủ kết luận cụ thể nguyên nhân; xem capability của CNI/nền tảng.

### 10.6. Kiểm tra DNS A/AAAA và HTTP bằng Pod client

Trong namespace lab, tên ngắn Service thường được resolver tìm thấy:

```bash
kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup web-families

# Nếu bản BusyBox nslookup hỗ trợ -type:
kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup -type=A web-families

kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup -type=AAAA web-families

# Kiểm tra HTTP qua tên Service; client có thể tự chọn họ địa chỉ
kubectl -n network-families-lab exec pod/dns-tool -- \
  wget -qO- http://web-families/
```

**Chú ý:** một số build của BusyBox `nslookup` có lựa chọn query type khác hoặc giới hạn hỗ trợ IPv6; nếu lệnh `-type=AAAA` không được công cụ chấp nhận, dùng DNS client tương thích đã được đội vận hành phê duyệt thay vì kết luận DNS lỗi.

Nếu tên Service có cả A và AAAA nhưng `wget` thành công, điều đó **chưa chứng minh cả hai họ kết nối được**: resolver/client có thể chỉ chọn một họ. Cần kiểm tra explicit IPv4 và IPv6 với client có hỗ trợ, đồng thời theo dõi route/EndpointSlice.

### 10.7. Kiểm tra kết nối từng họ (tùy chọn)

Khi cluster đã có client Pod hỗ trợ `curl -4`/`curl -6` và môi trường chấp thuận, có thể thử:

```bash
# Cú pháp mẫu thực hiện TRONG container có curl hỗ trợ IPv4/IPv6
curl -4 --fail --show-error http://web-families/
curl -6 --fail --show-error http://web-families/
```

Hai lệnh này **không giả định** BusyBox lab có sẵn `curl`. Chúng chỉ chạy trong container có `curl` và stack tương thích. Nếu cần dùng địa chỉ IPv6 literal, nhớ cú pháp ngoặc vuông:

```text
http://[<IPv6-ClusterIP-thực-tế>]:80/
```

Thay placeholder bằng địa chỉ Service thực **trước** khi dùng với công cụ test. Nếu `curl -4` thành công còn `curl -6` thất bại, không kết luận ngay do CNI: kiểm tra Pod IP, EndpointSlice IPv6, Service dataplane, DNS, policy, listen socket và route.

**Không dùng `kubectl port-forward` làm bằng chứng end-to-end IPv6 của Service**, vì nó đi qua tunnel/API/kubelet theo cơ chế riêng, có thể không kiểm tra đường định tuyến IPv6 Pod-to-Service mà bạn muốn xác minh.

### 10.8. Dọn dẹp lab

```bash
kubectl -n network-families-lab delete -f network-families-lab.yaml
```

Chỉ xóa namespace khi **chính bạn đã tạo riêng** và đã xác nhận nó không chứa resource hoặc dữ liệu của người khác:

```bash
kubectl delete namespace network-families-lab
```

Không xóa Service hệ thống, đổi CIDR hay thay CNI để “dọn lab”; bài tập chỉ sở hữu các resource được tạo trong namespace riêng.

## 11. Chuyển từ IPv4-only sang dual-stack theo từng lớp

Chuyển đổi production cần xem như **dự án mạng/hạ tầng**, không phải một lệnh patch Service.

### 11.1. Kiểm kê trước khi quyết định

1. Xác định phiên bản Kubernetes, nhà cung cấp, CNI/IPAM và dataplane hiện có.
2. Kiểm tra Node IP, Pod CIDRs, Service CIDRs, subnet VPC/on-prem, route và firewall.
3. Xác định các workload có IP hard-coded, allowlist IPv4-only, URL parser không hỗ trợ IPv6, chỉ bind IPv4 hoặc phụ thuộc API IPv4-only.
4. Kiểm tra Ingress/Gateway/LB, DNS ngoài, NetworkPolicy, service mesh và egress proxy.
5. Phân loại traffic **Pod-to-Pod**, **Pod-to-Service**, **Pod-to-Internet**, **Internet-to-Service** và **cross-cluster**.
6. Lập yêu cầu SLO/rollback và kết luận xem dual-stack **có được nền tảng hỗ trợ để nâng cấp in place** hay cần tạo cluster mới và chuyển workload.

### 11.2. Trình tự triển khai đề xuất

```text
Inventory + thiết kế CIDR
          ↓
Kiểm tra cloud/VPC/node/CNI/dataplane hỗ trợ IPv6
          ↓
Thử dual-stack trên cluster/pool staging riêng
          ↓
Đo Pod IPv4/IPv6 + Service ClusterIPs + EndpointSlices
          ↓
Kiểm thử DNS A/AAAA + TCP HTTP từng họ
          ↓
Kiểm thử NetworkPolicy/firewall/MTU/ICMPv6
          ↓
Kiểm thử Ingress/Gateway/LB và egress dependency
          ↓
Canary workload + quan sát SLO theo họ địa chỉ
          ↓
Chuyển dần production theo runbook được duyệt
```

Một số nền tảng **không cho đổi CIDR hoặc mode IP của cluster đã tồn tại**. Khi ấy phương án đúng có thể là provision cluster dual-stack mới và migrate workload bằng quy trình release/traffic cutover, không cố sửa tay cấu hình control plane.

### 11.3. Service cũ và primary family

Kubernetes cho phép điều chỉnh một số cấu hình `ipFamilyPolicy` khi cluster đã có hai Service CIDR phù hợp; ví dụ chuyển một Service từ single-stack sang dual-stack. Tuy nhiên:

- **Primary family** của Service đã tồn tại có ràng buộc và không nên đổi tùy tiện.
- Cần đọc `clusterIPs` trước/sau, kiểm tra liệu secondary ClusterIP có được cấp không.
- Dịch vụ headless, ExternalName, NodePort/LoadBalancer và controller cloud có hành vi hoặc ràng buộc riêng.
- Quá trình nâng cấp cluster và chuyển Service có thể khác nhau theo phiên bản/cài đặt.

**Không áp dụng một lệnh patch `ipFamilies`/`clusterIPs` mẫu lên production** khi chưa có runbook, backup manifest, quyền phù hợp và thông tin khả năng nâng cấp từ nền tảng.

### 11.4. Chiến lược rollback

Rollback dual-stack không chỉ là đổi lại manifest Service. Nếu đã công bố AAAA public hoặc cho client kết nối IPv6, cần:

- Có đường đưa traffic về IPv4 đã được kiểm tra, gồm TTL/cache DNS ngoài.
- Giữ NetworkPolicy/firewall IPv4 hợp lệ và theo dõi kết nối đang mở.
- Hiểu Service IP có thể thay đổi khi recreate; client phải dùng tên DNS thay vì lưu IP tĩnh.
- Lưu cấu hình CNI/node/LB và image version để phục hồi theo **cách được nhà cung cấp hỗ trợ**.
- Không xóa vội hạ tầng IPv6 khi còn workload/clients phụ thuộc hoặc session đang hoạt động.

Đối với thay đổi Service nhỏ, có thể revert policy theo hướng dẫn của API; đối với thay đổi IPAM/underlay/CNI, rollback có thể là một **migration riêng** thay vì quay về tức thì.

## 12. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đúng lớp |
| --- | --- | --- |
| `RequireDualStack` không tạo được Service | Cluster thiếu Service CIDR một họ, schema/admission hoặc allocation lỗi | Lỗi API, phiên bản, Service IP configuration |
| `PreferDualStack` chỉ có một ClusterIP | Nền tảng đang single-stack hoặc không cấp được secondary family | `spec.ipFamilies`/`clusterIPs` và capability thực |
| Node có IPv6 nhưng Pod chỉ có IPv4 | CNI/IPAM chưa dual-stack hoặc Pod networking bị giới hạn | `status.podIPs`, CNI/node pool config |
| Pod có hai IP nhưng Service chỉ có một | `ipFamilyPolicy: SingleStack` hoặc Service IP allocation/policy | `spec.ipFamilyPolicy`, `ipFamilies`, `clusterIPs` |
| DNS chỉ trả A, không trả AAAA | Service chỉ có IPv4, DNS config hoặc query client không phù hợp | Service IP family và DNS lookup |
| DNS A/AAAA đúng nhưng HTTP IPv6 lỗi | Pod endpoint/listener, proxy/dataplane, route hoặc policy | EndpointSlice IPv6, Pod IP, socket, CNI |
| IPv6 hoạt động trên cùng node nhưng không liên node | Underlay route, overlay, BGP, firewall hoặc MTU | CNI và routing từng node |
| Gói nhỏ qua, gói lớn timeout | MTU/PMTU, ICMPv6 Packet Too Big bị chặn | MTU thực, tunnel overhead, firewall/ICMPv6 |
| IPv6 ra Internet lỗi nhưng Pod-to-Pod IPv6 được | Egress route, ULA/global IPv6, proxy/NAT64 hoặc firewall | Node/egress gateway, DNS ngoài, đường về |
| IPv4 bình thường, IPv6 bị NetworkPolicy chặn | Rule IPv4-only hoặc CNI không xử lý IPv6 đúng | Policy theo family và test kết nối |
| IPv6 traffic đi qua policy ngoài dự kiến | Firewall/cloud ACL chưa có rule IPv6 phù hợp | Security groups, firewall, CNI enforcement |
| Public hostname có AAAA nhưng người dùng lỗi | LB/Gateway chưa listen IPv6, TLS/firewall, route | DNS public và kiểm tra frontend độc lập |
| `kubectl get svc` chỉ hiển thị một IP | Cột hiển thị primary ClusterIP | Đọc `spec.clusterIPs`, không kết luận vội |
| Service IPv6 có IP nhưng không có endpoint IPv6 | Pod/CNI không có IPv6 hoặc EndpointSlice chưa Ready | `status.podIPs` và `EndpointSlice.addressType` |
| Đã bật dual-stack, metric/log mất địa chỉ | Parser chỉ hỗ trợ IPv4, cardinality/label sai | Logging/tracing, URL/IP parser, dashboard filters |

### 12.1. Runbook kiểm tra từ API xuống dataplane

**Bước 1 — Context và resource**

```bash
kubectl config current-context
kubectl -n network-families-lab get pods,services -o wide
kubectl -n network-families-lab describe service web-families
```

**Bước 2 — Đối chiếu Service, Pod và EndpointSlice**

```bash
kubectl -n network-families-lab get service web-families -o yaml
kubectl -n network-families-lab get pods -l app=web-families -o yaml
kubectl -n network-families-lab get endpointslices \
  -l kubernetes.io/service-name=web-families -o yaml
```

**Bước 3 — Kiểm tra DNS, kết nối và Events**

```bash
kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup web-families
kubectl -n network-families-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl -n network-families-lab describe deployment web-families
```

**Bước 4 — Nếu có quyền hạ tầng và vấn đề đã được khoanh vùng:** xem logs/metrics của CNI, kube-proxy hoặc dataplane thay thế, CoreDNS, Node conditions, MTU/routes/firewall, cloud LB và network flow. Không sửa iptables/eBPF/routing trên production khi chưa có quy trình được phê duyệt.

### 12.2. Phân tích ba tình huống

**Tình huống A — Service `PreferDualStack` chỉ nhận IPv4.** Điều này có thể là **fallback hợp lệ** nếu cluster hiện có một họ Service IP. Kiểm tra API/capability trước; không coi policy khai báo là bằng chứng cluster đã dual-stack.

**Tình huống B — Service có IPv4 và IPv6, DNS trả A và AAAA; IPv4 HTTP hoạt động, IPv6 HTTP timeout.** Kiểm tra EndpointSlice IPv6 và Pod IPv6, tiếp theo là socket lắng nghe IPv6, dataplane, NetworkPolicy, route/MTU và firewall. **Không kết luận DNS đúng tức là mạng đúng**.

**Tình huống C — IPv6 nội bộ chạy được nhưng người dùng ngoài Internet không vào được.** Kiểm tra DNS public AAAA, LB/Gateway listener IPv6, cloud firewall/ACL, TLS và đường về. **Nội bộ dual-stack không tự kích hoạt Internet-facing IPv6**.

## 13. Nguyên tắc vận hành dual-stack an toàn

1. **Không dùng tên field thay cho bằng chứng:** xác minh Service `clusterIPs`, Pod `podIPs` và EndpointSlice.
2. **Kiểm thử từng họ IP:** DNS A/AAAA, TCP/HTTP, TLS và đường đi thực; dùng client có `-4`/`-6` khi thích hợp.
3. **Phân biệt frontend/backend:** Service dual-stack không bảo đảm LB public dual-stack, và ngược lại.
4. **Tôn trọng CNI/dataplane của nền tảng:** không lấy hướng dẫn cho plugin A áp đặt lên plugin B.
5. **Quản lý IPAM/CIDR có kế hoạch:** tránh trùng dải Pod/Service/VPC/on-prem, đủ địa chỉ cho scale-out và node pool.
6. **Kiểm tra MTU/ICMPv6:** đừng chặn các thông điệp mạng thiết yếu, đặc biệt Path MTU Discovery.
7. **Rà soát an ninh hai họ:** NetworkPolicy, firewall, egress, WAF, audit/metrics phải có coverage IPv4 lẫn IPv6.
8. **Tránh hard-coded IP:** dùng DNS/Service discovery, thiết kế client fallback và cache hợp lý.
9. **Giữ tương thích ứng dụng:** bind socket trên IPv6 khi cần, xử lý URL/log với `[IPv6]` và kiểm thử dependency IPv4-only.
10. **Quan sát ảnh hưởng rollout:** Pod mới có thể chọn họ khác, Service endpoints thay đổi, HPA/scheduling/capacity vẫn phải khỏe.
11. **Có phương án rollback thực tế:** kể cả DNS TTL, LB, route, CNI và migration giữa cluster nếu cần.
12. **Không thay hạ tầng chỉ để thử lab:** tạo Service/Pod riêng, thu bằng chứng trước khi xin thay đổi control plane/CNI.

## 14. Câu hỏi tự kiểm tra

1. IPv4 và IPv6 khác nhau về độ dài địa chỉ, cách viết và những yêu cầu hạ tầng thường gặp như thế nào?
2. Dual-stack có đồng nghĩa mọi Service và Pod trong cluster đều có hai địa chỉ hay không?
3. `status.podIP` và `status.podIPs[]` khác nhau thế nào khi quan sát Pod dual-stack?
4. Vì sao `kubectl get service -o wide` có thể không hiển thị hết ClusterIP của Service dual-stack?
5. Phân biệt `SingleStack`, `PreferDualStack` và `RequireDualStack`. Policy nào cho phép fallback về một họ?
6. `spec.ipFamilies` và `spec.clusterIPs` liên quan nhau về thứ tự như thế nào?
7. Một Service có IPv4 và IPv6 ClusterIP nhưng Pod chỉ có IPv4. Có thể mặc nhiên khẳng định IPv6 frontend hoạt động không?
8. `EndpointSlice.addressType` giúp chẩn đoán điều gì?
9. DNS A và AAAA là gì? Vì sao DNS trả AAAA chưa chứng minh HTTP IPv6 hoạt động?
10. Node có IPv6 InternalIP có đủ để khẳng định CNI sẽ cấp IPv6 cho Pod không?
11. Vì sao một kết nối IPv6 gói nhỏ thành công vẫn có thể gặp timeout khi payload lớn?
12. Nếu NetworkPolicy chỉ kiểm tra IPBlock IPv4, rủi ro gì xuất hiện khi Pod có IPv6?
13. Vì sao Service dual-stack không có nghĩa LoadBalancer/Ingress có IPv6 public?
14. Trong môi trường IPv6-only cần gọi API IPv4-only, cơ chế bổ sung nào có thể cần đến?
15. Với cluster hiện dùng IPv4-only, các bước kiểm chứng nào bắt buộc trước khi mở dual-stack production?
16. Một Service `PreferDualStack` có một ClusterIP IPv4. Bạn cần kiểm tra gì trước khi gọi đây là lỗi?

**Gợi ý trả lời:** (1) IPv4 32 bit; IPv6 128 bit và có yêu cầu route/Neighbor Discovery/ICMPv6/PMTU phù hợp. (2) Không, từng Pod/Service còn phụ thuộc policy và CNI/hạ tầng. (3) `podIP` là địa chỉ chính, `podIPs` là danh sách địa chỉ được cấp. (4) Cột thường chỉ hiển thị primary; xem `clusterIPs`. (5) SingleStack một họ, PreferDualStack ưu tiên hai họ và có thể fallback, RequireDualStack yêu cầu đủ cả hai. (6) Cùng thứ tự family tương ứng IP, phần tử đầu là primary. (7) Không, còn endpoint và cơ chế route/cross-family. (8) Phân biệt endpoint IPv4/IPv6 và readiness. (9) A trả IPv4, AAAA trả IPv6; còn dataplane, socket, policy, route. (10) Không; phải kiểm tra CNI/IPAM và Pod IP. (11) MTU/PMTUD và ICMPv6 Packet Too Big. (12) Có thể không chặn đúng IPv6 traffic hoặc chặn nhầm tùy chính sách/CNI. (13) Frontend public cần listener/LB và firewall riêng. (14) NAT64/DNS64 hoặc proxy có hỗ trợ nếu được thiết kế. (15) Inventory, thiết kế CIDR, CNI/node/dataplane, DNS/EndpointSlice, policy, routing, LB, load test và rollback. (16) Kiểm tra khả năng Service CIDR hai họ, nền tảng, trường ipFamilies/clusterIPs và trạng thái cluster thực.

**Ghi nhớ:** **IPv4/IPv6 dual-stack là năng lực của toàn bộ chuỗi mạng, không phải chỉ một trường trong YAML.** Hãy kiểm chứng theo thứ tự **Pod IP → Service IP families/ClusterIPs → EndpointSlice → DNS A/AAAA → kết nối từng họ → CNI/routes/MTU/NetworkPolicy → Gateway/LB/egress**. `PreferDualStack` cho phép fallback, còn `RequireDualStack` thể hiện yêu cầu cứng đối với Service trên cluster có hỗ trợ. Một cấu hình được API chấp nhận chỉ là **bước đầu**; kết nối thực tế và khả năng vận hành an toàn mới quyết định dual-stack đã sẵn sàng hay chưa.
