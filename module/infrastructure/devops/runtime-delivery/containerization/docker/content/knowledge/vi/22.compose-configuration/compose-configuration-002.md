# Phân biệt tệp .env dùng nội suy với env_file cấp biến cho container

Khi triển khai ứng dụng bằng Docker Compose, bạn có thể viết biến `IMAGE_TAG=3.21` trong tệp `.env` và thấy Compose chọn đúng image `alpine:3.21`. Nhưng khi vào container và chạy `printenv IMAGE_TAG`, biến đó lại **không tồn tại**. Trong một trường hợp khác, bạn khai báo `LOG_LEVEL=debug` trong tệp `app.env` được tham chiếu bằng `env_file:`, ứng dụng trong container đọc được biến này, nhưng biểu thức `image: "myapp:${LOG_LEVEL}"` ở Compose không tự lấy giá trị từ `app.env`.

Điều đó không mâu thuẫn: **Compose có hai tầng xử lý khác nhau**.

1. **Nội suy (interpolation)** để dựng cấu hình Compose: thay `${VAR}` trong file YAML bằng giá trị từ môi trường chạy lệnh Compose, từ tệp `.env` mặc định hoặc `--env-file` của CLI.
2. **Cấp environment cho container (container environment)**: Compose sử dụng `environment:`, `env_file:` ở **mỗi service**, tùy chọn `docker compose run -e` và biến `ENV` của image để tạo bộ biến mà tiến trình trong container nhận được.

Tên `.env` chỉ là một **quy ước tệp đầu vào cho Compose CLI**, còn `env_file` là **khóa cấu hình của một service**. Một service có thể đặt `env_file: .env`; khi đó **cùng một tệp** được dùng theo cả hai cơ chế, nhưng vẫn là **hai thao tác khác nhau**. Phân biệt cơ chế thay vì phân biệt đuôi tệp là chìa khóa.

Bài học thuộc chương **Cấu hình Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung gắn với Docker Engine, image/container, networking, volumes, Dockerfile, BuildKit và triển khai Compose, đồng thời nhấn mạnh kiểm soát cấu hình và bí mật trong chuỗi cung ứng/phát hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một biến trong `.env` có thể ảnh hưởng image, port và volume path **nhưng không tự xuất hiện trong container**.
- Chỉ ra chính xác vai trò của `env_file:`, `environment:`, `--env-file` và `docker compose run -e`.
- Phân biệt **thứ tự ưu tiên nguồn nội suy** với **thứ tự ưu tiên giá trị môi trường của container**.
- Dùng `docker compose config` và `docker compose config --environment` để chẩn đoán một giá trị đến từ đâu.
- Hiểu cú pháp `${VAR}`, `${VAR:-default}`, `${VAR:?message}`, `$$` và các quy tắc quote cần thiết.
- Thiết kế cấu hình dev/test/prod mà không để shell của người chạy lệnh vô tình thay đổi kết quả.
- Tránh dùng biến môi trường làm nơi chứa mật khẩu/secret không được bảo vệ; hiểu khác biệt giữa Dockerfile `ARG`/`ENV` và Compose runtime environment.
- Tái hiện được một lab hoàn chỉnh với Alpine, không cần mở host port hay tạo volume dữ liệu.

## 1. Hai bước biến đổi phải được hiểu riêng

Giả sử file Compose có:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-1.0}"
    env_file:
      - ./api.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Hai biểu thức ở `image:` và `environment: LOG_LEVEL` được xử lý ở **tầng nội suy**. Sau đó Compose dùng giá trị `environment:` và nội dung `env_file:` để dựng **container environment**.

~~~mermaid
flowchart TB
    S["Biến từ shell chạy docker compose"] --> I["Giai đoạn A: nội suy mô hình Compose"]
    D["Tệp .env mặc định hoặc --env-file của CLI"] --> I
    Y["compose.yaml có image, ports, environment ..."] --> I
    I --> M["Mô hình Compose đã nội suy"]
    M --> R["Giai đoạn B: tạo container"]
    E["service.env qua khóa env_file:"] --> R
    C["environment: trong service"] --> R
    V["Dockerfile ENV trong image"] --> R
    O["docker compose run -e (nếu dùng)"] --> R
    R --> P["Biến mà tiến trình trong container nhận"]
~~~

Sơ đồ thể hiện **luồng thông tin**, không phải một danh sách ưu tiên duy nhất. Nguồn nào được chọn khi trùng tên biến sẽ được phân tích riêng ở phần 5.

| Thành phần | Phạm vi tác động trực tiếp | Có tự chuyển biến vào container? |
| --- | --- | --- |
| `.env` Compose tự nạp | Nội suy giá trị mô hình Compose, cấu hình một số biến `COMPOSE_*` | **Không** |
| `docker compose --env-file ./ci.env` | Chọn file cấp giá trị **nội suy** cho Compose CLI | **Không** |
| `env_file: ./api.env` trong service | Nạp biến **vào environment của service container** | **Có** |
| `environment: KEY: value` | Đặt/ghi đè environment của service container | **Có** |
| `docker compose run -e KEY=value` | Ghi đè biến môi trường cho **container của lệnh run đó** | **Có** |
| Dockerfile `ENV KEY=value` | Giá trị mặc định tích hợp trong image/runtime | **Có**, trừ khi bị ghi đè |
| Dockerfile `ARG KEY` | Tham số **build-time**, theo phạm vi stage/build | **Không** tự tồn tại ở runtime |
| `docker run --env-file file` | Cấp biến cho một container chạy trực tiếp bằng Docker CLI | **Có**, nhưng khác với option của Compose CLI |

**Quy tắc kiểm tra:** hãy hỏi “biến này đang được dùng để dựng YAML hay được ứng dụng đọc sau khi container chạy?”. Có thể cần khai báo **cùng tên biến** ở cả hai tầng bằng hai cơ chế khác nhau.

### 1.1. .env dùng cho image, ports và volume path

Tệp `.env` ở dự án có thể chứa các giá trị không phải là environment ứng dụng:

~~~dotenv
IMAGE_TAG=1.4.2
WEB_HOST_PORT=8080
DATA_DIR=./local-data
~~~

Compose tham chiếu:

~~~yaml
services:
  web:
    image: "example/web:${IMAGE_TAG}"
    ports:
      - "127.0.0.1:${WEB_HOST_PORT}:80"
    volumes:
      - "${DATA_DIR}:/var/lib/app"
~~~

Nếu các biến được nội suy, image tag/host port/bind source thay đổi. Nhưng container **không tự có** các biến `IMAGE_TAG`, `WEB_HOST_PORT` hay `DATA_DIR` chỉ vì chúng xuất hiện trong `.env`.

Đây là **đoạn minh họa**, không phải một dịch vụ có image `example/web` được bảo đảm tồn tại. Nếu bind mount đường dẫn dữ liệu thật, cần xác minh thư mục, quyền, backup và tránh trỏ nhầm sang host path khác khi thay đổi `.env`.

### 1.2. env_file dùng cho config mà app đọc

Một file `api.env` có thể chứa:

~~~dotenv
APP_MODE=development
LOG_LEVEL=debug
FEATURE_REPORTS=true
~~~

Compose:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./api.env
    command: ["sh", "-c", "sleep 3600"]
~~~

Tại runtime, tiến trình container có thể đọc `APP_MODE`, `LOG_LEVEL`, `FEATURE_REPORTS`. Nhưng chỉ vì `api.env` được khai báo dưới `env_file:` **không có nghĩa** giá trị của nó trở thành nguồn nội suy tự động cho các trường `image:`, `ports:` hay `volumes:` trong YAML.

**Ngoại lệ theo cách bạn tổ chức file:** nếu dùng `--env-file ./api.env` **đồng thời** với `env_file: ./api.env`, Compose sẽ dùng file cho cả hai mục đích vì bạn **đã chỉ định hai lần ở hai vị trí**.

## 2. Cú pháp nội suy biến trong Compose

Compose hỗ trợ một phần cú pháp thay thế biến giống shell, áp dụng cho các giá trị YAML thích hợp trước khi tạo container:

| Biểu thức | Kết quả |
| --- | --- |
| `${VAR}` hoặc `$VAR` | Lấy giá trị biến; nếu thiếu và không có default, thường cảnh báo và thay bằng chuỗi rỗng |
| `${VAR:-default}` | Dùng default nếu biến **không được đặt hoặc rỗng** |
| `${VAR-default}` | Dùng default chỉ khi biến **không được đặt** |
| `${VAR:?message}` | Báo lỗi nếu biến **không được đặt hoặc rỗng** |
| `${VAR?message}` | Báo lỗi nếu biến **không được đặt** |
| `${VAR:+alternative}` | Dùng alternative nếu biến **được đặt và không rỗng**, nếu không để trống |
| `${VAR+alternative}` | Dùng alternative nếu biến **được đặt**, dù giá trị rỗng |
| `$$` | Tạo dấu `$` literal, ngăn Compose tự nội suy ở vị trí đó |

