# API token, organization và quyền bucket trong InfluxDB 2.x

## Mục tiêu và phạm vi

InfluxDB OSS 2.x dùng API token để xác thực request và xác định chính xác request được phép thao tác với resource nào. Organization xác định không gian làm việc; bucket là nơi lưu dữ liệu chuỗi thời gian thuộc về một organization. Khi cấp token, cần xác định đúng organization, đúng bucket và đúng hành động đọc/ghi mà ứng dụng thực sự cần.

Bài này tập trung vào **InfluxDB OSS 2.x** với API `/api/v2`, CLI `influx` và mô hình TSM. Một số thao tác trên InfluxDB Cloud (TSM) có khác biệt, đặc biệt là việc tạo organization và Operator token. Không áp dụng nguyên xi các ví dụ OSS cho Cloud hoặc InfluxDB 3.

Sau bài học, bạn có thể:

- Phân biệt user, organization member, organization owner, bucket và authorization.
- Hiểu phạm vi của Operator token, All Access token và Read/Write token.
- Tạo token chỉ đọc hoặc chỉ ghi cho một hay một số bucket cụ thể.
- Dùng CLI và HTTP API để tạo, kiểm tra, vô hiệu hóa và xóa token.
- Hiểu vì sao quyền thành viên trong UI không đồng nghĩa với quyền API token.
- Quản lý vòng đời token, tài khoản dịch vụ và thay đổi bảo mật từ InfluxDB 2.9.

## 1. Mô hình bảo mật: user, organization, bucket và authorization

### 1.1. Các đối tượng có vai trò khác nhau

| Đối tượng | Vai trò | Ví dụ |
|---|---|---|
| User | Danh tính đăng nhập vào InfluxDB; có thể thuộc một hoặc nhiều organization | `telegraf-prod`, `grafana-reader` |
| Organization | Workspace nhóm user, bucket và các resource như dashboard, task, check | `factory-prod` |
| Organization owner | Thành viên có quyền quản trị organization và quản lý thành viên | Nhóm vận hành nền tảng |
| Organization member | User được thêm vào organization; vai trò member chủ yếu áp dụng trong UI | Kỹ sư xem dashboard |
| Bucket | Vùng lưu dữ liệu time-series, thuộc về đúng một organization và có retention riêng | `machine-metrics` |
| Authorization | Bản ghi chứa permissions và API token dùng để xác thực request | Token chỉ ghi vào `machine-metrics` |

Một organization là workspace của một nhóm người dùng. Dashboard, task, bucket và các resource khác được tạo trong ngữ cảnh organization đó. Mỗi bucket thuộc một organization; bucket còn có retention period xác định thời gian dữ liệu được giữ lại.

### 1.2. Luồng kiểm tra quyền

Khi client gửi request đến InfluxDB, token được dùng để xác thực. InfluxDB kiểm tra authorization gắn với token và xác định action/resource mà request yêu cầu.

```mermaid
flowchart TD
    A["Client: Telegraf / Grafana / ứng dụng"] --> B["HTTP request + API token"]
    B --> C["InfluxDB OSS 2.x"]
    C --> D{"Token hợp lệ và active?"}
    D -- "Không" --> E["Từ chối request"]
    D -- "Có" --> F["Đọc authorization permissions"]
    F --> G{"Đúng organization, resource và action?"}
    G -- "Không" --> E
    G -- "Có" --> H["Thực hiện read hoặc write"]
```

Token không chỉ chứng minh client biết một secret. Token còn giới hạn request được phép thực hiện. Một token chỉ có quyền ghi vào bucket `machine-metrics` sẽ không tự động có quyền đọc bucket đó, đọc bucket `audit`, tạo bucket mới hoặc quản trị organization.

### 1.3. Organization là phạm vi sở hữu resource

Organization ID (`orgID`) là định danh quan trọng khi tạo authorization qua API. Token được tạo cho một organization; permissions bên trong token chỉ ra resource type hoặc resource ID mà token được phép đọc/ghi.

Không nhầm organization với bucket:

- Organization chứa và quản lý nhiều bucket.
- Bucket lưu time-series data và có retention period.
- Token có thể được giới hạn ở một bucket bằng bucket ID.
- Một token có quyền trong organization A không mặc nhiên có quyền trong organization B.

Với Operator token của InfluxDB OSS, đây là ngoại lệ có phạm vi toàn instance: token có quyền trên tất cả organization. Không dùng token này trong Telegraf, Grafana hoặc ứng dụng nghiệp vụ.

### 1.4. Bucket retention không phải permission

