# Phân biệt secrets của Compose với kho bí mật có mã hóa và luân chuyển tập trung

> **Chương:** Configs và secrets  
> **Module:** DEVOPS_DOCKER_COMPOSE — Khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; tạo stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một ứng dụng chạy bằng Docker Compose thường cần mật khẩu cơ sở dữ liệu, token gọi API, chứng chỉ hoặc thông tin xác thực với một dịch vụ nội bộ. Bạn có thể thấy cấu hình `secrets` trong `compose.yaml` và cho rằng bí mật đã được **mã hóa**, **lưu tập trung**, **tự luân chuyển** và **được thu hồi** khi không còn cần thiết. Kết luận đó không chính xác với việc chạy Compose thông thường bằng `docker compose up`.

**Compose secrets chủ yếu giải quyết bài toán cấp phát bí mật cho đúng service dưới dạng file khi container chạy.** Nó không tự biến file nguồn thành một kho mã hóa, không tự xây dựng chính sách truy cập đa người dùng, không tự tạo phiên bản credential hay tự cập nhật mật khẩu ở database. Một **kho bí mật tập trung** (centralized secrets manager) giải quyết các bài toán quản trị vòng đời và bảo vệ bí mật ở phạm vi rộng hơn, nhưng vẫn cần một **cơ chế phân phối** để ứng dụng đọc được giá trị tại runtime.

Bài học phân tách hai lớp này, tránh nhầm với Docker Swarm secrets và BuildKit build secrets, rồi minh họa cách phối hợp Compose với hệ thống quản lý bí mật trong development, CI và môi trường triển khai.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Giải thích vai trò của `secrets` cấp root và `services.<name>.secrets` trong mô hình Docker Compose.
2. Chỉ ra **Compose secrets làm gì và không làm gì** về bảo mật dữ liệu lúc lưu trữ, truyền tải, đọc và xóa.
3. So sánh Compose local secrets với **kho bí mật có mã hóa/điều khiển quyền truy cập tập trung**, và không đồng nhất chúng với **Docker Swarm secrets**.
4. Phân biệt **runtime secrets**, **BuildKit build secrets**, `configs` và biến môi trường `environment`.
5. Thiết kế phương thức lấy secret từ CI hoặc secret manager rồi cấp cho Compose, không nhúng credential vào image, Git hoặc log.
6. Hiểu một quy trình **rotation/revocation có kiểm soát**: cấp secret mới, đưa tới container, kiểm tra ứng dụng, thu hồi secret cũ và xử lý sự cố.
7. Chạy một bài lab dùng secret **giả**, kiểm chứng rằng chỉ service được khai báo mới có mount và việc sửa file nguồn không đồng nghĩa ứng dụng tự cập nhật credential.

**Yêu cầu:** Docker Engine hoặc Docker Desktop đang chạy, Docker Compose V2 hoạt động và có thể dùng Linux container `alpine:3.20`:

```bash
docker compose version
docker version
```

Bài lab không sử dụng credential thật, không gọi API bí mật và không yêu cầu một tài khoản cloud hay hệ quản lý secrets bên ngoài. Nếu image chưa có trong cache, lần đầu chạy có thể cần kết nối registry.

## 2. Ba câu hỏi khác nhau về một secret

Để đánh giá một giải pháp, tách ba câu hỏi:

1. **Bí mật được lưu và quản trị ở đâu?** Trong file plaintext trên máy phát triển, trong CI secret store, hay trong một dịch vụ được mã hóa, có chính sách truy cập và audit?
2. **Bí mật đến ứng dụng bằng cách nào?** Một file mount trong container, biến môi trường, sidecar/agent ghi file, hay SDK của ứng dụng lấy qua API?
3. **Bí mật được làm mới/thu hồi ra sao?** Ai phát hành phiên bản mới, container có cần recreate không, ứng dụng có hỗ trợ reload không, credential cũ bị vô hiệu lúc nào?

```text
Quản trị nguồn bí mật                      Phân phối                  Tiêu thụ

Local file plaintext -----+                +---------------------+    +-----------+
                         +-- Compose ---->| /run/secrets/...    |--->| Ứng dụng  |
CI secret store ----------+   (runtime)    | trong container     |    +-----------+
                          |                +---------------------+
                          |
Central secret manager ---+
  | Mã hóa at rest
  | Chính sách IAM/RBAC
  | Phiên bản / audit
  | Quy trình rotation
  +----> CI / agent / ứng dụng qua API
                         |
                         +--> có thể chuyển secret thành file để Compose cấp
                              hoặc ứng dụng đọc trực tiếp qua SDK
```

Một giải pháp có thể rất tốt ở **cấp phát** nhưng yếu ở **lưu trữ/quản trị**, hoặc ngược lại. Ví dụ, một central secret manager không tự bảo đảm ứng dụng dùng token mới nếu ứng dụng chỉ đọc credential một lần lúc khởi động; còn Compose mount một file vào đúng container không làm file nguồn trên host tự được mã hóa.

### Các thuật ngữ cần hiểu đúng

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Secret** | Thông tin cần bảo mật như password, API token, private key, client certificate |
| **Encryption at rest** | Mã hóa dữ liệu khi được lưu, thường đi kèm quản lý khóa, backup và kiểm soát truy cập |
| **Encryption in transit** | Bảo vệ dữ liệu khi đi qua kết nối mạng, ví dụ TLS giữa client và secret manager |
| **KMS/HSM** | Hệ thống quản lý/chứa khóa mã hóa; không đồng nghĩa bản thân nó là giao diện cấp secret cho ứng dụng |
| **Rotation** | Thay credential cũ bằng credential mới theo quy trình để giảm thời gian phơi lộ |
| **Revocation** | Thu hồi/vô hiệu hóa credential để không thể tiếp tục sử dụng |
| **Audit** | Ghi nhận ai/workload nào truy cập hoặc thay đổi secret vào thời điểm nào, theo chính sách |
| **Workload identity** | Danh tính của một service/job dùng để xin quyền truy cập bí mật mà không cần hard-code một mật khẩu dài hạn khác |

Một secret manager tốt thường **hỗ trợ** các tính năng này; khả năng cụ thể và mức độ an toàn vẫn phụ thuộc cấu hình, quyền được cấp và cách tích hợp.

## 3. Compose secrets thực chất làm gì?

### 3.1. Khai báo nguồn ở cấp root và quyền sử dụng ở service

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Hai đoạn `secrets` có chức năng **khác nhau**:

