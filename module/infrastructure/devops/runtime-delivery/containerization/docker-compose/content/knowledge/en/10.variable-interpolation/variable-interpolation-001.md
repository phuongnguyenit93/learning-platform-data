# Hiểu nội suy biến xảy ra khi Compose đọc mô hình cấu hình

## Mục tiêu học tập

Trong Docker Compose, biểu thức như `${WEB_PORT:-8080}` không phải là câu lệnh được thực thi trong container. Đó là **cú pháp nội suy biến (variable interpolation)**: Docker Compose đọc biểu thức, tìm giá trị theo các nguồn môi trường khả dụng, thay giá trị vào mô hình cấu hình và **sau đó** mới dùng mô hình ấy để tạo hoặc cập nhật tài nguyên Docker.

Vì nội suy diễn ra trước khi container chạy, cùng một file `compose.yaml` có thể cho kết quả khác nhau trên máy phát triển, trong terminal khác hoặc ở pipeline CI. Nếu không nhận ra thời điểm xử lý này, bạn dễ gặp tình huống port được publish sai, tên database khác dự kiến, image tag không đúng hoặc script trong container nhận biến rỗng.

Sau bài này, bạn có thể:

- Mô tả đúng **thời điểm** Compose nội suy biến trong chuỗi đọc file → xử lý mô hình → tạo service.
- Phân biệt biến để **nội suy Compose** với biến **môi trường runtime** của container và biến được xử lý bởi shell bên trong container.
- Dùng `docker compose config`, `--environment` và `--no-interpolate` để quan sát kết quả.
- Giải thích ý nghĩa giá trị mặc định, biến rỗng, biến bắt buộc và escape `$$`.
- Xác định ảnh hưởng của `.env`, `--env-file`, biến đã export trong shell và nhiều file `-f`.
- Áp dụng vào một stack phát triển hoặc kiểm thử tích hợp có service, network, volume và healthcheck, đồng thời tránh đưa secret vào đầu ra cấu hình.

> Môi trường minh họa là Docker Compose v2 với lệnh `docker compose` (có khoảng trắng). Các lựa chọn đường dẫn và nguồn biến có thể phụ thuộc cách gọi Compose và phiên bản đang cài; khi áp dụng cho CI, hãy kiểm tra trực tiếp bằng `docker compose version` và `docker compose config`.

## 1. Nội suy là một bước xử lý mô hình, không phải hành vi của container

Xét một đoạn Compose:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

Nếu Compose nhận được `WEB_PORT=8090` từ nguồn môi trường phù hợp, mô hình sau nội suy có port host 8090. Docker Engine không nhìn thấy biểu thức `${WEB_PORT:-8080}` và không quyết định giá trị này khi Nginx bắt đầu chạy. Compose đã xử lý biểu thức trước bước tạo/cập nhật container.

~~~mermaid
flowchart TD
    A["compose.yaml và các file -f"] --> B["Compose đọc YAML"]
    E["Biến shell, .env hoặc --env-file"] --> C["Nội suy biểu thức trên giá trị YAML"]
    B --> C
    C --> D["Gộp các file, xác thực,<br/>chuẩn hóa mô hình"]
    D --> F["docker compose config<br/>xem mô hình hiệu lực"]
    D --> G["docker compose up / run / build"]
    G --> H["Container, network, volume,<br/>healthcheck và tiến trình runtime"]
    H --> I["Ứng dụng hoặc shell trong container<br/>đọc environment nếu được cấp"]
~~~

Trong thực tế, Compose có thể phân tích YAML và xử lý các bước nội bộ ở cách triển khai riêng, nhưng **ngữ nghĩa cần nhớ** là: nội suy được áp dụng với **từng file trước khi các file Compose được gộp**, rồi mô hình hiệu lực mới phục vụ thao tác như `up` hoặc `build`.

| Giai đoạn | Ai xử lý? | Ví dụ | Điều cần lưu ý |
|---|---|---|---|
| Nội suy cấu hình | Docker Compose CLI | `${WEB_PORT:-8080}` thành `8090` | Xảy ra trước khi container được tạo. |
| Tạo tài nguyên | Compose điều khiển Docker Engine | Gắn `127.0.0.1:8090` vào cổng container 80 | Docker nhận giá trị đã phân giải. |
| Khởi động tiến trình | Runtime container | Nginx hoặc Python bắt đầu xử lý HTTP | Chỉ nhận các biến được truyền vào container. |
| Khai triển biến của shell | `sh`/`bash` nếu ứng dụng thực sự chạy shell | `$APP_MODE` thành `development` | Xảy ra **trong container**, khác nội suy Compose. |

