# Tạo bộ dữ liệu mẫu có kết quả mong đợi được tính độc lập

> **Chương:** Kiểm thử hệ thống  
> **Phạm vi:** Thiết kế bộ dữ liệu kiểm thử nhỏ, cố định và tái lập cho InfluxDB; tính kết quả kỳ vọng bằng một oracle độc lập với database; dùng cùng fixture để kiểm tra write, query, timestamp, aggregation và trường hợp biên trên InfluxDB v1, v2 và v3.

## 1. Vì sao cần expected result độc lập

Một bài test chỉ chạy query trên InfluxDB rồi so kết quả với query khác trên chính InfluxDB có thể bỏ sót lỗi chung. Nếu timestamp bị ghi sai, hai query vẫn có thể trả cùng một kết quả sai. Nếu công thức aggregate bị viết sai ở cả query production và query test, test vẫn xanh dù nghiệp vụ sai.

**Expected result độc lập** là kết quả được tính từ fixture gốc bằng phương pháp không phụ thuộc engine đang kiểm thử. Quy trình đúng là:

1. Định nghĩa đầu vào có timestamp và giá trị cố định.
2. Tính count, sum, average, min, max và phân bố từ chính đầu vào.
3. Ghi lại expected output trước khi nạp dữ liệu.
4. Chạy query trên InfluxDB rồi so với expected output đã chốt.

Không lấy output database làm expected rồi dùng chính nó để xác nhận database. Làm vậy chỉ kiểm tra tính nhất quán nội bộ, không kiểm tra đúng sai.

## 2. Mục tiêu của golden fixture

Một fixture tốt cần có các đặc điểm:

- **Nhỏ:** đủ ít dòng để người kiểm thử có thể tính tay.
- **Cố định:** không dùng `now()`, random value hoặc timestamp sinh theo thời gian chạy.
- **Đủ tình huống:** nhiều tag set, nhiều field, field vắng mặt, số âm, zero, giá trị biên và timestamp sát ranh giới.
- **Tính được độc lập:** oracle không gọi InfluxDB hoặc query đang được kiểm thử.
- **Có phiên bản:** thay đổi fixture hoặc expected result phải tạo revision mới.
- **Có phạm vi:** nêu database/bucket, measurement/table, time range, precision và mapping.
- **Tái lập:** cùng fixture nạp vào môi trường sạch phải tạo cùng kết quả.

Golden fixture là dữ liệu chuẩn cho test chức năng. Dữ liệu tải lớn, dữ liệu giả lập dài ngày và benchmark hiệu năng nên là bộ riêng; không làm golden fixture quá lớn đến mức không thể kiểm tra expected bằng tay.

## 3. Tách fixture, oracle và assertion

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Fixture | Hệ thống nhận đầu vào nào? | 7 dòng line protocol có timestamp cố định |
| Oracle | Nếu xử lý đúng, kết quả phải là gì? | 6 điểm trong cửa sổ; nhiệt độ trung bình 11.0 |
| Assertion | Làm sao chứng minh kết quả thực bằng expected? | So count, timestamp, field value và aggregate theo khóa |

Một fixture có thể được nạp vào nhiều phiên bản InfluxDB. Oracle được tính trước và dùng chung cho mọi target; chỉ query adapter thay đổi theo InfluxQL, Flux hoặc SQL.

### 3.1. Không dùng query cần kiểm thử để tạo oracle

Nếu mục tiêu là kiểm tra `AVG(temp_c)`, không chạy `SELECT AVG(temp_c)` trên InfluxDB nguồn rồi coi output đó là expected cho InfluxDB đích. Hãy tính tổng và số phần tử từ fixture gốc:

\[
\operatorname{avg}(x)=\frac{\sum_{i=1}^{n}x_i}{n}
\]

Sau đó kiểm tra query engine trả đúng giá trị, đúng nhóm và đúng cửa sổ.

### 3.2. Lưu expected result dưới dạng dữ liệu kiểm thử

Trong dự án đầy đủ, fixture và oracle có thể lưu thành CSV/JSON hoặc test resource cùng revision. Bài này trình bày fixture và expected ngay trong tài liệu để người học có thể sao chép, kiểm tra và đưa vào test harness. Không cần tạo file phụ trong module knowledge.

## 4. Chọn schema cho ví dụ cảm biến

Ta xây dựng measurement/table `sensor_reading` với schema:

| Thành phần | Tên | Kiểu | Vai trò |
|---|---|---|---|
| Measurement / table | `sensor_reading` | String | Nhóm quan sát |
| Tag | `device_id` | String | Phân biệt thiết bị |
| Tag | `site` | String | Phân biệt địa điểm |
| Field | `temp_c` | Float | Nhiệt độ Celsius |
| Field | `humidity_pct` | Float | Độ ẩm phần trăm; có một điểm cố ý không có field |
| Field | `alarm` | Boolean | Trạng thái cảnh báo |
| Field | `state` | String | Trạng thái thiết bị |
| Field | `sample_seq` | Signed integer | Số thứ tự mẫu |
| Timestamp | `time` | Unix time | Thời điểm quan sát UTC |

Hai tag `device_id` và `site` là dimension dùng để lọc/nhóm. Các giá trị đo, trạng thái và số thứ tự là fields. `humidity_pct` được bỏ khỏi một point để kiểm tra field sparse. Không ghi `humidity_pct=0` thay cho field vắng mặt vì zero là một giá trị hợp lệ, có nghĩa khác.

