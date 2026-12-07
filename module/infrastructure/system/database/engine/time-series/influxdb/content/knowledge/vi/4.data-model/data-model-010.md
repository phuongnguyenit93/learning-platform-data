# Schema-on-write, suy luận kiểu và xung đột kiểu dữ liệu

> **Chương:** Mô hình dữ liệu. **Phạm vi:** Thiết kế dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện trong InfluxDB, nhấn mạnh quá trình nhận kiểu dữ liệu khi ghi và cách phòng tránh lỗi kiểu. Lab dùng **InfluxDB OSS 1.8.x**, CLI `influx` và **InfluxQL**. Khi so sánh với InfluxDB 2.x và InfluxDB 3.x, bài nêu khác biệt theo thế hệ; không dùng lệnh quản trị 1.x cho các phiên bản khác.

## 1. Mục tiêu và vấn đề thực tế

Một cảm biến ban đầu gửi nhiệt độ `temperature_c=28.6`, sau khi cập nhật firmware lại gửi `temperature_c="28.6"`. Một agent đo mạng gửi `bytes_recv=9000i`, nhưng pipeline trung gian biến số đó thành `bytes_recv=9000`. Một nhóm triển khai event đặt cùng tên `status` làm **tag** ở bản cũ và **field** ở bản mới. Cả ba đều trông như thay đổi nhỏ, nhưng có thể làm bản ghi bị từ chối, tạo dữ liệu khó truy vấn hoặc dẫn đến kết quả thống kê sai.

Điểm cốt lõi: **InfluxDB có thể tạo schema khi dữ liệu được ghi mà không yêu cầu khai báo toàn bộ bảng trước, nhưng không có nghĩa mọi lần ghi với mọi kiểu đều hợp lệ.** Line protocol mang thông tin về measurement, tags, fields, timestamp và kiểu của từng field value. Sau khi dữ liệu đầu tiên được chấp nhận, những lần ghi sau phải tuân thủ các quy tắc nhất quán kiểu của engine.

Sau bài học, bạn có thể:

1. Giải thích **schema-on-write**, schema được hình thành khi nào, khác gì với việc chỉ suy ra schema lúc đọc (*schema-on-read*).
2. Phân tích cú pháp line protocol và xác định kiểu **float, integer, boolean, string, tag string và timestamp** mà InfluxDB suy luận từ một point.
3. Giải thích chính xác phạm vi **field type conflict trong InfluxDB OSS 1.x**, đặc biệt là tính nhất quán trong **measurement và shard**; phân biệt với schema bảng của InfluxDB 3.
4. Thực hành cố ý gây xung đột kiểu, xem thông báo lỗi, kiểm tra schema bằng InfluxQL, ghi lại point đã chuẩn hóa.
5. Thiết kế hợp đồng dữ liệu giữa ứng dụng, cảm biến/Telegraf và InfluxDB; ngăn drift, mất điểm, cardinality cao và nhầm đơn vị.

## 2. Schema-on-write là gì?

### 2.1. Schema không nhất thiết phải được khai báo trước

Trong cơ sở dữ liệu quan hệ thông thường, ta thường chạy `CREATE TABLE` và khai báo các cột cùng kiểu trước khi `INSERT`. Với InfluxDB, một ứng dụng có thể gửi **line protocol** đến nơi ingest; hệ thống xác định measurement/table, tags, fields và kiểu dữ liệu từ bản ghi nhận được, đồng thời tạo/cập nhật cấu trúc logic cần thiết theo quy tắc của phiên bản.

Ví dụ InfluxDB line protocol:

```text
sensor,device=thermo-01,site=hcm temperature_c=28.6,battery_pct=92i,online=true 1735689600000000000
```

Ở đây:

- `sensor`: **measurement**, đại diện một nhóm phép đo.
- `device=thermo-01` và `site=hcm`: **tags**; cả key và value được xem là chuỗi, dùng để chọn/nhóm series.
- `temperature_c=28.6`: **field** kiểu float.
- `battery_pct=92i`: **field** kiểu integer 64-bit trong InfluxDB 1.x.
- `online=true`: **field** kiểu boolean.
- `1735689600000000000`: **timestamp** Unix nanoseconds, tương ứng `2025-01-01T00:00:00Z`.

Tên measurement và field không cần được liệt kê trước trong một tập lệnh khai báo riêng cho lab 1.x. Khi ghi thành công, các tên và kiểu có thể được khám phá qua `SHOW MEASUREMENTS`, `SHOW FIELD KEYS`, `SHOW TAG KEYS`.

### 2.2. “Linh hoạt” không đồng nghĩa “không có schema”

Schema-on-write là một **hợp đồng tại thời điểm ghi**: kiểu và vai trò của dữ liệu được xác định từ bản ghi và có thể được kiểm tra trước khi ghi nhận. Điểm mới thường có thể **thêm field mới** mà không phải sửa định nghĩa measurement bằng DDL; nhưng việc **thay kiểu một field đang tồn tại** chịu ràng buộc.

```mermaid
flowchart TD
    A["Ứng dụng / cảm biến / Telegraf"] --> B["Tạo line protocol"]
    B --> C["Parse và xác định measurement, tags, fields, timestamp"]
    C --> D{"Hợp lệ về cú pháp, kiểu và schema hiện có?"}
    D -->|Có| E["Ghi point vào dữ liệu chuỗi thời gian"]
    E --> F["Truy vấn InfluxQL / Flux / SQL theo phiên bản"]
    D -->|Không| G["Báo lỗi ghi / reject một phần hoặc toàn bộ batch"]
    G --> H["Chuẩn hóa producer, sửa schema/field, retry có kiểm soát"]
```

