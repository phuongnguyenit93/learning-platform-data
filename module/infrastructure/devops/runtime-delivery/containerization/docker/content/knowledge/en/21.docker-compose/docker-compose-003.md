# Mô hình services, networks, volumes, configs và secrets

Một ứng dụng chạy bằng Docker thường không chỉ có một container. Ví dụ hệ thống web gồm một reverse proxy, một API, một worker xử lý nền, một vùng lưu dữ liệu và một số tệp cấu hình. Nếu quản lý bằng hàng loạt lệnh `docker run`, người vận hành phải nhớ từng port, network, volume, biến môi trường, thứ tự khởi động và các đường dẫn đến credential. Khi thay thế container hoặc chuyển môi trường, những thao tác thủ công này rất dễ sai lệch.

**Docker Compose** mô tả ứng dụng nhiều container bằng một **mô hình khai báo** (thường ở file `compose.yaml`), rồi cho phép Docker Compose CLI tạo, kết nối, khởi động và cập nhật các đối tượng của ứng dụng. Năm thành phần nền tảng cần hiểu là:

- **`services`**: định nghĩa các nhóm container và cách chúng chạy.
- **`networks`**: quy định những service nào có mạng chung để giao tiếp.
- **`volumes`**: xác định vùng dữ liệu tồn tại độc lập với vòng đời container.
- **`configs`**: cấp nội dung cấu hình **không nhạy cảm** cho service qua file.
- **`secrets`**: cấp dữ liệu bí mật có chủ đích cho các service được chỉ định.

Bài thuộc chương **Docker Compose** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Chủ đề gắn với kiến trúc Docker Engine, image, network, volume, Dockerfile, BuildKit, bảo mật chuỗi cung ứng, kiểm soát tài nguyên và xử lý lỗi khi triển khai.

Mục tiêu là đọc được một Compose file và trả lời: **service nào chạy gì, có thể kết nối tới đâu, dữ liệu nào được giữ lại, tệp cấu hình nào được cấp, bí mật nào được phép đọc và tài nguyên nào do Compose quản lý**.

## 1. Compose là mô hình ứng dụng, không phải một Dockerfile dài

Một Dockerfile chủ yếu mô tả **cách tạo một image**. Docker Compose mô tả **cách ghép những image/container thành một ứng dụng chạy được**, với tài nguyên kèm theo.

Ví dụ mô hình:

~~~mermaid
flowchart TD
    Client["Trình duyệt / client"] -->|"host 127.0.0.1:18087"| GW["Service gateway<br/>Nginx"]
    GW -->|"api:8000 trên backend"| API["Service api<br/>Python HTTP"]
    WORK["Service worker<br/>Alpine"] -->|"đọc file từ volume"| V[("Volume app_data")]
    API -->|"ghi file"| V
    CONF["Config nginx_route<br/>cấu hình proxy"] --> GW
    SECRET["Secret demo_token<br/>nội dung bí mật"] --> WORK
    GW --- FRONT["Network frontend"]
    GW --- BACK["Network backend"]
    API --- BACK
    WORK --- BACK
~~~

Đây là các **quan hệ khai báo**, không phải tất cả đều là một loại kết nối:

| Đối tượng | Dạng Compose | Service dùng như thế nào? | Mục đích |
| --- | --- | --- | --- |
| Service | `services.gateway` | Compose tạo container từ image/build | Chạy tiến trình ứng dụng |
| Network | `networks.backend` | `services.api.networks: [backend]` | Kết nối và phân giải tên giữa service |
| Volume | `volumes.app_data` | Service mount vào `/data` | Dữ liệu cần giữ lại |
| Config | `configs.nginx_route` | Gateway mount vào file cấu hình Nginx | Thay cấu hình không cần rebuild image |
| Secret | `secrets.demo_token` | Worker nhận file `/run/secrets/demo_token` | Truyền dữ liệu nhạy cảm cho đúng service |

Điểm quan trọng: **khai báo một network/volume/config/secret ở cấp trên chưa tự làm mọi service sử dụng nó**. Service phải tham chiếu tới tài nguyên tương ứng, trừ mạng `default` được Compose tự áp dụng khi không có cấu hình network riêng.

### 1.1. Project là phạm vi tổ chức tài nguyên

Một **Compose project** nhóm các service và tài nguyên liên quan. Project name thường được suy ra từ thư mục hoặc chỉ định rõ bằng `-p`, biến `COMPOSE_PROJECT_NAME`, tên ở top-level theo cơ chế ưu tiên của Compose.

Ví dụ:

~~~bash
docker compose -p sample-lab config
docker compose -p sample-lab up -d
docker compose -p sample-lab ps
docker compose -p sample-lab down
~~~

Compose thường gán tên và nhãn theo project cho container, networks và volumes do project quản lý. Hai thư mục có Compose file giống nhau nhưng chạy dưới **hai project names khác nhau** thường tạo hai tập tài nguyên khác nhau.

**Không đồng nhất service name, project name, container name và image name**. Chúng phục vụ những phạm vi định danh khác nhau.

### 1.2. Compose CLI và Docker Engine đảm nhiệm việc gì?

~~~text
compose.yaml + các file tham chiếu
          |
          v
docker compose config  →  kiểm tra/mô hình hợp nhất
          |
          v
docker compose up      →  Docker Engine tạo network/volume/container
          |
          v
runtime                →  tiến trình, mount, DNS, port, health trạng thái thực
~~~

Compose không tự biến một Docker Engine standalone thành hệ điều phối đa node. Khi dùng `docker compose up` trên một Docker daemon, service containers được tạo theo khả năng của daemon đó; **top-level network và volume không tự cung cấp mạng và filesystem xuyên nhiều hosts**.

## 2. Cấu trúc file Compose cơ bản

Một mẫu tối giản:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18087:80"

networks: {}
volumes: {}
configs: {}
secrets: {}
~~~

Tập trung vào cấu trúc:

- `services` chứa tên service làm **key** và cấu hình của service làm **value**.
- Bốn mục còn lại mô tả các tài nguyên có thể được service tham chiếu.
- Những mục rỗng có thể bỏ đi nếu ứng dụng không sử dụng; không cần viết đủ năm mục để file hợp lệ.
- File hiện đại thường không cần thuộc tính top-level `version:`; Compose Specification xác định mô hình được hỗ trợ.
- Một ứng dụng có thể phân thành nhiều file Compose và hợp nhất bằng `-f`; cần kiểm tra kết quả vì các quy tắc merge không đơn giản là nối văn bản.

**Khuyến nghị:** xem `docker compose config` là bước xác nhận **mô hình kết quả sau nội suy và hợp nhất**, không chỉ kiểm tra YAML có đúng indentation hay không.

## 3. Services: đơn vị khai báo tiến trình ứng dụng

Một service định nghĩa image/build source, command, environment, networks, mounts, ports, restart policy, healthcheck và các thuộc tính runtime phù hợp.

~~~yaml
services:
  api:
    image: python:3.13-alpine
    working_dir: /app
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:18087:8000"
~~~

Ở ví dụ này, `api` là **service name**, còn `python:3.13-alpine` là **image reference**. Compose tạo container dùng image ấy; `command` thay lệnh CMD mặc định của image, còn `working_dir` đặt thư mục làm việc của tiến trình.

### 3.1. image và build không giống nhau

Hai kiểu nguồn image:

~~~yaml
services:
  from_registry:
    image: registry.example.com/team/api:1.0

  from_source:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: team/api:local