## 5. Bộ dữ liệu mẫu cố định

### 5.1. Chọn time range

Dùng ngày UTC cố định:

- `start = 2026-11-01T00:00:00Z`
- `stop = 2026-11-01T00:01:00Z`
- Khoảng kiểm thử là nửa mở `[start, stop)`: bao gồm start, không bao gồm stop.
- Timestamp line protocol được ghi bằng Unix nanoseconds.

Các điểm chính cách nhau 10 giây. Một điểm sentinel nằm đúng tại `stop` để kiểm tra biên trên không bị tính nhầm vào cửa sổ.

### 5.2. Fixture line protocol

~~~text
sensor_reading,device_id=dev-01,site=lab temp_c=20.0,humidity_pct=50.0,alarm=false,state="normal",sample_seq=1i 1793491200000000000
sensor_reading,device_id=dev-01,site=lab temp_c=22.0,humidity_pct=52.0,alarm=false,state="normal",sample_seq=2i 1793491210000000000
sensor_reading,device_id=dev-01,site=lab temp_c=24.0,alarm=true,state="warning",sample_seq=3i 1793491220000000000
sensor_reading,device_id=dev-02,site=warehouse temp_c=0.0,humidity_pct=40.0,alarm=false,state="normal",sample_seq=4i 1793491230000000000
sensor_reading,device_id=dev-02,site=warehouse temp_c=-2.0,humidity_pct=44.0,alarm=false,state="normal",sample_seq=5i 1793491240000000000
sensor_reading,device_id=dev-02,site=warehouse temp_c=2.0,humidity_pct=48.0,alarm=true,state="warning",sample_seq=6i 1793491250000000000
sensor_reading,device_id=dev-03,site=warehouse temp_c=99.0,humidity_pct=99.0,alarm=true,state="warning",sample_seq=7i 1793491260000000000
~~~

Sáu dòng đầu thuộc cửa sổ kiểm thử. Dòng thứ bảy là sentinel tại đúng `stop`; truy vấn `[start, stop)` phải loại dòng này. Nếu query trả cả `dev-03`, time predicate hoặc boundary semantics đã sai.

### 5.3. Vì sao fixture có các giá trị này

- `20`, `22`, `24` tạo một nhóm có average nguyên và min/max dễ kiểm tra.
- `0`, `-2`, `2` kiểm tra zero, số âm và phép tính quanh zero.
- `humidity_pct` vắng mặt ở point thứ ba của `dev-01`, phân biệt missing với zero.
- `alarm` và `state` kiểm tra kiểu boolean và string.
- `sample_seq` kiểm tra integer và tổng số thứ tự.
- Hai `device_id` ở hai `site` khác nhau kiểm tra group-by trên nhiều tag dimensions.
- `dev-03` đúng timestamp stop kiểm tra khoảng nửa mở.
- Timestamp cố định giúp test có cùng output qua nhiều lần chạy.

### 5.4. Xác nhận timestamp fixture

| Điểm | UTC | Unix nanoseconds | Trong range? |
|---|---|---:|---|
| dev-01 / 1 | 00:00:00 | 1793491200000000000 | Có |
| dev-01 / 2 | 00:00:10 | 1793491210000000000 | Có |
| dev-01 / 3 | 00:00:20 | 1793491220000000000 | Có |
| dev-02 / 4 | 00:00:30 | 1793491230000000000 | Có |
| dev-02 / 5 | 00:00:40 | 1793491240000000000 | Có |
| dev-02 / 6 | 00:00:50 | 1793491250000000000 | Có |
| dev-03 / 7 | 00:01:00 | 1793491260000000000 | Không, đúng stop |

Đây là các giá trị Unix nanoseconds. Nếu ghi fixture với precision khác, phải đổi timestamp sang đơn vị đó hoặc khai báo precision đúng; không thay đổi các số này rồi vẫn khai báo `ns`.

## 6. Tính expected result độc lập bằng tay

Oracle được tính trực tiếp từ sáu dòng thuộc `[start, stop)`, chưa truy vấn database.

### 6.1. Số point và field value

| Phạm vi | Point | `temp_c` | `humidity_pct` | `alarm` | `state` | `sample_seq` |
|---|---:|---:|---:|---:|---:|---:|
| Toàn bộ fixture | 7 | 7 | 6 | 7 | 7 | 7 |
| Cửa sổ `[start, stop)` | 6 | 6 | 5 | 6 | 6 | 6 |
| Sentinel tại `stop` | 1 | 1 | 1 | 1 | 1 | 1 |

Điểm `dev-01` tại `00:00:20` vẫn là một point, dù thiếu `humidity_pct`. Vì vậy point count là 6 trong cửa sổ, còn humidity value count là 5.

### 6.2. Expected temperature

Giá trị trong cửa sổ:

\[
[20,\ 22,\ 24,\ 0,\ -2,\ 2]
\]

Tính độc lập:

\[
\text{sum}=20+22+24+0-2+2=66
\]

\[
\text{count}=6,\quad \text{mean}=66/6=11.0
\]

\[
\text{min}=-2.0,\quad \text{max}=24.0
\]

### 6.3. Expected humidity

Field `humidity_pct` chỉ xuất hiện ở năm point:

\[
[50,\ 52,\ 40,\ 44,\ 48]
\]

\[
\text{sum}=50+52+40+44+48=234
\]

