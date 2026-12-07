# Tạo tài nguyên tường minh và tài nguyên phát sinh khi ghi dữ liệu

> **Chương:** Quản trị tài nguyên  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi học tập:** Quản trị tổ chức, không gian dữ liệu và cấu trúc phát sinh khi InfluxDB nhận metrics, dữ liệu cảm biến hoặc sự kiện; phân biệt các thế hệ InfluxDB, tags, fields, timestamp, quyền ghi/đọc, Telegraf, retention và giám sát vận hành.

## 1. Vấn đề: vì sao gửi được point không có nghĩa đã tạo đủ tài nguyên?

Nhóm triển khai muốn đưa cảm biến nhiệt độ của nhà máy lên InfluxDB. Sau khi khởi động server, họ gửi dòng line protocol:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2
~~~

Có hai nhóm đối tượng rất khác nhau:

1. **Tài nguyên quản trị phải được tạo hoặc cấp phép tường minh:** như database, organization, bucket, retention policy và token, tùy thế hệ InfluxDB.
2. **Tài nguyên hoặc cấu trúc dữ liệu hình thành khi ghi:** như measurement/table mới, tag keys, field keys, tag sets, series index hoặc các cấu trúc lưu trữ nội bộ.

Nếu chỉ gửi một point mà **bucket/database chưa tồn tại**, request thường bị từ chối. Nhưng khi đích đã tồn tại và server chấp nhận dòng hợp lệ, **measurement hoặc table cùng các nhãn/cột của point** có thể xuất hiện mà không phải viết một lệnh tạo bảng theo kiểu SQL quan hệ.

**Kết quả mong đợi:** người học giải thích được tài nguyên nào phải tạo trước, tài nguyên nào xuất hiện theo dữ liệu, khi nào thao tác ghi làm schema thay đổi, cách kiểm chứng qua vòng ghi–đọc, và cách ngăn sự hình thành tài nguyên ngoài ý muốn.

## 2. Khái niệm: tạo tường minh so với phát sinh khi ghi

### 2.1. Tạo tường minh là hành động quản trị có chủ đích

**Explicit creation** là thao tác gọi API, CLI, UI hoặc ngôn ngữ quản trị để tạo một đối tượng có vòng đời và quyền truy cập riêng. Chẳng hạn:

- Tạo **database** trong InfluxDB OSS 1.x hoặc InfluxDB 3 Core.
- Tạo **organization** và **bucket** trong InfluxDB OSS 2.x.
- Tạo/cấp **API token** thích hợp; đặt quyền đọc/ghi vào target.
- Cấu hình **retention** cho nơi lưu dữ liệu; thiết lập policy/rule thay vì mong server tự đoán.
- Tạo **Task, Check, Notification Rule** của OSS 2.x khi ứng dụng cần xử lý, cảnh báo; chúng không tự xuất hiện chỉ nhờ có metric.

Các đối tượng trên cần được xem là **hạ tầng có cấu hình**: ai sở hữu, được cấp quyền gì, lưu bao lâu, khi nào tạo/thu hồi và cách phục hồi sau lỗi.

### 2.2. Phát sinh khi ghi là hệ quả của payload hợp lệ

**Implicit creation / schema-on-write** nghĩa là engine suy ra một phần schema và tạo cấu trúc nội bộ từ line protocol đầu tiên gặp:

- Tên **measurement** (InfluxDB 1.x/2.x) hoặc **table** (InfluxDB 3 Core).
- Các **tag keys**, **field keys** và kiểu field tương ứng.
- Các tổ hợp **measurement + tag set** để lập chỉ mục series trong TSM.
- Cấu trúc ghi/lưu nội bộ (write buffers, WAL, shard/segment, TSM/Parquet files, metadata) phát sinh theo cơ chế engine và chu kỳ flush/compaction, **không nhất thiết là một file được tạo sau mỗi point**.

Tự động phát sinh **không đồng nghĩa** có quyền tạo mọi đối tượng quản trị. Server sẽ không tự tạo một bucket OSS 2.x mới nếu client ghi nhầm bucket; không tự cấp token có quyền đọc; cũng không tự tạo alert, data source Grafana hoặc thiết lập quyền tenant.

### 2.3. Sơ đồ luồng quyết định

~~~mermaid
flowchart TD
    A["Client gửi line protocol"] --> B{"Đích ghi tồn tại?"}
    B -->|Không| C["Lỗi: cần tạo database/bucket trước"]
    B -->|Có| D{"Token/quyền hợp lệ?"}
    D -->|Không| E["Lỗi: từ chối ghi"]
    D -->|Có| F{"Payload và schema hợp lệ?"}
    F -->|Không| G["Lỗi parse/kiểu dữ liệu/giới hạn"]
    F -->|Có| H["Tiếp nhận point"]
    H --> I["Ghi nhận measurement/table, tags và fields mới khi cần"]
    I --> J["WAL/đệm/ghi lưu trữ theo engine"]
    J --> K["Query kiểm chứng time, tags, fields"]
~~~

Đường đi thực tế khác nhau giữa các phiên bản, nhưng nguyên tắc quan trọng là **tài nguyên quản trị được kiểm soát trước**, rồi **đầu vào hợp lệ có thể làm xuất hiện dữ liệu và schema mới**.

## 3. Bảng đối chiếu giữa ba thế hệ InfluxDB

