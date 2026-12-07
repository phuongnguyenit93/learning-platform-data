# Tạo organization, bucket và quản lý định danh trong InfluxDB 2.x

> **Chương:** Quản trị tài nguyên  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phiên bản mục tiêu:** InfluxDB **OSS 2.x** (TSM), sử dụng `influx` CLI **2.x**, UI hoặc HTTP API `/api/v2`. Bài sử dụng tên tài nguyên ví dụ `factory-ops`, `telemetry_raw`, `telemetry_hourly`; không thực thi các thao tác quản trị trên máy sản xuất.

## 1. Bức tranh tổng thể: tổ chức, nơi lưu và danh tính

Một nhà máy muốn thu thập nhiệt độ từ cảm biến bằng Telegraf, giữ dữ liệu thô 14 ngày, lưu chỉ số tổng hợp theo giờ một năm và cấp quyền đọc dashboard cho nhóm vận hành. Muốn triển khai bài toán này trong **InfluxDB 2.x**, ta cần hiểu bốn đối tượng khác nhau:

1. **Organization (org):** không gian làm việc chứa bucket, dashboard, task, thành viên, token và các tài nguyên liên quan.
2. **Bucket:** nơi lưu dữ liệu chuỗi thời gian và đặt chính sách **retention**. Một org có thể có nhiều bucket.
3. **User và membership:** danh tính người dùng đăng nhập InfluxDB; user phải được gắn với org thích hợp, và vai trò thành viên/chủ sở hữu phải được quản lý rõ.
4. **API authorization/token:** thông tin xác thực và tập quyền cụ thể dùng khi CLI, Telegraf, SDK, HTTP API hay dashboard truy cập dữ liệu.

Tên org hoặc bucket **không phải token**, và token **không phải mật khẩu đăng nhập của người dùng**. Một user là thành viên org không có nghĩa mọi chương trình tự động được quyền ghi mọi bucket. Các chương trình thường dùng API token có quyền phù hợp.

```mermaid
flowchart TD
    I["InfluxDB OSS 2.x instance"] --> O["Organization: factory-ops"]
    O --> BR["Bucket: telemetry_raw (14 ngày)"]
    O --> BA["Bucket: telemetry_hourly (365 ngày)"]
    O --> U["Users / memberships"]
    U --> ADM["Người quản trị / vận hành"]
    U --> BOT["Định danh service / collector"]
    BOT --> WT["Write-only token"]
    ADM --> RT["Read-only / quản trị theo phạm vi"]
    WT --> BR
    RT --> BR
    RT --> BA
    BR --> TD["Measurement + tags + fields + timestamp"]
    BA --> AG["Dữ liệu tổng hợp theo giờ"]
```

Sơ đồ mô tả **quyền mong muốn**, không phải đồ thị quyền được InfluxDB tự sinh. Bucket `telemetry_hourly` không tự nhận dữ liệu từ `telemetry_raw`; phải có task hoặc pipeline downsampling thực sự ghi kết quả. Token ghi và token đọc nên được cấp riêng theo nguyên tắc quyền tối thiểu.

**Kết quả học tập:** sau bài này, bạn có thể tạo và tra cứu org/bucket bằng CLI, phân biệt tên hiển thị với ID nội bộ, tạo user và membership, tạo token theo từng bucket, kiểm chứng bằng ghi–truy vấn từ Telegraf/Flux, xử lý lỗi quyền truy cập và duy trì token an toàn.

## 2. Phân biệt đúng các thế hệ InfluxDB

| Nội dung | InfluxDB 1.x | **InfluxDB 2.x OSS (bài này)** | InfluxDB 3 Core |
|---|---|---|---|
| Cấp chứa dữ liệu | Database + retention policy | **Organization + bucket** | Database + table |
| Đơn vị theo loại phép đo | Measurement | Measurement | Table |
| Khởi tạo tài nguyên | InfluxQL/CLI 1.x | `influx setup`, `influx org`, `influx bucket` | `influxdb3` CLI / API 3.x |
| Xác thực | User/password và cơ chế auth 1.x | User và **API token** có quyền tài nguyên | Token/permissions của sản phẩm 3.x |
| Ngôn ngữ truy vấn thường dùng | InfluxQL | **Flux**; có thể dùng InfluxQL qua compatibility với cấu hình phù hợp | SQL/InfluxQL; **không hỗ trợ Flux** |
| Đường ghi mẫu | `/write?db=...` | **`/api/v2/write?org=...&bucket=...`** | API v3/native hoặc compatibility theo bản |

Không đem `influx org create` hoặc `influx bucket create` chạy trên InfluxDB 1.x. Không suy đoán rằng `org` và `bucket` trên 2.x tương đương hoàn toàn với mô hình trong 3 Core.

### 2.1. Cấp tài nguyên không quyết định schema bên trong

Trong bucket `telemetry_raw`, ta có thể ghi:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0
cpu,host=api-01 usage_idle=82.3
```

`environment` và `cpu` là **measurements**, `site`, `device_id`, `host` là tags, và giá trị số nằm trong fields. Hai dòng không có timestamp sẽ được server gán thời gian ghi; phù hợp với bài thử “dữ liệu mới nhất”. Khi cần timestamp gốc của sensor để xử lý gửi trễ, phải truyền timestamp và độ chính xác đúng.

**Bucket không phải measurement:** một bucket có thể chứa nhiều measurements; retention và quyền ghi/đọc đặt ở cấp bucket, không tự động khác nhau chỉ vì tên measurement khác.

## 3. Chuẩn bị một instance InfluxDB 2.x đã cài và chạy

Bài tập giả định một InfluxDB OSS 2.x đang phục vụ qua `http://127.0.0.1:8086`, có `influx` CLI 2.x. Với máy thực tế, thay URL bằng HTTPS nội bộ và xác nhận phiên bản trước khi quản trị.