~~~

- `image:` chọn image tham chiếu từ local/registry theo pull policy và tình trạng hiện tại.
- `build:` chỉ cách tạo image từ Dockerfile/context. Nó dùng Docker build backend/BuildKit theo cấu hình.
- Nếu dùng cả `build` và `image`, quy tắc build/pull còn phụ thuộc `pull_policy` và lệnh Compose. Không được suy rằng mỗi `up` luôn rebuild source.
- Ví dụ `registry.example.com` là placeholder, không có registry thực trong bài.

Để rebuild khi mã nguồn thay đổi:

~~~bash
docker compose build api
docker compose up -d api
~~~

Những lệnh này chỉ có ý nghĩa khi `api` là service có `build:` trong project thật. Nếu chỉ dùng `image:`, `docker compose build` không tự có source code để tạo image.

### 3.2. Một service có thể có nhiều container

Compose service là **khai báo nhóm workload**, không nhất thiết mãi mãi tương ứng đúng một container. Với service có thể scale:

~~~bash
docker compose up -d --scale worker=3
~~~

Lệnh chỉ là mẫu: service `worker` phải tồn tại, phù hợp để chạy nhiều bản và không có giới hạn như `container_name` cố định ngăn scale. Ba replicas không có nghĩa có ba Docker hosts; với local Compose, chúng thường cùng Docker Engine.

Các replica phải chịu được việc thay thế, cạnh tranh dữ liệu và nhận request theo thiết kế. Scale worker xử lý queue khác với scale một database chỉ có một data directory.

### 3.3. Command, environment và env_file

~~~yaml
services:
  app:
    image: example/app:1.0
    environment:
      APP_MODE: "production"
      LOG_LEVEL: "info"
    env_file:
      - ./app.env
~~~

`environment` và `env_file` tạo **biến môi trường bên trong container**, không phải cơ chế secret chuyên dụng. Biến có thể xuất hiện trong cấu hình và công cụ quan sát như `docker inspect`, logs hoặc tiến trình.

Còn file `.env` thường dùng để **nội suy giá trị vào mô hình Compose**. Không đánh đồng `.env` với `env_file` của service, và không nhét credential vào Git chỉ vì Compose hỗ trợ nội suy.

### 3.4. Ports, expose và cổng nội bộ

~~~yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8000"

  gateway:
    image: example/gateway:1.0
    ports:
      - "127.0.0.1:18087:80"
~~~

`ports` publish cổng container ra Docker host. `expose` mô tả cổng nội bộ **không publish ra host**. Các container cùng user-defined network thường có thể gọi nhau qua container port khi ứng dụng đang lắng nghe, kể cả không khai báo `expose`.

Đừng coi `ports` hay `expose` là lệnh khởi động server: tiến trình cần bind cổng thực, thường trên `0.0.0.0` trong container để peer truy cập bằng IP container.

### 3.5. Healthcheck, depends_on và restart

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app/check-health"]
      interval: 10s
      timeout: 3s
      retries: 3

  gateway:
    image: example/gateway:1.0
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped
~~~

Đây là mẫu cấu trúc; `example/api:1.0` và `/app/check-health` chỉ là placeholder. Long-form `depends_on.condition: service_healthy` yêu cầu Compose đợi dependency đạt healthy **trong quá trình khởi động liên quan**, nếu implementation hỗ trợ.

Nhưng:

- `depends_on` không biến mọi dependency thành hệ thống tự phục hồi liên tục.
- `restart: unless-stopped` phản ứng theo vòng đời container, **không tự restart chỉ vì health chuyển `unhealthy`** trên Docker Engine standalone.
- Ứng dụng vẫn cần retry/reconnect khi dependency lỗi sau khi đã khởi động.
- `depends_on.restart: true` là một tính năng khác, liên quan một số thao tác Compose chủ động cập nhật/restart dependency; không phải giám sát health liên tục.

## 4. Networks: liên lạc và phạm vi nhìn thấy service

Compose tự tạo network mặc định cho project nếu service không chỉ định mạng riêng. Các container service nằm trên cùng user-defined network thường có thể giải quyết **tên service qua Docker DNS**.

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    networks:
      - public
      - private

  api:
    image: example/api:1.0
    networks:
      - private

networks:
  public: {}
  private: {}
~~~

Ở mô hình này, `frontend` có thể kết nối `api` qua `private`; `api` không tự được gắn vào `public`.

~~~mermaid
flowchart LR
    C["Client ngoài host"] --> FE["Service frontend"]
    FE --- PUB["Network public"]
    FE --- PRI["Network private"]
    API["Service api"] --- PRI
    API -.->|"Không tự nối vào public"| PUB
~~~

### 4.1. Gọi theo service DNS thay vì IP container

Trong cùng network, client gọi:

~~~text
http://api:8000/
~~~

chứ không nên cố định IP `172.18.x.x` của container. IP có thể thay đổi khi service bị recreate; tên service tiếp tục được Docker/Compose cung cấp cho các container cùng network theo cơ chế hỗ trợ.

`localhost` bên trong service `frontend` **trỏ về chính frontend**, không trỏ tới `api`. Tên service chỉ được phân giải khi có network chung phù hợp; việc có cùng project nhưng bị phân tách bởi networks có thể làm kết nối thất bại.

### 4.2. internal network và gateway kết nối hai mạng

~~~yaml
networks:
  frontend: {}
  backend:
    internal: true
~~~

`internal: true` làm network được tạo dưới dạng network nội bộ, hạn chế khả năng kết nối ra ngoài qua network đó theo Docker networking. Nó **không phải cơ chế phân quyền chi tiết từng API**, và một service được gắn thêm vào một network không internal vẫn có thể có kết nối ngoài qua network kia.

Phạm vi cô lập thực tế còn phụ thuộc network driver, host firewall, namespace và chính sách Docker daemon. Đối với tài nguyên nhạy cảm, bổ sung xác thực, TLS, network policy và kiểm soát quyền.

### 4.3. Network key và tên thực

Key `backend` ở Compose thường được ánh xạ thành tên network theo project như `sample-lab_backend`. Nếu muốn dùng một network đã được quản trị độc lập:

~~~yaml
networks:
  backend:
    external: true
    name: organization-backend
~~~

External network phải tồn tại trước theo backend được chọn; Compose không tự tạo và quản trị nó như một network bình thường của project. Không dùng external network để bỏ qua ranh giới tin cậy giữa các ứng dụng.

### 4.4. Đừng nhầm network với published port

| Câu hỏi | Cơ chế |
| --- | --- |
| Service A gọi service B bằng tên trong Docker | Network chung + DNS service |
| Laptop gọi API qua host | `ports:` hoặc cơ chế ingress phù hợp |
| Chặn container khác cùng network khỏi gọi API | Network partitioning, auth/policy, firewall phù hợp |
| API chỉ bind loopback container | Phải sửa app bind hoặc thiết kế cùng namespace |
| Hai service chia sẻ file | Volume/backend, không phải network |
| Hai Docker hosts có cùng network name | Không tự có mạng phân tán nếu chỉ dùng local Compose bridge |

## 5. Volumes: vùng dữ liệu vượt vòng đời container

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - app_data:/data

  worker:
    image: example/worker:1.0
    volumes:
      - type: volume
        source: app_data
        target: /shared
        read_only: true

volumes:
  app_data: {}
~~~

