# Kiểm tra mô hình đã nội suy bằng `docker compose config`

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

- Giải thích Docker Compose nội suy biến vào cấu hình YAML như thế nào, biến được lấy từ đâu và giá trị mặc định hoạt động ra sao.
- Sử dụng `docker compose config` để xem **mô hình cấu hình cuối cùng** sau khi chọn file, nội suy biến, ghép các file và chuẩn hóa cú pháp.
- Dùng `--quiet` để kiểm tra hợp lệ, `--environment` để xem nguồn giá trị đang được dùng, `--variables` để kiểm tra biến được tham chiếu, cùng các tùy chọn xem service, image, network và volume.
- Phân biệt biến dùng **cho Compose nội suy** với biến được thực sự **đưa vào container** qua `environment` hoặc `env_file`.
- Xác định lỗi do biến chưa đặt, giá trị rỗng, sai nguồn `.env`, đường dẫn file, xung đột shell và override; ngăn tiết lộ secrets khi in cấu hình.
- Áp dụng quy trình kiểm tra cấu hình có thể tái tạo cho môi trường phát triển, kiểm thử tích hợp và CI.

Bài thuộc chương **Nội suy cấu hình** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến việc sử dụng Docker Compose để khai báo, vận hành ứng dụng nhiều container thông qua service, network, volume, biến môi trường, healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp tái tạo được; xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố runtime. Bước kiểm tra bằng `config` giúp phát hiện sai lệch cấu hình **trước khi** thay đổi container đang chạy.

## 1. Mô hình đã nội suy là gì?

Một tệp `compose.yaml` có thể chứa biểu thức biến thay vì giá trị cố định:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Đây là một **mẫu cấu hình**. Khi thực thi lệnh Compose, phần mềm lấy giá trị từ môi trường phù hợp, thay các biểu thức `${...}`, ghép tệp nếu có override rồi xây dựng mô hình thực tế.

Giả sử các giá trị cuối cùng dùng để nội suy là:

```dotenv
NGINX_TAG=alpine
WEB_PORT=8088
APP_MODE=testing
```

Các trường quan trọng của mô hình sau nội suy tương đương:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - mode: ingress
        host_ip: 127.0.0.1
        published: "8088"
        target: 80
        protocol: tcp
    environment:
      APP_MODE: testing
```

Cách biểu diễn cuối cùng (thứ tự trường, định dạng port và các giá trị mặc định khác) có thể khác giữa các phiên bản Compose. Điều cần xác minh là **giá trị về mặt ý nghĩa** đã đúng. `docker compose config` thực hiện việc này bằng cách đọc và xuất mô hình được Compose hiểu, thường ở dạng YAML chuẩn hóa.

### Phân biệt ba lớp kết quả

| Lớp | Câu hỏi | Công cụ |
| --- | --- | --- |
| **Đầu vào** | File nào, biến shell nào, file `.env` nào đang được dùng? | Xác định `-f`, `--env-file`, working directory và môi trường shell. |
| **Mô hình sau xử lý** | Compose sẽ hiểu image, port, environment, healthcheck, network, volume ra sao? | `docker compose config`. |
| **Runtime** | Container thật có khởi động, nhận secret, có healthy và kết nối được DB không? | `docker compose up`, `ps`, `logs`, healthcheck và kiểm thử ứng dụng. |

`config` kiểm tra lớp thứ hai. Lệnh thường **không cần Docker Engine đang chạy** khi chỉ xử lý cấu hình local, nhưng có thể cần đọc những file được tham chiếu. Nó không chứng minh registry có image, bind mount có quyền phù hợp trên daemon đích hay database hoạt động được.

## 2. Cú pháp nội suy mà `config` xử lý

Compose hỗ trợ biến trực tiếp `${VAR}` hoặc `$VAR`, cùng các toán tử kiểu shell trong biểu thức có ngoặc nhọn.

| Biểu thức | Nếu biến đã đặt giá trị `abc` | Nếu biến **không đặt** | Nếu biến đặt nhưng **rỗng** |
| --- | --- | --- | --- |
| `${VAR}` | `abc` | Cảnh báo rồi thay chuỗi rỗng nếu không có mặc định | Chuỗi rỗng |
| `${VAR:-default}` | `abc` | `default` | `default` |
| `${VAR-default}` | `abc` | `default` | Chuỗi rỗng |
| `${VAR:?Thông báo}` | `abc` | Lỗi và dừng | Lỗi và dừng |
| `${VAR?Thông báo}` | `abc` | Lỗi và dừng | Cho phép giá trị rỗng |
| `${VAR:+replacement}` | `replacement` | Chuỗi rỗng | Chuỗi rỗng |
| `${VAR+replacement}` | `replacement` | Chuỗi rỗng | `replacement` |

Giá trị `default` hay `replacement` trong bảng chỉ là chữ minh họa, không phải từ khóa của Docker. Sự khác nhau giữa `:-` và `-`, giữa `:?` và `?` chính là cách xử lý biến **đã khai báo nhưng giá trị rỗng**.

Một ví dụ cho môi trường thử nghiệm:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      REQUIRED_REGION: "${DEPLOY_REGION:?Phải đặt DEPLOY_REGION}"
```