```bash
influx version
influx ping
influx org --help
influx bucket --help
influx user --help
influx auth --help
```

Nếu `influx version` không ra CLI 2.x, hãy cài CLI 2.x phù hợp với server; việc `influxd` chạy không bảo đảm `influx` đã được cài riêng. `influx ping` chỉ kiểm tra kết nối/health; nó **không thay thế** việc xác minh có quyền quản trị.

### 3.1. Setup lần đầu và operator token

InfluxDB 2.x **mới cài, chưa setup** cần tạo user ban đầu, org, bucket và **operator API token**. Một trong hai cách:

- Mở UI `http://127.0.0.1:8086`, chọn Get Started, nhập username/password/org/bucket, rồi **lưu operator token** vào secret manager.
- Dùng CLI tương tác `influx setup` để được hỏi các giá trị cần thiết. Đây là thao tác **một lần cho instance chưa khởi tạo**, không phải lệnh chạy lại trước mỗi bài lab.

```bash
# Chỉ chạy trên instance InfluxDB OSS 2.x CHƯA setup.
influx setup
```

Operator token được phép đọc/ghi **mọi org** trong instance InfluxDB OSS 2.x. Nó có quyền cao nhất, nên chỉ dùng cho bootstrap, tài nguyên hệ thống hoặc tác vụ cần quyền operator. Sau đó tạo token theo **một org** hoặc **một bucket** cho công việc thường ngày.

Trong phần còn lại, giả sử instance đã setup và người làm lab có operator token được lưu an toàn. **Không tạo operator token mới cho từng agent** và không sao chép token vào bài tập, ảnh chụp màn hình hoặc Git.

### 3.2. Cấu hình CLI và thứ tự ưu tiên credential

CLI 2.x có thể lấy kết nối từ flags, biến môi trường hoặc cấu hình đã lưu. Tài liệu InfluxData mô tả thứ tự ưu tiên: **flags > environment > active CLI config**. Để lab dễ kiểm soát, nên dùng các biến do terminal/secret manager cung cấp:

```bash
# Trên Bash/Linux: token phải đã được nạp từ nơi lưu bí mật.
export INFLUX_HOST='http://127.0.0.1:8086'
test -n "$INFLUX_TOKEN"

influx version
influx org list
```

`INFLUX_TOKEN` trong đoạn trên là **token quản trị** của session hiện tại. `test -n` chỉ kiểm tra biến đã được gán; không in token. Tránh dùng `set -x`, chụp màn hình terminal, bật HTTP debug hay ghi toàn bộ environment vì có thể để lộ credential.

Có thể dùng `influx config create` để lưu host/org/token cho CLI, nhưng token có thể hiện trong file cấu hình. Nếu dùng cách này, phải giới hạn quyền truy cập file, quản lý vòng đời token và tránh commit cấu hình. Với script, môi trường tách biệt hoặc secret manager thường dễ kiểm soát hơn.

## 4. Tạo organization: một không gian làm việc rõ trách nhiệm

Organization là vùng chứa có danh tính và tập tài nguyên riêng: buckets, dashboards, tasks, người dùng và thông tin API token. Ví dụ doanh nghiệp có một org `factory-ops` để phục vụ vận hành nhà máy; không bắt buộc một org cho mỗi thiết bị hay mỗi measurement.

### 4.1. Thao tác bằng UI

Trên UI của InfluxDB OSS 2.x, dùng menu tài khoản (Account dropdown) → **Create Organization**; nhập Organization Name và Bucket Name khởi đầu, sau đó Create. Theo luồng UI được tài liệu mô tả, thao tác tạo org sẽ yêu cầu **bucket ban đầu**.

Nếu chỉ muốn tạo org qua CLI rồi tự chọn nhiều bucket, dùng bước 4.2; không chạy cả hai cách với cùng tên nếu org đã tồn tại.

### 4.2. Thao tác bằng CLI (đường thực hành chính)

```bash
# Yêu cầu token có quyền tạo organization; trong OSS 2.x thường dùng operator.
influx org create \
  --name factory-ops \
  --description "Telemetry cho van hanh nha may"

# Xác minh tên, ID và mô tả.
influx org list
```

**Đọc đầu ra:** tên `factory-ops` là tên quản trị dễ nhớ, còn **org ID** là định danh do server cấp và thường được dùng trong JSON API hoặc cấu hình khi cần tránh nhầm trùng tên. Chúng **không được giả định giống nhau**.

```text
Ví dụ minh họa, không phải ID thực trên máy của bạn:
ID                    Name
<org-id-do-server-cap> factory-ops
```

Nếu cần dùng org ID trong API, lấy ID **từ output thực tế**, lưu như metadata cấu hình. Không tự tạo một ID từ tên, không sao chép ví dụ ở trên rồi dùng làm giá trị thật.

### 4.3. Đặt ranh giới org theo yêu cầu vận hành

Một org có thể đại diện một đơn vị vận hành, môi trường độc lập hoặc vùng quản trị dữ liệu. Hỏi trước khi tạo:

- Ai sở hữu dữ liệu và dashboard? Ai được phép tạo bucket hoặc token?
- Có cần tách quyền, vòng đời người dùng và môi trường dev/staging/prod?
- Các bucket thuộc cùng đơn vị có thể chia sẻ cơ chế quản trị và cách theo dõi không?
- Có bao nhiêu bucket/series được ghi hoặc truy vấn thường xuyên?

**Giới hạn thực tế:** tài liệu InfluxDB **OSS 2.10** nêu một instance thường hỗ trợ khoảng **20 bucket đang hoạt động** trên tất cả org tùy workload; nhiều hơn có thể ảnh hưởng hiệu năng. Đây là hướng dẫn năng lực, **không phải quy tắc cứng cho mọi phiên bản hay số tối đa được bảo đảm**. Vì vậy không tạo một org và bucket cho từng sensor mà không có lý do quản trị/retention rõ ràng.

