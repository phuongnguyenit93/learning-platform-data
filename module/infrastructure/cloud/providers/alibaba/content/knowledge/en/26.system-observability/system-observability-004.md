# Logstore, index, truy vấn và thời hạn lưu log trong Alibaba Cloud Simple Log Service

## 1. Mục tiêu học tập và bối cảnh

Khi một ứng dụng Java/Spring Boot chạy trên Elastic Compute Service (ECS), Container Service for Kubernetes (ACK) hoặc các dịch vụ compute khác của Alibaba Cloud, log là một nguồn dữ liệu quan trọng để điều tra lỗi, theo dõi hoạt động và kiểm toán thao tác. Tuy nhiên, việc “đã ghi log” chưa có nghĩa là có thể tìm ra request lỗi trong vài giây, phân tích tỷ lệ lỗi theo thời gian hoặc truy xuất lại sự kiện cách đây nhiều tháng. Khả năng đó phụ thuộc vào **cách tổ chức Logstore, cấu hình index, câu truy vấn và thời hạn lưu dữ liệu**.

**Simple Log Service (SLS)**, còn được gọi là Log Service, cung cấp hạ tầng thu thập, lưu trữ, tìm kiếm, phân tích và quản lý vòng đời log trên Alibaba Cloud. Bài này nằm trong chương **Quan sát hệ thống** của module `CLOUD_PROVIDERS_ALIBABA`: người học sử dụng SLS để vận hành ứng dụng an toàn, giám sát hiệu năng và kiểm soát chi phí bên cạnh các dịch vụ ECS, VPC, OSS, cơ sở dữ liệu và container.

Sau bài học, người học có thể:

1. Phân biệt `Project`, `Logstore`, cơ chế thu thập log, `Index` và vùng dữ liệu được phép truy vấn.
2. Thiết kế schema log có cấu trúc cho ứng dụng Java và chọn index phù hợp với nhu cầu tìm kiếm hoặc SQL analytics.
3. Viết truy vấn tìm log lỗi, lọc theo request ID, thống kê HTTP status, tính p95 latency và phân tích xu hướng theo thời gian.
4. Thiết lập **retention**, phân biệt thời gian lưu dữ liệu với khoảng thời gian đang chọn trên giao diện truy vấn, và giải thích tác động của việc thay đổi retention.
5. Lập kế hoạch phân quyền RAM, bảo vệ dữ liệu nhạy cảm, giám sát ingestion và ước tính chi phí.

Tình huống xuyên suốt: hệ thống bán hàng có ứng dụng `order-api` chạy Spring Boot trong ACK, ghi log JSON ra stdout. Mục tiêu là tra cứu request trả về HTTP 500, tìm nguyên nhân từ `trace_id` và xác định tỷ lệ lỗi của dịch vụ trong 15 phút gần nhất.

## 2. Logstore nằm ở đâu trong kiến trúc SLS?

```mermaid
flowchart LR
    A[Spring Boot / Nginx trên ECS hoặc ACK] --> B[LoongCollector / Logtail / SDK]
    B --> C[Simple Log Service: Project]
    C --> D[Logstore: order-api-prod]
    D --> E[Dữ liệu log & thời hạn lưu]
    D --> F[Full-text / Field Index]
    F --> G[Search & Analysis: bộ lọc + SQL]
    G --> H[Dashboard / Alert / Điều tra sự cố]
    E --> I[Hết retention: tự loại bỏ dữ liệu]
```

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Project** | Đơn vị tổ chức và cô lập tài nguyên SLS, gắn với region và phạm vi quản lý quyền | `commerce-prod` |
| **Logstore** | Vùng lưu trữ, truy vấn và cấu hình vòng đời cho một dòng hoặc nhóm log | `order-api-prod` |
| **Log event** | Một sự kiện đã thu thập, gồm thời gian và các trường nội dung | Một HTTP request thất bại |
| **Collector** | Đọc file, container stdout hoặc nguồn khác rồi chuyển log vào SLS | LoongCollector/Logtail hoặc SDK |
| **Index** | Cấu trúc phục vụ tìm kiếm và phân tích nội dung log | `level` (text), `status_code` (long) |
| **Search & Analysis** | Giao diện/API tìm kiếm, lọc và phân tích log | `status_code>=500 | SELECT ...` |
| **Retention** | Khoảng thời gian log được giữ trong Logstore | 30 ngày cho log ứng dụng thông thường |

Mối quan hệ cơ bản là **một Project chứa nhiều Logstore**. Có thể tách Logstore theo hệ thống, môi trường và mục đích: `order-api-prod`, `payment-api-prod`, `gateway-access-prod`, `audit-prod`. Tách hợp lý giúp đặt retention riêng, giảm nhầm lẫn khi truy vấn và giới hạn quyền của nhóm vận hành.

Không nên mặc định tạo một Logstore cho từng pod, từng ngày hay từng request. Logstore **không tự tạo thư mục theo ngày/tháng**; việc phân tích theo thời gian dựa trên timestamp của sự kiện và khoảng thời gian người dùng chọn. Số replica biến động của ACK thường được biểu diễn bằng các trường `pod_name`, `namespace`, `service` trong cùng một Logstore phù hợp.

### 2.1. Logstore Standard và Query

SLS có những loại Logstore với phạm vi tính năng khác nhau:

| Loại | Điểm mạnh | Giới hạn/cân nhắc |
| --- | --- | --- |
| **Standard** | Tìm kiếm và **phân tích SQL**, dùng cho thống kê, dashboard, cảnh báo và vận hành thời gian thực | Khả năng phân tích/index có cơ chế tính phí tùy billing mode |
| **Query** | Phù hợp nhu cầu truy xuất theo từ khóa, lưu log và điều tra khi ít cần phân tích | **Không hỗ trợ phân tích SQL** như `SELECT ... GROUP BY ...` |