**So sánh với schema-on-read:** Một kho file thô có thể lưu bytes trước, rồi diễn giải cột hoặc kiểu khi truy vấn. Trong InfluxDB, sự kiện **parse và kiểm tra kiểu xảy ra khi ingest**; đọc dữ liệu về sau không thể tùy ý giả định `"28.6"` là numeric chỉ vì chuỗi trông giống số. Cú pháp kiểu ở lớp truy vấn có thể hỗ trợ một số phép cast giới hạn, nhưng không thay thế hợp đồng schema ở lớp ghi.

Trong hệ thống thật vẫn nên chủ động duy trì một **schema contract** ở repository hoặc bộ mô tả pipeline: tên measurement, ý nghĩa metric, tags, fields, kiểu, đơn vị, điều kiện null, độ chính xác timestamp, nhịp gửi và phiên bản producer. InfluxDB không tự biết `temperature_c` phải tính bằng độ C hay `errors_total` là counter tích lũy.

### 2.3. Đơn vị và ngữ nghĩa không phải kiểu dữ liệu

| Giá trị | Kiểu có thể ghi | Ngữ nghĩa cần quy định ngoài parser |
|---|---|---|
| `temperature_c=28.6` | float | Nhiệt độ °C, một gauge |
| `requests_total=9000i` | integer | Counter tích lũy kể từ khi process khởi động |
| `requests_per_second=14.2` | float | Tốc độ dẫn xuất trên một cửa sổ cụ thể |
| `door_open=true` | boolean | Trạng thái đang mở, không nhất thiết là event |
| `release="v2.1.0"` | string | Phiên bản triển khai, không phải số thực |
| `status_code=503i` | integer | Mã trạng thái; không nên lấy trung bình |

Một tên field có kiểu ổn định vẫn có thể **đổi ngữ nghĩa** (ví dụ từ °C sang °F mà giữ `temperature_c`): InfluxDB có thể chấp nhận điểm nhưng kết quả học thuật và vận hành sai. Vì vậy **kiểu chính xác là điều kiện cần, không đủ** cho chất lượng dữ liệu.

## 3. Suy luận kiểu từ line protocol trong InfluxDB 1.x

Cú pháp giản lược:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Measurement, tag set và field set được tách nhau bằng các dấu cách **không được escape**. Dấu phẩy phân cách các tag hoặc field; timestamp là tùy chọn khi ingest (nếu bỏ, server dùng thời điểm nhận). Khi có timestamp, API v1 mặc định diễn giải thành **nanoseconds**, trừ khi `precision` chỉ định đơn vị khác.

### 3.1. Cùng số nhìn bằng mắt, có thể là hai kiểu khác nhau

| Field value trong line protocol 1.x | Kiểu thực sự | Giải thích |
|---|---|---|
| `28` | float | Số không có hậu tố `i` mặc định là float |
| `28.0` | float | Số thập phân float |
| `2.8e1` | float | Ký pháp khoa học |
| `28i` | integer | Hậu tố `i` bắt buộc cho integer có dấu 64-bit trong 1.x |
| `true` hoặc `false` | boolean | Không có nháy kép |
| `"true"` | string | Nội dung là chữ “true”, **không** phải boolean |
| `"28"` | string | Nội dung là chuỗi “28”, **không** phải số |
| `site=hcm` trong **tag set** | string | Giá trị tag luôn là chuỗi |
| `status=200` trong **field set** | float | Trông như mã trạng thái nguyên, nhưng parser hiểu float |
| `status=200i` trong **field set** | integer | Mã trạng thái lưu thành integer |

Ví dụ cùng tên field khác kiểu:

```text
machine,host=edge-01 cpu_percent=75 1735689600000000000
machine,host=edge-01 cpu_percent=75i 1735689660000000000
```

Point đầu khai báo `cpu_percent` là **float**; point sau khai báo là **integer**. Trên InfluxDB OSS 1.x, nếu hai timestamp thuộc cùng shard, lần ghi sau sẽ bị từ chối với lỗi **field type conflict**. Việc giá trị float đầu tiên bằng số nguyên về mặt toán học (`75.0`) không giúp parser tự chuyển kiểu.

### 3.2. Boolean, string và escape ký tự

```text
device_state,device=thermo-01 online=true,status="ok" 1735689600000000000
device_state,device=thermo-01 online="true",status="ok" 1735689660000000000
```

Lần đầu `online` là boolean, lần sau `online` là string. Cả hai có ý nghĩa khác nhau đối với query và có thể gây lỗi trong cùng shard.

Khi measurement/tag key/tag value/field key có dấu cách, dấu phẩy hoặc dấu bằng, các ký tự cần được escape đúng theo quy tắc line protocol. Ví dụ:

```text
device\ room,device=thermo-01,site=ho\ chi\ minh temperature_c=29.1,note="sensor calibrated" 1735689600000000000
```

Tên measurement ở ví dụ là `device room`; tag `site` có value `ho chi minh`; chuỗi field `note` được bao bằng nháy kép. **Đừng đặt nháy kép quanh tên measurement hoặc tag value để “ép kiểu chuỗi”**: cú pháp escape, parser của tag và dấu nháy kép dành cho *string field value* là ba việc khác nhau.

Một point phải có **ít nhất một field**. Các field có thể được bổ sung dần, và một point không cần chứa tất cả field từng thấy của measurement. Line protocol không hỗ trợ gửi một field value `null` theo kiểu SQL; với sensor không cung cấp mẫu, thông thường **bỏ field** hoặc gắn một trường trạng thái/quality riêng, thay vì gửi chuỗi `"null"` rồi mong phép tính số tự hiểu.

### 3.3. Timestamp cũng có “kiểu” ngầm: precision

`1735689600000000000` có 19 chữ số và được hiểu là Unix nanoseconds trong ví dụ. Nếu ứng dụng gửi `1735689600` (Unix seconds) nhưng **không** khai báo `precision=s` với HTTP API v1, InfluxDB mặc định coi con số là nanoseconds và point rơi vào khoảng **năm 1970**, hoặc bị từ chối bởi retention policy.

