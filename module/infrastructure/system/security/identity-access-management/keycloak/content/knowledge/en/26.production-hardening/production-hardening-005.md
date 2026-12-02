# Management interface, health và metrics trong mạng được bảo vệ

Một hệ thống Keycloak production cần được quan sát mà không mở rộng bề mặt truy cập công khai quá mức. Health endpoint giúp bộ điều phối quyết định khi nào đưa traffic vào một instance hoặc khi nào khởi động lại tiến trình. Metrics giúp phát hiện suy giảm, hiểu tải và điều tra sự cố. Cả hai đều cần một đường truy cập được bảo vệ, tách khỏi đường đăng nhập của người dùng.

Trong chương **Bảo vệ sản xuất**, bài này trình bày management interface của Keycloak, cách bật health/metrics, ý nghĩa của từng tín hiệu và cách tổ chức mạng cho probe, Prometheus hoặc công cụ giám sát tương đương. Nội dung áp dụng cho nền tảng quản lý danh tính tập trung nói chung, không phụ thuộc vào Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt management interface, Admin Console và Admin REST API.
- Cấu hình đường dẫn, cổng và TLS của management interface.
- Dùng đúng startup, liveness và readiness probe.
- Thiết kế quyền truy cập mạng cho bộ điều phối và hệ thống thu thập metrics.
- Nhận biết tình huống health báo tốt nhưng luồng đăng nhập vẫn lỗi.
- Kiểm chứng việc không lộ health/metrics qua proxy hoặc Service công khai.

Các tùy chọn và check có thể thay đổi giữa các phiên bản. Trước khi áp dụng, đối chiếu tài liệu và lệnh trợ giúp của đúng bản Keycloak, cùng phiên bản Operator hoặc nền tảng điều phối đang dùng. Các đoạn cấu hình dưới đây là ví dụ minh họa, không phải một bản triển khai hoàn chỉnh.

## 2. Management interface phục vụ điều gì?

