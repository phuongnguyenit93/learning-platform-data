# Khai báo `environment` bằng mapping hoặc danh sách trong Docker Compose

## Mục tiêu học tập

Trong một ứng dụng nhiều container, mỗi service cần thông tin cấu hình riêng: địa chỉ kết nối database, chế độ chạy, mức log, số lần retry hoặc cờ bật tính năng. Docker Compose dùng thuộc tính `services.<tên-service>.environment` để khai báo **biến môi trường được cấp cho tiến trình trong container**.

Hai cách viết phổ biến có cùng mục tiêu:

- **Mapping:** mỗi tên biến là một khóa YAML, giá trị đặt sau dấu hai chấm.
- **Danh sách (list/sequence):** mỗi phần tử là một chuỗi `KEY=VALUE` hoặc chỉ `KEY`.

Bài thuộc chương **Biến môi trường container** trong module Docker Compose. Sau khi học, bạn có thể:

1. Viết được cả hai dạng `environment`, chuyển đổi giữa chúng mà không làm thay đổi ý nghĩa.
2. Phân biệt biến **có giá trị**, biến **có giá trị rỗng** và biến **không được cấp vào container**.
3. Hiểu mối quan hệ giữa `environment`, `env_file`, `.env`, biến môi trường trên host và `docker compose run -e`.
4. Tránh các lỗi YAML khi dùng `true`, `false`, số, dấu hai chấm, dấu bằng và nội suy `${VAR}`.
5. Xác minh biến có thực sự vào container bằng `docker compose config` và `docker compose exec`.
6. Dùng cơ chế secret thích hợp cho mật khẩu/token, kết hợp biến cấu hình với network, volume và healthcheck của stack phát triển/kiểm thử tích hợp.

> Ví dụ dùng Docker Compose v2 (`docker compose`), Docker Engine đang hoạt động và máy có thể tải image. Nội dung tập trung vào **biến runtime** của container, không phải chỉ các giá trị thay thế trong file YAML.

## 1. Bản chất của `environment`

Giả sử service `web` cần ba biến: `APP_MODE=development`, `LOG_LEVEL=info` và `RETRY_COUNT=3`. Khi container được tạo, Compose đưa những cặp tên–giá trị này vào môi trường của tiến trình chính. Ứng dụng có thể đọc chúng qua API phù hợp, chẳng hạn `os.getenv` trong Python hoặc `process.env` trong Node.js.

Điểm quan trọng: **Biến môi trường là chuỗi**, không phải các đối tượng boolean hay integer của ngôn ngữ lập trình. Nếu Python đọc `RETRY_COUNT`, kết quả ban đầu là chuỗi `"3"`; ứng dụng phải tự chuyển kiểu và kiểm tra giá trị hợp lệ.

~~~mermaid
flowchart LR
    A["compose.yaml<br/>services.web.environment"] --> C["Compose đọc/chuẩn hóa<br/>cấu hình"]
    B[".env, --env-file hoặc<br/>biến host cho nội suy"] --> C
    C --> D["Docker Engine<br/>tạo container"]
    D --> E["Tiến trình web nhận<br/>APP_MODE, LOG_LEVEL, RETRY_COUNT"]
    F["env_file của service"] --> C
~~~

| Nơi khai báo | Tác dụng |
|---|---|
| `services.web.environment` | Ghi rõ các biến sẽ cấp cho container `web`. |
| `services.web.env_file` | Nạp nhiều cặp biến từ file để cấp cho container `web`; `environment` có độ ưu tiên cao hơn khi cùng tên. |
| File `.env` dùng để Compose nội suy | Cung cấp giá trị cho biểu thức `${NAME}` trong mô hình Compose; không tự đưa tất cả biến vào mọi container. |
| Biến đã đặt trong shell gọi Compose | Có thể được dùng làm nguồn nội suy và để giải quyết mục `environment` chỉ ghi tên. |
| `services.web.secrets` | Cấp tệp bí mật cho container được phép đọc; phù hợp hơn với mật khẩu/token khi ứng dụng hỗ trợ. |

`environment` là thuộc tính **của từng service**. Nếu `web` có `LOG_LEVEL=debug` thì `worker` không tự nhận biến đó. Muốn hai service dùng cùng thông số, bạn phải khai báo cho cả hai hoặc tổ chức file/cấu hình dùng chung theo quy tắc Compose.

## 2. Cách 1 — Mapping: `KEY: VALUE`

Dạng mapping là một YAML object:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    environment:
      APP_MODE: "development"
      LOG_LEVEL: "info"
      RETRY_COUNT: "3"
      FEATURE_ENABLED: "false"
~~~

Ở đây, bốn tên biến là các khóa trong `environment`. Mỗi giá trị được truyền vào môi trường container ở dạng văn bản. Cách viết này phù hợp khi bạn muốn đọc nhanh nhiều biến, so sánh cấu hình ở code review và dùng những giá trị nội suy dài.

### 2.1. Giá trị có thể chứa dấu đặc biệt

