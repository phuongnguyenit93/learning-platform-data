# Tự động hóa khởi tạo lặp lại an toàn và quản lý cấu hình giữa các môi trường

> **Chương:** Quản trị tài nguyên  
> **Phạm vi:** Quản lý InfluxDB cho metrics hệ thống, dữ liệu cảm biến và sự kiện qua môi trường phát triển, kiểm thử và sản xuất. Bài tập trung vào **idempotent provisioning**, cấu hình có kiểm soát, bí mật xác thực, phát hiện sai lệch (*configuration drift*) và khác biệt giữa InfluxDB 1.x, 2.x và 3.  
> **Đối tượng thực hành:** InfluxDB OSS 1.x, OSS 2.x và **InfluxDB 3 Core** tự vận hành. Enterprise và các dịch vụ Cloud có workflow riêng về token, quota, retention, API và bảo đảm vận hành. Mọi ví dụ phải đối chiếu **phiên bản cụ thể** trước khi dùng trong production.

## 1. Mục tiêu và vấn đề cần giải quyết

Giả sử một nhóm triển khai hạ tầng đo CPU, điện năng của nhà máy và sự kiện cảnh báo trên ba môi trường:

- **dev:** kỹ sư thử schema, truy vấn và plugin Telegraf.
- **staging:** mô phỏng dữ liệu, retention và kết nối gần giống production.
- **prod:** nhận dữ liệu thật, có chính sách an toàn, lưu giữ, backup và giám sát.

Nhóm viết một script “khởi tạo InfluxDB” rồi chạy lại khi deploy. Lần đầu script thành công; lần sau nó có thể báo “database already exists”, tạo lại token không ai lưu, ghi đè cấu hình, thay retention làm dữ liệu hết hạn sớm, hoặc vô tình dùng credential production trên dev.

Sau bài này, người học có thể:

1. Phân biệt **bootstrap một lần**, **reconciliation có thể chạy lặp lại**, **migration dữ liệu** và **cập nhật cấu hình runtime**.
2. Mô tả chu trình **đọc trạng thái → so với cấu hình mong muốn → tạo nếu thiếu → xác minh → báo drift** và áp dụng để tránh tác động ngoài ý muốn.
3. Thiết kế một bản khai báo chung cho các môi trường, nhưng **tách giá trị biến thiên, endpoint, credential, retention, data volume và quyền truy cập**.
4. Dùng đúng tài nguyên quản trị theo đời InfluxDB: **database/retention policy** ở v1, **organization/bucket/token** ở v2, **database/admin token** ở v3 Core.
5. Triển khai một ví dụ script tạo database trên **InfluxDB 3 Core** theo cách *create-if-absent*, không coi lỗi xác thực hoặc lỗi mạng là “tài nguyên chưa tồn tại”.
6. Lập quy trình CI/CD gồm lint, kiểm tra sai lệch, dry-run/plan, triển khai theo môi trường, xác minh kết quả, audit và rollback có dữ liệu.

**Nguyên tắc chính:** Một tác vụ an toàn khi chạy lặp lại cần **cho cùng kết quả trạng thái đích khi đầu vào không đổi**, không tạo thêm tài nguyên hay làm mất dữ liệu; khi thấy khác biệt chưa được phép xử lý, nó phải **dừng với lỗi rõ ràng**.

## 2. Năm khái niệm quản trị khác nhau

| Khái niệm | Ý nghĩa | Ví dụ trên InfluxDB |
|---|---|---|
| **Bootstrap** | Khởi tạo hệ thống từ trạng thái trống | Tạo user/org/bucket/operator token đầu tiên |
| **Provisioning** | Cấp tài nguyên mong muốn | Tạo database mới, bucket, RP, credential có phạm vi thích hợp |
| **Reconciliation** | Chạy lại để đưa trạng thái thực về trạng thái mong muốn | “Nếu bucket tồn tại đúng retention thì không tạo thêm; nếu thiếu thì tạo” |
| **Migration** | Thay đổi cấu trúc, dữ liệu hoặc phụ thuộc ứng dụng có lộ trình | Chuyển Flux tasks v2 thành SQL/jobs v3; chuyển bucket/database có retention mới |
| **Configuration drift** | Trạng thái thực khác bản khai báo được chấp thuận | Bucket prod là 7 ngày nhưng Git quy định 90 ngày |

**Idempotent** không có nghĩa “thêm `|| true` vào mọi lệnh”. Ví dụ tạo bucket lần thứ hai mà nhận HTTP `409 Conflict` chỉ là một tín hiệu; nếu bucket đó tồn tại nhưng đang giữ dữ liệu **1 ngày thay vì 90 ngày**, coi `409` là thành công sẽ che giấu drift rất nguy hiểm.

### 2.1. Phân tách mong muốn, thực tế và sự khác biệt

~~~mermaid
flowchart TD
  A["Desired state<br/>Git / cấu hình đã review"] --> C["Validate input và version"]
  B["Observed state<br/>API/CLI của instance đích"] --> D["Diff theo định danh + thuộc tính"]
  C --> D
  D --> E{"Trạng thái?"}
  E -->|"Chưa có"| F["Create với giá trị được phê duyệt"]
  E -->|"Đã có, đúng"| G["No-op"]
  E -->|"Có, khác"| H["Fail và tạo kế hoạch thay đổi riêng"]
  E -->|"Không đọc được/không chắc"| H
  F --> I["Readback và validate postcondition"]
  G --> I
  I --> J{"Khớp desired?"}
  J -->|Có| K["Audit và kết thúc"]
  J -->|Không| H
~~~

Ba kết quả thông thường của một reconcile run:

- **CREATED:** tài nguyên thực sự chưa có, được tạo và kiểm tra lại.
- **UNCHANGED:** tài nguyên tồn tại và **thuộc tính quan trọng** khớp; không cần ghi gì.
- **DRIFT/BLOCKED:** khác cấu hình, mất quyền, API trả lỗi, hoặc không đọc được thông tin để chứng minh an toàn.

Thực tế còn có **UPDATED** khi thay đổi đã được phê duyệt và sản phẩm hỗ trợ cập nhật an toàn. Bài này chủ động tách cập nhật retention/role/schema khỏi quy trình “ensure exists” vì chúng có thể thay đổi dữ liệu, chi phí hoặc tính sẵn sàng.

