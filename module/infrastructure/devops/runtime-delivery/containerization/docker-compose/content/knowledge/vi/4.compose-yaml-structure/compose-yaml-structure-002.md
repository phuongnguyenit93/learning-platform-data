# Vai trò của services, networks, volumes, configs và secrets trong Compose YAML

## Mục tiêu bài học

Sau khi học bài này, bạn có thể:

- Đọc và giải thích năm khối quan trọng của tệp `compose.yaml`: `services`, `networks`, `volumes`, `configs` và `secrets`.
- Phân biệt **khai báo tài nguyên ở cấp cao nhất** với **cấp quyền hoặc gắn tài nguyên cho từng service**.
- Thiết kế đường đi giữa các container qua network, tách dữ liệu lâu dài vào volume và phân phối cấu hình, thông tin nhạy cảm bằng đúng cơ chế.
- Tự viết và kiểm tra một stack Docker Compose gồm Nginx và PostgreSQL, có network riêng, named volume, config, secret và healthcheck.
- Nhận biết các lỗi thường gặp khi cấu hình mạng, mount, cấu hình ứng dụng, secrets hoặc thao tác xóa stack.

Bài thuộc chương **Cấu trúc Compose YAML** của module **DEVOPS_DOCKER_COMPOSE**. Module này hướng đến việc khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; tiếp đó dựng môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố lúc chạy. Năm khối trong bài chính là nền tảng của cấu hình đó.

## 1. Bức tranh tổng thể: năm khối, năm trách nhiệm

Một tệp Compose là tài liệu YAML mô tả **trạng thái mong muốn** của một ứng dụng gồm nhiều service. Compose đọc tài liệu này, phối hợp với Docker Engine để tạo hoặc cập nhật container và các tài nguyên cần thiết.

| Khối ở cấp cao nhất | Câu hỏi khối này trả lời | Ví dụ | Service sử dụng bằng cách nào? |
| --- | --- | --- | --- |
| `services` | Những thành phần ứng dụng nào sẽ chạy, với image, lệnh, cổng, biến môi trường và chính sách nào? | `web`, `api`, `db` | Mỗi phần tử chính là một service; bên trong service khai báo các tài nguyên cần dùng. |
| `networks` | Các service được kết nối, khám phá và cô lập với nhau ra sao? | `frontend`, `backend` | `services.<tên>.networks`. |
| `volumes` | Dữ liệu nào phải tồn tại ngoài vòng đời container hoặc chia sẻ qua filesystem? | `db_data` | `services.<tên>.volumes`. |
| `configs` | Tệp cấu hình **không bí mật** nào được cấp cho container mà không cần đóng gói lại image? | `nginx_config` | `services.<tên>.configs`. |
| `secrets` | Mật khẩu, token hoặc khóa nào chỉ service được chỉ định mới cần nhận? | `db_password` | `services.<tên>.secrets`. |

Sự khác nhau quan trọng nằm ở **phạm vi khai báo**:

- `services` trực tiếp khai báo thành phần chạy ứng dụng.
- `networks`, `volumes`, `configs` và `secrets` cấp cao nhất khai báo hoặc tham chiếu tài nguyên **có thể được nhiều service dùng chung**. Chúng **không mặc định được gắn vào tất cả service**.
- Muốn dùng tài nguyên có tên, service phải tham chiếu đúng tên đó trong trường tương ứng. Một service có thể dùng nhiều network, volume, config và secret cùng lúc.

Khung YAML tối giản:

```yaml
services:
  app:
    image: example/app
    networks:
      - app_net
    volumes:
      - app_data:/data
    configs:
      - app_config
    secrets:
      - app_secret

networks:
  app_net:

volumes:
  app_data:

configs:
  app_config:
    file: ./config/app.conf

secrets:
  app_secret:
    file: ./secrets/app_secret.txt
```

Đây là **ví dụ cấu trúc**: image `example/app` chỉ là tên minh họa, không bảo đảm tồn tại để chạy; bài thực hành đầy đủ ở phần 7 sử dụng image cụ thể.

