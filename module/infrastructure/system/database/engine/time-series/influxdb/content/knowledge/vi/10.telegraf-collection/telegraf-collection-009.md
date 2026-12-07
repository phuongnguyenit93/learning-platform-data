# Bảo vệ thông tin xác thực bằng biến môi trường hoặc secret store

> **Chương:** Thu thập với Telegraf. **Phạm vi:** Bảo vệ username/password, API token và thông tin xác thực mà Telegraf cần khi lấy metrics từ dịch vụ hoặc ghi dữ liệu vào InfluxDB. Bài tập trung vào cách cấp secret cho agent, nội suy biến môi trường, secret store, quyền truy cập, xoay vòng và kiểm chứng. Ví dụ dùng Telegraf 1.x; các plugin/secret store có yêu cầu phiên bản tối thiểu riêng, cần kiểm tra binary đang triển khai.

## 1. Vì sao credential cần được quản lý riêng?

Một Telegraf agent có thể cần username/password để đọc endpoint HTTP hoặc ghi vào InfluxDB OSS 1.x, token có quyền ghi bucket của InfluxDB 2.x, token ghi database InfluxDB 3 Core, hoặc thông tin xác thực tới một dịch vụ metrics nguồn. Nếu đặt credential trực tiếp trong file cấu hình, bất kỳ ai có quyền đọc file đều có thể lấy secret. Nếu commit file lên Git, secret có thể tồn tại trong lịch sử commit kể cả khi đã xóa ở commit mới.

Thay credential bằng biến môi trường giúp tách giá trị khỏi TOML, nhưng biến môi trường **không tự là một kho bí mật**. Giá trị vẫn có thể lộ qua process environment, cấu hình service, container metadata, crash dump hoặc công cụ debug. Telegraf còn cung cấp **secret store plugin** để lấy credential từ keyring, systemd credentials, Docker secrets, Vault hoặc nguồn được hỗ trợ; cấu hình chỉ giữ tham chiếu thay vì giá trị.

Lựa chọn phụ thuộc nơi chạy agent, phiên bản Telegraf, option plugin đích và cách tổ chức secret của hệ thống. Mục tiêu là cấp đúng credential cho đúng agent, giữ credential khỏi file cấu hình thông thường, giới hạn quyền và xoay vòng mà không làm gián đoạn ingest kéo dài.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt biến môi trường với secret store và nhận biết giới hạn bảo mật của từng cơ chế.
- Dùng cú pháp `${VAR}`, `${VAR:?message}` đúng kiểu TOML và tránh default nguy hiểm cho credential.
- Cấu hình secret reference `@{store_id:secret_name}` cho option mà plugin thực sự hỗ trợ.
- Chọn OS keyring, systemd credentials, Docker secrets hoặc Vault theo môi trường triển khai.
- Xoay vòng token/password và xác minh kết nối mà không in secret.

## 2. Threat model: credential có thể lộ ở đâu?

| Vị trí | Rủi ro | Biện pháp |
|---|---|---|
| `telegraf.conf` trong repository | Secret nằm trong Git history, bản sao hoặc pull request | Chỉ giữ placeholder/reference; không commit secret |
| File cấu hình trên host | User có quyền đọc file lấy được token | Hạn chế quyền filesystem; dùng secret store khi phù hợp |
| Shell history | Lệnh `export TOKEN=...` hoặc `telegraf secrets set ...` lưu giá trị | Không gõ secret literal vào command; dùng cơ chế nhập/provision an toàn |
| Process environment | Người có quyền OS phù hợp có thể đọc môi trường process hoặc dump | Hạn chế quyền user/root; ưu tiên secret store cho credential nhạy cảm |
| systemd unit / EnvironmentFile | `Environment=` hoặc file môi trường có thể bị đọc | Phân quyền file; dùng systemd credentials thay cho env khi có thể |
| Docker metadata | Biến trong `environment:` có thể xuất hiện qua inspect/metadata | Dùng Docker secrets và `secretstores.docker` |
| Kubernetes Pod spec / etcd | Secret qua env hoặc manifest có thể lộ cho người có quyền đọc API/etcd | RBAC, mã hóa etcd, Secret volume/CSI hoặc secret manager ngoài cluster |
| Log và support bundle | Credential có thể xuất hiện trong error context hoặc cấu hình đã nội suy | Redact; không dump effective config hoặc request headers |
| Backup và artifact CI | Bản sao cấu hình có thể chứa credential cũ | Mã hóa, giới hạn người đọc, retention và quy trình xóa |

Không có cách nào làm credential biến mất khỏi process khi plugin cần dùng nó để xác thực. Secret store giúp **giảm nơi lưu và nơi hiển thị**, còn quyền truy cập host, agent, memory, network và log vẫn phải được kiểm soát.

### 2.1. Ba lớp bảo vệ

- **Secret at rest:** nơi lưu credential ban đầu, ví dụ OS keyring, encrypted file, systemd credential, Docker secret hoặc Vault.
- **Secret delivery:** cách cấp credential cho Telegraf khi khởi động/chạy, ví dụ environment, credential directory hoặc secret store plugin.
- **Secret use:** plugin dùng credential để kết nối nguồn hoặc InfluxDB; cần TLS và quyền tối thiểu.

