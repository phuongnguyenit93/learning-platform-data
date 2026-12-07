# Thực hành chuyển một luồng dữ liệu từ 2.x sang InfluxDB 3

> **Chương:** Thực hành tổng hợp  
> **Kịch bản:** Chuyển một measurement `cpu` đang được Telegraf ghi vào InfluxDB OSS 2.x sang InfluxDB 3 Core. Bài thực hành đi qua kiểm kê nguồn, xuất line protocol, tạo database đích, nhập dữ liệu, đối chiếu kết quả, chuyển Telegraf sang dual-write, cutover và rollback. Các lệnh mẫu dùng PowerShell trên Windows; thay URL, đường dẫn, tên database và biến môi trường theo lab thực tế.

## 1. Kết quả cần đạt

Hoàn thành bài thực hành khi có thể:

1. Xác định chính xác bucket, measurement, retention, tags, fields và time range của luồng đang chạy trên InfluxDB 2.x.
2. Tạo bản export line protocol có thể kiểm tra và tái sử dụng.
3. Tạo database InfluxDB 3 Core với retention phù hợp và nhập đúng timestamp precision.
4. Chứng minh dữ liệu đích khớp nguồn bằng query độc lập theo time range, tag group và field.
5. Cấu hình Telegraf ghi cùng luồng vào cả v2 và v3 trong giai đoạn xác nhận.
6. Chuyển query từ Flux sang SQL hoặc InfluxQL, kiểm tra dashboard/alert phụ thuộc vào luồng.
7. Thực hiện cutover có watermark, tiêu chí PASS/FAIL và phương án rollback.

Mục tiêu là chuyển một luồng dữ liệu đã chọn. Hoàn thành bài không có nghĩa toàn bộ tổ chức, task, dashboard, token và ứng dụng v2 tự động được chuyển sang v3.

## 2. Phạm vi và giả định của lab

### 2.1. Kiến trúc trước và sau

| Thành phần | Trước migration | Sau migration |
|---|---|---|
| Database engine | InfluxDB OSS 2.x (TSM) | InfluxDB 3 Core |
| Collector | Telegraf | Telegraf |
| Measurement/table | `cpu` | `cpu` |
| Database namespace | Organization + bucket `machine_metrics` | Database `machine_metrics` |
| Write protocol | InfluxDB v2 `/api/v2/write` | Native v3 `/api/v3/write_lp` hoặc v2 compatibility |
| Query language | Flux | SQL hoặc InfluxQL |
| Retention giả định | 90 ngày | 90 ngày |

Trong InfluxDB 3 Core, bucket đích tương đương về vai trò lưu trữ với database. Organization của v2 không được mang sang như một cấu trúc organization ở Core. Measurement trở thành table; tags và fields trở thành các cột có kiểu tương ứng; timestamp được lưu trong cột `time`.

### 2.2. Luồng dữ liệu được chọn

Ta dùng Telegraf `inputs.cpu`, chỉ thu tổng CPU để tạo một measurement `cpu`:

- Tags: `host`, `cpu`.
- Fields: `usage_user`, `usage_system`, `usage_idle` và các field CPU khác do plugin phát ra.
- Chu kỳ thu thập minh họa: 10 giây.
- Bucket nguồn: `machine_metrics`.
- Database đích: `machine_metrics`.
- Retention: 90 ngày.

Giữ nguyên measurement và tag keys giúp giảm thay đổi schema cho ứng dụng. Nếu hệ thống thật đang dùng measurement khác, thay tên trong toàn bộ lệnh và query, đồng thời giữ nguyên một mapping duy nhất xuyên suốt lab.

### 2.3. Điều kiện trước khi bắt đầu

- Có quyền đọc bucket v2 và quyền ghi database đích v3.
- InfluxDB OSS 2.x đang hoạt động và có dữ liệu measurement `cpu`.
- Có quyền truy cập thư mục engine của v2 nếu dùng `influxd inspect export-lp`.
- InfluxDB 3 Core và `influxdb3` CLI đã được cài đặt.
- Telegraf đã cài; nếu dùng native output `influxdb_v3`, cần Telegraf 1.38 trở lên.
- Đồng hồ hệ thống đồng bộ NTP; các timestamp trong lab được hiểu là UTC.
- Có nơi lưu export, checksum, query output và migration manifest.

