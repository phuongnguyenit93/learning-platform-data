# Đối chiếu số điểm, timestamp, giá trị và truy vấn nghiệp vụ

> **Chương:** Di chuyển phiên bản  
> **Phạm vi:** Kiểm chứng dữ liệu sau khi chuyển InfluxDB OSS/Enterprise v1 hoặc v2/Cloud TSM sang một instance đích, bao gồm InfluxDB 3 Core, Enterprise và Cloud. Bài này tập trung vào việc chứng minh dữ liệu và kết quả truy vấn có giữ đúng ý nghĩa nghiệp vụ. Một lần import trả HTTP thành công chưa chứng minh dữ liệu đã đầy đủ, đúng timestamp hoặc tương đương về kết quả phân tích.

## 1. Mục tiêu kiểm chứng sau migration

Sau khi di chuyển, cần chứng minh bốn điều:

1. **Số lượng:** số điểm, số series, số field value và phân bố dữ liệu theo measurement/table, tag set, time window khớp với nguồn theo quy tắc đếm đã thống nhất.
2. **Thời gian:** timestamp không bị nhân/chia sai đơn vị, đổi múi giờ, làm tròn hoặc dịch cửa sổ; khoảng đầu/cuối và dữ liệu đến muộn được xử lý rõ ràng.
3. **Giá trị:** tag, field, kiểu dữ liệu và giá trị đo được giữ nguyên hoặc được chuyển đổi theo mapping đã phê duyệt.
4. **Truy vấn nghiệp vụ:** các câu hỏi thực tế của dashboard, báo cáo, cảnh báo và ứng dụng trả về cùng tập dimension, mốc thời gian và kết quả trong sai số cho phép.

Kiểm chứng nên được thực hiện trên cùng một khoảng thời gian đã chốt, cùng phạm vi retention, cùng bộ lọc và cùng watermark. Không so sánh số liệu của hai hệ thống tại hai thời điểm khác nhau khi nguồn vẫn đang nhận dữ liệu mới.

## 2. Điểm, series và field value là ba đại lượng khác nhau

Trước khi đếm, cần thống nhất đang đếm cái gì.

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Measurement / table | Nhóm dữ liệu có cùng tên và schema | `cpu`, `temperature` |
| Series | Measurement cùng tập tag values | `cpu,host=gw-01,region=apac` |
| Point / row | Một tổ hợp series và timestamp có ít nhất một field | CPU của gw-01 tại một thời điểm |
| Field value | Một giá trị của một field trong point | `usage_user=12.5` |
| Tag value | Giá trị dimension dạng chuỗi dùng để định danh/lọc series | `host=gw-01` |

Một point có thể chứa nhiều field. Ví dụ:

~~~text
cpu,host=gw-01,region=apac usage_user=12.5,usage_system=4.2,idle=83.3 1765000000000000000
~~~

Đây là một point với ba field values. Nếu query đếm riêng `usage_user`, kết quả là một field value; không phải ba điểm. Nếu field có dữ liệu thưa (sparse), đếm field đó có thể ít hơn số point.

Trong InfluxDB 1.x/2.x, series identity được hình thành từ measurement và tag set. Timestamp phân biệt các point trong series. InfluxDB 3 dùng table thay cho measurement; table, tag set và timestamp xác định identity của point. Field set là payload của point, không phải dimension tạo series.

### 2.1. Đừng nhầm series cardinality với số điểm

Cardinality là số series khác nhau. Một thiết bị có thể tạo một series nhưng ghi hàng triệu point theo thời gian. Ngược lại, nhiều thiết bị có thể tạo hàng triệu series dù mỗi series chỉ có ít point.

Do đó, cần kiểm tra riêng:

- Số measurement/table.
- Số series hoặc tổ hợp tag set.
- Số point/row trong time range.
- Số field value theo từng field.
- Số tag values theo từng tag key.

Nếu chỉ so sánh cardinality, có thể bỏ sót mất dữ liệu theo thời gian. Nếu chỉ so tổng row, có thể bỏ sót một tag set bị mất nhưng một tag set khác lại ghi thừa.

## 3. Chuẩn hóa mapping giữa các thế hệ

### 3.1. InfluxDB 1.x sang InfluxDB 2.x

| Nguồn v1 | Đích v2 | Việc cần xác minh |
|---|---|---|
| Database | Organization + bucket mapping | Chọn đúng organization và bucket đích |
| Retention policy (RP) | Bucket retention | DBRP mapping và retention duration phải được thiết lập riêng |
| Measurement | Measurement trong bucket | Tên, chữ hoa/thường và schema |
| Tag | Tag | Key/value và tag set |
| Field | Field | Key, type và giá trị |
| Timestamp | Timestamp | Unix precision và UTC instant |

Một database có nhiều retention policy có thể cần nhiều bucket hoặc DBRP mappings. Không gộp dữ liệu từ các RP khác nhau vào cùng bucket nếu retention hoặc nghiệp vụ khác nhau mà chưa có quyết định rõ.

### 3.2. InfluxDB 1.x/2.x sang InfluxDB 3

| Nguồn v1/v2 | Đích v3 | Việc cần xác minh |
|---|---|---|
| Database (v1) / bucket (v2) | Database | Tên database đích và mapping theo organization |
| Measurement | Table | Tên table, case sensitivity và schema |
| Tag key/value | String column | Giá trị tag và kiểu chuỗi |
| Field key/value | Typed column | Field type, null/sparse behavior và schema validation |
| Timestamp | Cột `time` | Precision, UTC instant và thứ tự sự kiện |
| Retention policy/bucket retention | Retention policy của database/target | Không mặc định retention metadata được mang theo line protocol |

InfluxDB 3 có endpoint ghi tương thích v1 `/write` và v2 `/api/v2/write`; cả hai nhận line protocol. InfluxDB 3 cũng cung cấp v1 HTTP query API `/query` cho InfluxQL. Tương thích API giúp giảm thay đổi client, nhưng không chứng minh mọi query, task, Flux function hoặc semantics đều giống nhau.

### 3.3. Khác biệt query language

