# Sử dụng giao diện InfluxDB 2.x và InfluxDB 3 Explorer đúng sản phẩm

> **Chương:** Cài đặt và công cụ  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** InfluxDB OSS 2.x UI và InfluxDB 3 Explorer dùng với InfluxDB 3 Core/Enterprise. Các ví dụ PowerShell và Docker là môi trường lab; kiểm tra phiên bản và cấu hình thực tế trước khi áp dụng.

## 1. Vì sao phải nhận diện giao diện trước khi thao tác?

Trong hệ thống thu thập metrics, cảm biến IoT và sự kiện, người vận hành thường dùng web UI để thử ghi dữ liệu, xây truy vấn, xem đồ thị, tạo dashboard hoặc kiểm tra quyền. **InfluxDB OSS 2.x UI** và **InfluxDB 3 Explorer** đều có một khu vực gọi là **Data Explorer**, nhưng **không phải cùng ứng dụng** và không dùng chung mọi cú pháp, khái niệm hay cơ chế xác thực.

- **InfluxDB OSS 2.x UI** nằm **trong server `influxd`**. Mặc định vào `http://localhost:8086`. Dữ liệu tổ chức bằng **organization → bucket → measurement**; Data Explorer dùng **Flux** (Query Builder hoặc Script Editor).
- **InfluxDB 3 Explorer** là **ứng dụng web giao tiếp với InfluxDB 3 Core/Enterprise**. Với **Core**, cài Explorer riêng bằng Docker. Từ **Enterprise 3.11**, có thể bật Explorer **tích hợp** trong server; Docker Explorer vẫn là lựa chọn. Dữ liệu tổ chức bằng **database → table**; Data Explorer chạy **SQL hoặc InfluxQL**, **không chạy Flux trên server 3**.
- Tên **Data Explorer**, nút **Write Data** và biểu đồ có thể giống nhau, nhưng phải chọn đúng sản phẩm rồi mới sao chép hướng dẫn.

Ví dụ một người mở `localhost:8086` của server 2.x và tìm cột `time` trong SQL của InfluxDB 3 sẽ không khớp mô hình Flux; người khác cài Explorer Docker nhưng nhập `localhost:8181` từ **bên trong container Explorer** cũng có thể không nối được server Core chạy trên host.

### Mục tiêu bài học

Sau khi học, bạn có thể: nhận diện server và UI đang dùng; chọn đúng bucket/database, URL và token; nạp dữ liệu line protocol bằng giao diện; chạy đúng **Flux** trong UI 2.x và **SQL/InfluxQL** trong Explorer 3; lưu một ô dashboard; biết giới hạn UI trong pipeline Telegraf, retention và cảnh báo.

## 2. Bảng định tuyến nhanh theo sản phẩm

| Câu hỏi | InfluxDB OSS 2.x | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- | --- |
| Giao diện đúng | UI đi cùng `influxd` | **InfluxDB 3 Explorer**, Docker riêng | Explorer Docker hoặc UI tích hợp từ **Enterprise 3.11+** nếu bật `webui` |
| URL web minh họa | `http://localhost:8086` | Explorer Docker `http://localhost:8888`; Core API thường ở cổng `8181` | UI tích hợp có thể ở `http://localhost:8181/` |
| Đích dữ liệu | **Organization + bucket** | **Database + table** | **Database + table** |
| Truy vấn | **Flux** trong Data Explorer; InfluxQL qua tương thích khi cấu hình | **SQL và InfluxQL**; không có Flux | **SQL và InfluxQL**; không có Flux |
| Dữ liệu trong kết quả | `_time`, `_measurement`, `_field`, `_value` | Cột `time`, các cột tag/field của table | Tương tự InfluxDB 3 |
| Quyền | Đăng nhập UI 2.x; API token để dùng client/collector | Token InfluxDB 3; quyền đọc hoặc admin tùy việc | Token hoặc user sign-in/role nếu Enterprise 3.12+ bật xác thực người dùng |
| Telegraf thông dụng | `outputs.influxdb_v2` | `outputs.influxdb_v3` (Telegraf 1.38+) | `outputs.influxdb_v3` và chính sách riêng theo triển khai |
| Tác vụ/cảnh báo | Checks, Notification Rules/Endpoints, Tasks thuộc UI/engine 2.x | Bộ xử lý/plugin hoặc bộ alert ngoài theo phiên bản | Theo khả năng server và tích hợp Enterprise |

**Không dựa vào số cổng để đoán sản phẩm:** các URL trên chỉ là cấu hình lab. Reverse proxy, TLS, Kubernetes, Docker và port-forward đều có thể đổi cổng. Một UI có thể kết nối server ở **địa chỉ khác** URL trình duyệt.

### 2.1. Kiểm tra InfluxDB 3 trước khi chọn Explorer

