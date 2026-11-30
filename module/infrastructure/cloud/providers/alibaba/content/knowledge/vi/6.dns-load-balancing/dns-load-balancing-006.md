# ALB cho HTTP, HTTPS và định tuyến theo host hoặc path

## 1. Bài toán: một cổng vào cho nhiều dịch vụ web

Một ứng dụng thương mại điện tử trên **Alibaba Cloud** có giao diện web, API đặt hàng, trang quản trị và dịch vụ nội dung tĩnh. Nếu mỗi dịch vụ phải có một IP công khai, chứng chỉ HTTPS, bộ kiểm tra sức khỏe và quy trình triển khai riêng, số thành phần phải vận hành tăng nhanh. **Application Load Balancer (ALB)** cung cấp một điểm vào ở tầng ứng dụng (Layer 7), nhận request HTTP/HTTPS, kiểm tra điều kiện như tên miền (**Host**) hoặc đường dẫn (**Path**), rồi chuyển request tới nhóm backend tương ứng.

Trong chương **DNS và cân bằng tải** của module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng hạ tầng từ tài khoản/RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, sự kiện, giám sát và chi phí. ALB thường đứng trước ECS, ứng dụng trên ACK hoặc các backend được hỗ trợ; nó giúp sử dụng cùng tên miền và chứng chỉ cho nhiều workload trong khi vẫn phân tách triển khai và mở rộng.

Sau bài này, bạn có thể:

- Phân biệt ALB (Layer 7) với DNS, các kiểu load balancer khác và web server của ứng dụng.
- Tạo ALB, HTTP/HTTPS listener, server group và health check; phân biệt **internet-facing** với **internal**.
- Hiểu TLS termination, certificate cho nhiều host và cách chuyển HTTP sang HTTPS.
- Thiết kế luật định tuyến theo **Host**, **Path**, kết hợp Host + Path và **priority**.
- Phân biệt **forward**, **redirect**, **rewrite** và **fixed response**, kể cả giới hạn theo phiên bản ALB.
- Thử các ca đúng/sai: `/api` so với `/api/*`, host không khớp, backend unhealthy, DNS/CNAME, TLS và 502/503/504.
- Theo dõi QPS, latency, lỗi, log truy cập và lập dự toán chi phí ALB.

**Phạm vi:** bài tập trung vào listener HTTP/HTTPS và routing theo Host/Path. QUIC, ALB Ingress cho ACK, WAF và API gateway được nhắc tới khi có liên quan, nhưng không thay thế nội dung thiết kế rule cơ bản.

## 2. Các thành phần của ALB

~~~mermaid
flowchart TB
    U["Người dùng / trình duyệt"] --> DNS["DNS: www.example.com / api.example.com"]
    DNS --> ALB["ALB: Internet-facing hoặc Internal"]
    ALB --> L80["HTTP listener :80"]
    ALB --> L443["HTTPS listener :443 + TLS certificate"]
    L80 -. "Redirect 301 / 302" .-> L443
    L443 --> R["Forwarding rules: priority, Host, Path"]
    R --> W["sg-web: ECS Web"]
    R --> API["sg-api: ECS / ACK API"]
    R --> ADMIN["sg-admin: dịch vụ quản trị"]
    R --> FALLBACK["Default server group / catch-all"]
~~~

| Thành phần | Vai trò | Câu hỏi kiểm tra |
| --- | --- | --- |
| **ALB instance** | Điểm tiếp nhận lưu lượng, gắn VPC, vSwitch/AZ và kiểu mạng | Công khai Internet hay chỉ nội bộ? Có đủ AZ và IP trống? |
| **DNS CNAME** | Gắn tên miền doanh nghiệp với DNS name do ALB cấp | Tên miền được sở hữu và phân giải đúng? |
| **Listener** | Tiếp nhận protocol + port, ví dụ HTTP:80 hoặc HTTPS:443 | Có listener đúng port, certificate và TLS policy? |
| **Forwarding rule** | Match request/response theo condition và thực hiện action | Host/Path/priority có khớp như thiết kế? |
| **Default rule** | Xử lý request không khớp custom inbound rule | Default server group trả gì khi sai host/path? |
| **Server group** | Tập backend được ALB chuyển request tới | Backend type, protocol, port, weight có đúng? |
| **Health check** | Xác định server có đủ điều kiện nhận request mới | Path, Host, method, port, status code và SG? |
| **Certificate / TLS security policy** | Xác thực tên miền và mã hóa phía client | Chứng chỉ có hiệu lực, khớp SNI/host và TLS policy? |
| **Logs / metrics** | Quan sát request, backend latency, trạng thái | SLS, CloudMonitor đã bật và có cảnh báo? |

**ALB không tự tạo backend web.** Server group cần có ECS/ENI/ECI, địa chỉ IP, Function Compute hoặc kiểu backend khác được edition hỗ trợ; backend phải chạy ứng dụng và nghe trên cổng đã cấu hình.

## 3. Phân biệt ALB, DNS, CLB và NLB

**DNS** dịch tên miền thành đích kết nối (ở đây là DNS name của ALB). DNS không đọc HTTP Host/Path và không thay ALB để quyết định chuyển `/api/orders` sang nhóm API.

**ALB** hoạt động ở Layer 7, hiểu HTTP/HTTPS, header, path, query string tùy phiên bản. **Network Load Balancer (NLB)** phù hợp hơn với cân bằng tải Layer 4 và workload TCP/UDP cần thông lượng lớn; **Classic Load Balancer (CLB)** có khả năng Layer 4/7 truyền thống nhưng mô hình rule và listener không giống ALB.

| Nhu cầu | Thành phần phù hợp để đánh giá | Lý do |
| --- | --- | --- |
| Cùng một hostname, `/api/*` và `/static/*` sang hai backend | **ALB** | Có path-based routing |
| `api.example.com` và `admin.example.com` dùng cùng điểm vào HTTPS | **ALB** | Host matching và nhiều certificate |
| Cân bằng tải TCP thuần túy không phụ thuộc URL | **NLB** (hoặc loại phù hợp) | Định tuyến Layer 4 |
| Phân giải tên miền ra điểm vào ứng dụng | **DNS** | Phải có tên miền và record |
| Quản lý request Kubernetes Ingress trên ACK | **ALB Ingress Controller** | Đồng bộ ingress rules thành cấu hình ALB khi hỗ trợ |
| API cần xác thực, quota và quản trị API sản phẩm ở mức cao | Xem thêm **API Gateway** | Nhu cầu quản lý API khác với thuần cân bằng tải |

Không xem một dịch vụ là lựa chọn duy nhất trước khi xác định protocol, topology VPC, yêu cầu bảo mật và kiểu backend.

## 4. Chọn network type, Region và Availability Zone

Khi tạo instance, chọn Region gần workload và phù hợp quy định dữ liệu. ALB kết nối tới các backend theo khả năng từng server group và Region. **Internet-facing ALB** có điểm vào từ Internet qua EIP; **internal ALB** dành cho lưu lượng private từ các mạng có đường kết nối hợp lệ.

