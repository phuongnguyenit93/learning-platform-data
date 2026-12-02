# Vai trò của Compose và giới hạn điều phối trên một môi trường engine

Một ứng dụng thường gồm nhiều thành phần cần chạy cùng nhau: API, giao diện web, database, cache, message broker và worker nền. Nếu tạo từng container bằng nhiều lệnh `docker run`, người vận hành phải tự ghi nhớ image, network, volume, biến môi trường, thứ tự khởi động và cách kết nối giữa chúng. Docker Compose gom mô tả các thành phần đó vào một tệp khai báo để có thể tạo, cập nhật, quan sát và dừng cả ứng dụng bằng một nhóm lệnh thống nhất.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học thực hành xây dựng và chạy image, quản lý mạng, lưu trữ, cấu hình và vòng đời triển khai. Compose kết nối các kiến thức đó thành một ứng dụng nhiều container. Bài học này giải thích Compose quản lý những gì, cách vận hành một project và giới hạn của nó khi làm việc với một Docker Engine.

## 1. Docker Compose là gì?

Docker Compose là công cụ mô tả và quản lý một ứng dụng gồm nhiều container bằng cấu hình khai báo. Tệp Compose thường có tên `compose.yaml` hoặc `docker-compose.yml`. Tệp mô tả các service, image hoặc build context, network, volume, cấu hình runtime và các phụ thuộc cần thiết.

Với Compose, người vận hành mô tả trạng thái mong muốn rồi dùng CLI để yêu cầu Docker Engine tạo hoặc điều chỉnh tài nguyên tương ứng:

~~~mermaid
flowchart TD
    A[compose.yaml] --> B[Docker Compose CLI]
    B --> C[Docker Engine hiện tại]
    C --> D[Container của các service]
    C --> E[Network]
    C --> F[Volume]
    D --> G[Ứng dụng nhiều thành phần]
    E --> G
    F --> G
~~~

Compose giúp:

- Khai báo nhiều service trong một cấu hình có thể lưu cùng source code.
- Tạo network để các service giao tiếp bằng tên service.
- Khai báo named volume và mount dữ liệu.
- Truyền cấu hình qua environment, file cấu hình và secret.
- Xây dựng image từ Dockerfile hoặc chạy image đã có.
- Khởi động, dừng, cập nhật và xem log của cả project.
- Chuẩn hóa môi trường phát triển, kiểm thử và một số triển khai đơn host.

Compose không thay thế Docker Engine. Compose CLI đọc cấu hình rồi gọi API của Engine đang được chọn trong Docker context. Container, network và volume vẫn được tạo và thực thi bởi Engine.

## 2. Các khái niệm chính trong Compose

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Project | Nhóm tài nguyên thuộc cùng một ứng dụng Compose | `payments-dev` |
| Service | Mẫu cấu hình cho một loại workload/container | `api`, `worker`, `db` |
| Container | Instance thực tế được tạo từ service | `payments-dev-api-1` |
| Image | Artifact dùng để tạo container | `example/payments-api:1.0` |
| Network | Kết nối giữa các service | `backend`, `frontend` |
| Volume | Lưu trữ dữ liệu ngoài writable layer | `db-data` |
| Config | File cấu hình không nhạy cảm được cung cấp cho service | `app-config` |
| Secret | Dữ liệu nhạy cảm được cung cấp cho service theo cơ chế hỗ trợ | `db-password` |
| Profile | Nhóm service chỉ chạy khi được kích hoạt | `debug`, `test` |

Một service mô tả cách chạy một loại workload. Service có thể tạo một hoặc nhiều container instance. Project là phạm vi nhóm tài nguyên của một lần triển khai Compose; Compose thường gắn project name vào tên container, network và volume do project quản lý để giảm xung đột giữa các project.

## 3. Tệp Compose tối thiểu

Ví dụ ứng dụng gồm API và PostgreSQL:

~~~yaml
services:
  api:
    build:
      context: .
    environment:
      APP_ENV: development
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: payments
      DB_USER: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    ports:
      - "8080:8080"
    depends_on:
      db:
        condition: service_healthy
    secrets:
      - db_password
    restart: unless-stopped

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: payments
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db-data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d payments"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    restart: unless-stopped

volumes:
  db-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là cấu hình minh họa cho môi trường phát triển. Ứng dụng API phải hỗ trợ đọc password từ file `DB_PASSWORD_FILE`; PostgreSQL image cần nhận đúng biến `POSTGRES_PASSWORD_FILE`. File secret phải được tạo trước khi chạy Compose và được bảo vệ khỏi commit hoặc truy cập trái phép.

Trong ví dụ, service API kết nối database qua hostname `db`, là tên service trên network Compose. Không cần hardcode địa chỉ IP container vì IP có thể thay đổi khi service được tạo lại.

Compose Specification hiện đại không cần trường `version:` ở đầu file. Các tệp cũ có thể còn trường này; với Compose plugin hiện đại, trường `version` đã lỗi thời và chỉ còn mang tính thông tin.

## 4. Service và container instance

Service là khai báo mong muốn, còn container là instance thực tế. Ví dụ:

~~~bash
docker compose up -d
docker compose ps
~~~

Lệnh đầu tạo hoặc cập nhật các container cần thiết theo cấu hình. Lệnh thứ hai liệt kê container thuộc project và trạng thái của chúng.

Một service có thể chạy nhiều instance:

~~~bash
docker compose up -d --scale worker=3
~~~

Lệnh này yêu cầu Compose chạy ba container cho service `worker`. Không nên đặt `container_name` cố định cho service cần scale vì nhiều instance không thể cùng dùng một tên container.

Service name thường được dùng làm DNS name trên network chung. Container mới có thể nhận IP khác, vì vậy ứng dụng nên kết nối bằng tên service thay vì lưu IP cố định. Với nhiều instance, DNS có thể trả nhiều địa chỉ; cách client chọn địa chỉ và cân bằng request phụ thuộc resolver, thư viện và kiến trúc ứng dụng.

## 5. Project name và cách cô lập nhiều môi trường

Compose dùng project name để nhóm tài nguyên. Có thể đặt tên project qua:

- Tùy chọn CLI `-p`.
- Biến môi trường `COMPOSE_PROJECT_NAME`.
- Trường `name:` trong tệp Compose theo Compose Specification.
- Tên thư mục project trong một số cách chạy mặc định.

Ví dụ chạy cùng một cấu hình thành hai project:

~~~bash
docker compose -p payments-dev up -d
docker compose -p payments-test up -d
~~~

Hai project thường có container, network và volume riêng do Compose tạo. Đây là cách thuận tiện để chạy nhiều bản môi trường trên cùng Engine, nhưng chúng vẫn dùng chung CPU, RAM, disk, kernel và năng lực của Docker host.

Nếu khai báo volume hoặc network là external với tên cố định, các project có thể cùng tham chiếu tài nguyên bên ngoài project. Khi làm vậy, cần chủ động quản lý quyền truy cập, dữ liệu, vòng đời và xung đột giữa các ứng dụng.

## 6. Vòng đời cơ bản của một Compose project

Các lệnh thường dùng:

| Lệnh | Chức năng |
|---|---|
| `docker compose config` | Hợp nhất và kiểm tra cấu hình Compose sau interpolation |
| `docker compose build` | Build image cho service có cấu hình build |
| `docker compose pull` | Pull image được khai báo |
| `docker compose up -d` | Tạo/cập nhật và chạy service ở chế độ nền |
| `docker compose ps` | Xem trạng thái container thuộc project |
| `docker compose logs -f` | Theo dõi log các service |
| `docker compose exec api sh` | Mở lệnh trong container đang chạy |
| `docker compose restart` | Restart container hiện có |
| `docker compose stop` | Dừng container nhưng giữ tài nguyên |
| `docker compose start` | Khởi động lại container đã dừng |
| `docker compose down` | Dừng và xóa container cùng network do project tạo |

Một quy trình phát triển thường gặp:

~~~bash
docker compose config
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f
~~~

Khi thay đổi Dockerfile hoặc source code, build lại image và chạy `up` để áp dụng:

~~~bash
docker compose up -d --build
~~~

Compose so sánh cấu hình và image để xác định container nào cần tạo lại. Nếu cần buộc tạo lại container theo cấu hình hiện tại:

~~~bash
docker compose up -d --force-recreate
~~~

Không dùng `docker compose down -v` một cách tùy tiện. Tùy chọn `-v` xóa named volume được khai báo trong project và anonymous volume gắn với container; dữ liệu có thể mất. Trước khi xóa volume, cần xác nhận dữ liệu đã được backup hoặc không còn cần thiết.

## 7. Network và service discovery

Compose thường tạo một default network cho project nếu không khai báo network riêng. Các service kết nối vào network này có thể phân giải nhau bằng service name:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  backend:
    driver: bridge
~~~

Trong container API, hostname database là `db`. Compose DNS ánh xạ service name tới endpoint phù hợp trên network. Không nên cấu hình ứng dụng phụ thuộc IP container cố định.

Có thể tách network frontend và backend để giới hạn service nào nhìn thấy service nào:

~~~yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "8080:80"
    networks:
      - frontend

  api:
    image: example/api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true
~~~

Trong ví dụ, database không tham gia network frontend. Thuộc tính `internal: true` tạo network cô lập theo hành vi của Docker; cần xác minh đường truy cập thực tế và không xem đây là thay thế cho firewall hoặc kiểm soát truy cập ở cấp ứng dụng.

## 8. Volume và dữ liệu có vòng đời độc lập

Database cần lưu dữ liệu ngoài writable layer của container:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Named volume tồn tại độc lập với vòng đời container. Khi Compose recreate service database, dữ liệu vẫn còn nếu volume không bị xóa. Điều này cho phép cập nhật image hoặc cấu hình mà không xóa dữ liệu database.

Bind mount phù hợp khi cần ánh xạ thư mục/file cụ thể từ host, ví dụ source code trong môi trường phát triển. Named volume thường phù hợp với dữ liệu do container quản lý. Việc chọn loại mount cần xét backup, quyền UID/GID, hiệu năng và khả năng di chuyển.

Compose không tự biến local volume thành storage chia sẻ đa host. Nếu project được chạy trên một Engine khác, named volume local cùng tên có thể là một vùng dữ liệu hoàn toàn khác.

## 9. Cấu hình môi trường và interpolation

Compose hỗ trợ biến môi trường để tái sử dụng cùng cấu hình:

~~~yaml
services:
  api:
    image: "${API_IMAGE:-example/api:latest}"
    environment:
      APP_ENV: "${APP_ENV:-development}"
      HTTP_PORT: "8080"
    ports:
      - "${HOST_PORT:-8080}:8080"
~~~

File `.env` ở project directory hoặc file truyền bằng `--env-file` có thể cung cấp giá trị cho quá trình interpolation. Kiểm tra cấu hình đã resolve:

~~~bash
docker compose --env-file config/staging.env config
~~~

Cần phân biệt:

- Interpolation thay thế biểu thức như `${HOST_PORT}` trong Compose file.
- `environment:` truyền biến vào môi trường của container.
- `env_file:` ở service đọc file và đưa các biến trong file vào container.
- `--env-file` của lệnh Compose cung cấp biến cho interpolation; nó không tự động có cùng phạm vi với `env_file:` của service.

Giá trị environment có thể được xem qua metadata container bởi người có quyền Docker. Không dùng cơ chế interpolation hoặc environment để nhúng secret nhạy cảm vào image. Dùng secret mechanism phù hợp và giới hạn quyền đọc.

## 10. Secrets và configs

Compose Specification cho phép khai báo configs và secrets rồi gắn chúng vào service. Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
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
~~~

Ứng dụng có thể đọc secret dưới dạng file và config ở đường dẫn đã khai báo. Với Docker Compose chạy trên một Engine, file-backed secrets/configs không có cùng mô hình lưu trữ, mã hóa và phân phối như Docker Swarm secrets/configs. Cách triển khai cụ thể còn phụ thuộc hệ điều hành và implementation Compose.

