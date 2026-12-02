# Bảo vệ dữ liệu nhạy cảm trong log, metric và thông tin chẩn đoán

Observability giúp đội vận hành hiểu hệ thống đang hoạt động thế nào qua log, metric, trace, Kubernetes Events và dữ liệu chẩn đoán. Những dữ liệu này thường được thu thập tập trung, lưu lâu hơn vòng đời Pod và được chia sẻ giữa nhiều nhóm. Nếu ứng dụng ghi nhầm token, mật khẩu, session cookie hoặc dữ liệu cá nhân vào telemetry, một lỗi nhỏ trong logging có thể trở thành sự cố lộ dữ liệu trên toàn nền tảng quan sát.

Bảo vệ telemetry cần bắt đầu từ lúc tạo dữ liệu. Không nên ghi toàn bộ request/response rồi hy vọng hệ thống downstream sẽ xóa mọi trường nhạy cảm. Dữ liệu có thể đã đi qua stdout, node log file, agent, queue, collector, exporter, index, trace backend, backup và bản tải xuống hỗ trợ trước khi bộ lọc cuối cùng chạy.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, workload được triển khai và thay thế liên tục trên cluster. Log và metric giúp theo dõi rollout, scheduling, self-healing và sự cố, nhưng chúng cũng có thể tiết lộ cấu hình, danh tính, topology và thông tin người dùng. Bài này trình bày cách giảm thiểu dữ liệu ngay tại nguồn, làm sạch log/metric/trace, giới hạn quyền truy cập và quản lý vòng đời dữ liệu chẩn đoán.

## 1. Vì sao telemetry có thể trở thành nguồn rò rỉ dữ liệu?

Telemetry thường được gửi ra khỏi Pod để có thể truy vấn sau khi Pod bị xóa. Một dòng log có thể đi qua nhiều thành phần:

~~~mermaid
flowchart LR
    A["Application / container"] --> B["stdout / stderr"]
    B --> C["Node log files"]
    C --> D["Agent / Collector"]
    D --> E["Queue / buffer"]
    E --> F["Log or trace backend"]
    F --> G["Index, dashboard, alert"]
    F --> H["Archive / backup / export"]
    G --> I["Operators and support teams"]
    H --> J["Diagnostic bundle / external share"]
~~~

Một giá trị nhạy cảm được ghi ở bước đầu có thể xuất hiện trong nhiều bản sao. Xóa một bản ghi khỏi dashboard không đồng nghĩa đã xóa dữ liệu trong queue, archive, backup hoặc bản export mà người dùng đã tải xuống.

### Những dữ liệu thường bị ghi nhầm

- Authorization header, cookie, session ID, bearer token và API key.
- Mật khẩu database, connection string, private key và credential trong environment.
- Email, số điện thoại, địa chỉ, tên người dùng hoặc ID khách hàng.
- Nội dung request/response, biểu mẫu, file tải lên và payload message.
- Dữ liệu thanh toán, tài chính hoặc thông tin nghiệp vụ nhạy cảm.
- SQL có chứa literal value, query parameter hoặc dữ liệu do người dùng nhập.
- URL đầy đủ có query string chứa token, email hoặc mã xác thực.
- Đường dẫn file, tên bucket, tên tenant, hostname nội bộ và topology hạ tầng.
- Stack trace hoặc exception message chứa giá trị cấu hình và dữ liệu đầu vào.

Không phải mọi identifier đều là bí mật, nhưng identifier ổn định có thể liên kết nhiều hoạt động của một người hoặc một tenant. Cần phân loại theo khả năng nhận diện, khả năng liên kết và hậu quả khi bị lộ.

## 2. Phân loại dữ liệu trước khi quyết định ghi

Một chính sách telemetry nên xác định trường nào được phép ghi, trường nào phải biến đổi và trường nào không được thu thập.

| Nhóm dữ liệu | Ví dụ | Cách xử lý mặc định |
|---|---|---|
| Vận hành không nhạy cảm | Tên service, version, namespace, HTTP status class | Có thể ghi theo schema đã duyệt |
| Định danh kỹ thuật | Pod UID, trace ID, request ID, node name | Chỉ ghi khi cần điều tra; giới hạn quyền và retention |
| Dữ liệu cá nhân | Email, số điện thoại, địa chỉ, tên | Bỏ khỏi telemetry hoặc thay bằng token |
| Bí mật xác thực | Password, API key, cookie, bearer token, private key | Không ghi; nếu xuất hiện phải redaction và xử lý như sự cố |
| Nội dung nghiệp vụ | Nội dung đơn hàng, thanh toán, message payload | Chỉ ghi metadata tối thiểu, không ghi payload mặc định |
| Dữ liệu hạ tầng nhạy cảm | Internal IP, hostname, database name, cloud resource ID | Chỉ ghi trong phạm vi cần thiết, giới hạn người xem |
| Dữ liệu chẩn đoán sâu | Heap dump, core dump, environment dump, packet capture | Thu thập theo phê duyệt, lưu riêng và có thời hạn ngắn |