Retention period quy định dữ liệu cũ được giữ trong bucket bao lâu. Đây là chính sách vòng đời dữ liệu, độc lập với quyền đọc/ghi:

| Cấu hình | Ý nghĩa |
|---|---|
| `30d` | Giữ dữ liệu trong 30 ngày |
| `72h` | Giữ dữ liệu trong 72 giờ |
| `0` | Retention vô hạn trong InfluxDB OSS 2.x |

Một token có `write` permission không thể tự đổi retention chỉ vì nó ghi được dữ liệu. Việc tạo/cập nhật bucket cần quyền quản lý bucket tương ứng.

## 2. Ba loại API token trong InfluxDB OSS 2.x

### 2.1. Operator token

Operator token cấp quyền đọc/ghi trên tất cả resource của tất cả organization trong một InfluxDB OSS instance. Token này thường được tạo trong quá trình initial setup và được dùng cho tác vụ quản trị cấp instance.

Đặc điểm:

- Phạm vi rộng nhất trong OSS 2.x.
- Có thể quản trị nhiều organization và resource.
- Là credential nhạy cảm nhất trong các token thông dụng.
- Nếu bị lộ, kẻ tấn công có thể truy cập nhiều organization.

Chỉ giữ Operator token cho bootstrap, quản trị và quy trình recovery có kiểm soát. Không đưa token vào file Telegraf, biến môi trường của ứng dụng thông thường, dashboard datasource hoặc pipeline CI dùng hằng ngày.

### 2.2. All Access token

All Access token cấp quyền đọc/ghi tất cả resource trong **một organization**. Token này hữu ích cho người quản trị organization hoặc quy trình quản trị có phạm vi giới hạn ở một workspace.

All Access token không phải lựa chọn mặc định cho ứng dụng ingest/query. Nếu một Telegraf agent chỉ ghi vào một bucket, hãy cấp `write` cho bucket đó thay vì quyền trên toàn organization.

### 2.3. Read/Write token

Read/Write token cho phép cấp riêng hành động `read`, `write` hoặc cả hai trên một hay nhiều bucket.

Ví dụ:

| Thành phần | Quyền cần cấp |
|---|---|
| Telegraf chỉ gửi metrics | `write` vào bucket metrics |
| Grafana chỉ đọc dữ liệu | `read` bucket được dashboard truy vấn |
| Ứng dụng tổng hợp đọc và ghi kết quả | `read` bucket nguồn, `write` bucket đích |
| Script kiểm tra dữ liệu | `read` bucket cần kiểm tra |

Read/Write token là lựa chọn phù hợp cho service account vì phạm vi có thể thu hẹp theo bucket và hành động.

### 2.4. So sánh nhanh

| Token | Phạm vi | Dùng cho |
|---|---|---|
| Operator | Mọi organization và resource trong instance OSS | Quản trị instance, bootstrap |
| All Access | Mọi resource trong một organization | Quản trị organization |
| Read/Write | Một hoặc nhiều bucket, theo action read/write | Telegraf, Grafana, ứng dụng và integration |

`--operator` là flag dành cho InfluxDB OSS. InfluxDB Cloud (TSM) không có mô hình tạo Operator token cho nhiều organization theo cách này.

## 3. Phân biệt quyền organization member và quyền API token

### 3.1. Membership không thay thế token permissions

Trong InfluxDB OSS, owner/member là vai trò gắn với organization và được dùng trong ngữ cảnh UI. Tài liệu API phân biệt rõ quyền membership với quyền API token:

- Owner có thể quản lý organization, xóa organization và quản lý quyền thành viên.
- Member là user thuộc organization.
- Member role được sử dụng trong UI.
- API request được cho phép theo permissions trong authorization của token.

Vì vậy, việc thêm một user làm member không đồng nghĩa mọi API token của user đó có quyền đọc/ghi mọi bucket. Ngược lại, không nên dùng quyền UI rộng làm lý do cấp token rộng cho ứng dụng.

### 3.2. Token có thể được gắn với user

Authorization có thể có `userID` để chỉ định user mà token được scope tới. Nếu không chỉ định user scope, authorization được gắn với user tạo token. InfluxDB quy định token ngừng hoạt động khi user đã tạo token bị xóa.

Đối với integration chạy lâu dài, nên tạo user dịch vụ riêng, ví dụ:

- `telegraf-prod`: token chỉ ghi metrics.
- `grafana-prod`: token chỉ đọc dashboard data.
- `rollup-worker`: token đọc bucket nguồn và ghi bucket kết quả.

