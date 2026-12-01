# Kiểm soát số lượng tổ hợp nhãn và chi phí thu thập chỉ số

Metrics giúp đội vận hành biết dịch vụ đang nhận bao nhiêu request, xử lý nhanh hay chậm, tỷ lệ lỗi thay đổi thế nào và tài nguyên còn đủ hay không. Tuy nhiên, mỗi metric có thể tạo ra rất nhiều time series khi được gắn nhiều label. Nếu một label nhận giá trị gần như duy nhất cho từng request, user hoặc transaction, số lượng series có thể tăng rất nhanh dù số metric được khai báo không đổi. Hệ quả là tăng chi phí ingest và lưu trữ, tốn bộ nhớ của hệ thống monitoring, làm truy vấn chậm và khiến cảnh báo khó tin cậy.

Kiểm soát cardinality là thiết kế số lượng tổ hợp label có giới hạn và có mục đích. Kiểm soát chi phí thu thập còn bao gồm tần suất scrape, số lượng target, độ dài retention, kích thước mẫu, histogram buckets, quy tắc aggregation, sampling và phạm vi dữ liệu được gửi tới nền tảng tập trung. Mục tiêu là giữ đủ tín hiệu để đánh giá SLI/SLO, capacity và sự cố, đồng thời tránh thu thập dữ liệu có giá trị vận hành thấp hoặc tăng không kiểm soát.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, năng lực này cần được đánh giá trước khi đưa dịch vụ vào production. Đội ngũ phải biết metric nào phục vụ câu hỏi vận hành nào, label nào có tập giá trị hữu hạn, dự báo số series và sample volume, ai chịu ngân sách quan sát, và cách phát hiện cardinality tăng bất thường. Một dashboard hoạt động trong staging với vài request thử nghiệm chưa chứng minh rằng thiết kế metrics có thể chịu tải production.

## 1. Hiểu metric cardinality và time series

### 1.1. Metric và time series

Metric là tên đại diện cho một đại lượng được đo, ví dụ `http_requests_total`, `http_request_duration_seconds` hoặc `process_resident_memory_bytes`. Khi metric có label, mỗi tổ hợp tên metric và giá trị label tạo thành một time series riêng.

Ví dụ:

```text
http_requests_total{service="order-api",method="GET",route="/orders",status="200"}
http_requests_total{service="order-api",method="POST",route="/orders",status="201"}
http_requests_total{service="order-api",method="GET",route="/orders/{id}",status="404"}
```

Ba tổ hợp label trên là ba time series khác nhau. Khi giá trị label thay đổi, hệ thống có thể tạo thêm series mới. Với counter, gauge và summary, mỗi tổ hợp label thường có chuỗi mẫu riêng. Histogram có thêm nhiều series theo bucket và các series tổng hợp liên quan.

### 1.2. Cardinality là gì?

Cardinality của một label là số giá trị phân biệt mà label đó có thể nhận. Cardinality của metric là số tổ hợp label thực tế được tạo ra cho metric đó trong một khoảng thời gian.

Ví dụ, `method` chỉ có `GET`, `POST`, `PUT`, `DELETE` nên thường có cardinality thấp. `status_class` chỉ có `2xx`, `3xx`, `4xx`, `5xx`. Ngược lại, `request_id`, `order_id`, `email` hoặc URL đầy đủ có thể tạo giá trị gần như duy nhất cho mỗi sự kiện, dẫn tới cardinality rất cao.

Cardinality cao không tự động là sai trong mọi hệ thống, nhưng cần có mục đích, giới hạn và ngân sách rõ. Với metrics dùng cho dashboard và alert tổng quát, label có tập giá trị không giới hạn thường là dấu hiệu thiết kế không phù hợp.

### 1.3. Số tổ hợp label tăng theo phép nhân

Một ước lượng bảo thủ cho số tổ hợp tối đa là tích số giá trị có thể có của từng label:

\[
N_{series,max} \approx \prod_{i=1}^{n} C_i
\]

Trong đó (C_i) là cardinality dự kiến của label thứ (i). Số thực tế có thể thấp hơn vì không phải mọi tổ hợp đều xuất hiện, nhưng tích này giúp nhận diện thiết kế có nguy cơ tăng lớn.

Ví dụ một metric có:

- `method`: 5 giá trị.
- `route`: 30 route template.
- `status_class`: 5 giá trị.
- `region`: 3 giá trị.
- `tenant`: 2.000 giá trị.

Ước lượng trên là (5 \times 30 \times 5 \times 3 \times 2.000 = 4.500.000) tổ hợp cho một metric. Nếu bỏ label `tenant` khỏi metric tổng quát, ước lượng còn 2.250 series. Đây là ví dụ minh họa; số thực tế phụ thuộc vào tổ hợp phát sinh, nhưng nó cho thấy một label có cardinality lớn có thể chi phối toàn bộ thiết kế.

### 1.4. Cardinality khác với sample volume

Cardinality đo số series; sample volume đo số mẫu được ghi trong một khoảng thời gian. Một metric có 10.000 series được scrape mỗi 15 giây tạo nhiều mẫu hơn cùng metric được scrape mỗi 60 giây.

Ước lượng đơn giản:

```text
Samples per day ≈ active time series × (86,400 / scrape interval in seconds)
```

