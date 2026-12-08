# Dùng field override theo tên, biểu thức chính quy hoặc kiểu dữ liệu

## 1. Mục tiêu: tùy biến đúng trường mà không làm sai số liệu

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các datasource tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố. Trong chương **Tùy biến trường**, *field override* là công cụ giúp đặt cách hiển thị **riêng cho một hoặc nhiều trường** mà không buộc phải sửa truy vấn hoặc áp một kiểu chung lên mọi giá trị của panel.

Một panel Table tổng hợp trạng thái service có thể chứa đồng thời:

- `requests`: số HTTP responses trong khoảng đã chọn, đơn vị **count**.
- `error_rate_pct`: tỷ lệ lỗi 5xx đã nhân 100, đơn vị **% (0–100)**.
- `p95_duration_ms` và `p99_duration_ms`: thời gian phản hồi, đơn vị **mili giây**.
- `last_seen`: timestamp của sự kiện gần nhất, là **time**, không phải một số throughput.
- `service`: tên đối tượng quan sát, là **string**.

Nếu đặt **Unit = Percent** trong *Standard options* của toàn panel, cột `requests` có thể bị hiển thị như phần trăm; nếu đặt **Unit = milliseconds**, `error_rate_pct` lại bị đọc sai. Giải pháp là giữ quy tắc chung hợp lý và dùng **Overrides** để chỉ định đúng trường.

Sau bài, bạn có thể:

1. Phân biệt **Standard options**, **Field overrides**, **Transformations** và việc thay đổi dữ liệu ngay trong query.
2. Tạo quy tắc theo **tên trường chính xác**, **biểu thức chính quy** và **kiểu dữ liệu (field type)**; hiểu trường hợp nào nên chọn mỗi kiểu.
3. Dùng overrides cho **unit, decimals, display name, thresholds, mappings, màu và các tùy chọn riêng của visualization**.
4. Nhận diện rủi ro khi **trường đổi tên, hai query trả field trùng tên, regex quá rộng, labels thay đổi hoặc nhiều overrides cùng chọn một field**.
5. Kiểm tra trong **Explore, Panel Inspect → Data/Query** và panel editor để tránh việc dashboard trông đẹp nhưng có số liệu hoặc đơn vị gây hiểu nhầm.

> **Phạm vi phiên bản:** Tên mục, matcher và thuộc tính chỉnh sửa có thể thay đổi theo bản Grafana, loại panel và plugin. Ví dụ dùng các mục phổ biến như **Overrides → Add field override**, **Fields with name**, **Fields with name matching regex** và **Fields with type**. Những tùy chọn cụ thể cần được xác nhận trên bản Grafana đang học.

## 2. Field trong Grafana là gì và override tác động ở đâu?

Kết quả truy vấn thường được Grafana biểu diễn dưới dạng **data frames**. Mỗi frame có các **fields** với kiểu dữ liệu, tên, giá trị và metadata/labels liên quan. Với một truy vấn SQL định dạng Table, các fields thường là các cột. Với Prometheus Range query, fields có thể là một cột time và một hoặc nhiều cột numeric đại diện các series; tên hiển thị có thể được tạo từ metric/labels hoặc cấu hình legend.

```mermaid
flowchart LR
    A["Prometheus / Loki / SQL / nguồn khác"] --> B["Query và time range"]
    B --> C["Data frames: fields, types, labels, values"]
    C --> D["Transformations nếu có"]
    D --> E["Field standard options + overrides"]
    E --> F["Table / Time series / Stat / Gauge"]
    F --> G["Người vận hành xem đơn vị, màu, tên và links"]
```

Field override thường thay đổi **cấu hình trình bày của field được chọn**, ví dụ kiểu hiển thị, đơn vị, thresholds hoặc tên cột. Nó **không** tự:

- Biến `0.25 seconds` thành **250 ms** ở dữ liệu nguồn chỉ vì bạn đổi *Display name* thành “Latency (ms)”.
- Sửa một tỷ lệ lỗi được tính sai mẫu số.
- Tạo series mới khi datasource không trả dữ liệu.
- Chuyển một cột `string` chứa `"12.5"` thành numeric có thể làm toán đúng trong mọi ngữ cảnh.
- Giải quyết lỗi DNS, 401/403, timeout hoặc quyền truy vấn datasource.

Một số **Unit formatters** có thể thực hiện quy đổi khi *hiển thị*; nhưng giá trị trả về và ngữ nghĩa metric vẫn phải được kiểm chứng trong Inspect/Explore. Không sử dụng cách đổi nhãn/đơn vị để che query thiếu conversion.

### 2.1. Ba tầng thay đổi khác nhau

| Tầng | Thay đổi cái gì? | Ví dụ | Dùng khi |
| --- | --- | --- | --- |
| **Query / datasource** | Giá trị, số mẫu, nhóm, công thức và đôi khi tên field | PromQL `rate()`, SQL `AS error_rate_pct` | Cần thay **ngữ nghĩa** số liệu hoặc grain |
| **Transformations** | Cấu trúc/giá trị các frames đưa đến visualization | `Join by field`, `Reduce`, `Organize fields`, `Convert field type` | Cần ghép, lọc, pivot hoặc tổ chức dữ liệu sau query |
| **Field override** | Cấu hình hiển thị cho các field khớp quy tắc | Đặt `ms` cho `p95_duration_ms`; tô màu lỗi trên một cột | Giá trị đã đúng, nhưng từng field cần trình bày khác nhau |

Cả ba tầng có thể phối hợp, nhưng phải biết mình đang xử lý **sai dữ liệu** hay chỉ **sai cách hiển thị**.

## 3. Hai phạm vi cấu hình: Standard options và Overrides

Trong panel editor, **Standard options** (hoặc Field options chung) thường là cấu hình cơ sở cho các fields: Unit, Min/Max, Decimals, Display name, Color scheme... tùy visualization. **Overrides** tạo các quy tắc áp dụng cho một nhóm fields được chọn bằng matcher.

| Cấu hình | Phạm vi thông thường | Ví dụ |
| --- | --- | --- |
| **Standard options / defaults** | Các fields trong panel nếu không có thiết lập cụ thể hơn | Hiển thị số với `2` chữ số thập phân theo mặc định |
| **Override theo tên** | Field có tên khớp lựa chọn | `error_rate_pct` dùng unit **Percent (0–100)** |
| **Override theo regex** | Nhiều field có tên khớp mẫu | `p95_duration_ms` và `p99_duration_ms` cùng unit **ms** |
| **Override theo kiểu** | Các fields có một type nhất định | Tất cả numeric fields dùng decimals 2 nếu thật sự phù hợp |

