# Nhận diện kiểu dữ liệu không phù hợp với biểu đồ đã chọn

Một truy vấn chạy thành công trong **Grafana Explore**, trả nhiều hàng dữ liệu và không báo lỗi, nhưng khi đưa vào dashboard thì panel **Time series** trống, **Gauge** không hiện giá trị hoặc **Stat** chỉ hiển thị văn bản thay vì một con số. Trường hợp này không nhất thiết do Prometheus, Loki hay Tempo mất kết nối. Một nguyên nhân phổ biến là **kiểu dữ liệu hoặc cấu trúc khung dữ liệu (data frame) không đáp ứng điều kiện của visualization** đã chọn.

Bài này thuộc chương **Mô hình dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong phạm vi thiết kế dashboard dùng metrics, logs và traces từ Prometheus, Loki, Tempo hoặc backend tương thích, người học cần biết cách lần theo kết quả truy vấn, kiểm tra fields và transformations, chọn panel thích hợp, rồi xác minh bằng **Explore, Inspect → Data, Query inspector**. Những thao tác đó cũng là nền tảng cho variables, liên kết tín hiệu, phân quyền và provisioning khi dashboard được đưa vào vận hành.

Sau bài học, người học có thể:

1. Phân biệt lỗi **query không có dữ liệu**, lỗi **field có kiểu không phù hợp**, và lỗi **panel chọn sai cấu trúc dữ liệu**.
2. Nhận diện các kiểu field `time`, `number`, `string`, `boolean`, nhãn và giá trị `null` trong data frame.
3. Xác định một visualization cần field/shape nào trước khi sửa query hoặc transformation.
4. Khắc phục các tình huống hay gặp: số lưu dưới dạng chuỗi, timestamp lưu dạng text, series bị gộp mất nhãn, truy vấn log line đưa vào Time series, và trace đưa vào panel số.
5. Kiểm chứng sửa lỗi bằng dữ liệu thực, không che vấn đề bằng cách tự thay *No data* thành 0.

## 1. Hiểu đúng: loại dữ liệu, hình dạng dữ liệu và ngữ nghĩa

Khi nói “kiểu dữ liệu không phù hợp”, cần kiểm tra **ba khía cạnh khác nhau**.

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ sai |
|---|---|---|
| **Kiểu field (data type)** | Giá trị của mỗi field là thời gian, số, chuỗi hay boolean? | Cột `latency_ms` có các giá trị `"120"`, `"250"` kiểu *string* |
| **Hình dạng (data shape)** | Có bao nhiêu field, frames, hàng; có trục thời gian, field số và khóa phân nhóm không? | Panel Time series nhận bảng chỉ có `service` và `count`, không có field thời gian |
| **Ngữ nghĩa (semantic meaning)** | Dữ liệu có thực sự biểu diễn đại lượng mà panel ghi trên tiêu đề không? | Counter tích lũy được đặt tên “requests/second” dù chưa tính `rate()` |

Một truy vấn có thể đúng kiểu số nhưng **sai ngữ nghĩa**: ví dụ vẽ `http_requests_total` như “RPS” khiến đường tăng liên tục, dù Time series vẫn hiển thị bình thường. Ngược lại, một danh sách logs hợp lệ có thể không phù hợp để vẽ Time series vì payload chính là các **dòng văn bản**, không phải chuỗi số.

### 1.1. Data frame nằm ở đâu trong luồng hiển thị?

Grafana nhận kết quả từ data source plugin dưới dạng một hoặc nhiều **data frames**. Mỗi frame gồm các **fields** có tên, kiểu và dãy giá trị; field có thể mang labels, config và metadata. Transformations có thể thay đổi các frames trước khi visualization nhận dữ liệu.

```mermaid
flowchart TD
    A["Prometheus / Loki / Tempo / nguồn tương thích"] --> B["Truy vấn + response"]
    B --> C["Data source plugin"]
    C --> D["Data frames: fields, types, values, labels"]
    D --> E["Transformations (nếu có)"]
    E --> F{"Cấu trúc có phù hợp visualization?"}
    F -->|Có| G["Field options + panel render"]
    F -->|Không| H["Panel trống, thiếu field, lỗi kiểu hoặc kết quả khó hiểu"]
    H --> I["Inspect Data / Query inspector"]
    I --> J["Sửa query, transform, field options hoặc đổi panel"]
    J --> F
```

Sơ đồ là **luồng logic**. Một số biểu diễn như trace có dạng dữ liệu/metadata chuyên biệt; không nên giả định mọi phản hồi backend đều là một bảng đơn giản gồm `Time` và `Value`.

### 1.2. Ví dụ tối thiểu về field types

Giả sử một data frame sau query chứa bảng:

| timestamp | service | latency_ms | success |
|---|---|---:|---|
| `2026-12-08T03:00:00Z` | checkout | `"120"` | `true` |
| `2026-12-08T03:01:00Z` | checkout | `"250"` | `false` |

