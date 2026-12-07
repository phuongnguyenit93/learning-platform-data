# Tham số hóa và tái sử dụng task bằng cơ chế phù hợp InfluxDB 2.x

> **Chương:** Tổng hợp định kỳ. **Phạm vi:** Thiết kế task Flux có thể cấu hình và tái sử dụng trong InfluxDB OSS 2.x. Bài tập trung vào bốn lớp: task options điều khiển lịch chạy; biến Flux cấu hình nguồn, đích và điều kiện nghiệp vụ; hàm Flux gom phần xử lý lặp lại; và template/clone hoặc file Flux có quản lý phiên bản để tạo nhiều task tương tự. Phần cuối phân biệt Invokable Scripts và scriptParameters của InfluxDB Cloud (TSM), vì đây không phải khả năng của InfluxDB OSS 2.x.

## 1. Vì sao cần tham số hóa task?

Một hệ thống giám sát có thể cần tổng hợp CPU theo giờ cho nhiều host, tổng hợp nhiệt độ theo 5 phút cho nhiều nhà máy, hoặc ghi kết quả sang các bucket khác nhau theo môi trường. Nếu mỗi task chứa một bản sao Flux gần như giống nhau, việc đổi measurement, field, bucket hoặc chu kỳ tổng hợp sẽ buộc người vận hành sửa nhiều script.

Tham số hóa giúp tách những giá trị thay đổi theo từng triển khai khỏi logic xử lý. Tái sử dụng giúp một phép biến đổi được áp dụng nhất quán cho nhiều task. Trong InfluxDB OSS 2.x, cần hiểu đúng các cơ chế:

- **Task options** (`name`, `every`, `cron`, `offset`) mô tả tên và lịch chạy. Script có thể đọc các giá trị này qua record `task`.
- **Flux variables** ở đầu script giữ các cấu hình nghiệp vụ như bucket, measurement, field, host, cửa sổ tổng hợp và bucket đích.
- **Flux functions** đóng gói phép lọc hoặc biến đổi để gọi lại trong cùng script.
- **Task templates và Clone** trong UI giúp tạo các task riêng từ một mẫu có sẵn.
- **File Flux trong source control** giúp dùng một bản nguồn, sinh hoặc triển khai nhiều task có cấu hình khác nhau.

Lưu ý quan trọng: InfluxDB OSS 2.x không có cơ chế truyền object tham số tùy ý vào mỗi lần chạy task như `scriptParameters` của InfluxDB Cloud (TSM). Không nhầm task options với tham số nghiệp vụ và không sao chép ví dụ Cloud vào OSS.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt task options với các biến cấu hình của Flux.
- Dùng `task.every` để xác định time range phù hợp chu kỳ chạy.
- Dùng `task.offset` để chờ dữ liệu đến trễ mà vẫn xử lý đúng cửa sổ lịch.
- Tạo Flux function nhận tham số để tái sử dụng phần lọc và tổng hợp.
- Tạo nhiều task OSS từ file Flux, API hoặc UI template/clone.
- Quản lý cấu hình theo môi trường mà không sửa logic xử lý nhiều lần.
- Nhận biết Invokable Scripts và `scriptParameters` là tính năng InfluxDB Cloud (TSM).

## 2. Mô hình task trong InfluxDB OSS 2.x

Task trong InfluxDB 2.x là một Flux script được lập lịch để lấy dữ liệu, biến đổi rồi ghi kết quả hoặc thực hiện hành động khác. Một task thường có bốn phần:

1. Task options: tên và lịch.
2. Data source: bucket, time range và filter.
3. Processing: aggregate, map, join hoặc các phép biến đổi.
4. Destination: bucket/measurement hoặc đầu ra khác.

Ví dụ tối giản:

```flux
option task = {
    name: "downsample_cpu_hourly",
    every: 1h,
    offset: 5m,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
    |> to(bucket: "cpu_hourly", org: "operations")
```

Task chạy mỗi giờ, chờ thêm 5 phút để dữ liệu đến trễ có thời gian được ghi, sau đó xử lý cửa sổ một giờ theo lịch và tổng hợp thành các bucket 5 phút.

Không phải mọi task đều cần `offset`; nếu nguồn dữ liệu đến đúng giờ, có thể để `offset: 0m` hoặc bỏ thuộc tính này.

