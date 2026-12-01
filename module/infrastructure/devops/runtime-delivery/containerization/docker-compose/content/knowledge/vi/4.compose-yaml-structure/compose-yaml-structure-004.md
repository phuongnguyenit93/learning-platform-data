# Sử dụng chuỗi, số, boolean, list và mapping đúng kiểu YAML

Trong chương **Cấu trúc Compose YAML**, kỹ năng đầu tiên là nhận diện đúng **kiểu dữ liệu** của mỗi giá trị. Với Docker Compose, một tệp `compose.yaml` có thể trông rất hợp lý về mặt chữ nhưng vẫn làm Compose hiểu sai dữ liệu: cổng bị coi là số, biến môi trường nhận boolean thay cho chuỗi, một danh sách bị viết thành mapping, hoặc các service nằm sai cấp thụt lề.

Bài này tập trung vào năm nhóm kiểu dữ liệu thường dùng: **chuỗi (string), số (number), boolean, danh sách (list/sequence) và đối tượng ánh xạ (mapping)**. Ta sẽ kết hợp kiến thức cú pháp YAML với **schema của Compose**: YAML quyết định cấu trúc và kiểu giá trị ban đầu, còn Compose quyết định trường nào hợp lệ và mong đợi kiểu gì. Đó là nền tảng để khai báo và vận hành ứng dụng nhiều container, dùng network, volume, biến môi trường, healthcheck và secrets một cách tái tạo được.

## 1. Đọc YAML như một cây dữ liệu

YAML là định dạng biểu diễn dữ liệu có cấu trúc. Thụt lề tạo quan hệ cha–con, dấu `:` phân tách **key–value** trong mapping, còn dấu `-` ở đầu dòng biểu diễn một phần tử của list.

~~~yaml
services:                       # mapping gốc
  web:                          # mapping con: tên service
    image: nginx:alpine         # string
    init: true                  # boolean
    ports:                      # list
      - "8080:80"               # string trong list
    labels:                     # mapping
      "app.example.tier": "web"  # string -> string

volumes:                        # mapping gốc khác
  data: {}                      # mapping rỗng
~~~

Có thể hình dung cây cấu trúc:

~~~mermaid
flowchart TD
    R["Tài liệu YAML (mapping gốc)"]
    R --> S["services (mapping)"]
    R --> V["volumes (mapping)"]
    S --> W["web (mapping)"]
    W --> I["image: string"]
    W --> B["init: boolean"]
    W --> P["ports: list"]
    W --> L["labels: mapping"]
    P --> X["'8080:80' (string)"]
    L --> Y["app.example.tier: web"]
    V --> D["data: mapping rỗng"]
~~~

**Quy tắc nền tảng:**

1. Dùng **dấu cách** để thụt lề, không dùng Tab. Thực hành phổ biến là **2 dấu cách mỗi cấp**.
2. Các mục cùng cấp nằm cùng cột. Sai một cấp có thể biến một thuộc tính service thành thuộc tính của trường khác hoặc dẫn tới lỗi parser.
3. Trong mapping, mỗi key có dấu `:` và thông thường có một dấu cách sau dấu hai chấm: `image: nginx:alpine`.
4. Trong list dạng khối, mỗi phần tử bắt đầu bằng `- ` cùng cột. List có thứ tự; mapping được dùng để tra cứu theo key.
5. YAML **phân biệt chữ hoa/chữ thường** ở key. Compose yêu cầu tên trường đúng chuẩn, ví dụ `services` thay vì `Services`.
6. Chú thích mở đầu bằng `#` sau khoảng trắng hoặc ở đầu dòng; nếu muốn ký tự `#` là một phần của giá trị và không nhầm với chú thích, hãy đặt chuỗi trong dấu nháy.

### Những kiểu giá trị cơ bản

| Cách viết | Kiểu dữ liệu YAML thường nhận | Khi nào phù hợp trong Compose? |
| --- | --- | --- |
| `image: nginx:alpine` | String | Tên image. |
| `image: "nginx:alpine"` | String | Cũng hợp lệ; nháy giúp tránh nhập nhằng. |
| `retries: 5` | Integer | Số lần kiểm tra healthcheck thất bại trước khi unhealthy. |
| `cpus: 0.5` | Number | Ví dụ trường tài nguyên nhận giá trị số theo Compose schema. |
| `init: true` | Boolean | Bật cơ chế init trong container. |
| `read_only: false` | Boolean | Ví dụ một tùy chọn bật/tắt của service. |
| `ports: ["8080:80"]` | List chứa string | Danh sách ánh xạ cổng theo cú pháp rút gọn. |
| `environment: {MODE: "dev"}` | Mapping | Các cặp tên biến môi trường – giá trị. |
| `internal: {}` | Mapping rỗng | Một khai báo network có cấu hình mặc định. |
| `SOME_VAR: null` | Null | Không phải chuỗi `"null"`; trong `environment` có ý nghĩa riêng. |

