# Thiết kế lớp public, private và cô lập dữ liệu trên Alibaba Cloud

> **Chương:** Nền tảng mạng VPC
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Người học thực hành thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

Khi triển khai một API Spring Boot, trình duyệt khách hàng cần gửi HTTPS đến ứng dụng; ứng dụng cần truy cập RDS và đọc/ghi object trên OSS; máy chủ có thể cần tải bản cập nhật hoặc gọi một API ngoài Internet. **Không phải thành phần nào cũng cần địa chỉ công khai.** Thiết kế mạng tốt xác định điểm vào Internet, đường đi nội bộ, nơi lưu dữ liệu, và cách chặn những luồng không nằm trong yêu cầu.

Bài này xây dựng kiến trúc **public (ingress) → private (application) → data (cô lập dữ liệu)** trên Alibaba Cloud VPC. Trọng tâm là phân lớp và kiểm chứng kết nối thực tế, bởi tên vSwitch `public` hoặc `private` không tự nó tạo ranh giới bảo mật.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích VPC, vSwitch, CIDR, Availability Zone (AZ), route table, Security Group và Network ACL.
2. Phân biệt hướng lưu lượng *Internet vào* với hướng *tài nguyên trong VPC ra Internet*.
3. Quy hoạch hai AZ với vSwitch cho ingress, app và dữ liệu, không có CIDR chồng lấn.
4. Chọn Internet-facing ALB, EIP, Internet NAT Gateway, IPv4 Gateway và VPC endpoint đúng mục đích.
5. Cấu hình chính sách nguồn–đích–cổng cho ALB → ECS → RDS và truy cập OSS.
6. Nêu lý do mạng con dữ liệu còn cần IP whitelist, RAM/bucket policy và kiểm soát danh tính.
7. Kiểm thử **ALLOW** và **DENY**, xác định nguyên nhân khi kết nối thất bại và theo dõi chi phí vận hành.

## 2. Bắt đầu từ lưu lượng và yêu cầu bảo vệ

Giả sử hệ thống có API Spring Boot ở ECS, RDS MySQL lưu giao dịch, OSS lưu hình ảnh và ALB phục vụ lưu lượng web:

| Nguồn | Đích | Cổng/giao thức | Yêu cầu |
|---|---|---|---|
| Khách hàng Internet | ALB | HTTPS/443 | **Cho phép** |
| ALB | ECS API | TCP/8080 qua mạng nội bộ | **Cho phép** từ backend source hợp lệ |
| Internet | ECS API trực tiếp | TCP/8080 hoặc SSH/22 | **Từ chối** |
| ECS API | RDS MySQL | TCP/3306 qua internal endpoint | **Cho phép** từ nguồn ứng dụng hợp lệ |
| Internet | RDS | TCP/3306 | **Từ chối**, không cấp public endpoint |
| ECS API | OSS | HTTPS bằng private/internal endpoint | **Cho phép** theo RAM và bucket policy |
| RAM principal không được cấp quyền | Bucket OSS private | `GetObject` | **Từ chối** |
| ECS API | API bên ngoài, nếu cần | HTTPS/443 qua SNAT | **Cho phép outbound có kiểm soát** |
| ECS khác không thuộc nhóm ứng dụng | RDS | TCP/3306 | **Từ chối** |
| Nhân viên vận hành | ECS | Kênh quản trị riêng | Chỉ qua cách quản trị được ủy quyền |

Có bốn lớp cần xét riêng: **địa chỉ và route**, **lọc lưu lượng**, **xác thực danh tính**, **quyền trên dữ liệu**. Một ECS chỉ có IP `10.x.x.x` không đồng nghĩa nó không thể ra Internet; một RDS có private endpoint cũng không đương nhiên từ chối mọi máy trong VPC. Cả hai đều phụ thuộc các kiểm soát bổ sung.

## 3. Khái niệm cốt lõi của Alibaba Cloud VPC

### 3.1. VPC, vSwitch và Local route

- **VPC:** mạng ảo cô lập theo **Region**, có dải địa chỉ mạng riêng, vRouter, các vSwitch và bảng định tuyến.
- **vSwitch:** một subnet thuộc **một AZ** của VPC. ECS và tài nguyên hỗ trợ có địa chỉ IP riêng được cấp trong vSwitch.
- **Route table:** quyết định next hop tới một CIDR đích; mỗi vSwitch gắn với một route table. System route table tạo sẵn cho VPC, có thể dùng thêm custom route table để khác biệt đường đi.
- **Local route:** tuyến hệ thống giúp những vSwitch thuộc cùng VPC trao đổi lưu lượng riêng khi các cơ chế kiểm soát khác cho phép.
- **Security Group (SG):** firewall ảo gắn ECS/ENI được hỗ trợ, kiểm tra inbound/outbound; **stateful**.
- **Network ACL (NACL):** kiểm soát mạng ở mức vSwitch với phạm vi ENI được hỗ trợ; **stateless**.

**Hệ quả quan trọng:** đặt ECS app ở `vsw-app` và RDS ở `vsw-data` **không tự động chặn** app hoặc những máy khác trong VPC kết nối đến data. Các Local route vẫn tồn tại. Cần cấu hình whitelist RDS, SG, ACL (nếu có tác dụng trên đúng tài nguyên) và quyền truy cập dữ liệu.