## 3. Bản đồ tài nguyên theo thế hệ InfluxDB

| Tác vụ | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
|---|---|---|---|
| Khởi tạo ban đầu | `influxd`; tạo admin user, database và RP | Setup user, organization, bucket, initial operator token | Khởi chạy `influxdb3 serve`; tạo operator token hoặc nạp offline admin token |
| Nơi lưu dữ liệu | `database` + `retention policy` | `organization` + `bucket` | `database` chứa các tables |
| CLI đọc trạng thái | `influx` và InfluxQL `SHOW DATABASES`, `SHOW RETENTION POLICIES` | `influx` v2: `influx bucket list`, `influx org list`, `influx auth list` | `influxdb3 show databases`, `influxdb3 show tokens`, `influxdb3 show retention` theo release |
| Tạo mới | `CREATE DATABASE`, `CREATE RETENTION POLICY` | `influx bucket create` hoặc API v2 | `influxdb3 create database` hoặc API `POST /api/v3/configure/database` |
| Xác thực | Admin/user/password nếu bật auth | Operator token và tokens có phạm vi quyền | Operator/admin token; cơ chế tài nguyên theo khả năng từng version |
| Cấu hình server | Config file + `INFLUXDB_*` environment | `influxd` flags / config / `INFLUXD_*`; Docker init env | `influxdb3 serve` flags / `INFLUXDB3_*`; object store/volume |
| Endpoint ghi điển hình | `/write?db=...` | `/api/v2/write?org=...&bucket=...` | `/api/v3/write_lp?db=...`; có write compatibility APIs |
| Truy vấn | InfluxQL | Flux; InfluxQL compatibility có DBRP mapping | SQL và InfluxQL; **không có Flux native** |

**Đừng dùng chung một reconciler tài nguyên cho cả ba đời.** Có thể chia sẻ nguyên tắc, dữ liệu đầu vào và quy trình phê duyệt, nhưng từng adapter phải hiểu loại tài nguyên, API, authentication, lifetime và giới hạn thực.

### 3.1. Bootstrap không tương đương “chạy init env ở mọi lần start”

Trên **InfluxDB OSS 2.x Docker**, các biến như:

~~~text
DOCKER_INFLUXDB_INIT_MODE=setup
DOCKER_INFLUXDB_INIT_USERNAME=...
DOCKER_INFLUXDB_INIT_PASSWORD=...
DOCKER_INFLUXDB_INIT_ORG=...
DOCKER_INFLUXDB_INIT_BUCKET=...
DOCKER_INFLUXDB_INIT_ADMIN_TOKEN=...
~~~

phục vụ **setup lần đầu trên instance/volume chưa setup**. Khi volume đã có dữ liệu, đổi `DOCKER_INFLUXDB_INIT_BUCKET` không biến bucket cũ thành bucket mới. API `GET /api/v2/setup` trả `allowed=true` khi có thể onboarding; nếu `false`, tác vụ bootstrap phải bỏ qua và dùng API quản trị đã được xác thực.

Trên **InfluxDB 3 Core**, lần đầu có thể dùng `influxdb3 create token --admin`. Để tự động hóa không cần mở endpoint bootstrap không có token qua mạng, có thể **tạo offline admin-token file** một lần, lưu bí mật an toàn rồi cho server đọc qua `--admin-token-file` (theo version hỗ trợ).

**Không sinh operator token mới ở mỗi lần deploy.** Token trả ra tại lúc tạo cần được lưu và quản lý như một secret lâu dài; quy trình tạo lại có thể thay đổi khả năng truy cập của clients.

## 4. Thiết kế cấu hình chuẩn giữa dev, staging và prod

Trong repository cấu hình của một dự án giả định, tổ chức thông tin thành:

~~~text
infra/
  influxdb/
    base.yaml             # hợp đồng tài nguyên chung, không chứa secret
    dev.yaml              # host, retention, database của dev
    staging.yaml          # cấu hình staging
    prod.yaml             # cấu hình production
    README.md             # quy trình review, rollback, ownership
  telegraf/
    telegraf.conf.tmpl    # template cấu hình agent
~~~

**Đây là sơ đồ minh họa**, không yêu cầu tạo các file này trong bài học hiện tại. Một ví dụ dữ liệu cấu hình mang tính khai báo:

~~~yaml
# base.yaml — mô hình công cụ quản trị tự xây, KHÔNG phải config server InfluxDB
service: DATABASE_ENGINE_TIME_SERIES_INFLUXDB
engine: influxdb3
edition: core
database:
  schema_mode: implicit
  name_prefix: sensor_metrics
  retention: 30d
  tags:
    - site
    - device_id
  fields:
    temperature_c: float
    humidity_pct: float
auth:
  secret_ref: secret-manager/influxdb3/admin
  store_plaintext_in_git: false
~~~

Và cấu hình môi trường:

~~~yaml
# dev.yaml — chỉ override những giá trị đã được cho phép
environment: dev
endpoint: http://127.0.0.1:18181
database:
  name: sensor_metrics_dev
  retention: 7d
storage:
  backend: file
  volume_ref: influx3-dev-data
~~~

~~~yaml
# prod.yaml — giá trị minh họa, không phải secret thật
environment: prod
endpoint: https://influx3.example.internal
database:
  name: sensor_metrics_prod
  retention: 90d
storage:
  backend: s3
  bucket_ref: secret-manager/influxdb3/prod/object-bucket
auth:
  secret_ref: secret-manager/influxdb3/prod/admin
~~~

Không nên gộp YAML minh họa trên vào `influxdb3 serve` và chờ server đọc được: đây là **desired-state format cho một controller/script tùy biến**; controller phải chuyển đúng các trường thành lệnh/API/flag hợp lệ cho engine.

### 4.1. Cái gì cần giống nhau và cái gì cần tách?