## 5. Tạo bucket và thiết kế retention

Bucket là nơi lưu time series trong org. Mỗi bucket có **ID riêng**, tên, org sở hữu và chính sách retention. Trong 2.x, nhiều measurement có thể nằm chung một bucket; chính sách retention áp dụng cho dữ liệu của bucket đó.

Với bài toán nhà máy:

| Bucket | Mục tiêu | Retention ví dụ | Ai được quyền |
|---|---|---|---|
| `telemetry_raw` | Dữ liệu thô từng 10 giây hoặc từng phút | **14 ngày** | Telegraf ghi, dịch vụ giám sát đọc |
| `telemetry_hourly` | AVG/MIN/MAX/COUNT theo giờ đã tổng hợp | **365 ngày** | Pipeline tổng hợp ghi, BI/dashboard đọc |
| `sandbox_metrics` (tùy chọn lab) | Dữ liệu thử nghiệm ngắn | **2 ngày** | Nhóm thử nghiệm |

### 5.1. Tạo bucket bằng CLI

```bash
influx bucket create \
  --org factory-ops \
  --name telemetry_raw \
  --retention 14d \
  --description "Diem do tho tu cam bien va metrics"

influx bucket create \
  --org factory-ops \
  --name telemetry_hourly \
  --retention 365d \
  --description "Chi so tong hop theo gio"

# Kiểm tra tên, org, bucket ID và retention sau khi tạo.
influx bucket list --org factory-ops
```

`--retention` dùng đơn vị thời gian như `h`, `d`, `w`. InfluxDB OSS 2.x quy định **retention tối thiểu 1 giờ**. `--retention 0` là **không hết hạn** (về cấu hình) và cũng là mặc định CLI nếu không khai báo; điều đó không đồng nghĩa dữ liệu được backup hoặc hạ tầng có dung lượng vô hạn.

**Không nhầm retention với tốc độ sampling:** retention 14 ngày nghĩa là dữ liệu đủ cũ sẽ được hệ thống xóa theo chính sách; không phải mỗi point tự được downsample theo giờ. Việc xóa có thể diễn ra theo tiến trình quản lý shard/retention, không nên kỳ vọng chính xác đến từng giây tại thời điểm hết hạn.

### 5.2. Bucket ID và org ID dùng ở đâu?

Ví dụ sau khi `influx bucket list --org factory-ops`, ta đọc được ID server cấp cho `telemetry_raw` và đặt biến **bằng giá trị thật**:

```bash
# THAY giá trị mẫu bằng bucket ID lấy từ lệnh influx bucket list.
RAW_BUCKET_ID='YOUR_REAL_BUCKET_ID'
test -n "$RAW_BUCKET_ID"
```

- `--bucket telemetry_raw` trong `influx write` dùng **tên bucket**.
- `--write-bucket "$RAW_BUCKET_ID"` trong `influx auth create` dùng **bucket ID**, không phải tên.
- JSON API tạo bucket dùng **orgID**, không phải tên hiển thị.
- Không coi ID thay thế tên ở mọi CLI: phải đọc flag `--name`, `--id`, `--org`, `--org-id` của từng lệnh.

### 5.3. Tạo bucket qua HTTP API — phương án thay thế CLI

Nếu tự động hóa cần HTTP API, endpoint là `POST /api/v2/buckets`. Giả định đã có org `factory-ops` và biết **org ID thực tế**, tạo một **bucket khác tên** để không lặp lệnh CLI ở trên:

```bash
# Ví dụ cho Bash, cần token đủ quyền và org ID thật.
export INFLUX_ORG_ID='YOUR_REAL_ORG_ID'

curl --fail-with-body --show-error \
  --request POST \
  "$INFLUX_HOST/api/v2/buckets" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/json' \
  --data '{
    "orgID": "'"$INFLUX_ORG_ID"'",
    "name": "sandbox_metrics",
    "retentionRules": [
      {"type": "expire", "everySeconds": 172800}
    ]
  }'
```

`172800` giây = 2 ngày; nếu muốn lưu vô hạn, API dùng quy tắc retention tương ứng theo tài liệu (thường `everySeconds: 0`). `curl --fail-with-body` phụ thuộc phiên bản curl; nếu máy không hỗ trợ, dùng `--fail --show-error` và xem HTTP status/response phù hợp. Không đưa giá trị placeholder vào request thật.

**Cách xác minh qua API** với token có quyền đọc bucket metadata: `GET /api/v2/buckets?orgID=...`, hoặc thực tế dễ hơn là dùng `influx bucket list --org factory-ops`.

## 6. Quản lý định danh: user, membership, owner và ID

Trong InfluxDB OSS 2.x, **user** là một identity có username/password để đăng nhập UI, có **user ID** do server cấp. Membership xác định user thuộc org nào; API token cung cấp quyền tác động tài nguyên. Các đối tượng này liên quan nhau nhưng không trùng nhau.

| Đối tượng | Nhận diện bằng | Dùng để |
|---|---|---|
| Organization | Org name và **org ID** | Không gian làm việc/quản trị |
| Bucket | Bucket name và **bucket ID** | Nơi ghi/query time series, retention |
| User | Username và **user ID** | Danh tính người thao tác và chủ token |
| Membership | Cặp org + user; có thể có quyền owner | Xác định thành viên/chủ tổ chức |
| Authorization | Authorization ID, **token secret**, permissions | Cho CLI/API/Telegraf truy cập có giới hạn |
| Device identity | Tag `device_id` hoặc metadata riêng trong point | Nhận diện nguồn đo; **không phải** InfluxDB user |

**Tách hai loại “định danh”:** `device_id=s07` trong dữ liệu cảm biến là **tag nghiệp vụ**; nó không thể đăng nhập hay tự có quyền ghi bucket. Một collector/Telegraf đại diện thiết bị thông qua một API token được cấp quyền ghi.

