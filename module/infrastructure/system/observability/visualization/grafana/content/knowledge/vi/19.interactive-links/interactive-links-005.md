# Phân biệt giá trị thô với giá trị đã định dạng

## Mục tiêu bài học

Một panel Grafana hiển thị tỷ lệ lỗi HTTP là **3,8%**. Người trực ca nhấp vào điểm dữ liệu và mở một dashboard chi tiết. Dashboard đích lại nhận `var-error_ratio=3.8%`, trong khi bộ lọc hoặc truy vấn đích kỳ vọng một giá trị số ở thang **0–1**, chẳng hạn `0.038`. Một data link khác lấy nhãn **“Critical”** thay cho mã số gốc `2`, khiến hệ thống nhận URL không tìm ra bản ghi. Liên kết nhìn có vẻ hợp lệ, nhưng **đã truyền giá trị trình bày thay vì giá trị có ý nghĩa cho máy xử lý**.

Grafana cho phép một giá trị mang nhiều dạng biểu diễn:

- **Giá trị thô (*raw value*)**: dữ liệu nền hoặc giá trị trường sau những phép xử lý đã được áp dụng, chưa qua bước định dạng hiển thị cuối cùng.
- **Giá trị đã định dạng (*formatted/display text*)**: cách người xem nhìn thấy giá trị sau khi áp dụng Unit, Decimals, Value mappings hoặc quy tắc biểu diễn tương ứng.
- **Giá trị số (*numeric value*)**: dạng số của giá trị nếu dữ liệu và ngữ cảnh hỗ trợ.
- **Thời điểm của điểm dữ liệu**: một thuộc tính khác với giá trị Y hoặc nhãn trạng thái.

Trong **Data links**, việc chọn biến nội suy nào có thể quyết định URL mang **0.038 hay “3.8%”**, **503 hay “Server error”**, **trace ID gốc hay một text đã cắt ngắn**. Cần hiểu rõ các dạng này trước khi thiết kế liên kết tương tác.

Bài thuộc chương **Liên kết tương tác** trong module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Phạm vi là thiết kế dashboard Grafana truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt rõ **raw value, formatted text, numeric value và timestamp** của một datapoint hoặc cell.
2. Dùng đúng các data-link variables phổ biến như `${__value.raw}`, `${__value.text}`, `${__value.numeric}` và `${__value.time}`, trong bối cảnh được hỗ trợ.
3. Nhận ra ảnh hưởng của **Unit, Decimals, Value mappings, Thresholds, Field overrides và Transformations** đối với giá trị.
4. Chọn dạng truyền qua URL phù hợp với **hợp đồng của dashboard/API đích**, thay vì dựa trên nhãn người dùng nhìn thấy.
5. Phân biệt **Data links** với **Dashboard links, Panel links**; phân biệt **data-point variables** với **dashboard variables**.
6. Xử lý mã trạng thái, phần trăm, thời lượng, kích thước, timestamps, strings, IDs và các giá trị null/missing.
7. Truyền đúng context theo **series label, row field, time range và trace ID** khi drill-down từ Prometheus sang Loki hoặc Tempo.
8. Kiểm tra **URL preview, Query inspector, Inspect → Data và Explore**, phát hiện lỗi do định dạng, encoding, scope hoặc quyền.
9. Thiết kế các ca kiểm thử để bảo vệ liên kết khi schema, value mapping, formatter hay provisioning thay đổi.

> **Quy tắc nền tảng:** **Giá trị người dùng nhìn thấy không nhất thiết là giá trị ứng dụng đích cần nhận.** Muốn liên kết đúng, trước tiên xác định **kiểu, đơn vị, thang đo và định danh thật** của dữ liệu, sau đó mới chọn biến data link thích hợp.

---

## 1. Một giá trị có nhiều lớp biểu diễn

Xét một sample HTTP error ratio:

```text
Data source / query result:    0.038
Field type:                    Number
Unit hiển thị:                 Percent (0.0–1.0)
Decimals:                      1
Giá trị nhìn thấy:             3.8%
Mã truyền vào API tính toán:   0.038
```

**Không có mâu thuẫn** giữa `0.038` và `3.8%`. Chúng biểu diễn cùng tỷ lệ nếu formatter chuyển từ fraction 0–1 sang percent 0–100.

Tuy nhiên, nếu API đích kỳ vọng phần trăm **0–100**, giá trị hợp lệ của nó lại là `3.8` **không kèm ký hiệu `%`**. Vì vậy, câu hỏi đúng không chỉ là “raw hay text?” mà là **“Đích kỳ vọng hợp đồng dữ liệu nào?”**

### 1.1. Luồng dữ liệu từ query đến link

```mermaid
flowchart TD
  A["Data source<br/>Prometheus / Loki / Tempo / SQL"] --> B["Query response<br/>fields + labels + timestamps"]
  B --> C["Transformations<br/>filter / calculate / convert / reduce"]
  C --> D["Field configuration<br/>Unit / Decimals / mappings / overrides"]
  D --> E["Hiển thị trong panel<br/>người dùng đọc được"]
  C --> F["Giá trị trường sau xử lý<br/>ngữ cảnh Data link"]
  D --> G["Formatted text<br/>ngữ cảnh hiển thị / link"]
  F --> H["Data link interpolation"]
  G --> H
  H --> I["URL / dashboard / API đích"]
  I --> J["Truy vấn theo hợp đồng của đích"]
```

Ở đây, “raw value” trong Data link thường có nghĩa là **giá trị chưa được formatter hiển thị của điểm/cell mà link đang tham chiếu**, **không nhất thiết là byte gốc mà exporter gửi**. Nếu transformation đã đổi `420` thành `0.42` hoặc đã tính ratio `0.038`, thì raw value của field kết quả mới có thể chính là **giá trị sau transformation**.

### 1.2. Ví dụ nhanh

| Dữ liệu dùng trong panel | Hiển thị có thể thấy | Raw value dùng khi liên kết | Điều cần kiểm tra |
| --- | --- | --- | --- |
| Error ratio `0.038` | `3.8%` | `0.038` | Formatter percent 0–1 |
| Latency `0.42` seconds | `420 ms` | `0.42` | Không đổi đơn vị chỉ vì text khác |
| Bytes `1048576` | `1 MiB` | `1048576` | Đơn vị nhị phân hay thập phân |
| Status code `503` | `Server error` | `503` | Value mapping có thể thay text |
| Priority `2` | `Critical` | `2` | Mã trạng thái và nhãn khác nhau |
| Trace ID `"00ab…"` | Text có thể bị cắt khi hiển thị | Chuỗi ID nguyên vẹn nếu field được giữ | Không cắt/convert ID khi truyền |
| Timestamp tại 10:10 UTC+07 | `08/12/2026 10:10` | Không suy ra từ giá trị Y | Dùng biến thời điểm thích hợp |

Đây là **ví dụ minh họa** về raw và formatted representation. Chuỗi cụ thể được Data link nội suy phụ thuộc field type, visualization, Grafana version, dữ liệu và formatter đang dùng.

---

## 2. Phân biệt Data link, Panel link và Dashboard link

Không phải mọi liên kết trong Grafana có cùng ngữ cảnh dữ liệu.

| Cơ chế | Nguồn kích hoạt | Có thể dùng gì? | Ví dụ |
| --- | --- | --- | --- |
| **Data link** | Click một điểm, series, cell/row được visualization hỗ trợ | Field/value/time của vị trí được click; dashboard variables | Click error ratio tại 10:10 để mở logs |
| **Panel link** | Link trên panel, không nhất thiết gắn một điểm cụ thể | Dashboard variables, time range, URL tĩnh/động được hỗ trợ | Mở runbook p95 latency |
| **Dashboard link** | Liên kết ở cấp dashboard | Current time range và template variables theo cấu hình | Từ Overview sang Service detail |

Biến `${__value.raw}` có ý nghĩa khi Data link nhận được **một value context**. Trong Dashboard link đơn thuần, không có datapoint nào được click nên không thể giả định luôn tồn tại `__value.raw`.

### 2.1. Vì sao Data link quan trọng hơn một URL tĩnh?

Time series có nhiều điểm, mỗi điểm mang:

- Timestamp.
- Value.
- Series name/labels.
- Có thể thêm field metadata.

Data link cho phép URL được hình thành theo **điểm cụ thể** mà người dùng chọn. Ví dụ click điểm của `payment-api` khi biến dashboard `service=All` cần mang **payment-api của series**, không phải danh sách All.

### 2.2. Data link không tự biết dữ liệu ở bảng khác

Một panel Time series có error ratio không tự biết trace ID của log row trong Loki. Muốn link trực tiếp tới trace:

- Điểm metrics phải có exemplar/trace context phù hợp, **hoặc**
- Link từ metric sang logs theo service/time, **rồi**
- Click log row chứa `trace_id` để mở Tempo.

Không nên lấy `${__value.raw}` của tỷ lệ lỗi và dùng làm trace ID chỉ vì nó là một giá trị được click.

---

## 3. Các biến quan trọng của Data link

Trong những ngữ cảnh Data link được Grafana hỗ trợ, các placeholder phổ biến bao gồm:

```text
${__value.raw}
${__value.text}
${__value.numeric}
${__value.time}
${__value.calc}

${__field.name}
${__field.labels.service}
${__data.fields["trace_id"]}

${service}
${environment}
${__url_time_range}
```

**Không phải mọi biến đều khả dụng với mọi visualization, điểm được click hay Grafana version.** Data link editor thường có gợi ý/variable picker; hãy chọn từ các biến thực sự có trong ngữ cảnh và xác minh preview.

### 3.1. `${__value.raw}` — giá trị thô

Đây là **giá trị không kèm định dạng hiển thị cuối cùng** của điểm/cell được chọn.

Ví dụ:

- Query trả `0.038`.
- Panel hiển thị `3.8%`.
- Một data link dùng `${__value.raw}` có mục đích truyền số gốc `0.038`, không truyền chữ `3.8%`.

**Ứng dụng:** API hoặc dashboard đích có khả năng nhận đúng raw representation và biết đơn vị/thang đo.

### 3.2. `${__value.text}` — biểu diễn dạng văn bản

Đây là **text representation** của giá trị theo ngữ cảnh hiển thị.

Ví dụ:

- Raw priority `2`.
- Value mapping `2 → Critical`.
- Text hiển thị có thể là `Critical`.
- Data link dùng text khi đích muốn **từ khóa hiển thị** `Critical`, nhưng không dùng nó để filter theo mã số `2`.

Dữ liệu hiển thị có thể chịu ảnh hưởng của Unit, Decimals và Value mappings. **Không nên xây logic điều tra phụ thuộc vào việc một string hiển thị chứa chính xác ký tự `%` hay một loại khoảng trắng** mà chưa kiểm tra URL preview ở Grafana version thực.

### 3.3. `${__value.numeric}` — dạng số

Trong ngữ cảnh có giá trị số, `${__value.numeric}` biểu diễn **numeric form**.

Điều cần nhớ:

- Với một raw Number như `0.038`, numeric form có thể trùng raw về giá trị.
- Với một String hoặc mapped text, không được giả định numeric form luôn tồn tại hay sẽ tự parse theo ý muốn.
- Numeric form **không tự chuyển fraction 0–1 thành phần trăm 0–100**.
- Numeric form **không tự đổi seconds sang milliseconds**.
- Không dùng nó để xử lý trace IDs, request IDs hoặc IDs có leading zeros.

Nếu mục tiêu là numeric threshold ở đích, xác nhận đích mong `0.038`, `3.8` hay `"3.8%"`, rồi mới quyết định có cần phép đổi scale ở query/transform/backend.

### 3.4. `${__value.time}` — thời điểm điểm dữ liệu

Đây là biến cho **timestamp gắn với value** trong ngữ cảnh được hỗ trợ, thường được biểu diễn thành Unix milliseconds.

Một điểm:

```text
Time: 2026-12-08T03:10:05Z
Value: 0.038
```

Có hai đại lượng độc lập:

- `${__value.raw}` → **giá trị Y**, 0.038.
- `${__value.time}` → **mốc thời gian của điểm**, không phải 0.038.

**Không** đưa timestamp vào tham số yêu cầu error ratio; cũng **không** lấy raw Y làm `from/to`.

Lưu ý: Ở Table, một cell không phải lúc nào cũng có cùng value-time context như điểm Time series. Nếu cần thời gian từ một cột cùng hàng, kiểm tra `${__data.fields["timestamp"]}` hoặc biến do data link editor gợi ý, thay vì giả định `__value.time` chắc có.

### 3.5. `${__value.calc}` — phép rút gọn được áp dụng

Một số visualizations, đặc biệt khi click giá trị rút gọn như Last/Mean/Max, có thể cung cấp ngữ cảnh calculation name. `${__value.calc}` là **thông tin về phép tính/aggregation trong ngữ cảnh**, **không phải numeric value thứ hai**.

Nếu Stat hiển thị **Last** của error ratio, thì metadata calculation cần được phân biệt với tỷ lệ lỗi `0.038`. Không dùng calculation name làm query value.

### 3.6. `${__field.name}` và `${__field.labels.service}`

Đây là các biến **field context**, không phải biến raw/text của numeric sample.

Ví dụ Time series trả:

```text
series label: service="payment-api", region="ap-southeast-1"
point value: 0.062
```

Một link muốn mở dashboard chi tiết cho service được click nên dùng **field label service** nếu nó còn tồn tại, không tự lấy `${__value.raw}` và coi 0.062 là service.

Nếu query dùng `sum without(service)` hoặc transformation xóa metadata label, `${__field.labels.service}` có thể không còn giá trị mong muốn.

### 3.7. `${__data.fields["trace_id"]}` — field khác cùng hàng

Trong Table logs, người dùng có thể click cell `message` nhưng muốn mở Tempo với trace ID ở cột `trace_id`. Một Data link có thể lấy giá trị cùng hàng bằng biến trường tương ứng nếu visualization và frame hỗ trợ.

Giữ trace ID dạng String gốc; giá trị text được render của một cell `message` không phải trace ID. Hãy xác minh tên cột, phép đổi alias/transform và row context thực tế.

---

## 4. Bảng chọn raw, text, numeric và time

| Mục tiêu của link đích | Nên cân nhắc | Không nên mặc định dùng |
| --- | --- | --- |
| Filter một metric theo numeric raw ratio | `${__value.raw}` hoặc `${__value.numeric}` nếu value numeric | `${__value.text}` chứa `%` |
| Hiển thị mô tả “tại điểm này là 3.8%” | Text representation | Raw 0.038 nếu người đọc cần % |
| API cần mã priority `2` | Raw code từ field | Text mapped `Critical` |
| Tìm kiếm severity theo chữ `Critical` | Text **chỉ khi đích định nghĩa đúng token này** | Raw 2 nếu API đích không hiểu |
| API cần thời gian epoch milliseconds | `${__value.time}` trong datapoint context | `${__value.raw}` của Y |
| Link Tempo cần trace ID | Field `trace_id` của row hoặc exemplar ID | Numeric value của latency |
| Link service detail cần tên service | Dashboard variable/field label/row field | Raw của error ratio |
| Link runbook dạng văn bản | Text nếu mô tả cần người đọc hiểu | Bắt buộc raw trong mọi trường hợp |
| API kỳ vọng số thời lượng tính bằng ms | Raw chỉ khi source đã là ms; nếu s thì đổi scale có kiểm chứng | “420 ms” formatted text |
| API kỳ vọng số bytes | Raw count bytes | Text `1 MiB` không parse chắc chắn |

**Không có quy tắc “raw luôn đúng” hoặc “text luôn đúng”.** Đúng nghĩa là **dữ liệu gửi đi khớp schema/kiểu/đơn vị của đích**.

---

## 5. Ảnh hưởng của Unit và Decimals

### 5.1. Percent: 0–1 so với 0–100

Một lỗi rất phổ biến là không biết raw ratio đang ở thang nào.

| Giá trị thực | Unit Grafana | Display ví dụ | Tham số nếu API nhận fraction | Nếu API nhận percent number |
| --- | --- | --- | --- | --- |
| `0.038` | Percent (0.0–1.0) | `3.8%` | `0.038` | `3.8` |
| `3.8` | Percent (0–100) | `3.8%` | `0.038` | `3.8` |
| `0.5` | Percent (0.0–1.0) | `50%` | `0.5` | `50` |
| `50` | Percent (0–100) | `50%` | `0.5` | `50` |

Hai panel có thể cùng hiển thị **3.8%** nhưng raw values của chúng là `0.038` và `3.8`. Nếu link đích dùng raw, chúng sẽ gửi **hai số khác nhau**.

**Bài học:** Hợp đồng dữ liệu phải ghi rõ `error_ratio_fraction` hay `error_percent`. Đừng đoán từ biểu đồ.

### 5.2. Duration: seconds và milliseconds

Giả sử Prometheus trả:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Kết quả `0.42` nghĩa là **0.42 seconds**. Formatter có thể hiển thị **420 ms** tùy Unit và magnitude.

Nếu API điều tra hiệu năng đích nhận `duration_ms`, tham số cần **420**, không phải `0.42` và cũng không phải chuỗi `420 ms`. Có thể chuẩn hóa giá trị numeric ở query/field riêng:

```promql
1000 *
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Biểu thức này tạo giá trị **milliseconds** nếu histogram bucket dùng seconds và phép tính hợp lệ. Đặt đúng Unit và phân biệt field đó với query gốc. Không chỉ dùng `${__value.text}` để “lấy số 420” vì text có thể kèm đơn vị hoặc bị làm tròn.

### 5.3. Bytes và đơn vị nhị phân

Nguồn metric:

```text
memory_bytes = 1048576
```

Khi dùng Unit IEC bytes, panel có thể hiện **1 MiB**. Link tới một API nhận `min_bytes` nên mang `1048576`, không mang `1 MiB`.

Nếu API nhận megabytes thập phân, cần quy tắc khác: 1 MiB không bằng 1 MB. **Không lấy display text rồi xóa ký tự `MiB` để đoán rằng raw bytes bằng 1.000.000.**

### 5.4. Decimals không nên làm mất độ chính xác

Một tỷ lệ thực:

```text
raw:     0.0000472
display: 0.00%    (nếu chọn 2 decimals theo format)
```

Nếu Data link dùng text để filter threshold, giá trị có thể bị **làm tròn thành gần 0**, khiến dashboard đích phân loại sai.

Nguyên tắc:

- **Hiển thị:** Làm tròn để người đọc dễ hiểu.
- **Tra cứu, so sánh, tính toán:** Dùng numeric/raw value đủ chính xác.
- **Report:** Ghi rõ quy ước làm tròn, đặc biệt với SLO/error budget.

Raw value không nhất thiết giữ vô hạn chữ số: datasource, transform và kiểu số cũng có giới hạn precision. Nhưng **không nên bỏ thêm chữ số chỉ vì lựa chọn Decimals để trình bày**.

### 5.5. Scientific notation

Một Number rất nhỏ có thể được trình bày dạng `4.72e-5` hoặc phần trăm với nhiều/ít chữ số. Một API numeric thường có thể xử lý dạng số khoa học nếu parser hỗ trợ, nhưng không nên giả định mọi URL validation chấp nhận cùng định dạng. Kiểm tra **numeric contract** của đích, không ép text formatter của Grafana làm API serializer.

---

## 6. Value mappings: mã gốc và nhãn thân thiện

Value mappings là nguyên nhân điển hình khiến `__value.text` có ý nghĩa khác `__value.raw`.

### 6.1. Ví dụ status code

Giả sử nguồn trả field numeric `health_code`:

| Raw code | Value mapping | Màu hiển thị có thể dùng |
| ---: | --- | --- |
| 0 | Healthy | Xanh |
| 1 | Degraded | Vàng |
| 2 | Critical | Đỏ |

Khi click cell hiển thị **Critical**:

- Raw value: `2`.
- Text representation có thể là `Critical`.
- Màu đỏ là **presentation**, không tự có mặt trong giá trị URL.
- Nếu dashboard đích filter theo `health_code=2`, dùng **raw/numeric code**.
- Nếu một trang runbook có anchor `#critical`, có thể dùng token dạng chữ, nhưng đừng dựa vào text chứa khoảng trắng/locale thay đổi.

### 6.2. Range mappings

Một field `latency_ms` có Value mappings:

```text
0–199 ms    → Fast
200–499 ms  → Elevated
≥500 ms     → Slow
```

Hai raw values `510` và `900` đều có thể hiển thị **Slow**. Nếu truyền text `Slow` cho API cần latency chính xác, bạn **mất thông tin**: hai events khác nhau trở thành cùng một token.

Mapping từ nhiều raw values sang một text không thể đảo ngược một cách chính xác.

### 6.3. Regex mappings

Một mapping theo regex có thể đổi chuỗi dài thành nhãn ngắn. Nếu chuyển đường dẫn `/api/orders/123` thành “Orders endpoint”, dùng text làm tham số `route` sẽ **không còn khớp đường dẫn gốc**. Nếu cần filter route template, truyền **route label/template thật**, không dùng display name được định dạng để đọc dễ.

### 6.4. Special value mappings

Mappings cho `null`, `NaN`, `Infinity` hoặc các giá trị đặc biệt có thể đổi text thành:

```text
No data
Unknown
Not available
```

Đây là **nhãn hiển thị**, không chứng minh raw value là chuỗi `"Unknown"` trong datasource.

Đặc biệt:

- Raw Number `0` khác null.
- `NaN` khác 0.
- Query không trả row khác row có field null.
- Data source query error khác dữ liệu null.

Link đích phải hiểu các trạng thái này; không tạo URL `status=Healthy` chỉ vì No value mapping đặt sai.

---

## 7. Thresholds và màu sắc không đổi raw data

Một Time series có thresholds:

```text
error_ratio < 0.01   → bình thường
error_ratio ≥ 0.01   → cảnh báo
error_ratio ≥ 0.05   → nghiêm trọng
```

