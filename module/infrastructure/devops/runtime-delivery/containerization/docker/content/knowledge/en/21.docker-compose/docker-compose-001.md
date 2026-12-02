# Compose giải quyết việc mô tả và chạy ứng dụng nhiều container

## 1. Bài toán: một ứng dụng không chỉ có một container

Một dịch vụ web trong thực tế thường có nhiều thành phần: reverse proxy nhận HTTP, API xử lý nghiệp vụ, cơ sở dữ liệu hoặc cache lưu trạng thái, đôi khi thêm queue, worker và công cụ quan sát. Có thể tạo từng container bằng nhiều lệnh `docker run`, nhưng khi số lượng thành phần tăng, cách này nhanh chóng trở nên khó duy trì:

- Người mới tham gia không biết phải chạy container nào trước, gắn vào network nào và dùng cổng nào.
- Các container cần tìm nhau qua tên, nhưng nếu dùng địa chỉ IP được gán động hoặc sai network thì kết nối thất bại.
- Mỗi môi trường có cách truyền environment variables, bind mounts, named volumes và giới hạn tài nguyên khác nhau.
- Khi dừng, khởi động lại hoặc cập nhật image, người vận hành phải nhớ chuỗi lệnh và thứ tự thao tác.
- Cần phiên bản hóa cấu hình hạ tầng chạy ứng dụng bên cạnh mã nguồn, thay vì chỉ ghi hướng dẫn thủ công.
- Dữ liệu như database phải nằm trong volume bền vững, không bị mất khi container được tạo lại.

**Docker Compose** giải quyết việc này bằng một **mô hình khai báo** cho ứng dụng gồm nhiều service. Bạn mô tả các service, image/build, network, volume, port, cấu hình môi trường và quan hệ phụ thuộc trong một hoặc nhiều tệp YAML. Sau đó, `docker compose` dùng Docker Engine để tạo và quản lý những đối tượng tương ứng trong phạm vi một **project**.

Bài thuộc chương **Docker Compose** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Nó nối kiến thức Docker Engine, image, container, Dockerfile, BuildKit, network và persistent storage với kỹ năng triển khai nhiều container, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và xử lý lỗi vận hành.

Sau bài học, bạn có thể:

1. Giải thích Compose **giải quyết vấn đề nào** và các giới hạn của nó.
2. Phân biệt **Compose Specification**, plugin CLI `docker compose`, Docker Engine và Dockerfile.
3. Hiểu các khối `services`, `networks`, `volumes`, `configs`, `secrets`, project name.
4. Phân biệt `build:` với `image:`, service/container với image và bản khai báo với trạng thái thực.
5. Biết cách giao tiếp service-to-service bằng DNS nội bộ và phân biệt `ports` với `expose`.
6. Hiểu `depends_on`, healthcheck, restart policy và vì sao thứ tự khởi động không thay sự sẵn sàng của ứng dụng.
7. Dựng một ứng dụng có ba service **Nginx → Python API → Redis** từ tệp Compose và Dockerfile mẫu.
8. Sử dụng `docker compose config`, `up`, `ps`, `logs`, `exec`, `run`, `build`, `pull`, `stop` và `down` an toàn.
9. Bảo vệ volume dữ liệu, secrets, credentials, registry/image nguồn và các published ports.
10. Chẩn đoán các lỗi thường gặp khi vận hành ứng dụng nhiều container.

## 2. Compose là gì và nằm ở đâu trong kiến trúc Docker?

### 2.1 Compose không phải một Docker Engine thứ hai

Docker Engine (daemon) cung cấp API để tạo, chạy, dừng, kết nối network và quản lý volume/image của container. **Compose là công cụ và mô hình khai báo đứng phía trên Engine**: nó đọc YAML, xử lý cấu hình và yêu cầu Engine tạo các đối tượng cần thiết.

```mermaid
flowchart TB
    DEV["Nhà phát triển / CI"] --> CLI["docker compose CLI"]
    FILE["compose.yaml và các tệp bổ sung"] --> CLI
    CLI --> ENGINE["Docker Engine API"]
    ENGINE --> NET["Project networks"]
    ENGINE --> VOL["Named volumes / bind mounts"]
    ENGINE --> WEB["Container(s) service web"]
    ENGINE --> API["Container(s) service api"]
    ENGINE --> DB["Container(s) service database/cache"]
    DOCKERFILE["Dockerfile + BuildKit"] --> IMAGE["Image được build"]
    IMAGE --> ENGINE
    REGISTRY["Image registry"] --> ENGINE
```

Khi thực thi `docker compose up`, Compose có thể thực hiện nhiều việc: build hoặc lấy image nếu cần, tạo network/volume, tạo container, nối mạng, truyền cấu hình và khởi động các service. Nhưng **container thực sự vẫn do Docker Engine chạy**, dùng kernel/resource isolation của môi trường bên dưới.

Trong hệ sinh thái Docker hiện đại, lệnh phổ biến là **`docker compose`** (cách viết có dấu cách), thường triển khai qua Compose CLI plugin. Lệnh **`docker-compose`** có dấu gạch nối xuất hiện trong nhiều tài liệu cũ, liên quan bản Compose standalone/legacy; không mặc định hai phiên bản có hành vi và hỗ trợ hoàn toàn giống nhau.

### 2.2 Compose Specification khác công cụ thực thi

**Compose Specification** mô tả mô hình cấu hình cho các service, network, volume và các thành phần khác. **Docker Compose** là một triển khai dùng mô hình đó cùng Docker CLI/Engine.

Điều này quan trọng vì:

- Khả năng hỗ trợ từng thuộc tính phụ thuộc **phiên bản Compose** và môi trường chạy.
- Một số thuộc tính có ý nghĩa khác nhau hoặc chỉ được hỗ trợ khi dùng môi trường điều phối nhất định.
- Không nên nhìn một tệp YAML là bằng chứng mọi lựa chọn sẽ được Engine/kernel thực thi trên mọi platform.
- Cần xác minh kết quả thực với `docker compose config` và `docker inspect`, thay vì chỉ tin vào nội dung file.

Các bản Compose hiện đại không yêu cầu trường top-level `version: "3"` hoặc `version: "3.8"` như nhiều ví dụ cũ. Trường `version` ở Compose mới được xem là lỗi thời mang tính thông tin; thường nên **bỏ trường đó** và viết theo Compose Specification mà phiên bản CLI đang hỗ trợ.

### 2.3 Phạm vi thích hợp của Compose

Compose đặc biệt hữu ích cho:

- **Môi trường phát triển:** khởi động API, database, cache, queue, mock service với một lệnh.
- **Integration testing:** dựng cùng topology nhiều service trên runner được chuẩn bị.
- **Ứng dụng nhỏ trên một Docker Engine:** quản lý tập service bằng YAML version-controlled.
- **Tái hiện lỗi:** chuẩn hóa các container, network và environment cần để tái hiện sự cố.
- **Local demo:** bàn giao cấu hình thử nghiệm cho thành viên mới.
- **Triển khai có quy trình:** sử dụng Compose cùng CI/CD, secrets, registry và hệ thống giám sát khi yêu cầu phù hợp.

Compose standalone **không tự trở thành orchestrator nhiều host** chỉ vì YAML có nhiều service. Nó không thay thế Docker Swarm, Kubernetes hoặc hệ thống scheduler có khả năng placement, tự phục hồi node và điều phối nhiều máy theo mô hình riêng. Lệnh `docker compose up` thông thường làm việc với **một Docker Engine được chọn bởi Docker context**; Engine đó có thể nằm trên host từ xa.

## 3. Từ nhiều lệnh Docker rời rạc sang một bản khai báo

### 3.1 Nếu không dùng Compose

Giả sử ứng dụng cần API và cache. Quy trình thủ công có thể gồm:

```bash
docker network create demo-net

docker run -d --name cache \
  --network demo-net \
  redis:7.4-alpine

docker run -d --name api \
  --network demo-net \
  -e CACHE_HOST=cache \
  -p 127.0.0.1:18080:8080 \
  example-api:dev
```

Các tên/image trong ví dụ là minh họa; `example-api:dev` phải tồn tại trước thì lệnh API mới chạy. Hai lệnh `docker run` tạo hai container nhưng không lưu một **mô tả tập trung** về topology và cấu hình. Nếu đổi máy hoặc xóa container, người vận hành phải biết các tham số để tạo lại.

