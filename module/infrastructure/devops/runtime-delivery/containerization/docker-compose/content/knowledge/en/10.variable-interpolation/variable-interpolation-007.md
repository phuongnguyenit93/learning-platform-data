# Xử lý dấu nháy, ký tự đặc biệt và đường dẫn trong giá trị biến

Một tệp Docker Compose có thể hợp lệ về YAML nhưng chạy sai chỉ vì giá trị cấu hình chứa dấu cách, dấu nháy, dấu `#`, dấu `$` hoặc đường dẫn Windows có ký tự `\`. Ví dụ, mật khẩu dạng `abc$123` có thể bị xử lý ở một lớp khác với mong đợi; chuỗi `hello: world` có thể gây lỗi YAML nếu viết không đúng cách; và bind mount đến thư mục `./test data` có thể bị hiểu sai khi người dùng tự thêm dấu nháy vào giá trị biến.

Bài học thuộc chương **Nội suy cấu hình** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là xây dựng cách xử lý nhất quán giữa shell, tệp `.env`, YAML và Docker Compose CLI, sau đó tự kiểm chứng cấu hình hiệu lực trước khi dựng stack nhiều container có service, network, volume, biến môi trường, healthcheck và secrets. Trọng tâm là **bảo toàn đúng nội dung chuỗi và đúng đường dẫn** khi chuyển từ máy phát triển sang môi trường kiểm thử tích hợp hoặc CI.

## 1. Hiểu bốn nơi có thể xử lý một giá trị

Khi chạy `docker compose`, một giá trị có thể đi qua nhiều lớp:

```text
Terminal / shell
    │  Chọn tham số CLI, truyền biến môi trường của phiên hiện tại
    ▼
Nguồn nội suy của Compose
    │  Shell environment, .env hoặc --env-file theo quy tắc ưu tiên
    ▼
Compose YAML + phép nội suy ${VAR}
    │  Parse YAML, thay biến, hợp nhất các file -f, chuẩn hóa đường dẫn
    ▼
Cấu hình hiệu lực
    │  Tạo container, network, volume và mount
    ▼
Tiến trình bên trong container
       Nhận environment, đường dẫn mount và command cuối cùng
```

Hãy tách các câu hỏi:

1. **Shell có sửa chuỗi trước khi gọi Docker không?** Trong Bash/Zsh, chuỗi trong dấu nháy kép có thể mở rộng `$VAR`, còn chuỗi trong nháy đơn thông thường giữ nguyên ký tự. PowerShell có cú pháp nội suy và escape khác.
2. **Tệp `.env` được Compose đọc theo quy tắc nào?** Cú pháp quote của `.env` ảnh hưởng đến việc giá trị được nội suy tiếp hay giữ nguyên `$`, `#`, dấu nháy và dấu `\`.
3. **YAML hiểu kiểu và chuỗi thế nào?** Khoảng trắng đầu/cuối, dấu `:`, `#` và dấu nháy có thể ảnh hưởng parse; dấu `\` trong chuỗi YAML nháy kép có quy tắc escape.
4. **Compose có thay `${VAR}` không và từ nguồn nào?** Compose nội suy các giá trị trong mô hình; khi cần giữ dấu đô la nguyên văn, `$$` là cú pháp escape của Compose.

Việc đọc mỗi tệp `compose.yaml` hoặc chỉ in `.env` không chứng minh giá trị cuối cùng đã đúng. Lệnh `docker compose config` giúp kiểm tra **mô hình cấu hình mà CLI thực sự hiểu** trước khi tạo container.

## 2. Cú pháp nội suy Compose: mặc định, bắt buộc và escape

Trong giá trị Compose YAML, cú pháp phổ biến là `${NAME}` hoặc `$NAME`. Nên ưu tiên dạng có ngoặc nhọn khi ghép chuỗi để tên biến rõ ràng, nhất là cạnh dấu gạch dưới hoặc chữ số.

| Biểu thức | Ý nghĩa | Khi `NAME` không được đặt | Khi `NAME` được đặt bằng chuỗi rỗng |
| --- | --- | --- | --- |
| `${NAME}` | Dùng giá trị biến | Compose thường cảnh báo và thay bằng chuỗi rỗng | Chuỗi rỗng |
| `${NAME:-fallback}` | Mặc định khi biến **unset hoặc rỗng** | `fallback` | `fallback` |
| `${NAME-fallback}` | Mặc định chỉ khi biến **unset** | `fallback` | Chuỗi rỗng |
| `${NAME:?message}` | Yêu cầu biến có giá trị không rỗng | Báo lỗi, dừng xử lý | Báo lỗi, dừng xử lý |
| `${NAME?message}` | Yêu cầu biến được đặt, cho phép rỗng | Báo lỗi, dừng xử lý | Chuỗi rỗng |
| `${NAME:+replacement}` | Dùng chuỗi thay thế nếu biến được đặt và không rỗng | Chuỗi rỗng | Chuỗi rỗng |
| `${NAME+replacement}` | Dùng chuỗi thay thế nếu biến được đặt (kể cả rỗng) | Chuỗi rỗng | `replacement` |

**Escape literal:** Nếu muốn Compose **không** diễn giải dấu đô la, viết `$$`: `$$HOME` trở thành `$HOME`, còn `$${HOME}` trở thành `${HOME}` sau phép nội suy của Compose. Hai ví dụ này không phụ thuộc vào biến `HOME` của máy chạy CLI. Tuy nhiên, nếu chuỗi kết quả được chuyển cho `sh -c` trong container, shell vẫn có thể mở rộng biến ở giai đoạn runtime. Không nhầm `$${HOME}` với `$$${HOME}`: dạng ba dấu đô la chứa thêm một biểu thức nội suy và có thể cho kết quả khác.

Ví dụ:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-development}"
      API_URL: "${API_URL:?Set API_URL before starting}"
      OPTIONAL_NOTE: "${OPTIONAL_NOTE-default note}"
      PRICE_TEXT: "Cost is $$5"
```

