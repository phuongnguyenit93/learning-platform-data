# Phân biệt thư mục làm việc, project directory và vị trí tệp Compose

Khi chạy Docker Compose, ba đường dẫn có thể **trùng nhau nhưng không bắt buộc trùng nhau**: **thư mục làm việc hiện tại** của terminal, **project directory** mà Compose sử dụng và **vị trí vật lý của tệp cấu hình Compose**. Nhầm lẫn các đường dẫn này là nguyên nhân phổ biến khiến Compose không tìm thấy `compose.yaml`, gắn nhầm thư mục dữ liệu, đọc nhầm `.env` hoặc tạo tài nguyên dưới tên project ngoài dự kiến.

Bài học thuộc chương **Project và định danh** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ phân biệt rõ ba khái niệm bằng đường dẫn cụ thể, hiểu vai trò của `-f` và `--project-directory`, rồi thực hành kiểm tra đường dẫn đã được Compose xử lý trước khi dựng một stack phát triển hoặc kiểm thử tích hợp.

## 1. Ba khái niệm, ba câu hỏi khác nhau

| Khái niệm | Câu hỏi cần trả lời | Cách xác định |
| --- | --- | --- |
| **Thư mục làm việc hiện tại** (*current working directory*, CWD/PWD) | “Terminal đang đứng ở đâu khi gọi lệnh?” | Lệnh `pwd` trên Linux/macOS hoặc `Get-Location` trong PowerShell; thay đổi bằng `cd` |
| **Vị trí tệp Compose** (*Compose file path*) | “Tệp YAML nào được Compose đọc và tệp ấy nằm ở đâu?” | Tệp được tự tìm hoặc được chỉ định bằng `-f` / `COMPOSE_FILE`; có thể có nhiều tệp |
| **Project directory** | “Compose dùng thư mục gốc nào làm cơ sở xử lý đường dẫn tương đối của project?” | Mặc định thường là thư mục chứa **tệp Compose đầu tiên**; có thể thay bằng `--project-directory` |

Đây là ba khái niệm độc lập về **vai trò**, dù trong trường hợp đơn giản chúng có cùng đường dẫn.

Đừng nhầm **project directory** với **tên project**. Project directory là một **đường dẫn**; tên project là một **định danh** dùng để nhóm container, network, volume và các tài nguyên khác do Compose quản lý. Tên project có thể được đặt bằng `-p`, `COMPOSE_PROJECT_NAME` hoặc `name:` trong tệp; nó không nhất thiết giống tên thư mục.

Một khái niệm dễ bị nhầm thêm là `working_dir:` **bên trong service**:

```yaml
services:
  api:
    image: example/api:1.0
    working_dir: /app
```

`working_dir: /app` ở đây là thư mục làm việc **của tiến trình trong container**. Nó không thay đổi thư mục hiện tại của terminal, vị trí `compose.yaml` hay project directory của Compose. Image trong ví dụ chỉ mang tính minh họa cấu trúc, không dùng làm bài thực hành chạy thật.

## 2. Trường hợp đơn giản: cả ba cùng một nơi

Giả sử ta có:

```text
/workspace/demo/
├── compose.yaml
└── site/
    └── index.html
```

Đứng trong `/workspace/demo` rồi chạy:

```bash
cd /workspace/demo
docker compose config
docker compose up -d
```

Trong ví dụ này:

- **Thư mục làm việc:** `/workspace/demo`.
- **Tệp Compose được tìm thấy:** `/workspace/demo/compose.yaml`.
- **Project directory mặc định:** `/workspace/demo`.

Nếu tệp Compose có mount `./site:/usr/share/nginx/html:ro`, thư mục host tương ứng là `/workspace/demo/site`.

Đây là lý do người mới thường không thấy sự khác biệt: khi luôn đứng cạnh tệp `compose.yaml`, tất cả đường dẫn trùng nhau. Nhưng chạy lệnh từ một thư mục khác sẽ làm lộ ra quy tắc Compose đang áp dụng.

