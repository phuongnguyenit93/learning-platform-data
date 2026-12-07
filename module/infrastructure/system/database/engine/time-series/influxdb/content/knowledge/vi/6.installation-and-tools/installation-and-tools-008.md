# Kiểm tra trạng thái sẵn sàng và thực hiện vòng ghi, đọc đầu tiên

> **Chương:** Cài đặt và công cụ  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Bối cảnh:** InfluxDB phục vụ dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Để sử dụng tags, fields, timestamp, Telegraf, retention, dashboard và cảnh báo một cách đáng tin, trước tiên cần chứng minh một **point đã đi trọn vòng từ client đến cơ sở dữ liệu và được đọc lại**. Bài thực hành dùng ví dụ tách bạch cho **InfluxDB OSS 2.x**, **InfluxDB 3 Core** và **InfluxDB OSS 1.x**.

## 1. Mục tiêu: “đã khởi động” khác “sẵn sàng cho ứng dụng”

Trong một dự án giám sát nhà máy, nhóm vận hành chạy InfluxDB rồi thấy tiến trình còn sống. Nhưng dashboard vẫn trắng: token ghi đúng, token đọc sai; bucket chưa được tạo; hoặc gateway gửi timestamp sai đơn vị. Chỉ thấy server mở cổng chưa đủ để nói hệ thống đã hoạt động.

Kết thúc bài, người học sẽ làm được các việc sau:

1. Xác định **thế hệ/sản phẩm InfluxDB**, địa chỉ HTTP, phiên bản CLI và bộ thông tin xác thực cần dùng.
2. Tách **process up**, **health endpoint**, **quyền truy cập dữ liệu**, **write accepted** và **readback visible** thành các phép kiểm tra khác nhau.
3. Gửi một line protocol point có **measurement/table, tags, fields, timestamp** hợp lệ; đọc đúng point bằng **Flux (OSS 2.x)** hoặc **SQL (3 Core)**.
4. Biết khi nào cần **InfluxQL (OSS 1.x)**, vì sao không dán nhầm lệnh của v1/v2 sang v3 native.
5. Chẩn đoán lỗi **connection refused**, **401/403**, **404**, **400/422**, **204 nhưng không thấy dữ liệu**, khoảng thời gian, retention, precision và query filter.
6. Mở rộng phép thử thành **smoke test** hữu ích trước khi cấu hình Telegraf, Grafana, checks/alerts hoặc ghi dữ liệu cảm biến thật.

Đây là bài kiểm tra một **môi trường InfluxDB đã cài và đang chạy**; không yêu cầu chọn hệ điều hành, hình thức container hay cách triển khai cụ thể. Các lệnh minh họa cho **Bash/Linux/macOS** với curl; trên Windows PowerShell nên gọi **curl.exe** thay vì alias curl của PowerShell và điều chỉnh cách đặt biến môi trường.

## 2. Sáu tầng sẵn sàng cần kiểm chứng

~~~mermaid
flowchart TD
    A["1. Tiến trình/container InfluxDB đang chạy"] --> B["2. Cổng và HTTP endpoint có thể kết nối"]
    B --> C["3. Health trả trạng thái hợp lệ"]
    C --> D["4. Xác thực và target bucket/database hợp lệ"]
    D --> E["5. Ghi line protocol được chấp nhận"]
    E --> F["6. Query trả đúng point, timestamp, tags, fields"]
    F --> G["Sẵn sàng kết nối Telegraf/dashboard/alert"]
~~~

| Tầng | Câu hỏi cần trả lời | Tín hiệu phù hợp | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| 1. Tiến trình | Server/service có đang chạy? | Process, service hay container đang hoạt động | Chưa chắc lắng nghe HTTP |
| 2. Kết nối | Client gọi được đúng host và port? | HTTP trả phản hồi, không timeout | Chưa chắc quyền và schema đúng |
| 3. Health | Endpoint báo server phục vụ được? | Phản hồi health hợp lệ **theo phiên bản** | Chưa chứng minh token ghi/đọc có quyền |
| 4. Target + auth | Bucket/database và credential dùng được? | Liệt kê được target hoặc API báo quyền hợp lệ | Chưa chứng minh payload ghi được |
| 5. Write | Điểm hợp lệ đã được chấp nhận? | HTTP **204 No Content** ở write API | Chưa chứng minh query đọc được point |
| 6. Readback | Query truy ra point vừa ghi? | Có hàng đúng field, tags, timestamp | Chưa chứng minh throughput/SLA production |

**Tiêu chí hoàn tất bài:** phải qua tầng **6**. Một health check thành công chỉ có giá trị kiểm tra dịch vụ; readback mới phát hiện các lỗi như ghi sai bucket, sai database, sai precision hoặc lọc nhầm field.

## 3. Xác định phiên bản và công cụ trước khi gõ lệnh