| Câu hỏi | InfluxDB OSS 1.x (TSM) | InfluxDB OSS 2.x (TSM) | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Không gian dữ liệu do quản trị tạo | **Database**, retention policy tùy yêu cầu | **Organization** và **bucket** | **Database** |
| Lệnh/API tạo điển hình | InfluxQL **CREATE DATABASE**; **CREATE RETENTION POLICY** | CLI/UI/API tạo bucket; org được thiết lập/tạo bởi quản trị | CLI/API tạo database |
| Ghi dữ liệu vào đâu? | **/write?db=...** (tùy rp) | **/api/v2/write?org=...&bucket=...** | **/api/v3/write_lp?db=...** |
| Khi gửi tên nhóm dữ liệu chưa có | Measurement xuất hiện từ point hợp lệ | Measurement xuất hiện từ point hợp lệ | Table có thể được tạo theo lần ghi đầu |
| Khi có tag/field key mới | Index/schema quan sát được cập nhật theo dữ liệu | Tương tự mô hình measurement + tags + fields | Tạo/thêm **cột** tag hoặc field theo schema trên ghi |
| Kiểu dữ liệu field | TSM áp dụng quy tắc type theo shard; xung đột có thể bị từ chối | TSM áp dụng quy tắc type; xung đột có thể bị từ chối | Kiểu cột trong table phải nhất quán, xung đột bị từ chối |
| Lưu trữ nội bộ | WAL/cache, shard groups, TSM và index (inmem/TSI) | TSM, WAL/shard/index tùy engine | Buffer/WAL, columnar storage/Parquet |
| Ngôn ngữ đọc điển hình | **InfluxQL** | **Flux** | **SQL** hoặc **InfluxQL** |
| Retention quản trị ở đâu? | **Retention policy** gắn database | **Retention của bucket** | **Retention của database** |
| Có tự tạo database/bucket khi ghi nhầm tên? | **Không nên trông đợi** | **Không** | **Không** |

**Lưu ý về InfluxDB 3:** Core không phải “InfluxDB 2.x với SQL thay Flux”. Khái niệm database/table, cách materialize cột và chi phí schema khác TSM; cần xem tài liệu đúng **sản phẩm và bản phát hành** khi cấu hình. Một số endpoint **tương thích v1/v2** của 3 Core giúp client cũ ghi, nhưng điều đó không biến database v3 thành organization/bucket native v2.

## 4. Giải phẫu line protocol và hiệu ứng tạo schema

Xét ba dòng được gửi vào **cùng một đích dữ liệu đã có**:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
sensor_readings,device=s-18,site=plant-a temperature_c=31.2 1735689600000000000
sensor_readings,device=s-17,site=plant-a humidity_pct=64.2 1735689660000000000
~~~

| Phần | Đã biết từ ví dụ | Có thể được phát hiện/tạo khi ghi |
| --- | --- | --- |
| Measurement/table | **sensor_readings** | Tên mới trở thành nhóm dữ liệu trên TSM hoặc table v3 |
| Tag keys | **device**, **site** | Nhãn/cột tag mới được nhận diện |
| Tag values | **s-17**, **s-18**, **plant-a** | Các tổ hợp tag set hình thành khi xuất hiện |
| Field keys | **temperature_c**, **humidity_pct** | Field mới xuất hiện; v3 thêm cột field |
| Field types | **float** | Engine ràng buộc kiểu theo quy tắc phiên bản |
| Timestamp | Hai instant UTC cách nhau 60 giây | Giá trị thời gian của point, không tạo bucket/DB |

Dữ liệu trên sử dụng Unix timestamp **nanosecond**. Trong API v1/v2 cần khai báo hoặc dùng mặc định đúng **ns**; API native v3 hỗ trợ đơn vị **nanosecond** hoặc tự nhận diện theo chế độ auto. Đối với việc thử ghi/đọc lần đầu, có thể **bỏ timestamp** để server gán thời gian hiện tại; tránh đưa nhầm mốc 2025 vào bucket chỉ giữ dữ liệu gần đây.

### 4.1. Điểm giống và khác của tên schema

Trên InfluxDB 1.x/2.x, measurement **sensor_readings** không được quản trị như một SQL table cần chạy **CREATE TABLE** trước khi ghi. Khi point đầu tiên hợp lệ đi vào measurement mới, hệ thống có thể truy vấn measurement, tag keys và field keys vừa xuất hiện.

Trên InfluxDB 3 Core, phần trước dấu cách đầu tiên trong line protocol trở thành tên **table**. Ghi table chưa có trong database có thể tạo table/schema tương ứng. Cột **time** cùng các cột tag/field được diễn giải theo mô hình v3; các tên field mới khi ghi có thể mở rộng schema của table.

**Một tên xuất hiện trong payload không phải cam kết tạo thành công**: payload còn phải đúng cú pháp, đúng permission, trong giới hạn schema, đúng loại field, và được API chấp nhận.

### 4.2. Tài nguyên “nội bộ” không phải thứ client tự quản lý

WAL, TSM files, shard groups, compaction và Parquet files là cấu trúc lưu trữ theo engine. Không dựa vào số lần gọi write để suy ra **số file được tạo**. Không tự can thiệp đường dẫn nội bộ chỉ để “khởi tạo” resource. Dọn dẹp, backup và recovery phải theo API/quy trình của bản InfluxDB đang dùng.

## 5. Thực hành A — tạo tường minh bucket của InfluxDB OSS 2.x, để measurement tự xuất hiện

Các ví dụ dưới đây giả định:

- InfluxDB **OSS 2.x** chạy ở **http://localhost:8086**.
- Organization **plant-ops** đã tồn tại sau setup.
- CLI **influx** được cấu hình URL/org/token hoặc có môi trường xác thực tương ứng.
- Bucket **resource_lab** chưa tồn tại, token có quyền tạo bucket ở bước tạo, và token đọc/ghi bucket sau đó.
- Ví dụ chạy từ shell **Bash** có curl. Chỉ thực hiện nếu server bạn dùng thực sự là **OSS 2.x**.

### 5.1. Bước A1 — tạo bucket có retention tường minh

~~~bash
influx bucket create \
  --name resource_lab \
  --org plant-ops \
  --retention 168h
~~~

**168h = 7 ngày**. Nếu bucket đã tồn tại thì **không tạo lại**; kiểm tra bằng CLI/UI với quyền phù hợp. Khi tạo bucket, quản trị phải chọn organization, retention và quyền thích hợp. Bucket là tài nguyên thực sự được khai báo, **không tự sinh chỉ từ tên xuất hiện trong line protocol**.

Nếu chưa có token đọc/ghi cho lab, người quản trị cần cấp quyền vào bucket bằng chức năng quản trị của OSS 2.x. Ví dụ sau dùng **INFLUX_TOKEN** đã được cấp với cả quyền **read** và **write**:

~~~bash
export INFLUX_TOKEN='THAY_BANG_TOKEN_READ_WRITE_DUNG_BUCKET'
~~~

Trong môi trường thực, không đưa token vào Git, lịch sử shell dùng chung, log và tài liệu có thể chia sẻ; ưu tiên secret manager, tài khoản đặc quyền tối thiểu và HTTPS.

### 5.2. Bước A2 — ghi measurement chưa từng tồn tại

Cố ý **không tạo measurement** trước. Gửi một point không có timestamp để server gán thời gian nhận:

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=resource_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'sensor_readings,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2'
~~~

Kỳ vọng **HTTP 204 No Content**. Lệnh này **không tạo bucket**; nó ghi point vào **bucket đã tạo**, từ đó measurement **sensor_readings** và các tags/fields có thể được nhìn thấy ở những truy vấn sau. HTTP 204 thành công không kèm body là bình thường.

### 5.3. Bước A3 — đọc lại bằng Flux

~~~bash
curl -sS --request POST \
  'http://localhost:8086/api/v2/query?org=plant-ops' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary '
from(bucket: "resource_lab")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "sensor_readings" and
    r._field == "temperature_c" and
    r.device == "s-17" and
    r.site == "plant-a"
  )
  |> keep(columns: ["_time", "_value", "device", "site"])
'
~~~

Kỳ vọng ít nhất một hàng chứa **device=s-17**, **site=plant-a**, **_value=26.4** và **_time** ở gần thời điểm ghi.

**Có thể kiểm tra các keys phát sinh** bằng Flux:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
  bucket: "resource_lab",
  measurement: "sensor_readings",
  start: -15m,
)

schema.measurementFieldKeys(
  bucket: "resource_lab",
  measurement: "sensor_readings",
  start: -15m,
)
~~~

Trong Data Explorer, thực hiện hai biểu thức schema **riêng** nếu môi trường query của bạn không ghép kết quả theo cách mong muốn. Tag keys dự kiến: **device**, **site**; field keys dự kiến: **temperature_c**, **humidity_pct**.

### 5.4. Bước A4 — chứng minh bucket không được tạo tự động khi ghi

Nếu client đổi **bucket=resource_lab** thành một bucket **không tồn tại** (ví dụ **resource_lab_typo**), write API không có trách nhiệm tự tạo bucket mới. Endpoint có thể báo lỗi target không tồn tại hoặc không được phép truy cập tùy token và trạng thái. **Không thực hiện hàng loạt lệnh cố ý sai** trên production; mục tiêu là hiểu ranh giới quyền của API.

**Kết luận nhánh A:** **bucket/org/token** được cấu hình tường minh; **measurement và schema của point** phát sinh theo lần ghi hợp lệ.

## 6. Thực hành B — InfluxDB 3 Core tạo database trước, table xuất hiện khi ghi

Ví dụ giả định:

- **InfluxDB 3 Core** ở **http://localhost:8181**.
- CLI **influxdb3** đúng phiên bản đã cài.
- Có admin token để tạo database và token thích hợp cho write/query.
- Database **resource_lab** chưa có; tạo mới cho môi trường lab, không ghi nhầm vào dữ liệu production.

### 6.1. Bước B1 — tạo database tường minh

~~~bash
export INFLUXDB3_AUTH_TOKEN='THAY_BANG_TOKEN_HOP_LE_INFLUXDB3_CORE'

influxdb3 create database \
  --retention-period 7d \
  resource_lab
~~~

Tùy cách thiết lập CLI, host và token được lấy từ cấu hình hoặc biến môi trường; nếu chưa cấu hình, cung cấp **--host** và tùy chọn xác thực được **bản CLI hiện dùng** hỗ trợ. Lệnh tạo database yêu cầu **quyền admin phù hợp**. Nếu database đã tồn tại, không tạo trùng.

**Retention 7 ngày** ở đây là quyết định quản trị ngay từ khi tạo database. Các quy tắc về sửa retention và tên flag cần đối chiếu với bản InfluxDB 3 Core thực tế; không giả định có thể đổi chính sách bất kỳ lúc nào chỉ bằng viết point.

Không cần viết **SQL CREATE TABLE** chỉ để gửi line protocol lần đầu. Core có cơ chế tạo table/columns từ write request.

### 6.2. Bước B2 — ghi bảng mới qua API v3 native

~~~bash
curl -sS -i --request POST \
  'http://localhost:8181/api/v3/write_lp?db=resource_lab&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor_readings,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2'
~~~

Với database và token hợp lệ, điểm được chấp nhận thường trả **HTTP 204 No Content**. Trong một database chưa có **sensor_readings**, point hợp lệ có thể **tạo table sensor_readings cùng cột time/device/site/temperature_c/humidity_pct**.

Tham số **accept_partial=false** giúp smoke test batch rõ ràng: khi một dòng sai, API từ chối toàn bộ batch thay vì chấp nhận một phần và khiến người kiểm tra hiểu nhầm. Cách API báo lỗi khi schema không khớp cần kiểm tra response body, không chỉ HTTP status code.

### 6.3. Bước B3 — truy vấn table vừa phát sinh bằng SQL

~~~bash
curl -sS --get 'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=resource_lab' \
  --data-urlencode "q=SELECT time, device, site, temperature_c, humidity_pct FROM sensor_readings WHERE time >= NOW() - INTERVAL '15 minutes' AND device = 's-17' ORDER BY time DESC LIMIT 10" \
  --data-urlencode 'format=json'
~~~

Kỳ vọng có hàng với **device=s-17**, **site=plant-a**, **temperature_c=26.4**, **humidity_pct=64.2** và cột thời gian hợp lệ. Thử thêm:

~~~sql
SELECT *
FROM sensor_readings
WHERE time >= NOW() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 10;
~~~

Nếu query báo **table không tồn tại**, hãy kiểm tra trước **database**, quyền token, response 204 của write và cách viết tên table. Nếu table đã tồn tại nhưng filter không ra dữ liệu, mở query không filter device rồi kiểm tra giá trị thực, timestamp và retention.