Với server InfluxDB 3 giả định chạy ở `http://localhost:8181`, tài liệu hướng dẫn dùng **HTTP GET `/ping`** (không dùng HEAD vì có thể trả 404). Header `x-influxdb-version` cho biết phiên bản và `x-influxdb-build` thể hiện edition Core/Enterprise.

Ví dụ **PowerShell** có token:

```powershell
$authToken = '<INFLUXDB3_TOKEN>'
$reply = Invoke-WebRequest -Method Get -Uri 'http://localhost:8181/ping' -Headers @{ Authorization = "Bearer $authToken" } -UseBasicParsing
$reply.Headers['x-influxdb-version']
$reply.Headers['x-influxdb-build']
```

Nếu server được cấu hình **không cần xác thực** trong môi trường lab, có thể bỏ tham số `-Headers`. Nếu `x-influxdb-build` cho biết **Core**, chọn Docker Explorer; nếu là **Enterprise 3.11+**, Explorer tích hợp chỉ có khi người vận hành **đã bật** `webui`. Nếu `/ping` không truy cập được, cần xác nhận lại server, mạng và token; chưa thể kết luận server 2.x hay 3.x chỉ từ một màn hình lỗi.

## 3. Dữ liệu mẫu chung cho hai lab

Để học UI mà không cần cài thêm Telegraf, dùng **hai điểm line protocol**:

```text
sensor_ui_demo,site=hn01,device_id=pump07 temperature_c=36.5,pressure_bar=2.1
sensor_ui_demo,site=hn01,device_id=pump08 temperature_c=39.2,pressure_bar=2.4
```

`sensor_ui_demo` là measurement ở 2.x hoặc table ở 3.x; `site`, `device_id` là **tags**; `temperature_c` và `pressure_bar` là **fields dạng float**. Hai dòng **không có timestamp**, nên InfluxDB gắn thời điểm nhận vào lúc ghi. Nhờ đó, ngay sau khi nạp có thể truy vấn **Last 1h** mà không phải tính số nano giây Unix. Nếu mở bài lab lại ngày hôm sau, truy vấn 1 giờ gần nhất sẽ không còn thấy điểm cũ; thay đổi time range mới giải thích được hiện tượng đó.

Thực hành 2.x sẽ ghi vào **bucket `ui_lesson_v2`**, thực hành 3.x ghi vào **database `ui_lesson_v3`**. Đây là hai vùng lưu trữ **trên hai sản phẩm độc lập**, không tự đồng bộ với nhau. Với cảm biến thật, cần chuyển timestamp của phép đo và xác định độ chính xác thời gian thay vì dựa mặc định vào thời gian nhận.

## 4. Quy trình A: InfluxDB OSS 2.x UI

**Điều kiện:** server **InfluxDB OSS 2.x** đã chạy, tài khoản UI đăng nhập được và có quyền tạo/ghi/đọc bucket. Đây là bài thực hành **OSS 2.x**, không phải UI InfluxDB Cloud TSM hoặc Chronograf của 1.x.

### 4.1. Vào đúng giao diện

1. Mở `http://localhost:8086` hoặc địa chỉ InfluxDB 2.x mà quản trị viên cung cấp, rồi đăng nhập.
2. Nhận diện các mục thường thấy như **Data Explorer**, **Buckets**, **API Tokens**, **Dashboards**, **Tasks** và **Alerts**. Tên menu `Data`/`Load Data` có thể thay đổi nhẹ giữa các bản UI.
3. Nếu trang không mở, trước tiên kiểm tra tiến trình `influxd`, host/port, HTTPS và proxy. **Không cài InfluxDB 3 Explorer** để sửa một UI 2.x đang lỗi.

Theo tài liệu OSS 2.x, UI đi cùng server; nó đã cho phép truy vấn và dựng dashboard. Grafana là công cụ bổ sung nếu cần dashboard theo hệ sinh thái khác, không bắt buộc để hoàn thành lab này.

### 4.2. Tạo bucket

Vào **Load Data > Buckets** (hoặc **Data > Buckets**), chọn **Create Bucket**, đặt tên **`ui_lesson_v2`**, chọn organization và retention phù hợp cho lab (ví dụ 7 ngày). Bucket chính là không gian dữ liệu mà truy vấn Flux sẽ đọc. Không tìm lệnh SQL `CREATE DATABASE` hoặc database InfluxDB 3 trong UI này.

### 4.3. Nhập line protocol bằng UI

1. Ở **Load Data > Buckets**, trên bucket `ui_lesson_v2` chọn **Add Data → Line Protocol**; hoặc mở **Load Data > Sources** để dùng công cụ nhập line protocol.
2. Chọn bucket `ui_lesson_v2`, tab **Enter Manually**, dán hai dòng ở mục 3.
3. Vì dòng demo không có timestamp, tùy chọn **Precision** không ảnh hưởng hai dòng này. Khi tự thêm timestamp số, phải chọn **Seconds/Milliseconds/Nanoseconds** đúng với payload; mặc định nhiều API là nanosecond.
4. Chọn **Write Data** và đợi UI xác nhận đã ghi thành công. Nếu bị từ chối, kiểm tra cú pháp, bucket và quyền ghi.