### 3.2 Compose mô tả cùng ý định ở dạng khai báo

```yaml
services:
  cache:
    image: redis:7.4-alpine

  api:
    image: example-api:dev
    environment:
      CACHE_HOST: cache
    ports:
      - "127.0.0.1:18080:8080"
    depends_on:
      - cache
```

Compose thông thường sẽ tạo một **project network mặc định** và nối hai service vào đó. API có thể gọi tên `cache` trên network chung. Tuy nhiên, `depends_on` dạng ngắn trong ví dụ chủ yếu xác định **thứ tự khởi động và dừng**, không bảo đảm Redis đã sẵn sàng nhận lệnh; muốn đợi điều kiện khỏe mạnh cần healthcheck và dạng `condition: service_healthy` khi được hỗ trợ.

**Giá trị lớn nhất** của Compose không phải giảm vài dòng lệnh. Nó làm rõ **ý định triển khai** có thể đọc, review, version-control và lặp lại giữa các thành viên/môi trường. Trong thực tế, file Compose, Dockerfile, cấu hình runtime và secrets vẫn phải được quản lý có kỷ luật.

### 3.3 Khai báo trạng thái không có nghĩa ứng dụng luôn đạt trạng thái mong muốn

Compose cố gắng tạo/cập nhật các đối tượng khi bạn chạy lệnh như `up`. Nhưng một API có thể báo `running` mà chưa kết nối được database; một container có thể khởi chạy rồi crash; một máy chủ có thể mất điện.

Compose không phải hệ thống giám sát liên tục mọi trạng thái nghiệp vụ. Cần phân biệt:

- **Cấu hình khai báo:** mong muốn service nào, image nào, port và volume nào.
- **Trạng thái Docker Engine:** container hiện có, đang chạy/đã thoát, network và mounts.
- **Sức khỏe ứng dụng:** HTTP readiness, kết nối DB, xử lý request, metric và các bất biến nghiệp vụ.
- **Khả năng phục hồi:** restart policy, backup/restore, monitoring, alerting và quy trình triển khai.

## 4. Cấu trúc của một tệp Compose cơ bản

Một file thường có tên `compose.yaml`, `compose.yml` hoặc tên được chỉ định rõ qua `-f`. Một ví dụ gọn:

```yaml
name: my-app

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend

  worker:
    build:
      context: ./worker
      dockerfile: Dockerfile
    environment:
      LOG_LEVEL: info
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  app_data: {}
```

Đây là ví dụ cấu trúc, không phải stack production hoàn chỉnh. Muốn `worker` build được, thư mục `./worker` và Dockerfile phải tồn tại, hợp lệ.

### 4.1 Các thành phần chính

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `name` | Tên project mặc định cho mô hình Compose | `my-app` |
| `services` | Các đơn vị ứng dụng được quản lý như container(s) | `web`, `api`, `cache` |
| `image` | Image tham chiếu từ local store/registry | `nginx:stable-alpine` |
| `build` | Cách build image từ context và Dockerfile | `build.context: .` |
| `command` | Ghi đè command mặc định của image | `["python", "app.py"]` |
| `entrypoint` | Ghi đè entrypoint khi cần | Một executable phù hợp image |
| `environment` | Biến môi trường được truyền vào container | `LOG_LEVEL: info` |
| `ports` | Publish cổng host → container | `"127.0.0.1:8080:80"` |
| `expose` | Mô tả cổng phục vụ kết nối nội bộ, không publish ra host | `"8080"` |
| `networks` | Những network service tham gia | `frontend`, `backend` |
| `volumes` ở service | Bind mount/named volume gắn vào container | `app_data:/var/lib/app` |
| `volumes` top-level | Khai báo named volumes do Compose quản lý | `app_data: {}` |
| `healthcheck` | Cách kiểm tra sức khỏe tiến trình/dịch vụ | CMD hoặc CMD-SHELL với timeout |
| `depends_on` | Quan hệ phụ thuộc khi startup/shutdown | `condition: service_healthy` |
| `restart` | Chính sách restart container do Engine hỗ trợ | `unless-stopped` |
| `profiles` | Bật các service tùy chọn theo nhóm | `["debug"]` |
| `secrets` / `configs` | Cung cấp dữ liệu cấu hình/nhạy cảm theo khả năng triển khai | File được mount vào service |

**YAML yêu cầu thụt lề nhất quán.** Dùng khoảng trắng thay vì tab, tránh đặt nhầm thuộc tính của một service ra ngoài `services` hoặc dùng sai kiểu dữ liệu của trường.

### 4.2 Service không đồng nghĩa một image

Hai service có thể cùng dùng một image nhưng có command, environment hoặc network khác nhau. Ví dụ `api` và `worker` có thể cùng image ứng dụng nhưng chạy hai lệnh riêng. Ngược lại, một service có thể được scale thành nhiều container trong phạm vi Compose/Engine hỗ trợ.

**Image** là artifact phần mềm, **service** là ý định chạy một vai trò trong Compose, còn **container** là thực thể runtime do Engine tạo. Khi debug, xác định rõ đang nói tới khái niệm nào.

### 4.3 Project name và cô lập nhóm tài nguyên

Compose nhóm đối tượng theo **project**. Tên project có thể lấy từ top-level `name`, flag `-p`, biến môi trường hoặc cách CLI xác định mặc định, theo quy tắc ưu tiên của phiên bản Compose đang dùng.

Ví dụ:

```bash
docker compose -p checkout-dev config
docker compose -p checkout-dev up -d
docker compose -p checkout-dev ps
```

Các lệnh trên phải chạy trong một project Compose hợp lệ. Dùng `-p checkout-dev` giúp định danh group tài nguyên rõ ràng, hữu ích khi một máy chứa nhiều môi trường.

Đừng mặc định tên container/network/volume chính xác chỉ dựa vào tên thư mục. Kiểm tra bằng `docker compose ps`, `docker network ls` và `docker volume ls`. Tránh dùng `container_name` nếu không cần: tên cố định có thể gây xung đột giữa project và cản trở scale service.

## 5. Networking: service name và cổng nội bộ

### 5.1 Compose tạo kết nối bằng network chung

Trong Compose standalone với Docker Engine phổ biến, các service không khai báo `networks` thường nằm trên một user-defined default network của project, nơi chúng có thể phân giải nhau bằng **tên service** qua DNS của Docker.

```mermaid
flowchart LR
    USER["Browser trên Docker host"] -->|"127.0.0.1:18080"| WEB["web / Nginx :80"]
    WEB -->|"http://api:8080"| API["api / Python :8080"]
    API -->|"cache:6379"| CACHE["cache / Redis :6379"]
    NET["User-defined Docker network"] -.-> WEB
    NET -.-> API
    NET -.-> CACHE
```

Ở hình minh họa, tên `api` và `cache` được phân giải **bên trong network chung**. Không cần biết IP Docker cấp cho mỗi container; IP có thể đổi khi recreate.

### 5.2 `localhost` trong container không phải container khác

Nếu API chạy trong một container và Redis trong container khác, cấu hình:

```text
REDIS_HOST=localhost
REDIS_PORT=6379
```

thường **sai**: `localhost` ở phía API chỉ tới loopback của chính API container. Cấu hình thích hợp khi hai service cùng network:

```yaml
environment:
  CACHE_HOST: cache
```

Ứng dụng dùng `cache:6379`, không dùng `127.0.0.1:6379`. DNS trả tên không đảm bảo service đã khỏe; cần retry/backoff và/hoặc healthcheck/readiness.

### 5.3 `ports` không phải `expose`

Ví dụ:

