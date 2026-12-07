# Dữ liệu biến mất do retention, thao tác xóa hoặc task sai đích

## 1. Nhận diện đúng kiểu sự cố

Khi dashboard đột ngột không còn dữ liệu, chưa thể kết luận dữ liệu đã bị xóa. Có ba nhóm nguyên nhân thường gặp:

1. **Retention đã hết hạn:** điểm dữ liệu cũ hơn thời gian lưu của retention policy, bucket hoặc database. TSM thường xóa theo shard group; InfluxDB 3 còn lọc điểm hết hạn ngay tại thời điểm query.
2. **Có thao tác xóa:** người vận hành, script, API, task hoặc automation đã gửi lệnh xóa dữ liệu, measurement, table, retention policy hay database.
3. **Task ghi sai đích:** tác vụ vẫn chạy thành công nhưng đọc từ bucket/database này và ghi sang bucket/database khác. Dashboard tiếp tục đọc nguồn cũ nên trông như dữ liệu biến mất.

Một kết quả query rỗng cũng có thể do chọn sai organization, bucket/database, measurement/table, time range, timezone hoặc tag filter. Quy trình đúng là xác định phạm vi trước, sau đó kiểm tra retention, lịch sử delete và đường đi của task. Không đổi retention hoặc chạy thêm lệnh xóa khi chưa thu thập bằng chứng.

## 2. Triage: xác nhận dữ liệu đang thiếu ở đâu

### 2.1. Ghi lại phạm vi chính xác

Trước khi chỉnh cấu hình, ghi lại:

- Phiên bản và edition: InfluxDB 1.x, OSS/Cloud 2.x, InfluxDB 3 Core hay Enterprise.
- Organization, database/bucket, retention policy, measurement/table.
- Khoảng thời gian đang tìm, múi giờ hiển thị và timestamp thực tế.
- Một vài tag quan trọng như `host`, `device_id`, `site`, `region`.
- Thời điểm cuối cùng dữ liệu còn xuất hiện và thời điểm đầu tiên dashboard báo trống.
- Dashboard/query nào bị ảnh hưởng; query trực tiếp trên InfluxDB có cùng kết quả không.

Đừng chỉ lưu tên bucket. Trong InfluxDB 2, hai organization có thể có bucket cùng tên. Cần xác minh cả organization và bucket ID hoặc organization ID khi kiểm tra API, token và task.

### 2.2. Tách lỗi query khỏi lỗi lưu trữ

Thử truy vấn trực tiếp với time range rộng hơn một chút và bỏ bớt filter tag. Với InfluxDB 2.x, ví dụ Flux:

```flux
from(bucket: "raw-telemetry")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-08T00:00:00Z)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> limit(n: 20)
```

Nếu query trực tiếp còn thấy dữ liệu nhưng dashboard không thấy, kiểm tra biến thời gian, timezone, organization, bucket, measurement và tag filter của dashboard. Nếu query trực tiếp cũng rỗng, tiếp tục kiểm tra retention và thao tác xóa.

Với InfluxDB 3, xác nhận query đang gửi đúng database và table. Ví dụ SQL kiểm tra dữ liệu gần đây:

```sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_reading
WHERE time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 20;
```

Tên cột thời gian có thể là `time` hoặc `_time` tùy giao diện SQL/compatibility và schema được dùng. Kiểm tra schema thực tế trước khi thay tên cột trong ví dụ. Nếu query trực tiếp có dữ liệu, lỗi nằm ở lớp query/dashboard hoặc cấu hình đích của ứng dụng.

### 2.3. Dùng dấu thời gian để khoanh vùng

