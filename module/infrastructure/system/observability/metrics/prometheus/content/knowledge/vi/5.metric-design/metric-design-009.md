# Tránh dữ liệu nhạy cảm trong nhãn và thông tin mô tả metric

## 1. Vấn đề: metrics có thể vô tình trở thành nơi lưu thông tin nhạy cảm

Một dịch vụ thanh toán muốn theo dõi số HTTP request, tỷ lệ lỗi và độ trễ. Kỹ sư thêm các nhãn `user_email`, `order_id` và `request_path` để “lọc dashboard dễ hơn”. Trong lúc xử lý lỗi, một nhánh mã khác vô tình thêm thông tin xác thực vào chuỗi mô tả metric. Metrics vẫn được scrape bình thường, nhưng dữ liệu không nên xuất hiện đã đi qua **Prometheus**, có thể nằm trong **TSDB**, xuất hiện qua **HTTP API/Grafana**, được ghi sang hệ thống **remote write** hoặc bị chèn vào **cảnh báo**.

Vấn đề ở đây có hai mặt:

1. **Bảo mật và riêng tư:** nhãn, tên metric, văn bản mô tả và metadata có thể làm lộ danh tính, mã truy cập, dữ liệu khách hàng hoặc thông tin nội bộ.
2. **Hiệu năng và tính đúng đắn:** các nhãn thay đổi theo từng request thường tạo **cardinality rất lớn**, tăng chi phí scrape, TSDB, query và khiến dashboard/alerting khó sử dụng.

Bài thuộc chương **Thiết kế metric** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu là thiết kế metric an toàn ngay từ nguồn, hiểu đường lan truyền của dữ liệu nhạy cảm trong hệ sinh thái Prometheus, thực hành chọn nhãn và mô tả phù hợp, kiểm tra điều kiện trước khi phát hành, cũng như ứng phó khi một metric đã bị công bố sai.

Sau bài này, bạn có thể:

- Nhận diện dữ liệu nhạy cảm trong **metric name**, **label name/value**, `HELP`/mô tả, target metadata, exemplars, recording/alerting rules và dashboard.
- Chọn schema nhãn có tập giá trị hữu hạn, phục vụ câu hỏi vận hành mà không chứa dữ liệu nhận diện từng request/người dùng.
- Áp dụng chuẩn hóa `route`, phân nhóm mã lỗi, danh sách cho phép và giới hạn dữ liệu ngay ở instrumentation.
- Giải thích vì sao metric relabeling, PromQL aggregation hoặc xóa label trên dashboard **không đồng nghĩa** dữ liệu đã được loại khỏi toàn bộ hệ thống.
- Xác minh metrics trong lab, thiết kế kiểm soát truy cập và lập thứ tự xử lý khi phát hiện rò rỉ.

## 2. Điểm dữ liệu nhạy cảm có thể xuất hiện

Metrics của Prometheus là dữ liệu cấu trúc. Với chuỗi float thông thường:

~~~text
http_requests_total{service="checkout",route="/checkout",status_class="2xx"} 1240
~~~

Tên metric và toàn bộ labels xác định time series; `1240` là value của một sample. **Label values là chuỗi**, nên nếu đưa thông tin nhận diện hoặc bí mật vào đây, chúng có thể được lưu lại nguyên văn cùng series. Nhưng phạm vi cần kiểm soát **không chỉ có labels**.

| Vị trí | Ví dụ rủi ro | Thiết kế nên dùng |
| --- | --- | --- |
| **Tên metric** | Tên chứa tên khách hàng hoặc mã hồ sơ | Tên mô tả đại lượng ổn định, ví dụ `checkout_requests_total` |
| **Giá trị label** | `email`, IP client, `session_id`, `order_id`, token, URL có query string | Labels tổng hợp có tập giá trị giới hạn như `route` chuẩn hóa, `method`, `status_class` |
| **Tên label** | Tên trường tự sinh từ đầu vào không tin cậy, vô tình chứa dữ liệu nhận diện | Tập tên nhãn cố định trong mã nguồn |
| **`HELP` / description / `UNIT`** | Mô tả chứa ví dụ thực tế, mật khẩu, hostname hoặc thông tin khách hàng | Mô tả chung về đại lượng và đơn vị, không nội suy dữ liệu runtime |
| **Target metadata** | `instance`, `job`, namespace, node, endpoint, discovery labels tiết lộ topology hoặc định danh nội bộ | Chuẩn hóa labels và kiểm soát người có quyền truy cập metrics |
| **Info metrics / resource attributes** | `build_info` hoặc nhãn tài nguyên chứa URL repository nội bộ, thông tin user hoặc connection string | Chỉ công bố những trường đã được cho phép |
| **Exemplars** | Gắn user ID/session/token vào exemplar labels | Chỉ dùng thuộc tính tương quan được phê duyệt, hạn chế quyền truy cập |
| **Rules/alerts** | Annotation template phát tán giá trị nhãn nhạy cảm tới chat/email/on-call | Alert chỉ sử dụng labels vận hành và liên kết runbook không chứa bí mật |
| **Grafana/dashboard** | Variable lấy danh sách email; panel/table hiển thị nhãn gốc; chia sẻ ảnh dashboard | Chỉ sử dụng chiều phân tích an toàn, áp dụng quyền truy cập và quy tắc chia sẻ |