### 6.4. Bước B4 — thêm field mới để quan sát schema-on-write

Một điểm thứ hai có field mới **battery_pct**:

~~~bash
curl -sS -i --request POST \
  'http://localhost:8181/api/v3/write_lp?db=resource_lab&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-binary 'sensor_readings,device=s-17,site=plant-a temperature_c=26.8,battery_pct=86.5'
~~~

Khi write hợp lệ, schema table v3 có thể được mở rộng để chứa **battery_pct**. Các hàng cũ không có giá trị này có thể hiển thị **NULL** ở cột battery_pct. Việc tạo một cột mới là **hệ quả của dữ liệu ghi**, không phải hành động tạo bucket/database.

**Nhưng không tùy tiện mở rộng schema:** field mới phải đúng loại dữ liệu và nằm trong giới hạn số cột/tags/fields của phiên bản; table không nên có một cột mới cho mọi device ID, request ID hoặc tên metric động. Hãy thử trong môi trường lab trước khi triển khai Telegraf hoặc writer thực tế.

## 7. Nhánh tham khảo — InfluxDB OSS 1.x: database, retention policy và measurement

Nếu đang chạy **OSS 1.x** thay cho v2/v3, mục tiêu quản trị tương đương nhưng cú pháp khác. Ví dụ dưới đây chỉ phù hợp với môi trường lab có xác thực đã tắt hoặc đã được cấu hình phù hợp. **Không mở tắt auth trên production chỉ để chạy ví dụ.**

### 7.1. Tạo database

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'q=CREATE DATABASE resource_lab'
~~~

Trên OSS 1.x, thao tác **CREATE DATABASE** có thể tạo retention policy mặc định **autogen** tùy cấu hình. Để minh bạch thời hạn lưu 7 ngày, quản trị có thể định nghĩa policy riêng:

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'q=CREATE RETENTION POLICY "rp_7d" ON "resource_lab" DURATION 7d REPLICATION 1 DEFAULT'
~~~

Trường hợp đã có DB/policy, cần kiểm tra tên/cấu hình rồi quyết định thao tác thay đổi an toàn, không lặp lệnh CREATE. Tài liệu InfluxQL của bản v1 sẽ xác định cụ thể cú pháp quyền admin và retention. Xem policy đã có:

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'db=resource_lab' \
  --data-urlencode 'q=SHOW RETENTION POLICIES ON "resource_lab"'
~~~

### 7.2. Measurement xuất hiện khi write

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/write?db=resource_lab&rp=rp_7d' \
  --data-binary 'sensor_readings,device=s-17,site=plant-a temperature_c=26.4'
~~~

Sau response thành công (thường **204**), có thể truy vấn:

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'db=resource_lab' \
  --data-urlencode 'q=SHOW MEASUREMENTS'
~~~

Và đọc point:

~~~bash
curl -sS --get 'http://localhost:8086/query' \
  --data-urlencode 'db=resource_lab' \
  --data-urlencode "q=SELECT temperature_c FROM sensor_readings WHERE time > now() - 15m"
~~~

Không cần một lệnh **CREATE MEASUREMENT** trước lần ghi. V1 lưu dữ liệu theo database + retention policy; các measurements, field keys, tag keys và series xuất hiện khi point được tiếp nhận.

**So sánh:** OSS 1.x dùng **database + RP**, OSS 2.x dùng **org + bucket**, Core v3 dùng **database + table**. Không quy đổi chúng thành cùng một tài nguyên chỉ vì cùng chứa dữ liệu chuỗi thời gian.

## 8. Khi schema tự phát sinh: những ràng buộc không tự biến mất

### 8.1. Field type nhất quán

Đối với InfluxDB line protocol:

~~~text
# Float hợp lệ:
sensor_readings,device=s-17 temperature_c=26.4

# Integer: hậu tố i rất quan trọng:
sensor_readings,device=s-17 sample_count=100i

# Boolean:
sensor_readings,device=s-17 online=true

# String field: phải dùng nháy kép:
sensor_readings,device=s-17 firmware="v2.8.1"
~~~

Nếu trước đó **temperature_c** là field **float**, rồi một writer gửi **temperature_c="26.4"** (chuỗi) vào cùng measurement/table, sẽ xuất hiện xung đột kiểu hoặc dữ liệu không đồng nhất tùy engine/shard. **Trên InfluxDB 3 Core, kiểu cột đã thiết lập không được tự đổi theo point mới**; write không hợp lệ có thể bị từ chối.

**Trên TSM 1.x/2.x**, các ràng buộc loại field có thể áp dụng trong phạm vi shard; có những hành vi khác biệt khi dữ liệu nằm ở các shard khác nhau. Dù vậy, ứng dụng sản xuất nên **duy trì kiểu field thống nhất toàn bộ vòng đời measurement**, không tận dụng khác biệt shard như một phương pháp migration.

### 8.2. Tag/field key, measurement/table name phải ổn định

~~~text
# Có chủ đích: một tên field cố định, device khác nhau qua tag:
sensor_readings,device=s-17 temperature_c=26.4
sensor_readings,device=s-18 temperature_c=31.2

# Thiết kế xấu: mỗi device thành tên field mới:
sensor_readings temperature_s17=26.4
sensor_readings temperature_s18=31.2
~~~

Ở InfluxDB 3 Core, các field keys mới có thể tạo **cột mới**, dẫn đến table quá rộng. Trên TSM, việc tạo tên field không giới hạn khiến cấu trúc dữ liệu khó truy vấn và quản trị; đổi measurement liên tục theo ID thiết bị cũng có thể làm tăng metadata.

Tương tự, **device=s-17** và **device=S-17** là hai giá trị tag khác nhau. Tag key **device** và **device_id** cũng là hai tên khác nhau. Hãy chuẩn hóa naming convention, ví dụ **snake_case** cho tag keys và field keys.

### 8.3. Giá trị biến động không nên trở thành tag tùy tiện

