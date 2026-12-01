# Chẩn đoán lỗi YAML, nội suy biến và đường dẫn tệp

## 1. Vì sao Compose báo lỗi dù từng dòng YAML trông có vẻ đúng?

Một nhóm khai báo ứng dụng nhiều container bằng Docker Compose: API, PostgreSQL, Redis, network, volume, healthcheck và secrets. Trên laptop của developer, lệnh `docker compose up -d` chạy được; ở CI, Compose lại báo `invalid interpolation format`, `required variable is missing`, `services must be a mapping`, hoặc Docker Engine từ chối mount một đường dẫn không tồn tại.

Những thông báo đó có thể thuộc **những tầng xử lý khác nhau**. Nếu lập trình viên sửa theo cảm tính — đổi dấu nháy, thêm `./`, xóa `env_file`, chạy `down --volumes` — một lỗi đơn giản có thể trở thành sự cố dữ liệu hoặc làm lộ cấu hình.

Ví dụ:

```yaml
services:
  api:
    image: nginx:stable-alpine
    environment:
      API_MODE: "${API_MODE:-dev}"
    volumes:
      - ./config/app.conf:/etc/app/app.conf:ro
```

Đoạn trên có thể **hợp lệ về cú pháp YAML** nhưng vẫn gây vấn đề:

- `API_MODE` đang lấy từ shell, `.env` hay `--env-file` nào? Giá trị mặc định `dev` có được dùng không?
- `./config/app.conf` được giải quyết theo thư mục nào, nhất là khi file Compose override ở thư mục khác?
- Host source có tồn tại và **là file**, hay bị tạo nhầm thành thư mục?
- Container đang chạy có thực sự dùng model mới, hay là container cũ chưa được recreate?
- Nếu volume khác vẫn được giữ, có dữ liệu đã tồn tại cần bảo vệ không?

Đó là lý do bài **“Chẩn đoán lỗi YAML, nội suy biến và đường dẫn tệp”**, thuộc chương **Quan sát và chẩn đoán** của module **DEVOPS_DOCKER_COMPOSE**, không chỉ trình bày vài lỗi thụt lề. Trọng tâm là một **quy trình tìm nguyên nhân có bằng chứng**, dùng đúng lệnh Compose để phân biệt lỗi **parse**, **interpolation**, **merge**, **path resolution** và **runtime**.

Trong phạm vi module, Docker Compose được dùng để dựng stack phát triển và kiểm thử tích hợp có thể tái tạo, quản lý service, network, volume, biến môi trường, healthcheck, secrets và dữ liệu bền vững. Vì vậy, chẩn đoán phải vừa chính xác vừa tránh ảnh hưởng tài nguyên đang chạy.

**Kết quả học tập:**

1. Phân loại thông báo lỗi thuộc cú pháp YAML, Compose schema, nội suy biến, ghép nhiều file, đường dẫn host hay Docker runtime.
2. Dùng `docker compose config --quiet`, `config` và `config --format json` để xem **mô hình cuối**, không chỉ đọc YAML nguồn.
3. Hiểu các toán tử `${VAR}`, `${VAR:-fallback}`, `${VAR-fallback}`, `${VAR:?message}` và cách escape `$$` khi muốn shell container xử lý `$`.
4. Phân biệt biến để nội suy Compose với `environment`/`env_file` đưa vào container; phân biệt unset và empty.
5. Xác định đường dẫn tương đối dựa vào **file Compose nền**, working directory, `--env-file`, host bind mount và Docker context.
6. Chạy lab BusyBox có base + dev overlay, secret-free env files, bind mount chỉ đọc và healthcheck, rồi tái tạo những lỗi phổ biến một cách an toàn.
7. Biết khi nào phải kiểm tra runtime bằng `ps`, `logs`, `exec` và `inspect`; biết trường hợp nào **không nên dùng** `down --volumes`.

> **Nguyên tắc:** Tìm lỗi ở **tầng sớm nhất có thể tái tạo**. Đừng khởi động stack hoặc xóa dữ liệu chỉ để kiểm tra một lỗi có thể thấy bằng `docker compose config`. Cấu hình hợp lệ về mặt model không chứng minh ứng dụng, port, mount hay database đã hoạt động.

## 2. Bản đồ năm tầng xử lý cấu hình

```mermaid
flowchart TD
    A["Chọn đúng compose files, -f order, -p và --env-file"] --> B["Parse YAML<br/>indent, mapping, list, quotes"]
    B --> C["Compose model + interpolation<br/>shell, .env, --env-file, required/default"]
    C --> D["Merge các file và resolve path<br/>service, mounts, env_file, secrets"]
    D --> E["docker compose config<br/>model cuối đã chuẩn hóa"]
    E --> F["Docker Engine: build/pull/create/up"]
    F --> G["Runtime: process, mount, network, health"]
    G --> H["Ứng dụng: API, DB, migration, nghiệp vụ"]
```

Đây là mô hình tư duy; Compose có thể thực hiện một số bước nội bộ theo thứ tự/chi tiết riêng. Điều quan trọng là **bằng chứng và phạm vi** của từng bước.

| Tầng | Dấu hiệu lỗi thường thấy | Kiểm tra đầu tiên | Chưa cần làm |
| --- | --- | --- | --- |
| YAML parser | `did not find expected key`, lỗi tab, `mapping values are not allowed` | Đọc số dòng/cột và cấu trúc indent | Pull image, restart container |
| Compose model | `services must be a mapping`, field sai kiểu, service/resource thiếu | `docker compose ... config --quiet` | Chạy DB thật |
| Nội suy biến | `required variable is missing`, warning biến không đặt, `invalid interpolation format` | Shell env, `--env-file`, biểu thức trong YAML | Xóa volume, thay image |
| Merge/path | Host port bị thêm, biến bị ghi đè, đường dẫn mount sai | `config`/`--format json` đúng `-f` | Sửa ngẫu nhiên cả hai file |
| Docker/runtime | Bind source không tồn tại, `port is already allocated`, container exited/unhealthy | `ps -a`, `logs`, `inspect`, kiểm tra host | Kết luận do YAML parser |
| Ứng dụng | SQL thiếu bảng, kết nối sai DB, HTTP lỗi sau khi healthy | Test kết nối/schema/nghiệp vụ | Chỉ tăng `sleep` rồi coi đã sửa |

### 2.1. `config` không sửa file và không chạy container

Ví dụ:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
```

Lệnh thứ nhất kiểm tra cấu hình và thường **không in toàn bộ model** khi thành công; lệnh thứ hai cho thấy model đã được ghép, nội suy và chuẩn hóa.

Chúng không bảo đảm:

- Image có sẵn trong registry hoặc Dockerfile build được.
- Host port có thể bind.
- Bind source thực sự tồn tại, đúng loại file/directory và đọc được trên Docker Engine host.
- Secret file có nội dung đúng, quyền phù hợp.
- Database đã initialize, migrate và sẵn sàng cho API.

Với vấn đề model, ưu tiên `config`. Chỉ khi model hợp lý mới đi tiếp tới `up`, `inspect`, healthcheck và smoke test.

### 2.2. Luôn lưu “ngữ cảnh lệnh” trước khi điều tra

Một cấu hình chỉ có ý nghĩa trong ngữ cảnh đã chạy:

- Shell/working directory nào?
- Docker Compose CLI version và Docker context nào?
- Project name `-p` hay `COMPOSE_PROJECT_NAME`?
- File nào, thứ tự `-f` ra sao? Có `COMPOSE_FILE` hoặc file override mặc định không?
- Dùng `--env-file` nào, các biến shell nào đang export?
- Profile nào được bật?
- Đường dẫn source mount nằm trên filesystem của Docker host nào?

Không cần thu mật khẩu/token thật vào biên bản lỗi. Chỉ ghi **tên biến**, nguồn quản lý, giá trị không nhạy cảm và những thuộc tính đã được kiểm tra.

## 3. Những lỗi YAML thực sự: indent, mapping, list và kiểu giá trị

YAML không dựa vào dấu ngoặc như JSON mà dựa nhiều vào **thụt lề và cấu trúc mapping/list**. Một file có thể nhìn “gần đúng” nhưng parser giải thích thành loại đối tượng khác hoặc từ chối hoàn toàn.

### 3.1. Sai indent làm trường nằm sai cấp

**Sai** — `image` không nằm dưới service `api` như ý định:

```yaml
services:
  api:
  image: nginx:stable-alpine
```

Ở đây `api` có giá trị rỗng, còn `image` bị hiểu như một key ngang cấp service. Có thể phát sinh lỗi model kiểu service không hợp lệ.

**Đúng:**

```yaml
services:
  api:
    image: nginx:stable-alpine
```

Hãy quan sát **cấp indent của key**, không chỉ đọc từ ngữ. Trong ví dụ, `api` có indent hai spaces; `image` là thuộc tính của `api` nên cần indent sâu hơn.

### 3.2. Dùng tab để indent

YAML indentation dùng **spaces**, không dùng ký tự tab như một cách thụt lề hợp lệ. Một editor hiển thị tab giống 2 hoặc 4 spaces có thể khiến lỗi khó nhìn.

**Khuyến nghị:** Cấu hình editor lưu YAML bằng spaces, dùng hiển thị whitespace và chạy `docker compose config --quiet` trước khi commit. Không giải quyết bằng cách tìm-thay tab bừa bãi trong chuỗi literal nơi tab có thể là dữ liệu hợp lệ.

### 3.3. Mapping và list có hình thức khác

Hai dạng environment hợp lệ thường gặp:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: development
      LOG_LEVEL: info
```

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      - APP_MODE=development
      - LOG_LEVEL=info
```

Một dạng rất dễ nhầm:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      - APP_MODE: development
```

Ở đây `environment` là một **list chứa mapping** thay vì list các chuỗi `KEY=value`; có thể bị Compose từ chối hoặc chuẩn hóa không như ý định. Hãy dùng **mapping** hoặc **list string** có chủ đích; đừng trộn hai kiểu.

### 3.4. Dấu hai chấm, ký tự `#` và dấu nháy

Khi giá trị chứa `: ` (dấu hai chấm kèm khoảng trắng), `#` hoặc ký tự đặc biệt YAML, hãy dùng quotes đúng chỗ.

**Dễ gây lỗi hoặc hiểu sai:**

