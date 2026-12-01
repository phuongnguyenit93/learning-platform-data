# Đối chiếu ưu tiên giữa tùy chọn CLI, environment, env_file và ENV của image trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Biến môi trường container  
> **Bài học:** Đối chiếu ưu tiên giữa tùy chọn CLI, environment, env_file và ENV của image

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **biến để nội suy tệp Compose** với **biến môi trường mà tiến trình container thực sự nhận**.
2. Xác định thứ tự ưu tiên giữa tùy chọn CLI `docker compose run -e`, `environment`, `env_file` của service và `ENV` trong Dockerfile/image.
3. Giải thích cách giá trị từ shell hoặc `.env` tham gia nội suy mà không tự động trở thành biến trong container.
4. Phân tích xung đột khi cùng một tên biến xuất hiện ở nhiều lớp, kể cả trường hợp giá trị rỗng, biến không được đặt và nhiều `env_file`.
5. Kiểm tra cấu hình bằng `docker compose config`, môi trường của container bằng `docker compose exec`/`run`, và metadata image bằng `docker image inspect`.
6. Dựng một stack phát triển với Dockerfile, service ứng dụng, PostgreSQL, mạng nội bộ, named volume, secret và healthcheck để tái hiện bài toán trên laptop hoặc CI.
7. Tránh vô tình lộ secret qua biến môi trường, log hoặc đầu ra của lệnh inspect.

## 1. Câu hỏi chính: Khi có nhiều giá trị cho cùng một biến, giá trị nào thắng?

Giả sử image của ứng dụng được build với:

~~~dockerfile
ENV APP_MODE=image
~~~

Một tệp `runtime.env` lại chứa:

~~~dotenv
APP_MODE=env-file
~~~

Trong `compose.yaml`, service có:

~~~yaml
services:
  app:
    image: example-app:dev
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: compose-environment
~~~

Khi container của service `app` được tạo từ cấu hình này, `APP_MODE` có giá trị **`compose-environment`**. Lý do: `environment` được khai báo trực tiếp trên service được ưu tiên so với biến cùng tên trong `env_file`; cả hai đều ghi đè giá trị `ENV` có sẵn trong image.

Nếu tạo **một container chạy một lần** bằng lệnh:

~~~bash
docker compose run --rm -e APP_MODE=cli app printenv APP_MODE
~~~

giá trị hiển thị sẽ là **`cli`**. Tùy chọn `-e` trên `docker compose run` có ưu tiên cao nhất cho **container one-off mà lệnh đó tạo**.

Tuy nhiên, lệnh này **không thay đổi** giá trị `APP_MODE` của container đã được khởi tạo bằng `docker compose up -d`. Đây là một điểm rất hay bị hiểu nhầm khi chẩn đoán sự cố.

### Vì sao phải biết thứ tự ưu tiên?

Trong stack nhiều container, cùng một cấu hình có thể đến từ nhiều nơi:

- Dockerfile của team ứng dụng đặt giá trị mặc định bằng `ENV`.
- File `env_file` chứa thiết lập theo môi trường phát triển hoặc kiểm thử tích hợp.
- `environment` ghi đè một số biến quan trọng cho service.
- Shell của CI cung cấp biến để nội suy giá trị động.
- Lệnh `docker compose run -e` kiểm tra một trường hợp riêng mà không thay đổi toàn bộ stack.

Nếu không phân biệt các lớp này, một lỗi kết nối service có thể bị đổ cho network hoặc healthcheck, trong khi nguyên nhân thực sự là tiến trình container nhận nhầm `DB_HOST`, `APP_MODE` hay cổng ứng dụng.

## 2. Hai giai đoạn khác nhau: nội suy Compose và tạo môi trường container

Đây là mô hình quan trọng nhất của bài.

### Giai đoạn A — Compose đọc và nội suy cấu hình

Compose xử lý biểu thức dạng `${VARIABLE}` trong YAML. Nguồn để nội suy thường gồm biến của shell, tệp `.env` mặc định hoặc tệp chọn qua `--env-file` theo quy tắc riêng của Compose.

Ví dụ:

~~~dotenv
# .env — được Compose dùng để nội suy
APP_MODE=local
~~~

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Compose thay `${APP_MODE:-development}` bằng `local` khi đọc YAML, rồi khi tạo container sẽ cấp biến `APP_MODE=local` cho tiến trình.

**Tại sao biến có mặt trong container?** Vì `environment` đã **tham chiếu** biến và chuyển kết quả nội suy vào cấu hình service; **không phải** vì chỉ cần có dòng `APP_MODE=local` trong `.env` là container tự nhận nó.

### Giai đoạn B — Docker tạo môi trường cho tiến trình container

Ở giai đoạn này, Docker/Compose kết hợp:

- `ENV` đã được nhúng trong image.
- Các biến đọc từ `env_file` của service.
- Các biến của `environment` trong service sau khi nội suy.
- Override `-e` khi tạo container bằng `docker compose run`.

Kết quả được cung cấp cho tiến trình chạy trong container dưới dạng các cặp `KEY=VALUE`.

~~~mermaid
flowchart TD
    SH["Shell + .env / --env-file"] --> INT["Compose nội suy giá trị trong YAML"]
    Y["compose.yaml"] --> INT
    INT --> SERV["Cấu hình service sau nội suy"]
    DF["Dockerfile ENV / image ENV"] --> ENV["Môi trường container"]
    FILE["service env_file"] --> ENV
    SERV -->|"service environment"| ENV
    CLI["docker compose run -e"] -->|"override cho one-off container"| ENV
    ENV --> PROC["Tiến trình ứng dụng trong container"]
~~~

**Ghi nhớ:** `.env` và `--env-file` của **CLI** là những nguồn phục vụ nội suy Compose; `env_file` nằm **trong service** là đầu vào cho môi trường container. Chúng có thể dùng các tệp có nội dung tương tự nhưng không phải một cơ chế.