Một YAML hợp cú pháp **chưa chắc là Compose hợp lệ**. Ví dụ `init: "true"` được YAML hiểu là string, trong khi trường `init` của Compose có kiểu boolean. Hãy để kiểu dữ liệu theo đúng yêu cầu của từng trường.

## 2. String: nhận diện và dùng dấu nháy đúng chỗ

**String** là văn bản. YAML hỗ trợ ba cách phổ biến để ghi chuỗi một dòng:

~~~yaml
image: nginx:alpine             # string không nháy
image_tag: "nginx:alpine"       # string dùng nháy kép
deployment_note: 'Môi trường dev' # string dùng nháy đơn
~~~

Ba giá trị trên đều là string. Với Compose, không tự thêm trường `image_tag` hay `deployment_note` ở cấp service nếu schema không hỗ trợ; đoạn trên chỉ minh họa cú pháp YAML scalar.

Các tình huống **nên đặt trong dấu nháy**:

- **Cổng dạng rút gọn:** `"8080:80"` hoặc `"127.0.0.1:8080:80"`. Dấu hai chấm trong port mapping và khác biệt giữa các bản xử lý YAML là lý do Compose khuyến nghị quote cả chuỗi.
- **Số dùng làm văn bản:** `"00123"` (mã định danh cần giữ số 0 đầu), `"5432"` khi đưa vào `environment`.
- **Giá trị trông như boolean/null:** `"true"`, `"false"`, `"null"` nếu muốn truyền chữ, không muốn YAML tự suy kiểu.
- **Chuỗi có dấu hai chấm kèm khoảng trắng hoặc `#`:** `"message: hello #1"`.
- **Ký tự đặc biệt ở đầu chuỗi:** `[`, `{`, `*`, `&`, `!`, `#`, `@` và một số ký tự điều khiển khác có vai trò trong YAML.

Ví dụ nhỏ:

~~~yaml
environment:
  APP_LABEL: "compose: integration #2"
  ENABLE_CACHE: "false"
  RETRY_LIMIT: "03"
~~~

Ở đây cả ba giá trị là **string truyền vào container**. Dù `ENABLE_CACHE` trông giống boolean và `RETRY_LIMIT` trông giống số, chúng vẫn là chuỗi theo cách tiến trình nhận biến môi trường; ứng dụng cần tự parse chúng theo quy ước của mình.

### Nháy đơn, nháy kép và ký tự đặc biệt

- Nháy kép (`"..."`) cho phép escape trong YAML, ví dụ `"\n"` biểu diễn ký tự xuống dòng.
- Nháy đơn (`'...'`) coi phần lớn ký tự là nguyên văn; muốn có dấu nháy đơn bên trong phải viết hai dấu liên tiếp, ví dụ `'It''s ready'`.
- Không nháy thì YAML có thể tự suy kiểu; chuỗi có dấu `: ` hoặc ` #` còn có thể bị hiểu sai cấu trúc/chú thích.

Ví dụ dấu nháy có ý nghĩa:

~~~yaml
labels:
  "app.example.message": "Service: ready #1"
  "app.example.flag": "true"
~~~

**Với nội suy biến Compose:** cặp `${NAME}` là cú pháp của Compose, không phải cú pháp loại dữ liệu YAML. Compose nội suy các giá trị YAML không nháy hoặc nháy kép; nháy đơn mang ý nghĩa chuỗi literal đối với nội suy. Khi mong muốn nội suy để chọn cổng host, dùng:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

Nếu `WEB_PORT` chưa có hoặc rỗng, giá trị mặc định sau `:-` được dùng. Có thể đặt `WEB_PORT=8081` trong file `.env` cùng thư mục project hoặc truyền qua môi trường thực thi. Nhớ rằng `.env` phục vụ **nội suy Compose**, không tự đưa mọi biến vào container.

