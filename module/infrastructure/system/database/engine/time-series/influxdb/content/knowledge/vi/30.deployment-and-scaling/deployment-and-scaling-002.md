# Vận hành một nút bằng dịch vụ hệ điều hành hoặc container

> **Chương:** Triển khai và mở rộng  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn phù hợp; thực hành thu thập bằng Telegraf, lưu giữ dữ liệu, cảnh báo và tối ưu vận hành.

## 1. Mục tiêu và phạm vi

Một triển khai một nút (single-node) chạy một tiến trình InfluxDB trên một máy chủ hoặc một container. Máy đó chịu trách nhiệm nhận request, xác thực, quản lý metadata, ghi WAL/buffer, lưu dữ liệu và phục vụ truy vấn. Dịch vụ systemd và container chỉ là hai cách đóng gói, khởi động và quản lý cùng một tiến trình; chúng không tự tạo bản sao dữ liệu hoặc khả năng failover.

Chủ đề này tập trung vào cách triển khai và vận hành một nút InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core hoặc InfluxDB 3 Enterprise. Các thế hệ có storage engine, config path, cổng và công cụ quản trị khác nhau. Không dùng một unit file, volume hay lệnh khởi động chung cho mọi phiên bản.

Sau bài học, người vận hành có thể:

- chọn package/systemd hoặc Docker/Compose theo yêu cầu của host;
- xác định đúng data directory, config, WAL, metadata và plugin directory;
- khởi động, dừng, kiểm tra health, đọc log và cập nhật cấu hình;
- giữ dữ liệu tồn tại sau khi container bị xóa hoặc thay image;
- chuẩn bị backup, nâng cấp, rollback và phục hồi một nút;
- nhận biết giới hạn của một nút khi yêu cầu có HA hoặc tăng tải vượt năng lực máy.

## 2. Chọn cách triển khai

| Cách chạy | Phù hợp khi | Điểm cần quản lý |
| --- | --- | --- |
| Package + systemd | Linux server ổn định, muốn service manager và log hệ điều hành | Package repository, config path, quyền service account, systemd unit |
| Binary tự quản lý + systemd unit riêng | Môi trường cần kiểm soát binary hoặc layout đặc biệt | Tự duy trì unit, user/group, sandbox, upgrade và checksum |
| Docker `run` | Thử nghiệm, lab hoặc một máy chủ đơn giản | Image tag, volume, restart policy, port binding, secrets |
| Docker Compose | Muốn khai báo cấu hình, volume, secrets và vòng đời bằng file | Compose project, secret files, image pinning và volume lifecycle |

Với InfluxDB 3 Core/Enterprise trên Linux production, DEB/RPM được khuyến nghị vì đi kèm systemd sandbox. Nếu dùng Docker, người vận hành phải tự cấu hình bảo vệ container, quyền volume và network exposure. <sup>[1], [2]</sup>

### 2.1. Một nút không đồng nghĩa một cụm có HA

Một container có restart policy vẫn là một tiến trình trên một host. Nếu host, ổ đĩa hoặc object store duy nhất bị lỗi, tiến trình không có nơi khác để failover. InfluxDB 3 Enterprise có thể chạy một tiến trình với `mode = "all"`, nhưng cấu hình một node không tạo redundancy. Với InfluxDB Enterprise v1, tài liệu cũng cảnh báo single-node cluster không có redundancy và không phù hợp khi production đòi hỏi HA. <sup>[3], [4]</sup>

Nếu mục tiêu chỉ là khôi phục sau sự cố, cần backup độc lập và runbook restore. Nếu mục tiêu là tiếp tục phục vụ khi host hỏng, phải thiết kế kiến trúc nhiều node hoặc dịch vụ managed phù hợp; thêm container trên cùng host không giải quyết được failure domain.

## 3. Preflight trước khi cài

### 3.1. Xác định đúng sản phẩm và phiên bản

Ghi lại tối thiểu:

- thế hệ và edition: InfluxDB 1 OSS/Enterprise, InfluxDB OSS 2.x, InfluxDB 3 Core/Enterprise;
- phiên bản cụ thể, kiến trúc CPU và hệ điều hành;
- storage engine, config file và data directory;
- API port, TLS/auth mode, service user và node ID;
- đường dẫn backup, dung lượng còn trống và lịch restore drill.

Pin package/image vào phiên bản đã kiểm thử. Tag `influxdb:2` hoặc `influxdb:3-core` có thể thay đổi theo release; production nên dùng tag patch cụ thể và nâng cấp có kế hoạch. Với InfluxDB 3 Enterprise, image `3-enterprise` là nhánh latest 3.x; tài liệu cung cấp tag patch như `3.12.3-enterprise`. <sup>[1], [5]</sup>

### 3.2. Chuẩn bị host và storage

- Dùng volume/partition riêng cho dữ liệu khi cần kiểm soát dung lượng, IOPS và backup.
- Bảo đảm filesystem có đủ chỗ cho dữ liệu, WAL, compaction/snapshot và phần tăng trưởng.
- Đồng bộ thời gian host bằng NTP; timestamp sai làm sai thứ tự sự kiện và cửa sổ retention.
- Đặt quyền sở hữu data directory đúng service account hoặc UID/GID của image.
- Giới hạn quyền đọc file cấu hình, license và secret; không commit token/password vào Compose file.
- Mở đúng API port trong firewall; chỉ bật cổng RPC/Graphite hoặc plugin khi thực sự dùng.

