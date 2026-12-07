# Nhận diện phiên bản, sản phẩm và bộ máy lưu trữ đang sử dụng

## Vì sao cần nhận diện đúng trước khi vận hành?

Một hệ thống thu thập CPU của máy chủ, nhiệt độ cảm biến hoặc sự kiện thiết bị có thể đều ghi dữ liệu bằng **InfluxDB Line Protocol**, nhưng cách tạo nơi lưu trữ, câu lệnh truy vấn, phương án sao lưu và giới hạn vận hành lại khác nhau theo sản phẩm. Kết luận “đang dùng InfluxDB 3” chưa đủ để biết dữ liệu nằm ở định dạng nào; kết luận “có lệnh `influx` trên máy” cũng chưa chứng minh phiên bản **máy chủ**.

Trong phạm vi hệ quản trị cơ sở dữ liệu chuỗi thời gian `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, hãy xác định **ba thông tin độc lập**:

1. **Phiên bản máy chủ**: dòng 1.x, 2.x hay 3.x, kèm bản phát hành cụ thể, ví dụ `2.10.1` hoặc `3.12.3`.
2. **Sản phẩm và hình thức triển khai**: OSS/Core, Enterprise, Cloud (TSM), Cloud Serverless, Cloud Dedicated, InfluxDB 3 Cloud hay InfluxDB Clustered; tự quản trị hay dịch vụ managed.
3. **Bộ máy lưu trữ thực tế**: TSM ở thế hệ 1/2; Parquet ở InfluxDB 3 Core; Parquet truyền thống hoặc bộ máy nâng cấp dùng file `.pt` ở InfluxDB 3 Enterprise, tùy **lịch sử cụm**.

Ba trục này chi phối việc chọn **InfluxQL, Flux hay SQL**, việc dùng **database/retention policy**, **bucket** hay **database/table**, cũng như cách kiểm tra độ bền dữ liệu, lưu giữ và khả năng tương thích Telegraf.

> **Mục tiêu sau bài học:** tự thu thập bằng chứng từ máy chủ hoặc giao diện quản trị, điền được bản ghi nhận diện một triển khai InfluxDB, chọn đúng họ tài liệu và tránh áp nhầm lệnh của thế hệ khác.

## 1. Phân biệt “thế hệ”, “sản phẩm”, “engine” và “client”

| Khái niệm | Câu hỏi cần trả lời | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| **Thế hệ/phiên bản server** | Mã chạy trên server là phiên bản nào? | `influxd` 1.x/2.x; `influxdb3` 3.x | Số phiên bản của CLI cài trên laptop không nhất thiết là server |
| **Sản phẩm** | Bản phân phối nào, ai vận hành? | InfluxDB 3 Core, 3 Enterprise, Cloud Serverless | Cùng “v3” không có nghĩa là cùng endpoint quản trị |
| **Storage engine** | Dữ liệu được tổ chức và ghi bền bằng cơ chế nào? | TSM; Parquet; engine nâng cấp `.pt` của Enterprise | Không đồng nhất engine với ngôn ngữ SQL/InfluxQL |
| **Query engine/API** | Truy vấn thực hiện qua giao thức, ngôn ngữ nào? | Flux, InfluxQL, SQL; HTTP, Arrow Flight | Có thể hỗ trợ một API tương thích mà vẫn dùng engine khác |
| **Client/agent** | Chương trình gửi/truy vấn dữ liệu dùng bản nào? | `influx` CLI, thư viện SDK, Telegraf | Phiên bản Telegraf/CLI không phải phiên bản InfluxDB server |

Ví dụ: Telegraf dùng `outputs.influxdb_v2` có thể gửi Line Protocol qua endpoint tương thích đến một dịch vụ chạy **engine InfluxDB 3**. Tên plugin “v2” phản ánh *giao diện ghi*, không xác nhận lớp lưu trữ phía sau.

### Bản đồ các dòng sản phẩm

| Sản phẩm/nhóm | Hình thức | Engine cần nhận diện | Ngôn ngữ truy vấn phù hợp |
|---|---|---|---|
| InfluxDB **1 OSS / 1 Enterprise** | Tự vận hành | **TSM**; có thể dùng TSI làm chỉ mục | **InfluxQL**; Flux chỉ ở bản/hình thức hỗ trợ và đã bật |
| InfluxDB **2 OSS** | Tự vận hành | **TSM**, kèm cơ chế chỉ mục chuỗi thời gian | **Flux**; InfluxQL qua đường tương thích và ánh xạ DBRP |
| InfluxDB **Cloud (TSM)** | Managed, nền tảng v2 | **TSM** | Flux và InfluxQL theo API được cung cấp |
| InfluxDB **3 Core** | Mã nguồn mở, một node | **Parquet** | **SQL**, InfluxQL |
| InfluxDB **3 Enterprise** | Tự vận hành, có thể nhiều node | **Parquet** ở cụm cũ chưa chuyển đổi; **engine nâng cấp `.pt`** ở cụm mới hoặc đã nâng cấp | **SQL**, InfluxQL |
| InfluxDB **3 Cloud** | Managed, single-tenant dựa trên 3 Enterprise | Nền tảng v3; cấu hình lưu trữ vật lý do dịch vụ quản lý | SQL, InfluxQL |
| InfluxDB **Cloud Serverless** | Managed, multi-tenant, engine v3 | Nền tảng v3; không suy ra định dạng file cụ thể từ API | SQL, InfluxQL; không dựa vào Flux cho ứng dụng mới |
| InfluxDB **Cloud Dedicated / Clustered** | Managed Dedicated / Kubernetes tự quản lý | Nền tảng v3; xác nhận chi tiết theo sản phẩm và cụm | SQL, InfluxQL |

**Lưu ý về tên gọi:** “InfluxDB Cloud” đơn thuần thường không đủ rõ. **Cloud (TSM)** là nhánh nền tảng v2, còn **Cloud Serverless**, **Cloud Dedicated** và **InfluxDB 3 Cloud** thuộc các sản phẩm v3 nhưng khác mô hình triển khai và API. “InfluxDB 3” cũng không đồng nghĩa mọi bản đều có cùng chức năng Enterprise.

## 2. Quy trình nhận diện từ bằng chứng mạnh nhất

Ưu tiên theo thứ tự: **phản hồi trực tiếp từ server đang phục vụ lưu lượng** → **thông tin phiên bản trên server/container** → **trang quản trị của đúng tổ chức/cụm** → **đặc điểm URL/port, file cấu hình, client**. Mọi thông tin cần gắn với **endpoint thực tế** mà ứng dụng và Telegraf đang sử dụng.

```mermaid
flowchart TD
    A["Endpoint InfluxDB đang dùng"] --> B{"Tự quản trị binary?"}
    B -->|"Có"| C["GET /ping; đọc x-influxdb-version và x-influxdb-build"]
    B -->|"Không"| D["Xem tên sản phẩm và 'powered by' trong cloud console"]
    C --> E{"Major version"}
    E -->|"1.x hoặc 2.x"| F["Kiểm tra TSM; xác nhận InfluxQL/Flux và cấu trúc dữ liệu"]
    E -->|"3.x Core"| G["Engine Parquet"]
    E -->|"3.x Enterprise"| H["Kiểm tra mode Parquet / upgraded .pt của cụm"]
    D --> I["Đối chiếu loại cloud, host, API và khả năng truy vấn"]
    F --> J["Ghi bản kiểm kê có nguồn chứng cứ"]
    G --> J
    H --> J
    I --> J
