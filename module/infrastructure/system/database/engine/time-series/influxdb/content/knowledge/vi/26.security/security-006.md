# Luân chuyển, thu hồi, lưu trữ an toàn và kiểm tra token hết hiệu lực

> **Chương:** Bảo mật. **Phạm vi:** Quản lý vòng đời API token dùng bởi ứng dụng, Telegraf, dashboard và automation kết nối InfluxDB. Bài tập trung vào tạo token thay thế, triển khai luân phiên, vô hiệu hóa/thu hồi, lưu secret, xác minh token hết hạn và xử lý sự cố lộ token. Các lệnh được phân biệt theo InfluxDB OSS 2.x, InfluxDB 3 Core và InfluxDB 3 Enterprise/Cloud; không áp dụng lệnh của một thế hệ cho thế hệ khác.

## 1. Token là thông tin xác thực mang quyền truy cập

InfluxDB API token vừa xác thực client vừa xác định các hành động client được phép thực hiện. Ai lấy được token có thể sử dụng đúng phạm vi quyền của token đó cho đến khi token bị vô hiệu hóa, xóa hoặc hết hạn theo cơ chế của sản phẩm.

Token cần được quản lý như mật khẩu dịch vụ:

- Không commit token vào Git, Docker image, source code, file cấu hình công khai hoặc tài liệu vận hành.
- Không gửi token qua chat, email, issue tracker hoặc ảnh chụp màn hình.
- Không đặt token trong URL/query string; URL thường xuất hiện trong proxy log, browser history và telemetry.
- Không in Authorization header hoặc token raw vào log.
- Chỉ truyền token qua HTTPS/TLS và xác minh chứng chỉ máy chủ.
- Cấp quyền nhỏ nhất cần cho một consumer và một resource cụ thể.
- Mỗi ứng dụng, Telegraf agent, dashboard hoặc pipeline nên có token riêng để có thể thu hồi độc lập.

Token không phải định danh người dùng. Tên mô tả như `telegraf-prod-east` giúp người vận hành nhận biết mục đích, nhưng không thay thế quyền sở hữu, quyền truy cập secret store hoặc quy trình kiểm soát thay đổi.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa |
|---|---|
| Token secret | Chuỗi bí mật client gửi để xác thực |
| Token ID/name | Metadata dùng để liệt kê, mô tả, vô hiệu hóa hoặc xóa token |
| Permission/scope | Tập hành động và tài nguyên token được phép truy cập |
| Expiration | Thời điểm token tự hết hiệu lực nếu sản phẩm hỗ trợ TTL |
| Inactivation | Chuyển token sang trạng thái không chấp nhận; có thể kích hoạt lại nếu sản phẩm hỗ trợ |
| Revocation/deletion | Xóa hoặc thu hồi token; client đang dùng token phải được cấp token khác |
| Rotation | Tạo secret mới, chuyển consumer sang secret mới, sau đó vô hiệu hóa/xóa secret cũ |

**Rotation không đồng nghĩa với đổi chuỗi token tại server.** Với InfluxDB OSS 2.x, quyền read/write của authorization không thể chỉnh sửa sau khi tạo. Muốn đổi scope, phải tạo authorization mới với quyền đúng rồi chuyển client sang token mới.

## 2. Cơ chế token thay đổi theo thế hệ InfluxDB

Trước khi thao tác, xác định chính xác server, edition và phiên bản. Không dựa vào tên CLI đang cài trên máy để suy ra loại token của server.

| Sản phẩm | Loại token và phạm vi | Hết hạn / thu hồi |
|---|---|---|
| InfluxDB OSS 2.x | Operator, All Access theo organization, Read/Write theo bucket | API token có trạng thái active/inactive; có thể kích hoạt lại hoặc xóa. Mô hình authorization OSS 2.x không cung cấp TTL cho từng token, nên cần rotation định kỳ bên ngoài |
| InfluxDB Cloud (TSM/v2) | API token theo mô hình v2, quyền theo organization và bucket | Quản lý theo token API/UI của Cloud; không suy diễn TTL từ cơ chế InfluxDB 3 |
| InfluxDB 3 Core | Operator token `_admin` và named admin token; cả hai có quyền admin toàn instance | Operator không hết hạn, không thể xóa; có thể regenerate. Named admin token hỗ trợ expiry và xóa. Core không có resource/database token |
| InfluxDB 3 Enterprise | Admin token và resource token có quyền chi tiết trên database/system | Resource token hỗ trợ expiry; không đặt expiry thì còn hiệu lực cho đến khi revoke. Operator token không thể xóa |
| InfluxDB 3 Cloud | Operator token do InfluxData quản lý, named admin token và database/resource token | Database token có thể đặt ngày hết hạn; named admin token có thể đặt expiry. Operator token do nhà cung cấp quản lý |
| InfluxDB 1.x | Thường dùng user/password và quyền database/retention policy; có thể có v1 compatibility auth khi nâng cấp | Không áp dụng lệnh `influx auth` của v2 nếu đang quản lý user/auth v1 |

### 2.1. InfluxDB OSS 2.x

Ba loại token quan trọng:

- **Operator token:** quyền read/write toàn bộ organization trên instance. Chỉ dùng cho thao tác quản trị và break-glass.
- **All Access token:** quyền trên toàn bộ resource trong một organization.
- **Read/Write token:** chỉ định read, write hoặc cả hai trên một hay nhiều bucket.

