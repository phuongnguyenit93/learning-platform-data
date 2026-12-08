# Tạo metric từ log để biểu diễn tần suất hoặc tỷ lệ

Một panel Logs cho người vận hành thấy từng dòng log: request timeout, exception, payment declined hay một lần retry. Khi cần trả lời **“có bao nhiêu lỗi trong mỗi phút?”, “tốc độ log ERROR đang tăng hay giảm?”** hoặc **“trong các request được ghi nhận, tỷ lệ nào có status 5xx?”**, xem từng dòng riêng lẻ sẽ không đủ. Grafana có thể truy vấn Loki bằng **LogQL metric queries** để chuyển log events thành chuỗi số liệu tổng hợp như **số dòng trong cửa sổ, số dòng mỗi giây, dung lượng log mỗi giây, trung bình hoặc phân vị của một trường số**.

Bài học thuộc chương **Hiển thị log** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là tạo **metric từ log để biểu diễn tần suất hoặc tỷ lệ**, hiểu đúng đơn vị đo và giới hạn của dữ liệu log khi dùng cho dashboard, SLI/SLO hay cảnh báo.

> **Điểm cần nhớ:** LogQL metric query tạo ra **kết quả số được tính từ log trong lúc truy vấn**. Nó không tự động biến log thành một Prometheus metric được lưu bền vững. **Số dòng log/giây không mặc nhiên là request/giây**, và **tỷ lệ dòng ERROR không mặc nhiên là tỷ lệ request thất bại**. Muốn diễn giải đúng, cần định nghĩa một log event đại diện cho điều gì, phạm vi lấy mẫu có đầy đủ không và tử số/mẫu số có cùng cohort không.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **log query** hiển thị sự kiện với **metric query** tổng hợp log thành dữ liệu số.
2. Dùng các range aggregations trong LogQL như **count_over_time**, **rate**, **bytes_over_time**, **bytes_rate**, **sum_over_time**, **avg_over_time** và **quantile_over_time**.
3. Hiểu cách dùng **JSON/logfmt/regexp parsers**, pipeline filters và **unwrap** để trích xuất trường số.
4. Tính tần suất log ERROR, timeout, retry hoặc event nghiệp vụ theo service, region và environment.
5. Tính tỷ lệ từ log khi tử số/mẫu số cùng loại event, cùng bộ lọc, cùng cửa sổ và có độ bao phủ phù hợp.
6. Phân biệt **log-line rate**, **request rate**, **error-event ratio** và **request error ratio**.
7. Kiểm soát **label cardinality**, tránh tạo stream theo request ID, trace ID hoặc user ID.
8. Xử lý **No data, zero, parse error, ingestion lag, duplicate logs và sampling**.
9. Trình bày metric-derived-from-logs trong Grafana Time series, Stat, Table hoặc Bar chart, đồng thời liên kết sang Explore và Tempo.
10. Kiểm tra query, đơn vị, cửa sổ thời gian, hiệu năng và điều kiện alert trước khi đưa vào dashboard vận hành.

## 2. Log query và metric query khác nhau thế nào?

### 2.1. Log query: xem từng sự kiện

~~~logql
{env="prod", service="checkout"} |= "timeout"
~~~

Truy vấn này chọn log streams có labels phù hợp rồi lọc các dòng chứa chuỗi timeout. Trong Grafana Explore/Logs, kết quả là **các log entries**, có timestamp, nội dung và labels. Người xem có thể đọc stack trace, message, request context hoặc trace ID.

### 2.2. Metric query: tổng hợp nhiều sự kiện thành số

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"} |= "timeout" [5m]
  )
)
~~~

Kết quả là **số log lines chứa timeout trong cửa sổ 5 phút**, được tổng hợp theo service. Đây là numeric result phù hợp cho Time series hoặc Stat.

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"} |= "timeout" [5m]
  )
)
~~~

Kết quả là **tốc độ log lines phù hợp mỗi giây**, tính trên cửa sổ 5 phút.

### 2.3. So sánh ngắn

| Loại truy vấn | Kết quả | Dùng để trả lời |
|---|---|---|
| **Log query** | Các dòng log riêng lẻ | Lỗi nào xảy ra? Nội dung gì? Trace ID nào? |
| **count_over_time** | Số log entries trong cửa sổ | Có bao nhiêu event trong 5 phút? |
| **rate(log-range)** | Số log entries mỗi giây | Tần suất event đang tăng hay giảm? |
| **bytes_over_time** | Số byte log trong cửa sổ | Dung lượng log phát sinh bao nhiêu? |
| **bytes_rate** | Byte mỗi giây | Tốc độ phát sinh dữ liệu log? |
| **unwrap + avg/quantile** | Thống kê trường số trong log | Duration trung bình/p95 được ghi nhận? |

### 2.4. Metric query không tự ghi metric vào Prometheus

Một LogQL metric query được Loki đánh giá từ log data và trả về **numeric time series** cho Grafana. Chỉ vì panel hiển thị một đường số liệu không có nghĩa:

- Một metric mới đã được ghi vào Prometheus.
- Metric đó đã có retention độc lập với log storage.
- Một service khác có thể scrape metric đó như một endpoint Prometheus.
- Dữ liệu đã được materialize thành recording rule.

Nếu cần số liệu dùng lại lâu dài hoặc phục vụ nhiều hệ thống, xem khả năng **recording rules** của Loki Ruler hoặc một pipeline metric riêng phù hợp với kiến trúc. Cần xác nhận tính năng và cách lưu/đánh giá theo phiên bản, mode triển khai.

## 3. Trước khi viết LogQL: xác định log event đại diện cho điều gì

### 3.1. Một dòng log có thể không tương đương một request

Một request checkout có thể sinh ra:

~~~text
INFO request received
DEBUG validate cart
INFO call inventory
WARN retry inventory
ERROR payment timeout
INFO request completed status=503
~~~

Nếu đếm dòng ERROR, ta có **một error log line**. Nếu đếm tất cả log lines, ta có **sáu log lines**. Nhưng số request vẫn chỉ là **một**.

