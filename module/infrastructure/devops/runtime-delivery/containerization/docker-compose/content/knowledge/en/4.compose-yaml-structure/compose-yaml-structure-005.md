# Hiểu ảnh hưởng của thụt dòng, dấu nháy và ký tự đặc biệt trong Compose YAML

> **Chương:** Cấu trúc Compose YAML  
> **Phạm vi:** Docker Compose V2 — khai báo nhiều service, network, volume, biến môi trường và healthcheck trong `compose.yaml`.

Docker Compose dùng YAML để mô tả trạng thái mong muốn của một stack nhiều container. YAML ngắn gọn nhưng **khoảng trắng, dấu nháy và một số ký tự mang ý nghĩa cú pháp**. Chỉ cần lùi sai hai dấu cách, bỏ nháy ở một giá trị chứa `: `, hoặc đặt `$` không đúng chỗ, tệp có thể không parse được, parse được nhưng bị Compose từ chối, hoặc hợp lệ nhưng container nhận giá trị khác ý định.

Bài này đi từ cú pháp YAML cơ bản đến các trường hợp thực tế trong `services`, `ports`, `environment`, `volumes`, `healthcheck`, `command` và Compose interpolation. Kết thúc bài, bạn có thể tự kiểm tra một cấu hình Compose trước khi chạy stack phát triển hay kiểm thử tích hợp.

## 1. Kết quả học tập

Sau bài học, bạn sẽ:

1. Đọc được cấu trúc **mapping**, **sequence/list** và **scalar**, dựa vào thụt dòng để xác định một trường thuộc service hay thuộc cấp root.
2. Phân biệt **YAML đúng cú pháp** với **mô hình Compose đúng schema** và **ứng dụng chạy đúng hành vi**.
3. Biết khi nào cần đặt giá trị trong dấu nháy đơn, nháy kép hoặc giữ dạng không nháy; giữ nguyên chuỗi như `"false"`, `"01"`, host port và URL.
4. Xử lý dấu `:`, `#`, `$`, dấu gạch chéo ngược, ngoặc, dấu sao và chuỗi nhiều dòng mà không làm biến nghĩa cấu hình.
5. Kiểm tra cấu hình đã nội suy bằng `docker compose config`, sau đó kiểm tra hành vi ở runtime và xử lý lỗi theo đúng tầng.

**Điều kiện:** Đã có Docker Compose V2 để chạy lệnh `docker compose ...`. Các bước `docker compose config` chủ yếu đọc/kiểm tra cấu hình và không cần chạy container; thử nghiệm `docker compose up` ở cuối bài cần daemon đang hoạt động và khả năng tải image.

## 2. Ba lớp diễn giải: YAML → Compose → chương trình trong container

Giả sử tệp có:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      MODE: "false"
    command: ["sh", "-c", "echo \"$$MODE\""]
```

Ý nghĩa diễn ra theo ba lớp:

1. **YAML parser** đọc khoảng trắng, mapping, list và chuỗi. Nó nhận biết `MODE` có giá trị chuỗi `false`; dấu `\"` bên trong YAML double-quoted scalar được giải mã thành ký tự nháy kép.
2. **Compose** xác thực các khóa như `services`, `image`, `environment`, `command`; xử lý nội suy biến trong **giá trị**. Trong ví dụ, `$$` giữ lại một ký tự `$` để chương trình chạy trong container có thể dùng.
3. **Chương trình trong container** xử lý các đối số command. Với `sh -c`, shell trong container mở rộng `$MODE` khi chạy và in `false`. Nếu không có shell, cách xử lý ký tự `$`, dấu nháy và khoảng trắng có thể khác.

```text
Văn bản compose.yaml
    |
    +--> YAML parser          : đọc cấu trúc, kiểu giá trị, escape
    |
    +--> Docker Compose       : nội suy, kiểm tra schema, dựng mô hình service
    |
    +--> Docker daemon        : tạo network, volume, container...
    |
    +--> Chương trình / shell : xử lý command, biến môi trường lúc chạy
```

