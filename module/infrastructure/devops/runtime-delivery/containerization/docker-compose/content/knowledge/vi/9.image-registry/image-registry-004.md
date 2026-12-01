# Đăng nhập registry mà không đưa thông tin xác thực vào Compose YAML

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao Docker Compose có thể tải hoặc đẩy image private mà file `compose.yaml` không phải chứa username, password hoặc token.
- Đăng nhập registry bằng Docker CLI theo cách tương tác hoặc qua `docker login --password-stdin`.
- Hiểu nơi Docker CLI lưu credential, vai trò của credential store và các rủi ro liên quan đến file `config.json`.
- Thiết kế bước đăng nhập cho máy phát triển, CI runner và môi trường nhiều Docker context.
- Phân biệt credential **để pull/push image** với **runtime secrets** cho ứng dụng và **build secrets** cho BuildKit.
- Xác minh quyền pull/push, xử lý các lỗi xác thực, phân quyền, DNS/TLS và cấu hình Docker CLI.

Bài thuộc chương **Image và registry** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn khai báo, vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo và xử lý phụ thuộc, secrets, dữ liệu bền vững cùng các sự cố. Với image private, bước đăng nhập registry thuộc **môi trường vận hành Docker CLI**, trước khi image được tải và container được tạo.

## 1. Image reference không phải thông tin đăng nhập

Giả sử một dự án dùng API do tổ chức phát hành:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    ports:
      - "127.0.0.1:8080:8080"
```

| Phần image reference | Vai trò |
| --- | --- |
| `registry.example.com` | Địa chỉ registry host. |
| `team/api` | Namespace/repository chứa image. |
| `1.2.3` | Tag của image, có thể dịch chuyển nếu registry cho phép cập nhật cùng tag. |

Compose biết **image nào cần dùng**. Khi image chưa có ở local, Docker cần kết nối registry để tải manifest và các layer. Với repository private, registry thường cần hai điều kiện:

1. **Authentication:** biết danh tính người hoặc service account đang truy cập.
2. **Authorization:** tài khoản đó có quyền `pull` hoặc `push` đối với repository cụ thể.

Đăng nhập thành công không bảo đảm có quyền truy cập mọi repository. Token chỉ có quyền đọc thường pull được image nhưng không được push; một tag có thể không tồn tại dù token hợp lệ.

File Compose nên mô tả *thành phần ứng dụng và tham chiếu image*, còn việc cấp credential cho Docker CLI nên được thực hiện **bên ngoài file YAML**, qua login, credential helper hoặc identity của hệ thống CI.

## 2. Vì sao không đặt registry token trong Compose YAML?

Ví dụ sau là **cách làm sai**, chỉ để phân tích:

```yaml
# KHÔNG DÙNG cho môi trường thật.
services:
  api:
    image: registry.example.com/team/api:1.2.3
    environment:
      REGISTRY_USERNAME: account-name
      REGISTRY_PASSWORD: hardcoded-password