Nếu không có `DEPLOY_REGION` hoặc nó rỗng, lệnh `docker compose config --quiet` sẽ báo lỗi với thông điệp tương ứng trước khi chạy container. Dạng yêu cầu `:?` phù hợp với các thông số không được phép thiếu trong CI, chẳng hạn tên vùng triển khai, tag phát hành hoặc định danh database thử nghiệm.

### 2.1. Lựa chọn cú pháp phù hợp

- Dùng `${VAR:-fallback}` cho thông số có mặc định an toàn như cổng phát triển, mức log hoặc tag image cho bài lab.
- Dùng `${VAR:?message}` cho giá trị **bắt buộc**; tránh lỗi khó chẩn đoán ở bước `up`.
- Dùng `${VAR-default}` nếu giá trị rỗng mang ý nghĩa riêng và phải được giữ.
- Có thể dùng nội suy lồng nhau, ví dụ `${TAG:-${DEFAULT_TAG:-alpine}}`, nhưng tránh làm YAML khó đọc.
- Không suy luận rằng Compose hỗ trợ tất cả phép thay chuỗi của Bash; các dạng như `${VAR/foo/bar}` không thuộc cú pháp nội suy Compose chuẩn.

### 2.2. Dấu `$` và các giá trị cần giữ nguyên

Dùng `$$` nếu muốn Compose giữ dấu `$` cho shell/chương trình trong container thay vì nội suy ngay trên host.

Ví dụ:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "echo $$HOSTNAME"]
```

Compose xử lý `$$HOSTNAME` thành nội dung có dấu `$` dành cho shell trong container, để shell đó mới mở rộng biến `HOSTNAME` khi chạy. Nếu vô tình viết `$HOSTNAME`, Compose có thể cố lấy biến từ **môi trường shell của máy gọi Compose** và cho kết quả ngoài ý muốn.

Theo Compose Specification, nội suy áp dụng cho **giá trị YAML**, không tự áp dụng cho các **khóa** mapping. Với trường cho phép tên khóa tùy ý như `labels` hoặc `environment`, có thể dùng dạng danh sách `KEY=VALUE` nếu thực sự cần nội suy tên khóa:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_NAME:-training.mode}=demo"
```

Còn một khóa mapping viết `"${LABEL_NAME}": "demo"` không được nội suy như giá trị. Việc đặt tên biến có dấu ngoặc nhọn giúp giảm nhầm lẫn trong chuỗi chứa thêm ký tự.

## 3. Compose lấy giá trị nội suy từ đâu?

Trước khi nội suy, Compose có thể lấy biến từ **môi trường shell**, file biến được chỉ định bằng `--env-file` hoặc file `.env` mặc định của project.

Thứ tự ưu tiên khái quát cho **giá trị dùng nội suy**:

1. **Môi trường shell** của tiến trình gọi Docker Compose.
2. **File được truyền qua `--env-file`**, nếu có; có thể có nhiều file và file sau ghi đè biến trùng tên của file trước.
3. Khi không có `--env-file`, Compose dùng file `.env` mặc định theo cơ chế xác định thư mục project/current directory.

Cần chú ý: cấu hình tên project, `COMPOSE_FILE` và working directory có thể ảnh hưởng nơi Compose tìm `.env`. Trong một số trường hợp Compose đọc `.env` ở thư mục lệnh được gọi và `.env` ở thư mục project được xác định lại, với mức ưu tiên khác nhau. Vì vậy, khi kết quả khác dự kiến, hãy xác định **đúng `-f`, `--project-directory`, `COMPOSE_FILE` và thư mục đang đứng**, thay vì mặc định mọi lệnh đều đọc `.env` cạnh tệp YAML bạn đang nhìn.

### 3.1. Ví dụ shell thắng file `.env`

`.env` đặt:

```dotenv
WEB_PORT=8088
APP_MODE=development
```

Trên Linux/macOS/WSL Bash:

```bash
WEB_PORT=9090 docker compose config
```

Port đã nội suy sẽ là **9090**, còn `APP_MODE` lấy từ file. Trong PowerShell:

```powershell
$env:WEB_PORT = "9090"
docker compose config
Remove-Item Env:WEB_PORT
```

Lệnh xóa biến ở cuối nhằm tránh làm ảnh hưởng các project hoặc phép thử kế tiếp. Khi chạy Compose trong Windows PowerShell và WSL Bash, đây là hai môi trường shell có thể có biến khác nhau.

