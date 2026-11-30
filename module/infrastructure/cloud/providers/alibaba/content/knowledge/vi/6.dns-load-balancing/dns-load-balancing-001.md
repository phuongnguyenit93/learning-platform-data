# Alibaba Cloud DNS và quản lý bản ghi tên miền

> **Chương:** DNS và cân bằng tải  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud, từ tài khoản và RAM, VPC, ECS, RDS, OSS đến container, serverless, giám sát, bảo mật và chi phí. Bài này tập trung vào **DNS và quản lý bản ghi tên miền**, đồng thời giải thích cách đưa tên miền vào luồng HTTPS qua bộ cân bằng tải.

## 1. Mục tiêu bài học

Một API Java chạy tại địa chỉ nội bộ của ECS hoặc tại endpoint của Application Load Balancer (ALB) chưa thể hiện đầy đủ trải nghiệm người dùng. Client cần một tên miền ổn định như `api.example.com`, có thể phân giải được và tiếp tục hoạt động khi backend được thay thế, nâng cấp hoặc mở rộng.

DNS (**Domain Name System**) giúp chuyển tên thành thông tin định tuyến ở cấp ứng dụng, ví dụ hostname sang địa chỉ IPv4/IPv6 hoặc một hostname khác. Alibaba Cloud DNS cung cấp khả năng quản lý zone và các bản ghi DNS cho tên miền theo tính năng dịch vụ. Đây là lớp quan trọng nối giữa **tên miền**, **ALB/SLB**, **ứng dụng Spring Boot** và **các biện pháp vận hành**.

Sau bài học, người học có thể:

1. Phân biệt **nhà đăng ký tên miền (registrar)**, **DNS hosting/authoritative nameserver**, **recursive resolver**, **zone** và **record**.
2. Giải thích chuỗi phân giải DNS từ client đến authoritative nameserver, cùng vai trò của **delegation**, **TTL** và cache.
3. Chọn và cấu hình những bản ghi quan trọng như **A, AAAA, CNAME, MX, TXT, CAA, NS** trong các tình huống đúng mục đích.
4. Gắn hostname công cộng với ALB hoặc endpoint ứng dụng mà không nhầm DNS với cân bằng tải HTTP, HTTPS và chứng chỉ TLS.
5. Kiểm tra thay đổi tên miền bằng `dig`, `nslookup`, `curl`; nhận biết `NXDOMAIN`, `SERVFAIL`, sai nameserver hoặc cache còn lưu bản ghi cũ.
6. Lập kế hoạch thay đổi, rollback, phân quyền, theo dõi hết hạn và kiểm soát rủi ro vận hành của DNS trong môi trường có nhiều dịch vụ Java.

**Điều kiện học trước:** hiểu HTTP/HTTPS, IP, TCP, domain và các thành phần VPC, ECS, ALB ở mức khái niệm. Các địa chỉ thuộc `example.com`, `example.net` trong bài là dữ liệu minh họa dành cho tài liệu; khi thực hành, sử dụng tên miền mà bạn sở hữu hoặc được ủy quyền quản lý.

## 2. DNS làm gì trong kiến trúc Alibaba Cloud?

Giả sử người dùng truy cập `https://api.example.com/api/orders`. Trình duyệt không thể dùng riêng chuỗi tên miền để thiết lập kết nối IP. Nó nhờ DNS tìm địa chỉ hoặc tên đích, sau đó thiết lập kết nối mạng và HTTPS.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Client as Browser / Java Client
    participant Resolver as Recursive DNS Resolver
    participant Auth as Authoritative DNS của zone
    participant ALB as Alibaba Cloud ALB
    participant App as Spring Boot
    User->>Client: Mở https://api.example.com
    Client->>Resolver: Hỏi A/AAAA cho api.example.com
    alt Không có cache phù hợp
        Resolver->>Auth: Truy vấn bản ghi theo delegation
        Auth-->>Resolver: CNAME hoặc A/AAAA, TTL
    end
    Resolver-->>Client: Kết quả DNS sau khi truy vấn cần thiết
    Client->>ALB: HTTPS tới đích được phân giải
    ALB->>App: Forward theo listener/rule/server group
    App-->>ALB: HTTP response
    ALB-->>Client: HTTPS response
