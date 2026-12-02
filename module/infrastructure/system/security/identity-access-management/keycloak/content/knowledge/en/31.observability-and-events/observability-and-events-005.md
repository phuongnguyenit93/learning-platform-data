# Metrics về tải, độ trễ, lỗi và phụ thuộc

## Mục tiêu và phạm vi

Một dashboard chỉ có CPU và số pod chưa trả lời được người dùng có đăng nhập đúng và đủ nhanh không. Keycloak có thể còn chạy nhưng request chờ database lâu, một IdP ngoài trả lỗi hoặc refresh token tăng đột biến. Ngược lại, login lỗi tăng chưa chắc là server hỏng: có thể người dùng nhập sai hoặc một client gửi yêu cầu không hợp lệ.

Muốn quan sát nền tảng danh tính, cần nối bốn nhóm tín hiệu: **tải đang đến**, **thời gian xử lý**, **kết quả/lỗi** và **tình trạng phụ thuộc**. Metrics giúp thấy mức độ và xu hướng; logs, events, traces và phép thử từ bên ngoài giúp giải thích nguyên nhân.

Sau bài này, bạn có thể:

- Chọn phép đo tải, độ trễ và lỗi đúng phạm vi.
- Đọc counter, gauge và histogram mà không nhầm tổng tích lũy với tốc độ.
- Viết các truy vấn PromQL minh họa cho HTTP và user-event metrics.
- Phân biệt độ trễ tại Keycloak với thời gian hoàn tất một luồng đăng nhập.
- Đối chiếu database, cache, proxy, LDAP và IdP ngoài trước khi chỉnh tài nguyên.
- Thiết kế dashboard/cảnh báo có xử lý thiếu dữ liệu và giới hạn cardinality.

Nội dung thuộc chương **Quan sát và sự kiện**, áp dụng cho Keycloak làm nền tảng danh tính tập trung với OIDC/SAML, người dùng, role/group, MFA, federation và nhiều tenant. Nội dung tập trung vào tín hiệu dịch vụ và hạ tầng chung, độc lập ngôn ngữ/framework ứng dụng.

## 1. Bắt đầu bằng câu hỏi vận hành

### 1.1. Bốn nhóm tín hiệu

| Nhóm | Câu hỏi | Ví dụ cần quan sát |
|---|---|---|
| Tải | Hệ thống đang nhận và giữ bao nhiêu việc? | Request/giây, request đang xử lý, login/refresh theo thời gian |
| Độ trễ | Việc đó mất bao lâu, nhóm chậm nhất ra sao? | Mean, percentile, tỷ lệ dưới ngưỡng, thời gian luồng thử |
| Lỗi | Điều gì không hoàn tất như kỳ vọng? | HTTP status, lỗi giao thức/xác thực, timeout, lỗi dependency |
| Phụ thuộc và bão hòa | Tài nguyên hoặc hệ thống nào đang giới hạn xử lý? | DB pool chờ, query chậm, cache miss, kết nối IdP/LDAP, CPU/I/O |

Một tín hiệu đơn lẻ hiếm khi đủ. Request/giây tăng có thể là tăng trưởng bình thường, retry do lỗi hoặc traffic ngoài ý định. Độ trễ tăng có thể bắt nguồn từ database hoặc IdP dù CPU Keycloak chưa cao.

### 1.2. Định nghĩa phạm vi trước khi đặt ngưỡng

Với mỗi chỉ số, ghi:

```text
Đang đo hoạt động hoặc request nào?
Đo tại Keycloak, proxy, client hay phụ thuộc?
Đơn vị là gì?
Bao gồm realm/client/node nào?
Cửa sổ thời gian và chu kỳ thu thập?
Loại request nào được tính hoặc loại trừ?
Nếu không có traffic hoặc thiếu dữ liệu thì hiển thị thế nào?
```

Đừng gọi một đường “latency” nếu không biết đó là thời gian HTTP server xử lý hay toàn bộ lần đăng nhập gồm redirect, nhập thông tin và MFA.

## 2. Bật và thu thập metrics đúng cách

### 2.1. Endpoint và cấu hình