```yaml
services:
  api:
    image: example-api:dev
    expose:
      - "8080"
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

- `ports:` tạo published port trên Docker host, ví dụ host loopback cổng 18080 tới cổng 80 của container web.
- `expose:` biểu thị cổng phục vụ giữa các service, **không tự publish ra host**.
- Trên user-defined bridge, khả năng kết nối container-to-container phụ thuộc network chung và listener; khai báo `expose` **không phải điều kiện bắt buộc** để hai container cùng network nói chuyện.
- `EXPOSE` trong Dockerfile cũng chỉ là metadata/cấu hình dự kiến, không tự publish.
- Nên **không publish** Redis/database nếu chỉ API cần sử dụng nội bộ.

Nếu Docker CLI đang dùng **Docker context từ xa**, host IP/cổng publish thuộc host chạy **Docker daemon**, không phải loopback trên laptop của người dùng. Với host khác, không nên mặc định `curl 127.0.0.1:18080` trên laptop có thể đi đến daemon từ xa.

### 5.4 Tách frontend và backend

Compose cho phép cấu hình nhiều network:

```yaml
services:
  web:
    image: nginx:stable-alpine
    networks: [frontend, backend]
    ports:
      - "127.0.0.1:18080:80"

  api:
    image: example-api:dev
    networks: [backend]

  cache:
    image: redis:7.4-alpine
    networks: [backend]

networks:
  frontend: {}
  backend:
    internal: true
```

Web có thể nói chuyện với API qua backend, còn API và cache không trực tiếp publish cổng host. `internal: true` hướng tới hạn chế đường kết nối ra ngoài từ network theo cơ chế Docker Engine; **không thay** authentication, TLS, firewall, quyền runtime và chính sách Docker host. Nếu một container tham gia cả backend và network khác có egress, đừng suy ra toàn bộ egress của container đều bị chặn.

## 6. Dữ liệu: named volumes, bind mounts và vòng đời container

### 6.1 Vì sao cần volume?

Filesystem writable layer của container thường không phải nơi an toàn để giữ dữ liệu phải tồn tại sau khi container bị xóa. Với dữ liệu quan trọng, cần **named volume**, bind mount hoặc storage backend do ứng dụng/quy trình lựa chọn.

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Ví dụ chỉ minh họa PostgreSQL 17 với path dữ liệu phù hợp dòng phiên bản này. Tệp `./secrets/db_password.txt` cần được tạo và bảo vệ bên ngoài source control. Nó **không phải Compose lab chính** của bài, và chưa bao gồm chính sách vận hành/backup production.

Đặc điểm:

- `pg_data` là named volume Compose quản lý, thường tồn tại khi container bị recreate.
- `/var/lib/postgresql/data` là đường dẫn trong container PostgreSQL 17; không dùng một path cố định cho mọi major version mà không kiểm tra image.
- `secrets` cho phép file secret được đưa vào container theo cách triển khai hỗ trợ; Compose local **không tự là hệ thống quản lý secret được mã hóa toàn diện**.
- Cần backup/restore thử, ownership, permissions và giám sát dung lượng riêng cho dữ liệu bền vững.

### 6.2 Bind mount phù hợp cho cấu hình và mã nguồn local

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
```

Bind mount ánh xạ file/thư mục từ filesystem của **Docker host** vào container. Trong Docker Desktop có lớp chia sẻ filesystem riêng cho máy người dùng; với Engine remote, đường dẫn bind được hiểu trên host daemon theo cơ chế triển khai.

Dùng `read_only: true` cho file cấu hình khi container chỉ cần đọc. Không bind cả thư mục nhạy cảm hoặc Docker socket vào container để “tiện debug” nếu không thật sự cần.

### 6.3 Các lệnh nào có thể làm mất dữ liệu?

| Lệnh / hành động | Ảnh hưởng thông thường | Lưu ý |
| --- | --- | --- |
| `docker compose stop` | Dừng các container của project | Không tự xóa named volume |
| `docker compose start` | Khởi động container đã có | Không tạo lại toàn bộ cấu hình từ đầu |
| `docker compose up -d` | Tạo/cập nhật và chạy service | Có thể recreate container khi image/config thay đổi |
| `docker compose down` | Gỡ containers và các networks được quản lý bởi project | Mặc định giữ named volumes, nhưng cần kiểm tra phạm vi project |
| `docker compose down --volumes` | Có thể xóa named volumes được khai báo và anonymous volumes liên quan | **Nguy hiểm với database và dữ liệu thật** |
| `docker volume rm` / `docker volume prune` | Xóa volume theo phạm vi và điều kiện | Không dùng như lệnh dọn thường nhật trên Engine chia sẻ |

**Volume không phải backup.** Việc dữ liệu sống qua một lần `up`/`down` không bảo vệ khỏi mất host, xóa nhầm, lỗi ứng dụng hoặc corrupted database.

## 7. Thứ tự khởi động, sức khỏe và khả năng sẵn sàng

### 7.1 `depends_on` dạng ngắn chỉ giải quyết một phần

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      - cache
  cache:
    image: redis:7.4-alpine
```

Dạng này yêu cầu Compose xem xét thứ tự của các service và có thể khởi động cache trước API, nhưng **cache container running** không đồng nghĩa Redis đã hoàn tất khởi tạo và chấp nhận kết nối. Tình trạng race vẫn có thể xảy ra.

### 7.2 Đợi service khỏe với healthcheck

```yaml
services:
  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example-api:dev
    depends_on:
      cache:
        condition: service_healthy
```

Với Compose hỗ trợ điều kiện này, API sẽ được khởi động sau khi cache **healthy**, thay vì chỉ sau khi container cache được tạo. Nhưng có ba điều cần nhớ:

1. **Healthcheck phải đo đúng điều kiện cần.** Kiểm tra một TCP port mở không đồng nghĩa database đã sẵn sàng phục vụ các truy vấn nghiệp vụ.
2. **Sẵn sàng lúc startup không bảo đảm luôn khỏe về sau.** API vẫn cần timeout, retry/backoff và xử lý cache mất kết nối trong runtime.
3. **Không mặc định Compose tự restart/downstream services theo mọi lần upstream unhealthy.** `depends_on` không thay thế cơ chế phục hồi ứng dụng và quy trình điều phối.

### 7.3 `service_started`, `service_healthy`, `service_completed_successfully`

Trong các phiên bản Compose hỗ trợ dạng dài, có thể gặp:

| Điều kiện | Ý nghĩa phù hợp |
| --- | --- |
| `service_started` | Service phụ thuộc đã được khởi động theo logic Compose |
| `service_healthy` | Service có healthcheck và đã được báo healthy |
| `service_completed_successfully` | Service kiểu job khởi chạy một lần đã hoàn tất với kết quả thành công |

Dùng `service_completed_successfully` cho tác vụ setup/migration **chỉ khi** công việc có thể chạy lại một cách an toàn (idempotent), không chứa race và đã được thiết kế làm gate. Không tự gộp migration vào healthcheck vì probe có thể chạy định kỳ.

### 7.4 Restart policy xử lý process lifecycle, không xử lý mọi lỗi ứng dụng

```yaml
services:
  api:
    image: example-api:dev
    restart: unless-stopped
```

`restart: unless-stopped` liên quan Docker Engine restart container theo điều kiện chính sách, **không tự sửa schema database, network partition, cấu hình sai hay ứng dụng trả HTTP 500 trong khi process vẫn chạy**.

Một container `unhealthy` không mặc nhiên bị restart bởi Docker Compose standalone chỉ vì healthcheck trả lỗi. Cần giám sát, alert, retry và cơ chế phục hồi phù hợp ngoài Compose khi muốn hành vi phức tạp hơn.

## 8. Build image bằng Dockerfile và chạy bằng Compose

### 8.1 Phân tách rõ Dockerfile và Compose

**Dockerfile** định nghĩa cách xây image: base image, `COPY`, `RUN`, `USER`, `ENTRYPOINT`/`CMD`. **Compose** định nghĩa cách **sử dụng image**: số service, môi trường, network, port, volumes, dependencies, resource options.

```mermaid
flowchart LR
    SRC["Source app + Dockerfile"] --> BUILDKIT["Docker build / BuildKit"]
    BUILDKIT --> IMG["Image artifact"]
    IMG --> SERVICE["Compose service api"]
    FILE["compose.yaml"] --> SERVICE
    SERVICE --> ENGINE["Docker Engine chạy container"]
    ENGINE --> NETWORK["Networks / ports"]
    ENGINE --> STORAGE["Volumes / mounts"]
```

Một Compose service có thể dùng:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: example-api:dev
```

Ở đây, `build` cho biết cách tạo image, còn `image` đặt tên/tham chiếu image dùng cho service. Quy tắc pull/build khi có cả hai có thể phụ thuộc `pull_policy`, trạng thái local image, lệnh CLI và phiên bản Compose. Muốn rõ ràng trong lab, dùng `docker compose up -d --build` để yêu cầu build trước khi chạy.