Vì vậy, các phép đo sau khác nhau:

- **ERROR log lines:** số dòng có level ERROR.
- **Failed operation events:** số sự kiện thể hiện một thao tác thất bại.
- **Failed request count:** số request kết thúc thất bại.
- **Request error ratio:** số request thất bại / tổng request đủ điều kiện.
- **Retry rate:** số lần retry / đơn vị thời gian hoặc tổng operation.

Không đặt tên một panel **Request error rate** nếu query chỉ đếm số dòng ERROR.

### 3.2. Thiết kế event log có cấu trúc

~~~json
{
  "timestamp": "2026-12-08T06:30:00Z",
  "event": "request_completed",
  "service": "checkout",
  "env": "prod",
  "region": "apac",
  "route": "/orders",
  "method": "POST",
  "status_code": 503,
  "duration_ms": 820,
  "trace_id": "example-trace-id"
}
~~~

Trong ví dụ, event **request_completed** đại diện **một request đã kết thúc**. Nếu ứng dụng đảm bảo ghi đúng một event như vậy cho mỗi request đủ điều kiện, có thể dùng các event này làm cơ sở tính request count và request error ratio từ logs.

Nếu ứng dụng ghi event này nhiều lần cho một request do retries hoặc duplicate delivery, cần có định danh logical request và quy tắc deduplication. Không được mặc định mỗi dòng request_completed là một request duy nhất nếu instrumentation không bảo đảm.

### 3.3. Hợp đồng log cần xác định

| Trường | Câu hỏi cần trả lời |
|---|---|
| event | Đây là request started, completed, retry hay exception? |
| service | Tên service có chuẩn hóa không? |
| env | Production/staging có dùng giá trị nhất quán không? |
| status_code | Kiểu số hay chuỗi? Có phải response cuối cùng không? |
| duration_ms | Đơn vị ms hay seconds? Có giá trị null không? |
| route | Route template hay raw URL? |
| trace_id | Có được ghi đầy đủ? Có sampling không? |
| request_id | Có duplicate/retry? Có cần dedup? |
| timestamp | Là thời điểm event hay thời điểm ingest? |
| sampling | Có bỏ bớt success logs hoặc chỉ giữ error logs không? |

Một metric log-derived chỉ tốt khi **hợp đồng event đủ rõ**. Nếu log schema thay đổi, query có thể tiếp tục chạy nhưng đếm sai.

## 4. Chọn labels và kiểm soát cardinality

Loki tổ chức dữ liệu theo **log streams**, được xác định bởi tập labels. Label phù hợp giúp chọn stream nhanh; label có cardinality quá cao làm tăng số stream và chi phí index/storage.

### 4.1. Labels thường hữu ích

~~~text
env="prod"
cluster="apac-1"
namespace="commerce"
service="checkout"
container="checkout-api"
region="apac"
~~~

Những labels này có số lượng giá trị tương đối hữu hạn và thường có ý nghĩa vận hành.

### 4.2. Không biến mọi trường JSON thành indexed label

Tránh đưa các trường có giá trị gần như duy nhất cho mỗi sự kiện vào labels:

- request_id
- trace_id
- user_id
- email
- session ID
- raw URL có ID động
- exception message tự do
- transaction UUID

Các trường đó có thể giữ trong log body, structured metadata hoặc được parser trích xuất trong lúc query khi cần. Đừng gắn chúng thành stream labels chỉ để tiện group by.

### 4.3. Phân biệt stream labels và parsed fields

- **Stream labels:** có sẵn để chọn streams ở selector.
- **Parsed fields/labels:** được trích từ JSON/logfmt/regexp trong pipeline.
- **Structured metadata:** metadata gắn với log entry theo cấu hình ingestion; cách truy vấn phụ thuộc schema/phiên bản.

~~~logql
{env="prod", service="checkout"}
| json
| level="error"
~~~

env và service ở selector cần tồn tại như stream labels. level có thể được parser lấy từ JSON rồi dùng làm filter trong pipeline. Đừng đưa một field parsed-only vào selector ban đầu như thể nó chắc chắn là indexed label.

### 4.4. Cardinality của kết quả metric query

Ngay cả khi không tạo stream label mới, **sum by (request_id)** hoặc **sum by (trace_id)** sau parser có thể tạo một time series cho mỗi ID. Điều đó làm kết quả rất lớn, chậm và khó hiển thị.

Chỉ giữ các chiều có ý nghĩa tổng hợp như **service, region, env, route template, status class**. Với điều tra từng request, dùng Logs/Trace view thay vì tạo hàng nghìn series trong dashboard tổng quan.

## 5. Các range aggregations quan trọng trong LogQL

Các hàm này nhận **log range hoặc unwrapped range** và trả kết quả số. Cần phân biệt hàm áp dụng trên số lượng/dung lượng log entries với hàm áp dụng trên trường numeric đã unwrap.

| Hàm | Đầu vào chính | Kết quả | Ví dụ sử dụng |
|---|---|---|---|
| count_over_time | Log range | Số log entries trong cửa sổ | Số lỗi trong 5 phút |
| rate | Log range | Log entries/giây | Tốc độ log ERROR |
| bytes_over_time | Log range | Số byte trong cửa sổ | Dung lượng log |
| bytes_rate | Log range | Byte/giây | Tốc độ ingest theo stream |
| sum_over_time | Unwrapped range | Tổng các giá trị numeric | Tổng bytes/request size được ghi |
| avg_over_time | Unwrapped range | Trung bình numeric | Duration trung bình |
| min_over_time | Unwrapped range | Giá trị nhỏ nhất | Duration thấp nhất được ghi |
| max_over_time | Unwrapped range | Giá trị lớn nhất | Duration cao nhất được ghi |
| quantile_over_time | Unwrapped range | Phân vị của các giá trị | p95 duration từ log |
| rate_counter | Unwrapped counter range | Rate của counter đã unwrap | Tốc độ tăng của trường counter trong log |
| absent_over_time | Log range | Tín hiệu khi không có entries | Phát hiện stream không có log trong cửa sổ |

