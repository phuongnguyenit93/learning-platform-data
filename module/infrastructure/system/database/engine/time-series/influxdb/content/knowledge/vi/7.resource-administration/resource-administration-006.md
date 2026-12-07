# Ánh xạ database-retention policy sang bucket bằng DBRP trong InfluxDB 2.x

> **Chương: Quản trị tài nguyên.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`: nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB; vận hành Telegraf, retention và cảnh báo. Trọng tâm của bài là **DBRP mapping (Database and Retention Policy mapping)** trong **InfluxDB OSS 2.x** — lớp ánh xạ giúp client và dashboard dùng quy ước `database[/retention policy]` của InfluxDB 1.x làm việc với **bucket** của 2.x. Nội dung minh họa theo API, CLI và tài liệu InfluxDB OSS 2.x; một số hành vi tự động được tài liệu hóa rõ cho **InfluxDB OSS 2.10**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **database**, **retention policy (RP)** trong 1.x, **organization**, **bucket** trong 2.x và tại sao cần DBRP mapping khi nâng cấp hệ thống.
2. Phân biệt **tên RP để định tuyến** với **thời hạn retention thực**; biết DBRP mapping không sao chép dữ liệu hay tự tạo chính sách lưu giữ mới.
3. Nhận diện **virtual DBRP mapping** được hệ thống suy ra từ tên bucket và **explicit DBRP mapping** do người quản trị tạo.
4. Dùng `influx v1 dbrp create/list/update/delete` và `/api/v2/dbrps` để quản lý mapping, hiểu tác động của `--default`.
5. Kiểm tra hai luồng **v1-compatible** `/write`, `/query` và so sánh với **native v2** `/api/v2/write`, `/api/v2/query`.
6. Cấu hình Telegraf/Grafana dùng InfluxQL qua DBRP khi cần, chẩn đoán sai mapping, authentication, quyền bucket, precision và thời gian dữ liệu.
7. Lập kế hoạch migration/rollback an toàn khi đổi DBRP để tránh client ghi nhầm bucket hoặc dashboard đọc sai nguồn.

## 2. Vì sao có DBRP mapping?

### 2.1. Hai mô hình quản trị tài nguyên khác nhau

**InfluxDB 1.x OSS:**

- Một **database** có thể có nhiều **retention policies**.
- Ví dụ database `telemetry` có RP `raw` giữ số đo thô và RP `hourly` giữ dữ liệu tổng hợp.
- Client ghi bằng `POST /write?db=telemetry&rp=raw`; truy vấn bằng InfluxQL qua `GET /query?db=telemetry&rp=raw&q=...`.
- Một RP có thể được đánh dấu **default**; nếu yêu cầu không truyền `rp`, server chọn RP mặc định của database.

**InfluxDB 2.x OSS:**

- Cấu trúc quản trị chính là **organization → bucket**.
- Bucket giữ dữ liệu chuỗi thời gian và có **retention period** riêng (ví dụ 30 ngày, 365 ngày hoặc không hết hạn theo cấu hình).
- Client v2-native ghi bằng `POST /api/v2/write?org=factory-org&bucket=telemetry_raw_30d` và truy vấn Flux với `from(bucket: "telemetry_raw_30d")`.
- Không có hai đối tượng database và RP vật lý theo cùng mô hình 1.x.

**DBRP mapping** tạo cây cầu:

```mermaid
flowchart LR
    A["Client v1 / Telegraf v1 / Grafana InfluxQL"]
    E["/write hoặc /query + db=telemetry, rp=raw"]
    M["DBRP mapping service"]
    B[("Bucket telemetry_raw_30d<br/>InfluxDB OSS 2.x")]
    A --> E --> M
    M -->|"bucket ID"| B
    C["Client v2 / Flux"]
    C -->|"/api/v2/write hoặc from(bucket: ...)"| B
```

Đường v1-compatible được **phân giải DBRP** rồi mới đi đến bucket thực. Đường v2-native đã chỉ định bucket trực tiếp và **không cần DBRP mapping**.

### 2.2. Một cấu hình mẫu xuyên suốt

Giả sử hệ thống thu nhiệt độ cảm biến, CPU máy chủ và metrics HTTP:

| Thành phần | Tên / giá trị |
|---|---|
| InfluxDB đích | InfluxDB **OSS 2.x**, URL `http://localhost:8086` |
| Organization | `factory-org` |
| Database theo client v1 | `telemetry` |
| RP v1 cho dữ liệu thô | `raw` — **default** |
| Bucket v2 tương ứng | `telemetry_raw_30d`, retention **30 ngày** |
| RP v1 cho rollup theo giờ | `hourly` — không default |
| Bucket v2 tương ứng | `telemetry_hourly_365d`, retention **365 ngày** |
| Measurement ví dụ | `sensor_temperature`, tags `site,device_id`, field `value_c` |

Bảng ánh xạ quản trị mong muốn:

| DB v1 | RP v1 | Default? | Bucket v2 (tên hiển thị) | Retention thật của bucket |
|---|---|---|---|---|
| `telemetry` | `raw` | Có | `telemetry_raw_30d` | 30 ngày |
| `telemetry` | `hourly` | Không | `telemetry_hourly_365d` | 365 ngày |

**Phải lưu cả bucket ID**, không chỉ bucket name. API/CLI DBRP gắn mapping với **bucket ID**. Tên bucket là tên dễ đọc; khi xóa rồi tạo lại bucket cùng tên, ID có thể khác, mapping cũ không vì tên giống mà tự trỏ đúng.

## 3. DBRP mapping là định tuyến, không phải retention policy vật lý

Đây là điểm quan trọng nhất để tránh vận hành sai.

