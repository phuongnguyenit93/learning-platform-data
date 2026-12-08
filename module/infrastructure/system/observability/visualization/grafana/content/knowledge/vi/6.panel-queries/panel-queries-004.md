# Lựa chọn đầu ra dạng bảng hoặc chuỗi thời gian

## 1. Mục tiêu: chọn dữ liệu theo câu hỏi mà panel phải trả lời

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard để truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations và liên kết giữa các tín hiệu để điều tra sự cố. Tại chương **Truy vấn panel**, lựa chọn **đầu ra dạng bảng (Table)** hay **chuỗi thời gian (Time series)** quyết định người xem nhận được một *danh sách số liệu để so sánh* hay *diễn biến của số liệu theo thời gian*.

Hãy bắt đầu bằng hai câu hỏi khác nhau về một dịch vụ thanh toán:

- **“Trong một giờ vừa qua, route nào có nhiều lỗi 5xx nhất?”** → Một **bảng tổng hợp** theo route, có cột lỗi, tổng request, tỷ lệ lỗi, sắp xếp giảm dần, thường là câu trả lời tốt.
- **“Tỷ lệ lỗi thanh toán bắt đầu tăng từ lúc nào, tăng cùng lưu lượng hay không?”** → **Chuỗi thời gian** về số lỗi, tỷ lệ lỗi và lưu lượng, giữ các điểm theo thời gian, phù hợp hơn.

Cả hai đều có thể dùng cùng nguồn dữ liệu. Việc chọn đầu ra phải dựa vào **mục đích phân tích**, không phải thói quen chọn biểu đồ đẹp. Sau bài, người học có thể:

1. Phân biệt **định dạng kết quả query**, **kiểu query instant/range**, **Grafana data frame** và **visualization**.
2. Chọn Table hoặc Time series cho các câu hỏi về xếp hạng, trạng thái hiện tại, xu hướng, sự cố và dữ liệu thưa.
3. Viết ví dụ SQL ở chế độ **Format: Table/Time series**, hiểu đầu ra Prometheus **Instant/Range** và LogQL **logs/metric queries**.
4. Dùng **Explore** và **Inspect** để kiểm tra field, timestamp, labels, đơn vị và ảnh hưởng của transformations.
5. Phát hiện những lỗi làm bảng hoặc đồ thị có vẻ hợp lý nhưng diễn giải sai: thiếu thời gian, gộp sai series, thiếu mẫu, nhầm count với rate.

> Tên nút và nhóm cài đặt thay đổi theo phiên bản Grafana và datasource plugin. Ví dụ trong bài minh họa cơ chế thông dụng; chỉ dùng nguyên query khi metric, schema, label, quyền và khoảng thời gian trong môi trường thực sự phù hợp.

## 2. Bốn tầng dễ bị nhầm: dữ liệu nguồn, query, data frame và visualization

Một panel hiển thị kết quả của nhiều tầng xử lý. Chúng có liên quan nhưng không đồng nghĩa:

| Tầng | Vai trò | Ví dụ |
| --- | --- | --- |
| **Dữ liệu nguồn** | Lưu metrics, events, logs hoặc traces theo mô hình riêng của backend | Counter `http_requests_total` ở Prometheus; bảng SQL `http_request_events` |
| **Truy vấn và chế độ kết quả** | Chọn dữ liệu, phạm vi, phép tính; một số datasource có tùy chọn Format/Query type | SQL `Format: Table` hoặc `Time series`; Prometheus `Instant` hoặc `Range` |
| **Grafana data frame** | Định nghĩa các fields có kiểu (time, number, string), labels và metadata để Grafana xử lý | Frame có `time`, `service`, `error_pct` hoặc hai series số theo labels |
| **Visualization của panel** | Chọn cách người dùng nhìn dữ liệu đã trả về | **Table**, **Time series**, **Stat**, **Bar chart**, **Logs**, **Trace view**... |

```mermaid
flowchart LR
    S["Datasource: SQL / Prometheus / Loki / Tempo"] --> Q["Query + format/query type"]
    Q --> D["Grafana data frames"]
    D --> X["Transformations (nếu cần)"]
    X --> V["Table / Time series / Stat / Logs ..."]
    V --> O["Người vận hành đọc và hành động"]
```

