# Quy tắc ghép nhiều tệp và cách kiểm tra cấu hình kết quả

Khi một ứng dụng Docker Compose được triển khai ở nhiều môi trường, người ta thường giữ một tệp **cấu hình nền** và bổ sung các tệp cho development, test, staging hoặc production. Chẳng hạn, `compose.yaml` xác định các service và mạng dùng chung, `compose.dev.yaml` thêm bind mount và cổng phát triển, còn `compose.prod.yaml` đặt giới hạn tài nguyên, chính sách restart và cổng production.

Rủi ro nằm ở chữ **“ghép”**: Docker Compose không chỉ lấy toàn bộ file sau ghi đè toàn bộ file trước. Nó **hợp nhất cấu trúc** theo quy tắc khác nhau cho scalar, mapping, sequence, các tài nguyên có khóa duy nhất và một số trường đặc biệt. Vì vậy, chỉ cần đoán sai một quy tắc, cấu hình thực tế có thể chứa **hai published ports**, một bind mount từ môi trường phát triển hoặc một biến môi trường không mong đợi.

**Cách làm an toàn là kiểm tra cấu hình hợp nhất bằng `docker compose config` với chính xác danh sách file, project name và nguồn biến môi trường sẽ dùng khi triển khai**, trước khi gọi `docker compose up`.

Bài thuộc chương **Cấu hình Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Bài kết nối Docker Engine, services, networks, volumes, Dockerfile/BuildKit, giới hạn tài nguyên và bảo mật: đọc rõ mô hình Compose cuối cùng giúp biết image nào sẽ chạy, cổng nào được publish, data mount nào được sử dụng và bí mật nào có nguy cơ bị đưa nhầm vào cấu hình.

## 1. Mô hình: từ nhiều file đến một application model

~~~mermaid
flowchart TD
    BASE["compose.yaml<br/>cấu hình nền"] --> M["Compose merge engine"]
    DEV["compose.dev.yaml<br/>development overrides"] --> M
    PROD["compose.prod.yaml<br/>production overrides"] -.->|"Chọn thay cho dev<br/>khi triển khai prod"| M
    ENV["Shell / .env / --env-file<br/>giá trị nội suy"] --> I["Interpolation theo từng file"]
    I --> M
    M --> MODEL["Effective Compose model"]
    MODEL --> INSPECT["docker compose config<br/>YAML / JSON / kiểm chứng"]
    INSPECT --> RUN["docker compose up<br/>Docker Engine tạo tài nguyên"]
~~~

**Phải phân biệt ba tầng:**

1. **Source files:** những cấu hình con mà nhóm phát triển duy trì.
2. **Effective Compose model:** kết quả sau chọn file, nội suy biến, hợp nhất, chuẩn hóa và giải quyết đường dẫn.
3. **Runtime objects:** container, network, volume và mount thực tế mà Docker Engine tạo sau `up`.

`docker compose config` cho biết **ý định đã được Compose phân giải**, nhưng **chưa chứng minh** image tồn tại, port host còn trống, config file đúng, mount hoạt động hoặc ứng dụng khỏe. Để chứng minh runtime, còn cần `docker compose ps`, `docker inspect`, healthcheck, logs và phép thử từ client thật.

### 1.1. Ví dụ cấu hình nhiều môi trường

~~~text
application/
├── compose.yaml                 # cấu hình nền
├── compose.dev.yaml             # thay đổi riêng development
├── compose.prod.yaml            # thay đổi riêng production
├── .env                         # giá trị nội suy nếu có
├── public-dev/                  # nội dung thử nghiệm
└── overrides/
    └── compose.extra.yaml       # ví dụ file đặt ở thư mục khác
~~~

Một lời gọi Compose có thể chỉ dùng hai file:

~~~bash
# Development
docker compose -f compose.yaml -f compose.dev.yaml config

# Production: không tự bao gồm compose.dev.yaml
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

**Danh sách file và thứ tự là một phần của cấu hình triển khai.** Nếu thay thứ tự, kết quả có thể khác dù nội dung từng tệp giữ nguyên.

## 2. Thứ tự -f quyết định ưu tiên

Khi dùng nhiều `-f`, Compose xử lý **từ trái sang phải**. Các file xuất hiện sau có thể thêm hoặc thay giá trị của các file trước theo merge rules.

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Trong ví dụ trên, `compose.dev.yaml` là lớp override của `compose.yaml`. Nếu đảo thứ tự:

~~~bash
docker compose \
  -f compose.dev.yaml \
  -f compose.yaml \
  config
~~~

thì những trường cùng khóa có thể bị lớp nền ghi đè ngược lại. **Đừng coi hai lệnh tương đương.**

### 2.1. Mặc định compose.yaml và compose.override.yaml

Khi gọi `docker compose` mà **không chỉ định `-f`**, Compose có thể tự phát hiện `compose.yaml` cùng tệp `compose.override.yaml` nếu tồn tại và sử dụng cả hai theo quy ước mặc định.

Ngược lại:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

chỉ dùng **hai file đã chọn**; không tự chèn `compose.override.yaml` vào giữa vì nó có mặt trong thư mục.

Các tên `compose.yaml` / `compose.yml` được ưu tiên trong quy ước hiện đại; một số tên `docker-compose.yaml` / `docker-compose.yml` vẫn được hỗ trợ vì tương thích. Đừng dựa vào việc hệ thống tự dò file khi chạy deploy quan trọng; chỉ rõ danh sách `-f` để tái lập.

### 2.2. COMPOSE_FILE và -f

Biến môi trường `COMPOSE_FILE` cũng có thể chỉ định danh sách Compose files:

~~~bash
# Bash/Linux/macOS; ví dụ trên host Unix
export COMPOSE_FILE='compose.yaml:compose.dev.yaml'
docker compose config
~~~

Dấu phân cách trong `COMPOSE_FILE` phụ thuộc hệ điều hành: thường `:` trên Unix và `;` trên Windows; có thể thay bằng `COMPOSE_PATH_SEPARATOR` theo khả năng Compose.

**Khi có `-f` tường minh, danh sách file từ lệnh được ưu tiên so với `COMPOSE_FILE`**. Trong CI, nên dùng `-f` được ghi rõ hoặc một biến `COMPOSE_FILE` có kiểm soát để tránh cấu hình ngầm từ shell của người triển khai.

### 2.3. name và project scope không phải thứ tự file

Compose project name được quyết định bởi một nhóm quy tắc riêng: `-p` trên CLI, `COMPOSE_PROJECT_NAME`, top-level `name:` trong các file và tên thư mục project. Với nhiều file có `name:`, giá trị có hiệu lực từ file sau có thể thắng file trước, nếu không bị `-p` hoặc biến môi trường ưu tiên hơn.

~~~bash
docker compose -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml \
  config
~~~

`-p compose-merge-lab` làm rõ project scope cho cả bước kiểm tra và `up/down`. Hai lệnh dùng **project name khác nhau** có thể tạo hai tập container/networks/volumes dù Compose model giống hệt về services.

## 3. Quy tắc tổng quát: scalar, mapping và sequence

### 3.1. Scalar: giá trị file sau thay giá trị trước

`compose.yaml`:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: "no"
~~~