Một field có thể đồng thời khớp **nhiều quy tắc**. Ví dụ `error_rate_pct` là number, nên vừa khớp override theo type `number`, vừa khớp override theo tên `error_rate_pct`. Cần kiểm tra **thuộc tính nào được thiết lập**, **thứ tự các quy tắc** và kết quả trên panel để tránh vô tình ghi đè. Không nên thiết kế nhiều quy tắc tranh chấp cùng một thuộc tính mà không có lý do rõ.

**Nguyên tắc thiết kế:** dùng cấu hình chung cho **đặc điểm thực sự chung**; dùng matcher cụ thể cho **khác biệt có ý nghĩa**. Trên một bảng có cả count, %, ms, không bao giờ chỉ vì tất cả đều numeric mà áp cùng **Unit** cho tất cả.

## 4. Bộ dữ liệu minh họa: một Table có nhiều kiểu trường

Giả sử dashboard `Checkout fleet overview` truy vấn PostgreSQL và nhận dữ liệu tổng hợp trong time range đã chọn:

| service | requests | errors_5xx | error_rate_pct | p95_duration_ms | p99_duration_ms | last_seen |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| checkout | 4.000 | 120 | 3,00 | 450 | 870 | 14:20:05 |
| catalog | 12.000 | 24 | 0,20 | 95 | 140 | 14:20:08 |
| worker | 500 | 5 | 1,00 | 780 | 1.300 | 14:19:55 |

**Giả định:** `requests` và `errors_5xx` là **số response** trong cùng khoảng, `error_rate_pct` là `100 × errors_5xx / requests`, hai phân vị là mili giây tính từ dữ liệu request và `last_seen` là thời điểm cuối có event. Mẫu này chỉ dùng làm bài tập; các bảng số thực cần kiểm tra ingest delay, labels và timezone.

Kiểu field mong đợi:

| Field | Type mong đợi | Đơn vị/kiểu hiển thị mong muốn |
| --- | --- | --- |
| `service` | String | Tên dịch vụ, có thể dùng data link |
| `requests` | Number | Count, không có đơn vị thời gian |
| `errors_5xx` | Number | Count, có thể nhấn màu khi lớn |
| `error_rate_pct` | Number | Percent (0–100), 2 chữ số thập phân |
| `p95_duration_ms`, `p99_duration_ms` | Number | Milliseconds, có thể dùng cùng regex |
| `last_seen` | Time | Timestamp theo timezone dashboard |

Ví dụ SQL PostgreSQL để tạo kết quả có tên field **ổn định**:

```sql
SELECT
  service,
  COUNT(*) AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  ) AS errors_5xx,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS error_rate_pct,
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY duration_ms
  ) AS p95_duration_ms,
  percentile_cont(0.99) WITHIN GROUP (
    ORDER BY duration_ms
  ) AS p99_duration_ms,
  MAX(event_time) AS last_seen
FROM http_request_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
GROUP BY service
ORDER BY errors_5xx DESC, service ASC;
```

Schema `http_request_events(event_time, environment, service, status_code, duration_ms)` là giả định. Với plugin SQL tương ứng, chọn **Format: Table** khi editor cung cấp. **Alias `AS`** giúp giữ tên field ổn định để overrides không bị gãy khi tên trường trong datasource/phép biến đổi hiển thị thay đổi.

Nếu SQL trả `duration_ms` là string vì dữ liệu nguồn không đồng nhất, **override theo kiểu number sẽ không chọn nó**; hãy sửa query/cast đúng kiểu hoặc dùng transformation chuyển kiểu có kiểm tra. Đặt Unit ms không bảo đảm sửa được trường đang là string.

## 5. Matcher thứ nhất: chọn field theo tên chính xác

**Fields with name** (hoặc `Fields with name` trong menu thêm override) cho phép chọn một field có tên khớp tên bạn chỉ định. Đây là phương án **dễ hiểu và ít lan rộng nhất** khi tên field được kiểm soát.

### 5.1. Ví dụ: tỷ lệ lỗi phải là phần trăm

Trong một **Table panel** chứa dữ liệu ở phần 4:

1. Mở dashboard thực hành → panel → **Edit**.
2. Chọn visualization **Table**, kiểm tra dữ liệu trong preview.
3. Mở mục **Overrides** → **Add field override**.
4. Chọn matcher **Fields with name**, chọn field `error_rate_pct` (đúng tên mà Grafana nhận).
5. Thêm thuộc tính **Unit = Percent (0–100)** và **Decimals = 2**.
6. Nếu có tính năng **Display name**, đặt `5xx error rate (%)`.
7. Xác minh cột `requests` và `p95_duration_ms` **không** bị chuyển thành phần trăm.

Kết quả mong muốn: giá trị thô `3.00` trong field `error_rate_pct` được **trình bày là 3,00%**; nó **không** có nghĩa Grafana tự chia cho 100 hoặc thay query. Khi raw query trả tỷ lệ dạng `0.03` thay vì `3.00`, phải chọn đúng đơn vị **Percent (0–1)** nếu có, hoặc điều chỉnh query theo quy ước của hệ thống.

### 5.2. Ví dụ: một field quan trọng cần ngưỡng riêng

Tạo override tên `errors_5xx`, thêm thuộc tính hiển thị **Color/Thresholds** cho Table nếu visualization hỗ trợ. Một lựa chọn vận hành hợp lý là tô màu theo **số lỗi tuyệt đối**, nhưng ngưỡng phải dựa trên time window và quy mô dịch vụ.

Đừng áp thresholds của `errors_5xx` cho `error_rate_pct` như thể chúng cùng một đơn vị. **120 lỗi trong 30 phút** không tương đương **120%**. Nếu cần ngưỡng SLO, áp riêng trên `error_rate_pct` với thang số đã xác nhận.

### 5.3. Khi nào matcher theo tên không đủ?

- Query được thêm cột mới `p99_duration_ms` và bạn muốn cùng chính sách với `p95_duration_ms`.
- Mỗi service tạo một tên field riêng, ví dụ `p95_api_ms`, `p95_worker_ms`.
- Query Prometheus có tên hiển thị phụ thuộc labels/legend, khiến field name thay đổi theo service được chọn.
- Nhiều frames từ Query A và B có **field name giống nhau** như `Value` hoặc `Time`, trong khi cần unit khác nhau.

Khi ấy **regex** hoặc một matcher theo **query** (nếu phiên bản hỗ trợ) có thể phù hợp hơn. Tuy nhiên, không nên chuyển ngay sang regex quá rộng chỉ để né việc đặt tên field có chủ đích.

## 6. Matcher thứ hai: chọn nhiều field bằng biểu thức chính quy

**Fields with name matching regex** giúp áp cùng cách trình bày cho **một tập field có quy tắc đặt tên rõ**.

Với bảng mẫu, hai fields `p95_duration_ms` và `p99_duration_ms` cùng đơn vị mili giây. Bạn có thể dùng mẫu:

```text
^p9[59]_duration_ms$
```

Giải thích mẫu:

- `^`: bắt đầu tên field.
- `p9[59]`: khớp `p95` hoặc `p99`.
- `_duration_ms`: phần cố định trong tên.
- `$`: kết thúc tên field, tránh khớp thêm suffix không mong muốn.

Khi cấu hình **Unit = milliseconds**, cả hai fields phù hợp sẽ cùng được hiển thị bằng ms. Khi bổ sung `p50_duration_ms`, nó **không** bị chọn vì mẫu hiện tại chỉ dành cho p95/p99. Nếu muốn chọn mọi percentile có đuôi `_duration_ms`, cần định nghĩa regex mới và kiểm tra lại phạm vi, không mặc nhiên cho mọi tên bắt đầu bằng `p` là một duration.

### 6.1. Ví dụ regex hữu ích và rủi ro

| Regex minh họa | Fields khớp nếu có | Mục đích | Rủi ro |
| --- | --- | --- | --- |
| `^p9[59]_duration_ms$` | `p95_duration_ms`, `p99_duration_ms` | Cùng unit ms cho phân vị | Không chọn p50 nếu có |
| `^.*_duration_ms$` | Mọi field kết thúc `_duration_ms` | Áp unit ms cho duration | Chọn cả field không phải p95/p99; cần đúng convention |
| `^.*_pct$` | `error_rate_pct`, `cpu_usage_pct` | Áp unit Percent (0–100) nếu **tất cả** thật theo thang 0–100 | Một field `_pct` nhưng dữ liệu 0–1 làm sai hiển thị |
| `^(errors_5xx|requests)$` | `errors_5xx` và `requests` | Cùng decimals 0 cho counts | Không tự xác định threshold/ý nghĩa hai counts |
| `.*` | Gần như mọi tên field | Chỉ nên dùng khi chủ đích cực rõ | Dễ thay cả time, string và numeric khác unit |

**Quy tắc an toàn:** ưu tiên **`^...$`** để chọn chính xác theo convention; tránh `.*` nếu cần bảo đảm các fields không liên quan giữ nguyên cấu hình.

Một biểu thức có ký tự `.`, `(`, `)`, `[`, `]` hoặc `+` trong tên field cần **escape đúng cú pháp regex** khi muốn khớp ký tự nguyên văn. Ví dụ field name `http.requests/s` có dấu chấm là ký tự đặc biệt trong regex; mẫu không escape có thể khớp nhầm. Hãy thử bằng danh sách fields thật trong preview.

### 6.2. Có cần gõ dấu `/` quanh regex?

Trong ô regex của Grafana, nhiều phiên bản nhận **mẫu regex dạng chuỗi** (ví dụ `^p9[59]_duration_ms$`), không nhất thiết dùng hai dấu `/` bao ngoài như trong một số ngôn ngữ lập trình. Tương thích và cách nhập phụ thuộc matcher/plugin; dùng dạng mẫu được giao diện chấp nhận, **kiểm tra những fields thực sự bị chọn** thay vì suy từ cú pháp đã quen ở ngôn ngữ khác.

### 6.3. Regex là “quy tắc chọn field”, không phải phép đổi dữ liệu

Một regex `^.*_pct$` **không đổi** giá trị `0.25` thành 25%. Nó chỉ chọn các fields có tên phù hợp, rồi gắn Unit/Decimals/Display options. Nếu query trả các tỷ lệ dạng 0–1 và 0–100 trộn lẫn, **không dùng cùng regex** để che sự khác biệt; hãy chuẩn hóa tại query hoặc tách thành hai nhóm naming/matcher có kiểm tra.

## 7. Matcher thứ ba: chọn theo kiểu dữ liệu

**Fields with type** chọn các fields có kiểu nhất định theo cấu trúc dữ liệu Grafana nhận được, ví dụ **Number**, **String** hoặc **Time** khi phiên bản/editor hỗ trợ. Kiểu dữ liệu được suy từ kết quả datasource và transformations, **không phải từ tên cột**.

Ví dụ bảng mẫu:

| Matcher `Fields with type` | Các field có thể được chọn | Ví dụ thuộc tính tương đối an toàn | Cần tránh |
| --- | --- | --- | --- |
| **Number** | `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`, `p99_duration_ms` | Decimals mặc định, một số kiểu hiển thị số chung | **Unit = %** cho tất cả numeric fields |
| **String** | `service` | Căn chỉnh hoặc tùy chọn cột nếu Table hỗ trợ | Tự gắn link nhạy cảm vào mọi string |
| **Time** | `last_seen` hoặc time field của query Range | Định dạng thời gian khi được hỗ trợ | Chuyển thời điểm thành duration ms hoặc che field time khỏi Time series |

### 7.1. Dùng matcher Number có chọn lọc

Trong một bảng có nhiều field numeric với đơn vị khác nhau, override theo type **Number** có thể hữu ích để đặt **Decimals = 2** làm mặc định, rồi dùng overrides cụ thể để đặt `0` decimals cho count và Unit riêng cho %, ms.

Nhưng ngay cả **Decimals = 2** cũng có thể gây hiểu nhầm: số lỗi tuyệt đối `1.00` trông như ước lượng, còn tỉ lệ `0.004%` bị làm tròn thành `0.00%`. Cần ưu tiên đặc điểm của metric, không chỉ tính đồng nhất bề ngoài.

### 7.2. Không đoán type qua dữ liệu đang hiển thị

Một field `"120"` được trả dưới dạng string có thể nhìn giống số trong bảng nhưng **không được chọn** bởi Number matcher. Ngược lại, một timestamp được backend trả về dưới dạng integer epoch có thể là Number thay vì Time. Dùng **Inspect → Data**, xem các fields và types, hoặc điều chỉnh query như `CAST(... AS DOUBLE PRECISION)`/`AS timestamp` thích hợp theo datasource.

Nếu một transformation **Convert field type** được áp dụng, matcher theo type có thể chọn tập fields khác **sau transformation**. Điều này cần được kiểm tra khi sửa pipeline panel.

## 8. Chọn matcher bằng một quy tắc quyết định

```mermaid
flowchart TD
    A["Có field cần cấu hình riêng"] --> B{"Tên field ổn định và chỉ một field?"}
    B -->|"Có"| C["Fields with name"]
    B -->|"Không"| D{"Nhiều field cùng naming convention?"}
    D -->|"Có"| E["Fields with name matching regex"]
    D -->|"Không"| F{"Mọi field cùng kiểu cần chung thuộc tính?"}
    F -->|"Có"| G["Fields with type"]
    F -->|"Không"| H["Sửa query/alias, transformation hoặc tách panel"]
    C --> I["Kiểm tra thuộc tính, unit, labels"]
    E --> I
    G --> I
    H --> I
    I --> J["Inspect dữ liệu, test panel, lưu và mở lại"]
```

