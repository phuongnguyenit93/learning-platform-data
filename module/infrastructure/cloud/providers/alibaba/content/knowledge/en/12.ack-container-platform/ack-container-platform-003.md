# Lập kế hoạch VPC, địa chỉ Pod và địa chỉ Service

## 1. Vì sao phải quy hoạch địa chỉ trước khi tạo ACK cluster?

Một nền tảng thương mại điện tử trên **Alibaba Cloud** có thể chạy frontend, API Spring Boot, worker xử lý sự kiện và các tác vụ nền trên **Container Service for Kubernetes (ACK)**. Ban đầu, vài chục Pod chạy ổn định; sau sáu tháng, doanh nghiệp thêm Availability Zone (AZ), tăng node pool, tạo cluster staging và kết nối với RDS, OSS, hệ thống thanh toán tại trung tâm dữ liệu riêng. Khi đó, nếu **địa chỉ VPC, địa chỉ Pod hoặc địa chỉ Service** bị trùng hay quá nhỏ, Pod có thể không khởi tạo được, lưu lượng bị định tuyến nhầm hoặc việc mở rộng buộc phải tạo cluster mới.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, database đến container, serverless, sự kiện, giám sát, bảo mật và tối ưu chi phí. Bài thuộc chương **Nền tảng container ACK**, tập trung vào **quy hoạch địa chỉ IP trước khi tạo cluster**, không đi sâu vào viết manifest ứng dụng phức tạp.

Sau bài này, bạn có thể:

1. Phân biệt **VPC CIDR**, **vSwitch/node IP**, **Pod IP** và **Service ClusterIP**.
2. Hiểu khác biệt cấp phát Pod IP giữa **Terway (ENI/VPC-native)** và **Flannel (Container CIDR riêng, tuyến VPC)**.
3. Chọn các dải CIDR **không chồng lấn**, đủ chỗ cho node, Pod, Service, rolling upgrade và AZ failover.
4. Tính dung lượng địa chỉ, giới hạn **ENI/private IP per ENI** và giới hạn **route table**; không nhầm lượng IP lý thuyết với số Pod có thể chạy.
5. Dự đoán đường đi Pod→Pod, Pod→ClusterIP, Pod→RDS/OSS và Pod→Internet.
6. Quy hoạch SNAT/NAT Gateway, Service/Ingress, DNS, NetworkPolicy và security group theo CNI.
7. Đánh giá ảnh hưởng của nhiều cluster, VPC peering/CEN/VPN, IPv6 dual-stack và VPC secondary CIDR.
8. Thực hiện kiểm thử bằng console, `kubectl`, lệnh DNS/TCP và runbook lỗi thiếu IP.

**Cảnh báo quan trọng:** việc chọn **CNI**, **Service CIDR** và **Flannel Container CIDR** là quyết định khó hoặc không thể thay trực tiếp sau khi tạo cluster; Terway có thể **mở rộng pool Pod IP bằng thêm pod vSwitch**, nhưng không vì thế mà đổi được CNI đang dùng. Cần kiểm tra giới hạn của **edition/Region/phiên bản ACK** hiện tại trước khi xác nhận thiết kế.

## 2. Tư duy bốn lớp địa chỉ

~~~mermaid
flowchart TB
    CLIENT["Client / Internet / mạng doanh nghiệp"] --> IN["ALB / Ingress / Service LoadBalancer"]
    subgraph VPC["VPC Region: 10.80.0.0/16 (ví dụ)"]
      subgraph NODE["vSwitch node tại các AZ"]
        ECS1["Worker node ECS A: node IP"]
        ECS2["Worker node ECS B: node IP"]
      end
      subgraph PODS["Pod networking: tùy Terway hoặc Flannel"]
        PA["Pod API A: Pod IP"]
        PB["Pod API B: Pod IP"]
      end
      ECS1 -. "chạy Pod" .-> PA
      ECS2 -. "chạy Pod" .-> PB
    end
    IN --> SVC["Kubernetes Service: ClusterIP ảo"]
    SVC --> PA
    SVC --> PB
    PA --> DB["RDS / Redis / OSS endpoint được phép"]
~~~

| Khái niệm | Nguồn cấp phát | Phạm vi và mục đích | Đặc điểm |
| --- | --- | --- | --- |
| **VPC CIDR** | VPC của Alibaba Cloud, ví dụ `10.80.0.0/16` | Không gian IPv4 private cho các tài nguyên VPC | VPC thuộc một Region, CIDR phải có chiến lược tránh trùng với mạng kết nối |
| **Node IP** | Node vSwitch thuộc VPC, ví dụ `10.80.0.17` | Địa chỉ của ECS worker node | Node thay mới có thể đổi IP |
| **Pod IP – Terway** | **Pod vSwitch** thuộc VPC, qua ENI/private IP | IP của Pod trên mạng VPC | Tiêu thụ IP VPC thực, chịu giới hạn vSwitch + ENI/ECS |
| **Pod IP – Flannel** | **Container/Pod CIDR** logic riêng, ví dụ `172.28.0.0/16` | IP của Pod do Flannel cấp phát theo node | Không phải IP cấp trực tiếp từ vSwitch; ACK quản lý tuyến qua VPC |
| **Service ClusterIP** | **Service CIDR**, ví dụ `172.30.0.0/20` | VIP ổn định cho Service trong cluster | Không phải địa chỉ của một ECS/ENI; không mở trực tiếp ra Internet |
| **Service DNS** | CoreDNS/Kubernetes Service discovery | `catalog.default.svc.cluster.local` | Phục vụ tìm Service, giúp tránh hardcode IP |
| **External entrypoint** | ALB/NLB/CLB/EIP/Ingress theo cấu hình | Cho bên ngoài truy cập ứng dụng | Không đồng nghĩa Pod IP hay ClusterIP là public |

**Hai nguyên tắc:** (1) IP **Pod** có thể thay đổi khi Pod được tạo lại; (2) **Service** là mức trừu tượng ổn định hơn để các ứng dụng gọi nhau. Ngay cả khi có tính năng cấp IP Pod cố định trong một chế độ Terway được hỗ trợ, không nên biến mọi Pod IP thành cấu hình phụ thuộc cứng của hệ thống.

## 3. CIDR, subnet và kiểm tra chồng lấn

CIDR viết dưới dạng `network/prefix`. Với IPv4 có 32 bit:

\[
\text{Số địa chỉ lý thuyết trong CIDR IPv4} = 2^{32-\text{prefix}}
\]

| CIDR | Số địa chỉ lý thuyết | Ghi chú |
| --- | ---: | --- |
| `/24` | 256 | Thường chỉ đủ cho một nhóm tài nguyên nhỏ |
| `/22` | 1.024 | Ví dụ subnet node trong lab |
| `/21` | 2.048 | Cần trừ địa chỉ hệ thống/đã dùng |
| `/20` | 4.096 | Ví dụ Service CIDR hoặc subnet lớn |
| `/19` | 8.192 | Ví dụ Pod vSwitch có headroom |
| `/16` | 65.536 | Ví dụ VPC hoặc Flannel Container CIDR |

Đây chỉ là **kích thước không gian IPv4**, **không phải số IP dùng được**. VPC vSwitch có địa chỉ dự trữ; ENI sử dụng private IP; Kubernetes có IP hệ thống; Pod tính theo khả năng ECS/ENI và quota, không đơn thuần theo số bit.

### 3.1. Khi nào hai CIDR chồng lấn?

Hai CIDR chồng lấn nếu có ít nhất một địa chỉ IPv4 thuộc **cả hai**:

- `10.80.0.0/16` và `10.80.32.0/19`: **chồng lấn**, vì subnet `/19` nằm trong VPC `/16`; đây là quan hệ **mong muốn** giữa VPC và vSwitch.
- `10.80.32.0/19` và `10.80.64.0/19`: **không chồng lấn**; dùng làm hai vSwitch khác nhau trong VPC.
- `10.80.0.0/16` và `172.30.0.0/20`: **không chồng lấn**; có thể dùng VPC và Service CIDR.
- `172.28.0.0/16` và `172.28.16.0/20`: **chồng lấn**; không được dùng làm Flannel Pod CIDR và Service CIDR của cùng cluster.

Không đánh giá chồng lấn dựa trên việc chuỗi bắt đầu bằng `10.` hay `172.`. Ví dụ `172.16.0.0/12` bao trùm **172.16.0.0 đến 172.31.255.255**; một Pod CIDR `172.20.0.0/16` sẽ chồng lấn nếu VPC là `172.16.0.0/12`.

### 3.2. Dải private IPv4 và kế hoạch dài hạn

Các không gian private phổ biến là `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`. Chọn **một phần đủ lớn, chưa trùng** trong kho địa chỉ doanh nghiệp (IPAM). Không nhất thiết sử dụng cả `/8`; một VPC `/16` hoặc vùng rộng hơn/nhiều secondary CIDR tùy nhu cầu thường dễ kiểm soát hơn.

**Không lấy địa chỉ minh họa trong bài để triển khai thật** nếu mạng văn phòng, VPN, CEN, VPC khác hoặc cluster hiện hữu đã dùng. Cần một bảng cấp phát tập trung và người phê duyệt.

## 4. Terway và Flannel: khác nhau từ nguồn cấp Pod IP

ACK Managed Cluster sử dụng **CNI plugin** để cấu hình mạng Pod. Hai lựa chọn chính được tài liệu Alibaba Cloud so sánh là **Terway** và **Flannel**.

