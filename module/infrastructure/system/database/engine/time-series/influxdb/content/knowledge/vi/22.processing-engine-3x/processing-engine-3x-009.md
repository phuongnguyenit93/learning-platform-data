# Phân quyền, bảo vệ bí mật và giới hạn tác động của mã plugin

> **Chương:** Processing Engine (3.x)  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Bảo vệ InfluxDB 3 Core và Enterprise khi thực thi Python plugin qua Processing Engine: ranh giới tin cậy, quyền triển khai mã và trigger, token, bí mật, dependency, giới hạn trigger, sandbox ở cấp máy chủ, kiểm soát mạng/tài nguyên, audit và ứng phó sự cố. Các ví dụ phải được đối chiếu với edition và phiên bản InfluxDB 3 đang vận hành.

## 1. Vì sao plugin cần được xem là mã chạy trong vùng đặc quyền?

Processing Engine cho phép InfluxDB 3 chạy Python plugin khi có sự kiện ghi dữ liệu, lịch định kỳ hoặc HTTP request. Plugin có thể truy vấn dữ liệu, ghi dữ liệu dẫn xuất, dùng cache, gọi công cụ bên ngoài và tạo endpoint tích hợp. Nhờ vậy, nhiều tác vụ có thể chạy ngay cạnh database mà không cần một ứng dụng middleware riêng.

Khả năng này cũng mở rộng bề mặt tấn công. Một plugin lỗi hoặc độc hại có thể:

- Đọc dữ liệu mà tiến trình database có quyền truy cập.
- Ghi hoặc xóa dữ liệu thông qua API mà plugin được cung cấp.
- Gọi dịch vụ ngoài, gửi dữ liệu ra mạng hoặc làm lộ credential mà tiến trình đọc được.
- Tiêu thụ CPU, RAM, thread, I/O hoặc tạo quá nhiều truy vấn.
- Ghi log dữ liệu nhạy cảm, làm lộ token trong log hoặc thông báo lỗi.
- Làm ảnh hưởng plugin khác hoặc chính database nếu thay đổi trạng thái dùng chung hay làm cạn tài nguyên.

Vì vậy, plugin phải được quản lý như một thành phần phần mềm chạy trong tiến trình máy chủ. Người được phép tải hoặc cập nhật plugin về thực chất đang được trao quyền đưa mã thực thi vào môi trường database.

## 2. Hiểu đúng ranh giới cách ly của Processing Engine

### 2.1. Python VM được nhúng trong tiến trình InfluxDB

Processing Engine là embedded Python virtual machine chạy bên trong tiến trình InfluxDB 3. Plugin không mặc định chạy trong một container hay một process hệ điều hành riêng cho từng file Python. Tài liệu kiến trúc mô tả plugin chạy cùng process space với database; các plugin được thực thi trong cùng Python process.

Processing Engine có khái niệm execution context riêng cho mỗi lần thực thi và cơ chế quản lý cache/tài nguyên. Điều đó hữu ích cho vòng đời thực thi và trạng thái plugin, nhưng **không đồng nghĩa với sandbox bảo mật ở cấp hệ điều hành**. Không được suy ra rằng một plugin không thể ảnh hưởng plugin khác hoặc không thể truy cập tài nguyên mà process InfluxDB có quyền truy cập.

### 2.2. Ba lớp cần phân biệt

| Lớp | Cơ chế | Bảo vệ điều gì? | Không bảo đảm điều gì? |
| --- | --- | --- | --- |
| Quyền InfluxDB | Admin token, resource token (theo edition), RBAC | Ai được quản trị API, database và triển khai code | Không cô lập Python code khỏi process |
| Quy tắc Processing Engine | `plugin-dir`, path validation, trigger allowlist, package policy | Nơi tải plugin, loại trigger và nguồn dependency | Không giới hạn đầy đủ quyền OS của từng plugin |
| Bảo vệ máy chủ | systemd sandbox, container, filesystem ACL, network policy, quota | Tài nguyên và bề mặt hệ điều hành mà process được sử dụng | Không tự phân quyền riêng từng plugin trong cùng process |

### 2.3. Hệ quả về mô hình tin cậy

Chỉ đưa plugin đã được review và phê duyệt vào thư mục plugin. Không cho phép người dùng không đáng tin cậy tự upload Python code vào server. Không dùng path validation hoặc `--package-manager disabled` như bằng chứng rằng plugin không thể thực hiện hành động nguy hiểm: hai cơ chế này chỉ giải quyết một số đường tấn công cụ thể.

Nếu workload cần chạy mã do nhiều nhóm hoặc khách hàng không tin cậy cung cấp, hãy đặt chúng trong dịch vụ worker riêng với danh tính OS, container, network và quota riêng. Không coi execution context của Processing Engine là ranh giới multi-tenant.

## 3. Quyền triển khai mã và quyền quản trị trigger

### 3.1. Upload và update plugin cần admin token

Trong InfluxDB 3 Core và Enterprise, các thao tác upload plugin qua CLI `--upload` hoặc API `/api/v3/plugins/files` yêu cầu admin token. Cập nhật plugin đang được trigger sử dụng cũng yêu cầu admin token. Standard resource token không có quyền upload hoặc sửa mã plugin.

Điều này tạo ra ranh giới quan trọng:

- Người vận hành dữ liệu có thể được cấp quyền đọc/ghi database phù hợp.
- Người phát triển plugin có thể gửi code để review và kiểm thử.
- Chỉ nhóm quản trị được ủy quyền mới được đưa code đã duyệt vào môi trường chạy.

Không dùng chung admin token giữa nhà phát triển, CI/CD, người trực ca và ứng dụng runtime. Admin token có quyền quản trị toàn server; nếu lộ token này, kẻ tấn công có thể thực hiện các thao tác quản trị chứ không chỉ ghi dữ liệu.

### 3.2. Operator token và named admin token