**Quy tắc thực hành:** Khi xảy ra lỗi, xác định nó thuộc lớp nào trước khi sửa file. `docker compose config` kiểm tra hai lớp đầu; `docker compose up` và `logs` mới giúp đánh giá hành vi thực tế.

## 3. Thụt dòng quyết định quan hệ cha–con

### 3.1. Mapping, list và scalar

Ba khối xây dựng chính của YAML:

| Kiểu | Dấu hiệu | Ví dụ trong Compose |
|---|---|---|
| **Mapping** (đối tượng key/value) | `key: value` | `services:`, `web:`, `image: nginx:alpine` |
| **Sequence/list** | Các dòng bắt đầu bằng `-` hoặc dạng `[...]` | `ports`, `networks` gắn với service, danh sách `command` |
| **Scalar** (giá trị đơn) | Chuỗi, số, boolean hoặc null | `"18080:80"`, `3`, `true` |

Ví dụ Compose đúng cú pháp:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    environment:
      APP_MODE: "development"
    networks:
      - internal

networks:
  internal: {}
```

- `services` và `networks` là **hai khóa cùng cấp root**.
- `web` là tên một service nằm trong `services`.
- `image`, `ports`, `environment`, `networks` thuộc về service `web`.
- `- "127.0.0.1:18080:80"` là **phần tử của list `ports`**, không phải khóa mới.
- `internal: {}` khai báo network mang tên `internal` ở cấp root; `networks: - internal` bên trong `web` chỉ định service sẽ tham gia network đó.

Không có dấu ngoặc đóng block kiểu ngôn ngữ lập trình. **Mức thụt dòng chính là ranh giới cấu trúc**.

### 3.2. Dùng dấu cách, không dùng tab để thụt dòng

Nên thống nhất **2 dấu cách mỗi cấp** để dễ đọc, nhưng YAML không bắt buộc đúng hai dấu cách; điều cần giữ là độ sâu nhất quán. Tab **không được dùng làm ký tự thụt dòng YAML**.

Sai (dấu `⇥` biểu diễn một tab):

```text
services:
⇥web:
⇥⇥image: nginx:alpine
```

Đúng:

```yaml
services:
  web:
    image: nginx:alpine
```

Hãy bật hiển thị whitespace trong editor khi thấy lỗi parser khó hiểu. Đừng dùng tab để căn các khóa hoặc list, kể cả khi giao diện editor nhìn chúng thẳng cột.

### 3.3. Sai thụt dòng có thể đổi hẳn ý nghĩa

**Sai — `ports` bị đặt thành một service khác**:

```yaml
services:
  web:
    image: nginx:alpine
  ports:
    - "18080:80"
```

YAML có thể đọc `ports` như một **khóa nằm trong `services`**, ngang hàng với `web`. Compose sẽ không hiểu một service mang tên `ports` với giá trị list như vậy. Một lỗi thụt dòng đã biến một thuộc tính service thành mục sai schema.

**Đúng — `ports` thuộc `web`**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18080:80"
```

**Sai — giá trị `ports` không phải list**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      "18080:80"
```

Đây là một ví dụ **có thể hợp lệ ở lớp YAML** (giá trị string) nhưng sai kiểu dữ liệu Compose mong đợi cho `ports`: một danh sách hoặc cấu trúc tương ứng. Việc chỉ nhìn thông báo “YAML parsed” không đủ để kết luận Compose chạy được.

### 3.4. Dấu `-` thuộc list, không thuộc tên khóa

Hai dạng list tương đương về cấu trúc:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18080:80"
      - "18443:443"
```

```yaml
services:
  web:
    image: nginx:alpine
    ports: ["18080:80", "18443:443"]
```

Dạng nhiều dòng dễ review và thêm comment; dạng `[...]` phù hợp danh sách ngắn. Dấu phẩy và ngoặc vuông ở dạng inline có ý nghĩa cú pháp, còn list dạng block cần `-` ở mỗi phần tử. Với các thành phần phức tạp (map trong list), nên dùng dạng block:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

