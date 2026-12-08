# Phân biệt bảng dữ liệu với chuỗi thời gian trong Grafana

## 1. Vì sao cần phân biệt hai cách tổ chức dữ liệu?

Trong Grafana, cùng một nguồn dữ liệu có thể tạo ra **bảng dữ liệu (table)** hoặc **chuỗi thời gian (time series)**. Hai dạng này phục vụ câu hỏi khác nhau:

- **Bảng dữ liệu** giúp trả lời: *Những đối tượng nào có thuộc tính gì? Giá trị hiện tại của từng đối tượng là bao nhiêu? Bản ghi nào thỏa điều kiện?*
- **Chuỗi thời gian** giúp trả lời: *Giá trị thay đổi ra sao theo thời gian? Khi nào xảy ra đột biến? Xu hướng hoặc chu kỳ như thế nào?*

Ví dụ, lúc 10:05, một bảng cho biết `checkout` có tỷ lệ lỗi 2,1%, còn `catalog` có tỷ lệ lỗi 0,4%. Một chuỗi thời gian cho biết tỷ lệ lỗi `checkout` đã tăng từ 0,2% lên 2,1% kể từ 09:58. Bảng hỗ trợ **so sánh giữa đối tượng** tại một thời điểm; chuỗi thời gian hỗ trợ **so sánh các thời điểm** của cùng phép đo.

Trong chương **Mô hình dữ liệu** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, việc hiểu hình dạng và ngữ nghĩa kết quả truy vấn là nền tảng để chọn panel, dùng Explore, variables và transformations, đồng thời liên kết metrics từ Prometheus, logs từ Loki và traces từ Tempo khi điều tra sự cố.

> **Lưu ý:** **Table** và **Time series** vừa có thể chỉ *cấu trúc dữ liệu trả về*, vừa có thể chỉ *kiểu visualization của panel*. Chuyển kiểu visualization không tự tạo thêm timestamp, không làm số liệu có ý nghĩa theo thời gian và không đổi nguồn gốc dữ liệu.

## 2. Hai mô hình: hàng–cột và trục thời gian

### 2.1. Bảng dữ liệu: mỗi hàng biểu diễn một đối tượng hoặc bản ghi

Giả sử truy vấn kết quả sức khỏe của ba dịch vụ tại thời điểm gần nhất:

| service | environment | request_per_second | error_ratio | owner |
|---|---|---:|---:|---|
| checkout | prod | 120 | 0.021 | team-commerce |
| catalog | prod | 85 | 0.004 | team-search |
| payment | prod | 45 | 0.008 | team-payments |

Đây là **bảng dữ liệu** vì mỗi hàng có các cột mô tả một thực thể (dịch vụ) và một số giá trị đo. **Không có cột thời gian** trong bảng hiển thị này, nên chỉ nhìn bảng không biết một dịch vụ đang tốt lên hay xấu đi. Các con số là giả định minh họa; việc chúng có phải “giá trị hiện tại” hay không phụ thuộc thời điểm evaluation, cửa sổ query, độ tươi và phương pháp tổng hợp.

Một bảng khác có thể chứa nhiều hàng sự kiện, chẳng hạn log:

| timestamp (UTC) | service | level | message |
|---|---|---|---|
| 2026-12-08 03:04:00 | checkout | ERROR | payment timeout |
| 2026-12-08 03:04:02 | checkout | INFO | retry started |
| 2026-12-08 03:04:04 | payment | WARN | upstream slow |

Bảng này **có cột timestamp** nhưng mỗi hàng vẫn là một **sự kiện log có thuộc tính**, không mặc nhiên là một chuỗi giá trị số liên tục. Muốn vẽ “số lỗi mỗi phút” cần quy định cách lọc, đếm sự kiện và chia theo khoảng thời gian. Một dòng log `ERROR` không tương đương một request HTTP 5xx.

### 2.2. Chuỗi thời gian: cùng đại lượng được lấy mẫu tại nhiều thời điểm

Giả sử đã tính `requests/s` cho dịch vụ `checkout`:

| time (UTC) | service | requests_per_second |
|---|---|---:|
| 2026-12-08 03:00:00 | checkout | 110 |
| 2026-12-08 03:01:00 | checkout | 117 |
| 2026-12-08 03:02:00 | checkout | 120 |
| 2026-12-08 03:03:00 | checkout | 94 |

