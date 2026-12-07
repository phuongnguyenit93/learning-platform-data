# Cổng dịch vụ, đường dẫn dữ liệu và cấu hình lưu trữ bền vững

> **Chương: Cài đặt và công cụ — InfluxDB.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, dùng cho hệ thống lưu metrics, số đo cảm biến và sự kiện theo thời gian. Trước khi đưa Telegraf, dashboard, truy vấn InfluxQL/Flux/SQL, retention hay cảnh báo vào sử dụng, cần trả lời ba câu hỏi nền tảng: **dịch vụ nghe ở cổng nào; dữ liệu thực sự nằm ở đâu; và sau restart, tạo lại container hoặc sự cố đĩa có khôi phục được không?** Các câu trả lời phụ thuộc mạnh vào **InfluxDB 1.x OSS, 2.x OSS hay 3 Core**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **cổng HTTP API**, **cổng backup/RPC tùy phiên bản**, địa chỉ **bind** của tiến trình và cổng **publish** trên Docker host; tránh nhầm cổng Telegraf/Grafana với cổng InfluxDB.
2. Xác định đường dẫn lưu trữ **metadata, TSM shards, WAL** của InfluxDB 1.x và 2.x; phân biệt với **object store, catalog, WAL, Parquet và node ID** của InfluxDB 3 Core.
3. Tạo cấu hình đơn giản cho dịch vụ chạy trực tiếp và trong Docker Compose, chỉ ra volume nào phải bền vững, quyền filesystem nào cần có và giá trị cấu hình nào phải giữ ổn định.
4. Kiểm tra được **HTTP sẵn sàng, ghi được dữ liệu, đọc lại đúng timestamp và tồn tại sau khi restart/recreate** — không dùng mỗi trạng thái container “Up” làm bằng chứng.
5. Giải thích sự khác nhau giữa **persistent volume**, **backup**, **recovery**, **high availability** và **retention**; lựa chọn quy trình vận hành và giám sát tương ứng.
6. Cấu hình Telegraf trỏ đúng dịch vụ InfluxDB theo phiên bản, quyền và đường ghi; nhận diện lỗi cổng, token, data path, schema và retention.

## 2. Mô hình triển khai từ đầu đến cuối

Giả sử một nhà máy có các cảm biến MQTT, ứng dụng và nhiều máy chủ. Telegraf thu thập telemetry rồi ghi vào InfluxDB. Dashboard đọc để vẽ xu hướng; job cảnh báo truy vấn dữ liệu hoặc dùng công cụ alert phù hợp.

```mermaid
flowchart LR
    S["Sensors / MQTT"] --> T["Telegraf / collector"]
    H["Host metrics / application"] --> T
    T -->|"HTTP write API"| I["InfluxDB server"]
    I -->|"Query API"| D["Dashboard / alerts"]
    I -->|"File / object store"| P[("Persistent storage")]
    P -->|"Backup/snapshot riêng"| B[("Backup độc lập")]
```

Đường đi có **hai loại kết nối** và **hai loại lưu trữ** khác nhau:

- **Network:** Telegraf và dashboard kết nối đến IP/DNS + port + giao thức HTTP/HTTPS của server. Docker container có thể nghe cổng khác cổng công bố trên host.
- **Storage:** server ghi vào thư mục hoặc object store **bên ngoài vòng đời tiến trình/container**; trong Docker, việc mount đúng thư mục và giữ quyền ghi quyết định dữ liệu có được bảo toàn khi thay container hay không.

Ví dụ: Telegraf được cấu hình `http://localhost:8086` nhưng lại chạy trong một container khác. `localhost` ở đây chính là container **Telegraf**, không phải container InfluxDB. Nếu cùng một Docker Compose network, phải dùng **tên service** như `http://influxdb2:8086`. Đây là lỗi mạng thường gặp dù storage vẫn đúng.

## 3. Ma trận cổng dịch vụ và lưu trữ theo phiên bản

| Họ sản phẩm | HTTP API mặc định | Đặc điểm API | Lưu trữ bền vững chính | Công cụ/quản trị |
|---|---|---|---|---|
| **InfluxDB 1.x OSS** | **8086/TCP** | `/write`, `/query`, InfluxQL | Thư mục `meta`, `data` (TSM), `wal` | `influxd`, `influx`, config `influxdb.conf`; backup/RPC thường ở 8088/TCP |
| **InfluxDB 2.x OSS** | **8086/TCP** | `/api/v2/write`, `/api/v2/query`, Flux; InfluxQL tương thích theo mapping | Engine TSM/WAL + Bolt metadata + SQLite metadata trong data root | `influxd`, `influx`, UI/CLI/API quản lý org, bucket và token |
| **InfluxDB 3 Core** | **8181/TCP** | Native `/api/v3/write_lp`, `/api/v3/query_sql`; nhận một số API ghi/query tương thích v1/v2; **không Flux** | `file` object store ở `--data-dir`, hoặc S3/GCS/Azure; gồm catalog/WAL/Parquet | `influxdb3` CLI, API v3, token và database Core |

**Không tự suy từ tên “InfluxDB” đến một cổng hay đường dẫn cố định.** Cloud/Enterprise, reverse proxy, Kubernetes Service, Docker host mapping và phiên bản mới có thể thay đổi kết nối hiển thị ra ngoài. Bài này mô tả **InfluxDB OSS 1.x, OSS 2.x và 3 Core**, không đại diện cho mọi sản phẩm cloud có chữ “InfluxDB 3”.

### 3.1. Các cổng phụ trong 1.x

InfluxDB 1.x OSS còn có cổng **8088/TCP** dùng cho RPC backup/restore (mặc định ở `127.0.0.1:8088`). Cổng này **khác** HTTP `8086`, không phải endpoint truy vấn thông thường và không cần publish ra Internet.

Một số giao thức nhận dữ liệu tùy chọn như Graphite (thường 2003), OpenTSDB (4242), UDP listener (8089), Collectd (25826) **không được bật mặc định**. Bật chúng chỉ khi workload và cấu hình tương ứng yêu cầu, đồng thời giới hạn địa chỉ nguồn kết nối.

**Grafana mặc định 3000/TCP là cổng của Grafana, không phải InfluxDB.** Telegraf có thể lắng nghe MQTT, StatsD hoặc Prometheus qua cổng riêng của plugin; các cổng đó không làm thay đổi HTTP API của server InfluxDB.

## 4. Bind, host port, container port và firewall