Cả hai service mount **cùng named volume**, dù một bên dùng `/data` và bên kia dùng `/shared`. Worker chỉ có quyền mount read-only, còn API có thể ghi khi filesystem permissions cho phép.

### 5.1. Key logic và named volume thực

Khi project tên `sample-lab`, key `app_data` thường được tạo thành một named volume kiểu:

~~~text
sample-lab_app_data
~~~

Tuy nhiên, tên vật lý phải được xác minh bằng `docker volume ls` hoặc `docker inspect`, nhất là nếu Compose khai báo `name:` hay dùng external resource.

### 5.2. Xóa container khác xóa dữ liệu

| Thao tác | Ảnh hưởng thường gặp đến named volume |
| --- | --- |
| `docker compose stop` | Dừng service containers, giữ volume |
| `docker compose down` | Xóa container/network mặc định, **giữ named volumes** |
| `docker compose down --volumes` | Yêu cầu xóa named volumes do Compose quản lý; có nguy cơ mất dữ liệu |
| `docker compose up` sau `down` | Có thể gắn lại named volume cũ |
| `docker volume rm NAME` | Xóa named volume khi không bị sử dụng, kéo theo dữ liệu theo backend |
| `docker compose build` | Tạo image, không phải phép backup volume |

**Không dùng `down -v` trên project production để “khởi động sạch”** nếu volume chứa dữ liệu DB, uploads, queue hoặc state nghiệp vụ.

### 5.3. External volume cho nhiều Compose projects

~~~yaml
volumes:
  app_data:
    external: true
    name: shared-app-data
~~~

Đây là lời yêu cầu dùng volume đã tồn tại, có lifecycle do người quản trị hoặc hệ thống khác quản lý. Hai Compose projects có thể dùng chung khi thực sự trỏ tới **cùng Docker daemon/backend** và được cấp quyền.

Chia sẻ volume giữa nhiều container **không tự bảo đảm ghi đồng thời an toàn**. Hai database servers không nên cùng mở một data directory chỉ vì volume cho phép mount read-write. Dùng replication/locking/transaction theo thiết kế của ứng dụng và storage backend.

### 5.4. Volume khác bind mount, tmpfs

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ./local-config
        target: /app/config
        read_only: true
      - type: volume
        source: persistent_data
        target: /app/data
      - type: tmpfs
        target: /run/work

volumes:
  persistent_data: {}
~~~

- Bind mount lấy file/thư mục từ host của **Docker daemon**.
- Named volume do Docker quản lý và có lifecycle riêng.
- Tmpfs là vùng filesystem tạm (Linux) bị mất sau container dừng.
- Chọn cơ chế dựa trên tính bền vững, phạm vi chia sẻ, quyền và nguy cơ lộ dữ liệu.

## 6. Configs: cấp file cấu hình không nhạy cảm

Compose `configs` phù hợp cho dữ liệu cấu hình được ứng dụng **đọc dưới dạng file**, ví dụ cấu hình reverse proxy, flags tính năng không nhạy cảm hoặc danh sách endpoint nội bộ.

~~~yaml
services:
  gateway:
    image: nginx:stable-alpine
    configs:
      - source: nginx_route
        target: /etc/nginx/conf.d/default.conf

configs:
  nginx_route:
    file: ./nginx.conf
~~~

Giải thích:

- Top-level `configs.nginx_route` **định nghĩa nguồn cấu hình**.
- `services.gateway.configs` **cấp quyền sử dụng cấu hình** cho service gateway.
- `target` là đường dẫn file mà Nginx đọc trong container.
- Nếu một service khác không khai báo `nginx_route`, Compose không tự mount config đó vào service.
- Cấu hình có thể được cập nhật mà không bắt buộc rebuild Docker image, nhưng ứng dụng/container có thể cần **reload hoặc recreate** để nhận thay đổi.

### 6.1. Config source và config target

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `configs.nginx_route.file` | File trên môi trường chạy Compose được dùng làm nguồn |
| `services.gateway.configs[].source` | Tên config top-level cấp cho service |
| `services.gateway.configs[].target` | Đường dẫn config file **bên trong container** |
| `external: true` | Tham chiếu config đã có trên backend hỗ trợ, không tạo từ file local |
| `uid`, `gid`, `mode` trong long syntax | Ý định về owner/mode, nhưng có giới hạn implementation |

**Cảnh báo tương thích:** với Docker Compose local sử dụng file-backed config qua bind mount, một số thuộc tính như `uid`, `gid`, `mode` trong long syntax **không được áp dụng theo cách người dùng kỳ vọng**. Phải kiểm tra quyền và mount thực trên container/host đang dùng. Không giả định file config được chuyển thành đối tượng mã hóa độc lập chỉ vì khai báo ở top-level.

### 6.2. Config khác environment variable

Hai mẫu đều có thể ảnh hưởng cấu hình nhưng khác cách cung cấp:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_LEVEL: info
    configs:
      - source: app_settings
        target: /etc/app/settings.yaml

configs:
  app_settings:
    file: ./settings.yaml
~~~

- `LOG_LEVEL` được truyền như environment variable.
- `settings.yaml` được mount dưới dạng file.
- Ứng dụng phải được cấu hình để **đọc đúng file**. Có config trong container không nghĩa ứng dụng tự động sử dụng nó.
- Nếu source config từ file có thay đổi, phải xem cách Compose/backend cập nhật mount và liệu ứng dụng có reload hay cần restart.

### 6.3. Không dùng configs thay cho secrets

Configs chủ yếu dành cho **dữ liệu không bí mật**. Một file chứa private key, password, API token hoặc chứng chỉ riêng không trở nên an toàn chỉ vì đặt dưới `configs`; quyền đọc và cơ chế storage của config cần được đánh giá.

Một nguyên tắc dễ nhớ: **file cấu hình có thể công khai cho những service cần nó → configs; credential cần cấp cho đúng service với vòng đời/ủy quyền bảo mật → secrets hoặc secret manager phù hợp**.

## 7. Secrets: cấp bí mật có chủ đích cho đúng service

Một service có thể cần password, token hoặc khóa riêng. Đưa secret thẳng vào Dockerfile `ENV`, `ARG`, `COPY` hay `environment` dễ gây rò rỉ qua image metadata, history, inspect, logs hoặc source control.

Compose cho phép khai báo một secret rồi **chỉ cấp cho những services được phép sử dụng**.

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "test -s /run/secrets/api_token && echo ready; sleep 3600"]
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

File nguồn `./secrets/api_token.txt` phải tồn tại và được quản lý an toàn theo môi trường. Trong Linux container nhận secret, nó thường có đường dẫn:

~~~text
/run/secrets/api_token
~~~

### 7.1. Top-level khai báo khác service-level cấp quyền

| Thành phần | Câu hỏi |
| --- | --- |
| `secrets.api_token.file` | Secret được lấy từ nguồn nào? |
| `services.worker.secrets` | Worker có được nhận secret này không? |
| `/run/secrets/api_token` | Ứng dụng phải mở file nào để đọc secret? |
| Quyền trên file secret | UID/GID nào thực sự có thể đọc? |
| Backend/implementation | Secret được lưu/cấp phát như thế nào? |
| Rotation/reload | Khi secret thay đổi, ứng dụng nhận giá trị mới bằng cách nào? |

**Chỉ khai báo top-level secret không cấp nó cho mọi service**. Nhưng điều này không phải ranh giới bảo mật hoàn toàn khỏi người có đặc quyền cao với Docker daemon hoặc host; phải bảo vệ Docker socket, project source và hệ thống quản lý secrets.