\[
\text{count}=5,\quad \text{mean}=234/5=46.8
\]

\[
\text{min}=40.0,\quad \text{max}=52.0
\]

### 6.4. Expected theo thiết bị

| Device | Site | Point count | Temp count | Temp sum | Temp mean | Temp min | Temp max | Humidity count | Humidity mean |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| dev-01 | lab | 3 | 3 | 66 | 22.0 | 20.0 | 24.0 | 2 | 51.0 |
| dev-02 | warehouse | 3 | 3 | 0 | 0.0 | -2.0 | 2.0 | 3 | 44.0 |
| Tổng | — | 6 | 6 | 66 | 11.0 | -2.0 | 24.0 | 5 | 46.8 |

Mean tổng phải tính từ tổng giá trị chia tổng số mẫu: `(66 + 0) / 6 = 11`. Không lấy trung bình không trọng số của hai device means: `(22 + 0) / 2 = 11` chỉ tình cờ đúng vì mỗi device có ba mẫu. Nếu số mẫu mỗi device khác nhau, hai cách sẽ khác nhau.

### 6.5. Expected phân bố boolean, string và integer

Trong sáu point:

| Field | Giá trị | Số lần |
|---|---|---:|
| `alarm` | `false` | 4 |
| `alarm` | `true` | 2 |
| `state` | `normal` | 4 |
| `state` | `warning` | 2 |
| `sample_seq` | Tổng | 21 |
| `sample_seq` | Min / max | 1 / 6 |

Đây là oracle độc lập, có thể kiểm tra bằng cách đếm trực tiếp sáu dòng fixture.

## 7. Oracle độc lập bằng script thuần

Với fixture lớn hơn vài chục dòng, có thể dùng một script nhỏ đọc bản fixture gốc và tính expected mà không gọi InfluxDB. Script không được lấy dữ liệu từ query output của database; nó chỉ xử lý danh sách record chuẩn đã định nghĩa.

~~~python
from collections import defaultdict

START_NS = 1793491200000000000
STOP_NS = 1793491260000000000

rows = [
    ("dev-01", 1793491200000000000, 20.0, 50.0, False, "normal", 1),
    ("dev-01", 1793491210000000000, 22.0, 52.0, False, "normal", 2),
    ("dev-01", 1793491220000000000, 24.0, None, True, "warning", 3),
    ("dev-02", 1793491230000000000, 0.0, 40.0, False, "normal", 4),
    ("dev-02", 1793491240000000000, -2.0, 44.0, False, "normal", 5),
    ("dev-02", 1793491250000000000, 2.0, 48.0, True, "warning", 6),
    ("dev-03", 1793491260000000000, 99.0, 99.0, True, "warning", 7),
]

selected = [
    row for row in rows
    if START_NS <= row[1] < STOP_NS
]

by_device = defaultdict(list)
for row in selected:
    by_device[row[0]].append(row)

def stats(values):
    return {
        "count": len(values),
        "sum": sum(values),
        "mean": sum(values) / len(values),
        "min": min(values),
        "max": max(values),
    }

temps = [row[2] for row in selected if row[2] is not None]
humidity = [row[3] for row in selected if row[3] is not None]

assert len(selected) == 6
assert stats(temps) == {
    "count": 6, "sum": 66.0, "mean": 11.0,
    "min": -2.0, "max": 24.0
}
assert stats(humidity) == {
    "count": 5, "sum": 234.0, "mean": 46.8,
    "min": 40.0, "max": 52.0
}
assert len(by_device["dev-01"]) == 3
assert len(by_device["dev-02"]) == 3
assert "dev-03" not in by_device

print("Independent oracle: PASS")
~~~

Script trên là ví dụ về cách tạo oracle từ fixture, không phải công cụ migration hoặc query client. Trong test harness thực tế, nên parse đúng file fixture duy nhất thay vì duy trì hai bản dữ liệu khác nhau (line protocol và list Python) mà không có kiểm tra đồng bộ. Có thể lưu fixture dạng CSV/JSON chuẩn rồi sinh line protocol và oracle từ cùng một nguồn; expected vẫn phải được tính bằng code độc lập với InfluxDB.

## 8. Nạp cùng fixture vào các thế hệ InfluxDB

Trước khi nạp, tạo database/bucket test riêng tên `system_test`. Không dùng bucket production. Token chỉ cấp quyền ghi/đọc đúng tài nguyên test; không đưa token thật vào file fixture hoặc log CI.

### 8.1. InfluxDB v1

Ví dụ OSS v1 trên localhost:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=system_test&rp=autogen&precision=ns" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @golden.lp
~~~

Nếu authentication bật, dùng cơ chế auth của instance v1 và secret được inject từ môi trường. Xác nhận database và retention policy đã tồn tại; không để server tự gán timestamp vì fixture cần thời gian cố định.

### 8.2. InfluxDB v2

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=system_test&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @golden.lp
~~~

Token phải có quyền write vào bucket `system_test`. API v2 mặc định precision là ns, nhưng trong test luôn khai báo tường minh để fixture không phụ thuộc default.

### 8.3. InfluxDB 3 Core

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=system_test&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @golden.lp
~~~

Endpoint v3 nhận line protocol. Với fixture này, khai báo `precision=nanosecond` để mỗi giá trị timestamp được hiểu đúng. Nếu dùng CLI, truyền `--precision ns`; không dựa vào auto-detection khi test timestamp.

