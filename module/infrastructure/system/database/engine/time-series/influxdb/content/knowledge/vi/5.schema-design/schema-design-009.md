# Tách dữ liệu theo khách hàng, môi trường và phạm vi quyền truy cập

> **Chương:** Thiết kế schema · **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng đến hệ thống lưu **metrics, cảm biến và sự kiện** bằng InfluxDB: chọn ranh giới dữ liệu cho khách hàng (tenant), môi trường (dev/staging/prod), quyền đọc/ghi, retention và công cụ thu thập. Lab thực hành trên **InfluxDB OSS 1.8.x** với InfluxQL và HTTP API v1; phần InfluxDB 2.x/3.x nêu cơ chế và những điểm cần xác minh theo sản phẩm. Không áp dụng nguyên các câu lệnh 1.x vào bucket của 2.x hay SQL của 3.x.

## 1. Bài toán: cùng một InfluxDB, nhiều nhóm dữ liệu

Giả sử một nền tảng IoT có hai khách hàng **Acme** và **Beta**. Mỗi khách hàng có hệ thống sản xuất và môi trường thử nghiệm. Telegraf hoặc ứng dụng gửi nhiệt độ cảm biến, CPU/RAM, lượng yêu cầu HTTP, sự kiện mất kết nối. Một đội vận hành xem tất cả dịch vụ; kỹ thuật viên Acme chỉ được xem dữ liệu Acme; một dịch vụ ingest của Beta chỉ được ghi dữ liệu Beta.

Ba yêu cầu cần tách rõ:

1. **Khách hàng (tenant):** dữ liệu của Acme không được lộ hoặc bị chỉnh sửa bởi danh tính của Beta.
2. **Môi trường (environment):** dev/staging có thể phát sinh dữ liệu thử, sai schema, tần suất lớn hoặc query nặng; không được gây rủi ro cho prod. Quyền xem prod cũng cần hẹp hơn quyền xem dev.
3. **Phạm vi truy cập (access scope):** ai/cái gì được **ghi**, **đọc**, **quản trị**, và ở cấp nào (database, bucket hay instance) theo **phiên bản và edition InfluxDB**.

Các ranh giới này liên quan nhưng không giống nhau. Đặt `tenant_id=acme` làm tag giúp lọc kết quả; nó **không tự tạo quyền truy cập**. Đặt `environment=prod` trong tag cho phép dashboard nhóm dữ liệu; nó **không cô lập tài nguyên** hoặc chặn người đã được cấp quyền đọc measurement nhìn thấy dữ liệu prod.

### 1.1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt **phân nhóm logic để truy vấn** với **ranh giới bảo mật thật** và **ranh giới vận hành/tài nguyên**.
- Chọn giữa **shared measurement + tenant tag**, **database/bucket riêng** hoặc **instance riêng** dựa trên mức độ tin cậy, quyền truy cập và quy mô.
- Thiết kế measurement, tag và field không làm cardinality tăng mất kiểm soát hoặc rò rỉ thông tin qua schema.
- Thực hành tạo database cho từng tenant/môi trường và cấp **READ/WRITE** đúng cấp trong InfluxDB OSS 1.x.
- Cấu hình ingest bằng Telegraf, dashboard và cảnh báo để giảm nguy cơ ghi/đọc chéo tenant.
- Lập kế hoạch retention, backup, giám sát và di chuyển tenant khi nhu cầu tách biệt tăng.

## 2. Ba kiểu ranh giới cần đánh giá

### 2.1. Ranh giới dữ liệu và quyền

**Tenant** là chủ thể sở hữu một tập dữ liệu, ví dụ một công ty sử dụng dịch vụ SaaS. Tenant có thể có nhiều site, thiết bị, ứng dụng và môi trường. Một user có thể được gán quyền đọc một tenant, nhiều tenant hoặc chỉ xem một dashboard tổng hợp đã được phê duyệt.

**Môi trường** là vòng đời triển khai như `dev`, `staging`, `prod`. Dữ liệu dev và prod của **cùng tenant** vẫn cần tách quyền: developer có thể viết vào dev nhưng không có quyền ghi prod; bot chạy staging không được ghi nhầm prod vì config sai.

**Danh tính** ở cấp hạ tầng có thể là người dùng, service account, collector Telegraf, Grafana datasource hoặc job ETL. Mỗi danh tính cần quyền **tối thiểu** phục vụ công việc, thời hạn/luân chuyển credential, và đường thu hồi khi thiết bị mất kiểm soát.

### 2.2. Phân nhóm để truy vấn khác với giới hạn truy cập

Một bộ dữ liệu chung có thể có line protocol:

```text
room_temp,tenant_id=acme,environment=prod,site=hcm,device=thermo-01 celsius=29.1 1735689600000000000
room_temp,tenant_id=beta,environment=prod,site=hn,device=thermo-11 celsius=30.4 1735689600000000000
```

Trên InfluxDB 1.x, query:

```sql
SELECT LAST("celsius")
  FROM "room_temp"
  WHERE "tenant_id" = 'acme' AND "environment" = 'prod'
  GROUP BY "device"
```

trả dữ liệu Acme **nếu ứng dụng luôn thêm bộ lọc này**. Nhưng nếu danh tính query có quyền `READ` trên database chứa cả hai tenant, họ cũng có thể chạy `SELECT * FROM "room_temp"`, tự sửa điều kiện, truy vấn `SHOW TAG VALUES` hoặc sử dụng một dashboard khác để nhìn thấy Beta. **Bộ lọc `WHERE` là điều kiện truy vấn, không phải chính sách cấp quyền trên tag.**

Hệ quả: nếu khách hàng trực tiếp có credentials/token tới InfluxDB hoặc có thể gửi query tùy ý, không dùng một database chung + tenant tag để hứa rằng quyền của họ chỉ thấy tenant của mình, trừ khi có **một lớp kiểm soát truy cập độc lập** thực sự áp chính sách và không thể bị người dùng bỏ qua. Với InfluxDB OSS 1.x, quyền tích hợp **không** giới hạn `READ`/`WRITE` theo tag, measurement hay RP.

### 2.3. Tách dữ liệu chưa chắc tách tài nguyên

