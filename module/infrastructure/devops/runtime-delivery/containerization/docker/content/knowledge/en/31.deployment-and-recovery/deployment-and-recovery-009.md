# Ranh giới giữa lệnh Docker và tính sẵn sàng cần nền tảng điều phối

## 1. Một container chạy lại không đồng nghĩa dịch vụ luôn sẵn sàng

Một nhóm triển khai API bằng lệnh:

```bash
docker run -d \
  --name orders-api \
  --restart unless-stopped \
  -p 18080:8080 \
  registry.example.invalid/orders/api:release
```

Họ kiểm tra `docker ps` thấy container `Up`, thử HTTP được và kết luận: “Đã có Docker restart policy nên hệ thống tự phục hồi và sẵn sàng cao.” Vài tuần sau, máy chủ vật lý mất điện. Mặc dù image và volume vẫn tồn tại trên ổ đĩa, khách hàng không truy cập được cho tới khi node khởi động lại hoặc nhân viên chuyển dịch vụ sang máy khác. Trong một đợt khác, ứng dụng bị deadlock, container vẫn `Up` nhưng HTTP endpoint không đáp ứng. Restart policy không tự phát hiện/khắc phục được mọi tình huống này.

Vấn đề không phải `docker run` vô dụng. Vấn đề là **đang dùng một lệnh quản lý container để suy ra cam kết về tính sẵn sàng của cả hệ thống**.

Cần tách các câu hỏi:

- **Container có chạy không?** Docker Engine có thể trả lời bằng container state.
- **Ứng dụng trong container có hoạt động đúng không?** Cần probes, logs, metrics và business checks.
- **Nếu máy chủ chết, workload sẽ được đặt ở đâu?** Cần nhiều nodes, bộ lập lịch và đủ năng lực chạy ở node còn lại.
- **Khi task thất bại, ai nhận ra và tạo task thay thế?** Cần control loop/desired state ở phạm vi phù hợp.
- **Client được dẫn đến replica nào còn khỏe?** Cần service discovery/load balancing, network và health-aware routing.
- **Database/queue/state vẫn nhất quán chứ?** Cần kiến trúc dữ liệu, replication, backup, idempotency và cơ chế phục hồi riêng.
- **Đổi phiên bản có gây ngắt kết nối không?** Cần readiness, drain, rollout/rollback, compatibility và SLO.

Bài này thuộc chương **Triển khai và phục hồi**, trong module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**: học Docker Engine, image/container, mạng, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng, đồng thời biết giới hạn của công cụ khi thiết kế hệ thống sản xuất.

**Thông điệp cốt lõi:** Docker CLI/Engine giải quyết nhiều thao tác quản lý **đối tượng container cụ thể**; nền tảng điều phối (*orchestrator*) giải quyết **trạng thái mong muốn của dịch vụ trên tập nodes, việc bố trí và thay thế tasks, cập nhật phiên bản và đường đi traffic**. Nhưng ngay cả orchestrator cũng **không tự làm database có HA, giao dịch exactly-once hay ứng dụng đạt SLO**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lệnh thao tác tức thời với **desired state** và **reconciliation loop**.
2. Biết chính xác điều Docker Engine, restart policy, healthcheck và Docker Compose làm được và không làm được.
3. Giải thích vì sao container `Up` hoặc service replicas đủ số **không đủ chứng minh availability**.
4. Phân biệt **node failure**, **process failure**, **network partition**, **dependency failure** và **business regression**.
5. Mô tả tối thiểu một kiến trúc nhiều replica, nhiều failure domain và có load balancer.
6. Hiểu scheduler, placement, service discovery, readiness, liveness, rollout và rollback ở mức kiến trúc.
7. So sánh mục tiêu và giới hạn của Docker Compose, Docker Swarm, Kubernetes và các dịch vụ điều phối được quản lý.
8. Nhận ra giới hạn với stateful workload, database, queues, volumes, backup/restore.
9. Thiết kế các tiêu chí SLO, RTO/RPO, năng lực dự phòng và observability làm cơ sở chọn nền tảng.
10. Thực hành xác minh restart policy và tình trạng unhealthy trên Compose lab, cùng service reconciliation của Swarm lab cô lập.
11. Viết runbook phân tầng và tránh các thao tác phá hủy khi sự cố xảy ra.
12. Đưa ra quyết định triển khai dựa trên **đặc tính lỗi và yêu cầu nghiệp vụ**, không chỉ độ quen thuộc với CLI.

## 2. Bốn lớp trách nhiệm: ứng dụng, Docker Engine, nền tảng điều phối và hạ tầng

### 2.1 Bản đồ trách nhiệm

```mermaid
flowchart TB
    CLIENT["Người dùng / client"] --> EDGE["DNS, external load balancer, TLS, WAF"]
    EDGE --> SVC["Service endpoint / routing đến backend"]
    subgraph ORCH["Nền tảng điều phối"]
        SPEC["Desired state / policy / rollout"]
        CTRL["Controller / reconciliation / scheduling"]
        SPEC --> CTRL
        CTRL --> SVC
    end
    subgraph NODES["Nhiều host / failure domains"]
        E1["Host A: Docker Engine / runtime"]
        E2["Host B: Docker Engine / runtime"]
        E3["Host C: Docker Engine / runtime"]
        E1 --> A["Task API A"]
        E2 --> B["Task API B"]
        E3 --> C["Task API C"]
    end
    SVC --> A
    SVC --> B
    SVC --> C
    A --> DATA["Database / queue / state services"]
    B --> DATA
    C --> DATA
    DATA --> RECOVERY["Backups, replication, disaster recovery"]
```

Đây là **sơ đồ logic**, không phải mô tả một cluster sản xuất cụ thể. Một orchestrator có thể sử dụng Docker Engine, containerd hoặc container runtime khác tùy sản phẩm. Không phải mọi nền tảng đều quản lý trực tiếp DNS public, TLS, database hoặc backups.

| Lớp | Chịu trách nhiệm chính | Không nên kỳ vọng tự làm |
| --- | --- | --- |
| **Ứng dụng** | Xử lý HTTP/jobs, readiness, graceful shutdown, idempotency, transaction | Cứ có process là đúng nghiệp vụ |
| **Docker Engine / runtime** | Tạo/chạy/dừng container, network/mount trên daemon, image, restart policy cơ bản | Tự phân bố sang host khác khi host chết |
| **Compose standalone** | Khai báo/tạo nhóm containers, dependencies, networks, volumes trên Engine | Multi-node scheduler, quorum hay rollout toàn cluster |
| **Orchestrator** | Desired state, scheduling tasks, reschedule khi phù hợp, service endpoint, rollout | Sửa code bug, tự tạo backup DB đúng nghiệp vụ |
| **Network/edge** | Load balancing, DNS, routing, TLS, health, connection drain | Tự khôi phục database khi mất dữ liệu |
| **Hạ tầng** | Hosts, zones, disks, private links, firewall, capacity | Ứng dụng stateless hoặc consistency theo yêu cầu |
| **Data services** | Replication, leader/quorum, recovery, durable state | Đồng nghĩa “ba containers DB” là có HA |
| **CI/CD và vận hành** | Build/push artifact, kiểm thử, deploy, rollback, monitor/incident | Một lệnh deploy trả exit 0 nghĩa là SLO đạt |

### 2.2 Khái niệm “ranh giới” không có nghĩa phải bỏ Docker

Docker là công cụ phù hợp để đóng gói và chạy container. Khi chuyển từ một host đơn lẻ sang môi trường nhiều host, bạn vẫn có thể dùng **Dockerfile, OCI image, registry, container networking và các nguyên tắc security**. Điều thay đổi là **người chịu trách nhiệm quyết định chạy bao nhiêu replica, ở đâu, lúc nào thay, xử lý node chết ra sao và traffic đi đâu**.

Trong nhiều hệ thống, **Compose trên một host với cách phục hồi thủ công đã được kiểm thử** là đủ vì yêu cầu nghiệp vụ chấp nhận downtime có giới hạn. Với các hệ thống cần duy trì khả năng phục vụ khi một node mất, **chỉ thêm restart policy là sai tầng giải pháp**.

### 2.3 Đừng dùng “Docker” làm tên chung của toàn stack

Các thuật ngữ thường bị lẫn:

- **Docker CLI:** giao diện gửi yêu cầu đến Docker daemon.
- **Docker Engine:** quản lý containers/images/networks/volumes trên một daemon host.
- **Docker Compose:** mô hình và CLI để chạy ứng dụng nhiều service trên Docker Engine; không tự trở thành distributed scheduler.
- **Docker Swarm mode:** hệ thống điều phối services trên nhiều Docker Engine nodes có manager/worker, scheduling và routing mesh.
- **Kubernetes:** nền tảng điều phối với API/controllers/scheduler và hệ sinh thái networking/storage; không nhất thiết dùng Docker Engine làm runtime.
- **External load balancer/gateway:** một lớp có thể do cloud/provider, reverse proxy hoặc phần mềm chuyên dụng đảm trách.
- **GitOps/CI/CD:** quy trình cập nhật desired state và artifact; khác với controller kiểm soát trạng thái runtime.

Dùng tên chính xác giúp không giao việc “đổi image” cho một tính năng chỉ chịu trách nhiệm “restart process”.

## 3. Lệnh Docker là thao tác có thời điểm, còn điều phối là vòng đối chiếu liên tục

### 3.1 Imperative: “Hãy thực hiện lệnh này”

Ví dụ:

```bash
docker run -d --name demo-api nginx:stable-alpine
docker ps
docker stop demo-api
docker rm demo-api
```

Các lệnh này yêu cầu Engine thực hiện thao tác trên **một thời điểm**. Sau khi `docker run` hoàn tất, Docker Engine có thể tiếp tục quản lý container và restart policy, nhưng lệnh đó **không đại diện cho tuyên bố cấp cluster**: “Luôn duy trì ba replicas API trên ít nhất hai nodes khác nhau.”

Một script tự chạy lại `docker run` sau lỗi vẫn cần **nơi chạy script, trạng thái mong muốn, lock, error handling, inventory, quota, networking và khả năng chịu lỗi của chính script**.

### 3.2 Declarative: “Hệ thống phải luôn đạt trạng thái này”

Ví dụ mong muốn:

```yaml
service: orders-api
desired_replicas: 3
failure_domains:
  spread_across_nodes: true
image_digest: "<approved-image-digest>"
max_unavailable_during_update: 1
health_policy: "<defined-checks>"
```

Đây là **schema khái niệm để giải thích**, **không phải một manifest thực thi được bởi Swarm/Kubernetes**. Nó mô tả điều người vận hành muốn, chứ chưa phải một lệnh `docker run`.

Một orchestrator có thể đọc desired state và lặp lại logic:

```text
desired: 3 tasks
observed: 2 healthy tasks
difference: thiếu 1 task

scheduler:
  tìm node còn tài nguyên, phù hợp constraints
  tạo task mới
  gắn network/volume/secrets phù hợp
  cập nhật service endpoints khi backend có thể phục vụ

tiếp tục quan sát...
```

Điều phối không có nghĩa “chạy một script lúc startup rồi quên”. Điểm khác cốt yếu là **control loop luôn so trạng thái thực tế với trạng thái mong muốn**, trong phạm vi cơ chế mà nền tảng hỗ trợ.

### 3.3 Sơ đồ reconciliation

```mermaid
flowchart TD
    D["Desired state: 3 replicas"] --> OBS["Quan sát runtime/task/node state"]
    OBS --> CMP{"Observed có khớp desired?"}
    CMP -->|"Có"| MON["Tiếp tục quan sát và chờ thay đổi"]
    MON --> OBS
    CMP -->|"Không"| PLAN["Phân tích lỗi, capacity, constraints"]
    PLAN --> POSSIBLE{"Có hành động khả thi?"}
    POSSIBLE -->|"Có"| ACT["Tạo/xóa/đặt task hoặc cập nhật endpoint"]
    ACT --> OBS
    POSSIBLE -->|"Không"| DEG["Ghi degradation, pending tasks, events/alerts"]
    DEG --> OBS
```

Một control loop **không tạo ra thêm phần cứng**. Nếu chỉ có một host, host đó chết thì không còn nơi để chạy task. Nếu ba hosts cùng dùng một nguồn điện/network switch, rủi ro chung vẫn tồn tại. Nếu DB là single point of failure, ba replicas API không tự cứu được trạng thái DB.

### 3.4 Drift có thể xuất hiện ở hai cấp

**Configuration drift:** thông số chạy khác cấu hình được phê duyệt (image digest, env, port, resource limit).

**Runtime drift:** cấu hình không đổi nhưng trạng thái quan sát khác desired (task crash, node unavailable, thiếu replica).

Công cụ điều phối có thể giúp khôi phục runtime drift trong phạm vi nó quản lý; còn configuration drift có thể do cập nhật thủ công, image tag mutable hoặc người vận hành gọi CLI ngoài source-of-truth. Cần **GitOps/release audit và quyền kiểm soát thay đổi** nếu mục tiêu là hạn chế drift dài hạn.

### 3.5 Declarative không đồng nghĩa “mọi thứ được tự sửa”

Ví dụ một application process luôn trả HTTP 200 nhưng ghi sai hóa đơn. Orchestrator thấy task running và healthcheck pass, nên desired state vẫn là ba tasks “healthy”. Không có control loop container nào hiểu được **nghiệp vụ thanh toán** nếu không có checks/quality gates và cơ chế dữ liệu tương ứng.

**Chọn tín hiệu để reconcile** là một phần thiết kế. Tái tạo container có code lỗi có thể tạo ra **ba bản lỗi giống nhau**, thậm chí gây overload cho database.

## 4. Docker Engine và restart policy thực sự bảo đảm điều gì?

### 4.1 Các chính sách restart cơ bản

Khi chạy container, Docker Engine có thể được cấu hình:

```bash
# Chỉ là ví dụ cú pháp, không chạy trên production chưa được cấp phép.
docker run -d --name demo-restart \
  --restart unless-stopped \
  nginx:stable-alpine
```

Các giá trị điển hình:

| Chính sách | Ý nghĩa cơ bản | Điều cần lưu ý |
| --- | --- | --- |
| `no` | Không tự restart theo restart policy | Thường là mặc định khi không khai báo |
| `on-failure[:N]` | Restart khi container thoát mã lỗi, có thể giới hạn số lần | Không phục hồi một process vẫn sống nhưng deadlock |
| `always` | Tự khởi động lại theo restart policy, có ngoại lệ cho manual stop và daemon lifecycle | Không chạy qua host failure nếu host chưa lên |
| `unless-stopped` | Tự restart trừ khi đã bị dừng có chủ đích theo policy | Không chuyển container sang host khác |

Docker có các điều kiện để restart policy bắt đầu được áp dụng (ví dụ container phải chạy đủ lâu để được xem là đã start thành công) và có backoff, manual-stop semantics theo Engine/version. **Không lập bảng thời gian restart cố định mà chưa đối chiếu runtime thật**.

### 4.2 Restart policy là phục hồi cục bộ

```mermaid
flowchart LR
    PROC["Container process lỗi và thoát"] --> ENGINE["Host Docker Engine"]
    ENGINE --> RESTART["Restart container trên cùng Engine"]
    RESTART --> APP["Ứng dụng chạy lại trên host đó"]
    HOSTFAIL["Host mất điện / ổ đĩa hỏng"] -.->|"Engine không còn hoạt động"| ENGINE
    HOSTFAIL --> OUT["Không có node khác được Docker Engine đơn lẻ tự schedule"]
```

Khi host còn hoạt động, restart policy có thể giảm thao tác thủ công với **process crash**. Nhưng nó không:

- Dự phòng hỏng CPU/host/network/switch.
- Tạo/load-balance replica trên host khác.
- Thực hiện rolling update image theo SLO.
- Cấu hình multi-region failover.
- Thay thế database replication/backup.
- Tự sửa ứng dụng trả response nghiệp vụ sai.
- Biết khi nào traffic cần tránh một backend đang khởi động.
- Bảo đảm capacity đủ sau khi host hỏng.

### 4.3 Container `Up` và restart count không chứng minh API tốt

Trên một daemon đã xác minh:

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'

docker inspect \
  --format '{{.State.Status}} {{.State.Health.Status}} {{.RestartCount}}' \
  <verified-container-id>
```

**Cảnh báo về template:** `.State.Health` có thể **không tồn tại** nếu image/container không khai báo healthcheck; câu lệnh trên có thể không hiển thị theo dự kiến. Khi cần chắc chắn, chỉ đọc `.State.Status` và `.RestartCount` hoặc xem JSON health có điều kiện.

`docker ps` báo `Up` chỉ nghĩa là process chính đang hoạt động theo Engine. Một container có `Up` vẫn có thể:

- Không nhận TCP connections vì process con chết.
- Trả HTTP 500 hoặc dữ liệu sai.
- Không kết nối được database.
- Bị kẹt event loop/threads.
- Cạn memory, pool kết nối hoặc disk.
- Chỉ trả healthcheck đơn giản nhưng thiếu khả năng xử lý nghiệp vụ.

### 4.4 Docker healthcheck không phải auto-remediation trong standalone Engine

Ví dụ Dockerfile:

```dockerfile
FROM nginx:stable-alpine
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:80/ || exit 1
```

Engine có thể phân loại container là `starting`, `healthy` hoặc `unhealthy`. Nhưng **một standalone Docker Engine không tự restart container chỉ vì health status chuyển sang unhealthy**. Restart policy chủ yếu dựa trên trạng thái process/exit theo cơ chế đã cấu hình.

Nếu muốn kết thúc/restart khi readiness thất bại, cần một **application watchdog/supervisor hoặc controller** được thiết kế đúng. Hành động kill mọi container unhealthy không phải luôn an toàn, nhất là database hoặc job chưa checkpoint.

### 4.5 Docker daemon restart và host failure khác nhau

Một daemon restart không đồng nghĩa cả host reboot. Docker có các cơ chế như **live-restore** (khi được hỗ trợ/cấu hình) để container có thể tiếp tục chạy trong một số tình huống daemon tạm thời không sẵn sàng. Nhưng:

- Không thay HA cluster.
- Không bảo vệ khỏi host mất điện.
- Có các điều kiện/giới hạn với upgrades/network/daemon connectivity.
- Không tạo replicas trên host khác.
- Không giải quyết disk/data corruption.

Đừng coi một tính năng “container vẫn sống qua daemon restart” là cam kết chịu lỗi khi mất cả node.

### 4.6 Docker event là tín hiệu, không phải availability policy

```bash
# Chỉ quan sát trên Engine được phép; không tự sửa trạng thái.
docker events --since 10m
```

Các events như `die`, `restart`, `health_status: unhealthy` hoặc `start` hỗ trợ điều tra. Nhưng events cần được **thu thập, cảnh báo và gắn với hành động có owner**, chứ không tự phục hồi ứng dụng stateful theo nghiệp vụ.

## 5. Docker Compose: khai báo nhóm dịch vụ nhưng chưa là distributed orchestrator

### 5.1 Compose giải quyết bài toán nào?

Compose hữu ích để định nghĩa nhiều containers trong một file: services, images/build, networks, volumes, env, dependencies, ports, healthchecks, restart policies.

Ví dụ:

```yaml
name: example-local-app

services:
  api:
    image: example/api:v1
    ports:
      - "127.0.0.1:18080:8080"
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: "lab-only-change-me"
      POSTGRES_DB: appdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      retries: 5

volumes:
  db_data: {}
