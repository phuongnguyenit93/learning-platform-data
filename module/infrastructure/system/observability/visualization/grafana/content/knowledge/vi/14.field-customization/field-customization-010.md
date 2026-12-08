# Kiểm tra override sau khi đổi tên trường hoặc phép biến đổi

Một panel Grafana hiển thị đúng tỷ lệ HTTP 5xx: đường **lỗi (%)** có unit phần trăm, màu đỏ khi vượt ngưỡng và liên kết mở log trong Loki. Sau đó, người xây dashboard thêm transformation **Rename by regex** để đổi tên `Value` thành `5xx ratio`. Truy vấn vẫn chạy, điểm dữ liệu vẫn hiện, nhưng một ngày sau người trực phát hiện đường lỗi đang hiển thị như **requests/second**, ngưỡng không còn áp đúng và data link đã biến mất.

Đây là một kiểu lỗi dễ bỏ sót: **field override** gắn với trường dữ liệu mà Grafana nhận diện theo một tiêu chí (matcher). Khi query, labels, tên field hoặc transformations thay đổi, tiêu chí ấy có thể **không còn khớp**, **khớp quá rộng**, hoặc khớp **một trường có ngữ nghĩa khác**. Kết quả nhìn vẫn “hợp lý”, nhưng unit, trục, màu, threshold, value mapping hoặc link có thể sai.

Bài học thuộc chương **Tùy biến trường** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để truy vấn và trực quan hóa metrics, logs, traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Mục tiêu ở đây không phải học thuộc từng nút trong giao diện, mà là **xây dựng quy trình kiểm tra field overrides sau bất kỳ thay đổi nào làm thay đổi cấu trúc data frame**.

> **Nguyên tắc cốt lõi:** Một override chỉ đúng khi **matcher còn chọn đúng field mong muốn** và **các thuộc tính được áp vẫn phù hợp ngữ nghĩa/đơn vị của field đó**. Tên hiển thị đúng chưa đủ; màu đẹp chưa đủ; query trả dữ liệu chưa đủ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **field thực từ data source**, **field sau transformation**, **display name** và **field override matcher**.
2. Nhận diện các cách chọn field phổ biến: **theo tên**, **theo regular expression**, **theo kiểu field**, **theo query** và matcher khác nếu phiên bản hỗ trợ.
3. Dự đoán rủi ro khi thêm **Organize fields by name, Rename by regex, Labels to fields, Join by field, Group by, Reduce, Add field from calculation** và **Convert field type**.
4. Kiểm tra override cho **unit, decimals, min/max, axis, thresholds, value mappings, colors, links** thay vì chỉ nhìn tên.
5. Dùng **Explore, Inspect → Data, Query inspector**, panel editor và dashboard JSON để truy vết lỗi.
6. Thiết kế matcher đủ hẹp, có khả năng duy trì khi labels/variables thay đổi, không áp nhầm lên các series khác.
7. Nghiệm thu sau khi Save, reload và provisioning, kể cả bằng quyền của tài khoản người xem.

## 2. Override là gì và được áp vào lớp nào?

Một **data frame** Grafana thường chứa các **fields**, mỗi field có tên, kiểu, chuỗi giá trị và có thể có labels, config hoặc metadata. Ví dụ một truy vấn Prometheus trả về:

| Field/series logic | Labels | Kiểu | Giá trị mẫu |
|---|---|---|---|
| `Time` | — | time | 10:00, 10:01, 10:02 |
| `Value` | `service=checkout` | number | 52, 54, 57 |
| `Value` | `service=payment` | number | 30, 29, 34 |

Hai field số cùng tên `Value` vẫn có thể khác **labels**. Một transformation có thể biến chúng thành các cột:

| Time | checkout_rps | payment_rps |
|---|---:|---:|
| 10:00 | 52 | 30 |
| 10:01 | 54 | 29 |
| 10:02 | 57 | 34 |

**Field overrides** là những cấu hình trình bày áp cho những field đáp ứng **matcher** đã chọn. Tùy visualization và phiên bản, chúng có thể đặt:

- **Unit**, số chữ số thập phân, tên hiển thị, giá trị trống.
- **Min/Max**, axis placement, axis scale, line style, line width, fill opacity.
- **Thresholds**, color scheme, value mappings.
- **Data links**, actions hoặc các tùy chọn riêng của panel.
- Cách ẩn/hiện hoặc sắp xếp một vài field, tùy loại visualization.

**Override không tự sửa dữ liệu gốc trong Prometheus/Loki/Tempo.** Ví dụ đặt unit “milliseconds” không tự biến một giá trị đo bằng **giây** thành số đo gốc bằng ms; Grafana có thể chỉ đổi cách hiển thị theo unit được khai báo. Nếu phép tính/đơn vị thực của query sai, phải sửa query hoặc transformation với quy tắc chuyển đổi rõ.

### 2.1. Sơ đồ luồng kiểm tra

```mermaid
flowchart TD
    A["Data source: Prometheus / Loki / Tempo / tương thích"] --> B["Query A, B... và data frames gốc"]
    B --> C["Transformations theo thứ tự"]
    C --> D["Fields cuối cùng: name, type, labels, values"]
    D --> E["Matcher của từng override"]
    E --> F{"Khớp field nào?"}
    F -->|Đúng field| G["Unit / threshold / axis / color / data links"]
    F -->|Không khớp| H["Dùng defaults hoặc override khác"]
    F -->|Khớp nhầm/nhiều field| I["Tô màu/đơn vị/link sai"]
    G --> J["Panel render"]
    H --> J
    I --> J
    J --> K["Inspect Data + Editor + Readback"]
    K --> E
```

Đây là **luồng logic kiểm tra**. Một số lựa chọn về thứ tự áp config và cách hiển thị tên field có khác biệt giữa các phiên bản/plugin; vì thế phải xác minh trên dashboard thật. Điểm quan trọng là **các transformations có thể thay đổi những field được đưa tới matcher**, còn defaults/overrides quyết định cách trường được trình bày.

### 2.2. Defaults và overrides

| Lớp cấu hình | Phạm vi dự kiến | Ví dụ |
|---|---|---|
| **Standard options / Defaults** | Các fields nếu không có quy tắc cụ thể thay thế | Mặc định unit `short`, 2 decimals |
| **Override 1** | Các fields khớp matcher số 1 | Field `http_5xx_ratio_pct` → Percent (0–100) |
| **Override 2** | Các fields khớp matcher số 2 | Field `latency_seconds` → Duration seconds |
| **Panel-specific options** | Các thuộc tính của visualization | Tooltip, legend, cách vẽ Time series |

Một field có thể thỏa nhiều matchers. Khi nhiều overrides đặt **cùng một thuộc tính**, cần kiểm tra **mức ưu tiên/thứ tự hiệu lực trong phiên bản Grafana đang dùng**, không dựa vào giả định bất biến. Cách thiết kế dễ bảo trì là để các matcher **ít chồng lặp**, hoặc ghi rõ chủ đích nếu phải có nhiều lớp.

## 3. Bốn lớp tên thường bị nhầm với nhau

Cùng một đường số có thể trải qua nhiều tên:

1. **Tên series/field ở nguồn:** ví dụ một series Prometheus giá trị có label `service="checkout"` và field tên `Value`.
2. **Tên sau transformation:** `checkout_rps`, do Labels to fields hoặc Rename by regex tạo.
3. **Display name:** `Checkout • RPS`, tên được Grafana hiển thị trong legend, tooltip hoặc Table.
4. **Tên/điều kiện trong matcher:** ví dụ chọn field theo tên `checkout_rps` hoặc regex `^checkout_.*$`.

Không thể mặc định **đổi Display name** luôn tương đương **đổi tên field trong data frame**. Tùy matcher và phiên bản, tên hiển thị có thể được dùng theo cách khác với tên nội tại. Vì vậy sau mỗi thay đổi tên, hãy kiểm tra **matcher thực sự đang chọn field nào** trong editor/preview của Grafana.

### 3.1. Ví dụ một đường metrics có nhiều tên

Giả sử query A:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

Với service checkout:

| Giai đoạn | Tên hoặc nhận dạng | Điều phải kiểm tra |
|---|---|---|
| Prometheus result | Metric value có label `service=checkout` | Labels/series identity |
| Sau Labels to fields | Có thể thành field `checkout` tùy cấu hình | Tên field và shape sau transformation |
| Sau Rename by regex | `checkout_rps` | Có thật tên cuối như dự kiến không? |
| Sau Display name override | `Checkout requests/s` | Tên hiển thị có đúng không? |
| Matcher override cũ | `Value` hoặc tên series cũ | Còn khớp field cuối không? |

Một matcher **by name** cũ có thể ngừng khớp sau transformation; một matcher regex quá rộng có thể khớp thêm `checkout_errors_pct`. Không có bước nào nên được suy đoán; phải đọc dữ liệu/preview thực.

## 4. Chọn đúng matcher theo mức ổn định của field

Trong giao diện Grafana, nhóm **Overrides → Add field override → Fields with ...** có các phương thức chọn field. Tên chính xác và tính khả dụng tùy phiên bản/visualization.

| Matcher thường gặp | Chọn theo | Khi có ích | Rủi ro sau refactor |
|---|---|---|---|
| **Fields with name** | Tên field cụ thể | Một field có danh tính ổn định | Đổi tên/rename hoặc labels làm tên thay đổi |
| **Fields with name matching regex** | Biểu thức chính quy | Một nhóm field có quy ước tên chặt | Regex quá rộng, lọt field mới |
| **Fields with type** | Kiểu như numeric/string/time (nếu UI hỗ trợ) | Cấu hình chung cho nhóm cùng kiểu | Phủ toàn bộ numeric fields dù đơn vị khác |
| **Fields returned by query** | Query/ref ID như `A`, `B` khi được hỗ trợ | Tách các fields theo query gốc | Merge/join/reduce có thể làm khó truy vết nguồn/ref ID |
| **Các matcher khác** | Theo khả năng plugin/phiên bản | Trường hợp chuyên biệt | Phải đọc tài liệu đúng version và kiểm chứng |

### 4.1. Matcher theo tên: cụ thể nhưng giòn khi tên đổi

Ví dụ:

```text
Matcher: Fields with name = checkout_errors_pct
Property: Unit = Percent (0–100)
Property: Thresholds = 1, 5
```

Nếu transformation đổi field thành `checkout_error_ratio_pct`, matcher cũ không còn đáp ứng tên mong đợi. Một panel có thể trở về default unit hoặc nhận thuộc tính từ override khác.

Hãy đặt matcher bằng **tên cuối cùng đã được kiểm chứng**, không dựa vào một tên field tự nghĩ ra.

### 4.2. Regex: dùng có chủ đích và giới hạn phạm vi

Regex minh họa để chọn chính xác hai field phần trăm của service checkout:

```regex
^checkout_(error_ratio|availability)_pct$
```

Nó không nên khớp `checkout_requests_per_second` hoặc `checkout_latency_seconds`. Dấu `^` và `$` giúp ràng buộc cả chuỗi theo một quy ước tên.

Regex quá rộng:

```regex
checkout
```

có thể khớp nhiều field chứa “checkout”, bao gồm traffic, latency, errors và những field xuất hiện về sau. Nếu override đặt unit Percent, những field mới có thể bị hiển thị sai đơn vị.

**Dùng regex như một hợp đồng đặt tên**, không dùng để “cầu may khớp được ít nhất một field”. Sau mỗi thay đổi schema, kiểm thử cả **những field phải khớp** lẫn **những field không được khớp**.

### 4.3. Matcher theo type không giải quyết khác biệt đơn vị

Cả `requests_per_second`, `latency_seconds`, `error_ratio_pct` và `memory_bytes` đều là **number**. Một override “All numeric fields → Unit Percent” sẽ sai cho ba field không phải phần trăm.

Matcher theo type có thể hợp lý với thuộc tính chung như decimals của một nhóm đã biết, nhưng **không nên dùng cho ngữ nghĩa riêng** như unit, threshold SLO hoặc data link.

### 4.4. Matcher theo query/ref ID: ổn định trong một số tình huống, không phải mọi transformation

Nếu Query A trả throughput và Query B trả error ratio, một override theo **Fields returned by query B** có thể giúp áp màu/đơn vị cho series của query B mà không dựa vào tên service đổi theo variables.

Nhưng cần xác minh:

- Query B có **một hay nhiều loại field** với những unit khác nhau?
- Transformation **Join by field / Merge / Group by / Reduce** có còn giữ nguồn gốc query theo cách matcher sử dụng không?
- Ref ID có bị đổi từ `B` sang `C` khi chỉnh query editor không?
- Có thêm query B mới hoặc tách B thành các expressions khác không?

Nếu không thể chứng minh matcher còn trỏ đúng field sau transformation, dùng matcher khác hoặc đổi cách tổ chức query/panel.

## 5. Những transformations dễ làm override ngừng đúng

Các transformations thay đổi **shape**, **field names**, **field types**, **labels** hoặc **số frames**. Mỗi thay đổi ấy có thể ảnh hưởng matcher.

| Transformation | Thay đổi thường gặp | Override cần kiểm tra |
|---|---|---|
| **Organize fields by name** | Đổi tên, ẩn hoặc sắp xếp field | Matcher by name, tên link/legend, field bị ẩn |
| **Rename by regex** | Đổi tên field theo pattern | Matcher by name/by regex và tên sau rename |
| **Labels to fields** | Đưa labels thành columns hoặc đổi cách nhóm series | Matcher name, loại field được tạo, nhãn service |
| **Join by field** | Ghép nhiều data frames theo khóa | Trường số trùng tên, provenance, null sau join |
| **Merge series/tables** | Kết hợp frames có cấu trúc tương thích | Trường bị nhập hoặc đổi tên |
| **Group by** | Nhóm hàng và tính aggregation mới | Tên field mới, unit/threshold của phép tính |
| **Reduce** | Biến chuỗi thời gian thành giá trị tóm tắt | Last/Mean/Max, tên field và display style |
| **Add field from calculation** | Tạo một field số mới | Đơn vị, mẫu số, threshold, matcher field mới |
| **Convert field type** | Thay number/string/time/boolean | Matcher by type, khả năng áp thresholds/data links |
| **Filter fields by name** | Bỏ một số field | Override trở thành mồ côi hoặc vô tình áp field còn lại |
| **Partition by values** | Chia frames theo giá trị category | Display names, labels, số series và matcher |
| **Prepare time series** | Đổi cách bố trí wide/long/multiple frames | Tên và nhãn series, target của overrides |