Với 10.000 series và scrape interval 15 giây, số mẫu xấp xỉ 57,6 triệu mỗi ngày, chưa tính histogram expansion, metadata, churn, replication và overhead của backend. Vì vậy cần quản lý cả cardinality lẫn tần suất thu thập.

## 2. Vì sao cardinality cao làm tăng chi phí

### 2.1. Chi phí ingest và lưu trữ

Mỗi series cần metadata, cấu trúc chỉ mục và dữ liệu mẫu theo thời gian. Khi series tăng, nền tảng phải xử lý nhiều series mới, lưu thêm mẫu và duy trì index. Chi phí cụ thể phụ thuộc backend, compression, label encoding, retention, replication và cách tính phí của nhà cung cấp.

Không nên dựa vào một mức giá cố định cho mỗi series nếu chưa biết mô hình tính phí thực tế. Có thể quản trị bằng các đơn vị đo nội bộ như active series, samples ingested, bytes/day, storage retained, remote-write volume và query compute.

### 2.2. Bộ nhớ và độ phức tạp truy vấn

Nhiều TSDB giữ metadata và một phần dữ liệu gần đây trong bộ nhớ. Cardinality cao làm tăng áp lực lên head block, index, cache và compaction. Query cần quét nhiều series hoặc group theo nhiều label có thể tốn CPU/RAM, tăng latency và ảnh hưởng các dashboard khác.

Một truy vấn `sum by (route)` trên vài nghìn series thường dễ kiểm soát hơn truy vấn phải quét hàng triệu series có `request_id`. Việc thêm label vào metric có thể làm dashboard hiện tại chậm đi dù số panel không đổi.

### 2.3. Churn – series liên tục được tạo rồi biến mất

Label có giá trị thay đổi thường xuyên có thể tạo series mới liên tục. Ví dụ `pod_uid`, `container_id`, `request_id` hoặc `deployment_revision` có thể tạo churn khi pod restart hoặc mỗi request đến.

Churn làm tăng chi phí khởi tạo metadata và index, khiến dữ liệu bị phân mảnh theo thời gian. Dù số series active tại một thời điểm không quá lớn, tổng số series mới trong ngày có thể rất cao. Cần theo dõi cả active series và series creation/churn.

### 2.4. Tác động tới độ tin cậy vận hành

Khi hệ thống metrics quá tải, scrape có thể timeout, ingestion bị throttling, alert chậm hoặc query không hoàn tất. Điều này tạo ra một rủi ro vòng lặp: dịch vụ production gặp sự cố đúng lúc nền tảng quan sát không đủ năng lực cung cấp tín hiệu.

Cardinality cao cũng làm tăng nguy cơ lộ dữ liệu nếu label chứa email, account ID, URL hoặc thông tin nhạy cảm. Vì vậy, kiểm soát cardinality đồng thời là kiểm soát chi phí, hiệu năng và dữ liệu telemetry.

## 3. Thiết kế label có giới hạn

### 3.1. Ưu tiên label có tập giá trị hữu hạn

Các label thường phù hợp khi có tập giá trị nhỏ, ổn định và có ý nghĩa vận hành:

| Label | Ví dụ giá trị | Lưu ý |
|---|---|---|
| `service` | `order-api`, `catalog-api` | Danh mục service do nền tảng quản lý |
| `environment` | `dev`, `staging`, `production` | Tập môi trường cố định |
| `method` | `GET`, `POST`, `PUT`, `DELETE` | Chuẩn hóa method lạ thành `OTHER` nếu cần |
| `route` | `/orders`, `/orders/{id}` | Dùng route template, không dùng path thực |
| `status_class` | `2xx`, `3xx`, `4xx`, `5xx` | Thường đủ cho tổng quan; mã chi tiết chỉ thêm khi có mục đích |
| `region` | `ap-southeast-1`, `eu-west-1` | Danh sách region triển khai có giới hạn |
| `operation` | `create_order`, `cancel_order` | Tên operation chuẩn hóa |
| `error_type` | `timeout`, `validation`, `dependency` | Map exception về enum hữu hạn |

Một label có vẻ hữu hạn vẫn cần kiểm soát nguồn giá trị. Ví dụ `route` lấy từ URL thô có thể gần như vô hạn; `error_type` lấy trực tiếp từ exception message có thể tạo vô số giá trị.

### 3.2. Tránh định danh duy nhất và dữ liệu động

Không dùng các giá trị sau làm label cho metric tổng quát:

- `user_id`, `customer_id`, `tenant_id` không giới hạn.
- `request_id`, `trace_id`, `span_id`, `session_id`.
- `order_id`, `payment_id`, `transaction_id`.
- Email, số điện thoại, địa chỉ IP người dùng hoặc định danh cá nhân.
- URL đầy đủ, query string, raw path chứa resource ID.
- Exception message, SQL statement, payload hoặc nội dung tự do.
- Timestamp chính xác, random value hoặc hash khác nhau theo request.

Các giá trị này phù hợp hơn với log hoặc trace có kiểm soát quyền, retention và redaction. Metrics phục vụ tổng hợp theo xu hướng, không phải kho lưu mọi sự kiện riêng lẻ.

### 3.3. Route template thay cho raw URL

Ví dụ route không an toàn:

```text
GET /customers/982731/orders/ORD-772901?include=payment
```

Route template phù hợp hơn:

```text
GET /customers/{customerId}/orders/{orderId}
```

Route template giữ thông tin loại endpoint mà không tạo series riêng cho từng khách hàng hoặc đơn hàng. Cần lấy template từ router/framework sau khi match route, không tự thay thế một vài đoạn URL bằng regex nếu có thể gây bỏ sót ID.

### 3.4. Chuẩn hóa status và error type

Mã HTTP chi tiết có thể có cardinality tương đối thấp nhưng đôi khi chứa mã tùy biến hoặc giá trị bất thường. Dùng `status_class` cho dashboard tổng quan; chỉ giữ status code chi tiết nếu có câu hỏi vận hành cần thiết và tập giá trị được giới hạn.

Không dùng tên exception hoặc message nguyên văn làm label. Map lỗi về nhóm ổn định như `timeout`, `unavailable`, `validation`, `rate_limited`, `internal` hoặc `unknown`. Chi tiết stack trace và message nên nằm ở log có kiểm soát, được liên kết bằng trace/request ID không đưa vào metric label.

### 3.5. Không thêm label chỉ vì có sẵn trong request context

Framework có thể cung cấp user, tenant, device, locale, host và nhiều metadata khác. Việc có thể lấy một giá trị không có nghĩa nó cần xuất hiện trên mọi metric.

Mỗi label cần có owner và câu hỏi cần trả lời. Nếu không thể nêu được dashboard, alert hoặc phân tích nào cần label đó, không thêm label vào metric. Nếu chỉ một nhóm nhỏ cần phân tích theo tenant, cân nhắc báo cáo riêng, query có quyền hạn hoặc log/trace thay vì nhân cardinality của mọi metric.

## 4. Cardinality budget và quy trình review

### 4.1. Đặt budget theo service và metric family

Cardinality budget là giới hạn được thống nhất cho số active series, tốc độ tạo series hoặc sample volume của một service, metric family hay môi trường. Budget phải dựa trên baseline, năng lực backend, mục tiêu SLO cho nền tảng monitoring và mô hình chi phí.

Không có con số chung phù hợp cho mọi tổ chức. Một metric latency với histogram có thể có số series lớn hơn counter đơn giản; một service nhiều route có thể cần budget khác service nhỏ. Quan trọng là giới hạn có owner, được đo và có hành động khi vượt.

Ví dụ bảng budget nội bộ:

| Phạm vi | Chỉ số budget | Ngưỡng minh họa | Hành động khi vượt |
|---|---|---:|---|
| Service | Active series | 20.000 | Review label và metric family |
| Metric family | Active series | 3.000 | Kiểm tra label mới, histogram và route |
| Service | Series mới mỗi giờ | 2.000 | Kiểm tra churn và giá trị label động |
| Service | Samples/second | 10.000 | Rà scrape interval và metric không cần thiết |
| Environment | Remote-write bytes/day | Theo quota nền tảng | Điều chỉnh collection và retention |

Các con số chỉ minh họa cách trình bày budget, không phải khuyến nghị mặc định. Đặt ngưỡng thật sau khi đo baseline và xác nhận giới hạn của nền tảng.

### 4.2. Ước lượng trước khi thêm label

Trong review, liệt kê cardinality dự kiến của từng label, tính tích upper bound và xác định các label có thể tăng theo dữ liệu người dùng hoặc vòng đời tài nguyên. Với histogram, nhân thêm số bucket và các series phụ trợ.

Ví dụ, một histogram có 12 bucket hữu hạn cộng bucket `+Inf`, `_sum` và `_count` thường tạo khoảng 15 series cho mỗi tổ hợp label, tùy client và định dạng histogram. Nếu có 2.000 tổ hợp label, metric family này có thể tạo khoảng 30.000 series. Native histogram có mô hình lưu trữ khác, nên phải dựa trên cách triển khai thực tế.

### 4.3. Review label như review API

Schema metric và label là một phần của giao diện giữa ứng dụng và nền tảng observability. Khi thêm label hoặc thay đổi tập giá trị, cần review:

- Tên và ý nghĩa label.
- Tập giá trị hợp lệ và nguồn tạo giá trị.
- Cardinality dự kiến và trường hợp xấu nhất.
- Tác động tới histogram, query, dashboard và alert.
- Khả năng chứa dữ liệu cá nhân hoặc secret.
- Tác động tới chi phí ingest, storage và query.
- Kế hoạch rollback hoặc drop nếu cardinality tăng bất thường.

Không nên để mỗi nhóm tự thêm label vào metric dùng chung mà không có owner schema. Một thay đổi nhỏ trong thư viện instrumentation có thể ảnh hưởng hàng chục dịch vụ.

### 4.4. Theo dõi budget và ngoại lệ

Ngoại lệ cần có mục đích, phạm vi, thời hạn, owner và cách đo. Ví dụ, một metric theo tenant có thể được chấp nhận cho một dịch vụ nội bộ có số tenant cố định, nhưng phải có giới hạn và kế hoạch khi số tenant tăng.

Định kỳ so sánh actual với budget, dự báo tăng trưởng và chi phí. Nếu vượt budget, ưu tiên xử lý label không có giá trị, churn và metric trùng lặp trước khi chỉ tăng quota hoặc dung lượng backend.

