# Quản lý compose.yaml, tệp mẫu và tài liệu vận hành trong Git

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Bảo trì và nâng cấp  
> **Bài học:** Quản lý `compose.yaml`, tệp mẫu và tài liệu vận hành trong Git

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Git là **nguồn quản lý phiên bản cho trạng thái mong muốn** của một ứng dụng Docker Compose, nhưng **không phải nơi lưu dữ liệu runtime, mật khẩu hay bản backup**.
2. Phân loại chính xác những gì được commit: `compose.yaml`, các override có chủ đích, `.env.example`, Dockerfile, healthcheck, script kiểm tra, `README`, runbook, ADR, changelog; và những gì phải nằm ngoài Git: `.env` thật, secret values, uploaded data, database dump, container volumes.
3. Thiết kế cấu trúc repository có **cấu hình nền an toàn**, file `compose.dev.yaml` và `compose.prod.yaml` được lựa chọn bằng `-f` tường minh, tránh sự cố tự động nạp override chứa debug.
4. Dùng Git để xem, review và truy vết thay đổi cấu hình: `git status`, `git diff`, `git diff --cached`, `git log`, branch, pull request, protected branch, `CODEOWNERS`, commit/tag/release.
5. Giải thích vì sao `.gitignore` không xóa bí mật đã xuất hiện trong Git history; kết hợp `.dockerignore`, secret scanning và quy trình rotate/revoke.
6. Biến các tệp mẫu thành **hợp đồng thao tác**: có danh sách biến bắt buộc, giá trị không bí mật, hướng dẫn tạo file thật, quy tắc interpolation và ví dụ lệnh Bash/PowerShell.
7. Viết tài liệu vận hành mô tả startup, readiness, quan sát logs, thao tác dữ liệu, backup/restore, nâng cấp và rollback mà không chỉ ghi “chạy `docker compose up`”.
8. Dựng lab Python API + PostgreSQL 17 với file secret, named volume, frontend/backend network, healthcheck, smoke test và hai chế độ dev/release-preview từ cùng source Git.
9. Kiểm tra **Compose model hiệu lực** sau merge và environment interpolation, ngăn CI chấp nhận sai file/host ports/bind mounts, thay vì chỉ kiểm YAML syntax.
10. Phân biệt **rollback ứng dụng/config/image** với rollback **schema/database/dữ liệu**; xác định thông tin release cần giữ để khôi phục có trách nhiệm.

## 1. Git quản lý “desired state”, không thay Docker Engine và backup

Một Compose application có ít nhất ba lớp thông tin:

~~~mermaid
flowchart LR
    G["Git<br/>Compose, Dockerfile, templates, docs"] --> CI["CI review/validate/build"]
    CI --> IMG["Image registry<br/>digest/artifact"]
    G --> DEP["Deploy approved Compose model"]
    IMG --> DEP
    SEC["Secret provider<br/>credentials/keys"] --> DEP
    DEP --> RUN["Docker Engine<br/>containers, networks, health"]
    RUN --> DATA[("Persistent data<br/>volumes / binds / external DB")]
    DATA --> B["Backup/DR store<br/>independent lifecycle"]
~~~

**Git** giải quyết: “Cấu hình nào đã được phê duyệt?”, “Ai sửa gì?”, “Vì sao?”, “File mẫu ứng với phiên bản này là gì?”, “Cần những lệnh nào để dựng lại topology?”.

**Docker Engine/Compose** giải quyết: “Container nào đang chạy?”, “Model nào được áp dụng thực tế?”, “Network/volume/mount nào đã tạo?”, “Health status ra sao?”.

**Storage/secret/backup systems** giải quyết: “Dữ liệu cần giữ ở đâu?”, “Ai đọc được key?”, “Có snapshot/PITR/offsite backup nào?”, “Restore đã được diễn tập chưa?”.

Đặt `compose.yaml` vào Git **không** tự sao lưu PostgreSQL named volume, file người dùng hoặc một managed database ngoài Compose. Ngược lại, có backup DB mà không còn image version, schema, secrets và tài liệu restore thì thời gian phục hồi cũng có thể vượt mục tiêu.

### 1.1. Các câu hỏi phải có câu trả lời sau mỗi release

- Commit/tag/PR nào tạo ra model Compose đang chạy?
- Đã dùng đúng **tập file `-f` và thứ tự merge** nào?
- Docker Compose plugin/Engine version nào đã chạy?
- `API_IMAGE`/các service images trỏ đến **image digest** nào?
- Những environment variables nào được nội suy và source nào cung cấp chúng?
- Secrets được cấp từ provider nào, không phải raw value?
- Volumes, bind mounts và external dependencies nào chứa state quan trọng?
- Ai review sự thay đổi, đã chạy những bài test nào?
- Rollback config/image về bản trước có tương thích với DB schema hiện tại không?

Nếu không xác minh được các thông tin trên, việc rollback một Compose file từ Git chỉ là **thử lại cấu hình cũ**, chưa chắc là khôi phục an toàn.

## 2. Quy tắc commit và không commit

| Thành phần | Git? | Lý do và lưu ý |
| --- | --- | --- |
| `compose.yaml` | **Có** | Service graph, networks, volumes, healthchecks, secret *references* |
| `compose.dev.yaml` | Có nếu chỉ gồm tùy chọn dev và được review | Chọn tường minh bằng `-f`; không dùng trong prod |
| `compose.prod.yaml` | **Có** | Chính sách release, không nhúng credential |
| `.env.example`, `.env.production.example` | **Có** | Mô tả tên biến/giá trị mẫu không nhạy cảm |
| `.env`, `.env.production` thật | **Không** | Có thể chứa thông tin riêng của máy/runner, secret hoặc endpoint nhạy cảm |
| `Dockerfile`, `.dockerignore` | **Có** | Định nghĩa artifact/build context và chống vô tình copy dữ liệu |
| Source code, migrations, healthcheck scripts | **Có** | Tái tạo image và behavior |
| `README.md`, `docs/OPERATIONS.md`, `docs/adr/*` | **Có** | Thao tác, quyết định kiến trúc, trách nhiệm vận hành |
| `CHANGELOG.md`, release notes, CI policy scripts | **Có** | Lịch sử hành vi và điều kiện phát hành |
| Password, API token, private key, KMS key value | **Không** | Giữ trong secret provider hoặc nguồn được quản lý |
| Named volume/anonymous volume content | **Không** | Dữ liệu của Docker Engine, không phải Git content |
| `uploads/`, `backups/`, `*.dump` | **Không** | Có thể chứa PII/business data |
| Generated `docker compose config` có raw env | Không tự động commit | Model đã nội suy có thể chứa values nhạy cảm/host paths |
| Logs/`docker inspect` đầy đủ | Không tự động commit | Có thể lộ environment, topology và secrets |
| Image layers/tar của container | Không mặc định | Dùng registry/artifact management với provenance |
| Local editor settings | Chọn lọc | Chỉ commit cấu hình không nhạy cảm, có lợi cho cả team |

**Nguyên tắc:** Commit **định nghĩa cần tái tạo**, không commit **trạng thái sống hoặc credentials**. Với file chứa dữ liệu thực tế mà trông giống cấu hình, phải có người sở hữu dữ liệu duyệt trước khi đưa vào repo.

## 3. Thiết kế repository có cấu trúc dự đoán được

Cấu trúc tham khảo cho một ứng dụng Compose:

~~~text
compose-git-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
├── .env.example
├── .env.production.example
├── .gitignore
├── .gitattributes
├── README.md
├── CHANGELOG.md
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── scripts/
│   └── check_release_model.py
├── docs/
│   ├── OPERATIONS.md
│   ├── DATA-RECOVERY.md
│   └── adr/
│       └── 0001-compose-source-of-truth.md
└── local-secrets/
    └── db_password.txt        # LOCAL ONLY, ignored by Git
~~~

Các file `*.md`, YAML, Python/Dockerfile và tệp mẫu **được mô tả trong bài này**. Người học tự tạo những file theo nội dung minh họa; bài Knowledge này không yêu cầu tạo thêm file nào trong workspace thực của module.

### Vai trò của từng nhóm

**Cấu hình có thể triển khai:**

- `compose.yaml`: service graph và mặc định bảo mật.
- `compose.dev.yaml`: những điều chỉ dev được thêm.
- `compose.prod.yaml`: cấu hình release; không mang dev overlay vào model cuối.
- `api/Dockerfile`: image artifact có thể build/rebuild.
- `scripts/check_release_model.py`: kiểm chính sách effective model.

**Tệp mẫu:**

- `.env.example`: tên biến bắt buộc và giá trị chỉ dùng lab/dev.
- `.env.production.example`: hợp đồng đầu vào release-preview, **không chứa secret value**.

**Tài liệu vận hành:**

- `README.md`: điều kiện tiên quyết và quickstart.
- `docs/OPERATIONS.md`: startup/shutdown, health/logs, sự cố thường gặp.
- `docs/DATA-RECOVERY.md`: volume/secret, backup/restore, data loss safeguards.
- ADR: ghi nhận quyết định dài hạn và các phương án bị loại.
- `CHANGELOG.md`: thay đổi đáng chú ý của release.

**Local/runtime:**

- `local-secrets/`, `.env`, backups, logs và dữ liệu DB phải ở ngoài tracking của Git. Đường dẫn private local có thể còn trong project lab vì đã được ignore; production nên dùng provider/runner directory có ACL đúng.

## 4. Định nghĩa một Compose nền an toàn

File nền nên biểu đạt **sơ đồ service và tài nguyên tối thiểu**, không tự bật debug/interactive console, không tự mount source code và không publish DB host port.

Ví dụ khái quát:

~~~yaml
services:
  api:
    image: "${API_IMAGE:?API_IMAGE required}"
    environment:
      APP_MODE: production
      APP_DEBUG: "false"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend
  db:
    image: postgres:17-alpine
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend

volumes:
  pg_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE required}"
~~~

Điều này biểu diễn các **references**, không chứa giá trị password. Lab ở mục sau cung cấp file hoàn chỉnh, cùng code API, probe HTTP/SQL và quy trình Git.

### 4.1. Vì sao không đưa `build` vào production nền?

Một artifact release nên được build/test/scan trong CI, rồi deploy bằng image đã được xác định, ưu tiên digest khi triển khai thật. Nếu production vẫn có `build: ./api`, một lệnh `up --build` có thể thay image trên môi trường chạy bằng code của host ngoài pipeline đã kiểm chứng.

Dev overlay có thể thêm `build`, nhưng release model phải **không còn key `build`**.

### 4.2. Vì sao không để mặc định `APP_DEBUG=true`?

Nếu môi trường triển khai quên override hoặc file dev bị nạp tự động, debugger hoặc endpoint chẩn đoán có thể xuất hiện tại nơi không phù hợp. Đặt baseline `false` và chỉ bật ở file dev **được chọn tường minh** giảm rủi ro này.

### 4.3. Healthcheck cũng là hợp đồng vận hành