| Thành phần | Dùng chung hay riêng? | Lý do |
|---|---|---|
| Định nghĩa tag/field, unit, timestamp precision | **Chung**, kiểm thử nhất quán | Tránh schema conflict và dashboard khác kết quả |
| API/version/edition | Khai báo rõ **từng môi trường** | Đừng thử Flux trên Core hay SQL v3 trên v2 |
| Retention | **Riêng**, có review và mức tối thiểu an toàn | Dev ngắn hơn, prod phải đáp ứng nhu cầu báo cáo |
| Database/bucket name | **Riêng** theo môi trường | Hạn chế ghi nhầm dữ liệu, token và dashboard |
| Host/port/region/object store | **Riêng** | Năng lực mạng, data locality, chi phí và HA khác nhau |
| Users, passwords, tokens, TLS keys | **Riêng và lấy từ secret manager** | Không tái sử dụng quyền production ở dev |
| Telegraf input schema và parsing | **Chung** ở template | Chuẩn hóa tags/fields, giảm drift |
| Telegraf output URL/token/database | **Riêng** | Ghi đúng target bằng quyền tối thiểu |
| Backup/restore và alerting thresholds | Có chính sách chung, giá trị **riêng** | SLO, lưu giữ và khả năng khôi phục khác nhau |

**Không dùng cùng một cluster và chỉ đổi tên database để giả vờ đã cô lập dev/prod** khi yêu cầu bảo mật, dữ liệu hoặc SLO đòi hỏi cách ly. Cân nhắc tách instance, network, IAM và object-store namespace.

### 4.2. Cấu hình có phân lớp, có schema và có dấu vết

Một pipeline cấu hình nên thực hiện:

1. Tải **base** và overlay đúng môi trường.
2. Validate cú pháp YAML, các khóa cho phép và version/edition; reject field lạ (ví dụ `schema_mode: explicit` ở Core nếu release không hỗ trợ).
3. Validate tên database, retention, port và URL; reject giá trị trống, 0-day retention ngoài ý muốn, tên không hợp lệ.
4. Resolve **secret references** ở runtime qua secret manager, không commit token hoặc in ra log/diff.
5. Tạo **plan** có thông tin *create/no-op/drift* với đầy đủ thuộc tính **không nhạy cảm**.
6. Gắn version/digest image, commit SHA và mã thay đổi (change ID) vào nhật ký triển khai.

Nên có schema JSON Schema hoặc kiểm thử cấu hình tương đương để phát hiện sai tên khóa như `retenion` (thiếu chữ `t`); nếu không, một default “giữ vô hạn” có thể âm thầm được dùng.

## 5. Quy tắc idempotent và fail-closed

### 5.1. Đừng dùng lỗi API để suy tài nguyên không tồn tại

| Phản hồi | Có thể hiểu | Hành vi tự động hóa đúng |
|---|---|---|
| `200 OK` từ list/get | Đọc được trạng thái | Parse đúng schema, so sánh tên và thuộc tính |
| `201 Created`/`200 OK` từ create (tùy API) | Request tạo có thể thành công | **Đọc lại** để xác minh postcondition |
| `409 Conflict` từ create | Tên đã tồn tại, hoặc race với job khác | Readback và so desired, không tự coi là success |
| `401 Unauthorized` | Token sai/hết hạn | **Dừng**, không thử bootstrap admin mới |
| `403 Forbidden` | Token thiếu quyền | **Dừng**, không nâng quyền tự động |
| `400 Bad Request` | Sai tên/retention/schema/định dạng | **Dừng**, sửa desired state, không retry vô hạn |
| `404 Not Found` từ endpoint chưa xác minh | Sai route/edition/host hoặc resource vắng mặt | Chỉ kết luận resource vắng mặt nếu **đó là API tra cứu resource** đã xác thực |
| `429/5xx/timeouts` | Throttling hoặc server/network lỗi | Backoff có giới hạn; GET lại trước khi thử POST tạo lần nữa |

**Nhất quán khi chạy cạnh tranh:** Hai job có thể cùng thấy “không tồn tại” rồi cùng POST create. Nếu một job gặp `409`, nó phải **tra cứu trạng thái cuối** và đối chiếu định nghĩa; không tạo tên có hậu tố ngẫu nhiên để né xung đột.

### 5.2. Thuộc tính nào phải so sánh?

Không đủ để kiểm tra “database/bucket name tồn tại”. Tùy engine, cần đọc:

- **Tên + container/namespace:** database ở đúng instance, bucket gắn đúng organization.
- **Retention** và default RP; đặc biệt quan trọng vì liên quan đến dữ liệu có thể bị xóa.
- **Schema mode và giới hạn edition:** không tự chuyển implicit ↔ explicit.
- **Quyền token/role:** ingest chỉ được ghi nơi cần, dashboards đọc đúng scope.
- **Endpoint/TLS** và nơi lưu dữ liệu (`object store`, volume, node ID) không bị đổi âm thầm.
- **Trạng thái triển khai:** phiên bản server, image digest, số container/nodes, health checks.

Nếu API bản hiện tại không cung cấp thuộc tính quan trọng để so sánh, **không kết luận UNCHANGED**. Thay vào đó cần một bước xác minh quản trị khác hoặc báo `UNKNOWN/DRIFT_REVIEW_REQUIRED`.

## 6. Nhánh A — InfluxDB 1.x: tạo database và retention policy lặp lại

InfluxDB 1 OSS dùng InfluxQL và `/query` với đối tượng **database → retention policy → measurement**. Ví dụ này giả định đang có CLI `influx` v1 truy cập được server; khi auth bật, phải cung cấp credential admin thích hợp.

### 6.1. Quy trình quản trị khuyến nghị

~~~text
desired:
  database: plant_v1
  retention_policy: raw_30d
  duration: 30d
  replication: 1
  make_default: true

read:
  SHOW DATABASES
  SHOW RETENTION POLICIES ON "plant_v1"

act:
  nếu chưa có database → CREATE DATABASE "plant_v1"
  nếu chưa có RP       → CREATE RETENTION POLICY ...
  nếu cả hai đã đúng   → no-op
  nếu RP lệch duration/default → dừng và báo drift để review

verify:
  SHOW RETENTION POLICIES ON "plant_v1"
~~~

Các lệnh InfluxQL dành riêng cho v1:

~~~sql
SHOW DATABASES;
CREATE DATABASE "plant_v1";

SHOW RETENTION POLICIES ON "plant_v1";
CREATE RETENTION POLICY "raw_30d"
  ON "plant_v1" DURATION 30d REPLICATION 1 DEFAULT;

