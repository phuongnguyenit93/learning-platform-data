# Global Traffic Manager và định tuyến DNS theo tình trạng dịch vụ trên Alibaba Cloud

Một ứng dụng thương mại điện tử chạy ổn định tại Singapore có thể mất khả năng phục vụ khi toàn bộ cụm ở region đó gặp sự cố. Nhóm vận hành đã chuẩn bị một cụm tương đương tại Tokyo, nhưng làm sao để người dùng đang truy cập **cùng tên miền** tự được dẫn tới nơi còn hoạt động? **Global Traffic Manager (GTM)** của Alibaba Cloud giải quyết phần **chọn địa chỉ đích ở cấp DNS** bằng chính sách định tuyến, kiểm tra sức khỏe và chuyển hướng khi endpoint hoặc cụm dịch vụ gặp lỗi.

Bài thuộc chương **DNS và cân bằng tải**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Mục tiêu của mô-đun là triển khai và vận hành ứng dụng trên Alibaba Cloud với nền tảng tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và sự kiện. GTM là một phần của thiết kế **tính sẵn sàng đa vùng**, kết hợp với ALB/SLB, giám sát, bảo mật, nhân bản dữ liệu và kiểm soát chi phí.

Nội dung tập trung vào **Global Traffic Manager 3.0 (GTM 3.0)**. Một số tài liệu còn mô tả GTM 2.0 hoặc thế hệ cũ với thuật ngữ **access policy, primary/failover address pool set** và các màn hình khác; không áp dụng nguyên trạng trình tự cấu hình của GTM 2.0 cho GTM 3.0. Khi triển khai thật, kiểm tra phiên bản GTM, phiên bản DNS, region hỗ trợ và chính sách billing của tài khoản.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích GTM khác gì so với **DNS thông thường**, **ALB/SLB** và **CDN**; nhận biết giới hạn của failover bằng DNS.
2. Mô tả quan hệ **Access Domain → Address Pool → Address (endpoint) → Health Check Template**.
3. Chọn chính sách **Sequential (Primary/Secondary)**, **Ratio (weighted)**, **Round Robin** hoặc **Nearest Source**.
4. Thiết kế health check phản ánh **khả năng phục vụ nghiệp vụ** thay vì chỉ kiểm tra máy/port còn hoạt động.
5. Dự tính thời gian chuyển tuyến với **chu kỳ kiểm tra**, **ngưỡng lỗi**, **TTL** và cache của recursive resolver.
6. Cấu hình, kiểm thử, giám sát và lập phương án rollback cho mô hình **Singapore primary, Tokyo standby**.
7. Ước lượng các thành phần chi phí DNS queries, health probes, access domain, cảnh báo và tài nguyên ứng dụng phía sau.

## 2. GTM hoạt động ở lớp nào?

**GTM 3.0 là hệ thống quyết định kết quả phân giải DNS.** Khi một recursive DNS hỏi địa chỉ của ứng dụng, GTM cân nhắc chính sách và tình trạng endpoint rồi trả về địa chỉ phù hợp. **Client kết nối trực tiếp tới endpoint đã nhận**, không truyền lưu lượng HTTP/TCP qua máy chủ GTM. Vì vậy GTM **không phải reverse proxy, không chấm dứt TLS, không triển khai WAF và không cung cấp session stickiness**.

~~~mermaid
sequenceDiagram
    autonumber
    actor Client as Người dùng
    participant Resolver as Recursive DNS
    participant Auth as Authoritative DNS
    participant GTM as GTM 3.0
    participant SG as ALB/Ứng dụng Singapore
    participant JP as ALB/Ứng dụng Tokyo
    Client->>Resolver: A api.example.com?
    Resolver->>Auth: Truy vấn api.example.com
    Auth-->>Resolver: CNAME gtm.example.com
    Resolver->>GTM: A gtm.example.com?
    Note over GTM: Chính sách + trạng thái health check
    GTM-->>Resolver: A 203.0.113.10 (SG còn khỏe)
    Resolver-->>Client: 203.0.113.10 (cache theo TTL)
    Client->>SG: HTTPS trực tiếp qua Internet
    Note over GTM: Singapore lỗi; chọn Tokyo
    Client->>Resolver: Truy vấn lại sau cache/TTL
    Resolver->>GTM: A gtm.example.com?
    GTM-->>Resolver: A 198.51.100.20
    Resolver-->>Client: 198.51.100.20
    Client->>JP: Kết nối HTTPS mới tới Tokyo
~~~

Hai IP **203.0.113.10** và **198.51.100.20** là địa chỉ dành cho ví dụ tài liệu (RFC 5737), không phải IP public thực có thể truy cập. Trong kiến trúc thật, endpoint là địa chỉ ingress/LB public hoặc domain của dịch vụ đã chuẩn bị.

### GTM so với những lớp cân bằng tải khác

| Thành phần | Phạm vi quyết định | Health check | Đường đi dữ liệu | Tình huống thích hợp |
| --- | --- | --- | --- | --- |
| **Alibaba Cloud DNS thông thường** | Bản ghi A/AAAA/CNAME theo DNS policy | Không tự có cơ chế GTM failover nếu chưa kích hoạt | Client → IP được phân giải | Ánh xạ tên miền tĩnh |
| **GTM 3.0** | **Giữa các region, data center, ISP hoặc address pool** | Ping, TCP, HTTP, HTTPS theo template | Client → endpoint; GTM chỉ trả DNS | Định tuyến toàn cầu, tự chuyển khi lỗi |
| **ALB (Application Load Balancer)** | Phân phối HTTP/HTTPS tới backend theo quy tắc L7 | Kiểm tra backend | Client → ALB → backend | Routing theo host/path, TLS termination, cân bằng cụm nội vùng |
| **NLB/CLB** | Phân phối kết nối hoặc lưu lượng theo loại LB | Kiểm tra backend tùy sản phẩm | Client → LB → backend | Bảo đảm cổng truy cập ổn định cho workload |
| **CDN / WAF** | Caching ở edge hoặc lọc request | Theo chính sách sản phẩm | Client → edge/security → origin | Tăng tốc và bảo vệ nội dung/web |