Hãy xem cấu hình Docker:

```yaml
services:
  influxdb2:
    image: influxdb:2
    ports:
      - "127.0.0.1:8086:8086"
```

Chuỗi `127.0.0.1:8086:8086` gồm ba phần: **địa chỉ host**, **cổng host**, **cổng trong container**. Chỉ máy host kết nối được qua `localhost:8086` với ánh xạ này; trong cùng mạng Compose, container Telegraf dùng `http://influxdb2:8086` mà không cần host mapping.

Thay host port để tránh xung đột khi đồng thời thử 1.x và 2.x:

```yaml
ports:
  - "127.0.0.1:18086:8086"
```

Khi đó, lệnh chạy trên host gọi `http://127.0.0.1:18086`, còn container cùng mạng vẫn gọi `http://influxdb2:8086`. Cấu hình trên **không đổi cổng mà tiến trình InfluxDB nghe trong container**.

### 4.1. Phân biệt listen/bind với publish

- **Bind/listen** là địa chỉ tiến trình mở socket trong môi trường của nó. Bind `127.0.0.1` trong container chỉ nhận kết nối từ chính container, nên có thể không đi được qua Docker host port mapping. Với Docker thường cần tiến trình nghe `0.0.0.0` trong container.
- **Publish** là Docker chuyển tiếp cổng từ host đến container. Hạn chế publish vào `127.0.0.1` trên host nếu chỉ dùng local development.
- **Firewall/reverse proxy/TLS** kiểm soát ai được vào khi cần truy cập từ mạng khác; không thay thế token hoặc authentication. Nếu dùng TLS ở proxy, Telegraf kết nối URL `https://...` theo cổng proxy, còn server có thể tiếp tục nghe HTTP ở mạng nội bộ.

**Đặc biệt InfluxDB 3 Core:** mặc định server nghe `0.0.0.0:8181`. Trước khi tạo admin token đầu tiên, endpoint khởi tạo operator token có thể chấp nhận request chưa xác thực. Khi chạy trực tiếp, dùng `--http-bind 127.0.0.1:8181`; khi chạy Docker, giữ bind bên trong container và publish host `127.0.0.1:8181:8181`. Cấp operator token rồi mới cân nhắc mở mạng ngoài.

## 5. InfluxDB 1.x: đường dẫn dữ liệu và cấu hình dịch vụ

### 5.1. Ba thư mục không thể bỏ qua

Trong bản cài Linux package điển hình:

```text
/var/lib/influxdb/
├── meta/       # meta.db: database, retention policies, users, shards...
├── data/       # TSM files theo database/retention policy/shard
└── wal/        # write-ahead log cho các bản ghi chưa flush hết
```

Các path này là **giá trị mặc định phổ biến trên Linux**, không phải lời hứa mọi bản Docker/macOS/Windows đều ở cùng vị trí. Cần xác định cấu hình thực sự đang nạp.

| File/thư mục | Chứa gì | Hệ quả nếu mất |
|---|---|---|
| `meta` | Metadata về database, retention policy, user, shard, CQ | Server có thể không còn thông tin mô tả/cấu trúc cần để mở dữ liệu. |
| `data` | TSM shard files và index liên quan | Mất lịch sử đã flush xuống disk. |
| `wal` | Write-ahead log phục vụ hồi phục các ghi gần đây chưa vào TSM | Có thể mất những điểm vừa được server nhận nhưng chưa flush. |

Do đó **chỉ mount `data/` nhưng bỏ `wal/` và `meta/` là sai**. Trong Docker, mount **toàn bộ `/var/lib/influxdb`** để các phần cùng tồn tại với nhau.

### 5.2. Cấu hình `influxdb.conf` trên host Linux

Một trích đoạn cấu hình v1 để minh họa ba đường dẫn và cổng:

```toml
# InfluxDB 1.x OSS, file influxdb.conf.
# Các thư mục cần có quyền ghi cho tài khoản chạy influxd.
[meta]
  dir = "/srv/influxdb1/meta"

[data]
  dir = "/srv/influxdb1/data"
  wal-dir = "/srv/influxdb1/wal"

[http]
  enabled = true
  bind-address = "127.0.0.1:8086"
  auth-enabled = true
```

- `bind-address="127.0.0.1:8086"` phù hợp thực hành cục bộ; Telegraf từ máy khác **không thể** kết nối trực tiếp. Khi triển khai mạng nội bộ cần bind và firewall/TLS phù hợp.
- `auth-enabled=true` là cấu hình bảo vệ HTTP API trong ví dụ; cần thực hiện provisioning user/admin phù hợp trong quá trình cài đặt để tránh tự khóa mình.
- Những thư mục `/srv/influxdb1/*` là **lựa chọn có chủ đích**, không tự động được tạo/quyền cấp bởi trích đoạn trên. Cần cấu hình đúng đường dẫn thật và chủ sở hữu trước khi khởi động.
- Không dùng câu lệnh của v1 như `CREATE RETENTION POLICY` để quản lý storage InfluxDB 2.x hay 3 Core.

**Quy trình xác nhận v1:** kiểm tra tiến trình `influxd` đang dùng file cấu hình nào, đọc đường dẫn `meta.dir`, `data.dir`, `data.wal-dir` và bind của `http`; kiểm tra host filesystem còn dung lượng và quyền ghi; sau đó thử ping và một request write/query.

### 5.3. Port 8088 không thay cho backup

V1 hỗ trợ `influxd backup` và `influxd restore` theo định dạng/phiên bản backup. Ví dụ minh họa:

```bash
# InfluxDB 1.x: chạy trên máy có công cụ influxd và quyền thích hợp.
# Thư mục /backup/influxdb1 nằm trên vùng lưu backup riêng.
influxd backup -portable /backup/influxdb1
```

Cổng RPC backup mặc định **8088** có thể được dùng bởi tiện ích; không cần công bố ra Internet. Không lấy `cp -r` thư mục `data/` bất kỳ trong khi dịch vụ đang ghi rồi tự coi đó là backup nhất quán. Phải có quy trình backup/restore theo tài liệu đúng bản v1 và diễn tập khôi phục.

## 6. InfluxDB 2.x OSS: engine, Bolt, SQLite và Docker volumes

### 6.1. Cấu trúc theo Docker Hub image v2

Theo layout của **InfluxDB OSS 2.x Docker Hub**:

```text
/var/lib/influxdb2/
├── engine/
│   ├── data/             # TSM shards
│   └── wal/              # Write-ahead log
├── influxd.bolt          # Metadata (organizations, buckets, tokens, ...)
└── influxd.sqlite        # Metadata bổ sung, ví dụ notebooks/annotations

/etc/influxdb2/
├── configs              # Cấu hình cho CLI, tùy cách setup
└── influx-configs       # File cấu hình CLI ở một số mode setup
```

**Hai phần khác vai trò:** `/var/lib/influxdb2` giữ **dữ liệu và metadata của server**; `/etc/influxdb2` giữ **cấu hình CLI/khởi tạo tương ứng với image**. Mount cả hai theo hướng dẫn Docker Hub để việc tạo lại container không mất dữ liệu lẫn cấu hình tiện ích.

Đường dẫn Docker Hub khác một số bản cài trên host và image Quay.io. Không hard-code path chỉ vì đã từng dùng 1.x. Các biến cấu hình server v2 gồm:

| Thành phần | Flag / biến cấu hình v2 | Ví dụ Docker Hub |
|---|---|---|
| Engine storage | `--engine-path` / `INFLUXD_ENGINE_PATH` | `/var/lib/influxdb2/engine` |
| Bolt metadata | `--bolt-path` / `INFLUXD_BOLT_PATH` | `/var/lib/influxdb2/influxd.bolt` |
| SQLite metadata | `--sqlite-path` / `INFLUXD_SQLITE_PATH` | `/var/lib/influxdb2/influxd.sqlite` |
| HTTP bind | `--http-bind-address` / `INFLUXD_HTTP_BIND_ADDRESS` | `:8086` |

Không mount riêng `engine/data` rồi bỏ `engine/wal`, `influxd.bolt` hoặc `influxd.sqlite`. Lỗi thường thấy là service vừa lên vừa yêu cầu **onboarding lại** sau khi đổi container, vì metadata/bucket/token cũ không nằm trên volume đúng.

### 6.2. Docker Compose tối thiểu cho 2.x OSS

Ví dụ này chỉ dùng cho **InfluxDB 2.x OSS**, không có ngầm định sẽ tạo bucket/org. Trên máy local, mở UI ở `http://127.0.0.1:8086` để thực hiện onboarding lần đầu.

```yaml
# compose.yaml — chạy riêng ví dụ v2; không đồng thời chạy v1 cùng cổng host.
services:
  influxdb2:
    image: influxdb:2
    ports:
      - "127.0.0.1:8086:8086"
    volumes:
      - influxdb2-data:/var/lib/influxdb2
      - influxdb2-config:/etc/influxdb2

volumes:
  influxdb2-data:
  influxdb2-config:
```

Để tái lập chính xác môi trường production, thay `influxdb:2` bằng **tag bản vá cụ thể đã được kiểm thử**; không dùng mơ hồ `influxdb:latest` vì nhánh mặc định trên registry có thể thay đổi. Image `influxdb:2` trong bài chỉ xác định nhánh major version.

Những điểm cần nhớ:

- `docker compose up -d` khởi động service và tạo named volumes nếu chưa có.
- `docker compose stop`, `start`, `down` thông thường **giữ lại** named volumes; tạo lại container với **cùng tên volume** giúp dùng lại dữ liệu.
- `docker compose down -v` **xóa** volumes được Compose quản lý trong project; chỉ dùng khi chủ động muốn bỏ dữ liệu test. Dù volume còn, đổi project name hoặc tên volume có thể khiến container mới gắn một volume **khác** và trông như dữ liệu mất.
- Volumes chưa phải backup. Cần sao lưu ra vùng lưu độc lập và kiểm chứng restore.
- Secrets như operator token không nên hard-code trong `compose.yaml`. Khi tự động onboarding, dùng cơ chế secrets của Compose hoặc env-file/secret store theo tài liệu v2.

### 6.3. Cấu hình retention và backup thuộc v2, không phải v1

InfluxDB 2.x lưu metrics vào **bucket** gắn với organization; bucket có retention riêng. Ví dụ lệnh sau chỉ minh họa **sau khi CLI `influx` có token/quyền phù hợp**:

```bash
# InfluxDB 2.x OSS: tạo bucket có retention 7 ngày (168 giờ).
influx bucket create \
  --org factory-org \
  --name sensors_raw \
  --retention 168h
```

Bucket `sensors_raw` trong v2 không phải folder `/var/lib/influxdb2/sensors_raw` để có thể sao chép riêng; storage nội bộ theo engine. Không di chuyển/xóa trực tiếp shards để thực hiện retention, hãy dùng API/CLI quản trị.

V2 có `influx backup` và `influx restore`. Sao lưu server metadata và engine theo công cụ phù hợp; yêu cầu quyền truy cập và bản backup nhất quán. Khi hồi phục sang instance mới, xác minh lại org, bucket, token, query và lịch sử mẫu sau restore, không chỉ “lệnh trả exit code 0”.

## 7. InfluxDB 3 Core: object store và đường dẫn theo node ID

### 7.1. Từ TSM sang Parquet/object store

InfluxDB 3 Core sử dụng kiến trúc **IOx/Parquet**, với catalog, WAL và dữ liệu dạng object. Đích lưu trữ được chọn bởi `--object-store`:

| Giá trị | Đích lưu | Khả năng bền vững |
|---|---|---|
| `file` | Filesystem cục bộ tại `--data-dir` | **Có thể bền vững** nếu thư mục nằm trên disk/volume được mount và backup đúng. |
| `s3` | AWS S3/S3-compatible object store | Bền vững theo chính sách và SLA của storage; cần bucket, credential và network phù hợp. |
| `google` | Google Cloud Storage | Cần bucket và quyền dịch vụ phù hợp. |
| `azure` | Azure Blob Storage | Cần account/container và credential. |
| `memory` / `memory-throttled` | Lưu object trong bộ nhớ | **Không phù hợp giữ dữ liệu sau khi tắt tiến trình**; dùng cho thử nghiệm/benchmark có kiểm soát. |

**“Object store” không nhất thiết là cloud:** `--object-store file` vẫn lưu đối tượng trên filesystem địa phương. Trong Core, nhiều metadata và WAL được lưu **bên trong chính object store**. Vì vậy **backup chỉ thư mục Parquet `dbs/` là chưa đầy đủ**.

### 7.2. Chạy trực tiếp với đường dẫn rõ ràng

Một ví dụ InfluxDB 3 Core, chạy trên Linux/macOS với binary đã cài:

```bash
# Chuẩn bị thư mục có quyền ghi cho user chạy tiến trình.
mkdir -p "$HOME/.influxdb3/data"

# InfluxDB 3 Core: HTTP chỉ bind loopback khi chưa tạo admin token.
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/.influxdb3/data" \
  --http-bind 127.0.0.1:8181
```

**Ý nghĩa từng option:**

- `--node-id node0` là định danh node trong object store; đây là **một phần đường dẫn lưu thực tế**. Dùng lại đúng node ID khi restart cùng dữ liệu; khi nhiều node dùng chung object store, mỗi node phải có ID riêng đúng theo kiến trúc sản phẩm.
- `--object-store file` sử dụng filesystem, tránh kiểu `memory` nếu muốn giữ dữ liệu sau restart.
- `--data-dir` chỉ **thư mục gốc**; server lưu dữ liệu dưới prefix `<node-id>/`. Đổi node ID giữa các lần chạy có thể khiến server trông như một node mới, không thấy dữ liệu cũ.
- `--http-bind` giới hạn địa chỉ HTTP; InfluxDB 3 Core mặc định `0.0.0.0:8181` nếu không chỉ rõ.

Không dựa vào quick-start không tham số cho production vì node ID và thư mục mặc định có thể được tự sinh theo hostname. Đặc biệt khi chạy container, hostname/container có thể thay đổi giữa các lần tạo lại. Hãy cấu hình **node ID cố định**.

### 7.3. Đường dẫn thư mục Core thực tế

Với `--data-dir /var/lib/influxdb3/data` và `--node-id node0`, object store filesystem có cấu trúc tương tự:

```text
/var/lib/influxdb3/data/
└── node0/
    ├── _catalog_checkpoint    # checkpoint catalog
    ├── catalog/               # nhật ký catalog
    ├── wal/                   # write-ahead log
    ├── snapshots/             # snapshot về các file đã persist
    ├── dbs/
    │   └── <database>/
    │       └── <table>/
    │           └── <date>/    # Parquet files theo table và thời gian
    └── table-snapshots/       # có thể tạo lại khi restart
```

Cấu trúc trên dùng cho **nhận diện thành phần storage và backup**, không phải API công khai để sửa file thủ công. Một số file/thư mục có thể chưa xuất hiện trước khi bắt đầu ghi dữ liệu hoặc tùy phiên bản.

InfluxDB 3 Core cũng có `--plugin-dir` để lưu processing-engine plugins/scripts. Khi dùng Docker và plugins, nên **mount plugin directory riêng** để không mất code/config khi thay container. Plugin code là thành phần triển khai, không thay thế catalog/WAL/Parquet.

### 7.4. Docker Compose có mount bền vững cho Core

Ví dụ **POSIX Bash/Linux**; trên Windows với Docker Desktop, thay bind-mount host path bằng thư mục được Docker cho phép chia sẻ, và kiểm tra ACL/quyền của image. Trước tiên tạo và cấp quyền ghi cho thư mục theo UID/GID mà image Core dùng (theo tài liệu hiện hành là `1500:1500`):

```bash
mkdir -p ./persist/influxdb3/data ./persist/influxdb3/plugins

# Thực hiện khi thư mục thuộc user/root khác và Core không ghi được.
# Dùng một container tạm để đổi ownership trong vùng mount, tránh đổi cả host disk.
docker run --rm --user root \
  --volume "$PWD/persist/influxdb3:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins
```

File Compose (**dùng cho Core**, không phải v2):

```yaml
services:
  influxdb3-core:
    image: influxdb:3-core
    ports:
      - "127.0.0.1:8181:8181"
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - type: bind
        source: ./persist/influxdb3/data
        target: /var/lib/influxdb3/data
      - type: bind
        source: ./persist/influxdb3/plugins
        target: /var/lib/influxdb3/plugins
```

Sau khi lưu Compose, `docker compose up -d`. Đối với production, **pin một image tag bản vá cụ thể** (ví dụ tag theo release đang được đội kiểm chứng) và quản lý nâng cấp theo lịch; tag `3-core` trỏ đến nhánh phát hành mới nhất và có thể thay đổi hành vi khi kéo lại image.

**Các điểm cần kiểm tra trước khi chạy:**

1. Host folder `./persist/influxdb3/data` là **thư mục có thật trên ổ lưu bền vững**, không nằm trên một tmpfs hoặc folder dọn tự động.
2. UID/GID tiến trình trong container có thể **ghi** vào cả `data` và `plugins`.
3. `node0` là **cố định**. Không chuyển thành `node-$(hostname)` khi recreate nếu vẫn muốn dùng cùng dữ liệu.
4. Chỉ **một tiến trình Core phù hợp** truy cập cùng node prefix/dữ liệu; không chạy hai container cạnh tranh ghi vào cùng thư mục để “tạo HA”.
5. Giữ cổng host chỉ ở loopback cho đến khi operator token đã tạo và security được kiểm tra.

### 7.5. Khởi tạo token admin ban đầu

Với container Compose vừa chạy, trong một terminal khác:

```bash
# Chạy trên host trong thư mục chứa compose.yaml.
# Tạo operator token đầu tiên; lưu token vào secret store.
docker compose exec influxdb3-core influxdb3 create token --admin
```

Token chỉ được trả ra khi tạo, cần lưu an toàn. Core yêu cầu xác thực cho HTTP API/CLI theo cấu hình mặc định. Sau đó có thể tạo database với CLI và admin token tương ứng:

```bash
# Ví dụ chạy trên host có influxdb3 CLI và shell chứa INFLUXDB3_AUTH_TOKEN.
influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token "${INFLUXDB3_AUTH_TOKEN}" \
  sensors
```

Nếu CLI chỉ có trong container, thay bằng `docker compose exec` và truyền token an toàn theo công cụ đang dùng. **Không nhúng token admin vào Compose file hoặc repository.** Với triển khai tự động, tài liệu Core hỗ trợ tạo **offline admin token file** trước khi khởi chạy; đây là cách đóng khoảng thời gian chưa có token ban đầu.

## 8. V1, v2 và v3 không thể chia sẻ nguyên thư mục data

Đây là bẫy nguy hiểm khi nâng cấp: cả ba đều gọi là InfluxDB, nhưng **định dạng lưu và metadata khác nhau**.