SHOW RETENTION POLICIES ON "plant_v1";
~~~

**Không chạy nguyên khối mỗi lần** nếu database/RP đã tồn tại. Script/controller cần chạy `SHOW` trước, parse **đúng tên**, so attributes, chỉ gọi `CREATE` khi thiếu. Theo tài liệu v1, tạo RP cùng tên và thuộc tính giống nhau có thể được chấp nhận; tạo cùng tên nhưng thuộc tính khác gây lỗi. Không dùng đặc điểm này thay việc so retention/default.

InfluxDB 1 hỗ trợ `ALTER RETENTION POLICY`, nhưng thay retention/default là thay đổi hành vi dữ liệu: chỉ thực hiện trong **change workflow** đã phê duyệt, kèm backup/rollback và đánh giá dữ liệu bị hết hạn.

### 6.2. Kiểm soát cấu hình server v1

V1 cấu hình qua file `influxdb.conf` hoặc biến `INFLUXDB_*`. **Environment override giá trị tương ứng trong config file**; nếu cả hai nơi có cấu hình khác nhau, đọc mỗi file sẽ không cho biết runtime thực sự dùng gì.

Ví dụ:

~~~toml
# Mảnh của influxdb.conf, không phải cấu hình v2/v3
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
~~~

Tương đương phần auth có thể được override bằng `INFLUXDB_HTTP_AUTH_ENABLED`. Đối với prod, quản trị thêm TLS, user/admin, quyền read/write, bảo vệ backup và vị trí lưu dữ liệu; không để script bootstrap tự bật/tắt auth mỗi lần deploy.

## 7. Nhánh B — InfluxDB OSS 2.x: setup một lần, quản trị bucket lặp lại

Trên v2, **user, organization, bucket và initial operator token** được tạo khi onboarding. Docker `DOCKER_INFLUXDB_INIT_MODE=setup` phù hợp cho volume **chưa từng setup**, không phải cơ chế reconciliation cho mọi lần restart.

### 7.1. Phân biệt lần đầu và các lần sau

~~~bash
# InfluxDB OSS v2: đây là kiểm tra thông tin setup, chỉ đọc.
curl --silent --show-error --fail \
  'http://127.0.0.1:28086/api/v2/setup'
~~~

Ví dụ body trả về:

~~~json
{"allowed": false}
~~~

- `allowed: true` → instance chưa onboarding, cần **quy trình setup một lần** với token/user/organization theo phương thức đã kiểm soát.
- `allowed: false` → instance đã setup; chỉ dùng các CLI/API quản trị có xác thực.
- Không được hiểu **lỗi mạng, 401 hoặc JSON sai** thành `allowed: true`. Dừng và báo người vận hành.

Sau bootstrap, ví dụ cần bảo đảm bucket `sensor_metrics_dev` có retention 7 ngày trong organization `plant_dev`:

~~~bash
# CLI v2, ví dụ môi trường lab; token được cấp qua secret manager.
export INFLUX_HOST='http://127.0.0.1:28086'
export INFLUX_ORG='plant_dev'
# INFLUX_TOKEN được inject từ secret store, không viết literal token vào file.

# 1. Đọc trước; --json giúp đối chiếu tên, orgID, id và retentionRules.
influx bucket list \
  --org "$INFLUX_ORG" \
  --name sensor_metrics_dev \
  --json

# 2. CHỈ nếu bucket thực sự chưa có và host/org đã xác minh:
influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_metrics_dev \
  --retention 7d

# 3. Đọc lại và so retention/organization:
influx bucket list --org "$INFLUX_ORG" \
  --name sensor_metrics_dev --json
~~~

**Các lệnh trên minh họa từng bước của reconciler; không dán chạy cả ba bước khi bucket đã có.** Bucket v2 có một **bucket ID**; khi cập nhật thuộc tính bằng `influx bucket update`, công cụ cần ID, không phải chỉ tên. Nếu phát hiện bucket có retention khác, chạy reconcile chuẩn nên báo **DRIFT** để review, tránh tự đổi retention production.

### 7.2. Cấu hình giữa môi trường

| Trường | dev | staging | prod |
|---|---|---|---|
| Organization | `plant_dev` | `plant_staging` | `plant_prod` |
| Bucket | `sensor_metrics_dev` | `sensor_metrics_staging` | `sensor_metrics_prod` |
| Retention ví dụ | 7d | 30d | 90d |
| Token | Secret ref dev | Secret ref staging | Secret ref prod |
| API query | Flux v2 | Flux v2 | Flux v2 |

**Chú ý:** Cloud (TSM) cũng dùng org/bucket/token nhưng không chạy Docker onboarding trên tenant Cloud. Cloud Serverless là sản phẩm v3 dùng khái niệm bucket và API khác; không thay host là có thể tái sử dụng mọi bước quản trị v2.

## 8. Nhánh C — InfluxDB 3 Core: API reconcile database an toàn

Trên InfluxDB 3 Core, database không có retention policy v1 riêng; measurement thành **table** qua line protocol, queries dùng SQL/InfluxQL. Ta dùng admin token đã được **cấp một lần** và API v3 để đảm bảo **sự tồn tại** của database. Phần so sánh retention và schema mode là bước xác nhận riêng trước khi tuyên bố đã đạt toàn bộ desired state.

### 8.1. Tiền đề của ví dụ

- Server **InfluxDB 3 Core** đã chạy ở `http://127.0.0.1:18181` trên máy lab (container port là `8181`).
- Admin token đã tạo; biến `INFLUXDB3_AUTH_TOKEN` được cung cấp ở runtime qua secret store.
- Có `curl`, `jq` và Bash. Ví dụ hướng đến **Linux/macOS/WSL Bash**, không phải PowerShell nguyên bản.
- Desired database `sensor_metrics_dev`, retention `7d`. Tên/retention chỉ là ví dụ, không tự đưa sang prod.
- API Core `GET /api/v3/configure/database?format=json` trả danh sách tên database theo schema có mảng `databases`. Dùng đúng release có API này; với bản khác, đổi adapter theo docs chính thức.

### 8.2. Script *create-if-absent*, kiểm tra lỗi đầy đủ

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${INFLUXDB3_AUTH_TOKEN:?Missing admin token}"
: "${INFLUXDB3_HOST_URL:?Missing host}"
: "${TARGET_DB:?Missing database name}"
: "${TARGET_RETENTION:?Missing desired retention}"