Muốn gửi dấu `$` cho shell *bên trong container* thay vì để Compose nội suy từ host, viết `$$` trong chuỗi. Đặc biệt hữu ích cho healthcheck:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "echo \"$$HOME\""]
~~~

Đoạn này minh họa escape ký hiệu; với healthcheck thực tế cần một phép thử phản ánh tình trạng ứng dụng, không chỉ in biến môi trường.

### Chuỗi nhiều dòng: `|` và `>`

YAML có **block scalar** dùng cho thông điệp dài hoặc lệnh:

~~~yaml
labels:
  "app.example.description": |-
    Stack phục vụ phát triển.
    Mật khẩu được đọc từ file secret.
  "app.example.summary": >-
    Stack phục vụ
    kiểm thử tích hợp.
~~~

`|-` giữ nguyên dấu xuống dòng **giữa các dòng** nhưng bỏ dấu xuống dòng cuối; `>-` gộp phần lớn xuống dòng thành khoảng trắng và cũng bỏ dấu xuống dòng cuối. Hai giá trị đều là string, nhưng **nội dung không giống nhau**. Đối với chuỗi lệnh dài, thận trọng với việc YAML gộp dòng và cách Compose xử lý `command`; nếu có nhiều đối số, list dạng exec thường dễ quan sát hơn.

## 3. Number: viết số ở trường thực sự cần số

Trong YAML, `5` là integer và `0.5` là số thập phân. Nhưng ký tự chữ số **không luôn đồng nghĩa trường Compose cần number**:

~~~yaml
healthcheck:
  retries: 5          # integer
  interval: 5s        # string thời lượng
  timeout: "3s"       # vẫn là string thời lượng

ports:
  - "8080:80"         # string cú pháp cổng rút gọn
~~~

Phân biệt:

| Thuộc tính Compose | Kiểu mong đợi | Đúng | Dễ sai |
| --- | --- | --- | --- |
| `healthcheck.retries` | Integer | `retries: 5` | `retries: "five"` |
| `healthcheck.interval` | Duration string | `interval: 5s` | `interval: 5` |
| `ports` dạng rút gọn | List string | `- "8080:80"` | `- 8080:80` không nháy |
| `ports` dạng đầy đủ, `target` | Integer | `target: 80` | `target: "eighty"` |
| `ports` dạng đầy đủ, `published` | String | `published: "8080"` | `published: true` |
| `environment.APP_PORT` | String truyền cho tiến trình | `APP_PORT: "5432"` | Dựa vào việc parser nhận `5432` là integer |

Hai cách viết **một publish port** tương đương về ý định, nhưng cấu trúc khác nhau:

~~~yaml
# Dạng ngắn: list các string
ports:
  - "127.0.0.1:8080:80"
~~~

~~~yaml
# Dạng dài: list các mapping
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
~~~

Ở dạng dài, `target` là cổng bên trong container (integer), `published` là cổng ở host (giá trị string theo Compose specification), `host_ip` là string và `protocol` cũng là string. Không thể dùng một quy tắc “mọi số cổng đều là integer”; **vị trí trường** quyết định kiểu cần dùng.

Một số trường số khác có thể gặp là `deploy.replicas` (số lượng bản sao nguyên) và `cpus` (giới hạn CPU dạng số). Cần xem schema/hành vi triển khai thực tế của trường đó; YAML không tự biết giới hạn tài nguyên của Docker Engine.

### Đừng dùng số JSON giả làm chuỗi có ý nghĩa đặc biệt

Giả sử ứng dụng đòi mã `0007`, chuỗi đó không thể giữ đúng nếu ghi `0007` và để parser tự suy kiểu. Hãy ghi:

~~~yaml
environment:
  CUSTOMER_CODE: "0007"
  MAX_RETRIES: "5"
~~~

Ứng dụng tự đọc `MAX_RETRIES` dưới dạng chuỗi `"5"` rồi chuyển thành integer nếu cần. YAML không phải nơi quyết định logic parse biến môi trường của ứng dụng.

## 4. Boolean: `true`/`false` khác `"true"`/`"false"`

Boolean là giá trị logic. Viết dạng chữ thường, **không nháy**, ở trường Compose mong đợi boolean:

~~~yaml
services:
  worker:
    image: busybox:1.36
    init: true
    tty: false
    command: ["sh", "-c", "echo 'Worker started'; sleep 3600"]
~~~

`init: true` và `tty: false` ở ví dụ trên là boolean. Trong khi đó:

~~~yaml
environment:
  ENABLE_CACHE: "true"
  FEATURE_X: "false"
~~~

`ENABLE_CACHE` và `FEATURE_X` là chuỗi được truyền vào môi trường container. Một lỗi thường gặp là viết `environment: {ENABLE_CACHE: true}` rồi kỳ vọng mọi công cụ/phiên bản Compose chấp nhận và truyền chính xác chuỗi `"true"`. Compose khuyến nghị **quote các boolean trong mapping environment** để tránh YAML parser chuyển chúng sang kiểu logic; biến môi trường bản chất là văn bản.

Một số scalar như `yes`, `no`, `on` hoặc `off` có thể được phân loại khác nhau tùy bộ phân tích YAML và phiên bản quy tắc YAML. Trong Compose, khi muốn boolean hãy dùng rõ `true`/`false`; khi muốn string hãy dùng nháy: `"yes"`, `"on"`. Không dựa vào hành vi suy kiểu của từ viết tắt.

### `null`, rỗng và chuỗi rỗng khác nhau

~~~yaml
environment:
  EXPLICIT_EMPTY: ""
  VALUE_AS_TEXT: "null"
  RESOLVE_FROM_HOST:
~~~

- `EXPLICIT_EMPTY: ""` đặt biến môi trường thành **chuỗi rỗng**.
- `VALUE_AS_TEXT: "null"` đặt biến thành bốn ký tự `null`.
- `RESOLVE_FROM_HOST:` là giá trị `null` trong YAML, và Compose có thể tìm biến cùng tên từ môi trường bên ngoài; nếu không tìm được giá trị, biến đó không được đặt trong container.

Điểm này quan trọng khi chuyển cấu hình giữa máy lập trình viên và CI: giá trị null không tương đương mật khẩu rỗng hay chuỗi `"null"`. Với biến bắt buộc, có thể dùng dạng nội suy Compose `${REQUIRED_VAR:?Phai cung cap REQUIRED_VAR}` để báo lỗi sớm khi giá trị thiếu/rỗng; không ghi trực tiếp secret vào file Compose.

## 5. List: khai báo nhiều phần tử cùng loại

List (sequence) dùng dấu `-`. Compose sử dụng list rất nhiều: port mappings, volume mounts, tên network, secret, healthcheck ở dạng exec, hoặc các service phụ thuộc ở dạng ngắn.

~~~yaml
services:
  api:
    image: busybox:1.36
    command:
      - "sh"
      - "-c"
      - "echo ready && sleep 3600"
    networks:
      - backend
    secrets:
      - db_password
~~~

Trong ví dụ, `command` là **list string**; `networks` và `secrets` cũng là list nhưng mang ý nghĩa riêng theo schema Compose. Những list này chỉ hợp lệ khi các network/secret tương ứng được định nghĩa hoặc sử dụng đúng phạm vi trong phần cấu hình đầy đủ.

YAML cũng hỗ trợ list dạng một dòng:

~~~yaml
command: ["sh", "-c", "echo ready && sleep 3600"]
~~~

Đó là cùng **kiểu cấu trúc YAML** với list nhiều dòng ở trên. Dạng khối thuận tiện khi danh sách dài; dạng một dòng gọn khi chỉ có vài phần tử.

### List các mapping

Một list không nhất thiết chỉ chứa chuỗi. `ports` dạng dài là **list mà mỗi phần tử là mapping**:

~~~yaml
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
  - target: 443
    published: "8443"
    host_ip: "127.0.0.1"
    protocol: tcp
~~~

Hai dấu `-` bắt đầu **hai đối tượng mapping**. Các dòng `published`, `host_ip` và `protocol` thụt lề để thuộc đúng phần tử đang xét. Nếu vô tình đặt `published` ngang cột với `ports`, tài liệu có thể bị parser từ chối hoặc Compose báo trường không hợp lệ.

### Lúc nào thứ tự list có ý nghĩa?

List biểu diễn chuỗi có thứ tự trong YAML, nhưng **ý nghĩa thứ tự cụ thể do trường Compose quyết định**. Chẳng hạn, thứ tự phần tử `command` trong dạng exec là thứ tự đối số của tiến trình, rất quan trọng. Với `networks`, thứ tự trong danh sách không bảo đảm một trình tự khởi động; muốn quản lý phụ thuộc giữa service phải dùng `depends_on` và điều kiện phù hợp.

