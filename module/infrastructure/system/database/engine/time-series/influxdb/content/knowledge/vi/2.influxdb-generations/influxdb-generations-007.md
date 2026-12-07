# Phân biệt tương thích API ghi với tương thích truy vấn và quản trị

> **Chương: Các thế hệ InfluxDB.** Trong module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, người học cần tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến, sự kiện; hiểu tags, fields, timestamp; sử dụng đúng InfluxQL, Flux hoặc SQL; và vận hành Telegraf, retention, cảnh báo. Bài này tập trung vào một sai lầm dễ gây sự cố khi nâng cấp: **client ghi dữ liệu thành công vào phiên bản InfluxDB mới không có nghĩa là câu truy vấn, dashboard, token, bucket, task và cách quản trị cũ còn tương thích**.

## 1. Kết quả cần đạt

Sau khi học, bạn có thể:

1. Tách **tương thích API ghi**, **tương thích truy vấn** và **tương thích quản trị** thành ba hợp đồng độc lập, kiểm tra từng hợp đồng bằng tình huống cụ thể.
2. Phân biệt InfluxDB 1.x (đặc biệt 1.8+), 2.x OSS và **InfluxDB 3 Core** theo endpoint HTTP, định danh đích ghi, cơ chế xác thực, ngôn ngữ truy vấn và tài nguyên quản trị.
3. Viết yêu cầu `curl` chính xác cho `/write`, `/api/v2/write`, `/api/v3/write_lp`, `/query`, `/api/v2/query` và `/api/v3/query_sql` ở đúng sản phẩm.
4. Phát hiện rủi ro migration như sai database/bucket, sai precision timestamp, thay đổi cơ chế chấp nhận batch, query Flux không chạy, và script quản trị gọi nhầm API cũ.
5. Đưa ra phương án chuyển Telegraf, dashboard, retention và alert với bước kiểm chứng rõ ràng.

## 2. Ba loại tương thích không thể suy ra từ nhau

Một hệ thống thu thập dữ liệu chuỗi thời gian thường có ba luồng:

```mermaid
flowchart LR
    S["Sensor / ứng dụng / Telegraf"]
    W["HTTP write API"]
    DB[("InfluxDB")]
    Q["Query API / ngôn ngữ"]
    D["Dashboard / alert / phân tích"]
    A["CLI / API quản trị / automation"]
    S --> W --> DB
    DB --> Q --> D
    A -->|"Tạo DB, token, retention, task..."| DB
```

- **Tương thích API ghi (write compatibility):** client cũ có thể gửi line protocol đến một endpoint được server mới nhận, với thông số và xác thực hợp lệ. Điều này trả lời: *Có ghi được điểm hay không, và điểm đi vào đúng nơi không?*
- **Tương thích truy vấn (query compatibility):** server chấp nhận endpoint/ngôn ngữ/cú pháp/hàm của dashboard và trả kết quả có ý nghĩa tương đương. Điều này trả lời: *Có đọc được dữ liệu bằng query hiện có, với đúng cấu trúc/thời gian/kiểu dữ liệu không?*
- **Tương thích quản trị (administration compatibility):** tổ chức, database, bucket, retention policy, token, quyền, task, backup và command/API quản lý còn được hỗ trợ theo cùng quy trình. Điều này trả lời: *Có tự động vận hành được hệ thống như trước không?*

**Ví dụ phản chứng:** Telegraf đang dùng `outputs.influxdb_v2` có thể ghi vào InfluxDB 3 Core qua endpoint v2-compatible. Nhưng Grafana dashboard dùng **Flux** và một script gọi `/api/v2/buckets` sẽ không tự hoạt động trên Core. Có thể có **write = PASS, query = FAIL, admin = FAIL** trong cùng một đợt migration.

### 2.1. Ma trận tổng quan theo phiên bản

| Khía cạnh | InfluxDB 1.x OSS (TSM) | InfluxDB 2.x OSS (TSM) | InfluxDB 3 **Core** (IOx) |
|---|---|---|---|
| Khái niệm đích ghi chính | Database + retention policy (RP) | Organization + bucket | Database; line protocol tạo table/columns theo schema hỗ trợ |
| Ghi phổ biến | `POST /write?db=...&rp=...` | `POST /api/v2/write?org=...&bucket=...` | Native `POST /api/v3/write_lp?db=...`; **có** v1 `/write` và v2 `/api/v2/write` tương thích |
| API ghi chéo phiên bản | Từ 1.8+ có endpoint ghi v2-compatible với mapping khác | Có endpoint ghi v1-compatible `/write`, dùng DBRP mapping | Giữ hai endpoint cũ để *nhận line protocol*, không triển khai toàn bộ API v1/v2 |
| Query điển hình | InfluxQL qua `/query` | Flux qua `/api/v2/query`; InfluxQL qua `/query` với mapping | SQL qua `/api/v3/query_sql`; InfluxQL qua `/query` hoặc `/api/v3/query_influxql`; **không hỗ trợ Flux** |
| Quản trị | Câu lệnh InfluxQL quản lý database/RP/user qua `/query`, CLI và file cấu hình | Tài nguyên org/bucket/token/task, `influx` CLI, `/api/v2/...` | `influxdb3` CLI và API `/api/v3/configure/...`; token/quyền và retention theo mô hình Core |
| Kết luận | Endpoint/query/admin theo mô hình v1 | Có nhiều đường tương thích v1, nhưng đã đổi mô hình quản trị | **Write compatibility không bảo đảm query/admin parity** |