Token của Telegraf chỉ ghi metrics thường chỉ cần quyền write vào bucket đích. Dashboard chỉ đọc dữ liệu thường chỉ cần read bucket. Không dùng operator token hoặc All Access token cho workload ingest thông thường.

Mô hình authorization của OSS 2.x có trạng thái `active`/`inactive` và permissions. Tài liệu API/CLI của OSS 2.x không có trường expiry hoặc tùy chọn TTL cho từng token. Vì vậy, token không tự hết hạn theo lịch do server áp đặt; tổ chức phải đặt ngày rotation trong hệ thống quản lý secret/change.

### 2.2. InfluxDB OSS 2.9.0 trở lên: token hashing

InfluxDB OSS 2.9.0 bật token hashing trên đĩa theo mặc định:

- Token hiện có được chuyển sang dạng hash khi `influxd` khởi động lần đầu với hashing bật.
- Token mới được lưu dạng hash.
- Client vẫn xác thực bằng token plaintext mà họ đang giữ; hành vi request không đổi.
- Sau khi chuyển đổi, chuỗi token gốc không thể lấy lại từ database file.

**Trước lần khởi động đầu tiên lên 2.9.0**, phải bảo đảm secret đang dùng vẫn được lưu ở secret manager, bao gồm operator token cần cho một số thao tác restore. Nếu backup được tạo khi hashing đã bật, `influx restore --full` cần operator token qua `--operator-token`. Hạ cấp database đã chạy hashing xuống InfluxDB 2.7 hoặc cũ hơn có thể làm mất toàn bộ token đã lưu.

Token hashing bảo vệ token khi dữ liệu nội bộ của InfluxDB bị sao chép. Nó không bảo vệ token plaintext đang nằm trong Telegraf config, biến môi trường, CI log hoặc máy client bị xâm nhập.

### 2.3. InfluxDB 3 Core

Core có hai loại admin token:

- **Operator token `_admin`:** token admin đầu tiên, toàn quyền server, không hết hạn, không thể chỉnh sửa hoặc xóa. Có thể regenerate bằng lệnh yêu cầu operator token hiện tại; thao tác này vô hiệu hóa token operator cũ.
- **Named admin token:** do người vận hành tạo, cũng có toàn quyền admin. Có thể đặt expiry khi tạo và có thể xóa.

InfluxDB 3 Core **không hỗ trợ resource/database token**. Named admin token không phải token giới hạn quyền read/write trên một database. Không cấp named admin token cho Telegraf, dashboard hoặc ứng dụng ingest chỉ vì tên token trông có vẻ chuyên biệt.

Giữ operator token trong kho break-glass có kiểm soát truy cập rất chặt. Lệnh regenerate thông thường cần token hiện tại; nếu mất token, InfluxDB 3 Core có recovery server riêng để regenerate. Không xoay operator token như một secret ứng dụng thông thường.

### 2.4. InfluxDB 3 Enterprise và Cloud

Các edition này có resource/database token với quyền cụ thể:

- `read` và/hoặc `write` trên database được chọn.
- Có thể cấp quyền trên nhiều database hoặc toàn bộ database nếu nghiệp vụ thực sự yêu cầu.
- Có thể đặt `--expiry` khi tạo.
- Token secret chỉ được trả về khi tạo; phải lưu ngay vào secret store.

InfluxDB 3 Cloud phân biệt operator token, named admin token và database token. Operator token do InfluxData quản lý, khách hàng không lấy hoặc sử dụng trực tiếp. Named admin token có quyền toàn instance; database token dành cho ứng dụng đọc/ghi dữ liệu.

## 3. Vòng đời token chuẩn

Một vòng đời có thể kiểm toán nên có các giai đoạn:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Stored: save secret securely
    Stored --> Active: deploy to consumer
    Active --> Rotating: planned rotation
    Rotating --> NewActive: create and verify replacement
    NewActive --> OldInactive: switch consumers
    OldInactive --> Deleted: after observation period
    Active --> Revoked: leak or compromise
    NewActive --> Expired: TTL reached
    Expired --> Replaced: issue a new token
    Deleted --> [*]
    Revoked --> [*]
