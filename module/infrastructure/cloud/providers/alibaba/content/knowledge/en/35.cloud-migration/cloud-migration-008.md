# Diễn tập cutover, chuyển DNS và đánh giá downtime

> **Chương:** Di chuyển hệ thống lên Alibaba Cloud  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Chuyển một ứng dụng đang phục vụ người dùng từ data center hoặc cloud khác lên Alibaba Cloud, nơi nền tảng mới sử dụng VPC, ECS/ACK, ALB, RDS, OSS, RAM, giám sát, backup và các dịch vụ tích hợp sự kiện. Ví dụ xuyên suốt là dịch vụ Java/Spring Boot xử lý đơn hàng.
>
> **Kết quả mong muốn:** Có một kế hoạch cutover có thể thực thi, diễn tập được, chuyển DNS an toàn, kiểm chứng tính nhất quán dữ liệu, đo thời gian gián đoạn từ phía người dùng và biết chính xác khi nào phải dừng hoặc rollback.

## 1. Cutover là gì và vì sao chỉ đổi DNS là chưa đủ?

**Cutover** là thời điểm và quy trình chuyển nguồn phục vụ chính từ hệ thống cũ (**source**) sang hệ thống đích (**target**) sau giai đoạn chuẩn bị, di chuyển dữ liệu và thử nghiệm. Nó là một **thay đổi trạng thái vận hành của toàn bộ dịch vụ**, không chỉ là sửa bản ghi A/CNAME trong DNS.

Hãy hình dung cửa hàng trực tuyến có:

- Người dùng gọi **api.shop.example.com** qua HTTPS.
- Ứng dụng Java/Spring Boot chạy trên VM tại data center cũ.
- MySQL cũ lưu orders, customers và payment status.
- Tệp hóa đơn lưu trên file server.
- Queue xử lý OrderCreated và gửi email.
- Một số bên thứ ba gọi webhook vào tên miền trên.

Sau migration, dịch vụ tương ứng dự kiến chạy trên **Alibaba Cloud ACK hoặc ECS**, qua **Application Load Balancer (ALB)**, dữ liệu trong **ApsaraDB RDS for MySQL**, tệp trong **OSS**, với quyền **RAM/KMS** và giám sát trên **SLS/ARMS**.

Nếu chỉ đổi DNS rồi để cả ứng dụng cũ lẫn mới tiếp tục ghi vào hai database khác nhau, các đơn hàng có thể bị **mất, trùng hoặc chia thành hai lịch sử không thể đối soát**. Nếu ứng dụng mới chỉ trả HTTP 200 trên health check nhưng payment webhook không đi qua WAF/ALB hoặc TLS certificate không đúng, người dùng vẫn bị gián đoạn.

### 1.1. Mục tiêu bài học

Sau bài, người học có thể:

1. Phân biệt cutover, failover, migration, blue/green, canary, DNS propagation và rollback.
2. Xác định ranh giới chuyển traffic và ranh giới chuyển quyền ghi dữ liệu.
3. Lập kế hoạch T-minus/T-zero/T-plus, người chịu trách nhiệm và điểm quyết định go/no-go.
4. Diễn tập một cutover end-to-end trên Alibaba Cloud mà không phá hủy production.
5. Cấu hình và kiểm chứng việc đổi DNS sang ALB, hiểu TTL, cache và thay nameserver.
6. Sử dụng kết quả DTS incremental migration/CDC như một điều kiện trước khi chuyển database writer.
7. Kiểm tra TLS, Host/SNI, WAF, ALB, mạng, danh tính, API và tính nhất quán dữ liệu.
8. Đo downtime, error rate, latency, RTO/RPO và ảnh hưởng nghiệp vụ bằng bằng chứng.
9. Thiết kế rollback có xử lý dữ liệu đã phát sinh sau cutover.
10. Chốt migration khi đã qua hypercare và có biên bản chấp nhận.

## 2. Phân biệt các thuật ngữ dễ nhầm

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Migration | Di chuyển dữ liệu/hệ thống từ source sang target | MySQL cũ sang RDS MySQL, file server sang OSS |
| Cutover | Chuyển nguồn phục vụ chính thức | API chuyển từ old edge sang ALB mới |
| DNS change | Thay bản ghi tên miền | CNAME api.shop.example.com trỏ sang ALB mới |
| DNS propagation | Resolver/client cập nhật bản ghi đã cache | Một số client còn IP cũ trong thời gian TTL |
| Failover | Chuyển sang tài nguyên dự phòng khi sự cố | RDS standby hoặc DR region |
| Blue/green | Hai môi trường sẵn sàng, chuyển traffic | Old và new cùng chạy để test trước |
| Canary | Chuyển một phần traffic hoặc cohort | Bắt đầu 1%, sau đó 10%, 50%, 100% |
| Maintenance window | Khoảng thời gian được duyệt để làm thay đổi | 00:00–02:00, có người trực |
| Freeze writes | Ngăn ghi mới ở dữ liệu nguồn | API tạm từ chối đơn mới hoặc chuyển sang nguồn ghi thống nhất |
| Rollback | Trở lại phương án cũ theo thủ tục được thiết kế | Traffic và data writer được trả về source an toàn |
| Roll forward | Khắc phục target rồi tiếp tục trên nền tảng mới | Sửa secret trên ACK, không quay về DB cũ |
| Hypercare | Giai đoạn giám sát tăng cường sau cutover | Theo dõi 24–72 giờ theo chính sách |
| RTO | Thời gian mục tiêu dịch vụ được khôi phục | 30 phút |
| RPO | Mức mất dữ liệu tối đa được chấp nhận | 0 giao dịch đã xác nhận hoặc tối đa N phút theo BIA |

**Điểm cốt lõi:** DNS quyết định nơi client kết nối, còn database ownership quyết định nơi ghi dữ liệu. Hai chuyển đổi này phải được phối hợp nhưng không nhất thiết xảy ra trong cùng một giây.

## 3. Kiến trúc migration mẫu

~~~mermaid
flowchart LR
    U["Khách hàng / mobile / webhook"] --> DNS["Public DNS: api.shop.example.com"]
    DNS --> OLD["Legacy edge / API"]
    DNS --> NEW["Alibaba Cloud ALB"]
    OLD --> APP1["Spring Boot cũ"]
    APP1 --> DB1[("MySQL source")]
    NEW --> APP2["ACK checkout-api mới"]
    APP2 --> DB2[("RDS MySQL target")]
    DB1 -->|"DTS: full + incremental"| DB2
    APP1 --> FS["Legacy file store"]
    FS -->|"Verified file migration"| OSS[("OSS")]
    APP2 --> OSS
    APP2 --> Q["Queue / event workflow"]
    APP2 --> OBS["SLS / ARMS / metrics"]
~~~

Sơ đồ mô tả **giai đoạn chuẩn bị song song**, không có nghĩa cả app cũ lẫn app mới được phép ghi vào hai database độc lập. Trong suốt cutover cần xác định một **writer authority** duy nhất hoặc có thiết kế đa writer nhất quán được chứng minh riêng.

### 3.1. Những thứ phải sẵn sàng trước DNS cutover

- ALB mới đã có listener HTTPS, certificate và forwarding rules đúng Host/path.
- ACK/ECS application đã sẵn sàng, đúng version image, environment variables và secret.
- RDS đã có schema, dữ liệu và quyền tương thích.
- OSS có đủ object, metadata, checksums và bucket policy.
- Queue, scheduled jobs, outbox, callbacks và hệ thống thanh toán đã có kế hoạch chuyển.
- RAM roles, KMS key, security groups, VPC, NAT và DNS resolution hoạt động.
- Monitoring, alerts, synthetic probes và logs chạy ở cả hai hệ thống.
- Có runbook rollback, chủ sở hữu và mốc ra quyết định.

Không nên chuyển DNS chỉ vì status của các resource Alibaba Cloud là **Running**. Tiêu chí phải dựa vào **hành trình nghiệp vụ end-to-end**.

## 4. Chọn chiến lược cutover theo mức chấp nhận gián đoạn

### 4.1. Big-bang với maintenance window

Các bước khái quát:

1. Thông báo bảo trì.
2. Chặn writes tới source và đợi các giao dịch đang chạy kết thúc.
3. Đồng bộ nốt dữ liệu, kiểm tra consistency.
4. Cho phép target trở thành writer duy nhất.
5. Chuyển traffic qua DNS/edge.
6. Chạy smoke tests và mở dịch vụ.
7. Theo dõi hypercare.

**Ưu điểm:** đơn giản hơn về consistency. **Nhược điểm:** có khoảng không thể ghi dữ liệu; thời gian downtime có thể chịu ảnh hưởng DNS cache và việc chuyển kết nối.

Hợp với ứng dụng nội bộ, giao dịch thấp hoặc business chấp nhận maintenance.

### 4.2. Near-zero-downtime với incremental replication

Trước cutover, chạy **schema/full + incremental data migration** bằng Alibaba Cloud DTS để target bám các thay đổi của source. Trong cửa sổ cuối:

- Tạm ngừng writes ngắn.
- Đợi sync lag về ngưỡng chấp nhận và trạng thái ổn định.
- Xác minh business checkpoints.
- Chuyển writer authority và traffic.
- Khôi phục writes trên target.

Đây là cách **giảm** thời gian ngừng ghi; không được gọi là zero-downtime khi chưa có phép đo xác nhận. DTS không tự đổi DNS, không tự bảo đảm ứng dụng mới đúng và không tự loại bỏ client còn cache địa chỉ cũ.

### 4.3. Blue/green hoặc canary trên tầng HTTP

Nếu old/new backend có thể cùng đọc/ghi **một nguồn dữ liệu được điều phối nhất quán**, có thể chuyển một phần traffic qua ALB routing hoặc giải pháp traffic management, quan sát rồi tăng dần.

**Điều kiện tiên quyết:** giải quyết ranh giới database writer, session state, schema compatibility và idempotency trước. Chuyển 10% khách hàng sang app mới đang ghi DB mới, 90% vẫn ghi DB cũ **không an toàn** nếu không có cơ chế nhất quán được thiết kế và kiểm thử.

### 4.4. Ma trận lựa chọn

