# Tạo cấu hình từ template và xử lý biến môi trường của container

Một container Nginx thường phải chạy ở nhiều môi trường: máy phát triển, staging và production. Tên host, cổng backend, giới hạn upload và một số tham số vận hành có thể khác nhau giữa các môi trường. Nếu tạo một file cấu hình riêng cho từng môi trường, việc cập nhật dễ bị lệch và khó kiểm soát. Template cho phép giữ một cấu trúc Nginx thống nhất, sau đó render các giá trị cấu hình khi container khởi động.

Với Docker Official Image của Nginx, entrypoint có thể dùng `envsubst` để thay các biến môi trường trong file template. Ví dụ, `${NGINX_LISTEN_PORT}` được thay bằng cổng do container nhận. Những biến runtime của Nginx như `$host`, `$uri` và `$remote_addr` vẫn phải được giữ nguyên để Nginx đánh giá khi xử lý request. Vì vậy, cần kiểm soát chính xác biến nào được thay, kiểm tra giá trị đầu vào và xác minh file cấu hình sau khi render.

Bài thuộc chương **Triển khai** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Trọng tâm ở đây là **tạo cấu hình từ template và xử lý biến môi trường của container**.

Sau khi học, bạn có thể:

- Giải thích vì sao cấu hình template phù hợp với container image dùng ở nhiều môi trường.
- Phân biệt biến môi trường của container, biến template và biến runtime của Nginx.
- Dùng `envsubst` và cơ chế template của Docker Official Image.
- Giới hạn danh sách biến được thay bằng `NGINX_ENVSUBST_FILTER`.
- Đặt giá trị mặc định, kiểm tra hostname/cổng và tránh chèn directive ngoài ý muốn.
- Truyền cấu hình qua Docker Compose và Kubernetes ConfigMap.
- Quản lý TLS certificate và secret bằng file mount hoặc secret store.
- Kiểm tra cấu hình đã render bằng `nginx -t` trước khi phục vụ request.
- Cập nhật cấu hình đúng cách khi môi trường hoặc biến đầu vào thay đổi.

## 1. Vì sao cần template khi triển khai Nginx?

Cấu hình Nginx mô tả cách server lắng nghe, chọn virtual host, xử lý location, chuyển request tới upstream và áp dụng các giới hạn. Phần lớn cấu trúc này giống nhau giữa các môi trường; một số giá trị thay đổi theo nơi chạy.

### 1.1. Những giá trị thường thay đổi theo môi trường

| Giá trị | Development | Staging | Production |
| --- | --- | --- | --- |
| Server name | localhost | staging.example.test | api.example.com |
| Backend host | app | app-staging | api.internal |
| Backend port | 3000 | 3000 | 8080 |
| Listen port trong container | 8080 | 8080 | 8080 |
| Upload limit | 5m | 10m | 25m |
| Log level | debug hoặc info | warn | error hoặc warn |
| TLS certificate path | lab certificate | staging certificate | production certificate |

Đây là các ví dụ minh họa. Giá trị thực tế phải theo topology, chính sách và khả năng của backend.

### 1.2. Cấu hình tĩnh và cấu hình theo môi trường

Cấu hình tĩnh chứa mọi giá trị trực tiếp:

```nginx
server {
    listen 8080;
    server_name api.example.com;

    location / {
        proxy_pass http://api.internal:8080;
    }
}
```

Cấu hình template giữ lại các vị trí thay đổi:

```nginx
server {
    listen ${NGINX_LISTEN_PORT};
    server_name ${NGINX_SERVER_NAME};

    location / {
        proxy_pass http://${API_UPSTREAM_HOST}:${API_UPSTREAM_PORT};
    }
}
```

Khi container khởi động, một công cụ render thay placeholder bằng giá trị được cấp cho môi trường. File kết quả là cấu hình Nginx thông thường; Nginx không cần hiểu cú pháp template.

### 1.3. Lợi ích của một template dùng chung

- **Giảm sai lệch:** các môi trường dùng cùng cấu trúc server/location/upstream.
- **Dễ review:** thay đổi cấu trúc Nginx nằm trong version control; giá trị môi trường được cấp riêng.
- **Tái sử dụng image:** cùng một image có thể chạy với nhiều backend hoặc hostname.
- **Dễ kiểm tra:** có thể render và chạy `nginx -t` trước khi đưa traffic vào.
- **Triển khai nhất quán:** Compose, Kubernetes hoặc hệ thống orchestrator có thể cấp các giá trị cấu hình tương ứng.

Template không tự bảo đảm cấu hình an toàn. Giá trị đầu vào không hợp lệ vẫn có thể tạo ra cấu hình sai hoặc làm thay đổi ý nghĩa directive. Cần xác thực giá trị trước khi render.

### 1.4. Khi nào không cần template?

Nếu cấu hình hoàn toàn giống nhau ở mọi môi trường, một file Nginx tĩnh được đóng gói trong image có thể đơn giản và dễ kiểm soát hơn. Template phù hợp khi có một tập giá trị thay đổi có chủ đích; không nên biến toàn bộ file cấu hình thành một chuỗi placeholder chỉ để làm cho nó “động”.

## 2. Ba loại biến cần phân biệt

Lỗi phổ biến nhất khi dùng template Nginx là nhầm biến môi trường của container với biến request runtime của Nginx.

### 2.1. Biến môi trường của container

Container nhận biến môi trường từ Docker, Compose, Kubernetes hoặc runtime khác. Ví dụ:

- `NGINX_LISTEN_PORT=8080`
- `NGINX_SERVER_NAME=api.example.com`
- `API_UPSTREAM_HOST=api.internal`
- `API_UPSTREAM_PORT=8080`

Các biến này tồn tại trong môi trường của tiến trình entrypoint tại thời điểm container khởi động. Công cụ template đọc chúng và thay placeholder tương ứng trong file cấu hình.

### 2.2. Biến template

Biến template là placeholder mà công cụ render tìm và thay, ví dụ:

```text
listen ${NGINX_LISTEN_PORT};
server_name ${NGINX_SERVER_NAME};
proxy_pass http://${API_UPSTREAM_HOST}:${API_UPSTREAM_PORT};
```

Cú pháp `${NAME}` là dạng thường dùng với `envsubst`. Đây không phải cú pháp biến của Nginx. Sau khi render, placeholder phải biến mất khỏi file cấu hình đầu ra.

### 2.3. Biến runtime của Nginx

Nginx có biến riêng, được đánh giá khi xử lý request:

| Biến Nginx | Ý nghĩa |
| --- | --- |
| `$host` | Host của request theo thứ tự ưu tiên Nginx |
| `$uri` | URI hiện tại đã normalize |
| `$request_uri` | URI ban đầu, gồm query string |
| `$remote_addr` | Địa chỉ client mà Nginx nhìn thấy |
| `$scheme` | Scheme của request, thường là http hoặc https |
| `$request_method` | HTTP method |
| `$proxy_add_x_forwarded_for` | Giá trị X-Forwarded-For được nối với địa chỉ client |
| `$server_name` | Tên server đang xử lý request |

