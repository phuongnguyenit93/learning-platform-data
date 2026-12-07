# Khởi tạo InfluxDB 1.x, InfluxDB 2.x và InfluxDB 3 theo nhánh riêng

> **Chương:** Cài đặt và công cụ  
> **Phạm vi:** Thực hành cài đặt, bootstrap, ghi và truy vấn thử InfluxDB cho metrics, cảm biến và sự kiện. Nội dung phân nhánh rõ InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core để không dùng nhầm lệnh, API, cấu hình xác thực hoặc định dạng truy vấn.  
> **Mốc tham chiếu:** Tháng 12/2026. Các lệnh dựa trên Docker images và tài liệu chính thức tương ứng từng dòng. Tag Docker, tùy chọn CLI, quota và cơ chế bảo mật có thể thay đổi ở các bản phát hành sau; kiểm tra tài liệu và `--help` của **đúng phiên bản đang chạy**.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Nhận biết ba **thế hệ engine và ba quy trình khởi tạo**: v1 dùng database/retention policy; v2 dùng organization/bucket/token; v3 Core dùng database, token và SQL.
2. Khởi động từng nhánh bằng **Docker với volume bền vững** và cổng host không xung đột; xác minh container đang chạy và tự phân biệt host port với container port.
3. Thực hành tạo không gian lưu trữ, ghi một point **line protocol**, rồi truy vấn đúng bằng **InfluxQL (v1)**, **Flux (v2)** và **SQL hoặc InfluxQL (v3)**.
4. Kết nối Telegraf vào đúng API/đích, phân biệt `outputs.influxdb`, `outputs.influxdb_v2` và `outputs.influxdb_v3`.
5. Tránh lỗi phổ biến khi thiết lập token, bootstrap trên volume cũ, không khớp precision timestamp, thiếu quyền ghi volume, nhầm bucket với database hoặc truy vấn Flux trên v3.
6. Biết các bước cần thêm trước khi chuyển lab thành môi trường vận hành thật: TLS, phân quyền, backup/restore, retention, theo dõi ingest/query và khả năng phục hồi.

**Điều cần nhớ:** “InfluxDB” không phải một câu lệnh cài đặt duy nhất. **Không khởi tạo dữ liệu v1/v2 bằng cơ chế v3 và không dùng chung thư mục dữ liệu giữa các engine.**

## 2. Chọn đúng nhánh trước khi thao tác

| Nội dung | **InfluxDB OSS 1.x** | **InfluxDB OSS 2.x** | **InfluxDB 3 Core** |
|---|---|---|---|
| Engine | TSM | TSM | Arrow/DataFusion/Parquet, object store |
| Docker image ví dụ | `influxdb:1.13.2` | `influxdb:2` (major tag; khóa bản đã kiểm thử khi triển khai) | `influxdb:3-core` (image dòng Core) |
| Process server | `influxd` | `influxd` | `influxdb3 serve` |
| CLI tương ứng | `influx` v1 | `influx` v2 | `influxdb3` |
| Mặc định HTTP bên trong container | `8086` | `8086` | `8181` |
| Đối tượng tạo ban đầu | `database` và `retention policy` | `organization`, `bucket`, `API token` | `admin token`, `database` |
| Truy vấn thực hành | **InfluxQL** | **Flux**; InfluxQL qua v1 compatibility + DBRP | **SQL** và InfluxQL; **không hỗ trợ Flux** |
| API ghi tiêu biểu | `POST /write?db=...` | `POST /api/v2/write?org=...&bucket=...` | `POST /api/v3/write_lp?db=...` trên Core/Enterprise; có API ghi tương thích v1/v2 |
| Xác thực | v1 user/password, có thể tắt ở lab | API token; setup user/org/bucket | Token; Core có operator/admin token |
| Cấu trúc dữ liệu | database → retention policy → measurement | organization → bucket → measurement | database → table (measurement line protocol) |
| CLI quản trị retention | `CREATE RETENTION POLICY` | bucket retention | `influxdb3 create database --retention-period ...` |

Các ví dụ phía dưới chỉ cài **OSS 1.x, OSS 2.x và 3 Core** để học. **InfluxDB 1 Enterprise, InfluxDB 3 Enterprise, Cloud Serverless, Cloud Dedicated và InfluxDB 3 Cloud** có hướng dẫn cài đặt/xác thực/cluster/plan riêng; không gắn nhãn Enterprise hoặc Cloud cho container Core chỉ vì cùng engine.

### 2.1. Sơ đồ ba đường đi độc lập

~~~mermaid
flowchart TD
    A["Cần khởi tạo InfluxDB để học?"] --> V{"Xác định engine/sản phẩm"}
    V -->|InfluxDB 1.x OSS| B["Docker v1, port 18086<br/>database + retention policy"]
    V -->|InfluxDB 2.x OSS| C["Docker v2, port 28086<br/>initial user + org + bucket + token"]
    V -->|InfluxDB 3 Core| D["Docker v3, port 18181<br/>operator token + database"]
    B --> E["Write API v1 → Query InfluxQL"]
    C --> F["Write API v2 → Query Flux"]
    D --> G["Write API v3 → Query SQL/InfluxQL"]
    E --> H["Đọc lại point, kiểm tra retention và Telegraf"]
    F --> H
    G --> H
~~~

## 3. Chuẩn bị lab dùng chung

### 3.1. Yêu cầu trước khi chạy

