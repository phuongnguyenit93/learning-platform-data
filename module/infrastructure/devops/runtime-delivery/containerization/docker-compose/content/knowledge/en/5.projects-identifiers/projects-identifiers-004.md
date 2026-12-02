# Chọn tệp bằng `-f` và quản lý `COMPOSE_FILE` có kiểm soát

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Xác định Docker Compose đọc **tệp cấu hình nào** khi có cờ `-f`, biến `COMPOSE_FILE` hoặc cơ chế tìm tệp mặc định.
- Chọn một hoặc nhiều tệp YAML theo môi trường phát triển, kiểm thử tích hợp hoặc staging; hiểu **thứ tự ghép (merge)** và quy tắc đường dẫn.
- Cấu hình `COMPOSE_FILE` trong Bash, PowerShell hoặc `.env`, dùng đúng dấu phân tách trên từng hệ điều hành.
- Phân biệt **chọn file** (`-f`/`COMPOSE_FILE`), **đặt tên project** (`-p`/`COMPOSE_PROJECT_NAME`), **chọn Docker context** và **đưa biến vào container** (`environment`/`env_file`).
- Kiểm tra cấu hình trước khi khởi chạy, giảm nguy cơ tác động nhầm service, network, volume, secret hoặc dữ liệu bền vững.

Chủ đề thuộc chương **Project và định danh** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn vận hành ứng dụng nhiều container bằng services, networks, volumes, biến môi trường, healthchecks và secrets; đồng thời dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo. Việc chọn sai tệp Compose có thể khiến `up` tạo sai cấu hình, `down` tác động nhầm project hoặc quy trình CI trỏ đến dữ liệu không dự kiến.

## 1. Compose xác định tệp YAML đầu vào như thế nào?

Một repository có thể có những tệp sau:

```text
project/
├── compose.yaml
├── compose.override.yaml
├── compose.dev.yaml
├── compose.ci.yaml
└── compose.prod.yaml
```

`compose.yaml` là tệp cơ sở theo quy ước. Các file `compose.dev.yaml`, `compose.ci.yaml` và `compose.prod.yaml` chỉ là **tên do nhóm đặt**; Compose không tự suy luận môi trường từ phần tên `dev`/`ci`/`prod`.

**Thứ tự ưu tiên để chọn danh sách tệp**:

| Ưu tiên | Nguồn | Ví dụ | Kết quả |
| --- | --- | --- | --- |
| **1 — cao nhất** | Cờ CLI `-f` hoặc `--file` | `docker compose -f compose.yaml -f compose.ci.yaml config` | Chọn đúng tập file được liệt kê trên CLI. |
| **2** | Biến `COMPOSE_FILE` | `COMPOSE_FILE=compose.yaml:compose.dev.yaml` trên Linux/macOS | Dùng giá trị biến khi không có cờ `-f`. |
| **3** | Phát hiện mặc định | `docker compose config` | Tìm `compose.yaml`/tên tương thích từ thư mục hiện tại và có thể đi lên thư mục cha. |

Trong chế độ mặc định, nếu có `compose.override.yaml` ở cùng nơi với tệp cơ sở, Compose có thể đọc và ghép tự động. Với `-f` hoặc `COMPOSE_FILE` tường minh, hãy **liệt kê chính xác tất cả tệp cần ghép**, không mặc định rằng override sẽ được thêm tự động.

Tương tự, khi một shell đã đặt `COMPOSE_FILE` thì chạy `docker compose config` có thể đọc khác hoàn toàn so với shell khác dù cùng working directory.

Ba lệnh sau **có thể cho ra ba mô hình khác nhau**:

```bash
# Compose tự tìm tệp:
docker compose config

# Chỉ dùng file cơ sở:
docker compose -f compose.yaml config

# Dùng cơ sở rồi áp dụng override:
docker compose -f compose.yaml -f compose.dev.yaml config
```

**Điểm nhớ:** `-f` là tùy chọn của `docker compose`, đặt **trước** lệnh con như `config`, `up`, `ps` và `down`.

## 2. Cách dùng `-f` rõ ràng, có thể kiểm tra

### 2.1. Chọn một tệp tại đường dẫn cụ thể

```bash
docker compose -f ./deploy/compose.yaml config --quiet
```