Threshold có thể thay màu nền, đường, cell hoặc nhãn hiển thị tùy visualization. **Thông thường, threshold không thay con số được query trả về.**

Ví dụ raw `0.038` vẫn là `0.038` dù panel tô vàng và text hiển thị `3.8%`.

Nếu muốn URL `severity=warning`, cần **logic mapping severity có định nghĩa** (Value mapping, query hoặc tính toán), và kiểm tra text/value thực tế; không tự giả định màu vàng đã biến raw thành chữ `warning`.

### 7.1. Field overrides có thể khác nhau theo series

Một panel nhiều fields có thể có:

- `error_ratio` → Unit Percent (0.0–1.0).
- `latency_seconds` → Unit seconds.
- `queue_depth` → Unit count.

Nếu một Data link được áp cho nhiều fields và dùng `${__value.text}`, URL có thể mang **ba kiểu text khác nhau** theo field được click. Một API nhận `value` phải biết **metric identity** và **unit** tương ứng.

### 7.2. Override theo tên bị thay đổi sau Transform

Nếu field `error_ratio` đổi alias thành `Errors` sau transformation, một override chỉ match tên cũ có thể không áp Unit Percent. Data link text từ một series bỗng đổi từ `3.8%` sang `0.038`; URL hoặc runbook hiển thị bị ảnh hưởng.

Tránh dùng formatted text làm định danh kỹ thuật. Audit overrides/aliases và test liên kết sau mỗi thay đổi schema.

### 7.3. Giữ metadata cạnh giá trị

Một URL điều tra có thể cần:

```text
metric=error_ratio
value=0.038
unit=fraction
service=checkout-api
timestamp=...
```

Truyền raw **kèm ngữ nghĩa** dễ kiểm tra hơn chỉ truyền `value=3.8%` mà đích không biết mẫu số/scale.

---

## 8. Formatted text có thể không duy nhất và không ổn định

Giả sử raw values:

| Raw | Display khi làm tròn 1 decimal |
| ---: | --- |
| 1.21 | 1.2 |
| 1.24 | 1.2 |
| 1.25 | 1.3 tùy quy tắc làm tròn |
| 1.249 | 1.2 hoặc 1.25 tùy Decimals |

Nếu dùng text để làm khóa tra cứu, nhiều raw values có thể **trùng cùng display value**. Ngược lại, cùng raw value có thể hiển thị khác khi:

- Đổi Unit.
- Đổi Decimals.
- Đổi locale hoặc ký tự phân cách.
- Thêm Value mappings.
- Đổi ngôn ngữ label.
- Di chuyển panel sang visualization khác.
- Cập nhật Grafana hoặc plugin.
- Đổi Field overrides.

**Khóa cần ổn định theo dữ liệu, không theo presentation.** Để tìm request, dùng request ID; để tìm trace, dùng trace ID; để lọc service, dùng label value. Không chọn một chuỗi hiển thị có thể thay đổi như “p95 = 420 ms” làm khóa.

---

## 9. Phân biệt giá trị field được click với các dashboard variables

Một dashboard có biến:

```text
environment = prod
service = All
region = ap-southeast-1
```

Time series có hai đường:

```text
checkout-api  error_ratio=0.038
payment-api   error_ratio=0.062
```

Người dùng click **payment-api**, giá trị 0.062.

Ba ngữ cảnh khác nhau:

1. `${service}`: lựa chọn **dashboard variable** — ở đây là All hoặc danh sách theo cấu hình.
2. `${__field.labels.service}`: label của **series được click** — kỳ vọng payment-api nếu query giữ label này.
3. `${__value.raw}`: giá trị **của điểm được click** — 0.062.

Đưa `${service}` vào tham số `var-service` của dashboard đích có thể khiến đích mở **tất cả services**, trái ý định drill-down một series. Đưa `${__value.raw}` vào `var-service` thì còn sai hơn: đích nhận `0.062` như tên service.

### 9.1. Bảng chọn dữ liệu để truyền

| Tham số đích | Nguồn đúng khi click payment-api |
| --- | --- |
| `var-environment` | Dashboard variable `environment` |
| `var-service` | Label service của series hoặc row field |
| `var-region` | Field label hoặc dashboard variable, theo ngữ nghĩa |
| `selected_error_ratio` | Giá trị raw/numeric của điểm |
| `selected_time` | Timestamp của điểm |
| `trace_id` | **Không có** nếu series metrics không mang trace context |

### 9.2. Labels có thể bị mất khi aggregation

Ví dụ query:

```promql
sum (
  rate(http_requests_total{
    service=~"checkout-api|payment-api",
    status=~"5.."
  }[5m])
)
```

Query này gộp về một series **không còn label service**. Một Data link dùng `${__field.labels.service}` có thể không nội suy được giá trị.

Nếu cần drill-down theo service:

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"checkout-api|payment-api",
    status=~"5.."
  }[5m])
)
```

Output giữ service label. Không dùng formatter của numeric value để “tạo lại” label đã bị query loại bỏ.

### 9.3. Field name không luôn bằng label value

`${__field.name}` có thể là `Value`, `error_ratio` hoặc tên alias do datasource/transformations tạo. Nó **không nhất thiết** là service. Dùng đúng label/row field khi cần định danh.

---

## 10. Data link với Table: click một cell nhưng lấy nhiều trường cùng hàng

Một Table logs có:

| Time (UTC) | service | http_status | duration_ms | trace_id |
| --- | --- | --- | ---: | --- |
| 03:10:05 | checkout-api | 503 | 420 | `4bf92f3577b34da6a3ce929d0e0e4736` |
| 03:10:06 | payment-api | 200 | 73 | `11111111111111111111111111111111` |

Người dùng click ô **duration_ms=420** để mở trace. Dùng `${__value.raw}` sẽ truyền **420** — đó là độ trễ, **không phải trace ID**.

Muốn lấy trace ID của hàng:

```text
${__data.fields["trace_id"]}
```

Các tình huống cần kiểm tra:

- Field `trace_id` có thực sự còn trong data frame sau transformations?
- Tên field có bị đổi thành `Trace ID`?
- Có hai fields cùng tên từ các queries khác nhau?
- Link được gắn với đúng cell/row context?
- Giá trị trace ID có đầy đủ, không bị cắt ngắn như ở giao diện?
- Một row có trace ID null thì link hoạt động thế nào?
- Grafana version/plugin có hỗ trợ cú pháp lấy field theo tên ở ngữ cảnh đó không?

### 10.1. Chuỗi ID không nên chuyển thành Number

Trace ID, span ID, request ID, tài khoản hoặc route ID thường là **identifiers**, không phải đại lượng số.

```text
Trace ID gốc:  00ab17...
Convert Number: có thể lỗi, mất số 0 đầu, mất chữ số hoặc đổi biểu diễn
```

Một ID dài vượt giới hạn số nguyên an toàn của kiểu số được dùng có thể bị sai precision. Hãy giữ String nguyên vẹn, dùng raw field value hoặc field-based link phù hợp.

### 10.2. Click status code

Với Table status `503` được map hiển thị thành `Server error`:

- Để truy vấn Loki `http_status=503`, truyền **raw 503** hoặc row field status code.
- Để mở tài liệu giải thích trạng thái HTTP, có thể dùng một URL dựa trên code 503.
- Để hiển thị tiêu đề `“Logs for Server error”`, text representation có thể hữu ích.
- Nếu status là String `"503"`, `__value.numeric` không phải lựa chọn bắt buộc; đích có thể cần raw string chính xác.

---

## 11. Thời gian trong Data links: giá trị Y, timestamp điểm và time range

Cần tách ba khái niệm:

- **Y value:** Giá trị số của điểm được click, ví dụ `0.038`.
- **Point time:** Thời điểm của điểm, ví dụ `2026-12-08T03:10:05Z`.
- **Dashboard time range:** Khoảng hiện tại, ví dụ `03:00–03:30 UTC`.

Không cái nào tự thay thế cái nào.

### 11.1. `${__value.time}` không phải `${__url_time_range}`

| Variable | Ý nghĩa |
| --- | --- |
| `${__value.time}` | Thời điểm gắn với datapoint/cell nếu có |
| `${__url_time_range}` | Khoảng thời gian hiện tại để đưa vào URL trong link context hỗ trợ |
| `${__from}` | Mốc bắt đầu time range ở ngữ cảnh hỗ trợ |
| `${__to}` | Mốc kết thúc time range ở ngữ cảnh hỗ trợ |

Một dashboard đích dùng time picker thường cần **from/to** hoặc một khoảng được truyền theo cấu hình links. Gửi riêng timestamp điểm vào `from` mà không đặt `to` có thể làm cửa sổ tìm kiếm không như mong muốn.

### 11.2. Chọn giữ nguyên range hay zoom quanh điểm?

**Giữ dashboard range** khi điều tra xu hướng: ví dụ lỗi tăng trong 30 phút, muốn xem logs cả khoảng.

**Zoom quanh point** khi cần xem request cụ thể: ví dụ ±5 phút quanh spike.

Không mặc định chèn phép toán như `${__value.time}-300000` vào URL và tin Grafana sẽ tự thực hiện phép trừ trong template. Grafana variable interpolation **không phải môi trường JavaScript toán học tùy ý**. Chỉ dùng tính năng time range/link editor hoặc công thức được tài liệu phiên bản hỗ trợ; nếu cần tính cửa sổ động, có thể làm ở trang đích/backend được kiểm soát.

### 11.3. Unix milliseconds và định dạng ngày

Một timestamp biểu diễn ISO:

```text
2026-12-08T03:10:05Z
```

Có thể được gửi trong URL dưới dạng epoch milliseconds theo data-link time variable. **Không được nhầm với epoch seconds hoặc nanoseconds**. Nếu API đích nhận seconds, cần chuyển theo hợp đồng. Không lấy display text `“08/12/2026 10:10”` làm timestamp kỹ thuật khi timezone/seconds/milliseconds quan trọng.

### 11.4. Timezone hiển thị không thay instant

`2026-12-08T03:10:05Z` và `2026-12-08T10:10:05+07:00` là cùng instant. Dashboard timezone có thể khiến text khác nhau. Nếu Data link truyền raw time/epoch đúng, đích nên hiểu cùng một sự kiện; nếu truyền text không có offset thì hai hệ thống dễ diễn giải lệch bảy giờ.

---

## 12. URL encoding khác định dạng giá trị

Đây là **hai bước độc lập**:

1. **Lựa chọn giá trị:** Raw, text, numeric, timestamp, label hay field value nào?
2. **Mã hóa khi đưa vào URL:** Dùng URL encoding/query parameter handling để bảo toàn ký tự đặc biệt.

Một giá trị String hợp lệ như:

```text
route = /api/v2/orders/{orderId}/confirm?source=mobile&retry=1
```

không nên ghép nguyên vào URL query string mà không mã hóa. Ký tự `?`, `&`, `#`, `%`, dấu cách, Unicode và `=` có thể thay cấu trúc URL.

### 12.1. Hai lỗi thường nhầm

**Lỗi A — Chọn nhầm representation**

```text
Raw error_ratio: 0.038
Text display: 3.8%
API cần fraction: 0.038
```

