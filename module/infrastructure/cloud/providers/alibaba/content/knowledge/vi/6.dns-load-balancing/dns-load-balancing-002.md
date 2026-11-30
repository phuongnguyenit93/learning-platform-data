# PrivateZone và phân giải DNS trong mạng riêng trên Alibaba Cloud

> **Chương:** DNS và cân bằng tải
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Ngữ cảnh:** Xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless và tích hợp sự kiện; thiết kế hạ tầng an toàn, có khả năng mở rộng, quan sát được và kiểm soát chi phí.

Một dịch vụ Spring Boot trong VPC thường cần tìm ứng dụng nội bộ, RDS MySQL, một internal-facing ALB hoặc endpoint của hệ thống giám sát. Nếu mọi ứng dụng dùng địa chỉ IP cố định, mỗi lần thay ECS, failover cơ sở dữ liệu hoặc chuyển môi trường đều kéo theo thay đổi cấu hình. **Alibaba Cloud DNS PrivateZone** (trong giao diện mới thường gọi là **Private Zone / Private DNS**) cho phép quản lý tên miền chỉ được phân giải trong phạm vi mạng riêng được chọn.

Bài này giải thích từ cơ chế phân giải của VPC đến việc tạo **user-defined zone**, thêm DNS record, gán **effective scope** cho VPC, kiểm chứng kết quả từ ECS và tích hợp với mạng hybrid. Các ví dụ dùng domain thử nghiệm `lab.example.test` và IP riêng thuộc RFC 1918, chỉ để học tập.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **public DNS**, **private authoritative DNS**, **recursive resolver**, **zone**, **record** và **effective scope**.
2. Trình bày cách một ECS trong Alibaba Cloud VPC dùng địa chỉ resolver mặc định `100.100.2.136` và `100.100.2.138` để tìm tên miền.
3. Tạo Private Zone, thêm A/CNAME/TXT records và chỉ định đúng VPC được phép phân giải.
4. Giải thích cách private record có thể **ghi đè kết quả public DNS** trong VPC, cùng nguy cơ làm mất khả năng phân giải tên chưa được khai báo.
5. Phân biệt **được phân giải tên** và **được phép kết nối**: DNS không thay thế route, Security Group, RDS whitelist, RAM hay chính sách ứng dụng.
6. Thiết kế phân giải giữa các VPC, tài khoản Alibaba Cloud và hệ thống DNS tại data center qua inbound/outbound endpoint.
7. Kiểm tra TTL, cache, luồng truy vấn, phí dịch vụ, khả năng quan sát và các lỗi thường gặp như `NXDOMAIN` hay `UnknownHostException`.

## 2. Cơ sở: tên miền, truy vấn DNS và mạng riêng

**DNS** ánh xạ một tên có ý nghĩa cho ứng dụng sang thông tin kỹ thuật khác. Ví dụ, `api.lab.example.test` có thể trả về IPv4 riêng `10.42.10.20`; tên `db.lab.example.test` có thể là bí danh CNAME trỏ tới internal endpoint của RDS.

Ba thành phần phải phân biệt:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **DNS client / stub resolver** | Ứng dụng/hệ điều hành cần hỏi tên miền | Spring Boot, `dig`, `getent hosts` |
| **Recursive DNS resolver** | Nhận truy vấn, tra cache, chuyển tiếp hoặc tìm câu trả lời | DNS mặc định bên trong Alibaba Cloud VPC |
| **Authoritative DNS zone** | Lưu các bản ghi chuẩn cho một không gian tên | Private Zone `lab.example.test` |

Các kiểu bản ghi thường gặp:

| Record | Công dụng | Ví dụ trong mạng lab |
|---|---|---|
| **A** | Tên → địa chỉ IPv4 | `api.lab.example.test → 10.42.10.20` |
| **AAAA** | Tên → địa chỉ IPv6 | Chỉ dùng khi workload có IPv6 tương ứng |
| **CNAME** | Bí danh → tên DNS khác | `db.lab.example.test → endpoint RDS nội bộ` |
| **TXT** | Lưu chuỗi văn bản theo mục đích đã định | Metadata xác minh nội bộ, không chứa secret |
| **SRV** | Mô tả service, port, priority/weight | Một số ứng dụng service discovery |
| **PTR** | Reverse lookup địa chỉ IP → tên | Cần reverse lookup zone thích hợp |

**TTL (Time To Live)** là thời gian bản ghi có thể được cache ở resolver. TTL ví dụ `60` giây giúp đổi IP tương đối nhanh nhưng tăng truy vấn đến DNS; TTL lớn làm giảm một số truy vấn nhưng có thể kéo dài thời gian một client thấy địa chỉ cũ. TTL không bảo đảm mọi ứng dụng ngay lập tức cập nhật tại đúng thời điểm: OS, JVM, SDK, connection pool hoặc proxy có thể duy trì cache riêng.

### 2.1. PrivateZone khác public DNS ở đâu?

| Tiêu chí | Public DNS | Alibaba Cloud DNS Private Zone |
|---|---|---|
| Người có thể truy vấn | Máy dùng hạ tầng DNS Internet công khai | Client nằm trong **effective scope** và dùng luồng DNS private hợp lệ |
| Nguồn dữ liệu | Zone public của tên miền | User-defined zone hoặc cloud service-defined zone |
| Record ví dụ | `www.example.com → public ALB` | `api.internal.example.com → private ALB` |
| Cách áp dụng | Công bố qua DNS Internet | Liên kết với VPC hoặc phạm vi DNS riêng được hỗ trợ |
| Mục đích | Truy cập dịch vụ công khai | Service discovery, tên nội bộ, split-horizon, hybrid DNS |
| Bảo mật | Thấy tên qua public DNS theo quyền truy vấn Internet | Hạn chế phạm vi lộ tên; **không phải firewall hay xác thực** |

**Private** ở đây nghĩa là **phạm vi phân giải**, không phải một cam kết rằng gói TCP/HTTPS sẽ tự bị chặn từ nguồn khác. Ví dụ khách hàng ngoài Internet không tra được `api.lab.example.test` qua public DNS, nhưng nếu người quản trị vô tình công khai IP/port của ứng dụng, DNS riêng **không** chặn được kết nối trực tiếp đó.

## 3. Cơ chế phân giải mặc định trong Alibaba Cloud VPC

ECS tạo bằng image chuẩn thường nhận cấu hình DNS qua DHCP. Alibaba Cloud cung cấp địa chỉ DNS nội bộ mặc định:

```text
100.100.2.136
100.100.2.138
```

Các địa chỉ này phục vụ phân giải tên miền của ECS, dịch vụ Alibaba Cloud và tên riêng được quản lý qua Private DNS. Với **user-defined zone**, cần kích hoạt Private Zone, tạo record và liên kết VPC. Không cần thay toàn bộ `/etc/resolv.conf` của ECS để sử dụng zone: giữ DNS mặc định là lựa chọn thông thường.