Đây là lỗi **đơn vị timestamp**, không phải lỗi field type. Nó có thể khiến `SELECT WHERE time >= now() - 1h` trả rỗng dù write thành công. Cần chuẩn hóa timezone UTC, precision, và đồng bộ đồng hồ producer. Nếu muốn lấy thời điểm server nhận, có thể bỏ timestamp, nhưng không thể coi đó là thời gian sự kiện thực tế đã xảy ra khi dữ liệu đến trễ.

## 4. Field type conflict trong InfluxDB OSS 1.x: phạm vi rất cụ thể

### 4.1. Quy tắc chính xác: measurement + field key + shard

Trong **InfluxDB OSS 1.x** (engine TSM), một field key trong cùng measurement không thể có hai kiểu khác nhau **trong cùng một shard**. Ví dụ:

```text
sensor,device=d-01 temperature_c=28.5 1735689600000000000
sensor,device=d-02 temperature_c=29i 1735689660000000000
```

Dù `device` khác nhau, cả hai đều viết field `temperature_c` thuộc measurement `sensor`. Với các timestamp cách nhau một phút nằm trong cùng shard, lần ghi thứ hai **xung đột** vì `28.5` là float còn `29i` là integer. Đặt thêm tag, đổi host hoặc tăng cardinality **không giải quyết** lỗi kiểu.

Điều kiện của quy tắc là **cùng shard**, không phải “vĩnh viễn cùng database”. Hai shard thuộc các khoảng thời gian khác nhau có thể chứa một field key cùng tên nhưng khác kiểu. Trường hợp này không làm thiết kế tốt hơn: truy vấn ngang shard trở nên khó dự đoán/khó xử lý, vì các nhóm điểm không đồng nhất kiểu. Không dựa vào việc qua ranh giới shard để thực hiện “migration” trong hệ thống sản xuất.

```mermaid
flowchart LR
    A["sensor.temperature_c"] --> B["Shard group A<br/>01/01/2025"]
    A --> C["Shard group B<br/>08/01/2025"]
    B --> D["float: 28.5, 29.1"]
    B --> E["integer 29i → xung đột"]
    C --> F["Có thể chứa kiểu khác trong 1.x"]
    F --> G["Nguy cơ truy vấn nhiều shard không đồng nhất"]
```

**Tag và field là hai vai trò khác nhau.** Tag value luôn là chuỗi và thường được index để lọc/nhóm series; field value có kiểu và dùng cho phép đo. Nên tránh đặt cùng tên key cho cả tag và field trong một measurement. Trong InfluxDB 1.x, key trùng tên có thể làm query trả tên cột bổ sung `_1` và phải chỉ rõ `::tag` / `::field`; trong InfluxDB 3 Core, tag và field chia sẻ tên cột trong bảng và va chạm vai trò có thể bị từ chối. Tách tên ngay từ thiết kế ít rủi ro hơn.

### 4.2. Những hiện tượng khác dễ bị nhầm là type conflict

| Hiện tượng | Cốt lõi | Cách phân biệt |
|---|---|---|
| `field type conflict` | Một field key đã có kiểu khác trong cùng shard | Error thường nêu measurement, field, kiểu nhận vào và kiểu hiện có |
| `unable to parse ...` | Line protocol sai cú pháp/escape/value | Kiểm tra dấu cách, dấu phẩy, nháy và ký tự đặc biệt |
| Không nhìn thấy điểm dù write thành công | Timestamp sai precision hoặc sai database/RP | Xem HTTP response, RP mặc định và lọc thời gian |
| `partial write` | Một số point trong batch bị từ chối | Phải kiểm tra response và lượng point bị drop, đừng giả định cả batch thành công |
| Giá trị bị ghi đè hoặc trộn field | **Trùng measurement + tag set + timestamp** | InfluxDB 1.x hợp nhất field set, field trùng key nhận giá trị mới |
| Query ra null hoặc thiếu điểm cũ | Field không tồn tại tại thời điểm đó hoặc lọc kiểu khi query nhiều shard | Kiểm tra `SHOW FIELD KEYS`, điều kiện thời gian và loại dữ liệu |
| Cardinality cao, ingest chậm | Tag có quá nhiều value duy nhất | Kiểm tra thiết kế tags, không phải lỗi field type |

**Trùng point không phải type conflict:** Trong InfluxDB 1.x, nếu ghi cùng measurement, tập tag và timestamp, các field được hợp nhất; field trùng tên có giá trị từ lần ghi mới. Điều này không tự biến string thành float hoặc bypass ràng buộc kiểu. Ví dụ `event_id` là **field** không bảo đảm mỗi event tạo point mới khi timestamp và tag set trùng nhau.

### 4.3. Kiểm tra schema hiện hữu trong InfluxQL

Với InfluxDB 1.x, dùng:

```sql
SHOW MEASUREMENTS ON "schema_lab"
SHOW FIELD KEYS ON "schema_lab" FROM "sensor"
SHOW TAG KEYS ON "schema_lab" FROM "sensor"
SHOW SERIES ON "schema_lab" FROM "sensor" LIMIT 10
SHOW SHARDS
```

`SHOW FIELD KEYS` cung cấp kiểu dữ liệu đã có của field. Với measurement chứa cùng field key nhưng các kiểu khác nhau **ở những shard khác nhau**, kết quả có thể hiển thị nhiều dòng kiểu cho cùng field. Không hiểu sai `SHOW FIELD KEYS` là một ràng buộc kiểu thống nhất cho toàn bộ lịch sử database.