### 8.2 Dockerfile cho production khác cấu hình runtime

Đừng lưu password bằng `ARG`/`ENV` trong Dockerfile hoặc copy `.env` vào image. Các giá trị runtime được đưa qua Compose/secret manager theo chính sách. Dù Compose giúp quản lý nhiều service, việc xây image vẫn cần BuildKit, dependency lockfiles, base image còn hỗ trợ và quy trình scan.

Trong production, ưu tiên image được build/test tại CI, đẩy lên registry, **pin digest hoặc tag bất biến** theo chính sách và promote chính artifact đó qua các môi trường. Tránh mỗi server tự build image khác nhau từ source/registry tag trôi rồi nghĩ mọi nơi đang chạy cùng version.

### 8.3 Compose không tự đảm bảo version dependency

Một image tên `nginx:stable-alpine` hoặc `redis:7.4-alpine` là tag có thể cập nhật. File Compose ghi tag không chứng minh những byte image tại hai thời điểm giống nhau. Trong pipeline nhạy cảm, quản lý digest, release record, SBOM/provenance, quét lỗ hổng và kế hoạch cập nhật base/dependency.

## 9. Thực hành hoàn chỉnh: Nginx → Python API → Redis

**Mục tiêu:** tạo một ứng dụng thực sự có ba service, một cổng public trên loopback, một backend network, service discovery qua DNS, healthchecks và quan hệ khởi động. Chỉ dùng Python standard library để API không cần tải dependency package từ PyPI trong lúc build.

**Điều kiện:** Docker Engine với Linux containers và Compose CLI plugin hoạt động, có thể pull `nginx:stable-alpine`, `python:3.13-slim-bookworm` và `redis:7.4-alpine`; máy lab đủ tài nguyên. Bài viết không chạy các container này trên hệ thống của bạn. Chỉ thực hiện trong một thư mục **lab riêng**, không chạy `docker compose down` trên repository chứa workload thật.

### 9.1 Cấu trúc thư mục

```text
compose-multi-001/
├── compose.yaml
├── Dockerfile
├── app.py
├── nginx.conf
└── .dockerignore
```

Tên project được khai báo trong YAML để tránh phụ thuộc tên thư mục. Cần bảo đảm project name và host port 18080 chưa được hệ thống khác dùng.

### 9.2 Tạo ứng dụng Python HTTP

Tạo `app.py`:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import socket


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def redis_ping():
    # Redis RESP: PING. Phù hợp duy nhất với Redis lab không bật xác thực.
    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2.0) as conn:
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        reply = conn.recv(64)
    return reply.startswith(b"+PONG")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status, body = 200, b"alive\n"
        elif self.path in ("/ready", "/"):
            try:
                ready = redis_ping()
            except (OSError, ValueError):
                ready = False
            status = 200 if ready else 503
            body = b"api and cache ready\n" if ready else b"cache unavailable\n"
        else:
            status, body = 404, b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Ý nghĩa:

- API lắng nghe `0.0.0.0:8080` **bên trong container**, để web service trên cùng network có thể kết nối.
- `GET /health` là phép kiểm tra process HTTP cơ bản, không đòi Redis.
- `GET /ready` và `GET /` thử `PING` tới Redis theo tên `cache` và trả HTTP 503 khi không thể kết nối.
- Dùng Redis RESP trực tiếp là **mẹo học giao thức mạng** cho demo; dự án thực cần Redis client, authentication/TLS, timeout và pooling phù hợp.
- `HTTPServer` ở đây là server một tiến trình đơn giản, **không phải production web server**. Không dùng làm mẫu triển khai production có tải thật.

### 9.3 Dockerfile cho Python API

Tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

WORKDIR /app
COPY app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65532:65532
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

Image không chứa Redis server hay Nginx. Nó chỉ chạy API. Việc dùng UID/GID không phải root giảm đặc quyền, còn cấu hình network, dependencies, healthcheck và cổng host sẽ nằm trong Compose. Đối với production cần kiểm soát digest, cập nhật base image và quét lỗ hổng.

### 9.4 Nginx reverse proxy tới API theo DNS service name

Tạo `nginx.conf`:

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Nginx gọi `api:8080` qua mạng chung của Compose. `api` là **service name**, không phải IP cố định. Nếu API container được recreate, IP có thể thay đổi; cấu hình reverse proxy trong production cần xem xét DNS refresh/reload và hành vi khi upstream thay đổi. Với demo Compose đơn giản này, khởi động lại web khi cần là đủ để nghiên cứu điểm đó.

### 9.5 Compose file kết nối ba service

Tạo `compose.yaml`:

```yaml
name: compose-multi-001

services:
  cache:
    image: redis:7.4-alpine
    # Redis chỉ giữ dữ liệu tạm trong lab, không dùng cấu hình này cho DB thật.
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    networks:
      - backend

  api:
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
    networks:
      - backend

  web:
    image: nginx:stable-alpine
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
    networks:
      - frontend
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

Cách cấu hình thực hiện chính xác ý định:

| Service | Image hoặc build | Vai trò | Network | Cổng host |
| --- | --- | --- | --- | --- |
| `cache` | `redis:7.4-alpine` | Nhận `PING` từ API | `backend` | **Không publish** |
| `api` | Build từ `Dockerfile` | HTTP API, gọi Redis theo tên | `backend` | **Không publish** |
| `web` | `nginx:stable-alpine` | Reverse proxy HTTP | `frontend` và `backend` | Chỉ `127.0.0.1:18080` |

**Cảnh báo kỹ thuật:** Redis ở bài lab **không bật password/TLS và tắt persistence** bằng `--save "" --appendonly no`; chỉ dùng trong mạng lab, tuyệt đối không lấy nguyên cấu hình làm cơ sở dữ liệu hoặc cache công khai cho production. Không có volume lưu Redis vì bài học tập trung vào topology và vòng đời Compose. Nếu muốn dữ liệu bền vững, phải thiết kế volume, AOF/snapshot, backup và authentication riêng.

### 9.6 .dockerignore

Tạo `.dockerignore`:

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
backups/
```

Mục đích: không đưa các file không liên quan hoặc file nhạy cảm vào build context. Dù Dockerfile chỉ `COPY app.py`, việc loại bỏ file thừa giúp giảm nguy cơ vô tình đưa dữ liệu vào tương lai khi Dockerfile thay đổi. **Không xem .dockerignore là cơ chế quản lý secret tuyệt đối:** không lưu secret trong build context/source control ngay từ đầu.

### 9.7 Kiểm tra cấu hình trước khi chạy

Trong thư mục `compose-multi-001`:

```bash
docker version
docker compose version
docker context show
docker compose config
docker compose config --services
```

- `docker compose config` chuẩn hóa/hợp nhất cấu hình và phát hiện nhiều lỗi cú pháp/tham chiếu.
- `docker compose config --services` liệt kê tên service: `api`, `cache`, `web`.
- `docker context show` cho biết Engine đích. Nếu là Engine từ xa, bind mount `./nginx.conf` và published loopback có thể không hoạt động như bạn nghĩ; bài lab này giả định **Docker Engine local** hoặc môi trường đã được cấu hình chia sẻ tệp phù hợp.
- Một số cấu hình chứa giá trị secret qua environment interpolation; **không đưa output `docker compose config` có thông tin nhạy cảm lên log công khai**.

Trước khi chạy, xác nhận cổng 18080 chưa dùng và không có project khác mang tên `compose-multi-001` trên cùng Engine.

