# Phân biệt merge của YAML với merge của mô hình Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Ghép và tái sử dụng cấu hình  
> **Bài học:** Phân biệt merge của YAML với merge của mô hình Compose

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **YAML anchor/alias/merge key `<<`** với **quy tắc ghép mô hình Compose khi dùng nhiều file `-f`**.
2. Dự đoán kết quả khi một mapping, scalar hoặc sequence bị khai báo nhiều lần qua các lớp cấu hình.
3. Biết YAML merge key chỉ ghép **mapping ở mức khóa trực tiếp**, không deep-merge một mapping lồng nhau theo cách trực giác; biết cách dùng anchor lồng nhau có chủ đích.
4. Giải thích việc Compose merge `environment` theo tên biến, `command`/`entrypoint`/`healthcheck.test` theo quy tắc thay thế đặc biệt và các cấu trúc như `ports`/`volumes` theo quy tắc duy nhất của resource.
5. Dùng `docker compose -f ... -f ... config` để xem cấu hình cuối, tránh suy đoán bằng cách đọc mỗi file riêng.
6. Nhận diện ảnh hưởng của **thứ tự file**, **nội suy biến theo từng file**, **đường dẫn tương đối**, và các YAML tag đặc biệt `!reset`/`!override` do Compose hỗ trợ.
7. Dựng hai file Compose chạy cùng Python HTTP API, PostgreSQL và probe, có network, named volume, secret, healthcheck, rồi xác minh cả cấu hình lẫn hành vi runtime.
8. Review cấu hình dev/test/CI mà không vô tình mở thêm host ports, thay mount dữ liệu hoặc làm lộ secrets.

## 1. Hai cơ chế cùng tên “merge” nhưng hoạt động ở hai tầng khác nhau

Giả sử nhóm dùng Docker Compose để khai báo một stack nhiều container. File gốc có API, database và mạng; một file dev bổ sung cổng host để lập trình viên truy cập. Trong từng file, nhóm lại dùng YAML anchors để tránh lặp `restart`, `networks` và `environment`.

Có **hai cơ chế riêng**:

- **YAML merge:** parser đọc `&anchor`, `*alias` và merge key `<<` **bên trong cùng tài liệu YAML**. Nó xây dựng những mapping trong một file; không biết Docker service là gì.
- **Compose model merge:** khi đọc **nhiều file Compose** bằng các cờ `-f`, Compose kết hợp những đối tượng như `services`, `networks`, `volumes`, `environment`, `ports` theo các quy tắc **của Compose Specification**, không đơn thuần là YAML `<<`.

Ví dụ một dòng:

~~~yaml
# Một file duy nhất: YAML merge
x-common: &common
  restart: unless-stopped

services:
  api:
    <<: *common
    image: nginx:1.27-alpine
~~~

Khác với:

~~~bash
# Hai file khác nhau: Compose model merge
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

**Câu hỏi xác định tầng:** dấu `<<` có đang ghép mapping trong file hay Compose đang ghép **các mô hình sau khi đọc từng file**? Nếu không phân biệt, bạn dễ dự đoán sai giá trị cuối cùng hoặc vô tình mở rộng quyền truy cập.

## 2. Luồng xử lý: YAML → nội suy → Compose merge → model hiệu lực

Ở mức khái niệm, đối với các file Compose đã chọn:

~~~mermaid
flowchart TD
    A["compose.yaml"] --> YA["Đọc YAML: alias / anchor / <<"]
    B["compose.dev.yaml"] --> YB["Đọc YAML: alias / anchor / <<"]
    YA --> IA["Nội suy biến trong file A"]
    YB --> IB["Nội suy biến trong file B"]
    IA --> M["Compose merge theo thứ tự -f"]
    IB --> M
    M --> C["Mô hình Compose cuối"]
    C --> V["docker compose config"]
    C --> U["docker compose up"]
~~~

Một số chi tiết thực thi có thể được tối ưu ở cấp parser, nhưng đây là thứ tự tư duy quan trọng:

1. Anchor/alias/YAML merge được giải quyết trong phạm vi tài liệu mà chúng xuất hiện.
2. **Nội suy biến diễn ra với từng file trước khi merge** theo quy tắc Compose.
3. Compose áp dụng quy tắc merge **đặc thù cho model** từ file trước tới file sau.
4. `docker compose config` trình bày cấu hình cuối đã được chuẩn hóa; `up` dùng cấu hình đó để tạo/chạy các container.

**Hệ quả 1:** anchor khai báo ở `compose.yaml` không thể được gọi bằng `*anchor` trực tiếp từ `compose.dev.yaml` như thể hai file là một tài liệu YAML duy nhất.

**Hệ quả 2:** một giá trị trong file override có thể được nội suy **trước** khi Compose so sánh nó với giá trị từ file gốc. Không nên nghĩ Compose ghép text thô rồi mới thay biến một lần ở cuối.

**Hệ quả 3:** kết quả `docker compose config` là chuẩn để đối chiếu ý định cấu hình, nhưng **không chứng minh runtime đã kết nối DB, có secret đúng hay chạy healthcheck thành công**.

## 3. YAML anchor, alias và merge key `<<`

### 3.1. Ba ký hiệu quan trọng

| Ký hiệu | Vai trò | Ví dụ |
| --- | --- | --- |
| `&name` | Định nghĩa anchor cho một YAML node | `&common` |
| `*name` | Tham chiếu lại node đã được định nghĩa trong cùng tài liệu | `*common` |
| `<<` | Merge một hoặc nhiều **mapping** vào mapping hiện tại | `<<: *common` |

Ví dụ:

~~~yaml
x-service-defaults: &service-defaults
  restart: unless-stopped
  networks:
    - backend
  init: true

services:
  api:
    <<: *service-defaults
    image: nginx:1.27-alpine

  worker:
    <<: *service-defaults
    image: alpine:3.21
    command: ["sleep", "3600"]

networks:
  backend: {}
~~~

Sau khi YAML parser giải quyết merge key, cả `api` và `worker` có những khóa `restart`, `networks` và `init` theo mapping được thừa hưởng. Compose không cần hiểu định nghĩa anchor: nó nhìn thấy những service đã có thuộc tính.

`x-service-defaults` là **extension field** của Compose. Những trường có tiền tố `x-` hữu ích để chứa mẫu YAML tái sử dụng mà không biến nó thành một service thực sự.

### 3.2. YAML merge là **shallow merge**, không deep merge