### 3.2. Dùng `--env-file` cho từng môi trường

Cấu trúc tham khảo:

```text
example/
├── compose.yaml
└── env/
    ├── dev.env
    └── ci.env
```

Tệp `env/dev.env`:

```dotenv
WEB_PORT=8088
APP_MODE=development
NGINX_TAG=alpine
```

Tệp `env/ci.env`:

```dotenv
WEB_PORT=18088
APP_MODE=integration
NGINX_TAG=alpine
```

Chạy từ thư mục `example`:

```bash
docker compose --env-file ./env/dev.env config
docker compose --env-file ./env/ci.env config
```

Cờ `--env-file` nằm **trước** lệnh con `config`. Đường dẫn `./env/dev.env` được tính theo **thư mục hiện tại tại thời điểm gọi lệnh**, không mặc định theo thư mục Dockerfile hoặc source code của service. Nếu file không tồn tại, Compose sẽ báo lỗi, không tự tạo.

Có thể truyền nhiều file biến:

```bash
docker compose \
  --env-file ./env/common.env \
  --env-file ./env/ci.env \
  config --quiet
```

Biến trùng tên ở `ci.env` được ưu tiên hơn ở `common.env`, nhưng **biến shell** cùng tên vẫn có ưu tiên cao hơn. Cách này hữu ích với cấu hình dùng chung + phần ghi đè cho CI; các file phải tồn tại trong lab thực tế trước khi gọi lệnh.

### 3.3. Không nhầm `.env` với `env_file` của service

| Thành phần | Mục tiêu | Ví dụ |
| --- | --- | --- |
| `.env` mặc định hoặc `--env-file` | Cấp biến để Compose **nội suy YAML** và một số thiết lập CLI. | `NGINX_TAG=alpine` → `image: nginx:alpine`. |
| `environment` trong service | Cấp biến **vào container**. | `APP_MODE: "${APP_MODE:-dev}"`. |
| `env_file` trong service | Đọc file biến để **đưa vào container**. | `env_file: ./env/runtime.env`. |

File `.env` có `APP_MODE=dev` **không tự làm** mọi container nhận biến `APP_MODE`. Service phải tham chiếu biến qua `environment`, hoặc cấp qua `env_file`.

Ví dụ:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "printenv APP_MODE || true"]
    env_file:
      - ./env/runtime.env
    environment:
      APP_MODE: "${APP_MODE:-local}"
