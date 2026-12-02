# Đối chiếu thứ tự ưu tiên của nguồn biến dùng để nội suy trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Nội suy cấu hình  
> **Bài học:** Đối chiếu thứ tự ưu tiên của nguồn biến dùng để nội suy

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **variable interpolation** (nội suy biến) được Docker Compose áp dụng khi đọc tệp YAML, trước khi tạo container.
2. Nêu chính xác thứ tự ưu tiên giữa **biến môi trường của shell**, tệp `.env` trong thư mục làm việc, tệp được chọn bởi `--env-file` và `.env` trong thư mục project.
3. Phân biệt quy tắc chọn **nguồn giá trị** với các toán tử `:-`, `-`, `:?`, `?`, `:+` và `+`.
4. Dùng `docker compose config` và `docker compose config --environment` để chứng minh giá trị nào được chọn, thay vì đoán theo tên tệp.
5. Phân biệt **nội suy cấu hình Compose** với việc **truyền biến môi trường vào container** qua `environment`/`env_file`.
6. Tái tạo được cùng cấu hình ở laptop và CI, tránh bất ngờ khi đổi thư mục chạy lệnh, Docker context, tệp cấu hình hoặc biến shell.

## 1. Nội suy biến giải quyết vấn đề gì?

Một stack Docker Compose thường chạy trên nhiều máy và môi trường. Cùng một tệp `compose.yaml` có thể cần dùng cổng host khác nhau, tên image khác nhau, profile khác nhau hoặc project name khác nhau:

~~~yaml
services:
  web:
    image: nginx:${NGINX_TAG:-1.27-alpine}
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Ở đây:

- `${NGINX_TAG:-1.27-alpine}` chọn tag image.
- `${WEB_PORT:-8080}` chọn cổng **bên trái** của port mapping, tức cổng trên host.
- `${APP_MODE:-development}` cấp một chuỗi cấu hình cho container **sau khi Compose đã nội suy**.

Compose đọc nguồn biến, thay các biểu thức trong YAML bằng giá trị cụ thể và dựng mô hình cấu hình cuối cùng. Quá trình này gọi là **interpolation**. Nó diễn ra ở phía công cụ Compose khi phân tích cấu hình; không có cơ chế mặc định để biểu thức `${WEB_PORT}` tiếp tục chờ shell bên trong container giải quyết.

Ví dụ, với `WEB_PORT=8085`, cấu hình hiệu lực có port mapping gần tương đương:

~~~yaml
ports:
  - "127.0.0.1:8085:80"
~~~

**Phạm vi của bài:** nguồn và thứ tự ưu tiên **để thay `${...}` trong Compose YAML**. Docker còn có các quy tắc khác về thứ tự ưu tiên biến môi trường **bên trong container**; hai hệ quy tắc không được trộn lẫn.

## 2. Bảng thứ tự ưu tiên khi Compose nội suy

Khi nhiều nguồn cùng cung cấp một tên biến, Docker Compose dùng thứ tự ưu tiên sau trong những tình huống chuẩn với Compose CLI:

| Mức ưu tiên | Nguồn | Điều kiện/diễn giải |
| --- | --- | --- |
| **1 — Cao nhất** | Biến đã đặt trong **môi trường shell** gọi `docker compose` | Ví dụ `WEB_PORT=8100` được export trong Bash, hoặc `$env:WEB_PORT` trong PowerShell |
| **2** | Tệp `.env` ở **thư mục làm việc hiện tại (PWD)** | Áp dụng khi **không** truyền `--env-file`; đặc biệt quan trọng khi PWD khác thư mục project |
| **3** | Tệp chỉ định bằng `--env-file`, **hoặc** `.env` thuộc thư mục project | Là nguồn ưu tiên thấp hơn các nguồn trên; với nhiều `--env-file`, file xuất hiện **sau** có thể ghi đè biến của file trước |

### Cách đọc bảng để khỏi nhầm

- Biến shell có ưu tiên **cao hơn** tệp `.env`, kể cả khi bạn vừa sửa `.env`.
- Nếu **không** chỉ định `--env-file`, Compose tìm tệp `.env` mặc định; khi PWD và thư mục project trùng nhau, thực tế chỉ có một tệp `.env` cần xét.
- Nếu PWD khác thư mục project và Compose tải cả hai tệp `.env`, tệp ở **PWD** có ưu tiên **cao hơn** tệp ở thư mục project.
- Khi bạn dùng `--env-file đường-dẫn`, bạn đã **chọn rõ nguồn tệp** cho nội suy; không nên mặc định giả định giá trị từ tệp `.env` được tự động trộn vào nếu tệp chỉ định không có biến đó.
- Cờ `--env-file` có thể lặp lại. Trong các file được khai báo bằng cờ này, **file sau ghi đè file trước đối với tên biến trùng**, nhưng biến shell vẫn có ưu tiên cao hơn.