Tên sản phẩm “InfluxDB” gồm nhiều thế hệ với API và cách tổ chức dữ liệu khác nhau:

| Thuộc tính | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| HTTP URL local thường gặp | http://localhost:8086 | http://localhost:8086 | http://localhost:8181 |
| Đích ghi | **database** + retention policy | **organization** + **bucket** | **database** |
| Write endpoint | **POST /write** | **POST /api/v2/write** | **POST /api/v3/write_lp** |
| Read endpoint trong bài | **GET /query** | **POST /api/v2/query** | **GET /api/v3/query_sql** |
| Ngôn ngữ | **InfluxQL** | **Flux** | **SQL** hoặc **InfluxQL**, **không hỗ trợ Flux trong 3 Core** |
| Health nhanh | **GET /ping** (thường 204) | **GET /health** (JSON pass/fail) | **GET /health** (thường 200 và nội dung OK, mặc định cần token) |
| CLI đặc trưng | **influx** (v1) | **influx** (v2) | **influxdb3** |

**Cổng là giá trị mặc định điển hình**, không phải bằng chứng nhận dạng phiên bản: một server có thể đổi port hoặc nằm sau reverse proxy. Xác định bằng bản triển khai và thông tin phiên bản, tránh suy diễn chỉ từ port.

Kiểm tra rằng curl hiện diện:

~~~bash
curl --version
~~~

Kiểm tra đúng CLI nếu cài:

~~~bash
# InfluxDB OSS 2.x:
influx version

# InfluxDB 3 Core:
influxdb3 --version
~~~

Nếu dùng Docker, có thể nhìn trạng thái container bằng công cụ quản lý container của môi trường; nếu chạy thành service, kiểm tra service tương ứng. Bài này **không giả định tên container hoặc service** và không cung cấp lệnh xóa container/volume.

### 3.1. Giả định và quy ước của ví dụ

Dùng tên minh họa nhất quán:

| Tham số | Giá trị minh họa |
| --- | --- |
| OSS 2.x endpoint | **http://localhost:8086** |
| OSS 2.x organization | **plant-ops** |
| OSS 2.x bucket | **readiness_lab** |
| InfluxDB 3 Core endpoint | **http://localhost:8181** |
| InfluxDB 3 Core database | **readiness_lab** |
| Measurement (1.x/2.x), table (3 Core) | **first_probe** |
| Tag keys | **site**, **device** |
| Tag values | **lab-a**, **demo-01** |
| Fields | **temperature_c=26.4**, **ok=true** |
| Cửa sổ query thử | **15 phút gần nhất** |

Ở mỗi môi trường, **chỉ thực hiện nhánh tương ứng phiên bản thực chạy**. Các lệnh trên máy local chỉ hoạt động nếu server được cài/khởi động, cổng được mở và đối tượng dữ liệu/token đã tạo. Không có yêu cầu phải chạy cả ba InfluxDB trên cùng một máy.

## 4. Đọc đúng health check của từng phiên bản

### 4.1. InfluxDB OSS 2.x: GET /health

~~~bash
curl -sS -i 'http://localhost:8086/health'
~~~

Một server OSS 2.x khỏe thường trả **HTTP 200** và JSON chứa những thuộc tính như **status: "pass"**, **name**, **message** và **version** (chi tiết có thể khác theo bản phát hành). Nếu báo **503/fail**, server đã nhận HTTP nhưng chưa sẵn sàng, cần xem logs. **401/403** có thể liên quan proxy hoặc chính sách bảo vệ bên ngoài; cần kiểm tra kiến trúc thực tế.

Không dùng một lệnh **GET /health** thành công để kết luận token có quyền đọc bucket. Vòng ghi/đọc bên dưới mới kiểm tra quyền.

### 4.2. InfluxDB 3 Core: GET /health có token

~~~bash
export INFLUXDB3_AUTH_TOKEN='THAY_BANG_TOKEN_INFLUXDB3_CORE'
curl -sS -i 'http://localhost:8181/health' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

**InfluxDB 3 Core mặc định yêu cầu xác thực** đối với health endpoint. Kết quả khỏe thường là **HTTP 200** với body **OK**. Nếu không kèm token và nhận **401**, đó có thể là **lỗi xác thực** chứ chưa phải server không chạy. Nếu được cấp token nhưng nhận **403**, kiểm tra quyền của token.

Để đọc thông tin phiên bản 3 Core, dùng **GET /ping**, không dùng HEAD:

~~~bash
curl -sS -i 'http://localhost:8181/ping' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

Ở InfluxDB 3 Core, **GET /ping** trả **HTTP 200**, gồm thông tin build/version trong JSON và headers; **HEAD /ping có thể trả 404**, không dùng HEAD để làm health check theo thói quen từ bản cũ. Nếu môi trường là InfluxDB 3 Cloud thay vì 3 Core, endpoint health cũng khác; phải dùng tài liệu đúng sản phẩm.