`target`, `published`, `host_ip`, `protocol` cùng thuộc **một phần tử mapping** trong list `ports`. Lỡ thụt `published` thành một phần tử mới sẽ đổi kiểu dữ liệu và gây lỗi.

### 3.5. Cấp root khác cấp service

Ví dụ volume bền vững cần hai nơi khác nhau:

```yaml
services:
  database:
    image: postgres:16
    volumes:
      - db_data:/var/lib/postgresql/data
    # Cần cấu hình xác thực/khởi tạo database khi dùng thực tế.

volumes:
  db_data: {}
```

`volumes` **bên trong service** là danh sách mount. `volumes` **ở cấp root** khai báo volume dùng chung, vòng đời độc lập với một container. Tương tự với `networks`. Đừng đặt nhầm top-level `volumes`/`networks` vào trong `services.database`.

## 4. Dấu nháy thay đổi cách YAML đọc giá trị

YAML có ba cách viết scalar dạng chuỗi: **không nháy** (plain), **nháy đơn** (`'...'`) và **nháy kép** (`"..."`).

| Cách viết | Khi thích hợp | Điểm cần nhớ |
|---|---|---|
| `image: nginx:alpine` | Giá trị đơn giản không vướng ký tự cú pháp | Dấu `:` trong `nginx:alpine` không theo sau bởi dấu cách nên thường hợp lệ. |
| `APP_MODE: 'dev: local'` | Muốn giữ literal, không cần escape `\n` | Trong YAML single quote, viết `''` để biểu diễn một dấu `'`. |
| `MESSAGE: "line1\nline2"` | Cần escape kiểu YAML như `\n`, `\"`, `\\` | YAML chuyển `\n` thành **ký tự xuống dòng**, không phải hai ký tự `\` và `n`. |

Ví dụ so sánh:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      A: 'It''s ready'
      B: "It\nworks"
      C: 'It\nworks'
      D: "value: with a colon"
      E: "tag #1"
```

- `A` trở thành chuỗi `It's ready`.
- `B` chứa xuống dòng thật giữa `It` và `works`.
- `C` giữ nguyên hai ký tự `\` và `n`.
- `D` và `E` dùng nháy để tránh các ký tự `: ` hoặc `#` bị hiểu thành cú pháp trong một số vị trí.

### 4.1. Vì sao nên nháy giá trị boolean, số và port?

Compose cần nhiều trường **là chuỗi**, đặc biệt giá trị biến môi trường:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      ENABLE_FEATURE: "false"
      RETRY_CODE: "007"
      SWITCH: "off"
    ports:
      - "127.0.0.1:18080:80"
```

Nháy `"false"` giữ ý định **chuỗi** thay vì boolean YAML; `"007"` giữ số 0 ở đầu; `"off"` tránh diễn giải kiểu boolean trong những trình đọc YAML hoặc công cụ kiểm tra khác nhau. Cú pháp ngắn `ports` luôn nên dùng dấu nháy để không phụ thuộc cách parser đọc chuỗi có số và dấu `:`.

Phân biệt:

```yaml
services:
  app:
    image: alpine:3.20
    stdin_open: true
    tty: true
    environment:
      DEBUG: "true"
```

`stdin_open` và `tty` là các trường Compose nhận **boolean** nên dùng `true` không nháy. `DEBUG` là **biến môi trường bên trong container**, giá trị được truyền dưới dạng chuỗi nên nên viết `"true"`. Không phải cứ nháy mọi scalar là đúng: phải nhìn **kiểu dữ liệu Compose quy định cho từng trường**.

### 4.2. Dấu nháy YAML không đồng nghĩa với dấu nháy shell

Xét:

```yaml
services:
  app:
    image: alpine:3.20
    command:
      - sh
      - -c
      - 'echo "Hello: YAML and shell"'