Một token được lưu trong Vault nhưng lại copy vào TOML hoặc log khi triển khai vẫn có thể bị lộ. Một token đưa qua biến môi trường có thể không nằm trong file cấu hình nhưng vẫn có thể bị đọc từ process environment hoặc container metadata.

### 2.2. Cấp quyền tối thiểu

Credential của Telegraf chỉ nên có đúng quyền của pipeline:

- Writer chỉ được ghi vào database/bucket dành cho agent hoặc tenant đó.
- Input credential chỉ đọc endpoint metrics cần thu thập.
- Không dùng admin token, token toàn tổ chức hoặc password của người dùng cá nhân cho agent.
- Dùng credential riêng theo môi trường và theo nhóm agent khi cần thu hồi độc lập.
- Đặt thời hạn, audit và quy trình rotation phù hợp; tránh một token bất biến dùng chung cho toàn bộ fleet.

Với InfluxDB OSS 1.x, `outputs.influxdb` dùng HTTP username/password khi server bật authentication. Với InfluxDB 2.x, `outputs.influxdb_v2` dùng token và bucket/org. Với InfluxDB 3.x, `outputs.influxdb_v3` dùng token. Cơ chế secret ở Telegraf không thay thế việc cấu hình quyền trên InfluxDB.

## 3. Biến môi trường trong Telegraf

### 3.1. Nội suy trước khi parse TOML

Trong file cấu hình, tham chiếu biến bằng `${VARIABLE_NAME}`. Telegraf thay biến **trước khi parse TOML**, vì vậy dấu nháy phải đúng kiểu của giá trị cuối:

| Giá trị thay thế | Cách viết trong TOML | Ví dụ |
|---|---|---|
| String | Đặt trong nháy kép | `token = "${INFLUX_TOKEN}"` |
| Number | Không đặt nháy kép | `metric_batch_size = ${BATCH_SIZE}` |
| Boolean | Không đặt nháy kép | `skip_database_creation = ${SKIP_DB_CREATE}` |
| URL trong danh sách string | Biến nằm trong chuỗi TOML | `urls = ["${INFLUX_URL}"]` |

Ví dụ output InfluxDB 2.x:

```toml
[[outputs.influxdb_v2]]
  urls = ["${INFLUX_URL}"]
  organization = "${INFLUX_ORG}"
  bucket = "${INFLUX_BUCKET}"
  token = "${INFLUX_TOKEN}"
```

Telegraf nhận các biến từ **environment của chính process agent**. Biến có trong terminal của người quản trị nhưng không được truyền vào service/container sẽ không có tác dụng với agent đang chạy.

### 3.2. Bắt buộc phải có credential

Telegraf hỗ trợ shell parameter expansion:

| Cú pháp | Ý nghĩa |
|---|---|
| `${VAR}` | Thay bằng giá trị VAR; nếu không tồn tại thì biến có thể rỗng |
| `${VAR:-default}` | Dùng default nếu biến unset hoặc rỗng |
| `${VAR-default}` | Dùng default chỉ khi biến unset |
| `${VAR:?message}` | Báo lỗi nếu biến unset hoặc rỗng |
| `${VAR?message}` | Báo lỗi nếu biến unset |

Đối với credential bắt buộc, nên fail-fast thay vì âm thầm dùng giá trị mặc định:

```toml
[[outputs.influxdb_v2]]
  urls = ["${INFLUX_URL:?INFLUX_URL is required}"]
  organization = "${INFLUX_ORG:?INFLUX_ORG is required}"
  bucket = "${INFLUX_BUCKET:?INFLUX_BUCKET is required}"
  token = "${INFLUX_TOKEN:?INFLUX_TOKEN is required}"
```

Không viết `token = "${INFLUX_TOKEN:-demo-token}"` trong cấu hình production. Nếu biến bị thiếu, agent có thể chạy với credential giả hoặc sai đích, tạo lỗi xác thực và backlog. Thông báo lỗi chỉ nên mô tả **tên biến**, không bao giờ chứa giá trị secret.

### 3.3. Kiểu dữ liệu và ký tự đặc biệt

Telegraf thay text trước khi parse TOML. Nếu `BATCH_SIZE=1000`, dùng `metric_batch_size = ${BATCH_SIZE}` để TOML nhận integer. Nếu viết `metric_batch_size = "${BATCH_SIZE}"`, TOML nhận string và plugin có thể báo sai kiểu. Tương tự, `token` phải là string trong nháy kép.

Với string chứa dấu nháy kép, backslash hoặc ký tự đặc biệt, phải bảo đảm giá trị sau khi thay thế vẫn là TOML hợp lệ. Không tự nối secret vào một chuỗi TOML tùy ý nếu không kiểm soát encoding.

### 3.4. Khai báo biến theo nơi chạy agent

**Shell Linux/macOS** (minh họa cách truyền biến cho process con):

