# Đối chiếu số điểm, phạm vi thời gian và truy vấn sau phục hồi

> **Chương:** Sao lưu và phục hồi. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này trình bày quy trình xác minh dữ liệu sau khi restore InfluxDB: kiểm tra metadata/schema, đếm point theo đúng định nghĩa, đối chiếu phạm vi thời gian, tìm khoảng trống, so sánh số liệu theo từng cửa sổ và chạy lại các truy vấn nghiệp vụ. Mục tiêu là chứng minh bản phục hồi đáp ứng RPO, phạm vi dữ liệu và khả năng query, thay vì chỉ dựa vào thông báo lệnh restore đã kết thúc.

Một lệnh restore kết thúc thành công chỉ chứng minh công cụ đã hoàn tất các bước của nó. Điều đó chưa chứng minh đủ measurement, tag, field, timestamp hoặc dữ liệu mới nhất đã được khôi phục. Muốn nghiệm thu, cần có số liệu đối chiếu trước và sau restore, dùng cùng điều kiện lọc và cùng cách tính, sau đó chạy các truy vấn mà ứng dụng thực sự cần.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng bộ tiêu chí nghiệm thu dữ liệu sau restore.
2. Phân biệt point, field value, series, row và write request khi đếm dữ liệu.
3. Chọn field đại diện để đếm point trong InfluxDB 1.x/2.x TSM.
4. Dùng InfluxQL, Flux và SQL để đếm dữ liệu theo khoảng thời gian.
5. Xác định timestamp đầu tiên/cuối cùng và kiểm tra time coverage.
6. Phát hiện thiếu dữ liệu theo giờ/ngày hoặc theo tag quan trọng.
7. So sánh schema, retention policy, bucket, measurement/table, tag và field.
8. Kiểm tra giá trị tổng hợp, mẫu dữ liệu và truy vấn ứng dụng sau phục hồi.
9. Hiểu khác biệt backup/restore ảnh hưởng tới kết quả xác minh trong InfluxDB 1.x, 2.x và 3 Core/Enterprise.
10. Lập biên bản nghiệm thu có số liệu, sai lệch, nguyên nhân và quyết định chấp nhận.

## 2. Quy trình nghiệm thu và bộ dữ liệu đối chiếu

### 2.1. Không bắt đầu bằng một con số tổng duy nhất

Một con số tổng như “có 8 tỷ điểm” không cho biết:
- Measurement nào bị thiếu.
- Sensor/host/region nào bị thiếu.
- Dữ liệu mất ở đầu, cuối hay giữa cửa sổ.
- Có schema nhưng không có dữ liệu hay không.
- Point đủ nhưng field quan trọng bị thiếu.
- Truy vấn ứng dụng có hoạt động với bucket/database mới hay không.

Nên chia nghiệm thu thành các lớp:

| Lớp | Cần xác minh | Bằng chứng |
| --- | --- | --- |
| Metadata | Database/bucket, retention, measurement/table, schema | Danh sách metadata trước/sau |
| Số lượng | Point hoặc row, field value, số series/tag set quan trọng | Count theo measurement và time window |
| Thời gian | Timestamp nhỏ nhất/lớn nhất, cửa sổ đầu/cuối | First/last và time coverage |
| Liên tục | Bucket thời gian thiếu hoặc giảm đột ngột | Count theo giờ/ngày và gap report |
| Giá trị | Min/max/mean/sum và sample records | Aggregate và truy vấn mẫu |
| Query | Filter, group, time range, API/auth | Query smoke test |
| Vận hành | Retention, dashboard/task/consumer/Telegraf kết nối đúng đích | Kiểm tra sau cutover |

### 2.2. Ghi lại manifest trước khi restore

Nếu có thể, tạo một manifest kiểm tra ở phía nguồn trước khi backup hoặc trước khi sự cố xảy ra. Với mỗi measurement/table, ghi:

- Database/bucket và retention policy/retention duration.
- Tên measurement/table.
- Các field quan trọng và field nào có mặt trên mọi point.
- Tag keys cần kiểm tra, ví dụ `site`, `host`, `sensor_id`, `region`.
- Cửa sổ thời gian bắt đầu/kết thúc theo UTC.
- Số point theo giờ/ngày và theo nhóm tag quan trọng.
- Timestamp đầu/cuối.
- Một số giá trị aggregate như min, max, mean hoặc sum.
- Mẫu record đã chọn theo timestamp và tag set.
- Thời điểm backup, backup ID, loại backup và phiên bản nguồn.

Manifest nên được lưu ngoài database được bảo vệ, cùng với mã phiên bản và checksum của các file backup nếu quy trình lưu trữ hỗ trợ. Không chỉ lưu kết quả tổng hợp trong chính InfluxDB đang được backup.

### 2.3. Chốt phạm vi và thời điểm đối chiếu

Trước khi so sánh, thống nhất:
- T_start: thời điểm đầu của phạm vi cần phục hồi.
- T_stop: thời điểm kết thúc; dùng cùng quy ước biên.
- T_cut: thời điểm dữ liệu được bảo vệ thực tế, không nhất thiết là lúc lệnh backup bắt đầu.
- T_restore: thời điểm restore hoàn tất.
- Time zone: UTC.
- Measurement/table, tag filters, field và retention cần đối chiếu.

Trong các ví dụ query, dùng khoảng nửa mở:

\[
[T_{start}, T_{stop})
\]

Nghĩa là bao gồm T_start và loại trừ T_stop. Cách này giúp ghép hai cửa sổ liên tiếp mà không đếm trùng điểm ở ranh giới. Với InfluxQL, viết time >= start AND time < stop; với Flux, range(start: ..., stop: ...) cũng dùng stop-exclusive. Với SQL, giữ cùng phép so sánh.

### 2.4. Khi nào cần dừng ghi để lấy baseline?

Nếu nguồn vẫn nhận write trong lúc backup, số đếm tại hai thời điểm khác nhau có thể lệch do dữ liệu mới, không nhất thiết do restore thiếu. Có ba cách:

1. Tạm dừng producer/ingest trong thời gian tạo snapshot và ghi nhận chính xác thời điểm dừng.
2. Ghi một mốc watermark/cutoff có thể truy vấn được, rồi chỉ so sánh dữ liệu tới watermark đó.
3. Nếu không thể dừng ghi, lưu manifest theo các cửa sổ đã đóng và bỏ qua phần dữ liệu sau cutoff trong phép đối chiếu.

Không so sánh số lượng toàn bộ nguồn tại thời điểm hiện tại với bản restore từ snapshot cũ mà không điều chỉnh cutoff.

## 3. Hiểu đúng đơn vị đếm: point, field value và row

### 3.1. Một point có thể có nhiều field

Ví dụ line protocol:

~~~text
temperature,site=plant-01,sensor_id=s-0001 value=24.7,quality=0.98,battery=3.7 1735689600000000000
~~~

Đây là một point logic với ba field values. Vì vậy:
- Đếm field value là đếm giá trị của field đó.
- Cộng ba phép đếm có thể đếm cùng một point ba lần.
- Đếm point cần một quy ước ổn định, không được cộng số lượng của tất cả field.

Trong InfluxDB 1.x/2.x TSM, phép đếm thường dựa trên field value. Chọn một field đại diện luôn tồn tại trên mỗi point, chẳng hạn value, sample_count hoặc event_type_code, rồi dùng cùng field đó trước và sau restore.

### 3.2. Field đại diện phải thật sự có mặt trên mọi point

Nếu measurement có point thiếu field value, COUNT(value) sẽ thấp hơn số point logic. Trước khi dùng field này làm đại diện, xác nhận invariant:

- Mỗi point hợp lệ đều có field đại diện.
- Field không bị đổi kiểu giữa các producer.
- Cùng một field được dùng trong manifest và truy vấn nghiệm thu.
- Không có nhóm thiết bị/measurement con nào dùng schema khác mà bỏ field này.

Nếu không có field nào hiện diện trên mọi point, hãy đếm riêng từng field quan trọng và ghi rõ đó là field-value count. Đừng gọi số đó là point count. Có thể dùng một marker field ổn định trong thiết kế telemetry mới, nhưng không tự thêm field vào dữ liệu lịch sử chỉ để làm phép đếm.

### 3.3. Ghi trùng không nhất thiết làm tăng số point

Trong InfluxDB, point được xác định bởi measurement, tag set và timestamp. Khi ghi lại cùng khóa point, field trùng tên có thể bị ghi đè/merge; retry không nhất thiết tạo thêm một point mới. Do đó:
- Số request ghi không bằng số point được lưu.
- Tổng số line protocol gửi đi không nhất thiết bằng số point duy nhất sau ingest.
- Nếu retry tạo cùng timestamp và tag set, số point có thể không tăng.
- Nếu timestamp bị tạo mới cho mỗi retry, dữ liệu trùng về nghiệp vụ có thể thành nhiều point.

Nếu nguồn có retry, cần dùng cùng định nghĩa point key khi so sánh trước/sau restore.

### 3.4. InfluxDB 3 và row count

Trong InfluxDB 3, dữ liệu được query theo table/row và column. SQL COUNT(*) đếm số row của table trong phạm vi lọc; điều này gần với point count của table hơn so với việc đếm từng field riêng. Tuy nhiên vẫn phải thống nhất schema, table và khóa dữ liệu của nguồn/đích. Không so sánh row count của một table với tổng field values của nhiều measurement TSM.

## 4. Kiểm tra metadata và schema trước khi đếm

### 4.1. InfluxDB 1.x: database, retention policy và measurement

Chạy các lệnh InfluxQL:

~~~sql
SHOW DATABASES;

SHOW RETENTION POLICIES ON "telemetry";

SHOW MEASUREMENTS ON "telemetry";

SHOW FIELD KEYS ON "telemetry" FROM "temperature";

SHOW TAG KEYS ON "telemetry" FROM "temperature";

SHOW SHARDS;
~~~

Đối chiếu:
- Database có đúng tên và tồn tại.
- Retention policy đúng tên, duration, shard duration và replication.
- Measurement quan trọng đều có mặt.
- Field key và type phù hợp.
- Tag keys quan trọng không bị thiếu.
- Shard coverage phù hợp với khoảng thời gian cần phục hồi.

Nếu restore sang database mới bằng -newdb, query phải trỏ đúng database mới. Đừng vô tình kiểm tra database cũ và kết luận dữ liệu đã được phục hồi.

### 4.2. InfluxDB 2.x: organization, bucket và retention

Dùng CLI để liệt kê metadata:

~~~bash
influx org list

influx bucket list --org ops
~~~

Kiểm tra bucket:
- Bucket ID/name và organization.
- Retention duration.
- Bucket được restore đúng đích hay được đổi tên bằng --new-bucket.
- Token dùng để query có quyền đọc bucket.
- Dashboard, task và client đang trỏ đúng bucket sau cutover.

Một lần restore vào bucket mới có thể giữ dữ liệu nhưng đổi bucket name/ID. Query cũ vẫn có thể chạy thành công nhưng đọc bucket cũ rỗng; phải kiểm tra cả cấu hình datasource và truy vấn thực tế.

### 4.3. InfluxDB 3 Core: database, table và columns

Dùng SQL để xem schema:

~~~sql
SHOW DATABASES;

SHOW TABLES;

SHOW COLUMNS IN temperature;
~~~

Kiểm tra:
- Database có đúng tên.
- Các table cần thiết đã xuất hiện.
- Tag/field columns có mặt và đúng kiểu.
- Table quan trọng không bị thiếu do catalog restore chưa đúng.
- Query có thể đọc được các cột được ứng dụng sử dụng.

