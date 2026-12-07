# Phân biệt InfluxDB OSS, Core, Enterprise và các dịch vụ Cloud

> **Chương:** Các thế hệ InfluxDB  
> **Phạm vi:** InfluxDB dùng cho metrics hạ tầng, dữ liệu cảm biến, sự kiện và các ứng dụng chuỗi thời gian.  
> **Mốc đối chiếu:** Tên sản phẩm và khả năng dưới đây được đối chiếu với tài liệu InfluxData tại thời điểm tháng 12/2026; phiên bản, hạn mức, giấy phép và gói Cloud cần kiểm tra lại trước khi triển khai.

## 1. Mục tiêu và nguyên tắc phân loại

Khi nghe “InfluxDB OSS”, “Core”, “Enterprise” hoặc “InfluxDB Cloud”, chưa thể kết luận hệ thống dùng engine nào, có SQL hay không, và có được chạy Flux hay không. Bốn tên gọi này nằm trên **các trục phân loại khác nhau**:

1. **Thế hệ engine:** InfluxDB 1.x và 2.x dùng TSM (*Time-Structured Merge Tree*); InfluxDB 3 dùng engine mới dựa trên Apache Arrow, DataFusion, Parquet và object storage.
2. **Bản phân phối:** mã nguồn mở (OSS/Core) hoặc thương mại (Enterprise/Clustered).
3. **Cách vận hành:** tự quản lý máy chủ/cụm hoặc thuê dịch vụ InfluxData vận hành.
4. **Hợp đồng dịch vụ:** miễn phí, trả theo mức sử dụng, tài nguyên riêng hoặc giấy phép thương mại; điều này không tự xác định ngôn ngữ truy vấn.

Sau bài này, người học có thể:

- Đọc chính xác tên một sản phẩm InfluxDB và xác định đời engine, mô hình lưu trữ, cách triển khai, ngôn ngữ truy vấn phù hợp.
- Phân biệt **InfluxDB OSS v1/v2** với **InfluxDB 3 Core**, và **InfluxDB 1 Enterprise** với **InfluxDB 3 Enterprise**.
- Chọn giữa **InfluxDB 3 Cloud**, **Cloud Serverless**, **Cloud Dedicated**, **Cloud (TSM)** và triển khai tự quản lý.
- Thực hành ghi và truy vấn dữ liệu trên InfluxDB 3 Core, đồng thời biết cách sửa cấu hình Telegraf và kế hoạch migration khi đổi thế hệ.

**Quy tắc nhớ:** Luôn ghi tên đầy đủ kèm thế hệ, chẳng hạn “InfluxDB OSS 2.x”, “InfluxDB 3 Core”, “InfluxDB 3 Enterprise”, “InfluxDB Cloud Serverless (v3)”. Viết mỗi “InfluxDB Cloud” hoặc “Enterprise” trong tài liệu kiến trúc là chưa đủ.

## 2. Bản đồ các thế hệ: v1, v2 và v3

| Khía cạnh | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 |
|---|---|---|---|
| Engine lưu trữ | TSM | TSM | Engine cột, Arrow/DataFusion, Parquet và object storage |
| Đơn vị dữ liệu chính | `database` + `retention policy` + `measurement` | `organization` + `bucket` + `measurement` | `database` + `table` (measurement của line protocol trở thành table) |
| Ngôn ngữ truy vấn chủ đạo | InfluxQL | Flux; InfluxQL qua API tương thích v1 và DBRP mapping | SQL và InfluxQL; **không hỗ trợ Flux chính thức** |
| API/đường dẫn thường gặp | `/write`, `/query` trên cổng mặc định `8086` | `/api/v2/write`, `/api/v2/query` trên cổng mặc định `8086` | Core/Enterprise có API v3 trên cổng mặc định `8181`; còn API ghi tương thích v1/v2 |
| Triển khai tiêu biểu | 1 OSS, 1 Enterprise, 1 Cloud | OSS v2, Cloud (TSM) | 3 Core, 3 Enterprise, 3 Cloud, Cloud Serverless, Cloud Dedicated, Clustered |
| Luồng công cụ | TICK: Telegraf, InfluxDB, Chronograf, Kapacitor | Telegraf, tasks/Flux, checks và notification rules | Telegraf, SQL/InfluxQL, Processing Engine ở các sản phẩm hỗ trợ, ứng dụng/Grafana alerting |

### 2.1. InfluxDB 1: database và retention policy

InfluxDB 1 ra đời với InfluxQL, API v1 và mô hình `database → retention policy → measurement → point`. Bản **InfluxDB 1 OSS** thường là một nút tự quản lý; **InfluxDB 1 Enterprise** là sản phẩm thương mại có clustering, high availability với vai trò data/meta node; **InfluxDB 1 Cloud** là dịch vụ được quản lý dựa trên InfluxDB 1 Enterprise. Dòng v1 vẫn có thể là lựa chọn hợp lệ cho hệ thống hiện hữu dùng InfluxQL/Kapacitor; không có yêu cầu bắt buộc phải nâng cấp chỉ vì InfluxDB 3 đã xuất hiện.