### 4.1. Internet-facing hay internal?

- **Internet-facing:** ví dụ web thương mại điện tử cho khách hàng; cần DNS công khai, HTTPS, WAF/anti-abuse phù hợp, kiểm soát EIP và egress.
- **Internal:** ví dụ cổng vào API riêng giữa các dịch vụ hoặc mạng doanh nghiệp kết nối qua VPN/Express Connect/CEN; vẫn cần certificate nếu sử dụng HTTPS.
- Không bật internet-facing chỉ vì muốn test từ máy cá nhân; có thể dùng mạng/VPN và tài nguyên lab private khi phù hợp.

### 4.2. Nhiều AZ

Alibaba Cloud khuyến nghị ALB chạy trên **từ hai AZ khi Region có đủ AZ**, chọn vSwitch riêng tại mỗi AZ để giảm rủi ro một AZ lỗi. Với instance ALB đã nâng cấp, sản phẩm cần IP trong mỗi vSwitch cho VIP và local IP, nên dành đủ IP trống; tài liệu gợi ý ít nhất tám IP trong mỗi vSwitch. Backend cũng cần được rải đủ AZ; chỉ có ALB nhiều AZ không bảo vệ được ứng dụng nếu mọi server ở cùng một AZ.

Ví dụ lab trong Region Singapore (`ap-southeast-1`) dùng VPC `vpc-shop`, hai vSwitch thuộc AZ khác nhau, hai ECS web và hai ECS API. Các tên trong bài **chỉ là minh họa**, không phải ID instance hay AZ thật.

## 5. Listener: HTTP và HTTPS có gì khác?

Một **listener** xác định protocol và port nhận request. Các cấu hình điển hình:

| Listener | Port thường gặp | Chức năng điển hình |
| --- | ---: | --- |
| **HTTP** | 80 | Redirect tới HTTPS, hoặc nhận traffic nội bộ khi có lý do rõ |
| **HTTPS** | 443 | TLS handshake, xác minh certificate, giải mã HTTP request và áp dụng forwarding rule |
| **QUIC** | Theo cấu hình | Workload hỗ trợ QUIC; ngoài phạm vi bài này |

Một HTTPS listener phải gắn **server certificate** và chọn **TLS security policy** tương ứng. ALB có thể nhận HTTPS từ client và chuyển tiếp bằng HTTP tới backend, hoặc dùng HTTPS tới backend nếu server group/cấu hình hỗ trợ. Đây là hai **đoạn kết nối riêng biệt**:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant A as ALB HTTPS :443
    participant B as Backend :8080
    C->>A: TLS handshake + SNI
    A-->>C: Server certificate hợp lệ
    C->>A: GET /api/orders, Host: api.example.com
    A->>A: Match rule và chọn server group
    A->>B: HTTP hoặc HTTPS theo backend config
    B-->>A: HTTP 200 / JSON
    A-->>C: HTTPS 200 / JSON
~~~

TLS ở phía client **không bảo đảm** đoạn ALB → backend cũng được mã hóa. Khi có yêu cầu end-to-end encryption, bật backend HTTPS, chuẩn bị certificate và cách xác minh phù hợp, kiểm tra support của edition và dịch vụ.

### 5.1. Header phía proxy và vòng lặp redirect

Backend có thể nhận request HTTP từ ALB dù người dùng truy cập ALB qua HTTPS. Nếu ứng dụng chỉ nhìn scheme của kết nối nội bộ rồi ép HTTPS lần nữa, có thể tạo vòng lặp `301`/`302`. Bật và sử dụng **X-Forwarded-Proto**, **X-Forwarded-For**, **X-Forwarded-Port** khi listener hỗ trợ. Ứng dụng chỉ nên tin các proxy header được cấp qua ALB/proxy tin cậy; đừng tin giá trị do client trực tiếp tự gửi nếu backend còn mở truy cập bên ngoài.

Ví dụ ứng dụng nhận:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
X-Forwarded-Proto: https
X-Forwarded-Port: 443
X-Forwarded-For: 203.0.113.20
~~~

Các IP/host là dữ liệu giả lập; nội dung/header thực tế phụ thuộc listener và cách cấu hình.

## 6. HTTPS cho nhiều hostname: certificate và SNI

Một ALB HTTPS listener có **default server certificate**; có thể thêm **additional certificates** để phục vụ nhiều hostname trên cùng listener. ALB dựa trên thông tin TLS, bao gồm **SNI (Server Name Indication)**, để chọn certificate phù hợp. Sau khi TLS hoàn tất, rule theo **HTTP Host** mới quyết định backend. Đó là hai bước khác nhau.

Ví dụ:

| Client request | Certificate cần phủ | HTTP Host rule | Server group |
| --- | --- | --- | --- |
| `https://www.example.com/` | `www.example.com` | `www.example.com` | `sg-web` |
| `https://api.example.com/v1/orders` | `api.example.com` | `api.example.com` | `sg-api` |
| `https://admin.example.com/` | `admin.example.com` | `admin.example.com` | `sg-admin` |

Certificate **wildcard** như `*.example.com` có thể phủ `www.example.com` và `api.example.com`, nhưng **không** tự phủ `example.com` (apex) hoặc `sub.api.example.com`. Dùng certificate SAN hoặc nhiều certificate nếu có nhiều host. Theo dõi thời hạn, chuỗi tin cậy và chính sách TLS.

**Sai lầm thường gặp:** chỉ thêm Host forwarding rule cho `admin.example.com` nhưng quên certificate chứa tên miền đó. HTTP rule có thể đúng nhưng browser đã lỗi chứng chỉ **trước khi** gửi HTTP request.

**Edition:** Basic, Standard, WAF-enabled và Extensible có tập tính năng khác nhau. Những nội dung như mutual TLS (mTLS), loại rule condition, TLS security policy tùy chỉnh, fixed response, WAF có giới hạn theo edition. Luôn kiểm tra edition đang dùng và tài liệu chính thức trước khi đưa vào production.

## 7. Server group và health check

Server group chứa một hoặc nhiều backend; mỗi backend có **port** và **weight**. Có thể tạo nhiều nhóm cho những dịch vụ khác nhau rồi để forwarding rule chọn group phù hợp.

Ví dụ môi trường học:

| Server group | Loại | Backend giả định | Cổng | Health path |
| --- | --- | --- | ---: | --- |
| `sg-web` | Server/ECS | `web-a`, `web-b` | 8080 | `/health` |
| `sg-api` | Server/ECS | `api-a`, `api-b` | 9000 | `/healthz` |
| `sg-admin` | Server/ECS | `admin-a`, `admin-b` | 8081 | `/health` |
| `sg-fallback` | Server/ECS | Backend trả 404 an toàn | 8080 | `/health` |

Trong sản phẩm thật, tùy **server group type** và edition, các loại backend có thể gồm ECS/ENI/ECI (**Server**), địa chỉ IP (**IP Address**, có khả năng kết nối tới VPC khác/on-prem khi bật tính năng phù hợp), **Function Compute**, hoặc FQDN đối với edition hỗ trợ. Không coi mọi loại backend đều sẵn ở mọi edition.