Các biến này phải còn trong cấu hình sau bước render. Ví dụ:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

Nếu template engine thay `$host` thành chuỗi rỗng, Nginx có thể khởi động với header sai hoặc báo lỗi cấu hình.

### 2.4. Nginx directive env không phải cơ chế thay template

Nginx có directive `env` ở main context:

```nginx
env TZ;
env APP_MODE;
```

Directive này giữ lại hoặc thiết lập biến môi trường để Nginx và một số module có thể sử dụng. Nginx mặc định loại bỏ phần lớn biến môi trường được kế thừa từ tiến trình cha, ngoại trừ `TZ`. `env APP_MODE;` không có nghĩa là các directive khác có thể viết `listen $APP_PORT;` để tự đọc biến môi trường.

Muốn đưa giá trị môi trường vào cấu hình directive, hãy render file trước khi Nginx đọc nó, hoặc dùng cơ chế cấu hình/module được thiết kế riêng cho mục đích đó. Tham khảo tài liệu `env` của Nginx ở phần cuối bài.

### 2.5. Bảng so sánh nhanh

| Loại | Ví dụ | Ai xử lý? | Thời điểm |
| --- | --- | --- | --- |
| Container environment | `API_UPSTREAM_HOST=api` | Docker/Compose/Kubernetes/runtime | Khi tạo container/pod |
| Template placeholder | `${API_UPSTREAM_HOST}` | `envsubst` hoặc template renderer | Trước khi Nginx start |
| Nginx runtime variable | `$host`, `$uri` | Nginx và module tương ứng | Khi xử lý request |
| Nginx env directive | `env TZ;` | Nginx main process/module | Khi Nginx khởi tạo |

Giữ ranh giới rõ ràng giữa ba loại giúp tránh lỗi biến bị thay nhầm và giúp biết cần khởi động lại tầng nào khi giá trị thay đổi.

## 3. Cơ chế envsubst trong Docker Official Image

Docker Official Image của Nginx cung cấp một quy trình xử lý template khi khởi động. Cơ chế này hữu ích khi muốn dùng cùng image nhưng cấp hostname, backend hoặc port khác nhau ở từng môi trường.

### 3.1. Thư mục template và thư mục output mặc định

Theo tài liệu Docker Official Image:

- Thư mục template mặc định: `/etc/nginx/templates`.
- Hậu tố template mặc định: `.template`.
- Thư mục output mặc định: `/etc/nginx/conf.d`.
- File đầu ra giữ tên tương đối nhưng bỏ hậu tố `.template`.

Ví dụ:

```text
/etc/nginx/templates/default.conf.template
                 |
                 | envsubst
                 v
/etc/nginx/conf.d/default.conf
```

Thư mục `/etc/nginx/conf.d` thường được `nginx.conf` include trong context `http`. Vì vậy, file đầu ra phải chứa các directive đúng với context được include, thường là các block `server`.

### 3.2. Ví dụ template đầu tiên

Tạo file `templates/default.conf.template`:

```nginx
upstream app_backend {
    server ${API_UPSTREAM_HOST}:${API_UPSTREAM_PORT};
    keepalive 32;
}

server {
    listen ${NGINX_LISTEN_PORT};
    server_name ${NGINX_SERVER_NAME};

    client_max_body_size ${NGINX_CLIENT_MAX_BODY_SIZE};

    location / {
        proxy_pass http://app_backend;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location = /healthz {
        access_log off;
        return 200 "ok\n";
    }
}
```

Bốn placeholder đầu là giá trị môi trường. Những biến `$host`, `$remote_addr`, `$proxy_add_x_forwarded_for` và `$scheme` là biến runtime Nginx, phải còn nguyên trong file kết quả.

### 3.3. Các biến điều khiển template của image

Docker Official Image hỗ trợ các biến cấu hình quy trình envsubst:

| Biến | Mặc định | Công dụng |
| --- | --- | --- |
| `NGINX_ENVSUBST_TEMPLATE_DIR` | `/etc/nginx/templates` | Thư mục chứa template |
| `NGINX_ENVSUBST_TEMPLATE_SUFFIX` | `.template` | Hậu tố file được xử lý |
| `NGINX_ENVSUBST_OUTPUT_DIR` | `/etc/nginx/conf.d` | Thư mục ghi file đã render |
| `NGINX_ENVSUBST_FILTER` | Chuỗi rỗng | Regex lọc tên biến môi trường được phép thay |

Nếu thư mục template không tồn tại, script xử lý template không làm gì. Thư mục output phải writable bởi user chạy container. Nếu container chạy read-only, cần bố trí volume hoặc tmpfs writable cho output directory và các đường dẫn runtime khác mà Nginx cần ghi.

### 3.4. Giới hạn biến được thay bằng NGINX_ENVSUBST_FILTER

Đây là cấu hình quan trọng để giữ các biến runtime của Nginx. Khi filter rỗng, script image có thể đưa tất cả tên biến môi trường hiện có vào danh sách thay thế. Nếu môi trường vô tình có biến tên `host`, `uri` hoặc `scheme`, placeholder tương ứng trong template có thể bị thay mất.

Đặt filter theo allowlist tên biến:

```yaml
environment:
  NGINX_ENVSUBST_FILTER: "^(NGINX_LISTEN_PORT|NGINX_SERVER_NAME|NGINX_CLIENT_MAX_BODY_SIZE|API_UPSTREAM_HOST|API_UPSTREAM_PORT)$"
```

Regex có `^` và `$` để khớp toàn bộ tên biến. Hãy chỉ đưa các biến cấu hình dự kiến vào danh sách; không dùng filter rộng như `.*` nếu không cần.

### 3.5. Vì sao không nên chạy envsubst không giới hạn?

Giả sử container có các biến `HOST`, `URI` hoặc `SCHEME` do một ứng dụng khác đưa vào. Nếu template dùng `$host`, `$uri` hoặc `$scheme` và renderer thay mọi biến môi trường trùng tên, biến Nginx sẽ bị thay bằng giá trị môi trường.

Một allowlist rõ ràng làm cho ý định của template dễ review hơn:

- Chỉ placeholder cấu hình có tên riêng như `NGINX_...` hoặc `API_...` được thay.
- Các biến runtime Nginx không nằm trong allowlist nên được giữ lại.
- Biến mới được thêm vào môi trường không tự động trở thành placeholder được phép.

### 3.6. envsubst không hỗ trợ shell default expression

`envsubst` thay biến theo tên; không thực thi đầy đủ cú pháp shell parameter expansion. Không dựa vào dạng sau để đặt default trong template:

```nginx
listen ${NGINX_LISTEN_PORT:-8080};
```

Hãy cấp giá trị mặc định từ Compose, manifest hoặc script kiểm tra môi trường trước khi render. Nhờ đó, template chỉ cần dùng placeholder đơn giản như `${NGINX_LISTEN_PORT}`.

### 3.7. Các file stream template

Docker Official Image còn hỗ trợ hậu tố và thư mục riêng cho stream template. Quy trình này dành cho cấu hình TCP/UDP trong context `stream`, có biến môi trường riêng để chọn template/output directory. Chỉ dùng khi image/version đang triển khai có script hỗ trợ và `nginx.conf` có hoặc có thể thêm block `stream` phù hợp.

Không đặt directive `stream` trong file được include bên trong context `http`; context của directive phải khớp vị trí include.

## 4. Xây dựng Docker image và Compose

Một quy trình dễ kiểm soát là đóng gói template trong image hoặc mount template read-only, sau đó cấp biến môi trường ở thời điểm tạo container.

### 4.1. Cấu trúc thư mục ví dụ

```text
nginx-deploy/
├── compose.yaml
├── .env
└── templates/
    └── default.conf.template
```

Giữ template trong version control. File .env chứa giá trị môi trường cho Compose, không nên chứa credential production hoặc private key.

### 4.2. Ví dụ compose.yaml

```yaml
services:
  app:
    image: example/api:1.4.0
    expose:
      - "3000"

  proxy:
    image: nginx:stable
    ports:
      - "8080:8080"
    depends_on:
      - app
    environment:
      NGINX_LISTEN_PORT: "8080"
      NGINX_SERVER_NAME: ${NGINX_SERVER_NAME:-localhost}
      NGINX_CLIENT_MAX_BODY_SIZE: ${NGINX_CLIENT_MAX_BODY_SIZE:-10m}
      API_UPSTREAM_HOST: app
      API_UPSTREAM_PORT: "3000"
      NGINX_ENVSUBST_FILTER: "^(NGINX_LISTEN_PORT|NGINX_SERVER_NAME|NGINX_CLIENT_MAX_BODY_SIZE|API_UPSTREAM_HOST|API_UPSTREAM_PORT)$"
    volumes:
      - ./templates:/etc/nginx/templates:ro
```

Hai service app và proxy nằm trong cùng Compose network mặc định; Nginx có thể phân giải tên service app. depends_on xác định thứ tự khởi động container nhưng không tự bảo đảm ứng dụng đã sẵn sàng nhận request. Nếu backend cần readiness, hãy dùng healthcheck và chính sách chờ/retry phù hợp.

Tag nginx:stable minh họa cách khai báo image. Production nên pin version cụ thể hoặc digest đã được kiểm thử để tránh một lần pull image mới làm thay đổi hành vi.

### 4.3. Phân biệt .env, env_file và environment

Docker Compose có ba khái niệm dễ nhầm:

- File .env ở project directory thường cung cấp giá trị để Compose nội suy biểu thức `${VAR}` trong compose.yaml.
- environment: khai báo biến được đưa vào môi trường container.
- env_file: đọc file và đưa các biến trong đó vào môi trường container.

Ví dụ .env:

```dotenv
NGINX_SERVER_NAME=staging.example.test
NGINX_CLIENT_MAX_BODY_SIZE=20m
```

Compose dùng hai giá trị này trong phần environment. Chỉ tạo .env không có nghĩa mọi biến trong file sẽ tự xuất hiện trong container; cần tham chiếu chúng qua environment hoặc dùng env_file.

### 4.4. Khởi động và kiểm tra cấu hình đã render

Chạy:

```bash
docker compose config
docker compose up -d
docker compose logs proxy
docker compose exec proxy nginx -t
docker compose exec proxy nginx -T
```

docker compose config hiển thị cấu hình Compose sau nội suy, nên không đưa secret vào biến Compose nếu không muốn chúng xuất hiện ở output. nginx -t kiểm tra syntax và mở các file được tham chiếu. nginx -T in toàn bộ cấu hình đã include; chỉ dùng trong terminal có quyền phù hợp vì output có thể chứa giá trị nhạy cảm nếu ai đó đã nhúng secret vào cấu hình.

Có thể gửi request thử:

```bash
curl -i http://127.0.0.1:8080/healthz
curl -i -H 'Host: staging.example.test' http://127.0.0.1:8080/
```

### 4.5. Mount template read-only, output phải ghi được

Mount template với :ro giúp container không sửa file nguồn. Tuy nhiên, script envsubst cần ghi file kết quả vào output directory. Nếu mount cả /etc/nginx read-only hoặc chạy container với root filesystem read-only mà không cấp vùng writable, bước render có thể thất bại.

Nếu cần read-only filesystem, hãy mount output directory writable hoặc tmpfs phù hợp; đồng thời cấp các thư mục runtime mà Nginx cần như PID, cache và temporary paths. Kiểm tra quyền theo user thực tế của image, đặc biệt với image unprivileged.

### 4.6. Template trong image hay bind mount?

| Cách | Phù hợp khi | Lưu ý |
| --- | --- | --- |
| COPY template vào image | Template là một phần của release | Thay template cần build và phát hành image mới |
| Bind mount read-only | Phát triển hoặc môi trường quản lý config riêng | Phải quản lý version và quyền file trên host |
| ConfigMap mount | Kubernetes hoặc môi trường orchestration | Cập nhật ConfigMap không đảm bảo Nginx tự render/reload |
| Volume/template artifact | Pipeline cung cấp config đã version hóa | Phải bảo đảm tương thích với image và release |

Với production, nên biết chính xác template version nào đã tạo ra file Nginx đang chạy. Có thể gắn image tag, release ID hoặc config checksum vào log khởi động mà không đưa secret vào log.

## 5. Đặt default và xác thực giá trị trước khi render

envsubst thay chuỗi; nó không kiểm tra hostname, port hay cú pháp Nginx. Nếu giá trị đầu vào chứa ký tự điều khiển cấu hình, nội dung được thay có thể làm thay đổi directive hoặc tạo cấu hình không hợp lệ.

### 5.1. Vì sao phải xác thực?

Giả sử template có:

```nginx
server_name ${NGINX_SERVER_NAME};
```

Giá trị bình thường là api.example.com. Nếu một nguồn cấu hình không đáng tin cậy đưa vào giá trị có dấu chấm phẩy, dấu ngoặc nhọn hoặc newline, kết quả render có thể chèn thêm directive vào file cấu hình.

Không đưa dữ liệu do người dùng cuối kiểm soát trực tiếp vào biến template. Các giá trị này phải đến từ cấu hình deployment đã được review và phải được kiểm tra theo định dạng dự kiến.

### 5.2. Dùng .envsh để đặt default trước bước envsubst

