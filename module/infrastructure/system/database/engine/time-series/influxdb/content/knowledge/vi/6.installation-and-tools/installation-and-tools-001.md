# Chuẩn bị môi trường và kiểm tra yêu cầu của phiên bản đã chọn

> **Chương:** Cài đặt và công cụ. **Mô-đun:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài hướng dẫn chuẩn bị môi trường cho việc lưu và truy vấn dữ liệu chuỗi thời gian InfluxDB phục vụ metrics, cảm biến và sự kiện. Ví dụ thực hành chính dùng **InfluxDB OSS 2.x**, CLI `influx`, **Flux** và **Telegraf**; phần so sánh InfluxDB 3 Core được tách riêng để tránh nhầm phiên bản.

Chạy được container chưa chứng minh một hệ thống đã sẵn sàng học và vận hành InfluxDB. Có thể máy đang chạy nhầm thế hệ, mở cổng ra mạng ngoài, dùng CLI không phù hợp, thiếu volume bền vững hoặc có token không đọc được bucket. Mục đích của bước chuẩn bị là **xác nhận phiên bản và yêu cầu**, **kiểm tra máy và kết nối**, rồi **thực hiện phép thử ghi → truy vấn → khởi động lại** với kết quả rõ ràng.

## 1. Bạn cần đạt được gì?

Sau bài này, bạn có thể:

1. Phân biệt bản **InfluxDB OSS 1.x**, **OSS 2.x**, **InfluxDB 3 Core**, **3 Enterprise** và dịch vụ Cloud theo nhu cầu truy vấn.
2. Xác minh **OS, kiến trúc CPU, Docker/Compose, RAM, disk, quyền truy cập, port và đồng hồ hệ thống**.
3. Hiểu server `influxd`, CLI `influx`, UI/API, Telegraf và query language **Flux** trong InfluxDB 2.x; không nhầm với `influxdb3`.
4. Tạo lab InfluxDB OSS 2.x với **Docker Compose** và **named volumes**, khởi tạo org/bucket/token và kiểm tra health.
5. Ghi điểm bằng **line protocol**, truy vấn lại qua **Flux**, gửi một metric với Telegraf, kiểm tra persistence sau restart.
6. Phác thảo sizing theo số point, cardinality, retention; đánh giá điều kiện **GO/NO-GO** cho môi trường thực.
7. Xử lý các lỗi nhầm port, tag Docker, precision, quyền token, truy vấn sai phiên bản và nhầm hostname khi Telegraf ở container.

## 2. Chốt dòng sản phẩm trước khi tải phần mềm

Các thế hệ InfluxDB có mô hình và giao diện khác nhau. Không chọn một image chỉ vì tên của nó có chữ `latest`; hãy xem sản phẩm đang triển khai, ngôn ngữ truy vấn, mục tiêu học tập và tính năng thực tế.

| Phiên bản/sản phẩm | Tổ chức dữ liệu | Truy vấn | Công cụ/điểm truy cập | Phù hợp khi |
|---|---|---|---|---|
| **InfluxDB OSS 1.x** | Database và retention policy | InfluxQL; một số bản/cấu hình có Flux | CLI/API kiểu v1 | Bảo trì hệ cũ, cần kế hoạch migration |
| **InfluxDB OSS 2.x** | **Organization → bucket**; token cho quyền đọc/ghi | **Flux**; InfluxQL qua đường tương thích khi cấu hình | `influxd`, CLI `influx`, HTTP **8086**, `/api/v2/write` và `/api/v2/query` | Học bucket, Flux, dashboard/task của 2.x |
| **InfluxDB 3 Core** | Database, tables/columns, object/file storage | **SQL/InfluxQL**, **không hỗ trợ Flux** | CLI **`influxdb3`**, HTTP mặc định **8181**, API 3.x | Triển khai mới khi giới hạn Core đáp ứng workload |
| **InfluxDB 3 Enterprise** | Engine 3.x cùng các chức năng Enterprise | SQL/InfluxQL | Bộ công cụ/API 3.x | Có yêu cầu mở rộng/HA/truy vấn lịch sử phù hợp tính năng Enterprise |
| **InfluxDB Cloud** | Do nhà cung cấp quản lý; nhiều thế hệ sản phẩm | Tùy đúng gói Cloud | URL, token, API theo dịch vụ | Muốn tránh tự vận hành server nhưng vẫn cần xác minh phiên bản API |

**Lựa chọn cho bài lab:** **InfluxDB OSS 2.10.1** là **bản ví dụ được ghim cụ thể** để minh họa InfluxDB 2.x và Flux. Trước khi dùng thực tế, kiểm tra bản vá, tính tương thích và quy trình nâng cấp của bản đang được hỗ trợ. Không sao chép toàn bộ lệnh của bài này sang 3 Core chỉ vì tên InfluxDB tương tự.

