# Kiểm tra đường dẫn tương đối khi ghép nhiều tệp

Trong chương **Ghép và tái sử dụng cấu hình** thuộc module **DEVOPS_DOCKER_COMPOSE**, chúng ta thường tách cấu hình thành nhiều tệp: `compose.yaml` cho các service dùng chung, `overrides/dev.yaml` cho môi trường phát triển, tệp CI cho kiểm thử tích hợp. Khi chạy `docker compose -f compose.yaml -f overrides/dev.yaml up -d`, Compose **ghép các tệp thành một mô hình ứng dụng**. Nhưng một chi tiết dễ gây lỗi là: **đường dẫn tương đối bên trong các tệp không nhất thiết được tính từ thư mục chứa chính tệp đó**.

Đối với cơ chế ghép nhiều tệp bằng **nhiều tùy chọn `-f`**, quy tắc thực hành chủ đạo là: **các đường dẫn tương đối của mô hình ghép được giải quyết theo thư mục cơ sở của tệp Compose đầu tiên** (thường là thư mục chứa tệp đầu tiên), trừ khi dùng cơ chế có quy tắc riêng như `--project-directory`. Nếu bạn chuyển một override vào thư mục con rồi sửa `./site` thành `../site` theo thói quen, Compose có thể đi tìm sai thư mục, mount nhầm dữ liệu, không thấy secret/config hoặc build nhầm context.

Bài học giúp bạn kiểm tra đúng vị trí của mã nguồn, tệp môi trường, file cấu hình, Dockerfile, secrets và dữ liệu mount khi vận hành stack gồm nhiều service, network, volume, healthcheck và biến môi trường. Chúng ta sẽ chạy một ví dụ Nginx + Redis + Alpine, quan sát cấu hình hiệu lực, rồi phân tích các ngoại lệ.

## 1. Hiểu ba vị trí dễ bị nhầm

Một lệnh Compose có thể liên quan đến **ba vị trí khác nhau**:

1. **Thư mục đang đứng trong terminal** (*working directory*): nơi bạn gõ lệnh và nơi các đối số đường dẫn tương đối của CLI như `-f overlays/dev.yaml` được tìm theo quy tắc của lệnh.
2. **Thư mục cơ sở của project/Compose**: với nhiều `-f`, mặc định gắn với **tệp Compose đầu tiên**. Đây là cơ sở quan trọng để Compose tính các đường dẫn như `./site` trong mô hình cấu hình đã ghép.
3. **Filesystem của container**: target như `/usr/share/nginx/html` hoặc `/app`. Đường dẫn target tồn tại trong container, **không phải** vị trí để tính `./site` trên host.

```mermaid
flowchart TD
    C["Terminal: gọi docker compose -f compose.yaml -f overrides/dev.yaml"] --> P["Compose nạp các tệp theo thứ tự"]
    F["compose.yaml: tệp đầu tiên"] --> B["Base directory: thư mục chứa compose.yaml"]
    O["overrides/dev.yaml: tệp bổ sung"] --> P
    P --> M["Mô hình Compose sau merge"]
    B --> R["Giải quyết ./site, ./config/probe.env ..."]
    R --> M
    M --> E["Docker Engine: tạo network, volume, container"]
    E --> T["Bind source host → target container"]
```

Nếu có cấu trúc:

```text
compose-path-lab/
├── compose.yaml
├── overlays/
│   └── dev.yaml
├── site/
│   └── index.html
└── config/
    └── probe.env
```

và chạy từ thư mục `compose-path-lab`:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

thì đường dẫn `./site` nằm trong **`overlays/dev.yaml`** thường được hiểu là:

```text
compose-path-lab/site
```

chứ **không phải**:

```text
compose-path-lab/overlays/site
```

Vì vậy, viết `../site` trong override **không giúp “đi ngược một cấp từ overlays”** theo ý bạn; nó có thể khiến Compose trỏ tới thư mục cha của `compose-path-lab`. Đây là sai lầm trung tâm cần tránh trong bài.

## 2. Thứ tự -f quyết định cả merge lẫn cơ sở đường dẫn

Giả sử có hai tệp `compose.yaml` và `overlays/dev.yaml`:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Compose nạp tệp đầu tiên rồi áp dụng cấu hình bổ sung từ tệp sau theo **quy tắc merge của Compose**. Tệp sau có thể ghi đè hoặc mở rộng các trường tùy kiểu dữ liệu và quy tắc riêng của trường đó. Đừng suy luận “mọi trường của file sau luôn thay thế toàn bộ file trước”.

### Thứ tự file có hai tác động độc lập