```

### Bước 1 — Kiểm tra HTTP response từ đúng máy chủ

Các lệnh sau là ví dụ **Bash** (Linux/macOS; trên PowerShell dùng `curl.exe` để tránh alias `curl`). Port chỉ là mặc định; thay bằng URL/port thật, bao gồm HTTPS và proxy nếu có.

```bash
# Đối với InfluxDB 1 hoặc 2, cổng self-hosted mặc định:
curl -sS -i http://127.0.0.1:8086/ping

# Đối với InfluxDB 3 Core hoặc Enterprise, cổng mặc định:
curl -sS -i http://127.0.0.1:8181/ping
```

Tìm các HTTP header **không phân biệt hoa thường**:

```http
HTTP/1.1 200 OK
x-influxdb-version: 3.12.3
x-influxdb-build: Core
```

Đây là **ví dụ minh họa**, không phải phản hồi từ một hệ thống đang chạy. Header trên xác định **server v3, sản phẩm Core**; với Core, tài liệu chính thức xác định storage engine là **Parquet**. Nếu `x-influxdb-build: Enterprise` thì mới biết sản phẩm Enterprise, **chưa biết chắc** engine Parquet hay `.pt`.

| Quan sát HTTP | Kết luận đáng tin cậy | Cần kiểm tra tiếp |
|---|---|---|
| `x-influxdb-version` bắt đầu bằng `1.` | Server họ 1.x | OSS hay Enterprise; tùy build |
| `x-influxdb-version` bắt đầu bằng `2.`, build `OSS` | InfluxDB 2 OSS | Cấu hình Flux/InfluxQL, bucket và DBRP |
| `x-influxdb-version` bắt đầu bằng `3.`, build `Core` | InfluxDB 3 Core | Các giới hạn và API của Core |
| `x-influxdb-version` bắt đầu bằng `3.`, build `Enterprise` | InfluxDB 3 Enterprise | **Mode storage thực tế** của cụm |
| `401`/`403`, thiếu header, phản hồi từ proxy | Chưa đủ kết luận | Quyền truy cập, gateway, endpoint, tài liệu sản phẩm |

**InfluxDB 3 Enterprise** yêu cầu xác thực khi gọi `GET /ping` theo cấu hình mặc định. Dùng token có quyền phù hợp, gửi trong header; không gắn token vào query string:

```bash
# Giả sử INFLUXDB_TOKEN đã được nạp an toàn trong môi trường shell:
curl -sS -i \
  -H "Authorization: Bearer $INFLUXDB_TOKEN" \
  http://127.0.0.1:8181/ping