### 3.2. Khi nào một vSwitch được xem là public/private?

Với Alibaba Cloud, `public`/`private` thường mô tả **mục đích và kết nối thực tế** của phân đoạn:

- Tài nguyên có public IP/EIP hoặc Internet-facing endpoint hay không?
- Route table có đường đến Internet, NAT hay IPv4 Gateway không?
- SG, NACL, listener và chính sách dịch vụ có mở cho Internet không?
- Có IPv6 public, DNAT, proxy, VPN hoặc kết nối ngoài VPC khác không?

Trong mô hình dùng **IPv4 Gateway**, tài liệu Alibaba Cloud định nghĩa *public vSwitch* có tuyến `0.0.0.0/0` đến IPv4 Gateway; *private vSwitch* không có tuyến như vậy. Tài nguyên private cần outbound có thể có route tới Internet NAT Gateway. Mô hình này **không đồng nghĩa** mọi VPC đều đã bật IPv4 Gateway: ở các cấu hình khác, cách kết nối bằng EIP/public endpoint có thể khác.

Không đổi route hoặc bật IPv4 Gateway trong VPC đang phục vụ người dùng khi chưa đánh giá kỹ: kích hoạt gateway làm thay đổi chế độ truy cập Internet và có thể gây mất kết nối nếu cấu hình không phù hợp.

**Đừng phân loại chỉ bằng tên.** Một ECS ở `vsw-private` nhưng có EIP, inbound mở rộng và đường công khai hợp lệ vẫn có thể bị truy cập trực tiếp. Một ECS không có EIP nhưng có SNAT được phép có thể **tự kết nối ra ngoài** mà không nhận các kết nối do Internet khởi tạo.

## 4. Kiến trúc ba lớp cho ứng dụng Spring Boot

```mermaid
flowchart TB
    Client["Khách hàng Internet"] -->|"HTTPS :443"| ALB["Internet-facing ALB\nPublic ingress"]
    ALB -->|"TCP :8080 private"| AppA["ECS API Zone A\nPrivate application"]
    ALB -->|"TCP :8080 private"| AppB["ECS API Zone B\nPrivate application"]
    AppA -->|"TCP :3306 internal"| DB["RDS MySQL HA\nPrivate endpoint + IP whitelist"]
    AppB -->|"TCP :3306 internal"| DB
    AppA -->|"HTTPS + RAM role"| OSS["OSS bucket private\nInternal/gateway endpoint"]
    AppB -->|"HTTPS + RAM role"| OSS
    AppA -->|"Outbound nếu cần"| NAT["Internet NAT Gateway\nSNAT + EIP"]
    AppB -->|"Outbound nếu cần"| NAT
    NAT -->|"HTTPS"| External["API bên ngoài"]
    Admin["Quản trị viên"] -.->|"VPN hoặc kênh được ủy quyền"| Manage["Kênh quản trị riêng"]
    Manage -.-> AppA
    Manage -.-> AppB
```

Mô hình có các ranh giới:

| Lớp | Thành phần | Quy tắc |
|---|---|---|
| **Public ingress** | Internet-facing ALB, HTTPS listener, chứng chỉ TLS | Chỉ tiếp nhận những cổng/dịch vụ công khai được duyệt |
| **Private application** | ECS/ACK workload ở các vSwitch riêng | Không gắn EIP từng backend; nhận từ ALB, giao tiếp dữ liệu nội bộ |
| **Data** | RDS trong VPC, OSS bucket private qua endpoint | Không có public RDS endpoint; dữ liệu kiểm soát theo IP, danh tính và policy |
| **Management** | VPN/bastion/giải pháp quản trị được hỗ trợ | IAM/RAM, MFA, audit; không mở SSH công khai cho mọi ECS |

ALB được lựa chọn vì ứng dụng có lưu lượng HTTP(S) công khai; nếu workload thuần TCP hoặc chỉ phục vụ nội bộ, xem xét NLB hoặc internal-facing load balancer phù hợp. Nếu dùng container hoặc serverless, thay ECS bằng cơ chế kết nối VPC mà ACK, SAE hoặc Function Compute hỗ trợ.

### 4.1. Phân bổ CIDR và hai AZ

Ví dụ quy hoạch VPC `10.42.0.0/16`:

| AZ | Mục đích | Tên vSwitch | CIDR | Ví dụ tài nguyên |
|---|---|---|---|---|
| Zone A | Public ingress | `vsw-ingress-a` | `10.42.0.0/24` | ALB zone attachment |
| Zone B | Public ingress | `vsw-ingress-b` | `10.42.1.0/24` | ALB zone attachment |
| Zone A | Application | `vsw-app-a` | `10.42.10.0/24` | ECS API A |
| Zone B | Application | `vsw-app-b` | `10.42.11.0/24` | ECS API B |
| Zone A | Data | `vsw-data-a` | `10.42.20.0/24` | Tài nguyên dữ liệu được hỗ trợ |
| Zone B | Data | `vsw-data-b` | `10.42.21.0/24` | Phương án data HA phù hợp |
| Tùy chọn | Management | `vsw-mgmt` | `10.42.30.0/24` | Công cụ quản trị nội bộ |