### Nguyên tắc data minimization

Trước khi thêm một trường vào log hoặc trace, hãy hỏi:

1. Trường này giúp trả lời câu hỏi vận hành cụ thể nào?
2. Có thể dùng trạng thái, mã lỗi hoặc loại sự kiện thay cho giá trị gốc không?
3. Có cần giữ giá trị qua nhiều request hoặc nhiều ngày không?
4. Ai cần truy cập và trong bao lâu?
5. Nếu trường này bị lộ, người ngoài có thể nhận diện người dùng, lấy credential hay suy ra topology không?

Nếu không có mục đích vận hành rõ ràng, không thu thập trường đó. Thu thập ít dữ liệu ngay từ đầu thường an toàn và rẻ hơn việc làm sạch sau khi dữ liệu đã nhân bản.

## 3. Thiết kế structured logging an toàn

Structured logging lưu log theo trường có tên và kiểu dữ liệu rõ ràng, thường ở dạng JSON. Điều này giúp lọc, thống kê và áp dụng policy theo từng trường.

Ví dụ log vận hành phù hợp:

~~~json
{
  "timestamp": "2026-12-02T10:15:30Z",
  "severity": "INFO",
  "service.name": "orders-api",
  "service.version": "2.4.1",
  "deployment.environment": "production",
  "event.name": "order.accepted",
  "http.request.method": "POST",
  "http.route": "/v1/orders",
  "http.response.status_code": 202,
  "duration_ms": 42,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-7c1f..."
}
~~~

Ví dụ này ghi route template, status, thời gian và correlation identifiers để điều tra request. Nó không ghi raw body, authorization header, cookie hoặc thông tin thanh toán.

### Ghi route template thay vì URL đầy đủ

Không nên ghi URL đầy đủ một cách mặc định:

~~~text
/reset-password?email=person@example.com&token=secret-value
~~~

Hãy ghi route template và các thuộc tính không nhạy cảm:

~~~json
{
  "http.route": "/reset-password",
  "http.request.method": "POST",
  "http.response.status_code": 204
}
~~~

Query string có thể chứa access token, email, mã reset password hoặc dữ liệu tìm kiếm. Nếu cần chẩn đoán một tham số, chỉ ghi tên tham số hoặc giá trị đã được chuẩn hóa và cho phép rõ ràng.

### Không ghi toàn bộ request và response body

Các middleware debug thường có thể ghi headers, body hoặc form data. Không bật middleware đó trên production nếu chưa có allowlist trường. Nếu cần log một phần payload:

- Chỉ chọn trường có mục đích vận hành cụ thể.
- Loại bỏ credential, thông tin cá nhân và dữ liệu nghiệp vụ không cần thiết.
- Giới hạn kích thước và kiểu dữ liệu.
- Tránh ghi file tải lên, nội dung message và dữ liệu thanh toán.
- Dùng mã lỗi và trạng thái xử lý thay cho payload gốc.

### Dùng mã lỗi ổn định

Không đưa nguyên văn exception hoặc input vào metric/log message nếu nội dung có thể chứa bí mật. Dùng mã lỗi ổn định và lưu stack trace đã được làm sạch trong phạm vi truy cập hạn chế.

Ví dụ:

~~~json
{
  "severity": "ERROR",
  "event.name": "dependency.request_failed",
  "error.type": "DatabaseUnavailable",
  "error.code": "DB_CONNECT_TIMEOUT",
  "dependency.name": "orders-db",
  "retryable": true
}
~~~

Exception chi tiết có thể được ghi riêng sau khi đã loại bỏ connection string, SQL parameter, file path nhạy cảm và nội dung payload.

## 4. Redaction, masking, tokenization và hashing

Các kỹ thuật biến đổi dữ liệu có mục tiêu khác nhau. Chọn sai kỹ thuật có thể làm mất khả năng điều tra hoặc tạo cảm giác an toàn giả.