Keycloak có management interface riêng cho health và metrics. Khi các endpoint tương ứng được bật, cổng management mặc định là `9000`. Giao diện này có các tùy chọn riêng về host, port, relative path và TLS; nhiều giá trị có thể kế thừa từ HTTP server chính nếu không được cấu hình tường minh. [Keycloak — Management Interface](https://www.keycloak.org/server/management-interface).

Ba bề mặt cần phân biệt:

| Bề mặt | Mục đích | Đối tượng sử dụng |
|---|---|---|
| Endpoint OIDC/SAML và giao diện người dùng | Đăng nhập, cấp token, liên kết danh tính, account console | Người dùng và ứng dụng |
| Admin Console và Admin REST API | Quản trị realm, client, người dùng và chính sách | Quản trị viên hoặc công cụ quản trị có quyền |
| Management interface | Health, metrics và quan sát instance | Bộ điều phối, hệ thống giám sát, người vận hành được phép |

Tên “management” không có nghĩa đây là cổng Admin Console. Không cần mở cổng `9000` cho quản trị viên dùng trình duyệt để quản lý realm. Ngược lại, bảo vệ Admin Console bằng MFA không tự tạo cơ chế kiểm soát truy cập cho `/metrics`.

```text
Internet / ứng dụng
    → reverse proxy công khai
        → cổng dịch vụ Keycloak

Mạng vận hành được phép
    ├─ kubelet / bộ điều phối → health của từng instance
    └─ collector metrics    → metrics của từng instance
                              trên management interface
```

Management interface nên có phạm vi truy cập nhỏ hơn đường dịch vụ công khai, nhưng vẫn phải đến được từ đúng nguồn phục vụ vận hành.

## 3. Health và metrics trả lời các câu hỏi khác nhau

| Tín hiệu | Câu hỏi chính | Quyết định thường gắn với nó |
|---|---|---|
| Startup | Đã đạt mốc khởi động cần thiết để tiếp tục giám sát bình thường chưa? | Cho phép các probe tiếp theo hoạt động |
| Liveness | Tiến trình có đang ở trạng thái cần bị thay thế không? | Khởi động lại hoặc thay instance theo chính sách |
| Readiness | Instance có sẵn sàng nhận request mới không? | Đưa vào hoặc rút khỏi tập backend phục vụ |
| Metrics | Hệ thống đang xử lý tải và sử dụng tài nguyên như thế nào? | Cảnh báo, điều tra, hoạch định dung lượng |
| Kiểm tra luồng từ bên ngoài | Người dùng hoặc ứng dụng có thực hiện được luồng cần thiết không? | Đánh giá trải nghiệm và khả năng phục vụ toàn tuyến |

Một endpoint metrics có thể scrape thành công trong khi database không dùng được. Một tiến trình còn sống cũng có thể chưa sẵn sàng phục vụ. Dùng chung một tín hiệu cho mọi quyết định thường tạo hành vi sai khi hệ thống gặp lỗi phụ thuộc.

## 4. Bật health và metrics đúng thời điểm

Trong mô hình build tối ưu hóa, bật các tính năng cần thiết ở bước build:

```bash
bin/kc.sh build --health-enabled=true --metrics-enabled=true
```

`health-enabled` và `metrics-enabled` là các tùy chọn build. Khi dùng image đã build sẵn và chạy với `--optimized`, cần chắc rằng chúng đã nằm trong artifact đó; chỉ thêm biến runtime không đồng nghĩa image tối ưu hóa sẽ tự được build lại như mong đợi. [Keycloak — Health checks](https://www.keycloak.org/server/health), [Keycloak — Metrics](https://www.keycloak.org/server/configuration-metrics).

Ví dụ một tiến trình dùng HTTPS cho dịch vụ chính và certificate riêng cho management:

```bash
bin/kc.sh start --optimized \
  --hostname=https://sso.example.net \
  --https-certificate-file=/run/service-tls/server.crt \
  --https-certificate-key-file=/run/service-tls/server.key \
  --http-management-port=9000 \
  --http-management-relative-path=/ \
  --https-management-certificate-file=/run/management-tls/server.crt \
  --https-management-certificate-key-file=/run/management-tls/server.key
```

Ví dụ giả định artifact đã bật health/metrics, các file certificate có quyền đọc phù hợp và cấu hình database/secret được cấp riêng. Certificate management cần phù hợp tên mà công cụ giám sát dùng để kết nối và xác minh.

Địa chỉ bind của management phải được chọn theo môi trường. Trên VM có thể dùng địa chỉ mạng vận hành riêng; trong Pod thường cần listener mà kubelet và collector truy cập được. Bind chỉ vào loopback có thể khiến probe từ bên ngoài tiến trình không đến được, còn bind mọi interface cần đi kèm giới hạn mạng thích hợp.

## 5. Cổng, path và TLS là một hợp đồng kết nối

Một endpoint không chỉ là chuỗi `/health/ready`. Công cụ kiểm tra cần đúng cả đích, cổng, scheme và prefix:

```text
https://keycloak-0.management.example.net:9000/health/ready
```

| Thành phần | Ví dụ | Điều cần xác nhận |
|---|---|---|
| Host | `keycloak-0.management.example.net` | DNS hoặc discovery trỏ đúng instance |
| Port | `9000` | Listener, Service và firewall cùng thống nhất |
| Scheme | `https` | Khớp với management listener |
| Path | `/health/ready` | Khớp relative path và loại check |
| TLS trust | CA của management | Client xác minh certificate đúng |
| Nguồn truy cập | Collector hoặc probe | Được phép qua chính sách mạng |

Nếu không đặt `http-management-relative-path`, management path có thể kế thừa `http-relative-path`. Ví dụ một hệ thống chạy dưới `/auth` có thể cần đường `/auth/health/ready` thay vì `/health/ready`. Đặt relative path management tường minh giúp giảm phụ thuộc vào thay đổi đường public.

Management có thể kế thừa HTTPS từ giao diện chính; nó không tự chuyển sang HTTP chỉ vì nằm trong mạng riêng. Tùy chọn `http-management-scheme=http` là một lựa chọn có chủ đích để chạy HTTP. Chỉ sử dụng khi thiết kế bảo vệ mạng và đường truyền đáp ứng yêu cầu, đồng thời cập nhật đúng probe và collector. [Keycloak — Management TLS and relative path](https://www.keycloak.org/server/management-interface).

Đổi port không phải cơ chế kiểm soát truy cập. Cổng không phổ biến vẫn có thể được phát hiện và truy cập nếu firewall hoặc policy cho phép.

## 6. Dùng đúng các endpoint health

Keycloak cung cấp các endpoint `/health/started`, `/health/live`, `/health/ready` và `/health`. Khi check thành công, phản hồi có HTTP `200`; khi thất bại, HTTP `503`. Body JSON mô tả trạng thái và có thể có danh sách check. [Keycloak — Health check endpoints](https://www.keycloak.org/server/health).

Ví dụ phản hồi tối thiểu:

```json
{
  "status": "UP",
  "checks": []
}
```

Danh sách check rỗng không tự chứng minh rằng mọi phụ thuộc đã được kiểm tra. Phải biết endpoint nào được gọi, check nào được bật và điều kiện để check xuất hiện.

### Startup: tạo khoảng thời gian khởi động phù hợp

Startup probe giúp tránh liveness can thiệp quá sớm trong giai đoạn khởi động. Tuy nhiên, ý nghĩa mốc “started” còn phụ thuộc hành vi bootstrap của phiên bản Keycloak. Không dùng việc cổng đã mở hoặc startup endpoint đã thành công làm bằng chứng duy nhất rằng instance có thể nhận toàn bộ traffic.

Với cơ chế bootstrap bất đồng bộ được mô tả trong tài liệu hiện hành, HTTP/management endpoint có thể mở khi khởi tạo vẫn đang tiến hành. Readiness mới là tín hiệu cần dùng để chờ instance hoàn tất phần khởi tạo phục vụ. [Keycloak — Server bootstrap behavior](https://www.keycloak.org/server/configuration-production#_server_bootstrap_behavior).

### Liveness: tránh biến lỗi phụ thuộc thành vòng lặp restart

Liveness phục vụ quyết định thay tiến trình. Nếu database tạm thời gián đoạn, khởi động lại tất cả instance liên tục có thể tăng áp lực kết nối và làm chậm phục hồi.

Không trỏ liveness vào endpoint tổng hợp `/health` chỉ vì tên ngắn hơn. Cũng không dùng một luồng đăng nhập phụ thuộc database, LDAP và IdP bên ngoài làm liveness của tiến trình Keycloak.

### Readiness: quyết định nhận request mới

Readiness thất bại nên khiến bộ định tuyến ngừng đưa request mới đến instance theo khả năng của nền tảng. Nó không nhất thiết đóng mọi kết nối đang tồn tại ngay lập tức và không tự đồng nghĩa tiến trình phải bị kill.

Khi toàn bộ instance cùng mất một phụ thuộc chung, readiness có thể thất bại trên tất cả. Load balancer cần có hành vi rõ ràng khi không còn backend ready; không tự coi mọi backend là khỏe chỉ để luôn trả một kết quả kết nối.

### Check database cần cấu hình liên quan

Theo tài liệu Keycloak, health check database dựa trên trạng thái connection pool và yêu cầu metrics được bật. Vì vậy chỉ thấy `/health/ready` tồn tại chưa đủ để biết có kiểm tra database. Cần xác nhận check thực sự xuất hiện và kiểm thử khi database gặp lỗi. [Keycloak — Available health checks](https://www.keycloak.org/server/health#_available_checks).

Trạng thái connection pool cũng không chứng minh mọi truy vấn nghiệp vụ, dữ liệu hoặc tích hợp bên ngoài đều hoạt động. Sức khỏe ứng dụng cần được đánh giá thêm bằng metrics và kiểm tra luồng phù hợp.

## 7. Ví dụ probe trong Kubernetes

Mảnh container specification dưới đây minh họa ba probe riêng, giả định management dùng HTTPS, path ở root và không yêu cầu client certificate từ kubelet:

```yaml
ports:
  - name: management
    containerPort: 9000

startupProbe:
  httpGet:
    path: /health/started
    port: management
    scheme: HTTPS
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /health/ready
    port: management
    scheme: HTTPS
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /health/live
    port: management
    scheme: HTTPS
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Các khoảng thời gian là minh họa, cần chọn dựa trên dữ liệu khởi động, tải và độ trễ thực tế. `startupProbe` thành công sẽ cho phép readiness/liveness hoạt động theo quy tắc Kubernetes; nó không chuyển Pod sang ready thay cho readiness probe. [Kubernetes — Startup, liveness and readiness probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Một đặc điểm cần biết là HTTP probe với `scheme: HTTPS` của kubelet bỏ qua xác minh certificate server. Vì vậy probe thành công không phải bằng chứng certificate management đang được collector hoặc client khác tin cậy. Cần kiểm tra TLS riêng bằng công cụ có xác minh CA và hostname. [Kubernetes — HTTP probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/#http-probes).

Nếu cần management mTLS với client certificate bắt buộc, native HTTP probe này không tự cung cấp certificate client theo cấu hình trên. Cần chọn cơ chế probe khác phù hợp hoặc thiết kế đường health riêng được bảo vệ. Không thay đổi chính sách mTLS của toàn bộ listener mà chưa đánh giá cả health và metrics.

## 8. Metrics: thu thập dữ liệu mà không đưa endpoint ra public

Khi bật metrics, Keycloak công bố `/metrics` trên management interface theo cấu hình. Đầu ra dùng định dạng OpenMetrics/Prometheus. Nhóm metric và tên cụ thể phụ thuộc phiên bản, tính năng và cấu hình đã bật. [Keycloak — Gaining insights with metrics](https://www.keycloak.org/server/configuration-metrics).

Các nhóm dữ liệu hữu ích có thể gồm:

| Nhóm | Câu hỏi điều tra |
|---|---|
| HTTP | Tỷ lệ lỗi hoặc thời gian xử lý có tăng không? |
| Database pool | Có chờ kết nối hoặc sử dụng gần hết pool không? |
| Cache/cluster | Có thay đổi bất thường liên quan phân phối hoặc cache không? |
| Tài nguyên tiến trình | CPU, bộ nhớ hoặc áp lực tài nguyên có tương quan sự cố không? |
| Hoạt động danh tính khi được bật | Lưu lượng đăng nhập hoặc sự kiện cần quan sát có thay đổi không? |

Không mặc định mọi metric đều có sẵn chỉ vì endpoint trả `200`. Cần kiểm tra catalog thực tế và điều kiện bật tính năng. Nếu dùng histogram, đánh giá chi phí số lượng time series và bucket trước khi bật rộng.

### Vì sao metrics vẫn cần hạn chế truy cập?

Metrics có thể tiết lộ phiên bản, tên thành phần, hostname, topology, lượng hoạt động hoặc đặc điểm tải. Metric label được cấu hình không phù hợp còn có thể đưa định danh cá nhân hoặc dữ liệu nhạy cảm vào hệ thống giám sát.

Không dùng username, email, token, session ID hoặc chuỗi tùy ý từ request làm label. Điều này vừa tạo nguy cơ lộ dữ liệu vừa làm tăng cardinality. Bảo vệ cả kho metrics, dashboard, snapshot dashboard và đường remote write; đóng endpoint nguồn không tự thu hồi dữ liệu đã được sao chép sang hệ thống giám sát.

### Thu thập theo từng instance

Collector nên phân biệt từng instance. Nếu scrape một địa chỉ load balancer ngẫu nhiên phân phối đến nhiều node, nhãn target có thể không phản ánh tiến trình thực sự trả dữ liệu, làm sai cách đọc counter hoặc che mất node đang lỗi.

Trong Kubernetes, có thể dùng service discovery phù hợp để thu thập endpoint từng Pod. Với VM hoặc hệ thống nhỏ, có thể khai báo target trực tiếp và duy trì inventory. Chính sách service discovery phải bao phủ cả instance đang khởi động hoặc chưa ready khi cần quan sát trạng thái đó.

## 9. Ví dụ Prometheus scrape qua HTTPS

Giả sử mỗi target có DNS nội bộ và certificate hợp lệ cho DNS đó:

```yaml
scrape_configs:
  - job_name: keycloak-management
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 5s
    tls_config:
      ca_file: /etc/prometheus/certs/management-ca.pem
    static_configs:
      - targets:
          - keycloak-0.management.example.net:9000
          - keycloak-1.management.example.net:9000
```

Nếu management yêu cầu mTLS, cấu hình client certificate và key theo cơ chế collector hỗ trợ, cấp quyền đọc hẹp và lập kế hoạch gia hạn. Prometheus hỗ trợ cấu hình TLS, target discovery và giới hạn thời gian scrape; timeout không được lớn hơn khoảng scrape. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

Không bật `insecure_skip_verify` như giải pháp lâu dài cho lỗi CA hoặc hostname. Thay vào đó kiểm tra SAN, DNS, chuỗi certificate, thời hạn và nguồn CA mà collector đang dùng.

Prometheus tạo metric `up` cho kết quả scrape của target. Ví dụ:

```promql
up{job="keycloak-management"} == 0
```

Biểu thức này tìm target có lần scrape thất bại, không chứng minh target readiness đang `DOWN`, cũng không xác nhận người dùng đăng nhập thành công. Target biến mất khỏi discovery còn cần kiểm tra inventory hoặc cảnh báo mất target, vì một chuỗi không còn được thu thập không đơn giản tiếp tục xuất hiện với giá trị `0`. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

## 10. Thiết kế mạng được bảo vệ

Tách cổng giúp tổ chức luồng, nhưng mức bảo vệ đến từ việc giới hạn ai có thể đến listener đó.

| Nguồn | Đích | Mục đích | Chính sách minh họa |
|---|---|---|---|
| Public reverse proxy | Cổng dịch vụ chính | OIDC/SAML và giao diện public | Cho phép theo thiết kế dịch vụ |
| Kubelet/bộ điều phối | Management health | Startup, readiness, liveness | Cho phép đường kiểm tra đã xác định |
| Collector được duyệt | Management metrics | Thu thập theo instance | Cho phép đúng nguồn và cổng |
| Người dùng Internet | Management | Không có nhu cầu thông thường | Chặn |
| Workload không liên quan | Management | Không có nhu cầu mặc định | Chặn theo phân đoạn mạng |
| Nhóm vận hành | Công cụ giám sát hoặc đường kiểm tra được quản trị | Điều tra | Cấp quyền có chủ đích |

Trên VM hoặc cloud, dùng firewall/security group và địa chỉ bind phù hợp. Trong Kubernetes, không tạo `NodePort`, `LoadBalancer` hoặc Ingress public cho management nếu không có yêu cầu và thiết kế bảo vệ tương ứng.

`ClusterIP` chỉ tạo Service nội bộ; nó không tự ngăn các Pod khác gọi Service hoặc Pod IP. Nếu cluster mặc định cho phép mọi Pod giao tiếp, management vẫn có thể bị truy cập rộng trong cluster.

### Giới hạn bằng NetworkPolicy

Ví dụ một **mảnh ingress rule** cho phép collector có nhãn chỉ định trong namespace `monitoring` đến cổng management:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: monitoring
        podSelector:
          matchLabels:
            app: prometheus
    ports:
      - protocol: TCP
        port: 9000
```

Đây chưa phải NetworkPolicy hoàn chỉnh để áp dụng. Cần đặt vào policy chọn đúng Pod Keycloak, đồng thời duy trì các luồng cần thiết khác như traffic dịch vụ và kết nối cluster. Hai selector cùng một phần tử `from` thể hiện điều kiện kết hợp; tách chúng thành hai phần tử sẽ tạo phạm vi cho phép khác.

NetworkPolicy cần CNI có thực thi; các policy áp dụng cho cùng Pod được cộng hợp, nên một rule rộng ở policy khác có thể vẫn cho phép truy cập. Traffic từ node chạy Pod và các trường hợp host networking còn cần được đánh giá theo mô hình mạng thực tế. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Đừng chỉ kiểm tra Service: phải thử cả Pod IP, node/host port nếu có và đường reverse proxy để biết không còn đường đi vòng.

## 11. TLS, mTLS và quyền truy cập là những lớp bổ sung

TLS giúp bảo vệ kênh và xác minh server khi client kiểm tra đúng certificate. TLS server một chiều không tự xác định collector nào được quyền đọc endpoint. Nếu tất cả workload đều đến được cổng và không có cơ chế hạn chế khác, chúng vẫn có thể yêu cầu dữ liệu qua HTTPS.

Có thể kết hợp phân đoạn mạng với mTLS hoặc một lớp truy cập được quản trị. Tuy nhiên, cần hiểu chính xác lớp nào thực hiện xác thực và ai được cấp credential. Không mặc định phiên đăng nhập Admin Console được áp dụng cho health/metrics.

Một điểm dễ gặp là management kế thừa cấu hình yêu cầu client certificate từ giao diện chính. Khi đó probe không có certificate có thể thất bại ngay ở TLS, trước khi health check được gọi. Keycloak có tùy chọn riêng cho client authentication của management trong các phiên bản hỗ trợ; việc chọn `none`, `request` hay `required` phải khớp với toàn bộ nguồn probe/collector. [Keycloak — mTLS and management client authentication](https://www.keycloak.org/server/mutual-tls).

Chính sách bảo vệ cần tránh vòng phụ thuộc không cần thiết: một probe dùng để biết Keycloak có sẵn sàng không mà trước hết phải đăng nhập vào chính Keycloak có thể thất bại khi hệ thống đang cần được chẩn đoán.

## 12. Chống vòng lặp restart và cảnh báo nhiễu

Xét tình huống database gián đoạn trong hai phút:

```text
Database không dùng được
    → readiness có thể DOWN
    → bộ định tuyến ngừng gửi request mới
    → tiến trình vẫn còn sống và tiếp tục quan sát được
    → database phục hồi
    → readiness được đánh giá lại
    → instance trở lại phục vụ
```

Nếu liveness cũng phụ thuộc cùng tín hiệu database và kill liên tục, các instance có thể đồng loạt restart, tạo nhiều kết nối mới và làm tăng thời gian phục hồi. Vì vậy mỗi hành động cần tín hiệu đúng, cùng ngưỡng đủ để tránh phản ứng với một dao động ngắn.

Cũng không đặt timeout quá ngắn chỉ để “phát hiện nhanh”. Khi CPU bị tranh chấp, probe có thể timeout dù tiến trình vẫn có thể phục hồi. Chọn period, timeout, failure threshold và số replica dựa trên quan sát; kiểm thử dưới tải và trong giai đoạn migration, khởi động hoặc graceful shutdown.

Đối với cảnh báo, phân biệt:

- Không kết nối được endpoint management.
- Kết nối được nhưng readiness đang `DOWN`.
- Scrape thành công nhưng tỷ lệ lỗi hoặc độ trễ dịch vụ tăng.
- Một instance lỗi nhưng cụm còn đủ dung lượng.
- Nhiều instance cùng lỗi do một phụ thuộc chung.

Phân biệt các trường hợp này giúp định tuyến xử lý đến đúng nhóm mà không coi mọi vấn đề là “Keycloak đã chết”.

## 13. Kiểm tra trước khi chấp nhận cấu hình

### Kiểm tra endpoint từ nguồn được phép

Dùng công cụ có CA phù hợp, ví dụ:

```bash
curl --fail --silent --show-error \
  --cacert /etc/operations/management-ca.pem \
  'https://keycloak-0.management.example.net:9000/health/ready'

curl --fail --silent --show-error \
  --cacert /etc/operations/management-ca.pem \
  'https://keycloak-0.management.example.net:9000/metrics'
```

Khi cần chẩn đoán health `503`, thu thập HTTP status và body bằng cách phù hợp vì tùy chọn `--fail` có thể làm công cụ không hiển thị body lỗi. Không suy ra mọi lỗi từ mã thoát chung; TLS failure, timeout, `404` và health `503` có nguyên nhân khác nhau.

Công cụ kiểm tra có thể chạy từ máy vận hành hoặc Pod được phép. Không mặc định image Keycloak tối giản đã có sẵn `curl`, shell hoặc các tiện ích để chạy exec probe.

### Kiểm tra không bị công khai

Từ mạng ngoài, thử đường public `/health`, `/health/ready` và `/metrics`, cả với prefix cũ hoặc đường rewrite đang dùng. Đồng thời xác nhận không truy cập trực tiếp được cổng management qua địa chỉ public của node hoặc load balancer.

Kết quả mong đợi là không lấy được dữ liệu health/metrics qua đường không được phép. Một `404` ở hostname public chỉ chứng minh đường đó không trả dữ liệu; vẫn cần kiểm tra các đường trực tiếp khác.

### Kiểm thử trạng thái thay đổi

Trong môi trường thử nghiệm, thực hiện có kiểm soát:

1. Khởi động chậm và xác nhận traffic chưa vào trước readiness.
2. Làm gián đoạn database, quan sát check, readiness và số lần restart.
3. Khôi phục phụ thuộc, kiểm tra instance quay lại phục vụ.
4. Ngắt đường collector, phân biệt scrape failure với lỗi ứng dụng.
5. Đổi certificate hoặc CA thử nghiệm, kiểm tra collector phát hiện lỗi trust.
6. Thử từ một Pod không được phép và xác nhận chính sách mạng chặn truy cập.
7. Dừng một instance có graceful shutdown, quan sát rút traffic và metrics còn thu được trong giai đoạn chuyển tiếp.

Không dùng thử nghiệm gây lỗi phụ thuộc trực tiếp trên production nếu chưa có kế hoạch vận hành tương ứng.

## 14. Chẩn đoán nhanh

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| `404` ở `/health/ready` | Feature chưa build, sai interface, sai port hoặc prefix |
| Kết nối bị từ chối | Listener chưa mở, sai bind address, startup chưa đến mốc phù hợp |
| Timeout | Routing, firewall, NetworkPolicy, quá tải hoặc timeout quá ngắn |
| TLS handshake lỗi | Sai scheme, CA, certificate, mTLS hoặc protocol |
| Readiness `UP` nhưng thiếu check database | Metrics/check chưa được bật hoặc điều kiện phiên bản không khớp |
| Kubelet probe tốt nhưng Prometheus TLS lỗi | Probe HTTPS không xác minh certificate như collector |
| Prometheus `up=1` nhưng đăng nhập lỗi | Scrape chỉ xác nhận lấy được metrics; cần xem readiness và luồng thực tế |
| Nhiều restart khi database lỗi | Liveness dùng sai endpoint hoặc phụ thuộc quá nhiều |
| Management gọi được từ mọi namespace | Service nội bộ chưa có phân đoạn mạng đủ chặt |
| Đã có NetworkPolicy nhưng vẫn truy cập được | CNI, selector, policy cộng hợp, đường node hoặc host networking |

## 15. Những quyết định cần ghi lại trong thiết kế

Đội triển khai cần thống nhất:

- Phiên bản Keycloak và artifact nào đã bật health/metrics.
- Host, port, scheme, prefix và CA của management interface.
- Nguồn nào được phép gọi health hoặc scrape metrics.
- Check nào xuất hiện ở readiness, đặc biệt check database và cluster nếu có.
- Endpoint tương ứng với startup, liveness và readiness; ngưỡng phản ứng.
- Cách bảo vệ Service, Pod IP, node port và đường proxy.
- Cách xác thực collector nếu cần, cùng việc cấp/gia hạn certificate.
- Quy tắc dữ liệu metrics, cardinality, retention và quyền xem dashboard.
- Bằng chứng kiểm thử trạng thái lỗi, khôi phục và chặn truy cập ngoài phạm vi.

Management interface được bảo vệ giúp hệ thống vẫn quan sát được khi xảy ra sự cố, đồng thời giữ dữ liệu vận hành trong phạm vi cần thiết. Dùng đúng tín hiệu health và đúng nguồn truy cập giúp Keycloak được rút traffic, phục hồi và điều tra theo hành vi đã thiết kế.
