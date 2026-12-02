# Nội suy biến và nguồn giá trị dùng khi đọc tệp Compose

Một nhóm có file `compose.yaml` chứa:

```yaml
services:
  api:
    image: "registry.example.com/team/api:${APP_TAG}"
    ports:
      - "${HOST_PORT}:8080"
```

Trên laptop, ứng dụng chạy phiên bản `dev` tại cổng 18080; trong CI, cùng file lại triển khai phiên bản `release` tại cổng 8080. Một người tìm thấy `APP_TAG=release` trong `.env` nhưng Compose vẫn lấy giá trị `dev` từ biến môi trường của shell. Người khác đặt `APP_TAG` vào `env_file` của service và ngạc nhiên khi tên image không thay đổi. Có người ghi `$$HOME` trong `command` rồi tưởng Compose bị lỗi vì nó không thay tên ngay lúc parse.

Các tình huống trên không chủ yếu liên quan đến network hay Dockerfile. Chúng xuất phát từ **cơ chế nội suy biến** (*variable interpolation*) khi Docker Compose đọc cấu hình, các **nguồn giá trị** Compose được phép tra cứu và sự khác biệt giữa **biến dùng để xây dựng mô hình Compose** với **biến môi trường được đưa vào container lúc chạy**.

Bài thuộc chương **Cấu hình Compose** của module Docker. Kiến thức này giúp bạn cấu hình service, image, build arguments, port, volume và môi trường triển khai một cách tái lập, có thể kiểm tra, tránh sai khác giữa máy phát triển, CI và production cũng như tránh lộ thông tin nhạy cảm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **thời điểm** Docker Compose thay `${VARIABLE}` và vì sao đó không phải việc shell bên trong container thực hiện.
2. Dùng đúng `$VAR`, `${VAR}`, `:-`, `-`, `:?`, `?`, `:+`, `+` và ký hiệu thoát `$$`.
3. Phân biệt nguồn giá trị **shell environment**, `.env` mặc định, `--env-file` và `.env` ở project directory; hiểu các tình huống thay đổi thứ tự ưu tiên.
4. Đọc được `.env` với giá trị rỗng, chuỗi có dấu nháy, ký tự `#` và nội suy lồng nhau.
5. Phân biệt `--env-file` của lệnh `docker compose` với thuộc tính `env_file:` của service, `environment:`, Dockerfile `ENV` và `build.args`.
6. Kiểm tra cấu hình kết quả bằng `docker compose config` và nguồn nội suy bằng `docker compose config --environment` trước khi chạy container.
7. Thực hành kiểm chứng thứ tự ưu tiên bằng một ví dụ tự chứa, không yêu cầu database, registry riêng hoặc quyền administrator.
8. Chẩn đoán lỗi biến rỗng, sai path, override ngoài ý muốn, escape `$$`, merge nhiều file và khác biệt giữa Bash, PowerShell và CI.

## 1. Hai giai đoạn khác nhau: đọc Compose và chạy container

Docker Compose là công cụ **tạo mô hình triển khai** từ các file Compose cùng bối cảnh chạy lệnh. Nó có thể cần biến để xác định **image nào**, **port nào**, **đường dẫn nào**, hoặc **giá trị environment nào** sẽ được đưa vào cấu hình service.

Khi thấy:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

Compose tra các giá trị `APP_TAG` và `LOG_LEVEL` theo nguồn nội suy của **Compose CLI**, tạo mô hình cụ thể rồi mới thực hiện hành động như `up`, `run`, `build` hoặc `config`.

```mermaid
flowchart TD
    S["Shell environment"] --> P["Compose CLI: đọc và nội suy"]
    E[".env / --env-file theo quy tắc tìm nguồn"] --> P
    F["compose.yaml và các file -f"] --> P
    P --> M["Mô hình Compose đã được thay biến / merge"]
    M --> B["Build image, chọn port, mount, network..."]
    M --> R["Tạo container với environment tương ứng"]
    V["service env_file / environment / Dockerfile ENV"] --> R
    R --> A["Process ứng dụng trong container"]
```

Điểm quan trọng:

- **Nội suy Compose:** thay `${APP_TAG}` để chọn tên image ngay khi đọc cấu hình.
- **Environment runtime:** đặt `APP_MODE=production` vào môi trường của tiến trình container khi tạo/chạy.
- **Nội suy của shell bên trong container:** nếu lệnh `sh -c` nhận chuỗi `$HOME`, chính shell bên trong container mới thay `$HOME`.
- **Dockerfile `ARG`/`ENV`:** có phạm vi và thời điểm riêng; chúng không tự trở thành nguồn giá trị của `${APP_TAG}` trong file Compose.

### Vì sao phải tách hai giai đoạn?

Giả sử service có:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
    env_file:
      - ./runtime.env
```

Và `runtime.env` ghi:

```dotenv
APP_TAG=release
```

**Không nên kỳ vọng** image tự chuyển sang `example/api:release`. Thuộc tính `env_file:` của service chủ yếu cung cấp biến **cho container**, không tự trở thành một nguồn chung để Compose nội suy những trường như `image:` hoặc `ports:`. Muốn ảnh hưởng tên image, `APP_TAG` phải đến từ **nguồn nội suy Compose** như shell, `.env` hoặc `--env-file`.

Đây là một trong những nhầm lẫn phổ biến nhất khi chuyển từ `docker run --env-file` sang Docker Compose.

## 2. Cú pháp nội suy biến mà Compose hỗ trợ

Compose hỗ trợ nội suy trong nhiều **giá trị YAML** khi dùng ký hiệu `$`. Hai dạng cơ bản:

```yaml
services:
  api:
    image: "example/api:$APP_TAG"
    labels:
      description: "release=${APP_TAG}"
```

`$APP_TAG` và `${APP_TAG}` đều có thể được nội suy nếu tên biến hợp lệ. Dạng có dấu ngoặc nhọn giúp biểu thức rõ ràng và hỗ trợ toán tử mặc định/bắt buộc.

### Bảng toán tử quan trọng

Giả sử biến tên `VALUE` có thể ở một trong ba trạng thái: **không được đặt**, **được đặt nhưng rỗng**, hoặc **có chuỗi khác rỗng**.

| Cú pháp | Khi `VALUE` chưa được đặt | Khi `VALUE=""` | Khi `VALUE="ok"` |
| --- | --- | --- | --- |
| `${VALUE}` | Thường thay bằng chuỗi rỗng, kèm cảnh báo | Chuỗi rỗng | `ok` |
| `${VALUE:-fallback}` | `fallback` | `fallback` | `ok` |
| `${VALUE-fallback}` | `fallback` | Chuỗi rỗng | `ok` |
| `${VALUE:?required}` | **Báo lỗi, dừng nội suy** | **Báo lỗi, dừng nội suy** | `ok` |
| `${VALUE?required}` | **Báo lỗi, dừng nội suy** | Chuỗi rỗng | `ok` |
| `${VALUE:+alternative}` | Chuỗi rỗng | Chuỗi rỗng | `alternative` |
| `${VALUE+alternative}` | Chuỗi rỗng | `alternative` | `alternative` |

Hai chi tiết cần thuộc:

- Có dấu **`:`** như `:-` hoặc `:?`: kiểm tra cả **unset** lẫn **set but empty**.
- Không có dấu **`:`** như `-` hoặc `?`: chỉ kiểm tra **unset**; giá trị rỗng vẫn được xem là đã đặt.

Ví dụ:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
    environment:
      # Rỗng nghĩa là dùng "info".
      LOG_LEVEL: "${LOG_LEVEL:-info}"

      # Rỗng được giữ nguyên; chỉ unset mới dùng "off".
      FEATURE_FLAG: "${FEATURE_FLAG-off}"

      # Phải có và không rỗng.
      APP_MODE: "${APP_MODE:?APP_MODE must not be empty}"

      # Chỉ dùng "verbose" khi DEBUG đã đặt và khác rỗng.
      DIAGNOSTIC_MODE: "${DEBUG:+verbose}"
```