## 5. Kiểm soát histogram và distribution metrics

### 5.1. Histogram tạo thêm series

Histogram thường tạo một series cho mỗi bucket, cùng `_sum` và `_count` cho mỗi tổ hợp label. Số bucket càng nhiều, số series và sample volume càng tăng.

Nếu histogram có 10 bucket hữu hạn cộng `+Inf`, cộng sum và count, một tổ hợp label có thể tạo 13 series. Với 5.000 tổ hợp label, metric family có thể tạo khoảng 65.000 series. Con số chính xác phụ thuộc client library và dạng histogram được sử dụng.

### 5.2. Chọn bucket theo SLO và câu hỏi vận hành

Bucket nên tập trung quanh ngưỡng latency quan trọng, ví dụ mục tiêu p95 hoặc ranh giới SLO. Không cần chia quá mịn ở mọi dải nếu không có câu hỏi cụ thể. Có thể dùng bucket exponential hoặc tập ngưỡng có chủ đích để bao phủ cả request nhanh và chậm.

Ví dụ một API có mục tiêu p95 dưới 300 ms có thể cần bucket dày hơn quanh 100–500 ms. Nếu chỉ cần biết tỷ lệ request dưới ngưỡng SLO, thiết kế bucket phải có ranh giới phù hợp. Thay đổi bucket sau này có thể làm query và dashboard cũ không tương thích, nên cần review version và rollout.

### 5.3. Summary, histogram và native histogram

Summary thường tính quantile ở phía client và có thể không tổng hợp chính xác giữa nhiều instance. Histogram lưu bucket counts để backend có thể tính phân vị gần đúng hoặc tỷ lệ vượt ngưỡng qua nhiều instance. Native histogram có thể giảm một số chi phí series so với histogram classic nhưng phụ thuộc hỗ trợ của client, server và query engine.

Chọn loại metric dựa trên nhu cầu tổng hợp, độ chính xác, chi phí và hỗ trợ nền tảng. Không thay đổi loại metric chỉ để giảm series mà chưa xác minh dashboard và alert.

### 5.4. Tránh label động trên histogram

Histogram vốn đã nhân series theo bucket. Kết hợp histogram với `user_id`, `route` raw hoặc `tenant` cardinality cao có thể làm số series tăng theo cấp số nhân. Đặt budget riêng cho metric family histogram và giữ label set nhỏ nhất có thể.

## 6. Kiểm soát tần suất và phạm vi scrape

### 6.1. Scrape interval ảnh hưởng sample volume

Scrape interval ngắn giúp quan sát thay đổi nhanh hơn nhưng làm tăng số mẫu, network traffic, ingest và storage. Interval dài giảm chi phí nhưng có thể bỏ qua spike ngắn hoặc làm alert phản ứng chậm.

Chọn interval theo nhu cầu:

- Metric hạ tầng quan trọng hoặc sự cố nhanh có thể cần interval ngắn hơn.
- Metric business ổn định hoặc batch dài có thể dùng interval dài hơn.
- Metric ít thay đổi có thể được scrape thưa hơn hoặc dùng event-driven collection nếu nền tảng hỗ trợ.
- Không dùng cùng một interval ngắn cho mọi exporter chỉ vì cấu hình mặc định.

### 6.2. Phân biệt scrape interval và evaluation interval

Scrape interval là tần suất thu thập mẫu; evaluation interval là tần suất rule được đánh giá. Hai giá trị cần được phối hợp. Scrape mỗi 60 giây nhưng đánh giá alert mỗi 5 giây không tạo thêm dữ liệu mới và có thể khiến người vận hành hiểu nhầm độ phân giải.

Với alert dựa trên cửa sổ thời gian, cần đủ mẫu để phép tính có ý nghĩa. Đặt `for` duration và window theo chu kỳ thu thập, đặc tính tín hiệu và mục tiêu phát hiện.

### 6.3. Chọn target cần scrape

Không scrape mọi endpoint hoặc mọi container chỉ vì chúng có metrics. Xác định service discovery, target label và exporter cần thiết. Tránh duplicate scrape cùng endpoint qua nhiều job nếu không có lý do.

Kiểm tra target count, scrape failures, response size, sample count và scrape duration. Một exporter có thể trả về hàng trăm nghìn sample do instrumentation mặc định hoặc collector bị cấu hình quá rộng.

### 6.4. Loại metric không cần thiết trước ingestion

Có thể bỏ metric không được dùng hoặc metric debug trước khi gửi vào backend. Cần kiểm tra metric có đang phục vụ alert, SLO, capacity hoặc điều tra hay không trước khi drop. Không xóa metric chỉ vì tên có vẻ ít quan trọng.

Trong Prometheus, `metric_relabel_configs` có thể lọc sample sau khi scrape nhưng trước khi lưu local TSDB. Remote-write relabel có thể ngăn một số series được gửi tới remote backend, nhưng dữ liệu vẫn có thể đã được scrape và ingest vào Prometheus local. Chọn lớp lọc dựa trên nơi phát sinh chi phí.

## 7. Ví dụ Prometheus kiểm soát metric và label

### 7.1. Dùng route template và label hữu hạn trong ứng dụng