Healthcheck cần được lưu trong Git vì nó ảnh hưởng `up --wait`, dependency ordering và cảnh báo. Nếu thay route `/ready` nhưng quên cập nhật test, một deployment có thể unhealthy dù app còn sống.

Cần phân biệt:

- Liveness: process/service có đang phục vụ mức tối thiểu?
- Readiness: đã sẵn sàng cho request/traffic phụ thuộc?
- DB client SQL auth: credential và schema có thực sự hoạt động?
- HTTP end-to-end: caller có đi qua network/proxy tới API được không?

`pg_isready` kiểm mức sẵn sàng nhận kết nối của PostgreSQL, **không tự xác minh password/SQL schema**.

## 5. Tệp mẫu `.env.example` là hợp đồng, không phải kho mật khẩu

Một `.env.example` tốt phải trả lời:

1. Biến nào bắt buộc?
2. Có giá trị mặc định an toàn không?
3. Giá trị được dùng ở **Compose interpolation** hay đưa vào **container environment**?
4. Biến có chứa secret value hay chỉ đường dẫn tới secret file?
5. Dev, CI và production có nguồn giá trị khác nhau thế nào?
6. Khi giá trị bị thiếu thì CLI sẽ fail sớm hay âm thầm dùng rỗng?

Ví dụ:

~~~dotenv
# Artifact dev — không dùng tag này để deploy production.
API_IMAGE=compose-git-api:dev

# Chỉ là đường dẫn tới file nguồn bí mật, không phải password.
DB_PASSWORD_FILE=./local-secrets/db_password.txt

# Chỉ publish loopback trong dev overlay.
DEV_API_PORT=8088
~~~

Trong Compose:

~~~yaml
image: "${API_IMAGE:?set API_IMAGE}"
secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE}"
~~~

Cú pháp `${VAR:?message}` buộc Compose dừng interpolation nếu giá trị thiếu/rỗng, hữu ích cho cấu hình bắt buộc.

### 5.1. `.env` khác `env_file`

- `.env` và `--env-file`: nguồn biến cho CLI interpolation trong model Compose.
- `environment`: giá trị biến được đưa vào container runtime.
- `services.<name>.env_file`: có thể đưa nội dung file thành environment của container.
- `secrets`: cấp **file** vào service được chỉ định.

Đưa raw password vào `.env` rồi nội suy vào `environment.POSTGRES_PASSWORD` vẫn có thể để lộ qua environment metadata, logs và tool output. Với bí mật, ưu tiên file-backed secrets/secret manager và biến `*_FILE` khi image hỗ trợ.

### 5.2. Tệp mẫu không chứa secret giả “trông như thật”

Một chuỗi mẫu như `DB_PASSWORD=MyProdPassword123` dễ bị copy sang môi trường thật. Tốt hơn là:

~~~dotenv
# DB_PASSWORD_FILE: path do runner/secret provider cấp khi deploy
DB_PASSWORD_FILE=./local-secrets/db_password.txt
~~~

Nếu tài liệu bắt buộc cho ví dụ token, đánh dấu **local-only** và hướng dẫn tạo/rotate; không được dùng chung một token demo cho production.

### 5.3. Không commit generated environment

Đừng chạy `docker compose config` với production secrets/env rồi commit output vào `config-resolved.yaml` chỉ để “dễ audit”. Hãy lưu:

- Template/reference có kiểm duyệt trong Git.
- Manifest release có image digests và thông tin **không nhạy cảm**.
- Secret references/rotation events ở hệ thống được cấp quyền.
- CI policy pass/fail và version của tool.

Giá trị bí mật phải ở nơi có ACL và lifecycle phù hợp.

## 6. `.gitignore`, `.dockerignore`, `.gitattributes`: ba mục đích khác nhau

### 6.1. `.gitignore` ngăn vô tình track file mới

~~~gitignore
# Local interpolation values and provider-written files
.env
.env.*
!.env.example
!.env.production.example

# Persistent or sensitive runtime files
local-secrets/
uploads/
backups/
*.dump
*.sql.gz
*.key
*.pem

# Python/editor/runtime
__pycache__/
*.pyc
.DS_Store
~~~

Lưu ý:

- `.gitignore` **không bỏ track** một file đã được commit từ trước.
- Wildcards quá rộng có thể bỏ qua file mẫu quan trọng; dùng exception có chủ đích như trên.
- Nếu secret từng vào Git history, xóa file và cập nhật ignore **không thu hồi credential**; phải rotate/revoke.
- `.gitignore` là lớp tránh lỗi thao tác, **không thay secret scanning và review**.

Kiểm tra những file được track:

~~~bash
git ls-files
git status --short
git status --short --ignored
git check-ignore -v .env
git check-ignore -v local-secrets/db_password.txt
~~~

`git check-ignore` nêu quy tắc khiến file bị ignore; với file đã được track cần đối chiếu thêm `git ls-files`/`git status`. Đừng in nội dung secret vào terminal chỉ để kiểm ignore.

### 6.2. `.dockerignore` giới hạn build context

