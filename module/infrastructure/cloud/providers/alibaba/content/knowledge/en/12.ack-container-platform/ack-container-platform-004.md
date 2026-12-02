# Lựa chọn mạng container với Terway hoặc Flannel trên Alibaba Cloud ACK

## 1. Bối cảnh và mục tiêu bài học

Khi triển khai một hệ thống Java/Spring Boot từ ECS truyền thống sang **Container Service for Kubernetes (ACK)** của Alibaba Cloud, kiến trúc sư phải quyết định không chỉ số lượng node, CPU hay bộ nhớ mà cả **mô hình mạng cho Pod**. Quyết định này chi phối cách cấp địa chỉ IP, luồng đi qua VPC, khả năng áp dụng chính sách bảo mật, cân bằng tải, giới hạn mở rộng và việc tích hợp với RDS, OSS hoặc mạng on-premises.

ACK cung cấp hai lựa chọn Container Network Interface (**CNI**) phổ biến cho **ACK managed clusters**:

- **Terway:** CNI do Alibaba Cloud phát triển, tích hợp **Elastic Network Interface (ENI)** của ECS và địa chỉ IP thuộc VPC cho Pod. Định hướng hiệu năng cao, khả năng quản lý IP và kiểm soát mạng chi tiết.
- **Flannel:** CNI nguồn mở được ACK tích hợp theo mô hình **VPC routing** cho Pod CIDR riêng, thuận tiện với cluster nhỏ và nhu cầu kết nối đơn giản.

**Quyết định quan trọng:** Trong ACK, **không thể đổi trực tiếp CNI plugin của một cluster sau khi tạo**. Muốn chuyển từ Flannel sang Terway hoặc ngược lại, thông thường cần tạo **cluster mới**, di chuyển workload và dữ liệu theo kế hoạch. Vì vậy, chọn CNI phải diễn ra **trước** khi triển khai môi trường production.

Bài học này nằm trong chương **Nền tảng container ACK** của module **CLOUD_PROVIDERS_ALIBABA**. Nó nối kiến thức VPC, vSwitch, ECS, RAM, OSS và database với bài toán vận hành container có tính sẵn sàng cao, giám sát và kiểm soát chi phí.

Sau bài học, người học có thể:

1. Giải thích **Pod network, Node network, Service CIDR, CNI, ENI và VPC route**.
2. So sánh Terway và Flannel về IPAM, đường dữ liệu, bảo mật, khả năng mở rộng và tích hợp ALB.
3. Phân biệt **Terway shared ENI**, **exclusive ENI**, **Trunk ENI** và **DataPath V2**.
4. Xác định khi nào **Kubernetes NetworkPolicy** thực sự được thực thi.
5. Quy hoạch VPC/vSwitch/CIDR đủ địa chỉ cho scale-out, không chồng lấn với hệ thống khác.
6. Chọn CNI cho một ứng dụng Spring Boot kết nối RDS/OSS, kiểm tra connectivity và xử lý lỗi Pod không được cấp IP.
7. Lập kế hoạch migration khi quyết định chọn plugin ban đầu không còn phù hợp.

## 2. Những khái niệm mạng Kubernetes phải hiểu trước

### 2.1. Node, Pod và Container Network Interface

**Node** là máy chạy workload Kubernetes; trên ACK managed cluster, node thường là ECS do một node pool quản lý. **Pod** chứa một hay nhiều container có chung network namespace và IP của Pod.

Kubernetes định nghĩa hành vi mạng: Pod cần có khả năng liên lạc theo mô hình cluster, còn **CNI plugin** chịu trách nhiệm tạo kết nối, cấp địa chỉ và lập trình đường chuyển tiếp phù hợp.

Một ứng dụng gồm nhiều Pod Spring Boot có thể có địa chỉ khác nhau:

~~~text
ACK cluster:
  Node ecs-worker-a: 10.20.10.11
    Pod learning-api-1:  <pod-ip-1>
    Pod learning-api-2:  <pod-ip-2>

  Node ecs-worker-b: 10.20.20.12
    Pod learning-api-3:  <pod-ip-3>
~~~

Cách xác định `<pod-ip-n>` và việc IP đó thuộc VPC hay một dải Pod ảo là điểm khác biệt cốt lõi giữa Terway và Flannel.

### 2.2. Service IP không phải Pod IP

- **Pod IP:** địa chỉ của một Pod cụ thể; có thể đổi khi Pod bị thay thế.
- **ClusterIP:** địa chỉ ảo ổn định của **Kubernetes Service** dùng để phân phối đến các Pod được selector chọn.
- **Node IP:** địa chỉ mạng của ECS/worker node.
- **Ingress / load balancer endpoint:** điểm vào HTTP(S) hoặc TCP từ bên ngoài/ứng dụng khác.

Ví dụ:

~~~text
learning-api.learning.svc.cluster.local
        |
        v
ClusterIP: 172.21.0.30:80
        |
        +--> Pod A: <pod-ip-a>:8080
        +--> Pod B: <pod-ip-b>:8080
~~~

**Không hard-code Pod IP vào ứng dụng Spring Boot**. Nên gọi bằng Kubernetes Service DNS khi cần service discovery trong cluster. Tùy loại Service/Ingress và CNI, đường từ external load balancer tới backend có thể đi qua NodePort hoặc tới Pod trực tiếp.

### 2.3. Ba lớp quyền cần kiểm soát

| Lớp | Cơ chế | Đối tượng |
| --- | --- | --- |
| Mạng cloud | VPC, route table, vSwitch, Security Group, NACL | ENI/node/Pod theo chế độ CNI |
| Mạng Kubernetes | NetworkPolicy khi CNI hỗ trợ | Traffic ingress/egress giữa các Pod/đích |
| Quyền cloud API và ứng dụng | RAM role, RRSA/workload identity khi hỗ trợ, RDS user, Spring Security | Quyền gọi OSS/API, DB, dữ liệu học viên |

**NetworkPolicy không thay RAM**; RAM role có quyền OSS không tự mở đường mạng; Security Group cho TCP 3306 không cấp quyền đăng nhập database.

## 3. Mô hình mạng Terway: Pod dùng địa chỉ VPC

### 3.1. Terway vận hành như thế nào?

**Terway** sử dụng tài nguyên **ENI** và các địa chỉ IP có thể cấp từ **vSwitch thuộc VPC** cho Pod. Cách tích hợp trực tiếp này tạo đường truyền VPC-native, tránh phải giả định một lớp tunnel VXLAN bắt buộc giữa các Pod.

~~~mermaid
flowchart LR
    subgraph VPC["Alibaba Cloud VPC 10.20.0.0/16"]
      subgraph A["Zone A"]
        NODEA["ECS Node A<br/>10.20.10.11"]
        PA["Pod Spring Boot A<br/>10.20.100.21"]
        PB["Pod Worker A<br/>10.20.100.22"]
        NODEA -. "ENI / Pod IP" .-> PA
        NODEA -. "ENI / Pod IP" .-> PB
      end
      subgraph B["Zone B"]
        NODEB["ECS Node B<br/>10.20.20.12"]
        PC["Pod Spring Boot B<br/>10.20.104.33"]
        NODEB -. "ENI / Pod IP" .-> PC
      end
      PA <-->|"VPC-native routing"| PC
      PB --> DB[("RDS private address")]
    end
~~~

Sơ đồ mô tả logic. IP cụ thể được cấp theo vSwitch/pool, không có bảo đảm Pod sẽ nhận chính các IP ví dụ. Các subnet cho node và Pod phải được quy hoạch theo điều kiện của region/cluster.

**Hệ quả thực tế:** trong các trường hợp truy cập VPC phù hợp, Pod có thể giữ **source IP của Pod**, giúp log và allowlist phân biệt workload tốt hơn so với phương án SNAT sang node IP. Tuy nhiên, muốn RDS/OSS cho phép truy cập vẫn phải xét đường mạng, Security Group, DNS và IAM.

### 3.2. Shared ENI: nhiều Pod dùng chung một ENI

Trong **shared ENI mode**, nhiều Pod chia sẻ một ENI được Terway quản lý, mỗi Pod nhận một IP riêng phù hợp. Mục tiêu là **mật độ Pod cao** và sử dụng hiệu quả số lượng ENI.

Đặc điểm:

- Thường thích hợp cho **microservices thông thường**, Spring Boot APIs, worker và ứng dụng chạy nhiều replica.
- Số Pod có thể cấp phụ thuộc số ENI có thể gắn, số private IP trên từng ENI, số IP vSwitch còn trống và giới hạn node/cluster.
- Hỗ trợ **Kubernetes NetworkPolicy** khi tính năng được bật và tương thích theo phiên bản CNI/OS.
- Có thể dùng **DataPath V2** với eBPF để tối ưu đường chuyển tiếp dữ liệu theo điều kiện hỗ trợ.
- Nếu bật **Trunk ENI**, có thể sử dụng các khả năng mạng chi tiết như IP tĩnh, vSwitch riêng và Security Group riêng cho Pod theo quy trình hỗ trợ.