| Quan sát | Hướng điều tra ưu tiên |
|---|---|
| Chỉ dữ liệu cũ mất, dữ liệu mới vẫn đến | Retention, retention policy mặc định, shard group duration |
| Một measurement/table mất hoàn toàn | Lệnh drop measurement/table, đổi tên hoặc task ghi sang tên khác |
| Nhiều measurement trong một bucket/database cùng mất | Xóa bucket/database, drop retention policy hoặc retention quá ngắn |
| Chỉ một site/device mất | Delete predicate theo tag, filter dashboard, task filter |
| Nguồn còn dữ liệu nhưng bucket tổng hợp trống | Task, `to()` sai bucket/org hoặc task không tạo output |
| Query trả rỗng ngay sau khi đổi retention ở InfluxDB 3 | Query-time retention filter, kể cả khi file vật lý chưa bị dọn |
| Lệnh delete báo hoàn tất nhưng dữ liệu vẫn thấy ở InfluxDB 3 Enterprise | Delete bất đồng bộ, compaction chưa áp dụng hoặc known issue ghost rows |

## 3. Kiểm tra retention theo thế hệ InfluxDB

Retention dựa trên timestamp của điểm dữ liệu, không phải thời điểm client gửi điểm. Một job backfill ghi dữ liệu lịch sử vào bucket/database có retention ngắn có thể khiến điểm vừa ingest đã nằm ngoài thời gian lưu.

### 3.1. InfluxDB 1.x: retention policy và shard group

InfluxDB 1.x gắn retention policy (RP) với database. Mỗi RP có duration, shard group duration và có thể được chọn làm mặc định. Trước tiên, xem RP và shard:

```sql
SHOW RETENTION POLICIES ON "telemetry";
SHOW SHARDS;
```

Đối chiếu các thông tin sau:

- RP mà query hoặc write đang sử dụng có đúng RP dự kiến không.
- RP mặc định có vừa bị đổi sang policy ngắn hơn không.
- `DURATION` có ngắn hơn chính sách lưu trữ đã thống nhất không.
- `SHARD DURATION` có dài hơn retention mới không.
- Retention enforcement có bị tắt trong cấu hình không.

Trong InfluxDB OSS 1.x, retention enforcement mặc định bật và kiểm tra mỗi 30 phút. Có thể thay đổi bằng `[retention] enabled` và `check-interval` trong cấu hình (`INFLUXDB_RETENTION_ENABLED`, `INFLUXDB_RETENTION_CHECK_INTERVAL`). Nếu `enabled = false`, RP vẫn tồn tại nhưng việc dọn shard theo retention không diễn ra.

InfluxDB 1.x xóa nguyên shard group khi toàn bộ khoảng thời gian của shard group đã nằm ngoài retention; nó không cắt riêng từng điểm ở ranh giới. Mặc định shard group duration thường là 1 giờ với RP dưới 2 ngày, 1 ngày với RP từ 2 ngày đến 6 tháng, và 7 ngày với RP dài hơn 6 tháng. Vì thế, khi duration RP vừa bị rút ngắn, dữ liệu có thể còn nằm trong shard group cũ cho đến khi cả group hết hạn và vòng kiểm tra tiếp theo chạy.

**Cảnh báo về lệnh phá hủy:** `DROP RETENTION POLICY` xóa vĩnh viễn toàn bộ measurement và dữ liệu trong RP đó. Đừng dùng lệnh này để “làm mới” hoặc sửa duration. Muốn thay đổi retention, dùng `ALTER RETENTION POLICY` sau khi đã kiểm tra database, RP và shard group:

```sql
ALTER RETENTION POLICY "metrics_30d"
ON "telemetry"
DURATION 30d
SHARD DURATION 1d;
```

Đây là ví dụ thay đổi cấu hình, không phải lệnh khôi phục dữ liệu đã bị xóa. Không tự ý thay cả `DURATION` và `SHARD DURATION` trong production nếu chưa đánh giá tác động lên shard group đang tồn tại. Nếu RP bị drop hoặc dữ liệu bị xóa, khôi phục từ backup là hướng phục hồi đáng tin cậy.

### 3.2. InfluxDB 2.x: bucket retention và thời điểm xóa shard

Ở InfluxDB 2.x, retention được đặt ở bucket. Dùng danh sách bucket trong đúng organization để kiểm tra retention và shard group duration:

```bash
influx bucket list --org "$ORG"
```

