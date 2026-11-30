# Route table, next hop và luồng định tuyến trong Alibaba Cloud VPC

> **Chương:** Nền tảng mạng VPC  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Phạm vi:** Hiểu cách một ứng dụng Java/Spring Boot trên Alibaba Cloud gửi và nhận gói tin giữa các vSwitch, ECS, RDS, OSS, Internet và các mạng riêng khác. Từ đó thiết kế kết nối an toàn, có khả năng mở rộng, quan sát được và kiểm soát chi phí.

## 1. Vì sao lập trình viên Java cần hiểu định tuyến?

Khi ứng dụng Spring Boot đang chạy bình thường ở máy cá nhân nhưng bị `ConnectException` hoặc `SocketTimeoutException` sau khi triển khai lên Alibaba Cloud, nguyên nhân có thể nằm ở mạng. JDBC URL đúng và mật khẩu MySQL chính xác vẫn chưa bảo đảm gói tin tới được RDS; ngược lại, một route table đúng cũng không bảo đảm Security Group, Network ACL hoặc dịch vụ database cho phép truy cập.

**Route table** là tập quy tắc chỉ đường cho lưu lượng IP trong **Virtual Private Cloud (VPC)**. Mỗi route entry mô tả một tập địa chỉ đích (*destination CIDR*) và cách chuyển tiếp gói tin đến đích đó (*next hop*). Route table giúp trả lời những câu hỏi thiết thực:

- ECS `10.20.1.12` có thể truy cập RDS `10.20.10.20` trong cùng VPC bằng đường nội bộ hay không?
- Spring Boot chạy ở vSwitch riêng tư gửi HTTPS tới một API ngoài Internet qua đâu?
- Một dịch vụ trong VPC A truy cập IP riêng của VPC B cần route nào ở phía đi và phía về?
- Nếu kết nối thất bại, nên kiểm tra route, NAT, Security Group, DNS hay cấu hình Java?
- Route mặc định `0.0.0.0/0` tạo tác động gì tới bảo mật, tính sẵn sàng và chi phí egress?

Sau bài học, người học có thể đọc một route table, giải thích **CIDR và chọn tuyến**, phân biệt **local/system route** với **custom route**, lựa chọn next hop cho các loại kết nối, truy vết luồng hai chiều và thiết kế bài lab cho Spring Boot + RDS + Internet NAT Gateway.

Tính năng và giới hạn định tuyến trong Alibaba Cloud phụ thuộc loại route table, dịch vụ, Region và cấu hình. Các địa chỉ/tên tài nguyên trong bài chỉ dùng để minh họa; khi áp dụng thực tế, phải xác minh loại next hop, route priority và khả năng hỗ trợ trên tài liệu hiện hành của Alibaba Cloud.

## 2. VPC, vSwitch, route table và next hop liên hệ ra sao?

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **VPC** | Mạng riêng logic của tài khoản hoặc tổ chức trên Alibaba Cloud | `vpc-orders` có CIDR `10.20.0.0/16` |
| **vSwitch** | Phân đoạn IP trong VPC, thuộc một Zone | `vsw-app-a` với `10.20.1.0/24` |
| **Route table** | Tập route entry áp dụng cho traffic của vSwitch liên kết | `rt-app` |
| **Destination CIDR** | Dải IP đích mà route khớp | `10.60.0.0/16` hoặc `0.0.0.0/0` |
| **Next hop** | Đích chuyển tiếp kế tiếp theo loại route được hỗ trợ | NAT Gateway, VPC peering, Transit Router, VPN hoặc local |
| **System route** | Tuyến do nền tảng quản lý, phục vụ các chức năng mạng cần thiết | Tuyến nội bộ tương ứng CIDR VPC |
| **Custom route** | Tuyến do người vận hành tạo theo nhu cầu kết nối | `0.0.0.0/0 → NAT Gateway` |

Một vSwitch liên kết với **một route table tại một thời điểm**. Một route table có thể liên kết với **nhiều vSwitch**, nên sửa bảng đó có thể thay đổi đường đi của mọi workload thuộc các vSwitch liên quan.

Thông thường, VPC có route table mặc định, và vSwitch được liên kết với bảng phù hợp nếu chưa đổi sang custom route table. Alibaba Cloud quản lý một số system routes; bạn không tự sửa mọi tuyến hệ thống theo cách sửa custom route. Trước khi tạo route mới, hãy kiểm tra những route hệ thống đã tồn tại và xem vSwitch thực sự đang liên kết với bảng nào.

```mermaid
flowchart TB
    VPC["VPC 10.20.0.0/16"] --> A["vSwitch app A\n10.20.1.0/24"]
    VPC --> B["vSwitch app B\n10.20.2.0/24"]
    VPC --> C["vSwitch data\n10.20.10.0/24"]
    A --> RTA["RT-app"]
    B --> RTA
    C --> RTD["RT-data"]
    RTA --> NAT["NAT Gateway"]
    RTA --> WAN["VPN / Peering / CEN"]
    RTD --> LOCAL["Đường nội bộ cần thiết"]
```

Ở sơ đồ trên, hai vSwitch ứng dụng dùng chung `RT-app`; vSwitch dữ liệu dùng bảng riêng. Việc tách bảng giúp kiểm soát tuyến khác nhau, **không tự tạo tường lửa**. Vẫn phải kiểm tra Security Group, Network ACL, whitelist của RDS và quyền ứng dụng.

### 2.1. Route table VPC khác route table của hệ điều hành ECS

Khi chạy `ip route` trên Linux ECS, bạn xem bảng định tuyến **trong máy ảo**. Nó mô tả network interface, default gateway của máy và tuyến do hệ điều hành biết. Nhưng route entry của VPC được quản lý ở **mạng Alibaba Cloud**, không nhất thiết hiển thị trong `ip route` của ECS.

Vì vậy:

- `ip route get 10.20.10.20` giúp hiểu Linux muốn gửi traffic tới giao diện/gateway nào.
- Alibaba Cloud VPC Console/API/IaC cho biết **route table nào đang gắn với vSwitch** và next hop của VPC.
- Kiểm tra TCP và log dịch vụ giúp xác định luồng có thực sự đến đích và được ứng dụng chấp nhận hay không.

Không lấy ảnh chụp `ip route` trên ECS làm bằng chứng duy nhất rằng custom route table trong VPC đã chính xác.

## 3. Cấu trúc route entry và CIDR

Giả sử vSwitch `vsw-app-a` sử dụng bảng tuyến minh họa:

| Destination CIDR | Next hop | Vai trò |
| --- | --- | --- |
| `10.20.0.0/16` | Local/system route | Kết nối các địa chỉ thuộc mạng VPC |
| `10.60.0.0/16` | VPN/đường riêng phù hợp | Kết nối tới mạng on-premises |
| `172.16.0.0/16` | VPC peering hoặc CEN/Transit Router | Kết nối tới VPC khác |
| `0.0.0.0/0` | Internet NAT Gateway | Lưu lượng ra ngoài không khớp tuyến cụ thể hơn |

Đây là **bảng khái niệm**, không phải cấu hình mặc định bắt buộc cho mọi VPC. Alibaba Cloud có các loại route table và next hop khác nhau; bảng thực tế có thể có nhiều system routes hoặc route được phân phối tự động theo cấu hình.

**CIDR** gồm địa chỉ mạng và số bit prefix:

- `10.20.0.0/16` đại diện dải `10.20.0.0` đến `10.20.255.255`.
- `10.20.1.0/24` là mạng nhỏ hơn nằm trong `10.20.0.0/16`.
- `10.60.8.0/24` cụ thể hơn `10.60.0.0/16`.
- `0.0.0.0/0` khớp mọi địa chỉ **IPv4** và là default route thường gặp.

Khi kiểm tra route, so khớp **IP đích**, không phải URL hay tên domain. Với URL `https://api.example.com`, DNS phải phân giải ra IP trước; sau đó hệ thống mạng mới xác định route theo IP đó.

### 3.1. Longest prefix match

Theo nguyên tắc IP routing, khi nhiều tuyến hợp lệ cùng khớp một đích, tuyến có prefix dài hơn (cụ thể hơn) được chọn. Ví dụ một gói tin đi tới `10.60.8.7` có thể khớp:

```text
10.60.0.0/16     → kết nối VPN
0.0.0.0/0        → NAT Gateway
```

`10.60.0.0/16` cụ thể hơn `0.0.0.0/0`, nên về nguyên lý gói tin đi tới next hop của mạng riêng. Còn `203.0.113.10` (địa chỉ tài liệu minh họa) chỉ khớp `0.0.0.0/0` trong bảng ví dụ.

```mermaid
flowchart TD
  D["IP đích: 10.60.8.7"] --> M{"Route phù hợp"}
  M --> P1["0.0.0.0/0 → NAT"]
  M --> P2["10.60.0.0/16 → VPN"]
  P1 --> L["Chọn prefix cụ thể nhất"]
  P2 --> L
  L --> VPN["Next hop: VPN"]
```

**Giới hạn áp dụng:** trong sản phẩm cloud, việc route trùng destination, route chồng lấn, system route, route tự động quảng bá hoặc thứ tự ưu tiên có thể có ràng buộc riêng. Không suy rằng mọi route chồng lấn đều được tạo hoặc route do người dùng tạo sẽ ghi đè một system route. Phải xem luật route selection và trạng thái route của dịch vụ đang dùng.

### 3.2. Default route không đồng nghĩa với Internet connectivity

Đặt `0.0.0.0/0 → NAT Gateway` chỉ mô tả next hop cho các IP không khớp route cụ thể hơn. ECS có thể vẫn không kết nối Internet nếu:

- NAT Gateway thiếu EIP hoặc thiếu quy tắc **SNAT** cho địa chỉ nguồn.
- Route table không gắn với đúng vSwitch nguồn.
- Security Group hoặc Network ACL chặn luồng.
- Next hop không hoạt động hoặc dịch vụ từ chối kết nối.
- DNS phân giải sai hoặc application đang dùng proxy/endpoint khác.

Default route cũng không biến ECS private thành một máy chủ mà Internet có thể chủ động kết nối. Egress outbound và ingress inbound là hai bài toán khác nhau.

### 3.3. IPv4 và IPv6

`0.0.0.0/0` là default route **IPv4**. IPv6 dùng định dạng khác, chẳng hạn `::/0`; khả năng dùng IPv6 và các loại next hop phụ thuộc sản phẩm/Region. Không suy rằng cấu hình IPv4 kiểm soát tất cả lưu lượng IPv6.

## 4. Các loại next hop và trường hợp sử dụng

Next hop trong VPC có thể là một tài nguyên mạng được cloud quản lý, một kết nối, hoặc một đối tượng định tuyến phù hợp. Không nhất thiết là địa chỉ IP của một router truyền thống.

| Loại next hop hoặc kết nối | Khi nào cần | Điểm cần kiểm chứng |
| --- | --- | --- |
| **Local/system** | Gói trong cùng VPC | Tuyến nội bộ hiện hành, SG/NACL của hai đầu |
| **Internet NAT Gateway** | ECS private thực hiện HTTPS outbound | EIP, SNAT entry, route table association, phí |
| **VPC peering** | Hai VPC trao đổi traffic private | CIDR, route hai phía, security policy |
| **Cloud Enterprise Network (CEN) / Transit Router** | Kết nối nhiều VPC và hệ thống on-prem | Attachment, Transit Router route table, propagation/association |
| **VPN Gateway hoặc kết nối chuyên dụng** | VPC ↔ văn phòng/trung tâm dữ liệu | Tunnel/link, CIDR, route về, firewall |
| **Thiết bị chuyển tiếp trên ECS/ENI** nếu được hỗ trợ | Firewall ảo, network appliance chuyên dụng | IP forwarding, stateful NAT, HA và giới hạn sản phẩm |