Trong InfluxDB 3 Core, operator token có tên `_admin`, được tạo đầu tiên, có toàn quyền và không hết hạn theo mô tả hiện hành. Có thể regenerate operator token; thao tác này vô hiệu token cũ. Named admin token cũng có toàn quyền nhưng hỗ trợ thời hạn hết hạn và có thể quản lý riêng.

Quy tắc vận hành:

1. Giữ operator token trong kho bí mật quản trị, chỉ dùng cho bootstrap hoặc tình huống quản trị cần thiết.
2. Tạo named admin token riêng cho quy trình triển khai plugin.
3. Đặt expiration ngắn nhất phù hợp với lịch triển khai và thu hồi sau khi không còn cần.
4. Không ghi token vào source code, Docker image, file plugin, lệnh shell lưu trong lịch sử hoặc log CI.
5. Khi token nghi bị lộ, revoke/regenerate theo loại token và kiểm tra hoạt động quản trị liên quan.

### 3.3. Core và Enterprise có khác biệt về token/RBAC

Không áp dụng mọi ví dụ token giữa các edition một cách máy móc:

- Tài liệu InfluxDB 3 Core hiện mô tả rõ operator/named admin token và CLI `influxdb3 create token --admin`.
- InfluxDB 3 Enterprise tài liệu hóa resource token với quyền database như `db:telemetry:read` hoặc `db:telemetry:read,write`; token có thể đặt expiry. Enterprise 3.12 hỗ trợ multi-user authentication và RBAC, nhưng tính năng này opt-in.
- Tài liệu CLI Core và Enterprise có thể khác nhau theo release. Kiểm tra `influxdb3 create token --help` trên binary thực tế trước khi dùng cờ `--permission` hoặc API token endpoint của Enterprise.

Ví dụ token database chỉ dành cho Enterprise khi phiên bản triển khai hỗ trợ:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "telemetry-reader" \
  --expiry 30d
```

Token này giới hạn ứng dụng bên ngoài ở quyền đọc database `telemetry`. Nó không biến plugin thành một process sandbox, cũng không thay thế quyền admin cần thiết để upload/update plugin.

### 3.4. Phân tách vai trò trong quy trình phát hành

| Vai trò | Nhiệm vụ | Quyền nên có |
| --- | --- | --- |
| Plugin author | Viết và kiểm thử code | Repo source, môi trường dev; không có admin production |
| Reviewer | Review source, dependency và quyền tác động | Đọc source, manifest, test report |
| Release operator | Đưa artifact đã duyệt vào plugin directory và tạo/update trigger | Named admin token có thời hạn |
| Runtime service | Chạy InfluxDB và plugin | OS account không đặc quyền, chỉ đọc/ghi các path cần thiết |
| Data client | Đọc/ghi database qua API | Resource token hẹp nếu edition hỗ trợ |
| Auditor | Xem lịch sử thay đổi và trạng thái | Read-only log, inventory, deployment record |

Người có quyền cập nhật plugin có thể thay đổi hành vi của tất cả trigger đang dùng file đó. Vì vậy, việc review và phát hành cần tách khỏi quyền vận hành dữ liệu hằng ngày.

## 4. Bảo vệ thư mục plugin và nguồn cung ứng mã

### 4.1. `plugin-dir` là ranh giới vị trí tải file

Processing Engine chỉ được kích hoạt khi cấu hình `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`. Với các bản phân phối hiện hành, Docker image và gói DEB/RPM thường bật sẵn plugin directory; binary/source có thể không bật nếu chưa cấu hình.

Plugin path khi tạo hoặc cập nhật trigger phải được giải quyết bên trong `plugin-dir`. InfluxDB chặn:

- Đường dẫn tương đối có `../` hoặc `../../`.
- Đường dẫn tuyệt đối như `/etc/passwd` hoặc `/tmp/plugin.py`.
- Symlink trỏ ra ngoài thư mục plugin.

Ví dụ:

```text
PLUGIN_DIR/
├── transforms/
│   └── normalize.py
├── alerts/
│   └── temperature_alert.py
└── __init__.py
```

Đường dẫn hợp lệ là `transforms/normalize.py` hoặc `alerts/temperature_alert.py` khi chúng nằm trong `PLUGIN_DIR`. Path validation giúp chống directory traversal; nó không xác minh logic Python có an toàn hay không.

### 4.2. Kiểm soát quyền filesystem

Chỉ tài khoản dịch vụ InfluxDB và quy trình phát hành được ủy quyền mới cần quyền truy cập thư mục plugin. Người dùng ứng dụng, tài khoản Telegraf và tài khoản không liên quan không nên có quyền ghi vào đây.

Mô hình thường dùng:

- Thư mục plugin và source đã phát hành: service đọc được; chỉ release operator có quyền thay đổi.
- Thư mục virtual environment/dependency: chỉ quy trình quản trị dependency được phép cài hoặc cập nhật.
- Data directory và log directory: quyền theo đúng nhu cầu của dịch vụ.
- File bí mật: đặt ngoài source/plugin directory, quyền đọc chỉ cấp cho danh tính tiến trình thực sự cần.

Không đặt plugin directory trong thư mục home của người dùng phát triển. Gói systemd mặc định của InfluxDB 3 Core bật `ProtectHome=true`, do đó process không được truy cập `/home`; đây là một phần của host sandbox chứ không phải lỗi plugin.

### 4.3. Cẩn trọng với plugin lấy từ GitHub hoặc repository từ xa

Plugin có tiền tố `gh:` được tải từ repository được cấu hình, mặc định là repository plugin chính thức của InfluxData. InfluxDB tải source khi tạo trigger để xác thực và tải lại khi trigger bắt đầu, chẳng hạn khi server khởi động hoặc trigger được bật lại. Vì vậy, plugin tham chiếu tới nhánh có thể nhận nội dung mới khi trigger được nạp lại.

Thực hành an toàn:

1. Review source và lịch sử thay đổi trước khi dùng plugin bên ngoài.
2. Ưu tiên repository nội bộ hoặc mirror đã được phê duyệt cho môi trường production.
3. Ghi nhận nguồn, phiên bản, commit/tag hoặc checksum của artifact đã review trong hồ sơ release.
4. Không để trigger production tự phụ thuộc vào một nguồn không được kiểm soát thay đổi.
5. Với InfluxDB 3.12.3 trở lên, cập nhật plugin `gh:` bằng `influxdb3 update trigger --path` theo tài liệu; các bản cũ có quy trình disable/enable để tải lại.

Không nhầm việc plugin path nằm trong `plugin-dir` với việc nguồn code đã đáng tin cậy. Một file tải từ Internet vẫn là code chạy trong tiến trình InfluxDB.

### 4.4. Review dependency như review code

Plugin có thể cài thư viện Python vào embedded virtual environment. Một dependency độc hại hoặc bị chiếm quyền phát hành có thể chạy code trong cùng môi trường đặc quyền với plugin.

Trước khi cài:

- Chỉ cài dependency thực sự cần.
- Xác định nguồn package, phiên bản và giấy phép.
- Quét lỗ hổng và kiểm tra dependency bắc cầu.
- Tránh cài package trực tiếp từ URL hoặc nhánh không cố định trong production.
- Kiểm thử tương thích với Python environment đi kèm InfluxDB 3; không tạo virtualenv bằng system Python thay cho Python bundled của InfluxDB.
- Ghi nhận dependency lock/manifest cùng phiên bản plugin.

Trong InfluxDB 3 Core, `--package-manager disabled` vẫn chặn các yêu cầu cài package nhưng tùy chọn này đã deprecated từ 3.10; ở các bản mới, `pip` được đóng gói và luôn dùng cho dependency installation, còn giá trị `disabled` được giữ để tương thích và trả lỗi 403 khi có yêu cầu cài package. Kiểm tra warning và tài liệu của đúng phiên bản trước khi chuẩn hóa cấu hình.

## 5. Giới hạn loại trigger được phép sử dụng

### 5.1. Ba loại trigger có bề mặt tác động khác nhau

| Trigger | Cách kích hoạt | Rủi ro cần kiểm soát |
| --- | --- | --- |
| WAL/data write: `table:<name>` hoặc `all_tables` | Khi dữ liệu được ghi/flush theo trigger | Tần suất cao, ảnh hưởng write path, đọc nhầm bảng nhạy cảm |
| Scheduled: `every:` hoặc `cron:` | Theo lịch | Công việc kéo dài, chạy dồn, truy vấn phạm vi lớn |
| HTTP request: `request:<path>` | Qua endpoint `/api/v3/engine/<path>` | Bề mặt API, request giả mạo, payload lớn, abuse hoặc SSRF nếu plugin gọi URL theo input |

Chỉ tạo trigger đúng với mục đích. Nếu plugin chỉ tổng hợp định kỳ, không cần cấp trigger HTTP. Nếu plugin xử lý một bảng cụ thể, ưu tiên `table:<TABLE_NAME>` thay vì `all_tables` rồi tự lọc trong code.

### 5.2. Allowlist trigger ở cấp server

InfluxDB 3 Core có tùy chọn `--restrict-plugin-triggers-to` để giới hạn trigger type được phép. Các giá trị được tài liệu hóa gồm `wal`, `schedule` và `request`; biến môi trường tương ứng là `INFLUXDB3_RESTRICT_PLUGIN_TRIGGERS_TO`.

Ví dụ chỉ cho phép trigger theo WAL:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --plugin-dir /var/lib/influxdb3/plugins \
  --restrict-plugin-triggers-to=wal
```