**Phạm vi phiên bản:** InfluxDB 3 Core, Enterprise, Cloud và Cloud Serverless có cấu hình, giới hạn và tập endpoint khác nhau. Các ví dụ v3 bên dưới áp dụng cho **Core**; không suy diễn rằng mọi dịch vụ có chữ “InfluxDB 3” đều cung cấp `/api/v3/write_lp`. Ví dụ, Cloud Serverless dùng đường ghi tương thích v1/v2 và không cung cấp native v3 write API.

## 3. Tương thích ghi: cùng line protocol nhưng khác hợp đồng HTTP

Giả sử nhóm vận hành cần ghi số đo:

```text
machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0
```

Ở đây:

- `machine_metrics` là **measurement** trong 1.x/2.x, tương ứng **table** trong InfluxDB 3 Core.
- `site` và `device` là **tags**; `temperature_c` và `humidity_pct` là **fields** kiểu float.
- Không chỉ định timestamp nên server gán thời điểm tiếp nhận; trong bài toán production cần quyết định timestamp là thời điểm đo hay thời điểm đến, đồng bộ đồng hồ và khai báo precision nếu tự gửi timestamp.

### 3.1. InfluxDB 1.x: ghi theo database và RP

Giả sử database `plant` đã tồn tại, RP mặc định được thiết lập; ví dụ trên môi trường dev có cấu hình chấp nhận request:

```bash
# InfluxDB 1.x OSS: database plant phải tồn tại trước.
curl -i -X POST "http://localhost:8086/write?db=plant" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'
```

Nếu không dùng RP mặc định, truyền thêm `rp=<tên_rp>`. Phiên bản/thiết lập authentication quyết định có cần username/password. Không sao chép lệnh không xác thực này vào dịch vụ production.

**Tinh tế về 1.8+:** InfluxDB 1.8 trở lên có endpoint `/api/v2/write` để hỗ trợ một số client v2, nhưng `bucket` lúc này được diễn giải theo **database/retention-policy** của 1.x (ví dụ `plant/autogen`), và `org` không mang ý nghĩa một organization 2.x đầy đủ. Đừng mặc định 1.x đã trở thành nền quản trị 2.x.

### 3.2. InfluxDB 2.x OSS: ghi theo org + bucket

Giả sử đã có organization `factory-org`, bucket `plant_metrics` và token có quyền ghi:

```bash
# InfluxDB 2.x OSS; token thực tế cần được cấp từ môi trường an toàn.
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=plant_metrics" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'
```

Đích ghi là **bucket**, không phải đơn giản đổi tên `db` thành `bucket` ở tầng vận hành. Bucket có thời gian retention và thuộc một tổ chức; token có phạm vi quyền. API ghi trả HTTP `204 No Content` khi thành công, nhưng cần **đọc lại để xác nhận đúng dữ liệu/đích ghi**, thay vì chỉ nhìn mã HTTP.

### 3.3. InfluxDB 3 Core: giữ endpoint ghi cũ, nhưng đích là database Core

InfluxDB 3 Core chấp nhận cả endpoint v1/v2; các ví dụ sau đều gửi tới **database `plant_metrics` của Core**:

```bash
# A. Client v1-compatible -> InfluxDB 3 Core
curl -i -X POST "http://localhost:8181/write?db=plant_metrics" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'

# B. Client v2-compatible -> InfluxDB 3 Core
# bucket= là tên database Core; org 2.x không còn là đối tượng quản trị.
curl -i -X POST \
  "http://localhost:8181/api/v2/write?bucket=plant_metrics" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'

# C. Native v3 -> InfluxDB 3 Core
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=plant_metrics" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'
```

Khi dùng API v2-compatible trên Core, **`bucket` là tên database Core**, không phải bucket có organization và retention giống 2.x. Khi dùng API v1-compatible, `db` là database Core; tham số `rp` có xử lý tương thích riêng nên không thể mặc định sẽ thay thế hoàn toàn retention policy 1.x. Những API v1/v2 này chỉ bảo đảm *một tập hành vi ghi tương thích*, không hồi sinh resource model 1.x/2.x.

Trên Core, request ghi vẫn phải **xác thực bằng token được phép** dù sử dụng `/write` kiểu v1. Với kiểu xác thực v1 username/password, username chỉ phục vụ tương thích; **password phải là token**. Script dùng password người dùng InfluxDB 1.x không tự đăng nhập Core được.

### 3.4. Bẫy precision: tên tham số giống nhau không đồng nghĩa cùng quy tắc

Để tránh nhầm timestamp dạng `1700000000` (giây) thành nanosecond, khai báo precision đúng endpoint:

| Endpoint trên InfluxDB 3 Core | Gửi thời gian tính bằng giây | Tự suy đoán từ độ lớn timestamp |
|---|---|---|
| v1-compatible `/write` | `precision=s` | Không dựa vào auto-detection; mặc định theo hợp đồng v1 |
| v2-compatible `/api/v2/write` | `precision=s` | Không dựa vào auto-detection; mặc định theo hợp đồng v2 |
| Native `/api/v3/write_lp` | `precision=second` | Có `precision=auto` (mặc định); nên khai báo rõ nếu cần tái lập chính xác |

Ví dụ minh họa cùng một điểm với timestamp giây:

```bash
# v2-compatible trên Core
curl -X POST "http://localhost:8181/api/v2/write?bucket=plant_metrics&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'machine_metrics,site=hcm,device=s02 temperature_c=30.1 1700000000'

# Native v3 trên Core: tên precision là second, không phải s.
curl -X POST "http://localhost:8181/api/v3/write_lp?db=plant_metrics&precision=second" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-binary 'machine_metrics,site=hcm,device=s02 temperature_c=30.1 1700000000'
```

Số `1700000000` chỉ để minh họa precision và ứng với một thời điểm trong **năm 2023**. Query “15 phút gần nhất” sẽ không trả về điểm đó vào năm khác; cần dùng đúng khoảng thời gian khi kiểm tra. Dữ liệu cũ hơn retention cũng có thể không đọc được.

### 3.5. Cùng API ghi nhưng ngữ nghĩa nhận batch có thể khác

Đây là khác biệt **có thể khiến kiểm thử migration báo giả**:

- Trên **InfluxDB 3 Core**, `/write` và `/api/v2/write` là **all-or-nothing**: chỉ cần một dòng không hợp lệ, cả batch bị từ chối.
- Native `/api/v3/write_lp` có `accept_partial=true` **theo mặc định**: dòng hợp lệ có thể được lưu, dòng không hợp lệ bị từ chối; request trả lỗi (chẳng hạn `400`) dù một phần dữ liệu đã ghi.
- Có thể đặt `accept_partial=false` với API v3 nếu cần mọi dòng hợp lệ mới chấp nhận batch. Truyền tham số này vào hai endpoint tương thích **không đổi được** hành vi của chúng.
- API v3 có `no_sync` ảnh hưởng thời điểm xác nhận so với độ bền ghi xuống storage; đừng giả định mỗi HTTP success có cùng mức durability khi thay endpoint.

**Tình huống:** batch gồm `temperature_c=29.1` và `temperature_c="bad"` (cùng table, xung đột kiểu field). Ở v3 native mặc định, một điểm có thể đã được lưu dù request có lỗi. Nếu client retry *cả batch*, nó phải biết khả năng ghi trùng và kết quả cụ thể. Kiểm tra số điểm đã ghi và lỗi từng dòng, thiết kế retry an toàn; không đánh đồng “cùng line protocol” với “cùng semantics của batch”.

Mô hình schema cũng khác: InfluxDB 3 Core có ràng buộc kiểu cột/tag theo table, không cho cùng tên làm tag và field trong cùng table, và vai trò tag trong schema không tùy tiện biến đổi qua các lần ghi. Khi chuyển dữ liệu, cần kiểm tra cả **kiểu dữ liệu**, **series/tag**, **đơn vị** và **precision**.

## 4. Tương thích truy vấn là một hợp đồng khác

Ghi thành công chỉ chứng minh một đường nhận line protocol hoạt động. Dashboard còn phụ thuộc:

- Endpoint và phương thức HTTP truy vấn.
- Ngôn ngữ và hàm (InfluxQL, Flux, SQL).
- Cách chọn database/bucket, khoảng thời gian, group và timestamp.
- Định dạng phản hồi (JSON series từ InfluxQL, annotated CSV từ Flux, JSON/CSV/Arrow từ API phù hợp).
- Quyền truy vấn của token, giới hạn query engine, số liệu sau retention và backfill.

### 4.1. InfluxDB 1.x: InfluxQL qua `/query`

```bash
# InfluxDB 1.x: query trong database plant.
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=plant" \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "machine_metrics" WHERE time >= now() - 15m GROUP BY time(1m), "device"'
```

InfluxQL có cú pháp SQL-like nhưng không phải SQL quan hệ đầy đủ. Các phép `MEAN`, `GROUP BY time()`, lọc tags và fields phù hợp với metrics. Với InfluxDB 1.x, `/query` còn có thể nhận một số **lệnh quản trị InfluxQL**, chẳng hạn tạo database hoặc retention policy — đây là hành vi phải kiểm tra riêng khi nâng cấp.

### 4.2. InfluxDB 2.x OSS: Flux và đường InfluxQL tương thích

Query Flux được gửi qua `/api/v2/query`, cần organization/token phù hợp:

```bash
# InfluxDB 2.x OSS: query Flux, chú ý Content-Type.
curl -X POST "http://localhost:8086/api/v2/query?org=factory-org" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: application/vnd.flux" \
  --data-binary '
from(bucket: "plant_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) =>
      r._measurement == "machine_metrics" and
      r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
'
```