Một điểm với tag **request_id** duy nhất sẽ tạo tag set mới theo mỗi request. TSM phải index nhiều series; InfluxDB 3 Core chịu cardinality cao tốt hơn nhưng vẫn tốn tài nguyên query, schema, dữ liệu và quản trị. Chọn **device_id** ổn định làm tag khi cần dashboard mỗi thiết bị; đưa ID duy nhất theo từng sự kiện vào field hoặc hệ thống logs/traces nếu mục đích là truy vết request.

**Không xóa tag định danh nguồn chỉ để giảm cardinality:** hai sensor đo cùng timestamp nếu mất tag device có thể trùng identity point, làm sai dữ liệu. Khi cần metric tổng hợp theo site, phải tính aggregate có chủ ý.

### 8.4. Các điểm trùng không phải câu lệnh UPDATE

Trong TSM, point được xác định bởi measurement + tag set + timestamp, có thể hợp nhất các field keys và ghi đè field trùng theo quy tắc engine. Trong InfluxDB 3 Core, dữ liệu có primary key liên quan tag set + timestamp nhưng không nên giả định mọi trường hợp ghi lặp đều có thứ tự thắng xác định. Cả hai đều không thay thế cơ chế **UPDATE giao dịch** của một database quan hệ.

Khi writer retry, cần phân biệt **replay cùng event timestamp** với **gửi phép đo mới**. Nếu không có timestamp, server gán thời điểm hiện tại: retry có thể tạo point mới, dù về nghiệp vụ đó là cùng một mẫu.

## 9. Những tài nguyên luôn cần chủ động quản trị

### 9.1. Retention không tự suy ra từ data

Gửi dữ liệu cảm biến mỗi 10 giây không cho server biết công ty muốn giữ raw 7 ngày hay 1 năm. Hãy xác định thời gian lưu dựa vào nhu cầu:

| Loại dữ liệu | Thời hạn minh họa | Mục đích |
| --- | --- | --- |
| Metrics raw tần suất cao | **7 ngày** | Điều tra sự cố gần nhất |
| Metrics tổng hợp 5 phút | **90 ngày** | Xu hướng và capacity planning |
| Sự kiện/audit có yêu cầu pháp lý | Theo **quy định nội bộ và pháp luật** | Không dùng retention ví dụ như chính sách bắt buộc |
| Dữ liệu lab | **1–7 ngày** | Tiết kiệm dung lượng, dễ dọn |

Các thời hạn này là **ví dụ thiết kế**, không phải mặc định chung của InfluxDB.

- OSS 1.x: dùng **retention policy** và có thể thực hiện downsampling bằng **Continuous Queries** tùy kiến trúc.
- OSS 2.x: retention gắn với **bucket**; muốn rollup có thể dùng **Flux Tasks** và bucket đầu ra riêng.
- InfluxDB 3 Core: retention gắn với **database**, các phương thức tổng hợp/xử lý phụ thuộc tính năng Core và dịch vụ xử lý tương ứng. Không giả định Core chạy Flux Tasks native.

Retention quản lý **tuổi dữ liệu theo timestamp**; một point quá cũ có thể bị từ chối hoặc nhanh chóng bị xóa tùy sản phẩm/chính sách. Đừng thử dữ liệu năm 2025 trong database giữ 7 ngày của năm 2026 rồi kết luận write API bị lỗi.

### 9.2. Token và quyền hạn

| Tài nguyên | Phân công điển hình | Không nên tự phát sinh từ dữ liệu |
| --- | --- | --- |
| Organization / database / bucket | Platform admin/IaC | Chỉ bởi tên trong line protocol |
| Write token cho Telegraf | Token quyền ghi giới hạn target | Tạo mỗi khi metric mới đến |
| Read token/dashboard credential | Quyền đọc target, quản lý bí mật | Cấp tự động theo một tag value |
| Retention, backup, monitoring | Quy trình vận hành/IaC | Suy ra từ số point |
| Alert rule và notification channel | SRE/operations | Tự tạo chỉ vì một field vượt ngưỡng |

Tags như **tenant_id=acme** hữu ích cho nhóm dữ liệu, nhưng **không tự cô lập quyền đọc giữa tenant A/B**. Phân quyền cần dùng cơ chế thực tế của sản phẩm, database/bucket và lớp API/application; không chỉ dựa vào quy ước người dùng sẽ thêm **WHERE tenant_id**.

### 9.3. Những tài nguyên nội bộ được quản lý tự động

Shard/TSM files, series indexes, WAL, buffers, Parquet files, segment metadata được engine tạo hoặc tổ chức khi có dữ liệu và theo tiến trình nền. Chúng là thành phần **để quan sát và vận hành**, không phải thứ client thêm vào line protocol.

Không ghi trực tiếp vào thư mục dữ liệu của server hoặc tạo các file nội bộ bằng script tự chế. Muốn backup, migrate hoặc phục hồi dữ liệu, hãy dùng công cụ/khuyến nghị đúng version, kiểm tra tính toàn vẹn và quyền hạn.

## 10. Telegraf: tác nhân có thể mở rộng schema ngoài ý muốn

### 10.1. Luồng thu thập

~~~mermaid
flowchart LR
    S["Cảm biến / application"] --> M["MQTT / gateway"]
    M --> T["Telegraf inputs + processors"]
    T --> O["Output InfluxDB"]
    O --> D["Bucket hoặc database đã được tạo trước"]
    D --> X["Measurement/table và schema phát sinh từ points"]
    X --> Q["Query, Grafana và alert"]
~~~

Telegraf không chỉ là đường ống: các plugin input/processors có thể **thêm tags**, **đổi tên fields**, **gán hostname** hoặc sinh measurement mới. Đây là nguồn làm schema khác dự kiến dù ứng dụng gốc gửi payload đúng.

### 10.2. Cấu hình mẫu cho OSS 2.x

Giả định broker MQTT ở **127.0.0.1:1883**, InfluxDB OSS 2.x ở **127.0.0.1:8086**, bucket **resource_lab** và token write đã tạo tường minh:

~~~toml
[agent]
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  omit_hostname = true

