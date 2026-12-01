# Kết hợp nhiều tệp Compose bằng `-f` theo thứ tự xác định

## Mục tiêu và bối cảnh

Trong chương **Ghép và tái sử dụng cấu hình** thuộc module **DEVOPS_DOCKER_COMPOSE**, cùng một ứng dụng nhiều container thường được chạy ở các bối cảnh khác nhau: phát triển cá nhân, kiểm thử tích hợp, debug hoặc một môi trường triển khai có ràng buộc riêng. Ta muốn giữ định nghĩa chung của service, network, volume, biến môi trường và healthcheck, nhưng vẫn điều chỉnh được image tag, cổng host, lệnh khởi động và chế độ log mà **không sao chép toàn bộ `compose.yaml`**.

Docker Compose cho phép truyền nhiều file cấu hình bằng các tùy chọn **`-f`** (tên dài `--file`):

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config
~~~

Compose **đọc và ghép các file theo đúng thứ tự đã chỉ định**: file đầu làm cơ sở, file sau bổ sung hoặc ghi đè những giá trị trước đó tùy theo **quy tắc merge của từng trường**. Điều quan trọng là không thể coi việc ghép này như “mọi thuộc tính ở file cuối thắng hoàn toàn”. Một số trường là mapping được hợp nhất theo khóa, một số list cộng dồn và một số list áp dụng khóa duy nhất.

Sau bài học, bạn có thể:

- Dùng nhiều `-f` với một thứ tự tường minh, nhận biết trường hợp không truyền `-f` và file `compose.override.yaml` mặc định.
- Dự đoán cách hợp nhất **scalar, mapping, sequence và tài nguyên có khóa duy nhất**.
- Biết vì sao `command` bị thay thế nhưng `ports` thường **cộng dồn**, và vì sao `volumes` cùng đích mount được ghi đè.
- Sử dụng `!reset` hoặc `!override` khi cần xóa/thay thế hẳn thuộc tính, với lưu ý phiên bản.
- Giải thích quy tắc đường dẫn tương đối dựa trên **file Compose đầu tiên** và cách nội suy biến được thực hiện **trên từng file trước khi merge**.
- Dùng `docker compose config` để kiểm chứng mô hình cuối trước khi `up`.
- Thực hành stack Nginx–Redis–probe với các biến thể base, dev và debug, có healthcheck, volume và kiểm tra truy cập.
- Hạn chế các lỗi do chạy `up` và `down` bằng **tổ hợp file, project name hoặc env khác nhau**.

**Thông điệp chính:** Thứ tự `-f` là một phần của cấu hình triển khai. Hãy lưu lại **đúng danh sách file và thứ tự**, rồi xem kết quả bằng `docker compose ... config` thay vì suy đoán từ từng YAML riêng lẻ.

## 1. `-f` tạo một mô hình Compose duy nhất như thế nào?

Ví dụ có ba file:

~~~text
compose.yaml
compose.dev.yaml
compose.debug.yaml
~~~

Chạy:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config
~~~

Compose lần lượt lấy:

1. **`compose.yaml`** — định nghĩa nền: service, image, network, volume, healthcheck.
2. **`compose.dev.yaml`** — bổ sung/ghi đè cho môi trường phát triển.
3. **`compose.debug.yaml`** — điều chỉnh sau cùng khi cần debug.

~~~mermaid
flowchart LR
    A["1. compose.yaml<br/>Cấu hình gốc"] --> M["Ghép mô hình"]
    B["2. compose.dev.yaml<br/>Thay đổi cho dev"] --> M
    C["3. compose.debug.yaml<br/>Điều chỉnh sau cùng"] --> M
    M --> D["Model Compose cuối cùng"]
    D --> E["docker compose config<br/>kiểm tra"]
    E --> F["docker compose up -d<br/>áp dụng"]
~~~

Cùng ba file nhưng đổi thứ tự:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml -f compose.dev.yaml config
~~~

có thể dẫn đến **mô hình cuối khác**: những trường trùng khóa được ghi đè ở file `dev` (đứng cuối) thay vì `debug`.

Không phải ba file tạo ra ba Compose project hay ba stack độc lập. Chúng được ghép thành **một ứng dụng Compose** trong một lần gọi lệnh. Nếu muốn hai bản sao chạy song song, cần điều chỉnh `-p`, published ports, volume và các tài nguyên dùng chung.

### Tùy chọn `-f` đặt ở đâu?

Cú pháp thông dụng:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

`-f` là **tùy chọn toàn cục của `docker compose`**, nên viết trước lệnh con như `config`, `up`, `ps`, `down`. Hãy dùng một danh sách file nhất quán cho cùng một môi trường.

## 2. Trường hợp không truyền `-f`

Khi không chỉ định `-f`, Compose tìm tệp mặc định (ưu tiên tên chuẩn như `compose.yaml`; còn hỗ trợ một số tên legacy). Với tệp override **`compose.override.yaml`** cùng vị trí phù hợp, Compose có thể tự ghép file base và override theo cơ chế mặc định:

~~~text
compose.yaml
compose.override.yaml
~~~

Lệnh:

~~~bash
docker compose config
~~~

thường sử dụng cả `compose.yaml` và `compose.override.yaml` nếu tìm được đúng theo quy tắc của Compose.

Nhưng:

~~~bash
docker compose -f compose.yaml config
~~~

đã chọn file **một cách tường minh**. Đừng kỳ vọng `compose.override.yaml` luôn được tự ghép tiếp khi bạn đang chỉ định danh sách `-f`.