## 6. Mapping: mô tả đối tượng và thuộc tính

Mapping là tập các cặp **key: value**. Các thành phần lõi của Compose, như `services`, `volumes`, `networks` và `secrets` đều là mapping ở cấp gốc.

~~~yaml
services:
  web:
    image: nginx:alpine
  cache:
    image: redis:7-alpine

networks:
  internal: {}

volumes:
  cache_data: {}
~~~

Ở đây:

- `services` là mapping gồm hai key `web` và `cache`; mỗi key ánh xạ tới một mapping mô tả service.
- `networks` là mapping với key `internal`; `{}` nghĩa là mapping rỗng, dùng cấu hình mặc định được Compose hỗ trợ.
- `volumes` là mapping với key `cache_data`; cách viết `cache_data: {}` giúp nhìn rõ ý định khai báo một volume.

Một key thường chỉ nên xuất hiện **một lần trong cùng mapping**. Ví dụ sau không nên dùng:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    ports:
      - "8081:80"
~~~

Key `ports` bị lặp. Tùy parser, cấu hình này bị báo lỗi hoặc một giá trị che mất giá trị còn lại. Gộp các phần tử vào **một** list `ports`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
      - "8081:80"
~~~

### Cùng ý nghĩa, hai cấu trúc thay thế: `environment`

Compose cho phép `environment` ở **dạng mapping** hoặc **dạng list**:

~~~yaml
# Mapping: key là tên biến, value là chuỗi
environment:
  APP_ENV: "development"
  RETRY_COUNT: "3"
~~~

~~~yaml
# List: mỗi phần tử có dạng KEY=VALUE
environment:
  - "APP_ENV=development"
  - "RETRY_COUNT=3"
~~~

Hai cách đều có thể truyền các biến trên vào container. Khi cấu hình có nhiều biến và cần dễ rà soát khác biệt trong Git, mapping thường dễ đọc hơn. **Không dùng đồng thời hai dạng cho cùng một trường**. Trong dạng list, dấu `=` phân tách tên và giá trị; phần tử nên được quote khi chứa các ký tự có thể gây nhập nhằng YAML.

### `depends_on`: list ngắn và mapping chi tiết

~~~yaml
# Dạng ngắn: danh sách tên service
depends_on:
  - db
~~~

~~~yaml
# Dạng dài: mapping tên service -> điều kiện
depends_on:
  db:
    condition: service_healthy
~~~

Dạng ngắn tạo quan hệ thứ tự tạo/khởi động nhưng không tự đợi database khỏe mạnh. Dạng dài với `condition: service_healthy` yêu cầu service `db` có healthcheck và đợi điều kiện đó khi khởi động service phụ thuộc. **Hai dạng có hình thức YAML và ngữ nghĩa Compose khác nhau**; đừng thay list bằng mapping khi chưa hiểu tác dụng của điều kiện.

## 7. Ví dụ Compose đầy đủ: năm kiểu dữ liệu phối hợp

Ví dụ này tạo **PostgreSQL** và giao diện web **Adminer**: DB có named volume giữ dữ liệu, mật khẩu lấy từ secret file, healthcheck trả trạng thái sẵn sàng, Adminer đợi DB healthy và publish cổng loopback. Chủ đề chính là nhận biết **kiểu giá trị trong một file thực sự chạy được**.

Cấu trúc thư mục:

~~~text
yaml-types-lab/
├── compose.yaml
└── secrets/
    └── db_password.txt
~~~

Tạo `secrets/db_password.txt` với một mật khẩu mạnh, chỉ dùng cho lab, nằm trên một dòng. Không commit file này vào Git; bỏ qua thư mục `secrets/` trong `.gitignore` và quản lý quyền đọc phù hợp.

Nội dung `compose.yaml`:

~~~yaml
name: yaml-types-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "demo"
      POSTGRES_DB: "demo_db"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  adminer:
    image: adminer:4
    init: true
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: "db"
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: "./secrets/db_password.txt"
~~~

### Giải mã cấu trúc và kiểu của tệp