Đây là **chuỗi thời gian**, vì mỗi điểm đo có **timestamp**, một đại lượng số và các nhãn xác định series. Trong ví dụ, `service="checkout"` xác định một series. Nếu query trả thêm `service="catalog"` thì có thể có thêm một series với cùng tên đại lượng nhưng bộ nhãn khác.

```mermaid
flowchart LR
    T[Bảng dịch vụ<br/>mỗi hàng = một dịch vụ]
    S[Chuỗi thời gian<br/>mỗi điểm = thời gian + giá trị]
    T -->|Có dữ liệu theo các mốc thời gian<br/>và định nghĩa đại lượng số| S
    S -->|Chọn thời điểm gần nhất<br/>hoặc tính tổng hợp theo cửa sổ| T
```

Mũi tên hai chiều là **phép biến đổi có chủ đích**, không phải đổi tùy ý kiểu đồ thị. Khi lấy một giá trị gần nhất từ chuỗi thời gian để tạo bảng, ta mất lịch sử biến động trong kết quả đã rút gọn. Khi chỉ có bảng hiện trạng, ta **không thể khôi phục lịch sử** nếu dữ liệu trước đó chưa từng được thu thập hoặc lưu giữ.

### 2.3. Đối chiếu nhanh

| Tiêu chí | Bảng dữ liệu | Chuỗi thời gian |
|---|---|---|
| Đơn vị tổ chức | Hàng và cột của bản ghi/đối tượng | Điểm `(timestamp, value)` của từng series |
| Trục thời gian | Có thể có hoặc không; không bắt buộc là trục chính | Bắt buộc để mô tả diễn biến theo thời gian |
| Kiểu trường | Số, text, boolean, thời gian và cấu trúc khác theo nguồn | Cần trường thời gian và ít nhất một giá trị số để vẽ đường số học thông thường |
| Khóa phân biệt | ID, service, pod, event ID hoặc tổ hợp cột | Tập nhãn/định danh series, cùng thời điểm lấy mẫu |
| Câu hỏi phù hợp | Top N, trạng thái gần nhất, danh sách lỗi, đối chiếu thuộc tính | Xu hướng, spike, biến động, tương quan theo thời gian |
| Panel thường dùng | Table, Stat khi reduce được thành số | Time series, State timeline theo ngữ nghĩa thích hợp, Stat qua reduce |
| Cạm bẫy | Bảng có timestamp chưa chắc là time series | Dữ liệu có điểm theo thời gian chưa chắc đo cùng một đại lượng hoặc có cùng độ phân giải |

## 3. Grafana biểu diễn dữ liệu trung gian bằng data frame

Grafana dùng khái niệm **data frame** để mang kết quả từ data source đến panel và transformations. Data frame gồm các **field có kiểu**, mỗi field có một chuỗi giá trị tương ứng các hàng của frame. Các field thường có kiểu số (number), thời gian (time), chuỗi (string) hoặc boolean. Field còn có thể mang nhãn và cấu hình hiển thị.

Một data frame dạng bảng có thể chứa các field `service` (string), `owner` (string), `error_ratio` (number). Một data frame dạng chuỗi thời gian thường có `Time` (time) và một hoặc nhiều field số, với nhãn giúp phân biệt series. Một query có thể trả **nhiều frame**, đặc biệt khi có nhiều kết quả hoặc nhóm series.

### 3.1. Biểu diễn kiểu “long”

Một đại lượng theo hai dịch vụ có thể được trình bày theo dạng **long**:

| Time | service | Value |
|---|---|---:|
| 10:00 | checkout | 10 |
| 10:00 | catalog | 7 |
| 10:01 | checkout | 12 |
| 10:01 | catalog | 8 |

Trong cách biểu diễn này, mỗi hàng là một điểm đo, field `service` xác định series. Cặp `(service, Time)` giúp gắn giá trị vào một series tại một thời điểm. Thực tế một series có thể có timestamp khác series kia và có các khoảng không có mẫu.

### 3.2. Biểu diễn kiểu “wide”

