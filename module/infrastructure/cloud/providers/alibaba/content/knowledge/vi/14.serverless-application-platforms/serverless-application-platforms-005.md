# Kết nối function với VPC và dịch vụ dữ liệu riêng

## 1. Bài toán: function xử lý sự kiện cần truy cập dữ liệu nội bộ

Một cửa hàng trực tuyến dùng **Alibaba Cloud Function Compute (FC 3.0)** để xử lý sự kiện sau khi khách hàng tải ảnh sản phẩm lên **Object Storage Service (OSS)**. Function phải đọc metadata đơn hàng từ **ApsaraDB RDS**, kiểm tra cache/session trong **Tair (Redis-compatible)**, lưu kết quả vào OSS và đôi khi gọi API đối tác. RDS và Tair chỉ cấp **private endpoint** trong **Virtual Private Cloud (VPC)**; không thể đơn giản lấy một địa chỉ IP public rồi mong function truy cập được.

Để làm đúng, cần phân biệt bốn câu hỏi:

1. Function được **kích hoạt/invoke** bằng cách nào: HTTP, SDK, OSS/MNS/EventBridge hay lịch?
2. Runtime của function có được **gửi kết nối đi vào VPC** chứa RDS/Tair/NAS hay không?
3. Dịch vụ đích có **cho phép nguồn IP, port, người dùng và credential** của function hay không?
4. Khi concurrency tăng, **vSwitch IP, ENI, số DB connections, Redis clients, NAT và chi phí** có chịu được không?

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng ứng dụng trên Alibaba Cloud từ RAM, VPC, ECS, OSS và database đến container, serverless và tích hợp sự kiện; đồng thời thực hành an toàn, mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Serverless và nền tảng ứng dụng**, lấy **Function Compute 3.0** làm ví dụ tiêu biểu cho mô hình function-as-a-service.

### Mục tiêu sau bài học

- Giải thích **Function Compute network egress**, **VPC access**, **Internet access** và **VPC-only invocation (ingress)** là những điều khiển khác nhau.
- Chọn đúng **Region, VPC, vSwitch, Availability Zone (AZ), security group và RAM role**.
- Kết nối function đến **RDS MySQL/PostgreSQL**, **Tair/Redis**, dịch vụ HTTP private, **NAS** và **OSS** qua đường mạng phù hợp.
- Thiết kế whitelist, TLS, secrets, database authentication và least privilege.
- So sánh Internet egress bằng **default network interface** với **Internet NAT Gateway + EIP tĩnh**.
- Tính công suất và địa chỉ mạng khi function tăng số instance/concurrency; bảo vệ RDS bằng connection pooling và quota.
- Thử kết nối bằng Python probe, đọc lỗi 400/403/429/timeout/DNS, giám sát cold start và chi phí.
- Lập runbook nghiệm thu, rollback và bài thực hành **không cần mở database ra Internet**.

**Phạm vi và giả định:** ví dụ dùng account/sandbox được phép, một Region hỗ trợ FC/VPC/RDS. Tên resource ID, địa chỉ IP, giá, số lượng và policy đều là **minh họa**, không phải cấu hình hoặc báo giá áp dụng trực tiếp vào production.

## 2. Phân biệt function, VPC, vSwitch, ENI và dịch vụ private

| Thành phần | Vai trò | Điều thường bị hiểu nhầm |
| --- | --- | --- |
| **Function Compute** | Chạy handler theo sự kiện/request, tự tạo/tái dùng execution environment | Function không mặc định là một ECS nằm trong VPC của bạn |
| **VPC** | Mạng riêng logic trong một Region | Có VPC không có nghĩa mọi dịch vụ được phép truy cập |
| **vSwitch** | Subnet trong một AZ thuộc VPC, cấp địa chỉ private | vSwitch không thể đặt tùy ý ở AZ mà FC không hỗ trợ |
| **ENI** | Giao diện mạng cho FC kết nối private vào VPC theo cơ chế FC | Không nên dựa vào một IP ENI không thay đổi qua mỗi lần invoke |
| **Security group (SG)** | Quy tắc kết nối mạng trên ENI/tài nguyên hỗ trợ | SG không thay tài khoản/password của database |
| **RDS private endpoint** | Tên miền/địa chỉ nội bộ và port tới database | Endpoint private không thể truy cập chỉ bằng kết nối Internet public |
| **Tair/Redis private endpoint** | Kết nối cache/kv qua VPC | Cần whitelist, ACL/password/TLS riêng tùy edition |
| **NAS mount target** | Endpoint NFS file system trong VPC | NAS không phải ổ đĩa local bền vững tự có trong function |
| **Function role** | Credential STS cho **code** gọi các Alibaba Cloud APIs | RAM role không tự cấp quyền `SELECT` trong RDS |
| **FC service-linked role** | Quyền **nền tảng FC** quản lý tài nguyên tích hợp như ENI | Không nên cấp quyền FullAccess cho người dùng ứng dụng thay thế vai trò dịch vụ |

Một function có thể được invoke từ Internet nhưng **chỉ gửi traffic tới RDS qua private VPC**; ngược lại, một function bị giới hạn chỉ được invoke từ VPC **vẫn có thể** được cấu hình egress Internet. Hai đường đi có thể tồn tại độc lập và phải được bảo vệ riêng.

## 3. Kiến trúc tham chiếu: event-driven function → dữ liệu riêng

~~~mermaid
flowchart TB
    CLIENT["Client / API / EventBridge / OSS trigger"] --> FC["Function Compute 3.0 handler"]
    FC --> NET{"Network egress configuration"}
    NET -->|VPC enabled| ENI["FC-managed ENI + Function SG"]
    ENI --> VSW["vSwitch-A / vSwitch-B trong VPC"]
    subgraph VPC["VPC 10.60.0.0/16 - một Region"]
      VSW --> RDS["RDS private endpoint :3306"]
      VSW --> REDIS["Tair / Redis private endpoint :6379"]
      VSW --> ECS["Internal HTTP API trên ECS/ALB"]
      VSW --> NAS["NAS mount target :2049"]
      VSW --> NAT["Internet NAT Gateway + EIP nếu cần"]
    end
    NET -->|Default NIC Internet enabled| WEB["Public HTTP APIs"]
    NAT --> WEB
    FC -. "Role / STS credentials" .-> API["OSS/KMS/SLS APIs theo endpoint và quyền"]
~~~

Sơ đồ là **luồng logic**, không phải mô tả vị trí vật lý cố định của toàn bộ runtime. FC quản lý hạ tầng thực thi; khi bật VPC access, dịch vụ tạo và quản lý kết nối ENI tới mạng đã cấu hình. Một số lời gọi **OSS, SLS hoặc KMS bằng SDK** có thể thực hiện qua endpoint của dịch vụ mà **không cần** VPC riêng nếu mạng/role cho phép; không ép mọi dịch vụ vào một đường NAT.

### 3.1. Đường đi truy cập không giống đường kích hoạt

~~~mermaid
sequenceDiagram
    participant T as OSS / EventBridge trigger
    participant FC as Function Compute
    participant V as ENI - VPC
    participant D as RDS private
    T->>FC: Invoke event
    FC->>V: DNS resolve + TCP/TLS tới private RDS
    V->>D: Connect private endpoint :3306
    D-->>V: Kết quả xác thực/truy vấn
    V-->>FC: Response
    FC-->>T: Function result theo kiểu invoke
~~~

Một **trigger** có thể invoke function thông qua cơ chế tích hợp của FC và **không bị chặn chỉ vì bật giới hạn HTTP invocation theo VPC**. Nhưng sau khi được invoke, **code** vẫn chịu các quy tắc egress VPC/SG và quyền database.

## 4. Bốn chế độ kết nối egress của Function Compute

Trong Function Compute Console, hai lựa chọn chính là:

- **Allow VPC Access / Access to VPC**: runtime có được truy cập mạng VPC do người dùng chọn không?
- **Allow function to access public network / Allow Default NIC to Access Internet**: runtime có được truy cập public Internet qua network interface mặc định của FC hay không?

| VPC access | Default NIC Internet access | Kết quả điển hình | Ứng dụng |
| --- | --- | --- | --- |
| **Tắt** | **Bật** | Dùng public network và dịch vụ nội bộ FC theo khả năng sản phẩm; **không** truy cập private resources trong VPC của bạn | Function gọi public API/OSS khi không cần RDS private |
| **Bật** | **Tắt** | Private VPC path; nếu VPC có NAT/route phù hợp vẫn có thể ra Internet **qua NAT Gateway** | Xử lý dữ liệu private, egress kiểm soát bằng EIP |
| **Bật** | **Bật** | VPC path tới private resources và public Internet qua mạng mặc định FC (non-GPU điển hình) | Function cần cả RDS private và public API, không yêu cầu static egress IP |
| **Tắt** | **Tắt** | Không gửi traffic qua VPC của khách hàng hoặc Internet mặc định; còn network nội bộ FC theo giới hạn sản phẩm | Function chỉ thực thi tính toán/tích hợp nội bộ không cần kết nối ngoài |

**Quan trọng:** cấu hình Internet access = **No** **không có nghĩa function tuyệt đối không thể ra Internet** nếu VPC đã có route/SNAT qua NAT. Ngược lại, Internet access = **Yes** không đồng nghĩa public IP được dùng là **cố định**. Tài liệu Alibaba Cloud nêu cần NAT Gateway/EIP cho **static public egress**.

### 4.1. GPU function có ngoại lệ datapath

Tài liệu *Configure network* mô tả với **GPU function**, khi bật cả VPC và public access, một số vùng địa chỉ (ví dụ `100.0.0.0/8`) có đường đi khác so với CPU function; khả năng dùng PrivateZone cũng bị giới hạn. Không lấy hành vi non-GPU áp dụng nguyên xi cho GPU inference workload. Hãy xác minh edition, Region, ACR Enterprise network requirement và DNS trước triển khai.