Tạo nhiều database/bucket trên **cùng một instance** giúp phân quyền và quản lý dữ liệu, nhưng các tenant vẫn có thể chia sẻ CPU, RAM, disk I/O, dung lượng lưu trữ, kết nối và hạn mức của engine. Một tenant ghi quá nhiều series hoặc chạy query nặng có thể ảnh hưởng tenant khác. Nếu có yêu cầu SLA riêng, quy định cách ly mạnh hoặc tenant quá lớn (*noisy neighbor*), cần đánh giá **instance/cluster/tài khoản/dự án hạ tầng riêng** thay vì chỉ đổi tên database.

```mermaid
flowchart TD
    A["Nguồn dữ liệu: Acme / Beta"] --> B{"Cần cấp truy cập trực tiếp cho từng tenant?"}
    B -->|Không; pipeline nội bộ đáng tin| C["Có thể dùng chung storage + tenant tag"]
    B -->|Có| D{"Database/bucket có quyền tách theo tenant?"}
    D -->|Có; mức cách ly đủ| E["Database/bucket riêng cho tenant và environment"]
    D -->|Không; hoặc yêu cầu cách ly mạnh| F["Instance/deployment riêng hoặc gateway kiểm soát bắt buộc"]
    C --> G["Ứng dụng áp scope + kiểm thử chống truy vấn chéo"]
    E --> H["Identity/token theo dữ liệu được phép"]
    F --> I["Tách tài nguyên và vòng đời vận hành"]
```

## 3. Các phương án tổ chức dữ liệu

### 3.1. Ma trận lựa chọn

| Phương án | Ví dụ | Ưu điểm | Giới hạn/rủi ro | Phù hợp |
|---|---|---|---|---|
| **Một database, một measurement, tag `tenant_id`/`environment`** | `telemetry.room_temp`, tag `tenant_id=acme` | Truy vấn chéo tenant thuận tiện, ít đối tượng quản trị | Không có ACL theo tag trong OSS 1.x; quyền trên database có thể đọc/ghi mọi tenant; chia sẻ retention/tài nguyên | Dữ liệu hoàn toàn nội bộ hoặc đã qua gateway thực thi scope |
| **Nhiều retention policy trong cùng database 1.x** | `telemetry.raw_7d`, `telemetry.rollup_90d` | Tách **thời hạn lưu**, độ phân giải | RP **không** là ranh giới quyền trong OSS 1.x; user có quyền trên database có thể truy cập cả hai RP | Dữ liệu raw/rollup của cùng phạm vi truy cập |
| **Database riêng cho tenant và môi trường trong 1.x** | `tenant_acme_prod`, `tenant_acme_dev`, `tenant_beta_prod` | Có thể `GRANT READ/WRITE` theo database; dễ đặt RP riêng | Vẫn dùng chung tài nguyên instance; tăng số DB, user, CQ, backup và cấu hình cần quản lý | Nhiều tenant cần credential trực tiếp; quy mô đối tượng quản trị còn kiểm soát được |
| **Bucket riêng cho tenant/môi trường trong 2.x** | `tenant_acme_prod`, `tenant_beta_prod` | Có thể cấp authorization theo bucket tùy quyền và triển khai; retention ở bucket | Bucket trên cùng instance vẫn chia sẻ tài nguyên; token/org permission phải cấu hình chính xác | Hệ thống dùng mô hình org/bucket/token của 2.x |
| **Instance/deployment riêng** | InfluxDB riêng cho tenant lớn/prod nhạy cảm | Tách tài nguyên, vận hành, credential và vòng đời | Chi phí cao hơn; giám sát và upgrade nhiều môi trường | SLA cao, dữ liệu nhạy cảm, yêu cầu pháp lý hoặc workload gây nhiễu |

**Quy tắc thực hành:** Chọn ranh giới theo **quyền cần thực thi**, sau đó xét retention, schema, vận hành và chi phí. Đừng dùng retention policy như khóa truy cập hoặc coi một tag là một tenant database.

### 3.2. Mô hình đề xuất cho ví dụ hai tenant

Với InfluxDB 1.x, một thiết kế minh họa:

```text
InfluxDB instance (dev/lab)
├── tenant_acme_prod
│   ├── raw_14d          (default)
│   └── hourly_180d
├── tenant_acme_dev
│   └── raw_2d           (default)
└── tenant_beta_prod
    ├── raw_14d          (default)
    └── hourly_180d
```

Trong từng database:

- Measurement `cpu`, `room_temp`, `http_requests` và `operation_event` có tên **ổn định** xuyên suốt tenant. Mỗi DB có cùng một schema contract để dashboard có thể dùng lại template mà không trộn dữ liệu.
- Tags phản ánh chiều **quan sát**: `host`, `site`, `device`, `service`, `region`; fields chứa **giá trị**: `usage_percent`, `temperature_c`, `requests_total`, `succeeded`.
- `tenant_id` và `environment` có thể bổ sung để hỗ trợ xuất dữ liệu hoặc chẩn đoán, nhưng **không** thay thế ranh giới database và không được tin làm nguồn xác thực của producer.
- `raw_14d` và `hourly_180d` thể hiện thời hạn lưu của dữ liệu thô/tổng hợp. Chúng cùng nằm trong database của tenant đó. Không tự tạo CQ downsample chỉ vì RP đích đã tồn tại; phải có query/pipeline rollup riêng.

Tên tenant trong database nên là mã kỹ thuật đã được chuẩn hóa, không chứa email, số điện thoại, tên người dùng, token, thông tin nhạy cảm hoặc chuỗi lấy trực tiếp từ request. Dùng registry/allowlist để ánh xạ tenant ID sang database đã được cấp phát; **không** nối thẳng một header `X-Tenant-ID` vào lệnh quản trị/query.

### 3.3. Phân tách môi trường: quyền quan trọng hơn hậu tố tên

Giữ `dev` và `prod` khác database cho phép cấp writer riêng. Nhưng nếu cùng một tài khoản admin hoặc cùng một secret writer được gắn vào mọi collector, việc đặt tên `_prod` vẫn chưa chống ghi nhầm. Hệ thống triển khai phải gắn **endpoint, database/bucket, RP, credential, môi trường** thành một cấu hình có thể kiểm tra; credential của dev **không được có quyền** ghi prod.

Một số đội chọn **instance dev và instance prod riêng** để tách tài nguyên và giảm phạm vi sai sót, sau đó tiếp tục chia tenant trong mỗi instance. Đây là quyết định vận hành bổ sung cho database/bucket.

## 4. Thiết kế schema trong từng tenant

### 4.1. Chọn measurement, tag, field

Ví dụ dữ liệu từ hai site của Acme:

```text
room_temp,site=hcm,device=t-01 temperature_c=28.7,battery_pct=87i
room_temp,site=hn,device=t-02 temperature_c=26.4,battery_pct=93i
http_requests,service=checkout,instance=api-01 requests_total=1200i
operation_event,kind=deploy,service=checkout succeeded=true,release="2026.12-a"
```

Trong line protocol của InfluxDB 1.x, nếu bỏ timestamp, server dùng thời điểm nhận; nếu gửi timestamp số, mặc định là Unix **nanoseconds** trừ khi HTTP `precision` quy định khác. `temperature_c` là float, `battery_pct` và `requests_total` có hậu tố `i` là integer, `succeeded` là boolean, `release` có dấu nháy kép là string.

Các ví dụ có ý nghĩa khác nhau: nhiệt độ là gauge; `requests_total` là **counter tích lũy** nên cần delta/rate để tính số request mới; `operation_event` là một lần xảy ra. Tách tenant không làm mất yêu cầu phân biệt loại dữ liệu, kiểu field và timestamp.

**Lưu ý cardinality:** Trong InfluxDB 1.x, measurement + tập tag tạo ra các series được index. Nếu shared database dùng thêm `tenant_id`, tổng số tổ hợp tag có thể tăng theo số tenant × host/device × route/status × các chiều khác. Tuy nhiên, chuyển sang database riêng cũng không làm dữ liệu hoặc số series biến mất; nó chỉ chia namespace và ranh giới quyền. Tránh tag `request_id`, UUID của mỗi event hoặc URL có ID động; trường duy nhất nên cân nhắc thành field, log/trace hoặc dữ liệu chuyên dụng.

### 4.2. Tránh tạo measurement theo từng tenant/thiết bị

Không nên tự động sinh `cpu_acme`, `cpu_beta`, `cpu_device_123456` khi các nguồn có cùng loại metric. Với database riêng, đo CPU của mọi tenant vẫn có thể gọi `cpu`; với database chung phục vụ mục đích nội bộ, giữ một measurement `cpu` và đặt thuộc tính có cardinality hợp lý trong tag.

| Kiểu đặt tên | Đánh giá | Lý do |
|---|---|---|
| `tenant_acme_prod.cpu` (database + measurement) | Phù hợp cho cách ly theo database 1.x | Ranh giới quyền ở database, tên measurement ổn định |
| `telemetry.cpu` với tag `tenant_id=acme` | Phù hợp nếu data nội bộ hoặc gateway thực thi quyền thật | Dễ truy vấn chung nhưng không có ACL theo tag 1.x |
| `telemetry.cpu_acme_prod` và `telemetry.cpu_beta_prod` | Không nên dùng làm bảo mật | User có quyền trên `telemetry` vẫn đọc được cả hai measurement |
| `telemetry.raw_acme`, `telemetry.raw_beta` dưới hai RP | Không giải quyết cấp quyền | RP trong cùng database không phải ACL boundary |

Nếu cần tổng hợp xuyên tenant để vận hành (số thiết bị hoạt động, throughput toàn hệ thống), nên có pipeline nội bộ **được cấp quyền** đọc dữ liệu nguồn, tạo ra **measurement/bucket tổng hợp riêng** với thông tin đã được ẩn danh hoặc giới hạn theo mục đích. Không cấp tài khoản tenant quyền đọc mọi database chỉ để hiển thị một số aggregate.

## 5. Mô hình quyền truy cập theo InfluxDB

### 5.1. InfluxDB OSS 1.x: quyền theo database

Trong InfluxDB OSS 1.x, các lệnh quản trị truy cập quan trọng:

```sql
CREATE USER "acme_prod_reader" WITH PASSWORD 'REPLACE_WITH_SECURE_PASSWORD'
GRANT READ ON "tenant_acme_prod" TO "acme_prod_reader"

CREATE USER "acme_prod_writer" WITH PASSWORD 'REPLACE_WITH_ANOTHER_SECURE_PASSWORD'
GRANT WRITE ON "tenant_acme_prod" TO "acme_prod_writer"

SHOW USERS
SHOW GRANTS FOR "acme_prod_reader"
SHOW GRANTS FOR "acme_prod_writer"
```

Các dòng `REPLACE_WITH_...` là **placeholder phải thay bằng secret riêng**, không dùng nguyên văn trên hệ thống. Việc tạo user/`GRANT` cần quyền admin phù hợp. Các lệnh trên được dùng trong lab mục 6.

| Danh tính | Phạm vi cần cấp | Không nên có |
|---|---|---|
| `acme_prod_reader` | `READ` trên `tenant_acme_prod` | `WRITE` hoặc quyền đọc `tenant_beta_prod` |
| `acme_prod_writer` | `WRITE` trên `tenant_acme_prod` | Quyền ghi `tenant_beta_prod`/`tenant_acme_dev` |
| `acme_dev_writer` | `WRITE` trên `tenant_acme_dev` | Quyền ghi `tenant_acme_prod` |
| `beta_prod_reader` | `READ` trên `tenant_beta_prod` | Quyền đọc dữ liệu Acme |
| Admin vận hành | Quản trị theo quy trình riêng | Không sử dụng làm credential mặc định của mọi agent/dashboard |

**Giới hạn cần nhớ:** Quyền người dùng trong OSS 1.x là `READ`, `WRITE` hoặc `ALL` **trên database**; không có lệnh `GRANT READ ON "db"."rp"."measurement"` hay `GRANT ... WHERE tenant_id='acme'` để giới hạn xuống RP, measurement, field hoặc tag. Một user có `READ` trên `tenant_acme_prod` có thể đọc các RP raw/rollup và measurement trong DB đó. Nếu cần hạn chế đến từng measurement, phải tổ chức lại database hoặc dùng lớp kiểm soát khác có quyền thực thi, kiểm toán và chống bypass.

**Bật authentication:** Lệnh `CREATE USER` và `GRANT` không đủ nếu HTTP authentication của InfluxDB 1.x vẫn tắt. Với OSS 1.x, cấu hình HTTP `auth-enabled = true` phải được bật theo tài liệu và server được khởi động/áp cấu hình đúng cách. Trước khi bật trong một môi trường đang chạy, phải tạo và kiểm tra tài khoản admin, đường khôi phục truy cập và tác động tới agent/query client. Nếu auth bị tắt, mọi “kiểm thử cách ly” bằng hai user sẽ không chứng minh được quyền truy cập.

### 5.2. InfluxDB 2.x: organization, bucket và token