Mỗi dòng có **hai field**. Vì `pump07` và `pump08` khác tag `device_id` nên chúng không phải cùng một series, kể cả khi server gắn timestamp rất gần nhau.

### 4.4. Dùng **Data Explorer** của 2.x

Trong menu trái chọn **Data Explorer**. Với **Query Builder**:

1. Chọn bucket `ui_lesson_v2`, time range **Past 1h**.
2. Chọn measurement `sensor_ui_demo` và field `temperature_c`. Có thể lọc tag `site=hn01`.
3. Bấm **Submit** để thực thi; chọn kiểu đồ thị và bật **View Raw Data** để thấy `_time`, `_measurement`, `_field`, `_value`.
4. Chuyển sang **Script Editor** để đọc/chỉnh **Flux**; sau khi chỉnh script, việc quay lại Query Builder có thể không giữ mọi thay đổi tự viết.

Ví dụ Flux tương đương thao tác builder:

```flux
from(bucket: "ui_lesson_v2")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "sensor_ui_demo")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hn01")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "mean_temperature")
```

`from(bucket:)` chọn **bucket 2.x**; `range(start: -1h)` chỉ đọc một giờ qua; bộ lọc chọn measurement và field; `aggregateWindow` lấy trung bình theo phút. Các giá trị `device_id` phân biệt chuỗi theo thiết bị. `createEmpty: false` không tự biến phút thiếu mẫu thành điểm 0.

Xem giá trị mới nhất của mỗi thiết bị trong một giờ:

```flux
from(bucket: "ui_lesson_v2")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_ui_demo" and
    r._field == "temperature_c"
  )
  |> last()
  |> keep(columns: ["_time", "device_id", "_value"])
```

Nếu bảng trống, kiểm tra **time range trước**, rồi đến bucket, tên measurement, field, quyền đọc và phản hồi lúc ghi. Một giao diện không hiển thị điểm chưa đủ để khẳng định server làm mất dữ liệu.

### 4.5. Dashboard, token, Tasks và Alerts

Khi truy vấn đúng, trong Data Explorer chọn **Save as → Dashboard Cell**, đặt tên `Nhiệt độ cảm biến`, lưu vào dashboard mới hoặc hiện có. Mở **Dashboards** để xác nhận trục thời gian, đơn vị `°C`, series `device_id`, time range và refresh.

Để thu thập bằng Telegraf/client/API, vào **Load Data/Data > API Tokens**, tạo token chỉ có **quyền cần thiết** cho bucket. Token API khác mật khẩu đăng nhập UI; lưu chuỗi token tại nơi quản lý bí mật. Khi nối Telegraf v2 cần **URL, organization, bucket, token**. Trong OSS 2.x có các mục **Tasks**, **Alerts → Checks / Notification Rules / Notification Endpoints** cho xử lý/cảnh báo; cần cấu hình, chạy thử và có endpoint thật trước khi kỳ vọng gửi thông báo.

**Không áp nguyên UI 2.x sang 3.x:** việc trong 2.x có Checks/Tasks không chứng minh Explorer 3 Core cũng cung cấp nguyên cấu hình Flux tasks hoặc cùng nút cảnh báo.

## 5. Quy trình B: InfluxDB 3 Explorer với InfluxDB 3 Core

**Điều kiện:** server **InfluxDB 3 Core** đã chạy ở `http://localhost:8181` hoặc URL tương ứng, có **token InfluxDB 3** và máy tính đã cài Docker Desktop (Windows/macOS) hay Docker Engine. **Explorer và Core là hai dịch vụ khác nhau**: chạy container Explorer không đồng nghĩa đã cài hoặc khởi động InfluxDB 3 Core.

### 5.1. Chạy Explorer cục bộ bằng Docker

Tài liệu chính thức về **InfluxDB 3 Explorer 1.12.0** có cách triển khai Docker độc lập. Trong PowerShell, chạy:

```powershell
docker pull influxdata/influxdb3-ui:1.12.0
docker run --detach --name influxdb3-explorer --publish 127.0.0.1:8888:8080 influxdata/influxdb3-ui:1.12.0 --mode=admin
```

Truy cập `http://localhost:8888` bằng trình duyệt trên **chính máy chạy Docker**.

| Thành phần lệnh | Ý nghĩa |
| --- | --- |
| `influxdata/influxdb3-ui:1.12.0` | Image **Explorer**, không phải image InfluxDB 3 Core |
| `127.0.0.1:8888:8080` | Chỉ mở cổng host `8888` tại loopback, ánh xạ đến cổng `8080` của Explorer container |
| `--mode=admin` | Bật khả năng quản trị/ghi của ứng dụng Explorer nếu token và server cho phép |
| Mặc định `--mode=query` | Chế độ chủ yếu để **đọc và truy vấn**, không chọn nếu lab cần giao diện quản trị/ghi dữ liệu |