Dùng text gây sai contract dù mã hóa URL hoàn hảo.

**Lỗi B — Chọn đúng representation nhưng không encode**

```text
Raw route: /checkout?channel=web&country=VN
```

Dùng raw string không encode khiến tham số `country` có thể bị tách ra ngoài giá trị route.

**Giải pháp:** Chọn đúng value **và** mã hóa thành phần URL theo ngữ cảnh.

### 12.2. Dashboard variable formatter không phải `__value.raw`

Grafana hỗ trợ các định dạng cho **dashboard variables**, chẳng hạn:

```text
${service:regex}
${service:sqlstring}
${service:text}
${service:percentencode}
${service:queryparam}
${service:raw}
```

Cú pháp `${service:raw}` là **format option của biến dashboard `service`**. Nó **khác hoàn toàn** với `${__value.raw}` là **giá trị thô của điểm/cell** trong data link.

Không thể thay:

```text
${__value.raw}
```

bằng:

```text
${service:raw}
```

mà mong hai kết quả như nhau: một biến lấy datapoint, một biến lấy selection của dropdown.

### 12.3. Ví dụ query parameters của dashboard đích

Grafana dashboard URLs thường dùng tên tham số:

```text
var-service=checkout-api
var-environment=prod
from=...
to=...
```

Một template link minh họa:

```text
/d/service-detail/service-detail?var-service=${__field.labels.service}&${environment:queryparam}&${__url_time_range}
```

**Cần kiểm tra template này trên phiên bản thật:** một số formatter queryparam có thể sinh sẵn `var-environment=...`; việc nối trực tiếp vào URL cùng với field-label interpolation cần được **encode và kiểm tra preview**. Không mặc định các placeholder trong mọi link editor được xử lý giống nhau, đặc biệt với special characters.

### 12.4. Multi-select và All

Một biến `service` chọn hai values có thể cần **nhiều query parameters**:

```text
var-service=checkout-api&var-service=payment-api
```

Đừng tự ghép `"checkout-api,payment-api"` rồi coi chắc chắn tương đương. Dùng tính năng include template variables hoặc formatter phù hợp như `:queryparam` **khi link context hỗ trợ**, và kiểm tra URL thực.

Khi dashboard variable `service=All` mà muốn drill-down đúng **series vừa click**, dùng field label của series, không truyền All vào `var-service`.

### 12.5. Tránh double encoding

Một giá trị được URL-encoded trước khi đưa vào một cơ chế link tiếp tục encode có thể xuất hiện ký tự `%25` thay vì `%`. Hãy kiểm tra **URL cuối** mà trình duyệt mở, không chỉ chuỗi mẫu trong editor.

Không tự khẳng định Grafana luôn encode hoặc không encode mọi biến: hành vi phụ thuộc vị trí link, formatter, version và cách xây URL.

---

## 13. Thiết kế liên kết theo hợp đồng của đích

Một link đúng cần **định nghĩa tham số** chứ không chỉ một template.

### 13.1. Bảng hợp đồng đơn giản

| Parameter | Type đích | Ý nghĩa | Nguồn đề xuất |
| --- | --- | --- | --- |
| `service` | String | Label value thật | Field label hoặc row field |
| `environment` | String | Env code `prod` | Dashboard variable value |
| `metric` | String | Tên metric chuẩn | Field/query metadata đáng tin |
| `value` | Number | Raw fraction 0–1 | Numeric/raw value nếu hợp lệ |
| `timestamp_ms` | Integer | Unix ms tại point | Point time variable trong context hỗ trợ |
| `from`, `to` | Time range | Khoảng xem | Dashboard link time range |
| `trace_id` | String | Trace ID nguyên vẹn | Data field cùng row/exemplar |
| `status_code` | String/Integer | HTTP code theo API | Raw status field |

Khi một parameter có nhiều cách hiểu, đổi tên để rõ đơn vị:

- `latency_seconds` thay vì `latency`.
- `latency_ms` nếu số được chuẩn hóa sang ms.
- `error_ratio_fraction` thay vì `error_rate` nếu API cần fraction 0–1.
- `timestamp_ms` để tránh nhầm epoch seconds.
- `route_template` để phân biệt raw URL có request IDs.

### 13.2. Khi đích chỉ chấp nhận formatted text

Một hệ thống ticket/report có thể chỉ cần mô tả “HTTP 5xx = 3.8%”. Khi đó dùng formatted text có ý nghĩa vì người đọc là đích chính, không phải parser tính toán.

Nhưng nếu link còn dùng cùng text làm filter SQL/PromQL, nên tách:

```text
label = "HTTP 5xx = 3.8%"    (dùng cho người)
value = 0.038                (dùng cho query, nếu contract yêu cầu)
```

Không nên bắt API phải parse ngược một câu mô tả mà người vận hành có thể đổi bằng Unit/Decimals.

---

## 14. Kịch bản Prometheus: từ HTTP 5xx ratio sang dashboard chi tiết

### 14.1. Query đo ratio dạng fraction

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Kết quả là Number theo fraction trong trường hợp số liệu hợp lệ. Ví dụ:

| service | Raw fraction | Text nếu Unit Percent (0.0–1.0) |
| --- | ---: | --- |
| checkout-api | 0.038 | 3.8% |
| payment-api | 0.062 | 6.2% |

**Không tự bảo đảm** mọi service đều xuất hiện: nếu một vế thiếu series, vector matching có thể không tạo kết quả; nếu mẫu số 0, ratio có thể không hữu dụng.

### 14.2. Thiết kế liên kết

Khi click payment-api:

- Lấy `service` từ field label.
- Lấy value raw fraction từ `${__value.raw}` hoặc numeric form phù hợp.
- Lấy point time hoặc dashboard time range theo nhu cầu.
- Giữ environment `prod`.

Một URL đích có thể có semantics:

```text
/dashboard-detail
  ?var-service=payment-api
  &var-environment=prod
  &selected_error_ratio_fraction=0.062
  &from=...
  &to=...
```

Đây là **minh họa schema**, không phải một URL Grafana có thể copy nguyên mọi dòng. Dashboard đích phải có các biến tên tương ứng, hoặc dịch tham số sang cấu hình được hỗ trợ.

### 14.3. Hai cách link sai

**Sai 1 — Gửi text vào numeric field**

```text
selected_error_ratio_fraction=6.2%
```

Đích kỳ vọng Number fraction nhưng nhận text với dấu `%`.

**Sai 2 — Lấy dashboard variable service trong lúc chọn All**

```text
var-service=All
```

Đích không còn biết bạn click payment-api.

### 14.4. Khi muốn tạo threshold filter

Nếu dashboard đích nhận `min_error_ratio_fraction`:

- Raw value `0.062` có thể là ngưỡng được click.
- Không dùng display text `6.2%` trừ khi đích đã định nghĩa parser.
- Nếu đích filter theo percent number `6.2`, cần đổi scale tường minh ở nơi phù hợp.
- Kiểm tra Number precision và dấu thập phân, nhất là các điểm có tỷ lệ rất nhỏ.

### 14.5. Cảnh báo về đồ thị đã aggregate

Query `sum by(service)` giữ label service; nếu đổi thành `sum(...)` không label, không còn service field label cho Data link. Tên panel hoặc dashboard variable không thể khôi phục identity đã mất một cách đáng tin nếu người dùng đang xem All.

---

## 15. Kịch bản Loki: status text, log message và route

### 15.1. Log JSON ví dụ

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "environment": "prod",
  "route": "/checkout",
  "http_status": 503,
  "duration_ms": 420.5,
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Table có thể được tạo từ Loki query và các transformations phù hợp để có fields riêng. `http_status` là Number trong JSON trên; `message` là String; `trace_id` là String.

### 15.2. Mapped status

Panel Table hiển thị status `503` thành **Server error** bằng Value mapping.

Khi click status để mở dashboard Logs by status:

- Nếu đích dùng `http_status="503"`, lấy raw status code.
- Nếu đích dùng danh mục `category=server-error`, đó là **mapping nghiệp vụ** khác, cần quy tắc rõ.
- Nếu dùng `${__value.text}` gửi `Server error` vào Loki selector, selector có thể **không tìm thấy log nào** vì logs lưu mã 503 chứ không có chữ Server error.

### 15.3. LogQL ví dụ ở đích

Nếu log có status dưới dạng JSON field và dùng parser phù hợp, một truy vấn có thể lọc:

```logql
{environment="prod",service="checkout-api"}
| json
| http_status = 503
```

Cú pháp lọc cụ thể phụ thuộc kiểu field/LogQL mode và cấu trúc log; đừng tự xây query từ giá trị URL không được kiểm soát.

Nếu cần tìm theo raw route:

```logql
{environment="prod",service="checkout-api"}
| json
| route="/checkout"
```

Route có dấu `/` không vấn đề khi nằm trong LogQL string đúng cách, nhưng khi truyền route qua URL phải **encode** thích hợp. Đừng biến route template thành text “Checkout endpoint” rồi kỳ vọng filter raw log vẫn đúng.

### 15.4. Từ log row sang Tempo

Data link cần **trace_id của row**, không dùng `${__value.raw}` nếu người dùng click status hoặc duration. Chỉ khi click trực tiếp cell trace_id và data link gắn đúng field, raw value mới có thể chính là ID cần truyền.

---

## 16. Kịch bản Tempo: raw ID chính xác quan trọng hơn text đẹp

Trace IDs và Span IDs là **định danh**, không phải giá trị đo lường.

### 16.1. Những gì không được làm với trace ID

- Không Convert String → Number.
- Không làm tròn.
- Không lấy text đã bị truncate bằng ellipsis `…`.
- Không thay chữ hoa/thường nếu không hiểu contract của ID.
- Không bỏ leading zeros.
- Không dùng Duration hoặc Error ratio numeric value làm trace ID.
- Không tạo URL chưa encode khi ID/metadata có ký tự đặc biệt.

### 16.2. Link theo trace ID có thể thành công về URL nhưng vẫn không tìm được trace

Nguyên nhân:

- Trace bị sampling.
- Ingestion chậm hoặc pipeline drop.
- Trace hết retention.
- Tenant/data source sai.
- Trace ID bị sai/mất khi transform.
- Time range tìm kiếm không liên quan.
- Người dùng không có quyền xem Tempo.

**Không tìm thấy trace không chứng minh request không tồn tại.** Đừng sửa bằng cách đổi raw ID thành text của một field khác.

### 16.3. Một log có thể liên kết nhiều spans

Nếu mục tiêu là mở trace để điều tra, Data link theo `trace_id` rõ nghĩa hơn việc join một row log với toàn bộ spans (dễ nhân bản log count). Kiểm chứng **trace ID chính xác** trước khi kết luận về data source.

---

## 17. Cú pháp placeholder và cấu hình trong panel

Các bước tổng quát, tùy Grafana version:

1. Mở dashboard có data source/query và một panel với dữ liệu thực.
2. Chọn **Edit panel**.
3. Chọn **Data links** trong phần cấu hình phù hợp với visualization/field.
4. Thêm link mới; đặt tiêu đề mô tả đích, ví dụ `Investigate raw error ratio`.
5. Chọn URL đích do tổ chức kiểm soát.
6. Sử dụng **variable picker** hoặc cú pháp được bản Grafana hỗ trợ để tham chiếu dữ liệu được click.
7. Nếu cần truyền dashboard variables/time range, dùng tùy chọn link editor hoặc format phù hợp.
8. Lưu panel và dashboard.
9. Click **dữ liệu thật**: một điểm, một cell hoặc một giá trị Stat.
10. Kiểm tra URL preview/kết quả link trước khi coi là hoàn thành.
11. Thử sau khi đổi Unit, Value mapping, Decimals và lựa chọn variables.
12. Kiểm tra quyền, tenant và time range ở dashboard đích.

### 17.1. Không phải mọi visualization cho cùng các placeholders

Một Time series có datapoint rõ timestamp; một Stat có thể chỉ còn một giá trị rút gọn; một Table có cell/row context; một Logs panel có cấu trúc log khác. Đừng dựa trên một công thức URL rồi gắn đồng loạt cho mọi visualization.

### 17.2. Multiple data links

Khi panel có nhiều links, người dùng có thể thấy menu chọn link khi click. Đặt tên để phân biệt:

- `Open logs for service/time`.
- `Open trace from trace_id`.
- `Explain numeric error ratio`.
- `Open service runbook`.

Không tạo hai link giống tên nhưng một link truyền raw và link kia truyền text mà không giải thích; đây là nguồn nhầm lẫn khi điều tra khẩn cấp.

### 17.3. One click links

Một số visualizations có tùy chọn mở link chỉ với một cú nhấp hoặc tạo action trực tiếp. Hãy kiểm tra hành vi tương tác để không khiến người dùng bấm nhầm external URL, và không tự tin rằng trường giá trị được click luôn giống nhau giữa các visualizations.

---

## 18. Xem URL cuối trước khi kết luận link đúng

Một template URL **không phải** bằng chứng URL đã nội suy đúng.

### 18.1. Dữ liệu đầu vào thử nghiệm

```text
environment = prod
service = checkout-api
error_ratio (Number) = 0.038
Unit = Percent (0.0–1.0)
Decimals = 1
display text = 3.8%
```

### 18.2. Kết quả mong đợi

Nếu đích cần fraction:

```text
...&service=checkout-api&error_ratio_fraction=0.038
```

Nếu đích cần text để đưa vào ticket description:

```text
...&description=HTTP%205xx%20is%203.8%25
```

Chuỗi `%25` trong URL được mã hóa để biểu diễn ký hiệu `%`. Đây là **minh họa URL encoding**, không phải lời bảo đảm Grafana luôn tạo đúng chuỗi đó khi dùng bất kỳ placeholder nào.

### 18.3. Những thứ cần soi

- Tên tham số có đúng schema đích không?
- Raw value có đúng type và scale không?
- Text value có bị format hoặc làm tròn không?
- Có dấu `&` làm vỡ giá trị tham số?
- Có dấu `%` chưa encode hoặc bị double encoding?
- Có `var-service=All` dù click một series cụ thể?
- Có `from/to` hợp lệ và đúng múi giờ/epoch scale?
- Truy vấn đích có nhận String `"503"` hay Number `503`?
- Có secret hoặc PII nào bị lộ trong URL không?
- Trình duyệt có điều hướng sang tenant/datasource đúng không?

### 18.4. URL preview không thay thế kiểm tra dữ liệu đích

Một link mang `error_ratio_fraction=0.038` có thể nhìn đúng nhưng dashboard đích lại dùng filter theo **percent 0–100** và loại hết dữ liệu. Phải xác nhận cả **request/URL** lẫn **cách đích diễn giải**.

---

## 19. Raw sau Transformation khác raw gốc của data source

Một lỗi chẩn đoán khác là nghĩ `__value.raw` luôn bằng giá trị exporter gửi.

### 19.1. Ví dụ biến đổi scale

Dữ liệu gốc:

```text
latency_seconds = 0.42
```

Transformation hoặc query mới tạo:

```text
latency_ms = latency_seconds × 1000 = 420
```

Nếu Data link được gắn trên **field kết quả `latency_ms`**, raw của field đó có thể là **420** — hoàn toàn khác raw `0.42` ở field ban đầu.

Hỏi:

- Field nào được click?
- Link gắn với field gốc hay field tính mới?
- Transformations đã diễn ra theo thứ tự nào?
- Query inspector thấy gì?
- Inspect → Data ở giai đoạn nào?
- Unit của field kết quả là gì?

### 19.2. Reduce

Một Time series có 300 samples `error_ratio`, sau Reduce thành **Max** = 0.062. Stat hiển thị **6.2%**. Raw value của Stat có thể là `0.062`, **không phải từng sample ban đầu**. Nó là kết quả tính Max.

Nếu link đích cần **thời điểm cụ thể tạo ra Max**, chỉ có raw 0.062 là không đủ. Reduce Max không nhất thiết giữ timestamp của sample đạt Max trong Data link context. Cần query/transform được thiết kế trả cả timestamp, hoặc mở Explore với range gốc để tìm điểm tương ứng.

### 19.3. Join/Merge có thể làm đổi field identity

Sau Join by field hoặc Merge series/tables:

- Một field có thể được đổi tên.
- Có thể có hai fields cùng tên và được disambiguate.
- Labels có thể không còn như trước.
- Row được click có thể chứa dữ liệu của nhiều nguồn, nhưng không bảo đảm từng field có cùng grain nếu join sai.

Không lấy `${__value.raw}` của cột `error_ratio` rồi suy ra giá trị đó trực tiếp đến từ Prometheus query B; nó có thể là output calculation A/B, và có thể sai nếu join misaligned.

### 19.4. Query inspector và Inspect Data không luôn cùng lớp

- **Query inspector** giúp kiểm tra requests/responses từ data source.
- **Inspect → Data** giúp kiểm tra data frames ở một giai đoạn hiển thị; tùy UI có thể đã áp transformations hoặc có tùy chọn đổi chế độ.

Nếu raw của Data link không khớp tưởng tượng, so **raw response → transformation output → field value → display text** theo đúng thứ tự.

---

## 20. Khi nhãn trạng thái khác mã: thiết kế hai links riêng

Một dashboard Table có:

| service | health_code | mapped label |
| --- | ---: | --- |
| checkout-api | 2 | Critical |
| payment-api | 1 | Degraded |
| catalog-api | 0 | Healthy |

Mục tiêu có hai loại link.

**Link A — Filter technical events**

Đích nhận `health_code=2`. Nguồn phù hợp: raw code Number hoặc field status-code gốc.

**Link B — Mở runbook giải thích**

Đích có nội dung `critical` hoặc trang dùng token text được định nghĩa. Nguồn có thể là label text, **nhưng cần chuẩn hóa token** thay vì phụ thuộc nhãn hiển thị có thể đổi thành `Nghiêm trọng` trong một bản dịch.

### Thiết kế tốt hơn

Lưu riêng:

```text
status_code  = 2
status_token = "critical"
status_label = "Nghiêm trọng"
```

- `status_code`: máy/API.
- `status_token`: URL slug ổn định, không dịch.
- `status_label`: người dùng.

Không dùng Value mapping làm cơ chế tạo một slug mang tính API contract nếu mapping được xem là tùy biến giao diện.

---

## 21. Giá trị null, NaN, No data và số 0

### 21.1. Bốn trạng thái khác nhau

| Tình huống | Ý nghĩa | Data link |
| --- | --- | --- |
| Number `0` | Giá trị số không | Truyền 0 nếu đích nhận giá trị này |
| Field `null` | Thiếu giá trị ở row/point | Tránh truyền như 0 không có căn cứ |
| `NaN` / Inf | Kết quả số không hữu hạn/không xác định | Đích phải có quy tắc hợp lệ riêng |
| Không có row/series | Không có datapoint để click | Data link theo point có thể không xuất hiện |
| Query lỗi 403/timeout | Không xác nhận được dữ liệu | Không chuyển thành “healthy” |

### 21.2. Text mapping của null không làm null thành String

Một Value mapping có thể hiển thị null là **Unknown**. Điều đó không có nghĩa source đã trả chuỗi `"Unknown"`. Nếu đích nhận enum `missing`, cần định nghĩa xử lý thiếu tường minh, không chỉ lấy text hiện tại.

### 21.3. Một zero hợp lệ không phải no data

Trong error count, `0` có thể là không có lỗi trong cửa sổ đo **nếu telemetry đầy đủ**. Raw zero là một giá trị số hợp lệ để truyền, nhưng link đích vẫn cần time range/service scope. Một data link chỉ mang `value=0` không chứng minh hệ thống khỏe mạnh.

### 21.4. Data link và lỗi query

Khi data source query thất bại, không cố tạo link `value=0` cho panel để “không làm hỏng trải nghiệm”. Nên hiển thị lỗi hoặc một trạng thái thiếu dữ liệu; người vận hành cần biết khả năng quan sát bị gián đoạn.

---

## 22. Bảo mật, quyền truy cập và thông tin trong URL

Giá trị raw **không mặc nhiên an toàn hơn formatted text**. Cả hai có thể chứa dữ liệu nhạy cảm.

### 22.1. Không truyền secrets/PII vào URLs

Các trường nguy hiểm:

- API tokens, session IDs, access keys.
- Customer IDs hoặc email nếu chính sách cấm truyền.
- Internal URLs chứa credential.
- SQL parameters hoặc text logs chứa thông tin bí mật.
- Full request body hoặc query chứa dữ liệu cá nhân.

URL có thể lưu trong browser history, proxy/access logs, analytics, ticket/chat và referrer. Không dùng data links để gửi dữ liệu nội bộ sang một trang ngoài khi chưa có chính sách cho phép.

### 22.2. Quyền là ở đích và data source

Một data link sang Tempo không cấp quyền xem trace. Dashboard variable `environment=prod` không thay phân quyền của Prometheus/Loki/Tempo. Nếu người dùng không được phép:

- Link có thể mở trang đích nhưng trả 403.
- Không được suy ra trace/log không tồn tại.
- Không lách bằng việc đổi tenant URL hoặc gửi token qua query string.

### 22.3. Encode để bảo toàn giá trị, không để bỏ qua kiểm soát

URL encoding chỉ đảm bảo cú pháp URL; nó **không thực thi authorization** và **không tự phòng ngừa mọi dạng injection** ở hệ thống đích. Backend phải validate parameters và quyền truy cập.

### 22.4. Link tới external domain

Với những link mở website ngoài tổ chức:

- Không truyền `${__all_variables}` nếu chứa dữ liệu nội bộ không liên quan.
- Chỉ gửi tối thiểu thông tin cần thiết.
- Kiểm tra external hostname và chính sách data handling.
- Không dùng raw log line dài có khả năng chứa PII làm URL parameter.

---

## 23. Provisioning và khả năng thay đổi theo Grafana version

Dashboard được quản lý bằng JSON/provisioning có thể chứa data links, field overrides, transformations và variable definitions. Một thay đổi nhỏ ở formatter hoặc query alias có thể làm link sai mà vẫn không báo lỗi.