Ví dụ:

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      API_ENDPOINT: "${API_ENDPOINT:?API_ENDPOINT must be set}"
~~~

Nếu `API_ENDPOINT` không có/đang rỗng, Compose báo lỗi khi dựng cấu hình. Dùng toán tử required cho giá trị cấu hình quan trọng sẽ tốt hơn việc để một URL rỗng rồi ứng dụng thất bại ở runtime.

### 2.1. Phân biệt biến không tồn tại và biến rỗng

Giả sử người chạy Compose có `MODE=` (đặt nhưng rỗng).

~~~text
${MODE:-development} -> development
${MODE-development}  -> chuỗi rỗng
${MODE:?required}    -> lỗi
${MODE?required}     -> chuỗi rỗng
~~~

Điều này đặc biệt quan trọng với host port, image tag, đường dẫn volume hoặc cấu hình endpoint. Một default thuận tiện có thể **che lỗi cấu hình production**, nên cân nhắc `:?` với những giá trị không được phép thiếu.

### 2.2. Nội suy hoạt động với giá trị YAML, không mặc nhiên với key

Ví dụ **không nên** mong Compose nội suy arbitrary YAML map key:

~~~yaml
services:
  app:
    image: alpine:3.21
    labels:
      ${MY_LABEL_KEY}: "value"
~~~

Trong những mục cho phép cú pháp dạng danh sách `KEY=value` (như `labels` và `environment`), có thể dùng cú pháp dấu `=` để nội suy cả phía tên:

~~~yaml
services:
  app:
    image: alpine:3.21
    labels:
      - "${MY_LABEL_KEY}=value"
~~~

Chỉ sử dụng biến trong key khi thật sự cần và kiểm tra `docker compose config`. Với biến không xác định, việc tạo nhãn hoặc environment key ngoài ý muốn có thể làm cấu hình khó đoán.

### 2.3. Dùng $$ khi muốn biến được mở rộng bên trong container

Giả sử bạn muốn **shell của container** đọc giá trị `HOME` tại runtime chứ không muốn Compose thay bằng `HOME` của máy developer:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "printf 'home=%s\\n' \"$$HOME\""]
~~~

Compose chuyển `$$` thành một dấu `$` literal trong lệnh được chuyển cho container, khi đó `sh` bên trong container mới mở rộng `$HOME`. Nếu viết trực tiếp `$HOME`, Compose có thể thử nội suy từ **môi trường của người chạy Compose**, dẫn tới đường dẫn sai hoặc rỗng.

**Cẩn thận nhiều lớp quoting:** còn có quoting của YAML, shell host, Compose và shell trong container. Dùng `docker compose config` để xem lệnh sau nội suy, và tránh debug bằng cách in thông tin nhạy cảm.

## 3. Compose lấy biến nội suy từ đâu?

Thông thường, Compose CLI nhận biến nội suy từ:

1. **Môi trường shell** của process chạy `docker compose`.
2. **Tệp chỉ định bằng `--env-file`** của Docker Compose CLI, nếu có.
3. **Tệp `.env` mặc định** khi không sử dụng `--env-file`, theo project directory/working directory được xác định bằng các cờ và cấu hình Compose.

Khi cùng một tên biến có nhiều nguồn, **giá trị của shell có độ ưu tiên cao hơn**. Không nên nghĩ rằng có file `.env` tức là người chạy lệnh không thể thay biến: một `LOG_LEVEL` có sẵn trong terminal hoặc CI runner có thể ghi đè giá trị trong file.

### 3.1. .env được Compose tìm theo ngữ cảnh dự án

Với cấu trúc đơn giản, giả sử bạn thực thi lệnh ngay trong thư mục chứa `compose.yaml`:

~~~text
my-project/
├── compose.yaml
└── .env
~~~

Trong tình huống thông thường, `docker compose config` tự dùng `.env` của dự án để nội suy. Nhưng khi kết hợp `-f`, `--project-directory`, `COMPOSE_FILE`, hoặc chạy từ thư mục khác, **đường dẫn nguồn nội suy cần được kiểm tra**; không mặc định mọi lệnh Compose đều đọc tệp `.env` nằm cạnh bất kỳ file YAML nào bạn chỉ ra.

Compose có quy tắc xử lý project directory, và khi `.env` cấu hình `COMPOSE_FILE` trỏ sang project directory khác, một số trường hợp có thể nạp thêm `.env` thứ hai với độ ưu tiên thấp hơn. Đây là lý do nên dùng lệnh **hiển thị môi trường nội suy thực tế** thay vì phán đoán bằng vị trí của file.

~~~bash
docker compose config --environment
docker compose config
~~~

`config --environment` hiển thị giá trị đầu vào dùng cho nội suy; `config` in mô hình Compose đã được hợp nhất và nội suy. **Cả hai có thể làm lộ dữ liệu nhạy cảm** nếu bạn đặt token/password trong file môi trường. Chỉ chạy trong ngữ cảnh được phép và tránh gửi nguyên output lên chat, CI log công khai hoặc ticket hỗ trợ.

### 3.2. --env-file của docker compose là cờ cấp toàn project

Ví dụ có hai bộ giá trị nội suy:

~~~text
my-project/
├── compose.yaml
├── .env
└── env/
    ├── dev.env
    └── ci.env
~~~

Chọn file muốn dùng bằng cờ **trước subcommand**:

~~~bash
docker compose --env-file ./env/dev.env config
docker compose --env-file ./env/ci.env config
~~~

Đường dẫn của `--env-file` được giải từ **thư mục đang chạy lệnh (working directory)** trong cách dùng CLI thông thường, khác với đường dẫn của service `env_file:` vốn được giải tương đối so với file Compose.

Nếu file không tồn tại, Compose báo lỗi thay vì lặng lẽ tạo một file. Bạn có thể truyền **nhiều** `--env-file`; các file được xử lý theo thứ tự và file về sau ghi đè giá trị trùng tên trong file trước (shell vẫn có thể có độ ưu tiên cao hơn):

~~~bash
docker compose --env-file ./env/dev.env --env-file ./env/ci.env config
~~~

**Đây là thay đổi nguồn giá trị cho việc dựng mô hình Compose**, không có nghĩa mọi biến từ hai file đó tự được truyền vào container. Muốn chuyển chúng vào runtime, vẫn cần `environment:`, service `env_file:` hoặc cơ chế phù hợp khác.

### 3.3. Shell variables: cần kiểm soát để tránh lệch môi trường

Với Bash/zsh, ví dụ:

~~~bash
LOG_LEVEL=trace docker compose config --environment
~~~

Với PowerShell:

~~~powershell
$env:LOG_LEVEL = 'trace'
docker compose config --environment
~~~

Nếu đã thay đổi biến môi trường trong PowerShell, cần **khôi phục giá trị cũ** sau thí nghiệm, không xóa tùy tiện biến thuộc profile làm việc của bạn. Khi dùng CI, environment do runner/project/step cung cấp cũng có thể thay giá trị của `.env`, nên cần ghi nhận nguồn thực tế được triển khai.

### 3.4. .env có thể chứa biến điều khiển chính Compose

Một số biến như `COMPOSE_PROJECT_NAME`, `COMPOSE_FILE` hoặc `COMPOSE_PROFILES` có ý nghĩa đối với **Compose CLI**. Chúng không mặc nhiên là biến môi trường của ứng dụng trong container.

Ví dụ:

~~~dotenv
COMPOSE_PROJECT_NAME=shop-dev
IMAGE_TAG=1.2.3
~~~

Compose có thể dùng `COMPOSE_PROJECT_NAME` để đặt tên project/network/container. Nếu trong terminal có cờ `-p another-project`, quy tắc ưu tiên tên project sẽ quyết định tên thực tế. **Không suy luận cấu hình container chỉ từ giá trị `COMPOSE_*` trong `.env`.**

## 4. env_file của service: đưa biến vào container

Khóa `env_file:` nằm **dưới một service**, tham chiếu một hay nhiều tệp chứa `KEY=value` mà Compose đọc để thiết lập container environment.

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./env/common.env
      - ./env/api.env
    command: ["sleep", "300"]
~~~

Ở đây `api` nhận biến từ `common.env` rồi `api.env`. Một service khác **không tự nhận các biến này** nếu không tham chiếu tệp hoặc khai báo `environment` tương ứng.

### 4.1. Thứ tự các file env_file

Giả sử:

~~~dotenv
# env/common.env
LOG_LEVEL=info
FEATURE_SEARCH=false
REGION=ap-southeast
~~~

~~~dotenv
# env/api.env
LOG_LEVEL=debug
FEATURE_ORDERS=true
~~~

Trong environment của `api`, `LOG_LEVEL=debug` vì **file khai báo sau** ghi đè biến trùng tên. `FEATURE_SEARCH` và `REGION` vẫn được kế thừa từ `common.env` nếu không có nguồn khác ghi đè.