Các dải trên minh họa, **không phải cấu hình mặc định**. Trước khi tạo phải xác nhận không trùng CIDR của VPC khác, IDC/on-prem, VPN, CEN/Transit Router và đủ IP cho mở rộng. Với ACK, tính nhu cầu IP của worker, Pod, ENI và quy trình rolling update, không áp dụng `/24` máy móc.

VPC là tài nguyên cấp Region, vSwitch là tài nguyên cấp Zone. Hai Zone giảm phụ thuộc sự cố một Zone nhưng **không tự động** làm RDS hay backend có HA: còn cần cấu hình sản phẩm, health check, số lượng instance, replication và failover.

## 5. Route table: phân biệt đường vào và đường ra

### 5.1. Các loại tuyến thường gặp

| Route đích | Next hop | Công dụng |
|---|---|---|
| CIDR các vSwitch thuộc VPC | `Local` (system route) | Giao tiếp nội bộ giữa subnet |
| `0.0.0.0/0` | Internet NAT Gateway | Outbound qua SNAT cho phân đoạn được cấu hình |
| `0.0.0.0/0` | IPv4 Gateway (khi dùng tính năng này) | Truy cập Internet theo phương án public vSwitch |
| CIDR mạng on-prem hoặc VPC khác | VPN/peering/Transit Router tùy kiến trúc | Kết nối riêng/hybrid đa mạng |
| Prefix đích dịch vụ cloud được hỗ trợ | VPC gateway endpoint / tuyến dịch vụ | Truy cập OSS hoặc dịch vụ private theo tính năng |

**Mỗi vSwitch chỉ gắn một route table tại một thời điểm**, nhưng nhiều vSwitch có thể dùng chung một bảng. Để app và data có default route khác nhau, gắn custom route table riêng cho từng nhóm.

### 5.2. Ví dụ route table theo lớp

| Route table | vSwitch sử dụng | Default route ví dụ | Ý định |
|---|---|---|---|
| `rt-ingress` | `vsw-ingress-a/b` | Đến IPv4 Gateway **nếu thiết kế bật IPv4 Gateway** | Internet-facing ingress |
| `rt-app` | `vsw-app-a/b` | Đến Internet NAT Gateway **nếu cần gọi Internet** | Application outbound qua SNAT |
| `rt-data` | `vsw-data-a/b` | **Không cấp** default route ra Internet | Không tạo outbound công khai không cần thiết |
| `rt-mgmt` | `vsw-mgmt` | VPN/NAT/đường riêng theo quy định | Quản trị có kiểm soát |

Bảng trên là **mẫu kiến trúc**, cần điều chỉnh theo cách EIP/ALB/IPv4 Gateway hoạt động ở tài khoản và Region thực tế. Trường hợp không bật IPv4 Gateway, không thêm tuyến tới một gateway không tồn tại. Khi tự thay đổi route `0.0.0.0/0` của system route table, tất cả vSwitch đang gắn bảng đó có thể bị ảnh hưởng.

**Không có default route tới Internet chưa đủ cô lập data**: Local route giữa vSwitch vẫn tồn tại, vì thế cần thêm chính sách trên dịch vụ dữ liệu.

## 6. Lớp public: thiết kế Internet-facing ALB

Để khách hàng truy cập API:

1. Tạo **Internet-facing ALB** tại Region phù hợp, chọn hai Zone/vSwitch được hỗ trợ.
2. Tạo listener **HTTPS/443**, cấu hình chứng chỉ TLS hợp lệ cho hostname.
3. Tạo server group nhận backend ECS ở private IP và cổng `8080`.
4. Cấu hình health check đến endpoint thích hợp, ví dụ `/actuator/health/readiness` (điều chỉnh theo Spring Boot Actuator, quyền truy cập và logic health thực tế).
5. Cho phép ALB kết nối đến backend qua SG/ACL thích hợp, kiểm tra đúng source IP hoặc khả năng tham chiếu SG của ALB.
6. Bật logging/giám sát và bảo vệ ứng dụng (xác thực, WAF, rate limiting) theo nhu cầu.

**Internet-facing ALB** có khả năng truy cập công khai và nội bộ; **internal-facing ALB** chỉ truy cập qua mạng riêng. ALB loại public có thể phát sinh phí instance, LCU, EIP và traffic Internet. Backend ECS không cần EIP để phục vụ request do ALB chuyển tiếp.

Với backend API, không mở `0.0.0.0/0:8080` chỉ vì ALB health check đang lỗi. Trước tiên xác định phương thức ALB gửi request đến backend và chỉnh đúng SG/ACL/port.

## 7. Lớp private: outbound qua Internet NAT Gateway

Private ECS đôi khi cần tải bản cập nhật hoặc gọi API đối tác bên ngoài. **Internet NAT Gateway với SNAT** cho phép các nguồn private chia sẻ một hoặc nhiều EIP cho outbound.

Các bước logic:

1. Tạo Internet NAT Gateway và gắn EIP theo khả năng/quy mô cần thiết.
2. Tạo **SNAT entry** khớp vSwitch hoặc ECS nguồn, ví dụ hai CIDR `10.42.10.0/24` và `10.42.11.0/24`.
3. Với custom `rt-app`, tạo route `0.0.0.0/0`, next hop là NAT Gateway. Với system route table, kiểm tra cơ chế tự thêm route và trạng thái hiện có.
4. Kiểm SG outbound cho HTTPS hoặc những đích đã được duyệt.
5. Từ ECS API, kiểm tra egress IP; thông thường sẽ thấy EIP của NAT.
6. Không tự tạo SNAT cho `vsw-data-a/b` nếu data tier không cần Internet.