| Lệnh | Tổ hợp file cần hiểu |
| --- | --- |
| `docker compose config` | Cơ chế tìm file mặc định và override mặc định, theo thư mục/ngữ cảnh CLI |
| `docker compose -f compose.yaml config` | Chỉ file được chỉ định tường minh |
| `docker compose -f compose.yaml -f compose.dev.yaml config` | Base rồi dev |
| `docker compose -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config` | Base → dev → debug |
| `docker compose -f compose.yaml -f compose.debug.yaml -f compose.dev.yaml config` | Base → debug → dev; **có thể ra kết quả khác** |

Dùng một tên file theo vai trò rõ ràng (`compose.dev.yaml`, `compose.test.yaml`, `compose.debug.yaml`) và một lệnh CLI tường minh trong tài liệu dự án sẽ dễ tái tạo hơn việc phụ thuộc hoàn toàn vào cách tìm file mặc định.

Nếu môi trường dùng **`COMPOSE_FILE`** thay vì `-f`, biến đó có thể cung cấp danh sách file. Khi bạn truyền `-f` tường minh trên CLI, danh sách CLI được ưu tiên. Ký tự phân tách nhiều đường dẫn trong `COMPOSE_FILE` phụ thuộc nền tảng, phổ biến là `:` trên Linux/macOS và `;` trên Windows; với tài liệu cần đa nền tảng, nhiều cờ `-f` thường dễ đọc hơn.

## 3. Các quy tắc merge quan trọng

Compose áp dụng quy tắc theo **kiểu cấu hình và ngữ nghĩa của trường**, không chỉ theo hình dạng text YAML ban đầu. Cú pháp ngắn được hiểu theo mô hình chuẩn trước khi áp dụng những quy tắc phù hợp.

### 3.1. Scalar: file sau thay giá trị file trước

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Dev:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
~~~

Với thứ tự `-f compose.yaml -f compose.dev.yaml`, image cuối là `nginx:stable-alpine`. Trường một giá trị như `image` không trở thành danh sách hai image.

Các thuộc tính như `command`, `entrypoint` hoặc `healthcheck.test` cũng có **quy tắc thay thế đặc biệt**: định nghĩa ở file sau **thay cả giá trị trước**, không nối hai lệnh thành một.

Ví dụ:

~~~yaml
# compose.yaml
services:
  probe:
    image: alpine:3.21
    command: ["sh", "-c", "echo base-probe; sleep 3600"]
~~~

~~~yaml
# compose.dev.yaml
services:
  probe:
    command: ["sh", "-c", "echo dev-probe; sleep 3600"]
~~~

Lệnh cuối là `echo dev-probe; sleep 3600`, **không phải** chạy `base-probe` rồi `dev-probe`.

### 3.2. Mapping: hợp nhất theo khóa, khóa trùng lấy file sau

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_ENV: base
      LOG_LEVEL: info
      BASE_ONLY: retained
~~~

Dev:

~~~yaml
services:
  web:
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      DEV_ONLY: added
~~~

Kết quả tương đương:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      BASE_ONLY: retained
      DEV_ONLY: added
~~~

**Không phải** file dev có `environment` thì toàn bộ biến của base bị mất. Những khóa không được khai báo lại được giữ; khóa trùng lấy giá trị của file sau.

Tương tự, các mapping ở `services`, `labels` hoặc các thuộc tính lồng nhau được hợp nhất theo quy tắc thích hợp. Nếu override tạo một **tên service mới**, service mới được bổ sung vào mô hình cuối.

### 3.3. Sequence: thường cộng thêm phần tử

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
~~~

Dev:

~~~yaml
services:
  web:
    ports:
      - "127.0.0.1:18191:80"
~~~

Kết quả cuối có **cả hai published ports**:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
      - "127.0.0.1:18191:80"
~~~

Vì vậy, nếu bạn nghĩ file dev đã “đổi cổng” 18190 thành 18191 thì sẽ sai. Nó **bổ sung** một điểm publish; nếu mục tiêu là chỉ còn 18191, cần chọn cách thay thế danh sách, chẳng hạn `!override` trên bản Compose hỗ trợ.

Các list như `dns`, `env_file` hay `expose` cũng có quy tắc cộng dồn thích hợp. Một số list có loại bỏ bản ghi trùng nhau; không nên áp dụng máy móc câu “mọi list luôn append kể cả trùng” cho toàn bộ cấu trúc Compose.

### 3.4. Ngoại lệ: các tài nguyên có khóa duy nhất

Trong Compose Specification, một số danh sách của service được ghép theo khóa duy nhất:

| Thuộc tính | Khóa dùng để nhận diện mục tương đương | Hệ quả thực tế |
| --- | --- | --- |
| `volumes` | **Đích mount** (`target`) | Mount mới cùng đích có thể thay mount trước |
| `secrets` | **Đích mount** (`target`) | Cùng đích thì được merge theo khóa |
| `configs` | **Đích mount** (`target`) | Cùng đích thì được merge theo khóa |
| `ports` | Tổ hợp `{ip, target, published, protocol}` | Port khác published port thường là hai mục riêng |

Ví dụ cùng đích volume:

~~~yaml
# compose.yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - web_state:/var/cache/nginx
volumes:
  web_state:
~~~

~~~yaml
# compose.dev.yaml
services:
  web:
    volumes:
      - web_state_dev:/var/cache/nginx
volumes:
  web_state_dev:
~~~

Kết quả service `web` **không mount cả hai volume vào đúng một đích**. Mount tại `/var/cache/nginx` được lấy theo cấu hình từ file dev đứng sau. Còn top-level volumes của mô hình có thể vẫn chứa cả định nghĩa `web_state` và `web_state_dev`; việc một tài nguyên tồn tại trong model không đồng nghĩa mọi service sử dụng nó.