- Docker Engine hoặc Docker Desktop với daemon đang hoạt động; có quyền tạo container, volume và publish cổng.
- Dung lượng đĩa đủ cho **ba Docker volumes tách biệt** nếu chạy cả ba.
- Máy học có terminal **Bash** (Linux, macOS, WSL2 hoặc Git Bash). Các ví dụ nhiều dòng dùng dấu `\` theo Bash. Nếu dùng Windows PowerShell, chuyển mỗi lệnh Docker thành **một dòng**, hoặc thay ký tự xuống dòng bằng backtick PowerShell; không sao chép `\` làm ký tự nối dòng PowerShell.
- `curl` để gọi API; PowerShell nên dùng `curl.exe` vì `curl` có thể được ánh xạ sang lệnh khác trong PowerShell cũ.
- Không có container trùng tên `influx1`, `influx2`, `influx3` đang tồn tại. Có thể đọc `docker ps -a` trước khi đặt tên; không xóa container/volume cũ khi chưa hiểu dữ liệu đang nằm đâu.

Các lệnh kiểm tra môi trường (không chỉnh sửa dữ liệu dự án):

~~~bash
docker version
docker info
docker ps
~~~

**Quy ước cổng của lab**:

| Nhánh | Docker host URL để mở từ trình duyệt/curl | Địa chỉ bên trong container |
|---|---|---|
| v1 | `http://127.0.0.1:18086` | `http://127.0.0.1:8086` |
| v2 | `http://127.0.0.1:28086` | `http://127.0.0.1:8086` |
| v3 Core | `http://127.0.0.1:18181` | `http://127.0.0.1:8181` |

`--publish 127.0.0.1:18086:8086` nghĩa là **cổng 18086 của máy Docker host** chuyển vào **cổng 8086 của container**. Sử dụng `127.0.0.1` ở host nhằm giữ lab chỉ truy cập từ máy cục bộ. Khi chạy Telegraf trong **một container khác**, `127.0.0.1` là localhost **của container Telegraf**, cần dùng Docker network/service name phù hợp.

### 3.2. Tách thư mục dữ liệu và đừng chọn tag `latest`

- v1 lưu dữ liệu ở `/var/lib/influxdb`, v2 ở `/var/lib/influxdb2` và cấu hình v2 thường ở `/etc/influxdb2`, còn ví dụ v3 Core dùng `/var/lib/influxdb3/data`.
- **Ba volumes khác nhau** là bắt buộc về mặt thực hành: không copy file dữ liệu v1 sang thư mục lưu v3 để “nâng cấp”.
- v1 minh họa tag cụ thể `1.13.2`, v2 minh họa major tag `2` và v3 dùng dòng `3-core`. Để tái lập production/staging, cố định **release tag/digest đã xác minh**, không dựa vào `latest` hoặc giả định tag major không đổi nội dung.
- Đừng biến mật khẩu/token minh họa thành bí mật sản xuất. Câu lệnh `docker run -e ...` có thể khiến biến môi trường xuất hiện trong metadata container; production nên dùng secret files/secret manager và tài liệu chính thức.

## 4. NHÁNH 1 — Khởi tạo InfluxDB OSS 1.x

> **Phiên bản minh họa:** InfluxDB 1 OSS image `influxdb:1.13.2`. Mục này dùng **auth tắt và port loopback** nhằm minh họa giao thức v1 trên một máy lab. Khi triển khai mạng thật, phải kích hoạt xác thực, giới hạn truy cập và mã hóa kết nối.

### 4.1. Khởi động một node v1 với Docker volume

~~~bash
docker run --detach \
  --name influx1 \
  --publish 127.0.0.1:18086:8086 \
  --mount type=volume,source=influx1-data,target=/var/lib/influxdb \
  influxdb:1.13.2

docker logs influx1
docker exec influx1 influxd version
~~~

**Ý nghĩa:** Container chạy `influxd`; dữ liệu được giữ trong volume `influx1-data` kể cả khi container được tạo lại theo quy trình phù hợp. Cổng HTTP **bên trong container** vẫn là `8086`.

Kiểm tra API từ máy host:

~~~bash
curl --get 'http://127.0.0.1:18086/query' \
  --data-urlencode 'q=SHOW DATABASES'
~~~

Kết quả dự kiến là JSON chứa danh sách database, ít nhất có database hệ thống `_internal` nếu nó được tạo trong cấu hình mặc định. Đừng dựa vào `_internal` như dấu hiệu duy nhất: kết quả HTTP thành công và `docker logs` mới xác nhận dịch vụ đang hoạt động.

### 4.2. Tạo database và retention policy

~~~bash
docker exec influx1 influx -execute 'CREATE DATABASE lab_v1'

docker exec influx1 influx -execute \
  'CREATE RETENTION POLICY "lab_7d" ON "lab_v1" DURATION 7d REPLICATION 1 DEFAULT'

docker exec influx1 influx -execute \
  'SHOW RETENTION POLICIES ON "lab_v1"'
~~~

InfluxDB 1.x tổ chức dữ liệu theo **database + retention policy (RP)**. `lab_7d` là một RP giữ dữ liệu trong **7 ngày** (theo cơ chế retention của server); `REPLICATION 1` áp dụng cho node lab. Trong câu lệnh query v1, không truyền một “bucket” của v2 vì đây là hai mô hình khác nhau.

Nếu container đã dùng volume cũ và database/RP tồn tại, câu lệnh `CREATE` có thể báo trùng; hãy kiểm tra `SHOW DATABASES` và RP hiện hữu trước khi thao tác thêm.

### 4.3. Ghi một point bằng API v1

~~~bash
curl --include --request POST \
  'http://127.0.0.1:18086/write?db=lab_v1&precision=ns' \
  --data-binary \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true'