| Nguồn | Ngôn ngữ thường gặp | Đích InfluxDB 3 |
|---|---|---|
| InfluxDB v1 | InfluxQL | InfluxQL qua compatibility API hoặc SQL/InfluxQL native |
| InfluxDB v2 | Flux hoặc InfluxQL | SQL hoặc InfluxQL |
| InfluxDB Cloud TSM | Flux, InfluxQL compatibility tùy workload | SQL hoặc InfluxQL; Flux không được hỗ trợ chính thức/tối ưu trên v3 |

Nếu chuyển từ v2 sang v3, phải kiểm kê và chuyển đổi Flux query, task, dashboard và alert rule. Một phép ghi thành công qua v2 write API không có nghĩa Flux query cũ sẽ chạy được trên đích.

## 4. Thiết kế bộ kiểm chứng trước khi chạy migration

### 4.1. Chọn watermark và time range

Chọn một mốc watermark `W` mà nguồn đã hoàn tất ingest tới đó. Ví dụ `2026-12-01T00:00:00Z`. Chia dữ liệu thành:

- **Historical range:** từ `T0` đến trước `W`, dùng để kiểm tra bulk import.
- **Catch-up range:** từ `W` đến thời điểm cutover, dùng để kiểm tra dữ liệu phát sinh trong lúc import.
- **Post-cutover range:** sau cutover, dùng để theo dõi nguồn ghi mới trên đích.

Dùng khoảng nửa mở `[start, stop)`: bao gồm start và không bao gồm stop. Cách này tránh đếm hai lần một timestamp nằm đúng ranh giới hai batch.

Không chọn watermark chỉ theo thời gian đồng hồ của migration host. Dùng last-known-good/event watermark của pipeline; nếu có late-arriving data, định nghĩa grace period và chạy đối chiếu lại sau khi hết khoảng trễ đó.

### 4.2. Đóng băng phạm vi so sánh

Ghi vào manifest:

- Product, edition, version và build của source/target.
- Database, organization, bucket, retention policy và table/measurement mapping.
- Time range UTC, watermark, timestamp precision.
- Measurement/table, field và tag filters.
- Quy tắc loại bỏ dữ liệu hết retention hoặc dữ liệu đã xóa có chủ đích.
- Quy tắc xử lý duplicate/replay và kiểu dữ liệu.
- Query revision, client version và thời điểm chạy.

Hai bên phải dùng cùng phạm vi. Ví dụ nguồn truy vấn default retention policy trong khi đích truy vấn database/bucket khác sẽ tạo chênh lệch giả.

### 4.3. Bộ mẫu dữ liệu cần chọn

Không chỉ lấy vài dòng mới nhất. Chọn mẫu đại diện cho:

- Đầu, giữa và cuối time range.
- Nhiều tag set/host/device/region.
- Các measurement/table có schema khác nhau.
- Field float, integer, unsigned integer, string và boolean.
- Point có nhiều field và point chỉ có một field.
- Timestamp ở giây, mili giây, micro giây hoặc nano giây nếu nguồn thực sự dùng các precision này.
- Dữ liệu đến muộn, out-of-order, duplicate và khoảng thời gian không có dữ liệu.
- Giá trị cực đại/cực tiểu, số âm, zero và field có giá trị sát ngưỡng nghiệp vụ.

## 5. Kiểm tra schema và phạm vi trước khi đếm

### 5.1. InfluxDB v1 — InfluxQL

~~~sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "telemetry";
SHOW MEASUREMENTS ON "telemetry";
SHOW TAG KEYS ON "telemetry" FROM "cpu";
SHOW FIELD KEYS ON "telemetry" FROM "cpu";
SHOW SERIES CARDINALITY ON "telemetry";
~~~

Chạy trong đúng database và retention policy. `SHOW SERIES CARDINALITY` là thống kê series, không phải số point. Các lệnh cardinality exact có thể tốn tài nguyên; ưu tiên estimated khi chỉ cần baseline.

### 5.2. InfluxDB v2 — Flux schema package

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "telemetry")
schema.tagKeys(bucket: "telemetry")
schema.fieldKeys(bucket: "telemetry")
schema.tagValues(
    bucket: "telemetry",
    tag: "host"
)
~~~

Đối chiếu organization, bucket và retention. Nếu bucket có nhiều measurement hoặc schema thay đổi theo thời gian, chạy inventory cho từng bucket và lưu kết quả cùng thời điểm.

### 5.3. InfluxDB 3 — SQL

~~~sql
SHOW DATABASES;
SHOW TABLES;
SHOW COLUMNS FROM cpu;
~~~

`SHOW COLUMNS` giúp xác nhận các cột time, tag và field cùng kiểu dữ liệu đích. Kiểm tra tên cột trùng, thay đổi chữ hoa/thường và field type conflict trước khi so giá trị.

### 5.4. Đối chiếu schema theo mapping

Lập bảng mapping cho từng measurement/table:

| Thuộc tính | Source | Target | Kết luận |
|---|---|---|---|
| Tên measurement/table | `cpu` | `cpu` | Exact / mapped |
| Tag keys | `host`, `region` | `host`, `region` | Exact / missing / renamed |
| Field keys | `usage_user`, `idle` | `usage_user`, `idle` | Exact / missing / renamed |
| Field types | float, integer | double, int64 | Exact / conversion approved |
| Retention | `autogen`, 90 ngày | database retention 90 ngày | Equivalent / mismatch |
| Timestamp precision | ms | ns | Same instant after normalization |

Không đánh dấu PASS chỉ vì tên field trùng nhau. Kiểu dữ liệu và ý nghĩa đơn vị cũng phải tương đương; ví dụ Celsius và Fahrenheit đều là float nhưng không cùng giá trị nghiệp vụ.

## 6. Đối chiếu số point và field value

### 6.1. Vì sao COUNT không giống nhau giữa các ngôn ngữ

| Ngôn ngữ | Cách đếm | Cảnh báo |
|---|---|---|
| InfluxQL v1/v3 | `COUNT(field)` đếm field values không null; `COUNT(*)` trả số lượng cho từng field | Không phải một bộ đếm point tổng quát khi measurement có nhiều field |
| Flux v2 | `count()` đếm record trong từng input table | Một field thường là một table riêng; phải filter/group đúng trước khi đếm |
| SQL v3 | `COUNT(*)` đếm row; `COUNT(column)` theo semantics SQL của engine | Row count và field non-null count là hai phép đo khác nhau |