Tên tùy chọn cụ thể có thể khác theo phiên bản Grafana. Không phải mọi transformation luôn được sử dụng được cho mọi dạng frame. Quan trọng là kiểm tra **dữ liệu và field identities sau bước cuối**, không suy từ tên transformation.

### 5.1. Ví dụ Rename by regex làm override mồ côi

Ban đầu panel có field:

```text
checkout_error_ratio_pct
```

Matcher cũ:

```text
Fields with name = checkout_error_ratio_pct
Unit = Percent (0–100)
Thresholds = 1, 5
```

Sau transformation đổi tên thành:

```text
checkout_5xx_pct
```

Nếu matcher dựa trên tên cũ, field mới có thể **không còn được override**. Query vẫn cho một chuỗi số; nếu default unit là `short`, người xem thấy 2,4 thay vì 2,4% và có thể không nhận ra thiếu đơn vị.

Hướng sửa là kiểm tra **tên field cuối**, cập nhật matcher theo tên đúng hoặc chuẩn hóa transformation để giữ một ID/tên bền vững phù hợp yêu cầu.

### 5.2. Ví dụ Labels to fields làm nhãn thành tên cột

Trước transformation:

| Time | Value | Labels |
|---|---:|---|
| 10:00 | 40 | `service=checkout` |
| 10:00 | 18 | `service=payment` |

Sau khi đưa labels thành fields, kết quả có thể được biểu diễn thành:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 40 | 18 |

Một override dựa trên trường `Value` không còn mô tả hai cột mới. Nếu đặt override theo regex `.*` để “cứu” cấu hình, nó có thể áp sang cả `Time` hoặc field số khác được thêm sau.

Cách an toàn:

1. Xác minh field names sau Labels to fields.
2. Chọn matcher đủ hẹp cho nhóm mong muốn.
3. Nếu các cột represent cùng unit và threshold, có thể dùng quy ước tên nhóm như `^rps_(checkout|payment)$` sau khi rename có kiểm soát.
4. Nếu tên service động, cân nhắc matcher theo query hoặc tách panel theo đại lượng, không hard-code danh sách service sẽ thay đổi liên tục.
5. Test thêm **một service mới** để thấy override có áp đúng hay không.

### 5.3. Join by field làm trùng tên hoặc mất nguồn gốc

Giả sử Query A trả `requests_per_second`, Query B trả `errors_per_second`. Khi join theo field `Time` hoặc `service`, đầu ra có thể chứa nhiều numeric fields hoặc tên được đổi để tránh trùng.

Nếu cả hai query ban đầu đều có tên field `Value`, transformation có thể tạo một tập tên khác với trước. Matcher by name `Value` trở nên mơ hồ hoặc không khớp.

Cần kiểm tra:

- Key join có đồng nhất **kiểu** và **giá trị** không?
- Có hàng null do timestamps không trùng không?
- Sau join, đâu là field **requests**, đâu là field **errors**?
- Một field có bị nhân đôi do join 1-n không?
- Ref ID/source metadata còn có thể được matcher theo query nhận diện không?
- Field mới có bị gán nhầm unit hoặc data link không?

**Không đổi matcher trước khi sửa một phép join sai.** Nếu data frame đã mất hàng hoặc nhân đôi số, đổi màu chỉ che lỗi.

### 5.4. Reduce làm đổi câu hỏi thống kê

Một Time series có `error_ratio_pct` theo từng phút. Sau **Reduce → Last**, field đại diện **giá trị cuối** của chuỗi; sau **Reduce → Max**, đại diện **đỉnh lớn nhất**; sau **Reduce → Mean**, đại diện **trung bình các điểm đã query**.

Cả ba vẫn có thể được hiển thị thành một Stat, nhưng không trả lời cùng câu hỏi. Nếu matcher threshold 5% vốn dùng cho **giá trị hiện tại**, chuyển sang Max có thể khiến Stat đỏ vì một spike quá khứ dù hệ thống đã phục hồi. Matcher có khớp đúng vẫn **chưa đủ**: reduction phải đúng mục tiêu vận hành.

### 5.5. Add field from calculation tạo field mới cần ngữ nghĩa mới

Giả sử hai fields có tốc độ:

- `requests_per_second`: requests/s.
- `errors_per_second`: errors/s.

Tạo:

\[
\text{error ratio (\%)}=100\times\frac{\text{errors per second}}{\text{requests per second}}
\]

Field mới phải được nhận diện là **Percent (0–100)**, không kế thừa unit req/s của các field gốc. Nếu matcher regex trước đó chọn mọi field chứa `per_second`, nó có thể vô tình áp unit sai cho field calculation nếu đặt tên thiếu chặt.

Cần xác nhận: mẫu số khác 0; hai rates cùng time window, population và labels; phép chia khi thiếu dữ liệu không tự được biến thành 0%.

### 5.6. Convert field type làm matcher theo type đổi đối tượng

Một cột `latency_ms` từ SQL có chuỗi `"120"`. Sau Convert field type → Numeric, một override “Fields with type = number” có thể bắt đầu áp vào cột này, dù trước đó không áp. Nếu override ấy đặt unit Percent, latency trở thành “120%” và sai ngữ nghĩa.

Nếu Convert thất bại với `"N/A"` hoặc `"120 ms"`, một số giá trị có thể trở thành null; phải xem Inspect Data để biết lỗi parse, không đọc null là độ trễ bằng 0.

## 6. Kiểm tra một override cần hai phép thử độc lập

Mỗi override nên được nghiệm thu theo **hai câu hỏi**.

**Câu hỏi A: matcher chọn đúng field chưa?**

- Field cần chọn có thực sự được match?
- Field không liên quan có bị chọn nhầm không?
- Field sau transformation có tên/type/labels như người thiết kế dự kiến không?
- Khi thêm service hoặc đổi biến, tập fields được match có thay đổi đúng quy tắc không?

**Câu hỏi B: thuộc tính áp lên field ấy còn đúng không?**

- Unit có đúng đơn vị gốc của query không?
- Thresholds có đúng dải 0–1, 0–100, giây/ms, bytes/GiB không?
- Value mappings có đúng nghĩa state hoặc HTTP status không?
- Data links/URLs có truyền đúng field và labels không?
- Axis placement và scale có làm so sánh sai không?
- Color scheme có phản ánh thresholds/value mappings như dự định không?

Một override **khớp sai field** là lỗi matcher. Một override **khớp đúng field nhưng đặt unit sai** là lỗi cấu hình/ngữ nghĩa. Hai loại cần được phát hiện riêng.

### 6.1. Ma trận đối chiếu trước/sau transformation

Ví dụ dashboard `Checkout Operations`:

| Thuộc tính | Trước thay đổi | Sau thay đổi mong muốn | Kết quả cần thử |
|---|---|---|---|
| Field traffic | `Value {service=checkout}` | `checkout_rps` | Có unit req/s |
| Field error ratio | `Value {service=checkout}` của Query B | `checkout_5xx_pct` | Có unit Percent (0–100) |
| Error threshold | 1% và 5% theo Query B | 1 và 5 trên field 0–100 | Đúng màu tại giá trị biên |
| Field latency | `duration_seconds` | `checkout_latency_s` | Unit seconds, threshold theo giây |
| Data link logs | Liên kết tới Loki bằng service/time | Vẫn nhận đúng checkout/time | Mở Explore với filter đúng |
| Trace link | Trace ID từ cột log/derived field | Link chỉ hiện khi trace_id có thật | Không tạo URL lỗi hoặc lộ token |
| Panel render | Time series 3 đại lượng | Cùng ngữ nghĩa, tên rõ | Không hiện trục/đơn vị sai |
| Metadata | Query A/B có nguồn rõ | Giữ khả năng truy vết | Inspect và JSON nhất quán |