## 3. Task options: tham số hóa lịch chạy

### 3.1. Các task options được hỗ trợ

Trong InfluxDB OSS 2.x, task options gồm:

| Option | Kiểu | Ý nghĩa |
|---|---|---|
| `name` | String | Tên task, bắt buộc |
| `every` | Duration | Khoảng lặp định kỳ |
| `cron` | String | Biểu thức cron theo system time |
| `offset` | Duration | Trì hoãn lần thực thi sau thời điểm lịch đã đến |

`every` và `cron` loại trừ lẫn nhau; phải khai báo ít nhất một trong hai. `offset` là tùy chọn.

Ví dụ chạy mỗi 15 phút:

```flux
option task = {
    name: "temperature_rollup_15m",
    every: 15m,
}
```

Ví dụ chạy đầu mỗi giờ bằng cron:

```flux
option task = {
    name: "temperature_rollup_hourly",
    cron: "0 * * * *",
}
```

Cron được đánh giá theo system time của máy chủ. Khi cần lịch cố định theo giờ địa phương, hãy xác định timezone của host và kiểm tra hành vi khi đổi giờ mùa hè; không mặc định cron tự dùng timezone của trình duyệt.

### 3.2. Dùng task.every làm time range

InfluxDB đưa các task options vào record `task`, vì vậy script có thể tham chiếu `task.every`:

```flux
option task = {
    name: "cpu_rollup_hourly",
    every: 1h,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
```

Nếu `task.every` là `1h`, `range(start: -task.every)` tương đương `range(start: -1h)`. Khi đổi chu kỳ chạy thành `30m`, time range tự thay đổi theo mà không phải sửa thêm literal trong script.

Đây là cách tái sử dụng task options quan trọng nhất: cùng một biến lịch điều khiển cả tần suất thực thi và độ rộng dữ liệu cần đọc.

Không phải lúc nào `every` cũng bằng độ rộng aggregate window. Ví dụ task chạy mỗi giờ nhưng tổng hợp thành các cửa sổ 5 phút:

```flux
option task = {
    name: "cpu_rollup_5m_each_hour",
    every: 1h,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

Task options `every` là nhịp chạy và time range; `aggregateWindow(every: 5m)` là độ phân giải của kết quả.

### 3.3. Dùng offset cho dữ liệu đến trễ

`offset` trì hoãn thực thi nhưng giữ nguyên time range theo lịch gốc. Ví dụ:

```flux
option task = {
    name: "sensor_rollup_hourly",
    every: 1h,
    offset: 10m,
}
```

Task được chạy sau thời điểm đầu giờ 10 phút, nhưng cửa sổ `range(start: -task.every)` vẫn tham chiếu khoảng một giờ theo lịch task, thay vì trượt thêm 10 phút về phía hiện tại.

Dùng offset khi:

- Gateway/edge device gửi dữ liệu chậm.
- Telegraf có buffer hoặc batch được flush không đúng nhịp.
- Nguồn dữ liệu có độ trễ ingest đã biết.

Offset không bảo đảm tất cả dữ liệu trễ đều đã tới. Nếu độ trễ có thể dài hơn offset, cần thiết kế backfill/reprocessing riêng hoặc tăng offset sau khi đo thực tế.

### 3.4. Task options không phải tham số nghiệp vụ tùy ý

`task.every` và `task.offset` là giá trị của task options. Chúng không tự tạo các biến như `sourceBucket`, `hostName`, `measurementName` hoặc `threshold`. Các giá trị nghiệp vụ cần khai báo thành biến Flux trong script hoặc được cung cấp qua cơ chế riêng của nền tảng.

| Nhu cầu | Cơ chế trong OSS 2.x |
|---|---|
| Đổi lịch chạy | `every` hoặc `cron` |
| Trì hoãn để chờ dữ liệu | `offset` |
| Dùng lại time range theo lịch | `task.every` |
| Đổi bucket/measurement/host/field | Biến Flux trong script |
| Dùng lại logic lọc/tổng hợp | Flux function |
| Tạo task khác từ một mẫu | UI template/clone hoặc file Flux |
| Truyền params object lúc tạo task qua API | Không có trong API task OSS 2.x |

## 4. Biến Flux: cấu hình phần nghiệp vụ

### 4.1. Khai báo cấu hình tập trung

Đặt các giá trị thường thay đổi ở đầu script:

```flux
sourceBucket = "telegraf"
destinationBucket = "cpu_rollups"
measurementName = "cpu"
fieldName = "usage_user"
hostName = "server-01"
windowEvery = 5m
```

Sau đó sử dụng biến ở các bước:

```flux
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == measurementName and
        r._field == fieldName and
        r.host == hostName
    )
    |> aggregateWindow(every: windowEvery, fn: mean, createEmpty: false)
    |> to(bucket: destinationBucket, org: "operations")