```

Nếu `./env/runtime.env` đặt `APP_MODE=runtime` nhưng biến nội suy `APP_MODE` là `local`, trường `environment` của service **ghi đè** giá trị từ `env_file`, nên container nhận `local`. Đây là **quy tắc ưu tiên biến bên trong container**, khác với quy tắc tìm biến cho nội suy.

Không dùng biến môi trường hoặc lệnh xuất cấu hình đầy đủ để chia sẻ mật khẩu thật. Với thông tin nhạy cảm khi chạy ứng dụng, cân nhắc Compose `secrets` hoặc secret store của môi trường.

## 4. Các lệnh `docker compose config` nên biết

Chạy trong thư mục chứa file Compose, hoặc chỉ định file tường minh qua `-f`.

| Lệnh | Công dụng | Giới hạn/cảnh báo |
| --- | --- | --- |
| `docker compose config` | In mô hình Compose sau khi resolve và chuẩn hóa. | Có thể hiển thị giá trị môi trường đã nội suy, kể cả bí mật nếu cấu hình chứa. |
| `docker compose config -q` / `--quiet` | Chỉ kiểm tra tính hợp lệ, không in mô hình. | Chưa xác nhận image tồn tại, engine chạy được hoặc ứng dụng healthy. |
| `docker compose config --environment` | In những biến môi trường Compose sử dụng để nội suy. | **Có thể in dữ liệu nhạy cảm**; chỉ dùng ở môi trường kiểm tra có kiểm soát. |
| `docker compose config --variables` | In các biến được tham chiếu trong mô hình và giá trị mặc định. | Dùng để rà soát yêu cầu biến; không thay thế kiểm tra giá trị hiệu lực. |
| `docker compose config --format json` | Xuất mô hình dưới dạng JSON. | Phù hợp automation, cũng có rủi ro lộ giá trị nội suy. |
| `docker compose config --services` | Liệt kê service sau khi Compose đọc mô hình. | Không phản ánh service nào đã running trên daemon. |
| `docker compose config --images` | Liệt kê image references. | Không kiểm tra registry có image/tag hoặc quyền pull. |
| `docker compose config --networks` | Liệt kê network model. | Không chứng minh network đã được tạo. |
| `docker compose config --volumes` | Liệt kê tên volume trong model. | Không chứng minh volume đã có dữ liệu. |
| `docker compose config --profiles` | Liệt kê tên profile được khai báo. | Cần áp dụng profile thực tế khi kiểm tra các service tùy chọn. |
| `docker compose config --hash` | In hash cấu hình từng service. | Hữu ích đối chiếu thay đổi, nhưng không đồng nghĩa image/runtime hiện có tương thích. |

Các tùy chọn khả dụng có thể khác theo phiên bản Compose CLI. Xác minh bằng `docker compose config --help` trên máy chạy dự án.

### 4.1. Kiểm tra tĩnh trước mọi thao tác làm thay đổi stack

```bash
docker compose config --quiet
```

Nếu command kết thúc với exit code `0` thì mô hình đã vượt qua các bước validation mà phiên bản Compose CLI này thực hiện. Nếu exit code khác `0`, hãy đọc lỗi: thiếu biến yêu cầu, file `env_file` không tồn tại, YAML sai thụt lề, tham chiếu service/network sai hoặc giá trị port không hợp lệ.

`config --quiet` an toàn hơn về lượng dữ liệu xuất ra so với `config` đầy đủ, nhưng **không phải cơ chế che bí mật tuyệt đối** trong mọi lỗi hoặc công cụ xung quanh. Không truyền token/mật khẩu thật vào những tham số không cần thiết.

### 4.2. Dùng `--environment` để giải thích “vì sao ra giá trị này?”

Ví dụ một máy cho ra port 8088 nhưng máy khác ra 9090. Sau khi kiểm tra file `.env`, hãy kiểm tra nguồn biến đã được Compose dùng:

```bash
docker compose config --environment
```

Lệnh này có thể cho thấy biến `WEB_PORT` thực tế đang là `9090` do shell đặt. **Không đăng nguyên output** lên chat công khai khi trong môi trường có biến bí mật. Nếu cần chia sẻ thông tin chẩn đoán, chỉ ghi lại tên biến và kết luận nguồn ưu tiên.

### 4.3. Dùng `--variables` để tìm biến yêu cầu

```bash
docker compose config --variables
```

Tùy phiên bản, kết quả mô tả tên các biến mà mô hình đang tham chiếu và giá trị mặc định nếu có. Dùng danh sách này để viết README nội bộ hoặc cấu hình biến CI, đặc biệt khi nhiều override dùng các biểu thức `${...}` khác nhau. Nó **không** thay thế việc chạy `config -q` với đúng các giá trị của môi trường thật.

### 4.4. Những tùy chọn chẩn đoán chuyên sâu

```bash
docker compose config --no-interpolate
docker compose config --no-env-resolution
docker compose config --no-path-resolution
docker compose config --no-normalize
```

Chúng có thể giúp cô lập nguyên nhân lỗi:

- `--no-interpolate`: bỏ bước nội suy, hỗ trợ nhìn lại cấu trúc biến đầu vào.
- `--no-env-resolution`: bỏ bước resolve các service `env_file` khi quan sát mô hình.
- `--no-path-resolution`: không chuyển đổi các đường dẫn cấu hình sang dạng đã resolve.
- `--no-normalize`: không chuẩn hóa mô hình theo cách thông thường.

Chỉ dùng chúng **để chẩn đoán**. Kết quả từ `--no-interpolate` không đại diện cho cấu hình cuối cùng mà lệnh `up` thông thường sẽ dùng. Sau khi tìm nguyên nhân, quay lại `docker compose config --quiet` **không dùng các cờ bỏ qua** và chạy kiểm tra trên đúng bộ file/biến môi trường.

## 5. Thực hành: tạo mô hình và kiểm chứng giá trị cuối cùng

### 5.1. Chuẩn bị tệp

Tạo một thư mục riêng, ví dụ `compose-interpolation-lab`:

```text
compose-interpolation-lab/
├── compose.yaml
├── .env
└── env/
    └── ci.env
```

**Tệp `compose.yaml`:**

```yaml
name: "${PROJECT_NAME:-interpolation-lab}"

services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      CACHE_HOST: cache
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  app_net:

volumes:
  cache_data:
```

Các trường dùng biến nội suy là `name`, `web.image`, `web.ports` và `web.environment.APP_MODE`. Các trường còn lại giúp mô hình giống một ứng dụng nhiều container: web kết nối cache qua network, cache có healthcheck và named volume để giữ dữ liệu.

**Tệp `.env`:**

```dotenv
PROJECT_NAME=interpolation-lab
NGINX_TAG=alpine
WEB_PORT=8088
APP_MODE=development
```

**Tệp `env/ci.env`:**

```dotenv
PROJECT_NAME=interpolation-ci
NGINX_TAG=alpine
WEB_PORT=18088
APP_MODE=integration
```

Không cần tạo database hoặc secret để hoàn thành phần kiểm tra nội suy. Nginx image mặc định **không tự sử dụng** biến `APP_MODE` hay kết nối tới Redis; chúng chỉ được dùng để quan sát mô hình. Các tệp trong lab không chứa thông tin bí mật.

### 5.2. Bước 1 — Kiểm tra cú pháp bằng `--quiet`

Đứng tại thư mục `compose-interpolation-lab`:

```bash
docker compose version
docker compose config --quiet
```

Kỳ vọng lệnh kiểm tra thành công. Nếu gặp lỗi, hãy kiểm tra YAML đã thụt lề đúng, file `.env` ở vị trí phù hợp, và không có biến shell đang ghi đè thành giá trị không hợp lệ.

### 5.3. Bước 2 — Xem mô hình đã nội suy

```bash
docker compose config
```

Tìm những giá trị sau trong output:

| Vị trí | Giá trị dự kiến từ `.env` |
| --- | --- |
| Project name | `interpolation-lab` |
| Image của `web` | `nginx:alpine` |
| Host port của `web` | `8088` (target 80) |
| `web.environment.APP_MODE` | `development` |
| `web.environment.CACHE_HOST` | `cache` |
| Image của `cache` | `redis:7-alpine` |
| Service healthcheck | Có trong `cache` |
| Named volume | Có `cache_data` |

Kết quả `config` thường mở rộng `ports` dạng rút gọn thành mapping có `target`, `published`, `host_ip`; đừng kiểm tra bằng cách bắt buộc output có nguyên văn chuỗi `"127.0.0.1:8088:80"`.

### 5.4. Bước 3 — So sánh với file biến cho CI

```bash
docker compose --env-file ./env/ci.env config --quiet
docker compose --env-file ./env/ci.env config
```

Kỳ vọng:

- Project name thành `interpolation-ci`.
- Port host thành `18088`.
- `APP_MODE` thành `integration`.
- Hai service `web` và `cache`, network và volume vẫn được khai báo.

**Đối chiếu nguồn biến:** nếu kết quả không thay đổi như kỳ vọng, kiểm tra biến shell `PROJECT_NAME`, `WEB_PORT` hoặc `APP_MODE` đang đặt; shell có ưu tiên cao hơn file `--env-file`. Trong CI, nên cố định nguồn biến và tránh tồn tại giá trị cũ không chủ ý.

### 5.5. Bước 4 — Kiểm tra shell override (Bash và PowerShell)

Trên Linux/macOS/WSL Bash:

```bash
WEB_PORT=19090 docker compose config
```

Trên Windows PowerShell:

```powershell
$env:WEB_PORT = "19090"
docker compose config
Remove-Item Env:WEB_PORT
```

Cả hai cách đều kiểm tra rằng host port hiệu lực là `19090`. Các biến khác vẫn lấy theo nguồn ưu tiên tương ứng.

### 5.6. Bước 5 — Kiểm tra lỗi do biến bắt buộc thiếu

Tạm thêm cho service `web` một trường môi trường:

```yaml
environment:
  APP_MODE: "${APP_MODE:-development}"
  CACHE_HOST: cache
  REQUIRED_REGION: "${DEPLOY_REGION:?Phải đặt DEPLOY_REGION trước khi chạy}"
```

Sau khi chắc rằng shell và file `.env` **không chứa `DEPLOY_REGION`**, chạy:

```bash
docker compose config --quiet
```

Kỳ vọng Compose **không chấp nhận mô hình** và báo lỗi yêu cầu `DEPLOY_REGION`. Đây là lỗi đúng chủ đích. Sau đó đặt biến thử bằng một trong các nguồn được hỗ trợ hoặc xóa trường này để trở về bài lab ban đầu.

Ví dụ Bash để cấp biến cho một lệnh:

```bash
DEPLOY_REGION=lab docker compose config --quiet
```

Ví dụ PowerShell:

```powershell
$env:DEPLOY_REGION = "lab"
docker compose config --quiet
Remove-Item Env:DEPLOY_REGION
```

Nếu muốn dùng giá trị kiểm thử ở CI, đưa `DEPLOY_REGION` vào kho biến CI đã được quản lý, thay vì yêu cầu người chạy tự nhớ xuất biến.

### 5.7. Bước 6 — Chứng minh nội suy từ file override

Tạo thêm `compose.override.lab.yaml`:

```yaml
services:
  web:
    environment:
      APP_MODE: "${OVERRIDE_MODE:-overlay}"
    ports:
      - "127.0.0.1:${ALT_PORT:-18081}:80"