Nếu cần schedule hoặc request, chỉ thêm đúng loại trigger đã được phê duyệt theo cú pháp của phiên bản cài đặt. Đây là allowlist ở cấp server, không phải quyền riêng cho từng plugin. Kiểm tra `influxdb3 serve --help` và config reference của bản đang chạy trước khi áp dụng.

### 5.3. Giới hạn phạm vi dữ liệu ngay ở trigger

Không dùng `all_tables` chỉ vì tiện. Trigger quá rộng có thể chạy plugin trên dữ liệu ngoài dự kiến, tăng tải và đưa dữ liệu nhạy cảm vào code xử lý. Nếu phải dùng `all_tables`, kiểm tra loại bảng ở đầu hàm và return sớm với bảng không được phép; danh sách cho phép phải được review như một phần cấu hình bảo mật.

Ví dụ:

```python
ALLOWED_TABLES = {"sensor_readings", "machine_status"}

def process_writes(influxdb3_local, table_batches, args=None):
    for batch in table_batches:
        table_name = batch["table_name"]
        if table_name not in ALLOWED_TABLES:
            continue

        # Chỉ xử lý dữ liệu của các bảng đã được phê duyệt.
        process_batch(influxdb3_local, table_name, batch["rows"])
```

Allowlist trong code là lớp kiểm tra logic bổ sung; vẫn nên giới hạn trigger theo bảng khi có thể. Nếu mã plugin bị sửa, allowlist trong code có thể bị loại bỏ, còn việc phân tách trigger và quyền triển khai tạo thêm điểm kiểm soát.

## 6. Bảo vệ bí mật và credential

### 6.1. Không nhúng bí mật vào source hoặc trigger arguments

Trigger arguments được chuyển vào plugin dưới dạng dictionary chuỗi (`Dict[str, str]`). Chúng phù hợp cho cấu hình như threshold, tên bảng, email nhận thông báo hoặc chế độ xử lý. Không coi trigger arguments là kho bí mật.

Không đặt các giá trị sau trong source code, trigger arguments, plugin filename hoặc log:

- Admin token, database token, API key.
- Mật khẩu database hoặc object storage.
- Private key, client secret, webhook signing secret.
- Chuỗi kết nối chứa username/password.

