# Phân biệt quy tắc ghép mapping, danh sách và giá trị đơn trong Docker Compose

Docker Compose thường được dùng để định nghĩa một stack chung trong `compose.yaml` rồi bổ sung cấu hình cho phát triển, kiểm thử tích hợp hoặc môi trường triển khai trong các file khác. Chẳng hạn, file gốc khai báo `api`, `db`, network, volume và healthcheck; file phát triển thay mức log, publish thêm cổng hoặc gắn source code. Khi chạy nhiều file với `docker compose -f ... -f ...`, Docker Compose **ghép các mô hình cấu hình**, nhưng **không phải mọi trường đều có quy tắc “file sau thay thế file trước”**.

Một lỗi dễ xảy ra là viết `ports` trong file override và nghĩ danh sách cổng ở file gốc sẽ biến mất. Trên thực tế, hai cổng có thể cùng tồn tại. Ngược lại, khi ghi đè `command` bằng một danh sách mới, Compose **không** nối thêm các đối số vào lệnh cũ. Để tránh lỗi mạng, lộ cổng, mất mount dữ liệu hoặc healthcheck sai, cần hiểu cách Compose xử lý **mapping**, **giá trị đơn** và **danh sách**, cùng một số ngoại lệ đặc thù.

Bài học thuộc chương **Ghép và tái sử dụng cấu hình** của module **DEVOPS_DOCKER_COMPOSE**. Kiến thức này giúp bạn dựng stack nhiều container có thể tái tạo, trong đó service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets được khai báo nhất quán khi thay môi trường.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thứ tự ưu tiên khi dùng nhiều file `-f` trong `docker compose`.
2. Phân biệt **mapping ghép theo khóa**, **scalar được thay bằng giá trị sau** và **sequence thường được ghép nối**.
3. Nhận biết ngoại lệ: `command`, `entrypoint`, `healthcheck.test` được **thay thế**, dù có thể biểu diễn dưới dạng danh sách.
4. Hiểu quy tắc **duy nhất theo khóa** của `ports`, `volumes`, `secrets` và `configs` ở cấp service.
5. Dùng `docker compose config` để kiểm tra **cấu hình cuối cùng**, không suy đoán chỉ từ YAML từng file.
6. Biết khi nào cần `!reset`, `!override` hoặc thiết kế lại file để thay hẳn một danh sách.
7. Phân biệt Compose merge với YAML anchor/merge key và xử lý đúng nội suy biến/đường dẫn tương đối.
8. Thực hành ghép file base và dev, quan sát mapping kết quả, hai cổng được publish và healthcheck đã thay đổi.

**Yêu cầu thực hành:** Docker Engine hoặc Docker Desktop đang chạy, Compose plugin `docker compose` hoạt động, có thể tải `python:3.12-alpine` và `alpine:3.20`. Các ví dụ chỉ dùng dữ liệu giả, không dùng mật khẩu thật hay volume production.

## 2. Bắt đầu từ thứ tự file: bên phải được áp dụng sau

Ví dụ có hai file trong cùng thư mục:

```text
merge-lab/
├── compose.yaml
└── compose.dev.yaml
```

Lệnh:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

đọc file gốc `compose.yaml` rồi ghép nội dung `compose.dev.yaml` vào mô hình đó. Với trường có thể thay thế, **file khai báo sau có ưu tiên cao hơn**. Khi đổi thứ tự:

```bash
docker compose -f compose.dev.yaml -f compose.yaml config
```

thì kết quả **có thể khác**. Không nên để file override phụ thuộc vào việc người vận hành tự nhớ đúng thứ tự; hãy thống nhất lệnh trong tài liệu, script hoặc CI.

### 2.1. Quy trình ghép khái quát

```mermaid
flowchart TD
    A["compose.yaml — cấu hình base"] --> M["Compose merge"]
    B["compose.dev.yaml — phần override"] --> M
    M --> N["Mô hình Compose cuối cùng"]
    N --> C["docker compose config — kiểm tra trước"]
    N --> U["docker compose up — tạo hoặc cập nhật stack"]
```

**Đừng nhầm merge với chạy hai stack độc lập.** Hai khai báo `services.web` ở hai file được hiểu là **hai phần của cùng một service logic `web`** trong mô hình cuối cùng, không phải hai container web riêng chỉ vì có hai file.

Khi không truyền `-f`, Compose có thể tự nhận diện `compose.yaml` cùng file override mặc định `compose.override.yaml` nếu có theo quy ước. Với file tùy biến như `compose.dev.yaml`, hãy gọi `-f` tường minh hoặc quản lý danh sách qua cơ chế Compose CLI phù hợp.

### 2.2. Bảng quy tắc cần nhớ

| Dạng dữ liệu | Nguyên tắc chung khi có cả file gốc và file sau | Ví dụ |
| --- | --- | --- |
| **Scalar** (chuỗi, số, boolean) | **Giá trị sau thay giá trị trước** | `image`, `restart`, `working_dir`, `read_only` |
| **Mapping** (khóa → giá trị) | **Ghép theo từng khóa**; khóa trùng dùng giá trị sau, các khóa còn lại giữ nguyên | `environment`, `labels`, phần thuộc tính service |
| **Sequence** (danh sách) | **Thường ghép nối** phần tử trước và sau | Các danh sách thông thường được Compose merge |
| **Sequence đặc biệt** | Có quy tắc riêng, **không nối đơn giản** | `command`, `entrypoint`, `healthcheck.test` |
| **Tài nguyên đặc biệt dạng sequence** | Ghép theo **khóa duy nhất** của từng tài nguyên | `ports`, `volumes`, `secrets`, `configs` ở cấp service |

**Điểm kỹ thuật:** “mapping”, “scalar”, “sequence” là cách hiểu cấu trúc **mô hình Compose đã được phân tích và chuẩn hóa**, không chỉ hình dạng văn bản YAML ban đầu. Một số thuộc tính như `environment` hoặc `labels` có thể viết dạng danh sách trong YAML nhưng được xử lý theo ngữ nghĩa mapping.

## 3. Quy tắc 1: scalar bị ghi đè bởi giá trị ở file sau