| Thành phần | Khi `compose.yaml` đứng đầu | Nếu đảo `overlays/dev.yaml` lên đầu |
|---|---|---|
| Cơ sở cho đường dẫn tương đối | Thông thường là thư mục `compose-path-lab`. | Có thể chuyển sang thư mục `compose-path-lab/overlays` nếu không đặt `--project-directory`. |
| Thứ tự merge | `dev.yaml` bổ sung/ghi đè các phần tương ứng trong base. | `compose.yaml` được xử lý sau; kết quả merge cũng có thể khác. |
| `source: ./site` trong override | Nhắm tới `compose-path-lab/site`. | Có thể nhắm tới `compose-path-lab/overlays/site`. |
| `env_file: ./config/probe.env` | Nhắm tới `compose-path-lab/config/probe.env`. | Có thể trỏ nhầm `overlays/config/probe.env`. |
| Tính tái tạo | Ổn định nếu các lần gọi dùng cùng cặp file, đúng thứ tự và cùng base. | Dễ sai nếu người chạy tự ý đảo thứ tự chỉ vì tưởng hai file ngang hàng. |

**Quy tắc vận hành:** lặp lại cùng **thứ tự `-f`** cho `config`, `pull`, `up`, `ps`, `exec`, `logs` và `down`. Đừng dùng cấu hình ghép lúc tạo container nhưng lại kiểm tra hoặc dọn project bằng một tệp khác mà không biết tác động.

Cũng cần phân biệt **các lệnh Compose được gọi ở những thư mục khác nhau**: khi đối số `-f` là đường dẫn tương đối, chính việc tìm **tệp đầu tiên** có thể thất bại nếu đứng sai thư mục. Nên chuẩn hóa cách gọi trong script hoặc dùng đường dẫn tuyệt đối tới **các tệp Compose** khi cần chạy từ bất kỳ nơi nào.

## 3. Những trường đường dẫn thường gặp và quy tắc tương ứng

Khi ghép bằng nhiều `-f`, cần đặc biệt xem:

| Trường trong Compose | Ví dụ | Nên đối chiếu với đâu? |
|---|---|---|
| Bind mount dạng ngắn | `./site:/usr/share/nginx/html:ro` | `./site` là **source host**; thông thường giải quyết theo base của file Compose đầu tiên. |
| Bind mount dạng dài | `type: bind`, `source: ./site` | Cũng là source host; cần xác minh có tồn tại, đúng file/thư mục và quyền. |
| `env_file` cấp cho service | `env_file: ./config/probe.env` | Đường dẫn file môi trường từ base của mô hình ghép, không tự đi theo vị trí override. |
| `build.context` | `context: ./api` | Đường dẫn **build context** tính theo base của Compose trong cơ chế nhiều `-f`. |
| `build.dockerfile` | `dockerfile: Dockerfile.dev` | **Tương đối với build context**, không đơn giản tương đối với tệp override. |
| `configs.<name>.file` | `file: ./config/app.conf` | File cấu hình nguồn trên host; kiểm tra theo cơ sở đường dẫn Compose áp dụng. |
| `secrets.<name>.file` | `file: ./secrets/token.txt` | File secret nguồn trên host; phải tồn tại trên hệ thống có thể cung cấp cho Compose/Engine và được bảo vệ. |
| Named volume | `cache_data:/data` | `cache_data` là **tên tài nguyên Docker**, không phải thư mục `./cache_data`. |
| Tmpfs mount | `tmpfs: ["/run/tmp"]` | Là target lưu tạm trong container; **không có source directory của host** như bind mount. |
| `image` | `nginx:stable-alpine` | Là tham chiếu image, **không phải đường dẫn file**; không áp dụng quy tắc `./`. |

**Ngoại lệ đáng nhớ:** `build.dockerfile` có cơ sở là **`build.context`**. Ngoài ra, nguồn được chỉ định bằng URL/Git context hoặc các cơ chế đặc biệt có quy tắc riêng. Không nên áp dụng máy móc quy tắc base directory của bind mount cho mọi chuỗi trông như đường dẫn.

### Ngắn và dài không làm thay đổi base path

Hai đoạn sau có ý định cùng mount một source:

```yaml
volumes:
  - "./site:/usr/share/nginx/html:ro"
```

và:

```yaml
volumes:
  - type: bind
    source: ./site
    target: /usr/share/nginx/html
    read_only: true
    bind:
      create_host_path: false
```

Đây là ví dụ của **trường `volumes` trong một service**. Dạng dài làm rõ `type: bind` và ngăn vô tình tạo source path thiếu với `create_host_path: false`; **nó không khiến `./site` tự chuyển thành đường dẫn tương đối tới file override**.

Dạng ngắn có thể tạo thư mục host khi source thiếu vì lý do tương thích, dẫn tới những tình huống rất khó phát hiện. Với file cấu hình hoặc source code, cú pháp dài kết hợp `create_host_path: false` giúp **fail sớm** nếu chỉ sai một dấu `../`.

## 4. Lab chạy được: ghép compose.yaml và overlays/dev.yaml

Chúng ta xây dựng một stack phát triển có ba service:

- **`web`**: Nginx phục vụ một file HTML lấy từ host qua bind mount khai báo trong override.
- **`cache`**: Redis chạy với named volume và healthcheck trong file cơ sở.
- **`probe`**: Alpine chạy nền, chờ `web` và `cache` healthy lúc startup; đọc biến từ `env_file` khai báo trong override và gọi Nginx qua DNS service.