| Tiêu chí | **Terway** | **Flannel trong ACK** |
| --- | --- | --- |
| Nguồn Pod IPv4 | VPC **pod vSwitch**, sử dụng ENI/private IP | **Container CIDR** logic riêng |
| Quan hệ Pod CIDR/VPC | Pod vSwitch thuộc CIDR VPC, tiêu thụ IP VPC | Container CIDR **không** được chồng lấn VPC CIDR |
| Định tuyến | Pod qua VPC/ENI theo datapath | ACK đặt route cho CIDR Pod mỗi node vào VPC route table |
| Mức sử dụng IP | Dễ hết IP VPC/vSwitch nếu sizing nhỏ | Cần đủ subnet Pod theo node, cộng giới hạn route table |
| Giới hạn Pod/node | Dựa trên số ENI/private IP và chế độ ENI của ECS | Do cấu hình **Number of Pods per Node** và subnet/route capacity |
| NetworkPolicy | Hỗ trợ ở **các chế độ Terway phù hợp**, cần bật/cấu hình | Không hỗ trợ native Kubernetes NetworkPolicy trong ACK Flannel theo tài liệu |
| IPv4/IPv6 dual-stack | Được hỗ trợ theo điều kiện | Không hỗ trợ |
| Fixed Pod IP, Pod-bound EIP | Có cơ chế được hỗ trợ theo mode | Không có tương đương trực tiếp |
| Multi-cluster routing | Có thể tiếp cận Pod IP qua VPC nếu route/SG/điều kiện đúng | Không mặc định hỗ trợ trực tiếp qua cluster khác |
| Mở rộng dải Pod IP | Có thể thêm **pod vSwitch** phù hợp AZ/điều kiện | Container CIDR không đổi; thường phải dựng lại cluster để cấp lớn hơn |
| Phù hợp | Microservices lớn, điều khiển network và cô lập tinh | Cluster đơn giản, quy mô nhỏ và ít yêu cầu điều khiển Pod network |

**Không gọi Flannel ACK là overlay VXLAN mặc định như mọi cài đặt upstream.** Alibaba Cloud dùng Flannel được sửa để tích hợp tuyến với VPC. Chi tiết mạng bên dưới khác với các tutorial cài Flannel tự quản trên máy vật lý.

### 4.1. Terway cũng có nhiều chế độ ENI

- **Shared ENI:** các Pod sử dụng những địa chỉ private IP của ENI trên worker node. Hiệu quả mật độ Pod, có thể dùng DataPath V2 tùy điều kiện OS/kernel/edition.
- **Exclusive ENI:** Pod có ENI riêng, tăng khả năng cô lập và hiệu năng theo workload nhưng tiêu tốn nhiều quota ENI hơn; số Pod/node có thể thấp hơn nhiều.
- **Trunk ENI/PodNetworking:** cơ chế gán đặc tính mạng riêng cho một số Pod, như vSwitch, SG và static IP khi mode/phiên bản hỗ trợ.

**Chú ý:** khả năng **NetworkPolicy** không đồng nhất giữa mọi chế độ Terway; tài liệu hiện hành nêu shared ENI hỗ trợ native NetworkPolicy, còn exclusive ENI có giới hạn. Khi thiết kế Zero Trust ở tầng Pod, phải xác nhận chế độ đã chọn.

### 4.2. Việc chọn CNI là quyết định trước tạo cluster

Không có phép chuyển đổi nóng từ Flannel sang Terway chỉ bằng đổi YAML `CNI`. Cần thiết kế **cluster mới và di chuyển workload** nếu thay đổi mô hình mạng là bắt buộc. Vì vậy quyết định CNI phải xét cả 12–24 tháng tăng trưởng, tuân thủ và khả năng tích hợp mạng.

## 5. Quy hoạch VPC, vSwitch và Availability Zone

VPC là tài nguyên **theo Region**, còn vSwitch thuộc **một AZ**. ACK cluster nhiều AZ chọn các vSwitch của các AZ tương ứng; node pool cần đủ IP ở từng AZ. Với Terway, còn phải có **pod vSwitch ở cùng AZ với node**, để ENI cấp Pod IP đúng mạng.

~~~mermaid
flowchart TB
    VPC["VPC 10.80.0.0/16 - Region được chọn"]
    VPC --> NA["AZ-A: node vSwitch 10.80.0.0/22"]
    VPC --> PA["AZ-A: pod vSwitch 10.80.32.0/19"]
    VPC --> NB["AZ-B: node vSwitch 10.80.4.0/22"]
    VPC --> PB["AZ-B: pod vSwitch 10.80.64.0/19"]
    NA --> N1["ECS nodes AZ-A"]
    NB --> N2["ECS nodes AZ-B"]
    PA --> P1["Terway Pod IPs AZ-A"]
    PB --> P2["Terway Pod IPs AZ-B"]
    N1 -. "Worker chạy Pod" .-> P1
    N2 -. "Worker chạy Pod" .-> P2
    P1 --> SVC["Service CIDR 172.30.0.0/20 (VIP logic)"]
    P2 --> SVC
~~~

### 5.1. Thiết kế cho sự cố một AZ

- Trải node pool và Pod replicas trên ít nhất **hai AZ khi có thể**; dùng topology spread constraints/pod anti-affinity để tránh mọi replica nằm chung node/AZ.
- Tính số IP **tại từng AZ**, không chỉ tổng IP cả VPC. AZ-A hết IP Pod thì AZ-B còn nhiều IP cũng không giải quyết được Pod được ràng buộc ở AZ-A.
- Dự phòng IP cho **rolling node pool upgrade, autoscaler burst, failover**, ENI phụ, pod hệ thống và các tài nguyên khác có thể dùng vSwitch.
- Có đủ IP không đồng nghĩa có sẵn **ECS instance stock**, vCPU quota hoặc khả năng phục vụ của database/Ingress.
- Nếu yêu cầu phục hồi cả Region, tạo VPC/cluster tại Region khác; VPC không thể kéo xuyên Region.

## 6. Ví dụ A – kế hoạch Terway VPC-native cho hai AZ

Giả sử xây một ACK cluster tên `ack-shop-terway` và các VPC khác không sử dụng những dải dưới đây.

| Loại | AZ | CIDR minh họa | Dùng để |
| --- | --- | --- | --- |
| VPC chính | Region | `10.80.0.0/16` | Bao toàn bộ subnet node và Pod |
| Node vSwitch A | AZ-A | `10.80.0.0/22` | ECS worker node A |
| Node vSwitch B | AZ-B | `10.80.4.0/22` | ECS worker node B |
| Pod vSwitch A | AZ-A | `10.80.32.0/19` | ENI/private IP của Pod tại A |
| Pod vSwitch B | AZ-B | `10.80.64.0/19` | ENI/private IP của Pod tại B |
| Service CIDR | Toàn cluster | `172.30.0.0/20` | VIP của các ClusterIP Service |
| IP của một node | AZ-A | `10.80.0.25` | Ví dụ ECS node |
| IP của một Pod | AZ-A | `10.80.32.50` | Ví dụ Pod được cấp từ pod vSwitch |
| IP của một Service | Logic | `172.30.0.11` | Ví dụ `catalog` Service |

Các dải **vSwitch không chồng lấn nhau**, đều nằm trong VPC. Service CIDR nằm **ngoài** VPC, không trùng Pod vSwitch. `/19` có 8.192 địa chỉ lý thuyết cho từng pod subnet; số thực tế còn phụ thuộc IP đã dùng/dự trữ, vSwitch và giới hạn ENI/ECS.

### 6.1. Đường đi mạng với Terway

~~~text
Client → ALB/Ingress → Service/Pod backend
                          ↓
           Pod IP 10.80.32.50 thuộc VPC
                          ↓
      ENI/private IP và security group phù hợp
                          ↓
               RDS private endpoint
~~~

Terway giúp Pod có địa chỉ nằm trong không gian VPC; có thể thiết lập kết nối riêng tới ECS/RDS hoặc Pod ở mạng kết nối khi route và SG/ACL được cho phép. **Không** có nghĩa mọi Pod tự công khai Internet hoặc được phép truy cập mọi RDS. IAM, security group, NetworkPolicy và DB whitelist vẫn độc lập.

### 6.2. Vì sao cần vSwitch Pod riêng?

Tách subnet node và Pod giúp dự toán sức chứa, áp dụng network controls và tránh một pool địa chỉ chung bị cạnh tranh quá mức. Theo cấu hình/edition, Pod có thể dùng vSwitch chuyên dụng; từng pod vSwitch vẫn phải **cùng AZ với node**. Trong production, chọn subnet có headroom đáng kể; hướng dẫn mở rộng pool Pod của ACK gợi ý subnet `/19` hoặc rộng hơn để tránh cạn IP khi tăng mật độ Pod.

### 6.3. Một tình huống khi scale

Node pool tăng từ 20 lên 100 worker, số Pod từ 500 lên 4.000. Nếu Pod vSwitch chỉ là `/24`, **256 địa chỉ lý thuyết** không thể đủ cho hàng nghìn Pod, dù VPC `/16` còn rất nhiều IP ở những subnet khác. Chỉ tăng `maxNodes` sẽ không giải quyết; cần thêm pod vSwitch theo hướng dẫn, điều chỉnh network config và xác nhận ENI mới thực sự dùng pool mở rộng.

## 7. Ví dụ B – Flannel với Container CIDR tách khỏi VPC

Với một cluster Flannel độc lập, sử dụng **một bộ CIDR khác hoàn toàn**:

| Loại | CIDR minh họa | Ghi chú |
| --- | --- | --- |
| VPC | `10.90.0.0/16` | Worker node IP từ VPC |
| Node vSwitch AZ-A | `10.90.0.0/22` | ECS nodes AZ-A |
| Node vSwitch AZ-B | `10.90.4.0/22` | ECS nodes AZ-B |
| Container/Pod CIDR | `172.28.0.0/16` | Pod IP là địa chỉ logic, **không** thuộc VPC |
| Service CIDR | `172.29.0.0/20` | VIP ClusterIP độc lập với hai dải trên |

Khi chọn **Flannel**, ACK chia **Container CIDR** thành các subnet theo node và thêm route của từng subnet Pod vào **VPC route table**. Trong mô hình lý thuyết `172.28.0.0/16` được chia thành subnet `/24`, có:

\[
2^{24-16}=256 \text{ subnet /24 lý thuyết.}
\]

Mỗi subnet `/24` có 256 địa chỉ lý thuyết, nhưng **không phải** tự động cho phép 256 Pod có workload trên mọi node. Giới hạn **Number of Pods per Node**, quota ACK, hệ thống, IP dự trữ, CPU/memory và VPC route table đều có thể giới hạn thấp hơn. ACK hỗ trợ cấu hình Pod/node 16, 32, 64, 128 hoặc 256 theo tài liệu, và giá trị được chọn **không đổi trực tiếp sau khi tạo cluster**.