~~~yaml
environment:
  API_URL: "http://api:8000/v1"
  DISPLAY_NAME: "Compose development stack"
  REQUEST_HEADER: "X-Lab: enabled"
  RETRY_POLICY: "initial=2;max=5"
~~~

Đặt dấu nháy quanh giá trị có dấu `:`, khoảng trắng hoặc ký tự có thể gây nhầm cho YAML để tránh lỗi parse. Dấu nháy thuộc cú pháp YAML; nó không trở thành một phần của giá trị trong container.

### 2.2. Boolean và số nên đặt trong dấu nháy

Ví dụ dễ sai:

~~~yaml
environment:
  FEATURE_ENABLED: false
  RETRY_COUNT: 3
~~~

`false` có thể bị YAML hiểu thành boolean thay vì chuỗi; cấu hình có thể bị Compose từ chối tùy trường hợp. Nên viết:

~~~yaml
environment:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
~~~

Cũng cần cẩn thận với các từ thường được YAML diễn giải đặc biệt, ví dụ `true`/`false` và những biểu diễn số. Thói quen **quote giá trị** giúp ý định cấp chuỗi cho container rõ ràng và nhất quán giữa môi trường.

### 2.3. Mapping cho biến rỗng và biến chưa có giá trị

Ba khai báo sau có ý nghĩa khác nhau:

~~~yaml
environment:
  HAS_VALUE: "enabled"
  INTENTIONALLY_EMPTY: ""
  OPTIONAL_FROM_HOST:
~~~

- `HAS_VALUE` chắc chắn nhận chuỗi `enabled`.
- `INTENTIONALLY_EMPTY` được đặt thành **chuỗi rỗng**, tức biến tồn tại nhưng độ dài giá trị bằng 0.
- `OPTIONAL_FROM_HOST:` không ghi giá trị. Compose cố gắng giải quyết biến từ nguồn môi trường khả dụng của invocation; nếu không tìm được, biến có thể **không được cấp** cho container.

`OPTIONAL_FROM_HOST:` không phải là cách đáng tin cậy để diễn đạt `OPTIONAL_FROM_HOST=""`. Khi muốn biến tồn tại với giá trị rỗng, hãy dùng hai dấu nháy kép `""`. Khi muốn bắt buộc phải có một giá trị cụ thể, dùng nội suy có kiểm tra như `${REQUIRED_VAR:?Required variable missing}` thay vì để trống rồi hy vọng ứng dụng tự hiểu.

## 3. Cách 2 — Danh sách: `- KEY=VALUE` hoặc `- KEY`

Cùng bốn biến ở phần 2 có thể viết theo dạng sequence:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    environment:
      - "APP_MODE=development"
      - "LOG_LEVEL=info"
      - "RETRY_COUNT=3"
      - "FEATURE_ENABLED=false"
~~~

Mỗi phần tử của list là **một chuỗi** theo dạng `KEY=VALUE`. Compose phân tách tại dấu bằng đầu tiên để xác định tên biến và nội dung giá trị.

### 3.1. Giá trị có dấu bằng vẫn hợp lệ

~~~yaml
environment:
  - "DATABASE_URL=postgresql://db:5432/app?sslmode=disable"
  - "QUERY=kind=web&region=dev"
  - "MESSAGE=hello Compose"
~~~

Chẳng hạn `QUERY` nhận chuỗi `kind=web&region=dev`; các dấu `=` sau dấu đầu tiên **vẫn thuộc giá trị**, không tạo thêm biến mới.

### 3.2. `KEY=` khác `KEY`

~~~yaml
environment:
  - "EXPLICITLY_EMPTY="
  - "OPTIONAL_FROM_HOST"
~~~

- `EXPLICITLY_EMPTY=` đặt biến có giá trị chuỗi rỗng, tương đương mapping `EXPLICITLY_EMPTY: ""`.
- `OPTIONAL_FROM_HOST` chỉ cung cấp **tên biến**. Compose cố tìm giá trị trong nguồn môi trường áp dụng; nếu không có thì biến không được cấp vào container.

Điểm dễ nhầm nhất là nghĩ rằng `- OPTIONAL_FROM_HOST` tương đương với `- OPTIONAL_FROM_HOST=`. Thực tế, một cách **đi tìm giá trị**, cách kia **cấp giá trị rỗng**.

### 3.3. Chuyển đổi giữa hai cách khai báo

| Mapping | Danh sách | Ý nghĩa |
|---|---|---|
| `APP_MODE: "development"` | `- "APP_MODE=development"` | Cấp chuỗi `development`. |
| `FEATURE_ENABLED: "false"` | `- "FEATURE_ENABLED=false"` | Cấp chuỗi `false`, không phải boolean. |
| `EMPTY: ""` | `- "EMPTY="` | Có biến với giá trị rỗng. |
| `HOST_HINT:` | `- "HOST_HINT"` | Nhờ Compose giải quyết giá trị; nếu không có thì không cấp biến. |
| `API_URL: "http://api:8000"` | `- "API_URL=http://api:8000"` | Cấp cùng URL nội bộ. |