- Cặp `(database, rp)` là **khóa logic v1** mà client sử dụng.
- DBRP mapping trỏ khóa đó đến **một bucket ID** thuộc organization trong InfluxDB 2.x.
- **Bucket retention** quyết định dữ liệu còn được giữ bao lâu, không phải chuỗi tên RP.
- Một tên RP như `raw`, `autogen`, `thirty_days` chỉ là **nhãn** trong compatibility mapping; nó không tự mang nghĩa “giữ vĩnh viễn” hay “giữ đúng 30 ngày”.
- Việc tạo DBRP mapping **không chuyển dữ liệu** từ bucket này sang bucket khác. Nếu đổi mapping sang bucket trống, dashboard v1 có thể trống dù bucket cũ vẫn chứa dữ liệu.
- Một **tổ hợp DB + RP cụ thể** chỉ được ánh xạ tới **một bucket** tại một thời điểm. Tạo explicit mapping khác cho cùng tổ hợp có thể **ghi đè đường định tuyến** trước đó.

**Ví dụ:** `(telemetry, raw)` hiện trỏ bucket `telemetry_raw_30d`. Nếu quản trị viên đặt retention bucket thành 7 ngày (theo quy trình v2), các điểm cũ có thể bị loại theo chính sách mới, dù tên RP vẫn `raw`. Ngược lại, đổi tên RP `raw` thành `raw_7d` trong mapping **không đổi retention bucket**.

### 3.1. Cơ chế chọn RP mặc định

Một database logic có thể có nhiều RP mapping. Khi yêu cầu v1 **không khai báo `rp`**, InfluxDB chọn **default RP** của database logic:

```text
/write?db=telemetry                    --> (telemetry, default=raw) --> bucket RAW
/write?db=telemetry&rp=raw             --> (telemetry, raw)         --> bucket RAW
/write?db=telemetry&rp=hourly          --> (telemetry, hourly)      --> bucket HOURLY

/query?db=telemetry&q=SELECT...        --> (telemetry, default=raw) --> bucket RAW
/query?db=telemetry&rp=hourly&q=...    --> (telemetry, hourly)      --> bucket HOURLY
```

Cờ `--default` ở `influx v1 dbrp create` quy định RP đó là default của database. Thay default có thể khiến **mọi client không truyền `rp` đổi đích cùng lúc**. Trước khi đổi, kiểm kê các agent/dashboard và chạy thử cả yêu cầu có/không có `rp`.

### 3.2. DBRP không giải quyết những yêu cầu nào?

DBRP **không**:

- Cung cấp cú pháp quản trị v1 đầy đủ như `CREATE DATABASE`, `CREATE RETENTION POLICY` hoặc `CREATE CONTINUOUS QUERY` trên InfluxDB 2.x.
- Biến bucket thành một thư mục `<database>/<rp>` để copy file thủ công.
- Chuyển Flux sang InfluxQL hoặc ngược lại; hai ngôn ngữ vẫn có API và khả năng khác nhau.
- Di chuyển lịch sử dữ liệu, tạo downsampling, đảm bảo đúng schema hoặc xử lý duplicate points cho ứng dụng.
- Thay thế xác thực và quyền: token/v1-compatible credentials vẫn phải có **read/write permissions** trên bucket đích.

Điểm đặc biệt: InfluxQL trên endpoint v1-compatible của 2.x có một số giới hạn. Tài liệu InfluxData nêu `SELECT ... INTO` **không được hỗ trợ**; các lệnh quản trị database bằng InfluxQL cũng không được hỗ trợ, ngoại trừ một số lệnh `DELETE` và `DROP MEASUREMENT` được phép. Hãy chuyển quản trị bucket/retention sang CLI/API v2 và job downsampling sang Flux tasks hoặc pipeline phù hợp.

## 4. Virtual DBRP mapping và explicit DBRP mapping

### 4.1. Virtual DBRP mapping: suy từ tên bucket

Trong các bản InfluxDB 2.x OSS có tính năng này (được tài liệu hóa rõ ở **2.10**), khi một bucket chưa có explicit mapping, dịch vụ cung cấp **virtual DBRP mapping** dựa trên tên:

| Bucket name (v2) | DB v1 suy ra | RP v1 suy ra |
|---|---|---|
| `telegraf` | `telegraf` | `autogen` |
| `factory/raw` | `factory` | `raw` |
| `factory/hourly` | `factory` | `hourly` |
| `telemetry_raw_30d` | `telemetry_raw_30d` | `autogen` |

Nếu bucket name **có dấu `/`**, phần trước dấu slash là database, phần sau là RP. Nếu **không có slash**, DB bằng tên bucket và RP là `autogen`. Nếu database chưa có default RP, mapping phát sinh có thể được chọn làm default.

**Quan trọng:** trong 2.10, virtual mapping là **read-only**: không sửa hoặc xóa trực tiếp nó. Muốn thay định tuyến, tạo **explicit mapping** bằng CLI/API. Khi dùng nhiều phiên bản 2.x, kiểm tra version/tài liệu thực tế; đừng giả định mọi hệ 2.x có cùng hành vi tự động.

### 4.2. Explicit DBRP mapping: chủ động giữ tên DB/RP cũ

Nếu bucket là `telemetry_raw_30d` nhưng client v1 gửi `db=telemetry&rp=raw`, tên bucket **không tự tạo ra cặp đó**. Cần explicit mapping:

```text
(telemetry, raw)    ----> bucket ID A (telemetry_raw_30d)
(telemetry, hourly) ----> bucket ID B (telemetry_hourly_365d)
```

Chỉ dùng virtual mapping khi quy tắc tên bucket phù hợp với API cũ. Với tổ chức cần nhiều tên legacy khác nhau, tên bucket độc lập, hoặc muốn mặc định khác nhau, explicit mapping cho phép cấu hình có kiểm soát.

### 4.3. Ngộ nhận về `autogen`

Trong InfluxDB 1.x, `autogen` thường là RP mặc định. Trong 2.x, virtual mapping có thể dùng nhãn RP `autogen` cho bucket tên không chứa slash, **nhưng bucket đó vẫn có retention do 2.x cấu hình**. Không suy ra “autogen = lưu vô hạn” khi đang nói về DBRP 2.x.

## 5. Thực hành tạo DBRP bằng CLI InfluxDB OSS 2.x