Cùng các điểm đo có thể được sắp xếp thành dạng **wide**:

| Time | checkout | catalog |
|---|---:|---:|
| 10:00 | 10 | 7 |
| 10:01 | 12 | 8 |

Ở đây, `Time` là cột chung, mỗi cột số biểu diễn một series. Khi chuyển long ↔ wide, cần xác định đúng cột nhãn, cách xử lý timestamp không trùng nhau và cách gộp nếu có **nhiều giá trị của cùng một series tại cùng timestamp**. Không nên tự lấy trung bình các hàng trùng nếu đó thực chất là request khác nhau hoặc nhãn quan trọng đã bị loại bỏ.

```mermaid
flowchart TD
    B[Query trả về Data Frame]
    B --> L[Bảng long<br/>Time, service, Value]
    B --> W[Bảng wide<br/>Time, checkout, catalog]
    L <-->|Chọn trường nhãn,<br/>căn theo timestamp| W
    L --> V[Panel Time series<br/>mỗi dịch vụ một series]
    W --> V
    B --> P[Panel Table<br/>xem trực tiếp hàng / cột]
```

**Phân biệt hình dạng và ý nghĩa:** một bảng `Time, value` chỉ có một hàng vẫn có thể là kết quả “tại một thời điểm”; nó không đủ điểm để quan sát xu hướng. Ngược lại, bảng chứa một tuần dữ liệu với các cột `Time, service, value` có thể biểu diễn thành chuỗi thời gian sau khi xác định đúng field type và nhãn.

## 4. Cùng một metric Prometheus: kết quả tức thời hay chuỗi thời gian?

Prometheus lưu metrics theo **series có nhãn**. Grafana có thể sử dụng truy vấn PromQL ở chế độ **Range** hoặc **Instant**. Điểm khác biệt chính là **cách đánh giá truy vấn theo thời gian**.

Giả sử ứng dụng cung cấp counter `http_requests_total` có label `service` và `environment`. Để tính tốc độ request/giây của từng dịch vụ production:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Metric/label này là **giả định minh họa**. Cần dùng Explore xác minh tên metric, kiểu counter, nhãn và tình trạng scrape trước khi áp dụng.

### 4.1. Range query: đánh giá lặp lại tại nhiều timestamp

Với chế độ **Range**, hệ thống đánh giá biểu thức ở nhiều thời điểm theo khoảng thời gian dashboard và bước lấy mẫu (step). Mỗi nhãn `service` có thể tạo thành một chuỗi:

```text
Time         checkout (req/s)    catalog (req/s)
10:00                 110                80
10:01                 117                83
10:02                 120                85
10:03                  94                86
```

Panel **Time series** thể hiện đường biến động của từng dịch vụ. Cột `Time` được hiểu là thời điểm đánh giá kết quả `rate()`, còn `rate()` đã dùng nhiều mẫu counter trong một **cửa sổ trượt** trước thời điểm đó. Dấu thời gian trên đồ thị không có nghĩa có đúng 110 request *chỉ tại thời khắc* 10:00.

### 4.2. Instant query: đánh giá một lần tại thời điểm truy vấn

Với chế độ **Instant**, cùng biểu thức được đánh giá **một lần tại thời điểm evaluation** (thường gần thời điểm cuối time range đang chọn). Kết quả minh họa:

| service | requests_per_second |
|---|---:|
| checkout | 94 |
| catalog | 86 |

Nếu chọn format/table và dùng **Table panel**, người xem có bảng để so sánh tốc độ giữa các dịch vụ. Nếu muốn một **Stat panel** cho `checkout`, cần lọc đúng service và chọn phép reduce/field phù hợp. Instant query không phải lệnh “lấy sample raw cuối cùng”; kết quả của `rate()` vẫn là tính toán trên cửa sổ mẫu, chỉ khác số lần đánh giá.

| Đặc điểm | Range query | Instant query |
|---|---|---|
| Số thời điểm đánh giá | Nhiều điểm trong khoảng thời gian | Một thời điểm |
| Kết quả thuận tiện | Time series để xem xu hướng | Bảng xếp hạng, Stat về giá trị tính tại thời điểm chọn |
| Chi phí thường gặp | Phụ thuộc số bước thời gian × độ phức tạp query | Thường ít bước đánh giá hơn, nhưng query vẫn có thể rất nặng |
| Điều không nên suy ra | Mọi timestamp là một quan sát tức thời độc lập | Giá trị phản ánh mọi giây trong dashboard time range |