Danh sách là ví dụ **kiến trúc định tuyến**. Không phải tất cả mục đều xuất hiện trong trường **Next Hop Type** của mọi loại route table Alibaba Cloud. Ví dụ, VPC route table và Transit Router route table là hai lớp cấu hình khác nhau. Khi tạo route, tra cứu loại next hop được tài liệu và Console hỗ trợ cho bảng đang chỉnh.

### 4.1. NAT Gateway: route, SNAT và EIP là ba phần khác nhau

Với ECS không có EIP riêng cần ra Internet, kiến trúc thông thường bao gồm:

1. Một **Internet NAT Gateway** gắn đúng VPC.
2. EIP công cộng phù hợp cho NAT.
3. **SNAT entry** áp dụng cho địa chỉ nguồn/vSwitch/ECS phù hợp.
4. Route từ vSwitch nguồn tới NAT Gateway, thường có đích `0.0.0.0/0`.
5. Quy tắc network security cho phép outbound traffic cần thiết và đường trả về.

```mermaid
flowchart LR
  A["ECS private\n10.20.1.12"] --> R["Route 0.0.0.0/0"]
  R --> N["NAT Gateway\nSNAT + EIP"]
  N --> I["External HTTPS API"]
  I --> N
  N --> A
```

NAT dịch địa chỉ, route chỉ đường. Nếu có route nhưng thiếu SNAT tương ứng, ứng dụng vẫn có thể timeout. Nếu có NAT/SNAT nhưng route table của vSwitch chỉ tới next hop khác, traffic cũng không đi đúng đường. Lưu lượng qua NAT/EIP có thể phát sinh phí theo quy tắc hiện hành.

### 4.2. VPC peering và kết nối qua Transit Router

Giả sử:

- VPC A: `10.20.0.0/16`, chứa `order-service`.
- VPC B: `172.16.0.0/16`, chứa một API báo cáo.
- Ứng dụng A gọi `172.16.2.8:8443` qua private network.

Cần xác nhận kết nối A–B đang hoạt động và route từ vSwitch A tới CIDR của B. **Chiều ngược lại** cần có route về mạng A, hoặc cơ chế phân phối tuyến phù hợp; cả hai phía phải cho phép giao tiếp. Với **CEN Transit Router**, kiểm tra cả route table ở VPC và route table/attachment/propagation của Transit Router. Không coi Transit Router chỉ là một IP gateway.

Nếu CIDR hai VPC chồng lấn, nhiều mô hình peering hoặc định tuyến riêng không thể định tuyến trực tiếp như mong muốn. Thiết kế kế hoạch địa chỉ từ đầu là việc quan trọng, đặc biệt khi môi trường dev, staging, production và on-prem phải kết nối lâu dài.

### 4.3. VPN và kết nối mạng on-premises

Ví dụ trung tâm dữ liệu có CIDR `10.60.0.0/16`. VPC ứng dụng có thể cần route tới gateway/attachment được cấu hình cho VPN hoặc kết nối chuyên dụng. Tuy nhiên, chỉ thêm một route ở Alibaba Cloud không tạo kết nối: phải có tunnel/link, cấu hình bảo mật, route phía mạng on-prem và đường trả về.

Trong môi trường dùng BGP hoặc quảng bá route tự động, phải xem bảng route **thực tế có hiệu lực**, không giả định tất cả tuyến đều được tạo thủ công. Mất VPN tunnel hoặc sự cố next hop có thể khiến route không còn usable dù CIDR vẫn đúng trong bản thiết kế.

## 5. Luồng định tuyến của một ứng dụng Java

Đặt `order-service` Spring Boot trên ECS `10.20.1.12`, trong VPC `10.20.0.0/16`. Ứng dụng phục vụ HTTPS qua ALB, dùng RDS MySQL private, lưu tệp lên OSS và gọi một API công cộng khi cần gửi thông báo.

```mermaid
flowchart TB
  User["Client Internet"] -->|HTTPS 443| ALB["ALB public"]
  subgraph VPC["VPC 10.20.0.0/16"]
    App["Spring Boot ECS\n10.20.1.12"]
    DB[("RDS private\n10.20.10.20")]
    RT["RT-app"]
    NAT["Internet NAT\nEIP + SNAT"]
    ALB -->|Backend TCP 8080| App
    App -->|MySQL 3306| DB
    App -. "Chọn route theo IP đích" .-> RT
    RT -->|0.0.0.0/0| NAT
  end
  NAT -->|HTTPS 443| PublicAPI["External API"]
  App -->|Endpoint phù hợp| OSS["OSS"]
```

Sơ đồ là mô hình logic, không phải cấu hình hạ tầng có thể triển khai nguyên trạng. ALB, ECS, RDS, OSS và NAT có thêm điều kiện về Region, endpoint, listener, backend server group, security rule và tài khoản. Đặc biệt, truy cập OSS có thể đi qua **endpoint nội bộ** phù hợp nếu được dịch vụ hỗ trợ; không mặc định traffic OSS phải đi qua NAT.

### 5.1. Luồng vào: Internet → ALB → ECS

1. Client gửi request HTTPS tới DNS/IP public của ALB.
2. ALB nhận traffic theo listener, chọn target còn khỏe mạnh.
3. ALB kết nối tới port backend của Spring Boot trong VPC.
4. Security Group/NACL cho phép ALB đi tới backend; ứng dụng xử lý request.
5. Response quay lại thông qua kết nối của ALB theo cơ chế dịch vụ.