**Không cần một nhãn mang tên `password` mới có rủi ro.** Ví dụ:

~~~text
# MẪU CẤU TRÚC KHÔNG NÊN DÙNG — các giá trị bên dưới là placeholder.
http_requests_total{
  route="/orders/ORDER_ID_PLACEHOLDER",
  customer_email="EMAIL_PLACEHOLDER",
  request_uri="/checkout?token=TOKEN_PLACEHOLDER"
} 1
~~~

Các placeholder ở đây chỉ minh họa vị trí dữ liệu bị đưa nhầm vào nhãn; không sao chép bất kỳ thông tin thật nào vào tài liệu, bài kiểm thử, screenshot hay câu hỏi hỗ trợ.

### 2.1. Phân loại mức độ nhạy cảm

| Nhóm | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| **Bí mật xác thực** | API key, bearer token, mật khẩu, cookie phiên, private key, connection string có credentials | Không bao giờ đưa vào metric name/labels/metadata/mô tả/exemplar |
| **Dữ liệu định danh cá nhân** | Họ tên, email, số điện thoại, địa chỉ, định danh người dùng | Không dùng để phân tách time series |
| **Dữ liệu nghiệp vụ hạn chế** | Mã giao dịch, đơn hàng, khách hàng, thông tin thanh toán, nội dung lỗi chứa payload | Chỉ đo ở mức thống kê đã phê duyệt, không đưa giá trị thô vào telemetry |
| **Dữ liệu kỹ thuật có thể nhạy cảm** | Hostname, IP nội bộ, đường dẫn hệ thống, tên cluster, commit/deployment details | Xét theo chính sách công bố và quyền truy cập; đừng mặc định “nội bộ” là an toàn |
| **Chiều đo tổng hợp phù hợp** | `service`, `environment`, `method` từ tập nhỏ, `route` dạng template, `status_class` | Dùng khi cần thiết và giới hạn tập giá trị |

Sự “an toàn” phụ thuộc vào ngữ cảnh. Ví dụ `tenant` có thể là nhóm doanh nghiệp công khai trong một dịch vụ, nhưng cũng có thể là mã khách hàng riêng tư và có hàng triệu giá trị. Không mặc định tên trường trông bình thường nghĩa là có thể lưu trong Prometheus.

## 3. Theo dấu thông tin nhạy cảm qua kiến trúc Prometheus

~~~mermaid
flowchart LR
    P["Prometheus scraper"] -->|"HTTP GET /metrics"| A["Ứng dụng / exporter"]
    A -->|"Exposition response"| P
    SD["Discovery / relabeling"] --> P
    P -->|"Samples + labels"| DB[("TSDB / WAL / blocks")]
    DB --> Q["PromQL / HTTP API"]
    Q --> G["Grafana dashboards / variables"]
    DB --> R["Recording / alerting rules"]
    R --> AM["Alertmanager"]
    AM --> N["Email / chat / on-call"]
    DB -.->|"Remote write nếu cấu hình"| RW["Backend metrics bên ngoài"]
    DB --> BK["Snapshots / backups"]
~~~

Trường hợp dữ liệu nhạy cảm bị công bố ở `/metrics`:

1. **Ở nguồn:** bất kỳ ai có quyền truy cập endpoint có thể thấy nhãn và phần metadata đã phát; việc drop sau đó trong Prometheus **không sửa được nội dung đang được endpoint phát ra**.
2. **Khi scrape:** dữ liệu đi qua kết nối giữa Prometheus và target. Nếu thiếu kiểm soát truy cập/bảo vệ đường truyền ở môi trường cần bảo mật, điểm này trở thành một bề mặt truy cập.
3. **Khi lưu:** tên metric + labels đi vào danh tính series, samples vào TSDB/WAL và các block dữ liệu. Dữ liệu có thể tiếp tục tồn tại trong thời gian retention, snapshot/backup và hệ thống nhận remote write.
4. **Khi truy vấn:** Prometheus API, Grafana dashboard, dashboard variables, API clients hoặc các công cụ khám phá series có thể trả về nhãn gốc.
5. **Khi thông báo:** quy tắc cảnh báo có thể sao chép labels hoặc annotation chứa giá trị nhạy cảm sang Alertmanager rồi các kênh gửi thông báo.

Do đó, **biện pháp mạnh nhất là ngăn dữ liệu được instrument ngay từ đầu**. Các lớp lọc và phân quyền phía sau giúp phòng thủ bổ sung nhưng không thể coi là thay thế cho việc tạo metric đúng.

### 3.1. Ví dụ “ẩn trên biểu đồ” vẫn chưa giải quyết vấn đề

Giả sử series gốc có nhãn `user_id` và có truy vấn:

~~~promql
# Chỉ hiển thị số request/giây theo service.
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Kết quả **không còn nhãn `user_id`**, nhưng raw series trong TSDB vẫn có thể chứa nó. Người có quyền truy vấn metric nguồn hoặc API metadata vẫn có thể thấy giá trị đã lưu. Một recording rule dùng query tương tự cũng chỉ tạo **series mới đã tổng hợp**, không tự xóa các series gốc.