Nếu plugin báo cả `timestamp` và `latency_ms` là **string**, những ký tự trông giống thời gian/số vẫn chưa chắc được Grafana dùng như time/number. Cột `success` có thể là boolean; giá trị `true` không tự nhiên là 1 request thành công nếu chưa có quy tắc quy đổi và phép tổng hợp.

Cần phân biệt **nội dung trông giống số** với **field kiểu number**, và **chuỗi trông giống thời gian** với **field kiểu time**. Không thể xác nhận kiểu chỉ bằng cách nhìn chữ trên bảng; hãy xem thông tin field và dữ liệu trong chế độ Inspect.

## 2. Visualization nào cần dữ liệu dạng nào?

Bảng sau mô tả nhu cầu thường gặp. Khả năng chính xác còn tùy phiên bản Grafana, plugin và chế độ query.

| Visualization | Dữ liệu phù hợp | Dấu hiệu không phù hợp | Hành động thường hợp lý |
|---|---|---|---|
| **Time series** | Một field thời gian và ít nhất một field số; có thể nhiều series/frames | Chỉ có string, thiếu time, time bị parse thành text | Tạo đúng trục time + value hoặc chọn panel khác |
| **Stat** | Một field giá trị, thường là số, với phép reduction rõ ràng; một số trường hợp có thể hiển thị text | Dùng *Mean/Max* trên string; chọn nhầm field | Chọn numeric field, đổi type khi an toàn, xác định reduction |
| **Gauge** | Giá trị số với khoảng min/max có ý nghĩa | Field chỉ chứa text hoặc boolean chưa quy đổi | Tạo số đúng ngữ nghĩa, đặt unit và giới hạn |
| **Bar chart** | Một field phân loại hoặc thời gian, cùng một hay nhiều field số | Thiếu field số, chuỗi phân loại bị chọn làm giá trị | Giữ khóa nhóm và field số; cân nhắc Table khi muốn xem chi tiết |
| **Pie chart** | Các giá trị số đại diện từng phần/phân loại; phần và tổng cần định nghĩa nhất quán | Dùng log lines hoặc danh sách string thay cho giá trị tổng hợp | Tổng hợp counts/rates trước khi vẽ |
| **Table** | Nhiều kiểu field và hình dạng bảng | Ít lỗi về type, nhưng join/sắp hàng vẫn có thể sai | Dùng để quan sát dữ liệu trung gian, kiểm tra labels và null |
| **Logs** | Bản ghi log có timestamp/nội dung và labels/metadata phù hợp | Đưa kết quả metric count vào nhưng muốn đọc log text | Dùng log query và panel Logs/Explore thích hợp |
| **Trace view** | Trace có spans, quan hệ cha–con, thời gian/attributes | Đưa một chuỗi số hoặc bảng log thay cho trace | Dùng Tempo trace result hoặc query trả trace tương ứng |
| **Heatmap** | Dữ liệu phân bố/buckets hoặc giá trị phù hợp cách tính heatmap | Đưa raw log text hoặc scalar không có phân bố mong muốn | Tính histogram/buckets hay đổi kiểu biểu diễn |

Một dashboard có thể dùng **Time series** và **Table** cùng trên dữ liệu số. Chọn visualization còn phụ thuộc câu hỏi người dùng muốn trả lời:

- “Lỗi tăng **khi nào**?” → Time series theo thời gian.
- “Có **bao nhiêu lỗi** trong cửa sổ hiện tại?” → Stat với phép tổng hợp/reduction đúng.
- “Dịch vụ **nào** có số lỗi cao nhất?” → Bar chart hoặc Table đã nhóm theo dịch vụ.
- “Lỗi **nói gì**?” → Logs.
- “Request **đi qua những span nào**?” → Trace view.

**Đổi panel không sửa được dữ liệu gốc.** Nếu time range không có series, chuyển Time series sang Gauge sẽ không tạo ra mẫu mới.

## 3. Triệu chứng thường gặp khi field không khớp panel

| Triệu chứng | Nguyên nhân cần nghi ngờ | Kiểm tra đầu tiên |
|---|---|---|
| Time series báo thiếu time field hoặc không vẽ đường | Query trả bảng không có field kiểu time, hoặc timestamp là string | Inspect → Data: tên, type và giá trị time |
| Time series có trục thời gian nhưng không có đường số | Không có numeric field; values là strings; field số đã bị transformation loại bỏ | Xem fields trước/sau transformations |
| Stat hiển thị chuỗi hoặc không tính được Mean | Chọn text field, boolean hoặc thiếu numeric field | Chọn đúng field; xem loại reduction |
| Gauge trống dù Table có hàng | Cột dùng làm giá trị là text hoặc cấu trúc chỉ có nhãn | Xem kiểu field, không chỉ chuỗi ký tự |
| Legend toàn tên `Value`, không biết service nào | Labels bị tổng hợp/loại bỏ, display name chưa dùng nhãn | Kiểm tra PromQL `by (...)` và field labels |
| Bảng sau join mất hàng | Khóa ghép khác nhau, time không trùng, type/giá trị khóa không tương ứng | Xem hai frames đầu vào, kiểu khóa và join mode |
| Một cột có giá trị `null` sau merge | Không có giá trị tại hàng đó hoặc phép ghép không tìm được đối tác | Phân biệt missing với 0; kiểm tra timestamps |
| Logs panel không hiển thị dòng log mong muốn | Query là LogQL metric query thay vì log stream, hoặc không có log line | Xem loại query và output trong Explore |
| Trace view không thể dựng waterfall | Kết quả không phải trace/spans mà panel chờ đợi | Mở trace ID đã biết trong Tempo/Explore |
| Panel hiện “No data” nhưng query thực thi thành công | Không có series trong time range hoặc format không phù hợp | Xem raw response và data frames |