```

Khi cần triển khai cho host khác, thay `hostName` và tên task; khi cần đổi nguồn/đích, thay bucket variables. Logic pipeline vẫn giữ nguyên.

### 4.2. Biến là cấu hình của bản script đã lưu

Trong OSS 2.x, các biến trên là giá trị nằm trong Flux script. Khi tạo task, server lưu script đó. Chúng không tự trở thành các tham số runtime có thể thay đổi bằng cách gửi JSON mỗi lần task chạy.

Nếu muốn chạy cùng logic với ba host:

- Tạo ba task độc lập từ cùng một file/mẫu.
- Mỗi bản có `name` và `hostName` riêng.
- Mỗi task có thể có cùng `every`, `offset`, bucket và phép tổng hợp.
- Theo dõi trạng thái và lịch chạy từng task riêng.

Không dùng một task duy nhất rồi kỳ vọng truyền một `hostName` khác nhau ở mỗi scheduled run trong InfluxDB OSS 2.x.

### 4.3. Tránh thay chuỗi bằng cách nối text tùy tiện

Nếu sinh Flux từ script bên ngoài, hãy dùng template có kiểm soát:

- Chỉ cho phép bucket, measurement, field và host thuộc danh sách cấu hình hợp lệ.
- Escape chuỗi Flux đúng cú pháp trước khi sinh script.
- Không nối dữ liệu người dùng trực tiếp vào biểu thức Flux.
- Giữ template và các file cấu hình trong source control.
- Kiểm tra script sau khi render trước khi gửi tới InfluxDB.

Flux string literal dùng dấu ngoặc kép; giá trị chứa dấu ngoặc kép hoặc ký tự escape cần được xử lý đúng. Không xem việc thay chuỗi trong shell là parameter binding an toàn.

## 5. Flux function: đóng gói logic để tái sử dụng

### 5.1. Tạo function nhận tham số

Flux hỗ trợ user-defined function. Với pipeline, dùng tham số đầu tiên dạng `tables=<-` để nhận stream từ pipe-forward operator:

```flux
filterTarget = (tables=<-, measurementName, fieldName, hostName) =>
    tables
        |> filter(fn: (r) =>
            r._measurement == measurementName and
            r._field == fieldName and
            r.host == hostName
        )
```

Hàm trên nhận ba giá trị cấu hình và một stream bảng. Nó chỉ đóng gói logic lọc; nguồn, time range, tổng hợp và đích vẫn do task quyết định.

Gọi function trong pipeline:

```flux
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filterTarget(
        measurementName: measurementName,
        fieldName: fieldName,
        hostName: hostName,
    )
```

### 5.2. Đóng gói bước tổng hợp

Có thể tạo một function riêng để dùng lại cấu hình aggregate window:

```flux
rollup = (tables=<-, windowEvery, aggregateFn) =>
    tables
        |> aggregateWindow(
            every: windowEvery,
            fn: aggregateFn,
            createEmpty: false,
        )
```

Gọi hàm:

```flux
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filterTarget(
        measurementName: measurementName,
        fieldName: fieldName,
        hostName: hostName,
    )
    |> rollup(windowEvery: windowEvery, aggregateFn: mean)
