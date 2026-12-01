# Lưu hướng dẫn sử dụng và hợp đồng biến cấu hình cho từng môi trường

## 1. Vì sao cấu hình đúng ở máy này nhưng sai ở máy khác?

Giả sử một nhóm dùng **Docker Compose** để chạy API, Redis và PostgreSQL cho các môi trường **development**, **integration test**, **staging** và **production**. Cùng một tệp `compose.yaml`, nhưng người A dùng cổng 18080, người B dùng cổng 8080; CI kết nối nhầm database phát triển, còn production nhận `DEBUG=true` từ biến môi trường cũ trong shell.

Đây không chỉ là vấn đề cú pháp YAML. Hệ thống thiếu hai loại tài liệu quan trọng:

1. **Hướng dẫn sử dụng cho từng môi trường (environment runbook):** dùng tệp nào, lệnh nào, điều kiện tiên quyết, nơi lưu secret, cách xác minh cấu hình, cách dừng và khôi phục an toàn.
2. **Hợp đồng biến cấu hình (configuration contract):** mỗi biến tên gì, loại dữ liệu gì, có bắt buộc không, giá trị hợp lệ ra sao, mặc định là gì, ai cung cấp, biến được dùng ở bước nào và có nhạy cảm hay không.

Khi không có hợp đồng, một tệp `.env` dễ biến thành “mẹo cá nhân” không ai biết giá trị nào cần có. Một người có thể copy `.env` từ staging sang production, một người khác bỏ trống `DATABASE_URL` rồi Compose âm thầm thay bằng chuỗi rỗng; cả hai đều có thể tạo sự cố nghiêm trọng.

Bài này thuộc chương **Quản lý nhiều môi trường** của module **DEVOPS_DOCKER_COMPOSE**. Theo phạm vi module, mục tiêu là vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck và secrets theo cách **tái tạo được**, chứ không chỉ làm một lệnh `docker compose up` chạy thành công trên một máy.

> **Nguyên tắc:** tài liệu phải trả lời được **“ai chạy gì, ở đâu, với giá trị cấu hình nào, kiểm tra thế nào và dữ liệu nào không được xóa”**. Hợp đồng biến phải đủ cụ thể để một người mới hoặc pipeline CI có thể phát hiện giá trị thiếu/sai **trước khi mở traffic**.

## 2. Hai sản phẩm cần lưu trong repository

Một cấu trúc mẫu:

```text
my-compose-app/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.prod.yaml
├── config/
│   ├── example.env
│   ├── dev.env
│   ├── test.env
│   └── prod.env.example
├── docs/
│   ├── environments.md
│   └── configuration-contract.md
├── secrets/                # nguồn secret local, không commit
├── app/
└── .gitignore
```

Đây là **mô hình tổ chức**, không phải một Compose stack hoàn chỉnh. Phần lab ở mục 8 cung cấp các tệp dev/test có thể tự tạo và chạy.

### 2.1. Hướng dẫn sử dụng môi trường khác hợp đồng biến

| Loại tài liệu | Cần trả lời | Ví dụ |
|---|---|---|
| `docs/environments.md` | Cách chọn và vận hành môi trường | “Dev: `-p docs-dev --env-file config/dev.env -f compose.yaml -f compose.dev.yaml`” |
| `docs/configuration-contract.md` | Ý nghĩa, kiểu, nguồn, bảo mật và validation của từng biến | “`REQUEST_TIMEOUT_MS`: integer 100–10000, required, container runtime” |
| `config/example.env` | Danh sách key và giá trị mẫu **không nhạy cảm** | `APP_ENV=dev`, `HOST_PORT=18080` |
| `config/dev.env` / `test.env` | Giá trị cụ thể được phê duyệt cho dev/test, không chứa secret thật | `LOG_LEVEL=DEBUG` |
| Secret manager / local `secrets/` | Giá trị nhạy cảm được cấp theo môi trường | Password, API token, private key |
| `compose.yaml` + override files | Cấu trúc ứng dụng và khác biệt triển khai | Port mapping, healthcheck, network, volume |
| CI validation | Chứng minh model, giá trị và runtime contract hợp lệ | `config --quiet`, smoke test, policy checks |

**Không dùng riêng `.env.example` làm hợp đồng hoàn chỉnh.** File ví dụ cho thấy tên key nhưng không biểu đạt rõ nguồn, phạm vi, kiểu dữ liệu, giới hạn, đơn vị, phụ thuộc và cách kiểm tra.

### 2.2. Tài liệu cần được version control cùng code

Khi đổi cách ứng dụng đọc `REQUEST_TIMEOUT_MS` hoặc đổi `compose.test.yaml`, cần cập nhật **tài liệu và hợp đồng biến trong cùng thay đổi được review**.

Các thông tin nên được lưu lại:

- Commit/tag của image hoặc code ứng dụng mà hợp đồng áp dụng.
- Version tối thiểu của Docker Compose khi dùng tính năng mới.
- Tên môi trường, tên Compose project và Docker context/Engine đích.
- Tệp Compose theo thứ tự ghép và nguồn biến nội suy.
- Các biến bắt buộc, kiểu, default, allowed values, đơn vị.
- Secret nào được cấp cho service nào, **không lưu giá trị bí mật**.
- Lệnh preflight, startup, healthcheck, smoke test, xem log, stop và cleanup.
- Quy tắc giữ named volumes, backup/restore và migration.
- Người chịu trách nhiệm, cách phê duyệt thay đổi và kênh xử lý sự cố.

Không nên coi một screenshot kết quả `docker compose ps` là đủ để tái hiện môi trường: screenshot không lưu cách ghép file, version hay nguồn biến.

## 3. Thiết kế hợp đồng biến cấu hình có thể kiểm tra được

### 3.1. Một biến không chỉ có tên và ví dụ

Với mỗi biến, tối thiểu nên xác định:

| Thuộc tính | Câu hỏi |
|---|---|
| **Name** | Tên chính xác và quy tắc đặt tên? |
| **Meaning** | Biến điều khiển hành vi gì? |
| **Scope** | Được Compose nội suy, truyền vào container, dùng khi build, hay là đường dẫn secret? |
| **Required** | Bắt buộc trong môi trường nào? |
| **Type / format** | String, integer, boolean, URL, hostname, enum, path, duration? |
| **Unit** | Millisecond, second, MiB, count hoặc không có? |
| **Allowed values / range** | Giá trị nào được chấp nhận? |
| **Default** | Nếu thiếu/rỗng thì sao? Có khác giữa dev/test/prod không? |
| **Example** | Một ví dụ an toàn, không phải credential thật? |
| **Source of truth** | File versioned, CI variable, secret manager hay parameter store? |
| **Owner / approver** | Ai có quyền đổi và duyệt giá trị? |
| **Validation** | Compose, app runtime, CI policy hay smoke test kiểm tra thế nào? |
| **Change impact** | Đổi giá trị có cần recreate, restart app, migrate schema hoặc bảo trì không? |
| **Sensitivity** | Public, internal, credential, token hay dữ liệu cá nhân nhạy cảm? |

**Đừng ghi “optional” nếu bỏ trống sẽ làm ứng dụng không kết nối DB.** Và đừng coi một integer có default “5000” là đủ nếu không ghi đơn vị: 5000 milliseconds và 5000 seconds là khác nhau nghiêm trọng.

### 3.2. Bảng hợp đồng biến mẫu dùng xuyên suốt lab

| Biến / nguồn | Dev | Test | Prod định hướng | Hợp đồng |
|---|---|---|---|---|
| `APP_ENV` | `dev` | `test` | `prod` | **Bắt buộc**, enum `dev/test/prod`; runtime container |
| `HOST_PORT` | `18080` | `18081` | Không dùng trong lab production | **Bắt buộc cho dev/test override**, integer 1–65535; Compose interpolation, không tự truyền vào app |
| `LOG_LEVEL` | `DEBUG` | `WARNING` | `INFO` | Enum `DEBUG/INFO/WARNING/ERROR`, default `INFO`; runtime |
| `FEATURE_REPORT_ENABLED` | `true` | `false` | `false` | Boolean dạng **chuỗi chữ thường** `true/false`, default `false` |
| `REQUEST_TIMEOUT_MS` | `1500` | `800` | `1200` minh họa | Integer 100–10000, **bắt buộc**, đơn vị **milliseconds** |
| `CACHE_HOST` | `cache` | `cache` | Tùy kiến trúc thực | Hostname container, do Compose gán; **không phải** host localhost |
| `EXPECTED_ENV` | `dev` từ override | `test` từ override | `prod` từ mô hình đã phê duyệt | Nội bộ, **do Compose override xác định**, không cho người chạy tự chọn |
| `/run/secrets/demo_token` | Token giả | Token giả | Secret nguồn khác được cấp an toàn | File secret cấp theo service, **không** đặt token thật vào `.env` |

**Ghi chú:** giá trị prod trong bảng chỉ minh họa **hợp đồng mong muốn**, không biến lab thành cấu hình production an toàn. Production cần image, credential, TLS/network, logging, backup và quy trình cấp secret riêng đã được phê duyệt.

### 3.3. Ví dụ “contract row” đủ rõ