Tài liệu có thể cập nhật image/tag Explorer sau 1.12.0; ví dụ trên được **ghim phiên bản** để người học biết đang dùng hướng dẫn nào. Docker run tối giản dùng cho **lab**: production cần persistence, session secret, TLS, quyền và cấu hình mạng theo tài liệu triển khai. Một UI có thể dùng token quản trị để truy cập server: **ai truy cập được giao diện không có xác thực người dùng cũng có thể sử dụng quyền của connection đó**. Đừng publish mặc định `8888:8080` ra mọi card mạng.

Nếu container `influxdb3-explorer` đã tồn tại, kiểm tra `docker ps -a --filter "name=influxdb3-explorer"` và `docker logs influxdb3-explorer` trước khi xử lý; không tự xóa dữ liệu hoặc volume để chạy lại bài lab.

### 5.2. Kết nối Explorer đến server Core

Trong Explorer chọn **Configure > Servers → + Connect Your First Server** (hoặc lựa chọn thêm server tương ứng). Nhập:

| Trường UI | Giá trị ví dụ | Ghi chú |
| --- | --- | --- |
| Server name | `Core lab` | Tên gợi nhớ trong Explorer |
| Server URL | `http://host.docker.internal:8181` | Ví dụ server Core chạy trên **Docker host** với port 8181 đã mở cho container |
| Token | `<INFLUXDB3_CORE_TOKEN>` | Token của server **InfluxDB 3**, không lấy token OSS 2.x trừ khi có cơ chế tương thích được xác nhận |

Bấm **Add Server**, kiểm tra kết nối và chọn server vừa thêm. Nếu Core đang chạy **ở cùng Docker network**, có thể dùng tên container/service của Core và cổng nội bộ. Trên **Docker Desktop**, `host.docker.internal` thông thường cho phép kết nối ngược về Docker host; trên Linux Docker Engine có thể cần mapping `--add-host=host.docker.internal:host-gateway`. Cũng phải kiểm tra server Core lắng nghe trên giao diện có thể tiếp cận từ container.

**Ba địa chỉ thường bị nhầm:**

1. `http://localhost:8888`: trình duyệt truy cập **Explorer**.
2. `http://host.docker.internal:8181`: Explorer **trong container** gọi API InfluxDB 3 **trên host**.
3. `http://localhost:8181`: dùng từ **host** để gọi Core, không mặc định đúng từ **bên trong container Explorer**.

Không dùng cổng `8888` làm `--host` cho `influxdb3` CLI: CLI phải gọi **API của Core**, không gọi máy chủ web Explorer.

**Phân quyền:** token read-only đủ để chạy query được cấp phép. Tạo database, quản lý token và import bằng UI cần quyền ghi/quản trị tương ứng, đôi khi cần **admin token**. Bật `--mode=admin` trong Docker không tự biến một token chỉ đọc thành token admin.

### 5.3. Ghi dữ liệu bằng giao diện Explorer

Cách nhanh theo tài liệu:

1. Vào **Write Data > Sample/Dev Data**.
2. Chọn một tập mẫu được cung cấp trong UI và bấm **Write Sample Data**.
3. Explorer tạo database, ghi dữ liệu mẫu khi có đủ quyền; ghi lại **tên database và table thực tế** trước khi truy vấn.

Cách dùng đúng bộ dữ liệu ở mục 3: vào **Write Data**, chọn phương thức **Line Protocol**, tạo/chọn database **`ui_lesson_v3`**, rồi nhập:

```text
sensor_ui_demo,site=hn01,device_id=pump07 temperature_c=36.5,pressure_bar=2.1
sensor_ui_demo,site=hn01,device_id=pump08 temperature_c=39.2,pressure_bar=2.4
```

Gửi dữ liệu và kiểm tra thông báo ghi thành công. Với InfluxDB 3 Core, table `sensor_ui_demo` có thể được tạo tự động từ line protocol hợp lệ (**schema-on-write**). Vì dữ liệu không có timestamp, server gắn thời gian nhận; cách này phục vụ lab, chưa phản ánh timestamp gốc của thiết bị IoT.

Nếu UI đang ở **query mode**, hoặc token không được phép ghi, dùng CLI InfluxDB 3 để chuẩn bị dữ liệu rồi quay lại Explorer:

```powershell
$env:INFLUXDB3_AUTH_TOKEN = '<INFLUXDB3_CORE_TOKEN>'

# Chạy một lần nếu database chưa tồn tại.
influxdb3 create database ui_lesson_v3

# Ví dụ thêm một thiết bị với timestamp server ghi nhận.
'sensor_ui_demo,site=hn01,device_id=pump09 temperature_c=37.1,pressure_bar=2.3' | influxdb3 write --database ui_lesson_v3
```

