# Dải địa chỉ Pod, Service và tránh chồng lấn mạng hạ tầng

> **Chương:** Mạng trong cụm  
> **Bối cảnh:** Kubernetes điều phối Pod trên nhiều node và cung cấp Service để ứng dụng gọi nhau qua tên ổn định. Đằng sau lệnh `kubectl get pods -o wide` là một bài toán **quy hoạch địa chỉ IP**: Pod lấy IP từ đâu, Service có ClusterIP trong dải nào, node dùng địa chỉ mạng nào, lưu lượng đi qua CNI và kube-proxy/eBPF ra sao, và chuyện gì xảy ra nếu những dải này trùng với mạng văn phòng, VPN, VPC hoặc cluster khác. Thiết kế sai có thể khiến Pod vẫn `Running` nhưng không gọi được hệ thống bên ngoài, truy cập nhầm đích hoặc mất kết nối khi nối hai mạng. Bài này trình bày nguyên tắc, cách tính CIDR, thực hành khảo sát cluster, quy trình thiết kế và chẩn đoán an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Pod IP**, **Service ClusterIP**, **node IP**, địa chỉ **LoadBalancer** và địa chỉ client ở mạng ngoài.
2. Giải thích Kubernetes network model, vai trò của **CNI**, IPAM, routes, encapsulation và Service traffic handling.
3. Xác định sự khác biệt giữa **Pod CIDR**, **Service CIDR** và **subnet/VPC CIDR**, kể cả khi CNI lấy Pod IP trực tiếp từ VPC.
4. Đọc và tính một số dải CIDR IPv4 như `/12`, `/16`, `/20`, `/24`; đánh giá phạm vi và ước lượng nhu cầu địa chỉ.
5. Phát hiện sự **chồng lấn IP range** trong cùng không gian định tuyến, không nhầm overlap của subnet con hợp lệ với phân bổ trùng không chủ đích.
6. Hiểu ảnh hưởng của CIDR conflict tới DNS, Service, egress, VPN, peering, multi-cluster và on-premises routing.
7. Dùng `kubectl get/describe`, JSONPath, Pod DNS và HTTP trong một namespace lab để khảo sát IP của Pod, node và Service.
8. Phân biệt vấn đề **hết IP/IPAM**, **lỗi route**, **DNS**, **NetworkPolicy**, **NAT** và **Service endpoints** bằng tín hiệu quan sát.
9. Lập kế hoạch mạng cho cluster mới và hiểu vì sao thay CIDR của cluster đang hoạt động thường là **dự án migration**, không phải một lệnh patch đơn giản.
10. Thiết kế checklist làm việc với nhóm mạng/platform, kiểm tra trước khi liên thông mạng và duy trì khả năng truy vết khi có sự cố.

---

## 1. Ba nhóm địa chỉ nền tảng của một cluster Kubernetes

Một cluster điển hình có ít nhất ba miền địa chỉ cần nhận diện:

| Nhóm địa chỉ | Cấp cho đối tượng nào? | Nhiệm vụ |
| --- | --- | --- |
| **Node IP / subnet hạ tầng** | Máy ảo, máy vật lý, NIC, control-plane và node | Node liên lạc với nhau, control plane, CNI và hệ thống ngoài |
| **Pod IP / Pod address pool** | Network interface của Pod trong Kubernetes | Pod-to-Pod traffic, Pod-to-Service và Pod-to-external theo routing/NAT |
| **Service IP / ClusterIP pool** | Virtual frontend của các Service `ClusterIP` | Địa chỉ ổn định cho traffic hướng đến tập Pod backend |

Ngoài ra còn có:

- **LoadBalancer IP** do hạ tầng cấp, có thể public hoặc private tùy loại Service và provider.
- **External IP** của hệ thống phụ thuộc, như database on-prem hoặc public API.
- **NodePort** là **khoảng số cổng TCP/UDP**, không phải một CIDR.
- **DNS IP** như địa chỉ của kube-dns/CoreDNS Service, thường được cấp từ Service IP range.
- **Địa chỉ tunnel/underlay/secondary interface** do CNI hoặc nhà cung cấp quản lý, không nhất thiết trùng Pod IP hay node IP chính.

Đừng cố suy ra toàn bộ cấu trúc địa chỉ chỉ từ một lệnh `kubectl get nodes`: cấu hình CNI, API server, cloud networking và Service networking là các lớp khác nhau.

### 1.1. Một sơ đồ IPv4 minh họa

```mermaid
flowchart TB
    EXT["Office / VPN / on-prem: 10.20.0.0/16, 10.30.0.0/16"] --> ROUTER["Routers / VPN / firewall"]
    ROUTER --> VPC["Node network: 10.40.0.0/16"]
    VPC --> N1["worker-a: 10.40.1.11"]
    VPC --> N2["worker-b: 10.40.2.12"]
    N1 --> P1["Pod api-a: 10.244.1.10"]
    N1 --> P2["Pod cache-a: 10.244.1.11"]
    N2 --> P3["Pod api-b: 10.244.2.10"]
    S["Service api: 10.96.0.25"] -. "Virtual Service frontend" .-> P1
    S -. "Virtual Service frontend" .-> P3
    P2 -. "CNI route / network" .-> P3
```

Các dải trong sơ đồ chỉ là **ví dụ thiết kế overlay**; không phải Kubernetes mặc định cấp những địa chỉ này. Trong môi trường sử dụng **VPC-native Pod IP**, Pod có thể dùng những địa chỉ được cấp trực tiếp từ mạng VPC thay vì `10.244.0.0/16`.

### 1.2. Một quy tắc phân biệt nhanh

```text
Pod IP      → địa chỉ Pod thực sự mang trên giao diện mạng
ClusterIP   → địa chỉ Service ổn định, được dataplane xử lý để chọn backend
Node IP     → địa chỉ của host/VM chạy Pod
Pod CIDR    → pool cấp địa chỉ Pod theo thiết kế IPAM/CNI
Service CIDR→ pool cấp ClusterIP cho Service
VPC subnet  → mạng hạ tầng cho NIC, node và có thể cả Pod nếu dùng native networking
```

**Pod CIDR và Service CIDR là hai chức năng khác nhau, không chỉ hai tên gọi cho cùng một pool.**

---

## 2. Kubernetes network model: điều gì được kỳ vọng?

Mô hình mạng Kubernetes cơ bản hướng tới:

- Mỗi Pod có IP riêng trong phạm vi mạng cluster.
- Các Pod có thể giao tiếp với Pod khác, kể cả khác node, mà không cần ứng dụng tự quản lý NAT giữa các Pod trong mô hình thông thường.
- Các container trong **cùng một Pod** chia sẻ network namespace và thường dùng `localhost` để gọi nhau.
- Node và Pod có thể giao tiếp theo các điều kiện mạng được triển khai.
- Service cho phép client gọi workload qua endpoint ổn định, dù Pod IP có thể thay đổi.

Kubernetes không tự triển khai toàn bộ networking chỉ vì có API object Pod: cần một **CNI plugin** tương thích với mô hình cluster, và dataplane Service như kube-proxy hoặc cơ chế thay thế.

### 2.1. CNI làm gì?

**Container Network Interface (CNI)** là hệ thống plugin và chuẩn giao tiếp để gắn mạng cho container/Pod. CNI có thể:

1. Tạo hoặc cấu hình network interface của Pod.
2. Cấp Pod IP thông qua IPAM phù hợp.
3. Thiết lập route, veth, bridge, tunnel hoặc network interfaces khác.
4. Phối hợp network policies, encapsulation, NAT hoặc routing theo cách sản phẩm triển khai.
5. Dọn network resources/IP allocation khi Pod kết thúc.

Không phải mọi CNI đều làm tất cả chức năng giống nhau hoặc sử dụng đúng một pool CIDR. Ví dụ CNI lấy địa chỉ trực tiếp từ subnet VPC khác với một CNI overlay cấp per-node `/24` từ một pool độc lập.

### 2.2. IPAM là gì?

**IP Address Management (IPAM)** quyết định mỗi Pod nhận địa chỉ nào và theo dõi việc phân bổ/thu hồi.

Một số mô hình:

- **Per-node PodCIDR:** controller phân bổ subnet con cho node, CNI cấp Pod IP trong subnet đó.
- **Cluster-wide CNI IP pool:** CNI quản lý phân bổ bằng resource/datastore riêng.
- **VPC-native allocation:** địa chỉ Pod được cấp từ subnet/secondary IP range của cloud network.
- **Nhiều interface:** Pod có interface chính từ CNI mặc định và interface phụ từ plugin khác, mỗi pool có phạm vi riêng.

`Node.spec.podCIDR` hoặc `.spec.podCIDRs` **có thể có giá trị hoặc không**, tùy mô hình cấp phát. Nếu trống, không kết luận Pod không có IP hoặc cluster không có mạng Pod.

### 2.3. Tầng Service không phải một card mạng vật lý riêng

ClusterIP thường là một **virtual destination**. Khi client gửi tới ClusterIP, dataplane của cluster áp dụng Service selection/translation để đi tới backend Pod IP phù hợp.

Tùy cluster, Service handling có thể thực hiện bằng:

- kube-proxy với iptables, IPVS hoặc chế độ được cấu hình.
- eBPF dataplane của CNI hoặc giải pháp thay thế kube-proxy.
- Cơ chế provider-managed khác tuân theo hợp đồng Service.

Không nên mặc định một ClusterIP xuất hiện trên NIC vật lý của node hoặc có thể ping được từ mọi mạng ngoài cluster.

---

## 3. Pod IP và Pod CIDR: phạm vi cấp phát thực tế

### 3.1. Pod IP thay đổi theo vòng đời Pod

Ví dụ:

```bash
kubectl get pods -A -o wide
```

Cột `IP` là địa chỉ Pod do hệ thống cấp. Khi một Pod bị thay bởi Deployment/Job controller, Pod mới có thể có **IP khác**, dù cùng nhãn `app=api`.

Vì vậy, application client nên dùng **Service/DNS** hoặc cơ chế discovery chuyên dụng, không hard-code Pod IP.

### 3.2. Pod CIDR không nhất thiết là một trường API duy nhất

Người vận hành hay gọi “Pod CIDR” cho **toàn bộ tập dải IP** CNI dành cho Pod. Nhưng cách biểu diễn có thể khác:

| Mô hình | Pod IP đến từ đâu? | Tín hiệu cần kiểm tra |
| --- | --- | --- |
| Controller cấp per-node PodCIDR | Một hoặc nhiều subnet con giao cho từng node | `Node.spec.podCIDR/podCIDRs`, controller flags |
| CNI có IP pools riêng | Pool do CNI quản lý theo CRD/config | Tài liệu và các công cụ CNI |
| Cloud VPC-native CNI | Subnet/secondary ranges trong VPC, gắn với NIC/ENI | Cloud subnet và CNI allocation |
| Dual-stack | IPv4 và IPv6 pool/phân bổ riêng | `podIPs`, node/CNI dual-stack support |

**Không tự suy Pod CIDR từ một vài Pod IP**: các địa chỉ quan sát chỉ chứng minh phần đã cấp, không chứng minh pool đầy đủ hoặc số địa chỉ còn lại.

### 3.3. Per-node CIDR là chia pool theo khối

Một ví dụ overlay:

```text
Cluster Pod pool: 10.244.0.0/16

Node worker-a: 10.244.1.0/24
Node worker-b: 10.244.2.0/24
Node worker-c: 10.244.3.0/24
```

Nếu controller/CNI đã dành mỗi node một `/24`, các Pod của node đó được cấp từ khối phù hợp. Đây là **ví dụ tính toán**, không phải định dạng bắt buộc của mọi CNI.