Với giá trị `APP_MODE` chưa được đặt, `APP_MODE` runtime nhận `development`. Nếu `API_URL` chưa được đặt hoặc rỗng, Compose báo lỗi **ngay ở bước đọc cấu hình**. `PRICE_TEXT` có giá trị literal `Cost is $5`, không cần và không dùng một biến tên `5`.

**Phân biệt hai mục tiêu khác nhau:** `${VAR}` lấy giá trị biến từ môi trường **chạy CLI Compose** để điền vào mô hình; `$$VAR` giữ chuỗi `$VAR` qua bước Compose để shell **trong container** có thể mở rộng biến khi thực thi `sh -c`. Ví dụ:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      GREETING: hello
    command:
      - sh
      - -c
      - 'printf "%s\n" "$$GREETING"'
```

Compose chuyển `$$GREETING` thành `$GREETING` trong command của container. Sau đó `sh -c` mới đọc biến runtime `GREETING` và in `hello`. Nếu viết `$GREETING` ngay trong YAML, Compose có thể cố nội suy từ **máy chạy CLI**, trước khi container được tạo.

## 3. Dấu nháy trong tệp `.env`

Tệp `.env` của Compose có quy tắc phân tích riêng; đây **không phải** tệp shell script. Ví dụ tệp `lab.env`:

```dotenv
# Nội dung sau dấu = là một phần của giá trị, trừ phần comment hợp lệ
PLAIN=hello world
QUOTED="hello: world # important"
LITERAL='price is $5 and name is ${USER}'
WITH_DOUBLE="mode=${MODE:-dev}"
HOST_DATA_DIR="./sample data"
EMPTY_VALUE=
```

| Cú pháp `.env` | Kết quả cần lưu ý |
| --- | --- |
| `PLAIN=hello world` | Khoảng trắng **bên trong** giá trị unquoted được giữ; giá trị được trim theo quy tắc parser. |
| `QUOTED="hello: world # important"` | Dấu `:`, khoảng trắng và `#` nằm trong chuỗi nháy kép là nội dung. |
| `LITERAL='price is $5 and name is ${USER}'` | Nháy đơn giữ giá trị **literal** ở bước parser `.env`; chuỗi `${USER}` và `$5` không bị nội suy từ nội dung tệp `.env`. |
| `WITH_DOUBLE="mode=${MODE:-dev}"` | Giá trị nháy kép cho phép nội suy kiểu Compose ngay trong `.env`. |
| `HOST_DATA_DIR="./sample data"` | Compose bỏ lớp dấu nháy để nhận đường dẫn có khoảng trắng. |
| `EMPTY_VALUE=` | Biến được đặt nhưng có giá trị rỗng, khác biến hoàn toàn chưa được đặt. |

Với giá trị không được quote, dấu `#` có thể mở đầu comment nếu có dấu cách trước nó:

```dotenv
A=hello # this is a comment
B=hello#this-is-part-of-value
C="hello # this is part of the value"
D='hello # also part of the value'
```

Đối với `A`, giá trị là `hello`; đối với `B`, `C` và `D`, dấu `#` thuộc nội dung. Khi giá trị có cả dấu cách, `#` hoặc dấu nháy, chọn kiểu quote để người đọc không phải dự đoán đâu là comment.