**Không khai báo cả mapping và list cho cùng một khóa `environment` của cùng service trong một file.** Chỉ chọn một trong hai định dạng; việc lặp khóa YAML có thể gây lỗi hoặc làm mất cấu hình tùy parser.

### Khi nào chọn dạng nào?

Mapping thường dễ đọc, phù hợp với cấu hình có nhiều cặp tên–giá trị, comment từng biến và review sự thay đổi. Danh sách ngắn gọn khi bạn có sẵn dãy chuỗi `KEY=VALUE` hoặc cần **nội suy tên khóa** ở dạng tương đương `"${KEY}=value"`. Chọn dạng dựa trên khả năng bảo trì của dự án; hai dạng đều được Compose hỗ trợ.

## 4. Thực hành: cùng một stack dùng mapping và list

Ta dựng một stack phát triển với `web` chạy HTTP server và `probe` kiểm tra mạng nội bộ. `web` dùng **mapping**, `probe` dùng **list**, cả hai dùng `env_file` làm cấu hình nền. Ví dụ có named volume và healthcheck để liên hệ với ứng dụng nhiều container.

Tạo cấu trúc:

~~~text
environment-lab/
├── compose.yaml
├── .env
└── runtime.env
~~~

### 4.1. File `.env` chỉ cung cấp giá trị nội suy

~~~dotenv
HOST_HTTP_PORT=8080
APP_MODE=development
~~~

Compose dùng `HOST_HTTP_PORT` để điền vào `ports` và `APP_MODE` để điền vào `environment`. Biến trong `.env` **không tự vào container** nếu không được khai báo trong `environment` hoặc `env_file`.

### 4.2. File `runtime.env` được cấp cho container

~~~dotenv
SHARED=from-env-file
LOG_LEVEL=debug
EMPTY_VAR=from-env-file
TEAM=platform
~~~

File này phục vụ mục `env_file` trong từng service. Không đặt credential thật trong file lab. Trong dự án thực tế, đừng commit file chứa token/mật khẩu chỉ vì có tên `*.env`.

### 4.3. File `compose.yaml`

~~~yaml
name: environment-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${HOST_HTTP_PORT:-8080}:8000"
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      SOURCE: "mapping"
      LOG_LEVEL: "info"
      SHARED: "mapping-overrides-file"
      FEATURE_ENABLED: "false"
      RETRY_COUNT: "3"
      EMPTY_VAR: ""
      LAB_OPTIONAL:
    networks:
      - backend
    volumes:
      - web_data:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  probe:
    image: python:3.12-alpine
    command: ["python", "-c", "import time; time.sleep(3600)"]
    env_file:
      - ./runtime.env
    environment:
      - "APP_MODE=${APP_MODE:-development}"
      - "SOURCE=list"
      - "LOG_LEVEL=notice"
      - "SHARED=list-overrides-file"
      - "FEATURE_ENABLED=false"
      - "RETRY_COUNT=3"
      - "EMPTY_VAR="
      - "LAB_OPTIONAL"
    networks:
      - backend
    depends_on:
      web:
        condition: service_healthy

networks:
  backend:

volumes:
  web_data:
~~~

Mô hình sử dụng đầy đủ hai kiểu `environment`:

- `web` cấp biến bằng mapping `KEY: VALUE`.
- `probe` cấp biến bằng list `KEY=VALUE`.
- Cả hai đọc `runtime.env` trước khi Compose áp dụng giá trị ghi đè từ `environment`.
- `web` publish cổng HTTP tới loopback của máy phát triển; `probe` kết nối qua DNS `web` trên mạng `backend` mà không cần publish port.
- `web_data` giữ dữ liệu ở `/srv` khi web bị tạo lại; healthcheck dùng Python để kiểm tra HTTP trong container. `depends_on` cho phép probe chờ web healthy lúc khởi tạo.

`LAB_OPTIONAL` được cố ý để ở dạng **không gán giá trị** nhằm thử tình huống biến có/không có trên host. Trong trường hợp thường gặp là shell và file nguồn nội suy **không** định nghĩa `LAB_OPTIONAL`, biến đó sẽ không xuất hiện trong container. Nếu bạn đã export nó, kết quả có thể khác; đây là hành vi cần quan sát chứ không phải lỗi của Compose.

### 4.4. Kiểm tra cấu hình trước khi chạy

~~~bash
docker compose config -q
docker compose config
~~~

`config -q` kiểm tra Compose có chấp nhận mô hình hay không. `config` cho xem cấu hình hiệu lực, bao gồm giá trị nội suy, các cặp môi trường đã phân giải, mapping cổng và các định nghĩa service.

Khi xem output, hãy kiểm tra `web.environment.LOG_LEVEL` là `info` và `probe.environment.LOG_LEVEL` là `notice` dù `runtime.env` đang chứa `LOG_LEVEL=debug`. Tương tự, `EMPTY_VAR` đã được ghi đè thành chuỗi rỗng trong cả hai service.