Các triệu chứng **không chẩn đoán duy nhất một nguyên nhân**. Ví dụ, Time series trống còn có thể do variable lọc nhầm nhãn hoặc tài khoản thiếu quyền. Cần kiểm tra từng lớp trước khi sửa.

## 4. Quy trình chẩn đoán theo thứ tự ít gây sai lệch

Quy trình sau tránh việc đổi loại biểu đồ ngẫu nhiên mà không biết dữ liệu đã sai ở bước nào.

### Bước 1 — Xác nhận data source và kết quả query

Mở **Explore**, chọn đúng Prometheus/Loki/Tempo và thực thi query của panel với **cùng time range, biến và chế độ query**. Kiểm tra:

- Backend có phản hồi thành công không?
- Response có dữ liệu trong khoảng được chọn không?
- Query trả metric, log lines, log metric hay traces?
- Field/nhãn nào là thông tin cần hiển thị?

Với Prometheus, có thể chạy thử:

```promql
vector(1)
```

Biểu thức này kiểm tra khả năng truy vấn PromQL cơ bản, không chứng minh metric ứng dụng đã tồn tại. Sau đó cần kiểm tra một metric thật như `up` hoặc counter của dịch vụ.

### Bước 2 — So truy vấn thực của panel

Ở panel, vào **Inspect → Query** hoặc **Query inspector** (tên menu tùy phiên bản), kiểm tra:

- Query sau khi Grafana nội suy variables/macros, nếu trình kiểm tra cung cấp.
- Query type **instant/range** và format/kết quả trả về.
- Thời gian bắt đầu/kết thúc, query interval, max data points.
- Data source UID, ref ID như `A`, `B` và mã lỗi từ backend.

Nếu Explore có series nhưng panel thiếu, nguyên nhân có thể nằm ở **query context**, chứ chưa phải kiểu dữ liệu.

### Bước 3 — Xem data frames trong Inspect → Data

Chọn **Inspect → Data** (tùy phiên bản có các tùy chọn xem trước/sau transformations). Ghi nhận:

1. Frame có bao nhiêu **hàng** và **fields**?
2. Field thời gian nào có type thực sự là **time**?
3. Field giá trị có type **number** hay **string**?
4. Labels được gắn vào field hay đã chuyển thành cột?
5. Có hàng `null`, series thiếu hoặc cột bị đổi tên?
6. Có bao nhiêu frames — một hay nhiều? Query `A` và `B` có dữ liệu cùng khóa không?

**Table là công cụ quan sát rất hữu ích**, nhưng Table hiển thị số dưới dạng text không chứng minh field đã chuyển thành number.

### Bước 4 — Tách transformation gây mất field

Nếu panel dùng:

```text
Query A + Query B
    → Labels to fields
    → Join by field
    → Organize fields
    → Convert field type
    → Visualization
```

Hãy xem kết quả sau từng bước hoặc tạm vô hiệu hóa các transformations lần lượt. Ví dụ:

- Sau **Labels to fields**, nhãn `service` có được đưa thành cột chưa?
- Sau **Join by field**, dữ liệu có bị mất vì time hoặc service không khớp?
- Sau **Organize fields**, trường numeric cần thiết có bị ẩn không?
- Sau **Convert field type**, giá trị nào không parse được và thành null?

Không nên thêm một phép **Reduce** chỉ để buộc Stat xuất hiện nếu còn chưa hiểu chuỗi dữ liệu ban đầu.

### Bước 5 — Kiểm tra field options và visualization

Nếu dữ liệu đã có time và number đúng, xem:

- Visualization có đang dùng đúng fields không?
- Field overrides có ẩn series hoặc đổi đơn vị không?
- Trục thời gian, min/max, reduction và value mapping đã phù hợp chưa?
- Đơn vị của giá trị gốc là giây, millisecond, 0–1 hay 0–100?
- Quy tắc hiển thị null có che đoạn mất dữ liệu không?

### Bước 6 — Đối chiếu sau sửa bằng kịch bản có thể lặp lại

Chạy cùng time range/query trước và sau, ghi số hàng/series, kiểu fields và một vài giá trị được đối chiếu. Nếu dùng dashboard trong xử lý sự cố, kiểm tra với **quyền của người vận hành thực tế**; các lỗi data source hoặc phân quyền cũng có thể biểu hiện dưới dạng panel trống.