**Điểm dễ nhầm:** File `.env` giúp Compose tìm giá trị khi nội suy; nó **không tự động đưa toàn bộ biến vào mọi container**. Muốn chương trình nhìn thấy biến, bạn cần `environment:`, `env_file:` hoặc cơ chế cấu hình runtime tương đương.

## 2. Thực hành đọc mô hình trước khi chạy stack

Ta dựng một project nhỏ gồm `web` (HTTP server Python) và `smoke` (job kiểm tra HTTP từ cùng network). Đây là ví dụ đủ để quan sát cả nội suy trước khi chạy và biến runtime trong container, không cần chuẩn bị tài khoản hay secret thật.

Tạo cấu trúc:

~~~text
interpolation-lab/
├── compose.yaml
└── .env
~~~

### 2.1. Khai báo `compose.yaml`

~~~yaml
name: interpolation-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      CONFIG_ORIGIN: "${CONFIG_ORIGIN:-compose-default}"
    networks:
      - appnet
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

  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    depends_on:
      web:
        condition: service_healthy
    networks:
      - appnet
    environment:
      APP_MODE: "${APP_MODE:-development}"
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /dev/null http://web:8000/
        printf 'smoke: runtime APP_MODE=%s\n' "$$APP_MODE"

networks:
  appnet:

volumes:
  web_data:
~~~

Các dòng cần quan sát:

- `${WEB_PORT:-8080}` chọn **cổng host**. Cổng bên trong container vẫn là `8000`.
- `${APP_MODE:-development}` và `${CONFIG_ORIGIN:-compose-default}` được thay bằng giá trị Compose nhận lúc đọc file; kết quả mới được truyền vào `environment` của service.
- `$$APP_MODE` ở script của `smoke` được Compose giữ thành `$APP_MODE` để **shell trong container** đọc giá trị runtime.
- `web` và `smoke` cùng mạng `appnet`; job gọi `web:8000` bằng DNS của Compose nên không phụ thuộc port host được nội suy.
- `web_data` là named volume: dữ liệu bên trong volume có vòng đời riêng với container. Tên logic của volume không tự đổi theo `WEB_PORT`.
- `depends_on.condition: service_healthy` giúp job chờ healthcheck HTTP của web ở giai đoạn khởi động. Điều này không thay thế retry ở tầng ứng dụng nếu dependency mất kết nối sau đó.

### 2.2. File `.env` cho việc nội suy

~~~dotenv
WEB_PORT=8080
APP_MODE=development
CONFIG_ORIGIN=dotenv
~~~

Trong tình huống đơn giản, khi chạy lệnh ở thư mục project có `compose.yaml` và `.env`, Compose dùng các biến từ `.env` nếu không có nguồn ưu tiên cao hơn. Không cần đưa file `.env` vào `environment` của service để Compose nội suy ba biểu thức ở trên.

Chạy:

~~~bash
docker compose config -q
docker compose config
~~~

`docker compose config -q` kiểm tra việc Compose chấp nhận mô hình và không in toàn bộ YAML khi thành công. `docker compose config` in mô hình **hiệu lực** sau khi nội suy và chuẩn hóa.

Ví dụ trích lược kết quả dự kiến (cách biểu diễn port và thứ tự field thay đổi tùy bản Compose):

~~~yaml
name: interpolation-lab
services:
  web:
    environment:
      APP_MODE: development
      CONFIG_ORIGIN: dotenv
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
  smoke:
    environment:
      APP_MODE: development
# ... các trường còn lại đã chuẩn hóa ...
~~~

Như vậy, Compose đã thay `${APP_MODE:-development}` thành `development` và `${WEB_PORT:-8080}` thành `8080` **ngay cả khi chưa có container nào được chạy**.

### 2.3. Chạy thử để phân biệt hai thời điểm

~~~bash
docker compose up -d web
docker compose ps
curl -i http://127.0.0.1:8080/
docker compose --profile tests run --rm -T smoke
~~~

Khi web sẵn sàng:

- HTTP request từ host trả về `200 OK` và trang liệt kê thư mục `/srv` (ban đầu có thể trống).
- `smoke` truy cập web qua tên service `web` và in `smoke: runtime APP_MODE=development`.
- Chuỗi `$$APP_MODE` trong file gốc đã được Compose chuyển thành dấu dollar đơn rồi mới do `/bin/sh` khai triển bên trong container smoke.

Dùng `docker compose exec` để quan sát biến runtime thực sự trong web:

~~~bash
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
docker compose exec -T web python -c "import os; print(os.getenv('WEB_PORT'))"
~~~

Dòng thứ nhất dự kiến in `development` vì `APP_MODE` được khai báo trong `environment`. Dòng thứ hai dự kiến in `None`: `WEB_PORT` chỉ được sử dụng để nội suy `ports`, **không được cấp cho container** qua `environment`. Đây là bằng chứng trực tiếp về hai phạm vi khác nhau.