InfluxQL `COUNT(field)` đếm số field values không null. Flux `count()` đếm record trong mỗi input table, kể cả record có giá trị null. InfluxDB 3 SQL aggregate docs cũng mô tả `COUNT(expression)` tính cả null; nếu cần đếm non-null field value, lọc `WHERE field IS NOT NULL` trước khi đếm. Vì vậy phải đọc đúng semantics của từng query engine trước khi so.

Nếu point A có cả `temp` và `humidity`, còn point B chỉ có `temp`, thì:

- `COUNT(temp)` = 2.
- `COUNT(humidity)` = 1.
- Số point identity = 2.

Không cộng hai COUNT để ra số point; như vậy sẽ đếm một point nhiều lần. Nếu cần so số point bằng InfluxQL, chọn field bắt buộc có mặt trên mọi point trong measurement hoặc dùng export/canonical identity để đếm distinct point key.

### 6.2. Đếm field value trong InfluxQL

Ví dụ đếm field `usage_user` theo giờ và host:

~~~sql
SELECT COUNT("usage_user")
FROM "telegraf"."autogen"."cpu"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-02T00:00:00Z'
GROUP BY time(1h), "host"
~~~

Kết quả là số giá trị `usage_user` không null theo từng host và cửa sổ một giờ. Chạy cùng ranh giới thời gian, cùng tag grouping và cùng fill behavior ở target.

### 6.3. Đếm record trong Flux

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> group(columns: ["host"])
    |> aggregateWindow(
        every: 1h,
        fn: count,
        createEmpty: false
    )
~~~

Query trên đếm record của field `usage_user`, nhóm theo host và time window. Nếu muốn so theo series đầy đủ, thêm toàn bộ tag dimensions vào group key; nếu chỉ group theo host, các series khác cùng host có thể bị gộp.

### 6.4. Đếm row trong SQL của InfluxDB 3

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS bucket_start,
    host,
    COUNT(*) AS row_count
FROM cpu
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY bucket_start, host
ORDER BY bucket_start, host;
~~~

`COUNT(*)` đếm row của table theo time window và host. Nếu measurement có nhiều tag dimensions, thêm các dimension cần thiết vào `SELECT` và `GROUP BY`. Không thêm field vào group key nếu mục tiêu là đếm point; group theo field có thể chia một point thành nhiều nhóm kết quả.

Với InfluxDB 3 Core, tài liệu hiện hành giới hạn time range của query khoảng 72 giờ cho cả dữ liệu gần và lịch sử. Nếu target là Core ở release có giới hạn này, chia phép đối chiếu lịch sử thành các cửa sổ nhỏ hơn; không áp giới hạn Core cho Enterprise hoặc Cloud nếu sản phẩm đó có capability khác.

### 6.5. Đếm theo từng time window và series

Một tổng số duy nhất có thể che mất lỗi cục bộ. Ví dụ nguồn thiếu 100 điểm ở host A nhưng đích thừa 100 điểm ở host B; tổng vẫn bằng nhau.

Nên so sánh theo khóa:

`(measurement/table, sorted tag set, time bucket)`

Với mỗi khóa, lưu:

- Số point/row.
- Số field value theo từng field.
- Timestamp min/max.
- Số timestamp distinct nếu phép đo đó có ý nghĩa.
- Số field null/missing theo quy ước.

Bảng chênh lệch:

| Measurement | Host | Time bucket UTC | Source count | Target count | Delta |
|---|---|---|---:|---:|---:|
| cpu | gw-01 | 00:00–01:00 | 3.600 | 3.600 | 0 |
| cpu | gw-02 | 00:00–01:00 | 3.600 | 3.599 | -1 |
| cpu | gw-03 | 00:00–01:00 | 3.600 | 3.600 | 0 |

Delta khác 0 phải được drill-down theo timestamp và field trước khi kết luận mất dữ liệu.

### 6.6. So sánh series cardinality riêng

Với InfluxDB v1:

~~~sql
SHOW SERIES CARDINALITY ON "telemetry";
SHOW SERIES ON "telemetry" FROM "cpu";
~~~

Với InfluxDB v2, dùng schema package hoặc các API schema/cardinality phù hợp với version. Với InfluxDB 3, truy vấn distinct tag combinations hoặc export metadata theo table. Không so estimated cardinality của nguồn với exact cardinality của đích rồi coi chênh lệch là data loss.

## 7. Đối chiếu timestamp và độ chính xác thời gian

### 7.1. Chuẩn hóa timestamp thành cùng một instant

Mọi timestamp cần được chuẩn hóa về UTC và một đơn vị nội bộ thống nhất, thường là Unix nanoseconds:

\[
t_{ns} =
\begin{cases}
t_s \times 10^9 & \text{nếu nguồn là giây}\\
t_{ms} \times 10^6 & \text{nếu nguồn là mili giây}\\
t_{us} \times 10^3 & \text{nếu nguồn là micro giây}\\
t_{ns} & \text{nếu nguồn là nano giây}
\end{cases}
\]

So sánh epoch value sau chuẩn hóa, không so chuỗi hiển thị nếu một client trả `Z` và client khác trả offset `+07:00`. Hai chuỗi có thể biểu diễn cùng một instant.

### 7.2. Bẫy precision khi ghi sang InfluxDB 3

InfluxDB 3 có ba write endpoints tương thích:

| Endpoint | Precision parameters | Default |
|---|---|---|
| `/write` (v1-compatible) | `s`, `ms`, `u`/`µ`, `ns`; v1 còn hỗ trợ `m`, `h` | ns |
| `/api/v2/write` (v2-compatible) | `s`, `ms`, `us`, `ns` | ns |
| `/api/v3/write_lp` | `second`, `millisecond`, `microsecond`, `nanosecond`, `auto` | auto |