| Kỹ thuật | Kết quả | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Redaction | Xóa trường hoặc thay bằng [REDACTED] | Credential, cookie, private key | Không thể truy vấn giá trị đã xóa |
| Masking | Chỉ giữ một phần, ví dụ xxxx1234 | Hỗ trợ nhận diện hạn chế | Phần còn lại vẫn có thể nhận diện trong tập dữ liệu nhỏ |
| Tokenization | Thay giá trị bằng token tra cứu qua vault | Cần liên kết sự kiện nhưng không muốn lưu giá trị gốc | Vault trở thành tài sản nhạy cảm và cần kiểm soát riêng |
| Hashing | Biến đổi một chiều thành digest | So sánh hoặc phát hiện giá trị trùng trong một số trường hợp | Giá trị entropy thấp có thể bị dò ngược bằng dictionary |
| HMAC | Hash có khóa bí mật | Tạo định danh giả ổn định trong một phạm vi | Lộ khóa làm tăng khả năng liên kết/giả mạo; cần quản lý rotation |

### Redaction ở nguồn

Redaction nên xảy ra trước khi dữ liệu rời khỏi ứng dụng hoặc trước khi log được ghi ra stdout/stderr. Bộ lọc ở Collector là lớp bảo vệ bổ sung, không phải lớp duy nhất.

Một ví dụ hàm làm sạch cấu trúc log:

~~~python
SENSITIVE_FIELDS = {
    "password",
    "authorization",
    "cookie",
    "set-cookie",
    "access_token",
    "refresh_token",
    "api_key",
    "client_secret",
    "private_key",
}

def sanitize(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if key.lower() in SENSITIVE_FIELDS:
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = sanitize(item)
        return cleaned
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value
~~~

Đây là ví dụ minh họa cho dữ liệu có cấu trúc. Trong ứng dụng thực tế, cần xử lý alias và cấu trúc lồng nhau, header viết hoa/thường, query string, URL, connection string, exception và payload dạng text. Không thể bảo đảm an toàn chỉ bằng một danh sách tên field hoặc regex.

### Không dùng masking như bảo vệ credential

Với password, token và private key, không nên ghi một phần giá trị. Hãy loại bỏ toàn bộ. Masking phù hợp hơn với một số identifier nghiệp vụ khi người vận hành cần nhận diện hạn chế, ví dụ bốn chữ số cuối của mã tham chiếu không mang tính xác thực.

### Hash identifier có thể vẫn nhận diện được

Email, số điện thoại và ID có không gian giá trị nhỏ hoặc dễ đoán có thể bị dò bằng cách hash danh sách ứng viên rồi so sánh. Nếu cần định danh giả ổn định để liên kết log, cân nhắc HMAC với khóa bí mật được quản lý riêng, phạm vi theo tenant hoặc mục đích và có kế hoạch rotation.

Không đưa HMAC key vào cùng log hoặc cùng hệ thống telemetry. Khi xoay key, cần quyết định có chấp nhận việc identifier mới không còn liên kết với identifier cũ hay dùng một quy trình migration được kiểm soát.

## 5. Bảo vệ metric và tránh cardinality cao

Metric thường được lưu theo chuỗi thời gian. Mỗi tổ hợp tên metric và label values có thể tạo một time series riêng. Gắn dữ liệu người dùng hoặc identifier duy nhất vào label vừa làm tăng cardinality, vừa đưa dữ liệu nhạy cảm vào hệ thống truy vấn rộng.

### Label không nên chứa giá trị định danh từng request

Không nên:

~~~prometheus
http_requests_total{user_id="customer-92831",email="person@example.com",request_id="req-abc123"} 1
~~~

Nên:

~~~prometheus
http_requests_total{service="orders-api",method="POST",route="/v1/orders",status_class="2xx"} 1
~~~

Các label phù hợp thường là tập giá trị nhỏ và có giới hạn:

- Service hoặc workload name.
- HTTP method.
- Route template thay vì URL thực.
- Status class hoặc mã lỗi ổn định.
- Dependency name nằm trong allowlist.
- Region hoặc cluster theo danh mục kiểm soát.

Tránh label chứa email, user ID, session ID, request ID, trace ID, raw URL, SQL query, exception message hoặc bất kỳ giá trị nào gần như duy nhất theo mỗi request.

### Cardinality có thể gây sự cố vận hành

Nếu metric có 5 method, 20 route, 6 status class và 4 region, số tổ hợp tối đa là:

~~~text
5 x 20 x 6 x 4 = 2,400 time series
~~~

Nếu thêm user_id với hàng triệu giá trị, cardinality có thể tăng theo số người dùng và làm tăng RAM, CPU, storage, thời gian query và chi phí. Giá trị đó còn tạo thêm bản sao dữ liệu cá nhân trong backend metric.

### Histogram và bucket

Histogram phù hợp để đo phân phối latency mà không cần ghi từng request ID. Chọn bucket theo SLO và hành vi ứng dụng; tránh tạo label động hoặc bucket không giới hạn.

Exemplar có thể gắn trace ID vào một mẫu metric để điều hướng từ metric sang trace. Trace ID thường là identifier kỹ thuật, nhưng trace có thể chứa thuộc tính nhạy cảm. Exemplar cần tuân theo cùng chính sách truy cập và retention của trace backend.

## 6. Bảo vệ distributed trace và context propagation

Trace giúp theo dõi một request qua nhiều service. Span attributes và span events có thể chứa URL, header, database statement, exception và message metadata. Auto-instrumentation có thể thu thập nhiều thuộc tính hơn người triển khai dự kiến.

### Chỉ đưa thuộc tính cần thiết vào span

Thuộc tính thường hữu ích:

- service.name, service.version, deployment.environment.
- HTTP method, route template và response status.
- Dependency/service name đã được chuẩn hóa.
- Error type hoặc error code.
- Thời lượng và trạng thái retry.

Không đưa vào span:

- Authorization header, cookie, token và password.
- Request/response body đầy đủ.
- SQL bind parameters hoặc query chứa literal nhạy cảm.
- Email, số điện thoại hoặc dữ liệu cá nhân nếu không cần.
- Raw URL có query string.
- Nội dung message hoặc file tải lên.

### Baggage cần được kiểm soát

OpenTelemetry baggage có thể được truyền qua nhiều service bằng context propagation. Một giá trị được thêm vào baggage có thể xuất hiện ở nhiều span hoặc được gửi tới dependency bên ngoài. Không dùng baggage để mang credential, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm.

Chỉ propagate các trường allowlist, có giới hạn kích thước và mục đích. Không sao chép toàn bộ HTTP headers vào baggage.

### Sampling không thay thế redaction

Head sampling hoặc tail sampling chỉ quyết định trace nào được giữ. Một trace bị chọn vẫn có thể chứa bí mật. Redaction cần xảy ra trước export hoặc trước nơi lưu trữ; sampling không phải biện pháp xóa dữ liệu nhạy cảm.

### Ví dụ pipeline OpenTelemetry

Một Collector pipeline có thể dùng processor để xóa attribute đã biết trước khi export. Cấu hình cụ thể phụ thuộc phiên bản Collector và tên attribute từ instrumentation:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp/backend]
~~~

