# Triển khai stack và giới hạn tương thích với tệp Compose

Một ứng dụng đang chạy tốt bằng `docker compose up -d` trên laptop **không đồng nghĩa** có thể đưa nguyên tệp `compose.yaml` cho `docker stack deploy` rồi mong Docker Swarm tạo đúng mọi thứ. Có những khóa YAML được Compose CLI hỗ trợ nhưng **Swarm stack không triển khai**, có những khái niệm phải đổi hẳn cách vận hành, và có những giá trị mang ý nghĩa khác khi dịch từ containers cục bộ sang **services/tasks phân tán**.

Ví dụ quen thuộc: một dự án định nghĩa `build: .`, `depends_on: db: condition: service_healthy`, `container_name: my-app` và `ports: ["127.0.0.1:8080:80"]`. Khi chạy bằng Compose, người học kỳ vọng ứng dụng được build, chờ database healthy, dùng tên container cố định và chỉ mở cổng ở loopback. Khi chuyển sang Swarm, từng kỳ vọng đó phải **được kiểm chứng lại**: `docker stack deploy` không thực hiện build, Swarm không điều phối startup theo `depends_on` như Compose, tên task do orchestrator quản lý và **published service port qua routing mesh** có thể nghe trên mọi node thay vì chỉ localhost.

Trong chương **Docker Swarm** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này hướng dẫn cách **chuẩn bị, triển khai, cập nhật, quan sát và gỡ stack**, đồng thời phân tích ranh giới tương thích với tệp Compose. Bài kết nối kiến trúc Docker Engine, image/registry, overlay networking, volumes, tài nguyên, secrets/configs, healthchecks và troubleshooting để người học không nhầm “file YAML được parse” với “dịch vụ đã hội tụ đúng trên cluster”.

**Nguyên tắc cốt lõi:** `docker compose` và `docker stack` là **hai luồng triển khai khác nhau**. Cùng có tệp dạng Compose không có nghĩa chúng cùng schema, cùng cách build, cùng scheduler, cùng networking hoặc cùng lifecycle.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **container Compose trên một Engine** với **Swarm stack gồm services/tasks được scheduler quản lý**.
2. Xác định điều kiện chạy `docker stack deploy`: Docker Engine ở swarm mode, truy cập một **manager node**, đủ network và image.
3. Hiểu **legacy Compose file v3** của `docker stack deploy` và vì sao Compose Specification hiện đại không tự tương thích.
4. Liệt kê các khóa thường gây lỗi hoặc bị bỏ qua: `build`, `depends_on`, `container_name`, `profiles`, `develop` và một số tiện ích Compose CLI.
5. Triển khai một stack bằng file riêng chứa `image`, `deploy.replicas`, `deploy.update_config`, `deploy.restart_policy`, overlay network và service-level ports.
6. Dùng `docker stack ls`, `stack services`, `stack ps`, `service ps`, `service inspect` và `service logs` để kiểm tra trạng thái mong muốn so với thực tế.
7. Phân biệt image trên máy manager với image cần được **các worker nodes pull** từ registry; hiểu tag, digest, registry auth và multi-platform manifests.
8. Giải thích khác biệt giữa published port qua **routing mesh ingress** và `mode: host`, cùng rủi ro lộ cổng.
9. Nhận ra nguy cơ khi dùng **local volumes/bind mounts** cho stateful services có thể được di chuyển giữa các nodes.
10. Thực hiện rolling update/rollback có kiểm soát, đọc task errors và thiết kế cleanup không xóa dữ liệu bền.
11. Soạn checklist migration từ Compose sang Swarm, kèm tài liệu tham khảo và tình huống lỗi thực tế.

## 1. Hai công cụ có cách triển khai khác nhau

### 1.1. Docker Compose: quản lý containers của một project trên một Engine

~~~bash
docker compose -f compose.yaml -p localapp up -d
docker compose -f compose.yaml -p localapp ps
docker compose -f compose.yaml -p localapp down
~~~

Compose CLI đọc mô hình project, có thể `build` image, tạo containers/networks/volumes trên **Docker Engine hiện được kết nối**. Nếu Engine đó đang bật swarm mode, `docker compose up` vẫn không trở thành trình điều phối service tasks phân tán trên mọi node của Swarm.

Compose có những tiện ích phát triển như `profiles`, `develop.watch`, bind mounts từ project, `depends_on` theo health condition, `docker compose run`, `exec`, `build` và auto-nội suy giá trị từ `.env`.

### 1.2. Docker Stack: tạo Swarm services

~~~bash
docker stack deploy --compose-file stack.yml mystack
docker stack services mystack
docker stack ps mystack
docker stack rm mystack
~~~

`docker stack deploy` phải được gọi từ **Swarm manager**. Nó biến mô tả stack thành các Docker **services** có desired state. Swarm scheduler quyết định đặt các **tasks** trên nodes phù hợp; mỗi task thường đại diện cho một container instance do service quản lý. Khi node hoặc task lỗi, orchestrator có thể tạo task thay thế để đạt số replicas theo policy.

~~~mermaid
flowchart TB
    U["Operator / CI"] -->|"docker stack deploy -c stack.yml demo"| M["Swarm manager\nservice spec + scheduling"]
    M -->|"desired replicas / tasks"| W1["Node A\nDocker Engine"]
    M -->|"desired replicas / tasks"| W2["Node B\nDocker Engine"]
    M -->|"desired replicas / tasks"| W3["Node C\nDocker Engine"]
    R[("Container registry\nimages + digests")] --> W1
    R --> W2
    R --> W3
    W1 -.-> O["Overlay network / service discovery"]
    W2 -.-> O
    W3 -.-> O
~~~

Sơ đồ này giả định một Swarm nhiều nodes. Trong lab **single-node**, manager cũng có thể đồng thời chạy tasks; điều đó giúp thực hành CLI nhưng **không chứng minh high availability**.

### 1.3. So sánh nhanh

| Tiêu chí | `docker compose up` | `docker stack deploy` |
| --- | --- | --- |
| Đơn vị triển khai | Project containers trên một Engine | Swarm stack gồm services/tasks |
| Orchestrator nhiều nodes | Không | Có, theo Swarm scheduler |
| Nơi chạy lệnh | Engine hỗ trợ Compose | **Swarm manager** |
| Cấu hình đầu vào | **Compose Specification** hiện đại | **Legacy Compose v3** theo Docker docs |
| `build:` khi deploy | Compose CLI có thể build | **Không build**, có thể báo ignored |
| Image | Có thể chỉ tồn tại cục bộ | Các nodes phải pull đúng image, thường từ registry |
| Scale | `docker compose up --scale web=3` | `deploy.replicas` / `docker service scale` |
| Desired state | Container-oriented | Service-oriented, scheduler reconcile tasks |
| Truy cập service | DNS trên networks của project | Swarm service discovery qua overlay/VIP/DNSRR |
| Publish port | Host mapping cho Compose containers | Service port, mặc định **ingress routing mesh** |
| Rolling update | Recreate/up workflows của Compose | `deploy.update_config`, rollback của Swarm |
| Secrets/configs | Compose có tính năng riêng tùy platform | Swarm objects được manager phân phối đến tasks |
| Logs | `docker compose logs` | `docker service logs` (phụ thuộc log driver) |
| Gỡ | `docker compose down` | `docker stack rm` |

**Cần nhớ:** Docker CLI và Compose plugin phát triển theo phiên bản. Hãy kiểm tra schema/cờ thực sự được hỗ trợ bởi Docker Engine và Compose version đang dùng; đừng suy từ việc một YAML chạy được ở local rằng mọi field sẽ được Swarm áp dụng.

## 2. Điều kiện để triển khai stack

### 2.1. Xác nhận Docker context và Swarm state

Trước khi chạy thao tác thay đổi cluster:

~~~bash
docker context show
docker version
docker info --format '{{.Name}} {{.Swarm.LocalNodeState}} {{.Swarm.ControlAvailable}}'
docker node ls
~~~

`docker node ls` chỉ hoạt động khi kết nối tới manager có quyền. Nếu context đang trỏ tới remote production Engine, **không** gọi `docker swarm init` vì muốn làm lab. Hãy dùng một Engine lab riêng hoặc theo chỉ đạo người quản trị.

Trên một Docker Engine mới **được phép sử dụng độc lập cho lab**, có thể khởi tạo single-node swarm:

~~~bash
# CHỈ chạy trên Engine lab chưa thuộc Swarm, không chạy trên production cluster.
docker swarm init
~~~

Sau đó xác minh:

~~~bash
docker node ls
docker info --format '{{.Swarm.LocalNodeState}} {{.Swarm.ControlAvailable}}'
~~~

Trong single-node swarm, node này vừa làm manager vừa có thể chạy tasks. Nếu Engine có nhiều NIC hoặc là host cần tham gia cluster thật, cần cấu hình advertise/listen/data-path addresses theo thiết kế mạng; đừng đoán interface để init/join.

### 2.2. Manager, worker và quorum

Swarm có manager nodes chịu trách nhiệm service specs, consensus và scheduling; worker nodes nhận tasks và chạy containers. Các lệnh `docker stack` và `docker service` quản trị cluster cần gửi tới manager.

Một cluster production cần có kế hoạch **quorum** cho manager/Raft (thường số manager lẻ phù hợp nhu cầu HA), backup/restore và bảo vệ join tokens. Nếu mất quorum, cluster có thể không thực hiện cập nhật quản trị dù một số tasks đang chạy vẫn tiếp tục.

**Không đặt toàn bộ secrets, private keys và quản trị Swarm trên một laptop duy nhất nếu đang tuyên bố production HA.** Một Swarm một node chỉ thích hợp bài lab hoặc workload có mức chấp nhận rủi ro tương ứng.

### 2.3. Network cần thiết khi nhiều nodes

Theo tài liệu Docker về Swarm/overlay networking, các cổng mặc định giữa **các Docker hosts thành viên** gồm:

| Protocol/port | Mục đích | Lưu ý bảo mật |
| --- | --- | --- |
| TCP 2377 | Swarm management/control plane | Chỉ mở giữa nodes/đường quản trị được phép |
| TCP/UDP 7946 | Node discovery/gossip | Giới hạn trong cluster network |
| UDP 4789 | Overlay/VXLAN data path | Không công khai ra Internet |
| Service published port | Client ingress theo ứng dụng | Chỉ mở theo threat model |

Một overlay network có thể bị chặn bởi firewall/MTU dù service tasks báo `Running`. Cần kiểm tra tuyến kết nối thật giữa các nodes, không khắc phục bằng cách tắt firewall toàn host.

### 2.4. Image phải chạy được trên mọi node được phép nhận task

Nếu deploy `linux/amd64` và `linux/arm64` cùng cluster, registry reference cần chứa manifest tương ứng hoặc placement/platform constraints phải hạn chế scheduler tới node tương thích. Không coi việc `docker build` thành công trên manager là đủ.

**Dấu hiệu lỗi điển hình:** service luôn `0/3`, `docker service ps --no-trunc` báo không pull được image, manifest không phù hợp, hoặc task khởi động rồi `exec format error`.

## 3. Điểm then chốt: docker stack deploy dùng legacy Compose v3

Theo hướng dẫn chính thức Docker, `docker stack deploy` chấp nhận **legacy Compose file version 3** (Compose V1), còn định dạng mới trong **Compose Specification** không tương thích hoàn toàn. Đây là khác biệt thiết kế, **không phải chỉ là vấn đề thiếu một trường `version:`**.

Đối với file hướng đến Swarm, có thể dùng:

~~~yaml
version: "3.8" # Legacy Compose v3 dành cho docker stack deploy
services:
  web:
    image: nginx:stable-alpine
    deploy:
      replicas: 2
~~~

Trong `docker compose` V2 hiện đại, trường top-level `version` được xem là **obsolete/informational** và có thể phát warning; trình parse vẫn dựa trên Compose Specification. Đổi từ `version: "3.8"` sang `version: "3.9"` **không biến** một field Compose-only thành tính năng Swarm.

### 3.1. Phân biệt parse, warn, ignore và apply

Một trường YAML có thể:

1. **Được áp dụng** vào Swarm service spec.
2. **Được nhận nhưng bị bỏ qua** và CLI in `Ignoring unsupported options: ...`.
3. **Bị từ chối** khi parse vì schema/giá trị không hỗ trợ.
4. **Được áp dụng nhưng ngữ nghĩa khác** so với `docker compose up`, ví dụ published ports.
5. **Được áp dụng nhưng phụ thuộc môi trường** (node-specific volume/mount, registry auth, available platform).

Không coi exit code 0 của `docker stack deploy` hoặc thông báo `Creating service` là chứng cứ tất cả các trường trong YAML đã có hiệu lực. **Phải inspect service specs và xác minh tasks.**

### 3.2. Một tệp dùng chung hoàn toàn thường không bền vững

Một project Compose cho local development có thể chứa:

~~~yaml
services:
  api:
    build: .
    profiles: ["dev"]
    container_name: fixed-api
    volumes:
      - ./src:/app/src
    depends_on:
      db:
        condition: service_healthy
~~~

