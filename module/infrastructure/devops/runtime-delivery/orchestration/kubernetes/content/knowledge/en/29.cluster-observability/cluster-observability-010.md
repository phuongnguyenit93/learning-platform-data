# Bảo vệ thông tin bí mật trong log, metric, trace và giao diện giám sát

## 1. Vì sao observability có thể trở thành đường rò rỉ dữ liệu?

Khi vận hành Kubernetes, log, metric và trace giúp theo dõi Pod, Deployment, Service, networking, lưu trữ và autoscaling. Tuy nhiên, mọi dữ liệu được thu thập để chẩn đoán sự cố đều có thể trở thành nguồn lộ thông tin nếu ứng dụng ghi nhầm mật khẩu, API token, thông tin khách hàng hoặc nội dung giao dịch vào telemetry.

Ví dụ, một request thanh toán thất bại có thể khiến ứng dụng:

- Ghi toàn bộ HTTP headers, bao gồm `Authorization` và `Cookie`, vào **log**.
- Thêm `user_id`, `session_id` hoặc `api_key` vào **nhãn metric**.
- Ghi `url.full`, câu SQL chứa giá trị đầu vào hoặc request body vào **span của trace**.
- Hiển thị những trường trên trong **dashboard, alert, ảnh chụp, đường liên kết chia sẻ hoặc thông báo trực vận hành**.

Khi đó, dù Kubernetes Secret, RBAC và NetworkPolicy đã được thiết lập, một bản sao của dữ liệu bí mật vẫn có thể nằm trong hệ thống observability, nơi nhiều người có quyền đọc rộng hơn hệ thống gốc.

**Nguyên tắc cốt lõi:** chỉ thu thập dữ liệu cần thiết để trả lời câu hỏi vận hành; loại bỏ dữ liệu bí mật **trước khi phát sinh hoặc trước khi rời ứng dụng**; kiểm soát và rà soát thêm ở Collector, lưu trữ, truy vấn và giao diện.

**Mục tiêu học tập:** nhận diện dữ liệu không được phát ra telemetry, thiết kế log/metric/trace ít rủi ro, cấu hình lớp lọc bổ sung, bảo vệ giao diện giám sát, và thực hiện quy trình xử lý khi phát hiện rò rỉ trong cluster.

## 2. Mô hình đường đi của dữ liệu và điểm kiểm soát

Một pipeline quan sát hệ thống thường gồm nhiều nơi có thể lưu hoặc chuyển tiếp dữ liệu:

```mermaid
flowchart LR
    A["Request / dữ liệu nghiệp vụ"] --> B["Ứng dụng trên Pod"]
    B -->|"stdout, log file"| C["Log collector"]
    B -->|"/metrics"| D["Prometheus / metrics backend"]
    B -->|"OTLP spans"| E["OpenTelemetry Collector"]
    C --> F["Log backend"]
    E --> G["Trace backend"]
    D --> H["Dashboard / query / alert"]
    F --> H
    G --> H
    H --> I["Email, chat, link chia sẻ,<br/>ảnh chụp, export"]
```

**Rủi ro không dừng ở nơi lưu trữ chính.** Một secret bị ghi vào log có thể tồn tại trong stdout buffer của container, log trên node, hệ thống log tập trung, bản sao lưu, dashboard cache, kết quả xuất và thông báo đã gửi đi. Việc xóa trường trên một dashboard không tự động xóa những bản sao đã có.

| Vị trí | Ví dụ dữ liệu lộ | Biện pháp ưu tiên |
| --- | --- | --- |
| Ứng dụng | Header, payload, exception message chứa token | Không log trường nhạy cảm; allowlist thuộc tính an toàn |
| Log/trace/metrics collector | Trường nhạy cảm từ ứng dụng hoặc thư viện tự động | Lọc, xóa hoặc thay thế như lớp phòng vệ bổ sung |
| Kết nối telemetry | Dữ liệu quan sát đi qua mạng giữa namespace/cluster | TLS, xác thực, NetworkPolicy, quyền gửi |
| Backend | Dữ liệu lưu lâu, query rộng, backup | RBAC/tenant isolation, mã hóa lưu trữ, retention |
| Dashboard/alert | Panel, template, annotation, notification lộ thông tin | Quyền xem phù hợp, nội dung alert tối thiểu, hạn chế chia sẻ |
| Xử lý sự cố | `kubectl logs`, bản xuất trace, screenshot trong ticket | Quy trình chia sẻ và xóa an toàn; không sao chép secret |