- `./deploy/compose.yaml` được tìm theo **thư mục làm việc nơi bạn gọi lệnh**.
- `config --quiet` kiểm tra Compose có đọc và chuẩn hóa mô hình hợp lệ không, mà không tạo container.
- Có thể dùng tên bất kỳ, ví dụ `-f ./infra/local.yml`, miễn tệp tồn tại và đúng Compose Specification.

Đừng suy rằng script đang chạy tại thư mục chứa script. Trong CI, working directory có thể do runner hoặc job thiết lập; đường dẫn tương đối cần kiểm tra theo vị trí thực tế khi lệnh chạy.

### 2.2. Ghép nhiều tệp theo thứ tự

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

Tệp đầu tiên là **base**. Các tệp tiếp theo có thể bổ sung, ghi đè hoặc hợp nhất trường với nội dung trước đó theo quy tắc của Compose Specification.

**Tệp `compose.yaml`:**

```yaml
name: inventory-lab

services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    networks:
      - backend

networks:
  backend:
```

**Tệp `compose.dev.yaml`:**

```yaml
services:
  web:
    environment:
      APP_MODE: development
    ports:
      - "127.0.0.1:8081:80"
```

**Sau khi ghép**: service `web` vẫn dùng `nginx:alpine` và network `backend`, `LOG_LEVEL=info` được giữ, `APP_MODE` đổi thành `development`, còn host port `8081` được bổ sung.

Một số nguyên tắc merge thường gặp:

| Loại cấu hình | Kết quả khi file sau cùng đặt lại |
| --- | --- |
| Giá trị đơn như `image`, `command` | Giá trị file sau thay thế. |
| Mapping `environment`, `labels` | Ghép theo tên khóa; khóa trùng dùng giá trị của file sau. |
| `ports`, `expose` và các danh sách | Thường ghép theo quy tắc riêng, **không phải xóa toàn bộ danh sách cũ**. |
| `volumes` và `devices` | Có quy tắc merge riêng theo vị trí mount đích trong container. |
| `name:` ở cấp cao nhất | Giá trị từ file sau có thể tác động tên project nếu không có `-p` hay `COMPOSE_PROJECT_NAME`. |

Ví dụ nguy hiểm: base đã có `ports: ["8080:80"]`, override thêm `ports: ["8081:80"]`. Bạn **không nên mặc định** `8080` sẽ biến mất. Hãy đọc `docker compose config` để biết cả hai ánh xạ có còn không. Với nhiều môi trường, cách đơn giản là **không khai báo host port trong base**; để mỗi override thêm đúng cổng cần dùng.

### 2.3. File đầu tiên cũng là mốc cho đường dẫn tương đối

Xét cấu trúc:

```text
repo/
├── compose.yaml
├── config/
│   └── web.conf
└── overrides/
    └── dev/
        └── compose.dev.yaml
```

Bạn chạy:

```bash
docker compose -f compose.yaml -f overrides/dev/compose.dev.yaml config
```

Nếu override chứa:

```yaml
services:
  web:
    volumes:
      - ./config/web.conf:/etc/example/web.conf:ro
```

thì `./config/web.conf` trong mô hình merge được tính từ **thư mục của file đầu tiên** (`repo/`). Nó trỏ đến `repo/config/web.conf`, **không** phải `repo/overrides/dev/config/web.conf`.

Quy tắc này áp dụng cho đường dẫn tương đối của build context, bind mount, `env_file` và tài nguyên khác trong các file được ghép bằng `-f`. Nó giải thích vì sao đặt một override ở thư mục sâu có thể làm Compose tìm sai đường dẫn nếu người viết nhầm cơ sở tính đường dẫn.

Có thể thay cơ sở bằng `--project-directory` khi phù hợp, nhưng phải kiểm tra lại mô hình sau đó. Nếu muốn mỗi tệp độc lập giữ đường dẫn tương đối theo vị trí riêng, tìm hiểu cơ chế `include` thay vì ghép mọi file bằng `-f`.

**Cảnh báo đảo thứ tự:** `-f compose.yaml -f compose.dev.yaml` và `-f compose.dev.yaml -f compose.yaml` không tương đương. Bạn vừa thay thứ tự ghi đè vừa có thể thay thư mục cơ sở của đường dẫn.

### 2.4. Tùy chọn đọc từ stdin

```bash
# Với shell có hỗ trợ pipe:
cat compose.yaml | docker compose -f - config
```