```

### 3.1. Tạo token

Khi tạo, ghi nhận metadata:

- Tên/mô tả nêu consumer, môi trường, owner và mục đích.
- Organization và bucket/database được phép truy cập.
- Hành động read/write được cấp.
- Người tạo, thời điểm tạo, ngày review/rotation hoặc expiry.
- Tên tham chiếu trong secret manager; không ghi token raw vào inventory.

Token secret thường chỉ xuất hiện một lần sau khi tạo. Nếu bỏ lỡ hoặc mất chuỗi secret, tạo token mới rồi thu hồi token cũ; không tìm cách trích xuất token từ database hoặc log.

### 3.2. Lưu secret

Ưu tiên secret manager chuyên dụng như HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager hoặc secret store của nền tảng triển khai. Đặt quyền đọc secret theo workload identity/service account và ghi audit cho thao tác đọc, cập nhật, xóa.

Nếu môi trường nhỏ phải dùng file:

- Đặt file ngoài repository và image build context.
- Chỉ tài khoản chạy dịch vụ được đọc.
- Dùng ACL/permission tối thiểu và mã hóa ổ đĩa/backup.
- Không dùng file chung cho nhiều môi trường.
- Có lịch thay secret và quy trình xóa bản cũ.

Không coi `.env` đã được thêm vào `.gitignore` là secret manager. File vẫn có thể bị sao chép vào backup, workspace chia sẻ hoặc artifact nếu cấu hình build không loại trừ.

### 3.3. Sử dụng token

Client gửi token trong HTTP Authorization header:

- InfluxDB v2: `Authorization: Token <token>` là cách dùng phổ biến; API cũng hỗ trợ Bearer ở các endpoint được tài liệu hóa.
- InfluxDB 3 Core/Cloud: `Authorization: Bearer <token>` cho API v3; endpoint tương thích v2 có thể dùng `Authorization: Token`.

Chỉ dùng HTTPS khi token đi qua mạng. Bật xác minh certificate/hostname. Không dùng `insecure_skip_verify = true` trong production để né lỗi chứng chỉ; cài CA/certificate đúng cách.

### 3.4. Rotation và retirement

Rotation an toàn thường có một khoảng overlap ngắn:

1. Tạo token mới có đúng scope của token cũ.
2. Lưu token mới vào secret manager.
3. Triển khai token mới tới từng consumer.
4. Kiểm tra ingest/query thực sự thành công.
5. Khi mọi consumer đã chuyển, inactivate hoặc delete token cũ.
6. Quan sát lỗi xác thực và dữ liệu bị gián đoạn.
7. Xóa token cũ sau thời gian rollback đã định.

Không thu hồi token cũ trước khi token mới được kiểm thử, trừ tình huống token đã lộ và cần containment ngay lập tức. Khi rollback, chỉ kích hoạt lại token cũ nếu nó chưa bị lộ và chưa bị xóa.

## 4. Lưu token an toàn trong Telegraf và ứng dụng

### 4.1. Telegraf ghi vào InfluxDB OSS 2.x

Tạo token chỉ có quyền write cho bucket Telegraf. Trong `telegraf.conf`, tham chiếu biến môi trường thay vì chép token raw:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telegraf"
```

Telegraf thay `${INFLUX_TOKEN}` bằng giá trị môi trường trước khi phân tích cấu hình. Biến phải được cấp cho đúng process/service khởi chạy Telegraf; đặt biến trong terminal người quản trị không tự động làm biến xuất hiện trong Windows Service, systemd service hoặc container đã chạy.

Telegraf cũng hỗ trợ secret store. Với plugin option hỗ trợ secret, tham chiếu theo dạng `@{store_id:secret_key}`. Secret store giúp tránh ghi credential vào file cấu hình; secret được phân giải khi chạy.

### 4.2. Telegraf ghi vào InfluxDB 3 Core

Telegraf mới có thể dùng output plugin v3:

```toml
[[outputs.influxdb_v3]]
  urls = ["https://influx3.example.internal:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "telemetry"
```

Nếu dùng workload tương thích v2 hoặc phiên bản Telegraf cũ, plugin `influxdb_v2` có thể ghi qua v2 compatibility API; với InfluxDB 3 Core, `organization` đặt chuỗi rỗng và `bucket` là tên database.

Lưu ý quyền: token của InfluxDB 3 Core là admin token. Core không có resource token để giới hạn chỉ write database. Nếu kiến trúc cần credential ingest có quyền hẹp theo database, dùng tính năng resource token của InfluxDB 3 Enterprise/Cloud hoặc đánh giá lại ranh giới triển khai; không giả định Core admin token đã được giới hạn bởi tên database trong cấu hình Telegraf.

### 4.3. Java client

Ứng dụng Java dùng secret được inject từ secret manager vào runtime:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;

String url = System.getenv("INFLUX_URL");
String org = System.getenv("INFLUX_ORG");
String token = System.getenv("INFLUX_TOKEN");

if (url == null || org == null || token == null || token.isBlank()) {
    throw new IllegalStateException("InfluxDB connection secret is missing");
}

try (InfluxDBClient client = InfluxDBClientFactory.create(
        url, token.toCharArray(), org)) {
    // Use the client for the application's read/write operations.
}
```

Ví dụ trên dùng Java Client cho InfluxDB 2.x. Đóng client khi ứng dụng shutdown. Không ghi token vào exception message, application properties được commit, actuator environment endpoint hoặc debug log. Nếu dùng InfluxDB 3, chọn client/API v3 và cơ chế token tương ứng.

### 4.4. Secret không được truyền qua log hoặc command line

| Vị trí | Rủi ro | Cách xử lý |
|---|---|---|
| Git/source code | Token tồn tại lâu trong lịch sử commit | Secret manager; nếu đã commit, revoke/rotate ngay |
| `telegraf.conf` | Người đọc file có thể lấy token | `${ENV}` hoặc secret store |
| Docker image/layer | Token tồn tại trong image đã push | Inject secret lúc runtime; rebuild image sau khi loại bỏ |
| CI/CD log | Token có thể bị echo hoặc in từ command output | Mask secret, tắt shell tracing, không echo token |
| Shell history/process args | Token có thể lưu trong history hoặc process list | Dùng secret store/environment injection; không đặt raw token trong command argument |
| URL/query string | Proxy/access log có thể ghi token | Chỉ dùng Authorization header |
| HTTP debug trace | Header có thể bị dump | Tắt debug khi có credential; redact Authorization |
| Ticket/chat/screenshot | Secret bị sao chép ngoài hệ thống kiểm soát | Chỉ chia sẻ token reference/ID, không chia sẻ secret |

## 5. Luân chuyển token trong InfluxDB OSS 2.x

### 5.1. Tạo token write-only cho Telegraf

Lấy bucket ID bằng UI hoặc `influx bucket list`. Dùng một tài khoản service có quyền tạo authorization:

```bash
influx auth create \
  --org operations \
  --user telegraf_svc \
  --description "telegraf-prod-telemetry-write" \
  --write-bucket <TELEMETRY_BUCKET_ID>