## 5. Ví dụ 1: số được trả về dưới dạng string

Giả sử một data source tương thích SQL trả bảng:

| time | service | request_count |
|---|---|---|
| 10:00 | checkout | `"120"` |
| 10:01 | checkout | `"135"` |
| 10:02 | checkout | `"142"` |

Cột `request_count` có vẻ là số, nhưng response khai báo type **string**. Time series hoặc các phép thống kê số có thể không sử dụng được field này theo cách mong muốn.

### Cách xác nhận

Trong Inspect → Data, xem field `request_count`. Không dựa vào việc Table hiển thị chuỗi `"120"` giống một con số: một số giao diện loại bỏ dấu ngoặc kép lúc trình bày.

### Cách khắc phục

Ưu tiên sửa **từ truy vấn hoặc backend** để giá trị là kiểu số ngay từ nguồn. Với SQL phù hợp, ví dụ khái niệm:

```sql
SELECT
  event_time AS time,
  service,
  CAST(request_count AS DOUBLE PRECISION) AS request_count
FROM service_metrics
ORDER BY event_time;
```

Tên kiểu trong `CAST` có thể khác theo hệ quản trị cơ sở dữ liệu; cần điều chỉnh theo dialect và schema thật. Khi chưa sửa được query/backend, có thể cân nhắc **Convert field type → Numeric** trong Grafana nếu dữ liệu có quy tắc chuyển đổi rõ ràng.

**Không chuyển đổi mù quáng:** chuỗi `"1,250"` có thể dùng dấu phẩy làm dấu phân cách hàng nghìn hoặc dấu thập phân tùy locale; `"N/A"` không phải số; `"123 ms"` là chuỗi có đơn vị. Hãy làm sạch/chuẩn hóa tại nguồn hoặc xác định chính xác cách parse và cách xử lý giá trị không hợp lệ trước khi convert.

### Vì sao Table vẫn hiển thị đúng?

Table có thể hiển thị text; Gauge và nhiều phép reduction số cần kiểu number. **Panel “có hàng” không đồng nghĩa “có dữ liệu số dùng được”.**

## 6. Ví dụ 2: timestamp là text hoặc sai đơn vị

Giả sử backend trả:

| ts | latency_seconds |
|---|---:|
| `"2026-12-08T03:00:00Z"` | 0,120 |
| `"2026-12-08T03:01:00Z"` | 0,150 |

Trường `ts` nhìn giống ISO timestamp nhưng vẫn có thể là **string**. Time series cần trục thời gian được nhận diện chính xác.

### Hướng khắc phục

- Ưu tiên trả timestamp dưới dạng **time** bằng cách cấu hình query/plugin phù hợp.
- Nếu nguồn không hỗ trợ, dùng **Convert field type → Time** với định dạng ngày giờ xác định, sau đó xem lại các giá trị được parse.
- Kiểm tra **múi giờ**: `Z` biểu thị UTC; một chuỗi không có timezone có thể bị diễn giải khác tùy nguồn/cách parse.
- Với Unix timestamp dạng số, phải biết số gốc tính bằng **giây** hay **milli giây**. Sai đơn vị có thể đẩy dữ liệu sang năm không đúng hoặc cách xa time range; xử lý quy đổi phù hợp với khả năng parser.

Ví dụ:

| Giá trị | Cách hiểu đúng |
|---|---|
| `1765162800` | Unix timestamp tính bằng **giây** |
| `1765162800000` | Cùng thời điểm dưới dạng **milli giây** |

Đây là ví dụ về khác biệt đơn vị 1.000 lần; luôn đối chiếu với timestamp nguồn thực tế thay vì dùng độ dài chữ số làm quy tắc duy nhất.

**Lưu ý:** đổi timezone chỉ làm thay cách diễn giải/hiển thị thời điểm; không nên “đẩy” timestamp sang một giờ khác để che việc parse sai.

## 7. Ví dụ 3: Prometheus trả series đúng nhưng panel không có cấu trúc mong muốn

Giả sử ứng dụng có metric counter `http_server_requests_total` và labels `service`, `status`.

### 7.1. Một đường tổng hay nhiều đường theo service?

Query A:

```promql
sum(
  rate(http_server_requests_total[$__rate_interval])
)
```

Query này trả **một chuỗi tổng hợp** theo thời gian. Nếu panel cần phân biệt từng dịch vụ, không còn nhãn `service` để tách các đường.

Query B:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Query B giữ một chuỗi cho mỗi giá trị label `service`. Dữ liệu có thể được đưa vào một hoặc nhiều frames tùy plugin/format, nhưng Time series có thể dùng labels để tạo legend và phân biệt đường.

**Không thể dùng Labels to fields để khôi phục service đã bị `sum()` loại khỏi kết quả.** Khi dữ liệu mất danh tính ngay trong query, phải sửa query.

### 7.2. Instant query thiếu chuỗi thời gian

