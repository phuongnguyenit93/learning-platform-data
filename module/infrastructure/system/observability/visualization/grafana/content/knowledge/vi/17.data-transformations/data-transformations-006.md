# Chuyển kiểu chuỗi, số và thời gian

## Mục tiêu bài học

Một bảng log trong Grafana hiển thị thời lượng request là `"420.5"`, timestamp là `"2026-12-08T03:10:05Z"` và mã HTTP là `"503"`. Dù nhìn giống số và thời điểm, cả ba có thể đang là **chuỗi (string)**. Khi người dùng thử tính trung bình độ trễ, sắp xếp theo thời gian hoặc dựng Time series, Grafana có thể không áp dụng phép tính như mong đợi vì **kiểu field không phù hợp**.

Transformation **Convert field type** giúp chuyển kiểu dữ liệu của một field sang dạng phù hợp, đặc biệt giữa **String, Number và Time**. Nhưng chuyển kiểu là một thao tác kỹ thuật có thể làm mất thông tin hoặc tạo giá trị null nếu dữ liệu đầu vào không hợp lệ. Nếu nhầm **epoch seconds với epoch milliseconds**, biểu đồ có thể đặt mẫu vào sai thời điểm; nếu nhầm **seconds với milliseconds**, p95 latency có thể sai đến 1.000 lần dù field là Number đúng.

Bài thuộc chương **Biến đổi dữ liệu**, trong module `OBSERVABILITY_VISUALIZATION_GRAFANA` về thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc các nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt **kiểu dữ liệu**, **giá trị**, **đơn vị đo**, **tên hiển thị** và **trạng thái có dữ liệu** của một field.
2. Xác định khi nào nên sử dụng **Convert field type**, khi nào nên chuyển kiểu ở **query/nguồn**.
3. Chuyển **chuỗi số → Number** để sort, tính toán, vẽ biểu đồ và tạo thresholds đúng.
4. Chuyển **chuỗi thời gian hoặc epoch → Time**, xử lý định dạng ngày tháng và múi giờ.
5. Biết giới hạn của **Number → String** và **Time → String**, đặc biệt khi một transformation tiếp theo cần field số hoặc timestamp.
6. Đặt thứ tự hợp lý cho **Extract fields → Convert field type → Filter/Join/Calculate/Sort → Visualization**.
7. Kiểm tra lỗi parse, null/NaN, timezone, độ chính xác số và sự khác biệt giữa giá trị `0` với thiếu dữ liệu.
8. Thực hành với dữ liệu Prometheus, Loki, Tempo và PostgreSQL, kiểm tra bằng **Explore, Inspect → Data và Query inspector**.

> **Nguyên tắc:** **Đúng kiểu không đồng nghĩa đúng ngữ nghĩa.** Một giá trị `420` có thể là milliseconds, bytes hoặc số request; Convert field type chỉ quyết định cách Grafana xử lý nó như một số, không tự tìm được đơn vị thực.

---

## 1. Hiểu ba kiểu chính trước khi chuyển đổi

### 1.1. String — chuỗi ký tự

Một field kiểu **String** chứa văn bản như:

```text
"420.5"
"503"
"2026-12-08T03:10:05Z"
"checkout-api"
"/api/v2/orders/{id}"
```

Trong những ví dụ trên, chuỗi `"420.5"` **trông giống số** và chuỗi ISO 8601 **trông giống thời gian**, nhưng chưa chắc được Grafana nhận là Number hoặc Time. Tùy nguồn dữ liệu và plugin, trường có thể được parse thành kiểu thích hợp ngay từ đầu; không được mặc định mọi JSON numeric value đều là string.

Một chuỗi còn có thể chứa ký hiệu đơn vị, ký tự quốc tế hoặc mã nghiệp vụ:

```text
"420 ms"
"1,234.50"
"1.234,50"
"ERROR"
"00123"
```

Không phải chuỗi nào cũng nên chuyển thành số. Ví dụ `"00123"` có thể là **mã tài khoản hoặc ID** cần giữ số 0 ở đầu; chuyển thành Number sẽ làm mất dạng biểu diễn `00123`.

### 1.2. Number — giá trị số dùng được trong phép toán

Field **Number** phù hợp cho:

- Duration được chuẩn hóa thành số, ví dụ `420.5` milliseconds.
- `error_ratio = 0.038`.
- `request_rate = 84.7` requests/s.
- `memory_bytes = 1048576`.
- `queue_depth = 0`.
- Các mã trạng thái dạng số nếu cần **Value mappings** theo numeric code.

Number hỗ trợ các phép tính/visualization phù hợp, nhưng cần phân biệt:

- **Số thực đo lường:** `0.038` là fraction.
- **Số đếm:** `42` là events.
- **Mã phân loại:** `503` là HTTP status code.
- **Epoch timestamp:** `179...` là một số dùng để chỉ thời điểm nếu schema quy định như vậy.

Nếu field đã là Number, việc chọn **Unit = percent/seconds/bytes** chỉ định dạng cách đọc; nó không làm Number biến thành loại đại lượng khác.

### 1.3. Time — thời điểm có ý nghĩa trên trục thời gian

Field **Time** biểu diễn một mốc thời gian, thường được Grafana dùng cho trục X của Time series, giới hạn thời gian và các thao tác dựa trên timestamp.

Ví dụ cùng một thời điểm:

```text
2026-12-08T03:10:05Z
2026-12-08T10:10:05+07:00
```

Hai chuỗi ISO 8601 trên là **cùng một instant**: 03:10:05 UTC và 10:10:05 ở múi giờ UTC+07. Sau khi parse đúng, Grafana có thể trình bày khác theo dashboard timezone, nhưng không được hiểu thành hai sự kiện cách nhau bảy giờ.

**Time không phải Duration.** `request_duration_ms = 420` là khoảng thời gian; `occurred_at = 2026-12-08T03:10:05Z` là thời điểm. Chuyển duration thành Time để vẽ trục thời gian sẽ làm dữ liệu sai nghĩa.

### 1.4. Phân biệt field type, format, unit và content

| Thuộc tính | Ví dụ | Tác dụng |
| --- | --- | --- |
| **Field type** | String / Number / Time | Quy định loại dữ liệu mà Grafana dùng để xử lý |
| **Raw value** | `"420.5"` | Nội dung nguồn hoặc query trả về |
| **Parsed value** | `420.5` | Kết quả chuyển String → Number |
| **Unit** | milliseconds | Cách diễn giải/định dạng số đo |
| **Decimals** | 1 | Số chữ số hiển thị, không đổi ý nghĩa phép đo |
| **Display name** | `HTTP request duration` | Nhãn đọc được |
| **Value mapping** | `503 → Server error` | Ánh xạ cách hiển thị code, không bắt buộc đổi kiểu |
| **No value** | `—` | Text khi thiếu giá trị trong ngữ cảnh được hỗ trợ |

**Không dùng Unit để thay Convert field type**, và ngược lại. Nếu field đang là String `"420.5"`, đặt Unit milliseconds có thể không làm các phép tính numeric hoạt động. Nếu field đã là Number `420.5` seconds, chuyển sang Number lần nữa không đổi nó thành milliseconds.

---

## 2. Data frames: vì sao Grafana quan tâm kiểu field?

Grafana tổ chức kết quả từ các data sources thành **data frames**, trong đó mỗi field có type và dãy giá trị. Một frame dạng bảng có thể có:

| Time (String ban đầu) | service (String) | duration_ms (String ban đầu) | status (String) |
| --- | --- | --- | --- |
| `2026-12-08T03:10:05Z` | checkout-api | `"420.5"` | `"503"` |
| `2026-12-08T03:10:06Z` | checkout-api | `"73.2"` | `"200"` |
| `2026-12-08T03:10:07Z` | payment-api | `"815.0"` | `"504"` |

Để dùng Time series theo độ trễ, cần một cấu trúc mà visualization nhận được **Time field hợp lệ** và **Numeric field hợp lệ**; sau chuyển đổi:

| Time (Time) | service (String) | duration_ms (Number) | status (String) |
| --- | --- | ---: | --- |
| 2026-12-08 03:10:05 UTC | checkout-api | 420.5 | `"503"` |
| 2026-12-08 03:10:06 UTC | checkout-api | 73.2 | `"200"` |
| 2026-12-08 03:10:07 UTC | payment-api | 815.0 | `"504"` |

Chú ý:

- `status` vẫn là **String**; không nhất thiết phải đổi thành Number nếu chỉ dùng làm một nhãn/danh mục.
- `service` vẫn là String, là chiều định danh.
- `duration_ms` đã là Number, có thể tính Mean/Max, sort theo số hoặc vẽ trên trục giá trị.
- `Time` đã là Time, có thể làm trục thời gian.
- Chuyển type **không tự nhóm theo service**, không tự tạo nhiều series và không tự tính p95. Những bước đó có logic riêng.

### 2.1. Một field có tên “Time” chưa chắc có type Time

Tên cột `Time`, `timestamp`, `created_at` hoặc `date` chỉ là metadata/alias. Nếu giá trị được trả như chuỗi hoặc số không được parse thành thời điểm, visualization vẫn có thể không hiểu nó là trục X.

Tương tự, tên `latency_ms` không chứng minh field là numeric: nó có thể là chuỗi `"420ms"`, chuỗi `"420"` hoặc Number `420`. Luôn kiểm tra **field type thực tế**.

### 2.2. Chuyển field type không tương đương chuyển data frame format

Có các thao tác khác thường bị nhầm:

- **Convert field type:** Đổi type của một field.
- **Extract fields:** Tách dữ liệu trong JSON/string thành fields mới.
- **Labels to fields:** Chuyển nhãn series thành cột.
- **Series to rows / Rows to fields:** Đổi hình dạng bảng/series.
- **Organize fields:** Sắp xếp/đổi tên/ẩn cột.
- **Group by / Reduce:** Tổng hợp, không chỉ đổi type.
- **Join by field:** Kết hợp frames theo khóa, không sửa type theo ý người dùng.

Việc một JSON log có `duration_ms` trong nội dung không bảo đảm Convert field type có thể chọn field đó. Phải **Extract fields** hoặc sử dụng query format thích hợp để `duration_ms` trở thành field trước.

---

## 3. Khi nào cần Convert field type?

### Có ích khi