- **Top-level `secrets.db_password`** mô tả một nguồn secret mà Compose có thể lấy từ file `./secrets/db-password.txt` trên phía chạy Compose.
- **`services.api.secrets`** cho service `api` quyền nhận secret đó khi container chạy.
- Một service khác trong cùng project **không tự có mount `db_password`** nếu service đó không được cấp quyền qua danh sách `secrets` của riêng nó.
- Với Linux containers, file thường xuất hiện tại `/run/secrets/db_password`; ứng dụng cần được cấu hình để **đọc file này** thay vì mặc định mong đợi biến `DB_PASSWORD`.

Nếu chỉ khai báo top-level mà quên cấp cho service, ứng dụng sẽ không có file secret. Nếu cấp một tên secret cho service nhưng không có nguồn hợp lệ/không tồn tại, bước triển khai có thể lỗi.

### 3.2. Cấp secret từ environment của tiến trình Compose

Compose Specification cũng mô tả việc dùng một **environment variable làm nguồn secret**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - demo_token

secrets:
  demo_token:
    environment: "DEMO_SOURCE_TOKEN"
```

Ở đây `DEMO_SOURCE_TOKEN` là **tên** biến trong môi trường của tiến trình Compose, không phải nội dung token. Compose cần được cấp giá trị biến đó từ nguồn phù hợp; tính năng này phụ thuộc phiên bản/thực thi Compose được dùng. Việc dùng môi trường làm **nguồn** không biến environment thành một kho mã hóa: giá trị có thể vẫn tồn tại trong môi trường của shell hoặc CI job và phải được bảo vệ ở đó.

**Khuyến nghị:** Với CI, chỉ dùng nguồn được quản lý, giới hạn quyền và thời gian tồn tại; không in toàn bộ environment, không bật shell trace `set -x` quanh các bước xử lý credential.

### 3.3. Secret được mount theo service, không phải export toàn cục

Trên Docker Compose local, secret file thường được triển khai qua cơ chế file mount/read-only phù hợp với Engine và nền tảng. Đây là **ranh giới cấp phát cho container**, không phải cơ chế “mỗi app có một vault mã hóa riêng”.

Đừng đánh đồng:

- **Được cấp vào một container:** service có mount để đọc.
- **Chỉ process chính có thể đọc:** không được bảo đảm chỉ bằng tên `secrets`; còn phụ thuộc user, mode, namespace, quyền chạy `exec` và cấu hình của image.
- **Không ai trên host đọc được:** không đúng nếu người đó có quyền đọc file nguồn hoặc quyền điều khiển Docker daemon.
- **Dữ liệu đã được mã hóa at rest:** không do Compose local secrets tự cung cấp.

### 3.4. Đổi tên hoặc đổi đích mount

Compose hỗ trợ long syntax cho việc cấp secret:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - source: db_password
        target: database_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Trong Linux container, đường dẫn mặc định theo target sẽ tương ứng `/run/secrets/database_password`, thay vì tên nguồn `db_password`. Dùng cách này khi ứng dụng mong đợi một tên file cụ thể, nhưng phải xác minh hỗ trợ nền tảng.

Các thuộc tính `uid`, `gid`, `mode` có mặt trong long syntax của Compose Specification, nhưng với **file-sourced secrets trong triển khai Docker Compose local**, một số thuộc tính như `uid`/`gid`/`mode` có thể **không được thực thi đúng như kỳ vọng** do cách triển khai bằng bind mount. Đừng coi `mode: 0400` là một kiểm soát bảo mật đã được xác nhận trước khi kiểm tra quyền file mount thực tế.

## 4. Compose local secrets khác kho bí mật tập trung thế nào?

| Tiêu chí | Compose secrets qua `docker compose up` (local) | Kho bí mật tập trung được cấu hình đúng |
|---|---|---|
| Mục tiêu chính | Cấp một secret tới service đã khai báo qua file runtime | Quản lý, bảo vệ, cấp phát và kiểm soát vòng đời secret trên nhiều workload |
| Nguồn lưu trữ | File host hoặc biến môi trường nguồn (tùy cấu hình) | Dịch vụ/kho riêng, thường mã hóa dữ liệu at rest |
| **Mã hóa at rest** | **Không tự mã hóa** file secret nguồn | Thường có mã hóa và quản lý khóa/KMS theo thiết lập |
| **Bảo vệ truyền tải** | Phụ thuộc đường từ CLI/daemon tới container, không phải một giao thức secret-manager riêng | Thường cung cấp API qua TLS và cơ chế xác thực |
| **Phân quyền** | Chọn service nhận mount; thêm quyền ở host/daemon/container | Chính sách IAM/RBAC/role gắn với danh tính workload, theo secret/path/operation |
| **Audit** | Không phải log kiểm toán tập trung cho mỗi lần app đọc file mount | Thường có audit truy cập API, thay đổi phiên bản/chính sách và hoạt động quản trị |
| **Phiên bản** | File nguồn có thể bị thay bằng tay; không có version ledger tích hợp | Có thể lưu phiên bản, trạng thái active/previous, staging labels hoặc metadata |
| **Rotation** | **Không tự phát hành/cập nhật credential** ở dịch vụ đích | Có thể hỗ trợ lịch luân chuyển, workflow tự động và revoke |
| **Credential động / thời hạn sống** | Không tự tạo lease hoặc credential ngắn hạn | Một số manager hỗ trợ credential động, TTL và revoke khi hết hạn |
| **Ứng dụng dùng giá trị mới** | Cần quy trình cập nhật nguồn, mount và ứng dụng/recreate thích hợp | Vẫn cần cơ chế cập nhật client/agent và reload ứng dụng |
| **Phạm vi** | Thường theo một Compose project/host, phù hợp lab/dev | Có thể dùng nhiều môi trường, host và nhóm với chính sách trung tâm |
| **Rủi ro chính** | File nguồn lộ, Docker socket, config/log/backup, mount permissions | Chính sách rộng, identity bị chiếm, API/cache/log client, cấu hình khóa/backup sai |

**Không phải đánh giá “Compose không an toàn, secret manager luôn an toàn”.** Compose giải quyết đúng một phần bài toán cấp phát. Một kho tập trung được cấu hình sai hoặc ứng dụng log token vẫn có thể gây rò rỉ. Hệ thống tốt cần cả **nguồn tin cậy** lẫn **kênh cấp phát phù hợp**.

### 4.1. Các ví dụ về kho bí mật tập trung

Những hệ thống thường gặp gồm **HashiCorp Vault**, **AWS Secrets Manager**, **Azure Key Vault**, **Google Cloud Secret Manager** hoặc một secret store nội bộ. Tính năng khác nhau theo dịch vụ và cách thiết lập:

- Có hệ thống tập trung vào quản lý phiên bản secret tĩnh và rotation theo integration.
- Có hệ thống cấp credential động/thời hạn ngắn cho database hoặc PKI.
- Có hệ thống kết hợp KMS, policy, audit và workload identity.

Chỉ vì một dịch vụ có chữ “Secrets” trong tên không có nghĩa nó tự bảo đảm mọi mục tiêu: cần kiểm tra **at-rest encryption**, ai nắm khóa, chính sách truy cập, audit retention, lịch rotation, phương thức phân phối và cách xử lý sự cố.

## 5. Đừng nhầm Compose secrets với Docker Swarm secrets

Docker có những cơ chế cùng dùng từ `secret` nhưng không đồng nhất về cách triển khai.

| Bối cảnh | Cơ chế | Điều cần hiểu |
|---|---|---|
| **Docker Compose local** | `docker compose up`, service nhận secret từ file/env source | Không tự cung cấp hệ lưu trữ secret mã hóa, phân tán và rotation tập trung |
| **Docker Swarm services** | `docker secret`, `docker service`/`docker stack deploy` | Swarm quản lý secrets ở phạm vi cluster; có các cơ chế bảo vệ Raft và truyền tải riêng |
| **BuildKit build** | `build.secrets` + `RUN --mount=type=secret` | Secret chỉ dành cho bước **build image**, không tự xuất hiện lúc container chạy |

Với Swarm, Docker mô tả cơ chế mã hóa dữ liệu secret khi lưu trong Raft log và trao đổi được bảo vệ trong cụm; trên Linux service, secret được cấp cho task qua cơ chế runtime chuyên biệt. **Những đặc tính này không tự xuất hiện khi bạn chạy cùng cú pháp Compose bằng `docker compose up`.**

Swarm secrets cũng không mặc nhiên là một hệ thống rotation hoàn chỉnh cho database/API bên ngoài. Cần cập nhật service tới secret mới, thay credential ở đích, quản lý phiên bản và thu hồi. Không quảng bá “Swarm có mã hóa” thành “cứ viết `secrets:` trong YAML là file nguồn trên laptop được mã hóa”.

### 5.1. Trường `external: true` không tự tạo vault

Compose Specification cho phép một số tài nguyên secret được khai báo là external:

```yaml
secrets:
  existing_secret:
    external: true