Kết quả yêu cầu được kiểm tra **trên dữ liệu thật hoặc môi trường thử được phê duyệt**, không chỉ trên một ảnh screenshot của panel khi chưa có dữ liệu.

## 7. Ví dụ Prometheus: RPS và tỷ lệ HTTP 5xx

Giả sử ứng dụng instrument counter `http_server_requests_total` với labels `service`, `status`, `environment`. Đây là tên metric/labels minh họa; cần thay bằng số liệu thật.

**Query A — throughput (requests/s):**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

**Query B — HTTP 5xx ratio (%):**

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"$service"
    }[$__rate_interval]
  )
)
```

Lưu ý:

- Biến `$service` phải tồn tại và cách nội suy regex/multi-select phù hợp cấu hình dashboard.
- Query B trả tỷ lệ trên **0–100** khi mẫu số và nhãn hợp lệ. Nếu không có series 5xx hoặc không có traffic, kết quả có thể rỗng/không xác định; không mặc định thay bằng 0.
- Cùng labels/cửa sổ giúp kết quả dễ đối chiếu, nhưng query A và B vẫn mang **đơn vị khác nhau**.
- Nếu dùng một panel cho cả RPS và error ratio, nên cân nhắc **hai trục Y với nhãn rõ** hoặc tách thành hai panel để tránh gây hiểu lầm.

### 7.1. Override theo query trước transformation

Một cấu hình logic:

```text
Query A: throughput
Override A: Fields returned by query A -> Unit req/s