Kết thúc ví dụ:

~~~bash
docker compose down
~~~

`down` mặc định giữ named volume `web_data`. Nếu thực hành với dữ liệu cần giữ, tránh `down -v` vì lệnh này xóa các volume do project quản lý.

## 3. Nguồn giá trị mà Compose dùng để nội suy

Compose có thể lấy giá trị từ môi trường của tiến trình chạy lệnh, file `.env` được Compose tự đọc hoặc file được chỉ định bằng `--env-file`. Trong tình huống đơn giản một file `compose.yaml` và một `.env` tại cùng thư mục, hãy nhớ:

1. **Biến đã được đặt trong shell gọi Compose** có thể ưu tiên hơn giá trị cùng tên trong `.env`.
2. Khi không có biến ở shell, Compose có thể đọc giá trị từ `.env` theo ngữ cảnh thư mục làm việc/project.
3. Với `docker compose --env-file FILE ...`, file được chỉ định dùng để cung cấp giá trị nội suy; biến shell vẫn có thể được ưu tiên.
4. Nếu Compose không tìm thấy biến và biểu thức không có fallback, nó có thể cảnh báo rồi nội suy thành chuỗi rỗng. Biểu thức bắt buộc sẽ tạo lỗi thay thế.

**Cẩn thận với đường dẫn:** Khi chạy Compose từ một thư mục khác hoặc kết hợp `-f`/`--project-directory`, vị trí `.env` được đọc có thể khác điều bạn tưởng. Để môi trường CI có thể tái tạo, nên ghi rõ thư mục chạy lệnh và file môi trường, thay vì dựa vào một terminal đã cấu hình sẵn.

### 3.1. Thử biến shell ghi đè `.env`

Với Bash trên Linux/macOS/WSL:

~~~bash
WEB_PORT=8090 APP_MODE=staging docker compose config
~~~

Dù `.env` đang ghi `WEB_PORT=8080` và `APP_MODE=development`, trong invocation trên giá trị từ shell là `8090` và `staging`.

Với PowerShell:

~~~powershell
$env:WEB_PORT = "8090"
$env:APP_MODE = "staging"
docker compose config
~~~

Biến môi trường trong phiên PowerShell có thể ảnh hưởng các lệnh Compose tiếp theo. Khi đã thử xong, có thể xóa các biến vừa đặt:

~~~powershell
Remove-Item Env:\WEB_PORT -ErrorAction SilentlyContinue
Remove-Item Env:\APP_MODE -ErrorAction SilentlyContinue
~~~

Hoặc mở terminal mới với môi trường sạch để quay lại giá trị trong `.env`. Với Bash, cách `WEB_PORT=8090 ... docker compose config` ở trên chỉ đặt giá trị cho **lệnh đó**.

### 3.2. Chọn file riêng cho môi trường test

Tạo `.env.test`:

~~~dotenv
WEB_PORT=8081
APP_MODE=test
CONFIG_ORIGIN=test-file
~~~

Sau đó:

~~~bash
docker compose --env-file .env.test config
~~~

Trong môi trường không có giá trị shell ghi đè, kết quả cần thể hiện port host `8081`, `APP_MODE=test` và `CONFIG_ORIGIN=test-file`. Cùng một file Compose có thể dùng cho dev hoặc test mà không cần sửa các giá trị trong YAML.

Nếu quyết định chạy stack với file này, cần sử dụng **cùng một lựa chọn** ở bước dựng và kiểm tra:

~~~bash
docker compose --env-file .env.test up -d web
docker compose --env-file .env.test ps
curl -i http://127.0.0.1:8081/
docker compose --env-file .env.test down
~~~

Nếu chỉ dùng `--env-file .env.test` ở bước `config`, nhưng lại gọi `docker compose up -d` không có `--env-file`, Compose có thể dùng một **mô hình khác** với port 8080. Sự khác nhau xuất phát từ hai invocation, không phải Docker Engine “đổi biến” sau khi container chạy.

### 3.3. `.env` dùng nội suy khác `env_file` của service

| Cấu hình | Ai đọc và dùng? | Kết quả |
|---|---|---|
| File `.env` dùng cho Compose | Compose CLI khi xử lý biểu thức `${VAR}` | Có thể đổi image tag, port, giá trị trong `environment` hoặc thuộc tính khác của mô hình. |
| Tùy chọn CLI `--env-file .env.test` | Compose CLI | Chọn file giá trị nội suy cho invocation phù hợp. |
| Trường `services.web.env_file: ./web.env` | Compose xử lý file để tạo môi trường container | Biến từ file được cấp cho tiến trình trong service theo quy tắc `env_file`/`environment`. |
| Trường `services.web.environment` | Compose đưa các giá trị đã phân giải vào container | Ứng dụng hoặc shell runtime nhìn thấy biến đã cấp. |
| Trường `services.web.secrets` | Compose mount file bí mật cho service được cấp quyền | Ứng dụng phải đọc đường dẫn file secret; khác cơ chế nội suy chuỗi. |

