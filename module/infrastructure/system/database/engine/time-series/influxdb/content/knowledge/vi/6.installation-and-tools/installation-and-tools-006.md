# Phân biệt CLI `influx`, `influxd`, `influxdb3` và công cụ quản trị Cloud

> **Chương:** Cài đặt và công cụ  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — học cách tổ chức và truy vấn time series trong InfluxDB cho metrics, cảm biến, sự kiện; phân biệt tags, fields, timestamp, các thế hệ sản phẩm/ngôn ngữ truy vấn; thực hành ingest qua Telegraf, retention, cảnh báo và vận hành.

## 1. Vì sao chỉ nhớ tên “InfluxDB CLI” là chưa đủ?

Một kỹ sư cài InfluxDB trên máy thử nghiệm, gõ `influx query` theo hướng dẫn cho phiên bản 2.x nhưng terminal lại mở shell của phiên bản 1.x. Kỹ sư khác dùng `influxdb3 serve` với URL Cloud, tưởng sẽ khởi động máy chủ Cloud trên laptop. Một người quản trị Cloud Dedicated thử `influx bucket list` và nhận thông báo API không được hỗ trợ. Cả ba đều nhầm lẫn **công cụ** với **sản phẩm/phiên bản đích**.

**Bốn cái tên cần phân biệt:**

- **`influxd`**: daemon/chương trình **máy chủ** InfluxDB OSS 1.x và 2.x. Đảm nhiệm HTTP API, lưu trữ và thực thi query ở máy hoặc container đang chạy.
- **`influx`**: chương trình **máy khách** có **hai dòng CLI khác nhau**. InfluxDB 1.x có interactive shell InfluxQL; `influx` CLI 2.x cung cấp lệnh `config`, `bucket`, `auth`, `query`, `write`... dành cho 2.x và một số dịch vụ Cloud tương thích.
- **`influxdb3`**: CLI theo thế hệ **InfluxDB 3 Core/Enterprise**, có khả năng khởi chạy server bằng `serve` và tương tác với server bằng `create`, `show`, `write`, `query`. Dịch vụ **InfluxDB 3 Cloud** mới cũng có `influxdb3` kết nối từ xa, nhưng **không cho khách hàng chạy `serve`**.
- **Cloud management tools**: gồm **Admin UI**, `influxctl`, Management HTTP API, cùng những giao diện/CLI tùy từng dịch vụ Cloud. `influxctl` đặc biệt dùng cho **Cloud Dedicated và Clustered**; không nên thay bằng `influx` 2.x.

Đến cuối bài, bạn có thể chọn đúng binary, biết **lệnh nào khởi chạy server**, lệnh nào **tạo database/bucket**, lệnh nào **ghi và truy vấn**, hiểu **cơ chế xác thực** tương ứng, và biết phải dùng công cụ nào khi hạ tầng do InfluxData vận hành.

```mermaid
flowchart TD
    S["Ứng dụng / Telegraf / CLI / UI"] -->|HTTP / Flight / RPC| E{"Đang kết nối sản phẩm nào?"}
    E -->|OSS 1.x, OSS 2.x| D["influxd: daemon server"]
    E -->|3 Core / Enterprise tự vận hành| C["influxdb3 serve: server"]
    E -->|Cloud do InfluxData quản lý| H["Hosted endpoint: server đã vận hành"]
    A["influx 1.x shell / influx 2.x CLI"] -->|API đúng phiên bản| D
    B["influxdb3 query/write/admin"] -->|API v3| C
    B -->|API Cloud 3 được hỗ trợ| H
    M["Admin UI / influxctl / Cloud API"] -->|Cloud management| H
```

Chương trình cùng tên không đồng nghĩa với **cùng giao diện**, **cùng REST API**, **cùng ngôn ngữ query** hay **cùng quyền truy cập**.

## 2. Bảng quyết định nhanh: đang vận hành phiên bản nào?

| Sản phẩm đích | Ai chạy server? | Công cụ terminal thường dùng | Đơn vị lưu | Truy vấn phù hợp |
| --- | --- | --- | --- | --- |
| InfluxDB **1.x OSS** | Bạn chạy `influxd` | `influx` shell 1.x | Database + retention policy | **InfluxQL** |
| InfluxDB **2.x OSS** | Bạn chạy `influxd` | `influx` CLI 2.x | Organization + bucket | **Flux** là lựa chọn gốc; InfluxQL qua tương thích khi cấu hình |
| InfluxDB **3 Core** | Bạn chạy `influxdb3 serve` | `influxdb3` | Database + table | **SQL** / **InfluxQL**, không hỗ trợ Flux |
| InfluxDB **3 Enterprise** tự vận hành | Bạn vận hành các node theo tài liệu Enterprise | `influxdb3` và công cụ theo kiến trúc cluster | Database + table | **SQL** / **InfluxQL** |
| InfluxDB **Cloud (TSM)** | InfluxData | Cloud UI + `influx` CLI 2.x | Organization + bucket | Chủ yếu **Flux** |
| InfluxDB **Cloud Serverless** (engine 3) | InfluxData | Cloud UI + `influx` CLI để quản trị/ghi; client SQL/Flight, `influx3` cộng đồng để query | Organization + bucket | **SQL** / **InfluxQL**; `influx query` **không hỗ trợ** |
| InfluxDB **Cloud Dedicated** / **Clustered** | Dedicated do InfluxData, Clustered theo kiến trúc tự/được quản lý | **`influxctl`** + Admin UI/Management API | Database + table | **SQL** / **InfluxQL** |
| **InfluxDB 3 Cloud** (dịch vụ mới dùng engine Enterprise) | InfluxData | **`influxdb3`** kết nối từ xa + **Admin UI** | Database + table | **SQL** / **InfluxQL** |

**Tên “Cloud” không xác định duy nhất API.** Cloud (TSM), Cloud Serverless, Cloud Dedicated và sản phẩm InfluxDB 3 Cloud có tài liệu và phạm vi CLI khác nhau. Ngay cả trong InfluxDB 3, một tính năng CLI có trên Core/Enterprise không nhất thiết được cung cấp ở Cloud vì nhà cung cấp giữ quyền vận hành server.