### 4.3. InfluxDB OSS 1.x: GET /ping

~~~bash
curl -sS -i 'http://localhost:8086/ping'
~~~

Trên OSS 1.x, **GET /ping** thường trả **HTTP 204 No Content** kèm header phiên bản. Nếu thêm **?verbose=true**, server có thể trả HTTP 200. Trong một số bản 1.8, **/health** cũng có JSON pass/fail; với môi trường 1.x, **/ping** vẫn là phép kiểm phổ biến, nhưng chưa xác nhận database đã được tạo.

### 4.4. Cách diễn giải một số phản hồi

| Kết quả | Ý nghĩa khả dĩ | Hướng xử lý |
| --- | --- | --- |
| **Connection refused** | Không có process lắng nghe tại host/port, hoặc bind sai | Kiểm tra service, port mapping, bind address |
| **Timeout** | Mạng/firewall/proxy hoặc server bị nghẽn | Kiểm tra từ client đến server, route/TLS |
| **HTTP 200** từ health | Endpoint khỏe theo chính sách của sản phẩm | Vẫn phải test ghi và đọc |
| **HTTP 204** từ /ping v1 | Ping v1 hoạt động; không có body | Tiếp tục test DB và write/query |
| **HTTP 401** từ /health v3 | Chưa có/không hợp lệ token | Bổ sung đúng Authorization Bearer |
| **HTTP 403** | Đã xác thực nhưng không đủ quyền | Kiểm tra role/scope của token |
| **HTTP 404** | Sai URL/path, sai phiên bản, proxy không route | Đối chiếu API đang dùng |
| **HTTP 5xx** | Lỗi dịch vụ/đường phụ trợ | Xem server logs và telemetry |

**Quy tắc:** đọc **status code, body và headers cùng nhau**. Một body rỗng ở response **204** không đồng nghĩa thiếu dữ liệu hay thất bại.

## 5. Trước vòng ghi/đọc: xác thực, đích dữ liệu và đồng hồ

### 5.1. Chuẩn bị tổ chức/bucket đối với OSS 2.x

Giả định OSS 2.x đã hoàn tất onboarding, có organization **plant-ops** và token được cấp quyền **read/write** trên bucket dùng thử. Tạo bucket **readiness_lab** nếu chưa tồn tại, bằng giao diện quản trị hoặc CLI đã cấu hình đăng nhập:

~~~bash
influx bucket create --name readiness_lab --org plant-ops --retention 168h
~~~

**168h = 7 ngày**. Nếu bucket đã tồn tại, kiểm tra tên và quyền; **không tạo trùng**. Token có quyền **chỉ ghi** vẫn có thể trả 204 khi write nhưng query sẽ 403 nếu dùng chính token ấy; để thử trọn vòng, chọn token có **cả quyền read và write**, hoặc dùng hai token riêng và ghi rõ chức năng.

Ở Bash, khai báo token cho các ví dụ dưới đây:

~~~bash
export INFLUX_TOKEN='THAY_BANG_TOKEN_OSS_2X_CO_QUYEN_READ_WRITE'
~~~

Không commit token thật vào tài liệu/repository, không đưa token vào câu lệnh gửi cho người khác. Trong sản xuất, ưu tiên secret manager và TLS; HTTP localhost chỉ dùng cho bài lab cục bộ.

### 5.2. Chuẩn bị database đối với InfluxDB 3 Core

InfluxDB 3 Core có **database** thay cho bucket native v2. Giả định đã tạo admin token và CLI được cấu hình host/token qua biến môi trường hoặc options:

~~~bash
export INFLUXDB3_AUTH_TOKEN='THAY_BANG_TOKEN_INFLUXDB3_CORE'
influxdb3 create database --retention-period 7d readiness_lab
~~~

Trong 3 Core, **retention period được thiết lập khi tạo database và không đổi được sau đó**; bài lab chọn 7 ngày để thử dữ liệu hiện tại. Nếu database đã có, chỉ xác nhận tên và retention, không chạy lại lệnh tạo. Lệnh tạo database cần **admin token**, còn token cho write/query phải có quyền theo API của bản triển khai.

Có thể kiểm tra database bằng CLI **influxdb3 show databases** hoặc HTTP quản trị với token đủ quyền. Bài này tập trung write/query, không cần tạo token quản trị mới hoặc xóa database.

### 5.3. Kiểm tra thời gian

Ghi/đọc mẫu không mang timestamp minh họa sẽ dùng thời gian hiện tại do InfluxDB/agent nhận và gán. Điều kiện query **15 phút gần nhất** chỉ có kết quả nếu máy client/server hợp lý về đồng hồ.

Trong thực tế, cần đồng bộ UTC qua NTP và chọn độ chính xác timestamp rõ ràng. Ví dụ ngày giờ **2025-01-01** được hardcode trong tài liệu **sẽ không hiện trong truy vấn -15m ở năm 2026**, và có thể hết hạn retention. Vì thế bài lab dùng **không gắn timestamp** ở lần thử đầu để có dữ liệu mới ngay.