### 8.4. Xác nhận write đã được chấp nhận

HTTP success chỉ xác nhận request đã được xử lý theo semantics endpoint; cần kiểm tra response body/headers, rejected line hoặc partial-write details nếu API có thể chấp nhận một phần batch. Ghi lại:

- Endpoint và product/version.
- Database/bucket và precision.
- Số dòng fixture gửi đi.
- HTTP status và response body đã loại bỏ thông tin nhạy cảm.
- Thời điểm UTC, test run ID và fixture revision.
- Kết quả query read-back.

Không dùng tùy chọn không chờ durability như `--no-sync` cho test xác minh durability hoặc write acknowledgement. Tùy chọn này có thể trả response trước khi WAL được đồng bộ, khiến test không đo đúng cam kết cần kiểm tra.

## 9. Query và expected output theo từng thế hệ

Mục tiêu của các query dưới đây là trả kết quả có thể so với oracle đã tính ở mục 6. Dùng cùng time range `[2026-11-01T00:00:00Z, 2026-11-01T00:01:00Z)` và cùng tag grouping.

### 9.1. InfluxDB v1 — InfluxQL

Đếm, trung bình, min và max của temperature theo device:

~~~sql
SELECT
    COUNT("temp_c"),
    MEAN("temp_c"),
    MIN("temp_c"),
    MAX("temp_c")
FROM "autogen"."sensor_reading"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-01T00:01:00Z'
GROUP BY "device_id", "site";
~~~

Expected:

| device_id | site | count temp | mean temp | min | max |
|---|---|---:|---:|---:|---:|
| dev-01 | lab | 3 | 22.0 | 20.0 | 24.0 |
| dev-02 | warehouse | 3 | 0.0 | -2.0 | 2.0 |

Đếm humidity riêng:

~~~sql
SELECT COUNT("humidity_pct")
FROM "autogen"."sensor_reading"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-01T00:01:00Z'
GROUP BY "device_id", "site";
~~~

Expected count là 2 cho `dev-01` và 3 cho `dev-02`. InfluxQL `COUNT(field)` đếm giá trị field không null; vì vậy nó phù hợp để kiểm tra field sparse.

### 9.2. InfluxDB v2 — Flux

Đếm record và tính mean của temperature theo device:

~~~flux
from(bucket: "system_test")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-01T00:01:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temp_c"
    )
    |> group(columns: ["device_id", "site"])
    |> mean()
~~~

Expected `_value` là 22.0 cho `dev-01`, 0.0 cho `dev-02`. Đổi `mean()` thành `count()` để nhận 3 record cho mỗi device. Đối với humidity, lọc `_field == "humidity_pct"`; expected count là 2 và 3.

Flux tables được chia theo group key. Nếu query không group theo `device_id`, dữ liệu của hai thiết bị có thể bị gộp và kết quả vẫn hợp lệ về cú pháp nhưng sai mục đích kiểm thử.

### 9.3. InfluxDB 3 — SQL

Đếm row và tính temperature:

~~~sql
SELECT
    device_id,
    site,
    COUNT(*) AS point_rows,
    AVG(temp_c) AS mean_temp,
    MIN(temp_c) AS min_temp,
    MAX(temp_c) AS max_temp,
    SUM(sample_seq) AS seq_sum
FROM sensor_reading
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-01T00:01:00Z'
GROUP BY device_id, site
ORDER BY device_id, site;
~~~

Expected:

| device_id | site | point_rows | mean_temp | min_temp | max_temp | seq_sum |
|---|---|---:|---:|---:|---:|---:|
| dev-01 | lab | 3 | 22.0 | 20.0 | 24.0 | 6 |
| dev-02 | warehouse | 3 | 0.0 | -2.0 | 2.0 | 15 |

Đếm humidity non-null:

~~~sql
SELECT device_id, site, COUNT(*) AS humidity_count
FROM sensor_reading
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-01T00:01:00Z'
  AND humidity_pct IS NOT NULL
GROUP BY device_id, site
ORDER BY device_id, site;
~~~

Expected là 2 cho `dev-01/lab` và 3 cho `dev-02/warehouse`. InfluxDB 3 SQL aggregate `COUNT(expression)` có semantics riêng và tài liệu nêu count bao gồm null; để đếm non-null phải lọc `column IS NOT NULL` trước. Không mặc định SQL `COUNT(column)` ở InfluxDB 3 giống SQL engine khác.

### 9.4. Kiểm tra ranh giới stop

~~~sql
SELECT COUNT(*) AS boundary_rows
FROM sensor_reading
WHERE time = TIMESTAMP '2026-11-01T00:01:00Z';
~~~

Expected `boundary_rows = 1`. Query chính dùng stop exclusive phải trả 6 row, không phải 7. Kiểm tra riêng này giúp phát hiện lỗi chuyển `< stop` thành `<= stop` hoặc dùng sai time range.

## 10. Bảng expected output chuẩn

Bảng này là oracle chuẩn để test harness đọc hoặc người kiểm thử đối chiếu. Giá trị không được cập nhật từ output database.

### 10.1. Tổng hợp trong time range

| Metric | Expected |
|---|---:|
| Point count | 6 |
| Temperature count | 6 |
| Temperature sum | 66.0 |
| Temperature mean | 11.0 |
| Temperature min / max | -2.0 / 24.0 |
| Humidity non-null count | 5 |
| Humidity sum | 234.0 |
| Humidity mean | 46.8 |
| Humidity min / max | 40.0 / 52.0 |
| Alarm false / true | 4 / 2 |
| State normal / warning | 4 / 2 |
| Sample sequence sum | 21 |
| Point tại đúng stop boundary | 1, bị loại khỏi main range |