Trong InfluxDB 2.x, các khái niệm quản trị là **organization**, **bucket** (có retention) và **API token/authorization** với phạm vi quyền đã cấp. Tách `tenant_acme_prod` và `tenant_beta_prod` thành hai bucket cho phép cấp token chỉ có quyền **read/write trên bucket được chọn**, miễn là cấu hình authorization thực sự tuân thủ yêu cầu và không dùng token toàn quyền.

Ví dụ logic, **không phải lệnh CLI 1.x**:

```text
Organization: ops-platform
  Bucket: tenant_acme_prod  → token A-read  (read bucket A)
                            → token A-write (write bucket A)
  Bucket: tenant_beta_prod  → token B-read  (read bucket B)
                            → token B-write (write bucket B)
```

Một truy vấn Flux (khi phiên bản InfluxDB 2.x triển khai hỗ trợ Flux) chỉ lấy dữ liệu trong bucket đã chọn:

```flux
from(bucket: "tenant_acme_prod")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "room_temp" and r._field == "temperature_c")
  |> group(columns: ["device"])
  |> last()
```

Tên bucket ở lệnh `from` **không cấp quyền**: token dùng để truy vấn phải có permission đọc bucket đó. Đừng đưa token `all-access` của tổ chức vào browser, ứng dụng khách hoặc Telegraf của từng tenant. Không suy ra rằng hai organization dùng chung instance tự động tách CPU/disk hoặc thay thế các yêu cầu cách ly hạ tầng.

### 5.3. InfluxDB 3.x: kiểm tra edition và mức quyền đang có

InfluxDB 3.x dùng các khái niệm **database, table** và các API/query phù hợp với engine 3.x; hỗ trợ SQL/InfluxQL và mô hình authentication/authorization **phụ thuộc bản Core, Enterprise, Cloud và bản phát hành**. Không mang nguyên `CREATE USER`/`GRANT READ ON` của 1.x hoặc token-per-bucket của 2.x sang 3.x.

Với một bản 3.x cụ thể, trước khi chọn database là ranh giới tenant, cần xác minh các câu hỏi sau trong tài liệu và cấu hình thực tế:

- Có **giới hạn quyền read/write trên từng database** cho token/danh tính của bản này hay không? Quyền quản trị có tách khỏi quyền đọc dữ liệu không?
- Có thể dùng một token để truy cập database khác trong cùng instance không? API nào kiểm tra và thu hồi token?
- Danh sách database/table, query system metadata, catalog và endpoint ghi có tuân thủ cùng phạm vi không?
- Bản đó có giới hạn số database/table/tag/cột, quota hoặc resource isolation gì và có cần instance riêng cho tenant nhạy cảm không?

Nếu không thể chứng minh quyền bị giới hạn như yêu cầu, thiết kế an toàn hơn là **đưa query/ingest sau gateway kiểm soát danh tính và scope**, hoặc tách instance/deployment. `WHERE tenant_id = ...` trong SQL vẫn chỉ là bộ lọc, không tự trở thành ACL.

## 6. Lab InfluxDB OSS 1.8.x: tách ba không gian dữ liệu

**Điều kiện:** Máy lab có InfluxDB OSS 1.8.x ở `localhost:8086` và CLI `influx` v1.x. Thực hành trên **instance thử nghiệm**, chưa có các database/user nêu ở đây. Các lệnh `CREATE DATABASE`, `CREATE RETENTION POLICY`, `CREATE USER` và `GRANT` cần quyền quản trị phù hợp. Phần kiểm thử từ xa yêu cầu đã bật authentication; hãy làm trên môi trường thử nghiệm vì việc bật auth có thể thay đổi truy cập của các ứng dụng khác.

Không dùng dữ liệu thật hay mật khẩu thật trong bài học. Các ví dụ `INSERT` **không có timestamp** để server gán thời điểm hiện tại; như vậy mẫu sẽ nằm trong RP 14 ngày khi chạy lab vào bất kỳ ngày nào.

### 6.1. Tạo database theo tenant và môi trường

Mở CLI từ shell:

```bash
influx -precision rfc3339
```

Tại dấu nhắc `>`, **nhập từng câu lệnh trên một dòng**, không dùng dấu `;` để gộp các command:

```sql
CREATE DATABASE "tenant_acme_prod"
CREATE DATABASE "tenant_acme_dev"
CREATE DATABASE "tenant_beta_prod"

CREATE RETENTION POLICY "raw_14d" ON "tenant_acme_prod" DURATION 14d REPLICATION 1 DEFAULT
CREATE RETENTION POLICY "hourly_180d" ON "tenant_acme_prod" DURATION 180d REPLICATION 1
CREATE RETENTION POLICY "raw_2d" ON "tenant_acme_dev" DURATION 2d REPLICATION 1 DEFAULT
CREATE RETENTION POLICY "raw_14d" ON "tenant_beta_prod" DURATION 14d REPLICATION 1 DEFAULT
CREATE RETENTION POLICY "hourly_180d" ON "tenant_beta_prod" DURATION 180d REPLICATION 1

SHOW DATABASES
SHOW RETENTION POLICIES ON "tenant_acme_prod"
SHOW RETENTION POLICIES ON "tenant_acme_dev"
SHOW RETENTION POLICIES ON "tenant_beta_prod"
```

Trên cấu hình OSS 1.x thông thường, `CREATE DATABASE` còn tạo RP `autogen` vô hạn. Ta đặt RP hữu hạn thành `DEFAULT` để mọi thao tác không chọn RP tự ghi vào đúng vùng lưu mới. **Đổi RP mặc định không di chuyển dữ liệu đã có ở `autogen`.** `hourly_180d` là nơi dự kiến cho dữ liệu tổng hợp; **nó chưa có dữ liệu và không tự downsample** nếu chưa cấu hình continuous query/pipeline khác.

### 6.2. Ghi cùng schema vào hai database

Để tránh nhầm nơi ghi, chuyển database bằng `USE` trước từng nhóm:

```sql
USE "tenant_acme_prod"
INSERT node_load,host=edge-01,service=checkout used_pct=54.2
INSERT room_temp,device=t-01,site=hcm celsius=29.1

USE "tenant_beta_prod"
INSERT node_load,host=edge-01,service=checkout used_pct=67.8
INSERT room_temp,device=t-01,site=hn celsius=31.2

USE "tenant_acme_dev"
INSERT node_load,host=edge-01,service=checkout used_pct=12.5
```

