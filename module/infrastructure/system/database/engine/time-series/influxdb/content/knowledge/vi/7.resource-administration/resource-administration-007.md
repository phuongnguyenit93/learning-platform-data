# Phân biệt tài nguyên quản trị, dữ liệu người dùng và dữ liệu hệ thống

> **Chương:** Quản trị tài nguyên. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học phân biệt ba loại đối tượng dễ bị đánh đồng trong InfluxDB: **tài nguyên quản trị** (cấu hình và quyền), **dữ liệu người dùng** (các điểm chuỗi thời gian phục vụ ứng dụng) và **dữ liệu hệ thống** (thông tin do InfluxDB tạo để vận hành, giám sát, chẩn đoán). Phạm vi gồm InfluxDB **1.x/InfluxQL**, **OSS 2.x/Flux** và **3 Core/SQL**, cùng ví dụ metrics, cảm biến, sự kiện, Telegraf, retention, cảnh báo và tối ưu.

## 1. Vì sao cần phân biệt?

Hãy tưởng tượng một nhóm vận hành thu nhiệt độ từ cảm biến, dùng Telegraf thu CPU, tạo rule cảnh báo và theo dõi số lần rule chạy. Tất cả đều “có liên quan đến InfluxDB”, nhưng cách lưu, quyền, vòng đời và công cụ kiểm tra rất khác:

- **Bucket/database và token:** định nghĩa nơi lưu, giới hạn lưu giữ và quyền; đây là **tài nguyên quản trị**, không phải những điểm nhiệt độ.
- **Điểm nhiệt độ và CPU được Telegraf ghi:** là **dữ liệu người dùng/ứng dụng** trong nơi lưu nhóm đã chọn, dù CPU mô tả *tình trạng hệ thống*.
- **Kết quả check, lịch sử task, truy vấn và thống kê của InfluxDB:** là **dữ liệu hệ thống hoặc thông tin vận hành** do dịch vụ tạo, có thể nằm trong system bucket, system table hoặc log.

Nhầm lẫn dẫn đến các quyết định sai: xóa system bucket vì nghĩ là bucket thử, dùng quyền admin để đọc metrics, coi task run như task definition, sao lưu chỉ data mà quên metadata cấu hình, hoặc kết luận dữ liệu cảm biến đã mất chỉ vì một màn hình cảnh báo trống.

**Mục tiêu kiểm chứng sau bài:** trước một tên như **_monitoring**, **iot_raw**, **system.queries** hoặc **temperature_c**, người học giải thích được **đó là gì, ai tạo, nằm ở đâu, ai được phép đọc/sửa, xóa khi nào và kiểm tra bằng lệnh nào**.

## 2. Ba lớp đối tượng và ba góc nhìn phân loại

| Lớp | Bản chất | Ví dụ | Hoạt động phổ biến | Rủi ro nếu sửa sai |
| --- | --- | --- | --- | --- |
| **Tài nguyên quản trị** | Đối tượng điều khiển cách dịch vụ hoạt động | Database, retention policy, bucket, organization, user/token, task definition, check, cache, processing trigger | Tạo, liệt kê, cấp quyền, sửa chính sách, xóa | Mất quyền truy cập, dừng ghi, xóa dữ liệu, thay đổi thời gian lưu |
| **Dữ liệu người dùng** | Phép đo/sự kiện do ứng dụng hoặc pipeline chủ động nạp | weather, cpu, http_requests, door_events, bảng tổng hợp 5 phút | Ghi line protocol, SELECT/query, aggregate, downsample, export | Sai báo cáo, mất lịch sử nghiệp vụ, sai alert |
| **Dữ liệu hệ thống** | Số liệu, bản ghi, metadata được engine tạo/phơi bày để tự quan sát | 1.x database _internal; 2.x buckets _monitoring/_tasks; 3 Core system.queries, information_schema | Đọc chẩn đoán, theo dõi lỗi, phân tích tình trạng | Mất dấu vết vận hành, chẩn đoán sai, lộ thông tin quản trị |

**Phân loại phải xét ít nhất ba câu hỏi**, không chỉ nhìn tên:

1. **Đối tượng là cấu hình hay là bản ghi?** Task definition có lịch chạy thuộc tài nguyên quản trị; mỗi lần thực thi có trạng thái và log là dữ liệu hệ thống; kết quả downsample được ghi vào bucket báo cáo có thể là dữ liệu người dùng.
2. **Ai tạo và chịu trách nhiệm?** Telegraf do người dùng cấu hình để ghi CPU vào bucket **ops_metrics**: đây vẫn là dữ liệu người dùng. Một bảng được đặt tên **system_cpu** không tự thành system table.
3. **Nằm trong namespace nào và có chính sách gì?** Ở 3 Core, SQL schema **iox** là các bảng người dùng, **system** là bảng thông tin nội bộ, còn **information_schema** là các view về schema. Trên 1.x và 2.x, cùng ký hiệu tên bắt đầu bằng dấu gạch dưới lại có ngữ nghĩa khác.

Một đối tượng có thể liên quan tới nhiều lớp theo **quá trình tạo ra nó**. Ví dụ hệ cảnh báo 2.x gồm *cấu hình check* (quản trị), *phép đo nhiệt độ được check đọc* (người dùng), *status check ghi vào _monitoring* (hệ thống), *notification gửi ra ngoài* (hành động); đừng gộp tất cả thành “bảng alert”.

### 2.1. Sơ đồ quan hệ

~~~mermaid
flowchart LR
    A["Quản trị: org/database/bucket, token, retention, task/check"] --> B["Điều khiển đường ghi và truy vấn"]
    C["Nguồn: sensor, service, Telegraf"] --> D["Dữ liệu người dùng: weather, cpu, event"]
    B --> D
    D --> E["Query, dashboard, alert"]
    E --> F["Dữ liệu hệ thống: task runs, check statuses, query stats"]
    F --> G["Quan sát và xử lý sự cố"]
    G -. "điều chỉnh cấu hình có kiểm soát" .-> A
~~~

## 3. Bản đồ tài nguyên theo thế hệ InfluxDB