Nên dùng `:?` với các input **bắt buộc**, như tên môi trường triển khai hoặc một biến chọn artifact, thay vì âm thầm thay bằng chuỗi rỗng. Không nên buộc người vận hành truyền mật khẩu trực tiếp vào lệnh Compose chỉ vì cú pháp hỗ trợ kiểm tra `:?`; bí mật cần kênh bảo vệ riêng.

### Nội suy lồng nhau

Compose hỗ trợ một số biểu thức lồng nhau, ví dụ:

```yaml
services:
  api:
    image: "example/api:${TAG:-${DEFAULT_TAG:-dev}}"
```

Nếu `TAG` unset hoặc rỗng, Compose lấy `DEFAULT_TAG`; nếu cả hai không có giá trị phù hợp, dùng `dev`.

**Không coi Compose như Bash đầy đủ.** Những phép thay chuỗi phức tạp của shell như `${NAME/foo/bar}` hoặc command substitution `$(command)` không phải cú pháp nội suy Compose được hỗ trợ theo cùng cách. Việc tính giá trị phức tạp nên thực hiện ở công cụ CI/script trước, rồi truyền kết quả qua environment hoặc file cấu hình đã được kiểm soát.

## 3. Khi biến thiếu: cảnh báo, lỗi và giá trị mặc định

Ví dụ:

```yaml
services:
  api:
    image: "example/api:${APP_TAG}"
```

Nếu `APP_TAG` không tồn tại ở bất kỳ nguồn nội suy Compose nào, Compose thường cảnh báo biến không được đặt và thay bằng chuỗi rỗng. Mô hình có thể trở thành `example/api:`, khiến Compose/Docker báo lỗi reference không hợp lệ.

Tránh kiểu lỗi này bằng cách:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:?Set APP_TAG before deploying}"
```

hoặc, khi có giá trị mặc định hợp lý trong môi trường học:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
```

### Nên chọn toán tử nào?

| Nhu cầu | Cú pháp gợi ý | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Có fallback khi unset **hoặc rỗng** | `${VAR:-default}` | Dùng `-` sẽ giữ giá trị rỗng ngoài ý muốn |
| Cần phân biệt cố ý để rỗng với chưa đặt | `${VAR-default}` | Dùng `:-` sẽ xóa ý nghĩa của giá trị rỗng |
| Bắt buộc truyền giá trị khác rỗng | `${VAR:?message}` | Dùng `?` cho phép chuỗi rỗng |
| Bật một giá trị phụ nếu option được đặt | `${VAR:+replacement}` hoặc `${VAR+replacement}` | Chọn sai khi biến có thể rỗng |
| Muốn một ký tự `$` thực sự trong đầu ra | `$$` | Nếu không escape, Compose có thể nội suy sai thời điểm |

**Lưu ý bảo mật:** giá trị mặc định nên dùng cho lựa chọn ít rủi ro (cổng dev, mức log, version demo), không dùng default là credential production hoặc cho phép môi trường quan trọng rơi về chế độ dev mà không phát hiện.

## 4. Thứ tự ưu tiên của các nguồn giá trị khi Compose nội suy

Trong cách dùng Docker Compose CLI hiện đại, nguồn nội suy quan trọng gồm:

1. **Biến môi trường của shell/process đang chạy lệnh Compose** — mức ưu tiên cao nhất trong các nguồn thông thường.
2. **File `.env` ở thư mục làm việc hiện tại (`PWD`)**, khi **không** chỉ định `--env-file`.
3. **Giá trị từ file được chỉ định bằng `--env-file`**, hoặc từ `.env` ở **project directory** theo cơ chế xác định project của Compose.

Trong các trường hợp nguồn cùng cung cấp một tên biến, ưu tiên được áp dụng theo thứ tự trên; cần xét thêm cách chọn project directory và nhiều file `--env-file` ở các mục kế tiếp. Nếu không có cấu hình đặc biệt, `PWD` và project directory thường trùng nhau, nên bạn chỉ thấy một `.env` mặc định.

```mermaid
flowchart TD
    Q["Compose cần giá trị APP_TAG"] --> S{"Shell có APP_TAG?"}
    S -->|"Có"| A["Dùng shell APP_TAG"]
    S -->|"Không"| P{"Không có --env-file và có .env ở PWD?"}
    P -->|"Có"| B["Dùng .env ở PWD"]
    P -->|"Không"| F{"Có nguồn --env-file hoặc project .env phù hợp?"}
    F -->|"Có"| C["Dùng nguồn đó"]
    F -->|"Không"| D["Áp dụng default / required / cảnh báo theo biểu thức"]
```

Sơ đồ mô tả thứ tự khái niệm cho một tên biến; trong thực tế, Compose dựng tập giá trị đầu vào từ các nguồn rồi nội suy mô hình, không cần gọi một lần cho từng biến.

### Ví dụ shell thắng `.env`

File `.env`:

```dotenv
APP_TAG=dev
```

Trong Bash:

```bash
APP_TAG=release docker compose config
```

Khi Compose nhận `APP_TAG=release` từ môi trường lệnh, giá trị này được ưu tiên hơn `APP_TAG=dev` trong `.env`.

Trong PowerShell:

```powershell
$env:APP_TAG = "release"
docker compose config
Remove-Item Env:APP_TAG
```

**Đặc biệt:** biến shell được đặt thành **chuỗi rỗng** vẫn là một biến đã được đặt. Với `${APP_TAG-default}`, nó có thể thắng `.env` nhưng cho kết quả rỗng; với `${APP_TAG:-default}`, fallback được áp dụng vì giá trị rỗng. Đây là hai câu hỏi khác nhau: *nguồn nào thắng* và *toán tử xử lý giá trị thắng như thế nào*.

### Trên Windows và CI

Shell environment còn có thể được tạo từ job variables, profile, script trước đó hoặc biến hệ điều hành. Vì thế hai người cùng checkout repository nhưng chạy ở hai terminal khác nhau có thể thấy model Compose khác nhau.

Trước khi sửa `.env` vì “Compose không đọc file”, hãy kiểm tra **có biến cùng tên đang tồn tại ở shell hay không**. Đồng thời không in toàn bộ environment ra issue/log công khai vì có thể lộ secret.

## 5. File `.env` mặc định được tìm ở đâu?

Trong trường hợp đơn giản:

```text
sample-project/
  compose.yaml
  .env
```

Bạn đứng tại `sample-project` và chạy:

```bash
docker compose config
```

Compose thường dùng `.env` ở thư mục hiện tại để cung cấp các giá trị nội suy chưa bị shell ghi đè.

**Nhưng không nên định nghĩa `.env` là “luôn nằm cạnh compose.yaml” trong mọi tình huống.** Thư mục làm việc hiện tại, project directory và cách bạn chọn file bằng `-f`/`COMPOSE_FILE` có thể khác nhau.

### Nếu lệnh chạy từ thư mục khác

Ví dụ:

```text
workspace/
  .env                 # file ở PWD
  app/
    .env               # file ở project directory
    compose.yaml
```

Bạn đứng tại `workspace` và cấu hình Compose trỏ đến `app/compose.yaml`, hoặc file `.env` ở PWD khai báo `COMPOSE_FILE=app/compose.yaml`. Khi đó Compose có thể nạp `.env` ở PWD với mức ưu tiên cao hơn, sau đó nạp `.env` của project directory với mức ưu tiên thấp hơn theo cơ chế của Compose CLI.