### 4.2. Có nên bật VPC cho mọi function?

**Không.** FC docs nêu VPC access có thể làm tăng **cold start latency**. Nếu function chỉ cần gọi OSS/SLS qua **SDK với RAM role** và endpoint được phép, VPC có thể không cần thiết. Chỉ bật VPC khi có nhu cầu thực: RDS/Tair private, ECS internal API, NAS mount target, PrivateZone hoặc yêu cầu egress/NAT theo chính sách.

## 5. Ingress: giới hạn nơi được phép invoke function là tính năng khác

Trong network settings còn có **Allow Only Specified VPCs to Invoke the Function**. Cơ chế này giới hạn **nguồn invoke** qua **private HTTP(S) endpoints** của Function Compute vào những VPC được chỉ định.

| Thuộc tính | **Allow VPC Access** | **Only Specified VPCs Can Invoke** |
| --- | --- | --- |
| Hướng lưu lượng | **Function → VPC** (egress) | **Caller/VPC → function** (ingress) |
| Mục đích | Đến RDS/Tair/NAS/ECS private | Chỉ chấp nhận invocation từ VPC đã bind |
| Điều kiện | Chọn VPC/vSwitch/SG, quyền ENI | Chọn các VPC được phép invoke qua private HTTP(S) |
| Tác động trigger | Ảnh hưởng code khi kết nối ra VPC | **Không** chặn invocation từ triggers theo tài liệu |
| Sai lầm phổ biến | Bật mà không mở whitelist/SG DB | Tưởng bật VPC egress đã tự làm HTTP endpoint private |

Khi bật VPC-bound invocation, yêu cầu từ nguồn public hoặc VPC không được phép có thể trả `403 AccessDenied` với thông báo **`Resource access is bound by VPC`**. Tài liệu năm 2026 cho biết có giới hạn số VPC bind và tính năng áp dụng đến tất cả function versions/aliases; kiểm tra giới hạn thực tế trước khi thiết kế multi-VPC.

**Đừng dựa vào network binding thay xác thực API**. Với endpoint private vẫn cần RAM/API authorization hoặc authentication nghiệp vụ, TLS, rate limit và kiểm toán caller. Trigger EventBridge/OSS vẫn phải được quản lý quyền và đầu vào độc lập.

## 6. Lập kế hoạch VPC, vSwitch, AZ và security group

Một kiến trúc production hợp lý sử dụng **Custom Configuration** để chọn đúng VPC chứa dữ liệu, thay vì để console auto-create một VPC không liên quan đến RDS. Tính năng **Automatic Configuration** hữu ích cho lab, nhưng tạo/tái sử dụng tài nguyên theo quy tắc FC và có thể không trùng VPC doanh nghiệp mong muốn.

### 6.1. Ví dụ IPAM cho hai AZ

| Tài nguyên | Ví dụ | Giải thích |
| --- | --- | --- |
| Region | Một Region hỗ trợ FC 3.0 + RDS/Tair | Function và DB private ưu tiên **cùng Region** |
| VPC | `10.60.0.0/16` | Không chồng lấn VPN/CEN/IDC cần kết nối |
| FC vSwitch-A | `10.60.10.0/24`, AZ-A | Cấp private IP cho ENI theo thiết kế FC |
| FC vSwitch-B | `10.60.11.0/24`, AZ-B | Dự phòng AZ và cạn IP |
| RDS vSwitch | `10.60.20.0/24` | Database private network trong VPC |
| Redis vSwitch | `10.60.30.0/24` | Tair/Redis private, có policy riêng |
| FC security group | `sg-fc-app` | Quyền egress cần thiết và ICMP theo tài liệu |
| RDS allowlist | `10.60.10.0/24,10.60.11.0/24` | Chỉ các FC subnets có thật cần DB access |
| Redis allowlist | Cùng FC vSwitch CIDRs nếu đúng workload | Thu hẹp theo nguồn, không mở toàn Internet |

Đây là **địa chỉ minh họa**; không phải quy định mọi triển khai đều cần vSwitch riêng cho FC, RDS và Redis. vSwitch-A/B có thể ở các AZ mà Function Compute hỗ trợ; cấu hình nhiều vSwitch trong một VPC cho khả năng mở rộng/phục hồi khi AZ lỗi hoặc subnet hết IP. Tài liệu FC cập nhật 15/10/2026 khuyến nghị **ít nhất hai vSwitch**, với giới hạn tối đa được console chỉ ra cho mỗi function/network config.

### 6.2. Chọn AZ đúng sản phẩm

- **FC chỉ hỗ trợ những AZ nhất định tại từng Region**. Một vSwitch hợp lệ trong VPC nhưng nằm ở AZ không hỗ trợ FC vẫn có thể gây lỗi `InvalidArgument`.
- **Không bắt buộc RDS và function nằm cùng AZ** nếu private routing cùng VPC/Region hoạt động, nhưng cần cân nhắc độ trễ, traffic cross-zone và chính sách HA.
- **Hai vSwitch không tự làm database HA**: RDS/Tair cũng phải có kiến trúc HA/backup đúng edition.
- IP trống phải đủ tại **từng FC vSwitch**, chứ không chỉ tổng địa chỉ VPC còn nhiều.
- Giữ bảng subnet và dữ liệu được phép truy cập qua VPC để tránh dùng security group `0.0.0.0/0` như cách “chữa” connectivity timeout.

### 6.3. Ma trận traffic tối thiểu

| Từ | Đến | Port/protocol | Kiểm soát |
| --- | --- | --- | --- |
| FC ENI/vSwitch CIDRs | RDS MySQL private | TCP 3306 | FC SG egress + RDS IP whitelist/DB auth/TLS |
| FC ENI/vSwitch CIDRs | RDS PostgreSQL private | TCP 5432 | FC SG egress + RDS whitelist/role/TLS |
| FC ENI/vSwitch CIDRs | Tair/Redis private | TCP 6379 hoặc TLS port theo instance | FC SG egress + Redis whitelist/ACL/TLS |
| FC ENI | ECS internal API/ALB | TCP 443 hoặc app port | Function SG egress + backend SG inbound |
| FC ENI | NAS mount target | NFS port theo dịch vụ | SG + NAS permission group/mount target |
| FC ENI | Network reachability test | **ICMP** | Tài liệu FC yêu cầu SG outbound **cho phép ICMP** để kiểm tra kết nối VPC |
| FC subnet | NAT/Internet khi cần | Route/SNAT + TCP 443 | NAT Gateway, EIP, SG egress, domain policy ứng dụng |

**Lưu ý về SG:** SG của function gắn với ENI truy cập VPC; các quy tắc outbound có thể thu hẹp theo nhu cầu. Đặc biệt, tài liệu FC yêu cầu **cho phép outbound ICMP** để dịch vụ kiểm tra network connectivity. Không sao chép policy “deny all egress” nếu chưa giữ traffic cần thiết cho FC hoạt động.

## 7. Phân quyền: FC service-linked role, function role và DB credential

**Networking authorization** và **application authorization** không phải một quyền.

| Principal / lớp | Được phép làm gì? | Không nên làm |
| --- | --- | --- |
| Người tạo/cập nhật function | Cấu hình FC, lựa chọn VPC/vSwitch/SG theo quyền được cấp | Không cần `AdministratorAccess` toàn tài khoản |
| **`AliyunServiceRoleForFC`** | FC quản lý tích hợp VPC/ENI, image pull và dịch vụ theo policy hệ thống | Không dùng thay tài khoản SQL/Redis |
| **Function execution role** | Code dùng temporary STS credentials để gọi OSS, KMS/Secret Manager, SLS, EventBridge... | Không cấp global FullAccess hoặc dùng root AccessKey |
| RDS database user | `SELECT/INSERT` trên schema/tables cần thiết | Không dùng `root` SQL cho read-only probes |
| Redis credential/ACL | Thực hiện command được phép và kết nối private | Không bỏ password/TLS chỉ vì mạng VPC private |
| NAS permission group | Cho phép mount/read-write theo nguồn VPC và UID/GID | Không mặc định cho mọi IP/UID ghi toàn file system |

### 7.1. Quyền của nền tảng và quyền của code

FC dùng **service-linked role `AliyunServiceRoleForFC`** cho thao tác nền tảng, trong đó có gắn kết VPC/ENI. Theo tài liệu FC 3.0, có thể bind role này tới function theo cơ chế dịch vụ. **Function role** cung cấp STS credentials cho **mã nguồn ứng dụng** gọi API Alibaba Cloud. Có thể có **role VPC riêng** trong cấu trúc `vpcConfig` của API.

Nếu function gọi `GetObject` từ OSS, execution role phải cho quyền trên bucket/key phù hợp. Nếu function mở TCP tới RDS, IAM role **không tự cấp SQL permission**; cần DB account, DB whitelist và TLS phù hợp. Tách cả **quyền trigger/invoker** với **quyền truy cập dữ liệu**.

### 7.2. Quản lý secrets

**Không** hardcode password vào source, container image, sample YAML, commit, log hoặc URL. Dùng giải pháp quản lý bí mật có kiểm soát trên Alibaba Cloud (ví dụ **KMS Secrets Manager** khi phù hợp), FC function role tối thiểu để lấy credential tạm thời và chiến lược rotation. Nếu dùng environment variables, hạn chế ai có quyền đọc cấu hình, không in ra log và chủ động rotation.

Đối với RDS/Tair:

- Dùng account riêng cho từng chức năng và môi trường (`shop_fc_reader`, `shop_fc_writer`), chia quyền theo thao tác.
- Bật TLS tới database theo mức hỗ trợ; validate server certificate khi có CA/cấu hình phù hợp.
- Không sử dụng kết nối `root`/`admin` cho một event handler chỉ đọc.
- Đảm bảo retry không thực thi **hai lần** transaction ghi khi trigger có thể gửi lại event.

