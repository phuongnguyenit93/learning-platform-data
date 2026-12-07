# Chạy Docker và Docker Compose với image được cố định phiên bản

## Mục tiêu và phạm vi thực hành

InfluxDB được dùng để lưu chuỗi thời gian như CPU/RAM, nhiệt độ cảm biến và sự kiện thiết bị. Khi học cách ghi dữ liệu với Telegraf, truy vấn SQL/InfluxQL/Flux, đặt retention hoặc kiểm tra cảnh báo, **môi trường thực hành phải tái lập được**. Nếu sử dụng `influxdb:latest`, hai người thực hành vào hai thời điểm có thể tải các thế hệ InfluxDB khác nhau và gặp những API, lệnh CLI, storage engine hoặc hành vi khởi tạo khác nhau.

Bài thuộc chương **Cài đặt và công cụ** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Trọng tâm là cách chạy **một instance InfluxDB trong Docker**, chuyển cấu hình ấy sang **Docker Compose**, ghim **image tag theo phiên bản patch** và xác minh phiên bản thực chạy. Bài cung cấp lab chính cho **InfluxDB 3 Core**, lab thay thế cho **InfluxDB 2 OSS** và cách nhận diện nhánh **InfluxDB 1/Enterprise/Cloud**. Các thao tác khởi tạo, kết nối, ghi điểm và đọc lại là một phần của quá trình kiểm chứng; chưa bàn sâu cách thiết kế dashboard hay triển khai HA.

Sau khi hoàn thành, bạn có thể:

1. Chọn image theo **sản phẩm và thế hệ InfluxDB**; phân biệt tag nổi (`latest`, `2`, `3-core`) với tag ghim đầy đủ (`3.12.3-core`).
2. Tạo Docker volume bền vững, ánh xạ cổng an toàn, chạy bằng `docker run` và cấu hình tương đương bằng Compose.
3. Ghim image bằng **digest SHA-256** nếu yêu cầu tái lập tuyệt đối; lưu thêm kiến trúc CPU và cấu hình.
4. Khởi tạo token/database hoặc user/organization/bucket theo đúng phiên bản, ghi và truy vấn thử một point.
5. Xác minh dữ liệu tồn tại sau restart/recreate, nhận biết các lỗi quyền volume, cổng, token, endpoint và lệnh CLI.