**Hai điều kiện đều cần:** route trỏ NAT và SNAT entry khớp nguồn. Nếu tạo thêm vSwitch mới, SNAT entry có thể **không tự động** bao phủ vSwitch đó, khiến route tồn tại mà ECS vẫn không kết nối được.

**SNAT khác DNAT:** SNAT xử lý kết nối **khởi tạo từ bên trong ra ngoài**. Nó không tự mở đường để Internet chủ động kết nối vào ECS. DNAT là ánh xạ inbound khác, chỉ tạo khi thật sự cần và có phê duyệt kỹ thuật. Với HTTP(S) ứng dụng, ưu tiên ALB làm ingress.

Khi sử dụng cùng **IPv4 Gateway**, NAT cần cấu hình tương thích (ví dụ mode NAT theo tài liệu sản phẩm) và route private phải dẫn đúng đến NAT. Không bật IPv4 Gateway trên VPC đang chạy mà chưa kiểm thử ảnh hưởng tới toàn bộ đường vào/ra.

## 8. Security Group và Network ACL: hai phạm vi khác nhau

### 8.1. Security Group cho ECS ứng dụng

Security Group (**stateful**) bảo vệ các ECS/ENI được hỗ trợ. Khi một phiên được cho phép đi vào ECS, phản hồi trong phiên được xử lý theo trạng thái kết nối.

| Đối tượng | Chiều | Protocol/port | Nguồn hoặc đích dự kiến | Mục tiêu |
|---|---|---|---|---|
| ALB | Inbound | TCP/443 | Internet đến listener | Cho phép |
| `sg-app-api` | Inbound | TCP/8080 | Nguồn backend của ALB được xác nhận theo sản phẩm | Cho phép |
| `sg-app-api` | Inbound | TCP/8080 | Các nguồn khác | Không cấp rule |
| `sg-app-api` | Inbound | TCP/22 hoặc 3389 | Internet | Không cấp rule |
| `sg-app-api` | Outbound | TCP/3306 | RDS internal endpoint/IP phù hợp | Cho phép |
| `sg-app-api` | Outbound | TCP/443 | OSS endpoint hoặc API được duyệt | Cho phép theo yêu cầu |
| `sg-app-api` | Outbound | Không liên quan nhiệm vụ | Những đích khác | Giới hạn nếu policy cho phép |

Nguồn backend của ALB phải được xác nhận theo loại ALB, cấu hình chuyển tiếp và hỗ trợ security-group reference tại Region. Không suy đoán rằng source IP luôn là vSwitch của ALB hoặc IP khách hàng. Kiểm tra log/flow nếu cần.

Nếu SG đang có một rule outbound `0.0.0.0/0` rộng từ trước, **thêm allow hẹp không thu hồi allow rộng**. Rà soát các rule hiện có và các SG cùng gắn trên tài nguyên.

### 8.2. Network ACL ở mức vSwitch

Network ACL (**stateless**) áp dụng cho ENI nằm trong vSwitch theo phạm vi dịch vụ hỗ trợ, dùng rule ingress/egress có thứ tự ưu tiên. Phải cho phép cả **request và return traffic**; ví dụ TCP/8080 inbound có thể cần rule outbound tới dải cổng tạm thời (*ephemeral ports*) của client. ACL sai chiều trả lời làm kết nối timeout dù SG đã cho phép.

| Khác biệt | Security Group | Network ACL |
|---|---|---|
| Phạm vi | ECS/ENI hỗ trợ | ENI ở vSwitch liên kết |
| Stateful | Có | Không |
| Lưu lượng trả lời | Xử lý theo state | Cần rule phù hợp chiều ngược |
| Mục đích | Kiểm soát chi tiết workload | Guardrail ở phân đoạn |
| Cần lưu ý | Rule Allow/Deny và nhiều SG | Ưu tiên, chiều, cổng phản hồi, phạm vi ENI |

**Hạn chế quan trọng của NACL:** theo Alibaba Cloud, tính năng không kiểm soát trực tiếp **RDS và CLB**, vì các tài nguyên này không dùng ENI thuộc phạm vi NACL nói trên. NACL cũng không chặn traffic giữa các ECS trong cùng vSwitch theo cách một firewall giữa mọi máy có thể làm. Với RDS, dùng **IP whitelist/VPC** của dịch vụ và xác thực database.

## 9. Lớp dữ liệu RDS: private endpoint, IP whitelist, tài khoản SQL

Để RDS MySQL chỉ phục vụ ứng dụng:

1. Chọn RDS chạy trong VPC phù hợp, vSwitch/Zone theo khả năng engine; chọn phương án HA khi cần.
2. Dùng **internal endpoint** của RDS; không tạo public endpoint nếu không có yêu cầu sử dụng rõ ràng.
3. Tại **IP whitelist**, chỉ cấp IP riêng của ECS API hoặc CIDR nguồn ứng dụng thật sự cần, ví dụ `10.42.10.0/24`, `10.42.11.0/24` trong lab.
4. Khi hệ thống có ít máy với IP ổn định, có thể dùng tập IP cụ thể để thu hẹp thay vì toàn CIDR.
5. Dùng database user ít quyền, TLS, quản lý secret và rotation theo khả năng dịch vụ.
6. Với job migration, cấp đường đi và whitelist tạm thời cho danh tính/tài nguyên có nhiệm vụ, sau đó thu hồi.