```

Với InfluxDB 3, cần dùng **GET**; gọi `HEAD /ping` có thể trả `404` dù dịch vụ vẫn hoạt động. Với v1/v2, `/ping` thường cho thông tin qua header, không nhất thiết có response body hữu ích. Khi qua reverse proxy, header có thể bị lọc hoặc bạn đang chạm một gateway khác; phải đối chiếu với đường đi mạng của ứng dụng.

### Bước 2 — Dùng lệnh trên **máy thực sự chạy server**

```bash
# Trên host hoặc bên trong container chạy InfluxDB 1 / 2:
influxd version

# Trên host hoặc bên trong container chạy InfluxDB 3 Core / Enterprise:
influxdb3 --version

# Đặc thù InfluxDB Clustered:
influxctl version
influxctl cluster list
```

Lệnh `influxd version` xác nhận nhánh server 1/2; `influxdb3 --version` xác nhận binary v3 **trên host thực thi lệnh**. Nếu chỉ chạy CLI ở máy cá nhân để kết nối server ở nơi khác, kết quả có thể mô tả *client local*. Với container/Kubernetes, kiểm tra phiên bản binary **bên trong workload** và đối chiếu với `/ping` tại service mà ứng dụng đang gọi. Nhãn Docker image như `latest` là dấu hiệu yếu vì có thể đã bị thay đổi hoặc image chưa được triển khai.

Riêng **InfluxDB 2 OSS**, có thể lấy phiên bản từ health API:

```bash
curl -sS http://127.0.0.1:8086/health