## 3. Bảng thứ tự ưu tiên đối với biến môi trường container

Tài liệu Docker Compose mô tả các nguồn theo thứ tự ưu tiên, từ cao xuống thấp:

| Mức | Nguồn | Cách hiểu |
| --- | --- | --- |
| **1 — Cao nhất** | `docker compose run -e KEY=VALUE` hoặc `--env KEY=VALUE` | Ghi đè cho **container one-off** do lệnh `run` tạo |
| **2** | Giá trị được lấy từ shell hoặc file môi trường **qua nội suy** và được đưa vào `environment` hay `env_file` | Shell/`.env` chỉ có tác dụng vì cấu hình service dùng giá trị đó |
| **3** | Giá trị khai báo trực tiếp trong `environment` của service | Ví dụ `APP_MODE: development` |
| **4** | Giá trị khai báo trong `env_file` của service | Ví dụ `APP_MODE=dev` trong `runtime.env` |
| **5 — Thấp nhất** | `ENV` có sẵn trong image (từ Dockerfile hoặc base image) | Giá trị mặc định khi các lớp trên không cung cấp cùng biến |

Bảng trên giúp nhận diện nguồn gốc giá trị. Khi cần giải quyết xung đột **trong một cấu hình service thực tế**, hãy áp dụng những quy tắc rõ ràng sau:

1. **`run -e KEY=VALUE` thắng** đối với container do lệnh `run` tạo, dù key đó đã có ở các lớp khác.
2. **`environment` thắng `env_file`** đối với cùng một key, kể cả khi giá trị trong `environment` là chuỗi rỗng.
3. **`env_file` thắng `ENV`** của image nếu file cung cấp key đó.
4. **`ENV` của image được giữ lại** nếu không có nguồn service/CLI nào ghi đè hoặc gỡ bỏ key.
5. **Shell hay `.env` không tự ghi đè `ENV` trong image** nếu service không tham chiếu hoặc chuyển các biến đó vào container.

Dòng “nội suy từ shell/file” ở mức 2 không có nghĩa tồn tại một lớp môi trường tự động được thêm vào mọi container: nội suy phải đi qua cấu hình mà Compose sử dụng. Trong `environment` và `env_file`, cần đọc **giá trị hiệu lực của service** trước khi kết luận nguồn thắng.

### Bảng ví dụ một key

Giả sử image có `APP_MODE=image` và file runtime có `APP_MODE=env-file`.

| Cấu hình tạo container | `APP_MODE` nhận được | Lý do |
| --- | --- | --- |
| Không có `environment` và `env_file` | `image` | Chỉ còn mặc định từ image |
| Có `env_file` | `env-file` | File runtime thắng image |
| Có `env_file` và `environment: {APP_MODE: literal}` | `literal` | Service environment thắng file |
| Có `environment: {APP_MODE: "${APP_MODE:-dev}"}`, shell có `APP_MODE=ci` | `ci` | Compose nội suy `ci` vào service environment |
| Dùng cấu hình `environment: APP_MODE: literal`, shell lại có `APP_MODE=ci` | `literal` | Không có tham chiếu để shell ghi đè literal |
| `run -e APP_MODE=cli` trên service có `environment` | `cli` | CLI override cho container one-off |

Bảng này là khung suy luận cho mọi service, từ API đến worker hay database.

## 4. `ENV` trong Dockerfile: lớp mặc định của image

### 4.1. Tạo image có giá trị mặc định

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.21

ENV APP_MODE=image
ENV LOG_LEVEL=error
ENV ONLY_IMAGE=from-image
ENV EMPTY_VALUE=from-image

CMD ["sleep", "3600"]
~~~

Khi chạy container **không có các override cùng tên**, tiến trình nhận các giá trị của `ENV`.

Điểm cần phân biệt:

- `ENV` được lưu vào metadata của image và được dùng làm mặc định khi tạo container.
- `ENV` có thể được kế thừa từ base image và bị Dockerfile hiện tại ghi đè.
- `ENV` **khác `ARG`**: `ARG` là tham số build-time; không tự động tạo biến runtime trong container.
- Giá trị `ENV` không phải secret. Người có quyền kiểm tra image có thể đọc metadata này bằng `docker image inspect`.

### 4.2. Kiểm tra metadata image

Giả sử image được gắn tag `env-precedence-probe:dev`:

~~~bash
docker image inspect env-precedence-probe:dev --format '{{json .Config.Env}}'
~~~

Lệnh trả về danh sách biến được gắn vào image, có thể bao gồm cả `PATH` và biến do base image khai báo.

**Đừng nhầm:** metadata image không nhất thiết bằng môi trường thực của một container đã được tạo, vì Compose có thể ghi đè nhiều key khi khởi động container. Muốn xác nhận runtime, phải kiểm tra container.

## 5. `env_file` trong service: nạp cấu hình runtime từ tệp

### 5.1. Khai báo một file

Ví dụ `config/runtime.env`:

~~~dotenv
APP_MODE=from-env-file
LOG_LEVEL=warning
ONLY_ENV_FILE=from-file
EMPTY_VALUE=from-file
~~~

Cấu hình:

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    env_file:
      - ./config/runtime.env
~~~

Kết quả cho `app` khi chạy:

| Key | Giá trị | Nguồn |
| --- | --- | --- |
| `APP_MODE` | `from-env-file` | `config/runtime.env` |
| `LOG_LEVEL` | `warning` | `config/runtime.env` |
| `ONLY_ENV_FILE` | `from-file` | `config/runtime.env` |
| `EMPTY_VALUE` | `from-file` | `config/runtime.env` |
| `ONLY_IMAGE` | `from-image` | Image, vì file không ghi đè key này |

`env_file` thường phù hợp với nhiều biến không nhạy cảm phục vụ một service. Đường dẫn tương đối của `env_file` được Compose phân giải theo quy tắc tệp Compose/project; đừng nhầm với đường dẫn của tham số CLI `--env-file`, vốn được giải quyết theo thư mục gọi lệnh.