### Dấu nháy kép và ký tự escape trong `.env`

Parser `.env` hỗ trợ một số escape sequence trong giá trị nháy kép, ví dụ `\n` hoặc `\t` có thể chuyển thành xuống dòng hoặc tab:

```dotenv
MULTILINE="line one\nline two"
TABBED="left\tright"
WINDOWS_PATH='C:\work\test data'
```

Nếu `WINDOWS_PATH` được đặt trong nháy đơn, dấu `\` được giữ nguyên literal. Với đường dẫn Windows trong nháy kép, cần chú ý việc `\t` hoặc `\n` có thể bị phân tích thành ký tự điều khiển. Không lấy thói quen escape của Bash, PowerShell hay JSON áp dụng nguyên xi cho `.env`.

Một thông tin quan trọng khác: **dấu nháy trong giá trị `.env` chỉ giúp parser biết ranh giới chuỗi**, không có nghĩa nó trở thành một phần của biến. Nếu cần giá trị thực chứa ký tự `"` hoặc `'`, phải viết nội dung và escape theo cú pháp `.env`, rồi dùng `docker compose config` để xác minh.

### Dấu `$` trong mật khẩu, URL và JSON

Khi cần chuỗi nguyên văn có `$` trong tệp nguồn nội suy, nháy đơn của `.env` giúp giữ literal:

```dotenv
EXAMPLE_PASSWORD='demo$5!#with:special'
JSON_TEXT='{"amount":"$5","message":"ready: #1"}'
```

Đây là **giá trị minh họa công khai**, không phải cách khuyến nghị lưu mật khẩu thật trong Git. Hãy xác minh xem biến đã được dùng ở đâu trong Compose; bản thân việc đặt biến trong `.env` không tự tạo biến runtime cho container. Khi secret thực sự cần trong build hoặc runtime, dùng cơ chế secrets/secret store phù hợp thay vì ghi plaintext vào tệp có thể bị commit hoặc chia sẻ.

## 4. Dấu nháy và ký tự đặc biệt trong Compose YAML

Sau khi đọc nguồn biến, Compose còn phải parse chính **YAML**. Một số giá trị nên được quote:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      FEATURE_ENABLED: "false"
      RETRY_LIMIT: "3"
      MESSAGE: "hello: world # useful"
      JSON_TEXT: '{"status":"ok","note":"a:b #c"}'
      LITERAL_CURRENCY: "Pay $$5"
      WINDOWS_EXAMPLE: 'C:\work\test data'
```

Trong ví dụ:

- `FEATURE_ENABLED` và `RETRY_LIMIT` là **chuỗi** vì biến môi trường container được biểu diễn như chuỗi; quote giúp tránh YAML tự hiểu `false` là boolean và `3` là số trong những ngữ cảnh nhạy cảm.
- `MESSAGE` chứa `:` theo sau dấu cách và `#`; quote giúp YAML giữ nguyên nội dung thay vì coi đây là cú pháp mapping/comment.
- `JSON_TEXT` được bao ngoài bằng nháy đơn YAML nên các dấu nháy kép bên trong là ký tự bình thường.
- `LITERAL_CURRENCY` dùng `$$` để Compose để lại một dấu `$`.
- `WINDOWS_EXAMPLE` dùng nháy đơn YAML để giữ dấu `\` nguyên dạng.

Trong **YAML nháy kép**, dấu `\` là ký tự escape; ví dụ muốn diễn đạt đường dẫn `C:\work\test data` ngay trong giá trị YAML, cần viết `"C:\\work\\test data"` hoặc dùng nháy đơn `'C:\work\test data'`. Dù vậy, việc một chuỗi đường dẫn hợp lệ trong YAML chưa đảm bảo đường dẫn đó có thể bind mount: cần xem Docker daemon đang chạy ở môi trường nào.

**Không nhầm nháy đơn của YAML với nháy đơn của `.env`.** Nháy đơn trong `.env` có chức năng giữ nội dung literal trước phép nội suy của parser `.env`. Còn Compose áp dụng phép nội suy vào **các giá trị trong mô hình Compose**, nên khi cần bảo đảm ký tự `$` còn nguyên đến container, dùng cú pháp `$$` theo Compose và kiểm tra output `config`. Không trông chờ riêng việc thay nháy kép bằng nháy đơn YAML sẽ luôn chặn nội suy.

### Nội suy không tự áp dụng cho tên khóa mapping

Ví dụ này **không** bảo đảm nội suy tên khóa label:

```yaml
services:
  app:
    image: alpine:3.20
    labels:
      "${TEAM_LABEL_KEY}": "enabled"