> **Câu nhớ nhanh:** Shell thắng các file. Không dùng `--env-file` thì cần chú ý `.env` ở thư mục gọi lệnh và `.env` ở project. Có dùng nhiều `--env-file` thì đọc từ trái sang phải, giá trị ở file sau thắng giá trị ở file trước.

Đây là thứ tự của **nguồn biến nội suy**. Nó **không phải** thứ tự ưu tiên của `docker compose run -e`, `environment`, `env_file` hoặc `ENV` trong Dockerfile đối với biến môi trường container.

## 3. Kiểm tra ưu tiên với một biến duy nhất

Giả sử trong thư mục chứa `compose.yaml` có:

**`compose.yaml`**

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

**`.env`**

~~~dotenv
WEB_PORT=8081
~~~

### Tình huống A — Không có biến shell trùng tên

Khi `WEB_PORT` không được đặt trong shell:

~~~bash
docker compose config
~~~

Compose lấy `WEB_PORT=8081` từ `.env` và hiển thị cấu hình đã thay port tương ứng. Ví dụ phần cấu hình đã chuẩn hóa có thể là:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - target: 80
        published: "8081"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Cách Compose trình bày lại YAML có thể khác theo phiên bản. Điều quan trọng là **published port = 8081**.

### Tình huống B — Shell ghi đè `.env`

Trong Bash/Zsh, đặt biến chỉ cho một lệnh:

~~~bash
WEB_PORT=8100 docker compose config
~~~

Trong PowerShell:

~~~powershell
$env:WEB_PORT = '8100'
docker compose config
Remove-Item Env:WEB_PORT
~~~

Mặc dù `.env` chứa `WEB_PORT=8081`, cấu hình hiệu lực dùng **8100**, vì shell có ưu tiên cao hơn. Lệnh `Remove-Item Env:WEB_PORT` trong ví dụ PowerShell chỉ xóa biến khỏi **phiên shell hiện tại**, giúp lần thực hành sau không vô tình dùng giá trị cũ. Nếu biến đã tồn tại trước bài học, hãy lưu/khôi phục giá trị cũ thay vì xóa.

### Tình huống C — Shell đặt giá trị rỗng

Trong Bash/Zsh:

~~~bash
WEB_PORT='' docker compose config
~~~

Khi dùng biểu thức `${WEB_PORT:-8080}`, kết quả là **8080**, vì toán tử `:-` coi giá trị rỗng giống biến chưa đặt và chọn mặc định. Điều này **không có nghĩa** Compose quay lại đọc `WEB_PORT=8081` trong `.env`.

Phân biệt hai bước:

1. **Chọn nguồn thắng:** shell đã cung cấp biến `WEB_PORT`, với giá trị rỗng.
2. **Áp dụng toán tử nội suy:** `:-` thấy giá trị rỗng nên trả mặc định 8080.

Nếu dùng `${WEB_PORT-8080}` (không có dấu `:`), giá trị rỗng **được giữ lại** và có thể làm port mapping không hợp lệ. Hiểu toán tử rất quan trọng khi phân tích kết quả.

## 4. Tệp `--env-file` và nhiều file ghi đè nhau

### 4.1. Chọn file thay vì dùng `.env` mặc định

Giả sử có ba file:

**`.env`**

~~~dotenv
WEB_PORT=8081
APP_MODE=local
~~~

**`ci.env`**

~~~dotenv
WEB_PORT=8090
APP_MODE=ci
~~~

**`ci.override.env`**

~~~dotenv
WEB_PORT=8091
~~~

Khi shell **không** chứa `WEB_PORT` và `APP_MODE`:

~~~bash
docker compose --env-file ci.env config
~~~

Kết quả:

- `WEB_PORT=8090` — đến từ `ci.env`.
- `APP_MODE=ci` — đến từ `ci.env`.

Không phải 8081 từ `.env`, vì bạn đã chỉ định nguồn file bằng `--env-file`.

### 4.2. Nhiều `--env-file`: file sau thắng

~~~bash
docker compose --env-file ci.env --env-file ci.override.env config
~~~

Kết quả:

| Biến | `ci.env` | `ci.override.env` | Giá trị hiệu lực |
| --- | --- | --- | --- |
| `WEB_PORT` | 8090 | 8091 | **8091** |
| `APP_MODE` | ci | Không khai báo | **ci** |

File thứ hai chỉ ghi đè biến nó có; nó không xóa tất cả biến của file thứ nhất.

Nếu shell đang chứa `WEB_PORT=8100` thì **8100 vẫn thắng**, kể cả khi `ci.override.env` ghi 8091. Điều đó thường khiến pipeline CI khác kết quả local vì runner tự cấp một biến môi trường cùng tên.

### 4.3. Đường dẫn của `--env-file` được hiểu từ đâu?

Đường dẫn tương đối truyền cho `--env-file` được phân giải theo **thư mục làm việc hiện tại, nơi gọi lệnh**, không tự động theo thư mục chứa `compose.yaml`.