Ví dụ cấu hình được:

```bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "threshold_check.py" \
  --trigger-arguments "threshold=90,notify_channel=ops-alerts" \
  --database telemetry \
  threshold_monitor
```

`threshold` và `notify_channel` là cấu hình nghiệp vụ, không phải credential. Secret gửi tới dịch vụ bên ngoài cần được cấp qua secret manager hoặc file cấu hình bí mật do nền tảng vận hành quản lý.

### 6.2. Không có plugin secret vault riêng được mô tả trong API cơ bản

Tài liệu Processing Engine mô tả `args`, `influxdb3_local` và trigger context, nhưng không mô tả một secret vault riêng biệt hoặc quyền đọc secret theo từng plugin. Do các plugin chạy chung Python process, bất kỳ secret nào được đưa vào môi trường chung hoặc file mà process đọc được đều phải được xem là có thể tiếp cận bởi code plugin chạy trong process đó.

Vì vậy:

1. Ưu tiên secret manager của nền tảng triển khai; cấp credential qua cơ chế runtime được bảo vệ.
2. Nếu dùng file, đặt ngoài `plugin-dir`, giới hạn owner/group/mode và chỉ mount vào môi trường cần thiết.
3. Không lưu secret trong repository, Docker image, file `.py`, notebook, fixture hoặc ví dụ học tập.
4. Không log `os.environ`, request headers, request body hoặc exception chứa URL/credential.
5. Tách credential theo mục đích và hệ thống đích; không dùng một API key có quyền rộng cho mọi plugin.
6. Có quy trình rotate và revoke khi người vận hành, plugin hoặc máy chủ thay đổi.

### 6.3. Bảo vệ credential trong systemd deployment

Gói DEB/RPM của InfluxDB 3 Core cung cấp systemd unit với các thư mục mặc định như `/etc/influxdb3`, `/var/lib/influxdb3` và `/var/lib/influxdb3/plugins`. Tài liệu khuyến nghị siết quyền `/etc/influxdb3` xuống `0750` nếu lưu credential ở đó. Cần kiểm tra owner/group thực tế và quyền đọc của tài khoản dịch vụ.

Unit mặc định bật `ProtectHome=true`; không đặt secret ở home directory của tài khoản quản trị rồi giả định plugin sẽ đọc được. Đặt credential tại vị trí được service account cho phép truy cập, nhưng không mở rộng quyền filesystem chỉ để làm plugin chạy được.

### 6.4. HTTP trigger phải xử lý request như input không tin cậy

Plugin HTTP nhận request headers, query parameters và body. Không ghi toàn bộ headers vào log vì có thể chứa authorization hoặc signature. Hãy:

- Xác thực chữ ký hoặc danh tính caller ở gateway/reverse proxy theo mô hình triển khai.
- Allowlist HTTP method, content type và kích thước body.
- Validate schema, kiểu dữ liệu và giới hạn số phần tử.
- Chặn URL do caller cung cấp hoặc kiểm tra host/IP đích để tránh SSRF.
- Redact token/cookie/authorization header trước khi log.
- Áp rate limit và timeout ở lớp ingress.
- Không trả stack trace, path nội bộ hoặc secret trong response.

Endpoint `/api/v3/engine/<REQUEST_PATH>` là API tùy chỉnh do trigger tạo ra. Đưa endpoint vào mạng nội bộ hoặc reverse proxy có kiểm soát; không mặc định xem nó là webhook riêng tư chỉ vì nó chạy bên trong database.

## 7. Giới hạn quyền truy cập dữ liệu và API

### 7.1. Phân biệt quyền của người gọi API với quyền của plugin

Token dùng để xác thực lệnh CLI/HTTP API của người dùng hoặc ứng dụng. Plugin chạy qua Processing Engine và nhận đối tượng API nội bộ `influxdb3_local` để query, write, log và quản lý cache. Không nên giả định token của người tạo trigger tự động trở thành danh tính runtime riêng cho plugin.

Khi thiết kế quyền:

- Cấp token cho client bên ngoài theo đúng database và thao tác cần dùng.
- Chỉ cấp admin token cho release operator hoặc tác vụ quản trị.
- Không nhúng token quản trị vào plugin để plugin tự gọi lại API quản trị.
- Đưa các thao tác nhạy cảm như tạo database, sửa token, upload code và cập nhật trigger vào quy trình quản trị riêng.
- Nếu plugin cần gọi dịch vụ ngoài, cấp credential chỉ có quyền trên đúng API và tài nguyên cần thiết.

### 7.2. Resource token và RBAC trong Enterprise

Trong InfluxDB 3 Enterprise, resource token có thể giới hạn database và hành động. Ví dụ token chỉ đọc database telemetry:

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "telemetry-reader" \
  --expiry 30d
```

Token đọc/ghi:

```bash
influxdb3 create token \
  --permission "db:telemetry:read,write" \
  --name "telemetry-transformer" \
  --expiry 7d