### Compose tìm tệp cấu hình thế nào khi không có `-f`?

Với lệnh như `docker compose config` hoặc `docker compose up`, khi không cung cấp `-f` hay nguồn tệp Compose khác, Compose thường tìm tệp có tên mặc định (ưu tiên `compose.yaml` hoặc `compose.yml`; các tên cũ như `docker-compose.yml` cũng được hỗ trợ) từ thư mục làm việc và đi lên các thư mục cha.

Ví dụ:

```text
/workspace/
└── demo/
    ├── compose.yaml
    └── src/
        └── web/
```

Nếu terminal đang ở `/workspace/demo/src/web`, Compose có thể tìm được `/workspace/demo/compose.yaml` ở thư mục cha. Tuy nhiên, **không nên dựa vào việc tự tìm này khi viết script CI**, vì thay thư mục chạy hoặc có thêm một tệp Compose ở thư mục gần hơn có thể đổi cấu hình được chọn.

Các ví dụ lệnh tiếp theo dùng cấu trúc đường dẫn POSIX của Linux/macOS để dễ theo dõi. Trên Windows, thay bằng đường dẫn tương ứng trên ổ đĩa; quy tắc phân biệt ba khái niệm vẫn áp dụng.

## 3. Khi tệp Compose nằm trong thư mục khác

Xét cấu trúc:

```text
/lab/
└── shop/
    ├── site/
    │   └── index.html
    └── ops/
        └── compose.yaml
```

Nội dung `/lab/shop/ops/compose.yaml`:

```yaml
name: shop-demo

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

Mục tiêu của chúng ta là Nginx phục vụ nội dung của thư mục **`/lab/shop/site`**. Nhưng hãy thử phân tích điều gì xảy ra khi chạy từ `/lab` với `-f`.

### Trường hợp A: chỉ dùng `-f`

```bash
cd /lab
docker compose -f ./shop/ops/compose.yaml config
```

Ba đường dẫn lúc này:

| Thành phần | Giá trị |
| --- | --- |
| Thư mục làm việc hiện tại | `/lab` |
| Vị trí tệp Compose | `/lab/shop/ops/compose.yaml` |
| Project directory mặc định | `/lab/shop/ops` |
| Đường dẫn `./site` trong khai báo mount | **`/lab/shop/ops/site`** |

**Điểm bất ngờ:** đường dẫn `-f ./shop/ops/compose.yaml` được xác định từ nơi gọi lệnh `/lab`, nhưng `./site` **bên trong tệp Compose** không tự động được xác định từ `/lab`. Trong trường hợp thông thường, nó dựa trên project directory, tức thư mục chứa tệp Compose đầu tiên.

Nếu thư mục `/lab/shop/ops/site` không tồn tại, dạng bind mount ngắn `./site:/...` có thể khiến Docker/Compose tạo thư mục host rỗng trong một số tình huống triển khai. Khi đó Nginx không thấy `index.html` như mong muốn. Vì vậy **kiểm tra bằng `docker compose config` trước `up`** là bước rất hữu ích.

### Trường hợp B: chỉ định project directory tường minh

Vẫn đứng ở `/lab`, chạy:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config
```

Bây giờ:

| Thành phần | Giá trị |
| --- | --- |
| Thư mục làm việc hiện tại | `/lab` |
| Vị trí tệp Compose | `/lab/shop/ops/compose.yaml` |
| Project directory được chỉ định | **`/lab/shop`** |
| Đường dẫn `./site` trong khai báo mount | **`/lab/shop/site`** |

`--project-directory ./shop` đổi thư mục gốc mà Compose dùng cho đường dẫn tương đối của project trong cấu hình. Nó **không di chuyển tệp `compose.yaml`**, **không tự chạy `cd`** trong terminal và cũng **không đổi nội dung tệp**.

