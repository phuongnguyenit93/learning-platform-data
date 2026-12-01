# Đọc cấu trúc Compose Specification và các phần khai báo cấp cao

## 1. Compose Specification dùng để làm gì?

**Compose Specification** là đặc tả mô tả một **ứng dụng gồm nhiều service** dưới dạng mô hình khai báo, thường được viết trong tệp YAML tên `compose.yaml`. Một triển khai phổ biến là **Docker Compose V2**, chạy bằng lệnh `docker compose`, đọc mô hình này rồi tương tác với Docker Engine để tạo và quản lý container, network, volume và các tài nguyên liên quan.

Trong chương **Cấu trúc Compose YAML** của module **DEVOPS_DOCKER_COMPOSE**, mục tiêu của bài là biết **đọc một tệp Compose từ cấp cao nhất xuống các service**: phân biệt khóa nào định nghĩa tài nguyên dùng chung và khóa nào cấu hình một container; từ đó viết được stack phục vụ phát triển/kiểm thử tích hợp, xử lý phụ thuộc, biến môi trường, healthcheck, secrets và dữ liệu bền vững.

Compose Specification mô tả **mô hình ứng dụng**, không phải một Dockerfile hay bản thân Docker Engine. Dockerfile chủ yếu mô tả cách build image; Compose mô tả các service sử dụng image đó và cách chúng phối hợp. Một Compose project có thể dùng image tải sẵn, image build từ Dockerfile hoặc kết hợp cả hai.

> Trong các bản Compose hiện đại, Compose Specification là cơ sở chung thay cho việc phải chọn “định dạng Compose v2 hay v3”. Trường top-level `version` hiện đã lỗi thời và chỉ còn mang tính tương thích; khi dùng Docker Compose V2, nên bỏ trường này.

## 2. Khung tổng thể của một tệp compose.yaml

Xét tệp tối giản:

```yaml
name: demo-stack

services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "${DB_PASSWORD:?Set DB_PASSWORD}"

volumes: {}
networks: {}
```

Đọc theo chiều từ trái sang phải rồi từ trên xuống:

1. `name` xác định **tên project** (ở đây là `demo-stack`), được Compose dùng để nhóm và đặt tên tài nguyên.
2. `services` là một **mapping** chứa các service. `web` và `db` là **tên service** do người viết đặt.
3. Các khóa như `image`, `ports` và `environment` **nằm bên trong** từng service, không phải khóa cấp cao nhất.
4. `volumes` và `networks` ở root là nơi định nghĩa các tài nguyên **có thể được các service tham chiếu**. Trong ví dụ chúng đang là mapping rỗng và có thể bỏ đi.
5. Biểu thức `${DB_PASSWORD:?Set DB_PASSWORD}` yêu cầu Compose lấy giá trị `DB_PASSWORD` khi đọc cấu hình và báo lỗi nếu biến thiếu/rỗng. Ví dụ này chưa khai báo volume bền vững cho database; đừng dùng nó để giữ dữ liệu quan trọng.

### Sơ đồ phạm vi các khóa

```mermaid
flowchart TD
    Root["compose.yaml — gốc tài liệu"]
    Name["name — tên project"]
    Services["services — danh sách service theo tên"]
    Networks["networks — các network được định nghĩa"]
    Volumes["volumes — các volume được định nghĩa"]
    Configs["configs — cấu hình dạng file"]
    Secrets["secrets — dữ liệu bí mật dạng file"]
    Web["web: image, ports, networks, ..."]
    DB["db: image, environment, volumes, ..."]

    Root --> Name
    Root --> Services
    Root --> Networks
    Root --> Volumes
    Root --> Configs
    Root --> Secrets
    Services --> Web
    Services --> DB
```

**Không thể biết ý nghĩa của một khóa chỉ qua tên.** Ví dụ `volumes` xuất hiện ở **hai cấp khác nhau**:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:                     # CẤP SERVICE: yêu cầu mount volume
      - db_data:/var/lib/postgresql/data