**Điều kiện quan trọng của 3 Core:** tài liệu hiện hành nêu giới hạn khoảng thời gian truy vấn xấp xỉ **72 giờ** trong một query, nên workload cần query trực tiếp 90 ngày phải kiểm tra lại nhu cầu hoặc đánh giá sản phẩm khác như 3 Enterprise. **Khả năng giữ dữ liệu** và **khả năng hỏi một query dài** là hai câu hỏi riêng.

### Phiếu chốt môi trường, dùng trước cài đặt

```text
Sản phẩm: InfluxDB OSS 2.x
Bản ví dụ: 2.10.1 (ghim patch, kiểm tra lại trước sản xuất)
Truy vấn: Flux
OS host: ....................
CPU arch: amd64 / arm64 / khác
Chế độ: Docker Engine + Compose; Linux container
Địa chỉ lab: http://127.0.0.1:8086
Dữ liệu: named volume /var/lib/influxdb2
Cấu hình: named volume /etc/influxdb2
Organization: lab-ops
Bucket: lab_raw; retention: 7d
Collector: Telegraf; outputs.influxdb_v2
CLI: influx CLI 2.x, xác minh riêng với server
Tiêu chí thành công: version + health + auth + write + query + restart
```

Tên và retention trên là **mẫu lab**; không suy ra chúng là metadata hay chính sách của một tổ chức cụ thể.

## 3. Các thành phần và trách nhiệm

```mermaid
flowchart LR
  S["Sensor / ứng dụng / OS"] --> T["Telegraf input/parser"]
  T -->|"line protocol"| W["InfluxDB 2.x /api/v2/write"]
  C["CLI influx / UI / client"] --> A["HTTP API :8086"]
  A --> W
  A --> Q["/api/v2/query (Flux)"]
  W --> B["Bucket trong organization"]
  B --> Q
  Q --> V["Bảng kết quả / dashboard / alert"]
  D["Docker named volumes"] -. "data + config bền vững" .-> B
```

| Thành phần | Nhiệm vụ | Không nên nhầm |
|---|---|---|
| **`influxd`** | Tiến trình server InfluxDB OSS 2.x | Cài CLI thành công **không có nghĩa server đã chạy** |
| **`influx`** | CLI 2.x: quản lý bucket, token, query, write | `influx version` là version **client**, không phải server |
| **Telegraf** | Thu, chuẩn hóa và gửi metrics tới InfluxDB | `--test` in dữ liệu nhưng **không ghi output** |
| **Flux** | Ngôn ngữ query/pipeline của 2.x | Không chạy trực tiếp trong InfluxDB 3 Core |
| **Docker/Compose** | Container, cổng mạng, volume và vòng đời | Restart không thay thế backup/restore |
| **API token** | Xác thực, phân quyền theo tài nguyên | Một token write-only không mặc nhiên có quyền query |

**Lưu ý:** các gói **InfluxDB OSS 2.x server (`influxd`)** và **CLI `influx`** được đóng gói/đánh phiên bản riêng. Khi cài native, CLI có thể cần cài thêm. Khi dùng image Docker OSS 2.x, có thể kiểm tra các lệnh bên trong image nhưng luôn xác minh chúng thực sự tồn tại trong tag đã chọn.

## 4. Kiểm tra hệ điều hành, CPU và Docker

### 4.1 OS và kiến trúc

Kiểm tra chính xác Linux distro/Windows/macOS cùng **amd64/x86_64** hay **arm64/aarch64**. Docker Desktop trên Windows/macOS thường chạy image Linux trong VM hoặc WSL2; đó không phải native binary Windows/macOS. Đối chiếu platform của image, quyền triển khai, filesystem và các trường hợp như Raspberry Pi 64-bit trước khi quyết định.

**Linux/macOS, trên host:**