### 7.2. Docker Compose local secrets không đồng nghĩa Swarm secrets

Điểm quan trọng cho bảo mật:

- Docker Compose local trên Linux thường cấp **file-backed secret bằng một bind mount file** vào container.
- File nguồn trên host **vẫn tồn tại theo cách người vận hành lưu nó**; nếu file đó nằm không mã hóa trên đĩa host, Compose không tự thay nó bằng một secret manager an toàn ở nguồn.
- Docker Swarm secrets có cơ chế quản lý, phân phối và lưu trữ riêng; không được suy từ chúng sang Compose standalone.
- Đường dẫn `/run/secrets/...` không tự chứng minh source secret chưa từng nằm trên disk, log, CI artifact hoặc shell history.
- File-backed secret trong local Compose có các giới hạn về thuộc tính `uid`/`gid`/`mode` do cơ chế bind mount, cần thử nghiệm quyền với chính runtime.

Bài thực hành sẽ dùng **chuỗi giả, không phải credential thật**. Trong production, nên cấp secret từ vault/secret manager hoặc kênh triển khai phù hợp, có quyền đọc tối thiểu, rotation, audit và chính sách lưu trữ.

### 7.3. Secret khác biến môi trường

~~~yaml
services:
  app:
    image: example/app:1.0
    environment:
      MODE: production
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ở đây Compose **không tự tạo** biến môi trường `DB_PASSWORD` từ secret. Ứng dụng phải đọc file `/run/secrets/db_password` hoặc dùng tính năng đọc password từ file nếu image hỗ trợ, thường theo quy ước `*_FILE` của một số image.

Nếu ứng dụng chỉ hỗ trợ password trong environment variable, cần cân nhắc rủi ro và phương án tích hợp; đừng tự giả định Docker tự chuyển file secret thành biến môi trường.

### 7.4. Runtime secrets khác BuildKit build secrets

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
~~~

Khối trên thuộc **Dockerfile/BuildKit build time**, không phải Compose service runtime secret. Với Compose, có thể cấp build secrets cho quá trình build theo Compose Build Specification, nhưng phải khai báo đúng nguồn và phạm vi.

**Đừng đưa secret runtime vào image khi build.** BuildKit secret mounts giúp hạn chế đưa credential vào layer build; Compose service secrets phục vụ container sau khi được tạo. Hai giai đoạn cần quản lý và kiểm tra riêng.

## 8. Thực hành tích hợp cả năm thành phần

Đây là bài tập tự chứa sử dụng **các image công khai** và không yêu cầu build Dockerfile mới:

- `gateway`: Nginx làm reverse proxy, đọc **config** từ file.
- `api`: Python HTTP server, ghi file `index.html` vào **named volume** và nhận kết nối trong network nội bộ.
- `worker`: Alpine, mount **cùng volume theo chế độ read-only** và nhận một **secret giả**.
- Hai networks: `frontend` phục vụ gateway, `backend` kết nối gateway/API/worker và khai báo `internal: true`.
- Chỉ gateway publish host port `127.0.0.1:18087`.

Yêu cầu: Docker Engine chạy Linux containers, Docker Compose plugin hoạt động, quyền pull images; port host TCP 18087 còn trống. Các lệnh ví dụ dùng Bash/Linux/macOS/WSL. **Không dùng dữ liệu, credential hoặc repository production cho lab**.

### 8.1. Tạo cấu trúc file

~~~text
compose-model-lab/
├── compose.yaml
├── nginx.conf
└── secrets/
    └── demo_token.txt
~~~

Từ terminal trên môi trường học:

~~~bash
mkdir -p compose-model-lab/secrets
cd compose-model-lab

# CHỈ là chuỗi giả, không phải secret thật
printf '%s\n' 'demo-value-not-a-real-secret' > secrets/demo_token.txt

# Giới hạn quyền file trên môi trường POSIX nếu phù hợp
chmod 600 secrets/demo_token.txt
~~~

**Không đưa secret file thật vào Git, image hoặc log.** Với project thật, nên thêm thư mục secrets nhạy cảm vào danh sách loại trừ phiên bản, quản lý credential qua nguồn được cấp quyền; ví dụ này dùng chuỗi thử nghiệm để không phát tán bí mật.

### 8.2. Tạo nginx.conf

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
    }
}
~~~

Cấu hình Nginx dùng **`api` là service DNS name**. Nginx cần cùng network với `api`; không sử dụng `localhost:8000` vì localhost trong gateway là gateway, không phải API.

File này sẽ được cấp cho Nginx bằng đối tượng `configs.nginx_route` và mount tại `/etc/nginx/conf.d/default.conf`.

### 8.3. Tạo compose.yaml hoàn chỉnh

~~~yaml
services:
  api:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - >
        test -f /data/index.html ||
        echo hello-from-compose-api > /data/index.html;
        exec python -m http.server 8000
        --bind 0.0.0.0 --directory /data
    networks:
      - backend
    volumes:
      - type: volume
        source: app_data
        target: /data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  gateway:
    image: nginx:stable-alpine
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend
      - backend
    ports:
      - "127.0.0.1:18087:80"
    configs:
      - source: nginx_route
        target: /etc/nginx/conf.d/default.conf

  worker:
    image: alpine:3.21
    depends_on:
      api:
        condition: service_healthy
    command:
      - sh
      - -c
      - >
        test -s /run/secrets/demo_token &&
        test -s /shared/index.html &&
        echo 'secret and data mounted correctly' &&
        exec sleep 3600
    networks:
      - backend
    volumes:
      - type: volume
        source: app_data
        target: /shared
        read_only: true
    secrets:
      - demo_token

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  app_data: {}

configs:
  nginx_route:
    file: ./nginx.conf

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
~~~

**Đây là ứng dụng lab, không phải kiến trúc production được harden hoàn chỉnh**: Nginx HTTP không có TLS, image tags chưa pin digest, các tiến trình có thể chạy với quyền mặc định của image, và secret file nằm trên host. Mục tiêu là hiểu cấu trúc Compose.

### 8.4. Đọc mô hình từ cấu hình trên

| Thành phần | Phần định nghĩa | Nơi tham chiếu | Dữ liệu/traffic thực tế |
| --- | --- | --- | --- |
| `api` | `services.api` | `volumes: app_data`, `networks: backend` | Ghi `/data/index.html`, lắng nghe TCP 8000 |
| `gateway` | `services.gateway` | Hai networks, config `nginx_route` | Proxy `api:8000` ra host loopback:18087 |
| `worker` | `services.worker` | Backend, volume RO, secret | Đọc `/shared/index.html`, kiểm tra file secret |
| `frontend` | `networks.frontend` | Gateway | Phạm vi network cho gateway |
| `backend` | `networks.backend` | Cả ba services | DNS `api`, traffic API; network internal |
| `app_data` | `volumes.app_data` | API RW, worker RO | File tồn tại ngoài vòng đời containers |
| `nginx_route` | `configs.nginx_route` | Gateway | File Nginx conf được mount đúng target |
| `demo_token` | `secrets.demo_token` | Worker | File runtime tại `/run/secrets/demo_token` |

Worker **không có config Nginx** và gateway **không được cấp secret** từ Compose model, vì chúng không tham chiếu tới những resource đó. Đây là giới hạn cấp phát ở cấp service, không thay thế kiểm soát quyền Docker host.

