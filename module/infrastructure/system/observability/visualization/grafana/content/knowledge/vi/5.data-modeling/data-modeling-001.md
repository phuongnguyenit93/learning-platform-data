# Khung dữ liệu (data frame) là cầu nối giữa truy vấn và trực quan hóa

Một truy vấn PromQL có thể trả về nhiều chuỗi thời gian, một truy vấn LogQL có thể trả về các dòng log, còn Tempo có thể trả về cấu trúc trace với nhiều spans. Tuy nhiên, các panel Grafana vẫn cần một cách chung để **nhận, nhận diện và xử lý dữ liệu** trước khi hiển thị. Trong Grafana, **data frame** là mô hình dữ liệu trung gian quan trọng để giải quyết vấn đề đó.

Bài học thuộc chương **Mô hình dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**: thiết kế dashboard để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Hiểu data frame giúp người học sử dụng **Explore, panels, variables, transformations, field options, liên kết tín hiệu, phân quyền và provisioning** một cách có chủ đích khi phân tích sự cố hệ thống.

Đến cuối bài, người học cần có khả năng:

1. Nhận ra sự khác biệt giữa dữ liệu gốc tại backend, **kết quả truy vấn**, **data frame** và **hình ảnh trên panel**.
2. Đọc các khái niệm *frame, field, value, type, labels, metadata, configuration* và biết dữ liệu cần có dạng nào để hiển thị.
3. Giải thích vì sao cùng một kết quả truy vấn có thể được thể hiện bằng Time series, Stat hoặc Table với ý nghĩa khác nhau.
4. Chọn transformations phù hợp, tránh ghép nhầm dữ liệu hay diễn giải *No data* thành số 0.
5. Dùng **Explore, Query inspector và Inspect → Data** để tìm xem dữ liệu đã sai ở lớp nào.

## 1. Vì sao Grafana cần một mô hình dữ liệu trung gian?

Hãy xét một dashboard trực vận hành hiển thị:

- Số request/giây và độ trễ p95 từ **Prometheus**.
- Dòng log chứa `timeout` từ **Loki**.
- Các spans của một request lỗi từ **Tempo**.

Mỗi backend có ngôn ngữ và định dạng phản hồi riêng. Prometheus có instant vector, range vector và dữ liệu mẫu với timestamps; Loki có streams, labels, log lines hoặc kết quả thống kê; Tempo có traces, spans và attributes. Nếu mỗi panel phải tự hiểu mọi chi tiết API của từng backend, việc phát triển và tái sử dụng visualization sẽ rất khó.

Grafana dùng **data source plugin** để chuyển kết quả mà nó hỗ trợ sang một mô hình dữ liệu thống nhất cho các chức năng chung. Các **data frames** đóng vai trò giao diện dữ liệu giữa phần truy vấn và nhiều phần của hệ thống hiển thị.

```mermaid
flowchart LR
    U["Người dùng chọn time range, variables"] --> Q["Panel queries"]
    Q --> DS["Data source plugin"]
    P[("Prometheus")] --> DS
    L[("Loki")] --> DS
    T[("Tempo")] --> DS
    DS --> F["Data frames: fields, values, labels, metadata"]
    F --> X["Transformations (nếu có)"]
    X --> V["Visualization + field options"]
    V --> UI["Time series / Stat / Table / Logs / Trace"]
    UI --> U
```

Sơ đồ thể hiện **luồng logic** phổ biến; việc thực thi có thể khác nhau theo plugin, chế độ truy vấn và loại panel. Một số data source xử lý kết quả từ phía server, một số thao tác xảy ra ở frontend; các kết quả trace có thể đi qua cấu trúc/hiển thị chuyên biệt. Điểm cốt lõi là **panel nhận dữ liệu có cấu trúc, không tự truy vấn và diễn giải trực tiếp toàn bộ định dạng lưu trữ của backend**.

Cần phân biệt:

| Lớp | Trách nhiệm | Ví dụ |
|---|---|---|
| **Nguồn gốc tín hiệu** | Ứng dụng/exporter/SDK tạo metrics, logs, spans | Counter `http_requests_total` tăng khi nhận request |
| **Backend** | Nhận/lưu tín hiệu, thực thi query theo ngôn ngữ chuyên biệt | Prometheus tính `rate()` và `sum by()` |
| **Data source/plugin** | Gửi query với context và chuyển kết quả cho Grafana | Chuyển các mẫu thời gian thành field Time và Value |
| **Data frame** | Đại diện cho tập dữ liệu có kiểu và metadata | Một field thời gian, một field số và labels của chuỗi |
| **Transformation** | Biến đổi dữ liệu đã trả về cho nhu cầu hiển thị | Đổi tên field, ghép theo thời gian, Reduce |
| **Visualization** | Quyết định cách đọc và vẽ field | Time series đặt Time trên trục X, Value trên trục Y |