## 8. Kết nối riêng đến ApsaraDB RDS

Để function truy cập **RDS private endpoint**, con đường đơn giản nhất là function và RDS ở **cùng Region/VPC**. Alibaba Cloud docs nêu cần thêm **CIDR của vSwitch function** vào **RDS IP address whitelist**; dùng đúng endpoint intranet lấy từ RDS Console, không tự suy IP theo tên instance.

### 8.1. Các bước thiết kế

1. Xem **RDS Instance → Basic Information / Connection Details**, xác định Region, VPC, intranet endpoint, port, edition và AZ.
2. Chọn function ở **cùng Region**, bật **Allow VPC Access**, chọn **Custom Configuration** → VPC của RDS → hai vSwitch FC đã duyệt → SG function.
3. Xác nhận FC có **quyền ENI/VPC**; đảm bảo vSwitch trong AZ FC hỗ trợ, có private IPv4 trống.
4. Tại **RDS → Whitelist Settings**, thêm **CIDR của các FC vSwitch** cần truy cập (hoặc phạm vi nguồn thực theo mạng được dùng). **Không** mở `0.0.0.0/0`.
5. Cho FC SG **egress TCP** tới RDS port tương ứng và giữ traffic hệ thống/ICMP cần thiết.
6. Tạo **DB user least privilege** và cấu hình SSL/TLS, credential/secret rotation.
7. Trong code, truy cập **RDS private hostname** và port; đặt connect timeout, read timeout, connection pool size, retry/backoff.
8. Invoke function test với dữ liệu giả, chạy **`SELECT 1`** hoặc truy vấn đọc vô hại; quan sát cả FC logs và RDS connections.
9. Kiểm thử **cả hai vSwitch/AZ** theo điều kiện FC, vì một subnet được whitelist mà subnet kia thiếu có thể gây lỗi không ổn định theo thời điểm scale.

### 8.2. Kết nối RDS không nhất thiết chạy ở cùng một AZ

VPC route mặc định cho phép các vSwitch trong cùng VPC giao tiếp riêng theo quy tắc. FC và RDS có thể ở **khác AZ trong một Region** nếu sản phẩm hỗ trợ và policy cho phép, nhưng phải tính **latency/cross-zone bandwidth/HA**. Không tạo một vSwitch tại AZ không hỗ trợ FC chỉ vì RDS nằm tại AZ đó.

### 8.3. Một SQL user read-only cho bài tập

Đây là **SQL minh họa quyền**, không chạy trên database thật trong bài:

~~~sql
-- Chỉ người quản trị DB được duyệt mới tạo account như sau.
-- Cú pháp host/user và quyền cần điều chỉnh theo engine/edition RDS.
CREATE USER 'fc_lab_reader'@'%' IDENTIFIED BY '<secret-managed-elsewhere>';
GRANT SELECT ON shop_lab.* TO 'fc_lab_reader'@'%';
-- Phạm vi IP phải được giới hạn ở RDS whitelist và mạng private.
~~~

Lưu ý trong MySQL, host pattern `'%'` xác định kiểu matching của SQL user, **không thay thế** RDS IP whitelist; trong production có thể thu hẹp cả MySQL account host phù hợp cách FC cấp IP. Không lưu lệnh chứa mật khẩu thực trong log hoặc git.

### 8.4. Bảng lỗi phổ biến với RDS

| Triệu chứng | Nguồn lỗi có khả năng | Cách phân biệt |
| --- | --- | --- |
| DNS lookup failed | Endpoint sai, DNS/PrivateZone hoặc VPC chưa cấu hình | So RDS private endpoint, resolver, Region |
| TCP connection timed out | VPC/vSwitch/route/SG/whitelist sai, RDS chưa sẵn sàng | Network probe rồi kiểm rule |
| TCP connected, MySQL `Access denied` | DB username/password/host permission sai | Xem error code/SQL grants; không chỉ sửa SG |
| TLS handshake failed | TLS version, certificate, hostname hoặc trust store | Kiểm CA/certificate, phiên bản client |
| Too many connections | FC scale-out tạo quá nhiều pool | Giới hạn function instances/concurrency, pool/node |
| SELECT 1 thành công nhưng transaction ghi lỗi | Read-only DB user hoặc schema constraint | Kiểm quyền nghiệp vụ, transaction logs |

## 9. Kết nối private Tair (Redis-compatible)

**Tair (Redis OSS-compatible)**, được một số tài liệu gọi ApsaraDB for Redis, có thể dùng làm cache/session store hoặc idempotency store cho FC. Điều kiện mạng tương tự RDS:

- Function và Tair ưu tiên **cùng Region/VPC** và endpoint private.
- Bật FC VPC access, chọn vSwitch/SG hợp lệ.
- Thêm FC vSwitch CIDR vào **Tair IP whitelist** theo nhu cầu.
- Dùng endpoint/port/TLS và **password/ACL** của instance, không mặc định mọi Redis chấp nhận anonymous TCP `6379`.
- Cấu hình **timeouts**, retry hợp lý, giới hạn `max_connections` và TTL; **không** coi Redis cache như database bền vững nếu chưa thiết kế persistence/backup.

### 9.1. Dùng Redis cho idempotency

Event triggers có thể giao lại event. Khi function xử lý `order.created`:

~~~text
Event(orderId=O123, eventId=E456)
    ↓
Redis SET idempotency:E456 "processing" NX EX 600
    ├─ OK  → thực hiện nghiệp vụ theo quy trình
    └─ tồn tại → kiểm tra trạng thái, không thực hiện thao tác ghi lặp
    ↓
RDS transaction / outbox theo thiết kế
    ↓
Hoàn tất idempotency:E456 với TTL phù hợp
~~~

**Không coi một `SET NX` là bảo đảm exactly-once**: nếu function chết sau khi ghi Redis nhưng trước khi commit RDS, retry phải biết phục hồi trạng thái. Dùng **idempotent transaction, unique constraint, outbox** hoặc cơ chế bền vững tương xứng với nghiệp vụ.

### 9.2. Tránh cache stampede khi FC scale-out

Hàng trăm function instances cùng cache miss có thể cùng truy vấn RDS. Dùng TTL jitter, locking/coalescing có hạn, giới hạn concurrency của FC và backpressure. Đặt alert trên Redis connections, CPU, memory, hit ratio và latency.

## 10. NAS: khi function cần chia sẻ file qua private VPC

FC instances có local temporary space chỉ trong vòng đời execution environment; không dùng `/tmp` làm kho dữ liệu bền vững giữa các instances. Nếu cần filesystem dùng chung, **File Storage NAS** có **mount target trong VPC**.

Quy trình:

1. Tạo NAS file system và **VPC mount target** ở vùng mạng được hỗ trợ; chọn **permission group**.
2. Bật FC **Allow VPC Access** tới VPC tương ứng, chọn vSwitch/SG hợp lệ.
3. Cấu hình **NAS mount** trong FC storage settings: mount target, remote path, local directory, UID/GID hoặc permission theo tính năng.
4. Bật rule mạng cần cho NFS/port, whitelist NAS mount target; thiết lập quyền thư mục theo POSIX/ACL.
5. Invoke function đọc file test; dùng file key riêng hoặc locking an toàn nếu nhiều invocations cùng ghi.

| Nhu cầu | Dùng gì? | Lý do |
| --- | --- | --- |
| Cần chia sẻ file, thư mục POSIX | **NAS** | Mounted filesystem với permission và đồng bộ |
| Ảnh/tài liệu/object và lifecycle | **OSS** | Object API, event triggers, durability |
| Dữ liệu giao dịch có SQL | **RDS** | Transaction, constraints, backup/PITR |
| Cache/session/key-value | **Tair** | Latency thấp, TTL và data structures |
| File tạm của một lần chạy | **Function temp disk** | Không cần chia sẻ, không bền |

Mount NAS có thể làm cold start tăng và tạo chi phí lưu trữ/IO; kiểm tra **concurrency và filesystem consistency** theo workload. NAS permission group **không thay** function code authentication.

## 11. OSS, SLS, KMS và các dịch vụ cloud: có bắt buộc VPC không?

Không nhất thiết. Một function có thể gọi **OSS SDK, Simple Log Service (SLS), KMS Secrets Manager** bằng **function execution role** và **endpoint được hỗ trợ**, ngay cả khi không gắn VPC khách hàng. Điều cần thiết là:

- Function **được phép gửi traffic** đến endpoint của dịch vụ.
- Đã chọn **endpoint đúng Region và loại mạng**.
- Function role có quyền API trên resource cần thiết.
- Bucket/key, project/logstore, KMS key/secret resource policy và encryption permissions không chặn.

Khi muốn **traffic ở private network**, cân nhắc **OSS intranet endpoint**, VPC gateway endpoint hoặc PrivateLink **nếu dịch vụ/Region có hỗ trợ**. Theo tài liệu OSS mount của FC, bucket **cùng Region** nên dùng **internal endpoint**; bucket khác Region thường phải dùng public endpoint và có chi phí truyền. Nếu chọn chế độ **VPC only (default NIC Internet disabled)** và endpoint SDK lại là **public**, cần NAT/route cho endpoint đó hoặc chuyển sang endpoint private hợp lệ.

### 11.1. Ví dụ route chọn endpoint

| Tình huống | Hướng đi hợp lý | Điều cần xem |
| --- | --- | --- |
| Function chỉ ghi object OSS qua SDK | Function role + endpoint cho phép | VPC có thể **không cần**, tránh cold start thêm |
| Function đọc private RDS và ghi OSS cùng Region | VPC access cho RDS + OSS endpoint nội bộ nếu hỗ trợ | Routing/SG/DNS và role API riêng |
| Function trong VPC-only cần gọi public third-party | NAT Gateway + EIP + SNAT | Default NIC Internet phải phù hợp mục tiêu static egress |
| Function mount NAS | VPC + NAS mount target | SG, permission group, mount path, UID/GID |
| Function gọi ECS internal HTTP | VPC + private IP/hostname + SG | Backend port/TLS/application auth |
| Function nhận OSS trigger | OSS integration invokes function | Invocation path không đồng nhất với function egress |

