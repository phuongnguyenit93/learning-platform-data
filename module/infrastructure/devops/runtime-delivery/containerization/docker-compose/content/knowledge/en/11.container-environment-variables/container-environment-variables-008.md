# Quản lý tệp mẫu `.env.example` và dữ liệu riêng của từng môi trường

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vai trò của `.env.example` trong một repository Docker Compose và vì sao nó **không phải tệp biến Compose tự động nạp**.
- Tổ chức biến cấu hình chung, biến dành riêng cho **development**, **integration test/CI** và **staging/production** mà không đặt thông tin nhạy cảm trong Git.
- Phân biệt `.env` / `--env-file` dùng để **nội suy Compose**, với `services.<tên>.env_file` và `environment` dùng để **cấp biến vào container**.
- Thiết kế tệp mẫu có tên biến, giá trị mặc định **không bí mật**, hướng dẫn cho biến bắt buộc, đồng thời tránh đồng bộ credential thật.
- Dùng `docker compose config` để xác minh bộ giá trị của từng môi trường; chẩn đoán sai lệch do biến shell, đường dẫn, tệp chưa tạo và thứ tự ưu tiên.
- Đưa quy trình trên vào onboarding, lập trình nhóm và CI mà vẫn giữ stack nhiều container có khả năng tái tạo.

Bài thuộc chương **Biến môi trường container** của module **DEVOPS_DOCKER_COMPOSE**. Phạm vi module là khai báo và vận hành ứng dụng nhiều container qua service, network, volume, biến môi trường, healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, quản lý phụ thuộc, secrets và dữ liệu bền vững. Trong phạm vi đó, **quản lý bộ giá trị cấu hình** là nhiệm vụ tách biệt với **khai báo cấu trúc ứng dụng**: cùng một tệp Compose có thể dùng cho nhiều môi trường mà không phải sửa image, service hoặc logic của ứng dụng mỗi lần.

## 1. `.env.example` là hợp đồng cấu hình, không phải kho mật khẩu

Một repository có thể chứa:

```text
project/
├── compose.yaml
├── .env.example       # Mẫu được commit, không có credential thật
├── .env               # Bản local của từng người, không commit
├── .gitignore
└── app/
    └── ...
```

Ý nghĩa của hai tệp:

| Tệp | Vai trò | Có nên commit? | Ai cung cấp giá trị? |
| --- | --- | --- | --- |
| `.env.example` | **Hợp đồng/danh mục**: liệt kê tên biến, giá trị mẫu không nhạy cảm, giải thích các biến cần thiết. | **Có**, nếu nội dung chỉ là giá trị minh họa an toàn. | Nhóm phát triển bảo trì cùng mã nguồn. |
| `.env` | Giá trị cụ thể cho phiên làm việc/địa phương, có thể khác theo từng máy. | **Không**, nếu có dữ liệu cá nhân/môi trường hoặc bí mật. | Mỗi thành viên tạo từ mẫu; có thể được công cụ dev cấp. |
| `env/dev.env`, `env/ci.env` | Bộ giá trị dành riêng cho môi trường và được chọn bằng `--env-file`. | Tùy chính sách; **không commit** nếu có dữ liệu riêng hoặc bí mật. | Lập trình viên, CI job hoặc hệ thống quản lý cấu hình. |
| `env/dev.env.example` | Mẫu cho riêng môi trường dev. | Có, với giá trị an toàn. | Nhóm phát triển. |
| Secret store / vault | Mật khẩu, token, khóa riêng, giá trị không nên lưu trong file mẫu hoặc Git. | Không lưu giá trị trong repository. | Hệ thống quản lý bí mật/identity của tổ chức. |

**Quy tắc rất quan trọng:** Docker Compose có thể tự tìm tệp `.env` mặc định (tùy working directory, project directory và cách chọn file), nhưng **không tự tìm `.env.example`**. Tên `.env.example` là **quy ước làm việc của nhóm**, không phải một cơ chế nạp biến đặc biệt.

Vì vậy, sau khi clone repository, học viên cần **sao chép/khởi tạo một file được Compose sử dụng**, hoặc truyền file qua `--env-file`. Chỉ có `.env.example` trong repo không chứng minh Compose đã nhận những giá trị bên trong nó.

### 1.1. Một tệp mẫu tốt nên chứa gì?

Ví dụ `.env.example`:

```dotenv
# Giá trị minh họa không bí mật dành cho môi trường local.
# Sao chép thành .env và thay đổi cho máy của bạn.

APP_MODE=development
LOG_LEVEL=info
WEB_PORT=8080
IMAGE_TAG=alpine

# Các biến bắt buộc phải được xác định rõ trong compose.yaml.
# Ví dụ CI có thể đặt APP_MODE=integration và WEB_PORT=18080.

# Mật khẩu, token, khóa riêng KHÔNG được ghi giá trị thật ở đây.
# Hãy dùng secret store/Compose secrets theo quy trình dự án.
```

Đặc điểm tốt:

1. **Đầy đủ tên biến được cấu hình công khai**: người mới biết cần chuẩn bị những gì.
2. **Giá trị mặc định an toàn và sử dụng được để thực hành**, nhưng không chứa tên host nội bộ nhạy cảm, token hoặc dữ liệu người dùng.
3. **Đơn vị và ý nghĩa rõ ràng**: `WEB_PORT` là cổng **trên host**, `LOG_LEVEL` có thể nhận `debug/info/warn`, `APP_MODE` có tập giá trị do ứng dụng quy định.
4. **Biến bắt buộc được tài liệu hóa**: nơi cấp giá trị, cách kiểm tra và người chịu trách nhiệm, không dùng chuỗi giống mật khẩu thật để “lấp chỗ trống”.
5. **Thay đổi đồng bộ với code/Compose**: khi thêm hoặc bỏ biến trong ứng dụng, cập nhật mẫu và hướng dẫn kiểm tra ngay trong cùng thay đổi.

**Không** đưa access token thật, mật khẩu database thật, private key, cookie đăng nhập, chuỗi kết nối chứa credential, hoặc URL có thông tin nhạy cảm vào tệp mẫu. Một URL/hostname demo như `localhost` thường an toàn hơn đường dẫn hạ tầng production.

## 2. Từ mẫu đến tệp riêng của người phát triển

### 2.1. Tạo tệp local từ mẫu

Trên Linux/macOS/WSL Bash:

```bash
cp .env.example .env
```

Trên PowerShell:

```powershell
Copy-Item .env.example .env
```

Mở `.env` vừa tạo, chỉ sửa các giá trị phù hợp với máy local, ví dụ `WEB_PORT=8088` nếu port 8080 đã được ứng dụng khác sử dụng.

**Không cần đổi `compose.yaml` chỉ để chỉnh giá trị này.** Mục tiêu là giữ cấu trúc dịch vụ nhất quán, đưa khác biệt môi trường vào lớp giá trị cấu hình.

Nếu project dùng nhiều file có tên cụ thể theo môi trường, không nhất thiết phải tạo `.env`. Ví dụ:

```bash
cp env/dev.env.example env/dev.env
docker compose --env-file ./env/dev.env config --quiet
```

Trong trường hợp đó, file `env/dev.env` được chọn **tường minh** bằng `--env-file`, giảm phụ thuộc vào `.env` mặc định.

### 2.2. Những lệnh nên chạy sau khi tạo file

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

Nếu dùng file riêng:

```bash
docker compose --env-file ./env/dev.env config --quiet
docker compose --env-file ./env/dev.env config --services
```

`config --quiet` kiểm tra mô hình Compose mà **không tạo container**. `config --services` cho biết những service được nhận diện; nó **không** xác nhận Docker Engine đã chạy hoặc container thật đang healthy.

Khi có bí mật trong nguồn biến, **không đăng nguyên output của `docker compose config` hoặc `config --environment`** lên log công khai vì các lệnh đó có thể hiển thị giá trị đã nội suy. Chỉ dùng `--quiet` cho bước kiểm tra tự động thông thường.

### 2.3. Khi nào cần tạo tệp riêng cho mỗi môi trường?

Bạn có thể dùng một trong hai mô hình sau:

- **Mô hình đơn giản cho cá nhân**: `.env.example` được commit, `.env` được bỏ qua trong Git; dùng `docker compose up` từ đúng thư mục project.
- **Mô hình rõ ràng cho nhiều môi trường**: `env/dev.env.example`, `env/ci.env.example` được commit; mỗi môi trường có file giá trị riêng như `env/dev.env`, `env/ci.env` hoặc nguồn biến do CI secret store cấp. Lệnh luôn dùng `--env-file` tường minh.

Không bắt buộc dùng cả hai mô hình cùng lúc. Nếu vừa có `.env`, vừa có `env/dev.env`, lại thêm biến shell, người vận hành phải hiểu quy tắc ưu tiên mới tránh sai giá trị.

## 3. Phân biệt nội suy Compose với biến bên trong container

Bốn tên sau dễ gây nhầm lẫn:

| Thành phần | Được xử lý ở đâu? | Dùng để làm gì? |
| --- | --- | --- |
| `.env` | Docker Compose CLI khi đọc cấu hình. | Cung cấp giá trị nội suy như image tag, host port và giá trị được tham chiếu bằng cú pháp `${VAR}`. |
| `--env-file ./env/dev.env` | Tùy chọn **toàn cục** của lệnh `docker compose`. | Chọn tệp biến cho quá trình nội suy Compose; thay đường dẫn `.env` mặc định. |
| `services.api.env_file` | Thuộc tính **bên trong YAML**, thuộc service. | Đọc các cặp tên/giá trị và **đưa vào môi trường của container** thuộc service đó. |
| `services.api.environment` | Thuộc tính **bên trong YAML**, thuộc service. | Đặt/ghi đè các biến môi trường của container, có thể sử dụng giá trị đã nội suy. |

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./defaults/runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