# Chọn tập tên/duration đơn giản và an toàn cho lab.
[[ "$TARGET_DB" =~ ^[A-Za-z0-9][A-Za-z0-9_-]*$ ]] || {
  echo "Invalid database name" >&2; exit 2;
}
[[ "$TARGET_RETENTION" =~ ^[1-9][0-9]*(h|d|w)$ ]] || {
  echo "Invalid retention; expected e.g. 7d" >&2; exit 2;
}

base="${INFLUXDB3_HOST_URL%/}"
endpoint="$base/api/v3/configure/database"

list_databases() {
  curl --silent --show-error --fail \
    --get "$endpoint" \
    --data-urlencode "format=json" \
    --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
}

before="$(list_databases)" || {
  echo "Cannot read server state: STOP" >&2; exit 3;
}
printf '%s' "$before" | jq -e '.databases | type == "array"' >/dev/null || {
  echo "Unexpected database API response: STOP" >&2; exit 3;
}

if printf '%s' "$before" |
   jq -e --arg db "$TARGET_DB" \
     '.databases | index($db) != null' >/dev/null; then
  echo "EXISTS: $TARGET_DB"
else
  payload="$(jq -nc \
    --arg db "$TARGET_DB" \
    --arg retention "$TARGET_RETENTION" \
    '{db: $db, retention_period: $retention, schema_mode: "implicit"}')"
  curl --silent --show-error --fail \
    --request POST "$endpoint" \
    --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
    --header "Content-Type: application/json" \
    --data "$payload" >/dev/null || {
    echo "Create request failed; read back before retrying" >&2; exit 4;
  }
  echo "CREATED: $TARGET_DB"
fi

after="$(list_databases)" || exit 5
printf '%s' "$after" |
  jq -e --arg db "$TARGET_DB" \
    '.databases | index($db) != null' >/dev/null || {
  echo "Database not visible after reconciliation" >&2; exit 5;
}
echo "EXISTENCE_VERIFIED: $TARGET_DB"
~~~

Thiết lập biến trước khi chạy **script giả định được lưu trong repo công cụ riêng**:

~~~bash
export INFLUXDB3_HOST_URL='http://127.0.0.1:18181'
export TARGET_DB='sensor_metrics_dev'
export TARGET_RETENTION='7d'

# Inject INFLUXDB3_AUTH_TOKEN bằng secret manager.
# Ví dụ: bash ./ensure-influxdb3-database.sh
~~~

**Phạm vi chính xác của script:** Nó chứng minh **database tồn tại** và chỉ tạo khi thiếu. Nó **chưa chứng minh** retention/schema mode của database đã tồn tại khớp desired. Một pipeline an toàn phải thêm bước **đọc retention/config thực tế**, so sánh rồi mới chuyển trạng thái cuối thành **CONVERGED**. Không gắn nhãn “hoàn toàn idempotent về mọi thuộc tính” cho một script chỉ kiểm tra tên.

### 8.3. Xác minh retention và xử lý drift

Sau khi tạo, kiểm tra bằng công cụ **phù hợp với release**:

~~~bash
export INFLUXDB3_DATABASE_NAME='sensor_metrics_dev'

# CLI của InfluxDB 3 Core, các phiên bản hỗ trợ lệnh này:
influxdb3 show databases --format json
influxdb3 show retention --database sensor_metrics_dev
~~~

`influxdb3 show retention` hiển thị **retention hiệu lực của tables**; một database hoàn toàn trống chưa có table có thể không xuất hiện trong danh sách này. Khi đó, phải kiểm tra bằng API/admin UI hoặc nguồn metadata hỗ trợ của release, thay vì tự suy “retention đang là 7d”. Nếu không xác minh được, pipeline ghi **REVIEW_REQUIRED**.

**Cẩn trọng với khả năng cập nhật Core theo phiên bản:** Tài liệu hướng dẫn `create database` của Core vẫn mô tả retention là **không thể cập nhật sau khi tạo**, nhưng release notes từ **v3.2.0** mô tả API/CLI update retention, và một số API reference mới cũng có `PUT`. Vì nguồn tài liệu hiện hành có phần chưa thống nhất, **không đưa lệnh cập nhật retention tự động vào reconciler dùng chung**. Khóa chính xác version đang chạy, kiểm tra `influxdb3 update database --help` và chạy thử trong môi trường cô lập; nếu chính sách thay đổi retention cần thiết, thực hiện **migration/change workflow** có backup, xác minh dữ liệu và phê duyệt.

### 8.4. Cấp token offline đúng một lần

InfluxDB 3 Core hỗ trợ tạo token admin offline để tự động hóa bootstrap an toàn:

~~~bash
# Chạy trong môi trường quản trị được bảo vệ; nơi ghi secret có quyền hạn chế.
# Thực hiện MỘT LẦN cho một instance mới.
influxdb3 create token --admin \
  --offline \
  --output-file /secure/secrets/influxdb3-admin-token.json

# Khi server khởi động lần đầu với instance chưa có admin token:
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --admin-token-file /secure/secrets/influxdb3-admin-token.json
~~~

`--admin-token-file` là **cấu hình khởi động server**, không phải cờ cho `create database`. Đường dẫn bí mật phải được mount vào môi trường server; không lưu JSON chứa token trong Git, image Docker hoặc log. Khi server đã có token, không gọi `create token --admin` lặp lại như lệnh “ensure exists”; sử dụng secret được quản lý sẵn và thủ tục khôi phục/rotate theo tài liệu chính thức.

**Sản phẩm khác:** InfluxDB 3 Enterprise hoặc 3 Cloud có quản lý token, license và HA khác Core; Cloud Serverless dùng API/billing riêng. Mọi adapter quản trị phải tách rõ `engine: 3` và `edition/service`.

## 9. Tách cấu hình server, schema, pipeline và bí mật

Một cấu hình hoàn chỉnh có **ít nhất bốn lớp**:

| Lớp | Quản lý nội dung gì? | Ví dụ |
|---|---|---|
| **Server/runtime** | Cổng, TLS, object store, WAL, cache, log level, node ID | `influxdb3 serve --node-id ...` |
| **Database/resources** | Database/bucket/RP, retention, tokens, roles, schema mode | `sensor_metrics_prod` + retention 90d |
| **Ingestion and query** | Telegraf inputs/outputs, tags/fields, Flux/SQL, dashboard, alerts | `inputs.cpu`, `outputs.influxdb_v3`, SQL query |
| **Secrets and identity** | Admin/password/token, TLS key, cloud credentials | Secret reference có scope theo môi trường |

Một commit cập nhật Telegraf không được tự làm đổi retention; thay image server không được tự drop database; rotate token không được làm dashboard ngừng đọc do sử dụng token cũ.

### 9.1. Telegraf là ví dụ tốt cho template + environment variables

Template dùng riêng cho InfluxDB **3 Core/Enterprise native write API**, yêu cầu Telegraf có `outputs.influxdb_v3` (tài liệu hiện hành: **1.38+**):

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["${INFLUXDB3_URL}"]
  database = "${INFLUXDB3_DATABASE}"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Các biến này được inject từ môi trường vận hành **của process Telegraf**. Ví dụ:

~~~text
dev:
  INFLUXDB3_URL=http://127.0.0.1:18181
  INFLUXDB3_DATABASE=sensor_metrics_dev
  INFLUXDB3_AUTH_TOKEN=<lấy từ secret manager dev>

prod:
  INFLUXDB3_URL=https://influx3.example.internal
  INFLUXDB3_DATABASE=sensor_metrics_prod
  INFLUXDB3_AUTH_TOKEN=<lấy từ secret manager prod>
~~~

Không in token trong quá trình render template. Đối với **InfluxDB OSS v2**, dùng `outputs.influxdb_v2` với `organization`, `bucket` và token v2; đối với **v1**, dùng `outputs.influxdb` với database, user/password nếu auth bật. **Không dùng plugin v3 native cho Cloud Serverless** chỉ vì engine là v3: sản phẩm đó có write compatibility API riêng.

### 9.2. Kiểm thử đầu ra Telegraf, không chỉ kiểm tra cú pháp

~~~bash
# Kiểm tra inputs/processors khi phù hợp với loại plugin.
telegraf --config ./telegraf.conf --test

# Chạy agent thực và xác minh kết quả trong database đích.
telegraf --config ./telegraf.conf
~~~

Chế độ `--test` không bảo đảm thu được mẫu từ mọi service input và **không chứng minh output đã ghi thành công**. Pipeline staging nên ghi một metric test, query đúng database/bucket, đọc lại tags/fields/time và kiểm tra trường hợp sai token, mất mạng, retry/buffer.

## 10. CI/CD: từ commit đến trạng thái được xác minh

Một quy trình GitOps/IaC thực tế nên có các bước rõ ràng:

~~~mermaid
flowchart LR
    A["Pull request thay desired state"] --> B["Lint / validate schema"]
    B --> C["Resolve engine / version / edition"]
    C --> D["Read-only plan + drift report"]
    D --> E{"Thay đổi tác động dữ liệu/quyền?"}
    E -->|Không| F["Apply có kiểm soát"]
    E -->|Có| G["Review và kế hoạch migration"]
    G --> F
    F --> H["Readback state + smoke query"]
    H --> I["Audit log / metric / change record"]
~~~

### 10.1. Những kiểm tra trước khi apply

1. **Static checks:** YAML/TOML hợp lệ, tên resource/retention hợp lệ, image tag/digest và version adapter đã khóa.
2. **Security checks:** không có token thật trong diff; secret ref tồn tại theo môi trường; admin token chỉ ở bước quản trị; TLS đang bật nơi cần.
3. **Preflight target:** hostname, TLS certificate, server version/edition, organization/database hiện tại và quyền truy cập đúng.
4. **Plan:** liệt kê chính xác resource nào **CREATE**, **NO-OP** hoặc **DRIFT**; không đưa `DROP/DELETE` vào job mặc định.
5. **Blast radius:** thay đổi retention/schema/query có ảnh hưởng dữ liệu/alert/dashboard không; yêu cầu review tương ứng.
6. **Postconditions:** readback resource + kiểm thử một ghi và một query theo đúng phiên bản.

Không tạo cơ chế “auto-repair” cho mọi drift. Ví dụ retention prod đột ngột giảm từ 90d xuống 7d có thể đến từ một thao tác quản trị ngoài pipeline; điều cần làm đầu tiên là xác định nguồn thay đổi và mức ảnh hưởng, không chạy lệnh sửa hàng loạt vào cluster đang có sự cố.

### 10.2. Promote dev → staging → prod

- **dev:** thử schema/Telegraf/parser bằng dữ liệu giả và retention ngắn; chạy reconcile lặp lại hai lần để kiểm tra **lần hai no-op**.
- **staging:** thử upgrade server version, backup/restore, retentions, query SQL/Flux phù hợp, alert và load gần thực tế.
- **prod:** ghi lại plan và approval, triển khai theo cửa sổ thay đổi; theo dõi error budget, kiểm tra metrics và giữ đường rollback.

Promotion nên dùng **cùng artifact/script version**, chỉ thay overlay môi trường và secret ref, để kết quả khác nhau do cấu hình đã chủ đích.

## 11. Trạng thái không được đồng bộ bằng cách sao chép dữ liệu thô

Một lỗi thường gặp là sao chép volume của dev sang staging hoặc prod rồi xem như “apply configuration”. Dữ liệu InfluxDB gồm cả catalog, WAL/TSM/Parquet, metadata, schema và token, phụ thuộc **engine/version**. Hành động đó có thể ghi đè state, rò rỉ dữ liệu và làm hỏng quy trình khôi phục.

| Mong muốn | Hướng xử lý |
|---|---|
| Tạo database giống tên/retention giữa môi trường | Khai báo cấu hình và chạy **adapter đúng phiên bản** |
| Muốn staging có dữ liệu đại diện | Generate dữ liệu thử hoặc backfill bộ dữ liệu đã được phép và khử nhạy cảm |
| Muốn nâng InfluxDB 2 lên 3 | Dự án migration: bucket/Flux/tokens/queries/Telegraf; không đổi image trên cùng volume |
| Muốn đổi retention sản xuất | Change workflow có phân tích tuổi dữ liệu, backup và cách phục hồi |
| Muốn có bản backup prod | Backup nhất quán theo engine/edition, thử restore và lưu secret/metadata đúng chuẩn |