Ví dụ cấu hình Spring Boot dưới đây để lại **placeholder**, không đưa mật khẩu thật vào file:

```yaml
spring:
  datasource:
    url: jdbc:mysql://<rds-internal-host>:3306/appdb?useSSL=true
    username: <USERNAME_FROM_SECRET_STORE>
    password: <PASSWORD_FROM_SECRET_STORE>
```

Trong triển khai thật, đọc các giá trị nhạy cảm từ secret manager hoặc biến môi trường bảo vệ và cấu hình xác minh TLS theo JDBC driver/certificate của RDS. **Whitelist không thay thế quyền SQL** và không cho phép tự động tạo kết nối từ nguồn không có route.

Một kết nối TCP tới RDS thành công nhưng đăng nhập SQL bị từ chối là vấn đề **xác thực/quyền database**; lỗi timeout thường cần điều tra DNS, route, IP whitelist và chính sách mạng trước. Không mở whitelist `0.0.0.0/0` để “sửa nhanh”.

## 10. OSS: dữ liệu ở dịch vụ độc lập, không đặt trong vSwitch

**OSS bucket không nằm trong một vSwitch như ECS.** Bucket có Region, endpoint và hệ thống ACL/RAM/bucket policy. Khi ứng dụng đọc/ghi OSS, cần bảo vệ **đường mạng** và **quyền dữ liệu**:

1. Đặt bucket ACL là **private**, không mở anonymous/public read ngoài nhu cầu đã xét duyệt.
2. Cấp quyền cho ứng dụng qua **RAM role** và credentials tạm thời, không dùng AccessKey của tài khoản chủ.
3. Với ECS ở cùng Region, dùng **OSS internal endpoint** nếu phù hợp, xác minh DNS thực sự phân giải đường internal.
4. Ở Region hỗ trợ, có thể dùng **VPC gateway endpoint cho OSS**. Gateway endpoint thêm route đến tiền tố dịch vụ vào các route table đã chọn và cho phép giới hạn bằng endpoint policy.
5. Khi cần chỉ cho phép nguồn từ một VPC, cấu hình **bucket policy** với điều kiện `acs:SourceVpc` và kiểm thử từ cả nguồn hợp lệ lẫn nguồn phải bị chặn.
6. Lưu ý explicit Deny trong bucket policy có thể ảnh hưởng tới cả chủ bucket và các job backup/cross-account; thử trước trên bucket lab.
7. Sử dụng HTTPS, mã hóa dữ liệu lưu trữ, logging và phân quyền object/prefix đúng nhu cầu.

**Không có NAT không đồng nghĩa không truy cập được OSS.** Alibaba Cloud có đường private tới các dịch vụ cloud, internal endpoint và gateway endpoint. Gateway endpoint hiện được hỗ trợ cho OSS ở các Region nhất định; hãy kiểm tra Region trước khi thiết kế phụ thuộc vào nó.