## 6. Hiểu điểm thử trước khi ghi

**Một dòng InfluxDB line protocol** cho cả OSS 2.x lẫn 3 Core:

~~~text
first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true
~~~

Giải phẫu:

| Phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Measurement/table | **first_probe** | Tên bảng đo cho bài lab |
| Tag keys/values | **device=demo-01**, **site=lab-a** | Phân biệt nguồn và vị trí |
| Field set | **temperature_c=26.4**, **ok=true** | Float và boolean |
| Timestamp | **Bỏ trống** | Server gán thời gian hiện tại khi nhận |

Dấu cách đầu tiên phân chia measurement/tags với fields. Dấu phẩy chia các cặp tags hoặc fields. Field **temperature_c** là float; **ok** là boolean; **device/site** là chuỗi tags. Không nhầm **tag key** với field key hoặc thêm nháy kép quanh tag value.

Nếu viết thêm timestamp số, phải khai báo precision ở write API: **OSS 2.x** dùng **s**, **ms**, **us**, **ns**, mặc định **ns**; **3 Core native** dùng **second**, **millisecond**, **microsecond**, **nanosecond** hoặc **auto**, mặc định auto. Không copy nguyên tham số precision của v2 sang native v3.

~~~mermaid
sequenceDiagram
    participant C as curl/Telegraf
    participant I as InfluxDB
    participant Q as Flux hoặc SQL
    C->>I: POST line protocol: first_probe + tags + fields
    I-->>C: 204 No Content nếu ghi thành công
    C->>Q: Query time range 15 phút + device=demo-01
    Q->>I: Đọc dữ liệu theo measurement/table
    I-->>Q: Hàng có time, device, temperature_c
    Q-->>C: CSV/JSON, xác nhận readback
~~~

## 7. Thực hành chính A — InfluxDB OSS 2.x

### 7.1. Bước A1: health và bucket

Đảm bảo đã chạy **/health**, đã có **plant-ops**, **readiness_lab** và **INFLUX_TOKEN** với read/write. Nếu cổng không phải 8086, thay URL trong tất cả lệnh dưới đây. Xác định client thực sự truy cập đúng server bằng endpoint health và thông tin version.

### 7.2. Bước A2: ghi point bằng API v2

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=readiness_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true'
~~~

Kỳ vọng **HTTP 204 No Content** nếu toàn bộ point hợp lệ. Tham số **precision=ns** minh họa rõ mặc định v2; vì dòng này **không có timestamp**, nó không yêu cầu chuyển số ns.

**Không coi 204 là dữ liệu đã xuất hiện trong dashboard.** 204 báo write API chấp nhận point theo cam kết endpoint, nhưng dashboard còn cần query chính xác và có thể chưa refresh.

### 7.3. Bước A3: đọc lại bằng Flux

~~~bash
curl -sS --request POST \
  'http://localhost:8086/api/v2/query?org=plant-ops' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary '
from(bucket: "readiness_lab")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "first_probe" and
    r._field == "temperature_c" and
    r.device == "demo-01" and
    r.site == "lab-a"
  )
  |> keep(columns: ["_time", "_value", "device", "site"])
'
~~~

Kỳ vọng response dạng **annotated CSV** có ít nhất một hàng với **device=demo-01**, **site=lab-a**, **_value=26.4** và **_time** ở gần thời điểm ghi. Dòng header dạng **#datatype/#group/#default** của Flux là metadata CSV hợp lệ; đừng xem nó là lỗi parse.

Nếu query trả các hàng không có mẫu:

1. Kiểm tra **org và bucket** trong URL/truy vấn.
2. Kiểm tra tên **first_probe**, field **temperature_c** và tags **device/site** đúng case.
3. Mở rộng **range(start: -1h)** nếu đồng hồ hoặc việc chạy lệnh bị trễ.
4. Kiểm tra retention, token read và log write trước đó.
5. Nếu đã gửi timestamp số cố định, kiểm tra chính xác **precision**.

### 7.4. Bước A4: xem trong giao diện và kết nối dashboard

Mở Data Explorer OSS 2.x, chọn bucket **readiness_lab**, lọc measurement **first_probe**, field **temperature_c**, và khoảng **15 phút gần nhất**. Chọn dạng time series và xem đường của **demo-01**. Nếu bảng Flux có dữ liệu nhưng biểu đồ trống, kiểm tra panel time range, series selection, timezone, cấu hình data source và refresh interval; không cần ghi lặp vô hạn.

## 8. Thực hành chính B — InfluxDB 3 Core

### 8.1. Bước B1: health có xác thực và database

Xác nhận **INFLUXDB3_AUTH_TOKEN** đã được đặt, gọi **GET /health** hoặc **GET /ping** như mục 4 và có database **readiness_lab** như mục 5. Với InfluxDB 3 Core, cổng mặc định của HTTP API thường là **8181**. Không dùng organization/bucket trong endpoint native v3.