```

Resource token phù hợp cho client và integration cần truy cập database. Nó không cấp quyền upload/update plugin; thao tác đó vẫn cần admin token. Trong Enterprise, RBAC đa người dùng có thể được bật từ 3.12; cần xác nhận cấu hình authentication và role thực tế trước khi phân quyền cho nhóm.

### 7.3. Không tạo ảo giác phân quyền theo plugin

Một database có thể có nhiều trigger và plugin. Nếu chúng cùng chạy trong một Python process và dùng chung API nội bộ, không được coi việc gắn trigger vào một database là ranh giới bảo mật giữa các plugin.

Nếu hai nhóm cần quyền tin cậy khác nhau:

1. Không cho cả hai nhóm quyền sửa chung plugin directory.
2. Tách plugin, trigger và database theo trách nhiệm nghiệp vụ.
3. Giới hạn quyền triển khai code vào một nhóm release.
4. Với mã không tin cậy, dùng worker/service riêng có OS identity và credential riêng.
5. Nếu cần isolation mạnh giữa workload, cân nhắc instance hoặc node/process tách biệt theo khả năng của edition, nhưng vẫn đánh giá credential và kênh internode.

## 8. Hardening máy chủ bằng systemd hoặc container

### 8.1. systemd sandbox mặc định của DEB/RPM

Trên Linux có systemd 248 trở lên, unit DEB/RPM mặc định của InfluxDB 3 Core cung cấp một lớp sandbox cho toàn bộ process database:

| Chỉ thị | Tác dụng |
| --- | --- |
| `User=influxdb3`, `Group=influxdb3` | Chạy dịch vụ bằng user không đặc quyền |
| `UMask=0027` | Tạo file với quyền mặc định hạn chế |
| `NoNewPrivileges=true` | Không cho process nhận thêm privilege |
| `CapabilityBoundingSet=` và `AmbientCapabilities=` rỗng | Loại bỏ Linux capabilities không cần thiết |
| `ProtectSystem=strict` | Làm phần lớn filesystem hệ thống chỉ đọc |
| `ProtectHome=true` | Chặn truy cập thư mục home |
| `PrivateTmp=true` | Tách /tmp khỏi host |
| `PrivateDevices=true` | Giới hạn thiết bị nhìn thấy |
| `RestrictNamespaces=true` | Chặn tạo namespace mới |
| `SystemCallFilter=...` | Giới hạn syscall được phép |

Nếu systemd cũ hơn 248, một số directive có thể không được hỗ trợ và dịch vụ có thể chạy mà không có toàn bộ sandbox dự kiến. Kiểm tra journal để phát hiện lỗi Unknown lvalue và xác minh unit thực tế bằng lệnh systemctl cat influxdb3-core.

### 8.2. Bổ sung giới hạn theo môi trường

Tài liệu InfluxDB gợi ý các directive có thể cần tùy chỉnh:

- IPAddressAllow và IPAddressDeny: giới hạn địa chỉ mạng mà process được phép kết nối.
- MemoryHigh và MemoryMax: giới hạn bộ nhớ process; hữu ích để bảo vệ host khỏi plugin tiêu thụ RAM.
- CPUQuota, Nice, TasksMax, LimitNPROC: giới hạn CPU, process và thread.
- IOWeight: điều chỉnh ưu tiên I/O.
- ReadOnlyPaths, ReadWritePaths, InaccessiblePaths: giới hạn path bổ sung được đọc/ghi.

Ví dụ override systemd ở mức khung:

```ini
[Service]
MemoryHigh=<SOFT_MEMORY_LIMIT>
MemoryMax=<HARD_MEMORY_LIMIT>
CPUQuota=<CPU_QUOTA>
TasksMax=<MAX_TASKS>
```

Các giá trị phải được chọn theo tải database và plugin thực tế. Đây là giới hạn cho **toàn bộ process InfluxDB**, không phải quota riêng từng plugin; đặt quá thấp có thể làm database, ingest hoặc query bị ảnh hưởng. Đo baseline trước khi áp dụng và kiểm tra cả workload giờ cao điểm.

Không bật PrivateNetwork=true theo thói quen: tài liệu InfluxDB 3 Core nêu giới hạn socket activation khiến tùy chọn này hiện không dùng được. Network filtering bằng IPAddressAllow/Deny cũng áp dụng cho process database và plugin cùng lúc; phải giữ các địa chỉ cần thiết cho client, DNS, object storage, internode và integration.

### 8.3. Dùng container như một lớp bảo vệ bổ sung

Khi chạy Docker hoặc Kubernetes:

- Chạy container bằng user không phải root nếu image/deployment hỗ trợ.
- Không mount Docker socket hoặc host filesystem vào container plugin.
- Chỉ mount data directory, plugin directory và secret volume thật sự cần.
- Dùng read-only root filesystem nếu tương thích; tách writable volume rõ ràng.
- Giới hạn CPU, memory, PID và ephemeral storage bằng cấu hình container/orchestrator.
- Dùng network policy để chỉ cho phép database kết nối đến các dịch vụ cần thiết.
- Không dùng privileged, host PID hoặc host network nếu không có yêu cầu rõ ràng.

Container tạo ranh giới cho toàn bộ InfluxDB process. Vì plugin chạy trong process đó, container không tạo isolation riêng giữa plugin A và plugin B.

### 8.4. Khi nào cần process node riêng trong Enterprise?

Trong InfluxDB 3 Enterprise cluster, có thể chạy Processing Engine trên node riêng ở mode process để tách tải plugin khỏi ingest/query node. Điều này giúp cô lập tải vận hành và mở rộng năng lực xử lý.

Tuy nhiên, process node **không phải ranh giới bảo mật**. Nó cần credential object storage, license và internode credential giống các node liên quan; plugin query/write/log qua internode protocol. Nếu không cấu hình internode TLS/JWT theo hướng dẫn, traffic internode có thể không được mã hóa. Tách node để quản lý tải, không thay thế việc tin cậy source code và bảo vệ credential.

## 9. Giới hạn tác động khi trigger đang chạy

### 9.1. Chọn synchronous hay asynchronous có chủ đích

Mặc định, trigger chạy đồng bộ: mỗi instance đợi instance trước hoàn tất. Có thể bật asynchronous để nhiều instance của cùng trigger chạy đồng thời. Asynchronous tăng throughput khi workload độc lập, nhưng có thể làm tăng đồng thời CPU, RAM, truy vấn và ghi.

Không bật asynchronous chỉ để che việc plugin chạy chậm. Trước khi bật, kiểm tra:

- Hàm xử lý có state mutable dùng chung không?
- Hai lần chạy có thể ghi cùng measurement/tag/timestamp không?
- Có thứ tự sự kiện cần bảo toàn không?
- Dịch vụ ngoài có idempotency key hoặc cơ chế chống gửi trùng không?
- Giới hạn concurrency ở tầng ứng dụng và máy chủ đã đủ chưa?

Nếu không chứng minh được tính an toàn khi chạy song song, giữ mặc định synchronous.

Ví dụ bật asynchronous và tự disable khi lỗi:

```bash
influxdb3 create trigger \
  --trigger-spec "table:metrics" \
  --path "heavy_process.py" \
  --run-asynchronous \
  --error-behavior disable \
  --database telemetry \
  metrics_processor