Compose không yêu cầu đúng thứ tự năm khối như trên, nhưng cách sắp xếp này giúp người đọc đi từ ứng dụng đến tài nguyên. Tên khóa và thụt lề YAML phải chính xác: `services` có chữ **s**, trong khi ví dụ một service là `app`; `network` số ít **không** thay thế được `networks` cấp cao nhất.

## 2. `services`: mô tả thành phần sẽ chạy

Một **service** là đơn vị khai báo cách chạy một loại thành phần ứng dụng. Một service có thể tạo một hoặc nhiều container cùng cấu hình, tùy cách chạy và khả năng mở rộng. Tên service vừa là định danh cấu hình, vừa thường được dùng để tìm nhau bằng DNS nội bộ trên network chung.

```yaml
services:
  api:
    image: myorg/api:1.0
    command: ["./start-api"]
    environment:
      LOG_LEVEL: info
      DB_HOST: db
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    networks:
      - backend

networks:
  backend:
```

**Lưu ý:** `myorg/api:1.0` và `./start-api` chỉ minh họa cho ứng dụng của một nhóm; không có Dockerfile/binary tương ứng thì ví dụ này không tự chạy được.

Một số trường bên dưới service thường gặp:

| Thuộc tính | Vai trò |
| --- | --- |
| `image` | Chọn image có sẵn; trong dự án tự build có thể dùng `build`. |
| `command` / `entrypoint` | Quy định quá trình sẽ chạy trong container. |
| `environment` / `env_file` | Cấp giá trị môi trường cho tiến trình; phù hợp với cấu hình thông thường, không phải cơ chế bảo vệ bí mật. |
| `ports` | Xuất bản cổng container ra phía host, ví dụ truy cập API từ trình duyệt. |
| `networks` | Gắn service vào một hoặc nhiều mạng Compose. |
| `volumes` | Gắn named volume, bind mount hoặc loại mount phù hợp vào filesystem container. |
| `configs` / `secrets` | Cấp quyền đọc tệp cấu hình hoặc secret cho service đó. |
| `healthcheck` | Mô tả lệnh đánh giá container có đáp ứng tiêu chí sức khỏe hay không. |
| `depends_on` | Mô tả quan hệ thứ tự khởi động; với `condition: service_healthy`, chờ dependency đạt trạng thái healthy. |
| `restart` | Quy định chính sách khởi động lại container theo điều kiện runtime. |

**Phân biệt service và container:** `api` là định nghĩa logic. Khi chạy `docker compose up -d`, Engine tạo container tương ứng. Một container có thể bị thay thế sau `up --force-recreate`, trong khi tên service và cấu hình vẫn giữ nguyên.

**Phân biệt port nội bộ với port host:** với `"127.0.0.1:8080:8080"`, ứng dụng bên trong container lắng nghe tại cổng 8080, host truy cập qua `127.0.0.1:8080`. Giữa các container trên cùng network, service khác dùng `api:8080`, không dùng `localhost:8080` và thường không cần `ports`. `localhost` bên trong container chỉ chính container đó.

## 3. `networks`: kết nối và phân vùng giao tiếp

### 3.1. Network mặc định

Nếu không khai báo `networks` cho các service, Compose thường tạo một network `default` cho project và nối các service vào đó.

```yaml
services:
  api:
    image: example/api
  db:
    image: postgres:16-alpine
```

Trong mạng mặc định này, khi service `api` chạy và có chương trình tương ứng, nó có thể kết nối `db:5432` thông qua tên service. Không cần cố định IP của container, vì IP có thể thay đổi mỗi lần tạo lại.

*Ví dụ trên chỉ minh họa cơ chế mạng, không phải stack chạy được ngay vì `example/api` là image giả định và database chưa khai báo mật khẩu.*

### 3.2. Network tường minh và phân đoạn frontend/backend

Để cô lập những service không cần giao tiếp trực tiếp:

```yaml
services:
  proxy:
    image: nginx:alpine
    networks:
      - frontend

  api:
    image: example/api
    networks:
      - frontend
      - backend

  db:
    image: postgres:16-alpine
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true
```

- `proxy` và `api` chia sẻ `frontend`, nên có thể liên lạc qua mạng này.
- `api` và `db` chia sẻ `backend`, nên có thể liên lạc qua mạng này.
- `proxy` và `db` **không có network chung**, vì vậy không có đường kết nối trực tiếp thông qua hai network Compose đã khai báo.
- `internal: true` tạo network có khả năng cách ly khỏi truy cập bên ngoài. Đây là đặc tính kết nối mạng, không thay thế hoàn toàn quy tắc bảo mật của ứng dụng.
- `api` vẫn có thể dùng kết nối ra ngoài thông qua `frontend` nếu network đó cho phép.

**Hai thuộc tính dễ nhầm:**

- `networks.<tên>.external: true` nghĩa là network được quản lý **bên ngoài** vòng đời project. Compose sẽ tìm network đã tồn tại; nếu không có thì báo lỗi thay vì tự tạo.
- `ports` là ánh xạ cổng ra host, **không phải** cơ chế nối hai service vào cùng network. Database không cần công bố port lên host để API có thể dùng `db:5432`.

Trong stack thật, nên giới hạn số service ở mạng chứa database và công bố ra host chỉ các cổng thực sự cần thiết.

## 4. `volumes`: giữ dữ liệu ngoài vòng đời container

Container có lớp filesystem ghi được, nhưng lớp đó có thể mất khi container bị xóa hoặc tạo lại. **Named volume** là tài nguyên lưu trữ được Docker quản lý, có vòng đời độc lập với container nên thích hợp cho cơ sở dữ liệu, hàng đợi có lưu trữ hoặc dữ liệu cần tồn tại qua những lần cập nhật.

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: local-example-only
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Ở đây:

- `volumes.db_data` khai báo **named volume** trong phạm vi ứng dụng.
- `services.db.volumes` gắn volume đó vào `/var/lib/postgresql/data` trong container PostgreSQL.
- Docker lưu dữ liệu trong volume dù container `db` bị thay thế.
- `docker compose down` mặc định xóa container và network của project nhưng **giữ named volume**. `docker compose down -v` có thể xóa cả named volume do Compose quản lý và dữ liệu bên trong: chỉ dùng khi chủ động muốn xóa dữ liệu.

Mật khẩu trong ví dụ nhỏ ở phần này chỉ là giá trị minh họa để thấy cấu trúc; với stack thực hành đầy đủ, mật khẩu sẽ được chuyển sang `secrets`.

### 4.1. Named volume khác bind mount như thế nào?

| Loại mount | Cú pháp service ví dụ | Ai chọn nơi lưu? | Phù hợp với |
| --- | --- | --- | --- |
| **Named volume** | `db_data:/var/lib/postgresql/data` | Docker/volume driver | Dữ liệu PostgreSQL, Redis, artifacts cần bền vững. |
| **Bind mount** | `./src:/app` | Người vận hành chọn đường dẫn host | Đồng bộ source code, tệp cấu hình phát triển, log cần xem từ host. |
| **Anonymous volume** | `/var/lib/postgresql/data` | Docker tự cấp tên không ổn định theo project | Dữ liệu tạm của container; khó tái sử dụng chính xác khi tạo lại. |

Bind mount dùng đường dẫn host do Docker daemon có thể truy cập; nếu dùng Docker Desktop hoặc remote Docker context, vị trí dữ liệu và cơ chế chia sẻ file khác với Linux Engine chạy trực tiếp. Bind mount không cần khai báo trong khối `volumes` cấp cao nhất.

### 4.2. Vòng đời dữ liệu và chia sẻ volume