### 8.5. Kiểm tra cú pháp và mô hình trước khi chạy

~~~bash
docker compose version

docker compose -p compose-model-lab config --quiet
docker compose -p compose-model-lab config
docker compose -p compose-model-lab config --services
~~~

`config --quiet` kiểm tra cấu hình theo Compose CLI hỗ trợ, `config` hiển thị mô hình đã giải quyết nguồn/đường dẫn/nội suy, còn `--services` liệt kê service names. Có thể kiểm tra lỗi thiếu `nginx.conf`, file secret, lỗi YAML hoặc tham chiếu tới resource không tồn tại.

**Cảnh báo:** với project thật, `docker compose config` có thể hiển thị giá trị environment và đường dẫn nhạy cảm, nên tránh đưa toàn bộ output vào log CI công khai. Dùng chuỗi giả và kiểm soát quyền truy cập console.

### 8.6. Khởi động và kiểm tra service

~~~bash
docker compose -p compose-model-lab up -d

docker compose -p compose-model-lab ps
docker compose -p compose-model-lab logs --tail 30 api
docker compose -p compose-model-lab logs --tail 30 gateway
docker compose -p compose-model-lab logs --tail 30 worker
~~~

Do gateway/worker dùng `depends_on.condition: service_healthy`, Compose sẽ đợi API healthy trong giai đoạn khởi tạo trước khi tiến hành những dependency theo khả năng implementation.

Nếu `api` chưa khỏe, kiểm tra log API và kết quả healthcheck; không suy rằng `depends_on` đã tự sửa lỗi network hoặc ứng dụng.

Từ host chạy Docker Engine (hoặc nơi Docker Desktop forward host port phù hợp):

~~~bash
curl -fsS http://127.0.0.1:18087/
~~~

Kết quả mong đợi:

~~~text
hello-from-compose-api
~~~

Dữ liệu đi theo đường: host port 18087 → gateway:80 → Nginx config → `api:8000` trong `backend` → file trên `app_data`.

### 8.7. Kiểm tra dữ liệu của volume

~~~bash
docker compose -p compose-model-lab exec api \
  cat /data/index.html

docker compose -p compose-model-lab exec worker \
  cat /shared/index.html
~~~

Cả hai cùng đọc được nội dung `hello-from-compose-api`. Nhưng `worker` mount với `read_only: true`, vì vậy việc thử ghi vào `/shared` từ worker sẽ bị chặn ở mount, ngoài các giới hạn quyền tệp khác.

Xem metadata mount thực tế:

~~~bash
docker compose -p compose-model-lab ps -q api
docker compose -p compose-model-lab ps -q worker

docker inspect "$(docker compose -p compose-model-lab ps -q worker)" \
  --format '{{json .Mounts}}'
~~~

Kiểm tra `Type=volume`, `Destination=/shared`, `RW=false` ở mount của worker. Cú pháp `$(...)` dùng cho Bash; PowerShell có thể dùng biến để lấy ID trước.

### 8.8. Kiểm tra config và secret không lộ nội dung

~~~bash
# Nginx kiểm tra cấu hình được mount; không in secret
docker compose -p compose-model-lab exec gateway \
  nginx -t

# Worker kiểm tra file secret có tồn tại nhưng không in giá trị
docker compose -p compose-model-lab exec worker \
  sh -c 'test -s /run/secrets/demo_token && echo "secret file available"'
~~~

Có thể dùng:

~~~bash
docker inspect "$(docker compose -p compose-model-lab ps -q gateway)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose -p compose-model-lab ps -q worker)" \
  --format '{{json .Mounts}}'
~~~

Hai lệnh giúp thấy mount type, source/destination và trạng thái RO/RW. Không cần `cat` secret hoặc ghi nó vào `docker logs` để chứng minh được cấp đúng; kiểm tra **quyền và tồn tại file** là đủ cho bài lab.

### 8.9. Kiểm tra DNS/network

Từ gateway, thử request tới API bằng tên service:

~~~bash
docker compose -p compose-model-lab exec gateway \
  wget -qO- http://api:8000/
~~~

Nginx Alpine thường có BusyBox `wget`; nếu image thay đổi và không có lệnh đó, dùng công cụ khác đã được xác nhận là tồn tại thay vì mặc định mọi image production có shell.

Với gateway trên cả hai networks và API chỉ trên backend, DNS `api` được phân giải ở network chung. Worker cũng nằm trên backend; không có nghĩa mọi thứ có thể truy cập từ Internet, vì chỉ gateway có `ports:` host.

### 8.10. Dừng và khởi động lại để quan sát vòng đời volume

~~~bash
docker compose -p compose-model-lab down

# Named volume còn tồn tại sau down thông thường
docker volume ls

docker compose -p compose-model-lab up -d
curl -fsS http://127.0.0.1:18087/
~~~

Khi API được tạo lại, `test -f /data/index.html` thấy file cũ trên named volume và không ghi đè. Đây là phép thử dữ liệu bền vững **qua vòng đời container**.

Để kết thúc lab, dừng project:

~~~bash
docker compose -p compose-model-lab down
~~~

Nếu sau này muốn xóa **chính volume dữ liệu giả** của bài học, kiểm tra đúng tên/owner và có thể cân nhắc `down --volumes`. **Không chạy `down --volumes` cho project production hoặc project chứa dữ liệu cần giữ**; các volume do Compose quản lý có thể bị xóa.

Tệp `compose.yaml`, `nginx.conf`, `secrets/demo_token.txt` do người học tạo trên host vẫn còn sau `docker compose down`; Compose không xóa source files của project.

## 9. Luồng tham chiếu: top-level resource không tự cấp cho mọi service

Một cách đọc Compose file dễ kiểm chứng là xuất phát từ **service**, không xuất phát từ danh sách resource.

~~~mermaid
flowchart LR
    S["services.worker"] --> N["networks: backend"]
    S --> V["volumes: app_data"]
    S --> SE["secrets: demo_token"]
    R["Top-level resources"] --> ND["networks.backend"]
    R --> VD["volumes.app_data"]
    R --> SD["secrets.demo_token"]
    N --> ND
    V --> VD
    SE --> SD
    R --> CF["configs.nginx_route"]
    G["services.gateway"] --> CF
~~~

### 9.1. Đọc sai và đọc đúng

| Cách hiểu sai | Cách hiểu đúng |
| --- | --- |
| Có `secrets:` ở cuối file nghĩa mọi service nhận secret | Mỗi service phải khai báo `secrets` cần dùng |
| Có `volumes:` ở top-level nghĩa mọi container tự lưu dữ liệu bền vững | Service phải mount volume tại đúng path ứng dụng ghi |
| Có `configs:` nghĩa nội dung config tự được app đọc | File phải được cấp và app phải đọc/reload đúng path |
| Có `networks.backend` nghĩa mọi service đều cùng mạng | Service phải gắn vào backend, trừ mạng default áp dụng ngầm |
| Có `ports:` nghĩa app đã bind đúng IP/port | Port publishing không thay đổi server socket |
| Có `depends_on` nghĩa DB không bao giờ lỗi sau startup | Dependency ordering không thay thế retry, readiness liên tục |
| Có `restart:` nghĩa service unhealthy sẽ tự restart | Standalone restart policy phản ứng vòng đời PID 1 |

### 9.2. Phạm vi và quyền truy cập khác nhau