Kiểm tra bucket mà query đọc và bucket mà ứng dụng/task ghi. Retention enforcement mặc định chạy mỗi 30 phút (`storage-retention-check-interval`). Service xóa shard group, không xóa từng point; chỉ xóa group khi toàn bộ khoảng thời gian của group đã vượt retention.

Ví dụ bucket có retention 3 ngày và shard group duration 1 ngày: dữ liệu cũ hơn 3 ngày có thể vẫn query được cho đến khi shard group chứa nó hoàn toàn nằm ngoài retention và vòng enforcement tiếp theo chạy. Thời gian dữ liệu còn query được có thể kéo dài đến khoảng retention cộng shard group duration, cộng độ trễ của lần kiểm tra tiếp theo. Đây là lý do dữ liệu cũ không biến mất đúng tại một thời điểm chính xác.

Trong InfluxDB 1.x/2.x, retention duration `0` (`0d`) biểu thị lưu vô hạn. Không áp dụng quy tắc này cho InfluxDB 3; cách diễn giải đã thay đổi.

Nếu retention bucket bị đặt ngắn ngoài ý muốn, trước hết xác minh đúng bucket và organization, sau đó cập nhật retention theo quy trình quản trị của môi trường. Việc kéo dài retention không tự khôi phục shard group đã bị retention service xóa. Cần backup để phục hồi phần dữ liệu đã mất.

### 3.3. InfluxDB 3 Core: database retention lọc dữ liệu ngay khi query

InfluxDB 3 Core đặt retention ở cấp database. Mặc định database không hết hạn; có thể đặt retention khi tạo database. Khác với TSM, điểm có timestamp nằm ngoài thời gian lưu bị lọc khỏi query result ngay cả khi file dữ liệu vẫn còn trong object storage chờ retention enforcement service dọn.

Các giá trị retention hợp lệ gồm `1h`, `7d`, `4w`, `1mo`, `90d`, `1y` và `none` (vô hạn). Đơn vị được hỗ trợ là giờ, ngày, tuần, tháng 30 ngày và năm 365 ngày; phút và giây không được hỗ trợ. Thời gian lưu thực tế tối thiểu là `1h`.

Điểm dễ gây mất dữ liệu nhất khi chuyển từ TSM sang InfluxDB 3 là `0d`:

| Cấu hình | InfluxDB 1.x/2.x | InfluxDB 3 Core/Enterprise |
|---|---|---|
| `0d` | Retention vô hạn | Đánh dấu toàn bộ dữ liệu hết hạn ngay tại query time |
| `none` | Không phải cách biểu diễn phổ biến của RP/bucket TSM | Retention vô hạn |
| Không cấu hình | Tùy RP/bucket | Database không hết hạn theo mặc định |

Trong Core, retention period bất biến sau khi tạo database. Nếu database được tạo với duration quá ngắn, không thể sửa trực tiếp duration trên database đó; cần tạo database mới với retention đúng, migrate dữ liệu còn truy cập được và chuyển ứng dụng sang database mới. Việc đổi retention không làm các điểm đã bị lọc ở query time tự xuất hiện lại nếu chúng đã bị dọn vật lý.

### 3.4. InfluxDB 3 Enterprise: database và table retention

Enterprise hỗ trợ retention ở cả database và table:

- Database retention là mặc định cho các table không có retention riêng.
- Table retention ghi đè database retention cho table đó.
- Có thể cập nhật database retention sau khi tạo database.
- Table retention hiện chỉ đặt được khi tạo table; không thể cập nhật sau khi table đã tồn tại.

Ví dụ database giữ 90 ngày nhưng table `metrics` giữ 7 ngày:

```bash
influxdb3 create database \
  --retention-period 90d \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  telemetry

influxdb3 create table \
  --database telemetry \
  --retention-period 7d \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --tags site,device_id \
  --fields temperature_c:float64 \
  metrics
```

Trong ví dụ này, dữ liệu ở `metrics` hết hạn sau 7 ngày; các table khác không có retention riêng vẫn theo 90 ngày. Khi điều tra dữ liệu biến mất ở đúng một table, hãy kiểm tra table retention trước khi kết luận database retention bị sai.