**Trước khi chạy lệnh quản trị**, xác định **tên sản phẩm, phiên bản, endpoint, khả năng của token/quyền người dùng và ngôn ngữ query**. Nếu chỉ có URL Cloud, kiểm tra trang phiên bản của tài khoản và tài liệu đúng sản phẩm; đừng đoán thế hệ dựa vào số cổng hoặc từ “InfluxDB” trong logo.

## 3. `influxd`: process máy chủ của InfluxDB OSS 1.x và 2.x

### 3.1. Chức năng của daemon

Ở InfluxDB OSS 1.x và 2.x, `influxd` là **tiến trình server** nhận dữ liệu, quản lý storage, phục vụ truy vấn và HTTP API (thường trên `localhost:8086`). Nó là thành phần **chạy lâu dài**, thường dưới dạng service của hệ điều hành hoặc tiến trình trong Docker.

```text
Máy khách / Telegraf  --->  http://127.0.0.1:8086
                                  |
                                  v
                           influxd (server)
                                  |
                        storage + query engine
```

Chạy thử trực tiếp trên máy **đã cài InfluxDB OSS tương ứng**:

```bash
# Hiển thị các tùy chọn của server; không khởi động instance mới
influxd --help

# Khởi chạy server nếu chưa có service/container nào dùng port 8086
influxd
```

Bạn sẽ thấy tiến trình giữ terminal và ghi log. Khi quản lý bằng system service/container, cần kiểm tra log của **service/container đó**; không tạo thêm `influxd` dùng cùng data dir và cổng trong terminal khác. Trong InfluxDB 2.x, `influxd` còn có các subcommand phục vụ kiểm tra/backup/inspect tùy bản phát hành, nhưng phần lớn thao tác thông thường như liệt kê bucket, tạo token, query vẫn qua `influx` CLI hoặc HTTP API.

### 3.2. Cùng tên server, không đồng nghĩa cùng data model

| Thuộc tính | `influxd` 1.x OSS | `influxd` 2.x OSS |
| --- | --- | --- |
| Model lưu trữ | Database + retention policy; measurement, tags, fields | Organization + bucket; measurement, tags, fields |
| Công cụ query dòng lệnh quen thuộc | `influx` shell 1.x (InfluxQL) | `influx` CLI 2.x (Flux) |
| Xác thực phổ biến | Tài khoản người dùng v1 khi bật auth | Token và organization/bucket |
| HTTP lắng nghe thông thường | 8086 | 8086 |
| Chế độ quản lý dữ liệu | `SHOW DATABASES`, `CREATE DATABASE` trong InfluxQL (khi có quyền) | CLI `influx bucket`, `influx auth`, UI và API |

Với máy chủ 2.x, lệnh kiểm tra nhanh từ **máy khách 2.x**:

```bash
influx ping --host http://127.0.0.1:8086
```

`influx ping` kiểm tra health endpoint; nó **không xác nhận** token được cấp quyền trên một bucket nhất định. Khi health thông nhưng query thất bại, cần tiếp tục kiểm tra token/organization/bucket.

**Không dùng `influxdb3 serve` để khởi động InfluxDB 1.x/2.x**, cũng không dùng `influxd` như server cho Core/Enterprise 3.x. Cả hai có thể có InfluxQL hoặc endpoint tương thích, nhưng chúng là **engine khác nhau**.

## 4. `influx` trong 1.x: shell tương tác bằng InfluxQL

Ở InfluxDB 1.x OSS, chạy `influx` thường mở **REPL (interactive shell)** kết nối đến daemon `influxd`. Lệnh trong shell là **InfluxQL**, chẳng hạn `SHOW DATABASES`, `USE`, `SELECT`, `GROUP BY time()`.

```text
$ influx
> SHOW DATABASES
> USE building
> SHOW MEASUREMENTS
> SELECT "temperature_c" FROM "environment" WHERE time > now() - 15m LIMIT 5
> exit
```

Đây là **phiên làm việc bên trong shell**; dấu `>` là dấu nhắc, không nhập vào câu truy vấn. Khi chưa có database `building` hoặc measurement `environment`, truy vấn sẽ không có dữ liệu. Câu lệnh `USE` chỉ chọn database trong ngữ cảnh shell, không tạo database.

Để chạy một lệnh không cần vào chế độ tương tác:

```bash
influx -execute 'SHOW DATABASES'
```

Đặc điểm để nhận biết CLI 1.x: nếu chạy `influx` và thấy dấu nhắc tương tác chấp nhận `SHOW DATABASES` trực tiếp, bạn đang dùng **shell thế hệ 1.x**. Nó không đồng nghĩa có `influx bucket list` hoặc `influx query` của CLI 2.x.

**Lưu ý bảo mật:** ví dụ dùng cấu hình mặc định localhost để minh họa. Khi server bật xác thực, cung cấp thông tin đăng nhập phù hợp với hệ 1.x; tránh ghi username/password thật trong tài liệu hoặc lịch sử shell. InfluxQL không phải ngôn ngữ của CLI 2.x `influx query` và cũng không có các lệnh quản trị bucket 2.x.

## 5. `influx` trong 2.x: client quản lý tổ chức, bucket, token và Flux

Ở InfluxDB 2.x OSS, `influx` là **CLI dạng nhiều subcommand**. Nó có thể cài **riêng khỏi server** `influxd`, kể cả trên một máy khác chỉ có quyền truy cập HTTP. Công cụ này sử dụng **host URL, organization và API token**; token có thể được lấy từ flags, biến môi trường hoặc CLI configuration.

### 5.1. Nhận biết bản CLI qua help

```bash
influx --help
influx version
influx config list
```

Nếu thấy `config`, `bucket`, `auth`, `query`, `write`, `org`, `task`, đây là cách sử dụng CLI **2.x**; không gửi InfluxQL trực tiếp tới terminal sau khi chạy `influx` giống shell 1.x. Trên Windows, nơi có nhiều executable cùng tên trong `PATH`, kiểm tra vị trí binary bằng `Get-Command influx` (PowerShell); trên Linux/macOS dùng `command -v influx`. Chọn đúng gói CLI nếu máy còn lưu binary 1.x.

### 5.2. Kết nối tới instance 2.x

Ví dụ dùng Bash/Linux/macOS với máy chủ 2.x tại `http://127.0.0.1:8086`. Hệ thống đã có organization `ops`, token và bucket `metrics`:

```bash
# Token có sẵn trong biến môi trường INFLUX_TOKEN
influx config create \
  --config-name local-v2 \
  --host-url http://127.0.0.1:8086 \
  --org ops \
  --token "$INFLUX_TOKEN" \
  --active

# Kiểm tra profile và quyền đọc danh sách bucket
influx config list
influx bucket list
```

`influx config create` thường lưu URL/organization và token vào file cấu hình cục bộ của CLI; đây là **thông tin nhạy cảm**, cần kiểm soát quyền truy cập filesystem. Nếu không muốn lưu token lâu dài, có thể chỉ dùng biến môi trường `INFLUX_HOST`, `INFLUX_ORG`, `INFLUX_TOKEN` hoặc flags cho từng lệnh. Đừng nhúng token thật trong script được commit.

Truy vấn **Flux** với bucket `metrics`:

```bash
influx query \
  'from(bucket: "metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) => r._field == "usage_idle")
    |> last()'
```

`range(start: -15m)` chọn 15 phút gần đây; `_measurement` và `_field` là các cột đặc trưng của kết quả Flux. Nếu không có `cpu`/`usage_idle` trong bucket, query có thể trả tập rỗng dù CLI và auth vẫn đúng.

### 5.3. Phân biệt việc client và server cùng nằm trên một máy

```text
Terminal 1: influxd               # Server OSS 2.x
Terminal 2: influx bucket list     # Client 2.x gọi HTTP API
Terminal 2: influx query '...'     # Client gửi Flux, server xử lý
```

Với các gói Docker/server triển khai cụ thể, client `influx` không nhất thiết được cài trong cùng container với `influxd`. Khác biệt “không tìm thấy lệnh” có thể chỉ do **thiếu binary client** hoặc `PATH` sai, không phải server hỏng.

## 6. `influxdb3`: một binary vừa có lệnh server, vừa có lệnh client cho InfluxDB 3

InfluxDB 3 Core và Enterprise dùng họ CLI `influxdb3`. Tên này bao phủ **các lệnh khác vai trò**:

| Nhóm lệnh `influxdb3` | Chức năng | Có thay `influxd` không? |
| --- | --- | --- |
| `serve` | Chạy InfluxDB 3 Core/Enterprise server theo cấu hình | **Có**, trong hệ 3.x tự vận hành |
| `create` / `show` / `update` / `delete` | Quản trị database, table, token, tài nguyên hỗ trợ | Là **client** kết nối tới server |
| `write` | Ghi line protocol vào database | Là **client** |
| `query` | Đọc bằng SQL hoặc InfluxQL | Là **client** |
| `debug` / `test` và các subcommand khác | Chẩn đoán, thử tính năng phù hợp bản phát hành | Phụ thuộc khả năng server/CLI |

Điểm phân biệt quan trọng: **`influxdb3 query` là lệnh gọi API của server đang chạy, còn `influxdb3 serve` chính là lệnh chạy server**. Khi kết nối tới sản phẩm Cloud được quản lý, bạn có thể dùng một **tập con** lệnh client, nhưng không có quyền tự chạy server Cloud.

### 6.1. Chạy thử InfluxDB 3 Core tại máy cục bộ

Giả sử đã cài binary của **InfluxDB 3 Core**, và bạn có thư mục dữ liệu được phép ghi. Trong Bash trên Linux/macOS:

```bash
# Lệnh đọc help, không thay đổi dữ liệu
influxdb3 --help

# Chạy server phát triển, chỉ bind loopback trên máy đang sử dụng
influxdb3 serve \
  --node-id lab-node-01 \
  --object-store file \
  --data-dir ./influxdb3-data \
  --http-bind 127.0.0.1:8181
```

`--node-id` phân biệt node; `--object-store file` và `--data-dir` cấu hình nơi lưu dữ liệu. Cổng HTTP mặc định thường là **8181**. Chỉ bind loopback khi thử máy đơn lẻ; nhiều ví dụ mặc định bind `0.0.0.0`, cho phép host ngoài truy cập nếu firewall mở.

Ở bản Core hiện hành có chế độ **quick-start** chỉ cần gõ `influxdb3` mà không có `serve`; nó tự điền một số giá trị cho môi trường học tập. Nhưng để vận hành có thể tái lập, cần khai báo cấu hình `serve` phù hợp. Đừng mang cấu hình `influxd` 2.x sang `influxdb3 serve` vì flag/data directory và kiến trúc lưu trữ khác.

### 6.2. Tạo token và database trên Core

Trong **terminal khác** sau khi server đã khởi động:

```bash
# Lần đầu, tạo operator token; output chứa secret, hãy lưu an toàn
influxdb3 create token --admin

# Sau khi nạp secret đã tạo vào biến môi trường:
# INFLUXDB3_AUTH_TOKEN = token thực được quản lý bởi secret manager
influxdb3 create database lab_metrics
influxdb3 show databases
```

`influxdb3 create token --admin` ở lần đầu tạo **operator token** có toàn quyền. Token này khác token OAuth/organization kiểu 2.x; thông thường không dùng operator token cho ứng dụng thu thập dữ liệu hằng ngày. Sau khi có token, CLI có thể nhận `--token` hoặc `INFLUXDB3_AUTH_TOKEN`. Trên Core, tạo token đầu tiên **trước khi mở dịch vụ ra mạng ngoài** để tránh tài khoản lạ lấy quyền operator khi endpoint khởi tạo chưa được bảo vệ.

### 6.3. Ghi điểm và query thử bằng SQL

Giả sử `lab_metrics` đã tồn tại, token hợp lệ được đặt trong biến môi trường, server chạy trên localhost:

```bash
# Không cung cấp timestamp: server sẽ gán thời điểm nhận
influxdb3 write \
  --database lab_metrics \
  'room_temp,site=lab,room=A temperature_c=24.5'

# SQL là query language mặc định của CLI 3
influxdb3 query \
  --database lab_metrics \
  "SELECT time, site, room, temperature_c
   FROM room_temp
   WHERE time >= NOW() - INTERVAL '15 minutes'
   ORDER BY time DESC"
```

Point dùng line protocol có **measurement `room_temp`** (table), tags `site,room` và field `temperature_c`. Server gán timestamp lúc nhận ghi, phù hợp thí nghiệm ngắn; với cảm biến thực cần gửi **event timestamp** đúng precision để không làm lệch chuỗi thời gian khi mạng chậm.

