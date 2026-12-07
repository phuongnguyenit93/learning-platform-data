# Chọn nhánh thực hành và cố định phiên bản máy chủ, CLI, SDK

## Bài toán: làm sao để hai người thực hành ra cùng một kết quả?

Một nhóm muốn học InfluxDB để lưu **metrics máy chủ**, **nhiệt độ cảm biến** và **sự kiện thiết bị**. Người thứ nhất chạy `influxdb:latest` trên Docker, người thứ hai cài `influx` CLI và một SDK Python mới, người thứ ba chép truy vấn Flux từ tài liệu InfluxDB 2. Họ cùng gửi InfluxDB Line Protocol nhưng nhận kết quả khác nhau: server có thể là v3, CLI là v2, còn Flux không được hỗ trợ trong InfluxDB 3.

Đối với module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, để học đúng cách tổ chức, truy vấn và vận hành dữ liệu chuỗi thời gian, cần **chọn một nhánh sản phẩm trước**, sau đó **khóa phiên bản của từng thành phần**. Một bản thực hành có thể tái hiện phải ghi được: sản phẩm, bản server, CLI thực sự dùng, SDK và Python runtime, API/ngôn ngữ, tên database/bucket, cấu hình lưu trữ, đường ghi của Telegraf và kết quả kiểm tra.

**Kết quả mong đợi:** sau bài học, người học chọn được đúng nhánh InfluxDB, chạy thử một đường ghi–đọc dữ liệu, hiểu cơ chế ghim phiên bản, phân biệt lỗi API với lỗi version và tạo được một “phiếu khóa phiên bản” có thể đưa vào repository hoặc tài liệu vận hành. Những số phiên bản dùng bên dưới là **mốc thực hành đã đối chiếu ngày 07/12/2026**, không phải cam kết luôn mới nhất.

## 1. Chọn nhánh theo mục tiêu, không theo tên lệnh quen thuộc

| Mục tiêu thực hành | Nhánh khuyến nghị | Mô hình dữ liệu và truy vấn | Công cụ thích hợp |
|---|---|---|---|
| Bắt đầu với metrics/cảm biến mới, truy vấn SQL, tìm hiểu Parquet/Arrow | **InfluxDB 3 Core** | `database → table`; **SQL** hoặc InfluxQL | `influxdb3` CLI + `influxdb3-python` |
| Học **Flux**, bucket, task và giao diện quản trị tích hợp | **InfluxDB 2 OSS** | `organization → bucket`; **Flux**, InfluxQL qua tương thích DBRP | `influx` CLI v2 + `influxdb-client` |
| Duy trì công việc đang chạy trên database/retention policy kiểu cũ | **InfluxDB 1 OSS** | `database → retention policy → measurement`; **InfluxQL** | `influx` shell v1 + SDK `influxdb` |
| Cần tính năng doanh nghiệp, tính sẵn sàng cao hoặc truy vấn lịch sử nằm ngoài giới hạn Core | **InfluxDB 3 Enterprise** | `database → table`; SQL/InfluxQL | `influxdb3`, SDK v3; thêm license/cấu hình theo Enterprise |
| Không quản trị máy chủ | **Sản phẩm Cloud cụ thể** | Tùy Cloud (TSM), Cloud Serverless, Cloud Dedicated hay InfluxDB 3 Cloud | SDK/API đúng sản phẩm; ghi nhận version/build do dịch vụ cung cấp |

**Lựa chọn mặc định để học từ đầu:** dùng **InfluxDB 3 Core**, vì mục tiêu mới là thu thập chuỗi thời gian và truy vấn SQL. Chuyển sang **2 OSS** khi bài yêu cầu Flux/bucket/task, hoặc **1 OSS** khi cần tương thích một hệ thống v1 hiện hữu. Với nhu cầu phân tích sâu dữ liệu lịch sử, chú ý **InfluxDB 3 Core giới hạn khoảng 72 giờ cho dải thời gian của một truy vấn**; Enterprise có năng lực truy vấn lịch sử và cơ chế lưu trữ khác. Đừng chọn Core rồi giả định mọi phép truy vấn nhiều năm sẽ chạy giống Enterprise.

Sơ đồ lựa chọn:

