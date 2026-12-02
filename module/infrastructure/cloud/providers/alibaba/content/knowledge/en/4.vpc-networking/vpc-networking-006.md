# Địa chỉ IP riêng, IP công cộng và Elastic IP Address trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản và phân quyền đến VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện. Để thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát được và kiểm soát chi phí, trước tiên phải hiểu **địa chỉ IP nào dùng trong mạng riêng, địa chỉ nào giúp truy cập Internet và cách công khai dịch vụ mà không làm lộ các thành phần không cần thiết**.

Ví dụ một hệ thống có ECS chạy ứng dụng web, RDS lưu dữ liệu và một tác vụ đồng bộ cần gọi API bên ngoài. Cả ba thành phần có thể giao tiếp qua **IP riêng** trong VPC. Chỉ những điểm cần giao tiếp với Internet mới cần cơ chế **IP công cộng** phù hợp, chẳng hạn **Elastic IP Address (EIP)**, cân bằng tải công cộng hoặc **Internet NAT Gateway**.

> Bài tập trung vào **IPv4**. IPv6 trên Alibaba Cloud có cơ chế cấp phát, định tuyến và bảo mật riêng; không nên coi EIP IPv4 là giải pháp cấp địa chỉ IPv6 cho một tài nguyên.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **private IPv4**, **public IPv4 cố định gắn trực tiếp ECS** và **Elastic IP Address (EIP)**.
- Giải thích cách VPC, vSwitch, ENI, route table và security group ảnh hưởng đến một luồng mạng.
- Vẽ đường đi gói tin khi ECS sử dụng EIP trực tiếp, hoặc đi ra Internet qua Internet NAT Gateway với SNAT; phân biệt SNAT và DNAT.
- Chọn cách cung cấp Internet access phù hợp cho máy ứng dụng, hệ thống chỉ cần truy cập ra ngoài, dịch vụ web công khai và workload cần failover.
- Tạo, liên kết, kiểm tra, tháo và giải phóng EIP an toàn trong môi trường thử nghiệm.
- Chẩn đoán các lỗi thường gặp: sai Region, thiếu route, security group từ chối, dịch vụ chưa lắng nghe, sai DNS/endpoint hoặc EIP chưa liên kết.
- Đánh giá chi phí EIP và băng thông Internet, tránh giữ tài nguyên không dùng hoặc phơi mở cổng quá mức.

## 2. Ba loại địa chỉ thường gặp

### 2.1. Địa chỉ IP riêng (Private IPv4)

**Private IP** là địa chỉ dùng để liên lạc trong mạng riêng; nó không thể được định tuyến trực tiếp từ Internet công cộng. Các dải IPv4 riêng theo RFC 1918 là:

| Dải CIDR | Khoảng địa chỉ | Ví dụ sử dụng |
| --- | --- | --- |
| `10.0.0.0/8` | `10.0.0.0` đến `10.255.255.255` | Mạng VPC tổ chức lớn, chia nhiều subnet |
| `172.16.0.0/12` | `172.16.0.0` đến `172.31.255.255` | Mạng ứng dụng, mạng nội bộ |
| `192.168.0.0/16` | `192.168.0.0` đến `192.168.255.255` | Môi trường nhỏ, mạng văn phòng |

Trong Alibaba Cloud VPC, mỗi ECS có một **primary private IPv4** trên **primary Elastic Network Interface (ENI)**, được cấp từ CIDR của vSwitch nơi ECS đặt. Nếu không tự chỉ định, nền tảng chọn một địa chỉ còn trống phù hợp. Một số loại ECS và ENI cũng hỗ trợ **secondary private IP** theo giới hạn của instance type.

Ví dụ:

```text
Region: Singapore (ap-southeast-1)
VPC:          10.20.0.0/16
vSwitch app:  10.20.1.0/24, Zone A
ECS app-1:    10.20.1.10     (private IPv4)
vSwitch data: 10.20.2.0/24, Zone B
ECS worker:   10.20.2.10     (private IPv4)
```

Hai ECS có thể dùng IP riêng để trao đổi trong cùng VPC khi route, security group, ACL và các điều kiện dịch vụ cho phép. Việc đặt chúng ở **hai Zone** không làm private IP tự biến thành public IP. Mạng nội bộ giúp ứng dụng giao tiếp mà không cần đưa trực tiếp server ra Internet.

**Lưu ý về subnet:** vSwitch có CIDR con nằm trong phạm vi CIDR VPC và gắn với **một Zone**. Alibaba Cloud dành riêng **địa chỉ đầu tiên và ba địa chỉ cuối** trong mỗi CIDR IPv4 của vSwitch. Với `10.20.1.0/24` có 256 địa chỉ lý thuyết, số có thể cấp cho tài nguyên là **252**. Vì vậy phải trừ địa chỉ hệ thống khi tính sức chứa, đặc biệt khi có ENI, container hoặc dịch vụ quản lý sử dụng thêm IP.

### 2.2. Địa chỉ IP công cộng (Public IPv4)

**Public IPv4** là địa chỉ dùng cho lưu lượng Internet, ví dụ người dùng truy cập website qua TCP/HTTPS hoặc server gọi API công khai. Trên Alibaba Cloud, một ECS trong VPC có thể nhận:

- **Static public IP**: Alibaba Cloud cấp IP công cộng gắn với ECS khi tạo máy hoặc khi bật băng thông công cộng theo tính năng hỗ trợ. IP này liên kết với **một instance cụ thể**, không phải tài nguyên IP độc lập để tự do gỡ và gắn sang ECS khác.
- **EIP**: một public IPv4 là **tài nguyên độc lập**. Bạn có thể cấp phát, quản lý, liên kết, gỡ liên kết và gán lại EIP cho tài nguyên cloud khác phù hợp, thường trong **cùng Region**.