`compose.prod.yaml`:

~~~yaml
services:
  api:
    image: example/api:2.0
    restart: unless-stopped
~~~

Sau ghép, service `api` dùng image `example/api:2.0` và restart policy `unless-stopped`.

Một scalar ở file sau **thay** scalar cùng đường dẫn ở file trước. Không có nghĩa toàn bộ service `api` bị thay: các trường khác còn được xử lý theo kiểu dữ liệu.

### 3.2. Mapping: hợp nhất theo khóa, đè giá trị trùng

`compose.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      FEATURE_FLAG: "false"
~~~

`compose.prod.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
      NEW_OPTION: enabled
~~~

Kết quả về mặt nội dung:

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
      FEATURE_FLAG: "false"
      NEW_OPTION: enabled
~~~

**Khóa cũ không xuất hiện ở file override thì thường được giữ lại.** Đây là lý do một biến như `DEBUG` hoặc `DEV_PROXY` từ base có thể vô tình tồn tại trong production nếu không chủ động loại bỏ.

Các trường có kiểu mapping như `environment`, `labels`, `build.args`, `deploy.resources` thường có hành vi merge theo cấu trúc; hãy kiểm tra kết quả chuẩn hóa, không tự suy từ cách trình bày YAML.

### 3.3. Sequence: thường nối thêm, không tự thay

`compose.yaml`:

~~~yaml
services:
  api:
    dns:
      - 1.1.1.1
~~~

`compose.dev.yaml`:

~~~yaml
services:
  api:
    dns:
      - 8.8.8.8
~~~

Kết quả logic có thể chứa **cả hai** DNS servers:

~~~yaml
services:
  api:
    dns:
      - 1.1.1.1
      - 8.8.8.8
~~~

Tuy nhiên, **không thể nói “mọi danh sách đều nối nguyên xi”**: Compose có quy tắc loại bỏ trùng lặp cho một số sequences, quy tắc khóa duy nhất cho ports/volumes/configs/secrets và ngoại lệ thay hoàn toàn đối với command/entrypoint/healthcheck.test.

| Kiểu | Quy tắc khởi đầu | Cảnh giác |
| --- | --- | --- |
| String/number/boolean | File sau thay giá trị trùng | Dễ quên giá trị đã bị đổi |
| Mapping | Hợp nhất khóa, file sau thắng ở khóa trùng | Các khóa không đề cập vẫn tồn tại |
| Sequence thông thường | Bổ sung giá trị từ file sau | Có thể giữ nhiều phần tử ngoài ý muốn |
| Một số sequences có loại trùng | Hợp nhất và bỏ mục trùng theo quy tắc | Không giả định số lượng cuối bằng tổng |
| Ports/volumes/configs/secrets | Dùng tiêu chí *uniqueness* riêng | Có trường hợp merge entry, có trường hợp append |
| Command/entrypoint/healthcheck.test | File sau thay nguyên giá trị | Không nối command thành hai lệnh |

## 4. Những ngoại lệ phải thuộc lòng

### 4.1. command, entrypoint, healthcheck.test bị thay hoàn toàn

Base:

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
    command: ["sh", "-c", "echo overridden; sleep 3600"]
~~~

Effective command là **chỉ lệnh ở file override**. Compose không nối hai mảng thành một command dài hơn.

Tương tự, phần `healthcheck.test` dùng giá trị ở file sau khi được override; hãy kiểm tra riêng interval, timeout, retries vì chúng là các trường cấu hình khác.

### 4.2. ports: uniqueness theo bốn yếu tố

Theo Compose Specification, một port mapping có khóa duy nhất kết hợp **host IP**, **container target port**, **host published port** và **protocol**.

Base:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18088:8000"
~~~

Dev override:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18089:8000"
~~~

Vì published port khác, chúng là **hai mục khác nhau**, nên cả hai thường còn trong effective model:

~~~text
127.0.0.1:18088 -> container:8000/tcp
127.0.0.1:18089 -> container:8000/tcp
~~~

Đây là một trong những bẫy cấu hình quan trọng nhất. Người viết override có thể nghĩ “dev dùng 18089 thay vì 18088”, nhưng Compose hiểu “dev có thêm 18089”.

Nếu file sau khai báo **cùng khóa duy nhất**, hai mục sẽ được merge theo quy tắc tài nguyên thay vì luôn có hai mục riêng. Hãy dùng `docker compose config` để xác nhận, nhất là với protocol, host IP rỗng và cú pháp port ngắn/dài.

### 4.3. volumes: uniqueness theo target

Base:

~~~yaml
services:
  api:
    volumes:
      - app_data:/data
~~~

Dev override:

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./public-dev
        target: /data
        read_only: true
~~~

Cùng **container target `/data`**, nên mục override thay/merge mount ở target ấy. Kết quả cần kiểm tra là một mount **bind** tới `/data`, không phải hai mount khác source cùng target.

Đây là bẫy nguy hiểm: một override dành cho development có thể biến volume bền vững thành bind mount thư mục source; nếu mang nhầm vào production, ứng dụng sẽ đọc/ghi vào một nơi hoàn toàn khác.

### 4.4. configs và secrets: uniqueness theo target

Hai tài nguyên này cũng có quy tắc khóa duy nhất theo **đích mount file**. Nếu base và override cấp hai configs hoặc secrets vào cùng target, chúng không đơn giản được nối thành hai file có cùng đích.

Hãy phân biệt:

- Khai báo tài nguyên ở `configs:` / `secrets:` top-level.
- Gán tài nguyên cho service tại `services.SERVICE.configs` / `secrets`.
- Path `target` thực tế mà ứng dụng sẽ đọc.

Với bí mật, một lần merge sai có thể khiến service nhận **secret khác với dự định**. Việc `docker compose config` hợp lệ chưa chứng minh quy trình cấp phát secret có quyền và vòng đời phù hợp.

### 4.5. Các sequences có cơ chế bỏ mục trùng

Một số danh sách như `cap_add`, `cap_drop`, `expose`, `security_opt` có quy tắc deduplication khi merge. Một số khác như `dns`, `dns_search`, `env_file`, `tmpfs` có thể giữ cả phần tử trùng theo quy tắc Compose.

Không dựa vào “mảng nào cũng giống nhau”. Khi thay đổi Linux capabilities, exposed ports, seccomp/security options, DNS hoặc thứ tự env files, **kiểm tra đầu ra đã chuẩn hóa**.

## 5. Xóa và thay thế có chủ đích: !reset và !override

Trong những phiên bản Docker Compose hiện đại hỗ trợ YAML tags mở rộng, có thể dùng `!reset` hoặc `!override` để tránh merge mặc định.

### 5.1. !reset: bỏ một giá trị từ base

Base:

~~~yaml
services:
  api:
    image: python:3.13-alpine
    ports:
      - "127.0.0.1:18088:8000"
    environment:
      DEBUG: "true"
      LOG_LEVEL: info
~~~

Override:

~~~yaml
services:
  api:
    ports: !reset []
    environment:
      DEBUG: !reset null
~~~

Kết quả: không còn host port được kế thừa và không còn `DEBUG` trong service environment; `LOG_LEVEL` vẫn được giữ.