1. Một SQL/plugin trả `duration_ms` là String nhưng thực tế mọi giá trị hợp lệ đều là numeric text.
2. Loki log JSON có trường `"duration_ms": "420.5"` và người dùng muốn tính toán hoặc vẽ thời gian.
3. Một CSV/API-compatible source trả thời điểm ISO 8601 như chuỗi cần đưa lên trục Time.
4. Một field chứa epoch timestamp đúng định nghĩa nhưng Grafana chưa nhận dạng là Time.
5. Cần áp các transformations numeric như **Sort by number, Add field from calculation, Reduce** sau khi parse.
6. Cần format ngày/giờ trong panel thay vì chỉ hiển thị chuỗi thời gian chưa parse.

### Không cần hoặc không nên khi

- Prometheus trả time series chuẩn với **Time + Number**; chuyển lại có thể dư thừa hoặc gây lỗi.
- `"00123"` là ID cần giữ leading zeros.
- `"500"` là mã trạng thái muốn dùng text mapping, không có yêu cầu phép toán.
- `"420 ms"` chưa được chuẩn hóa; chuyển thẳng có thể fail hoặc hiểu sai.
- Field là duration, không phải instant; không nên chuyển thành Time.
- Query lỗi/không trả field; Convert không tạo được dữ liệu nguồn bị thiếu.
- Sự cố thực sự do **Unit**, **timezone trình bày**, **query filter**, **field override** hoặc **thứ tự transformations**, chứ không phải field type.

### Quy tắc chọn lớp chịu trách nhiệm

| Bối cảnh | Ưu tiên |
| --- | --- |
| Nguồn SQL có thể `CAST`/`TRY_CAST` đúng, tái dùng nhiều dashboards | Chuẩn hóa tại query/view/schema |
| Loki cần tính metrics từ giá trị trong log | Dùng LogQL extraction/`unwrap` hoặc metrics pipeline phù hợp |
| Một plugin trả frame string nhưng panel cần numeric | Convert field type trong Grafana |
| Timestamp nguồn thiếu timezone | Sửa schema/producer hoặc query để bổ sung timezone rõ |
| Nhiều dashboards cần cùng contract | Chuẩn hóa upstream/recording view; tránh copy nhiều transformations |
| Cần chỉ đổi nhãn “503 → Server error” | Value mappings, không nhất thiết Convert |
| Chỉ muốn hiển thị 0.42 s thành 420 ms | Unit seconds hoặc phép đổi `×1000` đúng nơi, không chỉ Convert |

---

## 4. Cách sử dụng Convert field type trong giao diện

Giao diện Grafana có thể khác giữa các phiên bản, plugin và visualization; các bước dưới đây mô tả logic thao tác:

1. Mở dashboard và chọn **Edit panel** của panel có dữ liệu cần chuẩn hóa.
2. Chạy query và xem trước kết quả; nếu query rỗng, xử lý query trước.
3. Mở tab/khu vực **Transformations**.
4. Chọn **Add transformation** rồi tìm **Convert field type** (tên chính xác có thể thay đổi theo bản).
5. Trong cấu hình, chọn **Field** cần đổi kiểu.
6. Chọn **Destination type**: ví dụ String, Number/Numeric hoặc Time; một số phiên bản còn hỗ trợ Boolean/Enum.
7. Nếu đổi sang **Time** từ chuỗi có format không tự nhận diện, kiểm tra tùy chọn **Date format / Input format** khi UI cung cấp.
8. Quan sát preview ngay sau transformation. Xác định values được parse hay thành null/invalid.
9. Nếu có các transformations khác, kiểm tra **thứ tự**: Extract fields nên diễn ra trước Convert đối với dữ liệu nằm trong JSON string.
10. Kiểm tra visualization (Time series/Stat/Table/State timeline) và **Standard options Unit/Decimals/Display name**.
11. Mở **Inspect → Data**; nếu phiên bản có tùy chọn xem trước/sau transformations, đối chiếu cả hai.
12. Mở **Query inspector** hoặc **Explore** để xác nhận raw response từ data source vẫn nhất quán.
13. Lưu dashboard và thử lại với dữ liệu production/staging, null, giá trị không hợp lệ, time range khác.

### 4.1. Ba câu hỏi trước khi bấm Apply

- **Giá trị nguồn đang ở type gì?** Number, String, Time, Boolean?
- **Giá trị mới cần type gì?** Để làm toán, để dùng Time axis, hay để đặt nhãn?
- **Format có đủ rõ để chuyển không?** Ví dụ số có dấu phẩy, timestamp không có offset, ID có leading zeros?

Nếu không trả lời được, chưa nên chuyển hàng loạt.

### 4.2. Đừng bỏ qua preview

Sau khi đổi `duration_ms` thành Number:

- Tất cả rows có parse được không?
- Các giá trị `"0"` có thành số 0 thật không?
- `""`, `"-"`, `"N/A"` có bị xử lý thành 0, null, NaN hoặc lỗi?
- Numeric values có giữ dấu âm và thập phân không?
- Trường tiếp theo trong chain có thực sự đang sử dụng field numeric sau conversion?

Không suy ra hành vi parse từ vài ví dụ ngắn; **thử trên dữ liệu thực** của phiên bản được triển khai.

---

## 5. Chuyển String → Number

### 5.1. Trường hợp cơ bản

Nguồn trả:

```text
duration_ms
"420.5"
"73.2"
"815.0"
```

Sau khi chọn **Convert field type → Number/Numeric**, mong muốn:

```text
duration_ms
420.5
73.2
815.0
```

Bây giờ field có thể dùng cho:

- **Sort by** theo giá trị số.
- **Reduce** với Mean, Max, Min, Last...
- **Add field from calculation** nếu phép tính phù hợp.
- Time series, Bar chart, Stat, Table cell hiển thị số.
- Thresholds dựa trên giá trị numeric.

### 5.2. Sorting chuỗi khác sorting số

Giả sử dữ liệu:

| Raw text | Sắp xếp như chuỗi, tăng dần | Sắp xếp như số, tăng dần |
| --- | --- | --- |
| `"10"` | `"10"` đứng trước `"2"` | 10 đứng sau 2 |
| `"2"` | `"2"` có thể đứng sau `"10"` | 2 đứng trước 10 |
| `"100"` | `"100"` nằm gần `"10"` | 100 lớn nhất |

Nếu Table muốn Top N theo độ trễ, **sort khi field còn String có thể sai thứ tự**. Convert thành Number trước, rồi sort.

### 5.3. Chuỗi không chỉ có chữ số

| Giá trị String | Có thể chuyển trực tiếp thành Number? | Cách tiếp cận |
| --- | --- | --- |
| `"420.5"` | Thường có | Chuyển và xác minh preview |
| `" 420.5 "` | Tùy parser và whitespace | Trim/chuẩn hóa upstream nếu cần |
| `"-17.25"` | Thường có | Bảo toàn dấu âm |
| `"0"` | Thường có | Giữ là số 0, không phải missing |
| `""` | Không nên giả định | Xử lý empty thành null theo contract |
| `"N/A"` | Không phải số | Giữ metadata/error hoặc loại khỏi phép tính có chủ đích |
| `"420 ms"` | Không phải numeric text thuần | Tách số và đơn vị trước |
| `"1,234.56"` | Phụ thuộc parser/locale | Chuẩn hóa dấu nghìn và thập phân |
| `"1.234,56"` | Phụ thuộc locale | Chuẩn hóa theo contract, tránh parse đoán |
| `"NaN"` | Không phải số đo hợp lệ | Xử lý riêng; không biến thành 0 |
| `"00123"` | Có thể ra 123, mất leading zero | Giữ String nếu là ID |
| `"503"` | Có thể ra 503 | Chỉ đổi nếu cần numeric operations/mapping theo số |

Chỉ định **một format số đầu vào** có thể kiểm tra được. Việc Grafana có hỗ trợ trim hoặc parse hàng nghìn ở field Convert hay không cần thử theo phiên bản. Đừng dựa vào việc hai locale khác nhau dùng cùng dấu `,`/`.` với ý nghĩa khác nhau.

### 5.4. Phân biệt giá trị và đơn vị

Một log ghi:

```json
{"duration": "420.5ms"}
```

Muốn hiển thị milliseconds:

1. Tách số `420.5` khỏi suffix `ms` trong query/pipeline/Extract fields thích hợp.
2. Chuyển trường số thuần thành **Number**.
3. Đặt **Unit = milliseconds**.
4. Đặt Display name = `Request duration`.
5. Kiểm tra kết quả với các log có suffix khác, ví dụ `"0.5s"`.

**Nguy hiểm:** Nếu dữ liệu lẫn `"500ms"` và `"2s"`, chỉ xóa ký tự chữ rồi parse sẽ cho 500 và 2 — hai đơn vị khác nhau. Phải **chuẩn hóa về một đơn vị** (chẳng hạn tất cả thành milliseconds hoặc seconds) trước khi tính Mean/Max.

### 5.5. Boolean và enum không phải số đo liên tục

Với một field `state_code` trả String `"0"`, `"1"`, `"2"`:

- Có thể chuyển thành Number để dùng **Value mappings** 0/1/2 nếu hợp đồng dữ liệu yêu cầu.
- Không nên tính **Mean(state_code)** rồi gọi kết quả là trạng thái trung bình, vì 1.5 có thể là mã không hợp lệ.
- Có thể giữ String rồi dùng Value mapping theo giá trị chuỗi nếu phù hợp.
- Đối với True/False, một số phiên bản hỗ trợ chuyển sang Boolean riêng; không mặc định `"false"` tương đương số 0 trong mọi parser.

Nếu mục tiêu là **đếm số đối tượng theo trạng thái**, cần aggregation/grouping đúng định nghĩa; Convert không tự đếm.

### 5.6. Số lớn và giới hạn độ chính xác

Một số định danh như trace IDs, snowflake IDs hoặc account IDs có thể dài hơn vùng số nguyên mà JavaScript Number biểu diễn chính xác (thường dùng IEEE-754 double, giới hạn số nguyên an toàn là `2^53 - 1`). Khi convert một ID số rất dài thành Number, **các chữ số cuối có thể thay đổi**.