# Nếu đã cài jq:
curl -sS http://127.0.0.1:8086/health | jq -r '.version'
```

Đầu ra chứa trường `version` của server, bên cạnh trạng thái health. Đừng nhầm một dịch vụ **healthy** với một dịch vụ đã đúng **phiên bản cần tích hợp**: chúng là hai kiểm tra khác nhau.

### Bước 3 — Nếu dùng InfluxDB Cloud, xác minh **tên gói sản phẩm**

Trong trang chủ tổ chức/cụm, tìm thông tin phiên bản và nhãn **“InfluxDB Cloud powered by”**:

- **“TSM Storage Engine Version 2”**: tổ chức thuộc **InfluxDB Cloud (TSM)**.
- **“InfluxDB Cloud Serverless”** theo sau bởi số phiên bản: tổ chức thuộc **Cloud Serverless**, dùng nền tảng v3.
- **InfluxDB 3 Cloud**: phiên bản cloud single-tenant của Enterprise, quản trị qua console của sản phẩm.
- **Cloud Dedicated** và **Clustered**: xác nhận từ trang quản trị cụm/`influxctl`, không coi chúng là Cloud Serverless.

Hostname là **tín hiệu ban đầu**, không phải bằng chứng duy nhất: `*.enterprise.influxdb.io` gợi ý InfluxDB 3 Cloud; `*.a.influxdb.io` gợi ý Cloud Dedicated; một số hostname `*.cloud2.influxdata.com` có thể thuộc Cloud (TSM) hoặc Cloud Serverless. Nếu chung miền `cloud2.influxdata.com`, luôn xác nhận lại bằng nhãn **powered by**. Managed cloud không nhất thiết cho phép xem binary hay file lưu trữ vật lý, vì vậy ghi rõ “engine do nhà cung cấp quản lý” nếu không có bằng chứng sâu hơn.

## 3. Đọc dấu hiệu engine: TSM, Parquet và engine nâng cấp của Enterprise

### 3.1. TSM: thế hệ InfluxDB 1 và 2

**Time-Structured Merge Tree (TSM)** là định dạng lưu trữ dữ liệu chuỗi thời gian trong InfluxDB 1 và 2 OSS. Khi ghi, dữ liệu đi qua **WAL (write-ahead log)**, **cache bộ nhớ**, được snapshot thành các file **`.tsm`**, rồi **compaction** gộp và tối ưu các file. Trong v1, dữ liệu chia theo **shard** và **retention policy**, mỗi shard có vùng WAL/TSM riêng. Đọc dữ liệu có thể cần hợp nhất phần mới còn trong cache với phần đã ghi bền trong TSM.

**TSI (Time Series Index)** là cơ chế **chỉ mục** chuỗi thời gian, giúp tra tìm measurement, tag và series ở quy mô lớn. TSI không phải tên thay thế của file **TSM**. Trên những triển khai v1, cơ chế index có thể là in-memory hoặc TSI tùy cấu hình; đừng mặc định thấy “TSI” nghĩa là không dùng TSM.

Sơ đồ khái niệm:

```text
Line Protocol -> WAL + cache -> snapshot -> .tsm -> compaction
                       \          ^
                        \------ truy vấn kết hợp dữ liệu mới và cũ
         TSI/in-memory index hỗ trợ tìm series và tag
```

Ở thế hệ này, câu hỏi vận hành thường là dung lượng WAL, shard duration, compaction, retention, cardinality của tag và chỉ mục series. Đây là nhóm tài liệu cần mở khi response cho biết server 1.x/2.x chạy TSM.

### 3.2. InfluxDB 3 Core: Parquet, Arrow và DataFusion

**InfluxDB 3 Core** sử dụng engine lưu trữ **Apache Parquet**; dữ liệu đi qua cơ chế ghi bền/buffer rồi được persist thành file Parquet trong object store hoặc hệ thống file được cấu hình. Phần xử lý truy vấn sử dụng **Apache Arrow/DataFusion**; **Arrow** là định dạng dữ liệu theo cột trong bộ nhớ, **DataFusion** là query engine, còn **Parquet** là định dạng file lưu trữ. Ba tên này **không thể hoán đổi** cho nhau.

Ở v3, cấu trúc phổ biến là **database → table → time, tags, fields**, và truy vấn chủ yếu dùng **SQL** hoặc **InfluxQL**. Core không tự chuyển sang engine `.pt` chỉ vì binary có version mới: tài liệu sản phẩm xác định Core vẫn dùng Parquet.

### 3.3. InfluxDB 3 Enterprise: phải kiểm tra trạng thái cụm

Đây là trường hợp dễ kết luận sai nhất. Từ **InfluxDB 3 Enterprise 3.11+**, **cụm mới** mặc định dùng **engine lưu trữ nâng cấp** (định dạng file `.pt`, thường được gọi theo cơ chế **Pacha Tree**). Nhưng **cụm được tạo từ 3.10 trở xuống** tiếp tục dùng engine Parquet sau khi nâng cấp binary, cho tới khi người vận hành **chủ động thực hiện chuyển đổi storage** bằng `--upgrade-pacha-tree`. Chế độ đã chọn được **lưu trong catalog**; chỉ nhìn số `3.12.x` hoặc các flag hiện tại là không đủ để xác định trạng thái dữ liệu.

| Tình huống | Engine đang dùng hoặc trạng thái |
|---|---|
| Core 3.x, bất kỳ bản phát hành hiện hành | **Parquet** |
| Enterprise, cụm mới tạo trên 3.11+ | **Engine nâng cấp `.pt`** theo mặc định |
| Enterprise, cụm tạo ở ≤3.10, chỉ nâng binary lên 3.11/3.12 | **Parquet** cho đến khi chạy chuyển đổi |
| Enterprise, cụm cũ đã bắt đầu `--upgrade-pacha-tree` | Có thể ở **hybrid mode**, đọc từ Parquet và `.pt` trong lúc chuyển đổi |
| Enterprise, chuyển đổi xong | **Engine nâng cấp `.pt`** |

Engine nâng cấp tổ chức dữ liệu theo **column family**, series key và timestamp; có cải tiến cho các truy vấn chọn lọc theo series, bảng rộng và sparse schema. Dữ liệu lâu dài không còn đồng nhất với file Parquet: định dạng gốc được nâng cấp là **`.pt`**, dù vẫn có khả năng **xuất dữ liệu đã compaction ra Parquet** phục vụ hệ thống bên ngoài.

**Cách kiểm chứng tại Enterprise** (đọc dữ liệu, không thực hiện nâng cấp):

1. Ghi lại **phiên bản server** bằng `GET /ping` và `x-influxdb-build: Enterprise`.
2. Kiểm tra **lịch sử tạo cụm**, trạng thái catalog và cấu hình triển khai trong hệ thống quản trị; không suy luận từ số version đơn lẻ.
3. Với quyền phù hợp, dùng các **system table** mà engine nâng cấp cung cấp, chẳng hạn `system.pt_ingest_files` hoặc `system.pt_ingest_wal`, để kiểm tra file/ingest. Khi có quá trình chuyển đổi, truy vấn `system.upgrade_parquet_node` và `system.upgrade_parquet` để xem tiến độ từng node/file.
4. Đối chiếu nhật ký khởi động và trạng thái nâng cấp; nếu thiếu quyền truy vấn, ghi “chưa xác minh engine cụ thể” thay vì mặc định Parquet hoặc `.pt`.

Ví dụ kiểm tra **read-only**, chỉ dành cho InfluxDB 3 Enterprise có quyền đọc hệ thống và hỗ trợ các bảng tương ứng:

```bash
# Lấy một mẫu thông tin file từ upgraded engine:
influxdb3 query --database _internal \
  "SELECT * FROM system.pt_ingest_files LIMIT 5"