Hai compatibility endpoints không tự đoán đơn vị timestamp. Nếu file xuất chứa giây nhưng import qua `/api/v2/write` mà bỏ precision, giá trị có thể bị hiểu là nanosecond và rơi về năm 1970. Ngược lại, khai báo ns cho timestamp đã là ns rồi lại nhân thêm 10^9 sẽ làm sai thời gian nghiêm trọng.

Với `/api/v3/write_lp`, auto precision được đoán theo độ lớn timestamp; đây là tiện ích nhưng không thay thế kiểm soát manifest. Khi chạy migration có thể tái lập, ghi rõ precision của từng batch và dùng precision explicit.

### 7.3. Ví dụ quy đổi

Một event có thời gian `2026-11-01T00:00:00Z`:

| Precision | Giá trị Unix |
|---|---:|
| Seconds | `1793491200` |
| Milliseconds | `1793491200000` |
| Microseconds | `1793491200000000` |
| Nanoseconds | `1793491200000000000` |

Các giá trị trên phải biểu diễn cùng một instant. Khi so sánh, chuyển về ns hoặc parse thành UTC instant trước.

### 7.4. Timestamp bị thiếu hoặc được server gán

Line protocol cho phép bỏ timestamp; khi đó server dùng thời gian UTC của host để gán. Trong migration, không được để importer tự gán thời gian hiện tại cho các point thiếu timestamp nếu mục tiêu là bảo toàn lịch sử.

Kiểm tra:

- Dòng export có timestamp rõ ràng hay không.
- Client có gửi event time hay receive time.
- Host source/target có NTP/clock skew không.
- Timestamp có bị parse như local timezone không.
- Có phép round/truncate đến giây hoặc mili giây trong code trung gian không.

Nếu dữ liệu nguồn vốn không có timestamp chính xác, ghi nhận đây là giới hạn nguồn; không gán timestamp giả rồi tuyên bố đã bảo toàn nguyên trạng.

### 7.5. So sánh timestamp min/max và gap

Với từng series hoặc host:

- Lấy timestamp nhỏ nhất/lớn nhất trong khoảng so sánh.
- So sánh số timestamp duy nhất.
- Tính khoảng cách giữa hai timestamp liên tiếp.
- Tìm gap lớn hơn sampling interval kỳ vọng.
- Kiểm tra timestamp ngoài range, timestamp ở tương lai và timestamp rơi vào epoch 1970.

Một chuỗi timestamp có cùng số điểm nhưng bị dịch +7 giờ vẫn có thể cho count khớp. Vì vậy, count phải đi kèm so sánh timestamp thực.

## 8. Đối chiếu giá trị và kiểu dữ liệu

### 8.1. Kiểm tra field type trước khi so value

Các kiểu field line protocol thường gặp gồm float, signed integer, unsigned integer, string và boolean. Đối chiếu:

| Loại dữ liệu | Cách so sánh |
|---|---|
| Integer / unsigned integer | So sánh chính xác, kiểm tra overflow và dấu |
| Boolean | So sánh true/false, không so chuỗi `"true"` với boolean |
| String | So sánh nguyên văn sau khi xác định encoding/normalization |
| Float | Dùng tolerance được định nghĩa theo đơn vị nghiệp vụ |
| Timestamp field (nếu có) | Phân biệt field chứa epoch với cột thời gian point |

Trong InfluxDB 3, schema được tạo khi ghi và các write sau phải phù hợp với schema cột. Nếu nguồn có cùng field key nhưng type khác nhau ở các shard hoặc giai đoạn, migration cần xử lý xung đột trước; không mặc định đích sẽ tự ép kiểu giống nguồn.

### 8.2. So sánh float bằng tolerance

Số thực có thể được serialize/parse hoặc aggregate theo thứ tự phép tính khác nhau. Dùng điều kiện:

\[
|a-b| \le \max(\epsilon_{abs}, \epsilon_{rel}\times\max(|a|,|b|))
\]

Trong đó:

- `epsilon_abs` là sai số tuyệt đối theo đơn vị đo.
- `epsilon_rel` là sai số tương đối.

Ví dụ, temperature có thể dùng tolerance theo độ C; energy hoặc financial value có thể cần quy tắc khác. Không tự đặt tolerance rộng chỉ để làm test pass. Tolerance phải được owner nghiệp vụ phê duyệt và lưu trong test manifest.

### 8.3. Đối chiếu đơn vị và chuyển đổi

Hai field cùng tên và cùng kiểu float vẫn có thể sai nghĩa:

- Celsius so với Fahrenheit.
- Bytes so với kilobytes.
- Milliseconds so với seconds.
- Ratio 0–1 so với percentage 0–100.
- Counter tích lũy so với rate trên giây.

Nếu migration có chuyển đổi đơn vị, viết công thức vào mapping, tạo test vector với giá trị biên và so sánh sau chuyển đổi. Không trộn kết quả “exact copy” với “converted by design” trong cùng một báo cáo.

### 8.4. Giá trị null và field vắng mặt

Trong line protocol, field vắng mặt không giống một field có giá trị zero. Một point có `temp=0` là dữ liệu hợp lệ; point không có `temp` là không có field value đó.

Khi so sánh:

- Đếm số field value không null riêng từng field.
- Phân biệt zero, empty string, false và missing.
- Không dùng `fill(0)` hoặc `COALESCE(..., 0)` trong phép kiểm tra raw completeness trừ khi nghiệp vụ quy định như vậy.
- Kiểm tra field sparse có bị chuyển thành zero/null giả hay không.

## 9. Đối chiếu truy vấn nghiệp vụ

Đếm đúng point vẫn chưa đủ. Ứng dụng thường phụ thuộc vào phép tổng hợp, cửa sổ thời gian, tag grouping và cách xử lý khoảng trống.

### 9.1. Lập query test suite

Chọn ít nhất các nhóm:

1. Last value/latest state của từng thiết bị.
2. Average/min/max theo 1 phút hoặc 5 phút.
3. Sum/count theo ca sản xuất, ngày hoặc region.
4. Percentile/quantile cho latency hoặc response time.
5. Rate/derivative cho counter tích lũy.
6. Event count theo status/severity.
7. Alert threshold query.
8. Historical query dài và truy vấn drill-down theo tag.