Ở đây **cùng measurement và cùng tag set** có thể xuất hiện trong nhiều database mà không trộn thành một point: database/RP là những namespace độc lập. `node_load.used_pct` là gauge phần trăm; nếu sau này thêm counter `requests_total` thì không lấy `MEAN(requests_total)` để giả định là request/giây.

Trong CLI, query độc lập với database đang `USE` có thể dùng tên **đủ ba thành phần**:

```sql
SELECT LAST("used_pct") FROM "tenant_acme_prod"."raw_14d"."node_load" WHERE time >= now() - 1h
SELECT LAST("used_pct") FROM "tenant_beta_prod"."raw_14d"."node_load" WHERE time >= now() - 1h
SELECT LAST("used_pct") FROM "tenant_acme_dev"."raw_2d"."node_load" WHERE time >= now() - 1h
```

Giá trị kỳ vọng lần lượt là **54.2**, **67.8** và **12.5** nếu không có nguồn nào khác ghi cùng measurement trong lab. Cùng một host name `edge-01` không có nghĩa là cùng tài nguyên vật lý giữa hai khách hàng; trong hệ thống thực, định danh nguồn phải được chuẩn hóa theo không gian tenant.

### 6.3. Tạo user chỉ đọc/ghi đúng một database

Khi ở CLI bằng tài khoản admin, thay **các chuỗi password placeholder** bằng bí mật mạnh, khác nhau và quản lý bên ngoài repo:

```sql
CREATE USER "acme_prod_reader" WITH PASSWORD 'REPLACE_WITH_SECURE_PASSWORD'
CREATE USER "acme_prod_writer" WITH PASSWORD 'REPLACE_WITH_ANOTHER_SECURE_PASSWORD'
CREATE USER "beta_prod_reader" WITH PASSWORD 'REPLACE_WITH_BETA_SECURE_PASSWORD'
CREATE USER "acme_dev_writer" WITH PASSWORD 'REPLACE_WITH_DEV_SECURE_PASSWORD'

GRANT READ ON "tenant_acme_prod" TO "acme_prod_reader"
GRANT WRITE ON "tenant_acme_prod" TO "acme_prod_writer"
GRANT READ ON "tenant_beta_prod" TO "beta_prod_reader"
GRANT WRITE ON "tenant_acme_dev" TO "acme_dev_writer"

SHOW GRANTS FOR "acme_prod_reader"
SHOW GRANTS FOR "acme_prod_writer"
SHOW GRANTS FOR "beta_prod_reader"
SHOW GRANTS FOR "acme_dev_writer"
```

Đúng kết quả là **mỗi tài khoản chỉ có một grant theo database được chỉ định**, không có `ALL` hoặc quyền trên database của tenant khác. Nếu tenant cần xem raw và rollup của chính mình, quyền `READ` theo database bao trùm hai RP. **Không thể cấp READ chỉ cho `hourly_180d` nhưng cấm raw trong cùng database bằng ACL tích hợp của InfluxDB OSS 1.x.** Nếu chính sách yêu cầu, phải tách database thêm theo phạm vi truy cập hoặc cung cấp một lớp API/dashboard chỉ trả dữ liệu đã tổng hợp.

### 6.4. Kiểm tra quyền bằng HTTP API v1

Phần này **chỉ có ý nghĩa khi authentication đã bật và có admin hợp lệ**; với auth tắt, kết quả không phản ánh các `GRANT`. Dùng **shell Bash**; `curl --user 'username'` nhắc nhập password, giúp tránh đưa password vào command line hoặc file bài học:

```bash
# Dự kiến thành công: reader có quyền đọc database Acme.
curl -i -G --user 'acme_prod_reader' \
  --data-urlencode 'db=tenant_acme_prod' \
  --data-urlencode 'q=SELECT LAST("used_pct") FROM "raw_14d"."node_load" WHERE time >= now() - 1h' \
  'http://localhost:8086/query'

# Dự kiến lỗi authorization: cùng reader không được đọc Beta.
curl -i -G --user 'acme_prod_reader' \
  --data-urlencode 'db=tenant_beta_prod' \
  --data-urlencode 'q=SELECT LAST("used_pct") FROM "raw_14d"."node_load" WHERE time >= now() - 1h' \
  'http://localhost:8086/query'
```

Thành công của truy vấn đầu nên trả JSON kết quả; truy vấn thứ hai phải bị từ chối do **thiếu quyền**, dù measurement/field có tên giống nhau. Chi tiết HTTP status/body lỗi có thể thay đổi theo cấu hình/bản vá; kiểm tra nội dung lỗi thay vì giả định một thông điệp nguyên văn.

Kiểm tra quyền writer với một phép ghi đơn:

```bash
curl -i --user 'acme_prod_writer' -XPOST \
  'http://localhost:8086/write?db=tenant_acme_prod&rp=raw_14d' \
  --data-binary 'node_load,host=edge-02,service=checkout used_pct=48.0'
```

Ghi thành công qua `/write` v1 thường trả **HTTP 204 No Content**; nếu chuyển `db` thành `tenant_beta_prod` với cùng danh tính, request **phải bị từ chối** khi authorization đang được thực thi. Nhờ vậy, bảo vệ đến từ **credential và database quyền hạn**, không phải từ `service`/`host` tag do client tự gửi.

**Giới hạn lab:** Bạn chưa hề chứng minh isolation ở cấp CPU/RAM/disk. Cả ba DB trên vẫn dùng cùng instance. Cũng không dùng lệnh `DROP DATABASE`, `DROP RETENTION POLICY` hoặc `REVOKE` trong bài thực hành vì chúng có thể thay đổi dữ liệu/quyền của người dùng khác nếu chạy nhầm môi trường.

## 7. Thu thập bằng Telegraf và bảo vệ đường ghi

### 7.1. Một writer credential cho đúng một tenant và môi trường

Với InfluxDB 1.x, Telegraf dùng output `outputs.influxdb`. Ví dụ **cấu hình của một agent Acme prod**, minh họa quan hệ giữa endpoint, database, RP và danh tính:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb]]
  urls = ["https://influxdb.example.internal:8086"]
  database = "tenant_acme_prod"
  retention_policy = "raw_14d"
  username = "acme_prod_writer"
  password = "REPLACE_AT_DEPLOY_TIME"