InfluxDB 2.x OSS **cũng** có đường `/query` dùng InfluxQL 1.x-compatible. Nhưng endpoint này cần **DBRP mapping** (database + retention policy → bucket 2.x); tên `db` của query cũ không tự suy ra bucket mới nếu chưa có mapping hợp lệ. Khi kiểm tra truy vấn v1 sau migration vào v2, cần kiểm tra mapping và quyền token, không chỉ kiểm tra cú pháp InfluxQL.

Ví dụ: lập mapping logic `(plant, autogen) → bucket plant_metrics` trong hệ v2; sau đó `GET /query?db=plant&q=...` có thể đọc bucket tương ứng. Đây là cơ chế tương thích, **không** nghĩa v2 quản lý database/RP giống nguyên bản v1.

### 4.3. InfluxDB 3 Core: SQL và InfluxQL, không có Flux

InfluxDB 3 Core hỗ trợ:

- **SQL** qua `/api/v3/query_sql` và các client sử dụng Flight/gRPC.
- **InfluxQL** qua `/query` tương thích v1 hoặc `/api/v3/query_influxql`.
- **Không hỗ trợ Flux**. Một dashboard gửi `POST /api/v2/query` với pipeline Flux của InfluxDB 2.x phải được chuyển đổi và kiểm thử lại.

Ví dụ SQL (trên database Core `plant_metrics`):

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT time, device, temperature_c FROM machine_metrics WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 100"
```

Ví dụ InfluxQL qua endpoint tương thích v1 **của Core**:

```bash
curl --get "http://localhost:8181/query" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "machine_metrics" WHERE time >= now() - 15m GROUP BY time(1m)'
```

**Không nên tự động suy ra “InfluxQL 1.x chạy 100% trên Core”.** InfluxQL được triển khai lại trên engine v3 và một số tính năng còn khác/chưa hỗ trợ. Hãy kiểm tra các lệnh `SHOW`, hàm đặc biệt, biểu thức, downsampling, continuous query cũ và định dạng phản hồi trước khi đánh dấu query tương thích.

**Giới hạn đọc:** InfluxDB 3 Core có giới hạn thực tế khoảng 72 giờ dữ liệu cho một truy vấn với cấu hình giới hạn số Parquet file mặc định; giới hạn này khác với retention, có thể ảnh hưởng dashboard phân tích lịch sử dài. Cần kiểm tra phiên bản/cấu hình thực tế và dự trù mô hình truy vấn/giữ dữ liệu.

### 4.4. Bảng “cái gì chạy ở đâu?”

| Truy vấn/đường truy cập | 1.x OSS | 2.x OSS | 3 Core |
|---|---|---|---|
| `GET /query` + InfluxQL | Chủ đạo | Có qua compatibility + DBRP | Có qua v1-compatible; cần kiểm tra mức hỗ trợ tính năng |
| `POST /api/v2/query` + Flux | Không coi là mặt API mặc định 1.x (tùy triển khai Flux) | Chủ đạo | **Không** |
| `GET /api/v3/query_sql` + SQL | Không | Không theo API Core | **Có** |
| `POST /api/v3/query_influxql` + InfluxQL | Không | Không theo API Core | **Có** |
| SQL JOIN giữa tables theo thời gian | Không qua InfluxQL 1.x | Có thể ghép Flux bằng ngôn ngữ khác | Có trong SQL v3; vẫn phải thiết kế khóa và cửa sổ thời gian |

**Bẫy nữa:** kết quả query tương đương về số liệu không có nghĩa schema phản hồi tương đương. Một plugin dashboard chờ JSON `results[].series[]` của InfluxQL có thể không đọc được kết quả v3 SQL nếu không dùng datasource/client phù hợp. Hãy chạy **integration test từ dashboard đến database**, thay vì chỉ test câu query bằng CLI.

## 5. Tương thích quản trị: thứ thường vỡ sau khi ghi đã chạy

Các thao tác thường bị nhầm là “đã tương thích” gồm tạo/xóa database, đặt retention, quản lý token, lập task kiểm tra dữ liệu, backup, phân quyền, và xuất metrics/cảnh báo.

### 5.1. InfluxDB 1.x: quản trị gắn với database/RP và InfluxQL

Ví dụ môi trường InfluxDB 1.x đã bật quyền quản trị cần có tài khoản phù hợp:

```sql
-- InfluxQL quản trị trên InfluxDB 1.x; KHÔNG phải SQL InfluxDB 3.
CREATE DATABASE "plant"
CREATE RETENTION POLICY "thirty_days" ON "plant" DURATION 30d REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "plant"
```

Script cũ có thể gửi những lệnh này tới `/query`. Điều đó **không** chứng minh cùng lệnh tạo được database/bucket trong 2.x hoặc 3 Core. Trong InfluxDB 2.x, API tương thích v1 chủ yếu phục vụ đọc/ghi; đa số lệnh quản trị database của InfluxQL **không được hỗ trợ**, dù `DELETE` và `DROP MEASUREMENT` là ngoại lệ được tài liệu hóa.

### 5.2. InfluxDB 2.x OSS: quản trị org, bucket, token, task

Đích ghi thuộc organization/bucket, retention được đặt ở bucket. Quản trị thông thường sử dụng UI, `influx` CLI và API v2 tương ứng:

```bash
# Ví dụ lệnh cho InfluxDB 2.x OSS; giả định CLI đã cấu hình host/token.
influx bucket create --org factory-org --name plant_metrics --retention 720h