**Đừng nhầm `AccessKey` với private networking**: có quyền gọi API OSS không tự làm một private IP RDS có thể route được; và route được tới database không tự cấp SQL password.

## 12. Internet egress và NAT Gateway khi function cần API đối tác

Có hai đường Internet thông thường khi function đã bật VPC:

1. **Default FC public access**: bật **Allow Default NIC to Access Internet**; non-GPU runtime có thể đi Internet qua mạng mặc định FC, public source IP không bảo đảm cố định.
2. **Đi qua Internet NAT Gateway + EIP**: bật VPC, **tắt** default public NIC access và cấu hình NAT/SNAT/route cho vSwitch FC. Đối tác nhìn thấy EIP cố định để thêm vào allowlist.

~~~mermaid
flowchart TB
    F["FC function cần call payment.partner.test:443"] --> SET{"Chọn egress Internet"}
    SET -->|Default Internet ON| D["FC default network interface"]
    D --> PUB["Public Internet: source IP có thể thay đổi"]
    SET -->|VPC ON, Default Internet OFF| V["FC VPC ENI"]
    V --> NAT["Internet NAT Gateway: SNAT"]
    NAT --> EIP["EIP tĩnh"]
    EIP --> PARTNER["Partner allowlist EIP"]
~~~

`payment.partner.test` chỉ là tên minh họa, không phải endpoint thật. Khi triển khai static egress, tài liệu FC cảnh báo **phải tắt Allow Default NIC to Access Internet**, nếu không đường Internet mặc định có thể khiến EIP đã cấu hình **không có hiệu lực như mong muốn**.

### 12.1. NAT có cần thiết cho RDS private?

**Không.** RDS cùng VPC sử dụng private endpoint; routing từ FC ENI đến RDS private network không cần NAT Internet. Dùng NAT để cho function truy cập RDS bằng public endpoint thường **kém an toàn/khó kiểm soát hơn** khi đã có đường private.

### 12.2. Các điểm cần kiểm tra

- NAT Gateway và EIP ở Region/AZ được hỗ trợ, SNAT entry có **đúng FC vSwitch CIDRs**.
- SG egress cho TCP 443 và ICMP cần thiết, NAT route table/availability.
- Đối tác whitelist **EIP tĩnh**, không phải private IP của FC ENI.
- Egress bandwidth và **SNAT port capacity** chịu được concurrency; connection reuse/timeout đúng.
- NAT/EIP có chi phí riêng, kể cả khi không nhiều function calls; xem billing theo cấu hình.
- Tránh gửi secrets của đối tác vào URL query string/log.

## 13. Khác VPC, khác Region hoặc kết nối tới IDC: không có đường mặc định

Function gắn VPC-A **không tự truy cập được** private IP của RDS ở VPC-B/Region khác. Cần thiết kế connectivity phù hợp (CEN/VPC peering/Transit Router/VPN/Express Connect hoặc private endpoint theo hỗ trợ), tuyến hai chiều, SG/whitelist, DNS và quyền dữ liệu. Một số bài thực hành FC/RDS đưa ra **NAT EIP → public DB endpoint** làm phương án đơn giản cho trường hợp khác VPC/Region, nhưng không nên mặc định đó là kiến trúc production tối ưu.

| Tình huống | Thiết kế | Điều kiện |
| --- | --- | --- |
| FC + RDS cùng VPC/Region | FC VPC access + RDS private endpoint | Đơn giản nhất |
| FC VPC-A → ECS private VPC-B | VPC peering/CEN nếu hỗ trợ và đúng region/network | CIDR không trùng, route hai chiều, SG |
| FC VPC-A → RDS private VPC-B | Kết nối private liên VPC được hỗ trợ, hoặc endpoint/service proxy phù hợp | DB whitelist, DNS, routing và quyền |
| FC → IDC qua VPN/Express Connect | VPC route tới on-premises | Bandwidth, HA của đường truyền, firewall, DNS |
| FC → database public khi không có private route | NAT + static EIP theo policy | Có rủi ro public exposure và egress phí; đánh giá nghiêm ngặt |
| FC Region A → RDS Region B | Cân nhắc đặt function gần DB; nếu không, private cross-region qua CEN hoặc public đường được phê duyệt | Latency, phí, compliance, blast radius |

**Không dùng CIDR chồng lấn** giữa VPC/IDC nếu cần kết nối trực tiếp. Nếu hai mạng đều dùng `10.0.0.0/16`, chỉ bật CEN không giải quyết được định tuyến mơ hồ; cần IPAM/renumber/NAT địa chỉ hoặc một tầng dịch vụ được thiết kế lại.

### 13.1. Private DNS

Dùng private endpoint theo tên miền do RDS/Tair cung cấp thay vì hardcode IP. Khi dùng **Alibaba Cloud PrivateZone/custom DNS**, xác nhận resolver, record và cơ chế **VPC DNS** mà FC hỗ trợ. Nếu function trả `Name or service not known`, việc mở rộng whitelist RDS sẽ **không** sửa DNS.

Tài liệu FC có tính năng **Custom DNS** nhưng nêu việc cấu hình có thể **ghi đè `/etc/resolv.conf`** và có giới hạn với một số runtime/GPU/custom image. Không thay DNS toàn function chỉ để chữa một host sai tên khi chưa có chẩn đoán.

## 14. Concurrency, ENI/IP capacity và giới hạn database connections

FC có thể tạo nhiều **function instances** theo số request/event. Đối với VPC, cần dự báo **số instance đồng thời**, private IP trống, tài nguyên mạng và số kết nối tới database. Không chỉ đặt “max concurrent invokes” mà bỏ qua sức chứa RDS/Tair.

### 14.1. Ước lượng invocation đồng thời

Với workload gần ổn định, theo quan hệ Little's Law:

\[
\text{Số request đang thực thi trung bình}
\approx \text{RPS} \times \text{thời gian xử lý trung bình (giây)}.
\]

Nếu một function instance được cấu hình xử lý tối đa **C request đồng thời**, số instance tối thiểu theo mô hình lý tưởng:

\[
\text{Instances}_{\mathrm{min}}
\approx
\left\lceil \frac{\text{RPS} \times \text{duration}}{C} \right\rceil.
\]

**Ví dụ giả định:** peak 300 request/giây, average duration 0,4 giây, tức khoảng **120 request đồng thời**. Với **instance concurrency C=10**, cần **12 instances tối thiểu** theo công thức trước khi tính burst/cold start. Nếu thêm buffer 50%, có thể lập kế hoạch **18 instances** để thí nghiệm.

Nếu mỗi instance giữ **pool tối đa 4 DB connections**, tải tối đa của pool ở mốc 18 instances có thể khoảng **72 connections**. Với concurrency C=1, cần nhiều instances hơn, khiến DB connections và IP capacity có thể tăng đáng kể.

**Đây là mô hình quy hoạch, không phải quota hoặc phép tính scheduling chính thức của FC.** Runtime isolation, retry, asynchronous invocation, reserved/provisioned instances và số instance thực có thể làm kết quả khác.

### 14.2. Địa chỉ IP từ vSwitch là tài nguyên giới hạn

Khi bật VPC access, FC sử dụng ENI và tài nguyên networking trong vSwitch đã chọn. Tài liệu *How do I access private VPC resources* yêu cầu dự trù private IP sẵn có lớn hơn số instance đồng thời kỳ vọng. Tài liệu *Configure network* nêu `ResourceExhausted` có thể xảy ra nếu **vSwitch thiếu IP để tạo ENI**.

| Giới hạn | Triệu chứng | Cách giảm rủi ro |
| --- | --- | --- |
| FC vSwitch thiếu IPv4 trống | Không tạo ENI/môi trường mới, invoke thất bại | Hai vSwitch đủ lớn tại AZ hỗ trợ, cảnh báo available IP |
| ENI hoặc quotas | Provisioning chậm/lỗi | Xem limits theo Region, tăng hạn trước peak |
| RDS `max_connections` | Too many connections, timeout | FC concurrency, pool max, SQL optimization |
| Redis client/ops capacity | `maxclients`, latency tăng | Reuse connections, bounded retries |
| NAT SNAT ports | External API timeout ngẫu nhiên | Connection reuse, NAT capacity |
| Event burst | Instances tăng nhanh | Function quotas, retries/DLQ |

**Dùng nhiều vSwitch không bảo đảm tự phân bố đều mọi invocation**; thiết kế nguồn IP đủ ở mọi subnet FC có thể chọn. Nếu subnet thứ hai chưa nằm trong RDS whitelist, traffic có thể lỗi không thường xuyên.

### 14.3. Điều khiển concurrency bảo vệ RDS

- **Per-instance concurrency** cho phép một runtime phục vụ nhiều request song song; có thể giảm số instances/IP và tăng tái sử dụng DB pool, nhưng code phải **concurrency-safe**.
- **Reserved concurrency / function quotas** giới hạn hoặc dành capacity theo cơ chế FC; đặt trần cho function dễ gây tải lớn.
- **Provisioned instances** giảm cold start cho đường request latency-sensitive, nhưng phát sinh phí duy trì instance sẵn.
- **Connection pool** nên reuse trong vòng đời instance khi runtime cho phép, xử lý stale sockets, idle timeout và credential rotation.
- Timeout không có nghĩa SQL phía DB chưa commit; retry phải có backoff/jitter và idempotency.

\[
\text{Max potential DB connections}
\approx \text{Max function instances}\times\text{Pool max per instance}.
\]

So kết quả với **connection budget** RDS sau khi trừ các ứng dụng khác, replica, admin và hệ thống.

## 15. Mẫu API `vpcConfig` cho Function Compute 3.0