**Data frame không làm thay nhiệm vụ của truy vấn.** Nếu cần tính tỷ lệ lỗi theo cách chuẩn xác từ counter, phần tính toán có ý nghĩa thống kê vẫn nên được thực hiện bằng PromQL/LogQL phù hợp ở backend khi khả thi. Data frame chủ yếu làm cho kết quả dễ xử lý và hiển thị trong Grafana.

## 2. Data frame là gì?

Có thể hình dung một **data frame** như một bảng có **các cột được khai báo kiểu dữ liệu**. Trong Grafana, mỗi cột gọi là **field**; các giá trị trong một field đi thành một dãy theo thứ tự hàng.

Ví dụ kết quả request/giây của dịch vụ `checkout`:

| Time (UTC) | Value |
|---|---:|
| 10:00:00 | 24,0 |
| 10:01:00 | 28,5 |
| 10:02:00 | 26,2 |

Khung dữ liệu trên có:

- Một **field** `Time` kiểu thời gian.
- Một **field** `Value` kiểu số.
- Ba hàng dữ liệu, mỗi field có ba giá trị.
- Có thể có **labels** như `service=checkout` được gắn vào field số thay vì được tạo thành cột `service`.

### 2.1. Các thành phần cần đọc

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Frame** | Một tập field đại diện cho một tập dữ liệu logic | Frame chứa Time và request rate |
| **Field name** | Tên kỹ thuật/tên hiển thị ban đầu của field | `Time`, `Value`, `status` |
| **Field type** | Kiểu dữ liệu để Grafana biết có thể làm gì với giá trị | `time`, `number`, `string`, `boolean` |
| **Field values** | Dãy giá trị của field, tương ứng từng hàng | `[24, 28.5, 26.2]` |
| **Field labels** | Metadata định danh series/field | `service="checkout"`, `instance="a"` |
| **Field config** | Gợi ý/tùy chọn hiển thị như đơn vị, ngưỡng, tên, mappings | Unit `req/s`, threshold |
| **Frame metadata** | Thông tin bổ sung từ plugin/kết quả truy vấn | Thông tin chủ đề/trạng thái/kiểu kết quả tùy nguồn |
| **Ref ID** | Nhãn tham chiếu query trong panel | Query `A`, `B` |

Trong cùng một frame, các field phải có **số lượng giá trị tương ứng nhau theo hàng**. Giá trị thiếu có thể được biểu diễn bằng `null`, tùy dữ liệu và kiểu frame. Một lần truy vấn hoặc một panel **có thể trả về nhiều frames**, không chỉ một bảng duy nhất.

Các kiểu field phổ biến gồm số, chuỗi, boolean, thời gian và các kiểu bổ sung cho dữ liệu đặc thù. Không phải mọi visualization đều hiểu mọi kiểu field; panel có thể yêu cầu field thời gian hoặc số để dựng biểu đồ.

### 2.2. Dạng JSON khái niệm

Đây là **biểu diễn minh họa cấu trúc logic**, không phải hợp đồng JSON chính xác để gửi vào API Grafana:

```json
{
  "name": "checkout_request_rate",
  "fields": [
    {
      "name": "Time",
      "type": "time",
      "values": [
        "2026-12-08T10:00:00Z",
        "2026-12-08T10:01:00Z",
        "2026-12-08T10:02:00Z"
      ]
    },
    {
      "name": "Value",
      "type": "number",
      "labels": {
        "service": "checkout"
      },
      "values": [24.0, 28.5, 26.2]
    }
  ]
}
```

Từ ví dụ có thể thấy: **tên series hiển thị** có thể lấy từ field name, labels hoặc cấu hình display name của panel. Dù Table có thể dựng thành cột `service` sau transformation, trong mô hình ban đầu `service` chỉ là **metadata gắn với field Value**, không mặc định là một field độc lập.

### 2.3. Các nhầm lẫn phổ biến

- **Frame ≠ panel:** một panel có thể nhận nhiều frames từ một hoặc nhiều query.
- **Field ≠ label:** field là dãy giá trị có kiểu; label mô tả field/series và được sử dụng để định danh.
- **Giá trị gốc ≠ giá trị hiển thị:** `0.125` có thể hiển thị thành `12.5%` nếu query/field option có ngữ nghĩa tỷ lệ 0–1 và unit phù hợp; chọn sai unit dễ dẫn đến hiểu lầm.
- **Đổi display name ≠ đổi dữ liệu ở Prometheus:** tên hiển thị thay đổi cách người dùng đọc panel; không ghi ngược về backend.
- **Nhiều frames ≠ nhiều data sources:** một query Prometheus có thể tạo nhiều frames cho nhiều series; một panel cũng có thể kết hợp query từ nhiều nguồn.

## 3. Từ Prometheus range query đến frames cho Time series

Giả sử Prometheus có counter `http_server_requests_total` với các nhãn `service` và `status`. Người dùng muốn xem request/giây theo hai dịch vụ `checkout` và `payment`.