volumes:                         # CẤP ROOT: định nghĩa tài nguyên volume
  db_data: {}
```

Tương tự, `networks` ở cấp root định nghĩa network; `networks` trong service gắn service vào network. `secrets`/`configs` cũng có hai cấp: định nghĩa ở root và cấp quyền sử dụng trong từng service.

## 3. Các phần khai báo cấp cao trong Compose Specification

Các khóa thường gặp nhất ở **root**:

| Khóa cấp cao | Vai trò | Giá trị thường gặp | Có bắt buộc trong mọi stack? |
|---|---|---|---|
| `name` | Đặt tên Compose project | Chuỗi, ví dụ `demo-stack` | Không |
| `services` | Định nghĩa các service của ứng dụng | Mapping `service_name: {...}` | Cốt lõi đối với stack thông thường |
| `networks` | Định nghĩa network dùng chung | Mapping tên network → cấu hình | Không; Compose có default network nếu cần |
| `volumes` | Định nghĩa named volume | Mapping tên volume → cấu hình | Chỉ cần khi tham chiếu named volume cần khai báo |
| `configs` | Định nghĩa nguồn dữ liệu cấu hình đưa vào container | Mapping tên config → `file`/`external`/... | Không |
| `secrets` | Định nghĩa nguồn dữ liệu bí mật đưa vào container | Mapping tên secret → `file`/`external`/... | Không |
| `include` | Nạp thêm mô hình Compose từ tệp khác (khi phiên bản hỗ trợ) | Danh sách đường dẫn hoặc cấu hình include | Không |
| `x-*` | Khóa mở rộng để tái sử dụng metadata/cấu hình | `x-common`, `x-logging`, ... | Không |

Trong các phiên bản đặc tả và triển khai mới hơn có thể tồn tại các phần mở rộng hoặc thành phần cấp cao khác, chẳng hạn `models` cho khả năng liên quan đến mô hình AI. Với ứng dụng web/database thông thường, hãy tập trung vào sáu phần chính `name`, `services`, `networks`, `volumes`, `configs` và `secrets`, rồi kiểm tra phiên bản Compose khi sử dụng khóa nâng cao.

Một tệp có thể **không khai báo** nhiều phần trong bảng. Compose áp dụng hành vi mặc định khi phù hợp; chẳng hạn, nếu hai service không có khai báo network tường minh, Compose thường cho chúng kết nối vào **default network của project**.

### 3.1. `name` — tên của Compose project

```yaml
name: inventory-dev

services:
  api:
    image: nginx:alpine
```

Project là đơn vị nhóm các container, network và volume. Thông thường Compose gắn nhãn tài nguyên và dùng tên project để phân biệt các stack. Khi không đặt `name`, Docker Compose suy ra tên project từ ngữ cảnh thư mục/tệp, theo các quy tắc ưu tiên của CLI.

Có thể ghi đè tên project:

```bash
docker compose -p inventory-test up -d
```

Các nguồn có thể quyết định project name, theo thứ tự ưu tiên thông dụng của Docker Compose: tùy chọn `-p`, biến `COMPOSE_PROJECT_NAME`, trường `name` trong tệp cấu hình, rồi các giá trị mặc định dựa trên tên thư mục project. Khi gộp nhiều tệp, trường `name` cuối cùng trong cấu hình hợp nhất có thể là giá trị được dùng.

**Không nhầm tên project với tên context.** Context chọn Docker Engine đích; project name chọn nhóm tài nguyên trên Engine đó. Hai lệnh dùng cùng tên project nhưng khác Docker context có thể tác động tới hai stack trên hai máy chủ khác nhau.

### 3.2. `services` — phần cốt lõi của ứng dụng

`services` là một **mapping**: khóa là tên service, giá trị là cấu hình chạy container cho service đó.

```yaml
services:
  api:
    build:
      context: ./api
    image: demo-api:dev
    ports:
      - "8080:8000"
    environment:
      APP_ENV: development

  db:
    image: postgres:17-alpine