Đây là **địa chỉ DNS server**, không phải dải IP của application và cũng không phải một máy DNS do bạn tự triển khai trong vSwitch. Chúng là địa chỉ hệ thống, không được gán lại cho ECS hay dùng làm target của forward rule trái với giới hạn sản phẩm.

### 3.1. Luồng truy vấn trong một VPC

```mermaid
sequenceDiagram
    actor App as Spring Boot / ECS
    participant R as DNS resolver 100.100.2.136
    participant P as Private Zone lab.example.test
    participant B as Backend 10.42.10.20
    App->>R: A api.lab.example.test?
    R->>R: Kiểm cache, phạm vi và quy tắc phân giải
    R->>P: Tìm record trong zone có hiệu lực
    P-->>R: A = 10.42.10.20, TTL = 60
    R-->>App: Địa chỉ 10.42.10.20
    App->>B: Kết nối HTTP/HTTPS trên IP trả về
    B-->>App: Response nếu route và policy cho phép
```

Sơ đồ chia rõ **DNS query** và **kết nối dịch vụ**: DNS không truyền request HTTP tới backend, không mở Security Group, không xác nhận mật khẩu database. Sau khi ứng dụng có IP, lưu lượng đi theo route/SG/NACL và quyền của dịch vụ đích.

### 3.2. Hai loại Private Zone hiện hành

Alibaba Cloud phân biệt:

- **User-defined zone:** do người dùng tạo và quản lý nội dung record; dùng cho những tên như `lab.example.test`, `svc.internal.example.com`. Tính phí theo zone và truy vấn tùy gói/loại zone.
- **Cloud service-defined zone:** do dịch vụ Alibaba Cloud tạo và quản lý cho endpoint nội bộ của sản phẩm. Thường chỉ xem được record và không chỉnh record thủ công trong Private Zone; phần này không tính phí zone trong Private DNS.

Ngay cả trước khi kích hoạt các chức năng trả phí, dịch vụ DNS mặc định cho ECS/container và tên cloud service vẫn hoạt động. Kích hoạt Private Zone cần thiết khi muốn tự thêm zone, forwarding hoặc các tính năng quản lý nâng cao.

## 4. Effective scope: điều kiện để zone thực sự có tác dụng

**Tạo zone và record chưa đủ.** DNS record của user-defined zone chỉ có hiệu lực trong VPC mà zone được **associate** (liên kết qua **Effective Scope**), hoặc phạm vi khác được sản phẩm hỗ trợ. Mỗi VPC có thể có cách nhìn DNS khác nhau.

Giả sử cùng tên `api.lab.example.test`:

| Vị trí client | Zone `lab.example.test` đã gắn? | Resolver | Kết quả dự kiến |
|---|---|---|---|
| ECS ở `vpc-app` | Có | Alibaba Cloud DNS mặc định | Trả record private `10.42.10.20` |
| ECS ở `vpc-analytics` | Chưa | Alibaba Cloud DNS mặc định | Không nhận record private từ zone này |
| Máy ngoài Internet | Không thuộc scope | Resolver Internet | Không truy vấn được record private của zone |
| ECS ở `vpc-app` dùng DNS của bên thứ ba | VPC có liên kết, nhưng truy vấn đi ngoài resolver mặc định | DNS công khai/tùy chọn khác | Có thể **không** áp dụng record PrivateZone |
| ECS ở VPC khác đã được liên kết bổ sung | Có | Alibaba Cloud DNS mặc định | Trả record private, nhưng vẫn cần route/SG để kết nối |

**Đặc biệt:** liên kết một zone đến VPC B cho phép **phân giải** nhưng không tự tạo kết nối mạng giữa VPC A và B. Nếu record trả IP thuộc VPC A, VPC B cần CEN, VPC peering hoặc đường kết nối được hỗ trợ và policy cho phép thì mới gọi được service. Ngược lại, CEN kết nối hai VPC cũng **không tự động** cho VPC B phân giải zone của VPC A nếu chưa cấu hình phạm vi.

Một zone có thể liên kết nhiều VPC trong một hoặc nhiều Region/tài khoản theo giới hạn sản phẩm. Với cross-account, cần cấp quyền/định danh theo thủ tục xác minh của Alibaba Cloud, sau đó kiểm tra danh sách VPC thực tế được liên kết; không tự suy đoán rằng mọi VPC của tổ chức đều được áp dụng.

## 5. Chọn domain và thiết kế record

### 5.1. Đặt tên có chủ đích

Ví dụ dùng zone `lab.example.test` — hậu tố `.test` được dành cho thử nghiệm; người dùng cần thay bằng domain nội bộ thuộc quy hoạch của tổ chức khi áp dụng thật. Một cách thường dùng là tạo **subdomain nội bộ** thuộc domain doanh nghiệp đang sở hữu, ví dụ `internal.example.com`.

Một bảng record tham khảo:

| FQDN | Record | Giá trị mẫu | Cách dùng |
|---|---|---|---|
| `api.lab.example.test` | A | `10.42.10.20` | ECS ứng dụng lab có IP tĩnh/ổn định |
| `api-b.lab.example.test` | A | `10.42.11.20` | ECS ở Zone thứ hai |
| `gateway.lab.example.test` | CNAME | Tên DNS của **internal-facing ALB** thật | Gateway nội bộ cho nhiều backend |
| `db.lab.example.test` | CNAME | Internal DNS endpoint thực tế của RDS | Giữ ứng dụng độc lập với việc DB đổi IP |
| `check.lab.example.test` | TXT | `"dns-lab-ok"` | Dùng để kiểm tra quản trị record |
| `_svc._tcp.lab.example.test` | SRV | Record service có priority/weight/port phù hợp | Chỉ khi client hỗ trợ tra SRV |

Nếu ứng dụng dùng RDS, nên dùng **endpoint DNS do RDS cấp** hoặc CNAME tới endpoint đó thay vì pin IP hiện tại của RDS. RDS có thể đổi IP sau failover hoặc bảo trì; hardcode IP làm mất lợi ích tự phục hồi.

Với ứng dụng HTTP(S) chạy sau ALB, dùng **CNAME tới DNS name của internal ALB** thường bền hơn một A record trỏ IP của ALB. Kiểm tra quy định CNAME tại apex của zone và khả năng alias của sản phẩm; trong ví dụ ta dùng hostname `gateway`, không dùng apex.

### 5.2. DNS record không tự động làm health check

Tạo hai A records cho cùng tên có thể khiến resolver trả nhiều IP hoặc áp dụng chính sách round-robin/weighted theo loại zone và khả năng sản phẩm. **Điều này không tự bảo đảm loại bỏ backend đang lỗi**. Khi cần cân bằng tải application, kiểm tra sức khỏe và thay thế backend, sử dụng **internal-facing ALB/NLB/CLB** hoặc cơ chế service discovery có health checking phù hợp.