Ví dụ:

~~~text
repo/
├── env/
│   └── ci.env
└── app/
    └── compose.yaml
~~~

Nếu terminal đang ở `repo/`:

~~~bash
docker compose -f app/compose.yaml --env-file env/ci.env config
~~~

Đường dẫn `env/ci.env` là `repo/env/ci.env`. Nếu chuyển vào `repo/app/` rồi chạy đúng chuỗi tham số trên, đường dẫn sẽ sai; cần sửa tương ứng, chẳng hạn:

~~~bash
docker compose -f compose.yaml --env-file ../env/ci.env config
~~~

Việc đưa ra đường dẫn rõ ràng trong script CI giúp giảm phụ thuộc vào thư mục mặc định của job runner.

### 4.4. Khi nào nên dùng nhiều file?

Một cách tổ chức phổ biến:

~~~text
repo/
├── compose.yaml
├── env/
│   ├── common.env
│   ├── development.env
│   └── ci.env
└── .env.example
~~~

Ví dụ CI:

~~~bash
docker compose --env-file env/common.env --env-file env/ci.env config --quiet
docker compose --env-file env/common.env --env-file env/ci.env up -d
~~~

Giữ **cùng các cờ và thứ tự** khi kiểm tra cấu hình và khởi động stack. Nếu lệnh `config` dùng `ci.env` nhưng `up` lại không có cờ đó, hai lệnh có thể đọc **hai tập giá trị khác nhau**.

Không dùng file `env/ci.env` chứa mật khẩu thật để commit vào repository. Với secret, nên cấp qua cơ chế quản lý secret của CI và Compose `secrets` phù hợp.

## 5. Trường hợp dễ bỏ sót: PWD khác thư mục project

Một người có thể mở terminal ở thư mục A nhưng chạy một tệp Compose nằm ở thư mục B. Lúc đó cần phân biệt **thư mục gọi lệnh** và **thư mục project**.

Ví dụ cấu trúc:

~~~text
workspace/
├── launcher/
│   └── .env
└── app/
    ├── compose.yaml
    └── .env
~~~

**`workspace/launcher/.env`**

~~~dotenv
COMPOSE_FILE=../app/compose.yaml
WEB_PORT=8181
APP_MODE=launcher
~~~

**`workspace/app/.env`**

~~~dotenv
WEB_PORT=8282
APP_MODE=project
~~~

**`workspace/app/compose.yaml`**

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Giả sử shell không đặt `WEB_PORT` và `APP_MODE`, và bạn đang ở thư mục `workspace/launcher`:

~~~bash
docker compose config
~~~

Diễn biến:

1. Compose đọc `.env` tại PWD là `workspace/launcher`; biến `COMPOSE_FILE` chỉ đến tệp `../app/compose.yaml`.
2. Compose xác định project từ vị trí file Compose mới và có thể nạp thêm `.env` ở thư mục project `workspace/app`, với **ưu tiên thấp hơn** tệp `.env` ở PWD.
3. `WEB_PORT` từ launcher = **8181** thắng giá trị 8282 của project.
4. `APP_MODE` từ launcher = **launcher** thắng giá trị project.

Đây là tình huống đặc biệt được Docker Compose hỗ trợ khi `COMPOSE_FILE` trong `.env` làm thay đổi thư mục project. Với dự án thông thường gọi lệnh ngay cạnh `compose.yaml`, bạn thường không thấy hai tệp `.env` khác nhau.

**Thử nghiệm để kiểm chứng:** xóa riêng dòng `WEB_PORT=8181` khỏi tệp launcher (không xóa cả file), giữ `COMPOSE_FILE`, chạy lại `config`: lúc này giá trị `WEB_PORT=8282` từ tệp project có thể được sử dụng. Nếu shell có `WEB_PORT`, shell vẫn đứng cao nhất.

### Vì sao không nên cố gắng đoán?

Quy tắc đường dẫn còn chịu tác động của `-f`, `--project-directory` và cách runner CI đặt working directory. Thay vì suy theo vị trí file trong editor, hãy ghi rõ **thư mục hiện hành**, các tham số Compose và giá trị thực tế hiển thị bởi `docker compose config`.

## 6. Toán tử nội suy quyết định giá trị mặc định và lỗi

**Thứ tự nguồn** chọn giá trị biến đã được cung cấp. **Toán tử** quyết định cách dùng giá trị đó. Một biến có thể ở ba trạng thái:

- **Unset:** chưa được định nghĩa.
- **Set nhưng rỗng:** được định nghĩa với chuỗi rỗng `""`.
- **Set và không rỗng:** có chuỗi, ví dụ `"ci"`.

Bảng toán tử phổ biến:

| Biểu thức | Biến chưa đặt | Biến đặt rỗng | Biến có giá trị `"ci"` |
| --- | --- | --- | --- |
| `${MODE}` | Chuỗi rỗng, Compose thường cảnh báo | Chuỗi rỗng | `ci` |
| `${MODE:-dev}` | `dev` | `dev` | `ci` |
| `${MODE-dev}` | `dev` | Chuỗi rỗng | `ci` |
| `${MODE:?MODE required}` | Báo lỗi | Báo lỗi | `ci` |
| `${MODE?MODE required}` | Báo lỗi | Chuỗi rỗng | `ci` |
| `${MODE:+enabled}` | Chuỗi rỗng | Chuỗi rỗng | `enabled` |
| `${MODE+enabled}` | Chuỗi rỗng | `enabled` | `enabled` |

### Các nguyên tắc cần nhớ

- Có dấu `:` trong `:-`, `:?`, `:+` thì toán tử phân biệt thêm trường hợp **rỗng**.
- Không có dấu `:` trong `-`, `?`, `+` thì toán tử chỉ xét **biến có được đặt hay không**.
- `${VAR}` không có giá trị và không có mặc định thường được Compose thay bằng chuỗi rỗng kèm cảnh báo; trong những trường bắt buộc, nên dùng `:?` để fail sớm.
- Có thể viết `$VAR` khi dùng biến đơn giản, nhưng dạng `${VAR}` rõ ràng hơn khi ghép với chữ khác hoặc toán tử mặc định.
- Compose hỗ trợ một số biểu thức lồng nhau như `${OUTER:-${INNER:-dev}}`. Dùng vừa phải để file vẫn dễ đọc.

### Ví dụ fail-fast có ích trong CI

~~~yaml
services:
  app:
    image: "registry.example.com/team/app:${IMAGE_TAG:?IMAGE_TAG must be set}"
~~~

Lệnh `docker compose config --quiet` sẽ lỗi ngay nếu `IMAGE_TAG` chưa đặt hoặc rỗng. Nhờ vậy CI không vô tình dùng tag mặc định ngoài ý muốn. Địa chỉ image là ví dụ; thay bằng registry thực khi triển khai.

### Đừng nhầm mặc định với ưu tiên nguồn

Giả sử:

~~~dotenv
# .env
IMAGE_TAG=stable
~~~

Và shell có `IMAGE_TAG=""`. Biểu thức `${IMAGE_TAG:-dev}` chọn **dev** theo toán tử, chứ không chọn **stable** từ `.env`. Giá trị ở nguồn thấp hơn không tự được dùng làm fallback nếu nguồn cao đã cung cấp chuỗi rỗng.

## 7. Nội suy Compose khác biến môi trường bên trong container

Đây là sự nhầm lẫn lớn nhất khi học thứ tự ưu tiên.

### 7.1. `.env` không tự truyền vào container

Giả sử:

~~~dotenv
# .env dùng để nội suy Compose
APP_MODE=ci
UNUSED_FLAG=yes
~~~

Và:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Sau khi chạy service:

~~~bash
docker compose up -d
docker compose exec app printenv APP_MODE
docker compose exec app printenv UNUSED_FLAG
~~~

Kết quả mong đợi: `APP_MODE=ci` xuất hiện vì service đã khai báo `environment.APP_MODE`, còn `UNUSED_FLAG` **không tự xuất hiện** chỉ vì nó có trong `.env`. Lệnh `printenv UNUSED_FLAG` có thể trả exit code khác 0, đó là kết quả bình thường của bài kiểm tra.

### 7.2. `env_file` trong service là cơ chế khác

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - ./container.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Với `container.env`:

~~~dotenv
APP_MODE=from-container-env-file
DB_HOST=db
~~~

`env_file` cung cấp biến **cho container**. Còn `environment.APP_MODE` là giá trị tường minh ở cấp service sau nội suy. Với cùng tên `APP_MODE`, khai báo `environment` thắng giá trị trong `env_file` của service — ngay cả khi giá trị đó được nội suy từ `.env` hoặc shell.

Một số tình huống cần phân biệt:

| Tình huống | Giá trị dùng để nội suy YAML | Biến bên trong container |
| --- | --- | --- |
| `WEB_PORT` chỉ có trong `.env`, được dùng bởi `ports` | Compose dùng giá trị đó để publish port | Không tự xuất hiện trong container |
| `APP_MODE` được tham chiếu trong `environment` | Compose thay biến, sau đó đưa giá trị vào container | Có mặt trong container |
| `DB_HOST` chỉ có trong service `env_file` | Không phải nguồn nội suy chính cho YAML | Có mặt trong container |
| `APP_MODE` có cả trong `env_file` và `environment` | Nội suy `environment` theo nguồn của Compose | `environment` được ưu tiên khi tạo container |
| `docker compose run -e KEY=value app` | Không dùng để quyết định sẵn nội suy YAML trước đó | Là override của biến runtime cho lần chạy container tương ứng |

Không nên dùng bảng **thứ tự ưu tiên environment của container** để kết luận thứ tự của **shell/.env/--env-file trong interpolation**. Đó là hai câu hỏi ở hai giai đoạn khác nhau.