Trong trường hợp này:

- Một `/16` chứa **256 khối `/24`** theo phép chia địa chỉ.
- Mỗi `/24` có 256 địa chỉ IPv4 về mặt số học.
- Số Pod thực tế **không nhất thiết là 256 mỗi node** do network overhead, địa chỉ dự trữ, cách IPAM hoạt động, kubelet maxPods, giới hạn provider, NIC, node memory/CPU và chính sách hệ thống.
- Thiết kế phải có chỗ cho **node mới khi autoscale, node thay thế khi rollout nodepool và growth**.

### 3.4. Nếu CNI lấy Pod IP từ chính VPC subnet?

Đây là một ngoại lệ thực tế quan trọng đối với câu nói đơn giản “Pod subnet phải khác node subnet”.

Trong **VPC-native networking**, node và Pod có thể cùng thuộc **một kế hoạch địa chỉ VPC**, thậm chí dùng các subnet VPC hoặc những secondary ranges liên quan do cloud provider cấp. Khi đó:

- **VPC supernet bao trùm Pod IP** có thể là điều chủ đích và hợp lệ.
- Không được để **hai endpoint** cùng dùng một IP hoặc các pool cấp phát độc lập vô tình cấp trùng.
- Cloud provider/CNI phải quản lý subnet, secondary IP ranges, NIC limits và routes nhất quán.
- Bạn không nên cấu hình thêm một overlay Pod CIDR độc lập **trùng** với một mạng khác đã được định tuyến mà không có cơ chế xử lý.
- Service ClusterIP vẫn là chức năng khác với Pod IP allocation dù cùng cluster.

**Quy tắc chính xác:** Tránh chồng lấn **giữa các vùng địa chỉ được cấp phát hoặc cần định tuyến độc lập**; nhưng một subnet con nằm bên trong supernet VPC do cùng hệ thống IPAM quản lý có thể hoàn toàn đúng thiết kế. Phải xét **ownership và routing domain**, không chỉ so chuỗi CIDR.

---

## 4. Service CIDR và ClusterIP: địa chỉ ảo ổn định

Một Service kiểu ClusterIP:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Kubernetes cấp một ClusterIP từ dải Service CIDR thích hợp, ví dụ **giả định** `10.96.0.25`.

Lúc đó:

```text
api.demo.svc.cluster.local
         ↓ DNS
10.96.0.25:80  (ClusterIP)
         ↓ Service dataplane
10.244.1.10:8080 hoặc 10.244.2.10:8080 (backend Pod)
```

Service cần có EndpointSlice/backend phù hợp để chuyển traffic đúng nơi. Có ClusterIP nhưng không có backend Ready thì request vẫn có thể thất bại.

### 4.1. Service IP không phải Pod IP

| Vấn đề | Pod IP | ClusterIP |
| --- | --- | --- |
| Đối tượng sở hữu | Pod/network sandbox | Service |
| Nguồn cấp | CNI/IPAM/provider | Service IP allocator/API |
| Thay khi Pod bị thay? | Có thể thay | Thường giữ khi Service object còn |
| Dùng làm backend endpoint | Có | Là frontend ảo, không phải Pod backend |
| Được thấy ở đâu? | `pod.status.podIP/podIPs` | `service.spec.clusterIP/clusterIPs` |
| Định tuyến ngoài cluster | Tùy CNI/VPC/routes/NAT | Thường chỉ nội bộ cluster, không phải IP quảng bá ra Internet |
| Chỉ cần địa chỉ này là ứng dụng khỏe? | Không | Không |

### 4.2. Service CIDR được cấu hình ở đâu?

Tùy cách dựng cluster, API server có cấu hình dải ClusterIP, thường liên quan flag:

```text
kube-apiserver --service-cluster-ip-range=<CIDR>
```

Với kubeadm, cấu hình được cung cấp qua `networking.serviceSubnet` hoặc tùy chọn bootstrap tương ứng, rồi thể hiện trong cấu hình control plane.

Trong các phiên bản Kubernetes hỗ trợ API/allocator đa Service CIDR, có thể có tài nguyên **ServiceCIDR** và **IPAddress** để biểu diễn dải cấp phát. **Không tự kết luận cluster hỗ trợ mở rộng Service CIDR động**: kiểm tra version, feature, provider và kế hoạch nâng cấp.

### 4.3. Một số dải thường gặp chỉ là ví dụ, không phải mặc định toàn cầu

- `10.96.0.0/12` thường xuất hiện làm default Service subnet trong các ví dụ kubeadm.
- `10.244.0.0/16` thường thấy trong các tài liệu CNI overlay nhất định.
- `192.168.0.0/16` hoặc `172.16.0.0/16` có thể được dùng trong các hướng dẫn CNI khác.

**Không copy nguyên các dải phổ biến này vào môi trường thật** nếu hệ thống mạng công ty/VPN/cloud đã sử dụng hoặc route đến chúng. “Dải trong tutorial” không phải khuyến nghị dùng được trong mọi doanh nghiệp.

### 4.4. Ngoại lệ Service không có ClusterIP bình thường

- **Headless Service** dùng `clusterIP: None`; DNS có thể trả các endpoint Pod phù hợp thay vì một virtual ClusterIP.
- **ExternalName Service** ánh xạ DNS tới một tên khác và thông thường không cấp ClusterIP.
- Service `NodePort`/`LoadBalancer` thường vẫn có ClusterIP cùng các bề mặt truy cập bổ sung; địa chỉ load balancer do provider cấp **không phải** một địa chỉ lấy từ Service CIDR.

Đừng tính mỗi Service object đều tiêu thụ chính xác một ClusterIP trong mọi trường hợp; dual-stack và các loại Service khác nhau có semantics riêng.

### 4.5. DNS Service thường nằm trong dải Service IP

Pod thường được cấu hình resolver để gọi DNS service của cluster. Địa chỉ `kube-dns`/CoreDNS thường là **ClusterIP**:

```bash
kubectl -n kube-system get service kube-dns -o wide
```

Tên Service có thể khác theo provider. Nếu cài **NodeLocal DNSCache**, Pod có thể dùng địa chỉ local resolver khác với ClusterIP. Vì thế đọc `/etc/resolv.conf` trong một Pod để thấy DNS resolver thật, nhưng không suy từ đó rằng toàn bộ Service CIDR là dải chứa resolver đó.

---

## 5. Node subnet, VPC, VPN và đường mạng bên ngoài

### 5.1. Node IP là địa chỉ hạ tầng

Node có thể có:

```text
worker-a InternalIP = 10.40.1.11
worker-b InternalIP = 10.40.2.12
```

Những IP này thường đến từ VPC subnet, VLAN, bare-metal network hoặc provider. Node dùng chúng cho control-plane communication, tunnels, NodePort hoặc các đường định tuyến hạ tầng khác tùy kiến trúc.

Kiểm tra:

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.addresses[*]}{.type}{"="}{.address}{" "}{end}{"\n"}{end}'
```

Cột `INTERNAL-IP` không nói đủ subnet mask/VPC route table. Thông tin đó cần từ tài liệu cloud/networking hoặc quyền xem subnet, không tự đoán chỉ từ hai Node IP.

### 5.2. Mạng bên ngoài có thể dùng cùng private RFC1918 ranges

Ba dải địa chỉ IPv4 private phổ biến:

| Dải RFC1918 | Kích thước | Dễ gặp ở đâu? |
| --- | --- | --- |
| `10.0.0.0/8` | 16.777.216 địa chỉ | Doanh nghiệp/VPC lớn |
| `172.16.0.0/12` | 1.048.576 địa chỉ | VPC, container hoặc datacenter |
| `192.168.0.0/16` | 65.536 địa chỉ | Mạng gia đình, chi nhánh, VPN |

Các dải private **không được tự động coi là chưa ai dùng**. Hệ thống on-prem, VPN site-to-site, peering, công cụ developer và các cluster khác có thể cùng sử dụng một phần. Mạng `100.64.0.0/10` thuộc shared address space theo RFC6598, **không phải RFC1918**; việc dùng nó cần hiểu đầy đủ route/NAT và provider constraints.

### 5.3. Ví dụ kế hoạch phân vùng rõ ràng

| Miền chức năng | Dải ví dụ | Ghi chú |
| --- | --- | --- |
| Office network | `10.20.0.0/16` | Máy nhân viên và hệ thống nội bộ |
| VPN users | `10.30.0.0/16` | VPN pool |
| Kubernetes node VPC | `10.40.0.0/16` | Gồm các subnet node như `10.40.1.0/24` |
| Cluster A Pod overlay | `10.244.0.0/16` | CNI cấp Pod IP |
| Cluster A Service pool | `10.96.0.0/16` | ClusterIP |
| Cluster B Pod overlay | `10.245.0.0/16` | Tránh trùng nếu muốn Pod routes liên cụm |
| On-prem database network | `172.20.0.0/16` | Dải thật cần routing tới |
| Partner network | `192.168.200.0/24` | Có thể qua site-to-site VPN |

Những dải trên không chồng lấn **với nhau** theo CIDR, nhưng chỉ là phương án giả định. Trước khi áp dụng phải đối chiếu **toàn bộ inventory**, các aggregate routes như `10.0.0.0/8`, các kế hoạch tăng trưởng và các dải provider đã được cấp phát. Nếu tổ chức quảng bá một route tổng hợp bao phủ dải Pod/Service, cần có **ủy quyền địa chỉ và thiết kế route chi tiết**; không được tự cho rằng dải con chưa ai dùng.

---

## 6. Hiểu CIDR: prefix length quyết định dung lượng

**CIDR (Classless Inter-Domain Routing)** dùng dạng:

```text
IPv4-network / prefix-length
```

Ví dụ `10.244.0.0/16`.

IPv4 có 32 bit. Với prefix `/n`, số địa chỉ IPv4 trong toàn dải là:

\[
N = 2^{32-n}
\]

### 6.1. Bảng một số CIDR

| CIDR prefix | Địa chỉ IPv4 trong dải | Ví dụ |
| --- | ---: | --- |
| `/8` | 16.777.216 | `10.0.0.0/8` |
| `/12` | 1.048.576 | `10.96.0.0/12` |
| `/16` | 65.536 | `10.244.0.0/16` |
| `/18` | 16.384 | `10.244.0.0/18` |
| `/20` | 4.096 | `10.244.16.0/20` |
| `/22` | 1.024 | `10.244.20.0/22` |
| `/24` | 256 | `10.244.1.0/24` |
| `/26` | 64 | `10.244.1.64/26` |
| `/28` | 16 | `10.244.1.0/28` |

Đây là **số địa chỉ toán học**, không phải số Pod hoặc Service thực dùng được. Network/broadcast, cloud reserved addresses, IPAM bookkeeping, maxPods và cơ chế plugin ảnh hưởng số lượng cấp phát thực.

### 6.2. Xác định khoảng địa chỉ cụ thể

```text
10.96.0.0/16
  từ 10.96.0.0
  đến 10.96.255.255

10.96.0.0/12
  từ 10.96.0.0
  đến 10.111.255.255

10.244.1.0/24
  từ 10.244.1.0
  đến 10.244.1.255
```

Với `/12`, không phải chỉ octet thứ ba thay đổi: tiền tố 12 bit gồm toàn bộ octet thứ nhất và bốn bit của octet thứ hai.

### 6.3. `/16` phân được bao nhiêu `/24`?

Số subnet con:

\[
2^{24-16}=256
\]

Ví dụ:

```text
10.244.0.0/16
  ├── 10.244.0.0/24
  ├── 10.244.1.0/24
  ├── ...
  └── 10.244.255.0/24