```

Trong đó:

- `api` và `db` là tên service; chúng cũng là tên có thể dùng để phân giải DNS giữa các container trên cùng network Compose.
- `build` chỉ định cách tạo image từ source/Dockerfile; `image` chỉ định tên image sẽ chạy hoặc tag của image build tùy trường hợp.
- `ports`, `environment`, `volumes`, `depends_on`, `healthcheck` và `networks` là **cấu hình cấp service**.
- Một service là **định nghĩa logic**. Mặc định có thể tạo một container cho service; một số service có thể được scale thành nhiều container nếu cấu hình cho phép.

Các lệnh như `docker compose up` sử dụng toàn bộ định nghĩa service để tạo hoặc cập nhật stack. Những khóa dưới `services.api` chỉ tác động tới service `api`, trừ khi Compose có quan hệ tham chiếu tới service khác.

### 3.3. `networks` — khai báo mạng nội bộ dùng chung

```yaml
services:
  api:
    image: nginx:alpine
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

Ở root, `frontend` và `backend` là **định nghĩa network**. Bên trong `services.api.networks`, chúng là **tham chiếu kết nối network**. Trong ví dụ, `api` thấy hai network; `db` chỉ thấy `backend`. Thuộc tính `internal: true` hạn chế khả năng định tuyến kết nối ngoài network đó trong phạm vi triển khai hỗ trợ, hữu ích để cách ly database.

Nếu không khai báo network tường minh, Compose thường tạo default network. Các service trên cùng network mặc định có thể gọi nhau qua **tên service** như `db`, không cần biết IP container thay đổi thế nào.

Có thể tham chiếu network được tạo sẵn:

```yaml
networks:
  shared:
    external: true
    name: team-shared-net
```

Với `external: true`, Compose **không tạo** network; nó phải tồn tại trên Docker Engine đích. Nếu thiếu, quá trình triển khai báo lỗi.

### 3.4. `volumes` — dữ liệu bền vững độc lập với container

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

`db_data` là **named volume**. Compose yêu cầu Docker Engine tạo volume khi cần và mount vào đường dẫn chứa dữ liệu của PostgreSQL. Khi container bị tạo lại, volume vẫn có thể được mount trở lại để tiếp tục dùng dữ liệu.

Phân biệt ba trường hợp:

| Khai báo trong service | Ý nghĩa |
|---|---|
| `db_data:/var/lib/postgresql/data` | Named volume do Docker quản lý; khai báo `db_data` ở root. |
| `./db:/var/lib/postgresql/data` | Bind mount từ thư mục host; đường dẫn và quyền phụ thuộc máy Engine/runtime. |
| `type: tmpfs` trong cú pháp mount dạng dài | Dữ liệu tạm trong bộ nhớ; không dùng cho dữ liệu database cần bền vững. |

Nếu dùng named volume `external`, Compose không sở hữu việc tạo/xóa volume đó:

```yaml
volumes:
  shared-db:
    external: true
    name: existing-db-volume
```

Lệnh `docker compose down` mặc định không xóa named volume. `docker compose down -v` có thể xóa named volume **được khai báo và quản lý** bởi project cùng anonymous volume gắn với container, nên cần hết sức cẩn thận nếu có dữ liệu. Volume đánh dấu `external: true` không bị Compose xóa theo cơ chế quản lý của project.

### 3.5. `configs` — phân phối cấu hình dưới dạng file

Một số ứng dụng cần tệp cấu hình như `nginx.conf` thay vì chỉ cần biến môi trường. `configs` cho phép mô tả nguồn cấu hình ở root, rồi mount vào một hoặc nhiều service có khai báo quyền sử dụng.

```yaml
services:
  web:
    image: nginx:alpine
    configs:
      - source: nginx_conf
        target: /etc/nginx/conf.d/default.conf

configs:
  nginx_conf:
    file: ./config/default.conf
```

Ở đây:

- `configs.nginx_conf.file` chỉ tới tệp nguồn.
- `services.web.configs` xác định service `web` được nhận config đó.
- `target` chỉ đường dẫn trong container. Khi dùng Docker Compose với nguồn file local, tệp thường được mount theo cơ chế runtime và có tính chất chỉ đọc phù hợp.
- Chỉ định nghĩa config ở root **không tự động** đưa config vào mọi service.

`configs` dành cho nội dung cấu hình thường. **Đừng đưa mật khẩu hoặc khóa bí mật vào config chỉ vì nó được mount dưới dạng file**; dùng cơ chế secret thích hợp.

### 3.6. `secrets` — cấp dữ liệu nhạy cảm cho service

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

`secrets.db_password` ở root định nghĩa **nguồn secret**. `services.db.secrets` cấp secret cho **service db**; secret thường được thấy dưới dạng file `/run/secrets/db_password` trong Linux container. Image PostgreSQL có hỗ trợ biến `POSTGRES_PASSWORD_FILE` để đọc mật khẩu từ đường dẫn file này.

So với biến môi trường, việc mount secret dạng file giúp ứng dụng không cần chứa trực tiếp giá trị nhạy cảm trong cấu hình môi trường của container. Tuy nhiên, với Docker Compose local, `file: ./secrets/db_password.txt` vẫn trỏ đến **file plaintext ở máy nguồn**; Compose không tự mã hóa hoặc biến tệp đó thành secret manager chuyên dụng. Không commit file này lên Git; giới hạn quyền đọc, dùng secret manager/giải pháp lưu trữ phù hợp cho môi trường thật.

Khi ứng dụng không hỗ trợ cách đọc secret từ file, cần thiết kế cách nạp secret thích hợp; chỉ khai báo `secrets` không khiến ứng dụng tự nhận được mật khẩu.

## 4. Đọc một ví dụ Compose hoàn chỉnh từ cấp root đến từng service

Ví dụ sau gồm Nginx làm gateway, Adminer làm giao diện quản trị PostgreSQL và PostgreSQL làm database. Mục tiêu là minh họa rõ **các section cấp cao** và cách service tham chiếu tài nguyên. Stack này dành cho **phát triển cục bộ**.

### 4.1. Cấu trúc thư mục thực hành

```text
compose-spec-lab/
├── compose.yaml
├── config/
│   └── default.conf
└── secrets/
    └── db_password.txt    # Không commit file này vào Git
```

### 4.2. Tệp compose.yaml