```bash
uname -s
uname -m
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

**Kiểm tra thêm trên Linux:**

```bash
cat /etc/os-release
free -h
df -h .
df -i .
```

`free` là lệnh Linux; khi dùng macOS kiểm tra RAM bằng công cụ hệ thống tương ứng. `df -h` xem dung lượng, `df -i` xem inode nếu filesystem hỗ trợ.

**PowerShell trên Windows:**

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, OSArchitecture, FreePhysicalMemory
Get-CimInstance Win32_Processor | Select-Object Name, AddressWidth
Get-PSDrive -PSProvider FileSystem
wsl --status
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

`wsl --status` hữu ích nếu dùng WSL2/Docker Desktop trên Windows. `docker version` phải cho thấy **daemon/server Docker có thể truy cập**, không chỉ client đã cài. Kiểm tra Docker Desktop đang dùng chế độ Linux container để chạy image Linux.

### 4.2 Checklist phụ thuộc

| Hạng mục | Cách kiểm tra | Điều kiện đạt |
|---|---|---|
| OS và CPU | `uname -m`/OS info, tags Docker | Có binary/image hỗ trợ kiến trúc |
| Docker Engine | `docker version` và `docker info` | Client kết nối daemon được |
| Compose plugin | `docker compose version` | Chạy được Compose v2 |
| RAM/CPU | Công cụ OS và giới hạn Docker VM | Có tài nguyên cho ghi, query, indexing, compaction |
| Disk | `df -h`/PowerShell, quyền volume | Đủ chỗ cho raw, WAL/index, compaction và backup |
| Network | Cổng 8086/8181, DNS, firewall, proxy | Không bị chiếm cổng; endpoint đúng |
| Clock | Đồng bộ UTC/NTP và timestamp sensor | Có cơ chế kiểm tra drift |
| Secrets | Token lưu ở secret manager/quyền phù hợp | Không lộ token vào repo/log |
| Data persistence | Bind mount hoặc named volumes | Data/config còn sau restart |
| Truy vấn | Flux/SQL đúng phiên bản | Kết quả smoke test đúng |

**Không tự công bố một con số RAM/CPU/disk “tối thiểu cho mọi InfluxDB”.** Những con số đủ dùng phụ thuộc số series, lượng ghi, retention, nén, truy vấn đồng thời, downsampling và SLA. Bản lab chỉ là điểm xuất phát; production phải benchmark workload gần thực tế.

## 5. Ước lượng dung lượng trước khi khởi chạy

Giả sử hệ thống có **120 cảm biến**, mỗi cảm biến ghi **một point chứa ba field mỗi 10 giây**:

\[
N_\mathrm{point/day}=120\times\frac{86400}{10}=1\,036\,800.
\]

Với dữ liệu đủ mẫu:

- **Khoảng 1,04 triệu point/ngày**;
- **Khoảng 3,11 triệu giá trị field/ngày**;
- **Khoảng 7,26 triệu point/7 ngày** trước khi tính dữ liệu host/Telegraf hoặc nguồn khác.

Đây là **số điểm danh nghĩa**, không phải kích thước disk. Dung lượng thực còn phụ thuộc cardinality của tag/field key, độ nén, WAL, index, shard, dữ liệu trùng, compaction và cấu hình lưu trữ. Tăng sampling từ 10 giây lên 1 giây làm điểm danh nghĩa tăng **10 lần**, và phải đánh giá lại tải ghi.

Trước khi triển khai production, xác định:

1. `point/s` và peak/burst `point/s` của mọi nguồn; tránh nhầm số point với số giá trị field.
2. Series cardinality theo measurement/tag/field: không đặt timestamp, request ID, UUID duy nhất của mỗi mẫu thành tag nếu không cần.
3. Retention raw, retention rollup; tính đến task tổng hợp, dữ liệu đến muộn và backup.
4. Dư địa CPU/RAM/disk/IO cho compaction và truy vấn rộng.
5. Một bài ingest thử đại diện, có đo write/query latency và dung lượng thực tế, mới quyết định sizing cuối.

## 6. Kiểm tra port, DNS và thời gian

| Mục | InfluxDB OSS 2.x | InfluxDB 3 Core |
|---|---|---|
| Port HTTP mặc định | **8086** | **8181** |
| URL local ví dụ | `http://127.0.0.1:8086` | `http://127.0.0.1:8181` |
| Ngôn ngữ query chính | Flux | SQL/InfluxQL |
| Endpoint query ví dụ | `/api/v2/query` | API truy vấn của 3.x |
| Endpoint write ví dụ | `/api/v2/write` | API ghi 3.x hoặc tương thích |
| CLI | `influx` | `influxdb3` |

**Kiểm tra listener trên Linux:**

```bash
ss -ltn
```

**Trên PowerShell:**

```powershell
Get-NetTCPConnection -LocalPort 8086 -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 8181 -ErrorAction SilentlyContinue
```

Port đang mở không chứng minh đó là InfluxDB. Hãy kiểm tra image/container/process và API health. Trong lab, chỉ publish port host lên **`127.0.0.1`**; khi cần truy cập từ xa, thêm firewall và TLS/reverse proxy trước khi mở rộng bind.

**Timestamp:** thời điểm sensor đo có thể khác thời điểm Telegraf thu thập và server ghi. Đồng bộ UTC/NTP giữa các thành phần. API 2.x hiểu epoch timestamp số theo **nanoseconds** nếu không khai báo precision; epoch giây cần `precision=s`. Nếu không gửi timestamp, server 2.x dùng thời gian tiếp nhận và không giữ được event time gốc nếu nguồn đo trước đó.