```

Nếu IPAM dành **một `/24` mỗi node**, về mặt số học pool `/16` đủ 256 khối. Nhưng không được dùng 256 làm cam kết cluster hỗ trợ 256 nodes vì còn node replacement, reservation, CNI allocation behavior, dual-stack và tài nguyên thật.

### 6.4. Bài toán capacity 200 nodes

Giả sử:

```text
Node hiện tại:        120
Node dự kiến 2 năm:   200
Per-node block:       /24
```

Số khối `/24` cần ít nhất 200, chưa tính autoscaler surge và spare blocks. Một pool `/16` có 256 khối, còn **56 khối** về số học sau khi cấp 200 khối.

Nếu kế hoạch tăng tới 300 nodes, `/16` với `/24` mỗi node sẽ không đủ số khối. Một `/15` có **512 khối `/24`** về mặt toán học, nhưng phải được IPAM/CNI/cluster hỗ trợ đúng và không xung đột với mạng ngoài.

**Không tăng pool bằng cách tự sửa một flag rồi mong các Pod cũ được đánh lại IP.** Thay đổi address space của cluster đang chạy là vấn đề vận hành phức tạp hơn.

---

## 7. Chồng lấn CIDR được hiểu chính xác như thế nào?

Hai CIDR cùng họ IP chồng lấn nếu tồn tại **ít nhất một địa chỉ** thuộc cả hai. Một dải con nằm trọn trong dải cha cũng là *overlap* theo toán học.

Ví dụ:

```text
10.96.0.0/16
10.96.8.0/21
```

Dải `/21` nằm trong `/16`, nên chúng chồng lấn.

Ví dụ không chồng lấn:

```text
10.244.0.0/16
10.245.0.0/16
```

Hai dải không có IP chung.

### 7.1. Overlap hợp lệ do cấu trúc địa chỉ phân cấp

Đây là cấu trúc **hợp lệ** khi cùng một tổ chức quản lý:

```text
VPC:           10.40.0.0/16
Node subnet A: 10.40.1.0/24
Node subnet B: 10.40.2.0/24
```

Node subnet A nằm trong VPC supernet — đó là **phân hoạch chủ đích**, không phải xung đột. Hai node subnets A/B không trùng nhau, và IPAM không cấp cùng một host IP cho hai endpoint.

Tương tự, trong môi trường cloud VPC-native, Pod secondary ranges có thể nằm trong một supernet VPC được quản lý. Việc một parent CIDR và subnet con chồng lên nhau **không** là lỗi.

### 7.2. Overlap nguy hiểm do hai miền cấp phát độc lập

Ví dụ:

```text
Cluster Service CIDR: 10.96.0.0/16
On-prem database:     10.96.8.0/24
```

Nếu Pod gọi `10.96.8.20` để truy cập database, một số cách xử lý Service dataplane/routing có thể dẫn đến xung đột đích. **Không có bảo đảm traffic sẽ đi tới DB thật** chỉ vì route tới on-prem tồn tại.

Hoặc:

```text
Cluster Pod overlay: 10.244.0.0/16
VPN client pool:     10.244.20.0/24
```

Nếu hai miền được kết nối, có thể không phân biệt được một địa chỉ là Pod hay VPN client nếu không có thiết kế NAT/VRF/translation. Một lệnh ping thành công ở một hướng không chứng minh mọi luồng hai chiều được định tuyến đúng.

### 7.3. Ba dạng lỗi địa chỉ cần phân biệt

| Dạng | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Hai pool khác chức năng dùng IP chung** | Service CIDR bao phủ một Pod pool riêng | Xung đột đích/định tuyến/dataplane |
| **Pool cluster trùng mạng ngoài đã route** | Pod CIDR trùng VPN/on-prem | Không liên thông đúng, return path không rõ |
| **Hai cluster có dải Pod trùng khi interconnect** | Cluster A/B đều dùng `10.244.0.0/16` | Không định tuyến trực tiếp Pod-to-Pod một cách không mơ hồ |

Có những kiến trúc dùng NAT, VRF hoặc overlay để chủ động cách ly các không gian địa chỉ trùng. Điều đó có thể hợp lệ **nếu các mạng không bị nhìn như cùng một routing domain và có translation rõ ràng**. Nhưng không được nhầm tình huống có chủ đích này với “overlap không bao giờ gây hại”.

### 7.4. Longest-prefix match không phải thuốc chữa mọi overlap

Trong định tuyến IP thông thường, route có prefix cụ thể hơn thường được ưu tiên. Nhưng:

- Service dataplane có thể intercept ClusterIP trước/ngoài logic chọn route thông thường.
- Một route `/24` cụ thể hơn có thể làm traffic tới Pod CIDR khác bị kéo nhầm.
- Return path có thể khác forward path.
- NAT có thể che source IP và làm kiểm tra một hướng thành công, nhưng hai hướng không tương thích.
- Policy, VPN client routing và split tunneling cũng ảnh hưởng.

**Không sửa overlap bằng cách thêm static routes tùy tiện** khi chưa phân tích toàn bộ dataplane và đường phản hồi.

---

## 8. Ba đường đi gói tin phải kiểm tra riêng

### 8.1. Pod → Pod cùng node

```text
Pod A: 10.244.1.10
        |
        | veth / local networking
        v
Pod B: 10.244.1.11
```

Đường đi cụ thể tùy CNI, bridge/veth/eBPF và network policies. Không nhất thiết qua một tunnel giữa hai node vì hai Pod cùng node.

### 8.2. Pod → Pod khác node

```text
Pod A: 10.244.1.10 / worker-a
        |
        | CNI route / encapsulation / routed VPC network
        v
Pod B: 10.244.2.10 / worker-b
```

Các triển khai phổ biến có thể dùng:

- **Overlay encapsulation:** VXLAN/Geneve hoặc tunnel khác qua mạng node.
- **Routed/native networking:** route BGP, cloud routes hoặc native VPC Pod IP.
- **eBPF dataplane:** tối ưu forwarding/policy, kết hợp tunneling hoặc native routing.

**Không mặc định cluster dùng VXLAN**. CNI có thể thay đổi path trong cùng một sản phẩm theo cấu hình cluster.

### 8.3. Pod → Service → Pod backend

```text
Pod client
   |
   | DNS: api.demo.svc → 10.96.0.25
   v
Virtual ClusterIP: 10.96.0.25:80
   |
   | Service handling: chọn backend
   v
Pod backend: 10.244.2.10:8080
```

Dataplane có thể áp dụng address translation hoặc forwarding đặc thù. Điều quan trọng là Service CIDR phục vụ **virtual frontend**, còn Pod CIDR phục vụ **backend endpoints**.

### 8.4. Pod → mạng ngoài

```mermaid
flowchart LR
    POD["Pod 10.244.1.10"] --> CNI["CNI routing / egress policy"]
    CNI --> NODE["Node 10.40.1.11"]
    NODE --> NAT{"SNAT/masquerade?"}
    NAT -->|"Có"| OUT1["External sees node/egress IP"]
    NAT -->|"Không"| ROUTE["External needs route back to Pod CIDR"]
    ROUTE --> OUT2["On-prem / VPN / public destination"]
    OUT1 --> OUT2
```

Các phương án:

- **SNAT/masquerade:** bên ngoài thấy node IP hoặc egress gateway IP, không nhất thiết thấy Pod IP.
- **No SNAT, routed Pod CIDR:** mạng ngoài cần biết **route return** tới Pod IP.
- **Cloud native Pod IP:** Pod IP có thể được route trực tiếp trong VPC theo cơ chế provider.

Điều tra kết nối phải xem **source address mà đích thật sự nhìn thấy**. Một firewall chỉ mở cho node subnet sẽ không tự cho phép traffic giữ nguyên Pod source nếu thiết kế không dùng SNAT.

### 8.5. Vì sao overlap ảnh hưởng mỗi đường khác nhau?

| Luồng | Conflict thường thấy |
| --- | --- |
| Pod → Pod | Hai Pod/cluster có địa chỉ trùng hoặc route tới sai node |
| Pod → Service | ClusterIP nằm trong dải đích ngoài được cần truy cập |
| Pod → external | Đích ngoài trùng Pod CIDR hoặc return route không biết Pod range |
| External → Pod | Mạng ngoài không route được Pod CIDR hoặc đang có mạng trùng |
| External → Service LoadBalancer | LB IP, routes/firewall/NAT, đôi khi Service CIDR không trực tiếp tham gia |
| DNS lookup | DNS resolver unreachable hoặc domain bị giải sai; có thể không liên quan CIDR |

Chẩn đoán từ **đường đi thực tế**, không cố tìm một lỗi duy nhất cho mọi loại kết nối.

---

## 9. CNI overlay và VPC-native: hai chiến lược địa chỉ khác nhau

### 9.1. Overlay với pool Pod độc lập

Ví dụ:

```text
Node underlay: 10.40.0.0/16
Pod overlay:   10.244.0.0/16
Service CIDR:  10.96.0.0/16
```

Ưu điểm/đặc điểm:

- CNI cấp Pod IP từ pool riêng.
- Node-to-node traffic có thể dùng tunnel encapsulation qua mạng hạ tầng.
- Có thể tách logic Pod addressing khỏi subnet node.
- Cần quan tâm MTU sau encapsulation, routes, firewalls và chính sách NAT egress.

Trong mô hình này, **không nên** để overlay Pod pool trùng một network đã route trong corporate/VPN nếu có nhu cầu liên thông.

### 9.2. Native routed hoặc VPC-native

Ví dụ khái niệm:

```text
VPC address plan: 10.40.0.0/16