### 7.3. `$$` giữ dấu đô la cho shell bên trong container

Có lúc bạn muốn biến được giải quyết **khi container chạy**, không phải khi Compose đọc YAML. Trong Compose, viết `$$` để thoát một dấu `$`:

~~~yaml
services:
  app:
    image: alpine:3.21
    command:
      - sh
      - -c
      - 'echo "APP_MODE=$$APP_MODE"'
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Compose nội suy giá trị `APP_MODE` để cấp cho container, nhưng giữ `$APP_MODE` trong câu lệnh shell nhờ `$$`. Khi container chạy, `sh` mới mở rộng biến trong câu lệnh.

**Dễ sai:** nếu viết `command: ["sh", "-c", "echo $APP_MODE"]` mà không dùng `$$`, Compose có thể nội suy `$APP_MODE` ngay ở máy gọi lệnh, làm mất ý nghĩa kiểm tra môi trường runtime.

### 7.4. Trong key của mapping thì sao?

Compose áp dụng interpolation cho **giá trị YAML**, không phải tự động cho mọi **khóa mapping**. Nếu cần nội suy một tên key của `labels` hoặc `environment`, có thể dùng cú pháp danh sách `KEY=VALUE` thay vì mapping:

~~~yaml
services:
  app:
    image: alpine:3.21
    labels:
      - "org.example.${LABEL_SUFFIX:-role}=worker"
~~~

Đoạn này thay `${LABEL_SUFFIX:-role}` trong **một chuỗi giá trị của danh sách**. Không nên viết tên key động trong mapping rồi kỳ vọng Compose nội suy giống value.

## 8. Thực hành: Đối chiếu nguồn biến trên stack hai service

Bài thực hành dùng `web` là Nginx và `db` là PostgreSQL. Hai service nằm trên một mạng Compose, database dùng named volume, mật khẩu từ secret và healthcheck. Mục tiêu chính là **quan sát giá trị Compose nội suy** trong port mapping, image tag và môi trường container.

### 8.1. Cấu trúc thư mục

~~~text
interpolation-lab/
├── compose.yaml
├── .env
├── ci.env
├── ci.override.env
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục `interpolation-lab`, đặt terminal tại đó. File `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Đối với repo thật, các file `ci.env` hoặc `ci.override.env` chỉ nên chứa giá trị **không nhạy cảm** nếu được commit; mọi secret của CI phải được cấp theo quy trình quản lý bí mật.

### 8.2. Tạo secret dành cho demo

Bash/Zsh:

~~~bash
mkdir -p secrets
printf '%s' 'local-demo-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force secrets | Out-Null
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Lưu ý: secret lấy từ file trên host **không tự được mã hóa**. Không đưa mật khẩu thật vào `.env` hay ví dụ được commit; tệp trên chỉ dùng cho bài học cục bộ.

### 8.3. Viết `compose.yaml`

~~~yaml
name: interpolation_lab

services:
  web:
    image: "nginx:${NGINX_TAG:-1.27-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      ORIGIN: "${ORIGIN:-from-default}"
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: "${DB_USER:-app}"
      POSTGRES_DB: "${DB_NAME:-appdb}"
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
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

Giải thích:

- `web` công bố cổng host do `WEB_PORT` xác định; cổng container vẫn là 80.
- `APP_MODE` và `ORIGIN` được nội suy rồi cấp cho container Nginx để quan sát bằng `printenv`. Chúng **chỉ là biến demo**, không tự thay đổi cách Nginx xử lý HTTP.
- `DB_HOST: db` cho thấy tên service trong network; ví dụ chưa cấu hình Nginx làm proxy hay client PostgreSQL, vì mục tiêu là kiểm tra giá trị nội suy.
- `db` dùng secret qua `POSTGRES_PASSWORD_FILE` và named volume `dbdata` để lưu dữ liệu.
- `depends_on` với `service_healthy` giúp chờ database ở trạng thái healthy khi khởi tạo web; nó không có nghĩa Nginx bắt buộc phụ thuộc database về mặt nghiệp vụ.
- `$$POSTGRES_USER` và `$$POSTGRES_DB` trong healthcheck được giải quyết bằng shell **trong container**, tránh bị nội suy từ shell host.

### 8.4. Tạo các nguồn giá trị

**`.env` (local):**

~~~dotenv
WEB_PORT=8081
APP_MODE=local
ORIGIN=local-dotenv
NGINX_TAG=1.27-alpine
~~~

**`ci.env`:**

~~~dotenv
WEB_PORT=8090
APP_MODE=ci
ORIGIN=ci-file
NGINX_TAG=1.27-alpine
~~~

**`ci.override.env`:**

~~~dotenv
WEB_PORT=8091
ORIGIN=ci-override
~~~

Chỉ dùng các tệp này trong môi trường demo. Khi CI cần kiểm tra tích hợp thực tế, pin image tag/digest đã được kiểm thử và cấp đúng credentials qua CI secrets.

### 8.5. Đối chiếu các lệnh và kết quả mong đợi

Trước mỗi phép thử, bảo đảm shell **không giữ** `WEB_PORT`, `APP_MODE` hoặc `ORIGIN` từ phép thử trước. Trên Bash có thể kiểm tra bằng `printenv WEB_PORT`; trên PowerShell dùng `Get-ChildItem Env:WEB_PORT -ErrorAction SilentlyContinue`.

| Lệnh hoặc tình huống | `WEB_PORT` | `APP_MODE` | `ORIGIN` |
| --- | ---: | --- | --- |
| Không có shell override, không có `--env-file` | 8081 | local | local-dotenv |
| `--env-file ci.env` | 8090 | ci | ci-file |
| `--env-file ci.env --env-file ci.override.env` | 8091 | ci | ci-override |
| Shell đặt `WEB_PORT=8100`, dùng hai file CI | **8100** | ci | ci-override |
| Shell đặt `WEB_PORT=""`, dùng `${WEB_PORT:-8080}` | **8080** | Theo các file đã chọn | Theo các file đã chọn |

Lệnh kiểm tra:

~~~bash
docker compose config --quiet
docker compose config
docker compose --env-file ci.env config
docker compose --env-file ci.env --env-file ci.override.env config
~~~

Với các phiên bản Compose plugin hỗ trợ, lệnh:

~~~bash
docker compose --env-file ci.env config --environment
~~~

hiển thị nguồn giá trị mà Compose sử dụng cho **nội suy**, giúp đối chiếu khi có nhiều biến cùng tên. Không nên dựa vào thứ tự dòng trong output hay ghi lại toàn bộ output nếu có bí mật; hãy xem riêng các giá trị cần kiểm chứng.

### 8.6. Chạy stack và quan sát giá trị runtime

Ví dụ chọn **cấu hình local** từ `.env`, không có shell override:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec web printenv APP_MODE
docker compose exec web printenv ORIGIN
docker compose exec web printenv DB_HOST
~~~

Kết quả mong đợi:

~~~text
local
local-dotenv
db
~~~

Nội suy đã đưa giá trị `APP_MODE`/`ORIGIN` vào container vì chúng được khai báo trong `environment`. Biến `WEB_PORT` không bắt buộc xuất hiện trong container, vì nó chỉ dùng để dựng cấu hình `ports`.

Mở `http://127.0.0.1:8081` để kiểm tra Nginx từ host (nếu cổng 8081 rảnh). `docker compose ps` hiển thị port mapping đang áp dụng.