Tập hợp này mô tả workflow **local dev**, không phải một stack production đủ điều kiện Swarm. Những vấn đề: không build image; profile không phải cơ chế chọn service của stack; container name xung đột với mô hình task replicas; relative bind mount là dữ liệu của máy chạy lệnh, không bảo đảm đường dẫn trên node được schedule; depends_on health gating không vận hành theo cùng cách.

**Khuyến nghị:** giữ tệp dev Compose cho môi trường local, tạo tệp **stack riêng** mô tả runtime image, deploy policy, overlay, secrets/configs và lưu trữ phân tán/placement. Nếu dùng cấu hình chung cộng overrides, phải kiểm tra **kết quả merger bằng docker stack config** và không đẩy file Compose V2 hiện đại vào stack mà chưa audit.

## 4. Ma trận tương thích: trường nào dùng được và trường nào dễ gây nhầm?

Bảng sau mô tả những **khác biệt quan trọng nhất**. Nó không phải danh sách hỗ trợ hoàn chỉnh cho mọi bản Docker Engine/CLI. Khi triển khai thật, xem cả `docker stack deploy --help`, `docker stack config`, output cảnh báo và `docker service inspect` để xác nhận.

| Trường/cơ chế | `docker compose up` | `docker stack deploy` | Cách thiết kế cho Swarm |
| --- | --- | --- | --- |
| `services.*.image` | Dùng image, có thể pull | **Hỗ trợ**, task nodes cần pull được image | Push image lên registry, ưu tiên digest |
| `services.*.build` | **Có thể build** từ Dockerfile | **Bị bỏ qua/không build** | Build và push **trước** khi deploy |
| `services.*.depends_on` | Thứ tự startup/điều kiện health của Compose | **Không phải dependency gate cho stack**; không kỳ vọng chờ healthy | App retry/backoff, migration jobs riêng |
| `services.*.container_name` | Đặt tên container Compose cụ thể | **Không phù hợp** service tasks được Swarm đặt tên | Dùng **service DNS**, labels, service/task ID |
| `services.*.profiles` | Chọn services theo profile Compose CLI | Không có cùng profile activation workflow | Dùng tệp stack/overrides riêng |
| `services.*.develop`/`watch` | Hỗ trợ vòng lặp local dev theo Compose CLI | Không phải cơ chế deployment Swarm | Build image theo CI, deploy immutable artifact |
| `services.*.restart` | Runtime container restart policy | Không dựa vào đây cho service tasks | `deploy.restart_policy` |
| `services.*.deploy.replicas` | Compose V2 có thể xử lý một phần `deploy` | **Swarm service replicas** | Số replicas mong muốn theo stack |
| `deploy.mode` | Không có scheduler Swarm | `replicated`/`global` | Chọn đúng kiểu service |
| `deploy.placement` | Không điều phối nhiều nodes | **Swarm placement constraints/preferences** | Labels, node roles, capacity |
| `deploy.resources` | Một số semantics Compose hỗ trợ | CPU/memory reservations và limits cho Swarm | Đặt budgets, xác minh service spec |
| `deploy.update_config` | Không tương đương Swarm orchestrated update | **Swarm rolling update** | Parallelism, delay, monitor, failure_action |
| `deploy.rollback_config` | Không có cùng workflow rollback Swarm | **Swarm rollback policy** | Lưu image cũ và test rollback |
| `ports` | Map host port trên Engine hiện tại | **Service publish**, mặc định ingress routing mesh | Phân biệt `ingress` và `host` |
| `ports` kèm host IP như `127.0.0.1` | Có ý nghĩa binding host với Compose container | Không được dựa vào để giới hạn ingress Swarm | Firewall/LB/network policy; xem `mode` |
| `networks` | Bridge/user-defined local networks | Overlay networks cho service đa nodes | Thiết kế overlay, DNS, MTU |
| `volumes` | Named/bind volumes ở Engine local | Có thể mount, **nhưng placement chuyển node là vấn đề** | Shared/replicated storage, placement, backup |
| `secrets` | Cơ chế Compose tùy hình thức triển khai | **Swarm secrets** | Tạo/khai báo đúng scope; version/rotate |
| `configs` | Tùy phiên bản Compose/platform | **Swarm configs** | Không chứa secret, version để cập nhật |
| `environment` | Cấp biến cho process | Cấp biến cho service tasks | Tránh đưa mật khẩu vào YAML và spec |
| Auto-load `.env` | **Có**, tính năng Compose CLI | **Không** tự load như Compose | Export env trong CI hoặc render an toàn |
| `healthcheck` | Container health status, dùng với Compose depends_on | Có trong service task health; **không biến depends_on thành gate** | Probe đúng, app reconnect/retry |
| `labels` và `deploy.labels` | Nhiều mức gắn nhãn | **Service labels và task container labels khác nhau** | Xem nơi cần dùng labels |
| `scale`/`docker compose up --scale` | Scale containers Compose | Không phải stack deploy syntax | `deploy.replicas` hoặc `docker service scale` |
| `docker compose run/exec` | Làm việc với project containers | Không có workflow tương đương trực tiếp | Dùng `docker service`, task logs, job service phù hợp |

### 4.1. Vì sao build bị bỏ qua là lỗi dễ bị bỏ sót?

Giả sử:

~~~yaml
version: "3.8"
services:
  api:
    build: .
    image: local-api:dev
~~~

Với `docker compose up --build`, Compose có thể build `local-api:dev` từ thư mục hiện tại. Với `docker stack deploy -c stack.yml mystack`, Swarm **không chạy Dockerfile**, dù stack file chứa `build: .`. Docker docs còn minh họa rõ warning:

~~~text
Ignoring unsupported options: build
~~~

Nếu `local-api:dev` chỉ nằm trên laptop/manager, worker nodes khác không thể tự lấy từ local image store của manager. Các tasks có thể mắc ở trạng thái `Rejected`, `Preparing` hoặc liên tục tạo lại do pull failure.

**Quy trình đúng:** `docker buildx build` → publish/push artifact vào registry → xác định digest/platform → `docker stack deploy` với `image: registry/...@sha256:...` hoặc tag được quản lý nghiêm ngặt.

### 4.2. Vì sao không dùng depends_on để đảm bảo migration/database ready?

Compose V2 có ví dụ:

~~~yaml
services:
  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy
~~~

Đây là cấu trúc Compose local, không tạo một dependency graph/health gate tương đương ở Swarm. Trong Swarm, task `api` có thể được schedule và start trong khi `db` chưa available, hoặc `db` chuyển sang node khác sau đó.

Một thiết kế bền vững cần:

- **Startup validation**: lỗi cấu hình vĩnh viễn phải báo rõ.
- **Bounded retries/backoff**: lỗi DNS/TCP/503 tạm thời được retry với giới hạn.
- **Reconnect logic** khi service mất kết nối sau startup.
- **Schema migration job** độc lập, có lock/idempotency và pipeline gating.
- **Healthcheck** mô tả sức khỏe chính ứng dụng, không dùng nó để ngụy trang việc thiếu dependency.

### 4.3. Vì sao container_name không phải định danh đáng tin cậy?

Trong Swarm, service `mystack_api` có thể có ba tasks nằm trên hai nodes; scheduler tạo/thay thế containers khi scale/update/failure. Các task containers nhận tên/ID theo cơ chế orchestration, không thể đồng loạt mang một `container_name: api-fixed`.

Dùng:

~~~bash
docker service ls
docker service ps mystack_api
docker service inspect mystack_api
~~~

Với giao tiếp ứng dụng **bên trong cùng overlay network**, dùng service DNS `api` hoặc tên stack-scoped phù hợp thay vì phụ thuộc tên container vật lý. Khi cần biết một task cụ thể, dùng service/task ID và node placement trong output.

### 4.4. Restart policy không dùng cùng khóa

Compose cho single Engine:

~~~yaml
restart: unless-stopped
~~~

Trong Swarm service, nên khai báo policy trong `deploy`:

~~~yaml
deploy:
  restart_policy:
    condition: on-failure
    delay: 5s
    max_attempts: 3
    window: 60s
~~~

`condition` có thể là `none`, `on-failure` hoặc `any` theo service deployment semantics. Đừng dùng `restart: unless-stopped` trong stack với kỳ vọng nó có cùng hành vi như Docker Compose trên máy cá nhân.

**Lưu ý:** giới hạn restart không sửa nguyên nhân application crash. Nếu image sai `ENTRYPOINT` hoặc secret thiếu, task vẫn thất bại; Swarm có thể thay task với lỗi tương tự, khiến dashboard chỉ thấy số replicas chưa đạt.

### 4.5. Labels cấp service và labels trên task container

~~~yaml
services:
  api:
    image: example/api:1
    labels:
      com.example.component: api-task
    deploy:
      labels:
        com.example.component: api-service
~~~

Hai nơi gắn nhãn này có thể được dùng với **mục tiêu khác nhau**: task containers vs service metadata. Những hệ thống reverse proxy/service discovery đôi khi đọc **service labels**, không phải container labels; cần kiểm tra chính xác cách integration của bạn đọc metadata.

### 4.6. Profiles, watch và file cho phát triển nên tách khỏi stack



Một nhóm có thể dùng:

~~~yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
  debug:
    image: alpine:3.21
    profiles: ["debug"]
~~~

Đây là **workflow của Compose plugin dành cho local development**, không phải các chỉ thị điều phối Swarm. Trong stack production, chỉ khai báo services cần thực sự deploy và dùng artifact đã build. Nếu một service debug chỉ nên chạy khi cần, hãy dùng tệp override được review hoặc one-off procedure, không dựa vào `profiles` để ngăn Swarm khởi chạy một service nhạy cảm.

**Tránh cách làm:** thêm `x-` extension fields hoặc anchors để che nhiều khóa Compose-only rồi giả định Swarm sẽ áp dụng chúng. YAML anchors chỉ là cơ chế tái sử dụng cấu hình; không biến field không hỗ trợ thành field được hỗ trợ.

## 5. Image registry: từ Dockerfile tới image mà mọi node có thể pull

### 5.1. Tại sao image chỉ có trên manager không đủ?

~~~mermaid
flowchart LR
    S["Source + Dockerfile"] --> B["Buildx build"]
    B -->|"push"| R[("Registry\nrepository:version/digest")]
    M["Swarm manager\nstack deploy"] -->|"service spec / image ref"| N1["Node A"]
    M -->|"service spec / image ref"| N2["Node B"]
    R -->|"pull"| N1
    R -->|"pull"| N2
~~~

Manager lưu service specification và điều phối placement; nó **không tự copy local image filesystem sang mọi worker** khi `stack deploy`. Với multi-node Swarm, registry phải có route/auth/TLS/certificate chain phù hợp tới **mọi node có thể nhận task**.

### 5.2. Pipeline minh họa

~~~bash
# Chạy trên môi trường build/CI đã được cấp quyền, không phải mọi worker.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

`registry.example.com` và phiên bản chỉ là ví dụ. Multi-platform build có thể cần Buildx builder hỗ trợ, emulation hoặc native nodes; **không tuyên bố lệnh luôn chạy thành công** trên bất kỳ laptop nào. Registry phải được cấp quyền push và có chính sách artifact retention.

Sau khi push, kiểm tra:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.2.3
~~~

Kết quả cần biết digest của manifest/index và supported platforms. Khi dùng digest thực trong stack:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
    deploy:
      replicas: 3
~~~

`REPLACE_WITH_REAL_DIGEST` là **placeholder**, không phải hash hợp lệ để deploy. Digest phải thuộc artifact đã publish và test; với multi-platform index, Swarm/runtime chọn manifest con theo platform tương ứng.

### 5.3. Tag có thể đổi, digest giữ artifact bất biến

`image: registry.example.com/team/api:latest` khiến service phụ thuộc vào tag có thể bị cập nhật trong registry. `--resolve-image always` của stack deploy (mặc định theo CLI docs) truy vấn registry để resolve digest/platform khi cần, nhưng quyền/registry có thể gây warning hoặc không resolve thành công.

**Nên dùng immutable tags và/hoặc digest pinning** trong deploy pipeline, có log build provenance và kiểm tra digest của tasks. Không coi lệnh `docker stack deploy` đã chứng minh artifact được scan/ký đúng tổ chức nếu chưa có bước kiểm tra supply chain.

### 5.4. Private registry và with-registry-auth

Trong trường hợp private registry, có thể:

~~~bash
# Chỉ thực hiện sau khi đã đăng nhập an toàn bằng credential có scope phù hợp.
docker stack deploy \
  --with-registry-auth \
  --compose-file stack.yml \
  mystack
~~~

`--with-registry-auth` chuyển thông tin xác thực registry hiện tại tới Swarm agents theo cơ chế Engine. Điều này hữu ích để workers pull image riêng tư; **không** thay thế quản lý secret/credential rotation, không có nghĩa mọi node đều tin CA của registry, và cần xem chính sách truy cập credentials trong Swarm.

**Không nhập registry password trực tiếp vào CLI arguments hoặc file stack đã commit.** Dùng CI secret store, `docker login --password-stdin` khi phù hợp, token read-only cho workers và chính sách lifetime/rotation.

### 5.5. Lỗi image pull thường chỉ lộ trong task history