Node A primary IP: 10.40.1.11
Pod A IP:          10.40.3.21
Pod B IP:          10.40.3.22
```

Các IP trên có thể được cloud CNI cấp từ những subnet/secondary ranges hợp lệ trong VPC. Cần tính:

- Subnet usable addresses sau địa chỉ provider dự trữ.
- NIC/ENI secondary IP capacity hoặc prefix delegation.
- Max Pods per node và khả năng scale node pools.
- Route tables, security groups, firewall và network policy.
- Egress SNAT và địa chỉ client ngoài nhìn thấy.
- Secondary CIDR/range khi mở rộng hạ tầng.

**Không tạo một overlay `10.40.0.0/16` thứ hai** chồng lên VPC IPAM đã dùng, trừ khi kiến trúc/CNI chủ động quản lý đúng cách. Sự khác biệt là **cùng một hệ phân bổ** hay **hai hệ phân bổ cạnh tranh**.

### 9.3. Bảng so sánh

| Câu hỏi | Overlay Pod pool | VPC-native Pod IP |
| --- | --- | --- |
| Pod IP thường từ đâu? | Pool logic của CNI | Cloud subnet/VPC secondary ranges |
| Pod IP có thể cùng supernet VPC? | Không cần | Có, thường là chủ đích |
| Underlay routes cần nhìn thấy từng Pod IP? | Có thể không, tunnel chở traffic | Thường phụ thuộc VPC routing |
| Mối quan tâm capacity chính | Pod pool, per-node blocks, CNI IPAM | Subnet IP, NIC prefixes/ENI, node pool |
| MTU | Encapsulation có thể giảm payload MTU | Tùy underlay/provider |
| Egress SNAT | Tùy CNI/IP masquerade | Tùy CNI/cloud route/policy |
| Kiểm tra `Node.spec.podCIDR` | Có thể hữu ích | Có thể trống hoặc không phản ánh pool thật |

Không chọn kiến trúc chỉ vì “overlay dễ tránh IP conflict”; khi nối VPN hoặc cluster khác, overlay CIDR vẫn phải được quy hoạch nếu sẽ xuất hiện trong đường định tuyến.

---

## 10. Quy hoạch trước khi tạo cluster

Một bảng IP plan tốt tối thiểu nên có:

| Thuộc tính | Cần ghi |
| --- | --- |
| Cluster/environment | `dev`, `staging`, `production`, region/zone |
| CNI/IPAM | Tên, mode, pool owner, network model |
| Node subnet/VPC | CIDR, parent/supernet, cloud resource, router owner |
| Pod pool(s) | IPv4/IPv6, cách chia per-node và khả năng mở rộng |
| Service pool(s) | IPv4/IPv6 ClusterIP, DNS Service IP và allocator |
| Egress source IP | Node IP, NAT gateway, egress gateway hay Pod IP |
| External dependencies | On-prem DB, VPN, office, peering, partner, CI runners |
| Multi-cluster routes | CIDRs advertised, translation/VRF khi dùng |
| Capacity | Số node/Pod/Service hiện tại, peak HPA và headroom |
| Operations | Người chịu trách nhiệm IPAM, cách monitor exhaustion/overlap |
| Lifecycle | Khi scale hoặc migration, có phải rebuild cluster không? |

### 10.1. Ưu tiên inventory thay vì đoán dải “trống”

Trước khi chọn CIDR:

1. Lấy danh sách VPC/subnets hiện hữu, secondary IP ranges và CIDR cloud đã cấp.
2. Lấy route tables, BGP prefixes, VPN site-to-site và network advertisements liên quan.
3. Lấy IP plan on-prem, văn phòng, CI/CD runners, partner networks.
4. Lấy Pod/Service pools của cluster khác cần kết nối.
5. Kiểm tra các **aggregate prefixes** chứa những pool mới.
6. Đề xuất dải mới có ownership, tên và kế hoạch tương lai.
7. Xin xác nhận từ network/platform owners.
8. Kiểm thử reachability hai chiều và route return trong staging.

Không có inventory đáng tin, chọn một RFC1918 range bất kỳ chỉ là **đánh cược vào may mắn**.

### 10.2. Đặt headroom theo growth

Giả sử kế hoạch:

```text
Node hiện tại:       80
Node peak tương lai: 180
Replacement/surge:  20
Per-node pool:      /24
```

Tối thiểu cần dự trù khoảng **200 khối `/24`** theo mô hình cấp phát này. Một `/16` có 256 khối nên còn khoảng 56 blocks dự phòng về số học, chưa xét IPAM reservations và đặc điểm CNI.

Nếu số node có thể lên 400, cần pool lớn hơn hoặc thiết kế IPAM khác; không chỉ nâng `maxPods` để tăng số địa chỉ có trong một CIDR.

### 10.3. Service pool không lấy size theo số Pod

Nếu một ứng dụng có 500 Pods nhưng chỉ một Service, nó thường tiêu thụ **một ClusterIP** cho họ IPv4 (nếu là Service ClusterIP thông thường). Ngược lại, hàng chục nghìn Services có thể tiêu thụ nhiều Service IP dù số Pod tương đối nhỏ.

Dự trù Service CIDR theo **số Service/ClusterIP**, dual-stack, reserved addresses, mở rộng namespace/service count và tính năng API của cluster.

### 10.4. Tách subnet allocation khỏi routing ownership

Một dải có thể được cấp trong IPAM mà vẫn bị route của một hệ thống khác che phủ. IP plan phải ghi **ai quảng bá dải đó**, qua kết nối nào, và source/destination thực sự được NAT hay giữ nguyên.

Trong môi trường có cùng `10.0.0.0/8` làm route tổng hợp giữa các site, việc đặt Pod pool `10.244.0.0/16` cần được tổ chức **dành riêng một dải con và triển khai route tương ứng**, không thể chỉ đối chiếu vài subnet `/24` rồi kết luận an toàn.

---

## 11. Tham số bootstrap liên quan tới Pod CIDR và Service CIDR

### 11.1. kubeadm và bootstrap flags

Trong môi trường kubeadm, có thể gặp:

```yaml
apiVersion: kubeadm.k8s.io/v1beta4
kind: ClusterConfiguration
networking:
  podSubnet: 10.244.0.0/16
  serviceSubnet: 10.96.0.0/16
  dnsDomain: cluster.local
```

Đây là **trích đoạn cấu hình minh họa** cho một phiên bản API kubeadm phù hợp, không phải khuyến nghị dùng các dải này hay một file có thể apply bằng `kubectl`.

Các tùy chọn CLI tương đương trong nhiều hướng dẫn:

```text
kubeadm init --pod-network-cidr=<POD_CIDR> \
             --service-cidr=<SERVICE_CIDR>
```

Dòng trên là **mẫu cú pháp**, không phải lệnh yêu cầu thực thi. Không chạy `kubeadm init` trên một cluster đang hoạt động để “đổi dải” hoặc tái khởi tạo control plane.

### 11.2. API server, controller manager và CNI phải đồng thuận

Các thành phần liên quan có thể dùng cấu hình:

| Thành phần | Tùy chọn/tài nguyên thường gặp | Ý nghĩa |
| --- | --- | --- |
| kube-apiserver | `--service-cluster-ip-range` | Service ClusterIP allocation range |
| kube-controller-manager | `--cluster-cidr`, `--allocate-node-cidrs` và node mask flags khi dùng | Phân bổ Pod CIDR cho node trong một số mô hình |
| CNI/IPAM | Pool config, mode, CRDs/provider settings | Thực tế cấp Pod IP và cấu hình routes |
| CoreDNS/kube-dns | Service ClusterIP hoặc DNS setup | Resolver của Pod |
| kube-proxy/eBPF dataplane | Service IPs/backends và traffic rules | Xử lý lưu lượng tới virtual Service IP |
| Cloud provider networking | VPC/subnets, secondary ranges, routes | Địa chỉ node/Pod native và liên thông ngoài |

**Không có một flag chung bảo đảm thay đổi tất cả lớp.** Ví dụ controller-manager gán node PodCIDR nhưng CNI lại dùng pool khác có thể dẫn đến sai route hoặc Pod không truy cập được, tùy CNI.

### 11.3. Managed Kubernetes không nhất thiết cho sửa những flags này

Ở managed cluster, provider có thể ẩn apiserver flags và quản lý Pod/Service CIDRs qua API tạo cluster, subnet config hoặc CNI addon. Cách thay CIDR và khả năng mở rộng Service IP range phụ thuộc sản phẩm/phiên bản.

Không suy từ tài liệu kubeadm rằng người dùng managed Kubernetes có thể SSH vào control plane và sửa `--service-cluster-ip-range`.

### 11.4. Đổi CIDR sau khi cluster đã chạy?

Thường là **thay đổi có rủi ro cao**:

- Pod IP cũ và Pod IP mới có thể cùng tồn tại.
- Node PodCIDR assignments, CNI IPAM/routes và policies cần đồng bộ.
- Service IP hiện tại có thể được tham chiếu bởi nhiều Pods, CoreDNS, app configs, firewall hoặc external clients.
- Service `spec.clusterIP` phần lớn không thể đổi tùy ý trên Service hiện hữu.
- ClusterIP mới/allocator khác có thể xung đột với những Service cũ.
- Multi-cluster routes và NAT rules phải được cập nhật có kiểm thử.

Một số API mới hỗ trợ quản lý nhiều Service CIDR theo quy tắc riêng, nhưng **không** có nghĩa mọi cluster đều có thể đổi toàn bộ Service IP range tại chỗ mà không downtime. Nếu dải đã sai, cân nhắc **cluster migration / blue-green cluster**, không tự patch flags khi chưa có runbook được phê duyệt.

---

## 12. Dual-stack IPv4/IPv6: phải quy hoạch hai họ địa chỉ

Một cluster dual-stack có thể cấp Pod và Service IP cho cả IPv4 lẫn IPv6 khi control plane, CNI và provider hỗ trợ.

Ví dụ biểu diễn:

```text
Pod IPv4 pool:      10.244.0.0/16
Pod IPv6 pool:      fd12:3456:789a:1::/64
Service IPv4 pool:  10.96.0.0/16
Service IPv6 pool:  fd12:3456:789a:2::/112
```

Đây là **dải minh họa riêng**, không phải prefix được cấp cho tổ chức hoặc cấu hình chắc chắn được mọi CNI hỗ trợ. IPv6 prefix sizes và số subnet thực phải theo yêu cầu provider/CNI. Không copy một `/112` làm Service pool nếu API/provider không hỗ trợ cấu trúc đó.

### 12.1. `clusterIPs`, `ipFamilies` và policy

Một Service dual-stack có thể có cấu trúc:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: demo
spec:
  ipFamilyPolicy: PreferDualStack
  ipFamilies:
    - IPv4
    - IPv6
  selector:
    app: api
  ports:
    - port: 80
      targetPort: 8080
```

Khi cluster hỗ trợ dual-stack và policy được thỏa, API có thể cấp IPv4 và IPv6 ClusterIP. **Không** assume mọi cluster có IPv6 hoặc policy sẽ luôn tạo hai địa chỉ nếu không được hỗ trợ. Cần kiểm tra `spec.clusterIPs`, `ipFamilies`, endpoints và Pod addresses thực tế.

### 12.2. Overlap chỉ so giữa cùng IP family

IPv4 CIDR và IPv6 CIDR không overlap nhau theo toán học vì khác họ địa chỉ. Nhưng hai IPv6 ULA prefixes được cấp độc lập vẫn có thể xung đột khi kết nối networks.

IPv6 có address space lớn, nhưng vẫn cần:

- Prefix ownership và quy ước region/cluster.
- Routing/security groups/firewall cho IPv6.
- MTU, ICMPv6 và DNS AAAA.
- Dual-stack service exposure, NAT64/DNS64 nếu thiết kế cần.
- Kiểm thử client chọn IPv6 và return path thật.

**Dual-stack không tự chữa lỗi IPv4 CIDR overlap**: client vẫn có thể đi qua IPv4 nếu DNS/application chọn IPv4, còn IPv6 path cũng phải được bảo vệ.

---

## 13. Multi-cluster, VPN, peering và dịch vụ ngoài cluster

### 13.1. Hai cluster dùng cùng Pod CIDR khi hoàn toàn cách ly

Nếu Cluster A và Cluster B **không có đường route Pod-to-Pod** và mỗi bên có Service/DNS riêng, chúng có thể dùng dải Pod IP giống nhau trong hai **routing domains cô lập**, miễn các đường truy cập bên ngoài được thiết kế không mơ hồ.

Nhưng khi muốn:

- Dùng service mesh multi-cluster với direct Pod routing.
- Peering VPC giữa cluster.
- Kết nối VPN để Pod gọi trực tiếp Pod cluster khác.
- Quảng bá Pod CIDR qua BGP.
- Đưa workload sang cluster khác mà vẫn giữ routing giữa hai bên.

thì dải Pod CIDR trùng nhau có thể gây xung đột. **Đừng chỉ quy hoạch mỗi cluster riêng lẻ** nếu roadmap có liên thông.

### 13.2. Service CIDR có cần unique giữa các cluster?

Nếu Service IP hoàn toàn nội bộ từng cluster, việc dùng cùng dải Service CIDR có thể xảy ra trong các cluster độc lập. Nhưng nếu muốn route/resolve hoặc forward **Service IP trực tiếp qua liên kết multi-cluster**, overlap là một rủi ro lớn.