```

Hàm nhận `aggregateFn` như một function value. Có thể truyền `mean`, `max`, `min` hoặc một function phù hợp với kiểu dữ liệu và yêu cầu nghiệp vụ.

### 5.3. Phạm vi tái sử dụng của function

Function định nghĩa ở đầu script có thể được gọi nhiều lần trong chính script đó. Nó không tự trở thành một module dùng chung cho mọi task độc lập chỉ vì có cùng tên.

Để chia sẻ code giữa nhiều task OSS:

- Dùng một file Flux template trong source control và tạo các bản task theo cấu hình.
- Dùng UI template hoặc clone task để khởi tạo tài nguyên tương tự.
- Nếu tổ chức có quy trình build/deploy, sinh file Flux từ một template và bộ cấu hình theo môi trường.

Đừng giả định OSS task engine tự tải một file function tùy ý từ filesystem ở mỗi lần chạy. Một task được lưu dưới dạng Flux script; code dùng lúc chạy phải có sẵn trong script hoặc trong package Flux mà runtime hỗ trợ.

## 6. Ví dụ hoàn chỉnh: một mẫu downsampling cho nhiều host

### 6.1. Script Flux mẫu

File `downsample-cpu.flux`:

```flux
// Task options: schedule và cửa sổ dữ liệu.
option task = {
    name: "downsample_cpu_server_01",
    every: 1h,
    offset: 5m,
}

// Business configuration: thay đổi theo từng task/environment.
sourceBucket = "telegraf"
destinationBucket = "cpu_rollups"
measurementName = "cpu"
fieldName = "usage_user"
hostName = "server-01"
windowEvery = 5m

// Reusable filter.
filterTarget = (tables=<-, measurementName, fieldName, hostName) =>
    tables
        |> filter(fn: (r) =>
            r._measurement == measurementName and
            r._field == fieldName and
            r.host == hostName
        )

// Reusable aggregation.
rollup = (tables=<-, windowEvery, aggregateFn) =>
    tables
        |> aggregateWindow(
            every: windowEvery,
            fn: aggregateFn,
            createEmpty: false,
        )

// Task pipeline.
from(bucket: sourceBucket)
    |> range(start: -task.every)
    |> filterTarget(
        measurementName: measurementName,
        fieldName: fieldName,
        hostName: hostName,
    )
    |> rollup(windowEvery: windowEvery, aggregateFn: mean)
    |> to(bucket: destinationBucket, org: "operations")
```

Task này chạy mỗi giờ, chờ 5 phút để dữ liệu đến trễ, đọc một giờ gần nhất, lọc field `usage_user` của host `server-01`, lấy trung bình theo cửa sổ 5 phút và ghi vào bucket `cpu_rollups`.

`to()` ghi kết quả theo schema Flux (`_time`, `_measurement`, `_field`, `_value` cùng các tag được giữ lại). Hãy bảo đảm bucket đích tồn tại và task có quyền ghi vào bucket đó.

### 6.2. Tạo task từ file bằng CLI

Với InfluxDB OSS 2.x:

```bash
influx task create \
  --org operations \
  --file ./downsample-cpu.flux
```

CLI dùng host, organization và token từ active config hoặc các biến môi trường của CLI. Nếu chưa cấu hình, truyền `--host`, `--org`/`--org-id` và `--token` theo hướng dẫn của CLI.

### 6.3. Tạo task qua API OSS 2.x

Endpoint `POST /api/v2/tasks` nhận raw Flux trong thuộc tính `flux`:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "orgID": "ORG_ID",
    "status": "active",
    "description": "Downsample CPU usage_user for server-01 every hour",
    "flux": "option task = {name: \"downsample_cpu_server_01\", every: 1h, offset: 5m}\n\nsourceBucket = \"telegraf\"\ndestinationBucket = \"cpu_rollups\"\nmeasurementName = \"cpu\"\nfieldName = \"usage_user\"\nhostName = \"server-01\"\nwindowEvery = 5m\n\nfilterTarget = (tables=<-, measurementName, fieldName, hostName) => tables |> filter(fn: (r) => r._measurement == measurementName and r._field == fieldName and r.host == hostName)\n\nfrom(bucket: sourceBucket) |> range(start: -task.every) |> filterTarget(measurementName: measurementName, fieldName: fieldName, hostName: hostName) |> aggregateWindow(every: windowEvery, fn: mean, createEmpty: false) |> to(bucket: destinationBucket, org: \"operations\")"
  }'
```

`ORG_ID` là organization ID thật của instance. Body dùng `flux`, `orgID`, `status` và `description`; API OSS không nhận `scriptID` hoặc `scriptParameters`.

Trong production, nên lưu Flux trong file và dùng quy trình triển khai có kiểm soát thay vì duy trì một chuỗi JSON rất dài bằng tay.