Giả sử `.env` chứa `APP_MODE=integration`, `LOG_LEVEL=debug` và `defaults/runtime.env` chứa `FEATURE_FLAG=false`:

- Compose dùng `.env` để **nội suy** `APP_MODE` và `LOG_LEVEL`.
- `environment` đưa **APP_MODE=integration** và **LOG_LEVEL=debug** vào container.
- `env_file` đưa **FEATURE_FLAG=false** vào container.
- Một biến khác chỉ có trong `.env` nhưng **không được tham chiếu** trong `environment` và **không xuất hiện** trong `env_file` sẽ **không tự động** được đưa vào container.

**Điểm then chốt:** tệp `.env.example` không thay thế `env_file` của service. Việc sao chép `.env.example` thành `.env` giúp Compose có nguồn để nội suy; muốn ứng dụng trong container nhận giá trị, Compose file phải chỉ rõ cách truyền vào.

### 3.1. Ưu tiên bên trong container

Nếu cùng một biến xuất hiện ở nhiều nguồn, Docker Compose có thứ tự ưu tiên cho **môi trường container**. Theo tài liệu Docker, xét các nguồn điển hình:

1. `docker compose run -e VAR=...` với lệnh `run`.
2. Giá trị trong `environment` hoặc `env_file` được nội suy từ shell/nguồn file biến của Compose theo quy tắc ưu tiên tương ứng.
3. Giá trị khai báo trực tiếp ở `environment`.
4. Giá trị từ `env_file` của service.
5. `ENV` mặc định bên trong image nếu Compose không cấp giá trị thay thế.

Với một service cụ thể, giá trị trong `environment` ghi đè giá trị cùng tên từ `env_file`, **kể cả nếu giá trị được khai báo là chuỗi rỗng**. Không nên suy rằng `env_file` sẽ thắng chỉ vì nằm “gần” container hơn.

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./defaults/runtime.env
    environment:
      LOG_LEVEL: "debug"
```

Nếu `defaults/runtime.env` có `LOG_LEVEL=info` thì container nhận `debug`. Để tránh sự phụ thuộc khó kiểm soát, mỗi nhóm nên quy định rõ biến nào đến từ tệp runtime chung và biến nào được override trong `environment`.

Tài liệu: [Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) và [Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).

## 4. Tổ chức file cho development, CI và production

Một layout có kiểm soát:

```text
project/
├── compose.yaml
├── .env.example                # Mẫu onboarding đơn giản
├── .env                        # Local nếu sử dụng cơ chế mặc định; không commit
├── .gitignore
├── defaults/
│   └── runtime.env             # Chỉ chứa runtime defaults không nhạy cảm, được commit
└── env/
    ├── dev.env.example         # Mẫu giá trị dev, được commit
    ├── ci.env.example          # Mẫu giá trị CI, được commit
    ├── dev.env                 # Giá trị cụ thể, không commit
    └── ci.env                  # Sinh trong CI, không commit
```

Không phải mọi project cần đúng cấu trúc này. Cốt lõi là **phân biệt rõ tệp nào là mẫu, tệp nào là dữ liệu riêng và tệp nào được chủ động đưa vào container**.

| Môi trường | Cách lấy giá trị | Quy tắc quản lý |
| --- | --- | --- |
| **Development** | Sao chép từ `env/dev.env.example` thành `env/dev.env` rồi dùng `--env-file`. | File riêng trên máy; có giá trị local an toàn, không commit credential. |
| **Integration test/CI** | CI cấp biến hoặc sinh `env/ci.env` từ template và biến đã kiểm soát. | Không dùng token của máy phát triển; file CI là artifact tạm, không chia sẻ công khai. |
| **Staging/production** | Cấu hình được quản lý theo release và secret store/identity của tổ chức. | Không sao chép `.env` của developer; kiểm soát quyền, review thay đổi và backup dữ liệu liên quan. |
| **Runtime defaults không nhạy cảm** | `defaults/runtime.env` với giá trị chung. | Có thể commit nếu chỉ chứa thông số an toàn và không thay đổi theo bí mật của từng môi trường. |

### 4.1. Nên để gì trong `.env.example` và file mẫu riêng?

Ví dụ `env/dev.env.example`:

```dotenv
APP_MODE=development
LOG_LEVEL=debug
WEB_PORT=8088
```

Ví dụ `env/ci.env.example`:

```dotenv
APP_MODE=integration
LOG_LEVEL=info
WEB_PORT=18088
```

Ví dụ `defaults/runtime.env` (không có bí mật, được commit):

```dotenv
FEATURE_FLAG=false
REQUEST_TIMEOUT_SECONDS=10
```

Ở CI, dùng `env/ci.env.example` làm **nguồn danh mục** các tên và giá trị mặc định đã được review; hệ thống CI có thể sinh `env/ci.env` hoặc cấp biến shell tương ứng. Không coi file `.example` là “môi trường CI thật” nếu CI phải có giá trị động như mã job, địa chỉ service hoặc secret. Thông số nhạy cảm phải được cấp qua cơ chế riêng.

### 4.2. Cập nhật mẫu cùng thay đổi ứng dụng

Khi thêm `REQUEST_TIMEOUT_SECONDS` vào ứng dụng, cùng một pull request nên:

1. Bổ sung tên và ý nghĩa trong `.env.example` hoặc tệp mẫu môi trường liên quan.
2. Đặt giá trị mặc định an toàn hoặc khai báo rõ rằng biến **bắt buộc**.
3. Bổ sung/điều chỉnh cách cấp biến trong Compose (`environment`, `env_file` hoặc secret file).
4. Bổ sung kiểm tra cấu hình tương ứng trong CI.
5. Xem xét tác động nếu thay default ở dev, test và production.

Bỏ sót cập nhật tệp mẫu thường khiến người mới clone project gặp lỗi “môi trường của tôi thiếu biến”, còn CI có thể dùng một giá trị fallback khác mà người viết không dự kiến.

## 5. Cấu hình Git để không commit dữ liệu riêng

Trong `.gitignore` ở gốc repo, một mẫu thường dùng:

```gitignore
# Không theo dõi file biến local
.env
.env.*