**Không nhầm “Pod share ENI” với “Pod share IP”:** mỗi Pod vẫn cần một địa chỉ riêng; ENI chia sẻ là tài nguyên mạng ở node.

### 3.3. Exclusive ENI: một Pod có ENI riêng

Trong **exclusive ENI mode**, mỗi Pod sử dụng một ENI chuyên biệt. Kiến trúc này có thể giảm overhead trong đường truyền và thích hợp cho những workload có yêu cầu đặc biệt về thông lượng/độ trễ.

Đổi lại:

- Số Pod tối đa trên một node bị giới hạn mạnh bởi số ENI mà loại ECS cho phép.
- ENI và IP tiêu thụ nhiều tài nguyên hơn trên mỗi Pod.
- Mô hình ưu tiên hiệu năng và khả năng cô lập mạng ở cấp ENI, thay vì mật độ Pod tối đa.
- Theo tài liệu Terway cập nhật **30/10/2026**, **exclusive ENI mode không hỗ trợ Kubernetes NetworkPolicy**; cần thiết kế kiểm soát bằng Security Group/ENI và các lớp khác.

**Không kết luận “chọn Terway thì mọi Pod đều chạy NetworkPolicy”.** Điều này phụ thuộc **shared ENI và tùy chọn NetworkPolicy đã bật**, không phải chỉ tên plugin.

### 3.4. Trunk ENI và Pod networking policy

**Trunk ENI** là cơ chế mở rộng quản lý giao diện mạng cho Pod trên node theo khả năng sản phẩm. Với Terway shared ENI, tính năng này có thể cho workload:

- Nhận **Pod IP cố định** trong những trường hợp được hỗ trợ.
- Sử dụng **vSwitch dành riêng cho Pod**.
- Sử dụng **Security Group riêng cho Pod**.
- Phân biệt nhu cầu mạng của API, batch job và hệ thống có dữ liệu nhạy cảm.

Tài liệu Terway năm 2026 cho biết **ACK managed clusters chạy Kubernetes 1.31 trở lên** khi tạo mới có thể tự bật Trunk ENI theo quy tắc hiện hành. Tuy nhiên, điều kiện **instance type/region, network mode, quota và cấu hình node pool** vẫn cần được xác minh.

Đừng sửa thủ công ENI do Terway quản lý tại ECS console để “giải phóng IP”: thay đổi ngoài luồng điều phối của plugin có thể làm Pod mất kết nối hoặc tạo Pod thất bại.

### 3.5. DataPath V2 và eBPF

**DataPath V2** là lựa chọn tăng tốc trong **Terway shared ENI** theo khả năng hỗ trợ. Nó dùng eBPF để tối ưu một số luồng giao tiếp Pod/Service, giảm đường đi qua networking stack của node so với cơ chế cũ.

Lợi ích tiềm năng:

- Giảm overhead forwarding giữa các Pod/Service.
- Cải thiện TCP request/response, UDP packets per second, latency hoặc bandwidth với workload phù hợp.
- Hỗ trợ cơ chế NetworkPolicy dựa trên eBPF ở những phiên bản tương ứng.

Nhưng cần kiểm tra:

- Phiên bản **Terway**, kernel và loại ECS.
- Khả năng hỗ trợ DataPath V2 ở **node pool** hiện tại.
- eBPF connection-tracking map và hành vi loại bỏ mục cũ kiểu **LRU** khi quá tải.
- Kết quả p95/p99 API, packet drops và connection errors dưới tải thật.

**Không dùng benchmark công bố của một dòng ECS làm SLA cho mọi cluster.** Độ trễ phụ thuộc vCPU, ENI capability, network, số kết nối, service mesh, TLS và ứng dụng.

### 3.6. Phiên bản mới: mode có thể chọn theo node pool

Tài liệu Terway cập nhật 30/10/2026 ghi nhận **từ Terway v1.11.0, ENI mode được lựa chọn theo node pool thay vì chỉ ở cấp toàn cluster**.

Điều đó có nghĩa lựa chọn Terway ở cấp cluster **không đồng nghĩa** mọi node pool phải có cùng mô hình ENI trong các phiên bản hỗ trợ. Tuy vậy, **CNI plugin của cluster vẫn không được chuyển từ Terway sang Flannel sau khi tạo**. Trước khi cấu hình, xác nhận phiên bản component và giới hạn của managed/dedicated/virtual-node scenario.

## 4. Mô hình mạng Flannel trong ACK: Pod CIDR và VPC route

### 4.1. Cách hoạt động

**Flannel** là CNI đơn giản; phiên bản Alibaba Cloud tích hợp trong **ACK managed clusters** dùng mô hình **VPC routing** để chuyển tiếp traffic Pod theo các route liên quan. Pod nhận IP từ một **container/Pod CIDR ảo** được khai báo khi tạo cluster, không nhận trực tiếp IP của vSwitch như Terway.

~~~mermaid
flowchart LR
    subgraph VPC["Alibaba Cloud VPC 10.20.0.0/16"]
      NODE1["ECS Node A<br/>10.20.10.11<br/>Pod subnet 172.20.1.0/24"]
      NODE2["ECS Node B<br/>10.20.20.12<br/>Pod subnet 172.20.2.0/24"]
      P1["Pod A: 172.20.1.10"] --> NODE1
      P2["Pod B: 172.20.2.15"] --> NODE2
      NODE1 <-->|"VPC route table forwarding"| NODE2
    end
~~~

**Lưu ý về thuật ngữ:** tài liệu Flannel nguồn mở thường thảo luận **VXLAN overlay**. Nhưng **Flannel do ACK triển khai cho managed cluster sử dụng VPC route mode**, không nên mặc định mọi gói ACK Flannel đều đi qua VXLAN. Tương tự, mô hình của **ACK Edge** khác với ACK managed cluster; hãy đọc đúng tài liệu sản phẩm.

### 4.2. Ưu điểm

- Cấu hình và mô hình học tập đơn giản khi yêu cầu chỉ là Pod-to-Pod và Service connectivity.
- Không cấp một địa chỉ IP VPC mới cho từng Pod; giảm áp lực trực tiếp lên vSwitch IP pool của node theo cơ chế cấp Pod IP.
- Phù hợp cluster nhỏ hoặc workload không cần gắn Security Group/vSwitch riêng cho mỗi Pod.
- Có thể dùng Kubernetes Deployment, Service, CoreDNS và Ingress trong phạm vi tính năng hỗ trợ.

### 4.3. Giới hạn quan trọng

- **Không hỗ trợ Kubernetes NetworkPolicy** trong Flannel của ACK. Việc tạo YAML NetworkPolicy không có nghĩa traffic sẽ được chặn.
- **Không hỗ trợ gắn Security Group riêng cho Pod** theo mô hình Pod networking của Terway.
- **Không hỗ trợ static Pod IP** theo bảng so sánh hiện hành.
- **Không hỗ trợ IPv4/IPv6 dual-stack** theo bảng so sánh CNI trong ACK managed cluster.
- **Đường VPC route có quota:** số node và khả năng mở rộng chịu giới hạn các route entry/tài nguyên cloud, không chỉ số IP còn trống.
- Khi Pod truy cập một số VPC endpoints, **source IP có thể bị SNAT thành IP node**, ảnh hưởng RDS allowlist và khả năng phân biệt workload theo IP.
- Tài liệu so sánh CNI của ACK lưu ý với **ALB Ingress + Flannel**, backend chỉ hỗ trợ **NodePort/LoadBalancer Services**, không hỗ trợ **ClusterIP Service** theo đường tích hợp đó.

Đây là **giới hạn của lựa chọn CNI trong ACK**, không phải tuyên bố mọi ứng dụng Flannel đều không dùng được Service loại ClusterIP trong nội bộ Kubernetes. **ClusterIP nội bộ vẫn là khái niệm Kubernetes cốt lõi**; hạn chế cụ thể nói đến đường backend của ALB Ingress.

### 4.4. Pod CIDR không phải dải IP “vô hạn”

Ví dụ nếu chọn **172.20.0.0/16**, không gian lý thuyết chứa 65.536 địa chỉ IPv4. Nhưng số Pod triển khai thực tế còn phụ thuộc:

- Cách hệ thống phân bổ một **Pod CIDR riêng cho từng node**.
- Giới hạn số Pod trên node khi tạo cluster.
- Quota VPC routes và điều kiện node count.
- Dải IP trùng với VPN, on-premises, các VPC khác hoặc service network.
- CPU, RAM, kubelet và giới hạn tài nguyên của worker node.