Một query PromQL minh họa:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

Khi query chạy trong Grafana, macro `$__rate_interval` được Grafana thay bằng khoảng thời gian phù hợp. Sau khi Prometheus tính `rate()` và gom theo `service`, query có thể trả các chuỗi như sau:

| Time (UTC) | checkout (req/s) | payment (req/s) |
|---|---:|---:|
| 10:00 | 24,0 | 18,0 |
| 10:01 | 28,5 | 19,2 |
| 10:02 | 26,2 | 20,1 |

Bảng này là **dạng minh họa dễ đọc**, không bắt buộc plugin phải trả về đúng một frame có ba field. Tùy format và plugin, Grafana có thể nhận một frame cho mỗi chuỗi, chẳng hạn:

- Frame A: field `Time`; field `Value` kiểu số gắn labels `service=checkout`.
- Frame B: field `Time`; field `Value` kiểu số gắn labels `service=payment`.

Time series visualization sử dụng field thời gian và các field số để dựng hai đường tương ứng. Legend có thể sử dụng nhãn `service` để đặt tên đường.

### 3.1. Vì sao giữ nhãn là quan trọng?

Nếu viết:

```promql
sum(
  rate(
    http_server_requests_total{
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

câu truy vấn gom tất cả series thành **một** giá trị tổng cho mỗi thời điểm; nhãn `service` không còn dùng để phân biệt đường sau phép `sum()`. Khi ấy data frame không thể tự biết phải tách lại `checkout` và `payment` từ tổng đã gộp.

**Nguyên tắc:** quyết định cấp độ phân tích bằng cách giữ hay bỏ labels **trong query** trước, rồi mới định dạng các field bằng Grafana.

### 3.2. Instant query và range query khác nhau thế nào?

- **Range query** tính giá trị ở nhiều thời điểm trong một khoảng và phù hợp với biểu đồ xu hướng.
- **Instant query** đánh giá biểu thức tại một thời điểm; phù hợp với những trường hợp cần giá trị hiện thời, mặc dù cách panel tiếp tục xử lý còn tùy query type và visualization.
- **Stat panel** có thể nhận một chuỗi thời gian và chọn phép reduction như *Last*, *Last not null*, *Mean*, *Max* để lấy một số tóm tắt. Giá trị Stat khác nhau theo phép reduction dù nguồn frame như nhau.

Ví dụ, chuỗi `[24.0, 28.5, 26.2]` có giá trị cuối là **26,2 req/s**, trung bình của ba điểm là **26,23 req/s** (làm tròn hai chữ số). Cần nói rõ Stat dùng phép reduction nào; không thể gọi giá trị trung bình của ba mẫu là “lưu lượng hiện tại” nếu người dùng cần giá trị cuối.

## 4. Dạng long, wide và nhiều frames

Một kết quả dạng chuỗi thời gian có thể được biểu diễn theo nhiều cách. Hiểu sự khác biệt giúp chọn đúng transformation và tránh ghép nhầm.

### 4.1. Dạng wide

Mỗi chuỗi thường là một cột số, chia sẻ trục thời gian:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 24,0 | 18,0 |
| 10:01 | 28,5 | 19,2 |
| 10:02 | 26,2 | 20,1 |

Với dạng này, Time series có thể vẽ từng field số thành một đường. Nếu hai chuỗi lấy mẫu vào những thời điểm không trùng nhau, thao tác căn chỉnh có thể sinh `null` tại các ô thiếu.

### 4.2. Dạng long

Thay vì mỗi service là một cột, mỗi hàng mang danh tính service:

| Time | service | request_rate |
|---|---|---:|
| 10:00 | checkout | 24,0 |
| 10:00 | payment | 18,0 |
| 10:01 | checkout | 28,5 |
| 10:01 | payment | 19,2 |

Dạng long phù hợp cho Table và một số thao tác nhóm/biến đổi. Nếu visualization cần nhiều chuỗi, có thể dùng các cơ chế chuyển dữ liệu/partition hoặc pivot được hỗ trợ để tách series theo service.

### 4.3. Nhiều frames độc lập

Một query có thể trả:

- Frame `checkout`: Time và Value.
- Frame `payment`: Time và Value.

Không có nghĩa hai frames phải được nối thủ công trước khi vẽ. Nhiều visualization hỗ trợ nhiều series/frames trực tiếp. Chỉ dùng **Join by field, Merge, Labels to fields** hoặc transformation tương tự khi có mục tiêu cụ thể, vì việc join sai khóa sẽ thay đổi tập hàng và tạo giá trị thiếu.

### 4.4. Khi nào cần chuyển định dạng?

| Mục đích | Dạng thường hữu ích | Lưu ý |
|---|---|---|
| Xem xu hướng nhiều chuỗi | Time + các field số; có thể nhiều frames | Cần biết labels/legend để phân biệt |
| Bảng so sánh từng service | Mỗi service là một hàng, có các chỉ số theo cột | Cần thống nhất khóa ghép theo service |
| Stat cho mỗi service | Một giá trị đã reduction cho mỗi series | Chọn phép giảm phù hợp |
| Bảng sự kiện/log | Time + nội dung + thuộc tính/nhãn | Nội dung không phải chuỗi số để vẽ trực tiếp |
| Tính toán giữa hai query | Khóa dịch vụ, thời gian và đơn vị tương thích | Tránh ghép hai series có timestamp khác nhau một cách tùy ý |

Dạng wide, long hay nhiều frames là **cách biểu diễn kết quả**, không tự quyết định độ chính xác của phép tính ở backend.

## 5. Logs và traces đi qua mô hình dữ liệu như thế nào?

Data frame đặc biệt hữu ích vì dashboard có thể hiển thị cả dữ liệu không phải metric. Tuy nhiên, không nên ép mọi tín hiệu thành một bảng hai cột Time–Value.

### 5.1. Loki: dòng log khác với chuỗi đếm log

Query logs:

```logql
{service_name="checkout"} |= "timeout"
```

Kết quả phục vụ Logs visualization có thể chứa thời gian, nội dung log, nhãn và metadata liên quan. Minh họa:

| Time (UTC) | Line | service_name | level |
|---|---|---|---|
| 10:01:10 | `payment gateway timeout` | checkout | error |
| 10:01:13 | `retry attempt timed out` | checkout | warn |

Đây là **bảng giải thích**, không khẳng định Loki plugin luôn tạo các cột `service_name` và `level` như ví dụ; chúng có thể là nhãn hoặc trường được parse từ nội dung log và chỉ thành field sau khi thao tác phù hợp.

Nếu muốn vẽ **số log lỗi theo thời gian**, cần LogQL dạng metric query, ví dụ:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Biểu thức này đếm số dòng khớp trong mỗi cửa sổ **5 phút**, theo service. Nó tạo chuỗi số theo thời gian; **không phải** số request/giây và không giống danh sách log line ban đầu. Nếu cần log/giây, có thể dùng `rate()` LogQL thay cho `count_over_time()` và ghi đơn vị đúng.

Data frame giúp panel đọc kết quả có kiểu, nhưng **ngữ nghĩa đếm dòng hay hiển thị log được quyết định từ query**.

### 5.2. Tempo: trace có cấu trúc chuyên biệt

Một trace gồm các spans theo quan hệ cha–con, thời điểm bắt đầu, thời lượng, tên operation, service và attributes. Ví dụ:

```text
Trace: 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout POST /pay       0 ms ───────────────────── 480 ms
  inventory reserve     20 ms ─── 75 ms
  payment authorize    100 ms ─────────────── 430 ms
    database query     160 ms ─── 210 ms