Tương tự, việc cấu hình Grafana ẩn một cột, đổi legend, bỏ một dashboard variable hoặc chỉ chia sẻ ảnh đã crop không chứng minh dữ liệu đã được xử lý trong Prometheus, Alertmanager hay remote backend.

## 4. Thiết kế labels từ câu hỏi vận hành

### 4.1. Chọn chiều phân tích từ nhu cầu thực

Giả sử đội checkout cần trả lời:

- Lưu lượng tăng hay giảm theo `service` và `environment`?
- Route nào có tỷ lệ lỗi HTTP 5xx cao?
- Độ trễ p95 của một route có bất thường?
- Một phiên bản triển khai có làm tổng tỷ lệ lỗi thay đổi?

Schema phù hợp có thể gồm các nhãn:

| Nhãn | Ví dụ giá trị | Ràng buộc |
| --- | --- | --- |
| `service` | `checkout` | Từ danh mục dịch vụ đã quản lý |
| `environment` | `dev`, `staging`, `production` | Tập giá trị nhỏ, thống nhất |
| `route` | `/checkout`, `/orders/{order_id}`, `other` | **Template route**, không phải URL đầy đủ |
| `method` | `GET`, `POST`, `PUT`, `DELETE`, `OTHER` | Danh sách cho phép |
| `status_class` | `2xx`, `4xx`, `5xx` | Nhóm tình trạng phục vụ mục tiêu SLI |

Những trường **không nên** biến thành labels: `user_id`, `email`, `session_id`, `request_id`, `authorization`, `cookie`, `access_token`, toàn bộ URL query string, raw request body, SQL query có tham số, raw exception message hoặc thông báo lỗi do người dùng nhập.

Với route chứa ID động:

~~~text
Request thực tế:
GET /orders/125789?access_token=TOKEN_PLACEHOLDER

Label route an toàn:
route="/orders/{order_id}", method="GET", status_class="2xx"
~~~

Lý tưởng là lấy route template từ **router của framework** (matched route), bởi chuỗi này mô tả mẫu đường dẫn mà ứng dụng định nghĩa. Không lấy `request.url.path` hay `request.url` rồi chỉ cố xóa dãy chữ số bằng regex, vì ID có thể là UUID, chuỗi Unicode hoặc cấu trúc biến đổi. Khi router không cung cấp template hợp lệ, gán giá trị tổng quát như `other`.

### 4.2. Nhãn an toàn còn phải giới hạn cardinality

Với một tên metric có:

- 5 services.
- 20 instances mỗi service.
- 30 route templates.
- 4 HTTP methods.
- 3 status classes.

Số tổ hợp lý thuyết là **5 × 20 × 30 × 4 × 3 = 36.000 series** nếu mọi tổ hợp thực sự tồn tại. Nếu scrape mỗi 15 giây, toàn bộ số series đó tạo khoảng **144.000 samples/phút** trước khi tính metrics khác, churn và overhead.

Không phải mọi tổ hợp đều xảy ra, nhưng phép nhân này giúp đánh giá schema trước khi triển khai. Thêm `request_id` riêng cho từng request biến một nhãn có tập nhỏ thành nhãn có thể có hàng triệu giá trị. **Cardinality cao vừa gây tốn tài nguyên, vừa khuyến khích lưu các định danh nhạy cảm**. Ngược lại, không phải dữ liệu có cardinality thấp là chắc chắn an toàn: mật khẩu dùng chung chỉ có một giá trị vẫn tuyệt đối không được đưa vào nhãn.

### 4.3. Tránh tạo metric name động

Đừng tự tạo tên metric dựa vào giá trị request hoặc khách hàng, ví dụ `checkout_requests_CUSTOMER_ID_PLACEHOLDER_total`. Điều đó vẫn có thể làm lộ dữ liệu và tạo số lượng metric names tăng không giới hạn, dù không dùng label. Duy trì một tên ổn định như `checkout_requests_total` và các chiều đo được cho phép.

## 5. Viết phần mô tả HELP/UNIT và metadata an toàn

### 5.1. Mô tả phải nói về đại lượng, không nói về phiên làm việc

Exposition text thường có metadata:

~~~text
# HELP checkout_requests_total Total completed checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{service="checkout",route="/checkout",status_class="2xx"} 450
~~~

`HELP` mô tả **ý nghĩa ổn định** của metric và giới hạn đo; `TYPE` mô tả loại metric. Với OpenMetrics, `UNIT` cũng có thể xuất hiện để xác định đơn vị. Chúng không được dùng để lưu thông điệp debug được tạo từ request.

Một mẫu **không nên** viết trong ứng dụng:

~~~python
# KHÔNG NÊN: ghép dữ liệu runtime không tin cậy vào description.
Counter(
    "checkout_requests",
    f"Requests from {customer_email} using {api_token}",
)
~~~

Mẫu an toàn:

~~~python
from prometheus_client import Counter

CHECKOUT_REQUESTS = Counter(
    "checkout_requests",
    "Total completed checkout requests, grouped by route template and status class.",
    ["service", "route", "status_class"],
)
~~~