```

Compose chủ yếu nội suy ở **giá trị**. Khi cần tên label hoặc environment key động, dùng dạng `KEY=VALUE` trong danh sách, là dạng chuỗi có thể nội suy:

```yaml
services:
  app:
    image: alpine:3.20
    labels:
      - "${TEAM_LABEL_KEY:?Set TEAM_LABEL_KEY}=enabled"
```

Cách này chỉ phù hợp khi thật sự cần khóa động; thông thường tên khóa ổn định dễ review và tránh lỗi hơn.

## 5. Đường dẫn có khoảng trắng, dấu hai chấm và dấu gạch chéo ngược

Bind mount là nơi vấn đề chuỗi thường biến thành lỗi chạy thực tế. Cú pháp ngắn:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - "${HOST_DATA_DIR}:/workspace/data:ro"
```

Ở đây dấu nháy kép bao **một giá trị YAML**, không phải quote dành cho shell. Sau nội suy, nếu `HOST_DATA_DIR=./sample data`, Compose sẽ thấy một mount specification có source chứa khoảng trắng. Khoảng trắng trong giá trị YAML không mặc nhiên tách thành hai tham số shell vì Compose đã parse tệp thành cấu trúc.

Tuy nhiên, cú pháp ngắn dùng dấu `:` làm dấu phân cách, nên những đường dẫn đặc biệt (nhất là drive letter `C:` trên Windows), quyền mount, hay giá trị môi trường khó đọc có thể gây nhầm lẫn. Khi đường dẫn đến từ biến, **cú pháp mount dạng dài** thường rõ ràng hơn:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: "${HOST_DATA_DIR:?Set HOST_DATA_DIR}"
        target: /workspace/data
        read_only: true
        bind:
          create_host_path: false
```

`type: bind` xác định mount thư mục/tệp từ host; `source` là một trường riêng nên người đọc không cần phân tích dấu `:` để hiểu ranh giới; `target` là đường dẫn **bên trong container**. `create_host_path: false` yêu cầu Compose tránh tự tạo thư mục nguồn khi đường dẫn chưa tồn tại, giúp phát hiện typo. Mức hỗ trợ từng tùy chọn tùy phiên bản Compose CLI và môi trường Docker đang dùng.

### Đường dẫn được giải quyết từ đâu?

Phân biệt:

- `--env-file lab.env` là đường dẫn tới tệp nguồn nội suy mà **CLI** nạp; đường dẫn tương đối của tùy chọn này được xét theo **thư mục làm việc hiện tại**.
- `./sample data` được nội suy vào `source` của bind mount và được Compose giải quyết theo thư mục cơ sở của **Compose project/file**. Khi dùng nhiều tệp `-f`, các đường dẫn tương đối thường dựa vào tệp Compose **đầu tiên**; `--project-directory` có thể thay đổi thư mục cơ sở.
- Với Docker Desktop, WSL2 hoặc Docker Engine từ xa, thư mục mà daemon có thể mount không nhất thiết trùng cách nhìn đường dẫn của terminal. Đường dẫn hợp lệ ở shell chưa bảo đảm daemon truy cập được.

Không nên ghép đường dẫn bằng cách nhét thêm dấu nháy vào chính biến, ví dụ `HOST_DATA_DIR='"./sample data"'`: sau khi parser đã đọc dấu nháy đó thành **nội dung**, mount source có thể chứa ký tự `"` ngoài ý muốn. Thay vào đó, giữ biến là đường dẫn sạch và quote tại đúng **lớp cú pháp**.

### Lưu ý Windows và WSL2

- Trong PowerShell, `$env:HOST_DATA_DIR = 'C:\Users\Me\test data'` dùng nháy đơn PowerShell để giữ `\` và khoảng trắng. Đó là quy tắc của PowerShell, không phải quy tắc của Compose YAML.
- Trong tệp `.env`, có thể dùng `HOST_DATA_DIR='C:\Users\Me\test data'` để giữ dấu `\`. Khi đặt giá trị trực tiếp trong YAML, dùng nháy đơn YAML hoặc escape `\` tương ứng.
- Chỉ dùng đường dẫn Windows khi Docker Desktop/engine hiện tại hỗ trợ kiểu mount đó. Nếu lệnh chạy bên trong WSL2, đường dẫn Linux như `/home/user/project/data` hoặc `/mnt/c/...` thường phù hợp hơn. Không cố suy từ một ví dụ rằng mọi Docker context đều nhìn thấy cùng đường dẫn.
- Không hard-code thư mục cá nhân vào Compose file dùng chung; ưu tiên biến môi trường có mặc định an toàn và bước kiểm chứng source mount trước khi chạy.

## 6. Phòng lab: dấu nháy, `#`, `$`, JSON và đường dẫn có khoảng trắng