Với FC API 2023-03-30, `VPCConfig` có trường `vpcId`, `vSwitchIds`, `securityGroupId`, `role`. Ví dụ bên dưới **chỉ thể hiện trường mạng** và ID giả; không phải body CreateFunction hoàn chỉnh:

~~~json
{
  "vpcConfig": {
    "vpcId": "vpc-example123",
    "vSwitchIds": [
      "vsw-example-a",
      "vsw-example-b"
    ],
    "securityGroupId": "sg-example123",
    "role": "acs:ram::1234567890123456:role/example-fc-vpc-role"
  }
}
~~~

Phần service-linked role, Internet access, secrets, runtime, code, triggers, function execution role và logging **không được suy ra** chỉ từ `vpcConfig`. Dùng đúng API version/SDK; không sao chép mẫu FC 3.0 cho API khác.

### 15.1. Quản lý cấu hình có kiểm soát

Lưu dưới IaC/Deployment Pipeline các giá trị **không nhạy cảm**: Region, VPC/vSwitch/SG IDs, network settings, role ARN, quota và code/image version. Database password lấy từ hệ thống secret được phê duyệt. Khi đổi VPC/vSwitch, phải review và smoke test whitelist, AZ, NAT và private endpoints.

## 16. Python network probe: phân biệt DNS, TCP và auth

Trước khi kết nối RDS bằng password, kiểm tra **DNS và TCP** từ **chính function runtime**. Lệnh chạy trên laptop có VPN thành công **không chứng minh** FC ENI đã cấu hình đúng.

Ví dụ Python 3 là **event function handler kiểm tra kết nối không đăng nhập**, không gửi SQL query hoặc Redis command. Host và port đến từ **environment variables do đội vận hành cấu hình**, không nhận host tùy ý từ event public để tránh SSRF/port scanning:

~~~python
import os
import socket
import time

TARGETS = (
    ("rds", "RDS_HOST", "RDS_PORT", 3306),
    ("redis", "REDIS_HOST", "REDIS_PORT", 6379),
)

def probe(name, host, port):
    start = time.monotonic()
    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not answers:
            return {"target": name, "state": "dns_failed"}

        with socket.create_connection((host, port), timeout=3):
            pass
        elapsed_ms = round((time.monotonic() - start) * 1000)
        return {"target": name, "state": "tcp_reachable", "latencyMs": elapsed_ms}
    except socket.gaierror:
        return {"target": name, "state": "dns_failed"}
    except socket.timeout:
        return {"target": name, "state": "tcp_timeout"}
    except ConnectionRefusedError:
        return {"target": name, "state": "connection_refused"}
    except OSError:
        return {"target": name, "state": "network_error"}

def handler(event, context):
    results = []
    for name, host_key, port_key, default_port in TARGETS:
        host = os.environ.get(host_key)
        if not host:
            results.append({"target": name, "state": "not_configured"})
            continue

        port = int(os.environ.get(port_key, str(default_port)))
        results.append(probe(name, host, port))
    return {"checks": results}
~~~

**Thiết lập lab:** `RDS_HOST`, `REDIS_HOST` là private hostname thật của sandbox; ports theo RDS/Tair Console. Chỉ deploy trong **VPC được phép**, không công khai network probe cho người không tin cậy.

### 16.1. Diễn giải probe đúng

| Trạng thái | Chứng minh | **Chưa** chứng minh |
| --- | --- | --- |
| `dns_failed` | Hostname không được resolver phân giải | DB down hay network port bị chặn |
| `tcp_timeout` | Không mở TCP trước timeout | Cần phân loại route/SG/whitelist/đích chậm |
| `connection_refused` | Network stack không chấp nhận port | Auth/database có quyền |
| `tcp_reachable` | TCP host:port được mở | TLS, username/password, SQL grants |
| `network_error` | Lỗi network khác | Phải xem logs trong môi trường được phép |

Từ `tcp_reachable` mới kiểm **TLS handshake, database authentication và read-only query**. Không kết luận RDS ready chỉ từ `socket.create_connection()`.

## 17. Python ví dụ truy cập RDS và Tair bằng quyền tối thiểu

Sau khi network probe thông, trong sandbox có thể thử `SELECT 1` từ **RDS MySQL** và `PING` từ **Tair/Redis**. Cần đóng gói dependencies `PyMySQL` và `redis` theo FC Python runtime; không cài packages trong mỗi invocation.

~~~python
import os
import pymysql
import redis