### 10.1. Ví dụ RAM policy đọc ảnh trên OSS

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:demo-app-private-data"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-app-private-data/images/*"
    }
  ]
}
```

Ví dụ trên cho phép liệt kê object ở bucket mẫu và chỉ đọc object thuộc `images/`. **Giới hạn `GetObject` theo prefix không có nghĩa đã giới hạn `ListObjects` theo cùng prefix**; nếu cần, bổ sung condition thích hợp theo tài liệu OSS. Policy không tự hạn chế nguồn VPC, vì vậy vẫn cần bucket/endpoint policy cho yêu cầu nguồn mạng.

Khi OSS console hiển thị `AccessDenied` trong khi SDK đọc được object, có thể console thiếu quyền API hỗ trợ hiển thị bucket; tìm action cụ thể trước khi mở `oss:*`.

## 11. Quy trình triển khai lab ba lớp

**Chuẩn bị:** một Region và tài khoản Alibaba Cloud được phép dùng, RAM identity có quyền phù hợp, VPC mới `10.42.0.0/16` (nếu không xung đột mạng), chi phí lab được phê duyệt, máy client để thử từ bên ngoài và một hoặc hai ECS để thử bên trong.

### Bước 1 — Tạo VPC và vSwitch

1. Mở **VPC console → VPCs → Create VPC**.
2. Đặt tên `vpc-app-lab` và CIDR `10.42.0.0/16`; ghi lại Region, VPC ID.
3. Tạo sáu vSwitch theo bảng ở mục 4.1; xác nhận AZ, CIDR, số IP có thể cấp.
4. Gắn tag lab và thiết lập cách dọn tài nguyên sau khi thực hành để tránh chi phí kéo dài.
5. Chưa cấp EIP cho các ECS ứng dụng hoặc RDS.

### Bước 2 — Tạo route table và NAT khi cần

1. Kiểm **system route table** và những `Local routes` tự động của VPC.
2. Tạo custom `rt-app`, `rt-data` nếu cần đường ra khác nhau; liên kết đúng vSwitch.
3. Không thêm default Internet route ở `rt-data`.
4. Nếu cần outbound, tạo Internet NAT Gateway + EIP, cấu hình SNAT cho hai vSwitch app, route `0.0.0.0/0` từ `rt-app` đến NAT.
5. Trước khi đụng IPv4 Gateway, xác nhận kiến trúc cần tính năng này và tác động tới mọi route/public endpoint hiện hữu.

### Bước 3 — Tạo ECS private và ALB công khai

1. Tạo hai ECS trong `vsw-app-a/b`, không cấp EIP/public IP trực tiếp.
2. Gắn `sg-app-api` và triển khai ứng dụng HTTP trên `8080`.
3. Tạo Internet-facing ALB với hai Zone được hỗ trợ, server group chứa ECS private.
4. Cấu hình HTTPS listener, TLS và health check.
5. Cho phép backend source thực tế của ALB tới TCP/8080; kiểm tra backend healthy.
6. Dùng kênh quản trị riêng thay vì mở SSH Internet.

### Bước 4 — Tạo data và giới hạn nguồn

1. Tạo RDS trong VPC, dùng internal endpoint và whitelist chỉ nguồn app.
2. Tạo bucket OSS private, cấp RAM role cho workload, đặt policy đủ quyền theo tài nguyên.
3. Cấu hình SDK/ứng dụng dùng OSS internal endpoint hoặc gateway endpoint theo Region và nhu cầu.
4. Không đưa mật khẩu database, AccessKey hoặc STS token vào `application.yml`, Git hay log.

### Bước 5 — Thiết lập giám sát và tính sẵn sàng

1. Theo dõi ALB listener/backend health, log truy cập API và chỉ số ECS.
2. Theo dõi NAT/EIP, kết nối RDS và các mã lỗi OSS trong CloudMonitor hoặc công cụ phù hợp.
3. Dùng ActionTrail cho thay đổi cấu hình tài nguyên; cân nhắc VPC Flow Logs cho các ENI/vSwitch được hỗ trợ.
4. Cấu hình RDS HA và backend multi-AZ theo yêu cầu SLA; **hai vSwitch data không tự tạo HA cho DB**.
5. Ghi nhận chi phí ALB, EIP, NAT, RDS, log và lưu lượng truyền giữa Zone/Region nếu có.

## 12. Ma trận kiểm chứng đường đi thật

Một kiến trúc đúng chỉ khi kiểm thử được cả **những hành động hợp lệ** và **những truy cập bị từ chối**.

| Ca | Nguồn | Đích/hành động | Kết quả mong đợi |
|---|---|---|---|
| T1 | Internet | ALB HTTPS/443 | **ALLOW** |
| T2 | Internet | IP riêng/cổng 8080 ECS API | **DENY** hoặc không có đường public |
| T3 | ALB | ECS API TCP/8080 và health check | **ALLOW**, backend healthy |
| T4 | ECS API | RDS internal endpoint TCP/3306 | **ALLOW** |
| T5 | ECS lab khác không nằm trong whitelist | RDS TCP/3306 | **DENY**/timeout |
| T6 | Internet | Public RDS endpoint | Không tồn tại/không cấp, **DENY** |
| T7 | ECS API có RAM role | `GetObject` OSS được cấp | **ALLOW** |
| T8 | Principal khác không được cấp quyền | `GetObject` bucket private | **DENY** |
| T9 | ECS app | HTTPS API ngoài bằng SNAT | **ALLOW** nếu thiết kế cho phép |
| T10 | ECS data không có public IP/route egress | Kết nối Internet bên ngoài | **DENY** |
| T11 | Internet | SSH/22 trên ECS API | **DENY** |
| T12 | Backend Zone A lỗi được mô phỏng trong lab | ALB tiếp tục tới Zone B | **PASS** nếu cấu hình HA và health check đầy đủ |

Dùng nguồn thử độc lập và nêu rõ điều kiện. Với T10 phải chắc chắn máy thử không có tuyến khác, EIP, proxy hoặc đường IPv6 công khai. T12 chỉ thử trên lab có quyền thao tác và có phương án khôi phục.

### 12.1. Lệnh kiểm tra từ ECS Linux

```bash
# Xem IP riêng và route trên ECS
ip -brief address
ip route

# Kiểm phân giải DNS RDS internal endpoint
getent hosts <rds-internal-host>

# Kiểm TCP đến RDS, chưa xác thực SQL
nc -vz -w 3 <rds-internal-host> 3306

# Kiểm API nội bộ theo endpoint thực tế
curl --connect-timeout 5 -I http://<app-private-ip>:8080/actuator/health/readiness