```

Chạy:

```bash
docker compose -f compose.yaml -f compose.override.lab.yaml config
```

Quan sát `APP_MODE` từ override trở thành `overlay` nếu không đặt `OVERRIDE_MODE`. Riêng `ports` dùng quy tắc merge danh sách của Compose: không mặc định rằng ánh xạ cổng từ base biến mất chỉ vì override thêm một port khác. **Đọc output thực tế** để kiểm tra danh sách cuối.

Compose thực hiện nội suy **trong từng file trước khi merge**. Do đó hai biểu thức trong base và override được giải quyết theo nguồn biến của chúng trước khi Compose hợp nhất service; đừng nghĩ Compose ghép chuỗi YAML thô rồi mới nội suy một lần.

### 5.8. Bước 7 — Kiểm tra JSON cho automation

```bash
docker compose --env-file ./env/ci.env config --format json
```

Dạng JSON giúp script/CI phân tích mô hình có cấu trúc. Tuy nhiên script cần xác định chính xác trường muốn kiểm tra và chịu được các trường mặc định có thể thay đổi theo phiên bản Compose. **Không lưu toàn bộ JSON vào artifact công khai** nếu hệ thống thật có token, mật khẩu hoặc biến nội suy nhạy cảm.

### 5.9. Runtime là bước kiểm tra riêng (tùy chọn)

Khi Docker Engine đã chạy và có thể tải image:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50
```

Stack này chạy Nginx và Redis. Bạn có thể mở `http://127.0.0.1:8088` trong trình duyệt nếu port chưa bị chiếm và shell không ghi đè giá trị. Điều này **không phải yêu cầu** để `docker compose config` xác minh nội suy.

Kết thúc lab:

```bash
docker compose down
```

`down` mặc định giữ named volume `cache_data`. Tránh dùng `down -v` nếu muốn giữ dữ liệu bền vững để thực hành sau.

## 6. Nội suy với nhiều Compose file: thứ tự xử lý

Khi một dự án có file base và override, lệnh:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

thực hiện các việc về mặt logic:

1. Xác định danh sách file theo thứ tự `-f` và nguồn biến nội suy phù hợp.
2. Áp dụng nội suy vào **giá trị trong từng file**.
3. Ghép các file theo quy tắc merge: trường mapping, scalar và danh sách có quy tắc kết hợp khác nhau.
4. Giải quyết đường dẫn, mở rộng cú pháp rút gọn và kiểm tra tính nhất quán.
5. Xuất mô hình theo định dạng đã chọn.

**Ví dụ minh họa khác biệt giữa nội suy và merge:**

Base:

```yaml
services:
  web:
    image: "nginx:${IMAGE_TAG:-alpine}"
    environment:
      APP_MODE: base
```

Override:

```yaml
services:
  web:
    environment:
      APP_MODE: "${APP_MODE:-ci}"
```

Nếu không đặt `IMAGE_TAG` và `APP_MODE`, kết quả có `image: nginx:alpine`, `APP_MODE: ci`. Nếu shell đặt `APP_MODE=staging` thì override sẽ được nội suy thành `staging` **trước khi merge**, và trường đó trở thành giá trị cuối.

### 6.1. Đường dẫn file cũng cần kiểm tra

Giả sử `compose.yaml` nằm ở gốc repo, còn `deploy/compose.ci.yaml` nằm trong thư mục con:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

Các đường dẫn tương đối trong file override được xử lý theo **file Compose đầu tiên** trong cơ chế merge `-f`, trừ khi có thiết lập project directory phù hợp. `docker compose config` giúp quan sát các đường dẫn sau resolve; nếu file `env_file`/secret/config không tồn tại, Compose có thể báo lỗi trước khi chạy stack.

Lệnh `config` không đảm bảo filesystem host của một remote Docker daemon sẽ có cùng đường dẫn; đó là vấn đề runtime của bind mount và context.

## 7. Điều gì được kiểm tra, điều gì chưa được bảo đảm?

| Quan sát | Kết luận hợp lý | Không thể suy ra |
| --- | --- | --- |
| `config --quiet` trả exit code 0 | Mô hình hợp lệ với các phép kiểm tra Compose đã áp dụng. | Container chắc chắn chạy được. |
| `config` in image `nginx:alpine` | Nội suy trường `image` đã cho giá trị đó. | Registry chắc chắn truy cập được. |
| `config --services` in `web`, `cache` | Hai service có trong mô hình. | Chúng đã running/healthy trên Docker daemon. |
| `config --environment` cho thấy `WEB_PORT=19090` | Đó là một giá trị đầu vào Compose có thể sử dụng để nội suy. | Port 19090 đang rảnh trên host. |
| `config` có named volume | Cấu hình khai báo volume. | Volume đã có dữ liệu hoặc được backup. |
| `config` có `depends_on.condition: service_healthy` | Compose hiểu quy tắc chờ healthcheck. | Healthcheck của database sẽ thực tế thành công. |
| `config` có `secrets` | Service được khai báo quyền nhận secret. | Credential đó đã được mã hóa/lưu an toàn và ứng dụng dùng đúng. |