Không commit file secret thật vào repository. Trong môi trường production, nên lấy secret từ hệ thống quản lý secret có kiểm soát, giới hạn quyền và có rotation. Compose không thay thế một secret manager tập trung.

## 11. Thứ tự khởi động và health check

Compose có thể mô tả quan hệ phụ thuộc giữa service bằng `depends_on`. Cấu hình dạng ngắn đảm bảo thứ tự tạo/khởi động theo dependency, nhưng không mặc nhiên đợi dịch vụ phụ thuộc sẵn sàng xử lý request.

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

Database container có thể đã chạy nhưng PostgreSQL chưa sẵn sàng nhận kết nối. Để đợi health check, khai báo healthcheck cho database và điều kiện `service_healthy`:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d payments"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

Các điều kiện dependency có thể gồm:

- `service_started`: service phụ thuộc đã được khởi động.
- `service_healthy`: health check của service phụ thuộc báo healthy.
- `service_completed_successfully`: service phụ thuộc đã chạy xong thành công, phù hợp với job khởi tạo/migration trong một số quy trình.

`depends_on` chủ yếu điều phối thứ tự khởi động. Nó không bảo đảm dependency luôn khỏe trong toàn bộ vòng đời ứng dụng, cũng không thay thế retry, timeout, circuit breaker hoặc xử lý mất kết nối trong code. Nếu database trở nên unhealthy sau khi API đã chạy, Compose không tự động restart API chỉ vì trạng thái health của database thay đổi.

Health check báo trạng thái để quan sát và điều phối một số bước khởi động. Docker restart policy thường phản ứng với tiến trình container thoát theo điều kiện đã cấu hình; trạng thái `unhealthy` tự nó không đồng nghĩa Engine sẽ tự restart container.

## 12. Restart policy và tự phục hồi trên một Engine

Compose có thể khai báo restart policy:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Các giá trị thường gặp:

| Policy | Hành vi |
|---|---|
| `no` | Không tự động restart; đây là mặc định |
| `always` | Restart container khi tiến trình thoát; Engine áp dụng chính sách khi daemon khởi động lại |
| `on-failure` | Restart khi container thoát với exit code khác 0, có thể giới hạn số lần |
| `unless-stopped` | Restart trừ khi container đã được người vận hành chủ động dừng |

Restart policy giúp xử lý một số tình huống tiến trình thoát trên cùng Engine. Nó không phải bộ lập lịch phân tán: nếu host mất điện, disk hỏng hoặc Docker Engine không thể chạy, Compose không chuyển container sang host khác.

Restart policy cũng không sửa lỗi cấu hình, dependency hoặc dữ liệu. Một container lỗi lặp lại có thể tiếp tục restart; cần quan sát log, exit code, health và nguyên nhân gốc.

## 13. Scale service trên một Engine

Có thể tăng số container instance của một service:

~~~bash
docker compose up -d --scale api=3
~~~

Compose yêu cầu Engine tạo ba container cho service `api`. Tất cả instance vẫn nằm trên cùng Docker Engine và chia sẻ tài nguyên host. Compose không tự chia chúng sang nhiều máy.

Khi scale, cần chú ý:

- Không đặt `container_name` cố định cho service cần nhiều instance.
- Không gán cùng một host port cố định cho mọi replica.
- Service phải stateless hoặc có cơ chế chia sẻ trạng thái an toàn.
- Database connection pool, CPU, memory và file descriptor phải phù hợp tổng số replica.
- Worker cần cơ chế claim/locking/queue để tránh xử lý trùng công việc.
- Cần reverse proxy hoặc load balancer nếu muốn phân phối traffic ingress một cách rõ ràng.

Compose service discovery cung cấp tên service trên network; nó không tương đương một ingress controller hoặc một load balancer đa node. Việc phân phối request tới nhiều endpoint phụ thuộc DNS behavior và proxy mà bạn triển khai.