Sau khi xác minh mount đã trỏ đúng `/lab/shop/site` và port `8080` còn trống, có thể triển khai:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  up -d

docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  ps
```

Mở `http://localhost:8080` trên máy chạy Docker. Trang `index.html` trong `/lab/shop/site` sẽ được Nginx phục vụ qua bind mount. Nếu image chưa có sẵn, lệnh `up` có thể tải image về trước.

Để dọn đúng project, dùng **cùng các lựa chọn đường dẫn**:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  down
```

Dùng cùng tham số ở lệnh `up`, `ps`, `logs` và `down` giảm khả năng thao tác nhầm project hoặc dùng nhầm cấu hình.

> **Lưu ý cú pháp shell:** Ký tự `\` để nối dòng trong các khối Bash ở trên phù hợp với Linux/macOS; trong PowerShell nên viết lệnh trên **một dòng** hoặc dùng cú pháp nối dòng tương ứng. Các cờ Compose và ý nghĩa đường dẫn không thay đổi.

## 4. Các quy tắc đường dẫn cần nắm

Ta phải phân biệt **đường dẫn được gõ trên dòng lệnh** và **đường dẫn xuất hiện trong tệp Compose**.

| Vị trí của đường dẫn | Ví dụ | Cơ sở xử lý trong cách dùng thông thường |
| --- | --- | --- |
| Đối số `-f` trên CLI | `-f ./shop/ops/compose.yaml` | Từ **thư mục làm việc của shell** |
| Đối số `--project-directory` | `--project-directory ./shop` | Từ **thư mục làm việc của shell** |
| Bind mount tương đối trong service | `./site:/usr/share/nginx/html:ro` | Từ **project directory** của Compose |
| `build.context` | `build: ./api` | Từ **project directory** trong cấu hình thường dùng |
| `env_file` trong service | `env_file: ./config/web.env` | Từ **thư mục gốc áp dụng cho tệp Compose**, thường là project directory |
| `build.dockerfile` | `dockerfile: Dockerfile.dev` | Thông thường tính **tương đối so với build context**, không trực tiếp từ thư mục shell |
| Đường dẫn tuyệt đối | `/srv/app/site` | Dùng đúng vị trí tuyệt đối đã ghi, không phụ thuộc thư mục gốc tương đối |

Ví dụ kết hợp:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile.dev
    env_file:
      - ./config/api.env
    volumes:
      - ./uploads:/app/uploads
```

Nếu project directory là `/lab/shop`:

- Build context: `/lab/shop/api`.
- Dockerfile: `/lab/shop/api/Dockerfile.dev`.
- File môi trường của service: `/lab/shop/config/api.env`.
- Bind mount trên host: `/lab/shop/uploads`.

Tuy vậy, **đường dẫn bắt đầu bằng `./` chưa chắc luôn là đường dẫn của host**. Ví dụ `target: /app/uploads` là vị trí trong container; phần nguồn `./uploads` mới là đường dẫn host. Với named volume như `dbdata:/var/lib/postgresql/data`, `dbdata` là **tên volume**, không phải thư mục `./dbdata` trên host.

### Làm thế nào biết đường dẫn cuối cùng đã được tính đúng?

Lệnh hữu ích nhất là:

```bash
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config
```

Phần cấu hình chuẩn hóa thường thể hiện bind mount gần giống:

```yaml
services:
  web:
    volumes:
      - type: bind
        source: /lab/shop/site
        target: /usr/share/nginx/html
        read_only: true
```

Đây là **đoạn trích minh họa**; Compose có thể thêm trường khác và cách hiển thị thay đổi theo phiên bản. Điều cần đối chiếu là `source` đã trỏ đến **`/lab/shop/site`**, không phải `/lab/shop/ops/site`.