### 8.2. Bước B2: ghi bằng /api/v3/write_lp

~~~bash
curl -sS -i --request POST \
  'http://localhost:8181/api/v3/write_lp?db=readiness_lab&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true'
~~~

Kỳ vọng **HTTP 204 No Content**. Tham số **accept_partial=false** yêu cầu **nếu có dòng không hợp lệ thì từ chối cả batch**; điều này giúp smoke test không vô tình coi một batch chỉ ghi một phần là thành công. Với một dòng hợp lệ như ví dụ, kết quả không khác biệt.

**InfluxDB 3 Core tự tạo table/cột từ line protocol** trong chế độ schema implicit (mặc định), nhưng database phải tồn tại và token có quyền ghi. Field float, boolean và cột tag được suy từ payload; đừng lẫn kiểu field khi các lần ghi sau cùng table.

### 8.3. Bước B3: đọc bằng SQL HTTP API

~~~bash
curl -sS --get 'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=readiness_lab' \
  --data-urlencode "q=SELECT time, device, site, temperature_c FROM first_probe WHERE time >= NOW() - INTERVAL '15 minutes' AND device = 'demo-01' AND site = 'lab-a' ORDER BY time DESC LIMIT 10" \
  --data-urlencode 'format=json'
~~~

Kỳ vọng JSON có hàng chứa **time**, **device**, **site**, **temperature_c**, với giá trị **26.4**. SQL của InfluxDB 3 Core dùng **table first_probe**, tag columns **device/site**, field column **temperature_c** và cột **time**. Không dùng cú pháp Flux **from(bucket:...)** trong Core.

Nếu câu SQL không thấy dữ liệu, trước tiên thử query đơn giản trong **database đúng**:

~~~bash
curl -sS --get 'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=readiness_lab' \
  --data-urlencode 'q=SELECT * FROM first_probe LIMIT 10' \
  --data-urlencode 'format=json'
~~~

Khi query thô có điểm nhưng query 15 phút trả rỗng, vấn đề thường ở **time range**, **timestamp**, **tag filter** hoặc dữ liệu cũ; đừng vội giả định server không ghi dữ liệu.

### 8.4. Bước B4: hiểu giới hạn của “readback = thành công”

InfluxDB 3 Core có các thành phần ghi như write buffer, WAL và Parquet; 204 theo API v3 thể hiện write hợp lệ đã được chấp nhận và có thể truy vấn theo cam kết endpoint. Tuy nhiên độ bền qua lỗi máy, backup, truy vấn lịch sử dài và khả năng phục hồi là những **phép kiểm riêng**. Tùy chọn **no_sync** ở write API có thể thay đổi thời điểm xác nhận liên quan WAL; bài smoke test dùng mặc định nhằm tránh làm yếu kiểm tra.

Trong 3 Core, giới hạn phạm vi truy vấn và khả năng phân tích lịch sử dài hạn tùy phiên bản/cấu hình; bài lab query chỉ 15 phút nên không phải phép chứng minh khả năng lưu/truy vấn toàn bộ lịch sử nhiều tháng.

## 9. Nhánh tham khảo — InfluxDB OSS 1.x bằng InfluxQL

Nếu hệ thống đang sử dụng **InfluxDB OSS 1.x**, các lệnh v2/v3 ở trên không áp dụng nguyên dạng. Ví dụ với API v1 cục bộ khi **authentication đang tắt hoặc đã cấu hình thông tin xác thực phù hợp**:

**Bước C1 — Ping:**

~~~bash
curl -sS -i 'http://localhost:8086/ping'
~~~

Kỳ vọng **HTTP 204**. Trong OSS 1.x, kiểm tra quyền và tạo database **readiness_lab** nếu chưa tồn tại:

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'q=CREATE DATABASE readiness_lab'
~~~

Nếu auth được bật trên v1, cần truyền thông tin xác thực theo cấu hình của server; không kỳ vọng lệnh không auth hoạt động trên production.

**Bước C2 — Write:**

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/write?db=readiness_lab' \
  --data-binary 'first_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true'
~~~

Kỳ vọng **204**. Endpoint v1 dùng **database** (và tùy chọn retention policy), không dùng **org/bucket** như v2.

**Bước C3 — Read bằng InfluxQL:**

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'db=readiness_lab' \
  --data-urlencode "q=SELECT temperature_c FROM first_probe WHERE time > now() - 15m"
~~~

Kỳ vọng JSON có dữ liệu **temperature_c=26.4** và thời gian hiện tại. Có thể thêm điều kiện tag **site** và **device** khi cần phân biệt nhiều nguồn.

**Ghi nhớ:** V1, v2 và v3 đều có thể nhận line protocol, nhưng tên target, URL, authentication và query language không giống nhau. Phần còn lại của bài dùng v2/v3 làm hướng thực hành chính.