| Câu hỏi | InfluxDB 1.x (OSS) | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Đơn vị tổ chức dữ liệu | **Database** + **retention policy**; measurement ở bên trong | **Organization** + **bucket** (gồm retention); measurement trong bucket | **Database** có retention; **table** tương ứng measurement |
| Quản trị truy cập | User, grants, quyền database; admin user | Users, API tokens và permissions theo organization/resources | Operator/admin token và resource tokens; quyền theo action/resource |
| Cấu hình xử lý | Continuous Query (CQ), subscriptions; có thể tích hợp Kapacitor | Tasks (Flux), Checks, Notification Rules/Endpoints, DBRP mappings | Processing Engine plugins/triggers tùy cấu hình, caches, token/database/table settings |
| Dữ liệu người dùng | Điểm trong measurement, database và retention policy | Điểm trong measurement của bucket; dữ liệu tổng hợp ở bucket khác | Rows/columns trong table của database |
| Dữ liệu hệ thống đặc trưng | Database **_internal** khi self-monitoring được bật; stats/diagnostics | System buckets **_monitoring**, **_tasks** trong mỗi organization | SQL schema **system**, **information_schema** và database nội bộ **_internal** cho một số metadata |
| Query theo ví dụ bài | **InfluxQL** | **Flux**; InfluxQL qua API tương thích nếu có DBRP mapping | **SQL** hoặc **InfluxQL**; **không hỗ trợ Flux** |
| Khả năng nhầm | _internal là một database metrics, nhưng metastore cấu hình không phải measurement của database ấy | _tasks lưu **lịch sử chạy**, không thay task definition | Bảng **system_cpu** ở schema **iox** vẫn là bảng người dùng; system.queries có thể giữ trạng thái tạm thời |

**Phạm vi chính xác:** bảng đối chiếu các sản phẩm tự quản **InfluxDB 1.x OSS**, **InfluxDB OSS 2.x**, **InfluxDB 3 Core**. Enterprise, Cloud và các phiên bản mới có quota, quyền, API, vòng đời và giao diện khác; phải xác minh sản phẩm trước khi làm việc trên production. Cổng thường gặp 1.x/2.x là 8086, 3 Core là 8181, nhưng cổng không chứng minh phiên bản.

## 4. InfluxDB 1.x: metastore, dữ liệu ứng dụng và database _internal

### 4.1. Tài nguyên quản trị trong 1.x

Một deployment 1.x có:

- **Database:** không gian chứa measurements; ví dụ **factory**.
- **Retention policy (RP):** thời hạn giữ và cách tổ chức shard; một database có thể có nhiều RP, một RP mặc định.
- **Users và quyền:** quyết định ai được đọc/ghi hoặc quản trị database.
- **Continuous Queries (CQ)**, subscriptions và cấu hình engine: điều khiển xử lý/điều hành, không phải những điểm đo.

InfluxDB 1.x dùng **metastore** riêng để giữ metadata như users, databases, RPs, shards và CQs. Đây là **tài nguyên quản trị của engine**, không phải dữ liệu chuỗi thời gian có thể sửa tùy ý bằng thao tác ghi line protocol. Đừng tìm một measurement tên **users** rồi nghĩ đó là nguồn sự thật về user grants; cũng không chỉnh trực tiếp file metastore để đổi quyền.

Các lệnh **InfluxQL chỉ đọc** trong CLI 1.x:

~~~sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "factory"
SHOW MEASUREMENTS ON "factory"
SHOW CONTINUOUS QUERIES
~~~

Các lệnh trên không thay đổi dữ liệu. Tùy cấu hình auth, token/user hiện tại có thể không được liệt kê mọi tài nguyên. Trên production, không dùng lệnh **DROP DATABASE**, **DROP RETENTION POLICY** hay **DELETE** khi mục đích chỉ là học phân loại: những lệnh này có thể xóa dữ liệu thật.

### 4.2. Dữ liệu người dùng của 1.x

Một điểm cảm biến có thể được ghi vào database **factory** và RP thích hợp:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2
~~~

Đây là line protocol **không có timestamp**; khi được ghi, server thường gắn thời gian nhận. Với thiết bị thực tế nên dùng **event time** và chỉ định precision chính xác khi ghi. Measurement weather chứa dữ liệu do hệ thống của người dùng tạo, dù bảng này có thể được đọc bởi công cụ cảnh báo do quản trị viên cấu hình.

Query **InfluxQL** trong ngữ cảnh database factory:

~~~sql
SELECT MEAN("temperature_c")
FROM "weather"
WHERE time >= now() - 1h AND "site" = 'hn-01'
GROUP BY time(5m), "sensor"
fill(none)
~~~

Hàm **MEAN** tính trên các phép đo thực đã có trong khoảng query; query không biến một tài nguyên quản trị thành dữ liệu người dùng. Nếu không có điểm, kết quả có thể rỗng; điều đó không tự xác nhận database/table chưa tồn tại.

### 4.3. Dữ liệu hệ thống của 1.x

InfluxDB 1.x OSS có khả năng **tự ghi metrics runtime** vào database **_internal**. Trong cấu hình truyền thống, monitor/store-enabled mặc định bật và retention mặc định của database này là khoảng **7 ngày**, nhưng có thể được thay đổi hoặc tắt; không mặc định chắc chắn tồn tại trên mọi máy chủ. Đọc thử trong CLI 1.x:

~~~sql
SHOW DATABASES
SHOW MEASUREMENTS ON "_internal"
~~~

Các measurement trong _internal có thể mô tả HTTP writes, queries, runtime, shards, compaction, v.v. Tên measurement thực và field keys phụ thuộc subsystem đã chạy và edition. Có thể dùng **SHOW STATS** và **SHOW DIAGNOSTICS** để xem thống kê/chẩn đoán theo khả năng máy chủ và quyền.

**Phân biệt quan trọng:** _internal trong **1.x** là database có các điểm metrics do InfluxDB ghi; **metastore** là nơi giữ định nghĩa cấu hình. Hai thứ không đồng nhất. Tài liệu InfluxData khuyến nghị thận trọng khi bật việc ghi metrics tự giám sát vào chính cluster production do overhead; có thể thu qua endpoint giám sát bằng Telegraf rồi gửi sang hệ giám sát ngoài theo kiến trúc vận hành.

**Ví dụ lỗi thường gặp:** một script thống kê “mọi database cần backup như dữ liệu nghiệp vụ” gặp database _internal. Kỹ sư cần quyết định backup **giá trị metrics hệ thống** có thực sự cần theo thời gian hay không, nhưng vẫn phải bảo vệ **metadata quản trị** bằng quy trình backup/restore của 1.x. Không thể thay backup metastore bằng export SELECT * từ _internal.

## 5. InfluxDB OSS 2.x: organization, buckets, tasks và hai system buckets

### 5.1. Tài nguyên quản trị 2.x

InfluxDB OSS 2.x tổ chức theo **organization**. Trong mỗi organization có nhiều **buckets**, mỗi bucket có retention riêng. Các resources quản trị quan trọng:

| Tài nguyên | Công dụng | Ví dụ |
| --- | --- | --- |
| Organization | Giới hạn quản lý và sở hữu các tài nguyên | training |
| Bucket | Nơi lưu các điểm chuỗi thời gian và retention | iot_raw (7 ngày), iot_5m (90 ngày) |
| API token | Cấp phép các thao tác qua API/CLI | Chỉ có quyền ghi iot_raw |
| Task definition | Lịch và script xử lý dữ liệu | Downsample mỗi 5 phút |
| Check / Notification Rule / Endpoint | Định nghĩa ngưỡng, đánh giá và gửi thông báo | Nhiệt độ cao, sensor không gửi |
| DBRP mapping | Ánh xạ database/retention policy kiểu 1.x tới bucket | Cho client InfluxQL cũ |

Ví dụ CLI **chỉ đọc** khi người học đã cấu hình **INFLUX_HOST**, **INFLUX_ORG**, **INFLUX_TOKEN** phù hợp:

~~~bash
influx org list
influx bucket list --org training
influx task list --org training
~~~

CLI trả tài nguyên người dùng/token được phép thấy. Bucket **iot_raw** là **tài nguyên chứa**; chính các điểm **weather** trong bucket mới là dữ liệu người dùng. **Task definition** là đối tượng quản trị; các lần task chạy không nằm trong cùng loại tài nguyên này.

### 5.2. Dữ liệu người dùng 2.x

Một nguồn Telegraf có thể ghi measurement **cpu** vào bucket **ops_metrics**, đồng thời sensor MQTT ghi **weather** vào **iot_raw**. Cả hai là dữ liệu do người dùng quyết định thu thập. Điểm ví dụ:

~~~text
cpu,host=app-01,cpu=cpu-total usage_idle=94.8
weather,site=hn-01,sensor=th-07 temperature_c=26.7
~~~

Vì CPU đo tài nguyên máy tính, nó thường được gọi là **system metric** về mặt nội dung. Tuy nhiên khi người dùng cấu hình agent ghi vào bucket **ops_metrics**, nó thuộc **dữ liệu người dùng** về mặt sở hữu và retention. Không suy lớp dữ liệu chỉ từ measurement tên cpu hoặc tiền tố system_.

Flux trên **InfluxDB OSS 2.x**, giả định buckets đã có:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "weather" and r._field == "temperature_c"
  )
  |> limit(n: 10)
~~~

Nếu bucket chưa có điểm weather trong 30 phút, query rỗng vẫn có thể là bình thường. **Bucket tồn tại** và **điểm người dùng có trong time range** là hai phép kiểm khác nhau.

### 5.3. Dữ liệu hệ thống 2.x: _monitoring

Trong mỗi organization của OSS 2.x, **_monitoring** là system bucket phục vụ monitoring/alerting, có retention theo tài liệu mặc định **7 ngày**. Hai measurements quan trọng:

- **statuses:** trạng thái check đã đánh giá, các tags như _check_id, _check_name, _level và trường thông điệp.
- **notifications:** thông tin notification rules/endpoints và trạng thái gửi; có thể chứa _sent, nguồn, thời gian đánh giá, thông điệp.

Query **Flux 2.x chỉ đọc**:

~~~flux
from(bucket: "_monitoring")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "statuses")
  |> limit(n: 20)
~~~

Khi một check mới tạo nhưng chưa chạy, hoặc token không có quyền đọc system bucket, query có thể rỗng hoặc bị từ chối. **Không gộp kết quả query rỗng thành “alert luôn khỏe”**: cần kiểm tra check definition, lịch chạy, task engine, quyền và nguồn đo gốc.

### 5.4. Dữ liệu hệ thống 2.x: _tasks

**_tasks** là system bucket ghi dữ liệu **về các lần thực thi task**, retention theo tài liệu mặc định **3 ngày**. Measurement **runs** có thể gồm tags **status**, **taskID**, các fields như thời điểm bắt đầu/kết thúc và log của lần chạy.

~~~flux
from(bucket: "_tasks")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "runs")
  |> limit(n: 20)
~~~

**Quan hệ cần phân biệt:**

1. **Task** với script Flux và lịch 5 phút là **tài nguyên quản trị**.
2. **Một task run** (success/failed, logs, startedAt/finishedAt) là **dữ liệu hệ thống**.
3. **Các điểm tổng hợp** mà task ghi vào bucket **iot_5m** là **dữ liệu người dùng**, dù được hệ task tự động tạo.

Vì vậy, một cảnh báo “task downsample thất bại” cần đối chiếu **task definition → task run → dữ liệu đích**, thay vì chỉ nhìn một measurement.

**Không thay đổi hoặc xóa system buckets để dọn dung lượng khi chưa có quy trình và hiểu biết sản phẩm.** Retention và lifecycle riêng của chúng không giống retention của bucket iot_raw. Các system buckets có thể chứa thông tin nhạy cảm như nội dung notification/log; cấp quyền đọc theo nhu cầu.

## 6. InfluxDB 3 Core: database/table, system schema và information_schema

### 6.1. Tài nguyên quản trị trong 3 Core

InfluxDB 3 Core có tài nguyên được quản lý qua **influxdb3 CLI**, HTTP API hoặc giao diện phù hợp:

| Tài nguyên | Vai trò | Lưu ý vận hành |
| --- | --- | --- |
| **Database** | Không gian dữ liệu có retention; chứa nhiều tables | Retention của database khác retention policy tách rời trong 1.x; bản Core có giới hạn số database/table/cột. |
| **Table** | Tương đương measurement; có columns time, tags và fields | Schema được hình thành khi ghi; các tags/fields có kiểu và tên cần nhất quán. |
| **Operator/admin token** | Quyền quản trị instance hoặc thao tác quản trị | Bảo vệ như bí mật; không dùng token admin trong agent thu thập thông thường. |
| **Resource token** | Quyền giới hạn theo loại hành động/tài nguyên | Cấp quyền tối thiểu để write/query đúng database khi phù hợp. |
| **Last Value Cache / Distinct Value Cache** | Tối ưu truy vấn giá trị mới nhất hoặc distinct values | Là cấu hình/cấu trúc hỗ trợ truy vấn, không thay bảng lịch sử. |
| **Processing Engine plugin/trigger** | Cấu hình xử lý tự động theo khả năng phiên bản | Definition/trigger là tài nguyên vận hành; log thực thi là dữ liệu chẩn đoán. |

**Danh sách tài nguyên đọc bằng CLI 3 Core** (máy chủ và biến **INFLUXDB3_AUTH_TOKEN** đã được cấu hình; quyền phải đủ):