Lệnh `docker compose config --quiet` thích hợp để kiểm tra cấu trúc và một số giá trị khai báo; khi cần điều tra đường dẫn, hãy dùng **`config` không có `--quiet`** để xem kết quả chuẩn hóa.

## 5. Nhiều tệp `-f`: vị trí của tệp bổ sung chưa chắc là gốc đường dẫn

Compose hỗ trợ ghép tệp cấu hình, ví dụ một tệp nền và một tệp dành riêng cho phát triển:

```text
/lab/
└── shop/
    ├── site/
    │   └── index.html
    ├── ops/
    │   └── compose.yaml
    └── overrides/
        └── dev.yaml
```

Chạy từ `/lab`:

```bash
docker compose \
  -f ./shop/ops/compose.yaml \
  -f ./shop/overrides/dev.yaml \
  --project-directory ./shop \
  config
```

Ở đây:

1. Cả hai đường dẫn được truyền cho `-f` đều được xác định từ **CWD `/lab`**.
2. Compose đọc và ghép các khai báo theo thứ tự: tệp sau có thể bổ sung hoặc ghi đè những phần tương ứng theo quy tắc merge.
3. Với kiểu ghép nhiều tệp bằng `-f`, **đường dẫn tương đối trong các tệp** dùng chung một gốc. Mặc định đó là thư mục của **tệp `-f` đầu tiên**; khi đặt `--project-directory`, dùng gốc đã chỉ định.
4. Không tự suy đoán rằng `./site` trong `overrides/dev.yaml` luôn được tính từ `/lab/shop/overrides`.

Quy tắc này giúp hai tệp cùng tham chiếu nhất quán đến một thư mục trong project. Nó cũng lý giải vì sao thay đổi **thứ tự `-f`** có thể ảnh hưởng đến cả kết quả merge lẫn cách xử lý đường dẫn nếu không đặt project directory tường minh.

**Phạm vi:** Đây là quy tắc ghép tệp qua nhiều đối số `-f`. Những tính năng nâng cao như `include` có cơ chế ngữ cảnh đường dẫn riêng; khi sử dụng chúng cần đọc và kiểm tra theo đúng tính năng.

## 6. Thư mục `.env` dễ bị nhầm với project directory

Trong thực tế, cùng một cấu hình thường có biểu thức nội suy:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
```

Tệp `.env` có thể chứa:

```dotenv
WEB_PORT=8081
```

**Đừng mặc định `.env` luôn nằm cùng tệp Compose hoặc luôn nằm ở project directory.** Khi không dùng `--env-file`, cách Compose tìm các nguồn `.env` có liên quan đến **thư mục làm việc hiện tại (PWD)** và có thể có thêm `.env` tại **project directory** với độ ưu tiên thấp hơn, tùy cách chọn cấu hình. Biến môi trường đã có ở shell cũng tham gia quy tắc ưu tiên nội suy.

Trong ví dụ đường dẫn trước, ta có thể ở `/lab`, đọc tệp Compose tại `/lab/shop/ops/compose.yaml` và đặt project directory `/lab/shop`. Ba vị trí đã khác nhau; nếu dự đoán giá trị `WEB_PORT` chỉ dựa vào việc nhìn `.env` cạnh tệp Compose thì rất dễ sai.

### Cách làm rõ nguồn biến khi chạy script

Có thể chỉ định tệp biến tường minh:

```bash
docker compose \
  --env-file ./shop/config/dev.env \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config
```

Đường dẫn `./shop/config/dev.env` được truyền ở CLI trong ví dụ này tính từ **CWD `/lab`**. Cần tạo tệp đó với giá trị cần thiết trước khi chạy. `--env-file` là cách chủ động chọn nguồn nội suy, giúp tránh phụ thuộc vào việc bạn đang đứng ở thư mục nào. Có thể kiểm tra các giá trị nội suy Compose nhận được bằng:

```bash
docker compose \
  --env-file ./shop/config/dev.env \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config --environment