Đây là thứ tự **giữa các service env_file**, không phải thứ tự giữa file `.env` nội suy và file `env_file`.

### 4.2. Path của env_file nằm theo vị trí file Compose

Tệp:

~~~text
project/
├── deploy/
│   ├── compose.yaml
│   └── app.env
└── .env
~~~

Nếu `deploy/compose.yaml` chứa:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./app.env
~~~

thì `./app.env` ở đây tham chiếu `deploy/app.env`. Không mặc định nó tương đối so với thư mục terminal hiện tại. Khi trộn nhiều Compose files, merge/override/include hoặc thay project directory, cần kiểm tra quy tắc đường dẫn của từng cấu hình và kết quả từ `docker compose config`.

Compose có thể cảnh báo khi dùng **absolute path** trong `env_file` vì làm cấu hình kém portable. Với môi trường CI, nên chọn đường dẫn tương đối rõ ràng và kiểm tra file có được cung cấp cho job thực thi Compose hay không.

### 4.3. environment ghi đè env_file

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./api.env
    environment:
      LOG_LEVEL: warning
      REGION: "eu-west"
~~~

Nếu `api.env` chứa `LOG_LEVEL=debug` và `REGION=ap-southeast` thì container nhận `LOG_LEVEL=warning` và `REGION=eu-west` vì **`environment:` có độ ưu tiên cao hơn `env_file:`**.

Điều này vẫn đúng khi giá trị trong `environment:` là chuỗi rỗng hoặc biểu thức được cấu hình thành unset. Một khóa trong `environment` có thể làm mất giá trị dự phòng của `env_file`, nên đừng giả định rằng “nếu environment rỗng thì Compose sẽ quay lại dùng giá trị trong env_file”.

### 4.4. Map syntax và list syntax của environment

Hai dạng dưới thường tương đương:

~~~yaml
environment:
  LOG_LEVEL: "debug"
  FEATURE_SEARCH: "true"
~~~

~~~yaml
environment:
  - LOG_LEVEL=debug
  - FEATURE_SEARCH=true
~~~

Đặt dấu quote cho các giá trị giống boolean hoặc số khi dùng YAML mapping để tránh YAML parser đổi kiểu bất ngờ. Các giá trị environment cần hiểu là **chuỗi**, không phải đối tượng boolean mà ứng dụng tự nhận được. Nếu ứng dụng cần kiểu boolean, hãy parse/validate ở application boundary.

### 4.5. Không truyền giá trị cũng là một lựa chọn mang nghĩa riêng

Ví dụ:

~~~yaml
environment:
  - LOG_LEVEL
~~~

Compose có thể lấy `LOG_LEVEL` từ môi trường chạy lệnh (và các cơ chế resolution phù hợp) để đưa vào container. Nếu không tìm được giá trị, biến đó có thể **không được đặt**, và cách viết này không nhất thiết phát cảnh báo.

Khác với:

~~~yaml
environment:
  - LOG_LEVEL=${LOG_LEVEL}
~~~

Trong cách thứ hai, Compose thực hiện **nội suy biểu thức**. Nếu biến không tồn tại, thường phát cảnh báo và thay bằng chuỗi rỗng. Cả hai vẫn khác với `env_file:`: ở đây `environment` đã yêu cầu **cấp biến vào container**.

Nếu biến bắt buộc, nên dùng một quy tắc rõ ràng:

~~~yaml
environment:
  - "LOG_LEVEL=${LOG_LEVEL:?LOG_LEVEL is required}"
~~~

Khi đó cấu hình không âm thầm chạy với giá trị trống.

### 4.6. env_file không có nghĩa là file được mount vào container

Khóa `env_file:` yêu cầu Compose **đọc file** và cấp các biến cho environment của process khi tạo container. Nó **không tự bind-mount** file `api.env` vào filesystem của container. Nếu ứng dụng thực sự cần đọc một tệp cấu hình, hãy dùng cơ chế `configs`, volume mount hoặc phương thức cung cấp tệp có kiểm soát thích hợp.

Tương tự, environment được tạo lúc container khởi động không tự động cập nhật khi bạn sửa file `env_file` trên host. Thường phải **recreate container** (qua quy trình Compose phù hợp) để ứng dụng nhận biến mới; `docker restart` của chính container cũ không nạp lại environment mới từ file host.

## 5. Có hai bảng ưu tiên khác nhau, đừng gộp chúng thành một

Đây là phần thường bị nhầm nhất. Cùng biến `LOG_LEVEL` nhưng phải xem nó được dùng ở **giai đoạn nào**.

### 5.1. Ưu tiên khi nội suy mô hình Compose

Với biến `LOG_LEVEL` xuất hiện trong `${LOG_LEVEL}` của Compose YAML, thứ tự nguồn thường là:

<escape>1.</escape> **Shell environment** của tiến trình `docker compose`.

<escape>2.</escape> **Các file chỉ định bằng `--env-file`** nếu dùng cờ này; file về sau có thể ghi đè file trước.

<escape>3.</escape> **Tệp `.env` mặc định** khi không dùng `--env-file`, theo logic tìm file của Compose/project.

Nếu không có biến và không đặt default, Compose thường cảnh báo rồi nội suy chuỗi rỗng. Một lệnh `docker compose config --environment` có thể giúp kiểm tra nguồn đang có hiệu lực.

Lưu ý: đây là **thứ tự khi chọn giá trị nội suy**, không có chuyện `env_file: ./service.env` tự nhiên trở thành nguồn bổ sung đứng giữa shell và `.env` cho mọi trường YAML.

### 5.2. Ưu tiên khi dựng environment của container

Khi **cùng tên biến** được chỉ định theo nhiều cơ chế cho container, tài liệu Docker Compose nêu thứ tự từ cao xuống thấp:

| Mức | Nguồn giá trị của biến container | Ví dụ |
| --- | --- | --- |
| 1 | `docker compose run -e` cho container được chạy bằng `run` | `run -e LOG_LEVEL=trace` |
| 2 | `environment` hoặc `env_file` khi **giá trị được nội suy** từ shell/`--env-file`/`.env` | `LOG_LEVEL: "${LOG_LEVEL}"` |
| 3 | Giá trị khai báo trực tiếp trong `environment` | `LOG_LEVEL: "warning"` |
| 4 | Giá trị khai báo qua `env_file` | `LOG_LEVEL=debug` trong `service.env` |
| 5 | Dockerfile `ENV` của image | `ENV LOG_LEVEL=info` |

Đây là cách mô tả **trường hợp trùng tên từ nhiều nguồn**, không có nghĩa một biến môi trường shell tự chạy vào container chỉ vì nó là mức cao ở bảng nội suy. Khi `environment` và `env_file` cùng đặt một khóa, `environment` vẫn được ưu tiên, kể cả giá trị rỗng/unset. Bảng trên cho biết khi giá trị nội suy được đưa vào container **qua các trường Compose**, nó có thể thắng giá trị trực tiếp từ nguồn thấp hơn.

**Đừng đọc thành “shell luôn override env_file”**. Nếu file Compose **không có một tham chiếu hay khai báo pass-through tương ứng**, shell của bạn chứa `LOG_LEVEL=trace` nhưng service chỉ có `env_file: ./service.env` với `LOG_LEVEL=debug`, container vẫn nhận giá trị từ `service.env`.

### 5.3. Bốn câu hỏi giúp tránh nhầm

| Câu hỏi | Câu trả lời |
| --- | --- |
| Trong `.env` có `APP_PORT=9000`, Compose dùng `ports: ["9000:8080"]` sau nội suy. Container có `APP_PORT`? | **Không tự có**, trừ khi bạn cấp biến vào container |
| Trong `service.env` có `LOG_LEVEL=debug`, service dùng `env_file: ./service.env`. Container có `LOG_LEVEL`? | **Có**, trừ khi bị ghi đè/unset |
| Trong `service.env` có `IMAGE_TAG=3.21`, YAML dùng `image: alpine:${IMAGE_TAG}`, không có nguồn nội suy khác. Compose lấy tag từ service.env? | **Không tự lấy** qua khóa `env_file` |
| Trong `.env` có `LOG_LEVEL=debug`, YAML dùng `environment: LOG_LEVEL: "${LOG_LEVEL}"`. Container có LOG_LEVEL? | **Có**, vì `environment` đã truyền giá trị được nội suy |

## 6. Lab tự chứa: xem chính xác biến ở tầng nào

Thực hành dùng image `alpine:3.21`; không publish cổng, không cần database và không dùng thông tin bí mật. Hãy làm trong một thư mục riêng do bạn quản lý; **không** dùng tệp `.env` thực của production.

Tạo cấu trúc:

~~~text
compose-env-lab/
├── compose.yaml
├── .env
├── service.env
└── ci.env
~~~

### 6.1. Tệp .env chỉ cấp nguồn nội suy

Nội dung `.env`:

~~~dotenv
IMAGE_TAG=3.21
LOG_LEVEL=from-dotenv
RUN_MODE=local
DOT_ONLY=not-forwarded
~~~

**Ý nghĩa:** Compose có thể dùng bốn giá trị này khi nội suy mô hình. Nhưng sự tồn tại của `DOT_ONLY` trong file không phải lệnh truyền `DOT_ONLY` vào container.

### 6.2. Tệp service.env được chỉ định bằng env_file

Nội dung `service.env`:

~~~dotenv
LOG_LEVEL=from-service-env
FILE_ONLY=from-service-env
SHARED=from-service-env
~~~

Tệp này được sử dụng ở **giai đoạn dựng environment của service**. `FILE_ONLY` không xuất hiện trong `.env`, nhưng vẫn được đặt trong container vì service khai báo `env_file:`.

### 6.3. Compose file vừa nội suy vừa cấp biến

Nội dung `compose.yaml`:

~~~yaml
services:
  inspector:
    image: "alpine:${IMAGE_TAG:-3.21}"
    env_file:
      - ./service.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
      RUN_MODE: "${RUN_MODE:-development}"
      SHARED: "from-compose"
    command: ["sleep", "300"]
~~~

Ở đây:

- `IMAGE_TAG` chỉ quyết định image tag; không có trường nào chuyển nó thành container environment.
- `LOG_LEVEL` được lấy từ nguồn nội suy `.env` và **truyền rõ** qua `environment`, nên giá trị đó ghi đè `LOG_LEVEL` của `service.env`.
- `RUN_MODE` cũng được truyền rõ qua `environment`.
- `SHARED` có trong `service.env` nhưng bị `environment` override bằng giá trị trực tiếp.
- `FILE_ONLY` đi vào container từ `env_file`.
- `DOT_ONLY` không được cấp vào container; nó chỉ được định nghĩa ở tệp nội suy.

### 6.4. Xem giá trị trước khi tạo container

Từ thư mục `compose-env-lab`:

~~~bash
docker compose -p compose-env-lab config --environment
docker compose -p compose-env-lab config
~~~

Với giả định shell **không định nghĩa giá trị trùng** và bạn đang dùng đúng file ở lab, cấu hình thường chứa:

~~~yaml
services:
  inspector:
    image: alpine:3.21
    environment:
      FILE_ONLY: from-service-env
      LOG_LEVEL: from-dotenv
      RUN_MODE: local
      SHARED: from-compose
~~~

Đây là **trích đoạn minh họa** của output, không phải toàn bộ file cấu hình được Compose sinh ra. Tùy phiên bản, Compose có thể hiển thị các trường bổ sung, mặc định, path và metadata khác. Lệnh `config` thường resolve cả nội dung service env files để thể hiện cấu hình hiệu lực; vì vậy **không in nguyên output vào CI log** nếu có secret.

`config --environment` có thể cho thấy `DOT_ONLY=not-forwarded` như một biến Compose biết khi nội suy. Tuy nhiên `DOT_ONLY` sẽ **không có trong container** vì file Compose không tham chiếu nó trong `environment` hoặc `env_file`.

### 6.5. Kiểm tra trực tiếp trong container

Thực hiện từng lệnh một:

~~~bash
docker compose -p compose-env-lab run --rm inspector printenv LOG_LEVEL
docker compose -p compose-env-lab run --rm inspector printenv FILE_ONLY
docker compose -p compose-env-lab run --rm inspector printenv SHARED
docker compose -p compose-env-lab run --rm inspector printenv RUN_MODE
~~~

Kết quả mong đợi theo thứ tự:

~~~text
from-dotenv
from-service-env
from-compose
local
~~~

Thử một biến chỉ nằm trong `.env`:

~~~bash
docker compose -p compose-env-lab run --rm inspector printenv DOT_ONLY
~~~

Lệnh cuối **dự kiến trả exit code khác 0** và không in giá trị vì `DOT_ONLY` không được cấp cho container. Đây là **kết quả kiểm tra thành công về mặt kiến thức**, không phải lỗi Compose cần sửa. Nếu bạn thấy biến có giá trị do environment khác, cần kiểm tra file hiệu lực, shell/CLI và container đã được tạo thế nào.

### 6.6. Ghi đè từ shell khi dùng environment nội suy

Trong Bash/zsh:

~~~bash
LOG_LEVEL=from-shell docker compose -p compose-env-lab run --rm inspector printenv LOG_LEVEL
~~~

Nếu không có nguồn khác can thiệp, kết quả là `from-shell`. Nó thắng `.env` ở **tầng nội suy**, rồi được truyền qua `environment: LOG_LEVEL: ...` vào container. Đây **không** phải bởi container tự “đọc được” toàn bộ shell environment.

Trong PowerShell, có thể thực hiện tương đương bằng cách thiết lập tạm `$env:LOG_LEVEL` trong session, chạy `docker compose ...` và **khôi phục giá trị cũ**. Không nên xóa bừa biến môi trường của máy làm việc chỉ vì nó có tên trùng bài lab.

### 6.7. Ghi đè bằng docker compose run -e

~~~bash
docker compose -p compose-env-lab run --rm -e LOG_LEVEL=from-run-cli inspector printenv LOG_LEVEL
~~~

Kỳ vọng: `from-run-cli`. Trong lệnh này, `-e` áp dụng trực tiếp cho **container được tạo bởi lệnh `run`**, ghi đè giá trị `environment`, `env_file` hoặc image `ENV` của cùng tên biến.

Không nhầm `-e` của `docker compose run` với `--env-file` đặt **trước** `run`, và không nhầm nó với biến môi trường chạy lệnh Compose. Chúng đều có thể ảnh hưởng kết quả nhưng thông qua các tầng khác nhau.

### 6.8. Thay .env của CLI bằng ci.env

Tạo `ci.env`:

~~~dotenv
IMAGE_TAG=3.21
LOG_LEVEL=from-ci-file
RUN_MODE=ci
DOT_ONLY=ci-not-forwarded
~~~

Thử:

~~~bash
docker compose --env-file ./ci.env -p compose-env-lab config --environment
docker compose --env-file ./ci.env -p compose-env-lab run --rm inspector printenv LOG_LEVEL
docker compose --env-file ./ci.env -p compose-env-lab run --rm inspector printenv RUN_MODE
~~~

Kỳ vọng nếu shell không override: `LOG_LEVEL=from-ci-file`, `RUN_MODE=ci`. Tệp `service.env` vẫn được đọc vì file Compose **vẫn có** `env_file: ./service.env`. Việc chọn `--env-file ./ci.env` không thay thế service env_file.

Một điểm khác biệt rất hữu ích: sau khi đổi `--env-file`, `DOT_ONLY` vẫn không xuất hiện trong container, dù ở `ci.env` có `DOT_ONLY=ci-not-forwarded`.

### 6.9. Dọn lab không ảnh hưởng dữ liệu khác

Các lần `docker compose run --rm` trong ví dụ tạo container tạm rồi dọn chúng sau khi lệnh kết thúc. Nếu bạn có chạy `up` riêng và còn container thuộc project, có thể dọn:

~~~bash
docker compose -p compose-env-lab down
~~~

Lab không cần named volume, database hay published port. Không dùng `docker compose down -v` hoặc `docker system prune` chỉ để dọn một bài thử về biến môi trường; chúng có thể ảnh hưởng tài nguyên/dữ liệu khác trên cùng Engine.

## 7. Tệp environment cũng có quy tắc parse và nội suy riêng

Một nhầm lẫn tinh vi: `env_file:` **được dùng để cấp environment cho container**, nhưng điều đó **không** có nghĩa nội dung file được gửi **nguyên byte** mà không parse hoặc nội suy. Docker Compose CLI mặc định có quy tắc parse các dòng `KEY=value`, xử lý quote, comments và **có thể nội suy** giá trị không quote/double-quote trong service env file.

Vì vậy cần phân biệt:

- **Vai trò của file:** `service.env` là nguồn container environment vì được khai báo dưới `env_file:`.
- **Cách parse giá trị của file:** Compose vẫn có thể xử lý biểu thức `${VAR}` bên trong nội dung `service.env` khi sử dụng định dạng mặc định.
- **Định dạng raw (nếu hỗ trợ):** có thể giữ dấu `$` và dấu quote theo giá trị literal, tránh Compose diễn giải lại.

### 7.1. Quy tắc KEY=VALUE và comment

Ví dụ `format.env`:

~~~dotenv
# Dòng comment
LOG_LEVEL=debug
NAME="Example service"
MESSAGE='Hello, world'
COLOR=blue # inline comment
HASH_IN_VALUE=blue#still-part-of-value
EMPTY_VALUE=
~~~

Điểm quan trọng:

- Dòng bắt đầu bằng `#` là comment.
- Dòng trống bị bỏ qua.
- Có thể dùng `KEY=value`, và trong một số cú pháp Compose hỗ trợ `KEY: value`.
- Với giá trị **không quote**, dấu `#` dùng làm inline comment nếu được ngăn bằng khoảng trắng; `blue#still-part-of-value` vẫn có dấu `#` trong giá trị.
- Với giá trị **single-quoted**, nội dung được coi là literal đối với việc nội suy.
- Với giá trị **double-quoted**, Compose hỗ trợ một số escape sequences và nội suy.
- `EMPTY_VALUE=` đặt **chuỗi rỗng**; dòng chỉ có `KEY` không có dấu `=` có thể chỉ thị **unset**, không giống chuỗi rỗng.

Đừng sao chép máy móc một tệp `.env` của thư viện ngôn ngữ khác (Node dotenv, Python dotenv, shell `source`) rồi mặc định Compose hiểu mọi cú pháp/escape giống hệt. Dùng `docker compose config` và một container test nhỏ để xác minh.

### 7.2. Dấu $ ở value của service env_file

Giả sử trong `service.env` có:

~~~dotenv
APP_LABEL=${APP_NAME:-demo}
RAW_TEXT='${DO_NOT_EXPAND}'
~~~

Với định dạng mặc định, Compose có thể nội suy `APP_LABEL` bằng các nguồn nội suy mà Compose biết. `RAW_TEXT` ở đây dùng single quotes nên được đọc literal theo quy tắc quote của Compose. Kết quả cuối nằm trong container environment **do service env_file cấp**, nhưng **giá trị** có thể đã được Compose xử lý trước.

Điều này đặc biệt dễ gặp khi mật khẩu, connection string, regex hoặc JSON chứa dấu `$` và quote. **Không kết luận file env_file luôn chứa text literal**.

### 7.3. format: raw cho giá trị cần giữ nguyên

Với Docker Compose **2.30.0 trở lên**, thuộc tính `format: raw` có thể dùng để truyền nội dung biến theo kiểu literal hơn, không để Compose cố nội suy giá trị trong env file:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file:
      - path: ./raw-values.env
        format: raw
~~~

Ví dụ file `raw-values.env`:

~~~dotenv
PATTERN=^user${1,3}$
TEXT_WITH_DOLLAR=${NOT_A_COMPOSE_VARIABLE}
~~~

Trong môi trường hỗ trợ, `format: raw` giúp giữ ký tự `$`/quote trong value thay vì để Compose nội suy. Đây là **cơ chế định dạng** chứ không phải biện pháp mã hóa/ẩn secret. Nếu CLI báo không hỗ trợ `format`, kiểm tra `docker compose version` và yêu cầu phiên bản; không thêm tùy chọn mới vào một môi trường cũ rồi bỏ qua lỗi.

### 7.4. required: false cho file tùy chọn

Với Docker Compose **2.24.0 trở lên**, có thể cấu hình tệp env_file không bắt buộc:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file:
      - path: ./defaults.env
        required: true
      - path: ./local-overrides.env
        required: false
~~~

Nếu `local-overrides.env` không tồn tại, Compose có thể bỏ qua entry này thay vì báo lỗi. `defaults.env` vẫn bắt buộc. Trong những phiên bản cũ, khả năng này có thể chưa hỗ trợ; xem phiên bản CLI và tài liệu tương ứng.

**Đừng đánh dấu `required: false` cho file chứa giá trị cấu hình sống còn của production**, vì có thể khiến ứng dụng được tạo với giá trị thiếu mà không được phát hiện sớm. Nếu biến bắt buộc, chọn contract rõ và kiểm tra từ Compose/app.

### 7.5. Nhiều file env_file và giá trị rỗng

Giả sử:

~~~dotenv
# base.env
LOG_LEVEL=info
OPTIONAL_FEATURE=true
~~~

~~~dotenv
# override.env
LOG_LEVEL=
~~~

Compose:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file:
      - ./base.env
      - ./override.env
~~~

Theo thứ tự khai báo, `override.env` ghi đè `LOG_LEVEL` bằng **chuỗi rỗng**, không quay về `info`. Nếu ứng dụng cần default, phải thiết kế policy để phân biệt missing/empty, hoặc validate khi startup. Tránh dùng file overrides mà không biết chúng có thể xóa nghĩa của giá trị từ base.

## 8. Docker Compose --env-file không phải docker run --env-file

Hai câu lệnh này **tương tự tên cờ nhưng khác đối tượng**:

~~~bash
docker compose --env-file ./ci.env config
docker run --rm --env-file ./service.env alpine:3.21 env
~~~

- Trong câu lệnh Compose, `--env-file` là một **global option** cung cấp biến nội suy mô hình YAML, không tự có một container nào được tạo.
- Trong câu lệnh `docker run`, `--env-file` đưa các biến từ file vào **container mà `docker run` tạo**.
- Với Compose, điều tương ứng để cấp trực tiếp environment cho service container là **khóa service `env_file:`** hoặc `environment:`.

Thêm một khác biệt: `docker run --env-file` không hỗ trợ toàn bộ cơ chế nội suy kiểu Compose CLI cho nội dung tệp. Nếu file chứa `${VAR}`, **không** mặc định `docker run` sẽ parse như Compose. Hãy kiểm tra bằng dữ liệu giả trước khi dùng chung một file cho hai cơ chế.

### 8.1. Dùng đúng vị trí của tùy chọn

~~~text
docker compose [GLOBAL OPTIONS] COMMAND [COMMAND OPTIONS]
            --env-file file    run -e KEY=value ...

docker run [OPTIONS] IMAGE [COMMAND]
           --env-file file
~~~

Ví dụ:

~~~bash
docker compose --env-file ./ci.env run --rm -e LOG_LEVEL=temporary inspector printenv LOG_LEVEL
~~~

Trong một lệnh này:

1. `./ci.env` nạp biến cho **nội suy Compose**.
2. Compose cấu hình service `inspector`, bao gồm `environment:` và `env_file: ./service.env`.
3. `-e LOG_LEVEL=temporary` ở `run` ghi đè `LOG_LEVEL` **chỉ cho container của lần chạy này**.
4. `printenv` chạy trong container, đọc giá trị cuối cùng.

Lưu ý `run --rm` không tự thay đổi các container của `docker compose up` đang tồn tại. Nó tạo một container **chạy tác vụ** riêng; cờ `-e` trong lệnh này không cập nhật cấu hình runtime của service đã chạy trước đó.

### 8.2. Không dùng tên file để suy chức năng

Những ví dụ sau đều có thể hợp lệ:

~~~yaml
services:
  app1:
    image: alpine:3.21
    env_file: .env
  app2:
    image: alpine:3.21
    env_file: ./app2.runtime.conf
~~~

Với `app1`, cùng file `.env` có thể **vừa** được Compose tự nạp để nội suy **vừa** được `env_file: .env` chuyển thành container environment. Với `app2`, file không cần có đuôi `.env` để được dùng ở vị trí `env_file`; nội dung phải tuân thủ định dạng mà Compose hỗ trợ.

**Không có quy tắc “đặt tên .env thì dùng nội suy, đặt tên app.env thì cấp biến”.** Nơi file được tham chiếu mới xác định vai trò.

## 9. Phân biệt runtime environment với Dockerfile ARG/ENV

Thực tế, Compose còn có thể tham gia quá trình **build image**, làm xuất hiện tầng thứ ba: **build-time variables**.

### 9.1. ARG không tự vào runtime environment

Dockerfile minh họa:

~~~dockerfile
FROM alpine:3.21
ARG BUILD_FLAVOR=standard
RUN echo "Build flavor: ${BUILD_FLAVOR}" > /build-flavor.txt
ENV APP_MODE=production
CMD ["sh", "-c", "sleep 300"]
~~~

`BUILD_FLAVOR` là build argument: có thể được dùng trong quá trình build; nó **không tự xuất hiện** trong container environment chỉ vì Dockerfile khai báo `ARG`. Ngược lại, `APP_MODE` từ `ENV` được giữ trong cấu hình image và có thể xuất hiện trong runtime container.

Trong file Compose:

~~~yaml
services:
  app:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-standard}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Hai biến cùng đi qua tầng nội suy Compose, nhưng đích đến khác nhau:

- `BUILD_FLAVOR` → `build.args` → Dockerfile `ARG` trong lúc build.
- `APP_MODE` → `environment` → environment của container khi chạy.

Nếu Dockerfile có `ENV APP_MODE=production`, thì `environment: APP_MODE` từ Compose có thể ghi đè ở runtime. Thay đổi biến `APP_MODE` của Compose **không tự rebuild image**, và thay đổi build arg không tự đổi environment của container cũ.

### 9.2. Không dùng ARG hoặc ENV để truyền secret build

Build args và Dockerfile `ENV` không được thiết kế như kênh bảo mật cho token/password: các giá trị có thể xuất hiện trong image metadata, layer, build history, provenance, logs hoặc cache tùy cách sử dụng.