Ở Core và Enterprise, retention filter tại query time; retention enforcement service và compactor dọn file vật lý theo lịch. Vì vậy, “không query thấy” và “file đã bị xóa khỏi storage” là hai trạng thái khác nhau. Đừng suy ra dữ liệu có thể phục hồi chỉ vì file vật lý chưa được compaction dọn.

## 4. Xác định dữ liệu bị xóa thủ công hay tự động

### 4.1. InfluxDB 1.x

Kiểm tra lịch sử thay đổi cấu hình, automation và lệnh quản trị có thể đã chạy:

- `DROP RETENTION POLICY` xóa toàn bộ dữ liệu trong RP.
- `DROP MEASUREMENT` xóa measurement.
- `DROP DATABASE` xóa database và dữ liệu.
- `DELETE` hoặc `DROP SERIES` có thể xóa một phần series/điểm.

Đối chiếu thời điểm dashboard bắt đầu trống với audit log, shell history, script triển khai và log máy chủ. InfluxDB 1.x không có cùng Task API như InfluxDB 2.x; nếu thấy dữ liệu bị chuyển hoặc tái tạo định kỳ, kiểm tra Continuous Query (`SHOW CONTINUOUS QUERIES`) và Kapacitor task riêng.

### 4.2. InfluxDB 2.x: API/CLI delete

InfluxDB 2.10 hỗ trợ xóa theo time range, measurement (`_measurement`) và tag. Không hỗ trợ xóa theo field. Lệnh CLI `influx delete` cần xác định bucket, thời điểm bắt đầu và kết thúc theo RFC3339; có thể thêm predicate để giới hạn measurement/tag:

```bash
influx delete \
  --bucket "raw-telemetry" \
  --start "2025-01-01T00:00:00Z" \
  --stop "2025-01-02T00:00:00Z" \
  --predicate '_measurement="temperature" AND site="plant-a"'
```

Đây là ví dụ lệnh xóa để nhận diện trong audit và tài liệu vận hành; không chạy để thử trên dữ liệu production. Nếu bỏ `--predicate`, toàn bộ điểm trong bucket và khoảng thời gian đã chọn sẽ bị xóa. Predicate chỉ lọc theo measurement và tag, không lọc theo field. Hãy đối chiếu cả bucket lẫn organization trong cấu hình CLI trước khi kết luận một lệnh đã xóa đúng hay sai đích.

API `POST /api/v2/delete` nhận `org` hoặc `orgID`, `bucket` hoặc `bucketID`, `start`, `stop` và predicate tùy chọn. Một delete request thành công làm dữ liệu không còn query được; dữ liệu vật lý vẫn có thể còn trên đĩa cho đến khi compaction chạy. Không coi việc file còn trên disk là cơ chế phục hồi được hỗ trợ.

Để điều tra:

1. Kiểm tra audit log/proxy log, shell history và pipeline automation quanh thời điểm mất dữ liệu.
2. Tìm request `POST /api/v2/delete`, xác minh organization, bucket, start/stop và predicate.
3. Kiểm tra task có gọi API delete hoặc script cleanup có chạy theo lịch không.
4. Nếu xác nhận delete nhầm, ngừng job gây xóa và khôi phục từ backup sang bucket riêng để đối soát trước.

### 4.3. InfluxDB 3 Core và Enterprise: phân biệt xóa row với xóa table/database

Không dùng lệnh SQL `DELETE` theo kiểu cơ sở dữ liệu quan hệ để giả định có thể xóa tùy ý từng row trên mọi edition.

- **Core:** không có tính năng row-level delete theo predicate như Enterprise. Core hỗ trợ xóa table/database (soft delete hoặc hard delete theo lựa chọn); đây là thao tác phạm vi lớn, khiến table/database không còn query được. Không xóa table để loại một khoảng dữ liệu nhỏ.
- **Enterprise:** row-level deletion có trong storage engine nâng cấp, mặc định cho cluster mới từ Enterprise 3.11+. Cluster bắt đầu từ 3.10 trở xuống cần nâng cấp storage engine trước khi dùng.