| Cách thiết kế | Mạnh ở điểm nào | Giới hạn |
|---|---|---|
| A record vào một ECS | Đơn giản, dễ kiểm chứng | Phụ thuộc IP/host |
| Nhiều A records | Phân phối câu trả lời DNS đơn giản | Client/cache có thể chọn IP khác nhau; không tự đảm bảo health |
| CNAME tới internal ALB | Tách hostname ứng dụng khỏi danh sách backend | Cần cấu hình/chi phí load balancer và kết nối VPC |
| Service discovery của nền tảng | Phù hợp Pod/ứng dụng biến động | Cần tích hợp thêm cơ chế nền tảng và quy tắc DNS riêng |

Tránh dùng PrivateZone thay thế toàn bộ traffic routing, xác thực API hoặc cân bằng tải L7. DNS giải quyết bài toán **tên → đích**, còn ALB giải quyết bài toán **phân phối kết nối/request**.

### 5.3. Chọn TTL

Đặt TTL theo nhịp thay đổi thực tế:

- **60 giây**: phù hợp lab hoặc cutover cần điều chỉnh nhanh; tăng lượng query/cache refresh.
- **300 giây**: có thể phù hợp record ít thay đổi; giảm truy vấn nhưng chuyển đổi có thể chậm hơn.
- **TTL cao**: chỉ cho record đủ ổn định, đã có cơ chế kiểm soát sự cố.

Đây là giá trị minh họa, phải kiểm tra phạm vi TTL được Alibaba Cloud hỗ trợ và cách loại zone **accelerated/regular** xử lý tính phí/caching. Trong mô hình accelerated zone, số truy vấn từ client có thể được tính phí dù TTL; cache ở hệ điều hành/JVM vẫn ảnh hưởng lượng query thực phát sinh.

## 6. Private DNS và public DNS cùng tên: split-horizon, ghi đè và cache

Một công ty sở hữu `example.com` có thể tạo:

- **Public DNS**: `api.example.com → 203.0.113.10` (IP ví dụ tài liệu).
- **Private Zone** cũng tên `example.com`: `api.example.com → 10.42.10.20`.
- Trong VPC được liên kết, query qua Private DNS trả private record; người dùng Internet thấy public record.

Đây là **split-horizon DNS**: cùng FQDN nhưng kết quả phụ thuộc phạm vi/resolver. Thích hợp khi ứng dụng nội bộ cần đi mạng riêng còn khách Internet đi cổng public, nhưng cần thử kỹ.

### 6.1. Nguy cơ che khuất bản ghi public

Một zone private rộng như `example.com` có thể làm các hostname chưa khai báo **không còn phân giải theo public DNS** từ VPC được liên kết, tùy chính sách **recursive resolution proxy for subdomains**. Chẳng hạn sau khi thêm `api.example.com` vào Private Zone, ứng dụng trong VPC truy vấn `payments.example.com` có thể gặp `NXDOMAIN` nếu không có record và không bật proxy thích hợp.

Alibaba Cloud hiện có tùy chọn **Subdomain Recursive Resolution Proxy**: khi bật, những tên con không khớp bản ghi private có thể được phân giải tiếp qua public recursive DNS theo quy tắc sản phẩm. Việc bật có thể khiến một hostname không được khai báo nội bộ lại trả public IP, vì vậy không nên giả định mọi tên thiếu record đều bị chặn; cần kiểm thử chính xác theo loại zone và cấu hình thực tế.

Để giảm xung đột:

1. Ưu tiên zone hẹp như `svc.internal.example.com` thay vì chiếm toàn bộ `example.com` nếu chỉ cần tên dịch vụ nội bộ.
2. Kiểm tra các hostname public đang được ứng dụng trong VPC dùng.
3. Xem trạng thái **Recursive Resolution Proxy** trước khi thay đổi scope.
4. Tạo record cần thiết **trước khi** liên kết zone với VPC đang có traffic.
5. Thử cả hostname tồn tại và hostname chưa khai báo để hiểu hành vi fallback.
6. Lập phương án rollback scope nếu DNS ảnh hưởng dịch vụ đang chạy.

### 6.2. Thứ tự tra cứu và cache

Một truy vấn từ ECS có thể đi qua: **authoritative private record → cache → forward rule (nếu khớp) → recursive DNS**. Chi tiết tra cứu và trường hợp một authoritative zone chặn fallback phụ thuộc cấu hình proxy. CNAME có thể tạo các truy vấn bổ sung; CNAME tự trỏ vào chính nó có thể gây loop.

Khi thay đổi record, không phải tất cả client đều thấy kết quả mới cùng lúc. Ngoài TTL của DNS record, cần xét:

- DNS cache của hệ điều hành hoặc local caching daemon.
- Cache trong JVM/Java runtime, ứng dụng Java và các HTTP client.
- DNS cache của proxy hoặc load balancer trung gian.
- Connection pool đang mở kết nối tới IP cũ.
- Negative cache cho câu trả lời `NXDOMAIN`.

**Bài học vận hành:** khi chuyển IP, giảm TTL trước cutover, quan sát cache thực tế và giữ backend cũ hoạt động trong thời gian chuyển tiếp thích hợp. Không coi thay record là thao tác failover tức thì.

## 7. Lab 1 — Tạo user-defined zone và phân giải trong một VPC

### 7.1. Môi trường và yêu cầu

- Một Alibaba Cloud account/RAM identity có quyền quản trị Private DNS và VPC theo phân công.
- Một VPC thử nghiệm `vpc-app-lab`, ví dụ CIDR `10.42.0.0/16`; một ECS client bên trong VPC.
- Một ECS server có private IP ví dụ `10.42.10.20` hoặc một IP private được cấp hợp lệ trong VPC.
- DNS zone `lab.example.test`, chỉ dùng cho lab. Không cấu hình tên của khách hàng hoặc domain production.
- Một phương án quan sát và xóa zone khi không còn cần, vì custom zone và query có thể bị tính phí.

Không cần tạo public DNS record cho tên này. Nếu chưa có server thật, vẫn kiểm thử được bước **phân giải** bằng một A record tới IP private lab; bước `curl` chỉ thành công khi có dịch vụ chạy và mạng cho phép.

### 7.2. Bước 1 — Kiểm tra resolver đang dùng

Trên ECS client Linux:

```bash
# Xem DNS server mà máy đang sử dụng
cat /etc/resolv.conf

# Kiểm hệ điều hành có systemd-resolved hay không
resolvectl status

# Thử resolver nội bộ trực tiếp, ngay cả khi OS có stub resolver
dig @100.100.2.136 example.com A
dig @100.100.2.138 example.com A
```

Lệnh `resolvectl` chỉ chạy được trên hệ thống có công cụ này; nếu không có thì bỏ qua. Một ECS có thể hiện nameserver `127.0.0.53` do local stub resolver, trong khi upstream vẫn là `100.100.2.136`/`100.100.2.138`. Khi đó dùng `resolvectl status` hoặc công cụ DNS tương ứng để xem upstream, không kết luận ngay cấu hình đã sai.