**Weight** là trọng số điều phối giữa server khỏe trong cùng group; chẳng hạn weight 100 và 50 cho tỷ lệ mục tiêu khoảng 2:1, nhưng tỷ lệ request thực tế còn phụ thuộc connection reuse và session persistence. Weight 0 khiến server không nhận request mới. Với ứng dụng cần session, ưu tiên lưu session trong kho dùng chung; chỉ dùng sticky session khi nghiệp vụ cần.

### 7.1. Health check cần kiểm tra gì?

ALB có health check theo từng server group. Thông thường có thể cấu hình:

- **Protocol:** HTTP, HTTPS, TCP hoặc gRPC theo edition và nhóm backend.
- **Path:** ví dụ `/healthz` trả HTTP 200 không cần login.
- **Method:** HEAD hoặc GET cho HTTP/HTTPS; backend phải hỗ trợ method.
- **Host:** đặt Host header nếu virtual host backend yêu cầu hostname cụ thể.
- **Port, interval, timeout, healthy/unhealthy threshold**, dải status code chấp nhận.

Một health endpoint tốt trả 200 nhanh khi instance **sẵn sàng nhận request**, không gọi các dịch vụ ngoài không cần thiết và không tiết lộ thông tin nhạy cảm. Phân biệt **liveness** với **readiness**: một process còn chạy chưa chắc đã xử lý được order.

ALB kiểm tra sức khỏe qua các **local IP** thuộc vSwitch của instance nâng cấp; phiên bản cũ có thể dùng nguồn `100.64.0.0/10`. Mở SG/NACL/host firewall đúng nguồn health-check theo **thông tin instance**. Không cấp `0.0.0.0/0` cho backend chỉ để làm health check thành công.

**Điểm đặc biệt:** nếu tất cả backend trong **một server group** đồng loạt không khỏe, ALB có hành vi **fail-open**: nó vẫn có thể phân phối request tới các server đó để hạn chế gián đoạn. Vì vậy, `Unhealthy` trên toàn nhóm **không bảo đảm ALB chặn hết traffic**. Cần circuit breaker, phương án phục hồi và alert riêng. Nếu chỉ một số backend lỗi, ALB ưu tiên chuyển request mới tới backend khỏe.

### 7.2. Lỗi health check phổ biến

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Health check HTTP 404 | Path sai hoặc app chưa mở endpoint | Curl trực tiếp từ mạng phù hợp với đúng Host/port/path |
| HTTP 405 | Health check dùng HEAD nhưng app chỉ hỗ trợ GET | Đổi method phù hợp |
| HTTP 301/302 liên tục | Backend ép HTTPS/đường dẫn sai | Kiểm tra X-Forwarded-Proto, scheme, redirect |
| HTTP 401/403 | Health path có authentication | Tạo endpoint readiness giới hạn truy cập mạng nhưng không yêu cầu login |
| Timeout | SG/NACL/OS chặn nguồn ALB hoặc app quá chậm | Kiểm tra local IP/vSwitch và kết nối đến backend |
| Chỉ một AZ unhealthy | Backend/vSwitch/SG hoặc tuyến tại AZ đó lỗi | So sánh per-AZ, kiểm tra IP trống và logs |

## 8. Cơ chế forwarding rule: điều kiện, action và priority

Mỗi **forwarding rule** trên listener có:

1. **Điều kiện (condition):** Host/domain, Path, HTTP header và những điều kiện khác theo edition.
2. **Action:** `Forward to`, `Redirect to`, `Return Fixed Response`, `Rewrite`, thêm/xóa header… tùy edition.
3. **Priority:** **số nhỏ hơn có độ ưu tiên cao hơn**. ALB xét rule lần lượt, gặp rule khớp thì thực hiện action và dừng xét các rule sau.

ALB **không tự sắp theo đường dẫn cụ thể nhất**. Nếu đặt `/*` ưu tiên cao hơn `/api/v2/*`, rule tổng quát sẽ “nuốt” request của `/api/v2/*`.

Trong cùng một rule:

- **AND** giữa **loại condition khác nhau**, ví dụ `Host=api.example.com` **và** `Path=/v2/*`.
- **OR** giữa nhiều giá trị của **cùng loại condition**, ví dụ Host là `www.example.com` **hoặc** `shop.example.com`.
- Không có custom rule khớp thì **default forwarding rule** của listener xử lý request, thường forward tới server group mặc định. Default rule có ưu tiên thấp nhất, không thể xóa nhưng có thể đổi server group.

~~~mermaid
flowchart TD
    R["Request HTTPS tới ALB listener :443"] --> A{"Rule priority 1 khớp Host + Path?"}
    A -->|Có| S1["Chuyển tới target của rule 1"]
    A -->|Không| B{"Rule priority 2 khớp?"}
    B -->|Có| S2["Chuyển tới target của rule 2"]
    B -->|Không| C{"Các rule sau có khớp?"}
    C -->|Có| SN["Áp dụng action rule đầu tiên khớp"]
    C -->|Không| DEF["Default server group"]
~~~

**Kiểm soát an toàn:** default group nên trả phản hồi có chủ đích cho unknown host/path, thay vì vô tình gửi traffic của một host không thuộc ứng dụng vào backend quản trị.

## 9. Định tuyến theo Host: một ALB phục vụ nhiều miền

**Host-based routing** dựa trên tên miền trong HTTP request (ví dụ `api.example.com`). Dùng một ALB để phục vụ nhiều ứng dụng, mỗi ứng dụng có server group khác.

| Priority | Host condition | Path | Action |
| ---: | --- | --- | --- |
| 10 | `api.example.com` | Không giới hạn | Forward → `sg-api` |
| 20 | `admin.example.com` | Không giới hạn | Forward → `sg-admin` |
| 30 | `www.example.com` | Không giới hạn | Forward → `sg-web` |
| Default | Không khớp rule nào | Mọi path | Forward → `sg-fallback` |

Các số 10/20/30 chỉ là **priority minh họa**; không phải quota hoặc yêu cầu giá trị bắt buộc.

Khi cấu hình rule tại ALB console, chọn **Domain Name** và giá trị hostname chính xác. Với HTTPS, phải có certificate bao phủ các host. Mỗi hostname cần DNS record đúng để lưu lượng đến ALB.

### 9.1. Host wildcard

Ví dụ `*.example.com` có thể match nhiều subdomain. Nếu muốn `api.example.com` vào `sg-api` còn các subdomain khác vào `sg-web`, hãy đặt:

1. Rule `Host=api.example.com` với **priority cao hơn** (số nhỏ hơn).
2. Rule `Host=*.example.com` với priority thấp hơn.
3. Default catch-all có response an toàn.

Một request tới `www.example.com` không thể được đánh giá đúng chỉ nhờ certificate wildcard; **SNI/certificate** và **HTTP Host rule** là hai công đoạn khác nhau.