Keycloak cung cấp `/metrics` theo định dạng Prometheus/OpenMetrics. `metrics-enabled` là lựa chọn build cần áp dụng đúng giai đoạn của bộ triển khai; xem [Gaining insights with metrics](https://www.keycloak.org/observability/configuration-metrics).

Với management interface trong tài liệu được đối chiếu, cổng mặc định là `9000`; scheme, path và cổng có thể được cấu hình hoặc kế thừa. Xác minh endpoint thực tế của môi trường thay vì mặc định luôn là HTTP tại cổng ứng dụng. Xem [Configuring the Management Interface](https://www.keycloak.org/server/management-interface).

Ví dụ các giá trị cấu hình có chủ ý, không phải lệnh triển khai dùng chung:

```properties
metrics-enabled=true
http-metrics-histograms-enabled=true
http-metrics-slos=100,250,500,1000
```

Các bucket ví dụ trên dùng đơn vị milliseconds theo option cấu hình. Metric duration ở ví dụ PromQL phía dưới dùng seconds, nên phải chuyển đơn vị khi chọn `le`.

Đây là giá trị để diễn giải cơ chế, không phải ngưỡng khuyến nghị cho mọi dịch vụ. Chọn bucket từ mục tiêu và phân bố độ trễ thực tế, đồng thời áp dụng đúng build/runtime options của release đang dùng.

### 2.2. Thu thập mọi instance cần quan sát

Counter thường thuộc từng instance. Nếu chỉ scrape một địa chỉ qua load balancer có thể luân phiên node, bạn không có chuỗi ổn định của từng node hoặc toàn cluster.

Collector cần nhận diện các target và giữ nhãn môi trường/cluster/instance phù hợp. Sau đó mới tổng hợp ở truy vấn. Nếu có nhiều bản sao hệ thống thu thập cùng dữ liệu, kho trung tâm còn cần cơ chế tránh tính đôi.

Một cluster có ba node mà dashboard chỉ thấy hai có thể trông ít tải hơn đúng lúc node còn lại đang gặp sự cố.

### 2.3. Bảo vệ đường quản trị

Metrics có thể lộ tên realm/client, topology và mẫu hoạt động. Chỉ cho collector/người được phép truy cập qua đường mạng và cơ chế bảo vệ thích hợp.

Không mở management endpoint ra Internet chỉ để công cụ giám sát dễ kết nối. Bật metrics cũng không tự cung cấp một cơ chế phân quyền theo tenant cho người đọc toàn bộ endpoint.

## 3. Hiểu loại metric và cửa sổ thời gian

### 3.1. Counter, gauge và histogram

| Loại | Ý nghĩa | Cách đọc phù hợp |
|---|---|---|
| Counter | Tổng tích lũy của sự kiện/quan sát | Tính tốc độ hoặc mức tăng trong cửa sổ; xét reset |
| Gauge | Giá trị tại thời điểm đo | Xem mức hiện tại, xu hướng, max/avg theo mục tiêu |
| Histogram | Phân bố quan sát theo bucket | Tính percentile hoặc tỷ lệ dưới ngưỡng từ phân bố |

Counter giảm sau restart không có nghĩa traffic âm. Gauge đang bằng không cũng có thể chỉ là không có việc tại thời điểm scrape, không mô tả mọi đỉnh ngắn giữa hai lần thu thập.

Với counter trong Prometheus, dùng `rate()` trước rồi mới tổng hợp để xử lý reset theo từng chuỗi. Xem [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate).

### 3.2. Cửa sổ ngắn và dài trả lời khác nhau

Cửa sổ ngắn giúp nhận biết biến động nhanh nhưng nhiễu hơn khi ít traffic. Cửa sổ dài ổn định hơn nhưng có thể làm mờ một sự cố ngắn.

Chu kỳ scrape và cửa sổ tính phải đủ mẫu cho phép tính. Không mặc định `5m` trong ví dụ là lựa chọn tối ưu; cần xét lưu lượng, độ trễ phát hiện mong muốn và khả năng collector.

Tổng số request từ lúc process chạy không nên đặt cạnh tốc độ request/giây như hai đường có cùng đơn vị.

### 3.3. Thiếu dữ liệu khác với giá trị không

Không có series có thể do chưa bật metric, chưa xuất hiện nhãn, target không được scrape hoặc pipeline hỏng. Nó không tự nghĩa là không có lỗi hay không có tải.

Dashboard và cảnh báo phải phân biệt ít nhất:

- Có dữ liệu và không có hoạt động trong phạm vi.
- Có dữ liệu và hoạt động đang bình thường/bất thường.
- Không đủ dữ liệu để kết luận.

Không thêm giá trị không vào mọi truy vấn trống chỉ để panel luôn xanh.

## 4. Tải HTTP và tải danh tính

### 4.1. Request/giây từ HTTP counter

Tài liệu [HTTP metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-http) mô tả `http_server_requests_seconds_count`, `http_server_requests_seconds_sum` và các nhãn như method, outcome, status, uri. Có thể dùng count để tính tốc độ request.

Trong các ví dụ sau, `job="keycloak"` là nhãn do hệ thống thu thập gán trong giả định minh họa. Cần thêm bộ lọc môi trường/cluster của bạn và xác minh tên metric/nhãn từ endpoint thật trước khi dùng.

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

Kết quả là request/giây theo route và method trong phạm vi đã chọn. Nhãn `uri` có thể là route đã chuẩn hóa, không phải URL đầy đủ hoặc tên realm cụ thể. Không tự lọc theo một nhãn realm/client mà metric HTTP không cung cấp.

Tách các nhóm request quan trọng: đường xác thực, token/refresh, quản trị và các nhóm khác phù hợp. Nếu gộp tài nguyên tĩnh hoặc request phụ, một thay đổi giao diện có thể làm RPS tăng mà không có thêm lần đăng nhập.

### 4.2. Request đang xử lý

Metric `http_server_active_requests` biểu diễn request đang hoạt động theo nguồn cung cấp. Xem nó theo từng instance và toàn cluster.

Hai tình huống có ý nghĩa khác nhau:

| RPS | Active requests | Khả năng cần điều tra |
|---|---|---|
| Tăng | Tăng tương ứng, latency ổn | Tải tăng nhưng còn đáp ứng được |
| Gần ổn định | Tăng liên tục, latency tăng | Công việc chậm lại hoặc đang tích tụ |
| Giảm | Vẫn cao | Request bị giữ lâu, dependency hoặc hàng chờ có vấn đề |
| Giảm | Giảm | Có thể ít traffic, lỗi trước Keycloak hoặc mất thu thập |

Đây là dấu hiệu để chọn hướng điều tra, không phải chẩn đoán chắc chắn.

### 4.3. Login, refresh và các hoạt động danh tính

HTTP RPS không bằng login/giây. Một phiên có nhiều request và có thể refresh nhiều lần mà không có lần đăng nhập tương tác mới.

User-event metrics cung cấp counter theo instance và cần bật riêng qua cấu hình tương ứng. Restart làm counter instance bắt đầu lại; muốn nhìn toàn cluster phải thu mọi instance và tổng hợp đúng. Xem [Monitoring user activities with event metrics](https://www.keycloak.org/observability/event-metrics).

Ví dụ tốc độ các loại hoạt động:

```promql
sum by (realm, event, error) (
  rate(keycloak_user_events_total{job="keycloak"}[5m])
)
```

Đừng dùng metric tổng hợp này thay audit từng sự kiện. Nó giúp thấy tần suất, không cung cấp đầy đủ lịch sử actor/target hay dữ liệu một lần xử lý cụ thể.

## 5. Độ trễ: mean, đuôi phân bố và ngưỡng

### 5.1. Mean chỉ là một góc nhìn

Độ trễ trung bình theo route, tính bằng seconds:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_sum{job="keycloak"}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

Cách này tính trung bình có trọng số theo số request. Không lấy trung bình các mean của node mà bỏ qua node xử lý bao nhiêu request.

Nếu không có request trong cửa sổ, phép chia không có ý nghĩa như một kết quả latency bình thường. Hiển thị trạng thái không có quan sát thay vì diễn giải thành phản hồi tức thời.

Ví dụ 990 request mất 50 ms và 10 request mất 5 giây có mean khoảng 99,5 ms. Mean dưới 100 ms vẫn che một nhóm người dùng chờ rất lâu.

### 5.2. Percentile cần phân bố và phép tổng hợp đúng

Để dùng classic histogram, phải có các bucket duration được xuất và scrape. Có thể bật histogram HTTP và chọn bucket phù hợp theo tài liệu release.

Ví dụ p95 theo route:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="keycloak"}[5m])
  )
)
```

Truy vấn giữ `le` khi cộng bucket, sau đó tính percentile. Không lấy trung bình p95 của các node để gọi là p95 toàn cluster. Phép ước lượng phụ thuộc bucket và số quan sát; xem [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

Đối với classic histogram, chỉ gộp các phân bố có cấu trúc bucket tương thích. Khi rollout thay bucket hoặc thay cách instrumentation, phải kiểm tra lại phép tổng hợp trước/sau.

### 5.3. Tỷ lệ dưới một ngưỡng có thể trực tiếp hơn

Nếu mục tiêu quan sát là request dưới 250 ms, cần bucket đúng ranh giới 0,25 giây trong series seconds. Ví dụ tỷ lệ request không quá ngưỡng này:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_bucket{job="keycloak", le="0.25"}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

Truy vấn giả định bucket `le="0.25"` thật sự tồn tại và các target có cấu hình phù hợp. Nếu bucket không có, không thể tự tạo lại phân bố quá khứ bằng cách đổi câu query.

Đây là tỷ lệ latency của các request được chọn, chưa phải tỷ lệ thành công chung. Một lỗi trả rất nhanh có thể làm latency đẹp hơn trong khi người dùng thất bại. Mục tiêu kết hợp thành công và nhanh cần định nghĩa tập request hợp lệ rồi áp dụng bộ lọc kết quả nhất quán.

### 5.4. Độ trễ HTTP không bằng toàn luồng đăng nhập

Luồng đăng nhập có thể gồm browser, proxy, Keycloak, IdP ngoài, LDAP, MFA và ứng dụng. Server metrics chỉ đo phần được instrumentation của nó.

Một người dùng mất 30 giây nhập mã MFA không phải 30 giây Keycloak xử lý HTTP. Ngược lại, sự cố DNS hoặc proxy có thể làm người dùng chờ mà request chưa có mặt trong metric Keycloak.

Cần thêm phép thử từ bên ngoài cho luồng đại diện và kết hợp traces/events/logs khi điều tra. Không cộng p95 của các thành phần để tạo “p95 toàn luồng”; percentile không có tính cộng theo cách đó.

## 6. Lỗi HTTP, lỗi giao thức và lỗi xác thực

### 6.1. HTTP status cần đọc trong ngữ cảnh

Phân bố tốc độ theo status:

```promql
sum by (uri, status) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