`!reset null` / `!reset []` là **custom YAML tags của Compose**, không phải thuộc tính của YAML chuẩn hoặc dấu hiệu Compose đã triển khai thay đổi vào container đang chạy.

### 5.2. !override: thay hoàn toàn một trường, bỏ merge rules

Base:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18088:8000"
~~~

Prod override:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18090:8000"
~~~

Kết quả chỉ có **port 18090** ở cấu hình này. Đây là lựa chọn thích hợp khi muốn thay nguyên danh sách ports, không muốn append.

**Tính tương thích:** `!override` là tính năng cần phiên bản Docker Compose CLI đủ mới. Kiểm tra `docker compose version` và chạy `docker compose config -q` trên chính máy CI/production; một bản Compose cũ có thể báo `unknown tag` hoặc lỗi parse. `!reset` cũng cần implementation hỗ trợ theo Compose Specification.

### 5.3. Vì sao không viết ports: [] để xóa?

~~~yaml
services:
  api:
    ports: []
~~~

Trong ngữ cảnh merge, **một sequence rỗng không mặc nhiên xóa sequence đã có** theo logic nối danh sách. Vì vậy, `ports: []` có thể không đạt mục tiêu “bỏ port cũ”. Dùng `!reset []` hoặc `!override []` khi đã xác nhận phiên bản hỗ trợ, rồi kiểm tra effective config.

### 5.4. Khi nào không nên reset?

Không xóa `healthcheck`, security options, resource limits hay network mounts chỉ vì file override “khó chạy”. Một override dùng `!reset` có thể làm service mất bảo vệ vốn được cấp ở base.

Khi đưa một tệp override mới vào CI, hãy xem diff ở **mô hình cuối**, đặc biệt các trường:

- `ports`: có vô tình mở thêm host port?
- `volumes`: có chuyển named volume thành bind mount?
- `user`, `privileged`, `cap_add`, `security_opt`: có mở rộng đặc quyền?
- `secrets`, `configs`: có đổi target hoặc cấp thêm tài nguyên?
- `healthcheck`, `restart`, `read_only`, `cpus`, `mem_limit`: có làm mất kiểm soát vận hành?

## 6. Thực hành tổng hợp: base, development và production

Thực hành này **ưu tiên kiểm tra mô hình bằng `docker compose config`**; không cần tạo hay khởi động container cho hầu hết bài tập. Có phần chạy thử tùy chọn sau khi đã kiểm tra.

Yêu cầu:

- Docker Compose plugin v2 có hỗ trợ `config --format json` nếu muốn dùng JSON.
- Với ví dụ production có `!override`, cần Compose version hỗ trợ custom tag đó.
- Thực hiện trên môi trường lab, không dùng project name/volume của production.
- Nếu sử dụng `jq`, cần công cụ này đã được cài đặt để chạy các phép kiểm tra JSON.

### 6.1. Tạo cấu trúc lab

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
└── public-dev/
    └── index.html
~~~

Trên Bash/Linux/macOS/WSL:

~~~bash
mkdir -p compose-merge-lab/public-dev
cd compose-merge-lab
printf '%s\n' 'Hello from development bind mount' > public-dev/index.html
~~~

Tạo các file Compose theo đúng nội dung bên dưới. Những file YAML trong bài là **vật liệu hướng dẫn**; bài học không tự tạo những file này trong workspace của module.

### 6.2. compose.yaml: base

~~~yaml
name: compose-merge-lab

services:
  api:
    image: python:3.13-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /data
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      DEBUG: "false"
    ports:
      - "127.0.0.1:18088:8000"
    volumes:
      - app_data:/data
    networks:
      - backend
    labels:
      com.example.layer: base

  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: ["jobs"]
    networks:
      - backend

networks:
  backend: {}

volumes:
  app_data: {}
~~~

Ý nghĩa:

- `api` dùng image Python và bind `0.0.0.0:8000` trong container.
- API publish host loopback `18088`, dữ liệu nằm trên named volume `app_data`.
- `worker` có profile `jobs`, dùng Alpine; profile thường giúp bật workload tùy chọn khi cần.
- `backend` là network chung cho API/worker nếu worker được bật.
- `name:` đặt project name mặc định trong trường hợp không có `-p` hoặc biến môi trường ưu tiên hơn.

### 6.3. compose.dev.yaml: thay environment, thêm port, đổi mount

~~~yaml
services:
  api:
    environment:
      APP_MODE: development
      DEBUG: "true"
    ports:
      - "127.0.0.1:18089:8000"
    volumes:
      - type: bind
        source: ./public-dev
        target: /data
        read_only: true
    labels:
      com.example.layer: dev
~~~

Hãy **dự đoán trước khi chạy `config`**:

1. `APP_MODE` đổi thành `development`.
2. `DEBUG` đổi thành `true`.
3. `LOG_LEVEL: info` từ base **được giữ**, vì override không đề cập.
4. Có **cả hai host ports** 18088 và 18089.
5. Mount `/data` đổi từ named volume sang bind mount của `./public-dev`.
6. Nhãn `com.example.layer` đổi từ `base` sang `dev`.
7. `worker`, `backend` và khai báo top-level `app_data` vẫn còn ở effective model; việc tài nguyên top-level có được tạo thực tế còn phụ thuộc model/lệnh và version.

### 6.4. Kiểm tra development config

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Kiểm tra phần `services.api`, chú ý **`ports`** và **`volumes`**. Effective output được Compose chuẩn hóa có thể khác định dạng source: ports có thể thành mapping gồm `target`, `published`, `host_ip`, `protocol`; relative bind paths có thể thành đường dẫn tuyệt đối.

Nếu đã có `jq`, kiểm tra chính xác bằng JSON:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml \
  config --format json |
  jq -r '.services.api.environment.APP_MODE'

docker compose -f compose.yaml -f compose.dev.yaml \
  config --format json |
  jq -r '.services.api.ports[] | "\(.host_ip):\(.published):\(.target)/\(.protocol)"'

docker compose -f compose.yaml -f compose.dev.yaml \
  config --format json |
  jq -r '.services.api.volumes[] | "\(.type):\(.target):\(.source)"'
~~~

Kết quả mong đợi về mặt ý nghĩa:

~~~text
APP_MODE = development
ports    = 127.0.0.1:18088:8000/tcp và 127.0.0.1:18089:8000/tcp
/data    = bind mount từ thư mục public-dev
~~~

Lưu ý: ba lệnh `jq` đầu tiên **in các trường đã chọn**, không in những dòng nhãn như `APP_MODE = ...`; khối kết quả là diễn giải cho người học. Cú pháp `jq` đòi output JSON đúng schema hiện tại và đường dẫn trường tồn tại; nếu schema khác, xem JSON thô trước khi điều chỉnh truy vấn.

### 6.5. compose.prod.yaml: bỏ DEBUG, thay toàn bộ ports

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
      DEBUG: !reset null
    ports: !override
      - "127.0.0.1:18090:8000"
    restart: unless-stopped
~~~

Đây là **override dành cho một lab production-like**, không phải mẫu production expose Internet. Host port vẫn bind vào `127.0.0.1` để không mở dịch vụ thử nghiệm ra LAN/Internet.

Ghép **base + prod**:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config
~~~

Kỳ vọng:

- `APP_MODE=production`.
- `LOG_LEVEL=warning`.
- Không còn `DEBUG` nhờ `!reset null`.
- Chỉ còn host port `18090` nhờ `!override`; port 18088 của base không tồn tại trong effective model.
- `restart=unless-stopped`.
- `/data` vẫn dùng `app_data` từ **base**, vì prod không khai báo thay volume.
- `worker` vẫn là service có profile `jobs`.

Với JSON và `jq`:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '.services.api.environment.APP_MODE == "production"'

docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.ports | length) == 1'

docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.environment | has("DEBUG")) | not'
~~~

Lệnh `jq -e` trả exit code không thành công khi điều kiện kiểm thử là false/null. Đây là cách biến **assumption về merge** thành kiểm thử mà CI có thể chặn phát hành.

Nếu Compose báo không hiểu `!override`, cập nhật plugin theo chính sách tổ chức hoặc sử dụng một cấu hình độc lập tương thích với phiên bản đang triển khai; **không bỏ tag rồi mặc định port cũ sẽ biến mất**.

### 6.6. Đừng ghép nhầm cả dev lẫn prod

~~~bash
# Mẫu cần đánh giá rất kỹ, KHÔNG dùng cho deployment production
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  -f compose.prod.yaml \
  config
~~~

Prod override dùng `!override` cho `ports` nên port về 18090; **nhưng dev bind mount ở `/data` vẫn có thể được kế thừa** vì prod không thay trường volumes. Kết quả là cấu hình tên production nhưng đọc dữ liệu từ thư mục development.

Đây là lý do không được nghĩ file `compose.prod.yaml` “tự tẩy sạch toàn bộ dev config”. **Chỉ dùng danh sách file đúng môi trường** và kiểm tra mọi trường có ý nghĩa an toàn.

### 6.7. Chạy thử tùy chọn sau khi kiểm tra config

Chỉ khi máy học có Docker Engine, được phép chạy container, đã xác nhận host port 18089 còn trống:

~~~bash
# Tạo lại app của đúng project lab
docker compose -f compose.yaml -f compose.dev.yaml up -d api

# Dùng published host port của dev
curl -fsS http://127.0.0.1:18089/

# Xem các mount/cổng thực tế
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail 20 api
~~~

Kết quả HTTP mong đợi có nội dung `Hello from development bind mount`, vì Python HTTP server phục vụ `/data` được bind tới `public-dev` của host.

**Port 18088 của base cũng có thể đã được publish trong model dev**. Đó chính là hành vi muốn quan sát. Việc `curl` thành công chưa chứng minh cổng khác không được mở.

Dọn container/network của **đúng project và đúng file list**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

Không thêm `--volumes` chỉ để dọn lab khi không hiểu hậu quả. Nếu dùng project name `-p` riêng, hãy truyền cùng `-p` cho tất cả lệnh `config/up/ps/down`.

## 7. Đường dẫn tương đối luôn cần kiểm chứng

Khi ghép với nhiều `-f`, Compose giải quyết những đường dẫn tương đối (build context, bind mount, env_file, config/secret file sources...) **theo thư mục của file nền đầu tiên** hoặc project directory được chỉ rõ theo quy tắc CLI, không phải theo thư mục chứa mỗi override.

### 7.1. Ví dụ đường dẫn trong override đặt ở thư mục con

~~~text
repo/
├── compose.yaml
├── public-dev/
│   └── index.html
└── overrides/
    └── compose.dev.yaml
~~~

Nếu gọi:

~~~bash
docker compose \
  -f compose.yaml \
  -f overrides/compose.dev.yaml \
  config
~~~

thì trong override, khai báo:

~~~yaml
services:
  api:
    volumes:
      - ./public-dev:/data:ro
~~~

được giải quyết tương đối với **thư mục chứa file nền `repo/compose.yaml`**, không phải `repo/overrides/`. Trường hợp ghi `./public-dev` trong override không có nghĩa nó ở `overrides/public-dev`.

### 7.2. -f đầu tiên quyết định base directory

Nếu đảo thứ tự file:

~~~bash
docker compose \
  -f overrides/compose.dev.yaml \
  -f compose.yaml \
  config
~~~

bạn không chỉ đảo **ưu tiên merge** mà còn có thể thay **base directory** dùng cho relative paths. Vì vậy đường dẫn bind mount, build context và env file có thể bị giải quyết khác dự tính.

Tùy phiên bản, dùng `--project-directory` để chỉ rõ thư mục dự án nếu cần; nhưng phải kiểm tra đúng tác dụng theo Compose CLI hiện tại.

### 7.3. Dùng --no-path-resolution để chẩn đoán

~~~bash
docker compose -f compose.yaml -f overrides/compose.dev.yaml \
  config --no-path-resolution

docker compose -f compose.yaml -f overrides/compose.dev.yaml \
  config
~~~

So sánh hai output giúp xem path nào được chuẩn hóa và đang trỏ tới đâu. **`--no-path-resolution` là công cụ kiểm tra, không nên dùng để thay cho việc cấu hình path chuẩn**.

Với Docker context/daemon remote, **bind mount source được thực thi trên host Docker daemon** theo khả năng runtime. Một path hiển thị trên máy chạy Compose CLI không đảm bảo path ấy tồn tại ở daemon remote.

### 7.4. include khi cần giữ đường dẫn riêng từng module

Compose Specification còn có top-level `include` để kết hợp **các Compose application models** từ file khác. Với `include`, mỗi included model có project directory của riêng nó theo quy tắc hỗ trợ, thay vì mọi relative paths đều quy về file đầu tiên như `-f` merge.

~~~yaml
include:
  - path: ./payments/compose.yaml
  - path: ./notifications/compose.yaml
~~~

Đây chỉ là ví dụ mô hình: các file con phải thực sự tồn tại và Compose version phải hỗ trợ `include`. Nó **không phải cú pháp tương đương tuyệt đối** với `-f compose.yaml -f ...` vì resource conflicts, scope và cách nạp model khác nhau. Khi cần tái sử dụng dịch vụ, còn có `extends`, nhưng chúng có semantics riêng; không chọn chúng chỉ để tránh hiểu merge rules.

## 8. Nội suy biến diễn ra trước khi ghép, theo từng file

Đây là điểm khó nhưng cực kỳ quan trọng: trong Compose, **interpolation áp dụng trên các giá trị của từng file trước khi file đó được merge**.

### 8.1. Ví dụ với default và required values

~~~yaml
services:
  api:
    image: "python:${PYTHON_TAG:-3.13-alpine}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8000"
    environment:
      APP_MODE: "${APP_MODE:-base}"
      SERVICE_URL: "${SERVICE_URL:?SERVICE_URL is required}"
~~~

Các biểu thức:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `${VAR}` | Lấy VAR; nếu không định nghĩa, có thể cảnh báo và thay bằng chuỗi rỗng |
| `${VAR:-default}` | Dùng default khi VAR không tồn tại hoặc rỗng |
| `${VAR-default}` | Dùng default chỉ khi VAR không tồn tại |
| `${VAR:?message}` | Yêu cầu VAR tồn tại và không rỗng, nếu không báo lỗi |
| `${VAR?message}` | Yêu cầu VAR tồn tại, cho phép rỗng |
| `$$VAR` | Dấu dollar literal để Compose không nội suy theo cách thông thường |