### 5.2. Nhiều file: file sau thắng trong phạm vi `env_file`

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    env_file:
      - ./config/common.env
      - ./config/ci.env
~~~

`config/common.env`:

~~~dotenv
APP_MODE=common
LOG_LEVEL=info
CACHE_ENABLED=true
~~~

`config/ci.env`:

~~~dotenv
APP_MODE=ci
LOG_LEVEL=debug
~~~

Khi không có `environment` ghi đè, kết quả:

- `APP_MODE=ci` và `LOG_LEVEL=debug` do file **`ci.env` nằm sau** ghi đè.
- `CACHE_ENABLED=true` vẫn được giữ từ `common.env` vì file thứ hai không thay key đó.

File sau **không xóa sạch** toàn bộ các key từ file trước; nó chỉ tác động lên những key mà nó khai báo.

### 5.3. File `env_file` không phải “.env mặc định”

Hai cách viết dưới đây có ý nghĩa khác nhau:

~~~bash
docker compose --env-file config/ci.env config
~~~

Cờ `--env-file` ở **CLI** chọn nguồn để Compose nội suy YAML.

~~~yaml
services:
  app:
    env_file:
      - ./config/ci.env
~~~

Trường `env_file` ở **service** yêu cầu Compose cấp các cặp `KEY=VALUE` trong file đó **cho container**. Có thể chủ động dùng cùng một file cho hai mục đích, nhưng không nên đánh đồng chúng hoặc dựa vào việc chúng có tên giống nhau.

### 5.4. Lưu ý về file env nâng cao

Một số phiên bản Compose hỗ trợ dạng dài cho `env_file` với `path`, `required` hoặc `format`. Khi dùng tùy chọn nâng cao, kiểm tra phiên bản Compose thực tế trên máy phát triển và CI. Mục tiêu bài này là **ưu tiên nguồn biến** nên các ví dụ sử dụng cú pháp phổ biến `- ./config/runtime.env` để tránh yêu cầu phiên bản không cần thiết.

## 6. `environment`: override có chủ đích tại cấp service

Cả hai cú pháp sau có thể biểu thị cùng các biến:

**Dạng mapping:**

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    environment:
      APP_MODE: development
      LOG_LEVEL: "info"
~~~

**Dạng danh sách:**

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    environment:
      - APP_MODE=development
      - LOG_LEVEL=info
~~~

Mapping dễ đọc khi có nhiều key; danh sách `KEY=VALUE` phù hợp khi nhóm quen định dạng env. Giá trị runtime được tiến trình nhận như chuỗi. Trong dạng mapping, nên **đặt dấu nháy** quanh `"false"`, `"5432"` và các giá trị có thể bị YAML hiểu thành kiểu boolean/number.

### 6.1. `environment` thắng `env_file` kể cả khi rỗng

Giả sử `config/runtime.env`:

~~~dotenv
APP_MODE=from-file
LOG_LEVEL=warning
EMPTY_VALUE=from-file
~~~

Và service:

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    env_file:
      - ./config/runtime.env
    environment:
      APP_MODE: from-environment
      LOG_LEVEL: "info"
      EMPTY_VALUE: ""
~~~

Container sẽ có:

~~~text
APP_MODE=from-environment
LOG_LEVEL=info
EMPTY_VALUE=
~~~

Dòng `EMPTY_VALUE: ""` **không có nghĩa bỏ qua key** để rơi xuống `env_file`. Nó ghi đè bằng một **chuỗi rỗng có chủ đích**. Nếu ứng dụng coi giá trị rỗng là cấu hình không hợp lệ, bạn cần bắt lỗi hoặc dùng biểu thức `${VARIABLE:?message}` trong trường hợp thích hợp.

### 6.2. Không có giá trị khác với giá trị rỗng

Đối chiếu hai tình huống:

~~~yaml
environment:
  EMPTY_VALUE: ""
~~~

Ở đây key có giá trị **chuỗi rỗng**.

~~~yaml
environment:
  OPTIONAL_VALUE:
~~~

Ở đây giá trị **không được chỉ rõ**. Compose sẽ cố phân giải biến `OPTIONAL_VALUE` từ môi trường cấu hình khi áp dụng cú pháp này; nếu không tìm được giá trị thì biến có thể **không được đặt** trong container. Không được mặc nhiên hiểu `OPTIONAL_VALUE:` là một chuỗi rỗng.

Một cách kiểm tra thực tế:

~~~bash
docker compose exec app sh -c 'printenv EMPTY_VALUE; echo "empty rc=$?"'
docker compose exec app sh -c 'printenv OPTIONAL_VALUE; echo "optional rc=$?"'
~~~

- `printenv EMPTY_VALUE` khi biến tồn tại nhưng rỗng thường in dòng rỗng và trả exit code 0.
- `printenv OPTIONAL_VALUE` khi biến không tồn tại thường trả exit code khác 0.

Điểm phân biệt này quan trọng với ứng dụng mà **unset** dùng mặc định nội bộ, còn **empty** được hiểu là một giá trị được cấp rõ ràng.

## 7. `docker compose run -e`: override của CLI cho container chạy một lần

Lệnh `run` tạo **one-off container** từ cấu hình service và cho phép override môi trường:

~~~bash
docker compose run --rm -e APP_MODE=from-cli app printenv APP_MODE
~~~

`-e APP_MODE=from-cli` thắng `environment`, `env_file` và `ENV` của image đối với container **mới được tạo bởi lệnh này**.

### 7.1. Đừng nhầm `run` với `up`