```yaml
name: compose-spec-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    configs:
      - source: web_conf
        target: /etc/nginx/conf.d/default.conf
    networks:
      - frontend
    depends_on:
      - adminer

  adminer:
    image: adminer:4
    environment:
      ADMINER_DEFAULT_SERVER: db
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  db_data: {}

configs:
  web_conf:
    file: ./config/default.conf

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đây là sáu section cấp cao **`name`, `services`, `networks`, `volumes`, `configs`, `secrets`** trong cùng một tệp. Mọi đường dẫn ngắn và tên tài nguyên ở cấp service phải được đọc cùng section cấp cao tương ứng để hiểu hiệu lực.

### 4.3. Tệp config/default.conf

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://adminer:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Nginx gửi request đến `adminer:8080` qua network `frontend`. Hostname `adminer` được phân giải nhờ tên service trên network chung giữa `web` và `adminer`.

### 4.4. Tệp secrets/db_password.txt

Tạo file chứa **một dòng mật khẩu dùng riêng cho bài thực hành**, ví dụ:

```text
change-this-local-only-password
```

Đặt file này trong `.gitignore` nếu dùng Git; không đưa mật khẩu thật vào tài liệu, log, issue hoặc commit. Với database đã khởi tạo trước đó, đổi file secret rồi khởi động lại container **không tự động đổi mật khẩu trong database**, vì biến khởi tạo PostgreSQL thường chỉ có hiệu lực khi thư mục dữ liệu trống.

### 4.5. Đọc quan hệ giữa các section

| Thành phần | Root định nghĩa | Service tham chiếu | Kết quả vận hành |
|---|---|---|---|
| Network công khai nội bộ `frontend` | `networks.frontend` | `web` và `adminer` | Gateway gọi Adminer qua tên service. |
| Network riêng `backend` | `networks.backend.internal` | `adminer` và `db` | Database chỉ kết nối vào mạng backend trong stack. |
| Dữ liệu PostgreSQL `db_data` | `volumes.db_data` | `services.db.volumes` | Database giữ dữ liệu qua vòng đời container. |
| Cấu hình Nginx `web_conf` | `configs.web_conf.file` | `services.web.configs` | Nginx nhận file cấu hình ở đường dẫn `target`. |
| Mật khẩu `db_password` | `secrets.db_password.file` | `services.db.secrets` | PostgreSQL đọc secret từ `/run/secrets/db_password`. |
| Quy trình khởi động | Không có section `depends_on` ở root | `adminer.depends_on.db`, `web.depends_on` | Adminer đợi DB healthy trước khi được tạo; Nginx được tạo sau Adminer. |

Trong ví dụ, `healthcheck` thuộc **service db**, không phải khóa cấp root. `depends_on` cũng là cấu hình cấp service; điều kiện `service_healthy` chỉ kiểm tra trạng thái ở thời điểm khởi động, không bảo đảm database sẽ luôn hoạt động. Ứng dụng thực tế vẫn cần timeout, retry và xử lý mất kết nối.

Tương tự, `ports: "127.0.0.1:8080:80"` thuộc `web` và xuất bản cổng trên loopback **máy chủ Docker Engine**. Với Docker Engine từ xa, `localhost:8080` trên máy đang gõ CLI có thể không truy cập được cổng đã publish ở host từ xa.

### 4.6. Xác minh và chạy ví dụ

Sau khi tạo đầy đủ ba file, đứng tại thư mục `compose-spec-lab` và chạy:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose up -d
docker compose ps
docker compose logs --tail=50 db
```

`docker compose config --quiet` kiểm tra việc Compose đọc và chuẩn hóa cấu hình, phát hiện nhiều lỗi YAML/schema hoặc tệp nguồn thiếu trước khi tạo container. Nó **không bảo đảm** image chạy được hoặc ứng dụng hoạt động chính xác. Lệnh `docker compose up -d` sẽ yêu cầu Docker Engine tải image và tạo/khởi động stack.

Khi stack sẵn sàng, mở `http://127.0.0.1:8080` trên máy chạy Engine cục bộ. Adminer hiển thị giao diện đăng nhập; chọn PostgreSQL, server `db`, user `demo`, database `demo`, mật khẩu từ file secret trong bài thực hành. Tệp cấu hình Nginx sẽ làm gateway tới Adminer.

Muốn quan sát trạng thái healthcheck và log:

```bash
docker compose ps
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
docker compose logs --tail=100 web
```

Dừng stack và giữ lại named volume:

```bash
docker compose down
```

`down` thông thường xóa container và network được tạo cho project, còn named volume vẫn còn. Chỉ khi thật sự muốn **xóa dữ liệu thực hành** mới cân nhắc `docker compose down -v`. Bài ví dụ không bao gồm các biện pháp production như backup, TLS trước gateway hay kiểm soát truy cập vào giao diện Adminer.

## 5. Quy tắc đọc YAML để không nhầm cấp khai báo

YAML dựa trên **thụt lề** để biểu diễn quan hệ cha–con; tệp Compose không sử dụng dấu ngoặc đóng mở kiểu JSON. Một số quy tắc cần nhớ:

1. **Mapping** dùng cú pháp `key: value`. Ví dụ `services:` chứa các khóa `web:` và `db:`.
2. **List** dùng dấu `-`. Ví dụ `ports:` hoặc `secrets:` trong một service thường là danh sách.
3. **Thụt lề bằng dấu cách**, không dùng tab. Nên thống nhất mỗi cấp 2 dấu cách.
4. **Chuỗi có dấu hai chấm** như `"8080:80"` nên đặt trong dấu nháy để tránh nhầm kiểu dữ liệu và tăng tính rõ ràng.
5. **Tên và phạm vi khóa phụ thuộc vào vị trí**. `volumes` ở root là định nghĩa; `volumes` trong service là danh sách mount.
6. **Comment** bắt đầu bằng `#`; chú thích giúp giải thích ý định nhưng không ảnh hưởng hành vi runtime.
7. `{}` là một mapping rỗng hợp lệ, ví dụ `frontend: {}`. Đặt `frontend:` với giá trị null cũng thường diễn đạt cấu hình mặc định cho network, nhưng dùng `{}` dễ nhận ra ý định định nghĩa đối tượng hơn.

Ví dụ **sai vị trí**:

```yaml
services:
  web:
    image: nginx:alpine
  volumes:
    data: {}
```

Ở đây `volumes` được đặt **bên trong** `services`, nên Compose sẽ hiểu nó như một tên service (và cấu hình service đó không hợp lệ). Sửa thành:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - data:/usr/share/nginx/html

volumes:
  data: {}
```

Một lỗi khác là viết `environment` ở root với mong muốn áp dụng cho tất cả service. `environment` là cấu hình **cấp service**. Nếu cần tái sử dụng nhiều trường, cân nhắc YAML anchors hoặc `x-*` extension rồi áp dụng cho từng service.

## 6. Các phần mở rộng và kỹ thuật tổ chức tệp

### 6.1. `x-*` extension fields và YAML anchors

Khi nhiều service có chung cấu hình, có thể khai báo một phần mở rộng `x-*` rồi tái sử dụng:

```yaml
x-logging: &default-logging
  driver: json-file
  options:
    max-size: "10m"
    max-file: "3"

services:
  api:
    image: nginx:alpine
    logging: *default-logging

  worker:
    image: busybox:stable
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    logging: *default-logging
```

`x-logging` là extension field được Compose cho phép để tổ chức dữ liệu. `&default-logging` tạo **YAML anchor**, còn `*default-logging` tái sử dụng giá trị trong cùng tài liệu. Extension field **không tự tạo** service hay tài nguyên Engine.

YAML anchors giúp giảm lặp nhưng đừng để nhiều tầng tham chiếu che mất hành vi của service. Khi kiểm tra cấu hình cuối cùng, sử dụng `docker compose config`.

### 6.2. `include` và nhiều tệp Compose

Với phiên bản Docker Compose hỗ trợ `include`, có thể nạp mô hình bổ sung:

```yaml
include:
  - ./monitoring/compose.yaml

services:
  api:
    image: nginx:alpine
```

`include` hữu ích để tổ chức các mô hình Compose ở thư mục/tệp khác. Nếu có phần khai báo trùng tên giữa các mô hình được include, việc xử lý xung đột khác với cách **merge** nhiều tệp qua `-f`; không mặc nhiên coi include là ghi đè service.

Một cách phổ biến khác là dùng nhiều tệp với tùy chọn `-f`:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Cách này kết hợp cấu hình của hai tệp theo quy tắc merge của Compose, thường dùng để ghi đè hoặc bổ sung giá trị cho môi trường development. **Cấu trúc danh sách và mapping có quy tắc merge khác nhau**, không nên suy luận đơn giản rằng “tệp sau thay toàn bộ tệp trước”. Kiểm tra kết quả bằng `docker compose config`.

**Phạm vi hỗ trợ:** Các tính năng nâng cao như `include` hoặc một số trường mới của Compose Specification phụ thuộc phiên bản triển khai; kiểm tra `docker compose version` và `docker compose config --quiet` trong môi trường thực tế.

### 6.3. `profiles` thuộc service, không phải khóa root

Một số service chỉ chạy khi người dùng cần, chẳng hạn công cụ kiểm tra:

```yaml
services:
  api:
    image: nginx:alpine

  diagnostics:
    image: busybox:stable
    command: ["sh", "-c", "echo diagnostics; sleep 30"]
    profiles:
      - tools