### 23.1. Mẫu JSON có tính minh họa

```json
{
  "panels": [
    {
      "title": "HTTP 5xx ratio",
      "fieldConfig": {
        "defaults": {
          "unit": "percentunit",
          "decimals": 1,
          "links": [
            {
              "title": "Investigate raw ratio",
              "url": "/d/service-detail/service-detail?ratio=${__value.raw}"
            }
          ]
        }
      }
    }
  ]
}
```

Đây là **trích đoạn minh họa ý tưởng**, không phải JSON hoàn chỉnh có thể import. Schema links, migrations, fieldConfig và plugin options phụ thuộc Grafana version; để provision đúng, **cấu hình trong UI đúng bản → export JSON → review diff → thử staging → triển khai**.

### 23.2. Những thay đổi có thể phá link

1. Query đổi ratio từ fraction `0.038` sang percent `3.8`.
2. Unit đổi từ Percent (0.0–1.0) sang Percent (0–100).
3. Field rename làm link áp override sai.
4. Value mapping đổi từ `Critical` sang `Severe`.
5. Query aggregation bỏ label `service`.
6. Transformation đổi một row field Number thành String.
7. Table bỏ cột `trace_id` cần cho data link.
8. Dashboard biến `service` đổi thành `application`.
9. Data link target đổi param `ratio` thành `ratio_fraction`.
10. Một plugin visualization được nâng cấp và thay đổi những biến có sẵn trong link context.

### 23.3. Contract tests cho links

Khi có dashboard quan trọng:

- Đặt một **test datapoint** raw Number `0.038`, display 3.8%.
- Xác nhận link tới numeric API nhận `0.038`.
- Đặt status code `2` mapped `Critical`.
- Xác nhận code-link nhận `2` và runbook-link nhận token đúng.
- Thử một ID String có leading zeros.
- Thử route có `&`/`?`.
- Thử dashboard variable = All khi click một series cụ thể.
- Thử time range absolute.
- Thử user role có và không có quyền đích.

Dữ liệu thử có giá trị vì nó phát hiện **lỗi ngữ nghĩa** mà schema JSON hợp lệ không thể báo.

---

## 24. Case study 1 — Tỷ lệ lỗi 3.8% làm hỏng ngưỡng lọc

### Bối cảnh

Panel có:

```text
Raw error_ratio: 0.038
Unit: Percent (0.0–1.0)
Decimals: 1
Display: 3.8%
```

Data link tới dashboard điều tra truyền `min_ratio` qua `${__value.text}`. Dashboard đích kỳ vọng Number fraction.

### Hiện tượng

Dashboard đích không trả dữ liệu hoặc filter sai; URL có thể chứa `3.8%` hoặc dạng text đã encode.

### Điều tra

1. Xem Query inspector: raw ratio ở nguồn/transform là bao nhiêu?
2. Xem field Unit/Decimals.
3. Xem Data link variable: `__value.text` hay `__value.raw`?
4. Kiểm tra URL thực được mở.
5. Đọc contract của dashboard đích: `min_ratio` nhận fraction, percent number hay string?
6. Nếu nhận fraction, dùng raw/numeric giá trị `0.038` theo bối cảnh.
7. Đổi Unit/Decimals tạm thời rồi xác nhận URL kỹ thuật **không đổi vì presentation**.
8. Test số rất nhỏ `0.0000472` để phát hiện lỗi làm tròn thành 0.

### Kết luận

Lỗi do **truyền formatted text vào tham số numeric**, không phải Prometheus thiếu metrics. Việc sửa Unit hiển thị chỉ là phần presentation; contract của link mới là căn cứ để chọn raw/numeric.

---

## 25. Case study 2 — Nhãn “Critical” không khớp mã trạng thái 2

### Bối cảnh

Stat hiển thị một health code, Value mapping:

```text
0 → Healthy
1 → Degraded
2 → Critical
```

Người trực ca click Stat và mở dashboard `Health history`, nhưng URL gửi `var-state=Critical`. Dashboard đích filter `state_code="2"`.

### Hiện tượng

Dashboard đích hiện No data dù nguồn có hàng state code 2.

### Điều tra

- Xem raw Number trong Inspect.
- Xác nhận mapping `2 → Critical`.
- Xem placeholder link đang dùng.
- Xem query đích lọc mã hay nhãn.
- Nếu đích nhận code, truyền raw/numeric 2; nếu cần text cho tiêu đề thì dùng thêm label riêng.

### Bài học

**Mapping giúp người xem đọc nhanh nhưng không thay đổi contract của giá trị lưu trữ.** Mã code và nhãn text là hai thuộc tính khác nhau.

---

## 26. Case study 3 — Bytes bị truyền thành MiB text

### Bối cảnh

Một panel memory usage nhận `1048576` bytes và hiển thị `1 MiB`. Người thiết kế truyền text cho external diagnostics API với param `used_bytes`.

### Sai lệch

- API kỳ vọng Integer bytes.
- Text chứa chữ `MiB`, làm parser lỗi.
- Nếu đội vận hành chỉ lấy `1` và tự nhân một triệu, kết quả thành 1.000.000 bytes thay vì 1.048.576.

### Sửa

1. Xác nhận metric gốc có Unit bytes.
2. Truyền raw numeric bytes `1048576` cho `used_bytes`.
3. Nếu API nhận MiB number, đổi scale bằng quy tắc `÷1024²` có kiểm tra.
4. Giữ text `1 MiB` ở phần mô tả cho người đọc.
5. Test cả `1 MiB` và `1 MB` để phát hiện nhầm binary/decimal.

---

## 27. Case study 4 — Click lỗi payment-api nhưng dashboard chi tiết mở All

### Bối cảnh

Dashboard variable `service=All`, Time series chia theo service. Người dùng click series payment-api tại một điểm có raw error ratio 0.062.

Data link dùng:

```text
${service}
```

để đặt tham số `var-service`.

### Lỗi

Placeholder trên là dashboard selection **All**, không phải identity của series được click.

### Sửa

- Lấy `service` từ field label `${__field.labels.service}` nếu labels còn tồn tại.
- Lấy ratio từ `${__value.raw}` nếu đích cần fraction.
- Lấy time range theo link context.
- Kiểm tra URL phải mang `payment-api` và `0.062`, không phải `All` và `6.2%`.
- Test cả một, nhiều và All selections.

**Bài học:** Đúng raw value nhưng sai **field/series context** vẫn tạo drill-down không chính xác.

---

## 28. Case study 5 — Trùng tên trạng thái sau khi đổi Value mapping

### Bối cảnh

Một external runbook URL có anchor dựa trên `__value.text`:

```text
/runbooks#Critical
```

Người biên soạn đổi mapping `Critical` thành `Nghiêm trọng`. URL đích không có anchor mới nên link trỏ sai phần.

### Sửa theo kiến trúc

Không dùng một nhãn dịch được làm URL slug kỹ thuật. Dùng:

```text
status_code  = 2
status_token = "critical"
status_label = "Nghiêm trọng"
```

Truyền `status_token` từ dữ liệu đáng tin; label chỉ để hiển thị. Nếu chưa có token, link có thể map code ở backend theo một bảng version-controlled.

**Bài học:** Giá trị thô giúp bảo toàn identity, còn formatted text giúp giao tiếp. Chúng phục vụ hai nhu cầu khác nhau.

---

## 29. Case study 6 — Tempo không tìm được trace vì mất chữ số ID

### Bối cảnh

Một bảng logs có trace ID dài trong JSON. Người thiết kế lỡ Convert field `trace_id` từ String thành Number để hiển thị thống nhất với các cột khác, rồi dùng Data link tới Tempo.

### Hiện tượng

URL chứa ID bị làm tròn, bị mất leading zeros hoặc không hợp lệ. Tempo báo trace không tìm thấy.

### Chẩn đoán

1. Xem log thô trong Loki/Explore để lấy ID String thật.
2. So field trace_id sau transformations.
3. Phát hiện Convert String → Number trên identifier.
4. Khôi phục String gốc, tránh các bước làm tròn/cắt.
5. Gắn Data link theo row field `trace_id`.
6. Kiểm tra time range, tenant và quyền sau khi ID đã chính xác.

### Bài học

**Raw của field sau phép biến đổi sai vẫn có thể sai so với raw nguồn.** Cần giữ dữ liệu định danh từ đầu; không thể “dùng `__value.raw`” để cứu một ID đã bị mất precision.

---

## 30. Case study 7 — Giờ hiển thị đúng nhưng thời điểm link sai

### Bối cảnh

Một Table hiển thị sự kiện lúc **10:10 UTC+07**. Data link sang logs gửi chuỗi đã định dạng `08/12/2026 10:10` mà không có timezone.

Hệ thống đích diễn giải thành **10:10 UTC**, tức muộn bảy giờ so với sự kiện thật.

### Khắc phục

- Giữ timestamp gốc có timezone `2026-12-08T03:10:00Z` nếu API đích nhận ISO.
- Hoặc truyền epoch milliseconds theo contract.
- Dùng `${__value.time}` nếu click datapoint có point-time context và output đúng Unix ms.
- Với Table, cân nhắc field `timestamp` từ cùng hàng nếu cần.
- Không dùng text display không có offset làm time key.
- Kiểm tra cả time range hiện tại và timestamp điểm.

**Bài học:** Formatted date/time phục vụ con người; **identity của instant** cần timezone/epoch rõ ràng.

---

## 31. Kiểm tra bằng Explore và Query inspector

Khi một data link mở sai kết quả, hãy xác minh theo thứ tự, tránh sửa query nguồn nếu lỗi chỉ ở formatter.

### Bước 1 — Chốt ngữ cảnh

Ghi lại:

- Dashboard và panel UID/ID.
- Datasource UID/tenant và quyền đang dùng.
- Time range/refresh và timezone.
- Dashboard variables `environment,service,region,route`.
- Series/row/cell đã click.
- Field Unit, Decimals, Value mappings, Overrides.
- Data link title, URL template và URL thực.

### Bước 2 — Query inspector

Kiểm tra:

- Source có trả raw value mong đợi không?
- Numeric field type có đúng không?
- Labels như service/route còn tồn tại không?
- Query A/B có đổi thang đo so với thiết kế không?
- Time range và query evaluation windows đúng không?
- Query có error hoặc no data không?

### Bước 3 — Inspect → Data

Xem value/field **trước và sau transformations khi UI hỗ trợ**. Nếu Grafana version chỉ hiển thị transformed data, tạm tắt transformations để xác định field value trước/sau.

### Bước 4 — Kiểm tra link interpolation

- Có dùng `__value.raw`, `__value.text`, `__value.numeric` hay `__value.time`?
- Có lấy nhầm dashboard variable thay cho field label?
- Có lấy nhầm numeric point thay cho row trace ID?
- Có mã hóa URL và truyền time range phù hợp không?

### Bước 5 — Kiểm tra đích