```mermaid
flowchart TD
    A["Bài thực hành InfluxDB"] --> B{"Có ràng buộc công nghệ sẵn?"}
    B -->|"v1: database/RP, InfluxQL"| C["Nhánh 1.x (legacy)"]
    B -->|"v2: Flux, bucket, task"| D["Nhánh 2 OSS"]
    B -->|"Không"| E{"Có yêu cầu truy vấn lịch sử dài, HA?"}
    E -->|"Có"| F["Xem 3 Enterprise / Cloud thích hợp"]
    E -->|"Không"| G["Nhánh 3 Core + SQL"]
    C --> H["Khóa server/CLI/SDK/API"]
    D --> H
    F --> H
    G --> H
    H --> I["Ghi + đọc thử cùng một điểm dữ liệu"]
    I --> J["Lưu bằng chứng phiên bản và kết quả"]
```

### Không đánh đồng ba loại phiên bản

- **Server**: phần mềm nhận ghi, lưu và trả dữ liệu. Ví dụ: `InfluxDB 3 Core 3.12.3`; InfluxDB 2 OSS `2.10.1`.
- **CLI**: chương trình bạn chạy để quản trị/truy vấn. Trên v2, `influx` CLI là **gói được version riêng với `influxd`** từ thời v2.1; ví dụ server `2.10.1` có thể làm việc với CLI `2.9.1`. Trên v3, `influxdb3` binary vừa phục vụ server vừa có subcommand CLI; nếu dùng bản trong đúng container server, chúng cùng build.
- **SDK**: thư viện gọi API từ ứng dụng. Phiên bản `influxdb3-python==0.21.0` **không** đòi server có version `0.21.0`. Đó là hai chu kỳ phát hành khác nhau; sự tương thích được xác định bằng **endpoint, giao thức, tính năng và kiểm thử thực tế**.

| Nhánh | Ví dụ khóa server | Ví dụ khóa CLI | Ví dụ khóa SDK Python |
|---|---|---|---|
| 1 OSS (legacy) | `influxdb:1.13.2` | `influx` shell cùng image/server v1 | `influxdb==5.3.2` |
| 2 OSS (Flux) | `influxdb:2.10.1` | `influx` CLI **2.9.1** (gói riêng) | `influxdb-client==1.50.0` |
| 3 Core (SQL) | `influxdb:3.12.3-core` | `influxdb3` **3.12.3** từ cùng image | `influxdb3-python==0.21.0` |
| 3 Enterprise | `influxdb:3.12.3-enterprise` | `influxdb3` của bản Enterprise tương ứng | `influxdb3-python==0.21.0` sau khi kiểm tra khả năng API cần dùng |
| Cloud managed | **Không được tự ghim binary server** nếu nhà cung cấp quản lý việc nâng cấp | CLI tương thích API của sản phẩm | SDK tương thích API, khóa bản SDK và kiểm thử sau thay đổi dịch vụ |

Các bản trên là **bộ ví dụ** để học kiểm soát tương thích, không phải một ma trận chứng nhận của nhà cung cấp và không phải chỉ thị nâng cấp máy sản xuất. Ở nhánh legacy, ưu tiên giữ **đúng phiên bản instance đang vận hành** nếu phải phục hiện lỗi; đừng đổi sang v1.13.2 chỉ vì bảng này. Mỗi thành phần vẫn cần chạy smoke test.

## 2. Quy tắc khóa phiên bản để tái lập

### 2.1. Mức độ cố định từ yếu đến mạnh

| Cách chỉ định Docker image | Ý nghĩa | Có tái lập được lâu dài không? |
|---|---|---|
| `influxdb:latest` | Tag mặc định, có thể đổi **major**/sản phẩm | **Không** |
| `influxdb:3-core`, `influxdb:2` | Theo nhánh, trôi theo bản mới | **Không** |
| `influxdb:3.12-core`, `influxdb:2.10` | Cố định minor, trôi theo patch | Chưa hoàn toàn |
| `influxdb:3.12.3-core`, `influxdb:2.10.1` | Chỉ rõ patch và sản phẩm | **Tốt cho lab**, nhưng Docker tag về nguyên tắc vẫn có thể được nhà phát hành gắn lại |
| `influxdb@sha256:…` | Chốt **digest** nội dung image | **Mạnh nhất** cho dựng lại image, cần đúng kiến trúc và nguồn registry |

Từ 2026, hướng dẫn Docker InfluxData nhấn mạnh **không dựa vào `latest`** vì mapping có thể thay đổi theo sản phẩm. Với mục tiêu giảng dạy, **tag phiên bản đầy đủ** dễ đọc; với CI/production, kết hợp tag dễ hiểu với **digest đã kiểm chứng**. Ví dụ lệnh lấy digest từ image đã pull:

```bash
docker pull influxdb:3.12.3-core
docker image inspect influxdb:3.12.3-core --format '{{json .RepoDigests}}'
docker image inspect influxdb:3.12.3-core --format '{{.Os}}/{{.Architecture}}'
```