Kết hợp phổ biến: **GTM quyết định region** → **ALB của region** → ECS/ACK/ứng dụng → database. Nếu ALB phân phối tới backend khỏe nhưng một dependency vùng như RDS không còn khả dụng, health check của GTM cũng phải phát hiện sự cố **ở cấp ứng dụng vùng**.

## 3. Mô hình cấu hình của GTM 3.0

| Đối tượng | Chức năng | Ví dụ cho ứng dụng đơn hàng |
| --- | --- | --- |
| **Access Domain** | Tên miền do GTM quản lý, loại record và TTL; liên kết các pool | `gtm.example.com`, record `A`, TTL giả định 60 giây |
| **Business Domain** | Tên miền người dùng truy cập | `api.example.com` trỏ CNAME tới `gtm.example.com` |
| **Address Pool** | Nhóm endpoint có quan hệ về khu vực/ISP/chức năng | `orders-sg`, `orders-jp` |
| **Address / Endpoint** | IP/domain của đầu vào dịch vụ thực tế | IP public giả định `203.0.113.10`, `198.51.100.20` |
| **Health Check Template** | Mẫu kiểm tra kết nối hoặc HTTP(S), thời gian và ngưỡng lỗi | HTTPS cổng 443, path `/readyz` |
| **Inter-pool Load Balancing Policy** | Chọn pool nào cho câu hỏi DNS | Sequential: SG số thứ tự 1; JP số thứ tự 2 |
| **Inter-address Load Balancing Policy** | Chọn địa chỉ khỏe bên trong pool | Round Robin hoặc Sequential theo năng lực |
| **Query Source / DNS line** | Phân tuyến theo nguồn truy vấn, quốc gia/vùng hoặc ISP | Người dùng châu Á → SG nếu có policy; tuyến default làm fallback |
| **Alerts / Traffic Analysis** | Cảnh báo endpoint/pool lỗi, thống kê truy vấn | Email/SMS, phân tích log DNS |

**Một Access Domain có thể dùng nhiều Address Pool, và một Address Pool có thể được nhiều Access Domain sử dụng.** Một Address cũng có thể xuất hiện trong nhiều pool. Vì vậy hành động **Disable Globally / Delete Globally** một address hoặc pool có thể ảnh hưởng nhiều ứng dụng; khi chỉ muốn thay đổi một domain, ưu tiên **unbind** đúng quan hệ và kiểm tra đối tượng đang dùng chung.

### Ràng buộc loại bản ghi

Trong GTM 3.0, **Access Domain record type** quyết định kiểu pool:

| Access Domain record type | Address Pool được phép |
| --- | --- |
| **A** | IPv4 hoặc Domain Name |
| **AAAA** | IPv6 hoặc Domain Name |
| **CNAME** | Domain Name |

Ví dụ trong bài chọn **Access Domain A** và **pool IPv4** cho rõ cách hoạt động. Nếu ingress được cấp **domain name biến đổi IP** (chẳng hạn tên miền của LB), có thể nghiên cứu pool kiểu **Domain Name** phù hợp với loại record và yêu cầu health check; không tự ghép IP đo được từ DNS vào cấu hình nếu IP nền tảng có thể thay đổi.

**Không nhầm hai CNAME khác nhau:** bản ghi `api.example.com CNAME gtm.example.com` đưa truy vấn người dùng vào GTM; còn **loại bản ghi của Access Domain** xác định GTM trả A/AAAA hay CNAME khi trả lời. Với một owner name DNS, **CNAME không được cùng tồn tại với A/AAAA** thông thường; không triển khai thay đổi vào production bằng cách tạo cả hai record đang bật.

## 4. Định tuyến theo tình trạng dịch vụ: ba cấp độ health

GTM 3.0 có các lớp đánh giá:

1. **Health Check Template** thử kiểm tra một Address/Endpoint: ping, TCP, HTTP hoặc HTTPS; có chu kỳ, timeout, ngưỡng lỗi liên tiếp và vị trí probe.
2. **Address Health** được quyết định từ một hoặc nhiều template theo điều kiện, ví dụ **ít nhất một template khỏe** hoặc **tất cả template phải khỏe**.
3. **Address Pool Health** dựa trên tỷ lệ/số địa chỉ khỏe của pool; Access Domain sử dụng trạng thái pool để quyết định trả kết quả DNS hay chuyển pool.

~~~mermaid
flowchart TD
  Check["Health probes HTTP(S) / TCP / Ping"] --> EP["Endpoint health: Normal / Warning / Abnormal"]
  EP --> POOL["Pool health: đủ endpoint khả dụng?"]
  POOL -->|Có| ROUTE["Áp dụng inter-pool và inter-address policy"]
  POOL -->|Không| ALT["Chọn pool dự phòng có thể dùng"]
  ROUTE --> DNS["DNS trả địa chỉ phù hợp"]
  ALT --> DNS
  DNS --> Client["Resolver cache → Client kết nối"]
~~~

### 4.1 Chọn đúng giao thức kiểm tra

| Probe | Phát hiện | Có thể bỏ sót |
| --- | --- | --- |
| **ICMP Ping** | IP trả lời và chỉ số mạng cơ bản | Ứng dụng chết nhưng host còn sống; ICMP có thể bị chặn |
| **TCP** | Có kết nối TCP đến port hay không | Backend trả 500, database lỗi hoặc app chưa sẵn sàng |
| **HTTP** | Kết quả HTTP, path và response | TLS/certificate nếu ứng dụng thực tế dùng HTTPS |
| **HTTPS** | Kết nối TLS và trạng thái HTTP qua HTTPS | Lỗi nghiệp vụ không được endpoint health phản ánh |

Với web API, nên dùng **HTTPS** trên **port thực tế** và path chuyên biệt như `/readyz`, có cấu hình **Host header** và **SNI** phù hợp. Trong GTM 3.0, template HTTP(S) có các lựa chọn đánh giá lỗi **mã trạng thái ≥ 400**, **≥ 500** (mặc định trong tài liệu) hoặc **nội dung phản hồi**; vì thế một ứng dụng liên tục trả **HTTP 401/403** cho probe có thể được đánh giá khác nhau tùy thiết lập.

Ví dụ hợp đồng readiness do nhóm phát triển tự định nghĩa:

~~~http
GET /readyz HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: text/plain

ready
~~~