Với yêu cầu tính tỷ lệ lỗi và p95 của `order-api`, lựa chọn **Standard Logstore**. Với kho log kiểm toán chỉ cần tìm kiếm từ khóa và có phương án lưu trữ phù hợp, có thể cân nhắc Query sau khi xác nhận tính năng còn đáp ứng yêu cầu kiểm toán. Cấu hình billing, giá và tính năng khả dụng cần đối chiếu với region, chế độ thanh toán hiện hành.

## 3. Thiết kế log có cấu trúc trước khi tạo index

Index hoạt động tốt khi dữ liệu có tên trường, kiểu dữ liệu và ý nghĩa nhất quán. Log dạng câu văn tự do dễ ghi nhưng khó thống kê. Trong ứng dụng Spring Boot, ưu tiên JSON một dòng cho mỗi sự kiện (JSON Lines), tách trường quan trọng thay vì chỉ viết một `message` dài.

Ví dụ **một log JSON minh họa** từ `order-api`:

```json
{
  "timestamp": "2026-11-29T06:20:18.312Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "prod",
  "instance_id": "order-api-7f9d9d48bb-nzq2v",
  "trace_id": "8eaf6b7d209b49d68f8f327be234891b",
  "request_id": "req-b6fa8b7a",
  "http_method": "POST",
  "route": "/api/orders",
  "status_code": 500,
  "latency_ms": 734.5,
  "error_type": "DatabaseTimeoutException",
  "message": "Timeout while creating order"
}
```

Ví dụ trên là bản đã chuẩn hóa và không chứa dữ liệu cá nhân. Khi thu thập thực tế, Logtail/LoongCollector cần được cấu hình **parse JSON thành các field riêng** hoặc thực hiện bước xử lý tương đương. Nếu collector chỉ đẩy nguyên chuỗi vào `content`, thì `status_code` và `latency_ms` có thể không tồn tại như trường độc lập để tạo field index.

| Trường | Kiểu dữ liệu mong muốn | Mục đích |
| --- | --- | --- |
| `timestamp` | Chuỗi ISO 8601 | Thời gian nghiệp vụ; nhất quán múi giờ UTC hoặc có offset |
| `level` | text | Tìm `ERROR`, `WARN`, `INFO` |
| `service`, `environment`, `route` | text | Lọc theo dịch vụ, môi trường, nhóm API |
| `trace_id`, `request_id` | text | Ghép log trong một request, kết nối với tracing |
| `status_code` | long | Tìm HTTP lỗi bằng biểu thức số và thống kê |
| `latency_ms` | double | Tính p95/p99, phát hiện request chậm |
| `error_type` | text | Nhóm lỗi theo nguyên nhân |
| `message` | text | Mô tả lỗi để tìm từ khóa khi cần |

**Không log** access token, mật khẩu, API key, số thẻ, thông tin định danh nhạy cảm hoặc toàn bộ request/response mặc định. Hash, mask hoặc loại bỏ dữ liệu theo yêu cầu nghiệp vụ và pháp lý. `request_id` có thể dùng để ghép log mà không cần ghi thông tin cá nhân.

Trong Java, có thể sử dụng **MDC (Mapped Diagnostic Context)** hoặc thư viện tracing để đưa `trace_id`/`request_id` vào mọi sự kiện được sinh trong thời gian xử lý request. Chú ý context propagation khi đi qua executor/async task; nếu bỏ qua, log bất đồng bộ có thể mất correlation ID. Cấu hình Logback/Log4j2 cho JSON logging phải phù hợp phiên bản Spring Boot và thư viện của dự án.

### 3.1. Timestamp sự kiện, thời điểm nhận log và múi giờ

Cần phân biệt `timestamp` do ứng dụng tạo, timestamp SLS dùng cho tìm kiếm theo thời gian (các trường hệ thống như `__time__`) và thời điểm log được hệ thống tiếp nhận. Collector/SDK có thể ánh xạ thời gian sự kiện hoặc dùng thời gian thu thập tùy cấu hình. Nếu máy chủ lệch giờ hoặc collector bị backlog, hai thời điểm khác nhau đáng kể.

Để điều tra chính xác, đồng bộ NTP, giữ timestamp theo UTC hoặc kèm offset, chọn cùng timezone khi đối chiếu dashboard và kiểm tra cách parser gán thời gian cho SLS. **Khoảng thời gian trên trang Query & Analysis phải bao trùm timestamp mà SLS sử dụng**, không nhất thiết trùng thời điểm quan sát dòng log trên console.

## 4. Tạo Logstore và đưa log từ ứng dụng lên SLS

### 4.1. Quy trình trên Console