**Vì sao `ports` khác `volumes`?** Cùng container port 80 nhưng host published port 18190 và 18191 là **hai điểm host khác nhau**, nên không vi phạm khóa duy nhất của `ports`. Ngược lại, cùng mount target `/var/cache/nginx` thì không hợp lý giữ hai nguồn mount vào một đích theo quy tắc merge.

### 3.5. `environment` và `env_file` không giống nhau khi merge

- `environment:` dạng mapping hợp nhất **theo tên biến**; khóa trùng dùng giá trị ở file sau.
- `env_file:` là một danh sách đường dẫn file, có thể được **nối theo thứ tự**, và khi một service có nhiều env file, file sau có thể ghi đè khóa cùng tên khi tạo môi trường container.
- `environment:` của service thường có ưu tiên cao hơn giá trị từ các service `env_file:`, kể cả giá trị được đặt rỗng.

Đừng nhầm **merge của hai Compose YAML** với **thứ tự ưu tiên biến môi trường bên trong container**. Đó là hai bước khác nhau.

### 3.6. `command`, `entrypoint` và `healthcheck.test` được thay thế

Nếu base có:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 15s
      retries: 3
~~~

và override chỉ có:

~~~yaml
services:
  cache:
    healthcheck:
      test: ["CMD-SHELL", "redis-cli ping >/dev/null || exit 1"]
~~~

thì `test` sau thay `test` trước, còn `interval` và `retries` có thể được giữ từ mapping base. Không ghép hai probe thành một chuỗi. Luôn dùng `config` để xác minh đúng healthcheck cuối cùng; một probe không hợp lý có thể khiến dependency `service_healthy` bị chặn.

## 4. Xóa hoặc thay thế hoàn toàn bằng `!reset` và `!override`

Mặc định, chỉ viết một danh sách `ports` mới **không** bảo đảm danh sách cũ bị xóa. Khi thực sự cần thay thế hẳn, Compose Specification hỗ trợ các YAML tag đặc biệt.

### 4.1. `!reset`: xóa giá trị kế thừa

Base:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
    environment:
      DEBUG_FLAG: "0"
~~~

Override:

~~~yaml
services:
  web:
    ports: !reset []
    environment:
      DEBUG_FLAG: !reset null
~~~

Kết quả: web không còn published port đã khai báo, và `DEBUG_FLAG` bị loại khỏi `environment`. Cú pháp `!reset []` phù hợp với sequence; `!reset null` phù hợp khi muốn loại giá trị.

Cờ này **không xóa một file YAML trên đĩa**; nó chỉ yêu cầu bỏ giá trị tương ứng khỏi mô hình Compose sau merge.

### 4.2. `!override`: thay hẳn thuộc tính thay vì merge

Với **Docker Compose 2.24.4 trở lên**, có thể dùng:

~~~yaml
services:
  web:
    ports: !override
      - "127.0.0.1:18191:80"
~~~

Nếu file base có cổng 18190, `!override` cho phép danh sách cuối chỉ có cổng 18191. Đây là cách diễn đạt rõ ràng nhất khi bạn không muốn hai published ports cùng tồn tại.

**Kiểm tra phiên bản trước khi dùng:**

~~~bash
docker compose version
~~~

YAML tag đặc biệt của Compose có thể không được nhận diện bởi bộ kiểm tra YAML tổng quát không hiểu `!reset`/`!override`. Vì vậy, `docker compose ... config --quiet` là phép kiểm tra cần thiết cho mô hình Compose, bên cạnh những linter YAML bạn chọn.

**Không dùng tag bừa bãi để “đè mọi thứ”:** mất danh sách `secrets`, `networks` hoặc `volumes` cần thiết có thể khiến service không truy cập được tài nguyên hoặc đọc nhầm dữ liệu. Thay thế hẳn phải là một quyết định có chủ đích và được review.

### 4.3. Tại sao không chỉ đặt `ports: []`?

Trong ngữ cảnh merge các list, một danh sách rỗng thông thường không nhất thiết là chỉ thị xóa toàn bộ phần tử từ base. Hãy dùng `!reset []` hoặc `!override` theo yêu cầu thực tế và kiểm tra kết quả `config`.

## 5. Đường dẫn tương đối luôn cần được hiểu theo file đầu tiên

Đây là một trong những lỗi thường gặp nhất.

Giả sử:

~~~text
project/
├── compose.yaml
├── app/
│   └── Dockerfile
├── env/
│   └── dev.env
└── variants/
    └── compose.dev.yaml
~~~

Lệnh:

~~~bash
docker compose -f compose.yaml -f variants/compose.dev.yaml config
~~~

Nếu `variants/compose.dev.yaml` ghi:

~~~yaml
services:
  web:
    env_file:
      - ./env/dev.env
    volumes:
      - ./app:/usr/share/nginx/html:ro
~~~

thì `./env/dev.env` và `./app` được hiểu theo **thư mục của file base `compose.yaml`**, không phải `variants/`. Điều này là chủ đích: các file override có thể chỉ chứa fragment cấu hình, nên Compose thống nhất base path dựa trên **file đầu tiên trong danh sách `-f`**.

Các đường dẫn có thể bị ảnh hưởng gồm:

- `build.context`, `build.dockerfile` khi có liên hệ với build context.
- `env_file` cấp service.
- Bind mount `./host-dir:/container-dir`.
- File source cho `configs` và `secrets`.
- Những tài nguyên tương tự có đường dẫn tương đối.

**Nếu đảo thứ tự file đầu tiên**, không chỉ precedence thay đổi mà cả **base directory cho đường dẫn** cũng có thể đổi. Do đó không đặt một file override ở thư mục khác lên đầu chỉ để thử ghi đè nếu không muốn thay luôn cách giải quyết path.