```

`environment` là tập biến dành cho tiến trình **bên trong container**. Trước khi container được tạo, Docker đã phải xác thực để pull image private; vì thế hai biến trên **không phải** cơ chế đăng nhập registry của Docker CLI. Chúng còn làm lộ credential cho ứng dụng không cần dùng và có thể bị đọc từ file, log hoặc công cụ debug.

Tránh đặt registry password/token vào:

- `environment` hoặc `env_file` của service chỉ để phục vụ `pull`.
- File `.env` được commit hoặc in ra log, kể cả khi YAML nội suy biến từ đó.
- Top-level `secrets` của Compose **nếu mục đích duy nhất là pull image**: secrets được cấp cho container sau khi image đã tải.
- Dockerfile `ARG`, `ENV`, `RUN echo ...` hoặc `COPY` file chứa token.
- Đối số `docker login -p <token>` trên command line, có thể xuất hiện trong history/process/log.
- Đường dẫn image có nhúng `username:password@`, hoặc file Docker CLI `config.json` trong Git/artifacts.

**Nguyên tắc:** file `compose.yaml` vẫn có thể được version control mà không có credential. Thành viên có quyền dùng môi trường/credential riêng để truy cập đúng registry.

## 3. Đăng nhập với `docker login`

### 3.1. Đăng nhập tương tác khi làm việc trên máy cá nhân

Với registry tự quản lý hoặc của tổ chức:

```bash
docker login registry.example.com
```

Docker CLI yêu cầu thông tin phù hợp với registry, thường là username/password hoặc username/access token. Với Docker Hub:

```bash
docker login
```

Docker CLI hiện đại có thể mở luồng **device-code/browser sign-in** cho Docker Hub; nếu cần nhập username/token qua terminal, dùng `docker login -u <username>` theo chính sách của Docker Hub. Hãy xác nhận trang đăng nhập là của nhà cung cấp trước khi nhập thông tin nhạy cảm.

Lệnh login hoạt động với **Docker CLI của tài khoản đang chạy lệnh**, không tự sửa Compose YAML, không tạo container và không cần thay code.

### 3.2. Chỉ dùng hostname và port khi chỉ định registry

```bash
docker login registry.example.com
docker login registry.example.com:5000
```

Không thêm đường dẫn repository vào đối số đăng nhập:

```text
Sai:  docker login registry.example.com/team/api
Đúng: docker login registry.example.com
```

Nếu image dùng `registry.example.com:5000/team/api:1.2.3`, phải đăng nhập đúng host **kèm cổng 5000**. Đừng nhầm hostname trong image với tên namespace `team` hoặc `api`. Docker Hub có một số quy ước địa chỉ lịch sử riêng, nhưng với registry private nên dùng hostname[:port] theo hướng dẫn chính thức của provider.

### 3.3. Dùng `--password-stdin` trong script và CI

Khi token đã được secret manager/CI cấp cho biến môi trường, sử dụng:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Giải thích:

- `REGISTRY_USER` và `REGISTRY_TOKEN` là **tên biến**, không phải credential được ghi trong script.
- `printf '%s'` gửi token vào **pipe**, không in trực tiếp lên terminal khi pipe được nối tới Docker.
- `--password-stdin` giúp tránh đặt token trong đối số CLI hoặc shell history.
- Token trong environment vẫn là dữ liệu nhạy cảm, nên không bật `set -x` hoặc in `env`, `printenv`, `config.json` vào log CI.
- Chỉ dùng token có phạm vi và thời hạn cần thiết; job chỉ pull image không cần token push.

Trong PowerShell, khi biến môi trường đã được cung cấp an toàn:

```powershell
$env:REGISTRY_TOKEN | docker login registry.example.com --username $env:REGISTRY_USER --password-stdin
```

Không gõ trực tiếp giá trị token thật vào một lệnh `$env:REGISTRY_TOKEN = "..."` để lưu trong script hoặc shell history. Nếu có thể, sử dụng phương thức đăng nhập được tích hợp với hệ thống identity/credential helper của tổ chức.

**Không làm:**

```bash
# Tránh: giá trị bí mật xuất hiện trong lệnh.
docker login registry.example.com -u somebody -p my-secret-token
```

Nguồn: [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/).

## 4. Credential sau login được lưu ở đâu?

Sau khi login, Docker CLI cần cách lấy lại credential cho những lần pull/push tiếp theo. Cách lưu phụ thuộc cấu hình máy.

| Cơ chế | Cách lưu/truy xuất | Nhận xét |
| --- | --- | --- |
| **Docker Desktop** | Thường tích hợp kho credential/keychain của hệ điều hành. | Phù hợp máy phát triển Windows/macOS có Desktop. |
| **`credsStore`** | Dùng credential helper mặc định cho registry. | Helper tương ứng phải được cài và chạy được. |
| **`credHelpers`** | Chọn helper theo từng registry hostname. | Hữu ích nếu có nhiều registry/nhà cung cấp identity. |
| **`auths` trong `config.json`** | Nếu không có helper, thông tin có thể được lưu theo định dạng Base64. | Base64 **không phải mã hóa**; cần bảo vệ file chặt chẽ. |

Docker CLI config thường đặt tại `~/.docker/config.json` trên Linux/macOS hoặc `%USERPROFILE%\.docker\config.json` trên Windows. Biến `DOCKER_CONFIG` hoặc cờ `--config` có thể thay đổi thư mục cấu hình mà CLI dùng.

Ví dụ minh họa **cấu trúc** (không chứa mật khẩu):

```json
{
  "credsStore": "desktop",
  "credHelpers": {
    "registry.example.com": "example-helper"
  }
}
```

Đây là ví dụ định dạng, **không phải cấu hình mặc định nên sao chép**. Helper phải có binary tương ứng như `docker-credential-<name>` trong `PATH`, nếu không login hoặc pull có thể báo lỗi “executable file not found”. Trên Linux không dùng Docker Desktop, các helper như `pass` hoặc `secretservice` cần được cấu hình phù hợp; không mặc định rằng chúng đã có.

**Không đăng hoặc commit `config.json`.** File có thể chứa credential registry và thông tin xác thực proxy. Đừng “kiểm tra login” bằng cách mở rồi chụp ảnh toàn bộ file đó.

### 4.1. `docker logout` và vòng đời token

```bash
docker logout registry.example.com
```

Lệnh logout gỡ credential registry đã lưu trong cấu hình/helper mà Docker CLI đang dùng. Nó **không nhất thiết thu hồi access token ở phía registry**. Nếu token bị lộ, cần revoke/rotate tại nhà cung cấp. Trên máy dùng chung, logout cũng có thể ảnh hưởng các lệnh khác dùng cùng `DOCKER_CONFIG`.

Nguồn: [Docker Docs — Docker CLI configuration](https://docs.docker.com/reference/cli/docker/).

## 5. Compose pull image private mà không có password trong YAML

Ví dụ một stack gồm API private và PostgreSQL public:

```yaml
name: registry-example