Ví dụ một query Prometheus **Instant** trả một giá trị ở thời điểm đánh giá, phù hợp với Stat hoặc Table, nhưng Time series cần các điểm theo khoảng thời gian để thể hiện xu hướng. Nếu mục tiêu là “tỷ lệ lỗi trong 1 giờ qua biến đổi thế nào”, hãy dùng **Range query** với time range phù hợp.

Truy vấn tỷ lệ 5xx minh họa:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Query trả **tỷ lệ phần trăm** nếu metric và nhãn thực sự tương ứng với định nghĩa tổng yêu cầu và 5xx. Cần đặt đúng unit cho giá trị 0–100, không dùng unit tỷ lệ 0–1. Query có thể thiếu dữ liệu khi mẫu số không có series hoặc traffic bằng 0; đó là vấn đề **ngữ nghĩa và dữ liệu**, không đơn thuần kiểu field.

### 7.3. Counter và rate đều là number nhưng không tương đương

`http_server_requests_total` là số tích lũy. `rate(http_server_requests_total[5m])` là tốc độ thay đổi trung bình theo giây trong cửa sổ 5 phút. Cả hai có thể hiển thị bằng Time series, nhưng chỉ một loại thích hợp để trả lời “bao nhiêu request/giây”.

Khi đánh giá panel, kiểm tra cả **field type** và **phép tính tạo ra field**.

## 8. Ví dụ 4: Loki log lines không phải chuỗi số

Một query log lines:

```logql
{service_name="checkout"} |= "timeout"
```

Kết quả có thể gồm timestamp, nội dung mỗi dòng và labels. Dữ liệu thích hợp để đọc trên **Logs visualization** hoặc Explore dạng log, không phải một chuỗi số request/giây.

Nếu muốn **số log timeout trong mỗi cửa sổ 5 phút**, cần query số:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Kết quả `count_over_time()` là **số dòng khớp trong cửa sổ**, có thể vẽ Time series theo thời gian. Nó không phải tốc độ log/giây. Nếu muốn tốc độ log/giây, dùng `rate()` trong LogQL:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

| Câu hỏi | Query/format phù hợp | Visualization phù hợp |
|---|---|---|
| “Log đã ghi thông báo gì?” | Log stream query với timestamp và line | Logs/Explore hoặc Table |
| “Số log timeout tăng lúc nào?” | LogQL metric query `count_over_time()` | Time series |
| “Tốc độ log timeout đang tăng?” | LogQL metric query `rate()` | Time series hoặc Stat với reduction |

Tên label `service_name` phải là label thật được Loki ingest. Nếu nguồn dùng `app` hoặc tên khác, query có thể trả *No data* dù cấu trúc đúng.

### Khi nào nên chuyển log text thành số?

Không nên chỉ trích một chuỗi bất kỳ rồi ép thành number. Ví dụ log `"HTTP 500"` chứa số 500 nhưng đó là **mã trạng thái**, không phải số request. Để vẽ tần suất lỗi, cần **đếm bản ghi theo điều kiện**; để vẽ latency, cần parse đúng field duration và đơn vị. Chuyển text sang number mà thiếu định nghĩa có thể tạo biểu đồ sai nhưng trông hợp lệ.

## 9. Ví dụ 5: Tempo trace waterfall không phải Time series số

Một trace là tập các spans có quan hệ cha–con, start time, duration, service, operation và attributes. Truy vấn Tempo bằng trace ID hoặc TraceQL, ví dụ:

```traceql
{ resource.service.name = "checkout" }
```

Kết quả tìm kiếm có thể trả traces phù hợp; mở một trace để xem span waterfall. Một trace cụ thể có thể mô tả:

```text
trace_id: 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout POST /pay    ─────────────────── 420 ms
  checkout validate   ───── 65 ms
  payment authorize        ─────────── 230 ms
    db query                  ─── 48 ms
```

**Trace view** là visualization phù hợp để hiểu quan hệ spans. Không thể mặc định đưa cấu trúc này vào Gauge/Time series để nhận một số đại diện, vì phải xác định **span nào, trường nào, cách tổng hợp nào** trước.

Nếu mục tiêu là xu hướng **p95 latency theo thời gian**, cần chuỗi metrics đã được instrument hoặc metrics sinh từ traces (span metrics) với query và data source thích hợp. Chỉ kết nối Tempo và có vài traces **không tự động** tạo metric p95.

Nếu mục tiêu là điều tra request lỗi, có thể giữ panel metrics Prometheus, dùng Loki tìm trace ID trong log, rồi mở Tempo trace bằng data link. Đây là **liên kết giữa các loại dữ liệu**, không phải yêu cầu ép tất cả về cùng một kiểu field.

## 10. Dạng long, wide và nhiều frames: dữ liệu đúng kiểu vẫn có thể sai dạng

Giả sử có số request/giây của hai service:

**Dạng long:**

| time | service | rps |
|---|---|---:|
| 10:00 | checkout | 25 |
| 10:00 | payment | 18 |
| 10:01 | checkout | 30 |
| 10:01 | payment | 19 |