Đây là minh họa cho processor attributes; cần xác nhận đúng key thực tế và schema telemetry đang được phát. Không phải mọi instrumentation đều dùng cùng tên attribute hoặc biểu diễn header theo cùng kiểu. Cấu hình xóa ở Collector nên là lớp phòng vệ bổ sung bên cạnh việc không tạo attribute nhạy cảm ở ứng dụng.

## 7. Kubernetes Logs, Events và Audit Logs

Trong Kubernetes, telemetry không chỉ đến từ ứng dụng.

### Container logs

Container runtime thường thu stdout/stderr và kubelet quản lý log file trên node. Agent dạng DaemonSet có thể đọc các file đó rồi chuyển tới backend tập trung. Vì vậy:

- Không ghi Secret hoặc raw payload ra stdout/stderr.
- Giới hạn quyền đọc log file trên node.
- Cấu hình rotation để tránh log tồn tại vô hạn trên node.
- Bảo vệ đường truyền từ agent tới backend.
- Không mount host log directory vào workload không tin cậy.

### Kubernetes Events

Events hỗ trợ chẩn đoán scheduling, image pull, probe, eviction và controller. Message của Event có thể chứa tên tài nguyên, image, node hoặc thông tin lỗi. Không nên giả định Event luôn vô hại; giới hạn quyền đọc và retention phù hợp.

### API audit logs

Audit log ghi lại ai gọi Kubernetes API, thao tác gì, trên resource nào và kết quả ra sao. Đây là nguồn quan trọng để điều tra thay đổi RBAC, Secret, Pod và workload.

Audit policy có nhiều mức ghi, ví dụ:

- None: không ghi event phù hợp với rule.
- Metadata: ghi metadata request, không ghi request/response body.
- Request: ghi request body.
- RequestResponse: ghi cả request và response body.