**Giả định:** đang vận hành InfluxDB OSS 2.x trên `http://localhost:8086`, organization `factory-org`, đã đăng nhập/cấu hình `influx` CLI với token có quyền quản trị bucket và DBRP tương ứng. Ví dụ shell theo Bash; trên PowerShell, điều chỉnh biến môi trường và nối dòng, nhưng tên flags giữ nguyên.

### 5.1. Bước 1 — Tạo bucket thật, thiết lập retention

```bash
# InfluxDB 2.x OSS: tạo hai bucket. Cần CLI đã kết nối đúng host/org/token.
influx bucket create --org factory-org --name telemetry_raw_30d --retention 720h
influx bucket create --org factory-org --name telemetry_hourly_365d --retention 8760h

# Xem thông tin, đặc biệt bucket ID, organization và retention.
influx bucket list --org factory-org
```

**Lưu ý:** `720h` là **30 × 24 giờ**, còn `8760h` là **365 × 24 giờ**, dùng cho ví dụ. Thời gian giữ thật được xác định bằng retention của **bucket**. Khi dùng dữ liệu đến muộn, hãy chọn retention đủ dài cho replay/backfill và chính sách vận hành.

Ghi lại hai ID thật từ `influx bucket list`:

```text
BUCKET_RAW_ID    = <bucket ID của telemetry_raw_30d>
BUCKET_HOURLY_ID = <bucket ID của telemetry_hourly_365d>
```

Không đặt một chuỗi giả dạng ID cố định rồi chạy thẳng trên production. **Không dùng bucket name thay cho `--bucket-id`**.

### 5.2. Bước 2 — Xem mapping hiện có trước khi tạo

```bash
# Đọc trước để tránh ghi đè đường định tuyến của client cũ.
influx v1 dbrp list --org factory-org
influx v1 dbrp list --org factory-org --db telemetry
```

Kiểm tra có mapping `(telemetry,raw)` hoặc `(telemetry,hourly)` hay chưa; ghi lại bucket ID, default status và loại mapping. Nếu đang tồn tại mapping trỏ bucket khác, phải đánh giá tác động trước khi thay.

### 5.3. Bước 3 — Tạo explicit mappings

```bash
# Trên Bash, nhập ID thật vào các biến, không lưu token vào script.
BUCKET_RAW_ID="REPLACE_WITH_REAL_RAW_BUCKET_ID"
BUCKET_HOURLY_ID="REPLACE_WITH_REAL_HOURLY_BUCKET_ID"

# telemetry + raw -> bucket raw; đặt raw là RP mặc định.
influx v1 dbrp create \
  --org factory-org \
  --db telemetry \
  --rp raw \
  --bucket-id "$BUCKET_RAW_ID" \
  --default

# telemetry + hourly -> bucket rollup; không dùng --default.
influx v1 dbrp create \
  --org factory-org \
  --db telemetry \
  --rp hourly \
  --bucket-id "$BUCKET_HOURLY_ID"
```

Cờ `--default` chỉ nên đặt trên RP được chọn làm default. Một database logic nên có **một default RP rõ ràng**; nếu default thay đổi thì client không truyền `rp` sẽ chuyển hướng.

### 5.4. Bước 4 — Xác minh định tuyến bằng danh sách mapping

```bash
influx v1 dbrp list --org factory-org --db telemetry
influx v1 dbrp list --org factory-org --db telemetry --default
```

**Điều kiện PASS:** có hai tổ hợp `(telemetry,raw)` và `(telemetry,hourly)`, bucket IDs đúng, duy nhất `raw` là default. Nếu CLI phản hồi lỗi “not found”, “conflict” hoặc thiếu quyền, chưa thể coi setup hoàn tất.

**Không dùng `SHOW RETENTION POLICIES` thay cho `influx v1 dbrp list`** để quản trị mapping. Ở 2.x, CLI/API v2 là công cụ quản trị nguồn sự thật.

## 6. Tạo, đọc, cập nhật và xóa DBRP qua HTTP API v2

InfluxDB OSS 2.x có **API DBRP**:

| Thao tác | HTTP | API |
|---|---|---|
| Tạo explicit mapping | `POST` | `/api/v2/dbrps` |
| Xem danh sách mapping | `GET` | `/api/v2/dbrps?orgID=...` |
| Cập nhật explicit mapping | `PATCH` | `/api/v2/dbrps/{dbrpID}?orgID=...` |
| Xóa explicit mapping | `DELETE` | `/api/v2/dbrps/{dbrpID}?orgID=...` |

API cần `Authorization: Token <token>` với quyền phù hợp. Không để token thật trong repo, command log công khai hoặc URL query string.

### 6.1. Tạo mapping bằng POST

Body JSON đúng schema API có các key **`bucketID`**, **`database`**, **`retention_policy`**, **`orgID`** hoặc `org`, và **`default`**:

```json
{
  "bucketID": "REAL_RAW_BUCKET_ID",
  "database": "telemetry",
  "retention_policy": "raw",
  "orgID": "REAL_ORG_ID",
  "default": true
}
```

Ví dụ Bash dùng các biến có ID thật đã tra cứu:

```bash
# Chỉ thực hiện trên môi trường được phép quản trị và mapping chưa bị dùng trùng.
# INFLUX_TOKEN, ORG_ID và BUCKET_RAW_ID phải là giá trị hợp lệ.
curl --request POST "http://localhost:8086/api/v2/dbrps" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: application/json" \
  --data "{
    \"bucketID\": \"${BUCKET_RAW_ID}\",
    \"database\": \"telemetry\",
    \"retention_policy\": \"raw\",
    \"orgID\": \"${ORG_ID}\",
    \"default\": true
  }"
```

Tạo bằng CLI **hoặc** API là hai cách làm tương đương về mục tiêu; trong cùng bài lab không cần cố tạo cùng tổ hợp hai lần, vì lần sau có thể ghi đè mapping trước.

### 6.2. Đọc mapping bằng GET

```bash
curl --get "http://localhost:8086/api/v2/dbrps" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-urlencode "orgID=${ORG_ID}" \
  --data-urlencode "database=telemetry"
```

