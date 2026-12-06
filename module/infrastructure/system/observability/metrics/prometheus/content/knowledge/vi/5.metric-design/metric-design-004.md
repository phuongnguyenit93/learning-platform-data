# Nguy cơ dùng user_id, request_id hoặc URL chưa chuẩn hóa làm nhãn Prometheus

## 1. Tình huống mở đầu: thêm một nhãn tưởng nhỏ, hệ thống metrics chậm đi

Một dịch vụ `checkout-api` đang xuất metric đếm số request:

```text
http_requests_total{method="GET",route="/orders/{order_id}",status_class="2xx"} 15240
```

Một nhóm phát triển muốn biết lỗi thuộc về người dùng nào nên thêm `user_id` và `request_id`; đồng thời họ thay `route` bằng đường dẫn URL thật. Mẫu metric trở thành:

```text
http_requests_total{
  method="GET",
  user_id="user-10482",
  request_id="req-904a8f2c",
  url="/orders/942318?expand=items&token=example"
} 1
```

Mỗi request có thể tạo một tổ hợp nhãn mới. Dù ứng dụng vẫn chỉ có **một tên metric**, Prometheus có thể phải quản lý hàng trăm nghìn hoặc hàng triệu **chuỗi thời gian** riêng biệt. Các request đã kết thúc vẫn có thể để lại series trong TSDB trong một thời gian dài. Scrape lớn dần, bộ nhớ tăng, truy vấn chậm và chi phí remote storage leo thang.

Ví dụ này còn có một vấn đề khác: `user_id` và token trong URL có thể xuất hiện trong endpoint `/metrics`, trong Prometheus, dashboard, API truy vấn, tệp xuất dữ liệu hoặc hệ thống lưu trữ từ xa. Nhãn Prometheus **không phải nơi thích hợp để lưu thông tin nhận diện từng cá nhân hoặc từng request**.

Bài học thuộc chương *Thiết kế metric* của module vận hành Prometheus. Mục tiêu là nhận diện nguồn làm tăng cardinality, hiểu tác động lên scrape, TSDB, PromQL, recording/alerting rules và Grafana, rồi thiết kế nhãn ổn định mà vẫn quan sát được hành vi hệ thống.

### Sau bài học, bạn có thể

- Giải thích vì sao `user_id`, `request_id` và URL thô thường gây **high cardinality** và **series churn**.
- Ước lượng số chuỗi thời gian khi số giá trị của nhiều nhãn nhân với nhau, đặc biệt trên histogram.
- Xây dựng nhãn HTTP an toàn như `method`, `route` và `status_class`.
- Dùng route template hoặc danh mục hữu hạn thay cho path chứa ID, query string hoặc token.
- Lựa chọn logs, traces và exemplars cho nhu cầu tìm từng request.
- Nhận biết dấu hiệu metric có cardinality quá cao, xử lý tại nguồn và triển khai thay đổi có kiểm soát.

## 2. Một time series được tạo ra như thế nào?

Prometheus lưu mẫu dưới dạng tên metric, tập nhãn và giá trị theo thời gian. Một **time series** được nhận diện bởi **tên metric cộng với toàn bộ tập nhãn** của nó.

Ví dụ:

```text
http_requests_total{job="checkout",instance="api-1:8080",method="GET",route="/orders/{id}"} 100
http_requests_total{job="checkout",instance="api-1:8080",method="POST",route="/orders"} 25
http_requests_total{job="checkout",instance="api-2:8080",method="GET",route="/orders/{id}"} 95
```

Ở đây có ba series khác nhau, dù tên metric giống hệt nhau. Nhãn `job` và `instance` thường đến từ cấu hình target của Prometheus; `method` và `route` thường đến từ ứng dụng hoặc thư viện instrumentation. Cả hai nhóm nhãn đều tham gia định danh series sau khi Prometheus scrape.

Nếu thêm một nhãn mới:

```text
user_id="user-10482"
```

Prometheus coi mỗi giá trị `user_id` khác nhau là một bộ nhãn khác nhau. Nếu thêm `request_id` duy nhất cho từng request, một request mới có thể kéo theo một series mới.

### 2.1. Cardinality khác số lượng mẫu

- **Cardinality** trong ngữ cảnh metrics là số time series khác nhau, phụ thuộc số tổ hợp metric name và labelset thực tế tồn tại.
- **Sample** là một giá trị của một series tại một thời điểm scrape. Một series có thể nhận nhiều sample qua thời gian mà không làm tăng cardinality.
- **Series churn** là tốc độ tạo và mất series khi labelset liên tục thay đổi, chẳng hạn Pod mới, request ID mới hoặc URL mới.

Ba tình huống có cùng số sample mỗi phút nhưng đặc tính khác nhau:

| Cách đo | Bộ nhãn | Đặc tính |
| --- | --- | --- |
| 1 counter chung, tăng mỗi request | `method="GET"` | Số series thấp; nhiều sample theo chu kỳ scrape |
| 1 counter riêng cho mỗi user | `user_id="..."` | Series tăng theo số user phát sinh |
| 1 counter riêng cho mỗi request | `request_id="..."` | Series mới liên tục, churn đặc biệt cao |

**Một counter chung tăng từ 100 lên 101 không tạo series mới.** Một counter với nhãn request ID mới lại thường tạo thêm series khác, dù giá trị của series chỉ là `1`.

### 2.2. Công thức ước lượng và giới hạn của công thức

Giả sử một metric có các nhãn độc lập với số giá trị quan sát:

```text
instance:      6 giá trị
route:         8 giá trị
method:        4 giá trị
status_class:  5 giá trị

Số tổ hợp tối đa ≈ 6 × 8 × 4 × 5 = 960
```