Nếu cả hai chứa `APP_TAG`, file `.env` ở PWD thường thắng file project `.env`, nhưng **shell vẫn thắng cả hai**. Thay đổi cách chạy lệnh có thể thay đổi nguồn được chọn dù file Compose không đổi.

### `COMPOSE_FILE` và `COMPOSE_PROJECT_NAME` cũng có thể đến từ `.env`

`.env` không chỉ dành cho giá trị thay thế bên trong YAML; Compose còn dùng một số **biến cấu hình của chính CLI**:

```dotenv
COMPOSE_FILE=./app/compose.yaml
COMPOSE_PROJECT_NAME=dev-sandbox
APP_TAG=dev
```

`COMPOSE_FILE` có thể thay đổi file/project được Compose đọc, còn `COMPOSE_PROJECT_NAME` có thể thay tên project. Hai biến này **không tự trở thành environment của service container** chỉ vì có trong `.env`.

Vì việc đổi project có thể khiến Compose tạo network, volume và container với tên khác, hãy luôn kiểm tra model thực tế trước khi chạy lệnh `down`, `up` hoặc thao tác với volume production.

## 6. `--env-file`: chọn nguồn nội suy một cách tường minh

Khi không muốn phụ thuộc vào `.env` mặc định, bạn có thể truyền file chứa giá trị:

```bash
docker compose --env-file ./config/dev.env config
```

**`--env-file` là tùy chọn của Compose CLI**, được đặt trước subcommand (`config`, `up`, `run`...). Nó cung cấp **nguồn nội suy khi Compose đọc model**, khác thuộc tính `env_file:` nằm trong `compose.yaml`.

### Đường dẫn tương đối của `--env-file`

Đường dẫn tương đối truyền qua `--env-file` thường được giải quyết theo **thư mục làm việc hiện tại khi chạy lệnh**, không được ngầm hiểu là luôn tương đối với vị trí file Compose. Khi CI chạy từ thư mục khác, cần kiểm soát `PWD` hoặc truyền đường dẫn phù hợp.

Ví dụ:

```bash
# Trong project root:
docker compose --env-file ./config/dev.env config

# Khi đã đứng ở thư mục khác, phải chọn path đúng từ thư mục đó:
docker compose --env-file ./project/config/dev.env -f ./project/compose.yaml config
```

Nếu file được chỉ định không tồn tại, Compose thường báo lỗi. Đây là hành vi hữu ích vì nó tránh việc một file cấu hình môi trường được kỳ vọng nhưng lại bị bỏ qua âm thầm.

### Nhiều `--env-file`: file sau ghi đè file trước

Docker Compose CLI hỗ trợ truyền nhiều file `--env-file` ở các phiên bản hiện đại. Ví dụ:

```bash
docker compose \
  --env-file ./.env \
  --env-file ./dev.env \
  config
```

Nếu cả hai chứa `APP_TAG`, giá trị ở `dev.env` (file chỉ định **sau**) được ưu tiên so với file `.env` (file **trước**), **trừ khi biến cùng tên đang được shell cung cấp với ưu tiên cao hơn**.

Khi đã chỉ định `--env-file`, đừng mặc định Compose còn tự nạp `.env` ở PWD theo cách bình thường. Muốn dùng `.env` làm lớp giá trị nền, hãy liệt kê nó tường minh như ví dụ trên.

### Có nên dùng một file chung cho mọi môi trường?

Một mẫu thuận tiện cho development:

```text
.env              giá trị mặc định phi nhạy cảm
.env.dev          chỉ override các giá trị dành cho dev
.env.staging      chỉ override các giá trị dành cho staging
```

Trong CI, có thể đặt biến bắt buộc qua secret store/CI environment, chọn file không chứa secret theo môi trường và dùng `docker compose config` kiểm tra trước khi triển khai.

**Không biến một file `.env.production` chứa mật khẩu thành “secret manager”.** File dotenv là cấu hình văn bản; quyền đọc, commit nhầm, log và backup có thể làm lộ dữ liệu.

## 7. Cú pháp `.env`: dấu nháy, giá trị rỗng và nội suy

Một file dotenv Compose có thể có các dạng:

```dotenv
# Dòng bắt đầu bằng # là comment.
APP_TAG=3.21
GREETING=hello world
EMPTY_VALUE=

# Với giá trị không có quote, dấu # sau khoảng trắng có thể mở comment.
LOG_LEVEL=debug # comment

# Dấu # liền với giá trị không nhất thiết là comment.
COLOR_HEX=abc#123

# Double quotes và unquoted values có thể tham gia interpolation.
WELCOME="hello ${GREETING}"

# Single quotes giữ nội dung theo nghĩa literal.
LITERAL='price is $9.99'

# Ví dụ escape trong double quotes của .env:
MULTILINE="first\nsecond"
```

Cần hiểu:

- `KEY=value` đặt giá trị; `KEY=` đặt **chuỗi rỗng**.
- `KEY` không có dấu `=` có thể biểu thị biến unset trong cơ chế đọc dotenv; không nên dựa vào dạng này khi muốn một giá trị rõ ràng.
- Dạng **unquoted** và **double-quoted** có thể hỗ trợ nội suy biến; **single-quoted** được xử lý literal, không mở rộng `${...}`.
- Dấu `#` có thể là comment hoặc ký tự thuộc giá trị tùy vị trí và cách quote; dùng quotes để tránh mơ hồ.
- `\n` trong double quotes của dotenv có thể được giải mã thành newline. Dấu gạch chéo và escape trong file dotenv **không nhất thiết có cùng ngữ nghĩa với chuỗi trong Compose YAML**.
- Biến môi trường có thể chứa dấu cách và ký tự đặc biệt, nhưng một số giá trị như URL hoặc token cần được truyền qua kênh cấu hình bảo vệ phù hợp.

### Đừng nhầm nội suy của `.env` với nội suy bên trong YAML

Một file `.env` có quy tắc parse riêng. Một giá trị có dấu nháy đơn trong `.env` giữ dấu `$` literal; còn single quotes **trong YAML Compose** không phải lời bảo đảm để tắt **cơ chế nội suy của Compose**.

Ví dụ cả hai giá trị YAML dưới đây có thể được Compose nội suy:

```yaml
services:
  api:
    labels:
      single_quoted: 'version=${APP_TAG}'
      double_quoted: "version=${APP_TAG}"
```

Nếu muốn gửi ký tự `$` literal từ Compose model đến shell/app, dùng cơ chế `$$` chứ không chỉ đổi kiểu dấu nháy trong YAML.

## 8. Bài lab: thấy rõ nguồn nội suy và environment runtime

Bài lab này dùng `alpine:3.21` và `sh` để in kết quả. Không cần Dockerfile, database, port publishing hoặc quyền administrator. Bạn cần Docker Compose V2, Docker Engine/Docker Desktop chạy Linux containers và quyền tải image Alpine nếu chưa có.

**Phạm vi an toàn:** tạo một thư mục lab mới, không có tài nguyên quan trọng. Các tên biến là ví dụ phi nhạy cảm; đừng đặt token thật vào chúng. Nếu môi trường có shell variables `APP_MODE`, `GREETING` hoặc `LOG_LEVEL` từ công việc khác, hãy ghi nhận chúng vì **shell có ưu tiên cao hơn file**.

### 8.1. Chuẩn bị ba file

Trong thư mục mới `compose-interpolation-lab`, tạo `compose.yaml`:

```yaml
name: compose-interpolation-lab

services:
  probe:
    image: "alpine:${ALPINE_TAG:-3.21}"
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE must be set}"
      GREETING: "${GREETING:-hello-default}"
      LOG_LEVEL: "${LOG_LEVEL-info}"
      LITERAL_DOLLAR: "$$HOME"
    labels:
      - "${LABEL_KEY:-org.example.source}=compose-lab"
    command:
      - sh
      - -c
      - |
        printf 'APP_MODE=%s\n' "$$APP_MODE"
        printf 'GREETING=%s\n' "$$GREETING"
        printf 'LOG_LEVEL=<%s>\n' "$$LOG_LEVEL"
        printf 'LITERAL_DOLLAR=%s\n' "$$LITERAL_DOLLAR"
        printf 'RUNTIME_ONLY=%s\n' "$$RUNTIME_ONLY"
```

Tạo `.env`:

```dotenv
ALPINE_TAG=3.21
APP_MODE=from-dotenv
GREETING=hello-from-dotenv
LOG_LEVEL=
LABEL_KEY=org.example.source
```

Tạo `runtime.env`:

```dotenv
RUNTIME_ONLY=from-service-env-file
LOG_LEVEL=from-runtime-env-file
```

**Tại sao có cả `.env` và `runtime.env`?**

- `.env` được Compose dùng làm **nguồn nội suy khi đọc YAML**.
- `runtime.env` được thuộc tính `env_file:` nạp để cung cấp **environment trong container**.
- `environment.LOG_LEVEL` có mặt trong Compose model nên **ưu tiên hơn** `LOG_LEVEL` cùng tên của service `env_file`, dù giá trị nội suy ra chuỗi rỗng từ `.env`.
- `RUNTIME_ONLY` không có trong `.env` hoặc shell nội suy nhưng vẫn xuất hiện trong container vì service `env_file` truyền nó lúc tạo container.

### 8.2. Kiểm tra trước khi chạy

```bash
docker compose version
docker compose config --services
docker compose config --environment
docker compose config
```

Khi không có shell override, bạn nên thấy model đã sử dụng:

```text
APP_MODE=from-dotenv
GREETING=hello-from-dotenv
LOG_LEVEL=
```

Dạng hiển thị thực tế của `config --environment` và `config` có thể là mapping YAML hoặc format khác theo phiên bản. Hãy **quan sát giá trị**, không so khớp ký tự output cố định của phiên bản riêng lẻ.

Cần lưu ý:

- Image đã chọn là `alpine:3.21`.
- `APP_MODE` là `from-dotenv`.
- `GREETING` là `hello-from-dotenv`.
- `LOG_LEVEL` là chuỗi rỗng: dùng `${LOG_LEVEL-info}` nên **không áp dụng** fallback `info` khi biến đã được đặt rỗng.
- `LITERAL_DOLLAR` chứa chuỗi literal `$HOME` thay vì home directory của máy chạy Compose.
- `RUNTIME_ONLY` có trong cấu hình runtime của service dù nó **không phải biến đầu vào cho nội suy `image:`**.

**Chú ý dữ liệu nhạy cảm:** `docker compose config` có thể hiển thị giá trị environment đã resolved và `config --environment` hiển thị các giá trị nội suy. Không gửi nguyên output chứa secrets vào issue, CI logs công khai hoặc chat.

### 8.3. Chạy container và xem environment thật

```bash
docker compose run --rm probe
```

Kết quả mong đợi về nội dung:

```text
APP_MODE=from-dotenv
GREETING=hello-from-dotenv
LOG_LEVEL=<>
LITERAL_DOLLAR=$HOME
RUNTIME_ONLY=from-service-env-file
```

Lệnh `run --rm` tạo một one-off container rồi xóa sau khi command hoàn tất. Vì không dùng volume và không cần publish port, bài lab không tạo data store lâu dài.

Đây là một bằng chứng trực tiếp của **hai lớp cấu hình**:

1. Compose lấy `APP_MODE`/`GREETING` từ `.env` để tạo model.
2. Container nhận các biến trong `environment` và `env_file`, rồi shell bên trong container đọc các biến `$APP_MODE`, `$GREETING`, `$RUNTIME_ONLY`.

### 8.4. Shell override thắng `.env`

Trên Bash/Linux/macOS/WSL:

```bash
APP_MODE=from-shell docker compose config --environment
APP_MODE=from-shell docker compose run --rm probe
```

Trên Windows PowerShell:

```powershell
$env:APP_MODE = "from-shell"
docker compose config --environment
docker compose run --rm probe
Remove-Item Env:APP_MODE
```

Kỳ vọng `APP_MODE` trong model và output container chuyển thành `from-shell` dù `.env` vẫn ghi `from-dotenv`. Nếu shell đã cung cấp `GREETING`/`LOG_LEVEL` khác ví dụ, các giá trị đó cũng có thể override.

**Đừng sửa `.env` liên tục khi shell đang override nó.** Trước tiên kiểm tra trạng thái biến shell đang có, sau đó chọn cách thiết lập phù hợp cho phiên chạy.

### 8.5. Thử `--env-file` và fallback `:-`

Tạo `dev.env`:

```dotenv
APP_MODE=from-dev-file
GREETING=
LOG_LEVEL=debug
ALPINE_TAG=3.21
```

Nếu không có biến shell cùng tên đang override, chạy:

```bash
docker compose --env-file ./dev.env config --environment
docker compose --env-file ./dev.env run --rm probe
```

Bạn nên thấy:

```text
APP_MODE=from-dev-file
GREETING=hello-default
LOG_LEVEL=<debug>
LITERAL_DOLLAR=$HOME
RUNTIME_ONLY=from-service-env-file
```

Tại sao?

- `APP_MODE` lấy từ file `dev.env` được chọn.
- `GREETING=` là **giá trị rỗng**; toán tử `:-` dùng fallback `hello-default`.
- `LOG_LEVEL=debug` là chuỗi khác rỗng; `${LOG_LEVEL-info}` giữ `debug`.
- `runtime.env` vẫn là nguồn của `RUNTIME_ONLY` vì nó thuộc về **service environment**, không phải môi trường nội suy của Compose.

Nếu muốn **phối hợp** `.env` nền với `dev.env` override, dùng:

```bash
docker compose --env-file ./.env --env-file ./dev.env config
```

Lưu ý file `dev.env` xuất hiện **sau**, nên với tên biến trùng, nó thắng file `.env` trong danh sách, trừ khi shell thắng cả hai.

### 8.6. Quan sát phép kiểm tra bắt buộc

Nếu `APP_MODE` không được đặt ở shell hay trong nguồn dotenv được chọn, biểu thức:

```yaml
APP_MODE: "${APP_MODE:?APP_MODE must be set}"
```

sẽ khiến Compose báo lỗi trước khi tạo container. Nếu `APP_MODE` được đặt thành chuỗi rỗng, toán tử `:?` cũng báo lỗi.

Để kiểm chứng trong một môi trường lab riêng, bạn có thể tạo file `missing-mode.env` chỉ có:

```dotenv
GREETING=hello
```

Sau khi chắc chắn không có `APP_MODE` ở shell, thử:

```bash
docker compose --env-file ./missing-mode.env config
```

Kết quả kỳ vọng: lỗi giải thích cần đặt `APP_MODE`. **Đây là lỗi được mong đợi**; không chạy `up` khi điều kiện cấu hình còn thiếu.

### 8.7. Dọn bài lab

Bài lab chỉ sử dụng `docker compose run --rm`, không tạo named volume. Nếu có container còn chạy do bạn đã thử lệnh khác:

```bash
docker compose down
```

Sau khi chắc chắn không còn sử dụng, bạn có thể xóa **chỉ thư mục lab vừa tạo** bằng công cụ file trên host. Không dùng `docker system prune` chỉ để xóa dữ liệu học thử hoặc xóa volume của các project khác.

## 9. `$$`: trì hoãn nội suy để shell/container tự xử lý