Mô hình multi-cluster Service có thể dùng DNS/service import và translation riêng để ánh xạ frontend ở mỗi cluster, nhưng phải tuân theo sản phẩm cụ thể. **Một Service CIDR giống nhau không tự tạo kết nối multi-cluster**.

Đối với hệ thống có nhu cầu liên thông hoặc shared VPN, **ưu tiên cấp dải không trùng theo IP plan toàn tổ chức** trừ khi mạng được chủ đích thiết kế cách ly/translation.

### 13.3. VPN từ laptop có thể xung đột với Pod hoặc Service CIDR

Ví dụ laptop kết nối VPN nhận route:

```text
10.96.0.0/16 → corporate VPN
```

Trong cluster, Service IP cũng thuộc `10.96.0.0/16`. Nếu nhân viên kết nối qua tunnel/port-forward/proxy, tùy đường đi có thể phát sinh xung đột đích. Một ứng dụng trong Pod dùng `10.96.8.10` như đích corporate có thể bị Service handling hoặc route khác ảnh hưởng.

Không tự sửa bằng cách thêm host route trên laptop mà bỏ qua nguồn xung đột trong cluster. Phải xác định traffic thực sự đi từ laptop, node hay Pod, và control plane dataplane xử lý ở đâu.

### 13.4. Egress NAT có giải quyết mọi conflict?

Không. SNAT có thể che source Pod IP khi gọi external, nhưng:

- Không sửa conflict **destination IP** khi một đích ngoài trùng Service/Pod pool.
- Không bảo đảm external-to-Pod return traffic nếu có direct connectivity.
- Không giải quyết uniqueness giữa hai Pod networks cần định tuyến trực tiếp.
- Có thể làm audit/firewall chỉ thấy egress gateway IP thay vì Pod.
- Không tự sửa lỗi DNS hoặc NetworkPolicy.

NAT/VRF/translation có thể là **kiến trúc hợp lệ** khi có yêu cầu, nhưng phải được tài liệu hóa và kiểm thử hai chiều.

---

## 14. Lab A — Khảo sát thực tế Pod IP, node IP và ClusterIP

> **Phạm vi an toàn:** Bắt đầu bằng các lệnh **chỉ đọc**. Bạn không cần truy cập trực tiếp host network hoặc thay CNI config. Các lệnh liên quan node/kube-system có thể bị RBAC hạn chế; nếu không có quyền, ghi nhận hạn chế thay vì vượt chính sách.

### 14.1. Kiểm tra context và quyền

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i list nodes
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list services --all-namespaces
kubectl auth can-i list endpointslices.discovery.k8s.io --all-namespaces
```

Đừng chạy các lệnh `apply`, `patch`, `delete` lên cluster production khi chưa xác nhận cluster/namespace.

### 14.2. Xem Pod và node addresses

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

Lấy nhiều Pod IP nếu cluster hỗ trợ dual-stack:

```bash
kubectl get pods -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,POD:.metadata.name,NODE:.spec.nodeName,PRIMARY_IP:.status.podIP,POD_IPS:.status.podIPs[*].ip'
```

Nếu `.status.podIPs` chưa có hoặc trống ở một Pod, kiểm tra trạng thái Pod và API version trước khi kết luận dual-stack bị lỗi.

### 14.3. Xem per-node Pod CIDR nếu có

```bash
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,POD_CIDR:.spec.podCIDR,POD_CIDRS:.spec.podCIDRs'
```

Giá trị ví dụ:

```text
NODE       POD_CIDR        POD_CIDRS
worker-a   10.244.1.0/24   [10.244.1.0/24]
worker-b   10.244.2.0/24   [10.244.2.0/24]
```

Đây là output **minh họa**, không phải giá trị quan sát thật. Nếu trường rỗng trên VPC-native hoặc CNI tự quản IPAM, hãy tra configuration của CNI/provider theo quyền được cấp, không suy ra network không có Pod pool.

### 14.4. Xem Service ClusterIP

```bash
kubectl get services -A -o wide

kubectl get services -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,TYPE:.spec.type,CLUSTER_IP:.spec.clusterIP,CLUSTER_IPS:.spec.clusterIPs'
```

Kết quả có thể gồm:

```text
default      kubernetes       ClusterIP     10.96.0.1
kube-system  kube-dns         ClusterIP     10.96.0.10
```

Những IP trên chỉ là ví dụ. Đừng mặc định DNS luôn `10.96.0.10` hoặc Service allocator luôn dùng `10.96.0.0/12`.

### 14.5. Đọc ServiceCIDR API nếu cluster hỗ trợ

Khả năng khám phá resource:

```bash
kubectl api-resources | grep -i servicecidr
```

Nếu API resource `servicecidrs.networking.k8s.io` có mặt và RBAC cho phép:

```bash
kubectl get servicecidrs.networking.k8s.io
kubectl get servicecidrs.networking.k8s.io -o yaml
```

Nếu resource không tồn tại, đó có thể là khác biệt version/feature/provider, **không** có nghĩa cluster không có Service CIDR. Dùng tài liệu cluster bootstrap/provider được network/platform team xác nhận.

### 14.6. Đọc ClusterIP của Service `kubernetes`

```bash
kubectl -n default get service kubernetes -o wide

kubectl -n default get service kubernetes \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Service `kubernetes` thường được tạo mặc định để cung cấp API server endpoint nội bộ. Nó là một ví dụ tốt về Service IP, nhưng **không** thể dùng IP đó một mình để suy ra prefix và toàn bộ range allocator.

### 14.7. Kết luận được và chưa kết luận được

Sau các lệnh trên, bạn có thể biết:

- Pod đang nhận địa chỉ nào và nằm trên node nào.
- Node đang công bố InternalIP/ExternalIP nào.
- Service nào có virtual ClusterIP hoặc headless.
- Một số node có per-node PodCIDR hay không.
- Cluster có phơi bày ServiceCIDR resource hay không.

Bạn **chưa** biết chắc:

- Tất cả IP pools CNI thực dùng và các khối chưa cấp phát.
- Toàn bộ route tables/VPC/firewall của hạ tầng.
- Lưu lượng Pod egress có SNAT hay giữ nguyên IP.
- Có CIDR nào overlap mạng partner/VPN chưa được liệt kê.
- Khả năng thêm Node/Pod/Service theo hạn ngạch provider.

Muốn kết luận network plan, cần kết hợp Kubernetes API với **inventory do network/platform owner quản lý**.

---

## 15. Lab B — Tạo Pod/Service nhỏ để quan sát các lớp địa chỉ

> **Chỉ chạy trên cluster thử nghiệm.** Manifest tạo một Namespace, Deployment NGINX hai replicas và ClusterIP Service. Nó không tạo hay sửa CIDR/node/CNI. Nếu cluster có admission yêu cầu non-root hoặc registry nội bộ, thay bằng image được phê duyệt và giữ nguyên ý tưởng thực hành.

### 15.1. Kiểm tra quyền và tạo namespace

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n network-cidr-lab
kubectl auth can-i create services -n network-cidr-lab
kubectl auth can-i create pods -n network-cidr-lab

kubectl create namespace network-cidr-lab
```

Nếu namespace đã tồn tại và không rõ ai sở hữu, **không dùng lại rồi xóa**; chọn namespace lab khác được cấp quyền và thay tên trong manifest/lệnh.

### 15.2. File `network-cidr-demo.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cidr-web
  namespace: network-cidr-lab
  labels:
    app: cidr-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cidr-web
  template:
    metadata:
      labels:
        app: cidr-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: cidr-web
  namespace: network-cidr-lab
spec:
  type: ClusterIP
  selector:
    app: cidr-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Service không khai báo `spec.clusterIP` nên Kubernetes allocator chọn ClusterIP thích hợp. Không hard-code một IP Service giả vào file lab: cách cấp IP phải theo pool cluster thật.

### 15.3. Dry-run và apply

```bash
kubectl apply --dry-run=client -f network-cidr-demo.yaml
kubectl apply --dry-run=server -f network-cidr-demo.yaml
kubectl apply -f network-cidr-demo.yaml

kubectl -n network-cidr-lab rollout status \
  deployment/cidr-web --timeout=180s

kubectl -n network-cidr-lab get deployments,pods,services -o wide
```

Nếu Pod không Ready, xem `describe pod`, Pod Events và image pull policy; không mặc định là lỗi CIDR chỉ vì bài học đang nói về mạng.

### 15.4. Đọc Pod IP, node IP và Service IP

```bash
kubectl -n network-cidr-lab get pods -l app=cidr-web -o wide

kubectl -n network-cidr-lab get service cidr-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'

kubectl -n network-cidr-lab get service cidr-web \
  -o jsonpath='{.spec.clusterIPs}{"\n"}'

kubectl get nodes -o wide
```

Hãy lập bảng quan sát:

| Resource | Giá trị cần điền | Thuộc pool nào? |
| --- | --- | --- |
| `cidr-web` Pod A | `________` | Pod IP/IPAM |
| `cidr-web` Pod B | `________` | Pod IP/IPAM |
| `cidr-web` Service | `________` | Service ClusterIP allocator |
| Node chứa Pod A | `________` | Node/VPC subnet |
| Node chứa Pod B | `________` | Node/VPC subnet |

Các Pod có thể cùng node hoặc khác node tùy scheduler/capacity. Deployment hai replicas **không tự bảo đảm** Pod được chia đều giữa các node.

### 15.5. Kiểm tra EndpointSlice

```bash
kubectl -n network-cidr-lab get endpointslices \
  -l kubernetes.io/service-name=cidr-web -o wide

kubectl -n network-cidr-lab get endpointslices \
  -l kubernetes.io/service-name=cidr-web -o yaml
```

EndpointSlice thường liệt kê **backend Pod IPs** khi Pod được phát hiện theo selector/readiness. So IP ở EndpointSlice với `kubectl get pods -o wide`.

Đây là minh họa quan trọng:

```text
Service ClusterIP  → virtual frontend
EndpointSlice IPs  → Pod backend addresses
```

Nếu EndpointSlice không có endpoint Ready, request đến ClusterIP có thể thất bại dù Service object có địa chỉ hợp lệ.

### 15.6. Tạo client Pod để test DNS/HTTP trong cluster

```bash
kubectl -n network-cidr-lab run cidr-client \
  --image=busybox:1.36 --restart=Never \
  --command -- sleep 3600

kubectl -n network-cidr-lab wait \
  --for=condition=Ready pod/cidr-client --timeout=120s
```

Kiểm tra DNS:

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  nslookup cidr-web.network-cidr-lab.svc.cluster.local
```

Domain `cluster.local` là phổ biến, nhưng không bắt buộc mọi cluster dùng nó. Khi domain khác, thử tên ngắn trong cùng namespace:

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  nslookup cidr-web
```

Kiểm tra HTTP:

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  wget -qO- http://cidr-web/
```

Nếu HTTP trả trang mặc định của NGINX, Service DNS/dataplane và ít nhất một backend đang phục vụ. Điều này **chưa chứng minh toàn cluster không có CIDR conflict** với những mạng ngoài chưa được thử.

### 15.7. Kiểm tra DNS resolver mà client đang dùng

```bash
kubectl -n network-cidr-lab exec cidr-client -- \
  cat /etc/resolv.conf
```

So sánh `nameserver` với ClusterIP của DNS Service (nếu có quyền đọc) hoặc kiến trúc NodeLocal DNSCache của cluster. Không giả định `nameserver` luôn bằng `kube-dns.spec.clusterIP`.

### 15.8. Thử Pod replacement và IP biến đổi

Không cần gây lỗi network: có thể scale Deployment lên một replica mới trong lab (nếu đủ quota) rồi quan sát:

```bash
kubectl -n network-cidr-lab scale deployment/cidr-web --replicas=3