Với Enterprise, lệnh `influxdb3 delete rows` yêu cầu time scope: `--min-time` (bao gồm mốc đầu), `--max-time` (không bao gồm mốc cuối), hoặc `--all-time`. Predicate chỉ hỗ trợ so sánh bằng tag với chuỗi literal và kết hợp bằng `AND`; không hỗ trợ `OR`, `NOT`, `IN` hay điều kiện trên field. Quyền cần có là `db:<DATABASE_NAME>:delete`.

Row delete là bất đồng bộ. Request được ghi vào object storage; compactor áp dụng khi rewrite run set. Mặc định thao tác có thể chờ tối đa 24 giờ trước khi áp dụng, điều chỉnh bằng `--row-delete-min-age`. Trong thời gian chờ compactor, row vẫn có thể query được. Theo dõi trạng thái bằng:

```sql
SELECT * FROM system.row_deletes;
```

Nếu `system.row_deletes` báo completed nhưng vẫn còn row ở phần ingest tail chưa compact, tài liệu hiện hành ghi nhận known issue ghost rows. Sau khi dữ liệu liên quan đã compact, có thể phải gửi lại delete request và kiểm tra lại row count. Với delete `--all-time` không có tag predicate, nếu `system.row_deletes` trả HTTP 500 thì dùng API `GET /api/v3/row_delete_requests` để kiểm tra trạng thái.

Trước khi chạy delete ở bất kỳ thế hệ nào, phải có bản sao lưu đã kiểm tra, time range chính xác, predicate hẹp nhất có thể và kết quả query count trước thao tác. Không dùng lệnh xóa thử trên database thật.

## 5. Task ghi sai đích trong InfluxDB 2.x

Một Flux task thường có ba phần: task options, nguồn đọc và đích ghi. `from(bucket: ...)` chọn bucket nguồn; `to(bucket: ..., org: ...)` chọn bucket và organization đích. Task có thể kết thúc với trạng thái success dù người vận hành đang kiểm tra nhầm bucket đích.

Ví dụ task downsample:

```flux
option task = {
    name: "downsample_5m",
    every: 1h
}

from(bucket: "raw-telemetry")
    |> range(start: -task.every)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> aggregateWindow(every: 5m, fn: mean)
    |> to(bucket: "telemetry-5m", org: "operations")
```

Khi dữ liệu tổng hợp không xuất hiện, kiểm tra lần lượt:

1. **Nguồn:** `from(bucket:)` có đúng bucket, organization và measurement chứa dữ liệu gốc không?
2. **Khoảng thời gian:** `range(start:)` có bao phủ thời điểm cần xử lý không? Nếu chỉ đọc `-task.every`, task chỉ xử lý cửa sổ đó chứ không tự backfill toàn bộ lịch sử.
3. **Filter/group:** điều kiện measurement/tag và `aggregateWindow()` có vô tình loại hết dữ liệu không?
4. **Đích:** `to(bucket:, org:)` có đúng tên bucket và organization không? Bucket đích có thể nằm ở organization khác hoặc có retention ngắn hơn bucket nguồn.
5. **Quyền:** token của task có quyền đọc nguồn và ghi đích không?
6. **Schema đầu ra:** `to()` cần các cột `_time`, `_measurement`, `_field`, `_value`. Nếu script làm mất các cột cần thiết, dữ liệu không được ghi như mong muốn.

### 5.1. Xem lịch sử và log của task

Trong UI InfluxDB 2.x, vào **Tasks**, mở menu của task và chọn **View Task Runs**; chọn **View Logs** cho từng lần chạy. Với CLI:

```bash
influx task list
influx task run list --task-id "<TASK_ID>"
```

CLI liệt kê run history nhưng không cung cấp đầy đủ log chi tiết. Có thể dùng API:

```text
GET /api/v2/tasks/{taskID}/runs
GET /api/v2/tasks/{taskID}/runs/{runID}/logs
GET /api/v2/tasks/{taskID}/logs
```

