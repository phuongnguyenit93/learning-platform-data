# Chuẩn bị thư mục dự án, trình soạn thảo YAML và công cụ dòng lệnh cho Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Cài đặt và môi trường  
> **Đề bài:** Chuẩn bị thư mục dự án, trình soạn thảo YAML và công cụ dòng lệnh

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác nhận Docker Engine, Docker CLI và Docker Compose plugin đã hoạt động.
2. Tạo thư mục dự án với `compose.yaml`, tệp mẫu cấu hình, biến môi trường và secret.
3. Sử dụng trình soạn thảo YAML để viết cấu hình đúng cấp thụt lề và phát hiện lỗi trước khi chạy.
4. Dựng, quan sát, dừng và khởi tạo lại một stack hai service bằng lệnh Compose.
5. Xử lý lỗi phổ biến về daemon, cổng, đường dẫn, biến môi trường, secret và dữ liệu trong volume.

## 1. Kiểm tra các công cụ cần thiết

Docker Compose mô tả toàn bộ ứng dụng nhiều container bằng một tệp YAML, rồi yêu cầu Docker Engine tạo container, network và volume. Vì vậy máy làm việc cần đủ bốn thành phần sau:

| Thành phần | Nhiệm vụ | Cách kiểm tra |
| --- | --- | --- |
| **Docker Engine/daemon** | Chạy container, quản lý image, network và volume | `docker info` |
| **Docker CLI** | Gửi lệnh đến Docker Engine | `docker --version` |
| **Docker Compose plugin** | Phân tích Compose YAML và quản lý stack | `docker compose version` |
| **Editor và terminal** | Soạn YAML, chạy lệnh, xem log và kiểm tra môi trường | VS Code hoặc editor tương đương; PowerShell, Bash, Zsh |

Trong tài liệu hiện đại, dùng **`docker compose`** với dấu cách. `docker-compose` có dấu gạch nối là lệnh của công cụ độc lập đời cũ, vẫn có thể thấy trong hướng dẫn trước đây.

### 1.1. Lưu ý theo hệ điều hành

**Windows:** Docker Desktop thường dùng backend WSL 2 để chạy Linux container. Khởi động Docker Desktop, chờ Engine sẵn sàng, sau đó dùng Windows Terminal, PowerShell hoặc shell WSL. Nếu phát triển chủ yếu bên trong WSL, đặt mã nguồn trong filesystem Linux của WSL thường thuận tiện hơn cho bind mount và thao tác tệp.

**macOS:** Docker Desktop cung cấp Docker Engine qua máy ảo Linux và Compose plugin. Mở Docker Desktop trước khi chạy lệnh từ Terminal.

**Linux:** cài Docker Engine và Compose plugin phù hợp với bản phân phối, bảo đảm daemon hoạt động và tài khoản có quyền gọi Docker. Quyền thuộc nhóm `docker` gần tương đương quyền root trên máy; cấu hình quyền theo chính sách quản trị hoặc dùng Docker rootless nếu môi trường đã hỗ trợ.

Lưu ý: chỉ chạy được `docker --version` **không chứng minh** Engine đang hoạt động. Phải kiểm tra riêng khả năng kết nối tới daemon.

### 1.2. Xác nhận từ terminal

~~~bash
docker --version
docker compose version
docker info
docker context show
~~~

- `docker --version`: xác nhận CLI nằm trên `PATH`.
- `docker compose version`: xác nhận plugin Compose sẵn sàng.
- `docker info`: xác nhận CLI kết nối thành công đến Docker Engine.
- `docker context show`: cho biết Docker context hiện hành. Nếu context trỏ đến Engine từ xa, nơi tạo container và nơi mount tệp có thể khác máy đang gõ lệnh.

Nếu Engine đã chạy và có thể tải image từ registry:

~~~bash
docker run --rm hello-world
~~~

Đây là phép thử khả năng tạo container. Docker có thể cần tải image ở lần đầu; `--rm` tự xóa container khi hoàn tất. Trong môi trường có proxy hoặc registry riêng, cần cấu hình mạng theo quy định của tổ chức.

## 2. Tổ chức thư mục dự án

Với ứng dụng nhiều container, hãy giữ các tệp khai báo trong một thư mục rõ ràng để cả nhóm và CI dùng chung:

~~~text
compose-lab/
├── compose.yaml            # Khai báo các service và tài nguyên Compose
├── .env.example            # Mẫu cấu hình không nhạy cảm
├── .env                    # Giá trị riêng của máy/môi trường
├── .gitignore              # Các tệp cần loại trừ khỏi Git
└── secrets/
    └── db_password.txt     # Secret dùng riêng cho bài thực hành
~~~

Trong các bài sau, có thể thêm `app/`, `Dockerfile`, migration, script khởi tạo dữ liệu và các tệp Compose bổ sung cho dev/test. Bài này chuẩn bị bộ khung để kiểm tra cấu hình và công cụ.

### 2.1. Tạo bằng Bash/Zsh

Trên Linux, macOS hoặc trong WSL:

~~~bash
mkdir -p compose-lab/secrets
cd compose-lab
touch compose.yaml .env.example .gitignore
pwd
~~~

### 2.2. Tạo bằng PowerShell

Trên Windows:

~~~powershell
New-Item -ItemType Directory -Force -Path compose-lab\secrets | Out-Null
Set-Location compose-lab
New-Item -ItemType File -Force -Path compose.yaml,.env.example,.gitignore | Out-Null
Get-Location
~~~

Các lệnh phía sau giả định terminal đang nằm tại thư mục `compose-lab`. Compose hỗ trợ tên tệp chuẩn `compose.yaml`/`compose.yml`. Với tệp tên khác, chỉ định rõ bằng `-f`, ví dụ:

~~~bash
docker compose -f ./compose.yaml config
~~~

Nên chọn tên thư mục và file dễ nhớ, tránh khoảng trắng hay ký tự đặc biệt không cần thiết. Đường dẫn như `./secrets/db_password.txt` phải phản ánh đúng cấu trúc dự án.

## 3. Chuẩn bị trình soạn thảo YAML

YAML biểu diễn dữ liệu bằng mapping, danh sách và mức thụt lề. Lỗi một cấp thụt lề có thể làm `image`, `ports` hoặc `environment` nằm sai vị trí. Editor tốt giúp phát hiện sớm vấn đề này.

### 3.1. Thiết lập editor

Ví dụ với Visual Studio Code:

1. Cài tiện ích **YAML** (chẳng hạn YAML của Red Hat) để có syntax highlighting, tự hoàn thành và hỗ trợ JSON Schema.
2. Có thể cài tiện ích Docker để hỗ trợ Dockerfile và thao tác container.
3. Chọn **spaces** thay cho tab, thông thường 2 spaces mỗi cấp.
4. Bật hiển thị khoảng trắng để dễ thấy lỗi, lưu file dưới định dạng UTF-8.
5. Nếu editor hỗ trợ, liên kết `compose.yaml` với schema của Docker Compose Specification để kiểm tra trường cấu hình.

Schema/editor chỉ giúp phát hiện một lớp lỗi tĩnh. Việc image có thể tải, cổng có rảnh và service có khỏe hay không vẫn cần kiểm tra bằng Docker/Compose.

### 3.2. Đọc đúng cấu trúc

Đúng:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

Sai:

~~~yaml
services:
  web:
  image: nginx:alpine   # image không nằm dưới web
~~~

`services` là khóa cấp gốc; `web` là service; `image` và `ports` thuộc service đó. Dấu `-` biểu thị một phần tử trong danh sách. Nên đặt cấu hình `ports` trong dấu nháy để biểu thị chuỗi rõ ràng. YAML không dùng tab đầu dòng để thụt lề.

Một số cú pháp cần nhớ:

| Cú pháp | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Mapping | `image: nginx:alpine` | Cặp khóa/giá trị |
| Danh sách | `- backend` | Một phần tử danh sách |
| Chuỗi có nháy | `"5432"` | Giữ nguyên kiểu chuỗi |
| Nội suy Compose | `${PORT:-8080}` | Đọc biến từ môi trường hoặc dùng mặc định |
| Đường dẫn | `./secrets/db_password.txt` | Đường dẫn file tương đối |

Không cần khai báo `version:` ở đầu tệp. Compose Specification hiện đại không còn yêu cầu trường này; trường đó đã lỗi thời.

## 4. Chuẩn bị biến môi trường và secret

### 4.1. Mẫu cấu hình chia sẻ

Nội dung `.env.example`:

~~~dotenv
ADMINER_PORT=8080
DB_USER=app
DB_NAME=appdb
~~~