Nhờ override nằm trong thư mục `overlays` nhưng file thực ở `site` và `config`, chúng ta có thể xác nhận ngay cách Compose giải quyết đường dẫn.

### 4.1. Chuẩn bị cấu trúc thư mục

Tạo đúng các thư mục và file:

```text
compose-path-lab/
├── compose.yaml
├── overlays/
│   └── dev.yaml
├── site/
│   └── index.html
└── config/
    └── probe.env
```

Nội dung `site/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Compose merge path lab</title>
  </head>
  <body>
    <h1>Merge path OK</h1>
    <p>File này nằm ở site/index.html của project.</p>
  </body>
</html>
```

Nội dung `config/probe.env`:

```dotenv
LAB_MESSAGE=from-project-config
```

`LAB_MESSAGE` là biến không nhạy cảm dùng để kiểm tra file `env_file` được đọc từ đúng nơi. Trong hệ thống thật, **không in password/token ra log hoặc dùng `printenv` với biến nhạy cảm**. File `env_file` dùng để cấp environment của service, không phải cơ chế secret store.

### 4.2. File đầu tiên: compose.yaml

Đặt file sau **ngay trong thư mục gốc `compose-path-lab`**:

```yaml
name: path-merge-lab

services:
  web:
    image: nginx:stable-alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    depends_on:
      web:
        condition: service_healthy
      cache:
        condition: service_healthy
    networks:
      - app_net

volumes:
  cache_data:

networks:
  app_net:
```

File cơ sở định nghĩa topology: ba service cùng network, dữ liệu Redis ở named volume, healthcheck cho `web`/`cache` và một dependent `probe`. Chưa có bind mount HTML hoặc file môi trường của probe; hai phần đó sẽ nằm trong override.

### 4.3. File thứ hai: overlays/dev.yaml

Đặt tệp sau trong thư mục **`overlays`**:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT:-8098}:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false

  probe:
    env_file:
      - ./config/probe.env
```

**Điểm quan trọng nhất:** dù `dev.yaml` nằm trong `overlays`, cả `source: ./site` và `env_file: ./config/probe.env` đều trỏ tới **thư mục gốc của project**, vì chúng ta sẽ gọi:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml ...
```

Đừng đổi hai đường dẫn thành `../site` hoặc `../config/probe.env` chỉ vì file override nằm sâu một cấp. Với quy tắc ghép nhiều `-f` trong bài, các đường dẫn `../...` đó sẽ nhắm ra ngoài thư mục gốc `compose-path-lab`, dễ làm mount lỗi hoặc đọc nhầm file khác.

### 4.4. Kiểm tra trước khi khởi chạy

Tại **thư mục `compose-path-lab`**, chạy:

```bash
docker compose version
docker compose -f compose.yaml -f overlays/dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/dev.yaml config --services
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Khi `config` hiển thị cấu hình hiệu lực, chú ý:

1. Service `web` giữ `image`, healthcheck và network từ `compose.yaml`, đồng thời nhận `ports` và `volumes` từ `dev.yaml`.
2. `web.volumes` có source tương ứng với **`compose-path-lab/site`**, không phải `compose-path-lab/overlays/site`.
3. `probe` nhận `env_file` ở đúng `compose-path-lab/config/probe.env`; tùy cách xuất của phiên bản CLI, nội dung biến đã nạp có thể được trình bày trong `environment` thay vì giữ nguyên dòng `env_file`.
4. `cache_data` vẫn là **named volume** Docker, không thành một đường dẫn host chỉ vì có tên giống thư mục.

Một biểu diễn nguồn host điển hình trên Linux có thể là:

```text
/absolute/path/to/compose-path-lab/site
```

Trên Windows hoặc Docker Desktop, đường dẫn có thể có cú pháp khác. Đừng yêu cầu output bằng đúng một chuỗi tuyệt đối cụ thể; hãy so **thư mục cơ sở, tên file và target**.

**Giới hạn của `config --quiet`:** lệnh giúp phát hiện lỗi cấu hình/nội suy và có thể phát hiện một số lỗi file input, nhưng không bảo đảm mọi bind source tồn tại, có đúng quyền, image có thể pull hay ứng dụng khởi động thành công. Với `create_host_path: false`, Docker sẽ báo lỗi khi không có source lúc tạo container; đó là một bước kiểm tra bổ sung quan trọng.

**Bảo mật:** `docker compose config` có thể làm lộ giá trị biến nội suy hoặc giá trị lấy từ `env_file`. Chỉ dùng toàn bộ output khi an toàn; không đẩy bản cấu hình chứa secrets lên log công khai của CI.

### 4.5. Khởi chạy và xác minh file thật sự được sử dụng

Khi đường dẫn đã đúng:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml up -d
docker compose -f compose.yaml -f overlays/dev.yaml ps --all
```

Kiểm tra HTTP từ **Docker host**:

```bash
curl http://127.0.0.1:8098/
```

Kết quả trang cần chứa:

```text
Merge path OK
```