**Không dùng /16 = 65.536 Pod có thể chạy đồng thời** như một kết luận về capacity thực tế.

## 5. So sánh Terway và Flannel theo yêu cầu vận hành

| Tiêu chí | Terway | Flannel trên ACK managed cluster |
| --- | --- | --- |
| Mô hình IP Pod | IP thuộc VPC/vSwitch qua ENI | IP thuộc container CIDR ảo |
| Chuyển tiếp liên node | VPC-native qua ENI, tránh overlay bắt buộc | Định tuyến VPC cho subnet Pod |
| Pod IP source trong VPC | Thường giữ IP Pod theo mô hình nguồn thực | Có trường hợp chuyển sang IP node |
| NetworkPolicy | **Shared ENI** hỗ trợ nếu bật; **exclusive ENI không hỗ trợ** | Không hỗ trợ |
| SG/vSwitch riêng cho Pod | Hỗ trợ theo ENI/Trunk ENI/mode | Không hỗ trợ trực tiếp |
| Static Pod IP | Có chế độ hỗ trợ | Không hỗ trợ |
| IPv4/IPv6 dual-stack | Có trong các cấu hình hỗ trợ | Không theo bảng so sánh ACK |
| Multi-cluster Pod communication | Có thể khi route/SG và điều kiện hỗ trợ đúng | Không được liệt kê là hỗ trợ theo bảng so sánh |
| Tích hợp ALB Ingress | Có thể dùng đường Pod backend trực tiếp khi mô hình hỗ trợ | Hạn chế tới backend NodePort/LoadBalancer |
| Hạn chế IP | IP vSwitch, ENI/IP per ENI, quota | Pod CIDR, per-node allocation, route table quota |
| Mật độ Pod | Shared ENI tương đối cao; exclusive ENI thấp | Theo Pod CIDR per node và limit |
| Hiệu năng | Nhiều tính năng tối ưu; DataPath V2 trong shared ENI | Đơn giản, có overhead routing/SNAT tùy luồng |
| Độ phức tạp vận hành | Cao hơn khi cần cấu hình Pod vSwitch, policy, ENI | Đơn giản hơn trong cluster nhỏ |
| Đổi plugin sau tạo | Không thể đổi trực tiếp | Không thể đổi trực tiếp |

**Không có lựa chọn “luôn nhanh và rẻ hơn” trong mọi hoàn cảnh.** Terway phù hợp đa số nhu cầu production có bảo mật và network requirements cao; Flannel hợp lý khi kiến trúc đơn giản và đáp ứng các giới hạn nói trên.

## 6. Quy hoạch VPC, CIDR và số lượng Pod trước khi tạo cluster

### 6.1. Thiết kế vùng địa chỉ

Giả sử tổ chức có:

~~~text
VPC:                 10.20.0.0/16
Node vSwitch Zone A: 10.20.10.0/24
Node vSwitch Zone B: 10.20.20.0/24

Nếu chọn Terway:
  Pod vSwitch Zone A: 10.20.100.0/22
  Pod vSwitch Zone B: 10.20.104.0/22

Nếu chọn Flannel:
  Pod CIDR:           172.20.0.0/16
  Service CIDR:       172.21.0.0/20
~~~

Đây là **mô hình giả lập để so sánh**; không tạo Terway và Flannel đồng thời cho một cluster. CIDR phải được kiểm tra với những mạng VPC, CEN, VPN, on-premises và Kubernetes khác mà tổ chức thực sự kết nối.

Quy tắc:

1. **Node vSwitch** phải thuộc đúng zone và đủ IP cho ECS node, auto scaling và các tài nguyên đi kèm.
2. **Terway Pod vSwitch** phải còn đủ IP gán cho Pod; nên chuẩn bị nhiều vSwitch nếu tải lớn.
3. **Flannel Pod CIDR** cần đủ địa chỉ cho các node/subnet Pod được phân bổ.
4. **Service CIDR** phải tách biệt và không chồng lấn với dải Pod/VPC/on-premises.
5. Kiểm tra route propagation, giới hạn VPC route và luồng truy cập mạng khác.
6. Những CIDR và CNI quan trọng thường **không đổi được sau khi tạo cluster**; thiết kế dư địa tăng trưởng trước.

Không chỉ xét số **Pod hiện tại**. Phải cộng cả Pod được tạo tạm khi rolling update, scale-out, system pods, daemonsets và Pod chuyển node khi một zone bị sự cố.

### 6.2. Capacity theo ENI của Terway

Trong **shared ENI mode**, giới hạn Pod mạng theo loại ECS liên quan đến:

~~~text
Pod IP capacity / node (khung tham khảo) =
  (Số ENI tối đa hỗ trợ của instance - 1)
  × (Số private IP tối đa trên mỗi ENI)
~~~

Đây là công thức tham khảo được tài liệu ACK nêu cho giới hạn **container-network Pods** ở shared ENI. Kết quả còn chịu:

- Quota và khả năng **gắn ENI thực tế** của instance type.
- Số IP trống trong **Pod vSwitch**.
- Giới hạn **max pods / node** của kubelet/node pool.
- Số IP/ENI được giữ làm dự phòng hoặc đã dùng bởi thành phần khác.
- Những tính năng đặc biệt như trunk, exclusive ENI hoặc giới hạn của node pool.

Ví dụ **giả định**: một loại node hỗ trợ 4 ENI và 10 IP/ENI. Công thức cho **(4 − 1) × 10 = 30 Pod IP** theo tầng ENI. Không được kết luận chắc chắn node chạy 30 Pod: kubelet, daemonset, tài nguyên CPU/RAM và quota có thể giới hạn thấp hơn.

Với **exclusive ENI**, mỗi Pod cần ENI riêng; không dùng công thức shared ENI để dự báo mật độ Pod của chế độ này.

### 6.3. Capacity theo route và Pod CIDR của Flannel

Flannel dùng Pod CIDR chia cho node. Việc mở rộng node pool có thể tạo thêm các đường route cần quản lý trong VPC. Vì vậy cần:

- Kiểm tra **max nodes** theo giới hạn VPC route table/quota của ACK.
- Xác định **Pod CIDR per node** ngay từ lúc tạo cluster.
- Dự toán số node khi scale-out và trong rolling upgrades.
- Đảm bảo Pod CIDR không trùng hệ thống kết nối hybrid.
- Không giả định còn nhiều IP trong container CIDR đồng nghĩa có thể thêm node vô hạn.

### 6.4. Bảng dự toán địa chỉ

| Nguồn tiêu thụ | Terway | Flannel |
| --- | --- | --- |
| ECS node private IP | Node vSwitch | Node vSwitch |
| Pod IP | Pod vSwitch/VPC pool | Container/Pod CIDR |
| Khi thêm node | IP node + ENI/IP Pod theo cấu hình | IP node + subnet Pod và routes |
| Khi thêm 100 Pods | Cần khoảng 100 IP Pod hợp lệ và năng lực ENI tương ứng | Cần Pod CIDR trên node và đủ resource; không đòi thêm 100 IP từ vSwitch node |
| Scale khẩn cấp trong zone | Có thể nghẽn Pod vSwitch IP/ENI quota | Có thể nghẽn route/node quotas |
| Rủi ro khi nối on-premises | IP Pod thuộc VPC cần route/allowlist hợp lệ | Pod CIDR ảo dễ chồng lấn mạng khác hoặc không định tuyến được |

Các số lượng là **mô hình định tính**, không phải dự báo quota của tài khoản cụ thể.

## 7. Chọn CNI theo bảo mật và truy cập RDS/OSS

### 7.1. Security Group khác NetworkPolicy

**Security Group** là bộ lọc mạng của Alibaba Cloud đối với tài nguyên/ENI theo kiểu stateful. **Kubernetes NetworkPolicy** là đối tượng Kubernetes để mô tả Pod nào được nói chuyện với Pod nào, theo chiều ingress/egress và cổng.

| Bài toán | Cơ chế |
| --- | --- |
| Chỉ cho ALB gửi HTTP 8080 tới backend | Load balancer networking + SG, có thể kết hợp NetworkPolicy |
| Chỉ cho namespace `learning` gọi API nội bộ | NetworkPolicy trong Terway shared ENI |
| Pod API truy cập RDS private 3306 | Route/VPC, SG/whitelist RDS, NetworkPolicy egress nếu áp dụng |
| Pod upload lên OSS | Network/DNS/TLS + RAM/STS/RRSA phù hợp |
| Phân quyền đọc tài liệu từng học viên | Spring Security và chính sách nghiệp vụ |
| Cấm user tạo resource Kubernetes | Kubernetes RBAC/Admission policy |
| Cấm workload dùng AccessKey admin | RAM identity và secret management |

**Terway có NetworkPolicy không đồng nghĩa chính sách đã bật hoặc đang bảo vệ namespace.** Cluster phải cài/configure Terway trong mode hỗ trợ; policy còn phải được tạo với đúng selector và port.