Ví dụ instrumentation:

```text
http_requests_total{
  service="order-api",
  method="POST",
  route="/orders/{id}",
  status_class="2xx"
}
```

Không tạo metric như:

```text
http_requests_total{
  user_id="u-982731",
  order_id="ord-772901",
  path="/orders/ord-772901?email=...",
  exception_message="connection timeout to ..."
}
```

Định danh request và thông tin lỗi chi tiết nên được tìm trong log/trace bằng correlation ID, thay vì làm label của metric.

### 7.2. Lọc metric family không cần thiết

Ví dụ cấu hình minh họa:

```yaml
scrape_configs:
  - job_name: order-api
    scrape_interval: 30s
    static_configs:
      - targets: ["order-api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "go_memstats_.*|process_open_fds"
        action: drop
```

Ví dụ trên chỉ minh họa cơ chế lọc; không nên copy danh sách drop vào production nếu chưa xác minh metric không phục vụ alert, capacity hoặc điều tra. Regex phải khớp đúng tên metric và được kiểm thử bằng dữ liệu thực tế.

### 7.3. Thận trọng khi xóa label

Ví dụ dùng `labeldrop` để bỏ label cần được xem xét kỹ:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "debug_context"
```

Nếu bỏ một label làm nhiều series khác nhau trở thành cùng một label set, có thể xảy ra collision hoặc làm mất ý nghĩa dữ liệu. Không dùng `labeldrop` để biến một metric per-user thành metric tổng hợp nếu chưa thực hiện aggregation đúng cách. Muốn tổng hợp, hãy tính tổng/percentile theo nhóm tại instrumentation, recording rule hoặc pipeline có semantics rõ.

### 7.4. Giới hạn scrape như guardrail

Prometheus có một số giới hạn như sample limit hoặc target limit tùy phiên bản và cấu hình. Đây là guardrail để phát hiện scrape bất thường, không phải phương pháp thiết kế cardinality chính. Nếu sample limit bị vượt, scrape có thể thất bại và tạo khoảng trống quan sát. Cần cảnh báo và xử lý nguyên nhân thay vì đặt giới hạn thấp để che vấn đề.

## 8. Aggregation và recording rules

### 8.1. Tổng hợp ở nguồn khi có thể

Nếu chỉ cần số request theo route và status class, ứng dụng có thể xuất trực tiếp các label đó. Không cần phát một series cho từng request rồi hy vọng backend tổng hợp sau.

Với dữ liệu cần phân tích theo định danh riêng, log hoặc trace thường phù hợp hơn. Với metrics, giữ các đại lượng tổng hợp như count, rate, duration distribution và error category.

### 8.2. Recording rules

Recording rule tính trước biểu thức thường dùng và lưu kết quả thành series mới, giúp dashboard query nhanh hơn. Ví dụ:

```yaml
groups:
  - name: order-api-aggregates
    interval: 1m
    rules:
      - record: service_route:http_requests:rate5m
        expr: sum by (service, route, status_class) (
          rate(http_requests_total[5m])
        )