| Nhu cầu | Phương án cần cân nhắc | Rủi ro nổi bật |
|---|---|---|
| Chấp nhận maintenance 1 giờ | Big-bang + freeze writes | Thời gian dừng và DNS cache |
| Dữ liệu lớn, downtime hạn chế | DTS full + incremental + ngừng ghi ngắn | Binlog, lag, consistency |
| Có gateway/ingress chung | Blue/green ở ALB/edge | Writer split, routing và session |
| Chuyển từng phần nhỏ | Canary theo cohort, path, tenant | Schema/data compatibility |
| Cần failback sau migration | Reverse sync đã thử hoặc phương án dữ liệu khác | Divergence và reverse replication |
| Multi-region traffic management | GTM / giải pháp DNS traffic có health check | DNS cache, routing không tức thời |

## 5. Business Impact Analysis và success criteria

### 5.1. Không đặt downtime bằng cảm tính

Trước cutover, Product và SRE cùng xác định:

- User journeys không được mất: đăng nhập, tạo đơn, thanh toán, tra hóa đơn.
- Số phút đọc/ghi được phép ngừng.
- Có được đặt hệ thống vào **read-only** không?
- Người dùng có được thấy HTTP 503 và thông báo bảo trì trong bao lâu?
- Có cho phép queue các yêu cầu mới không? Nếu có, hệ thống phải **lưu bền vững và có khả năng replay** trước khi xác nhận thành công.
- RPO của orders và payments, cách đối soát trạng thái bên thứ ba.
- Các mốc business peak cần tránh: flash sale, tháng tài chính, thanh toán lương.
- Pháp lý hoặc SLA yêu cầu thông báo và người phê duyệt nào.

### 5.2. Bảng tiêu chí nghiệm thu minh họa

| Tiêu chí | Mục tiêu giả định | Phép đo |
|---|---|---|
| Không mất đơn đã xác nhận | 0 | Reconciliation IDs/outbox/payment |
| Planned write unavailability | Tối đa 10 phút | Synthetic create-order probe |
| End-to-end service downtime | Tối đa 15 phút | External probes từ nhiều địa điểm |
| HTTP 5xx ratio | Không vượt 1% trong cửa sổ được duyệt | ALB + app metrics |
| P95 checkout latency | Dưới 1,5 giây sau ổn định | ARMS/tracing |
| Database incremental lag trước freeze | Dưới 5 giây và ổn định | DTS console + checkpoint |
| Target database writer | Duy nhất target sau commit | DB sessions và application telemetry |
| TLS/Auth/Webhook | 100% critical checks PASS | Synthetic và integration tests |
| Rollback readiness | Thực thi trong 20 phút nếu còn an toàn | Runbook drill |
| Monitoring/alerts | Đầy đủ, có dữ liệu từ cả paths | SLS/ARMS/ALB/dashboard |

**Đây là số minh họa cho bài học**, không phải mức cam kết Alibaba Cloud. Cần chọn ngưỡng phù hợp SLO/RTO/RPO và lưu văn bản phê duyệt.

### 5.3. Tiêu chí go/no-go phải đo được

Không viết “hệ thống có vẻ ổn”. Ví dụ:

- DTS ở giai đoạn incremental và không có dữ liệu lỗi;
- Đã freeze writes, không còn giao dịch nguồn mới;
- Checkpoint dữ liệu source/target khớp;
- Synthetic order qua target thành công;
- Không có lỗi TLS/Host/WAF nghiêm trọng;
- Đội trực đầy đủ, on-call có quyền rollback;
- Old edge còn sẵn sàng trong cửa sổ dual-DNS;
- Quota/IP/capacity ở target đủ peak load.

Nếu một điều kiện trọng yếu FAIL hoặc UNKNOWN, phải hoãn hoặc có risk acceptance chính thức; không tự suy đoán thành PASS.

## 6. Phân chia trách nhiệm và quyền quyết định

| Vai trò | Trách nhiệm trước cutover | Tại T0 | Sau cutover |
|---|---|---|---|
| Cutover commander | Lập runbook, điều phối owner | Ra lệnh GO/STOP/ROLLBACK | Chốt kết quả và incident |
| Business owner | Duyệt maintenance và tác động | Quyết định mức chấp nhận dịch vụ | Xác nhận nghiệp vụ |
| DBA/Data lead | DTS, backup, checkpoint, writer | Freeze/sync/commit DB | Đối soát dữ liệu |
| Platform/SRE | VPC, ACK/ECS, ALB, autoscaling | Traffic shift, monitoring | Capacity, hypercare |
| DNS/Network owner | TTL, records, certificates, routes | Đổi record, kiểm resolver | Giữ old edge và theo dõi cache |
| App lead | API, jobs, sessions, feature flags | Smoke tests và bật writes | Theo dõi lỗi/latency |
| Security/Compliance | RAM, KMS, WAF, audit, PII | Kiểm soát thay đổi rủi ro | Audit và credential cleanup |
| Incident scribe | Mốc UTC, lệnh, evidence | Ghi mọi quyết định | Báo cáo downtime |
| External integrations owner | PSP/webhook/email/SMS | Xác minh callback routes | Reconciliation và backlog |

**Đặt một commander duy nhất** điều phối thứ tự. Không để DBA, DNS owner và application owner cùng tự chuyển cấu hình theo giờ riêng mà chưa có một chuỗi “ready → freeze → commit → route”.

### 6.1. Phê duyệt thay đổi có kiểm soát

Một change ticket nên có:

- Thông tin domain, source/target endpoints và region.
- Phạm vi giao dịch bị ảnh hưởng.
- Maintenance window theo múi giờ và UTC.
- Runbook version và Git commit.
- Checkpoint/snapshot backup, yêu cầu RPO/RTO.
- Phương án forward/rollback.
- Người có quyền commit và người xác minh.
- Kênh bridge/war-room, số liên lạc và điều kiện dừng.

## 7. Diễn tập cutover không được bỏ qua

### 7.1. Dry-run là gì?

**Dry-run** là diễn tập chuỗi thao tác migration trên staging hoặc môi trường tương đương, dùng dữ liệu giả hoặc dữ liệu đã ẩn danh, có đo thời gian, phát hiện lỗi và đánh giá runbook.

Không coi “đã deploy app mới lên ACK” là một cuộc diễn tập cutover. Phải thử **cả trình tự chuyển writer, route, DNS, validate, rollback, giữ old edge và xử lý stale clients**.

### 7.2. Các mức diễn tập

| Mức | Phạm vi | Giá trị |
|---|---|---|
| Tabletop | Đi qua runbook trên giấy | Tìm bước mơ hồ, owner thiếu, quyền thiếu |
| Preflight technical | Thử network, cert, RDS, OSS, ACK, probes | Tìm kết nối và quyền không hợp lệ |
| Functional cutover lab | Chuyển app/dữ liệu giả + DNS lab | Đo downtime, lag, rollback |
| Load/performance rehearsal | Traffic giả gần peak, cutover dưới tải | Kiểm tra headroom/timeout/retry |
| Failure injection | DTS lag, resolver stale, target 5xx | Xác minh STOP/ROLLBACK |
| Full dress rehearsal | Mô phỏng time window, người trực, quyết định | Kiểm tra phối hợp end-to-end |

### 7.3. Tính tương đương môi trường

Một lab dùng database 1 GB không chứng minh restore/initial sync của production 2 TB hoàn thành cùng thời gian. Với bài test đáng tin:

- Dung lượng và cardinality dữ liệu đại diện.
- Tốc độ writes/reads/queue phù hợp.
- Network topology/VPC/NAT/firewall gần production.
- Cùng loại ALB/ACK node pools/engine version.
- Tương thích schema, indexes và constraints.
- Có external integration stubs đủ kiểm tra callback/timeout.
- Quyền RAM/KMS/CORS/cert được cấu hình gần với thực tế.
- Giữ bí mật, không copy raw PII/credential vào lab.

Nếu không tái hiện được hoàn toàn, ghi **điểm khác biệt và độ tin cậy của phép đo**.

## 8. Timeline T-minus, T-zero và T-plus

Một cutover có thể dùng kế hoạch sau (các mốc ví dụ, thay theo BIA):

| Mốc | Công việc | Bằng chứng/owner |
|---|---|---|
| T-14 ngày | Inventory dependencies, đánh giá RTO/RPO, chạy DTS full sync | Data/platform |
| T-7 ngày | Diễn tập end-to-end lần 1, sửa runbook | All leads |
| T-3 ngày | Hoàn tất application/API tests, WAF, DNS, TLS, backup | SRE/security |
| T-2 ngày | Hạ TTL record theo mức DNS edition hỗ trợ | DNS owner |
| T-1 ngày | Xác minh TTL cũ đã trôi qua, DTS lag ổn định | DNS/DBA |
| T-4 giờ | Freeze release, confirm support/on-call, backup final | Commander |
| T-1 giờ | Preflight ALB, ACK, RDS, OSS, queue, security | Tech leads |
| T-15 phút | War-room, final GO/NO-GO, kiểm tra probes | Commander |
| T0 | Bật write freeze, drain request/jobs, đánh dấu checkpoint | App/DBA |
| T+5 phút | Xác nhận incremental sync bắt kịp và consistency | DBA |
| T+8 phút | Chuyển database writer sang target và kiểm test | DBA/App |
| T+10 phút | Chuyển edge/DNS, cho phép traffic theo kế hoạch | DNS/SRE |
| T+15 phút | Chạy E2E checks, theo dõi 5xx/latency/orders | QA/SRE |
| T+30 phút | Phê duyệt GO hoặc rollback trước deadline | Commander |
| T+2 giờ | Đối soát backlog/callbacks/dữ liệu | App/Data |
| T+24–72 giờ | Hypercare và tối ưu, quyết định decommission | All leads |

**Không sử dụng chính xác bảng mốc giả định như lịch chạy thật.** Nếu công việc ở T+5 phút chưa xong, không được tự động làm tiếp bước T+8 phút. Runbook dùng **điều kiện chuyển trạng thái**, không chỉ đặt đồng hồ.

## 9. Độ trễ DNS: TTL là yếu tố cần thiết nhưng không đủ

### 9.1. DNS caching vận hành ra sao?