Tách user và token theo workload giúp kiểm kê, thu hồi và điều tra khi có sự cố. Tài liệu InfluxDB cũng khuyến nghị dùng một generic user để tạo/quản lý token phục vụ ghi dữ liệu.

### 3.3. Tạo user dịch vụ trong OSS

Tạo user trong OSS 2.x cần Operator token. CLI có thể gắn user mới với organization chỉ định:

```bash
influx user create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --name "telegraf-prod" \
  --password "$SERVICE_USER_PASSWORD" \
  --token "$OPERATOR_TOKEN"
```

`SERVICE_USER_PASSWORD` là secret riêng của user; không đặt password thật trực tiếp trong tài liệu, script đã commit hoặc command history dùng chung. Ứng dụng ingest thường dùng API token, không cần đăng nhập bằng username/password trong mỗi lần ghi.

Nếu user đã tồn tại và cần được thêm vào organization, có thể dùng `influx org members add` với user ID. Chỉ cấp owner khi user thật sự cần quản trị organization; service account không cần owner role để ghi metrics.

### 3.4. Xóa user không phải quy trình thu hồi token duy nhất

Khi offboard user hoặc thay integration:

1. Liệt kê các authorization gắn với user.
2. Vô hiệu hóa hoặc xóa các token không còn cần.
3. Cập nhật ứng dụng sang token mới nếu workload còn hoạt động.
4. Sau đó mới xóa user hoặc membership theo quy trình quản trị.

Không dựa vào việc xóa user như một cách duy nhất để thu hồi token; việc thu hồi token cần được thực hiện có chủ đích và kiểm chứng.

## 4. Thiết kế quyền bucket theo nguyên tắc tối thiểu

### 4.1. Chỉ cấp action mà ứng dụng cần

`read` và `write` là hai action riêng:

| Action | Khả năng |
|---|---|
| `read` | Đọc dữ liệu/resource được cấp |
| `write` | Ghi hoặc thực hiện write operation trên resource được cấp |

Một Telegraf output chỉ cần ghi dữ liệu thường chỉ cần `write`. Một datasource Grafana chỉ query dữ liệu thường chỉ cần `read`. Không cấp cả hai nếu một trong hai không cần thiết.

### 4.2. Chỉ cấp bucket cần thiết

Ví dụ organization `factory-prod` có:

| Bucket | Mục đích | Retention |
|---|---|---|
| `machine-metrics` | Metrics máy móc | 30 ngày |
| `environment` | Nhiệt độ/độ ẩm | 90 ngày |
| `audit-events` | Sự kiện kiểm toán | 365 ngày |

Telegraf của dây chuyền A chỉ gửi metrics vào `machine-metrics`. Token của Telegraf không cần quyền trên `environment` hoặc `audit-events`.

Token có thể có nhiều permission entries nếu một workload cần nhiều bucket. Hãy liệt kê từng bucket và action rõ ràng; đừng chuyển thành quyền all-buckets chỉ để tiện cấu hình.

### 4.3. Bucket ID và bucket name

CLI flag `--read-bucket` và `--write-bucket` nhận **bucket ID**, không phải tên bucket. Tên bucket giúp người vận hành nhận diện; ID là định danh resource dùng để giới hạn permission.

Lấy ID từ:

```bash
influx bucket list \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN"
```

Ghi bucket ID vào cấu hình quản lý nội bộ cùng tên organization/bucket, nhưng không đưa token vào inventory. Khi bucket bị xóa rồi tạo lại, bucket mới có ID khác; cần kiểm tra và cấp lại token scope nếu workload được chuyển sang bucket mới.

### 4.4. Phân biệt quyền bucket cụ thể và quyền trên toàn organization

Tên flag khá giống nhau nhưng phạm vi khác nhau:

| Flag | Phạm vi |
|---|---|
| `--read-bucket <ID>` | Quyền đọc bucket cụ thể |
| `--write-bucket <ID>` | Quyền ghi vào bucket cụ thể |
| `--read-buckets` | Quyền đọc tất cả bucket trong organization |
| `--write-buckets` | Quyền tạo và cập nhật bucket trong organization |

Ứng dụng ghi time-series vào một bucket thường cần `--write-bucket <ID>`, không cần `--write-buckets`. Quyền quản lý bucket là quyền control-plane, khác với quyền ghi point vào bucket.

Tương tự, `--read-buckets` có phạm vi rộng hơn `--read-bucket <ID>`. Một datasource chỉ query một bucket nên dùng bucket-specific permission; chỉ cấp quyền đọc toàn bộ bucket của organization khi workload thật sự cần truy cập toàn bộ dữ liệu đó.