```

Khi chạy `docker compose up -d`, service `diagnostics` không được bật theo profile mặc định. Khi chạy:

```bash
docker compose --profile tools up -d
```

Compose kích hoạt thêm các service thuộc profile `tools`. `profiles` được đặt **trong service**; không tạo section root `profiles:` để liệt kê tập hợp các profile.

## 7. Phân biệt các trường dễ bị đặt sai cấp

| Nhu cầu | Đúng cấp | Ví dụ |
|---|---|---|
| Đặt tên cả ứng dụng | Root | `name: billing-dev` |
| Khai báo image/API/DB | Trong `services.<tên>` | `services.api.image` |
| Publish cổng | Trong service | `services.api.ports` |
| Truyền biến môi trường cho container | Trong service | `services.api.environment`, `env_file` |
| Build image từ Dockerfile | Trong service | `services.api.build.context` |
| Đặt readiness check | Trong service | `services.db.healthcheck` |
| Chờ service khác khi khởi tạo | Trong service | `services.api.depends_on` |
| Cho service tham gia network | Trong service | `services.api.networks` |
| Định nghĩa network dùng chung | Root | `networks.backend` |
| Mount dữ liệu vào container | Trong service | `services.db.volumes` |
| Định nghĩa named volume | Root | `volumes.db_data` |
| Cho service đọc config | Trong service | `services.web.configs` |
| Định nghĩa nguồn config | Root | `configs.web_conf` |
| Cho service đọc secret | Trong service | `services.db.secrets` |
| Định nghĩa nguồn secret | Root | `secrets.db_password` |
| Bật service theo điều kiện profile | Trong service | `services.diagnostics.profiles` |
| Đặt giới hạn triển khai nếu runtime hỗ trợ | Trong service | `services.api.deploy` |

Ghi nhớ thêm về cấu hình môi trường:

- **`environment`** là giá trị biến môi trường truyền trực tiếp vào container.
- **`env_file`** trong service là danh sách tệp chứa biến môi trường sẽ được truyền vào container.
- **`.env`** cạnh Compose project thường cung cấp giá trị cho **nội suy biến trong tệp Compose**; nó không tự động đưa toàn bộ biến vào mọi container.
- **`secrets`** cấp dữ liệu nhạy cảm qua file cho service có khai báo, nhưng không thay thế hệ thống quản lý secrets trong production.

Khi gặp `${VARIABLE}` hoặc các biến thể `${VARIABLE:-default}` và `${VARIABLE:?message}`, hãy hiểu đó là **nội suy biến trong lúc Compose đọc cấu hình**, không phải câu lệnh shell chạy bên trong container. Dùng `docker compose config` để thấy cấu hình đã được giải quyết; hãy cẩn thận khi chia sẻ output vì nội suy có thể làm lộ giá trị cấu hình nhạy cảm.

## 8. Trình tự đọc và kiểm tra một compose.yaml chưa quen thuộc

Khi tiếp nhận một repo có Compose, có thể thực hiện lần lượt:

1. **Xác định root và tên project:** tìm `name`; kiểm tra còn tệp cấu hình khác, `-p` hoặc `COMPOSE_PROJECT_NAME` hay không.
2. **Đọc `services`:** ghi nhận tên, `image`/`build`, `ports`, `environment`/`env_file`, `depends_on`, `healthcheck` và `profiles`.
3. **Lần theo network:** từ `services.*.networks` sang `networks` cấp root. Xác định service nào thực sự kết nối được tới database/cache.
4. **Lần theo dữ liệu:** từ `services.*.volumes` sang `volumes` cấp root. Phân biệt named volume với bind mount và dữ liệu có thể mất khi dọn dẹp.
5. **Lần theo cấu hình và bí mật:** kiểm tra `configs` và `secrets` ở cả hai cấp, đánh giá cách cung cấp file nguồn cũng như quyền truy cập của từng service.
6. **Xác định Engine đích:** kiểm tra Docker context và `docker info` nếu có nhiều máy/daemon; cùng một compose.yaml có thể chạy lên hai Engine khác nhau.
7. **Kiểm tra cú pháp và cấu hình hợp nhất:** dùng `docker compose config --quiet`, `docker compose config --services` và khi cần thì `docker compose config`.
8. **Chạy và quan sát:** `docker compose up -d`, `docker compose ps`, `docker compose logs`; khi khắc phục sự cố, đối chiếu thông tin Compose với trạng thái Engine thực tế.

Có thể xem sơ đồ kiểm tra như sau:

```mermaid
flowchart TD
    A["compose.yaml + các tệp bổ sung"]
    B["Kiểm tra cấu trúc YAML và biến nội suy<br/>docker compose config"]
    C["Xác minh Engine/context đích"]
    D["Compose model: services và tài nguyên"]
    E["Docker Engine tạo image/container/network/volume"]
    F["Quan sát logs, health, kết nối, dữ liệu"]
    A --> B --> C --> D --> E --> F