Dữ liệu trả về cung cấp ID mapping, database/RP, bucket ID và dấu default/virtual theo phiên bản. **Không trộn lẫn ID mapping và bucket ID**: chúng là hai tài nguyên khác nhau.

### 6.3. Update/delete: thao tác có tác động đến hệ thống đang chạy

```bash
# Chỉ là cú pháp tham khảo: thay DBRP_ID/ORG_ID bằng giá trị thật.
# Update một explicit mapping theo ID, không dùng với virtual mapping.
influx v1 dbrp update \
  --org factory-org \
  --id "$DBRP_ID" \
  --rp raw \
  --default

# Xóa explicit mapping theo ID (cần kiểm tra client đang sử dụng trước).
influx v1 dbrp delete \
  --org factory-org \
  --id "$DBRP_ID"
```

- **Virtual mappings là read-only**; không dùng `update/delete` trực tiếp. Tạo explicit mapping mới để override khi cần.
- Đổi default có thể làm client bỏ qua `rp` chuyển sang bucket khác.
- Xóa mapping **không tương đương xóa bucket hoặc xóa dữ liệu**, nhưng có thể khiến client legacy không định tuyến được hoặc rơi vào virtual mapping khác.
- Khi đổi bucket đích cho một tổ hợp DBRP, API/CLI có thể ghi đè mapping đang có. **Dữ liệu lịch sử không tự chuyển từ bucket cũ sang bucket mới.**
- Cần backup/snapshot phù hợp, ghi lại trạng thái mapping trước khi sửa và thực hiện readback sau mỗi thay đổi.

Đối với HTTP `PATCH/DELETE`, xem tài liệu đúng phiên bản trước khi tự động hóa; API có tham số orgID trong đường dẫn query và cần mapping ID, không phải bucket ID.

## 7. Kiểm thử ghi qua API v1-compatible trên InfluxDB 2.x

Sau khi tạo mapping, cần xác minh **đường đi thực tế**. Một mapping có mặt trong danh sách chưa chứng minh Telegraf có quyền ghi hoặc dữ liệu nằm đúng bucket.

### 7.1. Ghi một điểm vào RP raw

Sử dụng line protocol, measurement `sensor_temperature`, tags `site=hcm,device_id=s01`, field float `value_c=28.4`, timestamp Unix seconds:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
```

Timestamp trên tương ứng **2026-12-01T10:00:00Z**. Trong InfluxDB OSS 2.x dùng tham số `precision=s` nếu gửi seconds; nếu không chỉ định precision, mặc định thường là nanoseconds.

```bash
# InfluxDB OSS 2.x, v1-compatible write; mapping (telemetry,raw) đã tồn tại.
curl -i --request POST \
  "http://localhost:8086/write?db=telemetry&rp=raw&precision=s" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

Đường `/write` nhận **db + rp**, DBRP service giải `(telemetry,raw)` thành bucket ID. Nếu request thành công, thường nhận `204 No Content`. Tiếp theo phải **query đọc lại** và kiểm tra đúng bucket, time, tags và field. Một HTTP response thành công đơn độc chưa đủ chứng minh routing, timestamp precision hay retention.

### 7.2. Ghi không truyền rp: kiểm tra default

```bash
curl -i --request POST \
  "http://localhost:8086/write?db=telemetry&precision=s" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s02 value_c=28.9 1796119210'
```

Đường này phải trỏ **default RP raw** nếu mapping đã được đặt như mục 5. Nếu điểm đi vào bucket khác, có thể default đang khác kỳ vọng, tự động mapping tác động, hoặc client gửi nhầm database.

### 7.3. Ghi bằng native API v2 để so sánh

```bash
# Client v2-native ghi thẳng bucket, không cần DBRP.
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=telemetry_raw_30d&precision=s" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s03 value_c=29.2 1796119220'
```

Ở đây client chỉ định **bucket trực tiếp**. Nếu native v2 ghi/đọc được nhưng v1 `/write` lỗi, hãy kiểm tra **DBRP** và auth v1-compatible thay vì nghi ngờ ngay engine ghi dữ liệu.

> **Lưu ý về dữ liệu lịch sử:** mốc 2026-12-01 là ví dụ cố định; truy vấn `now() - 15m` ở ngày khác không thấy điểm. Nếu bucket retention 30 ngày mà thời điểm hiện tại đã quá 30 ngày tính từ event time, dữ liệu có thể hết hạn và readback thất bại vì retention, không phải mapping.

## 8. Kiểm thử truy vấn qua InfluxQL và Flux

### 8.1. Đọc bằng InfluxQL /query theo DBRP

```bash
# Dùng InfluxQL trên endpoint v1-compatible của InfluxDB OSS 2.x.
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "rp=raw" \
  --data-urlencode "q=SELECT \"value_c\" FROM \"sensor_temperature\" WHERE time >= '2026-12-01T09:59:00Z' AND time < '2026-12-01T10:02:00Z' ORDER BY time ASC"
```

Kết quả kỳ vọng có các điểm s01/s02/s03 nếu cả ba lần ghi ở mục 7 thành công, cùng dùng bucket và chưa quá retention. Query có thể trả JSON các series với `time` và `value_c`.

Truy vấn v1 không truyền `rp`:

```bash
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT COUNT(\"value_c\") FROM \"sensor_temperature\" WHERE time >= '2026-12-01T09:59:00Z' AND time < '2026-12-01T10:02:00Z'"
```

Nếu RP mặc định đúng là raw, query sẽ đọc bucket raw. Nếu muốn xem RP hourly, truyền `rp=hourly` và truy vấn **measurement đã thực sự được ghi ở bucket hourly**, ví dụ `sensor_temperature_1h`. DBRP không tự tạo dữ liệu rollup.

### 8.2. Đọc trực tiếp bằng Flux trên InfluxDB 2.x OSS

```flux
// Flux dùng bucket name; không cần ánh xạ DBRP.
from(bucket: "telemetry_raw_30d")
  |> range(
    start: 2026-12-01T09:59:00Z,
    stop: 2026-12-01T10:02:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c"
  )
  |> keep(columns: ["_time", "site", "device_id", "_value"])
```