```

Lệnh trả token mới. Lưu ngay vào secret manager dưới một tên có version, ví dụ `influx/telegraf/prod/v2`. Không cấp `--all-access` hoặc `--operator` cho agent chỉ ghi metrics.

Token read-only cho dashboard:

```bash
influx auth create \
  --org operations \
  --user grafana_svc \
  --description "grafana-prod-telemetry-read" \
  --read-bucket <TELEMETRY_BUCKET_ID>
```

Quyền thực tế cần thêm có thể khác nếu dashboard còn đọc task, dashboard metadata hoặc nhiều bucket. Chỉ thêm quyền theo lỗi truy cập đã xác minh, không chuyển sang All Access để xử lý nhanh.

### 5.2. Inventory và tìm authorization ID

Dùng UI tại **Data (Load Data) → API Tokens** hoặc CLI:

```bash
influx auth list
```

Tìm token theo description, owner, scope và status. Dùng `influx auth find --json` khi cần đối chiếu authorization ID; các thao tác `active`, `inactive` và `delete` dùng ID chứ không dùng token secret.

Không gửi toàn bộ output token/API authorization vào log hoặc ticket. API `GET /api/v2/authorizations` trên OSS có thể trả token value dạng rõ; chỉ dùng khi thật sự cần, bảo vệ output và không lưu nó vào hệ thống log tập trung.

### 5.3. Vô hiệu hóa tạm thời

Lấy authorization ID của token cũ, sau đó:

```bash
influx auth inactive -i <AUTH_ID>
```

Token inactive không còn được chấp nhận để xác thực. Có thể kích hoạt lại để rollback:

```bash
influx auth active -i <AUTH_ID>
```

Vô hiệu hóa phù hợp khi cần dừng tạm một consumer, kiểm tra token nào đang được dùng hoặc triển khai rotation có overlap. Nếu token bị lộ, ưu tiên thu hồi ngay và không kích hoạt lại token bị xâm phạm.

### 5.4. Xóa authorization cũ

Sau khi consumer đã chuyển và thời gian quan sát kết thúc:

```bash
influx auth delete -i <AUTH_ID>
```

Xóa là hành động dứt điểm. Muốn consumer hoạt động lại phải tạo token mới và triển khai secret mới. Xóa token cũ không xóa dữ liệu đã ghi trong bucket; token chỉ là credential kiểm soát truy cập.

### 5.5. Vô hiệu hóa qua HTTP API

Nếu automation dùng API, PATCH authorization theo ID:

```bash
curl --request PATCH \
  "https://influx.example.internal:8086/api/v2/authorizations/${AUTH_ID}" \
  --header "Authorization: Token ${INFLUX_ADMIN_TOKEN}" \
  --header "Content-Type: application/json" \
  --data '{"status":"inactive"}'
```

Credential trong `INFLUX_ADMIN_TOKEN` phải có quyền `write: authorizations`. Không dùng token sắp bị thu hồi làm credential duy nhất để thu hồi chính nó. API cũng hỗ trợ `DELETE /api/v2/authorizations/{authID}` để xóa authorization.

### 5.6. Quy trình rotation cho OSS 2.x khi không có TTL

OSS 2.x không tự hết hạn token theo thời gian trong authorization model. Thiết lập chính sách bên ngoài, ví dụ review mỗi 90 ngày hoặc theo yêu cầu nội bộ:

| Thời điểm | Hành động |
|---|---|
| Trước ngày rotation | Kiểm tra owner, consumer, scope, secret reference |
| Ngày rotation | Tạo token mới cùng scope, lưu vào secret manager |
| Giai đoạn chuyển đổi | Cập nhật Telegraf/Java/Grafana, restart hoặc reload từng consumer |
| Sau xác minh | Inactivate token cũ, theo dõi lỗi ingest/query |
| Hết cửa sổ rollback | Delete token cũ, cập nhật inventory |

90 ngày là ví dụ chính sách tổ chức, không phải TTL do InfluxDB OSS 2.x thực thi.

## 6. Luân chuyển token trong InfluxDB 3 Core

### 6.1. Tạo named admin token có expiry

Named admin token có toàn quyền admin. Chỉ dùng cho tác vụ quản trị có lý do rõ ràng:

```bash
influxdb3 create token --admin \
  --token "$INFLUXDB3_OPERATOR_TOKEN" \
  --name "maintenance-admin-90d" \
  --expiry 90d