~~~mermaid
flowchart TB
    VPC["VPC 10.90.0.0/16"]
    VPC --> NA["Node-A: 10.90.0.10"]
    VPC --> NB["Node-B: 10.90.4.10"]
    P["Flannel Container CIDR 172.28.0.0/16"] --> PA["Node-A: subnet 172.28.0.0/24"]
    P --> PB["Node-B: subnet 172.28.1.0/24"]
    PA --> NA
    PB --> NB
    NA --> ROUTE["VPC route table: Pod subnet → node"]
    NB --> ROUTE
    PA --> SVC["Service VIP 172.29.0.0/20"]
    PB --> SVC
~~~

**Sơ đồ chỉ minh họa ý tưởng route**, không phải dump route thật của ACK. Việc ánh xạ subnet `/24` vào node phụ thuộc cấu hình thực tế. Không tự thêm/xóa các route Flannel do ACK quản lý nếu chưa hiểu Cloud Controller Manager; những route thay đổi thủ công có thể bị controller ghi đè.

### 7.1. Vì sao Flannel scale bị giới hạn bởi VPC route table?

Mỗi node cần route cho dải Pod của node đó. Khi tăng node, số route tăng theo. Do đó thiết kế Flannel cần kiểm tra **route table quotas** và số node tối đa theo edition. Tài liệu so sánh ACK nêu quota route mặc định và khả năng nâng hạn có thể thay đổi; không lấy số node tối đa từ phép chia `/16` mà bỏ qua quota.

### 7.2. Điều gì không đổi được?

Flannel **Container CIDR** không thể được nới trực tiếp sau tạo cluster. Nếu đã dùng hết IP/khả năng cấp subnet, cần thiết kế **cluster mới với CIDR phù hợp** và migrate workload; việc chỉ thêm VPC vSwitch mới không mở rộng Container CIDR logic.

## 8. Service CIDR không phải Pod CIDR

Kubernetes **Service** tạo một điểm đến ổn định trừu tượng hóa tập Pod. Với Service loại **ClusterIP**, Kubernetes cấp một địa chỉ IP ảo từ **Service CIDR**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: default
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Sau khi tạo trong ACK cluster:

~~~text
Pod gọi: http://catalog.default.svc.cluster.local:80
                  ↓ DNS/CoreDNS
ClusterIP từ Service CIDR (ví dụ: 172.30.0.11)
                  ↓ kube-proxy/datapath/service balancing
Pod backend A (ví dụ: 10.80.32.50:8080)
     hoặc Pod backend B (ví dụ: 10.80.64.70:8080)
~~~

Service IP là **virtual IP trong cluster**; nó không tiêu thụ một địa chỉ ENI tại pod vSwitch và không phải IP của node. Pod A/B được tạo lại có thể đổi IP, nhưng tên Service và ClusterIP thường giữ nguyên đến khi Service bị xóa/tạo lại.

### 8.1. Các loại Service liên quan

| Loại | Có Service ClusterIP? | Mục đích |
| --- | --- | --- |
| **ClusterIP** | Có, theo mặc định | Giao tiếp nội bộ cluster |
| **NodePort** | Thường có ClusterIP kèm port node | Truy cập thông qua node IP + NodePort |
| **LoadBalancer** | Thường có ClusterIP kèm LB cloud | Đưa ứng dụng ra VPC/Internet theo loại LB và cấu hình |
| **Headless** (`clusterIP: None`) | **Không** có VIP | DNS trả endpoint/Pod IP theo service discovery |
| **ExternalName** | Không cấp VIP bình thường | DNS CNAME tới một tên miền khác |

**Ingress** là tài nguyên định tuyến HTTP/HTTPS, thường dùng controller ALB/Nginx trong ACK; không phải một dải IP ngang hàng với Service CIDR. Dùng Ingress/LoadBalancer để cấp điểm vào được hỗ trợ, **không** đưa `172.30.0.11` cho client từ Internet và mong nó truy cập được.

### 8.2. Quy tắc chọn Service CIDR

- Không chồng lấn với **VPC node/pod vSwitch** (Terway) hoặc với **VPC + Container CIDR** (Flannel).
- Không chồng lấn với mạng công ty/VPN/CEN mà Pod phải gọi, tránh định tuyến sai tới một `ClusterIP` thay vì máy thật.
- Đủ dung lượng cho **số Service tối đa**, kể cả Service hệ thống và các namespace mới.
- **Không đổi Service CIDR trực tiếp sau khi tạo cluster**, do đó phải dự toán tăng trưởng.
- Có thể chọn Service CIDR giống nhau ở **hai cluster tách biệt** vì ClusterIP mang tính cluster-local; nhưng để quản trị nhiều cluster/hybrid dễ dàng, nên cấp phát riêng nếu có dư địa. **Không** suy rằng ClusterIP của cluster A sẽ truy cập trực tiếp được từ cluster B vì hai cluster dùng cùng/khác CIDR.

Service CIDR `/20` có 4.096 địa chỉ **lý thuyết**. Số VIP cấp được thực tế thấp hơn vì có địa chỉ hệ thống/đã dùng và quy tắc cấp phát của Kubernetes. Với một ứng dụng 1.000 Deployment nhưng chỉ 200 Service, nhu cầu Service IP gần với 200 hơn là số Pod.

## 9. Chọn dải CIDR bằng bảng tránh xung đột

Trước khi bấm **Create ACK Cluster**, hãy lập một bảng có các cột:

| Mạng / mục đích | CIDR đang dùng | Region / chủ sở hữu | Có thể định tuyến tới ACK? | Được phép cấp lại? |
| --- | --- | --- | --- | --- |
| VPC production | `10.80.0.0/16` | Singapore, Platform | Có | Không |
| VPC staging | `10.81.0.0/16` | Singapore, QA | Qua peering nếu cấu hình | Không |
| IDC công ty | `10.200.0.0/16` | On-premises | Qua VPN/CEN | Không |
| Pod vSwitch Terway | `10.80.32.0/19`, `10.80.64.0/19` | ACK production | Có trong VPC | Không |
| Service VIP ACK production | `172.30.0.0/20` | ACK production | Chỉ nội bộ cluster | Không dùng làm mạng thật |
| Container CIDR cluster Flannel khác | `172.28.0.0/16` | Một cluster thí nghiệm độc lập | Theo tuyến cluster | Không cấp trùng cho network kết nối |

Các giá trị trong bảng đều **giả định** để luyện thiết kế; một triển khai thật cần tính cả mạng của đối tác, remote developer VPN, mạng đã import từ Express Connect/CEN, RDS whitelist và các cluster cũ.

### 9.1. Phạm vi trùng lấn được chấp nhận khác nhau

- **VPC và vSwitch của chính VPC:** phải chồng lấn theo quan hệ **subset** (vSwitch nằm trong VPC).
- **Hai vSwitch khác nhau trong cùng VPC:** không được chồng lấn.
- **Terway Pod IP và VPC:** là quan hệ subset do Pod IP lấy từ VPC, **không phải lỗi**.
- **Flannel Container CIDR và VPC:** **không** được chồng lấn.
- **Service CIDR và node/Pod address:** **không** được chồng lấn.
- **VPC/VPN/CEN/on-prem cần kết nối:** nên tránh chồng lấn trên mọi route thực; nếu buộc có, phải thiết kế dịch địa chỉ/tách dịch vụ, không mặc định peering/CEN giải quyết được.

## 10. Tính dung lượng Pod IP trước khi chọn subnet

Quy hoạch địa chỉ nên dựa vào **số node cực đại**, **mật độ Pod thực tế**, **Pod hệ thống**, **rollout surge** và **rủi ro mất AZ**, không chỉ số replica hiện có.

Một công thức lập kế hoạch gần đúng:

\[
\text{Pod IP cần dự phòng} \approx
\left\lceil
N_{\text{nodes max}}\times P_{\text{pods/node (kể cả system)}}\times
(1+h)
\right\rceil
\]

Trong đó `h` là hệ số tăng trưởng/surge, ví dụ 0,30 cho 30%. **Đây là mô hình quy hoạch**, không phải công thức quota chính thức của OSS/ACK. Cần bổ sung sự phân bố AZ, ENI và IP dự trữ.

**Ví dụ:** cluster có kế hoạch tối đa 120 node, bình quân 35 Pod/node tính cả workload và hệ thống, dự phòng 30%:

\[
120\times 35\times 1{,}30=5.460\text{ địa chỉ Pod.}
\]

Nếu chia đều sang hai AZ, nhu cầu bình quân là **2.730 Pod IP/AZ**. `/20` có 4.096 địa chỉ lý thuyết/AZ, nhưng `/19` có **8.192 địa chỉ lý thuyết/AZ** tạo thêm headroom cho tăng trưởng, failover và IP dự trữ. Nếu mong AZ còn lại gánh phần lớn Pod khi một AZ lỗi, còn phải tính lại **theo kịch bản AZ còn sống**, không lấy số bình quân làm bảo đảm HA.

### 10.1. Tính cả node IP và capacity ECS

Với Terway, tổng Pod IP không đủ để quyết định có chạy được 5.460 Pod hay không. Ví dụ một worker type có tối đa **8 ENI** và **30 private IP/ENI**:

~~~text
Shared ENI mode (công thức tham khảo ACK):
max container-network Pod/node = (EniQuantity - 1)
                                × EniPrivateIpAddressQuantity
                              = (8 - 1) × 30
                              = 210 Pod/node lý thuyết theo loại ECS

Exclusive ENI mode:
max Pod/node = EniQuantity - 1 = 7 Pod/node
~~~

Đây là **ví dụ sản phẩm từ tài liệu**, không thể áp dụng cho mọi instance family/mode. Kubelet, tài nguyên CPU/RAM, hostNetwork/system Pods, quota và các hạn chế khác có thể làm số **Pod chạy được thực tế thấp hơn**. Trước khi chọn instance family, xem **Terway Mode (Supported Pods)** trong ACK Console và giới hạn ENI của ECS.

### 10.2. Tính Service IP