```

Chỉ bật cờ `--run-asynchronous` khi code đã an toàn khi chạy đồng thời. `--error-behavior disable` giúp dừng trigger khi lỗi; operator phải kiểm tra log và chủ động enable lại sau khi khắc phục.

### 9.2. Chọn hành vi lỗi của trigger

InfluxDB hỗ trợ các hành vi:

| error_behavior | Hành vi | Khi phù hợp |
| --- | --- | --- |
| log | Ghi lỗi; mặc định | Lỗi cần điều tra thủ công hoặc không nên retry tự động |
| retry | Thử chạy lại ngay sau lỗi | Xử lý có thể lặp an toàn và lỗi có khả năng tạm thời |
| disable | Tự vô hiệu trigger khi lỗi | Tác vụ nhạy cảm cần dừng để tránh tiếp tục gây tác động |

Retry có thể lặp lại một phần side effect đã xảy ra trước khi plugin lỗi. Ví dụ plugin đã gửi email nhưng lỗi khi ghi metric; lần retry có thể gửi email lần nữa. Thiết kế idempotency key, lưu checkpoint và tách side effect khỏi phần tính toán trước khi bật retry.

### 9.3. Đặt giới hạn ở bên trong plugin

Plugin nên có giới hạn logic độc lập với giới hạn máy chủ:

- Giới hạn số hàng xử lý trong một batch.
- Giới hạn time range của query; không query toàn bộ lịch sử khi chỉ cần vài phút.
- Giới hạn số lần gọi API ngoài và timeout cho từng request.
- Dừng vòng lặp khi vượt deadline nội bộ.
- Tránh tải toàn bộ dataset vào RAM; xử lý theo chunk.
- Không tự tạo thread/process không giới hạn.
- Dùng allowlist cho bảng, endpoint, measurement và tag filter.
- Kiểm tra input trước khi tạo query hoặc URL.

Các giới hạn trong code không thay thế CPU/memory quota ở OS. Nếu plugin có lỗi vòng lặp hoặc thư viện native treo, host-level limits vẫn cần để bảo vệ máy chủ.

## 10. Logging, audit và khả năng truy vết

### 10.1. Không log bí mật hoặc payload nhạy cảm

Plugin có thể ghi log qua các hàm influxdb3_local.info(), warn() và error(). Hãy log trạng thái, số lượng bản ghi, trigger name và correlation ID; không log token, mật khẩu, request Authorization header, private key hoặc toàn bộ payload cảm biến chứa dữ liệu nhạy cảm.

Ví dụ log an toàn:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    batch_id = (args or {}).get("batch_id", "unknown")
    influxdb3_local.info(
        f"rollup started batch_id={batch_id} scheduled_at={call_time}"
    )
```

Tránh format toàn bộ args hoặc request headers vào log nếu trong đó có credential. Thông báo lỗi từ thư viện HTTP/database đôi khi chứa URL có query parameter; cần redaction trước khi ghi.

### 10.2. Kiểm kê plugin đã nạp

Có thể xem plugin bằng CLI:

```bash
influxdb3 show plugins --format json --token "$ADMIN_TOKEN"
```

Hoặc truy vấn bảng hệ thống system.plugin_files trong database _internal:

```sql
SELECT
  plugin_name,
  file_name,
  file_path,
  size_bytes,
  last_modified
FROM system.plugin_files
ORDER BY last_modified DESC;
```

Bảng này giúp kiểm kê file, vị trí, kích thước và thời điểm sửa đổi. Nó không thay thế Git diff, checksum hoặc code review. So sánh với manifest release đã phê duyệt để phát hiện plugin file bị thay đổi ngoài quy trình.

### 10.3. Theo dõi trigger và lỗi thực thi

Dùng lệnh influxdb3 show summary --database <DATABASE> để xem trigger gắn với database. Lỗi plugin với hành vi log được ghi ra stdout và bảng system.processing_engine_logs trong database của trigger.

Theo dõi:

- Trigger mới xuất hiện hoặc bị disable bất thường.
- Plugin file thay đổi ngoài release window.
- Tăng đột biến số lần chạy hoặc thời gian chạy.
- Lỗi lặp lại, retry liên tục hoặc trigger tự disable.
- CPU/RAM/network tăng trùng thời điểm trigger chạy.
- Log có dấu hiệu chứa token, header hoặc payload nhạy cảm.

Giữ log đủ lâu để điều tra nhưng không lưu payload nhạy cảm vô thời hạn. Giới hạn quyền truy cập log vì log có thể chứa metadata về dữ liệu và cấu hình nội bộ.

## 11. Cấu hình triển khai theo mức rủi ro

### 11.1. Nếu không dùng plugin, hãy tắt Processing Engine

Nếu workload không cần plugin, tắt Processing Engine giúp không khởi tạo Python environment và PyO3 bindings, giảm bề mặt tấn công và tài nguyên.

- Với Docker, bỏ biến môi trường `INFLUXDB3_PLUGIN_DIR` khỏi container environment. Đặt biến thành chuỗi rỗng không tắt engine; cần unset hoặc loại bỏ biến.
- Với DEB/RPM, comment hoặc xóa cấu hình `plugin-dir` trong file cấu hình systemd, sau đó restart service.
- Với binary/source, không truyền `--plugin-dir`.

Không xóa plugin directory chỉ để tắt engine. Trạng thái kích hoạt dựa trên cấu hình plugin-dir, không dựa trên việc thư mục có tồn tại hay không.