Các cổng mặc định thường gặp: InfluxDB 1.x/2.x dùng TCP `8086`; InfluxDB 3 Core/Enterprise dùng HTTP API `8181`. InfluxDB 1.x có thêm `8088` cho RPC backup/restore; Graphite `2003` chỉ cần khi bật input tương ứng. <sup>[6]</sup>

### 3.3. Chọn ranh giới lưu trữ

Container image có thể thay thế; data volume phải tồn tại độc lập với container. Không lưu dữ liệu duy nhất trong writable layer của container. Không mount cùng một data directory vào hai tiến trình InfluxDB cùng lúc. Trước restore, dừng tiến trình và xác nhận đúng node/data path.

## 4. Cài đặt bằng package và systemd trên Linux

### 4.1. InfluxDB 1.x OSS

Trên Ubuntu/Debian, sau khi thêm InfluxData repository và xác minh khóa package theo hướng dẫn chính thức:

```bash
sudo apt-get update
sudo apt-get install influxdb
sudo systemctl unmask influxdb.service
sudo systemctl enable influxdb.service
sudo systemctl start influxdb.service

sudo systemctl status influxdb.service
sudo journalctl --unit influxdb.service -n 100 --no-pager
```

Package tạo service `influxdb`. Config mặc định là `/etc/influxdb/influxdb.conf`; data TSM, WAL và metastore thường nằm dưới `/var/lib/influxdb/data`, `/var/lib/influxdb/wal` và `/var/lib/influxdb/meta`. Các đường dẫn có thể thay bằng `[data].dir`, `[data].wal-dir` và `[meta].dir`. <sup>[6], [7]</sup>

### 4.2. InfluxDB OSS 2.x

Package Linux cài server `influxd` và tạo unit `influxdb.service`. CLI `influx` được đóng gói riêng, nên cài thêm CLI nếu cần thao tác bằng terminal. Sau khi thêm repository và xác minh package:

```bash
sudo apt-get update
sudo apt-get install influxdb2

sudo systemctl enable influxdb
sudo systemctl start influxdb
sudo systemctl status influxdb
sudo journalctl --unit influxdb -n 100 --no-pager
```

Với package 2.10, config mặc định ở `/etc/influxdb/config.toml`; engine path ở `/var/lib/influxdb/engine`, metadata BoltDB ở `/var/lib/influxdb/influxd.bolt`, SQLite ở `/var/lib/influxdb/influxd.sqlite`, configs ở `/var/lib/influxdb/configs`. Đừng mount riêng mỗi thư mục TSM: BoltDB/SQLite/configs cũng chứa trạng thái cần cho instance. <sup>[8], [9]</sup>

### 4.3. InfluxDB 3 Core

DEB/RPM cài binary, config TOML và unit systemd. Config mặc định:

```text
/etc/influxdb3/influxdb3-core.conf

object-store = "file"
data-dir = "/var/lib/influxdb3/data"
plugin-dir = "/var/lib/influxdb3/plugins"
node-id = "primary-node"
```

Unit `influxdb3-core` được enable khi cài package nhưng chưa start để người quản trị có thể cấu hình. Sau khi kiểm tra config và quyền thư mục:

```bash
sudo systemctl start influxdb3-core
sudo systemctl status influxdb3-core
systemctl is-enabled influxdb3-core
systemctl is-active influxdb3-core
sudo journalctl --unit influxdb3-core -n 200 --no-pager
```

Để áp dụng thay đổi TOML, restart service; `influxdb3 serve` không reload cấu hình tại chỗ. DEB/RPM production unit có sandboxing; đầy đủ sandbox cần systemd 248 trở lên (ví dụ Debian 12+, RHEL 9+, Ubuntu 22.04+). Trên hệ cũ, journal có thể báo `Unknown lvalue` và service chạy thiếu một phần bảo vệ. <sup>[1], [10], [16]</sup>

### 4.4. InfluxDB 3 Enterprise

Package Enterprise dùng config `/etc/influxdb3/influxdb3-enterprise.conf`, mặc định có `object-store = "file"`, `data-dir = "/var/lib/influxdb3/data"`, `plugin-dir = "/var/lib/influxdb3/plugins"`, `node-id = "primary-node"`, `cluster-id = "primary-cluster"` và `mode = "all"`. Unit systemd được enable khi cài package nhưng chưa start để người quản trị cấu hình trước. Enterprise cần license hợp lệ trước khi server hoạt động:

```bash
sudoedit /etc/influxdb3/influxdb3-enterprise.conf
sudo systemctl start influxdb3-enterprise
sudo systemctl status influxdb3-enterprise
sudo journalctl --unit influxdb3-enterprise -n 200 --no-pager
```

Không sao chép config Core sang Enterprise mà bỏ qua `cluster-id`, `mode` và license. Khi dùng commercial license, cấu hình đường dẫn license file với quyền đọc tối thiểu cho service account; không để file license world-readable. <sup>[2], [11]</sup>

## 5. Chạy bằng Docker và Docker Compose

### 5.1. InfluxDB 1.x OSS bằng Docker

Ví dụ dưới đây dùng image patch cụ thể và mount toàn bộ data directory:

```bash
docker volume create influxdb1-data

docker run -d \
  --name influxdb1 \
  --restart unless-stopped \
  --publish 127.0.0.1:8086:8086 \
  --mount type=volume,source=influxdb1-data,target=/var/lib/influxdb \
  influxdb:1.13.2
```

Image InfluxDB 1.x chạy bằng user `influxdb` với UID/GID `1500:1500`. Nếu dùng bind mount, thư mục host phải cho UID/GID đó quyền ghi; nếu không, tiến trình có thể khởi động rồi thoát do permission denied. Cấu hình có thể được mount read-only vào `/etc/influxdb/influxdb.conf`. <sup>[12]</sup>