Nếu dự kiến tối đa 600 Service nghiệp vụ và 100 Service hệ thống/nhóm khác, tổng khoảng 700 Service VIP. Một CIDR `/22` có 1.024 IP lý thuyết, nhưng margin có thể thấp cho nhiều năm mở rộng. Một `/20` có 4.096 IP lý thuyết, hợp lý hơn nếu kho CIDR còn trống. Các số **chỉ làm bài tập kích thước**, không thay kiểm tra quota `services` của Kubernetes/ACK.

### 10.3. Bảng capacity không được thiếu

| Hạn mức | Terway | Flannel | Nơi xem |
| --- | --- | --- | --- |
| Node IP vSwitch | Cần đủ | Cần đủ | VPC Console, available IPv4 addresses |
| Pod IP pool | Pod vSwitch thuộc VPC | Container CIDR theo node | VPC Console / ACK cluster network |
| Pod/node | ENI + secondary private IP limits, ENI mode | Number of Pods per Node | ACK node pool / ECS instance family |
| Node/cluster | Cluster quotas/edition | Cluster quotas + VPC route quota | ACK Quota Center / VPC route table |
| AZ failover | Đủ node + Pod IP **AZ còn lại** | Đủ node IP + Pod subnet/node quota | Node pool distribution và test |
| Service VIP | Service CIDR và service quota | Service CIDR và service quota | `kubectl get svc -A` và ACK |

## 11. Node autoscaling, rollout và những IP dễ quên

Khi một HPA tăng replica, scheduler có thể cần Pod IP mới. Khi Cluster Autoscaler mở node, hệ thống cần **node IP**, **ENI/private IP cho Pod (Terway)**, CPU/RAM, quota và AZ stock. Một node tạo thành công nhưng Pod vẫn Pending/ContainerCreating có thể là lỗi IP/ENI chứ không phải thiếu compute.

Các thành phần phải tính thêm:

- `kube-system` như CoreDNS, CNI, metrics/monitoring, controllers và DaemonSets.
- **Deployment rolling update** có `maxSurge`, tạo Pod mới trước khi xóa Pod cũ.
- Thêm node tạm để **node pool upgrade/drain**; Pod từ node cũ được phân phối lại.
- Job/CronJob nhiều Pod đồng thời, StatefulSet theo topology, service mesh sidecars (sidecar **không có Pod IP riêng**).
- Pod `hostNetwork: true` có cách dùng IP và quota khác, không suy mỗi Pod hostNetwork cấp một IP Pod riêng.
- Dịch vụ cloud tiêu thụ IP chung vSwitch, chẳng hạn ENI của ECS/Load Balancer/NAT hoặc các tài nguyên được hỗ trợ.

**Capacity phải được kiểm chứng theo từng vSwitch/AZ** và mỗi đợt scale. Cảnh báo trước khi “available IPs” về 0.

## 12. DNS và Service discovery: ứng dụng nên gọi bằng tên

CoreDNS phân giải tên Service thành ClusterIP hoặc endpoint theo loại Service:

~~~text
catalog.default.svc.cluster.local → ClusterIP catalog
catalog.default.svc                → cùng Service, tùy search domain
catalog                            → trong cùng namespace nếu DNS search phù hợp
~~~

Tên miền `cluster.local` là **mặc định phổ biến**, có thể khác theo cấu hình cluster. Không hardcode suffix nếu đội platform đã chọn cluster domain riêng. Khi ứng dụng API gọi `catalog`, DNS và Service vẫn hoạt động khi các Pod backend liên tục được thay.

### 12.1. Đường đi bốn kiểu request

| Request | Đích | Cần kiểm tra |
| --- | --- | --- |
| Pod A → Pod B bằng Pod IP | IP Pod cụ thể | CNI, route/ENI, NetworkPolicy/SG; Pod IP dễ đổi |
| Pod A → ClusterIP Service | VIP từ Service CIDR | CoreDNS nếu dùng tên, endpoints, kube-proxy/datapath, backend readiness |
| Pod A → RDS private endpoint | IP/hostname mạng VPC | Route, SG/DB whitelist, namespace policy, DNS |
| Internet → ứng dụng trong ACK | ALB/Ingress/LoadBalancer | DNS public, TLS, listener, routing, Service endpoints; **không** trỏ vào ClusterIP |

**Không dùng `ping` tới ClusterIP làm phép thử Service chuẩn.** Ping dùng ICMP trong khi Service thường chuyển tiếp TCP/UDP. Hãy kiểm tra DNS, kết nối đến đúng **port/protocol** và endpoint có Ready.

## 13. Ingress và egress: pod IP không đồng nghĩa public IP

### 13.1. Đường vào (north-south)

Một web service có thể công khai qua **ALB Ingress** hoặc `Service type: LoadBalancer` được ACK tích hợp với dịch vụ SLB phù hợp. ALB tiếp nhận HTTP/HTTPS từ client và định tuyến về backend theo các chế độ được hỗ trợ.

~~~mermaid
flowchart LR
    U["Client Internet"] --> DNS["DNS api.example.com"]
    DNS --> LB["ALB HTTPS + Ingress rules"]
    LB --> S["Kubernetes Service / backend endpoints"]
    S --> P1["Pod backend A"]
    S --> P2["Pod backend B"]
~~~

**Không mặc định ALB Ingress hoạt động giống nhau với Terway và Flannel.** Tài liệu so sánh CNI cho biết ở Flannel, ALB Ingress chỉ có thể forward theo **NodePort/LoadBalancer Service** trong phạm vi hỗ trợ, không forward trực tiếp tới ClusterIP như một số chế độ Terway. Kiểm tra controller version và cách chọn backend trước khi thiết kế.

### 13.2. Đường ra (egress)

Để Pod private gọi image registry, API internet hoặc tải package, có thể cần **Internet NAT Gateway + EIP + SNAT**, hoặc các endpoint private nếu dịch vụ hỗ trợ.

| CNI | Dải cần đưa vào phạm vi SNAT phù hợp | Vì sao |
| --- | --- | --- |
| **Terway** | **Node vSwitch và Pod vSwitch** | Pod ra mạng với địa chỉ private của Pod/ENI theo datapath hỗ trợ |
| **Flannel** | **Node vSwitch** | Lưu lượng Pod ra ngoài thường được SNAT qua node IP |

Nếu thêm pod vSwitch mới mà quên SNAT, Pod có thể **chạy và gọi Service nội bộ được** nhưng không truy cập Internet. Đồng thời, RDS whitelist/SG có thể nhìn thấy **Pod IP** (Terway) hoặc **node IP** (Flannel); thay đổi datapath/secondary CIDR có thể ảnh hưởng source IP thực tế. Kiểm chứng qua flow/log/test thay vì luôn giả định một source IP.

### 13.3. Không dùng NAT thay route/hệ thống bảo mật

- NAT Gateway **egress** không làm Service ClusterIP có thể truy cập từ Internet.
- Nếu RDS nằm trong VPC cùng Region, ưu tiên private endpoint; không ép traffic nội bộ đi ra EIP rồi quay lại.
- Với image pull, sử dụng đường ACR/private endpoint được hỗ trợ khi phù hợp, giảm phụ thuộc Internet.
- Theo dõi NAT SNAT connections/ports, public bandwidth và IP bảo vệ/allowlist phía đối tác.

## 14. NetworkPolicy, security group và RAM ở các lớp khác nhau

**Security group** kiểm soát lưu lượng trên tài nguyên VPC/ENI/node theo cơ chế Alibaba Cloud; **Kubernetes NetworkPolicy** kiểm soát lưu lượng giữa Pod/namespace khi CNI hỗ trợ; **RAM** quyết định quyền gọi API cloud/ACK; **RBAC** quyết định ai được thay Kubernetes objects.

| Lớp | Ví dụ | Không thay thế |
| --- | --- | --- |
| VPC CIDR/route | Pod CIDR không trùng với IDC, subnet đúng AZ | Không tự chặn ứng dụng độc hại |
| SG / NACL | Chỉ cho Pod hoặc node gọi cổng RDS 3306 theo nguồn thật | Không biết user nào được xem đơn hàng |
| NetworkPolicy | Frontend chỉ gọi backend TCP 8080 trong namespace | Không cấp quyền chỉnh sửa cluster |
| Kubernetes RBAC | Dev chỉ được cập nhật Deployment của namespace mình | Không thay mã hóa/TLS |
| RAM / STS | Node/Pod identity chỉ gọi API OSS đúng bucket/prefix | Không thay rule network hoặc quyền RDS |
| TLS/application auth | Mã hóa, JWT, mTLS, user permission | Không sửa xung đột CIDR hay thiếu IP |

### 14.1. Ví dụ NetworkPolicy minh họa cho Terway phù hợp

Tài nguyên sau chỉ cho ingress TCP 8080 tới các Pod `app: catalog` từ Pod gắn nhãn `role: frontend` trong **cùng namespace**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow-frontend
  namespace: default
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

**Lưu ý:** chính sách mẫu có thể làm các nguồn khác, kể cả probe/controller, không truy cập được ứng dụng. Phải đánh giá path từ ALB/kubelet, metrics và các policy cùng áp dụng. Trước khi áp dụng production, xác nhận **Terway shared ENI/NetworkPolicy enabled** và thực hiện smoke test. **Không** chỉ apply NetworkPolicy lên cluster Flannel rồi tin rằng nó sẽ có hiệu lực.

### 14.2. Quy hoạch quyền khi tăng số cluster

Không mở rộng SG bằng `0.0.0.0/0` chỉ vì chưa chắc Pod source IP nào. Ghi rõ node vSwitch, pod vSwitch, NS, ứng dụng, owner và kết nối được chấp thuận. Với multi-tenant production, cân nhắc isolation bằng namespace + NetworkPolicy + RBAC, hoặc VPC/cluster tách riêng khi yêu cầu mạnh hơn.

## 15. Nhiều ACK cluster, kết nối VPC khác và mạng on-premises

Một doanh nghiệp có thể có các cluster:

- `ack-shop-prod`: xử lý đơn hàng ở VPC production.
- `ack-shop-staging`: chạy kiểm thử, có thể ở VPC staging.
- `ack-analytics`: tiêu thụ sự kiện và kết nối tới nguồn dữ liệu tại on-premises.