**Scalar** là một giá trị đơn như string, boolean hoặc số.

Ví dụ, file gốc `compose.yaml`:

```yaml
services:
  api:
    image: alpine:3.20
    working_dir: /app
    read_only: false
    restart: "no"
```

File `compose.dev.yaml`:

```yaml
services:
  api:
    working_dir: /workspace
    read_only: true
    restart: on-failure
```

Mô hình ghép sẽ có các ý chính:

```yaml
services:
  api:
    image: alpine:3.20
    working_dir: /workspace
    read_only: true
    restart: on-failure
```

**Tại sao?** Ba trường trùng nhau `working_dir`, `read_only`, `restart` lấy giá trị sau; `image` chỉ có ở file gốc nên được giữ lại.

Bảng này giúp tránh một cách suy luận sai:

| Thuộc tính | Base | Dev | Sau merge |
| --- | --- | --- | --- |
| `image` | `alpine:3.20` | không khai | `alpine:3.20` |
| `working_dir` | `/app` | `/workspace` | `/workspace` |
| `read_only` | `false` | `true` | `true` |
| `restart` | `"no"` | `on-failure` | `on-failure` |

Không nên nói “file sau xóa tất cả trường không khai của file trước”. Nó chỉ **thay giá trị của khóa được khai lại**, theo quy tắc của trường tương ứng.

### 3.1. Cảnh báo về giá trị rỗng hoặc null

Một giá trị `null` hoặc chuỗi rỗng không phải lúc nào cũng có nghĩa “xóa thuộc tính” theo cách bạn tưởng. Ví dụ `command: null` có ngữ nghĩa riêng liên quan lệnh mặc định của image; `command: []` có thể biểu thị không chạy command mặc định. Nếu mục tiêu là **xóa cấu hình đã thừa hưởng**, hãy dùng cơ chế reset được Compose hỗ trợ hoặc thiết kế lại base/override thay vì đoán ý nghĩa của `null` ở mọi thuộc tính.

## 4. Quy tắc 2: mapping ghép theo khóa, không thay toàn bộ object

Đây là quy tắc quan trọng với `environment`, `labels` và các mapping lồng nhau.

**File gốc:**

```yaml
services:
  api:
    environment:
      APP_ENV: base
      LOG_LEVEL: info
      FEATURE_X: "false"
    labels:
      com.example.team: platform
      com.example.tier: backend
```

**File override:**

```yaml
services:
  api:
    environment:
      APP_ENV: dev
      DEBUG: "true"
    labels:
      com.example.team: local-dev
      com.example.stage: development
```

Kết quả logic:

```yaml
services:
  api:
    environment:
      APP_ENV: dev
      LOG_LEVEL: info
      FEATURE_X: "false"
      DEBUG: "true"
    labels:
      com.example.team: local-dev
      com.example.tier: backend
      com.example.stage: development
```

Giải thích:

- Khóa `APP_ENV` tồn tại ở hai file nên giá trị `dev` **thay** `base`.
- Khóa `LOG_LEVEL` và `FEATURE_X` chỉ có ở base nên **được giữ lại**.
- Khóa `DEBUG` chỉ có trong dev nên **được bổ sung**.
- Hai mapping `environment` và `labels` được ghép theo **từng key**, không bị xóa hết chỉ vì override xuất hiện.

### 4.1. Mapping lồng nhau cũng được ghép

Ví dụ:

```yaml
# Base
services:
  api:
    healthcheck:
      interval: 15s
      timeout: 5s
      retries: 3
      test: ["CMD", "true"]
```

```yaml
# Override
services:
  api:
    healthcheck:
      interval: 5s
```

Sau merge, `interval` đổi thành `5s`, còn `timeout`, `retries` và `test` từ base vẫn còn. Điều này rất hữu ích khi chỉ muốn điều chỉnh **nhịp healthcheck** ở môi trường dev mà giữ lệnh kiểm tra chung.

**Lưu ý:** bản thân trường `healthcheck.test` có **quy tắc thay thế riêng** nếu được khai trong file override, trình bày ở phần 6.

### 4.2. Mapping không đồng nghĩa một cặp key “vô hại”

Ví dụ một file override chỉ thay `build.context` hoặc `networks.backend.external` có thể làm thay đổi nơi build image hoặc network được tham chiếu. Khi mapping có những khóa “liên quan nhau” về mặt nghiệp vụ, ghép tự động có thể tạo ra tổ hợp **hợp lệ về YAML nhưng sai mục đích**.

Vì vậy, luôn kiểm tra **mô hình cuối cùng** bằng `docker compose config` và thiết kế các overlay nhỏ, dễ kiểm soát.

## 5. Quy tắc 3: sequence thường được ghép nối

**Sequence** là danh sách các phần tử. Khác scalar, quy tắc chung là **giữ phần tử của base và thêm phần tử của override**.

Ví dụ ý tưởng về danh sách DNS:

```yaml
# compose.yaml
services:
  api:
    image: alpine:3.20
    dns:
      - 1.1.1.1
```

```yaml
# compose.dev.yaml
services:
  api:
    dns:
      - 8.8.8.8
```

Kết quả danh sách có thể gồm **cả hai** địa chỉ, theo thứ tự các file. Các DNS ở đây **chỉ là giá trị minh họa**, không phải khuyến nghị thay DNS của ứng dụng. Việc thay DNS Docker có thể gây lỗi phân giải service name hoặc phụ thuộc môi trường; không thêm `dns:` khi không cần.

Một cách suy luận đơn giản:

```text
Base sequence     = [A, B]
Override sequence = [C]
Kết quả thông thường = [A, B, C]
```

### 5.1. Sequence không tự xóa phần tử base

Giả sử bạn dùng `ports`:

```yaml
# Base
services:
  web:
    ports:
      - "127.0.0.1:8080:80"
```

```yaml
# Override
services:
  web:
    ports:
      - "127.0.0.1:8081:80"
```

Đừng suy luận kết quả chỉ có `8081:80`. Hai mapping **không cùng khóa duy nhất** vì `published port` khác nhau, nên cả `8080` và `8081` có thể tồn tại.