Ví dụ:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    env_file:
      - ./web.env
~~~

`web.env` có thể chứa `APP_MODE=production`, và biến ấy sẽ vào container `web`. Nhưng **không nên dựa vào `services.web.env_file` để cung cấp giá trị cho `${APP_MODE}` ở những vị trí khác của Compose**. Nếu cần nội suy mô hình, hãy cấp biến qua shell, `.env` hoặc `--env-file`.

## 4. Các biểu thức nội suy thường dùng

Compose hỗ trợ một số cú pháp quen thuộc từ shell, nhưng đây là **bộ quy tắc nội suy của Compose**, không phải chạy một shell tùy ý để tính giá trị.

| Biểu thức trong giá trị YAML | Kết quả mong muốn |
|---|---|
| `${VAR}` hoặc `$VAR` | Sử dụng giá trị `VAR` nếu được cung cấp; nếu không có thường cảnh báo và thay bằng chuỗi rỗng. |
| `${VAR:-default}` | Dùng `default` nếu `VAR` **không được đặt hoặc rỗng**. |
| `${VAR-default}` | Dùng `default` chỉ khi `VAR` **chưa được đặt**; chuỗi rỗng vẫn được giữ. |
| `${VAR:?message}` | Báo lỗi với `message` nếu `VAR` chưa được đặt hoặc rỗng. |
| `${VAR?message}` | Báo lỗi nếu `VAR` chưa được đặt; giá trị rỗng vẫn được chấp nhận. |
| `${VAR:+replacement}` | Dùng `replacement` khi `VAR` đã đặt và không rỗng; nếu không thì dùng chuỗi rỗng. |
| `${VAR+replacement}` | Dùng `replacement` khi `VAR` đã được đặt, kể cả giá trị rỗng. |
| `$$` | Truyền ký tự dollar theo nghĩa đen sang mô hình/container, tránh để Compose nội suy ở bước đó. |

### 4.1. Biến chưa đặt khác biến đã đặt nhưng rỗng

Giả sử nội dung cấu hình:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    environment:
      A: "${MY_VAR:-fallback}"
      B: "${MY_VAR-fallback}"
~~~

Nếu `MY_VAR` **không tồn tại**, cả `A` và `B` nhận `fallback`.

Nếu `MY_VAR` **tồn tại nhưng là chuỗi rỗng**:

~~~bash
MY_VAR= docker compose config
~~~

`A` nhận `fallback`, còn `B` nhận chuỗi rỗng. Đây là điểm quan trọng khi một job CI cố ý export biến rỗng, hoặc khi code kỳ vọng giá trị mặc định cho port, image tag hay tên database.

### 4.2. Biến bắt buộc giúp fail sớm

Thay vì để Compose âm thầm dùng giá trị trống cho thành phần bắt buộc, viết:

~~~yaml
services:
  web:
    image: "${APP_IMAGE:?APP_IMAGE must be set}"
~~~

Nếu `APP_IMAGE` thiếu hoặc rỗng, `docker compose config` thất bại **trước bước tạo container**. Cách này phù hợp cho nguồn cấu hình bắt buộc ở pipeline kiểm thử hoặc deploy. Không áp dụng ép buộc vô tội vạ với các thông số có giá trị mặc định an toàn, nhưng tránh để cấu hình quan trọng trở thành chuỗi rỗng mà không phát hiện.

### 4.3. Cú pháp nội suy có giới hạn

Các biểu thức được Compose hỗ trợ như fallback và kiểm tra bắt buộc không tương đương với toàn bộ cú pháp shell Bash. Bạn không thể giả định `$(command)`, toán tử arithmetic của Bash hay mọi kiểu thao tác chuỗi của shell đều được Compose chạy khi đọc file. Nếu cần tính toán phức tạp, hãy tính trước trong script/CI và truyền **giá trị kết quả** cho Compose bằng biến môi trường, hoặc để ứng dụng xử lý ở runtime.

Những giá trị có thể gây YAML hiểu khác dự kiến, đặc biệt port mapping chứa dấu `:`, nên được đặt trong dấu nháy:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

Nếu giá trị của biến sẽ dùng làm chuỗi, hãy chú ý việc YAML có thể diễn giải số/boolean khi không có nháy; giữ rõ kiểu mong muốn trong cấu hình `environment`.

## 5. Compose và shell trong container xử lý dấu dollar ở hai thời điểm

Đây là khác biệt gây nhiều lỗi khi khởi động worker hoặc script tùy biến.

Giả sử service có:

~~~yaml
services:
  task:
    image: alpine:3.20
    environment:
      GREETING: "Xin chào từ container"
    command:
      - /bin/sh
      - -c
      - |
        printf '%s\n' "$$GREETING"
~~~

Thứ tự xử lý:

1. Compose đọc chuỗi script và thấy `$$GREETING`; ký tự `$$` làm Compose không nội suy `GREETING` ở thời điểm đọc cấu hình.
2. Mô hình chuyển tới runtime chứa `$GREETING` trong đối số của `/bin/sh -c`.
3. Shell trong container đọc biến `GREETING` đã được đặt bởi `environment` và in ra giá trị.

Nếu bạn dùng `$GREETING` trực tiếp trong YAML:

~~~yaml
command: ["/bin/sh", "-c", "printf '%s\n' \"$GREETING\""]
~~~

Compose sẽ tìm `GREETING` từ **môi trường nội suy trên host**, trước khi container chạy. Nếu không có biến ấy trên host, Compose có thể thay bằng chuỗi rỗng dù `environment.GREETING` được khai báo trong chính service. Trường `environment` là dữ liệu của mô hình, **không biến nó thành nguồn nội suy chung** cho các trường khác.

### Khi nào không cần shell?

Ví dụ:

~~~yaml
command: ["python", "-m", "http.server", "8000"]
~~~

đã là một chương trình cùng các đối số rõ ràng. Không cần gọi `sh -c`. Ngược lại, nếu cần `&&`, `|`, `>`, vòng lặp hoặc biến runtime được shell khai triển thì mới gọi shell tường minh. Compose không ngầm chạy shell chỉ vì `command` được viết thành chuỗi.

Cần phân biệt thêm: đối với `healthcheck.test`, `CMD-SHELL` biểu thị chạy chuỗi bằng shell, còn `CMD` biểu thị chạy executable trực tiếp. Đây là ngữ nghĩa riêng của healthcheck; không suy ra rằng một `command` chuỗi bình thường cũng tự gọi shell.

## 6. Nội suy trên giá trị YAML, không tự thay khóa tùy ý

Compose áp dụng nội suy lên **giá trị YAML** ở những nơi được hỗ trợ. Với các khóa tùy ý trong mapping (ví dụ tên environment variable hoặc label động), không nên viết một khóa `${...}` rồi kỳ vọng Compose tự đổi tên khóa.

Ví dụ dễ hiểu sai:

~~~yaml
services:
  web:
    image: alpine:3.20
    environment:
      "${CONFIG_KEY}": enabled
~~~

Nếu bạn muốn **tên biến môi trường** cũng động, dùng dạng danh sách `KEY=VALUE`:

~~~yaml
services:
  web:
    image: alpine:3.20
    environment:
      - "${CONFIG_KEY:-APP_FEATURE}=enabled"
~~~

Với `CONFIG_KEY=APP_FEATURE`, kết quả tương đương với biến runtime `APP_FEATURE=enabled`. Quy tắc tương tự hữu ích với những label có tên động.

Tuy nhiên, vì việc nội suy tên khóa có thể làm cấu hình khó đọc và dễ khác nhau giữa các môi trường, những project lớn thường chọn tên biến/label **cố định**, chỉ nội suy **giá trị**. Đặc biệt không biến nội suy thành cơ chế tự phát sinh tên service hay cấu trúc Compose không được specification hỗ trợ.

## 7. Nội suy từng file trước khi gộp nhiều cấu hình

Khi dùng nhiều file Compose với `-f`, cần hiểu một đặc điểm quan trọng: **nội suy được áp dụng trên từng file trước khi Compose merge các file đó**.

Giả sử file `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    environment:
      APP_URL: "http://${APP_HOST:-web}:8000"
      APP_MODE: "${APP_MODE:-development}"
~~~

và file `compose.test.yaml`:

~~~yaml
services:
  web:
    environment:
      APP_URL: "${TEST_APP_URL:-http://mock:8000}"
      APP_MODE: "test"
~~~

Chạy:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config
~~~

Khi không có `APP_HOST`, `APP_MODE` và `TEST_APP_URL` được cung cấp, Compose lần lượt xử lý placeholder trong **mỗi file**. Sau bước merge, `services.web.environment.APP_URL` dùng giá trị từ file test (`http://mock:8000`), còn `APP_MODE` thành `test` vì file sau ghi đè mapping tương ứng.

Điều này có hai hệ quả:

- Bạn **không thể** khai báo một field mới trong file override rồi coi nó như biến môi trường cho việc nội suy ở file trước. Muốn thay `${APP_HOST}`, phải cấp giá trị qua nguồn biến nội suy hợp lệ.
- Thứ tự `-f` rất quan trọng: file đứng sau có thể ghi đè giá trị sau khi nội suy. Không có chuyện Compose chỉ nội suy *một lần cuối* trên cấu hình đã merge.

