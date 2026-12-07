# Flux task trong InfluxDB 2.x: every, cron và offset

> **Chương:** Tổng hợp định kỳ  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; hiểu tags, fields, timestamp, các thế hệ InfluxDB; thực hành thu thập bằng Telegraf, lưu giữ và vận hành.

## 1. Flux task là gì?

Trong InfluxDB OSS 2.x và InfluxDB Cloud (TSM), task là một Flux script được InfluxDB lập lịch để chạy tự động. Script thường đọc dữ liệu từ bucket, lọc theo measurement/tag/field, biến đổi hoặc tổng hợp dữ liệu rồi ghi kết quả sang bucket khác hoặc thực hiện hành động khác.

Một task hoàn chỉnh có bốn phần:

1. **Task options:** tên và lịch chạy (`every` hoặc `cron`, có thể thêm `offset`).
2. **Nguồn dữ liệu:** thường dùng `from()` để đọc bucket.
3. **Xử lý:** `range()`, `filter()`, `aggregateWindow()`, `map()` hoặc phép biến đổi khác.
4. **Đích:** thường dùng `to()` để ghi kết quả sang bucket khác.

Ví dụ use case:

- Downsample metrics từ dữ liệu 10 giây thành trung bình 5 phút.
- Tạo tổng hợp mỗi giờ để dashboard dài hạn query nhanh hơn.
- Phát hiện sensor không gửi số liệu trong khoảng dự kiến.
- Tính số liệu hằng ngày và ghi sang bucket báo cáo.

Task được quản lý bởi task service của InfluxDB. Nó không phải một process Telegraf độc lập và không phải câu query chỉ chạy khi người dùng mở dashboard.

## 2. Cấu trúc option task

Trong Flux, lịch được khai báo bằng option:

```flux
option task = {
  name: "task-name",
  every: 1h,
  offset: 5m,
}
```

Các thuộc tính chính:

| Thuộc tính | Kiểu | Vai trò |
| --- | --- | --- |
| `name` | String | Tên task; bắt buộc |
| `every` | Duration | Khoảng thời gian giữa các lần chạy |
| `cron` | String | Biểu thức cron xác định lịch chạy |
| `offset` | Duration | Trì hoãn thực thi nhưng giữ nguyên query time range |

`every` và `cron` loại trừ nhau: chỉ chọn một trong hai, và phải có ít nhất một. `offset` có thể kết hợp với lịch đã chọn. Không khai báo đồng thời `every` và `cron` trong cùng một task. <sup>[1]</sup>

Task option là một record có thể tham chiếu trong script:

```flux
option task = {
  name: "cpu_rollup",
  every: 1h,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
```

`task.every` là dot notation để đọc thuộc tính `every` của record `task`. Với ví dụ trên, `-task.every` tương đương `-1h`, giúp script tự thích ứng khi thay đổi lịch `every`.

## 3. Lập lịch theo khoảng thời lượng với every

`every` xác định khoảng thời gian giữa các lần task được lên lịch. Giá trị là Flux duration literal như `5m`, `1h`, `12h`, `1d`.

```flux
option task = {
  name: "sensor_rollup_hourly",
  every: 1h,
}
```

### 3.1. Lần chạy đầu tiên

Lịch `every` cũng quyết định thời điểm task bắt đầu lần đầu. Ví dụ theo tài liệu InfluxDB:

- Lưu/schedule task lúc 14:30.
- Đặt `every: 1h`.
- Lần chạy đầu tiên là 15:00, sau đó mỗi giờ tiếp theo.

Do đó, `every: 1h` không có nghĩa “đợi đúng 60 phút từ lúc tạo task rồi mới chạy” trong mọi trường hợp. Scheduler căn theo mốc thời gian của interval. Khi thiết kế báo cáo theo đầu giờ, hãy kiểm tra lần chạy đầu và `scheduledFor` trong run history. <sup>[1]</sup>

### 3.2. Chọn every theo tần suất ingest và mục tiêu tổng hợp

| Mục tiêu | every minh họa | Lý do |
| --- | --- | --- |
| Tổng hợp nhanh cho telemetry tần suất cao | `5m` | Thu kết quả thường xuyên |
| Tổng hợp theo giờ | `1h` | Phù hợp báo cáo/rollup theo giờ |
| Báo cáo ngày | `1d` | Chạy một lần mỗi ngày |
| Dữ liệu ít thay đổi | `1w` | Giảm số lần chạy |