Theo dõi nhóm 5xx có thể giúp phát hiện lỗi server, nhưng nó không bao phủ mọi lần người dùng thất bại. Một luồng có thể trả trang HTML, redirect hoặc phản hồi giao thức khác mà ý nghĩa nghiệp vụ là từ chối xác thực.

Cũng không gọi mọi 4xx là downtime. Request sai, quyền thiếu hoặc token không hợp lệ có thể bị từ chối đúng. Cần phân biệt từ chối mong đợi với lỗi của luồng hợp lệ.

### 6.2. User-event metrics dùng nhãn kết quả riêng

Trong metric `keycloak_user_events_total`, các ví dụ chính thức dùng `event="login"` cho cả login thành công/lỗi; nhãn `error` rỗng khi không lỗi và có mã khi lỗi. Không mặc định nhãn event phải là `LOGIN_ERROR` giống tên trong audit event. Xem [Self-provided metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-keycloak).

Ví dụ xem tốc độ login có lỗi theo realm/mã lỗi:

```promql
sum by (realm, error) (
  rate(keycloak_user_events_total{job="keycloak", event="login", error!=""}[5m])
)
```

Đặt nó cạnh tổng login quan sát được, lưu lượng client và thay đổi cấu hình. Một số lỗi credential là hành vi bình thường; tăng đột ngột theo phạm vi cụ thể mới là dấu hiệu cần phân tích.