Nếu cổng host 8098 đã bị sử dụng, đổi biến `WEB_PORT` khi gọi Compose hoặc đặt vào file `.env` của project rồi chạy lại `up -d`. Từ container khác, cổng service `web` vẫn là 80.

Kiểm tra source mount **trong web container**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec web cat /usr/share/nginx/html/index.html
```

Nếu đúng, nội dung phải là file HTML bạn đã đặt ở `compose-path-lab/site/index.html`. Kiểm tra `env_file` bằng biến không nhạy cảm:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec probe printenv LAB_MESSAGE
```

Kết quả cần là `from-project-config`. Thử kết nối qua network:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec probe wget -qO- http://web:80
```

Ba bước này kiểm tra các lớp khác nhau: **mount source**, **đường dẫn env_file** và **DNS/kết nối service-to-service**. Chúng mạnh hơn việc chỉ thấy `docker compose config` báo hợp lệ.

### 4.6. Kiểm tra dữ liệu của named volume

Thử ghi dữ liệu vào Redis:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml exec cache redis-cli SET lab:merge retained
docker compose -f compose.yaml -f overlays/dev.yaml exec cache redis-cli GET lab:merge
```

Sau đó tháo stack và dựng lại bằng **cùng cặp file, cùng thứ tự**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml down
docker compose -f compose.yaml -f overlays/dev.yaml up -d
docker compose -f compose.yaml -f overlays/dev.yaml exec cache redis-cli GET lab:merge
```

Với Redis AOF lưu trên named volume `cache_data`, giá trị thường còn sau shutdown bình thường. Dữ liệu Redis bền vững nhờ **volume**, không liên quan việc đường dẫn bind HTML đang được giải quyết theo tệp đầu tiên.

**Không thêm `down --volumes` nếu còn cần dữ liệu Redis**. Đồng thời, `down` không xóa `site/index.html` hay `config/probe.env` trên host.

## 5. Tái hiện lỗi: viết đường dẫn theo vị trí file override

Một người mở `overlays/dev.yaml` và nhìn thấy thư mục `site` ở cùng cấp với `overlays`. Theo suy nghĩ “tệp này nằm trong overlays”, người đó sửa:

```yaml
services:
  web:
    volumes:
      - type: bind
        source: ../site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

Nếu vẫn chạy bằng:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

thì `../site` được tính theo **base directory của file đầu**, nên có thể trỏ tới:

```text
parent-of-compose-path-lab/site
```

thay vì `compose-path-lab/site`. Đây là lỗi **không nằm ở DNS hoặc Nginx**, mà nằm ở cách hiểu điểm gốc của source bind mount.

### Triệu chứng có thể xảy ra

| Hiện tượng | Vì sao? | Nên kiểm tra |
|---|---|---|
| `bind source path does not exist` | `../site` trỏ tới thư mục không tồn tại ngoài project; `create_host_path: false` ngăn tự tạo. | Kiểm tra đường dẫn tuyệt đối trong `config`, sửa lại `./site`. |
| Container mount được nhưng phục vụ file sai | Ngoài project vô tình cũng có thư mục `site` nên mount nhầm tài nguyên thật. | So nội dung host và `cat` trong container; không chỉ kiểm tra có lỗi hay không. |
| Web trả 404 | Web root được mount từ một thư mục rỗng hoặc không có `index.html`. | Kiểm tra source/target, `ls`/`cat`, log Nginx. |
| `probe` không có `LAB_MESSAGE` | `env_file` trỏ nhầm file hoặc file chưa được nạp. | Kiểm tra path và `printenv LAB_MESSAGE`. |
| Chạy được trên laptop A nhưng lỗi CI | Đường dẫn source/bind hoặc file input không tồn tại trên host/runner khác. | Xem base path và Docker context, quyền file, cấu trúc checkout của CI. |

**Không sửa bằng `chmod 777`, hard-code container IP hoặc xóa volume.** Khi đường dẫn sai, ưu tiên xác nhận vị trí file được Compose phân giải rồi sửa cấu hình. Chỉ thay quyền nếu đã xác nhận đúng đường dẫn và đúng nguyên nhân permission.

### Cũng đừng “sửa nhanh” bằng cách đảo thứ tự -f

Thử lấy `overlays/dev.yaml` làm file đầu sẽ thay **cơ sở đường dẫn**; nhưng đồng thời thay **thứ tự merge**, có thể làm khác toàn bộ cấu hình hiệu lực. Đừng đảo `-f` chỉ để một đường dẫn `../site` trông hợp lý. Hãy xác định base thống nhất và duy trì thứ tự đó cho mọi môi trường.

## 6. --project-directory thay đổi cơ sở dự án như thế nào?

Docker Compose có tùy chọn CLI **`--project-directory`** để đặt rõ **thư mục dự án/cơ sở đường dẫn** thay vì chỉ dựa vào vị trí tệp đầu theo mặc định. Tùy chọn này có thể hữu ích khi chạy từ thư mục khác hoặc tổ chức nhiều file Compose.

Ví dụ **mẫu cú pháp**, thay đường dẫn placeholder bằng đường dẫn tuyệt đối thật tới project:

```bash
docker compose --project-directory /absolute/path/to/compose-path-lab \
  -f /absolute/path/to/compose-path-lab/compose.yaml \
  -f /absolute/path/to/compose-path-lab/overlays/dev.yaml \
  config
```

Lệnh mẫu dành cho shell hỗ trợ dấu `\` cuối dòng để nối dòng; trên PowerShell nên đặt thành một dòng hoặc dùng quy tắc nối dòng riêng của PowerShell.

**Cần tách hai việc:**

- Đường dẫn của chính **tệp `-f`** phải được CLI tìm thấy theo cách bạn gọi (đường dẫn tuyệt đối giảm nhầm lẫn khi đổi working directory).
- Đường dẫn **bên trong Compose YAML** được giải quyết theo cơ sở mà Compose xác định, và `--project-directory` có thể thay cơ sở đó.

Tùy chọn này **không tự chuyển file hoặc thư mục**, không copy `./site` sang Engine và không bảo đảm quyền truy cập. Nếu đổi project directory sang một nơi không có `site`/`config`, cùng cú pháp `./site` vẫn có thể trỏ sai.

### Cách kiểm chứng trong script

Trước khi `up`, hãy chạy **đúng bộ tham số dự kiến**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Sau đó kiểm tra source host/target và chạy một phép thử runtime như `cat`/`printenv`. Đừng kiểm chứng bằng `config` của một project rồi chạy `up` với `--project-directory` khác.

## 7. Ví dụ bổ sung: build.context và Dockerfile không cùng cơ sở

Một lỗi khác là nhầm cách giải quyết đường dẫn **Dockerfile** với đường dẫn **build context**. Giả sử project có:

```text
compose-path-lab/
├── compose.yaml
├── overlays/
│   └── build.dev.yaml
└── api/
    ├── Dockerfile.dev
    └── app.js
```

Trong `overlays/build.dev.yaml`, bạn có thể khai báo **một service bổ sung**:

```yaml
services:
  api:
    image: path-lab-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile.dev
```

Khi gọi:

```bash
docker compose -f compose.yaml -f overlays/build.dev.yaml config
```

thì:

1. `build.context: ./api` được tính từ **base của Compose file đầu tiên** → `compose-path-lab/api`.
2. `build.dockerfile: Dockerfile.dev` được tìm **tương đối từ build context** → `compose-path-lab/api/Dockerfile.dev`.
3. Nếu Dockerfile có `COPY ./app.js /app/app.js`, source của `COPY` nằm trong **build context**; đó lại là quy tắc build, không phải quy tắc thư mục của override.

Ví dụ trên chỉ minh họa **đường dẫn**; chưa thể chạy `build` nếu bạn chưa thực sự tạo `api/Dockerfile.dev` và `api/app.js` với nội dung hợp lệ. Nó cũng không liên quan trực tiếp đến stack chạy được ở mục 4.

### Khi Dockerfile nằm ở nơi khác

Giả sử Dockerfile thật đặt tại `compose-path-lab/docker/Dockerfile.dev` nhưng context vẫn là `./api`. Khi đó đường dẫn `dockerfile` phải được tính **từ `api`**, chẳng hạn `../docker/Dockerfile.dev`, thay vì đo khoảng cách từ `overlays/build.dev.yaml`.

Trong CI, hãy kiểm tra:

- `context` thực sự chứa đúng mã nguồn được phép gửi vào builder.
- `dockerfile` trỏ đúng file trong quan hệ với context.
- Các lệnh `COPY`/`ADD` trong Dockerfile tham chiếu đúng nội dung context; không dùng đường dẫn ngoài context để lách quy tắc build.
- Source bí mật không bị đưa nhầm vào context hoặc layer image.
- Image sau build được tạo đúng project/architecture và sử dụng đúng tag/digest.

**Không dùng đường dẫn tuyệt đối gắn với một máy phát triển** như cách chữa chung; điều đó làm CI kém di động và có thể lộ cấu trúc filesystem nội bộ.

## 8. Secret và config file trong override cũng cần kiểm tra đường dẫn

Ví dụ **tách rời, minh họa cú pháp**:

```yaml
services:
  api:
    image: example.invalid/team/api:dev
    secrets:
      - db_password
    configs:
      - source: app_config
        target: /etc/app/config.yaml

secrets:
  db_password:
    file: ./secrets/db_password.txt

configs:
  app_config:
    file: ./config/app.yaml