```

**Đây là ví dụ cấu trúc cho môi trường học, không phải triển khai production**: hardcoded lab password không phù hợp secret management, image tags chưa được pin digest, database không có replication/backup và API image là placeholder. Không chạy trực tiếp.

### 5.2 `depends_on: condition: service_healthy` không giám sát liên tục

Khi Compose khởi động các services theo dependency, `condition: service_healthy` có thể trì hoãn bước tạo/khởi động service phụ thuộc cho tới khi healthcheck của dependency báo healthy theo hành vi Compose được hỗ trợ.

Nhưng nó **không có nghĩa**:

- DB không bao giờ chết sau khi API đã chạy.
- Compose luôn restart API mỗi lần DB unhealthy.
- API transaction được đảm bảo không bị lỗi trong network partition.
- Có tự động failover sang một DB khác trên host khác.
- LB biết route khỏi API khi DB bị lỗi.
- Mọi DB migrations đã hoàn thành và business readiness đã đạt.

Ứng dụng vẫn cần **retry/backoff, connection pool recovery, circuit breaker/idempotency, timeout và health/readiness** phù hợp.

### 5.3 Một project Compose vẫn chủ yếu ở một Engine

`docker compose up -d` dùng Docker context/daemon đang chọn để tạo containers. Nó có thể được gọi từ laptop tới remote Engine, nhưng **remote Engine không tự trở thành multi-node scheduler**.

Nếu daemon host chết, toàn bộ containers/services của project trên daemon đó có thể không còn phục vụ. Việc có ba containers API trong cùng một host chỉ giúp chịu **lỗi process riêng lẻ**, không chịu hỏng **host chung**.

### 5.4 Compose scale có giới hạn published ports

```bash
# Chỉ là cú pháp minh họa với service phù hợp, không chạy trên hệ thống thật.
docker compose up -d --scale api=3
```

Compose có thể tạo nhiều replicas của một service trên cùng Engine. Nhưng nếu service publish một **fixed host port**, nhiều containers có thể xung đột vì không cùng bind được một cổng host trên cùng địa chỉ/protocol.

Để chạy nhiều backends, thường cần:

- Không publish cổng host riêng cho từng backend.
- Đưa các containers vào một network phù hợp.
- Đặt reverse proxy/load balancer làm entry point.
- Thiết kế health-aware backend discovery và capacity.
- Chấp nhận rằng proxy và các backends vẫn có thể cùng nằm trên **một failure domain**.

Scale trên một host **không biến Compose thành HA nhiều host**.

### 5.5 Healthcheck trong Compose không tự sửa mọi lỗi

```yaml
services:
  api:
    image: example/api:v1
    healthcheck:
      test: ["CMD", "app-healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
    restart: unless-stopped
```

Ngay cả khi healthcheck chuyển sang unhealthy, Compose standalone **không mặc định tự chuyển traffic sang backend khác**, cũng không có controller cluster luôn đảm bảo số lượng healthy tasks theo SLO. `restart: unless-stopped` không phải “restart on unhealthy”.

### 5.6 `docker compose restart` không phải rolling release

```bash
docker compose pull
docker compose up -d
docker compose ps
```

`docker compose up -d` có thể recreate containers khi image/config thay đổi, nhưng **không phải cơ chế rolling upgrade có traffic gating và failover đa node** chỉ vì chạy lệnh này.

`docker compose restart` restart containers đang tồn tại; **không tự triển khai image mới**. Nếu downtime hoặc mất kết nối không chấp nhận được, cần strategy như **blue-green sau proxy**, hoặc chuyển một phần trách nhiệm runtime sang orchestrator.

### 5.7 Khi nào Compose vẫn là quyết định hợp lý?

Compose phù hợp nếu:

- Hệ thống lab/dev/staging hoặc một số dịch vụ nội bộ ít yêu cầu uptime.
- Workload có RTO chấp nhận được khi host hỏng và có người/on-call khôi phục.
- Số services, network và data lifecycle còn đơn giản.
- Có host monitoring, alerting, backup/restore và runbook rõ.
- Không cần scheduling tự động giữa nhiều nodes.
- Nhóm có kỹ năng và ngân sách vận hành giới hạn.

**Không nên chọn orchestrator chỉ vì trào lưu.** Quyết định phải dựa trên SLO/chi phí/rủi ro. Nhưng cũng không được gắn nhãn HA cho một Docker Compose project đơn node.

## 6. Tính sẵn sàng là thuộc tính của đường đi request, không phải số containers

### 6.1 Một request đi qua nhiều phụ thuộc

```mermaid
flowchart LR
    USER["Client"] --> DNS["DNS / public network"]
    DNS --> LB["External LB / edge"]
    LB --> API1["API replica 1"]
    LB --> API2["API replica 2"]
    LB --> API3["API replica 3"]
    API1 --> DB["Database primary/HA"]
    API2 --> DB
    API3 --> DB
    DB --> STORAGE["Durable storage"]
    API2 --> QUEUE["Message queue"]
```

Nếu **DNS**, **LB**, **database**, **credentials**, **host network** hoặc **durable storage** không còn hoạt động, có thể toàn bộ requests thất bại dù cả ba API replicas đang running.

Vì vậy nên định nghĩa **service-level availability** bằng kết quả client/business request chứ không chỉ container uptime.

### 6.2 Single point of failure (SPOF)

Một số SPOF thường gặp:

- Tất cả containers chạy trên **một physical host hoặc VM**.
- Hai nodes cùng dùng một storage volume không có HA.
- Một load balancer/reverse proxy duy nhất mà không có cơ chế failover.
- Một database primary không có replication/restore.
- Một DNS provider/configuration không có kế hoạch ứng phó.
- Tất cả nodes cùng một power feed, rack, availability zone hoặc network switch.
- CI/CD pipeline/registry duy nhất khiến không thể rollout hotfix.
- Một secret manager/key service duy nhất ngừng làm các replicas đều lỗi.

Điều quan trọng là tìm **common-mode failures**: nhiều replicas dùng chung dependency vẫn có thể ngừng đồng thời.

### 6.3 Các lớp redundancy phải đồng bộ

Hai API replicas không hữu ích khi LB vẫn gửi 100% traffic tới replica đã chết. Ba nodes không hữu ích nếu scheduler đặt mọi task lên node A. Network overlay không hữu ích khi security group chặn đường giữa nodes. Stateful database replicas không hữu ích nếu election/consistency hoặc backup chưa được thiết kế.

Cần khớp:

1. **Multiple instances** của thành phần phù hợp.
2. **Spread** qua failure domains thật.
3. **Detection** phân biệt unhealthy task và unhealthy node.
4. **Rescheduling** với đủ capacity và quyền image/network/storage.
5. **Traffic rerouting** tới healthy destinations.
6. **State continuity** và reconnect/retry đúng nghiệp vụ.
7. **Monitoring/alerting** để phát hiện khi failover đã hoạt động nhưng headroom giảm.

### 6.4 Capacity sau khi một node hỏng

Giả sử hệ thống cần bốn task API để đáp ứng tải cao nhất bình thường. Nếu bốn tasks chia đều trên hai nodes, mỗi node có hai tasks, khi một node mất thì còn hai tasks, có thể quá tải trước khi scheduler tạo replacements. Muốn chịu được một node hỏng mà không giảm SLO:

- Cần phần capacity dự phòng trên các nodes còn lại hoặc additional nodes.
- Cần giới hạn parallel updates/surge dựa trên available resources.
- Cần DB pool/network/queue capacity khi traffic dồn lại.
- Cần placement không gom cả các tasks vào một domain.
- Cần đo thời gian phát hiện và thực sự tạo backend mới.

**Có scheduler không tự có thêm CPU/RAM/đĩa.** Nếu nodes còn lại quá tải, reconciliation chỉ có thể báo pending/failed tasks.

### 6.5 Availability không bằng durability

**Availability:** client vẫn thực hiện được chức năng đã cam kết.

**Durability:** dữ liệu đã ghi có khả năng được giữ lại sau lỗi theo mục tiêu.

**Consistency:** các yêu cầu và bản sao nhìn thấy dữ liệu theo các quy tắc đã chọn.

Một cache API có thể dễ tạo replicas để tăng availability, nhưng database cần replication/backup và consistency model riêng. Một hệ thống có thể giữ dữ liệu an toàn nhưng tạm thời không truy cập được; cũng có thể vẫn phục vụ giao diện nhưng mất một số dữ liệu ghi mới nhất.

Không dùng replica count làm phép đo cho cả ba thuộc tính.

## 7. SLO, RTO và RPO: đặt mục tiêu trước khi chọn orchestrator

### 7.1 SLA, SLO và SLI

- **SLI (Service Level Indicator):** số đo thực tế, ví dụ tỷ lệ HTTP requests nghiệp vụ thành công trong ngưỡng latency.
- **SLO (Service Level Objective):** mục tiêu định lượng cho SLI trong một khoảng thời gian.
- **SLA:** cam kết với khách hàng/đối tác có thể gắn với trách nhiệm kinh doanh/pháp lý.

Ví dụ SLO mang tính minh họa:

```yaml
service: checkout-api
sli: "valid checkout responses meeting latency and correctness policy"
slo_target: "defined by service owner"
observation_window: "rolling 30 days"
allowed_error_budget: "derived from SLO"
```

Cú pháp trên là **mẫu xác định mục tiêu**, không phải cấu hình của Docker hay orchestrator. Đặt số liệu thực chỉ sau khi hiểu workload, traffic, error classes và khả năng đo.

### 7.2 RTO và RPO

**RTO (Recovery Time Objective):** thời gian tối đa mà nghiệp vụ cho phép để khôi phục dịch vụ sau sự cố trong một kịch bản cụ thể.

**RPO (Recovery Point Objective):** mức dữ liệu lịch sử có thể chấp nhận mất theo mốc thời gian sau thảm họa, ví dụ liên quan backup/replication lag.

Một orchestrator reschedule container từ image registry có thể giúp giảm một số loại RTO, nhưng **không tự bảo đảm RPO**. Nếu database lưu dữ liệu trên ổ đĩa host đã mất và không có replication/backup, task mới có thể chạy app nhưng không có dữ liệu.

### 7.3 Mục tiêu cần theo từng kịch bản lỗi

| Kịch bản | Câu hỏi mục tiêu | Thành phần thường cần |
| --- | --- | --- |
| App process crash | Bao lâu app lại trả response đúng? | Restart/supervisor, health, graceful recovery |
| Container unhealthy nhưng còn `Up` | Ai phát hiện và điều gì quyết định restart/route? | Readiness/liveness, LB/controller |
| Một node chết | Traffic còn tới replica khác không? | Multi-node placement, LB, capacity |
| Manager/control plane lỗi | Dịch vụ data plane còn chạy? Có thay task được không? | Quorum, backup control-plane state, runbook |
| Database primary lỗi | Ai elect/promote, ứng dụng reconnect thế nào? | DB HA mechanism, fencing, driver retries |
| Zone mất | Có đủ workload và state ở zone khác không? | Multi-zone architecture, quorum, LB |
| Dữ liệu bị xóa/corrupt | Có backup bất biến, restore đã thử không? | Backups, PITR, restore drill |
| Deploy lỗi | Có quay lại artifact/config đúng không? | Rolling/canary/blue-green và rollback |
| Secret/certificate hết hạn | Có renew/rotate mà không dừng service? | Secret lifecycle, alerts, rollout policy |

Các mục tiêu phải được **kiểm thử theo kịch bản**, không chỉ được ghi trong tài liệu.

### 7.4 Availability cần định nghĩa theo client và nghiệp vụ

Ví dụ một HTTP `/health` trả 200 nhưng checkout transaction luôn 500. “Container healthy” vẫn có thể đúng theo probe đơn giản, trong khi **SLI nghiệp vụ không đạt**.

SLI tốt có thể kết hợp:

- Tỷ lệ requests thành công theo endpoint có ý nghĩa.
- Latency p95/p99 trong ngưỡng.
- Tỷ lệ queue jobs hoàn thành đúng deadline.
- Tỷ lệ giao dịch không bị nhân đôi/mất.
- Khả năng đọc/ghi database theo yêu cầu.
- Tỷ lệ checkout/purchase thực hiện thành công theo sampling được phê duyệt.

Không để “đủ replicas” trở thành SLO duy nhất.

## 8. Orchestrator cần những control loop và giao diện gì?

### 8.1 Desired state store và scheduler

Orchestrator cần nơi quản lý trạng thái cấu hình, scheduler và một hoặc nhiều controllers. Một số hệ có manager/leader/quorum, một số được nhà cung cấp managed. Các thành phần đó quyết định:

- Có bao nhiêu tasks/pods cần tồn tại?
- Nodes nào đủ điều kiện về CPU/RAM/OS/architecture/labels/storage?
- Khi task chết, tạo task khác ở đâu?
- Khi node mất, sau bao lâu mới xem task đó không còn hợp lệ?
- Khi thay image, bao nhiêu replicas có thể không sẵn sàng cùng lúc?
- Khi thiếu capacity, báo pending hay có cơ chế bổ sung nodes?

Nếu control plane không khả dụng, nhiều hệ vẫn có thể **tiếp tục phục vụ data plane đang chạy** trong một số điều kiện, nhưng không thể chắc chắn controller lập tức sửa mọi drift/schedule task mới. Không đánh đồng **quorum của control plane** với **availability của request hiện tại**.

### 8.2 Service discovery và ingress

Một orchestrator thường cung cấp hoặc tích hợp:

- Service endpoint/VIP/DNS nội bộ.
- Network overlay/cluster networking theo triển khai.
- L4 routing đến task/pod.
- Cơ chế kết nối external LB/Ingress/Gateway.
- Endpoint discovery cập nhật khi tasks thay thế.

Không có nghĩa tự động có **HTTP path/hostname routing, TLS certificate, WAF, sticky session hoặc authentication**. Những thứ này có thể cần ingress controller/gateway/edge proxy riêng.

### 8.3 Update controller và rollback policy

Một update controller cần biết:

- Artifact/image digest mới.
- Số replicas mong muốn.
- Parallelism/max unavailable hoặc surge.
- Readiness/health gates và monitoring.
- Điều kiện pause/rollback.
- Thời gian drain/stop và connection handling.
- Compatibility với stateful dependencies.

Một rolling update **có thể làm giảm downtime**, nhưng không tự đảm bảo zero-downtime hoặc business correctness. Nếu app `v2` trả response sai nhưng không crash, controller có thể vẫn coi update thành công.

### 8.4 Control loop không phải phép màu

Những thứ controller **không tự làm**:

1. Sinh thêm tài nguyên khi quota/capacity bằng 0.
2. Sửa query SQL sai hoặc lỗi nghiệp vụ.
3. Tự di chuyển durable volume không hỗ trợ multi-node attach.
4. Tự backup/restore database theo RPO.
5. Khắc phục credential bị revoke hoặc image không pull được từ registry.
6. Biến app stateful thành stateless.
7. Tự bảo đảm zero packet loss, no duplicate requests hay exactly-once.
8. Tự triển khai TLS ở mọi cấp nếu chưa cấu hình.
9. Tự cập nhật DNS public sau network partition trong mọi mô hình.
10. Bảo đảm an toàn nếu một admin hoặc CI pipeline có quyền phá toàn cluster.

Vì vậy deployment **không hoàn thành** chỉ vì trạng thái scheduler báo desired replica count đã đạt.

## 9. Tư duy failure domains và placement

### 9.1 Replica count chưa đủ

```text
3 replicas / 1 host:
  Host A: [API1, API2, API3]
  Host A chết -> 0 API

3 replicas / 3 hosts:
  Host A: [API1]
  Host B: [API2]
  Host C: [API3]
  Host A chết -> API2, API3 còn nếu network/DB/LB khỏe
```

Ví dụ thứ hai vẫn không chứng minh HA toàn diện, nhưng đã loại bỏ **một điểm lỗi chung rõ ràng ở tầng compute**.

### 9.2 Soft spreading và hard anti-affinity khác nhau

Một scheduler có thể có **placement preferences** (cố gắng trải tasks) và **hard constraints/anti-affinity** (không được đặt cùng một domain theo luật). Các chính sách cụ thể phụ thuộc Swarm/Kubernetes/managed platform.

- **Preference:** có thể vẫn gom tasks khi thiếu nodes hoặc dữ liệu phân phối thay đổi.
- **Constraint:** có thể khiến task **Pending** khi không còn node phù hợp.
- **Topology spread:** có thể giới hạn skew giữa zones/nodes theo chính sách, cần kiểm tra semantics của từng nền tảng.
- **Node drain/maintenance:** scheduler cần đủ capacity ở nodes còn lại.
- **Stateful volume attachment:** có thể giới hạn tasks chỉ chạy tại một zone/node dù compute còn chỗ.

Không tự suy ra rằng đặt `replicas: 3` thì Swarm/Kubernetes bảo đảm mỗi node một task. Cần kiểm tra placement thực và topology policy đã cấu hình.

### 9.3 Sử dụng nhiều availability zones

Multi-zone giảm phụ thuộc vào một zone, nhưng cũng thêm:

- Cross-zone network latency/chi phí.
- Data replication consistency.
- Quorum/leader placement.
- LB health checks và failover time.
- Network ACL/route thay đổi khi zone lỗi.
- Backup/cross-region recovery policy.

Một cluster nằm trên ba VMs của **cùng một physical host** không giống ba failure domains độc lập. Thiết kế phải căn cứ mô hình lỗi của provider và yêu cầu hạ tầng.

### 9.4 Đừng nhầm node autoscaling với app autoscaling

**App scaling:** tăng/giảm số replicas dựa trên tải hoặc chính sách.

**Node scaling:** thêm/bớt machines để scheduler có capacity.

Nếu app tự scale lên 20 replicas nhưng cluster chỉ đủ CPU cho 8, 12 tasks có thể Pending hoặc chạy kém. Nếu node autoscaling thêm machines nhưng DB connection pool không chịu nổi tổng concurrent clients, error rate vẫn tăng.

Cần phân tầng và cân đối headroom.

## 10. Health, readiness và traffic routing: lớp còn thiếu giữa task và user

### 10.1 Các trạng thái khác nhau

| Trạng thái | Kiểm tra | Sai lầm dễ gặp |
| --- | --- | --- |
| Container `running` | Process chính còn sống | Coi như API đáp ứng |
| Healthcheck `healthy` | Probe container thành công | Coi như mọi nghiệp vụ đúng |
| Application `ready` | Có thể nhận workload mới | Không đặt LB/Service dùng readiness |
| Backend được LB chọn | Routing/network có endpoint | Không kiểm tra client path/firewall |
| Business request thành công | E2E logic và data hợp lệ | Chỉ kiểm tra status 200 của `/health` |
| System SLO đạt | SLI qua thời gian và workload | Chỉ quan sát một phút lúc deploy |

### 10.2 Liveness và readiness không giống nhau

**Liveness:** process còn hoạt động hợp lý hay bị deadlock; action có thể là restart theo controller nếu phù hợp.

**Readiness:** backend đã nạp config, nhận dependencies và có thể nhận thêm requests mới chưa? Khi draining hoặc khởi động, readiness false không đồng nghĩa cần kill app.

**Startup:** ứng dụng có giai đoạn khởi động lâu (migrations/warmup) hay không; probe startup có thể tránh coi boot lâu là lỗi liveness.

Docker Engine `HEALTHCHECK` tạo health state, nhưng **không tự có đủ cơ chế tách startup/readiness/liveness như Kubernetes**. Ứng dụng nên định nghĩa health endpoints có ý nghĩa, và nền tảng/edge phải có cách sử dụng chúng.

### 10.3 Một mô hình HTTP probe hợp lý

```text
GET /live
  200 nếu process/event loop có khả năng đáp ứng

GET /ready
  200 nếu sẵn sàng nhận requests mới
  503 nếu đang start/drain hoặc thiếu dependency thiết yếu

GET /health/checkout
  check có kiểm soát theo yêu cầu nghiệp vụ
  KHÔNG thực hiện giao dịch tính tiền thật chỉ để probe
```

Không đưa những dependency không cần thiết vào mọi liveness probe: ví dụ DB fail ngắn có thể khiến toàn bộ API bị restart liên tục, làm incident nặng hơn. Readiness/business checks cần đo đủ để route, nhưng không gây thêm tải quá lớn cho downstream.

### 10.4 Graceful stop và connection draining

Khi thay task:

1. Controller/proxy nên hạn chế traffic mới tới task cũ.
2. Task cũ nhận stop signal hợp lệ (ví dụ `SIGTERM`).
3. App ngừng nhận công việc mới.
4. Các requests/jobs còn lại hoàn tất hoặc được checkpoint/requeue.
5. App đóng DB pool/telemetry đúng thời hạn.
6. Task exit trước grace deadline; nếu không có thể bị force kill.
7. Client có retry/resume theo semantics.

Ngay cả với orchestrator, app vẫn phải có **signal handling, stop grace, idempotency và session strategy**. Một controller giỏi không thể bảo đảm WebSocket sống qua process exit hoặc tự deduplicate POST request đã commit nhưng mất response.

### 10.5 Routing và retry không có nghĩa exactly-once

Nếu client gửi `POST /orders`, server đã commit rồi node chết trước khi trả HTTP 200, LB có thể retry sang replica khác. Không có **idempotency key/deduplication** thì lệnh có thể chạy hai lần.

Vì vậy:

- Các thao tác ghi nên có idempotency/correlation IDs và transaction boundaries.
- LB chỉ retry tự động những phương thức/request an toàn theo policy.
- Queue consumers cần ACK/visibility timeout/requeue đúng semantics.
- Client hiểu lỗi không chắc chắn (unknown outcome) và có reconciliation.
- Session nên ở durable/shared store nếu requests có thể chuyển replicas.

Orchestration cung cấp **nhiều nơi có thể chạy code**, không tự tạo transaction protocol cho nghiệp vụ.

## 11. Network và load balancing: tại sao ba replica vẫn có thể 100% lỗi?

### 11.1 Một node có task không nhất thiết là điểm vào

Docker `-p` của container standalone xuất port ở daemon host theo network mode và config. Trong Swarm ingress mode, published port có thể được nhận qua routing mesh trên một node **không chạy task đó**, rồi forward sang service task khác. Trong host publish mode, chỉ node có task mới nhận traffic published port tương ứng.

Đây là lý do không thể copy sơ đồ network từ một `docker run -p` rồi suy ra Swarm hoặc Kubernetes hoạt động hệt như vậy.

### 11.2 Các điểm có thể gây lỗi trên đường request

```mermaid
flowchart TD
    REQ["Client request failed"] --> D{"DNS / external IP reach?"}
    D -->|"Không"| DNS["DNS, public network, LB, firewall"]
    D -->|"Có"| LB{"LB/backend healthy?"}
    LB -->|"Không"| POOL["Health checks, backend discovery, TLS"]
    LB -->|"Có"| NODE{"Node ingress/network path thông?"}
    NODE -->|"Không"| NET["Published port, overlay/CNI, MTU, ACL"]
    NODE -->|"Có"| TASK{"Task ready và resource đủ?"}
    TASK -->|"Không"| APP["Container status, health/readiness, app logs"]
    TASK -->|"Có"| DEP{"Dependencies/DB business path OK?"}
    DEP -->|"Không"| DATA["DB, queue, secrets, schema, credentials"]
    DEP -->|"Có"| TRACE["Client retry/timeouts, trace, business correctness"]
```

Nếu `docker ps` hay `docker service ls` báo running trong khi client vẫn timeout, cần tiếp tục phân tầng, không vội restart toàn Engine.

### 11.3 DNS và retry policy tác động tới failover

DNS records/client caches không đồng nhất. Nếu một node bị hỏng mà DNS vẫn trỏ vào node đó, client có thể tiếp tục lỗi dù replicas ở node khác khỏe. External LB có health checks giúp rút node lỗi khỏi pool theo policy, nhưng probe interval, connection draining, stale sessions và TTL vẫn ảnh hưởng recovery.

Đừng hứa “node chết là traffic chuyển ngay lập tức” nếu chưa đo **time-to-detect → time-to-remove → time-to-recover** trong topology thực.

### 11.4 Mạng riêng và bảo mật

Một backend API có thể chỉ cần internal overlay/service network. Không publish DB/Redis/admin endpoints ra public chỉ vì các containers ở nhiều nodes.

Các lớp bảo vệ:

- Private underlay/network ACL/security groups cho node-to-node traffic.
- TLS/mTLS cho đường ứng dụng cần mã hóa và định danh.
- Service secrets/identity phân quyền tối thiểu.
- Ingress/Gateway/edge proxy với WAF/rate limits khi phù hợp.
- Audit/monitoring cho config changes.
- Không cấp Docker Engine socket cho untrusted CI/jobs.
- Không coi một overlay network tự động cung cấp end-to-end TLS và auth.

Một nền tảng điều phối có thể làm **phạm vi ảnh hưởng của credentials/permissions lớn hơn** nếu tài khoản quản trị bị compromise; phải bảo vệ control plane và CI/CD identities.

## 12. Deployment và rollback: nơi orchestration vượt quá `docker restart`

### 12.1 Restart container khác deploy image mới

```bash
# Chỉ restart container hiện có, không tự chọn image digest mới.
docker restart <verified-container-id>

# Compose áp image/config mới theo model, có thể recreate.
docker compose up -d

# Swarm khai báo thay image service theo rollout policy.
docker service update \
  --image <approved-image-reference> \
  <verified-lab-service-name>
```

Các placeholders không chạy nguyên văn. Chọn đúng Engine/Swarm manager và release identity; không deploy bằng raw Docker production socket từ untrusted job.

### 12.2 Rolling update cần định nghĩa capacity, health và budget

Một rollout lành mạnh cần biết:

- Số replicas hiện có và mong muốn.
- Bao nhiêu tasks được phép không sẵn sàng cùng lúc.
- Có tạo new task trước old task stop không?
- Readiness của new task đạt khi nào?
- Có đủ headroom cho temporary overlap không?
- Graceful stop có hoàn tất requests/queue jobs không?
- Khi task mới lỗi trong một cửa sổ, pause/rollback theo rule nào?
- Business SLO có đang xấu đi dù task vẫn `healthy` không?
- Image digest và schema mới có tương thích với version cũ không?

Một lệnh `docker service update` có thể kích hoạt rolling update theo Swarm config, nhưng nó không tự tạo canary traffic weighting hay kiểm tra correctness của mọi checkout/transaction.

### 12.3 Start-first và stop-first là đánh đổi

| Chính sách | Cơ chế | Rủi ro |
| --- | --- | --- |
| `stop-first` | Dừng task cũ trước khi tạo task mới trong update group | Có khoảng backend thiếu capacity; một replica có downtime |
| `start-first` | Tạo task mới trước rồi dừng task cũ | Cần thêm resources, mixed versions, host-port collisions |
| Blue-green | Hai môi trường/service versions, chuyển edge traffic | Chi phí capacity, state compatibility, LB coordination |
| Canary | Cho một phần traffic tới version mới theo chính sách | Cần proxy/mesh/analysis routing hỗ trợ |
| Recreate đơn container | Dừng/tạo lại từ image mới | Dễ đơn giản nhưng dễ có downtime |

Không có chiến lược nào bảo đảm zero-downtime nếu process mới không ready, database thiếu capacity hoặc downstream schema không tương thích.

### 12.4 Rollback artifact khác rollback dữ liệu

Có thể khôi phục `v1` image trong vài phút, nhưng `v2` đã:

- Thay database schema theo hướng phá tương thích.
- Ghi events mà v1 không hiểu.
- Rotate credentials/certificates.
- Sửa format dữ liệu trên volume.
- Tạo side effects ở hệ thống thanh toán/email.

Khi đó rollback image chưa chắc là rollback hệ thống. Phải chuẩn bị **expand-contract migrations, backups/PITR, feature flags, idempotent consumers và lựa chọn fix-forward**.

### 12.5 BuildKit/registry là một phần của khả năng phục hồi

Khi node A hỏng, scheduler có thể chọn node B nhưng node B **phải pull được image đúng digest** và có dependencies/secrets/platform phù hợp.

Nếu chỉ build image local trên node A, không push tới registry và không lưu provenance, workload khó được tái tạo khi A mất. CI/CD tốt cần:

1. Xác định source commit + Dockerfile/lockfile.
2. Build OCI image đúng platform.
3. Test/scan/SBOM/attest theo policy.
4. Push registry artifact có **immutable digest**.
5. Deploy digest đã duyệt.
6. Giữ rollback artifact theo retention window.
7. Kiểm tra supply-chain và registry availability trong disaster recovery drills.

**Orchestrator chỉ có thể phục hồi artifact mà hạ tầng có quyền truy cập và có thể chạy.**

## 13. Docker Swarm: một ví dụ cụ thể về bước chuyển từ container sang service

### 13.1 Swarm đưa desired state vào Docker Engine cluster

Trong Docker Swarm mode, các nodes tham gia thành một cluster, có **manager nodes** và **worker nodes**. Manager duy trì cluster/service state, scheduler đặt tasks trên nodes phù hợp; worker thực thi tasks.

Ví dụ trên **Swarm manager thuộc lab được phép**:

```bash
docker service create \
  --name boundary-example \
  --replicas 3 \
  --publish published=18099,target=80,protocol=tcp,mode=ingress \
  nginx:stable-alpine
```

Lệnh này khai báo một **service cần ba tasks**, không phải ba lệnh `docker run` trên ba hosts đã chỉ định thủ công. Swarm cố tạo các tasks và duy trì desired count theo khả năng các nodes.

**Không chạy nguyên lệnh trên production:** tên/cổng có thể trùng, image tag mutable và ingress mở endpoint trên các Swarm nodes theo cấu hình network/firewall. Phải dùng cluster lab riêng hoặc kế hoạch triển khai được duyệt.

### 13.2 Replicated và global service

- **Replicated:** chạy một số tasks mong muốn, ví dụ ba replicas API.
- **Global:** một task trên mỗi node đủ điều kiện; thường phù hợp một số node-level collectors/edge agents.

Chế độ global **không biến node chết thành node healthy** và không đảm bảo mọi node có đủ resources. Với node availability/drain, placement constraints và failures, số tasks thực tế có thể nhỏ hơn mong muốn.

### 13.3 Routing mesh không đồng nghĩa end-to-end availability

Swarm `mode=ingress` cho phép published port nhận traffic ở một node ngay cả khi task nằm ở node khác. Nhưng cần:

- Node và ingress overlay hoạt động.
- Firewall client-to-node và node-to-node cho phép đúng traffic.
- Service có running backend tasks.
- Task/ứng dụng lắng nghe đúng target port.
- Health/readiness phù hợp.
- External LB loại nodes/network paths lỗi khi cần.

Swarm published port cung cấp **một lớp routing**, không cấp TLS certificate, session affinity L7 hoặc sửa lỗi của database.

### 13.4 Manager quorum và data plane

Một Swarm có thể tiếp tục phục vụ traffic qua những tasks đã chạy trong một số trường hợp manager/control plane gặp sự cố. Nhưng khi manager quorum không đủ, **các thay đổi desired state và scheduling mới có thể bị cản trở**.

Do đó, cần xem riêng:

- Data plane: request thực vẫn được chuyển tới ứng dụng không?
- Control plane: có thể đặt task mới, update service và quản lý cluster không?
- Node health: task đang chạy ở đâu?
- Storage/network/registry: replacements có thể khởi động thành công không?

**Không khẳng định “Swarm quản lý ba nodes” thì mất một manager bất kỳ luôn vô hại.** Thiết kế số manager/quorum/failure domains cần theo tài liệu/khả năng phiên bản và được kiểm thử.

### 13.5 Placement không mặc định phân tán đúng ý

`docker service create --replicas 3` không phải bằng chứng ba replicas ở ba nodes khác nhau. Hãy xem `docker service ps` và placement preferences/constraints.

Một service có thể cần node labels, resource reservations và spreading policy. Nếu policy chặt quá mà cluster ít nodes, task có thể pending. Nếu policy mềm quá, nhiều tasks có thể bị đặt chung một failure domain.

### 13.6 Swarm healthcheck và automatic replacement

Swarm có thể phản ứng với task/container failure, task state và healthcheck theo cách orchestration tương ứng. Tuy nhiên:

- Probe quá nông: app vẫn lỗi nghiệp vụ, scheduler coi task ổn.
- Probe quá nhạy: API/database chậm ngắn hạn làm container restart liên tục.
- Readiness ở tầng HTTP L7 chưa chắc được external LB sử dụng.
- Replacement task cần pull image, attach network/storage và startup hoàn tất.
- Nếu host chết mà không còn node đủ capacity, service vẫn thiếu replicas.
- Health status/rollback policy không phục hồi các external side effects trước đó.

Đây là **dịch vụ reconciliation** ở cấp cluster, không phải chứng minh service SLO đạt.

## 14. Kubernetes và các nền tảng điều phối khác: cùng mục tiêu, API khác

### 14.1 Các primitive cơ bản

Ở mức kiến trúc, Kubernetes thường có:

- **Deployment:** desired replicas và rolling updates cho nhóm workloads thích hợp.
- **ReplicaSet:** duy trì số Pods mong muốn dưới quản lý Deployment.
- **Pod:** đơn vị đặt lịch chạy một hoặc nhiều containers, chia sẻ một số namespaces/resources.
- **Scheduler:** chọn Node cho Pod theo resources/constraints/policy.
- **Service:** endpoint nội bộ có tính ổn định tương đối, định tuyến tới endpoints được chọn theo labels/readiness.
- **Ingress/Gateway:** mô hình định tuyến HTTP/TCP tùy API/controller được cài; **không tự có mọi tính năng chỉ vì tạo object**.
- **ConfigMap/Secret:** dữ liệu cấu hình/credential theo cơ chế API và security policy.
- **PersistentVolume/PersistentVolumeClaim:** yêu cầu/tích hợp storage; không tự cung cấp DB replication.
- **StatefulSet:** identity/storage/order semantics dành cho một số stateful workloads, không tự xử lý consistency của database.
- **HPA:** autoscaling pods khi metrics/adapter được cấu hình hỗ trợ; **không tự bật mặc định cho mọi Deployment**.

Mục tiêu chung là **desired state + controllers + scheduler**, nhưng cách định nghĩa, bảo mật, networking, rollout, autoscaling và runtime khác Swarm.

### 14.2 Ví dụ Deployment minh họa reconciliation

```yaml
# Ví dụ kiến trúc, KHÔNG deploy khi chưa có image digest thật và policy.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: example-api
  template:
    metadata:
      labels:
        app: example-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<verified-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
          resources:
            requests:
              cpu: "250m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
```

Đây là **manifest minh họa**: reference digest là placeholder, app image chưa xác định, thiếu Service/Ingress/namespace/security policy, probe/startup/shutdown chưa được kiểm chứng. Không chạy một Deployment production chỉ từ đoạn này.

Ý nghĩa:

- `replicas: 3`: desired number.
- `maxSurge`/`maxUnavailable`: giới hạn overlap và giảm số lượng trong rollout theo chính sách.
- `readinessProbe`: cung cấp thông tin để Service/endpoint controller hạn chế route tới Pod chưa ready theo cơ chế cluster.
- `livenessProbe`: có thể khiến container bị restart khi probe liên tục thất bại.
- `resources.requests`: giúp scheduler tính năng lực đặt Pods.
- `resources.limits`: giới hạn tài nguyên khi runtime hỗ trợ, không làm workloads tự nhanh hơn.

**Điểm khác Docker Engine standalone:** Kubernetes có các controllers/schedulers quản lý desired Pod/Deployment state ở cấp cluster. Nhưng nếu database shared volume không attach được ở node mới, Pod replacement có thể Pending.

### 14.3 ReplicaSet không hiểu mỗi lệnh nghiệp vụ

Với một API có ba Pods, Deployment có thể khôi phục đủ ba Pods sau sự cố. Nhưng nếu **mỗi Pod lại tự chạy cùng một job email khi startup**, scaling/replacement có thể gây gửi email trùng.

Cần ứng dụng biết leader election, distributed lease, queue ACK/deduplication hoặc tách worker service phù hợp. Orchestration không tự thay đổi semantics của code.

### 14.4 StatefulSet không đồng nghĩa database HA

StatefulSet có thể giữ định danh và storage claim ổn định cho Pods, nhưng:

- PostgreSQL/MySQL replication không tự hình thành từ việc có ba Pods.
- Cần leader election/fencing/split-brain protection theo database platform/operator.
- ReadWriteOnce volume chỉ có những khả năng attach được storage backend cung cấp.
- Pod mới không bảo đảm database đã recover WAL/replication.
- Backup/PITR/restore vẫn cần quản trị.
- Storage driver lỗi hoặc zone mất có thể không thể attach volume sang zone khác.

Nếu database là hệ thống quan trọng, ưu tiên **managed HA database hoặc database operator đã được kiểm chứng** khi phù hợp năng lực vận hành, thay vì tự nhân bản DB containers rồi gọi là HA.

### 14.5 Kubernetes cũng có SPOF nếu cấu hình yếu

Các ví dụ:

- Cluster chỉ có một Node.
- Self-managed control plane nằm trên một máy không dự phòng.
- Tất cả Pods bị schedule cùng một node/zone.
- Một Ingress controller instance không dự phòng.
- Một storage class không có khả năng phục hồi qua node failure.
- Secret/certificate hết hạn trên mọi Pods.
- Image registry outage làm replacements không pull được.
- HPA scale lên nhưng cluster không có capacity/nodes.

**Tên nền tảng không bảo đảm availability**. Đòi hỏi topology, resource management, observability và kiểm thử fault scenarios.

## 15. Bảng quyết định: Docker Engine, Compose, Swarm và Kubernetes

| Khía cạnh | Docker Engine đơn lẻ | Docker Compose standalone | Docker Swarm | Kubernetes |
| --- | --- | --- | --- | --- |
| Phạm vi quản lý | Một daemon host | Một ứng dụng nhiều containers trên một Engine | Services/tasks trên Swarm nhiều nodes | Workloads/resources qua Kubernetes API cluster |
| Container/image lifecycle | Có | Có, qua Engine | Có, qua tasks/Engine | Có, qua node runtime/kubelet |
| Desired service replicas | Không phải cluster policy | Có thể `--scale` trên một Engine | **Có**, theo replicated/global services | **Có**, Deployment/StatefulSet/khác |
| Cross-node scheduling | Không | Không | Có, theo scheduler/constraints | Có, theo scheduler/policies |
| Thay task khi node chết | Không tự sang host khác | Không tự sang host khác | Có thể, nếu control plane/capacity/network cho phép | Có thể, nếu controllers/scheduler/capacity/storage cho phép |
| Healthchecks | Docker HEALTHCHECK | Docker healthcheck, startup dependency support | Healthchecks/task reconciliation theo Swarm | Startup/liveness/readiness probes và controllers |
| Chỉ unhealthy là restart? | **Không mặc định** | **Không mặc định** | Phụ thuộc task/service health policy/runtime | Có thể restart qua livenessProbe theo policy |
| Load balancing tích hợp | Publish host port, không cluster LB | Network/service DNS tại Engine; LB ngoài nếu cần | Routing mesh/VIP, service discovery | Service/network proxy hoặc CNI, ingress/gateway tùy cài đặt |
| Rolling update | Script/tool bên ngoài | Recreate/apply model, không rolling cluster | Có update_config/rollback policies | Deployment rolling/canary qua controller/tool bổ sung |
| Auto-scale theo metrics | Không mặc định | Không mặc định | Không mặc định như HPA; cần automation riêng | Có thể cấu hình HPA + metrics và node scaling integration |
| Failure domain constraints | Không | Không đa node | Placement constraints/preferences | Affinity/anti-affinity/topology spread policies |
| Persistent data | Volumes/bind mounts | Volumes/bind mounts | Volumes/drivers với node locality/attach constraints | PV/PVC/CSI với backend capabilities |
| DB consistency/backup | Không tự | Không tự | Không tự | Không tự |
| TLS/cert/signing | Cần cấu hình | Cần cấu hình | Cần cấu hình theo tầng | Cần cấu hình/controllers/policy theo tầng |
| Phù hợp điển hình | Local/dev, single-host workloads | Dev/test và single-host ứng dụng đơn giản | Cluster services dùng Docker-native workflow | Hệ nhiều workload/teams cần ecosystem/policies/controllers |
| Chi phí vận hành | Thấp hơn với ít thành phần | Thường tương đối thấp | Cluster/quorum/network cần quản trị | Nhiều thành phần và policy, cần kỹ năng hoặc managed service |

Bảng này so **khả năng kiến trúc khái quát**, không phải benchmark hay tuyên bố rằng mọi version/plugin/distribution có tính năng giống nhau. Chọn nền tảng dựa vào **threat model, budget, đội vận hành và SLO**, không chỉ dòng “có scheduler”.

### 15.1 Vì sao không đi thẳng tới nền tảng phức tạp nhất?

Kubernetes/Swarm có thể giảm manual operations ở cấp cluster, nhưng đồng thời tạo thêm:

- Control-plane upgrades/backup.
- Networking/storage drivers và lifecycle policies.
- Registry authentication/digest management.
- Monitoring nhiều lớp.
- Secrets/RBAC/namespace policies.
- Failure modes của scheduler/overlay/quorum.
- On-call runbooks và capacity planning.

Với một ứng dụng nội bộ chấp nhận downtime và có backup/runbook tốt, Compose có thể đáp ứng tốt hơn về tổng chi phí/rủi ro. Nhưng với một giao dịch quan trọng không chấp nhận mất một host, chỉ dùng Compose trên một VM **không đáp ứng yêu cầu về topology**.

## 16. Stateful workload: điều phối container không thay database HA

### 16.1 Stateless API không phải lúc nào cũng stateless thật

Một API được gọi là stateless khi **request processing không phụ thuộc state chỉ tồn tại ở một instance**. Các yếu tố phá giả định:

- Upload files lưu ở local writable layer thay vì object store/shared storage.
- Session/counter trong RAM của replica.
- Queue job state chỉ được giữ trong process memory.
- File lock/lease không được lưu durable hoặc không có fencing.
- Cron/scheduled job chạy trên mọi replica.
- Credentials/config chỉ có trên một node.
- Temporary file cần có ở request tiếp theo nhưng không được chia sẻ.

Khi scheduler tạo replica ở node khác, những dữ liệu local này không tự di chuyển theo.

### 16.2 Named volume không phải distributed storage mặc định

Docker named volume dùng local driver thường được quản lý tại daemon host. Hai hosts cùng có volume tên `db_data` không có nghĩa chúng đang chia sẻ **một volume chứa cùng dữ liệu**.

Khi task DB bị schedule lên node khác:

- Local volume cũ có thể không có mặt trên node mới.
- Một volume cùng tên có thể được tạo rỗng hoặc chứa dữ liệu khác.
- Network/plugin storage có thể có attach restrictions.
- Multi-writer trên filesystem không hỗ trợ có thể gây corruption.
- Data restore cần storage operations và ứng dụng phối hợp.

**Không di chuyển database bằng cách tạo volume cùng tên ở node mới.** Dùng storage backend/replication/backup theo thiết kế.

### 16.3 RPO nằm ở lớp data protection

Giả sử API có ba replicas trên ba hosts, nhưng PostgreSQL primary chỉ lưu trên một disk không backup. Khi disk hỏng, scheduler có thể tái tạo API tasks nhưng dữ liệu đặt hàng mất.

Cần:

1. Định nghĩa RPO theo nghiệp vụ.
2. Chọn backup strategy (logical/physical/PITR) phù hợp database.
3. Theo dõi backup job success và độ tuổi backup.
4. Thử restore trên môi trường tách biệt.
5. Cấu hình replication/quorum khi cần giảm downtime/data loss.
6. Có fencing/leader election, tránh split brain.
7. Kiểm tra consistency của state sau recovery.
8. Bảo vệ credentials/encryption/offsite/immutable backups.

Backup không thay replication cho uptime; replication không thay backup chống xóa/corruption do người dùng hoặc malware.

### 16.4 Queue và asynchronous jobs cần crash-safe semantics

Khi orchestrator reschedule worker, message broker có thể giao lại jobs. Nếu side effect đã commit trước khi ACK, job có thể bị thực thi lần hai. Nếu ACK trước side effect, job có thể mất khi worker chết.

Cần:

- Transaction/idempotency key/deduplication.
- NACK/requeue/visibility timeout và dead-letter queue.
- Consumer group rebalancing phù hợp.
- Graceful shutdown ngừng fetch trước khi stop.
- Checkpoint jobs dài.
- Metrics duplicate/lag/retry.
- Không lưu công việc duy nhất trong writable layer của container.

Nhiều workers tăng throughput/availability, nhưng **không tự đạt exactly-once processing**.

### 16.5 Cơ sở dữ liệu replication vẫn cần capacity và test failover

Một hệ DB HA có thể có:

- Leader/primary và follower/replicas.
- Sync hoặc async replication với trade-offs.
- Quorum/election, fencing và backup.
- Read/write endpoint hoặc proxy failover.
- Client reconnect/transaction retry logic.
- Hạn mức RPO/RTO theo loại lỗi.

Khi primary lỗi, promotion sang replica có thể tốn thời gian hoặc bỏ sót một số writes nếu replication async. Không suy ra có orchestrator là không mất một transaction nào. Cần diễn tập **network partition, replica lag, failover và restore** theo database product.

## 17. Autoscaling và độ sẵn sàng khi tải tăng đột biến

### 17.1 Auto-restart, self-healing và autoscaling khác nhau

- **Auto-restart:** khởi động lại process/container khi thỏa điều kiện.
- **Self-healing ở cấp service:** đối chiếu desired replicas, phát hiện nhiệm vụ thất bại và thay tasks khi có khả năng.
- **Horizontal autoscaling:** thay đổi desired replicas theo load/metrics/policy.
- **Node autoscaling:** bổ sung/bớt machines để đáp ứng pod/task scheduling.
- **Load shedding:** chủ động từ chối/bảo vệ một số traffic khi vượt capacity.
- **Backpressure:** hạn chế tốc độ producer để downstream không bị quá tải.

Một Swarm service có replicas cố định và controller giữ số lượng không có nghĩa nó **tự tăng replicas khi CPU 90%**. Kubernetes HPA cũng phải có metrics/target/resources và được cài đúng; nó không cứu một app không scale được do DB bottleneck.

### 17.2 Kiến trúc chịu tải cần nhiều chỉ số

Ví dụ queue worker có thể scale dựa trên:

- Queue depth và tuổi message.
- Thời gian xử lý trung bình/p95.
- Độ trễ downstream DB/API.
- CPU/RAM và worker concurrency.
- Tỷ lệ retry/dead-letter.
- Available nodes và container startup time.

Chỉ nhìn CPU có thể bỏ lỡ queue backlog lớn khi worker bị block vì network/DB. Chỉ tăng replicas theo queue depth có thể khiến DB connection pool quá tải.

### 17.3 Hysteresis và cooldown chống scale oscillation

Nếu autoscaler tăng replicas ngay khi CPU vượt ngưỡng và giảm ngay khi CPU xuống, traffic spike có thể làm số Pods/containers dao động liên tục:

- Startup/warm-up làm tăng tải thêm.
- Cache cold làm latency xấu đi.
- DB connections tăng/giảm mạnh.
- Rolling update đồng thời với autoscale khó dự báo.
- Image pulls/network saturate.

Cần **cooldown/hysteresis, resource requests, max replicas, rate limits và metrics đúng**. Nền tảng điều phối chỉ thực hiện policy đã thiết kế; sai policy tạo ra bất ổn mới.

### 17.4 Khi tải vượt giới hạn hạ tầng

Giả sử mọi nodes đều hết RAM. Việc đặt `replicas: 20` có thể tạo tasks Pending mà không giảm error rate. Kế hoạch cần:

1. Có capacity headroom.
2. Quota và autoscaler giới hạn số instances.
3. Node scaling/provisioning theo thời gian dự kiến.
4. Queue/backpressure và bulkhead limits.
5. Caching hợp lệ.
6. DB pooling và downstream limits.
7. Load shedding có ưu tiên nghiệp vụ.
8. SLO/alerts với time-to-exhaustion.

**Orchestrator không tạo tài nguyên vật lý từ lệnh scale.**

## 18. Lab A — Compose cho thấy restart policy khác health và host-level HA

**Mục tiêu:** tạo hai containers BusyBox trên một Docker Engine lab: container `crashloop` chủ động exit nonzero để quan sát restart policy; container `unhealthy` vẫn sống nhưng healthcheck luôn thất bại, cho thấy **health status không tự buộc standalone Engine restart container**.

**Yêu cầu an toàn:** Docker Engine/Compose trên host cá nhân hoặc VM **dành riêng**, Docker context đúng, image `busybox:1.36` pull được, đủ ít nhất vài chục MB disk trống. Lab **không publish port, không mount Docker socket, không dùng privileged, không tạo volume chứa dữ liệu**. Nếu tên project trùng tài nguyên hiện có, đổi tên trong file và lệnh, không xóa của người khác.

### 18.1 File Compose nhỏ

Tạo thư mục riêng `boundary-compose-lab-009` và file `compose.yaml`:

```yaml
name: boundary-compose-lab-009

services:
  crashloop:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "crashloop started"
        sleep 12
        echo "crashloop exits with code 42"
        exit 42
    restart: "on-failure:3"

  unhealthy:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "unhealthy demo is alive"
        sleep 3600
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/ready.flag"]
      interval: 3s
      timeout: 1s
      retries: 2
      start_period: 1s
    restart: unless-stopped
```

Phân tích:

- `crashloop` chạy hơn 10 giây rồi exit 42; Docker restart policy có cơ sở áp dụng theo lifecycle của container. `on-failure:3` giới hạn số lần retry theo Docker behavior được hỗ trợ.
- `unhealthy` có PID 1 đang chạy `sleep` nhưng không có file `/tmp/ready.flag`, nên healthcheck trả lỗi và container có thể chuyển sang `unhealthy`.
- `restart: unless-stopped` **không vì health=unhealthy mà tự restart container** trong standalone Engine.
- Không có published ports hoặc external LB, vì mục tiêu là quan sát **ranh giới Engine/health** chứ không tạo một service production.

### 18.2 Preflight

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
```

Chỉ tiếp tục nếu daemon là **host lab đúng** và project name thuộc bạn. Không dùng remote production context chỉ vì Docker CLI trên laptop có thể kết nối nó.

### 18.3 Khởi động và quan sát

```bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=30
```

Sau hơn khoảng thời gian 12 giây của `crashloop`, quan sát tiếp:

```bash
docker compose ps -a
docker compose logs --timestamps --tail=60 crashloop

docker inspect \
  --format '{{.RestartCount}} {{.State.Status}}' \
  "$(docker compose ps -a -q crashloop)"
```

Kết quả thực còn phụ thuộc Docker Engine/Compose version, thời điểm bạn quan sát và backoff logic. **Không gán một số lần restart chính xác tại một timestamp cố định**. Với ba retries, cuối cùng crashloop sẽ không tiếp tục restart theo policy.

### 18.4 Chứng minh unhealthy nhưng process vẫn running

```bash
docker compose ps -a

docker inspect \
  --format '{{.State.Status}} {{json .State.Health}}' \
  "$(docker compose ps -a -q unhealthy)"
```

Khi healthcheck đã chạy đủ lần, bạn có thể thấy `Status=running` đồng thời `Health.Status=unhealthy`. Điều này minh họa một process sống **không đồng nghĩa sẵn sàng phục vụ**, và Engine standalone **không tự triển khai một application replacement ở host khác**.

**Không gọi `docker kill` hoặc cố làm hỏng host để chứng minh failure**. Lab không cần mô phỏng host mất điện. Chỉ cần suy luận: khi Docker daemon/host không còn hoạt động, restart policy trên chính host đó cũng không thể tạo container ở node khác.

### 18.5 Vì sao lab này không phải HA test?

- Chỉ có **một Docker Engine/host**.
- Không có external LB hoặc nhiều backend replicas.
- `crashloop` là fault injection được mã hóa sẵn; không đại diện mọi lỗi ứng dụng.
- `unhealthy` chứng minh health classification không tự sửa dịch vụ.
- Không có stateful database hoặc RPO/RTO đo thật.
- Không có recovery path sau host failure.

Bài học là **restart policy và healthcheck là primitives hữu ích, nhưng chưa phải service-level availability guarantee**.

### 18.6 Dọn đúng project lab

```bash
docker compose down
```

Project không khai báo volumes và không có state nghiệp vụ. Không chạy `docker system prune` hoặc `docker image prune -a` trên host dùng chung để dọn riêng lab. Nếu muốn giữ logs làm bài tập, lưu theo kênh học nội bộ; không có secrets trong dữ liệu giả.

## 19. Lab B — Swarm: quan sát desired replicas và rolling task replacement

**Mục tiêu:** trên một Swarm lab nhiều nodes được cấp quyền, tạo service có ba replicas, quan sát placement, thử một lần update service spec để Swarm thay tasks theo policy, và quan sát điều xảy ra khi **một worker node được đặt ở trạng thái drain**.

**Yêu cầu an toàn:** cụm Swarm lab tách biệt gồm một manager và ít nhất hai workers trong private network; có đủ capacity để chạy ít nhất ba nginx tasks kể cả khi một worker drain; published TCP port `18099` trống; các Docker/Swarm network ports được cấu hình an toàn theo môi trường lab; có thể pull `nginx:stable-alpine` từ tất cả nodes. **Không init/force-leave/drain node của production**, không dùng image của cluster thật làm mẫu và không publish API quản trị.

### 19.1 Xác minh context và topology

Trên manager của Swarm lab:

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
docker node ls
docker service ls
```

Chỉ tiếp tục khi service name `boundary-swarm-lab-009` chưa tồn tại, cổng `18099/tcp` không xung đột và nodes là của lab. Nếu cluster chưa sẵn sàng, cần thiết lập **một cluster riêng theo quy trình quản trị**; bài tập không yêu cầu sửa/firewall/khởi tạo một Swarm đang chạy khác.

### 19.2 Khai báo service có desired replicas

```bash
docker service create \
  --name boundary-swarm-lab-009 \
  --replicas 3 \
  --publish published=18099,target=80,protocol=tcp,mode=ingress \
  --update-parallelism 1 \
  --update-delay 5s \
  --update-order start-first \
  --update-failure-action rollback \
  nginx:stable-alpine
```

Đọc ý nghĩa:

- `--replicas 3`: desired task count cấp Swarm.
- `--publish ... mode=ingress`: published endpoint có routing mesh giữa nodes.
- `--update-parallelism 1`: điều phối update theo nhóm một task trong trường hợp tương ứng.
- `--update-order start-first`: tạo new task trước old task stop theo strategy.
- `--update-failure-action rollback`: rollback theo failure criteria của Swarm, không theo mọi business error.
- Nginx default page trả nội dung giống nhau, **không thể chứng minh request được cân bằng 1/3 chỉ bằng HTTP 200**.

Đây là image tag để học; hệ thống thật cần push/pin image digest được kiểm thử và có rollback/registry policy.

### 19.3 Đọc observed state

```bash
docker service ls
docker service ps --no-trunc boundary-swarm-lab-009

docker service inspect \
  --format '{{json .Spec.Mode}}' \
  boundary-swarm-lab-009

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  boundary-swarm-lab-009
```

Đối chiếu:

- Desired 3 replicas.
- Running tasks thực tế và node placement.
- Published endpoint đúng port/mode.
- Task errors hoặc pending nếu resources/registry/network thiếu.
- Có chạy trên nhiều nodes hay không.

**Không mặc định Swarm scheduler đã spread hoàn hảo qua mỗi node.** Hãy dùng quan sát `docker service ps` trước khi nói service chịu được node failure nào.

### 19.4 Test external endpoint từ client trong lab

```bash
curl -i --connect-timeout 3 \
  http://<reachable-lab-node-ip>:18099/
```

`<reachable-lab-node-ip>` là placeholder cho một node được client phép truy cập. HTTP 200 chứng minh một đường request đã hoạt động, không chứng minh tất cả nodes/availability domains khỏe. Với multi-node lab, thử từ client đến nhiều node IP khác nhau.

### 19.5 Cập nhật service để quan sát rolling replacement

Không cần build image khác cho phần trình diễn controller; có thể thay một environment variable giả:

```bash
docker service update \
  --env-add LAB_REVISION=iteration2 \
  boundary-swarm-lab-009
```

Khi task template thay đổi, Swarm thực hiện rolling update theo policy. Theo dõi:

```bash
docker service ps --no-trunc boundary-swarm-lab-009
docker service inspect --pretty boundary-swarm-lab-009
```

Environment variable `LAB_REVISION` là **dữ liệu giả**. Nginx default không hiển thị nó; bài lab quan sát **task replacement**, **không phải hành vi nghiệp vụ v2**. Để kiểm thử deploy phiên bản thật, build/push image mới tới registry theo digest và cập nhật image reference theo release procedure.

### 19.6 Mô phỏng một worker cần bảo trì bằng drain (lab riêng)

Đây là bước **có tác động scheduling**; chỉ thực hiện trong cluster **lab hoàn toàn thuộc quyền quản trị**, sau khi xác minh worker đó **không chạy bất kỳ workload nào ngoài lab**.

Chọn **worker node có task** từ kết quả `docker service ps` và xác minh ID/tên. Sau đó:

```bash
docker node update \
  --availability drain \
  <verified-lab-worker-node>

docker service ps --no-trunc boundary-swarm-lab-009
docker service ls
```

Swarm sẽ cố xử lý các tasks theo trạng thái node/drain và desired replicas. Nếu vẫn đủ healthy nodes/capacity, task có thể được bố trí lại. Nếu không đủ resources hoặc constraints, desired count có thể **không đạt**.

**Bước này không mô phỏng đầy đủ việc host mất điện**: manager có thể gửi drain có chủ đích, còn host failure thật có network detection/recovery timing khác. Đây chỉ là cách quan sát scheduler/reconciliation có kiểm soát.

### 19.7 Phục hồi node availability và cleanup

Khi kết thúc thí nghiệm:

```bash
docker node update \
  --availability active \
  <verified-lab-worker-node>

docker service rm boundary-swarm-lab-009
docker service ls
```

Khôi phục node availability theo đúng owner/lab policy. Không dùng `docker swarm leave --force` hoặc `docker node rm` chỉ để gỡ một service. Lệnh remove service có thể cần thời gian để tasks hoàn toàn biến mất.

### 19.8 Kết quả cần phân biệt

| Điều quan sát | Compose Lab A | Swarm Lab B |
| --- | --- | --- |
| Desired replicas đa node | Không | Có |
| Restart một process lỗi | Engine restart policy | Task/service lifecycle theo Swarm |
| Node drain đưa tasks sang node khác | Không có cluster scheduler | Có thể, nếu có node/capacity |
| Mở port tới nhiều nodes | Không tự | Có ingress routing mesh |
| Healthcheck tự bảo đảm nghiệp vụ | Không | Cũng không |
| Data volumes được tự replicate | Không | Không |
| Zero-downtime được bảo đảm | Không | Không |
| Phải monitoring/backup riêng | Có | Có |
| Phải bảo vệ Docker API/cluster control plane | Có | Có |

## 20. Lab C — Tabletop: ba kịch bản để kiểm chứng ranh giới sẵn sàng

**Mục tiêu:** thực hành phân tích sự cố trên giấy hoặc staging, **không cần phá server thật**. Thảo luận đủ ba cấp: *phát hiện → tự phục hồi trong phạm vi nền tảng → kết quả phía người dùng và dữ liệu*.

### 20.1 Kịch bản A: app deadlock, process vẫn alive

```text
T = 00:00  API stopped answering checkout requests
T = 00:10  docker ps vẫn báo Up
T = 00:20  /ready trả 503, /live có thể vẫn 200
T = 00:30  Load balancer loại backend nếu dùng readiness
T = 00:40  Controller có thể/không thể thay task tùy probe policy
```

Câu hỏi:

- Docker restart policy chỉ dựa exit có giúp không?
- Healthcheck đang kiểm tra process hay business?
- Có thể loại backend mà không kill app để requests cũ drain không?
- Việc restart task có sửa deadlock gốc không?
- Ai quyết định root cause và release fix?

**Kết luận:** health/readiness/LB/controller là **những lớp khác nhau**. Không dùng một process state để thay thế tất cả.

### 20.2 Kịch bản B: node bị mất kết nối

```text
3 API replicas
Node A: API1
Node B: API2
Node C: API3

Node B mất kết nối khỏi cluster.
```

Kiểm tra các câu hỏi:

1. Client đang dùng public IP của node B hay external LB?
2. DNS/LB bao lâu mới loại backend B?
3. Orchestrator bao lâu xem node/task B là unavailable?
4. Nodes A/C có đủ CPU/RAM để nhận replacement không?
5. Registry/secret/network/storage có sẵn để tạo task mới không?
6. Có RTO cho tình huống network partition không?
7. Nếu B trở lại với state cũ, có cần fencing/reconciliation không?
8. Database/queue đang ở node nào?

**Kết luận:** rescheduling chưa phải failover thành công nếu client path hoặc state không phục hồi.

### 20.3 Kịch bản C: DB storage bị mất

```text
API: 3 healthy replicas qua 3 nodes
Database: 1 primary, local volume, không có backup/replication
DB host mất disk vĩnh viễn
```

Orchestrator có thể giữ API đủ ba replicas, nhưng checkout phụ thuộc DB và thất bại. Không thể khôi phục dữ liệu từ image app.

Phải giải quyết:

- RPO có thể chấp nhận và dữ liệu còn từ đâu?
- Có backup/PITR đã thử restore không?
- Có DB HA/failover mechanism không?
- Endpoint DB được chuyển bằng cách nào?
- Schema/app version sau restore có tương thích không?
- Có đối chiếu transactions đã gửi trước sự cố không?

**Kết luận:** một API cluster “xanh” không chứng minh hệ thống dữ liệu an toàn hoặc sẵn sàng.

### 20.4 Ghi kết quả tabletop

```text
Scenario: <A/B/C>
Business impact: <which SLO violated>
Detection signal: <probe/metric/alert>
Expected action: <restart/reschedule/reroute/restore>
Actual evidence required: <logs, task states, client metrics>
Recovery dependency: <nodes, registry, network, DB, backups>
RTO/RPO target: <approved values>
Manual intervention: <owner/escalation>
Rollback/recovery: <tested steps>
Gap / next action: <ticket>
```

Đây là mẫu ghi nhận, không phải dữ liệu thực. Một tabletop tốt kết thúc bằng **điều kiện kiểm chứng và owner rõ**, không chỉ câu “Swarm sẽ tự xử lý”.

## 21. Các lỗi vận hành thường gặp và lý do restart container chưa đủ

| Triệu chứng | Điều dễ kết luận sai | Chẩn đoán có căn cứ | Hướng khắc phục |
| --- | --- | --- | --- |
| Container `Up` nhưng HTTP 500 | Docker chạy thì app khỏe | Request tracing, readiness, DB errors | Sửa nghiệp vụ/dependency |
| Container healthy nhưng checkout sai | Probe pass nên SLO đạt | Business SLI/synthetic tests | Quality gate, rollback/fix-forward |
| App process exit và tự restart | Hệ thống đã có HA | Host failure simulation/tabletop | Multi-node/topology theo yêu cầu |
| Container unhealthy vẫn `Up` | Restart policy bị lỗi | Health vs State.RestartCount | Dùng controller/readiness đúng policy |
| Compose `depends_on` đã healthy lúc startup | Dependency luôn tồn tại | DB/queue monitoring sau startup | Retry/backoff, HA dependency |
| Compose scale 3 nhưng mất node là mất cả API | Ba containers là ba failure domains | Placement/host identity | Multi-node scheduler và LB |
| Compose scale gặp port already allocated | Scale không hoạt động | Fixed host port mapping | Proxy network, multi-backend design |
| Service 3 replicas nhưng đều cùng node | Scheduler tự động spread cứng | Service task placement | Hard/soft topology policy |
| Service replicas `3/3` nhưng client timeout | Replica count đủ là đủ | LB/DNS/firewall/overlay/MTU | Điều tra từng tầng network |
| Worker node chết, task mới Pending | Orchestrator “không self-heal” | Resources/constraints/registry | Cấp capacity hoặc sửa placement |
| Swarm manager quorum mất | Tất cả runtime lập tức chết | Data-plane vs control-plane status | Quorum recovery theo runbook |
| Swarm ingress port mở nhưng backend không trả | Routing mesh bảo đảm app | Service ps, app listen, underlay | Sửa task/network/readiness |
| Kubernetes Pod `Running` nhưng không Ready | Pod chạy thì đã phục vụ | Readiness probe/Service endpoints | Startup/dependency logic |
| Kubernetes HPA không tăng pods | K8s luôn autoscale | HPA object, metrics, targets | Cấu hình metrics/HPA nếu cần |
| Pods Pending khi autoscale | HPA thiếu tính năng | Node capacity, requests, quotas | Capacity scaling/limits |
| LB vẫn route tới node hỏng | Scheduler sẽ đổi DNS | LB health/TTL/backend list | External LB failover policy |
| Rolling update gây 502 | Controller tự drain HTTP | Client errors, readiness, stop timing | Pre-drain/grace/more capacity |
| Start-first không đặt được task mới | Swarm rollout có lỗi ngẫu nhiên | Host-published fixed port conflict | Stop-first/port architecture |
| Rollback image không cứu DB | Orchestrator rollback mọi data | DB migrations/events | Expand-contract, backups |
| Replicated DB mất dữ liệu | Có 3 containers nghĩa 3 copies an toàn | DB replication/quorum/storage | Thiết kế DB HA/PITR |
| Named volume cùng tên trên 2 hosts không chia data | Volume name là shared storage | Volume driver/mount source | Storage/DB replication phù hợp |
| Node mới không pull được image | Scheduler sẽ tự build lại | Registry auth/digest/platform | Push immutable images, credentials |
| OOM kill lặp liên tục | Cứ restart nhiều lần sẽ khỏi | OOMKilled, RAM metrics | Capacity/limits/app leak fix |
| File uploads biến mất khi task chuyển node | Container volume tự move | App mount path/driver | Object store/shared durable storage |
| Session user mất khi scale | Load balancing luôn sticky | Session locality/affinity | External shared session store |
| Queue jobs chạy trùng sau failover | Reconcile có exactly-once | ACK/DB timeline | Deduplication/outbox/inbox |
| Cron chạy ba lần vì ba replicas | Scheduler chia cron đúng 1 lần | Logs/leader ownership | Leader/queue/scheduler riêng |
| RTO sau node loss vượt mục tiêu | Có three nodes là instant failover | Detection + reschedule + warmup timings | Optimize readiness/LB/capacity |
| Deploy xanh nhưng registry unavailable | App hiện chạy nên không ảnh hưởng | Can a replacement pull image? | Registry replication/retention/offline plan |
| DNS TTL gây lỗi sau chuyển node | Docker có load balancer là đủ | Client cache/resolver/edge metrics | LB/DNS failover architecture |
| Docker API exposed trên TCP 2375 | Chỉ nội bộ chắc an toàn | Network reachability/audit | Không để daemon API mở không TLS |
| CI gắn host docker.sock | Job chỉ build nên không rủi ro | Raw Docker API permissions | Isolated/trusted builder |
| Disaster recovery chỉ có file backup | Đã có backup là restore được | Restore drill và data checksums | Thử restore theo RPO/RTO |
| Data corruption lan sang replicas | Replication chống mọi mất dữ liệu | Replica state/audit/backup history | Immutable/offsite backups, PITR |
| Orchestrator tự restart API khi DB chậm | Restart sẽ sửa DB | DB metrics and app health | Circuit breakers/backpressure |
| Canaries vẫn lỗi vì v2 viết schema mới | Canary luôn rollback được | Schema compatibility | Expand-contract/change gating |
| Scale lên nhưng latency càng xấu | Thêm replica luôn nhanh hơn | DB pool/load, node CPU | Capacity/limits/concurrency tuning |

### 21.1 Phân biệt lỗi có thể tự phục hồi và lỗi cần con người

**Có thể tự phục hồi trong phạm vi policy:** process crash, một task chết, node drain/failure khi còn nodes, một replica unhealthy bị loại theo cơ chế, một rollout failure quan sát được.

**Cần can thiệp/thiết kế khác:** code bug lặp lại ở mọi replicas, DB corruption, mất backup, thiếu tổng capacity, zero-day compromise, network partition phá quorum, migration không tương thích, business SLO regression không bị healthcheck phát hiện.

Nếu cứ restart code lỗi hàng nghìn lần, bạn có thể làm incident nặng hơn và mất forensic evidence.

### 21.2 Không nhầm symptom và nguyên nhân

Ví dụ `CrashLoopBackOff` trong Kubernetes hoặc Swarm task restart liên tục có thể là triệu chứng:

- Image không đúng architecture.
- DB credential bị revoke.
- Startup migration lỗi.
- Memory quá nhỏ/OOM.
- Dependency DNS không reach.
- Application exception.
- Health probe quá nhạy.

Không thay tất cả bằng `restart: always` hoặc xóa Pods/tasks. Điều tra **exit reason, dependency, image digest, resource limits, health probe và logs** đúng cấp.

## 22. Runbook điều tra khi dịch vụ không đạt SLO dù containers đang chạy

### 22.1 Giai đoạn 0 — Từ góc nhìn người dùng

Đầu tiên ghi:

```text
Incident ID:
Start time:
Affected SLI/SLO:
Customer/business impact:
Environment:
Deployment/image digest:
Current working path (client -> edge -> backend -> DB):
Incident owner:
Last known good version:
```

**Không bắt đầu bằng `docker restart` mọi container.** Có thể xoá evidence, gây gián đoạn thêm, đổi vị trí tasks hoặc làm DB failover không cần thiết.

### 22.2 Giai đoạn 1 — Xác minh runtime và cấu hình

Trên đúng Engine được phép:

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}}'

docker ps -a
docker system df -v
```

Tùy môi trường, dùng thêm:

**Compose standalone**:

```bash
docker compose ps -a
docker compose config --services
docker compose logs --tail=100 <verified-service-name>
```

**Swarm manager**:

```bash
docker node ls
docker service ls
docker service ps --no-trunc <verified-service-name>
docker service inspect --pretty <verified-service-name>
```

**Kubernetes** (chỉ khi cluster thực sự dùng Kubernetes và bạn có quyền):

```bash
kubectl get deployments,pods -n <approved-namespace>
kubectl describe deployment <verified-deployment-name> -n <approved-namespace>
kubectl get events -n <approved-namespace>
```

Chỉ đọc **đúng scope/namespace/host** cần thiết. Những lệnh inspect/describe có thể hiển thị environment, labels hoặc cấu hình nhạy cảm; không công bố output nguyên văn.

### 22.3 Giai đoạn 2 — Tách control plane, data plane và app/data

```mermaid
flowchart TD
    FAIL["SLI/SLO failure"] --> EDGE{"Client tới edge/LB?"}
    EDGE -->|"Không"| PUBLIC["DNS/LB/public route/firewall"]
    EDGE -->|"Có"| ROUTE{"Có healthy backend endpoint?"}
    ROUTE -->|"Không"| ORCH["Desired/observed replicas, scheduler, capacity"]
    ROUTE -->|"Có"| HEALTH{"Application thật sự ready?"}
    HEALTH -->|"Không"| APP["Process, startup, CPU, memory, dependency"]
    HEALTH -->|"Có"| DATA{"Business request và data path OK?"}
    DATA -->|"Không"| DEP["DB/queue/secrets/schema/transactions"]
    DATA -->|"Có"| CLIENT["Client behavior, retries, cache, semantics"]
    ORCH --> ACTION["Khắc phục đúng lớp theo owner"]
    PUBLIC --> ACTION
    APP --> ACTION
    DEP --> ACTION
    CLIENT --> ACTION
    ACTION --> VERIFY["E2E tests + metrics + business state"]
```

Không lẫn:

- **Desired count** và **running count**.
- **Running count** và **ready endpoints**.
- **Ready endpoints** và **correct business responses**.
- **Control-plane reachability** và **data-plane request availability**.
- **Reroute traffic** và **restore database state**.

### 22.4 Giai đoạn 3 — Xác định quyền khôi phục tự động còn hoạt động không

Các câu hỏi:

1. Control plane/manager có quorum hoặc API hoạt động không?
2. Scheduler đang có resource/headroom không?
3. Nodes có ở trạng thái active/ready không?
4. Placement constraints có vô tình loại hết nodes không?
5. Image có pull được và đúng platform không?
6. Secrets/credentials còn hiệu lực và cấp tới tasks không?
7. Overlay/CNI/storage attachments có hoạt động không?
8. Health/readiness probes có hợp lý không?
9. External LB backend pool đã được cập nhật chưa?
10. DB/state còn nhất quán và restore được không?

Nếu câu trả lời là “không” ở capacity hoặc state, **tăng restart count không tạo kết quả tốt hơn**.

### 22.5 Giai đoạn 4 — Hành động thay đổi nhỏ nhất

Thứ tự ưu tiên chung:

1. Bảo vệ dữ liệu và thu incident evidence.
2. Chặn/giảm nguồn lỗi hoặc traffic quá tải nếu được phép.
3. Reroute traffic khỏi backend thực sự hỏng, sau khi kiểm chứng.
4. Khôi phục dependency (DB/registry/network/secret) đúng owner.
5. Cấp thêm capacity hoặc điều chỉnh placement qua change procedure.
6. Rollback/fix-forward artifact khi code/config là nguyên nhân.
7. Điều chỉnh healthcheck/timeouts khi có bằng chứng chúng sai.
8. Khôi phục data từ backup/PITR nếu cần, theo RPO/RTO và phê duyệt.
9. Test client/business invariants sau can thiệp.
10. Hoàn tất root-cause investigation/long-term remediation.

Không ép platform tự restart database liên tục khi nó đang phục hồi WAL hoặc replication lag; cần database-aware runbook.

### 22.6 Giai đoạn 5 — Xác minh kết quả theo SLO

- Client ngoài cluster gọi API đúng qua edge.
- Ready endpoint count đúng và nằm qua nhiều failure domains.
- Error rate/latency/backlog về ngưỡng bình thường.
- Business transactions có kết quả nhất quán.
- Không có requests/jobs bị nhân đôi chưa đối soát.
- Image digest của tasks đúng release record.
- DB replication/backup/restore monitoring khỏe.
- Cluster control plane đủ quorum/capacity cho sự cố kế tiếp.
- Không còn alerts trong cửa sổ quan sát phù hợp.
- Incident record có chủ thể/nguồn gốc và thay đổi đã thực hiện.

**Không tuyên bố phục hồi chỉ vì `docker ps` có ba dòng `Up`.**

## 23. Lộ trình nâng cấp từ Docker single-host đến availability nhiều node

### 23.1 Bước 1 — Xây nền tảng đúng trước

Trước khi chọn orchestrator:

- Viết Dockerfile có runtime tối thiểu và signal handling đúng.
- Dùng image registry/digest được phê duyệt.
- Đưa state ra durable service/storage.
- Có health/readiness endpoints và app metrics.
- Có DB connection retry/idempotency.
- Có backup/restore đã diễn tập.
- Tách secrets khỏi Dockerfile/env logs.
- Có CI test và smoke/integration tests.
- Có ownership/incident runbook.

Nếu những thứ này chưa có, chuyển Compose sang Kubernetes có thể chỉ chuyển lỗi sang một hệ phức tạp hơn.

### 23.2 Bước 2 — Định nghĩa mục tiêu và mức lỗi chấp nhận

Lập inventory:

| Thông tin | Câu hỏi quyết định |
| --- | --- |
| Business criticality | Một giờ outage có tác động gì? |
| SLO/SLI | Đo theo request nào? Khoảng thời gian nào? |
| RTO/RPO | Chấp nhận thời gian khôi phục và mất dữ liệu bao nhiêu? |
| Traffic pattern | Burst, streaming, queue hay batch? |
| Stateful services | DB, object storage, file uploads, sessions ở đâu? |
| Failure domains | Host, rack, zone, region, provider? |
| Team skill | Ai vận hành 24/7, có runbook/quorum knowledge không? |
| Budget | Infrastructure, licensing, support và thời gian kỹ thuật? |
| Security | Multi-tenant isolation, compliance và blast radius? |
| CI/CD | Build/push digest, approval, rollback và audit như thế nào? |

Chỉ sau khi có mục tiêu mới chọn **Compose + manual failover**, **Swarm**, **Kubernetes managed/self-managed** hoặc một nền tảng khác.

### 23.3 Bước 3 — Loại bỏ những ràng buộc một host

Một migration thường cần:

1. Registry mà **mọi node** có thể pull immutable image.
2. Phân tách app code, config, secrets và persistent data.
3. Thiết kế network/service discovery/internal DNS.
4. External LB/Ingress/Gateway và TLS.
5. Health/readiness và graceful shutdown.
6. Cấu hình replicas/resource requests/limits.
7. Placement qua multiple failure domains.
8. Persistent storage/DB HA/backup.
9. Logging/metrics/tracing tập trung.
10. Release/rollback policies và disaster recovery drills.

**Không chỉ copy file Compose sang Stack/Kubernetes và kỳ vọng các semantics giống nhau.** Các trường build, restart, ports, healthcheck, volumes, deploy, host binding và secret mount có thể khác giữa platforms.

### 23.4 Bước 4 — Chạy thử lỗi từng lớp

Các bài kiểm thử nên có thứ tự và được **ủy quyền trong staging/lab**:

- Một process exit bất thường.
- Một task unhealthy nhưng process còn chạy.
- Một worker node drain, rồi node failure simulation trong lab.
- Mất liên lạc tới một dependency không critical.
- Network latency/MTU và external LB failover.
- Image pull/registry unavailable trong rollout.
- Resource constraints khiến tasks Pending.
- Rolling update có phiên bản mới không ready.
- Database failover/restore drill.
- Request idempotency và queue redelivery.
- Zone failure tabletop hoặc controlled exercise.
- Credential rotation/certificate expiry scenario.

Sau mỗi bài test, đo **time to detect/route/recover**, client SLI và dữ liệu, không chỉ nhìn có task mới được tạo.

### 23.5 Bước 5 — Vận hành theo desired state có kiểm soát

Khi đã dùng orchestrator:

- Cấu hình được lưu trong Git/source-of-truth.
- Deployment có approval, identity và audit rõ.
- Không sửa thủ công service spec rồi bỏ quên YAML.
- Image digests/provenance được verify.
- Resource quotas/placement/security policies có review.
- Controller/cluster upgrades được thử rollback.
- Backups/control-plane state và certificates được quản trị.
- Capacity và failure domains được giám sát.
- On-call có runbook phân tích control plane/data plane/app.
- Mỗi sự cố tạo một cải tiến đo được của SLO/recovery process.

Chỉ như vậy nền tảng điều phối mới **tăng availability thực tế**, thay vì thêm màn hình dashboard mà không thay đổi cách vận hành.

## 24. Security và supply-chain boundary trong nền tảng điều phối

### 24.1 Orchestrator làm control plane mạnh hơn, nên bảo vệ kỹ hơn

Quyền quản trị một Engine đã mạnh; quyền cluster admin có thể ảnh hưởng nhiều nodes/workloads. Cần:

- Identity và authorization theo least privilege.
- Không cấp rootful Docker socket cho untrusted CI.
- Secret management và credential rotation.
- Network segmentation giữa control plane, data plane và Internet.
- Admission/policy gates nếu platform hỗ trợ.
- Image provenance/SBOM/vulnerability scanning.
- Least-privileged runtime user/capabilities và readonly filesystem khi phù hợp.
- RBAC/tenant boundaries.
- Audit log thay đổi workload, images, secrets và networks.
- Quản trị cert/cluster join credentials/backup keys.

### 24.2 “Có nhiều replicas” không làm một lỗ hổng nhỏ hơn

Một image có lỗ hổng RCE được deploy ba replicas có thể tăng số điểm khai thác. Nếu các replicas cùng dùng một credential DB quá quyền, kẻ tấn công có thể gây hại cả database.

Vì vậy replication/HA không thay:

- Patching và image trust.
- Input validation và application authorization.
- Secret least privilege.
- Egress controls.
- Runtime isolation.
- Dependency/SBOM scanning.
- Incident containment/rebuild from clean images.

### 24.3 CI/CD là cửa ngõ của availability

Khi image mới lỗi, release pipeline có thể khiến toàn bộ cluster chuyển từ version đang tốt sang version hỏng. Do đó:

1. Build/test artifacts độc lập, không build tùy tiện trên production node.
2. Không chia sẻ raw production Docker socket với PR jobs.
3. Verify image digest và policies trước deploy.
4. Có rollout controls, incremental updates và pause criteria.
5. Dùng business metrics làm gate nếu cần.
6. Giữ known-good digest để rollback.
7. Thực hiện schema migrations có khả năng tương thích.
8. Quan sát và bảo vệ backup/restore.
9. Không prune images/volumes toàn host trong một incident deployment.
10. Ghi audit trail từ commit đến runtime.

Orchestrator được thiết kế để **đạt trạng thái bạn khai báo**. Nếu bạn khai báo image lỗi và rollout policy không có health/business gate, nó có thể rất hiệu quả trong việc triển khai lỗi lên toàn cluster.

### 24.4 Kiến trúc nhiều node mở thêm attack surface của mạng

Một cụm nhiều nodes thường cần:

- Private communication control-plane/node-to-node.
- Container overlay/networking ports.
- Registry image pulls và secret distribution.
- Metrics/logs control paths.
- Public ingress traffic.
- Backup/restore/cross-zone networking.

Không mở các cổng hạ tầng Swarm như TCP 2377, TCP/UDP 7946, UDP 4789 ra Internet công khai. Với Kubernetes hoặc nền tảng khác, dùng ports/policies tương ứng đúng bản triển khai; không copy danh sách Swarm sang mọi platform.

## 25. Checklist thiết kế và vận hành availability

### Kiến trúc

- [ ] Đã phân biệt container uptime và business service availability.
- [ ] Có SLI/SLO, RTO/RPO riêng cho các kịch bản lỗi quan trọng.
- [ ] Có inventory failure domains và các SPOFs hiện tại.
- [ ] Xác định Docker Engine/Compose/Swarm/Kubernetes đang chịu trách nhiệm cấp nào.
- [ ] Không coi `restart: always` hoặc `unless-stopped` là multi-host failover.
- [ ] Không coi Docker `HEALTHCHECK` tự restart unhealthy trong standalone Engine.
- [ ] Không coi Compose `depends_on: service_healthy` giám sát dependency liên tục.
- [ ] Có đủ replicas và placement qua failure domains theo chính sách thực.
- [ ] Có headroom khi một node lỗi hoặc khi start-first overlap.
- [ ] Không nhầm control-plane quorum và client data-plane availability.
- [ ] Đã tính registry/secret/network/storage dependencies khi reschedule.

### Application và data

- [ ] Có endpoint `/ready`, `/live` hoặc checks có ý nghĩa theo architecture.
- [ ] External LB/Service dùng đúng readiness/health signals.
- [ ] Có graceful stop, connection draining và request timeout phù hợp.
- [ ] API retry có idempotency keys cho hành động ghi nhạy cảm.
- [ ] Queue workers có ACK/requeue/deduplication và retry limits.
- [ ] Sessions/uploads không phụ thuộc duy nhất writable layer hay RAM một replica.
- [ ] Database có replication/backup/PITR/restore drill theo RPO/RTO.
- [ ] Không gọi nhiều containers DB là HA nếu chưa có replication/election/fencing.
- [ ] Schema migrations bảo đảm rollback/fix-forward hoặc compatibility window.
- [ ] Volume attach và dữ liệu di chuyển đúng backend/driver.
- [ ] Đã diễn tập node failure/DB failure/corruption theo change policy.

### Triển khai và bảo mật

- [ ] Images được build/push theo immutable digest, ký/scan theo policy.
- [ ] Nodes có thể pull đúng artifact và platform.
- [ ] Rollout có parallelism/unavailability budget và health/business gates.
- [ ] Không dùng `docker compose restart` làm deployment image mới.
- [ ] External LB/certificate/host routing không phụ thuộc một node đơn lẻ.
- [ ] Docker Engine/socket/cluster admin API chỉ cấp cho principal đủ quyền.
- [ ] Không chạy untrusted CI với production Docker socket.
- [ ] Secrets và configuration được cấp/rotate có kiểm soát.
- [ ] Logging/metrics/traces tập trung và không lộ credentials.
- [ ] Có rollback/fix-forward/recovery approvals và owner.
- [ ] Không dùng `docker system prune -a --volumes` như bước khôi phục mặc định.

### Kiểm chứng

- [ ] Đã thử process crash với restart policy để biết phạm vi self-restart.
- [ ] Đã quan sát container unhealthy nhưng process vẫn running.
- [ ] Đã xác minh số replicas thực và placement trên các nodes.
- [ ] Đã thử một worker drain trên lab để hiểu scheduler behavior.
- [ ] Đã kiểm tra external client request qua LB/ingress, không chỉ localhost.
- [ ] Đã đo time-to-detect, time-to-reroute và time-to-recover.
- [ ] Đã kiểm tra SLO/error rates khi rolling update.
- [ ] Đã chứng minh backup phục hồi được vào môi trường tách biệt.
- [ ] Đã thử tình huống registry/network/capacity thiếu khi replacement.
- [ ] Mọi incident record đều phân biệt lỗi process, scheduler, data và client routing.

## 26. Câu hỏi tự kiểm tra

1. **Vì sao `docker ps` báo `Up` chưa chứng minh service sẵn sàng?** Process còn sống không đồng nghĩa readiness hoặc nghiệp vụ đúng.
2. **Docker CLI và Docker Engine khác nhau ở đâu?** CLI gửi yêu cầu; Engine quản lý containers/images/networks/volumes trên daemon.
3. **Restart policy có thể khắc phục loại lỗi nào?** Một số lỗi process/container exit trên cùng daemon host.
4. **Restart policy tự chuyển container sang host khác khi host mất điện không?** Không.
5. **`unless-stopped` có đồng nghĩa HA không?** Không, chỉ là lifecycle restart policy.
6. **Docker HEALTHCHECK unhealthy có tự restart standalone container không?** Không mặc định.
7. **`depends_on: service_healthy` theo dõi dependency mãi mãi không?** Không; chủ yếu điều phối startup theo semantics Compose.
8. **Compose chạy ba replicas trên một host có chịu được host failure không?** Không.
9. **Vì sao Compose scale có thể gặp host-port collision?** Nhiều containers bind cùng một fixed host port.
10. **Desired state là gì?** Cấu hình mục tiêu về số tasks, image và policies mà controller cố duy trì.
11. **Reconciliation loop làm gì?** So observed state với desired state và thực hiện hành động trong phạm vi khả thi.
12. **Vì sao reconciliation không bảo đảm luôn đạt desired?** Có thể thiếu nodes/capacity/credentials/network/storage hoặc control plane lỗi.
13. **Ba replicas có chắc phân bố trên ba nodes không?** Không, cần placement policy và kiểm tra thực.
14. **Preference và hard anti-affinity khác nhau thế nào?** Preference ưu tiên nhưng có thể vi phạm; hard constraint có thể khiến task pending nếu thiếu node.
15. **Failure domain là gì?** Phạm vi mà một lỗi chung có thể làm nhiều components ngừng cùng lúc.
16. **Tại sao ba VMs cùng physical host chưa phải ba failure domains độc lập?** Chúng có chung nguồn hỏng phần cứng/điện/network.
17. **Availability và durability có đồng nghĩa không?** Không; truy cập được và giữ dữ liệu an toàn là hai thuộc tính khác nhau.
18. **SLI đo gì?** Kết quả thực tế như request success/latency hoặc job completion.
19. **SLO để làm gì?** Đặt mục tiêu đo được cho chất lượng dịch vụ trong một khoảng thời gian.
20. **RTO là gì?** Mục tiêu thời gian khôi phục dịch vụ sau lỗi.
21. **RPO là gì?** Mục tiêu mức mất dữ liệu có thể chấp nhận theo thời gian.
22. **Orchestrator reschedule task có tự bảo đảm RPO không?** Không; cần data replication/backup.
23. **Swarm service khác `docker run` ở điểm nào?** Service có desired replicas và scheduler/task management cấp cluster.
24. **Swarm ingress có cho node không chạy task nhận published traffic không?** Có thể, khi routing mesh và network khỏe.
25. **Swarm manager mất quorum có luôn làm data plane lập tức ngừng không?** Không nhất thiết; cần tách control và data plane.
26. **Kubernetes Deployment quản lý gì?** Desired Pods/replicas và rollout policy cho workloads phù hợp.
27. **Readiness khác liveness ra sao?** Readiness quyết định nhận work mới; liveness xem process có cần restart không.
28. **Kubernetes Service có tự cấp public TLS, WAF và DNS không?** Không mặc định; cần edge/gateway/controller cấu hình.
29. **StatefulSet tự cấu hình replication PostgreSQL không?** Không.
30. **Một named volume cùng tên trên hai hosts có tự đồng bộ không?** Không.
31. **Vì sao database là điểm lỗi chung của nhiều API replicas?** Cả các replicas đều phụ thuộc DB; lỗi DB làm cả service mất chức năng.
32. **Autoscaling app khác node scaling ở đâu?** Một bên đổi số tasks, một bên bổ sung máy cho scheduler.
33. **Docker Swarm mặc định có HPA theo CPU như Kubernetes không?** Không; autoscaling theo metrics cần cơ chế khác.
34. **Kubernetes HPA có chạy mặc định cho mọi Deployment không?** Không; phải cấu hình HPA/metrics.
35. **Vì sao scale thêm API có thể làm database chậm hơn?** Nhiều connections/requests hơn đẩy tải xuống bottleneck DB.
36. **Phải làm gì khi app báo healthy nhưng checkout thất bại?** Kiểm tra SLI nghiệp vụ, DB/queue/dependencies, không chỉ restart.
37. **Rollback image có luôn rollback dữ liệu không?** Không.
38. **Để rollback an toàn khi schema thay đổi nên dùng chiến lược nào?** Expand-contract/compatibility window, backups và migration plan.
39. **Tại sao replica replacement cần image registry?** Node mới phải pull đúng image digest/platform để tạo task.
40. **Lab Compose A chứng minh điều gì?** Engine có thể restart container process crash nhưng không tự restart khi chỉ unhealthy hoặc chuyển host.
41. **Lab Swarm B chứng minh điều gì?** Desired replicas, task placement/rolling replacement và rescheduling có điều kiện khi node drain.
42. **Node drain có mô phỏng hoàn toàn host mất điện không?** Không; là thay đổi quản trị có chủ đích.
43. **Task Pending khi một node chết có nghĩa gì?** Scheduler không thể đặt task do capacity/constraints/network/storage/registry hoặc policy.
44. **Vì sao LB cần health checks ngoài scheduler?** Để client tránh các đường/node/backend không phục vụ đúng.
45. **Retry POST không có idempotency có thể gây gì?** Duplicated transactions hoặc side effects.
46. **Vì sao graceful shutdown vẫn cần với orchestrator?** Để ngừng nhận work, hoàn tất/khôi phục requests/jobs trong rollout.
47. **Có nên tự động restart database khi healthcheck thất bại một lần không?** Không theo phản xạ; DB cần recovery/quorum semantics.
48. **Quyền Docker socket của CI có rủi ro gì?** Có thể cấp khả năng điều khiển host Engine rất mạnh, nguy hiểm với untrusted code.
49. **Khi nào Compose single-host vẫn phù hợp?** Khi downtime/RTO và scope được chấp nhận, có backup/monitoring/runbook và không cần multi-node HA.
50. **Khi nào cần xem xét orchestrator?** Khi có yêu cầu desired replicas, reschedule multi-node, rollout policies, resource/placement và giảm thao tác manual theo SLO.
51. **Điều gì quan trọng nhất khi chọn Swarm/Kubernetes?** Đặc tính lỗi, SLO/RTO/RPO, stateful dependencies, năng lực team và tổng chi phí/rủi ro.
52. **Một controller có thể sửa SQL/business logic lỗi không?** Không, cần ứng dụng/QA/fix/rollback phù hợp.
53. **“Ba replicas đang running” khác “dịch vụ đạt SLO” thế nào?** Một bên là runtime count; một bên là kết quả client qua toàn bộ dependency path.
54. **Tại sao cần diễn tập node/network/storage failure?** Để biết recovery thật và nhận ra SPOFs ngoài dự đoán.
55. **Kết luận thiết kế của bài?** **Dùng Docker để quản lý containers, dùng orchestration khi cần quản lý desired service state qua failure domains, và kiểm chứng availability bằng client SLO cùng tính an toàn dữ liệu.**

**Ghi nhớ:** **Một lệnh Docker điều khiển container tại một daemon; một nền tảng điều phối liên tục cố duy trì trạng thái mong muốn của dịch vụ trên nhiều nodes.** `docker run --restart` giúp với một số process exits nhưng không chuyển workload khi host chết; `docker compose up` khai báo nhiều services trên Engine nhưng không tự đem lại HA đa node; Swarm/Kubernetes cung cấp scheduling, reconciliation, service endpoints và rollout policies nhưng **không tự sửa nghiệp vụ, cấp vô hạn resources hay bảo vệ dữ liệu**. Tính sẵn sàng thật sự phụ thuộc **failure domains, capacity dự phòng, health/readiness, load balancer, image registry, storage/DB HA, backup/restore và kiểm thử theo SLO/RTO/RPO**. Hãy luôn hỏi **“Nếu một node/DB/edge mất, client vẫn làm được gì, dữ liệu còn đúng không và ai phục hồi phần còn lại?”** trước khi tuyên bố hệ thống đã có high availability.