~~~

Line protocol trên có measurement `factory_sensor`, tags `site=hcm` và `device=s17`, fields là nhiệt độ (float), độ ẩm (float), trạng thái online (boolean). **Không có timestamp cuối dòng**, vì vậy server gắn thời điểm hiện tại lúc ghi; cách này hữu ích cho smoke test, nhưng dữ liệu cảm biến đến trễ cần giữ **event timestamp thật** theo precision đã chỉ định.

**Kết quả mong đợi:** HTTP `204 No Content` khi ghi thành công. Nếu thấy `400`, kiểm tra cú pháp line protocol, kiểu field và precision; nếu `404`, kiểm tra tên database/cổng.

### 4.4. Đọc lại bằng InfluxQL

~~~bash
curl --get 'http://127.0.0.1:18086/query' \
  --data-urlencode 'db=lab_v1' \
  --data-urlencode 'q=SELECT "temperature_c", "humidity_pct", "online" FROM "factory_sensor" WHERE time >= now() - 1h ORDER BY time DESC LIMIT 5'
~~~

~~~sql
-- Cú pháp InfluxQL v1, chạy trong database lab_v1
SELECT MEAN("temperature_c") AS "avg_temp"
FROM "factory_sensor"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m);
~~~

**Xác minh:** Query trả point có `temperature_c=28.6`, `humidity_pct=61.5` và `online=true`. Một điểm duy nhất là đủ cho kiểm tra luồng ghi/đọc, chưa chứng minh ingest throughput hay retention production.

### 4.5. Khác biệt bảo mật v1

InfluxDB 1.x hỗ trợ xác thực bằng **username/password**; image v1 có các biến khởi tạo trên một data directory trống như:

~~~text
INFLUXDB_HTTP_AUTH_ENABLED=true
INFLUXDB_DB=lab_v1
INFLUXDB_ADMIN_USER=<ADMIN_USERNAME>
INFLUXDB_ADMIN_PASSWORD=<SECRET_PASSWORD>
~~~

Đây là **biến môi trường khởi tạo**, không phải đoạn lệnh đặt vào container lab đang hoạt động. Cần cấu hình trên **lần bootstrap đầu của volume mới** và cập nhật client/Telegraf bằng tài khoản phù hợp. Không bật `auth-enabled` khi chưa chắc có quản trị viên hợp lệ; nếu cần thay đổi cơ chế auth của hệ thống đang dùng, thử trong môi trường cô lập trước.

## 5. NHÁNH 2 — Khởi tạo InfluxDB OSS 2.x

> **Phiên bản minh họa:** Docker image `influxdb:2` (cố định bản/digest trong triển khai thật). v2 không khởi tạo kiểu “tạo database là xong”. Bước setup tạo **user quản trị, organization, bucket và API token**.

### 5.1. Chuẩn bị mật khẩu và operator token cho lab

Trong terminal Bash, nhập hai giá trị bí mật phù hợp chính sách password/token. Các ví dụ chỉ dùng biến môi trường **trong phiên lab**, không in giá trị ra log:

~~~bash
read -r -s -p 'v2 initial admin password: ' INFLUX2_PASSWORD
printf '\n'
read -r -s -p 'v2 initial operator token: ' INFLUX2_TOKEN
printf '\n'
export INFLUX2_PASSWORD INFLUX2_TOKEN
~~~

**Cảnh báo thực tế:** Docker lưu biến môi trường khởi tạo trong cấu hình container; cách truyền `--env` là tiện cho **lab**, không phải cách triển khai bảo mật nhất cho production. Nếu cần dùng file secrets, làm theo hướng dẫn [Docker Compose của InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).

### 5.2. Tạo container và tự động bootstrap v2

~~~bash
docker run --detach \
  --name influx2 \
  --publish 127.0.0.1:28086:8086 \
  --mount type=volume,source=influx2-data,target=/var/lib/influxdb2 \
  --mount type=volume,source=influx2-config,target=/etc/influxdb2 \
  --env DOCKER_INFLUXDB_INIT_MODE=setup \
  --env DOCKER_INFLUXDB_INIT_USERNAME=admin_lab \
  --env "DOCKER_INFLUXDB_INIT_PASSWORD=$INFLUX2_PASSWORD" \
  --env DOCKER_INFLUXDB_INIT_ORG=plant_lab \
  --env DOCKER_INFLUXDB_INIT_BUCKET=sensor_lab \
  --env "DOCKER_INFLUXDB_INIT_ADMIN_TOKEN=$INFLUX2_TOKEN" \
  influxdb:2

docker logs influx2
docker exec influx2 influxd version
curl 'http://127.0.0.1:28086/health'
~~~

Nếu setup hoàn tất, UI/API v2 hiện ở `http://127.0.0.1:28086`. Dùng tài khoản `admin_lab` và mật khẩu đã nhập để đăng nhập UI. Docker environment init thường chỉ chạy **khi volume dữ liệu chưa được thiết lập**; không kỳ vọng đổi `DOCKER_INFLUXDB_INIT_BUCKET` ở lần chạy lại sẽ tự tạo bucket mới hoặc thay organization đã có.

**Retention:** `sensor_lab` chỉ là **tên** bucket, không nói dữ liệu được giữ 7 hay 30 ngày. Hãy xem và đặt chính sách retention trong giao diện `Load Data → Buckets` hoặc qua `influx bucket` API/CLI phù hợp; đừng dùng hậu tố `_7d` để suy ra retention đã được cấu hình.

### 5.3. Ghi dữ liệu bằng API v2 và token

