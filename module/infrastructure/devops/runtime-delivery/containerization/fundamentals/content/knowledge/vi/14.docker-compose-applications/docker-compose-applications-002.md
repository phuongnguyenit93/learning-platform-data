# Cấu trúc tệp Compose với services, networks và volumes

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, bài học này hướng dẫn đọc và tổ chức tệp Compose thông qua ba khối quan trọng: `services`, `networks` và `volumes`. Ba khối này mô tả container nào cần chạy, các container kết nối với nhau qua mạng nào và dữ liệu nào cần được lưu độc lập với vòng đời container.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Compose tập hợp cấu hình nhiều container trong một mô hình khai báo, giúp môi trường phát triển, kiểm thử và triển khai lặp lại được.

## 1. Compose file mô tả một ứng dụng nhiều container

Docker Compose dùng tệp YAML để mô tả các service và tài nguyên mà ứng dụng cần. Thay vì phải ghi nhớ nhiều lệnh `docker run` với các tham số mạng, volume và biến môi trường, người vận hành khai báo cấu hình trong một hoặc nhiều Compose file rồi dùng `docker compose` để tạo và quản lý ứng dụng.

Một cấu trúc tối giản:

```yaml
services:
  api:
    image: example/orders-api:1.0

  db:
    image: postgres:16

networks:
  backend:

volumes:
  db-data:
```

Trong cấu trúc này:

- `services` khai báo các thành phần chạy dưới dạng container, ví dụ API và database.
- `networks` khai báo mạng dùng để kết nối các service.
- `volumes` khai báo vùng lưu trữ được quản lý độc lập với container.

Compose file được xử lý theo Compose Specification hiện đại. Thuộc tính top-level `version` trong các file Compose cũ đã trở thành thông tin lỗi thời và không cần thêm vào file mới. Có thể bắt đầu trực tiếp bằng `services`.

```mermaid
flowchart TB
    CF[Compose file YAML]
    S[services]
    N[networks]
    V[volumes]
    API[Service api]
    DB[Service db]
    FE[Network frontend]
    BE[Network backend]
    DATA[Named volume db-data]
    CF --> S
    CF --> N
    CF --> V
    S --> API
    S --> DB
    N --> FE
    N --> BE
    V --> DATA
    API --- FE
    API --- BE
    DB --- BE
    DB --- DATA
```

`services`, `networks` và `volumes` là các khóa ở cấp cao nhất của YAML. Một service tham chiếu đến network và volume bằng tên được khai báo trong các khối tương ứng.

## 2. Khối services: khai báo các thành phần ứng dụng

`services` là khối trung tâm của Compose file. Mỗi khóa con là tên một service; giá trị của nó mô tả cách Compose tạo và chạy container cho service đó.

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
```

Compose tạo container cho service `api` và `db`. Tên service cũng có vai trò trong service discovery: các container cùng network có thể dùng tên service để tìm nhau qua DNS nội bộ.

### 2.1. image và build

Service có thể dùng image đã có trong registry hoặc build image từ source:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.0

  worker:
    build:
      context: ./worker
      dockerfile: Dockerfile
    image: example/orders-worker:dev
```

- `image` chỉ định image mà container sẽ sử dụng.
- `build.context` chỉ định build context được gửi cho builder.
- `build.dockerfile` chọn Dockerfile bên trong build context.
- Có thể khai báo cả `build` và `image`: Compose build image rồi gắn tên theo `image` khi cấu hình build phù hợp.

Nếu chỉ có `image`, Compose có thể pull image từ registry khi image chưa có local và chính sách pull cho phép. Nếu có `build`, Compose có thể build image từ context theo lệnh được gọi.

### 2.2. ports và expose

`ports` publish cổng container ra host:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"
```

Vế trái là cổng host, vế phải là cổng container. Có thể chỉ định địa chỉ IP host:

```yaml
ports:
  - "127.0.0.1:8080:8080"
```

Ví dụ này chỉ bind cổng host trên loopback, phù hợp khi chỉ muốn client trên host truy cập. Cách publish cụ thể còn phụ thuộc nền tảng Docker và cấu hình mạng.

`expose` mô tả cổng mà service cung cấp cho các container khác trên network; nó không publish cổng ra host:

```yaml
services:
  api:
    image: example/orders-api:1.0
    expose:
      - "8080"