Compose thấy một chuỗi `$VARIABLE` trong **giá trị YAML** và có thể thay nó ngay khi đọc file. Nhưng nhiều lệnh trong container lại cần tự xử lý biến môi trường **lúc chạy**:

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      MESSAGE: "hello-inside-container"
    command:
      - sh
      - -c
      - 'printf "%s\n" "$$MESSAGE"'
```

Dùng `$$MESSAGE` khiến Compose xuất một dấu `$` literal sang command mà container nhận. Sau đó `sh -c` mới mở rộng `$MESSAGE` từ environment **trong container**.

Nếu viết:

```yaml
command: ["sh", "-c", "echo $MESSAGE"]
```

Compose có thể cố tìm `MESSAGE` ở **shell/.env của nơi chạy Compose**. Nếu biến không có, nó thay bằng rỗng và câu lệnh bên trong container không còn khả năng tham chiếu biến runtime dù service đã đặt `environment.MESSAGE`.

### Ba biểu thức trông giống nhau nhưng xảy ra khác thời điểm

| Biểu thức trong Compose | Ai xử lý? | Kết quả mong đợi |
| --- | --- | --- |
| `"${MESSAGE:-hello}"` | **Compose CLI** lúc nội suy | Giá trị từ shell/.env hoặc fallback |
| `"$$MESSAGE"` | Compose thoát `$` để giữ literal; **shell trong container** có thể thay ở runtime | Giá trị environment của container nếu đi vào `sh -c` |
| `'${MESSAGE}'` | Vẫn là **giá trị YAML được Compose nội suy** | Dấu nháy YAML không mặc nhiên tắt interpolation |

**Không áp dụng `$$` tùy tiện cho mọi biến.** Trong `image: "alpine:$$TAG"`, kết quả có thể là tag chứa ký tự `$TAG` literal không hợp lệ; ở đây bạn **muốn Compose nội suy**, không muốn trì hoãn.

### Khi không có shell trong container

Với exec-form command:

```yaml
command:
  - my-program
  - "$$MESSAGE"
```

Compose có thể giữ argument `$MESSAGE` literal, nhưng **không có shell tự mở rộng biến** nếu `my-program` không tự làm việc đó. Nếu muốn truyền giá trị environment như một argument, cần dùng cơ chế ứng dụng hỗ trợ, hoặc cấu hình Compose nội suy trực tiếp khi phù hợp.

## 10. `.env`, `--env-file`, `env_file:` và `environment:` không cùng vai trò

Đây là bảng quan trọng nhất khi thiết kế Compose:

| Vị trí/nguồn | Được dùng để nội suy các trường Compose? | Đặt biến vào container? | Ví dụ |
| --- | --- | --- | --- |
| **Shell environment của Compose CLI** | **Có** | **Không tự động**; chỉ khi service tham chiếu/truyền biến đó | `APP_TAG=dev docker compose config` |
| **`.env` mặc định** | **Có**, theo quy tắc lựa chọn file | **Không tự động** | `APP_TAG=dev` |
| **CLI `--env-file ./dev.env`** | **Có** | **Không tự động** | `docker compose --env-file dev.env up` |
| **Service `env_file: [./runtime.env]`** | **Không phải nguồn tổng quát cho những trường như `image:`** | **Có** | `RUNTIME_ONLY=1` |
| **Service `environment:`** | Phần **giá trị** có thể chứa biểu thức được nội suy | **Có** | `APP_MODE: "${APP_MODE:-dev}"` |
| **Dockerfile `ENV`** | **Không tự cấp input nội suy cho Compose** | Có thể là default runtime trong image nếu không bị override | `ENV APP_MODE=dev` |
| **Service `build.args`** | Giá trị có thể được Compose nội suy | Chuyển giá trị đến Docker build theo hợp đồng Dockerfile `ARG` | `VERSION: "${VERSION:-dev}"` |
| **`docker compose run -e NAME=value`** | Không sửa cách Compose đã nội suy `image:`/`ports:` | Override environment của **one-off container** | `docker compose run -e APP_MODE=test api` |

### Vì sao biến shell không “tự đi vào” container?

Giả sử shell có:

```bash
export SECRET_SOURCE=some-value
```

Chỉ việc biến tồn tại ở shell **không có nghĩa** Docker tự truyền nó vào mọi container. Biến cần được cấu hình qua `environment`, `env_file`, `docker compose run -e` hoặc cơ chế khác được hỗ trợ.

Đây là một điều tốt cho phạm vi quyền truy cập, nhưng **không phải bảo đảm secret sẽ không lộ**: nếu một trường Compose tham chiếu `${SECRET_SOURCE}`, giá trị có thể xuất hiện trong mô hình hoặc các API tạo container.

### `env_file:` và `environment:` cùng đặt một tên

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

Nếu `runtime.env` có `LOG_LEVEL=debug` nhưng nguồn nội suy Compose cho `LOG_LEVEL` là `warn`, container nhận `LOG_LEVEL=warn` từ `environment:`.

Ngay cả khi phần `environment.LOG_LEVEL` là **chuỗi rỗng**, nó vẫn có thể ghi đè giá trị cùng tên trong `env_file`.

Khi có nhiều file trong `env_file`, file được liệt kê sau có thể ghi đè giá trị cùng tên từ file trước; sau đó `environment` của service là lớp cấu hình trực tiếp có độ ưu tiên cao hơn. Một số phiên bản Compose còn hỗ trợ tùy chọn `required`/`format: raw` ở thuộc tính `env_file`; đây là hành vi runtime env file riêng, cần kiểm tra phiên bản nếu dùng.

### Phân biệt với thứ tự ưu tiên environment runtime

Thứ tự ưu tiên **environment bên trong container** là một câu hỏi **khác** với thứ tự ưu tiên **nguồn dùng cho Compose interpolation**. Runtime còn có `docker compose run -e`, `environment`, `env_file` và default `ENV` của image. Giá trị được nội suy từ shell/.env vào `environment` sẽ được áp dụng khi Compose tạo container theo cấu hình đã giải quyết.

Đừng lấy bảng nguồn nội suy ở mục 4 làm bảng ưu tiên tuyệt đối của mọi nguồn runtime env, hoặc ngược lại.

## 11. Cú pháp YAML: string, mapping keys, labels và ports

Interpolation của Compose áp dụng cho **giá trị YAML**, không áp dụng một cách tổng quát cho **tên key trong mapping**.

### Labels: muốn nội suy key, dùng dạng danh sách `KEY=VALUE`

Ví dụ dạng mapping:

```yaml
services:
  api:
    labels:
      "${LABEL_PREFIX}.version": "${APP_VERSION}"
```

Giá trị `${APP_VERSION}` có thể được nội suy, nhưng **tên key** `${LABEL_PREFIX}.version` không được thay theo cách bạn mong đợi. Với những thuộc tính hỗ trợ cả mapping và list dạng `KEY=VALUE`, hãy dùng list:

```yaml
services:
  api:
    labels:
      - "${LABEL_PREFIX:-org.example}.version=${APP_VERSION:-dev}"
```

Tương tự, trong trường hợp cần tên biến environment động, có thể dùng dạng list `"${ENV_KEY}=value"`, nhưng **cấu hình tên biến môi trường động thường gây khó đọc và khó kiểm soát**; nên ưu tiên tên key cố định trong production.

### Ports: dùng quotes để YAML không đoán kiểu

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${HOST_PORT:-18080}:80"
```

Ở đây `${HOST_PORT:-18080}` được Compose nội suy trước khi cấu hình port mapping được xử lý. Dấu quotes giúp trường giữ đúng chuỗi port mapping và tránh các cách YAML parser hiểu sai khi biểu thức chứa dấu hai chấm.