## 10. Kiểm tra precision: lỗi “ghi thành công nhưng dữ liệu ở năm 1970”

### 10.1. Cùng instant, nhiều đơn vị

Ví dụ mốc **2025-01-01T00:00:00Z**:

| Đơn vị timestamp | Số | Precision v2 | Precision v3 native |
| --- | ---: | --- | --- |
| Giây | 1735689600 | **s** | **second** |
| Milli giây | 1735689600000 | **ms** | **millisecond** |
| Micro giây | 1735689600000000 | **us** | **microsecond** |
| Nano giây | 1735689600000000000 | **ns** | **nanosecond** |

Ở v2, nếu gửi số **1735689600000** (milli giây) mà **không đặt precision=ms**, API v2 mặc định **ns**. Server có thể hiểu timestamp là khoảng **00:28:55.6896 UTC ngày 01/01/1970**, thay vì năm 2025. Một số cấu hình từ chối điểm quá cũ/ngoài retention; cấu hình khác ghi thành công nhưng không thấy trong query thời gian hiện tại.

Ở native v3, mặc định **auto** suy đoán precision theo độ lớn; để an toàn trong pipeline thực, hãy **chỉ rõ precision**. Không dựa vào số chữ số nếu ingest dữ liệu quanh epoch hoặc lịch sử rất cũ.

### 10.2. Ví dụ ghi có timestamp giây rõ ràng

Ví dụ bên dưới dùng timestamp **ngay lúc chạy** theo đồng hồ UTC của máy client:

~~~bash
NOW_SECONDS=$(date -u +%s)

# InfluxDB OSS 2.x: precision=s
curl -sS -i --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=readiness_lab&precision=s' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-binary "first_probe,device=demo-02,site=lab-a temperature_c=27.1 $NOW_SECONDS"
~~~

Ở InfluxDB 3 Core, URL tương đương là **/api/v3/write_lp?db=readiness_lab&precision=second** và header **Authorization: Bearer** với token v3, dữ liệu line protocol vẫn dùng số giây tương ứng. Chỉ dùng lệnh **date -u** khi môi trường Bash có công cụ date phù hợp; với PowerShell dùng hàm đổi UTC sang Unix time của .NET.

Nếu timestamp từ sensor thực tế bị lệch, việc dùng máy server gán now sẽ che mất vấn đề. Với cảm biến, cần test thêm timestamp do sensor gửi và theo dõi độ trễ **ingest_time − event_time**.

## 11. Mở rộng sang Telegraf, dashboard và cảnh báo

### 11.1. Phân biệt test thủ công với test cả pipeline

Bài lab dùng curl để bỏ qua collector nhằm trả lời “InfluxDB có thể ghi/đọc không?”. Khi chuyển sang **Telegraf → InfluxDB**, phải test thêm input, parser, processor, buffer, output và quyền token.

Ví dụ cấu hình Telegraf OSS 2.x đọc RAM máy và xuất vào cùng bucket lab:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  omit_hostname = false

[[inputs.mem]]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "readiness_lab"
~~~

Khi Telegraf chạy, dùng Data Explorer/Flux tìm measurement **mem** trong 15 phút gần nhất. Nếu curl ghi/đọc thành công nhưng Telegraf không có metric, khoanh vùng ở **agent config, plugin input, output URL, token, logs hoặc flush**. Đừng chỉ dùng **telegraf --test** làm bằng chứng output đã ghi vì chế độ test có hành vi thu thập/hiển thị khác vận hành liên tục; cần xác nhận dữ liệu trong bucket bằng query.

Với InfluxDB 3 Core, output native **outputs.influxdb_v3** dùng **database** và token v3 trên bản Telegraf có plugin; có thể dùng API v2 compatibility theo tài liệu khi bản Telegraf chưa có output native. Không copy cứng organization/bucket thành tham số native v3.

### 11.2. Trực quan hóa sau khi query có dữ liệu

Kết nối một công cụ dashboard (InfluxDB UI trên OSS 2.x hoặc Grafana với data source phù hợp). Xác nhận **đúng source/database**, query có cột thời gian, giá trị nhiệt độ và tag **device** để chia đường. Chọn time range **15 phút**, đúng timezone hiển thị và refresh interval. Nếu bảng query có hàng nhưng panel trống, điều tra cấu hình panel thay vì ghi thêm point.

### 11.3. Cảnh báo là phép kiểm nâng cao

Một point **ok=true** không tự tạo cảnh báo. Khi đã có dữ liệu, có thể thử hai loại rule độc lập:

- **Threshold:** nếu **temperature_c > 32°C** trong một cửa sổ thích hợp, kích hoạt cảnh báo theo device/site.
- **Missing data/deadman:** nếu sensor dự kiến gửi mỗi 10 giây nhưng không có mẫu trong 2 phút, cảnh báo mất kết nối.