```

CLI trả token raw một lần. Lưu vào secret store ngay. `--expiry 90d` đặt thời hạn 90 ngày cho named admin token; nếu bỏ `--expiry`, token không tự hết hạn.

Không cấp named admin token cho Telegraf hoặc dashboard nếu mục đích chỉ là ghi/đọc dữ liệu. Vì Core không hỗ trợ database/resource token, named admin token vẫn có quyền quản trị toàn server.

### 6.2. Liệt kê metadata token

```bash
influxdb3 show tokens
```

Dùng metadata tên, loại, trạng thái và expiry để kiểm tra inventory. Lệnh cần một admin token còn hiệu lực, được cung cấp qua `INFLUXDB3_AUTH_TOKEN` hoặc tùy chọn `--token`. Token secret không phải thông tin cần đưa vào bảng kiểm kê.

### 6.3. Xóa named admin token

```bash
influxdb3 delete token --token-name "maintenance-admin-90d"
```

Lệnh cần admin token còn hiệu lực qua `INFLUXDB3_AUTH_TOKEN` hoặc tùy chọn `--token`. Xóa token khiến các client đang dùng nó không còn xác thực được. Không thể undo; phải tạo token khác nếu cần quyền trở lại.

### 6.4. Regenerate operator token

Operator token `_admin` không hết hạn và không thể delete/edit. Có thể regenerate:

```bash
influxdb3 create token --admin \
  --regenerate \
  --token "$INFLUXDB3_OPERATOR_TOKEN"
```

Regenerate vô hiệu hóa operator token cũ. Trước khi chạy:

1. Xác nhận operator token hiện tại có trong break-glass vault.
2. Xác định nơi token operator đang được dùng.
3. Chuẩn bị cập nhật secret và restart consumer quản trị.
4. Thực hiện regenerate trong cửa sổ thay đổi có giám sát.
5. Lưu operator token mới ngay; kiểm tra CLI/API bằng token mới.

Lệnh cần token operator hiện tại. Nếu đã mất operator token, chỉ bật recovery server trong một cửa sổ bảo trì và giữ endpoint trên loopback/trusted network; endpoint recovery không yêu cầu xác thực và tự tắt sau khi regenerate thành công:

```bash
# Terminal 1: start the recovery endpoint, bound to localhost by default.
influxdb3 serve --admin-token-recovery-http-bind

# Terminal 2: regenerate through the recovery endpoint. This request does not use the old token.
influxdb3 create token --admin --regenerate \
  --host http://127.0.0.1:8182
```

Không expose port recovery ra mạng người dùng hoặc Internet. Không thực hiện thử nghiệm regenerate trên production để “xem token có hoạt động không”.

## 7. Token database trong InfluxDB 3 Enterprise và Cloud

### 7.1. Tạo token giới hạn theo database

Ví dụ token Telegraf chỉ có quyền ghi database `telemetry` trong InfluxDB 3 Enterprise/Cloud:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-prod-telemetry" \
  --expiry 90d
```

Token dashboard chỉ đọc:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "dashboard-prod-telemetry" \
  --expiry 90d