Nếu chưa có series cho một mã lỗi, query có thể không trả dữ liệu. Chỉ diễn giải thành không có lỗi sau khi biết metric/tập nhãn đang được thu thập đúng và nguồn khỏe.

### 6.3. Tỷ lệ lỗi phải có mẫu số đã định nghĩa

Cần xác định rõ:

```text
Tỷ lệ HTTP 5xx = request 5xx / request HTTP thuộc phạm vi
Tỷ lệ login lỗi = event login có error / mọi event login thuộc phạm vi
Tỷ lệ luồng thử thất bại = lần thử không đạt / tổng lần thử hợp lệ
```

Ba tỷ lệ này không thay thế nhau. Cửa sổ không có request/lần thử không tự là 100% thành công. Mất một loại series cũng không được tự biến thành mẫu số nhỏ hơn để kết quả tốt hơn.

Với alert, thường cần xét cả tỷ lệ, số lượng/tốc độ và thời gian kéo dài phù hợp. Một lỗi trong một request khác với 10.000 lỗi trong 10.000 request, dù cùng tỷ lệ 100%.

## 7. Phụ thuộc: tìm nơi công việc bị chậm hoặc tắc

### 7.1. Bản đồ đường xử lý

```mermaid
flowchart LR
    U[Client hoặc browser] --> P[Proxy và load balancer]
    P --> K[Keycloak]
    K --> D[Database]
    K --> C[Cache và các node]
    K --> L[LDAP hoặc nguồn người dùng]
    K --> I[IdP ngoài]
    K --> M[SMTP hoặc dịch vụ liên quan]
```