## 3. Phân loại thông tin trước khi instrument

Không phải mọi dữ liệu nội bộ đều là secret, nhưng nhiều dữ liệu cần được bảo vệ vì có thể xác định người dùng, tiết lộ hạ tầng hoặc hỗ trợ tấn công. Một chính sách đơn giản:

| Loại thông tin | Ví dụ | Đưa vào telemetry? |
| --- | --- | --- |
| **Credentials/secret** | Password, API key, Bearer token, JWT, session cookie, private key, connection string có mật khẩu | **Không**; cần loại bỏ ở nguồn |
| **Dữ liệu cá nhân/nhạy cảm** | Email, số điện thoại, số tài khoản, số thẻ, hồ sơ cá nhân | Chỉ khi có mục đích và cơ sở truy cập rõ ràng; mặc định không ghi |
| **Nội dung giao dịch** | Toàn bộ request/response body, câu SQL kèm giá trị, message payload | Không ghi nguyên văn; dùng mã kết quả hoặc thuộc tính tổng hợp |
| **Metadata hạ tầng** | Cluster, namespace, Pod, service version, node, route | Có thể dùng có kiểm soát; vẫn hạn chế quyền truy cập |
| **Thông tin chẩn đoán giới hạn** | Error code đã chuẩn hóa, HTTP status class, duration, số retry | Thường phù hợp nếu không chứa dữ liệu bí mật |
| **ID tương quan** | Trace ID, Span ID, request ID sinh ngẫu nhiên | Có thể lưu trong log/trace để điều tra; không coi là quyền truy cập |

**Phân biệt "ẩn" và "không thu thập":** thay một mật khẩu bằng `****` trên dashboard không đủ nếu mật khẩu gốc đã được lưu trong log backend. Cách an toàn hơn là không ghi mật khẩu ngay từ đầu. Nếu việc điều tra cần thông tin đặc biệt, phải thiết kế cơ chế thu thập có phạm vi, thời gian và quyền truy cập rõ ràng.

Đừng giả định một trường là vô hại chỉ vì tên là `error`, `message` hoặc `url`. Giá trị của nó có thể bao gồm input người dùng, header, truy vấn SQL hoặc thông tin ứng dụng nội bộ.

## 4. Log an toàn: thu thập cấu trúc, giới hạn dữ liệu

### 4.1. Không log toàn bộ request, response hoặc môi trường

Các thao tác sau đặc biệt dễ gây rò rỉ:

- In toàn bộ request headers, cookies, authorization context hay body.
- Dump toàn bộ biến môi trường để debug, nhất là khi Pod nhận secret qua `env` hoặc `envFrom`.
- Ghi database URL có user/password, connection string, token của cloud SDK hoặc cấu hình runtime vào log lúc khởi động.
- Log nguyên văn exception message của thư viện mà không kiểm tra; message có thể kèm query, URL, tham số hoặc secret.
- Bật HTTP access log chi tiết với query string đầy đủ hoặc debug logging cho thư viện xác thực.

Ví dụ Java mang tính minh họa:

```java
// Không an toàn: headers và payload có thể chứa credential hoặc PII.
log.error("Payment failed, headers={}, request={}",
          request.getHeaders(), request.getBody(), exception);

// An toàn hơn: chỉ ghi thông tin cần cho điều tra.
log.warn("checkout_failed route={} error_code={} trace_id={}",
         "/checkout",
         "PAYMENT_TIMEOUT",
         Span.current().getSpanContext().getTraceId());
```