**Mô tả tốt** nên trả lời: metric đại diện cho gì, khi nào được cập nhật, đơn vị là gì, labels có ý nghĩa tổng hợp nào. Không đưa customer name, hostname bảo mật, URL nội bộ có credentials, exception stack trace, dữ liệu payload hoặc thông tin người đang sử dụng ứng dụng vào description.

### 5.2. Info metrics và target labels cũng cần duyệt

Metric dạng `build_info{version="...",revision="..."} 1` có thể hữu ích, nhưng bất kỳ labels nào như `source_url`, `build_user`, `branch`, `pod`, `node`, `instance` đều cần được đánh giá theo chính sách công bố. Một số thông tin kỹ thuật không phải PII nhưng có thể làm lộ cấu trúc hạ tầng, repository, hệ thống triển khai hoặc tên người vận hành.

Service discovery có thể tạo nhiều nhãn tạm `__meta_*`. Target relabeling nên **chủ động lựa chọn** những nhãn cần chuyển thành nhãn bền vững như `service` hoặc `environment`, thay vì sao chép toàn bộ metadata thành labels của series.

Tránh đặt một secret vào cấu hình static label dưới `static_configs`: secret đó sẽ trở thành label gắn với nhiều series và có thể bị truy vấn từ TSDB.

## 6. Instrumentation an toàn ngay từ nguồn

Ví dụ Python sau mô phỏng một endpoint checkout được instrument. Mã chỉ công bố route **đã chuẩn hóa**, phân nhóm trạng thái và method từ danh sách cho phép. Nó không nhận hoặc lưu email, token, user ID hay raw URL.

~~~python
import time
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "http_server_requests",
    "Total completed HTTP requests, by safe route template, method and status class.",
    ["service", "route", "method", "status_class"],
)

KNOWN_ROUTES = {"/checkout", "/orders/{order_id}", "/health"}
KNOWN_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


def observe_request(route_template: str, method: str, status_code: int) -> None:
    # route_template lấy từ tên route đã match trong router, KHÔNG dùng raw URL.
    route = route_template if route_template in KNOWN_ROUTES else "other"
    safe_method = method if method in KNOWN_METHODS else "OTHER"
    status_class = (
        f"{status_code // 100}xx"
        if 100 <= status_code <= 599
        else "unknown"
    )

    REQUESTS.labels(
        service="checkout",
        route=route,
        method=safe_method,
        status_class=status_class,
    ).inc()


start_http_server(8000, addr="127.0.0.1")  # Chỉ phục vụ lab local.

while True:
    observe_request("/orders/{order_id}", "GET", 200)
    observe_request("/checkout", "POST", 200)
    time.sleep(1)
~~~

Client library Python công bố Counter với tên `http_server_requests_total`. Những series được tạo có nhãn cố định như:

~~~text
http_server_requests_total{
  service="checkout",
  route="/orders/{order_id}",
  method="GET",
  status_class="2xx"
} 10.0
~~~

Đây là **mô tả minh họa nhiều dòng** để dễ đọc; phản hồi text exposition thực tế đặt toàn bộ một sample trên một dòng. Counter tăng 1 mỗi lần hàm `observe_request` được gọi. Trong ứng dụng thật, chỉ gọi sau khi request đã kết thúc và đã biết mã trạng thái.

### 6.1. Danh sách cho phép thay vì danh sách đen

**Danh sách cho phép (allowlist)** có ưu điểm là mọi giá trị ngoài tập an toàn được gom về `other`/`unknown`. Một danh sách đen chỉ chặn email và dãy số có thể bỏ sót UUID, token dạng chuỗi, URI có tham số hoặc mã định danh không theo mẫu dự kiến.

Nếu framework cung cấp route template nhưng template chứa thông tin tùy động do bên thứ ba tạo ra, vẫn phải đánh giá độ tin cậy. Tập route nên được cập nhật có kiểm soát trong quy trình phát triển ứng dụng.

### 6.2. Không dùng mã hóa hoặc hash như cách mặc định để “an toàn hóa” nhãn

Các biến thể sau **chưa giải quyết vấn đề**:

- Hash `email` hoặc `user_id` thành một chuỗi khác rồi dùng làm label: có thể còn khả năng liên kết/đoán ngược và thường **không giảm cardinality**.
- Mã hóa ID rồi đưa ciphertext vào label: vẫn tạo định danh theo người dùng/request, chi phí cao, có nguy cơ lộ qua khóa hoặc kênh phụ.
- Chỉ cắt bớt vài ký tự hoặc che một phần token: không bảo đảm loại bỏ nội dung bí mật hay khả năng xác định danh tính.
- Thay tên nhãn thành `opaque_id` nhưng giữ các giá trị duy nhất: rủi ro riêng tư và cardinality vẫn còn.

Đối với câu hỏi tổng hợp, hãy chuyển sang **nhóm dữ liệu được phép công bố**. Nếu thực sự cần tra cứu theo từng giao dịch, dùng hệ thống log/trace có chính sách truy cập, retention và xử lý dữ liệu tương ứng.