**Điểm then chốt:** chọn visualization **Table** không tự biến một metric thành “bảng đã tổng hợp theo route”. Tương tự, chọn **Time series** không tạo được xu hướng nếu query chỉ trả một giá trị tổng cho cả giờ **mà không có trục thời gian**. Cần cấu hình query và dữ liệu đầu ra đúng trước khi điều chỉnh cách trình bày.

Cũng không nên nhầm *bảng SQL trong database* với *định dạng Table của Grafana*: một bảng database lưu theo từng sự kiện có thể được truy vấn thành chuỗi thời gian; một metric Prometheus có thể được đưa vào bảng xếp hạng sau khi dùng instant query và xử lý labels.

## 3. Khi nào ưu tiên Table và khi nào ưu tiên Time series?

| Câu hỏi vận hành | Lựa chọn khởi đầu | Vì sao |
| --- | --- | --- |
| “Top 10 route lỗi nhiều nhất trong 1 giờ?” | **Table** | Cần so sánh và xếp hạng các route bằng số tổng hợp |
| “Tỷ lệ lỗi tăng từ phút nào?” | **Time series** | Cần thời điểm bắt đầu, độ dài và mức biến động |
| “Các service hiện đang có bao nhiêu target healthy?” | **Table** hoặc **Stat** | Cần snapshot theo service; có thể đối chiếu labels và trạng thái |
| “p95 tăng sau deploy rồi giảm hay chưa?” | **Time series** | Cần xu hướng và mốc deploy trên cùng trục thời gian |
| “10 trace chậm nhất được tìm thấy trong khoảng điều tra?” | **Table/list** hoặc giao diện tìm trace | Cần danh sách trace ID, duration, service để drill-down |
| “Những log nào chứa lỗi timeout lúc 14:10?” | **Logs** hoặc **Table** | Cần bản ghi sự kiện và nội dung cụ thể |
| “Số log lỗi mỗi giây biến động thế nào?” | **Time series** sau LogQL metric query | Cần tổng hợp log events thành chuỗi numeric theo thời gian |
| “Giá trị sử dụng pool hiện tại là bao nhiêu?” | **Stat/Gauge**; Table nếu nhiều pool | Cần một số đã chọn hoặc nhiều hàng có labels |

Một dashboard thực tế có thể **đặt Table cạnh Time series**: đường lỗi (%) giúp khoanh khoảng thời gian bất thường; bảng route theo khoảng đã chọn giúp tìm nhóm chịu ảnh hưởng mạnh nhất. Hai panel phải thống nhất về **định nghĩa lỗi, điều kiện lọc, cửa sổ và đơn vị**.

## 4. Đầu ra Table: một hàng có ý nghĩa gì?

Kết quả Table hữu ích khi mỗi hàng tương ứng **một đối tượng, nhóm hoặc sự kiện** và các cột làm rõ cách so sánh.

Ví dụ bảng tổng hợp từ sự kiện HTTP trong một giờ:

| route | requests | errors_5xx | error_pct |
| --- | ---: | ---: | ---: |
| /checkout | 4.000 | 160 | 4,0 |
| /cart | 8.000 | 40 | 0,5 |
| /catalog | 12.000 | 12 | 0,1 |

Tại đây, **mỗi hàng là một route trong thời gian được chọn**; `requests` là tổng lần gọi, `errors_5xx` là số request đáp ứng điều kiện lỗi, `error_pct` là tỷ lệ. Bảng **không cho biết** lỗi tăng ở phút thứ mấy. Đừng nối ba hàng này lên một trục thời gian: cột `route` là dimension, không phải timestamp.

Để bảng hỗ trợ quyết định, cần thiết kế:

- **Khóa hàng:** service, route đã chuẩn hóa, region hoặc pod. Nếu kết quả có nhiều hàng cho cùng khóa do nhầm grouping, bảng có thể gây hiểu lầm.
- **Đơn vị:** count là số lần; `error_pct` là phần trăm; durations là ms/s. Không ghi mỗi cột là “value”.
- **Sắp xếp:** ví dụ `ORDER BY errors_5xx DESC` khi câu hỏi về **số lỗi ảnh hưởng**, nhưng khi ưu tiên tỷ lệ lỗi phải cân nhắc cả số request mẫu.
- **Giới hạn/đủ mẫu:** bảng top N phải rõ đang xếp theo gì và đã lọc nhóm ít mẫu chưa. Route có 1 lỗi trên 1 request có tỷ lệ 100%, nhưng không tương đương route có 5.000 lỗi trên 10.000 requests.
- **Liên kết điều tra:** route hoặc service có thể mở dashboard chi tiết, logs Loki hoặc traces Tempo nếu được cấu hình data links.