### 6.1. Tạo user trong CLI OSS 2.x

Tài liệu tạo user của InfluxDB OSS v2 hướng dẫn dùng `influx user create` với token đủ quyền (thường là operator) và gán org. Để tránh lộ mật khẩu trên command line/history, **bỏ cờ `--password` để CLI hỏi tương tác** nếu phiên bản client hỗ trợ:

```bash
# Đang dùng token quản trị của instance.
influx user create \
  --org factory-ops \
  --name collector_manager

influx user create \
  --org factory-ops \
  --name dashboard_reader

influx user list
```

Tạo user bằng UI không đồng nhất giữa những sản phẩm InfluxDB; tài liệu tạo user cho **InfluxDB OSS v2** hướng dẫn **CLI** để tạo user bổ sung. Đừng lấy màn hình giao diện của Cloud/3.x làm bằng chứng nút tương ứng phải có ở bản OSS 2.x đang chạy.

Một user có thể thuộc nhiều org; không tạo các user trùng nhau chỉ vì họ làm việc với nhiều team. Khi một user đã tồn tại, dùng thao tác **thêm membership**.

### 6.2. Thêm user hiện có vào một org

```bash
# Xem user ID thực, rồi thay USER_ID bên dưới.
influx user list

USER_ID='YOUR_REAL_USER_ID'

influx org members add \
  --name factory-ops \
  --member "$USER_ID"

influx org members list --name factory-ops
```

Chỉ chạy `members add` khi user **chưa thuộc** org; nếu vừa tạo user với `--org factory-ops`, nên kiểm tra membership trước để tránh thao tác thừa hoặc báo conflict.

**Quyền owner:** lệnh `influx org members add` có cờ `--owner` nhưng đòi quyền operator và có phạm vi đặc biệt. Đây không phải cờ mặc định để “giúp user thao tác dễ hơn”; chỉ dùng cho người thực sự được ủy quyền quản trị. Với collector tự động, membership/owner không thay thế việc cấp **write token vào bucket xác định**.

### 6.3. Tài khoản người dùng và tài khoản dịch vụ

Nên phân nhóm danh tính:

- **Human user:** người vận hành, người phân tích, người quản trị; dùng mật khẩu/SSO nếu sản phẩm và triển khai hỗ trợ.
- **Service/collector identity:** định danh ổn định cho Telegraf, task hoặc ứng dụng, với token hẹp. Tránh gắn token dài hạn của dịch vụ vào tài khoản nhân viên sắp chuyển bộ phận.

Theo tài liệu InfluxData, **token thuộc một user** và token ngừng hoạt động nếu **user tạo ra token bị xóa**. Vì vậy quản lý owner của token và quy trình nghỉ việc/đổi nhân sự là một phần vận hành, không chỉ câu chuyện đặt tên token.

## 7. Tạo API token theo nguyên tắc quyền tối thiểu

InfluxDB OSS 2.x có ba nhóm token thường gặp:

| Loại | Phạm vi | Dùng khi nào |
|---|---|---|
| **Operator token** | Mọi org và tài nguyên trong instance OSS 2.x | Bootstrap, thao tác hệ thống thật sự cần toàn quyền |
| **All Access token** | Mọi tài nguyên trong **một org** | Quản trị riêng org, tạo bucket/task/dashboard và token khi đủ quyền |
| **Read/Write token** | Chỉ read và/hoặc write vào các **bucket được chỉ định** | Telegraf, ứng dụng ghi, dashboard/Grafana, pipeline |

**Nguyên tắc thiết kế:** Telegraf chỉ cần `write` vào bucket raw; dashboard thường chỉ cần `read`; pipeline tổng hợp cần `read` từ raw **và** `write` vào summary. Không dùng operator token ở mọi agent.

### 7.1. Tạo write-only token cho Telegraf

Lấy bucket ID từ `influx bucket list --org factory-ops`. Token đang dùng để **cấp token** phải có quyền `write: authorizations` thích hợp, ví dụ operator hoặc token quản trị đã được cấp quyền.

```bash
RAW_BUCKET_ID='YOUR_REAL_BUCKET_ID'

influx auth create \
  --org factory-ops \
  --user collector_manager \
  --write-bucket "$RAW_BUCKET_ID" \
  --description "telegraf-write-telemetry-raw"
```

**Hãy thay placeholder trước khi chạy.** Cờ `--write-bucket` nhận **ID**, không nhận tên. Cờ `--user` liên kết authorization mới với username được phép quản lý; dùng danh tính collector thay vì tài khoản nhân viên cá nhân khi thiết kế vận hành dài hạn.

CLI sẽ trả metadata và **token mới** tại thời điểm tạo. Lưu secret trong vault/secret manager được phép; không copy token vào file bài, issue tracker, wiki hoặc log. Với bản đã bật hashing (OSS 2.9.0+ mặc định), **giá trị token không thể khôi phục từ metadata sau này**; nếu mất secret phải phát hành token mới và chuyển client sang token mới.

### 7.2. Tạo read-only token cho dashboard

```bash
influx auth create \
  --org factory-ops \
  --user dashboard_reader \
  --read-bucket "$RAW_BUCKET_ID" \
  --description "dashboard-read-telemetry-raw"
```

Nếu dashboard cũng cần đọc `telemetry_hourly`, tạo token mới với **hai cờ `--read-bucket <ID>`** hoặc cập nhật cấu hình datasource dùng token tương ứng; không tự cấp quyền ghi chỉ để xem biểu đồ.

Một authorization có thể chứa nhiều quyền; **không sửa in-place danh sách quyền của token đã tạo**. Khi đổi phạm vi read/write, cách làm chuẩn là cấp token mới với quyền đúng, thay secret ở client, thử kết nối, rồi vô hiệu hóa token cũ.

### 7.3. Token cho pipeline downsampling