Log có trạng thái và thời điểm `scheduledFor`, `startedAt`, `finishedAt`. InfluxDB không cam kết task luôn chạy đúng giây đã lên lịch; lúc bận, run có thể nằm trong queue. Tuy nhiên, task vẫn truy vấn time range như thể nó chạy đúng lịch, không tự dời time range theo thời điểm thực thi. Vì vậy, nếu cửa sổ `range()` quá ngắn hoặc có khoảng trống do task bị tắt, cần backfill riêng thay vì chỉ chờ task chạy lại.

### 5.2. Phân biệt task thành công với dữ liệu đến đúng nơi

Một run có trạng thái success chỉ cho biết script hoàn tất theo cơ chế task; nó không chứng minh dashboard đang đọc đúng bucket. Hãy query trực tiếp cả nguồn và đích:

```flux
from(bucket: "raw-telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> count()
```

```flux
from(bucket: "telemetry-5m")
    |> range(start: -24h)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> count()
```

Nếu nguồn có dữ liệu mà đích không có, kiểm tra task script, run logs, quyền ghi, `to()` và retention của bucket đích. Nếu dữ liệu lại xuất hiện trong một bucket khác, ghi nhận đúng đích trước khi đổi dashboard hoặc chạy backfill để tránh tạo dữ liệu trùng.

### 5.3. Phân biệt cơ chế theo phiên bản

`influx task` và Flux Task API là cơ chế của InfluxDB 2.x/Cloud TSM. InfluxDB 1.x thường dùng Continuous Query và Kapacitor; InfluxDB 3 dùng Processing Engine triggers/plugins. Khi đọc runbook, không áp dụng tên lệnh hoặc API của một thế hệ cho thế hệ khác.

## 6. Quy trình xử lý sự cố từ đầu đến cuối

### Bước 1 — Ngăn sự cố tiếp tục lan rộng

Nếu phát hiện task đang ghi nhầm đích, lưu lại script và run logs rồi tạm dừng task qua giao diện/quy trình quản trị. Nếu phát hiện automation đang xóa nhầm, tạm dừng automation sau khi lưu lại cấu hình và log. Không xóa task hoặc bucket ngay vì có thể mất bằng chứng.

### Bước 2 — Xác minh nơi dữ liệu còn tồn tại

Query trực tiếp database/bucket nguồn, đích và các bucket/database liên quan trong cùng organization. Dùng khoảng thời gian cụ thể, bỏ bớt tag filter và ghi nhận count/min/max timestamp. Kiểm tra cả retention policy, bucket retention, database retention và table retention theo đúng thế hệ.

### Bước 3 — Đối chiếu retention

So sánh timestamp của điểm bị thiếu với retention cutoff. Với TSM, kiểm tra shard group duration và chu kỳ enforcement. Với InfluxDB 3, kiểm tra database/table retention và nhớ rằng query-time filter có thể làm điểm biến mất trước khi file vật lý bị dọn.

### Bước 4 — Đối chiếu lịch sử xóa

Tìm lệnh drop/delete, API request, job cleanup và automation. Xác định phạm vi thực tế: time range, tag predicate, measurement/table, RP, bucket hay database. Đối chiếu với thời điểm cuối cùng dữ liệu xuất hiện.

### Bước 5 — Phục hồi có kiểm soát

- Nếu chỉ sai đích: sửa task/config, chạy thử với một khoảng thời gian nhỏ vào bucket đích thử, xác minh count rồi mới backfill.
- Nếu retention bị đặt ngắn nhưng dữ liệu chưa bị dọn vật lý: kiểm tra trạng thái query-time và khả năng phục hồi theo đúng phiên bản; không hứa hẹn rằng đổi retention sẽ làm dữ liệu hiện lại.
- Nếu dữ liệu đã bị xóa hoặc shard/file đã bị dọn: khôi phục từ backup vào database/bucket mới, đối soát trước rồi mới chuyển consumer.
- Với Enterprise row delete còn pending, xem trạng thái và cân nhắc `influxdb3 cancel row-delete` trước khi compactor áp dụng. Sau khi delete đã được áp dụng, dùng backup để phục hồi.