Không cung cấp token/secret qua query string chỉ để probe đăng nhập. Endpoint health công khai nên trả dữ liệu tối thiểu; kiểm tra các dependency **thiết yếu để region phục vụ được request**. Nếu tất cả region chia sẻ chung một dịch vụ nền, việc đưa dependency chung vào health check có thể làm **cả hai pool cùng bị loại**; phải đánh giá kiến trúc dữ liệu và lựa chọn failover tổng thể.

### 4.2 Chu kỳ và ngưỡng lỗi

Ví dụ cấu hình lab **có thể hỗ trợ trên GTM 3.0 Standard**:

~~~yaml
# Pseudo-configuration để giải thích, KHÔNG phải schema API/Terraform của GTM.
probe:
  protocol: HTTPS
  port: 443
  host: api.example.com
  path: /readyz
  interval_seconds: 60
  timeout_seconds: 5
  consecutive_failure_threshold: 3
  probe_locations:
    - Singapore
    - Japan
    - Germany
~~~

Trong tài liệu GTM 3.0, chu kỳ phổ biến là **1 phút**, và **15 giây** chỉ dành cho **Ultimate Edition**; timeout gồm các lựa chọn 2, 3, 5 hoặc 10 giây; ngưỡng lỗi liên tiếp có thể chọn 1, 2 hoặc 3. Những giá trị trên không tự tạo SLO, vì kết quả còn phụ thuộc tỷ lệ node probe thất bại và cách tổng hợp health.

Ước lượng phát hiện một endpoint hỏng:

~~~text
Thời gian phát hiện xấp xỉ
  ≈ Thời gian chờ tới probe đầu tiên sau lỗi
    + (ngưỡng số lần lỗi - 1) × chu kỳ probe
    + thời gian timeout/xử lý trạng thái

Ví dụ 60 giây/lần, 3 lỗi liên tiếp:
  Nếu lỗi vừa trước probe: khoảng 120 giây + thời gian đánh giá
  Nếu lỗi vừa sau probe: gần 180 giây + thời gian đánh giá
~~~

**Đây là mô hình dự toán, không phải thời gian cam kết của Alibaba Cloud**; thực tế còn có nhiều vị trí probe và quy tắc đánh giá tỷ lệ lỗi, synchronization nội bộ, cache DNS và client behavior. Ngưỡng 1 lỗi làm chuyển nhanh nhưng dễ **false positive** khi Internet ngắt ngắn; ngưỡng 3 lỗi hạn chế flapping nhưng trì hoãn failover.

### 4.3 Chọn điều kiện pool đúng với sức chịu tải

Ví dụ pool Singapore có hai ingress độc lập:

| Địa chỉ SG-1 | SG-2 | Điều kiện pool | Kết quả |
| --- | --- | --- | --- |
| Khỏe | Khỏe | Ít nhất **1** địa chỉ khỏe | Pool khỏe |
| Lỗi | Khỏe | Ít nhất **1** địa chỉ khỏe | Pool vẫn trả SG-2 |
| Lỗi | Khỏe | **Tất cả** địa chỉ phải khỏe | Pool bị đánh giá lỗi và GTM có thể chuyển cả pool |
| Lỗi | Lỗi | Bất kỳ điều kiện tối thiểu có địa chỉ khỏe | Pool không khả dụng |

Nếu một server còn hoạt động **không gánh nổi toàn bộ tải**, cấu hình “ít nhất một địa chỉ khỏe” có thể đẩy tải quá mức vào server cuối cùng. Ngược lại “tất cả phải khỏe” có thể khiến GTM chuyển region dù vẫn còn phần lớn công suất. Hãy chọn threshold theo **capacity reserve** thực và giới hạn cổng vào.

### 4.4 Automatic và manual failover

**Automatic Failover** là chế độ mặc định ở endpoint: GTM bỏ địa chỉ lỗi khỏi các kết quả phân giải mới và khôi phục khi probe khỏe trở lại. **Manual Switchover** cho phép người vận hành ép một endpoint ở trạng thái **Normal** hoặc **Abnormal**; chế độ manual **Normal** có thể giữ endpoint trong DNS dù probe báo lỗi, nên cần dùng có chủ đích cho bảo trì/thử nghiệm có kiểm soát.

**Chi tiết dễ bỏ sót:** theo tài liệu GTM 3.0, endpoint **không có Health Check Template được xem là Normal**. Vì vậy chỉ tạo pool và bật GTM mà quên gắn template sẽ **không có cơ chế cô lập lỗi endpoint theo probe**. Việc tắt endpoint hoặc domain cũng có thể **không dừng health check task và chi phí probe**.

## 5. Các chính sách định tuyến DNS

GTM 3.0 có **hai mức** định tuyến: chọn **Address Pool** trước, rồi chọn **Address** trong pool. Có thể áp dụng các chính sách phù hợp ở từng mức.

| Chính sách | Cách chọn | Tình huống phù hợp | Điều cần biết |
| --- | --- | --- | --- |
| **Sequential (Primary/Secondary)** | Chọn pool/địa chỉ theo thứ tự; số nhỏ hơn ưu tiên cao | Singapore chính, Tokyo dự phòng | Chọn **preemptive** hoặc **non-preemptive** khi primary hồi phục |
| **Ratio (weighted)** | Phân bổ **truy vấn DNS** theo trọng số 1–100 | Active-active, canary triển khai mới | **Không cam kết** phần trăm request HTTP thực tế bằng trọng số |
| **Round Robin** | Luân phiên thứ tự trả lời | Các pool có năng lực tương đương | Resolver/client có thể chọn IP theo cách riêng |
| **Nearest Source** | Chọn theo vị trí hoặc ISP của nguồn truy vấn DNS | Nhiều khu vực cần độ trễ thấp | Nguồn là recursive DNS hoặc ECS từ EDNS Client Subnet nếu có |

### 5.1 Primary/standby và chính sách hồi phục

~~~text
Pool Singapore: Sequence 1
Pool Tokyo:     Sequence 2
Policy:         Sequential
~~~