InfluxDB 3 Core hỗ trợ SQL và InfluxQL; Flux không phải ngôn ngữ query của InfluxDB 3 Core. Khi chạy bài kiểm tra trên Core, chọn SQL hoặc InfluxQL theo client và API đang sử dụng.

## 5. Đếm field values/point trong InfluxDB 1.x bằng InfluxQL

### 5.1. Đếm field đại diện trong toàn phạm vi

Ví dụ measurement temperature, field đại diện value, từ 00:00 UTC ngày 1/1 đến trước 00:00 UTC ngày 8/1:

~~~sql
SELECT COUNT("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

InfluxQL trả số giá trị value theo series/result group. Nếu query trả nhiều series do tag set, cần xuất và cộng kết quả đúng cách hoặc nhóm theo tag dimension cần đối chiếu. Ghi lại điều kiện filter và tổng sau khi cộng; không chỉ nhìn một dòng đầu tiên.

### 5.2. Đếm theo giờ và theo site

~~~sql
SELECT COUNT("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z'
GROUP BY time(1h), "site" fill(0);
~~~

Kết quả giúp tìm site hoặc giờ bị thiếu. Nếu cần kiểm tra từng sensor, thêm tag sensor_id vào group:

~~~sql
SELECT COUNT("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY time(1h), "sensor_id" fill(0);
~~~

Đây là phép đếm field value; chỉ được gọi là point count khi value luôn tồn tại trên mỗi point. Nếu không, ghi rõ value_count trong báo cáo.

### 5.3. Kiểm tra timestamp đầu/cuối

~~~sql
SELECT FIRST("value"), LAST("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

FIRST() và LAST() trả giá trị được chọn cùng timestamp tương ứng. Kiểm tra theo từng site hoặc sensor_id nếu mỗi nhóm có lịch phát riêng. Một timestamp đầu/cuối đúng không chứng minh không có khoảng trống ở giữa; cần kiểm tra count theo cửa sổ.

### 5.4. So sánh giá trị tổng hợp

~~~sql
SELECT COUNT("value"), MIN("value"), MAX("value"), MEAN("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

So sánh count, min, max và mean giữa manifest nguồn và database phục hồi. Với field số thực, chấp nhận sai số làm tròn đã định nghĩa; không yêu cầu bitwise equality nếu pipeline có chuyển kiểu hoặc thay đổi encoding. Với counter nguyên, tổng SUM() có thể giúp phát hiện thiếu dữ liệu, nhưng chỉ có ý nghĩa nếu field là delta và không phải counter tích lũy.

## 6. Đếm và chia cửa sổ bằng Flux trong InfluxDB 2.x

### 6.1. Đếm field đại diện trên toàn bucket

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-08T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: [])
    |> count()
~~~

range() lọc theo thời gian, filter() chọn đúng measurement/field, group(columns: []) gộp các series thành một nhóm, count() đếm số row/field value còn lại. Với invariant một value trên mỗi point, kết quả tương đương point count của measurement trong phạm vi đó.

Không bỏ group(columns: []) nếu muốn một tổng toàn measurement. Mặc định Flux giữ group key, vì vậy count() có thể trả một count cho từng series thay vì một tổng chung.

### 6.2. Đếm theo giờ trên toàn measurement

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-08T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: [])
    |> aggregateWindow(
        every: 1h,
        fn: count,
        createEmpty: true,
    )
~~~

Kết quả tạo count cho từng cửa sổ một giờ. Cửa sổ rỗng giúp nhìn thấy khoảng thời gian không có sample, nhưng chỉ có ý nghĩa nếu nguồn phải phát dữ liệu đều và query có group/window phù hợp. Nếu thiết bị chỉ phát khi có event, một cửa sổ rỗng không nhất thiết là lỗi.

### 6.3. Đếm theo site hoặc sensor

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: ["site", "sensor_id"])
    |> aggregateWindow(
        every: 1h,
        fn: count,
        createEmpty: true,
    )
~~~

Chỉ giữ tag cần đối chiếu trong group key. Nếu thêm quá nhiều tag cardinality cao, số bảng Flux có thể tăng và query tốn tài nguyên. Bắt đầu ở mức site, sau đó drill-down tới sensor nghi ngờ.

### 6.4. Đối chiếu nhiều field

Nếu measurement có value, quality và battery, hãy đếm từng field riêng:

~~~flux
from(bucket: "telemetry")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-08T00:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        (r._field == "value" or r._field == "quality" or r._field == "battery")
    )
    |> group(columns: ["_field"])
    |> count()
~~~

Ba kết quả là ba field-value counts. Nếu value có 1.008.000 giá trị nhưng quality có 1.007.500, có thể 500 point thiếu quality; không được cộng ba số để báo tổng point.

### 6.5. Lấy timestamp đầu/cuối bằng Flux

~~~flux
base =
    from(bucket: "telemetry")
        |> range(start: 1970-01-01T00:00:00Z)
        |> filter(fn: (r) =>
            r._measurement == "temperature" and
            r._field == "value"
        )
        |> group(columns: [])

firstPoint = base |> sort(columns: ["_time"]) |> first()
lastPoint = base |> sort(columns: ["_time"]) |> last()

union(tables: [firstPoint, lastPoint])
~~~

Query này tìm first/last trên toàn measurement sau khi gộp series. Nếu cần kiểm tra từng site hoặc sensor, group theo tag đó thay vì group(columns: []). Khoảng range cần bao phủ dữ liệu đang được giữ lại; không giả định epoch start có thể truy vấn mọi dữ liệu nếu retention đã xóa dữ liệu cũ.

## 7. Đếm row và kiểm tra time range trong InfluxDB 3 Core bằng SQL

### 7.1. Tổng row và timestamp đầu/cuối

Trong InfluxDB 3 Core, table tương ứng với measurement và mỗi row biểu diễn một point trong table. Ví dụ:

~~~sql
SELECT
    COUNT(*) AS row_count,
    MIN(time) AS first_time,
    MAX(time) AS last_time
FROM temperature
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

COUNT(*) đếm row trong table, còn MIN(time)/MAX(time) xác định biên thời gian. So sánh cùng table, cùng filter và cùng time bounds ở nguồn/đích. Nếu table chứa nhiều loại point hoặc có tag phân loại, thêm điều kiện lọc tương ứng.

### 7.2. Đếm theo cửa sổ giờ

InfluxDB 3 SQL hỗ trợ DATE_BIN() để chia dữ liệu theo cửa sổ:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time, '2025-01-01T00:00:00Z'::TIMESTAMP) AS hour,
    COUNT(*) AS row_count