### 7.2. NetworkPolicy dùng được ở Terway shared ENI

Tài liệu ACK về **Use network policies** cập nhật 20/08/2026 nêu:

- Áp dụng cho node Terway **shared ENI** khi feature NetworkPolicy đã bật.
- **Không áp dụng cho exclusive ENI** node pool.
- Các phiên bản Terway hiện đại có thể dùng **eBPF** làm cơ chế thực thi.
- Đối với eBPF NetworkPolicy, `ipBlock` có giới hạn khi muốn match Pod **bên trong cluster**; để match Pods hãy dùng **podSelector/namespaceSelector**.
- Kernel và phiên bản component phải tương thích; đừng dùng YAML NetworkPolicy làm bằng chứng bảo mật khi dataplane không thực thi.

Với **Flannel**, tạo NetworkPolicy bằng `kubectl apply` có thể thành công vì Kubernetes API nhận resource, nhưng **không có nghĩa network traffic bị chặn**. Cần chứng minh bằng test kết nối từ Pod được phép và Pod không được phép.

### 7.3. Ví dụ NetworkPolicy: chỉ cho frontend gọi Spring Boot

Giả sử trong namespace `learning`, frontend Pods có nhãn `app: learning-web`, backend Pods có nhãn `app: learning-api`, ứng dụng nhận TCP 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: learning-api-ingress
  namespace: learning
spec:
  podSelector:
    matchLabels:
      app: learning-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: learning-web
      ports:
        - protocol: TCP
          port: 8080
~~~

Giải thích:

- Policy chọn các Pod có `app=learning-api` trong namespace `learning`.
- Ingress TCP 8080 từ Pods `learning-web` **cùng namespace** được phép theo policy.
- Những nguồn khác không được policy trên cho phép vào Pod đã chọn (trừ khi có NetworkPolicy khác cho phép, vì kết quả là tổng các quy tắc cho phép).
- **Egress của Pod không bị policy này cô lập**, vì `policyTypes` chỉ có Ingress.

**Nếu muốn cho ingress từ load balancer, health checks hoặc một namespace khác**, cần mô hình hóa đúng nguồn traffic và bổ sung rule phù hợp. Đừng áp dụng policy minh họa lên production rồi phát hiện health check/Ingress đã bị chặn.

### 7.4. Default-deny egress và DNS

Một default-deny egress policy có thể ngăn Pod phân giải DNS hoặc gọi RDS/OSS. Khi xây dựng egress policy, phải cho phép **CoreDNS/kube-dns**, DNS cần thiết, đúng service ports và các endpoint nghiệp vụ. Điều kiện DNS/đường đi còn khác theo dataplane.

Một ví dụ chính sách **chỉ mô tả ý định**, không áp dụng nguyên xi:

~~~text
learning namespace:
  allow ingress to learning-api:8080 from learning-web
  allow egress DNS to CoreDNS over UDP/TCP 53
  allow egress database to approved RDS address/port
  allow egress HTTPS to approved OSS/services as required
  deny all other flows where dataplane/policy supports enforcement
~~~

Kubernetes NetworkPolicy chuẩn **không có rule tường minh Deny theo kiểu firewall**; nó định nghĩa danh sách **allow** với isolation dựa trên policy. Khi nói “deny others”, đó là kết quả của **default-deny + các allow rules** tương ứng, không phải một Action: Deny trực tiếp trong YAML Kubernetes chuẩn.

### 7.5. Source IP của Pod khi kết nối RDS

Ví dụ hệ thống:

- API Pod ở Terway có IP `10.20.100.21`.
- API Pod ở Flannel có IP `172.20.1.10`, nhưng traffic tới RDS có thể được SNAT sang node IP `10.20.10.11`.

Khi cấu hình **RDS IP whitelist**:

- Terway: cân nhắc dải Pod IP/vSwitch, SG và quy tắc network thực.
- Flannel: có thể cần allowlist **node private IP/CIDR**, không nhất thiết Pod CIDR ảo.
- Không copy nguyên mẫu allowlist Terway sang Flannel mà chưa quan sát source IP thật trên đường lưu lượng.

**IP không phải danh tính nghiệp vụ an toàn.** Vẫn cần database credentials, TLS và phân quyền dữ liệu. Nếu dùng nhiều namespace/tenant, cân nhắc isolate ở ứng dụng và quyền RDS, không chỉ bằng source CIDR.

## 8. Kết nối ngoài cluster: VPC, CEN, VPN, OSS và on-premises

### 8.1. Pod-to-Pod trong cluster

- Với **Terway**, Pod IP là địa chỉ VPC-native theo mô hình được hỗ trợ; đường đi phụ thuộc ENI/SG/NetworkPolicy và các thành phần service forwarding.
- Với **Flannel**, Pod có địa chỉ trong container CIDR và ACK thiết lập routing thông qua VPC route table để Pod trên nhiều node liên lạc.

Trong cả hai trường hợp, **Kubernetes Service** cấp địa chỉ/tên dịch vụ ổn định cho client. Không dựa vào Pod IP cố định khi ứng dụng thường xuyên rolling update.

### 8.2. Pod-to-VPC resources

Ví dụ `learning-api` gọi RDS private endpoint:

~~~text
Spring Boot Pod -> Service DNS / Private endpoint
 -> route / ENI / node forwarding
 -> Security Group + RDS whitelist
 -> RDS authentication + TLS
~~~

Nếu DNS thành công nhưng TCP timeout, hãy xem network route/SG/whitelist. Nếu TCP thông nhưng database trả Access denied, kiểm tra username/database privileges. Không sửa CNI để chữa lỗi IAM hoặc DB authentication.

### 8.3. Kết nối hybrid và liên vùng

- Với Terway, Pod IP thuộc VPC có thể đi qua các route phù hợp khi kết nối CEN, VPN hoặc Express Connect, nhưng cần kiểm tra **đường trả về** và chính sách an ninh.
- Với Flannel, Pod CIDR ảo có thể không được mạng ngoài biết; có thể cần route được quảng bá hoặc SNAT/Service endpoint tùy kiến trúc. Không mặc định on-premises có thể gọi thẳng Pod IP.
- Thiết kế **non-overlapping CIDRs** từ đầu; trùng dải Pod/Service và on-premises gây route ambiguous hoặc không thể liên lạc.
- Với đa region, kiểm tra quota, sản phẩm hỗ trợ, bảo mật và chi phí truyền dữ liệu.

### 8.4. Truy cập OSS và các API Alibaba Cloud

Dù Terway hay Flannel, gọi OSS cần:

1. **Endpoint đúng region** và DNS giải được.
2. Đường network hợp lệ: NAT/EIP hoặc private endpoint theo dịch vụ/tính năng hỗ trợ.
3. NetworkPolicy (nếu đang enforced) và Security Group không chặn flow.
4. **RAM role/workload identity hoặc STS credentials** đủ quyền OSS Action/Resource.
5. TLS, timeout, retry và quan sát HTTP error code.

CNI không cấp quyền `oss:GetObject`; thay đổi Terway/Flannel không làm AccessKey hết hạn trở nên hợp lệ.

## 9. Tích hợp Service và ALB Ingress

### 9.1. Service types

Kubernetes có một số Service types:

- **ClusterIP:** endpoint nội bộ cluster cho nhiều Pods.
- **NodePort:** mở cổng trên worker nodes và chuyển vào backend.
- **LoadBalancer:** liên kết hệ thống cân bằng tải được cloud provider hỗ trợ.
- **Headless Service:** phục vụ discovery Pod/endpoints trực tiếp qua DNS.
- **ExternalName:** ánh xạ DNS tới tên ngoài cluster.

Việc sử dụng một Service type **không tự đảm bảo** load balancer được cấu hình hay có thể reach backend. Cần xét ACK cloud controller/ALB Ingress controller, SG và khả năng kết nối CNI.

### 9.2. CNI ảnh hưởng đường đi ALB Ingress

**Terway** có các mô hình kết nối tới backend Pod theo khả năng controller/network plugin, giảm một số bước forwarding qua node.

**Flannel** trong bảng so sánh ACK hiện hành có giới hạn: **ALB Ingress chỉ có thể chuyển tiếp đến Service loại NodePort hoặc LoadBalancer, không hỗ trợ ClusterIP làm backend theo đường tích hợp đó**.

Không nhầm câu trên với việc ClusterIP hoàn toàn không hoạt động trên Flannel. Microservices **vẫn có thể gọi nhau bằng ClusterIP Service** trong cluster.

### 9.3. Sơ đồ lựa chọn ingress