```

Đây là sơ đồ logic rút gọn: recursive resolver có thể cần lần lượt truy vấn root, TLD, authoritative nameserver và đi theo chuỗi CNAME đến khi nhận được địa chỉ IP. Resolver cũng có thể đã cache kết quả nên không hỏi lại authoritative nameserver cho mỗi request.

**Các lớp không thay thế nhau:**

| Lớp | Giải quyết vấn đề | Không tự giải quyết |
| --- | --- | --- |
| **DNS authoritative** | Hostname trỏ tới địa chỉ/hostname đích nào, thông tin mail/validation ra sao | Chạy ứng dụng, chọn backend theo HTTP path |
| **Recursive resolver và cache** | Tìm câu trả lời DNS và tái sử dụng theo TTL | Cam kết mọi client nhận bản ghi mới cùng thời điểm |
| **VPC route/Security Group** | Có đường IP và cho phép lưu lượng tới đích không | Cấp chứng chỉ TLS hoặc sửa lỗi bản ghi DNS |
| **ALB/SLB** | Chấp nhận kết nối, cân bằng tải đến backend, health check theo tính năng | Đăng ký tên miền, quản lý delegation tại registrar |
| **TLS certificate** | Chứng minh danh tính hostname và mã hóa HTTPS | Phân giải hostname sang IP |
| **Spring Boot** | Xử lý API và phân quyền nghiệp vụ | Tự tạo bản ghi DNS công cộng |

**Định hướng thực hành:** DNS phục vụ client truy cập `api.example.com`; ALB đưa request tới nhiều phiên bản backend Spring Boot; RDS lưu dữ liệu và OSS lưu object. Không dùng bản ghi DNS như một giải pháp thay thế cho health check, tự động mở rộng hoặc kiểm soát quyền của các dịch vụ này.

## 3. Registrar, authoritative DNS, resolver và zone

### 3.1. Registrar khác DNS hosting

**Registrar** là đơn vị nơi bạn đăng ký hoặc gia hạn quyền sử dụng tên miền `example.com`. **DNS hosting** là hệ thống lưu các bản ghi authoritative của zone. Hai chức năng này có thể thuộc cùng một nhà cung cấp hoặc hai nhà cung cấp khác nhau.

Nếu bạn mua tên miền từ nhà đăng ký khác, vẫn có thể sử dụng Alibaba Cloud DNS làm DNS hosting khi tên miền và tính năng được hỗ trợ. Bạn cần khai báo zone trong dịch vụ DNS, lấy **nameserver (NS)** mà dịch vụ cung cấp và cập nhật delegation tại registrar/registry theo quy trình tương ứng.

Chỉ tạo bản ghi trong Alibaba Cloud DNS **chưa đủ** nếu ngoài Internet vẫn ủy quyền tên miền cho nameserver cũ. Resolver sẽ hỏi hệ thống authoritative theo delegation thực tế, không tự biết bạn vừa tạo một zone trên Alibaba Cloud.

### 3.2. Authoritative và recursive là hai vai trò khác nhau

- **Authoritative DNS:** giữ dữ liệu gốc có thẩm quyền cho một zone, ví dụ `api.example.com CNAME → hostname của ALB`.
- **Recursive resolver:** được client hỏi, thực hiện truy vấn tới authoritative servers (hoặc trả lời từ cache).
- **Stub resolver:** thành phần trên thiết bị/OS hoặc trong runtime gửi yêu cầu phân giải đến recursive resolver.
- **DNS cache:** dữ liệu đã phân giải được lưu tạm theo TTL và chính sách triển khai của resolver, hệ điều hành, browser hoặc JVM.

Truy vấn từ browser tới recursive resolver có thể được xử lý bởi nhà mạng, hệ điều hành, mạng doanh nghiệp hay dịch vụ DNS resolver khác. Vì vậy, sửa một bản ghi có thể được người dùng ở các mạng khác nhau nhìn thấy ở những thời điểm khác nhau.

Một dịch vụ có tên **Public DNS resolver** (nếu được sử dụng) là vai trò phân giải truy vấn cho client; cần phân biệt với việc **quản lý authoritative zone** của domain trong Alibaba Cloud DNS. Tương tự, **Private DNS** phục vụ độ phân giải tên nội bộ theo phạm vi VPC được cấu hình, không mặc nhiên xuất bản bản ghi ra Internet.

### 3.3. Zone và tên bản ghi

Với zone `example.com`:

| Tên bản ghi ở giao diện | FQDN tương ứng | Ý nghĩa |
| --- | --- | --- |
| `@` (theo cách ký hiệu của nhiều DNS console) | `example.com` | Domain gốc (*zone apex*) |
| `www` | `www.example.com` | Web frontend |
| `api` | `api.example.com` | API backend |
| `admin.staging` | `admin.staging.example.com` | Admin của môi trường staging |
| `_acme-challenge.api` | `_acme-challenge.api.example.com` | Ví dụ bản ghi xác minh tên miền |

**FQDN** là *Fully Qualified Domain Name*, tên miền đầy đủ. Một số giao diện nhập phần **host/record name** tương đối với zone, trong khi các công cụ khác yêu cầu tên đầy đủ. Đọc nhãn trong Console để tránh vô tình tạo `api.example.com.example.com`.

## 4. Delegation: làm thế nào để Internet biết nameserver nào có thẩm quyền?

Luồng đơn giản khi chuyển DNS hosting:

1. Tài khoản có quyền sở hữu/quản trị `example.com` tại registrar.
2. Tạo hoặc thêm zone `example.com` vào Alibaba Cloud DNS theo cách dịch vụ hỗ trợ.
3. Dịch vụ cung cấp bộ authoritative nameserver áp dụng cho zone. Ghi nhận **chính xác các NS đó**, không tự đoán tên hay sao chép bộ NS của domain khác.
4. Chuẩn bị đầy đủ các bản ghi cần giữ lại từ DNS hosting cũ, gồm web, email, verification, API và các subdomain được delegate.
5. Tại registrar, cập nhật nameserver của domain để delegation từ zone cha trỏ đến NS mới theo quy trình chính thức.
6. Kiểm tra từ **parent delegation** và truy vấn trực tiếp authoritative nameserver mới.
7. Theo dõi truy vấn từ nhiều resolver, dịch vụ web/email và giữ thông tin rollback cho tới khi ổn định.

```mermaid
flowchart TD
    Domain["Tên miền example.com"] --> Registrar["Registrar / cấu hình delegation"]
    Registrar --> Parent["Registry/TLD: .com"]
    Parent --> NS["Authoritative NS của Alibaba Cloud DNS"]
    NS --> Zone["Zone example.com"]
    Zone --> Rec["api, www, MX, TXT, CAA..."]