```

Grafana có trình hiển thị traces chuyên dụng để giữ được **cấu trúc spans và mối quan hệ**. Một số dữ liệu kết quả có thể đi qua các frames, loại frame đặc thù hoặc metadata của plugin; **không nên giả định** mọi trace query luôn có thể dùng như Time series hai field `Time` và `Value`.

Nếu muốn một Time series thể hiện thời lượng request hoặc số lượng spans theo thời gian, thông thường cần **metrics** phù hợp (ví dụ span metrics được tạo từ pipeline tracing) hoặc nguồn dữ liệu/biểu thức trả về chuỗi số. Việc có Tempo data source không tự động biến mọi trace thành metrics.

### 5.3. Liên kết tín hiệu và vai trò của labels/fields

Giả sử Prometheus dùng label `service="checkout"`, Loki dùng `service_name="checkout"`, còn trace dùng resource attribute `service.name="checkout"`. Đây là **ba cách đặt tên khác nhau**.

Để từ panel metric mở log và trace, cần các liên kết thích hợp:

- **Dashboard variables và data links:** truyền đúng giá trị service, environment, time range sang panel/Explore đích.
- **Loki derived fields:** trích `trace_id` từ log để mở trace cụ thể ở Tempo.
- **Tempo trace-to-logs/trace-to-metrics:** ánh xạ service name và các trường liên quan sang nhãn Loki/Prometheus.
- **Exemplars (nếu có):** một số điểm metric chứa trace ID có thể nối trực tiếp đến trace.

Data frames giúp Grafana nhận diện field và labels để trình bày/thiết lập links, nhưng **không tự suy ra** quan hệ giữa `service` và `service_name`, cũng không tự tạo trace ID nếu ứng dụng chưa phát sinh.

## 6. Transformations: thay đổi data frames sau truy vấn

**Transformation** là bước Grafana xử lý dữ liệu trả về để phù hợp visualization. Vị trí logic thường là:

```text
Backend query
  → Kết quả qua data source plugin
  → Một hoặc nhiều data frames
  → Transformations (theo thứ tự cấu hình)
  → Field options / visualization
  → Panel người dùng nhìn thấy