Danh sách và hành vi cụ thể cần đối chiếu phiên bản Loki đang triển khai. Các hàm **rate** trên log range và **rate_counter** trên unwrapped counter có ngữ nghĩa khác nhau.

## 6. Đếm số log entries bằng count_over_time

### 6.1. Đếm toàn bộ logs của checkout

~~~logql
sum(
  count_over_time(
    {env="prod", service="checkout"}[5m]
  )
)
~~~

Kết quả là tổng số **log entries** của stream checkout trong cửa sổ 5 phút, sau khi cộng các streams phù hợp.

### 6.2. Đếm log ERROR

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"} |= "ERROR" [5m]
  )
)
~~~

Đây là số dòng log chứa chuỗi ERROR trong 5 phút, nhóm theo service.

Nếu log JSON có field level:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | level="error"
    [5m]
  )
)
~~~

Cách này lọc theo field đã parse. Cần xác nhận dữ liệu dùng error, ERROR, Error hay một giá trị khác.

### 6.3. Đếm timeout hoặc retry

~~~logql
sum by (service) (
  count_over_time(
    {env="prod"}
      |= "timeout"
    [5m]
  )
)
~~~

~~~logql
sum by (service) (
  count_over_time(
    {env="prod"}
      | json
      | event="retry"
    [5m]
  )
)
~~~

Tên panel nên phản ánh đúng event:

- Timeout log lines / 5m
- Retry events / 5m

Không gọi cả hai là request failures nếu một request có thể tạo nhiều timeout hoặc retry.

### 6.4. Cửa sổ là cửa sổ trượt

Khi chạy range query trong Grafana, biểu thức:

~~~logql
count_over_time({service="checkout"}[5m])
~~~

được đánh giá tại nhiều thời điểm. Mỗi điểm thường là số entries trong **5 phút đứng trước thời điểm đó**. Các cửa sổ liền kề có thể chồng lấn. Đây không phải các bucket 5 phút không chồng lấn được đóng sẵn.

Ví dụ điểm 10:05 đếm khoảng 10:00–10:05; điểm 10:06 đếm khoảng 10:01–10:06. Khi đọc biểu đồ, hãy hiểu đây là rolling count.

## 7. Tốc độ log entries mỗi giây bằng rate

### 7.1. Từ count sang rate

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"} |= "ERROR" [5m]
  )
)
~~~

Kết quả có đơn vị **log entries/second** (dòng log phù hợp mỗi giây), được ước lượng từ cửa sổ 5 phút.

Nếu query trả 0,2, nghĩa là trung bình khoảng **0,2 dòng log phù hợp mỗi giây** trong cửa sổ, tương đương khoảng 12 dòng/phút. Không có nghĩa service chỉ xử lý 0,2 request/giây.

### 7.2. Chọn cửa sổ hợp lý

| Cửa sổ | Ưu điểm | Rủi ro |
|---|---|---|
| [1m] | Phản ứng nhanh | Dao động lớn, dễ No data khi log thưa |
| [5m] | Cân bằng cho vận hành | Làm mượt spike rất ngắn |
| [15m] | Ổn định hơn | Phản ứng chậm hơn |
| [1h] | Tổng quan dài hơn | Che đỉnh ngắn và thay đổi gần đây |

Cửa sổ phải phù hợp mục tiêu. Đừng dùng [1m] cho mọi panel chỉ vì muốn realtime; ingestion lag và lượng log nhỏ có thể làm đường biểu đồ dao động.

### 7.3. So sánh count_over_time và rate

Với cùng log selector và cửa sổ:

- count_over_time(...[5m]): số entries trong 5 phút.
- rate(...[5m]): entries mỗi giây, ước lượng trong 5 phút.

Nếu muốn hiển thị **entries/minute**, có thể nhân rate với 60:

~~~logql
60 *
sum by (service) (
  rate({env="prod", service="checkout"} |= "ERROR" [5m])
)
~~~

Đặt Unit phù hợp trong Grafana, ví dụ logs/min. Không nhân 60 rồi lại ghi đơn vị logs/s.

## 8. Dung lượng log bằng bytes_over_time và bytes_rate

Tần suất log tăng có thể do lỗi lặp lại, nhưng một log stack trace dài cũng có thể làm dung lượng tăng mạnh dù số dòng không nhiều.

### 8.1. Dung lượng trong cửa sổ

~~~logql
sum by (service) (
  bytes_over_time(
    {env="prod", service="checkout"}[5m]
  )
)
~~~

Kết quả là số byte log trong 5 phút theo service.

### 8.2. Tốc độ phát sinh bytes

~~~logql
sum by (service) (
  bytes_rate(
    {env="prod", service="checkout"}[5m]
  )
)
~~~

Kết quả là **bytes/second**. Có thể đổi sang MiB/s hoặc chọn unit phù hợp ở Grafana.

### 8.3. Khi nào dùng byte rate?

- Theo dõi log volume bất thường.
- Phát hiện stack traces hoặc payload quá lớn.
- Ước lượng áp lực ingestion.
- So sánh service phát log nhiều nhất.
- Phát hiện debug logging vô tình bật ở production.

**Byte rate không phải số request và không phải mức độ nghiêm trọng.** Một stack trace lớn có thể chiếm nhiều bytes hơn nhiều lỗi ngắn. Kết hợp với log count và error-event rate để hiểu nguyên nhân.

## 9. Parse JSON/logfmt/regexp và lọc đúng field

### 9.1. JSON parser

~~~logql
{env="prod", service="checkout"}
| json
| level="error"
~~~

Parser JSON trích các field từ log để lọc. Các field không có trong log hoặc parse lỗi có thể làm kết quả khác dự đoán.

### 9.2. Logfmt parser

~~~logql
{env="prod", service="checkout"}
| logfmt
| level="error"
~~~

Chọn parser theo định dạng thật; không dùng JSON parser cho logfmt hoặc giả định mọi message đều có cùng schema.