Một hướng dẫn ngắn:

- **Tên chính xác** khi cần áp một unit/threshold riêng cho `error_rate_pct`.
- **Regex** khi nhiều fields `p95_duration_ms`, `p99_duration_ms` cùng bản chất.
- **Kiểu** khi muốn áp một thuộc tính thật sự có nghĩa cho **mọi Number** hoặc **mọi String** trong panel.
- **Sửa alias/query hoặc dùng matcher khác** khi tên field động, regex không thể chỉ đúng tập hoặc nhiều query có field name trùng nhau.

Mục tiêu không phải dùng nhiều override nhất, mà là **ít quy tắc nhất nhưng có phạm vi dự đoán được**.

## 9. Thứ tự và chồng lấn giữa nhiều overrides

Giả sử có ba quy tắc:

1. **Type = Number** → Decimals = 2.
2. **Regex = `^p9[59]_duration_ms$`** → Unit = ms.
3. **Name = `error_rate_pct`** → Unit = Percent (0–100), Decimals = 2.

Trong bảng ở phần 4, các numeric fields có thể khớp quy tắc 1, trong khi `p95_duration_ms`/`p99_duration_ms` còn khớp quy tắc 2 và `error_rate_pct` khớp quy tắc 3. Vì những thuộc tính khác nhau được thiết lập, bộ cấu hình thường dễ hiểu.

Vấn đề phát sinh khi một field khớp hai quy tắc **cùng thiết lập Unit hoặc cùng điều chỉnh màu**. Ví dụ:

- **Regex `^.*_pct$`** → Unit = Percent (0–100).
- **Name = `cpu_usage_pct`** → Unit = Percent (0–1).

Nếu `cpu_usage_pct` thực sự chứa giá trị 0–1, đây là hai quyết định xung đột. Grafana xử lý các quy tắc áp dụng vào field theo cấu hình/thứ tự của phiên bản; không nên dựa vào giả định mơ hồ “rule này luôn thắng” khi chưa quan sát trong panel. **Giảm xung đột** bằng cách tách naming convention hoặc đảm bảo regex không chọn field đặc biệt. Sau đó kiểm tra kết quả cuối trong preview và cấu hình field.

### 9.1. Quy tắc chuyên biệt phải được kiểm chứng sau khi thêm field mới

Regex `^.*_duration_ms$` hôm nay chọn hai cột latency. Ngày mai query thêm `queue_wait_duration_ms`; giờ override tự động chọn cả cột mới. Điều này có thể là **tính năng mong muốn** nếu cùng đơn vị, nhưng màu ngưỡng p95 không nhất thiết phù hợp cho queue wait.

Khi thêm query/cột mới, hãy **test lại matcher**; đừng chỉ lưu dashboard và giả định cột cũ không đổi.

### 9.2. “Một field match” không bằng “một series match”

Trong Time series, một query Prometheus có thể trả nhiều series từ labels. Tên field do Grafana tạo có thể chứa **service, instance, region hoặc legend format**, và thay đổi theo query mode/transformations. Đừng áp dụng matcher tên field với giả định nó tương đương chọn label Prometheus trong mọi trường hợp. Cần xác định tên mà matcher đang so khớp **sau khi datasource/transformations chuẩn hóa**.

## 10. Tên field, display name, alias và labels: những điểm dễ nhầm

### 10.1. Tên gốc và tên hiển thị không phải lúc nào cũng giống nhau

Một truy vấn SQL có cột alias `error_rate_pct`. Trong panel, bạn có thể đặt **Display name = 5xx rate (%)**. Khi thay query, đổi legend hoặc dùng transformations, **tên field dùng để match** và **tên đang hiện trên tiêu đề/legend** có thể khác hoặc thay đổi theo phiên bản.

**Thực hành an toàn:**

1. Trong **Inspect → Data**, ghi lại các fields và labels đang được trả về.
2. Trong editor override, xem danh sách fields mà **Fields with name** thực sự cho chọn.
3. Thêm override cho **tên được panel nhận**, kiểm tra preview có đúng field được tác động.
4. Tránh thiết kế một chuỗi “override đổi Display name → regex match tên đã đổi” nếu chưa xác minh trình tự áp dụng trên phiên bản thực.

Nếu tên field biến đổi, việc ổn định **SQL alias** hoặc cấu hình **Prometheus legend** thường dễ bảo trì hơn regex dựa trên chuỗi hiển thị ngẫu nhiên.

### 10.2. Prometheus: Query A, B và series labels

Ví dụ PromQL tính request rate theo service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Query trả nhiều series, với label `service` khác nhau. Tùy datasource và cấu hình legend, Grafana có thể tạo tên hiển thị như `checkout`, `catalog` hoặc chuỗi chứa cả metric/labels. Matcher theo name hoặc regex có thể chọn **tập không mong đợi** nếu legend đổi từ `{{service}}` sang một mẫu khác.

Nếu bạn muốn **tất cả request rates** cùng unit `req/s`, nhiều khi dùng **Standard options** cho panel chỉ chứa request-rate series là đơn giản nhất. Nếu một panel gộp **request rates** và **latency p95**, nên ưu tiên **tách panel** hoặc tổ chức tên/refId rõ ràng trước khi dùng overrides. Một màu đẹp không sửa được rủi ro trộn thang Y.

### 10.3. Query refId và field name trùng nhau

Hai queries trong cùng panel có thể cùng trả field `Value`. Matcher **Fields with name = Value** có thể áp lên **nhiều fields** chứ không phân biệt Query A đo request rate và Query B đo error ratio.

Một số phiên bản Grafana có matcher như **Fields returned by query** để chọn fields từ query có refId nhất định (ví dụ A/B). Nếu có, nó có thể giúp giới hạn phạm vi trước khi gắn unit. Tuy nhiên, phạm vi matcher và thứ tự xử lý vẫn cần được kiểm chứng, và **Fields returned by query** là một lựa chọn khác với ba matcher trọng tâm của bài này.

**Khuyến nghị:** đặt tên series/aliases có ý nghĩa (`http_requests_per_second`, `http_error_rate_pct`) hoặc dùng các panels tách biệt khi unit khác nhau, thay vì lạm dụng tên `Value`.

## 11. Thuộc tính override thường dùng và ranh giới của chúng