Không dùng `docker compose up` để “thử xem nội suy thế nào” khi có thể dùng `config`: `up` thực sự có thể tạo, đổi, restart container và tác động tới dữ liệu. Đặc biệt ở staging/production, cần xác minh **đúng project, Docker context, bộ file và nguồn biến** trước khi chạy lệnh thay đổi stack.

## 8. Xử lý lỗi nội suy thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Cảnh báo biến chưa đặt, sau đó image/port trống | Sử dụng `${VAR}` nhưng không có giá trị và không định nghĩa mặc định. | Dùng `:-` nếu có mặc định an toàn hoặc `:?` nếu bắt buộc; cấp biến đúng nguồn. |
| `config --quiet` báo lỗi yêu cầu biến | Biểu thức `${VAR:?message}` không có giá trị hợp lệ. | Cấp biến non-empty từ shell/`--env-file` hoặc sửa yêu cầu có chủ đích. |
| Dùng `${VAR-default}` nhưng giá trị rỗng vẫn được giữ | `VAR` đã được đặt thành chuỗi rỗng. | Nếu muốn fallback cả khi rỗng, dùng `${VAR:-default}`. |
| `.env` đổi nhưng kết quả vẫn cũ | Shell có biến cùng tên; `--env-file` khác; đang ở thư mục hoặc project khác. | Xác định nguồn biến bằng `--environment` có kiểm soát; kiểm tra `-f`, project directory và môi trường shell. |
| `config` báo file `env_file` không tìm thấy | File runtime environment không tồn tại hoặc đường dẫn bị resolve khác dự tính. | Phân biệt `--env-file` và `env_file`; kiểm tra working directory, file đầu tiên trong `-f` và đường dẫn. |
| `config` hiển thị nhiều port hơn mong muốn | Override thêm port và Compose merge danh sách. | Đọc mô hình sau merge; tổ chức base/override hoặc dùng cơ chế override phù hợp phiên bản. |
| Compose nhận `$VAR` thành chuỗi rỗng dù muốn shell container mở rộng | Thiếu escape `$$`. | Dùng `$$VAR` ở YAML khi muốn giữ `$VAR` cho container. |
| Tên nhãn động không được nội suy | Đặt `${VAR}` ở khóa mapping, Compose chỉ nội suy giá trị. | Với labels/environment, dùng dạng danh sách `KEY=VALUE` phù hợp. |
| `config` thành công nhưng app đọc biến khác | `.env` không tự đưa biến vào container; `environment`/`env_file` có ưu tiên riêng; ứng dụng có default riêng. | Kiểm tra cấu hình service và khi cần xem môi trường bên trong container sau `up`. |
| `config` thành công nhưng `up` lỗi | Lỗi Engine, registry, mount, network, port, image architecture, healthcheck hoặc secret runtime. | Kiểm tra `docker info`, `ps`, `logs` và môi trường daemon đích. |
| Log CI vô tình hiện mật khẩu sau `config` | In mô hình hoặc `--environment` chứa biến nhạy cảm. | Dùng `--quiet` cho validation; tránh echo toàn bộ environment, quản lý secret riêng. |

## 9. Mẫu quy trình dành cho CI và nhóm DevOps

Với pipeline có base `compose.yaml`, override `compose.ci.yaml` và file biến `env/ci.env`, dùng **cùng nguồn** ở bước kiểm tra và bước chạy:

```bash
# Tham khảo: các file phải tồn tại và job đã chọn đúng working directory.
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --quiet

# Khi đã xác minh đúng Docker context, image, secrets và test environment:
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  up -d
```

Trong vận hành thật, cần kiểm tra thứ tự cờ dựa trên phiên bản CLI và áp dụng một khuôn lệnh thống nhất. Cờ `-f`, `--env-file` và `-p` là tùy chọn toàn cục, đứng trước subcommand. Sử dụng đúng những cờ này cho `ps`, `logs` và `down` khi dọn stack.

Bộ bước nên có:

1. **Xác định đúng môi trường**: working directory, Docker context, project name, file Compose base/override và file biến nội suy.
2. **Kiểm tra biến bắt buộc**: dùng `${VAR:?message}` trong YAML và `config --quiet` để thất bại sớm khi thiếu giá trị.
3. **Xác minh mô hình**: xem `config --services`, `--images`, `--profiles`; có thể xem `config` đầy đủ trong môi trường nội bộ đã kiểm soát bí mật.
4. **Chuẩn bị tài nguyên runtime**: registry credentials, secret files, volumes, network và các dependency cần thiết.
5. **Khởi chạy và kiểm thử**: dùng `up -d`, `ps`, logs, healthcheck và test tích hợp; dọn đúng project.
6. **Lưu bằng chứng thích hợp**: ghi tên file, version Compose, project, context và kết quả exit code; hạn chế lưu bản dump chứa dữ liệu nhạy cảm.