services:
  api:
    image: registry.example.com/team/api:1.2.3
    environment:
      APP_ENV: development
      DATABASE_HOST: db
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Ví dụ có bốn ý cần chú ý:

1. `image` của `api` chỉ nêu registry/repository/tag; **không chứa token**. Registry host là placeholder; trước khi pull thật phải thay bằng địa chỉ/repository được cấp quyền.
2. API và database là hai service; `depends_on.condition: service_healthy` dùng để chờ DB sẵn sàng ban đầu, không liên quan tới login.
3. `db_password` là **runtime secret cho PostgreSQL**, được mount thành file khi container chạy. Nó không làm Docker CLI có quyền pull API.
4. Named volume `db_data` giữ dữ liệu DB qua việc tái tạo container, độc lập với nơi Docker lưu registry credential.

Quy trình dùng khi có registry và image hợp lệ:

```bash
# Đăng nhập bằng cơ chế mà tổ chức cấp quyền.
docker login registry.example.com

# Xác minh tệp Compose hợp lệ, không cần pull.
docker compose config --quiet
docker compose config --images

# Pull riêng image API private.
docker compose pull api

# Khi Docker Engine, secret và ứng dụng đã sẵn sàng:
docker compose up -d
docker compose ps
```

`docker compose pull api` chứng minh Docker có quyền lấy image được chỉ định, **không tạo container**. `docker compose up -d` mới tạo/start hoặc recreate container theo trạng thái hiện tại; nếu image thiếu, lệnh có thể cần pull theo chính sách image.

Nếu registry cập nhật nội dung của cùng tag, việc chạy `up` đơn thuần không bảo đảm đã kéo bản mới nhất. Có thể chủ động `docker compose pull api` rồi `docker compose up -d api`, hoặc cân nhắc `docker compose up -d --pull always api` nếu version CLI hỗ trợ.