```

Ý nghĩa chung là **secret được quản lý bên ngoài project**, Compose không sở hữu vòng đời tạo/xóa của nó. Nhưng mức hỗ trợ và cách tìm external secrets phụ thuộc nền tảng/thực thi. Không kỳ vọng lệnh `docker compose up` trên Docker Engine local tự kết nối vào Vault/AWS/Azure hoặc tự tạo một kho mã hóa chỉ vì thêm `external: true`. Phải xác minh backend và lệnh triển khai cụ thể trước khi sử dụng.

## 6. Phân biệt `configs`, runtime secrets và build secrets

### 6.1. `configs` dành cho cấu hình không nhạy cảm

Compose cung cấp `configs` để cấp **nội dung cấu hình** dạng file cho service. Đây là nơi phù hợp cho cấu hình app không chứa password/token:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    configs:
      - app_settings

configs:
  app_settings:
    file: ./config/app-settings.yaml
```

Với Linux container, config thường được mount tại `/app_settings` nếu không chỉ định target. `configs` **không phải kênh thay thế** để giấu secret: cấu hình nguồn có thể là file plaintext và có quyền đọc phù hợp với runtime. Không nhét mật khẩu vào `configs` chỉ vì nó trông giống cách khai báo secret.

### 6.2. Runtime secret và build-time secret là hai quyền khác nhau

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - registry_token
    secrets:
      - database_password

secrets:
  registry_token:
    file: ./secrets/registry-token.txt
  database_password:
    file: ./secrets/db-password.txt
```

Diễn giải:

- `build.secrets` cấp `registry_token` cho **quá trình xây dựng image** khi Dockerfile có lệnh `RUN --mount=type=secret,id=registry_token` tương ứng.
- `services.app.secrets` cấp `database_password` cho **container lúc chạy**.
- Không có cơ chế tự động sao chép build secret thành runtime secret, hay ngược lại.
- Không dùng `ARG` hoặc `ENV` trong Dockerfile để mang password/token: các giá trị có nguy cơ xuất hiện trong metadata, layer, log hoặc build provenance.

Với ứng dụng đa service, cách tách này giúp build image tái tạo được mà không nhúng credential, đồng thời runtime chỉ nhận loại secret đúng nhu cầu.

### 6.3. Vì sao `environment`/`env_file` thường kém phù hợp cho credential?

Ví dụ **không nên dùng cho secret thật**:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      DB_PASSWORD: "KHONG-DUNG-MAT-KHAU-THAT"
```

Biến môi trường có thể xuất hiện khi inspect container, qua process environment, công cụ debug hoặc log ứng dụng. `.env`/CLI `--env-file` dùng cho **nội suy Compose** cũng không phải secret store; các giá trị có thể bị ghi vào mô hình Compose qua interpolation nếu bạn đặt chúng vào `environment`.

Nếu ứng dụng hỗ trợ đọc file secret, ưu tiên đường dẫn `*_FILE` hoặc cấu hình `secret-file` (đúng giao diện của ứng dụng). Không tự giả định mọi image sẽ tự hiểu `DB_PASSWORD_FILE`: chỉ dùng khi tài liệu ứng dụng hỗ trợ hoặc bạn đã viết logic đọc file đó.

## 7. Ranh giới bảo mật của Compose local

### 7.1. File nguồn trên host vẫn là một điểm rủi ro

```text
Thư mục project:
  compose.yaml
  secrets/
    db-password.txt   <-- file nguồn có thể là plaintext trên host
          |
          v
docker compose up
          |
          v
Container api:
  /run/secrets/db_password  <-- mount được cấp cho service
```

Compose không tự mã hóa file `secrets/db-password.txt` trên host. Đường dẫn này có thể bị truy cập bởi user/backup/agent trên host có quyền, bị sao chép vào artifact hoặc bị commit nếu quy trình Git sai. Các hành động cần thiết:

- Đặt quyền đọc file nguồn ở phạm vi tối thiểu theo hệ điều hành và runner; tránh file world-readable khi không có lý do.
- Loại file khỏi Git, archive build context, gói hỗ trợ và artifact CI bằng `.gitignore`, `.dockerignore` và chính sách pipeline.
- Không đẩy file credential vào image bằng `COPY . .` hoặc lệnh build ghi lại giá trị.
- Không đặt tệp secrets trong thư mục host được share quá rộng với process/nhóm không cần thiết.
- Không dùng cùng credential có quyền quản trị cho mọi môi trường và service.

`.gitignore` không xóa bí mật đã có trong Git history; `.dockerignore` không ngăn người dùng host đọc file. Nếu bí mật thật đã lộ, cần **rotate/revoke** và xử lý các bản sao.