Các giá trị là ví dụ. Không chọn `every` ngắn hơn nhiều so với khả năng ingest hoặc thời gian chạy của script nếu task sẽ đọc và ghi cùng một vùng dữ liệu lặp lại. Lịch quá dày có thể tạo backlog, tăng I/O và khiến kết quả đến muộn.

### 3.3. every và khoảng dữ liệu mà task đọc

Với task chạy mỗi giờ, mẫu phổ biến:

```flux
option task = {
  name: "cpu_5m_rollup",
  every: 1h,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_user"
  )
  |> aggregateWindow(every: 5m, fn: mean)
  |> to(bucket: "cpu_5m", org: "my-org")
```

Mỗi lần chạy, `range(start: -task.every)` đọc khoảng một giờ của task. `aggregateWindow(every: 5m)` tạo các giá trị tổng hợp theo cửa sổ 5 phút trong khoảng đó; task chạy theo nhịp một giờ.

Phân biệt hai khoảng:

- `task.every`: khoảng lịch giữa các lần task chạy và thường là độ dài input window được dùng trong ví dụ.
- `aggregateWindow(every: 5m)`: kích thước từng bucket tổng hợp bên trong một lần chạy.

Hai giá trị không bắt buộc giống nhau. Task có thể chạy mỗi giờ nhưng tổng hợp theo 1 phút, 5 phút hoặc 15 phút.

## 4. Lập lịch theo biểu thức cron

`cron` phù hợp khi cần chạy tại thời điểm cụ thể theo lịch hệ thống, thay vì chỉ chạy sau mỗi khoảng duration. Kiểu dữ liệu là string và scheduler đánh giá biểu thức dựa trên **system time**.

Ví dụ:

```flux
option task = {
  name: "nightly_sensor_report",
  cron: "0 2 * * *",
}
```

Với cron 5 trường thông dụng:

```text
┌───────────── phút (0 - 59)
│ ┌─────────── giờ (0 - 23)
│ │ ┌───────── ngày trong tháng (1 - 31)
│ │ │ ┌─────── tháng (1 - 12)
│ │ │ │ ┌───── thứ trong tuần (0 - 6)
│ │ │ │ │
* * * * *
```

Ví dụ lịch:

| Cron | Ý nghĩa |
| --- | --- |
| `0 * * * *` | Đầu mỗi giờ |
| `*/5 * * * *` | Mỗi 5 phút |
| `0 2 * * *` | Mỗi ngày lúc 02:00 theo system time |
| `30 8 * * 1-5` | 08:30 từ thứ Hai đến thứ Sáu |
| `0 0 1 * *` | Đầu ngày đầu tiên mỗi tháng |

Cron dùng system time của môi trường InfluxDB; không giả định nó tự dùng múi giờ của trình duyệt, Telegraf hoặc `option location` trong Flux. Hãy xác minh timezone của host/dịch vụ và cách scheduler diễn giải lịch trước khi dùng lịch nghiệp vụ theo giờ địa phương. <sup>[1]</sup>

### 4.1. every hay cron?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Chạy đều mỗi 15 phút | `every: 15m` |
| Chạy mỗi giờ | `every: 1h` hoặc `cron: "0 * * * *"` tùy yêu cầu căn giờ |
| Chạy 02:00 mỗi ngày | `cron: "0 2 * * *"` |
| Chạy lúc 08:30 ngày làm việc | `cron: "30 8 * * 1-5"` |
| Chạy sau mỗi 7 ngày tính theo duration | `every: 7d` |

Nếu cần khoảng thời gian đều đặn, `every` thường dễ đọc và có thể dùng `task.every` trong `range()`. Nếu cần giờ/ngày cụ thể, `cron` thể hiện ý định rõ hơn. `task.cron` là biểu thức chuỗi; không có thuộc tính duration `task.every` khi task chỉ được định nghĩa bằng cron.

## 5. Offset: trì hoãn thực thi để chờ dữ liệu đến trễ

`offset` là một duration trì hoãn thời điểm task thực sự chạy, nhưng **giữ nguyên time range gốc của lịch**. Đây là lựa chọn phù hợp khi dữ liệu từ edge device, mạng di động hoặc agent không đến đúng thời điểm.