**Không coi `config --quiet` là kiểm tra tích hợp hoàn chỉnh.** Đây là cổng kiểm tra tĩnh hữu ích trước khi chạy application stack, không thay thế smoke test.

## 10. Bài tập tự đánh giá

### Câu 1 — Mặc định và giá trị rỗng

`.env` chứa:

```dotenv
APP_MODE=
WEB_PORT=8080
```

Compose chứa:

```yaml
services:
  web:
    image: nginx:alpine
    environment:
      MODE_A: "${APP_MODE:-development}"
      MODE_B: "${APP_MODE-development}"
```

**Hỏi:** `MODE_A` và `MODE_B` khác nhau thế nào?

**Đáp án:** `MODE_A` là `development` vì `:-` dùng fallback khi biến rỗng; `MODE_B` là chuỗi rỗng vì `-` chỉ fallback khi biến chưa được đặt.

### Câu 2 — Ưu tiên biến

`.env` đặt `WEB_PORT=8088`, `env/ci.env` đặt `WEB_PORT=18088`, shell đang có `WEB_PORT=19090`. Bạn chạy:

```bash
docker compose --env-file ./env/ci.env config
```

**Hỏi:** Port nào được nội suy? Phải kiểm tra bằng cách nào?

**Đáp án:** `19090` vì biến shell ưu tiên cao hơn file `--env-file`. Xem trường `ports` trong `docker compose config`; dùng `--environment` để chẩn đoán có kiểm soát nếu cần.

### Câu 3 — `.env` có nghĩa là container có biến?

`.env` chứa `TRACE=1`. Trong Compose, service `api` không có `environment` hoặc `env_file` nào liên quan.

**Hỏi:** Có thể khẳng định container sẽ có `TRACE=1` không?

**Đáp án:** Không. `.env` phục vụ Compose nội suy. Chỉ khi cấu hình service đưa `TRACE` vào bằng `environment`/`env_file` (hoặc image có khai báo riêng), container mới nhận biến tương ứng.

### Câu 4 — Kết quả `config` thành công

`docker compose config --quiet` trả mã 0, nhưng `docker compose up -d` báo không tải được image private.

**Hỏi:** Đây có phải lỗi nội suy không?

**Đáp án:** Chưa thể kết luận như vậy. `config` xác minh mô hình, còn lỗi tải image liên quan registry authentication, quyền repository, network hoặc image reference không tồn tại. Kiểm tra `image` sau nội suy và trạng thái `docker compose pull` trên đúng môi trường.

### Câu 5 — Nội suy trước hay sau merge?

File base ghi `environment.APP_MODE: base`. Override ghi `environment.APP_MODE: "${APP_MODE:-ci}"`. Biến `APP_MODE` không đặt.

**Hỏi:** `config` cuối cùng sẽ có giá trị nào?

**Đáp án:** `ci`. Compose nội suy giá trị trong từng file trước, sau đó file override ghi đè trường cùng tên trong mô hình khi merge.

### Checklist hoàn thành

- Tôi có thể giải thích ý nghĩa `${VAR}`, `:-`, `-`, `:?`, `?` và `$$`.
- Tôi biết cách xác định nguồn biến shell, `--env-file` và `.env` cùng quy tắc ưu tiên.
- Tôi phân biệt dữ liệu dùng để nội suy với `environment`/`env_file` trong container.
- Tôi dùng `config --quiet` cho validation, `config` để kiểm tra giá trị cuối, `--environment` và `--variables` để chẩn đoán.
- Tôi biết nội suy được xử lý theo **từng file trước merge** và các override có thể thay đổi kết quả.
- Tôi không để output `config`, `--environment` hoặc file biến lộ credential thật trong log/tài liệu chia sẻ.
- Tôi biết giới hạn của kiểm tra tĩnh và các bước runtime phải làm tiếp.

## Tài liệu tham khảo

- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — parse, resolve, render cấu hình và các cờ `--quiet`, `--environment`, `--variables`, `--format`.
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — nguồn biến, ưu tiên, cú pháp biểu thức và `.env`/`--env-file`.
- [Compose Specification — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/) — `${VAR}`, nội suy giá trị, escape `$$` và quy tắc nội suy trước merge.
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) — ưu tiên của `environment`, `env_file` và image `ENV` bên trong container.
- [Docker Docs — Set environment variables in containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/) — khác biệt giữa biến cấu hình và biến runtime.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — cách ghép file và giải quyết đường dẫn.
- [Docker Docs — Manage secrets securely](https://docs.docker.com/compose/how-tos/use-secrets/) — tránh đưa thông tin nhạy cảm vào biến và output cấu hình.