```

Khi đoạn này nằm trong một file override và được ghép bằng `-f compose.yaml -f overlays/secure.yaml`, bạn cần kiểm tra `./secrets/db_password.txt` và `./config/app.yaml` theo **cơ sở đường dẫn của mô hình ghép**, không tự thay thành `../secrets/...` vì file override ở `overlays`.

Các đường dẫn `file:` là **đường dẫn nguồn trên host**. Các `target` như `/etc/app/config.yaml` là đường dẫn **bên trong container**. Secret trong container được ứng dụng đọc ở runtime; cách phân phối secret không thay thế việc đảm bảo file nguồn đúng và bảo mật.

**Cảnh báo:** `example.invalid/team/api:dev` là image placeholder; không thể pull và không tạo thành stack chạy được. Không in mật khẩu, private key, token từ file secret vào `docker compose config`/log để chỉ “kiểm tra path”. Với secret dạng file local, bạn vẫn cần bảo vệ file gốc trên host, tránh commit vào Git và dùng secret store khi môi trường đòi hỏi.

### .env, --env-file và env_file không phải một

Đây là ba khái niệm rất dễ trộn:

| Thành phần | Mục đích chính | Điểm cần kiểm tra |
|---|---|---|
| `.env` dùng bởi Compose CLI | Cung cấp giá trị nội suy như `${WEB_PORT:-8098}`. | Vị trí file được CLI nạp chịu ảnh hưởng cách gọi và project directory; không nên suy từ vị trí override. |
| `--env-file ./env/dev.env` ở CLI | Chỉ rõ file biến đầu vào của Compose CLI cho lần gọi. | Đường dẫn tương đối của **tùy chọn CLI** thường tính từ **working directory lúc gọi**; khác `env_file` của service. |
| `env_file: ./config/probe.env` ở service | Nạp environment vào container của service. | Khi ghép nhiều `-f`, đường dẫn tương đối trong **cấu hình service** dựa theo base của Compose model. |
| `environment:` ở service | Cấp hoặc ghi đè giá trị biến cho container. | Có thể dùng nội suy Compose, nhưng không mặc nhiên lấy biến từ `env_file` làm nguồn nội suy các trường YAML khác. |

Ví dụ CLI:

```bash
docker compose --env-file ./config/probe.env -f compose.yaml -f overlays/dev.yaml config
```

Lệnh này dùng file `./config/probe.env` làm **nguồn nội suy của CLI** (một vai trò khác với việc service `probe` khai báo `env_file`), và đường dẫn của đối số `--env-file` được xác định từ nơi gọi lệnh. Nếu bạn chạy từ thư mục khác, cách tìm `./config/probe.env` có thể thay đổi dù hai đối số `-f` vẫn trỏ tới cùng file Compose.

Chọn một cách nạp biến rõ ràng và nhất quán cho CI; tránh đặt password vào `.env` chia sẻ hay hiển thị toàn bộ cấu hình đã nội suy công khai.

## 9. Ngoại lệ: include, extends và các nguồn không phải file host

**Không đánh đồng mọi cơ chế tái sử dụng với ghép nhiều `-f`.** Trong Compose còn có `include` và `extends` (khi phiên bản Compose/Specification hỗ trợ) với mục đích và quy tắc riêng.

### include không phải chỉ là một -f nữa

`include` cho phép nạp một **mô hình Compose khác** vào mô hình hiện tại. Theo cơ chế của Compose, mô hình được include có thể có **project directory riêng** để giải quyết đường dẫn tương đối, mặc định liên quan đến vị trí file Compose được include; cấu hình include cũng có thể chỉ định project directory theo cú pháp hỗ trợ.

Ví dụ ý tưởng:

```yaml
include:
  - ./components/metrics/compose.yaml