**Không nhầm lỗi nội suy với lỗi bind port.** Nếu `HOST_PORT` được thay thành 18080 thành công nhưng cổng đã được process khác sử dụng, Docker vẫn báo lỗi khi tạo container; đó là vấn đề runtime/host port, không phải lỗi parse `.env`.

### Paths: interpolation thay chuỗi, không bảo đảm path đúng

```yaml
services:
  api:
    build:
      context: "${SOURCE_DIR:-.}"
    volumes:
      - "${DATA_DIR:-./data}:/data"
```

Compose thay giá trị trước, rồi áp dụng quy tắc xử lý path của loại trường tương ứng. Nếu `DATA_DIR` trỏ đến thư mục không tồn tại hoặc sai host/context, lệnh vẫn có thể thất bại dù nội suy không báo lỗi.

Cần phân biệt:

- `--env-file ./config/dev.env`: path CLI thường dựa trên **PWD**.
- `env_file: ./runtime.env`: path của file service environment được giải quyết theo **vị trí file Compose tương ứng**.
- Các path như `build.context` hoặc relative bind source: chịu quy tắc của Compose/project và khi dùng nhiều file có quy tắc merge/path base riêng.

**Không suy rằng mọi đường dẫn trong Compose đều tương đối với `PWD` hoặc đều tương đối với `--env-file`.**

## 12. Nhiều file Compose: nội suy trước khi merge

Một cách triển khai phổ biến:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

File sau có thể override/bổ sung các phần của file trước theo quy tắc merge của Compose. Nhưng **interpolation xảy ra theo từng file trước khi mô hình được merge**.

Điều đó có nghĩa nếu `compose.yaml` có:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-base}"
```

và `compose.dev.yaml` có:

```yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Compose sẽ nội suy các biểu thức từ nguồn Compose CLI trước, rồi merge kết quả. Một giá trị environment được khai báo trong `compose.dev.yaml` **không tự trở thành nguồn để nội suy image tag trong `compose.yaml`**.

### Cần quan sát kết quả cuối thay vì chỉ đọc từng file

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

Nếu bạn chạy Compose từ một vị trí khác, hoặc dùng `COMPOSE_FILE`, `--env-file` và `--project-directory`, hãy ghi lại đầy đủ cách gọi lệnh. Điều đó quyết định **những file nào** được đọc, **nguồn nội suy nào** được sử dụng và một số quy tắc path.

Đối với hệ thống triển khai quan trọng, khuyến khích có một lệnh build/config chuẩn trong script/CI để người vận hành không vô tình thay đổi tổ hợp file và thứ tự override.

## 13. Biến dùng cho build: `build.args` khác `environment`

Compose có thể dùng nguồn nội suy để truyền build arguments:

```yaml
services:
  api:
    build:
      context: .
      args:
        APP_VERSION: "${APP_VERSION:?APP_VERSION is required}"
    image: "example/api:${APP_VERSION}"
    environment:
      APP_MODE: "${APP_MODE:-production}"
```

Dockerfile tương ứng:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG APP_VERSION
LABEL org.opencontainers.image.version="${APP_VERSION}"
CMD ["sh", "-c", "echo runtime app"]
```

Chú ý có **hai trình nội suy ở hai tầng khác nhau**:

1. Compose nội suy `${APP_VERSION}` trong `build.args` và `image` bằng các nguồn của Compose CLI.
2. Dockerfile khai báo `ARG APP_VERSION` để BuildKit/Docker builder nhận tham số lúc build và thay giá trị trong Dockerfile.
3. Dockerfile `ENV`, nếu có, mới thiết lập mặc định runtime bên trong image; `ARG` không mặc nhiên trở thành runtime env.
4. `environment.APP_MODE` là cấu hình runtime, không tự thay `ARG APP_VERSION`.

Cùng tên biến có thể xuất hiện ở cả hai tầng nhưng **phải nối chúng bằng cấu hình tường minh**. Không mặc định việc đặt `ENV APP_VERSION=...` trong Dockerfile sẽ làm Compose biết `APP_VERSION` khi đang chọn tên image ở bước trước.

### Không đưa secret vào `build.args` hoặc tag

Build arguments, labels và image tags có thể xuất hiện trong build metadata/log/history và không phải kênh phù hợp cho mật khẩu hoặc token. Nếu build cần secret, dùng cơ chế secret mount của BuildKit và quyền CI được kiểm soát; nếu runtime cần secret, dùng secret manager/Compose secrets hoặc hạ tầng tương ứng.

## 14. Dùng Compose config để quan sát điều Compose thật sự đọc

Trong quá trình soạn cấu hình, lệnh quan trọng nhất thường là:

```bash
docker compose config
```

Lệnh này đọc các file Compose, nội suy và xuất mô hình được giải quyết, thay vì tự khởi động workload. Nó giúp kiểm tra image, port, volume, environment, networks, labels và config merge trước khi thao tác thật.

Các biến thể thường hữu ích trên các phiên bản Docker Compose V2 phù hợp:

```bash
# Xem model đã resolved.
docker compose config

# Xem nguồn giá trị đang được dùng cho interpolation.
docker compose config --environment

# Chỉ liệt kê tên services.
docker compose config --services

# Kiểm tra tính hợp lệ mà không in toàn bộ model.
docker compose config --quiet

# Xem model mà không nội suy để chẩn đoán biểu thức.
docker compose config --no-interpolate
```

**Kiểm tra phiên bản CLI** nếu một option không có trong môi trường cũ:

```bash
docker compose version
docker compose config --help
```

### `config --environment` không phải `printenv` của container

`docker compose config --environment` báo những giá trị Compose dùng để **nội suy** file. Còn container thực tế nhận environment sau khi áp dụng `env_file`, `environment`, các override runtime và defaults của image. Hai bộ giá trị có thể khác nhau.

Muốn kiểm chứng tiến trình runtime trong một lab an toàn:

```bash
docker compose run --rm SERVICE env
```

**Cảnh báo:** `env` và `config` có thể in secret. Đừng chạy hoặc công khai chúng trong production nếu chứa dữ liệu nhạy cảm. Hãy dùng lệnh kiểm tra giá trị không nhạy cảm được chọn lọc, hoặc so sánh bằng chương trình không in secret.

### Cách tìm biến nào đang được nội suy

Một số phiên bản Compose V2 có tùy chọn như `config --variables` để liệt kê biến được mô hình tham chiếu. Nếu sử dụng, kiểm tra `docker compose config --help` của phiên bản hiện tại. Dù có tùy chọn này, vẫn cần kiểm tra kết quả resolved và tiêu chí bắt buộc `:?`.

## 15. Thiết kế môi trường dev, CI và production không bị “đổi nguồn ngầm”

Khi mô hình Compose chạy trên nhiều máy, hãy cố ý chọn một **hợp đồng cấu hình**:

| Môi trường | Nguồn interpolation thường hợp lý | Cách kiểm tra |
| --- | --- | --- |
| Laptop development | `.env` local cho các giá trị phi nhạy cảm; shell override khi chủ động | `docker compose config --environment` |
| CI build/test | CI variables rõ ràng, file env được chọn bởi pipeline hoặc generated config có kiểm soát | Validate config và lưu bản ghi build/release không chứa secret |
| Staging | File môi trường/secret store quản trị; cùng cấu trúc Compose đã review | Kiểm tra tag/digest, port, networks và required variables |
| Production | Nguồn được duyệt, tham chiếu image immutable và secret manager | So config với release manifest, hạn chế output/log nhạy cảm |

### Đừng trộn default phát triển với production

Ví dụ:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-latest}"
```