Ví dụ:

```flux
option task = {
  name: "hourly_late_data_rollup",
  every: 1h,
  offset: 5m,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "environment")
  |> aggregateWindow(every: 5m, fn: mean)
  |> to(bucket: "environment_5m", org: "my-org")
```

Nếu lịch của task là đầu mỗi giờ:

| Mốc | Không offset | Có `offset: 5m` |
| --- | --- | --- |
| Scheduled time | 11:00 | 11:00 |
| Thời điểm task bắt đầu dự kiến | 11:00 | 11:05 |
| Time range của task | 10:00–11:00 | 10:00–11:00 |

Offset không biến query window thành 10:05–11:05. Nó đợi thêm 5 phút để dữ liệu của khoảng 10:00–11:00 có thời gian đến nơi. Tài liệu InfluxDB mô tả đây là lý do phổ biến để dùng offset. <sup>[2]</sup>

### 5.1. Chọn offset theo độ trễ ingest

Đo độ trễ thực tế giữa event timestamp và thời điểm point được ghi vào InfluxDB:

- Nếu phần lớn point đến trong 30 giây, offset 1–2 phút có thể đủ.
- Nếu edge device thường offline ngắn và gửi bù trong 5 phút, offset 5–10 phút có thể phù hợp.
- Nếu dữ liệu có thể trễ hàng giờ, một offset rất lớn làm báo cáo trễ; cân nhắc chạy lại/backfill khoảng thời gian bị ảnh hưởng.

Đây là các ví dụ lựa chọn, không phải giá trị mặc định. Offset chỉ đợi một khoảng đã định; nó không đảm bảo mọi dữ liệu đến muộn đều được bao phủ.

### 5.2. Offset không tự mở rộng time range

Giả sử task chạy mỗi giờ, offset 5 phút và script dùng:

```flux
|> range(start: -task.every)
```

Query vẫn nhắm tới một giờ đã được scheduler xác định. Nó không tự đọc thêm 5 phút phía trước hoặc kéo dài cửa sổ về phía sau. Nếu muốn chủ động đọc rộng hơn để xử lý late data, phải định nghĩa time range phù hợp và có chiến lược chống ghi trùng.

### 5.3. Chọn offset cho cron

`offset` cũng có thể kết hợp với `cron`:

```flux
option task = {
  name: "daily_report",
  cron: "0 2 * * *",
  offset: 10m,
}
```

Task được lên lịch lúc 02:00 và trì hoãn thực thi dự kiến tới 02:10. Time range của task vẫn gắn với mốc scheduled time 02:00. Offset không thay đổi biểu thức cron và không đổi ngày nghiệp vụ của khoảng dữ liệu.

## 6. Timezone, system time và ranh giới ngày

Có hai khái niệm thời gian riêng:

1. **Task scheduler:** `cron` được đánh giá theo system time của môi trường InfluxDB.
2. **Flux windowing:** `option location` điều khiển timezone dùng cho ranh giới các phép window/truncate, nhất là quanh thời điểm chuyển DST; timestamp trong cột `_time` vẫn là UTC.

Ví dụ đặt location cho giờ Việt Nam:

```flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")
```

`option location` không đổi system timezone mà cron scheduler sử dụng. Nếu máy chủ chạy UTC và nghiệp vụ muốn lịch 02:00 theo giờ Việt Nam (UTC+7), cần quy đổi cron theo system time hoặc cấu hình timezone của môi trường theo hướng dẫn vận hành. Không đặt `cron: "0 2 * * *"` rồi mặc định đó là 02:00 tại mọi địa điểm.

### 6.1. Tổng hợp theo ngày lịch bằng cron

Ví dụ task chạy mỗi ngày theo cron, dùng `date.truncate()` để xác định ranh giới ngày theo location:

```flux
import "date"
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

option task = {
  name: "daily_temperature_rollup",
  cron: "0 2 * * *",
  offset: 10m,
}

dayStop = date.truncate(t: now(), unit: 1d)
dayStart = date.truncate(t: now() - 1d, unit: 1d)

from(bucket: "sensors")
  |> range(start: dayStart, stop: dayStop)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1h, fn: mean)
  |> to(bucket: "sensors_hourly", org: "my-org")
```