Khi **VPC peering, Cloud Enterprise Network (CEN), VPN Gateway hoặc Express Connect** nối các mạng, những **CIDR thực sự được định tuyến** phải được cấp phát tránh trùng. Với Flannel, ACK đưa **Pod subnets** vào VPC route table; với Terway, Pod IP là IP thuộc VPC. Route connectivity khác nhau nên phải vẽ đường đi cả hai chiều.

### 15.1. Một ma trận kết nối mẫu

| Nguồn | Đích | Kết nối nên dùng | Điều không được suy luận |
| --- | --- | --- | --- |
| Pod Terway → RDS trong VPC | Private RDS endpoint | VPC route + SG/database whitelist | Không phải Pod nào cũng tự được DB cho phép |
| Pod Flannel → ECS cùng VPC | IP ECS private | VPC route do ACK quản lý, SG | Không có nghĩa ECS nhìn thấy đúng Pod source IP |
| Cluster A → Service ở Cluster B | Private LB/Ingress hoặc giải pháp service mesh/multicluster được hỗ trợ | Endpoint có định danh và route rõ | Không gọi trực tiếp **ClusterIP** của Cluster B từ A |
| VPC production → IDC | CEN/VPN/Express Connect với route có chủ đích | CIDR không trùng, route hai chiều và policy | Tạo CEN không tự làm mọi Pod route thông suốt |
| Internet → API trên ACK | ALB/Ingress/Service LoadBalancer | DNS/TLS/access policy | Không truy cập trực tiếp Service CIDR |

**Service CIDR ở hai cluster có thể trùng vì Service VIP là cluster-local**, nhưng nếu muốn vận hành qua nhiều vùng, DNS liên cluster hoặc dịch vụ lai, quy hoạch khác nhau giúp tránh nhầm. Dù Service CIDR không route như VPC, vẫn phải tránh nó trùng với những địa chỉ **mà Pod cần truy cập** (ví dụ RDS/IDC).

### 15.2. Static Pod IP có phải giải pháp cho đối tác whitelist?

Trong Terway, chế độ Trunk ENI/PodNetworking được hỗ trợ có thể gán **static IP** cho một số Pod và subnet/SG riêng. Tuy nhiên một static IP liên quan đến scheduling, AZ, ENI quota và khả năng failover. Với nhiều đối tác chỉ chấp nhận một nguồn public IPv4, cách hợp lý hơn thường là **SNAT qua EIP của NAT Gateway** và kiểm soát ứng dụng, không cố đưa toàn bộ Pod thành một nhóm static IP public.

## 16. Khi mạng VPC thiếu địa chỉ: secondary CIDR và thêm pod vSwitch

**VPC primary CIDR** được chọn khi tạo VPC. Khi còn không đủ không gian, Alibaba Cloud hỗ trợ cấu hình **secondary IPv4 CIDR** trong các điều kiện sản phẩm. Có thể tạo **vSwitch mới từ secondary CIDR**, chọn vào node pool hoặc Terway pod pool theo hướng dẫn.

~~~mermaid
flowchart LR
    FULL["Pod vSwitch AZ-A còn rất ít IP"] --> CHECK{"VPC còn CIDR trống?"}
    CHECK -->|Có| VSW["Tạo pod vSwitch mới cùng AZ"]
    CHECK -->|Không| SEC["Đánh giá VPC secondary CIDR"]
    SEC --> VSW
    VSW --> CNI["Cập nhật Terway network config"]
    CNI --> NEW["ENI/node mới nhận IP từ vSwitch mới"]
    NEW --> TEST["Kiểm Pod IP, route, SNAT và SG"]
~~~

**Điểm dễ sai:** với Terway, thay cấu hình vSwitch **không chuyển địa chỉ của các ENI đang tồn tại**. Pod/ENI mới tạo mới có thể dùng cấu hình mới; một số node cũ có thể cần kế hoạch rolling restart/recreate ENI dưới kiểm soát để nhận pool mới. **Không** xóa ENI hoặc Pod mạng tùy tiện trên production.

Khi thêm subnet thuộc secondary CIDR, phải kiểm tra:

1. VPC routes và tuyến CEN/VPN/peering cho CIDR mới (cả chiều đi và chiều về).
2. Node pool đã chọn vSwitch mới; Pod vSwitch cùng AZ.
3. SNAT trên NAT Gateway cho subnet mới; với Terway thường gồm **node lẫn pod vSwitch**.
4. SG/NACL/DB whitelist bao phủ nguồn mới, không vô tình mở quá rộng.
5. Quota/IPv4 available count, ENI limits, ECS stock và DNS/endpoint.
6. Những cluster tạo trên phiên bản cũ có thể cần **hỗ trợ sản phẩm** trước khi thêm node từ secondary CIDR; kiểm tra tài liệu hiện hành.

**Nếu đang dùng Flannel**, thêm vSwitch thuộc secondary CIDR có thể giúp tăng **node IP**, nhưng **không** tăng Container CIDR Pod vốn cố định. Phải tính hai giới hạn tách biệt.

## 17. IPv6 dual-stack có giải quyết thiếu IPv4 không?

ACK hỗ trợ **IPv4/IPv6 dual-stack trong Terway** ở các phiên bản/Region/OS đáp ứng điều kiện, không áp dụng như vậy cho ACK Flannel. Khi bật dual-stack:

- VPC/vSwitch cần hỗ trợ IPv6; node/Pod nhận địa chỉ IPv6 theo mô hình Terway tương ứng.
- Có **IPv6 Service CIDR** để Service có virtual IPv6 address.
- Theo hướng dẫn network planning, Service IPv6 CIDR có thể dùng **ULA thuộc `fc00::/7`** với prefix phù hợp (tài liệu ACK nêu **`/112` đến `/120`**), và số địa chỉ phải phù hợp với Service IPv4 pool.
- Phải kiểm tra `ipFamilies`, `ipFamilyPolicy`, CoreDNS, SDK, health checks, security group, routes và ứng dụng lắng nghe IPv6.
- IPv6 không tự cấp Internet bandwidth/public reachability: cần cấu hình quyền, tuyến và public bandwidth khi có yêu cầu.

**Không bật dual-stack chỉ để chữa một lỗi subnet IPv4 đã thiết kế sai** mà chưa đánh giá ảnh hưởng backend: RDS/OSS endpoint, service dependencies và ứng dụng có thể vẫn chỉ hỗ trợ IPv4. Nhu cầu khả năng kết nối IPv6 nên được xác định trước khi tạo cluster.

## 18. Tài liệu quy hoạch nên có trước Create Cluster

Một bản thiết kế network ACK có thể được duyệt dưới dạng bảng:

~~~yaml
# Tài liệu IPAM minh họa, KHÔNG phải manifest gửi thẳng cho ACK OpenAPI.
cluster:
  name: ack-shop-prod
  region: ap-southeast-1
  cni: terway
  ipFamily: ipv4
  vpcCidr: 10.80.0.0/16
  serviceCidr: 172.30.0.0/20
  zones:
    - name: zone-a
      nodeVSwitchCidr: 10.80.0.0/22
      podVSwitchCidr: 10.80.32.0/19
      plannedMaxNodes: 60
      plannedPeakPods: 2730
    - name: zone-b
      nodeVSwitchCidr: 10.80.4.0/22
      podVSwitchCidr: 10.80.64.0/19
      plannedMaxNodes: 60
      plannedPeakPods: 2730
  connectivity:
    onPremisesCidr: 10.200.0.0/16
    egressViaNatGateway: true
    podAndNodeSnat: true
  controls:
    requireRbac: true
    networkPolicyMode: terway-shared-eni
    ipExhaustionAlertThresholdPercent: 20
  owner: platform-team
~~~

Hai tên AZ trong YAML là **biến logic**; khi triển khai phải lấy mã AZ/vSwitch **thật** được Region hỗ trợ. Cả `plannedMaxNodes`, `plannedPeakPods` và ngưỡng alert đều là giả định cần kiểm tra qua load test/IP usage.

### 18.1. Checklist thiết kế trước khi tạo

- [ ] Đã chọn **Region** theo dịch vụ, độ trễ, quy định dữ liệu và ngân sách.
- [ ] Đã chọn **VPC** và kiểm tra tất cả mạng đang/định kết nối qua CEN/VPN/peering.
- [ ] Đã chọn **Terway hay Flannel** theo chức năng NetworkPolicy, EIP, IPv6 và khả năng scale.
- [ ] Các vSwitch node nằm **đúng AZ**, CIDR không chồng lấn nhau và còn IP.
- [ ] Nếu Terway, có **pod vSwitch phù hợp tại mỗi AZ**, dung lượng đủ cả thời điểm failover.
- [ ] Nếu Flannel, **Container CIDR** không trùng VPC và không trùng Service CIDR.
- [ ] Service CIDR không trùng dải VPC/Pod/mạng mà Pod cần gọi.
- [ ] Đã tính **max nodes, max pods/node, surge/headroom, quota ENI và quota route**.
- [ ] Đã tính Service count (bao gồm Service hệ thống) và quota namespace/workload.
- [ ] Có thiết kế **NAT/SNAT**, private endpoint, DNS và Ingress đúng CNI.
- [ ] Có SG, NetworkPolicy phù hợp, RBAC và RAM least privilege.
- [ ] Đã kiểm tra cách mở rộng IP và điều gì phải **migrate cluster** mới sửa được.
- [ ] Có owner, change record, test plan, budget và lịch kiểm tra capacity.

## 19. Các bước cấu hình trong ACK Console

Đây là hướng dẫn **mô tả**, không tạo tài nguyên thật. Tên màn hình và tùy chọn có thể khác nhau theo phiên bản console:

1. Vào **Virtual Private Cloud (VPC)**, tạo/chọn VPC và vSwitch node theo các AZ đã duyệt.
2. Nếu chọn **Terway**, tạo các **pod vSwitch** cùng AZ và có khoảng địa chỉ đủ; kiểm tra chúng không chồng lấn node vSwitch hoặc Service CIDR.
3. Mở **Container Service for Kubernetes (ACK) → Clusters → Create**, chọn **ACK Managed Cluster** (và edition phù hợp mục tiêu).
4. Chọn Region/VPC, các vSwitch, security group/node pool ban đầu và kiểm tra IP trống.
5. Tại phần Network, chọn **Terway** hoặc **Flannel**; với Terway chọn pod vSwitch theo AZ, với Flannel nhập **Container CIDR** và **Number of Pods per Node**.
6. Nhập **Service CIDR** đã cấp phát. Nếu bật IPv6 dual-stack, kiểm tra thêm IPv6 pools và hỗ trợ của Terway.
7. Chọn cách tạo/điều khiển **NAT Gateway** hoặc tích hợp mạng Internet phù hợp. Nếu dùng NAT hiện hữu, kiểm tra node/pod vSwitch trong SNAT policy.
8. Xem chi tiết trước khi xác nhận: **VPC CIDR, CNI, Container CIDR, Service CIDR, AZ, quota và chi phí**.
9. Tạo cluster, node pools; đợi các thành phần hệ thống, CNI và DNS Running/Ready.
10. Xác minh địa chỉ thực tế và traffic theo checklist ở mục 20–21. **Không** coi cluster trạng thái Running là bằng chứng mọi Pod đã có IP/Internet.

### 19.1. Điểm không nên sửa sau khi cluster đang chạy

- **CNI network plugin** không chuyển đổi trực tiếp.
- **Flannel Container CIDR** và số Pod/node do người quản trị chọn khi tạo bị giới hạn thay đổi.
- **Service CIDR** không thể sửa trực tiếp sau tạo.
- **Terway pod vSwitch pool** có thể mở rộng có điều kiện; những ENI cũ không tự chuyển subnet.

Nếu làm sai các thông số bất biến, lập **kế hoạch tạo cluster mới + di chuyển ứng dụng + kiểm thử cutover** thay vì chỉnh tay các bảng mạng hệ thống.

## 20. Bài thực hành: kiểm tra địa chỉ Pod và Service bằng kubectl

**Mục tiêu:** tạo một Deployment và Service trong **namespace lab** của cluster đã được cấp quyền, xác nhận ClusterIP thuộc Service CIDR, Pod IP thuộc pool của Terway/Flannel và ứng dụng có thể gọi nhau qua DNS.

**Điều kiện:** ACK cluster sandbox hoạt động, `kubectl` có kubeconfig và RBAC namespace, có đường tải image phù hợp, không cài đặt hệ thống mới vào production.

### 20.1. Quan sát mạng trước khi triển khai

~~~bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get svc -A -o wide
kubectl get endpointslices -A

# Đối chiếu tổng Pod theo node và xem sự kiện khi có lỗi scheduling.
kubectl describe node <node-name>
kubectl get events -A --sort-by=.lastTimestamp
~~~

Giá trị `<node-name>` phải thay bằng tên node thật. Không gửi kubeconfig, token hoặc private key vào ticket công khai.

### 20.2. Deployment và ClusterIP Service mẫu

Lưu đoạn sau vào tệp manifest của **môi trường lab riêng do người học quản lý**; worker của bài không tạo thêm bất kỳ file nào:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ack-net-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: ack-net-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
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
  name: catalog
  namespace: ack-net-lab
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

**Lưu ý lab:** image Nginx công khai có thể không được kéo nếu cluster thiếu egress hoặc chính sách registry; trong production nên dùng image có digest được phê duyệt và registry ACR/private mirror đúng vùng. Đây chỉ là ứng dụng HTTP thử nghiệm.

### 20.3. Kiểm tra kết quả

~~~bash
kubectl apply -f ack-net-lab.yaml

kubectl -n ack-net-lab get deployments,pods,svc -o wide
kubectl -n ack-net-lab get endpointslices
kubectl -n ack-net-lab rollout status deployment/catalog

# Chạy pod thử nghiệm tạm trong sandbox, cần image pull và RBAC cho phép.
kubectl -n ack-net-lab run netcheck \
  --rm -it --restart=Never --image=busybox:1.36 -- sh

# Bên trong shell pod netcheck:
nslookup catalog.ack-net-lab.svc.cluster.local
wget -qO- http://catalog.ack-net-lab.svc.cluster.local/
~~~

**Kỳ vọng:**

- Deployment có **3 replicas Ready**, mỗi Pod có Pod IP.
- Service `catalog` có **ClusterIP** thuộc Service CIDR của cluster; không phải một Pod IP.
- Với **Terway**, Pod IP thuộc một **pod vSwitch** trong VPC và đúng AZ của node.
- Với **Flannel**, Pod IP thuộc **Container CIDR logic** chứ không thuộc VPC vSwitch.
- DNS Service phân giải và request HTTP trả response từ một backend Ready.

Nếu Nginx chưa Ready, EndpointSlice có thể thiếu backend và request tới Service lỗi; lỗi đó **không đủ** để kết luận CIDR bị chồng lấn.

### 20.4. Dọn lab

Sau khi ghi kết quả, nếu namespace **chỉ** chứa tài nguyên sandbox của bài, xóa bằng cơ chế đã được phê duyệt:

~~~bash
# Chỉ trong cluster lab, không áp dụng cho namespace có workload của người khác.
kubectl delete namespace ack-net-lab
~~~

Lưu lại bảng cấp phát/số IP sử dụng trước và sau; kiểm tra không còn Pod demo hoặc Service LoadBalancer/EIP phát sinh ngoài dự tính.

## 21. Bài thực hành thiết kế: Terway và Flannel cho cùng workload

Giả sử hệ thống cần:

- 80 node ở trạng thái bình thường; có thể tăng đến **120 node**.
- Mỗi node tối đa **35 Pod** tính cả Pod hệ thống/DaemonSet.
- Khi nâng cấp cần thêm **30%** Pod capacity.
- Hai AZ (mục tiêu thêm AZ thứ ba trong tương lai).
- Khoảng **500 Kubernetes Service**, dự tính tăng đến 900.
- Kết nối tới RDS private, OSS/ACR và mạng IDC `10.200.0.0/16`.

**Bài toán Terway:**

1. Dùng VPC `10.80.0.0/16`; cấp node vSwitch và pod vSwitch không trùng nhau theo từng AZ.
2. Tính **5.460 Pod IP** ở mức tổng từ mục 10; khi mất một AZ, tính lại nhu cầu một AZ nếu ứng dụng phải phục hồi tại đó.
3. Chọn **Pod vSwitch `/19` cho mỗi AZ** trong ví dụ; xác nhận mức tiêu thụ IP thực và không gian để mở AZ thứ ba.
4. Chọn ECS instance type có ENI/private IP quota đủ để chạy 35 Pod/node; đừng chỉ kiểm `CPU/RAM`.
5. Chọn Service CIDR `172.30.0.0/20` không trùng IDC/VPC/Pod.
6. Kiểm NAT SNAT cho **node và pod vSwitch**, SG/DB whitelist dựa trên nguồn IP thực.

**Bài toán Flannel:**

1. Dùng VPC `10.90.0.0/16` và Container CIDR `172.28.0.0/16`.
2. Xác định Number of Pods per Node phù hợp: **64** là một ứng viên khi dự tính tối đa 35 Pod/node và cần margin, nhưng không phải mức tối ưu tự động.
3. Tính số **node subnet** từ Container CIDR, số route VPC cần và giới hạn cluster.
4. Chọn Service CIDR `172.29.0.0/20`.
5. Kiểm NAT SNAT cho **node vSwitch**, không nhầm với pod vSwitch Terway.
6. Ghi rõ: nếu muốn tăng Container CIDR hoặc đổi CNI, phải lên kế hoạch migrate cluster.

**Kết luận thực hành:** cả hai lựa chọn có thể đáp ứng demo 120 node **nếu đủ quota thật**, nhưng khác nhau về Pod IP nguồn, NetworkPolicy, IPv6, đường đi egress, cách mở rộng và vận hành.

## 22. Ma trận kiểm thử mạng ACK

| ID | Kiểm thử | Kỳ vọng |
| --- | --- | --- |
| N01 | `kubectl get nodes -o wide` | Node IP thuộc vSwitch node đúng AZ |
| N02 | `kubectl get pods -A -o wide` trong Terway | Pod IP thuộc pod vSwitch VPC phù hợp AZ |
| N03 | Pod IP trong Flannel | Pod IP nằm trong Container CIDR, node có tuyến phù hợp |
| N04 | `kubectl get svc -A` | ClusterIP nằm trong Service CIDR, không chồng lấn Pod/node |
| N05 | Pod A gọi Service DNS | CoreDNS resolve và traffic tới endpoint Ready |
| N06 | Pod gọi RDS private endpoint | Route/SG/DB whitelist đúng; TLS/auth hoạt động |
| N07 | Pod gọi dịch vụ Internet được cho phép | SNAT qua dải node/pod phù hợp CNI; không timeout |
| N08 | Scale Deployment tăng Pod | Pod mới được cấp IP, Pod Ready, không bị IP exhaustion |
| N09 | Scale node pool/thêm AZ | Node và Pod nhận IP từ các pool của AZ mới |
| N10 | Mất một node trong sandbox | Replica chuyển sang node khác, vẫn còn đủ Pod IP |
| N11 | NetworkPolicy cho phép/chặn trong Terway | Tác dụng đúng theo label/port, không chặn DNS ngoài dự kiến |
| N12 | Client Internet gọi ClusterIP trực tiếp | **Không** được thiết kế để truy cập; dùng ALB/Ingress |
| N13 | Pod bị image pull error | Kiểm DNS/NAT/ACR trước khi quy kết CNI/IP |
| N14 | Thêm pod vSwitch Terway | **ENI/Pod mới** được cấp IP từ pool mở rộng; ENI cũ không đổi |
| N15 | Kiểm subnet CIDR xung đột với IDC | Không có route chồng lấn, kết nối hai chiều theo chính sách |

**Ghi chú:** đây là tiêu chí nghiệm thu, không phải kết quả đã đo trên cloud thật. Chỉ thử những thay đổi phá hủy, failover hoặc NetworkPolicy nghiêm ngặt trong sandbox/staging được phê duyệt.

## 23. Xử lý sự cố: Pod Pending, ContainerCreating và Service unreachable