`-f -` đọc cấu hình từ standard input. Khi dùng stdin, đường dẫn tương đối được tính theo working directory hiện tại. Cách này phù hợp để thử nghiệm/generate cấu hình có kiểm soát, nhưng môi trường nhóm thường dễ audit hơn nếu dùng tệp được lưu và quản lý phiên bản.

## 3. `COMPOSE_FILE`: lựa chọn qua biến môi trường

`COMPOSE_FILE` là **biến định cấu hình Compose CLI**, có tác dụng tương đương danh sách `-f` khi không truyền `-f`. Biến có thể đến từ shell hoặc tệp biến dùng cho Compose.

### 3.1. Linux, macOS và Bash trên WSL 2

```bash
# Một lệnh duy nhất: không làm đổi biến của shell cho các lệnh sau
COMPOSE_FILE=compose.yaml docker compose config --quiet

# Ghép nhiều file bằng dấu hai chấm (:)
COMPOSE_FILE=compose.yaml:compose.dev.yaml docker compose config --quiet
```

Nếu cần nhiều lệnh chung bộ file:

```bash
export COMPOSE_FILE='compose.yaml:compose.dev.yaml'
docker compose config --quiet
docker compose config --services

# Trả shell về trạng thái không đặt COMPOSE_FILE
unset COMPOSE_FILE
```

Ưu tiên giá trị có hiệu lực cho **một lệnh** hoặc script cụ thể thay vì đặt biến toàn cục trong profile shell.

### 3.2. Windows PowerShell

Trên Windows khi sử dụng Docker CLI từ PowerShell, dấu phân tách nhiều file mặc định là **dấu chấm phẩy (`;`)**:

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.dev.yaml"
docker compose config --quiet
docker compose config --services

# Xóa biến của phiên PowerShell
Remove-Item Env:COMPOSE_FILE
```

So sánh:

| Nơi thực thi Docker CLI | Dấu ngăn cách danh sách `COMPOSE_FILE` | Ví dụ |
| --- | --- | --- |
| Linux/macOS/Bash trong WSL | `:` | `compose.yaml:compose.dev.yaml` |
| Windows PowerShell/CMD | `;` | `compose.yaml;compose.dev.yaml` |

Có thể thay dấu ngăn cách bằng biến `COMPOSE_PATH_SEPARATOR`. Khi script cần chạy đa nền tảng, liệt kê nhiều cờ `-f` thường minh bạch hơn việc thiết lập hai biến điều khiển.

### 3.3. Đặt `COMPOSE_FILE` trong `.env`

Ví dụ tệp `.env` dành cho **Linux/macOS**:

```dotenv
COMPOSE_FILE=compose.yaml:compose.dev.yaml
COMPOSE_PROJECT_NAME=inventory_dev
IMAGE_TAG=alpine
```

Nếu không có `-f` và không có biến shell cùng tên được ưu tiên hơn, Compose có thể lấy `COMPOSE_FILE` từ `.env` để chọn bộ tệp. Với Docker CLI trên Windows, danh sách tương đương thường dùng `;` hoặc đặt `COMPOSE_PATH_SEPARATOR` phù hợp.

**Hai điểm cần nhớ:**

1. Không phải cứ có `.env` là mọi biến trong đó được đưa vào container. Nó trước hết phục vụ cấu hình Compose và nội suy.
2. Khi lựa chọn file thay đổi thư mục project, quy tắc Compose về việc nạp `.env` từ thư mục đang gọi và thư mục project có thể làm xuất hiện một nguồn biến khác với mức ưu tiên thấp hơn. Vì vậy, khi chuyển working directory hoặc dùng `--env-file`, cần xác minh lại giá trị Compose thực tế sử dụng.

### 3.4. Mức ưu tiên khi các nguồn xung đột

Ví dụ trên Linux:

```text
# Trong .env:
COMPOSE_FILE=compose.yaml:compose.dev.yaml

# Trong shell:
COMPOSE_FILE=compose.yaml:compose.ci.yaml