Xem ví dụ sau:

~~~yaml
x-defaults: &defaults
  restart: unless-stopped
  environment:
    APP_MODE: development
    LOG_LEVEL: info
    FEATURE_X: "true"

services:
  api:
    <<: *defaults
    image: nginx:1.27-alpine
    environment:
      LOG_LEVEL: debug
~~~

Khi gặp `environment` được khai báo trực tiếp trong `api`, YAML merge key **không tự đi vào mapping lồng bên trong** để thêm `APP_MODE` và `FEATURE_X`. Nó chỉ biết rằng `api.environment` đã có giá trị riêng, nên mapping của key đó được chọn thay cho mapping được thừa hưởng.

Nếu không có một giai đoạn Compose file merge khác, `api.environment` cuối của tài liệu trên chỉ có:

~~~yaml
environment:
  LOG_LEVEL: debug
~~~

**Đây là lỗi thường gặp:** người viết tưởng `<<: *defaults` là deep merge nên nghĩ `APP_MODE`/`FEATURE_X` vẫn có.

### 3.3. Muốn reuse mapping lồng nhau, anchor mapping đó riêng

~~~yaml
x-default-env: &default-env
  APP_MODE: development
  LOG_LEVEL: info
  FEATURE_X: "true"

x-defaults: &defaults
  restart: unless-stopped
  networks:
    - backend

services:
  api:
    <<: *defaults
    image: nginx:1.27-alpine
    environment:
      <<: *default-env
      LOG_LEVEL: debug

networks:
  backend: {}
~~~

Bây giờ `api.environment` có:

~~~yaml
environment:
  APP_MODE: development
  LOG_LEVEL: debug
  FEATURE_X: "true"
~~~

Vì `<<: *default-env` nằm **ngay bên trong mapping environment**, nó kế thừa các khóa `APP_MODE` và `FEATURE_X` tại tầng đó; `LOG_LEVEL: debug` trực tiếp ghi đè giá trị kế thừa.

### 3.4. YAML `<<` không nối sequence

Ví dụ:

~~~yaml
x-defaults: &defaults
  ports:
    - "127.0.0.1:8080:80"

services:
  web:
    <<: *defaults
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8081:80"
~~~

Kết quả của YAML merge trong file này là **chỉ còn port 8081** ở `web.ports`. Không phải cả 8080 và 8081.

Tại sao? `ports` là một **giá trị sequence** thuộc một key trong mapping; YAML merge ở mức mapping chỉ chọn giá trị của key `ports`, **không ghép hai list**.

Hãy giữ ví dụ này trong đầu khi sang Compose model merge: **hai file Compose có thể cho kết quả khác**.

### 3.5. Giới hạn của anchor/alias

- Anchor có phạm vi **một tài liệu YAML**, không qua nhiều file `-f`.
- Tham chiếu alias thường cần anchor đã được khai báo ở vị trí parser có thể nhận diện trước đó.
- Anchor chỉ là kỹ thuật tái sử dụng node YAML, không tự tạo phụ thuộc service, không cấp secret và không publish port.
- Các cấu trúc phức tạp có nhiều anchor dễ làm review khó; đừng “DRY” mọi dòng đến mức không đọc được cấu hình hiệu lực.
- Merge key `<<` có nguồn gốc từ quy ước YAML merge, được các parser Compose thông dụng hỗ trợ; không nên giả định **mọi YAML parser thuần YAML 1.2** đều xử lý merge key giống nhau.

## 4. Compose model merge: cùng service qua nhiều file `-f`

Giả sử `compose.yaml`:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    command: ["python", "-m", "http.server", "8000"]
~~~

Và `compose.dev.yaml`:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
      TRACE_REQUESTS: "true"
    command: ["python", "-u", "-m", "http.server", "8000"]
~~~

Lệnh:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Compose nhận ra hai đối tượng `services.api` cùng tên rồi **merge thuộc tính** của chúng. Cấu hình API cuối có:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: debug
      TRACE_REQUESTS: "true"
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
~~~

Đây là **đoạn rút gọn để minh họa**; `docker compose config` có thể in thêm giá trị mặc định, trường chuẩn hóa hoặc cách hiển thị khác tùy phiên bản.

Điểm quan trọng:

- `APP_MODE` từ file gốc **được giữ**, vì override không sửa key này.
- `LOG_LEVEL` thành `debug`, vì file sau đặt lại cùng key.
- `TRACE_REQUESTS` được thêm.
- `command` được **thay thế toàn bộ**, không tạo một list gồm command cũ cộng command mới.

Ở tầng YAML trong từng file, không hề có `<<`. Đây hoàn toàn là **Compose model merge**.

## 5. Các quy tắc merge của Compose cần nhớ

Theo mô hình Compose, ghép nhiều file không thể rút gọn thành “file sau luôn thay toàn bộ đối tượng file trước”. Hãy tách theo loại thuộc tính.

| Loại trong model Compose | Quy tắc thường gặp | Ví dụ |
| --- | --- | --- |
| **Scalar** | Giá trị ở file sau thay giá trị cùng đường dẫn ở file trước | `image`, `restart`, `user` |
| **Mapping** | Merge theo từng key; key trùng lấy giá trị sau | `environment`, `labels` |
| **Sequence thông thường** | Ghép các mục, thường nối thêm từ file sau | `dns`, `dns_search` và một số danh sách |
| **`command`, `entrypoint`, `healthcheck.test`** | **Ngoại lệ:** thay toàn bộ giá trị cũ bằng giá trị mới, dù biểu diễn dưới dạng list hoặc string | Command Python của API |
| **Sequence có khóa duy nhất theo resource** | Merge dựa trên khóa định danh riêng; mục trùng có thể được kết hợp/thay thuộc tính thay vì nối thêm đơn giản | `ports`, `volumes`, `secrets`, `configs` ở service |
| **Reset/override chủ động** | Dùng YAML tag Compose `!reset` hoặc `!override` khi cần thay cách merge mặc định | Xóa hết ports hoặc thay list |

**Cẩn thận với câu “sequence luôn append”:** nó đúng như quy tắc cơ bản, nhưng những resource có khóa duy nhất và các ngoại lệ `command`/`entrypoint`/`healthcheck.test` cần phân tích riêng.

### 5.1. Mapping `environment` ghép theo tên biến

File gốc:

~~~yaml
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      FEATURE_FLAG: "false"
~~~

File override:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
      NEW_FLAG: "true"