**Phân biệt tầng:** route table chuyển gói IP theo đích, còn ALB chọn backend ở tầng cân bằng tải/proxy. Đường route đúng không tự tạo listener `443` hay target group port `8080`. Nếu ALB báo backend unhealthy, xem listener, health check path, Security Group, ECS process và kết nối nội bộ.

### 5.2. Luồng nội bộ: ECS → RDS

Ứng dụng ở `10.20.1.12` gọi RDS private `10.20.10.20`. Địa chỉ DB thuộc VPC `10.20.0.0/16` nên route nội bộ của VPC thường xử lý; không cần chuyển qua NAT Gateway để tới RDS cùng VPC.

Để truy cập thực sự thành công, cần kiểm tra:

- ECS và RDS có kết nối mạng nội bộ phù hợp, cùng VPC hoặc một kết nối riêng được hỗ trợ.
- Endpoint DNS của RDS phân giải đúng và cổng database có listener.
- Security Group/allowlist của RDS cho phép IP nguồn.
- Network ACL (nếu cấu hình) không chặn luồng và cổng phản hồi.
- Thông số JDBC, TLS, database name, username, password và pool hoạt động.

Cấu hình Spring Boot minh họa:

```properties
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
spring.datasource.hikari.connection-timeout=30000
spring.datasource.hikari.maximum-pool-size=10
management.endpoints.web.exposure.include=health,info
```

Đây là cấu hình qua biến môi trường, không chứa bí mật thật. Nếu TCP kết nối tới RDS nhưng JDBC trả lỗi xác thực SQL, route đã hoàn thành phần việc của nó; cần xử lý quyền database thay vì mở rộng route.

### 5.3. Luồng ra: ECS private → Internet

Giả sử Spring Boot gọi `https://api.example.com`; DNS trả về IP công cộng không thuộc các dải route riêng. VPC chọn default route tới Internet NAT Gateway khi có cấu hình phù hợp.

```mermaid
sequenceDiagram
  participant APP as Spring Boot ECS
  participant RT as VPC route table
  participant NAT as NAT Gateway
  participant API as API Internet
  APP->>RT: Gói tới IP đích công cộng:443
  Note over RT: Route 0.0.0.0/0
  RT->>NAT: Chuyển tới next hop
  NAT->>API: Dịch nguồn qua SNAT/EIP
  API-->>NAT: HTTPS response
  NAT-->>APP: Chuyển trả theo trạng thái NAT
```

Nếu `curl`/`WebClient` timeout, kiểm tra lần lượt DNS, route association, next hop, SNAT/EIP, Security Group/NACL, TLS và endpoint bên ngoài. Một timeout HTTP dài hơn không giải quyết được việc thiếu tuyến hay thiếu SNAT.

## 6. Đọc luồng theo destination IP

Xét bảng minh họa:

```text
Route table của vSwitch ứng dụng:
  10.20.0.0/16    -> Local/system
  10.60.0.0/16    -> VPN / kết nối private
  172.16.0.0/16   -> VPC peering / Transit Router
  0.0.0.0/0       -> NAT Gateway
```

| Destination | Route phù hợp nhất trong ví dụ | Kết luận |
| --- | --- | --- |
| `10.20.10.20:3306` | `10.20.0.0/16` | Đi trong VPC tới RDS |
| `10.60.8.7:443` | `10.60.0.0/16` | Đi qua kết nối mạng riêng |
| `172.16.2.8:8443` | `172.16.0.0/16` | Đi tới VPC khác |
| `203.0.113.10:443` | `0.0.0.0/0` | Về next hop NAT theo bảng mẫu |
| `10.80.1.2:443` | `0.0.0.0/0` nếu không có route cụ thể hơn | Địa chỉ private ngoài VPC **không tự có đường riêng** |

`203.0.113.0/24` là dải địa chỉ dành cho tài liệu; dùng để suy luận CIDR, không dùng làm endpoint kiểm tra Internet thật.

Điểm cuối đáng chú ý: `10.80.1.2` là địa chỉ private, nhưng nếu không có route tới mạng đó thì một default route vẫn có thể khớp. NAT Internet không tự tạo đường vào mạng private ở tổ chức khác. Cần kết nối riêng hoặc route thích hợp.

### 6.1. Route cụ thể hơn có thể thay đổi đường đi

Giả sử có route `10.60.8.0/24` qua một next hop riêng bên cạnh `10.60.0.0/16`. Nếu Alibaba Cloud cho phép cấu hình đó và cả hai tuyến đang hoạt động, lưu lượng tới `10.60.8.7` ưu tiên tuyến /24 về nguyên tắc IP routing. Nhưng quy tắc route conflict và ưu tiên giữa system/user/propagated routes có thể hạn chế tình huống này: đọc tài liệu route selection của sản phẩm trước khi thiết kế.

### 6.2. Đường đi có thể thay đổi khi association thay đổi

Nếu `vsw-app-a` trước đây gắn `RT-app`, rồi bị gắn sang `RT-data` không có default route NAT, ECS chạy trong đó có thể mất khả năng gọi HTTPS ra Internet, dù địa chỉ private của ECS không đổi. Do vậy, **route table association** là một thành phần cấu hình có tác động lớn cần theo dõi và review.

## 7. Đường về, bất đối xứng và trạng thái của thiết bị trung gian

Trong một kết nối TCP, gói tin cần đi từ nguồn đến đích và phần phản hồi cần quay về đúng nơi. Với kết nối VPC A và VPC B, chỉ cấu hình route A → B có thể chưa đủ.

```mermaid
flowchart LR
  A["VPC A\n10.20.0.0/16"] -->|"Route đến 172.16.0.0/16"| LINK["Peering / CEN"]
  LINK --> B["VPC B\n172.16.0.0/16"]
  B -->|"Route về 10.20.0.0/16"| LINK
  LINK --> A
```

Lần lượt kiểm tra:

1. **Forward path:** route từ vSwitch nguồn tới CIDR đích.
2. **Return path:** route từ mạng đích về mạng nguồn, có tính cả IP sau NAT nếu dùng.
3. **Filtering:** Security Group, NACL và firewall ở cả hai đầu.
4. **NAT state:** một middlebox dùng NAT/stateful firewall có nhìn thấy luồng phản hồi tương ứng không?
5. **Application:** server có lắng nghe đúng IP/port; TLS và authentication có hợp lệ?

**Asymmetric routing** nghĩa là đường đi và đường về qua những thành phần khác nhau. Điều này có thể gây lỗi ở stateful firewall hoặc NAT dù mỗi phía tưởng như có route. Khi dùng nhiều đường VPN, nhiều thiết bị trung gian hoặc mạng hybrid, cần kiểm tra điều này trong thiết kế.

### 7.1. Route tới next hop không khả dụng

Một bảng route có destination đúng nhưng next hop có thể đã bị xóa, ngắt kết nối, lỗi hoặc trạng thái không phù hợp. Triệu chứng là các luồng tới CIDR đó thất bại. Hãy kiểm tra **trạng thái của kết nối/route/attachment** thực tế chứ không chỉ nhìn hàng CIDR trong bảng kế hoạch.

## 8. Routing khác filtering, NAT, DNS và quyền cloud

| Thành phần | Trả lời câu hỏi | Không tự giải quyết |
| --- | --- | --- |
| **VPC route table** | Gói IP đi theo next hop nào? | Quyền truy cập API/dữ liệu |
| **Security Group** | Instance/ENI được nhận/gửi traffic nào? | Tạo route xuyên mạng |
| **Network ACL** | Lưu lượng tại ranh giới vSwitch có được phép? | Kết nối tới VPC khác |
| **NAT Gateway** | Gói được dịch địa chỉ thế nào? | Tự động tạo đủ SNAT/EIP/route |
| **ALB** | Request HTTP(S) được chuyển tới backend nào? | Sửa lỗi route hay backend |
| **DNS** | Hostname ánh xạ tới IP nào? | Làm cho IP đó truy cập được |
| **RDS allowlist + DB account** | Ai có thể kết nối và đăng nhập database? | Sửa đường route từ ECS |
| **RAM policy** | Danh tính nào được gọi API Alibaba Cloud? | Cấp quyền SQL của MySQL |
| **OSS bucket policy** | Ai được thao tác object/bucket? | Sửa endpoint, NAT hoặc DNS |

Security Group là cơ chế kiểm soát kết nối ở mức instance/ENI; trạng thái kết nối có thể ảnh hưởng xử lý traffic trả về. Network ACL thường áp dụng quy tắc stateless ở mức vSwitch nên phải xem chiều đi và chiều về theo thiết kế. Không mặc định chính sách ở một lớp sẽ làm cho lớp khác tự động hợp lệ.

### 8.1. “Public subnet” không phải khái niệm có thể sao chép máy móc

Các cloud khác có thể dùng Internet Gateway và public subnet theo cơ chế khác Alibaba Cloud. Trong Alibaba Cloud:

- ECS có kết nối public/EIP có thể ra hoặc được truy cập qua mạng công cộng theo cấu hình và chính sách của dịch vụ.
- ECS dùng IP riêng có thể egress qua Internet NAT Gateway với EIP và SNAT được khai báo.
- Ứng dụng nằm sau ALB có thể giữ IP private và chỉ nhận traffic từ backend routing của ALB.
- Một vSwitch có route `0.0.0.0/0` không mặc nhiên khiến ECS trong đó public-accessible từ Internet.

Thiết kế theo **tính năng thực tế của Alibaba Cloud**, thay vì đổi tên thành phần từ sơ đồ của nhà cung cấp khác.

### 8.2. OSS và managed services không nhất thiết nằm trong CIDR VPC

Ứng dụng có thể sử dụng OSS SDK qua endpoint công cộng hoặc endpoint nội bộ phù hợp với Region và sản phẩm. Không suy rằng địa chỉ của OSS luôn thuộc `10.20.0.0/16` hoặc mọi truy cập OSS bắt buộc ra NAT. Cần xác minh endpoint, DNS, kết nối VPC và chính sách tính phí được công bố.

## 9. Thiết kế route table cho các nhóm workload

Một hệ thống có backend, worker và database có nhu cầu network khác nhau:

| Nhóm tài nguyên | Luồng cần thiết | Phương án route gợi ý |
| --- | --- | --- |
| **API Spring Boot** | RDS private, OSS endpoint phù hợp, API Internet đã phê duyệt | System local + NAT egress khi cần + route private nếu có |
| **Worker xử lý nội bộ** | DB, queue và dịch vụ nội bộ | Ưu tiên route nội bộ; chỉ thêm Internet egress khi có yêu cầu rõ |
| **Data tier** | Kết nối từ ứng dụng, backup, monitoring theo dịch vụ | Không thêm default egress nếu không phục vụ use case |
| **Mạng hybrid** | API nội bộ tới on-prem/VPC khác | Route theo CIDR đích và đường về qua VPN/CEN |

**Các nguyên tắc thiết kế:**

- **Chia theo luồng thực tế:** vSwitch có cùng định tuyến có thể chia sẻ bảng; nhu cầu khác nên tách bảng để giới hạn phạm vi thay đổi.
- **Giữ CIDR không chồng lấn:** khi nhiều VPC/mạng on-prem dự kiến kết nối nhau, một kế hoạch địa chỉ nhất quán giúp tránh phải NAT chồng lấn phức tạp.
- **Bảo mật theo nhiều lớp:** thiếu Internet route giảm một số đường egress nhưng không thay cho SG/NACL, RAM và phân quyền Spring Security.
- **Tính khả dụng của next hop:** hai Zone ứng dụng vẫn có thể phụ thuộc cùng một next hop; phải đánh giá HA của NAT/router/firewall và các giới hạn theo Zone.
- **Kiểm soát chi phí:** NAT, EIP, data transfer, ALB, gateway, logging và kết nối giữa mạng/Region có thể tính phí riêng.
- **Giữ lịch sử thay đổi:** gắn owner, mục đích cho custom route, xem số vSwitch bị ảnh hưởng và kế hoạch rollback trước khi thay cấu hình.