- Khi Singapore khỏe, GTM trả địa chỉ Singapore cho các truy vấn mới.
- Khi Singapore không khả dụng, GTM chuyển trả địa chỉ Tokyo.
- **Preemptive Mode:** khi Singapore khỏe lại, GTM ưu tiên trả Singapore ngay theo chính sách.
- **Non-Preemptive Mode:** sau khi đã chuyển sang Tokyo, GTM tiếp tục giữ Tokyo dù Singapore hồi phục, cho tới khi có quyết định chuyển lại theo cơ chế chính sách.

Với hệ thống ghi dữ liệu và DR **active/standby**, nên cân nhắc **non-preemptive** để tránh chuyển ngược trước khi database/replication phục hồi. Với hệ thống stateless hoặc tối ưu chi phí theo region, preemptive có thể hợp lý nếu đã kiểm thử an toàn khi chuyển ngược.

### 5.2 Weighted 80/20 có nghĩa chính xác là gì?

~~~text
Pool Singapore: weight = 80
Pool Tokyo:     weight = 20

Phân phối kỳ vọng ở cấp câu hỏi tới GTM: khoảng 80 : 20.
~~~

Một recursive resolver phục vụ hàng nghìn người dùng có thể hỏi GTM **một lần trong một TTL** rồi phát lại cùng kết quả cho nhiều người. Do đó 80/20 trong câu hỏi DNS **không** đồng nghĩa 80/20 **người dùng, phiên hoặc byte truyền**. Việc làm canary cần giám sát **request thật tại ALB/application** và tăng/giảm trọng số qua nhiều giai đoạn.

### 5.3 Nearest Source và default line

GTM ước lượng nguồn truy vấn theo **IP của resolver**; nếu resolver hỗ trợ **EDNS Client Subnet (ECS)**, có thể dùng thông tin subnet phía client để tăng độ chính xác. Đây là **ECS trong DNS**, không liên quan sản phẩm **Elastic Compute Service** dù trùng chữ viết tắt.

Thiết lập **default line/pool** cho các nguồn không khớp chính sách vùng/ISP. Nếu không có tuyến phù hợp hoặc không có default line trong một số tình huống, GTM có thể trả **NXRRSET** (không có record kiểu yêu cầu), làm client không nhận được địa chỉ. **Nearest Source không phải hệ thống đo RTT trực tiếp tới mọi người dùng**, nên luôn đo latency thực tế trước khi chọn.

### 5.4 Nếu tất cả pool đều lỗi thì sao?

Đây là một giới hạn quan trọng của GTM 3.0: theo tài liệu **Access Domain**, nếu toàn bộ pool đều **Abnormal**, GTM có cơ chế **underlying/fallback resolution** để cố trả một địa chỉ. Chẳng hạn, nó có thể lấy địa chỉ từ **pool không rỗng có số thứ tự nhỏ nhất**, rồi luân phiên địa chỉ. Điều đó **không đảm bảo endpoint đang khỏe**.

Không được thiết kế ứng dụng với giả định rằng **mọi pool đỏ → DNS sẽ dừng trả IP**. Cần chuẩn bị **maintenance page**, cơ chế graceful degradation và hệ thống dữ liệu dự phòng phù hợp, đồng thời cảnh báo khẩn khi mọi pool không khỏe.

## 6. Thiết kế mẫu: API đơn hàng Singapore → Tokyo

Giả định có một ứng dụng `orders-api`:

- **Singapore (Primary):** VPC + ECS/ACK + ALB public hoặc ingress có IP/domain ổn định; xử lý phần lớn lưu lượng.
- **Tokyo (Standby):** VPC + ECS/ACK + ingress tương ứng; có thể phục vụ được tải dự phòng.
- **Dữ liệu:** RDS/PolarDB/Redis/OSS hoặc hệ thống lưu trữ phải có phương án sao chép/phục hồi **độc lập**. GTM **không sao chép database hoặc object**.
- **DNS:** khách hàng truy cập `api.example.com`; DNS CNAME trỏ tới `gtm.example.com`.
- **GTM 3.0:** hai pool `orders-sg` (priority 1) và `orders-jp` (priority 2), có HTTPS health check.

~~~mermaid
flowchart TD
  U["Người dùng / App mobile"] --> DNS["Recursive DNS"]
  DNS --> GTM["GTM 3.0: api → gtm"]
  GTM -->|"Sequential ưu tiên 1"| SG["SG Ingress / ALB"]
  GTM -.->|"Failover ưu tiên 2"| JP["Tokyo Ingress / ALB"]
  SG --> SGA["Orders API Singapore"]
  JP --> JPA["Orders API Tokyo"]
  SGA --> DBG["DB region chính"]
  JPA --> DBR["DB / dữ liệu dự phòng"]
  DBG -.->|"Đồng bộ dữ liệu theo thiết kế riêng"| DBR
~~~

**Điểm quyết định DR:** nếu Tokyo chỉ có dữ liệu của 15 phút trước, DNS có thể chuyển người dùng sau vài phút nhưng vẫn xảy ra **mất dữ liệu (RPO khác 0)** hoặc ghi nhận đơn hàng trùng. Cần phân biệt:

- **RTO:** thời gian cho ứng dụng hoạt động lại tới mức mục tiêu sau sự cố.
- **RPO:** mức dữ liệu tối đa có thể mất theo thời gian.
- **Readiness:** endpoint chỉ trả khỏe khi region có thể đáp ứng nghiệp vụ trong trạng thái dữ liệu đã thống nhất.

Chỉ chọn **active-active** khi ứng dụng và tầng dữ liệu có chiến lược nhất quán, tránh ghi kép/xung đột. Nếu standby có yêu cầu promote database, phối hợp GTM failover với **quy trình promotion/fencing**, không để cả hai region tự ghi như primary khi chưa kiểm soát.

## 7. Quy trình cấu hình GTM 3.0 có thể kiểm chứng

### Bước 1 — Chuẩn bị public ingress và DNS

1. Xác minh các ingress tại Singapore và Tokyo **đều có thể truy cập qua Internet** trên cổng cần phục vụ.
2. Tạo DNS public zone cho `example.com` trong tài khoản và bảo đảm quyền quản lý.
3. Chuẩn bị certificate cho `api.example.com` trên **cả hai ingress**; user vẫn dùng cùng hostname sau failover.
4. Cấu hình `/readyz` hoạt động với **Host header và HTTPS SNI** như traffic thật.
5. Ghi nhận bản ghi DNS trước khi chuyển đổi và đặt kế hoạch rollback.