```yaml
# Chỉ là ví dụ định dạng tài liệu, không phải phần của compose.yaml.
name: REQUEST_TIMEOUT_MS
scope: container_runtime
type: integer
unit: milliseconds
required_in: [dev, test, prod]
min: 100
max: 10000
example: "1500"
source: config/<environment>.env
sensitive: false
owner: application-team
validation:
  compose: "nonempty interpolation via :?"
  application: "int + range check at startup"
change_requires: recreate_api_container
```

Một hợp đồng dạng YAML/JSON do tổ chức tự định nghĩa có thể phục vụ tooling, nhưng **Docker Compose không tự hiểu** các khóa `type/min/max/owner` trên như schema của environment. Nếu muốn tự động validation, cần chương trình/CI dùng schema đó hoặc ứng dụng tự kiểm tra.

Không tạo thêm file schema chỉ để trang trí. Một bảng Markdown rõ ràng, có chủ sở hữu và được cập nhật cùng release cũng là bước đầu có giá trị.

## 4. Phân biệt biến nội suy của Compose và environment trong container

Đây là nguyên nhân của nhiều lỗi đa môi trường.

### 4.1. Hai giai đoạn hoàn toàn khác nhau

```mermaid
flowchart LR
    Shell["Host shell ENV"]
    Dot["--env-file<br/>config/dev.env"]
    Interp["Compose CLI<br/>interpolation"]
    Model["Model sau merge -f"]
    Engine["Docker Engine<br/>tạo containers"]
    Runtime["Environment của API"]
    Secret["Secret file mount"]
    Shell --> Interp
    Dot --> Interp
    Interp --> Model --> Engine --> Runtime
    Secret --> Engine
```

- **Compose interpolation:** CLI thay giá trị trong biểu thức như `${HOST_PORT}`, `${APP_ENV}` trước khi tạo model để áp dụng.
- **Container environment:** chỉ các biến thực sự được cấp bằng `environment:`, `env_file:` hoặc các nguồn runtime khác mới xuất hiện trong `os.environ`/`process.env` của tiến trình.
- **Secret files:** được cấp dưới dạng file theo service; giá trị secret không nhất thiết xuất hiện trong container environment.

Ví dụ:

```yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT required}:8000"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV required}"
```

`HOST_PORT` được dùng để tạo mapping host port. Nó **không tự xuất hiện trong container**. `APP_ENV` được truyền vào container vì có khai báo trong `environment`.

### 4.2. --env-file của CLI khác env_file của service

Hai cấu hình/cú pháp thường bị hiểu nhầm:

```bash
docker compose --env-file ./config/dev.env config
```

```yaml
services:
  api:
    env_file:
      - ./config/app.env
```

| Đặc điểm | CLI `--env-file` | Service `env_file:` |
|---|---|---|
| Mục tiêu chính | Cung cấp giá trị cho **Compose interpolation** | Đưa cặp key/value vào **container environment** |
| Vị trí khai báo | Tùy chọn lệnh Docker Compose | Thuộc tính của service trong YAML |
| Có tự đưa mọi key vào container không? | **Không** | **Có**, theo file và ưu tiên với `environment` |
| Đường dẫn tương đối | Theo **working directory nơi chạy lệnh** | Theo base Compose file khi merge `-f` |
| Phạm vi | Các biến nội suy trong model | Service được gán `env_file` |
| Lỗi hay gặp | Có key trong file nhưng quên khai báo `environment:` | Coi nó tự thay mọi `${VAR}` trong các trường khác mà không hiểu nguồn nội suy |

Bạn có thể dùng cả hai, nhưng phải ghi rõ nguồn và ưu tiên trong hợp đồng. Lab này **chọn CLI `--env-file` + khai báo `environment` tường minh** để thấy rõ biến nào được đưa vào API.

### 4.3. Thứ tự ưu tiên nội suy

Theo Docker Docs về Compose CLI interpolation, khi cùng một biến tồn tại ở nhiều nguồn, thứ tự thường là:

1. **Biến môi trường của shell đang gọi Compose** — cao hơn.
2. Biến từ file được chỉ định bằng `--env-file`.
3. Khi không truyền `--env-file`, biến từ file `.env` mặc định theo project directory và quy tắc Compose.

Ví dụ nếu `config/dev.env` có:

```dotenv
APP_ENV=dev
```

nhưng shell đang có `APP_ENV=prod`, Compose có thể nội suy `APP_ENV` thành `prod` mặc dù bạn chọn `--env-file ./config/dev.env`. Đây là lý do **tài liệu chạy lệnh phải yêu cầu kiểm tra shell overrides**.

Đối với **biến thật bên trong container**, còn có một thứ tự ưu tiên khác: `docker compose run -e`, các giá trị `environment`/`env_file` có nội suy, giá trị literal trong `environment`, `env_file`, rồi `ENV` trong image tùy tình huống. Đừng gộp hai bảng ưu tiên này thành một câu đơn giản “.env luôn thắng”.

### 4.4. Cần phân biệt biến thiếu và biến có giá trị rỗng

| Biểu thức | Nếu biến thiếu | Nếu biến được đặt rỗng | Khi nào dùng? |
|---|---|---|---|
| `${VAR}` | Thường cảnh báo rồi nội suy thành rỗng | Rỗng | Tránh cho biến quan trọng |
| `${VAR:-default}` | Dùng default | Dùng default | Giá trị tùy chọn, rỗng không có ý nghĩa |
| `${VAR-default}` | Dùng default | Giữ rỗng | Khi rỗng là trạng thái có chủ đích |
| `${VAR:?message}` | **Fail Compose config** | **Fail Compose config** | Biến bắt buộc và không được rỗng |
| `${VAR?message}` | **Fail Compose config** | Cho phép rỗng | Biến bắt buộc phải được định nghĩa, rỗng hợp lệ |
| `${VAR:+value}` | Rỗng | Rỗng | Feature substitution nếu giá trị có mặt và không rỗng |

Ví dụ:

```yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV to dev/test/prod}"
      LOG_LEVEL: "${LOG_LEVEL:-INFO}"
      REQUEST_TIMEOUT_MS: "${REQUEST_TIMEOUT_MS:?Set timeout in milliseconds}"
```

`:?` chỉ bảo đảm biến **có và không rỗng**. Nó **không** bảo đảm `APP_ENV` thuộc enum hợp lệ hoặc `REQUEST_TIMEOUT_MS` là số nguyên 100–10000. Cần validation ở lớp khác.

### 4.5. Escape để shell trong container đọc biến runtime

```yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -ec
      - 'printf "runtime user=%s\n" "$$USER"'
```

Trong Compose YAML, `$$USER` ngăn Compose nội suy `$USER` sớm; shell **bên trong container** nhận `$USER` khi command chạy. Nếu thiếu escape, giá trị có thể bị thay từ shell của người phát lệnh, không phải môi trường container.

Tương tự, các ký tự `$` và dấu nháy trong `.env` có quy tắc xử lý riêng. Nếu cần giữ chuỗi literal chứa dấu `$`, phải kiểm tra syntax cho từng nguồn file, không tự giả định đây là shell script được `source`.

## 5. Lưu các file cấu hình theo môi trường mà không làm rò secrets

### 5.1. Mục đích của mỗi file

| File / nơi lưu | Nên chứa | Không nên chứa |
|---|---|---|
| `compose.yaml` | Service chung, network, volume, healthcheck, khai báo environment cần thiết | Password thật, giá trị host cụ thể không có lý do |
| `compose.dev.yaml` | Port loopback dev, debug tooling, source mount theo mục đích | Quyền production hoặc secret thật |
| `compose.test.yaml` | Chính sách test/CI, port riêng, fail-fast/healthcheck | Dữ liệu production |
| `compose.prod.yaml` | Hạn chế cổng, image đã pin, tài nguyên, logging, secret refs hợp lệ | Token/password literal; dev-only debug bypass |
| `config/example.env` | Key và giá trị **giả/không nhạy cảm** cho onboarding | Credential đang dùng |
| `config/dev.env` / `test.env` | Giá trị không nhạy cảm, được review | Password thật, private key |
| `config/prod.env.example` | Tên biến và placeholder có mô tả | Giá trị production hiện hành |
| Secret store / file ngoài Git | Credential riêng từng môi trường | Nội dung phải xuất hiện trong `docker compose config` public |
| `docs/environments.md` | Lệnh chính xác, preflight, verify, stop, rollback | Bí mật được copy/paste vào ví dụ |
| `docs/configuration-contract.md` | Ý nghĩa, type, required/default, owner, validation | Giá trị nhạy cảm |

Các file của từng môi trường không nhất thiết phải đặt đúng tên trên; điều quan trọng là **quy ước nhất quán và có tài liệu**.

### 5.2. Mẫu .gitignore thực dụng

```gitignore
# File tùy chỉnh của cá nhân hoặc CI
.env
.env.*
config/*.local.env
config/prod.env

# File secret local, không commit
secrets/

# Tránh vô tình commit file log/backup
*.log
*.dump
*.backup
```