Không dùng Request hoặc RequestResponse một cách rộng rãi cho mọi resource. Request/response của Secret hoặc tài nguyên chứa credential có thể làm lộ dữ liệu vào audit backend. Ưu tiên Metadata cho resource nhạy cảm, và chỉ ghi body khi có nhu cầu đã đánh giá cùng cơ chế bảo vệ tương ứng.

Audit log cần được chuyển tới nơi mà workload thông thường không thể sửa hoặc xóa. Quyền đọc audit cũng cần hạn chế vì log có thể tiết lộ tên user, IP, namespace, resource và hành vi quản trị.

### Tránh export toàn bộ object YAML khi chẩn đoán

Lệnh kubectl get secret -o yaml trả về dữ liệu Secret đã mã hóa base64, không phải mã hóa bảo mật. Không đưa output này vào ticket, chat hoặc diagnostic bundle. Với Pod/Deployment, YAML có thể tiết lộ environment, internal endpoint, tên Secret, volume và cấu hình bảo mật; hãy lọc trường cần thiết trước khi chia sẻ.

## 8. Thiết kế diagnostic bundle an toàn

Diagnostic bundle là gói dữ liệu được thu thập để hỗ trợ điều tra hoặc gửi cho nhóm khác. Gói này có thể gồm log, manifest, Events, metrics snapshot, thread dump, heap dump, core dump và cấu hình.

### Allowlist dữ liệu

Ưu tiên thu thập:

- Thời điểm, cluster/namespace và tên workload đã chuẩn hóa.
- Pod status, restart count, reason và owner reference.
- Image name/digest và version.
- Resource requests/limits, probe và scheduling condition.
- Event reason/message đã rà soát.
- Log đã redaction trong khoảng thời gian cần thiết.
- Metrics tổng hợp theo service/route/status class.
- Trace ID hoặc request ID đã được kiểm soát khi cần truy vết.

Không thu thập mặc định:

- Toàn bộ Secret object hoặc environment dump.
- Token, cookie, private key, kubeconfig và cloud credential.
- Toàn bộ request/response body.
- Heap/core dump không có phê duyệt.
- Packet capture đầy đủ trên mạng production.
- Database dump hoặc volume snapshot chứa dữ liệu người dùng.

### Kiểm tra trước khi chia sẻ

1. Xác định người nhận và mục đích hỗ trợ.
2. Chỉ lấy khoảng thời gian và workload liên quan.
3. Redact credential, PII và payload không cần thiết.
4. Kiểm tra cả file nén, tên file, metadata và nội dung nhúng.
5. Mã hóa gói dữ liệu và truyền qua kênh được phê duyệt.
6. Đặt thời hạn truy cập và tự động xóa khi hết hạn.
7. Ghi audit ai tạo, tải xuống và chia sẻ bundle.

Một file nén không trở nên an toàn chỉ vì được đặt mật khẩu. Cần bảo vệ khóa truyền riêng, giới hạn người nhận và tránh lưu cùng bundle trong một vị trí có thể truy cập rộng.

### Heap dump và core dump

Dump có thể chứa password, token, session, dữ liệu request và nội dung cache trong RAM. Chỉ thu thập khi cần cho một câu hỏi chẩn đoán cụ thể. Lưu ở vùng riêng có mã hóa, quyền hạn chế và retention ngắn; không gửi qua kênh chat hoặc ticket thông thường.

## 9. Quyền truy cập telemetry

Telemetry thường tập trung nhiều service và tenant. Quyền truy cập cần theo nguyên tắc least privilege.

### Phân tách vai trò

| Vai trò | Quyền phù hợp |
|---|---|
| Developer của service | Xem log/trace đã làm sạch của service và môi trường được cấp |
| On-call/SRE | Truy cập telemetry cần thiết cho vận hành, có audit |
| Security/incident response | Truy cập audit và dữ liệu điều tra theo quy trình |
| Support bên ngoài | Chỉ xem diagnostic bundle đã được duyệt và có thời hạn |
| Telemetry platform admin | Quản trị backend; không mặc nhiên cần quyền xem mọi payload |

Không dùng một tài khoản chia sẻ cho toàn đội. Dùng SSO, MFA, RBAC theo tenant/service/environment và audit truy vấn/export.

### Tenant isolation

Nếu nhiều team hoặc khách hàng dùng chung observability backend, phải kiểm tra tenant boundary ở:

- Ingestion endpoint và credential gửi telemetry.
- Label/attribute dùng để định tuyến tenant.
- Query API, dashboard và alert rule.
- Export, archive và backup.
- Admin/debug endpoint.