**Hệ quả bảo mật:** nếu base publish `"8080:80"` lên nhiều interface và override thêm `"127.0.0.1:8081:80"`, điều đó **không tự đóng** cổng 8080 cũ. Muốn thay hẳn chính sách publish, cần dùng cơ chế override/reset thích hợp hoặc sửa thiết kế base.

### 5.2. Danh sách không giống nhau ở mọi thuộc tính

Compose Specification có **ngoại lệ** cho danh sách mang ngữ nghĩa đặc biệt. Đặc biệt:

- `command`, `entrypoint`, `healthcheck.test` → **thay thế** thay vì ghép nối.
- `ports`, `volumes`, `secrets`, `configs` → ghép dựa trên **khóa duy nhất** của từng entry.
- Một số thuộc tính có thể viết dạng sequence trong YAML nhưng được chuẩn hóa thành mapping, như `environment` và `labels`.

Vì thế không được viết một quy tắc “mọi mảng nối thêm” rồi áp dụng máy móc cho toàn Compose.

## 6. Ngoại lệ 1: command, entrypoint và healthcheck.test được thay thế

Đây là bẫy dễ thấy nhất vì cả ba thường được viết bằng YAML list.

**Base:**

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "echo base; sleep 3600"]
```

**Override:**

```yaml
services:
  worker:
    command: ["sh", "-c", "echo dev; sleep 3600"]
```

Sau merge, worker chạy **lệnh của override**:

```yaml
command: ["sh", "-c", "echo dev; sleep 3600"]
```

Không có chuyện Compose nối thành một danh sách 6 phần tử kiểu:

```text
["sh", "-c", "echo base; sleep 3600", "sh", "-c", "echo dev; sleep 3600"]
```

Nếu ghép như vậy, chương trình sẽ nhận đối số sai và nhiều service không thể khởi động.

### 6.1. entrypoint cũng thay hẳn

```yaml
# Base
services:
  job:
    image: alpine:3.20
    entrypoint: ["sh", "-c"]
```

```yaml
# Override
services:
  job:
    entrypoint: ["/bin/sh", "-c"]
```

Giá trị `entrypoint` của file sau **thay** giá trị trước. Nhưng nhớ rằng `entrypoint` và `command` **phối hợp** để tạo lệnh chạy container: ghi đè một trường có thể ảnh hưởng ngữ nghĩa trường còn lại. Nếu sửa entrypoint, kiểm tra toàn bộ kết quả và hành vi startup; không chỉ nhìn một dòng YAML.

### 6.2. healthcheck.test đặc biệt dù là list

```yaml
# Base
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "import sys; sys.exit(0)"]
      interval: 10s
      timeout: 3s
```

```yaml
# Override
services:
  api:
    healthcheck:
      test: ["CMD-SHELL", "python -c 'import sys; sys.exit(0)'"]
      interval: 5s
```

Kết quả logic:

```yaml
healthcheck:
  test: ["CMD-SHELL", "python -c 'import sys; sys.exit(0)'"]
  interval: 5s
  timeout: 3s
```

Mapping `healthcheck` được ghép theo khóa, nhưng **giá trị của `test` được thay nguyên**, dù nó là list. Đây cũng là lý do bạn không nên phán đoán quy tắc merge chỉ dựa vào dấu `-` trong YAML.

**Quan trọng:** healthcheck `import sys; sys.exit(0)` chỉ minh họa merge, **không đo sức khỏe thật**. Trong lab runnable, ta dùng phép thử HTTP.

## 7. Ngoại lệ 2: ports, volumes, secrets, configs có khóa duy nhất

Một số sequence của service là **tài nguyên** có khóa để nhận diện phần tử tương đương giữa các file.

| Trường ở cấp service | Khóa phân biệt phần tử | Hệ quả |
| --- | --- | --- |
| `ports` | Tổ hợp `ip`, `target`, `published`, `protocol` | Khác published port thì hai mapping có thể cùng tồn tại |
| `volumes` | `target` — đường dẫn mount **trong container** | Hai mount cùng target được ghép/ghi đè theo target, không cùng xuất hiện độc lập ở đích đó |
| `secrets` | `target` | Cùng target được xem là cùng vị trí cấp secret trong container |
| `configs` | `target` | Cùng target được nhận diện theo vị trí cấp config |

Compose xử lý các entry có **khóa khác nhau** như phần tử khác nhau; khi **cùng khóa**, thông tin được ghép/ưu tiên theo ngữ nghĩa tài nguyên, không đơn giản append hai bản sao.

### 7.1. ports: target giống nhau chưa đủ để thay thế

```yaml
# Base
services:
  web:
    ports:
      - "127.0.0.1:8080:80"
```

```yaml
# Override
services:
  web:
    ports:
      - "127.0.0.1:8081:80"
```

Kết quả có thể gồm cả hai cổng:

```text
127.0.0.1:8080 -> container:80/tcp
127.0.0.1:8081 -> container:80/tcp
```

Địa chỉ IP host và container target như nhau nhưng **published port khác** nên đây là **hai entry khác khóa**. Nếu hai entry trùng đầy đủ khóa định danh, chúng không được coi như hai cổng độc lập cần publish lặp lại.

**Rủi ro:** chỉ thêm cổng loopback mới không chắc đã loại bỏ cổng public cũ. Hãy rà soát **mọi** mapping port ở mô hình cuối cùng trước khi `up`.

### 7.2. volumes: target là khóa duy nhất

```yaml
# Base
services:
  db:
    volumes:
      - dbdata:/var/lib/postgresql/data

volumes:
  dbdata:
```

```yaml
# Override (chỉ là ví dụ quy tắc merge; KHÔNG áp dụng tùy tiện lên dữ liệu thật)
services:
  db:
    volumes:
      - ./local-db:/var/lib/postgresql/data