Không đưa token thật vào tài liệu, Git, command history dùng chung hoặc log CI. Dùng biến môi trường/secret store và token có quyền tối thiểu trên tài nguyên lab.

## 3. Hiểu mapping trước khi di chuyển

### 3.1. Mapping dữ liệu

| InfluxDB 2.x | InfluxDB 3 Core | Cách kiểm tra |
|---|---|---|
| Organization | Không có mapping trực tiếp trong Core | Lưu tên org trong manifest để truy vết |
| Bucket `machine_metrics` | Database `machine_metrics` | `SHOW DATABASES` hoặc CLI |
| Measurement `cpu` | Table `cpu` | `SHOW TABLES` |
| Tag `host` | String tag column `host` | `SHOW COLUMNS FROM cpu` |
| Tag `cpu` | String tag column `cpu` | `SHOW COLUMNS FROM cpu` |
| Field `usage_idle` | Typed field column `usage_idle` | Kiểm tra schema và query |
| Field `usage_user` | Typed field column `usage_user` | Kiểm tra schema và query |
| `_time` | `time` | So UTC instant và precision |
| Bucket retention | Database retention | Thiết lập khi tạo database v3 Core |

Line protocol mang measurement/table, tag set, field set và timestamp. Nó không mang đầy đủ metadata của organization, bucket, token, dashboard, task hoặc alert rule. Những thành phần này phải được kiểm kê và cấu hình riêng.

### 3.2. Mapping không đồng nghĩa tương thích query

InfluxDB 3 Core hỗ trợ SQL và InfluxQL. Flux của v2 không được hỗ trợ trong Core. Vì vậy:

- Write workload có thể giữ line protocol và dùng compatibility endpoint để giảm thay đổi.
- Flux query, task, dashboard và alert dựa trên Flux phải được chuyển sang SQL/InfluxQL hoặc một cách xử lý khác.
- Không coi việc dữ liệu đã có trong table `cpu` là bằng chứng query cũ sẽ chạy được.

## 4. Kiểm kê và chụp baseline ở nguồn v2

### 4.1. Khai báo thông tin kết nối

Trong PowerShell, đặt các biến bằng secret của lab:

~~~powershell
$env:INFLUX_V2_URL = "http://localhost:8086"
$env:INFLUX_V2_ORG = "<v2-organization>"
$env:INFLUX_V2_TOKEN = "<v2-read-write-token>"
$env:INFLUX_V2_BUCKET = "machine_metrics"

$env:INFLUXDB3_HOST_URL = "http://localhost:8181"
$env:INFLUXDB3_AUTH_TOKEN = "<v3-admin-or-database-token>"
~~~

Các giá trị trong dấu `<...>` là placeholder, không phải token có thể sử dụng.

### 4.2. Xác nhận bucket và retention

~~~powershell
influx bucket list --host $env:INFLUX_V2_URL --org $env:INFLUX_V2_ORG --token $env:INFLUX_V2_TOKEN
~~~

Ghi lại bucket ID, tên, organization và retention duration. Xác nhận bucket `machine_metrics` có đúng dữ liệu cần chuyển; không lấy nhầm bucket cùng tên trong organization khác.

### 4.3. Kiểm kê measurement, tags và fields

Chạy Flux schema package:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "machine_metrics")
schema.tagKeys(bucket: "machine_metrics")
schema.fieldKeys(bucket: "machine_metrics")
schema.tagValues(
    bucket: "machine_metrics",
    tag: "host"
)
~~~

Lưu kết quả cùng thời điểm kiểm tra. Xác nhận `cpu` là measurement cần chuyển; liệt kê tag keys và field keys thực tế. Nếu `cpu` có thêm tag/field ngoài ví dụ, chúng cũng phải được giữ trong export và được kiểm tra ở đích.

### 4.4. Chọn time range và watermark

Chọn một watermark `W` theo thời điểm nguồn đã hoàn tất ghi dữ liệu, ví dụ `2026-12-01T00:00:00Z`. Ghi rõ:

- `T0`: thời điểm bắt đầu lịch sử cần giữ.
- `W`: mốc cuối của snapshot historical.
- Timezone: UTC.
- Khoảng so sánh: `[T0, W)` — bao gồm `T0`, không bao gồm `W`.
- Grace period cho dữ liệu đến muộn nếu pipeline có late events.