Trong ví dụ, `dayStart` và `dayStop` là đầu ngày theo `Asia/Ho_Chi_Minh`; dữ liệu được đọc cho ngày lịch trước đó và tổng hợp theo giờ. `date.truncate()` dùng location mặc định từ `option location`. <sup>[3], [4]</sup>

Với cron, không có `task.every` để tự xác định một ngày. Dùng ngày lịch tường minh như trên hoặc một khoảng duration cố định nếu nghiệp vụ thực sự là “24 giờ gần nhất”. Ngày lịch tại timezone có DST có thể dài 23 hoặc 25 giờ; không thay thế ngày lịch bằng `-24h` khi yêu cầu là ranh giới ngày địa phương.

### 6.2. Tương thích phiên bản của timezone.location()

Hàm `timezone.location()` được giới thiệu trong Flux **0.134.0+**. InfluxDB OSS 2.0 đóng gói Flux 0.131.0, vì vậy ví dụ dùng timezone theo tên vùng ở trên không chạy trên OSS 2.0 nguyên bản. Bảng phiên bản Flux chính thức liệt kê OSS 2.1 với Flux 0.139.0; hãy kiểm tra phiên bản Flux runtime thực tế trước khi dùng hàm này. `date.truncate()` có phạm vi phiên bản riêng và được hỗ trợ từ Flux 0.37.0+. <sup>[3], [4], [14]</sup>

## 7. Tạo task và triển khai script

Có thể tạo task từ giao diện InfluxDB, CLI hoặc API. Dù dùng cách nào, script phải chứa task options và query hoàn chỉnh.

### 7.1. Lưu Flux script thành file

Ví dụ file `cpu-rollup.flux`:

```flux
option task = {
  name: "cpu_5m_rollup",
  every: 1h,
  offset: 5m,
}

from(bucket: "telegraf")
  |> range(start: -task.every)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_user"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false,
  )
  |> to(bucket: "cpu_5m", org: "my-org")
```

Script đọc một giờ dữ liệu theo lịch, đợi thêm năm phút để chờ late arrivals, tính mean theo cửa sổ 5 phút rồi ghi kết quả vào bucket khác.

### 7.2. Tạo bằng influx CLI

```bash
influx task create \
  --org my-org \
  --file ./cpu-rollup.flux
```

CLI cần cấu hình host, organization và API token phù hợp. Có thể truyền `--host`, `--org`/`--org-id` và `--token` nếu chưa có active CLI config. <sup>[5]</sup>

### 7.3. Tạo bằng HTTP API

InfluxDB OSS 2.x dùng endpoint `POST /api/v2/tasks`. Request có thể truyền Flux script trực tiếp cùng organization ID, status và mô tả:

```bash
curl --request POST "http://localhost:8086/api/v2/tasks" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "orgID": "YOUR_ORG_ID",
    "status": "active",
    "description": "Downsample CPU mỗi 5 phút",
    "flux": "option task = {name: \"cpu_5m_rollup\", every: 1h, offset: 5m}\n\nfrom(bucket: \"telegraf\") |> range(start: -task.every) |> filter(fn: (r) => r._measurement == \"cpu\" and r._field == \"usage_user\") |> aggregateWindow(every: 5m, fn: mean) |> to(bucket: \"cpu_5m\", org: \"my-org\")"
  }'
```

API trả task đã tạo cùng ID. Lưu task ID để theo dõi run history, cập nhật trạng thái hoặc xóa task khi cần. <sup>[6]</sup>

### 7.4. UI

Trong InfluxDB UI:

1. Mở mục **Tasks**.
2. Chọn tạo task mới.
3. Dán Flux script có `option task`.
4. Kiểm tra name, interval hoặc cron, offset và query.
5. Lưu task và kiểm tra trạng thái active.

UI hiển thị các trường lịch dưới dạng form; nội dung tương ứng vẫn được biểu diễn bằng task options trong Flux.

## 8. Quản lý task sau khi tạo

Task có vòng đời riêng: tạo, kích hoạt, tạm dừng, cập nhật, chạy thủ công, kiểm tra lịch sử và xóa.

### 8.1. Liệt kê task

```bash
influx task list
```

Lệnh hiển thị task cùng ID và trạng thái. Có thể dùng ID để thao tác chính xác với một task thay vì tìm theo tên gần giống. <sup>[7]</sup>

### 8.2. Tạm dừng và kích hoạt lại

Đặt status là `inactive` để ngừng các lần chạy được lên lịch:

```bash
influx task update \
  --id TASK_ID \
  --status inactive
```

Kích hoạt lại:

```bash
influx task update \
  --id TASK_ID \
  --status active
```

Khi cập nhật task, InfluxDB hủy các scheduled runs đã được lên lịch trước đó rồi áp dụng cấu hình mới. Status inactive cũng ngăn việc chạy thủ công qua API task run. <sup>[8]</sup>

### 8.3. Cập nhật script hoặc lịch

Sửa Flux file rồi cập nhật task bằng CLI:

```bash
influx task update \
  --id TASK_ID \
  --file ./cpu-rollup.flux
```

Các task options trong file mới được áp dụng cùng script. Khi đổi `every`, `cron` hoặc `offset`, kiểm tra lại query range; thay đổi lịch mà không đổi `range()` có thể tạo khoảng đọc chồng lấn hoặc bỏ sót. <sup>[8]</sup>

### 8.4. Xóa task

```bash
influx task delete --id TASK_ID
```

Delete task xóa task cùng các bản ghi run, log và label liên quan; InfluxDB hủy các scheduled runs của task. Nếu chỉ muốn tạm dừng, dùng status inactive thay vì delete. <sup>[9]</sup>

## 9. Theo dõi run history và độ trễ scheduler

InfluxDB tạo run record mỗi khi task chạy. Run history chứa thời điểm, trạng thái và logs liên quan. Có thể xem trong UI hoặc qua API.

### 9.1. Scheduler không cam kết chạy đúng giây đã đặt

Task có thể không bắt đầu chính xác ở scheduled time. Khi hệ thống bận, các lần chạy được đưa vào queue và xử lý theo thứ tự. Run log có hai trường cần phân biệt:

- `scheduledFor`: thời điểm task được lên lịch.
- `startedAt`: thời điểm thực tế task bắt đầu.

Thời gian task bắt đầu trễ không làm dịch time range mà task query. Task xử lý khoảng thời gian như thể nó được chạy đúng lịch. <sup>[10]</sup>

### 9.2. Xem run history bằng CLI

```bash
influx task list
influx task run list --task-id=TASK_ID
```

CLI hiển thị lịch sử các lần chạy. Theo tài liệu OSS v2 hiện hành, detailed run logs không được hiển thị đầy đủ qua CLI; dùng UI hoặc API để xem log chi tiết. <sup>[10]</sup>

### 9.3. Xem logs bằng API

```bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs" \
  --header "Authorization: Token $INFLUX_TOKEN"

curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/logs" \
  --header "Authorization: Token $INFLUX_TOKEN"
```

API run history cho biết thời gian scheduled/started và trạng thái. Endpoint logs trả log events của task; có endpoint riêng để lấy log theo một run ID. <sup>[10]</sup>

### 9.4. Chạy thủ công và retry

Có thể yêu cầu chạy task ngay qua UI hoặc API:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{}'
```

Manual run bỏ qua lịch chờ tiếp theo; các scheduled runs vẫn tiếp tục. Điều này có thể tạo hai lần chạy đồng thời nếu task đang có run hoặc lịch mới đến. Trước khi bấm Run Task hoặc gọi endpoint, kiểm tra tính an toàn khi chạy lặp và nguy cơ ghi trùng. <sup>[11]</sup>

Để retry một run cụ thể bằng CLI, cần task đã từng chạy và có run ID:

```bash
influx task run retry \
  --task-id TASK_ID \
  --run-id RUN_ID
```

Để xem trước các failed runs sẽ được retry:

```bash
influx task retry-failed \
  --dry-run