Lưu giá trị digest **thực được trả về** và platform (`linux/amd64` hoặc `linux/arm64`). Không lấy một chuỗi SHA-256 trên trang web của file `.tar.gz` rồi cho rằng đó là Docker image digest: chúng khác loại checksum.

### 2.2. Khóa SDK và phiên bản runtime

Ví dụ **Python 3.11** trên Linux/macOS/WSL (mỗi nhánh dùng **một virtual environment riêng**):

```bash
python3.11 -m venv .venv-influx3
source .venv-influx3/bin/activate
python -m pip install 'influxdb3-python==0.21.0'
python -m pip check
python -m pip freeze
python --version
```

Nếu học **Flux/v2**, tạo môi trường khác và cài `influxdb-client==1.50.0`. Nếu phục hiện **v1**, dùng `influxdb==5.3.2`. Tên gói, tên module import và API của ba SDK **khác nhau**:

```python
# v1: pip install influxdb==5.3.2
from influxdb import InfluxDBClient

# v2: pip install influxdb-client==1.50.0
from influxdb_client import InfluxDBClient

# v3: pip install influxdb3-python==0.21.0
from influxdb_client_3 import InfluxDBClient3
```

Khóa gói trực tiếp bằng `==` chỉ là bước đầu. `pip freeze` ghi cả **phụ thuộc bắc cầu**; dùng file lock/constraints hoặc công cụ quản lý dependency của đội để tái tạo đầy đủ cùng **Python runtime và hệ điều hành/kiến trúc**. Không dùng chung một virtual environment chứa cả ba SDK chỉ để “dễ đổi nhánh”: các tên class có thể giống nhau nhưng API khác.

Trong dự án ứng dụng khác, áp dụng cùng nguyên tắc: `package-lock.json`/`npm ci` cho Node.js, `go.mod` + `go.sum` cho Go, phiên bản dependencies và lockfile tương ứng trong Java/Gradle. Luôn ghi **ngôn ngữ, phiên bản runtime, SDK package, SDK version**, vì “SDK v3” không đủ để xây lại môi trường.

### 2.3. Phiếu khóa phiên bản (manifest minh họa)

Sau khi chọn nhánh, điền bản ghi kiểu sau vào tài liệu cấu hình của **dự án thực hành của bạn**; đoạn này là mẫu, **không yêu cầu tạo file mới trong bài học**:

```yaml
lesson: influxdb-lab
checked_at_utc: "2026-12-07"
branch: "v3-core-sql"
deployment:
  product: "InfluxDB 3 Core"
  image: "influxdb:3.12.3-core"
  image_digest: "REPLACE_WITH_OBSERVED_SHA256_DIGEST"
  platform: "linux/amd64"
  host_endpoint: "http://127.0.0.1:8181"
  node_id: "lab-node-01"
  object_store: "file"
  database: "lab_metrics"
client:
  cli_binary: "influxdb3"
  cli_version: "3.12.3 (same image as server)"
  runtime: "Python 3.11.x"
  package: "influxdb3-python"
  package_version: "0.21.0"
  import_name: "influxdb_client_3"
contract:
  query_language: "SQL"
  query_api: "/api/v3/query_sql"
  write_api: "/api/v3/write_lp"
  timestamp_precision: "ns (or omit timestamp for server-assigned time)"
  expected_measurement: "cpu"
checks:
  server_version_verified: false
  cli_version_verified: false
  sdk_import_verified: false
  write_read_smoke_passed: false
```

`REPLACE_WITH_OBSERVED_SHA256_DIGEST` là placeholder **chưa dùng được**; phải thay bằng digest thật trước khi yêu cầu triển khai nghiêm ngặt. Các trường `false` chỉ được chuyển thành `true` **sau khi kiểm chứng**, không điền theo cảm tính. Bí mật như token/mật khẩu **không đưa vào manifest commit Git**.

## 3. Nhánh thực hành A — InfluxDB 3 Core: SQL + SDK v3

**Điều kiện:** Docker/Docker Desktop có thể chạy image Linux, cổng host `8181` đang rảnh. Ví dụ lệnh shell dưới đây dành cho **Bash/WSL/Git Bash**; PowerShell dùng `curl.exe` khi gọi HTTP và thay cú pháp biến môi trường. Chọn nhánh này nếu muốn làm quen với dữ liệu mới, line protocol, SQL và cơ chế truy vấn theo cột.

### A1. Khởi chạy đúng bản server, gắn volume bền vững