# Chỉ chạy nếu subnet được thiết kế outbound Internet qua NAT
curl --connect-timeout 5 https://ifconfig.me
```

Đọc kết quả theo lớp:

- DNS trả IP không chứng minh TCP sẽ thông.
- `nc` thành công không chứng minh đăng nhập MySQL thành công.
- HTTP 401/403 là phản hồi quyền ứng dụng, khác với timeout TCP.
- `curl ifconfig.me` khi egress bằng SNAT thường trả về EIP của NAT; chỉ chạy ở môi trường được phép outbound.
- Không cần thử kết nối trực tiếp đến IP `10.42.x.x` từ Internet nếu VPC không có đường công khai tương ứng.

### 12.2. Mẫu báo cáo lab

```text
VPC / CIDR: vpc-app-lab / 10.42.0.0/16
Ingress: Internet-facing ALB / HTTPS 443
App: vsw-app-a + vsw-app-b / ECS không gắn EIP
Data: RDS private + whitelist app / OSS private + RAM role
NAT: SNAT chỉ cho app nếu cần
T1/T2/T3/T4: ALLOW / DENY / ALLOW / ALLOW
T5/T6/T7/T8: DENY / DENY / ALLOW / DENY
T9/T10/T11: Theo thiết kế / DENY / DENY
T12: PASS nếu đã thử phương án HA
Sai lệch: nguồn → đích:port, route, SG/NACL, whitelist, policy, log
```

Không lưu mật khẩu, mã MFA, token STS, AccessKey, thông tin cá nhân hay dữ liệu khách hàng trong biên bản.

## 13. Sửa lỗi theo lớp thay vì mở hết quyền

| Triệu chứng | Nguyên nhân cần loại trừ |
|---|---|
| DNS website không vào ALB | Bản ghi DNS, hostname, listener, chứng chỉ, bảo vệ layer 7 |
| ALB trả `502/503` | Backend unhealthy, sai port, SG/ACL, API lỗi, health check |
| ECS private không ra Internet | Thiếu `0.0.0.0/0` → NAT, thiếu SNAT entry cho vSwitch mới, SG outbound |
| NAT hoạt động nhưng ECS bị truy cập công khai | EIP/DNAT hay đường public khác tồn tại, không phải SNAT tự tạo inbound |
| App timeout khi kết nối RDS | Sai internal endpoint/Region/VPC, IP whitelist, DNS hoặc route |
| Đã mở NACL nhưng RDS vẫn kết nối được | NACL không trực tiếp kiểm soát RDS; kiểm IP whitelist của dịch vụ |
| OSS `AccessDenied` | RAM role, bucket/endpoint policy, explicit Deny, object ARN, SourceVpc |
| OSS gọi ra Internet dù app private | SDK đang dùng public endpoint, DNS hoặc Region chưa đúng |
| Kết nối đến VPC khác bị timeout | Chồng CIDR, thiếu route hai chiều, CEN/VPN/peering, SG |
| App có route nhưng TCP timeout | SG/NACL, NACL thiếu gói phản hồi, backend không lắng nghe |
| Zone B không nhận được traffic khi Zone A hỏng | Chỉ một backend, thiếu health check, thiếu tài nguyên/data HA |

**Phương pháp điều tra:** nguồn/đích/cổng → DNS/IP → route → Security Group/NACL → kiểm soát RDS/OSS/RAM → log ứng dụng. Mở `0.0.0.0/0` trong SG hoặc RDS whitelist để xử lý triệu chứng có thể tạo ra lỗ hổng lớn hơn lỗi ban đầu.

## 14. Những sai lầm thiết kế và chi phí

1. **Cho rằng đổi tên vSwitch thành private là đủ.** Phải kiểm route, EIP, ALB/DNAT, SG, ACL, IPv6 và endpoint.
2. **Cho rằng data subnet không có default route đã cô lập hết.** Local route trong VPC còn cho phép trao đổi; cần quyền truy cập ở tầng dữ liệu.
3. **Đặt cả backend và data trong một vSwitch.** Khó áp guardrail và khó phân vùng theo AZ; nhiều môi trường cần phân đoạn phù hợp hơn.
4. **Mở SSH/3389 trực tiếp đến ECS.** Tăng bề mặt Internet, khó truy vết; dùng kênh quản trị được bảo vệ bằng RAM/MFA.
5. **Nhầm tính stateful của SG với stateless của NACL.** Có thể vô tình chặn gói trả lời, làm backend timeout.
6. **Gắn EIP cho mọi backend.** Không cần khi có ALB và NAT; tăng bề mặt tấn công và có thể tăng chi phí.
7. **Bật policy OSS `Deny` quá rộng.** Có thể khóa cả luồng backup và thao tác quản trị; phải thử trên bucket lab trước.
8. **Đánh giá HA chỉ bằng việc tạo hai vSwitch.** Cần ít nhất hai backend hoạt động, RDS HA/failover và định tuyến phù hợp.
9. **Bỏ qua chi phí của public egress và đa AZ.** ALB, EIP, NAT, traffic, logging, sao lưu và dữ liệu xuyên AZ/Region đều có thể tạo phí.
10. **Không kiểm soát CIDR dài hạn.** VPC/IDC trùng CIDR khiến VPN/CEN/peering khó triển khai và có thể phải tái thiết kế mạng.

## 15. Bài tập tổng hợp

**Tình huống:** nhóm triển khai một API Spring Boot phục vụ Internet, lưu giao dịch trên RDS, ảnh trên OSS và đôi lúc gọi API thanh toán bên ngoài. Yêu cầu chịu được lỗi một ECS/Zone, giới hạn kết nối database và truy vết lưu lượng Internet.

**Nhiệm vụ:**

1. Vẽ sơ đồ **Internet → HTTPS ALB → ECS private → RDS private / OSS private**, cùng NAT cho outbound.
2. Quy hoạch CIDR trong VPC `10.42.0.0/16` cho hai AZ và ba lớp, giải thích các dải dự phòng.
3. Lập bảng route cho ingress/app/data, trình bày rõ mô hình có hay không dùng IPv4 Gateway.
4. Mô tả rule SG cho ECS và nếu dùng NACL, bao gồm cả đường trả lời.
5. Cho RDS private endpoint và whitelist chỉ CIDR nguồn app; tạo database user đủ quyền.
6. Cho OSS bucket private, RAM role đọc/ghi theo prefix và endpoint private phù hợp Region.
7. Thiết kế SNAT chỉ cho ECS cần Internet và phương án không cho data tier truy cập Internet.
8. Thực hiện ma trận T1–T12 trên lab được phép, giải thích mọi trường hợp khác mong đợi.
9. Nêu các điểm lỗi đơn lẻ, phương án đa AZ và bảng nguồn chi phí ALB/EIP/NAT/data/log.

**Sản phẩm nộp:** sơ đồ, bảng CIDR, route table, SG/NACL/whitelist, phân quyền OSS, ma trận ALLOW/DENY và danh sách kiểm soát chi phí. Che account ID và thông tin nhạy cảm khi chụp màn hình cấu hình.

**Tiêu chí đạt:** Internet chỉ vào ALB; ECS API không có public IP trực tiếp; RDS không mở public endpoint; OSS private và chỉ danh tính phù hợp truy cập; SNAT chỉ hỗ trợ outbound theo nhu cầu; ít nhất một ca deny được kiểm chứng trên từng tầng liên quan.

### Câu hỏi tự kiểm tra

1. **Hai vSwitch nằm trong cùng VPC, khác CIDR có tự chặn được nhau không?** Không. Các Local route vẫn tồn tại; cần SG, dịch vụ data và kiểm soát khác.
2. **ECS không có EIP nhưng dùng SNAT có thể ra Internet không?** Có, nếu route, SNAT entry và chính sách outbound phù hợp.
3. **SNAT có cho Internet gọi trực tiếp vào ECS không?** Không; cần ingress/public listener hoặc DNAT khác có chủ đích.
4. **Vì sao không dùng NACL của vSwitch làm firewall duy nhất cho RDS?** NACL áp dụng cho ENI thuộc phạm vi hỗ trợ, không trực tiếp cho RDS; phải dùng VPC/IP whitelist và quyền DB.
5. **OSS bucket thuộc vSwitch data nào?** Không thuộc vSwitch nào theo cách ECS; OSS là dịch vụ có endpoint, ACL và policy.
6. **Thiếu default route `0.0.0.0/0` thì data tier chắc chắn hoàn toàn cô lập?** Chưa. Local routes trong VPC và các đường private vẫn có thể cho truy cập.
7. **API đọc RDS được nhưng Internet không gọi được ứng dụng thì xem đâu?** DNS, ALB listener/health check, đường ALB → ECS và SG.
8. **Có NAT route nhưng API không ra Internet?** Có thể thiếu SNAT entry, SG outbound hoặc route table gắn sai vSwitch.

## 16. Tài liệu chính thức Alibaba Cloud

Các liên kết sau cung cấp chi tiết về chức năng và cấu hình theo Region/phiên bản. Đối chiếu chúng trước khi triển khai production:

1. [VPC — VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch): cấp Region/Zone và địa chỉ mạng.
2. [VPC — Plan networks](https://www.alibabacloud.com/help/en/vpc/vpc-network-planning): quy hoạch CIDR, private/public.
3. [VPC — VPC route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/): system/custom route, Local, IPv4 Gateway, NAT.
4. [VPC — Internet access for VPC resources](https://www.alibabacloud.com/help/en/vpc/public-network-access/): EIP và mô hình IPv4 Gateway.
5. [NAT Gateway — Use an Internet NAT gateway](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/use-internet-nat-gateway-for-public-network-access): cấu hình route và SNAT.
6. [VPC — Access control](https://www.alibabacloud.com/help/en/vpc/access-control): Security Group và NACL.
7. [VPC — Network ACL overview](https://www.alibabacloud.com/help/en/vpc/network-acl-overview): stateless rule, giới hạn tài nguyên/ENI.
8. [ALB — Change the network type](https://www.alibabacloud.com/help/en/slb/application-load-balancer/change-the-network-type-of-an-alb-instance): Internet-facing và internal-facing ALB.
9. [VPC — Private access to Alibaba Cloud services](https://www.alibabacloud.com/help/en/vpc/vpc-connection-to-cloud-service): OSS gateway endpoint và PrivateLink.
10. [OSS — Permissions and access control](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview): bucket private, RAM và bucket policy.
11. [OSS — Bucket policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy): điều kiện `acs:SourceVpc` và kiểm soát mạng.
12. [RDS — Network isolation](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/network-isolation): ví dụ cơ chế private endpoint và whitelist; xem tài liệu engine MySQL thực tế khi triển khai.

**Ghi nhớ:** Public/private là **kết quả của địa chỉ, route và chính sách kết nối**; vSwitch là đơn vị chia subnet, còn cô lập dữ liệu cần **RAM/DB permission và kiểm soát của chính dịch vụ**. Luôn kiểm tra cả đường Internet → ALB → app và app → RDS/OSS/NAT để xác nhận thiết kế ba lớp đã có hiệu lực.