```

Hai dấu `'...'` bên ngoài là cú pháp **YAML**; chúng được bỏ đi khi tạo chuỗi command. Hai dấu `"..."` bên trong là ký tự thực trong tham số truyền đến `sh -c`, nên **shell** đọc chúng khi chạy. Nếu sử dụng dạng list `command` không gọi `sh -c`, đừng kỳ vọng các toán tử shell như `&&`, `|` hay mở rộng biến sẽ tự động hoạt động.

> **Điều cần tránh:** Cố sửa lỗi shell bằng cách thêm dấu nháy YAML mà chưa xác định command đang ở dạng list argument hay được thực thi qua shell.

### 4.3. Chuỗi đường dẫn chứa `\`

Trong chuỗi **nháy kép YAML**, dấu `\` mở đầu một escape; nhiều tổ hợp không hợp lệ có thể gây lỗi parser. Ví dụ đường dẫn Windows viết dạng `"C:\project\data"` có thể chứa escape không mong muốn hoặc không hợp lệ. Để giữ nguyên backslash, dùng nháy đơn `'C:\project\data'` hoặc escape từng dấu `"C:\\project\\data"`; khi có thể, ưu tiên dấu `/` hoặc mount dạng long syntax theo nền tảng đang dùng.

Trong Linux/WSL và ví dụ đa nền tảng, bind mount dạng long syntax thường dễ kiểm tra:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./html
        target: /usr/share/nginx/html
```

Thư mục `./html` phải có thật và chứa nội dung phù hợp nếu dùng để thay tài liệu web mặc định. Trích đoạn trên minh họa cách biểu diễn đường dẫn; chú ý rằng bind mount sẽ che nội dung có sẵn tại đường dẫn target trong image.

## 5. Các ký tự đặc biệt thường gây lỗi