Không restore đè lên dữ liệu đang hoạt động. Giữ bản gốc để đối chiếu và tránh làm mất thêm dữ liệu phát sinh sau thời điểm backup.

### Bước 6 — Xác nhận khôi phục

Đối chiếu count theo từng khoảng thời gian, min/max timestamp, số measurement/table, số thiết bị/site và các tag quan trọng. Chạy lại query của dashboard và một query kiểm chứng độc lập. Ghi rõ dữ liệu nào được phục hồi từ backup, dữ liệu nào được backfill và khoảng thời gian nào không thể phục hồi.

## 7. Lab: điều tra dữ liệu tổng hợp không xuất hiện

### Bối cảnh

Hệ thống có hai bucket InfluxDB 2.x:

- `raw-telemetry`: dữ liệu cảm biến gốc, retention 90 ngày.
- `telemetry-5m`: dữ liệu trung bình 5 phút, retention 7 ngày.

Dashboard tổng hợp báo không có dữ liệu trong 24 giờ qua, trong khi dashboard dữ liệu gốc vẫn hoạt động.

### Thực hành

1. Query trực tiếp `raw-telemetry` với time range 24 giờ và xác nhận measurement `temperature` có điểm.
2. Query trực tiếp `telemetry-5m`; xác nhận output đang trống.
3. Mở task `downsample_5m`, đọc `from(bucket:)`, `range()`, filter và `to(bucket:, org:)`.
4. Mở task run history, kiểm tra run mới nhất và log; so sánh `scheduledFor` với `startedAt`.
5. Phát hiện task đang ghi vào `telemetry-5m-old` trong organization `archive`, trong khi dashboard đọc `telemetry-5m` ở organization `operations`.
6. Sửa đích ghi trong môi trường thử, chạy task thủ công cho một khoảng nhỏ, query bucket đích và đối chiếu số điểm.
7. Chỉ sau khi kiểm tra đúng organization/bucket và retention mới thực hiện backfill lịch sử còn thiếu.

### Tiêu chí hoàn thành

- Xác định được dữ liệu nguồn còn tồn tại.
- Xác định chính xác organization/bucket đích mà task đã ghi.
- Có run log và bằng chứng query cho thấy dữ liệu xuất hiện ở đích đúng.
- Không xóa bucket cũ trước khi đối soát.
- Dashboard đọc đúng bucket và time range.

## 8. Phòng ngừa tái diễn

### 8.1. Quản lý retention như một hợp đồng dữ liệu

Lập bảng retention theo từng lớp dữ liệu: raw, downsample, event/audit và dữ liệu vận hành. Ghi rõ thế hệ InfluxDB, database/bucket, RP/table, thời gian lưu, shard group duration và người sở hữu. Trước khi rút ngắn retention, tính toán khoảng thời gian dữ liệu sẽ hết hạn và thông báo cho dashboard/consumer liên quan.

Không sao chép nguyên giá trị `0d` từ cấu hình TSM sang InfluxDB 3. Dùng `none` để thể hiện retention vô hạn trong InfluxDB 3. Với Enterprise, nhớ table retention có thể ghi đè database retention và không thể cập nhật sau khi table được tạo.

### 8.2. Bảo vệ thao tác xóa

- Tách quyền read/write/delete; chỉ cấp quyền delete cho tài khoản thực sự cần.
- Yêu cầu time range và predicate hẹp; tránh delete không có predicate trên bucket lớn.
- Lưu audit log cho CLI, API, pipeline và automation.
- Sao lưu trước khi thay đổi retention hoặc chạy delete diện rộng; định kỳ thử restore.
- Dùng bucket/database thử cho thao tác xóa và kiểm tra kết quả trước production.

### 8.3. Kiểm tra task trước khi deploy