Network quyết định **đường kết nối**, volume quyết định **vùng dữ liệu file**, config quyết định **dữ liệu cấu hình cấp phát**, secret quyết định **bí mật cấp phát**, còn ứng dụng vẫn tự kiểm soát **xác thực, phân quyền và hành vi runtime**.

Không một thành phần riêng lẻ nào thay thế được tất cả thành phần khác.

## 10. Sự khác biệt giữa configs, secrets, volumes và environment

| Đặc điểm | Configs | Secrets | Volumes | Environment |
| --- | --- | --- | --- | --- |
| Mục tiêu | File cấu hình không nhạy cảm | File dữ liệu nhạy cảm được cấp cho service | Lưu trữ dữ liệu ứng dụng | Giá trị cấu hình process |
| Nguồn thường gặp | File/content/env/external theo hỗ trợ | File/env/external theo hỗ trợ | Driver hoặc backend storage | Literal, interpolation, env file |
| Service tham chiếu | `configs:` | `secrets:` | `volumes:` | `environment:`/`env_file:` |
| Đường dẫn mặc định | Có thể là `/TEN_CONFIG` trên Linux; nên chỉ định target | Thường `/run/secrets/TEN_SECRET` trên Linux | Do service chọn target | Không phải file mặc định |
| Read-only | Cấp dưới dạng config file; thực tế tùy backend | Cấp dưới dạng file với quyền hạn chế theo backend | RO hoặc RW tùy mount | Có thể được process ghi/đọc theo OS |
| Giữ dữ liệu qua recreate | Theo nguồn config/external | Theo nguồn/vòng đời secret | Named volume thường giữ | Theo config/deploy, không phải data store |
| Bảo mật bí mật | Không nên dùng | Có mục đích cấp bí mật, nhưng backend phải được đánh giá | Không tự là secret manager | Không phù hợp với nhiều loại secret |
| Phạm vi chia sẻ | Service được cấp | Service được cấp | Service mount cùng source | Process trong container |

**Không suy từ tên key ra đặc tính security tuyệt đối**: local Compose configs/secrets có thể dựa trên bind mounts tới file host, trong khi Swarm/backend khác có khả năng quản lý tài nguyên riêng. Luôn kiểm tra implementation, nguồn dữ liệu, ACL/permission và cách ứng dụng sử dụng.

## 11. Phạm vi project và external resources

Các top-level resources thường được Compose tạo theo **project scope**, nhưng có thể yêu cầu dùng tài nguyên quản lý bên ngoài bằng `external: true`.

~~~yaml
networks:
  shared_net:
    external: true
    name: organization-shared-network

volumes:
  shared_data:
    external: true
    name: organization-shared-data
~~~

Service phải tham chiếu đúng resource để sử dụng:

~~~yaml
services:
  app:
    image: example/app:1.0
    networks:
      - shared_net
    volumes:
      - shared_data:/data
~~~

Những ví dụ trên **không chạy độc lập** nếu external resources không tồn tại. External network/volume phải được quản trị bởi chính sách chủ sở hữu tài nguyên, với yêu cầu backup, access và retention rõ ràng.

### 11.1. name khác external

~~~yaml
volumes:
  shared_data:
    name: organization-shared-data
~~~

`name` chọn tên nền tảng, không thêm project prefix. Nhưng nếu không có `external: true`, vòng đời tài nguyên vẫn có thể thuộc Compose project. Trong mô hình chia sẻ dữ liệu xuyên project, dùng external resource rõ ràng giúp tránh vô tình xóa trong lệnh `down -v`.

### 11.2. Cẩn thận khi chạy nhiều project cùng source

Nếu hai project cùng dùng:

- **Network external**: container các project có thể cùng nằm trong một vùng kết nối, cần xác thực và giới hạn truy cập.
- **Volume external**: ứng dụng có thể chia sẻ cùng filesystem, cần quy tắc concurrent writes và owner rõ ràng.
- **Config/secret external**: phụ thuộc backend có hỗ trợ external resource và policy; local Compose không tự cung cấp kho secret phân tán an toàn.
- **Host ports**: mỗi project cần tránh trùng host IP/port.
- **Project name**: cần duy trì ổn định nếu muốn `up/down` áp dụng đúng tài nguyên.

## 12. Các thao tác Compose và tác động tới năm thành phần

| Lệnh | Tác động chính | Cần lưu ý |
| --- | --- | --- |
| `docker compose config` | Hợp nhất, nội suy, hiển thị mô hình | Có thể lộ env/path nhạy cảm trong output |
| `docker compose up -d` | Tạo/khởi động service và resource cần thiết | Có thể pull/recreate, phụ thuộc runtime thực |
| `docker compose build` | Build images của services có `build:` | Không phải lệnh cập nhật tất cả container đang chạy |
| `docker compose pull` | Pull image references | Không tự thay đổi container đang chạy |
| `docker compose ps` | Quan sát containers thuộc project | Health/port chỉ là thông tin trạng thái, không bảo đảm app đúng |
| `docker compose logs` | Đọc stdout/stderr service | Có thể chứa dữ liệu nhạy cảm do ứng dụng in ra |
| `docker compose exec SERVICE` | Chạy command trong service container hiện có | Image tối giản có thể thiếu shell/tool |
| `docker compose run --rm SERVICE` | Tạo container chạy một lần với cấu hình service | Port publishing/entrypoint khác tùy options |
| `docker compose stop` | Dừng containers | Không tự xóa named volumes |
| `docker compose start` | Khởi động containers đã có | Không tự áp mọi thay đổi Compose file |
| `docker compose down` | Xóa containers/networks thuộc project | Thường giữ named volumes |
| `docker compose down -v` | Xóa thêm volumes được Compose quản lý | **Nguy cơ mất dữ liệu** |
| `docker compose up --force-recreate` | Tạo lại containers theo model | Có downtime; không làm secret mới trở thành hợp lệ tự động |

### 12.1. Thay đổi Compose file và việc cập nhật runtime

Ví dụ thay `gateway.configs`, `ports` hoặc `networks` trong file không làm container đang chạy tự biến đổi ngay. Cần để Compose áp dụng lại mô hình bằng thao tác phù hợp, thường là `docker compose up -d`; tùy thay đổi Compose có thể recreate container.

`docker compose restart` thường chỉ **restart container hiện có**, không phải giải pháp áp mọi thay đổi cấu hình được khai báo sau khi nó được tạo. Luôn kiểm tra container mới/đang chạy bằng `docker inspect`, không chỉ tin `docker compose config`.

### 12.2. Năm tầng xác nhận

1. **Model:** `docker compose config` và service/resource references có đúng?
2. **Objects:** Docker Engine đã tạo network/volume/container mong đợi?
3. **Mounts:** `.Mounts` có source, target, mode như yêu cầu?
4. **Connectivity:** DNS service, network và host port hoạt động từ client thật?
5. **Application:** config đã được app nạp, secret đọc đúng file, dữ liệu bền vững và health đạt mục tiêu?

Một file YAML hợp lệ **không bảo đảm** cả năm tầng đều hoạt động.

## 13. Bảo mật: những ranh giới cần thiết khi dùng Compose

Compose tiện lợi nhưng không phải một sandbox bao trùm mọi rủi ro.

### 13.1. Secrets và logs