## 5. Tạo API token bằng `influx` CLI

### 5.1. Xác định host, organization và bucket

Các ví dụ dưới đây giả định InfluxDB OSS 2.x đang chạy tại `https://influx.example.internal:8086`. Thay host, organization và bucket ID theo môi trường của bạn.

Liệt kê organization:

```bash
influx org list \
  --host "$INFLUX_HOST" \
  --token "$OPERATOR_TOKEN"
```

Liệt kê bucket của organization:

```bash
influx bucket list \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN"
```

Lưu lại organization ID và bucket ID cần thiết. Trong script, đặt chúng trong biến môi trường hoặc secret configuration; không hard-code giá trị production nếu repository được chia sẻ.

### 5.2. Tạo token chỉ ghi cho Telegraf

Ví dụ user dịch vụ `telegraf-prod` chỉ được ghi vào bucket `machine-metrics`:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --user "telegraf-prod" \
  --write-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --description "telegraf:factory-prod:machine-metrics:write"
```

Token trả về là secret mà Telegraf sử dụng. Lưu token vào secret manager hoặc kho mật khẩu được kiểm soát; không đưa nguyên token vào file cấu hình được commit.

### 5.3. Tạo token chỉ đọc cho Grafana

Datasource chỉ cần query bucket `machine-metrics`:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --user "grafana-reader" \
  --read-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --description "grafana:factory-prod:machine-metrics:read"
```

Token này không có `write` permission. Nếu dashboard cần đọc thêm bucket `environment`, thêm một `--read-bucket` với ID của bucket đó.

### 5.4. Tạo token có quyền đọc và ghi cùng một bucket

Một service xử lý dữ liệu có thể đọc dữ liệu thô và ghi kết quả vào cùng bucket:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --read-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --write-bucket "$MACHINE_METRICS_BUCKET_ID" \
  --description "rollup-worker:machine-metrics:read-write"
```

Nếu service đọc bucket nguồn và ghi bucket đích, cấp `--read-bucket` cho ID nguồn và `--write-bucket` cho ID đích. Không cấp quyền ghi vào bucket nguồn nếu logic không cần sửa hoặc bổ sung dữ liệu ở đó.

### 5.5. Khi nào dùng All Access hoặc Operator

All Access token:

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --token "$OPERATOR_TOKEN" \
  --all-access \
  --description "org-admin:factory-prod"
```

Operator token (chỉ InfluxDB OSS):

```bash
influx auth create \
  --host "$INFLUX_HOST" \
  --token "$OPERATOR_TOKEN" \
  --operator \
  --description "instance-operator"
```

Hai ví dụ này minh họa quyền quản trị, không phải mẫu cấu hình cho ứng dụng. Lệnh tạo Operator/All Access token bằng CLI yêu cầu phiên bản `influx` CLI 2.5.0 trở lên để tránh lỗi đã được ghi nhận ở CLI 2.4.

### 5.6. Lưu và kiểm tra token

Liệt kê token:

```bash
influx auth list \
  --host "$INFLUX_HOST" \
  --org "factory-prod" \
  --user "telegraf-prod" \
  --token "$OPERATOR_TOKEN"
```

Ghi nhận các trường quản trị như authorization ID, description, user, organization, status và permissions. Authorization ID dùng để disable hoặc delete token; nó không phải giá trị token bí mật.

Token value thường chỉ được cung cấp khi tạo authorization. Hãy lưu nó ngay vào nơi quản lý secret. Không coi việc có authorization ID là có thể khôi phục token value về sau.

## 6. Tạo authorization bằng HTTP API

### 6.1. Cấu trúc permission

Endpoint tạo authorization:

```http
POST /api/v2/authorizations
```

Request body có các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `orgID` | Organization sở hữu authorization |
| `userID` | User được scope token tới; tùy chọn theo use case |
| `description` | Mô tả mục đích token |
| `permissions` | Danh sách ít nhất một permission |
| `permissions[].action` | `read` hoặc `write` |
| `permissions[].resource.type` | Loại resource, ví dụ `buckets` |
| `permissions[].resource.id` | ID của resource cụ thể |
| `status` | `active` hoặc `inactive`; mặc định active |

Trong permission, `resource.type` áp dụng quyền lên mọi resource thuộc type đó. Khi chỉ cần một bucket, cung cấp `resource.id` để giới hạn vào đúng bucket.

### 6.2. Tạo token chỉ ghi cho một bucket