Khi muốn dùng **InfluxQL** trên InfluxDB 3 Core:

```bash
influxdb3 query \
  --database lab_metrics \
  --language influxql \
  'SELECT temperature_c FROM room_temp WHERE time >= now() - 15m'
```

CLI 3 mặc định query bằng **SQL**, có thể chuyển sang **InfluxQL** với `--language influxql`. **Flux không được hỗ trợ trong InfluxDB 3 Core**. Đừng copy `influx query 'from(bucket: ...)'` của 2.x sang `influxdb3 query`; từ `bucket` của 2.x cũng không đồng nghĩa có thể dùng `--bucket` với CLI v3 (lệnh v3 dùng `--database`).

## 7. Quản trị Cloud: đúng UI, đúng API, đúng công cụ CLI

**Cloud không phải một sản phẩm duy nhất.** InfluxData có nhiều dòng dịch vụ với API và phương pháp quản lý khác nhau. Có thể dùng một tài khoản Cloud hoặc liên kết quản trị mà cơ sở dữ liệu phía sau là engine TSM hoặc InfluxDB 3; vì thế “tài khoản đăng nhập được” chưa đủ để quyết định dùng `influx`, `influxctl` hay `influxdb3`.

### 7.1. InfluxDB Cloud (TSM): `influx` CLI 2.x và giao diện Cloud

Với **InfluxDB Cloud (TSM)**, tài nguyên gồm **organization**, **bucket**, **API token**, task và dashboard. Giao diện Cloud, InfluxDB HTTP API và CLI `influx` 2.x có thể quản lý buckets/tokens theo quyền được cấp. Ngôn ngữ query đặc trưng là **Flux**.

Quy trình phù hợp:

1. Xác định **Cloud host URL** và organization trong tài khoản.
2. Tạo token có quyền trên tài nguyên liên quan; không mặc định dùng token toàn quyền cho Telegraf.
3. Tạo connection profile `influx config create --host-url ... --org ...` hoặc dùng environment variables.
4. Dùng `influx bucket list` kiểm tra quyền và `influx query` gửi Flux.

Một lệnh khi đã cấu hình profile Cloud (chỉ đọc danh sách bucket):

```bash
influx bucket list
```

Không chạy `influxd` tại laptop để “khởi động Cloud”: máy chủ Cloud (TSM) do InfluxData vận hành. CLI `influx` chỉ tương tác qua API; Cloud UI cũng là **client quản trị**, không phải daemon.

### 7.2. InfluxDB Cloud Serverless: engine 3 nhưng `influx query` của CLI 2.x không hoạt động

**Cloud Serverless** dùng engine InfluxDB 3 với giao diện tài nguyên **organization/bucket** và có nhiều API tương thích v1/v2 để ghi/quản trị. Theo tài liệu chính thức:

- `influx` CLI 2.x vẫn dùng để **quản trị buckets, tokens và ghi dữ liệu** trong phạm vi API được hỗ trợ.
- Lệnh **`influx query` không được hỗ trợ** vì nó gọi endpoint **`/api/v2/query` dùng Flux**, trong khi Cloud Serverless không hỗ trợ endpoint này cho truy vấn SQL/InfluxQL.
- Để **query**, dùng **SQL/InfluxQL qua Flight/Flight SQL** và client library InfluxDB 3; có thể dùng **`influx3` data CLI do cộng đồng duy trì** hoặc các công cụ Flight thích hợp.
- Cloud Serverless còn hỗ trợ InfluxQL qua một số endpoint v1 compatibility; không vì vậy mà coi toàn bộ API v1 hay v2 tương thích hoàn toàn.

```text
Cloud Serverless:
  influx bucket list                  -> quản trị có hỗ trợ
  influx write ...                    -> ghi qua API tương thích có hỗ trợ
  influx query 'from(bucket: ...)'    -> KHÔNG hỗ trợ
  InfluxDB 3 client/Flight SQL        -> query SQL hoặc InfluxQL
  influx3 data CLI (cộng đồng)        -> query / write theo khả năng công cụ
```

**`influx3` và `influxdb3` là hai tên khác nhau.** `influx3` là CLI dữ liệu cộng đồng được tài liệu Cloud Serverless nhắc tới; `influxdb3` là CLI chính thức của các sản phẩm InfluxDB 3 Core/Enterprise và được dùng ở dịch vụ **InfluxDB 3 Cloud** mới. Không suy luận rằng cài `influxdb3` sẽ thay thế toàn bộ API của Cloud Serverless.

Để biết tài khoản thuộc Cloud (TSM) hay Cloud Serverless, kiểm tra thông tin phiên bản/storage engine tại giao diện tổ chức. Tên miền đăng nhập hoặc tên gói giá cả không đủ để xác định chính xác backend đang dùng.

### 7.3. InfluxDB Cloud Dedicated và InfluxDB Clustered: `influxctl`

**Cloud Dedicated** cung cấp một cluster InfluxDB 3 dành riêng cho workload khách hàng. Công cụ CLI được tài liệu khuyến nghị là **`influxctl`**, với các nhóm lệnh:

| Nhóm `influxctl` | Mục đích |
| --- | --- |
| `auth` | Đăng nhập/đăng xuất; dùng cơ chế xác thực theo profile/nhà cung cấp |
| `cluster` | Xem thông tin cluster |
| `database` | Quản lý databases, retention và các thuộc tính được cho phép |
| `token` | Quản lý database tokens để đọc/ghi dữ liệu |
| `management` | Quản lý management tokens |
| `user` | Quản lý người dùng và quyền trên cluster |
| `write` / `query` | Ghi line protocol và chạy SQL/InfluxQL cho dữ liệu |

Kiểm tra đúng phiên bản CLI và profile:

```bash
influxctl version
influxctl --help
influxctl database --help
influxctl query --help
```

Ví dụ query trong **Cloud Dedicated** khi đã cấu hình connection profile và có database token:

```bash
influxctl query \
  --database building \
  --token "$INFLUX_TOKEN" \
  "SELECT room, AVG(temperature_c) AS avg_temp
   FROM sensor_env
   WHERE time >= NOW() - INTERVAL '15 minutes'
   GROUP BY room"
```