Sao chép thành `.env`:

Bash/Zsh:

~~~bash
cp .env.example .env
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

Compose đọc `.env` để nội suy biểu thức như `${ADMINER_PORT:-8080}` trong YAML. Điều này **khác** với việc truyền biến vào container: muốn ứng dụng nhận biến, cần khai báo dưới `environment` hoặc `env_file` của service. Không đưa mật khẩu thật vào `.env.example`.

### 4.2. Chuẩn bị secret dạng tệp

Bài thực hành dùng PostgreSQL, image hỗ trợ `POSTGRES_PASSWORD_FILE` để đọc mật khẩu từ tệp được Compose cấp bên trong container.

Tạo `secrets/db_password.txt` với mật khẩu chỉ dành cho môi trường phát triển cục bộ.

Bash/Zsh:

~~~bash
printf '%s' 'local-demo-password-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-password-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Cách viết này tránh thêm BOM hoặc xuống dòng ngoài ý muốn. Khi chạy, Compose cấp secret vào `/run/secrets/db_password` theo khai báo của service.

Secret có nguồn là tệp trên host **không tự được mã hóa**. Hãy kiểm soát quyền đọc file và dùng hệ thống quản lý secret phù hợp với môi trường thật.

### 4.3. Loại trừ tệp riêng khỏi Git

Nội dung `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Commit `compose.yaml` và `.env.example` để có cấu hình chung; không commit `.env` hoặc `secrets/`. Trong CI, cấp mật khẩu qua cơ chế quản lý secret của nền tảng, không dùng lại dữ liệu bí mật từ laptop.

## 5. Tạo cấu hình Compose thử nghiệm

Để xác nhận công cụ hoạt động và cấu trúc dự án dùng được, dựng một stack hai service: **PostgreSQL** lưu dữ liệu và **Adminer** cung cấp giao diện web đăng nhập database. Ví dụ minh họa `service`, `network`, `volume`, nội suy biến, `secrets`, `healthcheck` và `depends_on`.

Điền vào `compose.yaml`:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: ${DB_USER:-app}
      POSTGRES_DB: ${DB_NAME:-appdb}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Cách đọc:

- `services` gồm `db` và `adminer`; mỗi service có image riêng.
- `db` không publish cổng ra host; Adminer kết nối database qua hostname **`db`** trong network `backend`.
- `ports` chỉ đưa Adminer ra địa chỉ loopback của host `127.0.0.1`, giúp dùng từ trình duyệt trên máy thực hành.
- `environment` truyền biến vào container; biểu thức `${DB_USER:-app}` được Compose nội suy từ môi trường hoặc `.env`.
- `POSTGRES_PASSWORD_FILE` yêu cầu PostgreSQL đọc tệp secret trong container. Khối `secrets` cấp gốc xác định tệp nguồn, service phải được cấp quyền dùng secret này.
- `db_data` là named volume chứa dữ liệu PostgreSQL và được giữ lại khi xóa container thông thường.
- `healthcheck` dùng `pg_isready` kiểm tra PostgreSQL chấp nhận kết nối. `depends_on` với `service_healthy` chờ trạng thái đó khi khởi tạo Adminer.
- Cặp ký hiệu `$$` trong healthcheck dùng để thoát nội suy của Compose, nhờ vậy shell bên trong container có thể sử dụng các biến môi trường PostgreSQL.

`pg_isready` chỉ kiểm tra database có sẵn sàng nhận kết nối, không xác minh mật khẩu đăng nhập. Bước đăng nhập Adminer sẽ kiểm tra tài khoản thực tế.

Ví dụ chọn `adminer:latest` để dễ thực hành. Đối với CI hoặc stack cần tái tạo nghiêm ngặt, hãy thay bằng image tag/digest cố định đã kiểm thử, vì `latest` có thể thay đổi theo thời gian.

### Sơ đồ luồng

~~~mermaid
flowchart LR
    T["Editor/terminal"] --> C["compose.yaml + .env"]
    C --> CLI["docker compose"]
    CLI --> E["Docker Engine"]
    H["Trình duyệt :8080"] --> A["adminer"]
    A -->|"db:5432"| D["PostgreSQL"]
    D --- V[("Volume db_data")]
    S["Secret file"] -.-> D
    subgraph B["Network backend"]
      A
      D
    end
    E --> B
~~~

## 6. Làm quen công cụ dòng lệnh Compose

Chạy các lệnh trong thư mục `compose-lab`.

### 6.1. Kiểm tra YAML

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config --images
~~~

- `config --quiet` kiểm tra Compose có phân tích được cấu hình không; thành công thường không in nội dung.
- `config --services` liệt kê `db` và `adminer`.
- `config --images` liệt kê image của stack.

Có thể dùng `docker compose config` để xem cấu hình đã được nội suy. Đầu ra có thể lộ giá trị nhạy cảm nếu dự án khai báo chúng qua biến; không dán nguyên đầu ra ra bên ngoài khi chưa kiểm tra.

### 6.2. Khởi động stack

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
~~~

`up -d` tải image nếu cần, tạo network/volume và chạy container nền. `ps` cho biết service đã chạy hay còn lỗi. Khi DB healthy và Adminer đang chạy, mở trình duyệt tại:

~~~text
http://127.0.0.1:8080
~~~

Ở màn hình đăng nhập Adminer:

| Trường | Giá trị |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `app` hoặc giá trị `DB_USER` |
| Password | Nội dung `secrets/db_password.txt` |
| Database | `appdb` hoặc giá trị `DB_NAME` |

Trong container Adminer, `localhost` chỉ Adminer; tên service `db` mới là địa chỉ database trên mạng Docker.

Kiểm tra PostgreSQL từ CLI:

~~~bash
docker compose exec db pg_isready -U app -d appdb
~~~

Nếu đã thay `DB_USER` hoặc `DB_NAME` trước lần khởi tạo database, thay `app` và `appdb` trong lệnh kiểm tra tương ứng.

### 6.3. Đổi cổng host

Nếu cổng 8080 đã được sử dụng, sửa `.env`:

~~~dotenv
ADMINER_PORT=8081
DB_USER=app
DB_NAME=appdb
~~~

Chạy lại:

~~~bash
docker compose up -d
docker compose ps
~~~

Sau đó truy cập `http://127.0.0.1:8081`. Cổng Adminer trong container vẫn là 8080; `.env` chỉ thay cổng publish ra máy host.