- Named volume có thể được nhiều service khai báo dùng chung, nhưng **quyền truy cập đồng thời còn phụ thuộc ứng dụng và filesystem**; không gắn cùng một thư mục database cho hai PostgreSQL server độc lập rồi kỳ vọng an toàn.
- Tên thực tế của volume thường có tiền tố project, ví dụ `myproject_db_data`, trừ khi bạn cấu hình `name` riêng hoặc `external`.
- `external: true` với volume yêu cầu volume tồn tại trước và Compose không quản lý việc xóa tài nguyên đó.
- Named volume **không phải bản sao lưu**. Cần backup và quy trình khôi phục riêng khi dữ liệu quan trọng.
- Việc thay nội dung một tệp secret hoặc biến `POSTGRES_PASSWORD` **không tự động đổi mật khẩu của database đã khởi tạo trong volume**: ảnh hưởng của biến khởi tạo chỉ được áp dụng khi thư mục dữ liệu còn trống.

Tham khảo [Volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/) và [docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/).

## 5. `configs`: phân phối cấu hình không nhạy cảm

`configs` tạo hoặc tham chiếu nội dung cấu hình để mount thành **file** bên trong container. Bạn có thể sửa cấu hình vận hành mà không phải đóng gói file vào image mới.

Ví dụ ứng dụng cần file `/etc/myapp/app.toml`:

```yaml
services:
  app:
    image: example/myapp
    configs:
      - source: app_settings
        target: /etc/myapp/app.toml

configs:
  app_settings:
    file: ./config/app.toml
```

**Hai vị trí có vai trò khác nhau:**

1. `configs.app_settings.file` xác định nguồn dữ liệu là tệp `./config/app.toml` cạnh thư mục project.
2. `services.app.configs` **cấp riêng** config cho `app`; `target` là đường dẫn file bên trong container.

Nếu một service khác cũng cần config, phải thêm mục `configs` trong service đó. Chỉ khai báo khối `configs` cấp cao nhất không khiến tất cả container nhận tệp.

### 5.1. Cú pháp ngắn và dài

```yaml
services:
  app:
    image: example/myapp
    configs:
      - app_settings
```

Ở dạng ngắn, trên **Linux containers**, config mặc định được mount tại `/app_settings`. Nếu ứng dụng yêu cầu tên file hoặc đường dẫn khác, dùng dạng dài `source` / `target`.

Configs thường được cung cấp dưới dạng file **chỉ đọc**. Trong Compose, nguồn config có thể đến từ `file`, `environment`, `content` hoặc `external` theo khả năng của bản Compose/nền tảng. Với nguồn `file`, một số chi tiết quyền `uid`, `gid`, `mode` không được Docker Compose thực thi đầy đủ vì cơ chế bind mount; đừng dựa vào chúng để kiểm soát bí mật.

**Chọn configs khi** dữ liệu chỉ là cấu hình không nhạy cảm: quy tắc reverse proxy Nginx, thông số logging, tệp cấu hình ứng dụng, thông điệp hiển thị. Không dùng `configs` để phát tán mật khẩu vì mục đích của nó không phải bảo vệ bí mật.

Khi thay đổi nội dung nguồn, ứng dụng có thể cần reload hoặc restart để đọc lại; Compose không đảm bảo tiến trình ứng dụng tự nhận nội dung mới.