**Không chuyển trace ID hoặc ID nghiệp vụ dài thành Number** chỉ để sort hoặc rút gọn; giữ String. Điều này cũng đúng với các chuỗi chứa số 0 đầu tiên. Trong observability, trace ID dùng để định danh chính xác, mất một ký tự đã làm hỏng liên kết sang Tempo.

---

## 6. Chuyển Number → String

### 6.1. Khi nào có ích?

Chuyển Number sang String có thể hữu ích khi:

- Một field thực chất là **mã phân loại** cần hiển thị như text hoặc dùng trong một phép nối chuỗi được hỗ trợ.
- Một bảng muốn tránh các phép tổng hợp numeric trên một mã ID.
- Cần tạo một nhãn danh mục từ mã số có định nghĩa.
- Một plugin hoặc data link cần chuỗi văn bản cho một field có dữ liệu nhỏ và chuẩn.

Ví dụ `HTTP status code = 503` là numeric, có thể được trình bày bằng mapping thành `"5xx Server Error"` mà **không bắt buộc đổi field thành String**. Chỉ Convert nếu có lý do rõ.

### 6.2. Những gì có thể mất

Nếu đổi `duration_ms=420.5` thành String:

- Sort có thể thành thứ tự từ điển thay vì numeric.
- Reduce Mean/Max hoặc calculation có thể không áp dụng.
- Một Time series có thể không vẽ field dưới dạng trục số.
- Thresholds numeric không còn chắc hoạt động như kỳ vọng.
- Chuỗi định dạng `"420.5"` không có metadata đơn vị.
- Khi Number đã bị làm tròn trước Convert, đổi sang String không thể lấy lại độ chính xác.

Nếu mục tiêu chỉ là hiển thị `420.5 ms`, hãy **giữ Number và đặt Unit milliseconds**.

### 6.3. ID không nên chuyển Number trước rồi mới String

Ví dụ `"0000000123"` là định danh:

```text
String "0000000123"
       ↓ Convert Number
Number 123
       ↓ Convert String
String "123"
```

Số 0 đầu đã mất và không thể khôi phục từ `123` nếu không có schema về độ rộng ID.

Một trace ID dài dạng hex, ví dụ `4bf92f3577b34da6a3ce929d0e0e4736`, không phải numeric decimal, **phải giữ String**.

---

## 7. Chuyển String → Time

### 7.1. Ưu tiên timestamp có timezone rõ

Dữ liệu đầu vào dễ kiểm tra nhất là ISO 8601/RFC 3339 có offset:

```text
2026-12-08T03:10:05Z
2026-12-08T10:10:05+07:00
2026-12-08T04:10:05+01:00
```

Cả ba ví dụ trên có thể biểu diễn **cùng thời điểm**, nếu offset chính xác: 03:10:05Z.

Khi Convert field type → **Time**:

1. Chọn field chứa timestamp string.
2. Chọn destination **Time**.
3. Nếu UI yêu cầu/cho phép định dạng chuỗi, khai báo đúng format.
4. Kiểm tra preview có parse được cả giờ/phút/giây/timezone.
5. Xác nhận dashboard time range bao phủ instant sau parse.
6. Xem timestamp trong Inspect/Explore và so với event time gốc.

### 7.2. Chuỗi không có timezone là nguy cơ nghiêm trọng

Ví dụ:

```text
2026-12-08 10:10:05
```

Chuỗi này **không nói rõ múi giờ**. Nó có thể nghĩa là UTC, Asia/Ho_Chi_Minh, timezone của database server hoặc timezone của người xuất log.

Nếu parse theo UTC trong khi producer tạo theo UTC+07, sự kiện có thể lệch **bảy giờ**, khiến đồ thị không trùng logs/traces và người trực ca nghĩ rằng một deployment xảy ra trước hoặc sau sự cố.

Giải pháp tốt nhất là **producer hoặc query trả thời điểm có timezone xác định**, ví dụ `2026-12-08T03:10:05Z` hoặc `2026-12-08T10:10:05+07:00`. Không dùng Display name/Unit để sửa một timestamp đã mất ý nghĩa timezone.

### 7.3. Định dạng ngày tháng tùy biến

Một số nguồn trả:

```text
08/12/2026 10:10:05
2026/12/08 10:10:05
2026-12-08 10:10:05.123
```

Một số phiên bản Grafana hỗ trợ chỉ định **Date format/Input format** khi chuyển sang Time. Cú pháp tokens phải khớp **chính xác phiên bản và UI hiện có**, không suy đoán rằng một format từ Java/Python/Go sẽ được chấp nhận giống hệt.

Cách an toàn:

- Kiểm tra ngày/tháng bằng một giá trị **không nhập nhằng**, ví dụ `13/12/2026` khác hẳn `12/13/2026`.
- Kiểm tra giây lẻ, milliseconds và timezone offset.
- Dùng preview hoặc Inspect Data để xem kết quả sau conversion.
- Nếu format lẫn nhiều kiểu, **chuẩn hóa upstream** thay vì ép một parser cho tất cả.

### 7.4. Sorting theo String có thể sai thời điểm

Một chuỗi ngày dạng `DD/MM/YYYY` không nhất thiết sort theo thứ tự thời gian:

```text
"02/01/2026"
"15/12/2025"
"24/06/2026"
```

Sort theo chuỗi bắt đầu bằng ngày sẽ nhóm theo `02`, `15`, `24`, không theo năm/tháng. Hãy Convert thành Time hợp lệ trước khi sort theo thời gian.

Với ISO 8601 có cùng timezone và định dạng chuẩn, text sorting *đôi khi* trùng thứ tự thời gian, nhưng vẫn không nên coi đó là lý do bỏ conversion nếu visualization cần Time field.

---

## 8. Epoch timestamp: giây hay mili giây?

### 8.1. Hai đơn vị phổ biến

Một số nguyên có thể biểu diễn thời gian Unix tính từ 1970-01-01T00:00:00Z.

- **Epoch seconds:** số giây kể từ mốc.
- **Epoch milliseconds:** số mili giây kể từ mốc.

Quan hệ:

```text
epoch_milliseconds = epoch_seconds × 1000
epoch_seconds = epoch_milliseconds ÷ 1000
```

Ví dụ minh họa:

| Raw | Nguồn tuyên bố đơn vị | Cần làm trước khi đọc là Time |
| --- | --- | --- |
| `1700000000` | Epoch **seconds** | Bảo đảm parser nhận seconds, hoặc đổi sang ms |
| `1700000000000` | Epoch **milliseconds** | Bảo đảm parser nhận milliseconds |
| `1700000000000000` | Epoch **microseconds** | Chia 1000 để thành milliseconds nếu pipeline yêu cầu |
| `1700000000000000000` | Epoch **nanoseconds** | Chia 1.000.000, thận trọng overflow/precision |

Các số ở bảng chỉ dùng để minh họa **scale**, không phải timestamp của sự cố trong bài. Không đoán đơn vị chỉ vì số có 10 hay 13 chữ số; cần đọc schema nguồn.

### 8.2. Lỗi seconds-vs-milliseconds

Giả sử query trả `timestamp_s = 1700000000` nhưng Convert sang Time hiểu như milliseconds. Thời điểm kết quả có thể bị đặt rất gần đầu kỷ nguyên Unix thay vì năm 2023. Dashboard time range hiện tại sẽ không thấy điểm, dẫn đến **No data trên biểu đồ dù nguồn có hàng**.

Ngược lại, dùng milliseconds như seconds có thể dẫn tới thời điểm quá xa tương lai hoặc giá trị ngoài miền hợp lệ.

**Quy trình xác minh:**

1. Đọc schema field: `created_at_s`, `created_at_ms`, `event_time_unix_nano`?
2. Xác nhận giá trị mẫu từ nguồn và thời điểm thật của event.
3. Dùng phép nhân/chia đúng ở query/transformations khi cần.
4. Convert sang Time.
5. So timestamp kết quả với ISO 8601 được kỳ vọng.
6. Mở dashboard bằng **absolute time range** bao phủ thời điểm đó.

### 8.3. Chuyển epoch bằng SQL khi có thể

Với PostgreSQL:

```sql
SELECT
  event_id,
  to_timestamp(event_epoch_seconds) AS event_time,
  duration_ms
FROM request_events
WHERE event_epoch_seconds IS NOT NULL;
```

`to_timestamp(double precision)` nhận epoch **seconds** trong ngữ cảnh PostgreSQL tương ứng và trả timestamp có timezone. Nếu dữ liệu là **milliseconds**, cần chia đúng:

```sql
SELECT
  event_id,
  to_timestamp(event_epoch_ms / 1000.0) AS event_time,
  duration_ms
FROM request_events
WHERE event_epoch_ms IS NOT NULL;
```

Khi database đã trả field Time đúng thông qua datasource plugin, Grafana có thể không cần Convert thêm.

### 8.4. Giá trị nano và độ chính xác

Với Unix nanoseconds, số nguyên có thể lớn hơn giới hạn chính xác của IEEE-754 Number. Nếu chuyển toàn bộ chuỗi nanoseconds thành Number trước khi chia, **có nguy cơ mất chữ số cuối**. Nên chuẩn hóa epoch precision ở **backend/SQL hoặc pipeline có kiểu integer chính xác hơn** rồi trả milliseconds/ISO timestamp phù hợp, thay vì lấy một ID thời gian 19 chữ số qua nhiều bước Number mà không kiểm chứng.

---

## 9. Time → String và Time → Number: khi nào cẩn thận?

### 9.1. Time → String

Có trường hợp một bảng cần nhãn giờ dạng văn bản, ví dụ hiển thị `2026-12-08 10:10:05`. Nhưng nếu Convert field `Time` thành String trước khi đưa vào Time series, biểu đồ có thể **mất trường thời gian hợp lệ**.

Thay vì chuyển Time thành String:

- Giữ field Time để visualization xử lý thời gian.
- Dùng **timezone và date/time display options** của dashboard/panel phù hợp.
- Nếu cần thêm cột text riêng, tạo cột biểu diễn hoặc format từ query/transform được hỗ trợ, **không phá field Time gốc**.

### 9.2. Time → Number

Đôi khi cần epoch milliseconds để làm phép tính về tuổi mẫu. Tuy nhiên, không phải mọi plugin/Grafana version đều cho Convert Time → Number với ngữ nghĩa epoch đúng như mong đợi.

Cách đáng tin cậy hơn trong Prometheus thường là tính freshness bằng PromQL:

```promql
time() - timestamp(up{job="checkout-api"})
```

Đầu ra là **seconds kể từ timestamp của mẫu đang được truy vấn** (với các series còn tồn tại tại thời điểm đánh giá). Nó không đo độ trễ ingestion của mọi backend và không tự đại diện cho targets đã mất khỏi lookback.

Trong SQL có thể tính epoch/age bằng hàm database với timezone chính xác. Không dùng String formatting của timestamp để tính hiệu số thời gian.

### 9.3. Duration không phải Time

Một cột `duration_ms = 420.5` là **Number đo khoảng thời gian**. Chọn Unit milliseconds; không chuyển sang Time và kỳ vọng giá trị trông giống 00:00:00.420.

Nếu muốn hiển thị duration dưới dạng `00:00:00.420`, dùng formatter phù hợp cho **duration** hoặc tính toán rõ. Một timestamp tuyệt đối và một duration là hai loại đại lượng khác nhau ngay cả khi cả hai liên quan đến đơn vị giây.

---

## 10. Thứ tự transformations quyết định kết quả

Với logs JSON dạng chuỗi, một pipeline hợp lý thường là:

```mermaid
flowchart LR
  A["Raw log JSON String"] --> B["Extract fields<br/>time, service, duration_ms, status"]
  B --> C["Convert field type<br/>time → Time<br/>duration_ms → Number"]
  C --> D["Filter / Join / Calculate<br/>theo mục tiêu"]
  D --> E["Organize / Rename fields"]
  E --> F["Visualization + Standard options"]
```

Đây là **một quy trình khái niệm**: tên cụ thể của các transformations và khả năng áp dụng thay đổi theo phiên bản.

### 10.1. Extract trước, Convert sau

Log:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "duration_ms": "420.5",
  "status": "503"
}
```

Nếu data source chỉ trả một field `Line` chứa toàn bộ JSON string, trước tiên cần parse/extract để tạo fields `timestamp`, `duration_ms`, `service`, `status`. Convert field type không thể nhắm vào field `duration_ms` chưa tồn tại.

### 10.2. Convert trước, Calculate/Sort sau

Giả sử cần tính `slow_request = duration_ms > 500` hoặc trung bình duration:

- Nếu `duration_ms` vẫn là String, các phép so sánh/tính toán có thể sai hoặc không chạy.
- Sau Convert Number, phép toán có ngữ nghĩa số.
- Nếu có các chuỗi `"N/A"`, phải xác định cách xử lý null/invalid trước aggregation.

**Đừng tự lấy Mean trên các dòng đã parse lỗi và gọi là latency trung bình đầy đủ.** Nếu những dòng chậm bị ghi `"timeout"` thay vì một số, việc bỏ chúng có thể gây **selection bias**, làm Mean thấp giả.

### 10.3. Join cần khóa đúng kiểu

Giả sử Query A từ SQL trả `event_id` là String `"00123"`; Query B từ một nguồn khác trả `event_id` là Number `123`. Join by field có thể không ghép được hoặc ghép sai ý nghĩa nếu hai bên khác kiểu/identity.

Để join:

1. Xác nhận key có cùng **kiểu và định nghĩa**.
2. Nếu là ID, ưu tiên giữ String thống nhất, không bỏ leading zeros.
3. Xem uniqueness và cardinality; nhiều dòng cùng key có thể gây nhân bản rows.
4. Kiểm tra timestamps có cùng timezone và độ phân giải khi join theo time.
5. Kiểm tra null keys.
6. So số rows trước/sau Join, không chỉ nhìn kết quả cuối.

### 10.4. Rename có thể làm Convert chọn nhầm field

Nếu `Organize fields` hoặc `Rename by regex` đổi `duration_ms` thành `Duration` trước Convert, matcher cấu hình theo tên cũ có thể không còn hoạt động. Cần:

- Xác định tên field tại **thời điểm transformation được áp**.
- Giữ alias kỹ thuật ổn định tới khi convert xong.
- Đặt **Display name** thân thiện ở bước cuối nếu chỉ muốn đổi chữ.
- Kiểm tra khi query/data source thay schema.

### 10.5. Filter nên diễn ra ở đâu?

Nếu cần chỉ xem production, ưu tiên lọc **ngay trong PromQL/LogQL/SQL** để giảm số series/rows truyền về, thay vì query tất cả và Filter data by values ở Grafana.

Transformation phù hợp với xử lý presentation hoặc khi lượng dữ liệu đã nhỏ. **Không dùng filter ở client như biện pháp phân quyền hoặc bảo mật**; backend phải thực thi quyền truy cập.

---

## 11. Ví dụ 1 — Loki: duration từ JSON log thành Number

### 11.1. Log đầu vào

Giả sử ứng dụng ghi JSON logs như sau:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "route": "/checkout",
  "duration_ms": "420.5",
  "http_status": "503",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Ở đây `duration_ms` và `http_status` là **String** vì được đặt trong dấu nháy trong JSON. `timestamp` cũng là String. `trace_id` phải giữ String.

### 11.2. Xem raw log trong Explore

Một LogQL selector:

```logql
{service="checkout-api"} | json
```

`| json` có thể parse nội dung log và tạo extracted fields/labels tùy chế độ query; việc Table nhận được fields riêng còn phụ thuộc datasource plugin, query format và transformations. **Không giả định cứ dùng `| json` thì mọi JSON key tự động xuất hiện thành cột Number/Time**.

### 11.3. Chuẩn bị Table

Trong Grafana:

1. Mở Explore, xác nhận log có `timestamp`, `duration_ms` và `trace_id`.
2. Tạo panel Table với dữ liệu/log fields phù hợp.
3. Nếu field `Line` còn là JSON String, dùng **Extract fields** hoặc chế độ query trả structured fields.
4. Convert `duration_ms` từ String thành **Number**.
5. Convert `timestamp` thành **Time** nếu visualization cần thời điểm từ trường này và parser có timezone đúng.
6. Giữ `service`, `route`, `trace_id` là String.
7. Giữ `http_status` là String nếu chỉ cần mã; hoặc chuyển Number nếu downstream thực sự cần numeric range mapping.
8. Đặt Unit `milliseconds` và Display name `Request duration`.
9. Mở Inspect Data xác minh `420.5` vẫn có số lẻ sau Convert.

### 11.4. Tính trung bình từ logs bằng LogQL khi phù hợp

Nếu muốn metric query về trung bình duration trong cửa sổ 5 phút và `duration_ms` có numeric text hợp lệ:

```logql
avg_over_time(
  {service="checkout-api"}
  | json
  | unwrap duration_ms
  | __error__="" [5m]
)
```

Biểu thức là ví dụ minh họa trên Loki với LogQL metric query. `unwrap` chuyển một field/label có giá trị số thành samples cho phép tổng hợp. Filter `__error__=""` giúp loại các log lines bị lỗi parser/unwrap trong cách viết được hỗ trợ.

**Cảnh báo:**

- Output vẫn đo bằng **milliseconds** nếu giá trị nguồn là milliseconds.
- Logs không nhất thiết đại diện cho mọi requests nếu logging bị sampling, rate-limit, drop hoặc chỉ ghi lỗi.
- Loại các dòng không parse được có thể làm lệch thống kê; cần theo dõi số lượng parse errors.
- `avg_over_time` không tự tương đương p95 latency từ Prometheus histogram.
- Nếu ứng dụng ghi `duration_ms` lẫn `"420ms"` và `"0.5s"`, phải chuẩn hóa đơn vị ở pipeline trước.

### 11.5. Liên kết sang Tempo

Field `trace_id` giữ String; khi click một row có error, data link đến Tempo cần lấy đúng trace ID trong row, ví dụ qua biến ngữ cảnh do Grafana cung cấp nếu visualization hỗ trợ. Convert trace ID thành Number sẽ phá identity và không giúp tìm trace.

---

## 12. Ví dụ 2 — SQL: để database trả đúng type khi có thể

### 12.1. Bảng nhập dữ liệu ban đầu

Giả sử PostgreSQL có bảng `request_events_raw`:

| Cột | Type ở database | Giá trị mẫu |
| --- | --- | --- |
| `event_time_text` | text | `2026-12-08T03:10:05Z` |
| `service` | text | `checkout-api` |
| `duration_ms_text` | text | `420.5` |
| `status_text` | text | `503` |
| `trace_id` | text | Chuỗi hex dài |

Trong dashboard Table, có thể dùng Convert field type cho các trường text. Nhưng nếu dữ liệu được dùng bởi nhiều dashboards và cần lọc/sort hiệu quả, **đưa type đúng vào query/view** thường dễ bảo trì hơn.

### 12.2. Query cast khi đầu vào sạch

```sql
SELECT
  event_time_text::timestamptz AS "time",
  service,
  duration_ms_text::double precision AS duration_ms,
  status_text::integer AS status_code,
  trace_id
FROM request_events_raw
WHERE event_time_text IS NOT NULL
  AND duration_ms_text IS NOT NULL
ORDER BY "time";
```

Ở đây:

- `::timestamptz` parse timestamp có timezone theo PostgreSQL.
- `::double precision` parse numeric text.
- `::integer` parse status code.
- `trace_id` giữ dạng text.

**Chỉ dùng query này khi dữ liệu đầu vào hợp lệ.** Một dòng `duration_ms_text='timeout'` có thể làm PostgreSQL báo lỗi cast, không phải tự biến thành null.

### 12.3. Dữ liệu bẩn cần validation rõ

Giả sử có:

```text
duration_ms_text:
"420.5"
"73.2"
"N/A"
"timeout"
""
```

Không nên chỉ đổi `N/A` thành số 0 vì như vậy kéo thấp Mean. Các hướng:

1. **Chuẩn hóa trong ingestion/ETL**: tốt nhất nếu đây là dữ liệu dùng rộng.
2. SQL/view có logic **kiểm tra định dạng trước cast** và lưu trạng thái parse error.
3. Ở Grafana, Convert field type và xem values nào thành null/invalid; xử lý riêng trong calculations.
4. Tạo panel/metric về **tỷ lệ parse errors** nếu ảnh hưởng chất lượng quan sát.

Với PostgreSQL, một cách kiểm tra numeric đơn giản cho dữ liệu chỉ có dấu chấm thập phân và dấu âm:

```sql
SELECT
  service,
  CASE
    WHEN btrim(duration_ms_text) ~ '^-?[0-9]+([.][0-9]+)?$'
    THEN btrim(duration_ms_text)::double precision
    ELSE NULL
  END AS duration_ms