CLI mặc định dùng địa chỉ server Core cục bộ khi đã cấu hình phù hợp; với server khác host, truyền `--host` có URL **Core API**. Không chạy `create database` lần nữa khi database đã tồn tại. CLI/token là ví dụ, không lưu token thật vào source code, screenshot hoặc bài học.

### 5.4. Đọc dữ liệu bằng **Query Data > Data Explorer** của InfluxDB 3

1. Vào **Query Data > Data Explorer**.
2. Trong **Schema panel**, chọn database `ui_lesson_v3`, mở table `sensor_ui_demo` và kiểm tra các cột `time`, `site`, `device_id`, `temperature_c`, `pressure_bar`.
3. Chọn **SQL** trong thanh công cụ, dùng lựa chọn cột từ Schema panel để tạo câu query hoặc tự nhập SQL.
4. Chọn time range **Last 1h** và bấm **Run** hoặc `Ctrl+Enter`. Kết quả mặc định có thể là bảng; chọn **Line**, **Bar** hoặc một visualization được phiên bản đang dùng hỗ trợ. Nếu có dữ liệu, có thể **Save to Dashboard**.

Truy vấn SQL hiển thị điểm vừa nạp:

```sql
SELECT time, site, device_id, temperature_c, pressure_bar
FROM sensor_ui_demo
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn01'
ORDER BY time DESC;
```

Nếu đã ghi hai dòng ở mục 3 trong vòng một giờ và chưa bị retention xóa, bảng có thiết bị `pump07` và `pump08`; nếu đã thử thêm dòng CLI thì có thể thêm `pump09`.

Tổng hợp nhiệt độ theo thiết bị:

```sql
SELECT
  device_id,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(*) AS n_points
FROM sensor_ui_demo
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn01'
GROUP BY device_id
ORDER BY device_id;
```

Truy vấn theo cửa sổ thời gian một phút, thích hợp cho biểu đồ:

```sql
SELECT
  DATE_BIN(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS minute_start,
  device_id,
  AVG(temperature_c) AS mean_temperature_c
FROM sensor_ui_demo
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, device_id
ORDER BY minute_start, device_id;
```

Trong SQL 3.x, `time` và `temperature_c` là **cột**, không dùng cặp `_field`, `_value` như Flux. Nếu UI trả lỗi, kiểm tra có thật sự ở tab **SQL** và query đang chọn đúng **database** hay không. Nếu muốn dùng **InfluxQL**, chọn chế độ InfluxQL và viết cú pháp riêng; **không thể dán nguyên câu Flux**.

### 5.5. Lưu và đọc dashboard

Sau khi kết quả SQL đúng, chọn visualization và **Save to Dashboard**. Hoặc vào **Dashboards → Create New**, đặt tên dashboard, chọn **Create cell** để mở Data Explorer, chạy câu query rồi lưu. Thiết lập đơn vị `°C`, nhóm series theo `device_id`, time range, auto-refresh và hành vi khi không có điểm mới.

Trong Explorer 1.12, **dashboard có phạm vi người dùng/browser hoặc cơ chế xác thực tương ứng với server**, không mặc định rằng gửi URL cho người khác sẽ trao quyền xem cùng tài nguyên. Khi cần chia sẻ/di chuyển, xem lựa chọn export/import và quyền trên server. Không sử dụng dashboard query với token admin trên giao diện truy cập công cộng.

**Giới hạn Core:** tài liệu InfluxDB 3 Core mô tả phạm vi một truy vấn khoảng **72 giờ**, kể cả dữ liệu lịch sử. Đây là **giới hạn truy vấn**, không có nghĩa server tự xóa dữ liệu sau 72 giờ. Retention, downsampling và edition phải thiết kế riêng nếu cần xem báo cáo nhiều tháng.

### 5.6. Cẩn trọng với tính năng **Flux to SQL**

Explorer 1.12 có thể hiển thị tab **Flux to SQL**. Người dùng dán câu Flux rồi bấm **Convert**; ứng dụng chuyển nội dung câu lệnh đến một dịch vụ InfluxData tại `console.influxdata.com` để sinh SQL. Đây là **công cụ chuyển đổi**, không đồng nghĩa InfluxDB 3 server có engine Flux. Kiểm tra câu SQL kết quả trước khi chạy và cân nhắc việc gửi tên bảng, tên trường hoặc logic truy vấn nhạy cảm đến dịch vụ bên ngoài.

## 6. Enterprise 3.11+: Explorer tích hợp khác gì Docker Explorer?

Từ **InfluxDB 3 Enterprise 3.11**, Explorer có thể được phục vụ trực tiếp từ server dưới dạng thành phần **WebAssembly**; không bắt buộc cài container Explorer riêng. Tuy nhiên nó **không tự bật** chỉ vì đã cài Enterprise: người vận hành phải thêm `webui` vào `--mode` và có `--webui-session-secret` khi chạy server.

