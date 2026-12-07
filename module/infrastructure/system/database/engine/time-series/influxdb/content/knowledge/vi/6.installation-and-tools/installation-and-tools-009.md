# Quản lý cấu hình bằng tệp, biến môi trường và tham số khởi động

> **Chương:** Cài đặt và công cụ. **Phạm vi:** Quản lý cấu hình InfluxDB cho hệ thống metrics, cảm biến, sự kiện và agent Telegraf. Bài thực hành chính dùng **InfluxDB OSS 1.8.x** trên một máy Linux thử nghiệm. Các phần về InfluxDB OSS 2.x, InfluxDB 3 Core và Telegraf trình bày **đúng cơ chế của từng sản phẩm**, vì tên tệp, biến môi trường, cờ và mức ưu tiên khác nhau. Những ví dụ có địa chỉ loopback và xác thực tắt chỉ dành cho lab cục bộ.

## 1. Bài toán và mục tiêu học tập

Hãy tưởng tượng một hệ thống giám sát gồm InfluxDB, Telegraf trên các máy chủ, gateway cảm biến và dashboard cảnh báo. Ở máy phát triển, HTTP API mở trên `127.0.0.1:18086`; trong production, dịch vụ cần địa chỉ nội bộ và TLS; Telegraf phải gửi đúng database/retention policy hoặc bucket; đồng thời người vận hành cần tăng giới hạn query một cách có kiểm soát. Nếu chỉ “sửa file cấu hình” nhưng dịch vụ thực tế nhận giá trị từ environment hoặc cờ khởi động, kết quả có thể không đổi.

**Cấu hình** là các tham số điều khiển cách chương trình khởi động và hoạt động: listener, đường dẫn dữ liệu, logging, giới hạn tài nguyên, kết nối, xác thực và lựa chọn endpoint. Tại một thời điểm, cấu hình **có hiệu lực** phụ thuộc cả **giá trị**, **nguồn cung cấp**, **phiên bản**, **process thực sự đang chạy** và **thời điểm khởi động**.

Sau bài học, bạn sẽ:

1. Phân biệt **tệp cấu hình**, **biến môi trường**, **tham số CLI**, **giá trị mặc định** và cơ chế nạp chúng của InfluxDB 1.x/2.x/3 Core.
2. Áp dụng đúng **quy tắc ưu tiên** và nhận biết một giá trị bị ghi đè từ nguồn cấu hình khác.
3. Tạo một lab InfluxDB 1.x dùng `influxdb.conf`, kiểm chứng biến `INFLUXDB_HTTP_BIND_ADDRESS` ghi đè tệp và hiểu `-config` dùng để chọn file.
4. Cấu hình Telegraf bằng TOML và nội suy biến `${...}`; kiểm tra dữ liệu trước/sau khi bật output.
5. Quản lý thay đổi an toàn khi dùng systemd, Docker/Kubernetes: bảo vệ secret, ghi lại phiên bản, kiểm tra kết nối, giám sát ingest, có phương án rollback.

## 2. Xác định đang cấu hình thành phần nào

Lỗi phổ biến là nhầm **server database** với **CLI truy vấn** hoặc **agent thu thập**:

| Thành phần | Vai trò | Nguồn cấu hình điển hình | Sai lầm dễ gặp |
|---|---|---|---|
| `influxd` **1.x** | Server TSM, lắng nghe HTTP API v1, lưu database/RP | `influxdb.conf`, `INFLUXDB_*`, `influxd -config` | Dùng biến `INFLUXD_*` của 2.x cho server 1.x |
| `influx` **1.x** | CLI gửi InfluxQL tới server | Cờ kết nối `-host`, `-port`, thông tin đăng nhập | Đổi cờ CLI rồi tưởng đổi listener của server |
| `influxd` **2.x** | Server dùng bucket, organization, token | `config.toml`/`config.yml`/`config.json`, `INFLUXD_*`, cờ `influxd` | Giả định `influxdb.conf` của 1.x được đọc như file 2.x |
| `influxdb3 serve` **3 Core** | Server engine thế hệ 3 | Cờ `influxdb3`, `INFLUXDB3_*`, tệp TOML do systemd launcher xử lý trên gói Linux | Giả định tiến trình `serve` tự nạp file TOML như `influxd` 1.x |
| `telegraf` | Agent lấy metrics/sự kiện, xử lý và gửi output | `telegraf.conf`, `--config`, `--config-directory`, biến thay thế trong TOML | Nhầm cấu hình đầu ra `outputs.influxdb` của Telegraf với cấu hình `[http]` của InfluxDB |
| Docker/systemd/Kubernetes | Khởi động, cung cấp môi trường, volume/secret, restart | Environment, unit/service, Compose, ConfigMap, Secret, cờ trong command | Sửa file trên host mà process/container vẫn dùng bản cũ |

### 2.1. Server, dữ liệu và truy vấn là ba lớp khác nhau

Cấu hình server như `bind-address`, đường dẫn WAL hoặc giới hạn kết nối **không phải** dữ liệu nghiệp vụ. Trong InfluxDB 1.x, lệnh InfluxQL `CREATE DATABASE` hay `CREATE RETENTION POLICY` quản lý **database/RP** và metadata lưu trữ; nó không thay `[http] bind-address` của process. Ngược lại, đổi listener từ `:8086` sang `127.0.0.1:18086` không tự đổi database, timestamp, measurement, tags, fields hoặc retention của các điểm đo.

Một hệ thống thực tế có luồng:

```mermaid
flowchart LR
    A["Ứng dụng / thiết bị / cảm biến"] --> B["Telegraf hoặc gateway"]
    B -->|"Line protocol, auth, URL"| C["InfluxDB server"]
    C --> D["Database/RP 1.x<br/>Bucket 2.x<br/>Database/table 3.x"]
    E["Tệp + môi trường + cờ khởi động"] --> C
    F["Telegraf TOML + môi trường + flags"] --> B
    G["Dashboard và cảnh báo"] -->|"Query API"| C
```

Khi xử lý sự cố, luôn ghi ra **cấu hình nào chi phối mũi tên nào**. Ví dụ sửa URL trong `outputs.influxdb` giúp Telegraf tìm server, nhưng nếu server không bind đúng cổng hoặc listener bị firewall chặn, output vẫn không ghi được.

## 3. Tệp, environment và cờ khởi động: chức năng và thứ tự ưu tiên