FROM temperature
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z'
GROUP BY 1
ORDER BY 1;
~~~

Nếu cần theo site:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time, '2025-01-01T00:00:00Z'::TIMESTAMP) AS hour,
    site,
    COUNT(*) AS row_count
FROM temperature
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z'
GROUP BY 1, site
ORDER BY site, hour;
~~~

InfluxDB 3 Core giới hạn query time range khoảng 72 giờ trong các phiên bản/tài liệu hiện hành. Khi cần xác minh nhiều tuần hoặc nhiều tháng, chia phạm vi thành các lát nhỏ không vượt giới hạn, lưu count từng lát rồi cộng ở phía công cụ đối chiếu. Không bỏ time predicate để cố lấy toàn bộ dữ liệu trong một query vì kết quả có thể rất lớn hoặc bị giới hạn.

### 7.3. Lấy mẫu dữ liệu

~~~sql
SELECT time, site, sensor_id, value, quality
FROM temperature
WHERE time >= '2025-01-03T00:00:00Z'
  AND time <  '2025-01-03T01:00:00Z'
  AND site = 'plant-01'
ORDER BY time
LIMIT 20;
~~~

Chạy trên database đã restore và so sánh với mẫu nguồn đã lưu. LIMIT 20 chỉ lấy mẫu, không dùng để suy ra tổng số row.

## 8. Kiểm tra phạm vi thời gian và khoảng trống

### 8.1. First/last không đủ để chứng minh coverage

Giả sử dữ liệu phải có từ ngày 1 đến ngày 8. Bản restore có timestamp đầu đúng ngày 1 và timestamp cuối đúng ngày 8, nhưng thiếu toàn bộ ngày 4. First/last vẫn có thể đúng.

Vì vậy, kiểm tra ít nhất ba thứ:
1. Timestamp nhỏ nhất và lớn nhất.
2. Count theo các bucket giờ/ngày.
3. Count theo nhóm thiết bị hoặc site quan trọng.

### 8.2. Tính số sample kỳ vọng

Nếu mỗi sensor phát một sample mỗi 60 giây trong 7 ngày liên tục:

\[
SamplesPerSensor = \frac{7 \times 24 \times 60 \times 60}{60} = 10{,}080
\]

Với 100 sensor:

\[
ExpectedPoints = 100 \times 10{,}080 = 1{,}008{,}000
\]

Đây chỉ là số kỳ vọng nếu mọi sensor đều hoạt động suốt kỳ, không có lịch bảo trì và không có sampling jitter làm thay đổi quy tắc ghi. Nếu thiết bị có lịch ngủ, event-driven hoặc downtime được chấp nhận, tính expected count theo lịch thực tế thay vì dùng công thức đều.

### 8.3. Tìm bucket thiếu

Với Flux, dùng aggregateWindow(..., createEmpty: true) để nhìn cửa sổ không có sample. Với InfluxQL, GROUP BY time() và fill(0) có thể giúp nhìn bucket trống trong phạm vi query. Với InfluxDB 3 SQL, DATE_BIN() nhóm row theo giờ; có thể so với lịch bucket kỳ vọng ở phía ứng dụng hoặc dùng gap-fill phù hợp phiên bản.

Không tự động coi count bằng 0 là lỗi:
- Sensor có thể được tắt theo lịch.
- Không có event là hành vi hợp lệ.
- Tag group có thể được tạo giữa kỳ, nên không tồn tại ở bucket đầu.
- Dữ liệu có thể đến muộn sau thời điểm query.
- Retention có thể đã xóa phần đầu kỳ.

### 8.4. Kiểm tra freshness và late arrival

Nếu producer phát event có source timestamp, đối chiếu source time với ingest/queryable time. Một record đến muộn vẫn có timestamp cũ; chỉ kiểm tra timestamp cuối có thể khiến hệ thống tưởng dữ liệu đã đầy đủ. Ghi nhận:
- Source event time.
- Ingest time hoặc thời điểm hệ thống nhận dữ liệu nếu có.
- Watermark mà pipeline đảm bảo đã hoàn tất.
- Late-arrival allowance.

Chỉ nghiệm thu count khi cửa sổ đã qua watermark hoặc đã chờ hết khoảng trễ tối đa theo SLA ingest.

## 9. So sánh trước/sau restore một cách công bằng

### 9.1. So sánh theo cùng measurement và tag filter

Tạo bảng đối chiếu:

| Measurement | Time window UTC | Field đại diện | Count nguồn | Count restore | Chênh lệch | Kết quả |
| --- | --- | --- | ---: | ---: | ---: | --- |
| temperature | 01–08 Jan | value | 1.008.000 | 1.008.000 | 0 | PASS |
| pressure | 01–08 Jan | value | 336.000 | 335.760 | -240 | Investigate |
| machine_state | 01–08 Jan | state_code | 1.008.000 | 1.008.000 | 0 | PASS |

Đây là số liệu ví dụ. Không áp dụng ngưỡng sai lệch chung cho mọi dataset. Với dữ liệu tài chính hoặc audit, có thể yêu cầu exact match; với telemetry có late arrival, cần cutoff và tolerance đã được phê duyệt.

### 9.2. Công thức sai lệch

\[
Difference = RestoredCount - SourceCount
\]

\[
DifferencePercent =
\frac{RestoredCount - SourceCount}{SourceCount} \times 100\%
\]