Mỗi test case cần có ID, query source, query target, time range, tag filters, group keys, expected output và tolerance.

### 9.2. So sánh output theo khóa nghiệp vụ

Không chỉ so tổng số hàng trả về. Chuẩn hóa output thành khóa:

`(window_start_utc, host, region, measurement, business_dimension)`

Sau đó so:

- Tập khóa có mặt ở cả hai bên.
- Khóa chỉ có ở source hoặc target.
- Timestamp của window.
- Giá trị aggregate.
- Null/missing behavior.
- Số bản ghi và thứ tự nếu ứng dụng phụ thuộc ordering.

### 9.3. Cùng time window và boundary

InfluxQL `GROUP BY time()` dùng các mốc cửa sổ được căn theo boundary của interval; timestamp kết quả là đầu cửa sổ. Flux `aggregateWindow()` cũng tạo time column cho cửa sổ. SQL v3 có thể dùng `DATE_BIN()`.

Ví dụ, range `[00:07, 01:07)` với cửa sổ 15 phút có thể trả bucket bắt đầu từ `00:00`, `00:15`, `00:30`, `00:45` và `01:00`. Đừng so chuỗi timestamp output như thể chúng là timestamp raw point.

Đặt cùng:

- Start/stop UTC và tính inclusive/exclusive.
- Window interval và offset.
- Timezone/business calendar.
- Group dimensions.
- Fill/create-empty behavior.

### 9.4. Khác biệt fill và empty windows

InfluxQL có `fill()`; Flux có `createEmpty` và các bước fill; SQL v3 có thể chỉ trả các nhóm thực sự tồn tại nếu không tạo calendar/time series đầy đủ. Vì vậy:

- Một cửa sổ không có point có thể không xuất hiện ở một query nhưng xuất hiện với null ở query khác.
- Fill zero có thể biến “không có dữ liệu” thành “giá trị bằng 0”.
- Fill previous có thể giữ giá trị cũ qua gap.

Ghi rõ business rule của từng query. So sánh tập cửa sổ và trạng thái missing riêng với so sánh numeric values.

### 9.5. Khác biệt hàm aggregate và thứ tự tính

Các phép mean, sum, percentile, derivative, integral, elapsed, moving average và selector có thể có khác biệt về:

- Xử lý null và empty windows.
- Cửa sổ đầu/cuối.
- Interpolation hoặc fill.
- Đơn vị thời gian và scaling.
- Thứ tự cộng float và rounding.
- Group key và tag dimensions.

Khi chuyển Flux sang SQL/InfluxQL, hãy viết lại mục đích nghiệp vụ và test output, không dịch máy móc từng hàm rồi giả định semantics tương đương.

## 10. Ví dụ bộ query đối chiếu ba thế hệ

Giả sử cần kiểm tra field `usage_user` theo host và cửa sổ một giờ trong ngày UTC.

### 10.1. InfluxDB v1 — InfluxQL

~~~sql
SELECT COUNT("usage_user"), MEAN("usage_user")
FROM "telegraf"."autogen"."cpu"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-02T00:00:00Z'
GROUP BY time(1h), "host"
~~~

### 10.2. InfluxDB v2 — Flux

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> group(columns: ["host"])
    |> aggregateWindow(
        every: 1h,
        fn: mean,
        createEmpty: false
    )
~~~

Để đếm record thay vì mean, đổi `fn: mean` thành `fn: count` và ghi nhận Flux đếm record trong từng table. Nếu cần đếm theo host và các tag khác, đưa các tag đó vào group key.

### 10.3. InfluxDB 3 — SQL

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS bucket_start,
    host,
    COUNT(*) AS point_rows,
    AVG(usage_user) AS mean_usage_user
FROM cpu
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY bucket_start, host
ORDER BY bucket_start, host;
~~~

Query SQL trên đếm row của table và tính mean trên field. Query InfluxQL đếm non-null field values. Nếu field `usage_user` có mặt trên mọi row, hai count có thể tương đương; nếu field sparse, count sẽ khác. Khi so mean, cần thống nhất cách xử lý null và empty window.

### 10.4. Kiểm tra các giá trị mới nhất

InfluxQL:

~~~sql
SELECT LAST("temperature")
FROM "sensors"
WHERE time >= now() - 24h
GROUP BY "device_id";
~~~

SQL v3:

~~~sql
SELECT device_id, temperature, time
FROM sensors
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY device_id, time DESC;
~~~

SQL ví dụ trả các row theo thứ tự; để lấy đúng một row mới nhất cho mỗi device, dùng window function/ranking phù hợp với phiên bản SQL engine và kiểm tra tie behavior khi hai row có cùng timestamp. Không lấy row đầu tiên của toàn table làm last value cho tất cả device.

## 11. Duplicate, replay và điểm có cùng timestamp

Đây là một trong những nguyên nhân quan trọng khiến số point và giá trị không khớp dù file import không báo lỗi.

### 11.1. Identity của point

Với InfluxDB v1/v2, point được xác định bởi measurement, tag set và timestamp. Các lần ghi trùng identity có thể hợp nhất field set; khi trùng field, hành vi conflict theo phiên bản có thể ưu tiên giá trị ghi sau.

Với InfluxDB 3, point identity là table, tag set và timestamp. Field sets từ duplicate writes được merge; nếu hai write đặt cùng một field, giá trị giữ lại không được đảm bảo xác định. Không dựa vào thứ tự write hoặc khoảng delay ngắn để ép giá trị cuối thắng.

### 11.2. Tác động khi replay line protocol

Giả sử nguồn v2 đã nhận:

~~~text
device_status,device_id=sensor01 status="active",temperature=72.5 1700000000000000000
device_status,device_id=sensor01 status="inactive",temperature=73.1 1700000000000000000
~~~

Nguồn có thể thể hiện giá trị ghi sau theo semantics duplicate của TSM. Khi replay hai dòng đó sang InfluxDB 3, overwrite cùng timestamp/tag set có thể không xác định; query có thể thấy một trong hai giá trị. Một lần import trả thành công không chứng minh giá trị cuối cùng giống nguồn.

### 11.3. Cách xử lý duplicate trước migration