Đặc biệt, đường egress mặc định không phải bộ lọc domain. Nếu muốn chỉ cho phép ứng dụng gọi một vài API bên ngoài, cần thêm kiểm soát phù hợp ở firewall/proxy/ACL/application chứ không dựa riêng vào `0.0.0.0/0`.

## 10. Lab: Spring Boot ở ECS private, RDS nội bộ và HTTPS outbound

### 10.1. Mục tiêu và thiết kế

Dùng tài khoản/Region lab với ngân sách hữu hạn. Mục tiêu là chứng minh ba đường đi riêng:

1. Client → ALB → ECS Spring Boot.
2. ECS Spring Boot → RDS private qua VPC.
3. ECS Spring Boot → API HTTPS công cộng qua NAT.

Bảng thiết kế địa chỉ:

```text
VPC:                10.20.0.0/16
vSwitch-app:        10.20.1.0/24
vSwitch-data:       10.20.10.0/24
ECS Spring Boot:    10.20.1.x (IP thực tế do nền tảng cấp)
RDS MySQL:          private endpoint thuộc mạng phù hợp

RT-app:
  local CIDR VPC    -> system local route
  0.0.0.0/0         -> NAT Gateway (khi cần Internet egress)

RT-data:
  local CIDR VPC    -> system local route
  không bổ sung route Internet mặc định nếu không có use case
```

Sơ đồ là gợi ý, không yêu cầu đúng địa chỉ này. Chọn CIDR không trùng môi trường đang có và chỉ tạo tài nguyên trong Region/dịch vụ đã kiểm tra tính phí.

### 10.2. Các bước thực hành

1. Tạo **VPC**, vSwitch ứng dụng và data với CIDR hợp lệ.
2. Quan sát **default route table** và các system route đã được nền tảng cung cấp.
3. Tạo **custom route table** cho ứng dụng; liên kết đúng vSwitch-app. Ghi lại table ID, vSwitch ID và CIDR.
4. Tạo ECS ở vSwitch-app và ứng dụng Spring Boot có `/actuator/health`. Chỉ cho phép traffic quản trị từ nguồn được phê duyệt; không mở SSH cho toàn Internet để tiện lab.
5. Tạo RDS MySQL có private endpoint phù hợp và giới hạn allowlist/SG chỉ cho traffic cần thiết từ ứng dụng.
6. Kiểm tra kết nối RDS, tạo một bảng dữ liệu giả để chứng minh JDBC hoạt động.
7. Khi thật sự cần test Internet egress, tạo Internet NAT Gateway, EIP và SNAT entry cho dải IP của app.
8. Thêm route mặc định tới NAT Gateway trên **RT-app**, kiểm tra vSwitch association.
9. Gọi HTTPS tới một endpoint kiểm thử đáng tin cậy; ghi kết quả, route và thời điểm.
10. Kiểm tra traffic backend qua ALB hoặc kênh truy cập nội bộ được kiểm soát.
11. Chụp lại topology, bảng tuyến, kết quả kiểm thử và dự toán chi phí, sau đó **xóa tài nguyên lab không còn dùng** theo thứ tự phụ thuộc.

Không mở public endpoint của RDS chỉ để debug; kiểm tra kết nối từ một ECS nằm trong mạng được phép.

### 10.3. Các lệnh Linux kiểm tra từ ECS

```bash
# IP/interface và route bên trong ECS
ip -br addr
ip route

# Đường theo quan điểm hệ điều hành tới một IP mẫu
ip route get 10.20.10.20

# Kiểm tra DNS và cổng RDS; thay DB_HOST bằng endpoint thật
getent hosts "$DB_HOST"
nc -vz "$DB_HOST" 3306

# Kiểm tra HTTPS ra Internet từ ECS
curl -v --connect-timeout 5 --max-time 15 https://example.com/

# Health check Spring Boot nội bộ
curl -fsS http://127.0.0.1:8080/actuator/health
```

Các công cụ như `nc` có thể cần cài thêm tùy image ECS. Đừng đưa access token/secret thật vào lệnh thử hoặc log. Nếu dùng `traceroute`/`mtr`, nhớ rằng thiết bị cloud có thể không phản hồi các gói chẩn đoán theo cách mạng vật lý truyền thống.

**Phân biệt bằng chứng:** `ip route`/`ip route get` chỉ mô tả host Linux. Để chứng minh custom route `0.0.0.0/0 → NAT`, phải kiểm tra route table gắn với vSwitch trên Alibaba Cloud và các thành phần SNAT/EIP thực sự.

### 10.4. Diễn tập lỗi trong lab

| Thay đổi hoặc giả lập lỗi | Dự kiến quan sát | Kết luận |
| --- | --- | --- |
| Tháo route mặc định ra NAT từ RT-app | Outbound tới Internet không còn đường phù hợp | Route quyết định đường chuyển gói |
| Giữ route nhưng vô hiệu SNAT entry của nguồn lab | Outbound không thành công | Route và SNAT là hai điều kiện riêng |
| Chặn kết nối TCP tới RDS từ nguồn ứng dụng | JDBC lỗi/timeout theo loại chặn | SG/allowlist khác route |
| Dùng DNS endpoint RDS sai | Phân giải sai IP/không phân giải | Route không thay DNS |
| Dùng mật khẩu database sai | TCP có thể kết nối nhưng SQL authentication lỗi | Tách tầng mạng và tầng database |
| Gắn vSwitch-app vào route table thiếu egress | Traffic đổi theo association | Route table association tác động toàn vSwitch |