```bash
INFLUX_URL="https://influx.example.internal" \
INFLUX_ORG="platform" \
INFLUX_BUCKET="metrics_prod" \
INFLUX_TOKEN="VALUE_INJECTED_BY_SECURE_PROVISIONING" \
telegraf --config /etc/telegraf/telegraf.conf
```

`VALUE_INJECTED_BY_SECURE_PROVISIONING` là placeholder, không phải token dùng được. Không gõ token thật trực tiếp vào shell command, script hoặc lịch sử terminal. Biến shell không tự được kế thừa bởi service systemd đã chạy trước đó.

Với gói `.deb`/`.rpm`, tài liệu Telegraf hỗ trợ khai báo environment trong `/etc/default/telegraf`; service đọc file này khi khởi động. Nếu dùng cách đó, giới hạn quyền đọc file và chỉ giữ biến thực sự cần thiết. File này vẫn là một nơi lưu credential dạng plaintext nếu có token trong đó.

**Windows PowerShell:** biến `$env:INFLUX_TOKEN` chỉ thuộc môi trường của PowerShell process và process con được khởi chạy từ đó. Windows service chạy dưới account khác không tự nhận biến từ terminal tương tác. Không gõ token literal vào lệnh vì command có thể được lưu trong history; dùng cơ chế cấp secret của service account hoặc Windows Credential Manager.

### 3.5. Giới hạn bảo mật của environment

Biến môi trường thuận tiện khi deployment cần dùng cùng template cho nhiều môi trường, secret được cấp bởi service manager/orchestrator, hoặc plugin không hỗ trợ secret store cho option cần dùng. Tuy nhiên:

- Không commit file `.env` có secret; `.gitignore` không xóa secret đã commit trước đó.
- Không dùng `Environment=` trong unit file nếu file unit được đọc rộng.
- Hạn chế quyền đọc EnvironmentFile; không dùng chung user account cho nhiều agent không liên quan.
- Không log environment hoặc cấu hình sau nội suy.
- Nếu secret store plugin hỗ trợ option cần thiết, ưu tiên tham chiếu trực tiếp thay vì biến môi trường chứa token lâu dài.

## 4. Secret store: tham chiếu thay cho giá trị bí mật

### 4.1. Cú pháp tham chiếu

Một secret store plugin được cấu hình với `id` duy nhất. Plugin khác tham chiếu secret bằng:

```text
@{<secret_store_id>:<secret_name>}
```

Ví dụ:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v2]]
  token = "@{host_keyring:influx_write_token}"
```

`secret_store_id` và `secret_name` chỉ dùng chữ cái, chữ số và dấu gạch dưới. Ví dụ `host_keyring` và `influx_write_token` hợp lệ; tên có dấu gạch ngang hoặc dấu cách không hợp lệ. Secret value được store cung cấp lúc runtime; không đặt token thật vào TOML.

**Không phải mọi option của mọi plugin đều hỗ trợ secret reference.** Chỉ dùng cú pháp `@{...}` nếu tài liệu plugin có phần **Secret store support** cho đúng option đó. Nếu option không được triển khai để nhận secret, Telegraf sẽ báo lỗi; không giả định mọi string option đều tự động hỗ trợ.

### 4.2. Option xác thực được hỗ trợ theo output InfluxDB

| Telegraf output | Phiên bản plugin | Option có hỗ trợ secret store được tài liệu hóa |
|---|---:|---|
| `outputs.influxdb` (InfluxDB 1.x) | Telegraf v0.1.1+ | `username`, `password` |
| `outputs.influxdb_v2` (InfluxDB 2.x/Cloud) | Telegraf v1.8.0+ | `token`, `http_headers` |
| `outputs.influxdb_v3` (InfluxDB 3 Core/Enterprise) | Telegraf v1.38.0+ | `token` |

Ví dụ cho InfluxDB OSS 1.x:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb]]
  urls = ["https://influx-v1.example.internal:8086"]
  database = "metrics_prod"
  username = "@{host_keyring:influx_username}"
  password = "@{host_keyring:influx_password}"
```