| Biểu thức trong ví dụ | Kiểu YAML | Vai trò Compose |
| --- | --- | --- |
| `name: yaml-types-lab` | String | Tên project, giúp nhóm tài nguyên. |
| `services`, `db`, `adminer` | Mapping lồng nhau | Tên service và cấu hình của từng service. |
| `image: postgres:16-alpine` | String | Tên/tag image. |
| `POSTGRES_USER: "demo"` | Mapping có value string | Biến môi trường được truyền vào DB. |
| `secrets: - db_password` | List string | Service DB được cấp secret đã khai báo. |
| `volumes: - db_data:/...` | List string | Mount named volume vào đường dẫn dữ liệu DB. |
| `networks: - backend` | List string | Service tham gia network của project. |
| `healthcheck.test: ["CMD-SHELL", "..."]` | List string | Bộ kiểm tra sức khỏe, chạy shell command. |
| `healthcheck.retries: 6` | Integer | Số lần thử thất bại theo quy tắc healthcheck. |
| `interval: 5s` | String thời lượng | Chu kỳ kiểm tra. |
| `init: true` | Boolean | Bật tiến trình init trong container Adminer. |
| `depends_on.db.condition` | Mapping lồng nhau + string | Đợi DB healthy trước khi khởi động Adminer. |
| `ports: - "127.0.0.1:...:8080"` | List string | Xuất bản cổng Adminer ra loopback trên host. |
| `backend: {}`, `db_data: {}` | Mapping rỗng | Tạo network và named volume với cấu hình mặc định. |
| `secrets.db_password.file` | String | Đường dẫn file secret trên host. |

Với định nghĩa trên, Adminer và DB ở cùng network `backend`. Adminer dùng hostname `db` để đến cổng nội bộ `5432` của PostgreSQL; không cần công bố cổng DB ra host. DB lưu dữ liệu trong named volume, nên tạo lại container không đồng nghĩa xóa dữ liệu. Healthcheck kiểm tra PostgreSQL có nhận kết nối; nó chưa bảo đảm schema hoặc logic nghiệp vụ đã sẵn sàng.

**Lưu ý về biến và dữ liệu:** `${ADMINER_PORT:-8080}` được Compose nội suy từ biến ngoài hoặc dùng giá trị mặc định. `$$POSTGRES_USER` trong chuỗi healthcheck trì hoãn dấu `$` để shell trong container xử lý. Các biến `POSTGRES_USER`, `POSTGRES_DB` và mật khẩu khởi tạo của image PostgreSQL chủ yếu có tác dụng khi thư mục dữ liệu còn trống; đổi chúng sau khi volume đã được khởi tạo không tự đổi tài khoản/database cũ.

### Chạy và quan sát cấu hình