- Không đặt token/password trong `image:`, Dockerfile `ENV`/`ARG`, source code hoặc command-line arguments.
- Không mặc định `.env` là secret store. Đây thường là nguồn nội suy cấu hình dễ lọt vào logs/inspect.
- Với secrets file trên host, kiểm soát quyền đọc, encryption at rest và vòng đời file nguồn.
- Không `cat` secret vào logs hoặc output healthcheck.
- Secret rotation cần xem ứng dụng đọc lại file khi nào và Compose/backend có làm mới mount thế nào; không cho rằng một thay đổi file sẽ tự khiến mọi process dùng giá trị mới.
- Không cấp cùng secret cho các service không cần sử dụng.

### 13.2. Docker daemon và các mounts

- Người có quyền thao tác Docker daemon rootful thường có quyền rất mạnh, bao gồm tạo container mount volume/file.
- Tránh mount `/var/run/docker.sock` vào ứng dụng không tin cậy để “điều khiển Compose từ bên trong”.
- Chọn user non-root khi phù hợp, hạn chế Linux capabilities, `read_only` root filesystem và mounts RW không cần thiết.
- Named volumes cần backup, quota/giám sát và kế hoạch restore; Compose không tự tạo backup.
- Xem xét rủi ro shared volume bị thay đổi bởi một service khác trong project.

### 13.3. Network và cổng

- Chỉ publish những cổng cần từ host; nội bộ container dùng DNS service trên network chung.
- Trong lab, `127.0.0.1:18087:80` giới hạn host-side port, trong khi Nginx vẫn bind `0.0.0.0:80` bên trong container theo cấu hình.
- `internal: true` giúp phân tách network nhưng không thay thế authentication, TLS, firewall hoặc host policy.
- Một service nằm trên hai networks có thể có đường đi ngoài qua network không internal.
- Không public development server/debug endpoint chỉ để sửa lỗi kết nối.

### 13.4. Image và supply chain

- Trong production, dùng image từ registry tin cậy, scan dependency, kiểm tra SBOM/provenance và pin artifact bằng digest khi yêu cầu tái lập.
- Tag như `:stable` có thể thay đổi; một lần `docker compose pull` không làm container hiện tại tự đổi image.
- Khi dùng `build:`, tách BuildKit secrets với runtime secrets và tránh đưa credential vào Docker image layers.
- Giới hạn resource CPU/memory để giảm tác động khi container lỗi hoặc bị quá tải; các giới hạn này không thay thế phân quyền.

## 14. Troubleshooting theo từng thành phần

| Triệu chứng | Thành phần có thể sai | Cách xác minh |
| --- | --- | --- |
| `docker compose config` báo service tham chiếu unknown network | `networks` | Kiểm tra key top-level và `services.*.networks` |
| Container không gọi được `api:8000` | `networks`, server bind, DNS | Xem hai service cùng network, app bind `0.0.0.0`, logs |
| Host không vào được gateway | `ports`, app listener, host firewall | `docker compose ps`, `docker port`, curl đúng host/context |
| App có file nhưng worker không thấy | `volumes` | Inspect `.Mounts[].Name`/`Destination`, source volume |
| Recreate container thì file biến mất | Ghi ngoài volume hoặc dùng tmpfs | Xem đường dẫn app ghi, runtime mounts |
| `down -v` xóa data | Named volume lifecycle | Khôi phục backup; tránh `-v` cho dữ liệu thật |
| Service không đọc được config | `configs` | Kiểm tra file nguồn, `target`, quyền, app đã reload |
| Config thay đổi nhưng Nginx vẫn dùng cũ | Mount/recreate/reload | `nginx -t`, logs, thao tác cập nhật Compose |
| Worker không thấy `/run/secrets/demo_token` | `secrets` | Cấp quyền service-level, file nguồn, `.Mounts` |
| Secret có đường dẫn đúng nhưng app báo permission denied | Secrets file/UID/GID | Quyền source/target, user runtime, backend limitation |
| `depends_on` chưa giúp app kết nối DB sau startup | `services`/readiness | `service_healthy`, retry/reconnect ứng dụng |
| `restart: always` nhưng unhealthy vẫn không restart | Restart policy semantics | Xem PID 1, `Health`, `RestartCount` |
| `docker compose up` báo name already in use | Project/container_name | Kiểm tra project name và container-name collisions |
| Chạy 2 projects nhưng một project không thấy volume/network bên kia | Project scoping | Dùng external resource có chủ đích, so actual names |
| Local secrets có file trên disk host | Local Compose delivery | Cơ chế file-backed bind; xem source security, secret manager |
| Build succeeds nhưng container vẫn image cũ | Image vs service lifecycle | `docker compose up` recreate/pull policy, image digest |
| Config/secrets được cấp nhưng không thấy tác dụng | Ứng dụng không đọc file hoặc không reload | Xem command/entrypoint, path, app logs |
| Network internal vẫn có egress qua gateway | Service có thêm network ngoài | Inspect mọi network của service, routes/policy |
| Port khác khi đổi project hoặc context | Host binding/context | Xem Docker context, effective Compose model, port ownership |

### 14.1. Bộ lệnh kiểm tra tối thiểu

~~~bash
# 1. Đúng project và Docker daemon?
docker context show
docker compose -p compose-model-lab config
docker compose -p compose-model-lab ps

# 2. Có network/volume nào được tạo?
docker network ls
docker volume ls

# 3. Từng service đang mount tài nguyên gì?
docker inspect "$(docker compose -p compose-model-lab ps -q api)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose -p compose-model-lab ps -q gateway)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose -p compose-model-lab ps -q worker)" \
  --format '{{json .Mounts}}'

# 4. Đọc log startup và health
docker compose -p compose-model-lab logs --tail 50

# 5. Thử từ client thật
curl -v http://127.0.0.1:18087/
~~~

Các lệnh này chỉ chạy được sau khi đã tạo đúng project lab; với một project khác phải thay tên project, service và port. Khi ứng dụng dùng image tối giản không có shell, `docker compose exec ... sh` có thể thất bại; không đổi image production hoặc cấp thêm đặc quyền chỉ để điều tra.

### 14.2. Quy trình xác định root cause

~~~mermaid
flowchart TD
    START["Compose stack không hoạt động"] --> MODEL{"docker compose config hợp lệ?"}
    MODEL -->|Không| FIX1["Sửa YAML, refs, paths, interpolation"]
    MODEL -->|Có| OBJECT{"Các container, network, volume đã tạo?"}
    OBJECT -->|Không| FIX2["Kiểm tra pull/build, Docker daemon, permissions"]
    OBJECT -->|Có| MOUNT{"Mount config/secret/volume đúng?"}
    MOUNT -->|Không| FIX3["Kiểm tra source, target, RO/RW, UID/GID"]
    MOUNT -->|Có| NET{"Service DNS + port reachable?"}
    NET -->|Không| FIX4["Kiểm tra network chung, bind, ports, firewall"]
    NET -->|Có| APP{"Ứng dụng đã đọc config,<br/>ready và phục vụ đúng?"}
    APP -->|Không| FIX5["Inspect health, logs, dependency, resources"]
    APP -->|Có| DONE["Ghi nhận cấu hình + kiểm thử hồi quy"]
~~~

Trình tự trên giúp tránh “sửa tất cả cùng lúc”. Một lỗi như `Connection refused` thường cần kiểm tra **bind/port/network**, còn `Permission denied` với config/secret/volume thường liên quan **mount và UID/GID**. Cả hai không thể sửa bằng tăng restart policy.

## 15. Những tình huống thiết kế cần cân nhắc