### 10.2. Tính đúng tổng mean

Hai device có cùng số mẫu trong fixture này nên mean của mean tình cờ bằng mean tổng. Trong fixture thực tế có số mẫu khác nhau, phải tính:

\[
\bar{x}_{all}=\frac{\sum_{d}\sum_{i=1}^{n_d}x_{d,i}}{\sum_d n_d}
\]

Không lấy trung bình đơn giản của các device means nếu mỗi device có số mẫu khác nhau. Đây là lỗi thường gặp khi kiểm tra query group-by và rollup.

### 10.3. Expected cho kiểm tra state

| Device | Alarm false | Alarm true | State normal | State warning |
|---|---:|---:|---:|---:|
| dev-01 | 2 | 1 | 2 | 1 |
| dev-02 | 2 | 1 | 2 | 1 |
| Tổng | 4 | 2 | 4 | 2 |

Với boolean/string, so sánh số lần xuất hiện theo giá trị và tag group. Không ép boolean thành chuỗi trong test adapter rồi so sánh với kiểu gốc nếu schema test cần xác nhận type.

## 11. Các trường hợp biên nên có fixture riêng

Không nên làm golden fixture chính trở nên khó đọc bằng cách nhét mọi lỗi có thể xảy ra vào cùng một batch. Giữ fixture cơ sở nhỏ, rồi thêm các fixture chuyên biệt cho từng nhóm rủi ro.

| Test ID | Dữ liệu bổ sung | Expected / assertion |
|---|---|---|
| T-BOUNDARY-01 | Point đúng `start` và đúng `stop` | Start được tính; stop bị loại với range `[start, stop)` |
| T-SPARSE-01 | Một point không có `humidity_pct` | Point vẫn tồn tại; humidity non-null count giảm một |
| T-ZERO-01 | Field có giá trị `0.0` | Zero vẫn là một giá trị, không bị coi như missing |
| T-NEGATIVE-01 | Field có giá trị âm | Min và sum phản ánh đúng số âm |
| T-PRECISION-01 | Cùng instant biểu diễn bằng s/ms/us/ns | Sau quy đổi phải trùng cùng UTC instant |
| T-TYPE-01 | Gửi string vào field vốn là float | Write bị từ chối hoặc schema conflict được báo đúng theo version |
| T-TAG-01 | Hai device có cùng field value | Grouping phải tách đúng theo tag |
| T-DUPLICATE-01 | Hai write cùng table/measurement, tag set và timestamp | Kiểm tra semantics duplicate của version; không dùng làm expected deterministic cho overwrite ở v3 |
| T-ORDER-01 | Ghi event out-of-order | Query theo time phải trả thứ tự thời gian, không phải thứ tự gửi |
| T-LATE-01 | Ghi một event cũ sau watermark | Event nằm ở đúng vị trí event time và không bị gán receive time |
| T-EMPTY-01 | Time window không có point | Query xử lý empty/missing theo business rule |
| T-BATCH-01 | Batch có một line sai cú pháp/type | Ghi nhận accepted/rejected/partial write đúng với endpoint |

### 11.1. Duplicate phải là test riêng

Trong InfluxDB 3, point identity là table, tag set và timestamp. Duplicate writes có thể merge field set; nếu hai write cùng field nhưng khác giá trị, kết quả overwrite không được đảm bảo deterministic. Vì vậy:

- Không thêm hai dòng xung đột vào golden fixture chính rồi mong mọi lần chạy có cùng expected.
- Dùng database riêng cho test duplicate.
- Kiểm tra hành vi được tài liệu version quy định, không khẳng định một giá trị “last write wins” khi engine không cam kết.
- Nếu cần last-value view, dùng event timestamp duy nhất hoặc append-only model.

### 11.2. Precision là thuộc tính của request, không chỉ của số timestamp

Một con số epoch không tự nói nó là giây hay nano giây. Fixture phải ghi precision trong manifest và request. Nếu timestamp là giây nhưng API hiểu là ns, event có thể rơi về năm 1970; nếu nhân thêm hệ số lần thứ hai, event sẽ nhảy sang thời điểm sai.

## 12. Assertion và tolerance

### 12.1. Assertion theo lớp

Chạy assertion theo thứ tự từ cấu trúc tới ý nghĩa:

1. **Schema:** table/measurement, tag keys, field keys và field types.
2. **Point set:** số point và tập khóa `(measurement/table, sorted tags, timestamp)`.
3. **Timestamp:** min/max, boundary, precision và UTC instant.
4. **Exact field values:** integer, string và boolean.
5. **Numeric values:** float, sum, mean, min, max và percentile.
6. **Query behavior:** group key, window boundary, empty-window và sort order.
7. **Error behavior:** malformed input, type conflict, auth failure và partial write.

Nếu assertion lớp 2 fail, không nên chỉ so aggregate lớp 5; aggregate có thể trùng dù point bị thiếu và point khác bị thừa.

### 12.2. Float tolerance

Không so sánh float bằng chuỗi hiển thị hoặc làm tròn tùy tiện. Dùng cả sai số tuyệt đối và tương đối:

\[
|actual-expected|\leq
\max(\epsilon_{abs},\epsilon_{rel}\times|expected|)
\]