- API/dashboard đích mong type/unit nào?
- Param names có đúng không?
- Data source và tenant đích có quyền không?
- Query đích có dùng value thực hay text label?
- Có trường hợp No data do filter, không phải link hỏng không?

### Bước 6 — Tái kiểm thử sau sửa

Thử lại cùng datapoint cùng absolute time range, sau đó thử các trường hợp biên về unit, decimals, mapping, null, All/multi-select.

---

## 32. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh và sửa |
| --- | --- | --- |
| URL chứa `3.8%`, API cần fraction | Dùng `__value.text` | Dùng raw/numeric theo contract |
| API cần `3.8` nhưng nhận `0.038` | Chưa đổi scale | Tính fraction×100 có kiểm chứng |
| Status `Critical` không lọc được code 2 | Lấy mapped label | Truyền raw code/field |
| Link runbook hỏng sau khi đổi ngôn ngữ | Dùng translated text làm slug | Dùng token/code ổn định |
| URL chứa `1 MiB`, API cần bytes | Dùng formatted Unit | Truyền raw bytes |
| Link filter sai ở giá trị rất nhỏ | Display đã làm tròn | Kiểm tra numeric/raw precision |
| Click payment nhưng đích mở All | Dùng dashboard variable | Lấy series label/row field |
| Data link không có `service` | Query aggregation mất label | Giữ label trong query/field context |
| Click duration mở sai trace | Dùng raw của cell duration | Lấy row trace_id |
| Trace ID bị sai chữ số | Convert String → Number | Giữ String gốc |
| Logs mở lệch bảy giờ | Dùng datetime display thiếu timezone | Dùng epoch/ISO có offset |
| URL có route bị cắt ở `&` | Thiếu encoding | Encode giá trị, kiểm tra URL cuối |
| URL bị `%25` lặp ngoài dự kiến | Double encoding | Kiểm tra quá trình format/encode |
| Query đích No data nhưng link hợp lệ | Lọc theo scale/scope sai | Kiểm tra contract, query đích |
| Link không mở khi Stat không có value | Không có point/value context | Kiểm tra null/No data và visualization |
| Một field không còn link sau transform | Field rename/filter/override | Xem frame/field config cuối |
| Giá trị text đổi sau chỉnh Decimals | Link phụ thuộc presentation | Dùng raw cho numeric lookup |
| SQL/API nhận String `"503"` nhưng link gửi Number theo cách khác | Type mismatch | Kiểm tra backend parser, normalize |
| URL sang Tempo trả 403 | Quyền/tenant | Không coi là trace missing; xử lý quyền |
| Query inspector lỗi | Source không cung cấp dữ liệu hợp lệ | Sửa query/source trước khi đánh giá link |

---

## 33. Bài thực hành A — Percent 0–1 và URL hợp đồng numeric

**Mục tiêu:** Phát hiện sự khác biệt giữa raw ratio và formatted percent.

**Chuẩn bị:** Panel có Number `0.038`, Unit Percent (0.0–1.0), Decimals 1.

**Thực hiện:**

1. Ghi raw Number từ Inspect Data.
2. Ghi text trên panel.
3. Tạo một Data link tới trang kiểm thử/đích được phép, dùng `${__value.raw}`.
4. Tạo link thứ hai dùng `${__value.text}`.
5. Click cùng một datapoint; ghi URL thực của hai links.
6. Đổi Decimals từ 1 thành 0; lặp lại.
7. Đổi Unit hiển thị; ghi ảnh hưởng đến text và raw.
8. Kiểm tra trường hợp `0.0000472`.
9. Chọn link phù hợp với API nhận **fraction 0–1**.

**Tiêu chí đạt:** Phân biệt giá trị số và text không dựa vào hình ảnh; giải thích được vì sao làm tròn text có thể làm sai filter.

---

## 34. Bài thực hành B — Value mapping code và label

**Mục tiêu:** Dùng đúng mã raw với API kỹ thuật, text với mô tả.

**Chuẩn bị:** Field `health_code` Number với mapping `0 Healthy`, `1 Degraded`, `2 Critical`.

**Thực hiện:**

1. Kiểm tra raw = 2, display = Critical.
2. Tạo Data link A truyền raw code.
3. Tạo Data link B truyền text.
4. So URL của A/B.
5. Đổi mapping `Critical` thành `Nghiêm trọng`.
6. Quan sát A/B thay đổi thế nào.
7. Giải thích vì sao slug/runbook không nên dựa trên nhãn có thể dịch.

**Tiêu chí đạt:** Link theo code ổn định khi người biên soạn thay đổi nhãn; link theo text chỉ dùng khi contract yêu cầu đúng text.

---

## 35. Bài thực hành C — Bytes và Duration

**Mục tiêu:** Không để Unit biến đổi dữ liệu kỹ thuật.

**Chuẩn bị:** Hai fields:

```text
memory_bytes = 1048576
latency_seconds = 0.42
```

**Thực hiện:**

1. Đặt Unit IEC bytes và seconds.
2. Xác nhận display có thể là 1 MiB và 420 ms.
3. Tạo Data links truyền raw.
4. Viết contract của API `used_bytes` và `latency_ms`.
5. Xác định field nào có raw đúng contract sẵn.
6. Chuẩn hóa latency thành ms bằng query/transformation có kiểm chứng.
7. Test với 1 MiB so 1 MB.
8. Kiểm tra không dùng text có đơn vị làm numeric value.

**Tiêu chí đạt:** Biết cách đổi scale rõ ràng, không nhầm Unit formatting với convert dữ liệu.

---

## 36. Bài thực hành D — Điểm dữ liệu và service=All

**Mục tiêu:** Truyền đúng identity của series.

**Chuẩn bị:** Time series `error_ratio` theo hai services, dashboard variable `service=All`.

**Thực hiện:**

1. Click điểm thuộc payment-api.
2. Kiểm tra `${service}` và `${__field.labels.service}` trong link context được hỗ trợ.
3. Kiểm tra `${__value.raw}` của điểm.
4. Truyền service của series tới dashboard detail.
5. Truyền point time hoặc current range theo mục tiêu.
6. Thử đổi `service` từ All thành multi-select rồi single-select.
7. Kiểm tra link vẫn luôn mở đúng service được click.

**Tiêu chí đạt:** Không biến một lựa chọn All thành kết luận rằng điểm được click thuộc tất cả services.

---

## 37. Bài thực hành E — Log row tới trace

**Mục tiêu:** Không lấy nhầm raw value của cell với trace ID.

**Chuẩn bị:** Loki Table có `service, message, duration_ms, trace_id`.

**Thực hiện:**

1. Kiểm tra trace ID trong raw log.
2. Click cell duration_ms.
3. Quan sát `__value.raw` là duration, không phải ID.
4. Cấu hình Data link lấy `${__data.fields["trace_id"]}` khi hỗ trợ.
5. Giữ trace ID String nguyên vẹn.
6. Mở Tempo và kiểm tra time range/tenant/quyền.
7. Thử một row thiếu trace ID.
8. Thử một trace ID có leading zeros.

**Tiêu chí đạt:** Data link gửi đúng trace ID của hàng; không làm hỏng ID khi format/convert.

---

## 38. Bài thực hành F — Timestamp và timezone

**Mục tiêu:** Truyền đúng instant thay vì giờ hiển thị.

**Chuẩn bị:** Event timestamp `2026-12-08T03:10:05Z`; dashboard timezone Asia/Ho_Chi_Minh.

**Thực hiện:**

1. Xác nhận UI có thể hiển thị 10:10:05 giờ Việt Nam.
2. Kiểm tra point time/row timestamp ở link context.
3. Tạo link truyền đúng timestamp theo contract đích (epoch ms hoặc ISO có offset).
4. Đổi dashboard timezone sang UTC.
5. Xác nhận link kỹ thuật vẫn cùng instant nếu timestamp được xử lý đúng.
6. Thử một chuỗi không có timezone và giải thích vì sao không đáng tin.
7. Đối chiếu sự kiện trong Loki/Tempo nếu có.

**Tiêu chí đạt:** Phân biệt thời điểm với cách trình bày giờ; không làm logs/traces lệch bảy giờ.

---

## 39. Câu hỏi tự kiểm tra

### Câu 1 — Raw và text

Một Time series có raw error ratio `0.038`, Unit Percent (0.0–1.0), display 3.8%.

**Hỏi:** Nếu API cần fraction 0–1, nên lấy dạng nào?

### Câu 2 — Percent khác scale

Một API khác cần numeric percent `3.8`, không nhận dấu `%`.

**Hỏi:** Có nên truyền nguyên `${__value.text}` không? Cần làm gì?

### Câu 3 — Decimal rounding

Raw value `0.0000472` nhưng panel làm tròn hiển thị `0.00%`.

**Hỏi:** Nếu filter theo ngưỡng, raw hay text phù hợp hơn?

### Câu 4 — Value mapping

Raw health code là 2; panel hiển thị Critical.

**Hỏi:** Dashboard đích filter theo mã `2` nên dùng gì?

### Câu 5 — Runbook text

URL runbook dùng slug `critical`. UI đổi nhãn Critical thành Nghiêm trọng.

**Hỏi:** Vì sao không nên dùng text mapping làm slug?

### Câu 6 — Threshold

Một field ratio 0.062 được tô đỏ vì vượt threshold.

**Hỏi:** Màu đỏ có làm raw value trở thành String `critical` không?

### Câu 7 — Seconds và milliseconds

Prometheus trả p95=0.42 seconds, panel hiển thị 420 ms.

**Hỏi:** API nhận `latency_ms` cần số bao nhiêu? Raw trực tiếp đã đúng chưa?

### Câu 8 — Bytes

Nguồn có `memory_bytes=1048576`, panel hiển thị 1 MiB.

**Hỏi:** API `used_bytes` cần lấy raw hay text?

### Câu 9 — Datapoint và dashboard variable

Dashboard service=All, người dùng click payment-api.

**Hỏi:** Chọn `${service}` hay `${__field.labels.service}` để drill-down một service, nếu field label còn tồn tại?

### Câu 10 — Label bị aggregation xóa

Query dùng `sum(...)` không `by(service)`.

**Hỏi:** Data link có thể chắc chắn lấy `${__field.labels.service}` không?

### Câu 11 — Trace ID

Người dùng click duration_ms=420 trong Table log và muốn mở Tempo.

**Hỏi:** Tại sao `${__value.raw}` không đủ? Nên lấy field nào?

### Câu 12 — ID và Number

Trace ID dạng hex có leading zeros.

**Hỏi:** Có nên Convert thành Number để truyền URL không?

### Câu 13 — Time và value

Một datapoint có raw error ratio 0.038 tại 03:10:05Z.

**Hỏi:** `${__value.raw}` và `${__value.time}` khác nhau thế nào?

### Câu 14 — From/to

Muốn mở dashboard logs trong cùng 30 phút đang xem.

**Hỏi:** Chỉ truyền `${__value.time}` có chắc đủ không?

### Câu 15 — Encoding

Route là `/checkout?channel=web&region=VN`.

**Hỏi:** Dù đã lấy đúng raw route, còn phải làm gì trước khi ghép URL?

### Câu 16 — Placeholder khác nhau