```

Thứ tự transformation có thể ảnh hưởng kết quả. Transformation trước xóa một field thì transformation sau không còn dùng được field đó. Các transformation của panel thường xử lý **dữ liệu đã trả về**, không thay đổi mẫu metric, log hoặc spans đang lưu ở backend.

### 6.1. Một số transformations thường gặp

| Transformation | Mục đích | Trường hợp áp dụng |
|---|---|---|
| **Organize fields by name** | Đổi tên, ẩn, sắp xếp field | Bảng có các cột khó đọc hoặc thừa |
| **Filter fields by name** | Giữ/bỏ field theo tên | Chỉ giữ Time và Value cần thiết |
| **Labels to fields** | Chuyển nhãn series thành field/cột để dùng trong bảng hoặc phép ghép | Làm rõ cột service từ labels |
| **Join by field** | Ghép frames theo khóa chung | Nối traffic và error rate theo cùng service |
| **Merge series/tables** | Gộp các frames có field/khóa tương thích | Kết hợp kết quả phục vụ Table |
| **Reduce** | Thu gọn chuỗi thành một hoặc vài giá trị thống kê | Tạo Stat, bảng tổng hợp theo service |
| **Add field from calculation** | Tạo field tính toán từ các field đã có | Tính tỷ lệ từ số lỗi và tổng request |
| **Convert field type** | Chuyển kiểu field nếu dữ liệu cho phép | Chuyển chuỗi số được parse thành number |
| **Partition by values** | Tách bảng thành series theo giá trị của field phân nhóm | Tách từng service từ dạng long |

Tên và tùy chọn chi tiết có thể thay đổi giữa các phiên bản Grafana. Không phải mọi transformation phù hợp với mọi bộ kết quả hoặc hỗ trợ nhiều frames theo cùng một cách; hãy xem **preview và kết quả sau từng bước** trước khi tiếp tục.

### 6.2. Ví dụ: ghép traffic và error rate thành bảng theo service

Giả sử hai query đã được tính ở Prometheus:

**Query A — requests/giây theo service**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

**Query B — 5xx requests/giây theo service**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service=~"checkout|payment",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Nếu muốn Table cho một mốc thời gian, có thể cấu hình instant queries, rồi dùng transformations thích hợp để đưa labels thành cột `service`, đổi tên các field số và **ghép theo khóa service**:

| service | traffic (req/s) | errors (req/s) |
|---|---:|---:|
| checkout | 24,0 | 1,2 |
| payment | 18,0 | 0,2 |

Sau đó có thể tạo field `error_ratio_percent = 100 × errors / traffic`, với dữ liệu minh họa:

| service | traffic (req/s) | errors (req/s) | error_ratio_percent |
|---|---:|---:|---:|
| checkout | 24,0 | 1,2 | 5,00 |
| payment | 18,0 | 0,2 | 1,11 |

**Điều kiện để phép ghép có nghĩa:** cả hai query dùng cùng phạm vi nhãn, thời điểm đánh giá, cửa sổ `rate()` và điều kiện lọc; giá trị lỗi phải là tập con của tổng requests. Cần xác định hành vi khi traffic bằng 0 hoặc một series không có mặt. Không được coi hàng không ghép được là số 0 theo mặc định.

Đối với một tỷ lệ cần được tính toán chính xác theo ngữ nghĩa Prometheus, thường **nên tính trực tiếp trong PromQL** thay vì ghép và chia ở panel:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    service=~"checkout|payment",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_server_requests_total{
    service=~"checkout|payment"
  }[$__rate_interval])
)
```

Cách này để Prometheus xử lý phép chia với vector matching theo nhãn. Vẫn cần xem trường hợp thiếu mẫu số, thiếu series hoặc zero traffic; biểu thức có thể không trả giá trị hợp lệ và **No data khác 0%**.

### 6.3. Ví dụ: Reduce biến chuỗi thành một con số

Frame chứa:

| Time | checkout request rate |
|---|---:|
| 10:00 | 24,0 |
| 10:01 | 28,5 |
| 10:02 | 26,2 |

Nếu chọn **Last** thì Stat có thể là `26,2 req/s`. Nếu chọn **Max** thì `28,5 req/s`. Nếu chọn **Mean** trên ba điểm thì khoảng `26,23 req/s`. Ba con số đều có thể đúng theo phép reduction nhưng **trả lời ba câu hỏi khác nhau**.

Nếu có `null` tại điểm cuối, *Last* và *Last not null* có thể cho kết quả khác nhau. Cần xác nhận phép reduction và hành vi với null để không che khuất dữ liệu thiếu.

## 7. Từ data frame đến cách panel chọn field

Panel quyết định **field nào được đọc và dựng theo hình nào**. Đó là lý do một query chạy thành công chưa đủ để khẳng định panel hiển thị đúng.