Tham khảo [Configs top-level element](https://docs.docker.com/reference/compose-file/configs/).

## 6. `secrets`: cấp dữ liệu nhạy cảm theo từng service

Secret chứa giá trị cần hạn chế lộ ra ngoài, chẳng hạn mật khẩu database, khóa API hoặc chứng chỉ riêng. Compose cho phép khai báo secret tại cấp cao nhất rồi **chỉ cấp** cho các service cần dùng.

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong **Linux container**, Compose mount secret thành một file, mặc định ở đường dẫn `/run/secrets/<tên_secret>`. Ví dụ PostgreSQL Official Image hỗ trợ biến `POSTGRES_PASSWORD_FILE`, nên giá trị biến chỉ là **đường dẫn file**, không chứa mật khẩu.

**Không phải ứng dụng nào cũng hỗ trợ quy ước `_FILE`.** Nếu ứng dụng tự viết, code phải đọc nội dung file secret từ đúng đường dẫn; Docker Compose không tự biến secret thành biến môi trường mang giá trị bí mật.

Nguồn secret phổ biến:

- `file: ./secrets/db_password.txt`: đọc nội dung từ file trên máy thực thi Compose.
- `environment: DB_PASSWORD`: đọc từ biến môi trường phía chạy Compose; đây là tính năng Docker Compose, không tương đương hỗ trợ của `docker stack deploy`.
- `external: true`: tham chiếu tài nguyên secret do hệ thống bên ngoài quản lý, nếu backend tương ứng hỗ trợ.

### 6.1. Phân biệt `configs`, `secrets` và `environment`

| Cơ chế | Dữ liệu đi vào container như thế nào? | Có phù hợp cho mật khẩu? |
| --- | --- | --- |
| `environment` | Biến môi trường của tiến trình. | Hạn chế dùng cho bí mật vì có thể bị đọc hoặc vô tình ghi ra log/debug. |
| `configs` | File cấu hình được mount cho service. | Không; nên dùng cho dữ liệu không nhạy cảm. |
| `secrets` | File secret được mount cho service được cấp quyền. | Có; kiểm soát nơi lưu nguồn và quyền truy cập trên host. |

**Giới hạn cần hiểu đúng:**

- Docker Compose chạy trên Docker Engine thông thường không biến file secret thành kho bí mật mã hóa, có cơ chế xoay vòng khóa và kiểm soát tập trung. Với nguồn `file`, nguồn vẫn tồn tại trên filesystem host và Compose sử dụng cơ chế file mount.
- Người có quyền quản trị host hoặc Docker daemon có thể có khả năng truy cập dữ liệu nhạy cảm. Phân quyền sử dụng Docker và nơi lưu file nguồn vẫn quan trọng.
- Nguồn secret không nên commit lên Git. Đưa đường dẫn phù hợp vào `.gitignore`, hạn chế quyền đọc file, cung cấp file qua CI secret store hoặc hệ thống quản lý bí mật của tổ chức.
- Docker Docs hiện mô tả **Compose secrets cho Linux containers**, do Windows containers không hỗ trợ kiểu bind mount tệp đơn lẻ dùng để cung cấp secret. Kiểm tra container OS trước khi dựa vào ví dụ này.
- Không hiển thị nội dung secret bằng `cat` trong terminal được ghi lại hoặc log CI. Khi xác minh chỉ kiểm tra file tồn tại và ứng dụng xác thực thành công.

Tham khảo [Secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/) và [Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/).

## 7. Thực hành: một `compose.yaml` sử dụng đủ năm khối

Bài thực hành dùng hai service để minh họa cấu trúc:

- **`web`**: Nginx phục vụ trang đơn giản, cấu hình lấy từ `configs`, xuất bản cổng 8080 lên loopback của host.
- **`db`**: PostgreSQL dùng một named volume để giữ database và một secret chứa mật khẩu khởi tạo. Database chỉ được nối vào network nội bộ, không xuất bản cổng ra host.

Nginx trong ví dụ chỉ trả nội dung tĩnh, **không truy vấn PostgreSQL**. Việc cùng tham gia `backend` minh họa khả năng kết nối sẵn có để thay `web` bằng API thực trong bài tiếp theo. `depends_on` được dùng để minh họa điều kiện chờ healthcheck của database.

### 7.1. Chuẩn bị cấu trúc thư mục

Tạo thư mục thực hành, ví dụ `compose-five-blocks`:

```text
compose-five-blocks/
├── compose.yaml
├── nginx/
│   └── default.conf
└── secrets/
    └── db_password.txt
```

**Tệp `nginx/default.conf`:**

```nginx
server {
    listen 80;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "Docker Compose demo is ready\n";
    }
}
```

**Tệp `secrets/db_password.txt`:** tạo bằng trình soạn thảo trên máy, ghi một mật khẩu chỉ dùng cho môi trường học tập (ví dụ tạo bằng bộ sinh mật khẩu của hệ điều hành); không đưa mật khẩu thật lên Git hoặc vào bài nộp. Đảm bảo file không rỗng và không ghi lại giá trị trong log. Trên Linux/macOS, có thể sinh file thử bằng OpenSSL nếu có:

```bash
mkdir -p nginx secrets
openssl rand -hex 24 > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Các lệnh này chỉ tạo secret; **phải tạo nội dung `nginx/default.conf` riêng** như ở trên. Trên Windows/PowerShell, dùng cách tạo file phù hợp với hệ điều hành và tránh tự sao chép nguyên lệnh Bash.

### 7.2. Tạo tệp `compose.yaml`

```yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend
      - backend
    configs:
      - source: nginx_config
        target: /etc/nginx/conf.d/default.conf
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    networks:
      - backend
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  frontend:
  backend:
    internal: true

volumes:
  db_data:

configs:
  nginx_config:
    file: ./nginx/default.conf

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đây là tệp Compose hoàn chỉnh dùng Docker Engine chạy **Linux containers**, Compose plugin hỗ trợ `configs`/`secrets` và khả năng tải các image đã chọn. Nếu đã có dịch vụ khác dùng port `8080` trên host, đổi số cổng bên trái trong `ports`.

### 7.3. Đọc từng dòng theo tài nguyên

| Nơi khai báo | Ý nghĩa trong stack |
| --- | --- |
| `services.web` | Chạy Nginx và map `127.0.0.1:8080` của host đến cổng 80 container. |
| `services.db` | Chạy PostgreSQL; không có `ports` nên không mở port database ra host. |
| `networks.frontend` | Network dành cho lớp truy cập web. |
| `networks.backend.internal: true` | Network backend cô lập bên ngoài; `web` và `db` cùng tham gia để có thể liên lạc nội bộ. |
| `volumes.db_data` và `services.db.volumes` | Giữ dữ liệu PostgreSQL tại `/var/lib/postgresql/data` khi tạo lại container. |
| `configs.nginx_config` và `services.web.configs` | Gắn file cấu hình Nginx từ host vào đúng đường dẫn Nginx đọc. |
| `secrets.db_password` và `services.db.secrets` | Chỉ service `db` được mount secret ở `/run/secrets/db_password`. |
| `db.healthcheck` | Gọi `pg_isready` trong container để kiểm tra PostgreSQL. |
| `web.depends_on.db.condition` | Chờ `db` healthy mới khởi tạo `web`. |

**Điểm cần quan sát:** secret `db_password` dù có khai báo cấp cao nhất vẫn **không được mount vào `web`**, vì `web` không liệt kê nó trong `services.web.secrets`. Tương tự, named volume chỉ được gắn cho `db`, không gắn cho `web`.

### 7.4. Kiểm tra cú pháp và cấu hình trước khi khởi chạy

Trong thư mục chứa `compose.yaml`, chạy:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

Kỳ vọng:

- `docker compose version` in phiên bản Compose plugin.
- `docker compose config --quiet` thoát thành công, không cần in toàn bộ cấu hình đã nội suy.
- `docker compose config --services` liệt kê `web` và `db`.

Nếu file `nginx/default.conf` hoặc `secrets/db_password.txt` chưa được tạo ở đường dẫn phù hợp, hãy hoàn tất bước 7.1 trước khi kết luận cấu hình đã sẵn sàng.

**Phạm vi của `config`:** lệnh xác minh cấu trúc Compose và cách đọc các trường; nó **không** chứng minh Nginx có thể đọc config, PostgreSQL có thể truy cập secret hay volume đủ quyền ghi. Những việc đó cần kiểm tra runtime.

### 7.5. Khởi động và xác minh runtime

Khi Docker Engine đã hoạt động và có thể tải image:

```bash
docker compose up -d
docker compose ps
```

Mở trình duyệt ở `http://127.0.0.1:8080`. Nếu Nginx được cấu hình đúng, bạn sẽ thấy dòng `Docker Compose demo is ready`.

Kiểm tra file config đã cấp cho Nginx:

```bash
docker compose exec web nginx -t
```

Kiểm tra PostgreSQL và secret **không in giá trị mật khẩu**:

```bash
docker compose exec db pg_isready -U demo -d demo
docker compose exec db sh -c 'test -s /run/secrets/db_password && echo "secret file present"'
```

Nếu cần xem sự cố:

```bash
docker compose logs web
docker compose logs db
docker compose ps -a
```

Thường gặp các nguyên nhân: thiếu file nguồn, sai đường dẫn `target`, lỗi cú pháp Nginx, cổng host đã bị chiếm, Docker Engine chưa chạy, thiếu quyền file secret hoặc PostgreSQL cần thời gian khởi tạo.

### 7.6. Chứng minh named volume giữ dữ liệu sau `down`

Khi database đã healthy, tạo một bảng thử và ghi một hàng:

```bash
docker compose exec db psql -U demo -d demo -c 'CREATE TABLE IF NOT EXISTS lesson_marker (id integer PRIMARY KEY);'
docker compose exec db psql -U demo -d demo -c 'INSERT INTO lesson_marker (id) VALUES (1) ON CONFLICT DO NOTHING;'
```

Dừng và xóa container cùng network của project, **giữ volume**:

```bash
docker compose down
```

Khởi động lại rồi kiểm tra dữ liệu:

```bash
docker compose up -d
docker compose exec db psql -U demo -d demo -c 'SELECT * FROM lesson_marker;'
```

Kết quả mong đợi có hàng `id = 1`. Dữ liệu còn vì thư mục PostgreSQL được mount vào named volume, không nằm chỉ ở lớp filesystem của container cũ.

Khi kết thúc bài, dừng stack:

```bash
docker compose down
```

Không dùng `docker compose down -v` nếu bạn muốn giữ lại dữ liệu để thực hành tiếp. Nếu muốn xóa sạch **dữ liệu học tập** trong volume, phải xác nhận đúng project và tài nguyên trước khi chủ động xóa.

## 8. Các lỗi cấu trúc thường gặp và cách sửa

### 8.1. Khai báo tài nguyên nhưng quên gắn vào service

**Sai kỳ vọng:**

```yaml
services:
  api:
    image: example/api

secrets:
  api_token:
    file: ./secrets/token.txt
```

Secret đã được khai báo, nhưng `api` không có `secrets: [api_token]` nên không được cấp file secret. Nguyên tắc tương tự áp dụng với configs, volumes và custom networks.

### 8.2. Nhầm named volume với đường dẫn thư mục host

```yaml
services:
  app:
    image: example/app
    volumes:
      - app_data:/data       # named volume
      - ./src:/app           # bind mount từ thư mục host

volumes:
  app_data:
```

Không khai báo `./src` ở khối `volumes` cấp cao nhất. Đường dẫn `./src` có ý nghĩa gắn thư mục host; tên `app_data` mang ý nghĩa tài nguyên volume do Docker quản lý.

### 8.3. Không có network chung nhưng vẫn kết nối theo tên

Nếu `web` chỉ ở `frontend` và `db` chỉ ở `backend`, việc `web` gọi `db:5432` sẽ không hoạt động trên các mạng riêng biệt ấy. Cấp cho service trung gian (ví dụ `api`) quyền tham gia cả hai mạng, hoặc điều chỉnh thiết kế. Đừng mở port database lên host chỉ để che lỗi kết nối mạng nội bộ.

### 8.4. Dùng `configs` hoặc `environment` cho mật khẩu thật

Config thường dễ đọc đối với tiến trình được gắn. Biến môi trường có thể hiện trong cấu hình hoặc log. Nếu ứng dụng hỗ trợ đọc file, dùng `secrets` và kiểm soát nguồn secret. Nếu ứng dụng chỉ nhận biến môi trường, đánh giá riêng cách cung cấp và giới hạn truy cập thay vì nghĩ đổi tên biến thành `SECRET_*` là đủ an toàn.

### 8.5. Đổi mật khẩu nguồn nhưng database vẫn dùng mật khẩu cũ

Nếu PostgreSQL đã khởi tạo dữ liệu trong `db_data`, thay file `secrets/db_password.txt` **không tự cập nhật** user/password đã lưu trong database. Cần quy trình đổi mật khẩu SQL phù hợp; không xóa volume để sửa lỗi vì sẽ mất dữ liệu.

### 8.6. Nhầm `depends_on` với khả năng tự phục hồi ứng dụng

`depends_on: [db]` chỉ đảm bảo thứ tự khởi động phụ thuộc, không đợi database sẵn sàng. `condition: service_healthy` thêm điều kiện readiness ban đầu, nhưng ứng dụng vẫn cần xử lý retry nếu database mất kết nối sau khi đã khởi động.

### 8.7. Lạm dụng `external: true`

`external: true` cho network hoặc volume nghĩa là tài nguyên phải tồn tại trước do hệ thống khác quản lý; Compose sẽ không tự tạo nếu thiếu. Chỉ dùng khi nhiều project hoặc hệ thống cần chung tài nguyên với vòng đời độc lập. Với dự án nhỏ, khai báo network/volume bình thường thường dễ tái tạo hơn.

## 9. Cách đánh giá một thiết kế Compose mới

Khi xem cấu hình một stack khác, hãy lần lượt hỏi:

1. **Services:** có những tiến trình nào? Service nào công bố cổng ra host? Có healthcheck cho dependency quan trọng không?
2. **Networks:** ai cần nói chuyện với ai? Những service nào không nên có network chung? Backend có cần network nội bộ không?
3. **Volumes:** dữ liệu nào cần bền vững? Có backup/restore chưa? Thao tác `down -v` có làm mất dữ liệu cần giữ không?
4. **Configs:** service cần file cấu hình nào? Nguồn file nằm ở đâu và được mount đúng `target` không?
5. **Secrets:** giá trị nhạy cảm được tạo, cấp quyền và đọc thế nào? Service nào thực sự cần nhận? Source secret có được bảo vệ ngoài Git không?

### Bài tập tự đánh giá

Một nhóm có API, PostgreSQL, Redis và reverse proxy. API phải dùng PostgreSQL và Redis; proxy chỉ cần nói chuyện với API. Hãy vẽ hoặc viết lại các khối Compose để:

- Proxy ở network `frontend`, API ở cả `frontend` và `backend`, database/Redis chỉ ở `backend`.
- PostgreSQL có named volume cho dữ liệu, có healthcheck và API chờ trạng thái healthy lúc khởi động.
- Reverse proxy nhận file config, PostgreSQL nhận secret mật khẩu; không cấp secret đó cho proxy.
- API có biến môi trường thông thường (ví dụ `LOG_LEVEL`) và kết nối database qua tên service `db`, không dùng IP hardcode.
- Có thể chạy `docker compose config --quiet` trước khi `up` và kiểm tra riêng dữ liệu còn lại sau `down`.

**Tiêu chí đạt:** Bạn giải thích được **vì sao từng tài nguyên xuất hiện ở cấp cao nhất**, **service nào tham chiếu tài nguyên đó**, và **điều gì xảy ra khi service/container bị tạo lại**. Mỗi tài nguyên có trách nhiệm riêng, nên một khối không được dùng để thay thế tùy tiện khối khác.

## Tài liệu tham khảo

- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/) — cấu trúc chính thức của `compose.yaml`.
- [Services top-level element](https://docs.docker.com/reference/compose-file/services/) — thuộc tính và vòng đời service.
- [Networks top-level element](https://docs.docker.com/reference/compose-file/networks/) và [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — mạng mặc định, mạng tùy chỉnh, DNS và cách ly.
- [Volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/) — named volume, external và driver.
- [Configs top-level element](https://docs.docker.com/reference/compose-file/configs/) — cung cấp file cấu hình cho service.
- [Secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/) và [Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — secret nguồn file/environment và gắn theo service.
- [Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` và healthcheck.
- [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) và [docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — kiểm tra cấu hình và quản lý vòng đời tài nguyên.