### 7.2. Docker daemon và người có quyền `exec`

Secret được mount vào container phải có cách để process ứng dụng đọc. Bất kỳ actor nào có quyền mạnh đối với Docker daemon hoặc quyền `exec`/inspect/quản lý container tương ứng có thể có khả năng đọc file bên trong container. Do đó:

- Bảo vệ Docker socket, remote API, CI runner và quyền truy cập host.
- Không đặt niềm tin tuyệt đối vào việc service khác không khai báo `secrets`; đó là giới hạn **cấp phát cấu hình**, không phải bức tường bảo vệ trước quản trị viên daemon bị chiếm.
- Không chạy lệnh `cat /run/secrets/...` hoặc `docker compose exec ... env` trong log/ticket công khai.
- Không bật shell tracing hay verbose request headers ở những lệnh sử dụng credential.

Mức độ đọc được mount còn phụ thuộc mode, user/UID/GID, hỗ trợ platform và cách Compose triển khai. Kiểm tra thực tế bằng phép thử tồn tại/quyền đọc mà **không in giá trị**.

### 7.3. Host OS, Docker Desktop và remote daemon

Khi dùng Docker Desktop, Linux container chạy qua môi trường Linux ảo hóa và cơ chế file sharing. Nguồn secret có thể nằm trên filesystem của macOS/Windows được chia sẻ sang Engine; đừng giả định mount đó mang các thuộc tính quyền y hệt Docker Engine chạy trực tiếp trên Linux.

Với Docker context trỏ tới một daemon từ xa, cần biết dữ liệu secret được chuyển hoặc được mount qua backend nào, kênh bảo vệ, quyền của daemon và vòng đời temporary file. Không đặt cược vào việc file ở laptop “tự có” trên server như một bind source thông thường. Khi dùng remote build/runtime, phải xác minh phiên bản và cách triển khai cụ thể.

### 7.4. Secret file ở runtime vẫn có thể bị ứng dụng làm rò

Việc dùng Compose secret **không ngăn được** code ứng dụng:

- In toàn bộ file secret vào log hoặc phản hồi HTTP.
- Sao chép secret vào cache, file report, dump, backup hoặc artifact khác.
- Chèn password vào URL truy cập database rồi ghi URL ra lỗi kết nối.
- Dùng một credential có quyền quá rộng hoặc không có thời hạn.

Những điều này đòi hỏi review ứng dụng, logging redaction, least privilege và quy trình incident response — không chỉ chỉnh Compose YAML.

## 8. Kho bí mật tập trung có thêm những lớp bảo vệ gì?

### 8.1. Mã hóa dữ liệu lúc lưu và quản lý khóa

Một secret manager phù hợp thường lưu nội dung bí mật ở dạng được **mã hóa at rest**, quản lý khóa qua KMS/HSM hoặc thiết kế tương ứng. Tùy nhà cung cấp, có thể dùng envelope encryption, khóa do nhà cung cấp quản lý hoặc khóa do tổ chức kiểm soát.

**Nhưng “được mã hóa at rest” không bảo vệ secret khi client đã nhận plaintext.** Ứng dụng phải có lúc giải mã/đọc credential để xác thực; trong khoảng thời gian đó, giá trị có thể tồn tại trong bộ nhớ, file cache hoặc network request. Bảo vệ key management và quyền đọc mới là một phần của hệ thống an toàn.

### 8.2. Danh tính workload và phạm vi quyền

Thay vì phát một token tĩnh có quyền đọc toàn bộ secrets cho mọi CI job, tổ chức có thể:

1. Xác thực workload bằng cơ chế được chấp thuận (chẳng hạn identity của runtime, OIDC federation hoặc agent đã đăng nhập).
2. Áp policy chỉ cho phép workload đọc những secret cần thiết của **đúng môi trường**.
3. Giới hạn hành động: đọc secret khác với tạo, sửa, rotate hoặc revoke.
4. Ghi audit sự kiện truy cập API và quản lý khóa/quyền.

Audit của manager thường ghi **lần truy xuất qua API**, chứ không nhất thiết thấy mọi lần một process đọc **bản sao plaintext đã được mount** trong container. Không thổi phồng khả năng giám sát: ứng dụng đọc lại file local sau một lần fetch có thể không tạo thêm audit event ở manager.

### 8.3. Phiên bản và rollback

Một central manager có thể lưu version metadata, trạng thái current/previous hoặc nhãn triển khai. Điều này hỗ trợ kiểm soát thay đổi và rollback theo chính sách. Tuy nhiên, rollback **không phải luôn chỉ cần chọn lại bản secret cũ**: một password database đã bị thay/thu hồi ở backend có thể không còn hợp lệ dù manager vẫn lưu phiên bản trước.

### 8.4. Rotation, credential ngắn hạn và thu hồi

Một số manager hỗ trợ tạo credential động gắn với lease/TTL, hoặc điều phối rotation của secret tĩnh với database/API. Dù vậy, để hoàn tất rotation cần giải quyết **cả hai phía**:

```text
Manager tạo phiên bản mới
       |
       +-- Backend xác thực (DB/API) chấp nhận credential mới
       |
       +-- Agent/CI/app nhận credential mới
       |
       +-- Ứng dụng reload/reconnect thành công
       |
       +-- Backend thu hồi credential cũ đúng thời điểm
       |
       +-- Manager/audit xác nhận vòng đời đã hoàn tất
```

Nếu ứng dụng không có khả năng reload, bạn có thể cần recreate container hoặc deploy từng instance theo thứ tự. Không giả định manager có thể tự sửa mọi file đã mount hoặc buộc một process đang chạy đổi kết nối hiện tại.

## 9. Kiến trúc phối hợp Compose và secret manager

Compose vẫn có thể là công cụ tổ chức stack development hoặc integration test, còn secret manager là **nguồn sự thật (source of truth)**. Có ba mẫu tích hợp phổ biến:

### 9.1. Mẫu A — CI/launcher lấy secret rồi tạo file tạm

```text
CI runner có workload identity
       |
       | TLS + auth với secret manager
       v
Nhận secret trong phạm vi job
       |
       | Ghi vào file tạm với quyền hạn chế
       v
docker compose --env-file (đường dẫn file không chứa giá trị bí mật)
       |
       | Compose secrets.file trỏ tới secret file tạm
       v
Service app nhận /run/secrets/api_token
       |
       +-- Kết thúc job: dọn file và credential tạm phù hợp
```

Ví dụ mô hình Compose chỉ nhận **đường dẫn**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - api_token

secrets:
  api_token:
    file: "${API_TOKEN_FILE:?Phải cấp đường dẫn tới file secret an toàn}"