Khi một field có kiểu khác nhau ở các shard, truy vấn `SELECT *` thông thường có quy tắc ưu tiên/ép kiểu và **có thể không trả mọi giá trị** như người học mong đợi. InfluxQL 1.x hỗ trợ dạng `"field"::float`, `"field"::integer`, `"field"::string` hoặc `"field"::boolean` để lựa chọn giá trị kiểu xác định; phép **cast trực tiếp thực sự được hỗ trợ giữa float và integer**, không phải ép mọi string thành số. Dùng cast trong `SELECT` **không đổi kiểu điểm đã lưu**.

## 5. Lab có kiểm soát: ghi thành công, gây lỗi, khắc phục

**Phạm vi lab:** InfluxDB OSS **1.8.x** chạy tại `http://localhost:8086`, CLI `influx` **v1.x** đã cài và có quyền tạo database. Các câu lệnh InfluxQL dưới đây dành cho CLI v1.x, nhập **mỗi câu lệnh trên một dòng** (không dán các dòng chú thích vào CLI nếu client không hỗ trợ). Không chạy các ví dụ vào database đang được dùng cho vận hành.

Để ví dụ chạy được cả sau năm 2025, ta dùng timestamp cố định của `2025-01-01` và retention policy **`DURATION INF`**; không dùng RP ngắn như 7 ngày vì điểm lịch sử có thể đã hết hạn. Tất cả các mẫu trong lab chỉ cách nhau vài phút, nên mặc định nằm trong **cùng shard**.

### 5.1. Tạo database và RP riêng

Từ shell hệ điều hành:

```bash
influx -precision rfc3339
```

Trong CLI:

```sql
CREATE DATABASE "schema_lab"
USE "schema_lab"
CREATE RETENTION POLICY "lab_infinite" ON "schema_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "schema_lab"
```

Kết quả mong đợi: `lab_infinite` có `default=true` và duration vô hạn; RP `autogen` có thể cũng tồn tại tùy cấu hình. Trong InfluxDB OSS 1.x một nút, `REPLICATION 1` không tạo HA.

### 5.2. Ghi bộ dữ liệu hợp lệ: tự hình thành schema

Chạy tuần tự:

```sql
INSERT sensor,device=d-01,site=hcm temperature_c=28.5,battery_pct=90i,online=true 1735689600000000000
INSERT sensor,device=d-01,site=hcm temperature_c=29.1,battery_pct=89i,online=true 1735689660000000000
INSERT sensor,device=d-02,site=hcm temperature_c=27.0,battery_pct=95i,online=false 1735689720000000000
INSERT sensor,device=d-02,site=hcm temperature_c=27.6,battery_pct=94i,online=true 1735689780000000000
```

Tất cả đều có `temperature_c` float, `battery_pct` integer, `online` boolean. Tags `device`, `site` là chuỗi, dù trong các ví dụ khác tag có thể trông như số.

Kiểm tra schema và điểm:

```sql
SHOW FIELD KEYS FROM "sensor"
SHOW TAG KEYS FROM "sensor"
SELECT "temperature_c", "battery_pct", "online" FROM "lab_infinite"."sensor" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' ORDER BY time ASC
```

Kỳ vọng `SHOW FIELD KEYS` báo `temperature_c : float`, `battery_pct : integer`, `online : boolean`; `SHOW TAG KEYS` liệt kê `device` và `site`. Truy vấn `SELECT` trả các mẫu lịch sử đã ghi. Nếu query trả rỗng, hãy kiểm tra database được `USE`, RP và dải timestamp trước khi kết luận write lỗi.

### 5.3. Cố tình gây `field type conflict`

**Chỉ trong database lab**, chạy:

```sql
INSERT sensor,device=d-03,site=hcm temperature_c=30i 1735689840000000000
```

Point mới dùng `30i` → integer nhưng field `temperature_c` trong `sensor` đã là float. Trên 1.8.x với cùng shard, kết quả dự kiến là lỗi tương tự:

```text
ERR: {"error":"partial write: field type conflict: input field \"temperature_c\" on measurement \"sensor\" is type int64, already exists as type float ..."}
```

Đây là **minh họa dạng thông báo**, không phải chuỗi lỗi phải khớp từng ký tự: CLI/API và bản vá có thể diễn đạt khác, có thêm `dropped=N`. Lần ghi sai **không tự chuyển integer thành float**; thay `device=d-03` vẫn không giải quyết.

Kiểm tra rằng điểm lỗi không xuất hiện:

```sql
SELECT "temperature_c" FROM "lab_infinite"."sensor" WHERE "device" = 'd-03' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:10:00Z'
```

### 5.4. Sửa producer: ghi đúng kiểu

Thay `30i` bằng `30.0` ở cùng timestamp:

```sql
INSERT sensor,device=d-03,site=hcm temperature_c=30.0 1735689840000000000
```

Lúc này kiểu field khớp. Thêm **field mới** `firmware` kiểu string và `signal_dbm` kiểu integer:

```sql
INSERT sensor,device=d-01,site=hcm temperature_c=29.4,signal_dbm=-67i,firmware="2.1.0" 1735689900000000000
```

Đây là ví dụ schema tiến hóa bằng **thêm field**; các point cũ không có `signal_dbm` hoặc `firmware`, nên khi đọc toàn bộ khoảng có thể có ô null/không có giá trị ở các hàng lịch sử. Không nên coi các hàng đó mặc nhiên có `signal_dbm=0`.

```sql
SHOW FIELD KEYS FROM "sensor"
SELECT "temperature_c", "signal_dbm", "firmware" FROM "lab_infinite"."sensor" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:06:00Z'
```

Kỳ vọng `firmware : string`, `signal_dbm : integer`, `temperature_c : float`. Nếu một nhà sản xuất cảm biến xuất `temperature_c="30.0"`, vẫn phải sửa **đầu phát/transform** thành `temperature_c=30.0` trước khi retry, thay vì hy vọng cơ sở dữ liệu tự suy luận từ chữ số nằm trong dấu nháy.