Không phải mọi request đi qua tất cả các nhánh. Một token refresh và một broker login có dependency profile khác nhau; đó là lý do cần tách nhóm luồng trước khi kết luận.

### 7.2. Database connection pool

Keycloak công bố các metric pool như sau; xem [Database Metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-database):

| Metric | Ý nghĩa |
|---|---|
| `agroal_active_count` | Kết nối đang được sử dụng trong transaction |
| `agroal_available_count` | Kết nối nhàn rỗi trong pool |
| `agroal_awaiting_count` | Công việc/luồng đang chờ lấy kết nối |

Quan sát theo instance/datasource phù hợp. Pool chờ nhiều là dấu hiệu bão hòa hoặc thời gian giữ kết nối tăng, chưa chỉ rõ nguyên nhân.

Đối chiếu thêm ở database: query latency, lock/wait, CPU, I/O, số kết nối, failover và giới hạn dịch vụ. Nếu database đã quá tải, tăng pool hoặc tăng số node Keycloak có thể tăng thêm cạnh tranh.

Tài liệu Keycloak cũng cảnh báo tăng pool không phải luôn là lựa chọn tốt nhất. Cần biết tại sao kết nối bị giữ lâu trước khi chỉnh số lượng.

### 7.3. Cache và liên lạc cluster

Cache có thể làm thay đổi tải xuống database. Khi thấy miss hoặc eviction tăng, cần xét loại cache, phạm vi metric, khởi động lại và workload.

Không diễn giải hit ratio cao là toàn hệ thống khỏe: một cache khác hoặc đường không đi qua cache vẫn có thể chậm. Hit ratio thấp sau restart cũng khác với thấp kéo dài khi cache đã hoạt động ổn định.

Với topology nhiều node/site, quan sát kết nối, độ trễ và trạng thái thành viên từ đúng nguồn được triển khai. Đừng bịa một tên metric cache chung cho mọi release/provider; lấy tên và ngữ nghĩa từ endpoint/tài liệu tương ứng.

### 7.4. LDAP, IdP ngoài và SMTP

Không mặc định Keycloak luôn có sẵn một metric latency riêng cho mọi phụ thuộc ngoài. Khi thiếu, kết hợp metric phía dịch vụ đích, proxy outbound, traces/logs hoặc phép thử được thiết kế phù hợp.

| Phụ thuộc | Tín hiệu hữu ích | Điều cần tránh kết luận vội |
|---|---|---|
| LDAP | Kết nối/bind/search latency, lỗi, tải nguồn, network | Login lỗi tăng không tự chứng minh password sai |
| IdP ngoài | Độ trễ/phản hồi endpoint, lỗi broker, TLS/DNS và trạng thái nhà cung cấp | Keycloak HTTP ổn không bảo đảm toàn broker flow ổn |
| SMTP | Kết nối/gửi lỗi, queue và kết quả dịch vụ mail | Request gửi được không đồng nghĩa email đã tới inbox |
| DNS/TLS | Lỗi phân giải/bắt tay, hạn chứng thư và đường tin cậy | CPU thấp không loại trừ lỗi kết nối |