Không lấy giờ trên laptop làm watermark nếu Telegraf/producer có backlog. Dùng event time và trạng thái flush của nguồn để chốt mốc.

### 4.5. Chạy baseline query cho một field luôn có mặt

Với plugin CPU, `usage_idle` là field dùng để đếm số sample trong lab. Chạy query trên cùng time range:

~~~flux
from(bucket: "machine_metrics")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-12-01T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> group(columns: ["host", "cpu"])
    |> count()
~~~

Lưu count theo từng `host` và `cpu`, không chỉ lưu một tổng chung. Nếu `usage_idle` không có trong schema của môi trường thực tế, chọn một field luôn có mặt trên mọi sample và ghi quyết định vào manifest.

### 4.6. Manifest của nguồn

Trước khi export, ghi:

| Thuộc tính | Giá trị lab |
|---|---|
| Source product | InfluxDB OSS 2.x |
| Organization | Giá trị thực của lab |
| Bucket | `machine_metrics` |
| Bucket ID | Lấy từ `influx bucket list` |
| Measurement | `cpu` |
| Tags | `host`, `cpu` và các tag thực tế khác |
| Fields | `usage_idle`, `usage_user` và các field thực tế khác |
| Retention | 90 ngày theo giả định lab; phải xác nhận từ nguồn |
| Time range | `[T0, W)` |
| Timestamp precision | Kiểm tra output export; ghi rõ precision |
| Baseline query | Flux query tại mục 4.5 |

Không tiếp tục nếu chưa biết bucket ID, engine path, retention hoặc measurement cần chuyển.

## 5. Chuẩn bị nơi lưu export và chọn cách lấy dữ liệu

### 5.1. Tạo thư mục làm việc

~~~powershell
New-Item -ItemType Directory -Force -Path .\migration
~~~

Lưu trong thư mục này:

- `cpu.lp`: line protocol export.
- `source-manifest.txt`: thông tin bucket, schema, retention, time range và watermark.
- `source-count.csv`: baseline count theo host/cpu/time window.
- `target-count.csv`: kết quả đối chiếu từ v3.
- `checksums.txt`: checksum của file export và các batch.

Không lưu token trong các file trên.

### 5.2. Export InfluxDB OSS 2.x bằng line protocol

Với InfluxDB OSS 2.x có quyền truy cập engine files, dùng `influxd inspect export-lp`. Công cụ cần bucket ID, engine path và output path. Có thể lọc theo measurement và khoảng thời gian:

~~~powershell
influxd inspect export-lp --bucket-id "<bucket-id>" --engine-path "<path-to-influxdbv2-engine>" --measurement cpu --start "2026-11-01T00:00:00Z" --end "2026-12-01T00:00:00Z" --output-path ".\migration\cpu.lp"
~~~

Ví dụ này xuất measurement `cpu` theo khoảng lịch sử đã chọn. `--start` và `--end` nhận RFC3339. Hãy kiểm tra kết quả thực tế ở hai đầu khoảng và ghi rõ cách công cụ xử lý boundary trong manifest; không giả định các batch export liền nhau sẽ tự động không trùng hoặc không hở.

Lệnh này đọc dữ liệu TSM trên đĩa của bucket. Để có snapshot nhất quán trong lab, ngừng writer theo maintenance plan, chờ Telegraf flush thành công và làm theo quy trình snapshot/inspect phù hợp với deployment trước khi export. Không coi TSM export là cách lấy dữ liệu chưa được flush khỏi cache/WAL của một nguồn đang nhận ghi liên tục.

`influxd inspect export-lp` là cách dành cho OSS có engine files tại chỗ. Với InfluxDB Cloud TSM, người dùng không có engine path trên máy chủ; dùng phương thức query/export được dịch vụ hỗ trợ và chuyển kết quả thành line protocol theo mapping đã kiểm chứng.

### 5.3. Kiểm tra file export

~~~powershell
Get-Item .\migration\cpu.lp | Select-Object Name, Length, LastWriteTime
Get-Content .\migration\cpu.lp -TotalCount 5
Get-FileHash .\migration\cpu.lp -Algorithm SHA256
~~~