Pipeline tổng hợp cần quyền tối thiểu theo **hai hướng**:

- `read` đối với bucket `telemetry_raw`.
- `write` đối với bucket `telemetry_hourly`.

```bash
RAW_BUCKET_ID='YOUR_REAL_RAW_BUCKET_ID'
HOURLY_BUCKET_ID='YOUR_REAL_HOURLY_BUCKET_ID'

influx auth create \
  --org factory-ops \
  --read-bucket "$RAW_BUCKET_ID" \
  --write-bucket "$HOURLY_BUCKET_ID" \
  --description "downsample-raw-to-hourly"
```

Một pipeline được chạy bằng task nội bộ có thể còn yêu cầu quyền/quan hệ chủ token/task khác; cần kiểm chứng theo cơ chế task của InfluxDB OSS 2.x. Token trên minh họa đúng ranh giới quyền **đọc nguồn/ghi đích**, chưa thay thế việc tạo task Flux và kiểm tra dữ liệu tổng hợp.

### 7.4. Phân biệt quyền đọc dữ liệu và quyền quản trị bucket

`--write-bucket <ID>` nghĩa là **ghi dữ liệu vào bucket được chỉ định**, không có nghĩa được tạo/xóa mọi bucket. Cờ `--write-buckets` dạng số nhiều trong CLI liên quan quyền tài nguyên bucket rộng hơn; cần đọc mô tả `influx auth create --help`. Đừng thay cờ số ít bằng số nhiều khi chỉ muốn cho Telegraf ingest.

Trên UI InfluxDB 2.x, nhóm vận hành có thể vào **Data (Load Data) → API Tokens → Generate** rồi chọn token loại Read/Write và chỉ rõ các bucket. Dù dùng UI hay CLI, quyền cấp cần đáp ứng công việc và được audit theo tên người chịu trách nhiệm.

## 8. Kiểm tra token thực sự chỉ có quyền dự kiến

Tách hai phiên làm việc hoặc hai bộ credential:

1. Session quản trị: token đủ quyền tạo/list org, bucket, user và authorization.
2. Session collector: chỉ có token write-only, dùng để kiểm tra write.
3. Session reader: chỉ có token read-only, dùng để kiểm tra query.

**Không chạy phép thử phân quyền với operator token** rồi kết luận token collector hoạt động, vì operator có thể đọc/ghi mọi thứ.

### 8.1. Thử ghi vào bucket raw qua HTTP v2 API

Ví dụ kiểm thử bằng **write-only token**. Biến `INFLUX_TOKEN` phải được nạp từ vault hoặc secret manager với giá trị token của Telegraf:

```bash
export INFLUX_HOST='http://127.0.0.1:8086'
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  "$INFLUX_HOST/api/v2/write?org=factory-ops&bucket=telemetry_raw&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary \
  'environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0'
```

Dòng line protocol **không gắn timestamp** để server dùng thời điểm hiện tại, nhờ đó truy vấn `range(start: -15m)` ở bước kế tiếp sẽ thấy dữ liệu nếu ghi thành công. Ở luồng dữ liệu sensor thật, nên gửi timestamp quan sát với precision đúng, không phụ thuộc thời điểm nhận.

Thông thường ghi thành công qua API v2 trả **HTTP 204 No Content**. Nếu lỗi 401/403, xem token, permission, org/bucket và auth header; nếu HTTP 400, kiểm tra line protocol/field type. Không vội xóa hoặc nới quyền token trước khi hiểu nguyên nhân.

### 8.2. Thử đọc bằng read-only token

Chuyển sang một **session riêng** hoặc thay `INFLUX_TOKEN` bằng **read-only token**. Với `influx` CLI 2.x:

```bash
influx query --org factory-ops '
from(bucket: "telemetry_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant" and
    r.device_id == "s07"
  )
  |> last()
'
```

Đây là **Flux**, phù hợp với InfluxDB 2.x. `bucket` là nơi truy vấn, `_measurement` chỉ measurement, `_field` chỉ field, `_time` là timestamp. Nếu dữ liệu ghi trước thời gian thực hành hoặc server đồng hồ sai, sửa `range` cho phù hợp.

**Thử phủ định để xác minh quyền:** token chỉ-read không nên ghi được vào bucket raw; token chỉ-write không nên đọc dữ liệu từ bucket raw, trừ khi token được cấp quyền khác. Kiểm tra phản hồi và log ở môi trường thử nghiệm; 401/403 có thể phụ thuộc endpoint/bản.

### 8.3. Kiểm tra metadata authorization

Với một token có quyền đọc authorization phù hợp:

```bash
influx auth list
influx auth create --help
influx org members list --name factory-ops
influx bucket list --org factory-ops
```

`influx auth list` có thể tiết lộ metadata nhạy cảm hoặc token tùy bản/cấu hình; chỉ chạy ở terminal bảo vệ, không đẩy output vào log chia sẻ. Ở OSS 2.9+ với token hashing, **không thể dựa vào lệnh list để khôi phục token secret**. Tên mô tả token phải đủ rõ để audit chủ sở hữu và mục đích mà không chứa secret.

## 9. Nạp dữ liệu bằng Telegraf với write-only token

Cấu hình `outputs.influxdb_v2` dùng riêng cho **InfluxDB 2.x**; `inputs.cpu` tạo measurement `cpu` cùng các field CPU, không phải `environment`. Ví dụ:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "factory-ops"
  bucket = "telemetry_raw"