Query B: error ratio
Override B: Fields returned by query B -> Unit Percent (0–100)
Override B: Threshold 1, 5
```

Cấu hình này có thể dễ duy trì khi danh sách service thay đổi, **nếu** phiên bản Grafana hỗ trợ matcher theo query và query outputs còn được gắn đúng nguồn sau transformation.

### 7.2. Sau khi tạo field bằng transformation

Giả sử transformation tạo các field:

```text
checkout_rps
payment_rps
checkout_5xx_pct
payment_5xx_pct
```

Có thể chọn matcher dựa trên quy ước tên:

```regex
^.+_rps$
```

để áp **unit requests/s** cho các throughput fields, và:

```regex
^.+_5xx_pct$
```

để áp **Percent (0–100)** và thresholds cho các error ratio fields.

**Chỉ an toàn khi** tên field cuối thực sự mang các suffix này, không có field khác dùng suffix với ngữ nghĩa khác, và regex engine/matcher áp như mong đợi. Regex `^.+_rps$` không phù hợp nếu sau này xuất hiện `logs_rps` được đặt tên sai hoặc metric có đơn vị không phải request/giây.

### 7.3. Kiểm tra thêm service động

Khi dashboard variable `$service` cho phép multi-select:

1. Chọn chỉ `checkout`.
2. Chọn chỉ `payment`.
3. Chọn cả hai.
4. Chọn *All* nếu có.
5. So tên/đơn vị/ngưỡng của mọi field mỗi lần.

Đây là thử nghiệm phát hiện matcher **chỉ đúng với một service cố định** nhưng sai khi thêm series mới. Cần kiểm tra cả trường hợp labels thay đổi hoặc một service không có dữ liệu trong cửa sổ.

## 8. Ví dụ Loki: log lines, log counts và field links

Loki trả hai loại đầu ra cần phân biệt: **dòng log** hoặc **metric query** tính ra số.

### 8.1. Log query và derived fields

Ví dụ một log query:

```logql
{service_name="checkout"} |= "timeout"
```

Dòng log có thể chứa các fields như `timestamp`, `message`, `level`, `trace_id`. Một **derived field** hoặc data link có thể dùng `trace_id` để mở Tempo nếu đã được cấu hình trong data source/panel và giá trị được parse đúng.

Nếu thêm transformation đổi tên hoặc xóa `trace_id`, một link dựa vào field cũ có thể không còn tham số hợp lệ. Nhưng một link vẫn hiển thị trong UI không chứng minh nó mở được trace đúng. Cần thử:

1. Xem `trace_id` có thật trong data frame/log details.
2. Xem tên field sau parse/rename.
3. Kiểm tra biến URL hoặc field reference mà link sử dụng.
4. Mở bằng user có quyền và xác nhận đúng trace/time range/tenant.

**Data link và derived field có thể được cấu hình ở các lớp khác nhau**. Không nên mặc định mọi link từ Loki đều là panel override. Hãy xác định link thuộc **data source derived fields** hay **panel field configuration** trước khi sửa.

### 8.2. Loki metric query có unit riêng

Đếm số log timeout trong cửa sổ 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Đơn vị là **log lines trong cửa sổ 5 phút**, không phải requests/s. Tốc độ logs/giây:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Nếu thay query `count_over_time()` bằng `rate()` nhưng giữ override unit “logs/5m” hoặc threshold dùng số log trong 5 phút, panel sẽ đánh giá sai dù field name không đổi.

**Đổi biểu thức mà không đổi tên field cũng có thể làm override sai ngữ nghĩa.** Vì thế thử nghiệm phải kiểm tra cả **query unit**, không chỉ matcher.

### 8.3. Không ép log text thành metric bằng override

Một field `message` kiểu string không trở thành numeric metric chỉ vì đặt unit “Count”. Muốn xem số lỗi theo thời gian, phải dùng LogQL metric query hoặc pipeline có phép tính đúng. Field override không sửa được shape của data frame logs để tự tạo chuỗi số có ý nghĩa.

## 9. Ví dụ Tempo: thay đổi trace fields và data links

Tempo cung cấp trace/span data có cấu trúc chuyên biệt. Những gì hiển thị trong Trace view không mặc định là cùng kiểu field như numeric Time series.

Tình huống:

- Panel Table có cột `trace_id`, `service_name`, `duration_ms` từ một nguồn truy vấn phù hợp.
- Override đặt field `duration_ms` thành unit milliseconds.
- Override khác tạo data link theo `trace_id` sang Tempo.
- Sau transformation, cột `trace_id` bị đổi thành `traceID`, cột `duration_ms` bị đổi thành `duration_s` và giá trị đã được chia 1.000.

Những thứ cần sửa:

| Đối tượng | Trước | Sau | Kiểm tra |
|---|---|---|---|
| Duration field | `duration_ms`, số ms | `duration_s`, số giây | Unit theo giây và threshold quy đổi |
| Link matcher | Field `trace_id` | Có thể là `traceID` | Matcher còn đúng? URL biến còn đúng? |
| Display name | `Duration (ms)` | `Duration` hoặc `Duration (s)` | Không tạo nhãn sai |
| Trace context | `service_name`, `trace_id` | Có thể đổi/cắt sau Join/Reduce | Link có truyền đúng ID không? |
| Field type | String ID, number duration | Kiểu vẫn đúng? | Không parse ID như số |

Chỉ đổi nhãn từ `duration_ms` sang `duration_s` **không tự chia số cho 1.000**. Nếu field có tên `duration_s` nhưng giá trị vẫn 420, người xem có thể hiểu thành 420 giây thay vì 420 ms. Cần xác nhận giá trị thực và đơn vị bằng Inspect Data.

**Cảnh báo:** một trace ID là chuỗi định danh, không phải giá trị số đo; không chuyển sang Numeric chỉ vì gồm chữ số/hex. Một derived field trace ID còn cần giữ định dạng chính xác, tránh mất chữ số đầu, thay đổi chữ hoa/thường không theo quy tắc hoặc cắt giá trị.

## 10. Những thuộc tính override phải kiểm tra sau rename/transform

### 10.1. Unit và decimals

| Giá trị gốc | Unit phù hợp | Sai lầm phổ biến |
|---|---|---|
| `0.125` giây | Seconds (duration), có thể hiện 125 ms | Đặt đơn vị `ms` khi giá trị vẫn 0,125 giây |
| `125` milliseconds | Milliseconds | Đặt Seconds dù không đổi giá trị |
| `0.8` biểu thị 80% | Percent (0–1) | Dùng Percent (0–100) làm thành 0,8% |
| `80` biểu thị 80% | Percent (0–100) | Dùng Percent (0–1) làm thành 8.000% |
| `1073741824` bytes | Bytes | Đặt GiB như số đã chuyển nhưng giá trị còn bytes |
| `42` requests/second | Requests/s | Gán unit Percent vì regex match nhầm |

Decimals chỉ thay cách hiển thị số thập phân, không khôi phục độ chính xác đã bị làm tròn trong truy vấn/aggregation. Nếu giá trị gần ngưỡng, cần xem raw value và quy tắc so sánh, không kết luận theo chữ số tròn trên tooltip.

### 10.2. Thresholds và min/max

Một field error ratio được đổi từ dải **0–1** sang **0–100** bằng phép nhân 100. Nếu trước đó threshold là **0,05** cho 5%, sau transformation phải kiểm tra threshold **5** (khi dùng mode Absolute trên dữ liệu 0–100).

**Không nhầm Grafana Threshold Mode Percentage với field metric tính phần trăm.** Percentage mode thường định vị ngưỡng theo dải Min/Max của field, khác việc so tỷ lệ HTTP lỗi đã tính. Với SLI 5xx 0–100, một threshold **Absolute = 5** rõ nghĩa hơn một Percentage mode chưa có Min/Max đáng tin.

Nếu transformation tạo `null` hoặc query không có series, threshold/mapping không nên tự chuyển trạng thái thành “healthy = 0%”. Cần quy tắc No data riêng.

### 10.3. Axis placement, scale và overrides

Nếu panel Time series chứa throughput và error ratio, bạn có thể dùng **hai trục** với unit riêng hoặc tách thành hai panel. Sau đổi tên, kiểm tra:

- Series nào dùng trục **trái/phải**?
- Unit của từng trục có đúng?
- Min/Max/scale (linear/log) có đúng ý nghĩa dữ liệu?
- Một override theo regex có đặt log scale cho tỷ lệ có giá trị **0** không?
- Người xem có suy ra quan hệ nhân quả từ hai trục do cùng hình dạng đường không?

Field override sai trục có thể khiến một chuỗi gần như biến mất mà query vẫn trả đầy đủ data points.

### 10.4. Value mappings và colors

Value mapping cho field `up` có thể định nghĩa:

| Giá trị | Text | Màu minh họa |
|---:|---|---|
| 1 | SCRAPE OK | Xanh |
| 0 | SCRAPE FAILED | Đỏ |
| null | NO DATA | Xám/trạng thái thiếu |

Sau transformation đổi field name hoặc convert field type từ number sang string `"1"`/`"0"`, mapping theo số có thể không còn khớp như dự kiến. Kiểm tra cả **kiểu field** và **giá trị mẫu**, không chỉ có tên mới.

Với Status/State timeline, một mapping đúng trong Table chưa chắc hiển thị giống y hệt nếu visualization khác có cách dùng color scheme riêng. Kiểm thử trên **loại panel cuối**.

### 10.5. Data links và variables

Một data link có thể dùng:

- Giá trị của field đang được nhấp.
- Giá trị từ field khác **trong cùng hàng**, nếu data link/panel hỗ trợ cú pháp reference tương ứng.
- Dashboard variables.
- Time range, data source hoặc context mà link có thể truyền.

Nếu một field được rename, link dựa vào **tên field cụ thể** có thể ngừng lấy được giá trị. Nếu field bị loại khi Reduce/Group by, thông tin trace ID/service ID có thể không còn ở hàng hiện tại.

Thực hành bắt buộc: **nhấp thử link sau transformation**, không chỉ kiểm tra thấy biểu tượng link còn xuất hiện. Đích phải mở đúng service, query, time range và trace ID; quyền backend vẫn áp dụng. Không nhúng token/secrets vào URL.

## 11. Bảng tác động khi đổi cấu trúc query hoặc transformation

| Thay đổi | Nguy cơ ảnh hưởng matcher | Nguy cơ ảnh hưởng ngữ nghĩa |
|---|---|---|
| Đổi tên `Value` → `RPS` | By name có thể không khớp | Nếu dữ liệu giữ nguyên, unit vẫn req/s |
| Đổi PromQL `rate()` → `increase()` | Tên field có thể giữ nguyên | Requests/s trở thành số requests/cửa sổ |
| Đổi `rate[5m]` → `rate[1h]` | Matcher thường không đổi | Thời gian làm mượt, threshold cần xem lại |
| Thêm `sum by(service)` | Series labels và names đổi | Có thể đổi từ aggregate tổng sang từng service |
| Bỏ `service` khỏi grouping | Matcher theo labels/display name đổi | Mất danh tính service |
| Dùng Labels to fields | Tên cột thay đổi | Có thể vẫn cùng unit nhưng số fields thay đổi |
| Rename by regex | By name/by regex cần kiểm tra | Tên có thể trở nên sai mô tả |
| Join metrics với một bảng khác | Fields và provenance đổi | Có thể nhân giá trị, null, lệch time |
| Convert string → number | By type bắt đầu khớp | Parse lỗi có thể tạo null |
| Thêm calculation ×100 | Tên/field mới | Ratio 0–1 thành 0–100, threshold phải đổi |
| Reduce Mean → Max | Tên và số rows có thể đổi | Panel chuyển từ trung bình sang đỉnh |
| Thêm một service mới | Regex có thể áp thêm/mất series | Color/threshold phải phù hợp entity mới |
| Thay panel Table → Stat | Matcher vẫn có thể khớp | Tập giá trị được tóm tắt theo reduction |
| Thay Loki count → rate | Tên series có thể giữ | Unit và ngưỡng count/logs/s khác |
| Đổi trace ID field | Matcher data link có thể không khớp | Trace target bị rỗng hoặc sai |

Bảng này là lý do cần **regression check** cho field overrides sau refactor, không chỉ mở lại một lần xem có dữ liệu hay không.

## 12. Quy trình kiểm tra override sau một thay đổi

### Bước 1 — Ghi lại ý định trước khi sửa

Viết một bảng nhỏ:

| Field mục tiêu | Nguồn | Unit gốc | Override mong muốn | Matcher đang dùng |
|---|---|---|---|---|
| Checkout RPS | Prometheus Query A | requests/s | Unit req/s, trục trái | Theo Query A hoặc tên rõ |
| Checkout 5xx | Prometheus Query B | Percent 0–100 | Unit %, threshold 1 và 5, trục phải | Theo Query B hoặc regex `_5xx_pct$` |
| Trace ID | Loki/Tempo/Table | string ID | Data link Tempo | Theo field trace ID đúng |
| Latency | Prometheus/Tempo metrics | seconds | Unit seconds, threshold 0,3 | Theo field tên rõ |

Nếu không biết unit gốc, phải kiểm tra query trước. Việc ghi **matcher hiện tại** giúp phân biệt lỗi có sẵn với lỗi do refactor.

### Bước 2 — Chạy query trong Explore

Chọn đúng data source, time range, variables và query mode:

- Prometheus: xem **series labels**, Instant/Range, type/values.
- Loki: xác định log lines hay numeric metric query, labels và derived fields.
- Tempo: xác định trace/metrics result, attributes và trace IDs.
- Với nguồn SQL/JSON tương thích: xem field names, types và giá trị.

Xác nhận query **trả dữ liệu có ý nghĩa** trước khi kiểm tra màu.

### Bước 3 — Inspect → Data trước/sau transformations

Trong panel, mở **Inspect → Data**. Tùy phiên bản có thể có tùy chọn xem dữ liệu sau/bỏ transformations; nếu không, tạm vô hiệu từng transformation trong bản thử và quan sát output theo thứ tự.

Ghi nhận:

1. Số frames và số fields.
2. Field names và labels cuối.
3. Type time/number/string/boolean.
4. Giá trị mẫu, null, số series.
5. Ref IDs/source metadata nếu còn.
6. Các fields bị ẩn hoặc bị gộp.
7. Field mới được tính có unit/semantics gì.

Không chỉ mở Table và nhìn tên cột; phải xác nhận type và giá trị thô.

### Bước 4 — Mở panel editor → Overrides

Với **từng override**:

1. Đọc matcher được cấu hình.
2. Xác định **những fields thực tế đang được match** qua preview/quan sát phù hợp UI hiện tại.
3. Xem các properties đang áp: unit, thresholds, mappings, axis, color, links.
4. So với bảng dự kiến ở Bước 1.
5. Kiểm tra có matcher khác cũng chọn các fields đó không.
6. Thử field không được chọn để phát hiện regex quá rộng.
7. Điều chỉnh matcher hoặc transformations chỉ khi đã biết rõ nguyên nhân.

Nếu matcher không còn có field nào, không nên giữ nó như “cấu hình dự phòng” không được document. Quy tắc mồ côi dễ khiến người sau tin rằng ngưỡng đã được áp, trong khi thực tế nó không có tác dụng.

### Bước 5 — Kiểm thử dữ liệu biên

Ít nhất nên kiểm tra:

- Một service/series đã tồn tại.
- Một service mới hoặc biến chọn nhiều giá trị.
- Giá trị bình thường, cao, đúng ngưỡng (nếu có môi trường thử).
- Giá trị 0, `null`, **No data**, query error.
- Field chứa string có vẻ giống số.
- Time range dài/ngắn khác nhau.
- Sau transformation có field cùng kiểu nhưng đơn vị khác.
- Một data link có đủ trace ID và một hàng thiếu trace ID.

Không chỉnh dữ liệu production để “tạo lỗi” chỉ nhằm thử màu; dùng môi trường lab hoặc snapshot dữ liệu đã được phê duyệt.

### Bước 6 — Save, reload và xem lại

1. Áp dụng thay đổi panel nếu UI yêu cầu.
2. **Save dashboard** (Apply trong panel không nhất thiết đồng nghĩa Save dashboard).
3. Tải lại, xác nhận unit/threshold/links còn đúng.
4. Nếu dashboard được quản lý bằng Git/provisioning, kiểm tra cấu hình chính đã được cập nhật.
5. Mở bằng quyền người dùng mục tiêu: Viewer/Editor, đúng tenant và data sources.
6. Ghi lại kết quả một lần regression check để nhóm biết override nào đã được thử.

## 13. Cách đọc dashboard JSON khi override không khớp

Grafana lưu field defaults và overrides trong cấu hình panel/dashboard. Tùy phiên bản, cấu trúc JSON có thể có một dạng tương tự:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "short"
    },
    "overrides": [
      {
        "matcher": {
          "id": "byName",
          "options": "checkout_5xx_pct"
        },
        "properties": [
          {
            "id": "unit",
            "value": "percent"
          },
          {
            "id": "displayName",
            "value": "Checkout HTTP 5xx (%)"
          }
        ]
      }
    ]
  }
}
```