Lab này dùng image Alpine để quan sát **giá trị cuối cùng bên trong container**. Không cần registry riêng hoặc secrets thật; Docker Compose V2 và Docker daemon đang hoạt động là đủ. Tạo thư mục thực hành riêng với cấu trúc:

```text
interpolation-lab/
├── compose.yaml
├── lab.env
└── sample data/
    └── probe.txt
```

### Bước 1 — Tạo tệp `lab.env`

```dotenv
USER_MESSAGE='Quote "hello": cost $5 #demo'
JSON_PAYLOAD='{"route":"a:b #c","price":"$5"}'
HOST_DATA_DIR="./sample data"
EMPTY_VALUE=
RUNTIME_PATH="/opt/app data"
```

Nháy đơn ở `USER_MESSAGE` và `JSON_PAYLOAD` giữ nguyên dấu `$` trong quá trình parse tệp môi trường. Nháy kép ở `HOST_DATA_DIR` giữ một giá trị đường dẫn có khoảng trắng; sau khi parser bỏ cặp dấu nháy bao ngoài, nội dung source là `./sample data`.

### Bước 2 — Tạo dữ liệu host

Trong Bash, Zsh hoặc WSL2 (đứng tại thư mục `interpolation-lab`):

```bash
mkdir -p "sample data"
printf 'file from host\n' > "sample data/probe.txt"
```

Trong Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\sample data' | Out-Null
Set-Content -LiteralPath '.\sample data\probe.txt' -Value 'file from host'
```

Chọn **một** bộ lệnh phù hợp shell đang dùng. Không cần tạo volume hoặc dùng tài khoản registry. Đường dẫn `sample data` được cố ý đặt có dấu cách để buộc người học kiểm tra quá trình nội suy và bind mount.

### Bước 3 — Tạo `compose.yaml`

```yaml
services:
  inspector:
    image: alpine:3.20
    environment:
      USER_MESSAGE: "${USER_MESSAGE:?Set USER_MESSAGE in lab.env}"
      JSON_PAYLOAD: "${JSON_PAYLOAD:?Set JSON_PAYLOAD in lab.env}"
      COST_LITERAL: "Cost is $$5"
      EMPTY_UNSET_ONLY: "${EMPTY_VALUE-default-if-unset}"
      EMPTY_OR_UNSET: "${EMPTY_VALUE:-default-if-empty}"
      RUNTIME_PATH: "${RUNTIME_PATH:-/opt/default path}"
    volumes:
      - type: bind
        source: "${HOST_DATA_DIR:?Set HOST_DATA_DIR in lab.env}"
        target: /input
        read_only: true
        bind:
          create_host_path: false
    command:
      - sh
      - -c
      - |
        printf 'USER_MESSAGE=[%s]\n' "$$USER_MESSAGE"
        printf 'JSON_PAYLOAD=[%s]\n' "$$JSON_PAYLOAD"
        printf 'COST_LITERAL=[%s]\n' "$$COST_LITERAL"
        printf 'EMPTY_UNSET_ONLY=[%s]\n' "$$EMPTY_UNSET_ONLY"
        printf 'EMPTY_OR_UNSET=[%s]\n' "$$EMPTY_OR_UNSET"
        printf 'RUNTIME_PATH=[%s]\n' "$$RUNTIME_PATH"
        printf 'FILE=[%s]\n' "$$(cat /input/probe.txt)"