FROM request_events_raw;
```

Pattern trên là **một tập con đơn giản**, không hỗ trợ ký pháp mũ như `1e3`, tiền tố dấu cộng, locale comma hoặc mọi numeric format PostgreSQL chấp nhận. Nó chỉ minh họa nguyên tắc **validate → cast**. Ở hệ thống thật, ghi rõ schema và theo dõi dữ liệu lỗi, không chỉ bỏ qua rows bị parse fail.

### 12.4. Query theo dashboard time range

Nếu có cột gốc `occurred_at` đã là `timestamptz`, có thể dùng:

```sql
SELECT
  $__time(occurred_at),
  service,
  duration_ms,
  status_code
FROM request_events
WHERE $__timeFilter(occurred_at)
ORDER BY occurred_at;
```

Tùy plugin/dialect, macro tạo field thời gian mà Grafana nhận trực tiếp. Khi datasource đã trả Time và Number đúng, thêm Convert trong panel không nhất thiết có giá trị.

### 12.5. SQL string vs data-link text

Với một cột `status_code` có giá trị `503`, query SQL có thể trả Number, panel dùng **Value mappings** để hiển thị “Server error”. Không cần CAST status thành text chỉ để đổi chữ. Nếu nhiều dashboard cần nhóm 2xx/4xx/5xx trong query, nên tạo cột `status_class` bằng logic SQL hoặc metric labels đúng nghĩa.

---

## 13. Ví dụ 3 — Prometheus đã trả Time + Number: đừng chuyển nhầm labels

### 13.1. Time series metrics thông thường

Query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"checkout-api|payment-api"
  }[5m])
)
```

Prometheus query range trả dữ liệu gồm **timestamps** và **numeric samples**; Grafana datasource thông thường đã biểu diễn thành các fields phù hợp cho Time series. Không cần Convert String → Number chỉ vì PromQL expression có labels dạng chữ.

### 13.2. Status code trong label khác numeric sample

Giả sử series:

```text
http_requests_total{service="checkout-api",status="503"} 8200
```

- `status="503"` là **label String**.
- `8200` là **counter Number**.
- Timestamp sample được datasource chuyển thành field Time khi thích hợp.

Đừng dùng Convert field type trên numeric sample `8200` và nghĩ mình đang chuyển HTTP status code thành Number. Muốn group theo status, cần query/transform labels tương ứng.

### 13.3. Rate và increase khác đơn vị, không khác type

```promql
sum(rate(http_requests_total{service="checkout-api"}[5m]))
```

Đơn vị **requests/second**.

```promql
sum(increase(http_requests_total{service="checkout-api"}[5m]))
```

Đơn vị **requests tăng trong 5 phút** (có thể là ước lượng không nguyên do extrapolation). Cả hai là **Number**, nhưng **khác nghĩa**.

Convert Number → Number không đổi `requests/s` thành `requests`; cần dùng đúng hàm/biểu thức.

### 13.4. Cảnh báo về thiếu samples

Một query selector rỗng có thể trả **không có series**, khác với series hiện diện và value `0`. Convert không tự tạo series cho metric chưa từng được export.

Nếu Grafana Stat dùng Last (not null) trên dữ liệu cũ, Convert cũng không tạo freshness. Cần kiểm tra timestamp và scrape/ingestion health.

---

## 14. Ví dụ 4 — Tempo: thời điểm span, duration và trace ID

Trong tracing có ít nhất ba nhóm dữ liệu:

| Thành phần | Kiểu thích hợp | Ví dụ |
| --- | --- | --- |
| **Span start/end time** | Time hoặc timestamp định nghĩa chính xác | ISO 8601, epoch nanos |
| **Span duration** | Number + duration unit | 0.42 seconds / 420 ms |
| **Trace/span ID** | String identifier | Hex ID dài |

Một trace được hiển thị qua Tempo/Explore không tự tạo ra một Time series số cho mọi spans. Nếu chuyển dữ liệu tracing thành bảng hoặc metric (span metrics/metrics-generator/OTel pipeline), cần xác nhận type và unit của fields **sau khi qua datasource**.

### Các lỗi dễ gặp

1. **Chuyển duration thành Time:** `420 ms` bị hiểu là epoch.
2. **Chuyển trace ID thành Number:** mất chính xác hoặc parse error.
3. **Nhầm epoch nanoseconds với milliseconds:** timestamp sai hàng triệu lần.
4. **Đổi Unit seconds thành milliseconds khi raw vẫn seconds:** số hiển thị sai 1.000 lần.
5. **Lấy một span duration làm p95 toàn dịch vụ:** sai định nghĩa thống kê.
6. **Bỏ time zone khi export:** logs và traces dường như lệch nhau.

Để điều tra, giữ trace ID dạng String và dùng links có ngữ cảnh time range/tenant/permission đúng. Nếu Tempo search không tìm được trace, cần kiểm tra sampling, ingestion, retention và quyền; **không được kết luận request không tồn tại** chỉ vì một phép convert/biểu đồ trống.

---

## 15. Time series, Stat, Table, State timeline: kiểu dữ liệu cần khác nhau

### 15.1. Time series

Một Time series panel thường cần:

- Field Time hợp lệ.
- Numeric field(s) để vẽ Y.
- Series identity (labels/field names) nếu nhiều đường.
- Điểm thời gian sắp có trật tự.
- Unit đúng cho số liệu.

Chuyển timestamp từ String sang Time và duration từ String sang Number là tiền đề quan trọng, nhưng **không tự nhóm các rows thành series theo service**. Nếu dữ liệu đang dạng “Time, service, duration” (long), có thể phải dùng query pivot/grouping hoặc transformations phù hợp để có data frame đúng mà Grafana Time series mong muốn.

### 15.2. Stat

Stat có thể lấy một phép rút gọn trên numeric series: Last, Mean, Max... Nếu field `duration_ms` là String, phép tính numeric có thể không hợp lệ. Convert thành Number trước.

Nhưng `Last (not null)` có thể lấy mẫu cũ. Cần kiểm tra freshness, không chỉ kiểu field.

### 15.3. Table

Table có thể hiển thị cả String, Number và Time. Không phải cứ một cột “nhìn như số” là cần convert:

- Nếu muốn **sort/tính toán** numeric, nên convert.
- Nếu là **mã định danh**, giữ String.
- Nếu là **trường status** dùng Value mappings, chọn type nhất quán với mapping.
- Nếu là timestamp cần sort theo thời gian, dùng Time thật.

### 15.4. State timeline / Status history

Các visualization này có thể biểu diễn trạng thái theo thời gian từ series/frame phù hợp. Một field trạng thái là String enum như `RUNNING`/`FAILED` có thể có nghĩa hơn numeric code; field Time vẫn cần parse đúng.

**Không ép trạng thái enum thành Number rồi tính Mean**, và không tự kéo dài trạng thái qua khoảng thiếu telemetry chỉ vì timeline có màu liên tục.

### 15.5. Bar chart

Dữ liệu “route | error_count” cần:

- Route = String category.
- Error count = Number.
- Unit count/requests phù hợp.

Nếu `error_count` còn là String, sort theo giá trị có thể trở thành từ điển, dẫn đến ranking sai.

---

## 16. Timezone, dashboard time range và sự kiện lệch giờ

### 16.1. Timestamp là instant, cách hiển thị là timezone

Giả sử log chứa:

```text
2026-12-08T03:10:05Z
```

Khi dashboard timezone là `Asia/Ho_Chi_Minh` (UTC+07), thời điểm đó có thể được hiển thị thành:

```text
2026-12-08 10:10:05 +07:00
```

Nếu đổi dashboard timezone sang UTC, cùng một instant hiển thị thành 03:10:05. **Không phải hai event khác nhau.**

Chỉ thay **display timezone** khi nguồn đã parse thành Time đúng. Nếu nguồn ghi giờ địa phương nhưng không kèm offset, phải giải quyết dữ liệu đầu vào; đổi timezone hiển thị có thể che lỗi thay vì sửa.

### 16.2. Sai timezone có thể làm panel “No data” giả

Nếu String `"2026-12-08 10:10:05"` thực tế là UTC+07 nhưng được parse thành UTC, sample bị đặt **bảy giờ muộn hơn**. Một dashboard đặt absolute range 10:00–10:30 theo giờ Việt Nam có thể không bao gồm sample được parse sai.

Checklist:

1. Timestamp gốc có `Z` hoặc `±HH:MM` không?
2. Producer quy định timezone nào?
3. Data source/SQL driver parse thành kiểu gì?
4. Dashboard timezone đang đặt gì?
5. Sau Convert, timestamp trong Inspect Data là instant nào?
6. Time picker có bao phủ instant đó không?
7. Khi so Prometheus với Loki/Tempo, event times có cùng basis không?

### 16.3. Sai epoch có thể tạo khoảng thời gian vô nghĩa

Một field epoch seconds bị hiểu thành milliseconds có thể đưa các điểm về năm 1970. Người xem mở “Last 30 minutes” sẽ không thấy dữ liệu, rồi nghĩ source không có events.

Dấu hiệu nhận diện:

- Time axis chứa năm bất thường.
- Query inspector vẫn trả rows.
- Inspect Data cho timestamps rất cũ hoặc rất xa tương lai.
- Số epoch có độ lớn khác kỳ vọng.

Sửa **đơn vị/parse logic của epoch**, không mở rộng time picker tới năm 1970 để “nhìn cho được dữ liệu”.

---

## 17. Giá trị lỗi: null, empty, NaN, Inf và dữ liệu cũ

### 17.1. Một bảng thử parse có chủ đích