## 7. Tạo nhiều task có cấu hình khác nhau

### 7.1. Dùng cùng template cho nhiều host

Để tạo task cho `server-02`, sao chép file mẫu rồi đổi:

```flux
option task = {
    name: "downsample_cpu_server_02",
    every: 1h,
    offset: 5m,
}

hostName = "server-02"
```

Giữ nguyên các biến còn lại và hai function. Tạo task mới:

```bash
influx task create \
  --org operations \
  --file ./downsample-cpu-server-02.flux
```

Kết quả là hai task độc lập, mỗi task có tên, cấu hình host, trạng thái và lịch chạy riêng.

### 7.2. Dùng Task UI và Clone

Trong InfluxDB UI:

1. Mở **Tasks**.
2. Tìm task cần tái sử dụng.
3. Chọn hành động **Clone**.
4. Đổi tên task và các biến Flux tương ứng.
5. Kiểm tra schedule, bucket nguồn/đích và quyền truy cập.
6. Lưu task mới và kiểm tra lần chạy đầu.

Có thể tạo task từ template trong **Settings > Templates**, mở danh sách Resources của template và chọn task muốn sử dụng.

Clone tạo một task độc lập; thay đổi code của task gốc không tự cập nhật bản clone. Nếu cần đồng bộ nhiều task, quản lý file/template bên ngoài và triển khai lại các task theo cùng phiên bản.

### 7.3. Quản lý file Flux trong source control

Một cấu trúc repository đơn giản:

```text
tasks/
  templates/
    downsample-cpu.flux.tmpl
  environments/
    dev.json
    staging.json
    production.json
  generated/
    dev/
    staging/
    production/
```

Template chứa logic và placeholder có kiểm soát; file JSON chứa giá trị theo môi trường; pipeline triển khai render ra file `.flux`, kiểm tra nội dung và gọi CLI/API để tạo hoặc cập nhật task.

Lợi ích:

- Logic xử lý có một nguồn quản lý.
- Cấu hình theo môi trường được review riêng.
- Có thể so sánh thay đổi và rollback.
- Giảm nguy cơ sửa nhầm bucket/host khi tạo nhiều task.

File template bên ngoài là quy trình của đội vận hành; nó không phải tính năng tham số runtime tích hợp sẵn trong task engine OSS 2.x.

## 8. InfluxDB Cloud (TSM): Invokable Scripts và scriptParameters

### 8.1. Khả năng riêng của Cloud

InfluxDB Cloud (TSM) hỗ trợ Invokable Scripts. Script được tạo riêng qua `/api/v2/scripts`, có thể nhận runtime parameters qua object `params`. Task có thể tham chiếu script bằng `scriptID` và truyền giá trị qua `scriptParameters`.

Đây là cơ chế tham số hóa runtime thực sự, khác với các biến được ghi cứng trong Flux script của OSS.

### 8.2. Flux script dùng params

Ví dụ script Cloud tham chiếu các tham số:

```flux
from(bucket: params.sourceBucket)
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == params.measurementName and
        r._field == params.fieldName
    )
```

Khi invoke script, request gửi object `params` có đủ key tương ứng. Nếu thiếu một parameter mà script tham chiếu, InfluxDB trả lỗi invalid parameters.

### 8.3. Tạo task Cloud từ script ID

Ví dụ body minh họa cho Cloud TSM:

```json
{
  "name": "downsample_cpu",
  "every": "1h",
  "scriptID": "SCRIPT_ID",
  "scriptParameters": {
    "sourceBucket": "telegraf",
    "measurementName": "cpu",
    "fieldName": "usage_user"
  },
  "status": "active",
  "description": "Downsample CPU data using a reusable script"
}
```

Task gọi cùng script nhưng có thể truyền bộ giá trị khác nhau cho từng task.

### 8.4. Không trộn hai kiểu khai báo task

Cloud task API cho phép dùng `flux` hoặc `scriptID`:

- Khi dùng `flux`, gửi raw Flux chứa task options và query.
- Khi dùng `scriptID`, có thể gửi `scriptParameters`.
- Không gửi đồng thời `flux` và `scriptID`/`scriptParameters` trong cùng task request.