Nếu ECS bị thay DNS sang một resolver Internet công cộng, các record PrivateZone có thể không hiện. Khôi phục đường phân giải tới Alibaba Cloud DNS hoặc cấu hình conditional forwarding hợp lệ; không tự đổi DNS toàn bộ máy khi chưa kiểm tra ảnh hưởng của môi trường.

### 7.3. Bước 2 — Kích hoạt và tạo Private Zone

1. Vào **Alibaba Cloud DNS → Private DNS / Private Zone** trên console.
2. Kích hoạt Private Zone nếu chưa kích hoạt tính năng custom user-defined zone. Kiểm tra điều khoản và phí dùng theo yêu cầu lab.
3. Chọn **Authoritative Zone → User Defined Zones → Add Zone**.
4. Nhập `lab.example.test`; lựa chọn loại zone và tùy chọn **Subdomain Recursive Resolution Proxy** theo yêu cầu thử nghiệm. Ghi lại trạng thái proxy.
5. Lưu zone và mở trang **Settings** để thêm record.

**Không gắn effective scope ngay khi zone chưa có record** nếu đó là domain đang được hệ thống sử dụng. Alibaba Cloud khuyến nghị thêm record trước khi đưa zone vào VPC để tránh lỗi phân giải trong thời gian zone rỗng.

### 7.4. Bước 3 — Tạo DNS records

Trong **Settings → Add Record**, tạo:

| Hostname trong zone | Type | Value | TTL mẫu |
|---|---|---|---|
| `api` | A | `10.42.10.20` | 1 phút |
| `api-b` | A | `10.42.11.20` nếu có ECS thứ hai hợp lệ | 1 phút |
| `check` | TXT | `dns-lab-ok` | 1 phút |

Nếu có internal ALB và RDS thật, có thể bổ sung:

- `gateway` CNAME tới **DNS name của internal ALB**.
- `db` CNAME tới **internal endpoint của RDS**.

Không dùng một hostname và đồng thời tạo CNAME lẫn A record khác theo cách trái quy tắc DNS. Không nhập IP giả cho record production: `10.42.11.20` chỉ có ý nghĩa nếu tài nguyên đúng IP đó tồn tại.

### 7.5. Bước 4 — Liên kết VPC bằng Effective Scope

1. Trở về danh sách **User Defined Zones**.
2. Chọn `lab.example.test` → **Effective Scope**.
3. Tại **Effective in VPCs**, chọn chính xác `vpc-app-lab` trong Region/account liên quan.
4. Lưu và kiểm tra bảng scope đã hiển thị VPC.
5. Không liên kết thử VPC production hoặc VPC của đội khác khi không được giao quản lý.

**Phân giải trước, kết nối sau:** nếu một ECS ở VPC khác chưa gắn scope hỏi tên `api.lab.example.test`, nó không nhận record private của zone này; nếu VPC khác đã gắn scope, nó có thể nhận IP `10.42.10.20` nhưng vẫn không tự được mở route sang VPC lab.

### 7.6. Bước 5 — Kiểm tra DNS và HTTP

Trên ECS client trong `vpc-app-lab`:

```bash
# Kiểm tra A record qua resolver Alibaba Cloud
dig @100.100.2.136 api.lab.example.test A +noall +answer
dig @100.100.2.138 api.lab.example.test A +noall +answer

# Kiểm theo đường phân giải mặc định của hệ điều hành
getent hosts api.lab.example.test
dig api.lab.example.test A

# Kiểm TXT record
dig @100.100.2.136 check.lab.example.test TXT +short

# Kiểm kết nối nếu ECS server đang phục vụ HTTP/8080
curl --connect-timeout 5 http://api.lab.example.test:8080/health
```

Câu trả lời DNS dự kiến cho record A minh họa:

```text
api.lab.example.test. 60 IN A 10.42.10.20
```

Giá trị TTL thực tế có thể thấp hơn `60` vì cache đã trôi qua một phần thời gian. `dig` trả A record đúng nhưng `curl` thất bại **chưa chứng minh DNS lỗi**: hãy kiểm tra service có lắng nghe cổng 8080, route, Security Group và chính sách ứng dụng.

Không thử `ping` như cách duy nhất kết luận dịch vụ hoạt động; ICMP có thể bị chặn trong khi TCP/HTTP vẫn hoạt động.

### 7.7. Bước 6 — Kiểm tra phạm vi và thay record

- Nếu có quyền tạo ECS thứ hai trong một VPC **không liên kết**, kiểm tra `api.lab.example.test` không lấy được private record từ zone này.
- Tạo ECS API B thật ở IP mới (chẳng hạn `10.42.11.20`), sau đó thay A record `api` sang IP mới.
- Ghi thời điểm cập nhật và thời gian client bắt đầu trả kết quả mới, đối chiếu TTL/cache.
- Thực hiện cả test HTTP và log ứng dụng sau khi thay record.
- Thu hồi record/zone thử nghiệm khi kết thúc và kiểm tra các khoản phí còn hiệu lực.

Trước khi xóa zone, nhớ tháo liên kết scope và xác định không còn dịch vụ nào phụ thuộc tên đó; thao tác xóa trên production có thể làm ứng dụng mất khả năng phân giải tên.

## 8. Lab 2 — Dùng DNS nội bộ cho Spring Boot, RDS và ALB

Trong ứng dụng Java, không nên hardcode địa chỉ nội bộ khi đã có tên ổn định. Ví dụ cấu hình minh họa, với `db.lab.example.test` là CNAME đã được tạo tới internal endpoint thật của RDS:

```yaml
spring:
  datasource:
    url: jdbc:mysql://db.lab.example.test:3306/appdb?sslMode=REQUIRED
    username: <DB_USER_FROM_SECRET_MANAGER>
    password: <DB_PASSWORD_FROM_SECRET_MANAGER>

app:
  internal-api:
    base-url: https://gateway.lab.example.test
```

Trong production, truy xuất credentials từ Secrets Manager hoặc cơ chế bí mật được tổ chức quản lý; không commit giá trị thật vào YAML. Cấu hình TLS cho MySQL cần xác minh chứng chỉ và hostname theo JDBC driver/engine thực tế, không chỉ đặt `sslMode` rồi mặc định đã chống giả mạo máy chủ.

Khi Spring Boot gọi `gateway.lab.example.test`, DNS trả tên/IP của internal ALB; sau đó **ALB** quyết định backend nào nhận request theo cấu hình listener/server group và health check. DNS không thay thế phân quyền ở ALB, RAM, security group, hoặc xác thực service.

Đối với ứng dụng đóng gói Docker/ACK, DNS thường đi qua CoreDNS hoặc tầng resolver của nền tảng trước khi đến Alibaba Cloud DNS. Kiểm tra upstream DNS và cấu hình conditional forwarding của cluster nếu service không nhận được PrivateZone; không mặc định sửa trực tiếp `/etc/resolv.conf` trong container.

### 8.1. Cảnh báo về Java DNS caching