Đây là **giới hạn trên minh họa**, không phải lúc nào hệ thống cũng phát ra tất cả 960 tổ hợp. Số series thực tế phụ thuộc những kết hợp thật sự được quan sát hoặc được client tạo trước.

Nếu đổi `route` thành URL chứa ID với 20.000 giá trị thay cho 8 route template, số tổ hợp tiềm năng tăng mạnh. Tương tự, thêm `user_id` có 10.000 giá trị có thể nhân thêm một chiều lớn. Không nên mặc định các tích đó là số series thực tế đang tồn tại: phải kiểm tra dữ liệu thật, thời điểm quan sát và chính sách khởi tạo labelset của client.

Cardinality không chỉ liên quan đến tổng số giá trị riêng của một nhãn. **Tích giữa nhiều nhãn** có thể khiến một nhãn tưởng như hữu hạn trở nên tốn kém khi kết hợp với các chiều còn lại.

## 3. Vì sao user_id là nhãn nguy hiểm?

`user_id` có ý nghĩa ở tầng nghiệp vụ nhưng thường không phù hợp với mục tiêu tổng hợp bằng metrics.

### 3.1. Số giá trị tăng theo người dùng

Một dịch vụ có 100.000 người dùng hoạt động có thể sinh hàng chục nghìn giá trị `user_id` trong một cửa sổ quan sát. Khi mỗi user lại đi qua nhiều endpoint, phương thức và status, các tổ hợp tăng nhanh.

Ví dụ:

```text
requests_total{user_id="u-1001",route="/checkout",status_class="2xx"}
requests_total{user_id="u-1002",route="/checkout",status_class="2xx"}
requests_total{user_id="u-1003",route="/checkout",status_class="5xx"}
...
```

Trong phần lớn dashboard vận hành, câu hỏi thường là “tỷ lệ lỗi của `checkout` đang là bao nhiêu?” hoặc “route nào có p95 cao?”, không phải “mọi user có counter riêng là bao nhiêu?”. Metrics theo từng user khiến hệ thống trả giá lớn cho một chiều thường không cần để đánh giá tình trạng dịch vụ.

### 3.2. Rủi ro lộ dữ liệu nhạy cảm

Dù user ID không phải email hoặc số điện thoại, nó vẫn có thể là **mã định danh cá nhân**, đặc biệt khi có thể liên kết sang cơ sở dữ liệu khác. Nhãn có thể được đưa tới:

- Endpoint `/metrics` của ứng dụng.
- TSDB và index của Prometheus.
- API PromQL, Grafana, alert annotations và ảnh chụp dashboard.
- Recording rules, remote write và kho metrics tập trung.
- Các bản sao lưu, dữ liệu xuất để phân tích hoặc môi trường thử nghiệm.

Đổi `user_id` thành hash ổn định **không giải quyết cardinality** nếu mỗi user vẫn có một giá trị riêng. Hash cũng không đương nhiên loại bỏ nguy cơ tái nhận diện hoặc liên kết dữ liệu. Bài toán cần xử lý ở thiết kế telemetry và quyền truy cập, không chỉ ở cách đặt tên nhãn.

### 3.3. Thay thế đúng nhu cầu

Nếu muốn tìm lỗi của một người dùng cụ thể, hãy dùng log hoặc trace có kiểm soát truy cập, thời gian lưu và quy trình xử lý dữ liệu phù hợp. Nếu muốn theo dõi chất lượng dịch vụ theo nhóm khách hàng, dùng nhãn **tập hữu hạn** như:

```text
customer_tier="free" | "standard" | "enterprise"
region="ap-southeast" | "eu-west" | "us-east"
```

Ngay cả nhãn phân khúc cũng chỉ nên thêm khi phục vụ một câu hỏi vận hành có thật và có số lượng giá trị được quản lý.

## 4. Vì sao request_id thường còn gây churn mạnh hơn?

`request_id`, `trace_id` hoặc `correlation_id` thường được thiết kế để **khác nhau cho mỗi request**. Đây là điều tốt cho truy vết, nhưng là đặc tính xấu của một nhãn metric.

Xem đoạn instrumentation sai:

```python
# Ví dụ KHÔNG nên áp dụng:
REQUESTS.labels(
    method=request.method,
    request_id=request.request_id,
).inc()
```

Nếu hệ thống nhận 1.000 request/giây và mỗi request có một ID riêng, instrumentation có thể tạo ra rất nhiều labelset mới chỉ trong vài giây. Sau vài phút, phần lớn labelset ấy không bao giờ được cập nhật lần nữa.

Hệ quả có thể xuất hiện đồng thời:

1. **Tại ứng dụng:** thư viện metrics quản lý rất nhiều child metric/labelset, tăng bộ nhớ, chi phí quản lý và kích thước nội dung `/metrics`.
2. **Tại bước scrape:** Prometheus phải tải và phân tích nhiều series; thời gian scrape tăng, thậm chí timeout hoặc vượt giới hạn mẫu.
3. **Tại TSDB:** series mới cần metadata, index, WAL và xử lý lưu trữ; memory và tốc độ tạo series tăng.
4. **Tại nơi truy vấn:** PromQL phải đọc nhiều series mà giá trị điều tra từng request không đem lại lợi ích tương xứng.
5. **Tại remote storage:** băng thông và cardinality bị đẩy sang hệ thống tập trung.

Một series tạo từ `request_id` có thể chỉ mang một hoặc vài sample. Sự lãng phí nằm ở việc phải quản lý **rất nhiều danh tính series ngắn hạn**.