# Trên CLI:
docker compose -f compose.yaml -f compose.prod.yaml config
```

**Kết quả:** Compose đọc `compose.yaml` + `compose.prod.yaml`, bởi `-f` trên CLI thắng `COMPOSE_FILE`. Nếu bỏ `-f`, biến shell `COMPOSE_FILE` được ưu tiên hơn biến cùng tên trong `.env`. Nếu biến shell cũng không được đặt, Compose mới có thể lấy từ `.env`.

Bản chất lựa chọn theo nguồn:

```text
-f/--file trên CLI
       ↓ nếu không có
COMPOSE_FILE từ môi trường (shell/.env với mức ưu tiên riêng)
       ↓ nếu không có
Tìm file mặc định theo working directory và thư mục cha
```

**Thực hành kiểm tra:** ở mỗi máy, ghi lại câu lệnh đầy đủ và nguồn `COMPOSE_FILE`. Một terminal PowerShell đang giữ biến cũ có thể triển khai sai bộ file dù người vận hành đã chuyển thư mục dự án.

## 4. Phân biệt `COMPOSE_FILE`, `.env`, `--env-file` và `env_file:`

Tên gần giống nhau nhưng có trách nhiệm khác nhau:

| Cơ chế | Xuất hiện ở đâu? | Mục đích |
| --- | --- | --- |
| `COMPOSE_FILE` | Biến môi trường shell hoặc tệp biến của Compose | Chọn **tệp Compose YAML** cần đọc. |
| `.env` | Tệp `KEY=VALUE` dùng cho Compose | Chứa biến điều khiển như `COMPOSE_FILE` và biến cho nội suy. |
| `--env-file ./config/dev.env` | Cờ toàn cục của `docker compose` | Chọn tệp biến dùng cho Compose, **không trực tiếp chọn YAML**. |
| `services.web.env_file` | Khóa trong một file Compose YAML | Đưa biến môi trường vào **container web**. |

Ví dụ:

```yaml
services:
  web:
    image: nginx:${IMAGE_TAG:-alpine}
    env_file:
      - ./config/web.env
```

`IMAGE_TAG` có thể được lấy từ shell hoặc tệp biến dành cho Compose để nội suy tên image. `./config/web.env` sẽ được xử lý như nguồn biến môi trường cho container `web`; nó **không phải danh sách Compose file**.

Để xem các biến Compose dùng cho nội suy, một số phiên bản cung cấp `docker compose config --environment`. Lệnh này có thể hiển thị giá trị nhạy cảm; không chạy trên log CI công khai. Với yêu cầu chỉ kiểm tra hợp lệ, dùng `docker compose config --quiet`.

Trong module này, mật khẩu và khóa nên được quản lý qua `secrets` và cơ chế lưu trữ an toàn, không commit giá trị thật vào `.env` hoặc file YAML.

## 5. Chọn file khác với tên project và Docker context

Chọn đúng YAML vẫn chưa đủ nếu các lệnh tiếp theo chạy vào sai **project** hoặc sai **Docker daemon**.

### 5.1. Tên project được quyết định theo thứ tự

1. Cờ `-p` / `--project-name` trên CLI.
2. Biến `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` trong mô hình Compose; nếu nhiều file đặt `name:`, giá trị cuối có thể được dùng.
4. Tên thư mục project chứa file Compose; với nhiều `-f`, dựa trên file đầu tiên.
5. Tên thư mục hiện tại nếu không chỉ định file.

Ví dụ:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --quiet
docker compose -f compose.yaml -f compose.ci.yaml -p inventory_ci config --quiet
```

Hai tổ hợp có **tên project tách biệt**, vì `-p` được chỉ định tường minh. Project name góp phần đặt tên và gắn nhãn các container, network và volume do Compose quản lý. Tuy vậy, các host port cố định hoặc tài nguyên `external` vẫn có thể trùng nhau giữa các project.

### 5.2. Context quyết định daemon đích

`docker context show` cho biết context hiện được Docker CLI sử dụng. Project `inventory_dev` trên Docker Desktop local khác với project trùng tên trên Docker Engine remote.

```bash
docker context show
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --quiet
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev ps
```

`config` xác nhận mô hình; `ps` truy cập daemon để xem container của project. Khi thao tác trên môi trường quan trọng, xác nhận **cả** context và project trước khi chạy `up`, `down` hoặc lệnh dọn dữ liệu.

### 5.3. Cùng `-p` nhưng thay `-f` không tạo project mới