```

Trong user-defined network, container thường có thể kết nối đến cổng ứng dụng đang lắng nghe mà không cần `expose`. Trường này chủ yếu là metadata và tài liệu hóa cổng nội bộ; nó không thay thế cấu hình network hoặc firewall.

### 2.3. environment và env_file

`environment` khai báo biến môi trường được truyền vào container:

```yaml
services:
  api:
    image: example/orders-api:1.0
    environment:
      APP_ENV: development
      DB_HOST: db
      DB_PORT: "5432"
```

Có thể dùng `env_file` để nạp một nhóm biến từ file:

```yaml
services:
  api:
    image: example/orders-api:1.0
    env_file:
      - ./config/api.env
```

`environment` có độ ưu tiên cao hơn `env_file` nếu cùng một biến được khai báo ở cả hai nơi. File `.env` ở cạnh Compose file thường phục vụ nội suy biến trong Compose model; nó không tự động đưa tất cả biến vào container. Cần phân biệt `.env`, `env_file` và `environment`.

Không đặt password hoặc token trực tiếp trong Compose file được commit. Dùng secret management phù hợp cho dữ liệu nhạy cảm và bảo vệ file env có chứa giá trị riêng của môi trường.

### 2.4. command và entrypoint

Có thể ghi đè command mặc định của image:

```yaml
services:
  worker:
    image: example/orders-worker:1.0
    command: ["python", "worker.py"]
```

`entrypoint` thay thế ENTRYPOINT của image. `command` cung cấp lệnh hoặc tham số mặc định tương ứng với cấu hình image. Cần hiểu cách hai trường này kết hợp với `ENTRYPOINT` và `CMD` trong Dockerfile để tránh vô tình bỏ mất executable hoặc tham số cần thiết.

### 2.5. restart, healthcheck và depends_on

`restart` mô tả chính sách khởi động lại container khi tiến trình kết thúc:

```yaml
restart: unless-stopped
```

`healthcheck` xác định cách kiểm tra trạng thái sẵn sàng của service:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 10s
```

Trong Compose, `depends_on` có thể xác định thứ tự khởi động và điều kiện phụ thuộc:

```yaml
depends_on:
  db:
    condition: service_healthy
```

`service_healthy` yêu cầu service `db` đạt trạng thái healthy trước khi Compose khởi động service phụ thuộc trong thao tác `up`. Nếu chỉ khai báo dạng ngắn `depends_on: - db`, Compose bảo đảm thứ tự tạo/khởi động nhưng không có nghĩa database đã sẵn sàng nhận kết nối.

Healthcheck không thay thế khả năng retry của ứng dụng. Trong vận hành thực tế, database vẫn có thể restart hoặc tạm thời không truy cập được sau khi API đã chạy; ứng dụng cần xử lý reconnect và backoff.

## 3. Khối networks: định nghĩa phạm vi giao tiếp

`networks` ở cấp cao nhất khai báo các mạng mà project sử dụng. Service tham gia mạng bằng cách tham chiếu tên network trong phần cấu hình service.

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
```

Trong ví dụ, API tham gia cả `frontend` và `backend`; database chỉ tham gia `backend`. Container ở `frontend` không tự động giao tiếp với database vì chúng không có network chung. API đóng vai trò thành phần kết nối giữa hai network.

### 3.1. Network mặc định của Compose

Nếu không khai báo `networks` ở cấp cao nhất và không chỉ định network riêng cho service, Compose tạo một network mặc định cho project. Các service trong cùng project được kết nối vào network đó và có thể dùng tên service để phân giải.

Ví dụ tối giản:

```yaml
services:
  api:
    image: example/orders-api:1.0
  db:
    image: postgres:16
```

Hai service cùng tham gia network mặc định. API có thể dùng hostname `db` để kết nối database nếu ứng dụng lắng nghe đúng cổng.

Khi cần tách vùng giao tiếp hoặc gắn cấu hình driver cụ thể, khai báo network tường minh sẽ giúp file dễ hiểu và kiểm soát tốt hơn.

### 3.2. driver và internal

Network có thể khai báo driver:

```yaml
networks:
  backend:
    driver: bridge
```

`bridge` thường được dùng cho các container trên cùng Docker Engine. Với môi trường Swarm, overlay network phục vụ kết nối giữa các node theo cấu hình cluster.

Có thể đặt network ở chế độ internal:

```yaml
networks:
  data-net:
    driver: bridge
    internal: true