**Hostname trong container:** từ Telegraf container, `localhost:8086` trỏ về chính Telegraf container. Nếu hai service cùng Compose network, URL InfluxDB là **`http://influxdb2:8086`**, trong khi Telegraf chạy native trên host lab dùng **`http://127.0.0.1:8086`**.

## 7. Lab bằng Docker Compose: InfluxDB OSS 2.x

### 7.1 Tạo Compose với version được ghim

Ví dụ **`compose.yaml`** trên máy của người học, sử dụng một image OSS 2.x có tag cụ thể (`2.10.1`):

```yaml
services:
  influxdb2:
    image: influxdb:2.10.1
    ports:
      - "127.0.0.1:8086:8086"
    volumes:
      - influxdb2-data:/var/lib/influxdb2
      - influxdb2-config:/etc/influxdb2
    restart: unless-stopped

volumes:
  influxdb2-data:
  influxdb2-config:
```

`influxdb:2.10.1` là bản ví dụ được ghim nhằm tái hiện lab. Không dùng `influxdb:latest` để đảm bảo lâu dài cùng hành vi; hãy xác nhận danh sách tags và bản vá được hỗ trợ trước triển khai thực.

`/var/lib/influxdb2` giữ dữ liệu, `/etc/influxdb2` giữ cấu hình trong image 2.x; **named volumes** giúp tồn tại sau khi container được recreate. Mapping host `127.0.0.1:8086:8086` chỉ cho phép truy cập từ host loopback; muốn truy cập mạng khác cần thiết kế bảo mật bổ sung.

### 7.2 Kiểm tra và khởi động

Chạy trong thư mục của người học có `compose.yaml` (Bash hoặc terminal hỗ trợ Docker):

```bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 80 influxdb2
```

Kỳ vọng: Compose hợp lệ, image tải được, container đang chạy và logs không chứa lỗi khởi tạo. Nếu thất bại, dừng ở đây và chẩn đoán Docker daemon, kiến trúc, quyền volume hoặc cổng bị chiếm.

**Xác minh server và CLI trong container:**

```bash
docker compose images
docker compose exec influxdb2 influxd version
docker compose exec influxdb2 influx version
```

`influxd version` cho biết **server**; `influx version` cho biết **CLI client**. Hai số phiên bản có thể khác nhau vì gói được đánh phiên bản riêng. Nếu dùng native installer, phải kiểm tra độc lập theo cùng nguyên tắc.

### 7.3 Health check ban đầu

**Bash:**

```bash
curl -i http://127.0.0.1:8086/health
```

**PowerShell:**

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8086/health"
```

Với OSS 2.x, `GET /health` trả **HTTP 200** khi instance healthy. Phiên bản có tính năng hardening có thể che một phần response như version/commit với người không có quyền; để kiểm tra bản server hãy dùng `influxd version` hoặc tag image thực tế.

**HTTP 200 không chứng minh** token, bucket, đường ghi/truy vấn, dữ liệu bền vững. Tiếp tục các bước dưới.

### 7.4 Initial setup bằng UI 2.x

Truy cập **`http://127.0.0.1:8086`** trên host, làm theo bước setup ban đầu của **InfluxDB OSS 2.x**:

1. Chọn **Get Started**, thiết lập username và mật khẩu ban đầu.
2. Đặt organization ví dụ **`lab-ops`**.
3. Tạo bucket đầu tiên **`lab_raw`**, retention **7 ngày** cho dữ liệu thử hiện tại.
4. Lưu operator/admin token và credentials vào nơi quản lý bí mật; tạo token quyền ít hơn cho client thu thập và dashboard.
5. Ghi lại địa chỉ server, org, bucket, retention và quyền token để phục vụ kiểm tra.

Nếu dùng image Docker với `DOCKER_INFLUXDB_INIT_*` thì initial setup có thể được thực hiện tự động. **Không ghim token thật trong Compose file được commit**; tham khảo Compose secrets và biến `DOCKER_INFLUXDB_INIT_*_FILE` của image OSS 2.x. Với volumes đã thiết lập, restart container **không tự chạy setup lại**.

Trong InfluxDB OSS **2.9.0 trở lên**, việc băm token được bật mặc định: **không trông chờ đọc lại nguyên văn token đã mất**. Khi cần, cấp mới và luân chuyển token theo quyền phù hợp.

## 8. Kiểm tra CLI, API và xác thực trên OSS 2.x

### 8.1 CLI trên host

Server `influxd` và CLI `influx` **không phải cùng binary**. Nếu muốn chạy CLI trên host, cài `influx` 2.x từ nguồn chính thức cho OS/CPU đã chọn. Kiểm tra:

```bash
influx version
influx ping
```

`influx ping` chỉ kiểm tra kết nối; **không** chứng minh token có quyền ghi/đọc.

**Bash** (dùng token đã cấp đúng quyền):