Chạy pipeline bằng Flux UI hoặc `POST /api/v2/query?org=factory-org` với token đọc bucket. Một phép so sánh quan trọng là:

```text
InfluxQL qua /query: db=telemetry, rp=raw  --> mapping --> bucket telemetry_raw_30d
Flux qua /api/v2/query: from(bucket: "telemetry_raw_30d") --> bucket trực tiếp
```

Nếu Flux thấy điểm còn InfluxQL không thấy, hãy kiểm tra mapping/định tuyến, default RP, quyền và cú pháp InfluxQL. Nếu cả hai cùng không thấy, kiểm tra write result, timestamp, retention, measurement/field names và lỗi ingestion.

### 8.3. Lưu ý về response format và query engine

- InfluxQL thường trả dữ liệu theo **series/tags/time** trong JSON; Flux trả các bảng có `_measurement`, `_field`, `_time`, `_value`.
- Dashboard yêu cầu datasource/plugin phù hợp; không coi hai API query trả cùng schema JSON.
- `GROUP BY time(5m), "device_id"` trong InfluxQL phù hợp với series theo tags; Flux dùng `aggregateWindow()` và có group keys riêng.
- DBRP là công cụ **routing**, không giải quyết việc viết lại query InfluxQL sang Flux; còn InfluxDB **3 Core** có SQL/InfluxQL với mô hình quản trị khác và **không dùng DBRP v2 OSS** làm trung tâm tài nguyên.

## 9. Dùng DBRP với Telegraf và Grafana

### 9.1. Telegraf output v1: cần DBRP và auth phù hợp

Nếu chưa thể nâng cấp cấu hình Telegraf, plugin `outputs.influxdb` (v1) vẫn có thể ghi vào InfluxDB OSS 2.x qua `/write`. Ví dụ:

```toml
# Telegraf output v1, đích InfluxDB OSS 2.x
# Đã tạo DBRP (telemetry,raw) và quyền bucket tương ứng.
[[outputs.influxdb]]
  urls = ["http://influxdb2:8086"]
  database = "telemetry"
  retention_policy = "raw"
  skip_database_creation = true
  username = "telegraf-v1"
  password = "${INFLUX_V1_PASSWORD}"
```

**Giải thích:**

- `database` và `retention_policy` gửi DBRP key của client v1.
- `skip_database_creation = true` tránh agent cố gọi lệnh tạo database v1, vốn không phải cách tạo bucket trong 2.x.
- `username/password` ở đây là **v1-compatible authorization** được tạo trong InfluxDB 2.x OSS, không phải username/password đăng nhập Web UI 2.x.
- Nếu client hỗ trợ dùng token thay password, có thể dùng token với cơ chế tương thích được tài liệu hóa, nhưng vẫn phải kiểm tra quyền bucket và phương thức xác thực thực tế.
- URL `http://influxdb2:8086` áp dụng cho Telegraf chạy trong cùng Docker Compose network; chạy trên host phải dùng URL host đã publish.

Cách tạo v1-compatible auth bằng CLI (minh họa quyền):

```bash
influx v1 auth create \
  --org factory-org \
  --username telegraf-v1 \
  --write-bucket "$BUCKET_RAW_ID"
```

CLI sẽ yêu cầu/thiết lập password theo flow tương ứng. Chỉ cấp **write-bucket** cho agent nếu nó không cần đọc, không cấp quyền toàn bộ org cho mọi collector.

### 9.2. Telegraf output v2: không cần DBRP

Nếu nâng cấu hình Telegraf lên v2-native:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb2:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "telemetry_raw_30d"
```

Client v2 gửi thẳng vào bucket; thay đổi DBRP default **không tác động routing** của output v2. Dù vậy, vẫn phải kiểm tra retention, tags/fields, timestamp precision, độ trễ, retry và quyền của token.

**Chiến lược chuyển đổi:** có thể giữ v1-compatible cho agent chưa nâng, đồng thời đưa các agent mới dùng v2-native; chỉ khi không còn client v1 phụ thuộc mapping mới cân nhắc xóa nó.

### 9.3. Grafana dùng InfluxQL

Trong Grafana datasource InfluxDB **InfluxQL**, các trường Database, User/Password hoặc Token và HTTP URL phải phản ánh DBRP logic, chẳng hạn:

| Trường datasource | Giá trị minh họa |
|---|---|
| Query language | **InfluxQL** |
| URL | `http://influxdb2:8086` |
| Database | `telemetry` |
| Retention policy | `raw` (hoặc sử dụng default đúng như đã cấu hình) |
| Authentication | Token với quyền đọc bucket hoặc v1-compatible credentials |

Grafana truy vấn bằng InfluxQL qua `/query`; DBRP xác định bucket. Nếu datasource Grafana **Flux**, chọn organization/bucket/token native v2 và không cần DBRP. Các cấu hình Grafana có thể khác giữa phiên bản plugin, do đó cần kiểm tra bằng panel query thực chứ không chỉ lưu datasource thành công.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Phép kiểm tra cần làm |
|---|---|---|
| `database not found` hoặc không giải được RP | Chưa có DBRP phù hợp, sai tên database/RP hoặc default RP | `influx v1 dbrp list --db telemetry`, so chính xác chữ hoa/chữ thường |
| V1 `/write` lỗi nhưng native `/api/v2/write` chạy | Mapping hoặc xác thực v1-compatible sai | So `db/rp` với mapping, kiểm tra token/v1 auth |
| InfluxQL dashboard trống, Flux thấy dữ liệu | InfluxQL đang trỏ bucket khác | Gọi `/query` với `rp` rõ ràng và đối chiếu bucket ID |
| Bỏ `rp` thì dữ liệu “đổi kho” | Default RP bị thay | Liệt kê `--default` và mọi client không khai báo RP |
| Dashboard hiển thị dữ liệu cũ sau đổi mapping | Dữ liệu lịch sử không tự migrate | Query bucket cũ và mới bằng Flux, lập kế hoạch backfill |
| `401/403` | Token hết hiệu lực, không có quyền hoặc dùng password UI 2.x | Xem cơ chế auth, bucket permission và v1 auth |
| `400` khi ghi | Line protocol, kiểu field hoặc timestamp precision sai | Đọc error body, kiểm tra `precision=s/ms/ns` |
| Query `now() - 15m` trống | Dữ liệu có timestamp lịch sử hoặc đã quá retention | Query khoảng thời gian cố định và kiểm tra bucket retention |
| `CREATE DATABASE` từ client v1 lỗi | Lệnh quản trị InfluxQL không được hỗ trợ như 1.x | Dùng `influx bucket create` và `influx v1 dbrp create` |
| Virtual mapping không update/delete được | Virtual mappings read-only | Tạo explicit mapping để override |
| Xóa mapping xong v1 client ngừng ghi | Client thiếu đường định tuyến DBRP | Khôi phục explicit mapping theo cấu hình đã lưu; kiểm tra bucket vẫn tồn tại |
| Grafana `SELECT ... INTO` báo lỗi | Compatibility InfluxQL của 2.x không hỗ trợ `INTO` | Dùng Flux tasks/job để downsampling và ghi bucket rollup |

