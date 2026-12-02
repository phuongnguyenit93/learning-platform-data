# Giới hạn thread, kết nối và bộ nhớ theo tải

## Mục tiêu và phạm vi

Khi độ trễ tăng, cách sửa thường được nghĩ đến là tăng thread, tăng pool database và tăng bộ nhớ. Nếu nút thắt nằm ở CPU, database hoặc IdP chậm, những thay đổi đó có thể chỉ cho phép nhiều request cùng chờ hơn và làm sự cố nặng thêm.

Bài học thuộc chương **HA và hiệu năng**, giúp bạn:

- Mô tả tải theo loại thao tác, tốc độ tới, đồng thời và độ trễ.
- Cân bằng HTTP worker, hàng đợi và các connection pool.
- Tính ngân sách kết nối trên toàn cụm, bao gồm autoscaling và rolling update.
- Chọn giới hạn bộ nhớ từ dữ liệu đo và headroom cho burst/failover.
- Phân biệt tăng capacity với bảo vệ quá tải.
- Xác minh thay đổi bằng throughput, latency, lỗi và khả năng phục hồi.

Nội dung dùng Keycloak như nền tảng danh tính tập trung cho portal, API và tác vụ máy. Các tham số thuộc Keycloak và mô hình tài nguyên chung được trình bày độc lập ngôn ngữ/framework; bài không đi vào tuning runtime riêng của một ngôn ngữ. Mọi con số minh họa cần được đo lại trên release, topology và tải thật.

## 1. Tải cần được mô tả bằng nhiều chiều

### 1.1. Không sizing chỉ từ số tài khoản

Một triệu tài khoản ít hoạt động có thể tạo tải khác một nghìn client refresh liên tục. Cần phân loại:

| Loại thao tác | Yếu tố tài nguyên đáng quan tâm |
|---|---|
| Login bằng password | Xác minh credential, CPU và dữ liệu phiên |
| SSO bằng phiên hiện có | Đọc trạng thái và tạo phản hồi theo flow |
| Refresh token | Tần suất cao, dữ liệu phiên, database và cập nhật token |
| Client credentials | Chi phí client authentication, token và kết nối |
| Login qua LDAP/IdP | Pool và độ trễ phụ thuộc ngoài |
| Quản trị/đồng bộ | Truy vấn, ghi, số đối tượng và transaction |
| Cold start/cold cache | Tải nguồn dữ liệu, kết nối mới và khởi tạo |
| Gửi email/hành động phụ trợ | Phụ thuộc dịch vụ ngoài và timeout |

Không lấy kết quả của client credentials để suy năng lực password login. Không tắt hoặc giảm chính sách bảo vệ credential để có benchmark đẹp hơn mà vẫn gọi đó là cấu hình production.

### 1.2. Các chỉ số đầu vào

Ghi ít nhất:

```text
Tốc độ tới theo từng loại thao tác
Tỷ lệ hỗn hợp và kích thước dữ liệu
Số client/realm/người dùng đồng thời hoạt động
Burst và thời gian kéo dài
Mục tiêu p95/p99 và tỷ lệ lỗi
Độ trễ database/LDAP/IdP
Kịch bản mất node/zone hoặc cold start
```

Tách tốc độ request được gửi với throughput thực sự thành công. Một công cụ tải nhận nhiều timeout không chứng minh hệ thống đã phục vụ thành công từng request đó.

### 1.3. Đồng thời tăng khi thời gian xử lý tăng

Trong một trạng thái ổn định đơn giản, có thể dùng quan hệ khái niệm:

```text
Số request đang tồn tại trung bình ≈ tốc độ tới × thời gian tồn tại trung bình
```

Ví dụ 100 request/giây, mỗi request tồn tại 0,1 giây tương ứng khoảng 10 request đồng thời. Nếu phụ thuộc chậm làm thời gian tăng tới 0,5 giây, con số tương ứng thành khoảng 50 dù tốc độ tới không đổi.

Đây là mô hình để hiểu, không phải công thức chọn thread chính xác. Không phải request nào cũng giữ cùng loại tài nguyên trong toàn bộ thời gian tồn tại.