1. Xác định các duplicate theo khóa measurement/table + sorted tag set + timestamp.
2. So sánh field set của các bản trùng.
3. Phân biệt duplicate hoàn toàn giống nhau với duplicate có field conflict.
4. Với conflict, dùng source of truth/event log hoặc quy tắc nghiệp vụ để quyết định giá trị chuẩn.
5. Tạo dataset canonical chỉ còn một record cho mỗi point identity nếu target cần deterministic output.
6. Lưu báo cáo số duplicate, số conflict và quyết định xử lý.

Không thêm field `version` hoặc `sequence` vào cùng point identity rồi mong InfluxDB 3 coi đó là point mới; field không tham gia identity. Nếu cần lưu mọi thay đổi trạng thái, dùng timestamp duy nhất theo event time hoặc thêm tag/event ID phù hợp với mô hình dữ liệu và cardinality.

### 11.4. Idempotency và event ID

Nếu pipeline có thể retry hoặc replay, thiết kế một khóa idempotency rõ ràng. Với event stream, có thể lưu event ID như tag khi cần truy vấn theo ID, hoặc field nếu chỉ cần kiểm tra nội dung; chọn theo query workload và cardinality. Nếu hai event khác nhau có cùng timestamp và tag set, chúng có thể bị xem là cùng point identity. Không giả định timestamp nanosecond tự động duy nhất nếu nguồn chỉ có độ phân giải mili giây.

## 12. Kiểm chứng bằng export và checksum

### 12.1. Dùng line protocol để tạo snapshot chuẩn

Line protocol chứa measurement/table, tag set, field set và timestamp. Đây là định dạng phù hợp để so sánh raw data giữa các thế hệ vì có thể chuẩn hóa về cùng một representation.

Với InfluxDB v1, `influx_inspect export` có thể xuất shard/database theo line protocol; dùng `-lponly` để bỏ DDL/context metadata khi cần so raw points. Tài liệu v1 khuyến nghị export từng database/retention-policy combination riêng khi chuyển sang v2.

Với InfluxDB OSS v2, `influxd inspect export-lp` xuất dữ liệu TSM trong bucket thành line protocol. Cần bucket ID và engine path; có thể giới hạn start/end và measurement. Công cụ disk-level này không áp dụng trực tiếp cho Cloud TSM vì người dùng không có engine files trên host.

Với Cloud hoặc hệ thống không có quyền đọc disk, dùng API/query export theo phạm vi và định dạng được dịch vụ hỗ trợ. Ghi lại cách export để có thể tái lập.

### 12.2. Chuẩn hóa trước khi hash

Không hash trực tiếp file export nếu thứ tự dòng, thứ tự tag hoặc cách serialize float khác nhau. Trước khi hash, chuẩn hóa từng point:

1. Tên measurement/table theo mapping.
2. Tag keys được sort theo byte/string order; giữ nguyên tag values và case.
3. Timestamp đổi về epoch nanoseconds UTC.
4. Field keys được sort; giữ type và value.
5. Chuẩn hóa escaping/encoding của string.
6. Tách batch theo measurement, series và time window.

Canonical tuple:

`(table, sorted_tags, timestamp_ns, sorted_typed_fields)`

Sort các canonical tuples trong cùng partition rồi tính SHA-256. So checksum theo từng time bucket/series để khoanh vùng partition sai; không chỉ tính một hash cho toàn bộ hàng tỷ point.

### 12.3. Float và checksum

Checksum exact phù hợp khi dữ liệu được copy nguyên vẹn và serialization ổn định. Nếu cho phép float tolerance, hash bitwise sẽ báo khác dù sai số nằm trong ngưỡng. Khi đó:

- Dùng hash cho khóa, timestamp, tag và field type.
- So float bằng absolute/relative tolerance.
- Ghi số lượng mismatch và maximum absolute/relative error.
- Không làm tròn dữ liệu nguồn trước khi so nếu nghiệp vụ cần độ chính xác đầy đủ.

### 12.4. Không so file size để kết luận data completeness

Line protocol export, TSM và Parquet có compression/encoding khác nhau. File đích nhỏ hơn không nhất thiết mất dữ liệu; file lớn hơn cũng không chứng minh có nhiều point hơn. Dùng count, timestamp, values và query semantics thay cho kích thước file.

## 13. Quy trình kiểm chứng theo từng giai đoạn

### 13.1. Giai đoạn A — Baseline ở source

1. Ghi product/version, database/bucket/RP, schema và retention.
2. Chốt time range, watermark và tag filters.
3. Chạy count theo measurement, field và time window.
4. Lấy min/max timestamp, distinct series/tag values và các gap lớn.
5. Chạy business query suite và lưu output.
6. Export canonical sample hoặc full line protocol theo phạm vi được phép.
7. Lưu source manifest, query text, timestamp UTC và checksum.

### 13.2. Giai đoạn B — Import vào target

1. Áp mapping database/bucket, measurement/table, tags/fields và retention.
2. Ghi đúng timestamp precision; explicit precision khi dùng compatibility write API.
3. Import theo time range/batch có thể kiểm soát và tái chạy.
4. Ghi response code, rejected lines, partial write warnings và batch checksum.
5. Không chạy live cutover khi còn batch import chưa hoàn tất.

InfluxDB 3 có tùy chọn partial writes ở write API native; mặc định có thể ghi các dòng hợp lệ trong batch dù một số dòng lỗi. Khi cần xác nhận batch nguyên vẹn, chọn hành vi reject toàn batch nếu endpoint/phiên bản hỗ trợ, hoặc parse response và ghi rõ số dòng accepted/rejected. Không suy luận tất cả dòng đã ghi chỉ từ HTTP success.

### 13.3. Giai đoạn C — Count và timestamp comparison

1. Chạy cùng query range trên source và target.
2. So count theo measurement/table, field, series và time window.
3. So min/max timestamp và timestamp gap.
4. Lập danh sách key chỉ có ở source hoặc chỉ có ở target.
5. Drill-down vào từng time bucket có delta khác 0.
6. Phân biệt late data, retention expiry, duplicate merge và write reject.

### 13.4. Giai đoạn D — Value and query comparison