~~~bash
curl --include --request POST \
  'http://127.0.0.1:28086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX2_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true'
~~~

**Kết quả:** HTTP `204` nếu thành công. Token cần quyền **write** vào bucket; người mới không nhất thiết phải dùng operator token trong ứng dụng. Đối với hệ thống thật, tạo token scope tối thiểu phục vụ ingest, tránh đưa operator token vào Telegraf.

### 5.4. Truy vấn bằng Flux, không dùng SQL v3

~~~bash
curl --request POST \
  'http://127.0.0.1:28086/api/v2/query?org=plant_lab' \
  --header "Authorization: Token $INFLUX2_TOKEN" \
  --header 'Accept: application/csv' \
  --header 'Content-Type: application/vnd.flux' \
  --data-binary '
from(bucket: "sensor_lab")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )'
~~~

Kết quả thường ở dạng **Flux annotated CSV**, với các cột như `_time`, `_measurement`, `_field`, `_value` và các tags. `_field` là tên field key; `_value` là field value. Một point có nhiều fields được biểu diễn thành nhiều hàng ở kết quả dạng long format của Flux.

CLI v2 cũng có thể dùng để kiểm tra từ container:

~~~bash
docker exec influx2 influx version
docker exec influx2 influx config ls
~~~

Nếu chạy `influx query` từ máy host, phải chỉ định URL `http://127.0.0.1:28086`, organization và token của v2; đừng tự hiểu CLI `influx` v1 là CLI `influx` v2 chỉ vì trùng tên executable.

### 5.5. Cách tư duy dành riêng cho v2

- **Organization** xác định phạm vi tổ chức/quyền, **bucket** chứa dữ liệu có retention, **API token** cấp quyền truy cập.
- Cổng container `8086` vẫn như v1, nhưng API truy vấn chính là `/api/v2/query` với Flux; API ghi v2 có `org` và `bucket`.
- InfluxQL tương thích trên v2 **không tự động có sẵn DBRP mapping**. Nếu app v1 muốn dùng `/query?db=...` trên v2, cần cấu hình database/retention-policy mapping sang bucket, token và hành vi query phù hợp.
- Kiểm tra Flux tasks, checks và alerting nếu dùng v2 cho vận hành; những thành phần này không tự di chuyển nguyên trạng sang v3.

## 6. NHÁNH 3 — Khởi tạo InfluxDB 3 Core

> **Sản phẩm cụ thể:** InfluxDB **3 Core** tự quản lý. Đây là engine và CLI **khác** v1/v2. InfluxDB 3 Enterprise và các gói Cloud có khả năng và workflow khác; ví dụ phía dưới **không áp dụng nguyên xi** cho chúng. Core dùng SQL/InfluxQL, không hỗ trợ truy vấn Flux chính thức.

### 6.1. Chuẩn bị Docker volume với quyền ghi

InfluxDB 3 Core image hiện hành chạy server dưới tài khoản không phải root. Trên một số Docker environments, volume được tạo mới có thể thiếu quyền ghi. Ví dụ sau tạo volume riêng và cấp quyền thư mục cho UID/GID `1500:1500` (theo hướng dẫn image hiện hành):

~~~bash
docker volume create influx3-data

# Chỉ chuẩn bị quyền trên volume của lab v3, không đụng volume v1/v2.
docker run --rm --user root \
  --mount type=volume,source=influx3-data,target=/var/lib/influxdb3/data \
  --entrypoint chown \
  influxdb:3-core 1500:1500 /var/lib/influxdb3/data
~~~

Nếu dùng bind mount đến thư mục host Linux thay cho volume, thư mục host cũng phải được cấp quyền phù hợp. Trên Windows Docker Desktop, cách quản lý quyền có thể khác; theo dõi `docker logs` để phát hiện `Permission denied`.

### 6.2. Chạy server InfluxDB 3 Core

~~~bash
docker run --detach \
  --name influx3 \
  --publish 127.0.0.1:18181:8181 \
  --mount type=volume,source=influx3-data,target=/var/lib/influxdb3/data \
  influxdb:3-core influxdb3 serve \
  --node-id lab-node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data

docker logs influx3
docker exec influx3 influxdb3 --version
~~~

Ở đây:

- **Host port** `18181` là cổng bạn gọi từ máy Docker host; API thật trong container nghe `8181`.
- `--node-id lab-node0` xác định node trong cấu trúc lưu; **giữ ổn định node ID** khi restart cùng data volume.
- `--object-store file --data-dir ...` dùng filesystem của volume cho lab. Production có thể dùng object storage như S3/Azure/GCS và thiết kế backup/HA riêng.
- **Không dùng memory object store** nếu cần lưu dữ liệu qua restart.

### 6.3. Tạo operator token **trước khi mở mạng**

InfluxDB 3 Core bật token authorization. Lần đầu, endpoint tạo **operator token** có thể được gọi khi chưa có token nào; vì vậy container lab phải tiếp tục **chỉ publish trên loopback** cho đến khi hoàn tất. Gọi CLI **bên trong container**:

~~~bash
docker exec influx3 influxdb3 create token --admin
~~~

Lệnh trả **token chỉ hiển thị khi tạo**. Sao chép vào secret manager và đặt biến cho phiên Bash lab (nhập kín, không dán token vào Markdown/Git):

~~~bash
read -r -s -p 'v3 operator token: ' INFLUX3_TOKEN
printf '\n'
export INFLUX3_TOKEN
~~~

Để CLI trong `docker exec` thấy token, truyền biến môi trường tường minh:

~~~bash
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 create database --retention-period 7d sensor_lab
~~~

**Mức quyền:** Core admin token có quyền rất rộng. Khi triển khai mạng công ty, không đưa admin token vào dashboard công khai; dùng HTTPS, secret manager, reverse proxy và chiến lược kiểm soát truy cập theo khả năng edition. V3 Enterprise có thêm loại token/role chuyên biệt; không mặc định Core có cùng phân quyền.

**Retention Core:** Cờ `--retention-period 7d` đặt thời gian giữ khi **tạo database**. Trong Core, retention của database là thuộc tính không sửa trực tiếp được sau tạo; muốn đổi cần tạo database khác và chuyển dữ liệu. Nếu bỏ cờ, mặc định data không tự hết hạn theo retention.

### 6.4. Ghi một point với CLI v3

~~~bash
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 write --database sensor_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true'
~~~

Lệnh `influxdb3 write` sử dụng line protocol; measurement `factory_sensor` trở thành **table** trong database `sensor_lab`. Không gắn timestamp để server ghi time hiện tại phục vụ smoke test. Trên dữ liệu cảm biến thật, cần gửi timestamp **event time** đúng đơn vị/precision; đừng thay timestamp gốc bằng thời gian đến server khi đồng bộ lại dữ liệu offline.

### 6.5. Truy vấn bằng SQL (và tùy chọn InfluxQL)

~~~bash
# SQL là lựa chọn mặc định của influxdb3 query.
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 query --database sensor_lab \
  "SELECT time, site, device, temperature_c, humidity_pct, online
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"
~~~

~~~bash
# InfluxQL cũng được hỗ trợ trên InfluxDB 3.
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 query --database sensor_lab \
  --language influxql \
  'SELECT MEAN("temperature_c") FROM "factory_sensor" WHERE time >= now() - 1h'
~~~

**Kết quả mong đợi:** SQL đọc được point có `temperature_c=28.6`, `humidity_pct=61.5` và `online=true`; InfluxQL trả mean `28.6` trong khoảng thời gian vừa ghi.

**Giới hạn quan trọng của Core:** Retention dài **không** đồng nghĩa truy vấn toàn bộ lịch sử dài trong một query. Tài liệu Core mô tả giới hạn phạm vi truy vấn **xấp xỉ 72 giờ** theo giới hạn file/query mặc định, kể cả truy vấn một giai đoạn cũ. Để làm báo cáo lịch sử nhiều tháng, đánh giá Enterprise hoặc giải pháp rollup/kiến trúc phù hợp; không nhầm với “Core chỉ lưu 72 giờ”.

### 6.6. Tương thích API ghi khác với hỗ trợ query Flux

Core hỗ trợ các **write compatibility endpoints** cho client v1/v2, nhưng mô hình chính là **database và SQL/InfluxQL**. Nếu Telegraf v2 dùng `outputs.influxdb_v2` để ghi vào Core:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:18181"]
  organization = ""
  bucket = "sensor_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Ở **Core compatibility v2** trong cấu hình trên, `bucket` ánh xạ tên database v3 và `organization` để chuỗi rỗng. Đó **không** phải cấu hình chuẩn của InfluxDB OSS 2.x hoặc mọi Cloud product. Đừng kỳ vọng API `/api/v2/query` với Flux chạy trên Core chỉ vì `/api/v2/write` có thể nhận dữ liệu.

## 7. So sánh ba kết quả sau bootstrap

| Nhiệm vụ | **v1 OSS** | **v2 OSS** | **v3 Core** |
|---|---|---|---|
| Lấy version | `docker exec influx1 influxd version` | `docker exec influx2 influxd version` | `docker exec influx3 influxdb3 --version` |
| Đích lưu trữ vừa tạo | `lab_v1` + RP `lab_7d` | org `plant_lab` + bucket `sensor_lab` | database `sensor_lab` retention 7d |
| Ghi từ máy host | `/write?db=lab_v1` port `18086` | `/api/v2/write` port `28086` | native `/api/v3/write_lp` port `18181` hoặc CLI |
| Đọc lại | InfluxQL | Flux | SQL/InfluxQL |
| Xác thực | user/password nếu bật | `Authorization: Token ...` | Core admin/operator token dạng Bearer cho HTTP API |
| UI mặc định | Không có UI quản trị tích hợp như v2 | UI web trên cổng 8086 | CLI/API; Explorer riêng khi được cài |
| Dữ liệu Docker | volume `influx1-data` | `influx2-data` + `influx2-config` | `influx3-data` |
| Telegraf output chính | `outputs.influxdb` | `outputs.influxdb_v2` | `outputs.influxdb_v3` (Telegraf hỗ trợ native v3) |

**Chú ý giao diện:** InfluxDB 1 thường đi với Chronograf hoặc Grafana; InfluxDB 2 có UI quản trị/bucket/task/checks tích hợp; InfluxDB 3 Core không được hiểu là “có UI web v2 ở cổng 18181”. InfluxDB 3 Explorer là công cụ riêng.

### 7.1. Cùng line protocol, khác ngữ cảnh

Một bản ghi:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true 1735689600000000000
~~~

Trong cả ba nhánh, phần **measurement, tags, fields, timestamp** có cùng ý tưởng. Số `1735689600000000000` biểu diễn **2025-01-01T00:00:00Z** nếu API nhận precision `ns`. Tuy nhiên:

- v1 gửi đến **database + RP**;
- v2 gửi đến **organization + bucket**;
- v3 gửi đến **database/table**, dùng native `/api/v3/write_lp` hay API tương thích theo yêu cầu của từng sản phẩm.