CLI `--script-id` và `--script-params` được tài liệu đánh dấu **InfluxDB Cloud only**. Invokable Scripts cũng được đánh dấu Cloud only. Không dùng các ví dụ này cho InfluxDB OSS 2.x.

## 9. Quản lý và kiểm tra task

### 9.1. Liệt kê task

CLI:

```bash
influx task list
```

API:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks?org=operations&status=active" \
  --header "Authorization: Token $INFLUX_TOKEN"
```

Danh sách giúp xác minh task ID, tên, trạng thái và lịch. Task có thể được đặt `inactive` để dừng lịch và ngăn manual run; đặt `active` để cho phép chạy lại.

### 9.2. Chạy thử thủ công

Có thể yêu cầu chạy task ngay qua:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs" \
  --header "Authorization: Token $INFLUX_TOKEN"
```

Manual run không thay đổi lịch định kỳ. Nó có thể tạo lần chạy đồng thời với lịch sẵn có, vì vậy kiểm tra task có ghi vào cùng destination/time range trước khi bấm chạy thử.

### 9.3. Xem logs và trạng thái lần chạy

Sau khi tạo task:

- Xem task có `active` hay không.
- Kiểm tra `lastRunStatus`, `lastRunError` và thời điểm chạy gần nhất.
- Mở run logs để xem lỗi compile Flux, quyền đọc bucket, quyền ghi bucket hoặc lỗi function.
- Kiểm tra bucket đích có point ở time range mong đợi.

InfluxDB không cam kết task luôn bắt đầu đúng giây lịch đã đặt. Nếu task chậm hoặc bỏ lỡ lịch, dùng run history/log để xác định thay vì giả định dữ liệu chưa được tổng hợp là do Flux filter.

### 9.4. Cập nhật task

Khi thay đổi Flux hoặc schedule:

- Kiểm tra file Flux đã render.
- Cập nhật task bằng UI, CLI hoặc API.
- Xác minh task vẫn active.
- Kiểm tra lại lịch và destination.

API update task hủy các scheduled runs cũ khi áp dụng thay đổi. Hãy tính điều này vào quy trình triển khai và kiểm tra run history sau cập nhật.

## 10. Tính đúng đắn khi tái sử dụng task

### 10.1. Time range phải khớp lịch

Nếu task chạy mỗi giờ nhưng `range(start: -24h)`, mỗi lần chạy sẽ đọc lại 24 giờ. Điều này có thể hữu ích cho recomputation nhưng làm tăng tải và có nguy cơ ghi lại dữ liệu tổng hợp.

Nếu mục tiêu là xử lý từng cửa sổ mới, thường dùng:

```flux
range(start: -task.every)
```

Nếu cố ý đọc rộng hơn để xử lý dữ liệu đến trễ, hãy xác định overlap và cách ghi kết quả để các lần chạy lặp không làm sai số liệu.

### 10.2. Offset không phải lookback tùy ý

`offset` là độ trễ thực thi so với lịch. Nó không thay thế `range()` và không tự tăng độ rộng cửa sổ. Ví dụ `every: 1h, offset: 10m` là task theo nhịp một giờ, được chạy muộn 10 phút để đợi dữ liệu.

Nếu cần đọc lại 2 giờ để bù late data, phải biểu diễn rõ trong query và thiết kế xử lý trùng lặp; không giả định offset 10m làm range thành 1h10m.

### 10.3. Tách lịch, nguồn, phép biến đổi và đích

Một template tốt nên tách rõ:

| Lớp | Ví dụ | Thay đổi khi nào? |
|---|---|---|
| Schedule | `every`, `offset` | SLA và độ trễ dữ liệu |
| Source | `sourceBucket`, `measurementName`, `hostName` | Môi trường hoặc nguồn ingest |
| Transform | `filterTarget`, `rollup`, `aggregateFn` | Nghiệp vụ tổng hợp |
| Destination | `destinationBucket`, `org` | Nơi lưu kết quả |