| Thuộc tính (tùy panel) | Ví dụ | Dùng cho | Không giải quyết được |
| --- | --- | --- | --- |
| **Unit** | ms, Percent (0–100), requests/s | Gắn cách đọc/đơn vị hiển thị cho field | Query sai phép nhân/chia hoặc sai metric |
| **Decimals** | 0 cho count, 2 cho % | Kiểm soát làm tròn số hiển thị | Tăng độ chính xác thực của dữ liệu |
| **Display name** | `5xx error rate (%)` | Tên cột/legend dễ hiểu | Sửa label hoặc field name nguồn |
| **Color scheme** | Theo thresholds hoặc cố định | Nhấn tín hiệu bất thường hợp lệ | Xác định chất lượng dữ liệu mất/NaN |
| **Thresholds** | Error rate ≥ 5% cảnh báo | Làm nổi bật miền giá trị theo chính sách | Tạo Grafana-managed alert rule |
| **Value mappings** | `null` → “Chưa có số liệu” nếu hỗ trợ | Dễ đọc trạng thái cụ thể | Biến no-data thành phép đo hợp lệ |
| **Min/Max** | Gauge 0–100 | Thang đo/cell bar có ý nghĩa | Bảo đảm dữ liệu nguồn luôn nằm trong miền |
| **Data links** | Service → dashboard chi tiết | Chuyển ngữ cảnh điều tra | Tự bảo đảm các service/time range khớp |
| **Column alignment / cell type** | Canh phải số, hiển thị bar theo count | Trình bày Table dễ đọc | Sort/aggregate đúng khi dữ liệu sai type |
| **Axis settings / Line style** | Trục, đường, fill trên Time series | Phân biệt các series khác nhau | Tạo xu hướng khi query không có time field |

**Không phải thuộc tính nào cũng có trong mọi panel.** Ví dụ cell display thuộc Table, trong khi line width thuộc Time series. Một override chỉ hữu ích nếu visualization tương ứng biết sử dụng thuộc tính đó.

### 11.1. Unit phải gắn với phép đo thực

Nếu `p95_duration_ms=450`, chọn Unit milliseconds là hợp lý vì raw value đã là ms. Nếu source trả `p95_duration_seconds=0.45`, có hai hướng đúng: hiển thị giây với Unit seconds, hoặc bảo đảm có **phép quy đổi** ra ms trước khi gọi field `p95_duration_ms`. Không chỉ đổi Display name thành “ms” rồi để raw value 0.45.

Với phần trăm:

- Query trả `0.025` nghĩa 2,5% → formatter Percent cho thang **0–1**.
- Query trả `2.5` nghĩa 2,5% → formatter Percent cho thang **0–100**.

Điểm khác nhau có thể gây sai lệch **100 lần** mà panel vẫn trông rất đẹp. Kiểm tra raw field value và unit hiển thị cùng lúc.

### 11.2. Thresholds không định nghĩa được “không có dữ liệu”

Một override gắn màu đỏ khi `error_rate_pct >= 5` chỉ có nghĩa khi field có số **hợp lệ và được đo đúng**. Nếu query không trả series, dữ liệu `null`, `NaN` hoặc datasource error, cần chính sách **No data / error** riêng và cách hiển thị phù hợp. Đừng gán `null` thành `0` để qua được threshold xanh.

Đồng thời, **ngưỡng trên panel không phải alert**: Grafana-managed alert rules có evaluation interval, xử lý no-data/error và notification riêng, không được kích hoạt chỉ vì một override tô màu đỏ.

## 12. Thực hành 1: ba matcher trên một Table panel

Thực hành trên dashboard có quyền chỉnh sửa hoặc bản sao học tập. Nếu không có PostgreSQL schema minh họa, dùng datasource cung cấp cùng cấu trúc fields và ý nghĩa tương đương. Không cần sửa file provisioning của môi trường sản xuất để làm bài.

### Bước 1 — Kiểm tra dữ liệu trước khi tùy biến

Trong **Explore**, chạy query SQL ở phần 4 hoặc query tương đương. Đảm bảo:

- `service` là string.
- `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`, `p99_duration_ms` là number.
- `last_seen` có timestamp đúng timezone/kiểu dữ liệu.
- Tỷ lệ checkout = `100 × 120 / 4000 = 3%`; p95 checkout = `450 ms`; count catalog = `12.000`.

### Bước 2 — Tạo Table và Standard options nền

Thêm **Table panel**, giữ các fields hiển thị. Đặt Standard options ở mức trung tính, ví dụ số theo kiểu mặc định, không áp một unit % hoặc ms lên tất cả các numeric fields.

Kiểm tra xem preview có đang dùng một transformation để sắp xếp/ẩn field không; nếu có, ghi lại các field names ở **đầu ra của transformations** trước khi viết matcher.

### Bước 3 — Override theo tên cho tỷ lệ lỗi

Vào **Overrides → Add field override → Fields with name → error_rate_pct**, thêm:

- **Unit:** Percent (0–100).
- **Decimals:** 2.
- **Display name:** `5xx rate (%)`.
- **Thresholds:** có thể thử mốc **1%** và **5%** khi dùng dữ liệu demo; chọn các mốc `1` và `5` tương ứng thang 0–100, không phải 0.01 và 0.05.

Ngưỡng minh họa không phải SLO thật. Nếu chỉ muốn đổi tên và unit, có thể bỏ thresholds trong lần đầu để dễ cô lập vấn đề.

### Bước 4 — Override theo regex cho p95/p99

Thêm override mới với matcher **Fields with name matching regex**, nhập:

```text
^p9[59]_duration_ms$
```

Đặt **Unit = milliseconds** và **Decimals = 0 hoặc 1** theo nhu cầu. Kiểm tra *cả hai* cột `p95_duration_ms` và `p99_duration_ms` hiển thị có đơn vị ms, còn `requests` không đổi. Nếu muốn ngưỡng khác giữa p95 và p99, không nên áp cùng thresholds chỉ vì cùng unit; tạo override cụ thể riêng nếu cần.

### Bước 5 — Override theo kiểu Number

Thêm một quy tắc **Fields with type = Number** và thử thuộc tính không gây thay đổi ngữ nghĩa, ví dụ decimals mặc định. Quan sát fields được chọn. Với các cột Count, nếu cần số nguyên, tạo override cụ thể `^(requests|errors_5xx)$` với **Decimals = 0**, nhưng **tránh chồng lấn không được kiểm soát** về decimals và xác minh kết quả cuối.

Mục tiêu của bước này là thấy **Number matcher chọn mọi field numeric**, chứ không phải minh họa rằng mọi numeric field nên có unit giống nhau.

### Bước 6 — So sánh ba matcher

Ghi lại:

| Field | Match theo tên `error_rate_pct` | Regex p95/p99 | Type Number |
| --- | --- | --- | --- |
| `service` | Không | Không | Không |
| `requests` | Không | Không | **Có** |
| `errors_5xx` | Không | Không | **Có** |
| `error_rate_pct` | **Có** | Không | **Có** |
| `p95_duration_ms` | Không | **Có** | **Có** |
| `p99_duration_ms` | Không | **Có** | **Có** |
| `last_seen` | Không | Không | Không, nếu Grafana nhận type Time |