```

Ở đây, cả hai entry có **target** là `/var/lib/postgresql/data`. Mô hình cuối không thể gắn đồng thời hai nguồn khác nhau vào **cùng một mount target** như hai mount độc lập theo ý định người viết; entry về target đó được xử lý theo quy tắc khóa duy nhất, khiến nguồn volume ở base có thể bị thay bằng bind mount ở dev.

**Cảnh báo dữ liệu:** nếu DB đã có dữ liệu trong named volume `dbdata` nhưng overlay chuyển sang thư mục host `./local-db`, DB có thể khởi tạo dữ liệu mới và trông như “mất dữ liệu”. Volume cũ có thể vẫn còn trên Docker host, nhưng **container đã gắn một nguồn khác**. Không dùng `down -v` để “chữa nhanh”.

### 7.3. secrets và configs cũng có target

Ví dụ **chỉ để giải thích**:

```yaml
# Base
services:
  api:
    secrets:
      - source: api_key_v1
        target: api_key
```

```yaml
# Override
services:
  api:
    secrets:
      - source: api_key_v2
        target: api_key
```

Hai entry cùng `target: api_key` nên Compose nhận diện **cùng đích cấp file** và dùng quy tắc merge của unique resource. Khai báo này **chưa phải file runnable độc lập**: cần các secret nguồn có thật ở top-level và hệ thống cấp phát/thu hồi phù hợp. Thay source secret **không tự thu hồi** credential cũ tại API provider hoặc database.

Tương tự, `configs` nhận diện entry theo `target`. Nếu mục tiêu của bạn là xóa hoặc thay hoàn toàn danh sách secrets/configs, cần kiểm tra rõ merge và dùng cấu trúc hoặc cơ chế override phù hợp, không chỉ nghĩ “file sau xuất hiện thì file trước biến mất”.

### 7.4. Đừng nhầm top-level volumes với service.volumes

```yaml
volumes:
  pgdata:
    driver: local
```

Đây là **mapping ở cấp cao nhất**, mô tả tài nguyên `pgdata`. Ngược lại:

```yaml
services:
  db:
    volumes:
      - pgdata:/var/lib/postgresql/data
```

là **sequence các mount của service**, có khóa riêng theo `target`. Cùng tên `volumes` nhưng **vị trí trong YAML khác**, nên không được suy ra cùng quy tắc merge.

## 8. Lab runnable: ghép mapping, scalar, ports và command

Ta sẽ dựng một HTTP server Python và một worker Alpine bằng **hai file Compose**. Ví dụ cố ý chọn những trường có quy tắc merge khác nhau để bạn có thể xác minh qua `docker compose config` và hành vi thực tế.

Các mục tiêu quan sát:

- `environment` và `labels` là mapping: khóa trùng được cập nhật, khóa khác được giữ.
- `working_dir` là scalar: dev ghi đè base.
- `command` là danh sách đặc biệt: dev **thay hẳn** base.
- `ports` có hai entry khác published port: cả 8080 và 8081 cùng trỏ vào cổng container 8000.
- `healthcheck.test` được thay hẳn từ CMD sang CMD-SHELL, trong khi `timeout` và `retries` của base vẫn được giữ nếu dev không khai lại.
- Named volume `webdata` vẫn được khai và gắn theo cấu hình base.

### 8.1. Tạo thư mục và file base

Tạo cấu trúc:

```text
compose-merge-lab/
├── compose.yaml
└── compose.dev.yaml
```

Nội dung **`compose.yaml`**:

```yaml
name: compose-merge-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-u", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    labels:
      com.example.owner: training
      com.example.tier: frontend
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - webdata:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WORKER_MODE: base
      LOG_LEVEL: info
    depends_on:
      web:
        condition: service_healthy

volumes:
  webdata:
```

**Tệp base có thể chạy riêng:** Python cung cấp `http.server` và `urllib.request` trong standard library; Alpine có `/bin/sh` và `sleep`. Named volume `webdata` gắn vào `/srv` để có nơi đặt nội dung demo bền qua recreate, không phải nơi chứa dữ liệu nhạy cảm.

### 8.2. Tạo file override môi trường dev

Nội dung **`compose.dev.yaml`**:

```yaml
services:
  web:
    working_dir: /srv
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /srv
    environment:
      APP_MODE: dev
      TRACE_HTTP: "false"
    labels:
      com.example.owner: developer
      com.example.stage: development
    ports:
      - "127.0.0.1:8081:8000"
    healthcheck:
      test:
        - CMD-SHELL
        - >-
          python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/", timeout=2)' || exit 1
      interval: 5s

  worker:
    command: ["sh", "-c", "echo worker-dev; while true; do sleep 3600; done"]
    environment:
      WORKER_MODE: dev