```

**Lưu ý:** Trong `command:`, mỗi `$$VARIABLE` giữ ký tự `$` qua bước Compose để shell trong container đọc biến runtime. Phần `$$(cat ...)` giữ cú pháp command substitution cho shell **trong container**. Các biểu thức có `${...}` ở `environment` và `source` lại được Compose nội suy từ `lab.env` trước khi container tồn tại.

### Bước 4 — Xem cấu hình hiệu lực

Từ thư mục chứa `compose.yaml` và `lab.env`:

```bash
docker compose version
docker context show
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml config --quiet
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml config
```

Với Compose V2 hiện đại, lệnh `config` sẽ hiển thị source mount đã được chuẩn hóa (thường là **đường dẫn tuyệt đối** kết thúc bằng `sample data`), giá trị `USER_MESSAGE` và `JSON_PAYLOAD` có `$5` nguyên văn, `EMPTY_UNSET_ONLY` là chuỗi rỗng, còn `EMPTY_OR_UNSET` là `default-if-empty`.

**Không dùng giá trị bí mật thật trong lab:** `config` có thể in toàn bộ environment sau nội suy. Trong dự án thật, dùng `config --quiet` khi chỉ cần kiểm tra cú pháp; khi cần xem giá trị, phải che token/password trước khi đưa output vào issue hoặc CI log.

### Bước 5 — Chạy container và kiểm tra kết quả

```bash
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml run --rm inspector
```

Kết quả dự kiến về nội dung:

```text
USER_MESSAGE=[Quote "hello": cost $5 #demo]
JSON_PAYLOAD=[{"route":"a:b #c","price":"$5"}]
COST_LITERAL=[Cost is $5]
EMPTY_UNSET_ONLY=[]
EMPTY_OR_UNSET=[default-if-empty]
RUNTIME_PATH=[/opt/app data]
FILE=[file from host]
```

Nếu kết quả không đúng, so sánh **đầu ra `config`** và **đầu ra trong container**. Nếu `config` đã sai, lỗi có thể ở parser `.env`, nguồn biến hoặc cú pháp YAML. Nếu `config` đúng nhưng container không đọc được `/input/probe.txt`, cần kiểm tra đường dẫn host, quyền thư mục, cơ chế chia sẻ tệp của Docker Desktop/WSL2 hoặc Docker daemon từ xa.

### Bước 6 — Dọn lab mà vẫn giữ dữ liệu host

```bash
docker compose --env-file lab.env -p interpolation-lab-007 -f compose.yaml down
```

`down` dọn container và network do project tạo. Thư mục bind mount `sample data` vẫn ở host, không bị xóa bởi `down`. Chỉ xóa thủ công thư mục thực hành khi bạn xác định đã không còn cần `probe.txt` hay những tệp khác trong đó. Không dùng `docker system prune` để “sửa” lỗi nội suy.

## 7. Những trường hợp đặc biệt khi phối hợp nhiều tệp Compose

Compose xử lý nội suy **theo từng tệp trước bước merge**. Vì vậy một tệp override có thể thay giá trị sau khi tệp nền đã nội suy, nhưng không thể coi nội suy như một phép thay biến toàn cục chạy thêm lần nữa trên toàn bộ kết quả. Điều này quan trọng khi dùng các tệp `compose.yaml`, `compose.dev.yaml`, `compose.ci.yaml`.

Ví dụ tệp nền:

```yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-warn}"
```

Tệp override:

```yaml
services:
  api:
    environment:
      LOG_LEVEL: "${CI_LOG_LEVEL:-info}"
```

Nếu `LOG_LEVEL=debug` trong shell và `CI_LOG_LEVEL=trace` trong `--env-file`, mô hình hiệu lực của tổ hợp `-f compose.yaml -f compose.ci.yaml` thường có `LOG_LEVEL=trace` vì giá trị ở tệp phía sau được merge vào trường cùng tên. Bản thân `LOG_LEVEL=debug` chỉ được dùng khi nội suy giá trị trong tệp nền, rồi bị override.

Kiểm tra bằng:

```bash
docker compose --env-file lab.env -f compose.yaml -f compose.ci.yaml config --quiet
docker compose --env-file lab.env -f compose.yaml -f compose.ci.yaml config
```

Đây là **mẫu cú pháp** cho một dự án có đủ tệp và các biến tương ứng; không chạy nguyên xi sau lab nếu bạn chưa tạo `compose.ci.yaml`. Đặc biệt, các đường dẫn tương đối trong tổ hợp nhiều `-f` thường dựa trên thư mục tệp Compose đầu tiên. Khi CI chạy từ thư mục khác với local, cần xác nhận lại `--env-file`, `--project-directory`, biến shell và Docker context.

### Khi cần giữ nguyên toàn bộ giá trị `$` trong runtime env file

Một số phiên bản Compose V2 hiện đại hỗ trợ `env_file` dạng dài với `format: raw` để đưa giá trị từ tệp môi trường **của service** vào container mà tránh xử lý nội suy/ký tự escape theo cú pháp env-file thông thường:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - path: ./runtime.env
        format: raw
```

`format: raw` yêu cầu phiên bản Compose hỗ trợ (tính năng được giới thiệu từ Compose 2.30.0). Dùng khi ứng dụng cần giữ những chuỗi như JSON hoặc chuỗi chứa `$` theo đúng định dạng trong `runtime.env`, sau khi đã kiểm tra đầu ra runtime. Nó **không** thay đổi quy tắc nội suy của mọi giá trị khác trong Compose file và không phải kho quản lý secrets.