`influxctl query` chủ yếu hữu ích cho kiểm tra, debug, khám phá dữ liệu; với hệ thống ứng dụng lâu dài nên chọn client/driver thích hợp. Các quyền **management** cho tạo cluster/database/tokens khác với **database token** chỉ đọc/ghi dữ liệu. Không gắn token toàn quyền quản trị vào ứng dụng Telegraf hoặc Grafana.

**Không dùng `influx` CLI 2.x với Cloud Dedicated** chỉ vì một số lệnh có vẻ chạy được: tài liệu InfluxData nêu đây là cách kết nối **không được hỗ trợ**. Dòng sản phẩm **InfluxDB Clustered** cũng sử dụng `influxctl`, nhưng cấu hình profile và cách triển khai cluster có thể khác Cloud Dedicated; phải theo tài liệu Clustered của bản đang vận hành.

**Giao diện quản trị Cloud Dedicated:** vào **https://console.influxdata.com**, dùng **Admin UI** để quản lý cluster, databases, tables, database/management tokens, users và quan sát hoạt động. Trang tài liệu chính thức nhấn mạnh **không dùng InfluxDB 3 Explorer** (UI độc lập của Core/Enterprise) để quản trị Cloud Dedicated. Với nhu cầu tự động hóa, sử dụng `influxctl` hoặc **Management HTTP API** của dịch vụ.

### 7.4. InfluxDB 3 Cloud mới: `influxdb3` ở chế độ kết nối instance từ xa

**InfluxDB 3 Cloud** là dịch vụ Cloud mới dựa trên engine Enterprise; nó **khác** với các tên sản phẩm `Cloud Serverless` và `Cloud Dedicated` nói ở trên. Nhà cung cấp chạy server, người dùng quản lý **instance** bằng **InfluxDB 3 Cloud Admin UI** hoặc subset của CLI **`influxdb3`**.

Để kết nối từ terminal (Linux/macOS; với PowerShell xem bên dưới):

```bash
# Dùng URL của INSTANCE trong Admin UI, không phải URL trang đăng nhập
export INFLUXDB3_HOST_URL="https://instance-id.enterprise.influxdb.io"

# Khi đăng nhập tương tác, không cấu hình INFLUXDB3_AUTH_TOKEN
influxdb3 auth login --oauth

# Xác minh thông tin instance được phép xem
influxdb3 show databases
```

Lệnh `influxdb3 auth login --oauth` mở luồng đăng nhập **device code**, lưu credential phiên tương tác theo cơ chế CLI. Với workload không tương tác, ứng dụng dùng database/resource token có quyền giới hạn, truyền qua `INFLUXDB3_AUTH_TOKEN` hoặc `--token`. Khi đăng nhập OAuth tương tác, **không đặt `INFLUXDB3_AUTH_TOKEN`**, vì CLI sẽ ưu tiên token có sẵn và có thể bỏ qua phiên đăng nhập tương tác.

Trên **Windows PowerShell**, đặt host như sau:

```powershell
$env:INFLUXDB3_HOST_URL = "https://instance-id.enterprise.influxdb.io"
influxdb3 auth login --oauth
influxdb3 show databases
```

Giá trị `https://instance-id.enterprise.influxdb.io` chỉ là **ví dụ**, cần sao chép *Instance URL* thật từ trang Overview trong Admin UI. **`https://console.influxdata.com` là trang quản trị tài khoản**, không phải endpoint SQL/write của instance; dùng nó làm `INFLUXDB3_HOST_URL` sẽ dẫn đến lỗi xác thực/kết nối.

**Lưu ý phạm vi CLI trong Cloud 3:** `influxdb3 serve`, dừng/xóa node và những lệnh quản lý nội bộ server **không được cung cấp** cho người dùng Cloud; một số lệnh khác của Enterprise cũng có thể không được hỗ trợ. CLI Cloud liệt kê các subcommand dùng được theo trang reference sản phẩm. Quản lý người dùng/role bằng **Admin UI**. Không chạy lệnh thao tác node của self-hosted Enterprise với instance Cloud.

### 7.5. Lược đồ tách control plane và data plane

```mermaid
flowchart LR
    A["Admin UI: console.influxdata.com"] --> M["Control plane: người dùng, tokens, databases"]
    B["influxctl (Dedicated) / CLI quản trị được hỗ trợ"] --> M
    C["Telegraf / SDK / influxdb3 query/write"] --> D["Data plane: instance hoặc cluster endpoint"]
    M -->|"Quản lý quyền & tài nguyên"| D
    D --> E["Dữ liệu metrics, sensor và event"]
```

**Control plane** tập trung quản trị tài khoản, quyền truy cập, database và cluster. **Data plane** nhận line protocol, thực hiện query/Flight và lưu các point. Hai endpoint đôi khi cùng hostname trong một loại sản phẩm nhưng với Cloud Dedicated/InfluxDB 3 Cloud có thể tách rõ. Khi nhận HTTP 401/403, hãy kiểm tra **đúng host, đúng loại token và đúng phạm vi quyền**, không chỉ “token có ký tự giống nhau”.

## 8. Một tác vụ, mỗi đời CLI một cách viết

Giả sử yêu cầu: “Tạo nơi lưu metrics phòng máy, gửi point `temperature_c` từ Telegraf, sau đó xem dữ liệu 15 phút gần nhất”. Bảng này chỉ cho biết **cách tiếp cận**, không phải một danh sách lệnh có thể chạy liên tiếp trên cùng backend.

| Công việc | 1.x OSS | 2.x OSS | 3 Core | Cloud Dedicated | InfluxDB 3 Cloud |
| --- | --- | --- | --- | --- | --- |
| Khởi động server cục bộ | `influxd` | `influxd` | `influxdb3 serve` | Đã do Cloud vận hành | Đã do Cloud vận hành |
| Tạo nơi lưu | InfluxQL `CREATE DATABASE` | `influx bucket create` | `influxdb3 create database` | `influxctl database create` hoặc Admin UI | `influxdb3 create database` hoặc Admin UI (nếu được cấp quyền) |
| Tạo/quản lý quyền | User/auth 1.x | `influx auth`, UI | `influxdb3 create token` | `influxctl token`, Management API, UI | `influxdb3 create token` được hỗ trợ, UI |
| Kiểm tra schema/tài nguyên | `SHOW MEASUREMENTS` | `influx bucket list` + Flux metadata | `influxdb3 show databases` + SQL | `influxctl database` và Admin UI | `influxdb3 show databases`, Admin UI |
| Ghi point | `influx` shell/HTTP/Telegraf | `influx write`/HTTP/Telegraf | `influxdb3 write`/HTTP/Telegraf | `influxctl write`/SDK/Telegraf | `influxdb3 write`/SDK |
| Query | InfluxQL shell | `influx query` (Flux) | `influxdb3 query` (SQL/InfluxQL) | `influxctl query` (SQL/InfluxQL) | `influxdb3 query` (SQL/InfluxQL) |