## 14. Profiles cho service tùy chọn

Profiles cho phép chỉ khởi động một số service khi cần:

~~~yaml
services:
  api:
    image: example/api:1.0

  db:
    image: postgres:16

  adminer:
    image: adminer
    profiles:
      - debug

  test-runner:
    image: example/test-runner:1.0
    profiles:
      - test
~~~

Chạy ứng dụng bình thường:

~~~bash
docker compose up -d
~~~

Kích hoạt thêm công cụ debug:

~~~bash
docker compose --profile debug up -d
~~~

Profiles hữu ích để tránh chạy công cụ chỉ dùng khi debug hoặc test trong mọi lần khởi động. Profile không phải cơ chế phân quyền hay ranh giới bảo mật; vẫn cần kiểm soát port, network, secret và quyền truy cập của service tùy chọn.

## 15. Giới hạn điều phối trên một Docker Engine

Compose phù hợp để mô tả và vận hành ứng dụng nhiều container trên một môi trường Engine. Khi vượt quá phạm vi một Engine/host, cần hiểu rõ các giới hạn:

| Nhu cầu | Compose trên một Engine | Năng lực cần ở hệ thống đa node |
|---|---|---|
| Tạo nhiều container | Có | Scheduler phân phối workload |
| Scale replica | Có thể tăng instance trên Engine hiện tại | Placement và capacity-aware scheduling trên nhiều node |
| Restart container thoát | Có thể dùng restart policy của Engine | Tự phục hồi và tái lập workload trên node khác |
| Host hỏng hoặc mất kết nối | Không tự chuyển workload sang host khác | Cluster control plane và node failover |
| Rolling update | Có thể recreate service/container theo quy trình trên host | Orchestrator quản lý rollout, availability và rollback theo cluster |
| Service discovery | DNS/network trong phạm vi network của Engine | Service discovery xuyên node và endpoint lifecycle |
| Load balancing ingress | Cần tự triển khai proxy/load balancer phù hợp | Ingress/load balancer tích hợp hoặc controller |
| Storage đa host | Không tự cung cấp bằng local volume | Shared/distributed storage và chính sách attach |
| Placement theo vùng/nhãn node | Không có scheduler cluster để chọn node | Placement constraints, affinity và topology |
| Resource isolation | Có thể cấu hình giới hạn container trên host | Quản lý quota và capacity toàn cluster |

Compose không có control plane cluster để theo dõi nhiều node, chọn host đặt container, di chuyển workload khi node hỏng hoặc bảo đảm replica phân tán qua các vùng lỗi. Nếu Docker context trỏ đến một Docker Engine từ xa, Compose vẫn điều khiển Engine đó; việc Engine ở xa không biến Compose thành scheduler đa node.

Một file Compose có thể được dùng làm đầu vào cho công cụ hoặc nền tảng khác, nhưng khả năng và ý nghĩa của các thuộc tính có thể thay đổi theo implementation. Không giả định một cấu hình Compose chạy local sẽ tự có cùng hành vi khi chuyển sang Swarm, Kubernetes hoặc nền tảng triển khai khác.

## 16. Trường deploy và khác biệt giữa implementation

Compose Specification có trường `deploy` để mô tả một số thuộc tính triển khai như replicas, resource limits, placement và update policy. Mức hỗ trợ các thuộc tính này phụ thuộc implementation và môi trường chạy.

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 512M
        reservations:
          memory: 128M
~~~

Trước khi dựa vào `deploy`, hãy kiểm tra phiên bản Compose và tài liệu implementation đang sử dụng. Một số thuộc tính có ý nghĩa rõ trong Swarm hoặc nền tảng điều phối nhưng không được hỗ trợ giống nhau khi chạy Compose local. Với local Docker Compose, dùng các thuộc tính service được hỗ trợ như `cpus`, `mem_limit` hoặc cấu hình tương ứng theo phiên bản khi cần giới hạn tài nguyên trên host; xác minh cấu hình đã resolve bằng `docker compose config` và inspect container thực tế.