```yaml
environment:
  MESSAGE: Error: database is not ready
  PASSWORD: abc # 123
```

**Đúng nếu muốn giữ nguyên cả hai chuỗi ví dụ:**

```yaml
environment:
  MESSAGE: "Error: database is not ready"
  PASSWORD: "abc # 123"
```

**Không dùng password thật trong YAML**, ví dụ trên chỉ minh họa cú pháp. Trong YAML, dấu `#` sau whitespace có thể bắt đầu comment khi không được quote, khiến giá trị vô tình bị cắt.

### 3.5. Quote các giá trị dễ bị suy ra kiểu

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      DEBUG: "false"
      RETRIES: "0"
    ports:
      - "127.0.0.1:8081:8080"
```

Biến môi trường trong container là chuỗi; quote giúp tránh parser suy ra boolean/number theo những trường hợp YAML. Các port mappings cũng nên được quote để giữ biểu diễn chuỗi đúng chủ đích.

Đặc biệt phân biệt:

- Chuỗi `"false"` là một giá trị environment, **không** đồng nghĩa `false` có tác dụng tự tắt một feature.
- Chuỗi rỗng `""` là **có đặt giá trị rỗng**, khác với key hoàn toàn không tồn tại.
- Giá trị `null` trong model có thể mang semantics khác nhau tùy field; không dùng `null` để “xóa giá trị cũ” trong merge nếu không biết quy tắc.

### 3.6. Không khai báo trùng key trong cùng mapping

Ví dụ đáng nghi:

```yaml
services:
  api:
    image: nginx:stable-alpine
    image: nginx:alpine
```

Parser/Compose có thể báo duplicate key; các YAML parsers khác đôi khi xử lý trùng key theo cách không nhất quán. **Đừng trông chờ “key sau thắng” trong cùng một mapping YAML.** Muốn ghi đè theo môi trường, dùng file override có chủ đích hoặc sửa một nguồn sự thật.

### 3.7. YAML anchor không thay cho merge nhiều file

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_REGION: local

services:
  api:
    image: alpine:3.20
    environment:
      <<: *common-env
      APP_MODE: dev
```

Anchor/alias của YAML giúp tái sử dụng cấu trúc trong phạm vi YAML document tương ứng. Không giả định alias ở `overlays/compose.dev.yaml` tự nhận anchor từ `compose.yaml`. Nếu lỗi `undefined alias`, tìm **phạm vi YAML file**, không sửa Docker network/volume.

## 4. Compose schema: YAML parse được vẫn có thể sai mô hình

Ví dụ:

```yaml
services:
  - api:
      image: nginx:stable-alpine
```

YAML này có thể parse thành công nhưng `services` đang là **list**, trong khi Compose cần **mapping từ service name tới service definition**.

Mẫu đúng:

```yaml
services:
  api:
    image: nginx:stable-alpine
```

Những lỗi thuộc tầng model gồm:

- `services` không phải mapping.
- `ports` có dạng giá trị sai hoặc published/target port không hợp lệ.
- Service tham chiếu tới network/volume/secret chưa khai báo đúng.
- `depends_on` sai kiểu; `condition` không được phiên bản Compose chấp nhận.
- `healthcheck.test` sai cấu trúc.
- Một thuộc tính bị viết sai tên, thiếu trường bắt buộc hoặc đặt sai cấp.
- File Compose dùng tính năng mới trên phiên bản CLI chưa hỗ trợ.

**Quy trình:** Sửa ngay cấu trúc theo thông báo lỗi của `config --quiet`. Không chạy `up` để “xem Docker có tự sửa schema hay không”.

Một thông báo `version is obsolete` ở Compose V2 thường liên quan top-level `version:` cũ; nó **khác** lỗi parse hoặc model không hợp lệ. Không cho rằng việc xóa dòng `version` sẽ chữa một đường dẫn mount sai hoặc biến nội suy chưa đặt.

## 5. Nội suy biến: ai thay `${VAR}` và thay khi nào?

Compose hỗ trợ nội suy biến trong các giá trị YAML. **Đây là thao tác của Compose CLI trước khi container được tạo**, không phải shell của container tự hiểu mọi biểu thức `${...}`.

Ví dụ:

```yaml
services:
  api:
    image: "nginx:${NGINX_TAG:-stable-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      API_URL: "${API_URL:-http://api:8000}"
```

Nếu các biến không được đặt trong nguồn nội suy, Compose dùng fallback tương ứng. Nếu shell/`.env`/`--env-file` cung cấp giá trị, chúng có thể thay fallback.

### 5.1. Bảng toán tử quan trọng

| Biểu thức | Khi biến **unset** | Khi biến **set nhưng empty** | Ý nghĩa |
| --- | --- | --- | --- |
| `${X}` | Thường nội suy thành chuỗi rỗng và có thể cảnh báo | Rỗng | Yêu cầu chú ý cảnh báo |
| `${X:-fallback}` | `fallback` | `fallback` | Dùng fallback khi unset **hoặc empty** |
| `${X-fallback}` | `fallback` | Rỗng | Chỉ fallback khi **unset** |
| `${X:?message}` | Lỗi có thông báo | Lỗi có thông báo | Fail-fast nếu unset/empty |
| `${X?message}` | Lỗi có thông báo | Rỗng | Chỉ bắt buộc biến phải tồn tại |
| `$$X` | Giữ ký hiệu `$X` tới bước sau | Giữ ký hiệu `$X` | Escape để Compose không nội suy biến đó |

**Chú ý:** `:?` thường thích hợp cho biến bắt buộc không được rỗng, ví dụ đường dẫn secret file hoặc tên môi trường triển khai. Với biến được phép là chuỗi rỗng, dùng toán tử phù hợp và viết test riêng.

### 5.2. Trường hợp empty khác unset

Giả sử:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      A: "${FEATURE_FLAG:-disabled}"
      B: "${FEATURE_FLAG-disabled}"
```

Nếu `FEATURE_FLAG` **không tồn tại** ở nguồn nội suy:

```text
A=disabled
B=disabled
```

Nếu nó **tồn tại nhưng rỗng**:

```text
A=disabled
B=
```

Nếu nó là `enabled`, cả hai dùng `enabled`. Bẫy thường gặp ở CI: một secret/environment được tạo với chuỗi rỗng và logic dùng `-` thay vì `:-`, khiến service nhận empty thay vì fallback.

### 5.3. Biến bắt buộc nên fail ở `config`

Ví dụ:

```yaml
secrets:
  api_token:
    file: "${API_TOKEN_FILE:?API_TOKEN_FILE is required}"
```

Khi biến thiếu/rỗng, `docker compose config --quiet` báo lỗi **trước khi tạo container**, giúp bạn sửa nguồn config. Điều này **không** có nghĩa secret file đã tồn tại hoặc nội dung hợp lệ; sau khi biến được đặt, còn phải kiểm tra file thật và permission.

Không đưa **giá trị token thật** vào biểu thức fallback hoặc output chẩn đoán. Giữ giá trị nhạy cảm ở secret manager/file mount an toàn.

### 5.4. Escape `$$` cho shell thực thi trong container

Một trong những lỗi khó hiểu là Compose vô tình nội suy biến **lẽ ra thuộc shell bên trong container**:

```yaml
services:
  demo:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        value="from-container"
        echo "$$value"
```

`$$value` trong Compose YAML giữ lại `$value` để `sh` **bên trong container** mở rộng thành `from-container`. Nếu viết `$value`, Compose có thể tìm biến `value` ở shell host (không có) rồi thay bằng rỗng/cảnh báo, khiến script sai trước khi chạy.

Tương tự:

```yaml
command:
  - sh
  - -c
  - |
    echo "PID=$$$$"
    echo "HOME=$$HOME"
```

Ở đây `$$$$` trong giá trị Compose trở thành `$$` của shell, để shell in PID. Không áp dụng mẹo này ở mọi nơi: nếu bạn **muốn Compose nội suy** một biến host lúc tạo config, phải dùng `${VAR}` chứ không escape.

### 5.5. Key và value không có cùng quy tắc nội suy

Compose interpolation áp dụng chủ yếu lên **giá trị** YAML. Khi cần nội suy tên environment key hoặc label key, dạng list `KEY=VALUE` có thể được dùng theo cấu trúc được hỗ trợ, thay vì suy rằng mọi mapping key đều được biến đổi.

Ví dụ cần kiểm tra bằng `config`:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      - "APP_${SUFFIX:-MODE}=development"
```

Output cuối là bằng chứng về key/value thực tế. Đừng lấy một cú pháp nội suy trong key làm phương án bắt buộc mà chưa kiểm tra Compose version và semantics.

## 6. Nguồn biến: shell, `.env`, `--env-file` và `env_file` của service

### 6.1. Biến host không phải biến container

Giả sử shell có:

```bash
export APP_MODE=staging
```

và Compose có:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-dev}"
```

Compose đọc `APP_MODE` từ nguồn nội suy (với giá trị shell đang đặt), thay biểu thức thành `staging` trong model. Container nhận `APP_MODE=staging` vì service **đã khai báo** field đó. Nếu service không có `environment`, `env_file` hay cơ chế truyền biến tương ứng, chỉ export biến ở host **không mặc nhiên đưa biến ấy vào container**.

### 6.2. `--env-file` là nguồn nội suy của lệnh Compose

Ví dụ file `env/dev.env`:

```dotenv
APP_MODE=development
CHECKER_LABEL=team-local
FEATURE_FLAG=
```

Khi chạy:

```bash
docker compose --env-file env/dev.env \
  -f compose.yaml config
```

Compose đọc các giá trị ở file đó cho mục đích nội suy các biểu thức `${...}`. File này không tự là một biến môi trường của mọi service.

**Quan trọng:** Với `--env-file env/dev.env`, đường dẫn của tùy chọn CLI thường được hiểu **tương đối với working directory nơi gọi lệnh**, không phải mặc nhiên thư mục chứa bất kỳ file override nào. Nếu chạy ở thư mục khác, file có thể không được tìm thấy. Trong CI, cố định thư mục làm việc hoặc truyền đường dẫn rõ ràng.

### 6.3. `.env` mặc định có thể thay đổi theo ngữ cảnh chạy

Khi không truyền `--env-file`, Compose có thể tự đọc `.env` theo những quy tắc tìm file và project directory của Compose. Chi tiết ưu tiên của `.env`, shell environment và `--project-directory` có thể khác tùy ngữ cảnh.

Đừng đoán:

- `.env` đang được lấy từ thư mục nào.
- Có `COMPOSE_FILE` trong một `.env` khiến project directory thay đổi không.
- Biến shell có đang ghi đè giá trị trong file không.

Trong lab và CI, chúng ta **truyền `--env-file` tường minh**, chạy từ một thư mục đã xác định và dùng `config` để kiểm tra giá trị cuối. Khi cần xem danh sách biến phục vụ nội suy, xem `docker compose config --help`: một số phiên bản hỗ trợ `config --environment`/`--variables`. **Không in output chứa credentials lên log công khai**.

### 6.4. `env_file:` cấp environment cho container

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime/app.env
```