Phép thử dependency phải dùng tài khoản/dữ liệu phù hợp và giới hạn tác động. Không tạo hàng loạt email hoặc khóa tài khoản thật chỉ để đo lỗi.

### 7.5. Tài nguyên nền

Kết hợp CPU, memory, container/host limits, throttling, restart, network và storage từ nguồn hạ tầng. Các tín hiệu này giải thích năng lực và sự ổn định của process, nhưng vẫn cần đặt cạnh ảnh hưởng dịch vụ.

CPU trung bình thấp có thể che một node nóng hoặc một nhóm request chờ I/O. Tổng hợp toàn cluster cần có đường drill-down từng node để phát hiện mất cân bằng phân phối.

## 8. Nhãn và cardinality là một phần của thiết kế

### 8.1. Mỗi tổ hợp nhãn là một chuỗi

Nếu có nhiều realm, client, event, error, instance và bucket, số chuỗi có thể tăng nhanh. Histogram còn nhân số chuỗi theo các bucket được xuất.

Chọn nhãn từ câu hỏi thật sự cần trả lời. Tài liệu event metrics cho biết các chiều client/IdP có thể tăng tải thu thập; không mặc định bật mọi chiều cho một triển khai lớn.

Không dùng user ID, session ID, token, email, IP hoặc URL có tham số tự do làm nhãn metric. Chúng tạo cardinality cao và còn làm dữ liệu nhạy cảm lan sang kho quan sát.

### 8.2. Giữ chi tiết ở nguồn phù hợp

Metrics dùng để phát hiện và định vị phạm vi; audit events/logs/traces được bảo vệ dùng để điều tra chi tiết. Không cần một chuỗi riêng cho từng người dùng để biết login errors đang tăng ở realm nào.

Nếu muốn drill-down tới client, xác minh nhãn đó thực sự được bật và chi phí phù hợp. Không tạo bộ lọc dashboard theo nhãn không tồn tại rồi coi panel trống là không có hoạt động.

### 8.3. Theo dõi thay đổi instrumentation

Sau nâng cấp, tên metric, nhãn, bucket hoặc tập event có thể khác. Kiểm tra dashboard/recording rules/alerts với output thật của đích trước khi dựa vào so sánh lịch sử.

Một đồ thị giảm về không ngay sau deploy có thể do query cũ không còn khớp. Đặt annotation/revision và theo dõi chất lượng thu thập để phân biệt cải thiện dịch vụ với mất tín hiệu.

## 9. Dashboard và cảnh báo có thể hành động

### 9.1. Bố cục theo câu hỏi

Một dashboard khởi đầu có thể gồm:

| Vùng | Tín hiệu |
|---|---|
| Phạm vi và chất lượng dữ liệu | Môi trường/cluster, target đang được thu, độ mới mẫu |
| Ảnh hưởng dịch vụ | Luồng thử đại diện, error ratio và latency của request hợp lệ |
| Tải | HTTP RPS, active requests, login/refresh rate |
| Phân bố độ trễ | Mean, p95/p99 phù hợp, tỷ lệ dưới ngưỡng theo route |
| Phụ thuộc | DB pool/DB engine, cache, LDAP/IdP và network liên quan |
| Tài nguyên và thay đổi | CPU/memory/limits/restart, deploy/configuration markers |

Luôn có liên kết từ tín hiệu ảnh hưởng xuống nhóm route, node, realm hoặc client mà dữ liệu thật sự cho phép.

### 9.2. Phân biệt cảnh báo ảnh hưởng và cảnh báo nguyên nhân

Cảnh báo “luồng đăng nhập hợp lệ thất bại” mô tả ảnh hưởng. Cảnh báo “DB pool có công việc chờ kéo dài” mô tả một dấu hiệu nguyên nhân/năng lực. Ghép cả hai giúp ưu tiên và điều tra.

Không dùng một ngưỡng CPU chung làm đại diện duy nhất cho khả dụng. Đồng thời, không chờ CPU lên cao khi thời gian chờ dependency đã khiến dịch vụ lỗi.

Cảnh báo cần người nhận, khoảng thời gian, điều kiện mất dữ liệu và runbook có thể thực hiện. Ngưỡng trong ví dụ phải được thay bằng mục tiêu/baseline của tổ chức; không có một p95 chung đúng cho mọi đường login, token và quản trị.