Có thể dùng `--project-directory` khi thực sự cần điều chỉnh base directory theo quy tắc CLI, nhưng phải thống nhất trong cả tài liệu, CI và tập lệnh dọn môi trường. Lệnh:

~~~bash
docker compose -f compose.yaml -f variants/compose.dev.yaml config
~~~

sẽ cho thấy các đường dẫn đã được giải quyết. Nếu cần mỗi file tự giải quyết đường dẫn theo thư mục riêng, hãy nghiên cứu `include` của Compose thay vì giả định `-f` hoạt động như include file độc lập.

## 6. Nội suy biến xảy ra trước merge, trên từng file

Compose hỗ trợ `${VAR}`, `${VAR:-default}`, `${VAR:?message}`... để dùng giá trị shell, `.env` hoặc `--env-file`. Theo Compose Specification, **mỗi file được nội suy riêng trước khi các file được merge**.

Ví dụ:

~~~yaml
# compose.yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    environment:
      APP_ENV: "${APP_ENV:-base}"
~~~

~~~yaml
# compose.dev.yaml
services:
  web:
    environment:
      APP_ENV: "${DEV_APP_ENV:-development}"
~~~

Nếu các biến trên đều unset, kết quả cuối có image `nginx:alpine`, `APP_ENV=development`. Các giá trị mặc định được xét khi từng file nội suy, sau đó trường `environment.APP_ENV` ở file dev đứng sau ghi đè giá trị base.

**Bẫy quan trọng:** nếu base có một biểu thức bắt buộc `${REQUIRED_VAR:?Missing REQUIRED_VAR}`, việc file sau ghi đè thuộc tính ấy **không nhất thiết cứu được lỗi**, vì nội suy của base xảy ra trước merge. Hãy bảo đảm biến bắt buộc đã được cung cấp hoặc thiết kế cấu hình theo đúng phạm vi từng môi trường.

### `--env-file` khác `-f`

~~~bash
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml config
~~~

- `--env-file .env.dev`: cung cấp **giá trị cho nội suy** Compose (chẳng hạn tag image, host port).
- `-f compose.yaml -f compose.dev.yaml`: cung cấp **các mô hình YAML** để merge.

Hai cơ chế phục vụ **mục đích khác nhau**. Một file `.env.dev` không phải một file YAML override, và `services.web.env_file` lại cấp biến **vào container**, không tương đương `--env-file` ở CLI.

Biến từ shell đang gọi Compose có thể có ưu tiên cao hơn giá trị của env file dùng cho nội suy. Để kiểm tra:

~~~bash
docker compose --env-file .env.dev -f compose.yaml -f compose.dev.yaml config --environment
~~~

**Cảnh báo:** `config` và `config --environment` có thể hiển thị giá trị nhạy cảm đã được nội suy. Không gửi nguyên output vào log CI hoặc issue công khai nếu có credential.

## 7. Lab: base → dev → debug với Nginx, Redis và probe

Bài lab minh họa **merge thực tế**, trước hết bằng `config` rồi mới bằng container.

Các service:

- **`web`**: Nginx publish cổng host, mang biến `APP_ENV` và `LOG_LEVEL` để xem kết quả merge; có mount volume tại `/var/cache/nginx`.
- **`cache`**: Redis với AOF, healthcheck và named volume `cache_data`.
- **`probe`**: Alpine in ra tên chế độ rồi ngủ, giúp nhận biết cách `command` được thay thế.

Trong bài học, biến `APP_ENV` và `LOG_LEVEL` ở Nginx dùng để **quan sát môi trường container**; image Nginx mặc định **không tự thay giao diện hoặc mức log chỉ vì hai biến được cấp**.

**Điều kiện:** Docker Engine/Desktop, Docker Compose hoạt động, có thể pull `nginx:alpine`, `redis:7-alpine`, `alpine:3.21`. Hai cổng loopback 18190 và 18191 trên Docker host cần còn trống. Dùng thư mục lab riêng, không dùng dữ liệu thật.

### Bước 1: Chuẩn bị cấu trúc ba file

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.dev.yaml
└── compose.debug.yaml
~~~

Các file cùng thư mục để tập trung vào precedence trước khi thử tình huống đường dẫn ở phần 5.

### Bước 2: Tạo `compose.yaml` làm nền

~~~yaml
name: compose-merge-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18190:80"
    environment:
      APP_ENV: base
      LOG_LEVEL: info
      BASE_ONLY: retained
    volumes:
      - web_state:/var/cache/nginx

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - cache_data:/data

  probe:
    image: alpine:3.21
    command: ["sh", "-c", "echo base-probe; sleep 3600"]
    depends_on:
      cache:
        condition: service_healthy

volumes:
  cache_data:
  web_state:
~~~

Điểm cần chú ý: `web` chỉ publish 18190 trong base; `probe` chỉ có một `command`; Redis có `healthcheck` để `probe` được Compose điều phối sau khi cache healthy.

### Bước 3: Tạo `compose.dev.yaml`

~~~yaml
services:
  web:
    ports:
      - "127.0.0.1:18191:80"
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      DEV_ONLY: added
    volumes:
      - web_state_dev:/var/cache/nginx

  probe:
    command: ["sh", "-c", "echo dev-probe; sleep 3600"]
    environment:
      PROBE_MODE: development

volumes:
  web_state_dev:
~~~

Lưu ý file dev **không cần khai báo lại image** cho `web` hoặc `probe`. Những trường không được override sẽ lấy từ base, còn các trường được nêu là một phần của quá trình merge.

### Bước 4: Tạo `compose.debug.yaml`