```

Trong CI, hệ thống được phép sẽ đặt `API_TOKEN_FILE` thành đường dẫn file tạm đã nhận từ secret manager. **Giá trị env chỉ là path**, không chứa token; bản thân đường dẫn cũng có thể nhạy cảm tùy hệ thống và không nên log không cần thiết.

Quy trình chạy thường cần:

- Dùng **workload identity** hoặc credential có vòng đời ngắn để gọi secret manager; không nhúng master token trong repository.
- Tạo file nguồn với quyền tối thiểu; tránh để file nằm trong build context, artifact hoặc log.
- Chỉ cho service cần thiết đọc secret; không mount cùng token cho mọi container.
- Xử lý xóa file tạm, cleanup job, revoke lease theo chính sách; nhớ rằng **xóa file nguồn sau khi mount** có thể có hành vi khác nhau theo loại mount và cơ chế quản lý, nên cần thiết kế vòng đời file cẩn thận.
- Nếu daemon/CLI nằm ở các host khác nhau, kiểm tra cách dữ liệu được chuyển và cấp vào runtime.

Đây là một **mẫu kiến trúc**, không phải lời khẳng định rằng một tùy chọn `secrets` của Compose tự gọi API của manager.

### 9.2. Mẫu B — Agent/sidecar đồng bộ secret vào file

Một agent có thể xác thực với manager rồi ghi file trong một volume hoặc đường dẫn chia sẻ cho app. Ứng dụng đọc từ file đó theo logic của mình; khi agent đổi nội dung, ứng dụng phải có cơ chế **reload** hoặc khởi động lại có kiểm soát.

Với Compose local, nếu dùng cơ chế này, cần thiết kế:

- Agent chỉ có quyền đọc đúng secret; app chỉ cần đọc file, không cần quyền admin của manager.
- Shared mount được giới hạn và có quyền đọc/ghi thích hợp; tránh world-readable file.
- Cách ghi file mới **atomically** (phù hợp filesystem), cách app nhận tín hiệu reload và những tình huống bind mount vào **một file cụ thể** có thể giữ reference tới inode cũ sau thao tác replace/rename.
- Khi agent ngừng hoạt động, app nên tiếp tục dùng credential cũ trong bao lâu, lúc nào fail closed và báo cảnh báo.

Nếu dùng Compose `secrets.file` trỏ tới một source file được đổi theo kiểu rename, **không nên giả định** container luôn nhìn thấy nội dung mới ngay lập tức. Cơ chế mount của local Compose có thể khiến mount bám vào file/inode trước đó. Với rotation yêu cầu tin cậy, thiết kế việc **recreate container** hoặc cấp lại secret thông qua một cơ chế có hợp đồng reload rõ ràng.

### 9.3. Mẫu C — Ứng dụng đọc trực tiếp manager qua SDK/API

Ứng dụng có thể tự xác thực bằng workload identity và gọi API manager để lấy secret đúng lúc, thay vì Compose mount file. Ưu điểm: giảm bước tạo file trên host và có thể nhận phiên bản mới theo cơ chế client. Nhưng có thêm yêu cầu:

- Chống gọi API quá nhiều bằng cache/TTL hợp lý, đồng thời có chiến lược refresh khi version thay đổi.
- Xử lý manager unavailable, rate limit, retry, startup order và behavior khi secret hết hạn.
- Giữ credential trong bộ nhớ an toàn nhất có thể; không log response hoặc exception chứa giá trị.
- Đảm bảo không đưa token bootstrap dài hạn mới vào image/`environment` để giải quyết việc đọc manager.

Không có cách nào tự động tốt nhất cho mọi trường hợp. Với CI ngắn hạn, mẫu A thường đơn giản; với service sống lâu cần refresh tự động, mẫu B/C có thể phù hợp hơn nếu ứng dụng và hạ tầng được thiết kế để hỗ trợ.

## 10. Rotation không chỉ là sửa một file

Giả sử API đọc password PostgreSQL từ `/run/secrets/db_password` và kết nối tới service `database`. Bạn thay file nguồn từ phiên bản A sang B. Những việc **chưa được bảo đảm** là:

- PostgreSQL đã chấp nhận password B.
- Compose local đã mount nội dung B vào container hiện hành.
- API đã đọc lại file B; nhiều ứng dụng đọc config một lần lúc startup.
- Các connection pool đang mở đã kết nối lại hoặc hỗ trợ credential B.
- Credential A đã bị thu hồi, không còn khả năng truy cập.

### 10.1. Runbook mẫu cho một rotation có kiểm soát

1. **Chuẩn bị và phân loại:** Xác định secret nào, consumer nào, môi trường nào, service/DB/API nào và quyền của credential. Không dùng tên chung như `prod_password` cho nhiều backend khác nhau.
2. **Kiểm tra khả năng chuyển tiếp:** Backend hỗ trợ **hai credential đồng thời** (dual credentials) hay chỉ hỗ trợ một? Nếu chỉ một, tính toán khoảng gián đoạn/maintenance phù hợp.
3. **Phát hành credential mới:** Tạo phiên bản B bằng manager hoặc quy trình được phê duyệt; cấp quyền tối thiểu, ghi metadata/audit. Không ghi giá trị B vào Git, ticket hoặc log.
4. **Cập nhật phía xác thực:** Tạo user/key mới hoặc cấu hình backend chấp nhận B trước khi cắt A, nếu hệ thống hỗ trợ.
5. **Cấp B cho consumer:** Đồng bộ nguồn secret file/agent hoặc đổi version được ứng dụng lấy, rồi **recreate/reload** ứng dụng khi cần. Nếu dùng Compose file-sourced secret, không dựa vào việc chỉ sửa file mà process tự nhận.
6. **Kiểm tra chức năng:** Chạy một phép thử xác thực/đọc dữ liệu thật nhưng **chỉ in trạng thái pass/fail**, không in token. Kiểm tra healthcheck và log đã được redaction.
7. **Cắt A theo thứ tự an toàn:** Khi tất cả consumer đã chuyển và có kế hoạch rollback, revoke/disable A ở backend. Không kéo dài thời gian đồng tồn tại quá mức cần thiết.
8. **Dọn và hậu kiểm:** Dọn file tạm, kiểm tra CI artifacts/backups/log; xác nhận version đang dùng và audit. Theo dõi lỗi auth sau rotation.

### 10.2. Rotation và rollback có thể xung đột

Nếu revoke A ngay sau khi tạo B nhưng app vẫn đang dùng A, outage có thể xảy ra. Nếu giữ A quá lâu, bề mặt tấn công tăng. Quy trình tốt tìm điểm cân bằng bằng rollout theo thứ tự, healthcheck có ý nghĩa và khoảng chồng lấn credential ngắn nhất đáp ứng an toàn.

**Không in nội dung secret để “xác minh rotation”.** Một bài test đăng nhập bằng credential B hoặc một câu lệnh kiểm tra tài nguyên cụ thể có exit status là hữu ích hơn; log chỉ nên chứa kết quả và định danh phiên bản không nhạy cảm.

### 10.3. Phân biệt rotation định kỳ và xử lý lộ secret

Rotation theo lịch có thể dùng chu kỳ chuyển tiếp bình thường. Nếu có dấu hiệu credential đã lộ qua Git, image, `docker inspect`, CI log hoặc hệ thống giám sát, xem đây là **sự cố bảo mật**: có thể cần revoke khẩn cấp, điều tra truy cập bất thường, đóng các phiên đang hoạt động và xử lý bản sao trong backup/cache. Đừng coi việc xóa một dòng YAML là đủ.

## 11. Bài lab: Compose secrets là file mount được cấp theo service

Bài thực hành này **không thử mã hóa ở central manager** — đó không phải tính năng của Compose local. Ta chỉ kiểm chứng giới hạn thật sự của Compose: khai báo nguồn, cấp quyền cho service cụ thể, đường dẫn mount và hành vi khi cập nhật file nguồn.

Tất cả giá trị là **giả lập**, không sử dụng password/token thật.

### 11.1. Tạo thư mục bài lab

```text
compose-secret-boundary-lab/
  compose.yaml
  .gitignore
  secrets/
    demo-token.txt