**Dạng wide:**

| time | checkout_rps | payment_rps |
|---|---:|---:|
| 10:00 | 25 | 18 |
| 10:01 | 30 | 19 |

Cả hai đều có time và number, nhưng không phải mọi visualization xử lý chúng giống nhau. Với long, `service` là field phân nhóm; có thể cần **Partition by values** hoặc transformation tương đương để biểu diễn thành nhiều series. Với wide, có sẵn một numeric field cho mỗi service.

Prometheus còn có thể trả **nhiều frames độc lập**, mỗi frame gồm time + value và labels của series. Time series thường có thể vẽ nhiều frames mà không cần join.

### 10.1. Không join theo time khi timestamps không đồng nhất

Giả sử query A có điểm `10:00:00`, `10:00:15`; query B có `10:00:05`, `10:00:20`. **Join by field** trên time chính xác có thể không ghép được hàng nào dù hai series cùng phản ánh một khoảng thời gian.

Cần chọn cách xử lý theo mục tiêu:

- Tính phép tổng hợp/phép chia tại backend nếu khả thi.
- Đưa hai query về interval hoặc phương pháp resampling đã được thống nhất.
- Chỉ fill/interpolate khi ngữ nghĩa phép đo cho phép.
- Với bảng theo dịch vụ, cân nhắc **instant queries** hoặc reduction thống nhất rồi join theo khóa `service`, tránh ghép theo mốc thời gian không tương thích.

**Không tự fill 0** chỉ để Table trông đầy đủ: một điểm chưa được đo không phải bằng chứng rằng giá trị thực bằng 0.

### 10.2. Transformation có thể tự tạo ra sai kiểu

Các lỗi thường gặp:

- **Organize fields** ẩn field số hoặc time cần cho panel.
- **Convert field type** chuyển số thành text, hoặc parse chuỗi thất bại.
- **Reduce** biến nhiều điểm thời gian thành một giá trị, khiến xu hướng biến mất.
- **Labels to fields** thay đổi shape làm visualization chọn nhầm field.
- **Join by field** làm rỗng kết quả vì khóa join không trùng.
- **Add field from calculation** tạo tỷ lệ trên các field sai đơn vị hoặc thiếu mẫu số.

Vì transformations được áp dụng theo thứ tự, cách chẩn đoán tốt là **xem data frame sau từng transformation** rồi mới kết luận panel không hỗ trợ dữ liệu.

## 11. Lựa chọn cách sửa: sửa query, chuyển kiểu hay đổi visualization?

Có ba nhóm cách khắc phục, và mỗi nhóm phù hợp với một nguyên nhân khác nhau.

| Tình huống | Ưu tiên | Vì sao? |
|---|---|---|
| Dữ liệu trả về là text nhưng thực chất chứa số đo chuẩn hóa | Sửa schema/query để trả **number**, hoặc convert có kiểm chứng | Chuyển đúng kiểu giúp thống kê và vẽ |
| Timestamp là string | Trả **time** đúng từ plugin/query, hoặc parse time an toàn | Time series cần time có nghĩa |
| Query trả logs nhưng yêu cầu xem số lỗi theo thời gian | Viết **LogQL metric query** tổng hợp logs | Chuyển đổi ngữ nghĩa, không chỉ type |
| Query trả trace nhưng muốn xem quan hệ spans | Chọn **Trace view** | Giữ cấu trúc phân cấp của trace |
| Cần latency p95 từ traces | Dùng metrics/derived metrics hợp lệ | Không thể suy ra p95 từ vài spans rời rạc |
| Panel có nhiều series nhưng mất tên service | Giữ label tại query, sửa display name | Labels có thể đã bị gộp ở backend |
| Stat hiện không đúng “giá trị hiện tại” | Kiểm tra **Instant vs Range** và reduction | Số cuối/trung bình/max có ngữ nghĩa khác nhau |
| Join tạo null/mất hàng | Sửa khóa/interval/join strategy | Không phải lỗi string hay number đơn thuần |
| Người dùng cần đọc sự kiện chi tiết | Chọn **Table/Logs** | Không phải dữ liệu nào cũng cần đồ thị |
| Đã đúng type và shape nhưng đơn vị hiển thị sai | Sửa **field unit/override** | Không cần biến đổi dữ liệu gốc |

### 11.1. Quy tắc ưu tiên

1. **Sửa tại nguồn/query** khi vấn đề là tính đúng, đơn vị, phân nhóm hoặc logic tổng hợp.
2. **Dùng transformation** khi dữ liệu đúng nhưng chỉ cần tái cấu trúc cho panel, ví dụ đổi tên field, đưa labels thành cột, reduction có định nghĩa rõ.
3. **Đổi visualization** khi loại dữ liệu và quyết định người dùng cần phù hợp hơn với panel khác.
4. **Sửa field options** khi dữ liệu và shape đã đúng, chỉ còn cách diễn giải, đơn vị hoặc hiển thị.