# Chỉ dùng khi cụm đang/đã thực hiện migration từ Parquet:
influxdb3 query --database _internal \
  "SELECT * FROM system.upgrade_parquet_node"
```

Không dùng sự hiện diện của một tên bảng, việc bảng đang rỗng hoặc lỗi `permission denied` làm bằng chứng tuyệt đối về engine: phiên bản, quyền và vai trò node có thể ảnh hưởng kết quả. Không chạy `--upgrade-pacha-tree` chỉ để “thử”; đây là **thao tác thay đổi dữ liệu và catalog**, cần một quy trình nâng cấp riêng.

## 4. Sự khác biệt thể hiện ngay trong câu lệnh truy vấn

Giả sử một điểm đo CPU được gửi bằng Line Protocol (dòng ví dụ):

```text
cpu,host=web-01,env=prod usage_user=63.1 1735689600000000000
```

Ở đây **`cpu`** là measurement/table; **`host`** và **`env`** là **tag** mô tả chiều phân nhóm; **`usage_user`** là **field** giá trị số; số nguyên cuối dòng là **timestamp** Unix tính bằng nanosecond (trong ví dụ: 2025-01-01T00:00:00Z). Cùng một bản ghi logic có thể có cách truy vấn khác nhau theo thế hệ và sản phẩm.

### InfluxDB 1.x: InfluxQL và database/retention policy

```sql
SELECT MEAN("usage_user")
FROM "cpu"
WHERE time > now() - 1h
GROUP BY time(5m), "host"
```

Truy vấn thuộc **InfluxQL**, chạy trong ngữ cảnh **database/retention policy** thích hợp. Nếu dùng endpoint v1 HTTP `/query`, request cần đúng database (`db`), thông tin xác thực và câu lệnh `q`.

### InfluxDB 2 OSS: Flux và bucket

```flux
from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
      r._measurement == "cpu" and r._field == "usage_user")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

Flux thuộc mô hình dữ liệu `_measurement`, `_field`, `_value` và **bucket**. InfluxDB 2 OSS vẫn có thể sử dụng InfluxQL qua API tương thích **khi đã cấu hình đúng ánh xạ DBRP** (database + retention policy ↔ bucket). Việc hỗ trợ InfluxQL không biến server v2 thành v1.