```text
InfluxDB 1.x: meta/ + data(TSM)/ + wal/
          |
          | Migration/export/import được tài liệu hóa
          v
InfluxDB 2.x: engine(TSM,WAL)/ + influxd.bolt + influxd.sqlite
          |
          | Migration/export/import hoặc chuyển dữ liệu qua API/pipeline
          v
InfluxDB 3 Core: object store + catalog + WAL + Parquet + node-id
```

**Không** bind-mount thư mục `/var/lib/influxdb` của v1 vào `/var/lib/influxdb2` của v2 rồi mong server đọc schema. Cũng **không** đặt `--data-dir` của InfluxDB 3 Core trỏ vào folder engine TSM cũ. API ghi v1/v2-compatible của Core chỉ nói lên một phần **giao thức nhận dữ liệu**, không chứng minh định dạng file có thể dùng chung.

Nếu di chuyển:

1. Tạo backup đầy đủ và kiểm thử restore hệ nguồn trước khi đổi.
2. Chuẩn hóa ánh xạ **database/RP** (v1) → **organization/bucket** (v2) → **database** (3 Core).
3. Xác định ngôn ngữ truy vấn đích: InfluxQL, Flux, SQL. Core **không hỗ trợ Flux**; dashboard phải được chuyển đổi.
4. Sử dụng công cụ migration/export/import được hỗ trợ hoặc pipeline ghi dữ liệu sang đích mới, có timestamp/precision chính xác.
5. Kiểm tra từng measurement/table, tags, fields, độ trễ ingestion, số điểm, sample trong các khoảng thời gian.
6. Chỉ chuyển truy vấn/Telegraf/alert chính sang đích mới sau khi storage và readback được xác nhận.

## 9. Phân biệt bốn khái niệm vận hành hay bị nhầm

| Khái niệm | Chức năng | Không bảo đảm |
|---|---|---|
| **Persistent storage** (volume/disk/object store) | Dữ liệu tiếp tục tồn tại qua restart hoặc tạo lại tiến trình/container khi cấu hình đúng. | Khôi phục sau xóa nhầm, ransomware, hỏng volume hoặc lỗi logic. |
| **Backup** | Bản sao độc lập có thời điểm khôi phục, được tạo theo quy trình nhất quán. | Dữ liệu mới hơn backup sẽ không mất (RPO = 0); tự động có dịch vụ sẵn sàng. |
| **High availability (HA)** | Giảm gián đoạn khi một thành phần hỏng theo kiến trúc được hỗ trợ. | Thay thế backup hoặc bảo vệ trước xóa dữ liệu logic. |
| **Retention** | Xóa/loại dữ liệu quá tuổi theo chính sách nhằm quản lý dung lượng. | Khả năng khôi phục dữ liệu đã hết hạn; retention không phải backup. |

Một volume mang data qua restart là **persistence**. Một bản snapshot/file backup lưu ở chính đĩa đó có thể cùng mất khi đĩa hỏng; backup cần nằm ở **failure domain khác**. HA không thể tạo ra bằng cách cho hai container mở cùng một thư mục ghi.

### 9.1. RPO và RTO trong hệ chuỗi thời gian

- **RPO (Recovery Point Objective):** chấp nhận mất tối đa bao nhiêu dữ liệu thời gian? Ví dụ RPO 15 phút nghĩa cần backup/replication và độ bền thực tế đáp ứng mục tiêu tương ứng.
- **RTO (Recovery Time Objective):** chấp nhận hệ thống không phục vụ trong bao lâu? Điều này phụ thuộc thời gian dựng server, restore data, xác thực và phục hồi dashboard.
- Một hệ thống metrics có thể chấp nhận RPO phút/giờ, nhưng dữ liệu cảm biến phục vụ điều khiển hoặc sự kiện nghiệp vụ có yêu cầu khác. Phân biệt dữ liệu có thể **thu lại từ collector/queue** với dữ liệu không thể tái tạo.

### 9.2. Backup theo thế hệ

**InfluxDB 1.x:** dùng tiện ích `influxd backup`/`restore` cho bản 1.x tương ứng, xét phạm vi metadata và database; kiểm tra RPC backup port và quyền.

**InfluxDB 2.x:** dùng `influx backup`/`influx restore` theo tài liệu v2, sao lưu cả dữ liệu và metadata cần thiết; chú ý token/permission, vì metadata của bucket/org không nằm trong tên thư mục bucket.

**InfluxDB 3 Core:** theo tài liệu hiện hành **không có lệnh backup/restore tích hợp tương đương**. Phải sao chép object store nhất quán: snapshot, `dbs`, WAL, catalog và checkpoint theo **thứ tự được khuyến nghị**, ưu tiên downtime/tải thấp hoặc storage snapshot thích hợp. Khi restore cần tuân thủ thứ tự ngược, giữ đúng `node-id` và kiểm tra quyền đọc/ghi; dữ liệu mới hơn snapshot có thể không nằm trong điểm khôi phục. Không sao chép mỗi `dbs/` rồi bỏ catalog/WAL. Thư mục `table-snapshots/` của Core có thể tái tạo khi restart và tài liệu không yêu cầu backup nó.

Dù quy trình tự động hóa thế nào, phải có **restore drill** trên môi trường độc lập và kiểm tra số liệu thực tế; file backup “đã tồn tại” chưa chứng minh tính khả dụng.

## 10. Kiểm tra thực tế: port mở chưa đủ, phải ghi và đọc lại

Bộ kiểm thử dưới đây dùng các đích giả định:

- InfluxDB 1.x: `http://127.0.0.1:8086`, database `observability`.
- InfluxDB 2.x OSS: `http://127.0.0.1:8086`, org `factory-org`, bucket `sensors`, token đã được cấp.
- InfluxDB 3 Core: `http://127.0.0.1:8181`, database `sensors`, token Core.

**Đây là ba môi trường độc lập; không chạy đồng thời v1/v2 cùng host port 8086.** Câu lệnh `curl` dùng cú pháp Bash/Linux/macOS; trên PowerShell, dùng `curl.exe` thay cho alias `curl` và điều chỉnh cách nối dòng/biến môi trường.

### 10.1. Health/version check theo phiên bản

```bash
# InfluxDB 1.x: HTTP API trên 8086.
curl -i "http://127.0.0.1:8086/ping"

# InfluxDB 2.x OSS: health endpoint trên 8086.
curl -i "http://127.0.0.1:8086/health"

# InfluxDB 3 Core: /ping cần token theo mặc định, dùng GET.
curl -i -X GET "http://127.0.0.1:8181/ping" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}"
```