```bash
docker pull influxdb:3.12.3-core
docker volume create influxdb3-core-lab-data

# Image mặc định dùng UID/GID 1500:1500, cấp quyền cho volume của lab:
docker run --rm --user root \
  --volume influxdb3-core-lab-data:/var/lib/influxdb3/data \
  --entrypoint chown \
  influxdb:3.12.3-core 1500:1500 /var/lib/influxdb3/data

docker run -d --name influxdb3-core-lab \
  --publish 127.0.0.1:8181:8181 \
  --volume influxdb3-core-lab-data:/var/lib/influxdb3/data \
  influxdb:3.12.3-core influxdb3 serve \
    --node-id lab-node-01 \
    --object-store file \
    --data-dir /var/lib/influxdb3/data
```

**Vì sao cấu hình này quan trọng:** `--node-id` xác định node gắn với đường lưu trữ, `--object-store file` ghi dữ liệu vào volume, và `--publish 127.0.0.1:8181:8181` giới hạn truy cập host vào loopback. Lệnh `chown` chỉ chuẩn bị volume vừa tạo cho lab. Khi restart với cùng dữ liệu, giữ **cùng node ID** và volume. Không dùng `--object-store memory` nếu bài kiểm tra phải chứng minh dữ liệu vẫn còn sau khi restart.

### A2. Kiểm chứng server và tạo operator token

```bash
docker exec influxdb3-core-lab influxdb3 --version
curl -sS -i http://127.0.0.1:8181/ping

# Chỉ chạy một lần trên instance mới, từ terminal riêng:
docker exec -it influxdb3-core-lab influxdb3 create token --admin
```

Kỳ vọng `influxdb3 --version` hiển thị **3.12.3** và `GET /ping` phản hồi header `x-influxdb-version` cùng `x-influxdb-build: Core`. Đừng suy ra version server từ `SELECT version()`: trong SQL v3, biểu thức đó có thể trả version **Apache DataFusion**.

Lệnh cuối chỉ dùng khi **chưa có operator token**. Lưu chuỗi token vừa sinh vào secret store; nó **chỉ hiện lúc tạo**, không hiển thị lại về sau. Cổng lab chỉ công khai trên loopback trước khi token được tạo, vì endpoint tạo token ban đầu của v3 Core có thể chấp nhận request chưa xác thực. Môi trường production phải dùng phương án token cấu hình sẵn và các lớp bảo vệ phù hợp.

### A3. Tạo database, ghi điểm hiện tại và truy vấn SQL

Với **Bash**, đặt token trong phiên làm việc cục bộ bằng cách nhập từ secret store (không ghi trực tiếp giá trị vào tài liệu chia sẻ):

```bash
read -r -s -p 'InfluxDB3 operator token: ' INFLUXDB3_AUTH_TOKEN
echo

docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUXDB3_AUTH_TOKEN" \
  influxdb3-core-lab influxdb3 create database \
  --retention-period 7d lab_metrics

docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUXDB3_AUTH_TOKEN" \
  influxdb3-core-lab influxdb3 write --database lab_metrics \
  'cpu,host=lab-01,env=dev usage_user=41.2'

docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUXDB3_AUTH_TOKEN" \
  influxdb3-core-lab influxdb3 query --database lab_metrics \
  "SELECT time, host, env, usage_user FROM cpu WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 10"
```

Ở đây `cpu` là measurement/table, `host` và `env` là tags, `usage_user` là field; vì không ghi timestamp nên server gán **thời gian hiện tại**. Cách này phù hợp giới hạn cửa sổ truy vấn khoảng 72 giờ của **Core** và tránh nhập nhầm timestamp lịch sử. Khi viết timestamp tường minh, chỉ định rõ precision `ns/us/ms/s`; đây là hợp đồng dữ liệu cần khóa cùng chương trình phát số liệu.

Lưu ý: đưa token qua `docker exec -e` tiện cho lab, nhưng shell/CLI có thể làm lộ bí mật qua nhật ký hoặc danh sách tiến trình. Không dùng operator token theo cách này trong hệ thống chia sẻ; thay bằng secret store/cơ chế cấp quyền thích hợp. Với InfluxDB 3 Core, retention period đặt khi **tạo database**; thay đổi về sau cần tuân thủ giới hạn sản phẩm, không coi `7d` là giá trị có thể cập nhật tự do.

### A4. Khóa SDK Python và kiểm tra đường truy vấn

Ví dụ trong virtual environment đã cài `influxdb3-python==0.21.0`:

```python
import os
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    host="http://127.0.0.1:8181",
    token=os.environ["INFLUXDB3_AUTH_TOKEN"],
    database="lab_metrics",
)
try:
    rows = client.query(
        query="SELECT time, host, usage_user FROM cpu LIMIT 5",
        language="sql",
    )
    print(rows.to_pylist())  # PyArrow table, không phải Flux result
finally:
    client.close()
```

Khi chạy script **trên host**, phải có `INFLUXDB3_AUTH_TOKEN` trong môi trường của chính Python process (khác môi trường container). `InfluxDBClient3.query` dùng **Arrow Flight/gRPC**; nếu CLI HTTP query chạy nhưng SDK báo lỗi kết nối, kiểm tra gateway/proxy có chuyển tiếp Flight đúng không và TLS, trước khi kết luận server/SDK không tương thích.

**Checkpoint A:** đọc thấy một hàng `cpu` với `host=lab-01`, ghi được version server `3.12.3`, CLI `3.12.3` và SDK `0.21.0`. Dừng lab bằng `docker stop influxdb3-core-lab`; nếu cần thử lại bằng `docker start` thì cùng container/volume giữ dữ liệu. **Không xóa volume** nếu vẫn cần bằng chứng persist.

## 4. Nhánh thực hành B — InfluxDB 2 OSS: bucket + Flux + CLI v2

Chỉ chọn khi bài yêu cầu **Flux**, **bucket**, **tasks** hoặc tương tác đúng giao diện OSS v2. Cổng mặc định là `8086`; hệ thống lưu trữ dòng này dùng **TSM**, khác engine v3.

### B1. Chạy server 2.10.1 và khởi tạo tổ chức/bucket

```bash
docker pull influxdb:2.10.1
docker volume create influxdb2-lab-data
docker volume create influxdb2-lab-config

# Các biến này là thông tin lab; đặt bằng secret riêng trước khi chạy.
read -r -s -p 'Lab admin password: ' INFLUX2_LAB_PASSWORD
echo
read -r -s -p 'Lab API token: ' INFLUX2_LAB_TOKEN
echo

docker run -d --name influxdb2-lab \
  --publish 127.0.0.1:8086:8086 \
  --volume influxdb2-lab-data:/var/lib/influxdb2 \
  --volume influxdb2-lab-config:/etc/influxdb2 \
  --env DOCKER_INFLUXDB_INIT_MODE=setup \
  --env DOCKER_INFLUXDB_INIT_USERNAME=labadmin \
  --env DOCKER_INFLUXDB_INIT_PASSWORD="$INFLUX2_LAB_PASSWORD" \
  --env DOCKER_INFLUXDB_INIT_ORG=laborg \
  --env DOCKER_INFLUXDB_INIT_BUCKET=lab_metrics \
  --env DOCKER_INFLUXDB_INIT_ADMIN_TOKEN="$INFLUX2_LAB_TOKEN" \
  influxdb:2.10.1
```

Các biến `DOCKER_INFLUXDB_INIT_*` chỉ dùng để thiết lập **volume chưa có trạng thái**. Restart container có dữ liệu sẽ **không chạy lại setup** và không thay token/bucket đã lưu. Trong production, không đưa mật khẩu/token vào lệnh Docker hoặc biến container có thể đọc được bằng `docker inspect`; đây chỉ là minh họa cô lập trên host lab.

### B2. Ghi, đọc và kiểm tra version

```bash
docker exec influxdb2-lab influxd version
curl -sS http://127.0.0.1:8086/health

curl -sS -i -X POST \
  'http://127.0.0.1:8086/api/v2/write?org=laborg&bucket=lab_metrics&precision=ns' \
  --header "Authorization: Token $INFLUX2_LAB_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'cpu,host=lab-01,env=dev usage_user=41.2'
```

Với CLI `influx` v2 **cài riêng**, kiểm tra và truy vấn Flux:

```bash
influx version  # kỳ vọng CLI 2.9.1, không phải server 2.10.1
influx query \
  --host http://127.0.0.1:8086 \
  --org laborg \
  --token "$INFLUX2_LAB_TOKEN" \
  'from(bucket: "lab_metrics") |> range(start: -1h) |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")'
```

Khi đã cấu hình `influx` CLI, SDK Python cho nhánh này là `influxdb-client==1.50.0`, import bằng `from influxdb_client import InfluxDBClient`. SDK v2 gọi `/api/v2/write` và `/api/v2/query`; **không** đổi sang `influxdb3-python` chỉ vì muốn thử cú pháp SQL.