```

**Lưu ý khi chuyển nameserver:** giá trị NS trong parent zone có thể tồn tại trong cache của recursive resolver. Nếu domain bật DNSSEC, thay đổi nameserver/DNS operator còn có thể liên quan đến **DS** ở parent và chuỗi tin cậy ký số. Không chuyển NS mà bỏ qua kế hoạch DNSSEC. Các zone con được delegate riêng cũng cần rà soát NS tương ứng.

**Nếu domain đã có email hoạt động:** ưu tiên sao chép và kiểm tra `MX`, `TXT` liên quan SPF/DKIM/DMARC trước khi thay NS. Một lần đổi DNS hosting thiếu mail records có thể làm email thất bại trong khi website vẫn hoạt động.

## 5. Những loại bản ghi quan trọng

### 5.1. Bảng loại record và mục đích

| Loại | Chức năng | Ví dụ minh họa | Tình huống |
| --- | --- | --- | --- |
| **A** | Hostname → IPv4 | `dev.example.com → 192.0.2.10` | Test với IP tĩnh/EIP của ứng dụng |
| **AAAA** | Hostname → IPv6 | `ipv6.example.com → 2001:db8::10` | Dịch vụ và đường mạng hỗ trợ IPv6 |
| **CNAME** | Alias từ hostname sang hostname khác | `api.example.com → ALB-DNS-NAME` | Gắn subdomain với DNS name do ALB cung cấp |
| **MX** | Xác định máy chủ nhận email và độ ưu tiên | `example.com → mail.example.net`, priority `10` | Mail service |
| **TXT** | Chuỗi văn bản cho xác minh/chính sách | `_acme-challenge.api` hoặc SPF | Chứng minh sở hữu domain, email authentication |
| **CAA** | Chính sách CA được phép phát hành certificate | `0 issue "letsencrypt.org"` | Giới hạn certificate issuance theo cấu hình |
| **NS** | Ủy quyền/khai báo nameserver cho zone hoặc zone con | `dev.example.com → nameserver của dev` | Delegation |
| **SRV** | Quảng bá dịch vụ theo port/protocol và priority/weight | `_sip._tcp.example.com` | Một số dịch vụ discovery |
| **SOA** | Metadata có thẩm quyền về zone | Server chính, thông số zone | Do hệ thống quản lý trong nhiều dịch vụ |

Những IP `192.0.2.10` và `2001:db8::10` dành cho tài liệu; không dùng như địa chỉ Internet thật. `ALB-DNS-NAME` là ký hiệu để thay bằng **DNS name thực tế do ALB Console cung cấp**. Cú pháp nhập giá trị, các loại record hỗ trợ và hạn mức TTL phải kiểm tra theo phiên bản Alibaba Cloud DNS/zone đang dùng.

### 5.2. A và AAAA: trỏ tới địa chỉ IP

**A record** đặt địa chỉ IPv4; **AAAA record** đặt địa chỉ IPv6. Đối với một ECS có **EIP tĩnh** được duy trì, A record có thể phù hợp cho lab hoặc hệ thống đơn giản. Nếu ECS thường xuyên được thay thế và IP đổi, cấu hình trỏ trực tiếp tới IP instance dễ gây gián đoạn.

Một hostname có thể có nhiều địa chỉ A/AAAA theo cấu hình DNS. Tuy nhiên, trả về nhiều IP không đồng nghĩa mọi backend được health check hoặc phân phối request cân bằng. Client và resolver lựa chọn địa chỉ theo cách riêng; cần cơ chế health/routing phù hợp nếu muốn dùng nhiều endpoint.

### 5.3. CNAME: alias cho một hostname

CNAME cho phép `api.example.com` chỉ tới DNS name của ALB; resolver sau đó tiếp tục phân giải target để lấy địa chỉ IP. Điều này giúp hostname public ổn định trong khi endpoint load balancer được Alibaba Cloud quản lý.

**Hai giới hạn quan trọng của CNAME:**

1. Tên có CNAME thông thường **không được có thêm các record loại khác cùng tên**, theo nguyên tắc DNS. Vì vậy, không thêm cả CNAME lẫn TXT/MX/A ở cùng owner name.
2. **Zone apex** `example.com` cần có các bản ghi bắt buộc như SOA/NS, nên không thể dùng CNAME chuẩn tại apex. Một số DNS provider có cơ chế alias/flattening riêng; chỉ dùng nếu dịch vụ/loại zone hiện tại có hỗ trợ chính thức, không mặc định nó tồn tại trên Alibaba Cloud DNS.

Đối với ứng dụng web, phương án dễ quản lý là `www.example.com` hoặc `api.example.com` trỏ CNAME tới ALB; domain apex có thể dùng cấu hình chuyển hướng web hoặc cơ chế bản ghi tương ứng nếu nhà cung cấp hỗ trợ. HTTP redirect và DNS record là hai lớp khác nhau.

### 5.4. MX và TXT: không được quên email

Nếu domain cũng dùng email, việc thay DNS cần giữ các record:

- **MX:** tên mail exchanger và số priority, không phải IP của máy chủ trực tiếp trong giá trị record theo kiểu A.
- **SPF** trong TXT: khai báo nguồn gửi mail được ủy quyền theo cơ chế email.
- **DKIM** trong TXT: public key hoặc thông tin xác minh chữ ký tùy mail provider.
- **DMARC** trong TXT ở `_dmarc.example.com`: chính sách đánh giá và báo cáo email authentication.
- **TXT verification:** record do dịch vụ thứ ba yêu cầu để chứng minh quyền sở hữu domain.

Ví dụ **chỉ dành cho domain không gửi mail**:

```text
Host: @
Type: TXT
Value: "v=spf1 -all"
```

Không sao chép ví dụ trên cho domain đang gửi email hợp lệ, vì nó thể hiện chính sách SPF từ chối tất cả nguồn gửi. Với mail provider cụ thể, lấy giá trị MX/SPF/DKIM/DMARC từ hướng dẫn của nhà cung cấp đó.

### 5.5. CAA và xác minh chứng chỉ

CAA giúp công bố CA nào có thể phát hành chứng chỉ cho domain, tùy cơ chế của certificate authority và quy tắc thừa kế CAA. Việc quản lý CAA sai có thể khiến quy trình phát hành hoặc gia hạn certificate thất bại. Bản ghi TXT xác minh tên miền (ví dụ DNS challenge của ACME) cũng có thể cần khi tạo certificate cho subdomain/wildcard.

Không nhầm hai quy trình:

- **DNS xác minh chủ sở hữu:** cung cấp TXT/CNAME theo yêu cầu của hệ thống xác minh.
- **TLS certificate:** chứng chỉ phải bao phủ hostname và được cấu hình đúng tại ALB/endpoint HTTPS.

Một hostname phân giải đúng không chứng minh certificate hợp lệ; kiểm tra cả SAN/CN, chuỗi tin cậy, thời gian hiệu lực và listener TLS.

### 5.6. NS và SOA: cần thao tác thận trọng

NS ở parent xác định tên nameserver có thẩm quyền cho zone. NS bên trong zone còn có thể dùng cho delegation tới subzone, theo khả năng của hệ thống. SOA chứa metadata của zone và thường được hệ thống DNS hosting tạo/quản lý.

Trong lab quản lý record thông thường, không chỉnh NS/SOA khi chưa hiểu rõ mục tiêu. Đặc biệt, thay đổi NS tại registrar không giống việc thêm một bản ghi NS vào zone hiện tại.

## 6. TTL, cache và độ trễ khi thay DNS

**TTL (Time To Live)** là giá trị thời gian, thường tính bằng giây, cho biết dữ liệu DNS có thể được giữ trong cache theo cơ chế resolver. Ví dụ một record có `TTL = 300` thường có nghĩa câu trả lời có thể được cache khoảng **5 phút** kể từ thời điểm resolver nhận nó. TTL không phải cam kết mọi client đều truy vấn lại đúng sau 300 giây kể từ khi người quản trị nhấn Save.

```mermaid
sequenceDiagram
    participant Admin as Người quản trị
    participant Auth as Authoritative DNS
    participant Resolver as Recursive resolver
    participant Client as Client
    Client->>Resolver: Hỏi api.example.com
    Resolver->>Auth: Query khi chưa có cache
    Auth-->>Resolver: Target A, TTL 3600
    Resolver-->>Client: Target A
    Admin->>Auth: Đổi target sang B
    Client->>Resolver: Hỏi lại trước khi cache hết hạn
    Resolver-->>Client: Target A còn cache
    Note over Resolver: Khi TTL cũ hết, truy vấn lại
    Resolver->>Auth: Query
    Auth-->>Resolver: Target B
    Resolver-->>Client: Target B
```

### 6.1. Vì sao nói “DNS propagation” không phải là một lần đồng bộ toàn cầu?

Authoritative DNS có thể đã phản hồi record mới, nhưng recursive resolver vẫn giữ **record cũ** tới khi cache hết hiệu lực. Ngoài ra:

- Hệ điều hành, browser, proxy và **JVM** có thể cache DNS theo chính sách riêng.
- Một kết nối TCP/HTTP keep-alive đã mở có thể tiếp tục dùng IP cũ dù DNS đã thay đổi.
- Một số resolver có chính sách làm mới/stale answer khác nhau trong tình huống lỗi.
- `NXDOMAIN` và câu trả lời không có record cũng có thể bị **negative caching** theo thông số DNS.

Vì vậy, đừng mô tả “bản ghi thay đổi đồng thời trên toàn thế giới” hoặc coi TTL là thời gian downtime/cutover chính xác.

### 6.2. Lựa chọn TTL theo mục tiêu

| Tình huống | TTL gợi ý để cân nhắc | Đánh đổi |
| --- | --- | --- |
| Record ổn định, ít thay đổi | Tương đối dài khi dịch vụ cho phép | Ít truy vấn, cache lâu hơn |
| Chuẩn bị chuyển endpoint/cutover | Giảm TTL trước ngày thay đổi, ví dụ 300 giây | Dễ cập nhật nhanh hơn sau khi cache cũ hết; truy vấn tăng |
| Record thử nghiệm liên tục | Ngắn trong giới hạn dịch vụ | Thuận lợi kiểm thử nhưng không ép mọi client cập nhật tức thì |
| Cắt chuyển đã hoàn tất | Tăng TTL lại khi ổn định | Giảm số lần truy vấn và tính biến động |

**Kế hoạch chuyển endpoint:** nếu trước đó TTL cũ là 3600 giây, nên giảm TTL đủ sớm để những resolver đang lưu câu trả lời TTL cũ có cơ hội hết cache. Giảm TTL ngay lúc đổi target không xóa các entry đã được cache với TTL cũ.

## 7. Gắn tên miền API Spring Boot với Alibaba Cloud ALB

Giả sử có ba thành phần:

- `api.example.com` là tên public của REST API.
- **ALB** có DNS name được cung cấp sau khi tạo và cấu hình load balancer.
- Hai bản sao Spring Boot chạy trên ECS hoặc workload được ALB hỗ trợ, cổng backend `8080`, có endpoint `/api/ping`.

Kiến trúc:

```mermaid
flowchart TB
    Browser["Client HTTPS\napi.example.com"] --> DNS["Alibaba Cloud DNS\napi CNAME → ALB hostname"]
    DNS -. "Kết quả DNS" .-> Browser
    Browser -->|HTTPS 443| ALB["ALB listener + TLS certificate"]
    subgraph VPC["VPC / vùng chạy ứng dụng"]
      ALB -->|"Forward /api/*"| AppA["Spring Boot A:8080"]
      ALB -->|"Forward /api/*"| AppB["Spring Boot B:8080"]
      AppA --> RDS[("RDS private")]
      AppB --> RDS
    end