Field này là **cấu hình của service** để Compose cấp các giá trị environment từ file cho container. Nó không giống `--env-file` đặt ở lệnh CLI.

Nếu có:

```dotenv
# runtime/app.env
APP_MODE=from-service-file
COLOR=blue
```

và đồng thời service khai báo:

```yaml
environment:
  APP_MODE: "${APP_MODE:-from-compose}"
```

thì giá trị `APP_MODE` trong `environment` của service được ưu tiên hơn giá trị cùng tên trong `env_file` theo quy tắc Compose, còn `COLOR` từ `env_file` có thể được giữ. Đọc `config` và kiểm tra runtime để biết giá trị cuối.

### 6.5. Không coi `config` là nơi an toàn để in secrets

Lệnh `docker compose config` có thể nội suy biến, resolve service env files và in giá trị môi trường được cấp. Vì vậy:

- Không đăng toàn bộ output `config` lên issue/ticket không hạn chế quyền.
- Không bật debug của CI để in mọi env var hoặc toàn bộ `docker inspect .Config.Env`.
- Ưu tiên `config --quiet` để kiểm tra cấu trúc, chỉ trích xuất những thuộc tính **không nhạy cảm** khi cần.
- Dùng Compose secrets/secret manager cho thông tin nhạy cảm, với chính sách quyền đọc và rotation.

## 7. Đường dẫn tương đối: rất dễ đúng YAML nhưng sai file

### 7.1. Thư mục gốc của file Compose và working directory

Giả sử:

```text
workspace/
├── compose.yaml
├── config/
│   ├── base.txt
│   └── dev.txt
├── runtime/
│   └── app.env
├── env/
│   └── dev.env
└── overlays/
    └── compose.dev.yaml
```

Khi chạy:

```bash
docker compose -f compose.yaml -f overlays/compose.dev.yaml config
```

với cơ chế ghép nhiều `-f`, đường dẫn tương đối trong các Compose files được resolve dựa trên **base file** (thường là file Compose đầu tiên) và project directory theo quy tắc của Compose. Không mặc định `./config/dev.txt` trong overlay sẽ được hiểu là `overlays/config/dev.txt`.

Nếu bạn đảo thứ tự `-f`, vừa có thể đổi **quy tắc ghi đè** vừa đổi **base path**. Đây là lý do file nền luôn cần đứng trước overlay trong quy ước lab.

### 7.2. Tách ba kiểu đường dẫn để khỏi nhầm

| Vị trí | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Đường dẫn chỉ định file Compose ở CLI | `-f overlays/compose.dev.yaml` | Được tìm theo ngữ cảnh lệnh/working directory |
| Đường dẫn nguồn trong Compose model | `volumes.source: ./config/dev.txt` | Được Compose resolve theo cơ chế base/project directory |
| Đường dẫn của `--env-file` CLI | `--env-file env/dev.env` | Thường tương đối với working directory khi gọi CLI |
| Đường dẫn `env_file:` service | `./runtime/app.env` | Thuộc Compose model và path resolution của model |
| Đường dẫn target container | `/etc/checker/settings.txt` | Bên **trong container**, không phải host |
| Đường dẫn host trên remote Engine | Source bind mount đã resolve | Phải tồn tại/được hỗ trợ trên **Docker daemon host**, có thể khác máy CLI |

### 7.3. Dấu `./` và `/` có ý nghĩa

Với bind mount, `./data:/data` biểu diễn một đường dẫn tương đối ở host theo Compose; trong khi `data:/data` thường được hiểu là **named volume** có tên `data`. Chỉ thiếu `./` có thể chuyển sang **loại mount hoàn toàn khác**.

```yaml
services:
  api:
    image: alpine:3.20
    volumes:
      - ./data:/app/data  # bind host directory
```

```yaml
services:
  api:
    image: alpine:3.20
    volumes:
      - data:/app/data    # named volume, cần khai báo top-level

volumes:
  data:
```

Khi chẩn đoán “mất dữ liệu”, đừng suy rằng Docker đã xóa file. Có thể service đã chuyển từ bind mount sang named volume hoặc đổi project name làm tên volume thực tế thay đổi.

### 7.4. Path tồn tại và đúng kiểu phải được xác minh riêng

Với config file bắt buộc là **file**, ưu tiên long syntax để tránh tạo nhầm thư mục:

```yaml
volumes:
  - type: bind
    source: ./config/app.yaml
    target: /etc/app/app.yaml
    read_only: true
    bind:
      create_host_path: false
```

Điều này giúp fail rõ khi source thiếu. Nó không thay bước kiểm tra source thực sự là file, quyền đọc, symlink, path trên remote Docker host và đường target của image.

**Không dùng `mkdir` hoặc tạo file rỗng bừa để làm mount pass** nếu source chứa database, secret hoặc cấu hình quan trọng. Hãy xác định path đúng rồi mới sửa.

### 7.5. Project name làm thay đổi tên tài nguyên, không sửa host path

`-p lab-a` và `-p lab-b` giúp namespace container/network/volume Compose-managed. Nhưng chúng **không tự biến một host bind path chung thành hai đường dẫn riêng**. Hai project có thể mount cùng `./config/dev.txt` hoặc `./data` nếu model chỉ cùng host source.

Với database/CI, dùng named volume hoặc source riêng và kiểm soát project name. Không dùng `down --volumes` khi chỉ đang điều tra lỗi đường dẫn.

## 8. Ghép nhiều file làm tăng độ khó chẩn đoán

Compose hỗ trợ nhiều `-f` để chia base và overlay:

```bash
docker compose -p diag-lab \
  -f compose.yaml -f overlays/compose.dev.yaml config
```

Quy tắc đơn giản hóa:

| Dạng trường | Điểm cần nhớ |
| --- | --- |
| Mapping như `environment` | Ghép theo key; key cùng tên nhận giá trị theo thứ tự merge |
| Scalar như `image`, `restart` | Trường từ file sau có thể thay giá trị file trước |
| Sequence như `ports` | Có quy tắc uniqueness; mapping khác host port có thể cùng tồn tại |
| Mount list `volumes` | Unique key theo target; mount cùng target có thể thay source |
| `command` và `entrypoint` | Được xử lý như trường đặc biệt thay toàn bộ, không nối lệnh |
| `healthcheck.test` | Giá trị test ở file sau thay test ở file trước khi khai báo |

Quan trọng hơn, **nội suy biến được áp dụng trên từng file trước khi các file được merge**. Một default trong overlay không nhất thiết được dùng nếu shell đã đặt biến; một key environment trong file sau có thể ghi đè value ở file trước.

Không có quy tắc “file cuối xóa sạch những gì file trước không nhắc lại”. Nếu muốn xóa/thay hoàn toàn một list, Compose có cơ chế như `!reset` và `!override` ở các phiên bản phù hợp; không dùng mù quáng mà phải kiểm tra `docker compose config`.

### 8.1. Debug nên bắt đầu từ chính bộ file dùng để chạy

**Sai quy trình:**

```bash
# Kiểm tra chỉ base
docker compose -f compose.yaml config

# Nhưng lại chạy base+dev
docker compose -f compose.yaml -f overlays/compose.dev.yaml up -d
```

**Đúng quy trình:**

```bash
docker compose -f compose.yaml -f overlays/compose.dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/compose.dev.yaml config

# Chỉ sau khi model đạt và đã xác minh host path
docker compose -f compose.yaml -f overlays/compose.dev.yaml up -d
```

Tương tự, nếu CI dùng `compose.ci.yaml` thì phải kiểm tra **base+CI**, không lấy output base+dev để kết luận cho môi trường CI.

## 9. Lab chẩn đoán theo tầng với BusyBox, env và bind mount

Chúng ta sẽ tạo một stack **không cần database, không có secrets thật, không publish host port**. Service `checker` in các giá trị môi trường, đọc file cấu hình chỉ đọc và tiếp tục chạy để kiểm tra bằng `exec`/`inspect`.

Lab minh họa ba vấn đề trong cùng một cấu trúc:

1. **Merge:** File base mount `config/base.txt`; overlay ở thư mục `overlays/` thay source thành `config/dev.txt` tại **cùng target container**.
2. **Interpolation:** `RUN_MODE`, `CHECKER_LABEL` và `FEATURE_FLAG` đến từ env file của CLI hoặc shell; `RUN_MODE` trong `environment` ghi đè cùng tên từ `env_file` của service.
3. **Path:** `./config/dev.txt` được resolve theo thư mục của base `compose.yaml`, **không phải** `overlays/config/dev.txt`.

### 9.1. Cấu trúc file

Tạo thư mục lab riêng:

```text
compose-diagnostics-lab/
├── compose.yaml
├── overlays/
│   └── compose.dev.yaml
├── config/
│   ├── base.txt
│   └── dev.txt
├── runtime/
│   └── app.env
└── env/
    ├── dev.env
    └── without-mode.env
```

Với bash/zsh, trong thư mục trống đã chọn:

```bash
mkdir -p overlays config runtime env
```