[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/sensors"]
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "resource_lab"
~~~

Trong ví dụ, **omit_hostname=true** giúp tránh tag **host** tự chèn từ agent. Trong production, có thể cần host nhưng phải biết ảnh hưởng lên tag set và cardinality. **data_format="influx"** đọc line protocol nguyên bản; nó không tự biến các đoạn của MQTT topic thành tag nếu chưa có parser/processor mapping.

Gửi message thử trên broker không yêu cầu authentication:

~~~bash
mosquitto_pub -h 127.0.0.1 \
  -t factory/line-2/sensors \
  -m 'sensor_readings,device=s-19,site=plant-a temperature_c=27.6,humidity_pct=60.1'
~~~

Lúc này, measurement có thể nhận **tag value mới device=s-19** mà **không tạo bucket mới**. Nếu writer vô tình phát tên **sensor_readngs** (sai chính tả), server có thể nhận như một **measurement mới**. Vì vậy schema-on-write phải đi với kiểm soát cấu trúc payload.

### 10.3. Nếu đích là InfluxDB 3 Core

Với bản Telegraf có **outputs.influxdb_v3**, output native sử dụng **database** và token v3:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "$INFLUXDB3_AUTH_TOKEN"
  database = "resource_lab"
~~~

Không giữ **organization/bucket** như cấu hình native v2. Một số môi trường có endpoint tương thích với client cũ, nhưng phải cấu hình theo tài liệu API cụ thể. Database và quyền vẫn phải tạo trước; Telegraf không nên tự có quyền admin tạo database mới.

### 10.4. Cơ chế ngăn “resource explosion”

Thiết lập hợp đồng dữ liệu rõ ràng cho Telegraf và application:

1. Measurement/table names nằm trong **danh sách cho phép**, không nối thêm device ID hoặc ngày vào tên.
2. Tag keys cố định như **site**, **device**, **service**, **region**; không sinh key mới theo mỗi thiết bị.
3. Field keys và types được kiểm tra tại gateway/parser trước khi ghi.
4. Device IDs được chuẩn hóa; không đưa **request_id**, **UUID**, full URL động làm tag ở TSM khi không cần.
5. Quan sát số measurement/table mới, tag keys mới, lỗi type conflict và lượng series phát sinh sau một deployment.

## 11. Quản lý schema theo vòng đời thay vì để hoàn toàn ngẫu nhiên

### 11.1. Schema-on-write có lợi gì?

- **Nhanh thử nghiệm:** tạo bucket/database một lần, sau đó gửi point đầu tiên mà không phải chạy DDL cho từng measurement mới.
- **Linh hoạt:** field mới có thể được bổ sung theo phiên bản cảm biến (điều kiện tương thích type và giới hạn schema).
- **Đơn giản hóa ingestion:** Telegraf và SDK gửi line protocol nhất quán.

Nhưng sự linh hoạt này đặt trách nhiệm lên **hợp đồng payload và giám sát ingest**. Trong môi trường lớn, “không cần khai báo bảng trước” không đồng nghĩa “không cần thiết kế schema”.

### 11.2. Lỗi đánh máy tạo thành tài nguyên khác

Ví dụ hai payload:

~~~text
sensor_readings,device=s-17 temperature_c=26.4
sensor_readngs,device=s-17 temperature_c=26.5
~~~

Hai tên khác nhau (**readings** và **readngs**); chúng có thể trở thành **hai measurements/tables**. Dashboard truy vấn tên đúng sẽ không thấy điểm từ tên sai; index/schema có thể bị phân mảnh. Tương tự, **temperature_c** và **temprature_c** tạo hai field keys hoặc columns khác nhau.

Giải pháp không phải “bật auto-create mọi thứ” mà là:
- kiểm tra tên trong CI/unit tests hoặc schema validation tại collector;
- định nghĩa quy tắc đặt tên trong team;
- ghi log/phát cảnh báo khi xuất hiện measurement/table hoặc field key lạ;
- kiểm thử điểm mẫu và kết quả truy vấn ở staging trước khi đổi pipeline.

### 11.3. Schema versioning và backfill

Khi đổi field **temperature_c** sang **temperature_f**, đây không phải chỉ là đổi tên cột để dữ liệu lịch sử tự chuyển đổi. Query phải biết schema cũ/mới, hoặc tạo measurement/table mới với version có chủ đích và migrate/backfill dữ liệu.

Khi backfill, giữ timestamp sự kiện và cấu hình retention phù hợp; đồng thời xác định cách xử lý point trùng của **đúng engine**. Trong InfluxDB 3 Core, không viết lặp cùng table/tags/time rồi mặc nhiên coi đó là UPDATE/UPSERT có kết quả xác định.

### 11.4. Tách tài nguyên theo môi trường và mục đích

Một cách tổ chức rõ ràng:

| Môi trường/mục đích | Đích lưu tường minh | Dữ liệu phát sinh |
| --- | --- | --- |
| Dev thử schema | Bucket/database **telemetry_dev** | Measurements/tables thử |
| Staging xác nhận chất lượng | **telemetry_staging** | Cùng hợp đồng schema với production |
| Production raw | **telemetry_raw** | Điểm gốc từ Telegraf/sensor |
| Production rollup | **telemetry_rollup** | Điểm tổng hợp được tính có chủ đích |

Tên này là **quy ước minh họa**, không phải namespace được InfluxDB tạo tự động. Việc tách đích giúp quản trị retention, quyền, tải và dọn thử nghiệm. Đừng để một token production vô tình ghi cả dữ liệu thử nghiệm vào bucket hoặc database đang dùng.

## 12. Phát hiện sự phát sinh schema bất thường

### 12.1. TSM / OSS 1.x dùng InfluxQL

~~~sql
SHOW MEASUREMENTS;
SHOW TAG KEYS FROM "sensor_readings";
SHOW FIELD KEYS FROM "sensor_readings";
SHOW SERIES CARDINALITY;
~~~

Các lệnh trên dành cho **InfluxQL OSS 1.x** hoặc môi trường hỗ trợ InfluxQL phù hợp. Chúng giúp phát hiện measurement mới do sai tên, tag key lạ và số series cao. **SHOW SERIES CARDINALITY** không mặc nhiên chỉ đếm series có điểm trong 15 phút qua; hiểu phạm vi của lệnh trước khi so với dashboard.

### 12.2. OSS 2.x dùng Flux/schema

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
  bucket: "resource_lab",
  start: -24h,
)
~~~