Nếu sử dụng:

~~~bash
docker compose config --format json
~~~

bạn có thể dùng công cụ JSON như `jq` để đọc một trường cụ thể:

~~~bash
docker compose config --format json | jq '.services.web.environment'
docker compose config --format json | jq '.services.probe.environment'
~~~

Hãy chú ý `docker compose config` có thể hiển thị giá trị của những biến đã được cấp từ `env_file` hoặc nội suy; không chia sẻ toàn bộ output nếu chứa dữ liệu nhạy cảm.

### 4.5. Chạy hai service và kiểm tra qua HTTP

~~~bash
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:8080/
docker compose logs --tail=30 web probe
~~~

Vì `probe` đợi `web` healthy khi khởi tạo, lần chạy đầu có thể cần một vài chu kỳ healthcheck. HTTP server Python phục vụ thư mục `/srv`; ngay cả khi volume chưa chứa file HTML nào, endpoint gốc thường trả mã HTTP `200` với nội dung liệt kê thư mục.

Nếu `HOST_HTTP_PORT` được đặt khác 8080 từ môi trường shell hoặc file `.env`, phải dùng cổng thực tế. Chạy `docker compose port web 8000` để xem host/port đã publish.

### 4.6. Kiểm tra trực tiếp môi trường của từng container

Cả hai image đều có Python nên có thể dùng cùng một đoạn lệnh để kiểm tra:

~~~bash
docker compose exec -T web python -c "import os; names=['APP_MODE','SOURCE','LOG_LEVEL','SHARED','FEATURE_ENABLED','RETRY_COUNT','EMPTY_VAR','LAB_OPTIONAL','TEAM','HOST_HTTP_PORT']; print({k: os.getenv(k) for k in names})"

docker compose exec -T probe python -c "import os; names=['APP_MODE','SOURCE','LOG_LEVEL','SHARED','FEATURE_ENABLED','RETRY_COUNT','EMPTY_VAR','LAB_OPTIONAL','TEAM','HOST_HTTP_PORT']; print({k: os.getenv(k) for k in names})"
~~~

Các kết quả đáng chú ý khi không có biến host `LAB_OPTIONAL`:

| Biến | `web` (mapping) | `probe` (list) | Vì sao |
|---|---|---|---|
| `APP_MODE` | `development` | `development` | Compose nội suy từ `.env` rồi truyền vào từng service. |
| `SOURCE` | `mapping` | `list` | Giá trị do từng service chỉ định. |
| `LOG_LEVEL` | `info` | `notice` | `environment` ghi đè `LOG_LEVEL=debug` trong `runtime.env`. |
| `SHARED` | `mapping-overrides-file` | `list-overrides-file` | Cùng tên trong `env_file` bị ghi đè bởi `environment`. |
| `FEATURE_ENABLED` | chuỗi `false` | chuỗi `false` | Cả mapping và list đều cấp cùng chuỗi. |
| `RETRY_COUNT` | chuỗi `3` | chuỗi `3` | Ứng dụng có thể tự ép kiểu số nếu cần. |
| `EMPTY_VAR` | `""` | `""` | Biến tồn tại nhưng giá trị rỗng, ghi đè `from-env-file`. |
| `LAB_OPTIONAL` | `None` | `None` | Không có giá trị được giải quyết nên biến không được cấp. |
| `TEAM` | `platform` | `platform` | Được giữ từ `env_file` vì `environment` không ghi đè. |
| `HOST_HTTP_PORT` | `None` | `None` | Dùng cho nội suy port host, chưa được cấp thành biến runtime. |

Trong bảng, `None` là kết quả của `os.getenv` khi biến không tồn tại, **không phải** chuỗi `"None"` được truyền từ Compose.

### 4.7. Kiểm tra network từ container `probe`

~~~bash
docker compose exec -T probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/', timeout=3).status)"
~~~

Kỳ vọng nhận `200`. `web` được tìm qua DNS service trên mạng `backend`. Việc `probe` có `APP_MODE` hay `LOG_LEVEL` không khiến nó tự có quyền kết nối mạng; tên service, network và tiến trình thực tế vẫn phải đúng.

Dọn dẹp sau lab:

~~~bash
docker compose down
~~~

Named volume `web_data` được giữ theo mặc định. Chỉ dùng `docker compose down -v` nếu bạn thật sự muốn xóa dữ liệu trong named volume của project thử nghiệm.

## 5. Nguồn giá trị và thứ tự ưu tiên cần phân biệt

Có **hai bài toán khác nhau**: Compose tìm giá trị để thay `${VAR}` trong YAML, và Compose quyết định **biến cuối cùng được cấp vào container**.

### 5.1. Biến để nội suy mô hình Compose

Ví dụ:

~~~yaml
environment:
  APP_MODE: "${APP_MODE:-development}"
ports:
  - "127.0.0.1:${HOST_HTTP_PORT:-8080}:8000"
~~~

Trong trường hợp đơn giản ở thư mục project:

- Compose có thể lấy `APP_MODE` và `HOST_HTTP_PORT` từ biến đã export trong shell.
- Nếu không có biến shell, Compose có thể dùng file `.env` được đọc theo ngữ cảnh CLI hoặc file chỉ định bằng `--env-file`.
- Cú pháp `:-` cung cấp fallback nếu biến chưa đặt **hoặc rỗng**.
- Các giá trị được điền vào mô hình trước khi container khởi động.

Ví dụ lệnh Bash chỉ ghi đè cho lần gọi hiện tại:

~~~bash
APP_MODE=staging HOST_HTTP_PORT=8090 docker compose config
~~~

Lệnh trên dự kiến cho `APP_MODE=staging` và port host `8090`, dù `.env` ghi giá trị khác.

Với PowerShell:

~~~powershell
$env:APP_MODE = "staging"
$env:HOST_HTTP_PORT = "8090"
docker compose config
~~~

Để quay lại giá trị từ `.env`, hãy bỏ các biến đã đặt trong phiên PowerShell hoặc dùng một terminal sạch. Quy tắc tìm `.env` khi sử dụng `--project-directory` và nhiều file `-f` có chi tiết riêng; trong CI nên chỉ định rõ thư mục, tệp cấu hình và nguồn biến.

### 5.2. Biến cuối cùng trong container

Với cùng một tên biến, thứ tự ưu tiên runtime có thể tóm tắt theo các trường hợp thường gặp:

| Độ ưu tiên | Nguồn giá trị | Ví dụ |
|---|---|---|
| Cao nhất trong lần chạy one-off | `docker compose run -e NAME=VALUE` | Ghi đè biến cho container được tạo bởi `run`. |
| Tiếp theo, khi có nội suy nguồn host | `environment` / `env_file` có giá trị được lấy từ shell, `.env` hoặc `--env-file` theo quy tắc Compose | `APP_MODE: "${APP_MODE}"`. |
| Tiếp theo | Giá trị viết trực tiếp ở `environment` | `LOG_LEVEL: "info"`. |
| Tiếp theo | Giá trị trong `env_file` của service | `LOG_LEVEL=debug`. |
| Thấp hơn | `ENV` mặc định được định nghĩa trong Docker image | Ví dụ `ENV APP_MODE=production` ở Dockerfile. |

Đây là quy tắc tổng quát theo cách Compose giải quyết giá trị và các nguồn runtime; đừng nhầm với quy tắc ưu tiên **chỉ cho nội suy**. Nếu một biến được đặt trong `environment`, giá trị đó ghi đè `env_file` khi cùng tên, **kể cả chuỗi rỗng**. Trường không có giá trị có thể làm biến bị bỏ khỏi môi trường nếu không thể giải quyết; không nên hiểu nó là lời yêu cầu dùng lại giá trị thấp hơn.

### 5.3. Ví dụ `docker compose run -e`

Đã chạy stack lab, thử tạo một container `probe` one-off với `APP_MODE=ci`:

~~~bash
docker compose run --rm -T -e APP_MODE=ci probe \
  python -c "import os; print(os.getenv('APP_MODE'))"
~~~

Kết quả kỳ vọng là `ci` đối với container one-off ấy. Biến của container `probe` lâu dài đã chạy bằng `up -d` **không tự đổi**; `run` tạo một container khác với override chỉ cho invocation đó.

Nếu muốn lấy biến host trong `run`, có thể dùng cú pháp `-e NAME` theo khả năng giải quyết môi trường của Docker Compose. Trong automation, `-e NAME=VALUE` minh bạch hơn vì không phụ thuộc người chạy đã export biến hay chưa.

## 6. Dùng `env_file` cùng mapping hoặc list

`env_file` phù hợp khi nhiều service cần chung tập biến. Trong ví dụ, cả `web` và `probe` đều có:

~~~yaml
env_file:
  - ./runtime.env
~~~

`environment` của từng service chỉ chứa các giá trị **đặc thù hoặc cần ghi đè**. Nếu nhiều file môi trường được khai báo:

~~~yaml
env_file:
  - ./common.env
  - ./local.env
~~~

Compose xử lý các file theo thứ tự; với tên biến trùng nhau, giá trị từ file phía sau có thể ghi đè file trước. Sau đó `environment` của service vẫn có quyền ghi đè theo quy tắc ưu tiên.

**Phân biệt hai dòng dễ nhầm:**

~~~bash
docker compose --env-file .env.test up -d
~~~

đây là tùy chọn CLI chọn file giá trị phục vụ Compose nội suy, còn:

~~~yaml
services:
  web:
    env_file:
      - ./runtime.env
~~~

là khai báo cấp biến vào môi trường **của service web**. Chúng khác vai trò, dù cùng dùng file kiểu `KEY=VALUE`.

### Biến có giá trị rỗng trong file

Trong `runtime.env`, dòng:

~~~dotenv
OPTIONAL_FLAG=
~~~