```

Đây là **cấu hình minh họa**, không dùng mật khẩu placeholder trong môi trường thật. Cấp secret qua secret manager/biến môi trường và cơ chế cấu hình phù hợp với bản Telegraf đã cài; giữ secret khỏi log và source control, áp TLS nếu kết nối ra ngoài localhost. `urls` phải trỏ tới endpoint thật trong môi trường triển khai, không phải một địa chỉ demo.

Telegraf ghi metric CPU của máy đang chạy agent vào đúng database/RP vì output đã cấu hình rõ. Nếu chạy agent Beta, phải tạo cấu hình khác với `database = "tenant_beta_prod"` và **writer chỉ có quyền Beta**. Không dùng một tài khoản admin chung cho tất cả agent: nếu một agent bị xâm nhập, token dùng chung làm tăng phạm vi thiệt hại.

**Không tin tenant tag từ client:** Khi nhận telemetry từ thiết bị hoặc bên thứ ba, xác định tenant bằng **danh tính đã xác thực** và phép ánh xạ được kiểm soát trên gateway/collector. Một client độc hại có thể thay `tenant_id=acme` thành `tenant_id=beta` rất dễ; ranh giới đúng là nơi cấp credential/định tuyến có quyền hạn thật.

### 7.2. Tách pipeline đọc/ghi

```mermaid
flowchart LR
    A["Thiết bị / Telegraf Acme"] --> B["Writer Acme prod"]
    C["Thiết bị / Telegraf Beta"] --> D["Writer Beta prod"]
    B --> E["Database Acme prod"]
    D --> F["Database Beta prod"]
    E --> G["Reader Acme prod"]
    F --> H["Reader Beta prod"]
    G --> I["Dashboard Acme"]
    H --> J["Dashboard Beta"]
```

Khi Grafana/dashboard kết nối InfluxDB:

- Dùng datasource/credential có quyền **READ** đúng database/bucket, không dùng writer hoặc admin token.
- Không đưa token database nhiều tenant xuống trình duyệt, URL chia sẻ hoặc client SDK ở phía khách hàng.
- Nếu dashboard cho phép nhập InfluxQL/Flux/SQL tùy ý, **phạm vi credential** phải đủ hẹp để query tự do vẫn không rời tenant được phép.
- Với dashboard nội bộ tổng hợp nhiều tenant, kiểm thử riêng từng biến template, query, panel, export CSV, API và đường alert notification để tránh lộ tên tenant/thiết bị hoặc kết quả chéo.

Trong 2.x, Telegraf output phù hợp là `outputs.influxdb_v2`, cấu hình theo token, organization và bucket; không đổi mỗi tên output mà giữ nguyên cặp `database/retention_policy` của 1.x. Với 3.x, chọn output, URL/API và auth theo sản phẩm/bản được hỗ trợ, thử thực tế với token giới hạn trước khi rollout.

## 8. Retention, cảnh báo, vận hành và chi phí

### 8.1. Retention là chính sách dữ liệu, không phải ranh giới ACL

Một tenant có thể cần dữ liệu CPU raw 14 ngày, hourly rollup 180 ngày, event sự cố quan trọng 365 ngày. Trong OSS 1.x, một database có thể có nhiều RP; nhưng mỗi user có `READ` trên database vẫn có thể đọc **tất cả RP** trong DB đó. Nếu raw event có dữ liệu nhạy cảm còn rollup được phép chia sẻ, hãy cân nhắc **database riêng cho rollup đã lọc/ẩn danh**, hoặc một dịch vụ trung gian áp scope. Không kỳ vọng chỉ tạo thêm RP là đạt yêu cầu bảo mật.

Retention không tự thực hiện downsampling. Cần continuous query (`CQ`) hoặc pipeline xử lý khác tính toán và ghi dữ liệu tổng hợp sang RP/bucket đích. Khi thiết kế rollup:

- Gauge: giữ min/max/mean phù hợp để không mất đỉnh bất thường, tách thiếu dữ liệu khỏi số 0.
- Counter tích lũy: tính delta/rate có xử lý reset, không dùng `MEAN(counter_total)` như throughput.
- Event: `COUNT` theo cửa sổ hỗ trợ thống kê nhưng có thể mất payload/thứ tự của từng sự kiện nếu xóa raw.

### 8.2. Chia trách nhiệm vận hành

| Hạng mục | Theo tenant | Theo environment | Theo instance |
|---|---|---|---|
| Quyền read/write | Identity riêng, quyền tối thiểu | Dev writer không có quyền prod | Admin tách khỏi ứng dụng |
| Retention | Kỳ hạn theo hợp đồng/SLA | Dev thường ngắn hơn prod | Disk capacity toàn hệ thống |
| Backup và khôi phục | Rõ phạm vi tenant và thời điểm | Thử khôi phục ở môi trường cách ly | Lịch backup, mã hóa, storage |
| Giám sát ingest | Success/error/lag theo tenant | Alert prod ưu tiên khác dev | Disk, CPU, RAM, queue, shard và series |
| Chi phí | Dung lượng/series/query theo tenant | Tách baseline dev/prod | Quota và năng lực tài nguyên |
| Cảnh báo | Gửi đúng nhóm chịu trách nhiệm | Không gửi thử nghiệm như sự cố prod | Theo dõi mất dữ liệu và lỗi hệ thống |

**Cardinality và noisy neighbor:** Một tenant có hàng triệu tag value `request_id` có thể làm chỉ mục và truy vấn tốn tài nguyên trên instance chung. Giám sát số series và write rate theo tenant, kiểm tra số host/device/route thực tế, giới hạn số chiều động ở nguồn. Nếu bản OSS 1.x không cung cấp quota theo tenant đáp ứng yêu cầu, thực hiện giới hạn ở collector/gateway hoặc bố trí instance riêng.

**Backup/khôi phục:** Bản sao lưu hạ tầng có thể chứa dữ liệu của nhiều tenant cùng lúc. Việc export, sao chép, khôi phục tenant A sang môi trường kiểm thử hoặc chia sẻ dump cho đội hỗ trợ phải có kiểm soát quyền và bí mật tương đương với truy cập production. Thử khôi phục theo tenant để xác minh không nhập nhầm dữ liệu tenant khác. Retention **không thay thế backup**, và backup **không thay thế** chính sách retention/xóa dữ liệu theo hợp đồng.

### 8.3. Cảnh báo phải gắn đúng chủ thể và quyền gửi

Ví dụ lỗi cảm biến:

```sql
SELECT LAST("temperature_c")
  FROM "room_temp"
  WHERE time >= now() - 10m
  GROUP BY "site", "device"