Nếu đã chạy `docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev up -d`, rồi chạy `docker compose -f compose.yaml -f compose.ci.yaml -p inventory_dev up -d`, Compose vẫn coi đây là **cùng project `inventory_dev`** trên cùng daemon. Lệnh sau có thể cập nhật hoặc tạo lại container để khớp cấu hình mới.

Do đó, để dev và CI chạy song song, dùng project name riêng, cổng host phù hợp và tài nguyên không xung đột. Nếu Compose báo orphan, hãy kiểm tra vì sao service cũ còn tồn tại thay vì lập tức dùng `--remove-orphans`.

## 6. Quy trình chọn tệp có kiểm soát

Với dự án thực tế, làm theo cùng một trình tự cho mọi môi trường.

### Bước 1 — Xác định bộ file

| Mục đích | Bộ file được chỉ định | Project name |
| --- | --- | --- |
| Local development | `-f compose.yaml -f compose.dev.yaml` | `-p inventory_dev` |
| Integration test | `-f compose.yaml -f compose.ci.yaml` | `-p inventory_ci` |
| Staging | `-f compose.yaml -f compose.staging.yaml` | `-p inventory_staging` |

Tên này là ví dụ quy ước; nhóm có thể chọn tên khác, nhưng cần viết nhất quán trong script và tài liệu dự án.

### Bước 2 — Kiểm tra môi trường và cấu hình

```bash
docker compose version
docker context show
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --quiet
```

Nếu bước `config` lỗi vì thiếu file, sai YAML, biến nội suy chưa cấp hoặc đường dẫn nguồn không phù hợp, khắc phục trước khi tạo container.

### Bước 3 — Đọc mô hình đã ghép

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --services
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --images
```

Đối chiếu những điểm sau:

- Service nào thực sự sẽ chạy? Override có bổ sung service không?
- Những host port nào được publish? Có giữ lại port trong base ngoài ý định?
- Bind mount, `env_file`, config và secret có đúng đường dẫn theo file đầu tiên?
- Network, named volume và `external` có làm chia sẻ tài nguyên với project khác không?
- Các healthcheck/`depends_on` có phù hợp với tích hợp dịch vụ và kiểm thử tái tạo được không?

### Bước 4 — Dùng lại nguyên bộ `-f` và `-p`

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev up -d
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev ps
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev logs --tail=50
```

Dừng stack:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev down
```

`down` thông thường không xóa named volume. `down -v` có thể xóa named volume do Compose quản lý và dữ liệu bên trong; chỉ dùng sau khi đã xác định rõ project, daemon và chủ đích xóa. Tránh xóa tài nguyên external hoặc volume có dữ liệu dùng chung theo suy đoán.

### Bước 5 — Chuẩn hóa trong CI

Thay vì dựa vào `COMPOSE_FILE` còn sót trong máy runner, khai báo danh sách file rõ ràng trong script CI:

```bash
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  -p inventory_ci \
  config --quiet
```

Sau đó sử dụng **chính xác** bộ `-f` và `-p` đó cho những bước `up`, kiểm tra health/log và `down`. Với các job chạy song song trên cùng daemon, project name cần duy nhất theo job và các host port phải tránh đụng nhau.

## 7. Bài thực hành: so sánh hai môi trường trên cùng một base

Mục tiêu chính là **quan sát bộ file và kết quả merge** bằng `config`, không cần Docker daemon để thực hiện phần tĩnh.

### 7.1. Tạo các tệp

```text
compose-select-lab/
├── compose.yaml
├── compose.dev.yaml
└── compose.ci.yaml
```

**`compose.yaml`:**

```yaml
name: compose-select-lab

services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
    volumes:
      - cache_data:/data
    networks:
      - app_net

networks:
  app_net:

volumes:
  cache_data:
```

`web` (Nginx) và `cache` (Redis) được dùng để minh họa stack nhiều service. Nginx mặc định **không đọc** biến `APP_MODE` hoặc gọi Redis; các biến đó chỉ giúp học viên nhận ra phần cấu hình được merge. Redis bật AOF nhằm minh họa dữ liệu bền vững trên named volume.

**`compose.dev.yaml`:**

```yaml
services:
  web:
    environment:
      APP_MODE: development
    ports:
      - "127.0.0.1:8081:80"
  cache:
    ports:
      - "127.0.0.1:6380:6379"