```

Trên Linux/macOS/WSL Bash:

```bash
mkdir -p compose-secret-boundary-lab/secrets
cd compose-secret-boundary-lab
printf 'training-only-v1\n' > secrets/demo-token.txt
```

Trong PowerShell, tạo thư mục tương đương bằng `New-Item -ItemType Directory -Force`, rồi dùng `Set-Content -Path secrets/demo-token.txt -Value 'training-only-v1'`. Không làm thí nghiệm trên file chứa credential production.

Tệp `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
```

`.gitignore` tránh commit ngoài ý muốn đối với file chưa track; nó không thu hồi file đã commit trước đó. Trong project có Dockerfile với `build.context: .`, cũng phải dùng `.dockerignore` phù hợp để loại secrets khỏi build context.

### 11.2. Tạo `compose.yaml`

```yaml
name: compose-secret-boundary-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "lab"
      DEMO_TOKEN_FILE: "/run/secrets/demo_token"
    secrets:
      - demo_token
    healthcheck:
      test: ["CMD-SHELL", "test -r /run/secrets/demo_token && test -s /run/secrets/demo_token"]
      interval: 10s
      timeout: 3s
      retries: 3

  observer:
    image: alpine:3.20
    command: ["sleep", "3600"]
    # Không được cấp demo_token.

secrets:
  demo_token:
    file: ./secrets/demo-token.txt
```

Giải thích:

- Top-level `secrets.demo_token.file` chỉ nguồn file **bên ngoài image**.
- `app.secrets` cho phép service `app` nhận mount.
- `observer` cùng project nhưng không có `secrets`, nên không được Compose cấp mount đó.
- `DEMO_TOKEN_FILE` chỉ là **đường dẫn công khai tới file**, không phải giá trị secret. Ứng dụng chỉ biết sử dụng đường dẫn này nếu code hỗ trợ.
- Healthcheck kiểm tra file đọc được và không rỗng; nó **không xác minh token hợp lệ** với một API bất kỳ.
- `sleep 3600` giữ container chạy để kiểm tra; sau khoảng một giờ process có thể thoát, cần khởi động lại lab nếu thực hành lâu.

### 11.3. Khởi động và kiểm tra cấu hình

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

`docker compose config --quiet` có ích để kiểm tra mô hình nhưng **không phải công cụ chứng minh mọi secret được bảo vệ**. Với Compose dự án thật, các lệnh `config`/`config --environment` có thể phơi lộ các giá trị vô tình được truyền qua biến nội suy. Không dán nguyên output khi có credential thật.

### 11.4. Kiểm tra mount mà không đọc nội dung

```bash
docker compose exec -T app sh -c '
  if [ ! -e /run/secrets/demo_token ]; then
    echo "app: missing"
  elif [ ! -r /run/secrets/demo_token ]; then
    echo "app: not-readable"
  elif [ ! -s /run/secrets/demo_token ]; then
    echo "app: empty"
  else
    echo "app: present-readable-nonempty"
  fi
'
```

Kỳ vọng `app: present-readable-nonempty`. Thử service `observer`:

```bash
docker compose exec -T observer sh -c '
  if [ -e /run/secrets/demo_token ]; then
    echo "observer: unexpected-secret-mount"
  else
    echo "observer: secret-not-mounted"
  fi