### Bước 2 — Tạo Health Check Template

Trong **Alibaba Cloud DNS → Global Traffic Manager → Health Check Template**, tạo template HTTPS như mục 4.2. Chọn **probe locations** đại diện vùng có người dùng, port 443, path `/readyz`, timeout, retry và ngưỡng tỷ lệ node lỗi. Cho phép **IP nguồn của probe** đi qua firewall/WAF theo danh sách đang được GTM công bố; hạn chế chỉ cho path cần probe.

Nếu probe nhận HTTPS lỗi do hostname/certificate/SNI, sửa cấu hình Host/SNI và certificate trước; **không dùng HTTP thô hoặc tắt kiểm tra chỉ để làm biểu tượng chuyển xanh**.

### Bước 3 — Tạo các Address (endpoint)

Vào phần **Address → Create Address**, tạo `sg-ingress` và `jp-ingress`:

~~~yaml
# Ví dụ logic; không phải payload OpenAPI chính thức.
addresses:
  sg-ingress:
    type: IPv4
    endpoint: 203.0.113.10
    protocol: HTTPS
    port: 443
    health_check_template: orders-https-ready
  jp-ingress:
    type: IPv4
    endpoint: 198.51.100.20
    protocol: HTTPS
    port: 443
    health_check_template: orders-https-ready
~~~

Đặt **Automatic Failover** và kiểm tra mỗi address đạt trạng thái **Normal/Available**. Với endpoint dùng chung ở nhiều pool, xác định tác động trước khi chọn Disable Globally.

### Bước 4 — Tạo các Address Pool

Vào **Address Pool → Create Address Pool**: tạo hai pool kiểu IPv4, gắn address tương ứng và chọn điều kiện **Address Pool Health** phù hợp khả năng chịu tải. Với mỗi pool chỉ có một IP, pool lỗi khi IP đó không khỏe. Với nhiều IP, chọn ngưỡng tối thiểu dựa trên công suất của các IP còn lại.

### Bước 5 — Tạo Access Domain

Trong **Global Traffic Manager → Create Access Domain**, chọn tình huống **Active-Standby Disaster Recovery**, hoặc **Custom Scenario** nếu muốn tự xây topology. Chọn hostname quản lý `gtm.example.com`, record type **A**, TTL phù hợp và một hình thức billing. Chỉ bật domain sau khi các pool, address và health checks đã được cấu hình/kiểm tra.

### Bước 6 — Chọn chính sách giữa pool

Đặt **Sequential (Primary/Secondary)** ở cấp **inter-pool**:

~~~text
orders-sg: sequence = 1, primary
orders-jp: sequence = 2, standby
Failback:  Non-Preemptive cho mô hình dữ liệu active/standby cần kiểm tra
           (chỉ chuyển lại sau khi data đã đồng bộ và được phê duyệt)
~~~

Nếu một pool có nhiều địa chỉ, cấu hình thêm policy **inter-address**. Đừng dùng weight 80/20 khi mục tiêu là **không đưa traffic vào standby ở trạng thái bình thường**.

### Bước 7 — Kích hoạt Access Domain và kết nối business domain

1. Xác nhận **Service Availability** của Access Domain là **Available**.
2. Bật Access Domain theo cửa sổ triển khai đã thống nhất; đợi cấu hình có hiệu lực.
3. Trong authoritative DNS của `example.com`, tạo/enable bản ghi:

~~~dns
; Ví dụ biểu diễn zone, KHÔNG phải giá trị được cấp tự động.
api.example.com.  60  IN  CNAME  gtm.example.com.
~~~

4. Nếu `api.example.com` đang có **A/AAAA** cùng owner name, xử lý **xung đột record** trong cửa sổ ít traffic: chuẩn bị CNAME disabled, disable A/AAAA hiện tại, rồi enable CNAME.
5. Kiểm tra từ nhiều recursive DNS và qua các vùng mạng độc lập; lưu thời điểm đổi, TTL và ảnh hưởng thực tế. Với GTM 3.0 có chế độ **cùng tên Access Domain và business domain**, phải xác minh quy tắc record override của Public Zone trước khi dùng, thay vì thêm CNAME vòng lặp về chính nó.

### Bước 8 — Giám sát và bàn giao vận hành

Kiểm tra cảnh báo lỗi/khôi phục **Address**, **Address Pool**, thay đổi ưu tiên, số lượng probe, lượng DNS queries và thông số ứng dụng. Gắn owner, môi trường, region và mã change request cho cấu hình để dễ truy vết. Tạo runbook chuyển **manual** khi cần bảo trì, failback sau khi dữ liệu đồng bộ, và rollback record nếu cấu hình GTM gây lỗi.

## 8. Thời gian chuyển tuyến thực tế và vai trò TTL

GTM kiểm soát **câu trả lời DNS mới**, nhưng **recursive resolver, hệ điều hành, trình duyệt, SDK và ứng dụng** có thể giữ cache hoặc tái sử dụng kết nối. Vì vậy tổng thời gian người dùng chuyển qua region mới gồm:

~~~text
T_user_failover ≈ T_health_detection
                + T_GTM_policy_publish
                + T_DNS_cache_expiration
                + T_client_reconnect_or_retry
~~~

Ví dụ lab, **60 giây một probe**, **3 lần lỗi liên tiếp**, **TTL = 60 giây**:

- Chỉ phần **phát hiện lỗi** ước tính khoảng **120–180 giây** cộng xử lý (tùy lỗi xảy ra lúc nào trong chu kỳ).
- Sau khi GTM cập nhật câu trả lời, resolver giữ cache cũ có thể còn dùng IP Singapore gần hết TTL; một số resolver/ứng dụng giữ lâu hơn TTL cấu hình.
- Một kết nối HTTPS/TCP **đã mở tới Singapore** không tự được chuyển qua Tokyo chỉ vì DNS đổi. Ứng dụng phải tự timeout, retry, tạo kết nối mới và phân giải lại.
- GTM 3.0 có các tối ưu thông báo refresh cache tới những resolver/HTTPDNS được tích hợp, nhưng **không thể bảo đảm mọi recursive resolver trên Internet đều xóa cache ngay lập tức**.