```bash
export INFLUX_HOST="http://127.0.0.1:8086"
export INFLUX_ORG="lab-ops"
export INFLUX_TOKEN="THAY_BANG_TOKEN_HOP_LE"

influx bucket list --org "$INFLUX_ORG"
```

**PowerShell**:

```powershell
$env:INFLUX_HOST = "http://127.0.0.1:8086"
$env:INFLUX_ORG = "lab-ops"
$env:INFLUX_TOKEN = "THAY_BANG_TOKEN_HOP_LE"

influx bucket list --org $env:INFLUX_ORG
```

Trong hệ thống thực, cấp token qua secret store hoặc cơ chế an toàn, tránh token trong shell history, screenshot, log và source control. Token write-only của Telegraf không dùng để đọc bucket; query phải dùng token read hợp lệ.

### 8.2 Smoke test: ghi bằng line protocol

Bằng **CLI Bash**, ghi một point *không có timestamp* để server gán giờ hiện tại; tránh mốc năm cũ ngoài retention 7 ngày:

```bash
influx write --org "$INFLUX_ORG" --bucket lab_raw \
  'lab_check,source=cli temperature_c=28.5,check_ok=1i'
```

**PowerShell** có thể dùng một dòng:

```powershell
influx write --org $env:INFLUX_ORG --bucket lab_raw 'lab_check,source=cli temperature_c=28.5,check_ok=1i'
```

Dòng trên chứa measurement `lab_check`, tag `source=cli`, field float `temperature_c=28.5` và integer `check_ok=1i`. Khi bỏ timestamp, InfluxDB 2.x gán thời điểm nhận; với cảm biến thực cần truyền **timestamp sự kiện** nếu muốn bảo toàn thời gian đo.

**Truy vấn Flux bằng CLI Bash:**

```bash
influx query --org "$INFLUX_ORG" '
from(bucket: "lab_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "lab_check")
  |> filter(fn: (r) => r.source == "cli")
  |> filter(fn: (r) => r._field == "temperature_c")
'
```

Kỳ vọng: một hàng `_field=temperature_c`, `_value=28.5`, `_time` gần thời điểm ghi. Trên PowerShell có thể dán Flux vào Data Explorer của UI hoặc truyền chuỗi với cú pháp quote của PowerShell.

### 8.3 Thử HTTP API 2.x

**Bash**, ghi một point khác với tag `source=http`:

```bash
curl -i --request POST \
  "$INFLUX_HOST/api/v2/write?org=lab-ops&bucket=lab_raw&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'lab_check,source=http temperature_c=29.1'
```

Ghi thành công trả **HTTP 204 No Content**. Ở ví dụ này điểm không có timestamp nên `precision=s` không làm thay đổi thời gian ghi; nó minh họa quy tắc khi gửi epoch **giây** tường minh. Nếu gửi `1704067200` theo giây mà không đặt `precision=s`, API 2.x mặc định hiểu **nanoseconds**, khiến thời gian sai hoặc bị từ chối.

**Bash**, query bằng API để kiểm tra không cần CLI:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/query?org=lab-ops" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data-binary 'from(bucket: "lab_raw")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "lab_check")'
```

Kết quả Flux qua API mặc định là **annotated CSV**, có thể chứa dòng `#datatype`, `#group` và `#default`, **không phải** JSON thông thường.

### 8.4 Kiểm tra persistence

Chạy lệnh restart:

```bash
docker compose restart influxdb2
docker compose ps
docker compose logs --tail 40 influxdb2
```

Sau khi `/health` trở lại healthy, chạy lại query Flux từ mục 8.2. Các điểm `lab_check` phải còn trong bucket (và chưa hết retention). Việc restart kiểm tra **dữ liệu còn qua một lần khởi động lại**, chưa thay thế kiểm tra **backup và restore**. Không sử dụng `docker compose down -v` khi vẫn muốn giữ dữ liệu: cờ `-v` có thể xóa các volume Compose quản lý.

## 9. Chuẩn bị Telegraf và kiểm tra input/output riêng biệt

`Telegraf` là agent thu dữ liệu; `[[outputs.influxdb_v2]]` là output plugin cho InfluxDB OSS 2.x, khác với output cũ hoặc pipeline 3.x.

### 9.1 Kiểm tra version và cấu hình

```bash
telegraf version
```

Ví dụ **`telegraf.conf`** khi Telegraf chạy trên **host** và InfluxDB ở `127.0.0.1:8086`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "lab-ops"
  bucket = "lab_raw"
  token = "$INFLUX_TOKEN"