đặt `OPTIONAL_FLAG` thành chuỗi rỗng. Nếu bỏ hoàn toàn dòng đó, kết quả sẽ phụ thuộc `environment` của service và `ENV` của image. Với yêu cầu cấu hình bắt buộc, nên kiểm tra trong ứng dụng hoặc dùng biểu thức nội suy `${OPTIONAL_FLAG:?required}` ở vị trí thích hợp; không mặc định một biến rỗng là hợp lệ về nghiệp vụ.

### Dạng list thuận tiện khi nội suy tên biến

Nội suy Compose thường áp dụng trên **giá trị YAML**, không tự thay các khóa mapping tùy ý. Nếu thực sự cần tên biến động trong `environment`, dạng list có thể thể hiện qua chuỗi `KEY=VALUE`:

~~~yaml
environment:
  - "${FEATURE_FLAG_NAME:-FEATURE_X}=enabled"
~~~

Ví dụ `FEATURE_FLAG_NAME=FEATURE_X` tạo biến runtime `FEATURE_X=enabled`. Tuy nhiên, nếu không có yêu cầu rõ, tên biến cố định vẫn dễ đọc và dễ kiểm soát hơn.

## 7. Dấu dollar: Compose nội suy trước, ứng dụng đọc biến sau

Giả sử bạn muốn shell bên trong container đọc `APP_MODE`. Khi viết:

~~~yaml
services:
  task:
    image: alpine:3.20
    environment:
      APP_MODE: "development"
    command: ["/bin/sh", "-c", "printf '%s\n' \"$$APP_MODE\""]
~~~

Compose gặp `$$APP_MODE` trong YAML nên giữ lại một dấu `$` cho chuỗi script runtime. Khi container chạy, `/bin/sh` mới mở rộng `$APP_MODE` từ môi trường của container rồi in `development`.

Nếu dùng một dấu dollar:

~~~yaml
command: ["/bin/sh", "-c", "printf '%s\n' \"$APP_MODE\""]
~~~

Compose có thể tìm `APP_MODE` **trong môi trường của tiến trình Compose** khi xử lý file; giá trị `environment.APP_MODE` viết ở service không tự trở thành nguồn để nội suy trường `command`. Nếu host chưa khai báo `APP_MODE`, biểu thức đó có thể bị thay bằng chuỗi rỗng dù container được cấp `APP_MODE=development`.

Tương tự, không cần shell khi chính ứng dụng đọc biến qua API, ví dụ:

~~~bash
docker compose exec -T web python -c "import os; print(os.environ['APP_MODE'])"
~~~

Python đọc runtime environment trực tiếp. Cơ chế `environment` không chạy script shell và không tự mở rộng `$VAR` lần thứ hai bên trong mọi chuỗi.

## 8. Vì sao không nên dùng `environment` để giữ secret?

`environment` phù hợp với các biến như `APP_MODE`, `LOG_LEVEL`, `DB_HOST`, `FEATURE_ENABLED`. Với mật khẩu, token hoặc private key, cần xem xét khả năng lộ qua cấu hình, logs, dump tiến trình hoặc công cụ quan sát Docker.

Ví dụ nên tránh khi có cách an toàn hơn:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_ROOT_PASSWORD: "plain-text-password"
~~~

Giá trị này hiện rõ trong file và có thể xuất hiện trong kết quả `docker compose config` hoặc metadata container. Không nên đưa mật khẩu thật vào Git hay mô tả CI như một biến mặc định.

Image MariaDB hỗ trợ đọc mật khẩu từ file bằng các biến `*_FILE`. Một mẫu phù hợp hơn:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: "app"
      MARIADB_USER: "app"
      MARIADB_PASSWORD_FILE: "/run/secrets/db_password"
      MARIADB_ROOT_PASSWORD_FILE: "/run/secrets/db_root_password"
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Đây là snippet minh họa; trước khi chạy phải tạo file secret hợp lệ, bảo vệ quyền đọc, loại khỏi Git và kiểm tra khởi tạo database. Biến trong `environment` giờ chứa **đường dẫn tới secret**, không chứa giá trị mật khẩu. Trong Compose local, secret file vẫn tồn tại trên host và cần được quản lý an toàn; Compose không tự tạo vault hoặc tự mã hóa mọi credential.

Nếu app cần kết nối DB, đặt `DB_HOST=db` qua mapping hoặc `- "DB_HOST=db"` ở service app; dùng network chung và healthcheck phù hợp. Đừng lấy mật khẩu từ service DB rồi đưa lại vào `environment` ở nơi khác chỉ để “đồng bộ”: hãy cấp đúng secret file cho những service thực sự cần.

Phân biệt thêm: `build.secrets` dùng khi **xây dựng image** với `RUN --mount=type=secret`; `services.<name>.secrets` dùng cho **container đang chạy**. Không tự động cấp secret từ build sang runtime hoặc ngược lại.

## 9. Kiểm tra và xử lý sự cố thực tế

### 9.1. Lệnh nên chạy theo thứ tự