Đừng dùng một biến không được cung cấp như `${PORT}` mà không có default/required guard rồi hy vọng Compose biết phải chọn cổng nào.

### 8.2. Sửa biến ở override không quay ngược quá trình interpolation

Giả sử file nền dùng:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-1.0}"
~~~

Override dev:

~~~yaml
services:
  api:
    environment:
      IMAGE_TAG: "2.0"
~~~

**Không nên kỳ vọng** `IMAGE_TAG: "2.0"` trong `services.api.environment` khiến image ở file nền đổi thành `example/api:2.0`. Trường `environment` là dữ liệu môi trường **cấp vào container**, còn interpolation của `image:` lấy biến trong môi trường Compose CLI/.env/--env-file.

Nếu muốn chọn tag image theo môi trường, hãy đặt `IMAGE_TAG` trong shell hoặc `--env-file`, hoặc override trực tiếp `image:` ở file sau.

### 8.3. Tiền xử lý từng file có thể tạo khác biệt bất ngờ

Ví dụ một file sử dụng `${APP_MODE:-base}`, file sau sử dụng `${APP_MODE:-dev}` trong cùng field. Compose nội suy **riêng từng file với môi trường có hiệu lực tại thời điểm xử lý** rồi merge. Vì vậy, khi cả hai cùng tham chiếu một biến và shell có giá trị sẵn, giá trị từ shell có thể thắng cả hai defaults, sau đó file sau vẫn thắng theo merge.

**Nguồn biến cần được kiểm soát từ trước**. Thêm một dòng `environment:` trong service không phải cách đáng tin cậy để thay biến dùng cho interpolation ở các Compose files khác.

## 9. .env, --env-file và env_file khác nhau

Có hai câu hỏi riêng:

1. **Compose lấy giá trị nào để nội suy mô hình** ở những chỗ `${VAR}`?
2. **Container cuối nhận biến môi trường nào** khi PID 1 khởi chạy?

Hai câu hỏi có thể liên quan nhưng không cùng cơ chế.

### 9.1. Biến nội suy của Compose

Trong hành vi Compose CLI thông thường, giá trị cho interpolation được lấy theo quy tắc ưu tiên như shell environment, `--env-file` hoặc các file `.env` được nạp theo project directory và working directory phù hợp.

~~~bash
# Chọn file env cung cấp giá trị cho interpolation
docker compose --env-file ./environments/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config
~~~

Để biết Compose **thực sự đang dùng những giá trị nào**, có thể chạy:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml \
  config --environment

docker compose -f compose.yaml -f compose.dev.yaml \
  config --variables
~~~

`--environment` in **giá trị môi trường phục vụ interpolation**; `--variables` liệt kê những biến được dùng và default theo khả năng phiên bản CLI. **Không chạy các lệnh này trên console/log công khai nếu môi trường có dữ liệu nhạy cảm.**

### 9.2. env_file của service đưa biến vào container

~~~yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./api.env
    environment:
      LOG_LEVEL: warning
~~~

`env_file` tại `services.api` cấp biến vào **container environment**. Nó không đồng nghĩa với flag CLI `--env-file`. Nếu `api.env` chứa `LOG_LEVEL=info`, `environment.LOG_LEVEL=warning` của service thường có ưu tiên cao hơn.

### 9.3. Shell có thể âm thầm thay giá trị .env

Giả sử `.env` chứa:

~~~dotenv
IMAGE_TAG=1.0
~~~

nhưng shell của người vận hành đã có:

~~~bash
export IMAGE_TAG=2.0
~~~

Với `image: "example/api:${IMAGE_TAG:-latest}"`, giá trị từ shell thường được ưu tiên cho interpolation, dẫn đến tag `2.0`. **Không nên chỉ nhìn file `.env` để tuyên bố hiệu lực của mô hình.**

Trong CI, nên chỉ định nguồn môi trường một cách rõ ràng, log các **giá trị không nhạy cảm** cần đối chiếu và sử dụng `config` để kiểm tra image reference kết quả.

### 9.4. Single-quoted và dấu dollar literal

Trong file `.env`, cú pháp quote có quy tắc riêng: single-quoted values thường được hiểu literal, còn unquoted/double-quoted values có thể được interpolation.

Đối với Compose YAML, `$$` có thể được dùng khi muốn **giữ dấu dollar để shell bên trong container diễn giải lúc chạy**:

~~~yaml
services:
  worker:
    image: alpine:3.21
    environment:
      RUN_MODE: test
    command:
      - sh
      - -c
      - 'echo "$$RUN_MODE"'
~~~

Nếu chỉ viết `"$RUN_MODE"` trong Compose file, Compose có thể cố nội suy theo môi trường **host/CLI** trước khi container được tạo. `$$RUN_MODE` ngăn Compose tiêu thụ giá trị đó; shell trong container sẽ nhận và mở rộng `$RUN_MODE`.

**Chú ý:** đây là cách escape cho trường hợp command có shell; exec-form command không qua shell sẽ không tự diễn giải biến như một shell script.

## 10. docker compose config: bộ công cụ kiểm tra mô hình cuối

`docker compose config` phân tích Compose files, hợp nhất, nội suy, chuẩn hóa ký pháp ngắn và hiển thị application model theo cấu hình/phiên bản CLI.

| Lệnh | Mục đích | Giới hạn |
| --- | --- | --- |
| `docker compose config` | Xem effective model dạng YAML mặc định | Không kiểm chứng container thật |
| `config --quiet` / `config -q` | Kiểm tra cấu hình và trả exit code | Không in model để review |
| `config --format json` | Xuất model dạng JSON để kiểm thử tự động | Schema/output phụ thuộc CLI version |
| `config --environment` | In giá trị môi trường Compose dùng cho interpolation | Có thể lộ thông tin nhạy cảm |
| `config --variables` | Xem biến được tham chiếu/default | Không có nghĩa mọi biến sẽ vào container |
| `config --services` | Liệt kê service names | Không bảo đảm các service đã start |
| `config --profiles` | Liệt kê các profile định nghĩa | Không tự chứng minh profile nào được bật |
| `config --images` | Liệt kê image references trong model | Không chứng minh image đã pull/build |
| `config --networks` | Liệt kê network names | Không chứng minh network đã tạo |
| `config --volumes` | Liệt kê volume names | Không chứng minh volume đã tồn tại |
| `config --hash` | In hash cấu hình cho từng service | Không phải OCI image digest hay bằng chứng mã nguồn |
| `config --no-interpolate` | Bỏ nội suy để quan sát biểu thức gốc | Không phải model deploy chuẩn |
| `config --no-path-resolution` | Giữ paths chưa chuẩn hóa để debug | Không thay thế xác minh mount source |
| `config --no-env-resolution` | Không giải quyết service env_file ở mức config output | Khác với bỏ interpolation toàn bộ |
| `config --no-normalize` | Giảm một phần chuẩn hóa để debug | Không phải cấu hình production tiêu chuẩn |

**Không tự giả định mọi option đều có trên Compose CLI rất cũ.** Kiểm tra `docker compose version` và `docker compose config --help` của môi trường đang sử dụng.