```

Telegraf nhận `INFLUX_TOKEN` từ biến môi trường process. Cấp **write-only token** đúng bucket nếu đã hoàn thành initial setup. `inputs.cpu` thu metrics CPU; nó **không** tự tạo dữ liệu cảm biến nhiệt độ. Muốn thu sensor cần input phù hợp (MQTT, HTTP, file, plugin chuyên dụng) và kiểm tra cấu trúc tags, fields, timestamp, đơn vị.

### 9.2 Hai cách kiểm tra khác nhau

```bash
# Kiểm tra input/parser, in metric lên console; KHÔNG ghi output.
telegraf --config telegraf.conf --test

# Thực hiện một vòng gồm cả output; ghi dữ liệu nếu cấu hình đúng.
telegraf --config telegraf.conf --once
```

Trong Telegraf, `--test` không chạy output plugins nên **không thể dùng để kết luận đã ingest thành công**. Với một số service input cần chờ dữ liệu push, thử `--test-wait` hoặc chạy đúng nguồn thật thay vì kỳ vọng point xuất hiện ngay.

### 9.3 Truy vấn xác nhận

Trong InfluxDB OSS 2.x, chạy Flux:

```flux
from(bucket: "lab_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_user")
```

Kỳ vọng có điểm CPU sau khi `--once` gửi thành công. Nếu chỉ `--test` thấy metric mà bucket không có dữ liệu, kiểm tra output URL/token/permissions và log Telegraf.

Nếu chạy **Telegraf trong container cùng Compose network**, thay URL:

```toml
urls = ["http://influxdb2:8086"]
```

Tên `influxdb2` là **service name** của Compose ở mục 7. Từ container khác, `localhost` không trỏ tới InfluxDB.

## 10. Nhánh chuẩn bị riêng khi chọn InfluxDB 3 Core

Dùng nhánh này **thay cho quy trình OSS 2.x** khi yêu cầu thực sự là SQL/InfluxQL trên engine 3.x. Trước khi triển khai, kiểm tra các điểm:

1. **Kiến trúc:** đối chiếu OS và bản binary phù hợp (Linux AMD64/ARM64, macOS Silicon, Windows AMD64… theo trang phát hành). Đừng suy rằng mọi image/binary có đủ mọi kiến trúc.
2. **CLI:** xác nhận `influxdb3 --version`; `influx version` của 2.x không chứng minh thành phần 3.x.
3. **Port:** mặc định **8181**, khác **8086** của OSS 2.x.
4. **Storage:** InfluxDB 3 dùng object storage hoặc filesystem cho object data; phải bố trí thư mục/object store **bền vững**, không dùng memory-only khi cần persistence.
5. **Token ban đầu:** trước khi tạo **admin token** đầu tiên, không cho phép máy khác truy cập API; bind/publish host trên loopback hoặc bảo vệ bằng firewall. Tài liệu 3 Core cảnh báo endpoint cấp token ban đầu có thể chấp nhận request chưa xác thực trong giai đoạn này.
6. **Ngôn ngữ:** 3 Core hỗ trợ **SQL và InfluxQL**; **không hỗ trợ Flux**. Flux task của 2.x không tự chạy sau chuyển engine.
7. **Retention:** ở 3 Core đặt theo **database**; `none` mới biểu thị retention vô hạn. **`0d` không mang nghĩa vô hạn** như `--retention 0` của OSS 2.x. Tài liệu Core nêu retention phải chọn khi tạo database theo giới hạn của phiên bản/sản phẩm.
8. **Giới hạn Core:** kiểm tra số database/table, giới hạn query khoảng **72 giờ**, tính năng lịch sử/HA và khả năng tương thích của đúng phiên bản; workload vượt giới hạn cần đánh giá 3 Enterprise hoặc phương án khác.
9. **UI:** InfluxDB 3 Explorer là thành phần riêng; không mặc định có cùng Data Explorer tích hợp như OSS 2.x.

**Ví dụ kiểm tra image/CLI 3 Core bằng Docker** (chưa tạo server lưu dữ liệu):

```bash
docker pull influxdb:3-core
docker run --rm influxdb:3-core influxdb3 --version
```

`influxdb:3-core` là tag di động; khi cần tái lập hãy ghim **patch tag** của bản đã xác minh. Để chạy 3 Core lưu dữ liệu, tiếp tục theo hướng dẫn riêng về `node-id`, `object-store`, `data-dir`, volume, token và server bind. Không lấy volume dữ liệu TSM của 2.x rồi đổi trực tiếp image sang 3.x và coi đó là migration.

### So sánh nhanh quy tắc phiên bản

| Yếu tố | OSS 2.x | InfluxDB 3 Core |
|---|---|---|
| CLI | `influx`, server `influxd` | `influxdb3` |
| Data model | Organization/bucket | Database/table |
| Query | Flux | SQL/InfluxQL |
| Port | 8086 | 8181 |
| Ghi dữ liệu | `/api/v2/write` | API 3.x hoặc API tương thích theo chức năng |
| Retention vô hạn | Bucket `0` | Database `none` |
| UI chính | Tích hợp 2.x | Explorer riêng |
| Lưu trữ | TSM, WAL/index | Parquet/object-store architecture |

## 11. Chuẩn bị vận hành: persistence, quyền và health

Đưa các yêu cầu sau vào checklist production:

- **Persistent storage và backup:** named volumes/bind mounts hoặc object store, quyền đọc/ghi rõ ràng, lịch backup và **thử restore**. Restart thành công không có nghĩa có thể phục hồi sau hỏng disk.
- **Dữ liệu theo vòng đời:** bucket raw và rollup có retention phù hợp; khi backfill phải xem timestamp có nằm ngoài retention không. Retention không phải backup.
- **Token quyền tối thiểu:** operator token cho admin; token **write** giới hạn bucket cho Telegraf; token **read** cho dashboard. Không commit token thật vào repo.
- **Network:** chỉ mở cổng cho bên cần dùng; thêm TLS/reverse proxy/firewall trước khi cho client bên ngoài truy cập.
- **Clock:** giám sát NTP/UTC và drift của sensor, gateway, collector; không chẩn đoán query trống khi chưa kiểm tra timestamp precision.
- **Monitor:** health cùng write/query probe, disk, compaction, tốc độ ingest, query latency, lỗi 401/403, retry, buffer drop và tuổi mẫu mới nhất.
- **Hiệu năng:** xem xét tag cardinality, range filter, retention và số query đồng thời thay vì cố sửa bằng cách tăng RAM mù quáng.
- **HA/RPO/RTO:** xác định rõ sản phẩm và kiến trúc có đáp ứng tính sẵn sàng và yêu cầu khôi phục, không suy rằng một container lab đáp ứng production.

## 12. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hành động |
|---|---|---|
| `docker compose` không nhận | Compose plugin chưa có hoặc daemon Docker dừng | Kiểm tra `docker compose version` và `docker version` |
| Image lỗi `no matching manifest` | Sai OS/CPU architecture | So tag/platform với `uname -m` hoặc Windows CPU info |
| Port 8086 đã được sử dụng | Process/container khác giữ listener | Kiểm tra `ss -ltn` hoặc `Get-NetTCPConnection` |
| Container Up nhưng UI trống | Service lỗi, mapping sai, firewall/WSL2 | Xem `docker compose logs`, `/health` và ports |
| `/health` 200 nhưng write thất bại | Chưa setup, bucket/org sai, token thiếu write | Kiểm tra UI, quyền token, HTTP status |
| HTTP `401/403` | Token sai/hết hiệu lực hoặc thiếu quyền | Dùng token đúng quyền thay vì mở toàn bộ |
| Write 204 nhưng query không thấy điểm | `_time` sai precision, range quá hẹp, filter sai hoặc thiếu quyền read | Kiểm tra timestamp, bucket, tags, `_field`, `_measurement` |
| Flux báo lỗi khi dùng 3 Core | Sai engine/query language/API | Dùng SQL/InfluxQL cho 3 Core hoặc server 2.x cho Flux |
| Restart xong không thấy dữ liệu | Gắn sai/mất volume, thay instance, sai org/bucket | Xem volumes, cấu hình, API và backup |
| `telegraf --test` có metric nhưng DB trống | Chế độ test không chạy output | Dùng `--once`, kiểm tra output URL/token/log |
| Telegraf container không kết nối `localhost:8086` | `localhost` trỏ chính container Telegraf | Dùng hostname service `influxdb2` |
| Backfill cũ bị từ chối | Retention hoặc timestamp precision | Kiểm tra epoch UTC, retention, HTTP lỗi |
| Query chậm hoặc disk tăng nhanh | Cardinality/retention/range không phù hợp | Đo workload, kiểm soát tags, downsampling |

## 13. Bài tập có kết quả kiểm chứng

**Bài 1 — Chọn phiên bản.** Một đội cần học **Flux** với org/bucket/token và task 2.x; đội khác cần SQL mới, một đội cần query lịch sử dài cùng SLA cao. **Đáp án định hướng:** học **OSS 2.x** cho đội thứ nhất; đánh giá **3 Core** cho đội thứ hai nếu giới hạn phù hợp; đội thứ ba phải đánh giá khả năng **3 Enterprise** hoặc kiến trúc khác theo SLA thực.

**Bài 2 — Sizing.** 300 cảm biến, một point có 4 field mỗi 15 giây. Tính số điểm/ngày và 14 ngày:

\[
300\times\frac{86400}{15}=1\,728\,000\ \text{point/ngày};
\quad 14\text{ ngày}=24\,192\,000\ \text{point}.
\]

Có khoảng **6.912.000 field values/ngày** nếu mỗi point có đủ 4 field. **Không thể suy chính xác GB lưu trữ** từ số điểm mà không benchmark tag/cardinality/nén/engine.

**Bài 3 — Kiểm tra lab 2.x.** Hoàn thành và ghi kết quả của: `influxd version`, `influx version`, `GET /health` 200, bucket `lab_raw`, ghi `lab_check`, truy vấn thấy `28.5°C`, restart và query còn dữ liệu. **Chưa đạt** nếu chỉ có dòng “container Up”.

**Bài 4 — Output của Telegraf.** `telegraf --test` in ra CPU nhưng không có point trong InfluxDB. Vì sao? **Đáp án:** test không chạy output; dùng `--once` hoặc agent thực với token/bucket/URL đúng.

**Bài 5 — Port và Docker.** Telegraf trong container khác trên cùng Compose network dùng `http://localhost:8086`. Vì sao sai? **Đáp án:** localhost là container Telegraf, cần `http://influxdb2:8086`.