Trong `api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
local-secrets/
secrets/
uploads/
backups/
*.key
*.pem
__pycache__/
*.pyc
~~~

Nếu `build.context: ./api`, chỉ những file dưới context ấy được gửi vào build. `.dockerignore` bảo vệ riêng cho **image build**, khác `.gitignore` bảo vệ Git tracking. Một secret nằm ngoài build context chưa được copy vào image; vẫn phải kiểm Dockerfile/scripts vì code build có thể chủ động lấy secret qua network/ARG hoặc log.

### 6.3. `.gitattributes` ổn định line endings

~~~gitattributes
*.yaml text eol=lf
*.yml  text eol=lf
*.sh   text eol=lf
*.py   text eol=lf
*.md   text eol=lf
Dockerfile text eol=lf
*.ps1  text
~~~

Với YAML/Python/shell scripts, nhất quán LF thường giúp CI Linux tránh lỗi CRLF. Windows PowerShell có thể xử lý file `.ps1` theo quy ước riêng của team; cần kiểm encoding/BOM và toolchain, không dùng một quy tắc không được thử trên mọi runner.

Chú ý: chỉnh `.gitattributes` có thể tạo diff line endings lớn; hãy dùng một change riêng khi repo đã có lịch sử, tránh che lấp thay đổi nghiệp vụ.

## 7. Compose overrides, merging và rủi ro từ Git

### 7.1. Chọn file bằng `-f` tường minh

Dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Release:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Khi sử dụng `-f` tường minh, bạn biết những file nào tham gia và thứ tự merge. Không dùng tên `compose.override.yaml` cho một bộ debug/dev trên repository triển khai nếu bạn muốn ngăn nó bị CLI tự nạp khi chạy Compose không chỉ định file.

### 7.2. File prod đứng sau không tự xóa dev mounts

Ví dụ file dev thêm:

~~~yaml
services:
  api:
    build:
      context: ./api
    ports:
      - "127.0.0.1:8088:8000"
    volumes:
      - ./api/app.py:/app/app.py:ro
~~~

File prod chỉ ghi:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "false"
~~~

Chạy nhầm:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml config
~~~

có thể vẫn giữ **`build`, host port và bind mount** từ file dev. Compose merge không đơn giản “file sau ghi đè toàn bộ danh sách/objects”. Có tags `!reset`/`!override` ở phiên bản hỗ trợ nhưng production không nên dựa vào việc dọn một overlay dev đã bị nạp nhầm. **Không ghép dev file vào release model ngay từ đầu.**

### 7.3. `COMPOSE_FILE`, `COMPOSE_PROFILES`, `--env-file` và `-p`

Những yếu tố này có thể làm hai người cùng checkout một commit nhưng chạy **effective model khác**:

- `COMPOSE_FILE` có thể cung cấp tập file mặc định nếu CLI không override.
- `COMPOSE_PROFILES`/`--profile` chọn các service tùy chọn, không phải RBAC.
- `--env-file`/shell environment làm khác giá trị interpolation.
- `-p`/`COMPOSE_PROJECT_NAME` đổi tên container, network, named volume, nhưng **không tách host ports hoặc quyền Docker daemon**.
- Docker context khác đưa lệnh sang Engine khác, có thể là host production.

Tài liệu vận hành cần **lệnh chính xác** với `--env-file`, `-p`, `-f` và kiểm `docker context show`; không chỉ ghi “chạy Compose như bình thường”.

### 7.4. Chỉ xem raw YAML chưa đủ

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
~~~

`config --quiet` kiểm cấu trúc, nhưng chưa chứng minh image/build/mounts/health hoạt động. `config --format json` có thể được parser/guard kiểm tra policy **sau merge**.

## 8. Image tag, digest và tính tái tạo của một commit

Một commit chứa:

~~~yaml
image: postgres:17-alpine
~~~

là tốt hơn không khai báo gì về phiên bản, nhưng tag `17-alpine` **có thể thay đổi image digest theo thời gian**. Nếu cần rollback chính xác, release manifest nên giữ:

- Registry/repository và image digest đã triển khai.
- Source commit/tag tạo image.
- Build pipeline/test/scan/provenance record.
- Compose commit/tag và resolved non-sensitive config.
- Engine/Compose versions và target architecture khi phù hợp.
- Database engine major version và schema/migration version.

Cú pháp production thường là:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<digest-duoc-xac-minh>"
~~~

Đây là **minh họa**, digest trong dấu ngoặc là placeholder không thể chạy. Lab sau dùng `compose-git-api:release-preview` cho tiện vì không yêu cầu registry; **tag local đó không thay yêu cầu image digest của production thật**.

### 8.1. “Git tag” cũng không phải Docker image digest

Git tag xác định một revision hoặc release metadata; nó không tự cố định artifact Docker ở một registry. Có thể build hai image khác nhau từ cùng source commit do toolchain/base image/inputs khác. Khi yêu cầu khả năng tái hiện cao, cần lưu actual digest và build provenance.

### 8.2. Không đưa secrets vào build layers

Mẫu rủi ro:

~~~dockerfile
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
~~~

Credential có thể lọt image config/cache/history/logs. Nếu build thật sự cần token, dùng BuildKit build secrets và cơ chế scope/expiry phù hợp; không đưa token raw vào Git, Dockerfile hoặc `--build-arg` tùy tiện.

## 9. Tài liệu vận hành là một phần của thay đổi cấu hình

Khi thay:

~~~yaml
healthcheck:
  test: ["CMD", "python", "-c", ".../ready..."]
~~~

phải kiểm xem `README`, runbook và smoke tests có còn gọi endpoint đúng không. Khi đổi named volume target hoặc database major version, phải cập nhật **data recovery runbook**, không chỉ `compose.yaml`.

Một pull request tốt chứa **cùng lúc thay đổi cấu hình và thay đổi tài liệu bị ảnh hưởng**.

### 9.1. Mỗi tài liệu trả lời một nhóm câu hỏi

| Tài liệu | Nội dung cần giữ |
| --- | --- |
| `README.md` | Yêu cầu cài đặt, quickstart, link tới runbook, tính không-production của lab |
| `.env.example` | Contract của biến và path không nhạy cảm |
| `docs/OPERATIONS.md` | Up/down/restart, logs, health, ports, profile, chẩn đoán sự cố |
| `docs/DATA-RECOVERY.md` | Named volumes, bind paths, external stores, backup/restore, thao tác nguy hiểm |
| ADR | Quyết định kiến trúc, bối cảnh, trade-offs và phương án bị loại |
| `CHANGELOG.md` | Thay đổi có thể ảnh hưởng vận hành, migration, deprecation |
| PR template | Nêu rủi ro, evidence, rollback, secrets review, data impact |
| Release notes | Exact image digests/Compose revision, change window, compatibility |
| `CODEOWNERS` | Bên cần review khi sửa service/config/policy nhạy cảm |

### 9.2. “Runbook” cần đủ để người khác làm được

Một runbook không nên chỉ chứa:

~~~text
Run docker compose up.
Check if service works.
~~~

Nó phải nêu **working directory, Docker context, exact file list/env file/project name, preflight, health checks, expected output, error handling, timeout, data backup và rollback**. Lệnh nào có thể xóa dữ liệu phải có cảnh báo.

### 9.3. Giữ docs gần code, nhưng không trộn dữ liệu nhạy cảm

Docs có thể ghi secret *identifier* (`db_password`), đường dẫn logic (`/run/secrets/db_password`), owner và cách xin cấp quyền. Không ghi giá trị mật khẩu, token, dump của production, private key hoặc tài liệu incident có PII trực tiếp vào repo.

## 10. Vòng đời thay đổi và review có kiểm soát

~~~mermaid
flowchart TD
  A["Issue / yêu cầu nâng cấp"] --> B["Branch + chỉnh Compose/templates/docs"]
  B --> C["git diff + secret scan + config checks"]
  C --> PR["Pull request + owner review"]
  PR --> D{"CI, policy và docs pass?"}
  D -->|"Không"| FIX["Sửa code/config/docs"]
  FIX --> C
  D -->|"Có"| MERGE["Merge protected branch"]
  MERGE --> BUILD["Build/test image + lưu digest"]
  BUILD --> DEP["Deploy đúng context/project/model"]
  DEP --> SMOKE{"Health + HTTP/SQL checks?"}
  SMOKE -->|"Fail"| RB["Runbook rollback/incident"]
  SMOKE -->|"Pass"| TAG["Release notes, tag và record"]
~~~

### 10.1. Trình tự Git hữu ích

~~~bash
git status --short
git switch -c docs/compose-operations
git diff -- compose.yaml compose.dev.yaml compose.prod.yaml
git diff --check
git add compose.yaml compose.dev.yaml compose.prod.yaml \
  .env.example .env.production.example README.md \
  docs/OPERATIONS.md docs/DATA-RECOVERY.md
git diff --cached --check
git diff --cached --stat
git diff --cached
git commit -m "docs(compose): document managed configuration and operations"
~~~

Đây là ví dụ trên một repository đã khởi tạo và có các file thực tương ứng. **Không copy lệnh `git add` một cách máy móc** nếu dự án có tệp chứa secret: xem `git diff --cached` và `git ls-files` để xác minh chính xác những gì sẽ commit.

### 10.2. Mỗi PR nên có bằng chứng

- Kết quả `docker compose config --quiet` với từng tập file hỗ trợ.
- Policy kiểm model cuối sau merge.
- Smoke test API và DB authentication, nếu ảnh hưởng runtime.
- Đường dẫn tới docs được cập nhật.
- Thay đổi image digest/DB schema và compatibility assessment.
- Dữ liệu nào có thể bị mất hoặc thay mount.
- Các bước rollback với giới hạn rõ.
- Secret scan và kiểm không track `.env`/key/dumps.

### 10.3. Branch protection và `CODEOWNERS`

Ở hệ thống host Git hỗ trợ, dùng protected branches, required status checks, approval, least privilege và secret scanning. Một file `CODEOWNERS` có thể yêu cầu review từ nhóm platform/security khi sửa `compose*.yaml`, `scripts/check_*`, ops docs hoặc release settings, **nhưng điều kiện enforcement phụ thuộc cấu hình branch protection của nền tảng Git**. File trong repo một mình chưa phải cơ chế ép người khác xin quyền.

### 10.4. Commit nhỏ, bối cảnh đủ

Một PR đổi DB major version, data mount target, healthcheck, network, credentials và logging cùng lúc rất khó review. Hãy chia theo compatibility/migration plan khi phù hợp; với thay đổi không thể tách, ghi rõ dependency và test order.

## 11. Những rủi ro không được giải quyết chỉ bằng version control

| Rủi ro | Git làm được gì | Cần thêm điều gì |
| --- | --- | --- |
| Đổi sai Compose YAML | Diff/history/review | CI model guard và runtime smoke |
| Secret đã commit | Biết revision nguồn lộ | Revoke/rotate, xử lý history/mirrors/logs |
| Data volume bị xóa | Ghi lại volume key | Offsite backup, restore test |
| Image tag trỏ digest khác | Ghi tag | Registry digest/provenance |
| Sai Docker context | Docs ghi đích mong muốn | RBAC, approval, preflight context |
| DB migration không backward-compatible | Migration code/version | Expand-contract, data backup, recovery plan |
| Config có nhưng không ai biết chạy | README/runbook | Diễn tập operations theo chu kỳ |
| CI runner có Docker socket quá rộng | Review pipeline | Runner isolation và daemon access policy |
| Rollback image nhưng schema không tương thích | Git lấy lại file cũ | Compatibility matrix và schema recovery |
| External SaaS đổi contract | Review integration docs | Provider monitoring/export/owner |

## 12. Lab: lưu cấu hình Compose và tài liệu cùng một revision Git

Lab tự chứa dưới đây dùng hai service lõi và hai service kiểm thử tùy chọn:

| Service | Image/cơ chế | Tài nguyên | Mục đích |
| --- | --- | --- | --- |
| `db` | `postgres:17-alpine` | Named volume `pg_data`, secret `db_password`, backend network, healthcheck | Dữ liệu SQL có persistence |
| `api` | Python 3.12 Alpine, non-root | Frontend/backend networks, healthcheck; dev mới có source bind và host port | API minh họa hai môi trường |
| `smoke` | `python:3.12-alpine` | Frontend network, test profile | HTTP readiness + debug endpoint policy |
| `db-smoke` | `postgres:17-alpine` | Backend network, DB secret, test profile | SQL authentication thực |

Môi trường **dev** được phép source bind/read-only, build tại máy và publish loopback `127.0.0.1:8088`. Môi trường **release-preview** chỉ chạy image đã build, không có `build`, source bind hoặc published host ports trong effective model. Smoke test của release chạy trong Docker network.

### 12.1. Chuẩn bị thư mục

~~~text
compose-git-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
├── .env.example
├── .env.production.example
├── .gitignore
├── .gitattributes
├── README.md
├── CHANGELOG.md
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── scripts/
│   └── check_release_model.py
├── docs/
│   ├── OPERATIONS.md
│   ├── DATA-RECOVERY.md
│   └── adr/
│       └── 0001-compose-source-of-truth.md
└── local-secrets/
    ├── db_password.txt                 # ignored
    └── preview_db_password.txt         # ignored
~~~

Bash/Zsh, chạy từ thư mục workspace dành cho lab:

~~~bash
mkdir -p compose-git-lab/api compose-git-lab/scripts
mkdir -p compose-git-lab/docs/adr compose-git-lab/local-secrets
cd compose-git-lab
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-git-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-git-lab\scripts | Out-Null
New-Item -ItemType Directory -Force compose-git-lab\docs\adr | Out-Null
New-Item -ItemType Directory -Force compose-git-lab\local-secrets | Out-Null
Set-Location compose-git-lab
~~~

Sau khi tạo các file mẫu trong các mục kế tiếp, mới chạy `Copy-Item .env.example .env` hoặc `cp .env.example .env`.

### 12.2. Tạo password file **chỉ cho lab**

Bash/Zsh:

~~~bash
umask 077
printf '%s' 'git-compose-dev-only-not-production' \
  > local-secrets/db_password.txt
printf '%s' 'git-compose-preview-only-not-production' \
  > local-secrets/preview_db_password.txt

chmod 0700 local-secrets
chmod 0644 local-secrets/db_password.txt
chmod 0644 local-secrets/preview_db_password.txt
~~~

Mode `0644` cho file trong **thư mục host `0700`** là lựa chọn phục vụ lab Docker Compose file-backed secrets và các process chạy UID khác trên container. Nó **không phải security baseline production**: file có thể đọc bởi nhiều UID trong container đã được mount và sẽ nguy hiểm nếu bị chuyển sang directory có traversal rộng. Trong production dùng secret provider hoặc ACL/group/UID mapping được thiết kế và kiểm tra đúng Engine.

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'local-secrets\db_password.txt'),
  'git-compose-dev-only-not-production',
  (New-Object System.Text.UTF8Encoding($false))
)

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'local-secrets\preview_db_password.txt'),
  'git-compose-preview-only-not-production',
  (New-Object System.Text.UTF8Encoding($false))
)

icacls .\local-secrets
~~~

Lệnh PowerShell chỉ **tạo file không BOM và xem ACL**; quyền Windows/NTFS không mặc nhiên riêng tư. Phải giới hạn source directory theo account/runner phù hợp khi dùng bí mật thật. Không cấp `Everyone:FullControl` để sửa một lỗi bind.

## 13. Tạo Python API và Dockerfile có thể tái tạo

### 13.1. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

Tệp này **không chứa mật khẩu hoặc `COPY` một thư mục secret**. API chạy non-root và code nằm trong image. Lab dùng tag `python:3.12-alpine` để thuận tiện; release thật cần quy trình đánh giá image/digest, cập nhật bảo mật và provenance.

### 13.2. `api/.dockerignore`

~~~dockerignore
.git
.env
.env.*
local-secrets/
secrets/
backups/
uploads/
*.pem
*.key
__pycache__/
*.pyc
~~~

Với `build.context: ./api` của dev overlay, chỉ file trong context được gửi tới builder. Nếu sau này chuyển context thành `.` hoặc thêm `COPY . .`, phải kiểm lại phạm vi để không gửi secret, dumps và upload data vào image.

### 13.3. `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_MODE = os.getenv("APP_MODE", "production").lower().strip()
APP_DEBUG = os.getenv("APP_DEBUG", "false").lower().strip() in {
    "1", "true", "yes", "on"
}
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))