| Ký tự/dạng | Khi có ý nghĩa cú pháp | Cách dùng an toàn |
|---|---|---|
| `:` | Phân cách key và value; dấu `: ` trong plain scalar có thể làm YAML hiểu nhầm | Nháy chuỗi như `"http: ready"`; với URL không có khoảng trắng sau `:`, plain có thể hợp lệ nhưng nháy vẫn rõ ý |
| `#` | Bắt đầu comment khi đứng ở vị trí phân tách phù hợp (ví dụ sau khoảng trắng) | Nháy `"phase #1"` nếu dấu `#` là nội dung |
| `-` | Mở một mục list khi theo sau bởi khoảng trắng ở vị trí thích hợp | Viết đúng độ sâu `- "18080:80"`, không nhầm với phép trừ |
| `[ ]`, `{ }`, dấu phẩy | Cú pháp list/map inline (flow collection) | Nếu cần giữ làm text, nháy chuỗi; `{}` có nghĩa mapping rỗng |
| `&name`, `*name` | Tạo anchor và alias trong YAML | Nháy nếu muốn literal `"*name"`; dùng anchor khi thực sự cần tái sử dụng |
| `!` | Dùng trong cú pháp tag YAML; Compose cũng có một số tag đặc biệt trong ngữ cảnh merge | Nháy literal như `"!important"` |
| Dấu pipe (&#124;), `>` | Mở scalar nhiều dòng | Xem cách chúng giữ/gộp newline bên dưới |
| `$`, `${VAR}` | Docker Compose interpolation, không phải cú pháp lõi YAML | Dùng cú pháp Compose đúng và `$$` khi muốn giữ một dấu `$` literal |
| `\` | Escape bên trong YAML double-quoted scalar | Dùng `\\` hoặc nháy đơn nếu muốn backslash nguyên vẹn |

### 5.1. Dấu `:` và dấu `#` trong giá trị

So sánh:

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      URL: "http://api:8080/v1/items"
      NOTE: "Trạng thái: đang thử nghiệm"
      TAG: "release #5"
      PASSWORD_HINT: "abc#def"
```

Với plain scalar `NOTE: Trạng thái: đang thử nghiệm`, chuỗi `: ` có thể làm YAML đọc sai. Với `TAG: release #5`, phần sau `#` có thể trở thành comment và giá trị thực chỉ còn `release`. Trường `PASSWORD_HINT` minh họa text, **không phải nơi lưu secret thực tế**; mật khẩu/token thật không nên hard-code trong `compose.yaml`.

### 5.2. Dùng `|` và `>` cho chuỗi nhiều dòng

```yaml
services:
  app:
    image: alpine:3.20
    environment:
      BANNER: |
        Dòng thứ nhất
        Dòng thứ hai
      SUMMARY: >-
        Dòng này sẽ được
        gộp thành một câu.
```

- `|` **giữ** dấu xuống dòng giữa các dòng; mặc định có newline ở cuối (chomping mặc định).
- `>` **gộp** nhiều xuống dòng giữa các dòng văn bản thường thành khoảng trắng; các trường hợp dòng trống/indent bổ sung có quy tắc riêng.
- Hậu tố `-` trong `>-` **bỏ** newline cuối chuỗi.

Chuỗi nhiều dòng hữu ích cho script, message và các biến cấu hình; nhưng phải chú ý ký tự xuống dòng có thể ảnh hưởng đến cách ứng dụng nhận giá trị. `|`, `>` chỉ là cơ chế YAML, không tự biến nội dung thành shell script.

### 5.3. Anchor (`&`) và alias (`*`) dùng để tái sử dụng

```yaml
x-common-env: &common-env
  LOG_LEVEL: "info"
  APP_MODE: "dev"

services:
  api:
    image: alpine:3.20
    environment: *common-env
    command: ["sh", "-c", "env"]

  worker:
    image: alpine:3.20
    environment: *common-env
    command: ["sh", "-c", "env"]
```

`&common-env` định nghĩa anchor cho một mapping; `*common-env` tham chiếu mapping đó. Trường `x-common-env` là extension field để lưu cấu hình tái sử dụng, không tạo container. Anchor giúp hạn chế lặp trong nhiều service nhưng cũng khiến thay đổi ở một chỗ ảnh hưởng nhiều nơi; cần review giá trị thực sau khi mở rộng bằng `docker compose config`.

**Đặc biệt:** `*common-env` viết không nháy là **alias YAML**, còn `"*common-env"` là một chuỗi text. Khi dùng anchor với merge map (`<<: *name`), hãy phân biệt rõ việc merge mapping với việc ghi đè một key; không tự cho rằng các danh sách bên trong sẽ được nối phần tử.

## 6. Dấu `$`, biến môi trường và thời điểm nội suy

Compose hỗ trợ các biểu thức lấy giá trị biến trước khi tạo container:

| Biểu thức trong `compose.yaml` | Ý nghĩa |
|---|---|
| `${HTTP_PORT}` | Dùng giá trị biến `HTTP_PORT`; nếu không được đặt, Compose thường cảnh báo và thay bằng chuỗi rỗng |
| `${HTTP_PORT:-18080}` | Dùng `18080` nếu biến **chưa đặt hoặc rỗng** |
| `${HTTP_PORT-18080}` | Dùng `18080` nếu biến **chưa đặt**; biến đặt nhưng rỗng sẽ giữ rỗng |
| `${DB_PASSWORD:?Cần DB_PASSWORD}` | Báo lỗi nếu biến chưa đặt hoặc rỗng; hữu ích để phát hiện thiếu cấu hình trước khi chạy |
| `$$` | Giữ lại ký tự `$` literal, để không bị Compose nội suy ở giai đoạn này |

Ví dụ:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Nếu `HTTP_PORT` không được cung cấp, Compose sử dụng port host `18080`. Có thể đặt biến cho lệnh chạy (Bash):

```bash
HTTP_PORT=18081 docker compose config
```

PowerShell:

```powershell
$env:HTTP_PORT = "18081"
docker compose config
```

Biến được đọc khi Compose **phân giải tệp cấu hình**; quá trình này không tương đương việc biến tự xuất hiện trong container. Với ví dụ trên, `APP_MODE` được khai báo trong `environment` nên container nhận được giá trị đã phân giải.

### 6.1. Biến Compose và biến shell trong container là hai giai đoạn khác nhau

Muốn shell **trong container** đọc `$TARGET` khi chạy, dùng `$$TARGET` trong file Compose:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      TARGET: "container"
    command:
      - sh
      - -c
      - 'echo "Target: $$TARGET"'
```

Luồng giá trị:

```text
YAML scalar:       echo "Target: $$TARGET"
Compose xử lý:    echo "Target: $TARGET"
sh trong container: mở rộng $TARGET thành "container"
Kết quả:          Target: container
```

Đừng coi nháy đơn **trong YAML** như cách bảo vệ `$` chắc chắn trước Compose. Nếu mục tiêu là giữ ký tự `$` cho container xử lý sau này, hãy dùng cú pháp escape `$$` của Compose. Nháy đơn/nháy kép còn có quy tắc riêng trong **tệp `.env`**, nhưng `.env` và `compose.yaml` là hai định dạng/ngữ cảnh cần phân biệt.

### 6.2. Không nhầm `.env`, `env_file` và `environment`

- Tệp `.env` bên cạnh project có thể cung cấp **giá trị cho việc nội suy** khi Compose đọc `compose.yaml` (tùy cách chạy và tùy chọn `--env-file`).
- `env_file:` trong service cung cấp biến môi trường **cho container** từ một tệp được chỉ định.
- `environment:` khai báo trực tiếp các biến môi trường của service; các giá trị có thể dùng interpolation trước khi container được tạo.

Biến do shell, `.env` và `--env-file` cung cấp có thứ tự ưu tiên nhất định, phụ thuộc cách chạy Compose. Khi kết quả khác mong đợi, kiểm tra môi trường thực tế mà CLI đang sử dụng và [quy tắc interpolation trong tài liệu Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/).

Không commit token/mật khẩu thật trong `compose.yaml` hay `.env` công khai. Compose secrets dùng để cung cấp dữ liệu nhạy cảm cho container lúc chạy; credentials để kéo image từ registry thuộc cơ chế xác thực registry khác.

### 6.3. Interpolation chủ yếu áp dụng cho value, không tự đổi tên key

Trong mapping sau, `${LABEL_KEY}` là **key**, nên không nên trông chờ interpolation giống value:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      ${LABEL_KEY}: "web"
```

Khi cần nội suy phần tên label, dùng cú pháp list `key=value`:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_KEY:-org.example.role}=web"
```

Điều này cũng liên quan dạng list của `environment` (`- KEY=value`). Khi biến là **tên khóa**, cần xem Docker Compose hỗ trợ interpolation ở dạng nào, thay vì chỉ thêm dấu nháy.

## 7. Một tệp Compose hoàn chỉnh để thực hành

Tạo một thư mục bài tập riêng, sau đó lưu nội dung sau vào tệp `compose.yaml`. Đây là stack một service Nginx để quan sát cấu trúc YAML, port, biến môi trường, network, volume và healthcheck; môi trường thực tế nhiều service cũng tuân thủ những quy tắc thụt dòng này.

```yaml
name: yaml-structure-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${HTTP_PORT:-18088}:80"
    environment:
      APP_MODE: "development"
      FEATURE_ENABLED: "false"
      BANNER: "Hello: #Compose"
    networks:
      - internal
    volumes:
      - type: volume
        source: nginx_cache
        target: /var/cache/nginx
    healthcheck:
      test:
        - CMD-SHELL
        - 'wget -q -O /dev/null http://127.0.0.1/ || exit 1'
      interval: 10s
      timeout: 3s
      retries: 3