**Checkpoint B:** `/health` xác nhận **server 2.10.1**; `influx version` xác nhận **CLI 2.9.1**; truy vấn Flux đọc được dữ liệu trong bucket `lab_metrics`. Nếu API InfluxQL được sử dụng, phải cấu hình ánh xạ **DBRP** (database/retention policy ↔ bucket), không suy từ tên bucket một cách tùy tiện.

## 5. Nhánh thực hành C — InfluxDB 1 OSS: InfluxQL và retention policy

Nhánh này phục vụ **đọc hiểu và bảo trì hệ thống v1**, không phải mặc định cho dự án mới. Ví dụ chạy **v1.13.2** đã được phát hành, trên cổng host `8087` để không xung đột với nhánh v2:

```bash
docker pull influxdb:1.13.2
docker volume create influxdb1-lab-data

docker run -d --name influxdb1-lab \
  --publish 127.0.0.1:8087:8086 \
  --volume influxdb1-lab-data:/var/lib/influxdb \
  influxdb:1.13.2

docker exec influxdb1-lab influxd version
curl -sS -i http://127.0.0.1:8087/ping
```

Tạo database và ghi một điểm qua **HTTP API v1**:

```bash
# Chỉ chạy trên lab chưa bật xác thực, không dùng nguyên cấu hình cho production.
curl -sS -X POST 'http://127.0.0.1:8087/query' \
  --data-urlencode 'q=CREATE DATABASE lab_metrics'

curl -sS -i -X POST \
  'http://127.0.0.1:8087/write?db=lab_metrics' \
  --data-binary 'cpu,host=lab-01,env=dev usage_user=41.2'

curl -sS -G 'http://127.0.0.1:8087/query' \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SELECT * FROM cpu LIMIT 5'
```

Đây là **InfluxQL**, dữ liệu ở mô hình **database + retention policy + measurement**, không phải bucket v2 hoặc table SQL v3. SDK Python `influxdb==5.3.2` dùng lớp `InfluxDBClient` riêng cho API cũ. Khi phục hiện lỗi legacy, cố định đúng server, file cấu hình, retention policy, shard duration và quyền truy cập hiện hữu. Phần ví dụ cho phép HTTP chưa bật xác thực **chỉ vì bind loopback và là lab dùng dữ liệu giả**; hệ thống thật phải thiết lập xác thực/TLS theo chính sách.

**Checkpoint C:** response `/ping` và `influxd version` xác nhận 1.13.2; HTTP `/query` hiển thị dòng CPU vừa ghi. Không dùng lệnh `influx bucket` hoặc `influxdb3 query` cho bản v1.

## 6. Nhánh Enterprise và Cloud: cùng API không có nghĩa là cùng sản phẩm

| Triển khai | Có được cố định server binary? | Cần cố định hoặc ghi nhận những gì? |
|---|---|---|
| **InfluxDB 3 Enterprise tự quản trị** | Có; ví dụ `influxdb:3.12.3-enterprise` | Image/digest, license, topology, storage mode, CLI v3, SDK, schema/API, lịch sử cụm |
| **InfluxDB 3 Cloud** | Nhà cung cấp quản lý binary | Tên sản phẩm, endpoint, khả năng API, thời điểm kiểm tra, SDK và hợp đồng truy vấn |
| **Cloud Serverless / Dedicated** | Nhà cung cấp quản lý phần mềm dịch vụ | Product/region/endpoint, query/write API được hỗ trợ, SDK, thay đổi theo dịch vụ |
| **InfluxDB Cloud (TSM)** | Nhà cung cấp quản lý | Ghi rõ **TSM/v2**, Flux/InfluxQL, bucket, token, SDK cho API đang dùng |

Với **Enterprise 3**, ngoài version còn phải ghi **storage engine thực tế**: một cụm mới trên Enterprise 3.11+ có thể dùng engine nâng cấp `.pt`, còn cụm được tạo trước đó và chỉ nâng binary có thể vẫn lưu Parquet. Không chạy thao tác chuyển đổi engine trong một bài chỉ nhằm xác minh version. Enterprise cũng không tự nhiên trở thành Core chỉ vì dùng lệnh `influxdb3` giống nhau.

Với **Cloud Serverless**, backend thuộc thế hệ v3 nhưng đường **ghi** thường sử dụng API tương thích v1/v2, còn truy vấn dùng SQL/InfluxQL. Đừng giả định mọi native v3 endpoint của Core hoạt động trên Cloud Serverless. Với **Cloud (TSM)**, chú ý Flux và bucket; không suy ra dùng SQL v3 chỉ từ nhãn “InfluxDB Cloud”. Trong Cloud, thay việc “pin binary” bằng **ghi nhận sản phẩm/release được dịch vụ công bố**, version CLI/SDK, phạm vi API và **smoke test sau mỗi thay đổi**.