**TTL (Time to Live)** là thời gian resolver được phép cache một câu trả lời DNS. Khi authoritative DNS đổi record, các recursive resolvers có thể vẫn giữ câu trả lời cũ tới lúc TTL hết. Hành vi tại ISP, corporate DNS, trình duyệt, JVM/mobile app và connection pools còn có thể khiến client tiếp tục tới địa chỉ cũ lâu hơn dự kiến.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as Recursive resolver
    participant A as Authoritative DNS
    C->>R: Resolve api.shop.example.com
    R->>A: Cache miss -> query
    A-->>R: Old endpoint, TTL=3600
    R-->>C: Old endpoint
    Note over A: Operator changes record at T0
    C->>R: Resolve again before expiry
    R-->>C: Still old endpoint from cache
    Note over R: TTL expires
    C->>R: Resolve
    R->>A: Fresh query
    A-->>R: New ALB endpoint
    R-->>C: New endpoint
~~~

Theo tài liệu Alibaba Cloud DNS, bản ghi mới chưa từng được cache có thể có hiệu lực nhanh, nhưng **bản ghi sửa/xóa** thường phải chờ cache hết TTL cũ. Một số recursive resolvers có thể giữ lâu hơn giá trị đặt; vì vậy **không có thời điểm chuyển DNS toàn cầu chính xác tuyệt đối**.