def check_mysql():
    # Values are supplied by an approved secret injection mechanism.
    connection = pymysql.connect(
        host=os.environ["RDS_HOST"],
        port=int(os.environ.get("RDS_PORT", "3306")),
        user=os.environ["RDS_USER"],
        password=os.environ["RDS_PASSWORD"],
        database=os.environ["RDS_DB"],
        connect_timeout=3,
        read_timeout=3,
        write_timeout=3,
        ssl={"ca": os.environ["MYSQL_CA_FILE"], "check_hostname": True},
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone()[0] == 1
    finally:
        connection.close()

def check_redis():
    client = redis.Redis(
        host=os.environ["REDIS_HOST"],
        port=int(os.environ["REDIS_TLS_PORT"]),
        username=os.environ.get("REDIS_USER"),
        password=os.environ["REDIS_PASSWORD"],
        ssl=True,
        ssl_ca_certs=os.environ["REDIS_CA_FILE"],
        ssl_cert_reqs="required",
        socket_connect_timeout=3,
        socket_timeout=3,
    )
    try:
        return bool(client.ping())
    finally:
        client.close()

def handler(event, context):
    # Use only for an authorized internal smoke-test function.
    return {
        "mysqlReadOnlyCheck": check_mysql(),
        "redisPing": check_redis(),
    }
~~~

**Điều kiện quan trọng:**

- Mẫu giả định RDS MySQL và Tair hỗ trợ **TLS endpoint và port phù hợp**, có CA đã được chuẩn bị. Nếu edition/Region khác, cấu hình đúng sản phẩm; không tắt certificate verification để “sửa” production.
- `MYSQL_CA_FILE`, `REDIS_CA_FILE` là đường dẫn trust CA. `RDS_PASSWORD`, `REDIS_PASSWORD` phải inject qua cơ chế secrets được duyệt và không in ra logs.
- Demo **mở/đóng kết nối cho mỗi invocation** để dễ hiểu. Production có thể reuse pool/client ở module scope, nhưng phải xử lý instance concurrency, idle timeout và credential rotation.
- `SELECT 1` chứng minh TLS/auth và truy vấn cơ bản, **không** kiểm quyền ghi hay nội dung business tables.
- Redis có thể dùng account/TLS port khác; đọc **endpoint thật** trong console.

### 17.1. Lỗi code cũng có thể trông như lỗi mạng

`ModuleNotFoundError`, password sai, stale pooled connection, SQL query timeout hay function execution timeout quá ngắn có thể gây thất bại dù network path đúng. Không quy tất cả timeout là lỗi VPC.

## 18. Lab 1: kết nối FC tới RDS/Tair private trong cùng VPC

**Mục tiêu:** dùng một event function trong sandbox kiểm tra RDS và Redis private mà **không mở database public endpoint**. Bài chỉ hướng dẫn, không tự tạo tài nguyên hay chạm dữ liệu production.

### 18.1. Chuẩn bị

- Một Region có **Function Compute 3.0**, **RDS MySQL** và **Tair/Redis** được hỗ trợ.
- Một VPC với **hai vSwitch** tại các AZ FC hỗ trợ và đủ private IP.
- RDS/Tair được tạo trong cùng VPC hoặc có private connectivity được duyệt.
- Có quyền cấu hình FC VPC access, service-linked role, SG, RDS/Tair whitelist và function role.
- Nếu kiểm thử auth, có database account **read-only** và secret riêng cho lab; đủ quota/budget cho tài nguyên có phí.

### 18.2. Cấu hình network

1. Mở **Function Compute → Function Management → Functions**, chọn Region và một **event function chỉ dành cho lab**.
2. Vào **Configuration → Advanced Settings → Network** (menu có thể khác theo phiên bản), bật **Allow VPC Access**.
3. Chọn **Custom Configuration**, rồi VPC chứa RDS/Tair → hai vSwitch → SG function đã duyệt.
4. Đảm bảo FC có quyền VPC/ENI qua service-linked role hoặc role được cấu hình; kiểm tra AZ.
5. Đối với lab private-only, đặt **Allow Default NIC to Access Internet = No**, trừ khi có kế hoạch egress được duyệt.
6. Đặt env `RDS_HOST`, `RDS_PORT`, `REDIS_HOST`, `REDIS_PORT` bằng **private endpoints thật** từ console; không đưa password vào source.
7. Cấu hình SG egress TCP đến port cần thiết, giữ ICMP theo tài liệu FC; whitelist CIDR của **tất cả FC vSwitch** ở RDS/Tair.
8. Deploy **Python network probe** ở mục 16, invoke event test, đọc kết quả và execution logs.

Đoạn probe chỉ mở TCP rồi đóng; không cần quyền `INSERT` hoặc `DELETE`.

### 18.3. Kiểm thử TLS và database auth

Khi `tcp_reachable`, có thể chạy mẫu `SELECT 1`/Redis `PING` ở mục 17 với TLS, CA và account thử được cấp quyền. Dự kiến `mysqlReadOnlyCheck=true`, `redisPing=true`.

| Kết quả | Giải pháp |
| --- | --- |
| DNS failed | Kiểm endpoint riêng, DNS resolver/PrivateZone, Region |
| TCP timed out | Kiểm VPC/vSwitch/SG, RDS/Tair whitelist và trạng thái instance |
| TCP pass, SQL `Access denied` | Kiểm password/host permission/SQL grants, không mở thêm SG |
| TLS failed | Kiểm CA, tên server, TLS port và client runtime |
| Truy vấn thành công nhưng sai record | Kiểm schema, transaction, replication và logic nghiệp vụ |

Chỉ tăng số invocation trong **giới hạn quota và database connection budget**. Nếu lỗi xảy ra ở một vài invocation khi có hai vSwitch, rà whitelist/SNAT từng subnet trước khi tăng tài nguyên.

## 19. Lab 2: so sánh public egress với NAT Gateway và EIP

**Mục tiêu:** hiểu vì sao đối tác yêu cầu **static public source IP** thì không thể mặc định dùng public egress của FC.

### Trường hợp A – Internet mặc định

1. Giữ FC VPC access để gọi RDS, đồng thời bật **Allow Default NIC to Access Internet**.
2. Gọi một **HTTPS test endpoint do nhóm sở hữu**, có khả năng log source IP.
3. Ghi source IP từ server và kết luận: IP quan sát trong một lần chạy **không phải cam kết cố định**.

### Trường hợp B – NAT egress tĩnh

1. Cấu hình **Internet NAT Gateway + EIP + SNAT entry** bao phủ các FC vSwitch trong VPC sandbox.
2. **Tắt** Default NIC Internet access của FC.
3. Gọi lại cùng HTTPS endpoint; xác minh server thấy **EIP** đã phê duyệt.
4. Đồng thời xác minh function vẫn gọi private RDS/Tair endpoint.
5. Ghi nhận phí NAT/EIP/bandwidth, chức năng failover và giới hạn SNAT connections.

**Không cần tạo NAT thật nếu không được phê duyệt chi phí**: mô tả thiết kế, bảng route và dự đoán kết quả vẫn là một bài tập hợp lệ. Không dùng một dịch vụ công khai bên thứ ba để kiểm tra IP nếu chính sách doanh nghiệp không cho gửi metadata ra ngoài.

## 20. Lab 3: giới hạn ingress function vào VPC được chỉ định

Để thấy ingress khác egress, dùng **function sandbox chỉ phục vụ test**, không có trigger production:

1. Tạo function có **private HTTP(S) invocation endpoint** và quyền invoke hợp lệ.
2. Trong network settings, bật **Allow Only Specified VPCs to Invoke the Function**, chỉ định VPC-A đã duyệt.
3. Gửi một invocation từ client thuộc VPC-A, kiểm tra auth và response.
4. Thử invocation từ public hoặc VPC-B trong phạm vi được phép; kỳ vọng bị chặn với thông điệp dạng **403 AccessDenied** theo binding.
5. So error code/message để phân biệt lỗi network binding với thiếu RAM/API authentication.
6. Kiểm tra tác động đến versions/aliases và ghi lại change rollback.
7. Với trigger OSS/EventBridge, nhớ rằng VPC invocation binding **không tự chặn trigger**, nên còn phải quản lý quyền trigger riêng.

Không công khai các endpoint thật, function signing credentials hoặc invocation logs chứa thông tin nhạy cảm.

## 21. Ma trận nghiệm thu toàn đường đi

| ID | Kiểm thử | Kỳ vọng |
| --- | --- | --- |
| V01 | Function không bật VPC gọi RDS private | Không có private path hợp lệ; không chữa bằng DB password |
| V02 | Bật FC VPC đúng VPC/vSwitch/SG | Function có thể dùng đường ENI tới mạng riêng |
| V03 | Chọn vSwitch AZ FC không hỗ trợ | Lỗi cấu hình/AZ; thay bằng AZ hỗ trợ |
| V04 | SG outbound chặn RDS port | TCP failure, phải xử lý SG |
| V05 | SG hợp lệ nhưng RDS whitelist thiếu subnet | Network access bị chặn |
| V06 | TCP RDS thành công, SQL password sai | SQL auth error, không phải routing error |
| V07 | DB user chỉ có SELECT, thử INSERT trong sandbox | Permission denied, không được ghi |
| V08 | Tair/Redis whitelist, endpoint, auth, TLS đúng | Redis PING thành công |
| V09 | Tair password hoặc CA sai | Auth/TLS error, dù TCP có thể pass |
| V10 | NAS mount đúng VPC/permission group | File test được mount/read theo quyền |
| V11 | Function role thiếu `oss:GetObject` | OSS trả AccessDenied, không mặc định lỗi mạng |
| V12 | VPC on, default Internet off, không có NAT | Public HTTPS không có đường Internet thông thường |
| V13 | VPC on, default Internet off, NAT SNAT đủ | Public test endpoint nhìn thấy source EIP |
| V14 | Bật default Internet khi có NAT | Không giả định mọi traffic đi qua EIP |
| V15 | VSwitch IP cạn hoặc FC đạt quota | Provisioning/ResourceExhausted; có alert |
| V16 | Tăng function concurrency | DB connections không vượt budget và error rate đạt SLO |
| V17 | Ingress binding chỉ cho VPC-A | Client ngoài VPC-A bị từ chối |
| V18 | OSS/EventBridge trigger hợp lệ | Trigger vẫn hoạt động theo cơ chế riêng |
| V19 | Một AZ/vSwitch lỗi trong diễn tập | Đo recovery trên vSwitch còn lại, không giả định zero downtime |
| V20 | Secret/KMS quyền không hợp lệ trong sandbox | Function báo lỗi xác thực, không lộ secret |

Kết quả phải ghi **timestamp, Region, function version, VPC/vSwitch/SG, request ID, nguồn kết nối, latency, error class và số instances**, không chỉ ảnh chụp Deploy thành công.

## 22. Troubleshooting: từ lỗi FC đến lỗi SQL và Redis

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| `400 InvalidArgument` | vSwitch tại AZ FC không hỗ trợ, VPC/vSwitch/SG khác VPC hoặc không tồn tại | Resource IDs, Region, Supported AZs |
| `403 AccessDenied` khi tạo ENI | Thiếu quyền nền tảng FC quản lý VPC/ENI | Service-linked/VPC role |
| `403 AccessDenied` khi invoke HTTP | VPC-bound invocation hoặc RAM/API auth | Đọc thông điệp `Resource access is bound by VPC` |
| `429 ResourceExhausted` | VSwitch IP không đủ, concurrency quota hoặc giới hạn khác | Error message, available IP, quotas |
| DNS `Name or service not known` | Sai private endpoint, resolver/PrivateZone | Endpoint và DNS config |
| RDS `connect ETIMEDOUT` | VPC path, SG egress, RDS whitelist | Network probe theo lớp |
| MySQL `Access denied for user` | SQL username/password/host grants sai | DB account, secret rotation |
| RDS `Too many connections` | FC scale-out tạo quá nhiều pool | FC quotas, per-instance pool max, RDS metrics |
| Redis `NOAUTH` hoặc `WRONGPASS` | Password/ACL sai | Secret, Redis ACL |
| Redis TLS handshake failed | Port/TLS mode/CA/hostname không phù hợp | Endpoint/TLS policy |
| NAS permission denied | SG/mount target/permission group/UID GID | NAS network and permission |
| OSS SDK `AccessDenied` | Function role/bucket policy | RAM role, bucket/key permission, endpoint |
| Public API không nhận EIP mong đợi | Default NIC Internet vẫn bật | Disable default NIC, NAT SNAT/route |
| Cold start tăng | VPC init/ENI, DNS, TLS, dependencies, DB handshake | Trace init time và connection setup |
| Lúc được lúc timeout với hai vSwitch | Một subnet thiếu whitelist/SNAT/IP hoặc AZ lỗi | Kiểm từng subnet/source range |
| Function invoke thành công nhưng không ghi được DB | SQL grants, transaction rollback, code timeout | Function logs, SQL errors, idempotency |

### 22.1. Runbook điều tra theo lớp

1. **Chốt ngữ cảnh:** UTC timestamp, function name/version/alias, request ID, trigger type, Region, error message.
2. **Phân biệt ingress và egress:** function **không được invoke** hay **đã invoke nhưng không gọi được DB**?
3. **Xem network mode:** VPC enabled, vSwitch IDs, SG, default Internet setting, VPC-bound invocation, NAT/EIP.
4. **Kiểm platform errors:** `InvalidArgument`, `AccessDenied`, `ResourceExhausted`, supported AZ, ENI/IP quota.
5. **Probe DNS/TCP** trong function runtime; không lấy test laptop/ECS khác làm chứng cứ thay thế.
6. **So RDS/Tair private endpoint**, port, whitelist của mọi FC vSwitch và SG outbound/ICMP.
7. **Kiểm TLS và auth** khi TCP pass, thử `SELECT 1`/`PING` vô hại.
8. **Kiểm concurrency/DB connections**, quota, retry budget nếu lỗi tăng ở peak.
9. **Kiểm external endpoint** với NAT/EIP/route nếu chỉ public API lỗi.
10. **Rollback thay đổi nhỏ nhất** đã gây sự cố qua change được phê duyệt; chạy lại smoke tests.
11. Lưu chứng cứ, kiểm alert, bill và cập nhật network design/runbook.

**Không** chữa mọi lỗi bằng cách bật Allow Internet hoặc mở `0.0.0.0/0` trong database whitelist.

## 23. Tính sẵn sàng: nhiều FC vSwitch chưa đủ nếu DB có SPOF

### 23.1. Khi một AZ mất

FC khuyến nghị chọn **hai hay nhiều vSwitch** ở AZ hỗ trợ để còn tài nguyên mạng khi subnet hết IP hoặc AZ lỗi. Tuy nhiên:

- **RDS/Tair** cần HA/backup riêng; FC không tự nhân bản database.
- Whitelist phải chứa **mọi FC vSwitch CIDR** có thể được runtime chọn.
- NAS mount target, NAT/EIP, private endpoints và DNS cũng có availability constraints riêng.
- Dư IP không đồng nghĩa đủ database throughput, function quota hoặc NAT SNAT capacity.
- Trigger có thể retry sau failover: **idempotency** bắt buộc cho ghi nghiệp vụ quan trọng.

### 23.2. Transaction chưa biết đã commit?

Nếu RDS failover giữa transaction, kết nối có thể bị reset. Không retry `INSERT payment` vô điều kiện khi chưa biết commit state. Dùng unique business keys, trạng thái đơn hàng, transaction/outbox và kiểm tra lại theo idempotency key.

### 23.3. Cross-region disaster recovery

FC ở một Region không tự làm RDS/Redis backup tồn tại ở Region khác. Yêu cầu RPO/RTO xuyên Region cần database replication/backup, OSS replication, trigger cutover và phương án route CEN/VPN phù hợp. Thiết kế phục hồi dữ liệu phải độc lập với việc redeploy function code.

## 24. Bảo mật theo lớp: network là điều kiện cần, chưa đủ

| Rủi ro | Kiểm soát |
| --- | --- |
| Function có public HTTP endpoint không xác thực | VPC-bound invocation khi phù hợp, RAM/API auth, custom domain authentication/WAF |
| RDS/Tair public whitelist quá rộng | Private endpoint, FC vSwitch CIDRs được duyệt, SQL/Redis authentication |
| Function SG outbound rộng | Mở đích/port cần thiết, giữ ICMP FC yêu cầu, quản lý bằng IaC |
| Secret trong code/env bị lộ | KMS Secrets Manager, role ít quyền, rotation và không log |
| Code gọi Alibaba Cloud API vượt quyền | Execution role scoped resource/prefix, không dùng root AccessKey |
| SSRF từ event input | Host allowlist cố định, không cho event chọn private host/port |
| TLS bị tắt để “sửa lỗi” | Kiểm endpoint/CA/hostname và bật certificate validation đúng |
| Concurrency không kiểm soát | Function quotas, rate limits, bounded retries và backpressure |
| Event lặp làm ghi đơn hàng trùng | DB unique constraints, idempotency key, transaction/outbox |
| NAS/OSS permission quá rộng | NAS permission group/path, bucket/key policy, encryption |
| Không biết ai sửa network | ActionTrail/audit + change approval cho VPC/SG/RAM roles |
| Một function giữ quá nhiều quyền | Chia function/role theo domain, giảm blast radius |

**Quy tắc:** Network connectivity quyết định gói tin có tới được port; TLS và database authorization quyết định trao đổi có an toàn và được phép; application authorization quyết định ai xem/sửa record nghiệp vụ. Không lớp nào thay lớp khác.

### 24.1. Phân biệt mã hóa đường truyền và mã hóa dữ liệu lưu trữ

RDS SSL/TLS và Redis TLS bảo vệ traffic giữa function với backend. **Encryption at rest** trong RDS/OSS/NAS bảo vệ dữ liệu ở tầng lưu trữ. Hai cơ chế này độc lập; VPC private routing **không tự mã hóa** mọi giao thức ở tầng ứng dụng.

### 24.2. Vòng đời credential

Lấy secret bằng function role với scope tối thiểu; nếu giữ client DB ở module scope, cần có cơ chế xử lý khi password rotation làm connection cũ không dùng được. Không ghi secret, STS token hoặc nguyên URL có credential vào SLS. Phân quyền IAM cho người xem function configuration và logs riêng biệt.

## 25. Quan sát: đo từ function tới backend

Một hệ thống serverless cần quan sát **đầu đến cuối**, không chỉ số lần invoke:

| Lớp | Metric/log | Câu hỏi |
| --- | --- | --- |
| FC invocation | Count, success/error, timeout, throttling, cold start/init latency, concurrency | Runtime được invoke và hoàn thành không? |
| VPC/vSwitch | Available IP, ENI errors, SG changes, TCP timeout | FC còn tạo được mạng private không? |
| DNS/PrivateZone | DNS failures, resolution latency | Function có resolve đúng private endpoint? |
| RDS | Connections, max connections, CPU, query latency, locks, failover | Tăng function có gây DB quá tải? |
| Tair/Redis | Connections, maxclients, CPU, memory, hit ratio, command latency | Cache hoạt động và bảo vệ RDS? |
| NAT/EIP | SNAT usage, bandwidth, source EIP, dropped traffic | Egress ổn định và được partner cho phép? |
| NAS/OSS | Mount errors, SDK errors, throughput, access denial | Storage đúng quyền và có thể truy cập? |
| Security | Function/role/SG changes, secret/KMS access, ActionTrail | Ai đã sửa network/quyền khi có lỗi? |

Dùng Function Compute logs, **Simple Log Service (SLS)**, CloudMonitor, tracing và metrics của RDS/Tair/NAT. Gắn correlation ID như `requestId`, `eventId`, `orderId` (mask khi nhạy cảm) để nối lỗi function với SQL và trigger retries.

### 25.1. Các cảnh báo cần có

- FC error/timeout rate, p95 latency vượt SLO.
- `ResourceExhausted`, provisioning ENI failed hoặc available IP thấp tại một FC vSwitch.
- RDS connections gần giới hạn hoặc query latency tăng theo function concurrency.
- Tair maxclients, Redis authentication/TLS errors, latency bất thường.
- FC network settings thay đổi, default Internet egress bị bật ngoài kế hoạch, NAT EIP đổi.
- Secret rotation hoặc KMS permission lỗi hàng loạt.
- Event retry/DLQ backlog và idempotency conflict tăng.
- FC/NAT/EIP/provisioned instances và logs vượt ngân sách.

**Không log** SQL/Redis passwords, private keys, STS tokens, KMS secrets, signed URLs hoặc toàn bộ payload chứa dữ liệu cá nhân.

## 26. Hiệu năng và chi phí: bật VPC có đánh đổi

Function Compute có chi phí theo **billing mode, runtime duration, memory/CPU, invocation count, concurrency/provisioning**. Khi gắn VPC, hệ thống còn dùng RDS/Tair/NAS/OSS/KMS và có thể cần NAT/EIP.

~~~text
Tổng chi phí ứng dụng serverless (mô hình phân loại) ≈
    Function Compute invocations / resource usage
  + provisioned instances nếu bật
  + RDS / Tair / NAS / OSS / KMS
  + Internet NAT Gateway + EIP / bandwidth nếu dùng
  + cross-zone / cross-region transfer nếu phát sinh
  + SLS / CloudMonitor / tracing
  + retry / reprocessing overhead
~~~

Đây **không phải bảng giá**; đơn giá theo Region, edition, billing method và traffic thực tế.

| Thiết kế | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Không gắn VPC khi không cần | Ít private networking dependency, đơn giản hơn | Không đến RDS/NAS private |
| Bật FC VPC access | Private RDS/ECS/NAS, kiểm soát network | IP/ENI/AZ/SG, cold start có thể tăng |
| Default public Internet | Dễ gọi external API | IP egress không cố định |
| NAT + EIP tĩnh | Dễ allowlist, egress tập trung | Phí NAT/EIP, quản lý SNAT/route |
| Per-instance concurrency > 1 | Giảm số instance/IP và connection churn khi I/O-bound | Code phải concurrency-safe |
| Provisioned instances | Giảm cold start, ổn định latency | Có phí duy trì instance |
| Reuse DB connections | Ít TCP/TLS handshake | Stale connection và secret rotation |
| NAS mount | Shared POSIX files | Filesystem throughput/cost/cold-start dependency |

**Tối ưu tổng chi phí**, không chỉ đơn giá function. Chẳng hạn một function đặt khác Region vì phí compute thấp có thể làm tăng thời gian query, network traffic, complexity và rủi ro dữ liệu lớn hơn phần tiết kiệm được.

## 27. Case study: xử lý đơn hàng qua FC private RDS

**Bối cảnh giả định:** một doanh nghiệp bán hàng vận hành website trên ACK/ECS; RDS MySQL private trong VPC `10.60.0.0/16`, Tair cache, OSS lưu hóa đơn/ảnh. Một function xử lý file mới hoặc event trạng thái đơn hàng. Peak có thể đạt **250 events/giây** trong giờ khuyến mãi.

### 27.1. Thiết kế

1. FC event function nhận OSS/EventBridge trigger theo tính năng hỗ trợ, **không expose RDS public**.
2. Function bật VPC Access với hai vSwitch tại AZ FC hỗ trợ, SG egress đúng RDS/Tair/ICMP.
3. RDS và Tair whitelist chỉ các FC vSwitch CIDRs; không `0.0.0.0/0`.
4. Function execution role chỉ được đọc OSS prefix và secret, ghi logs cần thiết.
5. DB account riêng, chỉ có quyền các bảng cần; dùng idempotency key và transaction.
6. Timeout, retries và concurrency có giới hạn theo **connection budget** của RDS.
7. Nếu API bên ngoài yêu cầu EIP allowlist, dùng VPC + NAT/EIP và tắt Default NIC Internet; nếu không cần, **không tạo NAT riêng**.
8. Giám sát FC errors/cold start/latency, RDS connections/slow queries, Tair maxclients và available IP vSwitch.
9. Có retry/DLQ và manual replay với idempotency để không tạo giao dịch trùng.

### 27.2. Tính công suất minh họa

Peak 250 events/giây, average duration 0,2 giây → **50 concurrent events** theo mô hình đơn giản. Với tối đa **5 request đồng thời/instance**, cần khoảng **10 instances tối thiểu** trước headroom. Nếu mỗi instance mở tối đa 3 DB connections, 10 instances có thể giữ khoảng **30 DB connections**. Thực tế còn retry, event fan-out, cold starts và SQL query duration; phải load test với quota thật.

### 27.3. Ma trận sự cố

| Sự cố | Dấu hiệu | Phản ứng |
| --- | --- | --- |
| FC role không đủ quyền VPC/ENI | Invoke trả AccessDenied | Kiểm service-linked role và VPC role |
| Một FC subnet hết IP | ResourceExhausted | Điều chỉnh subnet được hỗ trợ, IP capacity |
| RDS whitelist thiếu subnet thứ hai | Invocation pass/fail luân phiên | Bổ sung CIDR đúng, rà SG |
| Password RDS rotation | SQL auth error | Lấy secret mới, reconnect client |
| Peak làm RDS full connections | Too many connections, p95 tăng | Giảm FC concurrency, pool max; tune RDS |
| Event gửi lặp | Duplicate transaction | DB idempotency/unique constraints |
| NAT EIP không được dùng | Partner allowlist từ chối | Default Internet off, kiểm NAT SNAT |
| RDS/AZ failover | TCP resets và transient errors | Bounded retries, recovery theo HA |
| KMS key mất quyền | Lỗi đọc secret | So KMS policy, rollback theo change |

**Tiêu chí nghiệm thu:** trigger hoạt động, kết nối RDS/Tair đi qua private endpoint, mật khẩu không xuất hiện trong source/log, whitelist tối thiểu, connection count dưới budget, event idempotent, vSwitch IP đủ, có alert và billing được kiểm soát.

## 28. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Function tự nằm trong VPC của account” | Không truy cập private RDS/NAS | Bật VPC Access và cấu hình đúng |
| “Bật VPC là chỉ VPC tôi mới invoke được” | Public invocation có thể vẫn được chấp nhận | Cấu hình ingress VPC binding riêng |
| “Bật VPC là mất Internet” | Default NIC Internet có thể vẫn bật | Kiểm network switches và NAT |
| “Tắt Default NIC Internet thì không thể ra Internet” | Quên NAT SNAT vẫn có thể egress | Kiểm route và NAT |
| “Public IP của FC luôn cố định” | Allowlist bên ngoài lỗi | NAT/EIP static egress, default NIC off |
| “Private RDS endpoint là đủ” | SG/whitelist/auth chặn | Kiểm tất cả VPC/vSwitch/SG/DB grants |
| “Function role thay được SQL user” | SQL auth thất bại | DB account riêng, least privilege |
| “Whitelist toàn `10.0.0.0/8` cho dễ” | Rộng, sai IPAM | Whitelist FC vSwitch ranges cần thiết |
| “Đã có hai subnet thì một allowlist là đủ” | Một subnet bị chặn ngẫu nhiên | Rà mọi FC vSwitch CIDR |
| “Deny all egress SG an toàn tuyệt đối” | FC ICMP/network kiểm tra và DB access hỏng | Cho phép traffic hệ thống và đích cần thiết |
| “Function serverless không cần pool” | DB connection churn, timeout | Reuse bounded pool theo instance |
| “Scale FC không ảnh hưởng database” | Vượt max_connections | Function quota + pool max/DB capacity |
| “TCP connect pass là SQL đọc được” | TLS/auth/SQL grants vẫn có thể sai | Test theo DNS/TCP/TLS/auth/query |
| “Khác VPC tự route được” | Timeout | CEN/peering/endpoint theo điều kiện |
| “Bật Internet sửa được OSS AccessDenied” | Không sửa quyền, tăng exposure | RAM/bucket policy và endpoint |
| “NAS là local temp disk” | Vòng đời và chi phí sai | Quản lý NAS mount/permissions riêng |
| “Retry event là exactly-once” | Giao dịch trùng | DB uniqueness/idempotency/outbox |
| “Function chỉ trả tiền khi gọi, không phí khác” | NAT/EIP/provisioned/RDS vẫn tính phí | FinOps toàn kiến trúc |

## 29. Câu hỏi tự kiểm tra

**1. Vì sao function mặc định không gọi được RDS private cùng account?** Vì function không mặc định gắn vào VPC khách hàng; phải bật VPC Access.

**2. VPC Access và VPC-only invocation khác nhau thế nào?** Một kiểm soát egress function→VPC; một giới hạn nguồn invoke tới function.

**3. RDS cùng VPC có cần NAT Internet không?** Không; dùng private endpoint, SG và whitelist.

**4. RDS whitelist nên cho địa chỉ nào?** CIDR của các FC vSwitch thực sự cần truy cập, không `0.0.0.0/0`.

**5. Có thể chỉ dùng SG mà không cần password/TLS?** Không; connectivity, auth và mã hóa là các lớp độc lập.

**6. Vì sao function bật VPC vẫn gọi được public API?** Vì default FC Internet NIC có thể bật hoặc VPC có NAT/route phù hợp.

**7. Muốn static public IP thì làm gì?** NAT Gateway + EIP/SNAT, tắt default public NIC theo docs.

**8. 403 AccessDenied có luôn là thiếu RAM role?** Không. Có thể do invocation bị VPC-bound hoặc quyền ENI/API; đọc error message.

**9. Vì sao socket probe pass chưa chứng minh query thành công?** Chưa xác minh TLS, database authentication và SQL grants.

**10. Scale-out có thể làm RDS lỗi thế nào?** Nhiều instances mở nhiều connections và SQL đồng thời, vượt DB capacity.

**11. Nhiều IP vSwitch có bảo đảm không bị throttling?** Không; còn FC concurrency quotas, backend limits và network constraints.

**12. Vì sao khuyến nghị hai vSwitch?** Giảm rủi ro thiếu IP hoặc AZ lỗi; vẫn cần whitelist/route cả hai.

**13. OSS SDK có bắt buộc FC VPC access?** Không nhất thiết; phụ thuộc endpoint và function role. NAS/RDS private thường cần VPC.

**14. NAS khác `/tmp` function thế nào?** NAS có mount target, shared file storage và vòng đời riêng; `/tmp` là temporary disk theo runtime.

**15. FC và database khác VPC phải làm gì?** Thiết kế private connectivity hai chiều có route/SG/DNS, hoặc public EIP được phê duyệt nếu không có đường private.

## 30. Tài liệu chính thức Alibaba Cloud

Các tài liệu dưới đây được đối chiếu theo phiên bản trong **năm 2026**. Tên menu, AZ, quota, API và billing có thể thay đổi; triển khai production phải kiểm tra Region/edition/SDK thật:

1. [Function Compute – Configure network settings](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings) – VPC/Internet egress, ingress VPC binding, vSwitch/SG và lỗi mạng; cập nhật 15/10/2026.
2. [Function Compute – Access private VPC resources](https://www.alibabacloud.com/help/en/functioncompute/how-to-access-private-vpc-resources-within-a-function) – bật VPC và quy hoạch IP.
3. [Function Compute – How does FC access RDS?](https://www.alibabacloud.com/help/en/functioncompute/how-does-function-compute-access-rds-1) – RDS private endpoint, whitelist, credentials.
4. [Function Compute – Database IP whitelist configuration](https://www.alibabacloud.com/help/en/functioncompute/how-to-configure-an-ip-address-whitelist-when-i-access-a-database) – whitelist theo FC vSwitch CIDR; cập nhật 21/09/2026.
5. [Function Compute – Access Tair/Redis](https://www.alibabacloud.com/help/en/functioncompute/access-redis-example) – private Redis endpoint, IP whitelist và quyền.
6. [Function Compute – VPC Internet access options](https://www.alibabacloud.com/help/en/functioncompute/how-do-functions-in-a-vpc-access-the-internet-1) – Internet mặc định và NAT.
7. [Function Compute – Configure static public IP](https://www.alibabacloud.com/help/en/functioncompute/configure-static-public-ip-addresses) – NAT Gateway/EIP/SNAT.
8. [Function Compute – Service-linked role](https://www.alibabacloud.com/help/en/functioncompute/service-linked-role-of-function-compute) – `AliyunServiceRoleForFC`, ENI và VPC permissions.
9. [Function Compute – Use a function role](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services) – temporary STS credentials cho OSS/SLS/KMS.
10. [Function Compute API – VPCConfig](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-vpcconfig) – `vpcId`, `vSwitchIds`, `securityGroupId`, `role`.
11. [Function Compute – Troubleshoot database connection](https://www.alibabacloud.com/help/en/functioncompute/how-to-troubleshoot-database-access-failures) – 400/403/VPC/whitelist.
12. [Function Compute – Unsupported vSwitch zone](https://www.alibabacloud.com/help/en/functioncompute/vswitch-is-in-unsupported-zone) – AZ FC được hỗ trợ.
13. [Function Compute – Custom DNS](https://www.alibabacloud.com/help/en/functioncompute/configure-custom-dns-settings-for-functions) – DNS resolver, `/etc/resolv.conf`, giới hạn runtime.
14. [Function Compute – Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance) – giảm instance/IP, reuse DB connections.
15. [Function Compute – Function quotas](https://www.alibabacloud.com/help/en/functioncompute/overview-of-configuring-the-maximum-number-of-on-demand-instances) – bảo vệ RDS bằng giới hạn concurrency.
16. [Function Compute – Handle trigger bursts](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests) – instance concurrency và provisioned instances.
17. [Function Compute – Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage) – runtime/network/concurrency limits.
18. [Function Compute – Mount OSS file systems](https://www.alibabacloud.com/help/en/functioncompute/configure-an-oss-file-system-1) – internal/public OSS endpoints.
19. [File Storage NAS – Mount scenarios](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes) – NAS VPC mount target và permission group.
20. [Virtual Private Cloud – Private access to cloud services](https://www.alibabacloud.com/help/en/vpc/vpc-connection-to-cloud-service) – gateway endpoints và PrivateLink.

**Tổng kết:** để function dùng dữ liệu riêng trên Alibaba Cloud, không chỉ bật một ô **Access to VPC**. Cần bảo đảm **đúng VPC/vSwitch/AZ/SG/ENI role**, **đúng private endpoint + whitelist + database auth/TLS**, **đúng Internet/NAT settings**, cùng **concurrency budget, HA, secrets, audit, giám sát và rollback**. Hãy kiểm chứng theo chuỗi **DNS → TCP → TLS → auth → query → nghiệp vụ**, đồng thời xác minh rằng khi function tăng tải, dữ liệu và chi phí vẫn ở trong giới hạn dự kiến.