**Bài 6 — Retention khác nhau.** Trong 2.x, retention `0` nghĩa là vô hạn; trong 3 Core, tạo database với `0d` có phải vô hạn? **Không.** Theo tài liệu Core dùng `none` để giữ vô hạn.

## 14. Checklist quyết định GO/NO-GO

Đối chiếu từng mục trước bài thực hành tiếp theo:

- [ ] **Version/tag/OS/CPU arch** và query language đã chọn, ghi trong phiếu môi trường.
- [ ] Docker/Compose hoặc native binary **cài đúng**, CLI/server trả version và log bình thường.
- [ ] **CPU/RAM/disk** được kiểm tra và sizing theo point/s, cardinality, retention có dự phòng.
- [ ] Port/endpoint phù hợp, lab không mở cổng ngoài chủ đích; đồng hồ đã đồng bộ.
- [ ] **Data/config** nằm ở persistent volume; hiểu trách nhiệm backup/restore.
- [ ] OSS 2.x có **org, bucket, token** đúng quyền; initial setup đã hoàn tất.
- [ ] **GET /health** phản hồi và **write → Flux query** thực sự trả point.
- [ ] Restart server xong vẫn truy vấn được dữ liệu trong retention.
- [ ] Telegraf `--test` kiểm tra input và `--once` kiểm tra output thực.
- [ ] Schema đo có quy tắc tag/field/unit/timestamp và chính sách dữ liệu thiếu.