### 5.5. Xác nhận qua HTTP API v1

Từ **shell Bash**, gửi một point đúng kiểu đến RP cụ thể:

```bash
curl -i -XPOST 'http://localhost:8086/write?db=schema_lab&rp=lab_infinite' \
  --data-binary 'sensor,device=d-04,site=hcm temperature_c=26.7,battery_pct=88i 1735689960000000000'
```

Với InfluxDB 1.x không bật xác thực trong lab, write thành công thường trả HTTP **204 No Content**. Trên hệ thống có authentication, cần cơ chế xác thực phù hợp; không gửi password/token dạng plaintext vào file log.

Sau đó thử **một** point sai kiểu qua API để kiểm tra status/body của lỗi (không gộp với dữ liệu hợp lệ trong cùng batch):

```bash
curl -i -XPOST 'http://localhost:8086/write?db=schema_lab&rp=lab_infinite' \
  --data-binary 'sensor,device=d-05,site=hcm temperature_c="26.7" 1735690020000000000'
```

Đây là string chứ không phải float, vì vậy kỳ vọng **HTTP 400** với thông tin xung đột kiểu (phần văn bản cụ thể thay đổi theo bản phát hành). Tách request cho phép xác minh dễ hơn. Trong batch nhiều dòng, một lỗi có thể dẫn đến `partial write`: không được mặc nhiên retry nguyên batch vô hạn vì có thể đã có một phần point được ghi.

### 5.6. Đối chiếu InfluxQL đúng và sai ý nghĩa

```sql
SELECT MEAN("temperature_c") AS "avg_temp" FROM "lab_infinite"."sensor" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:07:00Z' GROUP BY "device"
SELECT LAST("firmware") FROM "lab_infinite"."sensor" WHERE "device" = 'd-01' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:07:00Z'
```

`MEAN("temperature_c")` có ý nghĩa vì field là nhiệt độ dạng float. `firmware` là string, nên dùng `LAST` để tìm bản gần nhất trong khoảng, không dùng `MEAN("firmware")` hay ép firmware thành float. Với `battery_pct` là integer, có thể tính `MEAN` (kết quả là trung bình số), nhưng việc chọn **đơn vị và ý nghĩa aggregate** vẫn do người thiết kế quyết định.

## 6. Khác biệt giữa các thế hệ InfluxDB

Phải đọc chính xác **sản phẩm và phiên bản đang triển khai** trước khi viết script quản trị và xử lý lỗi schema.

| Tiêu chí | InfluxDB OSS 1.x (lab) | InfluxDB 2.x dùng TSM | InfluxDB 3 Core |
|---|---|---|---|
| Tổ chức | Database + retention policy + measurement | Organization + bucket + measurement | Database + table/measurement, schema bảng được tạo khi ghi |
| Ghi dữ liệu | Line protocol qua `/write`; CLI v1 `INSERT` | Line protocol qua `/api/v2/write` hoặc client phù hợp | Line protocol và các API/CLI được tài liệu 3.x hỗ trợ |
| Nhóm kiểu thường gặp | Float, signed integer, boolean, string | Float, integer, unsigned integer, boolean, string (theo khả năng line protocol 2.x) | Cột tag/field với kiểu và ràng buộc schema của 3.x |
| Ràng buộc schema cần nhớ | Field type nhất quán trong **một measurement/shard**; có thể khác giữa shard | Vẫn phải xử lý schema/field type conflict khi viết vào bucket/series; kiểm tra quy tắc cụ thể của bản 2.x | Lần ghi đầu tạo schema table; ghi sau được kiểm tra theo **kiểu cột/role** đã có |
| Truy vấn khuyến nghị | InfluxQL | Flux/InfluxQL tùy API, tính năng, bản triển khai | SQL/InfluxQL theo khả năng của phiên bản/sản phẩm 3.x |
| Điều không thể giả định | `SELECT` có thể tự sửa mọi xung đột qua shard | Copy nguyên lệnh RP/CLI 1.x sang bucket 2.x | Giữ quy tắc “khác shard vẫn được” của TSM 1.x |

### 6.1. InfluxDB 1.x: type conflict theo shard

Trong cùng một measurement/shard, đổi `value=3.2` (float) sang `value=3i` (integer) là lỗi. Một shard khác có thể chấp nhận kiểu mới, tạo dữ liệu lịch sử hỗn hợp. Đây là **đặc thù engine TSM 1.x** cần chú ý khi đọc data cũ và khi xử lý lỗi; không nên xem đó là cơ chế migration.

### 6.2. InfluxDB 2.x: bucket và kiểm tra kiểu lúc ghi

InfluxDB 2.x tiếp tục nhận line protocol và kiểm tra kiểu; môi trường dùng TSM cũng có các ràng buộc kiểu cần tuân thủ khi ghi vào bucket. Tuy nhiên, cấu hình retention/bucket, tổ chức, endpoint, xác thực và ngôn ngữ truy vấn **khác lab 1.x**. Hãy kiểm tra tài liệu của bản 2.x đang dùng thay vì mang nguyên `CREATE RETENTION POLICY` hoặc `INSERT` của CLI v1 sang. Trên 2.x, line protocol cũng có thể có **unsigned integer** (hậu tố `u`), nên không lấy danh sách kiểu của lab 1.x làm danh sách kiểu đầy đủ cho mọi phiên bản.

### 6.3. InfluxDB 3: schema của bảng được tạo từ lần ghi đầu tiên