Nếu CI quên `APP_TAG`, Compose có thể rơi về tag `latest` vốn có thể bị ghi đè. Trong môi trường release, tốt hơn:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:?APP_TAG is mandatory for releases}"
```

Với triển khai kiểm soát chặt, tham chiếu image theo **digest đã được xác minh**, không chỉ theo tag, và lưu lại tập biến/phiên bản để tái tạo lần deploy.

### Tách cấu hình không nhạy cảm khỏi secret

- Các biến như `APP_MODE`, `HOST_PORT`, `IMAGE_TAG` thường có thể đặt trong file dotenv phi nhạy cảm.
- Mật khẩu database, private key, token cần secret store/mount phù hợp, không ghi vào repository hoặc in trong `docker compose config`.
- Nếu CI cấp biến từ secret store vào shell, giá trị đó vẫn có thể được Compose nội suy và xuất hiện trong cấu hình nếu YAML tham chiếu. **Nguồn an toàn không tự bảo đảm đầu ra an toàn**.
- Cần tách đường đi của build args và runtime credentials; không sử dụng `ARG` như kênh mang secret.

### Khóa phiên bản công cụ khi cần tính tái lập

Cú pháp Compose, hỗ trợ `--env-file` nhiều lần, các option `env_file` và cách normalize có thể thay đổi giữa các phiên bản. Nếu pipeline cần kết quả cấu hình ổn định, ghi nhận phiên bản Docker Compose, cách gọi lệnh, vị trí chạy, danh sách `-f`/`--env-file` và giá trị input phi nhạy cảm.

## 16. Troubleshooting: cùng Compose file nhưng kết quả khác nhau

```mermaid
flowchart TD
    A["Compose dùng sai APP_TAG / PORT / ENV"] --> B["docker compose config --environment"]
    B --> C{"Biến có giá trị từ shell?"}
    C -->|"Có"| D["Kiểm tra override từ terminal/CI"]
    C -->|"Không"| E["Kiểm tra PWD, project directory, --env-file"]
    D --> F["docker compose config"]
    E --> F
    F --> G{"Model đã đúng?"}
    G -->|"Không"| H["Kiểm tra :- vs -, :? vs ?, $$, merge -f"]
    G -->|"Có"| I{"Container runtime vẫn sai?"}
    I -->|"Có"| J["env_file, environment, Dockerfile ENV, run -e"]
    I -->|"Không"| K["Kiểm tra image/port/path và ứng dụng"]
```

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Compose cảnh báo biến không được đặt | Biến thiếu trong shell, `.env`/`--env-file` hoặc tên sai | Kiểm tra `config --environment`, dùng `:?` cho giá trị bắt buộc |
| `.env` đã sửa nhưng model không đổi | Biến shell cùng tên đang thắng, hoặc đang đọc file khác | Kiểm tra shell environment, `PWD`, `COMPOSE_FILE`, `--env-file` |
| `APP_TAG=` vẫn giữ rỗng | Dùng `${APP_TAG-default}` thay vì `:-` | Chọn toán tử phù hợp với unset/empty |
| `${APP_MODE:?}` báo lỗi dù có `runtime.env` | `env_file:` của service không phải nguồn chung cho interpolation | Đặt biến vào nguồn nội suy Compose hoặc thay thiết kế |
| `docker compose config` đúng nhưng process trong container không thấy biến | `.env` chỉ nội suy, chưa có `environment`/`env_file` truyền vào runtime | Thêm runtime configuration đúng mục đích |
| Container thấy giá trị từ `env_file` nhưng model `image` không đổi | Hai thời điểm khác nhau | Dùng shell/`--env-file` cho `image`; `env_file` cho runtime |
| Giá trị trong `runtime.env` bị override | `environment` của service đặt cùng tên | Kiểm tra model resolved và precedence runtime |
| `command` in rỗng dù `environment` có biến | Compose đã nội suy `$VAR` sớm | Dùng `$$VAR` để gửi literal `$VAR` cho shell trong container |
| Đổi quotes trong YAML mà Compose vẫn nội suy | YAML quotes không tắt interpolation | Dùng `$$`; xem khác biệt với single quotes ở `.env` |
| Label key vẫn có `${PREFIX}` literal | Interpolation không áp dụng cho mapping keys như values | Dùng list syntax `"${PREFIX}.key=value"` |
| Port config sai nhưng `.env` đúng | Shell override, syntax quote, thứ tự file hoặc port đã bị dùng | `config`, kiểm tra process/cổng host |
| `--env-file` không tìm thấy file | Relative path tính từ PWD hoặc sai tên | Dùng path đúng, kiểm tra thư mục chạy lệnh |
| Giá trị thay đổi khi chạy từ thư mục khác | PWD `.env` và project dir khác | Chuẩn hóa working directory và invocation |
| Chạy `-f compose.yaml -f override.yaml` kết quả bất ngờ | Nội suy từng file **trước merge**, override thứ tự khác dự kiến | Kiểm tra cả hai file và model sau merge |
| Dockerfile có `ENV` mà Compose vẫn cảnh báo biến thiếu | Image ENV không là nguồn để nội suy Compose | Cấu hình biến cho Compose CLI riêng |
| CI dùng image sai tag dù laptop đúng | CI shell variables/`--env-file` khác dev | Log metadata không nhạy cảm và so config cuối |
| Secret xuất hiện trong `docker compose config` | Secret bị truyền qua `environment`/interpolation | Chuyển sang cơ chế secret phù hợp; hạn chế logs và quyền truy cập |

### Quy trình điều tra ngắn

```bash
# Kiểm tra phiên bản và model.
docker compose version
docker compose config --environment
docker compose config

# Nếu có nhiều file hoặc env file tường minh:
docker compose -f compose.yaml -f compose.dev.yaml \
  --env-file ./dev.env config