JVM có thể cache câu trả lời DNS ở mức runtime. Một số ứng dụng còn tái sử dụng socket trong HTTP pool hoặc JDBC pool sau khi DNS đã cập nhật. Nếu đổi record để chuyển sang backend mới, hãy kiểm tra:

1. JVM/OS đang dùng resolver nào và thời hạn cache thực.
2. TTL/negative TTL có bị override bởi cấu hình Java bảo mật hoặc thư viện không.
3. Connection pool có tiếp tục giữ kết nối đến IP cũ không.
4. Load balancer/RDS có cơ chế failover dựa trên endpoint DNS riêng không.
5. Application có cần thử kết nối lại và làm mới endpoint khi lỗi không.

Không đặt cache TTL JVM bằng 0 trong mọi môi trường chỉ để “DNS luôn mới”: điều đó có thể tăng query, độ trễ hoặc chi phí. Chọn thời hạn dựa trên yêu cầu failover và khả năng caching.

## 9. PrivateZone giữa nhiều VPC và tài khoản

### 9.1. Một zone, nhiều VPC

Ví dụ hệ thống có:

- `vpc-app` ở Region A, CIDR `10.42.0.0/16`.
- `vpc-batch` ở Region A hoặc Region B, CIDR `10.43.0.0/16`.
- Service API chỉ chạy ở `10.42.10.20` trong `vpc-app`.
- Cả hai cần biết tên `api.lab.example.test`.

Bạn có thể liên kết cả hai VPC vào **effective scope** nếu Region và account phù hợp với giới hạn tính năng. Khi ấy client hai VPC có thể phân giải cùng record. Nếu VPC batch chưa có mạng kết nối tới VPC app, câu trả lời DNS vẫn là `10.42.10.20` nhưng request TCP sẽ timeout. Cần thiết lập **CEN/Transit Router**, VPC peering hoặc kết nối riêng phù hợp và xét Security Group, route hai chiều, CIDR không chồng lấn.

Để tránh trả cùng một backend ở Region xa cho mọi client, có thể thiết kế các zone/scope riêng theo Region hoặc dùng tính năng resolution line/weighted policy theo loại zone được hỗ trợ. Không mặc định tính năng weighted/geo resolution luôn có trên mọi loại user-defined zone.

### 9.2. Cross-account association

PrivateZone hỗ trợ liên kết một user-defined zone với VPC thuộc Alibaba Cloud account khác trong điều kiện sản phẩm cho phép, giúp quản trị DNS tập trung. Tuy nhiên:

- Cần danh tính/thông tin **Alibaba Cloud account đích** và quy trình xác minh được yêu cầu.
- Tài khoản điều khiển zone phải có RAM permission phù hợp.
- Hạn chế site China/International, quota, Region và đồng bộ danh sách VPC phải được kiểm tra theo tài liệu mới.
- Chi phí zone và truy vấn có thể do **account sở hữu zone** chịu; cần thống nhất phân bổ phí.
- Việc liên kết không cấp network peering, RAM permission hoặc quyền truy cập dữ liệu của account kia.

**Cô lập theo nhóm người dùng:** không ghép toàn bộ VPC production, development và đối tác vào một zone chứa tên nhạy cảm trừ khi mọi bên được phép biết record. Sử dụng zone/scope và IAM riêng để giảm phạm vi lộ cấu trúc nội bộ.

## 10. Hybrid DNS: inbound, outbound và forwarding rule

Khi tổ chức có máy chủ tại data center (IDC/on-prem), cần phân biệt hai nhu cầu đối nghịch.

| Nhu cầu | Luồng DNS | Thành phần Alibaba Cloud | Ví dụ |
|---|---|---|---|
| ECS trong VPC muốn phân giải domain do DNS on-prem quản lý | VPC → DNS IDC | **Forward Rule + Outbound Endpoint** | `ldap.corp.example.com` |
| Máy chủ trong IDC muốn phân giải tên private của Alibaba Cloud | DNS IDC → Alibaba Cloud private resolver | **Inbound Endpoint** hoặc địa chỉ resolver mặc định theo kết nối được hỗ trợ | `api.lab.example.test` |

### 10.1. Outbound endpoint: VPC hỏi DNS của IDC

Tình huống: RDS/app trên Alibaba Cloud cần gọi `ldap.corp.example.com`, nhưng zone `corp.example.com` được quản lý ở DNS server nội bộ `172.16.10.53`.

```mermaid
flowchart LR
    ECS["ECS trong VPC"] --> R["Alibaba Cloud private resolver"]
    R -->|"Forward Rule cho corp.example.com"| OUT["Outbound Endpoint trong VPC"]
    OUT -->|"UDP/TCP 53 qua VPN/CEN/Express Connect"| IDC["DNS IDC 172.16.10.53"]
    IDC -->|"A/AAAA/CNAME response"| OUT
    OUT --> R
```

Các bước:

1. Xác nhận VPC có kết nối mạng riêng đến `172.16.10.53` và hai phía có route, policy cho DNS `UDP/TCP 53`.
2. Mở **Private DNS → Forward Zone / Forwarding Management → Outbound Endpoints**.
3. Tạo outbound endpoint trong VPC/Region phù hợp; chọn Security Group/địa chỉ nguồn theo giao diện, ưu tiên nhiều AZ để giảm rủi ro.
4. Tạo **Forward Rule** cho zone `corp.example.com` và target IP/port là DNS server IDC.
5. Đặt **Effective Scope** của forward rule cho đúng VPC sẽ hỏi.
6. Thử từ ECS với `dig ldap.corp.example.com`; kiểm log/traffic nếu kết quả sai.

Outbound endpoint có **IP nguồn** mà DNS IDC nhìn thấy; cho phép các IP này ở firewall IDC. Nếu chuyển Region, nhớ kiểm tra forward rule và outbound endpoint còn cùng Region/scope theo giới hạn sản phẩm.

### 10.2. Inbound endpoint: IDC hỏi tên trong PrivateZone

Tình huống: máy IDC cần phân giải `api.lab.example.test` ở VPC Alibaba Cloud.

1. Tạo kết nối mạng riêng được hỗ trợ như VPN/Express Connect giữa IDC và VPC liên quan.
2. Nếu dùng địa chỉ resolver mặc định `100.100.2.136`/`100.100.2.138` qua kết nối đó, kiểm tra không có xung đột địa chỉ và route đúng theo hướng dẫn.
3. Nếu cần IP resolver tùy chỉnh hoặc scope DNS chỉ trong VPC nhất định, tạo **Inbound Endpoint** trong VPC và ghi lại các **service IP** của endpoint.
4. Tại DNS IDC, tạo **conditional forwarder** cho `lab.example.test` đến service IP phù hợp.
5. Mở đúng luồng DNS `UDP/TCP 53` qua tuyến private và firewall; kiểm từ client IDC.
6. Không công khai service IP của inbound endpoint như một public DNS resolver trên Internet.

Inbound/outbound endpoint là tính năng có phí. Giới hạn Region, quota, số IP và mô hình kết nối của chúng có thể thay đổi; xem tài liệu trước khi triển khai hybrid ở production.