```

Đường nét đứt thể hiện DNS cung cấp thông tin phân giải tên; luồng HTTPS từ client đi **trực tiếp tới endpoint được phân giải của ALB**, không chuyển request HTTP qua server DNS.

### 7.1. Những bước cấu hình cốt lõi

1. Tạo backend Java và cấu hình health endpoint an toàn để ALB kiểm tra. Xác nhận ứng dụng lắng nghe đúng port.
2. Tạo ALB phù hợp với yêu cầu public/private, Region, vSwitch và zone; cấu hình server group/backend targets và health check.
3. Cấu hình HTTPS listener cho hostname `api.example.com`, chứng chỉ có hiệu lực và quy tắc forward về server group.
4. Lấy **DNS name chính xác của ALB** trong Console.
5. Tại zone `example.com` trong Alibaba Cloud DNS, tạo **CNAME record** với host `api` và target là DNS name của ALB nếu cách ánh xạ này được sản phẩm ALB hỗ trợ.
6. Đặt TTL phù hợp, lưu record; kiểm tra **authoritative response** và từ recursive resolver.
7. Truy cập `https://api.example.com/api/ping`, xác nhận TLS, HTTP status, backend log và ALB health.
8. Tích hợp metric, log, cảnh báo cho ALB và ứng dụng; ghi lại owner của domain và lịch gia hạn certificate.

**Không đặt CNAME tới địa chỉ IP**: CNAME target là hostname. Không cố sao chép IP hiện tại trả về khi phân giải ALB thành A record nếu Alibaba Cloud quản lý IP của ALB và có thể thay đổi chúng.

### 7.2. Địa chỉ public và private khác nhau

Public ALB phục vụ client Internet khi cấu hình đầy đủ. Internal ALB hoặc endpoint nội bộ không thể được client Internet truy cập chỉ nhờ tạo A/CNAME công cộng. Phải có đường mạng hợp lệ, IP/endpoint và chính sách truy cập phù hợp.

Ngược lại, nếu API chỉ phục vụ mạng nội bộ doanh nghiệp, cân nhắc **Private DNS** hoặc zone/record nội bộ gắn với VPC và thiết kế VPN/CEN tương ứng, tránh xuất bản địa chỉ private trong public DNS mà không hiểu phạm vi sử dụng.

### 7.3. Cấu hình HTTPS cần xác minh điều gì?

| Hạng mục | Kiểm tra |
| --- | --- |
| Tên miền | Client gọi đúng `api.example.com` |
| DNS | CNAME trả đúng hostname ALB; không có CNAME loop |
| Listener | ALB lắng nghe HTTPS 443 và forward theo rule |
| TLS | Certificate hợp lệ cho `api.example.com`, được gia hạn đúng hạn |
| Backend | ALB health check pass, Security Group/NACL và port đúng |
| Ứng dụng | Spring Boot phản hồi HTTP đúng, hiểu `Host` và forwarded headers khi cần |
| Bảo mật | Không mở thẳng cổng backend ra Internet nếu kiến trúc chỉ cho vào qua ALB |

**TLS có hai đoạn có thể khác nhau:** client ↔ ALB dùng HTTPS, còn ALB ↔ backend có thể dùng HTTP hoặc HTTPS tùy listener/server group, yêu cầu mã hóa nội bộ và tính năng sản phẩm. Kết thúc TLS ở ALB không thay cho kiểm tra phân quyền tại Spring Boot.

## 8. Quản lý record trên Alibaba Cloud DNS có kiểm soát

Tên mục trong Console có thể thay đổi, nhưng thao tác nghiệp vụ thường theo luồng: chọn domain/zone → xem record hiện có → thêm/chỉnh sửa/xóa record → lưu → xác minh authoritative DNS → xác minh ứng dụng.

Trước khi tạo record, ghi lại:

- **Zone**: ví dụ `example.com`.
- **Record name**: `api` hay `www`; hiểu ký hiệu `@` cho apex.
- **Type**: A/AAAA/CNAME/TXT/MX... theo chức năng.
- **Value/target**: IP, FQDN, TXT token, hoặc mail exchanger đúng định dạng.
- **TTL** và tùy chọn routing line/weight nếu dịch vụ có.
- **Environment**, owner, lý do, hạn sử dụng, cách rollback.

### 8.1. Mẫu sơ đồ bản ghi của một sản phẩm

| Host trong zone `example.com` | Type | Target minh họa | Chức năng |
| --- | --- | --- | --- |
| `www` | CNAME | DNS hostname frontend được provider cung cấp | Web frontend |
| `api` | CNAME | DNS hostname của ALB | Spring Boot API |
| `docs` | CNAME | DNS hostname của hệ thống tài liệu | Tài liệu |
| `verify` | TXT | Token xác minh từ dịch vụ | Domain verification |
| `@` | MX | Mail exchanger theo mail provider | Email |
| `_dmarc` | TXT | DMARC policy đã được phê duyệt | Email security |

Không thể sao chép nguyên bảng vì `target` cần lấy từ sản phẩm thật. Record `MX` phải có priority theo cú pháp giao diện. Các mục `@` ở đây cùng owner name có thể mang nhiều loại hợp lệ như MX/TXT, nhưng **không đặt CNAME chuẩn tại apex**.

### 8.2. Tách staging và production

Ví dụ:

```text
api.example.com              -> Production ALB DNS name
api.staging.example.com      -> Staging ALB DNS name
admin.staging.example.com    -> Admin staging endpoint
www.example.com              -> Production frontend
```

Đây là cách tổ chức hostname, không phải quy định bắt buộc. Staging có thể nằm trên VPC, account hoặc Region riêng; bản ghi DNS chỉ là điểm đặt tên. Cần kiểm soát truy cập staging bằng authentication/VPN/IP restrictions phù hợp thay vì tin rằng subdomain có chữ `staging` là riêng tư.

Đối với mỗi record production, có thể lưu mô tả trên hệ thống quản lý hạ tầng gồm mục đích, người chịu trách nhiệm, dịch vụ đích, loại chứng chỉ và kế hoạch rollback. Có thể dùng Infrastructure as Code khi tài nguyên DNS được provider hỗ trợ để giảm chỉnh sửa tay.

### 8.3. Quy tắc thao tác an toàn