## 10. Định tuyến theo Path: một hostname phục vụ nhiều service

**Path-based routing** dùng đường dẫn URL để chọn backend; rất phù hợp khi frontend và API dùng cùng domain.

| Priority | Host | Path | Action |
| ---: | --- | --- | --- |
| 10 | `www.example.com` | `/api/v2/*` | Forward → `sg-api-v2` |
| 20 | `www.example.com` | `/api/*` | Forward → `sg-api` |
| 30 | `www.example.com` | `/static/*` | Forward → `sg-static` |
| 40 | `www.example.com` | `/*` | Forward → `sg-web` |
| Default | Không khớp | Bất kỳ | Forward → `sg-fallback` |

ALB so khớp **theo priority**. Vì `/api/v2/orders` cũng phù hợp điều kiện `/api/*`, phải để `/api/v2/*` có số priority thấp hơn (ở đây 10 trước 20).

### 10.1. Góc cạnh quan trọng: `/api` khác `/api/*`

Theo hướng dẫn lỗi routing của Alibaba Cloud, rule path `/api/*` **không khớp** request tới `/api` không có dấu `/` phía sau. Vì thế cần:

- Rule cho **Exact Path `/api`** và rule cho `/api/*`; hoặc
- Regex rõ ràng như `^/api(/.*)?$` **nếu edition hỗ trợ regex matching**, và đã kiểm thử không match `/apix`.

Tương tự, một rule `/shop/*` chưa chắc nhận `/shop`. Khi xây dựng URL API, hãy thử cả bản có/không có trailing slash, query string, chữ hoa/thường, URL-encoded path và trường hợp route không tồn tại.

### 10.2. Host + Path đồng thời

Muốn API v2 chỉ hoạt động dưới `api.example.com`, tạo **một rule**:

~~~text
Condition 1: Domain Name = api.example.com
AND
Condition 2: Path = /v2/*
Action: Forward to sg-api-v2
~~~

`https://api.example.com/v2/orders` khớp, nhưng `https://www.example.com/v2/orders` không khớp rule đó. Nếu muốn một Host trỏ vào backend khác khi path không đúng, cần rule kế tiếp hoặc default group được thiết kế rõ.

## 11. Phân biệt Forward, Redirect, Rewrite và Fixed Response

| Action | Trình duyệt có nhận URL mới? | Ví dụ |
| --- | --- | --- |
| **Forward to** | Không | `/api/*` tới `sg-api` |
| **Redirect to** | **Có**, trả HTTP 301/302 hoặc code hỗ trợ | HTTP → HTTPS hoặc apex → `www` |
| **Rewrite** | Không; ALB đổi URI/header trước khi gửi backend | `/api/orders` thành `/orders` cho API |
| **Return Fixed Response** | Trả response ngay tại ALB | 404/403 cho path/host không hợp lệ |

`Rewrite` và `Fixed Response` **phụ thuộc edition**; không copy rule từ Standard sang Basic mà không kiểm tra tính năng.

### 11.1. Ví dụ bỏ prefix bằng Rewrite

Một API backend chỉ có endpoint `/orders`, nhưng người dùng gọi `https://www.example.com/api/orders`.

~~~text
Condition:
  Host = www.example.com
  Path regex = ^/api/(.*)
Action:
  Rewrite Path = /${1}
  Forward to sg-api
~~~

Backend nhận `/orders` mà URL trên browser vẫn là `/api/orders`. Nếu dùng Redirect, browser sẽ nhận Location mới và phải gọi lại; khác nhau cả về trải nghiệm, cache, phương thức HTTP và SEO.

## 12. Redirect HTTP sang HTTPS đúng cách

Một kiến trúc phổ biến dùng **HTTPS listener :443** để phục vụ nội dung và **HTTP listener :80** chỉ redirect:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant H as ALB HTTP :80
    participant T as ALB HTTPS :443
    participant G as Backend server group
    B->>H: GET http://www.example.com/cart
    H-->>B: 301 Location: https://www.example.com/cart
    B->>T: GET https://www.example.com/cart
    T->>G: Forward theo Host/Path
    G-->>B: 200 nội dung cart
~~~

**Thứ tự tạo:**

1. Tạo listener HTTPS :443 với certificate và server group hoạt động.
2. Tạo listener HTTP :80.
3. Trên HTTP listener, tạo forwarding rule **Path `/*`** → **Redirect to**:
   - Protocol: `HTTPS`
   - Domain: `${host}`
   - Port: **`443` cố định**
   - Path: `${path}`
   - Query/Search: `${query}`
   - Status: **301** (permanent) hoặc **302** khi thử nghiệm.
4. Kiểm tra `Location` không thay domain/path/query bất ngờ, và HTTPS listener trả certificate hợp lệ.

**Đừng dùng `${port}` làm redirect port** nếu request đến từ :80. Biến đó có thể giữ nguyên `80` làm browser đến `https://domain:80/` và lỗi TLS. Trong production, thử 302 trước khi đổi 301 nếu còn khả năng thay đổi vì trình duyệt có thể cache 301.

Ví dụ lệnh kiểm tra sau khi DNS và HTTPS đã sẵn sàng:

~~~bash
curl -sSI http://www.example.com/cart
# Kỳ vọng HTTP 301/302 và Location: https://www.example.com/cart

curl -sSI https://www.example.com/cart
# Kỳ vọng HTTPS hợp lệ, mã HTTP theo ứng dụng, không redirect loop.
~~~

Các domain trong lệnh là **placeholder**. Không dùng `curl -k` để đánh giá thành công TLS trong production vì tùy chọn đó bỏ qua xác minh certificate.

## 13. DNS: trỏ hostname đến ALB như thế nào?

Một ALB instance có **DNS name** do Alibaba Cloud cung cấp. Khuyến nghị dùng **CNAME** từ domain doanh nghiệp tới DNS name ALB.

~~~text
www.example.com   CNAME  alb-xxxx.<region>.alb.aliyuncsslb.com
api.example.com   CNAME  alb-xxxx.<region>.alb.aliyuncsslb.com
admin.example.com CNAME  alb-xxxx.<region>.alb.aliyuncsslb.com
~~~

Ba bản ghi trên là ví dụ cách tổ chức; địa chỉ `alb-xxxx...` phải thay bằng **DNS name thật** copy từ console. Một tài khoản có thể dùng DNS provider khác Alibaba Cloud nếu quản lý bản ghi phù hợp.

**Cập nhật sản phẩm quan trọng:** Alibaba Cloud đã nâng cấp tên miền của ALB; **ALB mới không được sử dụng DNS name mặc định như địa chỉ website trực tiếp**. Truy cập thẳng vào tên miền ALB có thể nhận 403, trang từ chối hoặc redirect, kể cả khi listener/backend vẫn chạy. Test bằng **domain riêng đã CNAME đúng**, giữ Host/SNI phù hợp; DNS name ALB chỉ là đích của bản ghi CNAME.

### 13.1. Kiểm tra DNS và TLS

~~~bash
# Kiểm tra tên miền tùy môi trường có dig hoặc nslookup.
dig www.example.com CNAME
dig www.example.com
nslookup api.example.com

# Kiểm tra đúng Host, certificate và HTTP response.
curl -sv https://api.example.com/healthz -o /dev/null
~~~

DNS caching phụ thuộc **TTL**, resolver và nhà cung cấp DNS. Khi chuyển ALB hoặc cập nhật CNAME, đừng giả định mọi user đổi IP ngay lập tức. Không nên hardcode IP VIP/EIP của ALB vào A record công khai vì ALB có IP theo AZ và có thể thay đổi khi vận hành; CNAME giúp nhận những địa chỉ ALB đang được phục vụ.

**Apex/root domain (`example.com`)** có giới hạn CNAME theo chuẩn DNS; nếu muốn dùng apex, xem chức năng ALIAS/ANAME/CNAME flattening mà DNS provider hỗ trợ hoặc thiết kế redirect từ apex sang `www`. Không coi mọi DNS provider đều hỗ trợ CNAME tại apex.

### 13.2. Thử routing trước khi chuyển DNS

Khi có quyền truy cập tài nguyên lab, có thể dùng `curl --connect-to` để giữ nguyên URL Host/SNI nhưng kết nối tới DNS name ALB:

~~~bash
# Chỉ là mẫu; thay DNS name thật và hostname đã có certificate.
curl -sv \
  --connect-to api.example.com:443:alb-xxxx.ap-southeast-1.alb.aliyuncsslb.com:443 \
  https://api.example.com/healthz
~~~

Lệnh này giúp thử **Host và TLS name** là `api.example.com` trước lúc chuyển bản ghi DNS; không đảm bảo bỏ qua mọi chính sách truy cập của sản phẩm. Trước rollout thật, test lại bằng DNS công khai thông thường. Không truy cập bare ALB DNS name như hostname production.

## 14. Lab cấu hình: hai host và nhiều path trên một ALB

### 14.1. Mục tiêu

Triển khai ALB `alb-shop-lab` cho:

- `www.example.com/` → giao diện web (`sg-web`).
- `www.example.com/api/*` và `www.example.com/api` → backend API (`sg-api`).
- `api.example.com/v2/*` → API v2 (`sg-api-v2`).
- `admin.example.com/*` → trang quản trị (`sg-admin`) **có lớp xác thực riêng**.
- HTTP :80 → HTTPS :443.
- Host/path khác → trả 404 từ `sg-fallback` hoặc fixed response được edition hỗ trợ.

**Lưu ý:** `example.com` là tên minh họa. Bạn cần tên miền thuộc quyền quản lý và certificate hợp lệ mới làm lab công khai; nếu không, làm phần rule/backend trong môi trường được phê duyệt rồi ghi rõ giới hạn kiểm thử TLS/DNS.

### 14.2. Chuẩn bị

1. Một VPC và vSwitch ở **ít nhất hai AZ được hỗ trợ**, còn IP trống.
2. Các ECS/ENI/ECI hoặc backend được hỗ trợ, sẵn ứng dụng trả HTTP 200 cho `/health` và endpoint nghiệp vụ.
3. Security group backend cho phép traffic thực và health check từ local IP của ALB; không mở backend công khai khi không cần.
4. RAM principal có quyền tạo ALB, listener, server group, certificate và cấu hình DNS; không dùng AccessKey root trong ứng dụng.
5. Certificate có SAN cho các tên miền trên (hoặc certificate riêng theo host) trong Certificate Management Service.
6. Chọn **ALB Standard Edition** cho lab nếu cần rewrite/fixed response; xác nhận tính năng và Region.

### 14.3. Tạo server group

Tại **Server Load Balancer → Application Load Balancer → Server Groups**, tạo `sg-web`, `sg-api`, `sg-api-v2`, `sg-admin`, `sg-fallback`. Chọn **Server** type cho ECS lab; đặt backend port/weight; bật health check phù hợp.

Sau khi lưu, vào trang health check của mỗi group xác nhận server **Healthy**. Nếu backend trả 404 với `HEAD /health`, đổi method GET hoặc sửa endpoint, không vội vô hiệu hóa health check.

### 14.4. Tạo instance và listener

1. **ALB → Instances → Create ALB**: chọn Region/VPC, internet-facing hoặc internal theo mục tiêu, và ít nhất hai AZ nếu được hỗ trợ.
2. Tạo **HTTPS listener :443**, gắn default certificate, TLS security policy, chọn `sg-fallback` làm default group.
3. Gắn thêm certificate phù hợp `api.example.com` và `admin.example.com` nếu default certificate không bao phủ.
4. Tạo **HTTP listener :80** và cấu hình redirect HTTPS :443 theo mục 12.
5. Trong listener HTTPS, vào **Forwarding Rules**, thêm các rule theo bảng bên dưới.

### 14.5. Bảng rule trên HTTPS listener

| Priority | Host | Path | Action |
| ---: | --- | --- | --- |
| 10 | `api.example.com` | `/v2/*` | Forward → `sg-api-v2` |
| 20 | `admin.example.com` | `/*` | Forward → `sg-admin` |
| 30 | `www.example.com` | `/api` (exact) | Forward → `sg-api` |
| 40 | `www.example.com` | `/api/*` | Forward → `sg-api` |
| 50 | `www.example.com` | `/*` | Forward → `sg-web` |
| Default | Không khớp rule nào | Bất kỳ | Forward → `sg-fallback` |

Các priority đều mang tính minh họa. Với một server group trả JSON trên `/api/orders`, hãy xác nhận backend **có xử lý nguyên path `/api/orders`**. Nếu backend chỉ biết `/orders`, thêm rewrite đúng edition trước Forward. Nếu không cần rewrite, giữ path nguyên để đơn giản và dễ debug.

### 14.6. Cấu hình DNS

Tạo CNAME cho `www`, `api`, `admin` tới DNS name thật của ALB. Đợi DNS phân giải theo TTL, sau đó chạy acceptance tests. Không tạo trực tiếp A record trỏ cứng EIP theo AZ nếu có thể dùng CNAME.

### 14.7. Kiểm thử đầu-cuối

| ID | Request | Kỳ vọng |
| --- | --- | --- |
| T01 | `http://www.example.com/cart` | 301/302 tới `https://www.example.com/cart` |
| T02 | `https://www.example.com/` | `sg-web` |
| T03 | `https://www.example.com/api` | `sg-api`, không rơi vào default |
| T04 | `https://www.example.com/api/orders` | `sg-api` |
| T05 | `https://api.example.com/v2/orders` | `sg-api-v2` |
| T06 | `https://admin.example.com/` | `sg-admin`, còn yêu cầu auth ứng dụng |
| T07 | `https://unknown.example.com/` | Fallback/404 nếu DNS + certificate được chuẩn bị cho kiểm thử |
| T08 | `https://www.example.com/apix/orders` | Không khớp `/api/*`; đi theo web/default được thiết kế |
| T09 | Health check một API server thất bại | ALB dồn request mới sang backend khỏe; alert hoạt động |
| T10 | Cả server group unhealthy | Kiểm chứng hành vi fail-open và cảnh báo khẩn |
| T11 | Certificate của một host thiếu/không khớp | TLS fail trước HTTP routing; sửa certificate |

Để xác nhận **đúng backend** thay vì chỉ status 200, trong lab có thể cho các backend trả header như `X-Lab-Service: api-v2` hoặc JSON `{"service":"api-v2"}`. **Không** đưa private IP, secret hoặc hostname nội bộ nhạy cảm vào response công khai.

Ví dụ lệnh kiểm tra:

~~~bash
curl -si https://www.example.com/api
curl -si https://www.example.com/api/orders
curl -si https://api.example.com/v2/orders
curl -si https://admin.example.com/
curl -si https://www.example.com/apix/orders
~~~

Đây là các request minh họa; không có kết quả thật được giả định trước. Test với certificate hợp lệ và mạng đã cấu hình.

## 15. Bảo mật khi dùng ALB

| Rủi ro | Biện pháp |
| --- | --- |
| HTTP thuần cho dữ liệu đăng nhập | Redirect sang HTTPS, TLS policy an toàn; cân nhắc HSTS sau khi đã kiểm thử |
| Certificate sai tên hoặc hết hạn | Theo dõi certificate SAN/SNI, hạn sử dụng, chain và quy trình gia hạn |
| Backend có IP công khai mở trực tiếp | Đặt backend private nếu có thể; SG chỉ cho từ local IP ALB và điểm quản trị cần thiết |
| Host/path unknown rơi vào backend nhạy cảm | Default response có chủ đích; rule cụ thể ưu tiên cao hơn catch-all |
| Admin cùng ALB với public web | Thêm authentication, authorization, giới hạn nguồn/WAF; route riêng không phải ranh giới bảo mật đủ |
| Header X-Forwarded-* bị giả | Chỉ tin proxy chain được phép; backend không nhận request từ Internet trực tiếp |
| Health endpoint tiết lộ secrets | Trả trạng thái tối giản; giới hạn đường vào qua ALB; không xuất dump cấu hình |
| Lưu lượng bot/HTTP flood | WAF, rate limiting theo edition, CloudMonitor và giới hạn ở ứng dụng |
| App redirect loop | Đọc X-Forwarded-Proto đúng; kiểm thử cả HTTP→HTTPS và backend HTTPS |
| Session phụ thuộc một server | Shared session store hoặc cơ chế có chủ đích; không dựa hoàn toàn vào sticky session |

**WAF-enabled Edition** tích hợp Web Application Firewall theo sản phẩm; nếu cần kiểm tra SQL injection, XSS và bot, đánh giá edition/giải pháp WAF phù hợp. Tính năng WAF không thay việc sửa lỗ hổng trong ứng dụng.

## 16. Quan sát, log và xử lý sự cố

### 16.1. Cần bật gì?

- **CloudMonitor:** số request, kết nối, QPS, mã 4xx/5xx, độ trễ, trạng thái backend và hiệu năng.
- **ALB access logs qua Simple Log Service (SLS):** để tra `http_host`, `request_uri`, `status`, `upstream_status`, `request_time`, `upstream_response_time`, client IP và rule ID khi có.
- **Health checks:** theo server group, theo AZ và threshold; cảnh báo khi giảm số backend khỏe.
- **ActionTrail:** xem những thay đổi cấu hình có được ghi nhận: listener, certificate, rule, server group.
- **Ứng dụng/backend logs:** đối chiếu request ID/correlation ID; log an toàn, tránh token/cookie/dữ liệu cá nhân.

**Giới hạn của access log:** ALB chỉ ghi các **HTTP/HTTPS request thiết lập được** sau khi bật log; lỗi TCP connect và TLS handshake trước HTTP thường **không có bản ghi ALB access log**. Phải xem trình duyệt/client TLS debug, certificate và metric kết nối, thay vì kết luận “ALB không nhận request vì không thấy log”.

### 16.2. Bảng chẩn đoán

| Triệu chứng | Kiểm tra đầu tiên | Nguyên nhân thường gặp |
| --- | --- | --- |
| DNS không trỏ tới ALB | CNAME, TTL, resolver, domain ownership | Sai DNS name, cache, record cũ |
| Truy cập DNS name ALB nhận 403 | Dùng custom domain có CNAME | Chính sách mới không cho dùng bare ALB DNS như website |
| TLS certificate warning | Certificate mặc định/bổ sung, SAN, SNI, expiry | Host không được certificate bao phủ |
| 301/302 lặp vô hạn | `Location`, X-Forwarded-Proto, backend scheme | Redirect trên cả ALB và backend |
| `https://domain:80` | Redirect rule port | Dùng `${port}` thay vì `443` |
| `/api` trả 503 nhưng `/api/health` tốt | Rule cho `/api/*`, default group | `/api` không match pattern |
| Host `api.example.com` sang web | Host condition và priority, default | Wildcard/catch-all ưu tiên cao hơn |
| API 404 trên backend | `request_uri`, rewrite, backend route | Backend cần strip prefix hoặc route chưa tồn tại |
| Một số request 502 | `status` và `upstream_status`, backend log | ALB không nhận phản hồi hợp lệ hoặc backend tự trả 502 |
| 503 | Backend empty/weight 0, throttling, rule default | Không còn target hợp lệ hoặc giới hạn QPS |
| 504 | `upstream_response_time`, timeout, ứng dụng | Backend phản hồi chậm hoặc ALB kết nối backend timeout |
| Health check unhealthy | Path/method/port/Host, SG, ACL, local IP ALB | HEAD 405, 401, 404, timeout |
| 403 trên admin | WAF, ứng dụng auth, fixed response, default | Request có thể bị chặn đúng thiết kế |
| 5xx tăng theo AZ | Backend AZ, SG, health, mạng | Lỗi một AZ hoặc thiếu công suất |

**502/503/504 không đủ để chỉ kết luận lỗi ALB.** So sánh `status` với `upstream_status`: nếu backend tự trả 502/503/504 và ALB chuyển nguyên status, sửa backend; nếu ALB không chuyển được request tới upstream, kiểm tra health/network/timeout và listener.

### 16.3. Một runbook 8 bước

1. Xác định request lỗi với **timestamp UTC, hostname, path, method, response status và request ID** của ứng dụng nếu có.
2. Kiểm tra CNAME thực tế, TTL, certificate/SNI; tách lỗi DNS/TLS trước HTTP.
3. Xác nhận instance ALB, network type, Region, listener protocol/port đang hoạt động.
4. Đọc forwarding rules theo priority, tìm **rule đầu tiên** match Host + Path; xác định default nếu không match.
5. Xem server group được forward, target/port/weight và health check theo backend/AZ.
6. Đối chiếu SG/NACL, local IP ALB, host firewall và khả năng backend lắng nghe.
7. Tra SLS access log (`http_host`, `request_uri`, `status`, `upstream_status`, latency), cùng backend logs và CloudMonitor.
8. Sửa **nhỏ nhất** tại đúng lớp, kiểm thử positive/negative và lưu diff, người phê duyệt, kế hoạch rollback.

Ví dụ lọc SLS cần tùy index của Logstore; một mẫu query theo trường là:

~~~text
http_host:api.example.com and status:503
~~~

Nếu field index chưa được cấu hình thì truy vấn theo trường có thể báo lỗi. Không nên coi việc không thấy kết quả là bằng chứng ALB chưa nhận traffic khi logs chưa bật hoặc index chưa sẵn.

## 17. Quản lý thay đổi và rollback rule

Thêm rule route mới có thể ảnh hưởng những rule phía sau do ALB xét theo **priority**, ngay cả khi bạn không sửa server group cũ. Trước khi triển khai:

1. Xuất hoặc lưu sơ đồ/listener rules hiện tại: Host, Path, priority, action, server group và certificate.
2. Đặt rule mới ở mức cụ thể nhất, ưu tiên nhỏ hơn catch-all; ghi rõ test cases.
3. Sử dụng backend đã Healthy và có capacity trước khi cho traffic vào.
4. Thử ở môi trường staging hoặc hostname test được phê duyệt; dùng 302 cho redirect có khả năng chỉnh tiếp.
5. Triển khai theo change window; giám sát 4xx/5xx, latency p95/p99, tỷ lệ rule hit và trạng thái backend.
6. Nếu sai, **khôi phục priority/action hoặc rule đã thay đổi**. Tránh xóa cả ALB hay thay DNS khẩn cấp khi chỉ một rule lỗi.

Trong kiến trúc có **ALB Ingress trên ACK**, cấu hình route có thể được bộ điều khiển đồng bộ từ Ingress/Kubernetes. Khi đó cần sửa **nguồn cấu hình khai báo** đúng chỗ để tránh controller ghi đè thay đổi thủ công trong console.

## 18. Cân bằng tải, chi phí và mở rộng

Chi phí ALB gồm các nhóm chính: **instance fee**, **Load Balancer Capacity Unit (LCU) fee** và phí **internet data transfer** qua EIP đối với ALB công khai. LCU tính theo tải (ví dụ kết nối mới, kết nối đồng thời, lưu lượng, đánh giá rules); không thể suy ra hóa đơn chỉ từ số ECS backend. SLS, WAF, certificate, EIP/bandwidth, backend ECS/ACK/Function Compute và vận hành có thể tính riêng.

| Thành phần | Mẫu nguyên nhân tăng | Cách tối ưu |
| --- | --- | --- |
| Instance fee | Nhiều ALB instance dùng ít | Cân nhắc dùng chung theo Host/Path khi đáp ứng isolation và quyền |
| LCU | Request/s tăng, connection churn, nhiều rule bị đánh giá | Đo LCU dimension thật; đặt rule hay match ở ưu tiên phù hợp, tăng reuse |
| EIP/Internet transfer | File lớn, image tải nhiều | CDN/OSS cho static phù hợp, cache, tối ưu kích thước response |
| Backend | ECS luôn chạy, autoscaling chưa phù hợp | Dùng ACK/ECS scaling và health/drain hợp lý |
| Logs | Access log nhiều, giữ quá lâu | Retention, index, sampling/truy vấn phù hợp yêu cầu audit |
| Bảo mật | WAF và kiểm tra bổ sung | Chọn edition/rule theo rủi ro, tránh cấu hình chồng chéo |

Nếu kết hợp OSS/CDN, cần quyết định **đường đi nội dung tĩnh** có nên qua ALB hay CDN trực tiếp tới OSS. ALB phù hợp xử lý HTTP routing động; lưu lượng static lớn có thể được tối ưu ở CDN, nhưng các yêu cầu dữ liệu và cache vẫn phải được duyệt.

**Dự toán TCO** nên dựa trên QPS bình thường/đỉnh, kích thước request/response, TLS connections, số rule, log retention và chi phí backend. Kiểm tra **ALB billing rules** cùng máy tính LCU hoặc báo giá console tại Region thực tế; không dùng giá minh họa làm báo giá production.

## 19. Case study: web, API và quản trị bán hàng

**Bối cảnh giả định:** một doanh nghiệp bán hàng phục vụ người dùng tại Việt Nam. Ứng dụng gồm React frontend, Spring Boot API, API v2 mới và trang nhân viên. ECS/ACK nằm trong VPC riêng; RDS là backend dữ liệu; nội dung public có thể ở OSS/CDN. Công ty muốn một entry point, HTTPS cho tất cả host và khả năng triển khai API v2 từng phần.

**Thiết kế đề xuất:**

~~~mermaid
flowchart TB
    U["Người dùng Việt Nam"] --> DNS["DNS CNAME: www/api/admin"]
    DNS --> A["ALB 2 AZ - HTTPS :443"]
    H["HTTP :80"] -->|301 đến HTTPS| A
    A -->|www / và web paths| WEB["sg-web: React/ECS"]
    A -->|www /api/*| API["sg-api: Spring Boot"]
    A -->|api /v2/*| API2["sg-api-v2: Spring Boot v2"]
    A -->|admin /*| ADMIN["sg-admin: có authentication"]
    A -->|unknown host| FOUR["Fallback 404"]
    API --> DB["RDS: private endpoint"]
    API2 --> DB
~~~

Các quyết định chính:

- CNAME cho cả ba domain về ALB, certificate bao phủ đầy đủ.
- HTTPS listener gắn rule theo Host/Path, rule cụ thể hơn đặt trước.
- API v2 có server group riêng và health check độc lập để triển khai/rollback.
- Admin route riêng chỉ là phân luồng; tiếp tục có SSO, RBAC và các lớp bảo vệ.
- ECS backend private, không công khai thẳng cổng API/RDS.
- Default group trả 404 an toàn, không hiển thị nội dung admin.
- Theo dõi success rate, error budget, p95 latency theo hostname và path qua ALB/SLS.

### 19.1. Ma trận rủi ro khi rollout

| Thay đổi | Lỗi có thể xuất hiện | Kiểm tra trước triển khai |
| --- | --- | --- |
| Thêm rule `api /v2/*` | Catch-all `api /*` đứng trước | Priority và response header backend |
| Thêm hostname `admin` | Thiếu certificate SAN | TLS handshake bằng đúng host/SNI |
| Cho frontend gọi `/api` | Chỉ có rule `/api/*` | Test `/api` và `/api/orders` |
| Bật redirect HTTPS | Dùng `${port}` hoặc app redirect loop | Header `Location`, X-Forwarded-Proto |
| Thay health path | Backend trả 405/401 | Test method/Host/status từ nguồn ALB |
| Nâng số ECS backend | Chỉ mới có ECS ở một AZ | Health/SG/vSwitch và traffic theo AZ |
| Đổi DNS sang ALB mới | Người dùng còn TTL cũ | Test cả ALB trước/sau, giám sát DNS/traffic |

**Kết quả đạt:** các request trong ma trận acceptance đến đúng server group, các request sai bị xử lý có chủ đích, HTTPS certificate hợp lệ, các backend khỏe, access logs và cảnh báo đủ để điều tra.

## 20. Bài tập thực hành

Cho một ALB Standard Edition lab có hai HTTPS hostname và ba backend:

~~~yaml
# Dữ liệu bài tập, không phải manifest gửi thẳng tới ALB API.
domains:
  - www.example.com
  - api.example.com
backends:
  - { name: sg-web, port: 8080, health: /health }
  - { name: sg-api-v1, port: 9000, health: /ready }
  - { name: sg-api-v2, port: 9001, health: /ready }
requirements:
  - "www.example.com/* -> sg-web"
  - "www.example.com/api -> sg-api-v1"
  - "www.example.com/api/* -> sg-api-v1"
  - "api.example.com/v2/* -> sg-api-v2"
  - "http://* -> https://*"
  - "unknown hosts -> HTTP 404"
~~~

**Nhiệm vụ:**

1. Vẽ kiến trúc DNS CNAME → ALB 2 AZ → listeners → rules → server groups.
2. Liệt kê HTTPS rules theo **priority** để `/api/v2/*` (nếu bổ sung) không bị rule `/api/*` bắt trước.
3. Xác định certificate cần cho `www.example.com` và `api.example.com`; giải thích vai trò SNI và Host.
4. Viết quy trình HTTP→HTTPS redirect có **port 443 cố định**, giữ host/path/query.
5. Viết ít nhất tám acceptance tests gồm `/api`, `/api/`, host không biết, path không match, HTTP redirect và certificate sai.
6. Cấu hình health check hợp lệ cho `/ready`; mô tả cách xử lý nếu backend chỉ hỗ trợ GET.
7. Phân tích sự cố: `www.example.com/api` trả 503 còn `/api/orders` trả 200; chỉ ra nguyên nhân có khả năng nhất và cách sửa.
8. Đề xuất ba metric và hai cảnh báo cần thiết; mô tả chi phí ALB, EIP và SLS.

**Tiêu chí đạt:** hiểu đúng rule priority, `/api` khác `/api/*`, default rule, HTTPS certificate/SNI, health checks, DNS CNAME, route tới đúng server group và kiểm thử được các điều kiện từ chối.

## 21. Những câu hỏi thường gặp

**1. Tạo một ALB có bắt buộc mỗi domain dùng một instance riêng không?** Không. Một listener HTTPS có thể phục vụ nhiều host với certificate và Host forwarding rules phù hợp.

**2. Có certificate cho `api.example.com` là đủ để request luôn tới `sg-api` chưa?** Chưa. Certificate hoàn tất TLS; rule Host/Path và priority mới chọn backend.

**3. Vì sao `www.example.com/api` có thể vào default group nhưng `/api/orders` vào `sg-api`?** `/api/*` không khớp chính `/api`; cần thêm Exact `/api` hoặc regex được hỗ trợ.

**4. ALB có tự ưu tiên `/api/v2/*` hơn `/api/*` không?** Không. Priority số nhỏ hơn được xét trước; người quản trị phải sắp đúng.

**5. Health check thấy cả group unhealthy thì ALB chắc chắn ngừng gửi request không?** Không. ALB có hành vi fail-open khi cả group unhealthy; phải có cảnh báo và kế hoạch phục hồi.

**6. Chỉ cần tạo CNAME là có HTTPS không?** Không. Cần listener HTTPS và certificate hợp lệ cho hostname, backend/rules đã cấu hình.

**7. Có thể dùng DNS name mặc định của ALB mới làm URL production không?** Không nên; sản phẩm đã nâng cấp tên miền và có thể từ chối truy cập trực tiếp. Dùng domain riêng trỏ CNAME.

**8. Nếu backend trả 404 thì có chắc ALB chọn sai route không?** Chưa. Có thể đúng backend nhưng application không có endpoint, hoặc rewrite sai. Kiểm tra `request_uri`, rule ID, upstream response và backend logs.

**9. Admin page định tuyến riêng trên cùng ALB có an toàn tuyệt đối không?** Không. Vẫn cần authentication/authorization, rule, SG, TLS, WAF và quyền ứng dụng.

**10. Có thể dùng HTTP listener port 80 để xử lý toàn bộ ứng dụng không?** Về kỹ thuật có thể, nhưng với người dùng và thông tin nhạy cảm nên ưu tiên HTTPS và redirect HTTP→HTTPS theo yêu cầu bảo mật.

## 22. Tài liệu Alibaba Cloud chính thức

Các liên kết sau dùng làm nguồn đối chiếu trước khi triển khai; quota, tên UI, edition, giới hạn tính năng và giá có thể thay đổi theo Region/tài khoản:

1. [What is Application Load Balancer (ALB)?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb): kiến trúc Layer 7, AZ, internet/internal và cloud-native.
2. [Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): chuẩn bị VPC/vSwitch, instance, network type.
3. [Create and manage ALB listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners): HTTP/HTTPS, port, certificate, TLS policy.
4. [Listener forwarding rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-forwarding-rules-for-a-listener): Host/Path conditions, priority, default rule, action và edition.
5. [Forwarding rules for domain and path matching](https://www.alibabacloud.com/help/en/slb/application-load-balancer/forwarding-rule-configuration-example-and-domain-name-path-matching-rule): Host/Path, redirect, rewrite.
6. [Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group): backend type, port, weight, health check.
7. [Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): method, path, status, nguồn health-check, fail-open.
8. [Configure multi-domain HTTPS](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-an-alb-instance-to-serve-multiple-domain-names-over-https): SNI và nhiều certificate.
9. [Manage server certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates): default/additional certificate và lỗi TLS.
10. [HTTP redirection to HTTPS](https://www.alibabacloud.com/help/en/slb/application-load-balancer/redirect-http-requests-to-an-https-listener): redirect tại listener và port 443.
11. [Configure a CNAME record for ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb): domain riêng, DNS name mới, TTL, cảnh báo truy cập direct.
12. [ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs): SLS logs, trường chẩn đoán, giới hạn với TLS failure.
13. [ALB error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description): 502/503/504, `/path/*` và default forwarding rule.
14. [Configure HTTP headers](https://www.alibabacloud.com/help/en/slb/application-load-balancer/http-headers): X-Forwarded-Proto/For/Port.
15. [ALB billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules): instance fee, LCU, EIP traffic.
16. [ALB Ingress features](https://www.alibabacloud.com/help/en/slb/application-load-balancer/functions-and-features-of-alb-ingresses): kết nối ALB với ACK Ingress.

**Khi áp dụng vào production:** chọn đúng edition, lập bảng các Host/Path cần route, cấu hình certificate, health check và default group rõ ràng; kiểm tra DNS, TLS, priority bằng request thật; theo dõi access log và chi phí. Một rule đúng phải được chứng minh bằng cả **request cần cho phép** và **request cần xử lý khác**.