[Tài liệu: DNS resolution effective time](https://www.alibabacloud.com/help/en/dns/pubz-parse-effective-time-faq).

### 9.2. Hạ TTL phải làm đủ sớm

Ví dụ:

- TTL hiện tại: **3600 giây**.
- Muốn TTL khi cutover: **300 giây**.
- T-2 ngày: chỉnh TTL từ 3600 xuống 300.
- Chờ **ít nhất một chu kỳ TTL cũ** (cộng buffer theo chính sách và tình hình resolvers).
- Xác nhận các resolver thực đã nhận TTL mới trước T0.
- T0: đổi giá trị record từ old endpoint sang ALB mới.
- Giữ old endpoint hữu dụng sau T0 vì có khách hàng/resolver cache lâu.

**Sai cách:** T0 mới đổi TTL từ 3600 xuống 60 rồi lập tức sửa record. Nhiều resolver đã cache theo TTL 3600 từ trước nên không thể bắt chúng quên cache sớm.

### 9.3. TTL thấp không phải zero downtime

TTL 60 hoặc 300 giây chỉ là một phần dự đoán. Thời gian chuyển quan sát được còn phụ thuộc:

- Recursive resolvers tôn trọng hoặc ghi đè TTL.
- Browser/mobile/JVM DNS cache.
- HTTP Keep-Alive, HTTP/2 và WebSocket long-lived connections.
- Proxy/CDN và internal/private DNS caches.
- IPv4 A, IPv6 AAAA, CNAME chain hoặc alias records.
- Session affinity, TLS and retry settings.
- Giám sát resolver ở từng network/region.

Do đó cần **giữ đường đi cũ hoạt động hoặc forward traffic có kiểm soát**, không shutdown source ngay sau khi đổi record.

### 9.4. DNS record change khác thay NS nameservers

| Hành động | Điểm thay đổi | Điều cần lưu ý |
|---|---|---|
| Đổi A/CNAME | IP hoặc target DNS của một hostname | Phụ thuộc TTL record cũ và caches |
| Đổi record TXT/MX | Xác minh hoặc mail routing | Có dịch vụ khác bị ảnh hưởng |
| Đổi authoritative NS | Nhà cung cấp DNS của toàn zone | Cache delegation NS ở registrar/TLD có thể lâu |
| Đổi CNAME sang ALB | Edge đích của app | TLS/Host/routing và DNS cache |
| Đổi DNS bằng GTM | Câu trả lời theo health/weights | DNS-level steering, không điều khiển session đã kết nối |

Theo Alibaba Cloud, thay nameservers có thể mất **tới khoảng 48 giờ** để propagation trên một số TLD; nếu di chuyển DNS hosting, phải duy trì dữ liệu zone **nhất quán ở cả old và new DNS providers** trong thời gian chuyển. [Alibaba Cloud DNS NS FAQ](https://www.alibabacloud.com/help/en/dns/pubz-dns-server-related-faq).

**Đừng lồng một migration authoritative DNS không cần thiết vào cùng cửa sổ application cutover**; nếu cần, lập một bước dự án riêng.

## 10. CNAME cho Alibaba Cloud ALB và những kiểm tra bắt buộc

### 10.1. Trỏ domain sang ALB

Với public ALB, cách được khuyến nghị là dùng **CNAME của domain do doanh nghiệp sở hữu** trỏ tới **DNS name của ALB instance**.

~~~text
Hostname: api.shop.example.com
Record type: CNAME
Record value: <your-alb-dns-name-provided-by-console>
TTL: <reviewed-value-supported-by-your-DNS-edition>
~~~

**Không tự dùng EIP/VIP của một AZ để tạo A record thay cho CNAME nếu không có lý do và cơ chế failover riêng.** ALB CNAME cho phép ALB trả về địa chỉ của các zone còn hoạt động khi có zone failure.

Theo tài liệu ALB cập nhật, **ALB DNS name của instance mới không được dùng làm địa chỉ truy cập nghiệp vụ trực tiếp**. Truy cập trực tiếp có thể nhận 403 hoặc trang từ chối; phải dùng custom domain và CNAME phù hợp. [Tài liệu cấu hình CNAME cho ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb).

### 10.2. Kiểm tra đúng trước cutover

- ALB public/private mode và vSwitch AZ tương ứng.
- HTTPS listener, backend server group, port, path, forwarding rules.
- Certificate SAN/CN hợp với **api.shop.example.com**, không chỉ tên ALB.
- WAF/CDN/routing có dùng tên miền khác và cơ chế forwarding không?
- Access control, Security Group, Network ACL cho phép end-user và health check.
- Health check path phản ánh readiness nhưng không quá phụ thuộc một dịch vụ chậm.
- External provider callback/webhook có allowlist IP/host hay không.
- CORS origins, OAuth callback URIs, cookie Domain/SameSite/Secure và CSP đã kiểm.
- Nếu dùng IPv6, đã có AAAA/dual-stack hoặc kế hoạch rõ ràng.
- Nếu hostname là apex domain, CNAME có thể không phù hợp DNS chuẩn; cần xem ALIAS/ANAME hoặc sản phẩm DNS hỗ trợ và thiết kế riêng.

### 10.3. Giới hạn ALB health check

ALB có health checks và routing tránh backend unhealthy, nhưng khi **mọi backend của một server group đều unhealthy**, ALB có cơ chế **fail-open** trong một số tình huống và vẫn phân phối request tới các backend đó. Vì vậy không kết luận service sẽ an toàn chỉ vì có health check; cần business synthetic probes và 5xx SLI. [ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

## 11. Kiểm tra DNS trước và sau bằng công cụ đọc-only

Các ví dụ dùng domain **api.shop.example.com** mang tính minh họa, không phải domain doanh nghiệp thật.

### 11.1. Kiểm tra từ nhiều resolver

~~~bash
# Resolver của môi trường đang chạy
dig api.shop.example.com CNAME +noall +answer
dig api.shop.example.com A +noall +answer

# Các public resolvers (chỉ sử dụng theo chính sách mạng được phép)
dig @1.1.1.1 api.shop.example.com A +noall +answer
dig @8.8.8.8 api.shop.example.com A +noall +answer
dig @223.5.5.5 api.shop.example.com A +noall +answer

# Xem chuỗi truy vấn DNS và authoritative delegation
dig +trace api.shop.example.com
~~~

Có thể dùng **nslookup** trên Windows:

~~~powershell
nslookup -type=CNAME api.shop.example.com
nslookup api.shop.example.com 223.5.5.5
~~~

Các lệnh chỉ đọc DNS. Không có kết quả đồng nhất giữa vài public resolvers **không tự chứng minh** mọi người dùng đã chuyển; cần telemetry từ mạng thực và các external probes.

### 11.2. Phân biệt authoritative answer với recursive cache

- Query authoritative DNS server cho thấy record mới đã được xuất bản.
- Query recursive resolver cho biết câu trả lời nơi client có thể nhận.
- DNS caches ở ứng dụng và connection pools có thể vẫn sử dụng địa chỉ cũ.

Cần ghi kèm TTL, thời gian UTC, resolver, A/AAAA/CNAME và câu trả lời nhận được. Không chỉ ghi một screenshot từ máy quản trị.

### 11.3. Health check target trước khi đổi domain

**Ưu tiên:** dựng hostname pre-cutover đã được phê duyệt như **cutover-lab.shop.example.com** hoặc **preprod-api.shop.example.com**, CNAME sang ALB mới, cấu hình TLS và Host forwarding hợp lệ, rồi chạy synthetic API end-to-end trên hostname này.

Không dùng lệnh **curl https://alb-name...** để kết luận ALB production đã sẵn vì ALB DNS name không dành cho truy cập trực tiếp sau nâng cấp. Nếu phải kiểm tra request theo domain production trước cutover, cần giải pháp test giữ đúng TLS SNI và Host (chẳng hạn request routing trong môi trường kiểm thử riêng), có thể dùng **curl --connect-to** sau khi được network owner xác minh endpoint/test support.

Ví dụ kiểm tra trên **preprod hostname có certificate và backend rule đã cấu hình**:

~~~bash
curl --fail-with-body --silent --show-error \
  --connect-timeout 3 --max-time 10 \
  https://preprod-api.shop.example.com/actuator/health/readiness
~~~

**--fail-with-body** yêu cầu curl hỗ trợ tùy chọn; dùng phiên bản curl phù hợp. Actuator path chỉ hoạt động nếu Spring Boot có Actuator và cấu hình readiness.

## 12. DNS weighted traffic và GTM: khi nào nên dùng?

Với yêu cầu phân phối traffic giữa nhiều edge/regions, Alibaba Cloud **Global Traffic Manager (GTM)** có policy routing, health checks và failover ở **tầng DNS**.

- GTM trả địa chỉ đích theo chính sách; **request của người dùng không đi xuyên qua GTM** như một HTTP proxy.
- Phân phối theo DNS answer/recursive resolver nên **không cam kết chính xác 10% requests** sẽ vào target khi chọn weight 10%.
- Resolver cache và kết nối HTTP có thể duy trì đường cũ.
- Một global health check không chứng minh business orders đang được commit đúng.
- Cross-region cutover cần đánh giá RPO, data residency, DB writer và session state.

Nếu cả old/new services nằm sau một edge chung có thể điều khiển ALB backend/forwarding rules theo nhóm, traffic shifting ở tầng HTTP có thể chi tiết và có rollback nhanh hơn sửa DNS. Nhưng phải tránh tạo vòng proxy và đảm bảo backend health/capacity.

[Alibaba Cloud GTM 3.0](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction).

## 13. DTS: di chuyển dữ liệu trước khi chuyển writer

### 13.1. Full migration và incremental migration

**Data Transmission Service (DTS)** hỗ trợ di chuyển dữ liệu nhiều database. Với ví dụ MySQL → RDS MySQL:

- **Schema migration:** tạo định nghĩa bảng, index và một số đối tượng theo khả năng hỗ trợ.
- **Full data migration:** chuyển dữ liệu lịch sử.
- **Incremental data migration:** đọc binlog/changes để target cập nhật khi source tiếp tục ghi.

Với tình huống muốn giảm thời gian ngừng ghi, nên cấu hình **schema + full + incremental trong một kế hoạch từ đầu**, không tùy ý chạy full rồi mới bật incremental nếu có khoảng trống dữ liệu giữa hai giai đoạn. [DTS migration FAQ](https://www.alibabacloud.com/help/en/dts/faq).

### 13.2. Precheck DTS

| Kiểm tra | Tại sao quan trọng |
|---|---|
| Source và target engine/version | Tránh SQL/type/DDL không tương thích |
| Binlog mode/format và retention | DTS cần đọc chuỗi thay đổi liên tục |
| RAM/DB account permission | Migration phải có quyền tối thiểu nhưng đầy đủ |
| Network/VPC/VPN/whitelist | DTS đọc source và ghi target |
| DDL freeze | Một số DDL trong migration có thể gây lỗi |
| Primary keys/unique constraints | Cần giữ semantics dữ liệu |
| Unsupported objects/triggers/events | Có thể cần di chuyển riêng, kiểm tra thứ tự enable |
| Target capacity/storage/IOPS | Full load và replication có thể gây quá tải |
| Character set/time zone/collation | Dễ làm lệch dữ liệu ứng dụng |
| Long transactions | Giữ log và ảnh hưởng tiến độ cutover |
| Continuous CDC monitoring | Lag thấp một lúc chưa đủ nếu job không ổn định |
| Data validation | Row counts, checksums, business invariants |

Theo tài liệu DTS MySQL, yêu cầu binlog retention, DDL/trigger compatibility và một số nguồn dữ liệu có giới hạn riêng. Không dùng một cấu hình mặc định cho mọi database engine. [DTS MySQL precautions](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database).

### 13.3. Đừng nhầm DTS lag với dữ liệu đã nhất quán hoàn toàn

Khi không có writes trong thời gian dài, cách DTS tính lag dựa timestamp thay đổi có thể không phản ánh đúng như mong đợi. Cần:

- Theo dõi task state, warnings, throughput, errors.
- Sử dụng checkpoint/heartbeat được thiết kế hợp lệ.
- Ngừng writes nguồn ở thời điểm cutover.
- Đợi trạng thái incremental **Undelayed** ổn định.
- So sánh dữ liệu nghiệp vụ đến mốc cutover.

**Lag = 0 không tự bảo đảm đủ bảng, trigger, event, file OSS hoặc các side effects đã được chuyển.**

## 14. Chuyển quyền ghi: bước quan trọng hơn đổi DNS

### 14.1. Mô hình single writer

~~~mermaid
stateDiagram-v2
    [*] --> SOURCE_WRITES
    SOURCE_WRITES --> WRITES_FROZEN: T0 / stop accepting new writes
    WRITES_FROZEN --> SOURCE_DRAINED: active transactions complete
    SOURCE_DRAINED --> TARGET_CAUGHT_UP: DTS incremental synced
    TARGET_CAUGHT_UP --> TARGET_WRITES: verify consistency / transfer writer
    TARGET_WRITES --> HYPERCARE: route + validate user journeys
    HYPERCARE --> COMPLETED: approved stable
~~~

**Invariant:** không được có hai nguồn ghi độc lập khi chưa có thiết kế dual-write/conflict resolution chính thức.

Các thành phần cần được dừng/đổi:

- API POST/PUT/PATCH/DELETE ghi DB.
- Background schedulers, cronjobs, queue consumers.
- Payment/webhook handlers, batch import.
- Admin tools, database clients, ETL integrations.
- Cache warming/jobs có side effects.
- Monitoring agents hoặc DTS accounts gây ghi phụ ngoài mục tiêu.

### 14.2. Khi freeze writes

Có ba cách, mỗi cách có giới hạn:

1. **Maintenance mode:** trả HTTP 503 có nội dung hợp lý; có thể kèm Retry-After, nhưng **không giả định mọi client tự retry**.
2. **Read-only mode:** cho phép GET nghiệp vụ không làm thay đổi dữ liệu, chặn các thao tác ghi.
3. **Durable intake queue:** nhận yêu cầu và chỉ xác nhận khi chúng đã được lưu bền vững; cần idempotency, thứ tự và replay đúng sau cutover.

Không được trả HTTP 200 “đơn đã đặt” nếu request mới chỉ ở bộ nhớ volatile, có thể biến mất khi server restart. Với thanh toán cần đối soát trạng thái PSP và idempotency keys.

### 14.3. Trình tự DTS cutover tham khảo

Tài liệu chính thức DTS mô tả quy trình workload switchover gồm:

1. DTS đã ở **Incremental Data Migration**, trạng thái Undelayed hoặc lag thấp.
2. **Dừng traffic ghi** về source và xác nhận không còn sessions đang ghi.
3. Đợi DTS trở lại **Undelayed ổn định** (tài liệu ví dụ yêu cầu ít nhất một phút) sau khi dừng ghi.
4. Thực hiện thao tác pause/stop DTS theo **quy trình hiện hành và loại task**.
5. Nếu cần failback, chuẩn bị reverse migration/synchronization theo hướng dẫn, không tự coi DNS rollback là rollback dữ liệu.
6. Chỉ sau khi có mốc dữ liệu được chấp thuận mới chuyển application writer về target và tiếp tục traffic.

[Tài liệu chính thức: DTS Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1).

**Lưu ý:** tài liệu DTS có những bước tạm bật quyền ghi nguồn để thiết lập reverse task theo workflow riêng. Không tự làm theo từng dòng mà bỏ qua điều kiện khóa writes của ứng dụng: phải có DBA điều phối để **source DB không nhận business writes mới sau khi target trở thành writer**, và tránh hai migration tasks tranh chấp dữ liệu.

## 15. Vấn đề stale DNS clients khi ứng dụng cũ vẫn hoạt động

### 15.1. Vấn đề

T0 thay CNAME sang ALB mới, nhưng một số clients còn cached endpoint cũ. Nếu app cũ vẫn ghi MySQL source còn app mới ghi RDS target, dữ liệu bị phân tách.

Phải lựa chọn xử lý old endpoint sau T0:

| Phương án | Điều kiện dùng | Rủi ro/giới hạn |
|---|---|---|
| Old edge reverse-proxy requests sang target | Có proxy support, TLS/Host/headers phù hợp | Thêm hop, rate limit, identity, latency |
| Old app đọc/ghi vào **cùng authoritative target DB** | App cũ tương thích schema, network và secrets | Hai app versions cùng ghi cần compatibility |
| Old edge trả maintenance cho stale clients | Business chấp nhận downtime ngắn | Người dùng cache lâu có thể tiếp tục lỗi |
| Dual-write có kiểm soát | Có thiết kế consistency/idempotency riêng và test | Phức tạp, rất dễ mất/trùng dữ liệu |
| Điều hướng bằng GTM/ALB ở common edge | Đã chuẩn bị edge chung | TTL/state/capacity vẫn cần kiểm chứng |

**Không để source DB tự do nhận writes sau cutover** chỉ để “giữ tương thích với DNS cache”. Một old edge proxy sang target, khi thiết kế đúng, giúp stale clients vẫn dùng một backend writer mà không cần đồng bộ ngược ngay lập tức.

### 15.2. Hệ thống đa trạng thái cần chuyển cùng nhau

Có thể cần chuyển:

- WebSocket/streaming sessions: drain hoặc reconnect có thông báo.
- Background job scheduler: bảo đảm một leader/một job authority.
- Payment callback: allowlist và webhook URL, token/signature validation.
- OAuth redirect URI: danh sách URI được đăng ký trước.
- Cookies/session storage: tương thích Domain, Secure, SameSite và secret keys.
- Queue consumers: không xử lý trùng cùng event trên old/new clusters.
- Object upload/download: OSS bucket/key, signed URLs và CORS.
- Email delivery: không gửi trùng khi replay.
- Webhook retries: idempotency trên target.

## 16. Phương án rollback thật sự

### 16.1. Rollback traffic khác rollback dữ liệu

Nếu sau cutover target đã nhận **500 đơn mới**, việc đổi DNS về source không khiến 500 đơn đó xuất hiện trên source. Nếu source app không hiểu schema mới hoặc reverse CDC chưa sẵn, rollback DNS có thể làm mất dữ liệu từ góc nhìn khách hàng.

Phải xác định:

1. **Rollback window**: còn được quay về source đến khi nào?
2. **Data authority**: nguồn nào đang nhận writes?
3. **Reverse replication**: có replicate từ target về source không, có được hỗ trợ và test không?
4. **Reconciliation**: đơn hàng, payments, queue, OSS và callbacks được khôi phục thế nào?
5. **Schema compatibility**: version code/schema nào chạy ở source?
6. **Traffic routing**: client cached ALB mới có còn được phục vụ nếu DNS revert?
7. **Fencing**: làm sao chặn nguồn cũ hoặc mới tiếp tục ghi nhầm?

### 16.2. Các chiến lược rollback

| Chiến lược | Khi nào phù hợp | Điều kiện |
|---|---|---|
| Abort trước mở writes target | Cutover chưa tạo dữ liệu mới | Có thể đổi route về source với dữ liệu không lệch |
| Roll forward trên target | Lỗi cấu hình/redeploy nhỏ, dữ liệu target đúng | Sửa nhanh hơn rollback, có guardrail |
| Fail back với reverse DTS | Có reverse incremental task được hỗ trợ | Đã thiết lập/test, lag, consistency |
| Read-only + reconcile | Data divergence hoặc payment bất định | Dừng writes, đối soát, ra quyết định |
| Restore từ backup | Lỗi logic/corruption nghiêm trọng | RPO/RTO, PITR và tránh ghi đè dữ liệu mới |

Reverse DTS là **cơ chế có điều kiện và cần cấu hình trước** theo loại source/target; không phải mặc định có thể bật trong vài giây. Với những trường hợp không hỗ trợ đồng bộ ngược, rollback sau khi target có business writes có thể không khả thi trong thời gian ngắn.

### 16.3. Quy tắc dừng an toàn

Nếu phát hiện giao dịch trùng hoặc hai nguồn ghi đồng thời, **không tự động đổi DNS qua lại**. Ưu tiên:

- Dừng writes có kiểm soát.
- Chụp bằng chứng, checkpoint và log.
- Xác định nguồn authoritative.
- Đối soát với payment provider và event bus.
- Chọn tiến lên hoặc failback cùng DBA/data owner.
- Chỉ mở traffic sau khi consistency được xác nhận.

### 16.4. Cửa sổ dual-run

Giữ hạ tầng old edge/source trong một thời gian để phục vụ cached clients, nhưng không nhất thiết cho phép old DB ghi. Decommission chỉ sau khi:

- DNS query/edge request count đã giảm theo tiêu chí.
- Không còn callback hoặc worker cần old endpoint.
- Data reconciliation hoàn tất.
- Business owner phê duyệt kết thúc hypercare.
- Backup/retention của source đã được thiết lập.
- IAM/credential cleanup và billing được kiểm soát.

## 17. Downtime được đo thế nào?

### 17.1. Planned window không đồng nghĩa actual downtime

Một maintenance window 01:00–03:00 là khoảng cho phép thay đổi, **không phải** dịch vụ nhất thiết ngừng đủ 120 phút. Ngược lại, nếu DNS cache khiến một nhóm khách hàng lỗi sau 03:00, actual impact có thể kéo dài hơn window.

Định nghĩa cần ghi rõ:

- **Start:** thời điểm đầu tiên hành trình quan trọng không còn đáp ứng tiêu chí thành công.
- **End:** thời điểm hành trình trở lại đáp ứng tiêu chí được duyệt **và ổn định đủ lâu**.
- **Population:** nhóm khách hàng, region, ISP, API, mobile/web.
- **Metric:** request success, order creation success, 5xx, timeout, latency.
- **Threshold:** lỗi nhỏ trong lần probe đơn lẻ có tính là downtime hay không theo SLO.

### 17.2. Công thức thời gian gián đoạn

Với một giai đoạn không khả dụng liên tục:

\[
D = T_{\mathrm{recovered}} - T_{\mathrm{unavailable}}
\]

Ví dụ:

~~~text
00:58:00  Bắt đầu war-room
01:00:00  Bật write freeze
01:02:30  Synthetic create-order bắt đầu trả maintenance
01:06:00  DTS lag về 0, kiểm checkpoint
01:08:00  Target writer đã bật
01:09:30  DNS CNAME thay đổi
01:13:00  Synthetic create-order từ 3 probes đều thành công
01:15:00  Xác nhận ổn định qua nhiều chu kỳ probe

Actual measured downtime (theo định nghĩa):
  01:02:30 -> 01:15:00 = 12 phút 30 giây

Write freeze total:
  01:00:00 -> 01:08:00 = 8 phút

Change window:
  Bắt đầu 00:58, còn đang giám sát sau 01:15
~~~

Không gọi 8 phút write freeze là toàn bộ downtime nếu các API khác vẫn đọc được hoặc nếu stale clients còn lỗi sau đó. Các số liệu cần được báo theo **đúng điều kiện quan sát**.

### 17.3. Synthetic probes có độ phân giải

Nếu probe chạy mỗi 30 giây, thời điểm dịch vụ lỗi thực có thể nằm giữa hai lần đo. Kết quả đo là **xấp xỉ có sai số**, không phải thời gian chính xác đến mili giây.

Để tăng tin cậy:

1. Probe từ nhiều khu vực/network.
2. Đo cả DNS resolution và HTTP/TLS/critical journey.
3. Ghi timestamp UTC, status, duration, route/source.
4. Phân biệt failure do mạng của probe với lỗi hệ thống.
5. Kết hợp logs request tại old/new edges, ALB và app.
6. Đối chiếu với dữ liệu đơn hàng thật và synthetic transactions.

## 18. RPO sau cutover: đừng chỉ dựa vào replication lag

**RPO** đo mức dữ liệu có thể mất khi khôi phục, không phải latency DNS. Khi cutover, mục tiêu có thể là **không mất bất kỳ đơn hàng nào đã xác nhận với khách**.

Các phép đo:

- Chốt timestamp/checkpoint và transaction ID nguồn trước freeze.
- Lưu danh sách hoặc watermark các orders/payments/outbox cần có.
- Xác minh target có những transaction IDs đó.
- Kiểm số bản ghi bị thiếu/nhân đôi hoặc trạng thái sai.
- Đối soát với gateway thanh toán, OSS invoices và message consumers.
- Ghi những yêu cầu đang xử lý khi freeze và kết quả cuối.

### 18.1. Row count không đủ

Hai DB có cùng **COUNT(*)** vẫn có thể khác bản ghi. Kiểm tra nên bao gồm:

- Primary keys, unique constraints, foreign keys.
- Checksums/hash theo từng nhóm/partition hoặc tool validation được duyệt.
- Business invariants, tổng thanh toán/đơn hàng theo kỳ và trạng thái.
- Time zone, character set, decimal precision và NULL semantics.
- Missing / duplicate outbox messages.
- Event order, retries và dead-letter queue.

Với dữ liệu lớn, dùng incremental validation và sample có căn cứ, kết hợp full/critical-domain validation theo rủi ro. **Đừng chạy truy vấn toàn bảng rất nặng trên production peak** để đổi lấy một báo cáo consistency.

### 18.2. Ví dụ SQL đọc-only theo mốc

~~~sql
-- Chỉ mang tính hướng dẫn: schema và timezone phải khớp thực tế
SELECT COUNT(*) AS total_orders
FROM orders
WHERE created_at < '2026-11-29 01:00:00';

SELECT status, COUNT(*) AS n
FROM orders
WHERE created_at < '2026-11-29 01:00:00'
GROUP BY status;
~~~

Các query chỉ cho số liệu tổng hợp; chúng **không chứng minh** không có dữ liệu lệch. Cần đối soát trên PK/transaction ID và trạng thái side effects tương ứng.

## 19. Đo tỷ lệ lỗi và ngân sách downtime

### 19.1. Error ratio trong cutover

Một cách đo:

\[
\mathrm{ErrorRatio} =
\frac{\mathrm{Failed\ eligible\ requests}}
{\mathrm{Total\ eligible\ requests}}
\]

Phải xác định **eligible requests**: không nên tính 401/403 hợp lệ do khách nhập sai token là availability failure; còn 503 maintenance có thể vẫn ảnh hưởng khách và phải được báo cáo theo định nghĩa SLO.

### 19.2. Ưu tiên business SLI

| SLI | Điều nó phát hiện |
|---|---|
| HTTP availability | Có HTTP 2xx/3xx hợp lệ hay trả 5xx? |
| Checkout success | Một đơn hợp lệ có được ghi và xác nhận? |
| Payment reconciliation | Có giao dịch nhận tiền nhưng thiếu đơn? |
| P95/P99 latency | Người dùng có bị chậm vượt giới hạn? |
| DNS answer by resolver | Client đang được chỉ vào old hay new? |
| Old/new traffic share | Có stale clients vẫn vào old edge? |
| ALB backend health | Có backend đủ xử lý không? |
| RDS error/connection pool | Data writer có hoạt động? |
| DTS lag/status | Data sync đã đủ mốc? |
| Queue lag/retries | Side effects có đang tích tụ? |
| OSS 403/404/5xx | Tệp và policy có đồng bộ? |
| TLS/auth failures | Certificate và identity có đúng? |

### 19.3. Cảnh báo theo cửa sổ ngắn và dài

- **Fast burn:** checkout lỗi mạnh trong vài phút sau cutover → xem rollback ngay.
- **Slow burn:** lỗi 1–2% chỉ ở một ISP hoặc một cohort → điều tra stale DNS, token và cookies.
- **No data:** không có metrics từ một region/network → trạng thái UNKNOWN, không tự coi 100% success.
- **Long-tail:** stale clients, webhooks và mobile apps cũ sau hàng giờ/ngày cần giám sát riêng.

## 20. Thử tải, connection draining và capacity trước T0

### 20.1. Không chỉ kiểm HTTP health

Một ALB/ACK mới có thể phục vụ 100 RPS tốt nhưng lỗi ở 2.000 RPS vì:

- RDS connection pool quá lớn/small và max_connections không đủ.
- Node pool hoặc vSwitch thiếu IP/ENI.
- OSS throughput/latency khác file server cũ.
- NAT Gateway/egress throttling.
- TLS handshake và WAF rules gây overhead.
- ACR image pull làm rollout dài.
- Autoscaler cần thời gian tạo ECS nodes.
- Cache cold, Hibernate/connection warm-up.
- Spring Boot thread pool/GC không phù hợp.

### 20.2. Các bài test

- Smoke test vài API/read/write.
- Load test ở **steady-state expected RPS**.
- Burst test gần peak có guardrail.
- Soak test để tìm connection leak/memory leak.
- Failover test một node/AZ nếu phạm vi bài tập có quyền.
- TLS handshake test, HTTP/2/WebSocket theo client thực.
- Connection draining khi loại old servers.
- Queue backlog/replay test sau một đợt tạm ngừng writes.

**Không bắn tải lên production hoặc dịch vụ bên thứ ba khi chưa có phê duyệt.** Test phải có rate limit, dữ liệu giả và kênh rollback.

## 21. Checklist an toàn trước giờ cutover

### 21.1. Infrastructure/network

- [ ] Đúng Alibaba Cloud account, region, VPC, vSwitch và AZ.
- [ ] ECS/ACK có đủ nodes/Pods và capacity sau lỗi.
- [ ] ALB HTTPS listener, domain routing, backend health hoạt động.
- [ ] TLS certificate phù hợp Host, chuỗi CA và SNI đúng.
- [ ] WAF/Security Group/Network ACL không chặn user hoặc health checks.
- [ ] OSS endpoint và bucket policy được kiểm thử.
- [ ] DNS record type/TTL/caching đã xác nhận; old record lưu sẵn.
- [ ] Quota, IP headroom, DNS changes và fallback routing sẵn sàng.

### 21.2. Database/data

- [ ] Full + incremental DTS tasks đang khỏe, không có cảnh báo blocker.
- [ ] Binlogs đủ retention, schema/DDL freeze khi cần.
- [ ] RDS target có index, constraints, engine compatibility.
- [ ] Đã thử consistency/reconciliation theo business critical tables.
- [ ] Backup/PITR source và target đã được phê duyệt.
- [ ] Có quy trình source write freeze và kiểm tra active sessions.
- [ ] Có một writer authority duy nhất sau cutover.
- [ ] Reverse sync hoặc forward-only rollback policy được phê duyệt.
- [ ] Queue/outbox/OSS files/callbacks có kế hoạch consistency.

### 21.3. Vận hành/Business

- [ ] Cutover commander và owner của từng bước hiện diện.
- [ ] Thông báo maintenance và hỗ trợ khách hàng đã gửi khi cần.
- [ ] Synthetic probes từ nhiều network đã hoạt động.
- [ ] Dashboard 5xx/latency/checkout/DB/DTS/ALB đã sẵn.
- [ ] Runbook có STOP/ROLLBACK decision times.
- [ ] Tất cả commands/endpoints được review, không có secrets trong tài liệu.
- [ ] Có scribe ghi timeline UTC và evidence.
- [ ] Go/no-go được business owner chấp thuận.
- [ ] Có hypercare, on-call và lịch post-cutover data reconciliation.

## 22. Runbook: chuẩn bị môi trường mới

### Bước 1 — Inventory và xác nhận dependency

Liệt kê source và target:

~~~text
Source:
  legacy-edge / Java API / MySQL / file store / queue / DNS / IDP

Target:
  ALB + WAF / ACK / RDS / OSS / queue / RAM + KMS / SLS + ARMS

External:
  payment provider, webhook allowlist, email/SMS, OAuth client,
  mobile apps, DNS registrar, corporate proxy
~~~

Đánh dấu đối với mỗi thứ: owner, phục vụ đường request nào, đang dùng domain/credential nào, cách kiểm và rollback.

### Bước 2 — Tách traffic khỏi data migration

Không bật target production writes khi dữ liệu chưa nhất quán. Để target có thể kiểm thử:

- Dùng dữ liệu giả/lab hoặc snapshot trong môi trường cô lập.
- Dùng staging hostname có HTTPS cert và route hợp lệ.
- Chặn production callbacks ngoài ý muốn.
- Chỉ dùng tài khoản test và idempotency keys ở các E2E tests.

### Bước 3 — Chạy DTS prechecks và migration

Lưu task IDs, source/target endpoints, engine versions, selected tables, excluded objects, binlog retention và lag history. Với các objects không được DTS hỗ trợ hoàn toàn, lập danh sách di chuyển riêng và cách test.

### Bước 4 — Chuẩn bị old-edge plan

Quyết định old-edge sau T0 sẽ:

- Forward requests tới target;
- Chạy read-only với thông báo rõ;
- Trả maintenance có điều kiện.

Cần test old-edge behavior với stale client, cookies, TLS và webhooks.

### Bước 5 — Chuẩn bị rollback trước GO

Không được tạo kế hoạch rollback **sau** khi production đã ghi lên target. Kiểm tra restore/CDC reverse constraints và quyền trước T0.

## 23. Runbook: trình tự T0 với các cổng quyết định

~~~mermaid
flowchart TD
    A["Preflight PASS, war-room ready"] --> B{"GO được phê duyệt?"}
    B -- "NO" --> STOP["Hoãn và giữ source hoạt động"]
    B -- "YES" --> C["Freeze writes + drain old jobs"]
    C --> D{"Active writes = 0?"}
    D -- "NO" --> HALT["Dừng, tìm writer còn sót"]
    D -- "YES" --> E["DTS caught up + data checkpoint"]
    E --> F{"Consistency PASS?"}
    F -- "NO" --> HALT
    F -- "YES" --> G["Assign target as sole writer"]
    G --> H["Target end-to-end write tests"]
    H --> I{"Critical tests PASS?"}
    I -- "NO" --> DEC["Roll forward / controlled rollback"]
    I -- "YES" --> J["Switch ALB/DNS route"]
    J --> K["Monitor DNS clients + business SLI"]
    K --> L{"Guardrail breach?"}
    L -- "YES" --> DEC
    L -- "NO" --> HYPER["Hypercare and reconciliation"]
~~~

### 23.1. Quyết định không thể thiếu

**GO-1: trước freeze.** Tất cả preflight PASS và có owner.

**GO-2: trước chuyển data writer.** Không còn writes nguồn, DTS đã catch up, checkpoint nhất quán.

**GO-3: trước đổi DNS.** Target xử lý request thật ở staging-domain/đường thử hợp lệ, source không còn data authority.

**GO-4: trước kết thúc hypercare.** Không có lỗi nghiêm trọng, backlog và business data đã reconcile, stale clients trong giới hạn cho phép.

**Mọi NO/UNKNOWN tại điểm gác quan trọng** đều làm dừng quy trình hoặc kích hoạt đánh giá rủi ro có phê duyệt.

### 23.2. Không tự làm nhiều thay đổi tại cùng thời điểm

Tránh vừa đổi DNS vừa:

- Upgrade major version RDS.
- Đổi schema không tương thích.
- Rotate certificate/KMS keys.
- Bật WAF rule mới chưa thử.
- Thay session strategy.
- Thay payment provider.
- Chỉnh policy OSS xóa dữ liệu.

Mỗi thay đổi tăng số giả thuyết khi có lỗi. Nếu bắt buộc, phải đánh giá dependency và có rollback riêng.

## 24. Mẫu runbook YAML chỉ mang tính tài liệu

~~~yaml
cutover:
  changeId: MIGRATION-CHECKOUT-EXAMPLE
  environment: staging
  businessJourney: create-order
  source:
    edge: legacy-edge.example.net
    database: source-mysql
  target:
    edge: approved-alb-custom-domain
    database: target-rds
    objectStore: oss-invoices
  dns:
    hostname: api.shop.example.com
    recordType: CNAME
    oldTtlSeconds: 3600
    plannedTtlSeconds: 300
    originalRecordBackup: required
  data:
    replicationMode: full-plus-incremental
    writerMode: single-writer
    freezeOldWrites: required
    checkDtsLag: required
    consistencyCheckpoint: required
  guardrails:
    maxWriteUnavailableMinutes: 10
    maxBusinessDowntimeMinutes: 15
    maxHttp5xxPercent: 1
    allowMissingConfirmedOrders: false
  approvals:
    businessOwner: required
    dataOwner: required
    cutoverCommander: required
  monitoring:
    - synthetic-create-order
    - alb-5xx
    - spring-checkout-success
    - dts-lag
    - rds-writer-sessions
    - queue-backlog
  rollback:
    beforeTargetWrites: return-to-source-if-consistent
    afterTargetWrites: require-data-reconciliation-or-verified-reverse-sync
  result: NOT_EXECUTED
~~~

**Không phải schema ROS/DTS có thể chạy trực tiếp.** Đây là mẫu decision record/runbook. Mọi địa chỉ, TTL và thresholds cần thay bằng cấu hình được phê duyệt.

## 25. Đo bằng synthetic probes đơn giản trong lab

Một script read-only có thể chạy trong môi trường quan sát riêng để đo health endpoint theo chu kỳ:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

URL="https://preprod-api.shop.example.com/actuator/health/readiness"

for i in 1 2 3 4 5 6 7 8 9 10; do
  date -u +"%Y-%m-%dT%H:%M:%SZ"
  curl -sS -o /dev/null \
    --connect-timeout 3 --max-time 10 \
    -w "status=%{http_code} total_seconds=%{time_total}\n" \
    "$URL" || true
  sleep 10
done
~~~

**Giới hạn:**

- Script chỉ đo HTTP health; không kết luận checkout business success.
- Timeout hoặc network failure cần ghi exit code/đánh dấu FAIL; ví dụ dùng **|| true** chỉ để vòng probe không dừng, không phải coi failure thành success.
- Nên chạy đồng thời từ nhiều vị trí và lưu kết quả có timestamps vào hệ thống quan sát.
- Không ghi credentials, tokens hoặc request chứa PII vào logs.
- Để đo downtime chính xác, dùng probes có lịch, đủ sample, chuẩn hóa clock và báo sai số đo.

### 25.1. Synthetic transaction

Một E2E test tốt hơn:

1. Tạo order bằng tài khoản test và idempotency key.
2. Nhận order ID và trạng thái thành công đúng.
3. Đọc lại order theo ID.
4. Kiểm DB đã commit và event outbox tồn tại.
5. Kiểm webhook/callback ở sandbox provider.
6. Dọn dữ liệu test bằng quy trình được phép, không dùng DELETE tùy tiện trên DB chung.

**Không chạy write synthetic trên production** nếu chưa có data isolation và quy trình vận hành chính thức.

## 26. Tính toán downtime và rollout budget

### 26.1. Phân rã thời gian

Một cutover dự kiến có thể gồm:

| Hoạt động | Thời gian minh họa |
|---|---:|
| Freeze writes, drain requests | 2 phút |
| Đợi DTS catch up/checkpoint | 3 phút |
| Kiểm tra consistency | 3 phút |
| Đổi target writer / kiểm API | 2 phút |
| Đổi DNS/ALB route | 1 phút |
| Xác nhận E2E và giám sát đầu tiên | 4 phút |
| **Tổng quy trình tuần tự giả định** | **15 phút** |

Nhưng **DNS caching có thể vượt 15 phút đối với một số client**; và một số việc có thể chạy song song. Tổng thời gian maintenance không bằng tổng elapsed downtime của mọi người dùng.

### 26.2. Critical path

~~~mermaid
flowchart TD
    FREEZE["Freeze writes"] --> CATCH["DTS catch-up"]
    FREEZE --> JOBS["Drain workers/webhooks"]
    CATCH --> VERIFY["Data verification"]
    JOBS --> VERIFY
    VERIFY --> WRITER["Target sole writer"]
    WRITER --> ROUTE["DNS/ALB traffic"]
    ROUTE --> HEALTH["E2E user validation"]
~~~

Nhánh chậm nhất quyết định lúc có thể hoàn tất; thêm nhân sự không giúp nếu bước thực thi bị giới hạn IO hoặc dữ liệu chưa catch up.

### 26.3. Error budget

Nếu SLO availability tháng 30 ngày là **99,9%**, ngân sách lỗi quy đổi theo phút là:

\[
30\times24\times60\times(1-0{,}999)=43{,}2\text{ phút}
\]

Đây là phép tính đơn giản trên **time-based availability**, không phải lúc nào SLO request-based cũng có thể quy đổi trực tiếp thành phút. Planned maintenance có được tính vào SLO/SLA hay không do chính sách đã phê duyệt quyết định, không được loại trừ tùy tiện để làm số đẹp.

Cutover dự kiến tiêu thụ một phần error budget; cần cân nhắc khả năng chịu rủi ro trước khi chọn cửa sổ.

## 27. Rủi ro đặc thù của client và giao thức

### 27.1. HTTP Keep-Alive và mobile DNS cache

Ngay cả khi recursive DNS trả target mới, kết nối TCP/TLS đang mở có thể tiếp tục old edge. Mobile SDK/JVM có thể cache DNS hoặc pool kết nối lâu; cần test lifecycle và retry theo client thật.

Không chỉ nhìn DNS record để biết traffic đã chuyển; đo **logs và request count của old/new ingress**.

### 27.2. WebSocket và streaming

WebSocket không tự chuyển sang target khi DNS đổi. Cần:

- Drain hoặc đóng session có kiểm soát.
- Client reconnect và resume semantics.
- Không mất/lặp message quan trọng.
- Giới hạn lifetime của old sessions trong maintenance policy.

### 27.3. Session cookies và auth

Một phiên đăng nhập đang dùng cookie mã hóa bởi secret cũ có thể bị target từ chối. Chuẩn bị:

- Shared session store hoặc token compatibility theo thiết kế.
- Signing keys và rotation an toàn.
- Cookie Domain/Path/SameSite/Secure.
- CSRF/token audience/issuer.
- OAuth redirect URIs và callback destinations.

### 27.4. Payment webhooks và allowlists

Đối tác có thể cache DNS, gọi endpoint cũ hoặc allowlist IP cố định. Khi chuyển:

- Cập nhật provider dashboard nếu cần.
- Kiểm chữ ký webhook trên target.
- Duy trì idempotency.
- Ghi audit eventId và xử lý replay.
- Giữ old callback routing phù hợp trong cửa sổ chuyển.

Không xác nhận payment thành công chỉ vì webhook handler trả 200 trong khi RDS chưa ghi trạng thái.

## 28. Security và compliance trong cutover

Các kiểm soát:

| Vấn đề | Biện pháp |
|---|---|
| Credential migration | Dùng RAM/STS, Secrets Manager/KMS, rotate theo kế hoạch |
| Database access | Migration account quyền tối thiểu, xóa/revoke sau khi xong |
| Data in transit | TLS, VPN/Express Connect/đường mạng phù hợp |
| Data at rest | Encryption, key lifecycle, ability to decrypt backups |
| WAF/ALB | Chuyển rules, kiểm false positives và access logs |
| Audit | ActionTrail, SLS, DTS events, change ticket |
| PII in test | Masking/synthetic data, không copy raw production tùy tiện |
| Old system | Giữ quyền tối thiểu, cô lập writes và kế hoạch decommission |
| DNS control | MFA/RAM least privilege, backup record, approval |
| Source artifacts | Xác nhận image/version/config và SBOM/provenance khi yêu cầu |

Không mở Security Group **0.0.0.0/0** vào RDS hoặc tắt TLS verify chỉ để vượt precheck. Nếu bị lỗi kết nối, cần tìm root cause: VPC, security group, NAT, allowlist, certificate, routing.

### 28.1. Ghi nhận bằng chứng không chứa secret

Lưu:

- Source/target inventory identifiers.
- Version Git SHA, image digest, IaC change ID.
- DTS task IDs, lag history và mốc dừng ghi.
- DNS before/after record values và TTL.
- Checksums/reconciliation summary, không lưu PII raw.
- ALB/SLS/ARMS metrics, alerts và external probe outputs.
- Go/no-go decisions có người phê duyệt.
- Thời gian thực tế và các ngoại lệ.

## 29. Chi phí migration và dual-run

Cutover an toàn có thể yêu cầu **chạy song song hạ tầng cũ và mới**, trả tiền DTS, RDS, ACK/ECS, ALB, NAT/egress, OSS, backup và giám sát.

Một bảng cần ước lượng:

| Nguồn chi phí | Khi phát sinh | Cách kiểm soát |
|---|---|---|
| Target ECS/ACK/RDS | Khởi chạy trước cutover | Chỉ dựng capacity theo plan, giữ dự phòng phù hợp |
| ALB/WAF/DNS/GTM | Đường truy cập, health check, lưu lượng | Xem region/edition/LCU/requests |
| DTS migration/sync | Full, incremental, reverse sync | Dự báo thời gian song song, dừng đúng lúc |
| Data transfer | On-prem/cross-region, VPN, Internet egress | Chọn kết nối và lịch truyền phù hợp |
| OSS | Storage + requests + replication | Đo data/object count, lifecycle về sau |
| SLS/ARMS | Logs/traces/metrics tăng trong hypercare | Sampling/retention hợp lý |
| Reverse rollback path | Resource source tiếp tục chạy | Đặt mốc kết thúc dual-run |
| Test và nhân sự | Rehearsal, on-call, review | Tự động hóa runbook và giảm toil |

**Đừng tiết kiệm bằng cách xóa source/backup ngay sau đổi DNS.** Mốc decommission do business/data/security owner quyết định sau reconciliation và hết rollback window.

## 30. Troubleshooting sau đổi DNS

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Một số ISP vẫn về old edge | Recursive cache/TTL cũ | dig nhiều resolvers, old access logs |
| DNS trả ALB nhưng HTTPS 403 | Gọi trực tiếp ALB DNS, Host/forwarding/WAF sai | Custom domain CNAME, Host/SNI, rules |
| TLS certificate error | SAN/SNI/CA chain không đúng | Certificate binding, openssl/curl diagnostics |
| 502/503 ALB | Backend unhealthy, timeout, network/SG | ALB health checks, backend logs |
| 200 health nhưng checkout lỗi | DB/auth/payment dependency sai | E2E synthetic test, traces |
| Old/New DB lệch | Stale clients ghi source, DTS lag/gaps | Writer sessions, CDC checkpoint, reconcile |
| Payment bị double charge | Retry thiếu idempotency | PSP transaction IDs, idempotency log |
| Login loop | Cookie/domain/auth secret mismatch | Set-Cookie, IdP redirects, secret settings |
| API CORS errors | Allowed origins/headers sai | Browser console, ALB app config |
| 404 invoices | OSS object keys/missing metadata/policy | Object inventory, permissions, checksums |
| Queue backlog tăng | Consumer chưa chuyển hoặc duplicate worker | Worker leader, DLQ, metrics |
| Pod CrashLoopBackOff | Runtime env/secret/RDS connectivity | Kubernetes events/logs |
| Cutover vượt downtime | DNS cache kéo dài, sync lag, validation lâu | Timeline critical path và external probes |
| Rollback DNS không cứu data | Target đã có writes mới | Dừng writes, reverse sync/reconcile |
| DTS lag báo 0 mà thiếu object | Unsupported DDL/tables/file store | Selection rules, independent validation |
| Logs biến mất | Monitoring agent chưa chuyển / network SLS | Telemetry completeness và synthetic |
| Một nhóm mobile app lỗi lâu | Hard-coded IP, DNS cache, cert pinning | Client telemetry, release compatibility |

**Không liên tục đổi DNS qua lại để “thử xem có hết lỗi”**. Mỗi đổi có thể tạo thêm tập cache với TTL khác nhau, khiến trạng thái hệ thống khó kiểm soát hơn.

## 31. Bài thực hành end-to-end trên lab

**Mục đích:** diễn tập chuyển ứng dụng Spring Boot từ legacy-lab sang Alibaba Cloud staging, không động tới domain hoặc dữ liệu production.

### 31.1. Tài nguyên được chuẩn bị

- Hai môi trường **old-lab** và **new-lab**.
- Một domain lab có DNS zone do bạn được cấp quyền quản lý.
- Một ALB target ở Alibaba Cloud, có custom hostname/certificate.
- Spring Boot API có endpoint GET /health và endpoint tạo order test.
- MySQL source và RDS lab target, có dữ liệu test.
- DTS task full + incremental phù hợp quyền lab.
- Metrics/Logs ALB, app, RDS và một external probe.
- Quyền hạn rõ, có người hướng dẫn và rollback plan.

Nếu không có RDS/DTS thật, có thể mô phỏng incremental CDC trong một môi trường test, nhưng báo cáo phải ghi **simulation**, không tuyên bố đã chứng minh thời gian migration thực của DTS.

### 31.2. Bài A — Thiết kế inventory

Lập danh sách ít nhất 12 items:

~~~text
1. Legacy API edge / hostname
2. New ALB + listener + backend group
3. TLS certificates and custom domain
4. DNS authoritative zone and current TTL
5. ACK/ECS app version and image digest
6. Source MySQL
7. Target RDS MySQL
8. DTS task / binlog
9. OSS invoices and object metadata
10. Queue/outbox and scheduled jobs
11. RAM/KMS/Secrets
12. Payment webhook sandbox
13. SLS/ARMS/metrics probes
14. Backup/rollback data path
~~~

Ghi owner, failure mode, test và go/no-go evidence cho từng item.

### 31.3. Bài B — Tính TTL readiness

Giả sử original TTL = 3600 giây, planned TTL = 300 giây và T0 là 01:00 ngày Chủ nhật. Cần giảm TTL đủ trước T0 để resolver đã cache giá trị 3600 có thời gian hết hạn, cộng buffer; ghi lịch cụ thể và phương án giữ old edge hoạt động cho stale clients.

### 31.4. Bài C — Thử DNS lab

- Ghi old A/CNAME, TTL và authoritative DNS trước khi đổi.
- Trên hostname lab, thiết lập CNAME đúng target.
- Query resolver khác nhau mỗi phút.
- Đo thời gian từng resolver nhận record mới.
- So sánh với TTL và thảo luận lý do không giống nhau.
- Sau test, khôi phục record lab và xác minh.

Không thay NS của domain thật chỉ để làm bài DNS cutover.

### 31.5. Bài D — Diễn tập DTS và writer

1. Tạo orders có transaction IDs giả.
2. Chạy DTS full + incremental, theo dõi trạng thái.
3. Dừng writes source bằng feature flag/gateway lab.
4. Xác nhận background jobs và callback handlers không còn ghi.
5. Đợi DTS catch up; xác minh source/target checkpoint.
6. Chuyển target thành writer duy nhất.
7. Kiểm tạo/read order trên target.
8. Đọc lại old edge behavior khi DNS client còn cache.
9. Không thực hiện double-writes để tạo sự cố trên database có dữ liệu thật.

### 31.6. Bài E — Đo downtime

Thiết lập probes 10–30 giây/lần từ hai hoặc ba mạng khác nhau. Ghi:

~~~text
probe-id, timestamp-utc, dns-answer, tls-ok,
http-status, connect-time-ms, total-time-ms,
business-success, edge-old-or-new, order-test-id
~~~

Tính:

- Thời điểm first failure và sustained recovery.
- Actual downtime và độ phân giải/sai số.
- Write unavailable duration.
- HTTP 5xx ratio, P95 latency.
- Số order test hợp lệ mất/trùng.
- Tỷ lệ traffic còn tới old edge theo thời gian.
- Achieved RPO theo business checkpoint.

### 31.7. Bài F — Thử rollback

Mô phỏng target trả 5xx trước khi có new writes và thử trở về source. Sau đó thảo luận kịch bản **sau khi target đã nhận orders mới**: cần reverse sync/đối soát, không chỉ revert DNS. Không thực hiện reverse writes ngoài lab.

### 31.8. Bài G — Tạo biên bản

~~~yaml
drill:
  id: MIG-CUTOVER-LAB-001
  environment: staging
  domain: cutover-lab.shop.example.com
  sourceSystem: old-lab
  targetSystem: alibaba-cloud-lab
  status: SIMULATED
  objectives:
    writeUnavailableMinutes: 10
    e2eDowntimeMinutes: 15
    lostConfirmedOrders: 0
  preflight:
    dnsTtlOldElapsed: true
    targetHealthPass: true
    dtsIncrementalHealthy: true
    backupVerified: true
  checkpoints:
    sourceWritesFrozenUtc: "2026-11-29T01:00:00Z"
    targetWriterEnabledUtc: "2026-11-29T01:08:00Z"
    dnsChangedUtc: "2026-11-29T01:09:30Z"
    sustainedBusinessRecoveryUtc: "2026-11-29T01:15:00Z"
  observed:
    writeUnavailableMinutes: 8
    businessDowntimeMinutes: null
    dnsLongTailClients: UNKNOWN
    dataReconciliation: NEEDS_REVIEW
  decisions:
    productionReady: false
    reason: "Chưa có full E2E downtime và reconciliation."
  owner: migration-lead
~~~

**Không tự tính businessDowntimeMinutes từ mốc freeze tới recovery** nếu chưa xác định first actual failure. Dữ liệu trên chỉ minh họa format report.

### 31.9. Tiêu chí nghiệm thu

- Có serving/recovery dependency graph.
- Có danh mục old/new domain, SSL, data, queue và identity.
- Có maintenance window, RTO/RPO và owner được định nghĩa.
- Hạ TTL đủ trước T0, hiểu stale DNS caching.
- Hiểu ALB CNAME và không dùng direct ALB DNS làm URL nghiệp vụ.
- Cutover data writer không tạo hai nguồn ghi độc lập.
- Có checkpoint DTS/consistency và RDS/OSS validation.
- Đo downtime bằng external probes và business SLI, nêu độ phân giải.
- Có rollback plan xử lý dữ liệu sau new writes.
- Có go/no-go decisions và report kết quả lab.
- Không thao tác phá hủy production.

## 32. Checklist chốt migration sau hypercare

| Điều kiện | Cần xác minh |
|---|---|
| DNS | Đa số client đã dùng target; old-edge long-tail được kiểm soát |
| Network/TLS | Không còn lỗi cert, WAF, ALB routing nghiêm trọng |
| Business | Checkout, payments, login, invoices, webhooks PASS |
| Data | RDS row/PK/invariants, OSS checksums, queue/outbox reconcile |
| Consistency | Không có double writer và payment duplication |
| Availability | SLO/SLI ổn định, downtime được báo cáo trung thực |
| Security | RAM, KMS, credentials, source access và audit đạt |
| Cost | Có lịch tắt hạ tầng dual-run và DTS sau khi an toàn |
| Backup | Target backup/PITR và restore tests đã có |
| Rollback | Quyết định giữ hoặc kết thúc rollback window có owner |
| Operations | Runbook, on-call, dashboard, alert, incident contacts cập nhật |
| Compliance | Data residency, retention, PII handling được phê duyệt |
| Closeout | Business sign-off, thay đổi CMDB/inventory, lessons learned |

**Chỉ decommission source** sau khi kết thúc rollback window, xác nhận không còn nguồn ghi/callback hoặc cache cần xử lý, hoàn thành data reconciliation và có phương án retention cho dữ liệu cũ.

## 33. Câu hỏi tự kiểm tra

1. Cutover khác deployment hoặc DNS change ở điểm nào?
2. Vì sao hai Spring Boot apps chạy đồng thời không nên ghi hai MySQL databases độc lập?
3. RPO và downtime trong cutover đo các yếu tố gì khác nhau?
4. Một maintenance window 2 giờ có nghĩa actual downtime 2 giờ không?
5. Vì sao TTL 60 giây không bảo đảm mọi client đã chuyển trong 60 giây?
6. Khi nào phải hạ TTL so với thời điểm đổi record?
7. Đổi record CNAME khác đổi authoritative NS về thời gian và phạm vi ra sao?
8. Vì sao dùng CNAME tới ALB DNS name thay vì pin EIP của một AZ?
9. Vì sao trực tiếp gọi ALB DNS name có thể trả 403?
10. ALB health check 200 có chứng minh đã đặt đơn thành công không?
11. Những thành phần nào phải freeze writes ngoài HTTP API?
12. Khi nào DTS full migration không đủ và cần incremental migration?
13. Vì sao DTS lag thấp chưa chứng minh không mất dữ liệu?
14. Source writes được dừng nhưng client cũ còn cache DNS; cần làm gì?
15. Sau khi target đã ghi 500 đơn mới, rollback DNS có an toàn không?
16. Reverse DTS cần được chuẩn bị ở giai đoạn nào?
17. Cần kiểm tra những gì với payment webhook và idempotency?
18. Vì sao row count bằng nhau chưa đủ xác minh consistency?
19. Lệnh dig hỏi authoritative khác lệnh hỏi recursive resolver thế nào?
20. Một lần synthetic 200 có chứng minh RTO đạt không?
21. SLI theo nhóm ISP/mobile giúp phát hiện lỗi long-tail ra sao?
22. Khi không có metrics từ một region, đó có phải 100% healthy không?
23. Nếu HPA cần 15 phút scale sau cutover, điều đó ảnh hưởng downtime thế nào?
24. Vì sao không nên cùng lúc đổi schema, DNS, WAF và TLS certificate?
25. Những điều kiện nào phải PASS trước khi ngừng hạ tầng cũ?

## 34. Kết luận

**Cutover an toàn là một quy trình chuyển dịch vụ và dữ liệu có kiểm chứng**, trong đó DNS chỉ là một thành phần. Trên Alibaba Cloud, cần kết hợp:

- **DNS/ALB:** TTL được chuẩn bị sớm, CNAME tới ALB mới, TLS/Host/WAF đúng, old-edge còn phục vụ stale clients theo một writer duy nhất.
- **DTS/RDS:** full + incremental migration với binlogs, freeze writes, checkpoint nhất quán, chuẩn bị reverse migration hoặc roll-forward policy rõ ràng.
- **ACK/ECS/OSS/Queue:** workload/capacity/secret/object/events hoạt động và được quan sát.
- **SRE/Business:** runbook T-minus/T-zero/T-plus, go/no-go có owner, downtime từ external/user probes, SLO/RPO và báo cáo minh bạch.
- **Security/FinOps:** quyền tối thiểu, backup, audit, retention và kế hoạch kết thúc dual-run.

Một migration chỉ thực sự hoàn tất khi **hành trình người dùng hoạt động ổn định, dữ liệu không mất/không trùng và đội vận hành có thể khôi phục khi xảy ra sự cố**; không phải ngay khoảnh khắc authoritative DNS hiển thị địa chỉ mới.

## Tài liệu tham khảo

1. [Alibaba Cloud DNS — FAQ about DNS resolution effective time](https://www.alibabacloud.com/help/en/dns/pubz-parse-effective-time-faq): TTL, cached records và propagation.
2. [Alibaba Cloud DNS — Configure TTL](https://www.alibabacloud.com/help/en/dns/pubz-how-to-modify-ttl-time): TTL theo edition.
3. [Alibaba Cloud DNS — FAQ about modifying DNS servers](https://www.alibabacloud.com/help/en/dns/pubz-dns-server-related-faq): propagation khi đổi NS.
4. [Alibaba Cloud ALB — Configure CNAME for ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb): custom domain/CNAME, tránh direct ALB hostname.
5. [Alibaba Cloud ALB — Health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): backend checks và fail-open.
6. [Alibaba Cloud ALB — Create/manage instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): zone, vSwitch, listeners.
7. [Alibaba Cloud DNS — Global Traffic Manager 3.0](https://www.alibabacloud.com/help/en/dns/gtm3-product-introduction): DNS traffic management, health checks và failover.
8. [Alibaba Cloud DTS — Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1): freeze writes, DTS lag và reverse migration.
9. [Alibaba Cloud DTS — Migrate self-managed MySQL to RDS](https://www.alibabacloud.com/help/en/dts/user-guide/migrate-data-from-a-self-managed-mysql-database-to-an-apsaradb-rds-for-mysql-instance): schema/full/incremental workflow.
10. [Alibaba Cloud DTS — MySQL migration precautions](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database): binlog, DDL, consistency và limitations.
11. [Alibaba Cloud DTS — FAQs](https://www.alibabacloud.com/help/en/dts/faq): incremental migration và common issues.
12. [Alibaba Cloud ACK documentation](https://www.alibabacloud.com/help/en/ack/): clusters, deployments, autoscaling.
13. [Alibaba Cloud RDS documentation](https://www.alibabacloud.com/help/en/rds/): MySQL backup, connectivity và migration.
14. [Alibaba Cloud OSS documentation](https://www.alibabacloud.com/help/en/oss/): object management, transfer và access control.
15. [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): user-centric service reliability.
16. [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): limiting overload, latency và failover impact.