Không để cùng một giá trị literal xuất hiện rải rác ở nhiều vị trí trong script. Tập trung cấu hình làm giảm lỗi khi clone hoặc triển khai nhiều task.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `task.every` không được nhận diện | Script chạy như Flux query thường, không phải task có task options | Kiểm tra `option task` và tạo task đúng cách |
| Dùng cả `every` và `cron` | Hai schedule option loại trừ nhau | Chọn một cơ chế lịch |
| Task chạy nhưng đọc sai time range | Dùng literal cứng thay vì `task.every` hoặc hiểu sai offset | Kiểm tra task options và `range()` |
| Dữ liệu cuối cửa sổ bị thiếu | Nguồn gửi muộn hơn thời điểm task chạy | Thêm offset phù hợp hoặc quy trình backfill |
| Task clone ghi nhầm bucket | Chỉ đổi tên task nhưng quên đổi biến destination | Review toàn bộ biến cấu hình trước khi active |
| Function không nhận stream | Thiếu tham số `tables=<-` hoặc gọi sai pipe-forward | Kiểm tra chữ ký Flux function và lời gọi |
| `to()` báo thiếu cột | Pipeline không còn `_time`, `_measurement`, `_field`, `_value` | Kiểm tra schema sau aggregate/map trước khi ghi |
| OSS API báo field không hợp lệ | Gửi `scriptID` hoặc `scriptParameters` vào API task OSS | Dùng `flux` raw; Invokable Scripts là Cloud TSM only |
| Task Cloud báo thiếu parameter | Script tham chiếu `params.x` nhưng task không gửi key tương ứng | Gửi đầy đủ `scriptParameters` |
| Task ghi lặp dữ liệu | Time range chồng lấn hoặc chạy lại cùng cửa sổ | Thiết kế cửa sổ, timestamp và quy tắc ghi lại có chủ đích |
| Task active nhưng không chạy đúng giây | Scheduler không bảo đảm thời điểm thực thi chính xác | Kiểm tra run history và logs; thiết kế theo cửa sổ thời gian |
| Cập nhật task làm mất lịch chờ | API update hủy các scheduled runs cũ | Theo dõi lịch sau deploy và xác nhận run tiếp theo |

## 12. Bài tập củng cố

### Bài 1 — Phân biệt task options và business variables

Trong task tổng hợp CPU, phân loại các giá trị: `every = 1h`, `offset = 5m`, `sourceBucket = "telegraf"`, `hostName = "server-01"`, `windowEvery = 5m`.

**Đáp án:** `every` và `offset` là task options. `sourceBucket`, `hostName`, `windowEvery` là biến nghiệp vụ trong Flux script.

### Bài 2 — Dùng task.every

Task chạy mỗi 30 phút. Điều kiện `range(start: -task.every)` đọc khoảng bao lâu?

**Đáp án:** 30 phút. Khi đổi `every` thành `1h`, range tự đổi thành một giờ.

### Bài 3 — Chọn offset

Telegraf thường flush dữ liệu chậm khoảng 4 phút sau đầu giờ. Task chạy mỗi giờ. Vì sao có thể đặt `offset: 5m`?

**Đáp án:** Task chờ thêm thời gian cho dữ liệu tới nhưng vẫn xử lý cửa sổ lịch gốc. Cần đo độ trễ thực tế; offset không bảo đảm dữ liệu trễ hơn 5 phút đã tới.

### Bài 4 — Tái sử dụng function

Một pipeline cần lọc cùng measurement, field và host ở hai nhánh. Cách nào tránh lặp filter logic?

**Đáp án:** Tạo Flux function nhận stream qua `tables=<-` cùng các tham số measurement/field/host, sau đó gọi ở cả hai nhánh.

### Bài 5 — Ba host trên OSS 2.x

Bạn cần tổng hợp CPU riêng cho server-01, server-02 và server-03. Có thể gửi ba object params vào một OSS task ở mỗi scheduled run không?

**Đáp án:** Không. OSS 2.x task API không có `scriptParameters`. Tạo ba task độc lập từ cùng template/file, mỗi task có host variable riêng.

### Bài 6 — Cloud TSM

Khi nào dùng `scriptID` và `scriptParameters`?

**Đáp án:** Khi triển khai trên InfluxDB Cloud (TSM) có Invokable Scripts. Không dùng cơ chế này cho InfluxDB OSS 2.x.

### Bài 7 — Offset hay range?

Task chạy mỗi giờ, offset 10 phút. Bạn muốn đọc lại 3 giờ để bù late data. Có thể chỉ tăng offset lên 3 giờ không?