```

Lưu ý:

- File dev **không lặp** `image`, `volumes`, `depends_on` hoặc định nghĩa top-level `webdata`. Những phần này được giữ từ base.
- `APP_MODE` và `WORKER_MODE` là **giá trị không nhạy cảm** để minh họa merge; không cần file `.env`.
- `command` của `web` được thay bằng một danh sách hoàn chỉnh có `--directory /srv`. Nếu Compose nối mảng đối số thay vì thay, server có nguy cơ nhận argument sai.
- `healthcheck.test` chuyển từ CMD sang CMD-SHELL; `interval` giảm còn 5 giây, còn `timeout: 3s` và `retries: 3` vẫn được giữ theo mapping.
- `ports` **không phải** “dev thay 8080 bằng 8081”. Cả hai cổng host được publish trong mô hình cuối.

### 8.3. Xem cấu hình sau merge trước khi chạy

Đứng trong thư mục `compose-merge-lab`:

```bash
docker compose version
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config
```

Ở môi trường demo không có secret, bạn có thể xem toàn bộ `config`. Với hệ thống thật, **không in full config vào CI log công khai** khi có biến môi trường nhạy cảm: `docker compose config` có thể in **giá trị đã nội suy**.

Hãy tìm những kết quả sau trong output đã chuẩn hóa:

| Trường | Kết quả cần thấy | Quy tắc được kiểm chứng |
| --- | --- | --- |
| `web.image` | `python:3.12-alpine` | Base giữ nguyên khi dev không khai |
| `web.working_dir` | `/srv` | Scalar của file sau được ưu tiên (ở ví dụ này cùng giá trị) |
| `web.environment.APP_MODE` | `dev` | Key mapping trùng được thay |
| `web.environment.LOG_LEVEL` | `info` | Key chỉ có ở base được giữ |
| `web.environment.TRACE_HTTP` | `"false"` | Key chỉ có ở dev được thêm |
| `web.labels.com.example.owner` | `developer` | Mapping key trùng được thay |
| `web.labels.com.example.tier` | `frontend` | Mapping key base được giữ |
| `web.labels.com.example.stage` | `development` | Mapping key dev được thêm |
| `web.command` | Chỉ danh sách từ dev có `--directory /srv` | Sequence `command` **thay thế**, không nối |
| `web.ports` | Host `8080` **và** `8081`, đều tới target `8000` | Hai port entries khác published key |
| `web.healthcheck.test` | Bắt đầu bằng `CMD-SHELL` | Sequence test đặc biệt được thay |
| `web.healthcheck.interval` | `5s` | Scalar trong mapping thay |
| `web.healthcheck.timeout` | `3s` | Key còn lại từ base |
| `worker.environment.LOG_LEVEL` | `info` | Mapping key base được giữ |
| `worker.environment.WORKER_MODE` | `dev` | Mapping key dev thay base |
| `web.volumes` | Mount `webdata:/srv` | Sequence base vẫn được giữ vì dev không khai |

**Lưu ý:** `docker compose config` có thể chuẩn hóa cú pháp `ports` thành dạng `target/published/host_ip/protocol` và chuyển danh sách env thành mapping; cách trình bày phụ thuộc phiên bản Compose. So sánh **ý nghĩa các trường**, không chỉ định dạng whitespace của output.

### 8.4. Chạy stack và quan sát hai cổng publish

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml port web 8000
```

Vì `web` có hai mapping tới cùng target `8000`, lệnh `docker compose port web 8000` có thể không đủ để hiển thị **tất cả mapping** trong mọi phiên bản. Hãy dùng `docker compose ... ps` và đối chiếu cả hai mapping trong `config`; đừng kết luận cổng còn lại không tồn tại chỉ từ một giá trị trả về.

Kiểm tra từ máy host:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8081/
```

Với PowerShell mà `curl` là alias, dùng `curl.exe -fsS ...`. Hai URL đều tới **cùng service `web` trong container**, nên thường trả cùng trang directory listing mặc định của Python HTTP server.

Nếu `8080` hoặc `8081` bị chiếm, Docker có thể báo lỗi bind. Thay **published host port** trong file thực hành, chạy lại `config` và `up -d`; đừng thay bừa cổng nội bộ `8000` vì server và healthcheck đang dùng cổng đó.

### 8.5. Tạo một file demo trong named volume

Dùng lệnh sau với dữ liệu **không nhạy cảm**:

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec web sh -c 'printf "merge-ok\n" > /srv/result.txt'
```

Vì `/srv` là named volume `webdata`, Python HTTP server sẽ phục vụ file này. Truy cập:

```bash
curl -fsS http://127.0.0.1:8080/result.txt
curl -fsS http://127.0.0.1:8081/result.txt
```

Kết quả mong đợi ở cả hai cổng:

```text
merge-ok
```

Đây là minh chứng rằng **cả hai port entries sau merge cùng dẫn đến một service**, trong khi mount `webdata:/srv` từ base vẫn tồn tại.

### 8.6. Đổi thứ tự file để chứng minh mức ưu tiên

Chỉ **xem cấu hình**, chưa cần chạy lại:

```bash
docker compose -f compose.dev.yaml -f compose.yaml config --quiet
docker compose -f compose.dev.yaml -f compose.yaml config
```

Khi file base được áp dụng **sau**, các scalar và mapping key trùng như `APP_MODE`, `WORKER_MODE`, `com.example.owner` và `healthcheck.test` có thể trở lại giá trị từ base. Tuy nhiên, hai port entries có published port khác nhau **vẫn có thể cùng tồn tại** theo quy tắc unique-resource; không xem đảo thứ tự là cách đáng tin để loại bỏ một cổng.

Đừng chạy `up -d` với thứ tự đảo trên một project đang dùng thật chỉ để “thử”, vì nó có thể recreate container với cấu hình khác. Lệnh `config` là bước quan sát phù hợp trước.

### 8.7. Dọn tài nguyên đúng cách

Dùng lại **đúng tổ hợp file** đã chạy:

```bash
docker compose -f compose.yaml -f compose.dev.yaml down
```

Named volume `webdata` thường còn tồn tại sau `down`. **Không dùng `down -v` chỉ để kết thúc lab nếu còn dữ liệu cần giữ**; cờ `-v` có thể xóa named volume thuộc project.

## 9. Muốn thay hẳn một sequence: reset và override

Có trường hợp bạn **không muốn append**, chẳng hạn cần **xóa toàn bộ published ports** từ base trong file CI, hoặc thay cả danh sách cổng để không mở thêm endpoint ngoài ý muốn.

### 9.1. !reset — trả thuộc tính về giá trị mặc định/rỗng

Ví dụ file base:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

File override:

```yaml
services:
  web:
    ports: !reset []
```

Trong phiên bản Compose hỗ trợ tag này, `!reset` yêu cầu đưa thuộc tính về **giá trị mặc định hoặc rỗng** thay vì ghép nối theo quy tắc thường. Ở đây, mục tiêu là **không publish cổng** cho `web` từ mô hình sau merge.

**Lưu ý:** `!reset` là tag đặc biệt của Compose, không phải cú pháp YAML phổ thông mà mọi parser đều hiểu. Kiểm tra phiên bản plugin của bạn trước khi đưa vào CI; đừng mặc định một công cụ YAML bất kỳ sẽ đọc được.

### 9.2. !override — thay nguyên thuộc tính

Nếu muốn thay **toàn bộ** danh sách cổng bằng một danh sách mới, Compose hỗ trợ `!override` trong các phiên bản phù hợp (**Docker Compose 2.24.4 trở lên**):

```yaml
services:
  web:
    ports: !override
      - "127.0.0.1:8081:80"
```