1. So sánh exact values cho integer, string và boolean.
2. So float bằng tolerance được phê duyệt.
3. So output của business query theo dimension/window key.
4. So missing/null/fill semantics.
5. So alert threshold và decision output.
6. Ghi rõ query nào đã được rewrite từ Flux sang SQL/InfluxQL và test nào chứng minh equivalence.

### 13.5. Giai đoạn E — Cutover và post-cutover

1. Chọn final watermark sau khi catch-up hoàn tất.
2. Tạm ngừng hoặc chuyển hướng writes theo cutover plan.
3. Chạy final count/value/query comparison cho khoảng delta cuối.
4. Chuyển client sang target và ghi thời điểm cutover.
5. Theo dõi ingest rate, rejected writes, freshness, query latency và business alerts.
6. Giữ source ở chế độ read-only/standby theo rollback window đã phê duyệt.
7. Chỉ kết thúc rollback window khi owner chấp nhận data integrity và ứng dụng.

## 14. Ví dụ báo cáo chênh lệch

Giả sử một ngày dữ liệu của measurement `cpu` được so theo host và giờ:

| Host | Bucket UTC | Source points | Target points | Delta | Kiểm tra tiếp |
|---|---|---:|---:|---:|---|
| gw-01 | 00:00 | 3.600 | 3.600 | 0 | Pass |
| gw-01 | 01:00 | 3.600 | 3.600 | 0 | Pass |
| gw-02 | 00:00 | 3.600 | 3.599 | -1 | Tìm timestamp thiếu |
| gw-02 | 01:00 | 3.600 | 3.600 | 0 | Pass |

Drill-down cho `gw-02` tại 00:00:

| Timestamp UTC | Source | Target | Kết luận |
|---|---|---|---|
| 00:12:10 | Có `usage_user=4.1` | Có | Pass |
| 00:12:20 | Có `usage_user=4.3` | Thiếu | Batch bị reject hoặc import gap |
| 00:12:30 | Có `usage_user=4.2` | Có | Pass |

Sau khi tìm thấy batch có một line lỗi type, sửa mapping/import và chạy lại chỉ time slice bị thiếu. Chạy lại count và sample query để đảm bảo không tạo duplicate hoặc overwrite ngoài dự kiến.

## 15. Tiêu chí PASS/FAIL và biên bản nghiệm thu

### 15.1. Ma trận tiêu chí

| Hạng mục | PASS khi | FAIL khi |
|---|---|---|
| Schema | Tất cả measurement/table, tag keys, field keys và types theo mapping | Thiếu key, type conflict hoặc đổi ý nghĩa chưa phê duyệt |
| Point count | Count theo từng series/time bucket khớp theo quy tắc đã thống nhất | Có delta chưa giải thích |
| Timestamp | Epoch ns và UTC instant khớp trong độ chính xác nguồn | Lệch precision, timezone hoặc gap chưa giải thích |
| Exact values | Integer/string/boolean khớp | Mismatch không có mapping |
| Float values | Sai số nằm trong tolerance do owner phê duyệt | Vượt tolerance hoặc không có tolerance |
| Duplicate | Duplicate/conflict đã được định lượng và giải quyết theo rule | Có overwrite conflict chưa xác định |
| Business queries | Output keys, windows, values và missing behavior tương đương | Query trả khác kết quả nghiệp vụ |
| Alerting | Threshold và trạng thái cảnh báo được xác nhận | False positive/negative do query semantics |
| Evidence | Manifest, query, output, checksum và người chạy có thể tái lập | Thiếu nguồn gốc hoặc thời điểm kiểm tra |

Không đặt một tỷ lệ completeness tùy ý cho mọi hệ thống. Với dữ liệu kiểm soát sản xuất, tài chính hoặc audit, yêu cầu có thể là exact completeness; với telemetry best-effort, service owner có thể phê duyệt ngưỡng khác nhưng phải ghi rõ.

### 15.2. Mẫu biên bản

~~~text
Migration ID:
Source product/version:
Target product/version:
Source database/bucket/RP:
Target database:
Measurement/table mapping:
Time range UTC:
Watermark:
Timestamp precision source/target:
Schema comparison:
Source point/field counts:
Target point/field counts:
Count deltas by series/window:
Timestamp mismatch count:
Exact-value mismatch count:
Float tolerance and mismatch count:
Duplicate/conflict report:
Business query suite result:
Rejected/partial write batches:
Unresolved differences:
Owner decision:
Evidence/checksum location:
Validated by / UTC time:
Cutover approval:
~~~

## 16. Bài thực hành: kiểm chứng migration từ v2 sang v3

**Bối cảnh:** bucket `factory` trên InfluxDB OSS 2.x chứa measurement `temperature`. Đích InfluxDB 3 có database `factory` và table `temperature`. Mỗi điểm có tag `device_id`, `site` và field `temp_c`, `status`.

### Bước 1 — Chọn time range

Chọn `[2026-11-01T00:00:00Z, 2026-11-02T00:00:00Z)` và xác nhận bucket chưa bị retention cắt dữ liệu trong khoảng này.

### Bước 2 — Lấy schema source

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "factory")
schema.tagKeys(bucket: "factory")
schema.fieldKeys(bucket: "factory")
~~~

Lưu kết quả và kiểm tra type/value profile của `temp_c` và `status`.

### Bước 3 — Lấy count source

~~~flux
from(bucket: "factory")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "temp_c"
    )
    |> group(columns: ["device_id", "site"])
    |> count()
~~~

Ghi số lượng theo từng device/site. Nếu muốn đếm `status`, chạy query riêng vì field có thể sparse khác `temp_c`.

### Bước 4 — Import line protocol

Xuất line protocol từ source bằng công cụ phù hợp với loại triển khai; giữ timestamp và ghi rõ precision. Khi ghi bằng v2-compatible endpoint trên InfluxDB 3, truyền precision tường minh. Không đưa token thật vào script/ticket.

### Bước 5 — Lấy schema target

~~~sql
SHOW TABLES;
SHOW COLUMNS FROM temperature;
~~~

Xác nhận `device_id` và `site` là tag columns kiểu string, `temp_c` và `status` có type đúng, và có cột `time`.