Ví dụ **cú pháp minh họa** (chưa phải lệnh dựng toàn bộ cluster Enterprise):

```text
influxdb3 serve --mode all,webui --webui-session-secret <SECRET_PHIEN>
```

Còn cần các tham số cluster, node, storage, xác thực, TLS và network theo môi trường Enterprise. Khi bật đúng, Explorer thường phục vụ trên **đường gốc HTTP của server**, chẳng hạn `http://localhost:8181/`, không phải cổng `8888` của Docker demo. Nếu `/ping` chạy nhưng không thấy Explorer ở đường gốc, kiểm tra chế độ `webui` trước khi nghi vấn server lỗi.

Với **Enterprise 3.12+**, xác thực người dùng/role/SSO có thể được bật: Explorer yêu cầu **Sign in**, dùng tài khoản và quyền tương ứng; đây là luồng khác với Explorer Core nhập token thủ công. Khi chưa bật user authentication, chính sách quản lý token và kiểm soát đường truy cập Explorer vẫn rất quan trọng. Không sao chép cấu hình Enterprise cho Core hoặc ngược lại.

## 7. So sánh cùng một phép đo qua hai giao diện

| Mục đích | OSS 2.x (Flux) | InfluxDB 3 Explorer (SQL) |
| --- | --- | --- |
| Chọn nơi đọc | `from(bucket: "ui_lesson_v2")` | Chọn database `ui_lesson_v3` và `FROM sensor_ui_demo` |
| Giới hạn thời gian | `range(start: -1h)` | `WHERE time >= now() - INTERVAL '1 hour'` |
| Chọn phép đo | `r._measurement == "sensor_ui_demo"` | `FROM sensor_ui_demo` |
| Chọn field | `r._field == "temperature_c"` | `SELECT temperature_c` |
| Chọn đối tượng | `r.device_id == "pump07"` | `WHERE device_id = 'pump07'` |
| Tổng hợp theo phút | `aggregateWindow(every: 1m, fn: mean)` | `AVG(...)`, `DATE_BIN(...)` và `GROUP BY` |
| Dạng trả về | `_time`, `_field`, `_value` và tag | Các cột SQL đã chọn, trong đó `time` là timestamp |

**Sai có chủ ý — không chạy được trên InfluxDB 3 Core:**

```flux
from(bucket: "ui_lesson_v3")
  |> range(start: -1h)
```

InfluxDB 3 có **API ghi tương thích v1/v2**, nhưng tương thích ghi **không** biến database 3 thành bucket Flux truy vấn được.

## 8. Đưa giao diện vào quy trình monitoring, IoT và phân tích sự kiện

UI phù hợp cho thao tác thử, xem cấu trúc và dashboard; **thu thập liên tục** thường do Telegraf, client library hoặc gateway thực hiện. Một pipeline tham khảo:

```mermaid
flowchart LR
  A["Server metrics, IoT, app events"] --> B["Telegraf / gateway / application client"]
  B --> C["InfluxDB 2.x hoặc 3.x"]
  C --> D["Giao diện đúng sản phẩm"]
  C --> E["Truy vấn / dashboard / đánh giá cảnh báo"]
  E --> F["Thông báo và phản ứng sự cố"]
```

### 8.1. Telegraf phải gửi về đúng sản phẩm

Nếu dùng **InfluxDB OSS 2.x**, phần output Telegraf điển hình:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops-lab"
  bucket = "ui_lesson_v2"
```

Nếu dùng **InfluxDB 3 Core/Enterprise**, Telegraf **1.38+** có output native 3:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ui_lesson_v3"
```

Đây chỉ là **phần output** của cấu hình Telegraf: hệ thống vẫn cần input, chẳng hạn `[[inputs.cpu]]` hoặc `[[inputs.mqtt_consumer]]`, và biến môi trường `INFLUX_TOKEN` đúng của server đích. Trong các ví dụ này, `localhost` chỉ hợp lệ khi **Telegraf chạy cùng host server**; nếu Telegraf trong container khác, phải dùng mạng/hostname phù hợp (cùng nguyên tắc với Explorer).

Ví dụ kiểm tra input trước khi chạy liên tục:

```powershell
$env:INFLUX_TOKEN = '<TOKEN_CHI_CHO_LAB>'
telegraf --config .\telegraf.conf --test
```

Chế độ `--test` dùng xem metric parser xuất ra; **không kỳ vọng nó ghi dữ liệu liên tục**. Khi input, measurement/table, field type và nhãn đúng, mới chạy agent/service thực tế. Đừng trông chờ nút **Write Data** của UI tự động thu thập CPU/cảm biến mãi mãi.

### 8.2. Retention, thời gian đo và cảnh báo