“Static public IP” không có nghĩa **giữ được mãi mãi**: địa chỉ này có thể bị thu hồi khi instance được giải phóng, giảm băng thông về 0 hoặc gặp một số chế độ dừng cụ thể. Các luồng thay địa chỉ public IP cần theo hướng dẫn chính thức. EIP thuận tiện hơn khi cần giữ một địa chỉ công khai ổn định qua việc thay thế instance.

**Ví dụ địa chỉ:** `203.0.113.10` và `198.51.100.20` dưới đây thuộc dải dành cho **tài liệu minh họa**; chúng **không phải EIP thật và không được dùng để cấu hình dịch vụ production**.

### 2.3. Elastic IP Address (EIP)

**EIP** là public IPv4 được mua/cấp phát và quản lý độc lập, có thể **associate** với tài nguyên hỗ trợ như:

- ECS trong VPC.
- Elastic Network Interface (ENI).
- Internet NAT Gateway.
- Các loại Server Load Balancer được hỗ trợ (CLB, ALB, NLB) theo đúng luồng cấu hình của sản phẩm.
- High-availability Virtual IP (HaVip) trong những trường hợp phù hợp.

Mỗi EIP là một tài nguyên có **Allocation ID**, **địa chỉ public IPv4**, **Region**, **trạng thái liên kết**, **băng thông**, **cách tính phí** và **nguồn lực/tài nguyên đích**. Về nguyên tắc, EIP được liên kết với một đích tại một thời điểm; muốn sử dụng cho đích khác thì tháo liên kết và gán lại theo giới hạn sản phẩm.

Đặc tính “elastic” đề cập đến **khả năng quản lý và chuyển liên kết**, không có nghĩa dịch vụ tự động chuyển EIP sang ECS khỏe hơn khi một instance chết. Tự động failover còn cần giám sát, điều phối và xử lý các kết nối đang tồn tại.

## 3. IP riêng hoạt động thế nào trong VPC?

### 3.1. VPC, vSwitch, route table và ENI

| Thành phần | Vai trò đối với địa chỉ IP |
| --- | --- |
| **VPC** | Miền mạng riêng ở cấp Region; chứa các CIDR, route table và một hoặc nhiều vSwitch. |
| **vSwitch** | Subnet thuộc một Zone; cấp dải private IP cho ECS/ENI và tài nguyên phù hợp. |
| **ENI** | Giao diện mạng của ECS; mang primary/secondary private IPv4; một số cơ chế EIP liên kết thông qua ENI. |
| **Route table** | Quy định điểm đến của lưu lượng; các mạng con cùng VPC có tuyến nội bộ phù hợp, lưu lượng khác có thể cần route riêng. |
| **Security group** | Lọc lưu lượng vào/ra tài nguyên theo rule và trạng thái kết nối; không cấp public IP. |
| **Network ACL** | Thêm lớp lọc cấp vSwitch khi được sử dụng; cần kiểm tra cả chiều đi và về. |
| **Private DNS / endpoint** | Giúp tên miền phân giải tới địa chỉ trong mạng riêng theo cấu hình; bản ghi DNS không tự tạo quyền truy cập. |

~~~mermaid
flowchart TB
  subgraph VPC["VPC 10.20.0.0/16 — Region R1"]
    RT["vRouter / route table"]
    subgraph AZ1["Zone A — vSwitch 10.20.1.0/24"]
      WEB["ECS app — 10.20.1.10"]
    end
    subgraph AZ2["Zone B — vSwitch 10.20.2.0/24"]
      WORK["ECS worker — 10.20.2.10"]
    end
    WEB <--> RT
    WORK <--> RT
  end
  SG["Security group / ACL"] -.-> WEB
  SG -.-> WORK
~~~

Việc **cùng VPC** tạo điều kiện cho các vSwitch kết nối nội bộ qua mạng Alibaba Cloud, nhưng kết nối ứng dụng vẫn có thể bị từ chối bởi security group, ACL hoặc firewall trên hệ điều hành. Hai ECS **thuộc VPC khác nhau** không tự động nhìn thấy private IP của nhau; cần thiết kế kết nối như VPC Peering hoặc Cloud Enterprise Network (CEN) và xử lý CIDR không chồng lấn.

### 3.2. Lập kế hoạch CIDR trước khi triển khai

Giả sử hệ thống dự kiến mở rộng sang container và dùng nhiều Zone:

| Tầng | CIDR minh họa | Ghi chú |
| --- | --- | --- |
| VPC ứng dụng | `10.20.0.0/16` | Dư địa để tạo nhiều subnet |
| vSwitch ứng dụng A | `10.20.1.0/24` | ECS app ở Zone A |
| vSwitch ứng dụng B | `10.20.2.0/24` | ECS app ở Zone B |
| vSwitch dữ liệu A | `10.20.11.0/24` | Database/cache phụ thuộc cấu hình dịch vụ |
| vSwitch dữ liệu B | `10.20.12.0/24` | Phục vụ kịch bản multi-zone |
| VPC mạng dùng chung | `10.30.0.0/16` | Dải khác, chuẩn bị khi cần peering/CEN |

Các dải trên là **thiết kế mẫu**, phải xác thực với toàn bộ mạng công ty, mạng on-premises và dịch vụ kết nối trước khi tạo. Không chọn CIDR tùy tiện dựa trên việc “mạng của tôi hiện chưa dùng” vì có thể chồng lấn với mạng của đối tác, VPN hoặc VPC phát sinh sau này.

**IP private không có nghĩa chắc chắn an toàn:** nếu một instance đã bị xâm nhập hoặc kết nối từ mạng đáng tin cậy bị lạm dụng, private IP vẫn có thể bị truy cập trái phép. Vẫn cần RAM, phân đoạn mạng, SG/ACL, mã hóa và quản trị bản vá.

## 4. So sánh Static Public IP và EIP