### 10.1. Bắt đầu bằng --quiet để fail-fast

~~~bash
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet
~~~

Nếu Compose báo lỗi syntax, unresolved required variable, missing file hoặc model conflict, **không tiếp tục `up`**. Nếu `--quiet` thành công, đó vẫn chỉ là **một tầng xác minh**.

### 10.2. Xem YAML trước, JSON cho kiểm thử tự động

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config

docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json
~~~

YAML phù hợp cho review thủ công; JSON phù hợp với `jq`, script kiểm tra policy hoặc so sánh các trường cụ thể. Cả hai đều dựa trên cùng effective model nếu flags, env, project directory và CLI version không thay đổi.

### 10.3. --services và --profiles

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --services

docker compose -f compose.yaml -f compose.prod.yaml \
  config --profiles
~~~

Trong lab, `jobs` là profile của `worker`. Việc `config --services` liệt kê một service không có nghĩa `docker compose up` không kèm profile sẽ luôn khởi động service ấy. Profile điều khiển **lựa chọn service cho hành động** theo quy tắc Compose, không phải lúc nào cũng loại hẳn service khỏi model đầu ra.

Có thể bật profile:

~~~bash
docker compose --profile jobs \
  -f compose.yaml -f compose.prod.yaml \
  config
~~~

Với production, hãy dùng chính profile flags sẽ được dùng khi gọi `up`; không chỉ nhìn output từ `config` của một lệnh khác.

### 10.4. --hash không phải hash của image

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --hash
~~~

Hash được Compose tính cho cấu hình service phục vụ nhận diện thay đổi theo implementation. **Nó không phải Docker/OCI manifest digest**, cũng không tự chứng minh artifact đã ký/provenance hay nội dung image đang chạy đúng release.

Nếu cần kiểm chứng image triển khai, sử dụng image digest và kiểm tra registry/image metadata theo quy trình supply-chain riêng.

### 10.5. Những flag giúp quan sát chứ không nên dùng để lách lỗi

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  config --no-interpolate

docker compose -f compose.yaml -f compose.prod.yaml \
  config --no-path-resolution
~~~

Những flag này hữu ích khi đặt câu hỏi **“Compose đã biến đổi nguồn thế nào?”**. Không nên dùng chúng để bỏ qua một lỗi required variable hoặc che path bị giải quyết sai. Để deploy, phải dùng mô hình được kiểm chứng với đầy đủ interpolation/path resolution.

## 11. Kiểm tra trước khi triển khai bằng một release checklist

Trong CI/CD, nên khóa ba đầu vào:

~~~text
(1) Danh sách Compose files và thứ tự
(2) Project name / project directory / profiles
(3) Nguồn biến môi trường và giá trị đã duyệt
                 |
                 v
        docker compose config -q
                 |
                 v
        Phân tích effective YAML/JSON
                 |
                 v
        Kiểm tra chính sách release
                 |
                 v
        docker compose up / rollout
                 |
                 v
        Runtime inspection + smoke tests
~~~

### 11.1. Kiểm tra field quan trọng bằng jq

Giả sử đã dùng `compose.yaml` và `compose.prod.yaml` trong lab:

~~~bash
# Kiểm tra image tham chiếu được chọn
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -r '.services.api.image'

# Kiểm tra port công bố: chỉ một entry và bind host loopback
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.ports | length == 1) and
         (.services.api.ports[0].host_ip == "127.0.0.1") and
         (.services.api.ports[0].published == "18090")'

# Kiểm tra không còn DEBUG
docker compose -f compose.yaml -f compose.prod.yaml \
  config --format json |
  jq -e '(.services.api.environment | has("DEBUG")) | not'
~~~

Nếu kiểm tra `jq` trả exit code khác 0, pipeline cần dừng và báo nguyên nhân. Không sử dụng `jq` chỉ để in JSON rồi **bỏ qua exit code**.

### 11.2. Cần kiểm tra mount source và quyền

Một kiểm tra policy có thể yêu cầu:

- Production không có bind mounts trỏ vào source code local hoặc thư mục development.
- Các mounts nhạy cảm được đặt read-only nếu service không cần ghi.
- Không publish database/debug ports trên `0.0.0.0` ngoài ý muốn.
- Không có `privileged: true`, `network_mode: host` hay `pid: host` nếu chính sách không cho phép.
- Có CPU/memory limits phù hợp và healthcheck đúng mục đích.
- Secrets/configs được cấp tới đúng service, không có token in trong environment/command.
- Image được pin bằng digest/được duyệt theo policy nếu yêu cầu triển khai tái lập.

**Config file hợp lệ không có nghĩa config an toàn.** Những checks trên phải dựa vào chính sách và bối cảnh thực tế, không chỉ parser YAML.

### 11.3. Giữ cùng file list từ config sang up

Nếu đã validate:

~~~bash
docker compose \
  -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet
~~~

thì bước áp dụng tương ứng cần dùng **cùng `-p`, `-f` theo cùng thứ tự**, cùng các profile và biến môi trường đã duyệt:

~~~bash
# Ví dụ triển khai lab có kiểm soát; không chạy khi chưa review
docker compose \
  -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml \
  up -d
~~~

Nếu `config` được chạy với `--env-file prod.env` nhưng `up` không dùng cùng file hoặc shell environment đã đổi, **bản đã kiểm tra không còn là bản được áp dụng**.

Trong quy trình production thật, cần kiểm tra artifact image, readiness, migration, backup và khả năng rollback; `up -d` một mình không cung cấp rollout không gián đoạn hay high availability.

## 12. Compose file merging khác YAML anchors, extends và include

Ba cơ chế hỗ trợ tái sử dụng cấu hình nhưng có mục tiêu khác nhau.

| Cơ chế | Dùng để làm gì? | Điểm không nên nhầm |
| --- | --- | --- |
| `-f base -f override` | Ghép nhiều Compose files thành một model theo thứ tự | Relative paths dựa trên base Compose file |
| YAML anchors / aliases | Tái sử dụng YAML nodes **trong một tài liệu YAML** | Không tự chia sẻ anchor giữa các file độc lập |
| `x-*` extension fields | Chứa fragment/meta tùy biến để dùng với anchors hoặc công cụ | Không tự thành runtime option của Docker |
| `extends` | Kế thừa cấu hình từ service khác theo spec | Có merge rules và yêu cầu references riêng |
| `include` | Nạp thêm application models, hỗ trợ modular hóa | Không giống một override tuyến tính `-f` |

### 12.1. YAML anchor không xuyên file

~~~yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_MODE: standard

services:
  api:
    image: alpine:3.21
    environment:
      <<: *common-env
      API_MODE: http

  worker:
    image: alpine:3.21
    environment:
      <<: *common-env
      WORKER_MODE: async
~~~

Anchor `&common-env` và alias `*common-env` chỉ hoạt động trong tài liệu YAML có anchor được định nghĩa. Không viết một alias trong `compose.prod.yaml` rồi mặc định nó đọc được anchor khai báo ở `compose.yaml` trước đó; files được parse và ghép theo các bước riêng.

### 12.2. Khi nào dùng extends/include?