Riêng **Cloud Serverless**, dùng `influx` để quản trị/ghi qua API tương thích nhưng **không dùng `influx query`**. Muốn query cần SQL/InfluxQL bằng công cụ Flight/InfluxDB 3 client hoặc `influx3` data CLI cộng đồng. Đây là một ngoại lệ quan trọng khi phân biệt công cụ theo **sản phẩm**, thay vì theo số major của storage engine.

## 9. CLI quản trị và Telegraf phục vụ hai nhiệm vụ khác nhau

**CLI** thường được người vận hành dùng để chuẩn bị database/bucket/token, query kiểm chứng, điều tra lỗi và thay đổi tài nguyên. **Telegraf** là một **agent thu thập metrics liên tục**; Telegraf không thay thế server, không thể tạo database/token bằng cách “chỉ trỏ output vào URL” trong mọi phiên bản.

### Cấu hình nguồn CPU chung

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
```

Khi chạy Telegraf, input này tạo measurement `cpu` và fields như `usage_idle`. Để đẩy dữ liệu, bổ sung **đúng một khối output phù hợp sản phẩm** dưới đây.

**InfluxDB 1.x OSS:**

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "lab_metrics"
```

Cần database và nếu bật auth phải cấu hình username/password theo môi trường. Đây là ví dụ thử cục bộ, không khuyên dùng server 1.x không xác thực trên mạng công khai.

**InfluxDB 2.x OSS:**

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "ops"
  bucket = "lab_metrics"
  token = "${INFLUX_TOKEN}"
```

Khối output này yêu cầu **bucket**, **organization** và token ghi được. `lab_metrics` là **bucket** ở 2.x.

**InfluxDB 3 Core/Enterprise (Telegraf >= 1.38):**

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  database = "lab_metrics"
  token = "${INFLUX_TOKEN}"
```

Output `influxdb_v3` sử dụng **native HTTP write API** của InfluxDB 3 và yêu cầu **Telegraf 1.38 trở lên**. Với Telegraf cũ hơn, InfluxDB 3 Core còn có **API ghi tương thích v2**: có thể dùng `outputs.influxdb_v2` với `organization=""` và `bucket` đặt bằng **database name** của InfluxDB 3, miễn là đúng khả năng và quyền của server. Cách tương thích API không làm InfluxDB 3 xử lý ghi đè hoặc query giống hệt bản 2.x.

Thử thu thập trên máy đã cài Telegraf:

```bash
# Chỉ thử input, chủ yếu in metrics; không khẳng định đã ghi vào database
telegraf --config telegraf.conf --test

# Khởi chạy collector thực sự; cần theo dõi log output
telegraf --config telegraf.conf
```

Nếu `--test` có CPU mà `influxdb3 query` không có dữ liệu, lần theo **input → output → HTTP API/token → database → time range → field**. Lỗi thường nằm ở token không có quyền ghi, sai địa chỉ Cloud/localhost, nhầm `bucket` với `database` hoặc số liệu chưa được flush. Không sửa query khi dữ liệu chưa hề đến server.

## 10. Cách chẩn đoán khi “CLI không hoạt động”

Khi gặp lỗi, trước hết thu thập **bốn thông tin**: binary đang chạy, URL thực sự trỏ tới, API/query language đang dùng, loại token/quyền. Đừng chuyển ngay sang xóa database hoặc cài lại server.

### 10.1. Bước A: xác nhận binary trên máy

Trên Linux/macOS:

```bash
command -v influx
command -v influxd
command -v influxdb3
command -v influxctl

influx --help
influxdb3 --help
```

Trên Windows PowerShell:

```powershell
Get-Command influx, influxd, influxdb3, influxctl -ErrorAction SilentlyContinue |
  Select-Object Name, Source

# Chạy help cho executable thực sự được PATH lựa chọn
influx --help
influxdb3 --help
```

Nếu `Get-Command influx` hoặc `command -v influx` trỏ đến binary 1.x, bạn sẽ không có nhóm lệnh 2.x tương ứng. Có thể cài nhiều binary trên cùng máy nhưng phải biết **path cụ thể** của từng bản; tránh thay `PATH` bừa bãi rồi phá script đang hoạt động.

### 10.2. Bước B: kiểm tra địa chỉ server và cổng

| Trường hợp | Dấu hiệu sai thường gặp | Cần kiểm tra |
| --- | --- | --- |
| OSS 1.x/2.x | Connection refused `127.0.0.1:8086` | `influxd` hoặc container/service 2.x có chạy, port mapping đúng không? |
| InfluxDB 3 Core | CLI tự trỏ tới `127.0.0.1:8181` dù server ở host khác | Đặt `--host` hoặc `INFLUXDB3_HOST_URL` đúng endpoint |
| InfluxDB 3 Cloud | `INFLUXDB3_HOST_URL=https://console.influxdata.com` | Sai **Admin UI URL**; dùng **Instance URL** |
| Cloud Dedicated | `influxctl` không có profile/host/cluster | Cấu hình kết nối cluster và đăng nhập bằng quy trình `influxctl` |
| Telegraf trong Docker | `localhost` từ container không trỏ về máy host | Dùng service name/network Docker hoặc hostname mà container truy cập được |

Trên server 2.x, `influx ping --host ...` giúp thử health. Trên server 3.x, `influxdb3 show databases --host ...` giúp xác minh **kết nối và quyền đọc metadata** khi có token, nhưng nếu quyền thiếu thì lệnh này có thể lỗi ngay cả khi server vẫn chạy. Cần đọc thông điệp lỗi thay vì chỉ xem kết quả có/không.

### 10.3. Bước C: đối chiếu API và ngôn ngữ truy vấn