### 3.1. Ba cách cung cấp cùng một thông số

Giả sử muốn đổi cổng HTTP của server:

- **Tệp** ghi giá trị có thể kiểm soát phiên bản, so sánh diff và áp dụng ổn định cho một môi trường.
- **Environment** cung cấp giá trị lúc process được khởi chạy; thường dùng để thay đổi giữa dev/prod mà không xây lại binary/container.
- **Flag CLI** ghi rõ lựa chọn cho một lần chạy, hữu ích khi lab hoặc kiểm thử một thay đổi; trong một số phiên bản, flag có độ ưu tiên cao nhất.

Không có một quy tắc **“CLI > env > file” áp dụng chung cho toàn bộ hệ sinh thái**. Cần kiểm tra cụ thể:

| Phần mềm | Tệp được đọc thế nào | Ưu tiên khi cùng một setting được đặt ở nhiều nguồn |
|---|---|---|
| **InfluxDB OSS 1.x** | `influxdb.conf` theo mặc định gói cài; `influxd -config /path/to/file` hoặc `INFLUXDB_CONFIG_PATH` để chọn tệp | **Biến `INFLUXDB_*` ghi đè cùng setting trong file**; `-config` ưu tiên `INFLUXDB_CONFIG_PATH` khi **chọn file**, không có nghĩa mọi cờ server đều có cùng cơ chế override |
| **InfluxDB OSS 2.x** | Tìm `config.*` trong working directory hoặc trong thư mục `INFLUXD_CONFIG_PATH`; YAML/TOML/JSON | **Flag `influxd` > biến `INFLUXD_*` > config file > mặc định** |
| **InfluxDB 3 Core** | `influxdb3 serve` nhận option và biến `INFLUXDB3_*`; gói DEB/RPM có TOML qua systemd launcher | **Flag CLI > environment**; launcher chuyển TOML thành environment trước khi gọi `serve`. Không mặc định có parser file TOML trực tiếp cho mọi cách chạy |
| **Telegraf** | Đọc các file TOML được chọn qua `--config`/`--config-directory`; thay thế `${VAR}` trước khi parse | Không suy ra một hệ thống override chung; flags chọn file/chế độ chạy, biến được **nội suy trong chính file** tại các vị trí có `${VAR}` |

**Nguồn mặc định:** Nếu không khai báo trong bất kỳ nguồn nào, chương trình dùng default **của phiên bản đó**. Defaults thay đổi giữa các bản; khi upgrade, đừng dựa vào một ví dụ cấu hình cũ mà không so sánh.

### 3.2. Hai loại ưu tiên thường bị nhầm

**Ưu tiên chọn tệp** trả lời “process đang đọc file nào?”. **Ưu tiên giá trị** trả lời “sau khi đọc file, giá trị nào thắng?”. Trong 1.x, `influxd -config /a.conf` có thể chọn `/a.conf` dù `INFLUXDB_CONFIG_PATH=/b.conf` được đặt; đồng thời biến `INFLUXDB_HTTP_BIND_ADDRESS` vẫn ghi đè `[http].bind-address` bên trong `/a.conf`. Hai hành vi này hoàn toàn tương thích.

**Phạm vi environment:** Biến đặt ở một terminal chỉ được process khởi chạy từ terminal đó (và các process con) thừa hưởng. Nó **không tự cập nhật** một daemon systemd, container hoặc Windows service đang chạy sẵn. Việc thêm biến vào shell tương tác rồi thấy dịch vụ không đổi thường là vấn đề **môi trường process**, không phải server bỏ qua cấu hình.

### 3.3. Nguồn sự thật (source of truth)

Một hệ thống dễ vận hành cần một nơi chuẩn để khai báo cấu hình: repository chứa **template không có secret**, tài liệu ghi rõ version và profile môi trường, manifest systemd/Compose/Kubernetes được review, secret manager lưu credential, và pipeline triển khai chịu trách nhiệm nạp đúng giá trị. Nếu vừa chỉnh file thủ công trên máy, vừa đặt biến trong deployment, vừa override ở command line mà không ghi nhận, rất khó truy vết.

## 4. Lab InfluxDB OSS 1.8.x: quản lý bằng `influxdb.conf`

**Điều kiện:** Có binary `influxd` 1.8.x và `curl` trong môi trường Linux/Unix lab, quyền chạy process và tạo thư mục ở `/tmp`. Ví dụ chỉ cho **máy thử nghiệm**, không dùng trên server production. Không chạy hai instance có chung đường dẫn data/WAL/meta. Lab bind HTTP vào `127.0.0.1`, không bật xác thực vì không cung cấp API cho máy bên ngoài.

### 4.1. Xem default và tạo thư mục dữ liệu riêng

Kiểm tra binary và xem cấu hình mặc định theo phiên bản:

```bash
influxd version
influxd config
```

`influxd config` in ra cấu hình tham khảo và các default. Không coi kết quả này là bằng chứng tuyệt đối về **cấu hình effective của một dịch vụ khác đang chạy**: phải xem lệnh khởi động, environment và file của **đúng process**.

Chuẩn bị thư mục lab:

```bash
mkdir -p /tmp/influx1-config-lab/meta
mkdir -p /tmp/influx1-config-lab/data
mkdir -p /tmp/influx1-config-lab/wal
```

`/tmp` có thể bị xóa khi reboot và chỉ dùng ở đây để minh họa. Môi trường thật dùng volume/disk bền vững, quyền sở hữu thư mục đúng user chạy service, backup và capacity plan.

### 4.2. Tạo file TOML `influxdb-lab.conf`

Lưu nội dung sau thành `/tmp/influx1-config-lab/influxdb-lab.conf`:

```toml
[meta]
  dir = "/tmp/influx1-config-lab/meta"

[data]
  dir = "/tmp/influx1-config-lab/data"
  wal-dir = "/tmp/influx1-config-lab/wal"

[http]
  enabled = true
  bind-address = "127.0.0.1:18086"
  auth-enabled = false
```

**Giải thích chính xác cho InfluxDB 1.x:**