```

Các lệnh trên minh họa `--permission` theo cú pháp resource token của Enterprise/Cloud. Chúng không phải lệnh tạo database token trong InfluxDB 3 Core. CLI cần admin credential hiện hành qua `INFLUXDB3_AUTH_TOKEN` hoặc tùy chọn `--token`.

### 7.2. Đặt expiry và thu hồi

- Có thể đặt `--expiry 90d`, `--expiry 1y` hoặc duration phù hợp.
- Nếu không đặt expiry, resource token còn hiệu lực cho đến khi bị revoke.
- Trong InfluxDB 3 Cloud Admin UI, database token có tùy chọn ngày hết hạn; có thể tắt expiry nếu chính sách cho phép.
- Xem token metadata bằng `influxdb3 show tokens` hoặc trang Tokens trong Admin UI.
- Xóa token bằng `influxdb3 delete token --token-name` hoặc thao tác Delete Token trong UI.

Khi token hết hạn, tạo token mới và cập nhật consumer. Không giả định token expired có thể được active trở lại.

### 7.3. Phân biệt named admin và database token

| Token | Quyền | Dùng cho |
|---|---|---|
| Operator | Toàn quyền hệ thống, do nhà cung cấp quản lý ở Cloud | Không cấp cho ứng dụng |
| Named admin | Toàn quyền admin instance | Quản trị có kiểm soát, automation quản trị |
| Database/resource token | Read/write theo database/resource | Telegraf, ứng dụng ghi dữ liệu, dashboard |

Trong Cloud, operator token được InfluxData quản lý; tạo named admin hoặc database token qua Admin UI/CLI/API theo quyền tài khoản. Với database token, secret chỉ xuất hiện lúc tạo. Nếu đóng dialog hoặc mất secret, tạo token khác và xóa token cũ.

## 8. Kiểm tra token hết hiệu lực, bị vô hiệu hóa hoặc sai quyền

### 8.1. Phân biệt ba tình trạng

| Tình trạng | InfluxDB OSS 2.x | InfluxDB 3 |
|---|---|---|
| Inactive/revoked | Authorization bị đặt `inactive`; có thể active lại nếu chưa delete | Token bị xóa hoặc trạng thái/expiry không còn hợp lệ theo edition |
| Expired | Không có TTL native trong mô hình OSS 2.x; nếu tổ chức tự đặt ngày rotation, việc hết hạn là policy ngoài server | Named admin và resource/database token hỗ trợ expiry theo loại/edition |
| Wrong scope | Token hợp lệ nhưng không có read/write permission trên resource | Resource token hợp lệ nhưng thiếu database/action permission; Core named admin không có scope hẹp |

Đừng kết luận mọi lỗi HTTP 401 đều do hết hạn. Token sai, inactive, thiếu quyền hoặc header sai định dạng đều có thể gây lỗi xác thực/từ chối; đọc response body và đối chiếu metadata token.

### 8.2. Kiểm tra token OSS 2.x bị inactive trong môi trường thử nghiệm

Tạo một token thử nghiệm, ghi lại authorization ID, sau đó inactivate:

```bash
influx auth inactive -i <TEST_AUTH_ID>
```

Gửi một request đọc/ghi đúng resource bằng token thử nghiệm. InfluxDB phải từ chối token inactive. Sau khi kiểm tra, có thể active lại:

```bash
influx auth active -i <TEST_AUTH_ID>
```

Cuối cùng xóa token thử nghiệm:

```bash
influx auth delete -i <TEST_AUTH_ID>
```

Chỉ làm bài kiểm tra này với token dùng riêng trong non-production. Không inactivate token đang phục vụ Telegraf hoặc dashboard thật chỉ để xác nhận cơ chế.

### 8.3. Kiểm tra expiry trong InfluxDB 3

Tạo một named admin/resource token thử nghiệm có TTL ngắn trong môi trường non-production, ví dụ `--expiry 1m`. Xác minh:

1. Trước expiry, token truy cập đúng endpoint và đúng scope.
2. `show tokens` hiển thị metadata/expiry tương ứng.
3. Sau thời điểm expiry, request bị từ chối.
4. Tạo token mới, triển khai lại và xác minh hoạt động.
5. Xóa token thử nghiệm nếu nó vẫn còn tồn tại.

Không chờ expiry của operator token: operator token không hết hạn. Với InfluxDB 3 Cloud, có thể bật Show Expired Tokens trong trang Tokens để xem các token đã hết hạn.

### 8.4. Kiểm tra đúng scope

Kiểm thử riêng hai trường hợp:

- Token Telegraf write-only ghi được vào bucket/database đích nhưng không đọc được dữ liệu.
- Token dashboard read-only đọc được dữ liệu được cấp quyền nhưng không ghi được.

Nếu token làm được nhiều hơn hợp đồng trên, scope đang quá rộng. Tạo token mới với quyền tối thiểu rồi chuyển consumer; không cố sửa permission trên authorization OSS 2.x hiện hữu.

## 9. Quy trình rotation không gián đoạn

### 9.1. Trước khi bắt đầu

- Liệt kê token name/ID, owner, consumer, scope và secret reference.
- Xác định tất cả nơi dùng token: Telegraf service, Java app, Grafana data source, scheduled task, CI/CD, script backup.
- Xác nhận token mới có thể được tạo bởi credential quản trị độc lập.
- Xác định thời gian overlap và rollback.
- Kiểm tra health/ingest/query baseline để biết tình trạng trước thay đổi.

### 9.2. Thực hiện theo kiểu blue-green

```mermaid
flowchart TD
    A[Inventory token cũ] --> B[Tạo token mới cùng scope]
    B --> C[Lưu secret mới]
    C --> D[Triển khai canary]
    D --> E{Write/query test PASS?}
    E -->|No| F[Giữ token cũ, sửa cấu hình mới]
    F --> D
    E -->|Yes| G[Chuyển toàn bộ consumer]
    G --> H[Quan sát lỗi và dữ liệu]
    H --> I[Inactivate token cũ]
    I --> J{Rollback window ổn?}
    J -->|No| K[Reactivate token cũ nếu an toàn]
    K --> F
    J -->|Yes| L[Delete token cũ]
    L --> M[Update inventory]