```

**`compose.ci.yaml`:**

```yaml
services:
  web:
    environment:
      APP_MODE: ci
  cache:
    environment:
      TEST_SUITE: integration
```

`TEST_SUITE` chỉ minh họa cấu hình môi trường; image Redis mặc định không sử dụng biến này làm một tham số vận hành.

### 7.2. Đối chiếu ba lựa chọn bằng `-f`

```bash
# Chỉ base
docker compose -f compose.yaml -p select_base config --quiet

# Base + dev
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev config

# Base + CI
docker compose -f compose.yaml -f compose.ci.yaml -p select_ci config
```

Kỳ vọng:

| Thuộc tính | Base | Base + Dev | Base + CI |
| --- | --- | --- | --- |
| `web.environment.APP_MODE` | `base` | `development` | `ci` |
| `web.environment.LOG_LEVEL` | `info` | `info` | `info` |
| Host port của `web` | Không công bố | `127.0.0.1:8081` → `80` | Không công bố |
| Host port của `cache` | Không công bố | `127.0.0.1:6380` → `6379` | Không công bố |
| `cache.environment.TEST_SUITE` | Không có | Không có | `integration` |
| Named volume `cache_data` | Có | Có | Có |

Nếu thực tế khác bảng, hãy đối chiếu lệnh và nội dung file; không sửa bằng cách đoán kết quả merge.

### 7.3. Kiểm tra tương đương bằng `COMPOSE_FILE`

**Linux/macOS/WSL Bash:**

```bash
COMPOSE_FILE=compose.yaml:compose.dev.yaml docker compose -p select_dev config --quiet
COMPOSE_FILE=compose.yaml:compose.ci.yaml docker compose -p select_ci config --quiet
```

**PowerShell:**

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.dev.yaml"
docker compose -p select_dev config --quiet

$env:COMPOSE_FILE = "compose.yaml;compose.ci.yaml"
docker compose -p select_ci config --quiet

Remove-Item Env:COMPOSE_FILE
```

Kết quả phải tương đương với các lệnh `-f` tương ứng.

### 7.4. Thử nghiệm độ ưu tiên

Trên Bash:

```bash
COMPOSE_FILE=compose.yaml:compose.dev.yaml \
  docker compose -f compose.yaml -f compose.ci.yaml -p select_ci config
```

Dù biến `COMPOSE_FILE` trỏ đến file dev, kết quả vẫn phải có `web.environment.APP_MODE: ci` vì danh sách `-f` của lệnh chỉ định file CI. Trên PowerShell, đặt `$env:COMPOSE_FILE = "compose.yaml;compose.dev.yaml"` trước lệnh `-f compose.yaml -f compose.ci.yaml`, kiểm tra tương tự rồi `Remove-Item Env:COMPOSE_FILE`.

### 7.5. Chạy thử tùy chọn

Khi Docker Engine đã hoạt động, registry truy cập được và các port chưa bị chiếm:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev up -d
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev ps
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev down
```

Có thể mở `http://127.0.0.1:8081` để thấy trang mặc định của Nginx. Sau `down`, named volume vẫn có thể tồn tại vì không dùng `-v`. Muốn kiểm tra tính bền vững của Redis cần ghi và đọc lại dữ liệu, không suy từ việc volume có tên.

## 8. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
| --- | --- | --- |
| `no configuration file provided` | Không tìm được file mặc định hoặc đường dẫn từ biến không hợp lệ. | Chọn rõ bằng `-f`, xác nhận thư mục làm việc. |
| `open ... no such file` | Sai tên file hoặc chạy từ thư mục không mong muốn. | Kiểm tra đường dẫn tương đối/tuyệt đối và thứ tự file. |
| Sửa file dev nhưng `config` vẫn như CI | Shell còn `COMPOSE_FILE` cũ hoặc lệnh có `-f` khác. | Kiểm tra nguồn và mức ưu tiên; truyền `-f` rõ ràng. |
| Thêm port mới nhưng port cũ vẫn còn | Quy tắc merge danh sách không thay toàn bộ. | Kiểm tra `config`, thiết kế lại cổng ở override. |
| Bind mount chỉ hoạt động khi chạy từ một thư mục | Hiểu sai base của đường dẫn trong nhiều `-f`. | Tính lại theo file đầu tiên hoặc `--project-directory` đã xác minh. |
| `COMPOSE_FILE` nhiều file bị tách sai | Dùng dấu `:` trên Windows CLI hoặc `;` trên Linux/WSL. | Đúng dấu theo nền tảng hoặc `COMPOSE_PATH_SEPARATOR`. |
| `down` không thấy container | Tên project khác hoặc Docker context khác. | Đối chiếu `-p`, file đầu vào, `docker context show`. |
| Hai stack làm thay đổi container của nhau | Chúng dùng chung project name trên cùng daemon. | Tách `-p` và kiểm tra tài nguyên external/host port. |
| Giá trị biến nội suy khác dự kiến | Shell, `.env` và `--env-file` có ưu tiên khác nhau. | Xem nguồn biến, tránh đưa secrets vào log. |
| Dữ liệu tích hợp bị xóa sau dọn môi trường | Chạy `down -v` lên project hoặc volume không mong muốn. | Xác minh đúng project/daemon trước khi dọn; không dùng `-v` nếu phải giữ dữ liệu. |