Ở ví dụ thứ hai, `error_code` là mã phân loại do ứng dụng kiểm soát, không phải `exception.getMessage()` chưa được kiểm duyệt. Đoạn mã giả định ứng dụng dùng OpenTelemetry và logger có hỗ trợ placeholder. Khi cần stack trace, chỉ ghi ở nhánh được phê duyệt sau khi kiểm tra nội dung và phạm vi truy cập.

### 4.2. Thiết kế schema log theo allowlist

Ví dụ log có cấu trúc:

```json
{
  "timestamp": "2026-11-29T02:15:03Z",
  "level": "WARN",
  "service": "checkout",
  "namespace": "shop-prod",
  "event": "payment_timeout",
  "route": "/checkout",
  "status_code": 504,
  "retry_count": 2,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Trường `trace_id` phục vụ tương quan với trace, không thay cho xác thực/phân quyền. Những trường như `customer_email`, `authorization`, `cookie`, `raw_payload` và `db_password` không xuất hiện.

**Allowlist** nghĩa là chủ động chọn trường được phép ghi. **Denylist/redaction** bằng regex có thể là lớp bảo vệ bổ sung nhưng dễ bỏ sót tên header mới, dạng token lạ, dữ liệu nhiều dòng hoặc trường nhạy cảm lồng trong JSON.

### 4.3. Lưu ý với Kubernetes container log và Event

`kubectl logs` đọc stdout/stderr container được runtime lưu giữ; nếu code đã in secret ở đó, người có quyền đọc log có thể thấy secret, kể cả trước khi log collector lọc dữ liệu. Các sự kiện Kubernetes (`kubectl get events`, `describe pod`) cũng có thể chứa thông điệp lỗi và metadata hạ tầng, nên được xem là dữ liệu vận hành có phân quyền.

Với workload cần debug production, ưu tiên tăng log level có thời hạn và theo đúng module/case, giữ nội dung ở định dạng an toàn; sau xử lý phải khôi phục cấu hình. Không bật dump body hay environment của toàn cluster chỉ vì một request gặp lỗi.

## 5. Metric: ngăn lộ dữ liệu qua nhãn và exemplar

Prometheus thường lưu metric thành chuỗi thời gian có tên và tập **labels**. Mỗi tổ hợp label khác nhau tạo chuỗi thời gian riêng. Nếu đưa token, email, user ID, session ID hoặc request ID vào label, hệ thống vừa lộ thông tin vừa đối mặt với **cardinality cao**, tốn RAM, lưu trữ và chi phí truy vấn.

Ví dụ **không nên**:

```text
checkout_requests_total{user_email="alice@example.test",session_id="s-unique-8248",api_key="secret-demo-value"} 1
```

Ví dụ **phù hợp hơn**:

```text
checkout_requests_total{service="checkout",route="/checkout",result="timeout",version="1.8.3"} 27
```

Trường `route` nên là route template như `/orders/{id}`, không phải đường dẫn chứa mã đơn hàng cụ thể. Labels phù hợp thường là `service`, `namespace`, HTTP method, route đã chuẩn hóa, class status, nhóm lỗi hữu hạn và phiên bản release nếu số lượng có kiểm soát.

| Điều cần kiểm tra | Rủi ro | Cách làm |
| --- | --- | --- |
| Label được gán từ dữ liệu request | Token/PII lọt vào time series | Chỉ cho phép tập giá trị có kiểm soát |
| `url.full`/đường dẫn động làm label | Lộ query string, cardinality tăng | Dùng `http.route` dạng template |
| Label chứa Trace ID/Request ID | Một series gần như mỗi request | Để ID ở log/trace; không dùng metric labels |
| Exemplar liên kết metric → trace | Trace ID/metadata đi kèm dữ liệu metric | Bảo vệ quyền xem exemplar và trace backend |
| Endpoint `/metrics` | Người không được phép có thể đọc thông tin hệ thống | Giới hạn kết nối, xác thực và TLS khi phù hợp |
| Alert dùng toàn bộ labels | Dữ liệu nhạy cảm được gửi vào email/chat | Chỉ đưa field đã chuẩn hóa vào notification |

**Exemplar** giúp từ điểm đo latency đi tới một Trace ID tương ứng, nhưng không làm dữ liệu trace trở thành công khai an toàn. Quyền truy vấn metric và quyền truy cập backend trace phải được kiểm soát nhất quán.

Nếu phát hiện một label nhạy cảm, việc ngừng tạo label chỉ xử lý dữ liệu mới. Dữ liệu cũ có thể còn trong TSDB, remote write, backup và cache; cần áp dụng quy trình xử lý dữ liệu đã lộ theo chính sách lưu trữ.

## 6. Trace: hạn chế dữ liệu trong span, event và baggage

Trace cho biết một request đi qua ingress, Pod, Deployment, namespace và dependency nào. Những metadata như `service.name`, `service.version`, `k8s.namespace.name` và `k8s.pod.uid` giúp điều tra rollout, nhưng span cũng có thể chứa dữ liệu nhạy cảm nếu instrument sai.

### 6.1. Chọn thuộc tính trace theo mục đích

| Thay vì ghi | Nên ghi |
| --- | --- |
| `http.request.header.authorization`, `http.request.header.cookie` | Không thu thập hai header đó |
| `url.full` có query parameter chứa token | `http.route` như `/orders/{id}` và HTTP status |
| Toàn bộ JSON body của thanh toán | Tên thao tác, status, elapsed time, error code chuẩn hóa |
| `db.statement`/`db.query.text` với dữ liệu cá nhân hoặc secret | Tên operation, nhóm query, database system và duration |
| `exception.message` chưa kiểm duyệt | Loại lỗi và error code đã được kiểm soát; chi tiết chỉ trong kênh cho phép |
| User email làm span attribute | Mã phân nhóm không thể khôi phục danh tính, nếu thực sự cần |

Trường **`baggage`** của OpenTelemetry có thể được truyền qua ranh giới service bằng HTTP headers. Vì vậy, không đặt password, API key, session token, thông tin cá nhân hay dữ liệu định danh nhạy cảm vào baggage. Header tracing không phải kênh gửi dữ liệu bí mật.

**Span event** và exception record cũng phải được kiểm tra, không chỉ span attributes. Một thư viện auto-instrumentation có thể thêm thông tin HTTP header, SQL text hoặc exception theo cấu hình; cần xem rõ mặc định của phiên bản thư viện và chỉ bật các trường thực sự cần.

### 6.2. Sampling không phải biện pháp bảo mật

Head sampling hoặc tail sampling giúp giảm khối lượng trace nhưng **không loại bỏ nguy cơ**: một request được giữ lại vẫn có thể chứa nguyên token hoặc thông tin cá nhân. Không nên xem "chỉ lưu 1% trace" là lý do cho phép ghi credential.

Thứ tự hợp lý là **loại bỏ dữ liệu không cần thiết ở nguồn → làm sạch bổ sung trên đường thu thập → kiểm soát quyền truy cập/lưu trữ → sampling theo ngân sách observability**.

## 7. OpenTelemetry Collector: lớp lọc bổ sung có giới hạn

Collector có thể nhận OTLP và xử lý một số thuộc tính trước khi đưa vào backend. Ví dụ dưới dùng **attributes processor** của OpenTelemetry Collector Contrib để xóa một tập attribute nhạy cảm trong span và log record:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 5s
    limit_mib: 256
    spike_limit_mib: 64
  attributes/remove_sensitive:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: url.full
        action: delete
      - key: db.statement
        action: delete
      - key: db.query.text
        action: delete
      - key: user.email
        action: delete
  batch: {}

exporters:
  otlphttp:
    endpoint: https://telemetry.example.internal

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlphttp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlphttp]
```