~~~bash
docker compose config -q
docker compose config
docker compose up -d
docker compose ps -a
docker compose logs --tail=100 web probe
~~~

Sau đó kiểm tra trực tiếp biến trong container:

~~~bash
docker compose exec -T web python -c "import os; print(repr(os.getenv('EMPTY_VAR'))); print(repr(os.getenv('LAB_OPTIONAL')))"
~~~

Khi không đặt `LAB_OPTIONAL` ở host, kết quả thông thường:

~~~text
''
None
~~~

Một chuỗi rỗng và biến không tồn tại là hai trạng thái khác nhau. Điều này có thể ảnh hưởng ứng dụng: `os.getenv("X", "fallback")` chỉ dùng fallback khi `X` vắng mặt, chứ không tự thay chuỗi rỗng.

### 9.2. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Compose báo sai kiểu dữ liệu khi dùng `FEATURE_ENABLED: false` | YAML diễn giải boolean không phải chuỗi. | Viết `FEATURE_ENABLED: "false"` hoặc list `- "FEATURE_ENABLED=false"`. |
| Port hoặc mode khác `.env` | Biến shell/`--env-file` có độ ưu tiên khác hoặc dùng nguồn biến không mong đợi. | Xem `docker compose config`, thư mục chạy lệnh và biến shell hiện có. |
| `env_file` có `LOG_LEVEL=debug` nhưng service nhận `info` | `environment.LOG_LEVEL` ghi đè `env_file`. | Kiểm tra mục `environment` của chính service đó. |
| Dùng `- MY_FLAG` nhưng container không có biến | Biến chỉ có tên, không tìm được nguồn giá trị. | Nếu cần rỗng hãy viết `- "MY_FLAG="`; nếu cần giá trị hãy gán rõ. |
| Dùng `MY_FLAG:` và nghĩ là chuỗi rỗng | Không có dấu nháy, Compose có thể cố giải quyết từ môi trường rồi bỏ biến. | Viết `MY_FLAG: ""` nếu cố ý có biến rỗng. |
| Biến trong `.env` không xuất hiện trong container | `.env` phục vụ nội suy; chưa được truyền vào runtime. | Thêm trường `environment` hoặc `env_file` cho service cần nó. |
| Trong container in `$APP_MODE` hoặc rỗng | Nhầm lẫn nội suy Compose và khai triển của shell runtime. | Dùng `$$APP_MODE` khi shell trong container phải tự đọc biến. |
| Đổi `runtime.env` hoặc `environment` rồi chỉ chạy `restart` | Container hiện hữu giữ tập environment lúc được tạo. | Chạy `docker compose up -d` để Compose tạo lại container khi cần. |
| `docker compose config -q` PASS nhưng web không kết nối DB | Cấu hình hợp lệ không bảo đảm DB healthy hoặc credential đúng. | Xem `ps`, `logs`, healthcheck, network và chạy request/truy vấn thật. |
| Credential xuất hiện trong output `config` | Dùng nội suy secret trực tiếp vào `environment`. | Tránh chia sẻ output; chuyển sang runtime secrets khi app hỗ trợ. |

### 9.3. Khi đổi biến sau khi container đang chạy

Bạn sửa `APP_MODE` trong `.env` hoặc `LOG_LEVEL` trong `compose.yaml`. Compose có thể nội suy mô hình **mới** khi chạy `docker compose config`, nhưng tiến trình container đang hoạt động vẫn sử dụng environment được cấp lúc container được tạo.

Để áp dụng cấu hình mới:

~~~bash
docker compose config
docker compose up -d
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE')); print(os.getenv('LOG_LEVEL'))"
~~~

`up -d` sẽ đối chiếu cấu hình mới và tạo lại service nếu cần. `docker compose restart` chỉ restart container hiện tại, không bảo đảm giá trị môi trường mới được áp dụng. Với service chứa dữ liệu, bảo đảm volume dữ liệu vẫn được gắn đúng khi tạo lại container.

### 9.4. Kiểm tra môi trường mà không làm lộ dữ liệu

Có thể dùng `docker compose exec SERVICE printenv` để xem toàn bộ biến, nhưng cách này có thể làm lộ credential nếu container chứa biến nhạy cảm. Trong học tập và khi chẩn đoán production, ưu tiên truy vấn **một tập biến không nhạy cảm** đã biết, như `APP_MODE` hoặc `LOG_LEVEL`, bằng script ngắn có kiểm soát.

Đừng đẩy nguyên output `docker compose config --environment`, `docker inspect` hay `printenv` vào issue/trang tài liệu nếu nó có khả năng chứa token, mật khẩu hoặc đường dẫn nhạy cảm.

## 10. Bài tập thực hành

### Bài A — Chuyển mapping thành danh sách

Viết lại đoạn dưới sang dạng list mà vẫn giữ đúng bốn giá trị:

~~~yaml
environment:
  APP_MODE: "test"
  FEATURE_ENABLED: "true"
  MAX_RETRIES: "5"
  EMPTY_VALUE: ""
~~~