### 9.8 Build và khởi động toàn bộ ứng dụng

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50
```

Kết quả mong đợi khi các image được kéo/build thành công:

1. Compose tạo network `frontend` và `backend` theo project.
2. Cache container chạy và healthcheck Redis trả thành công.
3. API container được tạo/chạy; healthcheck `/ready` nhận phản hồi từ Redis.
4. Web/Nginx khởi động sau khi API được xác định healthy.
5. Lệnh `docker compose ps` cho thấy các service ở trạng thái chạy phù hợp.

`up -d` chạy ở chế độ detached. Nó **không tự chứng minh HTTP hoạt động**; cần kiểm tra tiếp. Nếu registry/network không khả dụng hoặc build thất bại, nhìn vào log và lỗi cụ thể, không coi các trạng thái trên là đã xảy ra.

### 9.9 Kiểm tra giao tiếp từng chặng

Trên host chạy Docker Engine local:

```bash
curl http://127.0.0.1:18080/
curl http://127.0.0.1:18080/health
curl http://127.0.0.1:18080/ready
```

Phản hồi mong đợi khi mọi service khỏe:

```text
api and cache ready
alive
api and cache ready
```

Ba dòng trên tương ứng **ba request riêng** và chỉ là kết quả dự kiến theo source mẫu.

Kiểm tra Redis từ container cache:

```bash
docker compose exec cache redis-cli ping
```

Kỳ vọng `PONG`.

Kiểm tra DNS của container API bằng Python đã có trong image:

```bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
```

Địa chỉ IP hiện ra thuộc network backend, có thể thay đổi sau khi recreate. Không copy IP này vào file cấu hình production.

### 9.10 Quan sát network và service health

```bash
docker compose ps
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
docker compose logs --tail=100 web
docker network ls
```

Có thể dùng `docker compose ps -a` để thấy service đã dừng, và `docker compose logs -f --tail=50` để theo dõi log khi cần.

Nếu API báo cache unavailable, hãy kiểm tra từ API: tên `cache` có phân giải không, TCP 6379 có kết nối được không, Redis healthy chưa, hoặc có cấu hình network khác khiến API và cache không còn chung network.

### 9.11 Thử lỗi có kiểm soát: cache dừng

Trong **lab riêng**:

```bash
docker compose stop cache
docker compose logs --tail=30 api
```

API đang chạy có thể tiếp tục tồn tại; request `/ready` hoặc `/` sẽ trả HTTP 503 khi không nối Redis. Healthcheck API có thể chuyển unhealthy. Điều này cho thấy **`depends_on` chỉ quản lý điều kiện lúc Compose tạo/khởi động theo hỗ trợ, không tự giữ mọi service phụ thuộc khỏe mãi**.

Khởi động lại cache:

```bash
docker compose start cache
docker compose ps
```

Khi Redis sẵn sàng, request API có thể hồi phục. Tùy thời điểm, healthcheck và chính sách ứng dụng, việc khởi động service lại không đồng nghĩa mọi request đang chờ tự hoàn tất. Chỉ làm thí nghiệm này trong môi trường học tập.

### 9.12 Dọn tài nguyên lab an toàn

```bash
docker compose down
```

Lệnh gỡ container và những network Compose quản lý trong project; không dùng `--volumes` ở dự án stateful mà chưa hiểu tác động. Bài lab chính không có named volume nên không yêu cầu thao tác xóa dữ liệu riêng. Nếu dùng project name trùng với workload khác, `down` có thể ảnh hưởng workload ấy; kiểm tra `docker compose ps` trước.

Không chạy `docker system prune`, `docker image prune -a` hoặc xóa những image/volume dùng chung chỉ để kết thúc bài thực hành.

## 10. Vòng đời thường dùng của một project Compose

### 10.1 Nhóm lệnh quan trọng

| Lệnh | Vai trò | Điểm cần hiểu |
| --- | --- | --- |
| `docker compose config` | Hiển thị/kiểm tra cấu hình cuối | Không thực thi container; có thể hiện giá trị nhạy cảm từ interpolation |
| `docker compose up -d` | Tạo/cập nhật và chạy service | Có thể recreate khi cấu hình hoặc image thay đổi |
| `docker compose up -d --build` | Yêu cầu build rồi chạy theo cấu hình | Không bảo đảm package ngoài Internet là bản mới nhất |
| `docker compose build` | Build các service có cấu hình `build` | Không tự chạy containers sau build |
| `docker compose pull` | Lấy image tham chiếu từ registry theo lựa chọn | Không thay thế kiểm tra digest/supply-chain |
| `docker compose ps` | Xem container của project | `running` không đồng nghĩa ready |
| `docker compose logs -f` | Xem log dịch vụ | Phụ thuộc ứng dụng ghi stdout/stderr |
| `docker compose exec SERVICE CMD` | Chạy lệnh trong container đã chạy | Có thể thất bại nếu service chưa chạy hoặc hết tài nguyên |
| `docker compose run SERVICE CMD` | Tạo container one-off cho service | **Không publish service ports mặc định** nếu không yêu cầu riêng |
| `docker compose stop` | Dừng containers, giữ lại đối tượng để start | Không giống gỡ toàn project |
| `docker compose start` | Start các containers đã tạo trước | Không tự áp mọi thay đổi YAML |
| `docker compose restart` | Restart container hiện có | Không tự áp mọi thay đổi image/environment/config |
| `docker compose down` | Gỡ resources do project quản lý theo phạm vi | Thông thường giữ named volumes |
| `docker compose down --volumes` | Gỡ thêm volume thuộc phạm vi hỗ trợ | Có nguy cơ xóa dữ liệu bền vững |

### 10.2 `up` khác `start` và `restart`

- `up` là lệnh thường dùng để **áp dụng mô hình khai báo**, có thể tạo/recreate containers.
- `start` chỉ khởi động các containers hiện có đã được tạo.
- `restart` restart service containers đang có, **không thay thế `up`** khi bạn vừa đổi image, environment, mount hoặc nhiều thuộc tính cấu hình.
- Khi thay Dockerfile/source, trong môi trường phát triển có thể dùng `up -d --build` để build image mới và áp dụng.
- Khi áp dụng production, ưu tiên pipeline image có version/digest, có bước kiểm thử và phê duyệt trước khi rollout.

### 10.3 `exec` khác `run`

Ví dụ:

```bash
docker compose exec api python -c "print('hello from running api')"
docker compose run --rm api python -c "print('one-off container')"
```

`exec` dùng **container API đang chạy**. `run` tạo **container mới cho tác vụ one-off** theo cấu hình service thích hợp, không đơn giản là vào container API đang chạy. Nó có thể tham gia network, mount và environment, nhưng vòng đời và port publishing khác.

Lệnh `docker compose run` theo mặc định **không publish các service ports**, trừ khi dùng tùy chọn được hỗ trợ như `--service-ports` hoặc `-p`. Với migration/tooling, phải cân nhắc concurrency, phụ thuộc và nguy cơ chạy cùng lệnh nhiều lần.

## 11. Environment variables, interpolation và nhiều môi trường

### 11.1 Có hai loại biến dễ nhầm

1. **Biến dùng để thay thế trong Compose YAML (interpolation):** Compose CLI đọc từ shell environment, tệp `.env` và các nguồn được hỗ trợ theo quy tắc ưu tiên.
2. **Environment của container:** những biến thực sự đi vào process bên trong container, thường khai báo qua `environment` hoặc `env_file`.

Một giá trị có trong `.env` **không tự động được đưa vào mọi container** nếu bạn không khai báo cho service theo cách phù hợp.

Ví dụ:

```yaml
services:
  api:
    image: example-api:dev
    environment:
      APP_MODE: "development"
      HTTP_PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
```

Nếu muốn dùng interpolation của Compose:

```yaml
services:
  api:
    image: example-api:dev
    ports:
      - "127.0.0.1:${HOST_HTTP_PORT:-18080}:8080"
```

Trong ví dụ thứ hai, `${HOST_HTTP_PORT:-18080}` là biểu thức Compose dùng biến `HOST_HTTP_PORT`, mặc định `18080` khi không đặt. Khi lưu bản Markdown thực tế, ký hiệu đó được thể hiện với dấu `$` như cú pháp Compose chính thức.

### 11.2 Đừng xem .env là kho bí mật được mã hóa

`.env` có thể tiện để cấu hình các thông số không nhạy cảm của môi trường phát triển, nhưng file text này **không được mã hóa chỉ vì tên bắt đầu bằng dấu chấm**. Mật khẩu và token không nên commit vào Git hoặc in ra pipeline logs.

Có thể sử dụng secrets file, secret manager, cơ chế xác thực của cloud hoặc Docker/Compose secrets phù hợp. Trong Compose local, việc mount secrets từ file vẫn yêu cầu bạn **bảo vệ file gốc và quyền truy cập host**.

### 11.3 Override file và thứ tự hợp nhất

Để tách cấu hình dev/prod hoặc thêm dịch vụ công cụ:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Compose hợp nhất các cấu hình theo quy tắc của Compose Specification; một số mapping bị ghi đè, một số list có chiến lược riêng. Không giả định mọi danh sách đều nối đơn giản hoặc mọi giá trị ở file sau sẽ thay toàn bộ block.

**Cần kiểm tra `docker compose config` trước khi áp dụng**: một override nhầm `ports:` có thể mở Redis/database ra host hoặc khiến một volume production bị thay path.

### 11.4 Profiles để chỉ chạy service tùy chọn

```yaml
services:
  api:
    image: example-api:dev

  debug:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    profiles:
      - debug