### 15.1. Microservices nhỏ

Một Compose project gồm gateway, API, worker và database có thể dùng hai networks: ingress cho gateway và backend cho API/DB. Database chỉ nên có network backend, không nhất thiết phải publish port ra host. API dùng DNS `db:5432` chứ không dùng `localhost:5432`.

Nếu API và worker dùng chung volume, cần xác định ai được ghi, có cần locking hay không. Nếu chúng chỉ cần trao đổi tác vụ, message queue hoặc database thường phù hợp hơn việc ghi/đọc cùng file.

### 15.2. Môi trường phát triển

Compose hữu ích để developer khởi động nhiều dependency và dùng bind mount source code. Nhưng file host `./src` có thể che code đã COPY trong image; quyền file và hot reload khác giữa Linux, Docker Desktop và rootless daemon.

Nên dùng Compose profiles hoặc override files dành cho development, tránh đưa debugger, credential thử nghiệm hoặc host ports mở toàn mạng sang production.

### 15.3. CI và thử nghiệm tích hợp

Một pipeline có thể:

1. Build image với BuildKit.
2. Dùng `docker compose up -d` khởi động các dependencies.
3. Chờ readiness/health của service đúng nghĩa.
4. Chạy integration tests qua service DNS.
5. Thu thập logs/metrics khi lỗi.
6. Dọn stack bằng project name riêng để tránh xung đột job khác.

Không chạy `down -v` trên resources chung; CI nên dùng project riêng và tài nguyên thử nghiệm có lifecycle rõ ràng.

### 15.4. Production và giới hạn của Compose standalone

Docker Compose đặc biệt hữu ích cho ứng dụng trên một Docker Engine hoặc workflow phát triển/CI. Nhưng không tự cung cấp mọi khả năng của orchestrator lớn: multi-host scheduling, high availability khi host chết, rollout/rollback không gián đoạn, secret manager tập trung và storage replication.

Nếu mục tiêu triển khai yêu cầu HA, cần thiết kế bộ điều phối và backend phù hợp; **không suy rằng việc có `services`, `networks`, `volumes`, `configs`, `secrets` đồng nghĩa đã có ứng dụng phân tán an toàn**.

## 16. Câu hỏi tự kiểm tra

1. **Compose khác Dockerfile ở đâu?** Dockerfile mô tả cách tạo image; Compose mô tả ứng dụng gồm services và tài nguyên runtime.
2. **`services.api` có phải tên image không?** Không. Đây là service name; `image:` chỉ ra image.
3. **Hai services không khai báo networks riêng thường ở đâu?** Compose thường tạo default project network và gắn các service vào đó.
4. **Container A gọi container B cùng network nên dùng gì?** DNS service name và container port, không dùng loopback của A.
5. **`ports:` khác `expose:`?** `ports` publish host port; `expose` mô tả cổng nội bộ, không publish ra host.
6. **Khai báo `volumes.app_data` top-level có tự mount vào mọi service không?** Không, service phải tham chiếu.
7. **Tại sao dữ liệu volume thường còn sau `docker compose down`?** Named volume có lifecycle độc lập với container.
8. **`down --volumes` nguy hiểm thế nào?** Có thể xóa named volumes do Compose quản lý và dữ liệu của chúng.
9. **Hai Compose projects cùng có key `app_data` có tự share volume không?** Không; project scoping thường làm tên vật lý khác.
10. **Khi nào nên dùng `external: true`?** Khi dùng tài nguyên đã tồn tại do hệ thống khác quản lý, với owner/lifecycle rõ ràng.
11. **`configs` cấp điều gì?** File cấu hình không nhạy cảm mà service được phép mount/đọc.
12. **Nếu config được mount nhưng app không đọc path đó, có tự áp dụng không?** Không.
13. **Top-level `secrets` có làm mọi service tự nhận secret không?** Không. Service phải được cấp rõ ràng.
14. **Compose secret file thường nằm ở đâu trong Linux container?** `/run/secrets/TEN_SECRET`.
15. **Local Compose file secret có tự mã hóa file nguồn ở host không?** Không; file nguồn vẫn được bảo vệ theo cơ chế host/backend.
16. **Compose `environment:` có tương đương `secrets:` không?** Không; environment variables không phải cơ chế secret file chuyên dụng.
17. **BuildKit secret mounts và Compose service secrets dùng vào cùng thời điểm không?** Không; lần lượt build time và runtime.
18. **`depends_on.service_healthy` có tự restart dependency unhealthy sau deploy không?** Không.
19. **`restart: unless-stopped` có tự restart unhealthy standalone container không?** Không chỉ vì unhealthy.
20. **`internal: true` có làm gateway hai networks hoàn toàn không có egress không?** Không; gateway vẫn có network không internal.
21. **Volume RO ở worker có ngăn API ghi volume không?** Không; RO chỉ áp cho mount của worker.
22. **Tại sao `docker compose config` chưa đủ xác nhận stack chạy đúng?** Nó không chứng minh container mounts, mạng, sức khỏe và logic ứng dụng.
23. **Một cấu hình Nginx thay đổi có tự áp dụng ngay không?** Không nhất thiết; cần xem mount, reload hoặc recreate.
24. **Nếu muốn scale worker, cần lưu ý gì?** Không đặt `container_name` cố định, tránh xung đột resource và thiết kế xử lý đồng thời/idempotency.
25. **Vì sao dùng một Compose file không đồng nghĩa đạt HA đa host?** Compose standalone không tự cung cấp multi-host scheduler, shared storage hoặc failover.

## Tài liệu chính thức

- [Docker Docs – Compose file reference](https://docs.docker.com/reference/compose-file/): cấu trúc mô hình Compose và các phần tử.
- [Docker Docs – Services](https://docs.docker.com/reference/compose-file/services/): image, build, command, healthcheck, depends_on, networks, volumes, configs, secrets.
- [Docker Docs – Networks](https://docs.docker.com/reference/compose-file/networks/): top-level networks, default/internal/external.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service DNS, network lifecycle và các dạng cấu hình.
- [Docker Docs – Volumes](https://docs.docker.com/reference/compose-file/volumes/): named/external volume và chia sẻ.
- [Docker Docs – Configs](https://docs.docker.com/reference/compose-file/configs/): config sources, service grants và quyền file.
- [Docker Docs – Secrets](https://docs.docker.com/reference/compose-file/secrets/): secret sources và service grants.
- [Docker Docs – Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): file-backed secret, `/run/secrets` và giới hạn triển khai.
- [Docker Docs – Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy` và restart khi Compose thực hiện thao tác.
- [Docker Docs – Docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra cấu hình kết quả.
- [Docker Docs – Docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): vòng đời containers, networks và volumes.
- [Docker Docs – Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): tích hợp build/BuildKit.

**Mô hình ghi nhớ:** **`services` quyết định *ai chạy gì***, **`networks` quyết định *ai kết nối được với ai***, **`volumes` quyết định *dữ liệu nào được giữ và chia sẻ***, **`configs` quyết định *cấu hình không bí mật nào được cấp như file***, còn **`secrets` quyết định *bí mật nào được cấp cho đúng service***. Top-level khai báo **nguồn/tài nguyên**, service-level khai báo **quyền sử dụng và vị trí gắn**. Sau khi `docker compose config` hợp lệ, vẫn phải kiểm tra Docker Engine objects, mounts, service DNS/ports, quyền đọc, health và chức năng ứng dụng thật.