## 2. Những giới hạn cần nhìn cùng nhau

```mermaid
flowchart LR
    C[Client] --> L[Load balancer / admission]
    L --> Q[Hàng đợi hữu hạn]
    Q --> W[HTTP workers]
    W --> P[Pool database]
    P --> D[Database]
    W --> H[Pool HTTP outbound]
    H --> I[IdP / dịch vụ ngoài]
```

Bộ nhớ, CPU, socket và giới hạn hệ điều hành bao quanh toàn bộ sơ đồ.

| Giới hạn | Nó điều khiển | Nó không tự điều khiển |
|---|---|---|
| HTTP worker max | Mức worker xử lý được phép theo cơ chế server | Năng lực CPU/DB hoặc quota công bằng cho từng tenant |
| Queue max | Request được phép chờ tại lớp tương ứng | Số lần thử password theo tài khoản |
| DB pool max | Số kết nối database của nguồn/pool | Tổng giới hạn mọi node hoặc mọi client DB |
| HTTP outbound pool | Kết nối tới dịch vụ ngoài | Sức xử lý thật của IdP/LDAP/SMTP |
| Memory limit | Giới hạn tài nguyên của workload theo nền tảng | Tự chọn cache, queue và concurrency tối ưu |
| CPU allocation/limit | Nguồn xử lý và ràng buộc theo nền tảng | Loại bỏ thời gian chờ mạng hoặc khóa database |

Một thay đổi ở lớp này thường dồn tải sang lớp khác. Cần đo chuỗi, không tối ưu một số đơn lẻ.

## 3. HTTP worker: giới hạn mức làm việc đồng thời

### 3.1. Dùng tùy chọn của Keycloak