Trong thư mục `yaml-types-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --wait
docker compose ps
~~~

- `docker compose config -q` kiểm tra tính hợp lệ mà không in toàn bộ cấu hình ra stdout.
- `docker compose config` hiển thị mô hình sau nội suy và chuẩn hóa, giúp xem cấu trúc cuối cùng. Nó không phải test kết nối DB hay kiểm thử nghiệp vụ.
- `docker compose up -d --wait` tạo/khởi động stack và đợi running/healthy theo khả năng healthcheck. Nếu bản Compose thiếu `--wait`, dùng `up -d` rồi theo dõi qua `ps` và `logs`.
- Trên máy chạy Docker, truy cập **http://localhost:8080** nếu chưa chỉnh `ADMINER_PORT`. Trong Adminer, chọn PostgreSQL, server `db`, user `demo`, database `demo_db` và mật khẩu từ file secret.

Nếu cấu hình thêm secret trực tiếp dưới `environment`, lệnh `config` có thể hiển thị giá trị đó trong đầu ra. Không chia sẻ đầu ra chứa thông tin nhạy cảm. Với secret file ở ví dụ, Compose giữ đường dẫn nguồn trong cấu hình thay vì nhúng nội dung file vào YAML.

Có thể đối chiếu kiểu dữ liệu sau khi Compose chuẩn hóa bằng:

~~~bash
docker compose config --format json
~~~

Đầu ra JSON hữu ích để phân biệt `"true"` (chuỗi) với `true` (boolean), `6` (số) và `["..."]` (list); tuy nhiên Compose có thể chuẩn hóa một số trường từ dạng ngắn sang dạng dài, nên **hình thức đầu ra không nhất thiết trùng cú pháp đầu vào**. Hãy xác nhận giá trị có đúng ý định/schema, thay vì yêu cầu giữ nguyên từng dấu nháy.

Khi muốn dọn lab mà giữ dữ liệu:

~~~bash
docker compose down
~~~

Lệnh này mặc định xóa container và network project nhưng giữ named volume. Chỉ dùng `docker compose down --volumes` khi chủ ý xóa cả dữ liệu thực hành và đã xác nhận không cần giữ.

## 8. Sáu lỗi thường gặp khi khai báo kiểu YAML

### Lỗi 1: thụt lề khiến `ports` nằm sai cấp

~~~yaml
# Sai: ports là sibling của web, không thuộc web
services:
  web:
    image: nginx:alpine
  ports:
    - "8080:80"
~~~

Nếu bị hiểu như tên service `ports`, Compose sẽ báo cấu hình service thiếu/không hợp lệ. Đúng là:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

### Lỗi 2: thay list bằng mapping khi trường đòi list

~~~yaml
# Sai: ports dạng rút gọn cần list
ports:
  "8080:80": true
~~~

Đúng:

~~~yaml
ports:
  - "8080:80"
~~~

Nếu muốn khai báo cổng dưới dạng mapping chi tiết, mapping phải là **phần tử của list**, như phần `ports` dạng dài ở mục 3.

### Lỗi 3: dùng boolean/number trực tiếp trong `environment`

~~~yaml
# Dễ sai về kiểu, phụ thuộc parser/validator
environment:
  FEATURE_X: false
  RETRY_COUNT: 3
~~~

Nên viết:

~~~yaml
environment:
  FEATURE_X: "false"
  RETRY_COUNT: "3"
~~~

Khi truyền biến môi trường cho tiến trình, các giá trị mang ý nghĩa văn bản. Quote giúp tránh sự khác biệt do YAML tự ép kiểu. Trường Compose `init` thì ngược lại: `init: true` là boolean đúng chỗ, không cần quote.

### Lỗi 4: ghi thời lượng và số lần thử sai kiểu

~~~yaml
# Sai ý nghĩa kiểu trong healthcheck
healthcheck:
  retries: "three"
  interval: 5
~~~

Đúng:

~~~yaml
healthcheck:
  test: ["CMD", "true"]
  retries: 3
  interval: 5s
~~~

Trong ví dụ sửa lỗi, `test: ["CMD", "true"]` chỉ minh họa kiểu list; nó luôn trả thành công và **không phải healthcheck ứng dụng thực tế**. Khi triển khai, thay bằng phép thử sức khỏe có ý nghĩa.

### Lỗi 5: nhầm chuỗi có dấu `:` hoặc `#` với cú pháp YAML

~~~yaml
# Dễ bị hiểu sai; dấu hai chấm đi kèm khoảng trắng
environment:
  MESSAGE: Service: ready
~~~

Sửa bằng dấu nháy:

~~~yaml
environment:
  MESSAGE: "Service: ready #1"
~~~

### Lỗi 6: lặp key vì tưởng mapping có thể chứa nhiều giá trị cùng tên

~~~yaml
# Sai: ports bị lặp trong cùng mapping
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    ports:
      - "8081:80"
~~~

Sửa bằng cách gom nhiều phần tử vào **một** list:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
      - "8081:80"
~~~

Tùy phiên bản parser, key lặp có thể tạo lỗi hoặc giá trị sau đè giá trị trước. Không dựa vào một trong hai hành vi đó để viết Compose.

## 9. Quy trình kiểm tra kiểu YAML trước khi vận hành

Khi review một thay đổi `compose.yaml`, thực hiện theo trình tự:

1. **Xác nhận cấu trúc:** các trường cấp gốc như `services`, `networks`, `volumes`, `secrets` nằm cùng mức; thuộc tính service nằm dưới đúng tên service; thụt lề dùng khoảng trắng.
2. **Xác nhận kiểu:** `ports` dạng ngắn là list các string; `healthcheck.retries` là integer; `init` là boolean; `environment`/`labels` dạng mapping có giá trị string; các trường cấu hình lồng nhau là mapping.
3. **Xác nhận chuỗi dễ bị suy kiểu:** quote port mappings, giá trị env dạng số/boolean, mã có số 0 đầu, thông điệp chứa `: ` hoặc ` #`.
4. **Xác nhận nội suy:** kiểm tra biến `${NAME}`, giá trị mặc định và chỗ cần escape `$$` cho shell trong container. Đừng nhầm nội suy Compose với biến môi trường đã được truyền cho ứng dụng.
5. **Kiểm tra bằng CLI:** chạy `docker compose config -q` để bắt lỗi, sau đó `docker compose config` để đọc cấu hình đã nội suy; chỉ chạy `up` khi mô hình hợp ý định.
6. **Quan sát runtime:** sau `up -d`, dùng `docker compose ps` và `docker compose logs`. Một YAML hợp lệ không chứng minh image khởi động thành công hoặc ứng dụng kết nối được phụ thuộc.