# Các thao tác bucket/token/task có resource và API riêng.
# KHÔNG gửi lệnh CREATE DATABASE ở trên vào /query để tạo bucket.
```

Ở v2, muốn client v1 đọc/ghi bucket cần thiết lập **DBRP mapping** và xác thực phù hợp. Cần phân biệt ba đối tượng: `database/RP` do client v1 gửi, **mapping**, và **bucket** thực trong 2.x. Nếu xóa/tạo lại bucket hoặc đổi mapping, query cũ có thể trỏ tới dữ liệu khác dù endpoint vẫn trả HTTP thành công.

### 5.3. InfluxDB 3 Core: tài nguyên, CLI và API quản trị riêng

InfluxDB 3 Core sử dụng `influxdb3` CLI và các endpoint `/api/v3/configure/...`. Ví dụ sau yêu cầu **admin token** phù hợp:

```bash
# Tạo database Core có retention 30 ngày.
influxdb3 create database \
  --host http://localhost:8181 \
  --token "${INFLUX_ADMIN_TOKEN}" \
  --retention-period 30d plant_metrics

# Dạng HTTP API tương đương (Core):
curl -X POST "http://localhost:8181/api/v3/configure/database" \
  -H "Authorization: Bearer ${INFLUX_ADMIN_TOKEN}" \
  -H "Content-Type: application/json" \
  --data '{"db":"plant_metrics","retention_period":"30d"}'
```

**Khác biệt quan trọng về retention:** trong **InfluxDB 3 Core**, thời hạn retention được quyết định khi tạo database và **không sửa trực tiếp về sau**. Nếu cần thời hạn khác, tạo database mới với cấu hình mong muốn và di chuyển dữ liệu. Một số tính năng retention linh hoạt hơn chỉ có ở sản phẩm khác, như Enterprise. Không copy script v2 “sửa retention bucket đang có” sang Core.

Core cũng có giới hạn sản phẩm riêng (ví dụ số database/table), cơ chế cấp admin/database token và quyền truy cập khác v2. Từ việc **Core hiểu `POST /api/v2/write`**, không thể kết luận nó cũng có `GET /api/v2/buckets`, `/api/v2/orgs` hoặc `/api/v2/tasks`. Hãy dùng API quản trị **được công bố cho Core** và xác minh giới hạn theo bản phát hành đang chạy.

### 5.4. Token cũ không tự biến thành token mới

| Thuộc tính | 1.x | 2.x OSS | 3 Core |
|---|---|---|---|
| Mô hình xác thực thường gặp | User/password; có cấu hình bật/tắt auth | API token có quyền trên org/bucket | Token dành cho admin hoặc tài nguyên/database Core |
| Dùng v1 `/write` | User/password tùy triển khai | Cơ chế v1-compatible qua token/chế độ auth được hỗ trợ | Token Core; trong Basic auth, giá trị password là token |
| Phân quyền ghi/đọc | User/privilege theo 1.x | Quyền bucket/token | Quyền của Core token, không kế thừa token v2 |
| Migration credential | Không sao chép nguyên password rồi kỳ vọng token API v2/v3 hiểu | Không tái sử dụng token v2 nếu đích là Core mới | Tạo/phân phối token Core, cấp quyền tối thiểu, quản lý vòng đời |

Bảo vệ token bằng secret store/biến môi trường, kiểm tra riêng quyền **write**, **query** và **admin**, và tránh thử cấp admin token cho mọi agent chỉ để khắc phục lỗi `401/403`.

## 6. Trường hợp Telegraf: một tác nhân, nhiều hợp đồng output

Đây là ví dụ thực tiễn quan trọng nhất khi vận hành metrics/sensor: Telegraf dùng các input plugin thu thập dữ liệu và **output plugin** quyết định API ghi của đích đến. Cấu hình input thu CPU/MQTT/Prometheus có thể giữ nguyên, nhưng target, quyền và truy vấn dashboard vẫn phải kiểm tra.

### 6.1. Gửi tới InfluxDB 2.x OSS

```toml
# Cấu hình minh họa, deploy riêng với các cấu hình khác bên dưới.
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "plant_metrics"
```

### 6.2. Giữ output v2 để ghi vào InfluxDB 3 Core

```toml
# Ghi qua /api/v2/write tương thích trên Core.
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  organization = ""
  bucket = "plant_metrics"