Không tin một label tenant_id do workload tự khai báo nếu bất kỳ workload nào cũng có thể giả mạo label của tenant khác. Tenant identity nên được xác thực ở gateway/collector hoặc gắn từ metadata đáng tin cậy.

### Break-glass access

Truy cập khẩn cấp vào dữ liệu nhạy cảm cần:

- Lý do và incident ID.
- Người phê duyệt hoặc cơ chế phê duyệt theo chính sách.
- Thời hạn tự hết quyền.
- Audit đầy đủ thao tác truy vấn và export.
- Rà soát sau sự cố.

Không bật debug access vĩnh viễn để thuận tiện điều tra.

## 10. Retention, encryption và vòng đời dữ liệu

Mỗi loại telemetry cần retention theo mục đích:

- Log vận hành có thể giữ trong khoảng thời gian cần cho troubleshooting và audit.
- Metric tổng hợp với label cardinality thấp có thể giữ lâu hơn raw event vì không cần lưu identifier theo từng request.
- Trace có thể giữ ngắn hơn log nếu volume lớn hoặc chứa nhiều context.
- Diagnostic bundle và dump thường cần retention rất ngắn.
- Audit log có thể có yêu cầu lưu lâu hơn theo chính sách tổ chức.

Không dùng một TTL chung cho mọi dữ liệu. Cần phân biệt hot storage, archive, backup, replica, export và bản tải xuống cục bộ.

### Encryption

- TLS hoặc mTLS cho đường truyền ứng dụng, agent, collector và backend.
- Encryption at rest cho index, object storage, queue và backup.
- Quản lý encryption key riêng với quyền workload runtime.
- Rotation key và credential theo lịch hoặc khi có sự cố.
- Giới hạn quyền decrypt/export.

Encryption bảo vệ dữ liệu khi lưu hoặc truyền, nhưng người có quyền đọc sau khi giải mã vẫn có thể xem dữ liệu. Vì vậy encryption không thay thế redaction, access control hoặc data minimization.

### Xóa dữ liệu và bản sao

Khi cần xóa một trường hoặc bản ghi, phải biết dữ liệu đã được sao chép đến đâu:

- Collector queue và retry buffer.
- Backend index và object storage.
- Replica và archive.
- Backup snapshot.
- Diagnostic bundle đã export.
- Cache, dashboard snapshot hoặc báo cáo.

Một số hệ thống không hỗ trợ xóa ngay khỏi backup bất biến; khi đó cần tài liệu hóa thời hạn backup hết vòng đời và giới hạn quyền truy cập trong thời gian chờ. Không tuyên bố dữ liệu đã bị xóa hoàn toàn nếu còn bản sao theo retention.

## 11. Debug tạm thời mà không làm lộ dữ liệu

Khi sự cố khó tái hiện, đội phát triển có thể muốn bật debug logging hoặc thu thập request mẫu. Đây là lúc nguy cơ lộ dữ liệu tăng cao.

Một quy trình debug có kiểm soát:

1. Xác định câu hỏi cần trả lời, ví dụ vì sao một dependency trả 403.
2. Tăng log level cho một service hoặc một khoảng thời gian ngắn.
3. Chỉ ghi error code, route template, dependency name và trace ID.
4. Không bật body/header dump trên toàn traffic.
5. Nếu cần một request mẫu, dùng dữ liệu synthetic hoặc đã ẩn danh.
6. Giới hạn sampling, thời gian và người có quyền truy cập.
7. Tự động khôi phục log level sau thời hạn.
8. Rà soát dữ liệu đã thu thập và xóa theo chính sách.

Nếu cần tái hiện request, tạo payload giả có cùng cấu trúc và đặc tính kích thước nhưng không dùng dữ liệu thật. Điều này giúp kiểm tra lỗi parser, timeout hoặc scheduling mà không sao chép dữ liệu người dùng sang môi trường debug.

## 12. Phát hiện và xử lý khi telemetry đã chứa dữ liệu nhạy cảm

Khi phát hiện token, password hoặc PII trong log, cần coi đây là một sự cố dữ liệu cho đến khi xác minh được phạm vi.

### Các bước xử lý

1. Xác định loại dữ liệu, service, thời gian và nơi phát sinh.
2. Ngăn phát sinh thêm bằng cách sửa logging/instrumentation hoặc tắt pipeline gây lộ.
3. Xác định mọi nơi dữ liệu đã được chuyển tới: node, collector, queue, backend, archive, backup và export.
4. Với credential có thể sử dụng, revoke/rotate ở hệ thống cấp phát tương ứng.
5. Hạn chế quyền truy cập log/index liên quan trong khi điều tra.
6. Xóa hoặc quarantine dữ liệu theo khả năng và chính sách retention.
7. Kiểm tra audit truy vấn/export để xác định ai đã truy cập.
8. Kiểm thử lại redaction và bổ sung regression test.
9. Ghi nhận nguyên nhân gốc và cập nhật schema/policy logging.