| Raw | Ý nghĩa cần phân biệt | Điều nên làm |
| --- | --- | --- |
| `"0"` | String có nội dung số 0 | Parse thành Number 0 khi đây là số đo |
| `0` | Number 0 | Giữ; không gọi missing |
| `""` | Chuỗi rỗng | Xử lý theo contract; thường không phải 0 |
| `null` | Thiếu giá trị | Giữ missing nếu không có quy tắc điền hợp lệ |
| `"N/A"` | Không áp dụng/không đo được | Tách khỏi dữ liệu numeric hoặc gắn trạng thái |
| `"timeout"` | Một sự kiện lỗi, không phải duration | Không biến thành 0 ms |
| `"NaN"` | Giá trị không hợp lệ | Xử lý riêng, không coi là average hợp lệ |
| `"Infinity"` | Ngoài miền số hữu hạn thông thường | Điều tra phép chia/đại lượng |
| `"420ms"` | Chuỗi chứa unit | Parse và chuẩn hóa unit trước |
| `"420.5"` | Numeric text hợp lệ theo format | Convert và kiểm chứng |

### 17.2. Convert không phải bộ xác nhận chất lượng dữ liệu

Chỉ vì phần lớn rows parse thành Number không có nghĩa mọi rows đã hợp lệ. Một tập log có 1.000 dòng, 50 dòng `duration_ms="timeout"`:

- Nếu bỏ 50 rows, average có thể thấp giả.
- Nếu thay bằng 0, average còn thấp hơn.
- Nếu thay bằng một giá trị lớn tùy ý, average có thể cao giả.

Cần giữ thông tin về **số dòng parse lỗi** hoặc một field status riêng, nhất là khi dùng kết quả để điều tra SLO.

### 17.3. Missing row khác null field

Nếu query không trả một row nào, Convert không có row để xử lý. Nếu row tồn tại với `duration_ms=null`, có đối tượng/thời điểm nhưng thiếu field value.

**Không tự sinh 0 cho missing rows** khi chưa có danh sách inventory hoặc chính sách dữ liệu rõ ràng. Một dashboard hiển thị 0 lỗi do thiếu telemetry có thể nguy hiểm hơn hiển thị No data.

### 17.4. Số được parse đúng nhưng đã lỗi thời

Stat có thể dùng Last (not null) và hiển thị giá trị cũ. Convert field type không giải quyết freshness. Nếu cần, kiểm tra timestamp cuối và đặt panel phụ/alert cho ingestion/scrape health.

---

## 18. Chuyển đổi kiểu và những phép toán tiếp theo

### 18.1. Tính rate không giống chuyển Number

Một counter `requests_total` đã là Number, nhưng muốn requests/second phải dùng `rate` trong Prometheus hoặc phép tính có ý nghĩa theo thời gian. Convert field type không tự tạo rate.

### 18.2. Tính percent không giống gắn Unit percent

Giả sử `errors=38` và `requests=1000`:

```text
error_ratio = 38 / 1000 = 0.038
error_percent = error_ratio × 100 = 3.8
```

Nếu query trả 0.038, dùng Unit Percent (0.0–1.0). Nếu query trả 3.8, dùng Percent (0–100). Cả hai đều là Number, **không cần Convert giữa chúng**; cần đúng phép tính và đúng Unit.

### 18.3. Tính p95 không giống Convert duration

Sau khi Convert `duration_ms` thành Number, bạn có một tập độ trễ đo được. Việc lấy **Mean** không thành p95; muốn p95 phải có cách tính quantile phù hợp với dữ liệu/cửa sổ. Nếu logs bị sampling, p95 từ logs có thể không đại diện cho toàn bộ request population.

### 18.4. Transformations chạy ở panel khác query backend

Các transformations trong Grafana thường xử lý **kết quả đã được data source trả**, không thay đổi dữ liệu gốc trong Prometheus, Loki hoặc SQL. Nếu cần lọc một triệu rows tại source để giảm tải, Convert ở panel không thay thế được query tối ưu.

Với dashboard có nhiều users/refresh intervals, những transformations nặng trên dữ liệu lớn có thể ảnh hưởng hiệu năng. Khi dữ liệu có schema ổn định, ưu tiên chuẩn hóa type trong ingestion, view SQL hoặc query phù hợp.

---

## 19. Quy trình thực hành: từ log JSON đến biểu đồ độ trễ

### Bối cảnh

Đội on-call thấy HTTP 5xx tăng ở `checkout-api`. Loki logs có các trường dạng chuỗi:

```json
{
  "timestamp": "2026-12-08T03:10:05Z",
  "service": "checkout-api",
  "route": "/checkout",
  "duration_ms": "420.5",
  "status": "503",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Mục tiêu:

- Dựng Time series của duration theo thời gian.
- Hiển thị Table chứa timestamp, route, status, duration và trace ID.
- Từ một request thất bại, drill-down sang Tempo nếu trace có tồn tại.
- Phân biệt lỗi do field type với lỗi thiếu logs/traces.

### Bước 1 — Xác minh data source và raw log

1. Mở **Explore → Loki** với đúng datasource/tenant.
2. Chọn absolute time range bao phủ `2026-12-08T03:10:05Z` theo timezone dashboard.
3. Truy vấn service và filter phù hợp.
4. Xác nhận dòng JSON thật sự có `duration_ms` và `timestamp`.
5. Xem `duration_ms` là JSON String hay Number.
6. Ghi lại mẫu `0`, số thập phân, một dòng lỗi/thiếu trường nếu có.

### Bước 2 — Tạo Table và trích fields

1. Tạo panel Table.
2. Cấu hình query/Extract fields để có fields riêng.
3. Kiểm tra tên/kiểu `timestamp`, `duration_ms`, `service`, `route`, `status`, `trace_id`.
4. Nếu `duration_ms` đang String, Convert sang Number.
5. Nếu `timestamp` đang String, Convert sang Time với timezone rõ.
6. Không chuyển `trace_id` sang Number.
7. Đặt Display name và Unit riêng theo field bằng Standard options/Field overrides.

### Bước 3 — Kiểm tra số liệu trong Table

Mẫu kỳ vọng:

| Time | Service | Duration | HTTP status | Trace ID |
| --- | --- | ---: | --- | --- |
| 2026-12-08 03:10:05 UTC | checkout-api | 420.5 ms | 503 | Chuỗi hex |
| 2026-12-08 03:10:06 UTC | checkout-api | 73.2 ms | 200 | Chuỗi hex nếu có |

Thử sort theo Duration giảm dần: `420.5` phải lớn hơn `73.2`. Nếu sort ra `"73.2"` trước `"420.5"` khi giảm dần theo kiểu từ điển, cần kiểm tra field còn String hay không.

### Bước 4 — Tạo Time series

1. Giữ Time field và numeric Duration field.
2. Nếu dữ liệu long format có `service`/`route`, chuẩn hóa series shape phù hợp với visualization.
3. Không vẽ `status` hoặc `trace_id` như một numeric time series chỉ vì chúng chứa ký tự số.
4. Chọn Unit milliseconds.
5. Đặt một panel khác cho HTTP 5xx ratio từ Prometheus nếu muốn định lượng lỗi, tránh coi log duration là thay thế SLI.
6. Kiểm tra ngưỡng theo **milliseconds**: ví dụ 500 ms → raw threshold 500 nếu field giữ ms.

### Bước 5 — Tạo data link sang Tempo

1. Giữ `trace_id` là String nguyên vẹn.
2. Dùng Data link của Table lấy trace ID từ **hàng được click** nếu visualization hỗ trợ.
3. Truyền đúng tenant/time range khi cần.
4. Nếu không tìm thấy trace, kiểm tra sampling, ingestion, retention và quyền; không đổi trace ID thành Number để “sửa link”.

### Bước 6 — Xử lý một dòng không parse được

Thêm log:

```json
{
  "timestamp": "2026-12-08T03:10:07Z",
  "service": "checkout-api",
  "duration_ms": "timeout",
  "status": "504"
}
```

Điều cần làm:

- Kiểm tra Convert Number xử lý `"timeout"` ra sao trong phiên bản đang dùng.
- Không tự sửa thành 0 ms.
- Ghi nhận dòng timeout ở **nhánh phân tích lỗi** hoặc trường status riêng.
- Nếu dùng average duration chỉ trên các dòng parse được, ghi rõ điều kiện và tác động tới representativeness.

### Bước 7 — Đối chiếu với Prometheus

Query HTTP 5xx ratio:

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

Đầu ra là fraction 0–1, cần Unit Percent (0.0–1.0). Đừng chuyển ratio thành Time hoặc String. So sánh **thời điểm spike** giữa metrics và logs sau khi chuẩn hóa timezone, nhưng chỉ kết luận có **tương quan** nếu chưa có bằng chứng trace/dependency.

### Bước 8 — Xác minh sau khi lưu

- Query inspector cho thấy nguồn còn trả dữ liệu đúng.
- Inspect Data có Time/Number/String types như mong đợi.
- Time series vẽ trong đúng khoảng thời gian.
- Table sort Duration theo số, không theo chuỗi.
- Trace ID giữ nguyên chính xác.
- Dòng invalid không bị biến thành 0.
- No Data khác với parse errors.
- Khi đổi `environment` hoặc `service`, transformations vẫn nhắm đúng fields.

---

## 20. Case study: biểu đồ “không có dữ liệu” do epoch bị đọc sai

### 20.1. Hiện tượng

Một dashboard nhận dữ liệu từ API qua data source/plugin. JSON trả:

```json
{
  "event_time_epoch_s": 1700000000,
  "queue_depth": "42"
}
```

Người biên soạn:

1. Convert `queue_depth` từ String thành Number thành công.
2. Convert `event_time_epoch_s` thành Time.
3. Mở Time series ở khoảng ngày của sự kiện kỳ vọng nhưng không thấy điểm.

### 20.2. Các giả thuyết

- Epoch seconds bị hiểu như milliseconds.
- Timestamps thực sự nằm ngoài time range.
- Chỉ có một điểm hoặc frame format không phù hợp Time series.
- Transformation đã xóa Time field.
- Data source filter đang chọn thời gian khác.
- Query không trả đủ rows ở chế độ Range.

### 20.3. Điều tra

1. **Query inspector:** Xem raw numeric `1700000000` còn hiện diện không.
2. **Inspect Data:** Xem Time sau conversion trở thành thời điểm nào.
3. **Schema nguồn:** Xác nhận suffix `_s` chỉ epoch seconds.
4. **Chuẩn hóa:** Nhân `1000` để thành epoch milliseconds nếu parser đang kỳ vọng ms; hoặc cấu hình parser nhận seconds nếu UI/source hỗ trợ.
5. **Kiểm tra ISO tương ứng:** So với thời điểm thực có offset rõ.
6. **Chọn absolute range:** Bao phủ thời điểm kết quả đã parse đúng.
7. **Giữ queue_depth là Number:** Đặt Unit count/items, không convert thêm.

### 20.4. Kết luận

Dữ liệu không biến mất ở backend; **timestamp bị hiểu sai đơn vị nên không nằm trong time range được vẽ**. Việc chuyển đúng String → Number cho queue depth chưa đủ; field Time cũng phải đúng epoch scale.

### 20.5. Phòng ngừa

- Đặt tên schema `event_time_epoch_seconds` hoặc `event_time_epoch_ms`.
- Có test value/expected ISO trong contract.
- Chuẩn hóa timestamps upstream nếu nhiều dashboards sử dụng.
- Review mọi conversions khi plugin/API thay format.
- Không tự coi `No data` là “queue depth = 0”.

---

## 21. Case study: tỷ lệ lỗi bị tính sai vì numeric text có locale

### Bối cảnh

Một CSV xuất từ hệ thống báo cáo chứa:

```text
service,error_percent
checkout-api,"3,8"
payment-api,"0,5"
catalog-api,"12,4"
```

Trong locale nguồn, dấu phẩy là dấu thập phân; `"3,8"` nghĩa là 3.8%. Một người thiết kế áp Convert String → Number mà không kiểm tra cách parser xử lý dấu phẩy.

### Nguy cơ

- Parser có thể không hiểu, tạo null/invalid.
- Parser có thể xử lý dấu phẩy theo quy tắc khác, gây sai giá trị.
- Nếu người biên soạn tự xóa dấu phẩy, `"3,8"` thành `38`, sai mười lần.
- Nếu raw là percent 0–100 nhưng Unit được chọn Percent (0.0–1.0), `3.8` sẽ bị trình bày thành `380%`.

### Quy trình đúng

1. Xác nhận nguồn dùng **decimal comma**, không phải thousands separator.
2. Chuẩn hóa có kiểm soát thành `3.8` ở query/ETL hoặc bước hỗ trợ parse locale.
3. Convert thành Number.
4. Vì raw `3.8` nghĩa là **3.8%**, chọn Unit **Percent (0–100)**.
5. Nếu muốn fraction 0–1, chia `100` thành `0.038` rồi dùng Percent (0.0–1.0).
6. Kiểm tra các ca `0,5`, `3,8`, `12,4` và số lớn hơn 100 có hợp lệ theo contract không.
7. So với số requests lỗi/tổng nếu có để xác minh công thức.

### Bài học

**Field type đúng nhưng scale sai vẫn là lỗi nghiêm trọng.** Convert thành Number là điều kiện cần cho tính toán, không tự giải quyết locale, unit hay mẫu số của tỷ lệ.

---

## 22. Phân biệt “No data” với parse failure và mất telemetry

Sau khi Convert, một Time series vẫn có thể trống. Không nên kết luận ngay là nguồn không có dữ liệu.

### Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Xác minh |
| --- | --- | --- |
| Field `duration_ms` còn String | Convert chưa áp đúng field hoặc đứng trước Extract | Kiểm tra thứ tự transformations và tên field |
| Numeric field toàn null | Các strings không parse được hoặc input rỗng | Xem mẫu raw và định dạng |
| Field Time ở năm 1970 | Epoch seconds được hiểu là ms | Xem schema và giá trị timestamp |
| Field Time ở tương lai xa | Epoch ms bị đọc như seconds | Kiểm tra scale trước Convert |
| Time series “No data” nhưng Table có rows | Time field không hợp lệ, numeric field sai type, query range khác | Inspect Data và visualization schema |
| Sort số sai thứ tự | Field vẫn String | Xem type và test 2/10/100 |
| Mean quá thấp | Parse errors bị thay 0, logs sampling | Xem invalid count và phép tính |
| Thresholds sai | Unit raw không tương ứng | So raw + unit + thresholds |
| 0 được coi là missing | Value mappings/No value đặt sai | Xem raw value 0 và null |
| Logs không có trace link | Trace ID bị Convert Number hoặc bị lọc | Giữ String, kiểm tra row data |
| Một field ở Table biến mất | Filter/Organize fields, query alias đổi | So response trước và sau transform |
| Query inspector có error 403 | Quyền/tenant/data source | Xử lý permission, không convert |
| Lỗi timeout query | Backend quá tải, query/filter rộng | Tối ưu query, không phải loại lỗi field type |
| Source trả empty frames | Query filters/time/retention/ingestion | Explore và kiểm tra source health |
| Stat hiện giá trị cũ | Last (not null), stale samples | Xem timestamp cuối, freshness |

### Quy trình sáu bước

1. **Chốt time range, timezone, service, environment và datasource UID**.
2. **Query inspector:** Kiểm tra request và response gốc; lỗi query thì xử lý trước.
3. **Inspect Data:** Kiểm tra trường và type trước/sau transformations theo UI.
4. **Transformation chain:** Tạm tắt/di chuyển từng bước để xác định nơi field đổi thành null hoặc mất.
5. **Explore:** Chạy query tương đương, kiểm tra raw samples/rows và các đơn vị đã định nghĩa.
6. **Visualization:** Sau khi data frames đúng, mới điều chỉnh Unit, Decimals, Display name, thresholds, legend và trục.

Nếu không thể xem raw data vì permission, ghi nhận **giới hạn quyền**. Không đưa ra khẳng định “source không có dữ liệu” khi query chưa được phép thực hiện.

---

## 23. Hiệu năng, bảo mật và provisioning

### 23.1. Chuyển kiểu ở panel có chi phí

Convert field type xử lý dữ liệu đã được đưa đến Grafana. Nếu phải parse hàng trăm nghìn dòng logs hoặc join frames lớn, browser/server/plugin có thể chịu thêm chi phí.

Đối với nguồn có schema kiểm soát được:

- Chuẩn hóa type ngay lúc instrumentation/ingestion.
- Dùng SQL CAST/view với validation hoặc query format phù hợp.
- Dùng LogQL unwrap khi muốn tính numeric metrics từ logs.
- Giảm khối lượng query bằng labels/time range, không chỉ lọc sau query.
- Tránh chain transformations trùng lặp hoặc convert qua lại String → Number → String.

### 23.2. Biến đổi type không phải biện pháp bảo mật

Một cột `trace_id` bị convert hay ẩn không thay quyền đọc logs/traces. Không sử dụng transformation để che secrets hoặc PII khỏi người có quyền query backend. Cần phân quyền ở nguồn/datasource/tenant và hạn chế dữ liệu nhạy cảm trong dashboards, Query inspector screenshots và data links.

### 23.3. Provisioning phải ghi nhận contract dữ liệu

Khi dashboard được quản lý bằng JSON/IaC:

1. Lưu cấu hình query, transformations, field options và datasource UIDs qua version control.
2. Ghi rõ kỳ vọng field names/types (ví dụ `duration_ms: number`, `Time: time`).
3. Kiểm tra schema khi datasource/plugin thay version.
4. Test parser trên dữ liệu hợp lệ, null, chuỗi không hợp lệ, epoch seconds/ms và timezone.
5. Export dashboard JSON từ **Grafana version thực** thay vì tự viết cấu trúc transform theo suy đoán.
6. Sau deploy staging, so raw query response với panel output.
7. Khi rollout production, có phương án rollback nếu các fields bị mất do alias/type đổi.

Ví dụ một nhóm có thể ghi contract ngoài dashboard:

```yaml
fields:
  timestamp:
    source_type: string
    expected_format: ISO8601_with_timezone
    display_type: time
  duration_ms:
    source_type: numeric_string
    display_type: number
    unit: milliseconds
  trace_id:
    source_type: string
    display_type: string
    preserve_exact_value: true