**Giới hạn cực kỳ quan trọng của ví dụ:**

1. Processor này chỉ xóa **attribute có key trùng khớp** trên dữ liệu mà nó xử lý. Nó **không tự vệ sinh** phần thân text/JSON của log, span event, resource attributes, metrics labels, URL hoặc exception được nhúng trong trường khác.
2. Dữ liệu đã đi từ ứng dụng tới Collector trước khi bị lọc; nếu đường truyền đó không được bảo vệ, bộ lọc ở Collector không giải quyết được rủi ro trên đường truyền.
3. Các thư viện có thể dùng tên attribute cũ/mới khác nhau, nên denylist ví dụ không bao giờ bao quát toàn bộ. Cần cấu hình lọc chuyên biệt, transform hoặc chính sách allowlist được kiểm thử theo dữ liệu thực.
4. Backend `https://telemetry.example.internal` chỉ là placeholder; phải thay bằng endpoint, TLS và auth phù hợp. Tên processor/exporter và cách cấu hình phụ thuộc bản phân phối, phiên bản Collector thực tế.

Trong production, nên theo dõi cả **log body**, **resource attributes**, **span events**, **baggage**, **metric datapoint labels** và dữ liệu từ các pipeline khác như Fluent Bit hoặc Prometheus remote write. Không được tuyên bố hệ thống đã sạch secret chỉ vì một processor đã xóa vài key.