Field `temperature_c=28.6` là float; `online=true` là boolean. Nếu gửi `online="true"`, nó thành string và có thể gây schema conflict nếu field đã mang kiểu boolean. Tags `site`/`device` phù hợp để lọc theo nhà máy/thiết bị; timestamp phải là **thời điểm đo** khi ghi dữ liệu quá khứ.

## 8. Kết nối Telegraf đúng từng nhánh

Telegraf thu metrics/sensor bằng **input plugins** rồi gửi đến InfluxDB bằng **output plugins**. Ví dụ sau chỉ là **ba lựa chọn đầu ra riêng**; mỗi agent lab có thể dùng **một** output tùy server cần kết nối.

Input dùng chung nếu Telegraf chạy trên host và muốn đo CPU tổng:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
~~~

### 8.1. Telegraf → InfluxDB v1 OSS

~~~toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:18086"]
  database = "lab_v1"
  skip_database_creation = true
~~~

Ví dụ v1 của lab đang **không bật auth**. Khi đã bật auth v1, cung cấp `username`/`password` có quyền ghi, không dùng token v2/v3 thay thế. `skip_database_creation = true` hợp lý vì ta đã tạo database rõ trong bước bootstrap.

### 8.2. Telegraf → InfluxDB v2 OSS

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:28086"]
  organization = "plant_lab"
  bucket = "sensor_lab"
  token = "${INFLUX2_TOKEN}"
~~~

V2 dùng organization, bucket và API token. Đưa token vào environment của **process Telegraf** và dùng interpolation `${INFLUX2_TOKEN}` thay cho dán token thật trong TOML.

### 8.3. Telegraf → InfluxDB 3 Core native API

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:18181"]
  database = "sensor_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Plugin `outputs.influxdb_v3` yêu cầu **Telegraf 1.38 trở lên** theo tài liệu InfluxData; plugin dùng native `/api/v3/write_lp`. Nếu Telegraf đời cũ, có thể dùng `outputs.influxdb_v2` qua compatibility API như mục 6.6. Khi dùng Cloud Serverless, kiểm tra API của Cloud Serverless trước khi chọn plugin vì **Cloud Serverless không nhận native v3 write API như Core**.

Để chạy Telegraf:

~~~bash
telegraf --config ./telegraf.conf
~~~

`telegraf --test --config ./telegraf.conf` hữu ích để kiểm tra input/processor, nhưng với **service inputs** có thể không có mẫu trong chế độ test. Cần query lại InfluxDB và quan sát lỗi `docker logs`/Telegraf logs để xác nhận output thật sự ghi thành công.

**Container networking:** Nếu Telegraf chạy trong một Docker container khác, đổi `urls` sang tên service/container và **cổng nội bộ** trên cùng Docker network. Không dùng `http://127.0.0.1:18086` ở trong container Telegraf vì đó là chính container Telegraf.

## 9. Không nhầm bootstrap với migration

**Khởi tạo mới** là tạo môi trường trống và điểm test. **Migration** là di chuyển dữ liệu và phần ứng dụng phụ thuộc engine cũ. Ba loại di chuyển cần đặc biệt chú ý:

| Di chuyển | Những gì phải kiểm kê | Điều không được giả định |
|---|---|---|
| InfluxDB 1 → 2 | Database/RP → bucket/DBRP mapping, InfluxQL, user credentials → token, dashboard/Kapacitor | Copy trực tiếp volume TSM v1 sang v2 mà không có quy trình nâng cấp; token v2 hoạt động như user/password |
| InfluxDB 2 → 3 | Flux queries/tasks, bucket → database, token, Telegraf outputs, dashboards, alerting, retention | Flux tasks sẽ chạy nguyên vẹn trên v3; `/api/v2/write` tương thích đồng nghĩa `/api/v2/query` tương thích |
| InfluxDB 1 → 3 | InfluxQL khác biệt, dữ liệu TSM sang engine Parquet, retention, writer clients, HA/backup | Đổi image từ v1 sang v3 trên **cùng data volume** là nâng cấp hợp lệ |

Với migration có backfill, gửi **epoch timestamp đúng precision**, dùng đối soát theo `count/min/max/avg` và mốc thời gian, kiểm tra khác biệt point trùng (TSM so với v3). Thử trên dữ liệu mẫu; có lộ trình rollback; giữ backup cả metadata/token cần thiết của nguồn.

## 10. Vận hành bền vững sau lần cài đầu

### 10.1. Persistence và sao lưu

- `docker stop` hoặc `docker rm` container **không tự xóa named volume**; nhưng việc xóa volume, đổi tên volume hoặc dùng `docker run --rm` với **dữ liệu không mount ra ngoài** có thể làm mất dữ liệu.
- **Volume tồn tại không đồng nghĩa backup đã tồn tại**. Xây dựng quy trình backup nhất quán với phiên bản, kiểm tra restore trên môi trường độc lập và lưu cả cấu hình, users/tokens, policies/buckets/databases khi cần.
- V1/v2 sử dụng công cụ backup/restore theo TSM và metadata riêng; v3 dùng object storage/WAL/catalog với quy trình backup/restore khác. Không restore một bản v1 vào engine v3 bằng cách chép file filesystem.
- **Không dùng chung một data directory** cho nhiều container/engine đang chạy; rủi ro khóa/ghi đồng thời, catalog hỏng và mất dữ liệu.
- Khi tái tạo v3 với cùng data volume, giữ `--node-id` phù hợp; khi dùng object store từ xa, thiết kế access/credential/namespace rõ ràng.