`${__value.raw}` và `${service:raw}` có cùng ý nghĩa không?

### Câu 17 — Reduce

Stat hiển thị Max error ratio=6.2% từ 300 samples.

**Hỏi:** Raw của Stat có phải nguyên chuỗi 300 samples hoặc tự kèm thời điểm Max không?

### Câu 18 — Null mapping

Panel hiển thị Unknown do mapping của null.

**Hỏi:** Có thể kết luận datasource lưu String `"Unknown"` không?

### Câu 19 — Query lỗi

Dashboard đích trả 403 sau khi click Data link.

**Hỏi:** Có thể kết luận giá trị raw sai hoặc trace không tồn tại không?

### Câu 20 — Provisioning

Sau cập nhật panel, Unit đổi Percent (0.0–1.0) thành Percent (0–100) nhưng query vẫn trả 0.038.

**Hỏi:** Điều gì xảy ra với text display và link dùng text? Link dùng raw thì sao?

### Câu 21 — Numeric

Một field String `"503"` được hiển thị như mã HTTP.

**Hỏi:** `${__value.numeric}` có phải luôn đáng tin để gửi 503 không?

### Câu 22 — Two links

Bạn cần link A để lọc code 2 và link B để đưa chữ Critical vào mô tả incident.

**Hỏi:** Có nên dùng cùng một representation cho cả hai không?

### Câu 23 — Unit và tên tham số

Link truyền `latency=0.42` mà không có unit.

**Hỏi:** Vì sao nguy hiểm? Nên đặt tên/hợp đồng ra sao?

### Câu 24 — Timezone

Cùng timestamp được hiển thị 03:10 UTC và 10:10 UTC+07.

**Hỏi:** Đây là hai sự kiện hay một instant? Liên kết kỹ thuật nên truyền gì?

### Câu 25 — Dashboard All

Một điểm từ payment-api có error ratio 0.062, nhưng URL chứa `var-service=All` và `ratio=0.062`.

**Hỏi:** Link đã đúng chưa? Cần sửa phần nào?

### Câu 26 — Table thiếu field

Sau transformation, cột trace_id bị loại khỏi output.

**Hỏi:** Một Data link dùng `${__data.fields["trace_id"]}` có chắc còn hoạt động không?

### Câu 27 — Numeric text

Raw duration String `"420 ms"` và API cần Number milliseconds.

**Hỏi:** Chỉ chuyển placeholder từ text sang numeric có giải quyết vấn đề không?

### Câu 28 — Privacy

Một row log chứa customer email và API token. Người thiết kế định dùng `__all_variables` và raw log line trong URL tới hệ thống ngoài.

**Hỏi:** Rủi ro và cách xử lý?

### Câu 29 — Empty result

Một query trả No data, panel không có điểm để click.

**Hỏi:** Có thể mặc định tạo `${__value.raw}=0` không?

### Câu 30 — Regression

Sau khi đổi Field overrides và value mappings, Data link vẫn mở được nhưng dashboard đích lọc sai.

**Hỏi:** Phải kiểm thử những lớp nào?

---

## 40. Đáp án tham khảo

1. Dùng **raw/numeric value phù hợp**, gửi `0.038` theo contract fraction.
2. Không nên truyền chuỗi có `%`. Chuẩn hóa numeric `0.038×100=3.8` ở query/transform/backend phù hợp và xác nhận URL.
3. **Raw/numeric** để tránh mất precision do Decimals và Unit.
4. Dùng raw code `2` hoặc field mã kỹ thuật tương ứng.
5. Nhãn có thể dịch/đổi nội dung; slug nên là token ổn định như `critical` do contract định nghĩa.
6. **Không.** Threshold chủ yếu điều khiển presentation; raw vẫn là `0.062`.
7. Cần **420 ms**; raw `0.42 seconds` chưa đúng nếu truyền vào `latency_ms`. Đổi scale có kiểm chứng.
8. **Raw 1048576 bytes**; text `1 MiB` không phù hợp cho numeric bytes.
9. Dùng `${__field.labels.service}` trong Data link context thích hợp, vì `${service}` là lựa chọn All.
10. Không. Label service có thể không còn sau aggregation; giữ `by(service)` hoặc dùng nguồn định danh khác.
11. Raw của cell duration là **420**. Lấy `trace_id` từ row field phù hợp, ví dụ `${__data.fields["trace_id"]}` khi hỗ trợ.
12. Không. Giữ String để bảo toàn leading zeros, hex và precision.
13. `__value.raw` là **Y value**; `__value.time` là **timestamp của điểm** khi có.
14. Không chắc. Giữ dashboard time range bằng chức năng link editor hoặc `${__url_time_range}`/from-to được hỗ trợ.
15. Encode giá trị cho URL; kiểm tra `?`, `&`, `=`, `%` và URL cuối.
16. Không. Cái thứ nhất là raw datapoint/cell; cái thứ hai là format `:raw` của dashboard variable `service`.
17. Không. Raw của Stat là giá trị của calculation output, ví dụ `0.062`; không mặc định có toàn bộ samples hay timestamp Max.
18. Không. Unknown có thể chỉ là presentation mapping của null; cần xem raw field và query response.
19. Không. 403 thường liên quan permission/tenant/source; cần kiểm tra quyền trước khi kết luận dữ liệu không tồn tại.
20. Text display có thể đổi từ **3.8%** sang **0.038%**; link phụ thuộc text có thể đổi, raw có thể vẫn `0.038` nếu query/transform không đổi.
21. Không mặc định. Kiểm tra String/Number parser và actual link interpolation; có thể truyền raw string `"503"` nếu API cần mã dưới dạng chuỗi.
22. Không. Link A cần code kỹ thuật, link B cần text/label đã định nghĩa.
23. `0.42` có thể là seconds hoặc ms. Dùng `latency_seconds` hoặc `latency_ms` và kiểm tra type/scale rõ.
24. Một instant. Truyền epoch có đơn vị rõ hoặc ISO 8601 có offset/timezone theo contract.
25. Chưa đúng về identity service. Giữ ratio raw nếu contract đúng, sửa `var-service` để lấy **payment-api từ series**.
26. Không. Transform có thể xóa field cần cho Data link; phải kiểm tra output frame/link context.
27. Không nhất thiết. Chuỗi có suffix đơn vị cần parse/chuẩn hóa thành Number trước, rồi lấy đúng field numeric.
28. Nguy cơ lộ dữ liệu qua URL, browser history, proxy logs và hệ thống ngoài. Không truyền secrets/PII; chỉ gửi tối thiểu và theo chính sách.
29. Không. No data khác numeric 0. Không có datapoint thì không tự phát minh raw value.
30. So raw source/query, transformation output, Unit/Decimals/Value mappings, placeholder link, URL encoding, service/row/time context và contract/query của dashboard đích.

---

## 41. Checklist trước khi công bố Data links

- [ ] Đã phân biệt **Data link, Panel link, Dashboard link** và ngữ cảnh tương ứng.
- [ ] Biết field đang click có **type, raw value và đơn vị** gì.
- [ ] Biết text hiển thị đã chịu **Unit, Decimals, mappings, overrides** nào.
- [ ] Đã xác nhận **đích muốn raw, numeric, text hay timestamp**.
- [ ] Không dùng text có `%`/`ms`/`MiB` làm Number nếu API không hỗ trợ.
- [ ] Khi dùng raw Number, đã xác nhận **fraction 0–1 hay percent 0–100**.
- [ ] Không chuyển duration seconds thành milliseconds chỉ bằng formatter.
- [ ] Không dùng một Value mapping label như mã trạng thái kỹ thuật nếu đích cần code.
- [ ] Không dùng nhãn dịch được làm URL slug khi cần identity ổn định.
- [ ] Raw values sau Transformations đã được kiểm tra; không giả định bằng raw exporter.
- [ ] Với Stat Reduce, đã biết raw là **calculation output**, không phải cả chuỗi.
- [ ] Với Time series, đã phân biệt **point time và Y value**.
- [ ] Đã truyền đúng **dashboard range** hoặc point time theo mục tiêu.
- [ ] Với variable=All/multi, link một series lấy **field label** của series được click.
- [ ] Với Table, link lấy **đúng row field** khi cần trace_id/status/route.
- [ ] Trace ID/request ID giữ String nguyên vẹn và không bị làm tròn/cắt.
- [ ] URL encoding được kiểm tra cho `&`, `?`, `#`, Unicode và dấu cách.
- [ ] Không double-encode hoặc truyền trùng `var-name` ngoài ý muốn.
- [ ] Dashboard đích có **đúng variable names** và contract type/unit.
- [ ] Đã thử trường hợp raw 0, null, NaN/Inf, No data và query lỗi.
- [ ] Đã kiểm tra Query inspector và Inspect Data khi link kết quả sai.
- [ ] Đã chạy link với dữ liệu thật trong Explore/Loki/Tempo nếu liên quan.
- [ ] Không truyền secrets/PII hoặc toàn bộ biến nhạy cảm ra URL ngoài.
- [ ] Đã kiểm tra quyền của người dùng và tenant/datasource đích.
- [ ] Sau đổi Unit/Decimals/mapping/alias, có regression test cho links.
- [ ] Khi provisioning, đã export JSON từ Grafana version thực và kiểm tra staging.
- [ ] Link title giải thích rõ “xem metric”, “mở logs” hay “mở trace”.

---

## 42. Tổng kết và tài liệu đọc thêm

Điểm cốt lõi của bài **“Phân biệt giá trị thô với giá trị đã định dạng”** không phải ghi nhớ vài placeholder. Đó là nhận ra **giao diện dành cho người đọc** và **giá trị dành cho máy xử lý** có thể là hai biểu diễn khác nhau của cùng một dữ liệu.

- **`${__value.raw}`:** Chọn giá trị thô của điểm/cell, phù hợp khi đích cần dữ liệu gốc **của field đang được link tham chiếu**, chưa qua formatter cuối.
- **`${__value.text}`:** Dùng biểu diễn dạng text khi đích là người đọc hoặc thực sự nhận label hiển thị; phải lưu ý Unit, Decimals và Value mappings.
- **`${__value.numeric}`:** Dùng dạng numeric khi dữ liệu và ngữ cảnh hỗ trợ; **không tự đổi đơn vị/thang đo**.
- **`${__value.time}`:** Dùng thời điểm gắn với điểm dữ liệu, khác với Y value và current dashboard time range.
- **Field/row/dashboard variables:** Dùng để truyền identity và filters như service, route, environment, trace ID; chúng không thể thay bằng numeric value của điểm click.

Một Data link được coi là đúng khi **giá trị và ý nghĩa đã truyền trùng với hợp đồng của đích**, dù panel hiển thị theo định dạng khác. Hãy kiểm tra tuyến **query nguồn → transformations → raw field → formatted display → placeholder → URL thực → query đích**, đặc biệt sau khi đổi Unit/Value mappings hoặc nâng cấp dashboard.

Tài liệu chính thức để tham khảo theo phiên bản Grafana và công cụ liên quan:

- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Data link variables](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/#data-variables)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/)
- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