| Lệnh | Hành vi chính | Có ghi đè môi trường container hiện có không? |
| --- | --- | --- |
| `docker compose up -d app` | Tạo/chạy service container của stack | Áp dụng cấu hình service khi container được tạo/tạo lại |
| `docker compose run --rm -e APP_MODE=cli app ...` | Tạo một one-off container, chạy lệnh được chỉ định | **Không** thay đổi container service đã được `up` tạo |
| `docker compose exec app printenv APP_MODE` | Chạy lệnh trong container service đang chạy | Quan sát giá trị runtime của lệnh mới |
| `docker compose exec -e APP_MODE=probe app printenv APP_MODE` | Cấp biến cho **lệnh exec mới** | Không sửa môi trường tiến trình chính hay container khác |

Ví dụ, sau khi `up -d` đã tạo `app` với `APP_MODE=local`:

~~~bash
docker compose run --rm -e APP_MODE=cli app printenv APP_MODE
docker compose exec app printenv APP_MODE
~~~

Kết quả lần lượt có thể là `cli` và `local`. Điều đó hoàn toàn bình thường: hai lệnh kiểm tra **hai container khác nhau**.

### 7.2. Dùng `-e KEY` khi muốn lấy giá trị từ môi trường gọi lệnh

Ngoài `-e KEY=VALUE`, Compose hỗ trợ cách khai báo không ghi giá trị, ví dụ:

~~~bash
docker compose run --rm -e APP_MODE app printenv APP_MODE
~~~

Trong trường hợp phù hợp, Compose phân giải giá trị từ môi trường đang gọi lệnh/nguồn nội suy. Để kiểm thử **giá trị mong đợi một cách chắc chắn**, đặc biệt trên CI, ưu tiên `-e APP_MODE=known-value` thay vì dựa vào trạng thái shell khó nhìn thấy. Khi biến không được thiết lập, hành vi unset có thể khác với việc truyền chuỗi rỗng có chủ đích.

### 7.3. Dùng `--no-deps` khi chỉ kiểm tra environment của một service

Nếu service phụ thuộc database, một lệnh `run` có thể khởi động dependency. Khi chỉ muốn xem biến của image/service, có thể dùng:

~~~bash
docker compose run --rm --no-deps -e APP_MODE=cli app printenv APP_MODE
~~~

`--no-deps` tránh khởi động service phụ thuộc trong lần kiểm tra đó. Đây là cách giảm thao tác không cần thiết; nó **không phải** cách chạy integration test, vì database thật sẽ không được chuẩn bị chỉ bằng lệnh này.

## 8. Thực hành đầy đủ: kiểm chứng từng tầng ưu tiên trên một stack Compose

Bài lab dùng:

- Service `probe` được build từ Dockerfile để có các biến `ENV` ở lớp image.
- Tệp `config/runtime.env` để cấp biến qua `env_file`.
- `environment` trên `probe` để ghi đè một số key.
- Lệnh `docker compose run -e` để quan sát CLI override.
- PostgreSQL dùng secret và named volume, kết nối với `probe` qua mạng nội bộ. Database có healthcheck để minh họa stack phát triển nhiều service.

Mục đích chính là quan sát **biến runtime** một cách có kiểm soát, không yêu cầu API kết nối database bằng SQL trong bài này.

### 8.1. Cấu trúc thư mục

~~~text
env-precedence-lab/
├── compose.yaml
├── .env.example
├── .env
├── .gitignore
├── probe/
│   ├── Dockerfile
│   └── .dockerignore
├── config/
│   └── runtime.env
└── secrets/
    └── db_password.txt
~~~

Tạo các thư mục trước khi điền nội dung file. **Bash/Zsh:**

~~~bash
mkdir -p env-precedence-lab/probe env-precedence-lab/config env-precedence-lab/secrets
cd env-precedence-lab
printf '%s' 'demo-local-password' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force env-precedence-lab\probe | Out-Null
New-Item -ItemType Directory -Force env-precedence-lab\config | Out-Null
New-Item -ItemType Directory -Force env-precedence-lab\secrets | Out-Null
Set-Location env-precedence-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'demo-local-password',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Mật khẩu ví dụ chỉ dùng cục bộ; trong dự án thực hãy cấp secret qua hệ thống quản lý phù hợp và không commit vào Git.

### 8.2. `probe/Dockerfile`

~~~dockerfile
FROM alpine:3.21

ENV APP_MODE=image
ENV LOG_LEVEL=error
ENV ONLY_IMAGE=from-image
ENV ONLY_ENV_FILE=from-image-fallback
ENV EMPTY_VALUE=from-image

CMD ["sleep", "3600"]
~~~

Các giá trị này được lưu trong image và là mức ưu tiên thấp nhất khi Compose cấp biến trùng tên.

### 8.3. `probe/.dockerignore`

~~~dockerignore
.git
.env
*.log
secrets/
~~~

Vì build context của `probe` là `./probe`, tệp `.dockerignore` có hiệu lực cho thư mục đó. Secret của PostgreSQL nằm ngoài context và không được sao chép vào image.

### 8.4. `config/runtime.env`

~~~dotenv
APP_MODE=from-env-file
LOG_LEVEL=warning
ONLY_ENV_FILE=from-env-file
EMPTY_VALUE=from-env-file
RUNTIME_SOURCE=env-file
~~~

Đây là file **runtime** được tham chiếu bởi `env_file` trong service `probe`. Nó không phải file `.env` được Compose tự động dùng để nội suy các biểu thức trong YAML.

### 8.5. `.env.example` và `.env`

Nội dung `.env.example`:

~~~dotenv
APP_MODE=local
~~~

Sao chép thành `.env` trước khi chạy.

Bash/Zsh:

~~~bash
cp .env.example .env
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

Giá trị `APP_MODE=local` trong `.env` được dùng ở bước **nội suy** của trường `environment.APP_MODE` trong cấu hình dưới đây. Nó không tự đẩy mọi biến từ `.env` vào container.

### 8.6. `.gitignore`

~~~gitignore
.env
secrets/
~~~