**Lưu ý giới hạn:** `docker compose config --quiet` chỉ xác minh cú pháp/mô hình, **không xác minh quyền registry hoặc sự tồn tại của image**. `Login Succeeded` cũng không chứng minh token có quyền đọc mọi repository.

## 6. Build và push image bằng Compose với credential ngoài YAML

Với một service được build từ source:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    build:
      context: ./api
      dockerfile: Dockerfile
```

Đây là cấu hình hợp lệ về cấu trúc khi thư mục `./api` có Dockerfile. Để phát hành:

```bash
# Dùng token có quyền push vào team/api.
docker login registry.example.com

# Build image từ source, gắn tên/tag trong trường image.
docker compose build api

# Đẩy image đã build lên registry.
docker compose push api
```

Image reference chỉ định nơi push. Quyền push được quyết định bởi credential registry của người/CI chạy Docker CLI, không phải bởi biến nào đó trong `compose.yaml`.

| Trường hợp | Quyền cần cấp |
| --- | --- |
| Máy dev tải image để chạy | Đọc/pull repository cần dùng. |
| CI chạy integration test | Đọc/pull image test, có thể cần quyền riêng với base image của quá trình build. |
| CI phát hành image | Ghi/push vào đúng repository/tag, không nhất thiết là quyền admin toàn registry. |
| Quản trị registry | Quyền quản trị policy/người dùng/token riêng; không dùng làm token mặc định của job. |

Tên scope cụ thể phụ thuộc provider như Docker Hub, GHCR, Harbor, Artifactory, ECR, ACR hoặc Artifact Registry. **Đăng nhập thành công + pull thành công** không tự chứng minh có quyền push.

### 6.1. Tag và khả năng tái tạo

Tag `latest` hoặc `stable` có thể bị gắn lại sang một image khác. Dùng tag phát hành bất biến hoặc pin image theo digest khi môi trường yêu cầu tính tái tạo cao:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<valid-digest>
```

`<valid-digest>` là ký hiệu minh họa, phải thay bằng digest thật. Dù dùng digest, private registry vẫn yêu cầu quyền đọc.

## 7. CI/CD: cấp token qua secret store

CI thường không có terminal tương tác; không thể giả định token đăng nhập trên laptop đã có trong runner. Workflow phổ biến:

1. Provider CI cấp một token giới hạn quyền và thời gian sống qua secret store, service account hoặc cơ chế identity của registry.
2. Job đưa token vào stdin của `docker login`, **không viết vào YAML hoặc command argument**.
3. Docker CLI dùng credential của runner để `pull`, `build` hoặc `push`.
4. Runner dọn thông tin xác thực theo chính sách sau job; nếu token bị lộ thì thu hồi ở provider.

Khung Bash minh họa, giả định `REGISTRY_USER` và `REGISTRY_TOKEN` đã được CI secret store cung cấp:

```bash
set -e

# Không bật set -x hoặc in biến môi trường xung quanh bước login.
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin

# Thay compose.ci.yaml bằng override thực sự tồn tại.
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci config --quiet

# Pull image private trước khi chạy kiểm thử tích hợp.
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci pull
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci up -d
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci ps

# Khi test/kiểm tra hoàn tất, dọn đúng project và context.
docker compose -f compose.yaml -f compose.ci.yaml -p api_ci down
```

Khung trên tập trung vào việc đặt **đúng bước xác thực**; pipeline thật cần thêm bước chạy test, đánh giá kết quả và cleanup ngay cả khi một bước lỗi. Không thêm `down -v` khi mục tiêu giữ dữ liệu bền vững, và tách project name/host port cho các CI job chạy song song.

### 7.1. Docker config tạm cho mỗi CI job

Khi CI dùng runner chia sẻ, nên chọn một thư mục Docker CLI config **riêng, tạm thời, phân quyền chặt chẽ** qua `DOCKER_CONFIG`:

```bash
# Được CI cung cấp một thư mục có thật, chỉ job này sử dụng.
export DOCKER_CONFIG="$CI_TEMP_DOCKER_CONFIG_DIR"

printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com -u "$REGISTRY_USER" --password-stdin
```