~~~

Kết quả:

~~~yaml
environment:
  APP_MODE: base
  LOG_LEVEL: debug
  FEATURE_FLAG: "false"
  NEW_FLAG: "true"
~~~

Khác với **YAML `<<` shallow merge**, Compose model merge áp dụng quy tắc mapping giữa **các file** tại `services.api.environment`.

Nếu bạn dùng YAML anchors tạo ra mapping `environment` trong mỗi file, việc anchor đã được giải quyết **không ngăn** Compose tiếp tục merge mapping giữa hai file.

### 5.2. `command` và `entrypoint` là ngoại lệ thay thế

Gốc:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "echo base; sleep 3600"]
~~~

Override:

~~~yaml
services:
  worker:
    command: ["sh", "-c", "echo dev; sleep 3600"]
~~~

Kết quả dùng **command thứ hai**, không chạy cả hai lệnh ở hai file. Tương tự, `entrypoint` được thay theo ngữ nghĩa override.

Điểm liên quan tới vận hành: nếu đổi `entrypoint` của image trong file dev, **CMD mặc định từ image** và ngữ nghĩa command có thể bị ảnh hưởng. Luôn kiểm tra model cuối, rồi kiểm tra tiến trình/PID 1 ở runtime nếu bài toán có graceful shutdown.

### 5.3. `healthcheck.test` thay toàn bộ lệnh probe

Gốc:

~~~yaml
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "print('base probe')"]
      interval: 10s
      timeout: 3s
      retries: 3
~~~

Override:

~~~yaml
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "print('dev probe')"]
      interval: 5s
~~~

Compose giữ các thuộc tính healthcheck không bị ghi đè như `timeout`/`retries`, nhưng `test` là lệnh probe **mới**, không phải một list nối thêm từng token.

Đừng đổi `retries` để che một `test` đã bị override sai; kiểm tra output `docker compose config` và `State.Health.Log` của container thực tế.

### 5.4. `ports`: khóa duy nhất không chỉ là target port

Với các resource port, Compose dùng khóa duy nhất có các thành phần tương ứng **host IP, target, published port và protocol**. Điều này dẫn tới tình huống đáng chú ý.

Gốc:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
~~~

Override:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8081:8000"
~~~

Hai mapping có **published host port khác nhau**, nên chúng không phải một mục duy nhất theo khóa port. Compose có thể giữ **cả cổng host 8080 và 8081** trong mô hình cuối.

Điều này **khác** ví dụ YAML `<<` tại mục 3.4, nơi sequence bên trong mapping được thay toàn bộ.

Không nên thêm file override chỉ chứa port mới rồi mặc định cho rằng port cũ đã bị đóng. Điều đó có thể tạo thêm bề mặt truy cập ngoài ý muốn.

### 5.5. `volumes` ở service: đường dẫn target rất quan trọng

Gốc:

~~~yaml
services:
  api:
    volumes:
      - source_a:/data

volumes:
  source_a: {}
~~~

Override:

~~~yaml
services:
  api:
    volumes:
      - source_b:/data

volumes:
  source_b: {}
~~~

Hai mount có cùng **target `/data`**. Với quy tắc uniqueness cho service volumes, cấu hình này không đơn thuần tạo hai mount cạnh tranh cùng target. Nguồn cuối cùng cần xác minh là `source_b` theo kết quả merge tương ứng.

Tương tự với secrets/configs gắn vào service, **target** là thành phần quan trọng của khóa duy nhất. Luôn đọc model cuối và `docker container inspect .Mounts` trước khi kết luận dữ liệu còn nguyên.

**Cảnh báo dữ liệu:** đổi nguồn từ `source_a` sang `source_b` có thể khiến ứng dụng thấy thư mục trống và khởi tạo database mới, dù `source_a` cũ vẫn còn trong Docker Engine. Đừng chạy `down -v` để “dọn” trước khi xác định mount nào đang chứa dữ liệu cần giữ.

## 6. Thứ tự file: file sau có quyền thay đổi model trước

Các lệnh sau **không tương đương**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

~~~bash
docker compose -f compose.dev.yaml -f compose.yaml config
~~~

Ở các scalar hoặc mapping key trùng nhau, file **đến sau** có thể lấy quyền ưu tiên. Với những list được append, đổi thứ tự còn làm thay đổi thứ tự mục.

### 6.1. Chọn một file nền rồi thêm override theo mục đích

Mẫu thông thường:

~~~text
compose.yaml        → nền tảng service, network, volume, healthcheck
compose.dev.yaml    → host ports, bind source hoặc log mức dev
compose.ci.yaml     → test command, CI-specific config, tách tài nguyên
~~~

Chạy dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
~~~

Chạy CI:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml up -d
~~~

**Không gộp cả dev và CI nếu không có chủ đích**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.ci.yaml config
~~~

Lệnh này tạo **ba lớp**; nếu cả dev và CI đều thêm ports, mounts hoặc environment, model cuối có thể khác xa file CI khi xem riêng.

### 6.2. Tự động dùng file override mặc định khác với cờ `-f` tường minh

Khi không truyền `-f` và dùng quy ước tên file mặc định được Compose hỗ trợ, `compose.override.yaml` có thể được Compose nạp cùng `compose.yaml`. Tuy nhiên khi bạn truyền danh sách `-f` tường minh, hãy xem **chính danh sách đó** là nguồn cấu hình đang dùng.

Đừng khẳng định một override đã được nạp chỉ vì file tồn tại trên đĩa. Cách xác minh:

~~~bash
docker compose config
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Và đối chiếu hai model.

### 6.3. Đường dẫn tương đối trong nhiều file

Khi dùng nhiều file Compose bằng `-f`, các đường dẫn tương đối của tài nguyên trong các file thường được giải quyết dựa trên thư mục của **file Compose nền/đầu tiên**, không phải độc lập theo thư mục chứa từng override. Có các cơ chế khác như `include` với quy tắc path riêng; không áp dụng máy móc quy tắc `-f` cho mọi cơ chế.

Ví dụ:

~~~text
project/
├── compose.yaml
├── overrides/
│   └── compose.dev.yaml
└── src/
~~~

Nếu trong `overrides/compose.dev.yaml` có `./src:/app` khi gọi `-f compose.yaml -f overrides/compose.dev.yaml`, hãy kiểm tra model cuối và đảm bảo ý định là `project/src`, **không tự suy là `project/overrides/src`**.