### 6.4. Dừng, chạy lại và dọn stack

~~~bash
docker compose stop
docker compose start
docker compose down
~~~

`stop` dừng container hiện có; `start` chạy lại chúng. `down` xóa container và network của stack nhưng **không xóa named volume theo mặc định**. Khi `up -d` trở lại, database có thể dùng tiếp dữ liệu ở `db_data`.

**Không dùng `docker compose down -v` khi muốn giữ dữ liệu.** Tùy chọn `-v` yêu cầu xóa cả named volume của project.

### 6.5. Tách các lượt chạy bằng project name

~~~bash
docker compose -p demo-a up -d
docker compose -p demo-a ps
docker compose -p demo-a down
~~~

Giữ cùng `-p` cho một lượt chạy. Thay tên project đồng nghĩa thao tác trên một stack khác. Nhiều stack khác project vẫn có thể xung đột nếu cùng publish một cổng host.

## 7. Xử lý sự cố lúc thiết lập

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `docker: command not found` / `docker is not recognized` | Docker CLI chưa cài hoặc chưa nằm trên `PATH` | Kiểm tra cài đặt Docker, mở lại terminal |
| `docker: 'compose' is not a docker command` | Thiếu Compose plugin | Cài plugin tương thích rồi chạy `docker compose version` |
| `Cannot connect to the Docker daemon` | Engine/Desktop chưa chạy hoặc context sai | Kiểm tra `docker info`, `docker context show` và trạng thái Engine |
| `permission denied` khi truy cập Docker socket trên Linux | Quyền tài khoản chưa phù hợp | Sử dụng cơ chế cấp quyền/rootless đã được chấp thuận |
| `yaml: line ... did not find expected key` | Sai thụt lề, dùng tab, thiếu dấu `:` hoặc nháy | Soát lại YAML trong editor, chạy `config --quiet` |
| `service ... has neither an image nor a build context` | `image` đặt sai cấp hoặc thiếu | Đặt `image` bên trong service tương ứng |
| `secret ... file does not exist` | Sai đường dẫn hoặc chưa tạo secret | Kiểm tra `secrets/db_password.txt` trong project |
| `port is already allocated` | Cổng host 8080 đang bị chiếm | Đổi `ADMINER_PORT` và chạy lại `up -d` |
| Adminer không vào được PostgreSQL | Nhập `localhost` thay `db`, DB chưa khỏe hoặc sai tài khoản | Dùng server `db`, xem `ps` và `logs db` |
| Đổi mật khẩu trong file nhưng không đăng nhập được | PostgreSQL đã được khởi tạo trong volume với mật khẩu cũ | Đổi password bằng PostgreSQL; không tự xóa volume có dữ liệu cần giữ |
| Chạy hai stack bị trùng tài nguyên | Cùng project name hoặc host port | Chọn `-p` và cổng host riêng |