### 8.7. Chuyển sang file CI trong cùng môi trường

Nếu chuyển sang nguồn CI, dùng **cùng bộ tham số** cho cả `config` và `up`:

~~~bash
docker compose --env-file ci.env config --quiet
docker compose --env-file ci.env up -d
docker compose --env-file ci.env ps
docker compose --env-file ci.env exec web printenv APP_MODE
~~~

Bạn sẽ thấy `APP_MODE=ci` sau khi container được Compose cập nhật/tạo lại phù hợp với cấu hình. Cổng Nginx trên host theo `ci.env` là **8090**, không còn 8081 nếu stack được cập nhật thành công.

**Không chạy hai stack sử dụng cùng project name và host port mà không xác định rõ mục tiêu.** Khi cần hai lượt thử song song, dùng project name khác nhau `-p` và cổng host khác nhau, đồng thời bảo đảm mỗi lượt có volume riêng.

Dọn demo:

~~~bash
docker compose --env-file ci.env down
~~~

Do project name trong YAML cố định là `interpolation_lab`, lệnh trên truy cập cùng project. Nếu trước đó dùng thêm `-p`, hãy lặp lại **đúng `-p`** khi dọn. `down` mặc định giữ named volume `dbdata`; không dùng `down -v` nếu muốn giữ dữ liệu PostgreSQL.

## 9. Trên CI: kiểm soát thứ tự ưu tiên thay vì phụ thuộc may rủi

Một pipeline có thể đặt sẵn biến shell theo tên mà Compose cũng sử dụng. Chẳng hạn CI có `WEB_PORT=9000` từ cấu hình job và file `ci.env` ghi `WEB_PORT=8090`; Compose chọn **9000**. Nếu nhóm chỉ kiểm tra nội dung file, sẽ rất khó giải thích vì sao CI publish port khác mong đợi.

### 9.1. Quy trình được đề xuất