## 7. Relabeling và lọc dữ liệu: phòng thủ bổ sung có giới hạn

### 7.1. Target relabeling

`relabel_configs` chạy trước scrape, giúp quyết định **scrape target nào** và gán nhãn nào. Nếu metadata discovery chứa thông tin không nên trở thành label, chỉ ánh xạ những trường vận hành phù hợp.

Ví dụ phân nhóm target theo môi trường trong cấu hình tĩnh:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]
        labels:
          service: checkout
          environment: staging
~~~

`service` và `environment` ở đây là nhãn do người vận hành kiểm soát. Trong production, khi cần service discovery và relabeling, quy tắc ánh xạ metadata cần được review để tránh đưa labels động/nhạy cảm từ Pod annotations, tags, owner fields hoặc tên tài nguyên vào TSDB.

### 7.2. Metric relabeling để ngăn ingest một họ metric rủi ro

Trong tình huống phát hiện một họ metric có nguy cơ công bố thông tin nhạy cảm, có thể tạm thời **drop toàn bộ họ metric** ở tầng Prometheus ingest:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_unsafe_requests_total"
        action: drop
~~~

Đây là **một job minh họa độc lập**, khi áp dụng thực tế cần ghép quy tắc vào job đang có. Các samples tên `checkout_unsafe_requests_total` sẽ không được ghi vào TSDB theo lần scrape có quy tắc này.

Tuy nhiên, **dữ liệu vẫn được endpoint trả về và Prometheus tải/parse trước khi lọc**. Quy tắc mới **không xóa dữ liệu cũ** trong TSDB, snapshot, backup, Alertmanager hay backend nhận metrics đã gửi. Bước ưu tiên là sửa instrumentation và ngừng công bố metric sai từ nguồn.

### 7.3. Không tùy tiện `labeldrop`

~~~yaml
# Minh họa cú pháp; KHÔNG áp dụng đại trà nếu chưa kiểm tra trùng series.
metric_relabel_configs:
  - regex: "user_id"
    action: labeldrop
~~~

Lệnh có thể bỏ label `user_id` trước ingest, nhưng nếu hàng nghìn series chỉ khác nhau ở label này, chúng có thể trở thành **cùng một bộ nhãn**. Điều đó gây xung đột/dữ liệu không đáng tin cậy thay vì tự động tổng hợp các Counters một cách đúng nghĩa. Một phép bỏ nhãn cũng không xóa giá trị đã nằm ở các hệ thống khác.

Nếu phát hiện metric bị lộ dữ liệu nhạy cảm, **drop toàn bộ metric trong thời gian khắc phục** thường an toàn hơn việc cố “ghép” các series không đồng nhất, nếu việc thiếu metric tạm thời đã được đánh giá. Không thay cấu hình ngoài quyền kiểm soát khi chưa xác định tác động tới vận hành.

### 7.4. Remote write và recording rules không phải cơ chế xóa dữ liệu

- `write_relabel_configs` có thể lọc dữ liệu **trước khi remote write**, nhưng lúc đó metric nguồn có thể đã nằm trong **TSDB cục bộ**.
- Recording rules có thể tạo series tổng hợp chỉ mang nhãn an toàn, nhưng các series gốc vẫn có thể được truy vấn nếu còn lưu.
- PromQL `sum without (user_id)(...)` hoặc `sum by (service)(...)` làm mất nhãn ở **kết quả truy vấn**, không có tác dụng xóa nhãn trong dữ liệu đã ingest.
- Xóa dashboard, giảm quyền xem Grafana hoặc đổi tên metric **không đồng nghĩa** đã xóa lịch sử trên toàn bộ các bản sao lưu và downstream.

Vì vậy phải xác định rõ **điểm lọc**, **dữ liệu gốc còn ở đâu** và **ai vẫn có quyền đọc**.

## 8. Ngăn dữ liệu nhạy cảm lan sang alert và Grafana

### 8.1. Recording rule tổng hợp theo labels an toàn

Ví dụ ứng dụng có Counter đã thiết kế đúng `http_server_requests_total`:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_server_requests:rate5m
        expr: |
          sum by (service, route, status_class) (
            rate(http_server_requests_total[5m])
          )
~~~

Quy tắc này ghi lại tốc độ requests/s theo các chiều được chọn. Nó có thể giúp dashboard/alerts không lặp lại truy vấn nặng; đồng thời cần kiểm soát các labels đầu ra để không vô tình nhân số series. Nếu metric nguồn trước đó đã chứa nhãn nhạy cảm, recording rule vẫn **không tự làm sạch TSDB nguồn**.

### 8.2. Alerting rule không chép dữ liệu người dùng vào annotation

Ví dụ alert khi một service có tỷ lệ lỗi 5xx cao **và** có đủ traffic:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum by (service) (
              rate(http_server_requests_total{status_class="5xx"}[5m])
            )
            /
            sum by (service) (
              rate(http_server_requests_total[5m])
            )
          ) > 0.05
          and
          sum by (service) (
            rate(http_server_requests_total[5m])
          ) > 1
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Tỷ lệ lỗi HTTP 5xx của {{ $labels.service }} vượt 5%"
          description: "Kiểm tra dashboard và runbook của service để tìm nguyên nhân."