```

Query này chỉ cho thấy giá trị gần đây trong database đã chọn; công cụ cảnh báo phải:

1. Chạy bằng credential chỉ được đọc **đúng tenant/environment** hoặc qua dịch vụ cảnh báo được ủy quyền.
2. Kiểm tra dữ liệu **còn mới** và có đủ mẫu, không suy “không có point” = hoạt động tốt.
3. Gửi notification đúng nhóm người nhận, tránh đưa tên site/host, đường dẫn dashboard, log hoặc payload của tenant khác vào message.
4. Tách quy tắc và kênh alert prod/dev; thử nghiệm cấu hình với dữ liệu mô phỏng trước khi bật notify trên production.

Các công cụ như Kapacitor/Chronograf/Grafana có thể hỗ trợ cảnh báo tùy phiên bản và hạ tầng. Bản thân `SELECT` InfluxQL không tự phát email hoặc tạo phân quyền thông báo.

## 9. Khi nào cần nâng cấp mức cách ly?

Chọn ít đối tượng quản trị khi hệ thống còn nhỏ là hợp lý, nhưng cần biết **tín hiệu phải nâng cấp**:

- **Từ shared DB + tag sang DB/bucket riêng:** người dùng/thiết bị cần query trực tiếp bằng credential riêng; có yêu cầu xóa/retention khác nhau; rủi ro thiếu bộ lọc tenant trở nên không chấp nhận được.
- **Từ DB/bucket riêng sang instance riêng:** một tenant tăng write/query/cardinality quá lớn; cần backup/khôi phục độc lập, lịch bảo trì khác hoặc chính sách cách ly tài nguyên/dữ liệu nghiêm ngặt.
- **Từ writer chung sang writer riêng:** cần thu hồi quyền một thiết bị/tenant mà không gián đoạn tenant khác; cần audit nguồn ghi và không muốn một credential có phạm vi rộng.

### 9.1. Kế hoạch di chuyển tenant an toàn

Giả sử đang lưu Acme/Beta trong `telemetry` với tag `tenant_id`, muốn chuyển Acme sang `tenant_acme_prod`:

1. **Lập inventory:** measurement, field/tag, timestamp precision, RP, CQ, dashboard, cảnh báo, token, nguồn Telegraf và retention thực tế.
2. **Tạo đích** với RP/bucket, schema contract, credential và backup riêng; kiểm thử quyền của Acme **không đọc/ghi được Beta**.
3. **Backfill có phạm vi rõ:** chỉ sao chép các point Acme từ nguồn đáng tin cậy, kiểm tra filter tenant và đối chiếu theo khoảng/measurement; với InfluxQL 1.x, `SELECT ... INTO` có thể dùng để chuyển trong cùng instance nhưng phải bảo toàn tags bằng `GROUP BY *` khi phù hợp, chia khung thời gian để tránh tải lớn và xử lý các khác biệt schema.
4. **Chuyển ingest:** cập nhật định tuyến/credential từng producer; tránh ghi hai lần không kiểm soát hoặc mất point ở ranh giới cutover. Theo dõi metric source/target, độ trễ, trùng timestamp.
5. **Chuyển query/dashboard:** cập nhật datasource tenant-specific, alert và quyền người dùng; kiểm thử query sai tenant bị từ chối.
6. **Thu hồi quyền cũ:** sau khi xác minh đọc/ghi, ngừng cấp broad credential và xử lý nguồn legacy theo retention/xóa có phê duyệt.

Nếu đang dùng cơ sở dữ liệu chung, **chỉ đổi tag** không chuyển dữ liệu sang security boundary mới. Nếu đang dùng DB riêng nhưng các token vẫn có `ALL` trên mọi database, migration quyền **chưa hoàn thành**. Mọi thay đổi có ảnh hưởng dữ liệu sản xuất cần kế hoạch rollback và phương án khôi phục.

## 10. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| “Tag `tenant_id` là đủ để chặn truy cập chéo” | Tag là chiều query; credentials có quyền rộng có thể bỏ filter | DB/bucket với quyền tương ứng hoặc gateway thực thi scope |
| “RP `raw_a` và `raw_b` là hai miền quyền” | OSS 1.x cấp quyền theo database, bao gồm mọi RP | Tách database nếu cần quyền khác nhau |
| “Dùng measurement `cpu_acme`/`cpu_beta` là đã tách tenant” | User `READ` trên DB thấy cả hai measurement | Dùng database hoặc isolation layer phù hợp |
| “Một admin token trong tất cả Telegraf đỡ phiền” | Lộ một secret có thể cho phép ghi/xem mọi tenant | Service account chỉ có `WRITE` theo đích |
| “Có `_prod` trong tên DB là đủ an toàn” | Cùng credential vẫn có thể có quyền dev và prod | Credential riêng, kiểm thử denied access |
| “Bucket riêng tức là CPU/disk riêng” | Nhiều bucket cùng instance chia sẻ tài nguyên | Quota/gateway hoặc instance riêng khi cần |
| “Chỉ đặt `WHERE tenant_id` trong dashboard là bảo mật” | User có thể thay query, export hoặc dùng API khác | Scoped datasource/token và thử mọi đường truy vấn |
| “Đọc được raw là đọc được cả rollup, vẫn ổn vì khác RP” | Quyền database 1.x không hạn chế theo RP | Tách các mức dữ liệu cần quyền khác nhau |
| “Bỏ hết tenant_id khỏi dữ liệu riêng nên không cần registry” | Dễ nhầm đích khi routing/backup/migration | Registry tenant → database, owner, credential và policy |
| “Không có metric lỗi nghĩa là tenant khỏe mạnh” | Collector/token/ingest pipeline có thể ngừng hoạt động | Heartbeat, missing-data alert, per-tenant write success/lag |

## 11. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Chọn ranh giới đúng

Một hệ thống có 8 tenant. Tất cả dữ liệu được truy cập **chỉ qua backend nội bộ**, backend tự xác thực tenant và áp bộ lọc truy vấn. Sau sáu tháng, hai khách hàng muốn cấp **InfluxDB credentials trực tiếp** cho công cụ BI của họ. Hỏi thiết kế một shared DB + `tenant_id` có còn là ranh giới quyền phù hợp trong InfluxDB OSS 1.x không?

**Đáp án:** Không nếu khách hàng được chạy InfluxQL tùy ý trực tiếp bằng credential `READ` trên shared DB: họ có thể bỏ điều kiện `WHERE tenant_id` và đọc tenant khác. Cần DB riêng với `GRANT READ` theo database hoặc một gateway trung gian thực thi quyền thật và không cho bypass. Backend đã kiểm soát query có thể tiếp tục dùng shared DB cho tác vụ nội bộ nếu kiểm soát được rủi ro.

### Bài 2 — Thiết kế ma trận quyền

Bạn có ba không gian: `tenant_acme_prod`, `tenant_acme_dev`, `tenant_beta_prod`. Hãy cấp quyền cho: (a) dashboard Acme prod chỉ đọc; (b) collector Acme dev chỉ ghi; (c) dashboard Beta prod chỉ đọc.

**Đáp án minh họa cho user đã được tạo trong 1.x:**

```sql
GRANT READ ON "tenant_acme_prod" TO "acme_prod_reader"
GRANT WRITE ON "tenant_acme_dev" TO "acme_dev_writer"
GRANT READ ON "tenant_beta_prod" TO "beta_prod_reader"
```

Mỗi danh tính không nhận thêm quyền nào trên DB còn lại. Trong hệ thống có auth, thử truy vấn/ghi cố ý sang database khác và xác minh **authorization denied**.

### Bài 3 — Retention khác quyền truy cập ra sao?

Acme muốn giữ raw metric 14 ngày, rollup hourly 180 ngày; nhóm hỗ trợ bên ngoài chỉ được thấy rollup. Có nên dùng `raw_14d` và `hourly_180d` trong **cùng một DB** rồi cấp quyền `READ` cho nhóm hỗ trợ?

**Đáp án:** Không nếu phải chặn nhóm hỗ trợ đọc raw bằng quyền tích hợp của OSS 1.x. `READ` trên database bao gồm cả hai RP. Hãy tách rollup đã được làm sạch sang database riêng với reader chỉ có quyền trên DB đó, hoặc cung cấp API trung gian cho dữ liệu tổng hợp và không cấp truy cập InfluxDB rộng.

### Bài 4 — Ước lượng cardinality và nơi cần giới hạn

Mỗi tenant có 100 thiết bị, mỗi thiết bị xuất 5 loại measurement; hệ thống có 40 tenant. Nếu mỗi measurement có một series/thiết bị và tags không thay đổi, số series **xấp xỉ** bao nhiêu? Điều gì xảy ra nếu thêm một tag `request_id` có 10.000 giá trị mới **trên mỗi thiết bị/measurement**?

**Đáp án:** Ước lượng ban đầu là `40 × 100 × 5 = 20.000 series` theo giả thiết đơn giản. Nếu mỗi series nền mang 10.000 request ID khác nhau và mọi kết hợp được ghi, số tổ hợp có thể lên tới `20.000 × 10.000 = 200 triệu series`. Đây là ước lượng về số chuỗi logic, không phải dự báo bộ nhớ chính xác. Tránh tag request ID, chuyển ID vào field/log/trace; áp kiểm soát cardinality và tốc độ ingest trước khi tenant gây tác động tới instance chung.

### Bài 5 — Chẩn đoán một vụ truy cập chéo

Grafana có hai dashboard Acme và Beta nhưng cả hai dùng chung datasource `influx_admin`. Query Acme có `WHERE "tenant_id"='acme'`, Beta có `WHERE "tenant_id"='beta'`. Một người dùng có quyền chỉnh sửa query trong panel Acme đã nhìn thấy dữ liệu Beta. Viết ba việc cần làm ngay và thay đổi kiến trúc dài hạn.

**Gợi ý đáp án:** (1) Tạm thu hồi quyền chỉnh sửa/query tùy ý và credential quá rộng; (2) kiểm tra phạm vi lộ dữ liệu và audit các query/data exports; (3) thay datasource bằng reader đã giới hạn, kiểm tra mọi panel/export/API. Dài hạn: DB/bucket riêng với scoped credentials, template dashboard chuẩn, kiểm thử cross-tenant denied access và quản lý secret/role tập trung. Đừng chỉ khóa biến template trong giao diện: quyền datasource vẫn cần thực thi ở server.

## 12. Ghi nhớ và nguồn tham khảo

- **Tenant tag là mô hình dữ liệu; database/bucket/token hoặc instance mới là các thành phần có thể tạo ranh giới quyền tùy phiên bản.** Không coi `WHERE` là ACL.
- **InfluxDB OSS 1.x cấp `READ/WRITE/ALL` trên database**, không phân quyền theo RP/measurement/tag. RP dùng cho retention và tổ chức lưu trữ, không thay thế tách quyền.
- **InfluxDB 2.x dùng org/bucket/token**; cấp token phạm vi hẹp theo bucket và xác minh cấu hình. **InfluxDB 3.x phải kiểm tra edition/bản phát hành** để biết ranh giới quyền database và API có thực thi yêu cầu không.
- **Môi trường prod/dev cần credential và chính sách riêng**, và có thể cần instance riêng để tách tải/tác động vận hành.
- **Telegraf, Grafana và backend** phải dùng danh tính theo nhiệm vụ, định tuyến tenant dựa trên nguồn xác thực, không dựa trên tag do client tự cung cấp.
- **Retention, CQ/rollup, backup, alert và cardinality** đều phải được lên kế hoạch theo tenant; nhiều DB/bucket trên một instance vẫn chia sẻ tài nguyên.

Nguồn chính thức nên tra cứu theo **đúng bản đang triển khai**:

1. [InfluxDB OSS v1 — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — bật authentication, user, `GRANT`, phạm vi quyền database và API.
2. [InfluxDB OSS v1 — Manage users and permissions](https://docs.influxdata.com/influxdb/v1/query_language/manage-user/) — `CREATE USER`, `GRANT READ/WRITE`, `SHOW GRANTS` và `REVOKE`.
3. [InfluxDB OSS v1 — Manage database and retention policy](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `CREATE DATABASE`, `CREATE RETENTION POLICY`, `DEFAULT`, `DURATION`.
4. [InfluxDB OSS v1 — HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/) và [Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — cách ghi/đọc và tổ chức point.
5. [InfluxDB OSS 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) và [Manage buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — quyền token, bucket và retention.
6. [InfluxDB 3 Core documentation](https://docs.influxdata.com/influxdb3/core/) — xác minh authentication/authorization, database và query/API theo phiên bản.
7. [Telegraf outputs](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — phân biệt `outputs.influxdb` với `outputs.influxdb_v2` và các output cho bản InfluxDB tương ứng.