**Kết quả cần hiểu:**

- `Connection refused`/timeout: sai bind, sai publish, firewall, container không chạy hoặc host DNS không đúng.
- `401/403`: kết nối mạng hoạt động nhưng **credential/quyền** không phù hợp; không giải bằng cách mở cổng thêm.
- HTTP trả trạng thái “healthy” không chứng minh engine có thể ghi xuống disk/object store hoặc dữ liệu không mất sau restart.
- Với **InfluxDB 3 Core**, endpoint `/ping` dùng **GET** và có version trong phản hồi; không dùng `HEAD /ping` rồi kết luận server hỏng vì Core có thể trả `404` cho HEAD.

### 10.2. Ghi một điểm có timestamp cố định

Dữ liệu ví dụ là cảm biến `sensor_id=s01` đo 28.4°C tại `2026-12-01T10:00:00Z`, Unix epoch **1796119200 giây**.

**V1 OSS** (database phải được tạo trước, cấu hình auth tùy hệ thống):

```bash
curl -i -X POST \
  "http://127.0.0.1:8086/write?db=observability&precision=s" \
  --data-binary 'sensor_temp,site=hcm,sensor_id=s01 value_c=28.4 1796119200'
```

**V2 OSS** (bucket/org và token đã có):

```bash
curl -i -X POST \
  "http://127.0.0.1:8086/api/v2/write?org=factory-org&bucket=sensors&precision=s" \
  -H "Authorization: Token ${INFLUXDB2_TOKEN}" \
  --data-binary 'sensor_temp,site=hcm,sensor_id=s01 value_c=28.4 1796119200'
```

**V3 Core** (database/token Core đã có):

```bash
curl -i -X POST \
  "http://127.0.0.1:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --data-binary 'sensor_temp,site=hcm,sensor_id=s01 value_c=28.4 1796119200'
```

Trong v1/v2, tham số thời gian giây là `precision=s`; native v3 Core dùng `precision=second`. Chọn sai precision có thể ghi dữ liệu về gần năm 1970 hoặc gây lỗi timestamp. Không suy “write 204 thành công” là nghĩa các điểm đã ở đúng khoảng hiển thị trên dashboard.

### 10.3. Đọc lại điểm đúng khoảng thời gian

**InfluxQL v1** (trên database `observability`):

```sql
SELECT "value_c" FROM "sensor_temp"
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:01:00Z'
  AND "sensor_id" = 's01'
```

**Flux v2** (trên bucket `sensors`):

```flux
from(bucket: "sensors")
  |> range(start: 2026-12-01T09:59:00Z, stop: 2026-12-01T10:01:00Z)
  |> filter(fn: (r) =>
    r._measurement == "sensor_temp" and
    r._field == "value_c" and
    r.sensor_id == "s01"
  )
```

**SQL v3 Core**:

```sql
SELECT time, site, sensor_id, value_c
FROM sensor_temp
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:01:00Z'
  AND sensor_id = 's01'
ORDER BY time
```

Chạy query bằng API/CLI đúng thế hệ. **Không** gửi Flux sang InfluxDB 3 Core. Kết quả tối thiểu cần có giá trị `28.4` tại đúng `2026-12-01T10:00:00Z` trong database/bucket được chỉ định. Vì điểm mang ngày lịch sử cố định, query `now() - 15m` ở ngày khác **không thấy** điểm; retention quá ngắn cũng có thể loại điểm khỏi query. Trong thử nghiệm production hãy chọn mốc gần hiện tại hoặc khoảng lịch sử còn retention, và không dùng test này để kết luận write đã thất bại khi chỉ query sai khoảng thời gian.

### 10.4. Xác minh tồn tại sau restart và recreate

1. Ghi điểm thử với timestamp/tag **có thể truy vấn lại** và ghi nhận kết quả query.
2. Kiểm tra các volume/bind mount và node ID: dùng `docker compose config` cùng `docker inspect` để đối chiếu đường dẫn host/container và quyền ghi.
3. **Restart dịch vụ** theo quy trình của hệ thống; chạy cùng query với khoảng thời gian cố định. PASS nếu điểm vẫn còn và metadata (bucket/database, quyền) hợp lệ.
4. **Tạo lại container** với cùng volumes và cấu hình (không xóa volume); chạy query lần nữa, kiểm tra dashboard/Telegraf.
5. Thực hiện **restore từ backup** trên môi trường khác và query tương tự. Đây mới là bằng chứng backup sử dụng được khi mất volume chính.

Nếu test thử dữ liệu quá cũ so với retention đã cấu hình, dữ liệu có thể không xuất hiện dù volume hoạt động. Hãy chọn thời gian trong retention, hoặc một database/bucket test có chính sách phù hợp.

## 11. Kết nối Telegraf theo đúng cổng và phiên bản

Telegraf chọn HTTP URL **theo nơi Telegraf đang chạy**, không theo host đang chạy browser. Với một agent độc lập trên Docker network:

| Telegraf chạy ở đâu? | InfluxDB đích | URL thường dùng |
|---|---|---|
| Trực tiếp trên cùng host | 2.x, host publish 8086 | `http://127.0.0.1:8086` |
| Trong cùng Compose network | service `influxdb2` | `http://influxdb2:8086` |
| Trực tiếp trên host | 3 Core, host publish 8181 | `http://127.0.0.1:8181` |
| Trong cùng Compose network | service `influxdb3-core` | `http://influxdb3-core:8181` |
| Trên máy khác qua proxy/TLS | bất kỳ | `https://influx.example.internal` (cổng proxy, auth và DNS thực tế) |

### 11.1. InfluxDB 2.x OSS với Telegraf

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://influxdb2:8086"]
  token = "${INFLUXDB2_TOKEN}"
  organization = "factory-org"
  bucket = "sensors"
```

Nếu chạy Telegraf **trên host** thay vì container cùng network, đổi `urls` thành URL host đã publish. `token` phải có quyền ghi vào bucket, không nhất thiết là token toàn quyền. Plugin `inputs.cpu` tạo metrics CPU; để lưu cảm biến MQTT, thay/bổ sung input `mqtt_consumer` và parser timestamp/schema phù hợp.

### 11.2. InfluxDB 3 Core với Telegraf native v3

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3-core:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "sensors"
```

Output `influxdb_v3` được hỗ trợ trong Telegraf phiên bản mới (từ 1.38). Core cũng có endpoint ghi tương thích v1/v2, nhưng điều đó **không** khiến organization/bucket v2 hay Flux query trở thành tài nguyên/ngôn ngữ quản trị của Core. Đối với agent cũ, chọn plugin output/API tương thích theo tài liệu chính thức và thử write/readback.