Ví dụ tạo token cho user dịch vụ Telegraf:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/authorizations" \
  --header "Authorization: Token $OPERATOR_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "description": "telegraf:factory-prod:machine-metrics:write",
    "orgID": "'"$ORG_ID"'",
    "userID": "'"$TELEGRAF_USER_ID"'",
    "status": "active",
    "permissions": [
      {
        "action": "write",
        "resource": {
          "type": "buckets",
          "id": "'"$MACHINE_METRICS_BUCKET_ID"'",
          "orgID": "'"$ORG_ID"'"
        }
      }
    ]
  }'
```

Response chứa authorization ID và token value mới. Chỉ xử lý response trong môi trường tin cậy; không ghi response đầy đủ vào log CI hoặc log HTTP proxy vì response có thể chứa secret.

### 6.3. Tạo token đọc và ghi

Để cấp cả hai action trên cùng bucket, thêm hai permission entries:

```json
{
  "orgID": "ORG_ID",
  "userID": "SERVICE_USER_ID",
  "description": "rollup:machine-metrics:read-write",
  "status": "active",
  "permissions": [
    {
      "action": "read",
      "resource": {
        "type": "buckets",
        "id": "MACHINE_METRICS_BUCKET_ID",
        "orgID": "ORG_ID"
      }
    },
    {
      "action": "write",
      "resource": {
        "type": "buckets",
        "id": "MACHINE_METRICS_BUCKET_ID",
        "orgID": "ORG_ID"
      }
    }
  ]
}
```

Đây là JSON body minh họa; thay các ID placeholder bằng ID thực. Không dùng bucket name thay cho bucket ID trong `resource.id`.

### 6.4. Quyền cần có để tạo token

Request tạo authorization yêu cầu:

- `write-authorizations`.
- `write-user` cho user mà authorization được scope tới.

Vì vậy, một token chỉ có quyền ghi dữ liệu vào bucket không thể tự tạo token khác. Đây là chủ đích bảo mật: quyền ingest không đồng nghĩa quyền quản lý credential.

### 6.5. Liệt kê authorization và bảo vệ response

API:

```http
GET /api/v2/authorizations
```

Việc đọc authorization cần `read-authorizations` và `read-user` đối với user được scope. Có thể lọc theo `orgID`, `org`, `userID` hoặc `user`.

Tài liệu API của InfluxDB OSS cảnh báo response từ endpoint liệt kê authorization có thể chứa API token value ở dạng rõ. Vì vậy:

- Hạn chế quyền `read-authorizations`.
- Không gọi endpoint này từ ứng dụng nghiệp vụ thông thường.
- Không log response JSON đầy đủ.
- Không đưa output vào ticket, chat hoặc hệ thống giám sát không được bảo vệ.

Từ InfluxDB OSS 2.9, token hashing bảo vệ token khi lưu trên đĩa; điều đó không làm cho việc xuất hoặc log secret từ API trở nên an toàn.

## 7. Sử dụng token trong request

### 7.1. Gửi dữ liệu vào bucket

Ví dụ ghi line protocol vào `machine-metrics`:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=factory-prod&bucket=machine-metrics&precision=s" \
  --header "Authorization: Token $TELEGRAF_WRITE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-raw 'machine,site=line-a temperature=72.5,pressure=1.8 1765000000'
```

Request thành công trả về `204 No Content`. Token chỉ cần quyền `write` trên bucket được chỉ định. Nếu token không có quyền đọc, query với cùng token vẫn phải bị từ chối.

### 7.2. Query dữ liệu bằng Flux

Ví dụ query 15 phút gần nhất:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/query?org=factory-prod" \
  --header "Authorization: Token $GRAFANA_READ_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data 'from(bucket: "machine-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "machine")'
```

Token cần quyền `read` trên bucket. Query endpoint yêu cầu organization để xác định ngữ cảnh; permission của token vẫn được kiểm tra riêng.

### 7.3. Organization và bucket trong URL không tự cấp quyền

Việc đặt `org=factory-prod` và `bucket=machine-metrics` trong URL chỉ chỉ định resource đích. Nó không cấp quyền cho token. Token vẫn phải có permission phù hợp với bucket đó.

Tương tự, đổi tên bucket hoặc đoán được bucket ID không giúp vượt qua permission check.

## 8. Vô hiệu hóa, kích hoạt và xóa token

### 8.1. Vô hiệu hóa tạm thời

Khi nghi ngờ token bị lộ, hoặc cần dừng một integration để điều tra, có thể đặt authorization thành `inactive`:

```bash
influx auth inactive \
  --host "$INFLUX_HOST" \
  --id "$AUTH_ID" \
  --token "$OPERATOR_TOKEN"