**Idempotent provisioning không tương đương backup.** Provisioner có thể tạo database rỗng đúng tên nhưng không thể tự phục hồi một năm dữ liệu sensor đã mất nếu không có dữ liệu backup và kế hoạch restore.

## 12. Xử lý token và phân quyền trong automation

### 12.1. Token có vòng đời riêng với database

Token cần ít nhất các thuộc tính nghiệp vụ:

~~~yaml
# Khai báo policy minh họa, KHÔNG phải cấu trúc API InfluxDB
token_policy:
  name: sensor-writer
  environment: prod
  target: sensor_metrics_prod
  permissions:
    - write
  secret_ref: secret-manager/influxdb/prod/sensor-writer
  rotation_owner: platform-team
~~~

Từng engine/edition có kiểu permission và cú pháp token khác nhau; ví dụ **Core operator token** không có cùng tính năng scope như token v2 theo bucket hoặc v3 Enterprise. Không coi việc tạo token admin mới mỗi lần apply là đảm bảo quyền chính xác.

### 12.2. Quy trình rotate an toàn

1. Phát hành credential mới với quyền tương đương hoặc tối thiểu theo sản phẩm.
2. Cất giá trị mới vào secret manager, đặt version và expiry theo chính sách.
3. Cập nhật Telegraf/app/dashboard qua secret reference, reload/restart có kiểm soát.
4. Kiểm tra điểm ghi/query từ ứng dụng với token mới, theo dõi lỗi `401/403`.
5. Thu hồi credential cũ **chỉ sau khi** client đã chuyển xong và có phương án khôi phục.

Đối với **v3 Core operator token**, việc regenerate/thu hồi có tính chất đặc biệt. Cần làm theo tài liệu token của release, tránh “thử rotate” trực tiếp trên production mà không có phiên kiểm chứng.

## 13. Kiểm tra drift, quan sát và audit

### 13.1. Danh mục thuộc tính nên quét định kỳ

| Nhóm | Drift thường gặp | Dấu hiệu/ảnh hưởng |
|---|---|---|
| Phiên bản server | Prod dùng image tag mới chưa kiểm thử | API/query thay đổi, write errors |
| Database/bucket/RP | Tạo thừa resource hoặc đổi default | Dữ liệu bị ghi sang nơi sai |
| Retention | 7d thay vì 90d | Số điểm bị quá hạn, báo cáo mất lịch sử |
| Credentials | Token mới không được cấp cho agent | `401/403`, mất metrics |
| Telegraf schema | Field chuyển float → string, tag đổi tên | Schema conflict, dashboard trống |
| Connection/TLS | Endpoint dev xuất hiện trong config prod | Ghi nhầm dữ liệu, rò rỉ hoặc lỗi mạng |
| Storage | Thay data-dir/object bucket/node ID | Mất khả năng đọc dữ liệu cũ |
| Query/alert | Lịch truy vấn, ngưỡng, cửa sổ bị đổi | Cảnh báo sai hoặc không có cảnh báo |

Theo dõi **số lần CREATE/NO-OP/DRIFT/BLOCKED**, thời gian reconcile, lỗi quyền, số point được chấp nhận, rejected writes, query latency, token expiration, dung lượng retention và backup success. Nhật ký automation nên chứa **môi trường, phiên bản adapter, git commit, operation, resource, trạng thái**, không chứa raw token hoặc payload dữ liệu nhạy cảm.

### 13.2. Lỗi phải phân biệt với drift

- **DRIFT:** API đọc được trạng thái và khác desired; có bằng chứng cụ thể.
- **AUTH_FAILURE:** không có quyền đọc trạng thái; không được suy rằng resource vắng mặt.
- **UNREACHABLE:** server/network không truy cập được; kiểm tra health, DNS, TLS và firewall.
- **UNSUPPORTED:** adapter không hỗ trợ edition/version/query language hoặc tài nguyên tương ứng.
- **PARTIAL_APPLY:** API create có thể đã thực thi nhưng request timeout; đọc lại trước khi retry.

Tách mã kết quả giúp dashboard và workflow không tự xử lý mọi thất bại như một trường hợp “tạo lại tất cả”.

## 14. Thực hành đánh giá tính idempotent

> **Môi trường học:** Docker lab hoặc instance test đã được phép dùng. Không chạy các lệnh tạo admin token, đổi retention, xóa dữ liệu trong production chỉ để kiểm thử. Những thí nghiệm sau có thể làm bằng một harness của nhóm; không yêu cầu dùng đúng công cụ IaC nào.

### 14.1. Các ca kiểm thử bắt buộc

| Test | Trạng thái ban đầu | Hành vi mong đợi |
|---|---|---|
| 1. Tạo mới | Database chưa tồn tại | **CREATED**, readback đúng tên/retention |
| 2. Chạy lại | Database tồn tại đúng cấu hình | **UNCHANGED**, không tạo lại secret hay đổi data |
| 3. Sai retention | Database tồn tại nhưng policy khác | **DRIFT/BLOCKED**, không âm thầm sửa |
| 4. Sai host | Target trỏ sang instance khác | Stop ở preflight identity, không tạo resource sai nơi |
| 5. Token không có quyền | API trả `401/403` | **AUTH_FAILURE**, không bootstrap lại admin |
| 6. Server unreachable | Timeout/DNS failure | **UNREACHABLE**, không ghi phỏng đoán |
| 7. Hai job chạy cùng lúc | Cùng create resource | Một job tạo, job còn lại đọc lại và xác minh khi gặp conflict |
| 8. API POST timeout | Không biết resource đã tạo chưa | GET lại trước khi retry, tránh tạo thêm trạng thái mâu thuẫn |
| 9. Telegraf sai schema | `temperature_c="28.6"` | Bị phát hiện schema conflict, pipeline báo lỗi có nguyên nhân |
| 10. Thay đổi secret | Token mới được phát hành | Clients chuyển qua token mới và chứng minh read/write trước khi thu hồi cũ |

### 14.2. Ví dụ tính postcondition của workload sensor