### 4.1. Điều gì xảy ra nếu request_id không xuất hiện ở mỗi lần scrape?

Ngay cả khi client tạo labelset cho từng request, Prometheus chỉ nhìn thấy những series được exporter xuất tại thời điểm scrape. Tùy thư viện, các labelset có thể tồn tại trong tiến trình lâu dài hoặc bị quản lý theo vòng đời riêng. Không nên suy ra chắc chắn “mỗi request = một series ingest” trong mọi hệ thống.

Tuy nhiên, thiết kế gắn request ID vào nhãn vẫn gây nguy cơ rất lớn vì danh sách labelset **có thể tăng theo tốc độ request**, khiến cả exporter lẫn hệ thống metrics chịu tải. Đây là nguy cơ cần ngăn từ lúc viết instrumentation.

### 4.2. Nơi phù hợp để giữ request_id

Dùng request ID làm thuộc tính trong **structured log** hoặc **trace**, nơi mục đích chính là điều tra một lần thực thi cụ thể. Nếu stack hỗ trợ **exemplars**, có thể gắn trace ID làm thông tin tham chiếu đến một quan sát/histogram exemplar, rồi từ Grafana chuyển sang hệ thống tracing. Exemplar là cơ chế khác với nhãn chính xác định time series; nó không biến mỗi trace thành một time series riêng theo cách thêm `trace_id` vào labelset.

Việc thu thập, hiển thị và lưu trace/request ID vẫn phải tuân theo yêu cầu bảo mật, quyền truy cập và thời gian lưu. Không đưa token xác thực hay dữ liệu bí mật vào exemplar.

## 5. Vì sao URL chưa chuẩn hóa làm bùng nổ số series?

Cùng một route logic thường có vô số URL thực tế:

```text
GET /orders/1001
GET /orders/1002
GET /orders/1003
GET /orders/1003?include=items
GET /orders/1003?include=items&sort=price
```

Nếu dùng toàn bộ `request.url` làm nhãn, mỗi giá trị ID và mỗi tổ hợp query parameter có thể trở thành giá trị nhãn mới:

```text
http_requests_total{url="/orders/1001"}
http_requests_total{url="/orders/1002"}
http_requests_total{url="/orders/1003?include=items"}
```

Không chỉ URL chứa ID: các đường dẫn chứa UUID, slug tự do, tên tệp, hash, timestamp hoặc dữ liệu do client tự nhập cũng có thể tạo số lượng giá trị rất lớn.

### 5.1. Chuẩn hóa bằng route template

Đối với ứng dụng HTTP, một phép đo hợp lý thường gắn nhãn theo **mẫu route** đã khai báo trong router:

| URL yêu cầu thực tế | Nhãn `route` đề xuất |
| --- | --- |
| `GET /orders/1001` | `/orders/{order_id}` |
| `GET /orders/1002?expand=items` | `/orders/{order_id}` |
| `POST /orders` | `/orders` |
| `GET /users/7182/orders/9421` | `/users/{user_id}/orders/{order_id}` |
| `GET /health` | `/health` |
| `GET /unknown/abcdef123` không khớp router | `unmatched` hoặc `not_found` |

Nhãn trên là **tên mẫu route**, không phải giá trị thực của `order_id` hoặc `user_id`. Ký hiệu `{user_id}` trong chuỗi cố định chỉ biểu thị một tham số route; nó không chứa danh tính người dùng.

Dùng metadata do router/framework cung cấp về pattern đã khớp, ví dụ dạng `/orders/{order_id}`. Tránh tự thay tất cả đoạn chỉ gồm số bằng `{id}` nếu router đã có thông tin chính xác, vì nhiều path có thể chứa phiên bản API, mã trạng thái hoặc một đoạn số mang ý nghĩa khác.

### 5.2. Query string, fragment và host có thể làm tăng độ phân tán

- **Query string** có thể chứa filter tự do, mã tìm kiếm, page token, tracking ID, access token hoặc các trường nhạy cảm.
- **Path** có thể chứa ID bản ghi, tên tài liệu hoặc giá trị do người dùng tự nhập.
- **Host** có thể khác theo subdomain khách hàng, chẳng hạn `customer-123.example.com`.
- **Fragment** thông thường không được gửi trong HTTP request đến server, nhưng vẫn có thể xuất hiện nếu ứng dụng lấy URL từ phía client rồi tự gửi vào telemetry.

Không nên dùng raw URL, raw path, full query string hoặc host theo tenant làm nhãn mặc định. Nếu có nhu cầu thống kê theo nhóm truy vấn, tạo một nhãn phân loại với **tập giá trị hữu hạn được định nghĩa trước**.

### 5.3. Xử lý route không khớp

Một lỗi dễ xảy ra là router không cung cấp template cho request 404 nên middleware chuyển sang dùng raw path “cho có thông tin”. Chính các request không khớp, trong đó có lưu lượng bot hoặc dò tìm endpoint, thường có path rất đa dạng.

Đặt nhãn như `route="unmatched"` cho trường hợp không khớp. Nếu cần biết path cụ thể bị yêu cầu, ghi vào log với chính sách bảo mật phù hợp. Không dùng raw path làm fallback của nhãn metrics.

## 6. Tính chi phí cardinality trên một metric thực tế

Giả sử dịch vụ chạy:

- 6 instance.
- 8 route template được kiểm soát.
- 4 HTTP method cần phân biệt.
- 5 nhóm status (`1xx` đến `5xx`).

Nếu tất cả tổ hợp xuất hiện, một counter có tối đa:

```text
6 × 8 × 4 × 5 = 960 series
```