networks:
  internal: {}

volumes:
  nginx_cache: {}
```

**Vì sao ví dụ này dùng nhiều dạng viết?**

- `name`, `services`, `networks` và `volumes` đều ở cấp root.
- `ports` là list; chuỗi `IP:host:container` được nháy kép và có nội suy mặc định cho host port.
- Các giá trị `APP_MODE`, `FEATURE_ENABLED`, `BANNER` ở dạng string. Dấu `: `, `#` trong `BANNER` không làm nó trở thành mapping/comment.
- `volumes` trong service dùng **long syntax** (map lồng trong list), còn `volumes` ở root khai báo named volume.
- `healthcheck.test` là list: phần tử đầu `CMD-SHELL` yêu cầu chạy lệnh qua shell; chuỗi test dùng nháy đơn YAML để giữ literal và không có biểu thức `$VAR` cần nội suy.

### 7.1. Kiểm tra cấu trúc trước khi khởi chạy

Trong thư mục chứa file:

```bash
docker compose config --quiet
docker compose config
docker compose config --services
```

| Lệnh | Giá trị kiểm tra |
|---|---|
| `docker compose config --quiet` | Kiểm tra/chuẩn hóa cấu hình mà không in toàn bộ model nếu thành công; hữu ích để phát hiện lỗi YAML và lỗi schema Compose |
| `docker compose config` | Xem mô hình đã parse, nội suy và chuẩn hóa; đối chiếu mức thụt dòng, port, environment, network, volume |
| `docker compose config --services` | Liệt kê tên service Compose đã nhận dạng; ví dụ này chỉ có `web` |