> **Môi trường:** các lệnh shell bên dưới giả định **Bash** trên Linux/macOS hoặc **WSL 2** với Docker Desktop trên Windows. Trong PowerShell, cú pháp `$VAR`, `read -s` và dấu nối dòng `\` khác; có thể chạy toàn bộ ví dụ Bash trong WSL. Các tệp `compose.v3.yaml`, `compose.v2.yaml` và `secrets/*` được trình bày dưới dạng *mẫu để người học tạo trong thư mục lab riêng*; bài này không tạo những tệp đó trong repository.

## 1. Phải chọn image của đúng sản phẩm

| Nhánh dùng để học | Image Docker cố định theo ví dụ | Cổng trong container | Nơi lưu dữ liệu chính | Ngôn ngữ/API truy vấn |
|---|---|---|---|---|
| **InfluxDB 1 OSS** (legacy) | `influxdb:1.13.2` | `8086` | `/var/lib/influxdb` | InfluxQL, `/query` |
| **InfluxDB 2 OSS** | `influxdb:2.10.1` | `8086` | `/var/lib/influxdb2` và config `/etc/influxdb2` | Flux trên `/api/v2/query`; InfluxQL tương thích |
| **InfluxDB 3 Core** (**lab chính**) | `influxdb:3.12.3-core` | `8181` | Data dir chỉ định với `--object-store file` | SQL/InfluxQL, `/api/v3/query_sql` |
| **InfluxDB 3 Enterprise** | `influxdb:3.12.3-enterprise` | `8181` | Phụ thuộc cấu hình Enterprise, topology, engine | SQL/InfluxQL, quản trị theo Enterprise |
| **Cloud managed** | Không có image server tự chạy tương ứng | Endpoint dịch vụ | Do nhà cung cấp quản lý | Chọn đúng API của sản phẩm cloud |

Các tag ví dụ ở bảng được đối chiếu với Docker Hub và tài liệu InfluxData vào **07/12/2026**. Chúng là **mốc bài thực hành**, không phải bảo đảm luôn là bản mới nhất hoặc bản được hỗ trợ lâu nhất. Với hệ thống hiện hữu, chọn **đúng phiên bản đang dùng** khi phục hiện sự cố; không thay image chỉ để trùng ví dụ. `3.12.3-core` và `3.12.3-enterprise` khác **sản phẩm**, không chỉ khác nhãn.

**Vì sao không dùng `latest`?** Tag chỉ là **tham chiếu có thể thay đổi** trong Docker registry. `latest` không có nghĩa là image an toàn nhất, cũng không cho biết major version. InfluxData đã cảnh báo về thay đổi mapping của `latest` giữa các thế hệ; vì vậy tuyệt đối không dùng nó cho bài cần tái lập. Các tag `3-core`, `2`, `3.12-core` cũng có thể **trôi theo patch**. Hãy ghi đủ **major.minor.patch + hậu tố sản phẩm**.

### Thuật ngữ version cần ghi trong báo cáo lab

```text
Docker image tag:  influxdb:3.12.3-core
Server binary:     influxdb3 --version -> 3.12.3 (kiểm tra thực tế)
CLI:               influxdb3 nằm trong image 3 Core
SDK ứng dụng:      được ghim riêng, ví dụ influxdb3-python
Docker platform:   linux/amd64 hoặc linux/arm64
Image digest:      sha256:<chuỗi digest thực tế của registry>
```

Server, CLI và SDK **không cùng một hệ version**. Ở InfluxDB 2, `influxd` (server) và `influx` CLI có thể có phiên bản khác nhau; ở InfluxDB 3, binary `influxdb3` được gọi qua subcommand quản trị. Cần kiểm tra phiên bản **trên container thực sự phục vụ lưu lượng**, không suy từ client cài trên máy cá nhân.

## 2. Chuẩn bị host và kiểm tra công cụ

Yêu cầu tối thiểu: Docker Engine/Docker Desktop hoạt động, **Docker Compose V2 plugin** (lệnh có dấu cách `docker compose`), đủ dung lượng image và dữ liệu, mạng để pull từ registry. Host Windows nên dùng Docker Desktop với Linux containers và WSL 2. Nếu Docker daemon chưa chạy, mọi lệnh `docker run`/`docker compose` sẽ báo lỗi kết nối daemon.

```bash
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker image ls influxdb
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
```

Đọc hai mặt của `docker version`: **Client** (Docker CLI) và **Server** (daemon). `docker info` cho biết daemon chạy Linux hay Windows; image InfluxDB ở bài này chạy như Linux container. Trước khi bắt đầu, xem cổng host `8181` hoặc `8086` đã bị container khác chiếm hay chưa. Không cần chạy đồng thời tất cả nhánh; chọn **một nhánh lab** phù hợp mục tiêu.

### Cấu trúc một workspace thực hành

Các khối mã dưới đây là ví dụ cấu trúc *thư mục do người học tự tạo*, không phải tệp đã được sinh:

```text
influx-lab/
├── compose.v3.yaml       # chỉ chạy lab v3 Core
├── compose.v2.yaml       # chỉ chạy lab v2 OSS nếu học Flux
├── secrets/              # chỉ dùng trong lab v2; tuyệt đối không commit
│   ├── influxdb2-username
│   ├── influxdb2-password
│   └── influxdb2-token
└── image-lock.txt        # manifest ghi tag/digest/platform sau khi quan sát
```

Đặt `secrets/` trong `.gitignore` của dự án riêng; các chuỗi token/mật khẩu không được đưa vào Git, ảnh chụp màn hình hay log chia sẻ. Chạy Compose từ cùng thư mục chứa file mẫu để đường dẫn secrets tương đối được phân giải đúng.

## 3. Lab A — InfluxDB 3 Core bằng Docker Run

Nhánh v3 Core thích hợp nếu đang học **tags, fields, timestamp, SQL** và dữ liệu metrics/sensor mới. Core sử dụng lưu trữ **Parquet** và giới hạn khoảng thời gian của **một truy vấn** ở khoảng 72 giờ; nó không cung cấp Flux. Đừng áp lệnh khởi tạo `DOCKER_INFLUXDB_INIT_*` của v2 cho image v3.

### A1. Pull image đã ghim và kiểm tra metadata

```bash
docker pull influxdb:3.12.3-core
docker image inspect influxdb:3.12.3-core \
  --format 'Image={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
docker image inspect influxdb:3.12.3-core \
  --format '{{json .RepoDigests}}'
```

Lệnh `inspect` lấy **giá trị thật** của image được pull; không viết cứng một digest từ máy khác vào cấu hình. `RepoDigests` có thể chứa digest tham chiếu manifest/manifest list, trong khi `Image ID` là digest cấu hình image. Cần phân biệt hai loại; để pin trong Compose, dùng dạng `repository@sha256:<registry digest>` đã xác minh.

### A2. Tạo named volume và cấp quyền cho image

InfluxDB 3 Core Docker chạy bằng **user không phải root, UID/GID 1500:1500**. Nếu mount bind directory/named volume không thể ghi, server có thể không khởi động hoặc không tạo file WAL/object store. Với một volume lab mới, cấp quyền trước khi start:

```bash
docker volume create influxdb3-run-data

# Chỉ chạy chown trên volume lab vừa tạo, không trỏ vào thư mục dữ liệu production.
docker run --rm --user root \
  --volume influxdb3-run-data:/var/lib/influxdb3/data \
  --entrypoint chown \
  influxdb:3.12.3-core 1500:1500 /var/lib/influxdb3/data
```

Named volume được Docker quản lý, ít gặp lỗi quyền do Windows/WSL file sharing hơn bind mount. Với bind mount, phải tạo thư mục host và cấp quyền write cho UID 1500; trên Docker Desktop cơ chế ánh xạ quyền có thể khác Linux bản địa, nên luôn kiểm tra log và thử ghi thật.

### A3. Chạy server với file object store bền vững

```bash
docker run --detach \
  --name influxdb3-run \
  --publish 127.0.0.1:8181:8181 \
  --volume influxdb3-run-data:/var/lib/influxdb3/data \
  influxdb:3.12.3-core influxdb3 serve \
    --node-id lab-run-01 \
    --object-store file \
    --data-dir /var/lib/influxdb3/data

docker ps --filter name=influxdb3-run
docker logs --tail 80 influxdb3-run
docker exec influxdb3-run influxdb3 --version
curl -sS -i http://127.0.0.1:8181/ping
```

Giải nghĩa:

- `--publish 127.0.0.1:8181:8181`: chỉ công khai cổng **8181** lên **loopback host**; không mặc định mở Internet/LAN. Server trong container vẫn lắng nghe cổng container `8181`.
- `--node-id lab-run-01`: định danh node ảnh hưởng đường lưu trữ; phải **giữ nguyên** khi dùng lại dữ liệu cũ.
- `--object-store file` và `--data-dir`: ghi bền vào volume; `--object-store memory` **không phù hợp** cho bài kiểm tra dữ liệu còn sau restart.
- `--name` giúp truy cập chính container chạy server; tag `3.12.3-core` ghim phiên bản code.

**Kiểm tra đầu tiên:** `GET /ping` có thể trả header `x-influxdb-version` và `x-influxdb-build`; sau khi bật token, request không có token có thể nhận lỗi xác thực. Dùng `GET`, không phụ thuộc `HEAD /ping`. Nếu server chưa sẵn sàng, xem `docker logs` và đợi startup hoàn tất theo trạng thái thực tế.

### A4. Tạo admin token trước khi mở truy cập từ nơi khác

```bash
# Chạy một lần trên instance mới; lưu kết quả trong secret manager.
docker exec -it influxdb3-run influxdb3 create token --admin
```

Token operator có quyền cao và chỉ được hiển thị lúc tạo; không ghi nguyên văn vào tài liệu lab. **Trước khi có operator token**, endpoint khởi tạo token của InfluxDB 3 Core có một giai đoạn chấp nhận yêu cầu chưa xác thực, nên luôn **giữ bind host loopback** (hoặc cô lập bằng firewall) cho đến khi tạo xong token. Trên deployment tự động/production, cân nhắc **preconfigured admin token** theo hướng dẫn riêng thay vì chờ lệnh thủ công.

Trong Bash, nhập token vào biến môi trường cục bộ (không ghi trực tiếp trong lệnh):

```bash
read -r -s -p 'InfluxDB 3 token: ' INFLUX3_TOKEN
printf '\n'
```

### A5. Tạo database, gửi một point và đọc lại

```bash
# CLI trong container và dùng token của lab từ host:
docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUX3_TOKEN" \
  influxdb3-run influxdb3 create database lab_metrics

# Ghi qua HTTP API native v3; bỏ timestamp để server dùng thời điểm hiện tại.
curl -sS -i --request POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  --header "Authorization: Bearer $INFLUX3_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'cpu,host=lab-01,env=dev usage_pct=42.5,cores=8i'

# SQL qua API v3:
curl -sS -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUX3_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode "q=SELECT time,host,usage_pct,cores FROM cpu WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 5"
```

Point trên có measurement/table `cpu`, hai tags `host` và `env`, hai fields `usage_pct` (float) và `cores` (integer nhờ hậu tố `i`). Khi bỏ timestamp, server gán thời gian tại lúc ghi; dữ liệu mới thuận tiện kiểm tra trong khoảng một giờ. Ghi thành công thường trả **HTTP 204**; response query nên có `host=lab-01` và `usage_pct=42.5`. `accept_partial=false` giúp bài thực hành không vô tình chấp nhận một phần batch khi có dòng sai.

Lệnh `docker exec -e` chuyển token vào biến môi trường của process để thực hành; một người có quyền quản trị Docker/host vẫn có thể quan sát process/môi trường. Với sản xuất, dùng cơ chế quản lý secret được thiết kế cho hạ tầng đó.

### A6. Kiểm tra dữ liệu sau restart

```bash
docker stop influxdb3-run
docker start influxdb3-run
docker logs --tail 40 influxdb3-run

# Truy vấn toàn bộ các hàng gần nhất, không khóa vào cửa sổ 1 giờ:
curl -sS -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUX3_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SELECT time,host,usage_pct FROM cpu ORDER BY time DESC LIMIT 5'
```

Dữ liệu phải còn vì **named volume** tồn tại ngoài container và `node-id` vẫn là `lab-run-01`. Nếu kết quả thay đổi sau khi **đổi node-id hoặc dùng volume khác**, đó không phải lỗi SQL; bạn có thể đang trỏ vào một namespace lưu trữ khác. `docker stop/start` chỉ kiểm tra restart cùng container; phần Compose sẽ kiểm chứng cả **recreate** container với volume giữ nguyên.

## 4. Lab B — Cấu hình tương đương bằng Docker Compose V2

Docker Compose mô tả các thông số chạy server dưới dạng YAML có thể review: **image**, **command**, **ports**, **volumes**, restart policy. Compose **không phải** một phiên bản khác của InfluxDB và **không tự chốt image** nếu file vẫn dùng tag nổi.

### B1. Compose cho InfluxDB 3 Core

Tạo tệp **`compose.v3.yaml`** trong thư mục lab riêng với nội dung:

```yaml
services:
  influxdb3:
    image: influxdb:3.12.3-core
    ports:
      - "127.0.0.1:8181:8181"
    command:
      - influxdb3
      - serve
      - --node-id=lab-compose-01
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - influxdb3_data:/var/lib/influxdb3/data
      - influxdb3_plugins:/var/lib/influxdb3/plugins
    restart: unless-stopped

volumes:
  influxdb3_data:
    name: influxdb3-compose-data
  influxdb3_plugins:
    name: influxdb3-compose-plugins
```

File này cố định **image tag** và **node ID**. Compose tự quản lý network cho service `influxdb3`; nếu sau này thêm container Telegraf cùng file, hostname kết nối nội bộ sẽ là `http://influxdb3:8181`. Ngược lại, client chạy **trên host** dùng `http://127.0.0.1:8181`. `localhost` **bên trong Telegraf container** chỉ là chính container Telegraf, không phải database.

**Quan trọng:** Lab A đang chiếm host port `8181`. Trước khi chuyển sang Lab B, dừng nó bằng `docker stop influxdb3-run`; hai lab dùng **hai volume và node-id khác nhau**, không chia sẻ dữ liệu. Nếu muốn cùng chạy, đổi **host port** trong Compose thành `127.0.0.1:8281:8181` rồi truy cập qua `8281`; giữ cổng trong container là `8181`.

### B2. Chuẩn bị quyền cho hai named volume Compose

```bash
docker volume create influxdb3-compose-data
docker volume create influxdb3-compose-plugins

docker run --rm --user root \
  -v influxdb3-compose-data:/var/lib/influxdb3/data \
  --entrypoint chown influxdb:3.12.3-core \
  1500:1500 /var/lib/influxdb3/data

docker run --rm --user root \
  -v influxdb3-compose-plugins:/var/lib/influxdb3/plugins \
  --entrypoint chown influxdb:3.12.3-core \
  1500:1500 /var/lib/influxdb3/plugins
```

Đây là bước chuẩn bị **một lần với volume rỗng**, trước khi server ghi dữ liệu. Không chạy thao tác thay đổi quyền không kiểm soát lên volume production có dữ liệu. Nếu dùng bind mount, thay bước này bằng cách cấp quyền sở hữu/chế độ truy cập đúng trên host.

### B3. Validate, chạy, quan sát log và xác minh server

```bash
# Chạy ở thư mục chứa compose.v3.yaml
docker compose -f compose.v3.yaml config --quiet
docker pull influxdb:3.12.3-core
docker compose -f compose.v3.yaml up -d --pull never
docker compose -f compose.v3.yaml ps
docker compose -f compose.v3.yaml logs --tail=80 influxdb3
docker compose -f compose.v3.yaml exec influxdb3 influxdb3 --version
curl -sS -i http://127.0.0.1:8181/ping
```

`config --quiet` kiểm tra cú pháp Compose; `up -d` khởi động ở chế độ detach, `logs` giúp chẩn đoán. `--pull never` dùng **image đã pull** và tránh Compose âm thầm tải tag khác trong lần chạy này. Nhưng **tag vẫn có thể được gắn lại** khi một người chủ động `docker pull` lần nữa; cách khóa hoàn toàn phải dùng **digest** ở phần 7.

Sau khi chạy, tạo **operator token riêng cho Lab B**:

```bash
docker compose -f compose.v3.yaml exec influxdb3 \
  influxdb3 create token --admin

read -r -s -p 'InfluxDB 3 Compose token: ' INFLUX3_COMPOSE_TOKEN
printf '\n'

docker compose -f compose.v3.yaml exec \
  -e INFLUXDB3_AUTH_TOKEN="$INFLUX3_COMPOSE_TOKEN" \
  influxdb3 influxdb3 create database lab_metrics
```

Token của **Lab A** không có tác dụng với Lab B vì chúng dùng **volume/catalog khác nhau**. Tạo token đúng một lần khi instance chưa có operator token, giữ trong secret store; cần quay về đây khi chạy các lệnh HTTP ghi/đọc giống mục A5 nhưng thay biến token bằng `$INFLUX3_COMPOSE_TOKEN`.

### B4. Recreate container mà giữ dữ liệu

Sau khi ghi thử một point vào Lab B, thực hiện:

```bash
# Loại bỏ service container/network của project Compose, GIỮ named volumes.
docker compose -f compose.v3.yaml down
docker compose -f compose.v3.yaml up -d --pull never
docker compose -f compose.v3.yaml ps
docker compose -f compose.v3.yaml logs --tail=30 influxdb3

# Dùng lại token Lab B để đọc dữ liệu:
curl -sS -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUX3_COMPOSE_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SELECT time,host,usage_pct FROM cpu ORDER BY time DESC LIMIT 5'
```

**Kết luận mong đợi:** dữ liệu còn sau `down` và `up` vì **named volumes không bị xóa**. Tuyệt đối **không** thêm `-v` vào `docker compose down -v` trong bài kiểm chứng lưu bền: cờ này xóa các named volume do Compose quản lý và có thể mất dữ liệu lab. `docker volume prune` hay `docker system prune --volumes` cũng cần đặc biệt thận trọng.

## 5. Lab thay thế — InfluxDB 2 OSS với Compose và secrets

Nhánh này dành cho bài cần **Flux**, **bucket**, task và UI tích hợp của InfluxDB 2. Nó không dùng các endpoint native `/api/v3/*`, các flag `influxdb3 serve` hoặc biến `INFLUXDB3_AUTH_TOKEN`. Cổng host là `8086`, dữ liệu TSM ở `/var/lib/influxdb2`, cấu hình ở `/etc/influxdb2`.

### C1. Chuẩn bị ba secret file cho setup lần đầu

Ví dụ Bash **trong thư mục lab riêng**:

```bash
umask 077
mkdir -p secrets
printf '%s' 'labadmin' > secrets/influxdb2-username

read -r -s -p 'InfluxDB 2 admin password: ' INFLUX2_PASSWORD
printf '\n'
printf '%s' "$INFLUX2_PASSWORD" > secrets/influxdb2-password
unset INFLUX2_PASSWORD

read -r -s -p 'InfluxDB 2 operator token: ' INFLUX2_OPERATOR_TOKEN
printf '\n'
printf '%s' "$INFLUX2_OPERATOR_TOKEN" > secrets/influxdb2-token
unset INFLUX2_OPERATOR_TOKEN
```

Đặt secret files **ngoài Git**, phân quyền chặt, đừng dùng token ngắn/dễ đoán. Các secret này sẽ được gắn vào container qua `/run/secrets/...`. Docker Compose secrets dành cho **lab self-hosted** không phải một secret store chuyên dụng; người có quyền đọc filesystem/container vẫn có thể truy cập.

### C2. Nội dung tệp `compose.v2.yaml`

```yaml
services:
  influxdb2:
    image: influxdb:2.10.1
    ports:
      - "127.0.0.1:8086:8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME_FILE: /run/secrets/influxdb2-username
      DOCKER_INFLUXDB_INIT_PASSWORD_FILE: /run/secrets/influxdb2-password
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN_FILE: /run/secrets/influxdb2-token
      DOCKER_INFLUXDB_INIT_ORG: laborg
      DOCKER_INFLUXDB_INIT_BUCKET: lab_metrics
    secrets:
      - influxdb2-username
      - influxdb2-password
      - influxdb2-token
    volumes:
      - influxdb2_data:/var/lib/influxdb2
      - influxdb2_config:/etc/influxdb2
    restart: unless-stopped

secrets:
  influxdb2-username:
    file: ./secrets/influxdb2-username
  influxdb2-password:
    file: ./secrets/influxdb2-password
  influxdb2-token:
    file: ./secrets/influxdb2-token

volumes:
  influxdb2_data:
  influxdb2_config:
```

Khác với v3, official image v2 có cơ chế **tự setup** từ `DOCKER_INFLUXDB_INIT_*` khi **data volume chưa có trạng thái**. Khi khởi động lại với volume đã setup, các giá trị môi trường đó **không tạo lại** user, token hoặc bucket. Nếu chỉnh `DOCKER_INFLUXDB_INIT_BUCKET` thành tên mới rồi `up -d`, bucket cũ không tự đổi: cần thao tác quản trị trên instance.

### C3. Chạy và kiểm chứng thông số v2

```bash
docker compose -f compose.v2.yaml config --quiet
docker pull influxdb:2.10.1
docker compose -f compose.v2.yaml up -d --pull never
docker compose -f compose.v2.yaml ps
docker compose -f compose.v2.yaml logs --tail=80 influxdb2
docker compose -f compose.v2.yaml exec influxdb2 influxd version
curl -sS http://127.0.0.1:8086/health
```

Kỳ vọng `influxd version` và trường `version` của `/health` xác nhận **server 2.10.1**; giao diện web của v2 ở `http://127.0.0.1:8086`. Lệnh `influx version` là phiên bản **CLI** và không phải bằng chứng về phiên bản server. Nếu có lỗi khởi tạo, xem log, quyền đọc secret file và **trạng thái volume** trước khi thử lại; không dùng `down -v` để “sửa nhanh” nếu cần dữ liệu cũ.

Thử ghi một point bằng API v2, với token lấy lại qua prompt của host (không đọc giá trị từ log):

```bash
read -r -s -p 'InfluxDB 2 token: ' INFLUX2_TOKEN
printf '\n'

curl -sS -i -X POST \
  'http://127.0.0.1:8086/api/v2/write?org=laborg&bucket=lab_metrics&precision=ns' \
  -H "Authorization: Token $INFLUX2_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=lab-01,env=dev usage_pct=42.5'

curl -sS -X POST \
  'http://127.0.0.1:8086/api/v2/query?org=laborg' \
  -H "Authorization: Token $INFLUX2_TOKEN" \
  -H 'Accept: application/csv' \
  -H 'Content-Type: application/vnd.flux' \
  --data 'from(bucket: "lab_metrics") |> range(start: -1h) |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_pct")'
```

Ghi thành công trả `204 No Content`; query Flux nên có `_measurement=cpu` và `_value=42.5`. Khác với SQL v3, Flux ánh xạ dữ liệu ra các cột `_time`, `_measurement`, `_field`, `_value` cùng các tags. Kiểm tra lại URI, tên `org` và `bucket` nếu không thấy dữ liệu.

### Nếu đang học InfluxDB 1 OSS

InfluxDB 1 là nhánh **legacy** với InfluxQL và volume `/var/lib/influxdb`; không tái sử dụng volume/cấu hình của v2/v3. Ví dụ Docker tối giản cho một lab localhost khác cổng:

```bash
docker volume create influxdb1-lab-data
docker run -d --name influxdb1-lab \
  -p 127.0.0.1:8286:8086 \
  -v influxdb1-lab-data:/var/lib/influxdb \
  influxdb:1.13.2
docker exec influxdb1-lab influxd version
curl -sS -i http://127.0.0.1:8286/ping
```

Ví dụ chỉ chứng minh cách **pin image và volume**. V1 còn cần tạo database/retention policy và cấu hình xác thực riêng để dùng ngoài lab. Docker v1/v2/v3 có **cấu trúc storage không tương thích trực tiếp**; không đổi mỗi image tag và giữ volume cũ rồi gọi đó là upgrade an toàn.

## 6. Image tag và digest: hai cấp độ khóa phiên bản

### 6.1. Tag phiên bản đầy đủ có lợi gì?

Ví dụ:

```yaml
services:
  influxdb3:
    image: influxdb:3.12.3-core
```

Tag này mô tả **đúng bản phần mềm** và dễ review. Tuy nhiên Docker registry **có thể thay đổi tag trỏ tới manifest khác** (do nhà phát hành rebuild hoặc các thay đổi registry). Nếu cả đội cần **cùng một tập byte của image**, phải khóa thêm **digest của chính image đã phê duyệt**.

### 6.2. Lấy digest thực và dùng trong Compose

```bash
docker pull --platform linux/amd64 influxdb:3.12.3-core
docker image inspect influxdb:3.12.3-core \
  --format '{{json .RepoDigests}}'
docker image inspect influxdb:3.12.3-core \
  --format '{{.Os}}/{{.Architecture}}'
```

Kiểm tra `RepoDigests`, registry và platform thực tế. Sau khi đã có **đầy đủ** chuỗi `sha256:<digest>` xác thực, có thể thay dòng image trong Compose bằng **ví dụ cú pháp** sau:

```yaml
services:
  influxdb3:
    # Thay placeholder bằng digest từ registry đã kiểm chứng.
    image: influxdb@sha256:REPLACE_WITH_REAL_DIGEST
    platform: linux/amd64
```

`REPLACE_WITH_REAL_DIGEST` là **placeholder, không phải image chạy được**. Đừng lấy checksum của tarball từ trang download gán làm Docker manifest digest. Digest của **manifest list đa kiến trúc** và digest của **manifest image từng kiến trúc** cũng có thể khác; ghi lại đúng nguồn và platform để tránh “works on my machine”.

**Cách triển khai có thể review:** trong tài liệu lab ghi cả tag tham chiếu (`influxdb:3.12.3-core`), digest thực, platform, ngày xác minh và tên người duyệt. Trong Compose production dùng digest immutable, còn tag/dòng version có thể lưu riêng để người vận hành đọc dễ hơn.

### 6.3. Lockfile ngoài image

Chỉ pin Docker image chưa đủ cho kết quả tái lập. Một bản ghi môi trường cần thêm:

| Thành phần | Giá trị ví dụ | Vì sao cần |
|---|---|---|
| Image | `influxdb:3.12.3-core` | Phiên bản server/sản phẩm |
| Digest và platform | SHA-256 quan sát được + `linux/amd64` | Đúng byte/kiến trúc |
| Compose config | Revision Git của `compose.v3.yaml` | Port, volume, command, restart policy |
| Node ID | `lab-compose-01` | Khớp catalog/object-store prefix cũ |
| Storage backend | `file`, volume `influxdb3-compose-data` | Xác định dữ liệu nằm ở đâu |
| Database/retention | `lab_metrics`, chính sách ngày | Query và vòng đời dữ liệu |
| CLI/SDK/Telegraf | Versions riêng, thông tin API | Không nhầm client với server |
| Thời điểm và bằng chứng | Version headers/health, kết quả smoke test | Chứng minh runtime khớp manifest |

## 7. Lưu trữ bền vững, backup và giới hạn của lab

Docker container **có thể xóa và tạo lại**, nhưng dữ liệu DB phải ở storage độc lập. Phân biệt:

| Cơ chế | Sau restart cùng container | Sau recreate container | Lưu ý |
|---|---|---|---|
| **Container writable layer** (không mount) | Thường còn | **Mất nếu xóa container cũ** | Không thích hợp dữ liệu lâu dài |
| **Named volume** | Còn | Còn **nếu dùng lại cùng volume** | Dễ thực hành, Docker quản lý đường dẫn |
| **Bind mount** | Còn | Còn nếu map đúng thư mục host | Cần quyền, file sharing, backup host |
| **InfluxDB 3 object store `memory`** | Không bảo đảm | Không | Dùng demo nhất thời, không kiểm tra persist |
| **S3/object storage được cấu hình** | Còn theo chính sách object store | Còn nếu truy cập lại đúng bucket/prefix/node | Phù hợp kiến trúc khác, có quản trị IAM/backup riêng |

**Volume persistence không đồng nghĩa có bản backup hợp lệ.** Cơ sở dữ liệu có thể gồm WAL, catalog, metadata và file lưu trữ được cập nhật khi server chạy; việc copy file tùy tiện trong lúc đang ghi có thể không tạo snapshot nhất quán. Khi cần backup production, làm theo hướng dẫn **backup/restore phù hợp đúng phiên bản và engine**, diễn tập restore trên môi trường tách biệt, xác nhận điểm dữ liệu và quyền truy cập sau restore. Đối với InfluxDB 3 Enterprise, còn phải xác định engine Parquet cũ hay engine nâng cấp và topology của cụm.

### Các lệnh vận hành an toàn để quan sát

```bash
docker volume ls
docker volume inspect influxdb3-compose-data
docker compose -f compose.v3.yaml ps
docker compose -f compose.v3.yaml logs --tail=100 influxdb3
docker stats --no-stream
```

`docker volume inspect` không kiểm tra tính nhất quán dữ liệu của InfluxDB; nó chỉ cho biết volume Docker. `docker stats` cho mẫu CPU/memory/container; xem metric chuỗi thời gian do ứng dụng phát ra nếu muốn đánh giá ingest/query.

## 8. Kết nối Telegraf và ứng dụng với Compose

Sự khác nhau giữa **host endpoint** và **service DNS** là lỗi thường gặp khi đưa Telegraf vào container:

```text
Ứng dụng chạy trên host
     |
     | http://127.0.0.1:8181
     v
Docker host port 8181 ---> Compose service "influxdb3":8181
                                 ^
                                 |
                      http://influxdb3:8181
                                 |
                       Telegraf cùng network
```

Khi Telegraf ở cùng project Compose, sử dụng hostname service `influxdb3`; **không dùng** `localhost:8181` vì nó sẽ trỏ vào Telegraf container. Nếu Telegraf được chạy trên host, dùng `127.0.0.1:8181`. Với InfluxDB 2, service là `influxdb2` và cổng `8086`.

Line Protocol gửi đến v3 Core bằng API native hoặc API v1/v2 tương thích; Telegraf có thể dùng plugin `[[outputs.influxdb_v2]]` với database v3 được ánh xạ qua tham số bucket ở API tương thích. Vì thế **tên plugin v2 không có nghĩa server phải là v2**. Cần khóa cả **version của image Telegraf**, plugin, config và secret token nếu bổ sung container này; không tự mặc định những route chỉ có ở Core sẽ dùng được với mọi sản phẩm cloud.

**Đừng chỉ dùng `depends_on` để thay thế kiểm tra ready.** Compose có thể khởi động container theo thứ tự nhưng InfluxDB vẫn đang load catalog hoặc chưa có token/database. Thiết lập readiness probe phù hợp với sản phẩm và quyền; ứng dụng/Telegraf cần retry có backoff khi gặp lỗi kết nối. Tránh healthcheck dùng `curl` *bên trong container* khi image không có sẵn binary `curl`; dùng công cụ thực có trong image hoặc probe từ host/client.

## 9. Bảng chẩn đoán lỗi Docker và Compose

| Triệu chứng | Nguyên nhân hay gặp | Hướng kiểm tra và xử lý |
|---|---|---|
| `Cannot connect to Docker daemon` | Docker Engine/Desktop chưa chạy hoặc context sai | `docker version`, `docker context ls`, bật daemon đúng |
| `port is already allocated` | Host 8086/8181 đang có service khác | `docker ps`; dừng lab khác hoặc đổi **host port** |
| Container v3 thoát ngay, báo `Permission denied` | UID 1500 không ghi được volume/bind mount | Kiểm tra mount và quyền; chown **volume lab** trước khi chạy |
| v3 sau recreate trống dữ liệu | Node ID, volume, data-dir hay object-store khác lần trước | Đối chiếu `--node-id`, `--data-dir` và tên volume |
| `docker compose config` lỗi | Sai YAML indent/colon, sai tên secret hoặc path | Sửa file mẫu; kiểm tra đường dẫn relative |
| v2 không tạo bucket/admin mới sau sửa env | `DOCKER_INFLUXDB_INIT_*` chỉ áp dụng lúc **setup lần đầu** | Quản trị trên server đang chạy; không xóa volume để tái setup |
| `401`/`403` khi ghi | Token sai hoặc không có quyền; token lab A dùng vào lab B | Xác minh token/DB/bucket, không in token ra logs |
| `404` khi gọi `/api/v3/query_sql` | Đang chạy v2 hoặc sai reverse proxy/endpoint | Xem header/build và route đúng thế hệ |
| `GET /ping` có version khác image đã chọn | Truy cập sai port/container hay proxy | `docker compose ps`, `docker exec ... --version`, kiểm tra URL |
| `docker pull` không tái lập byte cũ | Tag đã được thay đổi hoặc khác platform | Dùng digest đã duyệt cùng `platform` |
| Ghi `204` nhưng query không thấy point | Sai database/bucket, timestamp/precision hoặc range | Kiểm tra đích ghi/đọc, query theo thời gian gần nhất |
| V3 SQL báo `Flux not supported` | Dùng query Flux từ v2 lên v3 | Chuyển SQL/InfluxQL hoặc thực hành đúng nhánh 2 OSS |
| Telegraf trong container không kết nối `localhost` | `localhost` là chính Telegraf container | Dùng hostname Compose service và đúng port container |

### Ba mức xác minh khác nhau

1. **Container đang chạy:** `docker compose ps` hoặc `docker ps` có trạng thái running. Chưa khẳng định DB sẵn sàng.
2. **Server đúng phiên bản:** binary trong container + `GET /ping` hoặc `GET /health` (v2), đúng build/product. Chưa khẳng định ghi/đọc được.
3. **Đường dữ liệu hoạt động:** tạo/đọc database, ghi HTTP thành công, query trả đúng field/tag/timestamp, rồi thử restart/recreate. Đây là mức cần đạt cho bài thực hành.

## 10. Bài tập kết thúc và tiêu chí đạt

**Tình huống:** nhóm của bạn cần một lab cảm biến đo nhiệt độ và CPU, dữ liệu phải còn sau restart. Người A dùng Windows Docker Desktop, người B dùng Linux. Hai người phải đọc được cùng schema và query.

Thực hiện theo **một nhánh đã chọn** (mặc định v3 Core):

1. Ghi **product + image tag đầy đủ + platform** trước khi pull. Nếu cần tái lập byte tuyệt đối, ghi **digest** đã xác minh.
2. Chạy bằng `docker run` với named volume, bind cổng lên `127.0.0.1`, xác nhận `influxdb3 --version` và response `GET /ping`.
3. Tạo admin token an toàn, tạo database và ghi thử:

   ```text
   cpu,host=lab-01,env=dev usage_pct=42.5,cores=8i
   environment,device_id=sensor-01,site=factory-a temperature_c=26.4,humidity_pct=58.0
   ```

4. Chạy bản Compose **trên volume tách biệt**, tạo token/database cho instance đó, ghi lại hai point rồi truy vấn SQL.
5. `docker compose down` (không `-v`), `up -d` và kiểm tra lại **cùng hai point**. Lưu log/bằng chứng đã **che token**, cùng kết quả query và phiên bản binary.
6. Giải thích vì sao nếu nhóm B dùng `influxdb:latest` hoặc nhúng `localhost` vào container Telegraf thì bài có thể chạy khác nhóm A.

**Tiêu chí đạt:** đúng nhánh v3 Core `3.12.3-core` (hoặc nhánh đã ghi rõ), version header/binary phù hợp, image/digest/architecture được lưu, có volume bền vững, token không bị công khai, ghi được điểm có tags và fields, SQL trả đúng dữ liệu **sau recreate**, và có cấu hình Compose có thể review. Với nhánh v2, thay SQL/database thành Flux/org/bucket và chứng minh setup chỉ chạy ở volume mới.

## 11. Tài liệu gốc để đối chiếu khi triển khai

Các lệnh và tag trong bài dựa trên tài liệu chính thức; trước khi triển khai production phải đọc phiên bản tương ứng vì Docker image, flag và API có thể đổi theo bản phát hành:

1. [Docker Hub — InfluxDB official image và các tag](https://hub.docker.com/_/influxdb/tags) — tra cứu `influxdb:3.12.3-core`, `2.10.1`, `1.13.2` và thông tin từng platform.
2. [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/) — cách pin image version cụ thể và chọn kiến trúc.
3. [InfluxDB 3 Core — Set up (Docker và Compose)](https://docs.influxdata.com/influxdb3/core/get-started/setup/) — `influxdb3 serve`, node ID, volume, UID 1500, bind loopback, token và Compose.
4. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/get-started/write/) và [Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — ghi Line Protocol, truy vấn SQL/InfluxQL và kiểm chứng API.
5. [InfluxDB 2 OSS — Docker Compose](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/) — `DOCKER_INFLUXDB_INIT_*`, Docker secrets, data/config volume.
6. [InfluxDB 1 OSS — Install with Docker](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/) — cổng 8086, thư mục v1 và cách chạy container legacy.
7. [Docker Docs — Compose file reference](https://docs.docker.com/reference/compose-file/) và [Image digests](https://docs.docker.com/dhi/core-concepts/digests/) — cấu hình `image`, `ports`, `volumes`, `secrets` và pin bằng digest.

**Ghi nhớ:** một bài Docker/Compose InfluxDB có thể tái lập khi **sản phẩm, image tag/digest, platform, volume, node ID, API và kết quả ghi–đọc** đều được xác minh. Chạy được container chỉ là bước đầu; dữ liệu tồn tại đúng chỗ và còn sau recreate mới chứng minh cấu hình phù hợp cho học tập và vận hành.