```

`INFLUX_TOKEN` ở đây phải là **token write-only của collector**, không phải operator token. Telegraf lấy biến môi trường ở tiến trình agent; nếu chạy như systemd service, biến môi trường của terminal khác không tự đi vào service. Dùng cơ chế bảo vệ secret của hệ điều hành hoặc secret store phù hợp; giữ quyền file hạn chế, không commit token.

Kiểm tra cấu hình input và pipeline:

```bash
telegraf --version
telegraf --config /path/to/telegraf.conf --test
```

Chế độ `--test` chủ yếu kiểm tra thu thập/format; để kiểm tra **end-to-end ghi thành công**, phải chạy agent thực tế, đọc log agent và truy vấn mới từ bucket `telemetry_raw`. Nếu Telegraf ở host/container khác, `127.0.0.1` có thể trỏ tới **chính container/host của Telegraf**, không phải server InfluxDB; thay bằng URL mạng đúng.

## 10. Phân quyền cho dashboard, cảnh báo và task

Ranh giới quyền vận hành:

| Thành phần | Quyền cần cân nhắc | Sai lầm hay gặp |
|---|---|---|
| Telegraf ingest CPU/IoT | Write `telemetry_raw` | Đưa operator token vào mỗi host |
| Grafana / dashboard chỉ đọc | Read `telemetry_raw` và/hoặc `telemetry_hourly` | Dùng All Access cho một bảng biểu |
| Task downsampling | Read raw + write hourly; quyền task tương ứng | Chỉ cấp write summary rồi task không đọc được raw |
| Dịch vụ cảnh báo | Read bucket chứa metric, quyền quản lý check/notification tùy cơ chế | Coi read bucket tự đồng nghĩa tạo được alert rule |
| Người quản trị org | All Access thuộc **org cụ thể** nếu đủ | Dùng operator cho tất cả tác vụ thường ngày |
| Công cụ backup/restore | Quyền phù hợp thao tác hệ thống | Sao lưu dữ liệu nhưng quên metadata/token/config |

Alert cho nhiệt độ vượt ngưỡng cần đọc field `temperature_c`, lọc tag `site`/`device_id` và chọn cửa sổ thời gian. Việc có quyền read bucket không tự tạo notification rule. Tương tự, retention 14 ngày không tạo dữ liệu tổng hợp một năm; pipeline cần task/Flux hoặc hệ thống ETL chủ động.

**Giới hạn phạm vi bài:** tạo org/bucket/token là bước nền để học Telegraf, lưu giữ và cảnh báo. Kiểm chứng chính sách alert, HA, backup và hiệu năng chuyên sâu cần bài thực hành vận hành riêng.

## 11. Quản trị vòng đời tài nguyên và định danh

### 11.1. Đổi retention và tác động lên dữ liệu

Bucket retention có thể được cập nhật qua UI/CLI/API khi đủ quyền, nhưng **giảm thời gian giữ dữ liệu có thể dẫn đến mất dữ liệu đã cũ** khi retention cleanup chạy. Trước khi thay:

- Kiểm kê dashboard/task/ETL/alert đang sử dụng bucket.
- Ghi lại bucket ID, retention hiện tại và dữ liệu quan trọng.
- Chuẩn bị backup/export theo chính sách công ty.
- Xác nhận thay đổi trên môi trường thử nghiệm trước nếu tác động lớn.

Đặt tên `telemetry_raw_14d` **không tự tạo retention 14 ngày**; chính cấu hình bucket mới có hiệu lực.

### 11.2. Rotate và thu hồi token

Token secret cần được quản lý như thông tin xác thực: cấp riêng theo chức năng, ghi owner, mục đích, phạm vi và ngày review. Khi người quản trị nghỉ việc, token bị lộ hoặc client chuyển chức năng:

1. Xác định authorization ID của token cũ và các hệ thống đang sử dụng.
2. Tạo token **mới**, gắn với user/phạm vi quyền thích hợp.
3. Cập nhật secret ở Telegraf, app, dashboard; xác minh ghi/đọc thành công bằng token mới.
4. Vô hiệu hóa hoặc xóa token **cũ** theo chính sách; ghi nhận thời điểm hoàn tất.

```bash
# Với quyền quản trị phù hợp, xem authorization ID thật.
influx auth list