`CI_TEMP_DOCKER_CONFIG_DIR` là tên biến minh họa; hệ CI phải cấp thư mục hợp lệ hoặc tạo nó an toàn trước khi đăng nhập. Trong trường hợp không có credential helper, token có thể được lưu trong `config.json` bên trong thư mục này. Không cache, upload hay tái sử dụng thư mục giữa các job không tin cậy.

Đừng quên ba nguyên tắc:

- **Quyền tối thiểu:** job chỉ pull dùng read-only; job publish dùng token push đúng repository.
- **Không ghi log bí mật:** tránh `set -x`, `echo "$REGISTRY_TOKEN"`, `env`, `printenv` và việc đính kèm `config.json` vào artifact.
- **Vòng đời ngắn:** ưu tiên token/identity ngắn hạn, dọn environment/config sau job theo cơ chế CI, thu hồi token ở provider khi bị lộ.

### 7.2. Remote Docker context, user root và WSL

Các môi trường có thể nhìn thấy credential **khác nhau**:

- `docker context show` cho biết CLI đang kết nối daemon local hay remote; context không phải registry login. Daemon/builder phải truy cập được registry qua mạng và TLS.
- Trên Linux, `docker login` của user thường rồi `sudo docker compose pull` có thể lỗi vì root đọc `DOCKER_CONFIG`/home khác. Sử dụng cùng người dùng và cơ chế quản lý quyền được phê duyệt; không sao chép token bừa bãi sang root.
- PowerShell Windows và Bash trong WSL 2 có thể dùng cùng Docker Desktop daemon nhưng **khác Docker CLI config/helper**. Hãy login trong terminal/job thực sự chạy `docker compose pull`.

Trước khi kết luận lỗi registry, xác định **user/DOCKER_CONFIG**, **Docker context** và **hostname/repository của image**.

## 8. Registry credential khác BuildKit secret và Compose secret

Một stack có thể có tới ba loại bí mật, phục vụ ba giai đoạn khác nhau:

| Giai đoạn | Bí mật dùng cho việc gì? | Cơ chế phù hợp |
| --- | --- | --- |
| **Pull/push image** | Docker/Buildx nói chuyện với registry private | `docker login`, credential helper hoặc cơ chế identity của provider. |
| **Build image** | Dockerfile tải dependency từ package repository private | BuildKit build secret/secret mount; không đưa token vào `ARG`/`ENV` hoặc `COPY`. |
| **Runtime** | API hoặc DB cần mật khẩu/token khi container chạy | Compose `secrets` hoặc secret store của nền tảng runtime. |

Một ví dụ runtime secret:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Việc định nghĩa `db_password` **không thay thế** đăng nhập registry trước bước pull. Ngược lại, `docker login` không tự cấp mật khẩu database cho container.