### 10.1. Quy trình điều tra trong 5 phút

Khi thấy đường v1 hỏng, hãy đi từ **nhận dạng request đến lưu trữ**:

1. Ghi lại endpoint `/query` hay `/write`, host, DB, RP, precision và thời gian query; không ghi lộ token.
2. Dùng `influx v1 dbrp list --db ...` tìm mapping; kiểm tra default RP nếu request bỏ `rp`.
3. So bucket ID trong mapping với bucket thật qua `influx bucket list`.
4. Thử một request native v2 với bucket thật và cùng token; phân biệt lỗi engine/quyền với lỗi mapping.
5. Truy vấn trực tiếp bucket bằng Flux với cùng cửa sổ thời gian; so lại InfluxQL tương đương.
6. Kiểm tra retention và lỗi time precision; data đến muộn có thể bị retention lọc.
7. Nếu phải sửa mapping, lập bản ghi trước/sau và thử lại cả các client có RP rõ ràng lẫn client bỏ RP.

## 11. Migration từ InfluxDB 1.x sang 2.x có nhiều retention policies

### 11.1. Tình huống thực tế

Một tổ chức đang ở InfluxDB 1.x:

- `db=telemetry, rp=raw`: dữ liệu thô cảm biến mỗi 10 giây.
- `db=telemetry, rp=hourly`: dữ liệu đã tổng hợp theo giờ.
- Telegraf v1 gửi raw; Grafana có dashboard InfluxQL đọc cả hai RP.
- Continuous Query 1.x làm rollup từ raw sang hourly.
- Yêu cầu nâng cấp InfluxDB 2.x mà vẫn giữ các agent và dashboard hiện tại trong giai đoạn chuyển đổi.

Cách tiếp cận có kiểm soát:

```mermaid
flowchart TD
    A["1.x: kiểm kê DB, RP, CQ, clients"] --> B["2.x: tạo org và buckets với retention đúng"]
    B --> C["Import lịch sử bằng quy trình migration"]
    C --> D["Tạo DBRP explicit theo bucket IDs"]
    D --> E["Cấp token/v1 auth phù hợp"]
    E --> F["Kiểm chứng write, query, Grafana/Telegraf"]
    F --> G["Chuyển CQ thành Flux task/pipeline"]
    G --> H["Cutover và giám sát drift dữ liệu"]
```

**Bước 1 — Kiểm kê hệ nguồn:** danh sách database, RP names, thời hạn retention, default RP, CQ, measurement, tags/fields, client credentials, dashboard query và luồng Telegraf.

**Bước 2 — Tạo đích:** organization/buckets 2.x; lập bảng ánh xạ DBRP và ID cụ thể; retention bucket phải phản ánh yêu cầu vận hành, **không được suy từ nhãn RP**.

**Bước 3 — Di chuyển dữ liệu thật:** dùng công cụ nâng cấp/export-import hoặc pipeline được tài liệu hóa. **Chỉ tạo mapping không chuyển các điểm từ 1.x.** Sau nhập, kiểm tra timestamp/precision và số điểm/tổng hợp theo khoảng.

**Bước 4 — Cấu hình compatibility:** tạo explicit mappings, default, auth và quyền, kiểm thử ghi/đọc theo các lệnh của bài.

**Bước 5 — Xử lý chức năng không tương thích:** CQ/InfluxQL `SELECT INTO` không tự hoạt động như v1; tạo Flux tasks hoặc hệ xử lý tương đương, thiết kế lại schema rollup và cơ chế xử lý dữ liệu đến muộn.

**Bước 6 — Cutover có kiểm soát:** chuyển từng nhóm Telegraf/Grafana, theo dõi lỗi write/query và freshness. Giữ kế hoạch phục hồi cấu hình client, mapping và backup phù hợp với yêu cầu.

### 11.2. Mỗi RP legacy tương ứng bucket riêng khi cần retention khác nhau

Ví dụ với hai RP có retention khác nhau:

```text
InfluxDB 1.x
  telemetry
    raw (30d)
    hourly (365d)

InfluxDB OSS 2.x
  factory-org
    telemetry_raw_30d      -> 30d bucket retention
    telemetry_hourly_365d   -> 365d bucket retention

DBRP mappings
  telemetry/raw    -> telemetry_raw_30d (default)
  telemetry/hourly -> telemetry_hourly_365d
```

Nếu đưa cả raw và hourly vào cùng một bucket, khó duy trì **hai thời hạn retention độc lập** theo RP, và query v1 có thể không còn phản ánh tập dữ liệu kỳ vọng. Thiết kế một bucket cho mỗi cặp DB/RP có retention khác nhau giúp quản trị rõ hơn; tài liệu nâng cấp từ InfluxDB 1.x cũng khuyến nghị cách đặt tên như `telegraf/autogen` để tương thích tự nhiên.