~~~mermaid
flowchart TD
    CLIENT["HTTPS client"] --> ALB["Alibaba Cloud ALB Ingress"]
    ALB --> CHOICE{"ACK CNI?"}
    CHOICE -->|"Terway theo mode hỗ trợ"| POD["Pod backend / traffic model phù hợp"]
    CHOICE -->|"Flannel"| NP["NodePort / LoadBalancer backend"]
    NP --> NODE["Worker node"]
    NODE --> FB["Pod backend"]
    POD --> APP["Spring Boot API"]
    FB --> APP
~~~

Cần xác nhận controller version, cấu hình Service, backend target type và SG/health checks trước khi áp dụng trên production.

## 10. Ra quyết định: khi nào chọn Terway, khi nào chọn Flannel?

### 10.1. Bộ câu hỏi nhanh

1. Có cần **Kubernetes NetworkPolicy** để cô lập microservices/tenant không?
2. Có cần **Pod IP thuộc VPC**, giữ source IP hoặc Pod-specific SG/vSwitch không?
3. Có cần **static Pod IP**, dual-stack hay inter-cluster Pod communication theo tính năng hỗ trợ không?
4. Có nhu cầu throughput/latency cao và dự định dùng DataPath V2 hoặc exclusive ENI không?
5. Số node/Pod dự kiến có vượt giới hạn route table của Flannel không?
6. VPC có đủ **Pod vSwitch IP và ENI quota** nếu dùng Terway không?
7. ALB/Ingress sẽ kết nối **Service backend** nào?
8. Nhóm vận hành có sẵn năng lực giám sát ENI/IPAM, policy và quota không?
9. Có dự kiến kết nối mạng on-premises hoặc đa VPC/region không?
10. Cluster cần khả năng mở rộng và bảo mật đến mức nào trong 12–24 tháng?

### 10.2. Ma trận chọn nhanh

| Kịch bản | Ưu tiên xem xét | Lý do |
| --- | --- | --- |
| Microservices Spring Boot production, nhiều namespace | **Terway shared ENI** | NetworkPolicy (khi bật), VPC IP và khả năng mở rộng |
| Workload low-latency đặc biệt, ít Pod/node | **Terway exclusive ENI** | ENI riêng, hiệu năng cao; **không có NetworkPolicy** trong mode này |
| Cluster nhỏ để học Kubernetes căn bản | **Flannel** có thể phù hợp | Cấu hình đơn giản, ít yêu cầu policy |
| Nhiều API cần kiểm soát ingress/egress từng Pod | **Terway shared ENI** | NetworkPolicy và Pod network controls phù hợp |
| Cần Pod-specific SG/vSwitch/static IP | **Terway** với mode/tính năng tương thích | Trunk/exclusive ENI, yêu cầu quota và IP |
| Số node lớn, cần vượt giới hạn route table | **Terway** thường thích hợp hơn | Flannel chịu route-table constraint |
| VPC còn rất ít IP Pod vSwitch | **Đánh giá capacity trước**, không chọn theo tên | Terway có thể kẹt Pod IP; Flannel chịu Pod CIDR/routes |
| Chạy ALB Ingress backend ClusterIP | **Đối chiếu Terway controller mode** | Flannel có hạn chế trên đường tích hợp này |
| Kết nối Pod trực tiếp qua nhiều VPC/cluster | **Terway** theo điều kiện route/SG | VPC-native Pod IP thuận lợi hơn |
| Không có yêu cầu policy/Pod SG và traffic vừa phải | **Flannel** có thể đủ | Tránh complexity không cần thiết |

**Khuyến nghị thiết kế:** với môi trường production có yêu cầu segmentation, nhiều service, kết nối RDS và khả năng mở rộng cao, **Terway shared ENI** thường là ứng viên ưu tiên. Nhưng quyết định cuối phải dựa trên **Pod density, loại ECS, quota, region, chi phí, benchmark và cách vận hành**.

### 10.3. Một sơ đồ quyết định

~~~mermaid
flowchart TD
    START["Thiết kế ACK cluster mới"] --> POLICY{"Cần NetworkPolicy chuẩn Kubernetes?"}
    POLICY -->|"Có"| SHARED["Terway shared ENI<br/>Bật NetworkPolicy"]
    POLICY -->|"Không"| PERF{"Cần ENI riêng/low latency đặc biệt?"}
    PERF -->|"Có"| EXCL["Terway exclusive ENI<br/>Kiểm tra số ENI và SG"]
    PERF -->|"Không"| SCALE{"Cluster lớn, Pod VPC IP hoặc ALB Pod backend?"}
    SCALE -->|"Có"| GENERAL["Terway shared ENI"]
    SCALE -->|"Không"| SIMPLE["Flannel có thể phù hợp"]
    SHARED --> VERIFY["Kiểm tra IP, quotas, region, phiên bản"]
    EXCL --> VERIFY
    GENERAL --> VERIFY
    SIMPLE --> VERIFY
~~~

Không chọn exclusive ENI chỉ vì “Terway mạnh hơn Flannel”: khi cần **Kubernetes NetworkPolicy**, exclusive ENI không đáp ứng yêu cầu đó theo tài liệu hiện hành.

## 11. Thực hành: triển khai Spring Boot trên ACK với Terway

### 11.1. Yêu cầu hệ thống

Nền tảng học trực tuyến gồm:

- **learning-web:** frontend hoặc web gateway.
- **learning-api:** Spring Boot API, gọi RDS private và đọc OSS.
- **learning-worker:** xử lý báo cáo bất đồng bộ.
- **RDS:** dữ liệu khóa học/học viên.
- **OSS:** tài liệu và báo cáo.

Yêu cầu bảo mật: chỉ `learning-web` được gọi `learning-api` qua TCP 8080 trong namespace `learning`; backend phải có quyền OSS phù hợp; dữ liệu cá nhân không public.

Dự toán ban đầu **giả định**:

| Tài nguyên | Giá trị mẫu |
| --- | --- |
| VPC | 10.20.0.0/16 |
| Node vSwitch Zone A/B | 10.20.10.0/24, 10.20.20.0/24 |
| Terway Pod vSwitch Zone A/B | 10.20.100.0/22, 10.20.104.0/22 |
| Kubernetes Service CIDR | 172.21.0.0/20 |
| API replicas | 3 lúc tải thường, scale tới 12 khi peak |
| API listener | TCP 8080 |
| NetworkPolicy | Shared ENI mode, feature bật |
| Database | RDS private, user/password hoặc cơ chế xác thực phù hợp |
| OSS | Quyền GetObject chỉ một prefix, qua workload identity phù hợp |

Các số liệu, IP và tên chỉ phục vụ bài tập, không phải tài nguyên đang tồn tại.

### 11.2. Chọn CNI khi tạo cluster

Trong **ACK Console**:

1. Tạo **ACK managed cluster**, chọn region/zone và VPC phù hợp.
2. Quy hoạch và chọn **node vSwitches** với IP còn trống ở ít nhất hai zone nếu thiết kế HA yêu cầu.
3. Ở mục **Network Plug-in**, chọn **Terway**.
4. Chọn **Pod vSwitches** đủ IP cho dự tính scale-out, phân bố đúng zone.
5. Chọn **shared ENI** ở vị trí hỗ trợ tương ứng (với Terway mới có thể theo node pool).
6. **Bật hỗ trợ NetworkPolicy** theo tài liệu/phiên bản.
7. Xác nhận Service CIDR không chồng lấn với VPC/on-premises.
8. Chọn loại ECS node có ENI/IP capacity phù hợp; kiểm tra quota và ngân sách.
9. Tạo cluster và chờ node pool/terway components healthy trước khi triển khai app.

Giao diện và trường cụ thể có thể thay đổi theo phiên bản ACK. **Không chỉnh sửa thủ công các field hệ thống trong `eni-config` hoặc Terway CRDs** để sửa lỗi thiếu IP nếu chưa có hướng dẫn chính thức.

### 11.3. Tạo namespace và Deployment

Một Deployment tối giản cho bài thực hành:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-api
  namespace: learning
spec:
  replicas: 3
  selector:
    matchLabels:
      app: learning-api
  template:
    metadata:
      labels:
        app: learning-api
    spec:
      containers:
        - name: api
          image: registry.example.com/learning/api:1.0.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: learning-api
  namespace: learning
spec:
  type: ClusterIP
  selector:
    app: learning-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

**Đây là file minh họa**, cần thay image registry thật và bổ sung ServiceAccount, quyền workload, ConfigMap/Secret, PodSecurityContext, probes phù hợp và kiểm tra quota. Không đặt database password trực tiếp trong YAML manifest lưu Git.

### 11.4. Áp dụng NetworkPolicy

Trong môi trường lab đã bật **Terway shared ENI NetworkPolicy**, áp dụng policy `learning-api-ingress` ở mục 7.3. Kiểm tra từ:

- Một `learning-web` Pod có label đúng: kết nối tới `learning-api:80` thành công nếu backend healthy.
- Một Pod khác cùng namespace nhưng không có label `learning-web`: kết nối vào `learning-api` phải bị chặn theo policy.
- Kiểm tra luồng từ ALB/healthcheck nếu có, vì policy ingress có thể chặn nguồn bên ngoài khi chưa được khai báo.
- Kiểm tra egress RDS/OSS khi triển khai default-deny egress riêng.

**NetworkPolicy chỉ là tầng mạng.** Spring Security vẫn phải kiểm tra token và quyền nghiệp vụ.

### 11.5. Quan sát Pod IP

Sau khi `kubectl` đã kết nối tới cluster được cấp phép:

~~~bash
# Chỉ đọc trạng thái, không làm thay đổi workload.
kubectl get nodes -o wide
kubectl get pods -n learning -o wide
kubectl get svc -n learning -o wide
kubectl get networkpolicy -n learning

# Xem Pod được lên lịch node nào và có sự kiện cấp IP không.
kubectl describe pod -n learning <pod-name>

# Xem hệ thống CNI, tên DaemonSet/Pod thực tế tùy phiên bản ACK.
kubectl get pods -n kube-system -o wide
~~~

Trong Terway, đối chiếu Pod IP với **Pod vSwitch CIDR** đã cấu hình. Trong Flannel (ở cluster khác), đối chiếu IP với **Pod CIDR ảo**. Không tìm cách “sửa” IP của Pod bằng cách thay trực tiếp interface trong ECS.

### 11.6. Kiểm tra DNS, Service và mạng ra ngoài

Kiểm thử từ một Pod được cấp quyền, có công cụ curl/dns tương ứng:

~~~bash
# Ví dụ thực thi từ một Pod kiểm thử thuộc namespace learning.
# Chỉ chạy nếu trong container có công cụ và chính sách cho phép.
kubectl exec -n learning <test-pod> -- \
  nslookup learning-api.learning.svc.cluster.local

kubectl exec -n learning <test-pod> -- \
  curl --fail --connect-timeout 3 --max-time 10 \
  http://learning-api.learning.svc.cluster.local/actuator/health/readiness
~~~

Nếu Pod gọi Service bằng port 80, đường tới backend được Kubernetes Service chuyển tới `targetPort: 8080`; NetworkPolicy cần xem **port và luồng tại điểm enforcement** theo chính sách được hỗ trợ. Không suy ra từ một lần curl thành công rằng mọi quy tắc mạng đều đã đúng; cần cả **negative tests**.

### 11.7. Theo dõi trong khi scale-out

Thử tăng replicas từ 3 lên 12 chỉ trong môi trường có quota/budget:

~~~bash
# Chỉ chạy trên cluster lab được cấp phép.
kubectl scale deployment learning-api -n learning --replicas=12

kubectl rollout status deployment/learning-api -n learning
kubectl get pods -n learning -o wide
~~~

Quan sát:

- Pod có chuyển từ Pending/ContainerCreating sang Running/Ready không?
- Có đủ **Pod IP** trong vSwitch và đủ ENI/private IP trên node không?
- Có cần autoscale node pool để tăng capacity CPU/RAM không?
- API p95/p99 có cải thiện không, hay RDS/OSS là bottleneck?
- Có lỗi `FailedCreatePodSandBox`, `failed to allocate IP` hoặc `CNI ADD` không?
- Có thay đổi chi phí ECS, ENI liên quan, NAT hoặc truyền dữ liệu?

Thử trả replicas về mức ban đầu sau khi đã thu thập bằng chứng; không để môi trường lab dùng capacity cao ngoài nhu cầu.

## 12. Thực hành so sánh Flannel trong cluster thử nghiệm khác

Vì không thể đổi plugin của cluster đang chạy, để so sánh cần **hai cluster lab riêng**, dùng cùng vùng và workload tương đương khi khả thi.

### 12.1. Mô hình Flannel

1. Tạo ACK managed cluster mới chọn **Flannel**.
2. Chọn **Pod CIDR** và **Service CIDR** không chồng lấn.
3. Kiểm tra quota VPC route table, số node và Pod limit.
4. Triển khai cùng image Spring Boot, resource requests, replicas và database test.
5. So sánh Pod IP thuộc container CIDR, node IP thuộc VPC.
6. Kiểm tra Service-to-Service, Pod-to-RDS, DNS và đường đi load balancer.
7. **Không dùng NetworkPolicy YAML làm một biện pháp kiểm soát có hiệu lực**; Flannel không enforce resource này trong ACK.

### 12.2. Ma trận đo so sánh

| Phép đo | Terway | Flannel | Diễn giải |
| --- | --- | --- | --- |
| Pod IP | VPC/vSwitch | Virtual Pod CIDR | Kiểm tra `kubectl get pods -o wide` |
| Pod-to-Pod RTT | Đo bằng công cụ được phép | Đo cùng điều kiện | Không chỉ dựa benchmark nhà cung cấp |
| Pod-to-RDS | Xem source IP và timeout | Xem source IP/SNAT | So sánh whitelist và audit |
| NetworkPolicy deny | Có hiệu lực trong shared ENI đã bật | Không có enforcement | Không coi create resource là đủ |
| ALB Ingress backend | Theo loại Service/mode hỗ trợ | NodePort/LoadBalancer | Kiểm tra controller và backend |
| Pod density | Theo ENI/IP/instance | Theo Pod CIDR/node/route | Đo trước scale-out |
| Node scale | Theo cluster limits | Theo route quotas | Kiểm tra từng bước mở rộng |
| Cost | ECS, network, addon, LB | ECS, network, addon, LB | Theo billing thực tế |

**Không công bố một cặp số RTT hay throughput tự tạo như kết quả đo của Alibaba Cloud.** Muốn kết luận phải giữ cùng instance class, region/zone, CPU request/limit, app build, dữ liệu, concurrency và thời điểm.

## 13. Xử lý sự cố mạng ACK theo từng tầng

### 13.1. Quy trình chẩn đoán tổng quát

~~~mermaid
flowchart TD
    START["Pod không Ready hoặc request timeout"] --> POD{"Pod đã có IP và Running?"}
    POD -->|"Không"| CNI["Xem Pod events, CNI, ENI/IP/route quotas"]
    POD -->|"Có"| DNS{"DNS/Service name phân giải?"}
    DNS -->|"Không"| CORE["CoreDNS, Service, DNS egress policy"]
    DNS -->|"Có"| TCP{"TCP tới đích thành công?"}
    TCP -->|"Không"| NET["Route, SG, NetworkPolicy, NACL, source IP"]
    TCP -->|"Có"| APP["HTTP status, RDS auth, IAM, application logs"]
~~~

Trước khi sửa một thành phần, xác định **source Pod, destination Pod/Service, protocol, port, namespace, node, thời gian và lỗi**.

### 13.2. Bảng sự cố phổ biến

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Pod Pending lâu | Node thiếu CPU/RAM, taints, quota, IPAM | `kubectl describe pod`, scheduler events, node allocatable |
| FailedCreatePodSandBox | CNI ADD lỗi, Terway thiếu IP/ENI, Flannel route/IP allocation | Pod events, CNI component logs, cloud quotas |
| Terway Pod IP không cấp được | Pod vSwitch hết IP, instance hết ENI/private IP, ENI status | IP còn lại, instance ENI limits, Terway logs |
| Flannel thêm node thất bại | VPC route quota, Pod CIDR per node, subnet conflict | VPC route table, ACK quotas, Pod CIDR |
| Pod-to-Pod cùng node được, khác node lỗi | VPC routing, SG, ENI hoặc CNI forwarding | Node locations, routes, SG, dataplane |
| DNS lookup timeout | CoreDNS unhealthy, policy egress chặn 53, UDP/TCP | `kubectl get pods -n kube-system`, NetworkPolicy, DNS Service |
| Service ClusterIP timeout | Selector sai, EndpointSlice không có ready addresses | Service selector, EndpointSlices, probes |
| RDS timeout từ Terway | SG, route, RDS whitelist chưa cho Pod IP | Pod IP/vSwitch CIDR, TCP port, private endpoint |
| RDS timeout từ Flannel | SNAT/source node IP khác allowlist | Quan sát source IP thật, node subnet, route |
| NetworkPolicy không chặn | Flannel, exclusive ENI hoặc Terway shared chưa bật support | CNI mode, component version, policy selector |
| NetworkPolicy chặn cả frontend | Selector/namespace sai hoặc ALB healthchecks chưa được phép | Effective policy, negative/positive tests |
| ALB không tới backend Flannel | Service type không phù hợp, health/NodePort/SG | ALB controller, NodePort/LoadBalancer config |
| Có IP nhưng không ra Internet | Thiếu NAT/EIP, route, SG hoặc NetworkPolicy egress | VPC route, NAT, DNS, security |
| OSS trả AccessDenied | RAM policy/workload credentials không đủ | Action/Resource/STS, bucket policy |
| Pod đổi IP làm client lỗi | Client hard-code IP, thiếu Service/endpoint handling | Service DNS, retry, readiness và rolling deploy |
| Hiệu năng giảm khi bật DataPath V2 | Kernel/conntrack limits, policy hoặc eBPF behavior | Compatibility, eBPF metrics, TCP retry, app SLO |