if APP_MODE in {"production", "staging"} and APP_DEBUG:
    raise RuntimeError("Debug must be disabled for protected environments")


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def json_reply(self, status, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            return self.json_reply(200, {"live": True})

        if self.path == "/ready":
            ready = db_tcp_ready()
            return self.json_reply(
                200 if ready else 503,
                {"ready": ready, "dbTcpReachable": ready},
            )

        if self.path == "/debug/config" and APP_DEBUG:
            return self.json_reply(
                200, {"environment": APP_MODE, "debug": True}
            )

        if self.path == "/":
            return self.json_reply(
                200, {"service": "api", "message": "hello"}
            )

        return self.json_reply(404, {"error": "not found"})


if __name__ == "__main__":
    print(
        f"API starting: mode={APP_MODE}, debug={APP_DEBUG}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Giải thích:** API bind `0.0.0.0:8000` bên trong container để test container cùng frontend network truy cập bằng `api:8000`. Nó không có host port ở base/production; dev overlay mới publish loopback. Endpoint `/debug/config` chỉ trả flag không nhạy cảm và **phải là HTTP 404 trong release-preview**.

`/ready` chỉ thử TCP tới PostgreSQL, không chứng minh login SQL/schema thành công. `db-smoke` thực hiện phép kiểm này riêng. Nếu một ngày app thực sự đọc/ghi DB, hãy cấp credential riêng với role tối thiểu, không dùng mặc nhiên superuser credential khởi tạo cho mọi API replica.

## 14. `compose.yaml` nền: những gì phải được version-control

~~~yaml
name: compose_git_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: "${API_IMAGE:?set API_IMAGE}"
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    environment:
      APP_MODE: production
      APP_DEBUG: "false"
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    environment:
      EXPECT_DEBUG: "false"
    command:
      - python
      - -c
      - |
        import json
        import os
        import urllib.error
        import urllib.request

        BASE = "http://api:8000"

        def call(path):
            try:
                with urllib.request.urlopen(BASE + path, timeout=5) as response:
                    return response.status, json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read().decode("utf-8"))

        status, ready = call("/ready")
        assert status == 200 and ready.get("ready") is True
        status, payload = call("/")
        assert status == 200 and payload.get("message") == "hello"

        status, debug = call("/debug/config")
        expected = os.environ.get("EXPECT_DEBUG", "false") == "true"
        if expected:
            assert status == 200 and debug.get("debug") is True
        else:
            assert status == 404, "debug endpoint must not exist in release"

        print("PASS: HTTP API, readiness, debug policy")
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c 'SELECT current_database();')"
        test "$$result" = "appdb"
        echo "PASS: authenticated PostgreSQL SQL test"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE}"
~~~

### 14.1. Đọc cấu hình qua Git contract

- `db` dùng named volume `pg_data` gắn tại `/var/lib/postgresql/data` cho **PostgreSQL 17**. Khi nâng major version cần xem lại data layout và migration/upgrade; không chỉ đổi tag.
- File password được Compose mount tại `/run/secrets/db_password`. `POSTGRES_PASSWORD_FILE` là **file path**, không phải secret value.
- `api` ở cả frontend/backend nhưng **không có** `ports`, `build`, source bind hoặc debug=true trong base.
- `api` non-root, root filesystem read-only, có `tmpfs: /tmp` và capability restrictions.
- `db-smoke` ở backend và được cấp DB secret, `smoke` ở frontend và **không được cấp DB secret**.
- `profiles: ["test"]` không chạy test services mặc định. Profiles là workflow selector, **không phải cơ chế quyền truy cập**.
- `backend.internal: true` phân tách network theo semantics Docker hỗ trợ; không thay application auth hoặc firewall giữa containers cùng backend.
- `depends_on: condition: service_healthy` sắp thứ tự start theo health, không đảm bảo ứng dụng không lỗi sau đó.
- `db` không publish host port 5432. Không thêm `5432:5432` chỉ để chạy SQL smoke trong network.

### 14.2. Template và phần bị loại khỏi Git

File `compose.yaml` **chỉ chứa references** tới image/tag và nguồn secret. Giá trị `.env` thật hoặc secret source file **không được commit**. Một thành viên mới lấy repo + làm theo docs có thể tạo một stack lab mà không cần nhận mật khẩu production.

## 15. Dev/prod overlays và tệp mẫu đi cùng revision

### 15.1. `compose.dev.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_MODE: development
      APP_DEBUG: "true"
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${DEV_API_PORT:-8088}:8000"

  smoke:
    environment:
      EXPECT_DEBUG: "true"
~~~

Dev cho phép build local, bind đúng một file code read-only và publish API trên host loopback. Sửa file Python trên host **không tự bảo đảm reload**; app server này không có watcher, nên cần restart/recreate cho code mới được import. Production **không được ghép** file này.

### 15.2. `compose.prod.yaml`

~~~yaml
services:
  db:
    restart: unless-stopped
    stop_grace_period: 30s

  api:
    environment:
      APP_MODE: production
      APP_DEBUG: "false"
    restart: unless-stopped
    stop_grace_period: 20s

  smoke:
    environment:
      EXPECT_DEBUG: "false"
~~~

Prod overlay không có nhiệm vụ loại bỏ dev binds/ports vì **dev overlay không được tham gia release file list**. Nó chỉ bổ sung runtime policy. `restart: unless-stopped` không thay HA, orchestration, backup hay việc nâng cấp DB có kiểm soát.

### 15.3. `.env.example`

~~~dotenv
# Local development image
API_IMAGE=compose-git-api:dev

# Path to a local file source; password value is NOT stored here
DB_PASSWORD_FILE=./local-secrets/db_password.txt

# Dev overlay only
DEV_API_PORT=8088
~~~

### 15.4. `.env.production.example`

~~~dotenv
# Local release-preview artifact, not a production registry digest
API_IMAGE=compose-git-api:release-preview

# File source; in real production, CI/provider provisions a protected path
DB_PASSWORD_FILE=./local-secrets/preview_db_password.txt
~~~

`.env.production.example` **không tạo secret source** và không bảo đảm production credential được bảo vệ: nó chỉ là hợp đồng tên biến. Production thật thường nhận image digest, secret path, credentials/access policy và environment data từ release system/secret provider.

### 15.5. Vì sao cùng repo dùng nhiều environment mà không trộn state?

Dev và release-preview sẽ được chạy với **hai project names** khác nhau:

~~~text
compose_git_dev
compose_git_preview
~~~

Nhờ tên project, các named volumes theo Compose thường có tên khác nhau. Tuy nhiên cả hai vẫn nằm trên **cùng Docker Engine** trong lab; `-p` không cô lập Docker daemon privileges hoặc host TCP port namespace, và external volume/`name:` cố định có thể phá isolation.

Mỗi môi trường cũng có **password source file khác**. Không tái sử dụng production credentials cho dev/CI.

## 16. Quickstart DEV: từ Git checkout đến HTTP/SQL smoke

### 16.1. Chuẩn bị đúng file đã được tạo

Bash/Zsh:

~~~bash
cp .env.example .env
docker context show
docker compose version
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
docker context show
docker compose version
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml config --quiet
~~~

**Kiểm tra Docker context trước khi chạy:** Nếu trỏ tới Engine từ xa hoặc production, không khởi động stack dev. Lựa chọn file `-f` và env path có chủ đích quan trọng hơn việc nhớ một lệnh ngắn.

### 16.2. Build và khởi động dev

Bash/Zsh:

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 90 db api
~~~

PowerShell:

~~~powershell
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml up -d --build --wait --wait-timeout 90 db api
~~~

`--wait`/`--wait-timeout` cần Compose plugin hỗ trợ. Với plugin không hỗ trợ, dùng `up -d` và polling theo deadline, sau đó kiểm health state. Không tự coi `up` exit 0 là SQL auth đã pass.

### 16.3. HTTP từ host

Bash:

~~~bash
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
curl -fsS http://127.0.0.1:8088/debug/config
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
Invoke-RestMethod http://127.0.0.1:8088/debug/config
~~~

Kỳ vọng `/debug/config` trả HTTP 200 và:

~~~json
{"environment":"development","debug":true}
~~~

Đây là endpoint mô phỏng có chủ đích, **không chứa secrets**, vẫn chỉ phù hợp local dev. Host loopback không thay application auth trong hệ thống thật.

### 16.4. Smoke tests chỉ được chạy khi yêu cầu

Bash/Zsh:

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

PowerShell:

~~~powershell
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml --profile test run --rm --no-deps smoke
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml --profile test run --rm --no-deps db-smoke
~~~

Kỳ vọng:

~~~text
PASS: HTTP API, readiness, debug policy
PASS: authenticated PostgreSQL SQL test
~~~

`--no-deps` chỉ hợp lý sau khi core `db`/`api` đã start và healthy; đừng dùng nó nếu muốn Compose tự khởi động dependencies từ trạng thái trống.

### 16.5. Xác minh file secret không bị Git track

~~~bash
git status --short --ignored
git ls-files
git check-ignore -v local-secrets/db_password.txt
~~~

Một file được ignore không có nghĩa đã mã hóa hoặc bảo vệ khỏi account có quyền Docker/host. Với secret thật vẫn cần access control/rotation.

### 16.6. Dừng DEV không xóa volume

Bash/Zsh:

~~~bash
docker compose --env-file .env \
  -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

PowerShell:

~~~powershell
docker compose --env-file .env -p compose_git_dev -f compose.yaml -f compose.dev.yaml down
~~~

`down` thông thường giữ named volume. **Không dùng `down -v` để “dọn sạch” nếu còn dữ liệu cần giữ**.

### 16.7. Khởi tạo Git và commit lần đầu cho thư mục lab

Sau khi đã tạo đầy đủ các file được liệt kê trong mục 12–15 và tài liệu/scripts ở các mục 18–23, nếu thư mục `compose-git-lab` **chưa là repository Git**, hãy khởi tạo và chỉ stage những file nguồn đã review:

~~~bash
git init
git add compose.yaml compose.dev.yaml compose.prod.yaml \
  .env.example .env.production.example .gitignore .gitattributes \
  README.md CHANGELOG.md api/Dockerfile api/.dockerignore api/app.py \
  scripts/check_release_model.py docs/OPERATIONS.md \
  docs/DATA-RECOVERY.md docs/adr/0001-compose-source-of-truth.md

git status --short
git diff --cached --check
git diff --cached --name-only
git diff --cached
git check-ignore -v local-secrets/db_password.txt
git commit -m "chore(compose): version configuration templates and operations"
~~~

Nếu thư mục đã có repository Git, **không cần chạy `git init`**; tạo branch và review diff theo workflow của nhóm. Lệnh stage tường minh tránh vô tình thêm `.env` thật hoặc `local-secrets`. Hãy kiểm `git diff --cached` **trước khi commit**, đặc biệt với bất kỳ file nào chứa URL riêng tư, token, dữ liệu cá nhân hoặc database dump. Việc commit vẫn có thể bị chặn bởi pre-commit/CI secret scanning và quy trình review của tổ chức.

## 17. Release-preview: chỉ dùng image có sẵn, không nạp file dev

### 17.1. Tạo artifact local để mô phỏng CI build

~~~bash
docker build -t compose-git-api:release-preview ./api
~~~

Dòng này build image **cho lab**, không phải deployment production. Trong pipeline thật, image phải được build/test/scan, push registry, ghi digest và promotion theo quyền được cấp. Một local tag có thể bị overwrite, không đủ để rollback có tính xác định.