```

`internal: true` tạo network cô lập với kết nối bên ngoài theo hành vi của Docker network. Nếu service cần truy cập Internet hoặc network khác, cần thiết kế thêm network phù hợp. Không nên đặt `internal` chỉ vì muốn ẩn cổng; publish port, firewall và network isolation là các khía cạnh riêng cần đánh giá.

### 3.3. Network alias

Service có thể có alias bổ sung trong phạm vi network:

```yaml
services:
  db:
    image: postgres:16
    networks:
      backend:
        aliases:
          - orders-database

networks:
  backend:
```

Các container khác trên `backend` có thể dùng tên service `db` hoặc alias `orders-database` để phân giải endpoint. Alias chỉ có hiệu lực trên network được khai báo.

### 3.4. external network

Có thể yêu cầu Compose dùng network đã tồn tại bên ngoài project:

```yaml
networks:
  shared-proxy:
    external: true
    name: shared-proxy
```

Với `external: true`, Compose không tạo hoặc quản lý vòng đời network đó như tài nguyên nội bộ của project. Network phải tồn tại trước khi chạy Compose; nếu không, thao tác triển khai sẽ báo lỗi. Có thể tạo trước bằng:

```bash
docker network create shared-proxy
```

External network hữu ích khi nhiều Compose project cần kết nối qua một network dùng chung. Cần kiểm soát rõ service nào được tham gia network này vì phạm vi giao tiếp rộng hơn một project đơn lẻ.

## 4. Khối volumes: khai báo dữ liệu bền vững

`volumes` ở cấp cao nhất khai báo named volume mà project sử dụng. Service tham chiếu volume đó trong phần `volumes` của mình.

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

`db-data` là tên logic trong Compose file. Docker tạo named volume và gắn nó vào `/var/lib/postgresql/data` bên trong container database. Dữ liệu volume tồn tại độc lập với container; nếu container bị xóa và tạo lại, service có thể dùng lại volume đó.

### 4.1. Cấu hình volume driver

Mặc định, Compose dùng local volume driver:

```yaml
volumes:
  db-data:
    driver: local
```

Có thể khai báo driver options khi backend hỗ trợ:

```yaml
volumes:
  shared-data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /srv/shared-data
```

Ví dụ này cấu hình local driver dùng một đường dẫn host theo kiểu bind. Cần bảo đảm đường dẫn host tồn tại và quyền truy cập phù hợp. Với bind mount thông thường, có thể khai báo trực tiếp ở service; không cần tạo volume top-level nếu không cần đặt tên hoặc chia sẻ cấu hình.

### 4.2. External volume

Nếu volume đã được tạo và quản lý bên ngoài Compose project:

```yaml
volumes:
  database-data:
    external: true
    name: production-database-data
```

Compose sử dụng volume có tên thật là `production-database-data` và không tạo hoặc xóa volume đó theo vòng đời project. Volume phải tồn tại trước khi chạy Compose:

```bash
docker volume create production-database-data
```

External volume phù hợp khi dữ liệu được quản lý độc lập với project, nhưng cần tránh để nhiều ứng dụng ghi đồng thời vào cùng một volume nếu ứng dụng hoặc filesystem không hỗ trợ cách chia sẻ đó.

### 4.3. Phân biệt named volume và bind mount trong service

Named volume tham chiếu một tên được khai báo trong top-level `volumes`:

```yaml
services:
  db:
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Bind mount tham chiếu đường dẫn trên host:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Named volume phù hợp với dữ liệu ứng dụng cần tồn tại qua vòng đời container và được Docker quản lý. Bind mount phù hợp khi cần chia sẻ trực tiếp một đường dẫn host, chẳng hạn source code hoặc file cấu hình.

### 4.4. Long syntax và short syntax

Short syntax gọn:

```yaml
volumes:
  - db-data:/var/lib/postgresql/data
```

Long syntax tường minh hơn:

```yaml
volumes:
  - type: volume
    source: db-data
    target: /var/lib/postgresql/data
    read_only: false
```

Long syntax hữu ích khi cần đặt thêm thuộc tính như `read_only`, `volume` options hoặc bind options. Với bind mount, có thể đặt `create_host_path: false` trong Compose implementations hỗ trợ để yêu cầu source path tồn tại thay vì tự tạo thư mục host khi bị gõ sai.

## 5. Ví dụ hoàn chỉnh: API và PostgreSQL

Ví dụ dưới đây thể hiện cách ba khối phối hợp với nhau. API kết nối với PostgreSQL qua network `backend`; cổng API được publish ra host; database dùng named volume để lưu dữ liệu.

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"
    environment:
      APP_ENV: development
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
      DB_USER: orders
      DB_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD before starting}
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD before starting}
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      backend:
        aliases:
          - orders-database
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    restart: unless-stopped

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge

volumes:
  db-data:
```

Phân tích cấu trúc:

- `services.api` định nghĩa API và publish cổng `8080` của container ra cổng `8080` trên host.
- `services.db` định nghĩa PostgreSQL, nhận cấu hình database và mount dữ liệu vào `/var/lib/postgresql/data`.
- `services.api.networks` nối API vào cả frontend và backend.
- `services.db.networks` chỉ nối database vào backend, do đó database không trực tiếp tham gia frontend network.
- `services.db.networks.backend.aliases` bổ sung tên `orders-database` cho endpoint database trên backend.
- `services.api.depends_on` yêu cầu database healthy trước khi API được khởi động trong thao tác `up`.
- `volumes.db-data` khai báo named volume được dùng bởi database.
- `networks.frontend` và `networks.backend` khai báo hai vùng giao tiếp riêng.

Trong ví dụ, `DB_PASSWORD` được yêu cầu từ môi trường hoặc file `.env` dùng cho Compose interpolation. Không commit giá trị thật vào repository. Với môi trường production, nên dùng secret mechanism của nền tảng thay vì truyền password trực tiếp dưới dạng environment variable.

```mermaid
flowchart LR
    HOST[Client trên host]
    API[Service api]
    DB[Service db]
    FE[(frontend network)]
    BE[(backend network)]
    VOL[(db-data volume)]
    HOST -->|8080:8080| API
    API --- FE
    API --- BE
    DB --- BE
    DB --- VOL
```

## 6. Compose project và tên tài nguyên thực tế

Compose nhóm tài nguyên theo project. Mặc định, project name thường được suy ra từ tên thư mục project; có thể ghi đè bằng `-p`, biến `COMPOSE_PROJECT_NAME` hoặc thuộc tính `name` ở cấp cao nhất theo Compose Specification.

Ví dụ:

```bash
docker compose -p orders-dev up -d
```

Compose thường tạo tên tài nguyên có tiền tố project, ví dụ:

```text
orders-dev-api-1
orders-dev-db-1
orders-dev_backend
orders-dev_db-data
```

Tên cụ thể có thể khác theo cấu hình `container_name`, `name` hoặc phiên bản Compose. Không nên phụ thuộc vào tên container được Compose sinh tự động trong ứng dụng; hãy dùng service name qua DNS nội bộ.

### 6.1. Tách project giữa các môi trường

Có thể dùng cùng Compose file nhưng project name khác nhau:

```bash
docker compose -p orders-dev --env-file config/dev.env up -d
docker compose -p orders-staging --env-file config/staging.env up -d
```

Project name khác nhau giúp tài nguyên Compose được tách biệt. Tuy nhiên, nếu cấu hình cùng trỏ đến external network hoặc external volume, các project vẫn có thể chia sẻ tài nguyên đó. Cần kiểm tra rõ tên external resource và quyền truy cập.

## 7. Vòng đời networks và volumes

Khi chạy `docker compose up -d`, Compose đọc cấu hình, tạo network/volume cần thiết, pull hoặc build image, rồi tạo và khởi động container theo dependency.

Một số lệnh thường dùng:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs -f
docker compose exec api sh
docker compose down
```

`docker compose config` hợp nhất và kiểm tra cấu hình Compose sau nội suy biến. Output có thể chứa giá trị nhạy cảm nếu chúng được đưa vào environment; cần kiểm soát khi lưu hoặc chia sẻ output.

`docker compose down` dừng và xóa container cùng network do Compose tạo cho project. Named volume thường được giữ lại để dữ liệu có thể dùng khi triển khai lại. Nếu thêm `-v`:

```bash
docker compose down -v
```

Compose xóa named volumes được khai báo trong project và có thể làm mất dữ liệu database. Không dùng `-v` trong môi trường có dữ liệu cần giữ nếu chưa xác nhận backup và mục đích xóa.

External network và external volume không thuộc vòng đời tạo/xóa thông thường của project. Compose sử dụng chúng nhưng không quản lý việc xóa như tài nguyên nội bộ.

## 8. Các lỗi cấu trúc YAML thường gặp