Mỗi lần chỉ thay đổi **một yếu tố**, ghi lại trạng thái ban đầu, quan sát lỗi và khôi phục ngay trước khi thử tình huống kế. Không diễn tập bằng cách ngắt kết nối trong production.

## 11. Chẩn đoán lỗi theo luồng đi và về

Khi nhận lỗi từ Spring Boot, điều tra theo đúng thứ tự tầng mạng:

1. **Nguồn thật:** request phát từ ECS, container/pod hay Function Compute? IP nguồn và vSwitch/VPC là gì?
2. **Đích thật:** hostname nào, DNS trả IP nào, cổng/protocol nào?
3. **Route table nguồn:** có route cho destination IP không, prefix cụ thể nhất là gì?
4. **Next hop:** NAT/peering/Transit Router/VPN có đúng loại và trạng thái không?
5. **Đường về:** có return route, trạng thái NAT hoặc đường chiều về phù hợp không?
6. **Security filtering:** SG, NACL, RDS allowlist, firewall hai phía?
7. **Dịch vụ:** có listener/target healthy, DNS/TLS, database auth, RAM hay OSS bucket policy đúng không?
8. **Bằng chứng:** error code, request ID, thời gian, thay đổi cấu hình mới, metric và log của dịch vụ.

```mermaid
flowchart TD
  A["Java connection thất bại"] --> DNS{"DNS trả IP đúng?"}
  DNS -->|Không| F1["Sửa endpoint / resolver"]
  DNS -->|Có| RT{"VPC có route khớp?"}
  RT -->|Không| F2["Kiểm tra route table / association"]
  RT -->|Có| NH{"Next hop + đường về đúng?"}
  NH -->|Không| F3["Kiểm tra trạng thái gateway / SNAT / return route"]
  NH -->|Có| SEC{"SG / NACL / allowlist cho phép?"}
  SEC -->|Không| F4["Sửa rule đúng phạm vi"]
  SEC -->|Có| APP{"TLS / listener / auth đúng?"}
  APP -->|Không| F5["Điều tra ứng dụng / DB / API"]
  APP -->|Có| OK["Đối chiếu metric và thử lại"]
```

### 11.1. Ma trận lỗi phổ biến

| Triệu chứng | Nguyên nhân nên kiểm tra | Bằng chứng |
| --- | --- | --- |
| ECS gọi RDS cùng VPC timeout | SG/allowlist, endpoint, NACL, DB health | TCP test, RDS log, config DB |
| ECS private không gọi được Internet | Route 0/0, NAT/SNAT/EIP, egress rule | RT-vSwitch, SNAT entries, curl |
| VPC A không trả lời VPC B | Reverse route, firewall, transit config | Route hai phía, CEN attachment |
| Chỉ lỗi sau khi đổi vSwitch | Association khác, CIDR, SG mới | Route table trước/sau và vSwitch ID |
| Chỉ lỗi tại một Zone | Next hop, vSwitch hoặc cấu hình theo Zone | So sánh route, trạng thái target |
| OSS trả HTTP 403 AccessDenied | IAM/RAM, bucket policy, credential, object | Request ID, action và principal |
| Java báo `UnknownHostException` | DNS, hostname, resolver | `getent hosts` và tên endpoint |
| ALB trả 502 | Backend unhealthy, port hoặc ứng dụng lỗi | Health check/log ECS |
| Chi phí egress tăng | NAT/EIP/băng thông hoặc traffic thay đổi | Cost breakdown theo dịch vụ |

`HTTP 403` thường chứng tỏ đã có phản hồi ở tầng ứng dụng/API, còn `SocketTimeoutException` có thể do mạng, server không trả lời hoặc quá tải. Không suy ra nguyên nhân chỉ từ exception; phải đối chiếu IP đích, route và response path.

### 11.2. Quan sát và theo dõi thay đổi

Các nguồn dữ liệu có thể hữu ích tùy Region và dịch vụ:

- **VPC Flow Logs:** metadata luồng khi tính năng này được hỗ trợ và bật, không thay packet capture đầy đủ.
- **CloudMonitor:** metric cho ECS, NAT, ALB và các sản phẩm tích hợp theo khả năng được cung cấp.
- **Simple Log Service (SLS):** log ứng dụng Spring Boot và các dịch vụ hỗ trợ gửi log.
- **ActionTrail:** lịch sử các thao tác quản trị và thay đổi cấu hình cloud theo khả năng sản phẩm.

Ghi timestamp, resource ID, IP nguồn/đích, port, request ID/trace ID và cấu hình liên quan. Không ghi password, access key hoặc payload nhạy cảm vào báo cáo.

## 12. Vận hành và thay đổi route table an toàn

Một route table dùng chung có thể ảnh hưởng nhiều vSwitch và instance. Trước khi sửa route production, cần trả lời:

- Route table này hiện đang gắn với **những vSwitch nào**?
- Route entry muốn thay là **system route** hay **custom route**?
- Có luồng RDS, ALB health check, SSH quản trị an toàn, OSS hoặc kết nối on-prem phụ thuộc không?
- Route mới ảnh hưởng cả chiều đi lẫn chiều về ra sao?
- Next hop mới có tính sẵn sàng theo Zone và đáp ứng yêu cầu hiệu năng không?
- Phí NAT/EIP, inter-region transfer, VPN/CEN, flow logs có thay đổi không?
- Có cấu hình backup và phương án rollback rõ ràng không?

Nếu dùng Terraform hoặc công cụ **Infrastructure as Code**, lưu cấu hình route và association có version, review plan trước khi áp dụng, kiểm tra trên staging trước, rồi chạy smoke test kết nối. Schema tài nguyên Terraform có thể thay đổi theo phiên bản Alibaba Cloud provider; xem tài liệu provider hiện tại thay vì sao chép ví dụ cũ.