### 10.2. Security mặc định theo nhánh

| Rủi ro | Cách xử lý |
|---|---|
| v1 lab không bật xác thực | Chỉ dùng cổng loopback/cô lập; bật user/password, TLS và quyền tối thiểu khi dùng mạng thật |
| v2 operator token dùng cho mọi ứng dụng | Tạo token theo bucket/quyền phù hợp, xoay vòng và bảo quản kín |
| v3 Core chưa có operator token nhưng cổng mở trên mạng | Tạo token **trước khi publish ra mạng**, dùng firewall/bind loopback hoặc preconfigured admin token |
| Mật khẩu/token xuất hiện trong repo, config công khai hoặc logs | Dùng secret manager/secret files, giảm quyền, không ghi token trong ví dụ được commit |
| HTTP plaintext vượt mạng tin cậy | Dùng HTTPS/reverse proxy phù hợp edition; kiểm tra định danh server và cấu hình TLS |
| Tài khoản InfluxDB có quyền thao tác dữ liệu production | Tách role/credential cho ingest, read-only dashboard, admin ở những sản phẩm hỗ trợ |

### 10.3. Theo dõi hệ thống

- **Ingest:** accepted/rejected points, HTTP `400/401/403/429/5xx`, write latency, backpressure, buffer của Telegraf.
- **Storage:** disk/volume đầy, WAL/object-store errors, retention và compaction, backup/restore.
- **Query:** p95 latency, timeouts, query range, số rows/data out; chú ý giới hạn khoảng query của Core.
- **Thời gian:** timestamp precision `s/ms/us/ns`, UTC, NTP, dữ liệu tới trễ/tương lai, quy tắc hiển thị timezone.
- **Schema:** tag/field có đúng kiểu, table/measurement ổn định, tránh field key động; v3 không cho một field column đổi kiểu tùy từng point.

## 11. Bảng tìm lỗi sau cài đặt

| Triệu chứng | Nhánh và nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| `bind: address already in use` | Host port bị chiếm | Xem `docker ps`; thay **host port** của nhánh, giữ container port đúng engine |
| `Cannot connect to Docker daemon` | Docker Desktop/daemon chưa chạy | Kiểm tra `docker version`/`docker info` và Docker Desktop |
| v1 `database not found` khi ghi | Chưa tạo `lab_v1`, sai `db`/port | `SHOW DATABASES` trên v1; kiểm tra host `18086` |
| v2 `401 unauthorized` | Token sai/hết quyền hoặc gửi đến host sai | Kiểm tra `Authorization: Token`, org/bucket, quyền bucket |
| v2 khởi tạo lại không có user/bucket mới | Đang tái dùng data volume đã setup | Kiểm tra UI và CLI; tạo tài nguyên qua UI/API thay vì sửa env bootstrap |
| v3 `401 unauthorized` | Chưa truyền operator/admin token hoặc sai | Kiểm tra `INFLUXDB3_AUTH_TOKEN`, gắn token vào CLI/HTTP |
| v3 `Permission denied` trên `data-dir` | Volume/mount không cho container user ghi | Kiểm tra quyền UID/GID theo image, sửa trên đúng volume của lab |
| Query không có dữ liệu | Timestamp khác giờ hiện tại, sai precision, filter sai | Chọn điểm vừa ghi không có timestamp, query `now()-1h`, kiểm tra timezone |
| `field type conflict` | Đã ghi float rồi gửi int/string cho cùng field | Chuẩn hóa line protocol và schema, xem raw payload |
| Telegraf không ghi từ container khác | Dùng localhost sai môi trường hoặc cổng host nhầm | Dùng Docker network, service name và container port |
| Flux không chạy trên v3 | Đang dùng ngôn ngữ v2 với engine 3 | Viết lại bằng SQL hoặc InfluxQL; không dùng API compatibility write làm bằng chứng Flux support |
| `404 Not Found` trên v3 UI | Gọi route UI của v2 vào Core `8181` | Sử dụng CLI/API v3 và Explorer riêng nếu đã cài |

### 11.1. Quy trình chẩn đoán 5 bước

1. **Xác định nhánh:** `docker ps`, image tag, `docker exec ... version`; không chỉ nhìn port.
2. **Kiểm tra server:** `docker logs` và health/status endpoint phù hợp; xác định container có chạy hay restart liên tục không.
3. **Xác nhận credential và đích:** database/RP (v1), org/bucket/token (v2), database/token (v3).
4. **Ghi point tối thiểu:** một dòng line protocol không timestamp để test, xác minh HTTP 204 hoặc CLI success.
5. **Truy vấn theo phiên bản:** InfluxQL v1, Flux v2, SQL v3; kiểm tra dữ liệu raw trước khi kết luận Grafana/Telegraf bị lỗi.

## 12. Bài tập thực hành theo nhánh

### Bài tập A — Chọn lệnh đúng

Hệ thống đang chạy container `influxdb:2`, có org `plant_lab` và bucket `sensor_lab`. Bạn định chạy:

~~~bash
influxdb3 create database sensor_lab
~~~

**Đáp án:** Sai nhánh. `influxdb3` là CLI v3, còn v2 quản trị bucket bằng UI/`influx bucket ...` và token v2. Cần dùng CLI `influx` của v2/HTTP API v2, xác thực đúng org/bucket.

### Bài tập B — Đổi port khi chạy đồng thời ba server

Bạn muốn giữ host port `8086` trống cho ứng dụng khác nhưng vẫn chạy ba bản InfluxDB. Hãy chỉ ra các mapping đúng.

**Đáp án:**