1. **Đọc bản ghi hiện tại** và lưu lại cấu hình trước khi sửa.
2. Xác nhận đúng **Alibaba Cloud account**, domain/zone và môi trường.
3. Kiểm tra xung đột record, đặc biệt A với CNAME cùng hostname.
4. Tạo thay đổi tối thiểu, không xóa bản ghi email/verification khi không thuộc phạm vi.
5. Kiểm tra câu trả lời authoritative và truy vấn qua recursive resolver.
6. Thử chức năng thật ở application layer qua HTTPS; kiểm tra log/metric.
7. Theo dõi TTL cũ, giữ endpoint cũ đủ lâu để phục vụ client còn cache.
8. Ghi nhận thay đổi và phản hồi khi có sự cố.

**Phân quyền:** tài khoản vận hành DNS nên dùng RAM user/role và policy phù hợp thay vì chia sẻ credential đặc quyền. Pipeline tự động quản lý DNS cũng cần phạm vi tối thiểu theo tài nguyên/hành động được RAM hỗ trợ. Thao tác xóa zone, đổi NS, đổi MX hoặc giảm TTL diện rộng cần được review theo mức độ tác động.

## 9. Routing theo đường phân giải và cân bằng tải thực sự khác nhau

Một số DNS hosting cung cấp chính sách phân giải theo nhà mạng/khu vực, trọng số hoặc khả năng health monitoring tùy gói và loại record. Các tính năng này có thể hỗ trợ traffic steering ở cấp **DNS answer**, nhưng hoạt động khác với load balancer xử lý mỗi HTTP request.

| Cơ chế | Ra quyết định khi nào? | Có kiểm tra backend từng request? | Điểm cần chú ý |
| --- | --- | --- | --- |
| **DNS record A/CNAME thông thường** | Khi resolver truy vấn | Không | Cache và TTL |
| **DNS weighted/line-based routing** nếu hỗ trợ | Khi authoritative DNS trả lời theo policy | Thường không | Trọng số ở câu trả lời, caching và phân bố resolver |
| **DNS health-based failover** nếu được bật/hỗ trợ | Khi hệ thống giám sát DNS điều chỉnh câu trả lời | Không bảo đảm cho từng request | Thời gian phát hiện + TTL + cache |
| **ALB** | Khi kết nối/request đi vào ALB | Health check target theo cấu hình, routing theo tính năng | Backend readiness, listener, network, session |
| **Global Accelerator hoặc cơ chế phân phối toàn cầu** | Theo dịch vụ edge/traffic routing | Tùy tính năng | Cần kiểm tra riêng mô hình định tuyến và chi phí |

Nếu hai ALB cùng xuất hiện trong DNS round robin hoặc weighted records, số request thực tế **không nhất thiết đúng tỷ lệ weight** vì recursive resolver có thể cache, nhiều client dùng chung một resolver, client giữ kết nối hoặc nhận danh sách IP khác nhau.

### 9.1. Khi nào dùng DNS routing?

DNS routing phù hợp để phân giải vào nhóm endpoint khác nhau theo chính sách được dịch vụ hỗ trợ hoặc làm thành phần của kế hoạch chuyển vùng, nhưng cần:

- Endpoint đích đang chạy và có health check giám sát riêng.
- TTL và hành vi cache phù hợp mức thời gian chuyển đổi mong đợi.
- Luồng HTTPS/certificate hoạt động với **cùng hostname** trên các endpoint.
- Session, dữ liệu RDS, object OSS, queue và cache có chiến lược nhất quán khi chuyển vùng.
- Kế hoạch rollback và đo lường từ nhiều mạng/recursive resolvers.

Không thiết kế “HA đa Region” chỉ bằng cách thêm hai A record. Nếu RDS và OSS chưa có phương án dữ liệu liên vùng, client chuyển sang vùng khác có thể vẫn gặp lỗi hoặc dữ liệu không đồng bộ.

### 9.2. Khi nào ALB phù hợp hơn?

Đối với nhiều bản sao Spring Boot trong cùng kiến trúc backend, ALB thường là nơi quản lý server group, health check và forwarding HTTP(S). DNS chỉ cần trỏ hostname tới ALB. Khi thêm/bớt instance, rollout hoặc auto scaling, bạn thường không cần sửa record DNS cho từng backend.

## 10. DNS công cộng và DNS riêng trong VPC

Ứng dụng Java có nhiều kiểu tên cần phân giải:

1. **Public hostname** như `api.example.com` cho client Internet.
2. **Private endpoint của RDS/managed service**, được sử dụng trong môi trường mạng và Region phù hợp.
3. **Tên nội bộ do tổ chức tự quản lý** như `payment.internal.example.com`, cần khả năng phân giải riêng trong VPC hoặc mạng hybrid.
4. **Tên trong container/Kubernetes** như service discovery của cluster, sử dụng cơ chế DNS riêng của nền tảng.

**Private DNS** hay dịch vụ private zone/resolution phù hợp cho các tên nội bộ khi được Alibaba Cloud hỗ trợ và liên kết đúng VPC. Nó không tự mở đường TCP giữa các VPC: nếu service ở mạng khác, vẫn cần route qua VPC peering, CEN, VPN hoặc kết nối thích hợp; Security Group và quyền dịch vụ phải cho phép.

### 10.1. Split-horizon DNS và trùng tên

Một tổ chức có thể có câu trả lời khác nhau cho cùng hostname tùy client nằm ở mạng nội bộ hay Internet. Đây là mô hình *split-horizon DNS*. Ví dụ, `api.example.com` có thể được public resolver trả về endpoint public, còn private resolver trong VPC trả về endpoint private theo thiết kế.

Lợi ích là giữ hostname nhất quán ở tầng ứng dụng. Rủi ro là:

- Client ở mạng khác nhau nhìn thấy địa chỉ khác nhau và khó debug nếu không biết resolver được sử dụng.
- Một zone private trùng tên zone public có thể làm các subdomain khác không phân giải như mong đợi nếu thiếu bản ghi hoặc cơ chế forwarding.
- Nếu một JVM/container dùng resolver không đúng, API có thể gọi nhầm endpoint public hoặc không có câu trả lời.

Khi điều tra, luôn ghi **client ở đâu, hỏi resolver nào và nhận câu trả lời nào**. Đối chiếu tên miền private với luồng route, không chỉ đối chiếu DNS record.

### 10.2. DNS không phải cơ chế phân quyền

Dù `db.internal.example.com` chỉ phân giải trong VPC, vẫn cần bảo vệ database bằng private connectivity, allowlist/Security Group, TLS và tài khoản database. Tương tự, đừng đặt bí mật vào TXT record; thông tin DNS công cộng có thể được bất kỳ người dùng Internet nào truy vấn.

## 11. DNS và ứng dụng Java/Spring Boot

Trong Java, DNS thường được gọi gián tiếp khi HTTP client, JDBC driver, SDK hoặc gRPC client cần kết nối tới hostname. Runtime có thể sử dụng resolver và cache của JVM/OS/thư viện, vì vậy thay DNS không nhất thiết làm toàn bộ request mới chuyển sang IP mới ngay.

### 11.1. Ví dụ quan sát kết quả phân giải

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