Sau provisioning, ghi **một điểm test hợp lệ** theo đúng branch, chẳng hạn line protocol:

~~~text
factory_sensor,site=lab,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true
~~~

Rồi truy vấn:

~~~sql
-- Chỉ InfluxDB 3 Core/Enterprise, SQL
SELECT time, site, device, temperature_c, online
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'lab'
ORDER BY time DESC LIMIT 10;
~~~

Trong InfluxDB OSS 2.x, dùng **Flux** tương ứng:

~~~flux
from(bucket: "sensor_metrics_dev")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r.site == "lab" and r._field == "temperature_c")
~~~

Trong InfluxDB 1.x, dùng **InfluxQL**:

~~~sql
SELECT "temperature_c", "online"
FROM "factory_sensor"
WHERE time >= now() - 1h
  AND "site" = 'lab'
ORDER BY time DESC LIMIT 10;
~~~

**Quan trọng:** Ghi point test cũng là thay đổi dữ liệu; cần dùng database/bucket test hoặc cách gắn tag/dọn dữ liệu có kế hoạch. Nếu ghi nhiều lần cùng timestamp/tag và field values trên InfluxDB 3, không có đảm bảo “last write wins”, vì thế đừng dùng mẹo overwrite một point làm kiểm tra idempotency.

### 14.3. Tự đánh giá

**Câu 1.** Pipeline v2 trả `409` vì bucket `sensor_metrics_prod` đã có. Có thể đánh dấu success?  
**Đáp án:** Chưa. Phải đọc lại bucket đúng org, retention và thuộc tính liên quan. Nếu khớp desired → UNCHANGED; nếu không → DRIFT và review.

**Câu 2.** Dev và prod có cùng schema; có nên sao chép nguyên volume InfluxDB 3 từ dev sang prod để giảm thời gian khởi tạo?  
**Đáp án:** Không. Volume chứa dữ liệu và metadata/secret có tính trạng thái. Provision từ bản khai báo qua API/CLI tương ứng, còn dữ liệu cần quy trình backup/restore/backfill được kiểm soát.

**Câu 3.** Đã đổi `DOCKER_INFLUXDB_INIT_BUCKET` của Docker v2, restart nhưng bucket mới không xuất hiện. Vì sao?  
**Đáp án:** Đó là biến **onboarding lần đầu** trên volume trống. Instance đã setup cần dùng API/CLI quản trị để tạo bucket mới và đối chiếu retention.

**Câu 4.** Reconciler v3 Core thấy database đã tồn tại nhưng không tra được retention vì database chưa có table. Có thể coi là đúng?  
**Đáp án:** Không. Chỉ kết luận resource **tồn tại**; trạng thái retention chưa xác minh. Dùng metadata API/UI hỗ trợ của release, hoặc dừng `REVIEW_REQUIRED`. Không suy từ tên database hay các lệnh InfluxQL `SHOW RETENTION POLICIES` (có thể hiển thị giá trị tương thích giả lập).

**Câu 5.** Hệ thống giám sát mất dữ liệu vì Telegraf prod đang gửi về `http://127.0.0.1:18181` từ container riêng. Vấn đề gì?  
**Đáp án:** `127.0.0.1` trỏ về chính container Telegraf. Sử dụng hostname/service name và cổng container đúng Docker network, TLS/secret và database target phù hợp.

## 15. Checklist triển khai và nguồn tham khảo

### 15.1. Checklist duyệt một thay đổi

- [ ] Đã xác định **engine + edition + version** của InfluxDB trong target.
- [ ] Desired state có tên database/bucket, retention, schema mode và quyền rõ ràng.
- [ ] Base/overlay môi trường được validate; không có token hoặc mật khẩu plaintext trong Git.
- [ ] Adapter đã đọc observed state thành công trước khi create/update; không che lỗi `401/403/404/429/5xx`.
- [ ] Plan cho biết CREATE / UNCHANGED / DRIFT với đúng resource ID và org/instance.
- [ ] Không có `DROP/DELETE` trong tác vụ bình thường; thay retention/schema có kế hoạch riêng.
- [ ] Có backup/restore phù hợp edition cho thay đổi tác động dữ liệu.
- [ ] Postcondition đọc lại resource và kiểm tra ingest/query trên database test.
- [ ] Telegraf token/endpoint/schema của môi trường đích đúng, và alert/retention hoạt động.
- [ ] Runbook ghi rõ rollback, chủ sở hữu, commit/change ID và kết quả cuối.

### 15.2. Tài liệu chính thức

1. [InfluxDB 1 OSS — Quản trị database và retention policy bằng InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
2. [InfluxDB 1 OSS — Thứ tự ưu tiên config file và environment variables](https://docs.influxdata.com/influxdb/v1/administration/config/).
3. [InfluxDB 2 OSS — API GET/POST setup và trạng thái onboarding](https://docs.influxdata.com/influxdb/v2/api/setup/).
4. [InfluxDB 2 OSS — Docker Compose/secret files và one-time initialization](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).
5. [InfluxDB 2 OSS — CLI quản lý và tạo bucket](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/create/), [liệt kê bucket](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/list/), [cập nhật bucket](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/update/).
6. [InfluxDB 3 Core — Tạo database và lưu ý retention/schema mode](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
7. [InfluxDB 3 Core — API quản lý database, response codes](https://docs.influxdata.com/influxdb3/core/api/database/).
8. [InfluxDB 3 Core — CLI show databases](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/databases/) và [show retention](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/retention/).
9. [InfluxDB 3 Core — Admin token offline và preconfigured token](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/), [token security](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/).
10. [InfluxDB 3 Core — Release notes để kiểm tra tính năng update retention theo phiên bản](https://docs.influxdata.com/influxdb3/core/release-notes/).
11. [InfluxDB 3 Core — Cấu hình Telegraf v3 và compatibility](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

**Ghi nhớ:** Tự động hóa an toàn là khả năng **chạy nhiều lần và chứng minh trạng thái cuối đúng**. Với InfluxDB, bằng chứng đó phải bao gồm **đúng instance, đúng mô hình dữ liệu, retention, quyền truy cập và luồng ghi/truy vấn**; khi chưa đủ bằng chứng, hãy dừng và báo drift thay vì sửa mù hệ thống đang giữ dữ liệu thời gian thực.