### 23.1. Bảng triệu chứng và nguyên nhân

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| Pod **Pending** | Thiếu CPU/RAM, node không phù hợp affinity/taint, pod quota | `kubectl describe pod`, `kubectl get events`; chưa đủ bằng chứng là lỗi IP |
| Pod **ContainerCreating** lâu với Terway | Pod vSwitch thiếu available IP, ENI private IP quota hoặc API lỗi | `kubectl describe pod`, Terway logs, VPC available IP |
| `InvalidVSwitchId.IpNotEnough` | VSwitch thiếu địa chỉ trống | Tăng IP pool bằng pod vSwitch/secondary CIDR đúng AZ |
| Một AZ không cấp được Pod IP | Quên pod vSwitch cùng AZ hoặc subnet AZ đó cạn | So node AZ và Terway vSwitch mapping |
| Đã thêm pod vSwitch nhưng Pod vẫn dùng subnet cũ | ENI cũ vẫn giữ subnet trước đó | Kiểm ENI mới, rollout/rolling thay node theo hướng dẫn |
| Flannel Pod không liên lạc khác node | VPC route thiếu/xung đột hoặc giới hạn route | Xem Flannel/CCM, VPC route table, không sửa route tùy ý |
| Pod gọi ClusterIP bị timeout | Service không có Ready endpoint, kube-proxy/datapath, policy chặn | `get svc,endpointslices,pods`, network policy |
| Service DNS không phân giải | CoreDNS lỗi, policy chặn UDP/TCP 53 hoặc search domain | Kiểm CoreDNS, `nslookup`, DNS config |
| Pod gọi RDS 403/timeout | SG/DB whitelist thiếu pod/node CIDR hoặc route | Xác định source IP thực, route và policy |
| Pod gọi Internet không được | NAT SNAT chưa bao phủ pod vSwitch mới (Terway) hoặc node vSwitch (Flannel) | NAT Console, EIP, route, DNS, policy |
| ALB Ingress không route đúng tới backend | CNI/mode của ALB controller, Service type hoặc EndpointSlice sai | So Terway/Flannel, Service target, listener logs |
| Cùng CIDR với VPN/IDC | Route bị xung đột, traffic đi sai nơi | Kiểm IPAM và route hai chiều, kế hoạch renumber |

### 23.2. Runbook chẩn đoán theo lớp

1. **Chốt phạm vi**: Pod, namespace, node, AZ, cluster ID, thời điểm UTC và request lỗi; phân biệt tạo Pod mới hay Pod đang Running mất kết nối.
2. **Kiểm scheduler**: `kubectl describe pod -n <ns> <pod>`; nếu Pending do insufficient CPU/memory/taint, sửa đúng nguyên nhân trước.
3. **Kiểm CNI**: Terway hay Flannel, version add-on và DaemonSet Pods; phân tích sự kiện `FailedCreatePodSandBox`/IP allocation nếu có.
4. **Kiểm subnet/IP**: VPC Console → vSwitches → available IP, phân theo AZ và node/pod pool. Với Terway xem ENI quota/secondary IP.
5. **Kiểm route**: VPC route table và các tuyến CEN/VPN/peering; với Flannel kiểm routes do CCM quản lý, không tự sửa trong incident khi chưa có change plan.
6. **Kiểm Service**: `kubectl get svc/endpointslices`, labels/selectors, readiness, targetPort, policy.
7. **Kiểm DNS**: CoreDNS Ready, `nslookup` đúng namespace/domain, DNS packet 53 không bị chặn.
8. **Kiểm security**: SG, NACL, NetworkPolicy, whitelist RDS, source IP thực, source NAT.
9. **Kiểm egress**: NAT SNAT đúng CNI và vSwitch mới, EIP/bandwidth, image registry/ACR và private endpoint.
10. **Khôi phục có kiểm soát**: sửa nhỏ nhất (pool, rule, route, DNS, workload), đo lại Pod startup/HTTP/TCP, ghi nguyên nhân, tránh xóa cluster khi chưa có phương án.

### 23.3. Lệnh thu thập thông tin an toàn

~~~bash
kubectl -n ack-net-lab describe pod <pod-name>
kubectl -n ack-net-lab get events --sort-by=.lastTimestamp
kubectl -n ack-net-lab get svc catalog -o yaml
kubectl -n ack-net-lab get endpointslices -o wide
kubectl get nodes -L topology.kubernetes.io/zone -o wide

# Thông tin về thành phần mạng; tên Deployment/DaemonSet tùy ACK version.
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get daemonsets
~~~

Với Terway, xem logs của Pod Terway trên node bị lỗi và error code cấp IP. Không tự chạy lệnh xóa toàn bộ Terway DaemonSet hoặc sửa ConfigMap hệ thống vì có thể gây gián đoạn mạng diện rộng.

## 24. Quan sát sức chứa IP, hiệu năng và chi phí

### 24.1. Cần đo những gì?

| Đối tượng | Chỉ số | Khi nào cần cảnh báo |
| --- | --- | --- |
| VPC node vSwitch | Available IP addresses/node IP usage | Thấp dưới headroom cho autoscaling và upgrade |
| Terway pod vSwitch | Available Pod IP pool, số ENI và private IP đã cấp | Có xu hướng hết trước thời điểm scale peak |
| ECS worker | ENI quota, max Pods, CPU, memory | Pod chạm quota dù VPC còn IP |
| Flannel | Container CIDR cấp phát, route entries/VPC quota | Sắp hết subnet/node slots hoặc route quota |
| Service CIDR | Số ClusterIP Services, Service quota | Gần capacity, không tạo được Service |
| Kubernetes | Pending/ContainerCreating Pods, FailedCreatePodSandBox | Tăng đột biến, kéo dài hơn SLO |
| DNS/CoreDNS | Error rate, latency, request load | Service discovery chậm hoặc thất bại |
| NAT/EIP | SNAT coverage, connections, bandwidth, cost | Pod tạo được nhưng không egress |
| Security/route | Thay đổi SG, route, vSwitch, CNI config | Có thay đổi chưa được duyệt hoặc lỗi liên vùng |

Ngưỡng ví dụ: cảnh báo khi Pod vSwitch còn **dưới 20% địa chỉ trống**, nhưng còn phải so **số IP cần cho đợt autoscaling lớn nhất**. Với một subnet 8.192 IP, 20% có thể là nhiều; với subnet nhỏ vài trăm IP, 20% có thể không đủ cho một đợt rollout. Tốt hơn dùng **time to exhaustion** dựa trên tốc độ tăng Pod IP và dự báo giờ cao điểm.

### 24.2. Liên hệ tới chi phí

- VPC/vSwitch và các CIDR là tài nguyên mạng logic; phần chi phí lớn thường nằm ở **ECS node, EIP, NAT Gateway, ALB/NLB, cross-zone/cross-region data transfer, logs** và addon được tính phí.
- Terway có thể làm tăng nhu cầu **địa chỉ VPC và ENI**, nhưng không nên hiểu mỗi private IP đều có một khoản phí độc lập giống EIP.
- Flannel có thể giảm nhu cầu VPC IP cho từng Pod, nhưng giới hạn routing/quota và khả năng điều khiển network có thể ảnh hưởng chi phí vận hành.
- Mở rộng pod vSwitch không tự động tăng hóa đơn theo số IP chưa dùng; **tăng số Pod/ECS, NAT traffic và cloud LBs** mới là các tác nhân chi phí cần dự báo.
- Khi dùng nhiều AZ, phải tính data transfer giữa AZ theo quy tắc từng sản phẩm, cùng khả năng tái phục vụ nếu một AZ lỗi.

Gắn tag `environment`, `cluster`, `owner`, `cost-center`; theo dõi bill của ECS/EIP/NAT/LB/CloudMonitor/SLS và lưu network design cùng budget. Đừng chọn CIDR quá nhỏ chỉ để “tiết kiệm” khi nó không đem lại tiết kiệm tương xứng.

## 25. Case study: cửa hàng trực tuyến với ba AZ và IDC

**Bối cảnh giả định:** doanh nghiệp bán lẻ tại Việt Nam vận hành API Spring Boot và frontend trong ACK Managed Cluster. Tài nguyên đặt tại một Region Alibaba Cloud đáp ứng yêu cầu dữ liệu, có ba AZ được hỗ trợ. Doanh nghiệp có RDS private, Redis, OSS/ACR và IDC tại `10.200.0.0/16` qua CEN/VPN. Dự kiến hàng trăm worker node trong ba năm, cần NetworkPolicy và có thể mở rộng IPv6.

**Lựa chọn:** dùng **Terway** thay vì Flannel, vì cần Pod IP VPC, NetworkPolicy ở mode hỗ trợ, khả năng tăng Pod vSwitch và yêu cầu tích hợp mạng.

### 25.1. IPAM minh họa

| Thành phần | AZ | CIDR | Giải thích |
| --- | --- | --- | --- |
| VPC production | Region | `10.100.0.0/16` | Không trùng IDC `10.200.0.0/16` |
| Node vSwitch A | A | `10.100.0.0/22` | Node IP pool A |
| Node vSwitch B | B | `10.100.4.0/22` | Node IP pool B |
| Node vSwitch C | C | `10.100.8.0/22` | Node IP pool C |
| Pod vSwitch A | A | `10.100.32.0/19` | Terway Pod IP pool A |
| Pod vSwitch B | B | `10.100.64.0/19` | Terway Pod IP pool B |
| Pod vSwitch C | C | `10.100.96.0/19` | Terway Pod IP pool C |
| Service CIDR | Cluster | `172.27.0.0/20` | Virtual IP, không phải VPC subnet |
| IDC | On-prem | `10.200.0.0/16` | Có route qua CEN/VPN khi cần |

Các subnet trong một VPC không chồng lấn nhau. Dù VPC `/16` có IP còn lại, cần xác định những khoảng trống dự phòng cho các bộ phận/sản phẩm khác và tránh phân mảnh.

### 25.2. Đường đi ứng dụng

~~~mermaid
flowchart TB
    USER["Người mua hàng"] --> ALB["ALB HTTPS / ACK Ingress"]
    ALB --> SVC["shop-api Service ClusterIP"]
    SVC --> PA["Pod shop-api AZ-A"]
    SVC --> PB["Pod shop-api AZ-B"]
    SVC --> PC["Pod shop-api AZ-C"]
    PA --> DB["RDS private / Redis"]
    PB --> DB
    PC --> DB
    PA --> NAT["NAT Gateway (nếu cần Internet)"]
    PB --> NAT
    PC --> NAT
    PA --> IDC["IDC qua CEN/VPN (đường riêng)"]
    PB --> IDC
    PC --> IDC