### Không chỉ xóa dòng log khỏi dashboard

Nếu token đã được ghi vào stdout, agent có thể đã chuyển nó tới backend và archive. Xóa một index không vô hiệu hóa token. Cần revoke credential trước, sau đó xử lý các bản sao telemetry theo thứ tự ưu tiên và khả năng của từng hệ thống.

### Phân biệt redaction và rotation

- Redaction ngăn dữ liệu tiếp tục được lưu hoặc hiển thị.
- Rotation/revocation làm credential cũ không còn sử dụng được.
- Deletion/quarantine xử lý bản sao đã tồn tại.

Ba việc này giải quyết ba phần khác nhau của sự cố và có thể đều cần thiết.

## 13. Kiểm thử chính sách telemetry

Chính sách chỉ có giá trị khi được kiểm tra tự động và liên tục.

### Unit test cho logger

Tạo input có trường nhạy cảm giả và xác nhận output không chứa giá trị gốc:

~~~python
SENSITIVE_FIELDS = {
    "password",
    "authorization",
    "cookie",
    "set-cookie",
    "access_token",
    "refresh_token",
    "api_key",
    "client_secret",
    "private_key",
}

def sanitize(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if key.lower() in SENSITIVE_FIELDS:
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = sanitize(item)
        return cleaned
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value

def test_logger_redacts_credentials():
    event = {
        "event": "login.failed",
        "email": "person@example.test",
        "authorization": "Bearer test-secret",
        "reason": "invalid_password",
    }
    safe = sanitize(event)
    rendered = str(safe)

    assert "test-secret" not in rendered
    assert "person@example.test" not in rendered
    assert safe["authorization"] == "[REDACTED]"
~~~

Đây là ví dụ kiểm tra các key đã biết. Cần thêm test cho nested object, header casing, URL query, exception, SQL parameters và payload bất thường.

### Kiểm tra metric schema

- Từ chối label có tên user_id, email, request_id, session_id.
- Giới hạn tập giá trị label theo allowlist.
- Đặt cardinality budget cho metric quan trọng.
- Alert khi số time series tăng bất thường.
- Kiểm tra metric exporter không serialize toàn bộ request context.

### Kiểm tra trace

- Tạo request với token và cookie giả.
- Kiểm tra span attributes, events, exception và baggage.
- Xác minh Collector không export trường bị cấm.
- Kiểm tra exemplar chỉ tham chiếu trace đã áp dụng policy.
- Kiểm tra auto-instrumentation sau khi nâng version thư viện.

### Kiểm tra diagnostic bundle

Chạy scanner trên bundle trước khi upload:

- Tìm pattern token, private key, password và connection string.
- Phát hiện email/số điện thoại nếu không được phép.
- Kiểm tra file YAML/JSON, log nén và tên file.
- Kiểm tra quyền truy cập, encryption và expiry.

Scanner theo pattern có thể bỏ sót dữ liệu được encode hoặc biến đổi. Cần kết hợp schema allowlist, test và review thủ công cho bundle có độ nhạy cao.

## 14. Ví dụ Kubernetes: log an toàn và quyền truy cập

Một workload nên ghi log ra stdout/stderr theo structured schema, không ghi Secret hoặc environment dump. Pod có thể dùng ServiceAccount riêng và tắt token mount nếu không gọi Kubernetes API:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.1
          env:
            - name: LOG_FORMAT
              value: json
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

Nếu ứng dụng cần Kubernetes API, bật token mount một cách có chủ đích và cấp RBAC tối thiểu. Không cấp quyền đọc Secret chỉ để phục vụ logging.

### Giới hạn quyền đọc log qua Kubernetes RBAC

Quyền get trên pods/log cho phép đọc log của Pod trong phạm vi được cấp. Không cấp quyền này rộng cho mọi người dùng hoặc service account. Ví dụ Role chỉ đọc log Pod trong namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-log-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Binding Role này cho nhóm on-call cần được thực hiện qua quy trình RBAC của tổ chức. Quyền đọc Pod logs không tự động giới hạn nội dung nhạy cảm bên trong log; ứng dụng vẫn phải redaction trước khi ghi.

### Truy vấn log có phạm vi

Ví dụ lấy log gần đây của một workload:

~~~bash
kubectl logs deployment/orders-api -n shop --since=15m
~~~

Chỉ lấy khoảng thời gian và workload cần thiết. Trước khi sao chép output sang ticket hoặc gửi cho bên ngoài, kiểm tra nội dung và loại bỏ trường nhạy cảm. Không dùng lệnh kubectl get secrets -o yaml hoặc dump toàn bộ environment làm bước chẩn đoán mặc định.

## 15. Checklist triển khai telemetry an toàn

| Lớp | Kiểm tra |
|---|---|
| Application | Logger có schema rõ; không log request/response body hoặc credential mặc định |
| Redaction | Có allowlist field và test cho header, URL, exception, nested payload |
| Metrics | Không có PII/request ID trong label; có cardinality budget |
| Traces | Không ghi secret vào attributes/events/baggage; auto-instrumentation được rà soát |
| Kubernetes | Pod logs, Events và audit logs có policy riêng; RBAC đọc log được giới hạn |
| Collector | Có processor lọc bổ sung; pipeline TLS và credential riêng |
| Backend | SSO, RBAC, tenant isolation, audit query/export |
| Retention | TTL theo loại telemetry; backup/archive được tính trong vòng đời |
| Diagnostic bundle | Allowlist, redaction, encryption, người nhận và expiry |
| Incident response | Có quy trình revoke credential, tìm bản sao và xử lý dữ liệu đã lộ |

## 16. Những nhầm lẫn thường gặp

**“Log nội bộ không phải dữ liệu nhạy cảm.”** Log có thể chứa token, PII, SQL, hostname và topology. Việc chỉ nhân viên nội bộ truy cập không loại bỏ rủi ro.

**“Collector sẽ xóa secret nên ứng dụng có thể log mọi thứ.”** Dữ liệu có thể đã được ghi vào node file hoặc buffer trước khi Collector xử lý. Redaction phải bắt đầu tại nguồn.

**“Base64 trong Kubernetes Secret là mã hóa.”** Base64 chỉ là encoding. Cần RBAC, encryption at rest, quản lý key và kiểm soát log/export.

**“Hash email là ẩn danh.”** Email có thể bị dò ngược bằng dictionary. HMAC hoặc tokenization có thể phù hợp hơn, nhưng vẫn là dữ liệu có khả năng liên kết và cần bảo vệ.

**“Metric chỉ có số nên không chứa dữ liệu cá nhân.”** Label values là chuỗi tùy ý; user ID, email hoặc request ID có thể bị đưa vào metric và tạo cardinality cao.

**“Sampling trace loại bỏ dữ liệu nhạy cảm.”** Trace được giữ lại vẫn có thể chứa dữ liệu nhạy cảm. Cần redaction trước export và lưu trữ.

**“Xóa log khỏi dashboard là đã xóa dữ liệu.”** Queue, archive, backup và diagnostic bundle có thể vẫn giữ bản sao.

**“Heap dump chỉ là thông tin kỹ thuật.”** Dump có thể chứa token, password, session và dữ liệu request trong RAM.

## 17. Tự kiểm tra

1. Vì sao cần loại bỏ dữ liệu nhạy cảm trước khi log rời khỏi ứng dụng?
2. Phân biệt redaction, masking, tokenization, hashing và HMAC.
3. Vì sao raw URL và request body không nên được ghi mặc định?
4. Tại sao user_id hoặc request_id không phù hợp làm Prometheus label?
5. Span attributes và baggage có thể lan truyền dữ liệu nhạy cảm qua những thành phần nào?
6. Vì sao trace sampling không thay thế redaction?
7. Audit policy RequestResponse có thể gây rủi ro gì với Kubernetes Secret?
8. Diagnostic bundle nên có allowlist và expiry như thế nào?
9. Khi phát hiện API token trong log, vì sao cần vừa rotate credential vừa xử lý các bản sao telemetry?
10. Hãy thiết kế một test bảo đảm logger không ghi authorization header và email của người dùng.

Bảo vệ dữ liệu nhạy cảm trong observability bắt đầu bằng việc chỉ thu thập thông tin cần thiết, làm sạch tại nguồn và giữ schema telemetry có giới hạn. Kết hợp redaction, metric cardinality control, trace attribute policy, RBAC, tenant isolation, encryption, retention và quy trình xử lý sự cố giúp log, metric và dữ liệu chẩn đoán vẫn hữu ích cho vận hành mà không trở thành một kho lưu trữ bí mật ngoài ý muốn.