### 9.3. Regexp parser

Với log dạng text có cấu trúc ổn định, có thể trích trường bằng regexp parser:

~~~logql
{service="checkout"}
| regexp "status=(?P<status>[0-9]+) duration_ms=(?P<duration>[0-9]+)"
| status >= 500
~~~

Regexp parser phù hợp khi format rõ, nhưng dễ hỏng nếu log message thay đổi. Ưu tiên JSON/logfmt có schema rõ nếu có thể.

### 9.4. Filter parser errors

Khi dùng parser, Loki có thể gắn nhãn **__error__** cho entry parse thất bại. Nếu metric query chỉ tính những bản ghi parse thành công, thêm filter phù hợp:

~~~logql
{env="prod", service="checkout"}
| json
| __error__=""
| level="error"
~~~

Nếu loại bỏ parser failures khỏi metric chính, nên có **metric riêng đếm parse errors**; nếu không, dashboard có thể trông như log errors giảm chỉ vì parser bắt đầu thất bại.

## 10. Unwrap: tạo metric từ trường số trong log

**unwrap** trích một giá trị numeric từ field đã parse để các range aggregations tính trên **giá trị đó**, thay vì đếm số dòng.

### 10.1. Trung bình duration

~~~logql
avg_over_time(
  {env="prod", service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

Kết quả là **duration trung bình tính bằng ms** của các log entries có duration_ms hợp lệ trong cửa sổ 5 phút.

### 10.2. p95 duration từ logs

~~~logql
quantile_over_time(
  0.95,
  {env="prod", service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

Kết quả là phân vị 95 của **các duration được ghi trong log**, không nhất thiết bằng p95 từ histogram Prometheus. Nếu logs bị sampling hoặc chỉ ghi request chậm, phân vị này có thể thiên lệch.

### 10.3. Tổng một trường numeric

~~~logql
sum_over_time(
  {service="checkout"}
    | json
    | unwrap response_bytes
    | __error__="" [5m]
)
~~~

Kết quả là tổng các giá trị response_bytes trong cửa sổ, với điều kiện mỗi log entry có ý nghĩa và đơn vị phù hợp. Nếu trường là kích thước response của mỗi request, tổng có thể đại diện tổng bytes được ghi nhận; cần xem sampling và duplicate.

### 10.4. Rate của trường counter được ghi trong log

Nếu log ghi snapshot counter tăng dần, có thể dùng **rate_counter** sau unwrap theo cú pháp và semantics mà Loki version hỗ trợ:

~~~logql
rate_counter(
  {service="checkout"}
    | json
    | unwrap bytes_sent_total
    | __error__="" [5m]
)
~~~

Chỉ dùng khi field thực sự là **counter tích lũy**, có hành vi reset hiểu được. Nếu mỗi log chỉ ghi số bytes của một response, đó là gauge/event value, không phải counter; hãy dùng hàm tổng hợp phù hợp như sum_over_time.

### 10.5. Tránh nhầm p95 log với p95 SLI

- Histogram metric Prometheus thường được instrument cho tập request được đo, có cấu trúc bucket/observation.
- quantile_over_time trên logs chỉ tính phân vị từ các log entries có field duration hợp lệ.
- Sampling, missing logs, retries và log emission policy có thể làm tập mẫu khác traffic thực.

Đặt tên panel rõ **p95 duration from completion logs** nếu nguồn là logs; không gọi là service latency SLI nếu chưa chứng minh độ bao phủ.

## 11. Tạo tần suất và tỷ lệ từ log events

### 11.1. Error event rate

Giả sử log JSON có event request_completed và status_code. Để đếm request completion logs có status 5xx:

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
~~~

Kết quả là **request-completion log events/giây có status 5xx**, nếu mỗi completion log đại diện đúng một request và log được ghi đầy đủ.

### 11.2. Error event count và total event count

**Tử số:**

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
~~~

**Mẫu số:**

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

Hai vế dùng cùng stream selector, event type, parser và điều kiện parse thành công. Tử số chỉ thêm điều kiện status 5xx.

### 11.3. Error ratio từ completion logs

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
/
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

Raw result là tỷ lệ **0–1**. Trong Grafana, dùng **Percent (0.0–1.0)** để hiển thị 0,05 thành 5%.

**Chỉ gọi là request error ratio khi có hợp đồng log bảo đảm một completion event cho mỗi request đủ điều kiện**, không sampling/drop khác nhau và không duplicate. Nếu log chỉ là các dòng exception, hãy gọi là **error-event ratio** hoặc **error-log-line ratio**.

### 11.4. Cùng phạm vi ở cả hai vế

| Chiều | Tử số và mẫu số cần cùng gì? |
|---|---|
| Stream | Cùng env, service, cluster/tenant |
| Event type | Cùng request_completed |
| Parser | Cùng JSON/logfmt schema và cách xử lý parse error |
| Time | Cùng [5m] hoặc cùng cửa sổ được định nghĩa |
| Cohort | Cùng route, method, region, version nếu lọc |
| Đơn vị | Cùng completion events hoặc cùng request IDs đã deduplicated |
| Sampling | Cùng chính sách lấy mẫu và độ bao phủ |

Nếu tử số đếm log ERROR nhưng mẫu số đếm request_completed, hai vế không cùng đơn vị quan sát.

## 12. Không có error logs: zero hay No data?

### 12.1. Ba trạng thái phải phân biệt

| Tình huống | Diễn giải |
|---|---|
| Query có numeric result 0 | Có kết quả số 0 theo phép tính |
| Query không trả series | No data: không có matching log entries/stream/result |
| Query lỗi hoặc timeout | Không có kết quả hợp lệ do truy vấn thất bại |

Một stream selector tồn tại nhưng không có dòng phù hợp với |= "ERROR" có thể khiến query không trả series. Không tự giả định kết quả sẽ là 0.

### 12.2. Numerator vắng, denominator có dữ liệu

Nếu denominator có completion events nhưng numerator không có 5xx events, theo hợp đồng instrumentation có thể hiểu **không có lỗi trong cửa sổ**. Để tạo zero numerator có labels tương ứng, có thể dùng vector matching:

~~~logql
(
  sum by (service) (
    count_over_time(
      {env="prod", service="checkout"}
        | json
        | event="request_completed"
        | __error__=""
        | status_code >= 500
        | status_code < 600
      [5m]
    )
  )
  or on (service)
  (
    0 *
    sum by (service) (
      count_over_time(
        {env="prod", service="checkout"}
          | json
          | event="request_completed"
          | __error__=""
        [5m]
      )
    )
  )
)
/
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

Chỉ dùng khi **denominator có đủ dữ liệu** và việc numerator vắng thật sự có nghĩa zero error events. Nếu cả hai cùng vắng, kết quả vẫn No data. Nếu log ingestion ngừng, không được biến toàn bộ tỷ lệ thành 0%.

### 12.3. absent_over_time: phát hiện không có log

~~~logql
absent_over_time(
  {env="prod", service="checkout"}[5m]
)
~~~

Có thể dùng để phát hiện không có log entries phù hợp trong 5 phút. Tuy nhiên:

- Service ít traffic có thể hợp lệ không phát log trong cửa sổ.
- Một stream không có log không chứng minh Loki ingestion pipeline hỏng.
- Nếu selector chỉ bắt ERROR logs, không có lỗi có thể là điều tốt.
- Cần đối chiếu request volume hoặc một heartbeat/log event định kỳ để phát hiện ingestion outage.

Một cách tốt hơn là theo dõi **heartbeat event** hoặc nguồn telemetry health riêng, đồng thời dùng metric request volume để biết service có traffic hay không.

### 12.4. Parse errors và missing fields

Nếu query thêm **__error__=""**, các log parse thất bại bị loại khỏi metric. Nên tạo panel riêng cho parse errors, missing fields hoặc schema drift. Nếu không, số error events có thể giảm giả tạo sau một lần thay đổi format.

## 13. Pipeline filters: tối ưu trước khi tổng hợp

Một query LogQL thường có các lớp:

1. **Stream selector:** chọn labels đã index.
2. **Line filters:** lọc chuỗi hoặc regex trên log line.
3. **Parser:** JSON/logfmt/regexp.
4. **Label filters:** lọc field đã parse.
5. **Unwrap:** lấy numeric field nếu cần.
6. **Range aggregation:** tính count/rate/quantile.

### 13.1. Lọc stream sớm

~~~logql
{env="prod", service="checkout"}
|= "ERROR"
| json
| level="error"
~~~

Selector giảm tập streams trước; line filter giảm log lines; parser chỉ chạy trên phần còn lại. Cách sắp xếp này thường giúp tiết kiệm công sức parse.

### 13.2. Tránh selector quá rộng

~~~logql
{env=~".+"}
| json
| level="error"
~~~

Một selector rộng có thể quét nhiều streams và log volume lớn. Hãy thêm labels ổn định và cần thiết như service, cluster, namespace, env nếu có.

### 13.3. Dùng regex có chủ đích

**|~** và regex label match có thể tốn chi phí hơn filter chuỗi đơn giản. Khi chỉ tìm một chuỗi cố định, ưu tiên **|= "timeout"** thay cho regex rộng. Khi cần nhóm status, parse status numeric rồi dùng range filter có ý nghĩa.

### 13.4. Giới hạn cửa sổ và số series

- Không dùng [30d] trên toàn bộ logs chỉ để tạo một panel refresh liên tục nếu không có nhu cầu.
- Chỉ giữ labels cần thiết trong sum by.
- Dùng dashboard time range và query step phù hợp.
- Tránh nhiều query gần giống nhau quét cùng streams.
- Kiểm tra query stats/inspector và backend resource khi query chậm.

## 14. Grafana dashboard: hiển thị metric từ log

### 14.1. Chọn visualization theo câu hỏi

| Câu hỏi | Visualization gợi ý | Unit |
|---|---|---|
| Tốc độ ERROR logs theo thời gian? | **Time series** | logs/s |
| Có bao nhiêu timeout trong 5 phút? | **Stat** | log entries |
| Service nào phát nhiều ERROR nhất? | **Bar chart/Table** | log entries hoặc logs/s |
| Dung lượng logs tăng thế nào? | **Time series** | bytes/s, MiB/s |
| p95 duration ghi trong completion logs? | **Time series/Stat** | ms hoặc seconds |
| Tỷ lệ completion events 5xx? | **Stat/Time series** | Percent (0.0–1.0) |

### 14.2. Tên panel phải thể hiện đơn vị quan sát

Tên rõ:

- Checkout ERROR log lines/s — 5m
- Request completion events 5xx ratio — 5m
- Loki bytes/s by service
- p95 duration from completion logs — 5m

Tên mơ hồ:

- Error rate
- Traffic
- Latency

Nếu panel đếm logs, hãy ghi rõ **logs/events**; không đặt nhãn requests/s khi query thực tế đếm log entries.

### 14.3. Cấu hình panel cơ bản

1. Mở dashboard và chọn **Add visualization**.
2. Chọn data source **Loki**.
3. Chuyển query editor sang chế độ metric query nếu UI có lựa chọn.
4. Viết LogQL có range aggregation.
5. Chọn **Time series**, **Stat** hoặc **Bar chart**.
6. Kiểm tra field name, legend, unit và query type (Range/Instant).
7. Xác nhận time range và step.
8. Mở **Query inspector** để xem query nội suy, thời gian thực thi và kết quả.
9. Chọn **Apply**, sau đó **Save dashboard**.
10. Mở lại dashboard và xác nhận query/legend/unit vẫn đúng.

Tên và vị trí controls phụ thuộc Grafana/Loki plugin version. Nếu editor đang ở Logs mode, kết quả có thể là log entries chứ không phải metric series; hãy kiểm tra preview trước khi chọn visualization.

### 14.4. Query range và instant

- **Range query:** Grafana đánh giá biểu thức tại nhiều thời điểm, phù hợp Time series.
- **Instant query:** đánh giá một thời điểm, phù hợp Stat hoặc một giá trị hiện tại nếu semantics đúng.

Với count_over_time(...[5m]), range query tạo một đường rolling count theo thời gian. Instant query cho một giá trị count trong cửa sổ 5 phút gần thời điểm đánh giá.

### 14.5. Unit, legend và threshold

- rate(log-range) → logs/s.
- count_over_time → entries/window.
- bytes_rate → bytes/s.
- avg_over_time(unwrap duration_ms) → milliseconds.
- Ratio 0–1 → Percent (0.0–1.0).

Threshold chỉ thay đổi cách hiển thị mức độ; nó không tự tạo alert rule. Hãy thêm mô tả panel ghi rõ query window và định nghĩa event.

## 15. Variables và cửa sổ truy vấn

### 15.1. Lọc theo service/environment

~~~logql
sum by (service) (
  rate(
    {env="$env", service=~"${service:regex}"}
      |= "ERROR"
    [5m]
  )
)
~~~

Nếu bật multi-value, dùng format regex tương thích Grafana và kiểm tra query sau nội suy. Tử số/mẫu số trong một ratio phải dùng cùng biến và format.

### 15.2. Fixed window và dynamic window

**Fixed window [5m]** dễ diễn giải và thích hợp khi cần so sánh hoặc alert ổn định.

**Dynamic window** dựa vào dashboard resolution/interval có thể giúp biểu đồ phù hợp khi zoom. Nhưng khi cửa sổ thay đổi, metric cũng thay đổi ngữ nghĩa. Nếu dùng dynamic interval, ghi rõ và dùng cùng window ở numerator/denominator.

### 15.3. Dashboard time range khác range selector

Dashboard Last 1 hour quyết định khoảng thời gian Grafana yêu cầu; [5m] trong LogQL quyết định cửa sổ nhìn lùi tại mỗi evaluation point. Một query range trong Last 1 hour với [5m] sẽ tạo các điểm mà mỗi điểm tổng hợp 5 phút trước đó.

Đừng nghĩ dashboard Last 1 hour làm [5m] tự đổi thành [1h].

### 15.4. Không dùng variable để tạo quyền

$service=checkout chỉ là lựa chọn UI/query. Quyền đọc logs vẫn do Grafana/data source/Loki tenant và backend authorization thực thi. Ẩn variable hoặc giới hạn options không bảo vệ dữ liệu ngoài phạm vi.

## 16. Từ logs sang traces và metrics: liên kết tín hiệu

Một metric từ log cho biết **tần suất hoặc phân bố sự kiện**, nhưng thường không đủ giải thích nguyên nhân.

~~~mermaid
flowchart LR
    M["Log-derived metric<br/>ERROR logs/s tăng"] --> L["Loki Logs<br/>đọc các event cụ thể"]
    L --> T["Trace ID / Tempo<br/>xem spans và dependency"]
    M --> P["Prometheus metrics<br/>request rate, error ratio, p95"]
    P --> C["So sánh cùng service/env/time"]
    T --> C
~~~

### 16.1. Từ metric panel sang Logs

Khi ERROR logs/s tăng:

1. Mở Explore Loki.
2. Dùng đúng service, env, region và time range từ panel.
3. Tìm message, status code, exception hoặc retry pattern.
4. Xem có nhiều dòng log cho một request hay không.
5. Lấy trace_id hoặc correlation ID nếu được phép.

### 16.2. Từ Logs sang Tempo

Nếu log có trace ID:

- Dùng data link/derived field theo cấu hình Grafana/Loki.
- Mở trace tương ứng trong Tempo.
- Kiểm tra spans chậm/lỗi, downstream dependency và thời lượng.
- Xác nhận quyền truy cập và tenant; biết trace ID không tự cấp quyền đọc trace.

### 16.3. So sánh với Prometheus

Đặt log event rate cạnh:
- http_requests_total rate.
- HTTP 5xx request ratio.
- p95/p99 latency từ histogram.
- scrape/ingestion health.

Nếu ERROR log lines tăng nhưng request error ratio không tăng, có thể ứng dụng log cùng một lỗi nhiều lần, retry, hoặc có lỗi không ảnh hưởng response. Cần kiểm tra event semantics trước khi kết luận.

## 17. Cảnh báo và recording: khi nào metric từ log nên được dùng lâu dài?

### 17.1. Grafana alert rule

Một Loki metric query có thể được dùng trong Grafana alerting khi data source/version/config hỗ trợ alerting cho loại query đó. Ví dụ:

~~~logql
sum(
  rate(
    {env="prod", service="checkout"}
      | json
      | level="error"
    [5m]
  )
)
~~~

Có thể đặt điều kiện log error rate lớn hơn ngưỡng trong một khoảng thời gian. Nhưng cần cân nhắc:
- Một request có thể tạo nhiều ERROR logs.
- Logging pipeline có thể drop hoặc delay.
- Parse errors làm mất event khỏi query.
- Low traffic có thể làm rate dao động.
- Query rộng có thể tốn tài nguyên.

### 17.2. Không nhầm alert event rate với request error rate

Nếu rule là **ERROR log lines/s > 2**, thông điệp cảnh báo nên nói rõ đó là log-line rate. Muốn cảnh báo request failure ratio, ưu tiên metric counter/SLO có định nghĩa request rõ ràng hoặc completion logs đầy đủ đã được xác minh.

### 17.3. Recording rules hoặc materialization

Nếu cần dùng cùng một log-derived signal cho nhiều dashboard/consumer:
- Xem Loki Ruler/recording rules nếu kiến trúc triển khai hỗ trợ.
- Hoặc tạo pipeline chuyển đổi log event thành metric ở hệ thống telemetry phù hợp.
- Xác định retention, evaluation interval, labels và chi phí.
- Không giả định một query trong Grafana đã được lưu thành metric lâu dài.

### 17.4. Quyền và tenant

Alert evaluator/service identity có thể có quyền khác người xem dashboard. Đảm bảo rule chỉ truy vấn tenant/phạm vi được phê duyệt và notification không đưa log message nhạy cảm ra ngoài kênh nhận.

## 18. Thực hành A — Tạo ERROR log rate

**Mục tiêu:** Hiển thị số log ERROR mỗi giây của checkout production.

1. Mở Explore và chọn Loki data source được cấp.
2. Kiểm tra stream labels env và service.
3. Chạy log query {env="prod", service="checkout"} |= "ERROR" để xác nhận có entries.
4. Chuyển sang metric query.
5. Chạy:

~~~logql
sum by (service) (
  rate(
    {env="prod", service="checkout"} |= "ERROR" [5m]
  )
)
~~~

6. Chọn Time series, unit logs/s, legend service.
7. Đổi time range Last 15 minutes và Last 1 hour.
8. Mở Query inspector, kiểm tra window [5m] vẫn giữ nguyên.
9. Ghi lại một thời điểm có spike và đối chiếu logs cụ thể trong Explore.

**Tiêu chí đạt:** Người học giải thích được con số là **log entries/s**, không phải request/s; biết query window là 5 phút.

## 19. Thực hành B — Tính tỷ lệ request 5xx từ completion logs

**Điều kiện lab:** Ứng dụng tạo đúng một log event request_completed cho mỗi request hoàn tất, log không bị sample/drop, có field số status_code.

Tử số:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
~~~

Mẫu số:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

Tỷ lệ:

~~~logql
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
      | status_code >= 500
      | status_code < 600
    [5m]
  )
)
/
sum by (service) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | event="request_completed"
      | __error__=""
    [5m]
  )
)
~~~