Một chiến lược mạnh hơn là xác định **schema telemetry cho phép** ở source (các field nào có thể xuất), kết hợp lọc ở Collector và kiểm thử bằng các giá trị giả đặc trưng.

## 8. Kubernetes Secret, RBAC, ServiceAccount và NetworkPolicy

### 8.1. Kubernetes Secret không mặc nhiên an toàn để in ra

Đối tượng Kubernetes `Secret` có thể lưu thông tin nhạy cảm để Pod tham chiếu thông qua `secretKeyRef` hoặc volume. Trường `data` trong YAML Secret được **mã hóa biểu diễn bằng Base64**, không phải cơ chế mã hóa bảo mật. Mã hóa tại nơi lưu trữ (`etcd` encryption at rest/KMS), quyền truy cập API và bảo mật kết nối phải được cấu hình, xác nhận theo cluster.

Ví dụ một Pod tham chiếu Secret qua tên:

```yaml
env:
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payment-credentials
        key: token
```

Đây là cách **tham chiếu** secret, không cho phép đưa giá trị của `PAYMENT_API_TOKEN` vào log, span hay metric. Khi debug, tránh in `printenv`, dump process environment hoặc cấu hình có chứa secret.

Khi chỉ cần metadata của workload để gắn vào telemetry, Collector thường cần **quyền đọc Pod/namespace/owner references**, không cần quyền đọc Kubernetes Secret. Không cấp `get/list/watch secrets` cho ServiceAccount của observability chỉ để lấy tên Pod hoặc Deployment.

### 8.2. Phân quyền theo vai trò thực tế

Phải phân biệt ít nhất ba lớp quyền:

- **Kubernetes RBAC:** Ai được xem Pod, Events, log, Secret và cấu hình cluster?
- **Backend observability:** Ai được truy vấn log, metric, trace của namespace/tenant/dịch vụ nào?
- **Giao diện dashboard/notification:** Ai được xem panel, sửa query, tạo public link, xuất dữ liệu hoặc thay đổi alert destination?

Người dùng được phép xem dashboard "checkout latency" không mặc nhiên cần quyền truy vấn toàn bộ log chứa chi tiết request của mọi namespace. Ngược lại, quyền đọc namespace ở Kubernetes không tự động tạo giới hạn tenant trong Loki, Tempo hoặc Prometheus; cần cấu hình quyền truy vấn trong backend và lớp ứng dụng tương ứng.

Với workload không gọi Kubernetes API, cân nhắc tắt mount tự động ServiceAccount token; với Collector cần metadata Kubernetes, dùng ServiceAccount riêng chỉ có quyền cần thiết. Tránh dùng chung tài khoản có quyền quản trị cluster cho cả ứng dụng, Collector và dashboard.

### 8.3. Bảo vệ endpoint và đường truyền

Các endpoint `/metrics`, OTLP `4317/4318`, log ingestion và API của backend nên được giới hạn bằng network path phù hợp. Bên trong cluster không đồng nghĩa mọi Pod đều đáng tin cậy.