Với PowerShell, có thể tạo các thư mục qua File Explorer hoặc lệnh `New-Item -ItemType Directory`. Những câu lệnh Compose bên dưới được viết theo bash với dấu `\` để tiếp dòng; trên PowerShell dùng **một dòng** hoặc backtick tiếp dòng theo cú pháp PowerShell.

**Điều kiện:** Docker Compose V2, Docker Engine hoạt động để chạy phần runtime, có thể pull `busybox:1.36`. Chỉ cần Docker Compose CLI để làm phần `config`. Chọn project name `diag-yaml-lab` nếu chắc chắn nó chưa thuộc stack thật trên Engine.

### 9.2. Hai file dữ liệu thật trên host

File `config/base.txt`:

```text
BASE-SETTINGS
```

File `config/dev.txt`:

```text
DEVELOPMENT-SETTINGS
```

Tạo **hai file thực**. Đây là phần quan trọng của bài về path: nếu chỉ khai báo source trong YAML mà không có file, lỗi runtime có thể không phản ánh được quy tắc merge/path dự kiến.

### 9.3. File environment cho container

Tạo `runtime/app.env`:

```dotenv
RUN_MODE=from-service-env-file
RUNTIME_COLOR=blue
FEATURE_FLAG=from-runtime-file
```

Đây là file được service khai báo qua `env_file:`. Nó dùng để cấp môi trường **cho container**, không phải nguồn duy nhất cho nội suy các biểu thức `${...}` của Compose.

### 9.4. Hai file cung cấp giá trị nội suy qua CLI

Tạo `env/dev.env`:

```dotenv
RUN_MODE=from-cli-env
CHECKER_LABEL=dev-team
FEATURE_FLAG=
```

Tạo `env/without-mode.env`:

```dotenv
CHECKER_LABEL=without-mode
FEATURE_FLAG=
```

Giải thích:

- `dev.env` có `RUN_MODE=from-cli-env` và `CHECKER_LABEL=dev-team`.
- `without-mode.env` **không chứa key `RUN_MODE`**, để xem fallback khi biến thực sự unset.
- Cả hai đặt `FEATURE_FLAG` thành **chuỗi rỗng**, nhằm chứng minh toán tử `:-` chọn fallback.
- Không có mật khẩu/token trong lab. Nếu trong shell đã export `RUN_MODE`/`FEATURE_FLAG`/`CHECKER_LABEL`, phải biết nó có thể ghi đè file. Khi làm bài test fallback, dùng terminal sạch hoặc xóa tạm các biến của lab theo hệ điều hành rồi khôi phục sau.

### 9.5. File nền `compose.yaml`

```yaml
services:
  checker:
    image: busybox:1.36
    env_file:
      - ./runtime/app.env
    environment:
      RUN_MODE: "${RUN_MODE:-base-default}"
      CHECKER_LABEL: "${CHECKER_LABEL:?CHECKER_LABEL is required}"
      FEATURE_FLAG: "${FEATURE_FLAG:-disabled}"
      MODE_BASE_ONLY: "from-base"
    command:
      - sh
      - -c
      - |
        printf 'run_mode=%s\n' "$$RUN_MODE"
        printf 'checker_label=%s\n' "$$CHECKER_LABEL"
        printf 'feature_flag=%s\n' "$$FEATURE_FLAG"
        printf 'runtime_color=%s\n' "$$RUNTIME_COLOR"
        printf 'base_only=%s\n' "$$MODE_BASE_ONLY"
        cat /etc/checker/settings.txt
        exec sleep 3600
    volumes:
      - type: bind
        source: ./config/base.txt
        target: /etc/checker/settings.txt
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "test -r /etc/checker/settings.txt"]
      interval: 5s
      timeout: 2s
      retries: 3
    restart: "no"
```

Các chi tiết thiết kế:

- `busybox:1.36` nhỏ, có shell, `cat`, `sleep` và `test` để quan sát.
- `env_file: ./runtime/app.env` cấp `RUNTIME_COLOR=blue` và một giá trị `RUN_MODE` từ service env file.
- `environment.RUN_MODE` lại được nội suy từ CLI env source; **field `environment` ưu tiên hơn giá trị cùng key từ service `env_file`**.
- `CHECKER_LABEL` dùng `:?`; thiếu hoặc empty sẽ làm `config` fail trước khi tạo container.
- `FEATURE_FLAG` dùng `:-`; giá trị empty ở `env/dev.env` biến thành `disabled`.
- `MODE_BASE_ONLY` chỉ có ở base, dùng để quan sát mapping merge giữ lại key không bị overlay thay.
- `$$RUN_MODE` và các biến cùng dạng trong `command` dùng **escape cho Compose**, để shell container đọc đúng environment lúc chạy.
- `./config/base.txt` được mount read-only vào đường dẫn cố định `/etc/checker/settings.txt`.
- `create_host_path: false` giúp Compose không tự tạo một host path sai thành thư mục, thay vì che lỗi missing file.
- Healthcheck chỉ đo file mount **có thể đọc được**; nó **không chứng minh** nội dung file có đúng môi trường hay không. Điều này sẽ được kiểm tra qua `cat` và logs.

### 9.6. Overlay `overlays/compose.dev.yaml`

```yaml
services:
  checker:
    environment:
      RUN_MODE: "${RUN_MODE:-overlay-default}"
      DEBUG: "1"
    volumes:
      - type: bind
        source: ./config/dev.txt
        target: /etc/checker/settings.txt
        read_only: true
        bind:
          create_host_path: false
```

Điểm cố ý:

- `RUN_MODE` ở overlay có fallback khác base. Khi biến unset, output **base+overlay** sẽ chọn `overlay-default`, còn **base-only** chọn `base-default`.
- `DEBUG` được thêm, `CHECKER_LABEL`, `FEATURE_FLAG` và `MODE_BASE_ONLY` vẫn được giữ từ base mapping.
- Mount ở overlay cùng target `/etc/checker/settings.txt` nên source `config/dev.txt` thay source base theo quy tắc unique mount target.
- Dù overlay file nằm trong `overlays/`, `source: ./config/dev.txt` vẫn trỏ tới file trong **thư mục base của project** theo ngữ cảnh `-f compose.yaml -f overlays/compose.dev.yaml`.

## 10. Lab A — dùng `config` đọc mô hình cuối mà chưa chạy container

### 10.1. Lệnh preflight chuẩn

Từ đúng thư mục `compose-diagnostics-lab/`:

```bash
docker compose version
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --quiet

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config
```

Tương đương trên PowerShell dùng một dòng:

```powershell
docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml config --quiet
docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml config
```

Nếu `config --quiet` lỗi, **không** chuyển sang `up`. Xem dòng/cột hoặc field được báo, sửa đúng nguồn rồi chạy lại.

### 10.2. Các giá trị dự kiến trong cấu hình cuối

| Thuộc tính | Kết quả mong đợi | Vì sao |
| --- | --- | --- |
| `services.checker.image` | `busybox:1.36` | Overlay không đổi image |
| `RUN_MODE` | `from-cli-env` | File CLI có giá trị, base/overlay đều nội suy nó |
| `CHECKER_LABEL` | `dev-team` | Biến bắt buộc được đặt |
| `FEATURE_FLAG` | `disabled` | Empty từ env file, `:-` dùng fallback |
| `MODE_BASE_ONLY` | `from-base` | Mapping merge giữ key chỉ có ở base |
| `DEBUG` | `1` | Overlay thêm key mới |
| `RUNTIME_COLOR` | `blue` | Service `env_file` cấp biến không bị ghi đè |
| `volumes[].target` | `/etc/checker/settings.txt` | Target mount vẫn như cũ |
| `volumes[].source` | Source host trỏ tới `config/dev.txt` | Overlay thay mount cùng target |
| `healthcheck` | Vẫn có `test -r` từ base | Overlay không thay healthcheck |

Output `config` có thể chuẩn hóa environment thành mapping và source bind thành **đường dẫn tuyệt đối**. Trật tự key có thể khác YAML nguồn; đừng so sánh từng byte/indent mà hãy so **giá trị trường**.

### 10.3. Xuất JSON để truy vấn theo field

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json
```

Nếu có `jq`:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json |
  jq -r '.services.checker.environment.RUN_MODE,
         .services.checker.environment.CHECKER_LABEL,
         .services.checker.environment.FEATURE_FLAG,
         .services.checker.environment.RUNTIME_COLOR'
```

Kỳ vọng bốn dòng:

```text
from-cli-env
dev-team
disabled
blue
```

Để kiểm tra mount source mà không dựa vào format YAML:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json |
  jq -r '.services.checker.volumes[]
         | select(.target == "/etc/checker/settings.txt")
         | .source'
```

Kết quả là đường dẫn source đã resolve chứa `config/dev.txt`, không phải `config/base.txt` hoặc `overlays/config/dev.txt`. `jq` là **tùy chọn**, không bắt buộc để hoàn thành bài.

### 10.4. Khi có nghi ngờ về nội suy hoặc chuẩn hóa

Kiểm tra trợ giúp của phiên bản đang dùng:

```bash
docker compose config --help
```

Một số bản Compose hỗ trợ tùy chọn như `--no-interpolate` hoặc `--no-path-resolution` để quan sát biểu thức chưa nội suy/đường dẫn chưa resolve. Chúng hữu ích cho **chẩn đoán**, nhưng output khi dùng cờ đó **không phải model cuối sẽ áp dụng**. Để quyết định triển khai, quay lại `config` mặc định với đúng toàn bộ tham số.

Không dùng các cờ chẩn đoán để che một lỗi required variable hoặc source path trong CI.

## 11. Lab B — phân biệt file CLI env và service env file

### 11.1. Nội suy khi CLI env có `RUN_MODE`

Đối với `env/dev.env`, `RUN_MODE=from-cli-env`. Trong model:

```yaml
environment:
  RUN_MODE: from-cli-env
```

Mặc dù `runtime/app.env` có `RUN_MODE=from-service-env-file`, service-level `environment` thắng khi cùng key. `RUNTIME_COLOR=blue` chỉ có trong `runtime/app.env` nên được giữ.

**Chẩn đoán đúng:** Nếu container không có `RUN_MODE=from-service-env-file`, không nên kết luận `env_file` bị Compose bỏ qua. Có thể nó bị `environment` ghi đè theo đúng quy tắc.

### 11.2. Thử trường hợp `RUN_MODE` thực sự unset

Dùng file `env/without-mode.env`. Lưu ý shell không được có `RUN_MODE` đang export; có thể mở terminal sạch hoặc kiểm tra/xóa tạm biến rồi phục hồi sau lab.

Base + overlay:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/without-mode.env \
  -f compose.yaml -f overlays/compose.dev.yaml config
```

Giá trị `RUN_MODE` dự kiến:

```text
overlay-default
```

Chỉ base:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/without-mode.env \
  -f compose.yaml config
```

`RUN_MODE` dự kiến:

```text
base-default
```