**Đây là fragment minh họa, không phải dashboard JSON hoàn chỉnh để import**. Nó giúp đọc:

- `defaults.unit`: đơn vị mặc định.
- `overrides[].matcher`: quy tắc chọn field.
- `properties[]`: những thuộc tính đặt lên fields match.
- `byName / checkout_5xx_pct`: matcher cụ thể trong ví dụ, cần xác nhận tên field thật.

Nếu transformation đổi field thành `checkout_http_errors_pct` nhưng JSON còn `"options": "checkout_5xx_pct"`, đó là một dấu hiệu rõ ràng phải kiểm tra matcher. Tuy nhiên **JSON đúng cú pháp chưa chứng minh UI áp đúng**, vì kết quả còn phụ thuộc tên và metadata field sau query/transform.

### 13.1. Dùng JSON để kiểm tra cấu hình bị ghi đè

Khi panel đổi tên field và thay đổi được lưu từ UI, cần xác nhận:

- Đã lưu **đúng dashboard UID** chưa?
- Có đang xem một panel được nhân bản với overrides cũ không?
- Provisioning có ghi đè thay đổi sau reload không?
- Data source UID hoặc query Ref ID có khác giữa staging/production không?
- Có field matcher không còn tồn tại trong output không?
- Matchers regex có syntax còn tương thích với phiên bản hiện tại không?

Nếu quy trình công ty quản lý dashboard dưới dạng mã nguồn, chỉ thay trong UI có thể không đủ. Cần đưa thay đổi vào **nguồn sự thật (source of truth)** và kiểm tra trên instance đích sau deploy.

### 13.2. Quy tắc version control

Khi review thay đổi field customization, diff nên trả lời được:

1. **Field mới tên gì và vì sao đổi?**
2. **Overrides cũ nào bị ảnh hưởng?**
3. **Matcher mới khớp tập fields nào?**
4. **Unit và threshold còn đúng theo query mới không?**
5. **Data links nào được kiểm chứng sau rename?**
6. **Có test với variables/time range và các trường hợp No data không?**

Review tên field riêng mà không review overrides là chưa đủ.

## 14. Tình huống điều tra: lỗi 5xx giảm về “0” sau khi đổi transformation

Nhóm có dashboard `Checkout Operations`. Query B trả 5xx ratio và trước đây Stat đỏ khi tỷ lệ trên 5%. Sau đợt refactor:

- Developer đổi tên field từ `Value` thành `HTTP error rate`.
- Thêm **Join by field** giữa throughput và error ratio.
- Thêm Reduce/Organize để Stat chỉ hiện một cột.
- Stat hiện “0” và màu xanh, trong khi Loki có nhiều log lỗi.