```

Với `include`, **không được tự động áp dụng quy tắc “mọi đường dẫn đều theo file -f đầu tiên”** cho toàn bộ nội dung được include. Cần kiểm tra phiên bản CLI, cú pháp include thực tế, base/project directory của mô hình con và kết quả cấu hình hiệu lực.

### extends và các cơ chế tái sử dụng khác

`extends` giúp một service kế thừa/merge cấu hình từ service khác hoặc file khác. Nó **không đơn giản tương đương** việc truyền thêm file qua `-f`. Khi dùng, cần đọc quy tắc của `extends` về phạm vi file tham chiếu, đường dẫn và tài nguyên phụ thuộc; đừng đoán rằng mọi quan hệ được tính như ví dụ `-f` của bài.

Tương tự, `x-...` và YAML anchor chỉ là cách chia sẻ đoạn cấu hình trong phạm vi YAML phù hợp; chúng **không thay đổi vị trí của source file trên Docker host**. Đừng dùng mẹo YAML để che lỗi source path hoặc quyền mount.

### Khi dùng stdin thay file -f thông thường

Một trường hợp đặc biệt là truyền cấu hình từ **stdin** qua `-f -`. Khi đó không có thư mục chứa “tệp stdin” thông thường; việc giải quyết đường dẫn tương đối có thể dựa vào **working directory** theo quy tắc Compose. Nếu sử dụng cơ chế này trong automation, phải thử `docker compose config` trong môi trường đích thay vì suy từ các ví dụ hai file nằm trên đĩa.

## 10. Docker Desktop, remote Engine và quyền filesystem

Đường dẫn được Compose xác định đúng về mặt **mô hình** chưa chắc Docker Engine có thể mount nó:

- **Linux local:** đường dẫn bind source thường nằm trên chính filesystem của máy chạy Docker daemon.
- **Docker Desktop trên macOS/Windows:** file host có thể được chia sẻ vào Linux VM thông qua cơ chế của Docker Desktop; cần kiểm tra quyền chia sẻ, cách chuyển đường dẫn và đôi khi hiệu năng/khả năng theo dõi file.
- **Remote Docker Engine:** đường dẫn bind source cuối cùng phải có thể được daemon truy cập ở **host của Engine**, không mặc định là một thư mục chỉ có trên laptop nơi gọi Compose CLI.
- **CI runner:** checkout source code, working directory, user/UID-GID và Docker context của runner quyết định source có tồn tại và được đọc hay không.

Kiểm tra nơi CLI kết nối:

```bash
docker context show
docker context ls
```

**Một source path được normalize thành đường dẫn tuyệt đối không chứng minh file đó thực sự được mount thành công trên remote Engine.** Sau `up`, hãy đọc file qua container hoặc kiểm tra mount trong Docker metadata khi cần, đối chiếu đúng Engine và context.

Với bind mount chứa **mã nguồn/tệp cấu hình**, nên ưu tiên `read_only: true` nếu container chỉ cần đọc. Nếu container phải ghi vào source, hãy kiểm tra UID/GID, permission, SELinux, symlink và quyền chia sẻ file của Docker Desktop. Không dùng `chmod 777` hoặc `privileged` để chữa lỗi sai đường dẫn một cách vô điều kiện.

## 11. Quy trình chẩn đoán khi merge xong nhưng app vẫn lỗi

| Triệu chứng | Nguồn lỗi có thể | Hướng kiểm tra |
|---|---|---|
| `config` hợp lệ nhưng `up` báo thiếu bind source | Cú pháp hợp lệ nhưng source không tồn tại ở path thực. | Kiểm tra base của file đầu, `source`, `create_host_path: false` và Docker host. |
| Nginx trả 404 dù HTML có trên laptop | Bind source trỏ nhầm thư mục hoặc mount vào target sai. | `config` hiển thị source; `exec web cat` xem file thực tại target. |
| `probe` thiếu `LAB_MESSAGE` | `env_file` trỏ sai hoặc bị cấu hình khác ghi đè/không nạp. | `config`, `exec probe printenv LAB_MESSAGE` và vị trí file trên host. |
| `build` không tìm thấy Dockerfile | Nhầm cơ sở `build.context` với `build.dockerfile`. | Xem cả context, dockerfile và quy tắc `COPY`. |
| Tệp secret/config không tồn tại | `file: ./...` được hiểu theo base khác dự đoán. | So source path của mô hình ghép; không in nội dung secret. |
| Chạy từ thư mục khác thì lỗi `-f` | Đối số file tương đối đang được tìm từ nơi gọi CLI. | Chuẩn hóa working directory hoặc dùng đường dẫn file tuyệt đối. |
| Đảo thứ tự `-f` rồi thấy source sai | Base và thứ tự merge thay đổi cùng lúc. | Khôi phục thứ tự chuẩn; xem `config` trước `up`. |
| Chỉ lỗi trên Docker Desktop/CI | Quyền chia sẻ, remote daemon, working directory hoặc đường dẫn khác OS. | Kiểm tra context, file checkout, quyền và mount runtime. |
| Source đúng nhưng app không cập nhật | Process giữ config cũ, mount file bị replace atomic hoặc cần reload. | Xem nội dung trong container, log; dùng reload/recreate phù hợp. |
| Dữ liệu Redis mất sau cleanup | Volume bị xóa hoặc project/volume name thay đổi. | Kiểm tra `down --volumes`, project name và volume thực. |

### Checklist trước mỗi lần up nhiều file

1. **Chọn rõ file đầu và thứ tự `-f`.** Ghi thành một command thống nhất cho team/CI.
2. **Xác định base directory** mà Compose dùng, kể cả khi đã đặt `--project-directory`.
3. **Xem các source tương đối**: bind mounts, `env_file`, `build.context`, `secrets.file`, `configs.file`.
4. **Đừng áp dụng máy móc cùng base cho Dockerfile**; đối chiếu `build.dockerfile` với `build.context`.
5. **Chạy `config --quiet` rồi xem `config` khi an toàn**, xác nhận các đường dẫn source hiệu lực.
6. **Kiểm tra các file/thư mục tồn tại, đúng loại và có quyền truy cập** trên hệ thống thích hợp.
7. **Sau `up`, thử từ container**: xem file mount, biến môi trường, kết nối giữa các service và healthcheck.
8. **Dùng cùng cặp `-f` để log/exec/down**, tránh quan sát hoặc dọn project sai.
9. **Bảo vệ secrets và dữ liệu**: không công khai config, không xóa named volume chỉ để xử lý lỗi đường dẫn.

Bộ lệnh để chẩn đoán với lab:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/dev.yaml ps --all
docker compose -f compose.yaml -f overlays/dev.yaml logs --tail=100 web
docker compose -f compose.yaml -f overlays/dev.yaml exec web cat /usr/share/nginx/html/index.html
docker compose -f compose.yaml -f overlays/dev.yaml exec probe printenv LAB_MESSAGE
docker compose -f compose.yaml -f overlays/dev.yaml exec probe wget -qO- http://web:80
```