**Đặc biệt:** Grafana có thể hiển thị bảng từ một Range query (nhìn các điểm theo hàng) hoặc hiển thị một series được giảm thành số ở Stat panel. **Loại query, hình dạng data frame và kiểu visualization là ba lựa chọn khác nhau**.

## 5. Khi nào biến bảng thành chuỗi thời gian?

Chỉ chuyển thành chuỗi thời gian khi có **đại lượng số rõ ràng**, **thời điểm hợp lệ** và **quy tắc nhóm/tổng hợp có ý nghĩa**. Một bảng danh sách lỗi có timestamp và thông báo không đủ để vẽ đường latency; phải xác định đại lượng cần đo.

### 5.1. Ví dụ: logs Loki dạng sự kiện → số log lỗi theo thời gian

Một LogQL stream query trả **các dòng log**:

```logql
{service="checkout"} |= "error"
```

Trong Explore, kết quả thường được xem như log records: timestamp, labels và nội dung text. Đây là **sự kiện rời rạc**, không phải chuỗi `error_rate` đã được tính toán. Muốn có **số dòng log khớp điều kiện trong cửa sổ 5 phút**, dùng metric query của LogQL:

```logql
sum(
  count_over_time({service="checkout"} |= "error" [5m])
)
```

Truy vấn thứ hai trả số dòng log đếm được theo cửa sổ trượt 5 phút tại mỗi thời điểm đánh giá. Nếu muốn **số dòng log mỗi giây**, sử dụng `rate(...)` thay `count_over_time(...)` trong ví dụ trên:

```logql
sum(
  rate({service="checkout"} |= "error" [5m])
)
```

Ba kết quả có ý nghĩa và đơn vị khác nhau: **dòng log**, **lines/5-minute window** và **lines/s**. Không gọi giá trị thứ ba là “tỷ lệ HTTP 5xx”, vì một request có thể sinh không, một hoặc nhiều dòng log. Chuỗi `"error"` có phân biệt chữ hoa/chữ thường và ví dụ chỉ đúng khi `service` thực sự là **nhãn của Loki stream**.

### 5.2. Ví dụ: bảng sự kiện SQL → chuỗi theo từng phút

Giả sử một nguồn SQL chứa các bản ghi `payments` với `created_at`, `service`, `status`. Bảng danh sách thanh toán giúp kiểm tra từng sự kiện; để theo dõi **lượng thanh toán mỗi phút**, cần **đếm theo time bucket**. Ví dụ theo cú pháp PostgreSQL:

```sql
SELECT
  date_trunc('minute', created_at) AS time,
  service,
  count(*) AS payments_per_minute
FROM payments
WHERE created_at >= timestamp '2026-12-08 03:00:00'
  AND created_at < timestamp '2026-12-08 04:00:00'
GROUP BY 1, 2
ORDER BY 1, 2;
```

Đây là ví dụ **SQL cụ thể cho PostgreSQL**, không phải truy vấn dùng được với mọi data source. Tên bảng/cột và thời gian chỉ là dữ liệu giả định; khi làm dashboard thực tế nên sử dụng macro time filter phù hợp plugin để nhận time range của Grafana, bảo đảm múi giờ và kiểu timestamp chính xác.

Kết quả gồm `time`, `service`, `payments_per_minute`. Nó có thể được Grafana diễn giải thành các series theo service khi format/field type được cấu hình đúng. **Không nhân hoặc chia thêm 60** nếu mục tiêu là *số giao dịch trong mỗi phút*. Nếu muốn *tốc độ trung bình giao dịch/giây*, phải chia cho độ dài bucket tính bằng giây với điều kiện độ dài bucket được xác định; số đếm mỗi phút không phải chỉ số tốc độ tức thời.

### 5.3. Traces Tempo: dữ liệu có thời gian nhưng không phải metric time series