Với các trường hợp field type không như dự kiến, quay lại query/transformations để xác minh. Không sửa matcher để che dữ liệu sai type.

### Bước 7 — Readback panel

Dùng **Inspect → Data** để so raw values với định dạng đang hiển thị, kiểm tra tỷ lệ 3%, p95 450 ms, p99 870 ms và count 4000. **Apply** thay đổi và **Save dashboard** nếu có quyền; tải lại để xem overrides có được lưu. Với dashboard do provisioning/Git quản lý, theo quy trình sửa nguồn hoặc dùng bản sao thực hành.

## 13. Thực hành 2: Time series có nhiều series và labels

Trong **Time series**, query Prometheus sau có thể trả một series theo mỗi service:

```promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[$__rate_interval]
  )
)
```

Nếu chỉ có các series **requests/s**, Standard options Unit = **requests/second** có thể đủ. Nhưng hãy thử:

1. Đặt legend theo `service` (nếu editor hỗ trợ). Quan sát tên từng series hiển thị.
2. Tạo một override theo tên cụ thể, ví dụ field có tên `checkout` trên bản Grafana đó; thay đổi **line width hoặc color** nếu visualization hỗ trợ.
3. Tạo override regex `^checkout$` để cùng chọn tên series đó nếu tên field đúng như vậy.
4. Đổi legend format hoặc thay đổi variable service trên bản thực hành; kiểm tra override có còn match không.
5. Trong **Inspect → Data**, xem labels/fields và xác nhận query không đổi giá trị chỉ vì thay line width.

**Lưu ý:** một số nguồn/transformations có thể hiển thị field name là `Value` kèm labels thay vì chỉ `checkout`. Ví dụ matcher ở bước 2/3 chỉ áp dụng **nếu tên thực tế đúng**. Học viên phải dựa trên danh sách fields trong editor, không coi tên giả định này là quy luật cứng của Prometheus.

### 13.1. Không dùng override để “so sánh” các đại lượng khác unit

Nếu Query A cho `req/s` và Query B cho `p95 latency ms`, cả hai được vẽ trên Time series, có thể dùng field overrides để gán Unit và axis riêng. Tuy nhiên, hãy cân nhắc **tách panel** hoặc dùng trục thứ hai có nhãn rõ. Chồng hai đường khác đại lượng trên cùng một trục Y không trở thành hợp lệ chỉ nhờ màu/legend.

Với tỷ lệ lỗi %, nên tính đúng tử/mẫu trong PromQL:

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Kết quả chỉ có ý nghĩa khi counter/labels tồn tại, cùng service/time window, mẫu số dương và missing series được xử lý đúng. Override Unit = % **không làm phép chia trở nên đúng**.

## 14. Field overrides với Loki, Tempo và các visualization chuyên biệt

### 14.1. Loki: số log lines/s và bảng log entries khác nhau

Loki log query có thể trả **dòng log** với timestamp, labels và message; LogQL metric query có thể trả số:

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

Đây là **log lines/giây**, không tự là **failed requests/giây**. Nếu dùng Time series cho kết quả LogQL metric, unit nên phản ánh đúng log lines/s. Override theo regex tên series hoặc theo Number có thể chỉnh decimals/color, nhưng không được đổi đơn vị nghiệp vụ sai.

Khi trình bày log entries dưới dạng **Table** (nếu datasource/visualization cung cấp), type matcher **String** có thể chọn nhiều fields như message, level, labels. Không áp một data link chứa text raw của **mọi** field string; có thể làm lộ message nhạy cảm hoặc tạo URL không hợp lệ. Chỉ liên kết các trường/ID đã được xác minh.

### 14.2. Tempo: fields trace ID/duration có mục đích khác nhau

Tempo trả dữ liệu traces/spans hoặc kết quả tìm trace. Nếu một Table hiển thị trace ID dạng string và duration numeric, có thể dùng overrides để định dạng duration theo đơn vị đúng hoặc gắn liên kết trace ID khi panel hỗ trợ.

Không đồng nhất **trace duration** với **span duration** hay p95 latency của toàn service. Các fields có thể có tên giống `duration` nhưng khác ý nghĩa và đơn vị, nên matcher `^duration$` hoặc Type Number có thể quá rộng. Dùng query alias rõ (`trace_duration_ms`, `span_duration_ms`) hoặc tách bảng.

Đừng biến dữ liệu trace ID thành số hoặc dùng regex tên field để suy rằng Tempo đã đo đầy đủ mọi request; sampling/search lag có thể làm tập trace được trả về khác tổng traffic.

## 15. Data links, tên hiển thị và quyền truy cập

Field overrides có thể thêm **data links** trên một field trong một số visualizations. Ví dụ field `service` của Table có thể mở dashboard chi tiết lọc đúng service, hoặc một trace ID có thể mở Tempo nếu đã cấu hình datasource và quyền.

Trước khi dùng data link:

1. Xác định **field nào thực sự chứa giá trị liên kết** (service, region, route hoặc trace ID).
2. Chọn matcher theo tên **chính xác** khi chỉ có một cột cần link, tránh type String chọn mọi cột text.
3. Bảo toàn **time range, environment, namespace và label context** bằng cơ chế biến của Grafana mà phiên bản hỗ trợ. Không tự gắn tên service hoặc time range cố định nếu dashboard có variables.
4. Xác minh **URL encoding** và cú pháp biến trong preview; nhãn có dấu `/`, khoảng trắng hoặc ký tự đặc biệt cần được truyền đúng.
5. Kiểm tra **quyền người xem** ở dashboard đích, Loki/Tempo/Prometheus. Link hiển thị được không bảo đảm quyền truy cập data source.
6. Không đưa **API token, cookie, email cá nhân, IP nhạy cảm hoặc raw log message** vào URL chia sẻ chỉ để tiện drilldown.

Một field override chọn bằng regex theo nhiều fields có thể vô tình gắn **cùng data link** vào những field không có ngữ nghĩa liên kết. Nên dùng **Field with name = service** hoặc một matcher cụ thể khác được xác minh.

## 16. Overrides trong dashboard JSON và provisioning

Khi dashboard được quản lý theo **Git/provisioning**, overrides thường nằm trong cấu hình **`fieldConfig.overrides`** của panel. Một JSON **minh họa cấu trúc** (không phải file dashboard đầy đủ) có thể như sau:

```json
{
  "fieldConfig": {
    "defaults": {
      "decimals": 2
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "error_rate_pct"
        },
        "properties": [
          {
            "id": "unit",
            "value": "percent"
          },
          {
            "id": "decimals",
            "value": 2
          }
        ]
      },
      {
        "matcher": {
          "id": "byRegexp",
          "options": "^p9[59]_duration_ms$"
        },
        "properties": [
          {
            "id": "unit",
            "value": "ms"
          }
        ]
      }
    ]
  }
}
```