- `[meta].dir` là nơi lưu metadata về database, retention policy, user, shard, CQ.
- `[data].dir` là vị trí TSM data; `[data].wal-dir` là vị trí write-ahead log. Cả ba phải được bảo vệ và backup phù hợp; đừng đổi đường dẫn sau khi đã có dữ liệu mà không có kế hoạch migration.
- `[http].enabled` bật HTTP listener; `bind-address` chỉ định IP/cổng; `auth-enabled=false` **chỉ phù hợp lab loopback**. Trên production, thiết kế HTTP authentication, TLS, firewall và tài khoản theo quyền tối thiểu; đừng chỉ đổi `false` thành `true` khi chưa chuẩn bị admin/collector.

Tệp có thể chỉ chứa **những option cần khác default**. Comment ở sample config không phải giá trị được áp dụng; chỉ những setting thực sự được khai báo (không comment) mới override default.

### 4.3. Start bằng tham số chọn file

Từ shell lab:

```bash
influxd -config /tmp/influx1-config-lab/influxdb-lab.conf
```

Lệnh chạy server ở foreground; giữ terminal đó để quan sát log. Mở **terminal khác** để kiểm tra:

```bash
curl -i http://127.0.0.1:18086/ping
```

Trên endpoint `/ping` v1, thành công thường là HTTP **204 No Content**; có thể có header phiên bản server. Đây là smoke test listener, chưa phải chứng minh ingest/query hoặc an toàn production. Nếu lỗi `connection refused`, kiểm tra log khởi động, cổng đang lắng nghe, file được chọn, process khác chiếm cổng và firewall.

CLI `influx` v1.x là **client**; để nối đúng server lab:

```bash
influx -host 127.0.0.1 -port 18086
```

Không nhầm cờ `-port` của client với `bind-address` của server.

### 4.4. Đổi file được chọn bằng `INFLUXDB_CONFIG_PATH`

**Dừng process lab đã chạy ở bước trước** trước khi thử cách khởi động khác; không mở đồng thời hai process trỏ vào cùng meta/data/WAL. Sau đó chạy:

```bash
export INFLUXDB_CONFIG_PATH=/tmp/influx1-config-lab/influxdb-lab.conf
influxd
```

Server dùng file được chỉ định bởi biến `INFLUXDB_CONFIG_PATH` nếu không có `-config`. Khi có cả hai:

```bash
export INFLUXDB_CONFIG_PATH=/tmp/another-influxdb.conf
influxd -config /tmp/influx1-config-lab/influxdb-lab.conf
```

`-config` có ưu tiên **khi chọn tệp**, do đó trong ví dụ này process tìm `influxdb-lab.conf`. Ví dụ `/tmp/another-influxdb.conf` là **tình huống giả định để giải thích ưu tiên**; không cần tạo file đó để hoàn thành lab.

### 4.5. Chứng minh environment ghi đè một giá trị trong file

Giữ file `[http] bind-address = "127.0.0.1:18086"` như ban đầu. Dừng process lab, rồi khởi động **chỉ một process** bằng:

```bash
INFLUXDB_HTTP_BIND_ADDRESS=127.0.0.1:18087 \
  influxd -config /tmp/influx1-config-lab/influxdb-lab.conf
```

Biến `INFLUXDB_HTTP_BIND_ADDRESS` là ánh xạ của `[http].bind-address` trong 1.x, nên **18087 thắng 18086** của file. Kiểm tra trong terminal khác:

```bash
curl -i http://127.0.0.1:18087/ping
curl -i http://127.0.0.1:18086/ping
```

Kỳ vọng: `18087` phản hồi thành công; `18086` không có listener của **process lab này**. Nếu một tiến trình khác đang nghe `18086`, kết quả curl không đủ chứng minh; kiểm tra PID/process và log. Sau lab, dừng server, bỏ biến môi trường khi không cần:

```bash
unset INFLUXDB_CONFIG_PATH
unset INFLUXDB_HTTP_BIND_ADDRESS
```

Biến có thể được đặt riêng trong systemd/Compose; `unset` ở shell **không thay đổi** unit/container đang chạy.

### 4.6. Mapping cấu hình file → environment v1

| Vị trí trong `influxdb.conf` | Biến môi trường InfluxDB OSS 1.x | Mục đích |
|---|---|---|
| `[http] bind-address = "127.0.0.1:18086"` | `INFLUXDB_HTTP_BIND_ADDRESS` | Địa chỉ/cổng HTTP |
| `[http] auth-enabled = true` | `INFLUXDB_HTTP_AUTH_ENABLED` | Yêu cầu xác thực HTTP |
| `[http] enabled = true` | `INFLUXDB_HTTP_ENABLED` | Bật listener |
| `[meta] dir = "/path/meta"` | `INFLUXDB_META_DIR` | Metadata directory |
| `[data] dir = "/path/data"` | `INFLUXDB_DATA_DIR` | Thư mục TSM |
| `[data] wal-dir = "/path/wal"` | `INFLUXDB_DATA_WAL_DIR` | WAL directory |
| `[data] index-version = "tsi1"` | `INFLUXDB_DATA_INDEX_VERSION` | Kiểu index cho **shard mới**; cần đánh giá trước khi đổi |
| `[retention] check-interval = "30m"` | `INFLUXDB_RETENTION_CHECK_INTERVAL` | Chu kỳ kiểm tra retention policy |

**Không trộn hai lớp:** Biến `INFLUXDB_RETENTION_CHECK_INTERVAL` ảnh hưởng **chu kỳ enforcement**; còn dữ liệu trong database/RP được giữ bao lâu là chuyện của lệnh quản trị RP như `CREATE RETENTION POLICY ... DURATION 14d`. Đặt check interval thành 5 phút **không** tự đặt TTL cho mọi measurement.

## 5. InfluxDB OSS 2.x: file `config.*`, `INFLUXD_*` và cờ `influxd`

**Thay đổi quan trọng:** InfluxDB 2.x dùng **organization, bucket và API token**; cấu hình server `influxd` 2.x dùng tên option dạng `http-bind-address`, `bolt-path`, `engine-path` và biến `INFLUXD_*`. Không copy `[http] ...`/`[data] ...` của 1.x vào 2.x.

### 5.1. Cấu hình bằng file TOML/YAML/JSON

Tài liệu InfluxDB OSS 2.x cho phép file `config.toml`, `config.yml`/`config.yaml` hoặc `config.json`. Khi khởi động, `influxd` tìm `config.*` trong **working directory**; để chỉ nơi khác, đặt **`INFLUXD_CONFIG_PATH` là đường dẫn **thư mục** chứa file `config.*`**, không phải đường dẫn trực tiếp tới file (điểm khác với `INFLUXDB_CONFIG_PATH` của 1.x).