Nếu container chưa được tạo thành công, `exec` không chạy được; hãy xử lý path/permission từ thông báo `up` và kết quả `config` trước.

## 12. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Xác định base.** Với cấu trúc `compose-path-lab` và lệnh `-f compose.yaml -f overlays/dev.yaml`, `source: ./site` trong override trỏ đến đường dẫn nào? Vì sao không phải `overlays/site`?

**Bài 2 — Sai một cấp ../.** Sửa source trong `overlays/dev.yaml` thành `../site` rồi chạy `config`. Đường dẫn hiệu lực sẽ đi đâu? Tại sao `create_host_path: false` giúp phát hiện lỗi rõ hơn?

**Bài 3 — Thứ tự merge.** Nếu đảo thành `-f overlays/dev.yaml -f compose.yaml`, có những khác biệt nào ngoài việc source path thay đổi? Vì sao không nên dùng thao tác đảo file như một cách sửa lỗi mount?

**Bài 4 — Kiểm tra runtime.** Khởi chạy lab và dùng `exec web cat`, `exec probe printenv LAB_MESSAGE`, `exec probe wget`. Mỗi lệnh xác nhận điều gì khác với `config --quiet`?

**Bài 5 — env_file.** Giải thích khác nhau giữa `env_file: ./config/probe.env` trong service và `--env-file ./config/probe.env` ở CLI. Nếu chạy từ thư mục khác, thành phần nào dễ chịu ảnh hưởng bởi working directory?

**Bài 6 — Build context.** File override chứa `build.context: ./api` và `dockerfile: Dockerfile.dev`. Dockerfile được tìm ở đâu? Nếu Dockerfile nằm trong thư mục `docker` cùng cấp với `api`, nên thay `dockerfile` thế nào?

**Bài 7 — Secrets/configs.** Nếu override khai báo `secrets.db_password.file: ./secrets/db_password.txt`, cần kiểm tra đường dẫn nguồn theo đâu? Vì sao không nên in nội dung secret để debug?

**Bài 8 — Include.** Vì sao không thể nói mọi file được nạp bằng `include` đều tính đường dẫn theo tệp `-f` đầu tiên? Bạn cần kiểm tra điều gì khi sử dụng include với project directory riêng?

**Bài 9 — Remote Engine.** `config` trên laptop hiển thị source path chính xác nhưng `up` trên remote Engine vẫn không mount được. Hãy nêu ít nhất ba điều cần kiểm tra về host, Docker context và quyền file.

**Bài 10 — Bảo vệ dữ liệu.** Chạy lab, ghi Redis key rồi `down`/`up -d` với cùng cặp `-f`. Vì sao key còn khi AOF/volume hoạt động đúng? Hậu quả nếu thêm `--volumes` là gì?

**Bài 11 — Chạy từ CI.** Pipeline có nhiều project song song, mỗi job dùng hai file Compose. Hãy thiết kế cách cố định working directory, thứ tự `-f`, project name, nguồn biến và cleanup để tránh mount nhầm file hoặc dọn nhầm tài nguyên.

**Bài 12 — Tình huống production.** Một override production mount mã nguồn host bằng đường dẫn tuyệt đối của laptop dev. Vì sao đây là thiết kế kém tính tái tạo? Khi nào nên đóng gói source vào image, dùng config/secret/volume và pin image digest thay thế?

### Dọn stack thực hành

Trong đúng thư mục `compose-path-lab`, dừng và tháo stack bằng **cùng thứ tự file đã dùng khi tạo**:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml down
```

Lệnh này không xóa file `site/index.html` hay `config/probe.env` trên host và mặc định giữ named volume `cache_data`. Nếu bạn đã thử với project name khác, phải dùng **đúng project** để cleanup. Chỉ thêm `--volumes` khi chắc chắn muốn xóa dữ liệu Redis của project đó.

## 13. Ghi nhớ

- Với **nhiều file `-f`**, đường dẫn tương đối của mô hình ghép thường lấy **tệp Compose đầu tiên làm cơ sở**, không tự tính từ thư mục chứa từng override.
- **Thứ tự `-f` vừa ảnh hưởng merge vừa ảnh hưởng base path**. Giữ một thứ tự chuẩn cho `config`, `up`, `exec`, `logs` và `down`.
- **Phân biệt loại đường dẫn**: bind source/`env_file`/`build.context`/`secrets.file`/`configs.file` thuộc nguồn cấu hình; `build.dockerfile` lại tương đối với **build context**; named volume không phải thư mục host.
- **`--project-directory`, `include` và `--env-file` có quy tắc riêng**. Không áp dụng máy móc quy tắc nhiều `-f` cho mọi nguồn file và mọi đường dẫn CLI.
- **`docker compose config` là bước kiểm tra thiết yếu nhưng chưa đủ**. Sau `up`, xác minh mount thật, environment, network, healthcheck và dữ liệu; bảo vệ secrets và tránh xóa volume để chữa lỗi path.