Với nhu cầu truy cập private package registry ở giai đoạn build, sử dụng **BuildKit secret mount hoặc SSH mount** theo tài liệu, quyền tối thiểu và credential ngắn hạn. Với secret ở runtime, cân nhắc `secrets:` của Compose hoặc secret manager thay vì đưa vào `.env` commit trong Git.

## 10. Bảo mật: .env, env_file và environment đều không phải secret manager

Một ngộ nhận nguy hiểm là “chỉ cần bỏ mật khẩu vào file `.env` và thêm nó vào `.gitignore` thì đã an toàn”. Điều đó chỉ giảm **một** con đường rò rỉ vào Git; nó không tự mã hóa tệp, giới hạn người có quyền truy cập Docker, ngăn log cấu hình hoặc giúp thu hồi token.

### 10.1. Các nơi biến môi trường có thể bị lộ

Trong một hệ thống Compose, dữ liệu nhạy cảm có thể bị lộ qua:

- Tệp `.env`/`service.env` trên host, backup hoặc artifact CI.
- Output `docker compose config` hoặc `config --environment` khi có giá trị secret.
- Container metadata có thể truy cập bằng `docker inspect` hoặc Docker Engine API đối với người có quyền.
- Output `printenv`, debug logs hoặc exception/trace của ứng dụng.
- Process environment, công cụ giám sát và những người có quyền quản trị host/container.
- Dockerfile `ARG`/`ENV`, image metadata, build cache/provenance nếu secret bị đưa vào build sai cách.

**Không đưa secret thật vào lab của bài này.** Các giá trị như `from-dotenv`, `from-service-env` và `example` đều là dữ liệu giả, an toàn để in ra. Khi điều tra hệ thống thật, hãy xác định tên biến và vị trí cấu hình thay vì in giá trị.

### 10.2. Compose secrets cho nội dung nhạy cảm

Một mẫu Compose có thể cấp secret dưới dạng file trong container:

~~~yaml
services:
  api:
    image: example/api:1
    secrets:
      - api_token

secrets:
  api_token:
    file: ./private/api-token.txt
~~~

Đây là **ví dụ cấu trúc**, không phải cấu hình chạy độc lập: image và file secret cần được cung cấp qua quy trình riêng. Trong nhiều môi trường Linux container dùng Compose, secret được trình bày cho service qua đường dẫn như `/run/secrets/api_token`. Ứng dụng phải biết **đọc file secret**, không mặc định có một environment variable tên `api_token`.

Cơ chế `secrets:` của Compose không biến Docker Engine standalone thành một dịch vụ vault có mã hóa/rotation tự động cho mọi backend. Phải tiếp tục đánh giá nơi lưu file nguồn, quyền truy cập, mount behavior, backup, rotation, audit và hệ thống cấp phát secret phù hợp hạ tầng.

### 10.3. Tránh secrets trong command hoặc label

Ví dụ không nên:

~~~yaml
services:
  api:
    image: example/api:1
    command: ["sh", "-c", "start-api --token=${API_TOKEN}"]
~~~

Một token đặt trong command/config có thể bị lộ qua log, process args hoặc metadata. Tương tự, đưa token vào `labels`, `image`, `build.args`, `ports` hoặc lời gọi `docker compose config` để xem giá trị đều là thực hành không an toàn.

Đối với biến không nhạy cảm, nội suy trong `environment` là bình thường. Đối với credential, ưu tiên secret file/secret manager hoặc cơ chế cấp thông tin xác thực có vòng đời riêng theo thiết kế ứng dụng.

### 10.4. .gitignore và .env.example

Một chiến lược hợp lý cho dự án:

~~~text
repo/
├── compose.yaml
├── .env.example         # Mẫu, chỉ chứa key và giá trị minh họa
├── .gitignore
└── README.md             # Hướng dẫn tạo file cấu hình theo môi trường
~~~

Ví dụ `.env.example`:

~~~dotenv
IMAGE_TAG=1.0
APP_MODE=development
HOST_PORT=8080
# CREDENTIAL: cấp qua secret manager, không điền vào file mẫu
~~~

Tệp `.env` thật hoặc `service.env` có dữ liệu nhạy cảm nên được quản lý theo chính sách; `.gitignore` có thể giúp không commit vô ý, nhưng **không bảo vệ file đã được commit trước đó**, file xuất hiện trong archive, backup, history hoặc log CI. Nếu secret đã bị lộ, cần **thu hồi/rotate** credential, không chỉ xóa dòng rồi commit.

## 11. Quy trình kiểm tra: một biến đang lấy giá trị từ đâu?

Giả sử một service báo:

~~~text
ConfigurationError: LOG_LEVEL is missing
~~~

Đừng ngay lập tức thêm `LOG_LEVEL` vào `.env` rồi cho rằng vấn đề đã được giải quyết. Hãy xác định tầng:

~~~mermaid
flowchart TD
    A["Ứng dụng trong container thiếu/sai biến"] --> B{"Compose YAML có dùng biểu thức nội suy?"}
    B -->|Có| C["config --environment: shell/.env/--env-file"]
    B -->|Không| D["Kiểm tra environment/env_file của service"]
    C --> E{"Có truyền biến qua environment?"}
    E -->|Không| D
    E -->|Có| F["compose config: giá trị sau nội suy"]
    D --> G["env_file path/format/required/order"]
    G --> F
    F --> H{"Container được recreate với cấu hình mới?"}
    H -->|Không| I["Recreate đúng service theo quy trình"]
    H -->|Có| J["Ứng dụng đọc đúng tên, kiểu, default và thời điểm?"]
    J --> K["Kiểm tra lỗi ứng dụng/log mà không lộ secret"]
~~~

### 11.1. Bước một: đọc cấu hình đầu vào an toàn

~~~bash
docker compose version
docker compose -p compose-env-lab config --environment
docker compose -p compose-env-lab config
~~~

Lệnh dùng project lab và các file giả định ở phần 6. Trong dự án thật, kết quả có thể chứa bí mật, nên chỉ chạy ở nơi an toàn; không đặt `set -x` hoặc echo toàn bộ kết quả vào CI log công khai. Khi cần báo lỗi, chỉ trình bày **tên các khóa** và nguồn config, không ghi giá trị nhạy cảm.

Hãy đối chiếu:

1. Biến có mặt trong **nguồn nội suy** không?
2. Compose YAML có **tham chiếu biến ở phần cần thiết** không?
3. Service có `environment`/`env_file` thực sự cấp biến cho container không?
4. Có khóa cùng tên ghi đè thành chuỗi rỗng hoặc unset không?
5. Có sử dụng sai đường dẫn `--env-file` hoặc `env_file:` không?

### 11.2. Bước hai: xác định container hiện tại dùng config nào

Nếu container vẫn đang chạy, `docker compose ps` và `docker inspect` có thể cho biết đối tượng đang tồn tại, image, thời điểm tạo và environment đã cấu hình. Tuy nhiên **đọc environment trực tiếp có nguy cơ lộ secret**.

Trong **lab không có bí mật**, có thể dùng:

~~~bash
docker compose -p compose-env-lab up -d
docker compose -p compose-env-lab exec inspector printenv LOG_LEVEL
docker compose -p compose-env-lab ps
~~~

Khác biệt so với `docker compose run --rm`: `up -d` tạo service container chạy theo command `sleep 300` trong ví dụ, nên nó có thể tự thoát sau 300 giây. Nếu bạn thử muộn và `exec` báo container không running, kiểm tra `docker compose ps -a` và khởi tạo lại đúng lab; không giải thích đó là lỗi env.

Sửa `.env` hoặc `service.env` **sau khi container đã tạo** sẽ không tự cập nhật process environment của container đang chạy. Dùng quy trình recreate:

~~~bash
docker compose -p compose-env-lab up -d --force-recreate inspector
~~~

Chỉ thực hiện trên **project lab** sau khi xác minh nó không có volume dữ liệu cần giữ. Trong production, recreate có thể gián đoạn requests hoặc tiến trình stateful, nên phải có kế hoạch dừng mềm, thay instance và health checks phù hợp.

### 11.3. Bước ba: ứng dụng có thể có default hoặc config riêng

Ngay cả khi `LOG_LEVEL=debug` xuất hiện trong container, application có thể:

- Đọc một key **khác tên**, ví dụ `APP_LOG_LEVEL`.
- Chỉ đọc environment **một lần lúc startup**, không cập nhật khi file host thay đổi.
- Có giá trị **default ở code**, nên biến rỗng được diễn giải khác biến không tồn tại.
- Đọc file `config.yaml` hoặc command flags có **độ ưu tiên cao hơn environment** theo quy tắc riêng.
- Parse `true`, `false`, số, thời lượng hoặc URL sai kiểu.
- Chuyển giá trị qua shell/entrypoint script trước khi khởi động ứng dụng.

Compose chỉ quyết định environment được cấp. **Thứ tự ưu tiên cấu hình bên trong ứng dụng** phải đọc theo tài liệu framework/phần mềm của chính ứng dụng, không suy từ bảng ưu tiên Docker Compose.