Một stack có thể được tạo thành công nhưng service báo `0/3`:

~~~bash
docker stack services mystack
docker stack ps mystack --no-trunc
docker service ps --no-trunc mystack_api
~~~

Các thông báo như `No such image`, `pull access denied`, `manifest unknown`, `no matching manifest` và TLS/x509 errors hướng đến **registry/digest/credentials/platform**, không phải mặc định lỗi app code.

## 6. Networking khi triển khai stack: overlay, service DNS và routing mesh

Docker Compose trên một Engine thường tạo user-defined bridge networks. Khi triển khai stack trên Swarm, services cần giao tiếp qua **overlay networks** được thiết kế cho nhiều nodes.

### 6.1. Overlay network kết nối tasks trên nhiều hosts

~~~yaml
version: "3.8"
services:
  api:
    image: registry.example.com/team/api:1.2.3
    networks:
      - backend
    deploy:
      replicas: 3

  worker:
    image: registry.example.com/team/worker:1.2.3
    networks:
      - backend
    deploy:
      replicas: 2

networks:
  backend:
    driver: overlay
~~~

Đây là cấu trúc minh họa, **không có registry thật**. Khi stack được đặt tên `shop`, network được tạo theo cơ chế stack (thường là `shop_backend`), service names theo stack (ví dụ `shop_api`); bên trong network, các services có thể dùng DNS aliases thích hợp để tìm nhau.

Các ứng dụng không nên ghi cứng IP của task/container: một task bị thay thế có thể nhận IP khác. Dùng **service discovery** và xử lý DNS/reconnect theo điều kiện thực tế.

### 6.2. VIP và DNS round-robin là hai chế độ khác

Swarm mặc định thường dùng **virtual IP (VIP)** cho service discovery:

~~~text
client task
   |
   +--> DNS: api -> VIP
                        |
                     load balancing
                        |
             +----------+----------+
             |          |          |
           task A     task B     task C
~~~

Với `endpoint_mode: dnsrr`, DNS có thể trả nhiều địa chỉ task (không thông qua VIP load balancer theo cách mặc định). Những lựa chọn này ảnh hưởng tới connection pooling, DNS caching, ứng dụng client, external load balancing và service failover.

Ví dụ:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    deploy:
      endpoint_mode: vip
~~~

**Giới hạn quan trọng:** kết hợp `endpoint_mode: dnsrr` với **ingress-mode published ports** không phải cấu hình phù hợp theo Swarm restrictions. Nếu cần DNSRR, xem mô hình external load balancer/host port publishing và xác minh thực tế.

### 6.3. Published port của Swarm không giống 127.0.0.1:host:container

Trong Compose local, cấu hình:

~~~yaml
ports:
  - "127.0.0.1:18088:80"
~~~

được hiểu là host port mapping với địa chỉ bind được chỉ định trên Engine hiện tại. Với Swarm, published service port mặc định sử dụng **ingress routing mesh**. Một request tới **bất kỳ node nào trong Swarm** ở published port có thể được định tuyến tới task service đang chạy trên node khác.

~~~mermaid
flowchart LR
    U["Client"] -->|"Node B:18088"| B["Node B\ningress routing mesh"]
    B --> N["Ingress overlay"]
    N --> A["Node A\nweb task 1:80"]
    N --> C["Node C\nweb task 2:80"]
~~~

**Đừng suy rằng một chuỗi host IP trong tệp Compose sẽ giới hạn listener của Swarm ingress vào `127.0.0.1`.** Đối với stack, sử dụng long syntax hỗ trợ service publish và áp firewall/load balancer/network policy để giới hạn exposure.

### 6.4. Long port syntax cho ingress và host

Ví dụ published port qua routing mesh:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18088
        protocol: tcp
        mode: ingress
    deploy:
      replicas: 3
~~~

Với Swarm mode `ingress`, dịch vụ có thể nhận kết nối qua published port trên **các nodes**, ngay cả node không chạy web task, miễn là firewall/network routing cho phép. Đây là **mô hình theo cluster**, không phải chỉ “host port của container 1”.

Ví dụ `mode: host`:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18089
        protocol: tcp
        mode: host
    deploy:
      replicas: 1
~~~

Trong `mode: host`, published port gắn trực tiếp trên node **đang chạy task**, không thông qua routing mesh như `ingress`. Nếu `published` là một port cố định, các tasks cùng service **không thể cùng bind port đó trên một node**. Điều này ảnh hưởng scale và placement; cần đủ nodes hoặc external load balancer.

**Không nhầm:** `mode: host` của service port **không phải** cùng khái niệm với `network_mode: host` cho container networking. Chúng có ranh giới cấu hình và hậu quả khác nhau.

### 6.5. Port đang trống trên manager chưa chắc deploy được

Ở single-node lab, cổng `18088` có thể đã được sử dụng bởi container khác hoặc host process. Trên multi-node cluster, thiết kế routing mesh và ingress firewall cũng phải phù hợp. Trước khi deploy:

~~~bash
docker ps --format '{{.Names}} {{.Ports}}'
docker service ls
docker service inspect --format '{{json .Endpoint.Ports}}' SERVICE_NAME
~~~

`SERVICE_NAME` là placeholder. Nếu chưa có service tương ứng, `docker service inspect` sẽ báo không tìm thấy; dùng lệnh này khi chẩn đoán service thật.

**An toàn:** lab ở phần sau publish Nginx demo trên `18088`. Chỉ chạy trên host lab biệt lập/được phép mở cổng. Nếu host có public IP, phải dùng firewall giới hạn clients, không coi đây là service có authentication/TLS production.

### 6.6. Overlay network không tự mã hóa mọi luồng dữ liệu

Swarm có khả năng bảo vệ control plane, nhưng **application traffic trên overlay** cần được phân tích riêng. Khi có yêu cầu bảo mật cao, xem tùy chọn overlay encryption được Docker hỗ trợ, TLS ở tầng ứng dụng và network segmentation.

Tránh mở `2377/tcp`, `7946/tcp+udp` và `4789/udp` ra Internet công cộng. Việc các nodes trao đổi overlay cần network cho phép đúng ports, nhưng phạm vi phải giới hạn giữa các members.

### 6.7. Healthcheck không thay external traffic policy

Một task có healthcheck `healthy` có thể vẫn nằm sau external load balancer cấu hình sai, còn một service có `2/2` tasks không chứng minh dữ liệu user đang đi qua TLS/ACL đúng. Cần kiểm thử request từ **vị trí client thực** và phân biệt:

- Service spec có published port chưa.
- Node firewall/cloud security group có cho kết nối không.
- Overlay ingress hoạt động không.
- Process có listen đúng `0.0.0.0:target` trong container không.
- Reverse proxy có trỏ đúng service DNS, protocol và TLS không.

## 7. Persistent storage trong Swarm: node nào giữ dữ liệu?

Đây là khác biệt lớn nhất khi chuyển các stack **stateful** từ một Engine sang nhiều nodes.

### 7.1. Named volume với local driver thường là dữ liệu theo node

Ví dụ:

~~~yaml
version: "3.8"
services:
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data
    deploy:
      replicas: 1

volumes:
  db-data:
    driver: local
~~~

Đây là **cấu trúc minh họa, không phải deployment DB production**: PostgreSQL còn cần secrets, backup, initialization, memory và consistency policy. Với Docker `local` volume driver, một named volume có tên logic như `db-data` thường là **storage trên node hiện chạy task**, không phải shared disk magically xuất hiện trên mọi node.

Nếu task `db` được Swarm reschedule từ Node A sang Node B, B có thể tạo một **volume local khác với tên tương tự nhưng dữ liệu trống**, khiến database khởi tạo lại như môi trường mới. Điều đó có thể gây mất tính liên tục dữ liệu dù `docker stack services` chỉ hiển thị `1/1`.

**Quy tắc:** Swarm scheduler quản lý tasks, **không tự replicate dữ liệu volume**.

### 7.2. Các chiến lược cho stateful services

| Chiến lược | Khi có thể dùng | Giới hạn |
| --- | --- | --- |
| **Placement constraint pin vào node** | Lab/instance có storage local cần cố định | Node chết thì service mất availability |
| **Shared storage/volume plugin** | Có driver hỗ trợ multi-node, semantics phù hợp | Cần kiểm tra consistency, fencing, permissions |
| **External managed database** | Muốn tách DB availability khỏi Swarm tasks | Cần network, credentials, backup, HA riêng |
| **Database replication cluster** | DB được thiết kế HA với quorum/replication | Phức tạp, cần xử lý split-brain/backup |
| **Stateless app + object storage** | Uploads/results được đẩy ra storage bền | Phải thiết kế transactional writes, access control |

Ví dụ ràng buộc placement:

~~~bash
# Chỉ chạy trên Swarm có quyền và node lab thực, hostname phải tồn tại.
docker node update --label-add storage=lab-node NODE_NAME
~~~

Trong file stack:

~~~yaml
deploy:
  placement:
    constraints:
      - node.labels.storage == lab-node
~~~

**Cảnh báo:** placement chỉ làm scheduler chọn node có label, không bảo vệ khỏi disk failure hoặc tự replicate data. Nếu node không available hoặc label sai, tasks có thể `Pending` vô hạn. Labels do manager quản trị, không dựa vào text hostname tự đoán.

### 7.3. Bind mount trên các nodes cũng không portable

Compose local:

~~~yaml
volumes:
  - ./data:/var/lib/app
~~~

thường ám chỉ thư mục tương đối với project trên **một máy**. Swarm task có thể được đặt trên node khác, nơi `./data` không tồn tại hoặc chứa dữ liệu khác. Legacy stack parser/Engine còn có thể yêu cầu absolute bind mount paths trong các trường hợp; **đừng dựa vào relative bind mounts như mô hình portable**.

Nếu buộc dùng bind mount cho Swarm, cần bảo đảm:

- Đường dẫn tuyệt đối phù hợp đã có ở **mọi node được phép schedule**.
- Permissions/SELinux/AppArmor và UID/GID đúng.
- Nội dung config/data nhất quán theo yêu cầu.
- Placement/routing/backup được quản trị rõ.

Với cấu hình tĩnh nhỏ, **Swarm configs** thường thích hợp hơn bind mount source file trên từng host. Với dữ liệu nhạy cảm, dùng **Swarm secrets** hoặc secret manager tương ứng.

### 7.4. docker stack rm không phải nút xóa hết dữ liệu



~~~bash
docker stack rm mystack
~~~

Lệnh xóa stack services và các tài nguyên do stack quản lý phù hợp (như networks/configs/secrets thuộc stack theo semantics), nhưng **không mặc nhiên xóa dữ liệu trong volumes**. Swarm không tự backup volumes, và volumes có thể tồn tại trên nhiều nodes sau khi services biến mất.

Không suy rằng `stack rm` giống `docker compose down -v`. Và cũng **không** chạy `docker volume prune --all` để “dọn nốt stack” nếu có database/uploads chưa backup; nó có thể phá dữ liệu của dự án khác hoặc volume không còn container tham chiếu.

### 7.5. Cần backup và restore drill

Một quy trình tốt cho stateful stack:

1. Xác định volume backend/driver và node đang giữ dữ liệu thật.
2. Backup consistent với loại database (logical dump, snapshot/WAL/replication).
3. Kiểm tra restore trên môi trường khác.
4. Mô tả thao tác failover/fencing khi node mất kết nối.
5. Kiểm thử trường hợp task bị reschedule để chứng minh storage vẫn chính xác.
6. Giám sát volume capacity, quota, IO và permissions.

**Cảnh báo học thuật:** demo Swarm một node không chứng minh volume service có HA. Khi di chuyển sang multi-node, storage là một thiết kế **riêng**, không phải trường YAML `volumes:` tự lo mọi thứ.

## 8. Swarm secrets và configs: có hỗ trợ nhưng khác lifecycle local

### 8.1. Secrets và configs là Swarm objects

Swarm hỗ trợ quản lý secrets/configs cho services; manager phân phối chúng tới tasks được phép sử dụng. **Secret** dùng cho dữ liệu nhạy cảm, **config** dùng cho nội dung không nhạy cảm như server config.

| Loại | Ví dụ | Cách sử dụng |
| --- | --- | --- |
| `secret` | DB password, TLS private key | Giới hạn truy cập, mount file secret |
| `config` | Nginx config, app feature config không nhạy cảm | Mount file cấu hình, quản lý phiên bản |
| `environment` | Port, log level, feature flags không nhạy cảm | Có thể hiển thị trong service/container inspect |
| Registry auth | Token để pull private image | Quản lý riêng với `--with-registry-auth` |

Không xem `environment: DB_PASSWORD=...` là secret an toàn chỉ vì dịch vụ chạy trong Swarm. Environment variables/service specs có thể bị lộ qua inspect/diagnostics hoặc logs không được kiểm soát.

### 8.2. Tạo external secret/config bằng CLI quản trị

Ví dụ cấu trúc:

~~~bash
# Sau khi đã có file secret và config nguồn trên máy quản trị được cấp quyền:
docker secret create app_db_password_v1 ./db-password.txt
docker config create app_nginx_conf_v1 ./nginx.conf
~~~