Nếu một mục chưa đạt, **NO-GO đối với bước thực hành phụ thuộc mục đó**; xử lý nguyên nhân và kiểm chứng lại, thay vì dùng kết quả thiếu dữ liệu để kết luận về hệ thống.

## 15. Kết luận

Một môi trường InfluxDB đáng tin cậy bắt đầu từ việc chọn đúng **thế hệ và công cụ**, kiểm tra **nền tảng chạy**, rồi chứng minh **luồng dữ liệu thực sự ghi, truy vấn và tồn tại sau restart**. Với phạm vi metrics, cảm biến, sự kiện và Flux của bài học, lab **InfluxDB OSS 2.x** là cách triển khai trực tiếp; cần nhớ `influxd`, `influx`, Telegraf và Flux đảm nhận các vai trò khác nhau.

Khi chọn **InfluxDB 3 Core**, hãy đối chiếu lại **SQL/InfluxQL, object storage, CLI, giới hạn truy vấn, retention, port và token ban đầu**. Việc chuẩn bị tốt giúp những bài tiếp theo về tags/fields/timestamp, Telegraf, lưu giữ, cảnh báo và tối ưu vận hành dựa trên dữ liệu **đúng nghĩa, đúng phiên bản và có thể xác minh**.

### Tài liệu chính thức để đối chiếu

- [InfluxDB OSS 2.x — cài đặt và CLI tách biệt](https://docs.influxdata.com/influxdb/v2/install/).
- [InfluxDB OSS 2.x — setup ban đầu qua UI/CLI/API](https://docs.influxdata.com/influxdb/v2/get-started/setup/).
- [InfluxDB OSS 2.x — Docker Compose và secrets](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).
- [InfluxDB OSS 2.x — HTTP GET /health](https://docs.influxdata.com/influxdb/v2/api/health/).
- [InfluxDB OSS 2.x — write API và line protocol](https://docs.influxdata.com/influxdb/v2/get-started/write/), [Flux query](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [InfluxDB 3 Core — cài đặt và hỗ trợ OS/arch](https://docs.influxdata.com/influxdb3/core/install/).
- [InfluxDB 3 Core — setup, object store và cảnh báo token đầu tiên](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
- [InfluxDB 3 Core — query SQL/InfluxQL và giới hạn](https://docs.influxdata.com/influxdb3/core/get-started/query/), [database retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [Telegraf — cài đặt/phiên bản](https://docs.influxdata.com/telegraf/v1/introduction/installation/), [test và once](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/), [outputs.influxdb_v2](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