```

Sau khi kiểm tra kết quả dry-run, có thể giới hạn theo task ID bằng `--id TASK_ID` hoặc theo khoảng thời gian bằng `--after`/`--before`. <sup>[11]</sup>

## 10. Độ tin cậy: late data, retry và ghi lặp

Task scheduler là cơ chế lập lịch xử lý, không phải cam kết giao dịch exactly-once cho toàn bộ pipeline. Một task có thể bắt đầu trễ, thất bại, được retry hoặc được chạy thủ công ngoài lịch. Thiết kế script cần tính đến các tình huống này.

### 10.1. Xử lý dữ liệu đến muộn

Giả sử Telegraf ở edge gửi dữ liệu có timestamp 10:00–11:00 nhưng một số point chỉ đến InfluxDB lúc 11:04. Task chạy đầu giờ có thể chưa thấy đủ dữ liệu nếu chạy ngay lúc 11:00. Đặt offset 5 phút sẽ cho dữ liệu thêm thời gian đến trước khi task query cửa sổ 10:00–11:00.

Nếu độ trễ có đuôi dài hơn offset, các point đến sau khi task đã chạy vẫn có thể bị bỏ sót trong rollup. Các lựa chọn:

- Chọn offset theo phân phối độ trễ ingest đo được.
- Thiết kế task backfill một khoảng gần đây có chồng lấn để sửa rollup khi có dữ liệu trễ.
- Chạy một task reconciliation riêng theo ngày/giờ để tính lại khoảng đã đóng.
- Theo dõi độ trễ event time so với ingest time để phát hiện khi offset không còn đủ.

### 10.2. Backfill có chồng lấn cần idempotent

Ví dụ task mỗi giờ nhưng đọc lại 2 giờ gần nhất để bù late data:

```flux
option task = {
  name: "cpu_rollup_with_backfill",
  every: 1h,
  offset: 5m,
}

from(bucket: "telegraf")
  |> range(start: -2h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_user"
  )
  |> aggregateWindow(every: 5m, fn: mean)
  |> to(bucket: "cpu_5m", org: "my-org")