Ví dụ fixture này có expected temperature mean 11.0 và humidity mean 46.8. Với test copy raw data, có thể yêu cầu tolerance rất nhỏ hoặc exact theo representation đã chuẩn hóa. Với phép aggregate có thứ tự tính khác nhau, tolerance phải được owner nghiệp vụ xác nhận.

Không nới tolerance sau khi test fail chỉ để làm pipeline xanh. Nếu thay đổi tolerance, phải ghi lý do, đơn vị đo, người phê duyệt và revision test.

### 12.3. So sánh tập khóa trước khi so giá trị

Chuẩn hóa mỗi row thành khóa:

`(table, sorted tag values, timestamp_ns)`

So ba tập:

- `source_only`: khóa có trong fixture nhưng không có trong query result.
- `target_only`: khóa xuất hiện dư hoặc nằm ngoài time range.
- `common`: khóa có ở cả hai bên; so field values.

Sau khi tập khóa khớp, mới so field values và aggregate. Cách này giúp phân biệt lỗi mất điểm, thêm điểm, sai tag và sai value.

## 13. Cô lập môi trường và làm sạch test

### 13.1. Mỗi run có namespace riêng

Ưu tiên tạo database/bucket riêng theo test run, ví dụ `system_test_<run_id>`. Nếu dùng cùng tên cố định, phải xóa dữ liệu cũ bằng API/test harness trước khi nạp và xác minh môi trường sạch. Không xóa database/bucket dùng chung với developer khác.

### 13.2. Test phải idempotent

Một test run lặp lại phải có cùng kết quả. Tuy nhiên, ghi lại cùng line protocol vào cùng database không phải lúc nào cũng tương đương với reset dữ liệu:

- Point có cùng identity có thể merge field hoặc overwrite theo semantics version.
- Dữ liệu thừa từ lần chạy trước có thể làm count tăng.
- Một field bị bỏ trong lần ghi mới không tự động xóa field cũ ở point đã tồn tại.

Vì vậy, reset database/bucket test trước mỗi run là cách dễ kiểm soát nhất. Nếu không thể reset, dùng run ID làm tag dimension có chủ đích và lọc đúng run ID trong mọi query.

### 13.3. Không dùng dữ liệu động trong golden test

Tránh `now()`, timestamp từ `Date.now()`, random number không seed, UUID ngẫu nhiên không lưu lại và phụ thuộc timezone của máy CI. Nếu cần test dữ liệu động, dùng seed cố định và lưu seed cùng fixture revision; nhưng expected vẫn phải được tái lập từ seed đó.

### 13.4. Kiểm tra durability riêng với query visibility

Write response, WAL acknowledgement, flush/compaction và query visibility là các mốc khác nhau tùy engine/version. Nếu mục tiêu test là durability, định nghĩa rõ mốc acknowledgement cần kiểm chứng và dùng chế độ write phù hợp; không dùng fast/no-sync mode rồi kết luận dữ liệu đã bền vững.

## 14. Tổ chức test harness

Test harness nên tách phần dữ liệu chuẩn khỏi phần kết nối database. Như vậy cùng fixture và oracle có thể chạy với nhiều engine/version mà không phải viết lại phép tính expected.

### 14.1. Các thành phần

| Thành phần | Trách nhiệm | Không được làm |
|---|---|---|
| Fixture loader | Nạp fixture vào database/bucket test | Sinh timestamp ngẫu nhiên hoặc tự sửa expected |
| Query adapter | Chạy query tương ứng với InfluxQL, Flux hoặc SQL | Tự tính expected bằng output database |
| Result normalizer | Chuẩn hóa row order, timestamp, numeric type và null | Làm tròn trước khi assertion nếu chưa được phép |
| Independent oracle | Tính expected từ fixture nguồn | Gọi InfluxDB hoặc đọc query result |
| Assertion layer | So schema, point keys, values và aggregate | Bỏ qua mismatch không có waiver |
| Report writer | Lưu test ID, version, query, mismatch và run ID | Ghi token hoặc secret |

### 14.2. Luồng chạy

~~~mermaid
flowchart TD
    A[Fixture revision] --> B[Independent oracle]
    A --> C[Load into isolated InfluxDB]
    C --> D[Version-specific query adapter]
    D --> E[Normalize actual result]
    B --> F[Assertion layer]
    E --> F
    F --> G{All assertions pass?}
    G -->|Yes| H[Write test report PASS]
    G -->|No| I[Write mismatch report FAIL]
~~~

### 14.3. Mẫu pseudo-code cho test runner

~~~python
def test_sensor_reading(client, fixture, expected):
    database = create_isolated_database()
    try:
        write_fixture(client, database, fixture, precision="ns")
        actual_schema = inspect_schema(client, database)
        actual_rows = query_sensor_summary(client, database)

        assert_schema(actual_schema, expected["schema"])
        assert_rows(actual_rows, expected["by_device"])
        assert_boundary(client, database, expected["boundary"])
    finally:
        drop_isolated_database(database)
~~~

Đây là cấu trúc minh họa. Trong implementation thật, `write_fixture` và `query_sensor_summary` là adapter theo version; `expected` được tính độc lập từ fixture và được version-control. Cleanup chỉ xóa tài nguyên do chính test run tạo.

### 14.4. Chuẩn hóa output trước assertion