### 11.2. Profile production có plugin

Một profile triển khai production nên có các đặc điểm:

1. plugin-dir nằm trong vùng dữ liệu do service account quản lý; code được release operator ghi, service đọc.
2. Trigger type được allowlist theo nhu cầu; không bật HTTP nếu không cần endpoint.
3. Dependency được review và cài từ nguồn được phê duyệt; package installation runtime bị khóa theo chính sách edition/version.
4. Service chạy bằng user không đặc quyền; filesystem, network và resource quota được harden ở cấp host/container.
5. Admin token dùng riêng cho release, có expiry nếu loại token hỗ trợ; không đưa vào plugin runtime.
6. Có inventory plugin, checksum artifact, trigger configuration và log để audit.
7. Có cách disable trigger, rollback code và rotate credential khi xảy ra sự cố.

### 11.3. Lưu ý phiên bản cho package installation

Tài liệu plugin có ví dụ dùng `--package-manager disabled` để chặn cài package trong môi trường air-gapped. Tuy nhiên, từ InfluxDB 3 Core 3.10, tùy chọn package-manager đã deprecated; Python và pip được đóng gói, pip được dùng để cài dependency. Giá trị disabled vẫn được giữ cho tương thích và tiếp tục chặn các yêu cầu cài package qua CLI/API với HTTP 403.

Do đó, với bản 3.10 trở lên:

- Xác nhận binary có hỗ trợ tùy chọn và kiểm tra startup deprecation warning.
- Cài dependency được duyệt trước khi khóa package installation.
- Không hiểu disabled là sandbox cho code Python; plugin vẫn chạy theo quyền process.
- Kiểm soát nguồn package và quyền quản trị API cài package riêng với quyền chạy trigger.

## 12. Quy trình phát hành và thay đổi plugin

### 12.1. Từ source đến artifact production

Quy trình release có thể tổ chức thành các bước:

1. **Phát triển:** tác giả làm việc trên branch riêng, không có admin token production.
2. **Review:** kiểm tra logic, API nội bộ được gọi, truy vấn/ghi dữ liệu, URL ngoài, filesystem, log và xử lý lỗi.
3. **Dependency review:** khóa phiên bản, rà soát dependency bắc cầu và quét lỗ hổng.
4. **Kiểm thử:** chạy ở môi trường dev/staging với dữ liệu giả lập và trigger không có quyền rộng.
5. **Đóng gói:** tạo artifact bất biến, checksum và release note; lưu source tương ứng.
6. **Phê duyệt:** reviewer xác nhận database, trigger type, quyền, secret và resource budget.
7. **Triển khai:** release operator dùng named admin token để upload/update hoặc chuyển file vào plugin directory theo quy trình được bảo vệ.
8. **Bật trigger:** tạo/enable trigger sau khi xác minh file và cấu hình.
9. **Quan sát:** theo dõi logs, duration, số lần chạy, tài nguyên và kết quả nghiệp vụ.
10. **Đóng release:** lưu lại checksum, token identity, người triển khai, thời gian và trạng thái.

### 12.2. Thay đổi plugin đang được sử dụng

Update plugin có thể thay code ngay lập tức trong khi trigger configuration vẫn được giữ. Điều này thuận tiện cho phát hành, nhưng một lỗi mới có thể tác động mọi trigger tham chiếu đến file đó.

Trước update:

- Xác định tất cả trigger đang tham chiếu plugin file.
- Lưu bản code và cấu hình trước thay đổi.
- Đánh giá schema output, side effect và khả năng tương thích.
- Có phương án disable trigger nếu health check thất bại.

Sau update:

- Kiểm tra system.plugin_files và checksum artifact.
- Chạy test trigger có kiểm soát.
- Xác nhận log không có lỗi lặp và dữ liệu đầu ra đúng.
- Nếu thất bại, disable trigger, restore artifact đã duyệt và xác minh lại.

### 12.3. Quản lý trigger theo vòng đời

Trigger có thể được tạo, xem, disable, enable và xóa bằng CLI/API. Không để trigger thử nghiệm còn bật trong production. Với trigger HTTP, xóa hoặc disable trigger khi endpoint không còn được dùng; cập nhật route/gateway cùng thời điểm để tránh endpoint mồ côi.

Chính sách error behavior cũng là một phần release:

- log: theo dõi và xử lý thủ công.
- retry: chỉ khi toàn bộ thao tác có thể lặp an toàn.
- disable: phù hợp với xử lý nhạy cảm cần fail closed.

Ghi lại lựa chọn này trong hồ sơ release, không để mặc định ngầm trở thành quyết định thiếu chủ đích.

## 13. Ứng phó khi nghi plugin bị xâm phạm

Khi phát hiện plugin lạ, token lộ, dữ liệu bị gửi ra ngoài hoặc trigger chạy bất thường, ưu tiên ngăn tác động tiếp diễn:

1. Disable trigger liên quan hoặc tắt Processing Engine nếu không thể xác định phạm vi.
2. Nếu là HTTP trigger, chặn route tại gateway/firewall trong khi điều tra.
3. Giữ lại log, trigger summary, inventory plugin và bản sao artifact hiện tại để phục vụ phân tích.
4. So sánh plugin file với source/checksum release đã duyệt; xác định thời điểm và danh tính triển khai.
5. Revoke hoặc regenerate token bị lộ; rotate credential của dịch vụ ngoài có thể đã bị truy cập.
6. Kiểm tra các database, endpoint và hệ thống ngoài mà plugin có thể đã đọc/ghi.
7. Khôi phục plugin từ artifact đã xác minh; không chỉ sửa nóng một vài dòng mà không lưu dấu vết.
8. Enable lại trigger sau khi xác nhận nguyên nhân đã được xử lý và quyền/tài nguyên đã được giới hạn.

Không xóa log hoặc plugin file trước khi lưu bằng chứng cần thiết. Nếu admin token bị lộ, coi đó là sự cố quản trị toàn instance, không chỉ là sự cố của một plugin.