**Đường dẫn là minh họa; không ghi mật khẩu thật vào repo, command line, logs hay tài liệu học.** Những lệnh trên tạo Swarm objects toàn cluster theo quyền quản trị, nên chỉ chạy khi đã có chính sách đặt tên, ownership và rotation phù hợp.

Một stack có thể **tham chiếu external objects**:

~~~yaml
version: "3.8"
services:
  api:
    image: registry.example.com/team/api:1.2.3
    secrets:
      - app_db_password
    configs:
      - source: app_config
        target: /etc/myapp/app.conf

secrets:
  app_db_password:
    external: true
    name: app_db_password_v1

configs:
  app_config:
    external: true
    name: app_nginx_conf_v1
~~~

Với config tên khác nội dung (`app_nginx_conf_v1` dùng cho `/etc/myapp/app.conf`), chỉ là ví dụ tên; trong dự án thật, nên đặt tên nhất quán để tránh nhầm.

### 8.3. Không cập nhật secret/config in place

Swarm secrets/configs là **immutable objects** theo cơ chế quản lý. Nếu cần thay nội dung, thường tạo object mới có tên/version mới rồi cập nhật service stack để reference mới, xác nhận rollout, sau đó xóa object cũ khi không còn service dùng.

Ví dụ lifecycle:

~~~text
app_db_password_v1 -> tasks of service A
create app_db_password_v2
update service spec -> new tasks mount v2
verify app access and graceful rollback
remove v1 only after no service references it
~~~

Không đưa nội dung secret vào log hoặc lệnh inspect để “kiểm tra xem đã thay” — hãy xác nhận object version/name và việc ứng dụng hoạt động với credential được cấp.

### 8.4. Compose secrets local và Swarm secrets không giống hệt

Compose local có thể dùng file secrets do Compose mount vào container, nhưng Swarm secrets được quản lý như **Swarm cluster objects**. Không mặc định mọi quyền/UID/GID/rotation của local Compose bind-backed secrets sẽ trùng với Swarm services; phải xác minh trên target platform và image user cụ thể.

Nếu dùng `secrets: file: ./...` trong stack, cần kiểm soát file nguồn **trên máy manager chạy deploy**; đừng đưa credential vào Git. Trong nhiều quy trình doanh nghiệp, dùng `external: true` và tạo/rotate bằng một bước quản trị riêng an toàn hơn.

## 9. Lab tự chứa: triển khai một stack hai services trên single-node Swarm

Lab này dùng **hai public images** và **không cần build source code**, để tập trung quan sát chính xác `docker stack deploy` và Swarm scheduling. Gồm:

- `web`: Nginx phục vụ HTTP trên container port 80, hai replicas, service ingress published port `18088`.
- `worker`: Alpine shell chạy foreground, in heartbeat mỗi khoảng 15 giây, một replica.
- `app_net`: overlay network dành riêng cho stack.

**Không có database, named volumes, private registry hay secrets**, nhằm tránh dữ liệu cần backup và quyền truy cập không cần thiết. Lab **không** dùng `docker compose up` để triển khai service và **không** minh họa production HA: một node bị lỗi thì tất cả tasks dừng.

**Điều kiện an toàn:** chỉ chạy trên Docker Engine lab đã bật Swarm, bạn có quyền quản lý, đủ khả năng pull image từ registry public, và port `18088` không bị chiếm. **Swarm ingress port có thể mở trên mọi interface/node**; chỉ làm trên host biệt lập hoặc có firewall giới hạn clients. Nếu máy là server Internet/public, **không triển khai nguyên cấu hình published port khi chưa kiểm soát exposure**.

### 9.1. Tạo thư mục riêng cho lab

~~~text
swarm-stack-lab/
└── stack.yml
~~~

Toàn bộ lệnh đọc/triển khai ở phần này chạy từ thư mục chứa file `stack.yml`. Không tạo file mới trong repository nội dung học; đây là hướng dẫn cho người thực hành.

Trước khi bắt đầu:

~~~bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}} {{.Swarm.ControlAvailable}}'
docker stack ls
docker service ls
docker ps --format '{{.Names}} {{.Ports}}'
~~~

Nếu `swlab` đã tồn tại hoặc port đang được workload khác sử dụng, **không xóa để làm lab**. Hãy chọn tên stack/port khác và thay nhất quán trong các lệnh. Nếu chưa có Swarm, chỉ `docker swarm init` khi đây là Engine **riêng cho lab** như phần 2.

### 9.2. File stack.yml hoàn chỉnh

~~~yaml
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: 18088
        protocol: tcp
        mode: ingress
    networks:
      - app_net
    deploy:
      mode: replicated
      replicas: 2
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: pause
        order: stop-first
      rollback_config:
        parallelism: 1
        order: stop-first
      resources:
        limits:
          cpus: "0.50"
          memory: 128M
        reservations:
          cpus: "0.05"
          memory: 32M

  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "while :; do echo worker-alive; sleep 15; done"
    networks:
      - app_net
    deploy:
      mode: replicated
      replicas: 1
      restart_policy:
        condition: on-failure
        delay: 5s
      resources:
        limits:
          memory: 64M

networks:
  app_net:
    driver: overlay
~~~

**Vì sao file này thích hợp cho stack?**

- Mỗi service dùng **image có trên public registry**, không yêu cầu `build:`.
- `deploy.replicas` mô tả số tasks mong muốn; không đặt `container_name`.
- `deploy.restart_policy` và `deploy.update_config` mô tả Swarm service behavior.
- Overlay network phục vụ service tasks, không mount relative bind directories.
- Không dùng `depends_on`, `profiles`, `develop.watch` hoặc local `.env`.
- Cổng `18088` được publish ở **cấp service ingress**, không mang ý nghĩa chỉ bind loopback.

**Lưu ý image tags:** `nginx:stable-alpine` là **tag có thể di chuyển**, `alpine:3.21` cũng có thể được rebuild với patch revisions. Ví dụ dễ làm lab và không giả vờ là immutable. Trong CI/production phải chọn images được hỗ trợ, kiểm tra CVE/SBOM/provenance, ghi digest và pin version/digest theo policy.

**Lưu ý bảo mật:** `worker` chỉ in chuỗi cố định, không chạy app thật hay xử lý dữ liệu nhạy cảm. Nếu thay bằng worker production, phải xử lý SIGTERM, ACK/retry/idempotency và secrets.

### 9.3. Kiểm tra cấu hình bằng docker stack config

~~~bash
docker stack config --compose-file stack.yml
~~~

Lệnh này đọc/merge/interpolate theo parser stack và in mô hình cuối. Kiểm tra:

- Có đúng hai services `web`, `worker`?
- `web.deploy.replicas` là `2`, `worker` là `1`?
- Port target `80`/published `18088`, mode `ingress`?
- Network `app_net` có driver `overlay`?
- Có warning/unsupported options không?

**Không** dùng `docker compose config` như bằng chứng duy nhất vì parser của Compose V2 khác stack legacy. Một file có thể hợp lệ theo Compose V2 nhưng không phù hợp Swarm.

**Lưu ý:** `docker stack config` có thể in environment values được nội suy. Với tệp có secrets/registry URLs nhạy cảm, chỉ chạy trong hệ thống được kiểm soát và không đưa toàn bộ output vào issue công khai.

### 9.4. Deploy stack từ manager

~~~bash
docker stack deploy --compose-file stack.yml swlab
~~~

Một output minh họa:

~~~text
Creating network swlab_app_net
Creating service swlab_worker
Creating service swlab_web
~~~

Đây **không phải** kết quả đã thực thi; chỉ là ví dụ dạng output. Thứ tự lines và nội dung thực tế có thể khác theo Docker version/task scheduler. Lệnh deploy thường trở về sau khi gửi cấu hình; **không được hiểu “Creating service” = replicas đã Running/healthy**.

### 9.5. Xác minh tasks đã hội tụ

~~~bash
docker stack ls
docker stack services swlab
docker stack ps swlab --no-trunc
docker service ls
docker service ps --no-trunc swlab_web
docker service ps --no-trunc swlab_worker
~~~

Kỳ vọng sau khi image pull và scheduler hoàn tất:

~~~text
NAME           MODE          REPLICAS
swlab_web      replicated    2/2
swlab_worker   replicated    1/1
~~~

Các dòng trên chỉ minh họa cột quan trọng; Docker CLI thực tế còn hiển thị IMAGE/PORTS và IDs. Nếu thấy `0/2` hoặc `1/2`, phải đọc **task history và lỗi** chứ không chờ vô hạn hoặc chạy lại deploy liên tục.

Trong single-node Swarm, hai web tasks và một worker task có thể cùng nằm trên manager node. Điều này **không chứng minh** tasks được phân bố HA trên nhiều hosts.

### 9.6. Đọc service spec và logs

~~~bash
docker service inspect --pretty swlab_web
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Image}}' swlab_web
docker service inspect --format '{{json .Endpoint.Ports}}' swlab_web
docker service ps --no-trunc swlab_web
docker service logs --timestamps --tail 30 swlab_worker
~~~

`docker service logs` tập hợp logs từ service tasks khi logging driver và Engine setup **hỗ trợ**. Theo Docker CLI docs, service logs hỗ trợ `json-file` và `journald` trong những trường hợp quy định; nếu dùng driver ngoài phạm vi, logs có thể không truy cập được qua lệnh này và phải xem logging backend tương ứng.

### 9.7. Kiểm thử published port theo mô hình routing mesh

Trên host lab đã được kiểm soát firewall:

~~~bash
curl --connect-timeout 2 --max-time 8 http://127.0.0.1:18088/
~~~

Kỳ vọng nội dung HTML mặc định Nginx. `curl` chạy từ **host/shell**, không phải bên trong image. Nếu Docker Engine là remote context, `127.0.0.1` của laptop **không phải** địa chỉ manager node; dùng node IP được cấp phép/thực sự có route.

Trên Swarm nhiều nodes, published ingress port có thể truy cập qua các nodes theo routing mesh; nhưng firewall, LB, NAT, cloud security group, OS và network configuration có thể ngăn điều đó. **Không mở public firewall để làm một bài lab đơn giản.**

### 9.8. Scale bằng service và reconcile với stack file

Để quan sát desired state, trên **stack lab đã xác minh**:

~~~bash
docker service scale swlab_web=3
docker stack services swlab
docker stack ps swlab --no-trunc
~~~

Sau khi scale, service có thể hiển thị `3/3` nếu tài nguyên đủ và tasks thành công. Nhưng `stack.yml` vẫn có `replicas: 2`. Lần deploy lại từ file:

~~~bash
docker stack deploy --compose-file stack.yml swlab
docker stack services swlab
~~~

sẽ reconcile desired state từ file về **2 replicas**, nếu spec còn giữ như cũ. Đây là lý do không vận hành hệ thống lâu dài bằng một loạt lệnh `service scale` thủ công rồi quên cập nhật nguồn cấu hình.

**Source of truth:** dùng Git-reviewed stack manifest/CI release version, hoặc một cơ chế quản lý desired state đã quy định. Những thay đổi bằng `docker service update/scale` có thể bị ghi đè ở lần `stack deploy` kế tiếp.

### 9.9. Điều chỉnh replicas qua file

Trong file `stack.yml`, đổi:

~~~yaml
deploy:
  mode: replicated
  replicas: 3
~~~

ở **service web** (giữ những field khác) rồi deploy lại:

~~~bash
docker stack config -c stack.yml
docker stack deploy -c stack.yml swlab
docker stack services swlab
~~~

Nếu muốn đưa về trạng thái ban đầu để làm các bài sau, sửa `replicas: 2` và deploy lại. Trên multi-node Swarm, số tasks có thể phân bố khác theo constraints/resources/nodes available.

### 9.10. Dọn lab: chỉ xóa stack của mình

Sau khi đã xác nhận tên stack và không cần giữ tasks:

~~~bash
docker stack services swlab
docker stack rm swlab
~~~

Swarm sẽ lần lượt remove services/tasks và network do stack quản lý. Thao tác **không bảo đảm hoàn tất tức thì**: có thể xem tiếp:

~~~bash
docker stack ls
docker service ls
docker network ls
~~~

Không chạy `docker system prune -a --volumes` để dọn một lab stack. **Không gọi `docker swarm leave --force`** nếu Engine có cluster/data/workloads khác; lab này không yêu cầu rời khỏi Swarm mode. Với project stateful thật, volumes có thể vẫn tồn tại dù stack đã bị xóa.

### 9.11. Nếu lab chưa đủ điều kiện để chạy

Nếu Docker Engine không có Swarm manager, host là production/remote hoặc port 18088 không được mở theo policy, **chỉ đọc ví dụ và thực hành các bước kiểm tra cấu hình trên môi trường được cấp phép**. Đừng vì muốn thử một lệnh mà init một Swarm mới trên cluster đang vận hành, xóa service có sẵn hoặc mở firewall public.

## 10. Vòng đời cập nhật stack: deploy lại, rolling update và rollback



Lần chạy thứ hai của `docker stack deploy -c stack.yml swlab` **cập nhật** stack hiện có theo service specs, thay vì tạo container Compose mới theo một thư mục local. Thay đổi như image reference, environment, resources hoặc task template có thể khiến Swarm thay thế tasks.