# Thay ID theo output thực và chỉ chạy sau khi client đã chuyển token.
influx auth inactive --id YOUR_REAL_AUTHORIZATION_ID
```

Không gọi `influx auth inactive` trên operator token duy nhất còn hiệu lực nếu chưa có con đường khôi phục đã thử nghiệm. Token permission không được sửa in-place; khi cần phạm vi khác phải phát hành token thay thế.

### 11.3. Không xóa nhầm user, org hoặc bucket

**Xóa bucket** có thể xóa dữ liệu và làm hỏng query/task/dashboard; **xóa org** ảnh hưởng toàn bộ tài nguyên bên trong; **xóa user** có thể làm các token gắn với user ngừng hoạt động. Trước các thao tác phá hủy:

- Xác minh tài nguyên bằng **ID** và tên, không chỉ tên chung như `prod`.
- Tìm owner, token, source/consumer, dashboard và task đang dùng.
- Sao lưu/kiểm tra khả năng restore và có phương án chuyển client.
- Yêu cầu phê duyệt theo quy trình vận hành thực tế.

Bài này **không cung cấp lệnh xóa thực hành** để tránh vô tình làm mất dữ liệu khi học theo.

### 11.4. Token hashing ở OSS 2.9+

Tài liệu InfluxDB OSS ghi nhận từ **2.9.0**, token hashing được bật mặc định: server lưu **hash**, các token cũ được chuyển sang dạng hash khi khởi chạy với cấu hình mặc định; sau đó **không thể lấy lại chuỗi token gốc** từ metadata. Trước khi nâng cấp, phải xác nhận các token đang dùng đã được lưu an toàn trong secret store và có kế hoạch rotate nếu mất. Hashing bảo vệ token ở trạng thái lưu trên server; **không thay thế TLS, quy tắc quyền tối thiểu hay bảo vệ token ở client**.

## 12. Các lỗi thường gặp và cách phân biệt

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `influx org create` báo 401/403 | Token không đủ quyền tạo org; sai host | Dùng token quản trị phù hợp, kiểm tra INFLUX_HOST và CLI |
| Org đã tồn tại | UI/bootstrap đã tạo; chạy lặp lệnh | `influx org list`; sử dụng org hiện tại |
| `influx bucket create` không tạo được | Sai org, token thiếu quyền, tên trùng hoặc retention không hợp lệ | Kiểm tra `--org`, org ID, quyền, `--retention` tối thiểu 1h |
| Token tạo nhưng collector báo unauthorized | Copy nhầm token, bị disable hoặc thuộc sai org/bucket | Kiểm tra auth ID, phạm vi write bucket và env của Telegraf |
| `--write-bucket telemetry_raw` không hoạt động | Truyền tên thay vì **bucket ID** | Lấy bucket ID từ `influx bucket list` |
| UI login được nhưng `influx query` báo 403 | Login user khác token CLI; token không có read permission | Xác nhận token active và quyền cụ thể |
| Query Flux không thấy data | Chưa ghi, sai bucket, sai field/tag, hoặc ngoài time range | Ghi point mới, lọc measurement/field đúng, `range(start: -15m)` |
| Telegraf test hiển thị metric nhưng DB trống | `--test` không chứng minh output write; network/token có lỗi | Chạy agent thật, xem logs, query trực tiếp |
| API báo 400 khi ghi | Sai line protocol, field type conflict, timestamp/precision | Gửi mẫu tối thiểu và xác nhận kiểu dữ liệu |
| Bucket hết dữ liệu cũ | Retention cleanup đã xóa | Kiểm tra retention và backup, không tìm cách “phục hồi” bằng đổi tên bucket |
| Người xóa tài khoản, service mất quyền | Token thuộc user đó bị vô hiệu | Dùng danh tính service ổn định và rotate có kế hoạch |
| CLI liệt kê token nhưng không hiện secret | Token chỉ hiển thị lúc tạo; hashing ở bản mới | Tạo token mới, lưu vào secret store |
| Dùng CLI `influxdb3` và thấy thiếu `org/bucket` | Đang thao tác sai thế hệ sản phẩm | Chọn đúng InfluxDB 2.x server/CLI |

Đừng khắc phục lỗi bằng cách cấp `--operator` cho mọi agent hoặc tắt xác thực trên server. Hãy xác định đúng **đối tượng**, **ID**, **phạm vi token** và **đường ghi/đọc** trước khi thay đổi.

## 13. Quy trình thực hành hoàn chỉnh

Giả sử InfluxDB OSS 2.x đã setup và đang chạy trên máy lab. Hoàn thành tuần tự:

**Bước A — Xác nhận phiên bản và quyền:**

```bash
influx version
influx ping
test -n "$INFLUX_TOKEN"
influx org list
```

**Bước B — Tạo org và bucket:**

```bash
influx org create --name factory-ops --description "Factory telemetry"
influx bucket create --org factory-ops --name telemetry_raw --retention 14d
influx bucket create --org factory-ops --name telemetry_hourly --retention 365d
influx org list
influx bucket list --org factory-ops
```

**Bước C — Thiết lập danh tính:** tạo `collector_manager`, `dashboard_reader` bằng `influx user create --org ... --name ...`; chạy `influx org members list --name factory-ops` để xác nhận. Nếu user đã tồn tại, lấy user ID và dùng `influx org members add` khi cần.

**Bước D — Cấp token đúng bucket:** từ `influx bucket list`, lấy bucket ID thực tế. Tạo write-only token cho collector bằng `influx auth create --write-bucket ID --user collector_manager ...`; tạo read-only token cho dashboard bằng `--read-bucket ID --user dashboard_reader ...`. Lưu token ngay vào vault; không dán vào tài liệu.

**Bước E — Kiểm tra hai session:** dùng write token nạp point `environment` không timestamp qua API v2; dùng read token chạy truy vấn Flux gần nhất. Kiểm tra token read-only không có write permission và token write-only không có read permission.

**Bước F — Nối Telegraf:** cấu hình `outputs.influxdb_v2` với org, bucket, token collector. Theo dõi log agent và query measurement `cpu` theo `_field` thực sự được plugin tạo ra.

**Bước G — Audit:** lưu vào phiếu quản trị org ID, bucket ID, retention, vai trò user, authorization ID, token owner (không lưu secret), quyền read/write, nơi giữ secret, quy trình rotate và danh sách dịch vụ đang dùng.

### Ma trận nghiệm thu

| Kiểm tra | Kỳ vọng |
|---|---|
| `influx org list` | Có `factory-ops` và org ID |
| `influx bucket list --org factory-ops` | Có hai bucket, retention 14d/365d và ID |
| `influx org members list` | Đúng hai user và owner theo quy trình |
| `influx auth list` với quyền phù hợp | Hai authorization tương ứng write-only và read-only |
| Ghi vào `telemetry_raw` bằng write token | API v2 thành công |
| Query Flux bằng read token | Trả điểm `environment` gần nhất |
| Query bằng write-only token | Bị từ chối do thiếu quyền đọc |
| Ghi bằng read-only token | Bị từ chối do thiếu quyền ghi |
| Telegraf agent → InfluxDB | Có point `cpu` mới và tag/field hợp lệ |
| Bảo mật | Không chứa operator token hoặc token ứng dụng trong repository/log |

## 14. Bài tập và lời giải

### Bài 1 — Chọn phạm vi org hay bucket

Một công ty có ba nhà máy với cùng nhóm vận hành. Dữ liệu sensor raw giữ 7 ngày, dữ liệu tổng hợp giữ 1 năm và dashboard cần so sánh các nhà máy.

**Câu hỏi:** nên tạo ba org hay nhiều bucket trong một org?

**Gợi ý lời giải:** bắt đầu với **một org** cho cùng nhóm vận hành và **hai bucket** phân theo retention: `raw_7d`, `hourly_365d`. Dùng tag `site` trong measurement để lọc theo nhà máy. Chỉ tách org khi có yêu cầu rõ về quản trị và cô lập quyền/tài nguyên, không mặc định org cho mỗi thiết bị/site. Chú ý số bucket đang active và giới hạn của triển khai cụ thể.

### Bài 2 — Phân biệt tên và ID

Bạn thấy `telemetry_raw` là tên bucket nhưng lệnh:

```bash
influx auth create \
  --org factory-ops \
  --write-bucket telemetry_raw \
  --description "collector"