Compose file là YAML nên thụt lề và kiểu dữ liệu rất quan trọng. Một số lỗi phổ biến:

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| `services` bị đặt bên dưới `networks` | Sai indentation, biến khóa cấp cao nhất thành khóa con | Đưa `services`, `networks`, `volumes` về cùng cấp |
| Service tham chiếu volume không tồn tại | Sai tên hoặc thiếu khai báo top-level `volumes` | Khai báo đúng tên ở cấp cao nhất |
| Service không kết nối được database | Hai service không có network chung hoặc sai hostname | Kiểm tra service-level `networks` và dùng service name/alias |
| Port mapping sai | Nhầm thứ tự host/container hoặc thiếu dấu nháy | Dùng dạng chuỗi `"HOST:CONTAINER"` và xác nhận cổng ứng dụng lắng nghe |
| Volume dữ liệu bị xóa | Dùng `docker compose down -v` hoặc xóa volume | Kiểm tra vòng đời volume và backup trước thao tác xóa |
| External network/volume không tìm thấy | Tài nguyên chưa được tạo hoặc sai `name` | Tạo trước và kiểm tra đúng tên tài nguyên |
| Database chưa sẵn sàng khi API khởi động | `depends_on` dạng ngắn chỉ kiểm soát thứ tự | Dùng healthcheck và `condition: service_healthy`, đồng thời triển khai retry trong API |
| Cấu hình environment sai kiểu | YAML tự chuyển kiểu số/boolean hoặc nội suy thiếu | Đặt dấu nháy cho giá trị cần là chuỗi và dùng required interpolation khi phù hợp |

## 9. Kiểm tra Compose file trước khi triển khai

Trước khi tạo container, dùng:

```bash
docker compose config
```

Lệnh này giúp phát hiện YAML không hợp lệ, biến nội suy thiếu và cấu trúc Compose không phù hợp. Cần lưu ý output đã nội suy có thể chứa giá trị nhạy cảm; không gửi nguyên output vào nơi không được phép.

Liệt kê service được nhận diện:

```bash
docker compose config --services
```

Liệt kê volume:

```bash
docker compose config --volumes
```

Sau khi triển khai:

```bash
docker compose ps
docker compose logs --tail=100 api
docker network ls
docker volume ls
```

Kiểm tra network hoặc volume cụ thể:

```bash
docker network inspect orders-dev_backend
docker volume inspect orders-dev_db-data
```

Tên thực tế phụ thuộc project name. Có thể lấy tên từ `docker compose ps`, `docker network ls` và `docker volume ls` thay vì đoán.

## 10. Nguyên tắc tổ chức Compose file dễ bảo trì

- Mỗi service đại diện một thành phần có vòng đời triển khai riêng, chẳng hạn API, worker, database hoặc cache.
- Dùng image tag hoặc digest rõ ràng; production nên pin artifact đã được kiểm thử.
- Chia network theo phạm vi giao tiếp cần thiết, tránh nối mọi service vào một network nếu không cần.
- Chỉ publish port cho thành phần cần truy cập từ host hoặc bên ngoài; giao tiếp nội bộ dùng network chung.
- Dùng named volume cho dữ liệu cần tồn tại qua việc recreate container.
- Dùng bind mount cho source hoặc file cấu hình host cần chia sẻ trực tiếp, cân nhắc read-only.
- Dùng external resource khi vòng đời tài nguyên được quản lý bên ngoài Compose project.
- Khai báo healthcheck cho service có thể kiểm tra trạng thái sẵn sàng; không xem thứ tự khởi động là readiness.
- Tránh `container_name` trừ khi có yêu cầu cụ thể; service name phù hợp hơn cho DNS và khả năng scale.
- Tách cấu hình theo môi trường và không commit secret.
- Dùng `docker compose config` để kiểm tra cấu hình trước khi chạy.
- Hiểu rõ `down`, `down -v` và lệnh prune trước khi thao tác với dữ liệu.

## 11. Kết luận

Compose file mô tả ứng dụng nhiều container bằng các khối top-level. `services` xác định image/build và cách chạy từng thành phần; `networks` xác định các vùng giao tiếp và service tham gia vào từng vùng; `volumes` xác định dữ liệu được quản lý độc lập với container. Service tham chiếu network và volume bằng tên, nhờ đó cấu trúc triển khai có thể đọc, kiểm tra và tái sử dụng.

Khi tổ chức đúng ba khối này, API có thể giao tiếp với database qua network riêng, database lưu dữ liệu trong named volume và chỉ các cổng cần thiết được publish ra host. Hiểu project scope, external resources, healthcheck và vòng đời `down`/`down -v` giúp vận hành Compose có kiểm soát và tránh mất dữ liệu khi triển khai lại.