### 10.1. Rolling update ở cấp service

Ví dụ:

~~~yaml
deploy:
  replicas: 4
  update_config:
    parallelism: 1
    delay: 10s
    monitor: 30s
    max_failure_ratio: 0
    failure_action: rollback
    order: stop-first
  rollback_config:
    parallelism: 1
    delay: 10s
    order: stop-first
~~~

Đây là cấu hình minh họa chính sách update; cần đặt bên trong **service** có image/other fields hợp lệ. `parallelism: 1` thay từng task theo đợt, `delay` chờ giữa các đợt; `monitor` quan sát lỗi trong khoảng cấu hình; `failure_action` quy định phản ứng khi update bị lỗi.

**Quan trọng:** Swarm service update chỉ bảo vệ tốt khi ứng dụng có health/readiness đúng, graceful shutdown và data/API schema tương thích. Scheduler không tự hiểu một task “Running” có phục vụ đúng business function hay không.

### 10.2. stop-first và start-first

| Thứ tự | Hành vi khái quát | Đánh đổi |
| --- | --- | --- |
| `stop-first` | Dừng task cũ rồi tạo task mới trong đợt update | Có thể giảm capacity tạm thời |
| `start-first` | Tạo task mới trước, sau đó dừng task cũ | Cần đủ capacity, lưu ý host-bound ports và stateful locks |

Nếu dùng `mode: host` cùng fixed published port và chỉ có một port trên node, `start-first` có thể gây conflict vì task mới/cũ cùng muốn bind. Với ingress routing mesh, service-level publish behavior khác nhưng vẫn phải kiểm tra tài nguyên và readiness.

### 10.3. Thay image bằng stack file thay vì service update thủ công

Khi CI phát hành version mới:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.4
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: rollback
~~~

Sau khi kiểm chứng registry image/digest, apply:

~~~bash
docker stack config -c stack.yml
docker stack deploy -c stack.yml mystack
docker stack ps mystack --no-trunc
docker service inspect --pretty mystack_api
~~~

Image/stack names trong ví dụ là placeholders. Đừng thay trực tiếp production `api` với tag chưa kiểm thử; cần backward-compatible database migrations, secrets/config versioning và rollback plan.

### 10.4. docker service update và rollback

Với service đã tồn tại, có thể quan sát hoặc thao tác:

~~~bash
docker service inspect --pretty swlab_web
docker service ps --no-trunc swlab_web
~~~

Khi update thất bại, Swarm có cơ chế rollback theo `update_config.failure_action: rollback` hoặc operator có thể dùng:

~~~bash
# CHỈ chạy khi được phép rollback service này và đã xác minh update history.
docker service rollback swlab_web
~~~

Rollback ở cấp service spec **không tự rollback database schema, data migrations, external side effects, secrets đã rotate hoặc image đã bị xóa khỏi registry**. Cần kết hợp deployment manifest lịch sử và quy trình phục hồi dữ liệu tương thích.

### 10.5. --prune của stack deploy có phạm vi cụ thể

~~~bash
# CẢNH BÁO: có thể xóa services không còn trong file hiện tại.
docker stack deploy --compose-file stack.yml --prune swlab
~~~

`--prune` ở **docker stack deploy** dọn **services không còn được tham chiếu bởi stack manifest**. Đây **không phải** `docker system prune` và cũng không phải lệnh xóa toàn bộ image/volume/cache.

**Bẫy:** nếu CI nạp **nhầm file Compose, override hoặc profiles**, một service đang vận hành có thể vắng khỏi manifest và bị `--prune` xóa. Hãy kiểm tra manifest đã merge, service inventory và owner trước khi bật cờ này trong pipeline production.

### 10.6. detach không có nghĩa rollout đã thành công

`docker stack deploy` mặc định có thể **trả quyền điều khiển trước khi services hoàn toàn hội tụ**. CLI có `--detach` theo Docker version để lựa chọn chờ/không chờ một phần trạng thái; dù cấu hình chờ, một thay đổi không có failure ngay vẫn có thể hỏng sau đó.

CI/CD nên theo dõi ít nhất:

1. `docker stack services` → desired/running replicas.
2. `docker stack ps --no-trunc` → task failures/rejections.
3. `docker service inspect` → image digest, update status, endpoint, resources.
4. `docker service logs`/central logging → app startup/health.
5. Một bài **smoke test từ client thật** và kiểm tra business function.

**Không coi “docker stack deploy exited 0” là “release đã thành công”.**

## 11. docker stack config, biến môi trường và nhiều tệp cấu hình

### 11.1. docker stack config là parser/renderer của stack

~~~bash
docker stack config --compose-file stack.yml
~~~

Lệnh đọc file, merge và nội suy các giá trị được hỗ trợ, sau đó xuất ra cấu hình stack đã xử lý. Đây là **bước kiểm tra quan trọng** nhưng không có nghĩa Docker đã thử pull image, mount volume hoặc schedule tasks.

Ví dụ với hai file:

~~~bash
docker stack config \
  --compose-file stack-base.yml \
  --compose-file stack-prod.yml
~~~

Thứ tự file và quy tắc merge ảnh hưởng giá trị cuối, tương tự khái niệm overrides nhưng theo **parser stack legacy**. Với một service, bạn nên kiểm tra image, replicas, network, ports, volumes và secrets sau merge; không chỉ nhìn YAML riêng từng file.

### 11.2. Không tự động nạp .env giống docker compose

Docker docs nêu rõ cơ chế substitution từ file `.env` tự động là **tính năng Docker Compose CLI**, không được hỗ trợ tự động bởi `docker stack deploy`.

Ví dụ:

~~~yaml
version: "3.8"
services:
  web:
    image: "nginx:${NGINX_TAG}"
    deploy:
      replicas: 2
~~~

Nếu file `.env` local có `NGINX_TAG=stable-alpine` nhưng biến **chưa được export vào environment của process chạy stack**, deploy có thể nhận chuỗi rỗng hoặc báo lỗi/không dùng tag mong muốn.

Trong shell POSIX, với giá trị **không nhạy cảm**:

~~~bash
export NGINX_TAG=stable-alpine
docker stack config -c stack.yml
docker stack deploy -c stack.yml swlab
~~~

Trong PowerShell phải dùng cách đặt environment variable tương ứng (`$env:NGINX_TAG = "stable-alpine"`). Không đưa secret thật vào biến nội suy rồi in output `stack config` ra terminal/log công khai. Trong CI, thiết kế nguồn biến được quản lý và validate **trước** khi gửi stack spec.

### 11.3. Phân biệt nội suy YAML và biến môi trường trong container

Một file có:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    environment:
      APP_MODE: "production"
      SERVICE_PORT: "8080"
~~~

sẽ cấp các biến này cho task container. Điều đó khác với `${IMAGE_TAG}` được stack CLI thay thế khi đọc YAML.

Nếu cấu hình cần password/token, ưu tiên **Swarm secrets** và ứng dụng đọc từ `/run/secrets/...` hoặc path cấu hình thích hợp, không đặt plaintext secret trong image, command args hoặc environment để thuận tiện.

### 11.4. Không double interpolate khi pipe

Docker CLI có thể nhận stdin cho Compose file:

~~~bash
docker stack deploy --compose-file - mystack
~~~

Khi có pipeline `docker stack config | docker stack deploy -c -`, nội suy có thể xảy ra **hai lần**, gây thay đổi các mẫu chứa ký hiệu `$` (ví dụ regex hoặc biến được dành cho application). Docker docs gợi ý dùng `--skip-interpolation` phù hợp khi pipe:

~~~bash
docker stack config -c stack.yml --skip-interpolation |
  docker stack deploy --compose-file - mystack
~~~

**Không dùng mẹo này mà bỏ qua validation:** biến cần nội suy có thể còn nguyên rồi được xử lý ở bước deploy, nên phải kiểm tra expected output và test với các trường `$` trong môi trường lab. Khi tập hợp file bằng tooling khác, tránh để bản YAML đã render bị nội suy lại không chủ đích.

### 11.5. Compose config không thay thế stack config

~~~bash
docker compose -f compose.yaml config
docker stack config -c stack.yml
~~~

Hai lệnh có thể:

- Sử dụng **schema khác nhau**.
- Nạp `.env` theo quy tắc khác nhau.
- Chuẩn hóa `ports`/`depends_on`/`deploy` khác nhau.
- Cho warning hoặc reject các keys khác nhau.

**Hãy lưu/capture warning của stack deploy**, đặc biệt `Ignoring unsupported options`. Nếu một option bảo mật hoặc dependency bị bỏ qua, pipeline phải **coi đó là vấn đề cần xử lý**, không coi deploy thành công là sự chấp thuận.

## 12. Chẩn đoán stack và services không hội tụ

### 12.1. Thứ tự quan sát nên bắt đầu từ service, không phải container ngẫu nhiên

~~~bash
docker stack services STACK_NAME
docker stack ps STACK_NAME --no-trunc
docker service ps --no-trunc STACK_NAME_SERVICE
docker service inspect --pretty STACK_NAME_SERVICE
docker node ls
~~~

Với Swarm, service có desired state; task có current state và error. Nếu service báo `0/3`, hãy xem tasks **Pending / Rejected / Failed / Starting / Shutdown** và node assignments. `docker ps` trên manager chỉ thấy containers **trên manager**, không hiển thị containers chạy trên worker nodes khác.

**Không kết luận “task không tồn tại” chỉ vì `docker ps` trên manager rỗng.**

### 12.2. Ma trận nguyên nhân và lệnh đầu tiên

| Triệu chứng | Giả thuyết đầu tiên | Bằng chứng |
| --- | --- | --- |
| `This node is not a swarm manager` | Đang ở worker/Engine không phải manager | `docker info`, context, role |
| `No such stack` | Sai tên stack hoặc context | `docker stack ls` |
| `Ignoring unsupported options: build` | Stack đang dựa vào Compose build | Build/push CI artifact; inspect service image |
| `No such image` | Worker node không pull được artifact | `service ps --no-trunc`, registry access |
| `pull access denied` | Registry private, auth thiếu/sai scope | Agent access, `--with-registry-auth` |
| `no matching manifest` | Image không có platform node | Image index, architecture |
| `0/3` tasks, lỗi no suitable node | Placement constraints, resource reservations | `node ls`, `service inspect` |
| `0/3` vì port conflict | Published host mode fixed port, placement | Endpoint port spec, node ports |
| `2/3` ổn, một task Restarting | App crash/health failure/resource | Task history, app logs, node metrics |
| Stack deploy okay nhưng không vào được HTTP | Ingress/firewall/listener/port mismatch | Published port, network, curl từ node |
| Service DNS không resolve | Task không cùng overlay, sai tên/alias | Networks/service spec |
| Database data “biến mất” sau move node | Local volume không được replicate | Node placement, driver/volume inventory |
| Secret file missing | Swarm secret chưa được cấp cho service | Service spec, secret inventory/permissions |
| Config thay file nhưng service chưa nhận | Config immutable, chưa đổi reference | Config name/version, service update |
| Update bị paused | Failure_action/healthcheck/task error | Service update status, task history |
| Rollback không phục hồi DB | Swarm rollback chỉ service spec | Migration/backup/restore plan |
| `stack rm` xong nhưng disk còn data | Volumes/images/registry không tự xóa | Docker volume/node inventories |

### 12.3. Node readiness, drain, placement constraints

~~~bash
docker node ls
docker node inspect --pretty NODE_NAME
docker service inspect --pretty SERVICE_NAME
~~~

Nếu node ở `Drain`, scheduler không đặt task mới lên node đó. Nếu resource reservations lớn hơn lượng capacity có thể schedule, task có thể Pending; nếu constraint yêu cầu `node.labels.storage == fast` mà không node nào có label, không có nơi hợp lệ để chạy.

**Không xóa placement constraints hoặc tăng replica vô hạn chỉ để đạt desired count**, nhất là với stateful services. Xác định **vì sao constraints được đặt** (data locality, CPU architecture, security zones, hardware).

### 12.4. Tasks lỗi do image không pull được

Ví dụ:

~~~text
swlab_web.2   Rejected   "No such image: example/api:dev"
~~~

Hướng điều tra:

1. Image reference có trỏ registry hợp lệ không?
2. Có được push từ CI không? Tag có tồn tại không?
3. Node được schedule có network/TLS/CA đúng tới registry không?
4. Private image có auth/token còn hạn, scope read không?
5. Image có manifest cho node's OS/architecture không?
6. Deploy pipeline có sử dụng image ID/digest dự kiến không?

**Đừng docker build trên một worker node thủ công rồi coi đã sửa cluster.** Cần publish artifact có thể pull và quản lý release nhất quán.

### 12.5. Logs của task chạy trên node khác

~~~bash
docker service logs --timestamps --tail 100 swlab_web
docker service ps --no-trunc swlab_web
~~~

Nếu service logs không khả dụng do logging driver, dùng central logging hoặc truy cập node cụ thể qua quy trình quản trị và xem đúng task container. Không tự mở SSH root tới tất cả nodes hay mount Docker socket vào một task chỉ để đọc logs.