**Không nhầm chiều:** outbound endpoint giúp VPC gửi câu hỏi đến DNS bên ngoài. Inbound endpoint giúp DNS bên ngoài mạng VPC gửi câu hỏi **vào** Private DNS. Hai đầu có thể kết hợp trong topology phức tạp, nhưng không phải mọi hệ thống đều cần cả hai.

## 11. An toàn và quản trị khi dùng PrivateZone

DNS là một phần nền tảng của hệ thống; thay record sai có thể chuyển client tới máy không mong muốn hoặc làm toàn bộ ứng dụng ngừng kết nối.

### 11.1. Quy tắc bảo vệ

1. **Giới hạn quyền RAM:** chỉ người hoặc pipeline có nhiệm vụ mới được thêm/sửa zone, record, effective scope và forward rule.
2. **Giới hạn scope:** chỉ liên kết zone tới VPC cần nó; tránh tiết lộ toàn bộ tên host nội bộ cho môi trường đối tác hoặc test.
3. **Không chứa bí mật trong record:** TXT record, hostname và lịch sử thay đổi có thể được người được cấp quyền tra cứu; không lưu mật khẩu/token trong DNS.
4. **Phân tách môi trường:** dùng tên `dev`/`staging`/`prod` và zone hoặc scope tương ứng, tránh ghi đè production vì thao tác tại VPC test.
5. **Gắn DNS với mạng và IAM:** record trả IP đúng chưa đủ; vẫn cần route, SG, ALB ACL, RDS whitelist, database auth và RAM policy.
6. **Kiểm soát thay đổi:** ghi người thay, thời điểm, TTL cũ/mới, mục tiêu rollback và kết quả test từ VPC thật; giám sát qua ActionTrail khi khả năng ghi log sự kiện hỗ trợ.
7. **Bảo vệ forwarder:** tránh DNS forwarding loop, không cấu hình public resolver không được phê duyệt hoặc gửi truy vấn tên nội bộ ra DNS Internet vô tình.
8. **Quản lý DNS client:** kiểm tra DHCP, container resolver, systemd-resolved và cấu hình custom DNS để tránh bypass PrivateZone.

### 11.2. DNS và nguyên tắc zero trust

PrivateZone làm giảm việc lộ tên nội bộ ra DNS Internet, nhưng **không xác thực người dùng** khi họ gửi request TCP/HTTPS tới service. Dù client thuộc VPC được associate, ứng dụng vẫn cần TLS, authentication, authorization và cách giới hạn truy cập cụ thể.

Đặc biệt với RDS và OSS, chỉ dùng private FQDN không thay thế **RDS IP whitelist**, **IAM/RAM role**, **bucket policy**, **KMS/encryption**, và kiểm soát truy cập theo workload.

## 12. Kiểm thử có cấu trúc: DNS đúng, mạng đúng, ứng dụng đúng

Tạo ma trận lab và ghi **server DNS đã được hỏi**, **record thực tế**, **TTL**, **kết quả kết nối**. Không trộn lỗi tên miền với lỗi mạng.

| ID | Nguồn thử | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| T1 | ECS trong VPC được gắn scope | `dig @100.100.2.136 api.lab.example.test A` | **A = 10.42.10.20** |
| T2 | Cùng ECS | `dig @100.100.2.138 api.lab.example.test A` | Cùng private record |
| T3 | Cùng ECS | `dig api.lab.example.test` theo resolver mặc định | Trả private record nếu không bị override DNS |
| T4 | ECS trong VPC chưa gắn scope | Tra `api.lab.example.test` | Không nhận record từ zone private này |
| T5 | Resolver Internet ngoài Alibaba Cloud | Tra `api.lab.example.test` | Không được công bố private record qua public DNS |
| T6 | ECS trong scope | Tra `check.lab.example.test TXT` | Trả `dns-lab-ok` |
| T7 | ECS trong scope | `curl` tới API thật | **ALLOW** nếu route/SG/app hoạt động |
| T8 | ECS trong scope | `curl` tới API nhưng SG chặn | DNS vẫn thành công, kết nối **DENY/timeout** |
| T9 | ECS trong scope | Đổi A record, đợi TTL/cache | Trả IP mới khi cache được làm mới |
| T10 | ECS trong scope | Tên chưa khai báo của zone | Phụ thuộc recursive proxy; ghi rõ NXDOMAIN hoặc fallback |
| T11 | ECS trong VPC liên kết thứ hai | Phân giải cùng tên | Trả record private nếu scope đúng |
| T12 | ECS trong VPC thứ hai chưa có đường kết nối tới backend | `curl` bằng tên private | DNS có thể thành công nhưng TCP **DENY/timeout** |
| T13 | ECS hỏi domain on-prem qua outbound forward | `dig ldap.corp.example.com` | Trả kết quả từ DNS IDC nếu tuyến và rule đủ |
| T14 | IDC hỏi PrivateZone qua inbound forward | `dig api.lab.example.test` | Trả private record nếu resolver/scope/hybrid đã cấu hình |

Các bài thử T11–T14 là mở rộng khi có VPC khác hoặc môi trường hybrid; không bắt buộc cho lab cơ bản.

### 12.1. Đọc kết quả `dig`

Trong output `dig`, chú ý:

- `SERVER`: IP resolver được hỏi. Nếu là DNS bên ngoài Alibaba Cloud, kết quả PrivateZone có thể khác.
- `ANSWER SECTION`: record A/CNAME/AAAA/TXT và TTL còn lại.
- `status: NOERROR` kèm answer: resolver đã trả record; nhưng **NOERROR** không luôn đồng nghĩa có answer cho record type yêu cầu.
- `status: NXDOMAIN`: tên không tồn tại theo đường phân giải hiện hành. Kiểm zone/scope/proxy.
- `SERVFAIL`/timeout: có thể do resolver/forward rule/network, không chỉ thiếu record.
- `CNAME` chain: cần giải tới target cuối cùng; kiểm loop và record type.

```bash
# Nêu rõ DNS server và loại record cần kiểm
dig @100.100.2.136 api.lab.example.test A +noall +answer
dig @100.100.2.136 gateway.lab.example.test CNAME +noall +answer
dig @100.100.2.136 check.lab.example.test TXT +short

# Đọc toàn bộ thông tin status, server, TTL và time
dig @100.100.2.136 missing.lab.example.test A

# Kiểm DNS được hệ điều hành dùng cho các ứng dụng thông thường
getent ahostsv4 api.lab.example.test
```

Tuyệt đối không dùng `dig @8.8.8.8 api.lab.example.test` như cách duy nhất xác nhận PrivateZone đã lỗi: DNS công cộng không thuộc scope PrivateZone và không được mong đợi trả IP riêng từ zone.