'
```

Kỳ vọng `observer: secret-not-mounted`. Hai phép thử chỉ xem **trạng thái**, không `cat` file, không in token, không đọc `docker inspect` toàn bộ config environment.

**Giới hạn diễn giải:** Kết quả cho thấy Compose **không cấp trực tiếp mount** cho `observer`. Nó **không chứng minh** một actor có quyền điều khiển Docker daemon hay quyền truy cập file trên host không thể lấy secret bằng cách khác.

### 11.5. Quan sát vòng đời thay đổi file nguồn

Với dữ liệu demo, bạn có thể thay file `secrets/demo-token.txt` thành chuỗi giả `training-only-v2` bằng công cụ soạn thảo hoặc:

```bash
printf 'training-only-v2\n' > secrets/demo-token.txt
```

Sau khi thay file, không kết luận app đã dùng bản mới chỉ vì host file có nội dung mới. File mount vào container có thể có hành vi khác tùy cách sửa file (ghi tại chỗ, thay file bằng rename), runtime và Docker Compose version; ứng dụng cũng có thể giữ một bản copy trong bộ nhớ.

Để thử một chu kỳ tạo lại container với nguồn hiện tại:

```bash
docker compose up -d --force-recreate app
docker compose exec -T app sh -c 'test -r /run/secrets/demo_token && test -s /run/secrets/demo_token && echo "mounted-after-recreate"'
```

Kỳ vọng `mounted-after-recreate`. Đây mới chỉ chứng minh **file mount mới tồn tại và đọc được**; để xác minh **rotation credential thật**, phải dùng phép thử xác thực của ứng dụng với backend, theo quy trình bảo mật và không in giá trị.

Trong production, không dùng `--force-recreate` bừa bãi: nó có thể làm gián đoạn request/worker và cần điều phối dependency/healthcheck/dữ liệu.

### 11.6. Dọn dẹp lab

```bash
docker compose down
```

`down` xóa container và network của project; nó **không nhất thiết xóa file nguồn** `secrets/demo-token.txt` trên host. Bạn có thể xóa thủ công thư mục bài lab **sau khi xác nhận** không có dữ liệu thật hoặc project khác cần dùng. Không suy ra rằng xóa container đồng nghĩa mọi bản sao của secret ngoài host/log/backup đều biến mất.

## 12. Tình huống triển khai điển hình

### 12.1. Development cá nhân

Một tệp nguồn giả hoặc token development có phạm vi quyền thấp, được giữ ngoài Git và không đưa vào build context, có thể là lựa chọn đơn giản. Compose file mount giúp tránh nhúng giá trị trực tiếp vào YAML/biến environment.

Nếu dùng credential thật (dù là development), vẫn cần bảo vệ file nguồn và rotate khi lộ. Không chia sẻ chung mật khẩu production cho toàn nhóm chỉ để tiện `docker compose up`.

### 12.2. CI chạy integration tests

CI cần token để tạo dữ liệu test hoặc kết nối một dịch vụ phụ thuộc. Quy trình thường tốt hơn là runner xác thực vào secret manager bằng identity giới hạn, lấy credential cho đúng job, tạo file tạm (nếu ứng dụng chỉ đọc file), chạy Compose, rồi dọn/revoke theo vòng đời job.

Tránh đưa secret vào job output qua:

- `echo "TOKEN=..."`, `env` hoặc `printenv` trên toàn bộ environment.
- `docker compose config` với biến nội suy bí mật rồi upload artifact/log.
- Log HTTP debug chứa `Authorization` header, URL có credential hoặc response body nhạy cảm.
- Volume/bind mount rộng chia sẻ file credential cho service không cần.

Khi có nhiều CI job cùng một Docker Engine, đặt project name riêng, giới hạn host paths và quyền Docker daemon. Cấu hình secrets không tự giải quyết xung đột port, volume hay quyền giữa jobs.

### 12.3. Production hoặc môi trường nhiều nhóm

Nếu yêu cầu bắt buộc có **encryption at rest, policy IAM/RBAC, audit, rotation định kỳ, revoke khẩn cấp và version tracking**, Compose local secrets **không thay thế** central manager. Có thể vẫn dùng Compose để chạy stack nhưng nguồn credential và quy trình phân phối nên tích hợp một hệ thống quản lý phù hợp.

Nếu chạy Kubernetes, Swarm hoặc nền tảng quản lý container khác, cơ chế secret của orchestrator có thể khác với Compose local; phải đối chiếu mức hỗ trợ mã hóa, quản trị khóa, quyền và rotation của chính nền tảng đó. Đừng suy từ tên trường `secrets` của YAML rằng tất cả orchestrator có cùng bảo đảm.

## 13. Những lầm tưởng cần sửa

| Phát biểu | Vì sao sai hoặc chưa đủ? | Hướng đúng |
|---|---|---|
| “Dùng `secrets:` là file trên host đã được mã hóa.” | Compose local không tự mã hóa file nguồn | Mã hóa at rest ở host/manager và kiểm soát file/daemon riêng |
| “`docker compose up` dùng luôn cơ chế secrets mã hóa của Swarm.” | Hai mode triển khai khác nhau | Xác nhận Docker Engine/Swarm/Compose command và tài liệu từng mode |
| “Bí mật không còn trong `environment` thì không thể bị đọc.” | Process có thể đọc file mount; actor có quyền daemon/host cũng có đường truy cập | Least privilege, Docker socket protection, permission, application security |
| “Manager tự rotate nên ứng dụng sẽ ngay lập tức dùng mật khẩu mới.” | Cần update consumer, reload/reconnect và backend cùng chấp nhận phiên bản mới | Runbook rotation end-to-end, functional health checks |
| “Chỉ đổi file trên host là container đã đổi secret.” | Bind file có thể giữ reference cũ; app có thể cache | Kiểm chứng file mount mới và quá trình reload/recreate |
| “Một lần đọc file ở container sẽ xuất hiện trong audit manager.” | Audit manager thường thấy API calls, không thấy mọi local file read | Kết hợp audit manager với telemetry ứng dụng/host phù hợp |
| “`external: true` tự kết nối tới cloud vault.” | Cần backend/integration thật; không do một khóa YAML thực hiện | Cấu hình nguồn/external provider theo nền tảng |
| “Mount secret vào API cũng tự mount vào worker.” | Grants theo từng service | Cấp `secrets` riêng với nguyên tắc tối thiểu |
| “Thêm `mode: 0400` chắc chắn khóa secret cho user khác.” | Local file-sourced secrets có giới hạn về thực thi uid/gid/mode | Kiểm tra quyền thực tế và host/daemon controls |
| “Bí mật có trong Compose file nên Docker build cần tự đọc được.” | Runtime secrets khác build secrets | Dùng `build.secrets`/BuildKit cho build và `services.secrets` cho runtime |
| “Xóa file khỏi Git rồi secret cũ an toàn.” | Git history, clone, backup và logs có thể còn bản sao | Rotate/revoke và xử lý sự cố lộ credential |
| “Healthcheck pass chứng minh mật khẩu đúng.” | `test -s` chỉ chứng minh file không rỗng | Functional check có xác thực thật, không in secret |

## 14. Quy trình chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra an toàn |
|---|---|---|
| `/run/secrets/db_password` không tồn tại | Service chưa được cấp secret, sai `target` hoặc Compose source lỗi | Kiểm tra `services.<name>.secrets`, source file và trạng thái container |
| Secret có file nhưng app báo thiếu `DB_PASSWORD` | App mong đợi env var, Compose cấp file | Cấu hình app dùng `*_FILE` hoặc logic đọc file chính xác |
| `permission denied` khi đọc file | User/permission/mode/mount khác kỳ vọng | Thử `test -r` dưới đúng user app, kiểm tra host source và giới hạn nền tảng |
| Container cũ dùng credential lỗi thời | Source đã thay nhưng app không reload hoặc mount file chưa cập nhật | Recreate/reload có kiểm soát, functional authentication test |
| Rotation làm app mất kết nối | Backend revoke credential cũ trước khi consumer chuyển | Dùng kế hoạch overlap/rollout/rollback hoặc maintenance phù hợp |
| Secret vô tình có trong image | `COPY . .`, `ARG`, `ENV` hoặc build context chứa credential | Sửa build, dùng BuildKit secret mount, rotate credential đã lộ |
| CI logs có token | Dump env, command tracing hoặc log HTTP | Dừng ghi log, redaction, revoke/rotate và đánh giá phạm vi lộ |
| `external: true` báo không tìm thấy/không hỗ trợ | Backend không có resource hoặc implementation local không hỗ trợ | Kiểm tra mode triển khai và cấu hình external secret backend |
| Kiểm toán thiếu các lần đọc file | App chỉ đọc file local, manager chỉ ghi nhận API fetch | Hiểu ranh giới audit; bổ sung telemetry thích hợp nếu cần |
| Container `observer` không có mount nhưng người có quyền root host đọc được file | Compose grant không thay thế kiểm soát host/daemon | Giảm quyền và bảo vệ file nguồn/Docker API |
| Dev chạy được, Desktop/remote CI lỗi | File source không được chia sẻ/daemon không truy cập được, OS khác | Xác định vị trí file nguồn và cách mount trên nền tảng thực |
| Secret manager tạm thời unavailable | Client/agent phụ thuộc API, cache/lease hết hạn | Chiến lược retry/cache/renewal và fail-safe rõ ràng |

### Sơ đồ chẩn đoán

```text
Ứng dụng không xác thực được?
  |
  +-- File secret có được cấp cho đúng service không?
  |      |
  |      +-- Không --> kiểm tra top-level secrets / service grants / target
  |      |
  |      +-- Có --> app có đọc file đúng path & permission không?
  |                    |
  |                    +-- Không --> sửa ứng dụng, user, mount
  |                    |
  |                    +-- Có --> credential còn hiệu lực ở backend không?
  |                                 |
  |                                 +-- Không --> kiểm tra version/rotation/revoke
  |                                 |
  |                                 +-- Có --> kiểm tra endpoint, policy, TLS,
  |                                              lỗi application logic
  |
  +-- Không giải quyết bằng cách in/copy giá trị secret vào log