**TTL thấp** giúp giảm thời gian lưu cache ở những resolver tuân thủ TTL, đổi lại tạo nhiều truy vấn DNS hơn và có thể tăng **DNS query cost**. TTL thấp **không thể cứu một ứng dụng không retry hoặc tiếp tục dùng một socket cũ**. Trong thiết kế DR, công bố RTO dựa trên **end-to-end probe thực tế**, không lấy riêng TTL làm cam kết.

## 9. Kiểm tra DNS và sức khỏe endpoint

Các lệnh sau là **read-only** và mang tính minh họa; thay domain/IP ví dụ bằng thông tin lab trước khi chạy.

~~~bash
# Xác minh CNAME từ business domain tới GTM access domain.
dig api.example.com CNAME +noall +answer

# Hỏi resolver công cộng; phản hồi có thể bị cache theo TTL.
dig @8.8.8.8 api.example.com A +noall +answer
dig @1.1.1.1 api.example.com A +noall +answer

# Xem chuỗi delegation và CNAME nếu cần.
dig +trace api.example.com

# Kiểm tra tên miền được quản lý bởi GTM.
dig gtm.example.com A +noall +answer

# Kiểm tra HTTPS readiness của từng ingress, giữ hostname/SNI tương ứng.
curl --resolve api.example.com:443:203.0.113.10 https://api.example.com/readyz
curl --resolve api.example.com:443:198.51.100.20 https://api.example.com/readyz
~~~

**Đọc kết quả đúng cách:**

- `dig` xác nhận **DNS response từ resolver cụ thể**, không xác nhận tất cả người dùng đang dùng IP đó.
- `curl --resolve` bỏ qua chọn IP DNS cho **phép thử HTTP(S)** nhưng vẫn sử dụng hostname/SNI thật; hữu ích để kiểm tra ứng dụng vùng độc lập với GTM. Các IP tài liệu không kết nối được — chỉ chạy với endpoint lab có quyền.
- Kiểm tra **authoritative DNS** nếu nghi CNAME sai; kiểm tra **GTM health state** nếu DNS không chọn pool mong đợi; kiểm tra **ALB, ECS/ACK, RDS và WAF** nếu DNS đúng nhưng HTTPS lỗi.
- Dùng `curl -v` hoặc công cụ TLS để phân biệt lỗi chứng thư, SNI, redirect loop và lỗi readiness khi cần.

## 10. Diễn tập failover và failback

**Không phá hủy ứng dụng production chỉ để quan sát DNS**. Thực hiện trước tại lab hoặc staging; khi cần kiểm thử production, dùng cửa sổ bảo trì, quy trình thay đổi và người có quyền.

| Kịch bản | Thao tác có kiểm soát | Kết quả mong đợi | Điều cần đo |
| --- | --- | --- | --- |
| **F0: bình thường** | Cả SG/JP khỏe | DNS trả SG theo Sequential | DNS answer, health state, p95 latency |
| **F1: một endpoint trong pool SG hỏng** | Cho `/readyz` một endpoint trả lỗi | Endpoint lỗi bị loại; pool vẫn dùng endpoint khỏe nếu đủ threshold | Health timeline, tỷ lệ HTTP 5xx |
| **F2: cả pool SG lỗi** | Cho tất cả SG probe thất bại trong lab | GTM dùng JP cho truy vấn mới | Thời gian phát hiện, TTL/cache, tỷ lệ chuyển vùng |
| **F3: Singapore hồi phục** | Khôi phục readiness | Preemptive đổi lại SG; non-preemptive giữ JP theo policy | Trạng thái dữ liệu, tỷ lệ failback, session errors |
| **F4: mọi pool đều lỗi** | Mô phỏng SG và JP cùng không khỏe | GTM có thể vẫn trả địa chỉ fallback, ứng dụng phải có phương án outage | Cảnh báo toàn cục, UX, maintenance mode |
| **F5: resolver cache cũ** | So sánh hai resolver và client giữ kết nối | Một số client vẫn tới IP cũ cho tới cache/retry | DNS TTL, reconnect time, error spikes |
| **F6: sai SNI/Host header** | Dùng probe với Host sai trong lab | Health check báo sai; điều chỉnh template | Lỗi chứng thư/HTTP 4xx/5xx |
| **F7: thử trọng số 90/10** | Chuyển policy Ratio khi được cho phép | DNS answers theo tỷ lệ xấp xỉ | Actual HTTP requests, không chỉ DNS queries |

### Chỉ số chấp nhận vận hành

~~~text
t0 = thời điểm tạo lỗi có kiểm soát ở primary
t1 = thời điểm health chuyển Abnormal
t2 = thời điểm GTM bắt đầu trả secondary cho truy vấn mới
t3 = thời điểm synthetic client mới sử dụng secondary thành công
t4 = thời điểm tỷ lệ lỗi toàn hệ thống trở lại mức mục tiêu

Detection_time   = t1 - t0
DNS_policy_time  = t2 - t1
User_recovery    = t4 - t0
~~~

Phải có **synthetic monitoring từ nhiều khu vực/ISP** và **application metrics ở hai region**. Lệnh `dig` trả Tokyo chỉ chứng minh chính sách DNS cho truy vấn đó; chưa chứng minh request thành công, transaction không mất dữ liệu hay người dùng cũ đã chuyển vùng.

## 11. Bảo mật, tính nhất quán dữ liệu và phân quyền

1. **RAM least privilege:** tách người được sửa chính sách GTM khỏi người chỉ xem health logs. Kiểm toán thay đổi CNAME, pool, endpoint và template; tránh thao tác thủ công không có change record.
2. **Bảo vệ health endpoint:** trả thông tin tối thiểu, không công bố cấu trúc nội bộ hoặc secret; cho phép địa chỉ probe chính thức qua WAF/firewall theo tài liệu, cập nhật khi danh sách IP thay đổi.
3. **HTTPS trên tất cả region:** hostname người dùng không đổi khi DNS failover nên chứng thư, SNI, policy TLS và redirects của cả SG/JP phải tương thích.
4. **Không dùng private IP cho public GTM:** Internet client không truy cập được private VPC IP. Nếu dịch vụ chỉ nội bộ, cân nhắc **PrivateZone/VPC DNS** và cơ chế failover riêng theo ngữ cảnh.
5. **Đồng bộ dữ liệu trước failback:** GTM đổi đường đi mới, không quản lý active writer, replication lag, backup/restore hoặc chống ghi trùng.
6. **Session/cookie/token phải chịu được multi-region:** cookie mã hóa/khóa xác thực và trạng thái session cần dùng cách lưu trữ hỗ trợ DR hoặc thiết kế stateless.
7. **Không bật endpoint chưa đủ công suất:** health status chỉ cho biết điều kiện probe đạt; không chứng minh cluster Tokyo có đủ capacity cho 100% traffic Singapore.
8. **Giảm route flapping:** chọn ngưỡng probe, non-preemptive khi cần, health dependency hợp lý; không bật/tắt pool liên tục theo một kết quả probe đơn lẻ.

