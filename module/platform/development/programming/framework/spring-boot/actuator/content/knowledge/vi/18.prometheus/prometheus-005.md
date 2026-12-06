# Cấu hình mục tiêu scrape, đường dẫn, cổng và thông tin xác thực

Một endpoint Prometheus hoạt động trên máy phát triển chưa đủ để hệ thống giám sát thu thập được dữ liệu. Prometheus phải biết chính xác **gọi máy nào, cổng nào, đường dẫn nào, bằng giao thức nào và với danh tính nào**. Chỉ một thành phần sai cũng có thể làm toàn bộ target không được scrape.

Trong chương **Prometheus** của Spring Boot Actuator, bài học này tập trung vào cấu hình phía Prometheus và cách đối chiếu với endpoint quản trị của ứng dụng. Các ví dụ về thuộc tính Spring Boot tham chiếu dòng 3.5; cần dùng tài liệu đúng phiên bản khi áp dụng cho dự án khác.

## 1. Mô hình một lần scrape

Với một cấu hình tĩnh thông thường, URL được hình thành từ:

```text
scheme://host:port/metrics_path
```

Ví dụ:

```text
https://orders-1.internal.example:8443/actuator/prometheus
```

Những phần cần xác định:

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Scheme | `https` | Endpoint có TLS hay không? |
| Host | `orders-1.internal.example` | Tên này phân giải được từ Prometheus không? |
| Port | `8443` | Đây có đúng cổng quản trị đang lắng nghe không? |
| Path | `/actuator/prometheus` | Có context path, đổi base path hoặc proxy rewrite không? |
| Authentication | Basic, Bearer, mTLS | Server chấp nhận danh tính nào? |
| Authorization | Quyền đọc metrics | Danh tính đó có được đọc endpoint không? |

```mermaid
flowchart LR
    P[Prometheus] --> D[Phân giải tên và kết nối cổng]
    D --> T[Thương lượng TLS nếu dùng HTTPS]
    T --> A[Gửi danh tính và kiểm tra quyền]
    A --> E[GET đúng endpoint Actuator]
    E --> M[Đọc và phân tích metrics]
    M --> S[Lưu mẫu chuỗi thời gian]
```

Các lớp diễn ra theo thứ tự. Không điều tra quyền HTTP trước khi giải quyết lỗi không kết nối được TCP; không kết luận thành công chỉ vì server trả mã 200 nếu body là trang đăng nhập HTML.

## 2. Điều kiện ở phía Spring Boot Actuator

Ứng dụng cần:

1. Spring Boot Actuator.
2. `micrometer-registry-prometheus` tương thích với phiên bản Boot.
3. Registry không bị tắt bởi cấu hình.
4. Endpoint prometheus được cho phép và expose qua HTTP.
5. Web server, mạng và cơ chế bảo mật cho phép Prometheus truy cập.

Cấu hình thực hành cơ bản:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Nếu không có context path hoặc thay đổi đường dẫn khác, endpoint là:

```text
http://host:8080/actuator/prometheus
```