```

## 15. Checklist bảo mật và vận hành

- [ ] Tôi phân biệt **nơi lưu bí mật** (host file, manager) với **kênh cấp phát** (Compose mount, agent, API).
- [ ] Tôi hiểu `docker compose up` local **không tự tạo kho secrets mã hóa tập trung** và không đồng nhất nó với Swarm.
- [ ] Secret nguồn được giữ ngoài Git, build context, image, public CI artifacts và log; file host có quyền đọc tối thiểu.
- [ ] Mỗi service chỉ được cấp những secrets thực sự cần, không dùng một token có quyền quá rộng cho toàn stack.
- [ ] Ứng dụng đã biết đọc đúng secret file/target; tôi không suy rằng Compose tự tạo biến `DB_PASSWORD`.
- [ ] Tôi phân biệt `configs`, runtime `services.secrets` và `build.secrets`.
- [ ] Tôi không tin tuyệt đối vào `uid`/`gid`/`mode` khi chưa kiểm tra thực tế trên local Compose.
- [ ] Tôi biết actor có quyền Docker daemon/host có thể vượt qua giới hạn cấp phát theo service.
- [ ] Nếu có yêu cầu mã hóa, audit, phiên bản và rotation, tôi đã chọn/configure manager cùng identity và policy phù hợp.
- [ ] Tôi xác định kênh cấp secret từ manager tới app: CI-file, agent/sidecar hay SDK/API.
- [ ] Tôi có runbook cập nhật consumer, kiểm tra backend, rollback/overlap nếu phù hợp và revoke credential cũ.
- [ ] Khi file nguồn thay đổi, tôi đã kiểm tra hành vi mount, cache của app và nhu cầu recreate/reload.
- [ ] Healthcheck/monitoring chỉ trả trạng thái cần thiết, không in credential; audit logs không phải nơi chứa plaintext.
- [ ] Tôi có phương án xử lý lộ credential: revoke/rotate, xác định bản sao, kiểm tra truy cập và hậu kiểm.
- [ ] CI và production dùng các credential khác nhau; có kiểm soát quyền, backup, retention và cleanup.

**Câu hỏi tự kiểm tra**

1. Vì sao khai báo `secrets:` trong `compose.yaml` rồi chạy `docker compose up` chưa đủ để kết luận secret đã được mã hóa trên host?
2. Top-level `secrets` và `services.api.secrets` có nhiệm vụ khác nhau ra sao?
3. Vì sao service `observer` cùng project vẫn có thể không nhìn thấy secret mà `app` đã được cấp?
4. Điểm khác biệt quan trọng giữa Compose local secrets và Docker Swarm secrets là gì?
5. `build.secrets` và `services.app.secrets` được cấp ở những thời điểm nào?
6. Kho bí mật có versioning/rotation tự động có bảo đảm app đang chạy sẽ dùng credential mới ngay lập tức không? Vì sao?
7. Nếu file nguồn được thay bằng thao tác rename, nguy cơ nào xảy ra với bind-mounted secret file hiện có?
8. Khi muốn ghi nhận ai đọc một secret, audit API của manager có thấy mọi lần app đọc bản sao local không?
9. Một service được cấp `DB_PASSWORD_FILE` trỏ tới `/run/secrets/db_password` nhưng vẫn lỗi xác thực: bước kiểm chứng chức năng an toàn tiếp theo là gì?
10. Trong trường hợp nào nên dùng CI để fetch secret vào file tạm, và trong trường hợp nào ứng dụng/agent nên đọc manager trực tiếp?

## Tài liệu tham khảo chính thức

- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Compose file reference — Secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Compose file reference — Services: secrets](https://docs.docker.com/reference/compose-file/services/#secrets)
- [Compose file reference — Configs](https://docs.docker.com/reference/compose-file/configs/)
- [Compose file reference — Build secrets](https://docs.docker.com/reference/compose-file/build/#secrets)
- [Docker Build — Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Engine — Manage sensitive data with Docker secrets (Swarm)](https://docs.docker.com/engine/swarm/secrets/)
- [Docker Compose — Environment variables and precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [HashiCorp Vault — Documentation](https://developer.hashicorp.com/vault/docs)
- [AWS Secrets Manager — Documentation](https://docs.aws.amazon.com/secretsmanager/)
- [Azure Key Vault — Documentation](https://learn.microsoft.com/en-us/azure/key-vault/)
- [Google Cloud Secret Manager — Documentation](https://cloud.google.com/secret-manager/docs)

**Ghi nhớ:** **Compose secrets cấp bí mật cho container, không tự thay thế kho lưu trữ mã hóa và quản trị vòng đời tập trung.** Một kiến trúc an toàn cần bảo vệ file/identity ở nguồn, cấp đúng secret cho đúng service, không in giá trị trong image/log/env, và có quy trình **rotation, reload, kiểm tra xác thực và revoke** hoàn chỉnh. Secret manager có thể là nguồn tin cậy; Compose có thể là một kênh phân phối — hai vai trò bổ sung nhau, không loại trừ nhau.