kubectl -n network-cidr-lab rollout status deployment/cidr-web \
  --timeout=180s

kubectl -n network-cidr-lab get pods -l app=cidr-web -o wide
kubectl -n network-cidr-lab get service cidr-web -o wide
```

Pod mới nhận IP từ IPAM; ClusterIP của Service **giữ nguyên**. Nếu namespace/capacity không đủ, Pod có thể Pending — phải xem Events, không mặc định IP pool hết.

Sau đó có thể đưa replicas về 2:

```bash
kubectl -n network-cidr-lab scale deployment/cidr-web --replicas=2
```

---

## 16. Lab C — Kiểm tra CIDR overlap ngoài cluster, không gây rủi ro mạng

Một phép kiểm tra overlap cơ bản có thể thực hiện trên **bản IP plan đã được cấp**, trước khi tạo cluster. Không cần chạy lệnh đổi route hay iptables trên node.

### 16.1. Đọc CIDR bằng Python chuẩn để tự kiểm tra

Đoạn sau chỉ là **công cụ tính toán offline**, không kết nối Kubernetes, không thay network settings:

```python
from ipaddress import ip_network

exclusive_pools = {
    "office": "10.20.0.0/16",
    "vpn": "10.30.0.0/16",
    "node-subnet-pool": "10.40.0.0/16",
    "pod-overlay-A": "10.244.0.0/16",
    "service-A": "10.96.0.0/16",
    "pod-overlay-B": "10.245.0.0/16",
}

entries = [
    (name, ip_network(cidr, strict=True))
    for name, cidr in exclusive_pools.items()
]

for i, (name_a, net_a) in enumerate(entries):
    for name_b, net_b in entries[i + 1:]:
        if net_a.version == net_b.version and net_a.overlaps(net_b):
            print(f"OVERLAP: {name_a} {net_a} <> {name_b} {net_b}")
```

Với các dải minh họa trên, chương trình không nên in ra overlap. Nếu đổi `service-A` thành `10.244.128.0/17`, nó sẽ phát hiện overlap với `pod-overlay-A`.

**Giới hạn của script:**

- Chỉ đưa vào `exclusive_pools` những **vùng phân bổ cần độc lập**, không đưa vào cả một VPC parent và những subnet con có chủ đích của chính VPC rồi gọi đó là lỗi.
- Nó không kiểm tra route tables, BGP advertisements, NAT, VRF hay DNS.
- Nó không biết subnet nào đã được cấp cho cloud provider, partner hoặc cluster khác nếu inventory thiếu.
- Nó không bảo đảm CIDR rộng đủ cho số Pod/Service tương lai.
- Nó không thay thế phê duyệt từ network/IPAM owner.

### 16.2. Cách kiểm tra bằng tay khi không có công cụ

Ví dụ A:

```text
10.96.0.0/16
10.96.8.0/21
```

Dải thứ hai có cùng hai octet đầu và nằm trong `/16`, nên overlap.

Ví dụ B:

```text
10.244.0.0/16
10.245.0.0/16
```

Octet thứ hai khác, `/16` bao trùm hai octet đầu, nên không overlap.

Ví dụ C:

```text
10.244.0.0/15
10.245.0.0/16
```

`/15` bao phủ `10.244.0.0` đến `10.245.255.255`, nên **có overlap**. Đừng chỉ nhìn hai chuỗi khác nhau để kết luận chúng không trùng.

### 16.3. Tính đúng prefix boundary

CIDR phải được diễn đạt ở đúng network boundary. Ví dụ:

```text
10.96.8.0/21  → network boundary phù hợp
10.96.9.0/21  → địa chỉ nằm bên trong cùng /21, không phải network address
```

Một số thư viện với `strict=False` sẽ chuẩn hóa `10.96.9.0/21` về `10.96.8.0/21`. Khi thiết kế IPAM, nên yêu cầu `strict=True` hoặc công cụ tương đương để tránh cấp phát dựa trên ký hiệu không chuẩn.

---

## 17. Phân biệt overlap với IP exhaustion

**Chồng lấn CIDR** và **hết địa chỉ** có thể cùng gây lỗi networking, nhưng bản chất khác nhau.

### 17.1. IP exhaustion là gì?

CNI/IPAM không còn địa chỉ hợp lệ để cấp cho Pod mới trong pool/subnet phù hợp.

Những nguyên nhân:

- Pod pool quá nhỏ.
- Per-node IP blocks đã được phân hết.
- Subnet VPC hết usable addresses.
- Node có giới hạn NIC/ENI, secondary IP hoặc prefix delegation.
- CNI IPAM leak khiến địa chỉ chưa được thu hồi.
- HPA/Job tạo nhiều Pod đồng thời vượt dự tính.
- Secondary network pool hoặc reserved block không còn capacity.
- Node lifecycle/rolling node replacement cần IP đầu vào trước khi thu hồi cũ.

### 17.2. Hết địa chỉ có thể xuất hiện sau scheduling

Pod có thể đã được scheduler **gán node** vì resource requests đủ, nhưng CNI không cấp IP khi tạo sandbox.

Triệu chứng thường liên quan:

```text
Pod phase: Pending
Pod event: FailedCreatePodSandBox / CNI failed to allocate IP
Pod nodeName: đã được gán
```

Đây là **mẫu minh họa**, không phải mọi CNI phát cùng thông điệp. Lúc đó vấn đề nằm ở **network setup/IPAM sau scheduling**, khác với `FailedScheduling: Insufficient cpu`.

### 17.3. Hết Service IP khác hết Pod IP

Một cluster có thể còn nhiều Pod IP nhưng Service IP allocator không còn ClusterIP rảnh cho Service mới; API server có thể từ chối tạo Service/ClusterIP.

Ngược lại, Service IP pool còn rộng không giúp CNI tạo Pod mới khi Node/VPC subnet hết địa chỉ. Hai pools cần monitoring riêng, cùng với cloud quota.

### 17.4. Bảng đối chiếu

| Vấn đề | Tín hiệu thường gặp | Tầng xử lý |
| --- | --- | --- |
| Pod chưa schedule do CPU/memory | `FailedScheduling`, `.spec.nodeName` rỗng | Scheduler/capacity |
| Pod đã gán node, CNI không cấp IP | `FailedCreatePodSandBox`, CNI IPAM error | Kubelet/CNI/subnet |
| ClusterIP allocation thất bại | API Service create/update error | Service allocator/API |
| Pod có IP nhưng gọi đích sai | Routing, CIDR conflict, NAT/policy | CNI, hạ tầng, Service dataplane |
| Pod DNS không phân giải | Resolver/CoreDNS/NetworkPolicy | DNS/network |
| Service không có backend | EndpointSlice rỗng/not Ready | Service selector, readiness |
| Pod đến Pod khác node thất bại | Tunnel/BGP/routes/MTU/firewall | CNI/underlay |
| Pod đến external thất bại | Destination overlap, egress NAT, firewall, return route | CNI/hạ tầng |

Không dùng câu “network lỗi” làm kết luận cuối cùng. Phải xác định **lớp nào thất bại**.

---

## 18. Troubleshooting CIDR và routing theo từng bước

### 18.1. Bước 1 — Xác định nguồn, đích và hành vi

Ghi nhận:

```text
Nguồn: Pod name/namespace/node/Pod IP
Đích: DNS name hoặc IP:port
Protocol: TCP/UDP/ICMP
Thời điểm: lúc tạo Pod, sau scale hay sau nối VPN?
Lỗi: DNS timeout, connection timeout, refused, reset, HTTP 5xx?
Kết quả: cùng node, khác node, Service nội bộ, external?
```

Một DNS lookup thất bại và một TCP connection timeout **không đồng nghĩa**.

### 18.2. Bước 2 — Xem API objects

```bash
kubectl get pods -A -o wide
kubectl get svc -A -o wide
kubectl get nodes -o wide

kubectl -n network-cidr-lab describe pod cidr-client

kubectl -n network-cidr-lab get endpointslices \
  -l kubernetes.io/service-name=cidr-web -o yaml

kubectl -n network-cidr-lab get events \
  --sort-by=.lastTimestamp
```

Dùng Pod khác namespace nếu đang điều tra production, với quyền được cấp. Đừng xóa Pod chỉ để “reset mạng” trước khi lấy Events và log.

### 18.3. Bước 3 — Thử ba đường độc lập

Từ một client Pod có công cụ phù hợp:

```bash
# Resolver và Service name
kubectl -n network-cidr-lab exec cidr-client -- \
  nslookup cidr-web

# ClusterIP Service HTTP
kubectl -n network-cidr-lab exec cidr-client -- \
  wget -qO- http://cidr-web/

# DNS resolver config
kubectl -n network-cidr-lab exec cidr-client -- \
  cat /etc/resolv.conf