~~~yaml
services:
  web:
    environment:
      LOG_LEVEL: trace
      DEBUG_SWITCH: "enabled"

  probe:
    command: ["sh", "-c", "echo debug-probe; sleep 3600"]
    environment:
      PROBE_MODE: debug
~~~

File debug ghi đè `LOG_LEVEL` và `PROBE_MODE`, nhưng không định nghĩa lại `APP_ENV`, cổng hoặc các network/volume.

### Bước 5: So sánh các mô hình **chưa cần chạy container**

**Chỉ base:**

~~~bash
docker compose -p merge_lab -f compose.yaml config --quiet
docker compose -p merge_lab -f compose.yaml config
~~~

Kỳ vọng `web` chỉ có `18190:80`, `APP_ENV=base`, `LOG_LEVEL=info`, mount `web_state:/var/cache/nginx`; `probe` in `base-probe`.

**Base rồi dev:**

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml config
~~~

Đối chiếu:

| Thuộc tính | Base | Base + dev |
| --- | --- | --- |
| `web.image` | `nginx:alpine` | Vẫn `nginx:alpine` |
| `web.environment.APP_ENV` | `base` | `development` |
| `web.environment.LOG_LEVEL` | `info` | `debug` |
| `web.environment.BASE_ONLY` | `retained` | **Vẫn `retained`** |
| `web.environment.DEV_ONLY` | Không có | `added` |
| `web.ports` | 18190 | **18190 và 18191** |
| Mount `web:/var/cache/nginx` | `web_state` | `web_state_dev` |
| `probe.command` | `base-probe` | `dev-probe` |
| `cache.healthcheck` | Redis PING | Vẫn Redis PING |

**Base → dev → debug:**

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config --quiet
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml config
~~~

Kết quả cần tìm:

- `APP_ENV=development` (debug không ghi đè khóa này).
- `LOG_LEVEL=trace` (debug đứng cuối).
- `BASE_ONLY=retained`, `DEV_ONLY=added`, `DEBUG_SWITCH=enabled`.
- `web` vẫn publish **cả 18190 và 18191**.
- `web` mount `web_state_dev` vào `/var/cache/nginx`.
- `probe.command` đã được thay bằng `debug-probe`; `PROBE_MODE=debug`.
- `cache` vẫn có healthcheck và volume `cache_data`.

Đừng đọc **chỉ file debug** rồi cho rằng các trường bị bỏ qua trong file đó không còn tồn tại. `config` in **mô hình đã ghép**, nên là nguồn kiểm tra đúng.

### Bước 6: Đảo thứ tự để thấy kết quả khác

Chưa chạy container, thử:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.debug.yaml -f compose.dev.yaml config
~~~

Bây giờ dev đứng cuối:

- `LOG_LEVEL=debug` thay cho `trace`.
- `PROBE_MODE=development`, `probe.command` là `dev-probe`.
- `DEBUG_SWITCH=enabled` **vẫn tồn tại** vì dev không gỡ nó.
- `APP_ENV=development` như trước.
- Hai published ports vẫn có mặt vì không có `!override`.

Đây là ví dụ mạnh về việc **file cuối không “reset toàn bộ mapping”**; nó chỉ ghi đè các khóa/thuộc tính được khai báo lại theo quy tắc merge.

### Bước 7: Chạy stack với tổ hợp đã chọn

Chọn đúng **base → dev → debug** và dùng cùng project name `merge_lab`:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml up -d
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml ps
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml logs --tail=20 probe
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli PING
~~~

Kết quả kỳ vọng:

- Redis trả `PONG` khi healthy.
- `probe` in một dòng `debug-probe` khi khởi động, cho thấy `command` file debug thắng.
- `web` publish cả **18190** và **18191** trên host; một Nginx phục vụ qua hai điểm vào.

Trên Docker host:

~~~bash
curl http://127.0.0.1:18190/
curl http://127.0.0.1:18191/
~~~

Hai URL có thể trả cùng trang Nginx mặc định. Điều đó phù hợp vì cả hai published ports cùng dẫn tới **cổng container 80 của một service**, không phải hai Nginx tách biệt.

Kiểm tra môi trường container (chỉ các biến demo **không nhạy cảm**):

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec web env
~~~

Trong output, tìm `APP_ENV=development`, `LOG_LEVEL=trace`, `BASE_ONLY=retained`, `DEV_ONLY=added`, `DEBUG_SWITCH=enabled`. **Không dùng lệnh in tất cả environment tương tự cho ứng dụng thật có credential**, vì nó có thể tiết lộ bí mật.

### Bước 8: Kiểm chứng dữ liệu Redis còn sau recreate/down bình thường

Ghi một khóa Redis:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli SET merge_key "kept"
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli GET merge_key
~~~

Dừng và gỡ stack theo **đúng tổ hợp file và project name**:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml down
~~~

Named volume `cache_data` được giữ theo mặc định. Dựng lại cùng cấu hình:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml up -d
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml exec cache redis-cli GET merge_key
~~~

Giá trị `"kept"` vẫn được kỳ vọng tồn tại nhờ Redis AOF và named volume. Điều này minh họa **đường đời dữ liệu bền vững độc lập với việc các file Compose được merge**.

### Bước 9: Thử `!override` cho cổng — không cần tạo container

Bước này yêu cầu phiên bản Docker Compose có hỗ trợ `!override` (từ 2.24.4). Tạo **một file tùy chọn** tên `compose.replace-ports.yaml`:

~~~yaml
services:
  web:
    ports: !override
      - "127.0.0.1:18192:80"
~~~

Kiểm tra:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.replace-ports.yaml config
~~~