```

**Hai cơ chế khác nhau:**

| Cơ chế | Sử dụng để làm gì? | Cần chú ý |
| --- | --- | --- |
| `.env` / `--env-file` | Cung cấp giá trị để Compose nội suy biểu thức `${VAR}` trong YAML | Không mặc nhiên truyền mọi biến sang tiến trình trong container |
| `env_file:` bên trong service | Nạp một hoặc nhiều file biến môi trường cho container của **service đó** | Đường dẫn tính theo ngữ cảnh cấu hình Compose, không theo vị trí tùy ý của terminal |
| `environment:` bên trong service | Truyền biến đã được chỉ định vào môi trường container | Biến phải được phần mềm trong container sử dụng mới phát huy tác dụng |

**Bảo mật:** Tệp môi trường không phải kho lưu trữ secrets an toàn. Không đưa mật khẩu, khóa API thật vào Git; `docker compose config` và `config --environment` có thể hiển thị giá trị đã nội suy. Trong stack thực tế, cần cơ chế quản lý secrets phù hợp thay vì phụ thuộc vào cách tìm `.env`.

## 7. Project directory và tên project: liên quan nhưng không đồng nhất

Với cấu hình **không** có khóa `name:` và không chỉ định tên project tường minh, Compose thường suy tên project từ **tên thư mục project directory**. Do đó:

- Nếu project directory mặc định là `/lab/shop/ops`, tên project có thể là `ops`.
- Nếu dùng `--project-directory ./shop` từ `/lab`, tên project mặc định có thể là `shop`.

Điều này ảnh hưởng đến tên các tài nguyên Compose tự tạo, ví dụ container dạng `shop-web-1` hoặc network `shop_default`. Nó không có nghĩa thư mục tự biến thành một container hay thư mục đó phải có tệp `compose.yaml` nằm ngay tại gốc.

Thứ tự ưu tiên chọn **tên project** trong cách dùng Compose hiện đại, từ cao xuống thấp:

1. `-p ten-project` trên lệnh `docker compose`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Khóa cấp cao nhất `name:` trong cấu hình Compose (nếu nhiều tệp, giá trị có hiệu lực sau khi ghép).
4. Tên cơ sở của project directory theo cách Compose xác định.
5. Một số trường hợp không có tệp cấu hình được chỉ định, tên cơ sở của thư mục làm việc hiện tại.

Ví dụ:

```bash
docker compose \
  -p shop-test \
  -f ./shop/ops/compose.yaml \
  --project-directory ./shop \
  config
```

`-p shop-test` đặt tên **project**, còn `--project-directory ./shop` đặt **gốc đường dẫn**. Dùng `-p` **không di chuyển** bind mount hay build context. Ngược lại, đổi project directory **có thể thay đổi** tên project mặc định nếu không đặt `-p`/`COMPOSE_PROJECT_NAME`/`name:`.

Trong tệp thực hành ở mục 3 đã có `name: shop-demo`, nên tên project vẫn là `shop-demo` dù thay project directory, trừ khi một cách đặt tên có độ ưu tiên cao hơn ghi đè nó.

**Đặc biệt với dữ liệu:** Nếu thay tên project, các named volume được Compose quản lý theo tên project có thể có tên thực tế khác và stack mới trông như không có dữ liệu. Không vội dùng `docker compose down -v` để “dọn sạch” khi chưa xác định volume cũ. Đường dẫn bind mount và tên named volume là hai thứ khác nhau: đổi `-p` thường ảnh hưởng định danh tài nguyên, còn đổi `--project-directory` thường ảnh hưởng việc phân giải đường dẫn tương đối và có thể gián tiếp ảnh hưởng tên project mặc định.

## 8. Quy trình kiểm tra trước khi chạy một project được bố trí linh hoạt

Khi làm việc trong repository có thư mục mã nguồn, thư mục triển khai và file override riêng, áp dụng quy trình sau.

### Bước 1: Xác định ba vị trí một cách chủ động

Ví dụ:

```text
Thư mục terminal:      /lab
Tệp Compose:           /lab/shop/ops/compose.yaml
Project directory:     /lab/shop
Bind mount mong muốn:  /lab/shop/site
Tên project:           shop-demo
```

Thay vì đoán dựa trên tên file, hãy viết rõ các đường dẫn ở đầu tài liệu chạy dự án hoặc script CI.

### Bước 2: Dùng bộ tham số nhất quán

```bash
cd /lab

docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config --services
```

Đối chiếu các trường `source` trong output `config`, và chắc chắn danh sách service đúng dự kiến. Nếu cấu hình dùng biến nội suy, xác định nguồn biến hoặc chỉ định `--env-file` trước khi triển khai.

### Bước 3: Triển khai và quan sát

```bash
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop up -d
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop ps
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop logs --tail=30 web
```

Mở `http://localhost:8080` trên máy chạy Docker, kiểm tra nội dung `site/index.html` hiển thị. Nếu container chạy mà trang khác dự kiến, quay lại kiểm tra đường dẫn bind mount trong `config`; đừng vội build lại image khi vấn đề thực sự ở gốc đường dẫn.

### Bước 4: Dọn cùng đúng project

```bash
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop down
```

Trong bài Nginx chỉ có bind mount; không khai báo named volume. Với project có database dùng named volume, `down` thường giữ dữ liệu, trong khi `down -v` có thể xóa named volume do project quản lý. Hãy bảo đảm các tham số `-f`, `--project-directory`, `-p` và nguồn biến được dùng nhất quán khi thao tác nhiều môi trường.

## 9. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `no configuration file provided` | Compose không tìm thấy tệp từ thư mục hiện tại/các thư mục cha | Xem `pwd` hoặc `Get-Location`; chỉ định đúng `-f` |
| `open ... no such file or directory` với đối số `-f` | Đường dẫn tệp trên CLI được tính từ CWD khác dự kiến | Dùng đường dẫn tuyệt đối hoặc `cd` về đúng thư mục trước khi gọi |
| Nginx chạy nhưng trang HTML không đúng | `./site` đang trỏ vào thư mục con của `ops` thay vì `shop` | Xem `source` trong `docker compose config`; cân nhắc `--project-directory` |
| Build báo không thấy Dockerfile | Sai `build.context` hoặc nhầm gốc tính `build.dockerfile` | Xem context sau khi chuẩn hóa; Dockerfile thường tương đối với context |
| `env_file` bị báo không tồn tại | File môi trường của service nằm sai gốc tương đối | Phân biệt `env_file` trong YAML với `--env-file` trên CLI |
| Giá trị `${WEB_PORT}` không như dự kiến | Compose đang đọc biến shell hoặc tệp `.env` khác | Kiểm tra CWD, `--env-file` và `docker compose config --environment` |
| Chạy `down` mà container vẫn còn | Lệnh nhắm sang project/tệp Compose khác | Dùng lại đúng `-f` và tên project; xem `docker compose ps -a` |
| Đổi vị trí hoặc tên project xong thấy volume rỗng | Named volume mới có tên theo project khác | Kiểm tra tên project và `docker volume ls` trước khi xóa gì |
| Hai stack xung đột cổng dù khác project | Cùng xuất một cổng TCP trên cùng địa chỉ host | Điều chỉnh `ports`; project khác tên không tự tách cổng host |

Khi bắt đầu điều tra, hãy hỏi **“Thư mục đang đứng ở đâu, Compose đọc tệp nào, project directory thực tế là đâu?”** trước khi hỏi về image, network hoặc dữ liệu. Ba câu trả lời này quyết định nhiều đường dẫn tiếp theo.

Các lệnh quan sát an toàn:

```bash
pwd
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop config --services
docker compose -f ./shop/ops/compose.yaml --project-directory ./shop ps -a
```