`config/dev.env` và `config/test.env` trong lab sẽ chỉ chứa **giá trị không nhạy cảm**; chúng có thể được version control nếu nhóm quyết định đây là source of truth. `config/prod.env.example` chỉ chứa ví dụ, cũng có thể commit.

**.gitignore không phải cơ chế bảo mật cho file đã commit.** Nếu trước đó password đã được commit, việc thêm vào `.gitignore` không xóa lịch sử Git; cần xử lý lộ secret và rotation theo quy trình.

### 5.3. Không copy prod secrets vào .env

Một phản ví dụ:

```dotenv
# PHẢN VÍ DỤ — không lưu giá trị thật vào repository
DATABASE_URL=postgresql://prod_admin:plaintext_password@prod-db:5432/app
JWT_SIGNING_KEY=real-secret-key
```

Ngoài nguy cơ commit, khi một biến nhạy cảm được nội suy vào `environment:`, giá trị cuối có thể hiện trong Docker container metadata và bản render `docker compose config`. Cần sử dụng **Compose secrets**, công cụ secret manager hoặc cơ chế cấp phát được tổ chức duyệt, đồng thời giới hạn quyền Engine/logging/CI.

### 5.4. Secret là một phần của hợp đồng, nhưng không phải giá trị trong hợp đồng

Ví dụ tài liệu:

```text
Secret logical name: app_db_password
Consumed by: api, migrate
Mount contract: /run/secrets/app_db_password
Source:
  dev: local ignored file, fake data
  test: CI secret provider, ephemeral credential
  prod: approved secret manager / external secret source
Required: yes when DB authentication enabled
Rotation: update DB credential and clients in an approved order
Owner: platform/DB team
Validation: exists + can authenticate; NEVER log content
```

Một contract như vậy giúp app biết đọc file ở đâu và operator biết ai cấp nó, mà **không cần đặt plaintext trong docs hoặc Git**.

## 6. Quản lý nhiều Compose file và tệp biến đúng thứ tự

### 6.1. Cách Compose ghép các file -f

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

Compose lấy `compose.yaml` làm base, sau đó áp dụng các thay đổi từ `compose.dev.yaml`. **Thứ tự rất quan trọng**: file đến sau có thể ghi đè hoặc bổ sung cấu hình theo merge rules; không phải tất cả list/map đều được thay toàn bộ theo cùng một quy tắc.

**Các đường dẫn tương đối trong những Compose file được ghép bằng `-f` được diễn giải từ base Compose file đầu tiên**, không phải từ vị trí từng override file. Đây là nguyên nhân thường gặp khi để override trong một thư mục khác rồi mount nhầm file.

### 6.2. Không vô tình nạp compose.override.yaml

Nếu chỉ gọi:

```bash
docker compose up -d
```

Compose có thể tự dùng `compose.yaml` và `compose.override.yaml` mặc định nếu chúng cùng tồn tại trong thư mục tìm kiếm. Trái lại, runbook lab chọn **chỉ đích danh**:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

để người học biết rõ file nào đang tham gia mô hình.

Nếu có `COMPOSE_FILE` trong shell hoặc `.env`, nó cũng có thể thay đổi file được chọn. Lệnh CLI `-f` tường minh giúp giảm độ mơ hồ; vẫn cần kiểm tra `docker compose config` và context thực tế.

### 6.3. Một lệnh “đủ ngữ cảnh” gồm những thành phần nào?

Ví dụ cho development:

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
```

| Thành phần | Tại sao ghi rõ? |
|---|---|
| `-p env-contract-dev` | Dùng project name riêng, tránh trùng resources với test |
| `--env-file ./config/dev.env` | Cấp giá trị nội suy cho môi trường dev |
| `-f compose.yaml -f compose.dev.yaml` | Chỉ rõ base và override theo thứ tự |
| `config --quiet` | Kiểm tra model được render/validate trước khi gọi Engine thay đổi state |

Chạy lệnh từ **đúng root thư mục lab**. CLI `--env-file ./config/dev.env` được resolve theo **working directory của lệnh**; các bind/secret paths trong Compose merge được resolve theo **base file**. Đổi cwd/`-f` có thể đổi cách các path được hiểu.

### 6.4. Multiple --env-file và tệp override biến

Docker Compose V2 hỗ trợ nhiều tùy chọn `--env-file` được đọc theo thứ tự:

```bash
docker compose \
  --env-file ./config/dev.env \
  --env-file ./config/dev.local.env \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
```

Giá trị trong tệp đến sau có thể ghi đè giá trị tệp trước; **shell environment vẫn có mức ưu tiên cao hơn**. Tệp `dev.local.env` trong ví dụ là tùy chỉnh cá nhân, phải bị ignore nếu chứa dữ liệu riêng.

Không dùng nhiều nguồn override âm thầm trong CI: hãy ghi rõ thứ tự, nguồn cung cấp và ai có quyền đổi. Nếu không cần custom override, **chỉ dùng một file** để giảm bề mặt sai sót.

### 6.5. Biến được nội suy trước khi ghép model

Theo Compose Specification, variable interpolation thường được áp dụng **từng file trước khi merge**, rồi mới ghép các cấu hình.

Điều này tạo bẫy: không nên trông chờ một trường `environment: VAR=value` trong **file override** sẽ cấp ngược giá trị cho biểu thức `${VAR:?}` trong **base file**. `environment` là dữ liệu container runtime, không phải mặc định shell env để giải quyết mọi interpolation trước merge.

Thiết kế tốt hơn là cung cấp giá trị qua `--env-file`/shell **hoặc** đưa literal thích hợp đúng nơi trong Compose model. Lab dùng biến bắt buộc từ CLI `--env-file`, còn file override đặt literal `EXPECTED_ENV` để ứng dụng phát hiện nhầm môi trường.

## 7. Viết một runbook môi trường hữu ích

### 7.1. Runbook phải chứa lệnh thực, không chỉ lời nhắc “hãy up”

Một `docs/environments.md` có thể theo khung sau:

```text
# Hướng dẫn môi trường (được version cùng code)

## Đối tượng / phạm vi
- Dev: Docker Engine cá nhân, dữ liệu giả.
- Test: Docker Engine CI/test, dữ liệu kiểm thử, có thể tái tạo.
- Production: chỉ do người/runner có quyền phê duyệt, không dùng file secret dev.

## Preflight
- Xác nhận docker compose version, docker context show, Engine name.
- Kiểm tra không có shell override APP_ENV/HOST_PORT không mong muốn.
- Đảm bảo secret source đúng môi trường và đúng quyền.
- Chạy docker compose <flags của môi trường> config --quiet.
- Kiểm tra model/ports/mounts/project từ output đã được rà soát.

## Start
- Dev: docker compose -p env-contract-dev --env-file ./config/dev.env -f compose.yaml -f compose.dev.yaml up -d
- Test: docker compose -p env-contract-test --env-file ./config/test.env -f compose.yaml -f compose.test.yaml up -d
- Prod: dùng pipeline/runbook riêng đã phê duyệt, không gọi lệnh từ lab.

## Verify
- docker compose <cùng flags> ps
- Gọi /ready và /config qua endpoint đúng môi trường; không lộ secret.
- Xác nhận named volume/database/healthcheck và project name.

## Diagnose
- docker compose <cùng flags> logs --since=10m --tail=100 api
- Phân biệt lỗi interpolation, config app, secret permission, DB/cache readiness.

## Stop / cleanup
- Dev/test: docker compose <cùng flags> down (không thêm -v).
- Prod: chỉ theo quy trình change/backup; không xóa volume.

## Owner / escalation
- App config: application team.
- Secret/DB: platform or DB team.
- CI release: release owner.
```

**Lưu ý:** `<flags của môi trường>` trong mẫu là **ký hiệu tài liệu**, không phải tham số CLI có thể copy nguyên. Tài liệu áp dụng thực tế nên viết **câu lệnh hoàn chỉnh** cho mỗi môi trường để giảm sai sót, hoặc dùng script wrapper được version và test.

### 7.2. Mỗi môi trường cần một “phiếu vận hành”

| Trường | Dev | Test | Production |
|---|---|---|---|
| Mục tiêu | Phát triển/debug nhanh | Integration/CI tái tạo | Phục vụ người dùng, kiểm soát thay đổi |
| Docker context | Engine cá nhân | Engine/runner chuyên dụng | Engine/cluster được phê duyệt |
| Project name | Có định danh riêng | Có định danh tách biệt | Được quản lý bởi pipeline |
| Compose files | Base + dev | Base + test | Base + prod đã review |
| Env source | File không nhạy cảm + secret giả | CI config + test secret | Config store/secret manager |
| Host ports | Loopback | Loopback hoặc nội bộ CI | Gateway/ingress được phê duyệt |
| Data | Dữ liệu mẫu | Fixture/ephemeral có ranh giới | Dữ liệu bền vững, backup và migration |
| Validation | Config + smoke test | Config + tests + assertions | Policy, approval, backup, readiness, rollout |
| Cleanup | `down`, `-v` chỉ khi chủ ý xóa demo | Theo lifecycle test và retention | Không xóa volume tùy tiện |

Hướng dẫn cần ghi rõ **“không làm gì”**, đặc biệt các thao tác `down -v`, `docker volume rm`, publish database port, thay secret hoặc chạy migration lên database production.

## 8. Lab tự chứa: hợp đồng dev/test với hai Compose projects riêng

Lab xây một hệ nhỏ có:

- `api`: Python 3.12 Alpine, chỉ dùng thư viện chuẩn; kiểm tra **kiểu và phạm vi biến cấu hình** khi startup.
- `cache`: Redis 7.4 Alpine, có healthcheck và named volume.
- Secret giả ở `secrets/lab_token.txt`, cấp riêng cho API qua file mount; API **không in token**.
- `compose.dev.yaml`: host port dev và biến `EXPECTED_ENV=dev`.
- `compose.test.yaml`: host port test, `EXPECTED_ENV=test` và root filesystem read-only.
- Hai `--env-file` không nhạy cảm có các giá trị khác nhau.
- Hai Compose projects độc lập `env-contract-dev` và `env-contract-test` nên network/volume khác nhau.

**Mục tiêu:** chạy được dev và test song song, thấy giá trị runtime chính xác, chứng minh key nội suy không tự xuất hiện trong container, nhận diện ghép sai tệp env, và dọn đúng project mà không phá project còn lại.

Lab chỉ cho **local development/test với dữ liệu giả**. Nó không cung cấp cấu hình production (TLS, authentication Redis, secret manager, non-root image đã harden, resource policies và backup thực tế). Không deploy nguyên lab lên môi trường production.

### 8.1. Thư mục lab

```text
env-contract-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── .gitignore
├── config/
│   ├── example.env
│   ├── dev.env
│   ├── test.env
│   └── prod.env.example
├── app/
│   └── server.py
└── secrets/
    └── lab_token.txt          # tạo local, không commit