Đây chỉ là phép tính từ **các chiều nhãn**, chưa tính số metric khác.

### 6.1. Với classic histogram, mỗi labelset còn nhân theo bucket

Một classic histogram có `B` bucket hữu hạn sẽ thường xuất `B + 1` series `_bucket` (gồm `+Inf`), một `_sum` và một `_count`. Vì vậy:

```text
Số series mỗi tổ hợp nhãn ≈ B + 3
```

Nếu cấu hình 10 ranh giới bucket hữu hạn:

```text
13 series / tổ hợp nhãn
960 × 13 = 12.480 series
```

Đó là con số cho **một metric histogram**, với giả định mọi tổ hợp thực sự có dữ liệu. Các metric khác, nhãn target bổ sung và lịch sử churn còn làm tăng tổng số series cần quản lý.

Nếu thay 8 route template bằng 20.000 URL khác nhau, giới hạn trên theo các chiều có thể cao hơn rất nhiều. Nếu thêm `request_id` khác nhau cho mỗi request, số nhãn tiềm năng tăng theo traffic, không có giới hạn nhỏ cố định.

### 6.2. Cardinality và churn tác động lên nhiều lớp

```mermaid
flowchart TD
    A["Instrumentation dùng user_id, request_id, raw URL"] --> B["Tăng số tổ hợp nhãn"]
    B --> C["Exporter quản lý nhiều metric children"]
    B --> D["Scrape nhiều mẫu hơn"]
    D --> E["TSDB: head series, WAL, index, block"]
    E --> F["PromQL, recording rules, Grafana tốn tài nguyên"]
    E --> G["Remote write / lưu trữ dài hạn tăng chi phí"]
    B --> H["Series churn khi ID và URL đổi liên tục"]
    H --> E
    A --> I["Nguy cơ lộ định danh và token"]
```

Tăng cardinality có thể làm tăng RAM, CPU, dung lượng lưu và latency truy vấn. Series churn cao còn tạo áp lực ngay cả khi số series đang hoạt động tại một thời điểm không quá lớn.

Ngoài ra, nếu nhãn lấy trực tiếp từ input của người dùng, bên ngoài có thể cố tình gửi hàng loạt đường dẫn hoặc tham số khác nhau để khuếch đại số series. Vì thế đây cũng có thể trở thành một rủi ro khả dụng của hệ thống quan sát.

## 7. Thiết kế nhãn HTTP theo tập giá trị được kiểm soát

Một metric tốt thường có các chiều trả lời được câu hỏi vận hành, có số lượng giá trị ổn định và không chứa dữ liệu riêng của từng request.

| Nhãn | Ví dụ tốt | Lý do |
| --- | --- | --- |
| `job` | `checkout-api` | Nhóm scrape, thường do Prometheus đặt |
| `instance` | `api-1:8080` | Phân biệt target, thường do Prometheus đặt |
| `route` | `/orders/{order_id}` | Nhóm các URL theo handler |
| `method` | `GET`, `POST`, `PUT`, `DELETE`, `OTHER` | Danh mục có giới hạn |
| `status_class` | `2xx`, `4xx`, `5xx` | Tổng hợp tình trạng response |
| `service` | `checkout` | Tên dịch vụ logic |
| `env` | `production`, `staging` | Nhóm môi trường |
| `region` | `ap-southeast-1` | Tập vùng hạ tầng được quản lý |
| `customer_tier` (nếu thực sự cần) | `free`, `pro`, `enterprise` | Nhóm phân tích đã định nghĩa trước |

Không phải metric nào cũng cần đủ các nhãn này. Mỗi nhãn bổ sung đều có thể nhân số tổ hợp.

### 7.1. So sánh nhãn nên và không nên dùng

| Tránh dùng | Thay thế gợi ý | Khi cần chi tiết hơn |
| --- | --- | --- |
| `user_id="u-10312"` | `customer_tier="pro"` nếu hữu ích | Tra cứu logs/traces có kiểm soát |
| `request_id="r-f82..."` | Không đưa ID request vào metric label | Correlation ID trong log/trace; exemplar phù hợp |
| `url="/orders/123?token=..."` | `route="/orders/{order_id}"` | Structured logs, redaction query |
| `client_ip="203.0.113.44"` | `source_class="internal/external"` | Network/security logs theo chính sách |
| `error_message="user 123 not found"` | `error_type="not_found"` | Logs có nội dung lỗi chi tiết |
| `timestamp="2026-12-06T..."` | Timestamp của sample do hệ thống metrics quản lý | Traces/events để xem sự kiện riêng |

Không có ranh giới tuyệt đối “ít hơn N giá trị thì luôn an toàn”: ngưỡng phụ thuộc quy mô hệ thống, số metric, traffic và ngân sách tài nguyên. Điều quan trọng là mọi chiều nhãn phải có mục tiêu truy vấn và **được kiểm soát tập giá trị**.

### 7.2. Cẩn thận với nhãn `instance` và `pod`

`instance` thường thay đổi khi Pod hoặc endpoint được thay thế. Điều đó tạo series churn nhất định nhưng có mục đích: xác định replica nào đang lỗi scrape hoặc gặp sự cố. Không nên đồng nhất nhãn target hữu ích như `instance` với một nhãn `request_id` sinh mới cho từng request.

Tuy vậy, cũng không nên sao chép tất cả annotation/label Kubernetes vào mọi metric. Một nhãn chứa build SHA hoặc ID của Pod có thể thay đổi theo đợt triển khai; cân nhắc giữ các chiều cần cho chẩn đoán và tổng hợp theo nhãn workload ổn định.

## 8. Ví dụ instrumentation: từ sai sang đúng