- Với **InfluxDB 2.x**, retention gắn với **bucket**. Một dashboard không thể đọc điểm đã hết retention chỉ bằng cách tăng time range. Flux task/Check và Notification Rules có thể giúp xử lý hoặc cảnh báo theo cấu hình.
- Với **InfluxDB 3 Core**, retention gắn với chính sách của **database** (tùy phiên bản/edition), còn giới hạn query khoảng **72 giờ** là vấn đề **khác** với tự động xóa dữ liệu. Nhu cầu báo cáo nhiều tháng cần xem đường rollup hoặc edition phù hợp.
- Với IoT, **không có điểm đo mới** khác **giá trị đo bằng 0**. Cảnh báo thiết bị im lặng cần kiểm tra timestamp lần cuối và trạng thái agent; biểu đồ không tự biến mất tín hiệu thành cảnh báo.
- Với sự kiện nghiệp vụ, phải biết có đang đếm **số bản tin nhận** hay **sự kiện duy nhất**. Nếu upstream gửi lại nhiều lần, bảng UI có thể cho thấy dấu hiệu bất thường nhưng khử trùng/idempotency cần được thiết kế ở nguồn hoặc pipeline.

**Một biểu đồ trong Explorer không tương đương cấu hình hệ thống cảnh báo.** InfluxDB 3 không có nguyên mô hình Checks/Flux Tasks của OSS 2.x; chọn plugin/processing engine, Grafana hoặc bộ đánh giá bên ngoài theo phiên bản được triển khai và kiểm tra hoạt động gửi thông báo thực tế.

## 9. Sửa lỗi UI theo đúng lớp gây lỗi

| Triệu chứng | InfluxDB OSS 2.x | InfluxDB 3 Explorer |
| --- | --- | --- |
| Không mở được trang | `influxd`/port `8086`/TLS/proxy có hoạt động? | Container Explorer có chạy và publish `127.0.0.1:8888:8080`? Nếu Enterprise tích hợp, server đã bật `webui` chưa? |
| Trang mở nhưng không có dữ liệu | Bucket, org, measurement, field, khoảng thời gian và quyền đọc đúng chưa? | Chọn đúng server, database, table, columns, time range và token chưa? |
| Explorer Docker không nối được Core | Không áp dụng cho UI có sẵn trong `influxd` | `localhost:8181` từ container thường sai; cân nhắc `host.docker.internal:8181` hoặc tên container Core trong cùng network |
| `401`/`403` | Tài khoản/tokens v2 thiếu quyền bucket hoặc tài nguyên | Token 3 thiếu quyền; `--mode=admin` không tự cấp quyền; Enterprise có thể yêu cầu user sign-in |
| Query lỗi cú pháp | Script Editor cần **Flux**; đã dán SQL/InfluxQL không phù hợp? | Chọn **SQL hoặc InfluxQL**; Flux v2 không chạy trên server 3 |
| Vừa ghi nhưng chart trống | Time range `5m`/`1h` không chứa mẫu, sai precision hoặc retention | Sai database/table, time filter, dữ liệu cũ, Core query vượt khoảng ~72h |
| Không thấy menu tạo database/token | Quyền UI chưa đủ; đối tượng tương ứng ở 2.x là **bucket** | Explorer ở **query mode** hoặc token thiếu admin; Enterprise còn role/xác thực |
| Dashboard không hiện cho đồng nghiệp | Kiểm tra org, quyền và cách chia sẻ dashboard UI 2.x | Kiểm tra phạm vi user/browser/triển khai, cơ chế chia sẻ và export/import của Explorer |
| Có chart nhưng không có cảnh báo | Chưa có Check, Notification Rule, Endpoint hoặc nhiệm vụ bị lỗi | Cần bộ xử lý/alerting phù hợp sản phẩm, không phải cứ tạo chart là có alert |

### Quy trình khắc phục theo thứ tự

1. **Xác nhận sản phẩm**: OSS 2.x, Core 3.x hay Enterprise 3.x; ghi lại version và edition.
2. **Phân biệt hai URL**: trình duyệt mở **UI**; UI/collector kết nối **database API**. Kiểm tra riêng mạng browser → Explorer và Explorer → server.
3. **Xác nhận đích dữ liệu**: **organization + bucket** ở 2.x, **database + table** ở 3.x. Tên các đối tượng phải khớp chính xác.
4. **Kiểm tra quyền**: tài khoản UI, token đọc/ghi, chế độ query/admin và policy của server. Không dùng admin token rộng khi chỉ cần đọc.
5. **Kiểm tra ngôn ngữ và thời gian**: Flux 2.x so với SQL/InfluxQL 3.x; xem time range, precision, timezone và retention.
6. **Xem bảng trước biểu đồ**: chạy truy vấn chỉ lấy vài cột và `LIMIT` thích hợp; nếu không có hàng, đổi loại visualization không chữa được lỗi ingest/query.

## 10. Bài tập thực hành và câu hỏi tự đánh giá