Query result có thể khác thứ tự dòng hoặc kiểu số được serialize. Normalizer nên:

- Sort theo tag key và timestamp trước khi so tập row.
- Chuẩn hóa timestamp thành UTC epoch ns.
- Chuẩn hóa integer/unsigned/float theo type đã định nghĩa.
- Giữ phân biệt null, missing, zero, false và empty string.
- Chỉ dùng tolerance cho trường numeric được chỉ định.
- Giữ query text và parameter trong test report để tái lập.

Không normalize bằng cách bỏ tag, bỏ timestamp hoặc làm tròn mọi field; thao tác đó có thể che mất lỗi cần phát hiện.

## 15. Ma trận test hệ thống từ golden fixture

| Nhóm test | Input | Expected độc lập | Assertion chính |
|---|---|---|---|
| Write API | 7 dòng line protocol | 7 point được ghi nhận theo fixture | Status, accepted/rejected, read-back |
| Time range | 6 point + sentinel tại stop | 6 point trong `[start, stop)` | Stop exclusive |
| Tag grouping | dev-01, dev-02, dev-03 | 3 nhóm nếu không lọc time; 2 nhóm trong cửa sổ | Không gộp device |
| Sparse field | Một point không có `humidity_pct` | Point vẫn tồn tại; humidity non-null count giảm một | Missing khác zero |
| Numeric aggregate | Temperature gồm âm/zero/dương | Sum 66, mean 11, min -2, max 24 | Numeric values |
| Boolean/string | alarm và state | false/true 4/2; normal/warning 4/2 | Type và distribution |
| Integer | sample_seq 1..6 | Sum 21 | Integer exact |
| Precision | Cùng instant ở s/ms/us/ns | UTC instant bằng nhau | Precision mapping |
| Duplicate | Hai write cùng table/measurement, tag set và timestamp | Theo duplicate semantics của version | Không giả định deterministic overwrite ở v3 |
| Type conflict | Ghi field sai type | Error hoặc schema behavior đúng version | Error response |
| Empty window | Khoảng không có điểm | Không có row hoặc fill theo business rule | Missing-window semantics |
| Retry | Gửi lại batch | Kết quả theo idempotency/duplicate design | Không có dữ liệu thừa ngoài dự kiến |

### 15.1. Test chức năng và test hiệu năng không dùng cùng tiêu chí

Golden fixture xác minh correctness. Để kiểm tra throughput/latency, tạo workload riêng với số lượng điểm, cardinality, batch size, concurrency và retention đại diện production. Không dùng một fixture 7 dòng để kết luận InfluxDB chịu được hàng triệu điểm mỗi giây.

### 15.2. Test âm và lỗi đầu vào

Tạo fixture lỗi riêng, ví dụ:

- Line protocol thiếu field set.
- Timestamp sai precision hoặc vượt miền hợp lệ.
- Field type xung đột với schema đã có.
- Tag/field có ký tự cần escape nhưng không escape.
- Batch có một dòng lỗi giữa các dòng hợp lệ.
- Token không có quyền ghi vào database/bucket.

Expected không chỉ là “request thất bại”. Ghi cụ thể HTTP status, response body/error class, số dòng accepted/rejected và trạng thái dữ liệu sau request. Semantics partial write khác nhau theo endpoint/version nên phải đối chiếu đúng tài liệu API.

## 16. Bài thực hành: tạo test case có oracle độc lập

**Yêu cầu:** kiểm thử measurement/table `sensor_reading` trên một phiên bản InfluxDB bất kỳ bằng fixture ở mục 5.

### Bước 1 — Chốt test manifest

Ghi product/version, database/bucket, fixture revision, timestamp precision `ns`, time range `[start, stop)`, query language và test run ID.

### Bước 2 — Tính oracle trước khi nạp

Ghi các expected chính:

- Point count trong range: 6.
- Temperature sum/mean/min/max: 66 / 11.0 / -2 / 24.
- Humidity non-null count/mean: 5 / 46.8.
- Alarm false/true: 4 / 2.
- State normal/warning: 4 / 2.
- Boundary point tại stop: 1, nhưng không thuộc range.

Nếu người kiểm thử chưa thể tự giải thích các con số này từ bảy dòng fixture, chưa được chạy assertion.

### Bước 3 — Tạo môi trường cô lập

Tạo database/bucket test mới, xác nhận không có dữ liệu cũ và dùng token chỉ có quyền trên tài nguyên test.

### Bước 4 — Nạp fixture

Gửi line protocol với precision ns. Lưu HTTP status, response và số dòng đã gửi. Không bật partial-write mode nếu test đang kiểm tra batch atomicity; nếu endpoint chỉ hỗ trợ partial write, parse accepted/rejected result theo docs.

### Bước 5 — Chạy query adapter

Chạy query phù hợp version: InfluxQL cho v1, Flux cho v2, SQL hoặc InfluxQL cho v3. Dùng cùng time range và group key.

### Bước 6 — So expected và actual

So schema, point count, field count, timestamp, value và aggregate. Nếu mismatch, lưu key và time window cụ thể; không chỉ báo “expected 6, actual 5”.

### Bước 7 — Kiểm tra sentinel

Query riêng timestamp `2026-11-01T00:01:00Z`. Expected một row. Query main range phải loại row này.

### Bước 8 — Lưu report và cleanup

Lưu test report gồm fixture revision, engine version, query text, expected, actual, mismatch và UTC timestamp. Xóa database/bucket riêng của test run sau khi report được lưu.