Không xử lý sự cố bằng `--remove-orphans` hoặc `down -v` khi chưa hiểu tác động lên container và dữ liệu.

## 9. Tự đánh giá

### Bài 1 — Chọn tệp và tên project

Trong `.env` trên Linux có `COMPOSE_FILE=compose.yaml:compose.dev.yaml`. Shell đặt `COMPOSE_FILE=compose.yaml:compose.staging.yaml`. Người vận hành chạy:

```bash
docker compose -f compose.yaml -f compose.ci.yaml -p inventory_ci config
```

**Câu hỏi:** Compose dùng những file nào? Project tên gì?

**Đáp án:** Danh sách file là `compose.yaml` + `compose.ci.yaml` do `-f` thắng `COMPOSE_FILE`. Project tên `inventory_ci` vì `-p` có ưu tiên cao nhất đối với tên project. Biến shell sẽ thắng `.env` chỉ khi lệnh không có `-f`.

### Bài 2 — Đường dẫn trong override

Tệp base ở `/workspace/app/compose.yaml`, override ở `/workspace/app/deploy/compose.ci.yaml`. Override chứa `env_file: ./deploy/ci.env`. Chạy:

```bash
docker compose -f /workspace/app/compose.yaml \
  -f /workspace/app/deploy/compose.ci.yaml \
  config --quiet
```

**Câu hỏi:** Compose tìm `ci.env` ở đâu?

**Đáp án:** Khi merge nhiều `-f`, đường dẫn trong override được tính theo thư mục file đầu tiên. Đường dẫn nguồn sẽ là `/workspace/app/deploy/ci.env`; nó không được tính từ chính thư mục `/workspace/app/deploy`. Đường dẫn ví dụ này theo Linux.

### Bài 3 — Tách dev và CI

Một nhóm muốn chạy cùng một dự án ở dev và CI trên cùng Docker Engine. Mỗi môi trường dùng override riêng và service PostgreSQL dùng named volume.

**Yêu cầu:** Lập hai lệnh `config --quiet`, hai lệnh `up -d` và hai lệnh `down` sử dụng nhất quán `-f`/`-p`. Giải thích vì sao các host port cố định và volume `external` vẫn có thể gây xung đột dù tên project khác nhau.

**Tiêu chí hoàn thành:** Bạn chủ động xác định được bộ file, thứ tự merge, đường dẫn theo base, tên project, context và dữ liệu bị ảnh hưởng trước khi chạy lệnh. Bạn giải thích được khác biệt giữa `COMPOSE_FILE`, `.env`, `--env-file` và `env_file:` mà không nhầm nguồn biến container với nguồn tệp Compose.

## Tài liệu tham khảo

- [Docker CLI — docker compose](https://docs.docker.com/reference/cli/docker/compose/) — `-f`, `--project-directory`, `-p` và mức ưu tiên của các biến so với cờ CLI.
- [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — cách ghép, override, đường dẫn tương đối và tệp mặc định.
- [Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/) — `COMPOSE_FILE`, `COMPOSE_PATH_SEPARATOR` và `COMPOSE_PROJECT_NAME`.
- [Interpolation and env files](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — `.env`, `--env-file` và ưu tiên nội suy.
- [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/) — cách đặt tên project để cô lập stack.
- [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra mô hình sau merge.
- [docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — tài nguyên bị xóa và ý nghĩa của `-v`.