```

Đối với **Core**, `organization=""` và `bucket="plant_metrics"` tức là database Core, **không phải chuyển nguyên organization và bucket v2 sang Core**. Token phải tạo cho instance Core. Đây là con đường giảm công sửa code **ghi**, trong khi truy vấn/dashboard/task vẫn phải đổi riêng.

### 6.3. Dùng output native v3 của Telegraf

```toml
# Telegraf >= 1.38; gửi tới /api/v3/write_lp.
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "plant_metrics"
```

Native output v3 là lựa chọn tự nhiên cho workload mới khi đã sẵn sàng đổi cấu hình. Nếu dùng Telegraf cũ, có thể giữ `outputs.influxdb` (v1) hoặc `outputs.influxdb_v2` (v2) với API tương thích; đừng tưởng endpoint ghi tương thích là một CLI/quản trị tương thích.

**Lưu ý cho output v1 gửi Core:** tài liệu InfluxData hướng dẫn đặt `skip_database_creation = true` bởi Core **không hỗ trợ tạo database qua v1 API**. Nếu agent cố thực hiện lệnh tạo database v1 trước khi ghi, bạn có thể thấy lỗi dù lệnh `POST /write` tự nó hợp lệ. Điều này cho thấy rõ *quản trị không tương thích* có thể làm đường ghi gián tiếp thất bại.

### 6.4. Đầu vào Prometheus, MQTT và sự thay đổi schema

Dù request dùng được endpoint tương thích, khi nhập dữ liệu metrics vào InfluxDB 3 Core vẫn cần xem lại mapping:

- Tags phải mô tả thực thể hữu ích để lọc/nhóm, ví dụ `device`, `site`; fields là giá trị đo, ví dụ `temperature_c`, `usage_percent`.
- Với Telegraf `inputs.prometheus` trên Core, InfluxData khuyến nghị `metric_version = 1` để tránh tạo table rộng, thưa do format metric version 2. Các listener Prometheus cũng cần xét option version tương ứng.
- Không đổi đơn vị hoặc field type giữa client cũ và mới mà không kiểm tra; field `temperature_c` kiểu float và string cùng table có thể xung đột schema.
- Giữ timestamp đúng precision, đo tỷ lệ lỗi ghi, queue/buffer, lag và số điểm đối soát; không dùng metrics “request đã gửi” để thay thế “điểm đã lưu và truy vấn được”.

## 7. Migration case study: vì sao “Telegraf xanh” vẫn có thể báo động hỏng?

**Bối cảnh:** hệ thống đo nhiệt độ nhà máy đang chạy InfluxDB 2.x OSS:

- Telegraf `outputs.influxdb_v2` → bucket `plant_metrics` (org `factory-org`).
- Dashboard query bằng Flux `from(bucket: "plant_metrics") |> range(...)`.
- Task Flux tính trung bình theo giờ và ghi vào bucket `plant_hourly`.
- Automation dùng `/api/v2/buckets` để quản lý retention và tạo bucket mới.
- Cảnh báo khi nhiệt độ vượt 38°C trong 5 phút; endpoint của ứng dụng chỉ kiểm tra `204` khi gửi.

**Đổi host Telegraf sang InfluxDB 3 Core** và cấp token Core có thể khiến dữ liệu mới xuất hiện. Nhưng:

1. Dashboard Flux sẽ không chạy vì Core **không hỗ trợ Flux**.
2. Flux task và API `/api/v2/tasks` không phải tài nguyên quản trị của Core; cần thiết kế lại bằng cơ chế alert/processing/scheduler được hỗ trợ cho sản phẩm cụ thể.
3. Script retention v2 không còn đúng mô hình: Core đặt retention khi tạo database, không sửa trực tiếp như bucket 2.x.
4. Nếu `bucket` cũ là `plant_metrics` nhưng đội tạo database Core tên `plant_metrics_new`, request có thể ghi sai đích hoặc tạo đích ngoài ý muốn tùy quyền/endpoint; “HTTP 204” không chứng minh migration đúng.
5. Dashboard chuyển sang SQL nhưng vẫn cần kiểm tra query interval, giới hạn Core, cách diễn giải timezone và ngưỡng alert; không chỉ thay dòng `from()` bằng `SELECT`.
6. Dữ liệu lịch sử **không tự sao chép** chỉ vì API ghi tương thích. Nếu dashboard cần so sánh trước/sau nâng cấp, phải có kế hoạch xuất/nhập/backfill và đối chiếu theo khoảng thời gian.

**Thiết kế cải tiến:** tạo database/retention Core trước; cấp database token cho Telegraf; quyết định output v2-compatible hay v3 native; migrate query/alert và task có chủ đích; chạy dual-write hoặc canary một phần metrics nếu phù hợp; đối chiếu chất lượng dữ liệu; sau đó mới chuyển dashboard và điểm ghi chính.

## 8. Bộ kiểm thử hợp đồng trước khi chuyển phiên bản

Hãy coi migration có **ba cửa kiểm thử riêng**. “PASS” phải dựa vào kết quả quan sát, không dựa vào suy đoán theo tên endpoint.

| Kiểm thử | Cách thực hiện | Điều kiện PASS |
|---|---|---|
| **Write-1: xác thực/đích ghi** | Gửi một điểm test có tag `migration_check=yes` vào database được chỉ định, dùng token chỉ có quyền cần thiết. | HTTP báo thành công và điểm đọc lại **đúng database/table**, tags/fields. |
| **Write-2: timestamp/precision** | Ghi điểm có timestamp đã biết với `precision=s` (v1/v2) hoặc `precision=second` (v3). | Timestamp được đọc lại đúng UTC, không trôi hàng chục năm. |
| **Write-3: batch lỗi** | Gửi hai dòng, một hợp lệ, một xung đột field type vào bảng test riêng. | Hành vi all-or-nothing hoặc partial đúng như endpoint chọn; client xử lý được lỗi. |
| **Query-1: query language** | Gọi trực tiếp endpoint và ngôn ngữ thực sự dashboard sử dụng. | Không nhận lỗi unsupported syntax/endpoint; kết quả và nhóm thời gian hợp lệ. |
| **Query-2: đối soát dữ liệu** | So sánh số điểm, AVG/MIN/MAX theo site/device trong một cửa sổ cố định với nguồn cũ. | Sai khác trong ngưỡng đã chốt, giải thích được null/late arrival/retention. |
| **Query-3: dashboard/alert** | Mở dashboard và kích hoạt ngưỡng kiểm thử, kiểm tra thông báo/đường xử lý. | Panel hiển thị đúng, alert kích hoạt và phục hồi đúng quy tắc. |
| **Admin-1: tài nguyên/quyền** | Dùng CLI/API của **đích** để tạo DB/test token, kiểm tra quyền chỉ-đọc/chỉ-ghi. | Resource được quản lý bằng đúng API phiên bản và quyền có hiệu lực. |
| **Admin-2: retention/backup** | Kiểm tra retention và quy trình khôi phục thử theo mô hình sản phẩm. | Chính sách dữ liệu và khả năng restore phù hợp yêu cầu. |
| **Admin-3: automation** | Chạy lại job tạo resource, task/downsample, báo lỗi và monitoring. | Không còn tham chiếu endpoint hoặc hành vi quản trị cũ không được hỗ trợ. |

### 8.1. Chẩn đoán theo triệu chứng

| Hiện tượng | Nguyên nhân có thể | Bước kiểm tra tiếp theo |
|---|---|---|
| `204` khi ghi nhưng dashboard trống | Sai database/bucket, sai khoảng thời gian, query Flux trên Core, token query thiếu quyền | Dùng native query của đích đọc chính table/tag/timestamp vừa gửi. |
| `401`/`403` trên `/write` của Core | Vẫn truyền password v1 hoặc token v2, token sai quyền | Cấp token Core; thử Bearer/Token theo endpoint. |
| `400` khi ghi sang Core | Precision sai, xung đột kiểu field, batch có dòng lỗi, schema tag/field không phù hợp | Kiểm tra body lỗi, line number và quy tắc partial của endpoint. |
| `404`/unsupported ở `/api/v2/query` | Đưa Flux query của 2.x sang Core | Chuyển sang SQL hoặc InfluxQL đã kiểm tra trên Core. |
| Lệnh `CREATE DATABASE` gửi `/query` lỗi | Dùng mô hình quản trị 1.x ở 2.x/3 Core | Tạo bucket bằng API v2 hoặc database bằng CLI/API v3 Core. |
| Tác vụ `SHOW RETENTION POLICIES` không như trước | Tư duy database/RP 1.x áp sang bucket/DB Core | Kiểm tra retention trực tiếp theo resource của phiên bản đích. |
| Số điểm ít hơn dự kiến dù HTTP báo lỗi một phần | Native v3 `accept_partial=true` đã chấp nhận một số dòng | Đối soát dữ liệu thực lưu, sửa dòng lỗi và retry có kiểm soát. |

### 8.2. Danh sách kiểm tra trước cutover

1. **Xác định đích chính xác:** InfluxDB 1.x, 2.x OSS, 3 Core hay sản phẩm 3 khác; ghi rõ phiên bản, endpoint và loại token.
2. **Vẽ mapping tài nguyên:** database/RP 1.x → bucket/org 2.x → database 3 Core; chỉ rõ migration dữ liệu thực, không suy từ tên.
3. **Đóng băng schema đo:** measurement/table, tags, fields, kiểu field, đơn vị và timestamp precision.
4. **Test ghi:** một điểm chuẩn, lỗi schema, batch partial, retry và xác thực.
5. **Test đọc:** tất cả queries Flux/InfluxQL/SQL của dashboard, response format, khoảng thời gian, backfill và timezone.
6. **Test quản trị:** token, tạo database/bucket, retention, backup/restore, tác vụ, alert, permission.
7. **Theo dõi cutover:** tỷ lệ lỗi ghi, lag ingest, query latency, panel trống, cảnh báo không kích hoạt; chuẩn bị điểm chuyển về hệ cũ theo kế hoạch vận hành.

## 9. Bài tập tình huống có lời giải

### Bài tập 1 – “Đổi URL là đủ?”

Một đội dùng InfluxDB 2.x OSS và Telegraf v2 output. Họ đổi URL sang Core, `bucket="telemetry"`, `organization=""`, dùng Core token; `POST /api/v2/write` thành công. Dashboard vẫn gửi Flux qua `/api/v2/query` và thất bại.

**Câu hỏi:** Hệ thống có tương thích không?

**Lời giải:** **Chỉ tương thích đường ghi**. Bổ sung thử nghiệm đọc điểm trên Core qua SQL hoặc InfluxQL, chuyển query dashboard và rule cảnh báo sang ngôn ngữ/API được hỗ trợ; kiểm tra lại automation và retention. Đánh giá migration theo ba chiều, không kết luận chỉ từ HTTP `204`.

### Bài tập 2 – Chọn endpoint đúng

Điền endpoint, tham số đích và ngôn ngữ:

| Nhu cầu | Đáp án |
|---|---|
| Ghi từ client v1 tới InfluxDB 3 Core | `POST /write?db=telemetry` với token Core, line protocol |
| Ghi từ client v2 tới InfluxDB 3 Core | `POST /api/v2/write?bucket=telemetry`; `bucket` là database Core |
| Viết client mới native cho InfluxDB 3 Core | `POST /api/v3/write_lp?db=telemetry` |
| Query Flux trên 2.x OSS | `POST /api/v2/query?org=...` + Flux |
| Query SQL trên 3 Core | `GET/POST /api/v3/query_sql` + SQL |
| Query InfluxQL cũ trên 3 Core | `GET/POST /query` + InfluxQL, kiểm tra tính năng được hỗ trợ |
| Đổi retention database Core đang tồn tại | Không có thao tác sửa tại chỗ tương đương bucket v2; tạo database Core mới và migrate nếu cần thời hạn khác |

### Bài tập 3 – Thiết kế xử lý lỗi batch

Bạn dùng native `/api/v3/write_lp` của Core gửi 100 dòng, trong đó dòng 42 sai kiểu field. Server trả lỗi HTTP nhưng 99 dòng có thể được ghi.

**Lời giải gợi ý:** Kiểm tra phản hồi lỗi, ghi lại danh sách dòng không hợp lệ, khử trùng lặp/retry có kiểm soát; **không** nhận định “100 dòng đều thất bại” chỉ từ HTTP `400`. Nếu yêu cầu tính nguyên lô, sử dụng `accept_partial=false` và kiểm tra chính sách retry. Với endpoint v1/v2-compatible của Core, hành vi batch lỗi mặc định khác: all-or-nothing.

### Bài tập 4 – Phân loại kiểm thử

Một script `influx bucket update` trên 2.x thay retention bucket. Khi chuyển sang 3 Core, script không còn chạy. Đó là lỗi của tương thích **ghi, truy vấn hay quản trị**?

**Đáp án:** **Quản trị**. Đổi sang cơ chế database/retention Core và kiểm tra ràng buộc retention chỉ đặt khi tạo database, không tiếp tục gọi v2 bucket API.

## 10. Ghi nhớ khi làm việc với các thế hệ InfluxDB

| Khi thấy thông báo… | Hãy kiểm tra… |
|---|---|
| “Compatible with InfluxDB v1/v2” | Tương thích **endpoint ghi**, endpoint đọc InfluxQL, hay cả resource API nào? |
| “Supports line protocol” | Đích database/bucket, authentication, precision và semantics batch có giống không? |
| “Supports InfluxQL” | Các hàm, query HTTP, DBRP, lệnh quản trị và response format có tương thích không? |
| “Supports SQL” | Đây là SQL v3 cho phân tích chuỗi thời gian; không phải Flux hay toàn bộ hành vi SQL OLTP. |
| “Telegraf đã ghi được” | Dashboard, alert, task, retention, backup, token và backfill đã qua kiểm thử riêng chưa? |

**Kết luận:** InfluxDB khác thế hệ có thể chia sẻ **line protocol** và một số **HTTP write endpoints**, nhưng **giao thức ghi, ngôn ngữ truy vấn và công cụ quản trị là ba lớp hợp đồng khác nhau**. Một cuộc chuyển đổi thành công phải kiểm tra từng lớp với dữ liệu, quyền và tác vụ vận hành thực tế. Đây là nền tảng để sử dụng InfluxDB có trách nhiệm cho metrics, cảm biến, sự kiện và cảnh báo trong thời gian dài.

## Tài liệu chính thức để đối chiếu phiên bản

1. InfluxDB 1.x – HTTP API và tương thích ghi v2: https://docs.influxdata.com/influxdb/v1/api/
2. InfluxDB 2.x OSS – Quick start write/query (Flux và InfluxQL): https://docs.influxdata.com/influxdb/v2/api/quick-start/
3. InfluxDB 2.x OSS – InfluxDB 1.x compatibility API và DBRP mapping: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/
4. InfluxDB 3 Core – Compatibility write APIs `/write`, `/api/v2/write`: https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/
5. InfluxDB 3 Core – Native `/api/v3/write_lp`, precision và partial writes: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
6. InfluxDB 3 Core – SQL, InfluxQL và không hỗ trợ Flux: https://docs.influxdata.com/influxdb3/core/get-started/query/
7. InfluxDB 3 Core – Query HTTP endpoints: https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/
8. InfluxDB 3 Core – Tạo database/retention: https://docs.influxdata.com/influxdb3/core/admin/databases/create/
9. InfluxDB 3 Core – Telegraf `influxdb_v3`, v1/v2 compatibility: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
10. InfluxDB 3 – Chọn đúng dòng sản phẩm và API được hỗ trợ: https://docs.influxdata.com/influxdb3/which-influxdb-3/