### InfluxDB 3: SQL trên table

```sql
SELECT time, host, usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
```

Ví dụ gọi **HTTP API v3** của **Core/Enterprise** bằng SQL, trong môi trường Bash:

```bash
curl --get "http://127.0.0.1:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB_TOKEN" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT time, host, usage_user FROM cpu LIMIT 10"
```

Thay `metrics` và token bằng thông tin thực. SQL là ngôn ngữ chính ở v3, InfluxQL cũng được hỗ trợ. **Flux không được hỗ trợ chính thức ở các sản phẩm InfluxDB 3**: với Cloud Serverless, một số đường tương thích Flux có thể còn hoạt động nhưng không nên dùng làm giả định cho thiết kế mới. Ngược lại, Cloud Serverless **không cung cấp native v3 write API giống Core/Enterprise**; khi tích hợp phải xem tài liệu đúng sản phẩm, dù server dùng engine v3.

**Cảnh báo về nhận diện bằng truy vấn:** câu SQL `SELECT version()` trong InfluxDB 3 trả phiên bản **Apache DataFusion**, **không phải** số phiên bản sản phẩm InfluxDB. Không dùng nó thay cho `GET /ping` hoặc thông tin quản trị.

## 5. Thực hành chẩn đoán bốn tình huống

### Tình huống A: Monitoring máy chủ qua cổng 8086

Bạn nhận kết quả `x-influxdb-version: 2.10.1` và `x-influxdb-build: OSS` từ `GET /ping`, cùng `/health` trả `version` tương ứng.

- **Kết luận:** server InfluxDB 2 OSS; nền lưu trữ **TSM**; dùng **bucket**. Flux là lựa chọn trực tiếp; cần DBRP mapping nếu truy vấn InfluxQL tương thích.
- **Hành động tiếp theo:** kiểm tra tên bucket `metrics`, retention, token và cấu hình Telegraf; đừng viết SQL v3 vào API v2.

### Tình huống B: Doanh nghiệp chạy InfluxDB 3.12 Enterprise

Server trả `3.12.x` và build `Enterprise`. Nhật ký cho biết cụm được tạo bằng v3.10, mới chỉ thay binary.

- **Kết luận:** phiên bản phần mềm là 3.12, nhưng **engine vẫn có thể là Parquet** vì cập nhật binary không tự nâng cấp storage của cụm cũ.
- **Hành động tiếp theo:** xác nhận persisted storage mode/các bảng hệ thống và hồ sơ chuyển đổi; chỉ ghi “`.pt`” khi có bằng chứng. Quyết định nâng cấp engine là công việc vận hành riêng.

### Tình huống C: URL thuộc `cloud2.influxdata.com`

Địa chỉ ứng dụng chứa `cloud2.influxdata.com` nhưng chưa biết gói sản phẩm.

- **Kết luận:** **chưa đủ thông tin**. Có thể là Cloud (TSM) hoặc Cloud Serverless tùy tổ chức/khu vực.
- **Hành động tiếp theo:** mở trang chủ tổ chức, đọc **powered by**. Với nhãn “TSM Storage Engine Version 2”, sử dụng tài liệu Cloud (TSM); với nhãn “Cloud Serverless”, dùng tài liệu Cloud Serverless, SQL/InfluxQL và endpoint write tương thích v1/v2.

### Tình huống D: Developer chạy `influxdb3 --version` trên laptop

Lệnh in phiên bản 3.x, nhưng ứng dụng đang trỏ đến `https://db.example.internal` qua proxy.

- **Kết luận:** chỉ biết phiên bản CLI/binary **cục bộ**, chưa biết server phía sau proxy.
- **Hành động tiếp theo:** hỏi chính endpoint ứng dụng dùng, kiểm tra header và kết nối thực; không dựa vào phiên bản client để lựa chọn câu SQL, Flux hoặc giới hạn lưu trữ.

## 6. Phiếu kiểm kê cho vận hành và bàn giao

Với mỗi môi trường `dev`, `staging`, `prod`, lập một bản ghi:

| Trường | Ví dụ minh họa | Vì sao cần |
|---|---|---|
| Endpoint và môi trường | `https://influx-prod.example.internal`, prod | Chống nhầm giữa nhiều instance |
| Sản phẩm chính xác | `InfluxDB 3 Enterprise` | Xác định tính năng và tài liệu |
| Version server và ngày kiểm tra | `3.12.3`, `2026-12-07` | Hỗ trợ xử lý lỗi và lập kế hoạch cập nhật |
| Chứng cứ | `GET /ping`: version/build; URL hoặc ảnh console | Có thể tái kiểm tra |
| Storage thực tế | `upgraded .pt` / `Parquet` / `TSM` / **chưa xác minh** | Quyết định vận hành storage, backup và di trú |
| Ngôn ngữ/API | `SQL /api/v3/query_sql` | Tránh gọi sai endpoint |
| Mô hình dữ liệu | `database metrics, table cpu` | Đúng tên và phạm vi truy vấn |
| Ingest agent | `Telegraf → API tương thích v2` | Biết chính xác đường ghi đang dùng |
| Retention và trách nhiệm | Ví dụ 30 ngày; nhóm vận hành | Kiểm soát chi phí, dữ liệu hết hạn |

**Quy tắc hoàn thành nhận diện:** có bằng chứng về **server version**, **tên sản phẩm**, **loại engine phù hợp với sản phẩm và trạng thái cụm**, cùng **API/ngôn ngữ đã kiểm tra**. Nếu thiếu bằng chứng engine của cloud hoặc Enterprise, lưu trạng thái “chưa xác minh” và nêu rõ điểm thiếu; tuyệt đối không suy đoán từ hostname, port hay phiên bản CLI.

## 7. Những nhầm lẫn cần tránh

1. **“Mọi InfluxDB 3 đều lưu Parquet.”** Sai: **Core** lưu Parquet, còn **Enterprise 3.11+** có engine nâng cấp dùng `.pt`; cụm Enterprise cũ có thể vẫn ở Parquet.
2. **“Đã nâng Enterprise lên 3.12 là đã chuyển engine.”** Sai: trạng thái lưu trong catalog và việc chuyển đổi là hai việc riêng.
3. **“TSI là storage engine của v1/v2.”** Sai: TSI là **index**; TSM là định dạng dữ liệu.
4. **“Dùng Flux thì chắc chắn là v2.”** Sai: cần biết sản phẩm và cấu hình; v1 có thể hỗ trợ Flux khi bật, Cloud (TSM) hỗ trợ Flux; v3 không hỗ trợ chính thức.
5. **“Có API v2 nghĩa là engine v2.”** Sai: Cloud Serverless dùng engine v3 với các write endpoint tương thích v1/v2.
6. **“Port 8181/8086 là bằng chứng kết luận.”** Sai: đây là **mặc định self-hosted**, có thể bị cấu hình lại qua proxy, container hoặc cloud.
7. **“Phiên bản của `influx`, Telegraf hay `SELECT version()` là phiên bản InfluxDB server.”** Sai: đó có thể là phiên bản client, agent hoặc DataFusion.

## Tài liệu chính thức để kiểm tra theo phiên bản

Các trang sau thuộc InfluxData Documentation; khi vận hành hãy chọn đúng **sản phẩm** và **bản phát hành** thực tế vì engine và API tiếp tục phát triển:

1. [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/) — version/build header, CLI, URL cloud và cách phân biệt sản phẩm.
2. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — so sánh Core, Enterprise, Cloud và giới hạn API Cloud Serverless.
3. [InfluxDB OSS v2 storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) và [InfluxDB 1 TSM internals](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, TSM, shard, TSI.
4. [InfluxDB 3 Core storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/) — xác nhận Core luôn lưu Parquet.
5. [InfluxDB 3 Enterprise storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/) — upgraded engine `.pt`, mặc định cụm mới và quy tắc chuyển đổi cụm cũ.
6. [Query system data in InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — các bảng `system.pt_*` và tiến độ chuyển đổi.
7. [Use the InfluxDB 3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — ví dụ truy vấn SQL/InfluxQL qua API v3.

**Ghi nhớ:** nhận diện đúng InfluxDB là nhận diện **instance đang chạy**, **sản phẩm đang cấp dịch vụ** và **engine đang lưu dữ liệu**, rồi mới chọn API, câu truy vấn và quy trình vận hành cho metrics, cảm biến hoặc sự kiện.