Hãy tránh sửa nhiều lớp cùng lúc, vì có thể biến một lỗi dễ hiểu thành một cấu hình phức tạp nhưng khó kiểm chứng.

## 12. Tình huống điều tra sự cố: panel “không có dữ liệu” sau một lần đổi query

Nhóm vận hành có dashboard `Checkout Operations`. Trước đây panel Time series hiển thị số log lỗi theo phút từ Loki. Sau khi người xây dashboard đổi query để xem nội dung log, panel biến mất.

**Query cũ:**

```logql
sum(
  count_over_time(
    {service_name="checkout"} |= "error" [1m]
  )
)
```

Query cũ trả chuỗi số đếm log lỗi trong cửa sổ 1 phút. Đây là dữ liệu phù hợp với Time series.

**Query mới:**

```logql
{service_name="checkout"} |= "error"
```

Query mới trả các log lines, giúp đọc thông báo lỗi. Nếu vẫn giữ panel Time series cùng cách cấu hình cũ, dữ liệu đầu ra không còn chuỗi số như trước.

### Quy trình khắc phục

1. Mở Explore với Loki, chạy cả hai query trên cùng time range và đối chiếu **loại kết quả**.
2. Kiểm tra Inspect → Data của panel cũ để xem field số/timestamp có còn không.
3. Xác định mục tiêu: người trực cần **xem xu hướng số lỗi** hay **đọc từng log**?
4. Nếu cần xu hướng, đưa panel Time series trở lại query metric. Nếu cần đọc logs, tạo Logs panel hoặc liên kết đến Explore với query log lines.
5. Nếu cần cả hai, giữ **hai panel hoặc một panel + drill-down link**: Time series để thấy thời điểm tăng, Logs để xem nguyên nhân.
6. Thử bằng các khoảng thời gian có và không có logs, và bằng tài khoản có quyền xem Loki.

**Kết luận từ tình huống:** cùng data source, cùng nhãn và cùng thời gian nhưng **đổi dạng kết quả truy vấn** sẽ thay những field mà visualization nhận được. Việc panel trống có thể là dấu hiệu query đã được đổi đúng với mục tiêu khác; cần điều chỉnh thiết kế theo kết quả mong muốn.

## 13. Bài thực hành: cố ý tạo mismatch rồi sửa

**Điều kiện:** có quyền xem/tạo panel trong Grafana và data source Prometheus hoạt động. Phần Loki/Tempo là mở rộng khi môi trường có dữ liệu thực. Không cần tạo thêm file cấu hình.

### Phần A — Xác nhận dữ liệu time + number

1. Vào Explore, chọn Prometheus và chạy:
   
   ```promql
   vector(1)
   ```

   Xem giá trị trả về. Đây là kiểm tra khả năng query, chưa phải chuỗi thời gian thực.
2. Nếu có metric `up`, chạy range query:
   
   ```promql
   up
   ```

   Chọn khoảng thời gian có scrape targets và xem các chuỗi theo nhãn.
3. Tạo Time series panel với `up`, xác định field time, field number và series labels trong Inspect → Data.
4. Chuyển sang Stat rồi thay đổi reduction như *Last* và *Mean*. Ghi lại vì sao con số tóm tắt thay đổi.
5. Thử chế độ Instant/Range phù hợp và quan sát số điểm thời gian trước/sau; ghi rõ query mode.

**Bằng chứng cần lưu:** tên data source, query, time range, số series, kiểu field và giá trị được đối chiếu. Nếu không có metric `up`, ghi nguyên nhân và thay bằng một metric thực khác.

### Phần B — Cố ý làm mất phân nhóm

1. Chọn một counter thật có label service hoặc một nhãn phân nhóm khác.
2. Truy vấn `sum by (service) (rate(...[5m]))` có giữ nhãn nếu metric và label tương ứng tồn tại.
3. Thay bằng `sum(rate(...[5m]))` và quan sát số series/labels.
4. Kiểm tra liệu **Labels to fields** có lấy lại tên service sau khi `sum()` đã gộp không.
5. Quay lại query giữ nhãn và xác minh legend.

Ký hiệu `...` ở bước 2–3 là **chỗ thay bằng metric thực**, không phải PromQL chạy nguyên văn.

### Phần C — Thử hai loại dữ liệu Loki

Nếu Loki đã có stream log:

1. Chạy log query `{service_name="checkout"} |= "error"`, hoặc thay bằng label thực.
2. Xem timestamp, nội dung log và labels.
3. Chạy metric query `sum(count_over_time({service_name="checkout"} |= "error" [5m]))`.
4. So sánh fields và thử Logs visualization so với Time series.
5. Giải thích vì sao query thứ hai có số để vẽ, query thứ nhất phù hợp để đọc dòng log.

### Phần D — Kiểm tra transformation