```

Nếu `docker compose config` báo lỗi, trước tiên xem **cấp thụt lề, tên khóa, kiểu mapping/list và biến nội suy**. Nếu cấu hình hợp lệ nhưng `up` lỗi, chuyển sang lớp image build/pull, Docker Engine, network, mount hoặc ứng dụng. Việc phân biệt hai lớp này giúp sửa đúng nguyên nhân.

## 9. Bài tập tự kiểm tra

**Câu 1.** Trong đoạn sau, hai khóa `volumes` khác nhau thế nào?

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - app_data:/var/lib/postgresql/data

volumes:
  app_data: {}
```

**Câu 2.** Bạn đã đặt `secrets.api_token` ở root nhưng service `api` không khai báo `secrets`. Container `api` có tự đọc được `/run/secrets/api_token` không?

**Câu 3.** Muốn chỉ cho `api` và `db` giao tiếp với nhau qua một network nội bộ riêng, cần chỉnh ở những vị trí nào?

**Câu 4.** Khi nhìn thấy `depends_on` và `healthcheck` ở root, có thể kết luận tệp đã đúng Compose Specification không? Những khóa này thuộc cấp nào?

**Câu 5.** Một đồng nghiệp muốn xác minh tệp Compose trước khi chạy lên Docker Engine từ xa. Nên kiểm tra bằng lệnh nào, và tại sao chỉ chạy `docker compose config --quiet` vẫn chưa đủ?

### Gợi ý đáp án

1. `services.db.volumes` là yêu cầu mount; `volumes.app_data` là nơi định nghĩa named volume.
2. **Không.** Định nghĩa root chỉ khai báo nguồn; service phải có tham chiếu `secrets: [api_token]` thì Compose mới cấp secret.
3. Khai báo `networks.backend` ở root, sau đó đưa `backend` vào `services.api.networks` và `services.db.networks`; cân nhắc `internal: true` và bảo đảm các service không cùng tham gia network khác nếu yêu cầu cách ly.
4. `depends_on` và `healthcheck` là cấu hình **cấp service**, không phải section root.
5. Dùng `docker compose config --quiet` để kiểm tra Compose model, `docker context show/inspect` để biết endpoint và `docker info` để xác minh daemon thực sự trả lời. `config` không khởi chạy container và không chứng minh Docker Engine đích là đúng máy.

---

**Ghi nhớ:** Compose Specification tổ chức ứng dụng quanh `services`. Những phần cấp root như `networks`, `volumes`, `configs` và `secrets` **định nghĩa tài nguyên**, còn cấu hình nằm trong từng service **quy định cách sử dụng** các tài nguyên đó. Đọc đúng cấp, kiểm tra mô hình bằng `docker compose config` và xác minh Engine đích là ba thói quen quan trọng để dựng và vận hành stack nhiều container an toàn, dễ tái tạo.