```

Trong phạm vi Compose hỗ trợ, service gắn `profiles` thường không khởi động theo tập service mặc định khi profile không bật. Có thể chạy:

```bash
docker compose --profile debug up -d
```

Dùng profiles cho môi trường kiểm thử, debugger, admin tools hoặc job phụ trợ. Không mặc định chúng là ranh giới bảo mật: khi bật profile, container và mounts/credentials được khai báo vẫn có tác động thật.

## 12. Compose trong CI/CD: build, test và phát hành có kiểm soát

### 12.1 Local development khác production release

Ở môi trường dev, `docker compose up -d --build` có thể rất thuận tiện. Nhưng ở production, tự build lại từ source trên server có những rủi ro:

- Base image tags hoặc dependency versions đổi bất ngờ.
- Cùng commit nhưng output khác nhau vì build args, platform hoặc toolchain.
- Không có bằng chứng image đã được kiểm thử/scan.
- Mất khả năng xác định chính xác digest nào đang chạy.
- Secret dùng build bị đưa vào metadata/log/cache sai cách.

Một pipeline ổn định thường:

1. Build ứng dụng bằng Dockerfile/BuildKit theo source revision đã được duyệt.
2. Chạy unit/integration tests và security checks.
3. Tạo image, ghi digest, SBOM/provenance/attestation theo chính sách.
4. Push image lên registry có kiểm soát.
5. Deploy qua Compose với **image version/digest đã được phê duyệt**.
6. Quan sát, kiểm tra health/readiness và rollback theo digest khi cần.

### 12.2 Compose có thể hỗ trợ integration tests

Một test job có thể dùng Compose để chạy database/cache và service kiểm thử trong môi trường tạm. Ví dụ nguyên tắc:

```mermaid
flowchart LR
    SRC["Commit"] --> BUILD["Build image cho API"]
    BUILD --> TESTENV["Compose tạo API + Redis + DB/test dependencies"]
    TESTENV --> TESTS["Integration tests"]
    TESTS --> GATE{"Đạt?"}
    GATE -->|"Không"| FAIL["Giữ log / chặn release"]
    GATE -->|"Có"| PUBLISH["Push/promote image đã kiểm thử"]
    PUBLISH --> DEPLOY["Compose deploy tại môi trường cho phép"]
```

CI phải có bước cleanup đúng project/name, tránh xung đột cổng hoặc volume giữa job chạy song song. Không dùng một database production hoặc shared mutable state trong integration test chỉ vì Compose dễ kết nối.

### 12.3 Compose không thay orchestrator

Nếu yêu cầu:

- Placement containers trên nhiều hosts theo scheduler.
- High availability khi một node mất hoàn toàn.
- Rolling rollout/rollback nhiều node.
- Autoscaling theo metric ở cấp cluster.
- Service discovery và networking xuyên nhiều node theo control plane.
- Quản lý secrets/config/quota đa tenant ở quy mô lớn.

thì cần đánh giá Docker Swarm, Kubernetes hoặc nền tảng điều phối thích hợp. Compose vẫn có thể hữu ích cho local dev/test hoặc deployment nhỏ, nhưng **một file có ba service không tự mang lại cluster HA**.

## 13. Bảo mật và giới hạn tài nguyên trong ứng dụng Compose

### 13.1 Những rủi ro phổ biến

- **Publish cổng quá rộng:** `"8080:8080"` có thể bind trên nhiều interface tùy mặc định; nếu không muốn truy cập công khai, dùng host IP phù hợp, firewall và reverse proxy.
- **Container chạy root:** không dùng root nếu workload không cần; kiểm soát UID/GID, filesystem permissions.
- **Gắn Docker socket:** `/var/run/docker.sock` cho phép thao tác đặc quyền lên Docker Engine theo quyền socket, không phải mount vô hại.
- **Secret ở environment/log:** tránh password/token hardcode vào Compose YAML, source code, build args và log CI.
- **Image trôi phiên bản:** các tag có thể bị cập nhật; kiểm soát digest, registry trust, scan và attestations.
- **Mount quá rộng:** bind whole-home hoặc host root filesystem vào container làm tăng rủi ro lộ dữ liệu.
- **Service database publish port trực tiếp:** chỉ nội bộ không có nhu cầu thì không publish; vẫn cần authentication.
- **Không có backup:** named volume sống qua container recreate nhưng vẫn có thể bị mất/corrupted.

### 13.2 Ví dụ giới hạn tài nguyên bổ sung

```yaml
services:
  api:
    image: example-api:dev
    cpus: 0.5
    mem_limit: 256m
    pids_limit: 128
    init: true
    restart: unless-stopped
```

Các thuộc tính có thể được Compose/Engine Linux hỗ trợ theo phiên bản và backend. Cần hiểu:

- `cpus` hạn chế phần CPU trung bình theo cơ chế cgroup phù hợp.
- `mem_limit` đặt ngưỡng bộ nhớ, có thể gây OOM nếu cấu hình quá thấp.
- `pids_limit` giới hạn số Linux tasks, bao gồm threads thuộc cgroup container khi áp dụng.
- `init: true` giúp forward signals/reap một số child processes; không tự sửa process leak.
- `restart` không tự sửa lỗi ứng dụng hoặc điều kiện unhealthy.

Không sao chép con số này vào sản xuất mà chưa đo peak CPU, RAM, threads và workload. Không phải mọi môi trường Docker Desktop/rootless/Windows có cùng khả năng cgroup isolation.

### 13.3 Cấu hình quyền runtime

Có thể xem xét các thuộc tính như:

```yaml
services:
  worker:
    image: example-worker:dev
    user: "65532:65532"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