Điều này minh họa rằng **mỗi file được nội suy theo biến đang có trước khi merge**, rồi file sau thay giá trị field trùng tên. Nếu shell đã export `RUN_MODE=production`, cả hai có thể nhận `production` dù default trong YAML khác nhau.

### 11.3. Thử shell override một cách có kiểm soát

Trong bash/zsh:

```bash
# Thực hiện ở terminal chỉ dành cho lab và khôi phục sau khi thử
export RUN_MODE=from-shell

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml config

unset RUN_MODE
```

Trên PowerShell:

```powershell
$env:RUN_MODE = "from-shell"
docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml config
Remove-Item Env:RUN_MODE
```

Kỳ vọng `RUN_MODE=from-shell` khi biến shell đang đặt. **Không xóa/ghi đè một biến shell có giá trị quan trọng từ trước**; trong môi trường làm việc thật, lưu giá trị cũ hoặc dùng session lab riêng.

### 11.4. Thử required variable thiếu

Tạo file `env/missing-label.env` chỉ dành cho bài test:

```dotenv
RUN_MODE=testing
FEATURE_FLAG=
```

Khi shell **không có `CHECKER_LABEL`**:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/missing-label.env \
  -f compose.yaml -f overlays/compose.dev.yaml config --quiet
```

Lệnh được **kỳ vọng thất bại** trước khi chạy container, với thông báo từ:

```text
CHECKER_LABEL is required
```

Không cần xóa `:?` để “cho config pass”; đây là một guard có chủ đích. Cần sửa môi trường gọi Compose bằng giá trị phù hợp và xem nguồn nào đang được sử dụng.

### 11.5. Trường hợp biến empty trong runtime

Trong `env/dev.env`, `FEATURE_FLAG=` được đặt rỗng. Do dùng:

```yaml
FEATURE_FLAG: "${FEATURE_FLAG:-disabled}"
```

container sẽ nhận `FEATURE_FLAG=disabled` theo model. Dù service env file có `FEATURE_FLAG=from-runtime-file`, giá trị từ `environment` vẫn ưu tiên.

Nếu thay toán tử thành `${FEATURE_FLAG-disabled}`, giá trị explicit empty sẽ được giữ; đây là ví dụ cần phân biệt **unset** và **empty**. Không thay toán tử chỉ để xóa một warning mà chưa xác định semantics nghiệp vụ.

## 12. Lab C — kiểm tra đường dẫn khi overlay nằm trong thư mục con

### 12.1. Path nào thực sự được mount?

Trong `overlays/compose.dev.yaml`:

```yaml
volumes:
  - type: bind
    source: ./config/dev.txt
    target: /etc/checker/settings.txt
    read_only: true
    bind:
      create_host_path: false
```

Trên CLI:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml config
```

Kỳ vọng source đã resolve trỏ tới:

```text
<absolute-path-to-lab>/config/dev.txt
```

không phải:

```text
<absolute-path-to-lab>/overlays/config/dev.txt
```

Ký hiệu `<absolute-path-to-lab>` chỉ là placeholder minh họa. Đường dẫn thật có thể khác giữa Linux/macOS/Windows/Docker Desktop và môi trường CI; phải đọc output trên máy của bạn.

### 12.2. Thử lỗi missing bind source mà không đụng dữ liệu thật

Trong **chính file overlay lab**, tạm đổi `source` từ:

```diff
-        source: ./config/dev.txt
+        source: ./config/not-existing.txt
```

Trước tiên chạy `config`. Một số phiên bản vẫn xuất model hợp lệ vì **không nhất thiết stat bind source trong giai đoạn này**. Khi thử `up`, Docker Engine có thể từ chối bind mount do `create_host_path: false`:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml config --quiet

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml up -d --wait checker
```

Lệnh `up` ở tình huống này **được kỳ vọng thất bại** vì source file không tồn tại, dù `config` có thể đạt.

**Sửa đúng:** Khôi phục `source: ./config/dev.txt` đã có thật, **không** tạo thư mục `not-existing.txt` để ép lệnh qua và không bỏ `create_host_path: false`. Sau đó chạy lại `config` trước khi start.

### 12.3. Vì sao không dùng cú pháp bind ngắn để thử lỗi?

Ví dụ:

```yaml
volumes:
  - ./config/not-existing.txt:/etc/checker/settings.txt
```

Với tương thích lịch sử của short syntax, source host chưa tồn tại có thể bị **tạo nhầm thành thư mục**. Nếu container kỳ vọng mount một file, bạn có thể nhận lỗi “not a directory” hoặc trạng thái host path bị biến đổi ngoài ý muốn.

Trong bài tập chẩn đoán, long syntax với `create_host_path: false` giúp giữ lỗi **rõ và không tạo thêm host directory**.

### 12.4. Cùng target, source khác

Base dùng `config/base.txt`; overlay dùng `config/dev.txt`; cả hai mount vào `/etc/checker/settings.txt`. Trong model cuối, mount ở overlay tại cùng target sẽ thay source của base theo quy tắc uniqueness của mount target.

**Không phải** Compose mount hai file vào cùng target theo thứ tự, rồi app đọc “file nào may mắn đến trước”. Đọc model cuối và khi chạy, inspect `.Mounts` để chứng minh source thực.

### 12.5. Thay working directory làm lệnh không tìm thấy env file

Giả sử bạn đứng ở thư mục cha `workspace/` và gọi:

```bash
docker compose --env-file env/dev.env \
  -f compose-diagnostics-lab/compose.yaml \
  -f compose-diagnostics-lab/overlays/compose.dev.yaml \
  config
```

`--env-file env/dev.env` có thể được tìm **từ `workspace/`** thay vì `compose-diagnostics-lab/`. Kết quả là lỗi thiếu env file, mặc dù `compose.yaml` được tìm đúng.

Cách khắc phục:

- Chạy từ **đúng thư mục lab** và dùng `--env-file env/dev.env`.
- Hoặc chỉ định đường dẫn env file rõ ràng theo working directory mới, ví dụ `--env-file compose-diagnostics-lab/env/dev.env`.
- Chạy lại `config` và so đường source bind đã resolve.

Không sửa `env_file: ./runtime/app.env` trong service chỉ để chữa lỗi **CLI `--env-file`** — đó là hai cơ chế khác nhau.

## 13. Lab D — quan sát runtime sau khi model đã hợp lệ

### 13.1. Khởi động checker với đúng bộ tham số

Đảm bảo file overlay đã **khôi phục source hợp lệ** `./config/dev.txt`, rồi chạy từ thư mục lab:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  up -d --wait checker

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml ps

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  logs --tail=50 checker
```

`--wait` chờ container running/healthy theo healthcheck được khai báo. Nếu CLI không hỗ trợ `--wait`, dùng `up -d checker` và theo dõi `ps`, `logs`, `inspect` để xác nhận health trước khi kết luận.

### 13.2. Output log dự kiến

```text
run_mode=from-cli-env
checker_label=dev-team
feature_flag=disabled
runtime_color=blue
base_only=from-base
DEVELOPMENT-SETTINGS
```

Tại sao output này hữu ích?

- `RUN_MODE` xác nhận nội suy theo CLI env file, không lấy `RUN_MODE` từ service env file.
- `FEATURE_FLAG=disabled` chứng minh `:-` đã dùng fallback khi env file có empty value.
- `RUNTIME_COLOR=blue` chứng minh service `env_file` đã cấp biến cho container.
- `base_only=from-base` chứng minh mapping merge không làm mất key base.
- `DEVELOPMENT-SETTINGS` chứng minh mount đã chọn source overlay, không phải `BASE-SETTINGS`.

Nếu một dòng khác kỳ vọng, không mặc định do Docker cache; hãy so **mô hình cuối, runtime environment và mount source**.

### 13.3. Kiểm tra file và env trong container mà không dump toàn bộ secrets

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  exec -T checker cat /etc/checker/settings.txt

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  exec -T checker sh -c \
  'printf "RUN_MODE=%s FEATURE_FLAG=%s RUNTIME_COLOR=%s\n" "$RUN_MODE" "$FEATURE_FLAG" "$RUNTIME_COLOR"'
```

Lệnh `exec` đọc một vài biến **không nhạy cảm của lab**; với ứng dụng thật, không dùng `env`/`printenv` để in tất cả secrets ra CI log.

### 13.4. Inspect đường dẫn mount và healthcheck thật

Bash/zsh:

```bash
cid="$(docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml ps -q checker)"

docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
```

PowerShell:

```powershell
$cid = docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml ps -q checker
docker inspect --format '{{json .Mounts}}' $cid
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' $cid
```

Trong `.Mounts`, đọc cả **Source**, **Destination**, **Type** và **RW**. Mong đợi mount bind có source kết thúc bằng `config/dev.txt`, destination `/etc/checker/settings.txt`, và `RW=false` vì đã cấu hình read-only.

**Không chỉ xem `Destination`.** Nếu source không đúng nhưng target đúng, ứng dụng vẫn có thể đọc một file hoàn toàn khác môi trường dự định.

### 13.5. Khi thay YAML nhưng container chưa áp dụng

Bạn sửa một biến ở overlay rồi chỉ chạy:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml restart checker
```

`restart` khởi động lại **container hiện có**, không tự recreate container để cập nhật environment/mount/ports từ YAML mới. Vì vậy runtime có thể vẫn chứa biến/mount cũ dù `config` đã in model mới.

Để áp dụng thay đổi:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml up -d checker
```

Compose sẽ so config và hội tụ/recreate khi cần. Sau đó so container ID, `exec` và `inspect`. Với thay đổi image/build, cần thêm `pull` hoặc `build` đúng pipeline, không kỳ vọng `restart` tự thay image.

## 14. Tạo một lỗi YAML có chủ đích và phân biệt với lỗi path

### 14.1. Tạo một file **riêng để thử cú pháp**

Không làm hỏng file lab đã chạy tốt, tạo `overlays/compose.bad.yaml`:

```yaml
services:
  checker:
    environment:
      DEBUG: Error: invalid syntax
```

Một giá trị mapping không quote chứa `: ` ở đây là ví dụ cố ý **sai YAML**. Hãy chạy **chỉ `config`**:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.bad.yaml \
  config --quiet
```

Kỳ vọng một lỗi YAML parser có nhắc vị trí/đoạn token, **không** phải lỗi Docker không mount được file. Sửa:

```yaml
services:
  checker:
    environment:
      DEBUG: "Error: invalid syntax"
```

Sau đó `config --quiet` có thể pass vì cấu trúc hợp lệ. Giá trị `DEBUG` ở đây chỉ minh họa quotes, **không** phải biến debug dùng trong lab chính.

### 14.2. Một file YAML hợp lệ nhưng Compose model sai

File `overlays/compose.schema-bad.yaml`:

```yaml
services:
  - checker:
      image: busybox:1.36
```

YAML parser có thể đọc thành list, nhưng Compose yêu cầu `services` là mapping. Chạy:

```bash
docker compose -f overlays/compose.schema-bad.yaml config --quiet
```

Kỳ vọng lỗi ở tầng schema/model. Đừng vội thêm `-p` hoặc xóa named volume; lỗi này có thể thấy mà không đụng Engine.

### 14.3. Một file đúng parser/model nhưng có thể lỗi ở runtime

File overlay có:

```yaml
services:
  checker:
    volumes:
      - type: bind
        source: ./config/not-existing.txt
        target: /etc/checker/settings.txt
        read_only: true
        bind:
          create_host_path: false
```

Nó có thể qua `config --quiet` nhưng fail ở `up` do file host thiếu. Đây là **lỗi source path ở runtime**, không phải lỗi thụt lề. Hãy so sự khác biệt giữa ba loại lỗi để chọn bước chẩn đoán đúng.

## 15. Mở rộng: build context, Dockerfile, secrets và network

### 15.1. `build.context` không tồn tại

Ví dụ:

```yaml
services:
  api:
    build:
      context: ./service-api
      dockerfile: Dockerfile
```

Nếu source `./service-api` sai đường dẫn, `config` có thể in một path hợp lệ về hình thức nhưng `build` thất bại vì directory/Dockerfile không tồn tại hoặc không nằm trong build context mong đợi.

Kiểm tra:

- `build.context` sau path resolution.
- `dockerfile` được giải quyết theo quy tắc build context của Dockerfile reference.
- `.dockerignore` có loại bỏ file cần `COPY` không.
- Docker CLI đang dùng đúng Docker context và build platform không.

**Đừng đồng nhất `config` pass với Dockerfile có thể build.** Build cần filesystem, daemon và image registry thật.

### 15.2. `env_file` service không được tìm thấy

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime/missing.env
```

Compose có thể báo không đọc được env file trong lúc xử lý `config` hoặc tạo service tùy phiên bản/cờ dùng. Kiểm tra đường dẫn theo **base Compose file**, không theo project folder do người viết suy đoán. Nếu file thực sự không bắt buộc, có các kiểu khai báo tùy phiên bản hỗ trợ `required: false`; nhưng đừng làm optional một file chứa biến vận hành bắt buộc chỉ để tránh lỗi.

### 15.3. Path secret file đã nội suy nhưng source không có

```yaml
secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"
```

Hai bước khác nhau:

1. `DB_PASSWORD_FILE` **được đặt** → Compose nội suy đường dẫn.
2. File tại đường dẫn đã resolve **tồn tại, đúng loại và có quyền đọc** trên môi trường Docker Engine/Compose.

Một lỗi ở bước (2) không được chữa bằng cách hard-code password trong YAML. Dùng secret manager/CI provisioning và kiểm tra nguồn file an toàn, không in nội dung secret.

### 15.4. File path đúng nhưng container vẫn không kết nối DB

Với app và DB cùng Compose project:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"

  db:
    image: postgres:16-alpine
```

Đây là mẫu minh họa, không phải stack chạy hoàn chỉnh. Trong một container, `localhost` chỉ chính container đó; app cần gọi `db:5432` qua Compose network nếu hai service dùng chung network phù hợp.

Nếu YAML và env đúng mà kết nối vẫn lỗi:

- Xem `docker compose ps -a` và `logs db`.
- Kiểm tra service có cùng network, DNS tên service và credential.
- Kiểm tra `pg_isready`, healthcheck và schema/migration.
- Không dùng host-published port làm mặc định cho kết nối nội bộ giữa hai container.

### 15.5. Lỗi file tạm ở runtime không phải lỗi path source

Một ứng dụng `read_only: true` có thể crash khi ghi `/tmp` hoặc `/run` nếu chưa có tmpfs/writable mount. Đây là **quyền ghi filesystem của container**, không phải đường dẫn của `--env-file`. Kiểm tra `.Mounts`, user UID/GID và logs; không tạo writable bind mount vào cả `/etc` hoặc `/app` để che lỗi.

## 16. Quy trình điều tra có thứ tự: không sửa theo phỏng đoán

### Bước 1. Ghi lại command và môi trường đang dùng

Trước khi sửa, xác định:

```bash
docker compose version
docker context show
```

Ghi lại:

- Working directory và đúng tên các file `-f` theo thứ tự.
- Project name thực sự và giá trị profile (nếu có).
- `--env-file`, các biến shell cần thiết, có hay không có `.env`/`COMPOSE_FILE`.
- Docker Engine là local hay remote, hệ điều hành host nào.
- Service/command đang lỗi: `config`, `build`, `up`, `exec`, migration hay request nghiệp vụ.

Không xuất toàn bộ environment/secret vào ticket. Nếu cần chứng minh một biến là empty/unset, ghi **trạng thái** thay vì giá trị nhạy cảm.

### Bước 2. Thu thông báo lỗi đầu tiên, không chỉ đoạn cuối

Lỗi YAML thường có số dòng/cột; lỗi schema chỉ key/model; lỗi mount có đường source/target; lỗi health có container name và trạng thái. Nếu xem log sau khi lệnh đã chạy, giữ thời điểm phát sinh và service liên quan.

Với file YAML nhiều trăm dòng, hãy xác định **lỗi đầu tiên được parser báo**, xem những dòng gần đó, đặc biệt dòng **ngay trước**. Một dấu hai chấm/dấu nháy thiếu ở dòng trước có thể khiến parser báo lỗi ở dòng sau.

### Bước 3. Validate model trước khi chạm Engine

Từ đúng thư mục lab:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --quiet
```

Nếu lỗi, phân loại:

- Parser: sửa indent, mapping/list, quotes, ký tự đặc biệt.
- Schema: sửa field/kiểu dữ liệu/khai báo resource.
- Interpolation: sửa nguồn biến, required/default syntax, escape `$$`.
- File env phục vụ config: sửa `--env-file` hoặc `env_file` đúng loại/path.

**Không chạy `down --volumes` để chữa lỗi `config`.** Khi model chưa tạo container, xóa data là thao tác không liên quan và nguy hiểm.

### Bước 4. Đọc model cuối, không đọc một file rời

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json
```

Đặc biệt kiểm tra:

| Nhóm | Vì sao quan trọng |
| --- | --- |
| `services.*.image/build` | Image/build context/version khác dự kiến có thể làm runtime khác |
| `environment` và `env_file` | Biến nào vào container? Empty hay fallback? File nào đã cấp? |
| `ports` | Cổng nào được publish, có vô tình giữ mapping base/dev không? |
| `volumes` | Loại mount, source đã resolve, target, RW/RO, đường dẫn có thật? |
| `secrets/configs` | Nguồn được resolve và service nào nhận mount? |
| `networks` | Service có cùng network, tên nào được dùng để truy cập? |
| `healthcheck` | Probe đo điều gì, có bị file override thay test/interval không? |
| `depends_on` | Chờ started, healthy hay completed successfully? |
| `profiles` | Service definition có trong model nhưng có được kích hoạt khi `up` không? |

### Bước 5. Kiểm tra filesystem host và quyền

Khi thấy bind mount/build context/secret path:

1. Đọc đường **source sau resolve** từ `config`.
2. Xác định host của Docker Engine. Với Docker Desktop hoặc remote daemon, không suy rằng path local giống path của daemon.
3. Kiểm tra source tồn tại, đúng kiểu file/directory, owner/permissions/symlink.
4. Kiểm tra target trong image có là file/directory phù hợp, và có mount khác che target không.
5. Không tự tạo mới/chown/xóa nội dung đang chứa DB/secrets chỉ để xử lý một lỗi path.