Ví dụ, giả sử thư mục `/etc/influxdb2-lab/` có file `config.toml`:

```toml
http-bind-address = "127.0.0.1:18086"
bolt-path = "/var/lib/influxdb2-lab/influxd.bolt"
engine-path = "/var/lib/influxdb2-lab/engine"
log-level = "info"
```

`bolt-path` và `engine-path` phải trỏ tới vị trí có quyền ghi và storage bền vững nếu cần dữ liệu tồn tại lâu dài. Đây là ví dụ cấu hình **chỉ dành cho server 2.x**, không phải file cho `influxd` 1.x.

Khởi động minh họa:

```bash
export INFLUXD_CONFIG_PATH=/etc/influxdb2-lab
influxd
```

Lệnh này giả định thư mục/file được chuẩn bị, quyền file/dir hợp lệ và server 2.x không cạnh tranh cổng với dịch vụ khác.

### 5.2. Quy tắc ưu tiên 2.x

Thứ tự trong InfluxDB OSS 2.x:

```text
CLI flag influxd > biến môi trường INFLUXD_* > config.* > default
```

Ví dụ file ghi `http-bind-address = "127.0.0.1:18086"`, nhưng có:

```bash
export INFLUXD_HTTP_BIND_ADDRESS=127.0.0.1:18087
influxd --http-bind-address=127.0.0.1:18088
```

Giá trị **18088** có hiệu lực vì cờ cao nhất. Nếu bỏ cờ, **18087** từ environment thắng; nếu bỏ cả cờ và biến, file quy định **18086**. Đây là **quy tắc được tài liệu hóa của 2.x**; không áp thẳng vào process 1.x hay 3.x.

### 5.3. Xem cấu hình server 2.x đang chạy

InfluxDB OSS 2.x cung cấp lệnh client:

```bash
influx server-config
```

hoặc HTTP API `GET /api/v2/config` với xác thực/quyền phù hợp để kiểm tra **runtime configuration**. Không phải tất cả setting hoặc secret đều được công khai, và tính khả dụng phụ thuộc version/auth; không chia sẻ đầu ra chứa thông tin hạ tầng nhạy cảm. Trong lab, có thể dùng HTTP `/health` hoặc dashboard query để xác nhận server hoạt động, nhưng điểm mấu chốt vẫn là kiểm tra **cùng process, cùng endpoint**.

Phân biệt **config server** với thao tác tạo **bucket** và retention: tạo bucket là hành động qua UI/API/CLI 2.x sau khi server chạy; `engine-path` không nói dữ liệu bucket nào hết hạn sau bao lâu.

## 6. InfluxDB 3 Core: flags và environment, tệp TOML thông qua launcher Linux

InfluxDB 3 Core có executable `influxdb3`. Theo tài liệu Core, server được chạy bằng `influxdb3 serve` (hoặc quick start ở những bản hỗ trợ). Để dễ tái lập, ví dụ minh họa dùng cú pháp `serve` tường minh và lưu ở filesystem local:

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3-lab
```

`node-id` nhận dạng node; `object-store=file` dùng file storage; `data-dir` xác định nơi lưu. Đường dẫn phải tồn tại/được tạo đúng quyền theo quy trình triển khai; chọn nơi lưu bền vững nếu dữ liệu cần được giữ. Đừng khởi động process lab trên data directory của production.

### 6.1. Dùng biến `INFLUXDB3_*` thay cho cờ

Một cấu hình tương đương cho các lựa chọn trên:

```bash
export INFLUXDB3_NODE_ID=node0
export INFLUXDB3_OBJECT_STORE=file
export INFLUXDB3_DATA_DIR=/var/lib/influxdb3-lab
influxdb3 serve
```

Trong InfluxDB 3 Core, **cờ CLI ghi đè environment** cho cùng lựa chọn. Ví dụ đặt `INFLUXDB3_NODE_ID=node0` nhưng chạy `influxdb3 serve --node-id node1 ...` thì cờ `--node-id node1` có ưu tiên cao hơn. Với một số option toàn cục (ví dụ `--num-io-threads`), cờ phải xuất hiện **trước** subcommand `serve`:

```bash
influxdb3 --num-io-threads=4 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3-lab
```

Không áp công thức chung cho mọi option về ý nghĩa hay giá trị mặc định; đối chiếu danh sách option của bản 3 Core thực tế.

### 6.2. Tệp TOML của gói DEB/RPM là trường hợp đặc biệt

Với **các gói DEB/RPM InfluxDB 3 Core** theo tài liệu hiện hành, cấu hình dịch vụ Linux có thể nằm ở `/etc/influxdb3/influxdb3-core.conf`. **Systemd launcher đọc file TOML rồi chuyển mỗi key thành biến `INFLUXDB3_*`**, sau đó mới gọi `influxdb3 serve`.

Ví dụ ý tưởng về một số key:

```toml
node-id = "node0"
object-store = "file"
data-dir = "/var/lib/influxdb3"
```

Không được suy luận rằng mọi lần chạy lệnh `influxdb3 serve` trực tiếp hay mọi container image đều tự tìm và parse file TOML này. **`serve` chưa đọc TOML trực tiếp** theo tài liệu Core hiện hành; hiệu lực file phụ thuộc **launcher/unit của gói**. Cờ CLI ghi đè biến đã được launcher sinh ra. Vì tên option, cấu hình service và cách chạy có thể thay đổi, cần xem `influxdb3 serve --help` và tài liệu bản đang cài trước khi nâng cấp.

Từ bản **InfluxDB 3 Core 3.11.0**, nhiều tên option/environment được đổi; alias cũ có thể còn nhận nhưng được đánh dấu deprecated. Khi upgrade, so sánh tên mới/cũ thay vì mặc định giữ nguyên biến cũ vĩnh viễn.

### 6.3. Không dùng lẫn ba thế hệ

| Mục đích | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core |
|---|---|---|---|
| File điển hình | `influxdb.conf` (TOML-style sections) | `config.toml`/`config.yml`/`config.json` | TOML ở gói DEB/RPM do **launcher** xử lý |
| Chỉ vị trí file | `influxd -config /path/file` hoặc `INFLUXDB_CONFIG_PATH=/path/file` | `INFLUXD_CONFIG_PATH=/path/dir` chứa `config.*` | Theo script/unit package; `serve` không tự nạp file TOML |
| Prefix env | `INFLUXDB_*` | `INFLUXD_*` | `INFLUXDB3_*` |
| Ví dụ listener | `[http] bind-address` | `http-bind-address` | `--http-bind`/option listener theo bản 3.x (kiểm tra `--help`) |
| Điều phải tránh | Cấu hình 2.x bằng file 1.x | Copy [http]/[data] 1.x sang file 2.x | Giả định CLI 3.x chấp nhận `influxd -config` |

Với biến mới/không quen, tra bảng mapping **trong tài liệu phiên bản thực tế**. Cùng một thông số “HTTP port” có thể khác tên và cách đặt trong các thế hệ.

## 7. Telegraf: file TOML, environment interpolation và flags

Server chạy đúng chưa đủ; collector phải lấy và gửi được dữ liệu. Telegraf cấu hình pipeline bằng `telegraf.conf` (TOML), có các nhóm `[agent]`, `[[inputs.*]]`, `[[processors.*]]`, `[[outputs.*]]`. Với InfluxDB **v1**, plugin output phù hợp là `outputs.influxdb`; v2 có `outputs.influxdb_v2`, và Telegraf mới hơn có `outputs.influxdb_v3` cho các endpoint tương ứng.

### 7.1. Ví dụ file Telegraf gửi metrics CPU và RAM vào InfluxDB 1.x

Giả sử server đã chạy trên `127.0.0.1:18086`; database `config_lab` và RP `raw_7d` đã được tạo với quyền ghi phù hợp. Nội dung `telegraf.conf`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[global_tags]
  environment = "lab"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb]]
  urls = ["${INFLUX_URL}"]
  database = "${INFLUX_DB}"
  retention_policy = "${INFLUX_RP}"
```