```

Đây là **mẫu hardening cần điều chỉnh theo ứng dụng và runtime**, không phải cấu hình đúng cho mọi image. Chỉ nên đặt `read_only` khi ứng dụng không cần ghi vào root filesystem ngoài các mount được cấp; thư mục cache/upload/log phải có nơi ghi phù hợp. `cap_drop: [ALL]` có thể làm chương trình đặc biệt thất bại nếu cần capabilities.

### 13.4 Configs, secrets và chính sách phát hành

Compose có mô hình `configs` và `secrets`, nhưng cách cung cấp/đảm bảo quyền, mã hóa, giới hạn và vòng đời khác nhau theo local Compose/Swarm/backend.

Để giảm rủi ro:

- Không commit secret file và backup nhạy cảm.
- Đặt quyền tối thiểu cho host file chứa secrets.
- Tránh ghi credential vào container environment khi có lựa chọn tốt hơn.
- Tách tài khoản production, staging và development.
- Lưu audit của người chạy lệnh thay đổi stack.
- Bảo vệ registry/tag, dùng digest và xác minh image trước deploy.

## 14. Quan sát và xử lý sự cố Compose

### 14.1 Chuỗi lệnh chẩn đoán cơ bản

Khi một service không truy cập được:

```bash
docker context show
docker compose version
docker compose config
docker compose ps -a
docker compose logs --tail=100
docker network ls
docker volume ls
```

Sau đó đi từ nguyên nhân gần nhất đến sâu hơn:

1. **YAML có hợp lệ?** `docker compose config`.
2. **Có đúng project và Engine?** `docker context show`, `docker compose ls`.
3. **Service container có được tạo/chạy?** `docker compose ps -a`.
4. **Ứng dụng có khởi động không?** `docker compose logs SERVICE` và exit code.
5. **DNS/network đúng?** Service-to-service cùng network, dùng đúng tên và cổng.
6. **Published port đúng?** Cổng host/cổng container và địa chỉ bind.
7. **Dependency đã sẵn sàng?** Healthcheck, timeout, readiness và retry logic.
8. **Dữ liệu/permission đúng?** Named volume, bind mount, UID/GID và secret files.
9. **Tài nguyên đủ?** CPU/RAM/PIDs, OOM, disk space và mạng registry.
10. **Image/config đúng phiên bản?** Build output, image digest, file override và project name.

### 14.2 Một số tình huống hay gặp

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra hoặc cách xử lý |
| --- | --- | --- |
| `docker compose` không được nhận diện | Chưa cài/không nhận Compose CLI plugin | `docker compose version`, cài công cụ tương thích |
| `services must be a mapping` hoặc lỗi YAML | Thụt lề, tab, key sai kiểu | `docker compose config` và xem vị trí lỗi |
| Container chạy nhưng browser không truy cập được | Thiếu `ports`, app bind localhost trong container, Engine từ xa | `docker compose ps`, listener và host IP binding |
| API không gọi được database bằng `localhost` | Loopback thuộc API container | Dùng tên service trên network chung |
| `api` không phân giải được tên `cache` | Hai service không chung network, sai alias hoặc tên | `docker compose config`, network inspect, DNS test từ API |
| API chạy trước khi DB sẵn sàng | `depends_on` dạng ngắn không đảm bảo readiness | Thêm healthcheck và retry/backoff |
| Service `running` nhưng HTTP 503 | Ứng dụng không ready, downstream lỗi | Kiểm tra `/ready`, logs và dependency |
| `port is already allocated` | Port host bị service khác chiếm | Chọn host port khác, không ép dừng workload khác |
| Nginx báo không resolve được `api` | Chưa cùng network, service chưa tồn tại hoặc DNS/recreate | Kiểm tra topology và khả năng refresh DNS |
| Bind mount thấy file trống/khác | Đường dẫn relative, Engine remote, file host sai | Kiểm tra `docker context show`, `compose config`, source path |
| `docker compose down` rồi DB có dữ liệu | Named volume được giữ | Đúng hành vi thường gặp; nhưng vẫn cần backup |
| `docker compose down --volumes` làm mất DB | Volume bị xóa theo phạm vi | Khôi phục backup; ngăn thao tác phá hủy |
| Sửa Dockerfile mà container vẫn chạy bản cũ | Chưa rebuild/recreate | Dùng `up -d --build` ở dev hoặc deploy image digest mới |
| `docker compose restart` không áp env mới | Restart không tạo lại service config | Dùng `up -d` để áp cấu hình |
| `docker compose exec` không được | Container không chạy, image thiếu shell/tool hoặc cạn PIDs | `ps -a`, logs, host-side inspect/top |
| Test service vẫn chạy khi không muốn | Profile/multiple file đang bật | `docker compose config --services`, profile và override |
| Hai project cùng đặt `container_name` | Xung đột tên toàn Engine | Bỏ `container_name` nếu không cần, dùng project names |
| Scale service có lỗi port | Các replica cố publish cùng host port cố định | Không publish cố định trên mỗi replica; dùng gateway/load balancer |
| CI job này xóa container của CI job khác | Cùng project name/Engine không tách | Dùng project name riêng cho từng job |
| `docker compose pull` lỗi authentication | Registry credential hoặc quyền repo thiếu | Xác minh registry, token scope và network |
| Container `OOMKilled` | Memory limit quá thấp hoặc leak | `docker inspect`/`docker stats` và metrics |
| Container unhealthy không tự restart | Healthcheck không đồng nghĩa auto-restart | Thiết kế remediation/app retry/giám sát riêng |

### 14.3 Không kết luận quá sớm từ một tín hiệu

Một bản `docker compose ps` hiển thị `Up` chỉ cho biết tiến trình/container đang sống theo Engine. Nó không bảo đảm các đường đi HTTP, transaction DB hay queue processing đều đúng.

Ngược lại, `docker compose logs` chứa một lỗi kết nối thoáng qua lúc startup không đủ kết luận dịch vụ vẫn hỏng; cần xem trạng thái mới nhất, healthcheck, request thử và metrics.

### 14.4 Theo dõi sau khi áp thay đổi

Một trình tự hợp lý:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --since=5m --tail=100
```

`--since=5m` là bộ lọc log theo khoảng thời gian được Docker Compose CLI hỗ trợ ở nhiều phiên bản; xác minh với `docker compose logs --help` nếu cần. Luôn kiểm tra đúng project và những thay đổi có thể tác động dữ liệu.

## 15. Những hiểu nhầm cần tránh

### 15.1 “Một Compose file là một container”

Sai. Một file Compose có thể khai báo nhiều service; mỗi service tương ứng một hoặc nhiều container. Project còn có networks, volumes, secrets/configs và metadata. Docker Compose đọc một **mô hình ứng dụng**, không chỉ một cấu hình `docker run`.

### 15.2 “Có `depends_on` là database chắc chắn sẵn sàng”

Sai. Dạng ngắn không đợi readiness. Dạng dài với `service_healthy` giúp gating ở startup nhưng không thay timeout/retry ứng dụng và không xử lý mọi lần dependency lỗi về sau.

### 15.3 “Có `expose` thì mở cổng lên host”

Sai. `expose` không publish. `ports` mới tạo ánh xạ từ host đến cổng container theo driver/nền tảng hỗ trợ.

### 15.4 “Sửa YAML rồi `restart` sẽ nhận mọi thay đổi”

Sai. `restart` không có nghĩa build lại image hoặc recreate container với config mới. Dùng `up`/deploy workflow thích hợp và xác minh trạng thái sau áp dụng.

### 15.5 “`down` luôn xóa database”

Sai trong trường hợp named volume thông thường, vì `down` mặc định không xóa named volumes; nhưng `down --volumes` có thể xóa dữ liệu. Không nên dựa vào sự tồn tại volume như cơ chế backup.

### 15.6 “Compose tự biến ba service thành high availability”

Sai. Trên một Engine, khi host mất điện hoặc ổ đĩa hỏng, nhiều service cùng bị ảnh hưởng. Scale nhiều replica trên cùng host không thay thế thiết kế HA nhiều node.

### 15.7 “File .env đã nằm ở root nên mọi service đều có các biến đó”

Không đúng một cách tổng quát. `.env` có thể phục vụ interpolation, còn container environment được thiết lập qua những thuộc tính và cơ chế của service. Kiểm tra `docker compose config` và `docker inspect` khi cần.

### 15.8 “Có healthcheck là tự động thay container unhealthy”

Không phải mặc định của Compose standalone. Healthcheck báo trạng thái để quan sát và làm điều kiện startup theo cơ chế hỗ trợ; phục hồi phải được thiết kế riêng.

## 16. Bài tập mở rộng từ ứng dụng lab

Sau khi hoàn thành Nginx → API → Redis, hãy thực hiện các thay đổi có kiểm soát sau **trong thư mục lab riêng**:

1. **Bỏ cổng host:** xóa `ports` của web rồi chạy `docker compose up -d`. Giải thích vì sao host không còn truy cập được `127.0.0.1:18080` nhưng API và cache vẫn có thể liên lạc trong backend.
2. **Sai service DNS:** đổi `CACHE_HOST` từ `cache` thành một tên không tồn tại; xem `/ready` và logs, sau đó khôi phục. Không hardcode IP thay thế.
3. **Thêm healthcheck:** cố ý đổi đường dẫn healthcheck API thành `/does-not-exist`; quan sát `unhealthy` và ảnh hưởng tới `depends_on` khi tạo/recreate. Sau đó sửa lại.
4. **Bỏ health dependency:** thay `condition: service_healthy` bằng dạng ngắn rồi thử startup mới. Quan sát vì sao đôi khi có race, nhưng đừng xem một lần chạy thành công là bằng chứng không có race.
5. **Thêm network:** tạo một service công cụ chỉ tham gia `frontend`; giải thích vì sao nó không thể dùng tên `cache` trên backend nếu không có endpoint chung.
6. **Thử log:** dùng `docker compose logs --tail=30 api` và `docker compose exec api ...` để đối chiếu log/process và trạng thái.
7. **So sánh build/restart:** đổi nội dung thông điệp trả về của Python API, chạy `docker compose restart api` rồi so với `docker compose up -d --build`. Phân tích vì sao restart không cập nhật source nằm trong image.
8. **Tạo override:** viết `compose.dev.yaml` tăng log hoặc đổi host port; xem `docker compose -f compose.yaml -f compose.dev.yaml config` trước khi chạy.
9. **Bổ sung persistence cho Redis:** chỉ khi hiểu Redis AOF/RDB, thêm named volume, thiết kế retention/backup, phân tích khác biệt data persistence với cache lab hiện tại.
10. **Nghiệm thu bảo mật:** liệt kê service nào có cổng host, user runtime của API, image tags và những gì phải bổ sung trước khi triển khai production.