### 4.1. Table cũng có thể chứa timestamp

Table không bắt buộc thiếu cột `time`. Một bảng raw events có thể gồm `time`, `status`, `message`, `trace_id` để điều tra từng request/log. Sự khác biệt là **mỗi hàng ở đây là một sự kiện**, không phải một điểm của đường xu hướng được tổng hợp. Chỉ nhìn thấy cột timestamp không có nghĩa nên chọn Time series: cần một **numeric field có ý nghĩa qua thời gian** và trục thời gian phù hợp.

## 5. Đầu ra Time series: bảo toàn diễn biến

Time series cần giá trị numeric gắn với **thời điểm đo**. Ví dụ độ trễ trung bình của hai service theo từng phút:

| time | service | avg_duration_ms |
| --- | --- | ---: |
| 14:00 | checkout | 180 |
| 14:00 | catalog | 80 |
| 14:01 | checkout | 230 |
| 14:01 | catalog | 82 |
| 14:02 | checkout | 620 |
| 14:02 | catalog | 85 |

Mỗi tổ hợp `(time, service)` tạo một điểm trên series. Từ các điểm đó Grafana có thể vẽ **hai đường** khi datasource/transformations chuẩn hóa dữ liệu thành time series. Phải phân biệt:

- **Trục X:** timestamp thật và timezone; khác với thứ tự hàng `1, 2, 3`.
- **Trục Y:** một metric có đơn vị rõ ràng như `ms`, `req/s` hoặc `%`.
- **Series key:** nhãn `service`, `route`, `region`... quyết định có bao nhiêu đường.
- **Độ phân giải/cửa sổ:** “mỗi phút”, “rate trong 5 phút” hoặc interval do query quyết định; không phải do độ mịn của nét vẽ.
- **Thiếu dữ liệu:** không có mẫu lúc 14:01 không có nghĩa giá trị là 0; cách nối null trong visualization có thể che khoảng trống.

Time series có thể được truyền vào Grafana bằng **một frame wide** (`time` và nhiều cột numeric), **long frame** (`time`, dimension và value) hoặc **nhiều frames/series độc lập**, tùy datasource và phiên bản. Cần xem metadata đầu ra nếu một series không xuất hiện; không nên chỉ đổi visualization để “sửa” sai nhãn hoặc sai timestamp.

## 6. SQL: chọn Format = Table cho báo cáo tổng hợp

Xét bảng PostgreSQL **minh họa** `http_request_events`:

| Cột | Kiểu gợi ý | Ý nghĩa |
| --- | --- | --- |
| `event_time` | `timestamptz` | Thời điểm hoàn tất request |
| `service` | `text` | Service xử lý |
| `route` | `text` | Mẫu route chuẩn hóa như `/orders/{id}` |
| `status_code` | `integer` | Mã HTTP kết quả |
| `duration_ms` | `double precision` | Thời gian request tính bằng ms |

Để hỏi “route nào có nhiều lỗi 5xx nhất trong time range đang chọn?”, cấu hình datasource SQL trong panel và chọn **Format: Table** nếu editor cung cấp. Dùng query PostgreSQL:

```sql
SELECT
  route,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_pct
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
GROUP BY route
ORDER BY errors_5xx DESC
LIMIT 10;
```

**Ý nghĩa kết quả:** một hàng mỗi route trong phạm vi giờ được chọn; `requests` và `errors_5xx` là tổng số lần, `error_pct` là tỷ lệ %. Macro `$__timeFilter(event_time)` để Grafana chèn điều kiện theo time picker; chi tiết macro tùy datasource SQL. Phép `NULLIF` tránh chia cho 0 trong trường hợp tổng bằng 0, dù với nhóm có ít nhất một hàng thì mẫu số `COUNT(*)` dương.

**Trên Table panel**, cấu hình cột, đơn vị `%` cho `error_pct` (giá trị đã theo thang **0–100**), làm rõ đơn vị cho durations nếu thêm cột, và dùng sorting. Đây là **mẫu thực hành**, không phải SQL áp dụng trực tiếp lên Prometheus/Loki.

Một lỗi thường gặp là xuất toàn bộ raw events rồi dùng transformation **Reduce** để lấy số cuối cùng: phép reduce không tự hiểu bạn muốn `GROUP BY route` và tính mẫu số tỷ lệ lỗi thế nào. Nên tổng hợp đúng ở SQL khi mục tiêu là một bảng thống kê.