### 14.1. Những khả năng cần kiểm chứng

1. Matcher byName `Value` không còn khớp; unit/threshold được mất hoặc kế thừa nhầm.
2. Join theo thời gian không khớp, tạo `null` cho error ratio.
3. Transformation thay null bằng 0.
4. Reduce chọn **Last non-null** hoặc **Mean** khác với ý định.
5. Query B bị lọc nhầm service, environment hoặc time range.
6. Query trả tỷ lệ 0–1 nhưng threshold vẫn đặt ở 5 thay vì 0,05.
7. Một override “all numeric fields” đang đặt màu/đơn vị không đúng.
8. UI có mapping No data → 0/healthy, che mất thiếu dữ liệu.

### 14.2. Quy trình gỡ lỗi có bằng chứng

1. Cố định time range tuyệt đối quanh lúc log lỗi xuất hiện.
2. Chạy query B trong **Explore**; đối chiếu giá trị 5xx ratio thô và mẫu số.
3. Kiểm tra Query inspector xem query A/B thực thi với biến đúng không.
4. Xem Inspect → Data trước Join: có time/number/labels đúng không?
5. Xem sau Join/Reduce: field số nào bị null/đổi tên; phép reduction chọn gì?
6. Trong Overrides, kiểm tra matcher của field ratio và mọi override có thể đè lên nó.
7. Chỉnh query/transform nếu sai dữ liệu; chỉnh matcher nếu nó không khớp; chỉnh unit/threshold nếu sai thang.
8. Kiểm tra No data không tự thành 0.
9. So panel trước/sau trên cùng dữ liệu; Save/reload.

**Kết luận không được đưa ra sớm:** “Bởi vì Stat xanh nên dịch vụ đã hồi phục”. Màu chỉ là kết quả của một chuỗi dữ liệu và cấu hình; nếu chuỗi bị null rồi đổi thành 0, đó là lỗi quan sát chứ không phải hồi phục.

## 15. Thiết kế overrides có khả năng bảo trì

### 15.1. Đặt quy ước tên field có ngữ nghĩa

Một cách đặt tên:

```text
<service>_<metric>_<unit_or_semantic>
checkout_requests_rps
checkout_5xx_ratio_pct
checkout_latency_seconds
payment_requests_rps
payment_5xx_ratio_pct
payment_latency_seconds
```

Đây chỉ là **quy ước gợi ý**. Cần xác nhận tên cuối thực sau transformations và trường service có ký tự đặc biệt hay dấu gạch ngang không. Tên hiển thị ngắn dễ đọc có thể khác field name được dùng để matching.

Tập quy ước giúp regex như `^.+_5xx_ratio_pct$` nhắm đúng các tỷ lệ lỗi và tránh match nhầm latency.

### 15.2. Chọn một trong ba chiến lược

| Chiến lược | Khi phù hợp | Điều kiện thành công |
|---|---|---|
| **Matcher tên cố định** | Chỉ vài field quan trọng, cấu trúc ổn định | Đổi tên phải cập nhật matcher cùng lúc |
| **Matcher regex theo schema tên** | Nhiều service cùng loại metric | Tên/đơn vị chuẩn, regex đủ hẹp, kiểm tra fields mới |
| **Matcher theo query/ref ID** | Mỗi query có một đại lượng đồng nhất | Không để transformations làm mất ý nghĩa nguồn; kiểm thử ref IDs |

Không có chiến lược duy nhất đúng cho mọi panel. Nếu một panel chứa các loại dữ liệu quá khác nhau, **tách panel theo đại lượng** thường giúp field customization an toàn hơn một regex phức tạp.

### 15.3. Không dùng override để sửa sai dữ liệu

| Vấn đề | Nên sửa ở đâu? |
|---|---|
| Counter dùng thẳng nhưng đặt tên “requests/s” | Dùng `rate()` hoặc `increase()` phù hợp trong query |
| Field latency thực tính ms nhưng tên kết thúc bằng `_seconds` | Sửa schema/query hoặc conversion có kiểm chứng |
| Missing values bị join sai | Sửa join/time alignment, không gán màu “healthy” |
| Tỷ lệ 5xx sai mẫu số | Sửa PromQL và labels |
| Log lines không có numeric field | Dùng LogQL metric query nếu mục tiêu là count/rate |
| Trace ID bị cắt/convert lỗi | Giữ field string định danh và sửa parse |
| Matcher áp nhầm unit | Sửa matcher/field organization |
| Data link mất field | Giữ hoặc đổi field reference/link đúng |
| Giới hạn quyền data source | Cấp quyền đúng theo chính sách, không nhúng token |

Overrides là **công cụ trình bày**; chúng không thay thế việc modeling dữ liệu từ backend.

## 16. Bài thực hành: tạo lỗi override rồi sửa bằng Inspect

### Điều kiện

Có quyền chỉnh sửa một dashboard **thử nghiệm** trong Grafana và một Prometheus data source hoạt động. Phần Loki/Tempo là mở rộng nếu đã có dữ liệu. Không chỉnh sửa dashboard production để tái hiện lỗi.

### Phần A — Tạo panel có overrides rõ nghĩa

1. Trong **Explore**, chạy PromQL cho metric có thật và ít nhất hai series có labels khác nhau, ví dụ `up` hoặc counter request.
2. Tạo Time series panel, đặt một override cho một field cụ thể: **Display name**, **Unit** và màu/threshold phù hợp đại lượng.
3. Lưu snapshot tên fields từ Inspect → Data.
4. Ghi matcher hiện tại và chính xác field nào nó chọn.
5. Save dashboard lab, reload, xác nhận override áp đúng.

### Phần B — Tạo lỗi do đổi tên

1. Thêm **Rename by regex** hoặc **Organize fields by name** để đổi một field trong panel lab.
2. Giữ nguyên matcher cũ.
3. Xem panel sau thay đổi: tên, unit, thresholds hoặc màu có khác không?
4. Mở Inspect → Data ghi tên field cuối và kiểu field.
5. Trong Overrides, xác định matcher cũ còn chọn field hay không.
6. Sửa matcher theo tên cuối hoặc chọn chiến lược bền hơn; kiểm tra lại sau reload.

Nếu editor/phiên bản tự cập nhật matcher khi rename, hãy ghi rõ **đã xác minh cơ chế tự cập nhật**, thay vì khẳng định lỗi luôn xảy ra.

### Phần C — Thử regex quá rộng

1. Tạo hoặc dùng hai numeric fields **khác đơn vị**, ví dụ requests/s và error ratio.
2. Chọn matcher regex quá rộng trong **bản thử**, ví dụ khớp tất cả field có `checkout`.
3. Gán unit phần trăm và quan sát field requests/s có bị ảnh hưởng không.
4. Thay regex chặt, ví dụ `^checkout_5xx_ratio_pct$` hoặc suffix phù hợp schema thật.
5. Kiểm tra **field nên khớp** và **field không được khớp**.
6. Ghi quy ước tên cần duy trì để matcher không bị phá khi thêm service.

### Phần D — Thử sau Labels to fields / Join / Reduce