Kiểm tra:

- File không rỗng và chứa đúng measurement `cpu`.
- Tags/fields có đúng với schema baseline.
- Timestamp có mặt trên mỗi line; không để server tự gán thời gian hiện tại.
- Field integer vẫn có hậu tố `i` nếu line protocol biểu diễn signed integer.
- String vẫn có dấu quote và ký tự đặc biệt được escape.
- Timestamp precision trong file được xác định rõ trước khi import.

Lưu SHA-256 vào manifest. Checksum giúp chứng minh file/batch không thay đổi giữa export và import; nó không tự chứng minh nội dung trong file giống dữ liệu nguồn.

### 5.4. Kiểm tra số line và điểm dữ liệu

Một line protocol line tương ứng một point được xuất, nhưng không đồng nghĩa với một field value. Point có thể chứa nhiều fields. Vì vậy:

- Không lấy tổng số field values làm point count.
- Chọn một field có mặt trên mọi point, ví dụ `usage_idle`, để đối chiếu số sample.
- So count theo từng tag set `host`/`cpu` và time window.
- Nếu export chia thành nhiều file, kiểm tra tổng số line và các ranh giới time range.

Nếu nguồn có duplicate point identity hoặc field conflict, ghi nhận và xử lý theo quy tắc nghiệp vụ trước khi import; không kỳ vọng replay sẽ tự tái tạo đúng thứ tự ghi cuối cùng ở v3.

## 6. Tạo database đích và ánh xạ retention

### 6.1. Chọn retention trước khi tạo database

Giả định bucket v2 có retention 90 ngày. Tạo database Core với cùng duration:

~~~powershell
influxdb3 create database --host $env:INFLUXDB3_HOST_URL --token $env:INFLUXDB3_AUTH_TOKEN --retention-period 90d machine_metrics
~~~

Trong InfluxDB 3 Core, retention period được đặt khi tạo database và không thể sửa sau đó. Nếu cần đổi retention, phải tạo database mới với duration mong muốn rồi chuyển dữ liệu sang.

Nếu nguồn v2 có retention vô hạn (retention duration bằng 0 trong cấu hình v2), dùng `--retention-period none` ở v3. Không chuyển `0d` của v2 thành `0d` ở v3: trên Core, `0d` làm dữ liệu hết hạn không thể query được. Không bỏ qua bước này vì retention là một phần của semantics dữ liệu.

### 6.2. Xác nhận database đích

~~~powershell
influxdb3 show databases --host $env:INFLUXDB3_HOST_URL --token $env:INFLUXDB3_AUTH_TOKEN
~~~

Xác nhận database `machine_metrics` tồn tại và retention đúng. Core dùng implicit schema mode; table và columns được tạo tự động khi ghi. Schema mode không thể đổi sau khi database đã được tạo.

### 6.3. Kiểm tra khác biệt retention trước khi so count

Khi đối chiếu, chỉ so khoảng thời gian mà cả nguồn và đích đều được phép truy vấn. InfluxDB 3 Core áp retention ở query time; điểm hết hạn có thể bị lọc khỏi query result dù physical deletion chưa hoàn tất. Do đó:

- Không so toàn bộ lịch sử v2 nếu một phần đã hết retention ở đích.
- Dùng cùng `T0`, `W` và retention window cho source/target.
- Lưu rõ mọi khoảng dữ liệu đã loại trừ theo chính sách retention.

## 7. Import line protocol vào InfluxDB 3 Core

### 7.1. Xác nhận timestamp precision

Line protocol có thể ghi timestamp theo giây, mili giây, micro giây hoặc nano giây. InfluxDB 3 Core có thể auto-detect precision ở native v3 endpoint, nhưng migration nên khai báo tường minh để tránh dữ liệu rơi về năm 1970 hoặc bị dịch thời gian.

Trong lab này, sau khi xác nhận export dùng Unix nanoseconds, dùng `ns`:

~~~powershell
influxdb3 write --host $env:INFLUXDB3_HOST_URL --database machine_metrics --token $env:INFLUXDB3_AUTH_TOKEN --precision ns --file .\migration\cpu.lp
~~~