| Tiêu chí | Private IPv4 trên ECS | Static public IPv4 của ECS | EIP |
| --- | --- | --- | --- |
| Phạm vi | Trong mạng riêng | Internet | Internet |
| Nguồn cấp | Từ CIDR vSwitch | Nền tảng ECS khi cấu hình băng thông công cộng | Cấp phát EIP thành tài nguyên độc lập |
| Gắn với | ENI thuộc ECS | Instance ECS | Một đích liên kết được hỗ trợ (ECS/ENI/NAT gateway/SLB…) |
| Tháo và chuyển sang ECS khác | Không như một public IP di động | Không thể tự do chuyển | Có thể tháo và gắn lại theo điều kiện |
| Khi giải phóng ECS | Địa chỉ private của instance được thu hồi | Địa chỉ static public gắn instance được thu hồi | EIP vẫn là tài nguyên riêng nếu chưa bị release |
| Hiển thị trong OS | Thường thấy trên giao diện mạng | Thường public IP được ánh xạ bằng NAT, không nhất thiết thấy trong OS | Khi gắn trực tiếp ECS theo NAT mode, OS thường **chỉ thấy private IP** |
| Chi phí | Theo tài nguyên mạng/instance liên quan; kiểm tra loại lưu lượng | Phí băng thông/lưu lượng công cộng của ECS | Phí băng thông/lưu lượng, có thể có phí giữ EIP và chi phí liên quan |
| Kịch bản | ECS ↔ RDS, ECS ↔ ECS, workload nội bộ | Một ECS đơn giản cần public Internet | IP công khai cần quản lý độc lập, thay thế backend hoặc NAT/SLB |

### 4.1. Ràng buộc cơ bản khi gắn EIP vào ECS

- ECS phải thuộc **VPC** và nằm **cùng Region** với EIP.
- Với cách **gắn trực tiếp EIP vào ECS**, một ECS thường chỉ hỗ trợ **một EIP**; ECS không được đồng thời có static public IP hoặc EIP khác. Nếu cần nhiều EIP trên một ECS, có các phương án **secondary ENI** với giới hạn và cách định tuyến riêng.
- ECS phải ở trạng thái cho phép gắn, ví dụ Running hoặc Stopped theo tài liệu sản phẩm.
- EIP gắn trực tiếp vào ECS ở **NAT mode**: địa chỉ public được ánh xạ tới private IP qua hạ tầng Alibaba Cloud, vì vậy chạy `ip addr` hoặc `ipconfig` bên trong máy có thể **không thấy EIP**.
- Việc gắn EIP không tự mở cổng ứng dụng. Security group, OS firewall, listener và route phải phù hợp.

### 4.2. EIP không thay thế địa chỉ private

Một ECS có private IP `10.20.1.10` và gắn EIP minh họa `203.0.113.10`:

```text
Bên trong ECS:
  eth0 -> 10.20.1.10            [private IPv4]

Tại lớp public gateway của Alibaba Cloud:
  203.0.113.10 <-> 10.20.1.10   [ánh xạ NAT của EIP]

Bên ngoài Internet:
  Truy cập 203.0.113.10 -> có thể tới ECS
  Nếu route/SG/OS/app cho phép và dịch vụ có lắng nghe.
```

Không cấu hình thêm `203.0.113.10` như IP của giao diện `eth0` trong NAT mode thông thường. Những chế độ EIP gắn ENI khác như cut-through có hành vi riêng và có điều kiện hỗ trợ theo Region; phải đọc hướng dẫn trước khi áp dụng.

## 5. Luồng gói tin: EIP trực tiếp, SNAT, DNAT và load balancer

### 5.1. Gắn EIP trực tiếp cho ECS

Đây là cách đơn giản khi một server cần công khai dịch vụ hoặc cần địa chỉ public cố định:

~~~mermaid
flowchart LR
  U["Người dùng Internet"] -->|"HTTPS tới EIP (ví dụ)"| EIP["EIP 203.0.113.10"]
  EIP -->|"Ánh xạ NAT"| ECS["ECS web 10.20.1.10"]
  ECS -->|"Phản hồi qua EIP"| U
  SG["SG + OS firewall + web listener"] -.-> ECS
~~~

Khi client kết nối `203.0.113.10:443`, tầng mạng ánh xạ lưu lượng tới ECS. **Security group** phải cho phép cổng TCP/443 từ tập nguồn cần thiết, OS firewall cho phép cổng và ứng dụng phải lắng nghe `0.0.0.0:443` hoặc địa chỉ private phù hợp. Nếu chỉ có SG cho phép nhưng ứng dụng không chạy, client vẫn không kết nối được.

Khi cần thay ECS, giữ EIP và **reassociate** sang instance mới phù hợp. Việc chuyển liên kết có thể làm gián đoạn kết nối hiện tại; nếu muốn đáp ứng SLA cao, nên xem xét cân bằng tải nhiều backend và quy trình failover chủ động.

### 5.2. Private ECS chỉ cần đi ra Internet: Internet NAT Gateway + SNAT

Ví dụ một worker không phục vụ người dùng Internet nhưng cần gọi API thanh toán hoặc tải bản cập nhật. Không nhất thiết gắn EIP trực tiếp vào worker. Có thể sử dụng **Internet NAT Gateway** trong VPC:

~~~mermaid
flowchart LR
  subgraph VPC["VPC"]
    A["ECS worker A 10.20.2.10"]
    B["ECS worker B 10.20.2.11"]
    RT["Route table"]
    NAT["Internet NAT Gateway + SNAT"]
    A --> RT
    B --> RT
    RT --> NAT
  end
  NAT -->|"Source IP chuyển thành EIP"| PUB["EIP 203.0.113.20"]
  PUB --> API["API công khai trên Internet"]
~~~

**SNAT (Source Network Address Translation)** thay **IP nguồn** private của gói tin bằng EIP (và thường thay source port), lưu lại trạng thái kết nối để chuyển phản hồi về đúng máy nguồn. Nhiều ECS có thể chia sẻ một hoặc nhiều EIP làm địa chỉ **egress**.

Ví dụ luồng:

1. ECS `10.20.2.10` gửi request đến máy Internet `198.51.100.20:443`.
2. VPC route phù hợp đưa lưu lượng đến Internet NAT Gateway.
3. SNAT chuyển IP nguồn thành EIP `203.0.113.20` và ghi ánh xạ kết nối.
4. Máy đích thấy request đến từ `203.0.113.20`, phản hồi vào EIP này.
5. NAT Gateway tra trạng thái để chuyển gói phản hồi tới `10.20.2.10`.

**SNAT không tự cho phép các kết nối Internet chủ động đi vào worker**; đây là tính chất hữu ích để giữ server ở mạng riêng. Nhưng vẫn cần SG outbound, OS route, DNS, kiểm soát proxy/endpoint và cấu hình NAT/route chính xác.

### 5.3. Cần công khai một cổng ở ECS private: DNAT

**DNAT (Destination Network Address Translation)** của Internet NAT Gateway chuyển **IP/cổng đích** từ EIP sang private IP/cổng của ECS. Ví dụ ánh xạ:

```text
Internet: 203.0.113.20:8443
           |
           v (Internet NAT Gateway / DNAT)
Private:  10.20.1.10:443
```

DNAT phù hợp khi cần mở một dịch vụ cụ thể từ Internet mà không gắn EIP trực tiếp vào ECS. Cấu hình **port mapping** chỉ chuyển những cổng đã chọn; dạng **IP mapping** có tác động rộng hơn và cần bảo vệ kỹ.

Một NAT Gateway có thể có cả SNAT và DNAT theo quy tắc dịch vụ, nhưng **route, phạm vi rule và giới hạn xung đột địa chỉ/cổng** phải được xác minh. ECS backend của DNAT và NAT Gateway có thể ở các Zone khác nhau **trong cùng Region/VPC** theo điều kiện sản phẩm.

### 5.4. Dịch vụ web production: cân nhắc ALB/NLB

Đối với ứng dụng web có nhiều instance hoặc nhiều Zone, phương án thường phù hợp hơn là **Internet-facing ALB/NLB** với EIP do sản phẩm tích hợp/quản lý theo cấu hình. Lưu lượng Internet đi vào load balancer; các ECS backend giữ **private IP**, chỉ nhận kết nối nội bộ từ lớp cân bằng tải theo rule bảo mật.

~~~mermaid
flowchart TB
  USERS["Người dùng Internet"] --> DNS["DNS tên miền"]
  DNS --> LB["ALB/NLB công cộng — EIP theo cấu hình dịch vụ"]
  subgraph VPC["VPC cùng Region"]
    LB --> A["ECS app A — private IP, Zone A"]
    LB --> B["ECS app B — private IP, Zone B"]
    A --> DB["RDS — endpoint riêng"]
    B --> DB
  end
  MON["Health checks"] -.-> LB
~~~

Load balancer hỗ trợ phân phối yêu cầu và health check nhưng **HA thực tế** còn phụ thuộc các thành phần backend, dữ liệu, các Zone và cách triển khai của ALB/NLB. Đừng gán một EIP duy nhất cho một ECS rồi cho rằng hệ thống đã chịu lỗi đa Zone.

### 5.5. Bảng chọn cơ chế Internet access

| Nhu cầu | Phương án thường phù hợp | Điểm cần kiểm tra |
| --- | --- | --- |
| Một ECS lab cần truy cập SSH/Web từ ngoài | Static public IP hoặc EIP trên ECS | Hạn chế IP nguồn, cổng, MFA/bastion, không mở `0.0.0.0/0` cho SSH nếu không cần |
| Một ECS chạy dịch vụ lâu dài, có thể phải đổi máy | EIP gắn ECS | Gắn cùng Region; lập quy trình chuyển EIP và cập nhật sức khỏe backend |
| Nhiều worker chỉ cần gọi API Internet | Internet NAT Gateway + EIP + SNAT | Route, phạm vi SNAT, giới hạn kết nối, chi phí NAT/EIP |
| Chỉ công khai một cổng của ECS private | NAT Gateway + EIP + DNAT | Port mapping, inbound SG và OS firewall |
| Website nhiều backend/multi-zone | Internet-facing ALB/NLB | EIP do dịch vụ quản lý, backend private IP, health check, TLS |
| ECS chỉ nói chuyện với OSS/RDS cùng Region | Ưu tiên private endpoint/đường nội bộ khi dịch vụ hỗ trợ | Không cần gắn public IP chỉ để kết nối dịch vụ cloud nội vùng |
| Kết nối riêng giữa hai VPC | Peering/CEN hoặc giải pháp private connectivity phù hợp | Tránh CIDR chồng lấn, cấu hình route và security group |

## 6. Quy trình thực hành cấp phát và gắn EIP cho ECS

**Tiền đề:** một tài khoản Alibaba Cloud có quyền tạo và quản lý EIP; một ECS **thuộc VPC**, không có static public IP hoặc EIP đang gắn; ngân sách thử nghiệm và security group phù hợp. Cần chọn **cùng Region** cho ECS và EIP.

### Bước 1 — Xác định địa chỉ hiện tại

Trong ECS Console, mở instance và ghi nhận:

- `RegionId`, `InstanceId`, VPC ID và vSwitch ID.
- Primary private IPv4, ví dụ `10.20.1.10`.
- Trường Public IP Address: xác nhận chưa có static public IP/EIP.
- Security group và hệ điều hành; dịch vụ cần kiểm tra đang lắng nghe cổng nào.

Không cần gỡ private IP khi muốn có EIP; EIP được ánh xạ tới giao diện mạng trong mô hình NAT thông thường.

### Bước 2 — Cấp phát EIP

Trong **Elastic IP Addresses Console**, chọn Region phù hợp và tạo EIP:

1. Chọn loại EIP và tuyến ISP có hỗ trợ tại Region.
2. Chọn phương thức thanh toán `PayAsYouGo` hoặc gói phù hợp; cấu hình băng thông và phương thức tính phí `PayByTraffic` hay `PayByBandwidth` theo nhu cầu thực tế.
3. Đặt tên/tag theo môi trường, ví dụ `lab-eip-web-a`, owner và ngày dự kiến thu hồi.
4. Xác minh EIP đã được cấp phát; ghi lại **Allocation ID** và public IP thực tế.

**Không dùng `203.0.113.10` của ví dụ như một địa chỉ để yêu cầu Alibaba Cloud cấp**. EIP thật được nền tảng cấp phát từ tập địa chỉ hiện có.

### Bước 3 — Liên kết EIP với ECS

1. Trên EIP Console, chọn EIP đã cấp và thao tác **Associate with Resource**.
2. Chọn resource type **ECS**, rồi chọn đúng instance ở **cùng Region**.
3. Xác nhận liên kết và theo dõi trạng thái. API `AssociateEipAddress` là **bất đồng bộ**: response có Request ID chưa có nghĩa quá trình đã hoàn tất.
4. Kiểm tra lại bằng Console hoặc `DescribeEipAddresses`. Khi trường `Status` trả `InUse`, EIP đã được liên kết theo API.

Nếu ECS có static public IP, không thể gắn EIP trực tiếp cùng lúc. Cần đánh giá quy trình chuyển đổi public IP thành EIP hoặc điều chỉnh public bandwidth đúng cách; chuyển đổi **static public IP sang EIP có thể là thao tác không đảo ngược**, do đó đọc điều kiện sản phẩm trước khi thực hiện.

### Bước 4 — Chỉ mở cổng thực sự cần thiết

Giả sử ECS phục vụ HTTPS trên TCP/443. Cần kiểm tra:

- **Security group inbound:** chỉ cho phép `TCP/443` từ đối tượng người dùng mong muốn; quản trị SSH `TCP/22` qua bastion hoặc từ danh sách IP tin cậy hạn chế.
- **OS firewall:** quy tắc trên Linux/Windows cho phép cổng cần phục vụ.
- **Web server:** tiến trình lắng nghe đúng địa chỉ và cổng, chứng chỉ TLS hợp lệ.
- **Routing/DNS:** record `A` trỏ tới public IP hiện dùng; kiểm tra route ra Internet và các cấu hình mạng phụ thuộc.
- **Hạn chế ứng dụng:** không để RDS, Redis, RabbitMQ hoặc cổng quản trị dữ liệu lộ trực tiếp ra public chỉ vì dễ thử nghiệm.

**EIP không tự cấu hình HTTPS hoặc tường lửa.** Thao tác gắn EIP chỉ giải quyết lớp địa chỉ/đường đi Internet, không bảo đảm ứng dụng an toàn.

### Bước 5 — Xác minh đường đi từ nhiều góc nhìn

Trên ECS Linux, có thể đọc IP cục bộ và trạng thái listener:

```bash
# Kiểm tra private IP trong hệ điều hành.
ip -4 addr show

# Kiểm tra cổng ứng dụng đang lắng nghe.
ss -lntp

# Kiểm tra route và default gateway.
ip -4 route
```

Thao tác kiểm tra **public IP egress** phải dùng một dịch vụ độc lập đáng tin cậy, ví dụ:

```bash
curl -4 --connect-timeout 5 https://ifconfig.me
```

Kết quả có thể là EIP gắn ECS, EIP của NAT Gateway hoặc một địa chỉ khác tùy **route, proxy và chính sách egress**. Không kết luận EIP inbound đã hoạt động chỉ dựa vào địa chỉ từ lệnh `curl`.

Từ một máy **bên ngoài VPC**, thử endpoint ứng dụng đúng cổng, ví dụ:

```bash
# Thay <EIP_THUC_TE> bằng public IP do Alibaba Cloud cấp.
curl -v --connect-timeout 5 https://<EIP_THUC_TE>/
```

Khi kiểm tra HTTPS bằng IP, tên chứng chỉ TLS có thể không khớp IP; nên thử bằng **tên miền có record DNS đúng** và chứng chỉ dành cho tên miền đó. Đừng tắt kiểm tra TLS trong kiểm thử production để che lỗi certificate.

### Bước 6 — Gỡ EIP khi kết thúc lab

Trước khi gỡ liên kết:

1. Kiểm tra ứng dụng, webhook, VPN, firewall allowlist hoặc DNS đang dựa vào EIP.
2. Chuyển DNS hoặc dừng dịch vụ cần công khai và đợi kết nối thay đổi theo thiết kế.
3. **Disassociate** EIP khỏi ECS; kiểm tra trạng thái đã tách.
4. Nếu không cần giữ địa chỉ public, **Release** EIP theo loại thanh toán. EIP **unassociated** vẫn có thể phát sinh **phí giữ địa chỉ**, nên gỡ liên kết **chưa đủ** để dừng mọi chi phí.
5. Kiểm tra hóa đơn, tài nguyên còn lại và record DNS `A` cũ để tránh trỏ tới IP đã được tái cấp cho người khác.

## 7. Mẫu Terraform: cấp EIP cho ECS đã tồn tại

Đoạn HCL sau tập trung vào việc **tạo EIP và liên kết** với một ECS VPC đã có. ECS đích được truyền qua variable nên Terraform không tạo hay xóa ECS trong ví dụ. Bạn cần đăng nhập bằng credential có quyền phù hợp và giữ bí mật trong cơ chế xác thực Terraform Provider được hỗ trợ.

```hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
      # Khóa version theo bản provider đã kiểm thử ở môi trường thực tế.
    }
  }
}

variable "region" {
  type    = string
  default = "ap-southeast-1"
}

variable "ecs_instance_id" {
  type        = string
  description = "ID ECS trong VPC, cung Region va chua co public IP"
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_eip_address" "web" {
  address_name         = "lab-web-eip"
  payment_type         = "PayAsYouGo"
  internet_charge_type = "PayByTraffic"
  bandwidth            = "5"
}

resource "alicloud_eip_association" "web_to_ecs" {
  allocation_id = alicloud_eip_address.web.id
  instance_id   = var.ecs_instance_id
  instance_type = "EcsInstance"
}

output "eip_allocation_id" {
  value = alicloud_eip_address.web.id
}
```