public class DnsLookupDemo {
    public static void main(String[] args) throws UnknownHostException {
        String host = args.length > 0 ? args[0] : "api.example.com";
        InetAddress[] addresses = InetAddress.getAllByName(host);

        System.out.println("Host: " + host);
        Arrays.stream(addresses)
                .map(InetAddress::getHostAddress)
                .forEach(System.out::println);
    }
}
```

Chương trình trên cho thấy **kết quả do môi trường Java hiện tại nhận được**. Nó không trực tiếp hỏi authoritative nameserver, không trả toàn bộ record CNAME/MX/TXT và không chứng minh endpoint HTTP hoạt động. Nếu hostname `api.example.com` chưa được cấu hình thực, ví dụ sẽ báo `UnknownHostException`.

### 11.2. HTTP client, DNS và connection pooling

Ví dụ gọi API theo **hostname**, giữ giới hạn kết nối/thời gian rõ ràng:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ApiCaller {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/api/ping"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
```

Đoạn mã giả định hostname và HTTPS endpoint đã có. **Khi DNS đổi target**, HTTP client có thể tiếp tục dùng connection đã mở. Chính sách caching/connection pooling khác nhau giữa `java.net.http.HttpClient`, Apache HttpClient, Reactor Netty, OkHttp, gRPC và JDBC driver.

Không tự thêm một JVM flag DNS TTL tùy tiện dựa trên công thức từ bài blog cũ: việc cache tên do security property/JDK/runtime và thư viện điều khiển, phải kiểm chứng theo phiên bản đang dùng. Đối với ứng dụng quan trọng, thử nghiệm thay endpoint thật trong staging và quan sát khi client mở kết nối mới.

### 11.3. Spring Boot khi đứng sau ALB

Spring Boot cần hiểu URL và scheme phía client khi request đi qua reverse proxy. Ví dụ client dùng `https://api.example.com` nhưng ALB forward HTTP nội bộ; nếu ứng dụng tự sinh redirect URL hoặc link tuyệt đối theo request, phải cấu hình forwarded headers một cách phù hợp và tin cậy đúng proxy.

Có thể xem xét cấu hình do Spring Boot hỗ trợ, ví dụ:

```properties
server.forward-headers-strategy=framework
management.endpoints.web.exposure.include=health,info
```

Đây là **gợi ý cấu hình** cho một kiến trúc dùng proxy đáng tin cậy, không phải yêu cầu bắt buộc trong mọi môi trường. Kiểm tra việc ALB gửi các header phù hợp, và không tin header do client tự giả mạo nếu đường mạng cho phép đi thẳng vào backend. Đừng công khai chi tiết actuator nhạy cảm chỉ để kiểm tra DNS.

## 12. Thực hành truy vấn và kiểm chứng DNS

### 12.1. Linux/macOS với dig

Các lệnh sau chỉ minh họa, thay `example.com` bằng tên miền lab thật:

```bash
# NS của zone theo resolver đang sử dụng
dig NS example.com +short

# A/AAAA của hostname
dig A api.example.com +noall +answer
dig AAAA api.example.com +noall +answer

# Theo dõi CNAME và câu trả lời liên quan
dig CNAME api.example.com +noall +answer

# TTL còn lại theo resolver
dig A api.example.com +noall +answer

# Truy vấn resolver cụ thể để so sánh cache
dig @1.1.1.1 api.example.com A +noall +answer

# Xem chuỗi delegation (khi mạng cho phép)
dig +trace api.example.com
```

Chú ý lệnh `dig CNAME` trả lời CNAME nếu tồn tại, còn lệnh `dig A` có thể hiển thị chuỗi CNAME kèm địa chỉ cuối theo resolver. Nếu name thuộc domain chưa cấu hình, nhận NXDOMAIN/NODATA là điều bình thường.

Để kiểm tra trực tiếp authoritative nameserver, lấy **NS thực tế** từ delegation và truy vấn:

```bash
dig @ns-from-zone-delegation.example.net api.example.com A +noall +answer
```

Tên `ns-from-zone-delegation.example.net` là placeholder; phải thay bằng server thực. So sánh câu trả lời authoritative với resolver công cộng giúp phát hiện DNS đã cập nhật tại nguồn nhưng vẫn còn cache bên ngoài.

### 12.2. Windows với nslookup

```powershell
nslookup -type=NS example.com
nslookup -type=A api.example.com
nslookup -type=CNAME api.example.com
nslookup -type=TXT example.com
```

`nslookup` là công cụ tiện dụng nhưng output và khả năng quan sát TTL/delegation khác `dig`. Khi cần điều tra sâu, dùng các công cụ có thể chỉ định resolver/record type và lưu lại output từ nhiều mạng.

### 12.3. Kiểm tra HTTPS sau khi phân giải

```bash
# Kiểm tra DNS rồi tới HTTP/TLS
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.com/api/ping

# Chỉ xem header/redirect khi endpoint hỗ trợ HEAD
curl -I https://api.example.com/
```

Nếu DNS đúng nhưng HTTPS thất bại, đọc lỗi cụ thể: timeout kết nối, TLS certificate mismatch, HTTP 502/503, HTTP 404 hoặc HTTP 403. Không gộp tất cả vào “DNS chưa propagate”.

Để kiểm thử ALB mới **trước khi cutover DNS**, có thể dùng chế độ ép phân giải của `curl` với địa chỉ IP kiểm thử hợp lệ và hostname giữ nguyên cho TLS/SNI. Tuy nhiên với ALB được quản lý có thể có nhiều IP/đường mạng động, nên ưu tiên cơ chế staging/preview được dịch vụ hỗ trợ và không đưa IP tạm vào DNS production.

## 13. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Điều cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| `NXDOMAIN` cho `api.example.com` | Record không tồn tại trong zone đang có thẩm quyền; sai host/name | `dig +trace`, kiểm tra zone và NS |
| `SERVFAIL` | Resolver không hoàn tất truy vấn, có thể do DNSSEC/delegation/authoritative outage | So sánh resolver, xem DS/DNSSEC, hỏi NS trực tiếp |
| Authoritative trả target mới nhưng client vẫn thấy cũ | Cache TTL cũ hoặc lớp cache khác | `dig @authoritative` và `dig @recursive` |
| Bản ghi có trong Console nhưng Internet không thấy | Registrar vẫn delegate NS cũ hoặc đang sửa sai zone/account | Kiểm tra NS tại parent và authoritative thực |
| CNAME trỏ nhầm hostname/loop | Target sai hoặc alias vòng | Truy vấn CNAME, theo chuỗi resolution |
| DNS trả IP nhưng `curl` timeout | Route, SG/NACL, ALB listener, endpoint, server | Kiểm tra TCP/HTTPS, ALB health và log |
| HTTPS báo certificate mismatch | Certificate không chứa hostname hoặc listener sai | Kiểm tra SNI, certificate SAN, HTTPS listener |
| ALB trả 502/503 | Backend target unhealthy hoặc routing/backend gặp lỗi | ALB target health, SG, Spring Boot logs |
| Email hỏng sau đổi NS | Thiếu MX/TXT, bản ghi sai priority, DKIM/SPF/DMARC thiếu | `dig MX/TXT` và dashboard mail provider |
| DNS nội bộ phân giải khác ngoài Internet | Private zone/split-horizon/resolver khác nhau | Ghi vị trí client và resolver, tra private zone |
| Cập nhật record nhưng Java vẫn gọi IP cũ | JVM/HTTP client DNS cache, connection pooling | Log IP đích, thử kết nối mới, xem cấu hình client |
| Bản ghi validation không được nhận | TXT/CNAME sai host, token có khoảng trắng hoặc cache | Truy vấn record type từ authoritative NS |
| Domain hoạt động lúc được lúc không | NS khác nhau trả dữ liệu không đồng nhất, backend/ALB một phần lỗi | Hỏi từng authoritative NS, kiểm tra health |
| DNS trả nhiều IP nhưng chỉ một IP hoạt động | Dịch vụ đích không đồng nhất; thiếu health failover | Kiểm tra từng endpoint theo cơ chế an toàn |