InfluxDB 1.8+ có thể chạy Flux khi được cấu hình kích hoạt; không nên diễn giải điều này thành “mọi phiên bản v1 mặc định dùng Flux”. Ví dụ InfluxQL áp dụng cho v1:

~~~sql
-- Chạy trong InfluxDB 1.x, ở database chứa measurement factory_sensor
SELECT MEAN("temperature") AS "avg_temp"
FROM "factory_sensor"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m), "device"
~~~

Ở v1, retention policy thường được xác định riêng cho database; replication factor là vấn đề của việc lưu nhiều bản sao trong cụm Enterprise, không phải cơ chế thay thế backup.

### 2.2. InfluxDB 2: bucket và Flux

InfluxDB OSS 2.x hợp nhất giao diện quản trị, token, task và cơ chế cảnh báo vào một nền tảng. **Bucket** là nơi chứa dữ liệu có retention; một tổ chức có thể có nhiều bucket. Flux sử dụng pipeline để lọc, nhóm và tổng hợp dữ liệu. Ví dụ Flux **chỉ dành cho v2 hoặc sản phẩm v1 đã bật Flux**, không dùng với InfluxDB 3:

~~~flux
from(bucket: "ops_30d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

InfluxQL vẫn có thể truy vấn bucket v2 **qua endpoint tương thích v1** khi đã cấu hình ánh xạ `database/retention policy → bucket` (DBRP mapping); nó không làm thay đổi việc Flux là ngôn ngữ chính của API truy vấn v2. **InfluxDB Cloud (TSM)** là dịch vụ v2 được quản lý, hiện thuộc dòng legacy và không mở đăng ký mới theo tài liệu InfluxData; khách hàng hiện hữu vẫn cần xem xét quyền truy cập và lộ trình dịch chuyển riêng.

### 2.3. InfluxDB 3: engine mới, SQL và InfluxQL

InfluxDB 3 viết lại phần engine, dùng lưu trữ dạng cột, Parquet và hướng object storage. Việc phân tích tags và fields vẫn bắt đầu từ **line protocol**, nhưng giao diện SQL hiển thị measurement như một **table** có cột `time`, cột tag và cột field. InfluxDB 3 hỗ trợ SQL và InfluxQL; Flux ở trạng thái bảo trì cho các hệ thống cũ và **không là API truy vấn được hỗ trợ chính thức trên InfluxDB 3**.

Ví dụ SQL áp dụng cho InfluxDB 3, với table `factory_sensor`:

~~~sql
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  device,
  AVG(temperature) AS avg_temp
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY 1, device
ORDER BY 1, device;
~~~

**Khác biệt then chốt:** Tương thích `/api/v2/write` giúp client v2 tiếp tục **ghi dữ liệu**, nhưng không có nghĩa là InfluxDB 3 hỗ trợ `/api/v2/query` bằng Flux. Khi chuyển từ v2 lên v3, phải kiểm kê Flux queries, tasks, checks/alerts và viết lại phần tương ứng.

## 3. Ma trận sản phẩm: OSS, Core, Enterprise, Cloud

| Sản phẩm | Engine | Mã nguồn/chi phí triển khai | Mô hình vận hành | Truy vấn chính | Chú ý khi lựa chọn |
|---|---|---|---|---|---|
| **InfluxDB 1 OSS** | v1 TSM | Mã nguồn mở | Tự quản lý, một nút | InfluxQL; Flux nếu v1.8+ được bật | Phù hợp hệ thống v1 hiện hữu, bộ công cụ TICK |
| **InfluxDB 1 Enterprise** | v1 TSM | Thương mại | Tự quản lý cụm | InfluxQL; Flux nếu cấu hình/phiên bản hỗ trợ | Clustering/HA của **dòng v1**, khác 3 Enterprise |
| **InfluxDB 1 Cloud** | v1 TSM | Thương mại | InfluxData quản lý | InfluxQL; Flux theo gói/khả năng | Dịch vụ v1, không đồng nghĩa Cloud Serverless |
| **InfluxDB OSS 2.x** | v2 TSM | Mã nguồn mở | Tự quản lý, một nút | Flux; InfluxQL qua compatibility API | Bucket, token, task, checks/notification rules |
| **InfluxDB Cloud (TSM)** | v2 TSM | Dịch vụ Cloud legacy | InfluxData quản lý | Flux; InfluxQL qua compatibility API | Dịch vụ v2; không mở đăng ký mới theo tài liệu sản phẩm |
| **InfluxDB 3 Core** | v3 | Mã nguồn mở, miễn phí | Tự quản lý, một nút | SQL, InfluxQL | Tối ưu query ngắn; giới hạn Parquet files/query mặc định tương đương khoảng 72 giờ |
| **InfluxDB 3 Enterprise** | v3 | Giấy phép thương mại; có trial/At-Home theo điều kiện | Tự quản lý một nút hoặc cụm | SQL, InfluxQL | Query lịch sử, compaction/index, khả năng mở rộng/HA |
| **InfluxDB Clustered** | v3 | Thương mại | Tự quản lý cụm Kubernetes | SQL, InfluxQL | Sản phẩm v3 cluster tự vận hành, có vòng đời triển khai riêng |
| **InfluxDB 3 Cloud** | v3 | Dịch vụ thương mại | Managed, single-tenant | SQL, InfluxQL | Bản InfluxDB 3 Enterprise do InfluxData vận hành; có native v3 API |
| **InfluxDB Cloud Serverless** | v3 | Gói miễn phí và usage-based, tùy hạn mức | Managed, multi-tenant | SQL, InfluxQL | Self-service, chia sẻ hạ tầng; dùng v1/v2-compatible write API, **không có native v3 write API** |
| **InfluxDB Cloud Dedicated** | v3 | Dịch vụ trả phí | Managed, single-tenant | SQL, InfluxQL | Cụm/tài nguyên dành riêng; hành vi API và vận hành khác 3 Cloud |

*Cách đọc bảng:* “v3” chỉ **engine**; không suy luận rằng mọi sản phẩm v3 có cùng API quản trị, Processing Engine, hạn mức hoặc cách cấp token. Dịch vụ Cloud còn chịu điều khoản vùng, plan, quota và tính năng tương ứng tài khoản. Tên InfluxDB 3 Cloud, Cloud Serverless và Cloud Dedicated là **ba lựa chọn riêng**, dù đều dùng engine thế hệ 3.

### 3.1. OSS v1/v2 khác Core ở đâu?

- “OSS” không cho biết là bản 1 hay 2: hai dòng này dùng TSM, nhưng **v1 thiên về InfluxQL/database/retention policy**, còn **v2 thiên về Flux/bucket/token**.
- “Core” trong danh mục hiện nay là **InfluxDB 3 Core**, không phải tên gọi mới của nhị phân InfluxDB OSS v2. Core có SQL, InfluxQL và kiến trúc lưu Parquet.
- **InfluxDB 3 Core** vận hành trên một node, phù hợp edge, phòng lab, hệ thống cần đọc khoảng thời gian ngắn; **InfluxDB 3 Enterprise** có thêm đường xử lý dữ liệu lịch sử và clustering/HA. Không suy ra rằng Core có SLA/HA tương đương Enterprise chỉ vì cùng engine.

### 3.2. Enterprise v1 khác Enterprise v3 ở đâu?

**InfluxDB 1 Enterprise** phát triển từ InfluxDB 1 OSS: dùng TSM, InfluxQL và cụm meta/data node. **InfluxDB 3 Enterprise** phát triển từ InfluxDB 3 Core: dùng Arrow/Parquet, SQL/InfluxQL, hợp nhất lưu trữ object storage với compaction/index phục vụ truy vấn dài và phân tách vai trò node cho công suất ingest/query. Kế hoạch hạ tầng, giấy phép, cách backup/restore, công cụ migration giữa hai dòng **không thể mặc định giống nhau**.

InfluxDB 3 Enterprise có license **Trial (30 ngày)**, **At-Home** cho dùng cá nhân không thương mại với giới hạn cụ thể, và **Commercial**. License At-Home không phải giấy phép miễn phí cho production thương mại; khả năng multi-node còn phụ thuộc loại license.

### 3.3. Cloud Serverless, Dedicated và 3 Cloud

| Câu hỏi | Cloud Serverless | Cloud Dedicated | InfluxDB 3 Cloud |
|---|---|---|---|
| Có tách tenant không? | Multi-tenant | Single-tenant | Single-tenant |
| Ai vận hành phần hạ tầng? | InfluxData | InfluxData | InfluxData |
| Kiểu nhu cầu | Bắt đầu nhanh, tải thay đổi, thanh toán theo sử dụng | Cần tài nguyên/cụm riêng, kiểm soát cô lập và thông lượng | Muốn tính năng InfluxDB 3 Enterprise dạng managed |
| Cách ghi dữ liệu | V1/V2-compatible write; không có native `/api/v3/write_lp` | V1/V2-compatible write, client SDK phù hợp dịch vụ | Native v3 write API và compatibility APIs theo tài liệu |
| SQL/InfluxQL | Có | Có | Có |
| Flux | Không hỗ trợ chính thức | Không hỗ trợ | Không hỗ trợ |
| Processing Engine như 3 Enterprise | Không có | Không nên mặc định có | Có theo khả năng InfluxDB 3 Cloud/plan |

**Lưu ý về lịch sử tên gọi:** “InfluxDB Cloud” trên dashboard hoặc hướng dẫn cũ có thể ám chỉ **Cloud (TSM)/v2**. Hãy kiểm tra tên engine hiển thị trong tổ chức Cloud, host API và tài liệu **đúng sản phẩm**, tránh lấy một lệnh của Cloud Serverless áp dụng trực tiếp vào 3 Enterprise hoặc ngược lại.

## 4. Trường hợp dễ nhầm nhất: “InfluxDB 3 Core chỉ giữ được 72 giờ?”

**Không.** Đây là hai giới hạn khác nhau:

1. **Retention (tuổi thọ dữ liệu):** Core có thể cấu hình retention theo database, ví dụ 30 ngày; nếu không cấu hình, mặc định dữ liệu không tự hết hạn. Khi quá retention, dữ liệu bị loại khỏi truy vấn trước khi quá trình xóa vật lý hoàn tất.
2. **Khoảng thời gian và tài nguyên mỗi truy vấn:** Core mặc định giới hạn **432 Parquet files/query**. Với các đoạn dữ liệu mặc định 10 phút, con số này thường tương đương **xấp xỉ 72 giờ dữ liệu mỗi query**, có thể ít hoặc nhiều tùy số file/phân mảnh. Một truy vấn bao phủ cả tháng có nguy cơ vượt giới hạn; đây không phải quy tắc “chỉ dữ liệu 72 giờ gần nhất còn tồn tại”.

Core có thể **ghi các timestamp cũ** và truy vấn một khoảng ngắn thuộc quá khứ, miễn dữ liệu chưa hết retention và truy vấn không vượt giới hạn tài nguyên. Ví dụ truy vấn 1 giờ của tháng trước có thể phù hợp hơn truy vấn toàn bộ 30 ngày. Tăng `--query-file-limit` có thể làm tăng RAM, tăng độ trễ và rủi ro OOM; không coi đó là cách thay thế thiết kế Enterprise.

**InfluxDB 3 Enterprise** có compaction và indexing để phục vụ truy vấn lịch sử dài hiệu quả hơn. Nếu nghiệp vụ luôn cần báo cáo “365 ngày theo từng thiết bị”, phải thiết kế theo Enterprise/Dedicated/giải pháp truy vấn lịch sử phù hợp, không chọn Core chỉ vì đã đặt retention 365 ngày.

**Khác biệt quản trị retention:** ở **Core**, retention period phải chọn khi tạo database và không thể cập nhật trực tiếp cho database đó; muốn đổi cần tạo database mới và chuyển dữ liệu. **Enterprise** hỗ trợ retention cho database/table và thao tác cập nhật theo khả năng phiên bản. Trên Cloud, chính sách retention và hạn mức phụ thuộc gói dịch vụ.

## 5. Cùng một chuỗi thời gian nhìn thế nào ở các thế hệ?

Giả sử nhà máy ở TP.HCM có cảm biến đo nhiệt độ/độ ẩm và phát sự kiện. Dữ liệu được ghi theo InfluxDB line protocol:

~~~text
factory_sensor,site=hcm,device=s17 temperature=28.6,humidity=62.1,online=true 1735689600000000000
factory_event,site=hcm,device=s17 event_type="overheat",severity=2i 1735689600000000000
~~~

Một dòng có dạng:

~~~text
measurement,tag_key=tag_value field_key=field_value[,field_key=field_value] timestamp
~~~

| Thành phần | Trong ví dụ | Vai trò |
|---|---|---|
| Measurement/table | `factory_sensor` | Tập dữ liệu cùng ý nghĩa, tương ứng table khi truy vấn SQL v3 |
| Tag | `site=hcm`, `device=s17` | Thuộc tính/chiều phân nhóm, lọc; giá trị tag là chuỗi |
| Field | `temperature=28.6`, `online=true`, `severity=2i` | Giá trị đo/sự kiện; `2i` là integer trong line protocol |
| Timestamp | `1735689600000000000` | Unix epoch **nanosecond** trong ví dụ; xác định thời điểm đo |

Nếu **bỏ timestamp** cuối dòng, server gắn thời gian nhận theo độ chính xác phù hợp. Với dữ liệu sản xuất, nên chủ động đồng bộ NTP, biết rõ thiết bị đo tại thời điểm nào và thống nhất đơn vị `s/ms/us/ns` giữa client, API, thư viện.

Tags có ích khi lọc theo `site` và `device`; fields dùng cho đại lượng đo. Trên v1/v2, tag cardinality quá cao (ví dụ tạo tag mới cho từng request ID) thường làm tăng gánh nặng index. Engine v3 cải thiện khả năng xử lý cardinality, nhưng **không loại bỏ** yêu cầu kiểm soát số table, số cột, dung lượng và chi phí đọc/ghi của dịch vụ.

**Điểm nhất quán:** line protocol mang cùng ý tưởng measurement–tags–fields–time qua nhiều thế hệ. **Điểm thay đổi:** nơi chứa và lớp truy vấn:

~~~text
v1: database ─ retention policy ─ measurement ─ points
v2: organization ─ bucket(retention) ─ measurement ─ points
v3: database(retention) ─ table ─ time/tags/fields (cột)
~~~

Không lấy tên `bucket` làm đối số lệnh `influxdb3 create database` chỉ vì v2 gọi như vậy; trong v3 Core/Enterprise, đối tượng quản trị thực sự là **database**. Với endpoint ghi tương thích v2 của v3, tham số `bucket` lại thường ánh xạ thành tên database.

## 6. Thực hành có thể lặp lại: InfluxDB 3 Core

Thí nghiệm này chạy **InfluxDB 3 Core**, dùng CLI `influxdb3` và cổng `8181`. Đây không phải lệnh dành cho OSS 2 hay Cloud Serverless. Ví dụ dùng Bash trên Linux/macOS; PowerShell dùng cách đặt biến môi trường tương ứng.

### Bước 1 — Khởi động server trên máy lab

Sau khi cài InfluxDB 3 Core, mở terminal thứ nhất:

~~~bash
influxdb3 serve \
  --node-id lab01 \
  --object-store file \
  --data-dir ./influxdb3-data \
  --http-bind 127.0.0.1:8181
~~~

`--object-store file` phù hợp thực hành một nút, giữ dữ liệu trên đĩa cục bộ. Trong production cần thiết kế lại durability, backup và khả năng khôi phục; không đồng nhất “có object storage” với “đã có HA”.

### Bước 2 — Tạo và lưu admin token

Ở terminal thứ hai, lần đầu khởi tạo:

~~~bash
influxdb3 create token --admin
~~~

Lệnh hiển thị operator token một lần. Lưu bí mật này vào secret manager hoặc biến môi trường (không commit vào Git, không chèn token thật vào file cấu hình chia sẻ):

~~~bash
export INFLUXDB3_AUTH_TOKEN='DAN_TOKEN_VUA_DUOC_TAO'
~~~

Trong PowerShell, thay dòng `export` bằng:

~~~powershell
$env:INFLUXDB3_AUTH_TOKEN = 'DAN_TOKEN_VUA_DUOC_TAO'
~~~

Ở Core, admin token cấp quyền quản trị rất rộng; không mặc định rằng Core có cùng mô hình quyền database-scoped như Enterprise/Cloud.

### Bước 3 — Tạo database và ghi dữ liệu “hiện tại”

~~~bash
influxdb3 create database --retention-period 30d ops_lab

# Không truyền timestamp: dữ liệu nhận timestamp hiện tại của server.
influxdb3 write --database ops_lab \
  'factory_sensor,site=hcm,device=s17 temperature=28.6,humidity=62.1,online=true'

influxdb3 write --database ops_lab \
  'factory_sensor,site=hcm,device=s18 temperature=30.2,humidity=59.8,online=true'
~~~

Hai bản ghi có chung measurement nên xuất hiện trong table `factory_sensor`. Database có retention 30 ngày nhưng **điều này không nới giới hạn mặc định khoảng dữ liệu mà một truy vấn Core có thể xử lý**.

### Bước 4 — Truy vấn bằng SQL và InfluxQL

~~~bash
# SQL: ngôn ngữ mặc định của CLI InfluxDB 3
influxdb3 query --database ops_lab \
  "SELECT time, site, device, temperature, humidity
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"

# InfluxQL: chọn ngôn ngữ bằng cờ --language
influxdb3 query --database ops_lab --language influxql \
  "SELECT MEAN(temperature) FROM factory_sensor
   WHERE time >= now() - 1h GROUP BY device"
~~~

**Kết quả mong đợi:** SQL trả về hai dòng dữ liệu cảm biến (khi vừa ghi, nếu chưa có ghi thêm); InfluxQL nhóm các giá trị nhiệt độ theo `device`. Nếu không có dòng nào, kiểm tra database, token, mốc thời gian server và khoảng lọc `now() - 1h`.

### Bước 5 — Phân biệt lệnh khi đổi đích

| Đích | Công cụ/đường dẫn đúng hướng | Ví dụ chỗ phải đổi |
|---|---|---|
| InfluxDB 1 OSS/Enterprise | `influx` CLI v1, `/write?db=...`, `/query?db=...` | Database + retention policy, xác thực v1 |
| InfluxDB OSS 2/Cloud (TSM) | `influx` CLI v2, `/api/v2/write?org=...&bucket=...` | Organization, bucket, API token, Flux |
| InfluxDB 3 Core/Enterprise | `influxdb3` CLI, `/api/v3/write_lp`; tương thích v1/v2 để ghi | Database, v3 token, SQL hoặc InfluxQL |
| Cloud Serverless | API ghi v1/v2 tương thích; công cụ client theo tài liệu Cloud Serverless | Org/bucket/host/token của dịch vụ; **không** dùng `/api/v3/write_lp` |
| Cloud Dedicated | API/client tương ứng Cloud Dedicated | Host/credential chuyên biệt, không dùng nhầm host của Serverless |
| InfluxDB 3 Cloud | Native v3 API và công cụ xác thực của dịch vụ | Host Cloud, token phân quyền và CLI `influxdb3` theo tài liệu Cloud |

## 7. Cùng Telegraf, khác output plugin

Telegraf đọc CPU, disk, HTTP, MQTT, Kafka, cảm biến… qua **input plugins** và gửi sang nơi lưu qua **output plugins**. Muốn đổi đời InfluxDB, bước đầu tiên là xác định đúng output plugin và API.

### 7.1. Gửi CPU metrics sang InfluxDB 3 Core hoặc 3 Enterprise

Ví dụ `telegraf.conf` tối giản, yêu cầu **Telegraf 1.38+** cho output `influxdb_v3`:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "THAY_BANG_TOKEN_HOP_LE"
  database = "ops_lab"
~~~

Plugin `outputs.influxdb_v3` ghi qua native `/api/v3/write_lp`. Khi chạy Telegraf và InfluxDB trên các container/máy khác nhau, `127.0.0.1` trỏ về **chính container/máy chạy Telegraf**; phải đổi thành hostname đích phù hợp. Có thể dùng biến môi trường/secret store của Telegraf để không đặt token trực tiếp trong file cấu hình triển khai.

Sau khi có dữ liệu, trên Core chạy:

~~~bash
influxdb3 query --database ops_lab \
  "SELECT time, cpu, usage_idle FROM cpu ORDER BY time DESC LIMIT 5"
~~~

### 7.2. Khi target là OSS 2, Cloud (TSM), hoặc API tương thích v2

Với **InfluxDB OSS 2.x / Cloud (TSM)**:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "V2_API_TOKEN"
  organization = "plant-team"
  bucket = "ops_30d"
~~~

Với **InfluxDB 3 Core/Enterprise qua compatibility v2**, khi chưa dùng Telegraf 1.38+ hoặc cần giữ cấu hình cũ:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "V3_TOKEN"
  organization = ""
  bucket = "ops_lab"
~~~

Trong ví dụ tương thích v2 của **Core/Enterprise**, `bucket` chính là tên **database v3**, và `organization` để chuỗi rỗng theo tài liệu; không áp dụng nguyên xi quy ước này cho mọi Cloud API. Plugin `outputs.influxdb` (không có hậu tố) là output kiểu v1 cho hệ thống tương thích v1; cũng có thể dùng để ghi vào endpoint v1 được hỗ trợ, nhưng phải đối chiếu xác thực và cấu hình của đích.

**Không suy luận bằng tên phiên bản đơn thuần:** nếu mục tiêu là **Cloud Serverless**, dùng tài liệu API ghi của *Cloud Serverless*, không chọn `outputs.influxdb_v3` chỉ vì engine bên dưới thuộc thế hệ 3.

## 8. Retention, query, cảnh báo và vận hành khác nhau thế nào?

| Mối quan tâm | V1 TSM | V2 TSM | V3 Core/Enterprise/Cloud |
|---|---|---|---|
| Retention | Retention policy trong database | Retention gắn với bucket | Retention database; v3 Enterprise có thêm table-level và cập nhật theo khả năng phiên bản |
| Tổng hợp dữ liệu định kỳ | Continuous Queries/Kapacitor tùy thiết kế | Flux tasks | Processing Engine/Python triggers khi sản phẩm hỗ trợ, hoặc job/stream processing bên ngoài |
| Cảnh báo | Kapacitor, công cụ giám sát bên ngoài | Checks + notification rules/endpoints, Grafana | Processing Engine trên Core/Enterprise, Grafana Alerting hoặc dịch vụ giám sát ngoài; không giả định mọi Cloud có Processing Engine |
| Query dài trên dữ liệu cũ | Tùy tài nguyên TSM, thiết kế series/RP | Tùy tài nguyên TSM và Flux plan | Core thiên về query ngắn; Enterprise và managed tiers phù hợp hơn cho lịch sử dài, cần kiểm tra quota |
| Tính sẵn sàng cao | Enterprise cluster | OSS 2 một nút; dịch vụ Cloud do nhà cung cấp vận hành | Core một nút; Enterprise/Clustered/Cloud tùy cấu hình và hợp đồng |

### Những điểm cần đưa vào vận hành thực tế

1. **Sơ đồ dữ liệu:** định nghĩa measurement/table, tag/field, loại dữ liệu và precision timestamp trước khi kết nối thiết bị. Với v3, schema được suy ra khi ghi; ghi nhầm một field với kiểu khác có thể bị từ chối sau đó.
2. **Retention và chi phí:** đặt thời hạn theo nhu cầu điều tra sự cố, dashboard và tuân thủ; tính toán tổng dung lượng, lưu lượng ingest và khả năng backfill. Lưu retention 1 năm không có nghĩa truy vấn toàn bộ 1 năm nhanh.
3. **Đồng bộ thời gian:** đo lúc nào, độ trễ truyền đến DB là bao nhiêu, timezone nào đang dùng? Nên dùng thời gian UTC khi lưu, chuyển timezone ở tầng hiển thị.
4. **Chống mất dữ liệu:** cấu hình Telegraf buffer/retry phù hợp; theo dõi điểm bị drop, lỗi ghi, token hết hạn, tình trạng lưu trữ/backup và thử phục hồi định kỳ.
5. **Bảo mật:** TLS, phân quyền tối thiểu nơi sản phẩm hỗ trợ, xoay vòng token, giới hạn kết nối quản trị và không mở endpoint `8181` của lab công khai.
6. **Hiệu năng truy vấn:** luôn lọc `time` và tag có ý nghĩa, giới hạn số cột/table cần đọc, tránh dashboard quét dữ liệu vô hạn; ở Core, theo dõi file limit và bộ nhớ.
7. **Alerting:** viết rõ ai phát hiện ngưỡng, ai gửi thông báo, chống lặp/cooldown, xử lý cảnh báo khi mất dữ liệu, và lưu lịch sử thông báo. Quy trình cảnh báo của v2 không tự chuyển sang v3.
8. **Hợp đồng Cloud:** đo usage, quotas, retention của plan, giới hạn schema, region, phương án export và phục hồi; **đơn giá/giới hạn có thể thay đổi** nên kiểm tra bảng giá và tài liệu hiện hành.

## 9. Chọn sản phẩm qua tình huống

| Tình huống | Ưu tiên xem xét | Lý do và điều kiện |
|---|---|---|
| Lab IoT hoặc edge gateway, xem dữ liệu vài giờ gần nhất, muốn tự chạy miễn phí | **InfluxDB 3 Core** | Open source, dễ chạy một nút, SQL/InfluxQL; đánh giá giới hạn query files và kế hoạch backup |
| Hệ thống cũ dùng Flux tasks + dashboards v2, đang ổn định | **Giữ OSS 2 hoặc Cloud (TSM) hiện hữu trong ngắn hạn** | Không chuyển v3 chỉ vì tên mới; lên kế hoạch viết lại Flux trước khi migrate |
| Hệ thống v1 dùng InfluxQL/Kapacitor với SLA đã đáp ứng | **Tiếp tục v1 hoặc đánh giá 1 Enterprise** | V1 còn được hỗ trợ; thay engine là một dự án chuyển đổi thực sự |
| Metrics production lớn, phân tích lịch sử 6–12 tháng, đòi hỏi HA và tự kiểm soát hạ tầng | **InfluxDB 3 Enterprise** (hoặc **Clustered** nếu phù hợp mô hình Kubernetes) | Khả năng lịch sử, indexing/compaction, multi-node và giấy phép |
| Nhóm nhỏ cần Cloud nhanh, lưu lượng biến động, chấp nhận multi-tenant | **Cloud Serverless** | Self-service và usage-based; kiểm tra quotas, API v1/v2-compatible và giới hạn của plan |
| Cần DBaaS single-tenant, thông lượng và tài nguyên dành riêng | **Cloud Dedicated** | InfluxData vận hành cụm riêng; đối chiếu yêu cầu API, bảo mật, hợp đồng |
| Muốn trải nghiệm v3 Enterprise qua dịch vụ managed và native v3 API | **InfluxDB 3 Cloud** | Single-tenant, sản phẩm managed tương ứng 3 Enterprise; xác minh khả dụng khu vực và plan |

**Không có quy tắc “v3 luôn tốt hơn v2” cho mọi dự án.** Khả năng truy vấn, Flux code hiện hữu, giới hạn ngân sách, mức chủ động vận hành và phương án migration quyết định lựa chọn. Cần đánh giá workload bằng dữ liệu/traffic thực tế, đặc biệt khi so sánh multi-tenant với single-tenant.

### Sơ đồ quyết định nhanh

~~~mermaid
flowchart TD
    A["Đang chọn nơi lưu metrics / sensor / events"] --> B{"Đã phụ thuộc Flux tasks hoặc InfluxQL v1?"}
    B -->|Có| C["Kiểm kê API, query, alert trước khi chọn hướng migrate"]
    B -->|Không hoặc đã sẵn sàng chuyển| D{"Tự vận hành?"}
    D -->|Có| E{"Cần query lịch sử dài hoặc HA?"}
    E -->|Có| F["InfluxDB 3 Enterprise / Clustered"]
    E -->|Không| G["InfluxDB 3 Core"]
    D -->|Không| H{"Muốn multi-tenant usage-based?"}
    H -->|Có| I["Cloud Serverless"]
    H -->|Không| J["Cloud Dedicated hoặc InfluxDB 3 Cloud"]
~~~

## 10. Checklist khi di chuyển từ v1/v2 sang v3

**Giai đoạn A — Kiểm kê trước khi quyết định**

- Ghi đủ **tên sản phẩm**, phiên bản server/CLI, endpoint, nơi chạy, dữ liệu cần giữ, retention, mức cao nhất của điểm ghi/giây và lượng series.
- Thống kê **InfluxQL/Flux queries**, Flux tasks, checks, notifications, Kapacitor jobs, dashboards, client libraries, Telegraf output plugins và quyền token.
- Lấy mẫu dữ liệu để kiểm tra measurement, tags, fields, timestamp precision, phép ghi đè trùng key/timestamp và kiểu field.

**Giai đoạn B — Thiết kế đích**

- Chọn đích theo độ dài cửa sổ query, lịch sử cần truy xuất, HA/SLA, mô hình Cloud, quota và quyền truy cập.
- Map `database + retention policy` (v1) hoặc `organization + bucket` (v2) sang `database/table` (v3) theo đúng API của **sản phẩm đích**.
- Viết lại Flux sang SQL/InfluxQL. Kiểm tra các hàm Flux đặc thù, join, windowing, gap filling và task scheduling; không coi chuyển đổi cú pháp là tương đương hành vi mặc định.

**Giai đoạn C — Di chuyển có đối soát**

1. Tạo môi trường đích và token theo quyền cần dùng; xác minh kết nối từ agent/app.
2. Thử ghi một measurement nhỏ; kiểm tra field types, timestamps, series và kết quả query.
3. Backfill dữ liệu lịch sử theo lô và precision đúng; tránh nhầm đơn vị gây timestamp rơi vào quá khứ xa hoặc tương lai.
4. Nếu khả thi, chạy dual-write/đối chiếu trong khoảng kiểm chứng: số points, giá trị tổng hợp, độ trễ dashboard, cảnh báo mất dữ liệu.
5. Chuyển client và dashboard theo kế hoạch rollback; sau đó mới ngừng đường ghi cũ và lên lịch hết hạn/thu hồi token.

*Ví dụ đối soát:* cùng khung giờ, cùng bộ `site/device`, so sánh `COUNT`, `MIN`, `MAX`, `AVG` của nhiệt độ, sau đó kiểm tra event trùng/lỡ và điểm có timestamp trễ. Hai query ở hai engine có thể khác cấu trúc kết quả, nên hãy đối chiếu dữ liệu nghiệp vụ thay vì so chuỗi JSON/CSV byte-for-byte.

## 11. Các hiểu nhầm thường gặp và câu hỏi tự kiểm tra

| Nhận định | Kết luận | Giải thích |
|---|---|---|
| “InfluxDB OSS 2 và InfluxDB 3 Core đều open source nên cùng cú pháp” | **Sai** | v2 là TSM/Flux/bucket, v3 Core là Arrow/Parquet/SQL/InfluxQL/database |
| “Đặt retention Core 365 ngày sẽ query một lần toàn bộ 365 ngày” | **Sai** | Retention không thay đổi giới hạn tài nguyên truy vấn mặc định của Core |
| “InfluxDB 3 hỗ trợ ghi qua v2 API nên Flux queries cũ vẫn chạy” | **Sai** | Write API compatibility khác query language support |
| “Cloud Serverless và 3 Cloud có API, tenant model như nhau” | **Sai** | Serverless multi-tenant, viết qua compatibility API; 3 Cloud single-tenant và native v3 API |
| “InfluxDB 1 Enterprise và 3 Enterprise đều là cụm thương mại giống nhau” | **Sai** | Khác engine, topology, cách quản trị và khả năng query |
| “Có thể dùng InfluxQL trên InfluxDB 3” | **Đúng** | SQL và InfluxQL đều được hỗ trợ; kiểm tra tập tính năng InfluxQL của phiên bản đích |

**Bài tập 1.** Một đội đang dùng OSS v2 với 20 Flux tasks và 15 dashboard. Họ muốn chuyển sang Core trong một ngày vì Core miễn phí. Cần làm rõ điều gì?  
**Gợi ý đáp án:** liệt kê Flux và tác vụ cảnh báo cần viết lại, đo độ dài query, kiểm tra giới hạn Core, thử dữ liệu/ứng dụng, có rollback và thời gian migration thực tế. Core không chạy Flux native.

**Bài tập 2.** Một gateway IoT cần xử lý dữ liệu mới nhất trong 30 phút, mất mạng có thể lưu tạm rồi đồng bộ lên trung tâm. Nên thử sản phẩm nào ở gateway?  
**Gợi ý đáp án:** 3 Core cho single-node edge, phối hợp Telegraf buffer/agent và kế hoạch đẩy dữ liệu về hệ thống trung tâm; phải kiểm tra durability và cơ chế đồng bộ thay vì coi Core tự tạo HA.

**Bài tập 3.** Doanh nghiệp muốn Cloud và truy vấn SQL trên dữ liệu một năm, đồng thời cần tài nguyên cách ly. Serverless hay Dedicated/3 Cloud?  
**Gợi ý đáp án:** ưu tiên đánh giá Dedicated hoặc 3 Cloud vì mô hình single-tenant; xác minh độ sâu lịch sử, API cần dùng, quota, mức tải, SLA và hợp đồng. Không suy từ “v3” rằng các dịch vụ giống nhau.

## 12. Tài liệu tham khảo chính thức

Các đường dẫn dưới đây là tài liệu nguồn để kiểm tra lại tên sản phẩm, API, limit và hành vi phiên bản trước khi vận hành:

1. [InfluxData Platform — tổng quan các thế hệ và sản phẩm](https://docs.influxdata.com/platform/introduction/) và [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/).
2. [Which InfluxDB 3 should I use? — Core/Enterprise/Cloud và khác biệt API](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
3. [InfluxDB 3 Core — query SQL/InfluxQL và giới hạn truy vấn](https://docs.influxdata.com/influxdb3/core/get-started/query/).
4. [InfluxDB 3 Core — `query-file-limit`, Parquet files và cấu hình](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
5. [InfluxDB 3 Core — tạo database và retention bất biến](https://docs.influxdata.com/influxdb3/core/admin/databases/create/); [InfluxDB 3 Enterprise — data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/).
6. [InfluxDB 3 Core — setup/token](https://docs.influxdata.com/influxdb3/core/get-started/setup/), [ghi dữ liệu](https://docs.influxdata.com/influxdb3/core/get-started/write/) và [Processing Engine](https://docs.influxdata.com/influxdb3/core/plugins/).
7. [Telegraf → InfluxDB 3 Core: native `influxdb_v3` và compatibility `influxdb_v2`](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/); [danh mục output plugins](https://docs.influxdata.com/telegraf/v1/output-plugins/).
8. [InfluxDB Cloud Serverless — sản phẩm v3, lưu ý về Flux](https://docs.influxdata.com/influxdb3/cloud-serverless/) và [Cloud Serverless limits/quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
9. [InfluxDB OSS v2 — checks, notification rules, alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/).
10. [The future of Flux — trạng thái bảo trì và hướng di chuyển](https://docs.influxdata.com/flux/v0/future-of-flux/).

**Điểm chốt của bài học:** Chọn InfluxDB theo **đời engine + API + ngôn ngữ truy vấn + yêu cầu vận hành**. Xác định bốn thuộc tính đó trước khi đọc lệnh, dùng client, khai báo Telegraf hoặc ký hợp đồng Cloud.