Keycloak cung cấp `http-pool-max-threads` để giới hạn pool xử lý HTTP tương ứng. Giá trị mặc định và cách tính theo CPU cần đối chiếu release/môi trường. Xem [Concepts for configuring thread pools](https://www.keycloak.org/high-availability/multi-cluster/concepts-threads) và [All configuration](https://www.keycloak.org/server/all-config).

Không coi số thread bằng số CPU là quy tắc bắt buộc, cũng không coi tăng lên hàng nghìn là cách tận dụng tối đa CPU. Hỗn hợp request có thể gồm xử lý CPU và chờ I/O với tỷ lệ khác nhau.

### 3.2. Khi nào tăng có thể hữu ích?

Tăng worker có thể đáng thử nếu còn CPU, còn năng lực phụ thuộc và đang thấy worker giới hạn throughput trong tải đại diện. Phải kiểm tra sau tăng:

- Throughput thành công có tăng không?
- p95/p99 và số timeout có xấu đi không?
- Số request chờ DB/outbound có tăng không?
- CPU throttling, memory và số connection có tiến sát giới hạn không?

Nếu throughput không tăng nhưng latency và số request đang chạy tăng, bạn có thể chỉ chuyển chỗ chờ.

### 3.3. Khi nào giảm có thể tốt hơn?

Nếu database đã tới giới hạn, nhiều worker cùng tranh pool có thể làm tăng bộ nhớ và contention. Giảm mức đồng thời có thể giữ hệ thống ổn định, từ chối/chờ ở vị trí kiểm soát được và giúp phục hồi nhanh hơn.

Không chọn giảm chỉ vì thấy thread nhiều. Cần xác định chúng đang làm việc, chờ resource hay bị phụ thuộc chậm. Số lượng thread riêng lẻ không mô tả hiệu quả.

## 4. Queue: chọn chờ có giới hạn thay vì kéo dài vô hạn

### 4.1. Đặt giới hạn rõ

`http-max-queued-requests` giới hạn số request phải chờ tại Keycloak; vượt ngưỡng có thể nhận 503 sớm theo cơ chế load shedding. Hướng dẫn thread pool mô tả mục tiêu tránh cạn tài nguyên và timeout muộn; xem [Keycloak thread pool concepts](https://www.keycloak.org/high-availability/multi-cluster/concepts-threads).

Ví dụ biến môi trường:

```ini
# Chỉ là giá trị thử nghiệm, không phải khuyến nghị chung.
KC_HTTP_MAX_QUEUED_REQUESTS=64
```

Đây không phải giới hạn request/giây và không chia quota theo IP/tài khoản. Rate limiting và brute-force protection là các lớp riêng.

### 4.2. Hàng đợi chỉ hấp thụ burst hữu hạn

Ví dụ giả định:

```text
Tốc độ tới:      300 thao tác/giây
Tốc độ xử lý:    240 thao tác/giây
Phần dư:         60 thao tác/giây
```

Nếu trạng thái này kéo dài 10 giây và không có chặn ở lớp khác, backlog có thể tăng gần 600 thao tác theo mô hình đơn giản. Queue 64 chỉ có thể hấp thụ hơn một giây phần dư khi bắt đầu trống, không giải quyết được thiếu capacity kéo dài.

Ngược lại, queue quá nhỏ có thể từ chối một burst rất ngắn mà hệ thống đủ khả năng xử lý sau đó. Chọn từ mục tiêu độ trễ, dạng burst và dữ liệu đo.

### 4.3. Từ chối sớm phải đi cùng client hợp tác

Khi nhận 503 hoặc 429 theo lớp giới hạn, client cần backoff/jitter và giới hạn lần thử phù hợp. Không giả định mọi response đều có `Retry-After`.

Nếu mọi client retry ngay, load shedding có thể bị biến thành vòng lặp lưu lượng. Không retry vô hạn lỗi credential, `invalid_grant` hoặc thao tác có kết quả không xác định như thể đó luôn là một request chưa từng được xử lý.

## 5. Database pool: ngân sách toàn cụm

### 5.1. Các tùy chọn cần kiểm soát

Những tùy chọn thường dùng gồm `db-pool-initial-size`, `db-pool-min-size`, `db-pool-max-size` và vòng đời kết nối theo release. Xem [Concepts for database connection pools](https://www.keycloak.org/high-availability/multi-cluster/concepts-database-connections).

Pool có kích thước cố định có thể giúp dự đoán tài nguyên và tránh một số chi phí tạo/đóng kết nối theo tải, nếu phù hợp hướng dẫn và môi trường. Nó không có nghĩa mọi hệ thống phải dùng cùng một số kết nối.

Không tăng pool chỉ vì xuất hiện waiter. Waiter có thể là triệu chứng DB chậm, lock, cache miss hoặc quá nhiều worker, không chỉ pool nhỏ.

### 5.2. Công thức ngân sách

```text
Ngân sách kết nối
>= tổng pool max trên số node có thể tồn tại đồng thời
 + job/công cụ/kết nối khác
 + phần dự phòng quản trị và phục hồi
```

Ví dụ:

- Tối đa 6 node Keycloak.
- Rolling update có thể thêm 1 node tạm.
- Pool max 25 mỗi node.
- Các công cụ/tác vụ khác cần 20.

```text
(6 + 1) × 25 + 20 = 195 kết nối
```

Nếu database chỉ dành được 160 kết nối cho toàn bộ phạm vi đó, kế hoạch không khớp dù cấu hình ở 3 node ban đầu vẫn chạy tốt.

Số trên là cận kế hoạch, không khẳng định mọi pool luôn dùng tới max. Cần tính thêm reconnect đồng loạt và giới hạn riêng của dịch vụ managed/proxy nếu có.

### 5.3. Không bắt buộc thread và pool bằng nhau

Một HTTP request có thể chỉ giữ DB connection trong một phần thời gian, hoặc không dùng DB ở cùng cách với request khác. Vì vậy không có tỷ lệ 1:1 phổ quát.

Tuy nhiên, nếu rất nhiều worker thường xuyên chờ một pool nhỏ, bạn đang có một điểm xếp hàng cần xem xét. Chọn cặp giới hạn sao cho throughput, latency và tải DB đạt mục tiêu trong hỗn hợp thật.

### 5.4. Chỉ số và cách đọc

Các metric database pool được tài liệu Keycloak mô tả gồm:

| Metric | Gợi ý quan sát |
|---|---|
| `agroal_active_count` | Kết nối đang dùng trong transaction |
| `agroal_available_count` | Kết nối rảnh |
| `agroal_awaiting_count` | Thread đang chờ lấy kết nối |

Xem [Database Metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-database). Metric cần được bật/thu thập theo release và công cụ thực tế.

Đọc waiter cùng transaction latency, CPU/IOPS/lock DB và cache hit ratio. Chỉ tăng pool khi bằng chứng cho thấy database còn khả năng và việc tăng thực sự cải thiện mục tiêu.

## 6. Pool outbound và phụ thuộc chậm

### 6.1. Không chỉ có kết nối database

Keycloak có thể gọi IdP, lấy metadata/JWKS, gửi backchannel request và truy cập các dịch vụ khác. HTTP outbound có pool tổng, giới hạn theo route/host và timeout riêng. Hướng dẫn [Configuring outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp) mô tả các tùy chọn như `connection-pool-size`, `max-pooled-per-route` và timeout lấy kết nối.

LDAP, SMTP hoặc provider khác có cơ chế riêng; không mặc định thay pool HTTP sẽ đổi mọi kết nối ra ngoài.

### 6.2. Giới hạn theo đích bảo vệ cả hai phía

Nếu một IdP chậm, số request đang chờ nó tăng. Pool tổng rất lớn có thể cho phép phần phụ thuộc đó chiếm nhiều socket và tài nguyên hơn. Giới hạn theo route giúp kiểm soát một nguồn, nhưng vẫn phải thử xem có làm hàng đợi chuyển sang lớp khác không.

Mục tiêu không phải mở nhiều kết nối nhất. Mục tiêu là đủ đồng thời để đạt throughput hợp lệ mà không vượt năng lực dịch vụ đích hoặc kéo sập phần còn lại.

### 6.3. Timeout và vòng đời kết nối

Phân biệt:

- Thời gian chờ lấy kết nối từ pool.
- Thời gian thiết lập DNS/TCP/TLS/kết nối.
- Thời gian chờ dữ liệu hoặc thao tác theo giao thức.
- Vòng đời/idle của kết nối được giữ lại.
- Ngân sách tổng của request và retry.

Một timeout ngắn ở proxy không tự dừng mọi công việc đã bắt đầu ở server. Một vòng đời kết nối không phù hợp có thể tạo đỉnh TLS/reconnect hoặc giữ socket cũ sau failover.

Không tắt xác minh TLS để giảm chi phí kết nối. Nếu handshake là yếu tố đáng kể, đánh giá khả năng tái sử dụng kết nối và hành vi client phù hợp, trong khi giữ nguyên yêu cầu bảo mật.

## 7. Bộ nhớ: tính cả trạng thái, request và headroom

### 7.1. Những phần cần đưa vào checklist

```text
Chi phí nền của tiến trình và thư viện
Cache người dùng/realm/session theo chế độ
Trạng thái authentication flow và action đang tồn tại
Request đang xử lý và request đang chờ
Connection/socket/buffer/TLS
Thread và công việc nền
Đỉnh khi startup, rebalance, import hoặc failover
Phần dự phòng cho biến động
```

Đây là các nhóm để kiểm kê, không phải những metric độc lập luôn cộng trực tiếp được. Các công cụ có cách tính RSS, working set, cache và bộ nhớ container khác nhau; tránh cộng những số chồng lấn.

Không chỉ nhìn một vùng bộ nhớ mà bỏ tổng sử dụng thực của workload. Memory limit cần bao phủ toàn bộ thành phần thuộc phạm vi bị giới hạn, kể cả overhead theo nền tảng.

### 7.2. Cache lớn là đánh đổi

Tăng cache có thể giảm truy cập database khi dữ liệu dùng lại nhiều. Nhưng nó cần bộ nhớ và vẫn phải nạp sau restart. Nếu dữ liệu ít tái sử dụng hoặc cấu hình không đúng loại cache, tăng không mang lợi ích tương ứng.

Cần đo:

- Kích thước/entry và số entry theo loại dữ liệu.
- Hit ratio, eviction và ảnh hưởng DB.
- Đỉnh memory với nhiều client/user hoạt động khác nhau.
- Startup/cold cache và thời gian làm nóng.

Hướng dẫn [Concepts for sizing CPU and memory resources](https://www.keycloak.org/high-availability/single-cluster/concepts-memory-and-cpu-sizing) cung cấp điểm xuất phát có giả định kiểm thử cụ thể. Dùng nó để lập giả thuyết, rồi chạy tải của hệ thống mình.

### 7.3. Queue và dữ liệu đầu vào cũng tiêu thụ memory

Một số lượng request bằng nhau có thể tốn memory khác nhau khi payload, số thuộc tính hoặc kích thước token khác nhau. Giới hạn payload và dữ liệu hồ sơ theo nhu cầu, tránh lưu đối tượng lớn vào thuộc tính người dùng chỉ vì dễ làm.

Queue hữu hạn giúp giới hạn một nguồn tăng memory, nhưng không tự giới hạn mọi cache hoặc flow đang tồn tại. Ngược lại, memory limit thấp có thể khiến tiến trình bị kết thúc trước khi cơ chế queue đạt mục tiêu bảo vệ.

### 7.4. Request/limit của nền tảng

Trong Kubernetes, resource requests phục vụ bố trí/cấp chia tài nguyên, còn limits có cơ chế cưỡng chế riêng cho CPU và memory. CPU có thể bị throttling; vượt memory có thể dẫn đến xử lý hết bộ nhớ/kết thúc workload. Xem [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Không chọn request thấp chỉ để scheduler xếp được nhiều pod, rồi giả định các pod luôn có đủ CPU khi cả hệ thống cao tải. Cũng không lấy memory usage lúc rảnh làm limit sát nút.

Với VM hoặc máy chủ truyền thống, cần kiểm tra tài nguyên thực, giới hạn service/cgroup nếu có và sự cạnh tranh từ tiến trình khác tương ứng.

## 8. CPU, hệ điều hành và giới hạn kết nối thực

### 8.1. CPU là một phần của năng lực phục vụ

Login bằng password, tạo TLS connection, ký token và xử lý giao thức có chi phí khác nhau. Chọn CPU từ hỗn hợp đo được, không dùng một hệ số request/CPU cho mọi loại traffic.

CPU còn trung bình thấp không loại trừ throttle ngắn, một nút thắt đơn lẻ hoặc thời gian chờ phụ thuộc. Đọc đồng thời latency, throughput, phân phối tải và trạng thái chờ.

### 8.2. Socket và file descriptor

Tổng kết nối thực không chỉ là DB pool. Còn inbound keep-alive, outbound HTTP, LDAP, SMTP, cluster, metrics và công cụ quản trị.

Kiểm tra giới hạn file descriptor/socket, bảng kết nối/NAT và nguồn port phù hợp hệ điều hành/hạ tầng. Một lỗi mở socket có thể trông giống timeout dịch vụ dù DB pool chưa đầy.

Không tăng mọi OS limit lên một giá trị rất lớn mà bỏ qua mục tiêu bảo vệ tài nguyên. Cần đủ headroom, có quan sát và giữ các giới hạn ứng dụng hợp lý.

### 8.3. Scale-out không miễn phí

Thêm node làm tăng memory/CPU tổng và có thể tăng kết nối database, cache traffic và chi phí làm nóng. Nếu DB là nút thắt, scale-out Keycloak có thể làm vấn đề nặng hơn.

Autoscaling cần có giới hạn gắn với ngân sách phụ thuộc. Những node mới phải khởi động, nhận secret/cấu hình và làm nóng trước khi đóng góp đủ capacity. Không dùng autoscaling làm thay thế cho headroom khi failover cần phản ứng ngay.

## 9. Một bộ cấu hình thử nghiệm cân bằng

Ví dụ phần cấu hình để bắt đầu một thí nghiệm có kiểm soát:

```ini
# Dữ liệu minh họa; phải đo trước khi áp dụng production.
KC_HTTP_POOL_MAX_THREADS=32
KC_HTTP_MAX_QUEUED_REQUESTS=64

KC_DB_POOL_INITIAL_SIZE=16
KC_DB_POOL_MIN_SIZE=16
KC_DB_POOL_MAX_SIZE=16
```

Bộ số này không nói rằng 32 thread là tối ưu hoặc pool 16 đủ cho mọi tải. Nó thể hiện việc chốt các giới hạn cùng nhau và có thể tính ngân sách.

Memory/CPU được cấp ở nền tảng riêng, dựa trên release/topology và số liệu đo. Cần ghi artifact, nguồn cấu hình có hiệu lực và số replica; một tham số CLI cũ có thể ghi đè environment đang review.

Khi thử thay worker từ 32 lên 48, giữ các yếu tố khác đủ ổn định để nhận biết tác động. Nếu DB waiter tăng và throughput không tăng, không tiếp tục tăng chỉ vì còn có thể đặt giá trị cao hơn.

## 10. Quy trình tuning theo giả thuyết

### Bước 1: Chốt mục tiêu và đường cơ sở

Đặt throughput thành công, latency p95/p99, tỷ lệ lỗi và thời gian phục hồi. Ghi phiên bản, topology, chính sách credential, dữ liệu, warm/cold state và tài nguyên.

### Bước 2: Thu thập tín hiệu đồng thời

| Nhóm | Tín hiệu cần nhìn |
|---|---|
| HTTP | Throughput, latency, 503/429/timeout, số request đang xử lý/chờ theo khả năng metric |
| CPU | Sử dụng và throttling/áp lực theo nền tảng |
| Memory | Tổng sử dụng, đỉnh, OOM/restart và xu hướng theo thời gian |
| Database | Active/available/waiter, transaction/commit latency, lock, CPU/IOPS |
| Outbound | Kết nối đang dùng/chờ, timeout theo đích và độ trễ phụ thuộc |
| Cache/state | Hit/eviction, số entry và tải khi cold start |
| Nền tảng | Socket/file descriptor, network, lịch restart và phân phối tải |

Theo dõi riêng từng node và tổng cụm. Một node bị pin tải có thể quá tải dù trung bình toàn cụm còn thấp.

### Bước 3: Xác định nút thắt

Ví dụ giả thuyết:

- CPU bị giới hạn và password login chiếm tải: thử cấp tài nguyên phù hợp, giữ chính sách xác thực.
- DB waiter cao và DB cũng bão hòa: kiểm tra SQL/cache/concurrency, không tăng pool mù quáng.
- Worker giới hạn trong khi phụ thuộc còn dư: thử tăng có kiểm soát.
- Memory tăng theo queue khi IdP chậm: giới hạn chờ/concurrency/timeout và xử lý phụ thuộc.
- Cold start gây đỉnh DB: xem headroom, rollout và cache, không chỉ steady state.

### Bước 4: Thay đổi một nhóm có lý do

Chỉ thay những tham số phục vụ giả thuyết, lưu revision và tiêu chí rollback. Một số thay đổi cần đồng thời để giữ ngân sách, nhưng phải giải thích quan hệ đó.

### Bước 5: Thử các pha tải

Bao gồm ramp, steady state, burst, soak đủ lâu theo rủi ro, cold cache và mất một node theo thiết kế. Tải có đầu vào mở giúp phát hiện queue khi tốc độ tới không tự giảm theo response; tải vòng kín cần được diễn giải đúng để tránh thấy throughput giảm rồi tưởng hệ thống vẫn ổn.

Không để load generator, network hoặc dữ liệu thử trở thành nút thắt mà không biết. Ghi cả request dự kiến, gửi được, thành công và bị từ chối.

### Bước 6: So sánh và quyết định

Một thay đổi được chấp nhận khi cải thiện mục tiêu trong phạm vi đã định, không chỉ giảm một metric. Throughput tăng nhưng p99 xấu, OOM sau burst hoặc không chịu được mất node có thể không đạt.

Giữ bằng chứng tái lập và lịch đánh giá lại khi release, chính sách credential, số client hoặc topology thay đổi.

## 11. Dự phòng HA và khả năng phục hồi

### 11.1. Tính theo số node còn lại

Ba node phục vụ tốt ở trạng thái bình thường không chứng minh hai node chịu được cùng tải sau một node lỗi. Cần kiểm tra CPU, memory, DB budget và queue trong điều kiện còn lại.

Cũng tính rolling update, node surge, rebalance và cold cache. Trạng thái chuyển tiếp có thể dùng nhiều kết nối hơn bình thường dù capacity phục vụ chưa tăng tương ứng.

### 11.2. Đừng làm health check gây hiệu ứng dây chuyền

Một số readiness check có thể chịu ảnh hưởng database hoặc tài nguyên đang bận. Nếu nhiều node cùng bị đánh không ready khi phụ thuộc chậm, lưu lượng còn lại có thể dồn thêm vào ít node.

Thiết kế probe, thresholds và load shedding theo kiến trúc. Không restart đồng loạt mọi node chỉ vì một datastore dùng chung chậm; tìm lỗi ở đúng lớp và giữ quy trình phục hồi có kiểm soát.

### 11.3. Kiểm tra recovery sau burst

Đo thời gian queue giảm, kết nối ổn định và latency về mục tiêu sau khi tải đã hạ. Một hệ thống có thể xử lý đỉnh ngắn nhưng mất nhiều phút phục hồi vì retry hoặc request cũ còn chạy.

Giới hạn tài nguyên tốt phải giúp quá tải có ranh giới và có đường quay lại trạng thái khỏe, không chỉ trì hoãn thời điểm thất bại.

## 12. Bài tập tình huống

Một cụm có 3 node, mỗi node pool DB max 50. Database dành được 220 kết nối cho phạm vi này. HPA có thể tăng tới 5 node và rolling update thêm 1 node. Để sửa latency, nhóm tăng HTTP worker lên rất cao và queue lên hàng nghìn request.

Sau thay đổi:

- DB active gần tối đa và waiter tăng.
- CPU DB bão hòa trong khi CPU một số node Keycloak không cao.
- Memory tăng mạnh lúc LDAP chậm.
- 503 giảm nhưng timeout client tăng.

**Yêu cầu:** giải thích các dấu hiệu và đề xuất kế hoạch sửa.

**Hướng phân tích:**

1. Ngân sách DB tệ nhất là `6 × 50 = 300` trước công cụ/dự phòng, vượt 220. Cần điều chỉnh giới hạn node/pool hoặc ngân sách DB theo nhu cầu đo được.
2. Thêm worker làm nhiều công việc cùng chờ DB, không tạo thêm khả năng xử lý DB. Cần xem concurrency, truy vấn/cache và latency datastore.
3. LDAP chậm giữ request và tài nguyên lâu; queue lớn làm memory tăng. Cần kiểm soát pool/timeout/concurrency của đúng phụ thuộc.
4. 503 giảm nhưng timeout tăng cho thấy lỗi sớm có thể đã chuyển thành lỗi muộn, không phải dịch vụ tốt hơn.
5. Khôi phục một bộ giới hạn có ngân sách rõ, thử lại từng giả thuyết và đo cả burst/recovery/failover.
6. Giữ nguyên TLS, MFA và chính sách credential; không lấy giảm bảo vệ làm phương pháp tuning.

Mẫu hồ sơ capacity:

```text
Release, topology và artifact:
Hỗn hợp tải, burst và mục tiêu SLO:
CPU/memory theo node và giới hạn nền tảng:
HTTP worker max và queue max:
DB pool và ngân sách toàn cụm/max replicas/surge:
Outbound pool/timeout theo phụ thuộc:
Cache/state và đỉnh cold start:
OS/socket/file descriptor:
Kết quả steady/burst/soak/failover/recovery:
Nút thắt đã xác định và thay đổi đã chấp nhận:
Chủ sở hữu, rollback và điều kiện đánh giá lại:
```

Giới hạn phù hợp không phải những con số lớn nhất có thể đặt. Chúng là bộ ngân sách phối hợp giúp Keycloak phục vụ tải hợp lệ trong mục tiêu, từ chối quá tải ở nơi kiểm soát được và phục hồi mà vẫn giữ đầy đủ các kiểm tra an ninh.