Tên biến `INFLUX_URL`, `INFLUX_DB`, `INFLUX_RP` ở đây là **biến ứng dụng do người vận hành tự đặt** để Telegraf thay vào TOML; chúng **không phải** biến cấu hình server `INFLUXDB_*` của InfluxDB 1.x.

Đặt biến ở shell khởi chạy Telegraf:

```bash
export INFLUX_URL=http://127.0.0.1:18086
export INFLUX_DB=config_lab
export INFLUX_RP=raw_7d
telegraf --config ./telegraf.conf --test
```

Trong Telegraf, chuỗi `"${INFLUX_URL}"` là TOML string nên cần dấu nháy kép. Nếu gán giá trị số/boolean từ biến theo cú pháp Telegraf, cách đặt nháy phải phù hợp với **kiểu TOML đích**. Telegraf thay `${VAR}` **trước khi parse cấu hình**, không phải parser InfluxDB tự hiểu `${VAR}`.

### 7.2. Kiểm tra trước khi thực sự gửi dữ liệu

`telegraf --config ./telegraf.conf --test` lấy mẫu một lần, **in kết quả ra stdout và không chạy output**; vì vậy thấy CPU/mem metric ở stdout **chưa chứng minh** dữ liệu đến InfluxDB. Khi database/RP và credential đã sẵn sàng, có thể thử:

```bash
telegraf --config ./telegraf.conf --once
```

`--once` thu thập và **ghi qua output** rồi kết thúc. Sau đó kiểm tra bằng InfluxQL 1.x trong CLI đã kết nối với đúng server:

```sql
SHOW DATABASES
USE "config_lab"
SHOW RETENTION POLICIES ON "config_lab"
SHOW MEASUREMENTS
SELECT LAST("usage_idle") FROM "raw_7d"."cpu" WHERE time >= now() - 15m
```

Tên field thực tế phụ thuộc plugin/phiên bản/`inputs.cpu`; hãy xác minh `SHOW FIELD KEYS FROM "cpu"` nếu truy vấn rỗng. Nếu ứng dụng chỉ gửi sự kiện/cảm biến thay vì CPU/mem, cấu hình input plugin sẽ khác, nhưng nguyên tắc biến môi trường và output không đổi.

**Điều kiện tạo nơi lưu:** InfluxDB 1.x `/write` cần database đã tồn tại. Nếu database `config_lab` hoặc RP `raw_7d` chưa được tạo, hãy làm trong CLI quản trị **trên đúng instance lab**, không dựa vào Telegraf tự tạo mọi database/RP:

```sql
CREATE DATABASE "config_lab"
CREATE RETENTION POLICY "raw_7d" ON "config_lab" DURATION 7d REPLICATION 1 DEFAULT
```

Đây là lệnh thao tác dữ liệu/metadata, không phải option khởi động server.

### 7.3. Nhiều file cấu hình Telegraf

Telegraf hỗ trợ:

```bash
telegraf --config /etc/telegraf/telegraf.conf \
  --config-directory /etc/telegraf/telegraf.d \
  --test
```

`--config-directory` tải thêm các file **`*.conf`** trong thư mục. Mỗi file phải là **TOML hợp lệ độc lập**; không thể mở `[[inputs.cpu]]` ở file A rồi viết tiếp option của nó ở file B. Khai báo `[agent]` **một lần** trong file đầu tiên được đọc. Các plugin có thể xuất hiện nhiều lần, nên thêm nhầm hai `[[outputs.influxdb]]` có thể làm một metric được gửi tới **hai đích**, gây trùng/lộ dữ liệu.

Các bản Telegraf gần đây còn có `TELEGRAF_CONFIG_PATH` để chọn cấu hình mặc định nếu không truyền `--config`. Với môi trường cần khả năng tái lập, hãy ghi rõ file nào và directory nào được nạp trong service definition; đừng chỉ nhìn một file rồi cho rằng đó là toàn bộ cấu hình.

### 7.4. Secret nên được tham chiếu, không viết thẳng vào file

Telegraf cho phép tham chiếu biến môi trường, nhưng biến môi trường vẫn có thể bị lộ qua dump, cấu hình service, crash report hoặc công cụ vận hành tùy quyền OS. Tài liệu Telegraf hỗ trợ **secret store plugins** với dạng tham chiếu `@{store_id:secret_name}`; nên dùng khi triển khai có yêu cầu bảo vệ token/password. Tránh commit password trong `telegraf.conf` và không in file effective đã thay secret vào log chia sẻ.

Nếu sử dụng output InfluxDB 2.x, thay plugin và trường kết nối theo phiên bản:

```toml
[[outputs.influxdb_v2]]
  urls = ["${INFLUX_V2_URL}"]
  token = "${INFLUX_V2_TOKEN}"
  organization = "${INFLUX_V2_ORG}"
  bucket = "${INFLUX_V2_BUCKET}"
```

Đây là đoạn **minh họa output 2.x**, không dùng cùng lúc với `outputs.influxdb` v1 nếu không cố ý dual-write. Trong production, thay token environment bằng secret store hoặc cơ chế secret management thích hợp. Với InfluxDB 3 Core, chọn đúng output v3 theo Telegraf đang chạy và xác thực/database của 3.x; không đổi tên plugin theo suy đoán.

## 8. Triển khai cấu hình dưới systemd, Docker và Kubernetes

### 8.1. systemd: sửa đúng nguồn và restart đúng service

Một gói Linux có thể đặt file server ở `/etc/influxdb/influxdb.conf` (1.x) hoặc dùng unit khác tùy gói. Đọc định nghĩa unit và override:

```bash
systemctl cat influxdb
systemctl show influxdb -p ExecStart -p Environment -p EnvironmentFiles
```

Tên service trong ví dụ là `influxdb`, cần thay nếu gói/edition thực tế dùng tên khác. Nếu unit chỉ định `-config`, hãy chỉnh **tệp mà ExecStart đang dùng**. Nếu unit hoặc EnvironmentFile đặt `INFLUXDB_HTTP_BIND_ADDRESS`, biến đó có thể ghi đè tệp. `systemctl daemon-reload` áp dụng khi **sửa unit/drop-in**; để process nhận config mới thường cần **restart service** theo quy trình bảo trì. `reload` chỉ có tác dụng nếu service/agent có hỗ trợ reload rõ ràng, đừng giả định.

**Lưu ý:** `systemctl cat` có thể tiết lộ đường dẫn và environment; trước khi chia sẻ output hãy lọc secret. Với dịch vụ production, ghi lại cấu hình cũ, thử trên staging, có giám sát lỗi ingest và thời điểm rollback.

### 8.2. Docker: cổng container khác cổng host

Ví dụ khái niệm với InfluxDB 1.x chạy **riêng trong container lab**:

```bash
docker run --rm --name influx1-config-lab \
  -p 127.0.0.1:18086:8086 \
  -e INFLUXDB_HTTP_BIND_ADDRESS=:8086 \
  -v influx1_lab_data:/var/lib/influxdb \
  influxdb:1.8
```

`-p 127.0.0.1:18086:8086` công bố **cổng host 18086** vào **cổng container 8086**. Biến `INFLUXDB_HTTP_BIND_ADDRESS=:8086` chi phối **listener bên trong container**; nếu bind chỉ `127.0.0.1` **bên trong container**, có thể làm container port forwarding không truy cập được như mong đợi. Dùng named volume cho dữ liệu lab để tránh mất khi container bị xóa; không dùng cùng volume đồng thời cho hai server.

**Phân biệt rõ:** Ở lab bare-metal mục 4, server tự bind `127.0.0.1:18086`; trong Docker ví dụ này, server bind `:8086` nội bộ và Docker chuyển tiếp `18086 → 8086`. Dù curl trên host cùng dùng `http://127.0.0.1:18086/ping`, cấu hình nội bộ không giống nhau.

Khi dùng Docker Compose, biến trong `environment:`, file mount và `command:` có thể tương tác theo precedence của **version server trong container**. Sửa `.env`/Compose không tự thay environment của container đang chạy; thường phải **tái tạo container có kiểm soát** để nhận biến mới. Đừng chọn image tag `latest` cho môi trường cần kết quả tái lập; pin phiên bản và theo dõi thay đổi startup/entrypoint khi upgrade.

### 8.3. Kubernetes: ConfigMap, Secret và rollout

Một mẫu tổ chức thường gặp:

```text
ConfigMap       → các tham số không bí mật và template config
Secret/CSI      → token, password, TLS private key
Deployment/Pod  → env, args/command, volume mount và image version
PVC             → dữ liệu bền vững
Service/Ingress → định tuyến network đến đúng listener
```

**Thứ tự áp dụng:** Kubernetes chỉ cấp cấu hình cho process; **InfluxDB hoặc Telegraf** vẫn quyết định file/env/flag nào thắng. Cập nhật ConfigMap được mount có thể hiện trên filesystem với độ trễ tùy cơ chế, nhưng process **không nhất thiết tự reload**. Secret qua environment cũng không tự đổi bên trong process đã khởi động. Thường cần rollout/restart theo cơ chế app, đồng thời bảo đảm dữ liệu nằm trên PVC và readiness/liveness probe trỏ đúng endpoint.

Tránh dùng một ConfigMap chứa toàn bộ credentials chỉ vì dễ kiểm tra; Secret là cơ chế riêng, dù vẫn cần RBAC, encryption at rest khi khả dụng và chính sách đọc secret.

## 9. Kiểm soát cấu hình cho retention, bảo mật, hiệu năng và cảnh báo

### 9.1. Phân nhóm theo mức rủi ro

| Nhóm | Ví dụ setting | Rủi ro nếu sai | Phép kiểm tra sau thay đổi |
|---|---|---|---|
| Network | Bind address, port, TLS endpoint | Agent không kết nối; API bị mở ra mạng không mong muốn | Ping/health đúng endpoint, kiểm tra bind trên host và firewall |
| Bảo mật | HTTP auth, token, secret store | Truy cập không xác thực hoặc mất quyền của collector | Thử request hợp lệ và request không có quyền |
| Lưu trữ | Data dir, WAL dir, object store, volume | Process khởi động với datastore rỗng; thiếu dữ liệu hoặc mất durability | Kiểm tra storage mount, version, query dữ liệu cũ, backup |
| Retention | Enforcement interval ở server; RP/bucket retention riêng | Dữ liệu hết hạn quá sớm hoặc disk đầy | Xem RP/bucket thật, kiểm tra dữ liệu/retention job |
| Agent | Telegraf input/output, URL, batch/flush | Mất mẫu, queue tăng, ghi nhầm bucket/DB | `--test` + write smoke test + query readback |
| Logging | Level, query logging, debug | Chiếm disk, lộ query/payload nhạy cảm | Kiểm tra volume log, lỗi ingest và log redaction |
| Query/resources | Query concurrency, cache, memory | Chậm/hết RAM hoặc ảnh hưởng tenant khác | Benchmark staging, giám sát CPU/RAM/latency |