Lúc này `web.ports` **chỉ** có 18192, không còn 18190/18191; `!override` bypass quy tắc cộng dồn ports. Nếu phiên bản Compose quá cũ, đừng dùng file này trong stack đang chạy; hãy cập nhật Compose hoặc thiết kế lại file base/override theo khả năng hiện có.

**Đây chỉ là phép kiểm tra `config`**. Nó không tự thay published ports của container đã chạy ở bước 8. Nếu muốn áp dụng cấu hình mới, phải thực hiện `up` với **chính tổ hợp file chứa override** và kiểm tra kết quả runtime. Khi đổi ports, container có thể cần recreate.

### Bước 10: Dọn lab an toàn

Sau các phép thử runtime trước đó, dừng đúng tổ hợp file đang chạy:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml down
~~~

Mặc định các named volumes `cache_data`, `web_state`, `web_state_dev` có thể tiếp tục tồn tại theo cách chúng đã được tạo/sử dụng. Khi muốn xóa dữ liệu **chỉ của lab**, cần kiểm tra tài nguyên thực tế trước khi yêu cầu xóa.

Nếu dùng:

~~~bash
docker compose -p merge_lab -f compose.yaml -f compose.dev.yaml -f compose.debug.yaml down --volumes
~~~

thì Compose có thể xóa named volumes được khai báo trong mô hình đã ghép, gây mất dữ liệu Redis. **Không thêm `--volumes` vào quy trình cleanup thông thường** của database cần giữ. Những volume cũ bị tách khỏi mô hình hoặc resource external có thể cần quy trình kiểm kê riêng; `down -v` không phải “xóa sạch mọi thứ trên Engine”.

## 8. Một bài toán nâng cao: nhiều file ở nhiều thư mục

Trong monorepo:

~~~text
repo/
├── infra/
│   ├── compose.yaml
│   └── data/
└── teams/
    └── payments/
        ├── compose.dev.yaml
        └── dev.env
~~~

Giả sử chạy từ thư mục `repo`:

~~~bash
docker compose -f infra/compose.yaml -f teams/payments/compose.dev.yaml config
~~~

Nếu file `teams/payments/compose.dev.yaml` ghi `env_file: ./dev.env`, path **không tự trỏ** đến `teams/payments/dev.env`. Theo cơ chế merge `-f`, đường dẫn tương đối được tính dựa trên thư mục của **file base `infra/compose.yaml`**. Cần viết đường dẫn đúng từ vị trí base, ví dụ:

~~~yaml
services:
  payments:
    env_file:
      - ../teams/payments/dev.env
~~~

Hãy kiểm tra bằng:

~~~bash
docker compose -f infra/compose.yaml -f teams/payments/compose.dev.yaml config
~~~

Với thiết kế thực sự cần mỗi thành phần giữ riêng thư mục gốc của mình, tính năng `include` của Compose có thể phù hợp hơn `-f` vì có quy tắc project directory riêng. `extends` lại hữu ích khi muốn kế thừa cấu hình một service. Đây là các cơ chế **khác**, không nên lẫn quy tắc đường dẫn hoặc precedence với merge trực tiếp bằng nhiều `-f`.

## 9. Merge không tự quyết định môi trường triển khai an toàn

Một mô hình YAML hợp lệ sau merge vẫn có thể gây lỗi hoặc tạo rủi ro:

- **Trùng host port:** override cộng thêm `ports`, hoặc hai project khác nhau publish cùng host port trên cùng Engine.
- **Lộ bí mật:** file dev đặt password trực tiếp trong `environment` hoặc đổi cấu hình mount secrets; `config` có thể in giá trị nhạy cảm.
- **Mất volume đúng đích:** override thay mount `/data` của Redis thành nguồn khác. Dữ liệu cũ có thể vẫn nằm ở volume cũ nhưng không được gắn lại.
- **Mất dependency:** dùng `!reset` hoặc `!override` với `depends_on` không đúng, khiến API start trước Redis healthy.
- **Healthcheck sai:** override thay `healthcheck.test` bằng lệnh không có trong image, làm service unhealthy.
- **Sai đường dẫn:** file override ở thư mục khác ghi path theo vị trí của nó thay vì base.
- **Tên project không nhất quán:** thay `-p`, `COMPOSE_PROJECT_NAME` hoặc top-level `name:` khiến stack được tạo với tên resource khác.
- **Sai image:** một override đổi tag image nhưng không được test ở kiến trúc/phiên bản hiện tại.
- **Lỗi do nội suy:** một biến bắt buộc trong base vẫn lỗi trước merge, dù override dự định thay trường đó.

Một quy trình review hiệu quả là: **xác định thứ tự file → chạy `config --quiet` → xem diff của model đã ghép → kiểm tra ports, mounts, environment/secrets, network, healthcheck → mới `up` ở môi trường phù hợp**.

## 10. Công cụ kiểm tra và lệnh vận hành

| Lệnh | Dùng để làm gì? | Lưu ý |
| --- | --- | --- |
| `docker compose -f A -f B config --quiet` | Kiểm tra cú pháp và tính nhất quán của mô hình A→B | Không tạo container, không bảo đảm cổng host còn trống |
| `docker compose -f A -f B config` | In mô hình đã nội suy/merge/chuẩn hóa | Có thể lộ secret đã nội suy |
| `docker compose -f A -f B config --services` | Liệt kê service cuối | Có thể có service mới do override bổ sung |
| `docker compose -f A -f B config --images` | Liệt kê image cuối | Không chứng minh image đã được pull hoặc tương thích runtime |
| `docker compose -f A -f B config --networks` | Liệt kê các network trong mô hình | Không chứng minh network runtime đã được tạo |
| `docker compose -f A -f B config --volumes` | Liệt kê tên logical volumes | Không phải danh sách tất cả volume cũ trên Docker Engine |
| `docker compose -f A -f B config --environment` | Xem nguồn biến dùng để nội suy | Cẩn thận với giá trị nhạy cảm |
| `docker compose -f A -f B up -d` | Tạo/khởi động theo model A→B | Có thể tạo lại container nếu cấu hình thay đổi |
| `docker compose -f A -f B ps` | Xem container của project hiện tại | Phải dùng cùng project name `-p` nếu đã chỉ định |
| `docker compose -f A -f B down` | Gỡ container/network theo mô hình hiện tại | Mặc định giữ named volumes |
| `docker compose -f A -f B down -v` | Gỡ thêm volume thuộc phạm vi | **Có thể xóa dữ liệu**, cần xác nhận trước |