```

Nếu biến đã **nội suy đúng trong model** nhưng ứng dụng không nhận được, đừng tiếp tục chỉnh `.env` vô hạn. Hãy chuyển sang kiểm tra `environment`, `env_file`, override one-off, Dockerfile `ENV` và chính process đang chạy.

## 17. Các lỗi tư duy thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “`.env` tự đưa mọi biến vào container.” | **Sai** | `.env` chủ yếu là nguồn nội suy Compose |
| “`env_file:` tự quyết định biến dùng trong `image:${TAG}`.” | **Sai** | Service env file dùng cho runtime, không phải nguồn chung parse-time |
| “Shell environment có thể ghi đè `.env` khi nội suy.” | **Đúng** | Shell có ưu tiên cao hơn trong cách dùng CLI thông thường |
| “Dùng `--env-file` thì Compose luôn tự ghép thêm `.env` mặc định.” | **Sai** | Muốn layer rõ ràng phải chỉ định file mong muốn |
| “`${VAR:-x}` và `${VAR-x}` giống nhau khi VAR rỗng.” | **Sai** | `:-` áp dụng fallback cho rỗng; `-` giữ rỗng |
| “`${VAR:?msg}` chỉ lỗi khi VAR unset, không lỗi khi rỗng.” | **Sai** | `:?` lỗi với unset hoặc rỗng |
| “`$$VAR` giúp trì hoãn việc thay biến đến shell bên trong container.” | **Đúng khi có shell xử lý** | Compose giữ literal `$VAR`; không tự có shell trong exec-form command |
| “Single quotes trong YAML luôn vô hiệu interpolation.” | **Sai** | YAML quotes không phải cơ chế escape của Compose |
| “Single quotes trong `.env` giữ `${VAR}` literal.” | **Đúng** | Quy tắc parse dotenv có xử lý quotes riêng |
| “Compose nội suy mọi key và value trong mapping.” | **Sai** | Thông thường nội suy values; key cần dạng list thích hợp |
| “Nhiều Compose files được merge trước rồi mới nội suy.” | **Sai** | Interpolation được áp dụng từng file trước merge |
| “Dockerfile `ARG` tự tạo biến shell cho Compose CLI.” | **Sai** | Các tầng build/Compose có phạm vi riêng |
| “`docker compose config --environment` là `env` của container.” | **Sai** | Nó cho biết nguồn nội suy Compose |
| “In `docker compose config` lên CI log luôn an toàn.” | **Sai** | Có thể lộ values nhạy cảm |
| “Tên project chỉ phụ thuộc folder chứa Compose file.” | **Sai** | `COMPOSE_PROJECT_NAME`, top-level `name` và flags có thể ảnh hưởng |
| “Một Compose file đúng cú pháp bảo đảm runtime chạy đúng.” | **Sai** | Còn image, port, host path, dependency, credentials và ứng dụng |

## 18. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Ưu tiên.** `.env` có `APP_TAG=dev`. Shell của CI có `APP_TAG=release`. Với `image: "example/api:${APP_TAG}"`, Compose chọn tag nào? Cần lệnh nào để xác nhận kết quả mà không chạy container?

**Bài 2 – Giá trị rỗng.** `LOG_LEVEL=` trong `.env`. So sánh `${LOG_LEVEL-info}` và `${LOG_LEVEL:-info}`. Phần nào cho chuỗi rỗng, phần nào cho `info`?

**Bài 3 – Biến bắt buộc.** Bạn muốn fail sớm nếu `APP_MODE` unset **hoặc rỗng**. Nên dùng `${APP_MODE?error}` hay `${APP_MODE:?error}`? Vì sao?

**Bài 4 – Hai file dotenv.** `.env` có `TAG=base`, `staging.env` có `TAG=rc1`. Bạn chạy `docker compose --env-file ./.env --env-file ./staging.env config` và shell không đặt TAG. Kết quả nào được chọn? Nếu shell đặt `TAG=hotfix` thì sao?

**Bài 5 – Runtime khác interpolation.** File `runtime.env` có `TAG=prod` và service khai báo `env_file: ./runtime.env`. Nhưng `image: "example/api:${TAG:-dev}"` chọn `dev`. Vì sao?

**Bài 6 – Escape dollar.** `environment.MESSAGE=hello` nhưng `command: ["sh","-c","echo $MESSAGE"]` in rỗng nếu shell chạy Compose không có MESSAGE. Sửa câu lệnh để shell **trong container** đọc biến runtime.

**Bài 7 – Quotes.** Vì sao `APP='${OTHER}'` trong `.env` có thể giữ literal, còn một giá trị `'${OTHER}'` trong YAML Compose vẫn được nội suy?

**Bài 8 – Mapping key.** Bạn cần label với tên key dựa trên `LABEL_PREFIX`. Vì sao viết mapping key `"${LABEL_PREFIX}.version"` không đúng ý? Viết lại thành dạng list.

**Bài 9 – Nhiều file Compose.** File base có `image: "example/api:${TAG:-stable}"`, file override có `environment.TAG: "nightly"`. Nếu không có TAG ở nguồn nội suy, image có thành `nightly` không? Giải thích thứ tự interpolation và merge.

**Bài 10 – Path.** Bạn chạy Compose từ `workspace`, file `compose.yaml` ở `workspace/app`, truyền `--env-file ./config/test.env`. Path env file được tìm tương đối với đâu? Còn `env_file: ./runtime.env` trong service thì sao?

**Bài 11 – Bảo mật.** Trong CI, biến `DB_PASSWORD` lấy từ secret store, Compose nội suy nó vào `environment`. Vì sao không nên đăng toàn bộ `docker compose config` lên log công khai? Phương án xử lý secret tốt hơn là gì?

**Bài 12 – Khả năng tái lập.** Hai kỹ sư dùng cùng git commit nhưng `docker compose config` cho hai image tags khác nhau. Hãy nêu ít nhất năm yếu tố cần so sánh trước khi kết luận file Compose bị lỗi.

### Đáp án định hướng

1. `release` do shell ưu tiên cao hơn `.env`. Dùng `docker compose config` và `config --environment` để quan sát.
2. `${LOG_LEVEL-info}` giữ chuỗi rỗng; `${LOG_LEVEL:-info}` cho `info`.
3. `${APP_MODE:?error}` vì kiểm tra cả unset và rỗng; `?` chỉ kiểm tra unset.
4. `rc1` do file sau ghi đè file trước; shell `hotfix` vẫn thắng nếu được đặt.
5. `env_file:` là runtime environment của service, không là nguồn chung cho image interpolation. Cần shell/`.env`/CLI `--env-file` cho `TAG`.
6. `command: ["sh","-c","echo $$MESSAGE"]` để Compose giữ literal `$MESSAGE` cho shell bên trong container.
7. Vì dotenv single quotes có quy tắc literal riêng; YAML single quotes không tắt nội suy của Compose.
8. Dùng `labels: ["${LABEL_PREFIX}.version=value"]` để toàn bộ entry là **value** được Compose nội suy.
9. Không. Nội suy của file base ra `stable` trước khi merge; environment của file override là cấu hình runtime, không cung cấp parse-time TAG.
10. CLI `--env-file` dựa trên PWD nơi chạy; service `env_file` được giải quyết tương đối với file Compose liên quan theo quy tắc Compose.
11. Model config có thể hiển thị password; dùng secrets/runtime secret mount hoặc cơ chế secret manager được quản trị, giới hạn logs và quyền truy cập.
12. Shell env, `PWD`, project directory, `COMPOSE_FILE`, `--env-file`, thứ tự `-f`, Compose version, CI variables, dấu nháy/empty fallback và cách gọi lệnh.

## Tài liệu tham khảo

- [Docker Docs – Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): cú pháp nội suy, nguồn giá trị và cách dùng `.env`/`--env-file`.
- [Docker Docs – Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): thứ tự ưu tiên biến môi trường **runtime** của container.
- [Docker Docs – Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment` và `env_file` của service.
- [Docker Compose Specification – Interpolation](https://docs.docker.com/reference/compose-file/interpolation/): các biểu thức `:-`/`-`/`:?`/`?`/`:+`/`+`, key/value và thứ tự so với merge.
- [Docker Docs – Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): kết hợp file và quy tắc đường dẫn.
- [Docker CLI – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): xem model resolved và các công cụ chẩn đoán cấu hình.

## Kết luận

**Nội suy biến của Docker Compose xảy ra khi Compose CLI đọc cấu hình, không phải lúc process trong container khởi động.** Shell environment, `.env` mặc định và `--env-file` cung cấp giá trị cho `${VAR}` theo thứ tự ưu tiên và quy tắc chọn file. Các toán tử `:-`, `-`, `:?`, `?`, `:+` và `+` quyết định hành vi khi biến unset hoặc rỗng; `$$` giữ literal dollar cho giai đoạn xử lý tiếp theo.

Đừng nhầm nguồn nội suy với `env_file:`, `environment:`, Dockerfile `ARG`/`ENV` hoặc lệnh shell trong container. Mỗi cơ chế có thời điểm và phạm vi riêng. Khi làm việc với nhiều file Compose, nhiều môi trường hoặc các giá trị liên quan build/runtime, hãy dùng `docker compose config` và `docker compose config --environment` để kiểm tra **mô hình cuối cùng trước khi chạy**, đồng thời tránh in secret.

Nếu tiêu chuẩn cấu hình được định nghĩa rõ và đầu vào được chọn tường minh, cùng một file Compose có thể được tái sử dụng giữa dev, CI và production mà không phải dựa vào các giá trị ngầm khó truy vết. Đó là nền tảng của việc đóng gói và chuyển giao ứng dụng Docker một cách nhất quán, an toàn và dễ vận hành.