1. Chạy riêng tử số và mẫu số.
2. Xác nhận cùng service, env, event type, parse-success filter và [5m].
3. Kiểm tra sample logs xem mỗi completion event đại diện một request.
4. Chọn Unit Percent (0.0–1.0).
5. Thử cửa sổ có traffic và cửa sổ không có traffic.
6. Nếu numerator vắng nhưng denominator dương, chỉ hiển thị 0 khi hợp đồng event xác nhận không có error event nghĩa là zero errors.
7. Nếu denominator bằng 0 hoặc No data, hiển thị trạng thái không xác định/thiếu dữ liệu.

**Tiêu chí đạt:** Không gọi tỷ lệ là request error ratio nếu log không bảo đảm một event/request hoặc có sampling/duplicate chưa được xử lý.

## 20. Thực hành C — p95 duration từ JSON logs

1. Xác nhận log có numeric field duration_ms.
2. Kiểm tra parse bằng:

~~~logql
{env="prod", service="checkout"}
| json
| duration_ms > 0
~~~

3. Chạy:

~~~logql
quantile_over_time(
  0.95,
  {env="prod", service="checkout"}
    | json
    | unwrap duration_ms
    | __error__="" [5m]
)
~~~

4. Chọn Time series, unit milliseconds.
5. So sánh với p95 Prometheus histogram nếu có.
6. Giải thích sai khác có thể đến từ sampling, parser errors, log policy, event duplicates hoặc khác cohort.