Docker Official Image chạy các script trong /docker-entrypoint.d/ theo thứ tự tên. File có hậu tố .envsh được source vào tiến trình entrypoint; biến được export trong file có thể được các script tiếp theo sử dụng. Đặt file kiểm tra trước script 20-envsubst-on-templates.sh, ví dụ 10-validate-env.envsh.

Ví dụ:

```sh
#!/bin/sh
set -eu

NGINX_LISTEN_PORT="${NGINX_LISTEN_PORT:-8080}"
NGINX_SERVER_NAME="${NGINX_SERVER_NAME:-localhost}"
API_UPSTREAM_HOST="${API_UPSTREAM_HOST:-app}"
API_UPSTREAM_PORT="${API_UPSTREAM_PORT:-3000}"
NGINX_CLIENT_MAX_BODY_SIZE="${NGINX_CLIENT_MAX_BODY_SIZE:-10m}"

export NGINX_LISTEN_PORT
export NGINX_SERVER_NAME
export API_UPSTREAM_HOST
export API_UPSTREAM_PORT
export NGINX_CLIENT_MAX_BODY_SIZE

case "$NGINX_LISTEN_PORT" in
    ''|*[!0-9]*)
        echo "NGINX_LISTEN_PORT must be numeric" >&2
        exit 1
        ;;
esac

if [ "$NGINX_LISTEN_PORT" -lt 1 ] || [ "$NGINX_LISTEN_PORT" -gt 65535 ]; then
    echo "NGINX_LISTEN_PORT must be between 1 and 65535" >&2
    exit 1
fi

case "$API_UPSTREAM_PORT" in
    ''|*[!0-9]*)
        echo "API_UPSTREAM_PORT must be numeric" >&2
        exit 1
        ;;
esac

if [ "$API_UPSTREAM_PORT" -lt 1 ] || [ "$API_UPSTREAM_PORT" -gt 65535 ]; then
    echo "API_UPSTREAM_PORT must be between 1 and 65535" >&2
    exit 1
fi

if ! printf '%s\n' "$NGINX_CLIENT_MAX_BODY_SIZE" | grep -Eq '^[0-9]+([kKmMgG])?$'; then
    echo "NGINX_CLIENT_MAX_BODY_SIZE must be a number with an optional k, m, or g suffix" >&2
    exit 1
fi

case "$NGINX_SERVER_NAME" in
    ''|*[!A-Za-z0-9.-]*)
        echo "NGINX_SERVER_NAME contains unsupported characters" >&2
        exit 1
        ;;
esac

case "$API_UPSTREAM_HOST" in
    ''|*[!A-Za-z0-9.-]*)
        echo "API_UPSTREAM_HOST contains unsupported characters" >&2
        exit 1
        ;;
esac
```

Script này đặt default và giới hạn hostname vào tập ký tự chữ/số/dấu chấm/dấu gạch ngang, port vào khoảng 1–65535. Nếu có thêm biến như upload size, log level hoặc TLS path, hãy xác định allowlist và quy tắc kiểm tra riêng. Cuối cùng vẫn phải chạy nginx -t vì kiểm tra chuỗi không thay thế parser của Nginx.

### 5.3. Vì sao dùng .envsh thay vì .sh?

Entrypoint chính thức xử lý hai loại file khác nhau:

- File .envsh được source vào shell hiện tại.
- File .sh được chạy như tiến trình con riêng.

Nếu script .sh export một biến, biến đó không tự động tồn tại trong tiến trình entrypoint khi script kết thúc. Vì vậy, dùng .envsh cho bước thiết lập default/biến cần được 20-envsubst-on-templates.sh kế thừa. Script .envsh phải có quyền executable theo quy tắc của image.

### 5.4. Xác thực thêm các giá trị cấu hình

Một số quy tắc nên áp dụng:

| Biến | Quy tắc gợi ý |
| --- | --- |
| NGINX_LISTEN_PORT | Chỉ số nguyên 1–65535 |
| API_UPSTREAM_PORT | Chỉ số nguyên 1–65535 |
| NGINX_SERVER_NAME | Hostname trong allowlist; không nhận dấu cách, ;, {, } hoặc newline |
| API_UPSTREAM_HOST | DNS/service name theo quy ước môi trường; không nhận cú pháp directive |
| NGINX_CLIENT_MAX_BODY_SIZE | Chỉ nhận dạng kích thước được Nginx hỗ trợ như 10m; kiểm tra bằng nginx -t |
| NGINX_LOG_LEVEL | Chọn từ allowlist như error, warn, notice, info |
| TLS file path | Đường dẫn cố định hoặc nằm trong thư mục mount được kiểm soát |

Nếu có thể, dùng giá trị cố định trong template cho những directive không cần thay đổi. Mỗi placeholder bổ sung làm tăng số đầu vào cần validate và số trạng thái có thể xảy ra.

### 5.5. Không dùng envsubst làm bộ escape Nginx

envsubst không biết một giá trị đang được chèn vào hostname, quoted string, path hay directive. Nó không tự quote/escape dấu cách, dấu chấm phẩy, dấu ngoặc nhọn hoặc newline theo cú pháp Nginx.

Do đó:

- Chỉ dùng biến cho các giá trị có định dạng đơn giản, đã xác thực.
- Không đưa nội dung tự do của người dùng vào template.
- Không chèn nhiều directive từ một biến duy nhất.
- Với chuỗi phức tạp, tạo file cấu hình bằng chương trình biết cú pháp/escaping hoặc giữ giá trị cố định trong file được review.
- Luôn kiểm tra file đầu ra bằng nginx -t trước khi start/reload.

### 5.6. Xử lý giá trị thiếu