## 7. Telegraf, precision và hợp đồng dữ liệu cũng phải nhất quán

Sau khi khóa server/CLI/SDK, ghi thêm **đường ingest** để bài lab phản ánh nhiệm vụ thu thập metrics, cảm biến và sự kiện:

| Server đích | Hướng gửi dữ liệu bằng Telegraf | Ý nghĩa |
|---|---|---|
| 1 OSS | `[[outputs.influxdb]]` → `/write` | Database/retention policy; cấu hình authentication của v1 |
| 2 OSS / Cloud (TSM) | `[[outputs.influxdb_v2]]` → `/api/v2/write` | Organization, bucket và token |
| 3 Core/Enterprise | API write v3 hoặc **v1/v2 tương thích**; Telegraf có thể dùng `outputs.influxdb_v2` | Với API v2 tương thích, **bucket ánh xạ sang database v3** |
| Cloud Serverless | Dùng **write endpoint mà sản phẩm công bố** (thường v1/v2 tương thích) | Không giả định native `/api/v3/write_lp` như Core |

Ví dụ dữ liệu dùng chung:

```text
cpu,host=lab-01,env=dev usage_user=41.2
sensor,device_id=s-01,site=factory-a temperature_c=26.4
device_event,device_id=s-01,level=warn active=true
```

Phần trước dấu cách là **measurement và tags**; phía sau là **fields**; nếu bỏ timestamp, server nhận ghi thường gắn thời gian hiện tại. Trong bài thực hành vận hành thực tế, hãy cố định ý nghĩa và đơn vị timestamp (ví dụ nanosecond), số chữ số thập phân, type của field và chính sách retention. **Tags** thường dùng để lọc/nhóm series; đưa mọi ID duy nhất vào tags có thể tăng cardinality rất mạnh với TSM v1/v2. Telegraf và plugin của nó cũng cần được khóa version/config nếu bài kiểm tra phụ thuộc plugin, dù trọng tâm bài này là server/CLI/SDK.

## 8. Kiểm chứng trước khi chốt manifest

Đừng đánh dấu “đã khóa” chỉ sau khi cài gói thành công. Cần chứng minh **đúng instance, đúng công cụ, đúng hợp đồng dữ liệu** theo thứ tự:

1. **Server:** gọi `GET /ping` vào **URL mà ứng dụng thật đang dùng**; với v2 có thể xem thêm `GET /health`. Kiểm tra `x-influxdb-version`, `x-influxdb-build` hoặc version trong health response; đối chiếu server binary trong container/host. Reverse proxy có thể lọc header nên không coi việc không thấy version là version rỗng.
2. **CLI:** xác nhận đường dẫn binary và version (`influx version` trên CLI v2; `influxdb3 --version` trên v3; `influxd version` để xác minh server v1/v2). Tránh gọi bản CLI nằm ở PATH khác hoặc ở máy cá nhân rồi nhầm đó là server.
3. **SDK:** kiểm tra Python version, `pip show`, `pip freeze`, module import và các dependency. Phân biệt gói `influxdb`, `influxdb-client`, `influxdb3-python`.
4. **Ghi:** gửi một line protocol có **tags, field số và thời điểm đã biết** (hoặc bỏ timestamp và ghi nhận “server-assigned time”). Kiểm tra HTTP status/CLI output; ví dụ ghi HTTP thành công thường trả `204 No Content`.
5. **Đọc:** truy vấn đúng ngôn ngữ từ database/bucket tương ứng, xác nhận giá trị, tag và timestamp. Dùng cửa sổ thời gian vừa đủ, đặc biệt với Core.
6. **Persist và cô lập:** restart **cùng container/volume** nếu có bài kiểm tra lưu bền; giữ node ID. Thử dùng môi trường `dev` thay vì ghi nhầm vào `prod`. Không thực hiện bước xóa volume hoặc nâng cấp engine trong smoke test.
7. **Chốt chứng cứ:** ghi ngày kiểm tra, sản phẩm, server build, digest nếu có, CLI, SDK, kết quả truy vấn mẫu và người phụ trách. Chỉ sau đó mới đưa manifest và lockfile vào review.

### Bảng chẩn đoán các lỗi thường gặp