1. Với kết quả nhiều series theo service, áp **Labels to fields** trong bản thử.
2. Kiểm tra tên các cột được tạo, số series và matcher của overrides.
3. Nếu có query A/B, thử **Join by field** và quan sát null/field trùng tên; hoàn tác nếu join không đúng ngữ nghĩa.
4. Thử **Reduce → Last** và **Reduce → Max**, ghi vì sao cùng một ngưỡng có thể cho kết quả khác.
5. Ghi một ma trận **trước/sau**: tên field, unit, threshold, mapping, link.
6. Hoàn tác mọi cấu hình không có ý nghĩa hoặc chỉ dùng cho lỗi giả lập.

### Phần E — Data links và nguồn khác

1. Nếu Loki có log JSON với `trace_id`, cấu hình link tới Tempo theo cách môi trường hỗ trợ.
2. Đổi tên hoặc loại field trong **bản sao lab**; thử link còn hoạt động không.
3. Kiểm tra derived field có thuộc data source hay override của panel.
4. Nếu có Tempo span metrics, thử field duration và xác minh unit giây/ms sau rename.
5. Không dùng các link có token/secrets; thử bằng user mục tiêu.

### Phần F — Lưu và kiểm tra bàn giao

1. Save dashboard, reload.
2. Mở Query inspector và Inspect → Data sau Save.
3. Nếu dùng provisioning/GitOps, đọc lại JSON đã triển khai trong quy trình được phép và so fieldConfig overrides.
4. Đổi variables và time range, kiểm tra matcher với series mới hoặc series vắng mặt.
5. Ghi đầy đủ dấu hiệu lỗi, bước khắc phục và lý do chọn matcher cuối.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt được field gốc, field sau transformation, display name và matcher |
| **AC-02** | Nêu được tối thiểu ba matcher cùng giới hạn của từng loại |
| **AC-03** | Phát hiện một override không còn khớp sau rename và sửa được trong lab |
| **AC-04** | Dùng regex chặt, chứng minh không áp unit vào field không liên quan |
| **AC-05** | Kiểm tra field types/labels/values và số frames trong Inspect Data |
| **AC-06** | Phát hiện lỗi ngữ nghĩa do Reduce/Join/calculation ngay cả khi matcher vẫn khớp |
| **AC-07** | Unit/threshold đúng dải 0–1/0–100, giây/ms, count/rate |
| **AC-08** | Data link đến Loki/Tempo mở đúng context sau đổi field |
| **AC-09** | Xử lý 0/null/No data không bị biến thành trạng thái “healthy” giả |
| **AC-10** | Save/reload, kiểm tra JSON/provisioning và quyền người xem |
| **AC-11** | Có bảng đối chiếu trước/sau và quyết định rõ override nào cần giữ/xóa |

## 17. Checklist kiểm tra override sau refactor

- [ ] Đã chốt **query nguồn, unit, time range và variables** trước khi chỉnh panel.
- [ ] Đã xem **data frames cuối cùng** trong Inspect → Data.
- [ ] Tên field, kiểu field, labels và số frames có thay đổi không?
- [ ] Đã xác định **mọi override match field nào** sau Rename/Organize/Labels to fields/Join/Reduce.
- [ ] Không có override **mồ côi** hoặc matcher regex **quá rộng**.
- [ ] Không dùng matcher theo type để áp cùng unit lên nhiều đại lượng khác nhau.
- [ ] Với matcher theo query, ref ID và nguồn field còn được nhận diện sau transformations.
- [ ] Đã kiểm tra **Unit, Decimals, Min/Max, Axis, Thresholds, Value mappings, Colors**.
- [ ] Đã đối chiếu threshold với **giá trị gốc** của query, không nhầm ms/s hoặc 0–1/0–100.
- [ ] Đã nhấp thử **data links**; mọi field reference còn tồn tại và đúng nội dung.
- [ ] Đã thử **series mới**, multi-select/*All*, đổi environment và time range.
- [ ] Đã thử **null, No data, 0 và query error**.
- [ ] Đã bảo đảm transformations không gây mất hàng/nhân bản/đổi ngữ nghĩa phép tổng hợp.
- [ ] Đã Save và reload dashboard, xác nhận overrides vẫn có hiệu lực.
- [ ] Nếu dùng provisioning, đã review dashboard JSON/fieldConfig và xác minh instance đích.
- [ ] Đã thử bằng người dùng có **quyền truy vấn data sources** phù hợp.
- [ ] Có bằng chứng rõ để reviewer hiểu vì sao matcher mới tốt hơn matcher cũ.

## 18. Câu hỏi tự kiểm tra

1. Vì sao một query trả đúng số liệu vẫn có thể khiến panel hiển thị sai sau Rename by regex?
2. Khác nhau giữa **field name**, **display name** và **field override matcher** là gì?
3. Khi nào nên dùng matcher by name, regex hoặc by query?
4. Vì sao matcher “mọi numeric fields” nguy hiểm khi một panel có RPS, latency và error ratio?
5. Regex `^.+_5xx_pct$` giúp ngăn nhầm field gì? Nó còn rủi ro nào nếu quy ước tên thay đổi?
6. Vì sao Labels to fields có thể làm một matcher `Value` không còn khớp?
7. Join by field có thể gây những sai lệch nào ngoài chuyện đổi tên field?
8. Nếu một field latency đổi từ ms sang seconds, cần kiểm tra những thuộc tính override nào?
9. Chuyển Stat từ Last sang Max có thể làm ngưỡng đỏ dù query và matcher vẫn đúng như thế nào?
10. Vì sao Convert field type có thể khiến một override theo numeric type mới bắt đầu áp lên field?
11. Data link trace ID còn xuất hiện trong menu có chứng minh nó mở đúng trace không?
12. Khi metric query Loki đổi từ `count_over_time()` sang `rate()`, vì sao ngưỡng và unit cần xem lại?
13. Một override có thể match đúng nhưng vẫn sai ngữ nghĩa như thế nào?
14. Khi field theo service thay đổi động do variables, làm sao kiểm tra matcher không bị mồ côi?
15. Nên dùng Query inspector hay Inspect Data để biết field sau transformations?
16. Nếu JSON có `matcher.id="byName"` với tên cũ, cần xác minh gì trước khi sửa?
17. Vì sao Save ở panel editor chưa chắc đủ trong workflow provisioning/GitOps?
18. Lý do nào khiến **No data** không thể thay bằng 0 chỉ để giữ màu xanh?
19. Làm sao chứng minh thay đổi matcher không tác động nhầm đến một field mới xuất hiện trong tương lai?
20. Cần những bằng chứng nào trước khi bàn giao refactor field customization cho người trực?

## Ghi nhớ

**Sau khi đổi tên field hoặc thêm transformation, phải kiểm tra lại mọi field override.** Một matcher có thể không còn chọn field cũ, chọn thêm field mới ngoài ý muốn, hoặc vẫn khớp nhưng unit/threshold/link đã không còn đúng ngữ nghĩa truy vấn.

Quy trình bền vững là **kiểm chứng query → xem data frame sau transformations → xác nhận matcher → đối chiếu thuộc tính → thử các trường hợp biên → Save/reload/provisioning**. Dùng tên/regex có quy ước, không chồng lặp matcher không cần thiết, giữ đúng đơn vị và kiểm tra data links thực sự mở đúng metrics, logs, traces. Với Grafana, một panel hiển thị trông ổn chưa chắc là một panel **đã được kiểm chứng đúng sau refactor**.