| Yêu cầu | API/ngôn ngữ thường dùng | Lỗi khi ghép nhầm |
| --- | --- | --- |
| Query InfluxDB 1.x | InfluxQL với `/query`, `influx` shell 1.x | Đưa Flux `from(bucket:...)` tới parser InfluxQL |
| Query InfluxDB 2.x | Flux với `/api/v2/query`, `influx query` | Gửi SQL `SELECT ...` vào `influx query` rồi nghĩ đó là SQL |
| Query InfluxDB 3 Core | SQL qua `/api/v3/query_sql` hoặc `influxdb3 query`; InfluxQL được hỗ trợ riêng | Dùng `influx query` và yêu cầu Flux 2.x trên engine 3 |
| Query Cloud Serverless | SQL/InfluxQL qua Flight/Flight SQL, InfluxQL v1 compatible khi phù hợp | Gọi `/api/v2/query`: không được hỗ trợ |
| Query Cloud Dedicated | `influxctl query`, InfluxDB 3 client/Flight SQL | Dùng `influx` 2.x ngoài phạm vi được hỗ trợ |
| Query InfluxDB 3 Cloud | `influxdb3 query` trên Instance URL | Gọi lệnh `serve` của self-hosted hoặc trỏ vào Admin UI |

Điểm quan trọng: **API ghi tương thích v1/v2 không có nghĩa API truy vấn Flux cũng được hỗ trợ**. Ví dụ InfluxDB 3 Core có những endpoint ghi tương thích với Telegraf đời cũ, nhưng không trở thành một InfluxDB 2.x server đầy đủ cho mọi lệnh `influx`.

### 10.4. Bước D: kiểm tra token và dữ liệu

**401** thường phản ánh thiếu/không hợp lệ credential; **403** thường liên quan đến quyền; **404** có thể là sai endpoint, sai đường dẫn hoặc tài nguyên không tồn tại. Một số dịch vụ có response riêng nên luôn đọc **HTTP body**, log CLI và tài liệu đúng sản phẩm. Không suy luận mọi mã lỗi đều có nguyên nhân duy nhất.

Trong điều tra metrics, thực hiện lần lượt:

1. **Có server đúng không?** Xác nhận product/version, process và endpoint.
2. **CLI có hỗ trợ lệnh đó không?** Kiểm `--help` của binary đang chạy.
3. **Credential có đúng phạm vi không?** `influx` 2.x dùng token gắn org/bucket; `influxdb3` dùng token/đăng nhập phù hợp sản phẩm 3; `influxctl` có profile và loại token riêng.
4. **Nơi lưu có tồn tại không?** Database/retention policy (1.x), bucket (2.x/Cloud Serverless), database (3 Core/Dedicated/3 Cloud).
5. **Point có đúng measurement/table, tags, fields, timestamp không?** Ví dụ `cpu` và `usage_idle` của Telegraf.
6. **Query đang lọc quá hẹp không?** Một mẫu có timestamp cũ hơn retention hoặc khác múi giờ sẽ không xuất hiện trong `last 15m`.
7. **Có lỗi write nhưng chưa đọc log không?** Kiểm batch partial write, lỗi kiểu dữ liệu, queue/retry và quyền ghi.

### 10.5. Quản trị bí mật và quyền tối thiểu

Token truy vấn chỉ nên có quyền **read**, token Telegraf thường chỉ cần **write** đến nơi lưu mục tiêu, còn admin token dành cho thao tác quản trị. Điều này có hai lợi ích: giảm khả năng làm hỏng dữ liệu và dễ xác định lệnh nào bị từ chối do thiếu quyền.

Không đưa token thật vào URL, ảnh chụp terminal, file ví dụ hoặc repository. CLI v2 có thể lưu token trong profile cục bộ; InfluxDB 3 Cloud có thể lưu thông tin đăng nhập OAuth; `influxctl` có connection profile. Khi thu thập log để gửi hỗ trợ, xóa token và thông tin nhạy cảm khỏi log.

Các thao tác **xóa database**, **thu hồi token**, **đổi retention**, **nâng cấp/bật extension** có tác động vận hành khác truy vấn chỉ đọc. Không dùng tài khoản quản trị đầy đủ để thực hiện các ví dụ ghi/thử trên production; thực hành ở môi trường lab riêng và kiểm tra yêu cầu backup/khôi phục trước các thao tác không đảo ngược.

## 11. Bài thực hành tự kiểm tra

### Tình huống A: Có binary `influxd` và `influx` trên máy

Bạn nhận một VM có cổng `8086` đang lắng nghe, `influx --help` hiển thị `bucket`, `auth`, `query`. Đồng nghiệp bảo gõ `SELECT * FROM cpu` trực tiếp trong interactive shell.

**Phân tích:** `influx` đang có là CLI 2.x. Nó không mở shell `SELECT` của 1.x; cần `influx query` với Flux, hoặc dùng API/ngôn ngữ tương thích nếu đã cấu hình. `influxd` là server, không phải một lệnh thay thế để chạy `SELECT`.

### Tình huống B: Cloud Serverless trả lỗi khi chạy Flux

Bạn đã dùng `influx bucket list` thành công nhưng `influx query 'from(bucket:"metrics") |> range(start:-1h)'` báo endpoint không hỗ trợ.

**Phân tích:** Cloud Serverless hỗ trợ `influx` ở một số chức năng quản trị/ghi nhưng **không hỗ trợ `/api/v2/query` của Flux**. Chọn SQL/InfluxQL qua công cụ/SDK InfluxDB 3 và Flight/endpoint tương thích, không kết luận token hỏng chỉ vì query Flux thất bại.

### Tình huống C: Cloud Dedicated có cluster nhưng `influxd` không chạy

Bạn được cấp cluster Cloud Dedicated và URL Admin UI, nhưng terminal không có `influxd`. Một người đề xuất cài `influxdb3 serve` để “mở cluster”.

**Phân tích:** Cluster Cloud Dedicated đã được InfluxData vận hành. Dùng **Admin UI** tại `console.influxdata.com` và **`influxctl`** với profile/credential hợp lệ để quản trị hoặc query. Không chạy local server để kích hoạt cụm Cloud.

### Tình huống D: CLI InfluxDB 3 Cloud báo lỗi sau `auth login`

`influxdb3 auth login --oauth` trả lỗi khi `INFLUXDB3_HOST_URL` đặt là `https://console.influxdata.com`.