Với quy trình dev/test có thể tái tạo, lệnh `config` và `up` cần dùng **cùng bộ file và cùng nguồn biến**:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config -q
docker compose -f compose.yaml -f compose.test.yaml up -d
~~~

Nếu môi trường test yêu cầu `.env.test`, cung cấp thêm `--env-file .env.test` cho cả hai lệnh. Khi có nhiều file, đường dẫn tương đối tới bind mount hoặc secret có thể dựa trên file Compose cơ sở hoặc project directory; quan sát `config` trước khi khởi động để tránh mount sai thư mục.

## 8. Kiểm tra giá trị Compose đã thấy bằng `docker compose config`

Bạn không cần tạo container mới để kiểm tra nội suy. Dùng:

~~~bash
docker compose config
docker compose config --environment
docker compose config --no-interpolate
docker compose config --format json
~~~

| Tùy chọn | Dùng để làm gì? | Cần lưu ý |
|---|---|---|
| `config` | Xem mô hình hiệu lực: biến đã thay, các file đã merge và cấu trúc được chuẩn hóa. | Không chứng minh image tồn tại hoặc service khởi động thành công. |
| `config --environment` | Xem các biến/giá trị mà Compose sử dụng cho nội suy. | Có thể in dữ liệu nhạy cảm; không đưa output nguyên vẹn lên log công khai. |
| `config --no-interpolate` | Quan sát các biểu thức chưa thay để đối chiếu với kết quả đã nội suy. | Chủ yếu phục vụ chẩn đoán; không dùng trực tiếp kết quả đó làm cam kết runtime. |
| `config --format json` | Xuất mô hình thành JSON để script/CI kiểm tra các trường cụ thể. | Cấu trúc chuẩn hóa có thể khác YAML dạng viết tắt ban đầu. |
| `config -q` | Kiểm tra cấu hình và trả exit code, thường không in mô hình khi thành công. | Exit code 0 không bảo đảm application hoạt động đúng. |

Nếu phiên bản Compose có `docker compose config --variables`, lệnh này có thể giúp liệt kê những biến mà mô hình dùng cho nội suy, cùng các giá trị mặc định nếu có. Hãy xác nhận tùy chọn qua `docker compose config --help` vì khả năng hiển thị khác nhau giữa các phiên bản.

### 8.1. So sánh cấu hình mong đợi với cấu hình hiệu lực

Trong lab `interpolation-lab`, chạy:

~~~bash
docker compose config --format json
~~~

Nếu máy có `jq`, có thể lọc:

~~~bash
docker compose config --format json | jq '.services.web.environment'
docker compose config --format json | jq '.services.web.ports'
~~~

Kiểm tra những câu hỏi cụ thể: cổng host có đúng không; `APP_MODE` có là `development` hay giá trị thử nghiệm không; `smoke` dùng đúng host `web` và mạng chung không? Các trường không khớp thường xuất phát từ một biến shell còn tồn tại, file `.env` khác mong đợi hoặc file override.

### 8.2. Khi thay `.env` nhưng container vẫn giữ giá trị cũ

Nội suy lại một file ở **lần gọi Compose mới** không làm tiến trình đang chạy tự đổi các biến môi trường mà nó đã nhận. Ví dụ bạn đã chạy `up -d` với `APP_MODE=development`, rồi sửa `.env` thành `APP_MODE=staging`: container đang chạy không tự nhận `staging` ngay.

Dùng:

~~~bash
docker compose config
docker compose up -d web
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
~~~

`docker compose up -d` sẽ đối chiếu mô hình với container đã có và tạo lại khi thay đổi cấu hình đòi hỏi việc đó. Trong khi đó, `docker compose restart web` chỉ restart container hiện hữu, **không áp dụng giá trị biến môi trường mới** như một lần tạo lại container.

Nếu đã đổi file hoặc nguồn biến ở lần chạy, phải giữ nguyên lựa chọn khi gọi `up`. Khi cập nhật service đang giữ dữ liệu, bảo vệ named volume và cân nhắc thời gian gián đoạn phù hợp.

## 9. Không dùng nội suy để vận chuyển secret

Compose cho phép nội suy biến ở nhiều vị trí, kể cả `environment` hoặc `build.args`. Điều đó **không biến nội suy thành cơ chế lưu trữ bí mật**.

Ví dụ rủi ro:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD: "${DB_PASSWORD}"
~~~

Khi chạy `docker compose config`, giá trị `DB_PASSWORD` có thể xuất hiện trong output cấu hình. Nếu log CI, issue hoặc ticket chứa output đó, thông tin nhạy cảm có thể bị tiết lộ. Ngoài ra, biến môi trường của container có bề mặt quan sát và kiểm soát riêng; nội suy không tự mã hóa hoặc thu hẹp quyền truy cập.