### 11.3. Phát hiện mạng sai hay storage sai

- Telegraf báo `connect: connection refused`: kiểm tra DNS/port/publish/bind và container network.
- Telegraf báo `401/403`: kiểm tra token và phạm vi quyền.
- Telegraf báo `400`: kiểm tra line protocol, database/bucket, timestamp precision, kiểu fields, hành vi batch.
- HTTP write thành công nhưng query trống: kiểm tra **đích ghi, khoảng thời gian, retention, ngôn ngữ query, token đọc** trước khi quyết định mất dữ liệu.
- Đã có điểm trước restart nhưng mất sau recreate: đối chiếu **volume mounts, host path, Compose project name, `--node-id`, server version và filesystem ownership**.

## 12. Những lỗi vận hành thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hành động xác minh |
|---|---|---|
| Vừa thay container, UI v2 đòi setup lại | Named volume khác, thiếu `/var/lib/influxdb2` hoặc metadata Bolt/SQLite không được giữ | So sánh volume mounts cũ/mới; kiểm tra data root và backup. |
| InfluxDB 1.x thấy TSM files nhưng không có database | Mất thư mục `meta` hoặc metadata không tương ứng dữ liệu | Restore metadata+data+WAL theo quy trình v1, không tự tạo DB rồi nhét TSM files. |
| Core chạy nhưng “không thấy” DB cũ | `--data-dir` đổi hoặc `--node-id` đổi | Kiểm tra prefix `<node_id>/` trong object store, dùng lại định danh và quyền cũ. |
| Core lỗi `Permission denied` | Bind mount host không cho UID/GID container ghi | Kiểm tra ownership/ACL đúng thư mục mount, không đổi quyền cả hệ thống. |
| Core dùng `--object-store memory` | Dữ liệu chỉ ở RAM, biến mất khi tiến trình tắt | Dùng `file` hoặc object store bền vững. |
| Container Up, Telegraf timeout | Sai địa chỉ bind/publish/firewall hoặc dùng `localhost` trong container | Kiểm tra host vs container DNS và cổng. |
| Không đủ dung lượng | WAL, TSM/Parquet, compaction, snapshots, backup local chiếm disk | Giám sát capacity/inodes, retention, lịch compact, backup riêng. |
| Ghi thành công nhưng dashboard không hiển thị | Timestamp sai đơn vị, query ngoài retention, sai database/bucket | Query theo thời gian cố định và verify schema/precision. |
| Core `/ping` HEAD trả 404 | Endpoint Core yêu cầu GET/POST, không dùng HEAD | Thử `GET /ping` có auth. |
| Sau restore Core chỉ còn dữ liệu cũ | Backup snapshot/WAL/catalog không nhất quán hoặc RPO kỳ vọng khác | Đọc log restore, kiểm tra backup order và khôi phục tại snapshot nhất quán. |

### 12.1. Giám sát thiết yếu

Đặt cảnh báo ít nhất trên:

- **Storage:** disk bytes/free, inode, latency đọc/ghi, lỗi filesystem hoặc object store; dung lượng tăng bất thường do retry và retention.
- **WAL/engine:** độ trễ flush/compaction, lỗi ghi, backlog và số lần retry, tốc độ ingest.
- **Network:** latency HTTP, error rate 4xx/5xx, timeout, TLS/token expiration, health trạng thái dịch vụ.
- **Data freshness:** độ tuổi của mẫu gần nhất từ sensor/host/service, độ trễ giữa event time và time nhận.
- **Backup:** thời điểm bản backup hợp lệ gần nhất, dung lượng backup, thử restore định kỳ, RPO thực tế.
- **Query:** truy vấn chậm hoặc thất bại, số panel trống, alert không cập nhật sau restart.

Trong các bản khác nhau, metrics nội bộ/endpoint giám sát có thể đổi. Cần xem tài liệu sản phẩm cụ thể; không mặc định cùng một endpoint monitoring cho v1, v2, Core và Cloud.

## 13. Bài tập thực hành có lời giải

### Bài tập 1 — Port mapping

Một Compose v2 có:

```yaml
services:
  influxdb2:
    ports:
      - "127.0.0.1:18086:8086"
```

**Hỏi:** Telegraf chạy trên **host** truy cập URL nào? Telegraf chạy **trong Compose network** truy cập URL nào? Cổng InfluxDB bên trong container có đổi thành 18086 không?

**Lời giải:** trên host `http://127.0.0.1:18086`; trong Compose network `http://influxdb2:8086`; cổng server/container **vẫn là 8086**, host port chỉ là ánh xạ. Nếu Telegraf trong container dùng `localhost:18086`, nó đang gọi chính container của mình và thường thất bại.

### Bài tập 2 — Chọn volume cho v2

Một đội chỉ mount:

```yaml
volumes:
  - ./storage:/var/lib/influxdb2/engine/data
```

**Hỏi:** đã bảo toàn dữ liệu bền vững chưa?

**Lời giải:** **Chưa đủ**. Metadata Bolt/SQLite và engine WAL không nằm trong mount này. Nên mount **toàn bộ `/var/lib/influxdb2`** (và config CLI ở `/etc/influxdb2` nếu dùng Docker Hub image) để giữ tính nhất quán khi tạo lại container. Dù đã đủ mount, vẫn cần backup độc lập.

### Bài tập 3 — Core “mất dữ liệu” sau thay node ID

Lần đầu InfluxDB 3 Core chạy:

```bash
influxdb3 serve --node-id node0 --object-store file --data-dir /srv/influx3
```

Sau restart đổi thành `--node-id node1` và server không thấy database cũ.

**Lời giải:** dữ liệu cũ nằm trong prefix `/srv/influx3/node0/`, còn server mới tìm prefix `node1/`. Kiểm tra file/đường dẫn một cách read-only, khởi động lại với **node ID phù hợp** và volume cũ; không tự di chuyển rời rạc các file catalog/WAL. Dựng instance mới cần kế hoạch migration/restore rõ ràng.

### Bài tập 4 — Volume khác backup như thế nào?

Một đội lưu Core trên một bind mount `/data/influx3`, và mỗi đêm `cp` riêng thư mục Parquet `dbs/` vào một thư mục khác **trên cùng ổ đĩa**.