**Giải thích:**

- `alicloud_eip_address` tạo EIP độc lập, và `alicloud_eip_association` gắn EIP vào ECS.
- Cả EIP lẫn ECS phải cùng `region` do provider quản lý; ECS không được có static public IP/EIP khác khi gắn trực tiếp.
- `PayAsYouGo` và `PayByTraffic` là lựa chọn **minh họa có phát sinh phí**, không đại diện mức giá cố định. `bandwidth` là trần băng thông, cần kiểm tra giới hạn thực tế của Region, tài khoản và phiên bản provider.
- Mã trên không tạo security group rule, DNS hay web server. **Gắn EIP xong chưa đủ để nhận request HTTPS**.
- Kiểm tra tài liệu của **provider version đang dùng** để chắc chắn schema và giới hạn áp dụng còn phù hợp.

Quy trình chạy:

```bash
terraform init

# Truyền ECS ID thật của đúng Region, ví dụ qua biến CLI hoặc tfvars.
terraform plan -var='ecs_instance_id=i-xxxxxxxx'

# Chỉ apply sau khi xem plan, quyền và chi phí.
terraform apply -var='ecs_instance_id=i-xxxxxxxx'

# Khi kết thúc lab, xem tài nguyên nào sẽ bị hủy trước.
terraform plan -destroy -var='ecs_instance_id=i-xxxxxxxx'
terraform destroy -var='ecs_instance_id=i-xxxxxxxx'
```

Với cấu hình mẫu này, `destroy` sẽ tháo liên kết và yêu cầu giải phóng EIP do Terraform quản lý. **Không** đưa dữ liệu ECS, DNS hoặc các tài nguyên đang phục vụ production vào cùng một lần hủy thiếu kiểm soát. Nếu dùng EIP theo gói Subscription, quy tắc giải phóng khác; cần xem kỹ hóa đơn và trạng thái thực tế.

## 8. Vận hành an toàn, chi phí và khả năng mở rộng

### 8.1. Phân tách tầng công cộng và tầng riêng

Ví dụ hệ thống bán hàng dùng Alibaba Cloud:

```text
                    INTERNET
                        |
               Public ALB/NLB
                        |
                 VPC 10.20.0.0/16
                  /            \
         app-vSwitch A        app-vSwitch B
          ECS API A            ECS API B
             |                   |
             +-------RDS---------+     (private endpoint)
             |
        worker-vSwitch
         ECS worker (không public IP)
             |
         Route -> NAT Gateway -> EIP -> API bên ngoài
```

Nên để lớp **web entry** nhận lưu lượng công khai, lớp **ứng dụng/database** dùng private IP và worker có thể dùng SNAT. Đừng gắn EIP cho từng server chỉ vì chưa thiết kế đường đi mạng nội bộ. Đối với các dịch vụ Alibaba Cloud như OSS/RDS, cần tìm **private endpoint** hoặc cơ chế kết nối nội bộ khi có, để không vô tình đi vòng Internet.

### 8.2. Security group và nguyên tắc tối thiểu

| Tài nguyên | Lưu lượng nên cho phép | Điều nên tránh |
| --- | --- | --- |
| ECS web qua EIP | Inbound 443 từ nhóm client cần phục vụ; outbound theo nhu cầu | Mở SSH/RDP và cổng quản trị cho toàn Internet |
| ECS worker qua SNAT | Outbound tới domain/IP/port cần thiết, quản lý DNS/proxy | Cho rằng SNAT đã thay thế mọi chính sách outbound |
| ECS ứng dụng private | Nhận traffic từ ALB/NLB hoặc service mesh theo rule | Dùng public IP cho traffic giữa các lớp |
| Database private | Chỉ nhận từ security group/địa chỉ ứng dụng được phép | Gắn public IP để ứng dụng nội bộ truy cập dễ hơn |
| NAT Gateway | Chỉ tạo SNAT/DNAT rule đúng phạm vi | Tạo DNAT “all ports” khi chỉ cần HTTPS |

Nếu phải quản trị ECS từ ngoài, nên sử dụng **bastion host**, console hỗ trợ truy cập quản trị bảo mật hoặc một phương án VPN riêng. Bật nhật ký truy cập và cảnh báo cho thay đổi security group, gắn/gỡ EIP và tăng đột biến băng thông công cộng.

### 8.3. Chi phí EIP cần đánh giá trước khi cấp

EIP có nhiều mô hình thanh toán, thường gồm:

- **Pay-by-data-transfer** (`PayByTraffic`): trả theo lưu lượng outbound public Internet; phù hợp lưu lượng khó dự đoán và cần theo dõi định kỳ.
- **Pay-by-bandwidth** (`PayByBandwidth`): trả theo mức băng thông được đặt, phù hợp một số kịch bản lưu lượng đều đặn.
- **EIP configuration/public IP retention fee**: có thể phát sinh khi cấp EIP nhưng chưa gắn, hoặc ở những loại liên kết không đủ điều kiện miễn phí. Điều kiện miễn phí phụ thuộc loại resource và hạn mức theo chính sách hiện hành.
- **Chi phí bổ sung**: Internet NAT Gateway có phí instance/CU, ALB/NLB có phí dịch vụ, các lượt truyền dữ liệu và băng thông chung có thể được tính theo sản phẩm liên quan.

**Không dùng công thức “EIP không gắn thì miễn phí”.** Với pay-as-you-go, giữ một EIP không sử dụng vẫn có thể bị tính phí. Ngoài ra, hai tài nguyên cùng VPC trao đổi qua **public EIP** có thể bị tính là lưu lượng công cộng, trong khi truy cập bằng private IP/endpoint phù hợp có chi phí và đường đi khác.