Khi image hỗ trợ, nên dùng runtime secret file với tên riêng:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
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

Đây là một **trích đoạn ví dụ**; trước khi chạy cần tạo hai file mật khẩu hợp lệ trên host, bảo vệ quyền truy cập và loại chúng khỏi Git. Trong Compose local, secret file vẫn tồn tại trên host và cần bảo vệ bằng chính sách lưu trữ/quyền thích hợp. `secrets` không tự cung cấp hệ thống vault, mã hóa hay luân chuyển mật khẩu.

Phân biệt:

- `${DB_PASSWORD}` là một **biểu thức nội suy** vào mô hình cấu hình.
- `MARIADB_PASSWORD_FILE: /run/secrets/db_password` là một **giá trị đường dẫn tĩnh** mà image đọc file secret tại runtime.
- `build.secrets` là phạm vi khác, dành cho secret cần trong Dockerfile `RUN --mount=type=secret` khi build image. Không tự mang build secret sang runtime.

Ngay cả nếu nội suy một secret không xuất hiện trong file Compose nguồn, nó vẫn có thể xuất hiện trong `docker compose config` hoặc container metadata. Đừng in `config --environment` hay `docker inspect` của môi trường chứa credential lên nơi không được phép.

## 10. Các lỗi thường gặp khi Compose nội suy

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Port host khác giá trị trong `.env` | Biến shell đang ghi đè, hoặc `--env-file`/override khác. | Xem `docker compose config`, môi trường shell và cờ CLI đã dùng. |
| Compose cảnh báo biến chưa đặt, sau đó cấu hình thành chuỗi rỗng | `${VAR}` không có giá trị trong các nguồn nội suy. | Thêm fallback `${VAR:-default}` hoặc yêu cầu `${VAR:?message}`, kiểm tra đúng file môi trường. |
| Mặc định không được dùng dù biến rỗng | Dùng `${VAR-default}` thay cho `${VAR:-default}`. | So sánh hành vi “unset” với “set but empty”. |
| Script container in chuỗi rỗng dù `environment` có biến | Compose đã thay `$VAR` ở host trước lúc chạy shell. | Trong script YAML dùng `$$VAR` để shell runtime đọc biến. |
| Biến trong `.env` không có trong container | `.env` chỉ cung cấp giá trị nội suy; chưa truyền vào runtime. | Thêm `environment` hoặc `env_file` thích hợp; xác minh bằng `exec`. |
| Đổi `.env` mà app vẫn giữ cấu hình trước | Container đang chạy không tự được cập nhật. | `docker compose config` rồi `up -d` để áp dụng thay đổi cần tạo lại; không chỉ `restart`. |
| File `-f` sau làm mất giá trị dự kiến | Nội suy xảy ra trên từng file trước khi merge; file sau có thể ghi đè. | Chạy `config` với đúng thứ tự `-f` và nguồn biến như lúc `up`. |
| Biến chỉ xuất hiện trong `services.web.env_file` nhưng chỗ khác không nội suy | File runtime env không phải nguồn nội suy model theo cách mong muốn. | Truyền qua shell, `.env` hoặc `--env-file` của Compose CLI. |
| Khóa động `"${NAME}"` không được thay như mong đợi | Nội suy áp dụng cho giá trị YAML, không tự động thay khóa tùy ý. | Dùng list dạng `"${NAME}=value"` ở `environment`/`labels` nếu thật sự cần. |
| `docker compose config -q` PASS nhưng service không kết nối DB | Cấu hình parse được không đồng nghĩa dependency sẵn sàng. | Xem `docker compose ps -a`, `logs`, healthcheck và chạy request/truy vấn thật. |

### Quy trình điều tra nhanh

~~~mermaid
flowchart TD
    A["Giá trị trong Compose không đúng"] --> B["Chạy docker compose config"]
    B --> C{"Mô hình đã nội suy sai?"}
    C -->|Có| D["Kiểm tra biến shell,<br/>.env / --env-file / -f"]
    D --> E["Kiểm tra cú pháp :-, -, :?, $$"]
    E --> B
    C -->|Không| F{"Container đang chạy có giá trị mới?"}
    F -->|Không| G["Áp dụng lại bằng up -d<br/>và kiểm tra environment"]
    F -->|Có| H["Đọc logs, healthcheck,<br/>request hoặc truy vấn thực tế"]
~~~

Đi theo thứ tự trên để xác định lỗi thuộc **mô hình cấu hình** hay **runtime**. Nếu mô hình hiển thị đúng nhưng ứng dụng lỗi, sửa ở lớp dependency, network, port, volume, permission, secret hoặc chính ứng dụng thay vì liên tục đổi biến nội suy.