Dùng `extends` khi mục tiêu là tái sử dụng **cấu hình service** và chấp nhận các quy tắc kế thừa/merge. Dùng `include` khi muốn tổ chức ứng dụng nhiều module có file Compose, base directory và dependency resource riêng. Dùng `-f` khi chỉ cần base + một vài lớp override đơn giản.

**Đừng dùng cơ chế phức tạp để né việc kiểm tra model cuối**. Bất kể cấu trúc source là gì, kết quả `docker compose config` và runtime inspection vẫn quan trọng.

## 13. Những lỗi phổ biến và cách điều tra

| Hiện tượng | Nguyên nhân điển hình | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Thêm `ports` ở override nhưng base port vẫn có | Port entry mới có unique key khác, nên được append | `config --format json`, `!override` khi tương thích |
| Ghi `ports: []` nhưng không xóa port | Sequence rỗng không tự reset giá trị đã merge | `!reset []` hoặc `!override []` |
| Trường `DEBUG` của base vẫn có trong production | Mapping merge giữ key không bị override | `!reset null` ở key, kiểm tra environment |
| Đổi volume source nhưng path target giữ nguyên | Unique volume key theo target, nguồn bị thay/merge | Xem `config` và `.Mounts` sau `up` |
| Ghi đè `command` và command cũ không chạy nữa | Shell command là ngoại lệ replace | Xem `services.api.command` cuối |
| File trong subfolder bind nhầm đường dẫn | Relative paths của mọi `-f` dựa base file đầu | `config`, `--no-path-resolution`, `--project-directory` |
| `!override` gây lỗi parse | Compose CLI quá cũ/implementation không hỗ trợ | Kiểm tra version, sử dụng cách thay thế tương thích |
| Interpolation ra giá trị rỗng | Biến shell/.env không tồn tại, thiếu guard | Dùng `${VAR:?message}`, `config --environment` |
| `.env` đặt TAG=1 nhưng config nhận TAG=2 | Shell environment có ưu tiên cao hơn | Xem `config --environment`, chuẩn hóa CI env |
| Thay `services.api.environment.TAG` nhưng `image` không đổi | Environment runtime không phải nguồn interpolation | Dùng `--env-file`/shell hoặc override `image` |
| `--env-file` và `env_file:` bị nhầm | Cái thứ nhất cấp biến nội suy cho CLI, cái sau cấp biến vào container | Xác định hai giai đoạn và dùng `config` |
| `config -q` pass nhưng app không chạy | Validation model không kiểm tra startup/runtime | `up`, `ps`, `logs`, `inspect`, smoke test |
| `config --services` có worker nhưng `up` không chạy worker | Service nằm trong optional profile | `config --profiles`, `--profile jobs` |
| Một người chạy khác project name dẫn đến tài nguyên khác | `-p`, top-level name, env khác | Xác minh project name, labels và context |
| Compose dùng image/tag khác sau deploy | File/env khác giữa config và up, tag mutable | Lock inputs, pin image digest khi cần |
| Override dev được đưa vào prod | Danh sách `-f` nhầm, bind mounts/ports được kế thừa | Kiểm tra path/ports/volumes JSON, dùng danh sách tách biệt |
| `docker compose restart` không áp cấu hình mới | Restart không phải merge/recreate model mới | `up -d` và inspect container đã áp cấu hình |
| Tham chiếu relative path từ Docker context remote sai | Source path thuộc host daemon, không phải máy local CLI | Xem context, host/VM và mount path |
| Chạy `down` sai project xóa nhầm service của stack khác | Sai `-p`, `-f` hoặc project scope | Kiểm tra tên/label trước hành động destructive |
| Secret xuất hiện trong output `config --environment` | In nguyên env phục vụ interpolation ra stdout | Không log công khai; dùng secret manager và redaction |

### 13.1. Chuỗi lệnh read-only để điều tra

~~~bash
# Kiểm tra Docker context, Compose CLI
docker context show
docker compose version

# In danh sách file theo đúng dự kiến (phải biết từ workflow)
docker compose -f compose.yaml -f compose.prod.yaml config --quiet

# Xem model đã ghép
docker compose -f compose.yaml -f compose.prod.yaml config

# Xem nguồn nội suy / biến (CHỈ khi output được bảo vệ)
docker compose -f compose.yaml -f compose.prod.yaml config --environment
docker compose -f compose.yaml -f compose.prod.yaml config --variables

# Xem dịch vụ, profile và image
docker compose -f compose.yaml -f compose.prod.yaml config --services
docker compose -f compose.yaml -f compose.prod.yaml config --profiles
docker compose -f compose.yaml -f compose.prod.yaml config --images

# Khi runtime đã có, đối chiếu project và containers
docker compose -f compose.yaml -f compose.prod.yaml ps
~~~

Các lệnh `config` không yêu cầu phải chạy `up` trước, nhưng **cần các source files và paths hợp lệ**; một số tùy chọn có thể phụ thuộc CLI version và các môi trường giải quyết files/registry.

### 13.2. Quy trình xác định cấu hình nào thực sự thắng

~~~mermaid
flowchart TD
    A["Effective config không như dự kiến"] --> B{"Đúng -f order / COMPOSE_FILE / -p?"}
    B -->|Không| F1["Sửa input file list và project scope"]
    B -->|Có| C{"Biến nội suy đã đúng?"}
    C -->|Không| F2["Kiểm tra shell/.env/--env-file<br/>và interpolation per-file"]
    C -->|Có| D{"Kiểu field cần merge đặc biệt?"}
    D -->|Có| F3["Kiểm tra ports/volumes/configs/secrets,<br/>command và !reset/!override"]
    D -->|Không| E{"Relative paths theo base file đúng?"}
    E -->|Không| F4["Sửa path hoặc project directory"]
    E -->|Có| G["So sánh config --format json<br/>và model đã duyệt"]
    F1 --> G
    F2 --> G
    F3 --> G
    F4 --> G
    G --> H["Nếu deploy: kiểm tra docker inspect,<br/>logs, health và traffic"]
~~~

Thay đổi **một nguyên nhân** tại một thời điểm, rồi chạy lại chính câu lệnh `config` đã dùng lúc đầu. Không đảo `-f`, đổi shell env và sửa file cùng lúc nếu muốn điều tra root cause rõ ràng.

## 14. Các nguyên tắc bảo mật khi sử dụng override files

### 14.1. Một override cũng là một thay đổi quyền truy cập

Một file override có thể:

- Thêm `ports: ["0.0.0.0:..."]` để vô tình expose API.
- Gắn `/var/run/docker.sock` vào container hoặc đặt `privileged: true`.
- Thay named volume production bằng bind mount vào thư mục host.
- Thêm service vào network mà nó không nên được truy cập.
- Bỏ healthcheck, `read_only`, memory/CPU limits hoặc thay user thành root.
- Thay image tag/digest sang một artifact chưa được duyệt.
- Thay config/secret source hoặc target làm lộ dữ liệu.

Do đó, một override file cần được **code review như cấu hình hạ tầng và an ninh**, không chỉ như tiện ích phát triển.

### 14.2. Đừng dùng environment variables làm kho bí mật