```

Tạo thư mục trong workspace thử nghiệm:

```bash
mkdir -p config app secrets
printf '%s' 'TRAINING_TOKEN_NOT_FOR_PRODUCTION' > secrets/lab_token.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path config, app, secrets
Set-Content -Path secrets/lab_token.txt -Value 'TRAINING_TOKEN_NOT_FOR_PRODUCTION' -NoNewline -Encoding Ascii
```

File token chỉ chứa dữ liệu giả. **Không commit file này**, không copy secret production vào lab. Với Docker Engine remote, mount source/secret path có khác biệt vận hành; lab giả định Engine local hoặc Docker Desktop hỗ trợ file path tương ứng.

### 8.2. config/example.env — mẫu onboarding

```dotenv
# Không có credential thực trong file này.
APP_ENV=dev
HOST_PORT=18080
LOG_LEVEL=INFO
FEATURE_REPORT_ENABLED=false
REQUEST_TIMEOUT_MS=1500
```

Mẫu cho thấy tên key cần có. Người học phải xem **bảng hợp đồng mục 3** mới biết kiểu, đơn vị, giá trị cho từng môi trường và chính sách bảo mật.

### 8.3. config/dev.env — giá trị dev

```dotenv
APP_ENV=dev
HOST_PORT=18080
LOG_LEVEL=DEBUG
FEATURE_REPORT_ENABLED=true
REQUEST_TIMEOUT_MS=1500
```

### 8.4. config/test.env — giá trị integration test

```dotenv
APP_ENV=test
HOST_PORT=18081
LOG_LEVEL=WARNING
FEATURE_REPORT_ENABLED=false
REQUEST_TIMEOUT_MS=800
```

Hai file trên chỉ chứa **biến không nhạy cảm**. Nếu trong dự án thật một key là token/DB password, nó phải được phân loại riêng và cấp qua secret management phù hợp, không lấy ví dụ lab làm tiền lệ commit secret.

### 8.5. config/prod.env.example — chỉ là hợp đồng tham khảo

```dotenv
# TEMPLATE ONLY: không sử dụng để deploy lab.
APP_ENV=prod
LOG_LEVEL=INFO
FEATURE_REPORT_ENABLED=false
REQUEST_TIMEOUT_MS=1200