~~~text
v1: 127.0.0.1:18086:8086
v2: 127.0.0.1:28086:8086
v3: 127.0.0.1:18181:8181
~~~

Đây là **Docker host port : container port**, không phải ba cổng server đều chạy bên trong container trên các port khác nhau.

### Bài tập C — Phiên bản của query

Ghép mỗi đoạn query với sản phẩm:

~~~sql
-- (1)
SELECT MEAN("temperature_c") FROM "factory_sensor" WHERE time >= now() - 1h;

-- (2)
SELECT AVG(temperature_c)
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour';
~~~

~~~flux
// (3)
from(bucket: "sensor_lab")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> mean()
~~~

**Đáp án:** (1) là InfluxQL của v1, cũng chạy trên v3 bằng **InfluxQL mode**; (2) là SQL của v3; (3) là Flux của v2. V2 cũng có InfluxQL qua compatibility API khi đã cấu hình DBRP; không suy rằng SQL (2) hoạt động trên OSS v2.

### Bài tập D — Token và retention

Nhà máy muốn chỉ giữ dữ liệu cảm biến 7 ngày trên v3 Core. Đã tạo database `sensor_lab` không có retention, sau đó một người cố thay thành 7 ngày bằng một query SQL. Điều gì sai?

**Đáp án:** Core đặt retention **khi tạo database**, thông qua `influxdb3 create database --retention-period 7d`; thuộc tính này không thể cập nhật trực tiếp trong Core. Cần tạo database mới với retention phù hợp rồi chuyển dữ liệu nếu đã lỡ khởi tạo.

### Bài tập E — Telegraf chạy ở container khác

Telegraf nằm trong container `collector` cùng Docker network với `influx3`. Trong output v3, `urls = ["http://127.0.0.1:18181"]` thất bại. Vì sao?

**Đáp án:** `127.0.0.1` ở trong `collector` không phải Docker host. Đặt hai container vào **cùng network**, cấu hình `urls = ["http://influx3:8181"]`, xác minh token và database. Nếu kết nối từ host thì dùng `127.0.0.1:18181`.

## 13. Checklist hoàn thành lab

| Kiểm tra | v1 | v2 | v3 Core |
|---|---|---|---|
| Phiên bản image/server xác nhận | ☐ | ☐ | ☐ |
| Đúng volume và cổng host riêng | ☐ | ☐ | ☐ |
| Đối tượng lưu trữ tạo thành công | database/RP | org/bucket | database |
| Xác thực đúng mức của lab | local only | token v2 | operator/admin token v3 |
| Một point line protocol được ghi | ☐ | ☐ | ☐ |
| Query trả đúng điểm vừa ghi | InfluxQL | Flux | SQL |
| Retention được **kiểm tra**, không suy từ tên | ☐ | ☐ | ☐ |
| Telegraf output đúng đích và credentials | ☐ | ☐ | ☐ |
| Có kế hoạch backup/restore nếu giữ dữ liệu | ☐ | ☐ | ☐ |

Khi hoàn thành, người học nên có thể mô tả **vì sao** một lệnh thuộc nhánh đó, không chỉ sao chép lệnh. Ví dụ “Bucket” là khái niệm quản trị v2, “InfluxQL query” dùng trên v1 và v3 (nếu chọn language), trong khi “native v3 write API” là đích chính của Core/Enterprise và một số Cloud sản phẩm khác có API riêng.

## 14. Tài liệu tham khảo chính thức

Các liên kết theo đúng dòng sản phẩm để tra cứu khi image/CLI thay đổi:

1. [InfluxDB 1 OSS — Cài và chạy Docker, v1 image, volume, bootstrap](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/).
2. [InfluxDB 1 OSS — Bắt đầu với database và InfluxQL](https://docs.influxdata.com/influxdb/v1/introduction/getting-started/).
3. [InfluxDB OSS v2 — Docker và DOCKER_INFLUXDB_INIT_*](https://docs.influxdata.com/influxdb/v2/install/).
4. [InfluxDB OSS v2 — Docker Compose và secret files](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).
5. [InfluxDB OSS v2 — Write data](https://docs.influxdata.com/influxdb/v2/write-data/).
6. [InfluxDB OSS v2 — Flux query](https://docs.influxdata.com/influxdb/v2/query-data/).
7. [InfluxDB 3 Core — Cài đặt binary/image](https://docs.influxdata.com/influxdb3/core/install/).
8. [InfluxDB 3 Core — Server setup, Docker mounts, bảo vệ operator token](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
9. [InfluxDB 3 Core — Tạo admin/operator token](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/token/admin/).
10. [InfluxDB 3 Core — Tạo database, retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
11. [InfluxDB 3 Core — Ghi dữ liệu](https://docs.influxdata.com/influxdb3/core/get-started/write/).
12. [InfluxDB 3 Core — SQL và InfluxQL query, giới hạn Core](https://docs.influxdata.com/influxdb3/core/get-started/query/).
13. [InfluxDB 3 Core — Cấu hình Telegraf output v3/v2/v1](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
14. [Telegraf — Plugin/reference](https://docs.influxdata.com/telegraf/v1/).

**Điểm chốt:** Khởi tạo đúng nhánh nghĩa là dùng **đúng image, volume, mô hình xác thực, đối tượng lưu trữ và ngôn ngữ truy vấn**. Khi viết được một point, đọc lại được bằng query đúng phiên bản và biết backup/retention/Telegraf của nhánh đó, bạn đã có nền tảng đáng tin để xây pipeline metrics, cảm biến và sự kiện thực tế.