Một trace gồm nhiều **span** với thời điểm bắt đầu, thời lượng, thuộc tính và quan hệ parent–child. Giao diện xem trace trình bày cấu trúc thực thi (waterfall), giúp biết span nào mất nhiều thời gian và lỗi nằm ở dependency nào. Dù span có timestamp/duration, việc sắp các span thành một bảng `start_time, duration` rồi vẽ đường **không tự tạo p95 latency toàn dịch vụ**.

Muốn tính request rate/latency của nhiều trace, cần xác định rõ **mẫu số, phạm vi quan sát và sampling**. Một số triển khai có thể tạo **span metrics/service graphs** từ trace qua pipeline xử lý hoặc thành phần tạo metrics; khi đó kết quả truy vấn là metric time series đã được tạo theo quy tắc của pipeline, cần kiểm tra cách thu thập trước khi suy ra SLO. Một trace cụ thể vẫn có thể liên kết từ log bằng `trace_id` hoặc từ metric exemplar nếu hạ tầng hỗ trợ.

## 6. Transformations trong Grafana: thay đổi hình dạng không thay đổi thực tế đo

Transformations chạy trên kết quả query/data frame ở lớp Grafana. Chúng hữu ích để biến đổi giữa dạng bảng và chuỗi thời gian, nhưng phải kiểm tra đầu ra sau mỗi bước.

| Transformation/cách xử lý | Mục đích phù hợp | Điều cần kiểm tra |
|---|---|---|
| **Labels to fields** | Chuyển nhãn series thành cột, phục vụ bảng hoặc so sánh nhiều series | Những nhãn nào thành trường/cột; số cột có tăng quá nhiều không |
| **Prepare time series** (khi khả dụng) | Định dạng lại dữ liệu wide/long thành dạng time series có thể dùng | Trường Time, Value, nhãn series, các timestamp không khớp hoặc trùng |
| **Convert field type** | Đổi kiểu string thành time/number nếu dữ liệu nguồn hợp lệ | Định dạng timestamp, timezone, số bị parse sai hoặc thành null |
| **Group by** | Nhóm các hàng theo field và tính count, sum, mean ... | Có giữ đúng population, có làm mất chiều thời gian không |
| **Join by field** | Ghép các frame theo khóa chung như `time` hoặc `service` | Khóa duy nhất, null, thứ tự, độ phân giải và số hàng bị nhân lên |
| **Reduce** | Rút một series còn Last, Mean, Max, Min ... để hiển thị Stat/Table | Phép reduce nào phù hợp và xử lý null như thế nào |
| **Organize fields** | Chọn, sắp xếp, đổi tên cột khi làm bảng | Đổi tên field không biến đại lượng này thành đại lượng khác |

Tùy phiên bản và plugin, tên hoặc khả năng của transformations có thể khác. Nếu cần xử lý lượng dữ liệu rất lớn, nên cân nhắc thực hiện lọc/tổng hợp ngay tại **backend query** thay vì chuyển toàn bộ sự kiện hoặc raw samples về Grafana để transform.

### Ví dụ: từ hai series sang bảng trạng thái gần nhất

Giả sử Range query trả dữ liệu `cpu_usage_cores` cho hai pod. Một dashboard vận hành có thể cần bảng:

| pod | cpu_usage_cores | sampled_at |
|---|---:|---|
| checkout-a | 0.42 | 10:05 |
| checkout-b | 0.61 | 10:05 |

Có thể sử dụng **query instant** trả giá trị tại một evaluation time hoặc **Reduce/Last** trên từng series rồi tổ chức lại field thành bảng. Nếu sử dụng Reduce, hãy ghi rõ `Last` khác `Mean` và việc chọn giá trị cuối cùng có thể che một spike ngắn trước đó. Một bảng giá trị hiện tại **không thay thế được** đồ thị Time series khi điều tra một đợt CPU tăng lúc 10:02.

### Ví dụ: từ bảng giá trị tại một thời điểm sang biểu đồ

Nếu bảng chỉ có `pod, cpu_usage_cores` và **không có lịch sử timestamp**, không thể tạo đường CPU 30 phút từ bảng này. Có thể dùng Bar chart để so sánh pod tại thời điểm hiện tại, hoặc thực hiện Range query lấy đủ mẫu theo thời gian để dùng Time series. Không tự thêm các timestamp giả hoặc nối những đối tượng khác nhau thành một đường thời gian.