Mục tiêu: đếm request và đo độ trễ HTTP của ứng dụng, có thể phân tích theo route và nhóm status mà không tạo nhãn theo từng request.

### 8.1. Cách sai: lấy trực tiếp dữ liệu request làm nhãn

```python
# Minh họa anti-pattern, không dùng trong production:
request_counter.labels(
    user_id=user.id,
    request_id=request.id,
    url=request.full_url,
).inc()
```

Đoạn trên dùng ba nguồn giá trị có thể tăng gần như không giới hạn; `full_url` còn có nguy cơ chứa query parameter nhạy cảm.

### 8.2. Cách tốt: dùng router template và danh mục có giới hạn

Ví dụ với Python `prometheus_client`, giả định ứng dụng có thể lấy route template **đã khớp** từ router (không phải raw path):

```python
from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "http_requests",
    "HTTP requests by method, normalized route and status class",
    ["method", "route", "status_class"],
)

DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP server request duration in seconds",
    ["method", "route"],
    buckets=(0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5, 5.0),
)

ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ALLOWED_ROUTES = {
    "/orders",
    "/orders/{order_id}",
    "/users/{user_id}/orders",
    "/health",
}

def record_http_request(method, matched_route_template, status_code, duration_s):
    # matched_route_template phải đến từ router; không lấy từ request.path.
    safe_method = method if method in ALLOWED_METHODS else "OTHER"
    safe_route = (
        matched_route_template
        if matched_route_template in ALLOWED_ROUTES
        else "unmatched"
    )
    status_class = (
        f"{status_code // 100}xx"
        if 100 <= status_code <= 599
        else "other"
    )

    REQUESTS.labels(safe_method, safe_route, status_class).inc()
    DURATION.labels(safe_method, safe_route).observe(duration_s)
```

Đây là ví dụ minh họa ý tưởng. Trong một framework thực tế, nên sử dụng middleware/instrumentation có sẵn để lấy route template sau bước định tuyến và đo thời gian nhất quán, kể cả lỗi và request bị hủy. Danh mục `ALLOWED_ROUTES` phải phù hợp với router đang triển khai; khi thêm API mới, cập nhật danh mục hoặc lấy trực tiếp tập route đã đăng ký theo cách kiểm soát được.

Trong Prometheus exposition, counter `http_requests` thường xuất dưới tên `http_requests_total`. Histogram xuất các series `http_request_duration_seconds_bucket`, `_sum` và `_count`.

Hai request khác nhau:

```text
GET /orders/1001
GET /orders/1002
```

đều ghi tăng **cùng một labelset**:

```text
http_requests_total{
  method="GET",
  route="/orders/{order_id}",
  status_class="2xx"
} 2
```

Khi request thứ ba đến cùng route/method/status class, counter tăng, **không cần tạo series mới**.

### 8.3. Instrumentation framework đã chuẩn hóa sẵn

Nhiều thư viện observability cho HTTP server có thể cung cấp nhãn route dạng template, chẳng hạn `http.route` trong quy ước semantic của tracing/metrics hoặc `uri`/`route` tùy thư viện. Tuy nhiên không nên giả định mọi phiên bản luôn tự chuẩn hóa. Hãy kiểm tra **dữ liệu thật tại `/metrics`** sau khi gọi hai URL có ID khác nhau.

Trong Java/Spring Boot với Micrometer, cách đáng tin cậy là kiểm tra tag URI do tích hợp HTTP server cung cấp và bảo đảm tag này có mẫu handler thay vì raw path. Các tùy chọn tên metric/tag và đường dẫn phụ thuộc phiên bản thư viện. Nếu cấu hình metric custom, không gọi `request.getRequestURI()` rồi đặt trực tiếp thành tag.

## 9. PromQL vẫn trả lời được câu hỏi vận hành khi nhãn ít

Thiết kế nhãn ít nhưng đúng nghĩa thường giúp truy vấn rõ ràng hơn.

Giả sử metric `http_requests_total` có các nhãn `job`, `instance`, `route`, `method` và `status_class`.

### 9.1. Request rate theo route

```promql
sum by (route) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Đây là số request/giây trung bình trong 5 phút theo route template. Không cần bất kỳ `user_id` hay `request_id` nào.

### 9.2. Tỷ lệ lỗi server (5xx) theo route

```promql
sum by (route) (
  rate(http_requests_total{
    job="checkout-api", status_class="5xx"
  }[5m])
)
/
sum by (route) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

Nếu route không có request trong cửa sổ, hoặc không có mẫu số tương ứng, cần xử lý trường hợp thiếu dữ liệu/mẫu số bằng 0 theo yêu cầu dashboard và alerting.

### 9.3. p95 độ trễ theo route từ classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

Với classic histogram, giữ nhãn `le` khi tổng hợp các bucket. Bucket và nhãn route chuẩn hóa giúp so sánh các handler trên tất cả replica.

### 9.4. Điều tra riêng một instance

```promql
sum by (instance, route) (
  rate(http_requests_total{
    job="checkout-api",
    status_class="5xx"
  }[5m])
)
```

Nhãn `instance` vẫn có ích để tìm replica gặp lỗi. Ta chỉ cần phân biệt theo target và route, không theo request ID.

## 10. Cách kiểm tra và phát hiện cardinality cao

Không có một metric duy nhất mô tả toàn bộ vấn đề; nên xem cả số series đang hoạt động, tốc độ tạo series và độ lớn scrape.

### 10.1. Kiểm tra các metric tự giám sát Prometheus

Một số metric hữu ích:

| Metric | Ý nghĩa thực hành |
| --- | --- |
| `prometheus_tsdb_head_series` | Số series trong phần head của TSDB tại thời điểm quan sát |
| `prometheus_tsdb_head_series_created_total` | Tổng số series head được tạo; dùng `rate` để xem tốc độ tạo |
| `prometheus_tsdb_head_series_removed_total` | Tổng số series head bị loại khỏi head; dùng cùng created để hiểu churn |
| `scrape_samples_scraped` | Số sample Prometheus đọc từ một target trong lần scrape gần nhất, trước metric relabeling |
| `scrape_samples_post_metric_relabeling` | Số sample còn lại sau metric relabeling trong lần scrape gần nhất |
| `scrape_duration_seconds` | Thời gian scrape target |

Ví dụ:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
topk(10, scrape_samples_scraped)
```

Truy vấn `topk` trên giúp tìm các target có số sample scrape lớn, nhưng **sample count không tương đương trực tiếp với số series do một nhãn gây ra**. Một target có nhiều metric hợp lệ cũng có thể có sample count cao. Cần kết hợp với phân tích nhãn để xác định nguyên nhân.

### 10.2. Xem thống kê TSDB và số giá trị nhãn

Prometheus cung cấp API trạng thái TSDB:

```text
GET /api/v1/status/tsdb
```

Tùy phiên bản, API trả các thống kê về số series, label name/value, metric có nhiều series và một số nhóm nhãn chiếm tài nguyên. Dùng số liệu này cùng giao diện trạng thái và dashboard self-monitoring để nhận diện nhãn bất thường.

Nếu hệ thống đang quá tải, tránh chạy các truy vấn quét toàn bộ series chỉ để “đếm mọi giá trị nhãn”. Một truy vấn cardinality lớn có thể tự làm hệ thống chậm thêm.

Khi quy mô còn cho phép, một số truy vấn minh họa:

```promql
# Số series của metric theo thời điểm truy vấn
count(http_requests_total)

# Series của metric này phân bố theo route
topk(
  10,
  count by (route) (http_requests_total)
)
```

Nếu thấy những route như `/orders/1001`, `/orders/1002`, `/orders/1003` nằm ở các nhóm riêng, nghĩa là instrumentation chưa chuẩn hóa path đúng.

### 10.3. Triệu chứng vận hành thường gặp

- Bộ nhớ Prometheus tăng trong khi traffic và số target tăng không tương xứng.
- Tốc độ `head_series_created_total` tăng mạnh sau một bản release.
- Endpoint `/metrics` trở nên lớn, scrape kéo dài hoặc vượt timeout.
- Các truy vấn Grafana có thời gian xử lý cao dù phạm vi thời gian ngắn.
- Remote write sử dụng nhiều băng thông hoặc hệ thống lưu trữ ngoài báo vượt giới hạn series.
- Một số nhãn có vô số giá trị dạng UUID, timestamp, ID hoặc URL chứa query string.

**Tăng cardinality không luôn đồng nghĩa Prometheus có lỗi phần mềm.** Thông thường nguyên nhân là cách instrumentation tạo dữ liệu có quá nhiều chiều hoặc quá nhiều giá trị.

## 11. Khắc phục: sửa ở nguồn, giới hạn tác động và kiểm tra hậu quả

Giải pháp bền vững là thay đổi nơi **tạo nhãn**, không chỉ điều chỉnh dashboard.

### 11.1. Sửa instrumentation

Quy trình thực tế:

1. Xác định metric và nhãn gây bùng nổ series bằng thông tin TSDB, số mẫu scrape và kiểm tra `/metrics`.
2. Xác nhận mục tiêu theo dõi: cần đếm theo route, method, status, region hay phân khúc nào?
3. Bỏ `user_id`/`request_id` khỏi labelset; thay raw URL bằng route template hoặc danh mục hữu hạn.
4. Đảm bảo các request khác ID nhưng cùng route tạo cùng labelset.
5. Kiểm tra cả đường đi bình thường, 404, 500, endpoint không khớp route và lưu lượng không hợp lệ.
6. Triển khai có kiểm soát, theo dõi series count, churn, scrape duration, latency truy vấn và hành vi alerting.

Sửa metric không làm các series cũ trong dữ liệu lịch sử **tự đổi nhãn**. Những series này sẽ dần không còn là dữ liệu hiện hành sau khi không còn được scrape, trong khi dữ liệu lịch sử còn tồn tại theo retention và chính sách lưu trữ. Dashboard và recording rules dựa vào nhãn cũ cần được rà soát.

### 11.2. Metric relabeling chỉ là biện pháp giảm thiểu có giới hạn

Prometheus cho phép `metric_relabel_configs` xử lý các sample sau scrape, trước khi ingest. Nếu có một metric gây quá tải nghiêm trọng và chưa thể sửa ứng dụng ngay, có thể **tạm thời bỏ toàn bộ metric đó** tại ingress:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-api.internal:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "http_requests_by_user_total"
        action: drop
```

Đây là ví dụ khẩn cấp: khi áp dụng, Prometheus sẽ **không còn ingest metric đó**, khiến mọi dashboard/alert phụ thuộc nó mất dữ liệu. Vì metric relabeling chạy sau scrape, nó cũng **không giảm chi phí tạo labelset trong ứng dụng hoặc chi phí chuyển và parse phản hồi scrape**.

Không tự động áp dụng:

```yaml
# Không dùng như giải pháp mặc định cho vấn đề này:
metric_relabel_configs:
  - action: labeldrop
    regex: "user_id|request_id|url"
```