| Dấu hiệu | Kiểm tra khả dĩ | Hướng xử lý |
|---|---|---|
| Chạy Flux trả “not supported” | Có đang chạm **InfluxDB 3**? | Chọn SQL/InfluxQL của v3 hoặc dùng đúng nhánh v2 |
| CLI `influx version` ra 2.9.1, server ra 2.10.1 | CLI v2 **version riêng** | Bình thường nếu tính năng/API qua kiểm thử; ghi cả hai |
| `404` khi gọi `/api/v3/query_sql` | Đang chạm v2, sai gateway hay sai Cloud product? | Xác minh product/endpoint, không nâng version bừa |
| `401`/`403` | Token thiếu, sai loại hoặc thiếu quyền; có thể probe v3 cần token | Dùng token đúng API, không dán bí mật vào log |
| `200`/`204` khi write nhưng query không ra hàng | Sai database/bucket/org; timestamp ngoài range; precision sai | So sánh đích ghi/đọc, mở rộng khoảng thời gian phù hợp |
| SDK v3 lỗi gRPC/Flight trong khi HTTP SQL hoạt động | Proxy/TLS/Flight, mạng, tương thích SDK | Kiểm tra Flight transport và đúng SDK |
| Restart mất dữ liệu | `memory` object store, volume không mount, thay node ID hoặc khác instance | Cố định storage config/volume và chứng minh persist |
| Sau `docker pull` kết quả khác dù tag không đổi | Tag có thể trôi hoặc đổi platform | So sánh digest, platform, config và endpoint |

## 9. Bài tập tự đánh giá và tiêu chí hoàn thành

Hãy lấy một dự án giả định: Telegraf đo CPU mỗi 10 giây, cảm biến nhiệt độ mỗi phút, sự kiện thiết bị khi trạng thái đổi. Chọn **một** nhánh từ bảng ở mục 1, ghi một điểm CPU qua API/CLI rồi truy vấn lại. Với nhánh đã chọn, trả lời: *vì sao chọn nhánh này; version server/CLI/SDK nào; nếu token/API/precision sai sẽ phát hiện ở bước nào; có thể tái hiện trên máy khác từ những bằng chứng gì?*

**Một bài thực hành đạt yêu cầu** có đủ:

- Bản chọn nhánh nêu **sản phẩm cụ thể** và lý do, không chỉ ghi “InfluxDB”.
- Version đầy đủ của **server + CLI + SDK** (và runtime), cùng **nguồn cài** và image digest nếu dùng Docker.
- Tên database/bucket, ngôn ngữ và API ghi/truy vấn **đúng thế hệ**.
- Mẫu line protocol, kết quả ghi–đọc thực tế, điều kiện về timestamp và retention.
- Ghi chú rõ Cloud/Enterprise nếu server hoặc storage do nhà cung cấp quản lý hay chưa xác minh.

## Nguồn đối chiếu phiên bản và API

Các liên kết là tài liệu chính thức của InfluxData và registry/package index; nên đối chiếu lại theo **ngày chạy thực tế** trước khi áp dụng cho môi trường sản xuất:

1. [Docker Hub — influxdb official image và tags](https://hub.docker.com/_/influxdb/tags): xác nhận `1.13.2`, `2.10.1`, `3.12.3-core`, `3.12.3-enterprise`.
2. [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/) và [Get started: Set up](https://docs.influxdata.com/influxdb3/core/get-started/setup/): pin image, volume, UID 1500, node ID, token.
3. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) và [InfluxDB 3 CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/): SQL/InfluxQL, giới hạn dải truy vấn Core và cú pháp CLI.
4. [InfluxDB OSS v2 — Install](https://docs.influxdata.com/influxdb/v2/install/) và [influx CLI](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/): server `2.10.1`, CLI riêng `2.9.1`.
5. [InfluxDB OSS v1 documentation](https://docs.influxdata.com/influxdb/v1/): cách làm việc với database/retention policy và InfluxQL.
6. [PyPI — influxdb3-python](https://pypi.org/project/influxdb3-python/0.21.0/), [influxdb-client](https://pypi.org/project/influxdb-client/1.50.0/) và [influxdb](https://pypi.org/project/influxdb/5.3.2/): tên gói và bản SDK dùng trong ví dụ.
7. [InfluxDB 3 Core — Compatibility APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/): endpoint v1/v2 tương thích khi chuyển công cụ ingest từ hệ cũ.

**Điểm mấu chốt:** khóa phiên bản là khóa **một hợp đồng thực hành đã kiểm chứng** gồm server, CLI, SDK, API, dữ liệu và cấu hình lưu trữ. Khi từng thành phần được nhận diện và thử ghi–đọc trên đúng instance, bài học về tags/fields/timestamp, Telegraf, retention, cảnh báo và tối ưu vận hành mới có thể được tái hiện một cách đáng tin cậy.