Có thể chẩn đoán theo thứ tự sau:

~~~text
docker compose version
         │
         ▼
docker info
         │
         ▼
docker compose config --quiet
         │
         ▼
docker compose ps
         │
         ▼
docker compose logs --tail=50 <service>
~~~

Nếu hai bước đầu lỗi, cần xử lý CLI/Engine. Nếu `config` lỗi, xem YAML, biến và tệp đầu vào. Nếu container đã chạy nhưng ứng dụng có vấn đề, xem log và kiểm tra từ bên trong bằng `docker compose exec`.

## 8. Quy ước giúp môi trường phát triển và kiểm thử có thể tái tạo

| Loại dữ liệu | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Cấu hình chung | `compose.yaml`, `.env.example` | Commit vào Git, review thay đổi |
| Biến riêng theo môi trường | `.env` | Sinh từ mẫu, đặt riêng theo máy và CI |
| Secret | `secrets/db_password.txt` | Không commit; quản lý quyền và nguồn cấp secret |
| Dữ liệu bền vững | Volume `db_data` | Có chính sách backup, reset và vòng đời dữ liệu |
| Kết quả build | Image của ứng dụng | Pin tag/digest, dùng lockfile dependency |

Compose lưu lại **cách ghép các container** nhưng không tự khóa mọi phiên bản và mọi trạng thái. Để hai lần chạy có kết quả gần nhau, cần đồng nhất image/digest, cấu hình đầu vào, dữ liệu khởi tạo, project name và Docker context. Với kiểm thử tích hợp, nên có bước kiểm tra cú pháp `docker compose config --quiet`, sau đó kiểm tra health và một tương tác thật qua các service.

Phân biệt **máy host** và **container** là nguyên tắc quan trọng: terminal host chạy `docker compose`; `docker compose exec` thực thi lệnh trong container; `localhost` trong hai môi trường chỉ những đối tượng khác nhau.

## 9. Bài tập cuối bài

1. Chạy `docker --version`, `docker compose version`, `docker info`, `docker context show`; giải thích ý nghĩa từng lệnh.
2. Tạo thư mục `compose-lab`, tệp cấu hình và secret theo cấu trúc bài học; xác nhận editor sử dụng spaces.
3. Chạy `docker compose config --quiet`. Cố ý làm sai thụt lề của `image`, quan sát lỗi, sửa và chạy kiểm tra lại.
4. Chạy `docker compose up -d` và `ps`; đăng nhập Adminer từ trình duyệt vào service `db`.
5. Đổi `ADMINER_PORT` từ 8080 thành 8081 trong `.env`, khởi tạo lại stack và xác nhận cổng mới.
6. Chạy `down` rồi `up -d`; giải thích vì sao volume `db_data` được giữ và khi nào `down -v` có thể gây mất dữ liệu.

**Tiêu chí hoàn thành:** Từ terminal tại thư mục dự án, bạn kiểm tra được Docker/Compose, xác thực YAML, dựng và quan sát stack, kết nối hai service qua DNS Docker, thay cấu hình host port bằng `.env` và dọn stack mà không vô tình xóa dữ liệu database.

## Kết luận

Công việc chuẩn bị Docker Compose gồm xác nhận CLI giao tiếp được với Engine, thống nhất cấu trúc thư mục, cấu hình editor hiểu YAML và tách rõ cấu hình dùng chung, biến theo môi trường, secret và dữ liệu bền vững. Khi các bước này ổn định, bạn có nền tảng để tiếp tục xây dựng stack phát triển hoặc kiểm thử tích hợp với nhiều service, network, volume, healthcheck và cơ chế xử lý phụ thuộc có thể tái tạo.