Việc bỏ nhãn sau khi exporter đã tạo nhiều series có thể khiến **những series vốn khác nhau trùng cùng tên metric và labelset tại một lần scrape**, tạo duplicate samples hoặc lỗi ingest, và phá vỡ cách đếm. Nếu tất cả counter đều được khởi tạo theo user mà ta xóa `user_id`, các counter riêng không tự biến thành một counter tổng hợp đúng nghĩa. Hãy sửa phép đo tại nguồn hoặc tạo một metric tổng hợp riêng từ phía ứng dụng.

### 11.3. Giới hạn scrape là hàng rào, không phải thiết kế tốt

Prometheus có các tùy chọn giới hạn như:

- `sample_limit`: giới hạn số sample được chấp nhận trong một lần scrape sau metric relabeling.
- `label_limit`: giới hạn số nhãn trên mỗi sample.
- `label_name_length_limit` và `label_value_length_limit`: giới hạn độ dài tên/giá trị nhãn.

Các giới hạn giúp phát hiện hoặc ngăn một số scrape gây quá tải. Chúng **không tự chặn một nhãn có hàng triệu giá trị khác nhau** nếu từng sample vẫn có số nhãn và độ dài hợp lệ. Việc vượt giới hạn có thể làm scrape bị coi là thất bại; cần có alert/monitoring tương ứng.

Không tăng tài nguyên hoặc nới giới hạn vô thời hạn để che một nhãn không có giới hạn giá trị.

## 12. Thay thế nhu cầu truy vết cá nhân bằng logs, traces và exemplars

Ba hệ thống observability bổ sung cho nhau:

| Công cụ | Câu hỏi phù hợp | Mức chi tiết |
| --- | --- | --- |
| **Metrics** | “Trong 5 phút, bao nhiêu request/s, lỗi %, p95 theo route?” | Tổng hợp nhiều request; labelset hữu hạn |
| **Logs** | “Request này bị từ chối vì điều kiện nào? Đã xảy ra sự kiện gì?” | Sự kiện riêng, có thể kèm correlation ID |
| **Traces** | “Request đi qua các service/span nào, chậm ở bước nào?” | Luồng thực thi cụ thể |
| **Exemplars** | “Từ điểm quan sát histogram này có thể mở trace tiêu biểu nào?” | Tham chiếu từ metric sang quan sát cụ thể |

Một đường đi phổ biến:

```mermaid
flowchart LR
    A["Ứng dụng"] --> B["Metrics: route, method, status_class"]
    A --> C["Structured logs: request_id theo chính sách"]
    A --> D["Traces: trace_id và spans"]
    B --> E["Prometheus"]
    E --> F["Grafana: dashboard và alerts"]
    D --> G["Trace backend"]
    F -. "Exemplar / trace link" .-> G
    C --> H["Log backend"]
```

Chẳng hạn, dashboard cho biết route `/orders/{order_id}` có p99 xấu. Người vận hành chọn một exemplar có trace ID, mở hệ thống tracing và xem request cụ thể bị chậm ở database hay RPC. Như vậy metrics vẫn có cardinality thấp nhưng việc điều tra không mất đi chi tiết.

Nếu cần theo dõi chất lượng theo nhóm khách hàng, dùng phân khúc hữu hạn đã được phê duyệt; nếu cần điều tra một user cụ thể, truy vấn hệ thống sự kiện với quyền truy cập và retention phù hợp. Không sao chép nguyên log attribute sang metric labels một cách tự động.

## 13. Tác động tới recording rules, alerting và dashboard Grafana

Cardinality cao không chỉ ảnh hưởng nơi lưu dữ liệu mà còn làm sai thiết kế truy vấn và cảnh báo.

### 13.1. Recording rules có thể nhân thêm series

Ví dụ recording rule chuẩn hóa throughput theo route:

```yaml
groups:
  - name: checkout-metrics
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
```

Rule này chủ động chỉ giữ `job` và `route`, phù hợp cho dashboard tổng hợp. Tuy nhiên, nó **không xóa cardinality đầu vào**: Prometheus vẫn phải ingest và đọc các series bị phân mảnh theo user/request trước khi tính tổng. Recording rule cũng tạo thêm series cho kết quả đã ghi.

### 13.2. Alert theo user/request dễ gây nhiễu

Nếu alert group theo `request_id`, một lỗi chung có thể phát sinh rất nhiều alert riêng. Điều này tăng tải alert evaluation, routing và khiến người trực khó nhận ra sự cố thật. Alert thường nên group theo đối tượng có thể hành động như `service`, `route`, `cluster` hoặc `instance`, tùy mục tiêu.