## 12. Giám sát và ước lượng chi phí GTM

### 12.1 Các tín hiệu phải theo dõi

| Nhóm | Dữ liệu | Mục đích |
| --- | --- | --- |
| GTM Endpoint | Health Normal/Warning/Abnormal, probe location, failed threshold | Phân biệt ứng dụng lỗi hay probe/network lỗi |
| GTM Pool | Số endpoint khỏe, pool availability | Dự báo nguy cơ phải chuyển region |
| GTM Access Domain | Enabled, Service Availability, DNS query count | Phát hiện DNS policy không hoạt động |
| DNS resolver | CNAME, A/AAAA, TTL, NXRRSET, query source | Xác nhận người dùng nhận tuyến đúng |
| ALB/Ứng dụng | Request rate, HTTP 5xx, p95/p99 latency, active connections | Đo phân bổ traffic thực và lỗi sau chuyển |
| Database | Replication lag, writer/reader role, failover status | Tránh sai dữ liệu hoặc split brain |
| Hệ thống giám sát | Alert latency, synthetic probe, incident timeline | Đo RTO thực tế và giảm thời gian xử lý |
| Billing | Access Domain, DNS query, health probe, SMS, logs | Kiểm soát chi phí định tuyến và quan sát |

### 12.2 Mô hình tính phí

Theo tài liệu billing GTM 3.0 cập nhật **tháng 9/2026**, có hai cách thanh toán:

- **Subscription:** trả phí instance Standard hoặc Ultimate theo kỳ; có số **detection tasks** mặc định và có thể mua thêm package. Số task phụ thuộc số Address và số Health Check Template áp dụng.
- **Pay-as-you-go:** trả theo **số Access Domain/ngày**, **DNS queries**, **số lần health probe**, **SMS alerts**; bật **Traffic Analysis** hoặc chuyển log sang **SLS** có chi phí bổ sung. Tắt Access Domain không tự dừng probe đã tạo.

Để tập trung vào cách dự toán thay vì chốt một bảng giá có thể thay đổi, đặt các biến đơn giá theo trang billing tại thời điểm triển khai:

~~~text
PayGo_GTM_monthly =
   access_domain_count × billable_days × P_domain_day
 + DNS_queries_month / 10_000 × P_10k_queries
 + Health_probes_month / 10_000 × P_10k_probes
 + SMS_count × P_sms
 + Traffic_Analysis_and_SLS_cost

Health_probes_month ≈ số_endpoint
                    × số_template/port_kiểm_tra_mỗi_endpoint
                    × số_probe_location
                    × (giây_trong_tháng / probe_interval_seconds)

# Công thức health probes chỉ là dự toán cho các task giống nhau;
# đối soát với Usage Quantity do billing hệ thống ghi nhận.
~~~

**Ví dụ số lượng để tính:**

~~~text
2 endpoint × 1 HTTPS check/endpoint × 3 probe locations
× 1 probe/phút × 60 phút/giờ × 24 giờ/ngày × 30 ngày
= 259_200 lần kiểm tra/tháng.
~~~

Nếu gắn nhiều template, port hoặc tăng số điểm probe, lượng probe và **chi phí pay-as-you-go tăng**. Với subscription, đối chiếu **giới hạn task**, edition và package bổ sung; không nhầm số **task** với số **probe** đã chạy.

Chi phí GTM chỉ là một lớp. Khi chuyển Singapore → Tokyo, cần tính thêm **ALB/ECS/ACK/RDS/OSS ở standby**, **public data transfer**, **replication liên vùng**, chi phí duy trì DR và **log/monitoring**. Một standby chạy liên tục có thể tốn ngân sách đáng kể dù không nhận DNS traffic; ngược lại standby quá nhỏ có thể sụp khi toàn bộ traffic chuyển đến.

## 13. Các lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/sửa |
| --- | --- | --- |
| CNAME của ứng dụng không được chấp nhận | Cùng owner name đã có A/AAAA hoặc CNAME khác | Kiểm tra record conflict, chuyển trong cửa sổ thay đổi an toàn |
| DNS vẫn trả IP Singapore sau khi pool SG lỗi | TTL/cache cũ, client giữ kết nối, GTM chưa đánh dấu pool lỗi | `dig` từ nhiều resolver, kiểm tra health state và các timer |
| Probe HTTPS đỏ dù API dùng bình thường | Sai Host/SNI, chứng thư, path, redirect hoặc bị firewall chặn probe IP | `curl --resolve`, kiểm tra template, log ingress, allowlist probe |
| Probe xanh nhưng giao dịch thật lỗi | Path readiness quá nông, dependency chung hỏng | Bổ sung kiểm tra khả năng phục vụ thiết yếu và synthetic transaction |
| Pool được trả khi còn quá ít backend | Health threshold chỉ đòi một endpoint khỏe | Xác định số backend tối thiểu theo năng lực và thay threshold |
| Weighted policy 90/10 nhưng request thành 70/30 | Recursive resolver cache, client behavior, session persistence ngoài GTM | So **HTTP request thật** ở từng region, điều chỉnh dần |
| Truy vấn từ một ISP nhận region ngoài mong đợi | Nguồn DNS resolver khác IP client, ECS không được cung cấp | Kiểm tra query source/EDNS Client Subnet và default line |
| Mọi pool lỗi mà DNS vẫn trả IP | Cơ chế fallback của GTM 3.0 | Kích hoạt cảnh báo outage và maintenance, không coi DNS là circuit breaker tuyệt đối |
| Đã disable Access Domain nhưng vẫn bị tính phí | Health Check Template/task còn chạy; domain vẫn có thể là đối tượng tính phí | Kiểm tra billable items và xóa task/domain khi không dùng, theo tài liệu |
| Failback làm mất dữ liệu/ghi trùng | Primary vừa hồi nhưng dữ liệu chưa đồng bộ, active writer chưa fencing | Dùng non-preemptive, RPO/RTO rõ ràng, chỉ failback sau xác nhận data |
| Không chọn được IPv4 pool cho CNAME access domain | Access Domain Record Type chỉ nhận pool cùng kiểu cho CNAME | Dùng Access Domain A với pool IPv4 hoặc chuyển cả thiết kế sang Domain Name |