## 12. Bảng lỗi thường gặp và nguyên nhân thực

| Triệu chứng | Nguyên nhân hay gặp | Cách xác minh |
| --- | --- | --- |
| Biến có trong `.env` nhưng `printenv` không thấy | `.env` chỉ dùng cho nội suy, chưa được pass vào container | Kiểm tra `environment`/`env_file`, thử lab |
| Dùng `env_file: ./app.env` nhưng `image: app:${TAG}` ra tag rỗng | `app.env` không tự là nguồn nội suy toàn YAML | Đưa `TAG` vào `.env`/`--env-file` hoặc shell |
| Chỉnh `.env` mà image tag không đổi | Shell đang đặt `TAG` ghi đè | `docker compose config --environment` |
| Compose nói `The ... variable is not set` | Biểu thức cần nội suy thiếu nguồn | Chọn default/required hoặc truyền nguồn phù hợp |
| Biến từ `service.env` bị thay bằng chuỗi rỗng | `environment` khai báo cùng key rỗng/unset | `docker compose config` (ẩn giá trị nếu nhạy cảm) |
| File env_file báo không tồn tại | Đường dẫn tương đối theo vị trí Compose YAML hoặc file chưa được copy | Xem project structure và Compose config |
| `docker compose --env-file ./ci.env` không ảnh hưởng biến ở container | YAML chưa pass biến nội suy đó qua `environment` | Kiểm tra service environment, lab 6 |
| Container vẫn đọc giá trị cũ sau sửa file | Chỉ restart process/container cũ, chưa recreate cấu hình | `docker compose ps`, recreate đúng service |
| Ký hiệu `${HOME}` bị thay bằng đường dẫn của host | Compose nội suy trước khi shell trong container thực thi | Dùng `$$HOME` nếu cần mở rộng tại container |
| Password chứa `$` bị biến đổi | Compose parse/nội suy value của env file | Tránh env secret; nếu cần literal xem `format: raw` |
| `docker run --env-file` cho kết quả khác Compose | Quy tắc parse không giống nhau | Kiểm thử từng CLI, không dùng chung suy đoán |
| Một service có biến, service khác không có | `env_file`/`environment` là thuộc tính **từng service** | Xem block cấu hình của service đích |
| Image `ENV` có giá trị khác container | `environment`, `env_file` hoặc `run -e` override | Xem các nguồn theo thứ tự ưu tiên |
| CI khác laptop dù cùng Compose file | Shell vars, file `--env-file`, CWD/project directory khác | Ghi nhận command, version, config source |
| `environment: FLAG: true` có kiểu lạ | YAML boolean không quote | Dùng `"true"` để bảo toàn ý nghĩa string |
| Build ARG đúng nhưng app runtime không có | `ARG` là build-time, không tự vào environment | Cấp runtime qua `environment` hoặc `ENV` có chủ đích |
| App báo thiếu biến dù printenv có | Ứng dụng đọc tên khác, config priority riêng hoặc parse lỗi | Logs, tài liệu app, startup command |

## 13. Thiết kế cấu hình theo môi trường dev, test và production

Đối với project nhiều môi trường, có thể dùng **một Compose file cơ sở** và những nguồn nội suy được kiểm soát theo môi trường. Ví dụ cấu trúc minh họa:

~~~text
project/
├── compose.yaml
├── .env.example
├── config/
│   ├── dev.compose.env
│   ├── test.compose.env
│   ├── prod.compose.env
│   ├── app.defaults.env
│   └── app.dev.env
└── private/
    └── (secrets được cấp riêng, không commit)
~~~

Định hướng:

| Loại giá trị | Nguồn phù hợp | Ví dụ |
| --- | --- | --- |
| Chọn image digest/tag | Shell CI hoặc Compose `--env-file` | `IMAGE_REF` |
| Chọn host port/lab data path | Compose `--env-file` hoặc `.env` | `WEB_PORT`, `LOCAL_DATA_DIR` |
| Cấu hình app không nhạy cảm | Service `environment` hoặc `env_file` | `LOG_LEVEL`, `FEATURE_X` |
| Giá trị mặc định build không nhạy cảm | Dockerfile `ARG`/`ENV` tùy mục đích | `BUILD_TARGET`, `APP_MODE` |
| API token, database password, private key | Secret store/Compose `secrets` và quyền phù hợp | `/run/secrets/...` |
| Chính sách network/ports/resources | Compose YAML, reviews và policy | `networks`, `ports`, CPU/memory |

### 13.1. Ví dụ môi trường dev và CI

Một Compose file có thể khai báo:

~~~yaml
services:
  app:
    image: "example/app:${IMAGE_TAG:?IMAGE_TAG must be set}"
    env_file:
      - ./config/app.defaults.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Chạy dev:

~~~bash
docker compose --env-file ./config/dev.compose.env config
~~~

Chạy CI:

~~~bash
docker compose --env-file ./config/test.compose.env config
~~~

Đây là **ví dụ cấu hình**, không cam kết `example/app` có image thật hay tệp đã tồn tại. Trong CI thực tế, nên dùng image đã kiểm tra bằng digest khi phù hợp; tập trung kiểm soát nguồn biến/secret, phiên bản Compose và output `config` khi cần kiểm tra drift.

### 13.2. Kiểm tra cấu hình trước khi deploy

Một quy trình có thể gồm:

1. Xác định **phiên bản Docker Compose** dự kiến hỗ trợ các trường đang dùng.
2. Chọn `--env-file` phù hợp với job và bảo đảm **đường dẫn** đúng.
3. Kiểm tra shell/CI không có biến ngoài ý muốn **override** môi trường mục tiêu.
4. Chạy `docker compose config -q` hoặc `docker compose config --quiet` để kiểm tra cấu trúc mà không cần in toàn bộ giá trị (nếu phiên bản CLI hỗ trợ).
5. Xác thực những biến bắt buộc bằng `:?` và logic startup của ứng dụng.
6. Chỉ cấp biến cần thiết cho đúng service, không sao chép cả file environment của mọi hệ thống.
7. Chuẩn bị secret bằng kênh riêng; không in token vào log hoặc Compose config.
8. Triển khai theo chính sách review, healthcheck, smoke test và rollback nếu cần.

**Quan trọng:** `docker compose config -q` xác minh khả năng dựng cấu hình Compose, nhưng không phải kiểm thử ứng dụng, network, dữ liệu hay quyền truy cập. Thực thi được YAML **không đồng nghĩa** cấu hình production đã an toàn.

## 14. Các bài thực hành và câu hỏi kiểm tra

### Bài A — Chứng minh .env không tự truyền vào container

Với lab phần 6:

1. Tạo đúng `.env`, `service.env` và `compose.yaml` bằng các giá trị **giả**.
2. Chạy `docker compose config --environment` và ghi nhận giá trị `DOT_ONLY` ở nguồn nội suy.
3. Chạy `docker compose run --rm inspector printenv DOT_ONLY`.
4. Giải thích vì sao lệnh cuối không in ra `not-forwarded` dù giá trị này có trong `.env`.
5. Thêm khai báo `environment: DOT_ONLY: "${DOT_ONLY}"` vào service; dự đoán thay đổi ở container và kiểm tra.
6. Gỡ khai báo vừa thêm để trở lại lab ban đầu.

**Điều phải trả lời:** thêm biến vào file `.env` khác gì với khai báo biến trong `environment:`?

### Bài B — Phân tích thứ tự ưu tiên của LOG_LEVEL

Giữ các giá trị:

~~~text
.env:          LOG_LEVEL=from-dotenv
service.env:   LOG_LEVEL=from-service-env
compose.yaml:  LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Hãy dự đoán:

1. Chạy `docker compose run --rm inspector printenv LOG_LEVEL`, không có shell override.
2. Với Bash, đặt `LOG_LEVEL=from-shell` cho riêng lệnh Compose và chạy lại.
3. Chạy `docker compose run --rm -e LOG_LEVEL=from-run-cli inspector printenv LOG_LEVEL`.
4. Bỏ khai báo `LOG_LEVEL` khỏi `environment` nhưng vẫn giữ trong `service.env`: lúc này một giá trị ở shell có còn tự override service env_file không?
5. Giữ `environment: LOG_LEVEL: ""`: container nhận gì khi `service.env` vẫn có `LOG_LEVEL=from-service-env`?

Giải thích từng kết quả theo **hai bảng ưu tiên riêng**, không dùng một danh sách thứ tự chung.

### Bài C — Phân biệt --env-file của Compose với env_file của service

1. Dùng `docker compose --env-file ./ci.env config --environment`; quan sát `RUN_MODE`.
2. Giữ nguyên `env_file: ./service.env`, rồi dùng `docker compose --env-file ./ci.env run --rm inspector printenv FILE_ONLY`.
3. Vì sao `FILE_ONLY` vẫn là `from-service-env` khi Compose đang dùng `ci.env`?
4. Tạo thêm một file `service.override.env` chỉ chứa `FILE_ONLY=from-override`; thêm vào **cuối danh sách env_file** và kiểm tra kết quả.
5. Đổi thứ tự hai file env_file; dự đoán kết quả mới.
6. So sánh với `docker run --rm --env-file ./service.env alpine:3.21 printenv FILE_ONLY`.