**Nên có:** service ID, task ID, node ID, image digest, deployment version trong logs/monitoring. Task có thể bị thay thế, nên logs chỉ theo container name sinh tự động là khó truy vết.

### 12.6. Debug overlay khi service report Running nhưng request thất bại

Trình tự hợp lý:

~~~text
service spec port target/published/mode?
  -> app container listening correct interface?
  -> overlay endpoint / service DNS?
  -> ingress routing mesh?
  -> firewall/security group/NAT across nodes?
  -> TLS/LB/proxy/HTTP application behavior?
~~~

Đặc biệt với traffic giữa nodes, kiểm tra các cổng cluster (2377, 7946, 4789) **chỉ trong các mạng tin cậy**, và MTU/VXLAN behavior nếu gặp timeout có kích thước packet lớn. Không tắt iptables hoặc mở UDP 4789 Internet-wide để chữa lỗi.

### 12.7. “Service Running” không chứng minh business-ready

Một HTTP server có thể đã bind port nhưng đang trả `503` vì DB migration chưa xong. Một worker có thể in “started” nhưng không xử lý queue messages. Swarm scheduler quản lý task lifecycle theo signals/health policies, không tự đánh giá correctness của từng business operation.

Sau deploy cần thêm:

- Application health/readiness probe có ý nghĩa.
- Request smoke test hoặc enqueue/consume job thử.
- Logs/errors/latency và circuit breaker metrics.
- Xác nhận DB schema/config/secret đã đúng.
- Kiểm tra thực tế ở đường truy cập của users, không chỉ loopback trên manager.

## 13. Điều gì thật sự được áp dụng từ deploy trong stack?

### 13.1. replicas và mode

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    deploy:
      mode: replicated
      replicas: 3
~~~

Với `replicated`, Swarm cố duy trì số task replicas được yêu cầu, chịu placement constraints/resources. Với `global`, Swarm cố chạy **một task trên mỗi node đủ điều kiện**, thích hợp một số agents/collectors. Đừng đặt `replicas` cùng `mode: global` rồi kỳ vọng một số lượng cố định; đây là hai ý nghĩa mode khác nhau.

### 13.2. Placement: constraints và preferences

Ví dụ:

~~~yaml
deploy:
  placement:
    constraints:
      - node.role == worker
      - node.labels.zone == internal
    preferences:
      - spread: node.labels.rack
~~~

`constraints` giới hạn nodes hợp lệ; `preferences` chỉ là ưu tiên phân tán khi vẫn đáp ứng constraints/capacity. Nếu single-node lab node vừa manager vừa worker tasks mà có constraint `node.role == worker`, service có thể **không schedule**, vì node có **role manager** dù nó cũng có khả năng chạy tasks.

Với production, labels nên được cấp bằng quản trị Swarm có audit, không dựa vào tên host không kiểm soát. Nếu thiếu node hợp lệ, báo Pending/0 replicas là kết quả đúng của scheduler, không phải lỗi YAML.

### 13.3. Resource reservations khác limits

~~~yaml
deploy:
  resources:
    reservations:
      cpus: "0.25"
      memory: 128M
    limits:
      cpus: "1.00"
      memory: 512M
~~~

**Reservations** giúp scheduler tính khả năng phân bố tasks; **limits** giới hạn tài nguyên runtime. Nếu một node có đủ RAM trống thực tế nhưng reservations đã vượt capacity schedulable, task vẫn có thể Pending. Nếu task chạy vượt memory limit, kernel có thể OOM kill, gây restart/replacement.

Đừng dùng `mem_limit`/`cpus` của một file Compose V2 làm thay cho `deploy.resources` mà không xác minh Swarm service spec. Trong multi-node, CPU/memory capacity và trạng thái từng node đều phải được tính đến.

### 13.4. Restart policy và healthcheck

~~~yaml
deploy:
  restart_policy:
    condition: on-failure
    delay: 5s
    max_attempts: 5
    window: 60s
~~~

Swarm có thể khởi tạo tasks thay thế nếu process lỗi theo policy. Nhưng một application bị sai secret, entrypoint hoặc schema có thể thất bại **có hệ thống** trên mọi node. Restart không thay thế root-cause analysis và có thể làm đầy logs, đốt registry quotas hoặc flood DB bằng connections.

**Healthcheck cần kiểm tra chức năng có ý nghĩa**. Một probe chỉ chạy `true` không phát hiện app deadlock; một probe dùng `curl` trong distroless image không có curl sẽ báo unhealthy sai. Với task có healthcheck thất bại, Swarm có thể thay task; hành vi cụ thể cần được thử theo service spec/version, đừng chỉ nhìn container `docker ps`.

### 13.5. Update/rollback và application-level compatibility

Swarm hỗ trợ rolling update/rollback, nhưng có những thứ nó **không thể đảo ngược tự động**:

- Database migrations gây breaking change.
- Side effects của job đã xử lý.
- Secrets/credentials đã rotation ở hệ thống ngoài.
- Một queue payload format mới mà old workers không hiểu.
- Files đã bị user ghi vào named local volume trên node khác.
- Image artifact đã bị registry GC và không thể pull bản cũ.

Cần thiết kế **expand–migrate–contract** hoặc backward compatibility cho schema/payload, có backup và giữ artifact cũ theo policy.

## 14. Từ Compose dev sang Swarm stack: quy trình migration có kiểm soát

Không đơn giản đổi lệnh `docker compose up -d` thành `docker stack deploy`. Hãy chuyển theo các lớp:

### Bước 1 — Kiểm kê Compose hiện tại

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml images
docker compose -f compose.yaml ps -a
~~~

Kiểm kê:

- Services, image/build context, commands/entrypoints.
- Network, host binding, DNS, ports.
- Named/bind/anonymous volumes và data criticality.
- `depends_on`/healthcheck/readiness.
- Environment, `.env`, secrets/config.
- Profiles, dev watch, bind-mounted source code.
- Restart/scale/resources/placement.
- Các external integrations, log pipelines và backup procedures.

**Không sao chép toàn bộ `docker compose config` vào ticket công khai nếu output có secrets.**

### Bước 2 — Chia fields thành ba nhóm

| Nhóm | Ví dụ | Hành động |
| --- | --- | --- |
| **Giữ trong stack** | `image`, `deploy`, overlay `networks`, supported `ports`, secrets/configs | Chuyển sang legacy v3 syntax phù hợp và validate |
| **Chuyển ra CI/build** | `build`, `develop.watch`, source bind mounts cho dev | Build/push immutable images trước deploy |
| **Thiết kế lại** | `depends_on`, fixed container name, local volumes, localhost bind, profile activation | Startup retry, service discovery, storage strategy, security policy |

**Ví dụ:** “ứng dụng phụ thuộc vào DB” không nên trở thành “có `depends_on` trong stack”; phải trở thành logic retry/reconnect, liveness/readiness, migration gates và storage HA/backup.

### Bước 3 — Thiết kế image/registry

1. Build final runtime image bằng Dockerfile/BuildKit/multi-stage.
2. Chạy tests/smoke tests, quét CVE/SBOM, xác minh user/permissions.
3. Publish image vào registry mà các nodes có thể pull.
4. Ghi image digest/platform, version provenance và credential model.
5. Test image pull trên node điển hình hoặc CI environment cùng network/OS.

### Bước 4 — Thiết kế network và access

1. Chọn overlay networks cho frontend/backend.
2. Quyết định ports nào được publish, qua ingress hay host.
3. Đặt firewall/cloud security groups/load balancer phù hợp.
4. Xác định DNS/service discovery và TLS/egress restrictions.
5. Kiểm thử từ client ngoài cluster và container bên trong cluster.

### Bước 5 — Thiết kế state và secrets

1. Xác định dữ liệu trong named/bind volumes hiện tại.
2. Chọn HA storage/DB managed/placement policy đúng.
3. Backup và thử restore **trước khi cutover**.
4. Tạo/rotate Swarm secrets/configs với versioning và access control.
5. Kiểm tra chạy non-root, mount permissions, read-only paths phù hợp.

### Bước 6 — Tạo stack file riêng

Sử dụng legacy Compose v3 được Docker stack parser chấp nhận; ưu tiên tệp đặt tên rõ như `stack.yml`. Không để `build`, `profiles`, `container_name` hoặc các lời hứa health gate Compose-only ở vị trí có thể gây hiểu nhầm.

### Bước 7 — Validate, deploy staging và thử sự cố

~~~bash
docker stack config -c stack.yml
docker stack deploy -c stack.yml stagingapp
docker stack services stagingapp
docker stack ps stagingapp --no-trunc
~~~

Trong staging/lab được phép, kiểm tra:

- Scale/placement và node failure theo test plan.
- Secret/config rotation.
- Registry outage/pull failures.
- App không bắt đầu khi dependency unavailable và cơ chế retry.
- Routing mesh, published port/failover.
- Storage data consistency và backup/restore.
- Update/rollback, khả năng phục vụ traffic, application shutdown.

### Bước 8 — Deploy production theo digest và theo dõi

Có approval, maintenance/rollback plan và giám sát. Không xem `docker stack deploy` thành công là toàn bộ test. Kiểm tra image/spec, desired/running replicas, app readiness, logs, data integrity, metrics và users' path.

### Bước 9 — Ghi lại những chỗ Compose không còn tương đương

Ví dụ hồ sơ cutover:

~~~text
Compose field / local behavior:
Stack replacement / omission:
Reason:
Verification evidence:
Operational owner:
Rollback path:
Remaining risk:
~~~

Khi có một field bị ignore (đặc biệt liên quan bảo mật, health, storage), cần đưa vào issue và xử lý, không coi “stack up” là đã hoàn tất migration.

## 15. Các tình huống lỗi thường gặp khi chuyển Compose sang Stack

### Ca 1 — Deploy không báo lỗi nhưng image chưa được build

**Cấu hình ban đầu:**

~~~yaml
services:
  api:
    build: .
    image: myapi:dev
~~~

**Triệu chứng:** `docker compose up --build` chạy tốt trên laptop; `docker stack deploy` in `Ignoring unsupported options: build`, service `0/1` và task không pull được `myapi:dev`.

**Nguyên nhân:** stack deploy **không build**, worker nodes không chia sẻ local image store.

**Sửa:** build trong CI, push `registry.example.com/team/myapi:<version>`, pin digest/version, bảo đảm worker nodes có quyền pull và kiến trúc tương ứng. Không copy tar image thủ công lên từng node như chính sách phát hành chuẩn.

### Ca 2 — API start trước DB dù có depends_on

**Triệu chứng:** API tasks liên tục `Rejected/Failed` hoặc app exit vì `Connection refused`. File stack vẫn có:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

**Nguyên nhân:** không thể lấy cơ chế dependency health gating của Compose V2 làm hợp đồng cho Swarm stack.

**Sửa:** tách migration/init jobs khỏi web replicas, có bounded retry/backoff và reconnect, giữ healthcheck cho health của DB/API. Với DB stateful, thêm storage strategy/backup/leader election cần thiết chứ không chỉ chờ port TCP.

### Ca 3 — Định danh container_name cố định làm automation hỏng

**Triệu chứng:** CI script chạy `docker exec fixed-api ...` sau `docker stack deploy` và báo không có container đó.

**Nguyên nhân:** Swarm tạo tasks/containers với IDs và names do orchestrator quản lý, không giữ một fixed container name cho mọi replica.

**Sửa:** dùng service/task inventory, exec có kiểm soát trên node chứa task khi cần debug hoặc dùng one-off job service; application nên giao tiếp qua DNS service name.

### Ca 4 — Đặt 127.0.0.1:18088 trong Compose nhưng stack mở service port

**Triệu chứng:** kỹ sư nghĩ published port chỉ accessible từ localhost trên manager, trong khi các nodes có thể nhận request tới published port theo routing mesh.

**Nguyên nhân:** đang áp mô hình host IP binding của Compose container cho **Swarm published service port**.

**Sửa:** thiết kế ingress/host modes rõ, đặt firewall và external LB theo trust boundary, kiểm thử từ clients không tin cậy; không dựa vào `127.0.0.1` field để hạn chế service ingress.

### Ca 5 — Replica lên node khác và database “mất dữ liệu”

**Triệu chứng:** stack service database `1/1` Running, nhưng data/tables bỗng trống sau node maintenance.

**Nguyên nhân có thể:** service dùng `driver: local` volume và reschedule sang node khác; node mới có **volume local khác** cùng tên logic nhưng không có dữ liệu cũ.

**Sửa:** dừng xử lý dữ liệu thêm nếu nghi ngờ split-brain/mất consistency, xác định node/volume thật và khôi phục từ nguồn bền. Thiết kế managed DB/shared storage/replication hoặc placement policy theo ứng dụng; có backup/restore drills.

**Không** dùng `docker volume prune -a` để “dọn volume cũ” trong khi điều tra.

### Ca 6 — 0/3 tasks vì constraints

**Cấu hình:**

~~~yaml
deploy:
  replicas: 3
  placement:
    constraints:
      - node.labels.zone == eu-west
~~~

**Triệu chứng:** Swarm scheduler báo không node phù hợp, dù cluster có nhiều nodes.