Nếu source count bằng 0, không chia cho 0; báo riêng là “không có baseline” và kiểm tra schema/time window.

### 9.3. Kiểm tra phân bố, không chỉ tổng

Tổng count bằng nhau vẫn có thể che việc thiếu dữ liệu ở một site và thừa ở site khác. So sánh:
- Count theo site/region.
- Count theo sensor/host quan trọng.
- Count theo từng giờ/ngày.
- Count theo measurement và field.
- First/last timestamp theo nhóm.
- Aggregate values trên từng nhóm.

Nếu workload có cardinality rất lớn, chọn nhóm ưu tiên theo criticality và sampling; không chạy một query exact quá nặng chỉ để có một báo cáo tổng duy nhất.

### 9.4. So sánh aggregate và sample records

Đối với field số, so sánh:
- COUNT, MIN, MAX, MEAN.
- SUM nếu field là delta/count có ý nghĩa cộng dồn.
- Một số timestamp mẫu ở đầu, giữa, cuối.
- Các tag set đại diện và record tại thời điểm đã chọn.

Aggregate không chứng minh từng record giống nhau. Hai tập dữ liệu có cùng count/min/max/mean vẫn có thể khác từng điểm. Với yêu cầu kiểm toán nghiêm ngặt, dùng export có thứ tự ổn định theo measurement/tag/time và so sánh checksum theo batch ngoài InfluxDB; không tải toàn bộ dataset lớn về một query duy nhất.

## 10. Truy vấn smoke test sau restore

### 10.1. Kiểm tra truy vấn ứng dụng

Chọn 5–10 truy vấn thực tế:
- Truy vấn một sensor trong 15 phút.
- Tổng hợp theo site trong 24 giờ.
- Query time range dài dùng cho báo cáo.
- Query tag filter theo region/host.
- Query dashboard có GROUP BY time() hoặc aggregateWindow.
- Query alert/check nếu workload sử dụng.
- Query API bằng token/service account tương ứng.

Ví dụ InfluxQL:

~~~sql
SELECT MEAN("value"), MIN("value"), MAX("value")
FROM "temperature"
WHERE "site" = 'plant-01'
  AND time >= '2025-01-03T00:00:00Z'
  AND time <  '2025-01-03T01:00:00Z'
GROUP BY time(5m) fill(null);
~~~

Ví dụ Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: 2025-01-03T00:00:00Z, stop: 2025-01-03T01:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.site == "plant-01"
    )
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Ví dụ SQL cho InfluxDB 3:

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window,
    AVG(value) AS mean_value,
    MIN(value) AS min_value,
    MAX(value) AS max_value
FROM temperature
WHERE site = 'plant-01'
  AND time >= '2025-01-03T00:00:00Z'
  AND time <  '2025-01-03T01:00:00Z'
GROUP BY 1
ORDER BY 1;
~~~

Các truy vấn phải trả kết quả có nội dung hợp lý, không chỉ HTTP 200 hoặc query status success. So sánh row count, timestamp, aggregate và tag distribution với kết quả nguồn.

### 10.2. Kiểm tra API và quyền truy cập

Xác minh:
- Endpoint đúng host/port/TLS.
- Database/bucket/organization đúng.
- Token/service account có quyền read.
- Query API hoặc client driver đang dùng đúng dialect.
- Dashboard, alert task, Telegraf output và ứng dụng dùng đúng đích sau cutover.

Một restore có thể phục hồi dữ liệu nhưng không phục hồi đúng token, dashboard, task hoặc cấu hình client. Kiểm tra data plane và control plane riêng.

## 11. Những caveat của backup/restore InfluxDB 1.x ảnh hưởng tới phép đối chiếu

### 11.1. Backup theo time range lấy nguyên shard

Trong InfluxDB 1.x, influxd backup với -start hoặc -stop chọn shard có dữ liệu giao với phạm vi thời gian; nó không cắt riêng từng point. Vì vậy sau restore có thể thấy dữ liệu nằm ngoài khoảng yêu cầu. Dữ liệu ngoài biên không tự động chứng minh backup bị sai; hãy đối chiếu count trong cửa sổ yêu cầu và kiểm tra shard interval. https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/

Ví dụ backup portable:

~~~bash
influxd backup -portable \
  -start 2025-01-01T00:00:00Z \
  -stop 2025-01-08T00:00:00Z \
  /backup/telemetry
~~~

Khi nghiệm thu, ghi riêng:
- Requested window: khoảng thời gian cần bảo vệ.
- Restored shard coverage: phạm vi shard được phục hồi.
- Query window: khoảng thời gian dùng để đếm và so sánh.

### 11.2. WAL và cache

Tài liệu InfluxDB 1 OSS nêu influxd backup bỏ qua WAL files và dữ liệu cache trong bộ nhớ. Do đó, các write mới nhất chưa được đưa vào shard snapshot có thể không xuất hiện trong backup. Xác định RPO thực tế bằng mốc dữ liệu đã được bảo vệ, không lấy thời điểm bắt đầu lệnh backup làm cutoff một cách máy móc. https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/

### 11.3. Phiên bản và database đích

- Portable format được hỗ trợ giữa các phiên bản 1.x theo ma trận tương thích của tài liệu.
- Nguồn và đích nên cùng version hoặc chỉ khác minor version theo yêu cầu của release.
- Restore vào database đã tồn tại có thể bị từ chối; dùng -newdb để restore sang tên mới khi cần giữ nguyên database cũ.
- Offline legacy restore có thể ghi đè dữ liệu đích; phải hiểu rõ phạm vi trước khi thực hiện.

Ví dụ restore sang database kiểm thử:

~~~bash
influxd restore -portable \
  -db telemetry \
  -newdb telemetry_restore_check \
  /backup/telemetry
~~~

Sau đó chạy query trên telemetry_restore_check, không query nhầm database nguồn.

## 12. Những caveat của InfluxDB 2.x