Nếu một biến bắt buộc không có default, hãy dừng entrypoint với thông báo ngắn và rõ. Không để placeholder chưa thay thế lọt tới Nginx. Có thể thêm bước kiểm tra output tìm ${ hoặc các placeholder dự kiến còn sót, nhưng tránh in toàn bộ giá trị biến ra log.

## 6. Quản lý secret và file cấu hình được sinh

Không phải mọi giá trị môi trường đều là secret. Hostname, listen port và tên service thường là cấu hình thông thường. Password, API key, private key, session secret và token cần được quản lý theo cơ chế secret.

### 6.1. Không nhúng secret vào template hoặc file cấu hình sinh

Tránh các mẫu sau:

```nginx
# Không nên:
proxy_set_header Authorization "Bearer ${UPSTREAM_API_TOKEN}";
proxy_set_header X-API-Key "${UPSTREAM_API_KEY}";
```

Khi render, secret có thể xuất hiện trong file cấu hình trên filesystem. File có thể bị đọc bởi người có quyền vào container, bị copy trong image/volume, hiển thị qua nginx -T, được thu thập vào support bundle hoặc tồn tại sau khi biến môi trường đã thay đổi.

Template nên chứa đường dẫn tới file credential được mount, nếu Nginx thực sự cần đọc file đó. Nội dung secret nên được cung cấp qua Docker/Kubernetes secret mechanism hoặc secret manager.

### 6.2. Biến môi trường không phải secret store

Biến môi trường tiện lợi cho cấu hình, nhưng không nên xem là kho bí mật. Chúng có thể xuất hiện trong docker inspect, thông tin cấu hình Compose, metadata của workload, process environment hoặc log debug.

Không dùng environment: cho private key, password hoặc token dài hạn nếu nền tảng có cơ chế secret/file mount phù hợp. Nếu một ứng dụng buộc phải nhận secret qua environment, giới hạn quyền quản trị runtime, không dump env, không log biến và lên kế hoạch rotation.

### 6.3. Docker Compose secrets

Ví dụ:

```yaml
services:
  proxy:
    image: nginx:stable
    secrets:
      - upstream_token
    volumes:
      - ./templates:/etc/nginx/templates:ro

secrets:
  upstream_token:
    file: ./secrets/upstream_token.txt
```

Secret được mount dưới /run/secrets/upstream_token trong container theo cơ chế Compose. Cấu hình Nginx có thể tham chiếu file nếu directive/module hỗ trợ file đó. Không đọc secret rồi ghép nội dung vào template hoặc ghi ra log.

Trong môi trường Docker Compose đơn máy, cần hiểu cơ chế bảo vệ secret và quyền truy cập file của nền tảng triển khai. Không commit file secret vào repository; chỉ commit cấu trúc tên secret và hướng dẫn cấp secret qua kênh được quản lý.

### 6.4. TLS certificate và private key

Nginx thường cần đường dẫn certificate/key trong cấu hình:

```nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
}
```

Template có thể giữ đường dẫn cố định nếu mọi môi trường mount cùng vị trí. Certificate và private key được mount read-only vào container; không đưa nội dung PEM vào biến môi trường hoặc file template. Giới hạn quyền đọc private key cho user/process cần thiết.

### 6.5. Kubernetes ConfigMap và Secret

Dùng ConfigMap cho template và giá trị cấu hình không nhạy cảm; dùng Secret cho credential và private key. Ví dụ Deployment rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-proxy
spec:
  replicas: 2
  selector:
    matchLabels:
      app: nginx-proxy
  template:
    metadata:
      labels:
        app: nginx-proxy
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          env:
            - name: NGINX_SERVER_NAME
              valueFrom:
                configMapKeyRef:
                  name: nginx-settings
                  key: server-name
            - name: NGINX_LISTEN_PORT
              value: "8080"
            - name: API_UPSTREAM_HOST
              value: "api-service"
            - name: API_UPSTREAM_PORT
              value: "3000"
            - name: NGINX_ENVSUBST_FILTER
              value: "^(NGINX_SERVER_NAME|NGINX_LISTEN_PORT|API_UPSTREAM_HOST|API_UPSTREAM_PORT)$"
          volumeMounts:
            - name: templates
              mountPath: /etc/nginx/templates
              readOnly: true
            - name: tls
              mountPath: /etc/nginx/tls
              readOnly: true
      volumes:
        - name: templates
          configMap:
            name: nginx-template
        - name: tls
          secret:
            secretName: nginx-tls
            defaultMode: 0440
```

Tên ConfigMap/Secret và image là ví dụ. Service DNS api-service phải tồn tại trong namespace phù hợp và port phải khớp Service/Pod. Với workload chạy non-root, kiểm tra runAsUser, runAsGroup, fsGroup và quyền file secret để Nginx đọc được private key mà không mở rộng quyền không cần thiết.

Kubernetes Secret lưu dữ liệu theo dạng base64 trong manifest/API; base64 không phải mã hóa. Production cần bật encryption at rest cho Secret trong datastore của cluster, giới hạn RBAC, bảo vệ backup và cân nhắc external secret manager khi phù hợp.

### 6.6. Cập nhật ConfigMap/Secret không tự render lại cấu hình

Environment variables được nạp khi container được tạo. Thay đổi ConfigMap/Secret dùng làm biến môi trường không cập nhật môi trường của tiến trình đang chạy; cần tạo pod/container mới.

Volume mount từ ConfigMap có thể được cập nhật theo cơ chế của Kubernetes, nhưng script envsubst chỉ chạy ở thời điểm entrypoint khởi động. File template thay đổi không tự làm file output được render lại và cũng không tự reload Nginx. Dùng rollout restart hoặc cơ chế controller/checksum để tạo pod mới sau khi config thay đổi.

Secret volume có thể được cập nhật theo cơ chế của nền tảng, nhưng Nginx vẫn có thể cần reload để nạp certificate/key mới. Thiết kế rollout phải xét cả nội dung file, quyền file và thời điểm reload.

## 7. Kiểm tra file render và khởi động Nginx an toàn

Render thành công không có nghĩa cấu hình đúng. Cần xác minh output, đường dẫn certificate, upstream và context directive trước khi tiến trình Nginx nhận traffic.

### 7.1. Kiểm tra cấu hình sau envsubst

Sau khi image render template, chạy:

```bash
nginx -t
```

Nginx kiểm tra cú pháp và thử mở các file được tham chiếu. Nếu không hợp lệ, tiến trình khởi động phải thất bại để orchestrator có thể đánh dấu container/pod không sẵn sàng.

### 7.2. Thêm bước kiểm tra sau envsubst

Với Docker Official Image, có thể thêm script 90-nginx-config-test.sh vào /docker-entrypoint.d/ để chạy sau 20-envsubst-on-templates.sh:

```sh
#!/bin/sh
set -eu

nginx -t
```

Đảm bảo script executable. Entrypoint chính thức xử lý script theo thứ tự tên; đặt số thứ tự 90 để bước kiểm tra chạy sau template generation. Kiểm tra lại behavior khi đổi base image hoặc custom entrypoint vì thứ tự script là chi tiết triển khai của image.

### 7.3. Không dump config có thể chứa secret

nginx -T hữu ích để xem toàn bộ cấu hình sau include. Nhưng output được ghi ra terminal và có thể bị thu thập trong CI log, shell history hoặc support bundle. Không nhúng secret vào file cấu hình; khi cần dùng nginx -T, giới hạn quyền xem output và không lưu vào artifact công khai.

Có thể kiểm tra placeholder còn sót bằng cách tìm các tên biến template dự kiến trong file output, nhưng không in giá trị môi trường ra log. Nếu cần debug, chỉ in tên biến thiếu và file template tương ứng.

### 7.4. Kiểm tra kết nối tới upstream

nginx -t không chứng minh backend đang phục vụ. Sau khi container khởi động, kiểm tra:

- DNS/service name phân giải được từ network của container.
- Port upstream đang listen và network policy cho phép kết nối.
- Backend health/readiness đã đạt.
- Virtual host và Host header tới backend đúng.
- Health endpoint trả status mong đợi.
- TLS verification và certificate chain hợp lệ nếu proxy tới upstream qua HTTPS.

Dùng curl từ container hoặc một debug container trong cùng network để kiểm tra đường đi. Không in header Authorization hoặc cookie khi chạy lệnh debug.

### 7.5. Cập nhật cấu hình: render, test rồi reload

Với quy trình tự quản lý template, thứ tự an toàn là:

1. Nhận cấu hình đầu vào đã được kiểm soát.
2. Render template vào file tạm trong cùng filesystem.
3. Kiểm tra placeholder bắt buộc đã được thay.
4. Chạy nginx -t với file/cấu hình mới.
5. Nếu PASS, thay file đích theo cách atomic.
6. Gửi nginx -s reload hoặc tín hiệu reload tới đúng instance.
7. Kiểm tra log và health endpoint sau reload.
8. Nếu thất bại, giữ cấu hình cũ và rollback.

Docker Official Image mặc định render khi khởi động container; việc chạy nginx -s reload chỉ đọc lại file cấu hình hiện tại, không tự chạy lại envsubst. Nếu biến môi trường thay đổi, hãy recreate container/pod hoặc tự triển khai một bước render rõ ràng trước khi reload.

### 7.6. Dùng file tạm và thay thế atomic

Với custom renderer, có thể ghi file tạm rồi rename trong cùng filesystem sau khi validate. Không ghi đè file cấu hình đang chạy từng phần, vì Nginx hoặc một tiến trình khác có thể đọc khi nội dung chưa hoàn chỉnh.

Không dùng sed/shell string replacement tùy tiện trên file cấu hình production nếu không có quy tắc escaping và kiểm thử. Dùng template renderer có allowlist, validate giá trị và giữ artifact đã render để có thể so sánh/rollback theo quy trình.

### 7.7. Reload hay recreate container?

| Thay đổi | Cách áp dụng |
| --- | --- |
| Thay đổi file .conf đã render | nginx -t rồi reload Nginx |
| Thay đổi biến môi trường container | Recreate container/pod để nạp environment mới và render lại |
| Thay đổi template nhưng mount live | Chạy lại renderer, test, rồi reload; hoặc recreate container |
| Thay đổi image/template đóng gói | Build/pull image mới và rollout |
| Thay đổi certificate file mount | Kiểm tra quyền/chain, rồi reload Nginx khi file mới đã sẵn sàng |
| Thay đổi Secret/ConfigMap dùng làm environment | Rollout container/pod mới |

Không restart Nginx liên tục để “thử” cấu hình. Kiểm tra file, chạy test, rồi mới reload/recreate theo đúng lớp thay đổi.

## 8. DNS và upstream trong môi trường container

Template thường nhận tên service làm upstream host, ví dụ app trong Compose hoặc api-service trong Kubernetes. Cần hiểu thời điểm Nginx phân giải DNS và cách service discovery của nền tảng hoạt động.

### 8.1. Dùng service name thay IP cố định

Ví dụ:

```nginx
upstream app_backend {
    server app:3000;
}
```

Tên app được Docker Compose phân giải trong network nội bộ. Không nên ghi IP container tĩnh vì IP có thể đổi khi container được recreate.

Trong Kubernetes, Service DNS thường ổn định hơn IP Pod. Cấu hình Nginx trỏ tới Service name và port mà Service công bố.

### 8.2. DNS resolution không nhất thiết tự cập nhật ở mọi cấu hình

Một hostname đặt trong upstream server có thể được Nginx phân giải tại thời điểm load cấu hình. Nếu địa chỉ backend thay đổi, không phải mọi cấu hình Nginx đều tự động phân giải lại ngay. Hành vi phụ thuộc directive, phiên bản và resolver configuration.

Các cách xử lý gồm:

- Dùng DNS/service name ổn định của orchestrator.
- Recreate/reload Nginx khi endpoint backend thay đổi nếu cấu hình phân giải tại lúc load.
- Dùng resolver và cơ chế dynamic upstream phù hợp với phiên bản Nginx đang chạy.
- Theo dõi lỗi DNS/upstream và readiness sau rollout.

Không thay service name bằng IP tĩnh chỉ để xử lý lỗi phân giải nhất thời.

### 8.3. Ví dụ resolver khi dùng hostname động

Với Nginx open source từ phiên bản 1.27.3, có thể dùng resolver và tham số resolve trong upstream server để theo dõi thay đổi địa chỉ DNS mà không cần restart Nginx. Ví dụ:

```nginx
http {
    resolver 127.0.0.11 valid=10s;
    resolver_timeout 5s;

    upstream app_backend {
        zone app_backend 64k;
        server app:3000 resolve;
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

127.0.0.11 là địa chỉ DNS thường dùng trong Docker Engine network; không áp dụng mặc định cho Kubernetes hoặc mọi runtime. Kubernetes thường dùng địa chỉ DNS service IP trong cluster. Tham số resolve trước Nginx 1.27.3 chỉ có trong commercial subscription; kiểm tra phiên bản và edition đang chạy.

Nếu không cần cập nhật endpoint động, một rollout/reload có kiểm soát thường đơn giản hơn.

## 9. Lab: render template trong Docker và kiểm tra biến runtime

Lab dựng Nginx container trên loopback, tạo template dùng biến môi trường và biến runtime Nginx, sau đó xác minh file đầu ra. Chỉ dùng giá trị thử nghiệm; không đưa secret thật vào môi trường.

Lab cần Docker Engine và Docker Compose plugin.

### 9.1. Tạo thư mục

```bash
mkdir -p nginx-template-lab/templates
cd nginx-template-lab
```

Tạo file templates/default.conf.template:

```nginx
server {
    listen ${NGINX_LISTEN_PORT};
    server_name ${NGINX_SERVER_NAME};

    location / {
        default_type text/plain;
        return 200 "server=$server_name host=$host uri=$uri\n";
    }
}
```

Template có hai placeholder môi trường và ba biến runtime Nginx trong response body.

### 9.2. Tạo compose.yaml

```yaml
services:
  proxy:
    image: nginx:stable
    ports:
      - "18088:8080"
    environment:
      NGINX_LISTEN_PORT: "8080"
      NGINX_SERVER_NAME: lab.example.test
      NGINX_ENVSUBST_FILTER: "^(NGINX_LISTEN_PORT|NGINX_SERVER_NAME)$"
    volumes:
      - ./templates:/etc/nginx/templates:ro
```

Cổng host là 18088; cổng Nginx trong container là 8080. Filter chỉ cho phép thay hai biến template.

### 9.3. Khởi động và kiểm tra

```bash
docker compose config
docker compose up -d
docker compose logs proxy
docker compose exec proxy nginx -t
```

Kiểm tra file đã render:

```bash
docker compose exec proxy cat /etc/nginx/conf.d/default.conf
```

Kết quả cần có listen 8080; và server_name lab.example.test;. Các biến $server_name, $host và $uri phải còn nguyên.

### 9.4. Gửi request

```bash
curl -i -H 'Host: lab.example.test' http://127.0.0.1:18088/
```

Response body phải cho thấy Nginx đã đánh giá biến runtime, ví dụ server=lab.example.test, host=lab.example.test và uri=/.

### 9.5. Kiểm tra filter bảo vệ biến runtime

Để minh họa lỗi thay nhầm, thêm một biến môi trường tên host vào Compose và bỏ filter hoặc nới filter quá rộng. Render lại trong một container thử nghiệm mới. Nếu host được đưa vào danh sách thay, placeholder $host có thể bị thay thành giá trị environment.

Khôi phục filter allowlist, recreate container và xác nhận $host lại còn nguyên. Không làm thử nghiệm này trên container production.

### 9.6. Thử giá trị không hợp lệ

Thử đặt NGINX_LISTEN_PORT thành một chuỗi không phải số. Với script validate ở mục 5, entrypoint phải dừng trước khi envsubst chạy. Nếu không có bước validate, nginx -t thường phát hiện listen directive sai và container không khởi động bình thường.

Thử thêm hostname chứa dấu chấm phẩy hoặc dấu cách; script allowlist phải từ chối. Không thử bằng credential hoặc dữ liệu nhạy cảm.

### 9.7. Dừng lab

```bash
docker compose down
```

Chỉ xóa thư mục lab sau khi xác nhận đúng đường dẫn và không còn file cần giữ.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Template không được render | Sai thư mục, hậu tố hoặc không dùng Docker Official Image entrypoint | Kiểm tra /etc/nginx/templates, suffix và image |
| File output không xuất hiện | Output directory không writable hoặc không có template phù hợp | Kiểm tra NGINX_ENVSUBST_OUTPUT_DIR và quyền user; entrypoint có thể log lỗi rồi bỏ qua bước render |
| Placeholder ${VAR} còn nguyên | Biến không có trong environment hoặc filter không khớp | Kiểm tra tên biến, Compose environment và filter regex |
| $host hoặc $uri biến mất | Filter quá rộng hoặc có environment variable trùng tên | Giới hạn NGINX_ENVSUBST_FILTER theo allowlist |
| Giá trị default không hoạt động | Dùng ${VAR:-default} trực tiếp với envsubst | Đặt default trong Compose, manifest hoặc .envsh |
| Nginx báo unknown variable | Placeholder chưa render hoặc biến runtime không tồn tại trong context | Đọc dòng lỗi và kiểm tra file output |
| Nginx báo invalid number of arguments | Giá trị có dấu cách hoặc ký tự phân tách directive | Validate input và không chèn dữ liệu tự do |
| Nginx báo unexpected } hoặc directive | Giá trị đầu vào chèn ký tự cấu trúc | Chỉ cho phép hostname/port theo allowlist |
| Container restart liên tục | nginx -t thất bại hoặc upstream/file được tham chiếu không hợp lệ | Đọc stderr/log entrypoint và kiểm tra output |
| Compose có biến nhưng container không thấy | .env chỉ dùng nội suy, chưa đưa biến qua environment/env_file | Kiểm tra cấu hình container đã tạo |
| Backend không resolve | Service name sai, khác network/namespace hoặc DNS chưa sẵn sàng | Kiểm tra DNS từ network container và service discovery |
| Đổi biến môi trường nhưng Nginx không đổi | Environment chỉ nạp lúc tạo container; envsubst chỉ chạy lúc start | Recreate container/pod để render lại |
| Đổi template mount nhưng output cũ | Template không tự trigger renderer | Render lại, test, reload hoặc recreate |
| Read-only filesystem làm entrypoint lỗi | Output directory hoặc runtime path không writable | Cấp volume/tmpfs writable đúng vị trí |
| TLS key permission denied | User Nginx không đọc được secret volume | Kiểm tra owner, mode, fsGroup và mount |
| nginx -T làm lộ giá trị | Secret bị nhúng trong config hoặc output bị thu thập | Không render secret vào config; hạn chế quyền xem |
| Template custom không chạy | CMD/ENTRYPOINT bỏ qua Docker entrypoint | Kiểm tra image entrypoint và thứ tự script |
| Xuất hiện hai default virtual host | File mặc định trong conf.d vẫn được include cùng file render có tên khác | Kiểm tra tất cả file *.conf trong /etc/nginx/conf.d và chủ động thay thế hoặc loại cấu hình mặc định không còn dùng |
| Cập nhật ConfigMap không áp dụng | Environment không cập nhật trong pod đang chạy hoặc renderer chỉ chạy lúc start | Rollout restart và xác nhận config mới |

### 10.1. Trình tự chẩn đoán

1. Xác nhận image đang dùng có entrypoint envsubst hay không.
2. Kiểm tra template có nằm đúng thư mục và đúng hậu tố không.
3. Kiểm tra biến được truyền vào container, không chỉ tồn tại trong file .env trên host.
4. Kiểm tra NGINX_ENVSUBST_FILTER có khớp chính xác tên biến template không.
5. Kiểm tra output directory và quyền ghi.
6. Đọc file output, nhưng không in/thu thập giá trị bí mật.
7. Chạy nginx -t và đọc lỗi cú pháp.
8. Kiểm tra DNS/upstream, certificate path và file mount.
9. Xác định thay đổi cần render lại, reload Nginx hay recreate container/pod.

## 11. Checklist triển khai production

1. **Template scope:** chỉ template hóa các giá trị thực sự thay đổi giữa môi trường.
2. **Image:** pin Nginx version hoặc digest đã kiểm thử.
3. **Variable naming:** dùng tên riêng có prefix như NGINX_ và API_.
4. **Filter:** cấu hình NGINX_ENVSUBST_FILTER theo regex allowlist, có anchor.
5. **Runtime variables:** xác nhận $host, $uri, $scheme, $remote_addr và biến Nginx khác còn nguyên.
6. **Defaults:** đặt default ở Compose, manifest hoặc .envsh, không dùng shell expansion trong envsubst template.
7. **Validation:** kiểm tra hostname, port, kích thước và log level theo allowlist.
8. **Injection:** không chèn dữ liệu tự do hoặc giá trị do client kiểm soát vào directive.
9. **Output:** bảo đảm output directory writable đúng mức cần thiết.
10. **Read-only:** mount template read-only và cấp writable paths cần thiết cho render/Nginx.
11. **Secrets:** không đưa token/password/private key vào template, environment hoặc file config sinh ra.
12. **Secret files:** mount secret/certificate read-only và kiểm soát quyền đọc.
13. **Compose:** hiểu khác nhau giữa .env, env_file và environment.
14. **Kubernetes:** dùng ConfigMap cho config, Secret cho credential; kiểm tra namespace, volume và file mode.
15. **Startup:** validate environment trước envsubst và chạy nginx -t sau render.
16. **Diagnostics:** hạn chế nginx -T và output cấu hình có thể chứa dữ liệu nhạy cảm.
17. **DNS:** dùng service name ổn định; chọn resolver/dynamic upstream theo phiên bản.
18. **Change handling:** biến môi trường đổi cần recreate; file cấu hình đổi cần test rồi reload.
19. **Rollout:** readiness/healthcheck phải xác nhận Nginx và backend sẵn sàng.
20. **Rollback:** giữ image/template version và cấu hình trước đó; rollback theo release có thể tái lập.

## 12. Bài tập vận dụng có đáp án

**Câu 1.** Vì sao dùng template cho cấu hình Nginx trong container?

**Đáp án:** Để dùng chung cấu trúc cấu hình và cấp những giá trị khác nhau theo môi trường khi container khởi động.

**Câu 2.** Docker Official Image mặc định đọc template ở đâu?

**Đáp án:** /etc/nginx/templates, với hậu tố .template.

**Câu 3.** File default.conf.template mặc định được render tới đâu?

**Đáp án:** /etc/nginx/conf.d/default.conf.

**Câu 4.** envsubst làm gì?

**Đáp án:** Thay placeholder biến môi trường được chọn bằng giá trị trong môi trường của tiến trình render.

**Câu 5.** Vì sao cần NGINX_ENVSUBST_FILTER?

**Đáp án:** Để giới hạn tên biến được thay, tránh thay nhầm biến runtime như $host, $uri hoặc $scheme.

**Câu 6.** $host là biến môi trường hay biến Nginx?

**Đáp án:** Biến runtime của Nginx, được đánh giá khi xử lý request.

**Câu 7.** Directive env APP_MODE; có thay ${APP_MODE} trong cấu hình không?

**Đáp án:** Không. Directive env giữ biến môi trường cho Nginx/module; nó không render template vào các directive khác.

**Câu 8.** envsubst có tự hiểu ${PORT:-8080} không?

**Đáp án:** Không. Hãy đặt default trước bước render bằng Compose, manifest hoặc script shell.

**Câu 9.** Vì sao không đưa chuỗi bất kỳ vào server_name hoặc listen?

**Đáp án:** envsubst không escape cú pháp Nginx; ký tự như dấu chấm phẩy, ngoặc nhọn hoặc newline có thể làm hỏng hoặc thay đổi cấu hình.

**Câu 10.** .env của Compose có tự trở thành environment của container không?

**Đáp án:** Không. .env thường phục vụ nội suy Compose; cần dùng environment hoặc env_file để truyền vào container.

**Câu 11.** Vì sao không nên nhúng private key hoặc API token vào template?

**Đáp án:** Secret sẽ nằm trong file cấu hình được render, có thể bị đọc, dump bằng nginx -T, sao lưu hoặc thu thập vào log.

**Câu 12.** Nên dùng ConfigMap hay Secret cho TLS private key trong Kubernetes?

**Đáp án:** Dùng Secret và mount file read-only với quyền truy cập giới hạn.

**Câu 13.** Đổi environment variable trong container đang chạy có tự cập nhật Nginx không?

**Đáp án:** Không. Environment được nạp khi tạo container; cần recreate container/pod và render lại.

**Câu 14.** nginx -s reload có tự chạy lại envsubst không?

**Đáp án:** Không. Reload đọc file cấu hình hiện tại; phải render lại trước nếu template hoặc giá trị đầu vào thay đổi.

**Câu 15.** nginx -t xác minh điều gì?

**Đáp án:** Kiểm tra cú pháp cấu hình và thử mở các file được tham chiếu; nó không bảo đảm backend đã sẵn sàng.

**Câu 16.** Vì sao cần kiểm tra quyền output directory khi chạy container read-only?

**Đáp án:** Vì entrypoint cần ghi file cấu hình đã render; nếu output không writable, quá trình khởi động có thể không tạo được config.

## 13. Ghi nhớ khi vận hành

```text
Compose / Kubernetes / container runtime
                 |
                 | Environment + mounted templates
                 v
          Container entrypoint
                 |
                 +--> Set defaults
                 |
                 +--> Validate allowed values
                 |
                 +--> envsubst with variable allowlist
                 |
                 v
       Rendered Nginx configuration
                 |
                 +--> Check placeholders and file permissions
                 |
                 +--> nginx -t
                 |
                 v
             Nginx master
                 |
                 +--> Parse configuration
                 +--> Start workers
                 |
                 v
            Serve requests
                 |
                 +--> Runtime variables: $host, $uri, $scheme
                 +--> Proxy to service DNS/upstream
```

Ba điều cần giữ rõ:

- **Template thay giá trị trước khi Nginx chạy:** container environment được đọc bởi entrypoint/renderer; Nginx đọc file đã render.
- **Allowlist bảo vệ biến runtime:** chỉ thay các tên cấu hình đã chọn, giữ nguyên $host, $uri, $remote_addr và biến Nginx khác.
- **Secret cần đi qua file/secret store:** không render token hoặc private key vào file cấu hình, log hay output chẩn đoán.

**Kết luận:** Template giúp một image Nginx dùng được ở nhiều môi trường mà vẫn giữ cấu trúc cấu hình nhất quán. Hãy đặt default và validate đầu vào trước khi render, giới hạn envsubst bằng allowlist, kiểm tra file đầu ra bằng nginx -t và quản lý secret qua cơ chế file/secret store. Khi thay đổi environment, cần tạo container/pod mới để entrypoint render lại; khi chỉ thay file cấu hình đã render, hãy test rồi reload Nginx theo quy trình có thể rollback.

## Tài liệu tham khảo

- [Docker Official Image — Nginx documentation: environment variables in configuration](https://github.com/docker-library/docs/blob/master/nginx/content.md)
- [Docker Official Nginx image — 20-envsubst-on-templates.sh](https://github.com/nginx/docker-nginx/blob/master/entrypoint/20-envsubst-on-templates.sh)
- [Docker Official Nginx image — docker-entrypoint.sh](https://github.com/nginx/docker-nginx/blob/master/entrypoint/docker-entrypoint.sh)
- [Nginx — Core functionality: env directive](https://nginx.org/en/docs/ngx_core_module.html#env)
- [Nginx — Beginner's Guide: configuration and reload](https://nginx.org/en/docs/beginners_guide.html)
- [Nginx — Command-line parameters: -t, -T and -s reload](https://nginx.org/en/docs/switches.html)
- [Nginx — Upstream module: dynamic DNS resolution](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