```

**Không xóa token cũ ngay sau khi tạo token mới.** Giữ overlap đủ để cập nhật mọi consumer và xác nhận telemetry không bị gián đoạn. Khi token cũ đã inactive, mọi consumer chưa chuyển sẽ bắt đầu báo lỗi; theo dõi Telegraf output errors, app logs và dashboard query failures.

### 9.3. Checklist xác nhận sau khi chuyển

- Telegraf không còn báo lỗi authentication và số điểm ingest tiếp tục tăng.
- Java service thực hiện được write/query đúng bucket.
- Grafana đọc được series cần thiết.
- CI/CD và scheduled tasks không còn tham chiếu secret version cũ.
- Không có lỗi 401/permission mới trong server/client logs.
- Token cũ inactive hoặc đã bị xóa.
- Secret cũ được xóa/disable trong vault sau khi hết rollback window.
- Inventory lưu ngày rotation, owner và secret reference mới.

## 10. Xử lý token bị lộ hoặc nghi bị lạm dụng

Đây là quy trình incident response, không phải rotation định kỳ:

1. Xác định token ID/name, owner, scope, edition và consumer liên quan. Không paste token raw vào ticket.
2. Inactivate/delete token bị lộ ngay trên InfluxDB OSS 2.x; xóa token bị lộ trong InfluxDB 3. Nếu là operator token Core, dùng quy trình regenerate khẩn cấp có operator token hiện tại.
3. Tạo credential thay thế với quyền tối thiểu và lưu vào secret manager.
4. Cập nhật consumer hợp lệ, xác minh ingest/query và khôi phục dịch vụ.
5. Kiểm tra access logs, proxy logs, Telegraf/app logs, CI logs và audit trail trong khoảng thời gian nghi bị lộ.
6. Kiểm tra bất thường trong dữ liệu: ghi vào bucket lạ, tăng ingest, xóa dữ liệu hoặc truy vấn không phù hợp.
7. Xoay các secret khác nếu token bị lộ cùng cấu hình, máy hoặc pipeline.
8. Ghi nhận nguyên nhân gốc và cập nhật quyền truy cập, log redaction, secret scanning, thời hạn rotation.

Nếu token OSS 2.x bị lộ, `influx auth inactive -i <AUTH_ID>` ngăn token tiếp tục được dùng; delete sẽ thu hồi dứt điểm. Không active lại token bị xâm phạm chỉ để khôi phục nhanh. Tạo token mới cho consumer hợp lệ.

## 11. Chẩn đoán lỗi xác thực

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
|---|---|---|
| HTTP 401 | Token thiếu, sai, hết hạn, inactive hoặc header sai | Kiểm tra secret được inject, Authorization scheme, trạng thái và expiry |
| HTTP 401 khi query/write | Token hợp lệ nhưng không có permission cần thiết (tùy API/edition có thể trả unauthorized) | Kiểm tra bucket/database scope và action read/write |
| HTTP 403 | Proxy, gateway hoặc server báo thiếu quyền | Đối chiếu response body, quyền resource và policy ở lớp proxy |
| Telegraf báo token empty | Biến môi trường không được service nhận | Kiểm tra environment của service/container, không chỉ terminal tương tác |
| Hoạt động sau restart rồi lại lỗi | Secret cũ được hard-code trong service config hoặc deployment | Tìm tất cả consumer và nguồn cấu hình ưu tiên |
| API token biến mất sau upgrade | InfluxDB OSS 2.9+ đã hash token và plaintext không thể khôi phục | Lấy token từ secret manager; nếu mất thì tạo token mới |
| Token mới tạo không dùng được | Tạo nhầm organization, bucket/database hoặc quyền | Kiểm tra metadata, owner và resource ID |
| Token bị từ chối sau rotation | Consumer chưa nhận secret mới hoặc chưa restart/reload | Kiểm tra version secret được mount và vòng đời process |
| `influxdb3` CLI báo unauthorized | Dùng token v2, token hết hạn hoặc Core operator token đã regenerate | Dùng đúng token v3 và cập nhật secret mới |
| Core app token có quyền quá rộng | Core chỉ có operator/named admin token | Không cấp cho workload thông thường; cân nhắc Enterprise/Cloud resource token |
| Lỗi TLS/certificate | URL HTTPS nhưng CA/hostname không khớp | Sửa certificate trust và SAN; không tắt xác minh TLS trong production |

Khi điều tra, không bật HTTP debug hoặc log header chứa token trên production trừ khi có cơ chế redact chắc chắn. Nếu đã ghi token vào log, xem log đó là nơi lộ secret và đưa token vào quy trình thu hồi.

## 12. Lab: rotation token cho Telegraf trên InfluxDB OSS 2.x

### Bối cảnh

- InfluxDB OSS 2.x tại `https://influx.example.internal:8086`.
- Organization `operations`.
- Bucket `telegraf`.
- Telegraf đang dùng token cũ `telegraf-prod-v1`.
- Người học có quyền quản lý authorization và quyền cập nhật secret của Telegraf.

### Bước 1 — Kiểm tra token hiện tại

Mở **Data (Load Data) → API Tokens** hoặc chạy:

```bash
influx auth list
```

Ghi nhận description, owner, authorization ID, status và quyền bucket. Không sao chép token raw vào ghi chú lab.

### Bước 2 — Tạo token thay thế

Lấy bucket ID và tạo token chỉ có write trên bucket:

```bash
influx auth create \
  --org operations \
  --user telegraf_svc \
  --description "telegraf-prod-v2" \
  --write-bucket <TELEGRAF_BUCKET_ID>
```

Lưu token mới trong secret store dưới version `telegraf-prod-v2`. Không ghi chuỗi token vào `telegraf.conf`.

### Bước 3 — Cập nhật cấu hình Telegraf