### 12.1. Backup và restore bằng CLI

InfluxDB OSS 2.x dùng influx backup để sao lưu data và metadata vào thư mục backup:

~~~bash
influx backup /backup/influxdb-2025-01-08 -t ROOT_TOKEN
~~~

Restore toàn bộ dữ liệu time series:

~~~bash
influx restore /backup/influxdb-2025-01-08
~~~

Restore một bucket sang bucket mới để kiểm tra mà không đụng bucket hiện hữu:

~~~bash
influx restore \
  /backup/influxdb-2025-01-08 \
  --bucket telemetry \
  --new-bucket telemetry_restore_check
~~~

Lệnh restore không thể restore trực tiếp vào bucket đã tồn tại. Khi restore toàn bộ metadata và data, dùng --full; với server mới, cần chuẩn bị operator token đúng theo hướng dẫn restore. https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/

### 12.2. Token hashing từ InfluxDB OSS 2.9

Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Backup có thể không chứa plaintext operator token; full restore cần cung cấp operator token bằng --operator-token với phiên bản CLI hỗ trợ. Lưu token cần cho recovery trong secret manager theo quy trình của tổ chức; không giả định có thể đọc lại plaintext token từ backup sau khi hashing. https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/

### 12.3. Kiểm tra sau restore

- Liệt kê organization và bucket.
- Kiểm tra retention duration.
- Query Flux trên bucket phục hồi.
- Kiểm tra _measurement, _field, tag keys và tag values quan trọng.
- Xác minh task, dashboard, notification endpoint và token/service account theo phạm vi backup.
- Nếu restore sang bucket mới, cập nhật query smoke test trỏ đúng bucket mới.

Restore data thành công nhưng query dùng bucket ID cũ có thể trả rỗng. Luôn xác nhận đích query bằng metadata, không dựa vào tên hiển thị trên dashboard.

## 13. Những caveat của InfluxDB 3 Core và Enterprise

### 13.1. InfluxDB 3 Core: backup object storage thủ công

InfluxDB 3 Core hiện không có built-in backup/restore command. Dữ liệu và metadata được lưu trong object storage. Quy trình manual backup cần sao chép đúng thứ tự:
1. snapshots/
2. dbs/
3. wal/
4. catalog/
5. _catalog_checkpoint

Khi restore, thứ tự là:
1. _catalog_checkpoint
2. catalog/
3. wal/
4. dbs/
5. snapshots/

Phải giữ nguyên cấu trúc node ID/object storage và tuân theo hướng dẫn dừng dịch vụ, quyền file và mount volume. Restore ghi đè dữ liệu đích. https://docs.influxdata.com/influxdb3/core/admin/backup-restore/

### 13.2. Recovery point của InfluxDB 3 Core

Recovery đưa hệ thống về một trạng thái nhất quán tại snapshot mới nhất có trong backup. Dữ liệu ghi sau snapshot có thể không xuất hiện nếu WAL tương ứng đã bị xóa sau thời điểm đó; Parquet file không có snapshot reference sẽ bị bỏ qua. Vì vậy:
- Không mặc định timestamp cuối của bản restore bằng timestamp cuối trước sự cố.
- Ghi nhận snapshot và WAL included trong backup.
- So sánh last timestamp với RPO đã phê duyệt.
- Nếu cần xác minh nhiều tháng, chia SQL query thành các time slice nhỏ; Core giới hạn query range khoảng 72 giờ theo tài liệu hiện hành. https://docs.influxdata.com/influxdb3/core/admin/backup-restore/ https://docs.influxdata.com/influxdb3/core/get-started/query/

### 13.3. InfluxDB 3 Enterprise: storage engine quyết định quy trình

InfluxDB 3 Enterprise có hai trường hợp:
- Cluster đã nâng cấp sang storage engine mới: dùng influxdb3 create backup, influxdb3 status backup, influxdb3 create restore và influxdb3 status restore.
- Cluster vẫn dùng Parquet engine cũ: dùng quy trình copy object storage thủ công theo hướng dẫn riêng.

Ví dụ trên upgraded storage engine:

~~~bash
influxdb3 create backup --name base
influxdb3 status backup --name base

influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

influxdb3 create restore --backup base
influxdb3 status restore
~~~

Backup là bất đồng bộ; phải xác nhận trạng thái completed trước khi tạo incremental backup con. Restore là point-in-time rollback, không phải merge bổ sung; lệnh restore chạy bất đồng bộ trên cluster đang hoạt động và chỉ một restore có thể chạy tại một thời điểm. Các command backup/restore built-in chỉ khả dụng khi cluster đã nâng cấp storage engine và được gọi trên node có compaction role phù hợp. https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/

### 13.4. Query dialect trong InfluxDB 3

InfluxDB 3 Core hỗ trợ SQL và InfluxQL; Flux của InfluxDB 2.x không được hỗ trợ trong Core. Query validation phải dùng cùng dialect với ứng dụng. SQL phù hợp cho COUNT(*), MIN/MAX, DATE_BIN() và đối chiếu theo table. https://docs.influxdata.com/influxdb3/core/query-data/sql/

## 14. Ví dụ nghiệm thu: 100 sensor trong 7 ngày

### 14.1. Dữ liệu kỳ vọng

Giả sử:
- 100 sensor hoạt động liên tục.
- Mỗi sensor ghi một point mỗi phút.
- Measurement temperature có field đại diện value.
- Cửa sổ kiểm tra từ 2025-01-01 00:00 UTC đến trước 2025-01-08 00:00 UTC.

Số sample kỳ vọng mỗi sensor:

\[
7 \times 24 \times 60 = 10{,}080
\]

Tổng:

\[
100 \times 10{,}080 = 1{,}008{,}000\ points
\]

### 14.2. Kết quả restore

Giả sử query trả:
- Source manifest: 1.008.000 value samples.
- Restore: 1.007.400 value samples.

Sai lệch:

\[
1{,}007{,}400 - 1{,}008{,}000 = -600
\]

Tỷ lệ sai lệch:

\[
\frac{-600}{1{,}008{,}000} \times 100 \approx -0.0595\%
\]

Tỷ lệ coverage theo count:

\[
\frac{1{,}007{,}400}{1{,}008{,}000} \times 100 \approx 99.9405\%
\]

Không kết luận ngay là “thiếu ngẫu nhiên 600 điểm”. Hãy group theo sensor_id và time(1h) để tìm vị trí thiếu. Ví dụ sensor A thiếu 6 giờ (360 mẫu), sensor B thiếu 4 giờ (240 mẫu); khi đó tổng chênh lệch đúng 600 và có thể xác định phạm vi bị ảnh hưởng.

### 14.3. Quyết định nghiệm thu

- Nếu backup cutoff trước 00:00 ngày 8 và RPO cho phép mất phần dữ liệu sau cutoff, chỉ đối chiếu tới cutoff thực tế.
- Nếu 600 điểm nằm trong phạm vi đã được xác nhận bảo vệ, cần điều tra shard/WAL, tag filter, field invariant hoặc query.
- Nếu count đúng nhưng quality thiếu 500 value, point count có thể đủ trong khi dữ liệu chất lượng không đầy đủ.
- Nếu count và time coverage đúng nhưng aggregate lệch, cần so sánh sample records và kiểm tra ghi đè/field type.

Chỉ PASS khi sai lệch nằm trong tolerance đã được phê duyệt và các query nghiệp vụ đều hoạt động.

## 15. Lỗi thường gặp khi xác minh sau restore

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Tổng count thấp hơn nguồn | Cutoff khác nhau, WAL/cache không nằm trong backup, field đại diện bị thiếu | Xác định RPO/cutoff, kiểm tra field invariant và so sánh từng time slice |
| Count lớn hơn nguồn | Query range rộng hơn, shard backup lấy dữ liệu ngoài range, retry có timestamp mới | So sánh cùng UTC boundaries và tag filters |
| First/last đúng nhưng dashboard có khoảng trống | Thiếu dữ liệu giữa kỳ | Count theo giờ/ngày và theo sensor |
| Point count đúng nhưng field count thấp | Một field không có trên mọi point hoặc field bị mất | Đối chiếu từng field key riêng |
| Query trả rỗng sau restore | Query nhầm database/bucket/organization/table | Liệt kê metadata và xác nhận query target |
| SQL/Flux query không chạy | Dùng sai dialect hoặc phiên bản | InfluxDB 1.x InfluxQL, 2.x Flux/InfluxQL tùy API, 3 Core SQL/InfluxQL |
| Restore vào bucket/database mới nhưng ứng dụng không thấy data | Client vẫn trỏ đích cũ | Cập nhật datasource và chạy smoke test bằng token thực tế |
| Dữ liệu ngoài time range xuất hiện | InfluxDB 1.x backup chọn nguyên shard | Đối chiếu trong cửa sổ yêu cầu, ghi rõ shard coverage |
| Last timestamp sớm hơn nguồn | RPO, snapshot hoặc WAL boundary | Xác định recovery point và so với RPO |
| Count tăng gấp đôi | Đếm nhiều field hoặc cộng các series bị lặp | Dùng một field đại diện, group theo tag và không cộng field counts |
| Aggregate khác nhưng count giống | Giá trị bị overwrite, kiểu dữ liệu đổi hoặc sai tag mapping | So sánh sample records, min/max/mean và tag distribution |
| Query dài bị timeout/truncate trên Core | Time range lớn hoặc result set quá rộng | Chia thành lát nhỏ, dùng COUNT/DATE_BIN và chỉ chọn cột cần thiết |

## 16. Checklist nghiệm thu sau phục hồi

### Phạm vi và manifest

- [ ] Đúng backup ID, phiên bản nguồn/đích và storage engine.
- [ ] Có thời điểm backup, snapshot, WAL watermark và RPO thực tế.
- [ ] Chốt T_start, T_stop, T_cut theo UTC.
- [ ] Xác định đúng database/bucket/organization/retention.

### Metadata và schema

- [ ] Database/bucket/table/measurement cần thiết tồn tại.
- [ ] Retention policy/duration phù hợp.
- [ ] Field keys và types quan trọng đúng.
- [ ] Tag keys và nhóm tag quan trọng đầy đủ.
- [ ] Query trỏ đúng database/bucket/table sau restore.

### Số lượng và thời gian

- [ ] Định nghĩa rõ point count hay field-value count.
- [ ] Field đại diện có mặt trên mọi point nếu dùng để đếm point.
- [ ] Count nguồn và restore dùng cùng time window, tag filter, field.
- [ ] Count theo giờ/ngày không có gap ngoài dự kiến.
- [ ] First/last timestamp phù hợp RPO và retention.
- [ ] Đã kiểm tra theo site/sensor/host quan trọng.

### Giá trị và query

- [ ] Min/max/mean/sum phù hợp với loại field.
- [ ] Sample records đầu/giữa/cuối khớp.
- [ ] Query dashboard/API thực tế chạy thành công.
- [ ] Token, quyền đọc, task, datasource và client connection được xác minh.
- [ ] Đã thử truy vấn trong phạm vi dài và truy vấn drill-down.

### Quyết định

- [ ] Sai lệch được lượng hóa và có nguyên nhân hoặc được chấp nhận theo policy.
- [ ] Không nhầm dữ liệu ngoài shard window với dữ liệu thiếu.
- [ ] Không nhầm field count với point count.
- [ ] Có bằng chứng query và số liệu được lưu ngoài instance vừa phục hồi.
- [ ] Người sở hữu dữ liệu xác nhận PASS/CONDITIONAL PASS/FAIL.

## 17. Bài tập tự kiểm tra

### Bài 1 — Point và field value

Một point có 4 field. Nếu COUNT(value) trả 1.000.000 thì có thể kết luận có 4.000.000 point không?