**Phân tích:** đây là URL của **Admin UI**, không phải Instance URL. Lấy endpoint instance từ phần Overview của Admin UI; đặt biến host đúng, xác thực OAuth trên endpoint đó, rồi `influxdb3 show databases` để kiểm tra.

### Tình huống E: Telegraf ghi tốt nhưng query SQL trống

Telegraf 1.38 dùng `outputs.influxdb_v3`, server Core đang chạy cổng 8181 và output không báo lỗi. Bạn query `SELECT * FROM cpu WHERE time > NOW() - INTERVAL '1 minute'` nhưng không có hàng.

**Phân tích:** có thể input CPU được lấy mỗi 60 giây, flush chưa tới, time của host lệch, query chọn sai database hoặc point bị retention loại. Hãy thử cửa sổ dài hơn, kiểm `database`/`cpu`/`_measurement` theo đúng query engine, và đọc log input/output. `influxdb3` dùng SQL trên table `cpu`, không có `_measurement` như Flux; tránh copy mù query 2.x.

### Bảng ôn tập nhanh

| Câu hỏi | Đáp án |
| --- | --- |
| Lệnh khởi động InfluxDB OSS 2.x server là gì? | `influxd` (hoặc service/container chạy binary này). |
| Lệnh lấy bucket list bằng CLI InfluxDB 2.x? | `influx bucket list`. |
| Lệnh khởi động InfluxDB 3 Core tự vận hành? | `influxdb3 serve` với cấu hình phù hợp; có quick-start cho lab. |
| Truy vấn SQL trên InfluxDB 3 Core bằng CLI nào? | `influxdb3 query --database ... "SELECT ..."`. |
| CLI quản trị cluster Cloud Dedicated? | `influxctl` và Admin UI/Management API. |
| Có thể `influx query` với Flux trên Cloud Serverless? | Không, endpoint `/api/v2/query` không được hỗ trợ. |
| `influx3` có phải là tên viết tắt của `influxdb3`? | Không; `influx3` là công cụ dữ liệu cộng đồng được nhắc trong tài liệu Cloud Serverless. |
| Dùng URL `console.influxdata.com` làm `--host` query trên InfluxDB 3 Cloud? | Không; dùng Instance URL, Admin UI phục vụ quản trị. |
| Telegraf 1.38 có plugin output native InfluxDB 3 nào? | `[[outputs.influxdb_v3]]`. |

## 12. Những nguyên tắc cần nhớ khi vận hành

1. **Chọn CLI dựa trên sản phẩm, không dựa trên tên lệnh.** `influx` 1.x shell, `influx` 2.x multi-command, `influxd` 1.x/2.x server và `influxdb3` 3.x có vai trò khác nhau.
2. **Phân biệt local và Cloud.** Chỉ tự chạy `influxd` hoặc `influxdb3 serve` khi bạn thật sự vận hành server; với Cloud, công cụ kết nối vào instance/cluster đã có.
3. **Phân biệt thế hệ query.** InfluxQL phổ biến ở 1.x; Flux ở 2.x; SQL/InfluxQL ở 3.x. InfluxDB 3 không dùng Flux chỉ vì có API ghi tương thích 2.x.
4. **Đọc đúng tài liệu Cloud theo dịch vụ.** Cloud TSM và Serverless có thể cùng dùng `influx` cho một số việc, Dedicated dùng `influxctl`, InfluxDB 3 Cloud mới dùng `influxdb3` cho các lệnh từ xa được hỗ trợ.
5. **CLI, Telegraf và UI bổ sung cho nhau.** CLI/Cloud UI để quản trị/điều tra; Telegraf để thu thập metrics liên tục; server/hosted engine để lưu và query.
6. **Đặt token và host đúng quyền.** Đảm bảo URL instance không bị nhầm với Admin UI, chọn token read/write/admin phù hợp, không ghi secret vào file code.

### Tài liệu tham khảo chính thức theo đúng dòng sản phẩm

1. [InfluxDB 1 OSS — `influx` interactive shell](https://docs.influxdata.com/influxdb/v1/tools/shell/): khởi chạy shell và truy vấn InfluxQL.
2. [InfluxDB 2 OSS — `influxd` server](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/): daemon và các lệnh liên quan đến quá trình server.
3. [InfluxDB 2 OSS — Cài và sử dụng `influx` CLI](https://docs.influxdata.com/influxdb/v2/tools/influx-cli/): cấu hình host, org, token.
4. [InfluxDB 2 OSS — `influx` CLI reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/): `bucket`, `auth`, `query`, `write`, `config`.
5. [InfluxDB 3 Core — `influxdb3` CLI reference](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/): `serve`, `create`, `query`, `write`, `show`.
6. [InfluxDB 3 Core — `influxdb3 serve`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/serve/): cấu hình node, object store, data dir và quick-start.
7. [InfluxDB 3 Core — `influxdb3 query`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/query/): SQL/InfluxQL, database, token và host.
8. [InfluxDB 3 Core — Setup và bảo vệ operator token](https://docs.influxdata.com/influxdb3/core/get-started/setup/): token khi khởi động, cấu hình bind và khuyến nghị bảo vệ trước khi mở mạng.
9. [InfluxDB Cloud (TSM) — Admin](https://docs.influxdata.com/influxdb/cloud/admin/): tổ chức, buckets, tokens và giao diện quản trị.
10. [InfluxDB Cloud Serverless — Get started](https://docs.influxdata.com/influxdb3/cloud-serverless/get-started/) và [`influx query` không được hỗ trợ](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/cli/influx/query/): khả năng CLI, SQL/Flight và API compatibility.
11. [InfluxDB Cloud Dedicated — `influxctl`](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/cli/influxctl/) và [Admin UI](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/): quản trị database, tokens, users và query.
12. [InfluxDB Clustered — `influxctl`](https://docs.influxdata.com/influxdb3/clustered/reference/cli/influxctl/): quản trị cluster qua profile tương ứng.
13. [InfluxDB 3 Cloud — Thiết lập CLI OAuth/Instance URL](https://docs.influxdata.com/influxdb3/cloud/get-started/setup/) và [Danh sách lệnh `influxdb3` được hỗ trợ](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/): khác biệt giữa CLI self-hosted và Cloud.
14. [InfluxDB 3 Core — Cấu hình Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) và [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/): `influxdb`, `influxdb_v2` và `influxdb_v3` theo phiên bản.