### Lưu lại lệnh thật để tái tạo

Trong CI có thể quy định rõ lệnh, ví dụ:

~~~bash
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml config --quiet
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml up -d
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml ps
docker compose --env-file .env.test -p integration_42 -f compose.yaml -f compose.test.yaml down
~~~

Project name `integration_42` chỉ là ví dụ. Khi nhiều job cùng dùng một Docker Engine, mỗi job cần một tên project riêng, đồng thời tránh tranh chấp **host ports cố định** và tài nguyên external dùng chung.

Không đổi thứ tự `-f` giữa `config` và `up` hoặc giữa `up` và `down` khi không có lý do được kiểm soát. Một thay đổi nhỏ có thể biến mô hình chứa những service, named volume, secrets hoặc mounts khác.

## 11. Khắc phục sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| File dev thay port 18190 bằng 18191 nhưng cả hai cùng mở | `ports` thường merge theo khóa duy nhất và cộng thêm mục mới | Dùng `!override` nếu muốn thay toàn bộ, hoặc thiết kế base không publish |
| `command` của probe chỉ chạy bản debug | `command` là thuộc tính thay thế | Đây là hành vi dự kiến khi debug đứng cuối |
| `BASE_ONLY` vẫn còn sau dev override `environment` | Mapping được hợp nhất theo khóa | Dùng `!reset null` cho khóa muốn bỏ |
| Mount `/var/cache/nginx` trỏ volume dev | `volumes` hợp nhất theo **target** | Kiểm tra mount cuối bằng `config`; không nghĩ rằng hai volume cùng đích được giữ |
| File `env_file` ở thư mục override báo không thấy | Path tương đối dựa trên **file đầu tiên** | Sửa path tương đối theo base hoặc cân nhắc `include` |
| `docker compose config` báo biến bắt buộc thiếu dù override không dùng trường đó | Nội suy xảy ra trên từng file trước merge | Cung cấp biến hoặc thiết kế lại biểu thức bắt buộc |
| `!override` không được parser nhận ra | Docker Compose quá cũ hoặc linter YAML không hỗ trợ tag riêng | Kiểm tra `docker compose version`, dùng Compose 2.24.4+ cho `!override` |
| `-f compose.yaml` không lấy `compose.override.yaml` | Bạn đã cung cấp danh sách file tường minh | Thêm `-f compose.override.yaml` nếu muốn dùng |
| `config` hợp lệ nhưng `up` lỗi port | Merge hợp lệ không chứng minh host port còn trống | `docker ps`, `docker compose ps`, kiểm tra tiến trình trên host |
| Container dùng image/command cũ dù YAML đã đổi | Chưa dùng đúng tổ hợp file hoặc chưa recreate | So sánh `config`, `ps`, chạy `up -d` đúng cấu hình |
| Dữ liệu Redis “biến mất” sau đổi file | Override thay tên volume/mount hoặc project name | Kiểm tra tên volume thật và mount trước khi xóa bất cứ dữ liệu nào |
| Service không xuất hiện sau `up` | Chưa truyền file có service đó, hoặc thuộc profile chưa bật | `config --services`, kiểm tra `--profile` và danh sách `-f` |
| Lệnh `down` không gỡ container nghĩ là thuộc project | Dùng nhầm `-p`/danh sách file hoặc có orphan | Kiểm tra `docker compose ls`, `ps -a`; cân nhắc `--remove-orphans` có kiểm soát |
| `config` làm lộ password/token trong log | Có secret nội suy vào model/environment | Không đăng output thô; chuyển secret sang cơ chế phù hợp và thu hồi nếu đã lộ |
| Thứ tự file thay đổi kết quả bất ngờ | File cuối có precedence nhưng không reset các khóa khác | Đối chiếu `config` giữa hai tổ hợp và hiểu loại trường |
| Mất healthcheck Redis sau override | Trường `healthcheck.test` bị ghi đè hoặc có `!reset` | Xem healthcheck trong model cuối, sửa lệnh phù hợp image |

### Quy trình chẩn đoán theo tầng

~~~bash
# Bước 1: Phiên bản và mô hình Compose
docker compose version
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config

# Bước 2: Các service/tài nguyên cuối cùng
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config --images
docker compose -f compose.yaml -f compose.dev.yaml config --volumes

# Bước 3: Khi đã chạy, quan sát trạng thái runtime
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30
~~~

Các lệnh ví dụ trong phần này không có `-p`, nên sẽ áp dụng project name được Compose xác định theo model/ngữ cảnh. Với một project đã chạy bằng `-p`, **phải thêm cùng `-p` vào mọi lệnh kiểm tra**.

## 12. Checklist trước khi ghép file cho dev/test