~~~

Labels từ biểu thức được nhóm theo `service`, và annotations chỉ chứa thông tin vận hành đã được cho phép. Tránh những template sao chép toàn bộ labels (chẳng hạn dump `$labels`) nếu bạn chưa kiểm soát schema: một nhãn nhạy cảm có thể bị chuyển đến các email/chat/paging integrations ngoài phạm vi Prometheus.

**Alertmanager** chịu trách nhiệm group/route/silence/send; nó không tự phân loại hay xóa nội dung nhạy cảm khỏi alerts. Nếu alert gửi sang kênh ngoài tổ chức, giới hạn thông tin trong thông báo và cân nhắc chỉ dẫn đến dashboard/runbook có kiểm soát quyền truy cập.

### 8.3. Grafana và query API

Những tính năng hữu ích như dashboard variables lấy giá trị label, Explore, query inspector, export CSV hoặc snapshot/dashboard sharing có thể đưa giá trị nhãn đã lưu ra khỏi bối cảnh ban đầu. Dù một panel chỉ vẽ tổng hợp, người có quyền truy vấn data source gốc có thể lấy các series khác.

Việc quản lý quyền cần triển khai tại **điểm truy cập Prometheus/API**, data source/dashboard Grafana và các hệ thống lưu/nhận metrics. Mặc định không nên coi endpoint `/metrics` hoặc Prometheus HTTP API là “chỉ số vô hại” có thể công khai. Tùy kiến trúc, áp dụng TLS, xác thực, phân vùng mạng, chính sách truy cập và tách data source theo mức độ nhạy cảm. Chỉ gửi những gì cần thiết sang remote storage/federation.

### 8.4. Exemplars và correlation ID

**Exemplar** có thể giúp liên kết một quan sát histogram với trace tương ứng, ví dụ một `trace_id`. Trường này cũng là dữ liệu có thể được lan truyền và truy vấn trong hệ thống telemetry. **Không đặt token, email, session ID hoặc nội dung request vào exemplar labels.**

Nếu dùng trace ID cho correlation, cần xác định hệ thống truy cập được trace, quyền hạn và retention rõ ràng. Một trace ID không mặc định là PII, nhưng có thể liên kết tới thông tin nhạy cảm ở nơi khác; vì vậy phải tuân thủ chính sách quản trị tracing của tổ chức.

## 9. Thực hành: tạo metric an toàn và kiểm tra đầu ra

### 9.1. Chạy lab Python

Cần Python và thư viện `prometheus_client`. Đoạn mã ở phần 6 có thể lưu thành `safe_metrics_demo.py` **trong thư mục thực hành riêng** rồi chạy:

~~~bash
python -m pip install prometheus-client
python safe_metrics_demo.py
~~~

Trong trình duyệt trên **cùng host**, mở `http://127.0.0.1:8000/metrics`. Kiểm tra:

1. Counter `http_server_requests_total` xuất hiện với nhãn `service`, `route`, `method`, `status_class`.
2. `route` giữ giá trị template như `/orders/{order_id}` và không có query string.
3. Không có nhãn `email`, `user_id`, `request_id`, `token`, `authorization`, `cookie` hoặc giá trị nhận dạng từng giao dịch.
4. `HELP` mô tả ý nghĩa đại lượng; không chứa dữ liệu runtime, secret hoặc raw error message.
5. Chỉ có các tổ hợp nhãn do ví dụ tạo ra; không phát sinh series theo mỗi request cá nhân.

**Không dùng dữ liệu thật để thử “tìm rò rỉ”.** Nếu cần kiểm thử kịch bản xấu, dùng placeholder hoặc dữ liệu giả không thuộc cá nhân/tài khoản thực.

### 9.2. Đưa lab vào Prometheus

Nếu Prometheus chạy **trên cùng host**, có thể thêm job sau vào `scrape_configs` đang dùng:

~~~yaml
scrape_configs:
  - job_name: safe-metrics-demo
    scrape_interval: 15s
    static_configs:
      - targets: ["127.0.0.1:8000"]
        labels:
          environment: lab
~~~

Đoạn trên minh họa một job độc lập; giữ các jobs khác khi ghép vào cấu hình thực tế. Nếu Prometheus chạy trong container, `127.0.0.1:8000` trỏ về **container Prometheus**, cần thay target bằng địa chỉ mà container có thể truy cập. Không mở endpoint ra mạng công cộng chỉ để thực hiện lab.

Trong Prometheus UI, xác nhận target `safe-metrics-demo` có `up = 1` rồi thử:

~~~promql
# Kiểm tra raw labels và chuỗi Counter.
http_server_requests_total{job="safe-metrics-demo"}

# Tốc độ request/giây, tổng hợp theo các chiều đã cho phép.
sum by (service, route, status_class) (
  rate(http_server_requests_total{job="safe-metrics-demo"}[5m])
)

# Xem số series hiện có của metric lab (mỗi kết hợp nhãn là một series).
count(http_server_requests_total{job="safe-metrics-demo"})
~~~