Mục đích: cổng `8080` từ base không còn, chỉ giữ mapping `8081` từ overlay. Không áp dụng quy tắc append/unique resource thông thường cho thuộc tính được đánh dấu.

Nếu hệ thống đang dùng Compose cũ không hỗ trợ, **đừng áp dụng tag rồi giả định nó hoạt động**. Có thể thiết kế lại cấu hình: đặt phần publish chỉ trong file dành cho từng môi trường, còn base không khai `ports`, hoặc nâng cấp plugin Compose theo quy trình được cho phép.

### 9.3. Quy tắc lựa chọn

| Mục tiêu | Cách thường dùng |
| --- | --- |
| Chỉ thay một scalar | Khai lại trường trong file sau |
| Bổ sung/chỉnh vài key mapping | Khai lại các key cụ thể |
| Thêm phần tử cho sequence bình thường | Khai sequence ở file sau |
| Thêm một host port nữa | Khai `ports` ở file sau, rồi **xem cả port cũ** |
| Xóa toàn bộ `ports` | `ports: !reset []` nếu được hỗ trợ |
| Thay toàn bộ `ports` | `ports: !override [...]` ở phiên bản hỗ trợ |
| Muốn file base không publish cổng | Thiết kế base không chứa `ports`, đưa publish vào overlay theo môi trường |
| Muốn đổi mount ở cùng `target` | Hiểu unique key theo target, kiểm tra datasource và dữ liệu |

**Khuyến nghị:** khi chính sách bảo mật đòi hỏi một số cổng **không bao giờ** mở ở CI/production, thiết kế base **không publish cổng** rồi thêm có chủ đích trong overlay dev thường đơn giản, dễ audit và ít phụ thuộc tag override hơn.

## 10. Hai điều dễ nhầm: nội suy từng file và đường dẫn tương đối

Các quy tắc merge ở trên diễn ra trong một pipeline mà dữ liệu đã được Compose xử lý. Còn hai yếu tố có thể làm kết quả khác dự kiến.

### 10.1. Interpolation diễn ra với từng file trước khi merge

Ví dụ:

```yaml
# compose.yaml
services:
  api:
    image: alpine:3.20
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

```yaml
# compose.dev.yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
```

Compose xử lý nội suy ở **từng file**, rồi mới ghép mô hình. Ở cấu hình này, dev ghi đè key `LOG_LEVEL` thành `debug`. Nhưng đừng suy rằng biến `LOG_LEVEL` ở file override là một “biến cục bộ” mà file base sẽ tham chiếu khi nội suy: các file không truyền giá trị YAML cho nhau như một ngôn ngữ lập trình.

Nguồn nội suy như shell environment, `.env` hoặc `--env-file` phục vụ lúc **Compose đọc mô hình**, không tự đồng nhất với `environment:` của container. Với credential thật, `docker compose config` có thể in **giá trị sau nội suy**; ưu tiên `config --quiet` và cơ chế Compose secrets/secret manager phù hợp.

### 10.2. Relative path thường theo file base đầu tiên

Khi dùng nhiều file bằng `-f`, các đường dẫn tương đối trong cấu hình được xử lý trong ngữ cảnh **base Compose file đầu tiên được chỉ định**, vì file override có thể chỉ là fragment chứ không phải mô hình độc lập.

Ví dụ cấu trúc:

```text
project/
├── compose.yaml
├── app/
└── overlays/
    └── dev.yaml
```

Gọi:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Nếu `overlays/dev.yaml` khai `build.context: ./app` hoặc bind `./app:/app`, đừng tự động hiểu `./app` là thư mục `overlays/app`. Với cơ chế nhiều file `-f` chuẩn, đường dẫn tương đối thường được tính theo **thư mục file base đầu tiên** `project/` (trừ khi có các cơ chế và tùy chọn đặt project directory khác).

**Thực hành tốt:** thống nhất quy ước vị trí base và luôn chạy `docker compose ... config` để phát hiện đường dẫn build/mount sai; với CI nên xác nhận file source thực sự tồn tại trước khi `up`. Đặc biệt, bind mount có thể vô tình tạo thư mục rỗng khi đường dẫn thiếu, khiến người vận hành nhầm dữ liệu bị mất.

## 11. Compose merge không giống YAML anchor, extends hay include

Có nhiều kỹ thuật tái sử dụng cấu hình, nhưng **khác cấp độ**:

| Cơ chế | Phạm vi và mục đích | Điểm phân biệt |
| --- | --- | --- |
| `-f base -f override` | Ghép **nhiều mô hình Compose** thành một, theo thứ tự | Áp dụng quy tắc merge mapping/scalar/sequence của Compose |
| YAML anchor `&name` và alias `*name` | Tái sử dụng node **trong cùng một YAML document/file** | Parser YAML xử lý trước, không thể tham chiếu anchor của file khác |
| YAML merge key `<<: *common` | Ghép **mapping YAML** trong một document khi parser hỗ trợ | Không có cùng quy tắc sequence/unique resource của Compose |
| Extension field `x-...` | Chứa mảnh cấu hình tái sử dụng, thường kết hợp YAML anchors | Không tự sinh service; cần tham chiếu đúng cách |
| `extends` | Cho một service kế thừa cấu hình service khác theo cơ chế Compose | Có điều kiện và quy tắc riêng, không chỉ tương đương thêm một file `-f` |
| `include` | Ghép/tổ chức các mô hình phụ thuộc cơ chế include của Compose | Có ngữ nghĩa đường dẫn/phạm vi/va chạm riêng, không phải overlay theo thứ tự như `-f` |

Ví dụ YAML anchor trong **cùng một file**:

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  REGION: local

services:
  api:
    image: alpine:3.20
    environment:
      <<: *common-env
      APP_MODE: api

  worker:
    image: alpine:3.20
    environment:
      <<: *common-env
      APP_MODE: worker
```

Ở đây `<<: *common-env` là **YAML mapping merge**, giúp tái sử dụng hai khóa môi trường trong **một document**. Nó không thay cho quy tắc merge của Compose khi bạn truyền nhiều `-f`. Đừng cố định nghĩa anchor ở `compose.yaml` rồi tham chiếu nó trong `compose.dev.yaml`: hai file được parser đọc riêng nên alias chéo file sẽ không được giải quyết như mong muốn.