**Đáp án:** Không. Đây là một triệu giá trị field value. Một point có nhiều field; không cộng field counts để ra point count.

### Bài 2 — Field đại diện

Vì sao cần chọn field luôn có mặt trên mọi point?

**Đáp án:** COUNT(field) chỉ đếm giá trị không null. Nếu field vắng mặt ở một số point, phép đếm sẽ thấp hơn point count.

### Bài 3 — Time range

Vì sao nên dùng start-inclusive và stop-exclusive?

**Đáp án:** Hai cửa sổ liền nhau không bị đếm trùng timestamp tại ranh giới.

### Bài 4 — Time-based backup v1

Vì sao restore InfluxDB 1.x có thể chứa dữ liệu ngoài phạm vi -start/-stop?

**Đáp án:** Backup chọn toàn bộ shard giao với time range, không cắt từng point.

### Bài 5 — WAL/cache

Backup InfluxDB 1 OSS có bao gồm WAL và in-memory cache không?

**Đáp án:** Không theo tài liệu influxd backup; cần xác định cutoff/RPO thực tế.

### Bài 6 — Flux grouping

Muốn count cho tổng một measurement qua tất cả series, tại sao dùng group(columns: [])?

**Đáp án:** Để gộp các series/table theo một group key rỗng trước khi đếm, thay vì trả count riêng theo từng series.

### Bài 7 — Time coverage

First/last timestamp đều đúng nhưng có thể vẫn thiếu dữ liệu không?

**Đáp án:** Có. Có thể thiếu một giờ hoặc một ngày ở giữa; cần count theo time window.

### Bài 8 — InfluxDB 2 bucket

Restore một bucket sang bucket mới có thể làm query cũ trả rỗng vì sao?

**Đáp án:** Query cũ có thể vẫn trỏ bucket ID/name cũ; cần cập nhật đích query.

### Bài 9 — InfluxDB 3 Core

InfluxDB 3 Core có lệnh backup/restore built-in không?

**Đáp án:** Không theo tài liệu Core hiện hành; cần quy trình manual object-storage theo thứ tự đã quy định.

### Bài 10 — Recovery point Core

Vì sao dữ liệu mới nhất trước sự cố có thể không có sau restore Core?

**Đáp án:** Recovery về snapshot mới nhất trong backup; write sau snapshot có thể vắng nếu WAL tương ứng không còn trong backup.

### Bài 11 — Count đúng, aggregate sai

Nếu count bằng nhau nhưng mean khác, cần kiểm tra gì?

**Đáp án:** Kiểm tra giá trị sample, tag mapping, kiểu field, overwrite và tổng/min/max; count đúng không chứng minh nội dung point giống nhau.

### Bài 12 — Query dialect

Ngôn ngữ query nào phù hợp cho InfluxDB 3 Core?

**Đáp án:** SQL hoặc InfluxQL. Flux của InfluxDB 2.x không được hỗ trợ trong InfluxDB 3 Core.

## 18. Ghi nhớ

- Restore command thành công không thay thế nghiệm thu dữ liệu.
- Point count, field-value count, series count và request count là các đại lượng khác nhau.
- Trong TSM, COUNT(field) đếm non-null field values; chỉ tương đương point count khi field đó có mặt trên mọi point.
- Luôn so sánh cùng measurement, field, tag filters và UTC time window.
- Dùng count theo giờ/ngày và tag group để phát hiện lỗ hổng ở giữa kỳ.
- First/last timestamp đúng chưa đủ; cần kiểm tra continuity và freshness.
- InfluxDB 1.x time-based backup lấy nguyên shard và bỏ qua WAL/cache; có thể thấy dữ liệu ngoài requested range hoặc thiếu write chưa được bảo vệ.
- InfluxDB 2.x restore bucket hiện hữu cần xử lý bucket mapping; full restore còn liên quan metadata/token.
- InfluxDB 3 Core dùng manual object-storage backup/restore; Enterprise có CLI built-in trên storage engine đã nâng cấp và quy trình manual trên Parquet engine cũ.
- InfluxDB 3 Core dùng SQL/InfluxQL, không dùng Flux; chia query dài thành lát phù hợp giới hạn time range.
- Chỉ ký nghiệm thu khi số lượng, thời gian, schema, aggregate và truy vấn nghiệp vụ đều có bằng chứng.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Back up and restore data: backup format, shard-based time ranges, WAL/cache and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/)
2. [InfluxDB 1 OSS — influxd restore command and flags](https://docs.influxdata.com/influxdb/v1/tools/influxd/restore/)
3. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
4. [InfluxDB OSS v2 — Back up data with influx backup](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/)
5. [InfluxDB OSS v2 — Restore data, bucket mapping, full restore and token hashing](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/)
6. [InfluxDB OSS v2 — Flux query guide: filter, group and aggregateWindow](https://docs.influxdata.com/influxdb/v2/query-data/flux/)
7. [InfluxDB OSS v2 — aggregateWindow() reference](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/)
8. [InfluxDB 3 Core — Back up and restore data: object storage order and recovery expectations](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/)
9. [InfluxDB 3 Enterprise — Back up and restore: upgraded engine vs Parquet engine](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/)
10. [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/)
11. [InfluxDB 3 Core — SQL aggregate and selector functions](https://docs.influxdata.com/influxdb3/core/reference/sql/)
12. [InfluxDB 3 Core — Query data and time-range limits](https://docs.influxdata.com/influxdb3/core/get-started/query/)

*Các câu lệnh và giới hạn trong bài được gắn với phiên bản/engine tương ứng. InfluxDB 1.x và 2.x TSM dùng InfluxQL/Flux theo phiên bản; InfluxDB 3 Core hỗ trợ SQL/InfluxQL, không hỗ trợ Flux. Backup/restore của InfluxDB 3 Enterprise phụ thuộc cluster đã nâng cấp storage engine hay còn Parquet engine cũ. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