```

bị từ chối do ID không hợp lệ.

**Lời giải:** `--write-bucket` yêu cầu **bucket ID**. Dùng `influx bucket list --org factory-ops` để đọc giá trị ID rồi cấp quyền bằng ID. Trong `influx write --bucket telemetry_raw`, ngược lại có thể dùng tên bucket. Không tự chuyển tên thành ID hoặc dùng ID ví dụ.

### Bài 3 — Phân quyền cho collector, dashboard và task

Bạn có `telemetry_raw` và `telemetry_hourly`. Hãy cấp quyền cần thiết:

| Tác nhân | Quyền cần |
|---|---|
| Telegraf | **Write** vào raw |
| Dashboard | **Read** raw/summary tùy dashboard |
| Task đọc raw, ghi summary | **Read** raw + **Write** summary; kiểm tra thêm quyền quản lý task nếu phải tạo/chạy task |
| Admin org | **All Access trong org** nếu công việc cần; operator chỉ khi thật sự cần toàn instance |

**Lời giải:** tạo token tách theo tác nhân, không chia sẻ một operator token. Khi task hoặc dashboard lỗi, dùng authorized token và thông báo lỗi để phân biệt thiếu quyền read/write với bucket không tồn tại.

### Bài 4 — Trường hợp token mất sau khi nghỉ việc

Một Telegraf đang dùng token do tài khoản cá nhân tạo. Tài khoản đó bị xóa và Telegraf báo 401.

**Lời giải:** theo hành vi quản lý token OSS 2.x, token gắn với user tạo có thể ngừng hoạt động khi user bị xóa. Tạo/duy trì danh tính service ổn định theo chính sách, cấp write-only token mới, cập nhật secret ở agent và kiểm tra ingest. Với OSS 2.9+ khi token hashing được bật, không tìm cách đọc lại token cũ từ metadata; cần rotate.

### Câu hỏi tự kiểm tra

1. **Org và bucket là một?** Không. Org là workspace, bucket là nơi chứa time series và retention.
2. **Measurement có quyền và retention riêng mặc định?** Không. Trong 2.x, quyền và retention của dữ liệu thường gắn với bucket.
3. **Có thể lấy bucket ID bằng cách viết tên bucket với chữ hoa?** Không. ID do server cấp, lấy từ CLI/API.
4. **Membership tự cho Telegraf quyền ghi mọi bucket?** Không. Telegraf dùng token với quyền cụ thể.
5. **Token operator và All Access khác nhau ở đâu?** Operator trên toàn instance; All Access giới hạn một org.
6. **Muốn Telegraf chỉ ghi raw cần flag nào?** `--write-bucket BUCKET_ID`.
7. **Ghi được data mà query không được có thể do đâu?** Token write-only thiếu quyền read, hoặc sai bucket/filter/time range.
8. **Tạo bucket 14d có tự tạo summary hourly 1 năm?** Không. Cần pipeline tổng hợp.
9. **Token đang được hash có khôi phục lại từ CLI list được không?** Không. Lưu token khi tạo hoặc cấp mới.
10. **Có thể dùng lệnh `influx org create` để tạo org trên InfluxDB 3 Core?** Không. Đây là CLI/tài nguyên của 2.x.

## 15. Tài liệu tham khảo chính thức (InfluxDB OSS 2.x)

Các tài liệu sau mô tả **InfluxDB OSS 2.x**. Khi dùng InfluxDB 2.8/2.9/2.10 hoặc Cloud, kiểm tra tính năng/giao diện tương ứng và `--help` của CLI đang cài:

- [Setup InfluxDB 2.x: user, organization, bucket và operator token](https://docs.influxdata.com/influxdb/v2/get-started/setup/).
- [Manage organizations](https://docs.influxdata.com/influxdb/v2/admin/organizations/).
- [Create an organization với CLI/UI](https://docs.influxdata.com/influxdb/v2/organizations/create-org/).
- [Create a bucket: retention và CLI/API](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/).
- [Influx CLI: bucket create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/create/).
- [Create user và mật khẩu tương tác](https://docs.influxdata.com/influxdb/v2/admin/users/create-user/).
- [Add organization member với user ID](https://docs.influxdata.com/influxdb/v2/admin/organizations/members/add-member/).
- [Manage API tokens và phạm vi quyền](https://docs.influxdata.com/influxdb/v2/admin/tokens/).
- [Create token: `--read-bucket`, `--write-bucket`](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/).
- [Token hashing từ InfluxDB OSS 2.9.0](https://docs.influxdata.com/influxdb/v2/reference/release-notes/influxdb/).
- [CLI credential precedence](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/).
- [Telegraf plugin gửi vào InfluxDB 2.x](https://docs.influxdata.com/influxdb/v2/write-data/no-code/use-telegraf/manual-config/).

**Kết luận:** trong InfluxDB 2.x, tạo **org** cho ranh giới làm việc/quản trị, **bucket** cho dữ liệu và retention, **user/membership** cho danh tính người vận hành, và **API token** cho quyền truy cập thực tế của CLI, Telegraf, dashboard hoặc pipeline. Quản trị tốt đòi hỏi phân biệt **tên và ID**, áp dụng **least privilege**, lưu token an toàn và kiểm chứng cả chiều ghi lẫn chiều đọc trên đúng bucket trước khi triển khai metrics, cảnh báo và downsampling.