Các định danh như `byName`, `byRegexp` và `unit` thể hiện dạng cấu hình phổ biến; trường/ID hoặc lựa chọn value có thể thay đổi theo bản Grafana, plugin và cách export. **Đừng xem snippet là cấu hình deployment dùng ngay**. Cần kiểm tra JSON do **phiên bản đang chạy** tạo, test visual và triển khai theo quy trình review/provisioning.

### 16.1. Những điều cần review khi thay đổi JSON

- Matcher theo tên có còn khớp field sau khi query SQL/legend đổi?
- Regex có thể chọn thêm fields do query mới trả về không?
- Unit ID/threshold values có đúng thang 0–100 hoặc 0–1?
- Các overrides có thuộc tính xung đột không?
- Có lộ URL nội bộ hoặc token trong data links không?
- Dashboard được provision có thể bị ghi đè bởi nguồn quản lý khi reload không?
- Quyền sửa dashboard của người học có đủ để lưu trực tiếp không, hay chỉ nên dùng bản sao?

**Không sửa file dashboard ngoài phạm vi bài được giao** trong bài thực hành tài liệu này. Trong hệ thống thực, người quản trị cần cập nhật đúng nguồn Git và kiểm tra thay đổi sau khi provisioning được đồng bộ.

## 17. Chẩn đoán: vì sao override không hoạt động như mong đợi?

| Biểu hiện | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
| --- | --- | --- |
| Override theo `error_rate_pct` không tác động | Field name thay đổi sau alias/transformations, hoặc matcher chọn sai field | Xem danh sách field trong editor/Inspect, kiểm tra alias |
| Regex `^p95_.*$` chọn quá nhiều fields | Tên fields cùng prefix nhưng đơn vị khác | Dùng regex có suffix unit, kiểm tra danh sách match |
| Regex không chọn gì | Sai pattern/escape, tên field khác, labels được render vào tên | Đối chiếu tên thật, thử mẫu exact đã biết |
| Chọn Type Number nhưng cột `"120"` không đổi | Datasource trả string | Chỉnh query CAST hoặc Convert field type có kiểm chứng |
| Cả Count và Error rate đều thành % | Đặt Unit Percent trong Standard options hoặc Type Number override quá rộng | Dời Unit vào matcher theo name/regex thích hợp |
| `p95_duration_ms` hiện `0.45 ms` nhưng phải `450 ms` | Query thực trả seconds hoặc alias/label sai | Xác minh phép quy đổi và tên field, không chỉ đổi Unit |
| Hai Queries A/B đều bị đổi Unit | Cùng field name `Value` | Đổi aliases/legend hoặc dùng matcher theo query nếu có |
| Đổi Display name rồi override khác không match | Tên dùng để match và tên hiển thị/trình tự thay đổi | Xem kết quả thật trên panel; ổn định query alias |
| Sau transformation mới bị sai unit | Transformation thay tên hoặc type | Kiểm tra trước/sau transformations, sửa matcher phù hợp |
| Một field khớp hai rules và hiển thị màu lạ | Quy tắc có thuộc tính tranh chấp | Giảm chồng lấn, kiểm tra thứ tự và từng property |
| Màu ngưỡng “xanh” khi No data | Mapping/fill zero hoặc phép tính sai | Kiểm tra raw query; phân biệt 0 và no-data |
| Time series vẫn không có đường | Query không có time/numeric field hoặc bị reduce | Xem DataFrame và query, không chỉ override |
| Data link mở sai service | Gắn link lên field không đúng, biến không truyền đúng | Xem URL generated, test labels/time range |
| Sau reload mất cấu hình | Chưa Save dashboard hoặc provisioning ghi đè | Kiểm tra quyền và nguồn quản lý |
| Regex áp lên thêm field mới sau deploy | Naming convention mở rộng không mong muốn | Review regex sau đổi schema/queries và test regression |

### 17.1. Một cách kiểm tra có kiểm soát

Khi thấy sai khác, không đổi hàng loạt các thuộc tính cùng lúc. Thực hiện:

1. Mở **Explore** với query gốc và cùng time range/variables.
2. Dùng **Panel Inspect → Data** kiểm tra fields, types, labels, values, số frames và timestamps.
3. Nếu panel dùng transformations, so sánh **đầu ra trước và sau** nếu phiên bản hỗ trợ, hoặc thử trên bản sao.
4. Tạm **loại một override** hoặc thay matcher bằng exact name trong bản thực hành; xem kết quả có đổi đúng field không.
5. Thêm lại regex/type từng bước và kiểm tra thuộc tính tranh chấp.
6. **Save và reload** để chắc rule bền vững; nếu do provisioning, kiểm tra nguồn cấu hình được phép thay đổi.

Nếu datasource báo **No data/401/timeout**, debug query/network/quyền trước. Field override không thể xử lý các lỗi đó.

## 18. Case study: một regex làm sai đơn vị của cả dashboard

Đội SRE có Table xem sức khỏe checkout, với các fields:

```text
requests
errors_5xx
error_rate_pct
cpu_usage_pct
p95_duration_ms
p99_duration_ms
```

Ban đầu, `error_rate_pct` và `cpu_usage_pct` đều dùng dữ liệu **0–100**; một override regex `^.*_pct$` với Unit **Percent (0–100)** hiển thị đúng. Sau một đợt thay đổi exporter, `cpu_usage_pct` được chuyển thành **tỷ lệ 0–1** nhưng tên field chưa đổi. Query trả `0.85` để chỉ **85%**, song bảng với Unit Percent (0–100) có thể hiện `0,85%`.

Người xem tưởng CPU không bị áp lực và không ưu tiên kiểm tra node. **Regex vẫn hoạt động đúng theo tên**; sai sót nằm ở việc **quy ước đặt tên không còn bảo đảm thang dữ liệu**.

Nhóm điều tra:

1. Trong **Inspect → Data**, xác nhận raw value `cpu_usage_pct=0.85`, còn `error_rate_pct=3.0`.
2. Kiểm tra định nghĩa metric từ backend và công thức query (CPU utilization trên thang 0–1).
3. Chọn một trong hai cách xử lý:
   - **Chuẩn hóa về 0–100 ở query** và bảo đảm tên field `cpu_usage_pct` phản ánh đúng.
   - Hoặc đổi alias thành `cpu_usage_ratio` và đặt một override **exact name** với Unit Percent (0–1), thu hẹp regex `^.*_pct$` về các fields thật sự dùng 0–100.
4. Kiểm tra mọi field match sau thay đổi, không chỉ hai cột đang có.
5. Lưu dashboard theo quyền/Git và thử lại một tình huống CPU cao có thật.