Lỗi nguồn bind path sai có thể dẫn tới file “biến mất”, thư mục rỗng bị tạo hoặc build context không đúng. Dùng `docker compose config` để xem path đã được chuẩn hóa.

## 7. Nội suy biến: diễn ra trước khi merge nhiều file

Giả sử shell có `APP_MODE=ci` và cấu hình:

File gốc:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-base}"
      BASE_ONLY: "yes"
~~~

File override:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-dev}"
~~~

Khi Compose nội suy từng file, cả hai biểu thức `${APP_MODE:-...}` có thể trở thành `ci`. Sau đó Compose merge mapping `environment` theo key; giá trị cuối của `APP_MODE` là `ci`.

Nếu shell không đặt `APP_MODE` và không có nguồn interpolation khác, file gốc thành `base`, override thành `dev`, và do file sau ghi đè cùng key, model cuối là `dev`.

### 7.1. Kết quả theo ba tình huống

| Shell/nguồn nội suy | File nền sau nội suy | File dev sau nội suy | APP_MODE cuối |
| --- | --- | --- | --- |
| Không đặt `APP_MODE` | `base` | `dev` | **dev** |
| `APP_MODE=ci` | `ci` | `ci` | **ci** |
| `APP_MODE=""`, dùng `:-` | `base` | `dev` | **dev** |

Bảng giả định không có nguồn khác như `.env` hoặc `--env-file` cấp giá trị `APP_MODE`; nếu chúng tồn tại, phải xét quy tắc ưu tiên nội suy riêng.

### 7.2. File `.env` không phải service `env_file`

- `.env` mặc định và tham số CLI `--env-file` chủ yếu cung cấp biến cho **nội suy mô hình Compose**.
- `env_file` đặt bên trong một service nạp các biến cho **môi trường container**.
- Không phải cứ có `APP_MODE=ci` trong `.env` là mọi container tự nhận biến đó.
- Nếu model cuối có `environment.APP_MODE` với biểu thức nội suy, giá trị sẽ được đưa vào container vì cấu hình **chủ động tham chiếu biến**.

Kiểm tra nguồn nội suy:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --environment
~~~

Kiểm tra model cuối:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Không in toàn bộ output này vào CI logs nếu có biến nhạy cảm.

### 7.3. Nội suy per-file làm “giá trị rỗng” đáng lưu ý

File override có thể khai báo:

~~~yaml
services:
  api:
    environment:
      API_URL: "${API_URL}"
~~~

Nếu `API_URL` không được cấp, Compose có thể cảnh báo và nội suy ra chuỗi rỗng theo trường hợp áp dụng. Chuỗi rỗng đó sau merge có thể **ghi đè** một giá trị hợp lệ từ file nền.

Nếu biến thực sự bắt buộc, dùng dạng fail-fast:

~~~yaml
environment:
  API_URL: "${API_URL:?API_URL must be provided}"
~~~

Đừng chỉ tăng retry của ứng dụng để đối phó với một biến nội suy sai.

## 8. `!reset` và `!override`: khi không muốn merge mặc định

Một số tình huống cần **xóa hoặc thay toàn bộ** cấu hình cũ, chứ không merge theo quy tắc thông thường.

### 8.1. `!reset` để xóa thuộc tính

Ví dụ file nền có:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:8080:8000"
~~~

Override:

~~~yaml
services:
  api:
    ports: !reset []
~~~

Ý định: xóa danh sách ports đã thừa hưởng. Để xóa mapping/scalar theo ngữ cảnh, Compose cũng hỗ trợ dạng reset tương ứng như `!reset null`.

`!reset` là **YAML tag đặc thù của Compose merge**, không phải cú pháp merge key `<<` thuần YAML.

### 8.2. `!override` để thay hẳn thay vì append/merge

Ví dụ:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8090:8000"
~~~

Ý định: khi ghép với file nền có ports cũ, **danh sách ports mới thay thế danh sách cũ**.

**Yêu cầu phiên bản:** `!override` được hỗ trợ ở Docker Compose **2.24.4 trở lên**. Nếu máy CI hoặc đồng đội dùng plugin cũ hơn, `docker compose config` có thể báo không hiểu tag. Đừng dùng tag này khi chưa chốt minimum Compose version và kiểm tra trên runner thật.

### 8.3. Cách chọn

| Nhu cầu | Gợi ý |
| --- | --- |
| Thêm một host port mới trong dev | Khai báo `ports` trong override, rồi kiểm tra model cuối |
| Bỏ mọi host port của file nền | `ports: !reset []` khi Compose hỗ trợ |
| Thay toàn bộ ports bằng một danh sách khác | `ports: !override [...]` khi Compose đủ mới |
| Override một biến môi trường | `environment.KEY: new-value`, vì mapping merge theo key |
| Thay command | Khai báo `command` mới, vì đây là ngoại lệ replace |
| Chỉ thay `healthcheck.interval` | Đặt `healthcheck.interval` mới; các thuộc tính khác được giữ theo quy tắc mapping |
| Thay toàn bộ mount data directory | Cực kỳ thận trọng; kiểm tra uniqueness theo target và nguồn dữ liệu trước khi chạy |

**Đừng dùng `!reset`/`!override` chỉ để tránh đọc quy tắc merge.** Hai tag này giúp diễn đạt ý định rõ, nhưng độ tương thích và an toàn dữ liệu vẫn quan trọng.

## 9. Lab có thể chạy: YAML merge **và** Compose merge trong cùng stack

Bài thực hành có hai file Compose, một Python HTTP API tối giản, PostgreSQL và một container probe. Mục tiêu chính là **quan sát model cuối**, sau đó chạy ứng dụng để kiểm tra biến runtime và endpoint.

### 9.1. Cấu trúc thư mục

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.dev.yaml
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục trước khi điền các file.

Bash/Zsh:

~~~bash
mkdir -p compose-merge-lab/secrets
cd compose-merge-lab
printf '%s' 'local-demo-password-only' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-merge-lab\secrets | Out-Null
Set-Location compose-merge-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-password-only',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
~~~

Mật khẩu trên **chỉ dùng cho lab**. Không commit secrets hoặc đưa chúng vào environment/log công khai. File Compose sẽ dùng biến `POSTGRES_PASSWORD_FILE` để image PostgreSQL đọc file secret được mount.

### 9.2. File nền `compose.yaml`

~~~yaml
name: compose_merge_lab