**Trình tự điều tra:** xác định domain/record type đúng → xem authoritative CNAME → xem Access Domain enabled và policy → kiểm tra health status của từng pool/address → xem kết quả resolver/TTL ở khu vực khách hàng → kiểm tra HTTPS vào từng ingress và sức khỏe ứng dụng/database → đối chiếu billing/alerts sau sự cố.

## 14. Bài tập tình huống

**Đề bài:** hệ thống `orders-api` có hai vùng Singapore và Tokyo, người dùng toàn cầu truy cập `api.example.com`. Singapore có hai endpoint đáp ứng tải bình thường; Tokyo có một endpoint dự phòng có thể tiếp nhận 100% tải. Cần chuyển sang Tokyo khi mọi endpoint Singapore hỏng, nhưng không tự động chuyển về Singapore nếu database chưa đồng bộ.

1. Vẽ sơ đồ **business domain → GTM Access Domain → hai Address Pool → ba Address → ALB/ứng dụng**. Ghi rõ **Record Type A**, CNAME public DNS và vai trò của TTL.
2. Chọn **inter-pool Sequential**, sequence SG=1, Tokyo=2 và **non-preemptive**. Chọn inter-address policy của SG và điều kiện pool khỏe dựa trên năng lực một endpoint còn lại.
3. Thiết kế HTTPS probe cho `/readyz` với `Host: api.example.com`, port 443, interval 60 giây, 3 lần lỗi liên tiếp; giải thích lợi/hại của việc đổi thành 1 lần lỗi hoặc Ultimate 15 giây.
4. Tính gần đúng **thời gian phát hiện lỗi** từ chu kỳ 60 giây/3 lần lỗi, sau đó giải thích vì sao TTL 60 giây vẫn không bảo đảm mọi người dùng chuyển vùng trong 3–4 phút.
5. Liệt kê **6 phép thử**: normal, một endpoint SG hỏng, toàn bộ SG lỗi, SG phục hồi khi chưa đồng bộ dữ liệu, cả hai pool lỗi, một resolver còn cache cũ. Chỉ rõ **DNS response** và **HTTP/application result** cần theo dõi.
6. Dự toán số health probes trong tháng 30 ngày với **3 endpoint × 1 HTTPS template × 3 probe locations × 1 lần/phút**; phân biệt một **task** với nhiều lần **probe**.
7. Đề xuất alert gồm pool availability, DNS responses, error rate, replication lag và chi phí; viết một runbook 5 bước rollback nếu CNAME làm dịch vụ không truy cập được.

### Đáp án gợi ý

- **Sơ đồ:** `api.example.com CNAME gtm.example.com`; `gtm.example.com` có hai Address Pool: SG ưu tiên 1 và JP ưu tiên 2.
- **Khi chỉ một endpoint SG lỗi:** nếu pool chỉ cần 1 endpoint khỏe, SG vẫn đáp ứng và GTM có thể tiếp tục chọn SG. Nếu policy đòi tất cả backend khỏe, SG sẽ bị coi là bất thường sớm hơn.
- **Khi cả SG lỗi:** truy vấn DNS mới chuyển JP theo Sequential; client cũ có thể dùng IP SG đến khi cache/kết nối được làm mới.
- **Sau SG hồi phục:** non-preemptive giữ JP cho đến khi tổ chức xác minh dữ liệu và quyết định failback.
- **Lỗi của mọi pool:** GTM có thể trả một địa chỉ fallback không khỏe; ứng dụng và quy trình vận hành cần xử lý outage.
- **Số probes:** `3 × 1 × 3 × 60 × 24 × 30 = 388.800` lần/tháng (giả định đều chạy liên tục); thực tế tra usage billing.

## 15. Tài liệu Alibaba Cloud chính thức

Các trang sau mô tả **GTM 3.0** và được tham khảo theo nội dung công bố đến **11/2026**; trước khi áp dụng production cần đối chiếu tài liệu và giá tại thời điểm sử dụng:

- [What is Global Traffic Manager 3.0?](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction) — DNS-level routing, các đối tượng GTM, luồng CNAME.
- [Configure an Access Domain](https://www.alibabacloud.com/help/en/dns/gtm3-access-domain-name-configuration-mode) — A/AAAA/CNAME, TTL, trạng thái, fallback khi pool lỗi.
- [Configure an Address Pool](https://www.alibabacloud.com/help/en/dns/gtm3-address-pool-configuration) — điều kiện health của pool, ánh xạ Address và trạng thái.
- [Endpoint configuration](https://www.alibabacloud.com/help/en/dns/gtm3-address-configuration) — health trạng thái của Address, automatic/manual failover.
- [Health check templates](https://www.alibabacloud.com/help/en/dns/probe-template-configuration) — Ping/TCP/HTTP(S), interval, timeout, Host/SNI, nhiều điểm probe.
- [Set load balancing policies](https://www.alibabacloud.com/help/en/dns/set-the-load-balancing-strategy) — inter-pool/inter-address policy, Sequential, Ratio, Round Robin, Nearest Source.
- [Enable an access domain and direct traffic](https://www.alibabacloud.com/help/en/dns/service-domain-name-access-and-flow.md) — bật domain, CNAME, record conflict, kiểm thử DNS.
- [GTM 3.0 FAQs](https://www.alibabacloud.com/help/en/dns/gtm3-faq) — các tình huống TTL, IP nguồn probe, lỗi DNS.
- [Billing of Global Traffic Manager 3.0](https://www.alibabacloud.com/help/en/dns/gtm3-product-billing) — Subscription, Pay-as-you-go, detection tasks/probes và log.