**Tiêu chí đạt:** Panel có tên rõ **p95 duration from logs**, không khẳng định đó là SLI latency chính thức nếu chưa chứng minh độ bao phủ.

## 21. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Query Logs chạy nhưng Time series không có số | Đang dùng log query thay vì metric query | Thêm range aggregation |
| count_over_time cao bất thường | Một request phát nhiều log lines | Xác định event semantics, lọc event type |
| rate bị hiểu là request/s | Hàm đang đếm log entries | Đổi tên panel thành logs/s |
| Error ratio từ logs thấp hơn metrics | Success/error logs sampling khác nhau hoặc thiếu completion events | Kiểm tra coverage và dùng metric counter đầy đủ |
| Error ratio cao hơn metrics | Một request có nhiều ERROR logs/retries | Deduplicate hoặc định nghĩa error-event ratio |
| Query JSON không có field | Schema khác hoặc parse failure | Inspect raw log, kiểm tra __error__ |
| Numeric unwrap trả lỗi | Field là string/null hoặc không parse được | Kiểm tra kiểu, filter parse errors |
| p95 từ logs không ổn định | Sample nhỏ hoặc sampling bias | Hiển thị volume, tăng cửa sổ hoặc dùng histogram |
| count_over_time trả No data khi không có ERROR | Không có matching entries/series | Phân biệt No data với 0 |
| absent_over_time cảnh báo ở service ít traffic | Không có event trong cửa sổ là hợp lệ | Kết hợp request volume/heartbeat |
| Logs/s tăng nhưng request/s không tăng | Logging duplication hoặc lỗi log lặp | So sánh event counts và request metrics |
| Query chậm | Selector rộng, parser/regex tốn kém | Chọn labels trước, line-filter sớm, thu hẹp range |
| Cardinality tăng mạnh | Group by trace_id/request_id/user_id | Chỉ group labels bounded; điều tra ID ở Logs/Trace |
| Dung lượng tăng nhưng số dòng ổn định | Stack trace/payload lớn | Dùng bytes_rate/bytes_over_time |
| Panel không có unit rõ | Chọn sai standard unit | Ghi logs/s, entries/5m, bytes/s, ms hoặc ratio |
| Query range tạo đường rolling count | Cửa sổ range chồng lấn | Giải thích window và step |
| Parse failures bị loại nên error rate giảm | __error__="" lọc bản ghi lỗi parser | Theo dõi parse error riêng |
| Tỷ lệ thành 0 khi denominator 0 | Query/default mapping ép zero | Giữ No traffic/undefined |
| Alert quá nhạy | Window nhỏ, log rate thấp, event burst | Điều chỉnh cửa sổ, pending và volume condition |
| Alert không chạy với Loki query | Datasource/alerting config không hỗ trợ | Kiểm tra khả năng alerting của phiên bản/plugin |
| Trace link không mở | Thiếu trace ID, correlation hoặc quyền | Kiểm tra derived fields và Tempo tenant |
| Dashboard tốn tài nguyên | Nhiều queries quét log rộng, refresh nhanh | Tối ưu selector, window, refresh và recording strategy |