1. **Xác định thư mục làm việc** của job và tệp Compose đang dùng; tránh phụ thuộc đường dẫn ngầm.
2. **Chọn nguồn biến có chủ đích**: chẳng hạn `--env-file env/common.env --env-file env/ci.env`.
3. **Kiểm tra tên biến shell có thể ghi đè**, nhất là các tên chung như `PORT`, `TAG`, `ENV`; nên đặt tên có namespace dự án nếu có thể.
4. **Dùng biểu thức fail-fast** như `${IMAGE_TAG:?IMAGE_TAG required}` cho biến bắt buộc.
5. **Chạy `docker compose config --quiet` với đúng flags** dự kiến dùng cho `up` hoặc `build`.
6. **Kiểm tra cấu hình hiệu lực** từ `config` / `config --environment`, nhưng không in giá trị nhạy cảm ra log CI.
7. **Khởi động và kiểm tra hành vi thật**: healthcheck, kết nối service, port mapping và dữ liệu bền vững.
8. **Dọn đúng project** và quản lý volume/secret tách biệt với vòng đời container.

### 9.2. Mẫu câu lệnh CI nhất quán

Giả sử runner đã checkout dự án, cấp secrets và đặt working directory đúng:

~~~bash
docker compose --env-file env/common.env --env-file env/ci.env -p myapp_ci_42 config --quiet
docker compose --env-file env/common.env --env-file env/ci.env -p myapp_ci_42 up -d
docker compose --env-file env/common.env --env-file env/ci.env -p myapp_ci_42 ps
~~~

Đây là **mẫu quy trình**, các đường dẫn và tên project phải được thay bằng giá trị của pipeline thực. Nếu dùng project name có mã job, các container/network/volume nội bộ được tách theo project, nhưng **host port** vẫn cần quản lý riêng vì hai project không thể cùng bind một cổng host tại cùng thời điểm.

### 9.3. Khi nào cần runtime `env_file` trong CI?

Ví dụ backend có nhiều biến môi trường không nhạy cảm cần cấp cho tiến trình:

~~~yaml
services:
  api:
    image: example-api:tested
    env_file:
      - ./runtime/ci.env
    environment:
      DB_HOST: db
      APP_MODE: "${APP_MODE:-ci}"
~~~

Tệp `./runtime/ci.env` ở đây cung cấp biến **runtime** cho container API. Nó không đồng nghĩa với flag `--env-file env/ci.env` dùng để cấp biến **nội suy Compose**. Tên giống nhau dễ gây nhầm lẫn; nên đặt tên và tài liệu rõ mục đích.

### 9.4. Cẩn trọng với secrets và log

- `.env` và `--env-file` là cơ chế cấu hình, **không phải secret manager**.
- Biến có thể xuất hiện trong `docker compose config`, `docker inspect`, log shell hoặc hệ thống CI nếu lệnh in giá trị; tránh công bố thông tin xác thực.
- Với database, dùng Compose `secrets` và các biến dạng `POSTGRES_PASSWORD_FILE` khi image hỗ trợ.
- Không lưu access token vào image bằng `build.args` hoặc `COPY`; secret build-time cần cơ chế build secrets riêng.

## 10. Tìm lỗi nội suy theo nguyên nhân

| Triệu chứng | Khả năng xảy ra | Cách kiểm tra |
| --- | --- | --- |
| Sửa `.env` nhưng port không đổi | Shell có biến cùng tên, ưu tiên cao hơn | Kiểm tra `printenv WEB_PORT` / `Env:WEB_PORT`, xem `config` |
| CI chọn giá trị từ file không mong đợi | Thứ tự các `--env-file` bị đảo | Đối chiếu thứ tự cờ và nội dung từng file |
| `--env-file ... not found` | Đường dẫn tương đối tính từ PWD khác dự kiến | In working directory, dùng đường dẫn đúng |
| Có tệp `.env` trong project nhưng không được dùng | `--env-file` đã được chọn, hoặc PWD có `.env` ưu tiên cao | Xem flags, PWD và cấu hình hiệu lực |
| Thông báo `The ... variable is not set` | Biến chưa có ở các nguồn đang dùng và không có default | Dùng `config --environment`, khai báo nguồn hoặc `:-`/`:?` |
| `ports` rỗng/sai cú pháp khi shell chứa biến rỗng | Dùng `${VAR-default}` thay vì `${VAR:-default}` | Phân biệt unset với empty |
| Giá trị `ENV` trong container không giống `.env` | `environment`/`env_file` và cơ chế runtime override khác nội suy | Kiểm tra service YAML, `docker compose exec ... printenv` |
| `.env` có biến nhưng container không thấy | Biến chỉ dùng nội suy hoặc không được tham chiếu | Khai báo `environment` hoặc `env_file` |
| Lệnh `sh` trong container mất dấu `$` | Compose đã nội suy sớm giá trị `$VAR` | Dùng `$$VAR` để shell container mở rộng |
| Chạy từ thư mục khác cho kết quả khác | PWD `.env`, COMPOSE_FILE hoặc đường dẫn `--env-file` thay đổi | Kiểm tra PWD, `-f`, `--project-directory` và `config` |
| Giá trị trong YAML có kiểu không như mong đợi | Không đặt dấu nháy quanh số/boolean | Dùng chuỗi như `"5432"`, `"false"` khi cấp env |
| Có secret trong output `config` | Secret bị đưa trực tiếp vào biến cấu hình | Loại khỏi log, chuyển sang secret file/manager |