`prometheus` trong exposure là ID endpoint. Nó không phải tên meter hoặc tên job. Bật exposure cũng không bỏ qua Spring Security, firewall hay reverse proxy. Trong những phiên bản có thuộc tính access của Actuator, endpoint còn phải được chính sách access cho phép. Xem [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Các đoạn cấu hình Spring Boot trong bài là những lựa chọn cần hợp nhất vào một cây YAML đúng cấu trúc; không chép nhiều khóa management trùng nhau vào cùng cấp của một tệp.

## 3. Cấu hình scrape tối thiểu, đủ rõ ràng

Giả sử Prometheus và ứng dụng cùng chạy trực tiếp trên một máy:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: spring-boot-orders
    scheme: http
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - localhost:8080
        labels:
          deployment_environment: local
```

Ý nghĩa:

- `job_name` đặt tên nhóm target.
- `targets` chứa địa chỉ host:port.
- `metrics_path` chỉ chứa phần đường dẫn.
- `scheme` quyết định HTTP hay HTTPS.
- `labels` thêm nhãn target để phân biệt môi trường hoặc nhóm triển khai.
- `scrape_interval` là chu kỳ lấy dữ liệu.
- `scrape_timeout` giới hạn thời gian một lần scrape và không được lớn hơn interval.

Không đặt toàn bộ URL vào targets:

```yaml
# Sai: targets không phải trường chứa URL đầy đủ
targets:
  - https://orders-1.internal.example:8443/actuator/prometheus
```

Đổi thành:

```yaml
scheme: https
metrics_path: /actuator/prometheus
static_configs:
  - targets:
      - orders-1.internal.example:8443
```

Cấu trúc chính thức nằm trong [Prometheus configuration: scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config). Mỗi job_name phải duy nhất trong danh sách scrape_configs.

### Chọn interval và timeout

Interval 15 giây, timeout 10 giây chỉ là điểm bắt đầu cho ví dụ. Lựa chọn thực tế phụ thuộc số target, chi phí tạo metrics, độ phân giải cần có và tài nguyên lưu trữ.

Endpoint mất nhiều giây để trả dữ liệu cần được điều tra. Tăng timeout có thể giúp đối phó một tình huống cụ thể nhưng không giải thích được nguồn gây chậm. Không dùng scrape làm nơi chạy các truy vấn nghiệp vụ nặng.

Khoảng đánh giá rule, khoảng scrape và range selector trong PromQL là ba cấu hình khác nhau. Đổi scrape_interval không tự đổi cửa sổ của mọi dashboard.

## 4. Đặt mục tiêu scrape theo vị trí Prometheus

Host được hiểu từ môi trường chạy Prometheus, không phải từ máy của người viết cấu hình.

| Prometheus ở đâu? | Ứng dụng ở đâu? | Địa chỉ phù hợp |
|---|---|---|
| Chạy trực tiếp trên máy A | Cùng máy A | `localhost:8080` |
| Container | Container cùng network, tên service là orders | `orders:8080` |
| Máy B | Máy A | DNS/IP của A mà B truy cập được |
| Pod trong cluster | Pod ứng dụng | Địa chỉ được cơ chế discovery cung cấp |

Nếu Prometheus chạy trong container, `localhost` là chính container Prometheus. Một lệnh gọi thành công từ máy host không chứng minh container gọi được cùng địa chỉ.

Khi ứng dụng chạy trên host còn Prometheus trong container, chọn cách truy cập host theo nền tảng Docker và chính sách mạng thực tế. Không giả định một hostname hỗ trợ riêng của Docker Desktop luôn tồn tại trên mọi Linux server.

### Scrape từng instance thay vì một địa chỉ cân bằng tải

Hai replica nên có hai target riêng:

```yaml
scrape_configs:
  - job_name: spring-boot-orders
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-1.internal.example:8080
          - orders-2.internal.example:8080
```

Nếu scrape một load balancer luân phiên trỏ tới các replica, cùng một chuỗi có thể lần lượt mang bộ đếm của hai tiến trình khác nhau. Điều đó làm hỏng ý nghĩa của việc theo dõi reset và tính tốc độ.

Prometheus dùng job để nhóm các instance cùng mục đích; nhãn instance mặc định dựa trên host:port được scrape. Xem [Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

Trong môi trường pod thường xuyên thay đổi, dùng cơ chế service discovery thích hợp. Cấu hình tĩnh hữu ích cho hệ thống nhỏ và thực hành, nhưng không thay thế discovery trong mọi mô hình triển khai.

### Nhãn target và nhãn do ứng dụng xuất

Không thêm username, token hoặc mật khẩu làm label. Nhãn xuất hiện trong dữ liệu truy vấn và có thể đi tới hệ thống lưu trữ khác.

Cũng tránh vô tình dùng cùng tên nhãn cho hai nguồn có ý nghĩa khác nhau. Ví dụ ứng dụng đã xuất application, trong khi target cũng gắn application bằng một giá trị khác. Prometheus có quy tắc xử lý xung đột qua honor_labels; thiết kế nguồn sở hữu nhãn rõ ràng dễ kiểm soát hơn bật cờ để chữa triệu chứng.

## 5. Ghép đúng đường dẫn của Actuator

### 5.1. Chung cổng, không có context path

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,prometheus
```

Kết quả:

```text
http://host:8080/actuator/prometheus
```

### 5.2. Chung cổng với servlet context path

Ứng dụng Spring MVC:

```yaml
server:
  port: 8080
  servlet:
    context-path: /orders

management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,prometheus
```

Đường dẫn là:

```text
http://host:8080/orders/actuator/prometheus
```

Phía Prometheus:

```yaml
metrics_path: /orders/actuator/prometheus
```

Không chỉ dùng /actuator/prometheus rồi cho rằng exposure bị lỗi. Với WebFlux, đối chiếu spring.webflux.base-path thay vì thuộc tính context path của servlet.

### 5.3. Management server riêng

```yaml
server:
  port: 8080
  servlet:
    context-path: /orders

management:
  server:
    port: 8081
    base-path: /ops
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,prometheus
```

Trong lựa chọn này, đường dẫn quản trị dùng base path của management server:

```text
http://host:8081/ops/actuator/prometheus
```

Không tự nối thêm /orders vào URL trên. Target phải dùng cổng 8081 và metrics_path là /ops/actuator/prometheus.

Các quy tắc về base path, cổng và context path được mô tả trong [Spring Boot: Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

### 5.4. Đổi đường dẫn riêng của endpoint

Nếu cần đổi phần cuối thành scrape:

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      path-mapping:
        prometheus: scrape
      exposure:
        include: health,prometheus
```

Khi không có tiền tố khác, đường dẫn thành /manage/scrape. Endpoint ID trong exposure vẫn là prometheus.

Lưu ý không ánh xạ trùng với một endpoint khác. Bảng đường dẫn cần được đối chiếu với cấu hình đang có hiệu lực, không chỉ giá trị trong một tệp profile.

## 6. Chọn đúng cổng và địa chỉ lắng nghe

Tách cổng quản trị giúp áp dụng policy mạng riêng:

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
```

Điều đó không tự khiến cổng 8081 truy cập được từ mọi nơi. Cần kiểm tra:

- Listener thực sự đã mở.
- Bind address có nhận kết nối từ mạng giám sát không.
- Firewall cho phép nguồn Prometheus tới đúng cổng.
- Container hoặc Kubernetes Service ánh xạ đúng cổng quản trị.
- Ingress hoặc proxy có route cho endpoint đó hay không.

Nếu cấu hình:

```yaml
management:
  server:
    port: 8081
    address: 127.0.0.1
```

Endpoint chỉ nhận kết nối loopback của môi trường ứng dụng. Prometheus từ máy khác sẽ không truy cập trực tiếp được. Bind loopback có thể phù hợp khi scraper nằm cùng host/network namespace, nhưng không phù hợp với mọi mô hình container.

Đừng đổi sang bind mọi giao diện chỉ để thử cho nhanh rồi bỏ quên. Xác định địa chỉ mạng vận hành cần dùng và bảo vệ đường đi đó.

## 7. Phân biệt mã hóa, xác thực và quyền đọc

Ba cơ chế trả lời ba câu hỏi:

| Cơ chế | Câu hỏi |
|---|---|
| TLS | Đường truyền có được mã hóa và server có đúng danh tính không? |
| Authentication | Client là ai? |
| Authorization | Client đó được phép làm gì? |

HTTPS không tự cấp quyền đọc metrics. Basic authentication không tự mã hóa đường truyền. Chứng chỉ client được chấp nhận cũng chưa đủ nếu ứng dụng còn yêu cầu một quyền HTTP cụ thể.

Trước khi cấu hình Prometheus, xác định server đang dùng cách nào:

- Basic authentication với tài khoản máy.
- Bearer token được resource server hoặc proxy kiểm tra.
- OAuth2 client credentials để tự lấy access token.
- mTLS với chứng chỉ client.
- Mạng nội bộ có kiểm soát và không dùng HTTP authentication, nếu kiến trúc cho phép.

Cấu hình phía Prometheus không tạo người dùng hoặc role phía Spring Security. Một tài khoản có thể đăng nhập thành công nhưng vẫn bị 403 vì không có quyền đọc endpoint.

Đường đọc metrics nên có quyền tối thiểu cần thiết. Không dùng tài khoản quản trị được phép sửa log level hoặc tắt ứng dụng chỉ vì nó đã sẵn có.

## 8. Basic authentication với mật khẩu trong tệp

Ví dụ ứng dụng hoặc proxy đã cung cấp HTTPS và chấp nhận tài khoản metrics-reader:

```yaml
scrape_configs:
  - job_name: spring-boot-orders
    scheme: https
    metrics_path: /actuator/prometheus
    basic_auth:
      username: metrics-reader
      password_file: /run/secrets/orders_metrics_password
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.crt
    static_configs:
      - targets:
          - orders-1.internal.example:8443
          - orders-2.internal.example:8443
```

Điều kiện để cấu hình này hoạt động:

1. Server thực sự phục vụ HTTPS trên 8443.
2. Chứng chỉ server hợp lệ cho hostname đang gọi.
3. Prometheus tin cậy CA ký chứng chỉ.
4. Tài khoản và mật khẩu được phía server nhận diện.
5. Tài khoản có quyền đọc endpoint.
6. Tiến trình Prometheus đọc được tệp mật khẩu.

`password_file` trỏ tới tệp trong môi trường chạy Prometheus. Một tệp có trên máy cá nhân nhưng chưa được mount vào container không đáp ứng điều kiện này.

Không đồng thời khai báo password và password_file. Không chép mật khẩu thật vào kho mã nguồn, label, URL hoặc ảnh chụp cấu hình.

Các đường dẫn /run/secrets và /etc/prometheus chỉ minh họa một môi trường triển khai; Windows hoặc môi trường khác cần đường dẫn thực tế phù hợp.

## 9. Bearer token là một lựa chọn khác

Nếu endpoint được bảo vệ bằng Bearer token:

```yaml
scrape_configs:
  - job_name: spring-boot-orders
    scheme: https
    metrics_path: /actuator/prometheus
    authorization:
      type: Bearer
      credentials_file: /run/secrets/orders_metrics_token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.crt
    static_configs:
      - targets:
          - orders-1.internal.example:8443
```

Tệp credentials chứa token theo yêu cầu của trường này, không cần tự thêm chuỗi Bearer vào nội dung token. Prometheus tạo header Authorization theo type đã khai báo.

Đây là phương án thay thế Basic authentication trong ví dụ trước. Không đặt basic_auth, authorization và oauth2 đồng thời cho cùng cấu hình HTTP.

Một token tĩnh trong tệp không tự tạo quy trình xin token mới khi hết hạn. Hệ thống cần cơ chế cấp, thay mới và theo dõi thời hạn. Nếu kiến trúc dùng OAuth2 client credentials, xem xét khối oauth2 thay vì tự chép token ngắn hạn bằng tay.

Phía ứng dụng hoặc gateway phải kiểm tra issuer, audience, chữ ký và quyền theo thiết kế của hệ thống. Thêm một token bất kỳ vào Prometheus không làm ứng dụng tự hiểu nó.

Cấu trúc các trường HTTP authentication được định nghĩa trong [Prometheus HTTP configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#http_config).

## 10. TLS và mTLS

### 10.1. Tin cậy chứng chỉ server

Với HTTPS dùng CA nội bộ:

```yaml
tls_config:
  ca_file: /etc/prometheus/certs/internal-ca.crt
```

CA file giúp Prometheus xác minh chuỗi chứng chỉ. Hostname trong target cũng phải phù hợp với chứng chỉ. Gọi IP trong khi chứng chỉ chỉ cấp cho DNS có thể gây lỗi tên, dù CA đã đúng.

Không lấy insecure_skip_verify làm cấu hình vận hành mặc định. Khi gặp lỗi chứng chỉ, kiểm tra CA, hostname, hạn dùng, đồng hồ hệ thống và chuỗi chứng chỉ server gửi ra.

### 10.2. Xác thực client bằng chứng chỉ

Nếu server yêu cầu mTLS:

```yaml
scrape_configs:
  - job_name: spring-boot-orders-mtls
    scheme: https
    metrics_path: /actuator/prometheus
    tls_config:
      ca_file: /etc/prometheus/certs/server-ca.crt
      cert_file: /etc/prometheus/certs/prometheus-client.crt
      key_file: /run/secrets/prometheus-client.key
    static_configs:
      - targets:
          - orders-1.internal.example:8443
```

Phân biệt:

- ca_file phục vụ xác minh server.
- cert_file là danh tính chứng chỉ client của Prometheus.
- key_file là khóa riêng tương ứng với chứng chỉ client.

Server hoặc proxy phải tin CA cấp chứng chỉ client và kiểm tra danh tính theo policy. Khóa riêng phải được bảo vệ và có quy trình thay mới. Không dùng chứng chỉ server làm chứng chỉ client chỉ vì cả hai đều có đuôi crt.

mTLS có thể cùng tồn tại với một cơ chế quyền HTTP nếu kiến trúc yêu cầu, nhưng phải cấu hình nhất quán hai phía. Xem [Prometheus TLS configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#tls_config).

### TLS kết thúc ở proxy

Nếu Prometheus gọi proxy HTTPS còn proxy gọi ứng dụng HTTP, scheme phía Prometheus vẫn là https. metrics_path là đường dẫn nhìn từ proxy; proxy có thể rewrite sang một đường dẫn khác ở ứng dụng.

Cần kiểm tra cả hai đoạn kết nối và chính sách chuyển tiếp danh tính. Không suy ra endpoint được bảo vệ đầy đủ chỉ từ việc URL ngoài có https.

## 11. Các target không cùng path hoặc credential

Một job có cùng cấu hình HTTP cho các target của nó. Nếu hai nhóm dùng path, scheme hoặc credential khác nhau, cách dễ kiểm tra là tách job.

```yaml
scrape_configs:
  - job_name: orders-main-management
    scheme: http
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-1.internal.example:8081

  - job_name: orders-proxy-management
    scheme: https
    metrics_path: /internal/metrics
    authorization:
      type: Bearer
      credentials_file: /run/secrets/orders_proxy_token
    tls_config:
      ca_file: /etc/prometheus/certs/proxy-ca.crt
    static_configs:
      - targets:
          - orders-metrics.internal.example:443
```

Đây là hai job minh họa hai đường thu thập khác nhau, không phải yêu cầu scrape cùng một tiến trình hai lần. Tránh cấu hình trùng một tập metrics qua nhiều đường rồi tổng hợp cả hai mà không có chủ đích.

Các hệ thống discovery có thể dùng relabeling để điều chỉnh địa chỉ hoặc đường dẫn. Chỉ dùng cách đó khi cần quản lý tập target động; luôn xem URL scrape cuối cùng trên trang Targets.

## 12. Lưu cấu hình, kiểm tra và nạp lại

Một vòng thay đổi có thể thực hiện như sau:

1. Sửa cấu hình và chuẩn bị secret/certificate trong đúng môi trường.
2. Kiểm tra cú pháp bằng promtool cùng phiên bản với Prometheus đang vận hành.
3. Nạp cấu hình qua cơ chế được hệ thống quản lý.
4. Xem log hoặc trạng thái reload.
5. Xác minh URL, nhãn, lỗi cuối cùng và dữ liệu mới của target.

Ví dụ kiểm tra trên Windows:

```powershell
.\promtool.exe check config .\prometheus.yml
```

Kiểm tra cú pháp không chứng minh endpoint sẽ cho truy cập. Một cấu hình YAML hợp lệ vẫn có thể dùng DNS sai hoặc tài khoản không đủ quyền. Xem [promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/).

Prometheus hỗ trợ reload bằng SIGHUP hoặc POST tới /-/reload khi bật cờ lifecycle thích hợp. Chỉ dùng cơ chế đã được triển khai và bảo vệ; không cần công bố endpoint reload ra mạng công khai chỉ để cập nhật scrape. Nếu cấu hình mới không hợp lệ, Prometheus không áp dụng nó. Xem [quản lý tệp cấu hình Prometheus](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

Một lỗi hay gặp là kiểm tra một bản prometheus.yml nhưng tiến trình sử dụng một tệp khác qua tham số --config.file. Cũng cần kiểm tra mount path và quyền đọc khi chạy trong container.

Không giả định Prometheus tự thay mọi biến môi trường trong mọi chuỗi YAML. Dùng cơ chế template/secret do hệ thống triển khai cung cấp và kiểm tra tệp cuối cùng mà tiến trình thực sự đọc.

## 13. Xác minh từ đúng phía Prometheus

### 13.1. Kiểm tra từng lớp

Từ máy hoặc môi trường mạng của scraper:

1. Phân giải DNS.
2. Kết nối đúng TCP port.
3. Xác minh TLS nếu có.
4. Gửi thông tin xác thực theo phương thức được cấp.
5. Kiểm tra status, Content-Type và body.
6. Xác nhận Prometheus tự scrape được với cùng cấu hình.

Kiểm tra TCP đơn giản từ PowerShell:

```powershell
Test-NetConnection -ComputerName orders-1.internal.example -Port 8443
```

Lệnh này không xác nhận quyền HTTP, chứng chỉ hay định dạng metrics. Nó chỉ giúp khoanh vùng kết nối cổng từ nơi đang chạy lệnh.

Không dùng mật khẩu của phiên trình duyệt làm bằng chứng rằng tài khoản máy đã được cấu hình. Đừng đưa secret lên tham số dòng lệnh nếu có thể dùng cơ chế nhập hoặc tệp được bảo vệ.

### 13.2. Xem URL và lỗi target

Trên giao diện Prometheus, kiểm tra target của job. Có thể đọc API:

```powershell
$targets = Invoke-RestMethod -Uri 'http://localhost:9090/api/v1/targets?state=active'
$targets.data.activeTargets |
    Select-Object scrapeUrl, health, lastError, lastScrape, scrapeDuration
```

Ví dụ này giả định API Prometheus cục bộ không yêu cầu xác thực; nếu có, dùng cơ chế được hệ thống cấp.

Đối chiếu scrapeUrl với URL dự kiến, thay vì chỉ nhìn tên job. API cung cấp các trường để xem trạng thái target và lỗi cuối cùng. Xem [Prometheus HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets).

### 13.3. Kiểm tra dữ liệu vận hành scrape

```promql
up{job="spring-boot-orders"}
```

`up = 1` nghĩa là scrape thành công; nó không bảo đảm ứng dụng đáp ứng SLO nghiệp vụ. Nếu target đã bị loại khỏi discovery, có thể không còn chuỗi up hiện hành thay vì một chuỗi mang giá trị 0 mãi mãi.

Các truy vấn hỗ trợ:

```promql
scrape_duration_seconds{job="spring-boot-orders"}
```

```promql
scrape_samples_scraped{job="spring-boot-orders"}
```

```promql
scrape_samples_post_metric_relabeling{job="spring-boot-orders"}
```

Thời gian scrape gần timeout là dấu hiệu cần điều tra. Số mẫu giảm mạnh có thể do thay đổi instrumentation, filter hoặc relabeling, dù target vẫn thành công. Sau đó truy vấn một metric nghiệp vụ hoặc JVM cụ thể để xác nhận dữ liệu cần dùng thực sự có mặt.

## 14. Bảng chẩn đoán sự cố

| Dấu hiệu | Lớp nghi ngờ | Việc kiểm tra |
|---|---|---|
| No such host | DNS | Tên target có phân giải được từ scraper không? |
| Connection refused | Listener/cổng | Có tiến trình lắng nghe đúng cổng và bind address không? |
| I/O timeout | Mạng hoặc phản hồi | Firewall, route, proxy và thời gian tạo dữ liệu |
| X509 unknown authority | TLS | CA file và chuỗi chứng chỉ |
| Certificate name mismatch | TLS | Hostname target có nằm trong chứng chỉ không? |
| TLS handshake failure | TLS/mTLS | Protocol, client cert, key và CA tin cậy phía server |
| 401 | Authentication | Tài khoản/token còn hợp lệ và được gửi đúng kiểu không? |
| 403 | Authorization | Quyền đọc endpoint, policy proxy hoặc ứng dụng |
| 404 | Route/endpoint | Path, context path, management port, exposure và access |
| 301/302 về trang đăng nhập | Authentication/route | Có dùng phương thức xác thực cho máy không? |
| 200 nhưng lỗi parse | Nội dung | Proxy trả HTML/JSON hay metrics đúng định dạng? |
| Endpoint đọc trực tiếp được, scrape vẫn lỗi | Khác môi trường | DNS, trust store, credential, mount và network namespace |
| up thành công nhưng thiếu metric | Instrumentation/filter | Meter có được ghi và có bị lọc không? |

Không điều trị mọi lỗi bằng tăng timeout, bỏ xác minh TLS hoặc mở toàn bộ endpoint. Mỗi thay đổi phải giải quyết đúng lớp gây lỗi.

## 15. Bài thực hành

Dùng một ứng dụng Spring Boot có endpoint prometheus và thực hiện trong môi trường kiểm thử:

1. Scrape qua HTTP trên cổng 8080, path mặc định.
2. Đổi management port thành 8081 rồi cập nhật target.
3. Đổi base path thành /manage rồi cập nhật metrics_path.
4. Cố ý dùng path sai, quan sát lỗi target, sau đó phục hồi.
5. Bật mô hình xác thực đã được môi trường hỗ trợ và cấu hình đúng phía Prometheus.
6. Thử credential không đủ quyền để phân biệt lỗi 401 và 403 theo hành vi server.
7. Với HTTPS, xác nhận trust bằng CA và hostname đúng.
8. Nếu có hai replica, kiểm tra mỗi tiến trình có target và instance riêng.

Sau thực hành, cần trả lời được:

- Vì sao host:port trong targets không chứa scheme và đường dẫn?
- Khi tách management port, context path của API còn được ghép vào URL quản trị như thế nào?
- Vì sao password_file có thể tồn tại trên host nhưng Prometheus trong container vẫn không đọc được?
- Vì sao TLS thành công chưa chứng minh tài khoản có quyền đọc metrics?
- Vì sao truy cập qua trình duyệt thành công chưa đủ chứng minh scraper đã hoạt động?
- Vì sao không nên scrape dữ liệu các replica qua một load balancer luân phiên?

Một cấu hình scrape đáng tin cậy gắn URL, danh tính, quyền truy cập và môi trường mạng thành một đường thu thập đã được kiểm chứng. Đây là nền tảng để metrics từ Spring Boot Actuator phục vụ giám sát và chẩn đoán vận hành.