Các lệnh cuối cần chạy từ vị trí tương ứng với đối số `-f`; nếu terminal không ở `/lab` như giả định, hãy thay bằng đường dẫn phù hợp.

## 10. Tự kiểm tra

**Câu 1.** Bạn đang ở `/lab` và chạy `docker compose -f ./shop/ops/compose.yaml config`. Ba giá trị CWD, vị trí tệp và project directory mặc định lần lượt là gì?

**Đáp án:** CWD là `/lab`; tệp là `/lab/shop/ops/compose.yaml`; project directory mặc định là `/lab/shop/ops`.

**Câu 2.** Vẫn ở `/lab` nhưng thêm `--project-directory ./shop`. Với mount `./site:/usr/share/nginx/html:ro`, thư mục host nào sẽ được sử dụng?

**Đáp án:** `/lab/shop/site`, vì đường dẫn tương đối của mount được tính từ project directory đã chỉ định.

**Câu 3.** Tại sao dùng `-p shop-ci` không giải quyết việc mount sai `./site`?

**Đáp án:** `-p` chọn **tên project**, không đổi gốc xử lý đường dẫn tương đối. Cần sửa đường dẫn mount hoặc dùng `--project-directory` phù hợp.

**Câu 4.** Có hai tệp `-f ./shop/ops/compose.yaml` và `-f ./shop/overrides/dev.yaml`. Nếu không đặt `--project-directory`, các đường dẫn tương đối bên trong tệp override thường dựa trên thư mục nào?

**Đáp án:** Thư mục của **tệp Compose đầu tiên** trong danh sách `-f`, tức `/lab/shop/ops` trong ví dụ; không mặc định dựa trên thư mục `overrides`.

**Câu 5.** Vì sao `env_file: ./config/web.env` và `--env-file ./shop/config/dev.env` không nhất thiết được giải quyết từ cùng một thư mục?

**Đáp án:** `env_file` là thuộc tính trong YAML và thường đi theo gốc của cấu hình Compose; `--env-file` là đối số CLI với đường dẫn được đưa ra từ CWD. Hai cơ chế còn phục vụ mục đích khác nhau: truyền môi trường cho service và nội suy cấu hình.

**Câu 6.** Có thể dùng `docker compose config --quiet` để xác nhận bind mount đã trỏ tới thư mục host nào không?

**Đáp án:** `--quiet` chỉ trả trạng thái kiểm tra mà không in đầy đủ cấu hình. Để xác định mount cuối cùng, dùng `docker compose config` và xem trường `source` của mount.

## 11. Ghi nhớ

- **CWD** là nơi terminal gọi lệnh; nó ảnh hưởng đến đường dẫn đối số CLI như `-f` và `--env-file`.
- **Compose file path** là vị trí YAML được đọc; có thể chỉ định bằng `-f` và có thể nằm ngoài CWD.
- **Project directory** là gốc Compose dùng để giải quyết nhiều đường dẫn tương đối trong khai báo; mặc định thường là thư mục chứa tệp Compose đầu tiên và có thể chủ động thay bằng `--project-directory`.
- **Tên project** là định danh riêng, chịu ưu tiên của `-p`, `COMPOSE_PROJECT_NAME`, `name:` và cơ chế suy tên; không đồng nghĩa với project directory.
- **Kiểm tra bằng `docker compose config` trước `up`** giúp phát hiện sai bind mount, build context, file môi trường và khác biệt do chạy lệnh từ một thư mục khác.

Khi ba đường dẫn và tên project được xác định nhất quán, cấu hình Docker Compose sẽ dễ tái tạo hơn giữa máy phát triển, môi trường kiểm thử tích hợp và pipeline CI. Đây là tiền đề để thêm các service, network, volume, healthcheck, secrets và phụ thuộc mà không vô tình sử dụng sai tệp hoặc sai dữ liệu.