## 22. Câu hỏi tự kiểm tra

**Câu 1.** count_over_time({service="checkout"}[5m]) đo số request hay số log entries?

**Câu 2.** rate({service="checkout"} |= "ERROR" [5m]) có đơn vị gì?

**Câu 3.** Vì sao ERROR log lines / all log lines không tự động là request error ratio?

**Câu 4.** Khi nào có thể gọi tỷ lệ từ completion logs là request error ratio?

**Câu 5.** bytes_rate giúp trả lời câu hỏi gì và không trả lời câu hỏi gì?

**Câu 6.** unwrap duration_ms khác count_over_time như thế nào?

**Câu 7.** Vì sao không nên tạo stream label trace_id hoặc request_id?

**Câu 8.** __error__="" sau JSON parser có tác dụng gì? Vì sao nên theo dõi parse failures riêng?

**Câu 9.** Query trả No data khi không có error logs có chắc nghĩa là error count bằng 0 không?

**Câu 10.** absent_over_time trên stream ERROR có đủ để chứng minh Loki ingestion khỏe không?

**Câu 11.** Một request retry ba lần và tạo ba ERROR logs. Metric rate(ERROR logs) đang đo gì?

**Câu 12.** Vì sao p95 duration từ logs có thể khác p95 từ Prometheus histogram?