Ví dụ cho InfluxDB 2.x:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v2]]
  urls = ["https://influx-v2.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{host_keyring:influx_write_token}"
```

Ví dụ cho InfluxDB 3.x (cần Telegraf v1.38.0 trở lên):

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v3]]
  urls = ["https://influx-v3.example.internal"]
  database = "metrics_prod"
  token = "@{host_keyring:influx_write_token}"
```

Các ví dụ trên minh họa cách tham chiếu; secret thực tế phải được tạo trong keyring mà **account chạy Telegraf** có thể truy cập. Nếu InfluxDB yêu cầu TLS, cấu hình CA/TLS đúng; cất token an toàn không bảo vệ token khi gửi qua kết nối HTTP không mã hóa.

### 4.3. Secret store plugin và phiên bản tối thiểu

| Secret store | Phiên bản Telegraf tối thiểu | Nguồn secret / trường hợp dùng |
|---|---:|---|
| `secretstores.os` | v1.25.0 | Keyring OS: Windows Credential Manager, Linux kernel keyring, macOS Keychain |
| `secretstores.jose` | v1.25.0 | File secret được mã hóa bằng Javascript Object Signing and Encryption (JOSE) |
| `secretstores.oauth2` | v1.28.0 | Token OAuth2; chỉ hỗ trợ client credentials flow hai bên |
| `secretstores.systemd` | v1.29.0 | Credential do systemd cấp; cần systemd v250+ |
| `secretstores.docker` | v1.27.0 | Docker secrets mount trong container, mặc định dưới `/run/secrets` |
| `secretstores.http` | v1.27.0 | Lấy secret từ HTTP endpoint |
| `secretstores.vault` | v1.37.0 | HashiCorp Vault; token có sẵn hoặc AppRole |
| `secretstores.googlecloud` | v1.37.0 | Token-based Google Cloud credentials |

Plugin có thể không được build vào binary Telegraf tùy gói/phiên bản. Kiểm tra binary thực tế:

```bash
telegraf version
telegraf plugins secretstores
```

Không dựa vào phiên bản tài liệu hoặc một máy khác để kết luận agent đang chạy có plugin đó.

## 5. Chọn secret store theo môi trường

### 5.1. OS keyring: máy cá nhân hoặc máy chủ đơn

`secretstores.os` dùng kho thông tin xác thực gốc của hệ điều hành:

- Windows: Credential Manager.
- Linux: kernel keyring.
- macOS: Keychain.

Cấu hình Telegraf:

```toml
[[secretstores.os]]
  id = "host_keyring"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{host_keyring:influx_write_token}"
```

Có thể dùng lệnh `telegraf secrets` để quản lý secret trong store đã cấu hình:

```bash
telegraf --config /etc/telegraf/telegraf.conf secrets list
telegraf --config /etc/telegraf/telegraf.conf secrets set host_keyring influx_write_token REPLACE_WITH_LAB_TOKEN
```

`REPLACE_WITH_LAB_TOKEN` chỉ là giá trị giả để minh họa cú pháp. `secrets set` nhận secret value như một tham số; trong production không truyền token thật trực tiếp ở command line vì shell history, process arguments hoặc log của hệ thống triển khai có thể ghi lại. Dùng công cụ provisioning/keyring tương ứng hoặc quy trình nhập bí mật không lộ giá trị.

**Điểm dễ nhầm:** keyring gắn với account/identity. Nếu quản trị viên tạo secret trong keyring của user đăng nhập nhưng Telegraf chạy dưới account service riêng, agent có thể không đọc được. Tạo/cấp secret trong đúng phạm vi user/service identity. Trên Windows, Credential Manager của user desktop không tự động có sẵn cho Windows service chạy dưới `LocalSystem` hoặc account khác.

### 5.2. systemd credentials: agent chạy dưới Linux service

`secretstores.systemd` cho phép Telegraf đọc credential mà systemd cấp riêng cho service. Credential được lưu mã hóa trên host; khi chạy, systemd đưa file credential vào thư mục runtime của service qua `CREDENTIALS_DIRECTORY`. Telegraf đọc file này và cung cấp secret cho plugin qua `@{systemd:secret_name}`.

Yêu cầu phiên bản:

- Plugin `secretstores.systemd`: Telegraf v1.29.0+.
- systemd v250+.
- Cơ chế `ImportCredential=` trong unit mặc định cần systemd v254+; nếu không, cấu hình `LoadCredentialEncrypted=` trong service override theo tài liệu systemd/Telegraf.

Tạo credential mã hóa trên host (ví dụ token giả trong lab):

```bash
sudo systemd-creds setup
sudo install -d -m 0700 /etc/credstore.encrypted
systemd-ask-password -n | sudo systemd-creds encrypt - /etc/credstore.encrypted/telegraf.influx_token
```

`systemd-ask-password` yêu cầu nhập bí mật tương tác; không đưa token thật vào lệnh `echo`, command argument hoặc shell history. Bảo vệ thư mục credential mã hóa và backup key theo chính sách của host.

Một service drop-in có thể cấp credential bằng `LoadCredentialEncrypted`:

```ini
# /etc/systemd/system/telegraf.service.d/credentials.conf
[Service]
LoadCredentialEncrypted=telegraf.influx_token:/etc/credstore.encrypted/telegraf.influx_token
```

Tên credential `telegraf.influx_token` được plugin mặc định bỏ prefix `telegraf.` để tạo secret key `influx_token`. Nếu đổi prefix hoặc cấu hình plugin `prefix`, phải bảo đảm tên tham chiếu khớp.

Trong `telegraf.conf`:

```toml
[[secretstores.systemd]]
  id = "systemd"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{systemd:influx_token}"
```

Áp dụng và kiểm tra service:

```bash
sudo systemctl daemon-reload
sudo systemctl restart telegraf
sudo systemctl status telegraf
sudo journalctl -u telegraf --since "5 minutes ago"
```

Plugin systemd secret store **chỉ hoạt động khi Telegraf được khởi chạy như systemd service**; chạy `telegraf --test` từ terminal không tự nhận credential của service. Secret của plugin này là static trong vòng đời process; sau khi thay credential, restart service để nạp giá trị mới. Không dùng `telegraf secrets set` để tạo credential systemd; credential được quản lý bằng `systemd-creds`.

### 5.3. Docker secrets: agent chạy trong container

Với Telegraf v1.27.0+, `secretstores.docker` đọc secret do Docker runtime mount, thường dưới `/run/secrets`. Cấu hình agent:

```toml
[[secretstores.docker]]
  id = "docker_secrets"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{docker_secrets:influx_token}"
```

Container phải được runtime cấp secret tên `influx_token`; file được mount tương ứng thành `/run/secrets/influx_token`. Nếu secret do Docker Compose v2 cấp từ nguồn `file` hoặc `external`, plugin hỗ trợ `dynamic = true` để đọc thay đổi trong runtime:

```toml
[[secretstores.docker]]
  id = "docker_secrets"
  dynamic = true
```

Dynamic chỉ áp dụng cho secret do Compose v2 cấp từ `file` hoặc `external`, không phải mọi kiểu secret source. Không bật `dynamic=true` nếu secret không cần cập nhật khi agent đang chạy.

Ví dụ Compose tối giản:

```yaml
services:
  telegraf:
    image: telegraf:1.38
    volumes:
      - ./telegraf.conf:/etc/telegraf/telegraf.conf:ro
    secrets:
      - influx_token

secrets:
  influx_token:
    file: ./secrets/influx_token
```

File nguồn `./secrets/influx_token` phải được bảo vệ trên host và không commit vào repository. Secret mount không đồng nghĩa file nguồn trên máy host đã được mã hóa. Docker Swarm secrets và Compose local file-backed secrets có mô hình lưu trữ/vận hành khác nhau; kiểm tra bảo đảm của runtime thực tế, quyền đọc file và quyền truy cập container. Không dùng `environment:` cho token chỉ vì nó dễ khai báo; container metadata có thể làm giá trị env dễ bị quan sát hơn.

### 5.4. Vault: fleet nhiều máy và vòng đời credential tập trung

`secretstores.vault` (Telegraf v1.37.0+) lấy secret từ HashiCorp Vault API. Plugin hỗ trợ KV v1/v2, xác thực bằng token có sẵn hoặc AppRole. AppRole cho phép agent xác thực bằng Role ID và Secret ID, sau đó plugin quản lý vòng đời/renewal của token do AppRole cấp.

Ví dụ cấu hình đọc một secret path từ Vault KV v2 bằng token đã được cấp an toàn từ systemd secret store:

```toml
[[secretstores.systemd]]
  id = "systemd"

[[secretstores.vault]]
  id = "vault_prod"
  address = "https://vault.example.internal:8200"
  mount_path = "secret"
  secret_path = "telegraf/production"
  engine = "kv-v2"
  token = "@{systemd:vault_token}"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  organization = "platform"
  bucket = "metrics_prod"
  token = "@{vault_prod:influx_write_token}"
```

Credential `vault_token` là token bootstrap có quyền đọc đúng path trong Vault; không lưu token này trong TOML/Git. Tài liệu Vault secret store cũng hỗ trợ AppRole; khi chọn AppRole, cấp Role ID/Secret ID theo đúng cơ chế plugin/version, và plugin quản lý vòng đời token được cấp. Nếu dùng token có sẵn thay vì AppRole, trách nhiệm gia hạn token thuộc hệ thống cấp token đó.

Với Vault, cấp policy chỉ cho phép agent đọc đúng path cần thiết, không cấp quyền đọc toàn bộ KV mount. Dùng TLS, xác minh CA/server identity, theo dõi lỗi auth/renewal và có quy trình thu hồi AppRole Secret ID khi agent bị mất kiểm soát.

### 5.5. Các secret store khác

| Plugin | Dùng khi | Lưu ý |
|---|---|---|
| `secretstores.jose` | Secret lưu thành file mã hóa JOSE | Một password mở store; bảo vệ password và backup file mã hóa |
| `secretstores.oauth2` | Cần token OAuth2 client credentials | Chỉ hỗ trợ two-legged client credentials; client secret vẫn phải được cấp an toàn |
| `secretstores.http` | Có dịch vụ nội bộ cung cấp secret qua HTTP API | Bảo vệ endpoint, TLS và xác thực |
| `secretstores.googlecloud` | Cần token-based Google Cloud credentials | Dùng identity/permission phù hợp của workload |

Không cần đưa mọi credential vào một store nếu mô hình vận hành khác nhau. Có thể cấu hình nhiều store trong một Telegraf agent, nhưng đặt ID dễ hiểu, quyền từng store hẹp và tránh phụ thuộc vòng lặp giữa các store.

## 6. Kiểm tra tương thích trước khi triển khai

### 6.1. Option có hỗ trợ secret store không?

Trước khi thay một chuỗi trong TOML bằng `@{...}`, mở tài liệu đúng plugin và tìm phần **Secret store support**. Ví dụ:

- `outputs.influxdb`: hỗ trợ `username` và `password`.
- `outputs.influxdb_v2`: hỗ trợ `token` và `http_headers`.
- `outputs.influxdb_v3`: hỗ trợ `token`.
- `inputs.http`: tài liệu plugin liệt kê hỗ trợ `username` và `password`.

Không suy ra rằng `tls_key_pwd`, `cookie_auth_body`, `client_secret` hay option nhạy cảm khác tự động hỗ trợ secret reference. Kiểm tra từng option của plugin/version.

### 6.2. Xác minh binary thực tế

```bash
telegraf version
telegraf plugins secretstores
telegraf plugins outputs
```

Lệnh đầu xác nhận version agent; lệnh thứ hai cho biết secret store plugin có trong binary; lệnh thứ ba giúp xác nhận output plugin. Tài liệu online mới hơn không chứng minh một binary cũ đã có plugin hoặc option tương ứng.

Tên secret store và key phải khớp:

```toml
[[secretstores.os]]
  id = "prod_keyring"

[[outputs.influxdb_v2]]
  token = "@{prod_keyring:influx_write_token}"
```

Nếu cấu hình store có `id = "production"` nhưng output tham chiếu `@{prod_keyring:...}`, Telegraf không tìm được store. Nếu secret key chứa dấu gạch ngang hoặc dấu cách, hãy đổi thành tên chỉ có chữ/số/underscore và cập nhật reference.

## 7. Xoay vòng và thu hồi credential

### 7.1. Quy trình rotation an toàn

1. **Tạo credential mới** với cùng quyền tối thiểu và thời hạn phù hợp; chưa xóa credential cũ.
2. **Cấp credential mới vào secret store** hoặc environment của đúng agent/service account.
3. **Cập nhật reference** hoặc giá trị biến trong cấu hình triển khai; giữ secret name ổn định nếu store cho phép thay value dưới key cũ.
4. **Nạp lại agent** theo semantics của store. Nếu store static, restart Telegraf có kiểm soát; chỉ dùng dynamic reload khi plugin/store tài liệu hóa hỗ trợ.
5. **Kiểm tra output thực tế** bằng log không chứa secret, write/readback metric thử và ingest lag.
6. **Thu hồi credential cũ** sau khi xác nhận agent đã dùng credential mới và không còn consumer hợp lệ nào dùng credential cũ.
7. **Ghi audit:** ai đổi, thời điểm, agent/tenant bị ảnh hưởng, version, kết quả và kế hoạch rollback.

Không thu hồi token cũ ngay khi vừa sửa Vault/keyring; agent đang chạy có thể vẫn giữ secret cũ trong memory hoặc connection pool.

### 7.2. Dynamic và static secret

| Store | Cập nhật khi agent đang chạy? | Hành động an toàn |
|---|---|---|
| OS keyring | Mặc định đọc một lần lúc startup; `dynamic=true` cho phép đọc lại mỗi lần plugin truy cập | Nếu không bật dynamic, restart sau rotation |
| systemd credentials | Static trong vòng đời Telegraf process | Cập nhật credential được systemd cấp và restart service |
| Docker secrets | `dynamic=true` chỉ hỗ trợ Compose v2 secret từ `file`/`external` | Xác nhận file source được thay, sau đó kiểm tra plugin đã đọc value mới |
| Vault với AppRole | Plugin quản lý token lifecycle/renewal theo cơ chế AppRole | Theo dõi auth/renewal logs; thay Secret ID theo chính sách |
| JOSE encrypted files | Phụ thuộc cấu hình store và cơ chế đọc | Xác minh version/plugin có hỗ trợ dynamic; nếu không, restart |
| Environment variable | Giá trị gắn với process environment lúc khởi động | Cập nhật service/container environment và restart/recreate agent |

Không mặc định rằng SIGHUP/reload luôn nạp lại secret. Việc reload cấu hình và việc secret store đọc lại secret là hai hành vi khác nhau; kiểm tra tài liệu đúng plugin/version.

### 7.3. Khi credential bị lộ

Nếu token/password đã xuất hiện trong Git, log, issue hoặc chat:

- Thu hồi/rotate theo quy trình nhà cung cấp; xóa khỏi file hiện tại không xóa bản đã được sao chép.
- Kiểm tra audit log và phạm vi quyền của credential cũ; xác định database/bucket, agent và khoảng thời gian có thể bị truy cập.
- Tìm bản sao trong Git history, CI artifacts, backups và support bundles; làm sạch lịch sử theo quy trình repository, nhưng không trì hoãn việc revoke.
- Tạo credential mới có quyền nhỏ hơn, provision qua secret store và xác minh ingest.
- Ghi incident, nơi secret lộ và biện pháp phòng ngừa.

## 8. Kiểm chứng mà không tiết lộ secret

### 8.1. Phân biệt kiểm tra cấu hình và kiểm tra xác thực

`telegraf --test` hữu ích để parse cấu hình và lấy mẫu input, nhưng không chứng minh output đã ghi thành công. Khi cần xác minh credential tới InfluxDB, dùng một lần ghi có kiểm soát (`--once` hoặc service đang chạy) và kiểm tra kết quả ở đầu nhận. Với production, dùng metric thử có tên/nhãn riêng; tránh gửi dữ liệu giả vào measurement nghiệp vụ.

Không dùng `cat` để in file chứa credential, không dump environment của process và không xuất TOML sau khi đã nội suy secret. Log cần ghi:

- Agent/version, plugin, endpoint hostname (không gồm token/query secret), bucket/database và thời gian.
- Kết quả xác thực/ghi ở mức status hoặc error class.
- `source_id`, `agent_id`, batch/metric count và ingest lag.

Log **không** ghi password, bearer token, `Authorization` header, URL có credential trong userinfo hoặc body chứa secret.

### 8.2. Checklist xác minh secret store

1. Telegraf binary có secret store plugin cần dùng.
2. Secret store ID và secret name đúng cú pháp, tồn tại.
3. Service account/container có quyền truy cập store và credential.
4. Option plugin đích được tài liệu xác nhận hỗ trợ secret.
5. Kết nối secret manager/OS keyring/systemd/Docker hoạt động trước khi output cần dùng credential.
6. Token có đúng quyền ghi database/bucket và chưa hết hạn.
7. TLS CA/SAN/hostname được xác minh; không tắt kiểm tra certificate để “sửa nhanh” lỗi kết nối.
8. Agent ghi được metric thử và đầu nhận đọc lại được dữ liệu.

Với `secretstores.systemd`, kiểm tra qua service thực tế vì credential directory chỉ có trong môi trường process được systemd cấp. Không chạy lệnh Telegraf thủ công rồi kết luận secret bị mất nếu service context chưa được tái tạo.

### 8.3. Memory locking

Telegraf khóa các memory page chứa secret để giảm nguy cơ các page đó bị swap ra đĩa. Giới hạn locked memory phải đủ cho số secret đang dùng; Telegraf cảnh báo khi giới hạn quá thấp. Trên Linux, kiểm tra giới hạn `ulimit -l` của **service account** và cấu hình service manager nếu cần. Đây là biện pháp giảm rủi ro khi secret ở memory, không có nghĩa secret không thể bị đọc bởi process/identity có quyền đủ cao.

## 9. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Telegraf báo biến bắt buộc rỗng | Biến không được truyền vào environment của service | Kiểm tra EnvironmentFile/Pod/Compose của đúng process; dùng `${VAR:?message}` |
| TOML báo sai kiểu | Đặt nháy sai cho number/boolean | String đặt trong quote; number/boolean để unquoted |
| Không tìm thấy secret store | Sai ID, plugin chưa có trong binary hoặc tên key sai | `telegraf plugins secretstores`; so sánh ID/reference |
| `@{...}` không hợp lệ | Option plugin không hỗ trợ secret store | Kiểm tra mục Secret store support của đúng plugin/version |
| OS store đọc được khi chạy tay nhưng service lỗi | Keyring thuộc user khác với service account | Provision secret cho đúng account/service identity |
| systemd store không có credential | Chạy Telegraf thủ công; systemd version thấp; credential name/prefix sai | Chạy dưới service, kiểm tra v250+/v254+, CREDENTIALS_DIRECTORY và prefix |
| Docker store không tìm thấy secret | Secret không được mount trong container hoặc path sai | Xác minh `/run/secrets` trong container và service declaration |
| Vault authentication thất bại | Role/Secret ID/token sai, policy không cho đọc path hoặc TLS lỗi | Kiểm tra AppRole, KV mount/path, policy và CA; không log token |
| Rotation xong agent vẫn dùng token cũ | Store static hoặc process chưa restart | Kiểm tra dynamic semantics; restart/recreate theo quy trình |
| Agent chạy nhưng InfluxDB từ chối write | Token hết hạn/thiếu quyền, bucket/org sai hoặc endpoint sai | Xác minh scope và endpoint bằng credential mới; không chuyển sang admin token |
| Startup cảnh báo locked memory | memlock không đủ | Kiểm tra giới hạn service account và điều chỉnh theo số secret |

## 10. Bài tập và đáp án

### Bài 1 — Environment variable hay secret store?

Một Telegraf agent chạy trên Linux server đơn, chỉ có một token ghi InfluxDB. File cấu hình được quản lý bằng Git và systemd. Chọn hai cách cấp secret và nêu khác biệt chính.

**Đáp án gợi ý:** Có thể dùng EnvironmentFile với quyền đọc chặt, hoặc `secretstores.systemd` với systemd credentials (Telegraf v1.29+, systemd v250+; `ImportCredential` cần systemd v254+). EnvironmentFile dễ triển khai nhưng token là plaintext trong file và được nạp vào process environment. systemd credentials lưu mã hóa trên host và cấp vào service runtime; Telegraf tham chiếu qua `@{systemd:influx_token}`. Cả hai vẫn cần kiểm soát quyền service/host và rotation.

### Bài 2 — Sửa TOML để bắt buộc có token

Đoạn cấu hình:

```toml
[[outputs.influxdb_v2]]
  token = ${INFLUX_TOKEN:-demo-token}
  urls = ["${INFLUX_URL}"]
```

Hãy sửa để token là string và Telegraf dừng nếu token chưa được cấp.

**Đáp án:**

```toml
[[outputs.influxdb_v2]]
  token = "${INFLUX_TOKEN:?INFLUX_TOKEN is required}"
  urls = ["${INFLUX_URL:?INFLUX_URL is required}"]
```

Không dùng token mặc định cho production; biến token phải được cấp từ môi trường hoặc secret store.

### Bài 3 — Vì sao `@{store:key}` không chạy?

Agent dùng `outputs.influxdb_v2.token = "@{os_store:influx_token}"` nhưng Telegraf báo lỗi. Nêu ít nhất bốn kiểm tra.

**Đáp án:** Xác minh binary có `secretstores.os`; `[[secretstores.os]] id = "os_store"` có mặt; secret key `influx_token` tồn tại trong keyring đúng OS user; output plugin version hỗ trợ secret cho option `token`; Telegraf service chạy dưới đúng identity; key chỉ có chữ/số/underscore.

### Bài 4 — Rotation khi dùng systemd

Một service dùng `secretstores.systemd`. Bạn đã thay file credential mã hóa nhưng không restart Telegraf. Tại sao agent vẫn có thể dùng giá trị cũ?

**Đáp án:** systemd credentials được cấp cho process khi khởi chạy và secret store này là static trong vòng đời process. Cần cập nhật credential theo cơ chế systemd, restart service có kiểm soát, kiểm tra output thành công rồi mới revoke credential cũ.

### Bài 5 — Chọn plugin cho container

Telegraf chạy trong Docker container, token được runtime mount thành `/run/secrets/influx_token`. Cần cấu hình gì và version tối thiểu?

**Đáp án:**

```toml
[[secretstores.docker]]
  id = "docker_secrets"

[[outputs.influxdb_v2]]
  token = "@{docker_secrets:influx_token}"
```

`secretstores.docker` cần Telegraf v1.27.0+. Secret phải được Docker runtime mount đúng tên; kiểm tra option `token` được `outputs.influxdb_v2` hỗ trợ và file nguồn/volume trên host được bảo vệ.

### Bài 6 — Phát hiện đường rò rỉ

Một đội không commit `telegraf.conf` có token, nhưng dùng `environment: INFLUX_TOKEN=...` trong Compose. Người có quyền đọc container metadata có thể xem token. Đây có phải secret management đầy đủ không?

**Đáp án:** Không. Environment interpolation chỉ tách token khỏi TOML; container environment có thể xuất hiện trong inspect/metadata. Nên dùng Docker secrets và `secretstores.docker` hoặc secret manager phù hợp; đồng thời giới hạn quyền Docker daemon/host và bảo vệ file nguồn.

## 11. Ghi nhớ và tài liệu tham khảo

- **Environment variable** là cơ chế nội suy cấu hình, không tự là secret vault. Telegraf thay `${VAR}` trước khi parse TOML; dùng quote theo kiểu TOML và fail-fast cho credential bắt buộc.
- **Secret store** dùng `@{store_id:secret_name}` để plugin lấy giá trị runtime. Chỉ những option được tài liệu plugin đánh dấu hỗ trợ mới nhận cú pháp này.
- Chọn store theo môi trường: OS keyring cho host, systemd credentials cho service Linux, Docker secrets cho container, Vault cho fleet/quản lý tập trung.
- Kiểm tra phiên bản: OS/JOSE v1.25, Docker/HTTP v1.27, OAuth2 v1.28, systemd v1.29 + systemd v250+, Vault/GoogleCloud v1.37, output v3 v1.38.
- Xoay vòng cần cấp secret mới, nạp lại đúng process, xác minh write/readback rồi mới thu hồi secret cũ.
- Bảo vệ secret at rest, đường cấp vào process, quyền sử dụng, TLS, log và backup; không để admin token dùng chung cho mọi agent.

Tài liệu chính thức:

1. [Telegraf — Use environment variables in configurations](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — `${VAR}`, shell parameter expansion, quote theo kiểu TOML và nơi cấp biến cho service.
2. [Telegraf — Use secrets in configurations](https://docs.influxdata.com/telegraf/v1/configuration/secrets/) — cú pháp `@{store_id:secret_name}`, runtime resolution, option hỗ trợ và memory locking.
3. [Telegraf — Secret store plugins](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/) — danh sách store, version tối thiểu và nguồn credential.
4. [Telegraf — OS secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/os/) — Linux kernel keyring, Windows Credential Manager và macOS Keychain.
5. [Telegraf — systemd secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/systemd/) — systemd credentials, `CREDENTIALS_DIRECTORY`, `ImportCredential` và `LoadCredentialEncrypted`.
6. [Telegraf — Docker secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/docker/) — `/run/secrets`, Compose v2 và dynamic secrets.
7. [Telegraf — HashiCorp Vault secret store](https://docs.influxdata.com/telegraf/v1/secretstore-plugins/vault/) — KV v1/v2, token và AppRole.
8. [Telegraf — InfluxDB v1 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/) — secret support cho `username`/`password`.
9. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — secret support cho `token`/`http_headers`.
10. [Telegraf — InfluxDB v3 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — secret support cho `token`, yêu cầu Telegraf v1.38.0+.
11. [Telegraf — Run as a service](https://docs.influxdata.com/telegraf/v1/administer/run-as-service/) — systemd unit, `/etc/default/telegraf`, reload/restart service.