| Visualization | Dữ liệu cần/ưu tiên | Lưu ý khi chọn |
|---|---|---|
| **Time series** | Field thời gian và một hoặc nhiều field số | Trục X từ time, trục Y từ number; nhiều series có thể dùng labels |
| **Stat** | Một số tóm tắt hoặc phép reduction trên field số | Xác định Last/Mean/Max và đơn vị |
| **Gauge** | Một giá trị số, phạm vi min/max có ý nghĩa | Cần đặt ngưỡng và giới hạn đúng với đại lượng |
| **Bar chart** | Field phân loại và field số phù hợp | Không ép timestamp thành loại dữ liệu tùy tiện |
| **Table** | Nhiều loại field; cột và hàng có kiểu | Thích hợp kiểm tra dữ liệu, cột nhãn và kết quả join |
| **Logs** | Dữ liệu log có timestamp và nội dung đúng dạng | Cần xem loại query và log fields từ Loki |
| **Trace** | Cấu trúc trace/spans mà panel hỗ trợ | Không dùng thay cho Time series số thông thường |

### 7.1. Field options không nhất thiết đổi giá trị query

Cấu hình **Standard options, Overrides, Value mappings, Thresholds, Display name, Unit** ảnh hưởng cách field được hiển thị. Ví dụ:

- Query trả về `0.245` giây; đặt đơn vị thời gian phù hợp, Grafana có thể hiển thị `245 ms`.
- Query trả `0.052` ở tỷ lệ 0–1; nếu muốn `5,2%`, cần chọn unit phù hợp với tỷ lệ 0–1, hoặc đổi query ra 0–100 và chọn unit phần trăm tương ứng.
- Query trả giá trị `5000` bytes; field option có thể hiển thị theo đơn vị KB/KiB phù hợp.
- Threshold đổi màu khi vượt ngưỡng; **màu đỏ không tự tạo alert rule**.

Cấu hình panel chỉ đúng khi hiểu chính xác **đơn vị trước khi hiển thị**. Sai unit có thể khiến người trực đánh giá sự cố sai lệch rất lớn dù query trả kết quả hợp lệ.

### 7.2. Một field có thể mang nhiều thuộc tính hiển thị

Hãy tưởng tượng field `Value` gắn labels `service=checkout` và `environment=production`. Có thể đặt display name theo labels, unit `req/s`, màu sắc theo threshold và data link để mở log của `checkout`.

Những thuộc tính này giúp người dùng hiểu và điều hướng, nhưng không làm thay đổi các nhãn đã ingest trong Prometheus hoặc tự bổ sung label còn thiếu cho Loki.

## 8. Những lỗi dữ liệu rất dễ bị nhầm thành lỗi biểu đồ

### 8.1. Không có dữ liệu, giá trị null và số 0

| Trạng thái | Ý nghĩa khả dĩ | Cách xử lý |
|---|---|---|
| **Không có frame/series phù hợp** | Query không thấy metric, log hoặc trace trong phạm vi yêu cầu | Kiểm tra query, labels, time range, ingestion |
| **Frame có `null`** | Một giá trị tại hàng/mốc thời gian không tồn tại hoặc không xác định | Phân tích nguồn thiếu, cách join và chính sách hiển thị null |
| **Giá trị bằng `0`** | Hệ thống thực sự trả con số 0 theo định nghĩa query | Kiểm tra đây là 0 hợp lệ hay kết quả do phép thay thế thiếu dữ liệu |
| **Query error** | Lỗi cú pháp, quyền, backend hoặc timeout | Đọc lỗi/query inspector, sửa kết nối hoặc biểu thức |
| **NaN/Inf hoặc phép chia không xác định** | Tính toán không tạo giá trị hữu hạn, thường gặp khi mẫu số bằng 0 | Xác định chính sách xử lý và diễn giải trong query/panel |

Ví dụ: `error_ratio = errors / requests` không xác định khi `requests = 0`. Nếu tự thay *No data* bằng 0%, dashboard có thể khẳng định dịch vụ khỏe mạnh ngay lúc không còn quan sát được traffic.

### 8.2. Timestamp lệch nhau khi join

Frame A có điểm vào `10:00:00` và `10:00:15`; frame B có điểm vào `10:00:05` và `10:00:20`. Nếu join **chính xác theo Time**, các điểm có thể không khớp dù cùng phản ánh một giai đoạn.

Cần quyết định dựa trên ngữ nghĩa:

- Đưa truy vấn về bước thời gian và cửa sổ đánh giá phù hợp.
- Tính tỷ lệ hoặc phép kết hợp ở backend nếu ngôn ngữ query hỗ trợ.
- Chỉ resample hoặc fill khi hiểu ý nghĩa của phép nội suy.
- Không tự động thay các điểm thiếu bằng 0 và gọi đó là dữ liệu đo thực.

### 8.3. Mất nhãn khi tổng hợp