Không dùng cơ chế auto initialization tạo database/admin user bằng biến môi trường làm quy trình bootstrap production; tài liệu InfluxData chỉ khuyến nghị cách đó cho development/test. Với production, quản lý user, quyền, database và retention policy theo runbook bảo mật riêng. <sup>[12]</sup>

### 5.2. InfluxDB OSS 2.x bằng Docker Compose và secrets

InfluxDB 2.x cần giữ cả data path và config path. Dùng Compose secrets cho username, password và operator token ban đầu:

```yaml
services:
  influxdb2:
    image: influxdb:2.10.1
    container_name: influxdb2
    restart: unless-stopped
    ports:
      - "127.0.0.1:8086:8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME_FILE: /run/secrets/influxdb2-user
      DOCKER_INFLUXDB_INIT_PASSWORD_FILE: /run/secrets/influxdb2-password
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN_FILE: /run/secrets/influxdb2-token
      DOCKER_INFLUXDB_INIT_ORG: ops
      DOCKER_INFLUXDB_INIT_BUCKET: metrics
    secrets:
      - influxdb2-user
      - influxdb2-password
      - influxdb2-token
    volumes:
      - influxdb2-data:/var/lib/influxdb2
      - influxdb2-config:/etc/influxdb2

secrets:
  influxdb2-user:
    file: ./secrets/influxdb2-user
  influxdb2-password:
    file: ./secrets/influxdb2-password
  influxdb2-token:
    file: ./secrets/influxdb2-token

volumes:
  influxdb2-data:
  influxdb2-config:
```

Tạo trước ba file secret với quyền đọc giới hạn, sau đó:

```bash
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 100 influxdb2
```

Compose mount secrets vào `/run/secrets/...`; image đọc chúng để thực hiện setup. Secrets ngăn giá trị ban đầu bị lộ trực tiếp trong Compose environment/`docker inspect`, nhưng người có quyền truy cập filesystem container vẫn có thể đọc secret đã mount. Bảo vệ cả host, Docker daemon và quyền quản trị container. <sup>[13]</sup>

### 5.3. InfluxDB 3 Core bằng Docker Compose

InfluxDB 3 lưu dữ liệu dạng Parquet trong object storage. Với một nút đơn giản, có thể dùng filesystem object store; volume phải mount đúng `data-dir`. Tách plugin directory khỏi data directory để backup, cấp quyền và nâng cấp độc lập:

```yaml
services:
  influxdb3-core:
    image: influxdb:3.12.3-core
    container_name: influxdb3-core
    restart: unless-stopped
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
      - ./influxdb3/core/data:/var/lib/influxdb3/data
      - ./influxdb3/core/plugins:/var/lib/influxdb3/plugins
```

Trước khi chạy, tạo thư mục và cấp quyền cho UID/GID `1500:1500` của image:

```bash
mkdir -p ./influxdb3/core/data ./influxdb3/core/plugins
docker run --rm --user root \
  --volume "$PWD/influxdb3/core:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins

docker compose up -d
docker compose ps
docker compose logs --tail 200 influxdb3-core
```

Giữ nguyên `node-id` khi restart hoặc thay container dùng cùng object store. `node-id` là thành phần của storage path; đổi nó có thể khiến tiến trình nhìn vào một vùng dữ liệu khác và tưởng như database rỗng. Không chạy `docker run` và Compose cùng lúc trên một data directory. <sup>[14], [15]</sup>

### 5.4. InfluxDB 3 Enterprise bằng container

Enterprise dùng image riêng `influxdb:3-enterprise`, cần `node-id`, `cluster-id` và license hợp lệ. Ví dụ dưới đây minh họa mount commercial license read-only:

```yaml
services:
  influxdb3-enterprise:
    image: influxdb:3.12.3-enterprise
    container_name: influxdb3-enterprise
    restart: unless-stopped
    ports:
      - "127.0.0.1:8181:8181"
    environment:
      INFLUXDB3_LICENSE_FILE: /run/secrets/influxdb3-license
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --cluster-id=cluster0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - ./influxdb3/enterprise/data:/var/lib/influxdb3/data
      - ./influxdb3/enterprise/plugins:/var/lib/influxdb3/plugins
      - ./secrets/license.jwt:/run/secrets/influxdb3-license:ro
```

Chuẩn bị quyền volume theo UID/GID image `1500:1500` như Core. Nếu đang kích hoạt trial/home thay vì license thương mại, phải truyền `--license-email` và `--license-type` (hoặc biến môi trường tương ứng) để bỏ qua prompt tương tác; quy trình đó không thay thế license thương mại trong production. <sup>[2], [11]</sup>

### 5.5. Cổng và cửa sổ bootstrap token của InfluxDB 3

Core và Enterprise mặc định lắng nghe `0.0.0.0:8181` bên trong container. Publish `127.0.0.1:8181:8181` ở host giúp chỉ máy host truy cập trong giai đoạn bootstrap. Tạo operator/admin token trước khi mở cổng ra mạng; trước khi token đầu tiên tồn tại, endpoint tạo admin token có thể chấp nhận request chưa xác thực. Sau khi tạo token, bật authentication và chỉ expose qua network/firewall/TLS đã kiểm soát. <sup>[14], [15], [16]</sup>

## 6. Vận hành vòng đời tiến trình

### 6.1. Thao tác với systemd

Các thao tác thường ngày:

```bash
sudo systemctl status influxdb3-core
sudo systemctl start influxdb3-core
sudo systemctl stop influxdb3-core
sudo systemctl restart influxdb3-core
sudo systemctl enable influxdb3-core
sudo systemctl disable influxdb3-core

sudo journalctl --unit influxdb3-core -n 200 --no-pager
sudo journalctl --unit influxdb3-core -f
```

Thay tên unit theo edition/phiên bản: `influxdb`, `influxdb3-core` hoặc `influxdb3-enterprise`. `enable` cấu hình tự khởi động cùng host; `start` chỉ khởi động ngay lúc này. Khi chỉnh config, kiểm tra cú pháp và quyền file trước rồi restart. Không sửa trực tiếp unit package trong `/lib/systemd/system` hoặc `/usr/lib/systemd/system`; dùng drop-in bằng `systemctl edit <unit>` để thay đổi site-specific và giữ được khi package upgrade. <sup>[1], [2]</sup>

### 6.2. Thao tác với Docker

```bash
docker ps --filter name=influxdb
docker inspect influxdb3-core
docker logs --tail 200 influxdb3-core
docker logs --follow influxdb3-core
docker restart influxdb3-core
docker stop influxdb3-core
docker start influxdb3-core

docker compose ps
docker compose logs --tail 200 influxdb3-core
docker compose restart influxdb3-core
```

Docker logs thường lấy stdout/stderr của `influxd`/`influxdb3`. Giữ restart policy phù hợp (`unless-stopped` hoặc policy theo nền tảng), nhưng không để restart loop che mất lỗi cấu hình hoặc permission. Đọc log đầu tiên sau lần restart thất bại và kiểm tra exit code, mount, user và disk trước khi chạy lại liên tục.

### 6.3. Thay đổi cấu hình

| Thế hệ | Nguồn cấu hình thường dùng | Cách áp dụng |
| --- | --- | --- |
| 1.x package | `/etc/influxdb/influxdb.conf` | Restart `influxdb` |
| 2.x package | `/etc/influxdb/config.toml` | Restart `influxdb` |
| 3 Core package | `/etc/influxdb3/influxdb3-core.conf` | Restart `influxdb3-core` |
| 3 Enterprise package | `/etc/influxdb3/influxdb3-enterprise.conf` | Restart `influxdb3-enterprise` |
| Docker/Compose | command, environment, mounted config/secrets trong Compose | Recreate container sau khi backup config; không chỉ restart nếu image/command/mount thay đổi |

Không đổi `data-dir`, `object-store`, `node-id`, `cluster-id` hoặc engine path một cách tùy tiện. Những giá trị này xác định vùng dữ liệu mà tiến trình mở; đổi chúng có thể làm tiến trình khởi động với một kho trống hoặc không tương thích.

## 7. Health check và xác minh sau khởi động

Service ở trạng thái `active (running)` chỉ cho biết tiến trình còn chạy. Cần kiểm tra thêm API, authentication, storage và khả năng đọc/ghi.

### 7.1. Endpoint theo thế hệ

| Thế hệ | Endpoint | Kết quả cần quan sát |
| --- | --- | --- |
| InfluxDB 1.x | `GET /ping` trên `8086` | HTTP `204`; header có thể cung cấp version |
| InfluxDB 2.x | `GET /health` trên `8086` | HTTP `200` và JSON có `status: pass`; `503` báo unhealthy |
| InfluxDB 2.x | `GET /ready` trên `8086` | Readiness trong giai đoạn startup; dùng cùng health/readiness probe |
| InfluxDB 3 Core/Enterprise | `GET /api/v1/health` trên `8181` | `OK` khi service hoạt động; endpoint health mặc định yêu cầu token |

Ví dụ:

```bash
# InfluxDB 1.x
curl -i http://127.0.0.1:8086/ping

# InfluxDB 2.x
curl -sS http://127.0.0.1:8086/health
curl -sS http://127.0.0.1:8086/ready

# InfluxDB 3 Core / Enterprise
curl -sS http://127.0.0.1:8181/api/v1/health \
  --header "Authorization: Bearer $INFLUX_TOKEN"
```

InfluxDB 2.x `/health` có thể trả chi tiết check; từ 2.10 có `health-auth-mode` và `hardening-enabled` để giới hạn thông tin cho caller không có operator permission. InfluxDB 3 Core health endpoint yêu cầu authentication theo mặc định. Không tắt auth chỉ để làm health check hoạt động; cấp token phù hợp hoặc cấu hình probe qua lớp giám sát nội bộ. <sup>[17], [18], [19]</sup>

### 7.2. Xác minh ghi và đọc dữ liệu

Sau khi service healthy:

1. Xác nhận đúng version bằng `influxd version`, `influxdb3 --version`, `/ping` hoặc `/health`.
2. Kiểm tra token/authorization bằng một request read-only.
3. Ghi một điểm kiểm thử vào database/bucket riêng có retention ngắn.
4. Query lại điểm vừa ghi và kiểm tra timestamp.
5. Xác nhận Telegraf/client kết nối lại sau restart.
6. Kiểm tra log không có permission, WAL, compaction, object-store hoặc license error.

Health endpoint không chứng minh rằng mọi đường ghi, query và backup đều hoạt động. Cần một synthetic write/read test có giới hạn để kiểm tra đường đi từ API tới storage.

## 8. Dữ liệu bền vững và quyền filesystem