**Lời giải:** bind mount giúp persistence qua restart, nhưng bản sao có thể mất cùng ổ đĩa; đồng thời backup chỉ có `dbs/` thiếu **catalog/WAL/snapshots/checkpoint** và có thể không nhất quán. Hãy dùng hướng dẫn backup Core với thứ tự object files đúng, giữ backup ở failure domain khác, định kỳ restore thử trên node riêng.

### Bài tập 5 — Kiểm thử đúng cửa sổ

Đội ghi một điểm với timestamp epoch giây `1796119200` vào Core và `precision=second`, nhận HTTP thành công. Dashboard query `now() - 15 minutes` vào một ngày khác và trống. Có phải volume lỗi?

**Lời giải:** **Chưa thể kết luận**. `1796119200` là **2026-12-01T10:00:00Z**. Phải query cửa sổ chứa timestamp này và kiểm tra retention/database; sau đó mới làm bài test restart/recreate. Đây là lý do cần phân biệt timestamp, schema, HTTP write success với persistence.

### Bài tập 6 — Thiết kế hệ thống cho cảm biến phải sống qua outage

Yêu cầu: 500 cảm biến gửi mỗi 10 giây; hệ thống phải chịu restart container, mất mạng 30 phút và downtime host một ngày, đồng thời xem lại dữ liệu 30 ngày.

**Gợi ý đáp án:**

1. Chọn InfluxDB 2.x OSS hoặc 3 Core theo quy trình đang vận hành; đặt host bind/volumes hoặc object store bền vững, retention raw đủ 30 ngày và dự phòng khả năng backfill.
2. Cấu hình Telegraf/gateway có buffer và retry phù hợp; giữ **timestamp đo** khi replay sau mất mạng, kiểm tra queue và quyền ghi.
3. Tách lịch backup theo RPO/RTO mong muốn; không phụ thuộc duy nhất vào host disk.
4. Kiểm tra alert **no-data/freshness** riêng với alert nhiệt độ vượt ngưỡng.
5. Diễn tập restart, recreate, restore và mất mạng; kiểm tra cả dữ liệu đến muộn và dashboard không tạo giá trị giả.

## 14. Checklist vận hành trước khi bàn giao

- [ ] Ghi rõ **đúng sản phẩm và phiên bản** (InfluxDB 1.x, 2.x OSS hay 3 Core); image tag được pin cho môi trường ổn định.
- [ ] Kiểm tra cổng HTTP API, địa chỉ bind, host mapping, DNS service, firewall, TLS.
- [ ] Chỉ công bố cổng cần thiết; đặc biệt bảo vệ bước tạo operator token ban đầu của 3 Core.
- [ ] Đối chiếu **đường dẫn thực tế**: 1.x `meta/data/wal`; 2.x `engine/Bolt/SQLite`; 3 Core `object store + node-id`.
- [ ] Mount đúng vùng dữ liệu trước khi ghi production; có quyền ghi của user trong container.
- [ ] Giữ cố định `--node-id`, `--data-dir` của Core và project/volume name trong Compose.
- [ ] Không dùng `memory` object store ở Core nếu cần lưu sau restart.
- [ ] Ghi/readback một điểm có timestamp rõ, query đúng database và đúng ngôn ngữ.
- [ ] Test restart **và recreate** container không xóa volume; test restore từ backup độc lập.
- [ ] Cấp quyền Telegraf theo mức tối thiểu và xác minh URL theo nơi agent chạy.
- [ ] Giám sát storage capacity, lỗi ghi/flush/compaction, data freshness, query và backup.
- [ ] Kiểm tra retention và luồng replay dữ liệu đến muộn trước khi bật cảnh báo/rollup.

## 15. Ghi nhớ

Cổng **8086** thường thuộc InfluxDB **1.x/2.x OSS**, còn **8181** là HTTP mặc định của **InfluxDB 3 Core**. Nhưng số port chỉ giúp kết nối; **dữ liệu bền vững phụ thuộc nơi server thực sự lưu metadata, WAL và các file/objects của engine**. Với v1 cần bảo toàn `meta/data/wal`; v2 cần `engine + influxd.bolt + influxd.sqlite`; với Core cần object store bền vững, prefix node ID ổn định, catalog/WAL/Parquet nhất quán.

**Một triển khai được coi là sẵn sàng chỉ khi vượt qua cả ba lớp kiểm thử:** **kết nối được**, **ghi và truy vấn đúng dữ liệu**, **khôi phục được sau sự cố**. Persistent volume là điều kiện để data sống qua restart, còn backup và restore drill mới chứng minh khả năng hồi phục khi storage hỏng.

## Tài liệu InfluxData chính thức

1. InfluxDB 1.x — *Ports*, HTTP 8086 và backup RPC 8088: https://docs.influxdata.com/influxdb/v1/administration/ports/
2. InfluxDB 1.x — *Configuration*, `meta.dir`, `data.dir`, `wal-dir`: https://docs.influxdata.com/influxdb/v1/administration/config/
3. InfluxDB 1.x — *Backup and restore*: https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/
4. InfluxDB 2.x OSS — *File system layout*, Engine/Bolt/SQLite: https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/
5. InfluxDB 2.x OSS — *Configure InfluxDB*, bind/engine/metadata paths: https://docs.influxdata.com/influxdb/v2/reference/config-options/
6. InfluxDB 2.x OSS — *Install using Docker Compose*: https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/
7. InfluxDB 2.x OSS — *Backup and restore*: https://docs.influxdata.com/influxdb/v2/admin/backup-restore/
8. InfluxDB 3 Core — *Set up*, node-id, file/object store, Docker paths, port và token bootstrap: https://docs.influxdata.com/influxdb3/core/get-started/setup/
9. InfluxDB 3 Core — *Configuration options*, `--data-dir`, `--node-id`, `--http-bind`: https://docs.influxdata.com/influxdb3/core/reference/config-options/
10. InfluxDB 3 Core — *Admin tokens*: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/
11. InfluxDB 3 Core — *Server information*, `/ping`, `/health`: https://docs.influxdata.com/influxdb3/core/api/server-information/
12. InfluxDB 3 Core — *Back up and restore*, object store layout và copy order: https://docs.influxdata.com/influxdb3/core/admin/backup-restore/
13. InfluxDB 3 Core — *Install and Docker tags*: https://docs.influxdata.com/influxdb3/core/install/
14. InfluxDB 3 Core — *Telegraf*, v1/v2 compatibility và v3 native: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