### 13.3. Câu hỏi xác định lỗi ở lớp nào

**Lỗi `FailedCreatePodSandBox`:** trước hết kiểm tra **Pod events/CNI agent**. Không xử lý bằng cách mở tất cả Security Group hoặc tăng RAM role privilege.

**Lỗi HTTP 403 OSS:** nếu DNS và TLS đã kết nối được đến OSS, hãy kiểm tra **STS/RAM/bucket policy**, không vội kết luận Terway/Flannel hỏng.

**Lỗi NetworkPolicy không có hiệu lực:** kiểm tra **CNI hiện tại, shared/exclusive ENI, feature toggle, kernel/terway version**. Với Flannel, NetworkPolicy không được hỗ trợ.

**Lỗi `CrashLoopBackOff` sau khi Pod có IP:** có thể ứng dụng lỗi cấu hình, JVM/heap, readiness hoặc dependency; dùng `kubectl logs` và application metrics, không chỉ xem CNI.

### 13.4. Các lệnh an toàn để thu thập bằng chứng

~~~bash
kubectl get pod -A -o wide
kubectl get nodes -o wide
kubectl get svc -A
kubectl get endpointslice -A

# Chọn đúng Pod có lỗi:
kubectl describe pod -n learning <pod-name>
kubectl logs -n learning <pod-name> --tail=100

# Chỉ đọc tài nguyên policy và sự kiện:
kubectl get networkpolicy -A
kubectl get events -n learning --sort-by=.lastTimestamp
~~~

Các lệnh ở trên phục vụ **quan sát**, không cần chạy `kubectl delete pod -n kube-system` để thử “sửa nhanh”. Tự xóa Terway/Flannel system pods hoặc sửa CRD có thể gây gián đoạn hàng loạt Pod.

## 14. Đổi từ Flannel sang Terway khi cluster đang production

### 14.1. Không nâng cấp bằng cách sửa tham số CNI

ACK không hỗ trợ **in-place network plugin switch** giữa hai plugin sau tạo cluster. Không nên:

- Cài chồng Terway vào một Flannel cluster đang hoạt động để thử đổi dataplane.
- Sửa trực tiếp CNI file trên ECS node hoặc ENI cấu hình do ACK quản lý.
- Đổi Pod CIDR/Service CIDR bằng cách sửa ConfigMap mà không có workflow được hỗ trợ.
- Di chuyển Pod IP bằng cách sửa network namespace trong container.
- Xóa Flannel DaemonSet trên production và kỳ vọng các Pod tự chuyển sang Terway.

Phương án an toàn là **dựng ACK cluster mới dùng Terway**, sau đó chuyển workload có kiểm thử.

### 14.2. Runbook migration blue/green

1. **Kiểm kê** deployments, services, ingress, ConfigMaps, Secrets, ServiceAccounts, volumes, autoscaling rules, network policies, monitoring và resource quotas.
2. **Quy hoạch VPC/CIDR:** Pod vSwitch IP, zone, SG, route, kết nối RDS/OSS và mạng hybrid; kiểm tra chồng lấn.
3. **Tạo cluster đích** với Terway shared ENI/NetworkPolicy nếu yêu cầu bảo mật.
4. **Thiết lập IAM/workload identity:** RAM permission và ServiceAccounts đúng theo mô hình mới.
5. **Triển khai ứng dụng staging** với cùng image, health checks, database/OSS endpoints và cấu hình bí mật.
6. **Kiểm thử network:** ingress, Pod-to-Pod, DNS, RDS whitelist theo Pod IP, OSS, NetworkPolicy negative tests.
7. **Kiểm thử tải/HA:** scale-out Pod và node, Pod IP pool, ENI quotas, một zone lỗi, p95/p99 API.
8. **Chuẩn bị dữ liệu:** nếu workload stateful, định nghĩa DB migration/replication, storage class/PV và kế hoạch RPO/RTO.
9. **Chuyển traffic có kiểm soát** bằng DNS/Ingress/load balancer theo khả năng của hệ thống; giám sát 4xx/5xx/p99 và connection draining.
10. **Rollback:** giữ cluster cũ trong cửa sổ an toàn, đảm bảo phương án quay lại về dữ liệu và DNS.
11. **Decommission:** chỉ xóa cluster cũ sau khi đối chiếu workload, dữ liệu, key, billing và backup.

**Đổi CNI không chỉ là đổi Pod IP.** Các allowlist RDS, các firewall rule hybrid, log audit source IP và loại backend của ALB có thể phải cập nhật cùng lúc.

## 15. Bảo mật, tính sẵn sàng và chi phí vận hành

### 15.1. Thiết kế HA qua nhiều zone

- Phân bố node pools qua các vSwitch ở ít nhất hai zone nếu kiến trúc và sản phẩm hỗ trợ.
- Với Terway, **Pod vSwitches** phải có IP còn trống ở những zone mà scheduler có thể đặt Pod.
- Dùng pod anti-affinity hoặc topology spread constraints để tránh mọi replica Spring Boot tập trung vào một node/zone.
- Kiểm tra RDS, ALB, OSS endpoints và đường mạng dự phòng, không chỉ số Pod replicas.
- Có PodDisruptionBudget cho workload quan trọng và rollout strategy phù hợp.
- Theo dõi IPAM dưới tải cao và khi thay node hàng loạt trong node pool upgrades.

### 15.2. Chi phí nào liên quan đến CNI?

| Khoản mục | Terway | Flannel |
| --- | --- | --- |
| CNI plugin | Theo tài liệu Terway, plugin không thu phí riêng | Plugin nguồn mở; không mặc định có phí license |
| Tài nguyên node | CPU/memory cho plugin/agent và workload | CPU/memory cho plugin/agent và workload |
| IP/ENI/network capacity | Phải tính IP/ENI quotas, node instance classes | Phải tính VPC route quotas, node size |
| ECS instances / node pools | Phí compute, disk, bandwidth theo lựa chọn | Tương tự |
| ALB/CLB, NAT, EIP | Phí theo sản phẩm/traffic thực | Tương tự |
| Cross-zone / cross-region traffic | Có thể phát sinh theo đường lưu lượng | Có thể phát sinh theo đường lưu lượng |
| Metrics, logs, tracing | Chi phí thu thập/lưu trữ | Tương tự |
| Migration giữa CNI | Có thể cần chạy hai cluster song song tạm thời | Tương tự |

**Không suy luận “Terway miễn phí” có nghĩa sử dụng ACK cluster/network không có chi phí.** Cần xét toàn bộ hóa đơn ECS, ACK control plane theo gói, data transfer, NAT, LB, giám sát và vận hành.

### 15.3. Bảo mật theo nhiều lớp

- **Kubernetes RBAC**: ai được tạo/sửa deployments, secrets, network policies và namespaces.
- **RAM**: ai được quản lý ACK, ECS, VPC, ENI, OSS, RDS; workload nhận identity ngắn hạn phù hợp.
- **Security Group**: chỉ cho những đường kết nối cần thiết giữa node/Pod/ALB/RDS.
- **NetworkPolicy**: cô lập ingress/egress giữa Pods khi dùng Terway shared ENI và feature được bật.
- **TLS và application authorization**: bảo vệ dữ liệu học viên trên đường truyền và trong nghiệp vụ.
- **Audit**: thay SG, CNI addon, network policy, role, VPC routes và scaling operations.
- **Secrets**: không nhúng AccessKey hoặc database password vào image/manifest công cộng.

Khi network policy của một namespace có hiệu lực, hãy kiểm thử cả **positive path và negative path**. Một namespace “default deny” nhưng mở nhầm rule rộng có thể làm mất giá trị segmentation.

## 16. Những sai lầm thường gặp

**“Flannel trên ACK lúc nào cũng là VXLAN.”** Không chính xác cho managed cluster theo tài liệu lựa chọn CNI: ACK sử dụng **VPC route mode**. Cần phân biệt với upstream Flannel và ACK Edge.

**“Terway luôn hỗ trợ NetworkPolicy trong mọi mode.”** Sai. **Shared ENI** hỗ trợ khi được bật; **exclusive ENI không hỗ trợ** NetworkPolicy theo tài liệu Terway hiện hành.

**“Tạo đối tượng NetworkPolicy thì chắc chắn Pod đã được cách ly.”** Sai. Nếu CNI không enforce policy, YAML được lưu nhưng không chặn traffic.