### Bước 6 — Count target

~~~sql
SELECT
    device_id,
    site,
    COUNT(*) AS point_rows,
    COUNT(temp_c) AS temp_values
FROM temperature
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY device_id, site
ORDER BY device_id, site;
~~~

Nếu SQL engine đếm null theo semantics của hàm đang dùng, thêm predicate `temp_c IS NOT NULL` khi muốn đếm field non-null. Đối chiếu cả `COUNT(*)` và field-specific count, không thay thế lẫn nhau.

### Bước 7 — So sample timestamp và value

Chọn một device ở mỗi site, lấy các row đầu/giữa/cuối và các giá trị cực trị. Chuẩn hóa timestamp về epoch ns; so `temp_c` theo tolerance đã phê duyệt và `status` exact.

### Bước 8 — Chạy business query

So sánh average temperature theo 15 phút và số lần vượt ngưỡng. Kiểm tra cùng window boundary, timezone, missing-window và alert threshold. Lưu output source/target và mismatch report.

### Bước 9 — Kết luận

Chỉ PASS khi count theo device/site/time window, timestamp, value, schema và business query đều đạt tiêu chí. Nếu có chênh lệch, phân loại là missing import, duplicate conflict, precision error, type conversion hay query semantic difference trước khi cutover.

## 17. Checklist kiểm chứng trước cutover

- [ ] Source/target product, version, edition và engine đã được ghi lại.
- [ ] Database/bucket/RP/table mapping được phê duyệt.
- [ ] Time range và watermark UTC thống nhất.
- [ ] Timestamp precision của từng batch được ghi rõ.
- [ ] Schema measurement/table, tag, field và type đã đối chiếu.
- [ ] Count theo measurement/table, series, field và time window đã khớp.
- [ ] Timestamp min/max, gaps và epoch outliers đã kiểm tra.
- [ ] Exact values và float tolerance đã được xác nhận.
- [ ] Duplicate/replay conflict đã được giải quyết.
- [ ] Query nghiệp vụ, dashboard và alert rule đã được kiểm thử.
- [ ] Partial/rejected writes đã được xử lý.
- [ ] Manifest, query output, checksum và biên bản có thể tái lập.
- [ ] Service owner phê duyệt cutover và rollback window.

## 18. Câu hỏi tự đánh giá

1. Vì sao COUNT(field) trong InfluxQL không phải lúc nào cũng bằng số point?  
   **Đáp án:** Nó đếm field values không null; point có thể chứa nhiều field hoặc field bị thiếu.

2. Vì sao phải so count theo host/time bucket thay vì chỉ so tổng database?  
   **Đáp án:** Mất điểm ở một series có thể bị bù bởi dữ liệu thừa ở series khác, làm tổng vẫn bằng nhau.

3. Tại sao timestamp giây ghi qua v2-compatible endpoint của InfluxDB 3 cần precision rõ ràng?  
   **Đáp án:** Compatibility endpoint mặc định nanosecond; nếu bỏ precision, giá trị giây có thể bị hiểu sai thành ns.

4. Flux count() đếm gì?  
   **Đáp án:** Số record trong mỗi input table; phải filter/group đúng để biết đang đếm field hay series nào.

5. Vì sao line protocol import thành công không chứng minh mọi giá trị duplicate được giữ nguyên?  
   **Đáp án:** InfluxDB 3 không đảm bảo deterministic overwrite khi cùng table/tag set/timestamp có field conflict.

6. Tại sao cần chuẩn hóa timestamp về UTC epoch ns?  
   **Đáp án:** Để so cùng instant bất kể timezone string hoặc precision hiển thị khác nhau.

7. Khi nào cần dùng float tolerance?  
   **Đáp án:** Khi so sánh số thực có thể khác do serialization/rounding; tolerance phải được nghiệp vụ phê duyệt.

8. Vì sao query business phải so cả window boundary và fill behavior?  
   **Đáp án:** Hai query có thể tính cùng giá trị trên các point nhưng trả khác cửa sổ rỗng hoặc timestamp của bucket.

9. Vì sao cần watermark khi nguồn vẫn đang ghi?  
   **Đáp án:** Để source và target so sánh cùng một tập dữ liệu ổn định, tách historical import và catch-up.

10. Khi nào migration được xem là sẵn sàng cutover?  
    **Đáp án:** Khi schema, count, timestamp, values, duplicate policy và business query đều đạt acceptance criteria, không còn mismatch chưa giải thích.

## 19. Tài liệu tham khảo chính thức

1. [Migrate from InfluxDB v1 or v2 to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/).
2. [InfluxDB 3 write APIs and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
3. [InfluxDB 3 line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
4. [InfluxDB 3 SQL basic queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
5. [InfluxDB 3 SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/).
6. [InfluxDB 3 InfluxQL COUNT](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/).
7. [InfluxDB 3 query API](https://docs.influxdata.com/influxdb3/core/api/query-data/).
8. [InfluxDB v1 line protocol and duplicate points](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
9. [InfluxDB v1 COUNT function](https://docs.influxdata.com/influxdb/v1/query_language/functions/).
10. [InfluxDB v1 schema exploration](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/).
11. [InfluxDB v1 InfluxQL query specification](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
12. [InfluxDB v1 influx_inspect export](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/).
13. [InfluxDB v2 line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
14. [InfluxDB v2 influxd inspect export-lp](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/export-lp/).
15. [Migrate InfluxDB v2 OSS data using line protocol](https://docs.influxdata.com/influxdb/v2/write-data/migrate-data/migrate-oss/).
16. [Flux count() function](https://docs.influxdata.com/flux/v0/stdlib/universe/count/).
17. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/).

**Nguyên tắc kết thúc:** Chỉ công nhận migration đạt yêu cầu khi số point/field value được đếm đúng nghĩa, timestamp biểu diễn cùng instant, giá trị giữ đúng type/đơn vị, duplicate đã được xử lý có chủ đích và các truy vấn nghiệp vụ cho kết quả tương đương trong tolerance được phê duyệt. Một HTTP success hoặc tổng COUNT khớp không đủ để kết luận dữ liệu đã được bảo toàn.