1. Với một panel có nhiều frames/series, mở tab **Transformations**.
2. Chọn transformation phù hợp để đổi tên field, chuyển labels thành cột hoặc Reduce.
3. Xem kết quả từng bước trong Inspect → Data.
4. Cố ý ẩn field số (trong môi trường thử) rồi quan sát biểu đồ; hoàn tác.
5. Nếu có query khác cần join, kiểm tra khóa ghép, kiểu khóa và các hàng `null`.

### Phần E — Mở trace

Nếu Tempo có trace ID đang tồn tại:

1. Mở trace đó trong Explore hoặc trace view.
2. Đọc tên span, duration và quan hệ cha–con.
3. Giải thích vì sao dữ liệu này không thể tự biến thành p95 latency cho toàn dịch vụ.
4. Nếu có metrics độ trễ trong Prometheus, mở Time series của metrics và liên kết sang trace bằng trace ID/exemplar nếu hạ tầng hỗ trợ.

### Bảng tự nghiệm thu

| Tiêu chí | Đạt khi |
|---|---|
| **AC-01** | Nhận diện đúng field type **time** và **number** của ít nhất một kết quả metric |
| **AC-02** | Giải thích bằng dữ liệu thực sự khác nhau giữa *Instant* và *Range*, hoặc giữa hai reductions |
| **AC-03** | Phát hiện nhãn phân nhóm biến mất sau aggregation và sửa bằng query phù hợp |
| **AC-04** | Phân biệt được log lines và LogQL metric query; chọn đúng Logs/Time series |
| **AC-05** | Xác định đúng transformation làm mất field/hàng và khôi phục được dữ liệu |
| **AC-06** | Phân biệt số 0, giá trị null, *No data* và query error trong tình huống thử |
| **AC-07** | Giải thích được khi nào phải dùng Trace view thay vì panel chuỗi số |

## 14. Checklist xử lý nhanh khi một visualization không hiện dữ liệu

- [ ] Xác nhận **data source**, truy vấn thực và time range; query có trả dữ liệu không?
- [ ] Xem **Query inspector** để tìm lỗi từ backend, macro/variable và kiểu Instant/Range.
- [ ] Trong **Inspect → Data**, xác định field nào thực sự là **time**, field nào là **number**, field nào là **string/boolean**.
- [ ] Kiểm tra panel cần **trục thời gian, một giá trị số, danh mục hay cấu trúc trace/log**.
- [ ] Kiểm tra **số frames**, nhãn series và field bị mất sau aggregation.
- [ ] Tắt lần lượt **transformations** để nhận ra bước gây mất/đổi field.
- [ ] Kiểm tra **timestamp, timezone, unit, null, join key và reduction** trước khi đổi màu/ngưỡng.
- [ ] Nếu cần chuyển string → number/time, xác nhận **mọi giá trị mẫu có thể parse** và không sai đơn vị.
- [ ] Nếu query trả logs/traces, chọn panel thích hợp hoặc query tổng hợp có ngữ nghĩa rõ.
- [ ] Xác minh lại bằng **dữ liệu bình thường lẫn tình huống không có dữ liệu**; không thay *No data* bằng 0 nếu chưa có quy tắc nghiệp vụ.

## 15. Câu hỏi tự kiểm tra

1. Vì sao một cột chứa chuỗi `"42"` chưa chắc dùng được làm giá trị của Gauge?
2. Một Time series có trường `timestamp` nhưng không hiển thị đường: bạn sẽ kiểm tra field type và query mode theo thứ tự nào?
3. Vì sao query log line và query `count_over_time()` cùng đọc Loki nhưng phù hợp với hai visualization khác nhau?
4. Khi Prometheus dùng `sum()` thay cho `sum by(service)`, transformation có khôi phục danh tính service đã mất không?
5. Vì sao đưa `null` hoặc giá trị không xác định về 0 có thể khiến dashboard báo “khỏe” sai?
6. Khi Stat hiển thị Mean khác Last, đó có phải lỗi kiểu dữ liệu không?
7. Một Tempo trace chứa nhiều spans có phải đầu vào trực tiếp cho Time series p95 latency không? Cần dữ liệu gì thêm?
8. Nếu Explore đúng nhưng panel sai sau khi thêm Join by field, nên kiểm tra gì ở frames và khóa ghép?
9. Sự khác nhau giữa **đổi type**, **đổi shape**, **đổi visualization** và **đổi ngữ nghĩa truy vấn** là gì?

## Ghi nhớ

Để một panel Grafana hiển thị đúng, **truy vấn phải trả dữ liệu có ý nghĩa, data frame phải chứa kiểu field và cấu trúc phù hợp, transformations không làm hỏng fields, và visualization phải khớp với câu hỏi người dùng cần trả lời**. Số trong string không tự là number; timestamp dạng text không tự là time; log lines không phải metric; trace không phải Time series thống kê.

Khi gặp panel trống hoặc giá trị bất thường, lần theo chuỗi **backend → query → data frame → transformations → field options → visualization**. Cách kiểm tra có hệ thống sẽ giúp phát hiện lỗi chính xác mà không che đi khoảng trống quan sát trong quá trình điều tra sự cố.