1. **Định nghĩa base nhỏ và rõ:** image, service topology, network, volume, healthcheck chung.
2. **Đặt override theo mục đích:** dev, test, debug, không sao chép cả base nếu không cần.
3. **Ghi danh sách `-f` đầy đủ, đúng thứ tự** cho từng môi trường; không dựa vào trí nhớ.
4. **Hiểu kiểu merge:** scalar thay thế; mapping theo khóa; list có quy tắc đặc thù.
5. **Xem lại `ports`:** port mới thường bổ sung, không tự thay published port cũ.
6. **Kiểm tra `volumes` cùng target:** source có thể bị thay bởi file sau; bảo toàn database cần xác nhận tên volume thật.
7. **Kiểm tra `secrets` và `configs`:** cấp đúng service, không để file debug vô tình lộ thông tin nhạy cảm.
8. **Định nghĩa đường dẫn theo file base:** đặc biệt khi override nằm trong thư mục khác.
9. **Nội suy trước merge:** chuẩn bị đầy đủ các biến bắt buộc, dùng `--env-file` riêng khi cần.
10. **Chỉ dùng `!reset`/`!override` khi hiểu hậu quả và phiên bản hỗ trợ**, xác minh bằng `config`.
11. **Giữ cùng `-p`, `-f`, `--env-file` trong `config`, `up`, `ps` và `down`.**
12. **Không tự động thêm `down -v` vào cleanup:** named volume có thể chứa dữ liệu bền vững cần giữ.

## 13. Tự kiểm tra kiến thức

**Câu 1.** `docker compose -f compose.yaml -f compose.dev.yaml config` ghép file theo chiều nào?  
**Đáp án:** Base `compose.yaml` trước, `compose.dev.yaml` sau; file sau có thể bổ sung/ghi đè theo quy tắc từng trường.

**Câu 2.** Đổi thành `-f compose.dev.yaml -f compose.yaml` có bảo đảm cùng kết quả không?  
**Đáp án:** Không. Precedence đảo và base directory cho đường dẫn tương đối có thể đổi nếu hai file ở thư mục khác nhau.

**Câu 3.** Base `environment: {A: "1", B: "2"}`, dev `environment: {B: "3"}`. Kết quả là gì?  
**Đáp án:** `A=1`, `B=3`: mapping hợp nhất theo khóa, dev ghi đè `B`.

**Câu 4.** Base publish `18190:80`, dev publish `18191:80`. Có tự mất cổng 18190 không?  
**Đáp án:** Không. Hai cổng có khóa duy nhất khác nhau, thường cùng xuất hiện.

**Câu 5.** Muốn chỉ còn cổng 18191 trên Docker Compose hỗ trợ, có thể dùng gì?  
**Đáp án:** `ports: !override ["127.0.0.1:18191:80"]` (Compose 2.24.4+) để thay cả danh sách, rồi kiểm tra bằng `config`.

**Câu 6.** Base `web_state:/var/cache/nginx`, dev `web_state_dev:/var/cache/nginx`. Service web cuối mount nguồn nào?  
**Đáp án:** `web_state_dev`, vì cùng mount target được ghép theo khóa đích.

**Câu 7.** Tại sao file override ở `variants/` có `env_file: ./dev.env` không nhất thiết trỏ tới `variants/dev.env`?  
**Đáp án:** Khi merge qua `-f`, path tương đối của các file được giải quyết theo thư mục file Compose đầu tiên.

**Câu 8.** Một biến bắt buộc trong base có thể báo lỗi dù file sau định ghi đè trường chứa nó không?  
**Đáp án:** Có. Nội suy biến chạy trên từng file **trước** merge.

**Câu 9.** `--env-file .env.dev` và `-f compose.dev.yaml` giống nhau không?  
**Đáp án:** Không. `--env-file` cấp biến cho nội suy; `-f` cấp một mô hình Compose YAML để ghép.

**Câu 10.** Vì sao `command` của probe là `debug-probe` sau base → dev → debug, không phải ba lệnh nối nhau?  
**Đáp án:** `command` là một trường có quy tắc **thay thế**, nên giá trị ở file cuối thắng.

**Câu 11.** `docker compose config --quiet` thành công có chứng minh Redis healthy và cổng host trống không?  
**Đáp án:** Không. Nó kiểm tra model; cần `up`, `ps`, healthcheck và phép thử runtime để xác nhận hoạt động.

**Câu 12.** Nếu `up` dùng `-p merge_lab -f A -f B`, nhưng `down` thiếu `-p`, rủi ro gì?  
**Đáp án:** Có thể thao tác nhầm project hoặc không dọn đúng các container đã tạo; cần dùng cùng context/project/file khi quản lý vòng đời.

**Ghi nhớ:** **Thứ tự `-f` là thứ tự precedence nhưng merge không đơn giản là “file cuối thay hết”.** Đọc đúng quy tắc mapping/list/unique resources, kiểm tra path và interpolation trước merge, rồi dùng `docker compose config` làm bước kiểm chứng bắt buộc trước `up`.

## Tài liệu tham khảo

- Docker Docs — [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): dùng nhiều `-f`, thứ tự merge, override mặc định, đường dẫn tương đối.
- Docker Docs — [Compose Specification: Merge](https://docs.docker.com/reference/compose-file/merge/): quy tắc mapping, sequence, unique keys, `!reset` và `!override`.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory`, `COMPOSE_FILE` và precedence project name.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): xem model đã nội suy, ghép và chuẩn hóa.
- Docker Docs — [Interpolation](https://docs.docker.com/reference/compose-file/interpolation/): nội suy trên từng file trước merge, `${VAR:-default}`, `$$`.
- Docker Docs — [Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): khi nào dùng `-f`, `extends` hoặc `include`.
- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): quản lý namespace tài nguyên và tránh xung đột nhiều bản sao.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): dọn container/network và rủi ro `--volumes`.