## 7. Những bẫy khi trộn bảng, time series và phép tính

### 7.1. Đồng bộ thời gian và timezone

Hai series có thể có step/scrape interval khác nhau: Prometheus 15 giây, backend khác 1 phút. Khi join theo timestamp chính xác, có thể xuất hiện **null** hoặc mất điểm dữ liệu. Giải pháp phải dựa trên mục tiêu: tăng độ phân giải truy vấn, dùng bucket chung, chọn cách căn thời gian, hoặc phân tích riêng từng nguồn. **Không tùy tiện nội suy/điền 0** cho các khoảng thiếu dữ liệu; `0` có nghĩa khác `No data`.

Trong trường hợp SQL, phải phân biệt timestamp có/không có timezone, đơn vị giây/millisecond và timezone hiển thị của dashboard. Một cột string giống ngày giờ chưa chắc đã được Grafana nhận là field time; cần parse đúng và kiểm chứng với mốc sự kiện đã biết.

### 7.2. Cardinality và định danh series

Trong metrics, mỗi bộ nhãn duy nhất có thể tạo một series. Thêm nhãn có giá trị thay đổi theo từng request (ví dụ `request_id`, `trace_id`) thường gây bùng nổ cardinality và tăng chi phí lưu trữ/truy vấn. Khi đưa labels thành cột trong bảng cũng có thể xuất hiện rất nhiều cột hoặc hàng.

Ngược lại, nếu bỏ nhãn phân biệt quá sớm, các series khác nhau có thể bị gộp sai. Ví dụ, cộng request counter của hai cụm để tạo tốc độ tổng có thể hợp lý khi chúng phục vụ các request khác nhau; nếu cả ingress và backend đều đếm **cùng request**, cộng lại sẽ đếm trùng. Trước khi chọn bảng hoặc chuỗi, cần xác định rõ **đơn vị đối tượng** và **phép tổng hợp**.

### 7.3. Tốc độ và mức tăng từ counter

Counter tích lũy `http_requests_total` tăng dần và có thể reset khi process restart. Vẽ giá trị raw của nó thành Time series cho thấy **tổng đã tích lũy kể từ lần reset**, không phải `requests/s`. Để hiển thị lưu lượng, cần `rate()` hoặc `increase()` với cửa sổ phù hợp và đơn vị đúng. Lấy một snapshot counter rồi chia cho một thời gian tùy ý không phản ánh tốc độ hiện tại.

Với classic histogram, `_bucket` là các counter tích lũy theo ranh giới `le`; muốn tính p95 cần truy vấn/tổng hợp phù hợp. **Không lấy trung bình các p95 của từng pod** rồi coi đó là p95 toàn dịch vụ. Dạng bảng hay Time series không thay đổi quy tắc tính phân vị.

### 7.4. Kết quả thiếu dữ liệu và cảm giác “đường biểu đồ liên tục”

Time series có thể có **khoảng trống** vì target không scrape được, request không phát sinh hoặc backend chưa có dữ liệu. Tùy tùy chọn panel, việc nối các điểm có thể làm người xem tưởng số liệu liên tục. Cần giữ khả năng nhận biết null/No data, xem chính sách nối khoảng trống, kiểm tra độ tươi của mẫu và bổ sung tín hiệu sức khỏe pipeline khi cần.

### 7.5. Một con số Stat từ chuỗi thời gian là một phép Reduce

Ví dụ panel Stat hiển thị **120 requests/s**. Phải biết đó là `Last`, `Mean`, `Max` hay một kết quả Instant. `Last=120` trong cửa sổ 1 giờ không đồng nghĩa **trung bình 120 requests/s trong một giờ**. Tên panel và description nên ghi rõ đại lượng và phép rút gọn, nhất là khi đặt ngưỡng cảnh báo.

## 8. Chọn visualization theo câu hỏi vận hành