```

Để test **Pod IP trực tiếp**, lấy Pod IP thật từ `get pods -o wide` rồi kiểm thử HTTP tới `<POD_IP>:80` nếu NetworkPolicy cho phép:

```text
http://<POD_IP>:80/
```

Cách so sánh:

- Pod IP truy cập được nhưng Service IP lỗi → nghi Service selector/EndpointSlice/dataplane.
- Service IP truy cập được nhưng DNS name lỗi → nghi DNS/resolver/search path.
- Cùng node được nhưng khác node lỗi → nghi CNI cross-node routes/tunnel/firewall/MTU.
- Tất cả nội bộ được, đích on-prem lỗi → nghi egress routing/NAT/overlap/firewall/return path.

Đây là **gợi ý phân lớp**, không phải bằng chứng khẳng định nguyên nhân duy nhất.

### 18.4. Bước 4 — Kiểm tra route từ đúng network namespace

Trong image debug được phê duyệt, có thể dùng:

```text
ip addr
ip route
ip route get <DESTINATION_IP>
```

Không giả định BusyBox/nginx image có lệnh `ip` hoặc `tcpdump`. Khi cần debug namespace mạng bằng `kubectl debug`/ephemeral container, phải có quyền, image đúng và tuân thủ Pod Security; **không** tự chạy privileged hostNetwork Pod trên production khi chưa được phê duyệt.

Route trong Pod, node và hạ tầng **có thể khác nhau**; một kết quả `ip route` trong Pod không thay thế route table của VPC/VPN/remote network.

### 18.5. Bước 5 — Xem địa chỉ nguồn sau NAT

Nếu Pod gọi database on-prem:

1. Xác minh IP mà DB/firewall log nhìn thấy.
2. Đối chiếu nó với Pod IP, node IP hay egress gateway.
3. Kiểm tra destination IP có trùng Pod/Service CIDR không.
4. Kiểm tra return path và firewall cả hai chiều.
5. Xem NAT/session policy, route advertisements và DNS.
6. Nếu cần packet capture, giới hạn phạm vi và thực hiện bằng công cụ được phê duyệt.

Một packet đi ra với source `10.40.1.11` thay vì `10.244.1.10` có thể là **SNAT có chủ đích**; không tự coi đó là lỗi nếu thiết kế yêu cầu masquerade.

### 18.6. Bước 6 — Kết luận bằng bằng chứng

Ghi lại ít nhất:

- IP và CIDR hai đầu.
- Node và namespace của Pod nguồn.
- Service ClusterIP và backend EndpointSlice.
- Kết quả DNS.
- Route/NAT/firewall evidence.
- Event CNI/IPAM/scheduler nếu Pod chưa chạy.
- Config/provider/version liên quan.
- Thay đổi cuối cùng trước khi sự cố xuất hiện.

Không sửa CNI ConfigMap, routes hay kube-proxy rules thủ công trước khi xác định owner và impact.

---

## 19. Các lỗi cấu hình và ngộ nhận thường gặp

**“Pod CIDR phải luôn hoàn toàn nằm ngoài VPC CIDR.”**  
Không chính xác với **VPC-native CNI**, nơi Pod IP được quản lý trong VPC/secondary ranges. Với overlay độc lập, cần tránh pool trùng mạng đã route. Quy tắc chung là IPAM và routing phải nhất quán, không cấp trùng độc lập.

**“Node IP, Pod IP và ClusterIP chỉ khác nhau ở cách gọi.”**  
Sai. Đây là ba nhóm địa chỉ có lifecycle, ownership và traffic handling khác nhau.

**“Service CIDR = NodePort range.”**  
Sai. Service CIDR chứa IP ảo; NodePort range chứa **số cổng**, ví dụ `30000–32767` trong nhiều cluster, có thể cấu hình khác.

**“Một Pod mới nhận IP nằm ngoài dải Node.spec.podCIDR nghĩa là CNI lỗi.”**  
Chưa đủ bằng chứng. Một số CNI tự cấp IP từ pool khác hoặc VPC và không dựa vào trường đó.

**“Chỉ cần kiểm tra `kubectl get pods -o wide` là biết cluster CIDR.”**  
Sai. Pod IP quan sát được chỉ là những địa chỉ đang cấp, không chứng minh toàn bộ pool/mask.

**“Khi Service có ClusterIP, nó chắc chắn nhận request.”**  
Sai. DNS, Service dataplane, EndpointSlice, NetworkPolicy và readiness đều có thể ảnh hưởng.

**“Tất cả Service đều có một ClusterIP.”**  
Sai với headless/ExternalName; dual-stack có thể có nhiều ClusterIP theo họ IP.

**“Chọn `10.244.0.0/16` là an toàn vì tutorial hay dùng.”**  
Sai nếu corporate VPN, on-prem hoặc cluster khác đã dùng nó, hoặc CNI/provider không phù hợp.

**“Hai CIDR có chữ số khác nhau thì không overlap.”**  
Sai. `10.244.0.0/15` và `10.245.0.0/16` overlap.

**“Một subnet con nằm trong VPC supernet luôn là conflict.”**  
Sai. Subnet con có chủ đích là cách VPC được phân chia. Conflict xảy ra khi hai cơ chế cấp phát/route độc lập tranh cùng địa chỉ.

**“Nếu Pod có thể gọi Internet thì không có IP conflict.”**  
Sai. Egress SNAT có thể giúp Internet access trong khi một subnet on-prem trùng Pod/Service range vẫn không truy cập được.

**“NetworkPolicy có thể sửa việc hai mạng dùng CIDR trùng nhau.”**  
Sai. NetworkPolicy kiểm soát traffic được phép, không tạo uniqueness hoặc sửa đường định tuyến mơ hồ.

**“Chỉ cần thêm một static route sẽ sửa mọi overlap.”**  
Sai. Service interception, return path, NAT và các domain trùng địa chỉ vẫn phải được phân tích.

**“Pod CIDR có 65.536 địa chỉ thì cluster chạy 65.536 Pod.”**  
Sai. IPAM blocks, reserved addresses, maxPods, resource/node limits và operational headroom làm capacity khác số học.

**“Muốn đổi Pod CIDR thì patch Node.spec.podCIDR.”**  
Không phải runbook hợp lệ. Controller/CNI/IPAM/routes và các Pod đang chạy cần phối hợp; thay bằng tay có thể gây gián đoạn nghiêm trọng.

**“Service IP có thể route từ văn phòng tới cluster như một địa chỉ VPC bình thường.”**  
Không mặc định. ClusterIP thường là virtual address nội bộ; muốn external access dùng Gateway/Ingress, LoadBalancer, private connectivity hoặc cơ chế phù hợp.

**“Dual-stack tự giải quyết overlap IPv4.”**  
Sai. Client vẫn có thể chọn IPv4 và dual-stack có yêu cầu IPv6 riêng.

**“Kết nối hai cluster cùng CIDR chỉ cần đổi DNS.”**  
Không đủ nếu yêu cầu direct IP routing. Có thể cần address translation, network isolation hoặc re-IP/migration.

---

## 20. Tình huống kiến trúc thực tế

### 20.1. Tình huống A — Cluster mới kết nối database on-prem

**Thông tin:**

```text
On-prem DB subnet: 10.96.8.0/24
Pod overlay đề xuất: 10.244.0.0/16
Service CIDR đề xuất: 10.96.0.0/16
Node VPC: 10.40.0.0/16
```

**Vấn đề:** Service CIDR trùm subnet DB. Khi Pod cần gọi `10.96.8.20`, destination có nguy cơ xung đột với Service virtual addressing/dataplane.

**Thiết kế phù hợp:** Đổi Service pool **trước khi tạo cluster** sang một dải được tổ chức cấp và xác minh không xung đột, ví dụ từ IPAM inventory; thử routing/NAT/firewall cả hai chiều. Không tin rằng IP đó “chưa phải ClusterIP đang cấp nên chắc chắn an toàn” khi dải địa chỉ đã được dành cho Service allocator.

### 20.2. Tình huống B — Mở rộng managed cluster nhưng Pod Pending

**Thông tin:**

```text
Node CPU/memory còn đủ
CNI dùng VPC-native Pod IP
Subnet còn rất ít usable IPs
```

**Triệu chứng:** Pod được gán node nhưng `FailedCreatePodSandBox`, CNI báo lỗi allocate IP.

**Hướng xử lý:** Đối chiếu CNI logs theo quy trình, cloud subnet available IP, NIC limits/prefix delegation và node pool design. Có thể cần cấp thêm subnet/secondary ranges hoặc di chuyển node pool theo provider guidance. **Không** sửa Service CIDR để chữa thiếu Pod IP.

### 20.3. Tình huống C — Hai cluster muốn kết nối Pod trực tiếp

**Thông tin:**

```text
Cluster A Pod pool: 10.244.0.0/16
Cluster B Pod pool: 10.244.0.0/16
```

**Vấn đề:** Nếu quảng bá cả hai Pod CIDRs vào cùng một routing domain, destination `10.244.1.5` không thể được hiểu duy nhất là Pod ở A hay B.

**Hướng xử lý:** Quy hoạch unique pools, hoặc thiết kế translation/VRF/mesh có contract rõ ràng. Với cluster đã chạy, đánh giá cluster migration hoặc công nghệ multi-cluster networking thay vì sửa route tay.

### 20.4. Tình huống D — Test ClusterIP thành công nhưng DB on-prem timeout

**Dấu hiệu:** Pod gọi Service nội bộ bình thường. Gọi DB `172.20.20.15:5432` timeout.

**Không nên kết luận:** “CNI chắc chắn tốt nên DB đang hỏng”.

**Cần kiểm tra:** Pod egress source sau NAT, node gateway, VPC/VPN routes, firewall, DB listen/bind, return path, DNS resolution, NetworkPolicy, destination CIDR conflicts. Một cluster có Service hoạt động vẫn có thể egress sang on-prem bị route sai.

### 20.5. Tình huống E — Thay đổi Pod pool trong Git nhưng Pod cũ vẫn IP cũ

**Giải thích:** Pod IP gắn với network sandbox của Pod, không tự bị đổi hàng loạt khi chỉnh file cấu hình CNI. Thay pool cần phối hợp IPAM, node routing, deployment replacement, health, các kết nối đang tồn tại và rollback.

**Runbook:** Kiểm tra CNI/provider có hỗ trợ migration pool hay không; nếu không rõ, xem cluster blue-green với network plan mới. Không xóa hàng loạt Pod dữ liệu chỉ để ép đổi IP.

### 20.6. Tình huống F — Cluster có dual-stack nhưng Service chỉ có IPv4

**Dấu hiệu:** Pod có `podIPs` v4/v6, nhưng Service `clusterIPs` chỉ có một IPv4.

**Cần kiểm tra:** `ipFamilyPolicy`, `ipFamilies`, API cluster dual-stack support, allocator ranges, provider/CNI readiness và Service lifecycle. Không giả định Pod dual-stack tự buộc mọi Service cấp IPv6 ClusterIP.

---

## 21. Checklist thiết kế và change management

### 21.1. Trước khi khởi tạo cluster

| Hạng mục | Xác nhận |
| --- | --- |
| **IPAM ownership** | Ai phê duyệt node/Pod/Service ranges? |
| **Network model** | Overlay, routed, VPC-native hay multi-interface? |
| **Node subnets** | VPC/VLAN parent, AZ/region, usable IPs và growth |
| **Pod pool(s)** | CNI IPAM, per-node blocks, maxPods, native/overlay |
| **Service pool(s)** | ClusterIP allocator, DNS IP, service count, dual-stack |
| **RFC1918 conflicts** | Có overlap với VPC/VPN/on-prem/partner/CI không? |
| **Aggregated routes** | Có route `10/8` hoặc prefix khác bao trùm pool mới? |
| **Cluster khác** | Có cần direct Pod IP routing/Service mesh liên cụm? |
| **NAT/egress** | Đích ngoài sẽ thấy Pod IP, node IP hay egress IP? |
| **Capacity** | Nodes/Pods/Services ở peak, replacement surge, headroom |
| **Security** | Firewall, NetworkPolicy, RBAC, segmentation, IPAM access |
| **DNS** | Cluster domain, CoreDNS/NodeLocal, search path |
| **Operations** | CNI/IPAM exhaustion alerts, observability và runbook |
| **Migration** | Nếu dải hết/overlap, kế hoạch thay cluster hay extension? |

### 21.2. Trong quá trình triển khai

1. Xác nhận cluster bootstrap/provider/CNI settings phù hợp **cùng một IP plan**.
2. Kiểm tra không có duplicate IP allocations hoặc conflicting route advertisements.
3. Tạo workload test nhỏ trên ít nhất hai node nếu cần kiểm tra cross-node.
4. Kiểm tra DNS Service và Service HTTP, không chỉ Pod IP.
5. Kiểm tra Pod-to-Pod (cùng/khác node), Service-to-backend và Pod-to-external.
6. Kiểm tra return path tới những hệ thống sẽ giao tiếp với Pod IP.
7. Kiểm tra chính sách egress NAT, các non-masquerade destinations và firewall.
8. Đo MTU/path nếu có overlay/VPN encapsulation.
9. Test scale-up vừa đủ để thấy IPAM cấp mới, nhưng không gây exhaustion trên shared cluster.
10. Lưu thông tin route/IPAM owner, cluster version và kết quả test.

### 21.3. Khi vận hành

- Theo dõi số Pod IP đã cấp/còn lại, subnet available IPs và CNI allocation failures.
- Theo dõi Service allocator nếu cluster cung cấp metrics/API.
- Theo dõi Pod sandbox creation errors, DNS error rate và Service endpoint health.
- Theo dõi các route advertisements/NAT/firewall changes khi nối VPN/VPC.
- Đồng bộ IP inventory khi thêm cluster, subnet, node pool hoặc region mới.
- Lưu nguyên nhân và ảnh hưởng khi gặp `Pending`, `FailedCreatePodSandBox`, timeout hoặc destination misrouting.
- Có kế hoạch capacity/migration trước khi pool gần cạn.

### 21.4. Khi phát hiện overlap trong cluster đã chạy

**Không nên:**

- Patch network flags tùy tiện trên control plane.
- Tự xóa CNI CRDs/IPAM allocations.
- Đổi PodCIDR trên node mà không biết CNI ownership.
- Chỉnh kube-proxy/eBPF rules thủ công để vá một đích cụ thể.
- Xóa PVC/Deployment stateful chỉ để “làm sạch địa chỉ”.
- Tắt NetworkPolicy/RBAC/admission để debug nhanh.

**Nên:**

1. Xác định hai dải cụ thể và phần giao của chúng.
2. Xác định hai hệ thống cấp phát/route có cùng routing domain thật hay không.
3. Ghi ảnh hưởng theo luồng traffic và source NAT/return path.
4. Xác định pool có thể thay bằng config supported hay cần migration.
5. Phối hợp network, platform, security và owner ứng dụng.
6. Thử thiết kế mới trên staging có topology tương tự.
7. Chuẩn bị change window, rollback/fail-forward và observability.
8. Thực hiện theo quy trình có phê duyệt, xác minh end-to-end hai chiều.

---

## 22. Bài tập thực hành tư duy

### Bài 1 — Pod CIDR khác Service CIDR

Có:

```text
Pod pool:     10.244.0.0/16
Service pool: 10.96.0.0/16
Node subnet:  10.40.1.0/24
```

**Hỏi:** Pod mới nhận `10.244.1.5`, Service nhận `10.96.0.25`. IP nào thuộc Pod, IP nào là virtual frontend?  
**Gợi ý:** Pod IP là địa chỉ backend/end-host Pod; ClusterIP là frontend Service, node có IP của subnet hạ tầng.

### Bài 2 — Chồng lấn một subnet con

```text
Service CIDR: 10.96.0.0/16
VPN range:    10.96.128.0/17
```

**Hỏi:** Hai dải có overlap không?  
**Gợi ý:** Có, `/17` nằm trong `/16`.

### Bài 3 — Hai CIDR nhìn gần giống

```text
A: 10.244.0.0/16
B: 10.245.0.0/16
```

**Hỏi:** Có overlap không?  
**Gợi ý:** Không, vì prefix `/16` giữ nguyên hai octet đầu.

### Bài 4 — Một `/16` chứa bao nhiêu `/24`?

**Gợi ý:** \(2^{24-16}=256\) khối `/24`. Số Pod thực tế thấp hơn số địa chỉ vì IPAM/policy/node constraints.

### Bài 5 — Ba hundred nodes và cấp per-node `/24`

Bạn cần 300 node blocks, CNI cấp một `/24` mỗi node.

**Hỏi:** Một `/16` có đủ không?  
**Gợi ý:** Không, chỉ 256 blocks. Cần mạng lớn hơn hoặc kiến trúc IPAM khác, cùng headroom và kiểm tra overlap.

### Bài 6 — CNI native VPC

Pod IP `10.40.3.21`, node IP `10.40.1.11`, VPC supernet `10.40.0.0/16`.

**Hỏi:** Đây có chắc là xung đột?  
**Gợi ý:** Không. Pod và node có thể cùng VPC address plan do provider quản lý. Cần bảo đảm IP độc nhất và đúng subnet/routes.

### Bài 7 — Pod-to-Service được, Pod-to-DB timeout

Service nội bộ hoạt động, DB on-prem không phản hồi.

**Hỏi:** Ba nhóm dữ liệu đầu tiên cần thu thập?  
**Gợi ý:** Destination/route/NAT source thực; firewall và return path; CIDR overlap cùng trạng thái DNS/NetworkPolicy.

### Bài 8 — Pod mới Pending nhưng node còn CPU

Pod đã được gán node, Events báo CNI không cấp được IP.

**Hỏi:** Đây có phải `FailedScheduling` do CPU không?  
**Gợi ý:** Không; cần kiểm tra IPAM/subnet/NIC limits sau scheduling.

### Bài 9 — Service không có endpoint

Một Service có `10.96.0.25` nhưng EndpointSlice không có backend Ready.

**Hỏi:** CIDR có chắc sai không?  
**Gợi ý:** Không. Cần xem selector, Pod readiness và endpoint controller.

### Bài 10 — Dải node subnet bên trong VPC

```text
VPC:      10.40.0.0/16
Subnet A: 10.40.1.0/24
Subnet B: 10.40.2.0/24
```

**Hỏi:** Parent/subnet overlap có đồng nghĩa cấp IP trùng?  
**Gợi ý:** Không; subnet A/B là các khối con khác nhau thuộc cùng VPC parent.

### Bài 11 — Hai cluster cùng Pod CIDR

Cluster A và B cùng `10.244.0.0/16`, đang chuẩn bị direct mesh cross-cluster.

**Hỏi:** Rủi ro chính?  
**Gợi ý:** Routing không phân biệt địa chỉ đích; cần unique Pod pools hoặc translation/segmentation có chủ đích.

### Bài 12 — IPv6 không xuất hiện trong Service

Pod có IPv4 và IPv6, Service chỉ có IPv4.

**Hỏi:** Cần kiểm tra gì?  
**Gợi ý:** Dual-stack API/provider/CNI support, `ipFamilyPolicy`, `ipFamilies`, cluster allocator ranges, Service lifecycle.

### Bài 13 — ClusterIP của DNS

Pod `/etc/resolv.conf` trỏ một địa chỉ local cache thay vì `kube-dns` ClusterIP.

**Hỏi:** KubeDNS có nhất thiết lỗi?  
**Gợi ý:** Không. Cluster có thể dùng NodeLocal DNSCache hoặc resolver path khác.

### Bài 14 — Hết Service IP nhưng Pod còn IP

API báo không thể allocate ClusterIP, Pods vẫn được tạo.

**Hỏi:** Cần mở rộng pool nào?  
**Gợi ý:** Điều tra Service allocator, không phải Pod IPAM; khả năng mở rộng phụ thuộc version/provider.

### Bài 15 — SNAT khiến một request thành công

Pod overlay dùng `10.244.1.10`, external service nhìn thấy `10.40.1.11`.

**Hỏi:** Đó là gì và có chứng minh CIDR không overlap?  
**Gợi ý:** Có thể là SNAT/masquerade; không chứng minh destination/return paths khác không conflict.

### Bài 16 — Muốn đổi Service CIDR bằng `kubectl patch svc`

Một nhóm muốn thay Service clusterIP của hàng nghìn Service để tránh VPN conflict.

**Hỏi:** Có phải thao tác an toàn thông thường?  
**Gợi ý:** Không. Service IP allocation và lifecycle phải theo API/version/provider và kế hoạch migration toàn cluster, không patch từng ClusterIP tùy tiện.

### Bài 17 — Chọn địa chỉ từ tutorial

Người học dự định dùng `10.244.0.0/16` vì ví dụ CNI dùng vậy.

**Hỏi:** Cần kiểm tra gì trước?  
**Gợi ý:** Inventory VPC/office/VPN/partner/cluster khác, routes aggregates, CNI pool owner, future connectivity, capacity.

### Bài 18 — Một Pod không có `.spec.nodeName`

Pod Pending và scheduler báo thiếu memory, không có Node được chọn.

**Hỏi:** Đã tới bước cấp Pod IP qua CNI chưa?  
**Gợi ý:** Chưa trong trình tự thông thường; cần xử lý scheduling requests/allocatable trước khi chẩn đoán IPAM.

---

## 23. Tổng kết và quy trình ghi nhớ

### 23.1. Bảng tóm tắt

| Khái niệm | Điều cần nhớ |
| --- | --- |
| **Pod IP** | IP của Pod, do CNI/IPAM/provider cấp, có thể đổi khi Pod bị thay |
| **Pod CIDR / Pod pool** | Một hoặc nhiều dải dành cho Pod; không nhất thiết có một `Node.spec.podCIDR` duy nhất |
| **Service CIDR** | Dải cấp virtual ClusterIP, khác Pod pool |
| **Node/VPC CIDR** | Địa chỉ underlay hạ tầng; có thể bao gồm Pod IP nếu native networking |
| **CNI** | Thiết lập network Pod và IPAM/routes theo plugin |
| **Service dataplane** | Chuyển traffic tới ClusterIP sang backend Pod phù hợp |
| **Overlay** | Pod pool logic độc lập, có thể tunnel qua node underlay |
| **VPC-native** | Pod IP được cấp từ hệ thống addressing VPC |
| **CIDR overlap** | Có IP chung; nguy hiểm khi các pool/route độc lập cần tương tác mà không có translation |
| **Subnet con hợp lệ** | Parent VPC và child subnet overlap theo toán học nhưng không phải lỗi nếu cùng IPAM quản lý |
| **IP exhaustion** | Không còn địa chỉ cấp Pod/Service, khác với conflict |
| **SNAT** | Thay source IP trên đường egress, không tự sửa destination conflict |
| **Dual-stack** | Cần lập kế hoạch IPv4/IPv6 và hỗ trợ toàn bộ stack |
| **Multi-cluster** | Nếu Pod IP/Service IP cần direct reachability, nên ưu tiên dải độc nhất hoặc translation có chủ đích |
| **CIDR migration** | Thường phức tạp; cần runbook/provider support hoặc cluster replacement |

### 23.2. Quy trình quyết định

```text
1. Chọn network model: overlay hay VPC-native?
2. Thu inventory VPC/subnets, VPN, office, on-prem, partner, multi-cluster
3. Phân biệt parent supernet và các pool thực sự phải độc lập
4. Chọn node/pod/service ranges theo IPAM và route ownership
5. Tính số node, Pod blocks, Service count và headroom
6. Kiểm tra overlap toán học và những route aggregates có liên quan
7. Xác minh flags/API/CNI/provider hỗ trợ address plan được chọn
8. Tạo cluster/lab và kiểm tra Pod, Service, DNS, EndpointSlice
9. Kiểm tra Pod↔Pod, Pod→Service, Pod→external và return path
10. Giám sát IPAM, CIDR growth, NAT, NetworkPolicy và thay đổi VPN routes
```

**Kết luận:** Kubernetes có ít nhất hai chức năng định địa chỉ khác nhau cho ứng dụng: **Pod IP** là địa chỉ endpoint được CNI cấp, còn **ClusterIP** là địa chỉ ảo do Service allocator cấp. **Node IP** thuộc mạng hạ tầng; trong overlay, Pod pool thường tách khỏi underlay, còn trong VPC-native Pod IP có thể nằm trong cùng VPC address plan. Không có một quy tắc máy móc kiểu “mọi CIDR chứa nhau đều lỗi”: điều cần tránh là **cấp phát hoặc định tuyến độc lập tới cùng một không gian IP mà không có thiết kế rõ ràng**. Muốn vận hành cluster an toàn, hãy quy hoạch địa chỉ cùng network/platform owners, tính headroom, kiểm tra đường đi gói tin **cả hai chiều**, phân biệt exhaustion với overlap, và coi mọi lần đổi CIDR sau khi cluster đã chạy là thay đổi hạ tầng lớn.

### Tài liệu tham khảo

- [Kubernetes Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — Mô hình networking của cluster.
- [Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Tổng quan Service, Ingress/Gateway và networking.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, headless, NodePort và LoadBalancer.
- [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — Service dataplane và virtual IPs.
- [Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — CNI và Pod network.
- [Cluster Networking with kubeadm](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/) — Bootstrap và CNI requirements.
- [Dual-stack Networking](https://kubernetes.io/docs/concepts/services-networking/dual-stack/) — IPv4/IPv6 Pods, Services và policies.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — IP backend theo Service.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — Service DNS và Pod DNS.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Chính sách traffic, không phải thay thế IP routing.
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) — Private IPv4 address space.
- [RFC 4632](https://www.rfc-editor.org/rfc/rfc4632) — CIDR và route aggregation.
- [RFC 6598](https://www.rfc-editor.org/rfc/rfc6598) — Shared address space `100.64.0.0/10`.