## 17. Đọc kết quả fail và khoanh vùng lỗi

| Dấu hiệu | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| Point count 5 thay vì 6 | Một line bị reject, sai time range, sai database/bucket hoặc field bắt buộc thiếu |
| Point count 7 thay vì 6 | Stop boundary dùng inclusive, sentinel bị tính vào range hoặc dữ liệu cũ chưa cleanup |
| Temp count đúng nhưng mean sai | Giá trị field sai, group key sai, unit conversion hoặc duplicate conflict |
| Humidity count 6 thay vì 5 | Missing bị chuyển thành zero/default, fixture import sai hoặc query đếm null không đúng semantics |
| Chỉ sai một device | Tag mapping, group key hoặc filter tag |
| Timestamp lệch hàng tỷ lần | Precision s/ms/us/ns khai báo sai |
| Timestamp lệch vài giờ | Local timezone/UTC conversion hoặc event time bị thay bằng receive time |
| Query trả một nhóm thay vì hai | Thiếu group-by `device_id` hoặc Flux group key không đúng |
| Kết quả thay đổi giữa các lần chạy | Database không được reset, duplicate conflict, dữ liệu động hoặc test không cô lập |
| HTTP success nhưng thiếu point | Partial write, line bị reject, batch parsing hoặc query đọc sai resource |

Mỗi lần sửa test phải giữ lại report fail cũ và ghi revision mới. Không sửa expected để khớp actual nếu chưa chứng minh fixture hoặc oracle ban đầu sai.

## 18. Checklist trước khi chấp nhận golden test

- [ ] Fixture có revision và timestamp cố định.
- [ ] Measurement/table, tags, fields và data types được mô tả.
- [ ] Time range và boundary semantics được ghi rõ.
- [ ] Precision được khai báo tại write API/CLI.
- [ ] Expected count được tính độc lập từ fixture.
- [ ] Expected sum/mean/min/max được kiểm tra bằng tay hoặc oracle ngoài database.
- [ ] Missing khác zero; null khác false/empty string.
- [ ] Expected được chia theo tag group và time window.
- [ ] Query adapter đúng với InfluxDB version và query language.
- [ ] Partial writes và duplicate semantics được xử lý theo version.
- [ ] Test database/bucket được cô lập và cleanup an toàn.
- [ ] Report có query, engine version, fixture revision và mismatch detail.
- [ ] Golden test correctness không bị dùng thay cho benchmark hiệu năng.

## 19. Câu hỏi tự đánh giá

1. Vì sao expected result không nên được lấy từ query trên InfluxDB nguồn?  
   **Đáp án:** Lỗi có thể tồn tại ở cả nguồn và đích hoặc ở cùng query logic; oracle độc lập giúp phát hiện lỗi chung.

2. Fixture có 7 dòng nhưng query range trả 6 point có phải mất dữ liệu không?  
   **Đáp án:** Không nếu dòng thứ bảy nằm đúng tại stop của khoảng nửa mở `[start, stop)`.

3. Vì sao point có `temp_c` nhưng không có `humidity_pct` vẫn là một point?  
   **Đáp án:** Point cần ít nhất một field; field khác có thể vắng mặt. Field count không đồng nghĩa point count.

4. Expected humidity count của fixture là bao nhiêu?  
   **Đáp án:** 5 vì một trong sáu point trong range không có field humidity.

5. Vì sao không nên dùng duplicate overwrite trong golden fixture v3?  
   **Đáp án:** Khi cùng table/tag set/timestamp có field conflict, overwrite không deterministic.

6. Tại sao phải group theo `device_id`?  
   **Đáp án:** Nếu không, số liệu hai thiết bị có thể bị gộp và che lỗi phân nhóm.

7. Vì sao test precision phải cố định?  
   **Đáp án:** Cùng một con số epoch có thể biểu diễn instant khác nhau nếu API hiểu sai đơn vị.

8. Khi nào dùng float tolerance?  
   **Đáp án:** Khi sai số số thực được nghiệp vụ cho phép; tolerance phải có đơn vị và người phê duyệt.

9. Vì sao cần database riêng cho test run?  
   **Đáp án:** Ngăn dữ liệu cũ hoặc test song song làm sai count và bảo vệ dữ liệu dùng chung.

10. Golden fixture có thể chứng minh throughput production không?  
    **Đáp án:** Không. Nó kiểm tra correctness; throughput cần workload benchmark riêng.

## 20. Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
2. [InfluxDB 3 Core write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
3. [InfluxDB 3 Core write best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
4. [InfluxDB 3 Core SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/).
5. [InfluxDB 3 Core InfluxQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/).
6. [InfluxDB 3 Core SQL basic queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
7. [InfluxDB OSS v2 write data](https://docs.influxdata.com/influxdb/v2/get-started/write/).
8. [InfluxDB OSS v2 line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
9. [InfluxDB OSS v1 line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
10. [InfluxDB OSS v1 InfluxQL aggregate functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/).
11. [Flux count function](https://docs.influxdata.com/flux/v0/stdlib/universe/count/).

**Nguyên tắc kết thúc:** Một golden test đáng tin cậy phải có fixture cố định, oracle được tính độc lập, assertion rõ theo point/tag/time/field và kết quả có thể tái lập. Khi query fail, sửa nguyên nhân hoặc mapping có bằng chứng; không sửa expected để hợp thức hóa output của database.