Có thể commit `.env.example` và `config/runtime.env` khi file này **không chứa bí mật**. Không commit mật khẩu hoặc token. Ngay cả khi biến trong `env_file` không chứa secret, hãy kiểm tra nội dung file trước khi đưa vào repo.

### 8.7. `compose.yaml`

~~~yaml
name: env_precedence_lab

services:
  probe:
    build:
      context: ./probe
      dockerfile: Dockerfile
    image: env-precedence-probe:dev
    env_file:
      - ./config/runtime.env
    environment:
      APP_MODE: "${APP_MODE:-compose-default}"
      LOG_LEVEL: "info"
      EMPTY_VALUE: ""
      RUNTIME_SOURCE: service-environment
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Điểm cần chú ý:

- `probe` dùng image build từ Dockerfile nên có các biến mặc định `ENV`.
- `env_file` nạp `runtime.env` vào môi trường `probe`.
- `environment.APP_MODE` được **nội suy từ `.env` hoặc shell**; các key khác trong `environment` được khai báo trực tiếp.
- `LOG_LEVEL` và `RUNTIME_SOURCE` bị `environment` ghi đè so với `env_file`.
- `EMPTY_VALUE: ""` ghi đè bằng chuỗi rỗng dù file và image đều có giá trị không rỗng.
- `ONLY_ENV_FILE` không được `environment` khai báo nên lấy giá trị từ `env_file`.
- `ONLY_IMAGE` không được service/CLI ghi đè nên tiếp tục lấy từ image.
- `db` dùng secret file thay vì đưa mật khẩu vào `environment`, và named volume `dbdata` giữ dữ liệu.
- `depends_on` chờ healthcheck PostgreSQL khi khởi tạo `probe`; tuy vậy `probe` chỉ chạy `sleep`, không kết nối DB. Đây là điều kiện phụ thuộc phục vụ mô hình stack, **không phải bài kiểm tra SQL**.
- Không publish database ra host; service `probe` có thể dùng hostname `db` trong mạng `backend` nếu có chương trình truy cập database.

### 8.8. Bảng kết quả dự kiến trước khi chạy

Giả sử shell **không** đặt `APP_MODE` và `.env` chứa `APP_MODE=local`:

| Key bên trong `probe` | Trong image `ENV` | `runtime.env` | `environment` của service | Giá trị cuối |
| --- | --- | --- | --- | --- |
| `APP_MODE` | image | from-env-file | `${APP_MODE:-compose-default}` → local | **local** |
| `LOG_LEVEL` | error | warning | info | **info** |
| `ONLY_IMAGE` | from-image | — | — | **from-image** |
| `ONLY_ENV_FILE` | from-image-fallback | from-env-file | — | **from-env-file** |
| `EMPTY_VALUE` | from-image | from-env-file | `""` | **rỗng** |
| `RUNTIME_SOURCE` | — | env-file | service-environment | **service-environment** |
| `DB_HOST` | — | — | db | **db** |

Mục `APP_MODE` minh họa **giá trị shell/.env có thể ảnh hưởng runtime qua nội suy**. Nó không chứng minh `.env` có quyền ghi đè trực tiếp image ENV khi không có tham chiếu.

### 8.9. Build, chạy và đối chiếu

Tại thư mục `env-precedence-lab`:

~~~bash
docker compose config --quiet
docker compose build probe
docker compose up -d
docker compose ps
~~~

Sau khi database healthy và `probe` đang chạy:

~~~bash
docker compose exec probe printenv APP_MODE
docker compose exec probe printenv LOG_LEVEL
docker compose exec probe printenv ONLY_IMAGE
docker compose exec probe printenv ONLY_ENV_FILE
docker compose exec probe printenv EMPTY_VALUE
docker compose exec probe printenv RUNTIME_SOURCE
docker compose exec probe printenv DB_HOST
~~~

Kết quả kỳ vọng theo bảng là:

~~~text
APP_MODE         -> local
LOG_LEVEL        -> info
ONLY_IMAGE       -> from-image
ONLY_ENV_FILE    -> from-env-file
EMPTY_VALUE      -> (dòng rỗng)
RUNTIME_SOURCE   -> service-environment
DB_HOST          -> db
~~~

Các mũi tên ở trên là **bảng minh họa kết quả**, không phải output nguyên văn của `printenv`: mỗi lần `printenv KEY` chỉ in **giá trị của một key**.

Muốn xem tất cả các biến vừa kiểm tra bằng một lệnh:

~~~bash
docker compose exec probe sh -c 'env | sort'
~~~

Lệnh `env` có thể hiển thị cả những biến khác do image/runtime cung cấp, nên không kỳ vọng danh sách chỉ gồm những key trong bảng.

### 8.10. Thử override qua CLI

~~~bash
docker compose run --rm --no-deps -e APP_MODE=from-cli probe printenv APP_MODE
docker compose exec probe printenv APP_MODE
~~~

Lệnh đầu dự kiến in `from-cli`; lệnh thứ hai vẫn in `local`. Cùng một service nhưng **hai container khác nhau**.

Thử override nhiều key trong one-off container:

~~~bash
docker compose run --rm --no-deps \
  -e APP_MODE=from-cli \
  -e LOG_LEVEL=trace \
  probe sh -c 'printenv APP_MODE; printenv LOG_LEVEL; printenv ONLY_IMAGE'
~~~

Kết quả kỳ vọng: `from-cli`, `trace`, `from-image`. CLI override không xóa những biến không bị ghi đè.

Trên PowerShell, viết cùng lệnh **trên một dòng** để tránh nhầm dấu nối dòng của Bash:

~~~powershell
docker compose run --rm --no-deps -e APP_MODE=from-cli -e LOG_LEVEL=trace probe sh -c 'printenv APP_MODE; printenv LOG_LEVEL; printenv ONLY_IMAGE'
~~~

### 8.11. Thử shell override nội suy nhưng không override literal

Trong Bash/Zsh:

~~~bash
APP_MODE=from-shell docker compose config
~~~

Trong PowerShell:

~~~powershell
$env:APP_MODE = 'from-shell'
docker compose config
Remove-Item Env:APP_MODE
~~~

Kết quả `environment.APP_MODE` trong cấu hình hiệu lực sẽ thành `from-shell`, vì YAML có tham chiếu `${APP_MODE:-compose-default}`.

Nếu đổi YAML từ:

~~~yaml
APP_MODE: "${APP_MODE:-compose-default}"
~~~

thành:

~~~yaml
APP_MODE: fixed-literal
~~~

thì `APP_MODE` bên trong container sẽ là **`fixed-literal`** khi tạo lại, dù shell có `APP_MODE=from-shell`, bởi không còn phép nội suy trên key đó.

Đừng dùng lệnh `docker compose config` để kết luận rằng container **đang chạy** đã được cập nhật. Cần để Compose tạo lại container khi cấu hình thay đổi, sau đó kiểm tra bằng `exec`.

### 8.12. Dọn môi trường

~~~bash
docker compose down
~~~

Lệnh trên xóa container và mạng do project tạo nhưng **giữ named volume `dbdata` theo mặc định**. Không dùng `docker compose down -v` nếu còn cần dữ liệu của PostgreSQL. Khi muốn reset bài thực hành trống dữ liệu, chỉ xóa volume sau khi đã xác nhận rõ tác động.

## 9. `docker compose config`, `inspect` và `exec` cho ta biết những gì?

Các công cụ khác nhau trả lời những câu hỏi khác nhau.

| Công cụ | Trả lời | Giới hạn |
| --- | --- | --- |
| `docker compose config --quiet` | Tệp Compose có được phân tích hợp lệ không? | Không chạy image, không xác thực runtime |
| `docker compose config` | Các giá trị của `environment`/`env_file` đã được Compose hợp nhất như thế nào? | Không hiển thị đầy đủ `ENV` từ image và không bao gồm override của lệnh `run -e` chưa chạy |
| `docker compose config --environment` | Giá trị nào Compose sử dụng để **nội suy** YAML? | Không phải danh sách cuối cùng của toàn bộ biến trong container |
| `docker image inspect IMAGE --format '{{json .Config.Env}}'` | Image mặc định có những `ENV` nào? | Không cho biết override khi tạo container |
| `docker container inspect CONTAINER_ID` | Docker đã cấu hình container như thế nào, gồm metadata env | Có thể lộ secret nếu cấu hình chứa giá trị nhạy cảm |
| `docker compose exec SERVICE printenv KEY` | Tiến trình exec trong container service nhận giá trị key nào? | Không tự chứng minh ứng dụng đã đọc lại biến sau khi khởi động |
| `docker compose run --rm -e KEY=VALUE SERVICE ...` | One-off container nhận override CLI ra sao? | Không sửa container của `up` |

### `config` và image `ENV` có thể khác nhau

Một người có thể thấy trong `docker compose config`:

~~~yaml
environment:
  APP_MODE: local
  LOG_LEVEL: info
~~~

rồi kết luận container chỉ có hai biến trên. Điều đó sai: image có thể còn `PATH`, `ONLY_IMAGE`, cùng các biến khác từ Dockerfile hoặc base image. `config` thể hiện mô hình Compose, còn image và Docker runtime bổ sung lớp còn lại.

### Khi thay cấu hình, có cần tạo lại container?

Có. Môi trường của tiến trình đã khởi động không tự cập nhật chỉ vì bạn sửa `compose.yaml`, `.env` hoặc `runtime.env`. Sau khi thay, chạy lại Compose để áp dụng cấu hình và xem Compose có tái tạo container hay không:

~~~bash
docker compose up -d
docker compose ps
docker compose exec probe printenv APP_MODE
~~~

Nếu cần ép kiểm tra việc tạo lại trong môi trường demo:

~~~bash
docker compose up -d --force-recreate probe
~~~

Việc ép tạo lại là thao tác có thể gây ngắt dịch vụ; không áp dụng tùy tiện trên môi trường dùng chung. Với ứng dụng có state, dữ liệu cần nằm ở volume phù hợp và đã có kế hoạch bảo toàn.

## 10. Biến rỗng, biến unset và nguyên tắc kiểm thử

Một key có thể ở ba trạng thái:

| Trạng thái | Ví dụ | Ý nghĩa thường gặp |
| --- | --- | --- |
| **Không được đặt** | Không có key trong môi trường cuối | Ứng dụng có thể dùng mặc định nội bộ |
| **Được đặt nhưng rỗng** | `KEY=` | Ứng dụng nhận chuỗi rỗng |
| **Được đặt có giá trị** | `KEY=value` | Ứng dụng nhận chuỗi `value` |

Ba trạng thái này không phải lúc nào cũng có cùng ý nghĩa nghiệp vụ. Ví dụ `DATABASE_URL=` có thể làm một ứng dụng lỗi, trong khi nếu biến không tồn tại, ứng dụng lại chọn cấu hình local.

### 10.1. `environment` rỗng có thể che mất giá trị hợp lệ

Nếu file runtime có:

~~~dotenv
DATABASE_HOST=db
~~~

nhưng YAML chứa:

~~~yaml
environment:
  DATABASE_HOST: ""
~~~

thì tiến trình sẽ nhận `DATABASE_HOST` rỗng, **không tự quay về** `db` của `env_file`. Đây là lý do một override thiếu giá trị có thể phá kết nối mạng dù DNS service `db` và network Compose hoàn toàn bình thường.

### 10.2. Toán tử `:-` và `-` áp dụng ở bước nội suy

~~~yaml
environment:
  A: "${A:-default-if-unset-or-empty}"
  B: "${B-default-only-if-unset}"
~~~