Sau đó kiểm tra một measurement cụ thể:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
  bucket: "resource_lab",
  measurement: "sensor_readings",
  start: -24h,
)
~~~

~~~flux
import "influxdata/influxdb/schema"

schema.measurementFieldKeys(
  bucket: "resource_lab",
  measurement: "sensor_readings",
  start: -24h,
)
~~~

Để giám sát cardinality, có thể dùng **influxdb.cardinality()** với khoảng thời gian và bộ lọc measurement được chọn. Không coi số distinct của một tag bằng số tổ hợp tag sets; chính tổ hợp mới tạo áp lực index TSM.

### 12.3. InfluxDB 3 Core dùng SQL/query schema

Trên Core, xác nhận table và cột bằng query trong database đã chọn:

~~~sql
SELECT *
FROM sensor_readings
WHERE time >= NOW() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
~~~

Với bản Core hỗ trợ truy vấn metadata qua **information_schema**, có thể xem các cột của table:

~~~sql
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'sensor_readings'
ORDER BY ordinal_position;
~~~

Các bảng hệ thống và metadata của InfluxDB 3 có thể có phạm vi/quyền khác nhau giữa phiên bản. Nếu query information_schema không khả dụng ở cấu hình hiện tại, dùng công cụ CLI/API schema chính thức của bản Core đó thay vì suy diễn table không tồn tại.

## 13. Chẩn đoán: có phải lỗi “tạo tài nguyên” hay lỗi ghi dữ liệu?

| Biểu hiện | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| **Write 404 / bucket not found** ở OSS 2.x | Bucket chưa được tạo, sai org/bucket, proxy sai đường dẫn | Kiểm tra target, token và URL v2 |
| **Write 401/403** | Token không hợp lệ hoặc thiếu quyền ghi | Kiểm tra quyền, loại header Token/Bearer |
| **Write vào database lạ trên v3 thất bại** | Database v3 chưa tồn tại | Tạo database qua admin CLI/API đúng version |
| **Table không tồn tại sau write** | Write không thành công, sai db hoặc sai table name | Xem code/body write, query trong db đúng |
| **Có hai measurements gần giống tên** | Lỗi chính tả hoặc exporter đổi measurement | Liệt kê tên và so raw payload |
| **Một field hiển thị NULL ở các hàng cũ v3** | Field mới được thêm sau khi table đã có rows | Kiểm tra thời điểm field bắt đầu xuất hiện |
| **Type conflict** | Một field key được gửi float rồi string/int không tương thích | So types trong payload và schema cũ |
| **Cột/tag mới quá nhiều** | Key động theo device, event, ID | Dừng nguồn sinh key mới; canonical schema |
| **Series cardinality tăng trên TSM** | Tag value biến động theo request/reading | Đếm tag values, xem index, sửa tag sang field/log |
| **Ghi 204 nhưng query rỗng** | Sai time range, filter, token read, retention, precision | Query raw trong target đúng rồi kiểm tra UTC |
| **Retention xóa mẫu cũ** | Timestamp ngoài thời gian giữ | Kiểm tra policy/bucket/database, dùng now test |
| **Query tốt nhưng Grafana trắng** | Data source, timezone, bucket/db, field filter | Kiểm tra panel và time range |
| **Telegraf ghi nhưng schema lạ** | Input/processor thêm host, extra tags hoặc đổi names | Quan sát payload và tags sau ingest |

### 13.1. Mẫu điều tra tuần tự

1. Ghi rõ **InfluxDB 1.x, 2.x hay 3 Core**; không dùng nhầm lệnh của engine khác.
2. Xác nhận **server/health**, URL và credential hợp lệ.
3. Xác nhận **đích quản trị đã tồn tại**, owner, retention và quyền.
4. Gửi **một point thử đúng schema**, ghi lại response code/body.
5. Đọc raw point trong **15 phút gần nhất** hoặc khoảng tuyệt đối phù hợp.
6. Liệt kê measurement/table và tags/fields mới xuất hiện; so với danh sách mong đợi.
7. Nếu Telegraf xuất dữ liệu khác client thử, kiểm tra parser, global tags, processor và output mapping.
8. Cuối cùng mới kiểm tra dashboard, downsampling, cảnh báo, retention/backfill và performance.

### 13.2. Những hành động không nên làm

- Không cấp **admin token** cho mọi Telegraf writer chỉ để tránh lỗi permission.
- Không tắt xác thực hoặc đổi retention production chỉ để “thử nhanh” một request.
- Không tự xóa thư mục WAL/TSM/Parquet để dọn measurement sai tên.
- Không coi HTTP **204** là toàn bộ pipeline đã đúng: cần readback.
- Không ghi dữ liệu thử vào production rồi mong auto-retention xóa ngay tức thì.
- Không sử dụng **WHERE tenant_id** như một lớp phân quyền duy nhất.

## 14. Checklist nghiệm thu và bài tập thực hành

### 14.1. Checklist một luồng mới

| Hạng mục | Tiêu chí PASS |
| --- | --- |
| Thế hệ | Đã xác nhận sản phẩm/version và API tương ứng |
| Namespace | Database/bucket đã được tạo tường minh |
| Authorization | Có token quyền tối thiểu, read/write phân biệt |
| Retention | Đã đặt thời hạn phù hợp use case và event time |
| Schema contract | Measurement/table, tag keys, field keys, field types thống nhất |
| Write | Line protocol được tiếp nhận, HTTP code đúng |
| Read | Query theo đúng Flux/InfluxQL/SQL trả lại point |
| Auto-created schema | Các keys/cột tạo từ write khớp dự kiến, không có key lạ |
| Isolation | Dữ liệu dev/staging không lẫn production |
| Operational visibility | Theo dõi lỗi ingest, cardinality, cột mới và no-data |
| Alert | Có rule/notification được tạo và test riêng nếu cần |