# Giữ lại các file mẫu
!.env.example
!.env.*.example

# Các file biến cụ thể ở thư mục env/
env/*.env

# File kết thúc bằng .env.example là mẫu, không bị loại
!env/*.env.example
```

Ý nghĩa:

- `.env` và `.env.dev`/`.env.ci` ở gốc được bỏ qua.
- `.env.example` và `.env.dev.example` vẫn có thể được đưa vào Git.
- `env/dev.env` và `env/ci.env` được bỏ qua; `env/dev.env.example` và `env/ci.env.example` vẫn có thể theo dõi.
- `defaults/runtime.env` ở thư mục khác không bị quy tắc `env/*.env` áp dụng, vì đây là file chung **đã xác minh không có secret**.

**Hạn chế của `.gitignore`:** nó ngăn Git **tự động thêm file chưa được track**, không xóa dữ liệu đã commit từ lịch sử Git. Nếu secret từng được đưa vào commit, chỉ thêm `.gitignore` là **không đủ**: phải thu hồi/xoay vòng secret theo quy trình an ninh và xử lý lịch sử/artifact nếu cần.

Các lệnh kiểm tra sau chỉ dùng trên repository của bạn, không cần đưa nội dung file bí mật lên mạng:

```bash
git status --short
git check-ignore -v .env env/dev.env
git ls-files .env env/dev.env
```

`git check-ignore` giúp xem file nào bị bỏ qua theo quy tắc nào; `git ls-files` giúp phát hiện file local đã **bị track trước đó**. Không chạy thao tác loại file khỏi index hoặc sửa lịch sử Git khi chưa xác định quyền sở hữu và quy trình xử lý secret của nhóm.

**Lưu ý:** `.dockerignore` và `.gitignore` có mục đích khác nhau. File không được commit vẫn có thể nằm trong build context nếu `.dockerignore` không loại nó. Nếu build có `COPY . .`, hãy bổ sung quy tắc loại `.env`, tệp riêng từng môi trường và secrets khỏi context.

## 6. Cú pháp file biến và những lỗi nhỏ khó phát hiện

Tệp `.env` / file biến Compose thường gồm các cặp `KEY=VALUE`, comment bắt đầu bằng `#`, dòng trống và giá trị có thể được quote.

```dotenv
APP_MODE=development
LOG_LEVEL="debug"
FEATURE_FLAG=false
PUBLIC_URL=http://localhost:8088
```

Những lưu ý:

- `#` trong giá trị không quote có thể được hiểu khác khi có hoặc không có khoảng trắng trước nó; giá trị chứa dấu cách hoặc ký tự đặc biệt nên được quote đúng.
- Trong file biến của Compose, giá trị **không quote** và **double-quoted** có thể được nội suy; giá trị **single-quoted** thường được xử lý như literal. Đừng sao chép logic parser của Bash hoặc shell script và giả định hành vi giống hệt.
- Biến boolean trong YAML `environment` nên quote khi muốn giữ đúng dạng chuỗi như `"true"` hoặc `"false"`; tránh để YAML parser biến nó thành kiểu boolean ngoài ý muốn.
- Các tệp có tên `.env` là **tệp dữ liệu**, không phải script shell bắt buộc chạy. Không chạy `source .env` hoặc `. .env` một cách máy móc: các cú pháp được Compose chấp nhận không nhất thiết tương đương shell, và thực thi file không tin cậy có rủi ro.
- Một biến đặt **rỗng** khác với biến **chưa đặt**. Quy tắc fallback khi nội suy phụ thuộc biểu thức đang dùng.

### 6.1. Bắt buộc, mặc định, và rỗng

Xét:

```yaml
services:
  api:
    image: "myorg/api:${IMAGE_TAG:-dev}"
    environment:
      APP_MODE: "${APP_MODE:?Phải cung cấp APP_MODE}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
      OPTIONAL_NOTE: "${OPTIONAL_NOTE-default}"
```

| Biểu thức | Khi biến chưa đặt | Khi biến có giá trị rỗng |
| --- | --- | --- |
| `${VAR:-default}` | Dùng `default` | Dùng `default` |
| `${VAR-default}` | Dùng `default` | Giữ rỗng |
| `${VAR:?message}` | Báo lỗi | Báo lỗi |
| `${VAR?message}` | Báo lỗi | Cho phép rỗng |

Dùng `${APP_MODE:?...}` giúp **thất bại sớm** trong `docker compose config --quiet` nếu môi trường thiếu giá trị bắt buộc, thay vì khởi chạy ứng dụng rồi mới phát hiện. Tuy nhiên, việc định nghĩa các biến mặc định không nên che giấu một giá trị thực sự bắt buộc đối với production.

**Không** dùng fallback như `${DATABASE_PASSWORD:-changeme}` trong cấu hình production. Đây là ví dụ dễ khiến người chạy vô tình tạo một database với mật khẩu yếu nếu secret thật bị thiếu. Với password database, ưu tiên **Compose secrets** hoặc secret store.

## 7. Bài thực hành: một Compose file, hai bộ biến riêng

Bài thực hành dùng một service Alpine để in các giá trị **không nhạy cảm**, đồng thời có service Nginx với port được nội suy. Bạn sẽ kiểm tra bằng `config`, sau đó có thể chạy container thử trên Docker Engine.

### 7.1. Chuẩn bị cấu trúc

```text
compose-env-lab/
├── compose.yaml
├── .env.example
├── .gitignore
├── defaults/
│   └── runtime.env
└── env/
    ├── dev.env.example
    ├── ci.env.example
    ├── dev.env
    └── ci.env
```

Tạo các tệp mẫu như sau.

**`.env.example`:**

```dotenv
# Thông số công khai của lab
APP_MODE=development
LOG_LEVEL=info
WEB_PORT=8080
```

**`env/dev.env.example`:**

```dotenv
APP_MODE=development
LOG_LEVEL=debug
WEB_PORT=8088
```

**`env/ci.env.example`:**

```dotenv
APP_MODE=integration
LOG_LEVEL=info
WEB_PORT=18088
```

**`defaults/runtime.env`:**

```dotenv
FEATURE_FLAG=false
REQUEST_TIMEOUT_SECONDS=10
```

**`compose.yaml`:**

```yaml
name: "${COMPOSE_LAB_NAME:-compose-env-lab}"

services:
  inspector:
    image: alpine:3.20
    env_file:
      - ./defaults/runtime.env
    environment:
      APP_MODE: "${APP_MODE:?Phải đặt APP_MODE}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
    command:
      - sh
      - -c
      - |
        printf 'mode=%s level=%s flag=%s\n' "$$APP_MODE" "$$LOG_LEVEL" "$$FEATURE_FLAG"

  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
```

Giải thích ngắn:

- `APP_MODE` và `LOG_LEVEL` được lấy từ file biến **dùng để nội suy** rồi cấp qua `environment` cho `inspector`.
- `FEATURE_FLAG` đi vào container từ `env_file: ./defaults/runtime.env`; nó không cần nằm trong file `--env-file`.
- `WEB_PORT` được nội suy vào port phía host của Nginx; nó không tự trở thành một biến trong container Nginx.
- `$$APP_MODE` và các biến tương tự trong `command` có dấu `$$` để **ngăn Compose nội suy sớm**; shell bên trong container mới mở rộng thành giá trị runtime.
- `COMPOSE_LAB_NAME` có default `compose-env-lab` để phân biệt project. Nếu cần chạy song song dev/CI trên **cùng daemon**, sẽ dùng `-p` khác nhau trong lệnh.

### 7.2. Tạo file riêng từ mẫu

Bash:

```bash
cp env/dev.env.example env/dev.env
cp env/ci.env.example env/ci.env
```

PowerShell:

```powershell
Copy-Item env/dev.env.example env/dev.env
Copy-Item env/ci.env.example env/ci.env
```

Các file này chỉ chứa dữ liệu lab, không có secrets. Trong project thực tế, `env/ci.env` có thể do runner tạo hoặc biến được cấp trực tiếp bởi CI.

### 7.3. Kiểm tra cấu hình dev không cần chạy container

Chạy trong `compose-env-lab`:

```bash
docker compose version
docker compose --env-file ./env/dev.env -p env_dev config --quiet
docker compose --env-file ./env/dev.env -p env_dev config --services
```

Kỳ vọng `config --quiet` thành công và `config --services` liệt kê `inspector` cùng `web`.

Có thể xem mô hình đầy đủ **chỉ vì lab không có secret**:

```bash
docker compose --env-file ./env/dev.env -p env_dev config
```

Tìm những giá trị sau:

| Trường trong mô hình | Giá trị dự kiến ở dev |
| --- | --- |
| Tên project | `env_dev` (do `-p` ưu tiên hơn `name:`) |
| `inspector.environment.APP_MODE` | `development` |
| `inspector.environment.LOG_LEVEL` | `debug` |
| `inspector.environment.FEATURE_FLAG` | `false` từ service `env_file` |
| `web` host port | `8088` |
| `web` image | `nginx:alpine` |

Trong output chuẩn hóa, Compose có thể hiển thị `env_file` đã được resolve thành các biến trong `environment`, và port theo dạng mapping; đừng kỳ vọng từng dòng tương ứng nguyên văn với YAML gốc.

### 7.4. So sánh kết quả CI

```bash
docker compose --env-file ./env/ci.env -p env_ci config --quiet
docker compose --env-file ./env/ci.env -p env_ci config
```

Kỳ vọng `APP_MODE=integration`, `LOG_LEVEL=info`, host port `18088`. `FEATURE_FLAG=false` vẫn đến từ `defaults/runtime.env`, vì nó là giá trị chung được cấp qua service `env_file`.

Nếu kết quả khác bảng, xem liệu shell đã đặt `APP_MODE`, `WEB_PORT` hoặc `LOG_LEVEL` chưa. Biến shell có thể **ghi đè** giá trị cùng tên trong `--env-file`. Với CI, nên kiểm soát rõ môi trường job và không để biến cũ vô tình tác động.

### 7.5. Quan sát biến bên trong container (tùy chọn)

Khi Docker Engine chạy được Linux containers và tải được Alpine:

```bash
docker compose --env-file ./env/dev.env -p env_dev run --rm inspector
```

Kỳ vọng in ra các giá trị tương đương:

```text
mode=development level=debug flag=false
```

Lệnh `run --rm` tạo container một lần để thực thi command rồi xóa container sau khi kết thúc. Giá trị `FEATURE_FLAG` xuất hiện vì file `defaults/runtime.env` được cấp **vào container**.

Chạy bản CI:

```bash
docker compose --env-file ./env/ci.env -p env_ci run --rm inspector
```

Kỳ vọng:

```text
mode=integration level=info flag=false
```

Các lệnh này chỉ in cấu hình không nhạy cảm của lab. **Không dùng `env`/`printenv` để in toàn bộ môi trường** nếu ứng dụng thật chứa mật khẩu hoặc token.

### 7.6. Kiểm tra cổng Nginx nếu cần

Khi host port còn trống và Docker Engine hoạt động:

```bash
docker compose --env-file ./env/dev.env -p env_dev up -d web
docker compose --env-file ./env/dev.env -p env_dev ps
```

Mở `http://127.0.0.1:8088`, sẽ thấy trang mặc định Nginx nếu image và network hoạt động bình thường. Dọn stack bằng **đúng bộ tham số đã dùng**:

```bash
docker compose --env-file ./env/dev.env -p env_dev down
```

Không chạy cả hai bản dev/CI cùng host port nếu bạn đã đặt trùng `WEB_PORT`. Trong môi trường thật, project name khác nhau không tự làm các host port trở nên độc lập.

### 7.7. Thử lỗi biến bắt buộc

Tạo file `env/empty.env` chỉ chứa:

```dotenv
WEB_PORT=19090
```

Đảm bảo shell **không** có `APP_MODE`. Chạy:

```bash
docker compose --env-file ./env/empty.env config --quiet
```

Kỳ vọng thất bại do biểu thức `${APP_MODE:?Phải đặt APP_MODE}`. Đây là lỗi **cố ý** để xác minh cơ chế báo thiếu cấu hình trước khi tạo container. Xóa file `env/empty.env` sau bài lab nếu không cần; không dùng nó để triển khai.

Nếu bạn thấy lệnh vẫn thành công, có thể `APP_MODE` đang đến từ môi trường shell. Kiểm tra nguồn biến một cách an toàn; trong project này không có credential nên có thể xem `docker compose --env-file ./env/empty.env config --environment`, nhưng với hệ thống thật lệnh này có thể làm lộ dữ liệu nhạy cảm.

## 8. Quy tắc kiểm soát biến cho CI và nhóm

Một quy trình đủ an toàn và tái tạo được nên có các bước:

1. **Xác định danh mục biến từ mẫu**: tên, kiểu dữ liệu, mặc định, phạm vi môi trường, biến bắt buộc và nơi lưu secret.
2. **Chọn bộ file rõ ràng**: `-f compose.yaml` và override tương ứng; `--env-file` chính xác cho môi trường; `-p` riêng cho job.
3. **Cấp dữ liệu không nhạy cảm** từ cấu hình được review. Cấp secrets qua CI secret store/identity hoặc file secret có quyền hạn chế, không qua repo.
4. **Kiểm tra sớm** bằng `docker compose ... config --quiet` với đúng file/biến sẽ dùng khi `up`.
5. **Kiểm tra mô hình tối thiểu**: `config --services`, `config --images`, danh sách port/healthcheck đã dự kiến; chỉ in mô hình đầy đủ khi dữ liệu đã được kiểm soát.
6. **Chạy runtime** và xác minh healthcheck, log, kết nối service, dữ liệu volume và secret mount bằng cách không lộ giá trị secret.
7. **Dọn bằng đúng project và Docker context**, không dùng `down -v` nếu cần giữ named volume.

Ví dụ khung CI có file và giá trị đã được tạo từ pipeline:

```bash
docker context show
docker compose \
  -f compose.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --quiet

docker compose \
  -f compose.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  up -d
```

`env/ci.env` ở đây phải tồn tại trong job. Nếu pipeline cần kết hợp file base và override, thêm `-f compose.ci.yaml` vào **cả hai lệnh** và dùng cùng danh sách khi kiểm tra/truy vấn/dọn. Việc đổi file `--env-file` giữa validation và runtime làm giảm giá trị kiểm tra trước triển khai.

### 8.1. Bí mật nên nằm ở đâu?

| Loại giá trị | Khuyến nghị |
| --- | --- |
| Port, log level, chế độ phát triển, tên service nội bộ không nhạy cảm | Có thể nằm trong `.env.example` hoặc file runtime defaults được review. |
| Token registry để Docker pull/push image | Dùng Docker CLI credential helper/login và CI secret store, **không** đặt trong Compose YAML. |
| Mật khẩu DB, API token cho ứng dụng lúc chạy | Compose `secrets` hoặc secret manager của runtime; không commit giá trị thật. |
| Credential chỉ dùng khi Docker build tải dependency | BuildKit build secrets/secret mount; không `COPY` vào image. |
| Địa chỉ/tài khoản nhạy cảm riêng production | Quản lý trong hệ cấu hình/secret store có phân quyền và audit, không đặt giá trị thật trong mẫu. |

**Lưu ý:** Không phải vì một biến có tên `PASSWORD` thì Compose tự xem nó là secret. `environment` và `env_file` là cơ chế đặt biến tiến trình, không phải kho mã hóa bí mật. Nếu không thể chuyển ứng dụng sang đọc file secret ngay, phải đánh giá rủi ro và bảo vệ nguồn cấp theo chính sách tổ chức.

### 8.2. Secret và database đã khởi tạo

Ví dụ PostgreSQL dùng:

```yaml
services:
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

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

File `./secrets/db_password.txt` phải được tạo/cấp an toàn ngoài Git. Thay file secret hoặc tệp `.env` **không tự thay đổi** mật khẩu đã lưu trong PostgreSQL nếu database đã khởi tạo trong named volume; muốn đổi mật khẩu cần thực hiện quy trình database riêng. Đây là lý do quản lý biến môi trường phải đi kèm hiểu biết về dữ liệu bền vững.

## 9. Những lỗi thường gặp

| Quan sát | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| Clone repo có `.env.example` nhưng Compose báo thiếu biến | File mẫu không được tự động nạp. | Sao chép thành `.env` hoặc truyền file cụ thể qua `--env-file`. |
| `docker compose config` dùng port khác với file dev | Shell đặt `WEB_PORT` từ trước, hoặc lệnh đang đọc `.env` khác. | Kiểm tra shell, `--env-file`, working directory và project directory. |
| Container không có biến dù `.env` có giá trị | `.env` chỉ là nguồn nội suy, chưa được cấp qua `environment`/`env_file`. | Thêm tham chiếu phù hợp trong service hoặc dùng `env_file`. |
| Giá trị trong `env_file` không đúng | Có nhiều `env_file`; file sau ghi đè file trước hoặc `environment` ghi đè. | Kiểm tra thứ tự file và trường `environment` của service. |
| Compose báo không tìm thấy `env_file` | Tệp không tồn tại hoặc đường dẫn tính theo Compose file/base khác dự tính. | Kiểm tra path, file đầu tiên của `-f` và working directory. |
| Compose chấp nhận YAML nhưng runtime lỗi | `config` không kiểm tra đầy đủ network/port/image/secret/permission. | Kiểm tra Docker Engine, `ps`, `logs`, image, mounts và healthcheck. |
| CI dùng nhầm giá trị dev | Pipeline dùng `.env` mặc định hoặc tái sử dụng `COMPOSE_FILE`/`--env-file` cũ. | Chỉ định bộ file và nguồn biến rõ ràng cho mỗi job, xác minh trước `up`. |
| `.env` vẫn xuất hiện trong commit dù đã thêm `.gitignore` | File đã được Git track từ trước. | Kiểm tra `git ls-files`, áp dụng quy trình gỡ khỏi index/lịch sử và thu hồi secret nếu bị lộ. |
| Build image chứa `.env` local | `.gitignore` không ảnh hưởng tới Docker build context. | Loại file bằng `.dockerignore`, tránh `COPY . .` bừa bãi. |
| Port 8088 trên máy dev đang bị chiếm | Giá trị host port trùng dịch vụ khác. | Chọn `WEB_PORT` khác trong file local; `config` chỉ hiển thị cấu hình, không kiểm tra port rảnh. |
| Đổi password trong `.env` nhưng DB không nhận | Database đã khởi tạo trong named volume, hoặc biến password chưa được cấp đúng. | Kiểm tra cách cấp secret và quy trình đổi mật khẩu của DB. |
| Log CI lộ token sau `config` | In môi trường và mô hình chứa giá trị nhạy cảm. | Sử dụng `--quiet` và hạn chế log; quay vòng token nếu đã lộ. |

## 10. Bài tập tự đánh giá

### Câu 1 — `.env.example` đã đủ chưa?

Repo có `compose.yaml` với `APP_MODE: "${APP_MODE:?required}"` và file `.env.example` chứa `APP_MODE=development`. Một người clone repo rồi chạy `docker compose config --quiet`, không có `APP_MODE` trong shell hoặc file `.env`.

**Đáp án:** Compose có thể báo thiếu `APP_MODE`, vì `.env.example` **không được tự nạp**. Người học cần tạo `.env` từ mẫu hoặc dùng `--env-file .env.example` **chỉ cho mục đích kiểm tra tĩnh không nhạy cảm**, hoặc file giá trị riêng của môi trường. Trong thực tế nên tạo file riêng được Git bỏ qua.

### Câu 2 — Biến có được đưa vào container không?

Tệp `.env` có `FEATURE_FLAG=true`, nhưng Compose service chỉ có `image: alpine:3.20`, không có `environment`/`env_file`.

**Đáp án:** Không thể kết luận container nhận `FEATURE_FLAG=true` chỉ vì `.env` tồn tại. Compose không tự truyền toàn bộ `.env` vào container; phải cấu hình truyền biến rõ ràng.

### Câu 3 — Ai thắng khi giá trị trùng nhau?

`env/dev.env` có `LOG_LEVEL=debug`. Shell có `LOG_LEVEL=warn`. Compose khai báo `environment.LOG_LEVEL: "${LOG_LEVEL:-info}"` và chạy `docker compose --env-file env/dev.env config`.

**Đáp án:** Biến shell được dùng để nội suy nên giá trị hiệu lực là `warn`. Trong trường hợp khác, nếu service còn có `env_file` đặt `LOG_LEVEL=trace` thì trường `environment` đã được nội suy vẫn ghi đè `env_file`.

### Câu 4 — Hai môi trường dùng chung một file Compose

Nhóm dùng cùng `compose.yaml` trên máy dev và CI. Dev yêu cầu `WEB_PORT=8088`, CI yêu cầu `WEB_PORT=18088`. Cần làm gì?

**Đáp án:** Duy trì một `compose.yaml` dùng `${WEB_PORT}` hoặc fallback phù hợp; tạo file mẫu riêng dev/CI và cung cấp bộ giá trị tương ứng qua `--env-file`. Trong CI dùng project name/host port tách biệt, kiểm tra `config --quiet` với đúng file rồi mới `up`.

### Câu 5 — Secret đã bị commit

Bạn phát hiện file `.env` chứa token thật đã nằm trong Git history, sau đó thêm nó vào `.gitignore`.

**Đáp án:** `.gitignore` không xóa token khỏi commit cũ. Cần thu hồi hoặc xoay vòng token ngay theo chính sách an ninh, kiểm tra logs/artifacts liên quan và phối hợp xử lý Git history đúng quy trình. Từ đó duy trì `.env.example` chỉ chứa ví dụ an toàn, không chứa token thật.

### Checklist hoàn thành

- Tôi hiểu `.env.example` là **tài liệu mẫu** cần bảo trì, không tự được Compose nạp.
- Tôi biết tạo `.env` hoặc tệp dành riêng cho dev/CI từ mẫu và bỏ dữ liệu riêng khỏi Git.
- Tôi phân biệt nguồn biến cho **nội suy Compose** với nguồn biến **bên trong container**.
- Tôi hiểu thứ tự ưu tiên shell, `--env-file`, `environment` và `env_file` trong ngữ cảnh tương ứng.
- Tôi có thể chạy `docker compose config --quiet` bằng bộ biến của từng môi trường và giải thích mô hình cuối.
- Tôi biết tránh commit secrets, không lộ dữ liệu khi log và không nhầm `.gitignore` với `.dockerignore`.
- Tôi giữ nguyên tắc **cùng tập file và biến đầu vào** trong validation, runtime và cleanup của CI.

## Tài liệu tham khảo

- [Docker Docs — Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/) — tách biến theo môi trường, chú ý bảo mật và thứ tự ưu tiên.
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — `.env`, `--env-file`, cú pháp `${VAR}` và nguồn nội suy.
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) — ưu tiên biến trong môi trường container.
- [Docker Docs — Set environment variables within containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/) — `environment` và `env_file`.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/) — `env_file`, `environment` và các thuộc tính service.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra mô hình được nội suy/chuẩn hóa mà không chạy container.
- [Docker Docs — Manage secrets securely](https://docs.docker.com/compose/how-tos/use-secrets/) — cấp secrets tại runtime không cần để giá trị thật trong tệp mẫu.
- [Docker Docs — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files) — loại file riêng khỏi build context trước khi đóng gói image.