Nếu file được tạo từ nguồn/adapter khác và timestamp là milliseconds, phải dùng `--precision ms`. Không lấy precision từ thói quen của client; hãy kiểm tra giá trị timestamp trong file và manifest.

### 7.2. Chọn hành vi partial write

Native v3 HTTP endpoint `/api/v3/write_lp` mặc định cho phép partial write: các line hợp lệ có thể được ghi dù một số line bị từ chối. Khi import lịch sử cần kiểm soát chặt, có thể gọi API với `accept_partial=false` để từ chối toàn batch nếu có lỗi:

~~~powershell
curl.exe --request POST "$env:INFLUXDB3_HOST_URL/api/v3/write_lp?db=machine_metrics&precision=nanosecond&accept_partial=false" --header "Authorization: Bearer $env:INFLUXDB3_AUTH_TOKEN" --header "Content-Type: text/plain; charset=utf-8" --data-binary "@.\migration\cpu.lp"
~~~

Khi response không thành công, đọc body để biết line number và nguyên nhân. Với `accept_partial=false`, batch bị từ chối toàn bộ; sửa lỗi rồi gửi lại. Nếu dùng endpoint v2-compatible `/api/v2/write`, endpoint đó từ chối toàn batch khi có line lỗi và không hỗ trợ partial writes.

Không dùng `no_sync=true` cho bước import cần xác nhận durability. Mặc định Core chờ WAL persistence trước khi acknowledge; `no_sync=true` trả lời sớm hơn nhưng làm giảm bảo đảm durability.

### 7.3. Import theo batch cho dữ liệu lớn

Với file lớn, chia thành các batch theo time range hoặc kích thước có thể kiểm soát:

1. Chọn các khoảng không chồng lấn, ghi lại start/stop của từng batch.
2. Giữ nguyên timestamp và tag set trong line protocol.
3. Lưu checksum và số line của từng batch.
4. Import một batch, kiểm tra response và query read-back.
5. Chỉ chuyển batch tiếp theo khi batch trước được ghi nhận đầy đủ.

Nếu phải gửi lại batch, chỉ replay khi nội dung giống hệt bản đã xác nhận hoặc đã phân tích duplicate semantics. InfluxDB 3 hợp nhất duplicate theo table/tag set/timestamp; khi cùng field có hai giá trị khác nhau, giá trị được giữ lại không được đảm bảo deterministic.

### 7.4. Xác nhận schema tự sinh

~~~sql
SHOW TABLES;
SHOW COLUMNS FROM cpu;
~~~

Kiểm tra:

- Table `cpu` xuất hiện.
- Tag columns `host` và `cpu` có kiểu string/tag phù hợp.
- Field columns như `usage_idle`, `usage_user` có đúng kiểu số.
- Cột `time` có mặt.
- Không có tag bị ghi nhầm thành field hoặc field bị ghi nhầm thành tag.

Nếu cùng một field key có nhiều kiểu khác nhau trong export, phải giải quyết schema conflict trước khi import toàn bộ dữ liệu.

## 8. Đối chiếu dữ liệu nguồn và đích

### 8.1. Chạy query SQL trên v3

Ví dụ đối chiếu một ngày trong lịch sử:

~~~sql
SELECT
    host,
    cpu,
    COUNT(*) AS point_count,
    AVG(usage_idle) AS avg_idle,
    MIN(usage_idle) AS min_idle,
    MAX(usage_idle) AS max_idle
FROM cpu
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-02T00:00:00Z'
GROUP BY host, cpu
ORDER BY host, cpu;
~~~

`COUNT(*)` đếm row/point trong table. Trong luồng CPU, `usage_idle` được kỳ vọng có mặt trên mỗi sample; nếu schema thực tế có field sparse, hãy so riêng count field và point count, không giả định hai con số luôn bằng nhau.

Chạy bằng CLI:

~~~powershell
influxdb3 query --host $env:INFLUXDB3_HOST_URL --database machine_metrics --token $env:INFLUXDB3_AUTH_TOKEN "SELECT host, cpu, COUNT(*) AS point_count, AVG(usage_idle) AS avg_idle, MIN(usage_idle) AS min_idle, MAX(usage_idle) AS max_idle FROM cpu WHERE time >= '2026-11-01T00:00:00Z' AND time < '2026-11-02T00:00:00Z' GROUP BY host, cpu ORDER BY host, cpu"
~~~