### 14.2. Bài tập 1 — chọn tài nguyên phải tạo trước

**Câu hỏi:** Trên OSS 2.x, ứng dụng gửi point tới bucket **resource_lab** chưa tồn tại. Có thể chỉ gửi line protocol để InfluxDB tự tạo bucket hay không?

**Đáp án:** **Không.** Quản trị phải tạo bucket trong organization, chọn retention và cấp quyền; khi bucket tồn tại, measurement/tags/fields có thể hình thành theo lần ghi.

### 14.3. Bài tập 2 — xác định những gì phát sinh trên 3 Core

**Câu hỏi:** Database v3 **resource_lab** đã tồn tại, table **sensor_readings** chưa có. Ghi một point hợp lệ chứa **device=s-17**, **temperature_c=26.4**. Những gì có thể xuất hiện?

**Đáp án:** **Table sensor_readings**, cột time, cột tag **device** và cột field **temperature_c**; không tự sinh database khác, token mới hoặc retention tùy ý.

### 14.4. Bài tập 3 — field mới sau nhiều ngày

**Câu hỏi:** Bảng InfluxDB 3 Core trước đó có **temperature_c**. Hôm nay thêm **battery_pct** vào payload. Query các hàng cũ có thể thấy gì ở battery_pct?

**Đáp án:** **NULL** ở những hàng không có field mới. Việc thêm field không tự backfill một giá trị pin lịch sử không tồn tại.

### 14.5. Bài tập 4 — phân biệt ba phiên bản

**Câu hỏi:** Với OSS 1.x, OSS 2.x và 3 Core, tên đích cần tạo tường minh trước khi viết lần lượt là gì?

**Đáp án:** **Database** (có thể thêm retention policy) ở 1.x; **organization + bucket** ở 2.x; **database** ở 3 Core. Tên measurement/table chỉ xuất hiện từ point là lớp dữ liệu khác.

### 14.6. Bài tập 5 — tự tạo measurement sai tên

**Câu hỏi:** Telegraf gửi lần lượt **sensor_readings** và **sensor_readngs**. Vì sao dashboard query đúng tên lại mất một số mẫu?

**Đáp án:** Hai tên khác nhau nên có thể thành hai measurements/tables. Hệ thống tự tạo schema từ payload không biết tên nào là lỗi chính tả; phải kiểm tra hợp đồng schema, sửa nguồn và xử lý dữ liệu ghi sai nếu cần.

### 14.7. Bài tập 6 — tự tạo schema có rủi ro gì?

**Câu hỏi:** Writer dùng tag key theo từng cảm biến như **temperature_s17**, **temperature_s18** thay vì dùng tag **device** và field **temperature_c**. Hệ quả?

**Đáp án:** Tạo nhiều key/columns khó quản trị; trên 3 Core dễ dẫn đến table quá rộng, trên TSM schema khó query và quản lý. Thiết kế đúng dùng tên key cố định, ID là tag value ổn định, nhiệt độ là field số.

### 14.8. Bài tập 7 — lỗi quyền sau khi tạo bucket

**Câu hỏi:** Quản trị đã tạo bucket, Telegraf ghi được điểm, nhưng dashboard query bị **403**. Có phải measurement chưa được tạo?

**Đáp án:** **Chưa có cơ sở kết luận vậy.** Quyền đọc có thể khác quyền ghi. Kiểm tra token/query permissions, bucket và org, rồi thử readback đúng scope. Measurement có thể đã tồn tại khi write thành công.

### 14.9. Bài tập 8 — HTTP 204 không phải một vòng hoàn tất

**Câu hỏi:** API trả **204** sau khi viết point, có cần query không?

**Đáp án:** **Có.** Phải đọc lại đúng measurement/table, tags, field, time và target; 204 chỉ phản ánh write endpoint nhận dữ liệu theo cam kết của API. Các sai lệch timezone, retention, tên field hoặc dataset của dashboard vẫn có thể tồn tại.

## 15. Tổng kết và tài liệu tham khảo

**Nguyên tắc cốt lõi:** Trước khi ghi, người vận hành phải chuẩn bị **không gian dữ liệu và quyền truy cập**. Khi write hợp lệ, InfluxDB có thể **tự hình thành measurement/table, tags, fields và cấu trúc lưu trữ** theo engine. Chính khả năng này khiến việc thiết kế **schema contract**, chuẩn hóa tên và giám sát thay đổi quan trọng hơn, không kém đi.

Tài liệu chính thức nên tra đúng phiên bản khi áp dụng:

1. [InfluxDB OSS 1.x — Manage databases](https://docs.influxdata.com/influxdb/v1/administration/manage-databases/).
2. [InfluxDB OSS 1.x — Manage retention policies](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
3. [InfluxDB OSS 1.x — InfluxDB line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
4. [InfluxDB OSS 2.x — Create bucket](https://docs.influxdata.com/influxdb/v2/organizations/buckets/create-bucket/).
5. [InfluxDB OSS 2.x — Write data via HTTP API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
6. [InfluxDB OSS 2.x — Schema design best practices](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
7. [InfluxDB OSS 2.x — Retention periods](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
8. [InfluxDB 3 Core — Create database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
9. [InfluxDB 3 Core — Write data and auto-created tables](https://docs.influxdata.com/influxdb3/core/write-data/).
10. [InfluxDB 3 Core — Line protocol, schema và giới hạn](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
11. [InfluxDB 3 Core — Schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
12. [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
13. [Telegraf — Configuration options](https://docs.influxdata.com/telegraf/v1/configuration/).

> **Quy tắc vận hành:** Một tài nguyên tự phát sinh do write **không phải một tài nguyên không cần quản trị**. Mọi measurement/table, tag key và field key mới đều cần giải thích được nguồn gốc, chủ sở hữu, kiểu dữ liệu, retention và mục đích truy vấn. Quản lý tài nguyên tường minh và kiểm soát schema-on-write là hai phần không thể tách rời của vận hành InfluxDB.