| Mục tiêu quan sát | Dữ liệu nên chuẩn bị | Panel gợi ý | Câu hỏi cần xác minh |
|---|---|---|---|
| Xem tỷ lệ lỗi HTTP biến động trong 6 giờ | Time, numeric error ratio, labels dịch vụ | **Time series** | Có cùng mẫu số, unit `%` và cùng điểm đo không? |
| So sánh 20 dịch vụ theo request/s hiện tại | Service + một giá trị đã tính tại cùng evaluation time | **Table** hoặc **Bar chart** | Có dịch vụ nào thiếu dữ liệu? Thứ tự xếp hạng có cùng cửa sổ không? |
| Xem 5xx ratio mới nhất của một dịch vụ | Một series được giảm còn số hoặc query Instant | **Stat** | Đang dùng Last, Mean hay query Instant? |
| Liệt kê lỗi gần nhất | Log events với timestamp, label, message | **Logs** hoặc **Table** | Dòng log là sự kiện, có thể có nhiều log/request |
| Xem request chậm đi qua dịch vụ nào | Trace gồm span, quan hệ và thời lượng | **Trace view** trong Explore/Tempo | Trace có đầy đủ span và có bị sampling không? |
| Đếm log lỗi theo phút | Numeric time series từ LogQL `count_over_time()` | **Time series** hoặc **Bar chart** | Đơn vị là lines/window, không phải HTTP requests |
| Xem trạng thái pod thay đổi theo thời gian | Time + trạng thái rời rạc và định danh pod | **State timeline** | Trạng thái có ý nghĩa là trạng thái theo thời gian, không phải giá trị đo liên tục |

Dashboard hiệu quả thường phối hợp nhiều panel: Time series để xác định **khi nào** có bất thường; Table/Stat để biết **đối tượng nào** bị ảnh hưởng; Logs và Trace view để khám phá **điều gì đã xảy ra** trong sự cố. Sự kết hợp chỉ có ý nghĩa khi time range, variables, nhãn dịch vụ và quyền truy cập từng nguồn được cấu hình phù hợp.

## 9. Quy trình thực hành trong Grafana Explore và Panel editor

### Tình huống: Checkout có nhiều lỗi và latency tăng

Nhóm vận hành có Prometheus lưu metrics, Loki lưu logs và Tempo lưu traces. Bạn được yêu cầu tạo dashboard phản ánh tình trạng `checkout` ở môi trường `prod`. Các tên metric, label, log field và thuộc tính trace dưới đây là **ví dụ cần xác minh** trên hệ thống triển khai.

**Bước 1 — Xem dữ liệu gốc.** Trong Explore chọn Prometheus, thử các metric có thật; xác minh counter `http_requests_total` và histogram latency nếu tồn tại. Trong Loki, kiểm tra dòng log và stream labels. Trong Tempo, mở một trace ID đã biết để hiểu span và thuộc tính. Lúc này phân loại rõ query nào trả **numeric series**, query nào trả **log records**, query nào trả **trace**.

**Bước 2 — Dựng chuỗi tỷ lệ lỗi.** Sử dụng PromQL với tử số/mẫu số cùng bộ lọc và cửa sổ:

```promql
sum(rate(http_requests_total{
  service="checkout", environment="prod", status=~"5.."
}[$__rate_interval]))
/
sum(rate(http_requests_total{
  service="checkout", environment="prod"
}[$__rate_interval]))
```

Chọn **Range** và **Time series**, unit **Percent (0.0–1.0)**. Chọn dashboard time range 1 giờ để thấy khi nào lỗi tăng. Query có thể trả `No data` hoặc giá trị không hữu dụng khi thiếu series hoặc mẫu số bằng 0; không tự coi đó là 0% lỗi. Kiểm tra label `status` thực sự chứa mã trạng thái HTTP và series tử/mẫu đều đo cùng tập request.

**Bước 3 — Dựng bảng so sánh dịch vụ.** Dùng PromQL tính tốc độ request theo service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Chuyển query sang **Instant**, chọn format/table phù hợp plugin rồi hiển thị cột `service`, `requests/s` trong Table panel. Nếu cấu trúc kết quả còn chứa nhãn dưới dạng metadata, có thể dùng transformations phù hợp để tách nhãn thành field. Kiểm tra thời điểm evaluation và đơn vị yêu cầu; không đưa một số đếm raw của counter vào cột tên `requests/s`.