## 8. Lỗi thường gặp và cách xác định đúng lớp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| `invalid interpolation format` | Chuỗi có `$` giống cú pháp biến nhưng không hợp lệ | Nếu muốn dấu `$` literal trong YAML, dùng `$$`; kiểm tra chính xác đoạn YAML báo lỗi. |
| `The VAR variable is not set` | Biến chưa tồn tại trong nguồn nội suy được Compose sử dụng | Xem tên biến, shell environment, `.env`/`--env-file` và default `${VAR:-...}`. |
| `${REQUIRED:?}` làm `config` thất bại | Biến chưa đặt hoặc rỗng | Cấp giá trị trước khi chạy; không xóa kiểm tra bắt buộc chỉ để tạm vượt lỗi. |
| Chuỗi `#team` bị cắt mất trong `.env` | Giá trị unquoted có phần comment sau khoảng trắng | Đặt chuỗi có `#` trong dấu nháy phù hợp, kiểm tra đầu ra. |
| Dấu nháy `"` xuất hiện bất ngờ trong đường dẫn mount | Dấu nháy bị chèn thành **nội dung biến**, không phải lớp quote | Bỏ dấu nháy dư khỏi giá trị, đặt quote ở YAML hoặc cú pháp `.env`. |
| Đường dẫn Windows có ký tự xuống dòng/tab | `\n` hoặc `\t` bị parser của chuỗi nháy kép xử lý | Dùng nháy đơn phù hợp hoặc escape backslash đúng lớp cú pháp. |
| Bind mount đến `./sample data` không tìm thấy | Sai thư mục cơ sở hoặc path chưa tồn tại | Xem `docker compose config` để biết source thực, tạo đúng thư mục host và kiểm tra quyền. |
| Giá trị từ `.env` không hiện trong container | Biến chỉ được dùng để nội suy; service không khai báo `environment` hoặc `env_file` | Đưa biến vào cấu hình runtime phù hợp rồi tạo lại container. |
| `$HOME` trong `command` bị thay bằng home của máy chạy CLI | Compose đã nội suy `$HOME` trước khi container chạy | Dùng `$$HOME` để dành việc mở rộng biến cho shell trong container. |
| JSON hoặc URL có dấu `:` làm YAML lỗi | Chuỗi được viết unquoted tại vị trí YAML cần quoting | Quote toàn bộ giá trị hoặc nội suy từ biến đã parse hợp lệ; xem `config --quiet`. |
| Giá trị chạy local khác CI dù cùng file | Khác biến shell, `--env-file`, thư mục làm việc hoặc thứ tự `-f` | Ghi nhận lệnh Compose thực tế, Compose version và các nguồn nội suy của từng môi trường. |
| `config` đúng nhưng service vẫn lỗi | Container chưa được tạo lại, mount/volume thiếu quyền, hoặc app xử lý chuỗi tiếp | Kiểm tra `up`/`run`, `ps`, logs, đường dẫn và cách ứng dụng đọc env. |

Để khoanh vùng nhanh, thử kiểm tra theo trình tự: **shell → nguồn biến của Compose → YAML/interpolation → output `config` → container/runtime**. Cách này tránh chỉnh sửa Dockerfile, volume hoặc quyền Docker daemon khi nguyên nhân chỉ là một dấu nháy đặt nhầm.

## 9. Quy trình review giá trị nhạy cảm và đường dẫn trong CI

Khi Compose được dùng để dựng stack phát triển hoặc kiểm thử tích hợp, có thể chuẩn hóa một bước kiểm tra trước khi `up`:

1. **Xác nhận lệnh chạy:** ghi nhận `docker compose version`, thư mục làm việc, `-f`, `--env-file`, `-p` và profile. Không mặc định CI nạp cùng tệp `.env` như laptop.
2. **Phân loại biến:** nội suy image tag/build args, cấu hình runtime, đường dẫn mount, secret và biến chỉ dùng trong `command`. Mỗi nhóm có ngữ cảnh escape khác nhau.
3. **Kiểm tra ký tự đặc biệt:** giá trị có `$`, `#`, `:`, `\`, dấu nháy, khoảng trắng hoặc JSON phải có ví dụ đầu ra mong đợi.
4. **Dùng mặc định và điều kiện bắt buộc phù hợp:** `:-` cho giá trị có thể fallback khi rỗng; `:?` để báo lỗi sớm nếu thông tin bắt buộc chưa có.
5. **Kiểm tra mô hình hiệu lực:** chạy `docker compose ... config --quiet`; khi cần so sánh đường dẫn hoặc giá trị, xem `config` trong môi trường được cấp quyền, che secrets.
6. **Xác nhận mount và environment runtime:** chạy container thử nghiệm bằng Docker context riêng; kiểm tra tệp trong bind mount và giá trị app thực nhận, tránh mở port hoặc ghi đè database thật.
7. **Dọn đúng phạm vi:** `docker compose ... down` cho project thực hành; giữ named volume/bind mount cần thiết và không dùng lệnh xóa dữ liệu rộng khi chưa sao lưu.

Các tùy chọn chẩn đoán bổ sung (tùy phiên bản Compose V2):

```bash
# Xem tên biến/giá trị từ môi trường nội suy: có thể lộ thông tin nhạy cảm
docker compose --env-file lab.env -f compose.yaml config --environment