**Quy trình điều tra tuần tự:**

1. Ghi rõ FQDN, loại record, thời điểm, client network và resolver.
2. Kiểm tra registrar delegation/parent NS, sau đó hỏi authoritative nameserver.
3. So sánh kết quả resolver đang dùng với authoritative, xem TTL.
4. Nếu IP/hostname đích đúng, chuyển sang kiểm tra VPC route, ALB listener, TLS, Security Group và backend.
5. Kiểm tra log ứng dụng Java, metric ALB và request ID để xác định tầng hỏng.
6. Sửa đúng root cause; chạy lại kiểm tra DNS **và** HTTP/ứng dụng, ghi kết quả sau thay đổi.

## 14. An toàn, quản trị và vận hành DNS

DNS là một thành phần hạ tầng nhạy cảm: thay đổi một CNAME có thể chuyển người dùng tới endpoint khác; thay một NS có thể ảnh hưởng toàn bộ domain; sai MX/TXT có thể ảnh hưởng email.

**Kiểm soát tối thiểu nên có:**

- **Bảo vệ registrar:** MFA, tài khoản riêng cho quản trị domain, hạn chế người được đổi nameserver/transfer domain, theo dõi thời hạn gia hạn và bật cơ chế khóa domain nếu nhà đăng ký hỗ trợ.
- **Bảo vệ Alibaba Cloud DNS:** RAM least privilege, tránh API AccessKey dài hạn không cần thiết, giám sát thay đổi record/zone, kiểm tra lịch sử thay đổi hoặc audit log theo khả năng dịch vụ.
- **Quản trị thay đổi:** lưu bản ghi cũ, owner, lý do, rollout, TTL, cách rollback; review những thay đổi tới NS/MX/TXT/CNAME production.
- **DNSSEC:** đánh giá khả năng ký zone, DS ở parent và quy trình rollover khi dịch vụ/đăng ký hỗ trợ; cấu hình sai DNSSEC có thể gây `SERVFAIL` diện rộng.
- **CAA/TLS:** quản lý CA được phép cấp certificate, kiểm tra hạn chứng chỉ và tự động gia hạn phù hợp.
- **Không công bố bí mật:** TXT dùng cho token xác minh theo yêu cầu, không dùng để lưu mật khẩu/API key. Dữ liệu DNS công cộng có thể bị truy vấn rộng rãi.
- **Theo dõi hoạt động:** health endpoint được bảo vệ, ALB/CloudMonitor metrics, log ứng dụng SLS, cảnh báo domain/certificate và lỗi phân giải.
- **Đánh giá chi phí:** registrar renewal, gói DNS, số lượng query hoặc tính năng nâng cao, ALB, EIP, traffic, logging và các dịch vụ liên quan có thể phát sinh phí riêng.

**Chủ sở hữu và phạm vi:** mỗi domain và subdomain quan trọng nên có người chịu trách nhiệm, mục đích, dịch vụ đang sử dụng và thời gian rà soát. Xóa record vì “không biết ai dùng” có thể làm hỏng một webhook, đường callback, xác thực certificate hoặc quy trình nhận email.

## 15. Kịch bản chuyển API sang ALB mới mà giảm gián đoạn

**Bối cảnh:** `api.example.com` đang trỏ tới ALB cũ, nhóm cần chuyển sang ALB mới để nâng cấp hạ tầng Java. Mục tiêu là thay endpoint với khả năng rollback và giữ dữ liệu.

### 15.1. Chuẩn bị trước ngày cutover

1. Xác minh ALB mới chạy đúng listener, HTTPS certificate, health check và rule.
2. Chạy smoke test Spring Boot qua endpoint staging/preview, bao gồm tạo/đọc đơn hàng và truy cập RDS/OSS.
3. Kiểm tra khả năng tương thích dữ liệu: hai phiên bản ứng dụng có thể cùng tồn tại nếu rollout chồng lấn hay không?
4. Ghi lại CNAME/A hiện hành, TTL cũ, quyền sửa DNS, người chịu trách nhiệm và cách rollback.
5. Giảm TTL **đủ sớm** trước cutover nếu dịch vụ hỗ trợ, để phần lớn cache cũ có thời gian hết hiệu lực.
6. Đặt giám sát lỗi HTTP, độ trễ, trạng thái ALB target, JVM và business metric trước khi thay DNS.

### 15.2. Thực hiện và theo dõi

```mermaid
flowchart LR
  Prep["ALB mới được test"] --> TTL["Giảm TTL từ trước"]
  TTL --> Update["Đổi CNAME api"]
  Update --> Auth["Hỏi authoritative NS"]
  Auth --> Resolver["Hỏi các resolver tiêu biểu"]
  Resolver --> HTTPS["Kiểm tra HTTPS + nghiệp vụ"]
  HTTPS --> Decision{"Có lỗi vượt ngưỡng?"}
  Decision -->|Có| Rollback["Khôi phục CNAME cũ và xử lý cache"]
  Decision -->|Không| Stable["Giám sát đến khi traffic ổn định"]
```

DNS cutover **không chuyển mọi kết nối ngay lập tức**. Các kết nối TCP có thể tiếp tục tới ALB cũ, resolver còn cache câu trả lời cũ và client có thể thử lại theo cơ chế riêng. Vì vậy, giữ ALB cũ hoạt động đủ thời gian theo rủi ro đã phân tích; chỉ tháo tài nguyên khi metric cho thấy traffic cũ đã giảm và bạn có thể chấp nhận phần còn lại.

Nếu gặp sự cố, đổi CNAME về ALB cũ là thao tác rollback cấu hình, nhưng **cache đã nhận target mới không bị xóa tức thì**. Cần dự trù cả hai endpoint cùng phục vụ trong giai đoạn chuyển tiếp, đặc biệt với webhook, client mobile giữ connection và các hệ thống cần dữ liệu nhất quán.

### 15.3. DNS không thay cho thiết kế dữ liệu

Dù hai ALB cùng dùng hostname và certificate hợp lệ, chuyển giữa hai Region vẫn cần chiến lược DB replication/restore, object storage, message queue và session state. Không kết luận đã đạt disaster recovery chỉ nhờ chuyển được CNAME sang một IP khác.

## 16. Lab tổng hợp: xuất bản API Java với tên miền riêng