x-common-service: &common-service
  restart: unless-stopped
  networks:
    - backend

x-common-env: &common-env
  APP_TIER: demo
  LOG_LEVEL: info
  SHARED_FLAG: "true"

services:
  api:
    <<: *common-service
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    environment:
      <<: *common-env
      ROLE: api
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

  probe:
    <<: *common-service
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *common-env
      ROLE: probe

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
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
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Phân tích YAML merge trước khi xét file dev:

- `x-common-service` định nghĩa mapping dùng chung với `restart` và `networks`.
- `api` và `probe` cùng kế thừa mapping bằng `<<: *common-service`.
- `x-common-env` là mapping riêng cho biến môi trường.
- `api.environment` và `probe.environment` dùng `<<: *common-env` để kế thừa `APP_TIER`, `LOG_LEVEL` và `SHARED_FLAG`, sau đó mỗi service thêm `ROLE`.
- `db` không tham chiếu anchor để tránh đưa biến không liên quan vào PostgreSQL.
- `api` không publish port ra host trong file gốc; `probe` có thể gọi `api:8000` nhờ cả hai cùng `backend`.
- `db` có secret, named volume và healthcheck; API được điều phối khởi động sau khi DB healthy. HTTP server demo **không sử dụng DB trực tiếp**; DB minh họa các tài nguyên tích hợp.
- Các giá trị `APP_TIER`/`LOG_LEVEL` chỉ là environment của container; Python `http.server` không dùng các biến này để thay hành vi. Ta kiểm tra bằng `printenv`.

### 9.3. File override `compose.dev.yaml`

~~~yaml
services:
  api:
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    environment:
      LOG_LEVEL: debug
      TRACE_REQUESTS: "true"
    ports:
      - "127.0.0.1:8088:8000"
    healthcheck:
      interval: 5s

  probe:
    environment:
      APP_TIER: development
~~~

Ở đây **không có YAML `<<`**. File dev chỉ chứa những phần nó muốn thay/bổ sung bằng **Compose model merge**:

- API `command` được **thay toàn bộ** (thêm `-u`).
- `LOG_LEVEL` thay `info` thành `debug`; `TRACE_REQUESTS` được thêm.
- `APP_TIER=demo`, `SHARED_FLAG=true` và `ROLE=api` từ file nền vẫn còn.
- API có thêm một port publish `127.0.0.1:8088:8000`.
- Healthcheck API có `interval=5s` nhưng vẫn giữ `test`, `timeout`, `retries` từ file nền.
- Probe đổi riêng `APP_TIER` thành `development`; `LOG_LEVEL=info` và các key khác được giữ.
- `db`, network, named volume và secret tiếp tục thuộc model sau merge.

### 9.4. Xem model riêng file nền

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
~~~

Khi chỉ dùng file nền, service `api` chưa có host published port từ ví dụ. Trên Docker network, `probe` vẫn có thể gọi API qua `api:8000` nếu container đã chạy.

### 9.5. Xem model sau khi ghép hai file

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Đối chiếu phần `services.api` của output thực tế với bảng kỳ vọng:

| Thuộc tính API | Sau khi ghép |
| --- | --- |
| `image` | `python:3.12-alpine` |
| `restart` | `unless-stopped` |
| `networks` | Có `backend` |
| `environment.APP_TIER` | `demo` |
| `environment.LOG_LEVEL` | **debug** |
| `environment.SHARED_FLAG` | `"true"` |
| `environment.ROLE` | `api` |
| `environment.TRACE_REQUESTS` | `"true"` |
| `command` | Có `python -u -m http.server ...`; không cộng thêm command cũ |
| `ports` | Publish `127.0.0.1:8088` tới cổng container `8000` |
| `healthcheck.interval` | **5s** |
| `healthcheck.timeout` | **3s** |
| `healthcheck.retries` | **3** |
| `healthcheck.test` | Vẫn là probe HTTP từ file nền |

Các thuộc tính này là **kết quả dự kiến theo model**, còn cách `config` trình bày số, chuỗi và danh sách có thể được chuẩn hóa.

### 9.6. Vì sao không dùng anchor từ file nền trong file dev?

Cách viết sau **không hợp lệ** nếu `*common-env` chỉ được khai báo ở `compose.yaml`:

~~~yaml
# compose.dev.yaml — KHÔNG DÙNG
services:
  api:
    environment:
      <<: *common-env
      LOG_LEVEL: debug
~~~

Alias không tìm thấy anchor trong **cùng tài liệu** của file dev. Cách đúng trong lab là **không lặp anchor**: chỉ khai báo `environment.LOG_LEVEL` ở file dev, và để **Compose merge** giữ lại các biến còn lại từ file nền.

Đây là lợi ích thực tế của việc hiểu hai tầng merge: không cần cố truy cập alias xuyên file.

### 9.7. Khởi động stack dev

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
docker compose -f compose.yaml -f compose.dev.yaml ps
~~~

Đợi DB/API đạt healthcheck. Nếu Compose plugin hỗ trợ:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --wait
~~~

Nếu không, quan sát `ps`/`logs` cho tới khi API healthy.

Kiểm tra HTTP từ host Linux/macOS:

~~~bash
curl -fsS http://127.0.0.1:8088/
~~~

Trên PowerShell:

~~~powershell
Invoke-WebRequest http://127.0.0.1:8088/
~~~

Kỳ vọng thấy trang liệt kê thư mục của `python -m http.server` và status HTTP thành công. Đây không phải API production; ứng dụng đơn giản chỉ giúp chứng minh port và command có hiệu lực.

### 9.8. Quan sát biến runtime

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv APP_TIER
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv LOG_LEVEL
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv SHARED_FLAG
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv TRACE_REQUESTS
docker compose -f compose.yaml -f compose.dev.yaml exec probe printenv APP_TIER
docker compose -f compose.yaml -f compose.dev.yaml exec probe printenv LOG_LEVEL
~~~

Kỳ vọng theo thứ tự:

~~~text
demo
debug
true
true
development
info
~~~

Đây là minh họa **môi trường được truyền vào container**, không phải dấu hiệu rằng HTTP server Python tự bật debug tracing.

### 9.9. Kiểm tra kết nối network nội bộ không cần host port

Trong container `probe` (Alpine có công cụ BusyBox), gọi:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec probe wget -qO- http://api:8000/
~~~

`probe` và `api` cùng `backend` nên gọi theo service name và **cổng container 8000**. Không dùng `api:8088` — 8088 là **host published port**.