**Điều học được:** override không “hiểu” ý nghĩa của tên field. Regex có thể đúng về chuỗi nhưng **sai về nghiệp vụ** nếu nguồn dữ liệu đổi unit/thang. Cần quản lý **định nghĩa metric và quy ước field naming** như một hợp đồng của dashboard.

## 19. Bài thực hành tổng hợp và tiêu chí nghiệm thu

Xây một Table và một Time series từ dữ liệu Prometheus/SQL được phép sử dụng:

### Nhiệm vụ A — Table nhiều đơn vị

1. Hiển thị `service, requests, errors_5xx, error_rate_pct, p95_duration_ms, p99_duration_ms, last_seen`.
2. Đặt exact-name override cho `error_rate_pct` → Percent (0–100), 2 decimals.
3. Đặt regex override `^p9[59]_duration_ms$` → ms.
4. Dùng matcher **Number** cho một thuộc tính chung hợp lý; ghi rõ vì sao không chọn Unit chung cho tất cả numeric fields.
5. Thử thay tên `p99_duration_ms` thành `p99_seconds` ở **query thực hành** và giải thích tại sao regex không còn chọn đúng; khôi phục tên/định nghĩa chuẩn.

### Nhiệm vụ B — Time series và labels

1. Dùng query PromQL request rate theo `service`; chỉ vẽ `req/s`.
2. Đặt một override theo tên/regex để nổi bật một service bằng line style nếu có.
3. Đổi variable hoặc legend format, kiểm tra rule có còn chọn đúng series không.
4. Mở Inspect/Explore để chứng minh **raw request rate không bị thay đổi** chỉ vì cách vẽ khác.

### Nhiệm vụ C — Điều tra một kết quả bất thường

1. Một panel hiển thị `CPU = 0,85%` nhưng telemetry gốc là ratio `0.85`.
2. Tìm được matcher nào đang gán Percent (0–100), ghi lại field type, tên và unit thô.
3. Sửa query/alias hoặc override theo đúng thang và chứng minh kết quả là **85%**, không phải **0,85%**.
4. Giải thích vì sao đặt threshold màu đỏ ở 80 **không có ý nghĩa** khi field đang là ratio 0–1 nếu không đồng nhất thang.

### Tiêu chí nghiệm thu

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Bảng có ít nhất hai field khác đơn vị | Không bị áp cùng Percent/ms cho mọi number |
| Exact-name matcher | Chỉ tác động đúng field mong muốn |
| Regex matcher | Chọn đúng tập fields và không lan sang fields ngoài phạm vi |
| Type matcher | Chọn đúng kiểu thực tế; không chọn nhầm time/string |
| Đơn vị | Raw `3.0` của error rate hiện `3%`; raw `450` của p95 hiện `450 ms` |
| Transformations và labels | Đã xem cấu trúc output, tránh match sai sau đổi tên |
| Data links và permission | Không chứa token/raw IDs nhạy cảm, mở đúng ngữ cảnh |
| Readback cấu hình | Sau Save/reload, panel còn đúng matcher/units và không bị provisioning ghi đè |

## 20. Checklist và câu hỏi tự đánh giá

Trước khi hoàn thành một panel có field overrides, hãy tự kiểm tra:

- [ ] Tôi biết **query trả đúng giá trị, unit, thang, labels và time range** chưa?
- [ ] Tôi đã phân biệt **Standard options**, **Overrides** và **Transformations**?
- [ ] Tôi chọn **theo tên** khi field cụ thể có alias ổn định?
- [ ] Tôi chọn **theo regex** khi tập fields có naming convention đáng tin và pattern đủ hẹp?
- [ ] Tôi chọn **theo type** chỉ khi thuộc tính thực sự phù hợp với mọi field cùng kiểu?
- [ ] Tôi kiểm tra regexp có match field ngoài dự kiến hoặc không match field mới không?
- [ ] Tôi đã kiểm tra **xung đột giữa các rules**, nhất là Unit, Decimals, Thresholds và Color?
- [ ] Tôi biết **raw value** khác **giá trị đã format** ra sao, đặc biệt ratio 0–1 với percent 0–100?
- [ ] Tôi không dùng override để che **No data, null, NaN, query error hoặc thiếu series**?
- [ ] Tôi có thể giải thích hành vi matcher khi **hai queries cùng tên Value** hoặc legend thay đổi?
- [ ] Tôi đã dùng **Explore/Inspect** xác nhận field types, labels, timestamps và transformations?
- [ ] Data links có đúng key, time range, quyền truy cập và không lộ thông tin nhạy cảm?
- [ ] Dashboard được **Save/reload** hoặc cập nhật nguồn provisioning theo đúng quyền?

**Câu hỏi 1 — matcher:** Với các fields `requests`, `errors_5xx`, `error_rate_pct`, `p95_duration_ms`, `p99_duration_ms`, hãy chọn matcher phù hợp để đặt **ms chỉ cho hai phân vị** và **% chỉ cho tỷ lệ lỗi**. Giải thích vì sao dùng Type Number với Unit = ms là sai.

**Câu hỏi 2 — regex:** Regex `^.*_pct$` đang chọn `error_rate_pct` và `cpu_usage_pct`. Nếu field thứ hai bất ngờ chuyển từ thang 0–100 sang 0–1 mà giữ nguyên tên, xảy ra lỗi trình bày nào? Nêu hai hướng khắc phục có thể kiểm chứng.

**Câu hỏi 3 — trùng tên:** Query A trả `Value` = req/s, Query B trả `Value` = tỷ lệ %. Tại sao exact-name matcher `Value` không phân biệt chắc chắn được hai query? Bạn sẽ thiết kế tên field/panel hoặc matcher như thế nào?

**Câu hỏi 4 — type:** Một field `last_seen` hiển thị timestamp nhưng Inspect cho thấy type number (epoch milliseconds). Nếu muốn matcher theo type Time chọn nó, bạn cần kiểm tra/sửa điều gì? Vì sao chỉ đổi Display name thành “Last seen” là không đủ?

**Câu hỏi 5 — sự cố:** Sau khi thêm transformation `Reduce`, các fields `p95_duration_ms` không còn xuất hiện trong panel Time series. Hãy mô tả quy trình từ Explore → Inspect → transformations → override để phân biệt việc mất field/time series với regex không match.

**Ghi nhớ:** **Field override chỉ đáng tin khi matcher chọn đúng field**. Theo **tên** để nhắm chính xác, theo **regex** để quản lý một nhóm có quy ước tên ổn định, và theo **kiểu dữ liệu** cho thuộc tính thật sự dùng chung. Giá trị, đơn vị, mẫu số và thời gian phải được kiểm chứng ở query/data frame trước; màu, tên và định dạng chỉ là lớp hiển thị cuối cùng.