Dùng `sum()` không có `by (service)` có thể làm mất khả năng phân biệt từng service. Sau query, dù transformation có chuyển labels thành cột cũng không thể khôi phục danh tính service đã bị gộp.

### 8.4. Cardinality và dữ liệu quá lớn

Một query có labels `pod`, `instance`, `endpoint`, `user_id` hoặc `request_id` với quá nhiều giá trị có thể tạo hàng nghìn series/frames. Điều này tăng dữ liệu truyền về, tăng xử lý transformations, làm legend rối và panel chậm.

Cách giảm tải:

1. Đặt bộ lọc query rõ ràng theo service, environment và khoảng thời gian.
2. Chọn aggregation giữ lại **chỉ những labels phục vụ quyết định**.
3. Giới hạn time range và độ phân giải hợp lý.
4. Tránh join quá nhiều frames có nhãn hoặc timestamps không đồng nhất.
5. Cân nhắc recording rules hoặc bảng số liệu tổng hợp phù hợp ở backend cho truy vấn nặng.

Không nên dùng transformations để “chữa” một query trả lượng dữ liệu quá lớn nếu có thể thu hẹp dữ liệu ngay từ backend.

## 9. Kiểm tra data frame bằng Grafana Explore và Inspect

Khi biểu đồ sai, cần tìm điểm đầu tiên mà dữ liệu trở nên không đúng. Quy trình gợi ý:

### Bước 1 — Kiểm tra kết quả nguồn trong Explore

Mở **Explore**, chọn data source đúng và chạy query đơn giản:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Chọn khoảng thời gian đã biết có dữ liệu. Nếu metric trong môi trường có tên khác, thay bằng tên thực. Dùng Table hoặc chế độ trình bày phù hợp để xác nhận các labels và giá trị đã được Prometheus tính.

Nếu Explore không có kết quả, đừng vội chỉnh transformations của panel: cần xác minh metric/label/time range, backend và quyền truy cập trước.

### Bước 2 — Xem Query inspector của panel

Từ panel trong dashboard, mở menu **Inspect → Query** hoặc **Query inspector** theo phiên bản Grafana. Đối chiếu:

- Data source đang được chọn và Ref ID của query.
- Query **sau khi biến/macros được nội suy**, nếu công cụ hiển thị.
- Thời gian bắt đầu/kết thúc, interval, max data points hoặc các tham số liên quan.
- Thời gian thực hiện, lỗi và dữ liệu phản hồi khi có.

Nếu query của panel khác Explore, có thể do variable, query format, instant/range, time range hoặc cấu hình riêng của panel. Cùng câu PromQL nhưng **khác thời gian hay bước lấy mẫu** cũng có thể tạo dữ liệu khác.

### Bước 3 — Inspect → Data

Trong nhiều phiên bản Grafana, **Inspect → Data** cho xem dữ liệu panel ở dạng bảng, thường có lựa chọn xem dữ liệu có hoặc không áp dụng transformations tùy UI/phiên bản.

Tập trung vào:

- **Các field nào đang có?** Có Time? Có Value kiểu số?
- **Có bao nhiêu frames/series?** Labels có được giữ không?
- **Các giá trị có null?** Có điểm bị mất khi join?
- **Tên field có thay đổi sau transformations?** Có field nào bị lọc sai?
- **Data frame dùng đúng thời gian và đơn vị?**

Nếu bảng dữ liệu đúng nhưng Time series không hiện, kiểm tra field types, visualization, axis/field options hoặc các lựa chọn ẩn chuỗi. Nếu bảng sau transformations đã sai, sửa ngay tại transformation tạo ra sự khác biệt.

### Bước 4 — Tắt lần lượt transformations để khoanh vùng

Giả sử panel có chuỗi thao tác:

```text
Query A, B
   → Labels to fields
   → Join by field
   → Organize fields
   → Add field from calculation
   → Table
```

Nếu Table thiếu hàng, kiểm tra xem **Join by field** đang dùng khóa nào và loại join nào; nếu thiếu cột, kiểm tra **Organize/Filter fields**; nếu tỷ lệ sai, kiểm tra **Add field from calculation** và mẫu số.

Không nên thay một loạt transformations cùng lúc vì sẽ không biết thao tác nào làm sai dữ liệu.

## 10. Bài thực hành: từ query đến ba kiểu hiển thị

**Điều kiện:** có Grafana và Prometheus data source với metric request counter mang nhãn `service`. Có thể mở rộng bằng Loki/Tempo nếu môi trường thử đã ingest logs/traces.

### Phần A — Tạo frames từ metrics

1. Trong Explore, chọn Prometheus và kiểm tra metric `http_server_requests_total` có thật. Nếu không có, tìm một counter tương đương và thay tên trong các ví dụ.
2. Chạy PromQL có `sum by (service)` trên một khoảng thời gian đủ chứa dữ liệu.
3. Chuyển giữa chế độ Time series và Table nếu có để nhận diện time field, value field và series labels.
4. Ghi nhận hai service bất kỳ xuất hiện. Nếu chỉ có một, thử thay bộ lọc hoặc dùng dữ liệu lab hiện có.
5. Đối chiếu kết quả query với một panel Time series trên dashboard dùng **chính cùng data source, time range và query**.