Không đưa toàn bộ output `docker compose config` lên ticket công khai nếu file có biến môi trường chứa secret; output có thể hiển thị giá trị sau nội suy.

Nếu muốn kiểm tra giá trị biến đầu vào được nội suy, chạy `docker compose config --environment` trên cấu hình **không có secret**, hoặc kiểm tra trực tiếp môi trường của shell. Trong dự án thật, ưu tiên kiểm tra tên biến, nguồn và quyền truy cập trước khi in giá trị nhạy cảm.

### 7.2. Chạy thử và quan sát kết quả

```bash
docker compose up -d
docker compose ps
docker compose port web 80
```

Trên Linux/macOS:

```bash
curl -I http://127.0.0.1:18088
```

Trên Windows PowerShell:

```powershell
curl.exe -I http://127.0.0.1:18088
```

Nếu bạn có `HTTP_PORT` được đặt từ môi trường, thay `18088` bằng cổng thực tế hiển thị trong `docker compose port web 80`. `curl` kỳ vọng có HTTP response từ Nginx. Xem trạng thái và thông tin healthcheck:

```bash
docker compose ps
docker compose logs --tail=50 web
```

Sau bài tập:

```bash
docker compose down
```

Lệnh này dừng và xóa container/network do project tạo, **không xóa named volume theo mặc định**. `nginx_cache` chỉ là volume minh họa; với project có database, hãy đặc biệt cẩn trọng trước các lệnh có `--volumes`.

## 8. Chẩn đoán ba loại lỗi dễ nhầm

### Loại 1: lỗi cú pháp YAML

Ví dụ dấu nháy mở mà không đóng:

```yaml
services:
  web:
    image: "nginx:alpine
```

Parser không thể tạo cây dữ liệu. Lỗi thường nêu dòng/cột gần vị trí sai, nhưng nguyên nhân có thể ở dòng trước đó (ví dụ thiếu dấu nháy). Kiểm tra dấu nháy, khoảng trắng, ngoặc và đầu block.

### Loại 2: YAML hợp lệ nhưng sai schema Compose

Ví dụ:

```yaml
services:
  web:
    image: nginx:alpine
    ports: "18080:80"
```

YAML có thể đọc giá trị `ports` thành scalar string, nhưng Compose yêu cầu danh sách. Sửa thành:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18080:80"
```

Tương tự, viết nhầm `service:` thay cho `services:` vẫn có thể là YAML hợp lệ nhưng không khai báo stack theo schema Compose.

### Loại 3: Compose hợp lệ nhưng hành vi runtime sai

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      DB_HOST: "localhost"
    command: ["sh", "-c", "echo starting"]
```