- `:-` dùng default khi biến **chưa đặt hoặc rỗng**.
- `-` dùng default khi biến **chưa đặt**; nếu biến tồn tại nhưng rỗng, giữ chuỗi rỗng.

Đây là quy tắc nội suy trước khi container được tạo. Nó không thay đổi nguyên tắc `environment` ghi đè `env_file` ở bước runtime.

### 10.3. Dùng biến bắt buộc để báo lỗi sớm

~~~yaml
environment:
  API_BASE_URL: "${API_BASE_URL:?API_BASE_URL is required}"
~~~

Compose báo lỗi ngay khi nội suy nếu `API_BASE_URL` thiếu hoặc rỗng. Cách này phù hợp với biến cấu hình không nhạy cảm nhưng bắt buộc. Với secret, không nên đưa giá trị thực vào output nội suy hoặc log CI; dùng cơ chế cấp file secret thích hợp.

## 11. CI, bảo mật và tính tái tạo của môi trường container

Một stack có thể chạy đúng trên laptop nhưng sai trên CI vì:

- Shell CI đã export `APP_MODE` hoặc `DB_HOST` khác máy phát triển.
- File `.env` dùng để nội suy không được cung cấp cho runner.
- `env_file` dùng cho runtime chưa được checkout hoặc được cấp ở đường dẫn khác.
- Image chạy ở CI được build từ Dockerfile có `ENV` khác.
- Compose đã cập nhật cấu hình nhưng container cũ chưa được tạo lại.
- Có người dùng `run -e` để thử một biến rồi cho rằng lệnh `up` cũng sẽ dùng override đó.

### 11.1. Quy trình CI đề xuất

1. Checkout đúng commit, kiểm tra tệp `compose.yaml` và Dockerfile.
2. Xác nhận nguồn nội suy: môi trường shell, `.env` hoặc `--env-file`.
3. Cấp các file runtime dùng bởi `env_file` theo đường dẫn đã khai báo.
4. Cấp secrets qua hệ thống quản lý bí mật; tránh nhúng mật khẩu trong `ENV` của image và file cấu hình được commit.
5. Chạy `docker compose config --quiet` với **đúng các cờ** sẽ dùng lúc `up`.
6. Build image ứng dụng nếu service có `build`; pin image base/dependency khi cần tái tạo.
7. Khởi động stack; đợi healthcheck phù hợp, kiểm tra môi trường thực bằng lệnh không in bí mật.
8. Chạy bài kiểm thử kết nối nội bộ giữa các service bằng hostname Compose.
9. Thu thập log khi lỗi và dọn đúng project, bảo vệ volume chứa dữ liệu cần giữ.

### 11.2. Không dùng biến môi trường làm kho chứa secret

Giá trị secret đặt trực tiếp trong `environment`, `env_file` hoặc `ENV` của Dockerfile có thể bị đọc từ metadata container/image, output `inspect` hoặc log debug, tùy quyền truy cập. Trong thực tế:

- Dockerfile `ENV` phù hợp với giá trị mặc định **không nhạy cảm**.
- `environment` và `env_file` phù hợp với cấu hình runtime **không nhạy cảm**.
- Mật khẩu và token nên dùng cơ chế **secrets** đã được thiết kế và kiểm soát theo môi trường.
- Một số image như PostgreSQL hỗ trợ biến `POSTGRES_PASSWORD_FILE` để đọc secret từ tệp thay vì dùng `POSTGRES_PASSWORD` trực tiếp.
- Không in toàn bộ `env`, `config` hoặc `inspect` vào log CI nếu có nguy cơ lộ dữ liệu nhạy cảm.

### 11.3. Giữ nguyên ngữ nghĩa giữa dev và test

Dùng tên biến rõ ràng, có `.env.example` cho nội suy, file runtime theo từng môi trường khi cần, và không dựa vào giá trị ngẫu nhiên của shell. Khi một biến bắt buộc phải được truyền qua `environment`, hãy nội suy có kiểm soát hoặc dùng fail-fast; khi dùng `env_file`, nêu rõ file và thứ tự đọc trong tài liệu dự án.

**Tái hiện không chỉ là cùng tên biến:** image, cấu hình Compose, secret, network, volume và dữ liệu database đều phải được chuẩn bị tương thích. Một file YAML giống nhau nhưng volume PostgreSQL đã chứa dữ liệu cũ có thể tạo ra kết quả khác.

## 12. Bảng xử lý sự cố theo triệu chứng

| Hiện tượng | Nguyên nhân có thể | Hướng xác minh |
| --- | --- | --- |
| Sửa Dockerfile `ENV` nhưng container vẫn dùng giá trị cũ | Chưa build lại image hoặc chưa tạo lại container | `docker compose build`, `up -d --build`, `image inspect` và `exec` |
| `env_file` có `APP_MODE=ci` nhưng container báo `dev` | `environment` đang ghi đè cùng key | `docker compose config`, soát service YAML |
| Shell có `APP_MODE=ci` nhưng container báo `fixed` | `environment.APP_MODE` khai báo literal `fixed` | Tìm biểu thức `${...}`; shell không tự ghi đè literal |
| Lệnh `run -e APP_MODE=ci` đúng nhưng `exec` trên container up khác | `run` tạo one-off container, không thay đổi container up | So sánh `run` và `exec`, kiểm tra service config |
| Container in chuỗi rỗng | `environment` đang gán `""` hoặc nội suy ra rỗng | Kiểm tra nguồn nội suy và phân biệt empty/unset |
| `env_file` báo không tìm thấy | Đường dẫn tương đối hoặc file chưa được cấp cho CI | Kiểm tra đường dẫn theo Compose project và nội dung file |
| Giá trị file thứ hai không thắng | File được khai báo trước hoặc `environment` đang override | Kiểm tra thứ tự `env_file` và service `environment` |
| `docker compose config` không liệt kê biến image `ONLY_IMAGE` | `config` không trình bày mọi `ENV` trong image | Dùng `docker image inspect` và `exec` |
| `docker compose config --environment` khác `printenv` | Một lệnh xem nguồn nội suy, một lệnh xem runtime env | Xác định lại giai đoạn đang kiểm tra |
| Container không kết nối được `db` | `DB_HOST` bị override thành sai/rỗng, hoặc DB/network chưa sẵn sàng | Kiểm tra `exec printenv DB_HOST`, DNS service, `ps` và `logs` |
| CI lộ mật khẩu khi debug | `env`/`inspect`/`config` in giá trị bí mật | Dừng in giá trị nhạy cảm, xoay secret bị lộ nếu cần, chuyển sang secret mechanism |
| `exec -e` làm command đúng nhưng ứng dụng vẫn sai | `exec -e` chỉ thay môi trường lệnh được exec | Sửa cấu hình service, tạo lại container khi phù hợp |