**Bước 4 — Đối chiếu log và trace.** Dùng Loki xem `{service="checkout"}` trong cùng khoảng thời gian, lọc log lỗi theo định dạng thực. Nếu có `trace_id`, mở trace đó ở Tempo khi data links/derived fields được cấu hình. **Không ép bảng log thành đường lỗi HTTP** nếu chưa xác định phép đếm và mẫu số; không dùng một trace đã tìm thấy để tính p95 toàn dịch vụ.

**Bước 5 — Thử thay đổi hình dạng.** Với query Range, mở Table view/inspect data để quan sát Time, field và labels. Thử Reduce/Last để tạo bảng giá trị cuối, rồi quay lại Time series và chỉ ra thông tin xu hướng đã mất sau Reduce. Nếu query SQL hoặc Loki metric trả field Time dạng text, thử Convert field type đúng định dạng và kiểm tra null, timezone.

**Bước 6 — Kiểm tra dashboard hoàn chỉnh.** Bố trí Time series tỷ lệ lỗi, Table request/s theo service, Logs panel và liên kết trace. Dùng variable `service` (nếu có) để lọc cùng đối tượng, nhưng kiểm tra tên label ở từng nguồn vì Prometheus/Loki/Tempo có thể dùng cách đặt tên khác. Ghi rõ data source, query, đơn vị, cửa sổ, phép Reduce và giới hạn diễn giải trong mô tả panel; đảm bảo quyền truy vấn theo nguồn, môi trường và tenant.

### Bài tự kiểm tra

1. Một kết quả có ba cột `time, pod, message`. Nó có timestamp; vậy có đủ để coi đây là chuỗi thời gian latency không? Vì sao?
2. Cùng biểu thức `sum by (service) (rate(...[5m]))`, Range và Instant khác nhau ở điểm nào? Instant có phải chỉ lấy raw sample cuối của counter không?
3. Bảng chỉ có `service, requests_per_second` ở một thời điểm. Có thể dựng lịch sử request/s trong 24 giờ bằng cách đổi visualization sang Time series không?
4. LogQL trả 60 dòng `ERROR` trong 5 phút. Chỉ số nào có thể được tính từ dữ liệu đó, và tại sao không kết luận tỷ lệ HTTP 5xx bằng 60 chia cho tổng request nếu chưa đối chiếu instrumentation?
5. Hai time series có timestamp lệch nhau 15 giây. Khi join theo `Time` xuất hiện null, bạn sẽ kiểm tra những gì trước khi chọn phương pháp căn thời gian?
6. Khi Reduce series `latency_p95_seconds` thành **Last=0.4**, có thể mô tả panel là “độ trễ trung bình 0,4 giây trong một giờ” không? Cần mô tả thế nào?

**Gợi ý đối chiếu:** (1) chưa đủ: `message` là text sự kiện, cần đại lượng số và quy tắc nhóm; (2) Range đánh giá nhiều thời điểm, Instant một thời điểm nhưng `rate()` vẫn tính trên cửa sổ; (3) không, vì thiếu dữ liệu lịch sử; (4) có thể tính số log hoặc lines/s, không đồng nhất với HTTP 5xx; (5) kiểm tra timezone, step, scrape, bucket, loại join và khoảng thiếu mẫu; (6) không, vì Last là giá trị cuối của chuỗi p95 theo cửa sổ query, không phải latency trung bình cả giờ.

## 10. Ghi nhớ

**Bảng** tổ chức giá trị theo hàng và cột để so sánh bản ghi/đối tượng; **chuỗi thời gian** tổ chức các giá trị của cùng đại lượng theo timestamp và định danh series để thấy diễn biến. Trong Grafana, **data frame**, **kiểu query Instant/Range**, **transformations** và **visualization** là những tầng khác nhau. Muốn chuyển đổi có ý nghĩa, phải giữ đúng trường thời gian, đơn vị số, nhãn và cách tính. Prometheus thường cung cấp numeric time series; Loki thường cung cấp log events nhưng cũng tính được time series từ log; Tempo cung cấp traces và có thể tham gia pipeline tạo metrics khi được cấu hình. Phân biệt các mô hình này giúp đọc dashboard chính xác, dùng Explore để gỡ lỗi và phối hợp metrics–logs–traces khi điều tra sự cố hệ thống.