## 12. Thay mapping trong production và rollback an toàn

**Tình huống:** cần chuyển `(telemetry,raw)` từ bucket A sang bucket B trong khi agent v1 vẫn gửi dữ liệu.

Tác động cần dự báo:

- Client có `rp=raw` sẽ **bắt đầu ghi vào B** ngay khi routing đổi.
- Client không có `rp` cũng có thể đi B nếu `raw` là default.
- Query InfluxQL tương ứng bắt đầu **đọc B**, không còn thấy các điểm chỉ nằm ở A.
- Native v2 `bucket=A` tiếp tục truy cập A trực tiếp; DBRP không thay đổi đường v2-native.
- Đổi routing **không di chuyển dữ liệu**; nếu B trống, dashboard có thể trống hoặc chỉ thấy dữ liệu mới sau cutover.

Quy trình an toàn:

1. Ghi snapshot cấu hình mapping (database, RP, mapping ID, bucket ID, default) và phiên bản/organization.
2. Chuẩn bị bucket B và dữ liệu lịch sử cần giữ; chạy query Flux để so bucket A/B trên các khoảng dữ liệu chuẩn.
3. Kiểm tra bucket retention, quyền token/v1 auth và pipeline rollup ở B.
4. Thực hiện thay đổi trong thời điểm kiểm soát; tạm ngưng hoặc cô lập luồng ghi nếu nghiệp vụ yêu cầu ranh giới dữ liệu chính xác.
5. Gửi một điểm kiểm thử qua v1 `/write?db=telemetry&rp=raw`, đọc lại bằng InfluxQL và Flux trên bucket B.
6. Theo dõi sai khác số điểm, độ trễ, dashboard và error alerts; ghi lại kết quả cutover.
7. Nếu cần rollback, phục hồi mapping về **bucket ID A**, xác minh default và quyền; quyết định cách xử lý các điểm đã ghi ở B trước khi chuyển lại. **Rollback routing không tự nhập dữ liệu B về A.**

Khi một dashboard phản ánh số liệu kinh doanh, hãy có phương án đối soát với nguồn dữ liệu chuẩn. DBRP là lớp compatibility cho TSDB, **không** thay cho transaction nghiệp vụ hoặc cơ chế exactly-once.

## 13. An toàn, quyền và quản trị cấu hình DBRP

- **Đúng sản phẩm:** các lệnh này áp dụng cho **InfluxDB OSS 2.x**. InfluxDB 1.x quản trị database/RP trực tiếp; InfluxDB 3 Core dùng cơ chế database, retention và token riêng, dù có endpoint ghi tương thích v1/v2.
- **Giới hạn quyền:** token quản trị mapping chỉ dùng ở quy trình triển khai; agent Telegraf chỉ cần write vào bucket được cấp; Grafana chỉ cần read. Không cấp all-access cho tất cả agent.
- **Không dùng password UI 2.x để gọi /write hoặc /query v1-compatible:** cần API token hoặc v1-compatible credentials. Sử dụng HTTPS/TLS khi qua mạng.
- **Không để token trong URL:** dùng header `Authorization: Token ...` và biến môi trường hoặc secret store; URL query với `p=` có thể lộ trong logs/proxy/history.
- **Theo dõi cấu hình như mã nguồn:** lưu trong kho IaC **bảng mapping không chứa bí mật**, ID thật của bucket ở môi trường, default và người chịu trách nhiệm; so thực tế với desired state.
- **Không tự sửa xóa mapping theo heuristic tên:** mapping dựa bucket ID; thao tác create lặp cho cùng tổ hợp có thể thay đích.
- **Kiểm tra dữ liệu đến muộn:** retention theo timestamp của điểm, không theo thời gian vừa import. Backfill cũ hơn retention có thể không truy vấn được.
- **Giám sát:** HTTP write errors, query errors, token/auth failures, bucket size, số points và freshness, task downsampling, dashboard stale/no-data.

## 14. Bài tập thực hành có đáp án

### Bài tập 1 — Virtual mapping có đủ không?

Trong InfluxDB OSS 2.10, bạn tạo bucket tên `production/metrics`. Grafana cũ query `db=production&rp=metrics`.

**Câu hỏi:** Có nhất thiết phải tạo explicit DBRP không?

**Đáp án:** Nếu bucket chưa có explicit mapping và server đang cung cấp **virtual DBRP** tương ứng, có thể dùng `(production,metrics)` ngay. Tuy vậy phải xác minh bằng `influx v1 dbrp list` và query thực tế, cấp quyền đúng bucket. Virtual mapping không sửa trực tiếp được; khi muốn thay routing hoặc default theo nhu cầu, tạo explicit mapping.

### Bài tập 2 — Nhãn RP có thay retention không?

Bucket `metrics_raw` có retention **7 ngày**, DBRP `(telemetry,thirty_days)` trỏ đến bucket đó.

**Câu hỏi:** Điểm đo 20 ngày trước còn được giữ đến 30 ngày không?

**Đáp án:** **Không được bảo đảm.** Retention thật là **7 ngày ở bucket**, nhãn `thirty_days` không đổi chính sách. Cần kiểm tra retention bucket và quy tắc timestamp/độ trễ, không chỉ nhìn tên RP.

### Bài tập 3 — Xác định đường ghi

Có hai mapping:

```text
telemetry/raw    (default) -> bucket A
telemetry/hourly           -> bucket B
```

**Hỏi:** ba request dưới đây đi vào đâu?

1. `POST /write?db=telemetry` → **A**, vì default là raw.
2. `POST /write?db=telemetry&rp=hourly` → **B**.
3. `POST /api/v2/write?org=factory-org&bucket=telemetry_hourly_365d` → vào **bucket được chỉ định trực tiếp**; DBRP không được dùng.

### Bài tập 4 — Grafana trắng sau khi đổi mapping

Grafana InfluxQL query `db=telemetry&rp=raw`. Trước đây mapping trỏ A có dữ liệu 30 ngày. Quản trị viên tạo mapping mới cùng DBRP trỏ bucket B trống.