~~~

Đường tới RDS/IDC đi **private routing có kiểm soát**; NAT chỉ cho egress Internet khi cần. Bản thiết kế thực tế phải kiểm tra route ngược từ IDC về Pod IP/VPC, SG/NACL và whitelist của dịch vụ đích. Tách **NetworkPolicy** theo namespace và ứng dụng nhưng không xem nó thay thế RBAC hay TLS.

### 25.3. Các quyết định cần nghiệm thu

1. Xác nhận VPC/IDC CIDR không trùng, route CEN/VPN đúng phạm vi và không quảng bá Service CIDR như mạng VPC thật.
2. Chọn shared ENI mode nếu cần NetworkPolicy và kiểm chứng điều kiện phiên bản.
3. Có node vSwitch và pod vSwitch **cùng AZ** tại mỗi AZ; theo dõi IP used/free độc lập.
4. Chọn ECS instance family có ENI quota đủ, rồi chạy load test xác định pods/node và autoscaling headroom.
5. NAT SNAT bao phủ toàn bộ node+pod pools; image pull qua ACR/private endpoint khi hỗ trợ.
6. Dùng Service DNS/Ingress, không hardcode Pod IP; kiểm tra replicas vẫn Ready khi thay node.
7. Chạy rehearsal scale-out và lỗi một AZ **trong staging hoặc diễn tập được duyệt**, đo RTO/SLO.
8. Lưu network blueprint, thiết lập alert IP exhaustion, review capacity trước mỗi chiến dịch tăng trưởng.

**Đánh đổi:** Terway tiêu thụ nhiều VPC IP/ENI hơn, nhưng cung cấp tính năng network granular cần thiết. Chọn subnet đủ rộng và không lấy số address theoretical thay cho khả năng ECS instance thật.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Pod IP luôn nằm trong VPC CIDR” | Sai với Flannel | Xác định CNI: Terway dùng VPC, Flannel dùng Container CIDR |
| “Service IP là IP của ENI” | Dự toán sai pool địa chỉ | ClusterIP là VIP từ Service CIDR |
| “VPC đủ IP thì Pod sẽ tạo được” | Pod vSwitch/ENI quota một AZ có thể đã hết | Kiểm từng vSwitch/AZ và ECS limits |
| Chọn CIDR chỉ đủ tải hiện tại | Rollout/scale-out làm cạn IP | Đưa surge, growth và AZ failover vào sizing |
| Terway pod vSwitch khác AZ node | ENI/Pod không tạo được | Pod vSwitch đúng AZ |
| Flannel Pod CIDR trùng VPC | Lỗi route/không thể tạo cluster đúng | Cấp Container CIDR độc lập |
| Service CIDR trùng IDC cần gọi | ClusterIP route xung đột với mạng ngoài | Chọn Service CIDR không trùng reachable networks |
| Đoán Flannel dùng VXLAN mặc định | Sai đường đi và lỗi route | Đọc ACK Flannel VPC route mode |
| Tưởng thêm pod vSwitch đổi IP ENI cũ | Pod tiếp tục ở subnet cũ | Đợi ENI mới/rollout có kiểm soát |
| Bật NAT chỉ cho node vSwitch Terway | Pod không egress được | Thêm Pod vSwitch vào SNAT phù hợp |
| Tăng kubelet maxPods vượt ENI quota | Pod fail IP allocation | Chọn instance type/ENI capacity thật |
| Dùng ClusterIP cho client Internet | Không truy cập được | ALB/Ingress/LoadBalancer |
| Dùng NetworkPolicy Flannel và tưởng đã chặn | Có thể không có tác dụng | Chọn CNI có NetworkPolicy và test |
| Không phân biệt Pending và ContainerCreating | Chẩn đoán sai thiếu CPU là thiếu IP | Đọc scheduler/events/CNI logs theo lớp |
| Không tính Service hệ thống | Cạn Service CIDR về sau | Quy hoạch max Service và quota |
| Chỉ chọn hai AZ trên sơ đồ, không trải Pod thực | Một AZ lỗi làm ngừng dịch vụ | topology spread/replicas/capacity và rehearsal |

## 27. Câu hỏi tự kiểm tra

**1. VPC CIDR, Pod CIDR và Service CIDR có luôn là ba dải độc lập không?** Không. Với **Terway**, Pod IP nằm trong các pod vSwitch thuộc VPC; **Service CIDR** độc lập. Với **Flannel**, Container/Pod CIDR độc lập với VPC và Service CIDR.

**2. Khi tạo Terway cluster hai AZ cần bao nhiêu nhóm vSwitch?** Cần vSwitch cho node và pod vSwitch **đúng các AZ được chọn**, có dung lượng đủ; chi tiết số vSwitch mỗi AZ phụ thuộc topology/edition.

**3. Vì sao `/19` lớn hơn `/24`?** Prefix nhỏ hơn đại diện không gian lớn hơn: `/19` có 8.192 địa chỉ lý thuyết, `/24` có 256.

**4. Một Pod mới không có IP, nhưng VPC còn IP ở AZ khác, sao vẫn lỗi?** Vì Pod/ENI được tạo theo AZ/vSwitch cụ thể và ECS instance limits; pool AZ khác không tự chuyển IP sang.

**5. Có thể dùng ClusterIP để frontend Internet gọi trực tiếp không?** Không. ClusterIP là địa chỉ service nội bộ; dùng ALB/Ingress hoặc LoadBalancer theo cấu hình.

**6. Vì sao Terway scale còn phụ thuộc ENI?** Pod dùng IP từ ENI/private IPv4 pool; ECS instance family giới hạn ENI và số IP mỗi ENI.

**7. Flannel Container CIDR quá nhỏ thì có thể thêm vSwitch để tăng ngay không?** Không. Thêm node vSwitch không nới Container CIDR logic đã cố định; có thể cần cluster mới.

**8. Tại sao Service CIDR không nhất thiết phải khác giữa hai cluster độc lập?** Vì ClusterIP là mạng ảo **chỉ nội bộ từng cluster**. Tuy nhiên nên lập IPAM cho multi-cluster để tránh nhầm và xung đột với các mạng thực cần liên lạc.

**9. Vì sao Pod Terway không có Internet dù có IP VPC?** Pod chỉ có private IP; cần tuyến/egress SNAT hoặc endpoint phù hợp và quyền truy cập.

**10. Thêm Pod vSwitch mới có tự đưa Pod cũ sang IP mới không?** Không. ENI cũ thường giữ vSwitch cũ; config mới áp dụng khi tạo ENI mới.

**11. HPA tăng replica nhưng nhiều Pod Pending nghĩa là thiếu IP?** Chưa chắc. Có thể thiếu CPU/RAM, affinity, taint hay quota; phải đọc Events.

**12. Có thể thay Terway bằng Flannel sau khi cluster đã chạy không?** Không chuyển đổi trực tiếp như một setting thường; thiết kế cluster mới và migrate khi cần đổi CNI.

## 28. Tài liệu chính thức Alibaba Cloud và Kubernetes

Đọc tài liệu hiện hành theo edition/Region/phiên bản ACK trước khi tạo cluster production. Một số tính năng như pod static IP, IPv6 và NetworkPolicy thay đổi theo Terway mode, node pool và phiên bản:

1. [Alibaba Cloud – Plan your ACK managed cluster network](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning): VPC, node/pod vSwitch, Container CIDR, Service CIDR, Terway/Flannel và multi-VPC.
2. [ACK – Terway vs. Flannel CNI plugins](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-between-terway-and-flannel): Pod IP source, quota node, networking feature/NetworkPolicy.
3. [ACK Managed Cluster – Parameters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/description-of-configuration-items-for-ack-managed-clusters): thông số network khi tạo cluster, những trường không sửa được.
4. [ACK – Work with Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-terway): các mode ENI, pod vSwitch, DataPath và network security.
5. [ACK – Work with Flannel](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-flannel): route Pod subnet qua VPC route table và giới hạn.
6. [ACK – Adjust available pods per node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/adjusting-the-number-of-node-pods): công thức ENI và Number of Pods per Node.
7. [ACK – Add a pod vSwitch for Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/increase-pod-vswitches-in-a-terway-cluster): tăng pool Pod IP, điều kiện cùng AZ, ENI cũ.
8. [ACK – Expand with a VPC secondary CIDR](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/add-a-vswitch-to-a-cluster-based-on-a-secondary-cidr-block): mở subnet và điều kiện tương thích cluster cũ.
9. [ACK – Enable Internet access for an existing cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-an-existing-ack-cluster-to-access-the-internet): SNAT node và Pod vSwitch theo CNI.
10. [ACK – Configure a Pod to access an external network](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-a-pod-to-access-an-external-network): lưu lượng egress và EIP.
11. [ACK – Use NetworkPolicy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-network-policies): kiểm soát Pod networking theo mode được hỗ trợ.
12. [ACK – Configure PodNetworking](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-a-static-ip-address-a-separate-vswitch-and-a-separate-security-group-for-each-pod): static Pod IP và pod-level vSwitch/SG.
13. [ACK – Configure per-node Terway network settings](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-network-settings-for-individual-nodes-in-a-terway-cluster): tùy chỉnh vSwitch/SG theo node.
14. [ACK – Container networking FAQs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-container-networks): IP exhaustion, route và DNS troubleshooting.
15. [Kubernetes – Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP/NodePort/LoadBalancer/ExternalName và discovery.
16. [Kubernetes – DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): service DNS, Pod DNS, namespace và cluster domain.

**Tổng kết:** quy hoạch ACK không chỉ là chọn ba CIDR “khác nhau”. **Terway dùng Pod IP thật thuộc VPC và vSwitch/ENI; Flannel dùng Container CIDR riêng với route theo node; Service ClusterIP là VIP nội bộ cluster**. Một thiết kế dùng được lâu dài phải tính đủ **node/Pod/Service capacity, AZ, route và ENI quotas, NAT/SNAT, an ninh, khả năng kết nối hybrid, giới hạn thay đổi sau tạo và phương án kiểm thử phục hồi** trước khi tạo cluster.