| Nếu thấy | Hãy hỏi |
| --- | --- |
| `mapping values are not allowed` hoặc lỗi parsing | Có giá trị `: ` chưa được quote hay thụt lề sai không? |
| Báo kiểu `boolean`/`number` không hợp lệ | Trường hiện tại mong đợi string hay boolean/number theo Compose schema? |
| Báo trường không được phép (`additional property`) | Có khóa bị đặt sai cấp hoặc gõ sai tên không? |
| `ports` hiển thị sai trong `config` | Đã quote chuỗi cổng, nội suy đúng biến, dùng đúng short/long syntax chưa? |
| Ứng dụng đọc `"false"` thành bật tính năng | Ứng dụng đang parse chuỗi env thế nào? YAML chỉ đảm bảo giá trị đầu vào, không quyết định logic ứng dụng. |
| Tệp đúng cú pháp nhưng service lỗi khởi động | Kiểm tra image, secret, volume, log và healthcheck; đây là lỗi runtime, ngoài phạm vi cú pháp YAML. |

## 10. Bài tập thực hành

**Bài 1 – Phân loại kiểu:** Với từng trường dưới đây, cho biết kiểu YAML và kiểu Compose mong đợi: `init: true`, `retries: 5`, `interval: 5s`, `ports: ["8080:80"]`, `networks: ["backend"]`, `environment: {MODE: "prod"}` và `backend: {}`. Giải thích vì sao `"5"` và `5` khác nhau.

**Bài 2 – Sửa cấu hình lỗi:** Biến cấu hình sau thành `compose.yaml` hợp lệ, giữ ý định publish cổng `8080` và truyền `ENABLE_LOGGING` là chuỗi `"false"`:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      ENABLE_LOGGING: false
    ports:
      "8080:80": true
~~~

Gợi ý: sửa giá trị env và đổi `ports` thành list string. Dùng `docker compose config -q` để kiểm tra.

**Bài 3 – Chuyển dạng:** Viết lại hai cấu trúc sau mà không đổi ý định: `environment` từ mapping sang list `KEY=VALUE`; `ports` từ dạng ngắn `- "127.0.0.1:8080:80"` sang dạng dài có `target`, `published`, `host_ip` và `protocol`. Chỉ ra kiểu chính xác của từng giá trị.

**Bài 4 – Nội suy:** Đặt `ADMINER_PORT=8081` trong `.env` cạnh tệp Compose mẫu ở mục 7. Chạy `docker compose config` và quan sát cổng host đã đổi. Giải thích sự khác nhau giữa `${ADMINER_PORT:-8080}` và `$$POSTGRES_USER` trong healthcheck.

**Bài 5 – Kiểu đúng nhưng hệ thống vẫn lỗi:** Giả sử `docker compose config -q` trả thành công nhưng DB không healthy. Nêu ít nhất ba việc cần kiểm tra ở runtime (ví dụ log, đường dẫn secret, volume, kết quả `pg_isready`) và giải thích vì sao validator YAML không thể thay thế kiểm thử kết nối.

**Tự đánh giá:** Bạn hoàn thành bài khi có thể xác định đúng string/number/boolean/list/mapping trong Compose; phân biệt trường nào cần number với trường nào cần chuỗi chứa chữ số; viết đúng list và mapping ở hai dạng Compose hỗ trợ; xử lý nội suy và dấu nháy; kiểm tra cấu hình bằng `docker compose config` trước khi chạy stack.

## Ghi nhớ

YAML cung cấp **cấu trúc và kiểu dữ liệu**, còn Docker Compose định nghĩa **ý nghĩa của từng trường**. Một port mapping rút gọn là string trong list; `healthcheck.retries` là integer; `init` là boolean; `environment` nên dùng giá trị string; `services`, `networks`, `volumes` và `secrets` là mapping, còn một mapping có thể nằm bên trong list như `ports` dạng dài. Dùng dấu nháy cho những giá trị có thể bị suy kiểu, thụt lề nhất quán, rồi đối chiếu bằng `docker compose config`. Đây là nền tảng để xây dựng stack nhiều container có thể tái chạy và giảm lỗi cấu hình khi phát triển hoặc kiểm thử tích hợp.