**Giải thích:** Một tổ hợp DBRP chỉ trỏ một bucket. Mapping mới có thể **ghi đè định tuyến**. Grafana nay đọc B và không nhìn thấy các điểm cũ ở A. Sửa bằng khôi phục routing A hoặc **migrate dữ liệu thực** A → B theo kế hoạch; chỉ thay mapping không sao chép dữ liệu. Kiểm tra cả token read.

### Bài tập 5 — Debug Telegraf output v1

Telegraf có:

```toml
[[outputs.influxdb]]
  urls = ["http://influxdb2:8086"]
  database = "telemetry"
  retention_policy = "raw"
  skip_database_creation = false
```

Server là InfluxDB OSS 2.x và đã có DBRP tương ứng. Vì sao vẫn có thể lỗi?

**Đáp án:** Plugin v1 có thể thử tạo database bằng lệnh quản trị InfluxQL trước khi ghi, nhưng 2.x không cung cấp khả năng quản trị giống v1. Cần cân nhắc `skip_database_creation=true`, cung cấp v1-compatible credentials hoặc token hợp lệ, kiểm tra permission bucket và thử một điểm readback.

### Bài tập 6 — Lập kế hoạch giữ hai tầng dữ liệu

Hệ thống có metrics CPU mỗi 10 giây, cần giữ raw 14 ngày và rollup 1 giờ 365 ngày, trong khi client cũ truy vấn `db=infra&rp=raw` hoặc `rp=hourly`.

**Đáp án đề xuất:**

1. Tạo bucket v2 `infra_raw_14d` retention 336h và `infra_hourly_365d` retention 8760h.
2. Tạo explicit DBRP `(infra,raw)` → raw, default; `(infra,hourly)` → hourly.
3. Thiết lập pipeline/task tổng hợp raw → hourly và cơ chế tính lại điểm đến muộn; **DBRP không tự tổng hợp**.
4. Cho collector ghi raw và dashboard đọc đúng RP; so số mẫu/AVG ở cửa sổ dữ liệu phù hợp.
5. Cấp quyền read/write tối thiểu và có snapshot mapping để rollback.

## 15. Checklist triển khai DBRP

- [ ] Xác định server là **InfluxDB OSS 2.x**, phiên bản và CLI tương thích.
- [ ] Kiểm kê DB/RP legacy, default RP, client v1 và dashboard InfluxQL.
- [ ] Tạo bucket **trước**, retention phù hợp, ghi lại bucket ID thật và organization.
- [ ] Kiểm tra **virtual mapping** hiện có; quyết định có cần explicit hay không.
- [ ] Tạo DBRP bằng `influx v1 dbrp create` hoặc `POST /api/v2/dbrps` với đúng DB, RP, bucket ID và default.
- [ ] `influx v1 dbrp list` xác nhận từng tổ hợp, bucket ID và default.
- [ ] Cấp auth/token với quyền đúng bucket; không dùng password UI 2.x thay token.
- [ ] Test `/write?db=...&rp=...` và trường hợp bỏ RP; verify timestamp precision.
- [ ] Test `/query?db=...&rp=...` rồi đối chiếu Flux `from(bucket: ...)`.
- [ ] Test Telegraf/Grafana thật và no-data/alert; không chỉ kiểm tra response HTTP.
- [ ] Giữ dữ liệu lịch sử bằng migration/backfill độc lập, thay thế CQ/SELECT INTO khi cần.
- [ ] Trước update/delete mapping, có ảnh chụp cấu hình và kế hoạch rollback dữ liệu mới.
- [ ] Giám sát retention, dữ liệu đến muộn, quyền token và những client chưa chuyển sang API v2.

## 16. Kết luận

DBRP mapping giải quyết một **lớp tương thích có giới hạn nhưng rất hữu ích**: cho phép quy ước `database + retention policy` và InfluxQL client của InfluxDB 1.x tiếp tục định tuyến đến **bucket** trong **InfluxDB OSS 2.x**. Nó kết nối hai mô hình tài nguyên, **không thay đổi retention thật, không tạo dữ liệu rollup, không sao chép dữ liệu và không chuyển toàn bộ lệnh quản trị 1.x sang 2.x**.

Khi cấu hình, hãy luôn đặt câu hỏi **DB/RP nào đang trỏ đến bucket ID nào, default RP là gì, retention thật của bucket bao lâu và client nào còn dùng đường v1**. Kiểm tra write/readback bằng cả InfluxQL và Flux để chứng minh routing đúng; quản lý sự thay đổi mapping như một thay đổi production có thể tác động ngay lập tức tới Telegraf, dashboard và cảnh báo.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS 2.x — *Database and retention policy mapping*: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/dbrp/
2. InfluxDB OSS 2.x — *Manage DBRP mappings*, virtual/explicit, API và CLI: https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/
3. InfluxDB OSS 2.x — *InfluxDB 1.x compatibility API*, auth và giới hạn InfluxQL: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/
4. InfluxDB OSS 2.x — *`/write` compatibility endpoint*: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/write/
5. InfluxDB OSS 2.x — *`/query` compatibility endpoint*: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/query/
6. InfluxDB OSS 2.x — *`influx v1 dbrp create`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/create/
7. InfluxDB OSS 2.x — *`influx v1 dbrp list`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/list/
8. InfluxDB OSS 2.x — *`influx v1 dbrp update`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/update/
9. InfluxDB OSS 2.x — *`influx v1 dbrp delete`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/delete/
10. InfluxDB OSS 2.x — *Manage v1-compatible authentication*: https://docs.influxdata.com/influxdb/v2/admin/security/v1-auth/
11. InfluxDB OSS 2.x — *Manually upgrade from 1.x*, create buckets and DBRP: https://docs.influxdata.com/influxdb/v2/upgrade/v1-to-v2/manual-upgrade/
12. InfluxDB OSS 2.x — *Use Grafana with InfluxDB OSS*: https://docs.influxdata.com/influxdb/v2/tools/grafana/