Giữ output plugin:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telegraf"
```

Cập nhật giá trị `INFLUX_TOKEN` trong secret store/secret injection của service, sau đó restart hoặc reload Telegraf theo cách triển khai. Xác minh service process thật sự nhận version mới.

### Bước 4 — Xác minh ghi dữ liệu

Kiểm tra log Telegraf không có lỗi unauthorized và số điểm trong bucket tiếp tục tăng. Nếu có môi trường staging, gửi một metric thử nghiệm vào measurement riêng rồi query bằng token read-only của người kiểm thử.

Không dùng token write-only của Telegraf để query dữ liệu; việc query thất bại là đúng theo least privilege.

### Bước 5 — Inactivate token cũ

Khi mọi Telegraf instance đã dùng token mới, chạy:

```bash
influx auth inactive -i <OLD_AUTH_ID>
```

Quan sát log thêm trong thời gian rollback. Nếu một agent cũ vẫn dùng token v1, nó sẽ không ghi được; tìm agent đó và cập nhật secret.

### Bước 6 — Xóa token cũ

Sau khi xác nhận không còn consumer dùng token v1:

```bash
influx auth delete -i <OLD_AUTH_ID>
```

Xóa secret version cũ khỏi vault theo chính sách lưu trữ. Cập nhật inventory với thời điểm rotation và token ID mới.

### Bước 7 — Kiểm tra token inactive

Trong non-production, tạo một token thử nghiệm, inactivate nó và xác nhận request bị từ chối; sau đó active lại và cuối cùng delete. Mục tiêu là hiểu khác biệt giữa inactivate có thể rollback và delete không thể undo.

## 13. Checklist production

- [ ] Đã xác định chính xác InfluxDB OSS 2.x, 3 Core, 3 Enterprise hay Cloud.
- [ ] Token có owner, mô tả, consumer, resource scope và secret reference.
- [ ] Không dùng operator token cho Telegraf, dashboard hoặc ứng dụng ingest thông thường.
- [ ] Token read/write chỉ có quyền cần thiết trên bucket/database.
- [ ] Mỗi consumer có token riêng; không dùng chung một token cho cả hệ thống.
- [ ] Token secret chỉ lưu trong secret manager hoặc kho được kiểm soát.
- [ ] Telegraf dùng `${ENV}` hoặc secret store thay vì token raw trong `telegraf.conf`.
- [ ] Java/app nhận secret qua runtime injection, không hard-code.
- [ ] HTTPS/TLS được bật và certificate được xác minh.
- [ ] Không ghi token hoặc Authorization header vào log, URL, ticket hay CI artifact.
- [ ] Có inventory authorization ID/name, owner, scope, status, expiry/rotation date.
- [ ] Với OSS 2.x, đã lên lịch rotation ngoài server vì token không có TTL native.
- [ ] Với OSS 2.9+, đã chuẩn bị token cần thiết trước lần khởi động đầu tiên sau upgrade hashing.
- [ ] Backup/restore có kế hoạch operator token phù hợp nếu token hashing bật.
- [ ] Với InfluxDB 3 Core, operator token được giữ trong break-glass vault; named admin token không cấp cho app thông thường.
- [ ] Với InfluxDB 3 Enterprise/Cloud, dùng resource/database token và expiry theo chính sách.
- [ ] Rotation có overlap, canary, kiểm tra ingest/query, cửa sổ rollback và bước retire.
- [ ] Đã thử quy trình inactivate, active, delete và token expiry ở non-production.
- [ ] Có runbook xử lý token leak và xác minh consumer sau thu hồi.

## 14. Ghi nhớ và tài liệu tham khảo

- Token là credential mang quyền; ai có token có thể thực hiện các hành động trong scope cho đến khi token bị vô hiệu hóa, xóa hoặc hết hạn.
- InfluxDB OSS 2.x có operator, All Access và Read/Write token; Read/Write token nên giới hạn theo bucket. Permission không thể chỉnh sau khi tạo.
- OSS 2.x authorization có trạng thái active/inactive nhưng không có TTL per-token trong mô hình API/CLI; phải rotation theo lịch bên ngoài.
- `influx auth inactive` tạm vô hiệu hóa, `influx auth active` bật lại, `influx auth delete` xóa vĩnh viễn authorization.
- InfluxDB OSS 2.9.0+ hash token trên đĩa mặc định; sau migration không thể khôi phục plaintext. Capture secret cần dùng trước upgrade.
- InfluxDB 3 Core chỉ có operator và named admin token; cả hai có quyền admin. Operator không hết hạn/không thể delete, named admin hỗ trợ expiry.
- InfluxDB 3 Enterprise/Cloud hỗ trợ database/resource token có quyền read/write theo database và expiry.
- InfluxDB 3 Cloud operator token do InfluxData quản lý; database token secret chỉ xuất hiện khi tạo.
- Telegraf hỗ trợ environment variable `${...}` và secret store `@{store_id:secret_key}`; giữ token khỏi file cấu hình plaintext.
- Rotation theo kiểu create → store → deploy → verify → inactivate/revoke → observe → delete giúp giảm gián đoạn và có đường rollback.
- Token hashing bảo vệ secret at rest trên server; không thay thế secret manager, TLS, least privilege hoặc rotation.

Tài liệu chính thức:

1. [InfluxDB OSS 2 — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — loại token, quyền, token hashing và vòng đời.
2. [InfluxDB OSS 2 — Create a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) — token chỉ hiển thị sau khi tạo, scope bucket và CLI/API.
3. [InfluxDB OSS 2 — View tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/view-tokens/) — xem token metadata và quyền.
4. [InfluxDB OSS 2 — Update a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/update-tokens/) — active/inactive bằng UI, CLI và PATCH API.
5. [InfluxDB OSS 2 — Delete a token](https://docs.influxdata.com/influxdb/v2/admin/tokens/delete-token/) — xóa authorization bằng CLI/API.
6. [InfluxDB OSS 2 — influx auth create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/) — flags tạo token theo bucket và organization.
7. [InfluxDB OSS 2 — influx auth inactive](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/inactive/) — vô hiệu hóa token.
8. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/) — cung cấp token và cơ chế quản lý token Core.
9. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/) — operator token, named admin, expiry và regenerate.
10. [InfluxDB 3 Cloud — Manage tokens](https://docs.influxdata.com/influxdb3/cloud/admin/tokens/) — admin/database token, expiry và lưu secret.
11. [InfluxDB 3 Cloud — Auth token API](https://docs.influxdata.com/influxdb3/cloud/api/auth-token/) — delete, named admin expiry và resource token.
12. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — quyền read/write theo database và expiry.
13. [Telegraf — InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — cấu hình token và secret store.
14. [Telegraf — Environment variables](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — tham chiếu biến môi trường và secret store.
15. [InfluxDB OSS 2 — Enable TLS](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/) — mã hóa kết nối client/server và cấu hình Telegraf HTTPS.
16. [InfluxDB 3 Core — Regenerate an admin token](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/regenerate/) — điều kiện regenerate operator token và recovery server khi mất token.