Biến shell/`.env` có thể được Compose đưa vào YAML sau interpolation. `docker compose config --environment`, build logs, CI logs hoặc `docker inspect` có thể làm lộ giá trị nhạy cảm.

Nếu cần credentials cho runtime, ưu tiên secret manager, Docker/Compose secrets với hiểu biết về implementation backend và bảo vệ file nguồn. Nếu cần token tại build, dùng BuildKit secret mounts thay vì `ARG`/`ENV` chứa bí mật.

### 14.3. Ghép config không thay thế artifact pinning

Ngay cả khi `docker compose config` luôn ra đúng `image: example/api:stable`, một tag registry có thể thay đổi nội dung sau khi được duyệt. Nếu cần tái lập, hãy dùng **digest đã được xác minh**, giữ release record và kiểm tra image thực tế.

Cũng tương tự, `config --hash` là hash của cấu hình service theo Compose, không chứng minh digest image hay SBOM/provenance.

### 14.4. Kiểm tra scope của lệnh phá hủy

~~~bash
docker compose -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml ps

# Chỉ khi đã xác nhận đúng project và chấp nhận tác động
docker compose -p compose-merge-lab \
  -f compose.yaml -f compose.prod.yaml down
~~~

`docker compose down --volumes` có thể xóa named volumes được Compose quản lý và làm mất dữ liệu. Không dùng cờ này chỉ để “refresh config” khi đang có database/uploads hoặc state cần bảo toàn.

## 15. Câu hỏi tự kiểm tra

1. **`-f base -f override` ghép file theo thứ tự nào?** Từ trái sang phải; file sau có thể bổ sung/ghi đè theo merge rules.
2. **Không có `-f`, `compose.override.yaml` được xử lý ra sao?** Có thể được tự động nạp cùng file nền mặc định nếu tồn tại.
3. **Khi có `-f base -f prod`, Compose có tự nạp `compose.override.yaml`?** Không, chỉ các file đã chọn.
4. **Mapping `environment` từ base có ba khóa, override sửa một khóa: hai khóa còn lại ra sao?** Thường được giữ lại.
5. **Scalar `image` trong override trùng service có thể thắng base không?** Có.
6. **Danh sách `ports` ở override luôn thay hoàn toàn base ports không?** Không; các entries có unique key khác có thể được thêm.
7. **Uniqueness của `ports` dựa những yếu tố nào?** Host IP, container target port, host published port, protocol.
8. **Uniqueness của `volumes` theo gì?** Đường dẫn target trong container.
9. **Configs và secrets service-level có uniqueness theo gì?** Target mount path.
10. **`command` ở file sau có được nối với command trước không?** Không, command là ngoại lệ replace.
11. **Muốn xóa port cũ, viết `ports: []` có chắc đúng không?** Không; dùng `!reset []`/`!override []` khi CLI hỗ trợ.
12. **`!override` dùng khi nào?** Khi muốn thay hoàn toàn field, bỏ quy tắc merge mặc định.
13. **Tại sao phải kiểm tra phiên bản Compose khi dùng `!override`?** Không phải mọi phiên bản hỗ trợ custom tag này.
14. **Path trong override ở subfolder thường được giải quyết theo thư mục nào?** Theo base Compose file đầu tiên, hoặc project directory được cấu hình.
15. **`include` và `-f` merge có cùng xử lý relative paths không?** Không; `include` có quy tắc project directory riêng cho included model.
16. **Interpolation của `${VAR}` xảy ra trước hay sau khi merge?** Trước merge, theo từng file.
17. **Service `environment.TAG: 2.0` có tự đổi `image: api:${TAG}` của base không?** Không; môi trường container khác môi trường nội suy của CLI.
18. **`.env` có tự đưa mọi biến vào container không?** Không; phải được tham chiếu qua Compose model hoặc env_file/environment.
19. **`--env-file` CLI và `services.api.env_file` khác gì?** Một bên cấp giá trị nội suy model, một bên cấp environment vào container.
20. **Vì sao shell `IMAGE_TAG` có thể thắng `.env`?** Shell environment thường ưu tiên cao hơn trong interpolation.
21. **`docker compose config --quiet` làm gì?** Kiểm tra cấu hình và trả exit code, không in effective model.
22. **`config --format json` hữu ích khi nào?** CI/policy tests với parser như `jq`.
23. **`config --environment` có thể gây rủi ro gì?** Lộ thông tin nhạy cảm nếu in vào log/terminal công khai.
24. **`config --services` có chứng minh service đã chạy không?** Không.
25. **`config --hash` có phải OCI image digest không?** Không.
26. **Nếu config prod hợp lệ nhưng chứa bind mount dev, lỗi do đâu?** Merge đã kế thừa mount từ dev file do sai danh sách `-f`.
27. **Vì sao test `config` và `up` phải dùng cùng flags/env?** Nếu khác, mô hình đã duyệt không còn là mô hình triển khai.
28. **YAML anchor có dùng xuyên hai Compose files không?** Không; anchor chỉ có phạm vi tài liệu YAML.
29. **Vì sao healthcheck/CPU limits cũng cần review sau override?** Chúng có thể bị thay/reset, làm ứng dụng mất bảo vệ hoặc tạo độ trễ.
30. **Khi `config` pass, đã đủ chứng minh hệ thống an toàn/khỏe chưa?** Không; còn cần image verification, runtime mounts/ports, health, logs và smoke tests.

## Tài liệu chính thức

- [Docker Docs – Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): thứ tự file, override mặc định, base directory.
- [Compose Specification – Merge](https://docs.docker.com/reference/compose-file/merge/): scalar/mapping/sequence, uniqueness, `!reset`, `!override`.
- [Docker Docs – docker compose](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory`, profiles, `COMPOSE_FILE`.
- [Docker Docs – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): các flags kiểm tra YAML/JSON, environment, variables, paths và hash.
- [Compose Specification – Interpolation](https://docs.docker.com/reference/compose-file/interpolation/): cú pháp `${VAR}`, `$$`, interpolation per-file trước merge.
- [Docker Docs – Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, shell, `--env-file`.
- [Docker Docs – Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): phân biệt env trong container và env dùng để nội suy.
- [Docker Docs – Services](https://docs.docker.com/reference/compose-file/services/): `environment`, `env_file`, `command`, `ports`, `volumes`.
- [Docker Docs – Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): lựa chọn merge, extends, include.
- [Compose Specification – Include](https://docs.docker.com/reference/compose-file/include/): phân chia model và base directory khi include.
- [Docker Docs – Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): bật/tắt dịch vụ tùy chọn theo profile.

**Mô hình ghi nhớ:** **Thứ tự `-f` xác định ưu tiên**; mappings hợp nhất theo khóa, scalars thường bị thay, sequences thường được bổ sung nhưng **ports/volumes/configs/secrets có khóa duy nhất**, còn `command`/`entrypoint`/`healthcheck.test` là ngoại lệ replace. **`!reset` xóa, `!override` thay hẳn** khi CLI hỗ trợ. Paths tương đối của nhiều `-f` dựa trên **base file đầu tiên**, còn interpolation xảy ra **trước merge theo từng file**. Mọi môi trường đều phải chạy **`docker compose config` bằng đúng file list, project name và env nguồn của lần deploy**, rồi mới xác minh Docker Engine runtime.