Đợi ít nhất hai samples trong cửa sổ để `rate()` có kết quả. Nếu muốn vẽ panel Grafana, trỏ Prometheus data source đến đúng địa chỉ Prometheus từ môi trường Grafana đang chạy, đặt đơn vị **requests/second**, và chỉ sử dụng các labels được cho phép.

### 9.3. Thực hành review schema

Trước khi đưa metric vào môi trường thật, nhóm phát triển có thể tổ chức một **buổi kiểm tra schema** theo bảng:

| Câu hỏi review | Điều kiện chấp nhận |
| --- | --- |
| Metric đo điều gì? | Có mục đích vận hành, loại metric và đơn vị rõ ràng |
| Ai tạo mỗi label? | Có owner/định nghĩa cố định, không sao chép nguyên dữ liệu request |
| Số giá trị tối đa của từng nhãn? | Có ước lượng và giới hạn hợp lý |
| Có thông tin nhận diện/secret không? | Không chứa trong name, labels, HELP, metadata, exemplars |
| Endpoint nào phát metrics? | Đã xác định mạng truy cập, auth/TLS khi cần |
| Dữ liệu sẽ đi đâu? | Biết Prometheus, Grafana, remote write, alerts và retention |
| Khi thiếu metric hoặc series đổi labels? | Query/rules có cách diễn giải rõ |
| Ai kiểm tra khi schema thay đổi? | Có owner và bước review trước phát hành |

Không cần đẩy mọi thông tin vào nhãn để “phòng khi cần truy vấn”. Một nhãn mới có giá trị duy nhất cao rất khó thu hồi sau khi đã ghi xuống TSDB và lan qua nhiều hệ thống.

## 10. Giám sát cardinality và phát hiện xu hướng bất thường

Khi số series tăng đột ngột, đó có thể là dấu hiệu có labels động, schema bị thay đổi hoặc một exporter phát quá nhiều tổ hợp. Theo dõi sức khỏe Prometheus:

~~~promql
# Số head series trong TSDB cục bộ.
prometheus_tsdb_head_series

# Số samples đã scrape và sau metric relabeling (nếu metric được xuất).
scrape_samples_scraped
scrape_samples_post_metric_relabeling
~~~

Các metric này giúp phát hiện **tăng trưởng số series/samples**, nhưng **không tự xác định** nhãn nào chứa thông tin nhạy cảm. Có thể dùng các công cụ khám phá series, trang TSDB Status/API hoặc đánh giá schema exporter, với quyền truy cập phù hợp.

Không tự động in hàng triệu label values ra log, đưa toàn bộ danh sách values vào chat hoặc xuất ra CSV công khai để tìm dữ liệu nhạy cảm; cách chẩn đoán ấy có thể làm thông tin lan rộng hơn. Ưu tiên kiểm tra **tên labels, thống kê cardinality và mẫu giả an toàn**. Nếu cần điều tra giá trị thật, áp dụng quy trình bảo mật và quyền truy cập được phê duyệt.

Lưu ý: `prometheus_tsdb_head_series` phản ánh số series trong head của Prometheus đang đo chính nó, không phải tổng số series lâu dài trong mọi remote backend. Tăng scrape interval có thể giảm tốc độ samples nhưng **không tự loại bỏ cardinality cao** do labels.

## 11. Quy trình ứng phó khi phát hiện metrics chứa dữ liệu nhạy cảm

Giả sử phát hiện Counter `checkout_requests_total` có nhãn `customer_email` hoặc `access_token` trong môi trường production. Xử lý theo thứ tự sau:

1. **Xác định phạm vi và hạn chế lan truyền:** phân loại loại dữ liệu, xác định endpoint nguồn, metric/labels liên quan, Prometheus instances, remote write, dashboards, alerts và những người/hệ thống có thể truy cập.
2. **Ngừng phát dữ liệu sai tại nguồn:** cập nhật instrumentation/exporter để bỏ nhãn/metadata nhạy cảm; giới hạn truy cập endpoint và API trong phạm vi cần thiết.
3. **Kiểm soát đường truyền và hệ thống nhận:** rà soát recording/alerting rules, Alertmanager receivers, Grafana variables, exports, snapshots và các downstream được cấu hình.
4. **Với secrets:** kích hoạt quy trình thay/thu hồi credentials và đánh giá truy cập theo mức độ rủi ro; việc xóa nhãn không thể làm secret cũ trở lại an toàn.
5. **Đánh giá dữ liệu đã lưu:** xác định lịch sử còn tồn tại ở TSDB/WAL/blocks, backup/snapshot, remote backend và các bản sao khác; xử lý theo chính sách retention, bảo mật và yêu cầu quản trị dữ liệu.
6. **Xác minh không tái phát:** kiểm tra endpoint sau sửa, soát labels và HELP, theo dõi cardinality, test dashboard/alerts, bổ sung review/kiểm thử schema trước phát hành.

Nếu cần xóa dữ liệu đã lưu, phải thực hiện bằng **quy trình riêng phù hợp với từng hệ thống**. Xóa một file TSDB hoặc gọi API xóa series một cách tùy tiện có thể làm mất dữ liệu vận hành và chưa chắc xóa được mọi bản sao (WAL, snapshots, backups, remote stores). Cần phối hợp với đội quản trị dữ liệu/bảo mật và chủ sở hữu hệ thống trước các thao tác xóa không thể khôi phục.