### 17.2. Chuẩn bị env mẫu riêng

Bash:

~~~bash
cp .env.production.example .env.production
~~~

PowerShell:

~~~powershell
Copy-Item .env.production.example .env.production
~~~

File `.env.production` được ignore. `DB_PASSWORD_FILE` trong đây **chỉ chứa đường dẫn** tới source file local demo. Production thật cần runner/secret provider cấp file phù hợp, không ghi password vào env.

### 17.3. Kiểm config rồi start

Bash/Zsh:

~~~bash
docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  up -d --wait --wait-timeout 90 db api
~~~

PowerShell:

~~~powershell
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml config --quiet
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml up -d --wait --wait-timeout 90 db api
~~~

**Không dùng `--build`** và không thêm `-f compose.dev.yaml` khi chạy release-preview. Nếu image local chưa tồn tại, lệnh có thể thử pull theo cấu hình Engine/Compose và thất bại; điều đó tốt hơn việc âm thầm build artifact khác trên môi trường triển khai.

### 17.4. Chạy test trong Docker network

Bash/Zsh:

~~~bash
docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

PowerShell:

~~~powershell
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml --profile test run --rm --no-deps smoke
docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml --profile test run --rm --no-deps db-smoke
~~~

Kỳ vọng HTTP/SQL tests pass nhưng **`/debug/config` trả 404** trong release-preview. Không có host published port, vì `smoke` được nối trực tiếp vào `frontend` Docker network và gọi `http://api:8000`.

### 17.5. Phân biệt release-preview và môi trường thật

Release-preview trên cùng máy là cách thực hành cấu hình **không có dấu vết dev**. Nó không thay thiết kế production ingress, TLS, secret manager, backup, monitoring, container image digest, RBAC hoặc host isolation.

**Không được quảng bá file lab này thành mẫu triển khai production không cần kiểm duyệt.**

## 18. CI guard: kiểm effective Compose model, không chỉ YAML syntax

### 18.1. Một số invariants release-preview

Với lab này, release model phải:

- Có các services `api`, `db`, `smoke`, `db-smoke`.
- Không có `build`, `develop.watch`, bind mount, Docker socket mount.
- Không có host published `ports` trong release-preview.
- Không có `privileged`, `cap_add`, `network_mode: host`, `pid: host`, interactive TTY/stdin.
- API có `APP_MODE=production`, `APP_DEBUG=false`, `read_only=true`.
- Không có `--reload`, debugger options trong `command`/`entrypoint`.
- Image references đã được cung cấp.
- Database vẫn có named volume và file-backed secret.
- Policy phải **fail closed** khi model thiếu/sai định dạng hoặc chứa thứ không được phê duyệt.

Trong production thật, có thể có proxy cần host port và bind config/certificate read-only. Khi đó phải dùng **allowlist chặt theo service và target**, không bỏ tất cả kiểm tra.

### 18.2. File `scripts/check_release_model.py`