```

Đây là **mô tả contract minh họa**, không phải cấu hình Grafana provisioning có thể import trực tiếp.

### 23.4. Không sửa query SQL bằng cách ghép chuỗi không an toàn

Nếu một biến dashboard điều khiển filter SQL, phải dùng cách formatting/escaping phù hợp của Grafana datasource, quyền database **read-only** và nguyên tắc least privilege. Convert field type không chống được SQL injection hoặc việc query trả dữ liệu của tenant sai.

---

## 24. Bài tập tự kiểm tra

### Bài 1 — Numeric text

Một Table có field `duration_ms` với values `"5"`, `"20"`, `"100"`. Người học sort giảm dần nhưng được `"5"` trước `"20"`.

**Hỏi:** Vấn đề là gì? Cần làm gì trước khi sort?

### Bài 2 — Leading zeros

Một field `invoice_id` là String `"000142"`. Người thiết kế muốn đổi sang Number để biểu đồ trông “gọn” hơn.

**Hỏi:** Có nên convert không? Tại sao?

### Bài 3 — Duration lẫn đơn vị

Hai log lines có `duration="500ms"` và `duration="2s"`. Người học chỉ xóa chữ `ms`/`s` rồi parse thành các số 500 và 2.

**Hỏi:** Sai ở đâu? Chuẩn hóa như thế nào?

### Bài 4 — Epoch seconds

Một field `event_time_s` chứa `1700000000`; Time parser đang kỳ vọng epoch milliseconds.

**Hỏi:** Cần làm gì trước khi convert? Vì sao biểu đồ có thể bị No data?

### Bài 5 — ISO có timezone

Hai strings: `2026-12-08T03:10:05Z` và `2026-12-08T10:10:05+07:00`.

**Hỏi:** Chúng cùng instant không? Khi dashboard timezone UTC+07, nên thấy giờ nào?

### Bài 6 — Chuỗi không timezone

`"2026-12-08 10:10:05"` không có offset.

**Hỏi:** Có thể biết đó là UTC hay giờ Việt Nam chỉ từ chuỗi không? Hướng xử lý tốt nhất?

### Bài 7 — Null và 0

Trong Table, `error_ratio` có hai rows: `"0"` và `null`.

**Hỏi:** Sau chuyển Number, có nên hiện cả hai là 0% không?

### Bài 8 — Field chưa tồn tại

Dữ liệu JSON logs hiện chỉ có một field `Line` chứa toàn bộ JSON string. Người dùng cấu hình Convert field type cho `duration_ms` nhưng không thấy field này.

**Hỏi:** Cần transformation nào trước?

### Bài 9 — Mã HTTP trong Prometheus

Series `http_requests_total{status="503"} 8200`.

**Hỏi:** Giá trị `8200` là mã 5xx hay counter? Convert sang Number có giúp phân loại status không?

### Bài 10 — Count và rate

Query PromQL `rate(http_requests_total[5m])` và `increase(http_requests_total[5m])` đều trả numeric.

**Hỏi:** Tại sao Unit vẫn phải khác?

### Bài 11 — ID quá lớn

Một trace ID là chuỗi hex 32 ký tự. Người học chuyển thành Number rồi thành String để đưa vào data link.

**Hỏi:** Nguy cơ gì?

### Bài 12 — JSON numeric vs JSON string

Hai log lines:
```json
{"duration_ms": 420.5}
{"duration_ms": "420.5"}
```

**Hỏi:** Có thể mặc định hai field có cùng type trong Data frame không? Nên xác minh gì?

### Bài 13 — Time series trống nhưng Table có dữ liệu

Table hiển thị rows có timestamp String và duration Number. Time series báo No data.

**Hỏi:** Những điều cần kiểm tra trước khi kết luận Loki không có logs?

### Bài 14 — SQL cast lỗi

`duration_ms_text` chứa `"timeout"`; SQL `duration_ms_text::double precision` báo lỗi.

**Hỏi:** Có nên biến thành 0 không? Giải pháp nào có thể áp dụng?

### Bài 15 — p95

Sau khi Convert 1.000 log duration values sang Number, người học lấy Mean rồi đặt tên `p95 latency`.

**Hỏi:** Sai ở đâu? Cần gì để tính p95?

### Bài 16 — Time zone và sự cố

Một deployment diễn ra 10:00 UTC+07, nhưng logs không có timezone bị parse thành 10:00 UTC.

**Hỏi:** Trên dashboard UTC+07, sự kiện có thể bị hiển thị lệch thế nào? Vì sao nguy hiểm?

### Bài 17 — Transformations order

Pipeline hiện là `Convert(duration_ms) → Extract fields(JSON) → Reduce`.

**Hỏi:** Vấn đề thứ tự là gì? Nên sắp lại?

### Bài 18 — State code

Field `state_code` có các giá trị `"0"`, `"1"`, `"3"`. Người học Convert Number và dùng Mean.

**Hỏi:** Vì sao Mean có thể vô nghĩa? Nếu muốn xem trạng thái cuối nên làm gì?

### Bài 19 — Missing series

Prometheus query không trả series cho `service=payment-api` trong 5 phút.

**Hỏi:** Convert field type có thể làm xuất hiện dữ liệu không? Những thứ cần kiểm tra?

### Bài 20 — Đổi tên field sau conversion

Một SQL query đổi alias `duration_ms` thành `latency_ms` sau khi dashboard đã được provision.

**Hỏi:** Convert theo tên cũ có thể gặp điều gì? Cần kiểm thử gì?

---

## 25. Đáp án tham khảo

1. Field đang là **String** nên sort theo thứ tự từ điển. Convert `duration_ms` sang **Number**, xác minh cả các giá trị, rồi sort numeric.
2. **Không nên** nếu là ID; chuyển Number sẽ làm mất leading zeros và có thể mất độ chính xác. Giữ String.
3. Hai số không cùng đơn vị: 500 ms và 2 s = 2.000 ms. Parse **cả số lẫn suffix**, chuẩn hóa về cùng ms hoặc seconds trước khi tính.
4. Nhân `1000` để thành epoch milliseconds, hoặc cấu hình parser nhận seconds nếu có. Sai scale khiến timestamp nằm ngoài khoảng thời gian đang xem.
5. **Có.** Cùng instant 03:10:05 UTC = 10:10:05 UTC+07. Dashboard timezone UTC+07 thường hiển thị 10:10:05.
6. **Không.** Cần contract từ producer/DB; ưu tiên nguồn xuất ISO 8601 có `Z` hoặc offset rõ, không đoán theo timezone của người xem.
7. **Không.** `"0"` có thể parse thành số 0; `null` là thiếu giá trị, không đồng nhất 0% nếu không có contract riêng.
8. **Extract fields** hoặc query format/parsing phù hợp để tạo `duration_ms` thành field trước Convert.
9. `8200` là **giá trị counter numeric**; `status="503"` là label String. Muốn phân loại HTTP status phải dùng label selector/query hoặc field trích từ label, không Convert counter.
10. `rate` đo **requests/s**, `increase` đo **requests tăng trong cửa sổ**. Cùng Number type nhưng khác đơn vị/ngữ nghĩa.
11. Trace ID có thể bị parse fail, mất precision, thay đổi chữ số/hex hoặc leading zeros. Giữ **String nguyên vẹn** để liên kết Tempo.
12. **Không.** Parser/plugin có thể nhận type khác nhau hoặc xử lý hỗn hợp không như mong đợi. Kiểm tra Inspect Data và dữ liệu thô, chuẩn hóa schema.
13. Kiểm tra Time field có type Time, timestamp timezone/epoch scale, frame shape, time range, fields còn sau transformations và query response; không suy ra Loki rỗng.
14. Cast lỗi vì `"timeout"` không phải numeric. Validate trước cast, tách trạng thái timeout, đếm parse failures; không thay 0 ms.
15. Mean không phải p95. Cần tính **quantile 0.95** trên dữ liệu phù hợp hoặc histogram đúng định nghĩa, kiểm tra sampling/coverage.
16. Nếu 10:00 UTC+07 bị đọc là 10:00 UTC, dashboard UTC+07 có thể hiển thị 17:00, lệch +7 giờ. Dễ suy diễn sai thứ tự deploy và lỗi.
17. Convert trước Extract không tìm thấy field. Sắp thành **Extract fields → Convert Number/Time → Reduce** nếu phép Reduce hợp lý.
18. Enum numeric không có ý nghĩa trung bình. Dùng **Last/Last (not null)** với freshness để xem mã cuối; dùng Value mappings theo state contract.
19. **Không.** Convert chỉ xử lý fields có trong kết quả. Kiểm tra selectors, labels, time range, scrape/ingestion, retention, permissions và service inventory.
20. Matcher theo tên cũ có thể không áp dụng nữa. Kiểm tra data frames/aliases sau query, cập nhật transformation, test staging/provisioning và review schema contract.

---

## 26. Checklist trước khi công bố panel có chuyển kiểu

- [ ] Đã xác minh **field nguồn và type thực tế**, không suy ra từ tên cột.
- [ ] Đã biết **đơn vị dữ liệu** và khác biệt với field type.
- [ ] Chỉ Convert String → Number khi chuỗi thật sự biểu diễn số đo hoặc mã được định nghĩa.
- [ ] Không chuyển ID/trace ID/chuỗi có leading zeros sang Number.
- [ ] Đã kiểm tra locale của numeric text, dấu nghìn, dấu thập phân và ký hiệu đơn vị.
- [ ] Các numeric values có cùng đơn vị trước khi Mean/Max/quantile.
- [ ] **Duration** giữ dạng Number + duration Unit, không bị hiểu là Time.
- [ ] ISO timestamp có timezone rõ hoặc đã có contract thời gian tin cậy.
- [ ] Epoch seconds/ms/microseconds/nanoseconds được chuẩn hóa đúng scale.
- [ ] Đã thử một timestamp có **ISO kỳ vọng** để phát hiện lệch giờ.
- [ ] Đã kiểm tra giới hạn precision của các số lớn.
- [ ] Đã phân biệt 0, null, empty string, parse error và No data.
- [ ] Không biến dòng lỗi `"timeout"` thành duration 0.
- [ ] **Extract fields** diễn ra trước Convert khi dữ liệu còn nằm trong JSON string.
- [ ] Convert Number/Time diễn ra trước Sort/Calculate/Group cần type đó.
- [ ] Join keys có type/ngữ nghĩa nhất quán, ID vẫn giữ nguyên.
- [ ] Field names/aliases sau Rename/Organize vẫn khớp cấu hình Convert.
- [ ] Query inspector và Explore xác nhận raw response.
- [ ] Inspect Data/Transformation preview xác nhận field type sau Convert.
- [ ] Visualization (Time series/Stat/Table/State timeline) nhận schema phù hợp.
- [ ] Unit/Decimals/Display name và thresholds vẫn đúng sau conversion.
- [ ] Dữ liệu staleness/ingestion/scrape health được kiểm tra riêng.
- [ ] Dashboard variables, time range, timezone và data source UID được kiểm thử.
- [ ] Tempo links giữ trace ID chính xác, không bị convert thành số.
- [ ] Các transformations được xem lại khi schema hoặc plugin version đổi.
- [ ] Cấu hình được version-control nếu dashboard dùng provisioning.
- [ ] Không dùng Convert/Filter/Hide để thay phân quyền hoặc bảo mật dữ liệu.

---

## 27. Tổng kết và tài liệu tham khảo

**Convert field type** là thao tác nhỏ nhưng ảnh hưởng trực tiếp đến kết quả của mọi bước tính toán và visualization phía sau. **String → Number** giúp sort, tính toán và vẽ đúng với giá trị số; **String/epoch → Time** giúp đặt dữ liệu vào đúng trục thời gian; **Number/Time → String** chỉ nên dùng khi thật sự cần văn bản vì có thể làm mất khả năng tính toán hoặc ngữ nghĩa thời gian.

Ba điểm cần nhớ:

1. **Kiểu đúng không đủ:** Number vẫn cần đúng đơn vị; Time vẫn cần đúng timezone/epoch scale; String IDs phải giữ nguyên.
2. **Thứ tự chuyển đổi quan trọng:** Parse/Extract → Convert → Calculate/Join/Sort → Format/Visualize, rồi kiểm tra từng bước.
3. **Không đánh đồng lỗi hiển thị và mất dữ liệu:** Khi panel trống, xem Query inspector/Explore và kiểu trường sau transformations trước khi kết luận nguồn không có mẫu.

Tài liệu chính thức để đối chiếu theo phiên bản Grafana:

- [Grafana — Transform data, Convert field type](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#convert-field-type)
- [Grafana — Transformation overview](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Data frames](https://grafana.com/developers/plugin-tools/key-concepts/data-frames)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [PostgreSQL — Date/Time functions and operators](https://www.postgresql.org/docs/current/functions-datetime.html)