- Kiểm tra cặp source/destination (`from` và `to`) cùng organization.
- Dùng tên bucket rõ nghĩa, tránh tên gần giống nhau giữa organization.
- Thêm kiểm thử query count ở bucket đích sau run thử.
- Theo dõi task run failures, thời gian queue và log.
- Định nghĩa rõ cửa sổ `range()` và kế hoạch backfill khi task bị tắt hoặc thiếu run.
- Kiểm tra retention của bucket đích; task có thể ghi thành công nhưng dữ liệu tổng hợp lại hết hạn nhanh hơn nguồn.

## 9. Checklist khi dữ liệu biến mất

- [ ] Đã xác nhận đúng phiên bản và edition InfluxDB.
- [ ] Đã xác nhận organization, bucket/database, RP/table, measurement và time range.
- [ ] Đã query trực tiếp nguồn, bỏ bớt filter để loại trừ lỗi dashboard.
- [ ] Đã kiểm tra timestamp, timezone và việc backfill dữ liệu lịch sử.
- [ ] Đã kiểm tra retention duration, enforcement interval và shard group duration trên TSM.
- [ ] Đã kiểm tra database/table retention và quy tắc `0d`/`none` trên InfluxDB 3.
- [ ] Đã kiểm tra lệnh/API delete, drop RP, drop measurement/table/database và automation.
- [ ] Đã đọc Flux task script, source bucket, destination bucket, organization và token permissions.
- [ ] Đã kiểm tra task run history/logs và so sánh `scheduledFor` với `startedAt`.
- [ ] Đã kiểm tra retention của bucket/database đích.
- [ ] Đã giữ backup và bằng chứng trước khi chạy thao tác sửa/xóa.
- [ ] Đã phục hồi hoặc backfill ở môi trường đích riêng và đối soát trước khi chuyển dashboard.

## 10. Ghi nhớ

- Retention dựa trên timestamp của điểm; backfill dữ liệu cũ có thể khiến điểm hết hạn ngay sau khi ghi.
- InfluxDB 1.x/2.x xóa theo shard group nên thời điểm xóa không nhất thiết trùng chính xác với cutoff.
- InfluxDB 3 lọc dữ liệu hết hạn ngay tại query time; file có thể còn tồn tại cho tới khi retention service/compactor dọn.
- `DROP RETENTION POLICY` trong InfluxDB 1.x xóa toàn bộ dữ liệu của RP; delete API v2 chỉ hỗ trợ time range, measurement và tag, không hỗ trợ field.
- Trong InfluxDB 2.x, kiểm tra cả `from(bucket:)` và `to(bucket:, org:)`; task success không đảm bảo dữ liệu nằm trong bucket mà dashboard đọc.
- InfluxDB 3 Core không có row-level delete như Enterprise. Enterprise row delete cần storage engine nâng cấp và được compactor áp dụng bất đồng bộ.
- Phải xác minh bằng query trực tiếp và đối soát trước khi kết luận dữ liệu đã mất hoặc bắt đầu phục hồi.

## 11. Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — tạo, sửa và xóa retention policy; tác động của `DROP RETENTION POLICY`.
2. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — retention enforcement, shard group duration và thời điểm dữ liệu được drop.
3. [InfluxDB 1 OSS — Configure InfluxDB OSS](https://docs.influxdata.com/influxdb/v1/administration/config/) — bật/tắt retention enforcement và `check-interval`.
4. [InfluxDB OSS 2 — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention, shard group và thời điểm dữ liệu bị xóa.
5. [InfluxDB OSS 2 — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/) — CLI/API delete, predicate và giới hạn không xóa theo field.
6. [InfluxDB OSS 2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/) — Flux task source, transform và destination bằng `to()`.
7. [InfluxDB OSS 2 — View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/) — run history, logs, queue delay và thời gian thực thi.
8. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — database retention, `0d`, `none` và tính bất biến của retention.
9. [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/) — xem, tạo và xóa database; soft delete/hard delete.
10. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention, precedence và compaction.
11. [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/) — row delete, điều kiện storage engine, predicate, trạng thái và known issues.
12. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — thay đổi theo phiên bản và ghi chú về row-delete/compactor của Enterprise.