## 11. Thực hành tự kiểm tra

### Bài A — Chứng minh nội suy xảy ra trước `up`

Trong lab ở phần 2, trước khi chạy bất kỳ container nào:

~~~bash
docker compose config
docker compose config --no-interpolate
docker compose config --environment
~~~

**Tiêu chí đạt:** Bạn chỉ ra được giá trị `WEB_PORT` và `APP_MODE` trong mô hình đã phân giải, đồng thời nhận diện biểu thức gốc ở chế độ `--no-interpolate`. Giải thích vì sao output xuất hiện dù chưa có container nào.

### Bài B — Biến shell có thể ghi đè file `.env`

Với Bash:

~~~bash
WEB_PORT=8095 APP_MODE=ci docker compose config
~~~

**Tiêu chí đạt:** Port host thành 8095 và `APP_MODE=ci`, dù `.env` đang chứa giá trị khác. Giải thích vì sao invocation sau (không có hai biến tạm) lại có thể quay về giá trị trong `.env`.

### Bài C — Thử hai loại fallback

Viết môi trường cho service có hai biến:

~~~yaml
environment:
  WHEN_EMPTY_DEFAULT: "${OPTION:-fallback}"
  ONLY_UNSET_DEFAULT: "${OPTION-fallback}"
~~~

Thử khi `OPTION` không tồn tại và khi `OPTION` tồn tại nhưng rỗng. **Tiêu chí đạt:** Nêu được hai trường hợp cho kết quả khác nhau và lý do.

### Bài D — Nội suy Compose khác biến runtime

Sau khi `docker compose up -d web`:

~~~bash
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
docker compose exec -T web python -c "import os; print(os.getenv('WEB_PORT'))"
docker compose --profile tests run --rm -T smoke
~~~

**Tiêu chí đạt:** `APP_MODE` có giá trị từ `environment`, còn `WEB_PORT` thường không có trong môi trường của web; job `smoke` in mode runtime nhờ `$$APP_MODE`, không nhờ nội suy lần thứ hai trong container.

### Bài E — Kiểm tra thay đổi sau khi container đã chạy

Đổi `APP_MODE` trong `.env`, sau đó so sánh:

~~~bash
docker compose config
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
docker compose up -d web
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE'))"
~~~

**Tiêu chí đạt:** Phân biệt được giá trị mô hình mới với environment của container cũ; sau khi Compose áp dụng lại cấu hình, container mới phản ánh mode mới. Với tên project hoặc nguồn môi trường khác nhau, kết quả có thể không đúng như kỳ vọng nếu không dùng nhất quán lệnh Compose.

### Bài F — Thiết kế cấu hình test nhiều container

Giả sử stack gồm `web`, `db`, `worker`, network `backend` và named volume `db_data`. Hãy đề xuất biến nào nội suy vào `ports`, image tag, tên database hoặc chế độ chạy; biến nào bắt buộc; biến nào không được đặt trực tiếp trong `environment` vì là mật khẩu. Dùng `config -q` để kiểm tra cú pháp, `config` để kiểm tra mô hình, rồi `ps`/`logs`/healthcheck và request/truy vấn thật để xác nhận stack đã chạy đúng.

## Câu hỏi ôn tập

1. Nội suy `${WEB_PORT:-8080}` diễn ra vào thời điểm nào: khi Compose đọc file, lúc Docker Engine tạo port mapping hay khi tiến trình web chạy?
2. Vì sao file `.env` có `WEB_PORT=8080` nhưng cấu hình hiệu lực có thể dùng 8090?
3. `.env`, `--env-file` và `services.web.env_file` khác nhau ở đâu?
4. Vì sao biến có trong `services.web.environment` không tự được dùng để thay `$VAR` ở một trường `command` khác?
5. Khi nào cần viết `$$APP_MODE` trong Compose?
6. Việc nội suy từng file **trước khi merge** ảnh hưởng ra sao đến thứ tự `-f compose.yaml -f compose.test.yaml`?
7. `docker compose config -q` trả exit code 0 có bảo đảm database đã healthy và dữ liệu trong volume được lưu bền vững không?
8. Nếu một credential được nội suy vào `environment`, nguy cơ gì phát sinh khi chia sẻ output `docker compose config`?

**Ghi nhớ:** Docker Compose **nội suy biến khi đọc và xử lý mô hình cấu hình**, trước khi container chạy. Mô hình sau nội suy quyết định port, environment, image và nhiều thuộc tính khác; shell trong container chỉ xử lý các biến runtime được truyền cho nó. Hãy kiểm chứng bằng `docker compose config`, dùng đúng nguồn biến và thứ tự file ở mọi lần gọi, đồng thời quản lý secrets riêng để giữ stack phát triển và kiểm thử tích hợp có thể tái tạo.