Bỏ port publish ở dev override sẽ làm host không còn đường `127.0.0.1:8088`, nhưng container cùng network vẫn gọi `api:8000` nếu listener/network không đổi.

### 9.10. Đối chiếu healthcheck và mount

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30 db
docker compose -f compose.yaml -f compose.dev.yaml ps -q db
~~~

Có thể lấy container ID thật rồi inspect `.Mounts`:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

`pgdata` là named volume của project, không bị sửa bởi file dev. Nếu bạn dự định thay mount trong file khác, **phải so sánh model cuối và mount runtime** trước khi khởi động DB vì đổi target/source có thể làm database nhìn nhầm dữ liệu.

### 9.11. Dọn stack mà không xóa dữ liệu

Luôn dùng **cùng danh sách `-f` và project name** khi dọn:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

Lệnh này dừng/xóa container và network thuộc project theo ngữ nghĩa Compose, nhưng **mặc định giữ named volume** `pgdata`. Không dùng `down -v` nếu vẫn cần dữ liệu PostgreSQL.

## 10. Bài thử đối chứng: YAML merge khác Compose merge về `ports`

Đây là bài thử suy luận quan trọng nhất, có thể kiểm tra bằng `docker compose config` mà **không cần khởi động**.

### 10.1. Trường hợp A — YAML anchor trong một file

~~~yaml
x-defaults: &defaults
  ports:
    - "127.0.0.1:8080:80"

services:
  web:
    <<: *defaults
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8081:80"
~~~

YAML chọn `ports` trực tiếp của `web`. Kết quả **chỉ có 8081** từ tài liệu này.

### 10.2. Trường hợp B — Compose merge qua hai file

`compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

`compose.dev.yaml`:

~~~yaml
services:
  web:
    ports:
      - "127.0.0.1:8081:80"
~~~

Compose có thể giữ **cả 8080 và 8081**, vì chúng là hai published ports khác nhau. Nếu mục tiêu là **chỉ 8081**, dùng cách ghi đè danh sách theo `!override` của Compose đủ mới, hoặc thiết kế file nền không chứa host port và chỉ publish ở override môi trường.

### 10.3. Kết luận của bài đối chứng

| Thuộc tính | YAML `<<` trong một tài liệu | Compose merge nhiều file |
| --- | --- | --- |
| Phạm vi | Mapping trong cùng YAML document | Compose model qua các file `-f` |
| `ports` khi key bị override | Chọn **list mới**, không nối list | Ghép theo quy tắc Compose; port khác published có thể **cùng tồn tại** |
| `environment` khi có mapping mới ở cùng cấp | **Không tự deep-merge** mapping lồng | **Merge theo từng key môi trường** |
| Alias sang file khác | Không | Không cần alias xuyên file; Compose ghép model |
| Kiểm chứng | Đọc YAML đã resolve hoặc chạy `config` | Chạy `config` với đầy đủ `-f` theo thứ tự |

**Không gọi cả hai là “YAML merge”**: cơ chế sau là một phép hợp nhất semantic có hiểu các khái niệm của Docker Compose.

## 11. Khi nào dùng anchors, override files, `extends` hoặc `include`?

| Cơ chế | Dùng khi | Rủi ro hoặc giới hạn |
| --- | --- | --- |
| YAML anchor/alias/`<<` | Reuse mảnh mapping **trong cùng file** | Shallow merge, alias không xuyên tài liệu |
| `x-*` extension fields | Lưu mẫu cấu hình phục vụ anchors, tool khác | `x-*` không tự là service chạy |
| Nhiều file `-f` | Dev/test/CI cần áp dụng **lớp override lên một mô hình chung** | Thứ tự file, sequence merge và path resolution |
| `extends` | Reuse/điều chỉnh định nghĩa service theo cơ chế Compose | Phải hiểu merge của service và cách tham chiếu file; không thay thế mọi top-level resource |
| `include` | Lắp ghép các Compose application/submodel ở cấp mô-đun | Có ngữ nghĩa path/project và xung đột tài nguyên khác với `-f` |

Bài học này tập trung **so sánh YAML merge và Compose model merge**. `extends` và `include` là công cụ tái sử dụng/lắp ghép nâng cao, không nên gọi chúng là alias YAML.

### 11.1. Quy tắc thiết kế dễ review

- Trong **một file**, dùng anchors cho những cấu hình thật sự giống nhau như logging/restart/networks, nhưng tránh xếp nhiều tầng `<<` làm người đọc không biết khóa nào thắng.
- Giữa **các môi trường**, giữ một file nền chứa topology, named volume, secret và healthcheck; đặt host ports, bind source hoặc log level vào override riêng.
- Mỗi môi trường dùng một **bộ `-f` có thứ tự cố định**, được ghi trong README/script/pipeline.
- Chạy `config --quiet` và review `config` trước `up` khi thay network, ports, volume hoặc secret.
- Tránh copy-paste toàn bộ service vào override nếu chỉ cần sửa vài khóa.
- Với override phải thay toàn list, nêu rõ yêu cầu plugin hỗ trợ `!override`/`!reset`; đừng dựa vào “list sau đè list trước” theo cảm tính.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| YAML parser báo `unknown anchor` | Alias dùng anchor ở file khác hoặc chưa định nghĩa trong cùng tài liệu | Đưa anchor vào đúng file hoặc chỉ override khóa cần thiết |
| Dùng `<<` rồi mất biến môi trường kế thừa | YAML shallow merge: mapping `environment` mới thay mapping cũ | Anchor riêng `environment` và `<<` ở tầng nested |
| Thêm file dev rồi API có hai host ports | Compose ports merge; published port khác nên cùng tồn tại | `docker compose -f ... config`, xét `!override`/`!reset` |
| Override `command` nhưng app không chạy cả command gốc | `command` là ngoại lệ replace | Đọc `services.api.command` trong model cuối |
| Healthcheck dùng probe không mong đợi | `healthcheck.test` bị thay bởi file override | `config` và `docker inspect State.Health.Log` |
| `env_file` có nhiều tệp không như dự kiến | Sequence của `env_file` có thể được ghép theo thứ tự | `config`, kiểm tra file runtime và environment override |
| Biến trong override thành rỗng | Nội suy biến **theo từng file trước merge** | `config --environment`, dùng `:?` cho biến bắt buộc |
| Cấu hình dev sửa luôn dữ liệu DB | Mount volume cùng target bị override sang nguồn khác | `config` và container `.Mounts`; không xóa volume cũ |
| Override file trong thư mục con tìm sai bind path | Đường dẫn tương đối của mô hình nhiều `-f` dựa trên file nền | Kiểm tra path đã normalize trong `config` |
| Có `compose.override.yaml` mà không thấy tác dụng | Đang dùng danh sách `-f` tường minh hoặc file name không được CLI tự chọn | In lại command gọi Compose và chạy `config` |
| `!override` bị báo lỗi tag | Compose plugin chưa hỗ trợ hoặc cú pháp sai | Kiểm tra `docker compose version`, minimum version 2.24.4 |
| `config` đúng nhưng DB không lên | Syntax/model không thay thế runtime check | `ps`, `logs`, volume/secret/healthcheck |
| API vẫn dùng cấu hình cũ sau sửa YAML | Container chưa được áp dụng model mới/tạo lại | `up -d`, `ps`, inspect environment |
| Local chạy đúng, CI mở sai port | Thứ tự `-f`, biến shell, port conflict hoặc khác project | Ghi chính xác command và model cuối trong CI |
| Nhiều job CI đụng named volume | Đặt tên cố định hoặc dùng chung project name | Tách project per job, inspect volumes, không dùng `down -v` tùy tiện |
| Cấu hình ngắn nhưng khó hiểu | Anchor và override quá nhiều tầng | Dùng `config` làm artifact review, đơn giản hóa hierarchy |

### Quy trình chẩn đoán gợi ý

~~~text
Xác định đúng lệnh Compose và thứ tự -f
                  │
                  ▼
Đọc YAML anchors trong từng file (không suy alias xuyên file)
                  │
                  ▼
Kiểm tra biến nội suy bằng config --environment
                  │
                  ▼
docker compose -f ... -f ... config --quiet
                  │
                  ▼
docker compose -f ... -f ... config
                  │
                  ▼
Đối chiếu mapping/sequence/special replacement
                  │
                  ▼
Nếu đã up: inspect .Mounts/.Config/health và test runtime
~~~

Đừng chỉnh từng file rồi chỉ nhìn `docker compose ps`: container đang chạy có thể được tạo từ cấu hình cũ hoặc một tập file khác. Model cuối là đối tượng cần review trước khi kết luận.

## 13. Bảo mật, dữ liệu và tác động vận hành của merge

### 13.1. Host ports là thay đổi bề mặt truy cập

Nếu file nền publish `0.0.0.0:8080:8000` và file dev thêm `127.0.0.1:8081:8000`, việc merge có thể giữ **cả một port rộng và một port chỉ loopback**. Chỉ nhìn port mới 8081 trong file dev có thể khiến bạn tưởng API không còn public.

Review `ports` trong model hiệu lực, chọn quyền truy cập theo nguyên tắc tối thiểu; không dùng `expose` để thay firewall.

### 13.2. Volume target quyết định data thật

Nếu file nền mount `pgdata:/var/lib/postgresql/data` nhưng file override thay bằng bind mount hoặc volume khác tại cùng target, PostgreSQL có thể thấy một data directory khác. Dữ liệu cũ có thể còn trên nguồn trước, nhưng ứng dụng **không còn gắn nó**.

Kiểm tra `.Mounts` của container sau up; không chạy thao tác cleanup phá hủy trước khi tìm được nguồn cũ. Named volume bền vững qua recreate khi vẫn gắn đúng volume, **không phải backup**.

### 13.3. Secrets và environment

Một override có thể vô tình đưa mật khẩu vào `environment` hoặc trỏ `secrets.file` sang file không đúng. Nên:

- Dùng secret mechanism phù hợp với image/runtime; PostgreSQL hỗ trợ `POSTGRES_PASSWORD_FILE`.
- Không in toàn bộ `docker compose config`/`inspect` ra CI logs nếu mô hình chứa giá trị nhạy cảm.
- Phân quyền thư mục file secret trên host/runner.
- Không nhúng secret vào anchors `x-*` như một “mẹo tái sử dụng”: `x-*` có thể bị in ra/được tool khác đọc.
- Không coi `env_file` hoặc `.env` là secret manager.

### 13.4. Healthcheck và thứ tự phụ thuộc

Ghép file có thể thay `healthcheck.test`, interval, timeout hoặc `depends_on`. Một test probe sai có thể làm container `unhealthy` dù ứng dụng còn sống; ngược lại probe quá nông có thể bỏ qua lỗi DB auth.

Review mô hình hiệu lực và runtime `docker compose ps`/`logs`; không tăng `retries` chỉ để che sai khác do merge.

### 13.5. Khả năng tái tạo trong CI

Chạy cùng file tên giống nhau chưa đủ. CI còn cần:

- Cùng **thứ tự `-f`**.
- Cùng version Compose hỗ trợ tags/features đang dùng.
- Cùng nguồn biến nội suy và các file runtime/secrets.
- Cùng image digest/platform khi yêu cầu tái tạo chặt.
- Project name/volume/port không xung đột giữa jobs.
- Bài kiểm tra thực tế cho DB, network, health và data.

Một chiến lược hữu ích là lưu **model sau `docker compose config` đã loại bỏ thông tin nhạy cảm** như một artifact kiểm tra trong code review/CI. Cấu hình cuối không phải log toàn bộ môi trường.

## 14. Checklist trước khi ghép thêm một override file

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đây là YAML merge hay Compose merge? | Có `<<` trong một file hay có nhiều `-f`? |
| Anchor được định nghĩa ở đâu? | Nằm trong cùng tài liệu với alias |
| Mapping lồng có bị thay toàn bộ ở YAML không? | Kiểm tra `environment`, `logging.options`... |
| Thứ tự file đã cố định chưa? | Script/pipeline ghi rõ `-f base -f override` |
| Giá trị nào được nội suy? | `config --environment` đúng nguồn |
| Có biến bị nội suy thành rỗng không? | Xem config; dùng `:?` khi bắt buộc |
| Thuộc tính nào là scalar? | File sau thay giá trị |
| Thuộc tính nào là mapping? | Gộp key, key trùng lấy giá trị sau |
| `command`/`entrypoint`/`healthcheck.test` có bị thay? | Kiểm tra nguyên lệnh/probe cuối |
| Có `ports` mới mà port cũ vẫn tồn tại? | Review toàn bộ host bindings |
| Có volume cùng target nhưng nguồn khác? | Review mount; bảo vệ dữ liệu |
| Có `!reset`/`!override`? | Kiểm tra minimum Compose version |
| Các path trong override có đúng? | `config` đã chuẩn hóa |
| Có secret/env cần che khi debug? | Không in thông tin nhạy cảm |
| Đã chạy `config --quiet` chưa? | PASS |
| Đã review `config` chưa? | Key, lists, healthcheck, network, volume phù hợp |
| Nếu đã chạy stack, runtime có khớp model? | `ps`, `exec`, `inspect`, integration test |
| Cleanup có đúng project và tập file? | Không xóa nhầm volume hoặc project khác |

## 15. Câu hỏi tự kiểm tra và bài tập

**Bài 1 — Nhận diện tầng.** Giải thích sự khác nhau giữa `<<: *common` trong một tệp YAML và `docker compose -f compose.yaml -f compose.dev.yaml config`. Khi nào Compose hiểu khái niệm service/port/volume?

**Bài 2 — YAML shallow merge.** Anchor có `environment: {A: one, B: two}`. Service dùng `<<: *anchor` rồi khai báo `environment: {A: override}`. Sau YAML merge, `B` còn không? Viết cách dùng anchor nested để giữ `B`.

**Bài 3 — Compose mapping merge.** File nền có `environment: {A: one, B: two}`, file dev có `environment: {A: override}`. Kết quả Compose model khác Bài 2 như thế nào? Vì sao?

**Bài 4 — Command replace.** File nền dùng `command: ["python","-m","http.server","8000"]`, file dev dùng `command: ["python","-u","-m","http.server","8000"]`. Compose có chạy hai command nối tiếp không?

**Bài 5 — Healthcheck test.** File nền có `healthcheck.test` và `interval: 10s`; override đổi `test` và `interval: 5s`. `timeout` không khai báo lại có được giữ không? Vì sao?

**Bài 6 — Sequence ports.** File nền có `127.0.0.1:8080:8000`, file override có `127.0.0.1:8081:8000`. Phân tích vì sao hai host ports có thể cùng tồn tại. Đề xuất cách thay hoàn toàn khi dùng Compose đủ mới.

**Bài 7 — Volume uniqueness.** File nền mount `dbdata:/var/lib/postgresql/data`; file override mount `another:/var/lib/postgresql/data`. Điều gì có thể xảy ra với dữ liệu PostgreSQL? Lệnh kiểm tra nào cần chạy trước khi kết luận dữ liệu bị xóa?

**Bài 8 — Anchor xuyên file.** Vì sao `*common-env` trong `compose.dev.yaml` không tìm thấy anchor chỉ có ở `compose.yaml`? Nếu chỉ cần sửa `LOG_LEVEL`, cần viết override thế nào?

**Bài 9 — Nội suy trước merge.** Với `APP_MODE` không được đặt và không có `.env`, file nền dùng `${APP_MODE:-base}`, file override dùng `${APP_MODE:-dev}`. Kết quả cuối là gì? Nếu shell cấp `APP_MODE=ci` thì sao?

**Bài 10 — Thực hành lab.** Tạo hai file ở mục 9. Chạy `config` với chỉ file nền và với cả hai file. Ghi bảng so sánh `LOG_LEVEL`, `APP_TIER`, `ports`, `command`, `healthcheck.interval`.

**Bài 11 — Runtime.** Khởi động lab dev, kiểm tra `printenv` bên trong API và probe, gọi HTTP từ host và từ probe qua `api:8000`. Vì sao cổng 8088 không được dùng giữa hai container cùng network?

**Bài 12 — Thứ tự file.** Đổi thứ tự `-f compose.dev.yaml -f compose.yaml` (chỉ phân tích bằng `config`, không cần `up`). Những key có thể đổi quyền ưu tiên? Tại sao việc đổi file đầu tiên có thể làm path khác dự kiến?

**Bài 13 — `!reset`/`!override`.** Khi nào nên dùng `!reset []`, khi nào dùng `!override`? Điều kiện phiên bản nào quan trọng với `!override`?

**Bài 14 — CI.** Đề xuất một quy trình validate merge trước khi chạy integration tests: file order, interpolation sources, plugin version, config --quiet, review ports/volumes/secrets, rồi test API/DB.

**Bài 15 — Bảo mật.** Vì sao file dev chỉ thêm `127.0.0.1:8081:8000` có thể **không đóng được** host port `0.0.0.0:8080:8000` từ file nền? Nêu biện pháp chặn việc lộ cổng ngoài ý muốn.

**Bài 16 — Chọn công cụ tái sử dụng.** Bạn muốn dùng chung `restart`/`logging` cho ba service **trong cùng file**, và một nơi khác muốn thay host port **riêng CI**. Trường hợp nào nên dùng YAML anchors, trường hợp nào nên dùng file override?

**Bài 17 — Điều tra lỗi.** Sau thêm file override, API `unhealthy` và PostgreSQL xuất hiện như database mới. Nêu hai nhánh chẩn đoán riêng: `healthcheck.test` bị merge sai và `volumes` đổi nguồn/target; không chạy `down -v` trước khi tìm nguồn dữ liệu.

**Tiêu chí hoàn thành:** Bạn có thể nhìn một cấu hình và xác định cơ chế merge đang diễn ra, tính đúng kết quả cho `environment`/`ports`/`command`/`volumes`, dùng `docker compose config` làm bằng chứng, và giải thích tác động thực tế của merge lên port, dữ liệu, secrets, healthcheck và CI.

## Kết luận

**YAML `<<` và Compose multi-file merge là hai tầng khác nhau.** YAML anchor/alias/merge key giúp reuse mapping **trong một tài liệu** và không tự deep-merge giá trị lồng hay nối các sequence. Docker Compose đọc từng file, nội suy biến theo file, sau đó ghép mô hình service theo các quy tắc semantic: scalar thay, mapping ghép theo key, list thường nối, một số resource dùng uniqueness keys, và `command`/`entrypoint`/`healthcheck.test` là các ngoại lệ thay thế. Trong stack nhiều container có network, volume, secret và healthcheck, sự khác biệt này có thể làm đổi cổng host, nguồn dữ liệu hoặc phép kiểm tra sức khỏe. Cách vận hành đáng tin cậy là **giữ thứ tự `-f` tường minh, kiểm tra plugin version, chạy `docker compose config` và xác minh runtime** trước khi coi một override đã an toàn và đúng mục đích.