## 7. SQL: chọn Format = Time series để xem lỗi biến động

Nếu câu hỏi chuyển thành “tỷ lệ 5xx của checkout thay đổi theo từng 5 phút ra sao?”, truy vấn phải **trả các mốc thời gian**:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  route,
  COUNT(*)::double precision AS requests_in_bucket,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  )::double precision AS errors_in_bucket
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND route IN ('/checkout', '/cart')
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
```

Đây là ví dụ PostgreSQL dùng macro time-group của datasource SQL Grafana. Trong editor tương ứng, chọn **Format: Time series**. Kết quả có **mỗi mốc 5 phút × route**, với hai numeric fields: `requests_in_bucket` và `errors_in_bucket`. **Các giá trị này là số lần trong một bucket 5 phút, không phải requests/second**; nếu muốn biểu diễn tốc độ mỗi giây có thể chia số đếm cho 300 khi bucket 5 phút đủ và đều, đồng thời cần hiểu xử lý bucket biên/thiếu mẫu.

Nếu panel chỉ cần tỷ lệ lỗi (%) theo route thì truy vấn đơn giản hơn và tránh vẽ hai đơn vị lẫn nhau:

```sql
SELECT
  $__timeGroupAlias(event_time, '5m'),
  route,
  100.0 * COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) / NULLIF(COUNT(*), 0) AS error_pct
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND service = 'checkout'
  AND route IN ('/checkout', '/cart')
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
```

Đơn vị panel là **percent (0–100)**. Nếu route không nhận request trong một bucket thì query có thể **không trả hàng** cho bucket đó; không nên tự điền lỗi = 0% rồi kết luận dịch vụ khỏe. Độ phân giải và các phép fill nếu cần phải được chọn có ý thức.

Trong các SQL datasource, time series thường cần **ít nhất một cột time có kiểu hợp lệ và một numeric field**, sắp theo thời gian tăng dần. Không phải plugin SQL nào cũng hỗ trợ macro/cấu hình giống PostgreSQL; hãy xem cú pháp của datasource đang dùng và kiểm tra **Query Inspector**.

### 7.1. Vì sao không dùng `SELECT route, COUNT(*) ...` rồi chọn Time series?

Kết quả không có cột time, nên không chứa các điểm theo thời gian để dựng xu hướng. Grafana có thể không tạo được Time series hợp lệ, hoặc visualization chỉ cho thấy một số thống kê đã được reduce. Không thể suy ra **thời điểm lỗi bắt đầu** từ tổng số lỗi của cả giờ.

### 7.2. Query time-series có thể hiển thị bằng Table không?

Có. Ví dụ bạn muốn rà soát giá trị mỗi bucket, đặt **Table visualization** hoặc dùng **Inspect → Data** để đọc các trường `time, route, error_pct`. Query vẫn có trục thời gian; visualization chỉ đổi cách trình bày. Tùy cấu trúc frame, bạn có thể cần transformation để xem mỗi route là một field hoặc để hiện labels thành cột.

## 8. Prometheus: Instant và Range khác gì Table/Time series?

Với Prometheus, editor Grafana thường cho chọn **Query type: Range, Instant hoặc Both** (tùy phiên bản). Đây là lựa chọn **kiểu đánh giá PromQL**, khác với Format Table/Time series trong SQL.

| Query type | Backend trả về gì? | Trường hợp nên dùng |
| --- | --- | --- |
| **Range** | Giá trị tại nhiều thời điểm đánh giá trong khoảng được chọn | Quan sát xu hướng bằng Time series, so sánh diễn biến trước/sau sự cố |
| **Instant** | Kết quả của biểu thức tại **một thời điểm đánh giá** (thường ở cuối khoảng chọn) | Snapshot theo service/route cho Stat, Gauge hoặc bảng xếp hạng |
| **Both** (khi có) | Có thể phát sinh cả hai dạng kết quả phục vụ mục tiêu hiển thị | Chỉ dùng khi hiểu rõ panel nhận và trình bày các frames tương ứng |

Ví dụ **Range** cho request rate theo service, giả định có counter `http_requests_total` và label `environment`, `service`:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Đặt query type là **Range**, chọn visualization **Time series**, đơn vị `req/s`. `$__rate_interval` là biến do Grafana dùng để chọn khoảng `rate()` phù hợp với thông tin datasource và độ phân giải query. **Không** lấy raw counter `http_requests_total` để gọi đó là throughput.

Nếu cần bảng “top 5 service đang có request rate cao nhất”, thử **Instant** với một cửa sổ cố định để tính tốc độ:

```promql
topk(
  5,
  sum by (service) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
```

Trong Table panel, kết quả có thể hiển thị thành các series/rows với labels và một value; tùy Grafana version và frame, có thể dùng **Labels to fields** hoặc **Organize fields** để cột `service` dễ đọc. Query này là **snapshot của tốc độ tính trên 5 phút gần thời điểm đánh giá**, không phải “5 service có tổng request cao nhất trong cả giờ”.

**Cạm bẫy:** chạy `topk(5, ...)` dưới dạng **Range** áp dụng top 5 tại *mỗi bước thời gian*, nên thành viên nhóm top có thể thay đổi theo từng điểm; kết quả không nhất thiết là đúng năm đường cố định. Với mục tiêu bảng tổng kết cả giờ, cần xác định lại phép tổng hợp và khoảng đo ở backend.

### 8.1. “Một điểm hiện tại” không có nghĩa metric không liên quan thời gian

Instant query vẫn có thời điểm đánh giá, và `rate(...[5m])` vẫn dùng **các mẫu lịch sử trong 5 phút** để tính ra một giá trị. “Instant” nghĩa **một thời điểm trả kết quả**, không phải phép đo nhất thiết tức thời hoặc không dùng dữ liệu lịch sử.

## 9. Loki: log entries là danh sách, log metrics là chuỗi thời gian

Loki có thể trả **dòng log cụ thể** hoặc **chuỗi numeric tổng hợp từ logs**, tùy LogQL.

Muốn xem các bản ghi lỗi của checkout trong khoảng chọn:

```logql
{service_name="checkout"} |= "timeout"
```

Đây là **log query** trả log streams có timestamps và nội dung. Thông thường nên xem bằng **Logs visualization**, Explore hoặc Table có các cột thời gian, nhãn và message. Ép từng dòng log thành một điểm numeric để vẽ Time series sẽ làm sai loại dữ liệu; không phải dòng nào cũng có một giá trị numeric có ý nghĩa.

Muốn xem **mức độ xuất hiện của log timeout theo thời gian**, dùng LogQL **metric query**:

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

Biểu thức trả về **số dòng log chứa “timeout” trung bình mỗi giây trong cửa sổ 5 phút**, có thể vẽ Time series. Nó **không tự tương đương số request thất bại/giây**: một request có thể ghi nhiều log, retry tạo nhiều dòng hoặc có lỗi mà không có log. Nếu muốn bảng “số timeout logs trong một giờ”, dùng phép đếm theo thời gian toàn khoảng hoặc dạng instant với window phù hợp, kiểm tra ý nghĩa và áp lực query; không chỉ đổi visualization.

Những label như `service_name` là ví dụ. Trên hệ thống thực tế có thể dùng `service`, `app`, `namespace`; phải chọn theo nhãn đang được Loki index và quyền query.

## 10. Tempo: kết quả trace không phải time series theo mặc định

Tempo lưu **traces/spans**, phục vụ câu hỏi như “trace nào bị chậm”, “bước nào chiếm nhiều thời gian” và “dependency nào phát sinh lỗi”. Một truy vấn TraceQL tìm trace, nếu backend hỗ trợ tìm kiếm, có thể trả **danh sách trace** với trace ID, thời gian, duration và các thuộc tính; đầu ra hợp lý là kết quả tìm kiếm/table hoặc trace viewer để xem cây span.

Ví dụ TraceQL minh họa:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Không thể chọn **Time series** rồi mặc nhiên biến một trace thành đường duration có ý nghĩa tổng hợp. Muốn vẽ xu hướng latency hay số request từ traces, cần **metrics được tạo từ spans** hoặc khả năng **TraceQL metrics** khi Tempo và phiên bản/tính năng được cấu hình hỗ trợ. Việc query trả trace data không tự phát sinh histogram/request rate.

Một cách bố trí hữu ích khi phân tích sự cố là: **Time series** từ Prometheus để phát hiện giai đoạn p95 tăng; **Table/Logs** để thấy nhóm lỗi hoặc log cụ thể; **trace detail** từ Tempo để tìm span chậm. Data links phải truyền đúng time range, trace ID hoặc labels phù hợp khi hệ thống được cấu hình.

## 11. Transformations: chuyển hình dạng sau khi query, không sửa ngữ nghĩa

Grafana transformations có thể giúp dữ liệu phù hợp visualization, nhất là khi một query trả nhiều frames hoặc các labels cần hiển thị thành cột. Nhưng transformations chạy **sau query**; chúng không bù được một query đã tính sai mẫu số hoặc phép tổng hợp.

| Transformation hoặc chức năng | Dùng khi nào | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Labels to fields** | Muốn xem labels series thành cột hoặc tổ chức bảng dễ đọc | Join/merge có thể thêm hàng và ô `null` nếu series không đồng bộ |
| **Prepare time series** (nếu có) | Chuyển giữa wide, long và multi-frame phù hợp đầu ra | Không tự giải quyết timestamp/series trùng có ý nghĩa nghiệp vụ |
| **Reduce** | Lấy last, min, max, mean của chuỗi để làm snapshot/Stat/Table | Mất thông tin xu hướng; last không có nghĩa tổng trong toàn khoảng |
| **Organize fields** | Đổi tên, ẩn, sắp xếp cột hoặc field | Không đổi giá trị phép đo, đơn vị thực hoặc logic query |
| **Join by field** | Ghép các kết quả theo khóa, thường là time hoặc ID | Có thể nhân hàng, mất mẫu hoặc tạo null nếu khóa không khớp |
| **Sort by** | Xếp thứ tự các hàng trong bảng | Không tự chọn top N có ngữ nghĩa trên backend |
| **Filter data by values / Filter fields** | Giới hạn bản trình bày khi có nhiều kết quả | Có thể che dữ liệu mà người vận hành vẫn tưởng đã tổng hợp đủ |

Khi cần tính **error rate**, hãy chia đúng tử/mẫu số ở SQL/PromQL, với dữ liệu cùng phạm vi; khi cần **p95 toàn cụm**, hãy tính từ histogram/đúng dữ liệu phân phối, không lấy trung bình p95 của các instance. Sau đó mới dùng transformations để trình bày.

**Cách kiểm tra:** trong panel editor, so sánh dữ liệu **trước và sau** transformation bằng Preview/Inspect hoặc tạm vô hiệu hóa transformation. Nếu bảng đột ngột nhân hàng hoặc Time series xuất hiện thêm hàng trăm đường, kiểm tra khóa join và labels.

## 12. Time range, bucket, đơn vị và no data

### 12.1. Cùng nguồn không đồng nghĩa cùng cửa sổ thống kê

Giả sử dashboard chọn **Last 1 hour**:

- Table SQL `COUNT(*)` với `$__timeFilter(event_time)` có thể trả **tổng lỗi trong một giờ**.
- Time series SQL group theo `5m` có thể trả **số lỗi cho từng bucket 5 phút**, nên các giá trị không cùng đơn vị thời gian với tổng một giờ.
- Prometheus **Instant** với `rate(...[5m])` trả **tốc độ trung bình trong 5 phút gần thời điểm đánh giá**, dù time picker đang là Last 1 hour.
- Prometheus **Range** với `rate(...[$__rate_interval])` tạo nhiều giá trị theo từng step; thời gian quan sát có thể khác nếu dashboard override time range của panel.

Phải ghi rõ điều này ở **tên panel, mô tả và đơn vị**. Đừng so một ô “2.000 errors trong 1 giờ” với đỉnh “30 errors/giây” mà không hiểu cửa sổ và phép đo.

### 12.2. Số lần theo bucket không tự là tốc độ

Nếu một bucket 5 phút có 300 requests thì trung bình là **1 request/giây trong bucket đó**, khi bucket thật sự có độ dài 300 giây và cách ghi nhận phù hợp. Đặt unit `req/s` cho số đếm 300 mà không chia/định nghĩa đúng sẽ phóng đại thông lượng lên 300 lần.

### 12.3. Thiếu điểm khác 0

**`0` là số đo; `null`/No data là thiếu kết quả tương ứng.** Query SQL `GROUP BY time bucket` thường không tạo hàng cho khoảng không có event; Prometheus có thể thiếu series khi target biến mất hoặc scrape lỗi. Nếu vẽ line nối qua gap hoặc dùng fill zero, cần biết đó là phép nội suy/quy tắc điền dữ liệu, không phải mẫu đo mới. Bảng snapshot chỉ có một giá trị 0 cũng có thể che việc **mẫu số bằng 0** trong tỷ lệ lỗi; nên đặt traffic cạnh error rate.

### 12.4. Timestamp và timezone

SQL time-series cần cột time có kiểu dữ liệu đúng và thường **sắp xếp tăng dần**. Cần kiểm tra timezone của dữ liệu lưu, session SQL, macro và time picker. Nếu timestamps ở giây/millisecond epoch nhưng plugin đọc sai đơn vị, dữ liệu có thể hiển thị ở ngày hoàn toàn khác. Query Inspector và Table view là nơi kiểm tra field time thực trước khi chỉnh trục đồ thị.

## 13. Thực hành: cùng sự cố, hai đầu ra bổ trợ nhau

Giả sử nhóm SRE phát hiện tỷ lệ lỗi checkout cao lúc 14:20. Mục tiêu là xây một dashboard thực hành có hai panel, rồi dùng Explore để xác minh chúng.

### Bước 1. Xác định câu hỏi cho từng panel

**Panel A — “Checkout 5xx rate by route (%)”**: Time series, mỗi route một đường, hiển thị tỷ lệ lỗi theo bucket 5 phút. **Panel B — “Top routes by 5xx errors (selected range)”**: Table, các route và số lỗi tổng trong khoảng time picker. Đặt cùng biến `service`/`environment` chỉ khi query thật sự dùng các biến đó.

### Bước 2. Xác minh query trong Explore

Chọn datasource SQL đã có bảng `http_request_events` hoặc thay ví dụ bằng schema thực. Dùng query time series ở phần 7 cho panel A và query tổng hợp ở phần 6 cho panel B. Kiểm tra các field:

| Kiểm tra | Panel A: Time series | Panel B: Table |
| --- | --- | --- |
| Time field | Có, các bucket thời gian | Không bắt buộc; là tổng theo toàn khoảng |
| Series/khóa hàng | `route` định danh series | `route` định danh hàng |
| Numeric fields | `error_pct` theo từng bucket | `requests`, `errors_5xx`, `error_pct` theo khoảng |
| Unit | % (0–100) | count, count, % (0–100) |
| Kỳ vọng khi không có traffic | Có thể thiếu bucket/series | Không có hàng route nếu không có request |
| Ý nghĩa đọc | “Lỗi tăng **khi nào**?” | “Route nào chịu **nhiều lỗi nhất**?” |

Nếu không có SQL datasource, tạo bài tương đương với Prometheus: Range `sum by (service) (rate(...))` ở Time series và Instant `topk(5, ...)` ở Table. Nhớ thay đổi tên panel theo **request rate**, vì đây không phải tỷ lệ 5xx của ví dụ SQL.

### Bước 3. Chọn visualization và kiểm tra dữ liệu

Trong panel editor, chọn **Time series** cho A, **Table** cho B. Đọc preview, thử một time range ngắn rồi dài hơn. Nếu query SQL ở chế độ Table không tạo time field, đừng đổi visualization sang Time series rồi mong nó tự sinh bucket.

### Bước 4. Thử điều tra sâu

Trong Time series, chọn khoảng có đỉnh lỗi. Mở Explore với query tương ứng để kiểm tra timestamp và labels. Từ route bị ảnh hưởng trong Table, mở logs Loki hoặc traces Tempo qua **data links** nếu môi trường đã cấu hình; giữ khoảng thời gian và bộ lọc phù hợp. Bảng giúp chọn *đối tượng* điều tra, Time series giúp chọn *thời điểm* điều tra.

### Bước 5. Kiểm chứng và lưu

Dùng **Inspect → Data/Query** (tên tab tùy phiên bản), kiểm tra query thực đã gửi, field time, labels, số mẫu, giá trị và thông báo lỗi. Sau khi áp dụng thay đổi ở panel editor, **Save dashboard** nếu có quyền và xác nhận mở lại panel vẫn đúng. Nếu dashboard được provision từ code, phải theo quy trình cập nhật nguồn quản lý hoặc sử dụng bản sao thực hành.

**Điều cần giải thích cuối bài:** hai panel có thể cùng hiển thị dữ liệu checkout nhưng cho **hai câu trả lời khác nhau**. Panel A không có nghĩa xếp hạng số lỗi cả giờ, và Panel B không thể chỉ ra thời điểm lỗi bắt đầu.

## 14. Các lỗi thường gặp khi chọn đầu ra

| Biểu hiện | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Chọn Time series nhưng không có đường | Query chỉ trả danh sách nhóm và tổng, không có time/numeric field hợp lệ | Thêm time grouping và sắp xếp theo time ở query |
| Table hiển thị nhiều dòng mỗi service dù chỉ muốn một | Dùng Range query hoặc time-bucket thay vì snapshot/tổng hợp | Chọn Instant hoặc tổng hợp theo service cho khoảng mong muốn |
| Biểu đồ yêu cầu/giây cao bất thường | Đếm theo bucket nhưng gắn unit `req/s` | Chuyển count thành rate đúng cách hoặc ghi unit “requests/5m” |
| Bảng top 5 và Time series có tên service khác nhau | `topk` được tính tại từng thời điểm hoặc hai query dùng cửa sổ khác nhau | Thống nhất định nghĩa xếp hạng và phạm vi, giải thích thời điểm đánh giá |
| Table `error_pct=100` ở route chỉ có một request | Mẫu ít nên tỷ lệ không ổn định | Thêm cột tổng request, xem threshold đủ mẫu |
| Time series hiện các đường bằng 0 trong lúc không có dữ liệu | Fill missing bằng zero hoặc nối khoảng trống | Đọc query nguồn/Inspect; giữ no-data khi phù hợp |
| Bảng logs hiển thị nhiều dòng nhưng đồ thị “errors/s” thấp | Mỗi log không tương đương một request lỗi, window khác nhau | Ghi rõ log lines/s và đối chiếu metrics thật |
| Không thấy label `service` thành cột Table | Field labels được chứa dưới metadata khác với column SQL | Xem DataFrame và dùng transformation phù hợp |
| Sau transformation có thêm hàng hoặc giá trị null | Join dữ liệu không cùng timestamp/khóa, hoặc duplicate key | Kiểm tra dữ liệu trước join, chọn khóa và xử lý căn chỉnh |
| Panel trả lỗi dù đổi Table/Time series | DNS, authentication, datasource/API hoặc cú pháp query có lỗi | Dùng Explore, Query Inspector và kiểm tra datasource, không chỉ đổi visualization |

## 15. Checklist quyết định và câu hỏi tự kiểm tra

Trước khi hoàn thành một panel, hãy tự kiểm tra:

- [ ] Tôi có thể nói rõ **câu hỏi** của panel: xếp hạng, trạng thái, danh sách sự kiện hay biến động theo thời gian?
- [ ] Query đã trả đúng **đơn vị công việc, nhóm, mẫu số, khoảng thời gian và phép tổng hợp**?
- [ ] Nếu chọn Time series, kết quả có **time field**, numeric values, labels đúng và độ phân giải hợp lý?
- [ ] Nếu chọn Table, mỗi hàng đại diện đúng cho **đối tượng hoặc sự kiện**; các cột có tên, đơn vị và thứ tự hữu ích?
- [ ] Tôi đã phân biệt **Format Table/Time series của SQL**, **Instant/Range của Prometheus** và **visualization của panel**?
- [ ] Các transformations không làm mất mẫu, gộp sai labels hoặc biến missing thành zero?
- [ ] Tôi đã xem dữ liệu thực ở **Explore/Inspect**, không chỉ nhìn màu/đường đồ thị?
- [ ] Panel có đường điều tra tiếp theo sang logs/traces hoặc dashboard chi tiết khi cần, và các liên kết được kiểm tra?

**Bài tập tự kiểm tra:** Bạn có Prometheus với `http_requests_total{service,route,status}` và Loki với logs của cùng service. Thiết kế một **bảng** cho các route có tác động lỗi lớn nhất *trong 30 phút* và một **Time series** theo tỷ lệ lỗi 5xx để phát hiện lúc sự cố bắt đầu. Mô tả query hoặc phép tổng hợp, đơn vị và điều kiện lọc của từng panel; nêu rõ cách kiểm tra một route rất ít traffic. Sau đó giải thích vì sao log query trả dòng văn bản không thể trực tiếp thay thế time-series metric về số request lỗi, và dữ liệu nào trong Tempo giúp tìm dependency gây chậm.

**Ghi nhớ:** **Table** trả lời tốt “*ai/cái gì, bao nhiêu, đứng thứ mấy, trạng thái nào?*”; **Time series** trả lời tốt “*khi nào, tăng/giảm ra sao, kéo dài bao lâu?*”. Quyết định đúng bắt đầu từ **query và ngữ nghĩa dữ liệu**, còn visualization và transformations làm cho câu trả lời đó dễ đọc.