# Kiểm tra mô hình không thực hiện nội suy để so sánh chỗ đặt biểu thức
docker compose --env-file lab.env -f compose.yaml config --no-interpolate

# Xem đường dẫn tương đối trước chuẩn hóa (nếu CLI hỗ trợ)
docker compose --env-file lab.env -f compose.yaml config --no-path-resolution
```

**Lưu ý bảo mật:** `config --environment` và `config` có thể hiển thị token, mật khẩu và dữ liệu nhạy cảm từ môi trường hoặc `env_file`. Chỉ xem trong terminal tin cậy; không ghi output chứa secrets vào artifact CI hoặc issue công khai. Nếu một secret thật đã lộ, phải xử lý/thu hồi theo quy trình tổ chức thay vì chỉ xóa dòng log.

## 10. Checklist và câu hỏi tự kiểm tra

- [ ] Giải thích được vì sao shell, parser `.env`, YAML và Compose interpolation là các lớp khác nhau.
- [ ] Phân biệt `${VAR:-fallback}` với `${VAR-fallback}` và `${VAR:?message}` với `${VAR?message}`.
- [ ] Biết `$$` giữ ký tự `$` trong Compose YAML; biết dùng `$$VAR` trong `sh -c` khi muốn shell container nội suy biến.
- [ ] Biết nháy đơn trong `.env` giữ giá trị literal, còn giá trị nháy kép có thể nội suy và xử lý escape sequence.
- [ ] Biết khi nào phải quote `#`, `:`, JSON, boolean/numeric strings và đường dẫn trong YAML.
- [ ] Không đưa dấu nháy shell thành nội dung của biến đường dẫn, nhất là khi source có khoảng trắng.
- [ ] Biết dùng bind mount dạng dài và kiểm tra đường dẫn đã chuẩn hóa bằng `docker compose config`.
- [ ] Phân biệt `--env-file` của CLI với `env_file` của service và không coi tệp `.env` là secret store.
- [ ] Biết cách xem cấu hình hiệu lực, xác nhận môi trường container và giữ dữ liệu cần thiết khi dọn lab.

**Câu hỏi 1:** Tệp `.env` có `EMPTY_VALUE=`. Hai biểu thức `${EMPTY_VALUE-default}` và `${EMPTY_VALUE:-default}` cho kết quả gì? **Biểu thức đầu là chuỗi rỗng**, biểu thức sau là `default`, vì dấu `:` làm kiểm tra cả trường hợp rỗng.

**Câu hỏi 2:** Bạn muốn service in biến `LOG_LEVEL` do `environment` cung cấp, nhưng Compose lại cố đọc `$LOG_LEVEL` từ terminal. Viết thế nào trong `command: ["sh", "-c", ...]`? **Dùng `$$LOG_LEVEL`** để chuyển `$LOG_LEVEL` cho shell trong container.

**Câu hỏi 3:** Bind mount source là `./sample data`, file nằm ở `/project/compose.yaml` nhưng job CI gọi Compose từ `/project/scripts`. Điều gì cần kiểm tra? **Đường dẫn `--env-file` được giải quyết từ thư mục chạy lệnh, còn nguồn bind mount được resolve theo cơ sở của Compose project/file**; hãy xem `config` để xác nhận source thực.

**Câu hỏi 4:** `lab.env` có `PASSWORD='p$5#x:y'`. Có an toàn lưu mật khẩu thật trong tệp này rồi commit không? **Không.** Cú pháp nháy đơn giúp bảo toàn ký tự, nhưng không cung cấp cơ chế lưu trữ bí mật. Dùng secret store và cơ chế runtime/build secrets phù hợp.

Khi giá trị cấu hình chứa ký tự đặc biệt, hãy xác định **lớp nào được phép xử lý chuỗi** rồi mới chọn dấu nháy hoặc escape. Dùng `docker compose config` để quan sát giá trị hiệu lực và dùng container thử nghiệm để kiểm chứng runtime. Cách làm này giúp cấu hình Compose vận hành ổn định giữa local và CI, đồng thời hạn chế lỗi đường dẫn, dữ liệu và thông tin nhạy cảm trong stack nhiều container.