**Câu 13.** Dashboard time range Last 1 hour và LogQL range [5m] có ý nghĩa gì khác nhau?

**Câu 14.** Metric query trong panel có tự động ghi một metric mới vào Prometheus không?

### Gợi ý đáp án

1. **Log entries** phù hợp selector trong cửa sổ 5 phút.
2. **Log entries/second**, không tự động là requests/s.
3. Một request có thể tạo nhiều log lines hoặc không có log; sampling và logging policy làm hai tập khác nhau.
4. Khi có hợp đồng một completion event cho mỗi request đủ điều kiện, không duplicate/drop/sample lệch và cùng cohort.
5. Dung lượng log mỗi giây; không đo số request hoặc mức nghiêm trọng.
6. unwrap trích trường số để tính thống kê trên giá trị; count_over_time đếm log entries.
7. Vì cardinality rất cao, tạo quá nhiều streams/index entries.
8. Loại entries parse lỗi; cần metric riêng để schema drift không bị che.
9. **Không.** Có thể là No data, selector sai hoặc ingestion thiếu.
10. **Không.** Có thể service ít traffic; cần heartbeat/request volume và telemetry health.
11. **Error log lines/s**, có thể ba event cho một request.
12. Vì tập log có thể bị sampling/drop/duplicate hoặc khác cohort với metric observations.
13. Dashboard time range chọn khoảng dữ liệu; [5m] là cửa sổ nhìn lùi tại mỗi điểm đánh giá.
14. **Không.** Nó trả numeric result từ Loki; cần recording/materialization riêng nếu muốn lưu bền vững.

## 23. Checklist trước khi lưu dashboard

- [ ] Tôi biết query đang trả **log entries** hay **numeric metric series**.
- [ ] Tôi định nghĩa rõ một log event đại diện cho request, attempt hay hoạt động nào.
- [ ] Tôi chọn đúng range aggregation: count, rate, bytes hoặc unwrap.
- [ ] Tôi đặt tên panel và unit đúng: logs/s, entries/5m, bytes/s, ms hoặc ratio.
- [ ] Tôi chọn stream labels ổn định và giới hạn phạm vi ngay từ selector.
- [ ] Tôi tránh high-cardinality labels như request_id, trace_id, user_id.
- [ ] Tôi lọc chuỗi sớm trước parser khi phù hợp.
- [ ] Tôi kiểm tra JSON/logfmt/regexp schema và parse errors.
- [ ] Tôi xác nhận unwrap field là numeric, đơn vị rõ và filter __error__ đúng.
- [ ] Với ratio, tử số/mẫu số cùng event type, cohort, parser, window và sampling policy.
- [ ] Tôi không gọi log-line ratio là request error ratio nếu không có một event/request được bảo đảm.
- [ ] Tôi phân biệt zero, No data, ingestion lag và query error.
- [ ] Tôi không dùng absent_over_time một mình để chứng minh ingestion health.
- [ ] Tôi kiểm tra rolling window và query step.
- [ ] Tôi kiểm tra Multi-value/variables sau nội suy.
- [ ] Tôi đặt dashboard cạnh Prometheus metrics và telemetry health.
- [ ] Tôi kiểm tra links sang Explore/Tempo và quyền truy cập.
- [ ] Tôi không đặt secrets hoặc thông tin nhạy cảm vào labels/URLs.
- [ ] Tôi kiểm tra query cost, refresh interval và cardinality.
- [ ] Tôi lưu dashboard, mở lại và kiểm tra panel, legend, units, links.

## 24. Ghi nhớ

LogQL metric queries giúp biến log events thành **tần suất, số lượng, dung lượng và thống kê của trường số**. count_over_time đếm entries trong cửa sổ; rate tính entries/giây; bytes_over_time và bytes_rate đo dung lượng; unwrap kết hợp với avg_over_time, quantile_over_time hoặc các hàm khác để thống kê trường numeric. Đây là cách bổ sung cho log exploration, giúp dashboard cho thấy xu hướng và mức độ tập trung của sự kiện.

Nhưng ý nghĩa của metric bắt đầu từ **hợp đồng log**: một dòng là gì, có đủ mọi request không, có duplicate/retry/sampling không, parser có thành công không và tử số/mẫu số có cùng cohort không. **Log lines/s không phải requests/s; ERROR log ratio không phải request failure ratio nếu không có một event đại diện cho mỗi request; No data không phải zero.** Kết hợp log-derived metrics với Prometheus request metrics, telemetry health và Tempo traces để điều tra; dùng alerting/recording phù hợp khi cần tín hiệu bền vững.