| Thế hệ | Thành phần phải bảo vệ | Vị trí package Linux thường gặp |
| --- | --- | --- |
| 1.x | TSM data, WAL, metastore | `/var/lib/influxdb/data`, `/var/lib/influxdb/wal`, `/var/lib/influxdb/meta` |
| 2.x | TSM engine data/WAL, BoltDB, SQLite, configs | `/var/lib/influxdb/engine`, `/var/lib/influxdb/influxd.bolt`, `/var/lib/influxdb/influxd.sqlite`, `/var/lib/influxdb/configs` |
| 3 Core | Object-store files, catalog, WAL, Parquet snapshots, plugins | `/var/lib/influxdb3/data`, `/var/lib/influxdb3/plugins` |
| 3 Enterprise | Object-store files, catalog, WAL, Parquet snapshots, plugins, license/config | `/var/lib/influxdb3/data`, `/var/lib/influxdb3/plugins`, `/etc/influxdb3` |

Với 1.x, TSM data, WAL và metastore có thể được cấu hình tách riêng; backup chỉ một thư mục sẽ không đầy đủ. Với 2.x, BoltDB chứa users/dashboards/tasks và SQLite chứa notebooks/annotations; cần bảo vệ các file metadata cùng engine data. Với 3.x, `data-dir` là filesystem object store nếu chọn `object-store=file`; khi chọn S3/Azure/GCS, dữ liệu nằm ở bucket/container và cần backup/policy của object store. <sup>[7], [9], [20]</sup>

### 8.1. Không làm mất dữ liệu khi thay container

- Giữ nguyên named volume hoặc bind mount qua mọi lần recreate.
- Không dùng `docker compose down -v` khi muốn giữ dữ liệu; `-v` xóa named volumes do Compose quản lý.
- Không mount thư mục rỗng lên data path đã chứa dữ liệu trong khi chưa kiểm tra source/target.
- Không thay `node-id` hoặc `cluster-id` khi tiếp tục dùng cùng object store.
- Không để hai container cùng mount read-write một data directory.
- Không xóa WAL, catalog, BoltDB hoặc TSM/Parquet bằng tay để “giải phóng dung lượng”.
- Với bind mount, kiểm tra ownership/permission của host path; với InfluxDB 3 images, UID/GID mặc định là `1500:1500`.

### 8.2. Dung lượng và filesystem

Theo dõi disk free, inode, IO latency, WAL growth, compaction/snapshot và tốc độ tăng dữ liệu. Đặt alert trước khi filesystem đầy; database có thể ngừng nhận write hoặc không thể hoàn tất flush khi volume hết chỗ. Không đặt WAL trên filesystem tạm thời hoặc ephemeral container layer. Dành dung lượng trống cho backup staging nếu backup được tạo trên cùng host.

## 9. Backup và restore cho một nút

Backup phải bao phủ cả dữ liệu lẫn metadata cần để mở lại instance. Trước khi chọn lệnh, xác định đúng generation, edition và storage engine; các lệnh backup giữa 1.x, 2.x và 3.x không thay thế nhau.

### 9.1. InfluxDB 1.x OSS

InfluxDB 1.x có `influxd backup` và `influxd restore`. Dùng portable format khi cần backup/restore giữa các máy hoặc hệ điều hành tương thích:

```bash
# Backup một database
influxd backup -portable -db metrics /backup/influxdb1

# Portable restore kết nối tới RPC endpoint 8088; giữ InfluxDB target đang chạy
influxd restore -portable -db metrics /backup/influxdb1
```

Đây là ví dụ minh họa; kiểm tra option của đúng bản `influxd` và backup toàn bộ metadata/database cần phục hồi. Portable backup/restore dùng RPC endpoint (mặc định cổng 8088) và cần target service đang chạy; legacy restore là quy trình khác, có thể thực hiện offline theo hướng dẫn phiên bản. Portable backup của v1 không bao gồm WAL hoặc in-memory cache; lên lịch backup sau khi write được flush hoặc theo maintenance window để đáp ứng RPO. Giữ backup ngoài data directory đang chạy và thử restore vào máy/volume cô lập trước khi xem backup là hợp lệ. <sup>[21]</sup>

### 9.2. InfluxDB OSS 2.x

Dùng CLI `influx backup` để tạo backup và `influx restore` để phục hồi. Backup phải giữ cùng với cấu hình cần thiết, thông tin organization/bucket và token phù hợp:

```bash
# Tạo backup bằng CLI đã cài riêng
influx backup /backup/influxdb2 -t "$INFLUX_TOKEN"

# Restore vào instance đích theo lựa chọn full/bucket của runbook
influx restore --full --operator-token "$RESTORE_TOKEN" /backup/influxdb2
```

Kiểm tra cú pháp bằng `influx backup --help` và `influx restore --help` theo version CLI đang cài; CLI được version hóa riêng với server. Cú pháp `--operator-token` ở ví dụ trên áp dụng cho full restore từ backup có token hashing (InfluxDB OSS 2.9.0+) và cần influx CLI 2.8.0 trở lên; backup/restore trên bản cũ có thể có yêu cầu token khác. Khi restore, tránh ghi đè nhầm bucket/organization hiện hữu. InfluxDB 2.9.0 bật token hashing mặc định; nếu nâng cấp từ 2.8.x hoặc cũ hơn, capture các plaintext token còn cần trước lần khởi động upgrade vì không thể khôi phục chuỗi token ban đầu từ hash. <sup>[22], [23]</sup>

### 9.3. InfluxDB 3 Core với filesystem object store

InfluxDB 3 Core không có lệnh backup/restore tích hợp cho quy trình manual object-store. Dữ liệu và metadata nằm dưới node prefix trong object store. Với `object-store=file`, node directory thường có:

| Thành phần | Nội dung |
| --- | --- |
| `<node-id>/_catalog_checkpoint` | Catalog checkpoint |
| `<node-id>/catalog/` | Catalog log |
| `<node-id>/wal/` | Write-ahead log |
| `<node-id>/snapshots/` | Snapshot files |
| `<node-id>/dbs/<db>/<table>/<date>/` | Parquet files |
| `<node-id>/table-snapshots/` | Table snapshots có thể được tạo lại khi restart |

Backup khi downtime hoặc tải thấp, theo thứ tự được tài liệu khuyến nghị:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Restore cần dừng server và khôi phục theo thứ tự:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Ví dụ backup cục bộ sau khi đã xác định đúng `DATA_DIR` và `NODE_ID`:

```bash
set -euo pipefail
NODE_ID="primary-node" # replace with the node-id from the active config
DATA_DIR="/var/lib/influxdb3/data"
sudo systemctl stop influxdb3-core
BACKUP_DIR="/backup/influxdb3-core-$(date +%Y%m%d-%H%M%S)"
NODE_DIR="$DATA_DIR/$NODE_ID"

sudo mkdir -p "$BACKUP_DIR"
sudo cp -a "$NODE_DIR/snapshots" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/dbs" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/wal" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/catalog" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/_catalog_checkpoint" "$BACKUP_DIR/"
sudo systemctl start influxdb3-core
```

Ví dụ này minh họa thứ tự copy; trong thực tế, khai báo biến/đường dẫn đã được kiểm tra trong runbook và chạy bằng tài khoản có quyền đọc object store. Không backup object store loại `memory`; dữ liệu của loại này không tồn tại bền vững. Restore ghi đè dữ liệu đích, vì vậy phải xác minh node ID, backup date và target path trước khi chạy. <sup>[24]</sup>

### 9.4. InfluxDB 3 Enterprise

Quy trình backup/restore Enterprise phụ thuộc storage engine:

- **Upgraded storage engine:** đây là mặc định cho cluster mới hoặc cluster đã chạy storage engine upgrade. Dùng built-in `influxdb3` CLI; lệnh phải chạy trên node có compaction (bao gồm node `mode=all`) và cần admin token/admin user.
- **Parquet engine legacy:** các cluster khởi tạo từ 3.10 trở xuống và chưa upgrade storage engine phải dùng manual object-storage procedure. Thứ tự copy Enterprise khác Core: compactor node directories, snapshots/dbs/WAL của các node, cluster catalog/checkpoint và license files.

Với Parquet engine legacy, manual restore ghi đè dữ liệu đích và cần dừng các node. Thứ tự khôi phục được tài liệu quy định là: (1) cluster catalog và checkpoint, (2) license files, (3) snapshots/dbs/WAL của tất cả node, (4) compactor node directories. Xác nhận đúng cluster ID, node IDs và object store trước khi restore. <sup>[25]</sup>

Ví dụ trên upgraded engine:

```bash
# Tạo full backup
influxdb3 create backup --name base

# Backup chạy bất đồng bộ; đợi status completed
influxdb3 status backup --name base

# Restore point-in-time từ backup
influxdb3 create restore --backup base
influxdb3 show restores
```

Backup chỉ bao gồm dữ liệu đã persist vào object storage; write còn ở memory buffer chưa được flush vào WAL có thể chưa nằm trong backup. Giữ mặc định `no_sync=false` nếu cần acknowledgement sau WAL persistence. Restore là point-in-time rollback, không phải merge cộng thêm dữ liệu. <sup>[25]</sup>

### 9.5. Tiêu chí nghiệm thu backup

- Backup nằm ngoài data directory/volume đang chạy và có bản sao độc lập.
- Có ghi version, edition, storage engine, node ID, cluster ID, timestamp và retention.
- Có checksum/manifest hoặc kiểm tra object count để phát hiện bản copy thiếu.
- Secret, license, TLS key và cấu hình cần cho restore được bảo vệ riêng.
- Đã restore thử trong môi trường cô lập, xác minh database/bucket, query và dữ liệu gần thời điểm backup.
- Ghi lại RPO/RTO thực tế; không coi job copy thành công là bằng chứng restore thành công.

## 10. Nâng cấp và rollback một nút

Một nút thường cần downtime khi thay binary/image. Quy trình chuẩn là xác minh phiên bản, backup, dừng write hoặc thông báo maintenance window, cập nhật binary/image, giữ nguyên data path, khởi động lại và kiểm tra read/write. Không nâng cấp bằng cách đổi tag image sang `latest` mà chưa đọc release notes.

### 10.1. Quy trình chung

1. Ghi version/edition/storage engine hiện tại và cấu hình đang chạy.
2. Đọc release notes và upgrade guide của đúng generation.
3. Tạo backup theo đúng phương pháp ở mục 9; kiểm tra có thể đọc backup.
4. Ghi lại image digest/package version và giữ binary/image cũ để rollback.
5. Dừng service hoặc container theo maintenance window; không để hai version cùng mở một data directory.
6. Cập nhật package hoặc image tag; không xóa volume.
7. Khởi động và theo dõi log, health endpoint, disk, WAL/compaction và license.
8. Chạy synthetic write/read, đối chiếu dữ liệu và theo dõi client reconnect.
9. Chỉ đóng maintenance window sau khi kiểm tra backup/monitoring/alert hoạt động.

### 10.2. Package/systemd

Với bản cập nhật trong cùng nhánh được hỗ trợ, cập nhật package từ repository đã pin/kiểm soát rồi restart service tương ứng. Kiểm tra version trước và sau:

```bash
influxd version
influxdb3 --version

sudo systemctl restart influxdb
sudo systemctl status influxdb
```