~~~bash
influxdb3 show databases
influxdb3 query --database iot_raw "SHOW TABLES"
~~~

Lệnh **SHOW TABLES** thuộc **SQL** khi chạy mặc định với influxdb3 query; **không phải** lệnh CLI giống 2.x có tên influx bucket list. Nếu dùng InfluxQL trên 3 Core, có thể chọn **--language influxql**, nhưng **Flux không được hỗ trợ**. Database **iot_raw** chỉ là tên ví dụ, cần thay bằng database tồn tại thật.

### 6.2. Dữ liệu người dùng trong schema iox

Trong SQL InfluxDB 3 Core, bảng người dùng/measurements ở schema **iox**. Ví dụ bảng **weather** của database iot_raw chứa columns **time**, **site**, **sensor**, **temperature_c**. Đọc thử:

~~~sql
SELECT time, site, sensor, temperature_c
FROM weather
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
~~~

Thông tin hệ thống đưa ra **table_schema = 'iox'** chính là một cách phân biệt bảng do người dùng tạo. Dữ liệu trong bảng weather vẫn là dữ liệu người dùng kể cả khi engine tự quản lưu trữ ở Parquet hoặc tự compact.

**Một trường hợp dễ sai:** bảng có tên **system_cpu** vì Telegraf/Processing Engine thu CPU của host vào database **ops_metrics**. Nếu thông tin catalog trả **table_schema = 'iox'**, system_cpu là **bảng người dùng chứa system metrics**. Không đánh đồng **tiền tố tên bảng** với **SQL schema system**.

### 6.3. Các system tables và information_schema trong 3 Core

Trong database được truy vấn, InfluxDB 3 Core phân biệt:

| SQL table_schema | Ví dụ | Nguồn gốc | Mục đích |
| --- | --- | --- | --- |
| **iox** | weather, system_cpu | Dữ liệu được người dùng/agent ghi | Truy vấn nghiệp vụ, dashboard và metrics đã thu thập |
| **system** | system.queries, system.parquet_files, system.last_caches, system.processing_engine_triggers | Engine phơi bày trạng thái và metadata nội bộ | Kiểm tra query, file, cấu hình cache/trigger |
| **information_schema** | information_schema.tables, information_schema.columns | Views về catalog/schema theo SQL | Khám phá table và columns, data types |

**Quan trọng:** system.queries có thể là trạng thái tạm thời trong bộ nhớ, không phải một chuỗi log vĩnh viễn mà retention dữ liệu người dùng chi phối. Một số system tables khác cung cấp metadata lưu trữ hoặc cấu hình. Tên/khả dụng của các bảng phụ thuộc phiên bản và quyền hiện tại.

SQL **chỉ đọc** để phân loại tại database iot_raw:

~~~sql
SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema IN ('iox', 'system', 'information_schema')
ORDER BY table_schema, table_name;
~~~

Kiểm tra schema của bảng người dùng:

~~~sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox' AND table_name = 'weather'
ORDER BY ordinal_position;
~~~

Kiểm tra một số query vừa thực hiện:

~~~sql
SELECT *
FROM system.queries
LIMIT 5;
~~~

Chạy các truy vấn này bằng **influxdb3 query --database iot_raw** hoặc API **/api/v3/query_sql** có tham số **db=iot_raw**, token có quyền phù hợp. SQL schema system và information_schema ở đây được **đọc qua query engine**; không được tạo một measurement mới có tên **system.queries** bằng line protocol để “bổ sung log”.

### 6.4. Database nội bộ _internal trong 3 Core

Tài liệu hiện hành của 3 Core cũng dùng database **_internal** cho **một số dữ liệu quản trị nội bộ**, ví dụ metadata về tokens trong **system.tokens**. Đây **không phải** một “bucket _internal của InfluxDB 2.x” và cũng **không đồng nghĩa** database metrics tự giám sát **_internal** của InfluxDB 1.x.

Ví dụ truy vấn quản trị **có điều kiện**, chỉ dành cho người được cấp token quản trị:

~~~bash
influxdb3 query --database _internal \
  "SELECT name, permissions FROM system.tokens LIMIT 5"
~~~

Mục đích là minh họa **catalog metadata có quyền hạn đặc biệt**; không dùng câu lệnh này trong tài khoản đọc metrics thông thường, không chép kết quả quyền/token metadata vào log công khai, và không nhầm với dữ liệu measurement do người dùng ghi. InfluxDB 3 Core không lưu raw plaintext của những token đã tạo để người dùng đọc lại.

### 6.5. Retention và system state trong 3 Core

Trên 3 Core, **retention của database** quyết định tuổi dữ liệu người dùng có thể truy vấn; hết thời hạn có thể không truy vấn được trước khi xóa vật lý hoàn tất. System metadata/caches/processing logs có vòng đời theo engine và cấu hình, **không nên mặc định có retention 7 ngày như 1.x hoặc _monitoring của 2.x**. Ngược lại, việc tăng retention iot_raw không phải một cách lưu vô hạn **system.queries**.

Ngoài retention, bản **3 Core** có giới hạn truy vấn lịch sử riêng theo cấu hình/edition; khả năng giữ dữ liệu 30 ngày **không bảo đảm** một truy vấn Core có thể quét trực tiếp cả 30 ngày một cách tùy ý. Khi cần lịch sử vận hành dài hoặc phân tích chuyên sâu, đánh giá edition, xuất logs/metrics ra hệ quan sát riêng và kiểm chứng từ tài liệu đúng phiên bản.

## 7. Một luồng vận hành thực tế: dữ liệu đi từ đâu đến đâu?

Giả sử nhà máy có 100 cảm biến, một dịch vụ API và agent Telegraf trên node InfluxDB. Nhóm đã tạo các tài nguyên:

- Bucket/database **iot_raw** giữ raw 7 ngày.
- Bucket/database **iot_5m** chứa thống kê 5 phút giữ 90 ngày.
- Token ghi từ sensor và token cho agent có quyền giới hạn.
- Một job/task/trigger tổng hợp và một check/cảnh báo mất tín hiệu.

Ta theo dõi từ **quyền và cấu hình** tới **dữ liệu gốc**, rồi tới **chẩn đoán**:

| Hiện tượng | Lớp nào là nguồn sự thật? | Dữ liệu phải tìm ở đâu? |
| --- | --- | --- |
| “Ai được phép ghi nhiệt độ?” | Quản trị | User grants/tokens, quyền bucket/database |
| “Nhiệt độ th-07 là bao nhiêu?” | Người dùng | Measurement/table weather, tag sensor=th-07 |
| “Tại sao dữ liệu ngày hôm qua biến mất?” | Cả quản trị và người dùng | Retention policy/bucket/database, dữ liệu raw và giờ event |
| “Ai thiết lập downsample mỗi 5 phút?” | Quản trị | CQ/task definition/processing trigger đúng phiên bản |
| “Task có thực sự chạy?” | Hệ thống | Lịch sử task run, processing logs hoặc hệ scheduler ngoài |
| “Giá trị thống kê 5 phút ở đâu?” | Người dùng | Measurement/table summary trong nơi lưu iot_5m |
| “Alert đã ở trạng thái crit chưa?” | Hệ thống + quản trị | Check status và check definition; 2.x có thể đọc _monitoring/statuses |
| “Tại sao SQL chậm?” | Hệ thống | Query logs/metrics, 3 Core system.queries hoặc telemetry được thu ngoài |
| “Máy chủ dùng bao nhiêu CPU?” | Phụ thuộc cách thu | Nếu Telegraf ghi cpu vào ops_metrics thì đây là dữ liệu người dùng; engine tự phát ra thống kê là system telemetry |

Điều này cho thấy **địa chỉ lưu trữ** và **vai trò nghiệp vụ** đều quan trọng. Một điểm do task tạo có thể nằm trong bucket của người dùng, trong khi log của task lại nằm ở system bucket.

## 8. Telegraf thu metrics hệ thống nhưng ghi dữ liệu người dùng