**Không coi thay đổi PromQL hoặc legend của Grafana là đã hoàn tất khắc phục.** Mục tiêu xác minh phải bao gồm nguồn, đường ingest, dữ liệu đã lưu và các điểm có thể xuất dữ liệu ra ngoài.

## 12. Các sai lầm thường gặp và cách sửa

| Cách làm sai | Vì sao sai | Hướng sửa |
| --- | --- | --- |
| Gắn `user_id` để lọc dashboard từng người | Lộ danh tính, tăng cardinality, metrics không phù hợp điều tra từng request | Logs/traces có phân quyền; metrics chỉ tổng hợp |
| Dùng raw request path làm `route` | URL chứa ID, token/query string, tập giá trị không giới hạn | Dùng route template do framework cung cấp, fallback `other` |
| Đặt exception message trong `error` label | Thông điệp có thể chứa dữ liệu request hoặc secret | Phân nhóm `error_type` từ danh sách cho phép |
| Chèn API key/customer ID vào `HELP` | Metadata cũng có thể được trả từ endpoint và API | Mô tả tĩnh về đại lượng và đơn vị |
| Gắn hash của email rồi coi an toàn | Có thể liên kết/đoán ngược, cardinality vẫn cao | Không định danh người dùng trong metrics |
| `labeldrop` hàng loạt để gộp series | Có thể tạo trùng bộ nhãn hoặc làm sai số liệu | Sửa nguồn; nếu khẩn cấp có thể drop metric rủi ro |
| `sum by (service)` để “xóa dữ liệu nhạy cảm” | Chỉ ẩn nhãn trong kết quả query | Xử lý nguồn và dữ liệu đã ingest/downstream |
| Dashboard ẩn cột nhạy cảm | Raw data source/variable/API vẫn có thể lộ | Chỉnh schema, kiểm soát quyền và các đường xuất |
| Để endpoint `/metrics` công khai | Người ngoài có thể đọc topology, nhãn và metadata | Hạn chế mạng, auth/TLS khi phù hợp |
| Dùng sample dữ liệu production để thử lab | Rò rỉ thứ cấp qua màn hình, terminal, lịch sử lệnh, tài liệu | Dùng dữ liệu giả và placeholder |

## 13. Câu hỏi tự kiểm tra

1. Tại sao `route="/orders/{order_id}"` phù hợp hơn `route="/orders/123456?token=..."` khi đo request rate?
2. Một nhãn `customer_id` chỉ có 500 giá trị. Có thể kết luận nhãn đó an toàn vì cardinality còn thấp không?
3. Phân biệt rủi ro của `HELP` chứa email với label `email` chứa email. Dữ liệu có thể đi qua các hệ thống nào?
4. Vì sao `sum by (service)(rate(metric[5m]))` không xóa được dữ liệu nhạy cảm khỏi TSDB?
5. Khi nào `metric_relabel_configs` chạy? Vì sao nó không bảo vệ được endpoint `/metrics` khỏi bị đọc trực tiếp?
6. Vì sao `labeldrop` một nhãn định danh duy nhất có thể làm các series va chạm với nhau? Cách xử lý an toàn hơn là gì?
7. Mỗi request tạo một `request_id` label khác nhau. Điều gì xảy ra với số series, tốc độ ingest và chi phí truy vấn?
8. Mô tả một alert annotation an toàn: nó nên chứa những chiều dữ liệu nào và không nên chép những thông tin gì?
9. Một trace exemplar chứa `trace_id` có nhất thiết vô hại không? Các ràng buộc nào cần được kiểm tra?
10. Khi phát hiện secret trong label đã được remote write, tại sao chỉ sửa instrumentation là chưa đủ?
11. Một Gauge đo số kết nối có nhãn `db_user` là username thật. Bạn sẽ thiết kế lại thành những chiều nào để vẫn biết saturation của dịch vụ?
12. Thiết kế quy trình review trước khi thêm metric mới: ít nhất năm kiểm tra cần có về schema, HELP, nhãn, cardinality, đường truyền và downstream là gì?

**Gợi ý trọng tâm:** metadata và labels đều có thể mang dữ liệu nhạy cảm; cách xử lý tốt nhất là ngăn nó xuất hiện ngay tại instrumentation, dùng route template và chiều tổng hợp có tập giá trị giới hạn. Sau khi dữ liệu đã được scrape, nó có thể lan tới TSDB, API, Grafana, alerts và remote backend; việc “ẩn trong query” chỉ thay đổi hiển thị, không xử lý những bản dữ liệu đã tồn tại.

**Kết luận học tập:** metric tốt phải **đúng về ngữ nghĩa, hữu ích cho vận hành, kiểm soát được cardinality và an toàn về nội dung**. Hãy thiết kế tên metric, labels, descriptions và luồng lưu/truyền dữ liệu như một giao diện thông tin có chủ sở hữu. Quy tắc này giúp bảo vệ người dùng và hệ thống đồng thời giữ Prometheus, TSDB, PromQL, Grafana và alerting rules hoạt động hiệu quả.