### 9.3. Tránh phản ứng làm nặng phụ thuộc

Khi latency tăng, việc tăng replica hoặc pool theo phản xạ có thể tăng tải database/IdP và khiến lỗi lan rộng. Trước khi đổi cấu hình, kiểm tra saturation và giới hạn của hệ thống đích.

Giảm timeout không tự làm dependency nhanh hơn; tăng timeout cũng có thể giữ nhiều request hơn. Điều chỉnh cần gắn với thiết kế retry, giới hạn đồng thời và bằng chứng tải.

## 10. Ví dụ đọc chuỗi tín hiệu

### 10.1. RPS gần ổn định, latency và DB wait tăng

Giả sử RPS không thay đổi nhiều, active requests tăng, p95 token endpoint tăng và `agroal_awaiting_count` tăng trên nhiều node. CPU Keycloak chưa cao.

Hướng phân tích:

1. Kiểm tra đủ target và cùng cửa sổ thời gian.
2. Đối chiếu query latency/lock/I/O phía database và thay đổi gần đó.
3. Kiểm tra cache/workload để biết số lần truy cập DB trên mỗi request có đổi không.
4. Dùng log/trace phù hợp xác nhận đường chờ, tránh chỉ nhìn tương quan.
5. Chọn cách xử lý theo nguyên nhân; chưa có căn cứ tăng pool/replica.

Nếu database có lock kéo dài, tăng thêm kết nối có thể chỉ tạo thêm công việc chờ.

### 10.2. HTTP ổn nhưng người dùng broker login chậm

HTTP mean tổng thể và 5xx ổn, nhưng luồng thử qua một IdP chậm hơn rõ rệt. Có thể các request nhanh khác chiếm phần lớn traffic và che nhóm bị ảnh hưởng.

Tách flow/client/phụ thuộc theo khả năng quan sát. Kiểm tra redirect/network, endpoint IdP và event broker. Không kết luận toàn bộ trải nghiệm tốt chỉ vì một mean gộp vẫn đẹp.

### 10.3. Login errors tăng sau đổi cấu hình

Nếu user-event metrics tăng mã lỗi trong một realm ngay sau deploy, trong khi DB và hạ tầng ổn, đối chiếu admin events/revision cấu hình và nhóm client liên quan.

Có thể là cấu hình tích hợp sai hoặc kiểm tra giao thức mới từ chối request không hợp lệ. Cần sửa luồng đúng nguyên tắc; không tắt bảo vệ hoặc cấp quyền rộng chỉ để đường lỗi về không.

## 11. Bài thực hành

Trong môi trường thử có workload được phép, tạo một dashboard nhỏ và ghi lại giả định của từng panel.

**Các việc cần làm:**

1. Xác minh release, endpoint, các target và metric/nhãn thật sự tồn tại.
2. Thu HTTP count/sum và active requests; bật histogram với bucket phù hợp bài thử.
3. Tính RPS, mean và percentile từ các truy vấn đã giới hạn đúng môi trường.
4. Bật user-event metrics nếu release/phạm vi hỗ trợ; quan sát login thành công và lỗi từ tài khoản thử.
5. Quan sát DB pool cùng metric phía database được cấp quyền.
6. Tạo một thay đổi tải nhỏ và một tình huống dependency chậm được kiểm soát.
7. Phân biệt tăng tải với tăng thời gian giữ công việc.
8. Thử mất scrape để xác nhận dashboard không hiển thị nhầm thành dịch vụ khỏe.

**Kết quả cần ghi:** đơn vị, phạm vi, cửa sổ, nhãn, nguồn dữ liệu, kết quả đo và những điều chưa thể kết luận. Không đưa token, credential hoặc dữ liệu cá nhân không cần thiết vào báo cáo.

Một bộ metrics hữu ích phải nối được tải với thời gian xử lý và kết quả, rồi dẫn tới phụ thuộc hoặc tài nguyên cần điều tra. Giá trị của dashboard nằm ở quyết định vận hành mà nó hỗ trợ: phát hiện đúng ảnh hưởng, thu hẹp phạm vi có bằng chứng và kiểm chứng rằng thay đổi đã cải thiện dịch vụ danh tính.