Một cấu hình Telegraf mẫu cho **InfluxDB OSS 2.x** (host http://localhost:8086, organization training, bucket ops_metrics đã tạo, biến môi trường **INFLUX_TOKEN** có quyền ghi):

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "training"
  bucket = "ops_metrics"
~~~

Kiểm tra:

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

**--test** thu thập/in metric để kiểm tra input, không gửi tới output; **--once** chạy một chu kỳ có ghi output. Với agent đang chạy liên tục, xem log nếu metric không xuất hiện. Flux đọc từ **bucket do người dùng quản lý**, dù measurement tên cpu:

~~~flux
from(bucket: "ops_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and r._field == "usage_idle"
  )
  |> limit(n: 10)
~~~

**Telegraf không tự biến bucket ops_metrics thành system bucket.** Khi chọn retention hay backup, đây là dữ liệu vận hành do người dùng sở hữu. Ngược lại, trong OSS 2.x, check status ở _monitoring được engine tạo theo quy trình monitoring.

Với **InfluxDB 3 Core**, nếu Telegraf có plugin **influxdb_v3** tương thích, thay output v2 bằng output native:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUXDB3_AUTH_TOKEN"
  database = "ops_metrics"
~~~

Đây là ví dụ **output thay thế**, không phải cấu hình chạy đồng thời hai outputs. Nếu output native chưa có ở phiên bản agent, xem hướng dẫn API tương thích và quyền. Trên InfluxDB 3 Core, kết quả có thể là một **table cpu trong schema iox**, không phải table system.cpu. Với InfluxDB 1.x, plugin output **influxdb** và database tương ứng sẽ có cú pháp cấu hình khác.

### 8.1. Lưu ý về nguồn system metrics

Trong ngôn ngữ SRE, “system metrics” còn có nghĩa CPU/RAM/disk của máy chủ, bất kể ai ghi. Trong cấu trúc InfluxDB cần tách **nguồn dữ liệu** khỏi **quyền sở hữu dữ liệu**:

- **Nguồn:** hệ điều hành, process, agent hoặc chính database server.
- **Đích:** user bucket/database hay system bucket/system table được engine quản lý.
- **Quyền:** ai được ghi/đọc/đổi retention.
- **Mục tiêu:** dashboard vận hành người dùng hay chẩn đoán nội bộ engine.

Nếu không làm rõ bốn câu này, người học rất dễ gán sai nhãn “system” cho mọi measurement tên cpu.

## 9. Quyền truy cập và trách nhiệm quản trị

Quy tắc chung là **tách read, write và admin**, cấp quyền theo tài nguyên:

| Vai trò | Quyền thường cần | Quyền cần hạn chế |
| --- | --- | --- |
| Sensor/Telegraf | Ghi vào đúng bucket/database ứng dụng | Quản trị users/tokens, sửa retention, đọc system metadata |
| Dashboard | Đọc dữ liệu người dùng và khoảng thời gian cần thiết | Write, xóa dữ liệu, admin token |
| Processing job | Đọc raw và ghi summary đúng nơi | Quyền trên các database/bucket không liên quan |
| Alerting engine | Đọc dữ liệu nguồn, ghi status/notification qua cơ chế sản phẩm | Quyền quản trị tràn lan của người dùng đầu cuối |
| Operator | Xem cấu hình/quyền, chẩn đoán hệ thống, backup/restore | Hạn chế sử dụng token toàn quyền trong notebook/ứng dụng |

**1.x:** có user/admin và grants theo database. **2.x:** API tokens và permissions theo org/bucket/resources. **3 Core:** admin/operator tokens và resource tokens; lệnh đọc metadata nhạy cảm như danh sách tokens có thể yêu cầu admin. Không xuất raw token vào ví dụ code, lỗi HTTP, dashboard hoặc tài liệu chia sẻ.

Nếu lệnh đọc **_monitoring**, **_tasks** hoặc **system.tokens** báo thiếu quyền, đó không phải bằng chứng hệ thống không có dữ liệu. Giải thích nguyên nhân quyền bằng thông báo lỗi và vai trò hiện tại; không tự nâng đặc quyền hoặc dùng token quản trị dùng chung chỉ để tiện kiểm tra.

## 10. Retention, backup và vòng đời của từng lớp

Quản trị tài nguyên và dữ liệu là hai tầng cần sao lưu, kiểm soát và khôi phục khác nhau. Bảng sau dùng các ví dụ đã xác định phiên bản:

| Đối tượng | Ai quyết định vòng đời? | Có thể có retention kiểu chuỗi thời gian? | Cần khôi phục gì? |
| --- | --- | --- | --- |
| **1.x database factory/RP raw_7d** | Operator đặt RP, dữ liệu do producer ghi | Có, RP xác định thời hạn | Điểm người dùng, schema, database/RP và quyền cần thiết |
| **1.x metastore** | Dịch vụ và operator | Không phải measurement chịu RP như dữ liệu thời gian | Metadata về users, databases, RP, shards, CQ theo hướng dẫn backup 1.x |
| **1.x _internal** | Monitor subsystem/config | Có, retention metrics nội bộ thường ngắn; phụ thuộc cấu hình | Dữ liệu chẩn đoán nếu tổ chức cần; không thay thế metastore |
| **2.x bucket iot_raw** | Operator đặt bucket retention | Có | Điểm gốc và resource definition |
| **2.x task definition** | Operator/automation owner | Không phải row dữ liệu time series | Script, lịch, quyền và cấu hình task |
| **2.x _tasks/_monitoring** | Hệ task và alert | Có system retention riêng (mặc định tài liệu: 3 ngày và 7 ngày) | Run history/check statuses nếu cần theo dõi/audit; có thể xuất lưu dài hạn theo chính sách |
| **3 Core database iot_raw** | Operator đặt database retention | Có, theo database | Dữ liệu, catalog và quyền tương thích backup của 3 Core |
| **3 Core system.queries** | Query engine | Có thể chỉ giữ thông tin tạm thời trong memory, không theo retention raw | Thiết kế giám sát ngoài nếu cần lịch sử truy vấn dài |
| **3 Core token/trigger/cache metadata** | Operator/engine | Có cơ chế riêng cho metadata/configuration | Metadata và khả năng khởi động/khôi phục đúng phiên bản |

Một ví dụ: nếu **iot_raw giữ 7 ngày** và **iot_5m giữ 90 ngày**, việc xóa raw theo retention **không xóa định nghĩa task** downsample; task vẫn có thể chạy và ghi summary mới. Ngược lại, nếu task bị vô hiệu hóa, dữ liệu summary đã ghi có thể còn nhưng **không có điểm mới**. Để phân biệt, kiểm tra resource definition, lịch chạy hệ thống, raw input và summary output.

**Retention không phải backup.** Một số metadata không phải điểm time series nên không thể backup đầy đủ bằng “SELECT * rồi lưu CSV”; raw token khi dùng hệ thống hash thường không thể đọc lại. Quy trình khôi phục phải bảo đảm database/bucket, tokens/permissions, tasks/alerts, data, dữ liệu tổng hợp và thiết lập hệ thống phù hợp edition. Thử RPO (mất dữ liệu chấp nhận) và RTO (thời gian khôi phục) bằng một bản backup thực, không chỉ xác nhận thư mục có file.

### 10.1. Theo dõi chi phí riêng từng lớp

- **Dữ liệu người dùng:** points/s, series hoặc table cardinality, số fields, bytes lưu, retention, p95 query, tỷ lệ missing và backfill.
- **Tài nguyên quản trị:** số buckets/databases, token scopes, task/check definitions, số trigger/cache, tác động khi đổi retention, số resource thừa.
- **Dữ liệu hệ thống:** log/metrics chẩn đoán, trạng thái task/check, tần suất query, tác động của self-monitoring, thời hạn cần giữ để điều tra.

Nếu dashboard hệ thống tăng chi phí do quá nhiều chuỗi debug, không phải mọi trường hợp đều xử lý bằng cách **giảm retention raw nghiệp vụ**. Cần biết lớp gây tải để chọn giải pháp.

## 11. Lab đọc-only: xác định loại tài nguyên mà không ghi dữ liệu

**Điều kiện chung:** người học có quyền đọc phù hợp, biết rõ sản phẩm/phiên bản, chọn instance thử hoặc có quyền kiểm tra an toàn. Tất cả lệnh sau **chỉ đọc**; không chạy trên instance khác phiên bản hoặc tự tạo/xóa bucket. Có thể cần thay tên **factory**, **training**, **iot_raw** bằng tài nguyên hiện có. Khi dữ liệu chưa tồn tại, hãy ghi “không có kết quả” và giải thích, không tự tạo dữ liệu chỉ để làm đầy bảng.

### 11.1. Nhánh A — InfluxDB 1.x/InfluxQL

Mở **influx CLI 1.x**, xác thực bằng tài khoản được cấp. Trước hết kiểm tra danh sách database:

~~~sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "factory"
SHOW MEASUREMENTS ON "factory"
SHOW MEASUREMENTS ON "_internal"
~~~

Ghi kết quả theo nhóm:

| Bằng chứng | Loại đối tượng | Cách kiểm tra tiếp |
| --- | --- | --- |
| factory xuất hiện trong SHOW DATABASES | Database — tài nguyên quản trị/nơi lưu | Xem retention policy và quyền |
| RP có duration 7d | Chính sách quản trị dữ liệu | Xác nhận dữ liệu của đúng RP có còn sau 7 ngày không |
| weather xuất hiện trong SHOW MEASUREMENTS ON factory | Measurement chứa dữ liệu người dùng | Dùng SELECT raw trong context database factory |
| _internal xuất hiện trong SHOW DATABASES | Database phục vụ metrics hệ thống 1.x | Xem có measurements nội bộ hay monitor đã tắt |

Nếu _internal không xuất hiện, kiểm tra cấu hình monitoring và quyền hiện tại; không mặc định hệ thống bị hỏng. Nếu factory không có trong instance, thay bằng database lab được cấp; **không tạo database mới trên production chỉ để chạy câu hỏi bài học**.

### 11.2. Nhánh B — InfluxDB OSS 2.x/Flux

CLI 2.x với biến môi trường INFLUX_HOST/INFLUX_ORG/INFLUX_TOKEN đã cấu hình:

~~~bash
influx bucket list --org training
influx task list --org training
~~~

Xác nhận buckets **iot_raw**, **_monitoring**, **_tasks** nếu có quyền. Sau đó truy vấn **tách biệt**, không kết hợp data application với data system:

~~~flux
// Dữ liệu ứng dụng
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "weather")
  |> limit(n: 5)
~~~

~~~flux
// Dữ liệu hệ thống về check evaluations
from(bucket: "_monitoring")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "statuses")
  |> limit(n: 5)
~~~

~~~flux
// Dữ liệu hệ thống về task runs
from(bucket: "_tasks")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "runs")
  |> limit(n: 5)
~~~

**Kết quả mong đợi về bản chất, không phải hàng cụ thể:** influx task list trả **definitions** (quản trị); bucket _tasks trả **runs** (hệ thống); iot_raw trả **weather samples** (người dùng). Không có task run trong giờ qua có thể do chưa có task, task không chạy hoặc không được phép đọc; cần đối chiếu lịch và lỗi.

### 11.3. Nhánh C — InfluxDB 3 Core/SQL

CLI 3 Core với biến **INFLUXDB3_AUTH_TOKEN** được thiết lập đúng:

~~~bash
influxdb3 show databases
influxdb3 query --database iot_raw "SHOW TABLES"
influxdb3 query --database iot_raw \
  "SELECT table_schema, table_name FROM information_schema.tables
   ORDER BY table_schema, table_name"