Khi cần cấu trúc lớn với `extends` hoặc `include`, đọc riêng tài liệu chính thức và kiểm tra phiên bản Compose. Bài này tập trung vào **merge giữa các file được chọn qua `-f`**, không giả định tất cả kỹ thuật reuse có cùng kết quả.

## 12. Thói quen kiểm tra trước khi up hoặc deploy

Một quy trình an toàn cho project nhiều file:

1. **Chốt thứ tự file:** base trước, overlay môi trường sau. Ghi lệnh chính thức trong README hoặc script CI đã được quản lý.
2. **Kiểm tra cú pháp:** chạy `docker compose -f compose.yaml -f compose.dev.yaml config --quiet`.
3. **Kiểm tra mô hình cuối:** trong môi trường không có secrets thật, xem `config`; đặc biệt `ports`, `volumes`, `environment`, `command`, `healthcheck`, `networks` và `secrets`.
4. **Xác định khác biệt có chủ đích:** scalar nào được thay, mapping key nào giữ, sequence nào thêm hoặc bị override.
5. **Kiểm tra đường dẫn:** build context, bind source, env file và secret file có trỏ về đúng vị trí trên host?
6. **Kiểm tra cổng và network:** đã vô tình giữ cổng public cũ không; service có đang cùng network cần thiết?
7. **Kiểm tra dữ liệu:** service DB có còn gắn đúng named volume/target không? Không dùng `down -v` để “làm sạch” lỗi merge.
8. **Kiểm tra healthcheck:** test mới có thay hẳn test cũ không, tool có tồn tại trong image và có dùng cổng nội bộ?
9. **Chạy `up -d` có kiểm soát:** đọc trạng thái bằng `ps`, log ứng dụng và test tích hợp, không chỉ tin rằng config hợp lệ.
10. **Ghi lại phiên bản công cụ:** đặc biệt nếu dùng `!reset`, `!override`, `include` hoặc tính năng Compose mới.

**Lưu ý bảo mật:** đừng dán credential vào Compose override, file `.env` được commit, log CI hay `docker compose config --environment`. Nếu chỉ cần kiểm tra cấu trúc, dùng `config --quiet`; nếu cần xem đầy đủ, sử dụng dữ liệu giả hoặc kênh vận hành có kiểm soát.

## 13. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| File dev thêm port 8081 nhưng host vẫn mở 8080 | `ports` là unique-resource sequence; entry khác khóa cùng tồn tại | Xem toàn bộ `ports` trong `config`, dùng `!reset/!override` hoặc thiết kế base không publish |
| `command` trong dev khiến app mất cờ từ base | `command` được **thay nguyên**, không nối | Viết đầy đủ command mong muốn trong overlay |
| `healthcheck.test` bất ngờ chuyển từ CMD sang CMD-SHELL | Sequence test là ngoại lệ replace | Kiểm tra toàn bộ test sau merge và shell trong image |
| `LOG_LEVEL` vẫn giữ từ base dù dev khai `environment` | Mapping merge giữ key không bị ghi đè | Khai cụ thể `LOG_LEVEL` trong dev nếu muốn thay |
| `labels` có key stage cũ | Mapping không tự xóa khóa đã có | Dùng cơ chế reset/thay phù hợp hoặc thiết kế labels môi trường riêng |
| Database trông như mất dữ liệu sau dev overlay | Mount tại cùng target đổi nguồn named volume sang bind | Kiểm tra `services.db.volumes` sau merge và Docker mounts; không xóa volume cũ |
| File override ở thư mục con không tìm đúng source | Relative path được giải theo base file đầu | Kiểm tra đường dẫn từ thư mục base/project directory |
| Biến nội suy không lấy từ `environment` trong YAML | Interpolation xảy ra trước merge và trước khi container chạy | Dùng đúng shell/.env/--env-file cho Compose, tách env runtime |
| `!override` báo tag không hỗ trợ | Compose plugin quá cũ hoặc tool parser không hiểu tag | Kiểm tra phiên bản, nâng cấp có kiểm soát hoặc thiết kế lại overlays |
| YAML alias báo undefined | Dùng anchor từ file khác hoặc không cùng document | Đưa anchor và alias vào cùng file/document |
| Dùng thứ tự `-f` khác nhau ở máy dev và CI | Các scalar/mapping key được ưu tiên theo thứ tự file | Chuẩn hóa script/lệnh, kiểm tra output config trên CI |
| Container báo port already allocated | Sau merge vẫn tồn tại host port xung đột | Xem tất cả mapping cổng từ cả file, đổi/cắt bỏ entry không cần |
| `docker compose config` hợp lệ nhưng API không chạy | Merge chỉ kiểm tra cấu trúc, không chứng minh ứng dụng healthy | Kiểm tra image, logs, healthcheck, DNS, volume và credential |
| Thay file Compose nhưng chỉ `restart` | Restart không áp dụng định nghĩa container mới | Chạy `docker compose -f ... up -d SERVICE` để đối chiếu lại |
| Không thấy khác biệt vì `compose.override.yaml` được tự tải | Compose có cơ chế file override mặc định khi không chỉ định `-f` | Xác nhận chính xác danh sách file đang được sử dụng |