## 13. Xử lý lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Kiểm tra và cách xử lý |
|---|---|---|
| `NXDOMAIN` cho record đã tạo | Zone chưa associate với đúng VPC; hostname/zone sai; cấu hình proxy khác kỳ vọng | Xem **Effective Scope**, record và FQDN; thử trực tiếp resolver nội bộ |
| `dig` dùng DNS public trả public IP | ECS/custom resolver bị đổi DNS mặc định | Xem `/etc/resolv.conf`, DHCP, local resolver, CoreDNS upstream |
| ECS trong VPC A phân giải được, VPC B không | VPC B chưa nằm trong scope hoặc zone không thuộc tài khoản VPC B | Associate VPC B, kiểm Region, cross-account và cache |
| VPC B phân giải được private IP nhưng không kết nối | Chưa có CEN/peering/VPN, route thiếu hoặc SG chặn | Kiểm đường mạng hai chiều; DNS đã hoàn thành việc của nó |
| Spring Boot báo `UnknownHostException` | OS/JVM/Pod không dùng private DNS, cache âm, record chưa có | Kiểm `dig` trong đúng ECS/Pod, upstream DNS, TTL/negative cache |
| Ứng dụng vẫn gọi IP cũ sau đổi record | Client/JVM/HTTP pool còn cache hoặc giữ kết nối | Kiểm TTL client/cache, recycle connection khi cần; chờ chuyển đổi |
| App trong VPC mất phân giải một số tên public | Private Zone cùng domain che record public; thiếu recursive proxy | Kiểm status proxy, bổ sung record hoặc giới hạn zone/scope |
| DNS on-prem không trả PrivateZone | Thiếu conditional forwarder/inbound endpoint, VPN route hoặc firewall port 53 | Kiểm DNS server IDC, target service IP và mạng private |
| VPC không tra được zone IDC | Forward rule sai domain/scope, outbound endpoint lỗi, DNS IDC không nhận nguồn | Kiểm rule, IP nguồn outbound, route/port TCP+UDP53 |
| CNAME trỏ vòng hoặc target không phân giải được | Alias tự trỏ chính mình hoặc target thuộc zone bị che | Tra từng bước với `dig`, sửa CNAME chain |
| `curl`/`nc` thất bại nhưng `dig` đúng | Service, SG/ACL, route, TLS hoặc auth | Không đổi DNS vội; kiểm kết nối ở layer 3/4/7 |
| Phí DNS tăng bất thường | Zone/queries tăng, kích hoạt traffic analysis, forward/inbound endpoint, accelerated zone | Xem billing, query sources và TTL/caching; gỡ tài nguyên lab dư |

### 13.1. Quy trình chẩn đoán 6 bước

1. Xác nhận **FQDN** và loại record cần truy vấn (`A`, `AAAA` hoặc `CNAME`).
2. Xác nhận **client ở đúng VPC, account/Region và dùng resolver đúng**.
3. Kiểm **zone**, **record**, **effective scope**, cấu hình **recursive proxy**.
4. Tra cứu trực tiếp qua `100.100.2.136`/`100.100.2.138`; so sánh với DNS của ứng dụng.
5. Nếu DNS trả đúng IP, kiểm **route, SG/NACL, port, TLS và auth** của dịch vụ đích.
6. Nếu liên quan nhiều VPC/IDC, kiểm **inbound/outbound endpoint, forwarding rule, scope, VPN/CEN và logs**.

Có thể ghi request ID, timestamp và FQDN trong báo cáo sự cố; tránh ghi token, cookie, password hoặc log chứa dữ liệu nhạy cảm.

## 14. Quan sát và kiểm soát chi phí

### 14.1. Những thành phần có thể phát sinh phí

Private DNS / Private Zone có mô hình tính phí theo sử dụng. Tùy loại tính năng, hóa đơn có thể gồm:

| Tính năng | Yếu tố phát sinh phí | Khi nào cần |
|---|---|---|
| **User-defined Authoritative Zone** | Số zone quy đổi theo loại/record và lượt truy vấn | Quản lý tên DNS nội bộ tự tạo |
| **Cache management** | Domain đưa vào cache, thao tác clear cache | Chỉ khi có yêu cầu caching đặc biệt |
| **Forward Zone / Outbound Endpoint** | IP nguồn outbound theo thời gian và forwarded queries | ECS/VPC tra DNS IDC hoặc hệ khác |
| **Inbound Endpoint** | Số service IP và số truy vấn | IDC hoặc custom DNS client hỏi PrivateZone |
| **Traffic Analysis / SLS delivery** | Lượng DNS log được phân tích/đẩy sang SLS, có thể có phí SLS | Quan sát, phân tích sự cố, kiểm toán |

**Cloud service-defined zones** và phân giải dịch vụ nội bộ mặc định có chính sách phí khác user-defined zone. Không cần tự triển khai DNS server chỉ để dùng tên cloud service vốn đã được Alibaba Cloud hỗ trợ.

Tham khảo giá trên trang billing chính thức theo Region và thời điểm; không hardcode giá từ một bài hướng dẫn vào dự toán production. Kiểm tra quota DNS records, zone, VPC associations, endpoints, forwarding rules và QPS trước khi triển khai quy mô lớn.

### 14.2. Theo dõi điều gì?

- **DNS query volume** theo zone và nguồn: phát hiện vòng lặp truy vấn hoặc ứng dụng không có cache.
- **NXDOMAIN/SERVFAIL, độ trễ trả lời và cache hit**: đo chất lượng phân giải.
- **Thay đổi record và scope**: theo dõi thao tác quản trị/nhật ký thay đổi khi dịch vụ hỗ trợ.
- **Health của ứng dụng sau khi resolve**: DNS hoạt động đúng nhưng ALB/RDS vẫn có thể lỗi.
- **Chi phí theo tính năng**: lưu ý endpoint theo giờ có thể tiếp tục tính phí dù không có traffic.

Chỉ bật network traffic analysis khi có mục tiêu vận hành rõ và chính sách lưu trữ DNS query log phù hợp. Tên truy vấn có thể bộc lộ cấu trúc dịch vụ nội bộ; quyền xem log cũng cần được giới hạn.

## 15. Thực hành tổng hợp: một tên ổn định cho Spring Boot đa môi trường

**Bối cảnh:** doanh nghiệp vận hành một ứng dụng Spring Boot ở hai môi trường `dev` và `prod` trên Alibaba Cloud. Ứng dụng dùng internal ALB, RDS và OSS. Một nhóm xử lý dữ liệu ở VPC khác phải gọi API nội bộ; chi nhánh có DNS ở IDC muốn phân giải một số tên cloud.

**Yêu cầu:**