`localhost` **trong container** chỉ container đó. Nếu cơ sở dữ liệu chạy ở service `database` trên cùng network Compose, ứng dụng cần kết nối `database` tại **container port**, không dùng `localhost` hay host port chỉ dành cho máy ngoài container. Cấu hình YAML và schema đều có thể hợp lệ, nhưng tham số vận hành sai.

### Bảng tra nhanh

| Triệu chứng | Tầng nghi ngờ | Việc làm tiếp theo |
|---|---|---|
| `yaml: line N: did not find expected key`, `found character that cannot start any token` | YAML | Kiểm tra indent, tab, `:`, `#`, quote; xem dòng trước lỗi |
| `services.web.ports must be a list` hoặc validation tương tự | Compose schema | Kiểm tra kiểu mapping/list và vị trí trường |
| `The "VAR" variable is not set`, port trở thành chuỗi rỗng | Compose interpolation | Xem `${VAR}`, nguồn `.env`/shell, đặt mặc định hoặc yêu cầu biến |
| `port is already allocated` | Runtime/host | Cổng host trùng, kiểm tra `docker ps` và port lắng nghe |
| Container chạy nhưng app đọc giá trị biến sai | Runtime/application | Kiểm tra string sau nội suy, env của container và cách shell thực thi command |
| `network not found` hoặc `undefined volume` | Compose model | Kiểm tra tên khai báo ở cấp root, danh sách reference trong service |

## 9. Quy trình review khi sửa `compose.yaml`

1. **Xem mức thụt dòng:** Các trường cùng cấp phải thẳng hàng; `services`, `networks`, `volumes` cấp root; các thuộc tính thuộc service phải nằm dưới tên service.
2. **Xem kiểu dữ liệu:** Trường cần list phải là list; trường cần mapping phải là mapping. Nháy các **chuỗi** có `: `, `#`, dấu đầu dễ bị hiểu sai và giá trị giống boolean/số nhưng cần giữ nguyên.
3. **Xem ý nghĩa ký tự đặc biệt:** `${VAR}` được Compose nội suy; `$$` dành cho giá trị `$` literal; `'...'` và `"..."` xử lý backslash khác nhau; `&`/`*` là anchor/alias.
4. **Xem giá trị thực sau nội suy:** `docker compose config --quiet`, `docker compose config`; tránh làm lộ secret.
5. **Chạy thử có kiểm soát:** `docker compose up -d`, `docker compose ps`, `docker compose logs`, healthcheck và kết nối giữa service, rồi cleanup đúng tài nguyên.

### Tự kiểm tra

1. Tại sao đặt `ports` ngang hàng với `web` dưới `services` lại làm ý nghĩa file thay đổi?
2. Trong `environment`, khi nào nên viết `DEBUG: "false"` thay vì `DEBUG: false`?
3. `NOTE: release #2` có thể đưa vào container giá trị gì nếu không đặt trong nháy? Vì sao?
4. Khác biệt giữa `'C:\new'` và `"C:\new"` theo quy tắc YAML là gì?
5. Tại sao muốn shell trong container xử lý `$HOME` lại thường viết `$$HOME` trong `compose.yaml`?
6. Một file vượt qua `docker compose config` đã chắc chắn truy cập được database và hoạt động đúng hay chưa?

## Tài liệu tham khảo

- [Docker Compose — Compose file reference](https://docs.docker.com/reference/compose-file/)
- [Compose file — Services](https://docs.docker.com/reference/compose-file/services/)
- [Compose file — Networks](https://docs.docker.com/reference/compose-file/networks/)
- [Compose file — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Interpolation specification](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [YAML Specification](https://yaml.org/spec/)

**Điểm cần nhớ:** Khoảng trắng định hình **cây YAML**; dấu nháy kiểm soát **kiểu và nội dung scalar**; ký tự đặc biệt có thể được **YAML, Compose hoặc shell** xử lý ở các thời điểm khác nhau. Luôn quan sát mô hình sau `docker compose config` trước khi đánh giá lỗi container ở runtime.