InfluxDB OSS 2.x có **Checks** và **Notification Rules**; trên 3 Core, dùng Grafana Alerting hoặc cơ chế xử lý/cảnh báo phù hợp với bản triển khai. Phải kiểm tra đường gửi thông báo riêng; thành công của vòng curl write/read **chưa chứng minh alert hoạt động**.

## 12. Bảng sự cố thường gặp: nhìn triệu chứng để khoanh vùng

| Triệu chứng | Khả năng lớn | Kiểm tra thực tế |
| --- | --- | --- |
| **curl: connection refused** | Chưa chạy dịch vụ, sai port, bind/port mapping | Kiểm tra process/container, URL, firewall |
| **TLS handshake/certificate error** | Dùng http/https sai, chứng chỉ nội bộ không được tin | Kiểm tra scheme, CA và cấu hình proxy |
| **/health 401 trên v3 Core** | Token chưa gửi hoặc sai | Gửi **Authorization: Bearer** đúng token |
| **/ping trả 404 khi dùng HEAD trên v3** | Sai HTTP method | Dùng **GET /ping** |
| **Write 401/403** | Token sai hoặc thiếu quyền ghi target | Kiểm tra quyền bucket/database, loại header |
| **Write 404** | URL/API sai hoặc target không tồn tại | Kiểm tra endpoint v2/v3, tên bucket/db |
| **Write 400** | Line protocol sai, field type conflict, timestamp/precision | Xem response body và payload thô |
| **Write 422 trên v3** | Vượt schema limit (table/columns/tags/fields) | Kiểm tra lỗi schema cụ thể của 3 Core |
| **Write 204, query trả rỗng** | Sai time range, org/bucket/database, measurement, field hoặc tag | Query raw với target đúng, nới khoảng thời gian |
| **Query 401/403** | Token chỉ có quyền write | Dùng token read hoặc role phù hợp |
| **Flux báo không hợp lệ ở v3 Core** | Core không hỗ trợ Flux native | Dùng SQL/InfluxQL qua endpoint v3 |
| **Giá trị ở năm 1970** | Timestamp ms bị hiểu thành ns | So timestamp số với precision ở URL |
| **Ghi được nhưng mất point cũ** | Retention ngắn hoặc timestamp quá cũ | Kiểm tra retention bucket/database |
| **Dashboard rỗng, API query có dữ liệu** | Panel filter, datasource, unit/timezone, refresh | Thử xem bảng query trong dashboard |
| **Ghi nhiều lần thấy cùng point** | Test lặp với tag/time cố định, retry trùng | Xem khóa point; test bổ sung run ID và timestamp hợp lệ |

Ở InfluxDB 3 Core, **accept_partial** mặc định có thể cho phép một phần batch được ghi trong khi API báo lỗi các dòng khác. Khi test cả batch, có thể đặt **accept_partial=false** để yêu cầu từ chối toàn bộ nếu có dòng không hợp lệ. Đừng hiểu 400 từ batch nhiều dòng là “chắc chắn không có dòng nào được ghi” khi đang để chế độ partial mặc định.

## 13. Checklist nghiệm thu một vòng ghi/đọc đầu tiên

Ghi kết quả theo bảng sau để người khác có thể lặp lại:

| Mục xác nhận | Tiêu chí PASS | Minh chứng nên lưu trong runbook |
| --- | --- | --- |
| Phiên bản | Đúng sản phẩm, URL, API | Version/ping và endpoint |
| Health | Trả code/body hợp lệ theo phiên bản | HTTP code + một dòng trạng thái |
| Target | Org/bucket hoặc database tồn tại, retention phù hợp | Tên target, thời gian lưu |
| Token | Quyền write và read đã được xác minh | Quyền/role, **không lưu token thật** |
| Write | POST line protocol trả code thành công | HTTP 204, measurement/table và thời gian test |
| Read | Query trả đúng point vừa gửi | time, device, site, temperature_c=26.4 |
| Timestamp | Thời điểm đúng, đơn vị đúng, nằm trong range | UTC timestamp trong response |
| Schema | Tags và fields đúng, không lẫn float/boolean | Query raw hoặc bảng field types |
| Dashboard | Panel hiển thị đúng dữ liệu khi dùng | Query/panel và time range |
| Alert/collector | Nếu đã triển khai, xác nhận riêng | Metric từ Telegraf và test rule |

Mẫu kết quả minh họa:

~~~text
PRODUCT: InfluxDB OSS 2.x
HOST: http://localhost:8086
TARGET: org=plant-ops, bucket=readiness_lab
HEALTH: HTTP 200, status=pass
WRITE: HTTP 204
READ: 1+ rows, measurement=first_probe, device=demo-01, temperature_c=26.4
WINDOW: last 15 minutes
RESULT: PASS
~~~