### Trình tự chẩn đoán an toàn

~~~text
Biến nào đang có giá trị sai?
              │
              ▼
Kiểm tra biểu thức nội suy trong Compose
              │
              ▼
Kiểm tra environment và env_file của service
              │
              ▼
Kiểm tra ENV trong image
              │
              ▼
Xác định có dùng run -e / exec -e không
              │
              ▼
docker compose config + image inspect + exec printenv KEY
              │
              ▼
Nếu cần, build/tạo lại và kiểm thử hành vi ứng dụng
~~~

Lệnh `docker compose config` hữu ích nhưng không thay thế `inspect` và kiểm thử thực tế. Cũng không nên dựa vào việc lệnh `printenv` thành công để kết luận ứng dụng đã kết nối database đúng: ứng dụng còn có thể dùng một biến khác, cache cấu hình tại startup hoặc lỗi xác thực/network.

## 13. Bài tập cuối bài

**Bài 1 — Tính kết quả ưu tiên.** Image có `COLOR=image`; `env_file` đặt `COLOR=file`; `environment` đặt `COLOR=compose`. Giá trị của `COLOR` trong container được `up` tạo là gì? Khi chạy `docker compose run --rm -e COLOR=cli app printenv COLOR`, giá trị nào xuất hiện?

**Bài 2 — Shell không tự thắng literal.** `.env` có `APP_MODE=local`, shell có `APP_MODE=ci`, nhưng service khai báo `APP_MODE: fixed`. Giá trị runtime là gì? Thay `fixed` bằng biểu thức nào để shell có thể ảnh hưởng đến biến qua nội suy?

**Bài 3 — File sau thắng.** `common.env` có `LEVEL=info`, `FEATURE=true`; `ci.env` có `LEVEL=debug`. Với `env_file: [./common.env, ./ci.env]` và không có `environment` cho hai key, kết quả là gì?

**Bài 4 — Chuỗi rỗng.** `runtime.env` có `EMPTY_VALUE=from-file`; image có `EMPTY_VALUE=image`; service khai báo `EMPTY_VALUE: ""`. `printenv EMPTY_VALUE` có in giá trị từ file không? Biến được đặt rỗng hay bị unset?

**Bài 5 — Nguồn nào tồn tại ở đâu?** So sánh `docker compose config --environment`, `docker compose config`, `docker image inspect` và `docker compose exec app printenv APP_MODE`. Nêu điểm khác nhau về dữ liệu từng lệnh trả về.

**Bài 6 — Thực hành đầy đủ.** Tạo các file ở mục 8, build và chạy stack, đối chiếu bảy key trong bảng kết quả với lệnh `printenv`. Ghi lại key được lấy từ image, file runtime và `environment`.

**Bài 7 — CLI one-off.** Dùng `docker compose run --rm --no-deps -e APP_MODE=cli ...` rồi `docker compose exec probe printenv APP_MODE`. Vì sao kết quả khác nhau? Thử `docker compose exec -e APP_MODE=temporary probe ...` và giải thích phạm vi tác dụng.

**Bài 8 — Điều tra CI.** Trên runner, shell có `APP_MODE=ci`, file `runtime.env` chứa `APP_MODE=runtime-file` và `compose.yaml` ghi `APP_MODE: "${APP_MODE:-dev}"`. Container nhận gì? Đề xuất cách xác minh mà không in secret.

**Bài 9 — Quy tắc bảo mật.** Một người đề xuất đưa mật khẩu PostgreSQL vào Dockerfile bằng `ENV POSTGRES_PASSWORD=...`. Giải thích rủi ro và đề xuất cách cấp mật khẩu dùng secret file trong stack Compose.

**Bài 10 — Bài toán thật.** Một API nhận `DB_HOST=""` dù file runtime ghi `DB_HOST=db` và Docker network vẫn hoạt động. Hãy nêu thứ tự kiểm tra từ `environment`, phép nội suy, file runtime đến trạng thái ứng dụng, và giải thích vì sao lỗi này không nhất thiết do DNS Docker.

**Tiêu chí hoàn thành:** Bạn tính đúng giá trị của biến trong các tình huống xung đột giữa CLI, `environment`, `env_file` và image `ENV`, biết phân biệt unset/empty, đồng thời dùng Compose CLI chứng minh kết quả cả trước và sau khi khởi động container.

## Kết luận

Khi xác định biến môi trường **bên trong container**, hãy nhớ: **`docker compose run -e` có ưu tiên cao nhất cho one-off container; `environment` của service ghi đè `env_file`; `env_file` ghi đè `ENV` mặc định của image**. Shell và `.env` không phải một lớp runtime tự động: chúng chỉ ảnh hưởng đến container khi giá trị được nội suy hoặc chuyển vào cấu hình service. Nắm rõ các tầng này giúp giải thích vì sao cùng một ứng dụng có thể nhận cấu hình khác nhau trên laptop và CI, từ đó vận hành stack nhiều service với network, volume, secrets và healthcheck một cách có kiểm soát, tái tạo được và dễ xử lý sự cố.