```

Hai lần chạy liên tiếp có thể tạo lại các timestamp tổng hợp nằm trong phần overlap. Hãy xác định rõ cách ghi và identity của point đích (measurement, tag set, field, timestamp), thử chạy lặp cùng một khoảng để bảo đảm kết quả cuối nhất quán. Không cộng dồn kết quả rollup đã ghi ở lần trước nếu script thực tế đang tính lại từ raw input.

### 10.3. Tránh tự đọc lại dữ liệu đầu ra

Nếu task đọc và ghi cùng bucket/measurement, dữ liệu do task tạo có thể bị đọc lại ở lần chạy sau. Điều này dễ gây vòng lặp hoặc double aggregation. Tách bucket raw và bucket rollup, hoặc lọc measurement/field rõ ràng để nguồn không bao gồm output của chính task.

### 10.4. Retry và manual run

Khi task thất bại, kiểm tra run log trước khi retry. Xác định lỗi là transient (network, timeout, downstream tạm thời) hay deterministic (Flux syntax, type mismatch, thiếu quyền). Retry lỗi deterministic sẽ tiếp tục thất bại.

Task có thể chạy lại một khoảng đã xử lý; vì vậy query và destination nên được thiết kế để lần chạy lặp không làm sai tổng. Nếu task gửi thông báo hoặc gọi endpoint bên ngoài, dùng idempotency key hoặc cơ chế deduplicate ở đích.

### 10.5. Task chạy lâu hơn chu kỳ

Nếu thời gian xử lý thường xuyên dài hơn `every`, scheduler có thể có các lần chạy chờ trong queue. Điều này làm `startedAt` trễ so với `scheduledFor`, và backlog có thể tăng nếu năng lực xử lý không theo kịp lịch. Hãy giảm lượng dữ liệu đọc, tối ưu filter/aggregation, giảm tần suất hoặc tách workload thành các task nhỏ hơn.

## 11. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Task không tạo được | Thiếu `name`, hoặc khai báo đồng thời `every` và `cron` | Đặt name và chỉ chọn một kiểu lịch |
| Task chạy sai giờ địa phương | Cron dùng system time, không phải timezone trình duyệt | Kiểm tra timezone máy chủ và quy đổi cron |
| Task chạy sau giờ nhưng bỏ dữ liệu trễ | Chưa có offset hoặc offset ngắn hơn độ trễ ingest | Đo late-arrival distribution và tăng offset/backfill |
| Offset 5m nhưng query vẫn đọc đúng giờ trước | Đây là hành vi đúng: offset giữ nguyên time range | Không cộng offset vào start nếu không chủ đích mở rộng window |
| Script dùng `-task.every` nhưng task chỉ có cron | `task.every` không được định nghĩa | Dùng khoảng thời gian tường minh hoặc tính calendar boundary |
| Tổng hợp ngày bị lệch ranh giới | Dùng 24h cố định thay vì ngày lịch/timezone | Dùng `date.truncate()` và `option location` |
| Task không bắt đầu đúng phút đã đặt | Task service queue hoặc hệ thống bận | So sánh `scheduledFor` với `startedAt`; kiểm tra backlog |
| Chạy thủ công làm trùng lần chạy | Manual run không hủy lịch tiếp theo | Bảo đảm query/destination idempotent; kiểm tra run đang chạy |
| Rollup bị double count | Task đọc cả dữ liệu raw lẫn output rollup hoặc cộng lại kết quả cũ | Tách bucket, lọc measurement và tính lại từ raw |
| Retry tiếp tục thất bại | Lỗi deterministic trong Flux hoặc quyền | Sửa nguyên nhân trước khi retry |
| Không thấy log chi tiết bằng CLI | CLI chỉ hiển thị run history cơ bản | Dùng UI hoặc API task logs |
| Task active nhưng không có output | Query range/filter không khớp, `to()` sai bucket hoặc token thiếu quyền | Chạy query thử, kiểm tra destination và authorization |

## 12. Bài tập tự kiểm tra có đáp án

**Câu 1.** Trong task option, `every` và `cron` có thể khai báo cùng lúc không?  
**Đáp án:** Không. Hai thuộc tính loại trừ nhau; ít nhất một trong hai phải được khai báo.

**Câu 2.** Task được tạo lúc 14:30 với `every: 1h` thì lần đầu chạy khi nào theo ví dụ tài liệu?  
**Đáp án:** 15:00, sau đó mỗi giờ.

**Câu 3.** `cron: "0 2 * * *"` có nghĩa gì?  
**Đáp án:** Chạy lúc 02:00 theo system time của môi trường InfluxDB.

**Câu 4.** Task chạy đầu giờ với `offset: 5m` sẽ đọc khoảng nào nếu dùng `range(start: -task.every)` và `every: 1h`?  
**Đáp án:** Khoảng một giờ gốc kết thúc tại scheduled time; task bắt đầu trễ 5 phút nhưng query window không dịch thêm 5 phút.

**Câu 5.** `option location = timezone.location(name: "Asia/Ho_Chi_Minh")` có đổi timezone của cron scheduler không?  
**Đáp án:** Không. Nó ảnh hưởng ranh giới window/truncate trong Flux; cron vẫn dựa trên system time.

**Câu 6.** Vì sao task chạy mỗi giờ nhưng `aggregateWindow(every: 5m)`?  
**Đáp án:** `every` trong task là tần suất chạy; `aggregateWindow` là độ phân giải của từng bucket kết quả trong một lần chạy.

**Câu 7.** Scheduler có đảm bảo task bắt đầu chính xác ở scheduled time không?  
**Đáp án:** Không. Task có thể vào queue khi hệ thống bận; kiểm tra `scheduledFor` và `startedAt`.

**Câu 8.** Có thể dùng `task.every` trong task chỉ khai báo cron không?  
**Đáp án:** Không. Cron không cung cấp thuộc tính duration `task.every`; dùng khoảng thời gian hoặc calendar boundary tường minh.

**Câu 9.** Vì sao task backfill có overlap cần thiết kế idempotent?  
**Đáp án:** Cùng một timestamp đích có thể được ghi lại ở nhiều lần chạy; nếu lần chạy sau cộng thêm kết quả cũ, rollup sẽ double count.

**Câu 10.** Manual run có thay thế scheduled run kế tiếp không?  
**Đáp án:** Không. Manual run bỏ qua lịch để chạy ngay; scheduled runs vẫn tiếp tục và có thể tạo concurrent runs.

## 13. Phạm vi phiên bản và khi chuyển sang InfluxDB 3

Các task trong bài này dùng Flux task service của **InfluxDB OSS 2.x** và **InfluxDB Cloud (TSM)**. Tài liệu task options, CLI `influx task` và API `/api/v2/tasks` thuộc API/task model v2.

Flux hiện ở maintenance mode và không được hỗ trợ chính thức trong InfluxDB 3. Không thể chuyển nguyên Flux task từ v2 sang InfluxDB 3 rồi kỳ vọng scheduler v3 thực thi nó. Khi migrate:

- Chuyển logic query/aggregation sang SQL hoặc InfluxQL phù hợp.
- Chuyển lịch và orchestration sang cơ chế bên ngoài hoặc dịch vụ xử lý phù hợp với sản phẩm v3 đang dùng.
- Kiểm tra lại retention, database/bucket model, write API và semantics của aggregate.
- Đối chiếu kết quả rollup giữa v2 và v3 trên cùng một tập dữ liệu mẫu trước khi cutover.

Nếu đang vận hành hệ thống v2 ổn định và phụ thuộc Flux tasks, InfluxDB 2 OSS vẫn là lựa chọn được hỗ trợ cho workload cần Flux. Không coi các ví dụ `influx task` ở đây là lệnh quản lý task của InfluxDB 3. <sup>[12], [13]</sup>

## 14. Checklist thiết kế và vận hành Flux task

- [ ] Xác minh đang dùng InfluxDB OSS 2.x hoặc Cloud TSM, không nhầm với InfluxDB 3.
- [ ] Đặt `name` duy nhất và có ý nghĩa.
- [ ] Chọn đúng một trong `every` hoặc `cron`.
- [ ] Dùng `every` cho nhịp duration; dùng `cron` cho giờ/ngày cụ thể theo system time.
- [ ] Chọn `offset` theo độ trễ ingest đo được; hiểu offset giữ nguyên query window.
- [ ] Dùng `task.every` trong `range()` khi task được định nghĩa bằng every.
- [ ] Với cron, định nghĩa rõ time range; dùng `date.truncate()` khi cần ranh giới ngày lịch.
- [ ] Phân biệt system timezone của scheduler với `option location` của Flux windowing.
- [ ] Kiểm tra scheduled time và actual start time qua `scheduledFor`/`startedAt`.
- [ ] Theo dõi run history, logs, failure và queue delay.
- [ ] Thiết kế destination và backfill idempotent; tránh task đọc lại output của chính nó.
- [ ] Trước manual run hoặc retry, kiểm tra nguy cơ concurrent runs và ghi trùng.
- [ ] Nếu cần chuyển sang InfluxDB 3, viết lại logic Flux và orchestration thay vì mang task v2 sang nguyên trạng.

### Tài liệu tham khảo chính thức

1. [InfluxDB OSS v2 — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/): `name`, `every`, `cron`, `offset`, quan hệ loại trừ và cách scheduler xác định lần chạy đầu.
2. [InfluxDB OSS v2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/): cấu trúc task, `task.every`, range, aggregateWindow, offset và destination.
3. [Flux — date.truncate()](https://docs.influxdata.com/flux/v0/stdlib/date/truncate/): xác định ranh giới thời gian theo duration và location.
4. [Flux — timezone package](https://docs.influxdata.com/flux/v0/stdlib/timezone/): timezone location và ảnh hưởng của DST lên window boundaries.
5. [InfluxDB OSS v2 — Create a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/create-task/): tạo task bằng CLI và API.
6. [InfluxDB OSS v2 — Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/): POST `/api/v2/tasks`, task properties và response.
7. [InfluxDB OSS v2 — influx task list](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/task/list/): liệt kê task và tìm ID.
8. [InfluxDB OSS v2 — Update a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/update-task/): cập nhật script, status active/inactive và lịch.
9. [InfluxDB OSS v2 — Delete a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/delete-task/): xóa task và các bản ghi liên quan.
10. [InfluxDB OSS v2 — View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/): queue delay, `scheduledFor`, `startedAt` và log API.
11. [InfluxDB OSS v2 — Run a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/run-task/): manual run, retry và endpoint task runs.
12. [The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): trạng thái maintenance và việc Flux không được hỗ trợ trong InfluxDB 3.
13. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): phạm vi query language và định hướng chuyển từ InfluxDB 2 sang 3.
14. [Flux versions in InfluxDB](https://docs.influxdata.com/flux/v0/influxdb-versions/): đối chiếu Flux runtime theo từng bản InfluxDB OSS/Cloud.

**Ghi nhớ:** `every` chạy theo khoảng duration; `cron` chạy theo system time; hai lựa chọn loại trừ nhau. `offset` trì hoãn thực thi để đợi dữ liệu đến trễ nhưng giữ nguyên time range theo lịch. Scheduler có thể bắt đầu muộn, vì vậy phải theo dõi run history và thiết kế task an toàn khi retry/backfill. Các Flux task này thuộc InfluxDB 2.x/Cloud TSM; InfluxDB 3 không hỗ trợ Flux chính thức.