**“Pod IP luôn nằm trong VPC.”** Chỉ phù hợp với Terway VPC-native; Flannel dùng Pod CIDR ảo.

**“Thêm node là tăng số Pod vô hạn.”** Sai. Terway có quota vSwitch IP/ENI, Flannel có Pod CIDR/node route quotas, cả hai có CPU/RAM và giới hạn cluster.

**“Có 1.024 IP trong /22 nghĩa là có thể chạy đúng 1.024 Pods.”** Sai. Phải trừ IP dành riêng, hạn mức ENI/node và Pod system/rollout.

**“RDS whitelist của Flannel và Terway giống nhau.”** Không mặc định. Source IP Pod hoặc node có thể khác theo đường egress.

**“ClusterIP không dùng được ở Flannel.”** Sai khi nói chung: ClusterIP hoạt động nội bộ; hạn chế cụ thể liên quan **ALB Ingress backend** trong bảng so sánh ACK.

**“Sau khi tạo cluster có thể chuyển Flannel sang Terway bằng một cú click.”** Không hỗ trợ đổi trực tiếp CNI. Cần migration sang cluster mới.

**“Pod có IP là đã gọi OSS được.”** Chưa đủ: DNS, route, SG, TLS, RAM role, bucket policy và endpoint đều quan trọng.

**“Muốn sửa lỗi cấp IP, xóa Terway CRD hoặc sửa ENI thủ công.”** Nguy hiểm; có thể làm hỏng mạng cluster.

**“DataPath V2 chắc chắn giải quyết mọi vấn đề latency.”** Không đúng: Java GC, RDS queries, connection pool và TLS có thể là nút thắt lớn hơn dataplane.

## 17. Checklist thiết kế và câu hỏi ôn tập

### 17.1. Checklist trước khi tạo cluster production

- [ ] Xác định cluster type, region, Kubernetes/ACK version và CNI được hỗ trợ.
- [ ] Chọn **Terway hoặc Flannel trước khi tạo cluster**; đã ghi lý do và giới hạn.
- [ ] VPC CIDR, node vSwitch, Pod CIDR/Pod vSwitch và Service CIDR không chồng lấn.
- [ ] Có đủ IP node, Pod IP, ENI/private IP và route quotas cho dự báo tăng trưởng.
- [ ] Với Terway, xác định **shared/exclusive ENI** và version/node pool mode.
- [ ] Nếu cần NetworkPolicy, đã chọn **Terway shared ENI**, bật feature và có negative test.
- [ ] Nếu cần Trunk ENI/pod SG/vSwitch/static IP, đã xác nhận điều kiện hỗ trợ.
- [ ] DataPath V2 chỉ bật khi kernel, version và monitoring phù hợp.
- [ ] Nếu dùng Flannel, đã chấp nhận không hỗ trợ NetworkPolicy và giới hạn ALB Ingress backend.
- [ ] Đã kiểm tra ingress/egress source IP thật tới RDS/OSS/on-premises.
- [ ] Đã thử CoreDNS, ClusterIP, cross-node Pod networking và external endpoints.
- [ ] Có Security Group, RAM identity, TLS và application authorization độc lập.
- [ ] Có health checks, logs, alerts cho CNI/IPAM/ENI, Pod scheduling và application SLO.
- [ ] Đã thử scale-out pod/node và rolling upgrade không làm cạn IP pool.
- [ ] HA across zones và chi phí dự phòng được đánh giá.
- [ ] Có runbook xử lý Pod IP exhaustion, CNI errors và migration sang cluster mới.

### 17.2. Câu hỏi tự đánh giá

1. CNI khác với Kubernetes Service ở nhiệm vụ nào?
2. Pod IP trong Terway lấy từ đâu? Trong Flannel lấy từ đâu?
3. Vì sao một cluster ACK không thể đổi thẳng từ Flannel sang Terway sau tạo?
4. Shared ENI và exclusive ENI khác nhau về Pod density và NetworkPolicy thế nào?
5. DataPath V2 dùng cơ chế gì và có trong mode nào?
6. Vì sao Trunk ENI hữu ích khi một Pod cần SG hoặc vSwitch riêng?
7. Tại sao cần quy hoạch IP của cả node và Pod ở Terway?
8. Tại sao Flannel có thể bị giới hạn bởi VPC route table dù Pod CIDR còn nhiều IP?
9. NetworkPolicy YAML có thể được Kubernetes chấp nhận nhưng không có tác dụng khi nào?
10. Tại sao default-deny egress thường làm DNS của ứng dụng lỗi nếu không có ngoại lệ?
11. Vì sao RDS whitelist có thể phải khác nhau giữa Terway và Flannel?
12. Câu “Flannel không hỗ trợ ClusterIP” đúng hay sai và cần giới hạn ngữ cảnh nào?
13. Khi Pod Pending, tại sao không nên kết luận ngay do CNI thiếu IP?
14. Nếu Terway không cấp được IP cho Pod, cần kiểm tra những quota/tài nguyên nào?
15. Khi muốn chuyển CNI trên production, bạn sẽ thiết kế cutover/rollback như thế nào?
16. Những metric nào cho thấy lựa chọn CNI đáp ứng mục tiêu hiệu năng và chi phí?

**Gợi ý trả lời:** (1) CNI thiết lập mạng Pod, Service cung cấp endpoint/discovery ổn định. (2) Terway: VPC/vSwitch qua ENI; Flannel: container Pod CIDR. (3) Plugin chọn khi tạo và không đổi trực tiếp; cần cluster mới. (4) Shared ENI mật độ cao và hỗ trợ NetworkPolicy; exclusive ENI mỗi Pod một ENI, không hỗ trợ NetworkPolicy theo tài liệu. (5) eBPF, trong shared ENI khi hỗ trợ. (6) Để cô lập mạng theo Pod. (7) IP cấp cho Pod tiêu thụ vSwitch pool và quota ENI. (8) Định tuyến Pod subnets tiêu thụ route quota. (9) Khi dùng Flannel hoặc chế độ Terway không enforce. (10) DNS UDP/TCP 53 bị chặn. (11) Source có thể là Pod IP hoặc node IP do SNAT. (12) Sai nếu nói nội bộ; đúng giới hạn backend ALB Ingress trên Flannel theo tài liệu. (13) Thiếu CPU/RAM, taints, quotas hoặc image cũng gây Pending. (14) Pod vSwitch IP, số ENI và private IP trên ENI, kubelet/node constraints. (15) New cluster, test, chuyển traffic, giữ rollback. (16) RTT, throughput, p95/p99, IPAM errors, Pod startup time, node/ENI utilization, billing.

## 18. Tài liệu Alibaba Cloud tham khảo

Thông tin chức năng và giới hạn được tóm lược theo tài liệu chính thức ACK năm **2026**. Trước khi triển khai, kiểm tra đúng **ACK managed/dedicated/edge**, CNI version, Kubernetes version và region:

- [ACK: Terway vs. Flannel CNI plugins](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-between-terway-and-flannel) — bảng so sánh chính thức, cập nhật 14/07/2026; lưu ý mode, policy, ALB backend và source IP.
- [ACK: Plan the network for managed clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning) — CIDR, node/pod subnets, quota và plugin selection.
- [ACK: Cluster network overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/network/) — CNI, Services, Ingress và DNS.
- [ACK: Terway network plugin](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-terway) — shared/exclusive ENI, Trunk ENI, DataPath V2 và NetworkPolicy; cập nhật 30/10/2026.
- [ACK: Use Kubernetes NetworkPolicy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-network-policies) — điều kiện enforcement, kernel, shared ENI và policy examples; cập nhật 20/08/2026.
- [ACK: Adjust number of available Pods per node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/adjusting-the-number-of-node-pods) — giới hạn ENI/IP và Pod CIDR.
- [ACK: Container networking FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-container-networks) — lỗi Pod networking và các tình huống thực tế.
- [ACK: Network management FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-network-management) — câu hỏi về IPAM, ENI, networking mode và Service.
- [ACK: Terway release notes](https://www.alibabacloud.com/help/en/ack/product-overview/terway) — thay đổi tính năng theo phiên bản CNI.

**Kết luận:** chọn **Terway hay Flannel** là quyết định kiến trúc ảnh hưởng lâu dài đến địa chỉ Pod, bảo mật, định tuyến và quy mô cluster. Với microservices production cần NetworkPolicy, kiểm soát network theo Pod và khả năng mở rộng, **Terway shared ENI** thường đáp ứng tốt hơn. Với cluster nhỏ, mạng đơn giản và không có yêu cầu cô lập theo NetworkPolicy, **Flannel** vẫn là lựa chọn hợp lý nếu đáp ứng quota route. Dù chọn phương án nào, phải thử thực tế các luồng Service, RDS, OSS, scaling và khả năng phục hồi trước khi đưa hệ thống lên Alibaba Cloud.