**Tình huống:** đội vận hành có hai server thử nghiệm, một server OSS 2.x và một server Core 3.x. Telegraf thu nhiệt độ/áp suất máy bơm, dashboard cần hiển thị theo `device_id` và cần nhận biết thiết bị ngừng gửi dữ liệu.

Hãy thực hiện theo thứ tự:

1. **Nhận diện môi trường:** ghi phiên bản, URL database API, URL UI, tên đối tượng lưu trữ và loại token của **cả hai**. Giải thích vì sao `localhost` trong container có thể gây lỗi kết nối.
2. **Trên 2.x:** tạo bucket `ui_lesson_v2`, nạp hai điểm bằng **Load Data → Line Protocol**, dùng **Flux Data Explorer** để xem nhiệt độ trong giờ qua, lưu một dashboard cell.
3. **Trên 3 Core:** khởi chạy **InfluxDB 3 Explorer** Docker đúng mode, thêm Core server bằng URL/token phù hợp, tạo hoặc chọn database `ui_lesson_v3`, ghi điểm bằng UI hoặc CLI, dùng **SQL** đọc dữ liệu và lưu biểu đồ.
4. Cố tình chọn time range **không chứa dữ liệu**, quan sát chart trống rồi chọn lại thời gian phù hợp. Phân biệt “không có điểm trong cửa sổ truy vấn” với “server không nhận được điểm nào”.
5. So sánh **bucket v2** và **database v3**, **Flux** và **SQL**, **UI token v2** và **InfluxDB 3 token**. Giải thích vì sao **Flux to SQL** là chuyển đổi cú pháp chứ không phải một Flux engine trên 3.
6. Đề xuất cách thu thập liên tục bằng **Telegraf**, retention phù hợp và một cơ chế **NO_DATA** để cảnh báo máy bơm im lặng; nêu thành phần cần thêm bên ngoài thao tác dựng chart.

**Tiêu chí hoàn thành:** có thể chọn giao diện **từ sản phẩm server**, nạp và truy vấn tối thiểu hai điểm bằng **đúng ngôn ngữ**, xem kết quả dạng bảng/biểu đồ, và chẩn đoán đúng URL, token, storage và time range mà không đoán mò.

## 11. Tài liệu chính thức để tra cứu

Đọc tài liệu đúng **phiên bản và edition** đang triển khai. Các đường dẫn sau tương ứng với nội dung thao tác trong bài:

1. [InfluxDB OSS v2 — Visualize data with UI](https://docs.influxdata.com/influxdb/v2/visualize-data/): UI chạy trong server `influxd` và URL mặc định `localhost:8086`.
2. [InfluxDB OSS v2 — Data Explorer](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/data-explorer/): Flux Query Builder, Script Editor, Submit, lưu dashboard cell/task.
3. [InfluxDB OSS v2 — Write data](https://docs.influxdata.com/influxdb/v2/get-started/write/): nhập line protocol bằng UI, bucket và precision.
4. [InfluxDB OSS v2 — Create API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) và [Monitoring/alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/): quyền và cảnh báo của OSS 2.x.
5. [InfluxDB 3 Explorer — Install](https://docs.influxdata.com/influxdb3/explorer/install/) và [Docker installation](https://docs.influxdata.com/influxdb3/explorer/install/docker/): Core Docker, Enterprise tích hợp, phiên bản/mode/port.
6. [InfluxDB 3 Explorer — Get started](https://docs.influxdata.com/influxdb3/explorer/get-started/): thêm server, nạp sample, Data Explorer.
7. [InfluxDB 3 Explorer — Query Data](https://docs.influxdata.com/influxdb3/explorer/data-explorer/) và [Dashboards](https://docs.influxdata.com/influxdb3/explorer/dashboards/): SQL/InfluxQL, chart, history, lưu dashboard (hướng dẫn Explorer 1.12+).
8. [InfluxDB 3 Enterprise — Integrated Explorer](https://docs.influxdata.com/influxdb3/enterprise/admin/explorer-ui/): bật `webui` và quản lý phương thức truy cập ở Enterprise 3.11+.
9. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL, khoảng truy vấn của Core, không hỗ trợ Flux.
10. [InfluxDB 3 Explorer — Authentication](https://docs.influxdata.com/influxdb3/explorer/authentication/) và [Docker query/admin mode](https://docs.influxdata.com/influxdb3/explorer/install/docker/): tài khoản, token và quyền.

**Ghi nhớ:** Với **InfluxDB OSS 2.x**, mở **UI đi kèm server → organization/bucket → Flux**. Với **InfluxDB 3 Core/Enterprise**, mở **InfluxDB 3 Explorer → database/table → SQL/InfluxQL**. Khi một thao tác không hoạt động, hãy kiểm tra **server, edition, URL, token, mode của Explorer và time range** trước khi thay đổi pipeline dữ liệu.