```

Token inactive bị InfluxDB từ chối. Có thể kích hoạt lại nếu đã xác minh token an toàn:

```bash
influx auth active \
  --host "$INFLUX_HOST" \
  --id "$AUTH_ID" \
  --token "$OPERATOR_TOKEN"
```

### 8.2. Xóa token không còn sử dụng

```bash
influx auth delete \
  --host "$INFLUX_HOST" \
  --id "$AUTH_ID" \
  --token "$OPERATOR_TOKEN"
```

Delete authorization thu hồi token. Chỉ xóa sau khi đã xác định workload nào đang dùng token và đã chuyển workload sang credential thay thế nếu cần.

### 8.3. Vô hiệu hóa bằng HTTP API

Đặt status inactive:

```bash
curl --request PATCH \
  "$INFLUX_HOST/api/v2/authorizations/$AUTH_ID" \
  --header "Authorization: Token $OPERATOR_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"status":"inactive"}'
```

Xóa authorization:

```bash
curl --request DELETE \
  "$INFLUX_HOST/api/v2/authorizations/$AUTH_ID" \
  --header "Authorization: Token $OPERATOR_TOKEN"
```

PATCH chỉ cập nhật mô tả hoặc trạng thái active/inactive; endpoint này không thay đổi read/write permission. DELETE là thao tác thu hồi authorization.

### 8.4. Không thể sửa permission sau khi tạo

InfluxDB không cho thay đổi read/write permissions của một token đã tạo. Nếu token cần quyền mới hoặc cần thu hẹp quyền:

1. Tạo token mới với permission set chính xác.
2. Cập nhật secret ở ứng dụng/Telegraf/Grafana.
3. Kiểm tra request bằng token mới.
4. Vô hiệu hóa token cũ.
5. Theo dõi lỗi authentication trong thời gian chuyển đổi.
6. Xóa token cũ sau khi xác nhận không còn client sử dụng.

Đây là quy trình rotation có kiểm soát, tránh làm gián đoạn toàn bộ ingest/query khi thay token.

## 9. Token hashing trong InfluxDB OSS 2.9+

### 9.1. Hành vi theo phiên bản

| Phiên bản InfluxDB OSS | Token hashing |
|---|---|
| 2.7 trở xuống | Không hỗ trợ |
| 2.8.x | Có hỗ trợ nhưng mặc định tắt |
| 2.9.0 trở lên | Mặc định bật |

Token hashing lưu token dưới dạng hash trên đĩa. Nếu kẻ tấn công chỉ lấy được bản sao file metadata/database, họ không thể dùng trực tiếp chuỗi token đã hash để xác thực.

### 9.2. Việc cần làm trước khi nâng cấp lên 2.9+

Khi `influxd` 2.9.0 khởi động với token hashing mặc định:

1. Các token chưa hash hiện có được chuyển sang dạng hash.
2. Chuỗi token gốc không thể được khôi phục từ hash.
3. Token mới tạo khi hashing bật cũng được lưu dưới dạng hash.
4. Client đã lưu token plaintext vẫn tiếp tục xác thực bình thường.

Trước lần khởi động đầu tiên của 2.9.0, kiểm kê và lưu an toàn mọi token đang cần dùng, đặc biệt Operator token. Không giả định có thể truy xuất lại chuỗi token từ database sau nâng cấp.

### 9.3. Nếu bị mất token

Khi hashing bật, không thể giải mã hash để lấy token cũ. Hãy tạo token thay thế với cùng phạm vi permission, cập nhật client và thu hồi authorization cũ. Nếu mất Operator token, làm theo quy trình recovery authentication của InfluxDB OSS; không tìm cách trích xuất plaintext từ hash.

Nếu có khả năng phải downgrade xuống InfluxDB 2.7 hoặc cũ hơn, cần đọc kỹ tài liệu downgrade/token hashing trước khi bật hashing. Downgrade sau khi token đã được hash có thể làm mất token đã lưu trong metadata.

## 10. Vận hành an toàn token

### 10.1. Lưu secret

- Lưu token trong secret manager/password vault.
- Giới hạn người và service có thể đọc secret.
- Dùng HTTPS/TLS cho API request ngoài môi trường local thử nghiệm.
- Không đưa token vào URL, query string, source code, Docker image hoặc file cấu hình commit vào Git.
- Không bật HTTP debug ở production nếu output có thể chứa Authorization header.
- Hạn chế quyền đọc file CLI config vì file có thể chứa token.

CLI cho phép lấy credential từ flag, environment variable hoặc active config. Thứ tự ưu tiên là command-line flag, environment variable, rồi CLI config. Trong automation, ưu tiên secret injection hoặc secret manager; tránh ghi token trực tiếp vào shell history hoặc log process.

### 10.2. Đặt description có quy ước

Description nên giúp trả lời ai sở hữu token, workload nào dùng, organization/bucket nào và action nào được cấp.

Ví dụ:

```text
telegraf:factory-prod:machine-metrics:write
grafana:factory-prod:machine-metrics:read
rollup:factory-prod:machine-metrics:read-write
```

Không đặt token value trong description. Description là metadata giúp kiểm kê, không phải nơi lưu secret.

### 10.3. Rotation định kỳ và khi có sự cố

Lập lịch rà soát:

- Token không có owner hoặc description.
- Token thuộc user đã nghỉ việc hoặc service đã ngừng.
- Token có quyền `all-access`/`operator` đang được dùng trong ứng dụng.
- Token có quyền cả read và write nhưng workload chỉ cần một action.
- Token truy cập nhiều bucket hơn phạm vi công việc.
- Token lâu không được dùng hoặc không có quy trình rotation.

Khi nghi ngờ lộ token, vô hiệu hóa authorization trước, sau đó phát hành token thay thế và điều tra log. Không chờ đến kỳ rotation định kỳ mới xử lý token bị lộ.

### 10.4. Phân biệt token quyền ghi dữ liệu và quyền quản trị bucket

`--write-bucket <ID>` cấp write cho bucket cụ thể. `--write-buckets` là quyền tạo/cập nhật các bucket của organization. Một agent Telegraf chỉ ghi metrics không cần quyền tạo, đổi retention hoặc xóa bucket.

Tách credential quản trị resource khỏi credential chạy workload để giới hạn hậu quả nếu service token bị lộ.

## 11. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `401 Unauthorized` | Thiếu header, token sai, token inactive hoặc token không đủ permission | Kiểm tra header `Authorization: Token`, trạng thái authorization và bucket scope |
| `403 Forbidden` | Request bị từ chối theo permission/resource hoặc endpoint yêu cầu quyền quản trị | Đối chiếu action, resource type, bucket ID và org ID |
| Query được nhưng write lỗi | Token chỉ có `read` | Tạo token có `write` đúng bucket |
| Write được nhưng query lỗi | Token chỉ có `write` | Cấp `read` nếu workload thực sự cần query |
| Truy cập bucket A được, bucket B lỗi | Token chỉ scope bucket A | Kiểm tra bucket ID trong permission list |
| Không liệt kê/đọc được bucket | Thiếu quyền đọc bucket phù hợp hoặc đang dùng sai organization | Kiểm tra `--read-bucket` cho bucket cụ thể, `--read-buckets` nếu cần tất cả bucket, org và token hiện hành |
| Không tạo được authorization | Token hiện tại thiếu `write-authorizations` hoặc `write-user` | Dùng credential quản trị phù hợp và scope đúng user |
| Token không còn hoạt động sau offboard | User sở hữu token đã bị xóa hoặc token bị inactive | Kiểm tra user và authorization status |
| Không thể lấy lại token value cũ | Token chỉ được hiển thị lúc tạo hoặc đã hash trên đĩa | Tạo token thay thế, không tìm cách khôi phục hash |
| Token CLI có quyền quá rộng | Dùng `--all-access`, `--operator`, `--read-buckets` hoặc `--write-buckets` không cần thiết | Tạo token mới theo bucket ID và action cụ thể |

Khi debug, xác minh theo thứ tự: host/port, token có được gửi hay không, token còn active không, organization có đúng không, bucket ID có đúng không, permission có action phù hợp không. Tránh thử lại bằng Operator token trên production chỉ để “xác nhận” lỗi vì điều đó che khuất vấn đề scope của workload.

## 12. Bài thực hành

### Bài A — Telegraf chỉ ghi một bucket

Organization `factory-prod` có bucket `machine-metrics` và `audit-events`. Telegraf chỉ gửi metrics máy móc. Token nên có permission nào?

**Đáp án:** Một permission `write` trên bucket ID của `machine-metrics`. Không cần read, không cần quyền trên `audit-events`, không cần `write-buckets`.

### Bài B — Dashboard chỉ đọc

Grafana query hai bucket `machine-metrics` và `environment`, không ghi dữ liệu.

**Đáp án:** Hai permission `read`, mỗi permission gắn với bucket ID tương ứng. Không cấp `write`.

### Bài C — Thêm bucket mới cho ứng dụng

Một ứng dụng hiện có token chỉ ghi `machine-metrics`. Sau đó nhóm tạo bucket `environment` và muốn ứng dụng ghi thêm vào bucket mới.

**Đáp án:** Token cũ không thể sửa permissions. Tạo token mới có `write` cho cả hai bucket, cập nhật secret của ứng dụng, kiểm tra ghi thành công rồi vô hiệu hóa/xóa token cũ.

### Bài D — Nâng cấp lên 2.9

Máy chủ chuẩn bị nâng cấp từ 2.8 lên 2.9. Vì sao cần kiểm kê token trước khi khởi động bản mới?

**Đáp án:** 2.9 bật token hashing mặc định. Các token plaintext hiện có được hash trong lần khởi động đầu tiên và chuỗi gốc không thể khôi phục. Cần lưu các token đang dùng, đặc biệt Operator token, trước nâng cấp.

### Bài E — User service bị xóa

Một user đã tạo token ghi dữ liệu. Sau khi xóa user, Telegraf dùng token đó không ghi được nữa.

**Đáp án:** Token ngừng hoạt động khi user tạo token bị xóa. Nên dùng generic service user, tạo token thay thế, cập nhật workload rồi mới offboard user theo quy trình.

## 13. Checklist trước khi cấp token production

- [ ] Đã xác định đúng sản phẩm và phiên bản InfluxDB OSS 2.x.
- [ ] Đã xác định organization và organization ID.
- [ ] Đã xác định bucket name, bucket ID và retention period.
- [ ] Đã xác định workload cần `read`, `write` hay cả hai.
- [ ] Đã tạo user dịch vụ riêng khi token phục vụ integration lâu dài.
- [ ] Đã scope authorization vào đúng organization/user.
- [ ] Đã cấp quyền theo bucket ID thay vì toàn organization khi có thể.
- [ ] Đã phân biệt `--write-bucket` với `--write-buckets`.
- [ ] Không dùng Operator hoặc All Access token trong ứng dụng nghiệp vụ.
- [ ] Đã lưu token vào secret manager và không ghi token vào log/source.
- [ ] Đã thử request hợp lệ với token mới.
- [ ] Đã thử truy cập bucket ngoài scope và xác nhận bị từ chối.
- [ ] Đã ghi description có owner/workload/org/bucket/action.
- [ ] Đã có authorization ID để quản lý trạng thái và thu hồi.
- [ ] Đã có quy trình rotation và offboarding.
- [ ] Đã kiểm tra token hashing nếu đang chạy hoặc chuẩn bị nâng cấp lên 2.9+.

## 14. Tài liệu chính thức để đối chiếu

1. [Manage API tokens — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/security/tokens/) — loại token, quyền và token hashing.
2. [Security and access endpoints — InfluxDB OSS v2 API](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/) — tạo/list/update/delete authorization và schema permissions.
3. [influx auth create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/) — flag tạo Operator, All Access và bucket-specific token.
4. [influx auth list](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/list/) — liệt kê token theo user/organization.
5. [influx auth delete](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/delete/) — xóa authorization.
6. [Update a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/update-tokens/) — enable/disable token bằng UI, CLI và API.
7. [Manage organizations](https://docs.influxdata.com/influxdb/v2/organizations/) — organization, users, buckets và members.
8. [Organizations API](https://docs.influxdata.com/influxdb/v2/api/organizations/) — organization và membership endpoints.
9. [Manage buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — bucket ownership và retention.
10. [Buckets API](https://docs.influxdata.com/influxdb/v2/api/buckets/) — list/create bucket và quyền API cần thiết.
11. [Create a user](https://docs.influxdata.com/influxdb/v2/users/create-user/) — tạo user trong InfluxDB OSS 2.x.
12. [InfluxDB OSS v2 release notes](https://docs.influxdata.com/influxdb/v2/reference/release-notes/influxdb/) — thay đổi token hashing từ 2.9.0.

**Ghi nhớ:** Organization xác định workspace và quyền sở hữu resource; bucket xác định nơi lưu dữ liệu; authorization xác định token được đọc/ghi resource nào. Dùng Operator token cho quản trị instance, All Access cho quản trị một organization và Read/Write token cho workload theo bucket. Khi permission thay đổi, tạo token mới rồi chuyển client và thu hồi token cũ. Trước khi nâng cấp lên InfluxDB OSS 2.9+, lưu an toàn các token cần thiết vì token hashing mặc định khiến chuỗi token cũ không thể khôi phục sau khi hash.