Với build có dependency riêng cần token, xem [Docker Build secrets](https://docs.docker.com/build/building/secrets/) để truyền token bằng secret mount đúng phạm vi bước build. Buildx cũng sử dụng cấu hình credential của Docker khi lấy/push image từ registry. Không nhầm hai cơ chế này.

## 9. Thực hành: chứng minh YAML không chứa credential

Bài thực hành gồm bước tĩnh không cần registry private và bước pull thật dành cho người có tài khoản được cấp quyền.

### 9.1. Chuẩn bị file

Tạo thư mục `compose-registry-lab` với `compose.yaml`:

```yaml
name: registry-lab

services:
  api:
    image: registry.example.com/training/api:1.0.0
    environment:
      APP_ENV: test
    networks:
      - app_net

networks:
  app_net:
```

`registry.example.com/training/api:1.0.0` là **placeholder**, không phải image học viên chắc chắn có thể pull. Chỉ dùng để luyện đọc cấu hình; muốn thử live phải thay bằng registry/repository/tag thật đã được cấp.

### 9.2. Kiểm tra tĩnh, chưa cần đăng nhập

```bash
docker compose version
docker compose config --quiet
docker compose config --images
```

Kỳ vọng `config --quiet` thành công và `config --images` liệt kê image private đã khai báo. **Không có username/token trong YAML hoặc output cần nộp.** Các lệnh tĩnh này không chứng minh image tồn tại hoặc quyền pull đã đủ.

### 9.3. Thực hành login và pull khi có quyền

Với token thử nghiệm read-only từ secret store, trong Bash:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com -u "$REGISTRY_USER" --password-stdin
```

Sau khi thay image reference bằng giá trị thật:

```bash
docker compose pull api
docker image ls
```

Kỳ vọng `docker compose pull api` thành công với repository được phép đọc. Lệnh `docker image ls` cho thấy image local, nhưng không chứng minh quyền với repository khác.

Nếu image có thể chạy độc lập và Docker Engine đã sẵn sàng:

```bash
docker compose up -d api
docker compose ps
docker compose down
```

Một image pull được nhưng container có thể không chạy vì thiếu config, secret, network, port hoặc kiến trúc CPU tương thích. Đó là lỗi **runtime**, cần xử lý riêng.

### 9.4. Nộp bằng chứng mà không lộ bí mật

Ghi lại loại registry, image reference (ẩn namespace nếu thuộc nội bộ nhạy cảm), kết quả `config --quiet` và `pull`, cùng thông báo lỗi đã được làm sạch nếu có. Không nộp token, password, `config.json` hay ảnh terminal hiển thị secret.

Khi xong, nếu cần đăng xuất khỏi tài khoản thử:

```bash
docker logout registry.example.com
```

Logout xóa credential local phù hợp, không đảm bảo thu hồi token phía registry.

## 10. Lỗi thường gặp và xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| `unauthorized`, HTTP 401 | Chưa login, token sai/hết hạn, CLI dùng config khác. | Login đúng hostname, kiểm tra token hợp lệ và user/`DOCKER_CONFIG`. |
| `denied` hoặc HTTP 403 | Danh tính hợp lệ nhưng thiếu quyền pull/push repository. | Kiểm tra policy, namespace và scope của token. |
| `manifest unknown`, `not found` | Sai image/repository/tag hoặc registry che resource thiếu quyền. | Đối chiếu image reference và quyền thực tế với provider. |
| `no basic auth credentials` | Docker/Buildx không tìm thấy credential phù hợp. | Kiểm tra login, helper, CI config và registry host. |
| `error getting credentials`, `docker-credential-... not found` | Helper được cấu hình nhưng thiếu binary/không truy cập keychain được. | Kiểm tra `credsStore`/`credHelpers`, `PATH` và helper hiện có. |
| `x509: certificate signed by unknown authority` | Registry dùng CA chưa được tin cậy. | Cài CA/chuỗi chứng chỉ hợp lệ theo hướng dẫn Docker/provider; không bỏ kiểm tra TLS để chữa tạm. |
| `connection refused`, `timeout`, lỗi DNS | Sai host/port, proxy, firewall, mạng hoặc registry không hoạt động. | Kiểm tra kết nối mạng từ Docker daemon/builder và CLI, DNS/TLS. |
| HTTP 429/`toomanyrequests` | Registry giới hạn pull. | Xem quota, giảm pull lặp, dùng mirror/cache được cho phép. |
| Login thành công nhưng Compose pull lỗi | Sai hostname, thiếu quyền repository, tag không tồn tại, khác user. | Kiểm tra image reference, token scope, `DOCKER_CONFIG` và terminal chạy lệnh. |
| PowerShell login được, WSL không | Cấu hình Docker CLI/credential helper khác nhau. | Login/thiết lập helper trong môi trường thực sự chạy Compose. |
| Pull được nhưng `up` lỗi | Lỗi daemon, image architecture, file secret, mount, port hoặc ứng dụng. | Kiểm tra `docker compose ps`/`logs` và cấu hình runtime. |
| Pull được nhưng push bị từ chối | Token chỉ có quyền read hoặc repository policy chặn push. | Dùng đúng credential publish với scope write giới hạn. |

**Phân biệt lỗi xác thực với lỗi hạ tầng:** không sửa Compose YAML để “chữa” HTTP 401; không đăng nhập lại để sửa file mount bị thiếu; không tắt TLS để che lỗi chứng chỉ.

## 11. Tình huống tự đánh giá

### Tình huống 1 — Có secret nhưng không pull được image

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    secrets:
      - registry_token

secrets:
  registry_token:
    file: ./secrets/registry-token.txt
```

**Hỏi:** Vì sao `docker compose pull api` vẫn có thể báo `unauthorized`?

**Đáp án:** `secrets` ở đây được cấp cho container sau khi image đã pull, không cấp cho Docker CLI để xác thực với registry. Cần login/credential helper đúng host và repository.

### Tình huống 2 — Login thành công nhưng bị từ chối push

`docker login registry.example.com` báo thành công, `docker compose pull api` thành công, nhưng `docker compose push api` trả `denied`.

**Đáp án:** Token có thể chỉ có quyền đọc. Kiểm tra scope write/push của repository và policy registry. Không tăng quyền bằng cách đặt token admin vào YAML.

### Tình huống 3 — CI runner không thấy login của laptop

Người phát triển đã login trên Docker Desktop, còn CI runner Linux báo `no basic auth credentials`.

**Đáp án:** Docker CLI trên runner có user/config riêng; phải cấp credential CI thông qua secret store, OIDC hoặc robot token, rồi login ở runner bằng stdin hoặc helper. Không sao chép `~/.docker/config.json` của người phát triển sang CI.

### Tình huống 4 — Stack cần ba loại bí mật

Ứng dụng cần pull API image private, tải npm dependency từ repository private lúc build và kết nối PostgreSQL lúc chạy.

**Đáp án:** Registry credential qua Docker CLI/helper; npm token qua BuildKit build secret; password DB qua Compose runtime secret hoặc secret manager. Không gộp ba nhu cầu vào một biến môi trường trong Compose YAML.

### Tình huống 5 — Chẩn đoán đúng lớp lỗi

`docker compose pull api` thành công nhưng `docker compose up -d` thất bại vì volume không mount được.

**Đáp án:** Quyền truy cập registry cho image đã được xác minh. Lỗi mới thuộc host/runtime, kiểm tra đường dẫn, quyền mount và Docker context. Không cần thay credential registry để giải quyết.

### Checklist hoàn thành

- Tôi đăng nhập và pull được image private **không ghi username/password/token vào Compose YAML**.
- Tôi biết hostname[:port] của registry khác với namespace/repository trong image reference.
- Tôi dùng `--password-stdin` hoặc credential helper thay vì truyền token trực tiếp trên command line.
- Tôi kiểm soát `DOCKER_CONFIG`, CI secret store, quyền token và dọn thông tin xác thực khi kết thúc job.
- Tôi phân biệt registry credential, runtime secret và BuildKit secret.
- Tôi phân biệt lỗi 401/403, tag không tồn tại, lỗi helper/TLS/mạng và lỗi runtime.
- Tôi biết `docker logout` không nhất thiết thu hồi token tại registry provider.

## Tài liệu tham khảo

- [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/) — đăng nhập registry, `--password-stdin`, credential store và hostname.
- [Docker Docs — Docker CLI configuration](https://docs.docker.com/reference/cli/docker/) — `config.json`, `credsStore`, `credHelpers` và `DOCKER_CONFIG`.
- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/) — image từ private registry.
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/), [up](https://docs.docker.com/reference/cli/docker/compose/up/) và [push](https://docs.docker.com/reference/cli/docker/compose/push/) — pull, chạy và đẩy image.
- [Docker Docs — Registry authentication for builds](https://docs.docker.com/build/building/registry-auth/) — credential của Docker/Buildx khi pull/push image.
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — secret cho runtime và build.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — cung cấp dữ liệu bí mật cho bước build mà không để lại trong image.