**Quy tắc vận hành:** Thay đổi địa chỉ listener hoặc auth nên đi cùng kiểm tra Telegraf, Grafana/Kapacitor hoặc hệ thống cảnh báo; cả luồng thu thập→lưu→truy vấn phải hoạt động. Đổi RP/bucket có thể làm dashboard không còn thấy point nếu query đọc nhầm nguồn. Nhấn mạnh cặp **database/RP** của 1.x khác **org/bucket** của 2.x.

### 9.2. Secrets và quyền file

Phân biệt:

- **Nonsecret config**: port, interval, tên database/bucket, tên measurement, đường dẫn data, mức log; có thể quản lý qua Git với review.
- **Secret**: password, token, API key, private key TLS; giữ ngoài Git và không để ở ví dụ production có giá trị thật.
- **Quyền filesystem**: account chạy InfluxDB/Telegraf phải đọc được file config và ghi được data/WAL; không nên cấp quyền ghi rộng cho tất cả user.

Biến environment **thuận tiện**, nhưng không mặc nhiên bí mật: người có quyền đọc định nghĩa service, dump process, Pod spec hoặc crash dump có thể nhìn thấy tùy nền tảng. Khi rotate token, cần đảm bảo process/agent thực sự nhận token mới rồi xác minh read/write; xoay secret trong secret manager **không đảm bảo** các kết nối đang chạy tự thay.

### 9.3. Cấu hình phải có khả năng đối chiếu và rollback

Mẫu thay đổi an toàn:

1. Ghi **version server/Telegraf**, release image, nơi chạy, config file path, biến/cờ và port/endpoint hiện tại.
2. Chụp snapshot cấu hình **đã loại secret** và backup dữ liệu theo chính sách.
3. Thay **một nhóm setting** có lý do rõ ràng; review thay đổi (diff) ở file/manifest.
4. Kiểm tra syntax/cờ bằng công cụ của đúng phiên bản; trên staging, thử start và đo ảnh hưởng.
5. Triển khai có kiểm soát, restart/recreate khi cần; kiểm tra listener và quyền, quan sát lỗi query/write, queue của Telegraf, disk/RAM.
6. Nếu lỗi, quay về cấu hình/version đã kiểm chứng và khôi phục đường ingest; đừng dùng rollback config để che giấu việc dữ liệu đã bị xóa hoặc ghi sai.

Tránh đổi đồng thời đường dẫn data, phiên bản engine, cơ chế xác thực và retention trong cùng một bước không có kế hoạch phục hồi: sẽ khó xác định nguyên nhân khi dữ liệu biến mất.

## 10. Chẩn đoán lỗi: file đúng nhưng dịch vụ vẫn sai

| Triệu chứng | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| Sửa `bind-address` nhưng server vẫn nghe cổng cũ | Process chưa restart; environment/flag đang override; sửa nhầm file | PID, ExecStart, file path, env của **process đang chạy**, cổng thực |
| `influxd` 1.x không đọc file mới | `-config` khác đường dẫn, `INFLUXDB_CONFIG_PATH` chọn file khác | Lệnh khởi động và log; xác minh path file 1.x |
| InfluxDB 2.x bỏ qua `config.toml` | `INFLUXD_CONFIG_PATH` trỏ tới **file** thay vì thư mục, tên file sai hoặc working directory khác | Kiểm tra thư mục chứa `config.*` và startup logs |
| InfluxDB 3 Core chạy trực tiếp không thấy TOML có tác dụng | Chỉ launcher systemd của gói chuyển TOML thành env; `serve` không tự đọc TOML | Kiểm tra đúng unit/package, biến và cờ được truyền |
| Telegraf `--test` in metric nhưng dashboard không có dữ liệu | `--test` **không gọi output**, DB/RP chưa tồn tại, URL/permission sai | Thử `--once` trên lab, xem lỗi output rồi query readback |
| Telegraf parse TOML thất bại | Biến `${VAR}` chưa có, quote sai kiểu, plugin bị tách qua nhiều file | Kiểm tra env của service, file TOML độc lập, tránh in secret |
| Thêm `config-directory` làm metric xuất hiện hai lần | Có hai output hoặc input trùng ở nhiều `*.conf` | Rà danh sách plugin và file thực sự nạp |
| Docker mở `-p` nhưng curl lỗi | Server trong container bind sai IP/port, health chưa lên, firewall | Phân biệt host port với container port, xem logs |
| API từ ngoài truy cập được dù muốn chỉ nội bộ | Bind mọi interface `:8086` và publish cổng rộng | Chọn địa chỉ bind/firewall/network policy và TLS phù hợp |
| Cảnh báo mất dữ liệu sau đổi RP/bucket | Telegraf ghi vào nơi mới, dashboard/query đọc nơi cũ | Đối chiếu URL + DB/RP hoặc org/bucket + credential |
| Đổi data dir, server bắt đầu với DB rỗng | Đường dẫn hoặc volume mới nhưng dữ liệu cũ không được migrate | Dừng trước khi sửa, kiểm tra mount và backup, tránh xóa data dir cũ |

### 10.1. Một chuỗi kiểm tra tối thiểu

Theo đúng phiên bản server:

```text
[1] Process nào đang chạy? Binary và version nào?
        |
[2] Process đọc file nào? Environment nào? Có flag override?
        |
[3] Listener/health có đúng địa chỉ/cổng và auth không?
        |
[4] Telegraf --test có mẫu đo hợp lệ không?
        |
[5] Thử một write có kiểm soát; API có nhận không?
        |
[6] Query đọc lại đúng DB/RP hoặc bucket chưa?
        |
[7] Dashboard/alert nhận dữ liệu mới, không bị stale?
```

Đừng dùng `--test` của Telegraf làm bằng chứng write đã thành công. Ngược lại, chỉ thấy `/ping` trả 204 cũng chưa chứng minh schema, quyền ghi, retention hay query từ dashboard đã đúng.

## 11. Bài tập củng cố có lời giải

### Bài 1 — Xác định nguồn thắng trong InfluxDB OSS 1.x

File `/etc/influxdb/lab.conf` chứa:

```toml
[http]
  bind-address = "127.0.0.1:18086"
```

Process chạy:

```bash
INFLUXDB_HTTP_BIND_ADDRESS=127.0.0.1:18087 \
  influxd -config /etc/influxdb/lab.conf
```