**Yêu cầu lab:** Có tài khoản Alibaba Cloud thử nghiệm được phép sử dụng, tên miền lab do bạn quản lý hoặc được ủy quyền, VPC và backend Spring Boot hoạt động, ngân sách phù hợp. Có thể triển khai phần kiểm tra DNS độc lập nếu chưa tạo ALB để tránh chi phí không cần thiết.

### 16.1. Bản thiết kế mẫu

```text
Domain / zone:       example.com (thay bằng domain lab thật)
API hostname:        api.example.com
Frontend hostname:   www.example.com
Backend:             order-service Spring Boot
Entry point:         ALB HTTPS listener 443
Target:              DNS hostname thực do ALB cung cấp
Record:              api  CNAME  <real-alb-dns-name>
TTL:                 ví dụ 300 giây, nếu gói dịch vụ hỗ trợ
Backend service:     ECS/SAE/ACK theo mô hình đã chọn
Database:            RDS private endpoint
Object storage:      OSS, phân quyền RAM theo nhu cầu
```

### 16.2. Các bước kiểm chứng

1. Xác minh domain thuộc quyền quản lý hợp lệ và zone dùng authoritative NS nào.
2. Tạo/kiểm tra zone trong Alibaba Cloud DNS, không thay NS production khi chưa chuẩn bị đầy đủ record hiện hữu.
3. Tạo `api` CNAME tới **hostname ALB thực**, chọn TTL phù hợp.
4. Kiểm tra `dig CNAME api.DOMAIN` trên authoritative DNS.
5. Kiểm tra `dig A api.DOMAIN` qua một hoặc nhiều recursive resolver.
6. Dùng `curl` truy cập HTTPS endpoint và xác nhận certificate/HTTP status.
7. Trong Spring Boot, ghi request log có correlation ID nhưng không log credential.
8. Tạo thử một record riêng cho môi trường staging, thay target trong lab, so sánh câu trả lời từ authoritative và resolver khi TTL còn/chưa còn hiệu lực.
9. Thử một lỗi có kiểm soát, ví dụ record trỏ tới hostname sai trong **lab**, ghi lại `NXDOMAIN`/HTTP failure và khôi phục.
10. Lưu báo cáo sơ đồ, bảng record, TTL, kết quả truy vấn, phương án rollback, cảnh báo chi phí và dọn tài nguyên thử nghiệm không còn dùng.

**Không dùng domain production để chủ động làm sai nameserver hoặc tạo vòng CNAME**. Nếu tài khoản không được phép quản lý một domain public, có thể thực hành phân tích DNS bằng một zone lab riêng hoặc mẫu câu trả lời theo thiết kế, ghi rõ phần chưa được chạy thực tế.

### 16.3. Ma trận nghiệm thu

| Kiểm thử | Bằng chứng | Kết quả mong đợi |
| --- | --- | --- |
| Delegation đúng | NS theo parent và authoritative phù hợp | Resolver tìm được zone do DNS hosting quản lý |
| CNAME đúng | `dig CNAME` đến NS authoritative | Target là hostname ALB đã cấu hình |
| Phân giải dùng được | `dig A/AAAA` hoặc truy vấn qua resolver | Có kết quả phù hợp endpoint thực tế |
| HTTPS hoạt động | `curl -v` + response API | Certificate hợp lệ, response HTTP đúng |
| Backend healthy | ALB health và Spring Boot logs | Request được forward tới app |
| Record thay đổi | Snapshot trước/sau và câu trả lời DNS | Thấy hành vi cache theo TTL |
| Lỗi có thể chẩn đoán | Output `dig`/`curl`, cấu hình liên quan | Biết lỗi ở DNS, TLS, ALB hay app |
| Rollback | Khôi phục target cũ trong lab | Có bằng chứng target cũ được phục hồi sau cache |
| Phân quyền và chi phí | Danh sách RAM role, ngân sách và tài nguyên | Quyền tối thiểu; không để lại tài nguyên thừa |

### 16.4. Câu hỏi kiểm tra

1. Vì sao tạo record trên Alibaba Cloud DNS chưa đủ nếu registrar chưa delegate NS về đó?
2. Khác biệt giữa authoritative DNS, recursive resolver và một Private DNS zone trong VPC là gì?
3. Vì sao nên dùng CNAME cho `api.example.com` khi ALB cung cấp DNS name?
4. Vì sao không thể đặt CNAME chuẩn tại zone apex `example.com`?
5. TTL 300 giây có bảo đảm mọi client chuyển target trong đúng 5 phút sau khi Save không?
6. Tại sao một HTTP client Java vẫn gửi request tới IP cũ sau khi DNS đã thay đổi?
7. Những record nào cần kiểm tra trước khi đổi DNS hosting cho domain đang dùng email?
8. Có thể phân biệt `NXDOMAIN`, `SERVFAIL` và HTTPS certificate mismatch bằng lệnh nào?
9. Khi nào DNS routing có thể hỗ trợ traffic steering và khi nào cần ALB health check?
10. Nếu phải chuyển ALB sang Region khác, bạn sẽ xử lý RDS, OSS, session state và rollback thế nào?

**Tiêu chí hoàn thành:** người học giải thích được delegation; thiết kế record cho ứng dụng; kiểm chứng trả lời authoritative và recursive; triển khai được hostname HTTPS tới ALB/Spring Boot; nhận diện TTL/cache; chẩn đoán lỗi theo tầng; và có kế hoạch thay đổi DNS bảo mật, có rollback, giám sát và dự toán chi phí.

## 17. Nguồn tài liệu cần đối chiếu khi triển khai thật

Ưu tiên tài liệu chính thức theo từng sản phẩm và Region:

- **Alibaba Cloud DNS — Domain/zone management:** thêm domain, quản lý zone, authoritative nameserver và delegation.
- **Alibaba Cloud DNS — DNS record types và record management:** các loại A, AAAA, CNAME, MX, TXT, CAA, NS, hỗ trợ record name, TTL và routing policies.
- **Alibaba Cloud DNS — DNS resolution policies và troubleshooting:** phân giải theo line/weight/health khi tính năng được cung cấp, hành vi authoritative và cache.
- **Alibaba Cloud DNS Private DNS/PrivateZone:** phạm vi VPC, private records, resolver rules và split-horizon nếu có.
- **Alibaba Cloud ALB / SLB — Domain mapping, server groups, listeners, certificates:** DNS name của load balancer, health checks và HTTPS.
- **Alibaba Cloud RAM và audit:** quyền quản trị zone/record, bảo vệ tài khoản và lịch sử thay đổi.
- **Alibaba Cloud Certificate Management / DNSSEC (nếu hỗ trợ):** xác minh tên miền, CAA, phát hành/gia hạn TLS và chuỗi tin cậy.
- **Java/Spring Boot networking:** DNS cache theo JDK/client, HTTP connection pooling, TLS và forwarded headers ở proxy.

**Nguyên tắc thực hành:** mỗi lần một tên miền không phục vụ ứng dụng đúng cách, hãy hỏi lần lượt: **registrar delegate tới nameserver nào → authoritative NS trả record gì → recursive resolver còn cache gì → client kết nối tới IP/hostname nào → TLS/ALB/backend trả kết quả gì?** Chuỗi kiểm tra này giúp tách rõ vấn đề DNS khỏi vấn đề cân bằng tải, mạng và mã ứng dụng.