Ví dụ cảnh báo tỷ lệ lỗi 5xx của dịch vụ:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHTTP5xxHigh
        expr: |
          (
            sum by (job) (
              rate(http_requests_total{
                job="checkout-api",
                status_class="5xx"
              }[5m])
            )
            /
            sum by (job) (
              rate(http_requests_total{job="checkout-api"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ lỗi HTTP 5xx của checkout-api vượt 5%"
```

Đây là mẫu cảnh báo minh họa; trong môi trường production cần thêm điều kiện lưu lượng tối thiểu, cách xử lý mẫu số bằng 0, quy ước loại request và cửa sổ đánh giá phù hợp. Không thêm nhãn động theo user vào alert.

### 13.3. Dashboard phải phân biệt route và URL thật

Trong Grafana, dropdown theo `route` chỉ hữu ích nếu tập giá trị có giới hạn. Nếu dashboard phải liệt kê hàng trăm nghìn đường dẫn, biến template, autocomplete và truy vấn dễ quá tải.

Tên route chuẩn hóa cũng làm dashboard nhất quán giữa các lần rollout: `/orders/{order_id}` không thay đổi khi ID bản ghi thay đổi. Một query như `sum by (route) (rate(...))` có thể xem xu hướng lâu dài thay vì hàng loạt đường ngắn hạn không liên quan.

## 14. Bài thực hành: chuẩn hóa metric của hệ thống đặt hàng

Một API cung cấp các endpoint:

```text
GET  /api/orders/4381
GET  /api/orders/4382?expand=items
POST /api/orders
GET  /api/customers/1201/orders/4381
GET  /this-route-does-not-exist/anything
```

Instrumentation cũ dùng:

```text
http_requests_total{
  user_id="1201",
  request_id="req-fb93",
  url="/api/orders/4382?expand=items",
  method="GET",
  status="200"
} 1
```

Yêu cầu mới: giám sát requests/s theo route, lỗi 5xx theo route, độ trễ p95 theo route và truy vết được request riêng qua logs/traces.

### 14.1. Thiết kế nhãn mới

Chọn:

```text
method="GET"
route="/api/orders/{order_id}"
status_class="2xx"
```

Các route template hợp lệ gồm:

```text
/api/orders/{order_id}
/api/orders
/api/customers/{customer_id}/orders/{order_id}
unmatched
```

Giữ `user_id` và `request_id` trong hệ thống sự kiện theo chính sách cần thiết; không cho chúng đi vào labelset metrics.

### 14.2. Phép thử trước khi triển khai

1. Gửi 100 request GET đến `/api/orders/{order_id}` với 100 ID khác nhau. Metric counter sau cùng chỉ tăng giá trị trên các labelset route/method/status tương ứng, **không tạo 100 series mới theo ID**.
2. Gửi các URL giống nhau nhưng khác query string, kiểm tra label `route` vẫn là template.
3. Gửi nhiều path không tồn tại, bảo đảm tất cả dùng `route="unmatched"` hoặc quy ước có giới hạn.
4. Đảm bảo nội dung `/metrics` không chứa `user_id`, `request_id`, query token hoặc ID động trong nhãn.
5. Kiểm tra `http_request_duration_seconds_bucket`, `_sum` và `_count` có nhãn đúng; truy vấn p95 theo `route` cho kết quả hợp lý.
6. Sau triển khai, so sánh series trong TSDB, tốc độ tạo series, số mẫu scrape và thời gian query với đường cơ sở.
7. Xác nhận dashboard và alert mới sử dụng `route` chuẩn hóa, còn logs/traces vẫn cho phép tìm request bằng correlation ID theo quyền truy cập phù hợp.

### 14.3. Câu hỏi tự đánh giá

**Câu 1.** Hai request có ID khác nhau nhưng cùng `method`, `route` và `status_class` nên làm tăng số series bao nhiêu?

*Gợi ý:* Nếu mọi nhãn khác cũng giống nhau và counter đã tồn tại, không cần series mới; chỉ tăng giá trị counter.

**Câu 2.** Vì sao hash `user_id` rồi đưa vào nhãn không giải quyết cardinality?

*Gợi ý:* Hash ổn định của từng user vẫn có số giá trị gần bằng số user; còn có nguy cơ liên kết dữ liệu.

**Câu 3.** Vì sao `labeldrop` xóa `request_id` tại Prometheus có thể gây lỗi dù số nhãn cuối ít hơn?

*Gợi ý:* Nhiều series gốc có thể bị ép thành cùng labelset trong một lần scrape, dẫn đến mẫu trùng và mất nghĩa của counter.

**Câu 4.** Nếu muốn xem chính xác URL gây lỗi cho request `req-123`, nên tìm ở đâu?

*Gợi ý:* Structured logs hoặc traces có correlation ID, với kiểm soát thông tin nhạy cảm; metrics trả lời thống kê của nhóm route.

**Câu 5.** Với 9 bucket hữu hạn, 4 instance, 5 route và 3 method, classic histogram có bao nhiêu series tối đa nếu mọi tổ hợp đều xuất hiện và không có nhãn khác?

```text
(9 + 3) × 4 × 5 × 3 = 720 series
```

## 15. Những điểm cần ghi nhớ

- Một time series là **metric name + labelset**. Thêm một nhãn có nhiều giá trị làm tăng số tổ hợp nhãn, có thể nhân với các chiều khác.
- `user_id` thường gây high cardinality và tạo rủi ro lộ thông tin; hash ID không làm giảm số giá trị một cách đáng kể.
- `request_id` được tạo gần như cho từng request nên có thể gây **series churn** cực mạnh.
- URL chưa chuẩn hóa chứa path parameter, query string hoặc giá trị động làm số series tăng và có thể rò rỉ token.
- Với HTTP metrics, ưu tiên **route template** có tập giá trị hữu hạn, phương thức HTTP được phân loại và nhóm trạng thái; xử lý 404 bằng giá trị `unmatched`.
- Dùng **logs, traces và exemplars** khi cần tìm một request cụ thể. Metrics nên tập trung vào các thống kê có thể tổng hợp.
- Sửa instrumentation tại nguồn là giải pháp chính. `metric_relabel_configs` và giới hạn scrape chỉ giúp giảm một số tác động và có rủi ro mất dữ liệu hoặc lỗi ingest.
- Theo dõi đồng thời **số series, tốc độ tạo series, số sample scrape, duration scrape và chi phí query**; kiểm tra cả dashboards và alerts sau khi đổi schema nhãn.

### Tài liệu tham khảo

- [Prometheus — Instrumentation: Do not overuse labels](https://prometheus.io/docs/practices/instrumentation/#do-not-overuse-labels).
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/).
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/).
- [Prometheus — Configuration: metric relabeling và scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