1. Mở [Simple Log Service Console](https://sls.console.alibabacloud.com/), chọn đúng **region**, mở hoặc tạo **Project** phục vụ hệ thống.
2. Trong `Log Storage` → `Logstores`, tạo Logstore, ví dụ `order-api-prod`.
3. Chọn **Standard** để có cả tìm kiếm và phân tích SQL. Chọn billing mode phù hợp (ví dụ pay-by-feature hoặc pay-by-ingested-data theo chế độ hiện có).
4. Đặt **Data Retention Period** theo chính sách của nhóm, ví dụ 30 ngày; xác nhận shard, auto sharding và các tùy chọn lifecycle/storage tier nếu có.
5. Lưu và cấu hình nguồn thu thập từ ECS/ACK/nguồn ứng dụng phù hợp. Xác nhận log mới xuất hiện đúng Logstore.
6. Bật index rồi kiểm tra lại khả năng truy vấn sau khi index được áp dụng.

Một số tên menu và cơ chế collector có thể thay đổi theo giao diện/region. Tên Logstore phải duy nhất trong Project; không thể đổi tên trực tiếp sau khi đã tạo. Khi triển khai theo IaC/API, giữ cấu hình Project, Logstore, index và retention trong bản quản lý cấu hình để dễ audit và phục hồi.

### 4.2. Thu thập log từ ECS và ACK

| Nguồn | Cách tiếp cận | Kiểm chứng quan trọng |
| --- | --- | --- |
| Spring Boot trên ECS ghi file | Cài và cấu hình **LoongCollector/Logtail** đọc file theo đường dẫn, parse JSON, gửi vào Logstore | Collector có thể đọc file, quyền thư mục, log rotation, network |
| Spring Boot trong ACK ghi stdout | Cấu hình tích hợp SLS/collector cho container logs, gắn thông tin pod/namespace/service | Container được chọn đúng, collector có quyền, không mất log khi pod rotate |
| Nginx/ALB hoặc dịch vụ Alibaba Cloud khác | Sử dụng phương thức log delivery/tích hợp SLS mà dịch vụ hỗ trợ | Đúng Project/Logstore, định dạng trường và phí delivery |
| Ứng dụng tự gửi qua SDK/API | Dùng SDK SLS, có batch/buffer/retry hợp lý | Không block luồng request, bảo vệ credential, xử lý giới hạn gửi |

Đối với ứng dụng Java container, **ghi stdout có cấu trúc và để collector thu thập** thường giảm coupling giữa logic ứng dụng với hạ tầng log. Tuy nhiên phải đặt chính sách rotate/buffer và theo dõi collector. Trong ECS ghi file, cần cấu hình xử lý đổi tên file/truncate theo cơ chế collector để giảm khả năng mất hoặc đọc trùng bản ghi khi xoay log.

Không suy diễn rằng log đến SLS ngay tức thì: pipeline gồm app → buffer/file → collector → mạng → ingest → index. Chênh lệch giữa thời gian phát sinh và thời gian có thể tìm kiếm là một chỉ số nên giám sát khi hệ thống cần điều tra gần thời gian thực.

## 5. Index: điều kiện để tìm kiếm và phân tích

Log được lưu trong Logstore **không đồng nghĩa đã có index dùng được**. SLS sử dụng index để tìm kiếm và phục vụ truy vấn. Hai kiểu quan trọng là **full-text index** và **field index**.

### 5.1. Full-text index

Full-text index chia nội dung văn bản thành các từ khóa (term) theo delimiter để tìm nhanh như `Timeout`, `ERROR` hoặc `DatabaseTimeoutException`. Một truy vấn chỉ gồm `Timeout` sẽ tìm từ khóa trong các trường văn bản được index theo cấu hình.

**Đặc điểm và giới hạn:**

- Phù hợp tra cứu nhanh khi chưa biết field chứa từ khóa.
- Không tự biến chuỗi số trong `message` thành một cột số cho SQL; muốn tính p95 hoặc lọc `latency_ms>500`, phải có field index số đúng kiểu.
- Việc tách từ dựa trên delimiter, case sensitivity và tùy chọn xử lý ngôn ngữ. Nếu delimiter chứa `/`, ví dụ đường dẫn `/api/orders` có thể bị tách thành các token; truy vấn nguyên đường dẫn và truy vấn từ khóa có kết quả khác nhau.
- Bật full-text trên mọi trường dài có thể tăng kích thước index và chi phí; chỉ bật theo nhu cầu tìm kiếm.

### 5.2. Field index

Field index dựa trên tên trường và kiểu dữ liệu. SLS hỗ trợ `text`, `long`, `double` và `JSON` (cấu hình index trên phần tử JSON theo khả năng hỗ trợ).

| Field | Kiểu index | Enable Analytics? | Mục đích |
| --- | --- | --- | --- |
| `level` | text | Có | `level:ERROR` và `GROUP BY level` |
| `service` | text | Có | Lọc/đếm theo service |
| `environment` | text | Có | Tách staging/prod |
| `route` | text | Có | Nhóm theo endpoint mẫu, hạn chế giá trị ID động |
| `trace_id` | text | Tùy nhu cầu | Truy vấn chính xác request liên quan; không nhất thiết tổng hợp |
| `status_code` | long | Có | `status_code>=500`, `GROUP BY status_code` |
| `latency_ms` | double | Có | `latency_ms>500`, `avg`, `approx_percentile` |
| `error_type` | text | Có | Thống kê loại lỗi |
| `message` | text | Tùy nhu cầu | Tìm chuỗi hoặc hiển thị trong báo cáo |

**Enable Analytics** phải được bật cho các field dùng trong `SELECT`/`GROUP BY` khi cấu hình field index theo yêu cầu của SLS. Nếu chỉ bật full-text index mà chạy `* | SELECT status_code, count(*) ...`, kết quả có thể không đúng kỳ vọng vì không có trường được lập chỉ mục ở kiểu phù hợp.

Một lưu ý quan trọng: khi cả full-text và field index cùng áp dụng cho một trường, **field index có độ ưu tiên cao hơn**. Nếu `latency_ms` được index là `text` thay vì `double`, phép so sánh phạm vi dạng số có thể không hoạt động như dự định. Khi đổi kiểu từ text sang số, cần xác nhận reindex dữ liệu cũ theo hướng dẫn dịch vụ.

### 5.3. Bật index và phạm vi hiệu lực

Trong Logstore chọn `Query & Analysis` → `Enable Index`, bật full-text nếu muốn tìm từ khóa, và tạo field index cho các field có nhu cầu lọc/phân tích. Có thể dùng tùy chọn tự sinh field index từ log mẫu làm bước khởi tạo, sau đó **rà lại kiểu dữ liệu**, nhất là trường số và timestamp.

> **Điểm dễ bỏ sót:** Index mới hoặc index vừa sửa thường có độ trễ áp dụng khoảng một phút và **chỉ lập chỉ mục cho log mới tiếp nhận**. Muốn dữ liệu lịch sử được tìm kiếm theo index mới, cần dùng quy trình **reindex** được SLS hỗ trợ. Thay đổi index hôm nay không đồng nghĩa mọi log 20 ngày trước tự có trường mới để truy vấn.

Với Logstore do dịch vụ Alibaba Cloud khác quản lý, các index mặc định có thể được dùng bởi dashboard/alert sẵn có. Thao tác xóa hoặc đổi index của Logstore chuyên dụng có thể làm hỏng dashboard/alert hiện hữu; cần kiểm tra trách nhiệm quản lý trước khi thay.

## 6. Cú pháp truy vấn SLS: Search và SQL Analysis

Trên trang `Query & Analysis`, trước tiên chọn **time range** (ví dụ `Last 15 Minutes`) và Logstore. SLS hỗ trợ hai phần cú pháp phân tách bằng dấu `|`:

```text
<search expression> | <SQL analytic statement>
```

Phần **Search** lọc log nhờ index. Phần **SQL** tổng hợp dữ liệu sau bước tìm kiếm và cần Standard Logstore cùng field index thích hợp. Nếu chỉ tìm log, không cần dấu `|` và SQL. Dấu `*` nghĩa là không áp điều kiện tìm kiếm, vẫn chịu giới hạn time range đang chọn.

### 6.1. Truy vấn tìm kiếm cơ bản

Giả sử đã có các field index nêu trên:

```text
# Mọi log thuộc time range đã chọn
*

# Tìm log có từ khóa Timeout (cần full-text index thích hợp)
Timeout

# Tìm log cấp ERROR của một dịch vụ
level:ERROR and service:order-api

# Tra một request theo trace ID (index text, giá trị nguyên vẹn)
trace_id:8eaf6b7d209b49d68f8f327be234891b

# Request có HTTP status 5xx (field index long)
status_code>=500 and status_code<600

# Request mất hơn 500 ms, ở production (field index double/text)
latency_ms>500 and environment:prod
```

Các dòng bắt đầu bằng `#` trong ví dụ chỉ là **chú thích tài liệu**, không phải cú pháp bắt buộc được dán vào ô truy vấn SLS. Hãy chạy từng dòng không chú thích riêng biệt. Nếu trường hoặc giá trị chứa ký tự đặc biệt (dấu cách, dấu gạch ngang, dấu hai chấm...), cách trích dẫn và delimiter có thể ảnh hưởng kết quả; tham khảo cú pháp field search của SLS và thử trên dữ liệu mẫu trước khi dùng trong alert.

### 6.2. Thống kê log theo level

```sql
* | SELECT level, COUNT(*) AS total
    GROUP BY level
    ORDER BY total DESC
    LIMIT 20
```

Query trả về tổng số log từng level trong time range của Logstore. Lưu ý `COUNT(*)` đếm **bản ghi log**, không phải request HTTP nếu ứng dụng ghi nhiều dòng cho một request. Để xác định tỷ lệ lỗi HTTP, cần dữ liệu **mỗi request một bản ghi** hoặc thiết kế phép đếm distinct request phù hợp.

### 6.3. Tỷ lệ HTTP 5xx theo phút

Giả sử `order-api` ghi một event tóm tắt cho mỗi request với `status_code` là kiểu `long`. SQL phân nhóm theo thời điểm SLS của log:

```sql
service:order-api and environment:prod |
SELECT
  date_trunc('minute', __time__) AS minute,
  COUNT(*) AS total_requests,
  COUNT_IF(status_code >= 500 AND status_code < 600) AS server_errors,
  ROUND(
    100.0 * COUNT_IF(status_code >= 500 AND status_code < 600) / COUNT(*),
    2
  ) AS error_rate_pct
GROUP BY minute
ORDER BY minute ASC
LIMIT 1000
```

Giá trị `error_rate_pct` là phần trăm HTTP 5xx trong số event request tóm tắt được index trong time range. Các response HTTP 4xx thường cần phân tích riêng theo nghiệp vụ; một HTTP 400 do validation không nhất thiết phản ánh lỗi server. Khi hệ thống có retry, cần phân biệt số HTTP attempt và số giao dịch nghiệp vụ thành công.

### 6.4. Tính p95/p99 độ trễ và tìm endpoint chậm

```sql
service:order-api and environment:prod |
SELECT
  route,
  COUNT(*) AS total_requests,
  ROUND(AVG(latency_ms), 2) AS avg_ms,
  ROUND(APPROX_PERCENTILE(latency_ms, 0.95), 2) AS p95_ms,
  ROUND(APPROX_PERCENTILE(latency_ms, 0.99), 2) AS p99_ms
GROUP BY route
HAVING COUNT(*) >= 20
ORDER BY p95_ms DESC
LIMIT 20
```

`APPROX_PERCENTILE` cho kết quả **xấp xỉ** percentile, phù hợp cho khối lượng log lớn. Điều kiện `HAVING COUNT(*) >= 20` chỉ minh họa cách tránh diễn giải phân vị từ nhóm quá ít mẫu, chưa đủ để tạo một chính sách thống kê chung. Trước khi kết luận API chậm, cần đối chiếu định nghĩa `latency_ms`: thời gian xử lý ứng dụng, thời gian đầu cuối gateway hay một thời điểm khác. Cần dùng cùng một đơn vị (ms) giữa các log.

### 6.5. Tìm loại lỗi phổ biến nhất

```sql
level:ERROR and service:order-api |
SELECT
  error_type,
  COUNT(*) AS errors
GROUP BY error_type
ORDER BY errors DESC
LIMIT 10
```

Sau khi thấy `DatabaseTimeoutException` tăng, tìm `trace_id` tương ứng và đối chiếu truy vết phân tán, metric pool connection, RDS và log hệ thống. Truy vấn log giúp **xác định sự kiện và tương quan**, nhưng không tự chứng minh nguyên nhân; cần so sánh theo thời gian với các chỉ số khác.

### 6.6. Truy vấn SQL với điều kiện thời gian

Thông thường người dùng giới hạn thời gian bằng bộ chọn `Last 15 Minutes` trên console. Trong SQL có thể tiếp tục lọc bằng `__time__` khi cần:

```sql
* | SELECT COUNT(*) AS request_events
    WHERE __time__ >= to_unixtime(current_timestamp) - 900
```

Tuy nhiên, **điều kiện SQL không thể đưa các log ngoài time range của request/console hoặc ngoài retention quay lại**. Ví dụ muốn tìm dữ liệu 7 ngày trước thì trước hết phải chọn cửa sổ tìm kiếm bao phủ 7 ngày trước. Cẩn thận múi giờ và việc timestamp của event được collector gán như thế nào.

### 6.7. Khi kết quả khác kỳ vọng

| Triệu chứng | Khả năng thường gặp | Bước kiểm tra |
| --- | --- | --- |
| Log thô thấy trên nguồn nhưng không thấy trong SLS | Collector chưa đẩy, sai region/Project/Logstore hoặc parser lỗi | Kiểm tra trạng thái collector, logs, quyền, mạng và đường dẫn |
| Log đến SLS nhưng tìm `ERROR` không ra | Full-text chưa bật, delimiter/case khác hoặc index chưa áp dụng | Xem Index Attributes, thử log mới, kiểm tra `level` index |
| `status_code>=500` không trả kết quả | `status_code` chưa được parse hoặc index sai kiểu (text) | Xem log content, schema và field index `long` |
| Query SQL không chạy | Dùng Query Logstore hoặc thiếu field index/Enable Analytics | Xác minh loại Logstore và cấu hình index |
| SQL chỉ có số liệu từ gần đây | Index mới áp dụng cho log mới | Reindex dữ liệu lịch sử nếu cần và được hỗ trợ |
| Không tìm được log cũ | Hết retention, sai time range hoặc event timestamp lệch | Xem TTL, thời gian event, số liệu ingest và lịch sử đổi retention |
| Thống kê lỗi bất thường | Log nhiều dòng/request hoặc ghi thiếu request success | Kiểm chứng mô hình event, sampling và số request từ gateway |

## 7. Retention: log được giữ trong bao lâu?

**Retention của Logstore** quyết định khoảng thời gian dữ liệu tồn tại trước khi được hệ thống xử lý hết hạn. Đây là một thiết lập **lifecycle của dữ liệu**, khác với việc chọn `Last 15 Minutes`, `Last 24 Hours` hay khung thời gian tùy ý trên trang tìm kiếm.

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Data Retention Period | 30 ngày | Log được giữ tối đa theo chính sách vòng đời hiện có |
| Time range ở trang Search | 15 phút | Chỉ lọc log để hiển thị/phân tích trong khoảng này |
| Index visibility | Sau khi lập chỉ mục | Quy định bản ghi/trường nào có thể tìm được qua index |
| Storage tier | Hot / Infrequent Access / Archive nếu bật | Quyết định lớp lưu trữ, đặc tính truy cập và chi phí |
| Export/Archive ngoài Logstore | OSS hoặc đích hỗ trợ | Một bản dữ liệu riêng với lifecycle và chính sách khôi phục riêng |

Theo tài liệu quản lý Logstore, thời hạn theo số ngày thường trong khoảng **1–3650 ngày**; một số giao diện/API có tùy chọn **Permanent Storage**, và tài liệu CLI cũng mô tả `3650` là giá trị quy ước cho lưu vĩnh viễn. Giá trị mặc định khi tạo Logstore là **30 ngày** trong luồng tạo cơ bản. Với yêu cầu lưu lâu dài, hãy chọn đúng tùy chọn mà loại Logstore và API hiện tại hỗ trợ, rồi **xác nhận lại trong thuộc tính Logstore** thay vì chỉ suy luận từ một con số.

### 7.1. Cách cấu hình retention

1. Vào `Project` → `Log Storage` → `Logstores`.
2. Chọn Logstore cần đổi, mở **Modify/Logstore Attributes**.
3. Thay `Data Retention Period` hoặc tùy chọn lưu vĩnh viễn theo chính sách đã phê duyệt.
4. Lưu, mở lại thuộc tính để xác nhận giá trị đã áp dụng.
5. Ghi lại ai đổi, vì sao đổi và thời điểm đổi; kiểm tra dashboard/alert và yêu cầu kiểm toán liên quan.

**Rủi ro quan trọng:** SLS không cung cấp thao tác tùy ý xóa từng bản ghi log theo cách xóa từng hàng database; hệ thống xóa dữ liệu hết hạn theo retention. **Giảm retention có thể khiến log cũ vượt ngưỡng mới bị xóa trong khoảng thời gian ngắn (tài liệu hướng dẫn nêu trong vòng một giờ)**. Dữ liệu đã bị xóa không thể khôi phục chỉ bằng tăng retention sau đó. Việc xóa cả Logstore cũng làm mất dữ liệu trong Logstore và không thể hoàn tác. Vì thế nên kiểm tra yêu cầu pháp lý, audit, incident response và phương án lưu bản sao trước khi giảm TTL hoặc xóa Logstore.

### 7.2. Chọn TTL theo nhu cầu thay vì dùng một giá trị cho tất cả

| Dòng log | TTL minh họa | Lý do cần tự điều chỉnh |
| --- | --- | --- |
| Debug trong môi trường phát triển | 3–7 ngày | Khối lượng lớn, giá trị điều tra ngắn hạn |
| Access/application logs production | 14–30 ngày | Điều tra sự cố gần thời điểm phát sinh và theo dõi xu hướng |
| Security/audit logs | 90–365 ngày hoặc lâu hơn | Có thể cần truy vết dài hạn, theo chính sách tổ chức và quy định áp dụng |
| Log phục vụ sự cố đặc biệt | Theo kế hoạch lưu chứng cứ | Bảo đảm yêu cầu bảo toàn tính toàn vẹn và quyền truy cập |

Các giá trị chỉ là **ví dụ lập kế hoạch**, không phải chuẩn tuân thủ pháp lý của Alibaba Cloud. Thời hạn hợp lý phụ thuộc độ nhạy dữ liệu, tần suất điều tra, nghĩa vụ kiểm toán và ngân sách; tránh lưu dài hơn nhu cầu nếu log chứa thông tin nhạy cảm.

### 7.3. Intelligent tiering và lưu trữ dài hạn

SLS hỗ trợ các lớp dữ liệu như **Hot**, **Infrequent Access (IA)** và **Archive** ở những cấu hình phù hợp. Dữ liệu mới thường được truy vấn nhiều, trong khi log cũ dùng điều tra hoặc audit ít hơn. Phân tầng giúp giảm chi phí lưu dài hạn nhưng phải kiểm tra đặc tính truy vấn, độ trễ và cách tính phí của từng tier.

```mermaid
flowchart LR
    A[Log mới đến] --> B[Hot storage: truy vấn thường xuyên]
    B -->|Qua mốc hot TTL| C[IA: ít truy vấn hơn]
    C -->|Theo lifecycle| D[Archive: lưu dài hạn]
    D -->|Hết total retention| E[Hết hạn / bị xóa]
```

Trong thiết kế nhiều tier, **tổng retention vẫn là giới hạn vòng đời**. Chuyển từ Hot sang IA/Archive không làm dữ liệu tồn tại vĩnh viễn nếu TTL tổng vẫn giới hạn. Khi cần bảo quản độc lập ngoài SLS, có thể thiết kế chuyển dữ liệu sang OSS bằng tính năng shipping/export được hỗ trợ; bản sao có lifecycle, quyền và chi phí riêng. Không đồng nhất việc lưu trên OSS với khả năng truy vấn tức thì bằng index của Logstore.

## 8. Chi phí: ingestion, index, storage và truy vấn

Chi phí SLS chịu ảnh hưởng từ loại Logstore, billing mode, lượng dữ liệu đầu vào, trường được index, dung lượng lưu và các thao tác/truy vấn/tính năng bổ sung. Hai cách tính thường gặp:

- **Pay-by-feature:** các hạng mục như lưu trữ, index, đọc/ghi, data transformation và các tính năng liên quan có thể được tính riêng theo mức sử dụng.
- **Pay-by-ingested-data:** tập trung tính phí theo lượng dữ liệu thô thu nạp, có phạm vi tính năng và thời gian lưu bao gồm trong gói theo chính sách hiện hành; cần kiểm tra phí vượt thời hạn và các dịch vụ bên ngoài.

Không được kết luận `retention 30 ngày = miễn phí` trong mọi billing mode. Chương trình free quota, giá theo region và thông số chính xác có thể thay đổi. Kiểm tra **billing documentation/price calculator hiện hành** và chi phí OSS, network, collector, dashboard hoặc sản phẩm liên quan trước khi triển khai.

### Ví dụ ước lượng dung lượng lưu

Giả sử toàn bộ ứng dụng tạo trung bình `10 GB log/ngày`, retention là `30 ngày`, không tính compression, index hay lớp lưu trữ khác:

\[
\text{Dung lượng log thô xấp xỉ} = 10\ \text{GB/ngày} \times 30\ \text{ngày} = 300\ \text{GB}
\]

Đây là ước lượng thô của **dữ liệu log**, không phải hóa đơn hay chính xác bytes được tính phí; index có thể tiêu thụ dung lượng và phí bổ sung, dữ liệu nén có hệ số khác và retention theo tier có đơn giá khác. Tính cả peak traffic, số replica và mức logging trong mùa cao điểm.

Biện pháp kiểm soát:

1. **Giảm log rác tại nguồn:** hạn chế log cùng một lỗi nhiều lần hoặc log payload nguyên vẹn; phân cấp `DEBUG/INFO/WARN/ERROR` hợp lý.
2. **Thiết kế field index có chủ đích:** bật Analytics ở những field thực sự cần truy vấn/aggregate, đo chi phí trước khi index mọi JSON field.
3. **Tách nhu cầu lưu trữ:** access log có TTL ngắn, audit log có TTL dài; chọn loại Logstore và storage tier tương ứng.
4. **Theo dõi khối lượng ingestion, dung lượng và billing:** đặt dashboard, cảnh báo tăng đột biến và owner chịu trách nhiệm cho từng Logstore.
5. **Kiểm tra giá truy vấn/ship:** trước khi chạy SQL quét khối lượng lớn hoặc shipping dữ liệu dài hạn.

## 9. Bảo mật, quyền truy cập và quản trị log

Log thường chứa thông tin vận hành quý giá và có thể vô tình chứa thông tin nhạy cảm. SLS cần được quản trị như một hệ thống dữ liệu quan trọng.

| Rủi ro | Cách giảm thiểu |
| --- | --- |
| Lộ log production cho người không có nhiệm vụ | RAM policy theo Project/Logstore và quyền đọc/ghi; phân tách tài khoản thu thập với người truy vấn |
| Ghi secret/PII vào log | Mask/redact tại nguồn, tránh log request body và header nhạy cảm, kiểm tra thư viện logging |
| App/collector dùng AccessKey cố định quá lâu | Ưu tiên role/temporary credential khi kiến trúc cho phép, xoay và giám sát credential |
| Đổi retention/xóa dữ liệu không kiểm soát | Hạn chế quyền quản trị, quy trình duyệt, audit thay đổi cấu hình và chính sách giữ chứng cứ |
| Truyền log qua mạng không bảo vệ | TLS/đường truy cập nội bộ theo hỗ trợ dịch vụ và thiết kế mạng |
| Dữ liệu dùng cho audit bị sửa nguồn hoặc mất | Quy trình ghi log nhất quán, kiểm tra ingestion gap, phân quyền bất biến theo khả năng và bản sao cần thiết |

Để phân quyền, không nhất thiết cấp `AliyunLogFullAccess` cho mọi developer; đọc/điều tra chỉ cần tập hành động phù hợp, và collector chỉ cần quyền ghi vào đích đã định. Cấu hình quyền cụ thể phụ thuộc SDK/agent, RAM role, Project/Logstore và chức năng đang dùng; kiểm thử với tài khoản ít quyền trước khi đưa vào production.

## 10. Bài thực hành: quan sát lỗi từ một ứng dụng Spring Boot

**Đề bài:** tạo Logstore cho `order-api`, gửi log JSON và trả lời câu hỏi “trong 15 phút vừa qua có bao nhiêu request HTTP 5xx, endpoint nào có p95 cao nhất và một request lỗi cụ thể đã làm gì?”.

### Bước 1 — Chuẩn bị nguồn và Logstore

- Chọn Project trong region của môi trường thử nghiệm; ghi nhận tên và owner.
- Tạo Standard Logstore `order-api-lab` với TTL 7 ngày (chỉ dùng cho bài lab này).
- Thiết lập collector cho ứng dụng Spring Boot ECS hoặc ACK, parse JSON thành các field.
- Sinh log thử với ít nhất vài chục request thành công và một số request trả lỗi có kiểm soát. Không dùng dữ liệu người dùng thật.

### Bước 2 — Cấu hình index

Bật full-text nếu muốn tìm `Timeout`, rồi cấu hình field index:

```text
level        text    analytics=on
service      text    analytics=on
environment  text    analytics=on
trace_id     text    analytics=off (chỉ cần tìm kiếm)
route        text    analytics=on
status_code  long    analytics=on
latency_ms   double  analytics=on
error_type   text    analytics=on
```

Chờ index áp dụng và **phát log thử mới** sau khi bật index. Dùng truy vấn `service:order-api` để xác nhận. Nếu không thấy log cũ, không vội kết luận collector mất dữ liệu; cần kiểm tra tác động của index mới và khả năng reindex.

### Bước 3 — Viết ba truy vấn

1. **Đếm các request HTTP 5xx**:

   ```sql
   service:order-api and status_code>=500 |
   SELECT COUNT(*) AS errors_5xx
   ```

2. **Tìm endpoint p95 cao nhất**:

   ```sql
   service:order-api |
   SELECT route,
          ROUND(APPROX_PERCENTILE(latency_ms, 0.95), 2) AS p95_ms
   GROUP BY route
   ORDER BY p95_ms DESC
   LIMIT 10
   ```

3. **Tìm một trace cụ thể** bằng `trace_id:<id>` (thay `<id>` bằng giá trị thật không có dấu ngoặc), đọc các event liên quan, tìm `error_type` và đối chiếu log/traces của dependency nếu có.

### Bước 4 — Thử thay đổi time range và retention một cách an toàn

- Trên console, chuyển time range từ `Last 15 Minutes` sang `Last 1 Hour` để thấy khác biệt số bản ghi được **lọc**; retention Logstore **không đổi**.
- Đọc và ghi lại cấu hình TTL hiện tại. Trong lab riêng không chứa dữ liệu cần giữ, có thể khảo sát giao diện điều chỉnh TTL nhưng **không giảm TTL của Logstore production**.
- Mô tả điều gì sẽ xảy ra với log cũ nếu TTL chuyển từ 30 ngày xuống 7 ngày, và vì sao không thể khôi phục log đã hết hạn bằng cách nâng TTL trở lại.

### Bước 5 — Tạo báo cáo và dọn tài nguyên lab

Biên bản nên có:

```text
Project/Region:                  <...>
Logstore/Type:                  order-api-lab / Standard
Collector/Source:               ECS/ACK + LoongCollector/Logtail
Retention/Storage tier:         7 days / <tier>
Schema và index:                <fields, types, analytics>
Time range truy vấn:            <từ ... đến ...; múi giờ ...>
Request 5xx:                   <số thực đo>
Top endpoint p95:               <route và latency thực đo>
Trace ID đã điều tra:           <id hoặc bản đã ẩn nếu nhạy cảm>
Thời gian từ phát sinh đến tìm được log: <ước tính hoặc số đo>
Chi phí và các tài nguyên lab:  <logstore, collector, storage, ...>
Hướng xử lý / bài học rút ra:    <...>
```

Khi không còn cần dùng lab, xác nhận không có yêu cầu giữ dữ liệu rồi dọn tài nguyên theo quyền và quy trình của nhóm; kiểm tra billing để không giữ các cấu hình phát sinh phí ngoài dự kiến.

## 11. Những lỗi thiết kế thường gặp và cách tránh

1. **Tạo Logstore rồi không tạo index:** log có thể được ingest nhưng không tìm kiếm theo field như mong muốn. Bật đúng index và phát log mới để kiểm tra.
2. **Dùng Query Logstore để làm dashboard SQL:** loại Query không có SQL analytics. Cần Standard cho thống kê, cảnh báo và truy vấn phân tích.
3. **Index mọi field JSON theo mặc định:** làm tăng chi phí và số lượng trường mà không bảo đảm ích lợi. Chọn theo yêu cầu thực tế và kiểm soát schema.
4. **Đánh giá `latency_ms` như chuỗi text:** lọc số và percentile có thể sai; dùng field index `double` và kiểm tra đơn vị ms.
5. **Lấy `COUNT(*)` trên log ứng dụng làm số lượng request:** một request có nhiều dòng log sẽ làm đếm sai. Ghi event tổng kết request hoặc đếm theo mô hình dữ liệu chính xác.
6. **Thay index rồi mong log cũ tìm được ngay:** index mới chủ yếu áp dụng cho log mới; cần reindex lịch sử nếu thật sự cần.
7. **Nhầm time range với retention:** mở rộng thời gian tìm kiếm không lấy lại log đã bị xóa theo TTL.
8. **Đặt TTL dài cho mọi Logstore:** làm tăng diện tích dữ liệu nhạy cảm và chi phí. Phân loại log theo mục đích và chính sách giữ.
9. **Đọc kết quả ở múi giờ sai:** timestamp app, SLS event time và timezone dashboard không đồng nhất sẽ khiến truy vết sai; chuẩn hóa thời gian.
10. **Tắt index của Logstore do sản phẩm khác quản lý:** có thể làm dashboard/alert tích hợp hỏng; xác nhận quyền sở hữu và tác động trước thay đổi.

## 12. Câu hỏi tự kiểm tra

1. Project và Logstore khác nhau thế nào? Bạn sẽ tách access log, application log và audit log thành các Logstore theo tiêu chí gì?
2. Vì sao có thể nhìn thấy một bản ghi vừa gửi lên SLS nhưng truy vấn `status_code>=500` lại không có kết quả?
3. Full-text index giải quyết nhu cầu gì và khi nào bắt buộc phải dùng field index `long` hoặc `double`?
4. Vì sao SQL `COUNT(*)` có thể sai khi dùng để tính tổng request từ log của một ứng dụng?
5. Nếu TTL giảm từ 30 xuống 7 ngày, điều gì xảy ra với log đã 20 ngày tuổi? Sau khi tăng lại lên 30 ngày, bản ghi đã xóa có trở lại hay không?
6. Khoảng thời gian `Last 15 Minutes` của truy vấn có liên quan thế nào tới TTL 30 ngày của Logstore?
7. Khi tỷ lệ lỗi tăng nhanh, bạn sẽ kết hợp những truy vấn log nào với metric ECS/ACK, RDS và distributed tracing để xác nhận nguyên nhân?
8. Làm thế nào lựa chọn loại Logstore, field index và storage tier để giảm chi phí mà vẫn đáp ứng SLO điều tra sự cố và yêu cầu audit?

## 13. Tài liệu tham khảo chính thức

- [Alibaba Cloud — Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore/): Project/Logstore, Standard/Query, billing mode, TTL và intelligent tiering.
- [Alibaba Cloud — Create indexes](https://www.alibabacloud.com/help/en/sls/create-indexes): full-text index, field index, Analytics, index mới và reindex.
- [Alibaba Cloud — Search syntax and functions](https://www.alibabacloud.com/help/en/sls/query-syntax/): tìm theo từ khóa, field, phép so sánh số và cách kết hợp điều kiện.
- [Alibaba Cloud — SQL syntax and functions](https://www.alibabacloud.com/help/en/sls/sql-syntax-and-functions/): cú pháp `Search | SELECT`, nhóm, sắp xếp và tổng hợp.
- [Alibaba Cloud — Query and analysis quick start](https://www.alibabacloud.com/help/en/sls/quick-guide-to-query-and-analysis): hướng dẫn từ việc bật index tới truy vấn thực tế.
- [Alibaba Cloud — Approximate functions](https://www.alibabacloud.com/help/en/sls/approximate-functions): cách tính percentile xấp xỉ và các hàm phân tích lớn.
- [Alibaba Cloud — How do I delete logs?](https://www.alibabacloud.com/help/en/sls/how-do-i-delete-logs): xóa log theo retention và rủi ro khi rút ngắn TTL.
- [Alibaba Cloud — Log management](https://www.alibabacloud.com/help/en/sls/log-management): khái niệm, nguồn thu thập, quản trị log và lưu trữ.

**Điểm cần ghi nhớ:** Logstore quyết định **log ở đâu và được giữ bao lâu**; index quyết định **có thể tìm và phân tích trường nào**; câu Search/SQL quyết định **câu hỏi vận hành được trả lời như thế nào**. Để SLS thật sự phục vụ observability, phải thiết kế log có cấu trúc từ ứng dụng, kiểm chứng pipeline thu thập, chọn index có chủ đích, đặt retention theo chính sách và ghép log với metrics/traces khi điều tra sự cố.