### Phần B — Thử thay visualization và reduction

1. Chuyển panel từ **Time series** sang **Stat**.
2. Chọn lần lượt *Last not null*, *Mean*, *Max*.
3. Ghi lại ba giá trị và mô tả câu hỏi mỗi giá trị trả lời.
4. Đặt đơn vị phù hợp như requests/second theo định nghĩa query.
5. Chuyển sang **Table**, xem trường service nằm ở labels hay đã trở thành field sau transformation.

### Phần C — Biến đổi và nhận diện mất dữ liệu

1. Với ít nhất hai series, dùng transformation phù hợp để chuyển labels thành cột hoặc ghép thành bảng theo service.
2. Thêm một transformation Organize fields để đặt tên cột rõ ràng.
3. Kiểm tra dữ liệu **trước và sau** transformations trong Inspect → Data.
4. Thử bỏ `by (service)` khỏi query và ghi nhận sự thay đổi: series bị gộp thành tổng.
5. Hoàn tác query để giữ nhãn, rồi cố ý chọn time range không có dữ liệu. Phân biệt kết quả *No data* với một mẫu số bằng 0.

### Phần D — Mở rộng sang logs và traces

Nếu Loki đang có logs, chạy:

```logql
{service_name="checkout"} |= "error"
```

Quan sát sự khác biệt giữa **các dòng log với timestamp/nội dung** và biểu đồ chuỗi số metrics. Nếu muốn tạo chuỗi số từ logs, đổi sang LogQL metric query như `count_over_time()` rồi so sánh hình dạng dữ liệu.

Nếu Tempo có trace ID hợp lệ, mở trace trong Explore, xem mối quan hệ spans. Giải thích vì sao một trace waterfall **khác** một Time series số và muốn vẽ độ trễ tổng hợp cần dữ liệu số hoặc query phù hợp.

### Bảng tự nghiệm thu

| Điều cần chứng minh | Đạt khi |
|---|---|
| Hiểu cấu trúc frame | Chỉ ra được các field, types, values và nhãn của ít nhất một series |
| Hiểu query và visualization | Cùng query có thể hiện Time series/Stat và giải thích được chỗ khác về reduction |
| Hiểu labels | Biết vì sao `sum by(service)` giữ nhiều chuỗi còn `sum()` có thể gộp thành một |
| Hiểu transformations | Xác định được kết quả thay đổi sau một transformation và kiểm tra bằng Inspect → Data |
| Hiểu dữ liệu thiếu | Phân biệt được 0, null, No data và query error trong tình huống thử |
| Hiểu nhiều tín hiệu | Giải thích được log line, log count và trace span là ba dạng kết quả khác nhau |

## 11. Các câu hỏi tự kiểm tra

1. Data frame nằm ở vị trí nào giữa query và visualization?
2. Một panel nhận ba series Prometheus có bắt buộc nhận đúng ba frames không? Vì sao?
3. Nhãn `service=checkout` trong field metadata khác gì một field tên `service` trong bảng?
4. Khi cần xem request/giây theo service, vì sao `sum by (service)` có ích hơn `sum()`?
5. Khi chuyển Time series sang Stat, điều gì quyết định lấy giá trị cuối, trung bình hay lớn nhất?
6. Vì sao một log line có timestamp không nhất thiết là một điểm dữ liệu số cho Time series?
7. Khi join hai kết quả theo timestamp, cần kiểm tra những điều gì trước khi tin bảng đã ghép?
8. Nếu Explore trả dữ liệu đúng nhưng panel sai, công cụ nào giúp xem query và data sau transformations?
9. Nếu panel hiển thị 0 ở một thời điểm backend chưa trả mẫu, phải điều tra vấn đề gì?
10. Data frames có tự ánh xạ nhãn `service` của Prometheus sang `service_name` của Loki hay không?

## Ghi nhớ

**Data frame là cầu nối có cấu trúc giữa kết quả truy vấn và cách Grafana xử lý/hiển thị dữ liệu.** Một frame gồm các **fields có kiểu**, các dãy **values** và có thể có **labels, config, metadata**; một query hoặc panel có thể tạo **nhiều frames**. Query quyết định ngữ nghĩa số liệu, transformations thay đổi hình dạng dữ liệu, còn visualization và field options quyết định cách người dùng nhìn thấy nó.

Khi dashboard có vấn đề, hãy lần theo đúng chuỗi **backend → query → data frames → transformations → panel**. Hiểu từng lớp giúp xây dashboard Grafana chính xác, dễ kiểm chứng và hữu ích trong hành trình điều tra từ metrics đến logs và traces.