**Nguyên nhân:** không node nào mang `zone=eu-west` hoặc capacity/availability không đạt.

**Sửa:** kiểm tra `docker node ls`, `docker node inspect`, labels, reservations/limits và security/data locality. Nếu constraint là chính sách phân vùng dữ liệu, **không bỏ** constraint để làm replicas chuyển xanh bằng mọi giá.

### Ca 7 — Port mode host cố định cản tăng replicas trên một node

**Cấu hình:**

~~~yaml
ports:
  - target: 80
    published: 18089
    mode: host
deploy:
  replicas: 3
~~~

**Triệu chứng:** trên single-node Swarm, chỉ một task có thể bind port 18089; các tasks khác Pending/Rejected hoặc không đạt desired state.

**Nguyên nhân:** host mode với fixed port tạo tranh chấp trực tiếp trên cùng node.

**Sửa:** dùng ingress routing mesh nếu phù hợp, hoặc chạy tasks trên đủ nodes với port bindings tương thích/external LB; không scale vô hạn trên một host khi tài nguyên/port không đủ.

### Ca 8 — Chưa có secret mới vì tên object không đổi

**Triệu chứng:** file `db-password.txt` trên máy manager đã được sửa, `docker stack deploy` lại nhưng task vẫn dùng credential cũ hoặc báo lỗi object/config.

**Nguyên nhân:** Swarm secret/config objects là immutable; thay file nguồn **không đồng nghĩa** nội dung object đang được tasks mount đã đổi.

**Sửa:** tạo `app_db_password_v2`, cập nhật stack reference sang v2, rollout và xác minh app hoạt động với credential mới; revoke v1 theo lịch rotation sau khi không còn dùng. Không ghi credential vào log để tự kiểm tra.

### Ca 9 — Image tag đã thay nhưng task vẫn chạy bản cũ

**Triệu chứng:** developer push một tag lại, chạy deploy, application behavior không như version vừa build.

**Nguyên nhân khả dĩ:** tag mutation, digest resolution/cache, registry propagation, build/push sai architecture hoặc rollback tasks.

**Sửa:** ghi digest cụ thể trong manifest, kiểm tra `docker service inspect`, từng task image và registry index; quản lý release có immutable artifacts và audit trail. Không chỉ chạy `docker restart` trên một task container; service scheduler sẽ tạo lại theo spec cũ nếu desired image chưa đổi.

### Ca 10 — Service 2/2 nhưng HTTP 502

**Triệu chứng:** Nginx/ingress proxy trả 502 dù `docker stack services` báo đủ replicas.

**Nguyên nhân có thể:** app lắng nghe loopback, target port sai, DNS overlay lỗi, TLS/hostname không khớp, backend chưa business-ready hoặc external LB route sai.

**Sửa:** đọc endpoint spec, task logs, healthcheck, service DNS/network, thử HTTP/TCP từ điểm phù hợp, điều tra firewall/overlay/MTU. Đừng tự expose thêm DB/metrics ports ra Internet để “thử xem có vào được không”.

### Ca 11 — docker compose config hợp lệ nhưng stack parser bỏ field

**Triệu chứng:** Compose local parse thành công, CI triển khai Swarm nhưng một số services hoặc behavior khác dự kiến.

**Nguyên nhân:** Compose Specification V2 và legacy stack v3 có phạm vi hỗ trợ khác; `docker compose config` **không** là validation cuối cho stack.

**Sửa:** dùng `docker stack config`, xem warnings khi deploy, đối chiếu `docker service inspect` và kiểm thử chức năng; tổ chức separate stack file/audit compatibility.

### Ca 12 — Running tasks khác kỳ vọng sau khi service scale thủ công

**Triệu chứng:** `docker service scale mystack_api=5` từng đạt `5/5`; sau khi CI deploy lại từ stack file, nó trở về `3/3`.

**Nguyên nhân:** manifest của stack vẫn ghi `deploy.replicas: 3` và lần deploy sau reconcile desired state về 3.

**Sửa:** quản lý desired replicas trong source of truth (Git/CI) và kiểm soát canary/autoscaling workflow nếu có. Không xem CLI manual scaling là cấu hình vĩnh viễn khi pipeline tiếp tục deploy.

### Ca 13 — docker stack rm đã chạy nhưng volume vẫn chứa dữ liệu

**Triệu chứng:** services và networks biến mất, nhưng trên một hoặc nhiều nodes vẫn có named volumes/data.

**Nguyên nhân:** Swarm stack removal không tự xóa mọi dữ liệu bền. Volumes có lifecycle riêng, đặc biệt với local driver từng node.

**Sửa:** inventory volumes theo node/driver/owner, backup và decommission có phê duyệt. Đừng chạy `docker system prune -a --volumes`/`docker volume prune --all` để ép “dọn sạch” một cluster đang dùng chung.

### Ca 14 — Update bị pause do một task mới liên tục thất bại

**Triệu chứng:** rollout không đạt đủ replicas, `docker service inspect` cho thấy update status bị `paused`; task mới báo `exec format error` hoặc không đủ memory.

**Nguyên nhân:** failure_action/policy dừng rollout để hạn chế lỗi lan rộng. Không có gì sai ở cơ chế pause; vấn đề nằm ở artifact, platform, resources hoặc ứng dụng mới.

**Sửa:** xem `docker service ps --no-trunc`, image digest/platform, memory/health logs; rollback nếu cần rồi sửa CI/test trước khi deploy lại. Không chuyển `failure_action` thành `continue` chỉ để dashboard hết màu đỏ.

## 16. Security và operational guardrails khi deploy stack

### 16.1. Quyền manager và Docker API

Người có quyền quản trị Docker Swarm manager có thể tạo services, gắn volumes và cấp secrets theo quyền được cấu hình. Đây là quyền nhạy cảm có thể ảnh hưởng toàn cluster.

- Không mount `/var/run/docker.sock` vào app container chỉ để chạy `docker stack deploy` từ trong workload.
- Dùng CI runner/identity được kiểm soát, credentials có hạn và được audit.
- Không đăng manager join token hoặc `docker swarm join-token manager` output lên ticket/log công khai.
- Bảo vệ Swarm CA/certificates, thực hiện rotation/backup theo hướng dẫn chính thức.

### 16.2. Network không an toàn chỉ vì overlay

Overlay service DNS giải quyết connectivity nhưng không thay thế:

- Network segmentation giữa frontend/backend.
- TLS ở các trust boundaries.
- Firewall giới hạn management, gossip và VXLAN ports.
- Kiểm tra published service port trên mọi node.
- Policy ingress/egress cho secrets/DB/admin APIs.

Đặc biệt, **routing mesh ingress** giúp service accessible trên nhiều nodes, nhưng có thể tạo **exposure rộng hơn** mong đợi nếu người triển khai quen kiểu `127.0.0.1:...` của Compose local.

### 16.3. Secrets, configs và image chain of trust

- Secret chỉ dành cho service tasks được cấp, không copy vào Dockerfile hoặc image layers.
- Config không nhạy cảm, không dùng làm kho mật khẩu.
- Private registry auth phải được cấp qua kênh được kiểm soát, rotate khi cần.
- Image nên được scan/SBOM/provenance và pin theo digest; tasks cần chạy đúng architecture.
- Không coi `--with-registry-auth` là một công cụ xác minh chữ ký/image integrity.

### 16.4. Least privilege và resource limits

Swarm có thể truyền user/capabilities và runtime settings theo supported service spec, nhưng **không giả định mọi field Compose local về privileges/kernel settings đều được stack parser áp dụng**. Nếu policy yêu cầu non-root, filesystem read-only, cap drops hoặc seccomp, phải verify **service spec và task container thực tế**, dùng hạ tầng/container image phù hợp.

Resource reservations giúp scheduler tránh oversubscription trên giấy tờ; limits góp phần cô lập tác động. Nhưng resource configs không thay thế đánh giá workload peak, OOM behavior và bandwidth/storage throughput.

### 16.5. Một node lab không phải cluster production HA

Một manager duy nhất không có quorum dự phòng. Hai replicas chạy trên cùng host có thể cùng chết vì host failure. Một local volume không có data replication. Các bài lab Swarm cần được hiểu là **học semantics orchestrator**, không chứng minh hệ thống đã có RTO/RPO hay SLO production.

### 16.6. Logging, metrics và incident response

Theo dõi đồng thời:

- Desired/running replicas, task restarts/failed attempts.
- Node availability, manager quorum và resource capacity.
- Container/Service health và application response.
- Registry pull errors, digest/platform mismatches.
- Overlay connectivity, ingress requests và LB health.
- Secret/config version, deployment update status.
- DB/storage integrity, backup/restore và replica state.

Khi có sự cố, giữ task history, service inspect output (đã che thông tin nhạy cảm) và deployment change log. **Không thực hiện `stack rm` hoặc `system prune` trước khi thu thập bằng chứng** nếu chưa có quyết định incident/rollback.

## 17. Bài tập thực hành và tình huống thiết kế

### Bài A — Phân biệt lệnh Compose và Stack

Một developer chạy:

~~~bash
docker compose -f compose.yaml up --build -d
~~~

trên manager của một Swarm ba nodes, rồi tuyên bố app đã được scale trên cả ba nodes.

Hãy trả lời:

1. Vì sao câu nói trên **không đúng** chỉ vì Docker Engine đang swarm mode?
2. Containers của Compose chạy trên node nào?
3. Cần dùng lệnh nào để tạo Swarm services/tasks từ một legacy v3 stack file?
4. Cần xác định quyền gì và node role nào để chạy lệnh đó?
5. Sau deploy, lệnh nào cho biết số replicas và nodes của từng task?

### Bài B — Sửa Compose file có năm giới hạn

File local:

~~~yaml
services:
  api:
    build: .
    container_name: my-api
    profiles: ["prod"]
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:17
    volumes:
      - ./pgdata:/var/lib/postgresql/data
~~~

**Yêu cầu:** không triển khai tệp này nguyên trạng. Hãy mô tả ít nhất **sáu điều** phải thay đổi trước khi vận hành đa node Swarm:

1. Chuyển build/push sang CI và pin image digest.
2. Thay `container_name` bằng service discovery/task identity.
3. Thiết kế ingress exposure và port publishing đúng, có firewall.
4. Thay `depends_on` bằng readiness/retry/init migration strategy.
5. Dùng `deploy.restart_policy` và `deploy.replicas`/resources.
6. Thiết kế volume/database storage/backup/placement cho multi-node.
7. Không dựa vào `profiles` activation để kiểm soát service production.
8. Dùng secret store thay vì plaintext DB password.

Viết bảng “Compose behavior → Swarm replacement → bằng chứng kiểm tra” cho từng lựa chọn.

### Bài C — Thực hành stack hai services trên single-node Swarm

Theo phần 9, thực hiện trên **Engine lab biệt lập**:

1. Xác minh context, manager role và cổng 18088 được phép.
2. Tạo `stack.yml` chứa Nginx `web` với hai replicas và Alpine `worker` một replica.
3. Chạy `docker stack config -c stack.yml` và kiểm tra output.
4. Chạy `docker stack deploy -c stack.yml swlab`.
5. Dùng `stack services`/`stack ps`/`service inspect`/`service logs` xác minh 2/2 và 1/1, task placement.
6. Nếu có quyền truy cập ingress theo policy, thử HTTP trên published port.
7. Scale web lên 3, deploy lại từ manifest với `replicas: 2` và giải thích vì sao state quay về 2.
8. Gỡ bằng `docker stack rm swlab` và xác minh services/networks được dọn.

**Không** xóa/rời Swarm đang được các ứng dụng khác sử dụng; không chạy global prune.

### Bài D — Tính đúng phạm vi port publish

Giả sử Swarm có ba nodes A, B, C; hai web tasks chạy ở A và C. Stack khai báo:

~~~yaml
ports:
  - target: 80
    published: 18088
    protocol: tcp
    mode: ingress
~~~

Hãy trả lời:

- Client gửi request đến B:18088 có thể được phục vụ không, vì sao?
- Routing mesh cần điều kiện network/firewall nào?
- Điều gì thay đổi nếu chuyển `mode: host`?
- Nếu published host port cố định, ba replicas trên cùng node có thể cùng bind không?
- Vì sao một port chỉ cần mở ở `127.0.0.1` trên local Compose chưa đủ để mô tả exposure Swarm?
- Nêu các phép thử ingress/egress không làm lộ dịch vụ lab ra Internet.

### Bài E — Database single replica bị reschedule

Swarm chạy service DB một replica với `local` named volume. Task cũ ở Node A, sau failure scheduler tạo task mới ở Node B.

1. Swarm có tự chuyển dữ liệu volume sang B không?
2. Vì sao service `1/1` Running vẫn có thể không có dữ liệu cũ?
3. Khi phát hiện, cần làm gì để **tránh ghi tiếp lên DB trống** nếu có nguy cơ inconsistency?
4. Placement constraints giúp được điều gì và **không** giúp điều gì?
5. Chọn giữa managed DB, shared volume plugin hoặc replication cluster theo RPO/RTO giả định.
6. Nêu backup/restore drill và split-brain precautions cần có.

### Bài F — Image registry và platform