### 8.2. Chạy cùng phạm vi bằng Flux trên v2

~~~flux
from(bucket: "machine_metrics")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> group(columns: ["host", "cpu"])
    |> count()
~~~

Flux `count()` ở đây đếm record của field `usage_idle` trong từng group table. So kết quả với `COUNT(*)` ở v3 chỉ khi field này hiện diện trên mọi point của luồng. Nếu không, dùng field-specific count và query row-level/export để phân biệt.

### 8.3. Giới hạn time range của InfluxDB 3 Core

Tài liệu hiện hành của InfluxDB 3 Core giới hạn query time range khoảng 72 giờ, gồm cả dữ liệu gần và lịch sử. Khi xác minh lịch sử 30 hoặc 90 ngày, chia thành các cửa sổ nhỏ hơn 72 giờ, ví dụ từng ngày. Không gửi một query 90 ngày rồi coi lỗi giới hạn là lỗi migration.

### 8.4. So sánh theo khóa, không chỉ tổng count

Tạo bảng đối chiếu theo `host`, `cpu` và time window:

| Host | CPU tag | Window UTC | Source count | Target count | Delta |
|---|---|---|---:|---:|---:|
| host-a | cpu-total | 00:00–01:00 | 360 | 360 | 0 |
| host-b | cpu-total | 00:00–01:00 | 360 | 359 | -1 |

Với mỗi delta khác 0:

1. Lấy timestamp min/max ở hai bên.
2. Drill-down các timestamp thiếu/thừa.
3. So tag set và field values tại timestamp đó.
4. Kiểm tra line bị reject, retention, batch boundary và duplicate.
5. Ghi nguyên nhân và cách khắc phục; không sửa expected count chỉ để làm PASS.

### 8.5. Kiểm tra giá trị và truy vấn nghiệp vụ

Ngoài count, so:

- Một số timestamp đầu, giữa và cuối của mỗi host.
- Giá trị `usage_idle`, `usage_user` tại cùng timestamp.
- `AVG`, `MIN`, `MAX` theo cùng time window.
- Tập tag values và số nhóm trả về.
- Ngưỡng alert đang dùng, ví dụ `usage_idle < 10`.

Hai query phải có cùng start/stop UTC, tag filters, group keys và quy tắc empty window. Nếu Flux query có `fill()` hoặc `aggregateWindow()`, phải chuyển semantics tương ứng sang SQL/InfluxQL và kiểm tra output, không dịch tên hàm máy móc.

## 9. Chuyển Telegraf sang dual-write

### 9.1. Vì sao dùng dual-write trong giai đoạn xác nhận

Sau khi import lịch sử và xác nhận count/value, tiếp tục ghi cùng một luồng vào v2 và v3 trong một khoảng ngắn. Cách này cho phép so dữ liệu mới theo cùng event time, đồng thời giữ nguồn v2 làm đường rollback.

Trong lab có maintenance window, có thể tạm dừng Telegraf trong lúc export/import lịch sử, sau đó khởi động lại bằng cấu hình dual-write. Với production cần giảm downtime, bắt đầu dual-write trước watermark, chia historical backfill và catch-up thành các khoảng không chồng lấn, rồi đối chiếu từng khoảng trước khi cutover.

### 9.2. Cấu hình Telegraf 1.38 trở lên

Ví dụ dưới đây thu tổng CPU và gửi mỗi metric đến cả InfluxDB v2 và InfluxDB 3 Core:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false
  report_active = false

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_V2_TOKEN}"
  organization = "${INFLUX_V2_ORG}"
  bucket = "machine_metrics"

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "machine_metrics"
~~~

Output `influxdb_v3` dùng native `/api/v3/write_lp` và yêu cầu Telegraf 1.38 trở lên. Token nên được inject từ secret store hoặc environment variable; không hard-code token trong file cấu hình được commit.

### 9.3. Nếu chưa thể nâng Telegraf lên 1.38

Có thể dùng `outputs.influxdb_v2` để ghi vào v3 qua v2 compatibility API. Với output trỏ tới v3 Core, đặt `organization` thành chuỗi rỗng và `bucket` thành tên database v3. Nếu dual-write bằng hai instance của cùng output plugin, mỗi instance phải có URL, token và bucket tương ứng; xác minh cấu hình bằng `telegraf --test` trước khi bật service.