1. Đề xuất không gian tên, ví dụ `dev.internal.example.com` và `prod.internal.example.com`; giải thích lý do tách zone/scope.
2. Vẽ luồng `Spring Boot → resolver → Private Zone → internal ALB/RDS`, xác định quyền IAM/RAM và mạng cần có sau khi DNS trả kết quả.
3. Lập bảng DNS record A/CNAME/TXT cần thiết; cân nhắc TTL cho dịch vụ phải thay backend nhanh.
4. Thiết kế effective scope cho VPC app, batch và production sao cho user dev không tự nhìn toàn bộ record prod.
5. Tạo một user-defined zone lab, thêm record trước khi associate VPC, xác minh với `dig` trên ECS.
6. Thử một truy vấn tên chưa có record trong zone; so sánh hành vi bật/tắt recursive proxy theo khả năng lab.
7. Chứng minh **DNS thành công nhưng kết nối bị chặn** bằng một Security Group/port test trong môi trường được phép.
8. Nếu batch nằm ở VPC khác, xác định thêm route/CEN/SG cần thiết; giải thích vì sao liên kết scope không tự tạo network connectivity.
9. Nếu có IDC, chọn đúng inbound hoặc outbound endpoint và mô tả conditional forwarding.
10. Ghi kết quả T1–T14 phù hợp môi trường; có kế hoạch rollback record/scope và dọn tài nguyên có phí.

**Sản phẩm nộp:** sơ đồ DNS và data flow, bảng zone/record/TTL, bảng effective scope, kết quả `dig`/`curl` đã ẩn thông tin nội bộ nhạy cảm, ma trận ALLOW/DENY, phương án hybrid DNS và bảng ước tính chi phí.

**Tiêu chí đạt:**

| Tiêu chí | Bằng chứng |
|---|---|
| Hiểu phạm vi phân giải | Cùng zone chỉ trả private record trong VPC được liên kết |
| Cấu hình đúng | User-defined zone, record, effective scope và resolver mặc định hoạt động |
| Tách DNS khỏi kết nối | Giải thích được tình huống `dig` đúng nhưng `curl` lỗi |
| Không làm hỏng public DNS | Kiểm tra xung đột/split-horizon và recursive proxy |
| Kiểm soát truy cập | Quyền RAM và zone/scope theo nhu cầu, không lưu secrets trong DNS |
| Hybrid rõ chiều | Inbound để IDC hỏi PrivateZone; outbound để VPC hỏi IDC |
| Vận hành được | Biết TTL, cache, logging, rollback và chi phí |

### Câu hỏi tự kiểm tra

1. **Tạo record `api.lab.example.test` mà chưa associate VPC thì ECS có tra được không?** Không qua PrivateZone của zone đó; cần effective scope hợp lệ.
2. **Liên kết zone với VPC thứ hai có tự tạo network route giữa hai VPC không?** Không. DNS scope và network connectivity là hai cấu hình khác nhau.
3. **`100.100.2.136`/`100.100.2.138` là gì?** Địa chỉ dịch vụ DNS nội bộ mặc định của Alibaba Cloud.
4. **PrivateZone có thay Security Group hoặc RDS whitelist không?** Không. DNS chỉ phân giải tên, các lớp đó kiểm soát truy cập dịch vụ.
5. **Có thể dùng cùng hostname cho public và private nhưng trả IP khác nhau không?** Có, qua split-horizon và scope; cần kiểm tra ảnh hưởng tên chưa cấu hình.
6. **Tại sao nhiều A record chưa đủ thay ALB?** Resolver trả địa chỉ nhưng không bảo đảm health check/failover ở mức application.
7. **ECS cần hỏi DNS của IDC thì chọn endpoint gì?** Outbound endpoint và forwarding rule khi triển khai theo mô hình PrivateZone.
8. **IDC cần tra hostname Alibaba Cloud PrivateZone thì chọn endpoint gì?** Inbound endpoint hoặc resolver private mặc định qua tuyến kết nối được hỗ trợ.
9. **Vì sao sau khi đổi A record, JVM vẫn gọi IP cũ?** Do DNS/JVM/client cache hoặc pool còn giữ kết nối.
10. **Vì sao custom zone có thể tạo hóa đơn dù chỉ sử dụng nội bộ?** Vì PrivateZone user-defined zones, truy vấn và các endpoint/log nâng cao có thể được tính phí.

## 16. Tài liệu Alibaba Cloud chính thức

Các mục dưới đây là nguồn tham khảo để kiểm tra kỹ thuật theo giao diện và giới hạn dịch vụ cập nhật đến 2026; nên mở tài liệu của đúng Region/console trước khi thay đổi production.

1. [Private DNS overview / PrivateZone](https://www.alibabacloud.com/help/en/dns/pvtz-what-is-intranet-domain-name-resolution): phân giải nội bộ, user-defined zone, effective scope và endpoints.
2. [Activate Private Zone](https://www.alibabacloud.com/help/en/dns/pvtz-opening-service): kích hoạt tính năng bổ sung và so sánh chức năng miễn phí/trả phí.
3. [Quick start for Private Zone](https://www.alibabacloud.com/help/en/dns/pvtz-quickly-use-the-built-in-domain-name-resolution): trình tự zone → record → effective scope → verify trên ECS.
4. [Add a DNS record](https://www.alibabacloud.com/help/en/dns/pvtz-add-resolution-record): A, AAAA, CNAME, MX, TXT, PTR, SRV và TTL.
5. [Set domain name scope](https://www.alibabacloud.com/help/en/dns/pvtz-effective-scope-settings): liên kết zone/forward rule với VPC.
6. [Subdomain Recursive Resolution Proxy](https://www.alibabacloud.com/help/en/dns/pvtz-subdomain-name-recursive-resolution-proxy): hành vi hostname chưa khai báo và public DNS fallback.
7. [Create inbound endpoint](https://www.alibabacloud.com/help/en/dns/pvtz-inbound-endpoint): dịch vụ DNS để IDC/custom resolver hỏi PrivateZone.
8. [Forward Zone / Forwarding management](https://www.alibabacloud.com/help/en/dns/pvtz-forwarding-management): outbound endpoint, forwarding rule và effective scope cho hybrid DNS.
9. [Associate VPCs across accounts](https://www.alibabacloud.com/help/en/dns/pvtz-cross-account-vpc-association): quản lý DNS nhiều tài khoản.
10. [Private DNS limits](https://www.alibabacloud.com/help/en/dns/pvtz-restrictions-on-use): quota và giới hạn records, VPC, endpoint và QPS.
11. [Private Zone billing](https://www.alibabacloud.com/help/en/dns/pvtz-product-billing): các hạng mục phí zones, queries, endpoints và traffic analysis.
12. [VPC DHCP options and DNS hostnames](https://www.alibabacloud.com/help/en/vpc/dhcp-option-set-and-dns-hostname): resolver mặc định cho ECS và tùy chọn DNS của VPC.

**Ghi nhớ:** PrivateZone cung cấp **một hệ thống đặt tên riêng, có phạm vi VPC và quản lý tập trung**. Để truy cập một service theo hostname hoạt động thật, cần đồng thời có DNS đúng, **đường mạng tới IP đích**, **chính sách cho phép**, và **dịch vụ đích sẵn sàng**. Thiết kế đủ bốn điều kiện giúp các ứng dụng trên Alibaba Cloud thay đổi hạ tầng mà không phải phụ thuộc vào IP cố định.