### Trình tự chẩn đoán gợi ý

~~~text
Xác định tên biến và biểu thức nội suy trong YAML
                    │
                    ▼
Kiểm tra biến trong shell gọi Compose
                    │
                    ▼
Xác định có --env-file hay không và thứ tự các file
                    │
                    ▼
Xác định PWD, thư mục project, .env/COMPOSE_FILE
                    │
                    ▼
docker compose config --environment
                    │
                    ▼
docker compose config (xem trường đã nội suy)
                    │
                    ▼
Nếu cần, up + exec/ps/logs để kiểm tra runtime
~~~

Trong mọi bước, cần phân biệt **cấu hình ở phía Compose** và **biến trong container**. `config` kiểm tra giá trị sau nội suy; `exec ... printenv` hoặc kiểm thử ứng dụng xác nhận môi trường thực tế khi chạy.

## 11. Bài tập tự kiểm tra

**Bài 1 — Shell thắng file.** `.env` có `WEB_PORT=8081`, shell có `WEB_PORT=9000`. Với `"${WEB_PORT:-8080}"`, Compose chọn giá trị nào? Tại sao?

**Bài 2 — Biến rỗng.** Shell đặt `APP_MODE=""` còn `.env` đặt `APP_MODE=local`. So sánh kết quả của `${APP_MODE:-dev}` và `${APP_MODE-dev}`. Giải thích vì sao cả hai không quay lại lấy `local`.

**Bài 3 — Nhiều file.** `common.env` có `PORT=3000, MODE=common`; `ci.env` có `PORT=4000`. Lệnh `docker compose --env-file common.env --env-file ci.env config` chọn `PORT` và `MODE` nào nếu shell không đặt hai biến?

**Bài 4 — PWD và project khác nhau.** Với cấu trúc `launcher/.env` chứa `COMPOSE_FILE=../app/compose.yaml` và `PORT=7000`, còn `app/.env` chứa `PORT=8000`, hãy xác định giá trị được dùng khi chạy từ `launcher` mà không có biến shell override. Sau đó dự đoán khi xóa riêng dòng `PORT` của launcher.

**Bài 5 — Nội suy khác runtime.** `.env` có `A=one` và `B=two`; service chỉ khai báo `environment: {A: "${A}"}`. Sau `up`, container có tự nhận `B` không? Làm sao thêm `B` vào môi trường container nếu cần?

**Bài 6 — Kiểm tra biến bắt buộc.** Viết biểu thức cho `IMAGE_TAG` sao cho CI báo lỗi nếu biến chưa đặt hoặc rỗng. Cho biết lệnh nào xác nhận việc đó **trước khi chạy container**.

**Bài 7 — Escape.** Viết một `command` gọi `sh -c` để in biến `APP_MODE` **ở runtime**, tránh việc Compose thay `$APP_MODE` quá sớm. Nêu ý nghĩa của `$$`.

**Bài 8 — Thực hành.** Tạo stack ở mục 8, lần lượt chạy với `.env`, `--env-file ci.env` và hai file `--env-file`. Ghi lại giá trị `WEB_PORT`, `APP_MODE`, `ORIGIN` từ `config` và `exec`; giải thích sự khác nhau giữa hai nhóm giá trị quan sát được.

**Bài 9 — Thiết kế CI.** Một pipeline dùng hai file env, đặt project name riêng cho job và kiểm tra healthcheck. Hãy viết bộ lệnh `config`, `up`, `ps`, `down` có **cùng nguồn nội suy**, chỉ ra một trường hợp biến shell có thể làm thay đổi kết quả dù nội dung file không đổi.

**Tiêu chí hoàn thành:** Bạn xác định đúng nguồn biến thắng trong cả trường hợp shell, `.env`, `--env-file`, nhiều file và thư mục project khác PWD; giải thích được unset/empty theo toán tử; dùng Compose CLI chứng minh kết quả; và phân biệt được nội suy cấu hình với biến môi trường của container.

## Kết luận

Thứ tự ưu tiên biến nội suy trong Docker Compose không phụ thuộc vào file nào được sửa gần nhất. **Biến shell có ưu tiên cao nhất; khi không dùng `--env-file` cần xét `.env` ở PWD và project; khi chọn file tường minh, các `--env-file` được áp dụng theo thứ tự và file sau có thể ghi đè file trước.** Sau khi chọn nguồn, các toán tử nội suy quyết định giá trị mặc định, xử lý biến rỗng hoặc gây lỗi bắt buộc. Nắm rõ hai bước này, đồng thời kiểm tra bằng `docker compose config` và phân biệt với môi trường container, giúp stack nhiều service có network, volume, secret và healthcheck hoạt động nhất quán hơn giữa máy phát triển và CI.