## 14. Bài lab: harden một plugin trigger

Lab dùng InfluxDB 3 Core trong môi trường thử nghiệm riêng. Không dùng admin token production, secret thật hoặc endpoint Internet có dữ liệu nhạy cảm.

### Bước 1 — Tạo plugin chỉ ghi log trạng thái

Tạo file safe_probe.py trong plugin directory:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    run_label = (args or {}).get("label", "dev-probe")
    influxdb3_local.info(
        f"probe started label={run_label} call_time={call_time}"
    )
    return {"ok": True, "label": run_label}
```

Plugin không đọc file, không gọi mạng ngoài, không nhận token và không ghi dữ liệu. Dùng nó để kiểm tra vòng đời trigger trước khi thử các API có side effect.

### Bước 2 — Tạo trigger schedule với cấu hình không nhạy cảm

```bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "safe_probe.py" \
  --trigger-arguments "label=staging-probe" \
  --database telemetry \
  safe_probe
```

Không đưa credential vào trigger arguments. Xác nhận trigger chỉ chạy trong database thử nghiệm.

### Bước 3 — Thử path validation

Thử tạo trigger với path ../outside.py hoặc path tuyệt đối ngoài plugin directory. Server phải từ chối đường dẫn không hợp lệ. Sau đó dùng path tương đối hợp lệ bên trong plugin directory.

### Bước 4 — Thử giới hạn trigger type

Khởi chạy instance thử nghiệm với trigger allowlist chỉ cho phép WAL, rồi thử tạo schedule trigger. Xác nhận trigger type ngoài allowlist bị từ chối theo phiên bản server. Khởi động lại instance theo cấu hình allowlist cần thiết trước khi tiếp tục lab.

### Bước 5 — Kiểm tra quyền upload và update

Thử upload plugin bằng admin token thử nghiệm. Sau đó thử cùng thao tác bằng standard resource token trong môi trường Enterprise có hỗ trợ resource token. Xác nhận resource token không thể upload hoặc sửa plugin code.

### Bước 6 — Kiểm tra inventory và log

```sql
SELECT
  plugin_name,
  file_name,
  file_path,
  size_bytes,
  last_modified
FROM system.plugin_files
ORDER BY last_modified DESC;
```

Đọc log trigger trong system.processing_engine_logs và xác nhận không có token hoặc payload bí mật. So sánh file inventory với checksum release đã lưu.

### Bước 7 — Thử error behavior

Tạo một plugin thử nghiệm có thể chủ động phát sinh lỗi. Thử từng hành vi log, retry và disable trên trigger riêng biệt. Ghi nhận số lần thực thi, trạng thái trigger và tác động phụ; không thử retry với webhook/email thật.

### Bước 8 — Viết biên bản

Ghi lại:

- Phiên bản/edition InfluxDB và kiểu triển khai.
- Plugin path, checksum và dependency.
- Trigger type, database và trigger arguments.
- Token loại nào đã được dùng để deploy.
- Path validation và trigger allowlist có hoạt động không.
- Log/inventory có thể audit được không.
- Tài nguyên và network policy nào đang bảo vệ process.

## 15. Checklist bảo mật trước khi bật plugin production

- [ ] Source code đã được review và có owner chịu trách nhiệm.
- [ ] Plugin chỉ được upload/update bởi release operator được ủy quyền.
- [ ] Admin token không nằm trong source, trigger arguments, log hoặc runtime plugin config.
- [ ] Token ứng dụng được giới hạn theo database/action/expiry khi edition hỗ trợ.
- [ ] Trigger type được giới hạn; không dùng HTTP hoặc all_tables nếu không cần.
- [ ] Plugin path nằm trong plugin directory và không có symlink thoát ra ngoài.
- [ ] Plugin source và dependency có version/checksum/manifest được lưu.
- [ ] Runtime package installation tuân thủ chính sách và đúng semantics phiên bản.
- [ ] Secret nằm trong secret manager hoặc file được bảo vệ, ngoài plugin source.
- [ ] HTTP trigger có authentication, validation, size limit, rate limit và network control ở ingress.
- [ ] systemd/container chạy bằng user không đặc quyền và có filesystem/network/resource limits.
- [ ] Đã đánh giá rủi ro shared Python process; không xem execution context là sandbox.
- [ ] Synchronous/asynchronous và error behavior được chọn có chủ đích.
- [ ] Có log, inventory, checksum, release record và rollback plan.
- [ ] Có quy trình disable trigger, rotate token và xử lý sự cố.

## 16. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/): embedded Python VM, process model, execution context, cache và resource handling.
2. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): plugin lifecycle, trigger types, arguments, dependency management, upload/update, path validation và plugin security.
3. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): plugin-dir, plugin-repo, package-manager, restrict-plugin-triggers-to và resource configuration.
4. [InfluxDB 3 Core — Security](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox, user/group, filesystem protection, network filtering và resource directives.
5. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/): xác thực CLI/API và cách cung cấp token.
6. [InfluxDB 3 Core — Manage admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/): operator token, named admin token và quyền quản trị.
7. [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/): quyền database/system và expiry cho resource token.
8. [InfluxDB 3 Enterprise — RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/): role và giới hạn multi-user authentication.
9. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/): tách process node, internode credential và lưu ý process node không phải security boundary.

**Ghi nhớ:** Plugin Processing Engine là code tin cậy chạy trong tiến trình InfluxDB. Admin token kiểm soát việc đưa code vào server; plugin-dir/path validation kiểm soát vị trí file; trigger allowlist giới hạn cách code được kích hoạt; systemd/container giới hạn quyền của process trên host. Những lớp này bổ sung cho nhau nhưng không tạo sandbox riêng cho từng plugin. Bảo vệ secret, review dependency, audit artifact và có rollback là điều kiện để vận hành plugin an toàn.