**Câu hỏi:** HTTP listener là gì? `-config` có làm giá trị trong file thắng environment không?

**Đáp án:** `127.0.0.1:18087`, vì biến `INFLUXDB_HTTP_BIND_ADDRESS` ghi đè setting trong file. `-config` chỉ **chọn** file được đọc; không vô hiệu hóa override từ environment.

### Bài 2 — Xác định nguồn thắng trong InfluxDB OSS 2.x

`config.toml` của 2.x đặt `http-bind-address = "127.0.0.1:18086"`. Environment `INFLUXD_HTTP_BIND_ADDRESS=127.0.0.1:18087`. Process chạy `influxd --http-bind-address=127.0.0.1:18088`.

**Đáp án:** `127.0.0.1:18088` vì **flag > environment > file**. Nếu bỏ flag, giá trị có hiệu lực là 18087. Cần nhớ `INFLUXD_CONFIG_PATH` của 2.x trỏ tới **thư mục** chứa `config.*`.

### Bài 3 — Phân biệt TOML của InfluxDB 3 Core

Một kỹ thuật viên tạo `/etc/influxdb3/influxdb3-core.conf`, rồi chạy binary `influxdb3 serve` bằng tay ngoài systemd và không thấy giá trị trong file được áp dụng.

**Đáp án:** Trong mô hình đã được tài liệu hóa của InfluxDB 3 Core, file TOML của gói DEB/RPM được **systemd launcher** đọc và chuyển thành `INFLUXDB3_*`. `serve` chạy trực tiếp không tự parse file đó. Cần kiểm tra launcher/unit, hoặc truyền biến `INFLUXDB3_*`/flag tường minh. Kiểm tra lại thay đổi tên option trên phiên bản đang chạy (đặc biệt từ 3.11.0).

### Bài 4 — Telegraf “thu thập thành công” mà không có metric trong InfluxDB

`telegraf --config ./telegraf.conf --test` in CPU ra stdout, nhưng query `SELECT * FROM "cpu"` không có point. Bạn có thể kết luận output InfluxDB lỗi không?

**Đáp án:** **Chưa thể**, vì `--test` không chạy output. Sau khi xác minh URL, database/RP, credential và môi trường lab, thử `--once` để thực sự write; đọc log lỗi và query đúng nơi lưu cùng khoảng thời gian. Không suy rằng dòng CPU hiển thị = một HTTP write thành công.

### Bài 5 — Tìm lỗi trong một thay đổi production

Một kỹ sư thay `[http] auth-enabled=true` trong file InfluxDB 1.x, nhưng không restart. Đồng thời token Telegraf được cập nhật trong một biến ở shell cá nhân, còn service Telegraf khởi chạy bởi systemd.

**Đáp án:** Có hai nguồn lệch: server vẫn chạy với cấu hình cũ cho tới khi process nhận cấu hình mới qua restart/quy trình phù hợp; Telegraf service không thừa hưởng biến từ shell cá nhân. Cần sửa **đúng file/EnvironmentFile/service manager**, chuẩn bị account trước khi bật auth, triển khai/restart có kiểm soát, xác minh yêu cầu không có quyền bị từ chối và collector có quyền ghi vẫn hoạt động.

### Bài 6 — Cấu hình nào ảnh hưởng TTL thực tế?

Một người đổi `INFLUXDB_RETENTION_CHECK_INTERVAL` từ 30m thành 5m rồi kỳ vọng mọi số liệu CPU chỉ còn lưu 5 phút. Tại sao kết luận sai?

**Đáp án:** Biến này chỉ chỉnh **chu kỳ thực thi kiểm tra retention** trong 1.x, không sửa `DURATION` của RP. TTL được quyết định bởi retention policy áp dụng cho measurement ở database đó; việc xóa theo shard group và lịch kiểm tra cũng không chính xác từng point tới giây. Phải xem `SHOW RETENTION POLICIES ON "database"` và thiết kế RP thích hợp.

## 12. Checklist ứng dụng và tài liệu tham khảo

Trước khi đánh dấu một thay đổi cấu hình là hoàn thành, xác nhận:

- [ ] Đã ghi **binary/edition/version** của server, CLI, Telegraf và container image.
- [ ] Xác định **tệp nào được nạp**, environment của **process nào**, cờ startup nào đang ghi đè.
- [ ] Cấu hình được quản lý tập trung, secrets nằm ngoài source control và có phương án rotate.
- [ ] Listener, network, TLS, auth và quyền query/write phù hợp môi trường dev/prod.
- [ ] DB/RP (1.x), org/bucket (2.x) hoặc database/table (3.x) được định tuyến đúng.
- [ ] Storage có quyền ghi, bền vững/backup được; thay đổi data/WAL không làm server dùng nhầm datastore rỗng.
- [ ] Telegraf `--test` PASS, **write smoke test** PASS, query readback PASS, dashboard/alert có dữ liệu **mới**.
- [ ] Có người chịu trách nhiệm, diff cấu hình, giám sát sau thay đổi và đường rollback.

Tài liệu chính thức để tra cứu đúng theo phiên bản:

1. [InfluxDB OSS v1 — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — `influxdb.conf`, `INFLUXDB_CONFIG_PATH`, `-config`, mapping `INFLUXDB_*` và default.
2. [InfluxDB OSS v1 — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — bật `auth-enabled` và chuẩn bị quyền.
3. [InfluxDB OSS v1 — Manage databases and retention policies](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — phân biệt cấu hình server và thời hạn lưu thực tế của RP.
4. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — cấu trúc `config.*`, `INFLUXD_CONFIG_PATH` và thứ tự ưu tiên CLI/env/file.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `INFLUXDB3_*`, cờ `serve`, TOML qua systemd và thay đổi tên option.
6. [InfluxDB 3 Core — `influxdb3 serve`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/serve/) — node ID, object store, data directory và flags.
7. [Telegraf — Configure Telegraf](https://docs.influxdata.com/telegraf/v1/configuration/) và [Configuration file](https://docs.influxdata.com/telegraf/v1/configuration/file/) — TOML, file location, `--config-directory`.
8. [Telegraf — Environment variables](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — nội suy `${VAR}`, nháy theo kiểu TOML, bảo vệ secret.
9. [Telegraf — Commands and flags](https://docs.influxdata.com/telegraf/v1/commands/) — `--test` không gửi output, `--once` ghi output.