**Mẫu này là kỳ vọng để đối chiếu**, không phải nhật ký đã chạy thật. Khi thất bại, ghi rõ bước cuối cùng còn PASS, lỗi đầu tiên và response thực tế để tránh chạy lại vô hướng.

## 14. Bài tập tự kiểm tra có đáp án

**Bài 1 — Health chưa đủ.** Một ứng dụng thấy **/health** của OSS 2.x trả status pass nhưng Flux query báo 403. Hệ thống đã sẵn sàng chưa?

**Đáp án:** **Chưa đạt mục tiêu ứng dụng**. Health chỉ kiểm tra tình trạng dịch vụ; cần token có quyền đọc bucket đúng. Ghi và đọc cũng cần được xác minh riêng.

**Bài 2 — 204 không có body.** API write trả **HTTP 204** và response body rỗng. Đây có phải lỗi không?

**Đáp án:** Không. **204 No Content** là kết quả thành công thường gặp trên write API. Tiếp tục query đúng target/range để xác nhận point.

**Bài 3 — Nhầm thế hệ.** Đã cài **InfluxDB 3 Core**, nhưng dùng **/api/v2/query** với Flux như OSS 2.x. Cách sửa?

**Đáp án:** Dùng **/api/v3/query_sql** và SQL hoặc endpoint InfluxQL được Core hỗ trợ. Đích native v3 là **database**, không phải bucket/org như OSS 2.x.

**Bài 4 — Lỗi precision.** Dòng line protocol có số **1735689600000** (ms của năm 2025) nhưng request v2 không đặt precision. Vì sao Data Explorer chọn năm 2025 không thấy?

**Đáp án:** V2 mặc định nanosecond, khiến số bị hiểu thành mốc năm **1970**, hoặc bị retention từ chối/loại. Đặt **precision=ms**, hoặc gửi timestamp được đổi đúng sang ns.

**Bài 5 — Đọc thiếu mẫu.** Ghi thành công point **first_probe,device=demo-01**, nhưng query lọc **device=Demo-01** trả rỗng. Nguyên nhân?

**Đáp án:** Tag values **case-sensitive**; **demo-01** và **Demo-01** là hai giá trị khác. Dùng giá trị gốc hoặc chuẩn hóa từ nguồn.

**Bài 6 — Trùng điểm khi thử nhiều lần.** Hai nguồn cùng measurement, cùng tag set và cùng timestamp nhưng field nhiệt độ khác nhau; vì sao không thấy hai point độc lập?

**Đáp án:** Cả hai có **cùng danh tính point** theo measurement/table + tag set + timestamp. Trong TSM có thể hợp nhất/ghi đè fields; trong 3 Core quy tắc xử lý xung đột khác. Cần tag thực sự phân biệt nguồn hoặc các event timestamps phù hợp, không dựa vào retry cùng khóa.

**Bài 7 — Chọn bước tiếp.** curl write/read đã PASS, nhưng Telegraf không có số liệu. Cần làm gì?

**Đáp án:** Kiểm tra Telegraf input/plugin, cú pháp parser, output URL/token, log lỗi và nhịp flush. Vì API trực tiếp đã PASS, ưu tiên điều tra collector/pipeline trước khi kết luận InfluxDB không hoạt động.

## 15. Tài liệu chính thức để đối chiếu

Tài liệu và API có thể thay đổi theo phiên bản nhỏ; khi triển khai hãy chọn đúng sản phẩm đang vận hành:

1. [InfluxDB OSS 2.x — API quick start: health, write, Flux query](https://docs.influxdata.com/influxdb/v2/api/quick-start/).
2. [InfluxDB OSS 2.x — Write data through HTTP API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
3. [InfluxDB OSS 2.x — Query API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
4. [InfluxDB 3 Core — Server information: health và ping](https://docs.influxdata.com/influxdb3/core/api/server-information/).
5. [InfluxDB 3 Core — Write with /api/v3/write_lp](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
6. [InfluxDB 3 Core — SQL query with HTTP API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/).
7. [InfluxDB 3 Core — Create database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
8. [InfluxDB 3 Core — Write API, precision, accept_partial](https://docs.influxdata.com/influxdb3/core/api/write-data/).
9. [InfluxDB OSS 1.x — HTTP API và hệ thống](https://docs.influxdata.com/influxdb/v1/tools/api/).
10. [InfluxDB OSS 1.x — Get started with HTTP API](https://docs.influxdata.com/influxdb/v1/introduction/get-started/).
11. [Telegraf — Configuration và plugins](https://docs.influxdata.com/telegraf/v1/configuration/).

> **Kết luận thực hành:** Hệ thống chỉ đạt phép thử nhập môn khi **server phản hồi health phù hợp, target và token đúng, line protocol ghi thành công, và truy vấn phiên bản tương ứng đọc lại đúng tags, fields, timestamp của point**. Đây là nền để mở rộng sang thu thập Telegraf, retention, cảnh báo và tối ưu vận hành.