Không nên coi việc khai báo `deploy.replicas` hoặc `deploy.placement` trong YAML là bằng chứng rằng Compose local sẽ lập lịch workload trên nhiều host. Compose không có cluster scheduler để thực hiện placement đa node.

## 17. Compose và Docker Swarm/Kubernetes

| Tiêu chí | Docker Compose | Docker Swarm | Kubernetes |
|---|---|---|---|
| Phạm vi điều khiển | Một Docker Engine cho mỗi lần triển khai | Cluster các Docker Engine | Cluster node |
| Mục tiêu chính | Ứng dụng nhiều container, local/dev/test và đơn host | Orchestration container trên cluster Docker | Orchestration workload và hệ sinh thái mở rộng |
| Scheduling đa node | Không | Có | Có |
| Desired state cluster | Không | Có | Có |
| Service discovery | Network/DNS trong Engine | Overlay network và service discovery của Swarm | Service và DNS cluster |
| Rolling update | Tùy quy trình/implementation trên một host | Có cơ chế service update | Có Deployment/rollout |
| Storage đa node | Phụ thuộc volume backend bên ngoài | Phụ thuộc volume driver/plugin | Phụ thuộc StorageClass/CSI |
| Độ phức tạp vận hành | Thấp hơn cho một host | Cần quản lý cluster | Hệ sinh thái và mô hình vận hành rộng hơn |

Chọn công cụ theo yêu cầu:

- Dùng Compose khi cần mô tả một ứng dụng nhiều container trên máy phát triển, CI runner hoặc host đơn.
- Cân nhắc Swarm nếu cần orchestration cluster với mô hình Docker service và overlay network.
- Cân nhắc Kubernetes khi cần hệ sinh thái orchestration rộng, API declarative, scheduler, controller và tích hợp platform.

Không phải ứng dụng nào cũng cần cluster. Một deployment đơn host có thể phù hợp nếu giới hạn downtime, capacity, backup và failure domain đã được chấp nhận. Khi yêu cầu high availability vượt quá một host, cần kiến trúc và nền tảng có khả năng phân phối workload qua nhiều node.

## 18. Quan sát và xử lý sự cố Compose

Một số lệnh hữu ích:

~~~bash
docker compose ps
docker compose logs --tail=100 api
docker compose logs -f db
docker compose top
docker compose config
docker compose events
~~~

Để xem container và tài nguyên thực tế:

~~~bash
docker compose ps -q
docker stats
docker inspect <container-id>
~~~

Khi service không hoạt động, kiểm tra theo thứ tự:

1. Cấu hình có hợp lệ sau interpolation không?
2. Image pull/build có thành công không?
3. Container có thoát ngay không; exit code và log là gì?
4. Network và DNS service name có đúng không?
5. Volume có mount đúng đường dẫn và quyền UID/GID không?
6. Dependency đã healthy chưa; ứng dụng có retry khi dependency chưa sẵn sàng không?
7. Resource host có đủ CPU, RAM, disk và inode không?
8. Port host có bị chiếm hoặc firewall chặn không?

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| API không kết nối được database | Sai service hostname, network hoặc credential | Kiểm tra Compose network, config và log |
| API start trước khi DB sẵn sàng | Chỉ dùng dependency started, thiếu health condition hoặc retry | Thêm healthcheck và xử lý retry trong ứng dụng |
| `docker compose up` tạo container mới ngoài dự kiến | Image/config/environment đã thay đổi | So sánh `docker compose config`, image và container inspect |
| Scale service thất bại | `container_name` cố định hoặc host port xung đột | Bỏ tên cố định, thiết kế ingress/proxy |
| Dữ liệu mất sau khi down | Dùng `down -v` hoặc dữ liệu nằm trong writable layer | Kiểm tra volume và quy trình backup |
| Container unhealthy nhưng vẫn chạy | Health check chỉ báo trạng thái, không tự restart container | Xem health log và xử lý ứng dụng/dependency |
| Compose không chuyển workload sang host khác | Compose điều khiển một Engine | Dùng nền tảng orchestration đa node nếu yêu cầu |