Mỗi bài tập cần ghi rõ **mục tiêu, thay đổi, lệnh quan sát, kết quả, nguyên nhân và cách khôi phục**. Không dùng bài tập để thử trực tiếp trên project đang phục vụ người dùng thật.

## 17. Checklist vận hành một ứng dụng Compose

### Trước khi chạy

- [ ] Đã xác minh Docker Engine context và Compose plugin version.
- [ ] File `compose.yaml` được version-control, không chứa credential.
- [ ] Đã chạy `docker compose config`; không có giá trị interpolation thiếu hoặc override sai.
- [ ] Tên project riêng, tránh xung đột network/container/volume với môi trường khác.
- [ ] Mỗi service dùng image nguồn đáng tin, được scan và khóa version/digest theo chính sách.
- [ ] Chỉ publish các cổng cần thiết và kiểm tra host IP binding/firewall.
- [ ] Các service nội bộ dùng chung network đúng; DNS dùng tên service thay vì IP container.
- [ ] Dependency có healthcheck/readiness và ứng dụng có retry/backoff.
- [ ] Dữ liệu bền vững có named volume/backend phù hợp, backup và restore drill.
- [ ] Bind mounts/secret files tồn tại, có quyền hạn phù hợp và không chứa dữ liệu lộ.
- [ ] Đã đặt giới hạn CPU, memory, PIDs khi có yêu cầu và đo tải dự kiến.
- [ ] Có kế hoạch rollback, service logs, metrics và alerting.

### Khi triển khai và giám sát

- [ ] `docker compose ps` thể hiện container được tạo/chạy như mong muốn.
- [ ] Healthchecks đạt, không chỉ có trạng thái running.
- [ ] HTTP/DNS/TCP kiểm thử từng chặng và đường truy cập từ host phù hợp.
- [ ] Image ID/digest tương ứng bản đã được phê duyệt.
- [ ] Service account/user và mounts không có đặc quyền thừa.
- [ ] Dữ liệu trong volume không mất khi recreate container có kiểm soát.
- [ ] Không có lỗi kết nối, OOM, process exhaustion hoặc disk pressure.
- [ ] Đã ghi nhận người/thời điểm/thay đổi triển khai và kết quả smoke tests.

### Khi dừng hoặc gỡ môi trường

- [ ] Đã xác minh đúng project và Engine, đặc biệt trên máy shared.
- [ ] Biết sự khác nhau giữa `stop`, `down` và `down --volumes`.
- [ ] Không xóa named volumes production hoặc image registry ngoài kế hoạch.
- [ ] Có phương án lấy log/bằng chứng trước khi gỡ nếu điều tra sự cố.
- [ ] Không chạy `docker system prune` để dọn một project mà không kiểm tra ảnh hưởng.
- [ ] Những backup/secret/artefact tồn tại ngoài Compose được quản lý riêng.

## 18. Câu hỏi tự kiểm tra

1. **Docker Compose giải quyết khó khăn nào khi ứng dụng có nhiều container?** Mô tả tập trung service, mạng, volume, cổng, cấu hình và vòng đời; dùng một lệnh để tạo/cập nhật toàn project.
2. **Compose có thay thế Docker Engine không?** Không. Nó đọc mô hình và gọi Docker Engine API; Engine vẫn chạy container.
3. **Dockerfile và Compose khác nhau ở đâu?** Dockerfile xây image, Compose khai báo cách nhiều service sử dụng image và tài nguyên runtime.
4. **Một service Compose có nhất thiết chỉ có một container?** Không; service có thể được scale theo khả năng Compose/Engine.
5. **`services` là gì?** Tập định nghĩa các vai trò chạy trong ứng dụng như web, API, cache, worker hoặc database.
6. **Compose có cần trường `version: "3.8"` trong mọi file hiện đại không?** Không; trường này đã lỗi thời trong Compose hiện đại.
7. **Compose có thể cho các service giao tiếp bằng cách nào?** Qua Docker network chung và DNS tên service/alias phù hợp.
8. **Tại sao API không dùng `localhost` để kết nối cache ở container khác?** Vì localhost của API trỏ về API container.
9. **`ports` có giống `expose` không?** Không; `ports` publish ra host, `expose` không.
10. **Hai service trên cùng network có cần publish port để nói chuyện không?** Thường không; chúng dùng cổng container nội bộ.
11. **Nếu dùng Docker context từ xa, published port `127.0.0.1` thuộc máy nào?** Host chạy Docker daemon, không tự thuộc laptop có CLI.
12. **`depends_on` dạng ngắn có đợi database ready không?** Không; cần healthcheck/điều kiện phù hợp và ứng dụng vẫn phải retry.
13. **`service_healthy` giải quyết được toàn bộ lỗi downstream runtime không?** Không; nó là điều kiện startup trong phạm vi hỗ trợ.
14. **`restart: unless-stopped` có tự sửa lỗi nghiệp vụ không?** Không; nó là chính sách process/container restart.
15. **Sửa Dockerfile rồi chạy `docker compose restart` có build lại image không?** Không; cần build và áp image qua `up`/workflow thích hợp.
16. **`docker compose run` khác `exec` thế nào?** Run tạo one-off container mới; exec chạy command bên trong container đang chạy.
17. **`docker compose down` có luôn xóa named volume không?** Không theo mặc định thông thường; thêm `--volumes` mới có nguy cơ xóa chúng.
18. **Named volume có tự là backup không?** Không; dữ liệu vẫn có thể mất cùng host/volume hoặc do xóa nhầm.
19. **`.env` dùng để làm gì và có tự mã hóa secrets không?** Nó thường hỗ trợ interpolation/config, không phải kho secret được mã hóa.
20. **Vì sao cần `docker compose config` trước khi `up`?** Để phát hiện lỗi cú pháp và xem cấu hình hợp nhất/override.
21. **Profile phù hợp với service nào?** Debugger, admin tools, test dependencies tùy chọn; không phải cơ chế authorization.
22. **Đổi `pids_limit` hay `mem_limit` có cần kiểm tra áp dụng không?** Có; phải xác minh qua config, recreate khi cần và inspect runtime.
23. **Compose có tự điều phối nhiều Docker hosts như Kubernetes không?** Không trong mô hình standalone `docker compose up`.
24. **Muốn production chạy đúng image đã test, nên làm gì?** Build/test/scan trong CI, ghi digest rồi deploy/promote đúng artifact.
25. **Vì sao container `running` chưa có nghĩa ứng dụng sẵn sàng?** Process có thể chưa mở listener, chưa kết nối DB hoặc vẫn trả lỗi.
26. **Vì sao bài lab Redis không nên dùng nguyên cho production?** Redis không bật authentication/TLS và tắt persistence; chỉ minh họa topology mạng.
27. **Nếu web không thể phân giải `api`, cần kiểm tra gì?** Tên service, project, network chung, trạng thái container và Docker DNS.
28. **Nếu app cần data lâu dài, cần thêm gì ngoài Compose YAML?** Volume/backend phù hợp, backup/restore drill, secrets, quyền và quy trình vận hành.

**Ghi nhớ:** Docker Compose giúp biến một tập lệnh `docker run` rời rạc thành **mô hình khai báo nhiều service có thể tái lập**, gắn kết Dockerfile/image với network, volume, port, environment, healthcheck và vòng đời project. Giá trị của Compose nằm ở **tính nhất quán, khả năng review và vận hành có tổ chức**. Hãy phân biệt running với ready, nội bộ với published ports, volume với backup, YAML với trạng thái thực và Compose standalone với hệ thống điều phối nhiều node. Đo, kiểm tra và bảo vệ các service thực tế trước khi triển khai.