~~~python
#!/usr/bin/env python3
"""Fail closed on development-only artifacts in resolved Compose JSON."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"FAIL invalid Compose JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services")
if not isinstance(services, dict):
    print("FAIL services must be a mapping", file=sys.stderr)
    sys.exit(2)

errors = []
required = {"api", "db", "smoke", "db-smoke"}
for missing in sorted(required - set(services)):
    errors.append(f"missing service: {missing}")

def as_text(value):
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(map(str, value))
    return str(value)

def enabled(value):
    return as_text(value).lower().strip() in {"true", "1", "yes", "on"}

for name, service in services.items():
    if not isinstance(service, dict):
        errors.append(f"{name}: invalid service object")
        continue

    if "build" in service:
        errors.append(f"{name}: build not allowed at release deploy")
    if "develop" in service:
        errors.append(f"{name}: develop/watch not allowed")
    if not service.get("image"):
        errors.append(f"{name}: image reference missing")
    if service.get("ports"):
        errors.append(f"{name}: host ports forbidden in lab release-preview")
    if service.get("cap_add"):
        errors.append(f"{name}: extra capabilities not reviewed")
    if service.get("network_mode") == "host":
        errors.append(f"{name}: host network not allowed")
    if service.get("pid") == "host":
        errors.append(f"{name}: host PID namespace not allowed")

    for field in ("privileged", "stdin_open", "tty"):
        if enabled(service.get(field, False)):
            errors.append(f"{name}: forbidden {field}")

    for field in ("command", "entrypoint"):
        value = as_text(service.get(field)).lower()
        for flag in ("--reload", "--inspect", "debugpy", "pdb"):
            if flag in value:
                errors.append(f"{name}: {field} contains {flag}")

    env = service.get("environment") or {}
    if not isinstance(env, dict):
        errors.append(f"{name}: environment must be normalized mapping")
        env = {}
    for key, value in env.items():
        if any(x in key.upper() for x in ("DEBUG", "RELOAD")) and enabled(value):
            errors.append(f"{name}: {key} enabled")

    for mount in service.get("volumes") or []:
        if not isinstance(mount, dict):
            errors.append(f"{name}: volume should be normalized object")
            continue
        src = as_text(mount.get("source"))
        dst = as_text(mount.get("target"))
        if mount.get("type") == "bind":
            errors.append(f"{name}: bind mount forbidden: {dst}")
        if "/var/run/docker.sock" in (src + " " + dst):
            errors.append(f"{name}: Docker socket forbidden")

api = services.get("api", {})
if isinstance(api, dict):
    env = api.get("environment") or {}
    if not isinstance(env, dict):
        env = {}
    if as_text(env.get("APP_MODE")).lower() != "production":
        errors.append("api: APP_MODE must be production")
    if as_text(env.get("APP_DEBUG")).lower() not in ("false", "0"):
        errors.append("api: APP_DEBUG must be false")
    if api.get("read_only") is not True:
        errors.append("api: read_only must be true")

if errors:
    for msg in errors:
        print("BLOCK: " + msg, file=sys.stderr)
    sys.exit(1)

print("PASS: release-preview Compose model guardrails")
~~~

### 18.3. Chạy guard đúng model

Bash/Zsh:

~~~bash
set -o pipefail

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

Kỳ vọng:

~~~text
PASS: release-preview Compose model guardrails
~~~

`set -o pipefail` giúp pipeline trả non-zero nếu `docker compose config` lỗi thay vì chỉ tin kết quả parser cuối. Trong CI, nên dùng shell strict mode, kiểm đủ producer/consumer statuses và không in toàn bộ JSON có thể chứa env/host paths nhạy cảm.

PowerShell:

~~~powershell
$json = docker compose --env-file .env.production -p compose_git_preview -f compose.yaml -f compose.prod.yaml config --format json
if ($LASTEXITCODE -ne 0) { throw "Compose config failed" }
$json | py -3 scripts/check_release_model.py
if ($LASTEXITCODE -ne 0) { throw "Release model policy failed" }
~~~

### 18.4. Negative test: cố ý trộn file dev nhưng **không deploy**

Bash:

~~~bash
set -o pipefail

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

Kỳ vọng **exit code khác 0** vì dev overlay vẫn mang `build`, host port và bind source, dù prod overlay đứng cuối và ghi lại `APP_DEBUG=false`.

Không chạy `up` với model trộn sai này chỉ để chứng minh lỗi: việc kiểm `config | guard` đã đủ mà không khởi tạo container nguy hiểm.

### 18.5. Tại sao `grep APP_DEBUG=false` không đủ?

Vì một model có thể có debug=false nhưng vẫn chứa:

- Bind `./api/app.py:/app/app.py`.
- Published host port tới API.
- Build từ mã nguồn chưa được test/promote.
- Docker socket mount hay quyền container mở rộng.
- Secret mounts/`env_file` ngoài policy.

Kiểm **normalized model dưới dạng JSON**, không chỉ chuỗi trong raw YAML. Script mẫu là nền tảng có thể mở rộng thành policy engine và các rules theo môi trường.

## 19. Git review: ví dụ một thay đổi thường gặp

Giả sử yêu cầu nâng API phiên bản mới, healthcheck vẫn gọi `/ready` nhưng có thêm biến `DB_PORT`, đồng thời đổi đường dẫn file secret.

Một PR cần xem:

~~~text
M compose.yaml
M .env.example
M .env.production.example
M docs/OPERATIONS.md
M docs/DATA-RECOVERY.md
M CHANGELOG.md
M scripts/check_release_model.py (nếu policy thay đổi)
~~~

Nếu chỉ có `M compose.yaml` nhưng contract variables/runbook chưa được review, PR có thể **hợp lệ về YAML mà không deploy/vận hành được**.

### 19.1. Lệnh rà soát một PR

~~~bash
git status --short
git diff --check
git diff -- compose.yaml .env.example .env.production.example
git diff -- docs/OPERATIONS.md docs/DATA-RECOVERY.md CHANGELOG.md
git diff --cached
~~~

Các lệnh diff chỉ đọc Git metadata/file version trong repository bạn đang làm việc. **Không in raw secret từ `.env` hoặc secret files**; chúng phải được ignore và không được track.

### 19.2. Review checklist ngắn

- Có thêm/bớt service, port, secret, network, named volume hay bind mount không?
- Runtime model dev/prod sau merge có như dự kiến không?
- Environment variables mới có xuất hiện trong template và docs?
- Dockerfile/build context/image digest có bị thay đổi?
- Migration/DB version có backwards compatibility không?
- Healthcheck có đang kiểm route/port thật?
- Smoke tests bao phủ hành vi mới và fail đúng khi lỗi?
- Operational docs có được cập nhật với lệnh exact?
- RPO/RTO/backup/restore bị tác động không?
- Có dữ liệu hoặc credential nào vào Git staging?
- Quyền review và CI checks có đầy đủ theo policy không?

### 19.3. Commit message có ý nghĩa

Ví dụ:

~~~text
feat(compose): add api readiness healthcheck
docs(ops): document DB secret rotation runbook
fix(compose): avoid publishing database port
chore(release): pin approved api image digest
docs(adr): record separation of dev and prod overlays
~~~

Không cần một chuẩn commit bắt buộc cho mọi tổ chức, nhưng nên có định dạng giúp truy vết release notes và liên kết issue/PR.

## 20. Một README hữu ích cho người mới và người trực vận hành

File `README.md` trong lab có thể bắt đầu như sau:

~~~markdown
# Compose Git Lab

## Phạm vi
Ứng dụng học tập Docker Compose: Python API, PostgreSQL,
named volume, secret file, frontend/backend network, healthchecks.
Không dùng với dữ liệu hay credentials production.

## Điều kiện
Docker Engine/Desktop, Docker Compose plugin, Git và terminal.
Bash/Zsh hoặc PowerShell, thêm Python 3 trên host để chạy policy.

## Quickstart dev
1. Tạo secret lab trong local-secrets/ (theo tài liệu hướng dẫn).
2. Sao chép .env.example thành .env và kiểm tra giá trị.
3. Kiểm tra docker context show.
4. Chạy lệnh cấu hình với -f compose.yaml -f compose.dev.yaml.
5. Chạy up -d --build --wait với project compose_git_dev.
6. Chạy smoke và db-smoke profile test.
7. Gọi http://127.0.0.1:8088/ready.

## Release-preview
1. Build image local compose-git-api:release-preview.
2. Tạo .env.production từ .env.production.example.
3. Chạy config + JSON guard với base + prod file.
4. Chạy up -d --wait với project compose_git_preview, KHÔNG --build.
5. Chạy smoke và db-smoke trên Docker network; debug phải 404.

## Dữ liệu và secrets
Database ở named volume pg_data theo project.
Giá trị password chỉ nằm ở file nguồn bị Git ignore.
Không chạy down -v nếu chưa chấp nhận mất dữ liệu.

## Tài liệu tham chiếu
docs/OPERATIONS.md
docs/DATA-RECOVERY.md
docs/adr/0001-compose-source-of-truth.md
CHANGELOG.md
~~~

**Tại sao README không sao chép hàng chục trang runbook?** README giúp tìm đường và quickstart; runbook chứa thao tác chi tiết có rủi ro. Nếu đổi tên service/port/env file, cần cập nhật **cả hai hoặc điều chỉnh để tránh nội dung trùng bất nhất**.

## 21. File `docs/OPERATIONS.md`: runbook vận hành có thể thực thi

Một runbook đáng tin phải có **ngữ cảnh, lệnh, điều kiện đạt, dấu hiệu lỗi và cách khôi phục**. Ví dụ rút gọn cho lab:

~~~markdown
# Operations Runbook — Compose Git Lab

## Owner và phạm vi
Application: compose-git-lab
Technical owner: platform/app team được chỉ định trong hệ thống nội bộ
Environment: dev hoặc isolated release-preview
Không dùng dữ liệu hoặc secret production thật trong lab.

## Preflight bắt buộc
- Đang ở đúng repository/commit/release artifact?
- docker context show có trỏ đúng Docker Engine?
- Đã chọn đúng --env-file, -p, tập -f và thứ tự?
- .env thật có nằm ngoài Git? secret source đã được cấp ACL?
- Không thêm compose.dev.yaml vào lệnh release?

## DEV
docker compose --env-file .env -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml config --quiet
docker compose --env-file .env -p compose_git_dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 90 db api

HTTP: http://127.0.0.1:8088/ready
Chạy profile test: smoke + db-smoke.

## RELEASE-PREVIEW
Trước hết: kiểm config --quiet, config --format json | policy.
docker compose --env-file .env.production -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  up -d --wait --wait-timeout 90 db api

Không dùng --build và không chọn file dev.
Chạy smoke (debug 404) và db-smoke theo profile test.

## Observe
docker compose [các tham số môi trường như trên] ps -a
docker compose [các tham số môi trường như trên] logs \
  --timestamps --tail=100 api db

Nếu unhealthy, phân biệt:
- DB chưa sẵn sàng
- API không truy cập TCP db:5432
- debug policy sai hoặc image không đúng
- wrong network/secret/mount permissions

## Stop
docker compose [đúng tham số môi trường] down

Lệnh down thông thường giữ named volume.
CẤM dùng down -v khi chưa xác nhận dữ liệu có thể xóa.

## Rollback
Xác minh image digest/Compose release trước và schema compatibility.
Chạy lại model được phê duyệt, health và HTTP/SQL smoke.
Không giả định rollback image tự rollback database.
~~~

Các đoạn `[các tham số môi trường như trên]` trong file runbook là **lời nhắc**, không phải câu lệnh copy nguyên. Runbook production nên cung cấp một script/wrapper nội bộ với flags được khóa hoặc lặp lại lệnh chính xác để giảm cơ hội chạy nhầm project. Một runbook cần được **thử trên môi trường cô lập** chứ không chỉ tồn tại trên Git.

### 21.1. `restart` khác `up` khi Compose config đã đổi

~~~bash
docker compose restart api
~~~

thường restart **container hiện tại**, không áp dụng những thay đổi mới về env, image, mounts hoặc network trong `compose.yaml` nếu không có recreate. Khi muốn áp dụng cấu hình/image mới, dùng quy trình `docker compose up -d` với đúng file list, pull/build policy và kiểm health; Compose có thể recreate containers nếu model/image đổi.

Do đó runbook phải nói rõ khi nào cần:

- Restart process để hồi phục tạm.
- Recreate vì Compose config khác.
- Pull image có digest/tag được duyệt.
- Migrate database và phối hợp dừng/khởi động services.
- Rollback khi app+schema không tương thích.

### 21.2. Chẩn đoán phải giữ đúng project

~~~bash
docker context show
docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  ps -a

docker compose --env-file .env.production \
  -p compose_git_preview \
  -f compose.yaml -f compose.prod.yaml \
  logs --timestamps --tail=120 api db
~~~

Nếu service name, env source hoặc project khác, bạn có thể đang điều tra **một stack khác**. Không dùng `docker rm -f`/`docker volume rm` trên IDs chưa xác minh.

### 21.3. Đặt kỳ vọng healthcheck đúng mức

- `db` healthy qua `pg_isready` không đảm bảo SQL auth/schema/migration đã đúng.
- `api` healthy qua `/ready` đang dựa vào DB TCP, chưa test DB credentials.
- `smoke` chỉ chạy khi được gọi, kiểm endpoint và debug policy từ Docker frontend network.
- `db-smoke` kiểm login SQL với secret file đã cấp đúng scope.
- Nếu có ingress thật, cần test đi qua ingress/TLS/auth để có end-to-end evidence.

Runbook có thể ghi các lệnh tương ứng, timestamp và điều kiện `PASS`; không chỉ ghi container `running`.

## 22. `docs/DATA-RECOVERY.md`: Git ghi hướng dẫn, backup hệ thống khác lưu dữ liệu

File recovery doc cần tối thiểu:

~~~markdown
# Data Recovery — Compose Git Lab

## Dataset inventory
- db: named volume pg_data tại /var/lib/postgresql/data (PostgreSQL 17)
- app image/config: source commit + approved image digest
- db_password: secret source/manager, không lưu raw value vào Git
- external services: cập nhật nếu kiến trúc thật có sử dụng

## RPO/RTO
Bài lab chưa định nghĩa RPO/RTO production.
Business owner phải xác nhận mục tiêu và backup retention.

## Backup
Không tar raw live PostgreSQL data dir làm bản DB nhất quán.
Dùng phương án PostgreSQL được hỗ trợ: logical dump hoặc
physical backup/WAL/PITR theo mục tiêu dữ liệu và độ lớn.
Lưu copies tách failure domain, có encryption/permissions/retention.

## Restore drill
1. Xác minh source backup, checksum, key reference, schema version.
2. Dựng target DB/volume và Compose project riêng.
3. Restore bằng PostgreSQL tools; không đè primary đang chạy.
4. Chạy SQL assertions và kiểm migration compatibility.
5. Chạy HTTP smoke và kiểm tra secret/network dependencies.
6. Đo thời gian và ghi kết quả, owner, release version.

## Nguy cơ
docker compose down -v có thể xóa named volumes của project.
Đổi -p hoặc volume name có thể tạo DB nhìn như "trống".
Rollback image không tự rollback schema/data.
~~~

### 22.1. Không commit data dumps để “có backup trong Git”

Database dumps có thể chứa PII và credential-like data, dễ làm repository rất lớn và tăng blast radius. Dùng backup store được kiểm soát, retention, encryption và restore tests. Chỉ ghi **backup ID, method, owner, policy và restore proof** vào docs/metadata được phép chia sẻ.

### 22.2. Versioned docs và external runbook không mâu thuẫn

Có thể lưu runbook canonical trong Git, sau đó publish sang knowledge base/on-call system. Cần ghi:

- Nguồn chuẩn/owner.
- Commit/tag/version đã publish.
- Quy trình cập nhật để không có hai bản khác nhau.
- Emergency contact/escalation được quản lý ở hệ thống phù hợp.
- Các thông tin nhạy cảm vẫn ở vault/quyền riêng, không được nhúng vào tài liệu công khai.

## 23. ADR, changelog, release notes và trách nhiệm review

### 23.1. ADR ghi “vì sao”, không chỉ “đã làm gì”

File `docs/adr/0001-compose-source-of-truth.md` có thể dùng cấu trúc:

~~~markdown
# ADR-0001: Version-control Compose desired state and operations

## Status
Accepted

## Context
Cần tái tạo stack dev/test và phát hành release theo quy trình review.
Nguy cơ: debug, host bind, port và secret value lọt vào release.

## Decision
- Base compose.yaml có mặc định an toàn.
- Dev/prod overlays được chọn bằng -f tường minh.
- Template .env.example có trong Git; .env thật và secret values không có.
- CI kiểm effective Compose model, policy và smoke tests.
- Operations/data recovery docs thay đổi cùng Compose.

## Alternatives
1. Một file Compose duy nhất có mọi debug flags.
2. Chỉ lưu command vận hành trong wiki.
3. Commit .env để tiện onboarding.

## Consequences
Ưu điểm: review/traceability, source-of-truth, CI guardrails.
Đánh đổi: phải duy trì template/runbook và release process.

## Revisit when
Chuyển sang orchestrator khác, thay secret provider hoặc
quy trình deployment thay đổi đáng kể.
~~~

ADR là tài liệu lịch sử quyết định. Khi thay chiến lược, nên tạo ADR mới **supersedes** ADR cũ, không xóa bối cảnh khiến quyết định trước từng hợp lý.

### 23.2. `CHANGELOG.md` ghi ảnh hưởng vận hành

Ví dụ minh họa:

~~~markdown
# Changelog

## [0.2.0] - 2026-11-30
### Changed
- Yêu cầu explicit -f compose.yaml -f compose.prod.yaml khi release.
- Thêm CI guard cho source bind và published host ports.
- Bổ sung HTTP/SQL smoke tests và data recovery runbook.

### Operations impact
- Tệp .env.production được provision ngoài Git.
- Deploy phải kiểm đúng Docker context và image digest đã phê duyệt.
- Không áp dụng down -v nếu volume chứa dữ liệu cần giữ.

## [0.1.0] - 2026-11-29
### Added
- Compose baseline với API, PostgreSQL và secret file.
~~~

Mốc ngày/phiên bản trên **chỉ là ví dụ**. Không dùng lịch sử hư cấu làm release history thực tế. Changelog nên phản ánh thay đổi đã xác minh, không chỉ copy commit messages.

### 23.3. Release manifest nên ghi những gì?

~~~yaml
release: "0.2.0"
source_commit: "<commit-hash-da-xac-minh>"
compose_files:
  - compose.yaml
  - compose.prod.yaml
docker_compose_version: "<version-tu-runner>"
images:
  api: "registry.example.com/team/api@sha256:<digest-da-xac-minh>"
  db: "postgres:17-alpine"
database_schema_version: "<migration-version>"
approval_reference: "<change-request-id>"
~~~

File trên là **minh họa metadata**, không phải manifest có thể triển khai do chứa placeholders. Production release cần ghi actual image digests của **tất cả images** quan trọng, và có thể cần signature/provenance, image architecture, checksum của artifacts.

Không ghi token/password/raw environment values vào release manifest.

### 23.4. `CODEOWNERS` và PR template

Một quy ước mẫu, thay team handles bằng nhóm thật của tổ chức trước khi áp dụng:

~~~text
/compose*.yaml                  @platform-team
/.env*.example                  @platform-team
/scripts/check_release_model.py @platform-team
/docs/OPERATIONS.md             @platform-team
/docs/DATA-RECOVERY.md          @platform-team @database-team
~~~

Đây là cú pháp minh họa trên một số Git hosting platforms có hỗ trợ CODEOWNERS; đường dẫn chính xác của file và yêu cầu approval phụ thuộc nhà cung cấp. **Không mặc định** thêm file CODEOWNERS là branch đã được bảo vệ; còn phải cấu hình required reviews/status checks trong repository settings.

Mẫu mô tả PR:

~~~markdown
## Mục tiêu thay đổi
Vấn đề, phạm vi services và lý do cần deploy.

## Config impact
File -f, environment variables/templates, ports, networks,
volumes, healthchecks, secrets references.

## Data impact
DB/schema, persistence, backup status, RPO/RTO,
migration/backward compatibility.

## Evidence
config --quiet, JSON guard, image scan/digest, smoke test output,
documentation link.

## Rollback
Revision/image trước, compatibility constraints, data restore policy.

## Security
Không có raw secrets, privileged, Docker socket hoặc debug
không được duyệt.
~~~

## 24. Git CI: kiểm nhanh những lỗi làm tài liệu và cấu hình lệch nhau

Một pipeline trong Git host nên có các bước **không cần credentials production** cho một PR:

1. Checkout revision đúng.
2. Kiểm `git diff --check` hoặc whitespace/lint theo changed range.
3. Secret scanning đối với nội dung đang được commit, kèm xử lý false positives theo policy.
4. Validate cả dev/release Compose models bằng `docker compose config --quiet`.
5. Kiểm release model bằng JSON policy script.
6. **Negative test** ghép nhầm dev vào prod: script phải non-zero.
7. Build image trong runner cô lập và chạy tests với **secret demo độc lập**, không production secrets.
8. Kiểm HTTP smoke và authenticated SQL smoke nếu runner được phép chạy Docker.
9. Check tài liệu được cập nhật khi thay contract: env variables, named volumes, health/ports, runbook.
10. Thu logs đã lọc; không upload source secret, full env, database dumps chứa dữ liệu thật.
11. Báo pass/fail về PR, yêu cầu review theo owner; chỉ merge sau khi checks bắt buộc pass.

### 24.1. Validate template mà không cần chạy production

~~~bash
docker compose --env-file .env.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose --env-file .env.production.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.prod.yaml config --quiet
~~~

Hai lệnh trên chỉ kiểm cấu hình, **không khởi động container** và thường không cần file source secret tồn tại để kiểm YAML/interpolation; mức kiểm tra path thực tế phụ thuộc version/implementation. Khi muốn kiểm runtime phải provision secret source demo và kiểm quyền.

### 24.2. Guard release như một quality gate

~~~bash
set -o pipefail
docker compose --env-file .env.production.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.prod.yaml \
  config --format json | python3 scripts/check_release_model.py
~~~

Phải trả exit code 0 **chỉ khi model đạt policy**.

Negative test:

~~~bash
set -o pipefail
docker compose --env-file .env.production.example \
  -p compose_git_ci \
  -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
  config --format json | python3 scripts/check_release_model.py
~~~

Lệnh thứ hai **phải fail**. CI test của guard không được hiểu một fail mong đợi là lỗi pipeline cuối; shell test cần bắt exit code rồi assert rằng exit code khác 0.

Ví dụ Bash:

~~~bash
if docker compose --env-file .env.production.example \
    -p compose_git_ci \
    -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
    config --format json \
    | python3 scripts/check_release_model.py
then
    echo "ERROR: expected policy to reject dev overlay" >&2
    exit 1
else
    echo "PASS: policy rejected mixed dev/release model"
fi
~~~

Dùng Bash với `set -o pipefail` ở script driver để không bỏ qua lỗi producer; trong script thực nên phân biệt fail do cấu hình parse lỗi (lỗi test setup) với fail do policy đúng dự kiến.

### 24.3. Không test untrusted PR bằng secrets production

Nếu CI tự checkout code từ pull request không tin cậy rồi chạy `docker compose up`, code/image đó có thể đọc files được cấp và truy cập network của runner. Phải dùng:

- Runner/Engine cô lập theo trust level.
- Secrets test tạm, scope hẹp, TTL ngắn.
- Không cung cấp production credentials cho PR ngoài vùng tin cậy.
- Hạn chế quyền Docker socket; job có Docker daemon quyền cao cần threat model riêng.
- Artifact/logs có redaction và retention phù hợp.

### 24.4. Kiểm tra tài liệu tự động theo thay đổi

Một rule có thể yêu cầu review ops docs nếu diff bao gồm:

~~~text
compose.yaml
compose.dev.yaml
compose.prod.yaml
.env.example
.env.production.example
api/Dockerfile
~~~

Không chỉ kiểm “docs file có thay hay không”: đôi khi config đổi ở mức không ảnh hưởng tài liệu; đôi khi app đổi route nhưng Compose không đổi. Quy tắc nên kết hợp reviewer, smoke tests và kiểm links/commands/ports được trích từ config.

### 24.5. CI không thay deployment approval

`docker compose config --quiet` không kiểm Docker context, actual host mounts, secret ACL, image vulnerability, readiness hoặc khả năng restore. CI quality gate là điều kiện cần; pipeline deploy còn phải kiểm môi trường và có quyền phê duyệt phù hợp.

## 25. Rollback: Git có thể quay cấu hình, nhưng không quay dữ liệu

### 25.1. Phân biệt bốn loại rollback

| Loại | Có thể làm gì? | Giới hạn |
| --- | --- | --- |
| Git revision | Checkout/revert Compose/templates/docs | Không thay runtime cho đến khi apply |
| Image digest | Chạy artifact đã triển khai trước | Chỉ an toàn khi schema/API contract tương thích |
| Runtime configuration | Recreate containers từ model đã phê duyệt | Mất kết nối ngắn hoặc thay network/mounts; cần health/smoke |
| Database/schema/data | Restore/roll forward theo DB procedure | Có thể cần backup/PITR, migrations, downtime, reconciliation |

`git revert <commit>` tạo một commit đảo thay đổi source, **không tự rollback PostgreSQL database** và không thay image/container cho đến lúc triển khai. `git reset --hard` có thể phá thay đổi local chưa commit, không nên là bước rollback mặc định trên máy chung.

### 25.2. Expand-contract migrations

Với database có dữ liệu, ưu tiên thiết kế migration tương thích từng giai đoạn khi phù hợp:

1. **Expand:** thêm column/table/index chưa phá clients cũ.
2. Deploy code hiểu cả schema cũ/mới hoặc có feature flag.
3. Backfill/migrate có kiểm tra và quan sát.
4. Chuyển reads/writes qua schema mới.
5. **Contract:** chỉ loại bỏ field cũ sau khi consumers không còn phụ thuộc.

Nếu DB migration phá backward compatibility, rollback image đơn thuần có thể khiến app cũ không chạy. Phải ghi migration version, compatibility matrix, backup/restore point và recovery/roll-forward path.

### 25.3. Docker Compose không phải orchestrator tự động rollback

Compose có thể tạo lại containers theo cấu hình nhưng không tự quản lý toàn bộ canary/blue-green traffic, migration coordinator, HA hoặc zero-downtime deployment. Nếu cần yêu cầu cao, thiết kế reverse proxy, release controller và observability phù hợp; không ghi “Compose tự rollback khi healthcheck fail” trong runbook nếu không có cơ chế điều khiển thực sự.

### 25.4. Ví dụ kế hoạch rollback có giới hạn

~~~text
Trigger:
  API smoke hoặc SQL auth fail sau deploy.

Evidence:
  Release manifest, effective Compose model, timestamps, logs,
  image digest, schema migration version.

Decision:
  Kiểm có thể chạy image trước với schema hiện tại không.
  Nếu có: dùng approved previous image digest/model.
  Nếu không: kế hoạch roll-forward hoặc DB restore trong
  recovery window đã được duyệt.

Execution:
  Deploy bằng context + -p + -f chính xác.
  Không sửa volume/mount theo phỏng đoán.
  Health, HTTP, SQL và business assertions sau thay đổi.

Postmortem:
  Ghi RCA, cập nhật tests, docs, backup/restore procedure.
~~~

## 26. Troubleshooting Git/Compose và tài liệu thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Cùng commit nhưng dev và CI chạy khác | Env interpolation, file list, Compose plugin/context khác | In/kiểm metadata và effective config theo môi trường |
| `compose.override.yaml` làm debug xuất hiện ngoài ý muốn | CLI tự nạp override khi không chỉ `-f` | Chuyển sang explicit dev overlay và tài liệu lệnh đầy đủ |
| `.env.production.example` có nhưng Compose báo thiếu variable | Chưa copy/provider chưa provision hoặc shell env khác | Kiểm `--env-file`, `${VAR:?}` và source thật |
| `config --quiet` pass nhưng `up` fail | File secret source không tồn tại, image unavailable, port conflict, permissions | Runtime diagnostics theo runbook |
| Release vô tình có bind source/host port | Ghép dev overlay hoặc config merge sai | `config --format json` + policy fail, sửa file list |
| Debug endpoint trả 200 trên release | Sai model/image/env hoặc app policy | Chặn deploy, kiểm APP_MODE/APP_DEBUG và smoke |
| Image tag không khớp behavior release | Mutable tag hoặc build trên host | Kiểm actual image digest/provenance |
| `git status` không hiện secret bị track trước đó | `.gitignore` không untrack file cũ | `git ls-files`, rotate/revoke nếu lộ, xử lý history |
| Secret nằm trong PR diff/log | Hardcoded value hoặc tool dump config | Rotate, revoke, giới hạn log access, secret scanning |
| `git diff` chỉ đổi CRLF hàng loạt | `.gitattributes`/editor config khác | Chuẩn hóa EOL trong change riêng, review nội dung |
| `README` nói port 8088 nhưng Compose port đã đổi | Docs drift | Test command/docs review với resolved model |
| `restart api` không nhận env mới | Restart không recreate container theo config | Apply approved model bằng `up -d`, verify |
| Database “trống” sau đổi `-p` | Named volume khác project | Inspect volume names; không xóa volume cũ |
| `down -v` làm mất DB | Volume project bị xóa | Restore backup; sửa access/cleanup policy |
| DB healthy nhưng SQL login fail | `pg_isready` chưa test credentials/schema | Authenticated SQL smoke và DB logs |
| Rollback image rồi app vẫn fail | Schema migration không backward compatible | Compatibility/roll-forward/DB recovery |
| External bucket/managed DB không có trong repo | State nằm ngoài Compose | External register, provider restore owner |
| CODEOWNERS có nhưng PR vẫn merge không review | Branch protection không được enforce | Cấu hình required approvals/status checks |
| CI test pass nhưng release fail | Secret/env/context/permissions khác, image digest khác | Stage parity, guarded promotion, runtime probes |
| Không ai biết bước xử lý sự cố | Runbook thiếu owner/lệnh cụ thể | Diễn tập tài liệu, cập nhật ADR/runbook |
| Tài liệu mới nhưng người trực dùng bản cũ | Wiki/copy không đồng bộ | Canonical source, publish version và link release |

### 26.1. Một luồng chẩn đoán nhất quán

~~~text
1. Cần khôi phục chức năng gì? Dev, test hay production?
                  │
                  ▼
2. Kiểm Docker context, project, commit/tag và image digest
                  │
                  ▼
3. Tập -f + --env-file + effective config + policy guard
                  │
                  ▼
4. Runtime ps/logs/health, network, mounts, secrets metadata
                  │
                  ▼
5. HTTP/SQL smoke và xác minh dữ liệu
                  │
                  ▼
6. So với docs/runbook/ADR và release record
                  │
                  ▼
7. Sửa root cause, test lại, cập nhật docs + PR evidence
~~~

Không sửa bằng cách bật `privileged`, mở port DB hay xóa volume khi chưa tìm đúng nguyên nhân.

## 27. Checklist trước merge, trước deploy và sau deploy

### 27.1. Trước merge pull request

| Câu hỏi | Bằng chứng đạt |
| --- | --- |
| `compose.yaml` cùng overlays được commit đúng? | Git diff có scope hợp lý |
| Không có raw secrets/PII/dumps trong staging? | `git diff --cached`, secret scan |
| `.env.example` và prod template còn khớp biến? | Template comparison |
| `.gitignore`/`.dockerignore` không bỏ sót file nhạy cảm? | Review context + Git tracking |
| Không có dev file tự nạp nhầm? | Explicit `-f` và guard |
| Merge rules và host ports được kiểm? | `config --format json` |
| Healthchecks/depends_on đúng? | Functional smoke |
| Named volume/network/mount change được duyệt? | Data owner review |
| Image/base version và migration compatibility? | CI tests + migration plan |
| README/ops/recovery docs được cập nhật? | Review với lệnh/paths thực |
| ADR cần ghi quyết định mới? | Có nếu thay kiến trúc |
| CHANGELOG/release notes cần thay? | Có cho thay đổi vận hành |
| CI/checks và CODEOWNERS review pass? | Required checks/approvals |

### 27.2. Trước deploy môi trường thật

| Câu hỏi | Bằng chứng đạt |
| --- | --- |
| Đúng Docker context/host/account? | Preflight đã xác minh |
| Đúng project name và file list? | `-p`, `-f` tường minh |
| Đúng env source và biến interpolation? | Guarded config |
| Model release không có dev-only artifacts? | JSON policy pass |
| Images pin digest và provenance? | Release manifest |
| Secrets/ACL/provider được cấp hợp lệ? | Access check không in values |
| DB major/schema tương thích? | Migration review |
| Backup/restore proof và RPO/RTO? | Owner-approved runbook |
| Đường ingress/TLS/network chính xác? | Architecture check |
| Rollback/roll-forward decision path rõ? | Release plan |
| Có người theo dõi health/logs? | On-call/monitoring ready |

### 27.3. Sau deploy

| Câu hỏi | Bằng chứng đạt |
| --- | --- |
| Container IDs/images khớp release? | Inspect/manifest |
| Healthchecks đạt? | `compose ps`, health output |
| HTTP và SQL smoke pass? | Exit codes và assertions |
| Debug endpoint không xuất hiện? | Negative HTTP check |
| Không có host port/mount ngoài policy? | Runtime inspect |
| Database/volume dữ liệu còn đúng? | SQL/business checks |
| Lỗi logs/metrics có được theo dõi? | Monitoring baseline |
| Release notes và ops docs được publish đúng version? | Link/commit/tag |
| Có sự cố nào đòi điều tra/rollback? | Incident record |

## 28. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Source of truth.** Vì sao `compose.yaml` nằm trong Git không tự bảo vệ dữ liệu PostgreSQL named volume hoặc external object storage?

**Bài 2 — Phân loại.** Chọn 10 loại file: Compose, `.env.example`, `.env` thật, Dockerfile, secret file, upload, dump, runbook, ADR, release manifest. Những gì được commit và những gì phải lưu nơi khác?

**Bài 3 — Repository.** Tạo cấu trúc ở mục 12. Vì sao `README`, templates, runbooks và script policy nên version cùng cấu hình Compose?

**Bài 4 — Gitignore.** `.gitignore` có bảo vệ mật khẩu từng commit vào history không? Nêu quy trình revoke/rotate nếu đã lộ.

**Bài 5 — Dockerignore.** Khác biệt giữa `.gitignore` và `.dockerignore` là gì? Vì sao `COPY . .` với build context sai vẫn có thể đưa file nhạy cảm vào image?

**Bài 6 — Git attributes.** Vì sao LF/CRLF khác nhau có thể làm shell script hoặc Git diff khó review? Thiết kế cách chuẩn hóa EOL theo repo mà không làm lẫn thay đổi nghiệp vụ.

**Bài 7 — Env template.** Soạn `.env.example` có `API_IMAGE`, `DB_PASSWORD_FILE` và `DEV_API_PORT`; giải thích vì sao không ghi raw password.

**Bài 8 — Nội suy.** Giải thích `${API_IMAGE:?set API_IMAGE}`. Điều gì xảy ra nếu biến không tồn tại? Khác gì với `services.api.environment` và `env_file`?

**Bài 9 — Overlay.** Vì sao phải dùng explicit `-f compose.yaml -f compose.dev.yaml` cho dev và explicit base + prod cho release?

**Bài 10 — Merge trap.** Ghép dev rồi prod, prod đặt `APP_DEBUG=false` nhưng không xóa `build`, bind, ports. Những rủi ro còn tồn tại?

**Bài 11 — Build artifact.** Vì sao tag `compose-git-api:release-preview` không tương đương một production image digest? Cần manifest/provenance nào?

**Bài 12 — Lab API.** Tạo Dockerfile và Python API. Chạy dev, xác minh `/live`, `/ready` và `/debug/config` qua port 8088.

**Bài 13 — LAB SQL.** Chạy `db-smoke` đọc file-backed DB secret, kiểm SELECT trả `appdb`. Vì sao `pg_isready` không thay test này?

**Bài 14 — DEV smoke.** Chạy `smoke` với `EXPECT_DEBUG=true`. Nếu endpoint debug trả 404, liệu dev contract đã đạt chưa?

**Bài 15 — PROD preview.** Build image release-preview, dùng đúng `.env.production`, base + prod files; kiểm debug endpoint 404 bằng container smoke.

**Bài 16 — JSON guard.** Vì sao `config --quiet` chưa đủ? Hãy giải thích từng nhóm rule của `check_release_model.py`.

**Bài 17 — Negative test.** Ghép nhầm ba files base + dev + prod nhưng chỉ chạy `config | guard`, không `up`. Hãy dự đoán các rule sẽ fail.

**Bài 18 — Pipeline exit code.** Vì sao Bash cần `set -o pipefail` khi pipe config JSON vào parser? Trên PowerShell cần kiểm tra điều gì?

**Bài 19 — Git status.** Dùng `git ls-files`, `git status --short --ignored` và `git check-ignore -v` để chứng minh `.env` và `local-secrets` không bị track.

**Bài 20 — Pull request.** Tạo PR mô tả thêm một env variable mới, cập nhật `.env.example`, Compose, README, runbook và test. Những người nào cần review?

**Bài 21 — Docs drift.** Compose đổi API host port, README vẫn dùng 8088. Đề xuất kiểm tự động/human review để ngăn lỗi.

**Bài 22 — CODEOWNERS.** File CODEOWNERS có tự cấm merge khi thiếu reviewer không? Cần bật cơ chế gì ở Git hosting service?

**Bài 23 — Changelog.** Viết release note cho một thay đổi healthcheck kèm ảnh hưởng tới CI `--wait`, owner và rollback.

**Bài 24 — ADR.** Nhóm muốn chuyển từ implicit override sang explicit `-f`. Hãy viết Context/Decision/Alternatives/Consequences.

**Bài 25 — Runbook.** Viết quy trình chẩn đoán API unhealthy theo thứ tự context, project, file list, config, logs, DNS/TCP, SQL/HTTP, rollback.

**Bài 26 — Named volume.** Vì sao chạy `docker compose down -v` không phải bước bảo trì vô hại? Nêu tác động lên dữ liệu DB và restore runbook.

**Bài 27 — Rollback.** Một commit Git trước chạy API cũ nhưng migration hiện tại đã xóa column ứng dụng cần. Vì sao checkout commit cũ chưa đủ?

**Bài 28 — Secrets.** Một token thật bị in trong CI log và Git PR. Các bước revoke/rotate và hạn chế nơi phát tán nên làm gì?

**Bài 29 — Remote Engine.** Nếu `docker context show` trỏ production trong khi bạn tưởng đang ở dev, những lệnh nào nguy hiểm nhất? Thiết kế preflight bắt buộc.

**Bài 30 — Tổng hợp.** Thiết kế pipeline từ PR review → config/secret scan → build/test/digest → release guard → deploy → SQL/HTTP smoke → docs/release record → restore drill và incident feedback.

**Tiêu chí hoàn thành:** Bạn biết **file nào nên theo Git và file nào không**, dựng được dev/release-preview từ **cùng một revision** nhưng với **file list/env/secret/project riêng**, chứng minh CI chặn dev-only cấu hình lọt vào release, và viết được docs giúp một người khác vận hành/rollback mà không làm lộ credential hoặc xóa named volume.

## Kết luận

Quản lý Docker Compose bằng Git không chỉ là commit một file `compose.yaml`. Để bảo trì và nâng cấp đáng tin, repository phải chứa **service graph, các file mẫu không nhạy cảm, Dockerfile, policy checks, README, runbooks, ADR và changelog** được thay đổi đồng bộ. Git giữ **lịch sử và ý định triển khai**, không giữ runtime secrets, named volumes, uploads hay backup của database. Dev/release overlays cần được chọn **tường minh**, CI kiểm **effective model sau merge** chứ không chỉ YAML syntax, và release cần được gắn với **image digest/provenance, Compose revision, schema compatibility và evidence kiểm thử**. Khi nâng cấp thất bại, rollback image/config phải được xét cùng dữ liệu và database migrations; một bản Git revision cũ không tự khôi phục DB. Chính việc kết nối version control, kiểm soát thay đổi, tài liệu vận hành và restore drills mới giúp stack Docker Compose tái tạo được, có trách nhiệm và an toàn khi phát triển, kiểm thử tích hợp hoặc vận hành.