Các điều kiện và đơn giá thay đổi theo **Region, thời điểm, cách tính phí, loại tài khoản, quota và chương trình giá**. Khi lập dự toán, dùng Pricing/Billing Console của Alibaba Cloud với cấu hình dự kiến; đừng cố định một mức giá USD/h trong thiết kế dài hạn.

### 8.4. Phạm vi và giới hạn kỹ thuật

- **EIP là tài nguyên ở cấp Region**. Không được chuyển một EIP từ Region này sang Region khác bằng cách sửa Region; khi cần DR liên Region phải lập kế hoạch IP/DNS và dịch vụ công khai ở Region dự phòng.
- **Một EIP không tự cung cấp HA**. Nếu liên kết với một ECS đã ngừng, traffic vẫn không có backend hoạt động. Dùng load balancer nhiều backend hoặc tự động hóa failover theo yêu cầu SLA.
- **Một ECS gắn trực tiếp một EIP** là quy tắc thông thường; muốn nhiều public IP cần cấu hình ENI/secondary private IP phù hợp, kiểm tra quota và policy routing.
- **SNAT có giới hạn port/connection**. Nhiều worker cùng kết nối đến một đích có thể cạn cổng nguồn hoặc băng thông; giám sát NAT Gateway và mở rộng EIP/cấu hình khi cần.
- **Đường truyền hai chiều**: việc server gọi Internet thành công không chứng minh client bên ngoài có thể chủ động kết nối vào server. Kiểm tra riêng inbound và outbound.

## 9. Bảng chẩn đoán sự cố IP và EIP

| Triệu chứng | Khả năng cần kiểm tra | Hướng xác minh |
| --- | --- | --- |
| ECS có private IP nhưng không truy cập Internet | Không có public egress, thiếu NAT/SNAT, thiếu route | Kiểm tra EIP/static public IP, NAT Gateway, SNAT rule, `0.0.0.0/0` route |
| EIP mới cấp nhưng không truy cập được ECS | EIP chưa associate hoàn tất hoặc sai ECS/Region | Kiểm tra Allocation ID, instance target, `Status: InUse` |
| Không thấy EIP khi chạy `ip addr` | EIP gắn ECS theo NAT mode | Đây là hành vi bình thường; kiểm tra Console/API và egress public IP |
| Không thể gắn EIP vào ECS | Khác Region, ECS có static public IP/EIP hoặc trạng thái không hỗ trợ | So sánh RegionId, public IP hiện hữu, trạng thái ECS |
| Chỉ truy cập được bằng private IP | SG inbound, OS firewall, listener, DNAT, DNS hoặc EIP chưa đúng | Thử từ ngoài VPC; xem app đang listen trên interface/port nào |
| DNS trỏ tên miền sai | Record `A` còn trỏ IP cũ hoặc TTL/cache | Kiểm tra DNS authoritative, record hiện hành và TTL |
| API ra Internet dùng IP khác EIP mong đợi | ECS đang đi qua NAT Gateway/proxy, có nhiều ENI và route | Kiểm tra route, proxy, source IP mapping và egress NAT |
| Internet NAT Gateway đã có EIP nhưng worker không ra Internet | Thiếu SNAT, route không trỏ qua NAT Gateway, SG outbound | Kiểm tra từng lớp: route → SNAT → EIP → security |
| DNAT vào ECS bị từ chối | Mapping sai cổng/IP private hoặc SG/OS firewall chưa mở | Kiểm tra EIP:port → privateIP:port, TCP listener và inbound rule |
| EIP ngừng hoạt động sau khi thay server | Chưa re-associate hoặc còn session cũ | Kiểm tra association; dự kiến gián đoạn phiên khi chuyển |
| Chi phí còn tăng dù đã tháo EIP | EIP vẫn tồn tại và có phí giữ địa chỉ | Kiểm tra EIP unassociated, bill và release khi không cần |
| RDS/OSS nội vùng truy cập chậm qua EIP | Ứng dụng đang dùng public endpoint thay vì private endpoint | Xem tài liệu endpoint, Region và đường đi thực tế |

**Quy trình điều tra gợi ý:** xác định **client → đích (IP:port) → giao thức → Region/VPC → route → NAT/EIP → SG/ACL → OS firewall → ứng dụng → log**. Nếu API trả lỗi quyền, thêm lớp **RAM/bucket policy**; nếu tên miền sai, thêm lớp **DNS**. Giữ rõ từng lớp giúp tránh việc mở toàn bộ security group để “thử lại”.

## 10. Bài tập tình huống: thiết kế public/private IP cho một ứng dụng

**Bối cảnh:** doanh nghiệp triển khai hệ thống học trực tuyến trên Alibaba Cloud. Hệ thống gồm:

- Hai ECS web ở Zone A và Zone B, phía trước cần cân bằng tải HTTPS công cộng.
- Một RDS MySQL chỉ phục vụ hai ECS và hệ thống nghiệp vụ nội bộ.
- Hai ECS worker cần gọi API thanh toán công khai nhưng **không nhận kết nối chủ động từ Internet**.
- Một ECS jump host dành cho nhóm vận hành, chỉ nhân sự được phê duyệt mới có quyền đăng nhập.
- Các tài nguyên nằm trong một VPC `10.20.0.0/16`; công ty dự kiến mở thêm VPC khác để phục vụ môi trường staging.

### 10.1. Yêu cầu thiết kế