### 13.1. Công thức chẩn đoán tối thiểu

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30 web
```

Chỉ chạy full `config` trên dữ liệu đã được rà soát vì nó có thể làm lộ biến môi trường sau nội suy. `config --quiet` giúp kiểm tra mô hình nhưng không bảo đảm mọi output lỗi hoặc log khác không có secret.

## 14. Bài tập tự kiểm tra

**Câu 1.** Base khai `image: alpine:3.20` và `restart: "no"`; overlay chỉ khai `restart: on-failure`. Những trường nào còn sau merge?

**Đáp án:** Giữ `image: alpine:3.20` từ base; `restart` lấy `on-failure` từ overlay. Scalar bị thay khi cùng khóa, không xóa key vắng mặt ở file sau.

**Câu 2.** Base có `environment: {APP_ENV: base, LOG_LEVEL: info}`; dev có `environment: {APP_ENV: dev, DEBUG: "true"}`. Kết quả?

**Đáp án:** `APP_ENV=dev`, `LOG_LEVEL=info`, `DEBUG=true` (chuỗi). Mapping ghép theo khóa.

**Câu 3.** Base có `ports: ["127.0.0.1:8080:80"]`; dev có `ports: ["127.0.0.1:8081:80"]`. Chỉ còn cổng 8081 không?

**Đáp án:** Không. Hai entry khác `published` nên thường **cả 8080 và 8081** còn trong mô hình cuối. Cần reset/override hoặc thiết kế lại nếu chỉ muốn một cổng.

**Câu 4.** Vì sao `command: ["python", "app.py"]` không nối thêm vào `command: ["python", "-u", "app.py"]` ở base?

**Đáp án:** `command` là ngoại lệ: file sau **thay nguyên** giá trị, dù biểu diễn bằng YAML sequence.

**Câu 5.** Base có `healthcheck: {interval: 10s, timeout: 3s, test: ["CMD", ...]}`. Dev chỉ khai `healthcheck.interval: 5s`. Các trường khác ra sao?

**Đáp án:** `interval` thành `5s`; `timeout` và `test` vẫn lấy từ base, vì mapping ghép theo khóa và dev không thay chúng.

**Câu 6.** Nếu dev khai `healthcheck.test` là một CMD-SHELL list, có append vào list test CMD cũ không?

**Đáp án:** Không. `healthcheck.test` là sequence ngoại lệ **thay thế**, không nối.

**Câu 7.** Base gắn `pgdata:/var/lib/postgresql/data`, dev gắn `./temp-db:/var/lib/postgresql/data`. Vì sao nguy hiểm?

**Đáp án:** `services.db.volumes` nhận diện entry theo **target**; overlay có thể thay source tại cùng mount target, khiến DB dùng dữ liệu thư mục khác. Named volume cũ có thể vẫn tồn tại; không dùng `down -v` để xử lý vội.

**Câu 8.** `!reset []` và `!override [...]` khác nhau thế nào khi áp dụng cho `ports`?

**Đáp án:** `!reset []` yêu cầu bỏ giá trị cổng đã thừa hưởng về rỗng; `!override` thay toàn bộ danh sách bằng danh sách mới. `!override` cần Compose plugin hỗ trợ (2.24.4+).

**Câu 9.** File dev nằm ở `overlays/dev.yaml`, base ở `compose.yaml`. Đường dẫn tương đối `./app` trong dev thường giải theo thư mục nào khi ghép `-f`?

**Đáp án:** Theo thư mục base Compose file đầu tiên trong kiểu ghép nhiều `-f` thông thường, không mặc định theo thư mục chứa riêng file dev.

**Câu 10.** Có thể đặt `&common` trong base rồi dùng `*common` tại dev file khác không?

**Đáp án:** Không theo cách YAML anchors thông thường: mỗi YAML document/file được xử lý riêng, alias không tham chiếu qua file.

**Câu 11.** Vì sao không nên dùng full `docker compose config` trên CI có secrets thật?

**Đáp án:** Giá trị nội suy trong `environment` và cấu hình có thể được render nguyên văn. Cần kênh kiểm tra có kiểm soát; `config --quiet` giảm output khi kiểm tra cú pháp nhưng không tự bảo vệ mọi đường rò rỉ.

**Câu 12.** Khi đảo thứ tự `-f dev -f base`, liệu luôn xóa được những cổng chỉ khai ở dev không?

**Đáp án:** Không. Thứ tự chủ yếu quyết định ưu tiên scalar/mapping key, nhưng các `ports` khác khóa vẫn có thể cùng tồn tại. Cần xem mô hình cuối hoặc reset/override có chủ đích.

## 15. Ghi nhớ

- **Thứ tự `-f` quan trọng:** file sau được ghép lên file trước, nhưng không có nghĩa mọi thuộc tính từ base bị xóa.
- **Scalar:** giá trị sau **thay** giá trị trước tại cùng khóa.
- **Mapping:** ghép theo key; key trùng lấy giá trị sau, key không trùng **được giữ**.
- **Sequence:** thường **nối thêm**, nhưng không áp dụng máy móc cho mọi thuộc tính.
- **Ngoại lệ thay thế:** `command`, `entrypoint` và `healthcheck.test` không ghép nối như danh sách thông thường.
- **Tài nguyên có khóa duy nhất:** `ports` dựa trên ip/target/published/protocol; `volumes`, `secrets`, `configs` dựa trên target.
- **Đừng nhầm các vị trí YAML:** `volumes:` ở top-level là mapping; `services.db.volumes:` là danh sách mounts có quy tắc riêng.
- **Muốn loại bỏ phần tử thừa hưởng:** dùng `!reset`/`!override` nếu phù hợp và plugin hỗ trợ, hoặc thiết kế lại base để không mở cổng/ghi đè dữ liệu ngoài ý muốn.
- **Compose interpolation diễn ra từng file trước merge**, và relative paths với nhiều `-f` thường theo base file đầu tiên.
- **Luôn xác minh bằng `docker compose config`**, kết hợp test runtime, healthcheck, network và dữ liệu bền vững; không in secret thật vào log.

### Tài liệu Docker chính thức

- [Docker Docs — Compose: Merge](https://docs.docker.com/reference/compose-file/merge/)
- [Docker Docs — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Compose Specification: Services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Fragments with YAML anchors](https://docs.docker.com/reference/compose-file/fragments/)
- [Docker Docs — Include](https://docs.docker.com/reference/compose-file/include/)

Nắm rõ **giá trị nào bị thay, mapping nào được giữ khóa và danh sách nào cộng dồn**, bạn sẽ có thể mở rộng Compose cho nhiều môi trường mà không vô tình publish thêm cổng, thay nhầm đường dẫn dữ liệu hoặc làm mất lệnh khởi động. Một thay đổi nhỏ trong file override chỉ an toàn khi bạn đã kiểm tra **mô hình cuối cùng**, chứ không chỉ đọc riêng file override.