Tài liệu **InfluxDB 3 Core** gọi đây là mô hình schema-on-write: lần ghi đầu có thể tự hình thành database, table và schema; các lần ghi tiếp theo được **kiểm tra theo schema đã có**, và có thể thêm cột tag/field mới khi hợp lệ. Cột đã xác lập kiểu không phải nơi để đẩy giá trị string rồi tự biến nó thành float. InfluxDB 3 cũng tránh việc dùng cùng một tên cho tag và field của một bảng vì **xung đột cột**.

Trong InfluxDB 3, không giả định rằng một field cùng tên có thể đổi kiểu chỉ vì timestamp nằm ở phân vùng thời gian khác. Cơ chế kiểm tra là schema bảng/cột của phiên bản 3.x, khác quy tắc field type theo shard của OSS 1.x. Cú pháp API, xác thực, cách tạo database và giới hạn số cột của 3.x phải tra cứu theo bản Core/Enterprise/Cloud cụ thể.

**Giá trị học được xuyên thế hệ:** Dù engine thay đổi, việc khai báo **kiểu và đơn vị ổn định ngay từ producer** vẫn có tác dụng lớn nhất để giảm rejected writes, dashboard sai và khó khăn khi nâng cấp.

## 7. Phòng tránh lỗi từ phía ứng dụng, cảm biến và Telegraf

### 7.1. Thiết lập schema contract trước khi triển khai

Một hợp đồng ví dụ cho measurement `sensor`:

| Thành phần | Tên | Kiểu/giá trị | Quy tắc |
|---|---|---|---|
| Measurement | `sensor` | String identifier | Một kiểu thiết bị/nhóm metric thống nhất |
| Tag | `device` | Chuỗi định danh thiết bị | Bắt buộc, tập thiết bị hữu hạn/kiểm soát |
| Tag | `site` | Chuỗi địa điểm | Chuẩn hóa `hcm`, `hn`, không dùng giá trị tùy ý |
| Field | `temperature_c` | Float | Độ C; reject hoặc đánh dấu missing nếu sensor không đọc được |
| Field | `battery_pct` | Integer | 0–100; chuẩn hóa từ JSON; dùng `i` khi ghi line protocol 1.x |
| Field | `online` | Boolean | `true`/`false`, không gửi `"true"` |
| Field | `firmware` | String | Ví dụ `"2.1.0"`; không biến thành float |
| Timestamp | `time` | Unix ns hoặc API precision khai báo | UTC và đồng hồ đồng bộ |

Đi cùng schema contract nên có **versioned producer mapping**, ví dụ `firmware_v2` hoặc `temperature_f` nếu thực sự thay ngữ nghĩa/đơn vị. Dùng field mới khi đổi loại dữ liệu có chủ ý; nếu đổi tên field trong nhiều dịch vụ, chuẩn bị giai đoạn chuyển tiếp và cập nhật dashboard, cảnh báo, CQ/downsampling.

### 7.2. Chuẩn hóa trước khi encode line protocol

Giả sử ứng dụng nhận JSON:

```json
{
  "device": "d-07",
  "site": "hcm",
  "temperature_c": "29.4",
  "battery_pct": 87.0,
  "online": "true"
}
```

JSON này có **string cho nhiệt độ**, **number cho pin** và **string cho trạng thái**. Nếu ứng dụng chuyển một cách máy móc sang line protocol, schema có thể đổi thành `temperature_c="29.4"` hoặc `online="true"`. Cần kiểm tra trước:

1. Parse `temperature_c` thành **số hữu hạn**, kiểm tra phạm vi hợp lý, encode thành `29.4` (float).
2. Kiểm tra `battery_pct` là số nguyên trong [0,100], encode thành `87i` (integer v1.x); không cắt `87.9` thành 87 khi chưa có quy tắc làm tròn.
3. Chuyển chuỗi trạng thái đã được whitelist (`"true"`, `"false"`) thành boolean thực `true/false`; với chuỗi không hợp lệ, từ chối hoặc chuyển vào lỗi ingest.
4. Chuẩn hóa tags `device`, `site` và timestamp theo định dạng mong muốn.

Point chuẩn hóa:

```text
sensor,device=d-07,site=hcm temperature_c=29.4,battery_pct=87i,online=true 1735690080000000000
```

Với cảm biến chưa có một trường, **đừng tự bịa 0**: bỏ field đó, báo quality riêng hoặc đưa bản ghi lỗi vào dead-letter queue theo chính sách pipeline. Một dòng line protocol vẫn phải có ít nhất một field để hợp lệ.

### 7.3. Telegraf: không để dữ liệu đổi kiểu theo nguồn

Telegraf đọc CPU/mạng/cảm biến từ các input plugin, chạy processor nếu cấu hình, sau đó gửi tới output. Trên InfluxDB 1.x, output tương ứng là `outputs.influxdb`, chẳng hạn:

```toml
[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "schema_lab"
  retention_policy = "lab_infinite"
```

Đây là **đoạn cấu hình output** để minh họa đích ghi, không phải cấu hình Telegraf đầy đủ cho việc thu thập: còn cần ít nhất một input plugin. Chỉ dùng `schema_lab`/RP vô hạn trong môi trường lab. Trong môi trường thực tế, chọn RP hữu hạn và bật xác thực/TLS phù hợp.

Nếu parser đầu vào (JSON, CSV, MQTT, Modbus, v.v.) cung cấp kiểu không đúng, hãy chuẩn hóa ở **input parser/processor** trước output. Telegraf có các processor xử lý/chuyển đổi kiểu theo phiên bản plugin, nhưng cú pháp option cần kiểm tra theo đúng bản Telegraf đã cài. Tránh “sửa” kiểu bằng thay đổi query trong dashboard: lỗi type conflict xảy ra **trước khi query**.

### 7.4. Quan sát lỗi và không mất dữ liệu âm thầm

Các phép kiểm soát nên có:

- **Count/success/error của write**: tách lỗi parsing, schema conflict, permission, retention và overload; cảnh báo khi lượng point bị drop tăng.
- **Log ngắn có cấu trúc**: measurement, field name, expected type, received type, producer version, thời điểm; không ghi toàn bộ payload nhạy cảm.
- **Data quality metrics**: tỉ lệ missing, stale timestamp, lượng điểm/giây, độ lệch đồng hồ, field types bất thường và số series/cardinality.
- **Batch failure handling**: đọc **response body** chứ không chỉ status chung; có chính sách retry cho lỗi tạm thời và **dead-letter/quarantine** cho lỗi kiểu cố định. Retry cùng dữ liệu sai kiểu sẽ tiếp tục lỗi; đừng để retry storm.
- **Schema review trong CI/CD của producer**: chạy các fixture line protocol mẫu và kiểm tra type/unit, kiểm tra field rename, validate các trường hợp số nguyên, số thực, chuỗi numeric và missing.

### 7.5. Cardinality, retention và downsampling liên quan thế nào?

Type conflict không phải tác động hiệu năng duy nhất của schema kém. Một field có tên động như `temperature_device_12345` tạo ra vô số field keys; một tag `request_id` gần như duy nhất tạo nhiều series. Hãy dùng **measurement/field có tên ổn định** và tag có số giá trị hợp lý. Đồng thời, chọn retention và rollup theo ngữ nghĩa (gauge/counter/event), không chỉ theo kiểu field:

- Gauge nhiệt độ: có thể downsample bằng min/max/mean nhưng phải xét đỉnh và khoảng lấy mẫu.
- Counter tích lũy: nên tính delta/rate có xử lý reset trước khi lưu rollup; lấy `MEAN` của counter tích lũy không tạo throughput.
- Event: số lần xảy ra có thể đếm theo cửa sổ, nhưng tổng hợp không thay thế được payload/thứ tự event nếu cần truy vết.

Khi đổi loại dữ liệu một field từ string sang number, **retention không tự sửa các điểm cũ**, và CQ/downsampling đọc dữ liệu hỗn hợp có thể lỗi hoặc mất giá trị. Cần migration có kế hoạch.

## 8. Quy trình xử lý field type conflict trong sản xuất

Khi báo lỗi ghi, hãy xử lý theo thứ tự:

1. **Xác nhận phiên bản InfluxDB**, endpoint/API, database/bucket, RP và measurement; không suy ra quy tắc 3.x từ lỗi 1.x.
2. **Lưu thông tin lỗi vừa đủ**: field key, observed type, expected type, timestamp và producer. Kiểm tra đồng hồ/precision trước khi suy rằng dữ liệu nằm đúng shard/cửa sổ.
3. **Đọc schema hiện hữu** với công cụ của phiên bản (InfluxQL 1.x: `SHOW FIELD KEYS`, `SHOW TAG KEYS`; InfluxDB 3: metadata/schema SQL hoặc API phù hợp).
4. **So sánh payload thực tế** từ nguồn, SDK, parser, transform và Telegraf: `42` (float trong line protocol 1.x), `42i` (int), `"42"` (string) là ba biểu thức khác nhau.
5. **Chọn sửa ở producer/ingest** nếu sai chuyển đổi; bổ sung kiểm thử hợp đồng. Với dữ liệu **đổi ý nghĩa thật**, tạo field/measurement mới và lập kế hoạch chỉnh query.
6. **Cách ly bản ghi lỗi** để có thể replay sau khi sửa, có giới hạn retry; xác nhận phần batch đã ghi thành công trước khi replay và cân nhắc logic duplicate point.
7. **Xác minh readback bằng query**: kiểu đúng, timestamp đúng, những mẫu lỗi đã được nạp lại, không có biến động cardinality/retention bất thường.

### 8.1. Khi nào phải migration dữ liệu?

Một số ví dụ:

| Tình huống | Xử lý đề xuất | Tránh |
|---|---|---|
| Producer mới vô tình gửi `"29.1"` thay vì `29.1` | Sửa parse/encode, replay những point bị từ chối | Đổi field nhiệt độ sang string để “qua lỗi” |
| Đổi đơn vị °C sang °F có chủ đích | Giữ `temperature_c` và chuyển °F → °C trước khi ghi, hoặc đặt field `temperature_f` mới | Cùng tên field nhưng đơn vị đổi âm thầm |
| Dữ liệu lịch sử 1.x đã có string và float trên nhiều shard | Phân đoạn theo thời gian/kiểu; chuyển đổi sang measurement/field mới với công cụ backfill đã kiểm thử | Giả định `SELECT *` bao phủ đủ mọi kiểu |
| Muốn lưu `status_code` số mà dữ liệu cũ là `"500"` | Chuẩn hóa ở ingest; nếu cần lịch sử sạch, tạo field `status_code_int` và migration riêng | Trông chờ InfluxQL tự cast string thành integer |
| Đổi tag `device` thành field để giảm cardinality | Thiết kế measurement mới, cập nhật query và luồng ghi | Đổi vai trò cùng tên trong cùng bảng/schema đang dùng |

Migrate lớn cần cân nhắc backup, thời gian lưu, áp lực I/O, điểm trùng timestamp, idempotency, và khả năng rollback. Trong InfluxDB 1.x, một cách làm thường là query lịch sử theo khoảng nhỏ và ghi vào **field hoặc measurement mới** với kiểu đích; việc ép kiểu ở `SELECT` chỉ hỗ trợ số float/integer, không xử lý mọi biến thể string. Đừng dùng `DROP MEASUREMENT`, `DROP DATABASE` hoặc `DROP RETENTION POLICY` để “sửa” lỗi schema trừ khi chủ động chấp nhận xóa dữ liệu và đã có quy trình khôi phục.

## 9. Bài tập củng cố

### Bài 1 — Dự đoán kiểu

Phân loại field, tag và kiểu của:

```text
api,service=checkout,site=1 latency_ms=14.0,error_count=3i,ready=true,release="2.1.0" 1735689600000000000
```

**Đáp án:** Measurement `api`; tags `service` và `site`, cả hai value đều string (`site=1` là chuỗi `"1"`); `latency_ms` float, `error_count` integer, `ready` boolean, `release` string; timestamp nanoseconds. `release="2.1.0"` có dấu chấm giống phiên bản phần mềm, **không phải số**.

### Bài 2 — Xác định vì sao xung đột

Một measurement `metrics` trong InfluxDB OSS 1.x đã chứa:

```text
metrics,host=a memory_used=1048576i 1735689600000000000
```

Producer khác gửi:

```text
metrics,host=b memory_used=1048576 1735689660000000000
```

**Câu hỏi:** Có xung đột không nếu các timestamp nằm cùng shard? Đổi host có giúp được không?

**Lời giải:** Có. `1048576i` là integer; `1048576` không có hậu tố là float trong line protocol 1.x. Tên field `memory_used` trong cùng measurement/shard phải nhất quán kiểu; đổi tag `host` không tránh được conflict. Sửa producer thứ hai thành `memory_used=1048576i` nếu contract yêu cầu integer.

### Bài 3 — Một thay đổi tương thích

Lab `schema_lab.sensor` đã có `temperature_c` float, `battery_pct` integer. Bạn muốn thêm trạng thái sóng Wi-Fi `rssi_dbm` là số nguyên −68 và vị trí trong site. Viết line protocol một point hợp lệ lúc `2025-01-01T00:06:00Z`.

**Lời giải tham khảo:**

```text
sensor,device=d-06,site=hcm rssi_dbm=-68i,temperature_c=28.0 1735689960000000000
```

Đây là một điểm hợp lệ về kiểu trong lab: field `rssi_dbm` mới được phép thêm, field `temperature_c` giữ kiểu float, tags ổn định. Nếu cần thêm `room` làm tag, hãy phân tích số lượng giá trị khả dĩ và thống nhất tên/giá trị phòng trước khi rollout.

### Bài 4 — Sửa một bug ở pipeline

Một MQTT sensor gửi JSON:

```json
{"device":"thermo-99","temperature_c":"31.2","battery_pct":77.0,"online":"false"}
```

SDK cũ đã ghi `temperature_c` float, `battery_pct` integer, `online` boolean vào InfluxDB 1.x. Hãy đề xuất chuyển đổi trước khi ghi và một trường hợp cần quarantine.

**Đáp án gợi ý:** Parse `"31.2"` thành float 31.2; kiểm tra pin là số nguyên rồi ghi `77i`; đổi chuỗi `"false"` theo whitelist thành boolean `false`; giữ `device` làm tag. Nếu sensor gửi `"31,2 độ"` không đạt quy tắc số/đơn vị, đưa vào quarantine hoặc báo lỗi nguồn, không ép thành 0 và không ghi chuỗi đó vào `temperature_c`.

### Bài 5 — Phân biệt lỗi kiểu với lỗi timestamp

Ứng dụng ghi `sensor,device=d-08 temperature_c=27.1 1735689600` vào `/write` của 1.x mà không có `precision=s`. Truy vấn dữ liệu ngày `2025-01-01` không ra gì. Có thể do đâu?

**Đáp án:** `temperature_c` vẫn là float hợp lệ; vấn đề là `1735689600` được diễn giải là nanoseconds, tức thời điểm gần epoch 1970. Nếu server chấp nhận, point sẽ ở thời gian sai; nếu policy có giới hạn, write có thể bị từ chối. Sử dụng timestamp nanoseconds `1735689600000000000` hoặc HTTP API có `precision=s`.

## 10. Tóm lược và tài liệu chính thức

- **Schema-on-write:** schema được hình thành/kiểm tra **khi ghi dữ liệu**. Không cần khai báo mọi field trước không có nghĩa là được đổi kiểu hoặc ngữ nghĩa tùy ý.
- **Suy luận kiểu 1.x:** số `12` và `12.0` là float; `12i` là integer; `true` là boolean; `"true"` và `"12"` là string; tag value luôn là chuỗi.
- **Field type conflict 1.x:** kiểu của field key phải nhất quán trong một measurement/shard; khác shard có thể khác kiểu nhưng là dữ liệu lịch sử khó vận hành. Đổi tag value không giải quyết.
- **InfluxDB 3:** kiểm tra kiểu và vai trò theo schema cột/bảng đã hình thành; không mặc định áp dụng quy tắc shard của 1.x.
- **Thiết kế đáng tin cậy:** ổn định tên field, kiểu và đơn vị; chuẩn hóa ở nguồn, quan sát rejected writes, kiểm thử schema contract và quản lý migration có kế hoạch.

Nguồn chính thức để tra cứu theo phiên bản:

1. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — field types, escape, timestamp, field type conflict và duplicate points.
2. [InfluxDB OSS 1.x — Explore your schema](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SHOW FIELD KEYS`, `SHOW TAG KEYS`, field types qua shard.
3. [InfluxDB OSS 1.x — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — `SELECT`, selector kiểu `::float`/`::integer`, phép cast số.
4. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — sửa field type, khác biệt kiểu qua shard và tác động tới truy vấn.
5. [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) và [Manage database](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `/write`, lỗi ghi, `DURATION INF`.
6. [InfluxDB OSS 2.x — Troubleshoot data writes](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — lỗi schema, parsing, retention và rejected points trên v2.
7. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/get-started/write/) và [Schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — schema-on-write tạo bảng, kiểm tra cột, va chạm tag/field.
8. [Telegraf plugin documentation](https://docs.influxdata.com/telegraf/v1/plugins/) — kiểm tra parser, processor và output theo bản Telegraf đang chạy.