influxdb3 query --database iot_raw "SELECT * FROM system.queries LIMIT 5"
~~~

**Cách đọc kết quả:** hàng table_schema **iox** là user tables; **system** là internal system tables; **information_schema** là views về catalog. Query system.queries có thể thay đổi theo lúc chạy và không phải báo cáo đầy đủ mọi truy vấn lịch sử. CLI **show databases** liệt kê tài nguyên/database; nó **không chứng minh database ấy đã có phép đo**.

**Thử thách:** nếu xuất hiện **iox.system_cpu** và **system.queries**, giải thích tại sao cả hai có chữ system nhưng một là dữ liệu được thu thập còn một là bảng do engine cung cấp.

### 11.4. Bảng ghi nhận kết quả thực hành

Điền sau khi chạy trên **một** phiên bản đã chọn:

| Trường cần ghi | Ví dụ minh họa | Bằng chứng từ kết quả |
| --- | --- | --- |
| Product/version | InfluxDB OSS 2.x | Thông tin phiên bản thực, không suy từ port |
| Resource quản trị | training / iot_raw / task downsample | CLI list hoặc phần quản trị |
| Dữ liệu người dùng | iot_raw.weather | Query raw theo một khoảng giờ |
| Dữ liệu hệ thống | _tasks.runs | Query system bucket hoặc system table |
| Token role | read-only cho lab | Quyền hiện tại, không ghi raw token |
| Retention | iot_raw 7d; _tasks mặc định 3d | Bucket metadata/tài liệu/cấu hình thực |
| Kết quả còn thiếu | Không có runs trong 1h | Có điều tra lịch task, nguồn, quyền và time range |

**Bài lab đạt** khi mỗi dòng được giải thích bằng **nguồn tạo**, **địa chỉ lưu**, **quyền**, **vòng đời** và **lệnh đọc**. Không bắt buộc tất cả instance phải có cùng dữ liệu demo.

## 12. Các lỗi phân loại thường gặp và cách khắc phục

| Lỗi | Vì sao sai | Cách xử lý đúng |
| --- | --- | --- |
| “Bảng có tên cpu/system_cpu là dữ liệu hệ thống nội bộ InfluxDB” | Tên measurement/table do người ghi chọn | Kiểm tra destination bucket/database và schema iox/system ở 3 Core |
| “Database _internal trong mọi bản giống nhau” | 1.x dùng cho self-monitor metrics; 3 Core dùng cho một số metadata nội bộ; 2.x có system buckets riêng | Xác định version trước khi tra/tự động hóa |
| “Task là một measurement” | Definition là resource, run là dữ liệu vận hành | Đọc task list rồi đọc _tasks runs |
| “Có bucket là có số liệu trong giờ qua” | Tài nguyên tồn tại không đồng nghĩa có point mới | Kiểm tra time range, field, tag, retention và ingest |
| “Không có dòng _monitoring nên check OK” | Có thể check chưa chạy, token thiếu quyền hoặc system bucket chưa có status | Kiểm tra check definition, schedule, run status và dữ liệu nguồn |
| “Có _tasks run success là summary chính xác” | Success chỉ phản ánh thực thi, không bảo đảm công thức, schema hoặc dữ liệu đầu vào | Query summary và so với raw/expected |
| “Retention của system dữ liệu bằng retention ứng dụng” | Mỗi loại có vòng đời riêng; 3 system.queries còn có dữ liệu tạm thời | Ghi rõ retention/TTL/scope theo loại và phiên bản |
| “Backup mọi measurement là đủ khôi phục” | Quyền, RP, tasks, triggers, config không nhất thiết là measurement | Dùng backup/restore sản phẩm và thử phục hồi |
| “Chạy SELECT là luôn an toàn với quyền thông thường” | Metadata có thể chứa query text, lỗi, tên tài nguyên nhạy cảm | Cấp read system dữ liệu đúng mức; không xuất logs/token metadata công khai |
| “Xóa system bucket vì không do ứng dụng dùng” | Xóa dấu vết checks/notifications/tasks, ảnh hưởng vận hành | Quản trị lifecycle bằng cơ chế sản phẩm, xem nhu cầu điều tra trước |

### 12.1. Runbook: dữ liệu dashboard trống nhưng service đang chạy

1. **Kiểm tra lớp tài nguyên:** đúng org/bucket/database, token có quyền, retention còn dữ liệu cần đọc?
2. **Kiểm tra lớp người dùng:** có điểm đúng measurement/table, field, tags và UTC/time precision trong thời gian query?
3. **Kiểm tra pipeline:** Telegraf input có sinh metric, output có write success; có queue/retry hoặc dữ liệu đến muộn?
4. **Kiểm tra lớp hệ thống:** 2.x xem _tasks và _monitoring để tìm lỗi task/check; 3 Core xem system.queries/processing logs nếu dùng; 1.x xem thống kê vận hành/monitor phù hợp.
5. **Đối chiếu thông tin:** database đã tồn tại nhưng không có row không chứng minh hỏng server; system log không có entry không chứng minh pipeline hoạt động.
6. **Khắc phục tại tầng gây lỗi**, rồi kiểm tra lại bằng raw query, aggregate, trạng thái alert và dữ liệu mới nhận.

### 12.2. Runbook: downsampling ngừng cập nhật

Đầu tiên kiểm tra **raw iot_raw** có mẫu mới không. Nếu có, xem **task definition / CQ / processing trigger** và lịch chạy. Nếu task báo **success** nhưng summary sai, kiểm tra query/filter, cửa sổ, giá trị NULL, đầu ra và timezone. Nếu task báo **failed**, xem log, token và nơi ghi. Nếu không có log, kiểm tra engine có thực sự chạy hoặc log hết retention. Không đổi retention của iot_raw hoặc xóa system logs trước khi tìm nguyên nhân.

## 13. Bài tập tổng hợp: phân loại và giải thích 12 trường hợp

Một đơn vị vận hành có ba hệ độc lập: InfluxDB 1.x cho nhà máy cũ, OSS 2.x cho metrics ứng dụng, InfluxDB 3 Core thử nghiệm. Hãy điền lớp và lý do cho từng đối tượng:

| STT | Đối tượng trong ngữ cảnh đã cho | Phân loại chủ đạo | Giải thích |
| --- | --- | --- | --- |
| 1 | 1.x database factory | **Quản trị** | Namespace chứa measurements |
| 2 | 1.x retention policy raw_7d | **Quản trị** | Chính sách vòng đời |
| 3 | 1.x measurement factory.weather có temperature_c | **Người dùng** | Các phép đo cảm biến |
| 4 | 1.x database _internal với thống kê httpd | **Hệ thống** | Engine tự ghi metrics phục vụ giám sát |
| 5 | 2.x organization training | **Quản trị** | Ranh giới sở hữu/permissions |
| 6 | 2.x bucket iot_raw (container resource) | **Quản trị** | Định nghĩa nơi chứa và retention |
| 7 | 2.x iot_raw.cpu do Telegraf inputs.cpu ghi | **Người dùng** | OS metric được user pipeline nạp |
| 8 | 2.x task downsample với lịch 5 phút | **Quản trị** | Định nghĩa cách xử lý |
| 9 | 2.x _tasks.runs có status=failed | **Hệ thống** | Bằng chứng task thực thi lỗi |
| 10 | 2.x _monitoring.statuses có _level=crit | **Hệ thống** | Kết quả check đã đánh giá |
| 11 | 3 Core table iox.system_cpu do agent ghi | **Người dùng** | Tên system_cpu không phải SQL schema system |
| 12 | 3 Core system.queries và information_schema.columns | **Hệ thống** | Trạng thái query và schema metadata do engine phơi bày |

**Câu hỏi mở:** 2.x task chạy thành công rồi ghi các điểm aggregate vào iot_5m. Các điểm này thuộc loại nào? **Dữ liệu người dùng.** Định nghĩa task vẫn thuộc tài nguyên quản trị, còn run log thuộc dữ liệu hệ thống. Cùng một luồng có nhiều lớp khác nhau.

### 13.1. Câu hỏi tình huống

1. **Một bảng 3 Core tên system_network ở schema iox có phải system table?** Không. Tên bảng là do producer đặt; schema iox xác định đó là table người dùng.
2. **Đếm 100 điểm từ _monitoring.statuses có chứng minh sensor gửi đủ 100 mẫu?** Không. Đó là kết quả check; muốn biết số điểm sensor cần đọc raw và đối chiếu lịch.
3. **Có thể dùng _tasks.runs để dựng lại script của một task đã xóa?** Không bảo đảm. Runs là lịch sử thực thi, không phải bản sao đầy đủ definition hoặc backup.
4. **Vì sao _internal của 1.x không tương đương _internal của 3 Core?** Mục đích và cơ chế khác; 1.x dùng database tự giám sát metrics, 3 Core có database quản trị nội bộ và system tables.
5. **Vì sao token write-only của sensor không cần xem system.queries?** Vì sensor chỉ gửi telemetry; quyền query logs không thuộc nhiệm vụ và có nguy cơ lộ thông tin.
6. **Nếu table người dùng rỗng, có thể kết luận tài nguyên database không tồn tại?** Không. Phải kiểm tra catalog/list resource và phân biệt read permission, retention, query range.
7. **Tại sao không sao lưu riêng _monitoring rồi nghĩ đã backup cảnh báo 2.x?** Vì rule/check definitions, endpoint và permissions là tài nguyên cấu hình khác với lịch sử status.

## 14. Checklist vận hành theo lớp

- [ ] Biết phiên bản và edition cụ thể; không áp lẫn lệnh 1.x, 2.x và 3 Core.
- [ ] Có danh mục database/bucket, RP/retention, owner, mục tiêu sử dụng và token scope.
- [ ] Tách **định nghĩa** task/check/trigger khỏi **lịch sử thực thi**.
- [ ] Phân loại dữ liệu theo **ai tạo và ở namespace nào**, không suy từ tên measurement.
- [ ] Dùng một token ghi chỉ có quyền cần thiết cho Telegraf và sensor.
- [ ] Phân biệt system bucket _monitoring/_tasks của 2.x với _internal database ở 1.x và 3 Core.
- [ ] Ở 3 Core biết cách đọc **information_schema.tables**, phân biệt **iox / system / information_schema**.
- [ ] Đã đặt retention riêng cho raw, summary và xác định yêu cầu giữ log hệ thống dài hạn.
- [ ] Có cách quan sát query latency, ingestion errors, task run failures và no-data alerts.
- [ ] Có quy trình sao lưu/khôi phục **dữ liệu + tài nguyên quản trị + quyền**, phù hợp phiên bản.
- [ ] Không kết luận “không có dữ liệu” chỉ từ một truy vấn trả rỗng khi chưa kiểm tra token, schema và khoảng thời gian.
- [ ] Không tự sửa file metastore, catalog, Parquet/WAL hoặc xóa system bucket bằng thao tác tùy tiện.

## 15. Tài liệu chính thức để đối chiếu theo phiên bản

Các trang sau làm rõ phạm vi và hành vi của **sản phẩm được nêu**; nên đối chiếu phiên bản thực tế vì tên resources và API có thể thay đổi khi nâng cấp:

- [InfluxDB 1.x — Metastore và cấu hình](https://docs.influxdata.com/influxdb/v1/administration/config/): metadata users/databases/RPs/shards/CQs, cấu hình self-monitor.
- [InfluxDB 1.x — Khám phá schema với InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/): SHOW DATABASES, SHOW RETENTION POLICIES, SHOW MEASUREMENTS.
- [InfluxDB 1.x — Các measurement trong _internal](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/): tự giám sát và các lưu ý production.
- [InfluxDB OSS 2.x — System buckets](https://docs.influxdata.com/influxdb/v2/reference/internals/system-buckets/): _monitoring (statuses/notifications, retention mặc định 7 ngày), _tasks (runs, 3 ngày).
- [InfluxDB OSS 2.x — influx bucket list](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/list/) và [influx task list](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/task/list/): nhận diện bucket và task definitions.
- [InfluxDB 3 Core — Administer resources](https://docs.influxdata.com/influxdb3/core/admin/): databases, tables, tokens, caches, node và bảo mật.
- [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/): system tables, information_schema và queries.
- [InfluxDB 3 Core — Khám phá table/schema với SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/): SHOW TABLES và information_schema.
- [InfluxDB 3 Core — Tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/): quyền admin/resource và token metadata.
- [InfluxDB 3 Core — Database và retention](https://docs.influxdata.com/influxdb3/core/admin/databases/): cấu trúc database/table, retention và quota.

**Kết quả cần nhớ:** tài nguyên quản trị quyết định **ai có quyền làm gì và dữ liệu sống bao lâu**; dữ liệu người dùng là **điểm đo/sự kiện phục vụ mục đích của ứng dụng**; dữ liệu hệ thống cho thấy **bản thân dịch vụ đã làm gì và có gặp lỗi không**. Muốn quản trị InfluxDB an toàn, luôn đối chiếu cả ba lớp thay vì chỉ nhìn một tên bucket, measurement hoặc query.