### Bước 6. Chỉ khi model/path hợp lý mới tạo container

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  up -d --wait checker
```

Nếu fail lúc này, lệnh đã đi vào tầng Docker Engine/runtime. Xem `ps -a`, `logs`, `inspect`, image, mounts, health và host port availability tùy trường hợp.

### Bước 7. Kiểm chứng chức năng, không chỉ `running`

Một container có thể running trước khi service ready. Một healthcheck có thể pass dù cấu hình môi trường không đúng. Vì vậy:

- Với lab, kiểm tra nội dung file `DEVELOPMENT-SETTINGS` và các giá trị env.
- Với API, gọi endpoint thật và kiểm tra response.
- Với database, chạy query schema/fixture và kiểm tra quyền.
- Với CI test runner, bắt đúng exit code test; không coi exit code của `up -d` là kết quả nghiệp vụ.

### Bước 8. Chỉ cleanup sau khi thu bằng chứng

Trước `down`, thu logs và output kiểm tra liên quan. Với sự cố dữ liệu, ghi nhận volume name/mount source trước khi recreate hoặc xóa container. Không dùng `down --volumes` như thao tác debug mặc định.

## 17. Bảng lỗi thường gặp và cách phân biệt nguyên nhân

| Triệu chứng/thông báo | Lớp lỗi | Cần kiểm tra | Cách sửa hợp lý |
| --- | --- | --- | --- |
| `mapping values are not allowed` | YAML parser | Colon-space, quotes, indent | Quote giá trị chứa `: `, sửa dòng được báo |
| `did not find expected key` | YAML parser | Key trước đó, tab, quote/list sai | Kiểm tra dòng trước và cấu trúc indent |
| `services must be a mapping` | Compose schema | `services` đang là list/null | Chuyển sang mapping theo service name |
| Field không được chấp nhận | Compose schema/version | Tên/kiểu field, Compose CLI version | Sửa field hoặc nâng CLI khi cần tính năng mới |
| `required variable is missing` | Interpolation | `${X:?}`, shell, `--env-file` | Cấp nguồn biến hợp lệ, không xóa guard |
| Warning biến unset → blank | Interpolation | Biến typo hay thật sự optional? | Dùng `:-` hoặc cấp biến rõ, không bỏ qua warning vô điều kiện |
| `invalid interpolation format` | Interpolation | Ký tự `$`, shell script trong command | Escape `$$` khi muốn container shell xử lý |
| Model có giá trị từ shell thay vì file | Env precedence | Shell exported var có ưu tiên | Làm sạch/kiểm soát shell hoặc dùng session riêng |
| Value empty thay vì fallback | Unset/empty | `${X-default}` vs `${X:-default}` | Chọn toán tử đúng semantics |
| Biến trong `env_file` không xuất hiện | Runtime env/model | Trùng key trong `environment`, path sai | Đọc output cuối và precedence |
| `--env-file` không tìm được file | CLI path | Working directory, path CLI | Chạy ở đúng folder hoặc truyền path rõ |
| Service `env_file` không tìm được file | Model path | Base Compose file/path resolution | Sửa `env_file:` đúng đường và tồn tại |
| File override không có tác dụng | File selection | Thiếu `-f`, sai order, `COMPOSE_FILE` | Dùng đúng bộ file cho config/up |
| Port bị publish thêm | Merge | `ports` là unique sequence, không phải list replace tự động | Xem model, dùng override/reset đúng version hoặc chuyển port vào overlay |
| Volume đọc dữ liệu khác | Merge/path/project | Cùng target đổi source, project name khác | Inspect `.Mounts`, giữ volume cũ khi điều tra |
| `bind source path does not exist` | Host filesystem/runtime | Source đã resolve có tồn tại? | Sửa đường dẫn; tránh auto-create host path |
| `not a directory` khi mount | Host/container path type | File bị tạo thành directory hoặc target không khớp | Kiểm tra source/target type, không xóa tùy tiện |
| `port is already allocated` | Docker runtime/host | Process/container khác giữ host IP/port | Đổi mapping hoặc giải phóng đúng port |
| `exec` thấy env cũ sau sửa YAML | Lifecycle | Chỉ restart container cũ | Dùng `up` để recreate với model mới |
| `health: unhealthy` nhưng process chạy | Runtime/app | Probe sai URL, file/path/permission, readiness | Xem health log và app log, sửa probe/nguyên nhân |
| `localhost:5432` không đến DB khác | Docker network | Container localhost không phải DB service | Dùng `db:5432` trên network chung |
| `config` pass nhưng build fail | Build/filesystem | Context/Dockerfile/COPY/.dockerignore/registry | Kiểm tra đúng build inputs, không sửa schema bừa |
| CI pass local nhưng fail runner | Environment/path/state | Host path cá nhân, env source, volume cũ, image cache | Build từ checkout, project/fixture/secret riêng |
| Secret vô tình hiện trong log | An toàn thông tin | `config`/`inspect env`, log debug | Thu hồi quyền, hạn chế output, rotate nếu lộ |

**Đọc bảng theo hướng “bằng chứng → tầng → hành động”, không theo hướng “cứ gặp lỗi thì thêm `restart: always`”.** Restart policy có thể tạo vòng lặp crash và che log nguyên nhân.

### 17.1. Phân biệt lỗi Compose CLI với lỗi của ứng dụng

Ví dụ hai thông báo:

```text
services must be a mapping
```

và:

```text
FATAL: database files are incompatible with server
```

Thông báo đầu thuộc mô hình Compose; không có lý do liên quan tới volume database. Thông báo sau là lỗi do tiến trình PostgreSQL khi khởi chạy, có thể do image major mới không tương thích data directory cũ. Không “sửa” bằng cách thay `PG_VERSION`, xóa volume hoặc thay YAML theo phỏng đoán; cần kế hoạch database migration/backup riêng.

### 17.2. Khi nào phải xem `docker inspect`?

Nếu model `config` đã đúng nhưng runtime sai:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  ps -a
```

Lấy container ID rồi xem:

```bash
cid="$(docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml ps -q checker)"

docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{.State.ExitCode}}' "$cid"
docker inspect --format '{{.State.Error}}' "$cid"
```

Nếu container đã bị xóa hoặc chưa được tạo do lỗi mount, `ps -q` có thể trống và `inspect` sẽ thất bại; lúc đó xem output `up`, `ps -a` và các file host. `State.Error` rỗng không có nghĩa ứng dụng không lỗi; đọc app logs và `ExitCode` riêng.

## 18. Phòng ngừa trong CI: fail sớm, ít làm lộ dữ liệu

### 18.1. Cấu trúc preflight tối thiểu

Trong pipeline có Compose base + CI overlay riêng, thứ tự thường là:

```text
Checkout commit xác định
       |
       v
Cấp env file/secret file từ CI secret store
       |
       v
Chọn project name duy nhất và Docker context
       |
       v
docker compose config --quiet (đúng base + CI)
       |
       v
Kiểm tra field quan trọng trong model JSON (không in secrets)
       |
       v
Kiểm tra đường dẫn source/secret/build context
       |
       v
Build/pull, up --wait và test job
       |
       v
Thu exit code + logs, cleanup đúng project
```

Không dùng output config từ **dev overlay** để xác nhận CI. Một file dev có thể thêm host ports và bind mounts; nếu pipeline nạp cả base+dev+CI, cấu hình cuối có thể vẫn giữ các phần dev đó.

### 18.2. Bắt lỗi model trong CI

Ví dụ minh họa shell ở một repository có `compose.yaml`, `compose.ci.yaml` và `env/ci.env`:

```sh
#!/bin/sh
set -eu

: "${CI_PROJECT:?CI_PROJECT is required}"

docker compose -p "$CI_PROJECT" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  config --quiet

# Chỉ đi tiếp khi model hợp lệ và source files đã được cấp.
# Sau đó build/up/test theo đúng tập file/biến của lệnh config.
```

Trong đoạn script:

- `set -eu` giúp lệnh `config` fail thì job dừng trước khi tạo container.
- `CI_PROJECT` phải là tên hợp lệ, duy nhất và được kiểm soát; với pipeline thật cần validate/sanitize giá trị từ runner.
- Trong **file shell script thực** như đoạn trên, dùng `$CI_PROJECT` (một dấu `$`) để shell bên ngoài container mở rộng biến. Nếu chuyển **nội dung shell command vào trường `command:` của Compose YAML**, khi đó phải dùng `$$CI_PROJECT` để tránh Compose CLI nội suy trước. Hai ngữ cảnh khác nhau, không nên copy nguyên biểu thức escape giữa chúng.

Đoạn script trên chỉ thực hiện bước **validate model**; nó không tự build, chạy test hoặc cleanup. Với pipeline thật, cần thêm project ID đã sanitize, cấp file secret từ runner, test exit code và quy trình dọn đúng tài nguyên.

### 18.3. Kiểm tra JSON mà không dump toàn bộ model

Nếu CI có `jq` và service `api`, có thể kiểm tra vài invariant không nhạy cảm, ví dụ:

```bash
docker compose -p ci-example \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  config --format json |
  jq -e '
    .services.api != null
    and ((.services.api.ports // []) | length == 0)
    and ((.services.api.volumes // []) | length == 0)
  '
```

Đây là ví dụ **tùy chọn**, không phải lệnh chạy trên lab BusyBox vì lab không có service `api`. Nếu model có secrets trong environment, output JSON đã được truyền tới pipeline `jq` trong cùng job dù không in; quản lý process/log/artifact và quyền runner phù hợp.

### 18.4. Giữ exit code của test, không để cleanup che lỗi

Một pipeline nên coi:

```bash
docker compose ... up -d
```

chỉ là bước **dựng service**, không phải integration test đã pass. Với test job hữu hạn, dùng `docker compose run --rm test` hoặc luồng phù hợp, capture exit code của job, thu logs rồi cleanup.

**Không** dùng `down --volumes` nếu project có database dữ liệu thật hoặc resource chia sẻ. Việc cleanup phải kiểm tra project name và ownership, đặc biệt khi CI jobs chạy song song.

### 18.5. Chia sẻ lỗi mà không chia sẻ secret

Khi mở ticket, thông tin có ích gồm:

- Lệnh đã chạy với tên file và thứ tự (loại bỏ token).
- Compose version, Docker context và OS.
- Đoạn YAML **đã ẩn mọi giá trị nhạy cảm**, vẫn giữ indent/key/type liên quan.
- Thông báo lỗi đầu tiên có timestamp/dòng/cột.
- Field cuối bị sai từ `config` (chỉ trích xuất giá trị không nhạy cảm).
- Runtime status, mount type/path đã xử lý ẩn thông tin riêng, health/log của service liên quan.

Tránh đính kèm nguyên `.env`, secret files, `docker inspect .Config.Env` hoặc file dump database. Nếu đã lỡ lộ token/password, cần thực hiện rotation và xử lý sự cố theo chính sách.

## 19. Bài tập thực hành tự kiểm tra

### Câu 1. Sai indent hay sai image?

Cho:

```yaml
services:
  api:
  image: nginx:stable-alpine
```

Vì sao lỗi xuất hiện trước khi pull image?

**Đáp án:** `image` bị đặt ngang cấp với `api`, nên cấu trúc Compose model sai. Sửa indent để `image` thuộc service. Không cần thay image tag hoặc kiểm tra registry trước.

### Câu 2. Parser YAML và Compose schema có giống nhau?

```yaml
services:
  - api:
      image: nginx:stable-alpine
```

**Đáp án:** Không. Cú pháp này có thể parse thành list hợp lệ theo YAML, nhưng `services` của Compose cần mapping. `config --quiet` phát hiện ở tầng model.

### Câu 3. Biến empty và toán tử `:-`

File env có `FEATURE_FLAG=` (empty). Compose dùng `${FEATURE_FLAG:-disabled}`. Giá trị cuối là gì?

**Đáp án:** `disabled`, vì `:-` dùng fallback khi biến unset hoặc set thành chuỗi rỗng.

### Câu 4. Biến empty và toán tử `-`

Cùng file env có `FEATURE_FLAG=` nhưng Compose dùng `${FEATURE_FLAG-disabled}`. Giá trị cuối?

**Đáp án:** Chuỗi rỗng, vì toán tử `-` chỉ dùng fallback khi biến **không được đặt**.

### Câu 5. Shell ghi đè env file

`env/dev.env` đặt `RUN_MODE=development`; shell export `RUN_MODE=staging`. Compose có `RUN_MODE: "${RUN_MODE:-dev}"`. Mong đợi?