# Prod cần nguồn secret và gateway riêng đã được phê duyệt.
# Không khai báo HOST_PORT vì prod không nhất thiết publish API trực tiếp.
```

**Không tạo `config/prod.env` chứa secret production thật để chạy lab.** File này chỉ là ví dụ về những biến không nhạy cảm mà production có thể cần; cấu hình production thật phải thiết kế độc lập có đầy đủ quyền, network, image provenance, backup/migration và secret source.

### 8.6. .gitignore

```gitignore
.env
.env.*
config/*.local.env
config/prod.env
secrets/
*.log
*.dump
```

Giá trị dev/test mẫu có thể commit vì không chứa secret. Nếu nhóm có chính sách cấm commit những tệp môi trường riêng, hãy đổi cách phân phối giá trị và cập nhật runbook tương ứng.

### 8.7. app/server.py — fail fast nếu hợp đồng biến bị vi phạm

```python
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def required(name):
    value = os.environ.get(name, "")
    if not value.strip():
        raise ValueError(f"{name} must be non-empty")
    return value


def load_config():
    app_env = required("APP_ENV")
    if app_env not in {"dev", "test", "prod"}:
        raise ValueError("APP_ENV must be dev/test/prod")

    expected_env = required("EXPECTED_ENV")
    if expected_env != app_env:
        raise ValueError(
            f"environment mismatch: APP_ENV={app_env}; "
            f"EXPECTED_ENV={expected_env}"
        )

    log_level = os.environ.get("LOG_LEVEL", "INFO")
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR"}:
        raise ValueError("LOG_LEVEL must be DEBUG/INFO/WARNING/ERROR")

    feature_raw = os.environ.get(
        "FEATURE_REPORT_ENABLED", "false"
    )
    if feature_raw not in {"true", "false"}:
        raise ValueError("FEATURE_REPORT_ENABLED must be true/false")

    timeout_raw = required("REQUEST_TIMEOUT_MS")
    try:
        timeout_ms = int(timeout_raw)
    except ValueError as exc:
        raise ValueError(
            "REQUEST_TIMEOUT_MS must be integer"
        ) from exc
    if not 100 <= timeout_ms <= 10000:
        raise ValueError(
            "REQUEST_TIMEOUT_MS must be 100..10000 ms"
        )

    token_file = Path("/run/secrets/lab_token.txt")
    if not token_file.is_file():
        raise ValueError("required token file missing")
    if not token_file.read_bytes():
        raise ValueError("required token file empty")

    return {
        "app_env": app_env,
        "expected_env": expected_env,
        "log_level": log_level,
        "feature_report_enabled": feature_raw == "true",
        "request_timeout_ms": timeout_ms,
        "token_present": True,
    }


try:
    SETTINGS = load_config()
except (ValueError, OSError) as exc:
    # Không ghi nội dung token, password hay URI chứa credential.
    print("[CONFIG_ERROR]", str(exc), file=sys.stderr, flush=True)
    raise SystemExit(2)


def redis_ping():
    # Hợp đồng timeout dùng millisecond, đổi ra giây cho socket.
    timeout_s = SETTINGS["request_timeout_ms"] / 1000.0
    cache_host = os.environ.get("CACHE_HOST", "cache")
    with socket.create_connection((cache_host, 6379), timeout=timeout_s) as s:
        s.settimeout(timeout_s)
        s.sendall(b"*1\r\n$4\r\nPING\r\n")
        result = s.recv(64)
    if not result.startswith(b"+PONG"):
        raise RuntimeError("Redis PING failed")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/config":
            # Chỉ trả các biến đã phân loại không nhạy cảm.
            self.respond(200, SETTINGS)
            return

        if self.path == "/report":
            if not SETTINGS["feature_report_enabled"]:
                self.respond(404, {"error": "feature_disabled"})
            else:
                self.respond(200, {"report": "demo", "app_env": SETTINGS["app_env"]})
            return

        if self.path in ("/ready", "/work"):
            try:
                redis_ping()
            except (OSError, RuntimeError):
                self.respond(503, {"ready": False})
                return
            if self.path == "/ready":
                self.respond(200, {"ready": True})
            else:
                self.respond(
                    200, {"status": "ok", "app_env": SETTINGS["app_env"]}
                )
            return

        self.respond(404, {"error": "not_found"})


print(
    "[START] config loaded for", SETTINGS["app_env"],
    "log_level=", SETTINGS["log_level"], flush=True
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Cách app thực thi hợp đồng:**

- `APP_ENV` chỉ nhận ba enum; `EXPECTED_ENV` do override Compose cấp để phát hiện ghép nhầm file cấu hình.
- `LOG_LEVEL` nhận một tập cố định, không tùy tiện chấp nhận `TRACE`.
- `FEATURE_REPORT_ENABLED` chỉ nhận chuỗi `true`/`false` chữ thường; không dùng `bool("false")` trong Python vì đó là `True`. Endpoint `/report` trả 200 ở dev và 404 ở test để chứng minh feature flag có hiệu lực thực.
- `REQUEST_TIMEOUT_MS` phải chuyển được thành integer trong dải 100–10000.
- Secret phải là file tồn tại và không rỗng, nhưng API **chỉ công bố `token_present: true`**, không đọc ra response.
- `/ready` kiểm tra Redis qua network; `/config` hiển thị các giá trị **không nhạy cảm** đã được validate.
- Khi config lỗi, process thoát mã `2` để Compose/logs báo lỗi thay vì chạy ứng dụng ở trạng thái sai.

**Giới hạn lab:** `REQUEST_TIMEOUT_MS` được validate rồi chuyển sang giây để đặt timeout cho Redis TCP connect/read; `CACHE_HOST` do Compose gán là hostname service `cache`. `LOG_LEVEL` mới được kiểm tra và ghi trong startup log, chưa triển khai log-level filtering hoàn chỉnh. Trong ứng dụng thật cần thêm deadline **toàn request**, tính cả retry/backoff và kiểm thử p95/p99, không coi một socket timeout là ngân sách tổng.

### 8.8. compose.yaml — model chung không nhúng môi trường

```yaml
services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    working_dir: /app
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV in --env-file}"
      LOG_LEVEL: "${LOG_LEVEL:-INFO}"
      FEATURE_REPORT_ENABLED: "${FEATURE_REPORT_ENABLED:-false}"
      REQUEST_TIMEOUT_MS: "${REQUEST_TIMEOUT_MS:?Set timeout ms}"
      CACHE_HOST: cache
    secrets:
      - lab_token.txt
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s

volumes:
  cache_data: {}

secrets:
  lab_token.txt:
    file: ./secrets/lab_token.txt
```

**Chú ý:**

- Base không khai báo `ports` cho API. Host port được bổ sung trong dev/test overrides.
- `APP_ENV` và `REQUEST_TIMEOUT_MS` là biến bắt buộc, dùng `:?` để fail ngay tại bước nội suy khi không có giá trị.
- `LOG_LEVEL` và `FEATURE_REPORT_ENABLED` có default; app vẫn kiểm tra enum/boolean.
- `CACHE_HOST` được gán literal `cache` vào container, không phải một biến bắt buộc người dùng tự đặt.
- `HOST_PORT` chỉ xuất hiện trong override file để mở host port, không tự xuất hiện trong `os.environ`.
- `EXPECTED_ENV` **cố ý không có trong base**. Dev/test override phải cấp nó; nếu chỉ chạy base, app sẽ fail-fast thay vì giả định môi trường.
- `cache_data` là named volume **theo Compose project**, không phải một thư mục chung mặc định giữa dev và test.
- `lab_token.txt` là file secret demo; chỉ cấp cho API, không cấp cho Redis.

### 8.9. compose.dev.yaml

```yaml
services:
  api:
    environment:
      EXPECTED_ENV: dev
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT for dev}:8000"
```

### 8.10. compose.test.yaml

```yaml
services:
  api:
    environment:
      EXPECTED_ENV: test
    read_only: true
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT for test}:8000"
```

Test dùng root filesystem read-only làm ví dụ rằng một override có thể **siết chặt cách chạy container** mà không nhân bản toàn bộ Compose model. Python demo không cần ghi file khi phục vụ request. Nếu một runtime cần thư mục tạm, phải cấp tmpfs/volume đúng path, không tắt read-only tùy tiện.

**Không** cố dùng `compose.test.yaml` với `APP_ENV=dev`; app sẽ từ chối do `EXPECTED_ENV=test`, giúp thấy rõ trường hợp ghép sai file/biến mà YAML vẫn hợp lệ.

## 9. Thực hành dev: preflight → start → verify → stop

### 9.1. Kiểm tra đúng Engine và đúng phiên bản

Từ root thư mục `env-contract-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
```

`docker context show` xác định Docker Engine đích. Không suy rằng hai project chạy ở cùng một máy nếu CLI đang dùng remote context. Khi thực hành, chỉ dùng Engine local/test được phép.

### 9.2. Kiểm tra cấu hình mà chưa tạo container

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
```

Lệnh kiểm tra cú pháp, merge, nội suy và một số tính nhất quán của Compose model. Nó **không** đảm bảo file secret có đúng quyền, Redis có chạy, hoặc enum trong app hợp lệ.

Trên **Windows PowerShell**, dùng một dòng để tránh nhầm dấu `\` nối dòng dành cho Bash/Zsh:

```powershell
docker compose -p env-contract-dev --env-file ./config/dev.env -f compose.yaml -f compose.dev.yaml config --quiet
```

Đọc danh sách biến mà model cần:

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --variables
```

Đọc **nguồn giá trị đang được dùng cho interpolation**:

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --environment
```

**Không đăng công khai output `config --environment` hoặc `docker compose config` nếu model của dự án thật có biến/secret nhạy cảm.** Lệnh hữu ích cho điều tra, nhưng cũng có thể hiển thị giá trị môi trường mà bạn không muốn rò ra CI log.

### 9.3. Start dev với bộ flags đầy đủ

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --wait --wait-timeout 90
```

`--wait`/`--wait-timeout` yêu cầu phiên bản Compose hỗ trợ.

Trên PowerShell, lệnh tương đương dùng một dòng là:

```powershell
docker compose -p env-contract-dev --env-file ./config/dev.env -f compose.yaml -f compose.dev.yaml up -d --wait --wait-timeout 90
```

Nếu CLI cũ chưa hỗ trợ, dùng lệnh phía dưới trên Bash/Zsh (trên PowerShell viết cùng nội dung thành một dòng không có `--wait`):

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml up -d
```

sau đó chờ/kiểm tra healthcheck bằng `ps`/`logs` trong một ngân sách thời gian. Lần đầu cần pull image từ registry nếu chưa có.

### 9.4. Verify giá trị không nhạy cảm

Trên Docker host local:

```bash
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/config
curl -i http://127.0.0.1:18080/work
curl -i http://127.0.0.1:18080/report
```

`/config` trả JSON tương tự:

```json
{
  "app_env": "dev",
  "expected_env": "dev",
  "log_level": "DEBUG",
  "feature_report_enabled": true,
  "request_timeout_ms": 1500,
  "token_present": true
}
```

Không có nội dung token thật trong response. `HOST_PORT` không xuất hiện vì chỉ nội suy trong port mapping, không được cấp qua `environment` vào app.

Kiểm tra container và network:

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml ps

docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml logs --tail=30 api
```

Nếu Docker context là remote, `127.0.0.1:18080` là loopback của **Docker host từ xa**, không nhất thiết là máy bạn đang gõ lệnh. Có thể kiểm tra nội bộ từ API container:

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/config', timeout=4).read().decode())"
```

## 10. Thực hành test song song: tách project, cổng và volume

### 10.1. Kiểm tra và khởi động project test

```bash
docker compose \
  -p env-contract-test \
  --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet

docker compose \
  -p env-contract-test \
  --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml \
  up -d --wait --wait-timeout 90
```

Dev và test có **project name khác nhau**, **host port khác nhau** và named volumes `cache_data` độc lập theo project. Chúng có thể chạy song song trên một Engine nếu đủ CPU/RAM/disk và các cổng được dùng đúng.

### 10.2. So sánh hành vi theo hợp đồng

```bash
curl -i http://127.0.0.1:18080/config
curl -i http://127.0.0.1:18081/config
curl -i http://127.0.0.1:18080/report
curl -i http://127.0.0.1:18081/report
```

Kỳ vọng:

| Giá trị | Dev / cổng 18080 | Test / cổng 18081 |
|---|---|---|
| `app_env` | `dev` | `test` |
| `expected_env` | `dev` | `test` |
| `log_level` | `DEBUG` | `WARNING` |
| `feature_report_enabled` | `true` | `false` |
| `request_timeout_ms` | `1500` | `800` |
| `token_present` | `true` | `true` |

Đường dẫn `/report` minh họa sự khác biệt có chủ đích: ở dev trả HTTP **200** với báo cáo demo, còn ở test trả HTTP **404** `feature_disabled`. Đây là phép thử hành vi feature flag, không chỉ kiểm tra chuỗi JSON cấu hình.

Hai project dùng **cùng một file token demo local** nhưng được mount riêng vào container của từng project. Đây không phải mô hình phân quyền secret production; với staging/prod, nguồn credential phải được tách biệt theo ranh giới môi trường và chính sách riêng.

### 10.3. Không nhầm “cùng service name” với “cùng database/volume”

Cả hai project đều có service tên `cache` và volume logical key `cache_data`, nhưng tài nguyên Compose thường được gắn tên theo project:

```text
env-contract-dev_cache_data
env-contract-test_cache_data
```

Đây là **minh họa** cách đặt tên; xác minh tên thực bằng `docker volume ls`/`docker volume inspect` trên Engine tương ứng.

Tách tên project giúp giảm va chạm container/network/volume trên một Engine. Nhưng nếu bạn dùng **external database**, external volume có `name:` cố định hoặc cùng secret file, project name **không tự bảo đảm** dữ liệu/secrets được cô lập. Hợp đồng và runbook phải ghi rõ tài nguyên external nào được chia sẻ, tài nguyên nào không.

### 10.4. Dừng chỉ test, giữ dev

```bash
docker compose -p env-contract-test --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml down
```

Lệnh trên chỉ tác động tới **project test** được chọn; nó không yêu cầu dừng `env-contract-dev`.

**Không tự thêm `-v`**, vì `down -v` có thể xóa named volume test. Ngay cả với dữ liệu test, phải bảo đảm việc xóa là chủ đích và không đụng volume external quan trọng.

Kiểm tra dev vẫn chạy:

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml ps
```

## 11. Kiểm thử hợp đồng: thiếu, rỗng, sai kiểu và ghép nhầm môi trường

Hợp đồng có ích khi **một cấu hình sai tạo ra kết quả fail dễ hiểu**, không âm thầm chạy bằng giá trị khác.

### 11.1. Biến bắt buộc bị thiếu hoặc rỗng

Trong một bản sao file `dev.env` dành riêng cho bài tập, thử đổi:

```dotenv
APP_ENV=
HOST_PORT=18080
LOG_LEVEL=DEBUG
FEATURE_REPORT_ENABLED=true
REQUEST_TIMEOUT_MS=1500
```

Khi gọi `docker compose ... config --quiet` với file bài tập, `${APP_ENV:?Set APP_ENV ...}` sẽ khiến Compose báo lỗi vì `APP_ENV` rỗng.

**Đừng sửa file cấu hình dùng chung của đồng đội/CI chỉ để thử.** Có thể tự tạo `config/dev.local.env` từ mẫu, lưu ngoài Git, chạy `config --quiet` rồi xóa bản sao sau bài tập.

### 11.2. Sai kiểu nhưng YAML vẫn hợp lệ

Ví dụ:

```dotenv
APP_ENV=dev
HOST_PORT=18080
LOG_LEVEL=DEBUG
FEATURE_REPORT_ENABLED=true
REQUEST_TIMEOUT_MS=abc
```

`config --quiet` có thể **thành công**, vì `abc` là một chuỗi nội suy hợp lệ. Nhưng `app/server.py` cố ép `int("abc")` và sẽ exit 2 với thông báo:

```text
[CONFIG_ERROR] REQUEST_TIMEOUT_MS must be integer
```

Đây là lý do phải có **ít nhất hai lớp validation**:

1. Compose: biến bắt buộc không thiếu/rỗng, model hợp lệ.
2. Ứng dụng/CI: type, range, enum và ràng buộc chéo giữa môi trường.

Không dựa vào `config --quiet` như một JSON Schema validator cho tất cả biến ứng dụng.

### 11.3. Ghép nhầm dev.env với test override

Cấu hình sai về mặt nghiệp vụ:

```bash
docker compose \
  -p env-contract-mismatch \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet
```

Lệnh trên **có thể pass**: syntax YAML, biến `APP_ENV=dev` và `HOST_PORT=18080` đều hợp lệ. Nhưng nếu bạn chủ động chạy stack sai ghép (sau khi kiểm tra không xung đột host port), app sẽ phát hiện:

```text
[CONFIG_ERROR] environment mismatch: APP_ENV=dev; EXPECTED_ENV=test
```

**Không cần thực sự chạy stack sai để học được ý tưởng**. Runbook và pipeline nên có preflight kiểm tra environment ID khớp tệp override trước `up`, không chỉ chờ ứng dụng crash.

### 11.4. Shell override im lặng

Nếu shell có `APP_ENV=prod`, file `config/dev.env` chứa `APP_ENV=dev` có thể bị ghi đè khi Compose nội suy. Trên Bash/Zsh, kiểm tra:

```bash
printenv APP_ENV
printenv HOST_PORT
```

Nếu đó là override không mong muốn, xóa giá trị khỏi **shell hiện tại** (chỉ khi bạn sở hữu phiên shell đó):

```bash
unset APP_ENV HOST_PORT
```

Trên PowerShell:

```powershell
Get-ChildItem Env:APP_ENV, Env:HOST_PORT -ErrorAction SilentlyContinue
Remove-Item Env:APP_ENV, Env:HOST_PORT -ErrorAction SilentlyContinue
```

Sau đó chạy lại `config --environment` trong phạm vi private để kiểm tra nguồn nội suy. Không tự xóa biến của một CI runner hoặc production shell mà không biết ai đang phụ thuộc chúng; quan trọng là **cố định nguồn cấu hình** và kiểm soát precedence.

### 11.5. Thay đổi config không tự cập nhật container đã chạy

Sửa `config/dev.env` **không** có nghĩa process đã chạy sẽ tự thay `os.environ`. Container environment được thiết lập khi container được **tạo**. Khi Compose model thay đổi do nội suy mới, `docker compose up -d` có thể recreate service để áp dụng; chỉ `docker compose restart` không mặc định thay environment của container đã tạo.

Nếu dùng file-backed secret hoặc bind mount config, còn có sự khác biệt giữa **nội dung file thay đổi** và việc **ứng dụng đã reload**. Hợp đồng cần ghi rõ cấu hình nào yêu cầu reload, restart hay recreate, và kiểm chứng bằng runtime endpoint/log thay vì suy từ việc sửa file.

## 12. Runbook cho production: hợp đồng trước, secret ngoài Git, rollback có kế hoạch

Lab chỉ chạy dev/test, nhưng tư duy hợp đồng phải bao phủ production.

### 12.1. Các điều kiện bổ sung trước deployment thật

- Docker Engine/context và project production được định danh chính xác.
- Image được build/test, scan và pin bằng version/digest theo chính sách; không tự pull `latest` không kiểm soát.
- Cấu hình Compose prod chỉ dùng những biến/secret được phê duyệt và tương thích với release.
- Secrets được cấp theo scope, không lộ trong `docker compose config`, CLI history hoặc CI logs.
- DB/Redis được cấu hình authentication, network segmentation, backup và monitoring phù hợp.
- Không publish PostgreSQL/Redis ra host Internet nếu không có lý do và kiểm soát rõ ràng.
- Tài nguyên, healthcheck, startup dependencies, retry, graceful shutdown có ngân sách phù hợp.
- Nếu release có migration, chạy job/pipeline một lần theo kế hoạch và kiểm chứng schema; không để mọi replica tự tranh chạy DDL.
- Có owner/phê duyệt, cửa sổ thay đổi, phương án rollback/roll-forward và hướng dẫn dữ liệu bền vững.

### 12.2. Hợp đồng secret phải tách khỏi public env values

Một mẫu Compose **mang tính kiến trúc**, không phải file production runnable của lab:

```yaml
services:
  api:
    image: registry.example.invalid/team/api:approved-version
    environment:
      APP_ENV: prod
      LOG_LEVEL: INFO
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    # Nguồn secret phải được cấp theo cơ chế đã được phê duyệt.
    external: true
```

`external: true` chỉ tuyên bố Compose sẽ tham chiếu tài nguyên secret có sẵn theo khả năng platform/runtime; **không tự tạo vault, ACL, rotation hoặc chứng minh nguồn secret đã sẵn sàng trên mọi local Compose Engine**. Cần kiểm tra phiên bản/triển khai cụ thể. Không copy đoạn này vào lab rồi kỳ vọng production secret được tạo tự động.

### 12.3. Phê duyệt thay đổi biến cấu hình

Một phiếu thay đổi tốt cần:

| Trường | Ví dụ |
|---|---|
| Biến | `REQUEST_TIMEOUT_MS` |
| Môi trường | staging → production |
| Giá trị cũ/mới | 1000 → 1500 ms |
| Lý do | Phù hợp p99 latency sau khi tối ưu query |
| Người sở hữu | Team API |
| Tác động | Recreate API; request đang xử lý có thể bị gián đoạn |
| Preflight | Kiểm tra type/range, Compose model, image version |
| Verification | Smoke test, 503 rate, p95/p99 latency, logs |
| Rollback | Reapply config cũ, kiểm tra không có DB schema breaking change |
| Bảo mật | Không chứa secret trong ticket/log |

Không chỉ review một dòng trong `prod.env`: phải hiểu tương quan với Compose file, image, migration và tài nguyên bên dưới.

### 12.4. Rollback image không đồng nghĩa rollback state

Khi release đổi config và migration database, rollback image/Compose file chưa chắc khiến data schema trở lại. Named volumes vẫn giữ dữ liệu đã viết; `docker compose down -v` có thể xóa dữ liệu đó nhưng **không phải rollback**.

Tài liệu production phải nói rõ:

- Có backup/restore đã kiểm thử không?
- Migration theo kiểu expand/contract hay thay đổi không tương thích?
- Hệ thống cần downtime/drain traffic không?
- Rollback app cũ có tương thích schema mới không?
- Secret rotation có thể quay về credential cũ an toàn không?
- Ai quyết định và ai xác minh kết quả?

## 13. Tự động kiểm tra tài liệu và hợp đồng trong CI

Một pipeline hữu ích có các tầng kiểm tra:

```mermaid
flowchart TD
    PR["Pull request đổi code / Compose / contract"]
    DOC["Docs & contract review<br/>không có secrets"]
    DEV["Render dev model<br/>config --quiet"]
    TEST["Render test model<br/>config --quiet"]
    VAL["Check allowed values<br/>type/range/required/env identity"]
    RUN["Up isolated test project<br/>health + smoke tests"]
    CLEAN["Down test project<br/>giữ hoặc dọn data theo policy"]
    APPROVE["Release approval<br/>prod runbook"]
    PR --> DOC --> DEV --> TEST --> VAL --> RUN --> CLEAN --> APPROVE
```

### 13.1. Các câu lệnh CI preflight đơn giản

```bash
docker compose -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet

docker compose -p env-contract-test \
  --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet
```

Nếu CI có thêm script parser/contract validator, nó nên kiểm tra cả enum, type, range, uniqueness của host port và policy secrets. `config --quiet` không tự thực thi tất cả các business constraints trên.

### 13.2. Test acceptance cho môi trường

| Điều kiện | Kiểm chứng |
|---|---|
| Tệp được ghép đúng thứ tự | Lệnh `-f` tường minh và kiểm tra resolved model |
| Biến bắt buộc có giá trị | `${VAR:?message}` và `config --quiet` |
| Enum, boolean, integer hợp lệ | Fail-fast ở app hoặc validator CI |
| Không ghép nhầm env/override | `APP_ENV == EXPECTED_ENV` |
| Không lộ secret | Code review, secret scanning, endpoint/log contract |
| Các service trong network truy cập nhau | Smoke test `/ready` và `/work` |
| Dev/test không tranh host port | Giá trị `HOST_PORT` riêng hoặc không publish trên CI |
| Named volume không bị xóa nhầm | Project name rõ, cleanup policy |
| Thay config được áp dụng thật | Verify runtime `/config`, logs và container creation |
| Production không dùng demo secret | Chính sách release/secret source riêng |

### 13.3. Config drift: ba nguồn cần so sánh

Khi môi trường chạy sai, hãy phân biệt:

1. **Desired contract:** tài liệu và giá trị đã review trong Git/parameter store.
2. **Resolved Compose model:** kết quả `docker compose config` sau khi áp dụng môi trường shell, `--env-file` và `-f`.
3. **Actual runtime:** environment/mount/secret/health mà container đang có; có thể là container được tạo từ release trước.

Một drift phổ biến: Git đã đổi `LOG_LEVEL=INFO`, nhưng container chưa được recreate vẫn chạy `DEBUG`. Ngược lại, shell override có thể khiến resolved model không khớp file `dev.env` dù cả hai đều hợp lệ.

Đối chiếu hash/service config, image digest, thời điểm container được tạo và endpoint runtime; **không đăng công khai toàn bộ environment khi có secrets**.

## 14. Troubleshooting các lỗi nhiều môi trường

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
|---|---|---|
| Compose cảnh báo biến chưa set | Quên `--env-file` hoặc tên key sai | Dùng `${VAR:?}` cho key required, kiểm tra file nguồn |
| `config --quiet` pass nhưng API exit 2 | Type/enum/range không hợp lệ | Đọc `logs api`, sửa contract values |
| App nói `APP_ENV=dev` khi dùng test override | Ghép nhầm file env/override | Xác minh `-f`, `--env-file`, shell overrides |
| `--env-file` không làm `os.environ` có HOST_PORT | CLI file chỉ cấp interpolation | Khai báo `environment:` khi app thực sự cần biến |
| Dùng service `env_file` nhưng port không đổi như kỳ vọng | Nhầm container env với Compose interpolation | Chọn đúng nguồn và thời điểm nội suy |
| `config/dev.env` bị bỏ qua | Sai working directory hoặc path CLI | Chạy lệnh từ project root, dùng path rõ |
| Bind mount đọc nhầm file | Paths trong nhiều `-f` tính từ base file | Kiểm tra thứ tự `-f` và resolved paths |
| Tệp `compose.override.yaml` vô tình được áp dụng | Chạy `docker compose up` không chỉ định file | Dùng `-f` tường minh, xem config |
| Dev và test cùng dùng cổng 18080 | Host port không tách | Đặt `HOST_PORT` khác, preflight ports |
| DB/cache dữ liệu “biến mất” khi đổi project | Named volume mới theo project name | Xác minh Engine/project/volume cũ; không xóa data |
| Project name khác nhưng cùng DB external | Cùng endpoint/credential external | Tài liệu hóa resource external, bảo vệ dữ liệu |
| File-backed secret không đọc được | UID/GID/mode và bind behavior | Kiểm tra permission/secret mechanism, không in token |
| Password đổi trong file nhưng DB vẫn dùng password cũ | DB credential server-side chưa rotate | Quy trình rotation DB + clients, không xóa volume |
| `docker compose restart` không nhận ENV mới | Container env gắn lúc create | Apply/recreate có kiểm soát, verify runtime |
| `config --environment` lộ dữ liệu nhạy cảm trong CI log | Biến secret được dùng cho interpolation | Dùng secrets, log redaction và giới hạn quyền output |
| Dev lên được nhưng test không healthy | Read-only rootfs hoặc config khác làm app lỗi | Kiểm tra logs/health, writable paths, env |
| Production lấy image tag khác dù cùng Compose | Mutable tags hoặc nguồn image không pin | Version/digest và release manifest |
| Một người gọi `down -v` làm mất dữ liệu test | Cleanup policy không được ghi rõ | Runbook stop/backup, tránh `-v` mặc định |
| Thiếu biến mới khi release | Contract/docs không được cập nhật cùng code | Bắt buộc review + CI validation cho mọi env |
| APP_ENV trùng tên biến hệ thống của shell | Shell ưu tiên hơn env file | Kiểm tra `config --environment` private, cố định nguồn biến |

### 14.1. Bộ lệnh điều tra ít phá hủy

```bash
docker context show
docker compose version
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml ps -a

docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml logs --tail=100 api
```

Khi nghi runtime không khớp model, kết hợp `docker inspect` với container ID thực; nhớ environment trong metadata **có thể chứa giá trị nhạy cảm**, nên không dán nguyên output vào ticket công khai.

### 14.2. Phân luồng chẩn đoán nhanh

```mermaid
flowchart TD
    X["Môi trường chạy sai"]
    C{"Compose config --quiet pass?"}
    ENV["Thiếu key / interpolation / merge / path"]
    APP{"App startup /health pass?"}
    TYPE["Type, enum, env identity,<br/>secret permissions, dependency"]
    RUN{"Runtime values khớp contract?"}
    DRIFT["Shell override, container cũ,<br/>recreate, wrong Engine/project"]
    EXT{"External DB/secret/port đúng?"}
    EXTFIX["Kiểm tra network, secret source,<br/>data ownership và external resources"]
    OK["Recheck /ready, /config, /work<br/>và runbook"]
    X --> C
    C -->|"Không"| ENV --> OK
    C -->|"Có"| APP
    APP -->|"Không"| TYPE --> OK
    APP -->|"Có"| RUN
    RUN -->|"Không"| DRIFT --> OK
    RUN -->|"Có"| EXT
    EXT -->|"Không"| EXTFIX --> OK
    EXT -->|"Có"| OK
```

Sơ đồ nhắc rằng lỗi **cấu hình** và lỗi **runtime** nằm ở các tầng khác nhau: `config --quiet` chỉ kiểm tra một phần đầu, không đủ để tuyên bố stack sẵn sàng phục vụ.

## 15. Checklist trước khi bàn giao một môi trường Compose

1. **Có runbook riêng** cho dev/test/staging/prod hoặc bảng khác biệt rõ ràng.
2. **Có hợp đồng biến** với name, meaning, type, range, unit, required/default và allowed values.
3. **Ghi nguồn và owner** của mỗi biến; phân biệt CLI interpolation, container runtime, build-time và secret file.
4. **Có `example.env` không nhạy cảm** để onboarding mà không phải xin file production.
5. **Dùng `${VAR:?message}`** cho biến không được phép thiếu/rỗng.
6. **Có validation kiểu/giới hạn** ở app hoặc CI; Compose không tự kiểm enum.
7. **Quy định giá trị theo môi trường**, tránh `DEBUG=true` ở production.
8. **Chỉ rõ thứ tự `-f`** và working directory.
9. **Chỉ rõ `--env-file`** thay vì dựa vào .env ngầm.
10. **Kiểm tra shell overrides** vì có thể thắng giá trị tệp.
11. **Không nhầm CLI `--env-file` với service `env_file`**.
12. **Cấp secrets theo service**, không lưu password thật trong Git/examples.
13. **Không log nội dung secret** hoặc render public full environment.
14. **Định danh project/context/Engine** chính xác, tránh đánh nhầm production.
15. **Tách host ports và network/volume** giữa dev/test khi chạy đồng thời.
16. **Ghi tài nguyên external được dùng chung**; project name không tự tách DB external.
17. **Healthcheck và smoke test** xác minh ứng dụng nhận đúng runtime values.
18. **Ghi rõ cấu hình nào cần reload/recreate** và rollback thế nào.
19. **Có backup/migration policy** cho database stateful, không dùng `down -v` để reset sai cấu hình.
20. **CI kiểm tra mọi môi trường** mỗi khi đổi Compose, env contract hoặc app behavior.
21. **Production có image pin/secret manager/access control** được phê duyệt, không áp dụng lab.
22. **Tài liệu và cấu hình cùng release version**, có reviewer/owner và quy trình escalation.
23. **Dọn lab theo từng project**, không xóa chung host/volume bằng prune tùy tiện.
24. **Ghi bước xử lý khi validation fail**, không “bỏ điều kiện required” để chạy bằng mọi giá.

## 16. Bài tập tự kiểm tra

### Câu 1 — Vì sao file example.env chưa đủ?

Một repository có `.env.example` gồm `REQUEST_TIMEOUT_MS=5000` nhưng không mô tả đơn vị/giới hạn. Hợp đồng có đầy đủ chưa?

**Đáp án:** Chưa. Cần unit (ms hay giây), type, dải hợp lệ, required/default, nguồn/owner, sensitivity và cách kiểm chứng. Một giá trị mẫu không thay thế metadata vận hành.

### Câu 2 — --env-file có tự cấp HOST_PORT cho API?

File `config/dev.env` chứa `HOST_PORT=18080` và Compose dùng nó trong `ports` nhưng không đặt `HOST_PORT` trong `environment`. Python `os.environ.get("HOST_PORT")` có chắc nhận `18080` không?

**Đáp án:** Không. CLI `--env-file` cấp giá trị nội suy; chỉ `environment`/service `env_file` hoặc cơ chế runtime khác mới đưa key vào container.

### Câu 3 — Thứ tự ưu tiên của shell và --env-file

`dev.env` đặt `APP_ENV=dev`, shell đặt `APP_ENV=test`. Khi Compose nội suy `${APP_ENV}`, nguồn nào thường thắng?

**Đáp án:** Shell environment có ưu tiên cao hơn CLI `--env-file` trong quá trình nội suy. Cần loại bỏ override không mong muốn hoặc cố định nguồn cấu hình theo runbook.

### Câu 4 — Phân biệt :- và -

Nếu `LOG_LEVEL=` tồn tại nhưng rỗng, `${LOG_LEVEL:-INFO}` cho kết quả nào, còn `${LOG_LEVEL-INFO}`?

**Đáp án:** `:-` dùng default `INFO` khi biến thiếu **hoặc rỗng**; dấu `-` chỉ dùng default khi biến **chưa được set**, còn trường hợp rỗng sẽ giữ rỗng.

### Câu 5 — Biến required nhưng sai enum

`APP_ENV=stgae` là chuỗi không rỗng. `${APP_ENV:?required}` có báo lỗi không?

**Đáp án:** Không chỉ vì sai chính tả enum. `:?` kiểm tra thiếu/rỗng, không biết tập `dev/test/prod`. App/CI phải kiểm tra allowed values.

### Câu 6 — Ghép nhầm dev.env và test override

Với `--env-file config/dev.env -f compose.yaml -f compose.test.yaml`, `config --quiet` có thể thành công không? Vì sao app lab fail?

**Đáp án:** Có thể pass về syntax. Override đặt `EXPECTED_ENV=test` còn env file đặt `APP_ENV=dev`; app validate chúng phải bằng nhau và exit 2.

### Câu 7 — Host port conflict giữa hai project

Hai Compose projects có tên khác nhau nhưng cùng publish `127.0.0.1:18080` trên một Docker Engine. Project name đã giải quyết xung đột port chưa?

**Đáp án:** Chưa. Host port là tài nguyên chung của Engine/host; dùng cổng khác, hoặc kiến trúc gateway/routing phù hợp.

### Câu 8 — Named volume bị “mất” khi đổi project

Bạn chạy `-p env-contract-dev` rồi đổi thành `-p env-contract-new` và thấy Redis trống. Có chắc dữ liệu cũ đã bị xóa không?

**Đáp án:** Không. Compose thường tạo named volume khác theo project name. Kiểm tra volume/Engine trước, không chạy `down -v` để chữa nhầm.

### Câu 9 — env_file cấp gì?

Service có `env_file: ./config/app.env`. File đó chủ yếu phục vụ điều gì?

**Đáp án:** Nó đưa key/value vào **container environment** của service. CLI `--env-file` chủ yếu phục vụ interpolation của Compose; hai cơ chế khác phạm vi và precedence.

### Câu 10 — Vì sao test root filesystem read-only?

`compose.test.yaml` đặt `read_only: true`. App cần ghi `/tmp/upload.bin` nên test không healthy. Có nên xóa luôn read_only?

**Đáp án:** Không vội. Xác định dữ liệu ghi tạm/bền vững, cấp `tmpfs` hoặc volume đúng path và quyền. Test phát hiện giả định filesystem của app; sửa đúng nhu cầu ghi.

### Câu 11 — Đổi .env nhưng chạy docker compose restart

Bạn sửa `LOG_LEVEL` trong file env, rồi chỉ chạy `docker compose restart api`. Có bảo đảm Python nhận giá trị mới không?

**Đáp án:** Không. Container environment được thiết lập khi tạo container; restart thường giữ metadata cũ. Dùng cách apply/recreate phù hợp rồi kiểm tra runtime.

### Câu 12 — Secret trong hợp đồng

Một hợp đồng ghi đầy đủ `JWT_SIGNING_KEY=actual-long-secret` để CI dễ copy. Có đúng không?

**Đáp án:** Không. Hợp đồng nên ghi logical name, nguồn/cách cấp, scope, validation và owner; **không ghi secret thật**. CI lấy giá trị từ secret store được duyệt.

### Câu 13 — config --environment có nên gửi công khai?

Một CI job in toàn bộ `docker compose config --environment` lên log public để debug. Có an toàn không?

**Đáp án:** Không mặc định. Output có thể chứa giá trị biến nhạy cảm. Phải giới hạn truy cập, redact hoặc không ghi những nguồn nhạy cảm vào interpolation.

### Câu 14 — Thứ tự ghép file -f

Lệnh `docker compose -f compose.yaml -f compose.dev.yaml config` và `-f compose.dev.yaml -f compose.yaml` có luôn tương đương không?

**Đáp án:** Không. Merge có thứ tự, file sau có thể override file trước; relative paths cũng dựa trên base file đầu tiên. Runbook phải ghi thứ tự chính xác.

### Câu 15 — Vì sao production cần runbook riêng?

Lab dev/test đã có healthcheck, Redis và một secret demo. Có thể dùng `APP_ENV=prod` để triển khai production ngay không?

**Đáp án:** Không. Chuyển một chuỗi biến không tạo ra TLS, credential riêng, access controls, backup, image pin, observability, rollout, migration hay approval. Production cần mô hình và chính sách độc lập được kiểm chứng.

### Câu 16 — Khi nào dự án nên thay default?

Một biến trước đây optional với default `DEBUG=true`, nay muốn production luôn `false`. Cần cập nhật gì?

**Đáp án:** Cần update contract (required/default/allowed theo môi trường), env templates, Compose interpolation/runtime logic, runbook, tests, CI và kế hoạch rollout. Không chỉ sửa một dòng env rồi tin rằng container đang chạy đã nhận.

### Câu 17 — Kiểm tra configuration drift

Git đang ghi `LOG_LEVEL=INFO` nhưng `/config` của app trả `DEBUG`. Nên điều tra theo thứ tự nào?

**Đáp án:** Xác minh Engine/project, shell override, `--env-file`/`-f` đã dùng, model được render, container có bị recreate chưa, rồi app runtime. Không chia sẻ nguyên container env khi có secrets.

### Câu 18 — Dọn môi trường test có mất production data không?

Một người gọi `docker compose -p env-contract-test down -v` trên Engine đang chứa project production riêng. Có chắc an toàn không?

**Đáp án:** Không có bảo đảm tuyệt đối chỉ từ tên project. `-v` có thể xóa named volume của project test và dữ liệu test; nếu tài nguyên external/shared hoặc người vận hành chọn sai context/project thì rủi ro lớn hơn. Dùng `down` thông thường, kiểm tra mounts/external resources và backup trước khi chủ động xóa.

---

## Tài liệu tham khảo

- [Docker Docs — Environment variables in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/)
- [Docker Docs — Variable interpolation: --env-file, precedence, required/default syntax](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Compose Specification: interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Docs — Container environment và service env_file](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Docs — Environment variables precedence in containers](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Docs — Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/)
- [Docker Docs — Merge Compose files and relative path rules](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Docs — docker compose config: --quiet, --variables, --environment](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Compose top-level and predefined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/)
- [Docker Docs — Compose CLI: -p, -f, --env-file](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Docs — Using secrets with Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Networking and per-project service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Volumes and persistent data](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Control startup order using service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)

**Ghi nhớ:** quản lý nhiều môi trường không phải chỉ có ba tệp `.env` khác nhau. Hãy lưu **runbook chứa câu lệnh đầy đủ** và **hợp đồng cho từng biến** với kiểu, đơn vị, required/default, allowed values, nguồn, owner và mức nhạy cảm. Phân biệt CLI `--env-file` với service `env_file`, kiểm tra precedence của shell, ghép `-f` đúng thứ tự và dùng `${VAR:?}` cho giá trị bắt buộc. Sau `config --quiet`, vẫn cần kiểm tra enum/range và runtime thực tế. Tách project/ports/volumes cho dev và test, bảo vệ secret ngoài Git, ghi rõ quy trình production/rollback và **không dùng `down -v` để sửa sai cấu hình**.