**Lưu ý:** với `docker run`, cú pháp và việc parse/interpolate các giá trị phức tạp khác Compose. Bài này chỉ dùng những dòng key/value đơn giản để so sánh rõ mục tiêu.

### Bài D — Cú pháp biến rỗng và giá trị bắt buộc

Giả sử:

~~~text
API_URL không được đặt
MODE được đặt nhưng rỗng
~~~

Dự đoán kết quả:

| Biểu thức | Cần giải thích |
| --- | --- |
| `${MODE:-development}` | Vì sao dùng default? |
| `${MODE-development}` | Vì sao không dùng default? |
| `${API_URL:?API_URL is required}` | Compose có tạo mô hình thành công không? |
| `${API_URL:-http://api:8080}` | Khi nào default có thể che lỗi cấu hình? |
| `$$HOME` trong Compose `command` | Khi nào shell container mở rộng HOME? |

Viết một ví dụ `environment` và một ví dụ `image` có quy tắc required/default thích hợp. Không dùng mật khẩu thật trong bất kỳ file demo nào.

### Bài E — Tìm lỗi khi cấu hình không cập nhật

Giả sử một developer sửa `service.env`:

~~~dotenv
LOG_LEVEL=debug
~~~

nhưng ứng dụng vẫn log theo `info`. Hãy lập quy trình:

1. Xem `environment` có ghi đè `LOG_LEVEL` không?
2. Kiểm tra đúng file `env_file` được tham chiếu và đường dẫn tương đối.
3. Xác minh Compose model bằng `docker compose config` trong môi trường **không có secret**.
4. Xác định container được tạo lại chưa, hay chỉ `docker restart` trên container cũ.
5. Nếu container đã nhận `debug` mà app vẫn log `info`, cần kiểm tra điều gì ở entrypoint/ứng dụng?

**Điều phải trả lời:** sửa tệp môi trường trên host có làm thay đổi biến đã được gán cho process đang chạy hay không?

### Bài F — Lựa chọn phương án bảo mật

Một nhóm phát triển đề xuất ba cách cấp database password:

~~~yaml
# Phương án A: giá trị trực tiếp trong Compose YAML (không nên)
environment:
  DB_PASSWORD: "real-password-goes-here"
~~~

~~~yaml
# Phương án B: nhập từ .env qua environment (vẫn là environment secret)
environment:
  DB_PASSWORD: "${DB_PASSWORD}"
~~~

~~~yaml
# Phương án C: cấp bằng Compose secret file (cần ứng dụng hỗ trợ)
secrets:
  - db_password
~~~

Ba đoạn là **phương án thay thế**, không phải một file Compose đầy đủ. Phân tích:

- Những rủi ro nào vẫn tồn tại với phương án B dù `.env` đã có trong `.gitignore`?
- Vì sao phương án C không tự tạo môi trường `DB_PASSWORD`?
- Phải kiểm soát file nguồn secret và quyền của Docker Engine như thế nào?
- Nếu đã đưa mật khẩu thật vào log/Git, vì sao cần thu hồi và rotate?
- Vì sao `ARG DB_PASSWORD` trong Dockerfile không phải cách an toàn để sửa việc truyền secret runtime?

### Bài G — Review cấu hình dev/test/prod

Một pipeline triển khai ba môi trường trên cùng tập tin `compose.yaml`. Hãy đề xuất quy ước:

1. Image version/digest lấy từ nguồn nào?
2. App feature flags lấy từ nguồn nào?
3. Ai có quyền override biến ở shell/CI runner?
4. Làm cách nào bắt lỗi thiếu biến quan trọng bằng `:?`?
5. Làm sao xác minh config mà không in password/token?
6. Khi đổi file `--env-file`, cần làm gì để các service nhận giá trị runtime mới?
7. Làm sao giảm rủi ro `.env` của production bị dùng nhầm cho dev?

Đề xuất quy trình review, tạo file mẫu `.env.example` và tài liệu quy định giá trị nào được phép đưa vào Git.

## 15. Checklist quyết định dùng cơ chế nào

| Nhu cầu | Cơ chế nên cân nhắc | Ghi nhớ |
| --- | --- | --- |
| Thay image tag giữa dev/CI | `.env` hoặc `docker compose --env-file` + `image: ${TAG}` | Không tự chuyển TAG vào container |
| Thay port host theo môi trường | Tầng nội suy Compose | Đừng vô tình publish dịch vụ nhạy cảm ra LAN |
| Truyền LOG_LEVEL vào ứng dụng | `environment:` hoặc service `env_file:` | Đặt đúng service, xác định precedence |
| Có hàng chục biến runtime không nhạy cảm | Service `env_file:` | Quản lý path, order, ownership |
| Override một biến tại lần chạy tác vụ | `docker compose run -e` | Chỉ áp dụng cho container lệnh run |
| Khai báo build target | `build.args` + Dockerfile `ARG` | Không tự là runtime env |
| Giá trị mặc định trong image | Dockerfile `ENV` | Có thể bị Compose ghi đè |
| File config mà ứng dụng đọc trực tiếp | Configs/volume hoặc mount file phù hợp | `env_file` không mount file vào container |
| Runtime token/password/private key | Compose `secrets` hoặc secret manager | Không coi .env là secret manager |
| Giá trị chứa `$`/quote cần giữ literal | Quoting đúng hoặc `env_file format: raw` nếu hỗ trợ | Kiểm tra phiên bản Compose |
| File cấu hình local không bắt buộc | `env_file required: false` nếu hỗ trợ | Đừng dùng cho config production sống còn |
| Biến bắt buộc trước khi tạo container | `${VAR:?message}` và validation của app | Fail fast thay vì default rỗng |

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Bạn cần dùng biến để làm gì?"] --> B{"Thay image/port/path trong Compose?"}
    B -->|Có| C["Dùng nguồn nội suy: shell, .env, --env-file"]
    B -->|Không| D{"Ứng dụng cần đọc biến ở runtime?"}
    D -->|Có| E{"Có chứa secret?"}
    E -->|Có| F["Ưu tiên secret manager / Compose secrets"]
    E -->|Không| G["environment hoặc service env_file"]
    D -->|Không| H{"Dùng trong lúc build?"}
    H -->|Có| I["build.args / Dockerfile ARG; BuildKit secrets nếu nhạy cảm"]
    H -->|Không| J["Xem lại phạm vi biến, có cần cấp không?"]
    C --> K["docker compose config --environment"]
    G --> L["compose config + test runtime"]
    F --> M["Kiểm soát secret file, quyền và rotation"]
~~~

## 16. Tóm tắt: hai tầng, hai mục tiêu, hai cách kiểm tra

| So sánh | `.env` dùng nội suy | `env_file:` cấp biến cho container |
| --- | --- | --- |
| Được khai báo ở đâu? | File mặc định hoặc cờ `--env-file` Compose CLI | Trường của **service** trong Compose YAML |
| Ai tiêu thụ trực tiếp? | Compose CLI khi dựng model | Compose khi cấu hình environment của container |
| Tác động tới image/ports/path? | Có, khi YAML tham chiếu biến | Không tự, trừ khi file cũng là nguồn nội suy riêng |
| Biến có tự xuất hiện trong container? | **Không** | **Có**, theo quy tắc parse và ghi đè |
| Có ghi đè bởi shell? | Có, trong ưu tiên nội suy | Không tự nếu không tham chiếu/pass-through |
| Có nhiều file được không? | Có, nhiều cờ `--env-file` | Có, danh sách `env_file` trong service |
| Cách xem kết quả | `docker compose config --environment`/`config` | `config` và phép thử runtime theo quyền |
| Có nên chứa secret không? | Không nên | Không nên nếu có cơ chế secret tốt hơn |

**Điểm cần nhớ:** `.env` **cung cấp giá trị cho Compose để dựng cấu hình**, còn `env_file:` **cung cấp biến cho tiến trình trong container**. Nếu Compose YAML dùng `environment: LOG_LEVEL: "${LOG_LEVEL}"`, hai cơ chế có thể được **kết nối có chủ đích**. Nếu không, chúng độc lập. Khi chẩn đoán lỗi, hãy tìm biến ở đúng tầng, đúng đường dẫn, đúng thứ tự ưu tiên và đúng vòng đời container.

### Tài liệu tham khảo

- [Docker: Variable interpolation in Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker: Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker: Environment variables precedence in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker: Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/)
- [Compose Specification: Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Compose Specification: env_file and environment](https://docs.docker.com/reference/compose-file/container-spec/#env_file)
- [Docker CLI: docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker CLI: docker run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker: Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Dockerfile reference: ARG and ENV](https://docs.docker.com/reference/dockerfile/)