Một image build trên laptop Arm và được gắn tag `myapp:dev`. Swarm có ba worker `linux/amd64` nodes.

1. Tại sao `docker stack deploy` trên manager có thể tạo service nhưng không chạy được task?
2. Phân biệt lỗi `No such image` với `no matching manifest` và `exec format error`.
3. Buildx `--platform` và OCI manifest index hỗ trợ cách nào?
4. Tại sao cần publish image vào registry các workers pull được?
5. Khi registry private, `--with-registry-auth` giải quyết phần nào? Điều gì vẫn cần kiểm tra?
6. Vì sao nên lưu digest thay vì chỉ mutable tag?

### Bài G — Secrets và cấu hình không tự cập nhật

Secret `db_password_v1` đang được stack dùng; operator thay file nguồn `db-password.txt` rồi redeploy, nhưng application vẫn thấy giá trị cũ.

1. Swarm secret có được chỉnh sửa in place không?
2. Quy trình tạo `db_password_v2`, thay reference và rollout an toàn gồm những bước nào?
3. Khi nào có thể xóa secret v1?
4. Vì sao không nên kiểm tra bằng cách `cat /run/secrets/...` vào CI log?
5. Phân biệt secrets với configs về độ nhạy cảm và storage semantics.
6. Nếu service dùng UID không phải root, cần kiểm tra quyền file/mount thế nào?

### Bài H — Rolling update thất bại

Một service có 4 replicas, config:

~~~yaml
deploy:
  update_config:
    parallelism: 1
    delay: 5s
    monitor: 20s
    failure_action: pause
~~~

Image mới gặp lỗi `permission denied` khi chạy entrypoint:

1. Swarm có thể thay bao nhiêu tasks trong một đợt?
2. Tại sao rollout có thể bị `paused`?
3. Lệnh nào cho biết task lỗi thực tế và image digest?
4. Khi nào cân nhắc rollback, khi nào sửa artifact rồi redeploy?
5. Thay `failure_action: continue` có chữa root cause không?
6. Rollback service image có tự rollback database migration không?

### Bài I — Kiểm tra file Compose V2 trước khi đưa vào stack

Một pipeline gọi:

~~~bash
docker compose -f compose.yaml config
docker stack deploy --compose-file compose.yaml prod
~~~

và chỉ kiểm tra exit code của lệnh cuối.

1. Vì sao `docker compose config` hợp lệ chưa đủ?
2. Cần thay bằng/làm thêm `docker stack config` như thế nào?
3. Cần xử lý warning `Ignoring unsupported options` ra sao?
4. Trong trường hợp nào `--prune` có thể xóa nhầm service khi nạp thiếu override file?
5. Vì sao phải so sánh service inspect spec và task actual state?
6. Khi dùng `docker stack config | docker stack deploy -c -`, rủi ro double interpolation là gì?

### Bài J — Viết kế hoạch migration có downtime thấp

Một ứng dụng có `api` (public), `worker` (queue consumer) và `db` (stateful), đang chạy bằng Compose local với bind-mounted files.

Hãy lập một kế hoạch gồm:

- Build/push immutable images, multi-platform compatibility.
- Cấu hình stack legacy v3 và lệnh validation.
- Chuyển DB/volume dữ liệu sang storage bền phù hợp, có backup/restore drill.
- Thiết kế Swarm secrets/configs và rotation.
- Ingress, internal overlay networks, load balancer/firewall.
- CPU/RAM resource reservations, replicas và placement.
- Startup/reconnect/queue idempotency khi service tasks thay đổi.
- Rolling update, health/readiness, rollback/cutover.
- Monitoring của image digest, task errors, service readiness và data integrity.
- Xác định rõ điều kiện **không được cắt traffic sang cluster mới**.

**Tiêu chí:** bảng kế hoạch phải chỉ ra ranh giới giữa **Swarm scheduler quản lý process/tasks** và **hệ thống lưu trữ/ứng dụng chịu trách nhiệm correctness của dữ liệu nghiệp vụ**.

### Bài K — Policy bảo mật cho một cluster nhiều nodes

Một đội muốn “triển khai nhanh” bằng cách:

~~~text
Mở 2377/7946/4789 ra Internet
Publish PostgreSQL 5432 trên mọi node
Dùng latest cho image
Gắn Docker socket vào API container
Lưu DB_PASSWORD trong environment
Chạy volume local và không backup
~~~

Hãy phân loại từng đề xuất là **không nên chấp nhận** hoặc cần thay đổi, cùng lý do kỹ thuật và phương án an toàn:

1. Phạm vi cluster control/overlay ports.
2. Network exposure của database.
3. Immutable image/digest, registry authentication.
4. Quyền quản trị Docker API.
5. Secret injection.
6. Storage replication/backup/restore và placement.

### Bài L — Sự cố production sau một lần deploy

Timeline giả định:

~~~text
10:00  CI build image v2 ở amd64; push tag v2
10:03  stack deploy v2 báo exit 0
10:04  service api có 2/3 tasks
10:05  task thứ ba ở arm64 node: no matching manifest
10:08  API ngoài load balancer trả lỗi 502 từng phần
10:10  CI báo release thành công
~~~

Hãy tạo incident note:

1. CI đã kiểm tra thiếu điều kiện nào?
2. Image có hỗ trợ đủ platforms của scheduler không?
3. Task history và service inspect giúp xác định gì?
4. Cần chặn hoặc rollback release theo ngưỡng nào?
5. Sau sửa, cần test gì với arm64 image và ingress path?
6. Làm thế nào ngăn CI chỉ dựa vào exit code của stack deploy?
7. Bằng chứng nào chứng minh mọi replicas đã dùng digest thích hợp và thật sự phục vụ?

## 18. Checklist trước, trong và sau khi triển khai stack

| Hạng mục | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Docker context | CLI đang điều khiển Engine/cluster nào? | `docker context show` |
| Manager | Người triển khai có kết nối tới manager hợp lệ? | `docker info`/`docker node ls` |
| Quorum | Manager health/backup/consensus có phù hợp? | Cluster operations runbook |
| Schema | File có đúng legacy Compose v3 không? | `docker stack config` |
| Unsupported keys | Có `build`/`depends_on`/`profiles` bị ignore? | Parser/deploy warnings reviewed |
| Image | Đã build/push trước deploy? | CI build/push receipt |
| Digest/platform | Mọi node phù hợp có thể pull được manifest? | Registry index/digest/platform test |
| Registry auth | Private registry credential/CA/TLS đúng? | Pull test, secret/access audit |
| Source of truth | Manifest lưu version/replicas/constraints? | Git review, release artifact |
| Service mode | `replicated`/`global` đúng nghiệp vụ? | Service spec |
| Placement | Labels, node roles và constraints hợp lệ? | `node ls`/`node inspect` |
| Resources | Reservations/limits đúng capacity? | Node capacity/service inspect |
| Ports | Ingress/host mode và exposure đúng? | Ports spec/firewall/LB test |
| Overlay | Nodes có thông mạng cluster ports an toàn? | Network/security policy test |
| DNS | App dùng service discovery thay hardcoded task IP? | App config/connection tests |
| Dependencies | Không dựa vào Compose `depends_on` làm gate? | Retry/readiness design |
| Health | Healthcheck có ý nghĩa cho workload? | Probe logs/smoke tests |
| Volumes | Có dùng local volume sai cho stateful rescheduling? | Storage architecture review |
| Backup | Database/queue/uploads có restore drill? | Restore report |
| Secrets | Không có credentials plaintext trong image/spec/log? | Secret manager/Swarm secret inventory |
| Configs | Config versioning/immutability được xử lý? | Config reference/rotation plan |
| Update | Parallelism/delay/failure_action/rollback hợp lệ? | `deploy.update_config` |
| Application | App chịu được task replacement/SIGTERM? | Shutdown and retry tests |
| Deployment | Deploy CLI không chỉ exit 0; tasks đã hội tụ? | `stack services`/`stack ps` |
| Logging | Có đọc được task logs đúng driver? | Central logs/`service logs` |
| Endpoint | Có smoke test từ đúng user path? | HTTP/queue transaction checks |
| Data correctness | Business data/DB schema có nguyên vẹn? | DB checks/integrity |
| Rollback | Artifact cũ và schema compatible còn không? | Registry/backup/rollback drill |
| Cleanup | `stack rm` không vô ý xóa stateful data? | Decommission/backup approval |
| Audit | Có người chịu trách nhiệm và evidence release? | Change record |

## 19. Bảng ghi nhớ ngắn

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| `docker compose up` trên Swarm manager tự rải containers trên cluster | **Sai** | Compose làm việc với Engine được kết nối, không schedule service Swarm |
| `docker stack deploy` có thể chạy trên worker node thường | **Sai** | Stack là cluster management command trên manager |
| `docker stack deploy` tự build khi có `build: .` | **Sai** | Cần build/push trước; field có thể bị ignore |
| Compose Specification V2 hoàn toàn tương thích legacy stack v3 | **Sai** | Parser và features khác nhau |
| Chỉ thêm `version: "3.8"` biến mọi Compose V2 feature thành Swarm feature | **Sai** | Phải loại bỏ/thiết kế lại unsupported fields |
| `depends_on: condition: service_healthy` là gate startup của Swarm | **Sai** | Không tương đương; app cần readiness/retry |
| Swarm service có thể có nhiều tasks trên nhiều nodes | **Đúng** | Scheduler reconcile desired state |
| Container name cố định thích hợp cho service có nhiều replicas | **Sai** | Dùng service DNS và task identity |
| Swarm ingress published port có thể được route từ node không chạy task | **Đúng** | Routing mesh theo network/firewall |
| `mode: host` fixed published port không ảnh hưởng scale | **Sai** | Tranh chấp port trên cùng node |
| Local named volume được Swarm tự replicate giữa nodes | **Sai** | Local volume là storage theo node |
| `docker stack rm` tự xóa mọi DB volume | **Sai** | Dữ liệu bền có lifecycle riêng |
| Swarm secrets/configs có thể update nội dung in place | **Sai** | Dùng object version mới và rollout |
| `.env` tự load trong `docker stack deploy` như Compose CLI | **Sai** | Cần injection/render có kiểm soát |
| `docker stack config` kiểm tra đúng parser cho stack | **Đúng** | Nhưng không thay runtime verification |
| `docker stack deploy` exit 0 nghĩa mọi tasks đang healthy | **Sai** | Cần inspect replicas/task logs và smoke test |
| `docker service scale` thay đổi file stack.yml trên Git | **Sai** | Re-deploy có thể ghi đè thay đổi thủ công |
| Swarm rollback sẽ tự rollback DB migrations và credentials ngoài | **Sai** | Chỉ service spec; cần kế hoạch dữ liệu riêng |

**Kết luận:** triển khai Docker Swarm stack không chỉ là **đổi một câu lệnh Compose**. Bạn phải thay đổi tư duy từ **local containers** sang **service desired state và task scheduling**, từ `build: .` sang **registry image digest**, từ bridge/local ports sang **overlay/ingress**, và từ bind/named volumes trên một máy sang **storage có chiến lược multi-node**. Hãy dùng legacy stack v3, kiểm tra `docker stack config`, quan sát `docker stack services`/`stack ps`, và thử update/rollback, secrets, ingress, dữ liệu thật trong môi trường kiểm soát. **Cảnh báo unsupported options không phải chi tiết nhỏ**: một field bị bỏ qua có thể khiến application khởi động quá sớm, không có image hoặc mở rộng exposure hơn dự kiến.

### Tài liệu tham khảo chính thức

- [Docker: Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Docker CLI: docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/)
- [Docker CLI: docker stack config](https://docs.docker.com/reference/cli/docker/stack/config/)
- [Docker CLI: docker stack services](https://docs.docker.com/reference/cli/docker/stack/services/)
- [Docker CLI: docker stack ps](https://docs.docker.com/reference/cli/docker/stack/ps/)
- [Docker CLI: docker stack rm](https://docs.docker.com/reference/cli/docker/stack/rm/)
- [Docker CLI: docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/)
- [Docker CLI: docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/)
- [Docker CLI: docker service logs](https://docs.docker.com/reference/cli/docker/service/logs/)
- [Docker CLI: docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/)
- [Docker: Swarm mode key concepts](https://docs.docker.com/engine/swarm/key-concepts/)
- [Docker: Run Docker Engine in swarm mode](https://docs.docker.com/engine/swarm/swarm-mode/)
- [Docker: Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/)
- [Docker: Manage swarm service networks](https://docs.docker.com/engine/swarm/networking/)
- [Docker: Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/)
- [Docker: Store sensitive data using Swarm secrets](https://docs.docker.com/engine/swarm/secrets/)
- [Docker: Store configuration data using Swarm configs](https://docs.docker.com/engine/swarm/configs/)
- [Docker: Compose Specification reference](https://docs.docker.com/reference/compose-file/)
- [Docker: Environment variable interpolation in Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker: Compose deployment specification](https://docs.docker.com/reference/compose-file/deploy/)
- [Docker: Build multi-platform images](https://docs.docker.com/build/building/multi-platform/)
- [Docker: Volumes and persistent data](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Dockerfile reference](https://docs.docker.com/reference/dockerfile/)