## 19. Thực hành: dựng và vận hành một project

Tạo thư mục:

~~~text
compose-lab/
├── compose.yaml
└── secrets/
    └── db_password.txt
~~~

Tạo file secret thử nghiệm không dùng trong môi trường thật, sau đó lưu `compose.yaml` theo ví dụ ở mục 3. Đảm bảo ứng dụng API có thể đọc `DB_PASSWORD_FILE` và database image hỗ trợ biến `POSTGRES_PASSWORD_FILE`.

Kiểm tra cấu hình:

~~~bash
docker compose config
~~~

Build và chạy:

~~~bash
docker compose up -d --build
~~~

Quan sát:

~~~bash
docker compose ps
docker compose logs -f
~~~

Kiểm tra DNS từ API tới database bằng công cụ có sẵn trong image hoặc container chẩn đoán cùng network. Xác nhận API kết nối database và dữ liệu vẫn còn sau khi recreate container database trong lab.

Thử scale một service worker không publish host port:

~~~bash
docker compose up -d --scale worker=2
~~~

Quan sát số container và xác nhận chúng vẫn chạy trên cùng Docker Engine. Sau đó dừng project:

~~~bash
docker compose down
~~~

Volume named `db-data` vẫn được giữ lại nếu không dùng `-v`. Xác nhận bằng:

~~~bash
docker volume ls
~~~

## 20. Nguyên tắc sử dụng Compose hiệu quả

- Giữ cấu hình service khai báo trong `compose.yaml` và quản lý cùng source code.
- Dùng project name riêng cho từng môi trường chạy trên cùng Engine.
- Dùng service name cho kết nối nội bộ, không hardcode IP container.
- Tách network theo ranh giới giao tiếp cần thiết.
- Lưu dữ liệu bền vững trong named volume hoặc backend storage phù hợp.
- Truyền cấu hình runtime qua environment/config; quản lý secret ngoài image.
- Dùng healthcheck và retry ở ứng dụng; không dựa riêng vào thứ tự start.
- Không scale service có host port cố định nếu chưa thiết kế ingress.
- Theo dõi tài nguyên tổng thể vì mọi container dùng chung host.
- Kiểm tra implementation trước khi dựa vào trường `deploy`.
- Dùng Swarm/Kubernetes hoặc nền tảng phù hợp khi cần scheduling và phục hồi đa node.

## 21. Ghi nhớ

- Docker Compose mô tả và quản lý ứng dụng nhiều container bằng cấu hình khai báo.
- Service là mẫu workload; container là instance; project nhóm tài nguyên của một lần triển khai.
- Compose CLI điều khiển Docker Engine đang được chọn, còn Engine thực thi container, network và volume.
- Compose hỗ trợ build, pull, up, down, logs, exec, profiles, scale và cấu hình runtime.
- Network mặc định và DNS service name giúp các service giao tiếp mà không phụ thuộc IP container.
- Named volume giữ dữ liệu qua vòng đời container; `down -v` có thể xóa dữ liệu.
- `depends_on` hỗ trợ thứ tự và điều kiện khởi động; healthcheck không thay thế retry hoặc tự động restart khi dependency unhealthy.
- Scale tạo thêm instance trên Engine hiện tại; cần thiết kế port, proxy, trạng thái và tài nguyên.
- Compose không có cluster scheduler, placement đa node hoặc failover workload khi host hỏng.
- Trường `deploy` có mức hỗ trợ tùy implementation; phải xác minh trên môi trường thực tế.
- Chọn Compose cho workload đơn host; chọn nền tảng orchestration đa node khi cần HA và scheduling xuyên host.

Compose làm cho ứng dụng nhiều container dễ mô tả, lặp lại và vận hành trên một Docker Engine. Khi hiểu rõ phạm vi một host và các trách nhiệm còn thuộc về ứng dụng hoặc nền tảng khác, nhóm vận hành có thể dùng Compose đúng mục đích và nhận ra thời điểm cần chuyển sang orchestration đa node.