Chỉ dùng lệnh version phù hợp với sản phẩm đang cài. Với InfluxDB 3, có các mốc migration một chiều cần đưa vào change plan:

- **Upgrade lên 3.10:** lần khởi động đầu tiên tự nâng catalog format từ v2 lên v3; binary 3.9.x trở xuống không thể đọc catalog mới. Trước upgrade, backup catalog snapshot/log và `_catalog_checkpoint`; đây là đường rollback về 3.9.x.
- **Upgrade lên 3.12:** catalog commit feature-level mới mà binary 3.11.x không đọc được. Backup toàn bộ catalog path (snapshot và log trong `catalog/v3/`) trước khi upgrade; đây là đường rollback về 3.11.x.

Các thay đổi này áp dụng cả khi chưa dùng feature mới của release. Sau khi catalog đã commit format/feature-level mới, không rollback bằng cách chỉ đổi image về tag cũ; phải restore catalog backup tương thích và dữ liệu theo runbook. <sup>[26], [27]</sup>

### 10.3. Docker/Compose

Vì image đã pin patch version, cập nhật tag trong Compose sau khi backup rồi:

```bash
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 200 influxdb3-core
```

Giữ nguyên volume, bind mount, `node-id`, `cluster-id`, port và secrets. Không dùng `docker compose down -v` trong quy trình upgrade. Nếu bản mới không khởi động hoặc dữ liệu không đọc được, dừng container, giữ nguyên volume lỗi để điều tra, rồi thực hiện rollback theo runbook đã diễn tập; không ghi đè dữ liệu bằng bản backup cũ khi chưa xác định rõ RPO.

### 10.4. Lưu ý riêng theo thế hệ

- **InfluxDB 1.x:** kiểm tra tương thích config và data format của phiên bản đích; không chạy song song hai `influxd` trên cùng data/WAL/meta.
- **InfluxDB 2.x:** server và CLI được version hóa riêng. Từ 2.9.0, API token hashing bật mặc định; trước upgrade từ 2.8.x hoặc cũ hơn, lưu an toàn plaintext token còn cần vì token hash không thể chuyển ngược thành chuỗi token ban đầu. <sup>[22], [23]</sup>
- **InfluxDB 3 Core/Enterprise:** kiểm tra storage engine, catalog migration và release notes. Đừng thay image và object-store config cùng một lần nếu chưa có backup/rollback riêng cho từng thay đổi. Với Enterprise, license phải còn hợp lệ sau khi thay image/host. Khi nâng cấp Core lên Enterprise, phải backup data directory trước; downgrade từ Enterprise về Core không được hỗ trợ nếu không restore backup trước chuyển đổi. <sup>[27], [30]</sup>

## 11. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| systemd báo `failed` ngay khi start | Config sai cú pháp, port đã bị chiếm, permission hoặc disk đầy | Xem `systemctl status`, `journalctl`, kiểm tra config, port và filesystem |
| Container restart loop | Sai command, thiếu secret/license, volume permission hoặc process exit | Xem `docker logs`, `docker inspect`, exit code và quyền host path |
| Container chạy nhưng database rỗng | Volume mount nhầm path hoặc đổi `node-id`/`data-dir` | So sánh mounts, node ID và object-store path; dừng trước khi sửa |
| HTTP 401 ở health endpoint 3.x | Health endpoint yêu cầu token | Gửi bearer token của monitoring; không tắt authentication |
| HTTP 503 ở `/health` 2.x | Instance unhealthy hoặc startup check thất bại | Đọc JSON checks và journal; kiểm tra storage/config/dependency |
| Permission denied ở InfluxDB 3 Docker | Host path không thuộc UID/GID `1500:1500` | Sửa owner/group cho đúng thư mục data và plugins |
| Enterprise không start | License thiếu, hết hạn hoặc không đọc được | Kiểm tra license file, path, permission và cluster identity |
| Disk đầy/WAL tăng liên tục | Ingest vượt khả năng flush/compaction hoặc volume quá nhỏ | Giảm write concurrency, tăng dung lượng/IOPS và kiểm tra compaction |
| Sau upgrade không đọc được dữ liệu | Binary/storage engine/catalog không tương thích hoặc volume khác | Dừng tiến trình, giữ nguyên data path, đọc upgrade guide và restore backup tương thích |
| Sau restore thiếu dữ liệu mới | Backup không bao phủ WAL/object state mới nhất | Xác định thời điểm backup, RPO và thứ tự copy; kiểm tra manifest/object count |
| API port không truy cập từ xa | Host publish chỉ loopback hoặc firewall chặn | Kiểm tra port binding, firewall, reverse proxy và TLS sau khi bootstrap token |

Không xóa WAL, catalog, TSM hoặc Parquet để xử lý sự cố. Nếu chưa biết file nào an toàn, dừng thao tác ghi, chụp/copy volume theo quy trình và điều tra trên bản sao.

## 12. Mở rộng một nút và giới hạn vận hành

### 12.1. Mở rộng theo chiều dọc

Trước khi tăng CPU/RAM, xác định bottleneck bằng số liệu:

- CPU bão hòa trong ingest/query: xem parse, compression, query concurrency và task workload.
- RAM/cache thiếu: xem memory pressure, page cache, query fan-out và cardinality.
- Disk latency/IOPS cao: đo write latency, WAL flush, compaction/snapshot và filesystem.
- Dung lượng tăng nhanh: kiểm tra retention, downsampling/aggregation và dung lượng backup.
- Network/object-store chậm ở InfluxDB 3: xem request latency, throughput, retry và consistency của backend.