**Sau khi thay đổi**, kiểm tra từ đúng mạng nguồn: health Spring Boot, JDBC truy vấn RDS, kết nối tới các API phụ thuộc, luồng private tới VPC/on-prem và outbound qua NAT nếu có. Một lệnh đọc JSON route thành công không chứng minh dữ liệu thật đi đúng đường.

## 13. Bài tập tình huống và câu hỏi tự kiểm tra

### Tình huống A — RDS timeout dù route local hợp lệ

`order-service` ở ECS `10.20.1.12` không kết nối được RDS `10.20.10.20:3306`; route table có system local cho `10.20.0.0/16`. Có nên thêm `0.0.0.0/0` tới NAT để khắc phục không?

**Hướng giải:** không có lý do dùng NAT để sửa kết nối tới private IP cùng VPC. Kiểm tra private endpoint, SG/RDS allowlist/NACL, port/listener, trạng thái database và tài khoản SQL. Nếu TCP đã thành công nhưng auth SQL thất bại, xử lý ở tầng database.

### Tình huống B — Có default route nhưng egress thất bại

ECS private có `0.0.0.0/0 → NAT Gateway` nhưng không gọi được HTTPS bên ngoài.

**Hướng giải:** xem vSwitch association, EIP và SNAT rule áp dụng cho IP nguồn, SG/NACL, DNS, next hop status, yêu cầu phía đích và trả lời từ NAT. Route đúng là điều kiện cần, không phải điều kiện đủ.

### Tình huống C — Kết nối hai VPC chỉ một chiều

VPC A `10.20.0.0/16` có route tới VPC B `172.16.0.0/16`, nhưng B không có đường về A.

**Hướng giải:** traffic có thể đến được một phía, nhưng TCP không hoàn thành vì phản hồi thiếu route; kiểm tra return path và firewall ở cả hai VPC. Với CEN, xem thêm Transit Router route table, attachments và route propagation.

### Câu hỏi tự luyện

1. Một vSwitch liên kết với bao nhiêu route table tại một thời điểm?
2. Vì sao default route `0.0.0.0/0` không ghi đè route `10.20.0.0/16` trong ví dụ?
3. Route table khác với Security Group và NAT Gateway ở chức năng nào?
4. Khi nào cần tạo custom route table riêng thay vì dùng chung?
5. Vì sao một ECS có IP private không mặc nhiên truy cập được mọi IP private khác?
6. Điều gì xảy ra nếu có route tới VPC khác nhưng mạng đích không có return route?
7. Lệnh `ip route get` trên ECS có chứng minh custom route table của VPC đúng không?
8. Vì sao `HTTP 403` khi gọi OSS cần kiểm tra RAM/bucket policy thay vì chỉ route?
9. Khi thay route `0.0.0.0/0`, chi phí và phạm vi ảnh hưởng cần được đánh giá như thế nào?
10. Thiết kế đa Zone có bảo đảm HA nếu toàn bộ egress dùng chung một next hop không?

## 14. Đồ án tổng hợp và tiêu chí hoàn thành

**Đề bài:** Thiết kế một hệ thống `order-service` có hai bản sao Spring Boot trên hai vSwitch, RDS private, OSS và một đường outbound HTTPS được phê duyệt. Hệ thống dự kiến kết nối thêm một VPC hoặc mạng on-prem trong tương lai. Hãy xây dựng bảng tuyến, mô tả luồng và kế hoạch kiểm thử.

**Yêu cầu bàn giao:**

1. Sơ đồ VPC/vSwitch/route table/next hop cho từng nhóm workload và dải CIDR không chồng lấn.
2. Ma trận `source IP → destination IP:port → route table → route entry → next hop → return path`.
3. Bằng chứng kết nối Spring Boot tới RDS và HTTPS outbound; giải thích vì sao mỗi luồng chọn tuyến đó.
4. Bảng lỗi route/SNAT/SG/DNS với cách chứng minh và khôi phục trong lab.
5. Đánh giá Security Group/NACL, Internet egress, khả năng sẵn sàng của next hop và chi phí dự kiến.
6. Ghi lại chủ sở hữu route, quy trình review thay đổi và thao tác dọn dẹp tài nguyên lab.

**Đạt bài** khi người học xác định đúng route table của vSwitch nguồn, suy ra next hop từ destination CIDR, kiểm tra được cả chiều đi và chiều về, phân biệt routing với permission/filtering, chẩn đoán lỗi mạng ở tầng phù hợp và giải thích tác động vận hành.

## 15. Hướng đọc tài liệu chính thức

Khi cấu hình thật, nên đối chiếu các nhóm tài liệu Alibaba Cloud sau:

- **VPC — Route tables / Manage route entries:** bảng mặc định và tùy chỉnh, system route, liên kết vSwitch, trạng thái next hop và giới hạn.
- **VPC — Route priority / Route selection:** longest-prefix, route conflicts, route quảng bá tự động và luật riêng của loại kết nối.
- **Internet NAT Gateway — SNAT / EIP / Route:** cấu hình đường egress của ECS private.
- **VPC Peering / CEN Transit Router / VPN Gateway:** route hai chiều, attachment và cơ chế propagation.
- **Security Groups / Network ACLs / ALB:** kiểm soát nguồn/đích, cổng, health check và ranh giới với định tuyến.
- **RDS private connectivity / OSS endpoints:** chọn endpoint đúng theo VPC, Region, cách dùng SDK Java.
- **VPC Flow Logs / CloudMonitor / ActionTrail:** công cụ quan sát và kiểm tra thay đổi cấu hình.

Khi một request Java không tới được nơi cần tới, hãy đi theo câu hỏi cố định: **IP đích là gì → vSwitch nguồn gắn route table nào → entry nào khớp → next hop là gì → đường về có tồn tại → lớp nào còn có thể chặn?** Cách truy vết này giúp tìm nguyên nhân chính xác trước khi sửa route, tăng timeout hoặc mở thêm quyền.