**Đáp án:** Không. Offset chỉ trì hoãn thời điểm thực thi; phải thiết kế range/lookback riêng và xử lý overlap.

### Bài 8 — Clone task

Clone một task tạo ra một tài nguyên độc lập hay một alias cùng code với task gốc?

**Đáp án:** Một task độc lập. Thay đổi task gốc không tự động cập nhật clone; cần quy trình đồng bộ template/source.

## 13. Checklist thiết kế task tái sử dụng

- [ ] Đã xác định đang dùng InfluxDB OSS 2.x hay Cloud (TSM).
- [ ] Task options có `name` và chọn đúng một trong `every`/`cron`.
- [ ] `offset` được chọn theo độ trễ ingest đã đo.
- [ ] Time range dùng `task.every` khi phù hợp với cửa sổ lịch.
- [ ] Bucket, measurement, field, tag filter và destination được gom thành biến Flux.
- [ ] Phần lọc/tổng hợp lặp lại được đóng gói thành function có tham số.
- [ ] Đã xác định function dùng trong một script hay cần tái sử dụng qua nhiều task.
- [ ] Với OSS, đã dùng file Flux, UI template/clone hoặc quy trình render ngoài.
- [ ] Không gửi `scriptParameters` vào OSS `/api/v2/tasks`.
- [ ] Với Cloud TSM, đã dùng `scriptID` và `scriptParameters` đúng API; không gửi cùng `flux`.
- [ ] Đã kiểm tra quyền đọc nguồn và ghi đích.
- [ ] Đã thử query và task trong môi trường lab trước khi active production.
- [ ] Đã xác minh time range, output bucket, run status và task logs.
- [ ] Đã quản lý template/file trong source control và có quy trình cập nhật clone.

## 14. Ghi nhớ và tài liệu tham khảo

- InfluxDB OSS 2.x task là scheduled Flux script; các thành phần cơ bản gồm task options, source, transform và destination.
- Task options gồm `name`, `every`, `cron`, `offset`; `every` và `cron` loại trừ lẫn nhau.
- `task.every` có thể được tham chiếu trong script, ví dụ `range(start: -task.every)`, giúp lịch và time range nhất quán.
- `offset` trì hoãn thực thi để chờ dữ liệu đến muộn nhưng giữ nguyên cửa sổ thời gian gốc.
- Biến Flux và user-defined functions giúp cấu hình/tái sử dụng logic bên trong script; chúng không phải object runtime parameters cho OSS task.
- OSS 2.x tạo task bằng raw Flux qua CLI/API; UI hỗ trợ template và clone. Clone tạo task độc lập.
- `scriptID`, Invokable Scripts và `scriptParameters` là khả năng InfluxDB Cloud (TSM), không phải API task OSS 2.x.
- Cloud task request dùng `flux` hoặc `scriptID`; không kết hợp `flux` với `scriptParameters`.
- Task scheduler không bảo đảm bắt đầu chính xác tại giây lịch; cần kiểm tra run history và logs.

Tài liệu chính thức:

1. [InfluxDB OSS 2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/) — cấu trúc task, task options, dùng `task.every`, offset và pipeline.
2. [InfluxDB OSS 2 — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/) — name, every, cron, offset và ràng buộc lịch.
3. [InfluxDB OSS 2 — Create a task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/create-task/) — tạo task bằng UI, template, clone, CLI và API.
4. [InfluxDB OSS 2 — influx task create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/task/create/) — tạo task từ raw Flux hoặc file; đánh dấu script ID/params là Cloud only.
5. [InfluxDB OSS 2 — Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/) — schema request/response và quản lý task qua `/api/v2/tasks`.
6. [InfluxDB Cloud (TSM) — API invokable scripts](https://docs.influxdata.com/influxdb/cloud/api-guide/api-invokable-scripts/) — runtime `params` và cách invoke script.
7. [InfluxDB Cloud (TSM) — Tasks API](https://docs.influxdata.com/influxdb/cloud/api/tasks/) — `scriptID`, `scriptParameters` và giới hạn không kết hợp với raw `flux`.
8. [Flux — Define custom functions](https://docs.influxdata.com/flux/v0/define-functions/) — user-defined functions, tham số và pipe-receive operator `tables=<-`.
9. [InfluxDB OSS 2 — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — chữ ký hàm và cách truyền aggregate function.