Đặt data/WAL trên storage phù hợp với workload và dành headroom cho compaction, snapshot, backup. Không chỉ tăng CPU khi bottleneck thực tế là disk hoặc object store.

### 12.2. Khi nào cần rời mô hình một nút

Chuyển sang kiến trúc nhiều node hoặc dịch vụ managed khi cần:

- chịu lỗi host/zone mà vẫn phục vụ;
- read replicas hoặc ingest/query workload tách biệt;
- mở rộng ngang khi một máy không đáp ứng throughput;
- bảo trì/nâng cấp không downtime;
- RPO/RTO thấp hơn khả năng backup/restore của một nút.

InfluxDB 3 Core là lựa chọn một nút. InfluxDB 3 Enterprise có thể chạy một nút với `mode=all`; khi mở rộng thành cluster, cần shared object store như S3/MinIO, Azure Blob hoặc GCS. Object store `file` chỉ hỗ trợ một node; không chia sẻ cùng `data-dir` giữa nhiều node, kể cả qua network filesystem. InfluxDB Enterprise v1 single-node không cung cấp redundancy. Một máy chạy nhiều container InfluxDB độc lập không tự trở thành cluster có replication hoặc failover. <sup>[3], [28], [29]</sup>

### 12.3. Checklist bàn giao một nút

- [ ] Ghi rõ product, edition, version, image digest/package version và storage engine.
- [ ] Ghi config path, data path, WAL/meta/object-store path, plugin path và node/cluster ID.
- [ ] Xác nhận service/container tự khởi động sau reboot.
- [ ] Xác nhận đúng user/UID/GID và quyền filesystem.
- [ ] Giới hạn port exposure; TLS/auth đã bật trước khi cho client ngoài host truy cập.
- [ ] Health/readiness endpoint và synthetic write/read test hoạt động.
- [ ] Log được thu thập; alert disk, WAL, process restart, health và data freshness có người nhận.
- [ ] Backup độc lập, checksum/manifest được kiểm tra và restore drill đã thành công.
- [ ] Có quy trình upgrade/rollback theo generation và image/package version.
- [ ] RPO/RTO và giới hạn single-node được chấp thuận rõ ràng.

### Tài liệu tham khảo chính thức

1. [Install InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/install/): package, systemd sandbox, Docker image và version pinning.
2. [Install InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/install/): DEB/RPM, config TOML, systemd unit và license requirement.
3. [Install InfluxDB Enterprise v1 on a single server](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/single-server/): giới hạn redundancy/scalability của single-node Enterprise v1.
4. [Install InfluxDB Enterprise v1 meta nodes](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/meta_node_installation/): single meta node và topology Enterprise v1.
5. [InfluxDB Docker image tags](https://hub.docker.com/_/influxdb/tags): các tag image và patch release.
6. [Install InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/introduction/install/): package, service, ports và NTP.
7. [Configure InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/config/): data, WAL, meta và cấu hình service.
8. [Install InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/install/): package Linux và systemd service.
9. [InfluxDB OSS v2 file system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine, BoltDB, SQLite và config paths.
10. [Install InfluxDB 3 Core — Linux DEB/RPM](https://docs.influxdata.com/influxdb3/core/install/): config path và service unit `influxdb3-core`.
11. [Manage your InfluxDB 3 Enterprise license](https://docs.influxdata.com/influxdb3/enterprise/admin/license/): license file, environment variables và activation.
12. [Install and run InfluxDB using Docker — v1](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/): persistent volume, UID/GID và initialization.
13. [Install InfluxDB using Docker Compose — v2](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/): secrets, persistent volumes và setup.
14. [Set up InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/setup/): object store, node ID, Docker Compose và token bootstrap.
15. [Set up InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/get-started/setup/): Docker, persistent storage và licensing.
16. [InfluxDB 3 Core security](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox và filesystem permissions.
17. [InfluxDB OSS v2 health endpoint](https://docs.influxdata.com/influxdb/v2/api/health/): health/readiness response.
18. [InfluxDB OSS v2 configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): health-auth-mode, hardening và startup checks.
19. [InfluxDB 3 Core server information](https://docs.influxdata.com/influxdb3/core/api/server-information/): health endpoint và authentication.
20. [InfluxDB OSS v1 file system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): TSM, WAL và metastore paths.
21. [InfluxDB 1.x backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable/legacy formats và `influxd` CLI.
22. [Back up data in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): `influx backup` và token requirements.
23. [Restore data in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): full restore và `--operator-token`.
24. [Back up and restore InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual object-store backup/restore order.
25. [Back up and restore InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): upgraded engine CLI và Parquet legacy procedure.
26. [Upgrade InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/admin/upgrade/): catalog migration và rollback constraints.
27. [Upgrade InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): version compatibility, catalog migration và upgrade procedure.
28. [Create a multi-node InfluxDB 3 Enterprise cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/): shared object store, node modes và HA topology.
29. [Configure InfluxDB 3 Enterprise cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/): single-node `mode=all` và node roles.
30. [Upgrade from InfluxDB 3 Core to Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-from-core/): data directory, cluster ID, license và downgrade limitation.

**Ghi nhớ:** Một nút vận hành ổn định khi tiến trình, cấu hình, data path, secret, health check và backup đều có chủ sở hữu rõ ràng. Package/systemd và Docker/Compose khác cách quản lý vòng đời, nhưng cùng cần storage bền vững, quyền đúng và backup/restore đã thử. Khi cần HA hoặc mở rộng ngang, hãy chuyển sang kiến trúc cluster được hỗ trợ thay vì nhân bản container trên cùng host.