**Đáp án:** `staging` theo biến shell có ưu tiên trong trường hợp này. Cần kiểm tra môi trường gọi Compose và output `config`.

### Câu 6. Vì sao service `env_file` không thắng?

`runtime/app.env` có `RUN_MODE=from-service-file`, service `environment` lại khai báo `RUN_MODE: "${RUN_MODE:-base}"`. Tại sao container dùng giá trị khác?

**Đáp án:** `environment` của service ưu tiên hơn key trùng từ `env_file`. Chẩn đoán bằng model cuối và runtime env đã chọn, không xóa env file tùy tiện.

### Câu 7. Dấu `$` trong `command`

Trong Compose YAML có lệnh shell `echo "$USER"`. Bạn muốn shell **trong container** mở rộng `USER` thay vì Compose nội suy từ host. Làm gì?

**Đáp án:** Dùng `echo "$$USER"` trong **Compose YAML**. Nếu viết một shell script `.sh` chạy ngoài YAML, dùng cú pháp shell bình thường `$USER`.

### Câu 8. Overlay đặt trong thư mục con

Base là `compose.yaml` ở root; overlay là `overlays/compose.dev.yaml` và có source `./config/dev.txt`. Khi chạy `-f compose.yaml -f overlays/compose.dev.yaml` từ root, source thường dựa vào đâu?

**Đáp án:** Dựa trên base/project directory theo quy tắc nhiều `-f`, không mặc nhiên dựa vào `overlays/`. Xác nhận bằng đường dẫn đã resolve trong `docker compose config`.

### Câu 9. `--env-file` chạy từ thư mục khác

Developer đứng ở parent folder, chỉ định `-f project/compose.yaml` nhưng vẫn dùng `--env-file env/dev.env`. Compose không tìm thấy env file. Sửa gì?

**Đáp án:** Path của `--env-file` thuộc ngữ cảnh working directory của CLI. Dùng `--env-file project/env/dev.env` hoặc chạy lệnh từ project folder. Không nhầm với service `env_file`.

### Câu 10. Bind source sai kiểu

Ứng dụng mong `/etc/app/config.yaml` là file, nhưng host source thiếu và short syntax tự tạo nhầm source thành directory. Lỗi nào có thể xuất hiện và khắc phục?

**Đáp án:** Có thể gặp lỗi kiểu `not a directory` hoặc mount target mismatch. Dùng source file tồn tại đúng loại và long syntax `create_host_path: false`; kiểm tra dữ liệu trước khi xóa một host path vừa bị tạo.

### Câu 11. Vì sao `config` pass nhưng `up` fail?

`config --quiet` đạt, nhưng `up` báo `port is already allocated`. Có phải YAML parser sai?

**Đáp án:** Không. `config` không bind host port; Docker Engine kiểm tra xung đột khi tạo container. Kiểm tra host address/port và container/process khác, thay mapping hoặc dừng đúng owner có kiểm soát.

### Câu 12. Source volume nào được sử dụng?

Base có mount `data_a:/var/lib/app`; overlay có `data_b:/var/lib/app`. Nếu không thấy dữ liệu cũ, có chắc `data_a` đã bị xóa không?

**Đáp án:** Không. Mount cùng target có thể bị thay source theo merge; dữ liệu cũ có thể vẫn nằm trong named volume khác. Kiểm tra `config`/`inspect .Mounts` và volume thực trước khi xử lý dữ liệu.

### Câu 13. Đổi YAML nhưng chỉ restart

`docker compose config` hiển thị `APP_MODE=ci`, nhưng `exec printenv APP_MODE` trong container vẫn là `dev`. Vì sao?

**Đáp án:** Container có thể chưa recreate để nhận environment mới. `restart` không áp model YAML mới. Chạy `up -d` đúng bộ tham số, kiểm tra container ID và runtime.

### Câu 14. DB healthy nhưng bảng không tồn tại

`pg_isready` trả thành công, API query báo `relation does not exist`. Có nên sửa indent của `depends_on` cho đến khi hết lỗi?

**Đáp án:** Không nếu model đã hợp lệ. Healthcheck kết nối không chứng minh init/migration/seed đã hoàn tất. Kiểm tra schema, init logs, migration job, volume/DB được dùng, rồi sửa nguyên nhân tương ứng.

### Câu 15. Lệnh nào nên chạy trước?

Một stack chứa PostgreSQL production đang lỗi `required variable is missing`. Bạn có nên chạy `docker compose down --volumes` để “reset cấu hình” không?

**Đáp án:** Tuyệt đối không. Đây là lỗi nội suy biến trước khi container có thể được tạo đúng. Dùng `config --quiet`, kiểm tra nguồn biến và không động vào volume database.

## 20. Checklist chẩn đoán trước khi thay đổi stack

- [ ] Tôi biết đúng `SERVICE_NAME`/bối cảnh module và service thực sự đang lỗi, không sửa theo tên folder suy đoán.
- [ ] Tôi ghi nhận working directory, Docker context, Compose version và project name trước khi thử lệnh.
- [ ] Tôi xác định đúng danh sách `-f` và **thứ tự file**; không kiểm tra base rồi chạy base+overlay.
- [ ] Tôi phân biệt parser YAML với Compose schema và lỗi runtime.
- [ ] Tôi kiểm tra **spaces, indent, mapping/list, colon/quotes, duplicate keys** của YAML.
- [ ] Tôi không coi một file parse được là đủ bảo đảm model Compose hợp lệ.
- [ ] Tôi biết nguồn nội suy biến là shell, `.env` hay `--env-file` nào.
- [ ] Tôi phân biệt **unset** và **empty**, dùng `:-`/`-`/`:?` đúng semantics.
- [ ] Tôi escape `$$` đúng khi command trong Compose YAML phải để shell container xử lý biến.
- [ ] Tôi phân biệt CLI `--env-file` với service `env_file` và `environment` runtime.
- [ ] Tôi không in bí mật từ `config`/`inspect`/logs lên ticket hoặc CI artifacts công khai.
- [ ] Tôi chạy `docker compose config --quiet` trước `up`.
- [ ] Tôi đọc `config` hoặc `--format json` để kiểm tra **giá trị cuối sau merge**.
- [ ] Tôi xem full `ports` để phát hiện port được thêm chứ không bị thay.
- [ ] Tôi xem source **và** target của `volumes`, kể cả mount type và RW/RO.
- [ ] Tôi biết path trong overlay không mặc nhiên lấy thư mục của overlay làm base.
- [ ] Tôi phân biệt đường dẫn của `--env-file` ở CLI và đường dẫn `env_file` trong model.
- [ ] Tôi kiểm tra host bind source tồn tại, đúng kiểu, có quyền đọc và nằm ở đúng Docker Engine host.
- [ ] Tôi ưu tiên `create_host_path: false` cho file bind bắt buộc để tránh tạo nhầm directory host.
- [ ] Tôi không nhầm named volume `data` với bind mount `./data`, không vội kết luận dữ liệu bị xóa.
- [ ] Tôi chỉ dùng `ps`/`logs`/`inspect` sau khi model hợp lệ và biết lệnh đã tới tầng runtime.
- [ ] Tôi không dùng `restart` để kỳ vọng áp environment/volume/port/image mới.
- [ ] Tôi kiểm tra readiness và dữ liệu nghiệp vụ, không chỉ `running` hoặc `pg_isready`.
- [ ] Tôi không xóa/format/chown volume chứa dữ liệu chỉ để xử lý lỗi YAML hoặc path.
- [ ] Tôi thu bằng chứng cần thiết trước cleanup và giữ exit code thật của bước test CI.

## 21. Dọn lab đúng phạm vi và tổng kết

### 21.1. Dọn service checker không xóa dữ liệu khác

Sau khi hoàn thành, trong đúng thư mục `compose-diagnostics-lab/` và khi chắc chắn `diag-yaml-lab` thuộc về bạn:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  ps -a

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  logs --tail=30 checker

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  down
```

Lab này không khai báo named volume, không có database và không cần `down --volumes`. Những file `config/*.txt`, `env/*.env`, `runtime/app.env` trên host được giữ nguyên.

Nếu trong lúc làm bài bạn đã thay `source` của overlay thành một file sai, hãy **khôi phục `./config/dev.txt` trước khi chạy lệnh dọn** để mọi thao tác tham chiếu cùng model dự kiến. Không dùng cleanup như một cách chữa missing-file hoặc nhầm project.

### 21.2. Cần chứng minh được điều gì?

| Bằng chứng | Kết luận |
| --- | --- |
| Lỗi colon-space xuất hiện ở `config` | Parser YAML bị sai; chưa liên quan Docker runtime |
| `services` dạng list bị từ chối | YAML parse được nhưng model Compose sai |
| `CHECKER_LABEL` thiếu gây fail trước `up` | `:?` giúp phát hiện biến bắt buộc |
| `RUN_MODE` đổi theo CLI env/shell | Interpolation phụ thuộc nguồn và ưu tiên |
| `FEATURE_FLAG` empty thành `disabled` | Toán tử `:-` có hiệu lực với empty |
| `RUNTIME_COLOR=blue` vào container | `env_file` của service cấp runtime environment |
| Source mount cuối là `config/dev.txt` | Overlay thay mount cùng target, path resolve theo base |
| `create_host_path: false` làm missing bind source bị từ chối | Không tạo nhầm host directory để che lỗi |
| `config` đạt nhưng runtime mount fail | Model hợp lệ chưa chứng minh host source/mount thực tế hợp lệ |
| `inspect .Mounts` và `exec cat` cho cùng file | Runtime đã áp dụng đúng mount dự kiến |

**Ghi nhớ:** Chẩn đoán Compose theo thứ tự **cú pháp YAML → Compose schema → nội suy biến → merge nhiều file → đường dẫn đã resolve → Docker Engine/runtime → kiểm thử ứng dụng**. Dùng `docker compose config --quiet` để fail sớm và `docker compose config`/`--format json` để đọc **model cuối**. Phân biệt `--env-file` của CLI với `env_file`/`environment` của service, **unset** với **empty**, file path host với container target, và config dự kiến với container thực tế. Khi đã tới runtime, dùng `ps`, `logs`, `inspect` và test nghiệp vụ để tìm bằng chứng. Không bao giờ biến một lỗi YAML hoặc đường dẫn thành lý do xóa volume dữ liệu đang có.