Ví dụ NetworkPolicy **chỉ cho phép Pod ở namespace `shop-prod` gửi vào cổng OTLP của Collector** có nhãn `app=otel-collector` trong namespace `observability`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-otel-collector-ingress
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop-prod
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
```

Manifest này là **một mẫu**, không phải chính sách cho mọi cluster. Nó chỉ ảnh hưởng đến Pod được chọn và kết nối vào cổng nêu trên, không cấu hình egress, TLS hay xác thực. CNI phải hỗ trợ thực thi NetworkPolicy; nếu Collector còn phục vụ namespace khác hoặc agent/gateway, cần điều chỉnh ingress source tương ứng để không làm đứt telemetry.

Dùng TLS và xác thực phù hợp giữa nguồn thu thập, Collector và backend. NetworkPolicy không thay thế mã hóa dữ liệu, và HTTPS không sửa được nội dung secret đã bị đưa vào log trước đó.

## 9. Giao diện giám sát: dashboard, alert, link chia sẻ và export

Thông tin có thể bị lộ **sau khi truy vấn**, kể cả khi backend đã có phân quyền cơ bản. Các điểm cần kiểm soát:

| Thành phần | Nguy cơ | Quy tắc thiết kế |
| --- | --- | --- |
| Panel và bảng log | Hiển thị `message` chứa payload hoặc secret | Chỉ đưa các trường an toàn vào dashboard phổ biến; giới hạn truy vấn raw log |
| Dashboard variable | Cho phép chọn namespace/tenant ngoài phạm vi | Ràng buộc quyền trong backend; dropdown UI không phải biện pháp ủy quyền |
| Data source/query editor | Người dùng tự truy vấn dữ liệu ngoài panel cho phép | Phân quyền query ở nguồn dữ liệu/tenant, không chỉ khóa panel |
| Alert labels/annotations | Mở rộng template làm lộ URL, email, token trong thông báo | Đưa mã lỗi, tên service, thời gian và link tới hệ thống đã xác thực |
| Email/chat/webhook alert | Dữ liệu bị lưu ở kênh ngoài backend | Không gửi raw log, trace attributes nhạy cảm hoặc secret |
| Public link/snapshot/export | Bỏ qua ngữ cảnh quyền trong giao diện; tạo bản sao tĩnh | Vô hiệu hóa hoặc giới hạn chia sẻ công khai theo chính sách |
| Dashboard screenshot trong ticket | Dữ liệu nhạy cảm được copy ra ngoài hệ giám sát | Che thông tin trước khi chia sẻ và kiểm tra quyền của ticket |
| API key/service account của dashboard | Quyền truy vấn quá rộng hoặc token bị lộ | Cấp quyền tối thiểu, lưu an toàn, luân chuyển và kiểm tra audit |

Trong Grafana hoặc giao diện tương tự, quyền vào **folder/dashboard** và quyền ở **data source/backend** có thể là các lớp khác nhau. Không nên dựa vào một bộ lọc `namespace=shop-prod` nằm trong query của panel để đảm bảo cách ly dữ liệu khi người dùng còn khả năng chạy query tùy ý.

**Alert an toàn** có thể nêu: "`checkout` tại `shop-prod` vượt ngưỡng lỗi 5xx trong 10 phút; xem dashboard nội bộ". Tránh đưa cả log event chứa request headers hoặc customer context vào tin nhắn của kênh trực vận hành.

Retention cho log, metric và trace nên dựa trên nhu cầu điều tra, yêu cầu pháp lý và phân loại dữ liệu; giới hạn quyền đối với backup, snapshot, file export và audit trail. Một số thành phần có cache hoặc bản sao khác nên việc rút ngắn retention ở backend chính chưa chắc xóa mọi dữ liệu tồn tại.

## 10. Quy trình kiểm tra rò rỉ bằng dữ liệu giả

Trong môi trường kiểm thử, có thể xác minh hệ thống không làm lộ secret bằng **giá trị giả rõ ràng**, ví dụ `CANARY_TOKEN_NOT_REAL_12345`. Không tạo bài kiểm thử bằng token production thật.

**Bước 1 — Lập danh sách nơi quan sát.** Bao gồm stdout/container log, log agent, OTLP Collector, Prometheus metric labels, trace backend, dashboard, alert preview, webhook và bản xuất nếu có.

**Bước 2 — Sinh một request kiểm thử** chứa canary ở trường mà chính sách yêu cầu loại bỏ (ví dụ HTTP authorization giả). Chạy luồng nghiệp vụ có lỗi có kiểm soát để kiểm tra cả nhánh exception và retry.

**Bước 3 — Kiểm tra log và trace.** Tìm dấu canary ở nơi được phép truy cập, xác nhận request có metric và trace phù hợp nhưng không lộ raw header/body trong span, event, resource hay log body. Đối chiếu với ứng dụng và collector để biết dữ liệu bị chặn ở đâu.

**Bước 4 — Kiểm tra metric.** Tìm nhãn bị sinh từ request. Đảm bảo không tồn tại series với email, token, user ID, session ID hay URL chứa giá trị tùy ý.

**Bước 5 — Kiểm tra giao diện.** Mở dashboard với tài khoản thử nghiệm có quyền hạn chế; xác minh panel, data source, query editor, link chia sẻ, alert preview và notification không truy cập vượt phạm vi.

**Bước 6 — Kiểm tra sau thay đổi.** Sau khi sửa instrumentation hoặc collector, gửi lại request có canary mới; kiểm tra các điểm đầu ra. Xác minh dữ liệu đã lộ trước đó được xử lý riêng theo chính sách lưu trữ và incident.

Lưu ý việc tìm kiếm canary không xuất hiện ở một hệ thống **không chứng minh tuyệt đối** rằng mọi đường dữ liệu đều an toàn. Cần kết hợp review cấu hình, instrumentation, thư viện bên thứ ba và kiểm thử hồi quy cho mỗi thay đổi lớn.

## 11. Khi phát hiện secret đã lọt vào observability

Ví dụ: ứng dụng `checkout` vô tình log `Authorization`, log collector đã chuyển tới backend và một dashboard cho phép đọc raw message.

Quy trình xử lý theo mức độ ảnh hưởng của tổ chức:

1. **Khoanh vùng và giảm phát tán:** tắt điểm log/trace gây lộ, hạn chế quyền xem truy vấn và kênh chia sẻ; tránh sao chép thêm dữ liệu nhạy cảm vào ticket hoặc chat.
2. **Xác định loại và phạm vi dữ liệu:** token nào, trường nào, namespace/service nào, khoảng thời gian nào, nơi nào đã nhận (stdout, log backend, trace, metric remote write, alert notification, export, backup).
3. **Thu hồi/luân chuyển credential bị lộ:** vô hiệu hóa token, đổi password hoặc thu hồi session nếu phù hợp. Chỉ xóa bản ghi không khiến secret đã bị biết trở lại an toàn.
4. **Khắc phục nguồn phát:** sửa instrumentation, logger, exception handler và kiểm thử với giá trị giả; thêm lớp lọc bổ sung ở collector nếu cần.
5. **Xử lý dữ liệu đã lưu:** theo chính sách retention, quy trình xóa có kiểm soát và khả năng của từng backend/backup; không hứa xóa toàn bộ nếu còn bản sao ngoài hệ thống quản lý.
6. **Rà soát truy cập và sự kiện liên quan:** audit ai đã truy vấn, export hoặc chia sẻ; đánh giá tác động và thực hiện quy trình báo cáo sự cố dữ liệu của tổ chức.
7. **Xác minh và ngăn tái diễn:** dùng canary giả qua các nhánh request thành công/thất bại, kiểm tra quyền đọc và thêm kiểm soát vào review release.

Khi thực hiện thay đổi cho production, vẫn phải giữ khả năng chẩn đoán: sau sửa lỗi, hãy xác nhận log còn `error_code`, metric còn tỷ lệ lỗi/latency và trace còn span cần thiết, nhưng đã loại bỏ dữ liệu bí mật.

## 12. Tình huống thực tế: một lỗi dẫn đến ba nơi lộ dữ liệu

Giả sử ứng dụng `checkout` nhận request `POST /orders` và bản phát hành `1.8.3` bật debug logging quá rộng:

1. Logger in `request.headers`, làm **log** chứa token.
2. Middleware tạo metric `http_requests_total{customer_email="..."}`, làm **metric** lưu email trong label.
3. Instrumentation gắn toàn bộ `url.full` với query string chứa mã phiên, làm **trace** mang dữ liệu nhạy cảm.

Đồng thời, dashboard lỗi hiển thị raw log và alert template sao chép nguyên message. Dù một Collector có xóa `http.request.header.authorization` trên span, thông tin đã lộ ở **stdout/log body**, ở **metric label** và ở **alert** vẫn tồn tại.

Để sửa đúng nguyên nhân:

- **Ứng dụng:** bỏ log headers/body, tạo `error_code` và route chuẩn hóa; metric labels chỉ lấy từ tập giá trị hữu hạn; trace không thu thập `url.full` chứa query nhạy cảm.
- **Collector/ingestion:** thêm kiểm soát tương ứng cho từng signal, kiểm tra log body và span events, không chỉ danh sách span attributes.
- **Kubernetes:** rà soát quyền đọc Pod logs, ServiceAccount, endpoint telemetry và network paths.
- **Backend/giao diện:** giới hạn truy vấn raw log, phân quyền theo tenant/namespace, sửa alert template và đường chia sẻ.
- **Incident:** thu hồi token đã lộ, xác định bản sao có thể tồn tại và đánh giá truy cập quá khứ.

Sau khi sửa, vẫn cần đo được tỷ lệ lỗi checkout, p95 latency, tình trạng Pod sau rollout và trace của request lỗi để phục vụ mục tiêu vận hành an toàn. Bảo vệ dữ liệu và khả năng quan sát phải được thiết kế cùng nhau.

## 13. Checklist trước khi đưa observability lên production

| Câu hỏi xác minh | Kết quả mong đợi |
| --- | --- |
| Logger có in header, body, secret, env hoặc raw exception không? | Không; chỉ ghi trường chẩn đoán được kiểm soát |
| Metric labels có dữ liệu nhận từ người dùng hoặc ID duy nhất không? | Không; dùng route template, nhóm trạng thái hữu hạn |
| Span attributes/events/baggage có password, token, payload, query nhạy cảm không? | Không; giới hạn trường từ instrumentation |
| Collector có lọc đúng tín hiệu và không nhầm log body với attributes không? | Có kiểm tra cụ thể cho logs, traces, metrics và version đang chạy |
| Giao thức telemetry và endpoint metrics có được bảo vệ không? | TLS/auth và NetworkPolicy/ingress phù hợp topology |
| Collector có quyền đọc Secret ngoài nhu cầu thực tế không? | Không; RBAC tối thiểu cho metadata cần thiết |
| Query backend có enforce tenant/namespace ở tầng dữ liệu không? | Có; không phụ thuộc riêng vào dashboard dropdown |
| Alert, export, snapshot, screenshot có nguy cơ lộ dữ liệu không? | Có quy định và kiểm thử quyền chia sẻ |
| Khi secret bị lộ, có thể tìm vị trí phát tán và thu hồi không? | Có runbook, audit, rotation và retention policy |
| Sau loại bỏ dữ liệu nhạy cảm, còn đủ tín hiệu xử lý sự cố không? | Còn metric SLI, log error code và trace tương quan được |

**Ghi nhớ:** Đối với Kubernetes, quan sát tốt giúp vận hành Deployment và Pod theo desired state, nhưng hệ thống giám sát không nên trở thành kho dữ liệu bí mật thứ hai. Bảo vệ phải bắt đầu từ **ứng dụng và schema telemetry**, tiếp tục qua **Collector, mạng, RBAC, backend**, rồi đến **dashboard, alert và thao tác chia sẻ**. Quy trình ứng cứu cần tính đến cả dữ liệu đã được nhân bản trước khi phát hiện lỗi.