**Đáp án tham khảo:**

~~~yaml
environment:
  - "APP_MODE=test"
  - "FEATURE_ENABLED=true"
  - "MAX_RETRIES=5"
  - "EMPTY_VALUE="
~~~

### Bài B — Phân biệt rỗng và không được cấp

Sử dụng các cặp khai báo:

~~~yaml
# Mapping
environment:
  EMPTY_A: ""
  OPTIONAL_A:

# Danh sách
environment:
  - "EMPTY_B="
  - "OPTIONAL_B"
~~~

Hai khối trên là **hai lựa chọn minh họa riêng**, không được đặt cùng khóa `environment` dưới một service. Hãy chạy mỗi lựa chọn trong một service khác nhau hoặc lần lượt thay cấu hình, giữ cho `OPTIONAL_A`/`OPTIONAL_B` không được định nghĩa trong shell khi thử.

**Tiêu chí đạt:** Giải thích vì sao `EMPTY_A`/`EMPTY_B` có giá trị rỗng, còn `OPTIONAL_A`/`OPTIONAL_B` không được cấp vào container. Kiểm chứng bằng `os.getenv` hoặc `printenv` và exit code của công cụ kiểm tra.

### Bài C — Kiểm tra thứ tự ưu tiên

Trong lab, `runtime.env` có `LOG_LEVEL=debug`, service `web` dùng `LOG_LEVEL: "info"`, service `probe` dùng `- "LOG_LEVEL=notice"`. Hãy chạy:

~~~bash
docker compose up -d
docker compose exec -T web python -c "import os; print(os.getenv('LOG_LEVEL'))"
docker compose exec -T probe python -c "import os; print(os.getenv('LOG_LEVEL'))"
~~~

**Tiêu chí đạt:** Kết quả lần lượt là `info` và `notice`. Hãy giải thích vì sao `env_file` không thể ghi đè giá trị rõ ràng trong `environment`.

### Bài D — Giá trị đến từ Compose hay runtime?

File `.env` chứa `HOST_HTTP_PORT=8090` và `APP_MODE=staging`. Hãy giải thích:

1. Vì sao port publish của `web` thành 8090 nhưng cổng bên trong vẫn là 8000?
2. Vì sao `APP_MODE` xuất hiện trong cả hai container nhưng `HOST_HTTP_PORT` không tự xuất hiện?
3. Nếu shell đã export `APP_MODE=ci`, mô hình hiệu lực sẽ hiển thị giá trị nào?
4. Nếu sau `up -d` bạn sửa `.env`, vì sao cần chạy lại `up -d` để áp dụng environment?

### Bài E — Gắn cấu hình với stack nhiều container

Mở rộng lab bằng một service `db` MariaDB dùng named volume và secret files như mẫu ở phần 8. Chọn mapping hoặc list để cấp các biến **không nhạy cảm**: tên database, user, hostname DB, đường dẫn secret, chế độ log. Giữ `healthcheck` ở `db` và bổ sung `depends_on: condition: service_healthy` cho ứng dụng khi phù hợp.

**Tiêu chí đạt:** `docker compose config -q` chấp nhận cấu hình; `ps` hiển thị service chạy; test kết nối database thật thành công; dữ liệu còn sau `down`/`up` nếu named volume được giữ. Không dùng `down -v` khi muốn giữ dữ liệu thử nghiệm.

## Câu hỏi tự kiểm tra

1. Hai dạng `environment` được Compose hỗ trợ là gì? Dạng nào dễ review khi biến có nhiều giá trị dài?
2. `FEATURE_ENABLED: false` khác gì `FEATURE_ENABLED: "false"` xét theo kiểu dữ liệu YAML?
3. Phân biệt `EMPTY: ""`, `EMPTY:`, `- "EMPTY="` và `- "EMPTY"`.
4. Nếu `env_file` chứa `LOG_LEVEL=debug` nhưng mapping chứa `LOG_LEVEL: "info"`, biến runtime nhận giá trị nào?
5. Vì sao `.env` có `HOST_HTTP_PORT` không làm container tự nhận biến này?
6. Khi nào dùng `docker compose run -e APP_MODE=test` và kết quả đó có thay đổi container đã chạy không?
7. Vì sao một biến môi trường chứa mật khẩu có thể gây rò rỉ khi chia sẻ kết quả `docker compose config`?
8. Làm thế nào kiểm tra biến thực tế mà vẫn tránh in toàn bộ secrets của container?

**Ghi nhớ:** `environment` bằng mapping và danh sách đều cấp **biến runtime** cho từng service. `KEY: ""` và `KEY=` tạo giá trị rỗng; `KEY:` và mục chỉ ghi `KEY` yêu cầu Compose giải quyết giá trị từ môi trường và có thể dẫn đến biến không được cấp. Cần phân biệt rõ `environment` với `env_file`, `.env` dùng cho nội suy và `secrets` dùng cho thông tin bí mật; xác minh kết quả bằng `config`, `exec`, logs và phép thử ứng dụng thực tế.