```

Rule trên tổng hợp theo service, route và status class. Recording rule có thể tăng thêm series được lưu; nó không tự động giảm chi phí của series gốc nếu series gốc vẫn được ingest và giữ lại. Muốn giảm ingest/storage, cần thiết kế lại metric nguồn, drop dữ liệu không cần hoặc thay đổi retention theo chính sách.

### 8.3. Giảm chiều dữ liệu có chủ đích

Có thể nhóm status code thành class, exception thành error category, latency thành histogram bucket và region thành danh sách chuẩn. Mỗi lần giảm chiều cần bảo đảm vẫn trả lời được câu hỏi vận hành.

Không gộp các nhóm có hành vi khác nhau nếu điều đó che giấu lỗi. Ví dụ, gộp tất cả dependency thành một label có thể làm mất khả năng nhận ra riêng payment provider đang lỗi. Chọn các chiều có giá trị quyết định và giữ số lượng hữu hạn.

## 9. Chọn đúng tín hiệu cho metrics, logs và traces

### 9.1. Metrics cho xu hướng và cảnh báo

Metrics phù hợp với câu hỏi tổng hợp: tỷ lệ lỗi tăng không, p95 có vượt SLO không, queue lag tăng nhanh không, CPU hoặc connection pool còn đủ không. Chúng cần label có giới hạn để truy vấn nhanh và ổn định.

### 9.2. Logs cho sự kiện chi tiết

Logs phù hợp với sự kiện riêng lẻ, error code, message đã redact và ngữ cảnh cụ thể. Có thể chứa request ID hoặc entity reference nếu chính sách cho phép và có quyền truy cập/retention phù hợp. Không biến các trường đó thành metric label chỉ để truy vấn thuận tiện.

### 9.3. Traces cho đường đi request

Traces phù hợp để phân tích latency theo từng span và dependency. Trace ID có thể liên kết với log, nhưng không nên làm label của metric vì mỗi trace gần như duy nhất. Exemplars có thể liên kết một mẫu metric với trace cụ thể mà không tạo một time series cho mỗi trace, nếu backend hỗ trợ.

### 9.4. Correlation không cần cardinality cao

Một thiết kế hữu ích là metric giữ `service`, `route`, `status_class`; log giữ `request_id` đã được kiểm soát; trace giữ trace/span ID. Dashboard có thể dùng exemplar hoặc link truy vấn để mở trace liên quan. Cách này giữ được khả năng điều tra mà không đưa mọi định danh vào label.

## 10. Ước lượng chi phí thu thập và lưu trữ

### 10.1. Các biến ảnh hưởng chi phí

Chi phí quan sát thường phụ thuộc vào:

- Số active series và tốc độ tạo series mới.
- Samples/second và bytes ingested.
- Scrape interval, số target và kích thước response.
- Histogram buckets và số label combinations.
- Retention, replication, compression và tier lưu trữ.
- Remote-write, cross-region transfer và egress.
- Query concurrency, dashboard refresh và recording rules.
- Chi phí alert evaluation, indexing và metadata.

Mỗi backend có cách tính phí khác nhau. Một số tính theo samples, một số theo active series, ingest bytes, retention hoặc tổ hợp. Cần lấy mô hình giá và giới hạn thực tế của nền tảng đang dùng.

### 10.2. Dự báo sample volume

Có thể bắt đầu với:

```text
Daily samples ≈ active series × samples per second per series × 86,400
```

Nếu 50.000 series được scrape mỗi 30 giây, tốc độ trung bình khoảng 1.667 samples/second và khoảng 144 triệu samples/day. Đây chỉ là ước lượng tuyến tính; scrape failure, staleness, histogram, burst, target churn và backend replication có thể làm số liệu thực khác.

### 10.3. Dự báo storage

Storage cần tính theo bytes/sample thực tế sau compression, index overhead, metadata, replication và retention. Không nên dùng một hệ số bytes/sample chung cho mọi backend. Đo bằng workload thử nghiệm có cardinality và phân bố label gần production.

Ước lượng ban đầu:

```text
Retained storage ≈ daily ingested bytes × retention days
```

Sau đó hiệu chỉnh theo compression, compaction, replication, index và retention tier. Ghi rõ giả định và biên dự phòng.

### 10.4. Cost attribution

Gắn owner và service identity vào metric/resource để phân bổ chi phí theo nhóm. Theo dõi cost per service, per environment hoặc per metric family nếu nền tảng hỗ trợ. Cảnh báo khi service vượt ngân sách hoặc tốc độ tăng chi phí bất thường.

Không phân bổ bằng label có cardinality cao. Cost attribution nên dùng metadata quản trị có danh mục ổn định như team, service, environment và cost center.

## 11. Theo dõi cardinality và phát hiện bất thường

### 11.1. Các chỉ số cần theo dõi

Theo dõi tối thiểu:

- Active series hiện tại và thay đổi theo thời gian.
- Series mới được tạo trong mỗi phút/giờ/ngày.
- Series churn và số series stale.
- Samples ingested per second và bytes ingested.
- Scrape duration, scrape failures và sample count per target.
- Số label name mới và giá trị label mới bất thường.
- Query latency, memory usage, head series và compaction backlog.
- Remote-write queue, retry, dropped samples và throttling.

Tên metric nội bộ của TSDB có thể khác nhau theo phiên bản. Chọn các chỉ số mà nền tảng cung cấp và ghi lại cách diễn giải, owner cùng dashboard.

### 11.2. Phát hiện label bất thường

Một label mới xuất hiện với hàng nghìn giá trị trong vài phút có thể là dấu hiệu request ID, raw URL hoặc exception message đã bị thêm vào instrumentation. Theo dõi top metric families theo series count và top labels theo số giá trị phân biệt.

Khi phát hiện tăng đột biến, xác định deployment/config change gần nhất, metric family tăng, label gây ra và service owner. Có thể tạm drop metric family gây hại theo runbook nếu cần bảo vệ nền tảng, nhưng phải đánh giá tác động tới alert/SLO trước khi hành động.

### 11.3. Cảnh báo theo budget

Đặt cảnh báo ở các mức cảnh báo sớm và ngưỡng vi phạm. Ví dụ, khi một service sử dụng 70% budget hoặc tốc độ tạo series dự báo sẽ vượt budget trong vài giờ, tạo cảnh báo cho owner. Cảnh báo cần liên kết tới dashboard cardinality và runbook xử lý.

Tránh chỉ cảnh báo khi backend đã quá tải. Mục tiêu là phát hiện xu hướng tăng đủ sớm để sửa instrumentation trước khi gây gián đoạn quan sát.

### 11.4. Churn và cardinality khác nhau

Một service có 10.000 active series ổn định có thể dễ vận hành hơn service chỉ có 3.000 active series nhưng tạo hàng trăm nghìn series mới mỗi giờ. Cần có dashboard riêng cho active series và churn, vì một chỉ số đơn lẻ không thể mô tả đầy đủ chi phí metadata.

## 12. Quy trình xử lý khi cardinality tăng đột biến

1. **Xác định phạm vi:** xem active series, churn, ingest rate và target có bất thường không.
2. **Tìm metric family:** xác định metric nào tăng mạnh, label nào có nhiều giá trị mới và service nào phát sinh.
3. **Liên kết thay đổi:** kiểm tra deployment, instrumentation, exporter, scrape config và label mapping mới.
4. **Đánh giá tác động:** xác định dashboard/alert/SLO nào phụ thuộc metric; xem backend có nguy cơ throttling hoặc query timeout không.
5. **Giảm phát sinh:** sửa instrumentation, chuyển raw value sang log/trace, chuẩn hóa label hoặc drop metric không cần thiết theo quy trình.
6. **Kiểm tra dữ liệu sau thay đổi:** xác nhận series mới ngừng tăng, scrape vẫn khỏe và alert quan trọng còn dữ liệu.
7. **Theo dõi storage/retention:** series cũ có thể vẫn được giữ tới khi hết retention; không giả định sửa code làm dữ liệu lịch sử biến mất ngay.
8. **Ghi nhận và phòng ngừa:** cập nhật budget, schema review, test và runbook để tránh tái diễn.

Không xóa index hoặc giảm retention đột ngột để xử lý cardinality nếu chưa đánh giá yêu cầu lưu giữ và khả năng khôi phục. Nếu cần emergency drop, ghi lại người quyết định, phạm vi và tác động tới khả năng điều tra.

## 13. Ví dụ: kiểm soát metrics cho Order API

Giả sử Order API có 40 route template, 5 HTTP methods, 5 status classes, 3 region và 2 môi trường đang chạy. Nếu mỗi tổ hợp đều xuất hiện, counter request có thể có tối đa khoảng:

\[
40 \times 5 \times 5 \times 3 \times 2 = 6.000\ series
\]

Con số này có thể chấp nhận tùy budget và các metric khác. Nếu nhóm thêm `customer_id` với 500.000 giá trị, upper bound tăng lên 3 tỷ tổ hợp. Một label đã làm thiết kế mất kiểm soát.

**Thiết kế lại:** bỏ customer ID khỏi metric; giữ route template, method, status class, region và environment. Nếu cần điều tra một khách hàng cụ thể, dùng log/trace với quyền truy cập phù hợp và correlation ID.

**Latency histogram:** nhóm chọn bucket tập trung quanh SLO p95 300 ms, ví dụ `0.05`, `0.1`, `0.2`, `0.3`, `0.5`, `1`, `2.5`, `5` giây và `+Inf`. Số bucket được review cùng label combinations để dự báo series.

**Scrape:** metric API quan trọng được scrape mỗi 30 giây; exporter hạ tầng ít biến động dùng interval dài hơn theo nhu cầu. Nhóm kiểm tra sample count per target và tránh scrape duplicate.

**Ngân sách:** nhóm xác định budget active series cho service sau khi đo baseline và cộng phần tăng trưởng đã dự báo. Cảnh báo được đặt trước ngưỡng, có owner và dashboard top series. Các số budget chính thức được lưu trong quy trình quản trị nội bộ.

**Xác minh:** load test với số route, traffic và target đại diện; kiểm tra active series, churn, sample volume, query latency và chi phí ước lượng. Đảm bảo dashboard SLO và alert vẫn hoạt động sau khi bỏ label không cần thiết.

## 14. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Metric inventory | Danh sách metric family, mục đích, owner và label schema | Review label source và tập giá trị hợp lệ |
| Cardinality estimate | Ước lượng tổ hợp label, histogram expansion và active series | Tính upper bound, kiểm tra bằng staging/load test |
| Budget | Budget theo service/metric family, baseline và ngưỡng cảnh báo | Đối chiếu actual với budget và người chịu trách nhiệm |
| Scrape design | Target list, scrape interval, exporter và sample count | Kiểm tra target trùng, scrape duration và failures |
| Cost model | Samples/day, ingest bytes, retention, replication và query cost | So sánh với mô hình tính phí thực tế của backend |
| Label governance | Quy tắc allowlist, route template và cấm dynamic labels | Kiểm tra code/instrumentation và test dữ liệu canary |
| Histograms | Bucket boundaries, label set và mục tiêu SLO | Tính series expansion và kiểm tra query p95/SLO |
| Aggregation | Recording rules, source aggregation và retention | Xác nhận aggregation không làm mất tín hiệu quan trọng |
| Monitoring | Dashboard active series, churn, ingest, scrape và query | Tạo tải thử và xác minh cảnh báo budget |
| Incident response | Runbook cardinality spike và owner escalation | Tabletop hoặc diễn tập với metric test có cardinality tăng |

### 14.1. Tiêu chí sẵn sàng

Thiết kế metrics có thể được xem là sẵn sàng khi:

- Metric family có mục đích vận hành, owner và schema rõ.
- Label có tập giá trị hữu hạn hoặc ngoại lệ đã được phê duyệt.
- Không đưa định danh request/user/transaction hoặc dữ liệu tự do vào label tổng quát.
- Cardinality và histogram expansion đã được ước lượng.
- Scrape interval, target count và sample volume phù hợp với nhu cầu.
- Có budget, dashboard và cảnh báo trước ngưỡng.
- Có mô hình chi phí theo cách tính thực tế của nền tảng.
- Load test hoặc staging test xác nhận cardinality, churn và query performance.
- Có runbook xử lý tăng đột biến mà không làm mất SLI/SLO quan trọng.

Nếu chưa biết label nào tạo ra phần lớn series hoặc không có owner cho ngân sách metrics, đó là khoảng trống vận hành cần giải quyết trước production.

## 15. Checklist kiểm soát cardinality và chi phí

### Thiết kế metric và label

- [ ] Mỗi metric có câu hỏi vận hành và owner cụ thể.
- [ ] Label dùng enum, route template hoặc danh mục có giới hạn.
- [ ] Không có user ID, request ID, trace ID, order ID hoặc raw URL làm label.
- [ ] Error type và status được chuẩn hóa.
- [ ] Label mới được review về cardinality, privacy và cost.
- [ ] Histogram bucket được chọn theo SLO và có tính series expansion.

### Thu thập và lưu trữ

- [ ] Scrape interval phù hợp với độ phân giải cần thiết.
- [ ] Target list không có scrape duplicate không cần thiết.
- [ ] Metric không dùng được xem xét loại bỏ trước ingestion.
- [ ] Đã phân biệt local ingest với remote-write filtering.
- [ ] Sample volume, retention, replication và storage đã được dự báo.
- [ ] Recording rules không bị hiểu nhầm là tự giảm raw series.

### Ngân sách và giám sát

- [ ] Có cardinality budget theo service/metric family.
- [ ] Có dashboard active series, churn, samples/sec và scrape failures.
- [ ] Có cảnh báo khi tiến gần hoặc vượt budget.
- [ ] Chi phí có thể phân bổ tới service/team owner.
- [ ] Có quy trình review ngoại lệ và thời hạn.

### Ứng phó và bằng chứng

- [ ] Có runbook xử lý cardinality spike.
- [ ] Có load test đại diện và kết quả xác minh.
- [ ] Dashboard SLO/alert vẫn hoạt động sau tối ưu.
- [ ] Có người chịu trách nhiệm và thời hạn xử lý phát hiện còn mở.
- [ ] Bằng chứng ORR gắn với đúng phiên bản instrumentation và cấu hình scrape.

## 16. Những sai lầm thường gặp

**Thêm `user_id` hoặc `request_id` để tiện lọc dashboard.** Mỗi giá trị có thể tạo một series mới. Dùng logs/traces cho điều tra theo từng request.

**Dùng raw URL làm label.** ID trong path và query string làm cardinality tăng liên tục. Dùng route template từ router.

**Chỉ tính số metric name.** Một metric có nhiều tổ hợp label và histogram buckets có thể tạo hàng chục nghìn series. Tính theo label combinations và expansion.

**Chỉ nhìn active series.** Churn cao có thể tạo chi phí metadata lớn dù active series không tăng nhiều. Theo dõi series creation và churn.

**Scrape mọi thứ với interval ngắn.** Tần suất cao làm tăng samples và chi phí mà không phải lúc nào cũng cải thiện quyết định vận hành. Chọn interval theo nhu cầu.

**Dùng recording rule rồi nghĩ raw cost đã giảm.** Rule tạo series tổng hợp nhưng raw series vẫn được ingest nếu không có thay đổi khác. Kiểm soát ở nguồn hoặc pipeline ingest.

**Xóa label để ép gộp series.** Nhiều series có thể collision hoặc mất ý nghĩa. Aggregation phải được thực hiện có chủ đích.

**Drop metric mà không kiểm tra alert.** Có thể làm mất tín hiệu SLO hoặc capacity. Xác định consumer của metric trước khi drop.

**Tăng quota thay vì sửa thiết kế.** Quota cao hơn có thể trì hoãn nhưng không giải quyết label không giới hạn. Sửa nguồn cardinality trước.

**Không có owner và budget.** Khi chi phí tăng, không ai biết metric nào chịu trách nhiệm. Gắn owner và quy trình review cho từng service.

## 17. Duy trì quản trị metrics trong vòng đời dịch vụ

Cardinality thay đổi khi thêm route, tenant, exporter, instrumentation, label hoặc histogram bucket. Mỗi thay đổi có thể ảnh hưởng số series và chi phí dù logic nghiệp vụ không đổi. Vì vậy, schema metrics cần được quản trị như một interface: có owner, review, version và kiểm thử trước khi rollout.

Định kỳ xem top metric families theo active series, series churn và samples ingested. So sánh actual với budget, dự báo tăng trưởng và chi phí. Khi có deployment làm cardinality tăng, liên kết thay đổi với metric family và label mới để xử lý tại nguồn. Sau khi tối ưu, kiểm tra lại dashboard, alert, SLI/SLO và truy vấn điều tra để bảo đảm tín hiệu quan trọng còn nguyên.

Service owner chịu trách nhiệm mục đích đo lường và budget của dịch vụ; nhóm phát triển quản lý instrumentation và label schema; platform/observability owner quản lý scrape, ingest, retention và backend; FinOps hoặc cost owner hỗ trợ phân tích chi phí. Người nhận bàn giao cần biết budget hiện tại, dashboard theo dõi cardinality, cách xin ngoại lệ và người xử lý khi vượt ngưỡng.

Kiểm soát số lượng tổ hợp nhãn và chi phí thu thập chỉ số là một quyết định thiết kế có thể đo lường. Khi label có giới hạn, histogram được chọn theo SLO, scrape phù hợp, chi phí được dự báo và cardinality được giám sát, hệ thống quan sát có thể mở rộng cùng dịch vụ mà vẫn cung cấp tín hiệu đủ nhanh và đáng tin cậy cho production.