1. Chia CIDR VPC thành tối thiểu bốn vSwitch theo Zone và vai trò; tính số IPv4 khả dụng của một vSwitch `/24` sau khi trừ IP hệ thống.
2. Chọn cơ chế cấp Internet access cho **web**, **worker**, **RDS** và **jump host**. Giải thích thành phần nào cần EIP trực tiếp, thành phần nào dùng ALB/NLB hoặc SNAT.
3. Vẽ luồng một request HTTPS từ Internet vào backend ECS web; vẽ riêng luồng ECS worker gọi API ngoài Internet.
4. Nêu các rule SG và cổng tối thiểu; trình bày cách ngăn Internet kết nối trực tiếp vào RDS và worker.
5. Một ECS web cần thay thế nhưng tên miền không được đổi IP. Bạn chọn EIP gắn ECS hay cân bằng tải? Nêu các điều kiện để failover và thời gian gián đoạn có thể xảy ra.
6. Đội vận hành phát hiện `curl` trên ECS trả về địa chỉ IP khác với EIP họ vừa mua. Chỉ ra ít nhất bốn nguyên nhân khả dĩ và chuỗi lệnh/console cần kiểm tra.
7. Khi kết thúc thử nghiệm, mô tả từng bước ngắt traffic, tháo EIP, giải phóng EIP và rà soát DNS/hóa đơn.
8. Nếu sau này cần peering VPC staging với VPC production, cần kiểm tra điều gì về **CIDR không chồng lấn**, route và security group?

### 10.2. Hướng dẫn đánh giá kết quả

Một đáp án tốt phải có:

| Tiêu chí | Dấu hiệu đáp ứng |
| --- | --- |
| Phạm vi IP | Private IPv4 nằm trong vSwitch, public IP/EIP dùng cho Internet; không gán EIP trực tiếp lên RDS nội bộ |
| Đường đi | Phân biệt được EIP gắn ECS, SNAT của Internet NAT Gateway và DNAT; không nhầm ingress với egress |
| Security | ECS worker và RDS không bị phơi mở cổng công cộng; SG/OS firewall xác định đúng chiều |
| HA | Web có nhiều ECS và load balancer/health check; biết chuyển EIP không tự đảm bảo HA |
| Tính toán | Một vSwitch `/24` có 252 địa chỉ IPv4 cấp được theo quy tắc hệ thống |
| Vận hành | Có kiểm tra Region, trạng thái EIP, route, DNS và chi phí trước/sau thử nghiệm |

### 10.3. Câu hỏi tự kiểm tra

1. Một ECS có private IP `10.20.1.10` nhưng không có EIP hoặc public NAT egress. Máy có tự ra Internet bằng IP này không?
2. EIP có bắt buộc hiển thị trong kết quả `ip addr` khi gắn vào ECS ở NAT mode không?
3. Khác nhau quan trọng nhất giữa static public IP của ECS và EIP là gì?
4. Vì sao muốn công khai HTTPS cho hai ECS ở hai Zone thì nên cân nhắc ALB/NLB thay vì một EIP đơn lẻ gắn vào một ECS?
5. NAT Gateway có EIP là đủ cho mọi ECS private ra Internet hay còn cần cấu hình gì?
6. Nếu đã disassociate EIP mà quên release, còn khả năng phát sinh loại phí nào?
7. Có thể liên kết EIP ở Region Singapore với ECS trong Region khác bằng cách chỉ thay `InstanceId` hay không?
8. ECS có EIP nhưng port 443 vẫn không truy cập được; ba lớp đầu tiên nên kiểm tra là gì?

**Định hướng đáp án:** (1) Không, cần cơ chế egress Internet; (2) không, NAT mode thường không hiện EIP trong OS; (3) EIP quản lý độc lập và có thể chuyển liên kết; (4) nhiều backend, health check và failover có kiểm soát; (5) cần route và SNAT rule thích hợp; (6) phí giữ địa chỉ EIP, tùy chính sách; (7) không, EIP và đích phải cùng Region; (8) association/route, SG/OS firewall và listener ứng dụng, đồng thời kiểm tra DNS nếu truy cập bằng tên miền.

## 11. Điểm cần ghi nhớ và nguồn tham khảo

**Private IP là địa chỉ hoạt động trong VPC; static public IP cấp cho ECS gắn với vòng đời instance; EIP là public IPv4 có vòng đời riêng, cho phép chuyển liên kết giữa những tài nguyên tương thích trong cùng Region.** EIP trực tiếp thích hợp khi công khai một endpoint; Internet NAT Gateway + SNAT thường thích hợp khi nhiều máy private chỉ cần ra Internet; ALB/NLB thích hợp hơn cho web production nhiều backend. Luôn kết hợp địa chỉ với route, security group, DNS, giám sát và kiểm soát chi phí.

### Tài liệu chính thức

- [Alibaba Cloud ECS — ECS instance IP addresses](https://www.alibabacloud.com/help/en/ecs/user-guide/ip-address/)
- [Alibaba Cloud VPC — VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch)
- [Alibaba Cloud ECS — VPC overview](https://www.alibabacloud.com/help/en/ecs/user-guide/vpc/)
- [Alibaba Cloud EIP — What is an Elastic IP Address?](https://www.alibabacloud.com/help/en/eip/product-overview/what-is-eip)
- [Alibaba Cloud ECS — Static public IP](https://www.alibabacloud.com/help/en/ecs/user-guide/public-ip-address)
- [Alibaba Cloud ECS — Convert static public IP to EIP](https://www.alibabacloud.com/help/en/ecs/user-guide/convert-the-public-ip-address-of-an-instance-in-a-vpc-to-an-eip)
- [Alibaba Cloud EIP — Associate an EIP with a resource](https://www.alibabacloud.com/help/en/eip/bind-an-eip-to-a-cloud-resource/)
- [Alibaba Cloud EIP — EIP billing](https://www.alibabacloud.com/help/en/eip/billing-overview)
- [Alibaba Cloud EIP — EIP features and limits](https://www.alibabacloud.com/help/en/eip/support/faq-on-features-benefits-and-limits)
- [Alibaba Cloud NAT Gateway — Internet access with SNAT/DNAT](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/use-internet-nat-gateway-for-public-network-access)
- [Alibaba Cloud EIP — AssociateEipAddress API](https://www.alibabacloud.com/help/en/eip/developer-reference/api-vpc-2016-04-28-associateeipaddress-eips)
- [Terraform Registry — alicloud_eip_address](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/eip_address)
- [Terraform Registry — alicloud_eip_association](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/eip_association)