### 9.4. Kiểm tra cấu hình và gửi một batch

Kiểm tra input/plugin và format:

~~~powershell
telegraf --config .\telegraf-migration.conf --test
~~~

Sau đó chạy một lần gather/flush qua các output đã cấu hình:

~~~powershell
telegraf --config .\telegraf-migration.conf --once
~~~

Xác nhận một batch mới xuất hiện trên cả v2 và v3. `--test` giúp xem metric được thu thập; `--once` thực hiện một vòng thu thập và gửi qua output. Đọc log để phát hiện token sai, database sai, HTTP error hoặc write reject.

### 9.5. Tránh duplicate conflict khi backfill và dual-write giao nhau

Điểm được định danh bằng measurement/table, tag set và timestamp. Nếu cùng identity được ghi hai lần với field values khác nhau, InfluxDB 3 không đảm bảo giá trị overwrite nào được giữ lại. Vì vậy:

- Chốt watermark `W` và phân định historical/catch-up/live rõ ràng.
- Tránh import một khoảng thời gian mà Telegraf đang ghi cùng identity nhưng dữ liệu có thể khác.
- Nếu có overlap, chỉ replay payload đã xác minh giống hệt; không dùng replay để cập nhật giá trị cũ.
- Với event/state stream có nhiều thay đổi cùng timestamp/tag set, thiết kế append-only event time hoặc event ID; không dựa vào overwrite.

## 10. Chuyển query và thành phần ứng dụng

### 10.1. Ví dụ chuyển Flux aggregate sang SQL

Flux ở v2:

~~~flux
from(bucket: "machine_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> group(columns: ["host", "cpu"])
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
~~~

SQL tương đương về mục đích trong v3:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 minute', time) AS window_start,
    host,
    cpu,
    AVG(usage_idle) AS avg_idle
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY window_start, host, cpu
ORDER BY window_start, host, cpu;
~~~

Đây là bản chuyển cho cùng phép mean theo cửa sổ một phút và cùng dimensions. Kiểm tra window alignment, timezone, group key và cách xử lý khoảng trống bằng dữ liệu thực tế. Flux `createEmpty: false` không tạo hàng cho cửa sổ rỗng; SQL query trên cũng chỉ trả các nhóm có dữ liệu. Nếu dashboard cần hiển thị zero hoặc carry-forward, phải thiết kế bước fill riêng và test expected output.

### 10.2. Kiểm kê Flux task, dashboard và alert

Trước cutover, lập danh sách các thành phần đang đọc measurement `cpu`:

| Thành phần v2 | Hành động khi sang v3 |
|---|---|
| Flux dashboard query | Viết lại thành SQL/InfluxQL và so output |
| Flux alert/check | Chuyển điều kiện và window logic; test false/true cases |
| Flux task/downsampling | Thiết kế lại bằng scheduler/processing path được hỗ trợ cho edition đích |
| Telegraf write | Dùng native v3 output hoặc v2 compatibility API |
| Ứng dụng dùng v2 client | Kiểm tra endpoint, auth scheme, query language và response format |
| Grafana/data source | Tạo hoặc cập nhật data source, kiểm tra query mode và panel |

Flux đang ở maintenance mode và không được hỗ trợ trong InfluxDB 3. Không thể mang Flux task sang Core như một task đang chạy. Nếu task hiện tại tạo rollup, hãy tính xem v3 query có thể thay thế trực tiếp hay cần một scheduled job bên ngoài; không bỏ task trước khi có kết quả tương đương.

### 10.3. Kiểm tra alert threshold

Ví dụ điều kiện cảnh báo khi CPU idle dưới 10%:

~~~sql
SELECT
    host,
    cpu,
    AVG(usage_idle) AS avg_idle
FROM cpu
WHERE time >= now() - INTERVAL '5 minutes'
GROUP BY host, cpu
HAVING AVG(usage_idle) < 10;
~~~

Test ít nhất ba tình huống:

- Giá trị luôn trên ngưỡng: không cảnh báo.
- Giá trị luôn dưới ngưỡng: cảnh báo.
- Giá trị dao động quanh ngưỡng: kiểm tra window, duration và debounce.

Đảm bảo alert rule mới không đổi đơn vị, time window hoặc group dimensions. So kết quả với rule v2 trong giai đoạn dual-write.

## 11. Cutover, rollback và kết thúc giai đoạn dual-write

### 11.1. Cutover cho lab có maintenance window

Với lab, dùng quy trình dễ quan sát và có thời gian tạm dừng collector:

1. Chốt watermark `W` sau khi Telegraf đã flush thành công.
2. Dừng Telegraf hoặc input producer; ghi nhận thời điểm dừng và batch cuối.
3. Export measurement `cpu` từ v2 và nhập vào database v3.
4. Chạy schema, count, timestamp và value comparison.
5. Cấu hình Telegraf dual-write tới v2 và v3; chạy một batch xác nhận.
6. Chuyển ứng dụng/dashboard/alert sang v3 và theo dõi query/ingest.
7. Giữ output v2 hoạt động trong rollback window.

Lab có thể có một khoảng trống thu thập trong maintenance window. Ghi rõ khoảng trống đó trong report; không tạo timestamp giả để lấp vào.

### 11.2. Cutover cho production cần giảm downtime

Bắt đầu dual-write trước khi backfill, chốt watermark `W` sau khi cả hai output đã xác nhận nhận dữ liệu, rồi export snapshot nhất quán của lịch sử trước `W`. Với OSS v2, kiểm soát TSM/cache/WAL theo quy trình snapshot của deployment; nếu cần đọc dữ liệu đang tiếp tục ghi, dùng API/query export và cơ chế catch-up phù hợp. Import từng batch, đối chiếu các khoảng trước/sau watermark và tránh overlap có field conflict. Không coi export disk-level là bằng chứng đã bao gồm dữ liệu còn trong buffer.

### 11.3. Tiêu chí cho phép chuyển read traffic

Chỉ chuyển dashboard/ứng dụng khi:

- Schema table/tag/field đúng mapping.
- Count theo host/cpu/time window khớp hoặc mọi delta đã được giải thích và phê duyệt.
- Timestamp min/max và các điểm biên đúng.
- Giá trị raw và aggregate nằm trong acceptance criteria.
- Query SQL/InfluxQL thay thế đã được test với cùng time range và group keys.
- Alert threshold đã kiểm tra cả false và true cases.
- Telegraf ghi ổn định vào v3; không có write reject hoặc token/permission error.
- Có rollback owner, thời gian rollback window và trạng thái dual-write rõ ràng.

### 11.4. Rollback

Trong rollback window:

1. Giữ Telegraf ghi vào cả v2 và v3.
2. Nếu query hoặc ingest ở v3 gặp lỗi nghiêm trọng, chuyển read endpoint/dashboard về v2.
3. Giữ lại log, query errors, rejected batches và watermark.
4. Sửa lỗi trên v3 trong môi trường kiểm thử; chạy lại comparison trước khi cutover lần nữa.

Không tắt output v2 ngay sau khi đổi read traffic. Nếu đã ngừng ghi v2, dữ liệu phát sinh sau đó có thể không có sẵn khi rollback; cần kế hoạch reverse-sync/catch-up đã kiểm thử trước khi thực hiện.

### 11.5. Kết thúc rollback window

Chỉ sau khi owner xác nhận v3 ổn định trong thời gian đã định:

- Tắt output v2 trong cấu hình Telegraf.
- Giữ source v2 read-only/standby theo chính sách lưu trữ.
- Lưu manifest, export checksum, query outputs và migration report.
- Cập nhật runbook, dashboard data source, alert routing và tài liệu ứng dụng.
- Lên lịch retire v2 riêng theo quy trình change management; không xóa source ngay sau khi cutover.

## 12. Tài liệu tham khảo chính thức

1. [Migrate from InfluxDB v1 or v2 to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/).
2. [InfluxDB OSS v2: influxd inspect export-lp](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/export-lp/).
3. [InfluxDB 3 Core: write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
4. [InfluxDB 3 Core: influxdb3 write](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/).
5. [InfluxDB 3 Core: create database and retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
6. [Configure Telegraf to write to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
7. [InfluxDB 3 Core: query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
8. [Which InfluxDB 3 should I use? — Flux support and migration](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
