# Tăng số container của một service bằng --scale

## 1. Tình huống: một API xử lý không kịp, có thể thêm container được không?

Bạn đã dựng stack Docker Compose với API, cache Redis và một database. Ở môi trường phát triển hoặc kiểm thử tích hợp, một container API đang chạy ổn định nhưng lượng request tăng hoặc cần kiểm tra cách ứng dụng phản ứng khi có nhiều instance.

Lệnh thường dùng để tăng số container của **một service** là:

```bash
docker compose up -d --scale api=3
```

Nếu trong `compose.yaml` có service `api`, lệnh trên yêu cầu Compose duy trì **3 container** của service đó trong project đang được chọn. Bạn không cần sao chép ba khai báo service `api1`, `api2`, `api3` riêng biệt.

Tuy nhiên, chạy được lệnh scale **không đồng nghĩa** hệ thống đã tăng năng lực xử lý theo tỷ lệ tương ứng:

- Nếu `api` publish một **host port cố định**, các replica có thể tranh cùng cổng và lệnh scale thất bại.
- Nếu service khai báo `container_name` cố định, Compose không cho scale quá một container.
- Nếu ứng dụng lưu session, file upload hoặc bộ đếm **trong filesystem riêng của container**, mỗi replica có thể giữ trạng thái khác nhau.
- Nếu một gateway/client **chỉ kết nối một replica**, thêm container chưa chắc phân phối request.
- Nếu database/cache đã là nút thắt, nhân số API có thể khiến số kết nối tăng và làm tình trạng nặng hơn.
- Nếu image không có healthcheck, `Up` chỉ nói rằng process chính còn chạy, không bảo đảm replica phục vụ được.

Bài thuộc chương **Quy mô và tài nguyên** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là dùng `--scale` một cách chính xác và kiểm chứng số replica thực tế; qua đó hiểu hệ quả tới network, port, tài nguyên, healthcheck, dependency, volume, secrets và vòng đời stack nhiều container.

> **Nguyên tắc cốt lõi:** `--scale` tăng/giảm **số container của service**, **không tự** thêm host/máy chủ, không tự xây load balancer, không tự tạo HA cho database, và không phải autoscaler theo CPU hoặc số request.

## 2. Một service, nhiều container: các khái niệm phải tách riêng

### 2.1. Service là bản khai báo; replica là một container cụ thể

Ví dụ tối thiểu:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
```

`api` là **một service definition**. Mỗi replica được tạo từ cùng image và cấu hình cơ bản, nhưng có:

- Container ID riêng.
- Tên container được Compose quản lý, thường gồm project, service và chỉ số.
- Network endpoint/IP container riêng.
- Process, PID, writable layer, log và health state riêng.
- Cùng các giá trị `environment`/`command`/`healthcheck`/mẫu mount theo định nghĩa service, trừ những giá trị được cấp động bởi runtime.

Sơ đồ:

```mermaid
flowchart LR
    C["Compose project<br/>scale-service-lab"]
    D["service api<br/>image + command + env + health"]
    R1["api-1<br/>container riêng"]
    R2["api-2<br/>container riêng"]
    R3["api-3<br/>container riêng"]
    Cache["cache-1<br/>Redis, 1 container"]
    C --> D
    D --> R1
    D --> R2
    D --> R3
    C --> Cache
    R1 -->|"cache:6379"| Cache
    R2 -->|"cache:6379"| Cache
    R3 -->|"cache:6379"| Cache
```

Nếu chỉ gọi `--scale api=3`, Compose không tự scale `cache` lên 3. Mỗi service có số container mong muốn riêng. Đặc biệt, database/cache chứa state thường cần chiến lược scaling khác API stateless.

### 2.2. Các khái niệm hay nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Project** | Ranh giới tên/tài nguyên của một stack Compose | `-p test-run-1` |
| **Service** | Mẫu khai báo image, command, network, volume, healthcheck | `services.api` |
| **Replica/container** | Một container được tạo từ service | `api-1`, `api-2`, `api-3` |
| **Scale factor** | Số replica mong muốn của một service | `--scale api=3` |
| **Resource limit** | Giới hạn tài nguyên theo container, không mặc định là ngân sách cho cả nhóm | `mem_limit: 256m` |
| **Service discovery** | Tên `api` được phân giải trong Docker network | Client kết nối `api:8000` |
| **Load balancing** | Quy tắc chủ động phân phối request/connection tới nhiều backend | Proxy được cấu hình cho nhiều instance |
| **Autoscaling** | Tự tăng/giảm replica dựa trên tín hiệu và chính sách | Cần controller/orchestrator riêng |

Không nên dùng các từ “scale”, “load balance” và “autoscale” như thể chúng là một tính năng.

## 3. Cú pháp chính của docker compose up --scale

### 3.1. Chạy một replica, tăng lên ba rồi giảm xuống một

```bash
# Trong thư mục chứa compose.yaml
docker compose up -d
docker compose ps

# Yêu cầu 3 replica cho service api
docker compose up -d --scale api=3
docker compose ps api

# Giảm trở lại 1 replica
docker compose up -d --scale api=1
docker compose ps api
```

`-d` đặt container chạy nền. Không có `-d`, lệnh `up` thường attach log và khi thoát theo điều kiện của lệnh có thể dừng các container; vì vậy lab scaling chọn detached mode.

**`--scale api=3` là trạng thái mong muốn cho thao tác `up` đó.** Nó không phải lời hứa rằng Compose luôn duy trì 3 replica bất kể lệnh sau này hoặc có autoscaler giám sát.

### 3.2. Scale một service đích danh

Khi các dependency đã chạy và bạn muốn thao tác rõ trên API:

```bash
docker compose up -d --scale api=3 api
```

Lệnh chọn service `api` cùng các dependency phù hợp theo Compose, thay vì yêu cầu `up` toàn bộ những service khác. `api` vẫn phải có service definition trong model và kết nối mạng/volume chính xác.

Nếu database/cache đã healthy và bạn **chủ ý không muốn Compose khởi động dependency**, có thể dùng:

```bash
docker compose up -d --no-deps --scale api=3 api
```

**Cảnh báo:** `--no-deps` bỏ cơ chế khởi động dependency trong thao tác này. Nó **không** thay việc kiểm tra DB/cache đã thực sự chạy; nếu dependency chưa sẵn sàng, replica API có thể khởi động rồi lỗi.

### 3.3. Scale nhiều service trong một lần

```bash
docker compose up -d --scale api=3 --scale worker=2
```

Đây là **ví dụ cú pháp**; chỉ chạy nếu `api` và `worker` đều được định nghĩa và được thiết kế để nhân bản. Worker queue cần chính sách tranh job, ack, retry và idempotency, không chỉ thêm container.

### 3.4. --scale ghi đè scale: trong Compose file

Bạn có thể khai báo giá trị mặc định trong service:

```yaml
services:
  api:
    image: your-api-image:dev
    scale: 2
```

Với cấu hình ví dụ này, `docker compose up -d` hướng đến 2 replica. Nhưng:

```bash
docker compose up -d --scale api=4
```

yêu cầu **4** replica cho lần `up` đó; theo Docker Docs, `--scale` **ghi đè** thuộc tính `scale` khi cả hai cùng được khai báo.

Đối với `deploy.replicas` trong Compose Deploy Specification, cần để các giá trị được khai báo **nhất quán** nếu dùng đồng thời với `scale`. Đừng dùng những giá trị mâu thuẫn rồi kỳ vọng mọi CLI/runtime sẽ tự chọn đúng.

**Đừng nhầm cú pháp:** `docker compose scale api=4` là một subcommand riêng cũng tồn tại trong các bản Compose hiện nay, nhưng bài này chủ yếu dùng `docker compose up --scale` vì dễ gắn với việc khởi động/recreate service. Không dùng `docker service scale` của **Docker Swarm** để điều khiển stack local Compose.

### 3.5. Khi chạy lại up mà không chỉ định --scale

Nếu số replica chỉ được đưa vào lệnh CLI, lần `up` tiếp theo không lặp lại `--scale` có thể áp dụng lại số replica mặc định được mô hình Compose xác định. Vì vậy:

- Ghi rõ `--scale api=N` trong script phát triển/CI nếu muốn số lượng đó.
- Hoặc khai báo `scale: N` trong cấu hình phù hợp khi đây là số mong muốn ổn định.
- Kiểm tra lại `docker compose ps api` sau mỗi lần `up`.
- Không lấy số replica đang chạy tại một thời điểm làm bằng chứng cấu hình mặc định đã được cập nhật.

## 4. Điều kiện để một service scale được

### 4.1. Bẫy 1: container_name cố định

Cấu hình sau **không phù hợp** với `--scale api=3`:

```yaml
services:
  api:
    image: python:3.12-alpine
    container_name: my-api
```

Lý do: `container_name: my-api` yêu cầu một tên container duy nhất. Compose không thể tạo ba container khác nhau cùng tên đó. Compose Specification nêu rõ service có `container_name` **không thể scale quá 1**.

**Sửa:** bỏ `container_name` và để Compose cấp tên theo project/service/chỉ số. Khi cần gọi một replica, dùng `docker compose exec --index`, ID cụ thể hoặc label thay vì hard-code tên container.

### 4.2. Bẫy 2: nhiều replica cùng publish một host port cố định

Cấu hình này cũng gây tranh chấp cổng trên cùng Docker host:

```yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:18080:8000"
```

Một container có thể bind `127.0.0.1:18080`; container API thứ hai không thể bind **cùng host IP + protocol + port** trên cùng Docker Engine theo cách thông thường. Chạy `--scale api=3` có thể báo lỗi `port is already allocated` hoặc `bind: address already in use`.

**Sửa được theo nhiều cách tùy mục tiêu:**

1. **API chỉ cần truy cập từ các service khác:** bỏ `ports`; container cùng network vẫn truy cập `api:8000`. Đây là cách dùng trong lab.
2. **Cần một cổng công khai ổn định:** tạo một **gateway/reverse proxy** duy nhất publish host port; backend API không publish cổng host. Proxy phải được cấu hình xử lý nhiều backend và health/routing đúng.
3. **Cần truy cập trực tiếp từng replica từ host để debug:** dùng **host port động** cho từng replica, rồi tra cứu cổng thực bằng `docker compose port --index`. Phải kiểm soát bề mặt mạng và firewall.

### 4.3. Container port không xung đột giữa các replica

Ba container `api` có thể cùng listen cổng **8000** vì mỗi container có network namespace riêng. Chỉ việc publish một **host port cố định** cho nhiều container mới tạo xung đột.

```text
Host port 18080 -> chỉ một socket bind thông thường
Container api-1:8000 -> namespace mạng riêng
Container api-2:8000 -> namespace mạng riêng
Container api-3:8000 -> namespace mạng riêng
```

Cấu hình `expose: ["8000"]` không publish host port; nó mô tả cổng container cho các service khác. Ngay cả khi không khai báo `expose`, hai container trên cùng mạng Compose vẫn có thể kết nối trực tiếp tới cổng ứng dụng đang listen.

### 4.4. Port động khi thật sự cần mỗi replica có host mapping

Một mẫu minh họa khác:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "80"
```

Khác `"8080:80"`, dạng `"80"` chỉ định **container port 80**, để Docker cấp host port động. Docker Docs mô tả có thể kiểm tra từng replica bằng:

```bash
docker compose up -d --scale web=3
docker compose port --index=1 web 80
docker compose port --index=2 web 80
docker compose port --index=3 web 80
```

Kết quả là **các host port khác nhau**, không cố định; số cụ thể do Engine cấp. Đừng giả định endpoint có cùng host port sau recreate.

**Bảo mật:** mapping động mặc định có thể bind trên nhiều interface host; đây chỉ là mẫu giải thích, **không áp dụng vào production mà chưa kiểm tra host IP, firewall và quyền truy cập**. Lab chính không publish API ra host.

### 4.5. Network mode đặc biệt có thể làm mất điều kiện scale an toàn

Nếu service dùng `network_mode: host` trên Linux, các replica chia sẻ network stack với host; chúng có thể tranh cùng listen port dù YAML không chứa `ports`. Docker service DNS trên default Compose network cũng không hoạt động như trong bridge network thông thường.

Hãy hiểu namespace và driver mạng trước khi scale. Bài lab dùng **default Compose bridge network** để có tên `api`/`cache` và mỗi replica có địa chỉ riêng.

## 5. Service discovery có nhiều replica khác với cân bằng tải HTTP

### 5.1. DNS service name vẫn giữ nguyên

Khi scale `api`, các container tham gia cùng Docker network và được khám phá qua tên **service**:

```text
api -> một hoặc nhiều IP replica trong network
```

Các IP container có thể đổi khi recreate/scale; ứng dụng khác nên kết nối bằng **tên service `api`**, không hard-code IP từ `docker inspect`. Docker embedded DNS trên custom/default Compose network hỗ trợ việc phân giải này.

### 5.2. Nhiều địa chỉ không đồng nghĩa mỗi request được chia đều

Một client có thể:

- Chỉ chọn **địa chỉ đầu tiên** trong kết quả DNS rồi giữ TCP keep-alive tới một replica.
- Cache DNS theo TTL quá lâu sau khi scale.
- Duy trì connection pool tới một vài backend và không tạo kết nối mới khi số replica tăng.
- Phân tán **connection** chứ không cân bằng theo số HTTP request.
- Dùng một load balancer có thuật toán riêng như round robin, least connections hoặc sticky session.

Vì vậy, sau `--scale api=3`, một lệnh:

```bash
docker compose run --rm inspector
```

có thể thấy nhiều địa chỉ IP, nhưng một client HTTP thật **không có bảo đảm** phân phối đều request cho cả ba chỉ vì DNS trả nhiều A record.

**Đừng nhầm** Docker Compose local với Swarm routing mesh/VIP: chúng là các mô hình định tuyến/điều phối khác nhau. Compose không tự cấu hình một reverse proxy làm cân bằng tải tầng HTTP.

### 5.3. Nếu cần một điểm truy cập ổn định

Một kiến trúc thông dụng:

```mermaid
flowchart LR
    User["Client"]
    Gateway["Gateway / Load balancer<br/>host :18080"]
    A1["api replica 1<br/>container :8000"]
    A2["api replica 2<br/>container :8000"]
    A3["api replica 3<br/>container :8000"]
    Cache["Redis: cache:6379"]
    User --> Gateway
    Gateway --> A1
    Gateway --> A2
    Gateway --> A3
    A1 --> Cache
    A2 --> Cache
    A3 --> Cache
```

Gateway giữ một host port được publish. Backend API ở mạng nội bộ, **không publish host port cố định**. Khi số replica tăng/giảm, gateway cần cơ chế cập nhật danh sách backend, DNS resolution hợp lý, timeout, health check và connection draining.

**Giới hạn:** sơ đồ không phải cấu hình proxy chạy ngay; mỗi proxy có cú pháp và hành vi refresh backend riêng. Một cấu hình Nginx chỉ resolve hostname tại startup có thể tiếp tục trỏ IP cũ sau recreate. Phải thiết kế/load test **thực sự** thay vì giả định Docker Compose tự phân phối traffic.

## 6. Tài nguyên: tăng container có thể tăng tiêu thụ trước khi tăng throughput

### 6.1. Giới hạn thường áp dụng theo từng container

Ví dụ service có:

```yaml
services:
  api:
    image: your-api-image:dev
    cpus: 0.50
    mem_limit: 256m
```

`cpus` và `mem_limit` mô tả giới hạn tài nguyên của **mỗi container** theo hỗ trợ Compose/Engine. Nếu tạo 3 replica, bạn có ba nhóm process và ba giới hạn; không nên hiểu `mem_limit: 256m` là ngân sách bộ nhớ dùng chung cho **toàn bộ service**.

Để ước lượng thô:

\[
\text{Ngân sách tối đa theo giới hạn service}
\approx N \times \text{giới hạn mỗi replica}
\]

Ví dụ 3 replica với `mem_limit: 256m` có tổng mức giới hạn lý thuyết xấp xỉ `768 MiB` cho riêng các container API, **chưa tính Redis, database, daemon, kernel overhead và page cache**. Đây không phải lượng RAM thực tế đang dùng. CPU cũng chịu giới hạn năng lực máy và scheduling; không thể “tạo thêm lõi CPU” bằng `--scale`.

### 6.2. Cùng một Docker host vẫn có giới hạn phần cứng

Nếu Docker Engine chỉ có một host, ba container API sẽ chia sẻ CPU, RAM, disk I/O và network của host đó. Scale theo chiều ngang **trong cùng một host** có thể giúp tận dụng nhiều lõi và phân lập process, nhưng không bảo đảm throughput tăng ba lần.

Nếu nút thắt nằm ở:

- PostgreSQL lock, giới hạn connection hoặc truy vấn nặng;
- Redis single-threaded command processing/latency;
- disk I/O hoặc network bandwidth;
- rate limit của upstream;
- ứng dụng dùng state/global lock;

thì thêm API replica có thể làm contention tăng. Cần đo `latency`, throughput, CPU, RAM, DB connection count, error rate và queue length trước/sau khi scale.

### 6.3. Scale làm tăng kết nối downstream

Giả sử mỗi API replica cho phép pool DB tối đa 20 connection. Scale từ 1 lên 3 **có thể tăng số connection tối đa của nhóm API lên 60** nếu cả ba đều khởi tạo pool đủ lớn. Khi DB có `max_connections` hoặc proxy connection pool, cần tính lại ngân sách.

Đừng tăng replica mà bỏ qua retry storm, connection pool, healthcheck load và resource quotas. Healthcheck thường chạy **trên từng replica**, nên số lần probe tới backend cũng tăng theo.

## 7. Thiết kế ứng dụng phù hợp cho nhiều replica

### 7.1. Trạng thái nào được phép nằm trong container?

| Trạng thái | Nếu lưu trong writable layer của replica | Cách thiết kế tốt hơn |
|---|---|---|
| HTTP request đang xử lý | Có thể mất khi replica bị dừng | Graceful shutdown, retry/idempotency |
| Session đăng nhập | Client có thể tới replica khác và không thấy session | Session store/shared mechanism, token phù hợp |
| Upload file | Mỗi replica có file riêng; downscale làm mất local file | Object storage hoặc shared storage được thiết kế đúng |
| Cache tạm trong RAM | Không đồng nhất giữa replica | Chấp nhận per-replica cache hoặc dùng Redis theo chính sách |
| Counter toàn hệ thống | Mỗi replica chỉ thấy một phần | DB/Redis atomic operation/metrics aggregation |
| Secret | Mỗi replica được cấp cùng secret theo cấu hình service | Cấp qua Compose secrets/secret manager; rotate đúng quy trình |
| Persistent database files | Không an toàn nếu nhiều DB replica cùng viết một PGDATA | Hệ thống replication/clustering và volume topology đúng |

### 7.2. Không scale database như API stateless

Phản ví dụ nguy hiểm:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
```

sau đó:

```bash
# KHÔNG THỰC HIỆN trên DB có dữ liệu
docker compose up -d --scale db=3
```

Nếu các replica PostgreSQL độc lập cùng trỏ **một data directory**, đó **không phải** cơ chế replication. Các process có thể từ chối startup hoặc tạo rủi ro nghiêm trọng cho dữ liệu. Ngay cả khi mỗi replica có volume riêng, bạn có ba database **khác nhau** chứ không tự có primary/replica hay đồng bộ dữ liệu.

Muốn scale database cần thiết kế replication, leader election, failover, backup, consistency và networking riêng. **Bài lab chỉ scale service API stateless**, Redis giữ đúng một container với named volume.

### 7.3. Shared named volume không tự là shared filesystem an toàn

Nếu mỗi API có:

```yaml
volumes:
  - app_data:/app/data
```

thì khi scale, các replica trên cùng host có thể gắn **cùng một named volume** theo cùng khai báo. Điều đó không tự bảo đảm ứng dụng xử lý đồng thời an toàn, file locking đúng, hoặc có khả năng mở rộng sang nhiều host. Cũng không nên suy rằng mọi storage driver hỗ trợ semantics giống nhau.

Với lab, ta chỉ dùng **read-only bind mount** cho code API, an toàn để nhiều replica cùng đọc; không ghi trạng thái nghiệp vụ vào thư mục đó.

### 7.4. Secrets và quyền vẫn cấp theo service

Khi `api` được cấp một secret:

```yaml
services:
  api:
    image: your-api-image:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

mọi replica thuộc service `api` được cấp file secret đó theo cơ chế Compose, nếu không có thay đổi riêng. Scale **không tạo bản token độc lập cho từng replica**, không rotate token và không bảo vệ file nguồn khỏi người có quyền Docker Engine.

Nếu ứng dụng cần identity/credential riêng từng replica, phải dùng thiết kế cấp phát/secret management thích hợp, không hard-code token hoặc dựa vào chỉ số container để giả làm cơ chế bảo mật.

## 8. Lab tự chứa: scale API từ 1 lên 3 rồi giảm về 1

Lab này chỉ cần ba image có sẵn trên registry: `python:3.12-alpine` và `redis:7.4-alpine`; không cần build Dockerfile hoặc pip install. Các tệp Python được bind mount **read-only**. Một container `inspector` chạy một lần để truy vấn DNS và HTTP trực tiếp tới các replica.

**Mục tiêu quan sát:**

1. `docker compose up -d` tạo **1 API** và **1 Redis** theo mặc định.
2. `--scale api=3` tạo **3 API**, trong khi Redis vẫn 1.
3. Mỗi API trả một `hostname` khác nhau qua `GET /whoami`.
4. Tên `api` trên network Compose có thể phân giải thành nhiều địa chỉ; test cụ thể từng replica, không suy rằng có HTTP load balancer.
5. `--scale api=1` giảm replica mà **không xóa named volume Redis**.
6. `container_name` và static host port **không được khai báo trên API** để không ngăn scale.

### 8.1. Chuẩn bị thư mục

Tạo một workspace thực hành riêng:

```text
scale-service-lab/
├── compose.yaml
├── app/
│   └── server.py
└── tools/
    └── inspect.py
```

Ví dụ trên Bash/Zsh:

```bash
mkdir -p app tools
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path app, tools
```

Đây là lab phát triển cục bộ. Không chạy cạnh ứng dụng production có cùng project name; dùng Docker context/Engine thử nghiệm. Các tệp dưới đây là code demo, **không nhận secret thật**.

### 8.2. app/server.py — API trả identity của replica

```python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CACHE_HOST = os.getenv("CACHE_HOST", "cache")


def cache_ping():
    """Gửi Redis PING (RESP) qua TCP, không cần package ngoài."""
    with socket.create_connection((CACHE_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        answer = conn.recv(64)
        if not answer.startswith(b"+PONG"):
            raise RuntimeError("cache returned unexpected response")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            try:
                cache_ping()
            except (OSError, RuntimeError):
                self.respond(503, {"healthy": False})
                return
            self.respond(200, {"healthy": True})
            return

        if self.path == "/whoami":
            try:
                cache_ping()
            except (OSError, RuntimeError):
                self.respond(503, {"error": "cache_unavailable"})
                return

            self.respond(
                200,
                {
                    "replica": socket.gethostname(),
                    "pid": os.getpid(),
                    "cache": "PONG",
                },
            )
            return

        self.respond(404, {"error": "not_found"})


print("[START] API listening on 0.0.0.0:8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Đọc đúng ý nghĩa:

- `socket.gethostname()` là tên hệ thống **bên trong container**, dùng như dấu hiệu phân biệt replica trong lab. Không dùng nó làm khóa định danh người dùng hoặc secret.
- `/health` kiểm tra Redis PING; Docker healthcheck của mỗi replica dùng endpoint này.
- `/whoami` trả identity/container PID và kết quả Redis PING; code chỉ dùng Python standard library.
- Mỗi replica có process Python và network endpoint riêng.
- Không có trạng thái writable của API. Redis là dependency chung, không bị scale trong bài.
- Đoạn `cache_ping()` tự viết phù hợp cho PING demo; ứng dụng production nên dùng Redis driver đúng chuẩn, authentication/TLS, timeout và connection pool.

### 8.3. tools/inspect.py — một client kiểm tra tất cả địa chỉ thấy được

```python
import json
import socket
import urllib.request

# DNS api được phân giải trên Docker default network.
addresses = sorted({
    result[4][0]
    for result in socket.getaddrinfo(
        "api", 8000, family=socket.AF_INET, type=socket.SOCK_STREAM
    )
})

print("DNS api addresses:", addresses, flush=True)

for address in addresses:
    # IP trực tiếp CHỈ dùng để chẩn đoán demo.
    url = f"http://{address}:8000/whoami"

    with urllib.request.urlopen(url, timeout=4) as response:
        payload = json.load(response)

    print(
        "address=", address,
        "replica=", payload["replica"],
        "pid=", payload["pid"],
        "cache=", payload["cache"],
        flush=True,
    )

print("Resolved targets:", len(addresses), flush=True)
```

Tại sao dùng cả DNS và địa chỉ riêng?

- `socket.getaddrinfo("api",8000)` cho thấy các địa chỉ A record được resolver trả về ở **thời điểm gọi**.
- Việc gọi trực tiếp từng IP trong lab giúp chứng minh **các backend khác nhau** đã thật sự chạy.
- Một DNS query có thể có kết quả/độ dài khác tùy runtime, caching và thời điểm service đang biến động. **Không dùng duy nhất độ dài DNS list làm bằng chứng số replica mong muốn đã đạt**.
- Kết luận số container chính xác hơn nên dùng `docker compose ps api`/container IDs và `exec --index`.
- Trong ứng dụng production, **không giữ danh sách IP cố định** từ một lần query; hãy dùng tên service và một cơ chế client/load balancer phù hợp.

### 8.4. compose.yaml

```yaml
name: scale-service-lab

services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    environment:
      CACHE_HOST: cache
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    expose:
      - "8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s

  inspector:
    image: python:3.12-alpine
    profiles: ["tools"]
    command: ["python", "/tools/inspect.py"]
    volumes:
      - type: bind
        source: ./tools
        target: /tools
        read_only: true
        bind:
          create_host_path: false

volumes:
  cache_data: {}
```

**Phân tích cấu hình:**

| Phần | Tác dụng với scaling |
|---|---|
| `api` không có `container_name` | Compose được phép tạo nhiều container |
| `api` không khai báo `ports` | Không tranh một host port khi nhân replica |
| `expose: "8000"` | Ghi rõ cổng container, không publish cổng ra host |
| `cache` có named volume | Redis một replica giữ dữ liệu qua recreate/down thường |
| `depends_on.cache.condition: service_healthy` | API chờ Redis healthy **lúc startup** |
| `api.healthcheck` | Mỗi replica được kiểm tra `/health` độc lập |
| `app` bind mount read-only | Nhiều replica có thể đọc cùng mã demo mà không tranh ghi |
| `inspector.profiles: ["tools"]` | Không chạy inspector dài hạn khi `up -d`; chỉ gọi đích danh khi cần |

Không khai báo `networks`: Compose tự tạo default network của project và cho các service cùng mạng truy cập nhau qua DNS, phù hợp với lab.

Không có secret thật trong lab. Trong ứng dụng nhiều tầng có DB, hãy dùng `secrets` và quyền tối thiểu; scale API có thể cấp **cùng một file secret** tới các replica theo service definition.

### 8.5. Preflight trước khi khởi động

Tại thư mục `scale-service-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --services
```

`docker context show` quan trọng khi bạn có Docker Engine local và remote: scale trên **Engine đang được chọn**, không tự tạo container trên nhiều máy. `docker compose config --quiet` xác nhận YAML hợp lệ, không chứng minh API port/Redis PING chạy thật.

Nếu `docker compose config --services` liệt kê thêm `inspector` dù không chọn profile, kiểm tra `COMPOSE_PROFILES` trong shell/`.env`. Bài lab giả định profile `tools` chưa được bật khi chạy mặc định.

### 8.6. Khởi động baseline: một API, một Redis

```bash
docker compose up -d --wait --wait-timeout 90
docker compose ps
docker compose ps api
```

`--wait`/`--wait-timeout` chỉ có trên phiên bản Compose hỗ trợ các tùy chọn đó. Nếu CLI cũ, chạy `docker compose up -d` rồi quan sát `ps` và healthcheck theo thời gian.

Dự kiến:

```text
cache-1       Up (healthy)
api-1         Up (healthy)
```

Tên cụ thể có thể gồm prefix project `scale-service-lab` và dấu gạch nối, nên không dùng output giả định như chuỗi tên cố định để viết script. `inspector` không tự chạy vì thuộc profile `tools`.

Thử inspector **một lần**:

```bash
docker compose run --rm inspector
```

Khi dùng một tên service có profile được **gọi đích danh**, Compose có thể chọn service đó dù không bật tường minh `--profile tools`. Dự kiến script thấy một IP ứng với API và in JSON identity của một replica.

`--rm` xóa **container inspector one-off** sau khi nó kết thúc; không xóa `cache_data` hoặc API.

### 8.7. Scale lên ba API

```bash
docker compose up -d --scale api=3 --wait --wait-timeout 90
docker compose ps api
```

Trong các bản Compose chưa có `--wait`:

```bash
docker compose up -d --scale api=3
docker compose ps api
```

Dự kiến có **ba container API** đang chạy (và sau khi probe thành công, mỗi container `healthy`). Redis vẫn có một container vì không chỉ định scale `cache`.

Để xem danh sách ID:

```bash
docker compose ps -q api
```

Để xem identity của từng replica mà **không dựa vào số IP DNS**, dùng `--index` (Docker Compose exec hỗ trợ):

```bash
docker compose exec --index 1 api python -c "import socket; print('replica-1', socket.gethostname())"
docker compose exec --index 2 api python -c "import socket; print('replica-2', socket.gethostname())"
docker compose exec --index 3 api python -c "import socket; print('replica-3', socket.gethostname())"
```

Ba tên `hostname` thường khác nhau. Đây là phép kiểm tra có ý nghĩa hơn chỉ gọi `http://api:8000/whoami` nhiều lần rồi kỳ vọng chắc chắn thấy cả ba — một client có thể giữ kết nối hoặc chọn cùng một backend.

### 8.8. Kiểm tra network và Redis chung

Chạy lại inspector:

```bash
docker compose run --rm inspector
```

Kết quả minh họa (IP/hostname thật thay đổi theo môi trường):

```text
DNS api addresses: ['172.x.x.2', '172.x.x.3', '172.x.x.4']
address= 172.x.x.2 replica= <hostname-A> pid= 1 cache= PONG
address= 172.x.x.3 replica= <hostname-B> pid= 1 cache= PONG
address= 172.x.x.4 replica= <hostname-C> pid= 1 cache= PONG
Resolved targets: 3
```

**Không coi ví dụ này là output bắt buộc.** Nếu resolver trả ít địa chỉ hơn tại một thời điểm, vẫn phải dùng `docker compose ps api` và `exec --index` để xác nhận scale. Có thể phải chờ container mới healthy và thử lại phép đo.

Việc cả ba API đều thấy Redis PONG chỉ xác nhận chúng kết nối tới **cùng service Redis** theo tên `cache`, không tự chứng minh throughput đã tăng hoặc Redis không còn là bottleneck.

### 8.9. Xem log và health từng replica

```bash
docker compose logs --tail=50 api
docker compose logs --index 2 --tail=30 api
docker compose ps api
```

`docker compose logs api` tổng hợp log của mọi container trong service. `--index 2` chỉ log của replica có index tương ứng trên các bản CLI hỗ trợ, giúp phân biệt một replica gặp lỗi so với lỗi chung.

Health state là **theo từng container**, không phải một biến boolean chung được Docker tính cho service. Có thể xem ID từng replica rồi:

```bash
docker inspect <api-container-id> --format '{{json .State.Health}}'
```

Thay `<api-container-id>` bằng ID thật từ `docker compose ps -q api`. Khi điều tra kết quả lệch, kiểm tra image, mount, file, network, health log và resource pressure của **đúng replica**.

### 8.10. Giảm số replica về một

```bash
docker compose up -d --scale api=1
docker compose ps api
docker compose ps cache
```

Compose giảm số container API về **một** theo trạng thái mong muốn; container dư bị dừng/xóa theo quá trình scale. Không dựa vào index cụ thể của một container sẽ luôn tồn tại sau scale down/recreate.

Redis vẫn chạy và named volume `cache_data` không bị xóa bởi thao tác thay số replica API. Tuy nhiên, mọi dữ liệu chỉ tồn tại trong **writable layer của các API bị xóa** sẽ mất theo container đó. Đây là lý do API nên stateless hoặc chuyển trạng thái cần giữ sang hệ thống bền vững.

### 8.11. Dọn lab đúng cách

```bash
docker compose down
```

Lệnh `down` thông thường xóa container/network thuộc project và giữ named volume. **Không dùng** lệnh sau nếu bạn muốn giữ dữ liệu Redis:

```bash
docker compose down -v
```

`down -v` có thể xóa named volume `cache_data`. Scaling, lỗi host port hoặc healthcheck fail không yêu cầu xóa volume.

## 9. Scale down an toàn: có thể dừng request đang xử lý

### 9.1. Một replica không biết nó sắp bị loại khỏi nhóm

Khi `api=3` giảm còn `api=1`, Docker Compose sẽ dừng/xóa các container không còn được giữ. Docker dùng stop signal (thường là `SIGTERM`) rồi chờ trước khi cưỡng bức dừng theo `stop_grace_period`/lệnh điều khiển.

Nếu API đang xử lý request 30 giây mà chỉ có grace period ngắn, client có thể nhận timeout hoặc connection reset. **`--scale` không mặc nhiên thực hiện traffic draining có kiểm soát** qua load balancer.

### 9.2. Phối hợp scale down với gateway và ứng dụng

Quy trình an toàn hơn cho môi trường có người dùng:

1. Xác định replica dự kiến đưa ra khỏi luồng request.
2. Đánh dấu replica đó `not ready/draining` qua cơ chế ứng dụng/gateway phù hợp.
3. Gateway dừng gửi request mới và chờ thời gian cập nhật service discovery.
4. Đợi in-flight hoàn thành hoặc hủy/rollback an toàn trong deadline.
5. Thực hiện thay đổi số replica theo quy trình deployment.
6. Xác minh gateway chuyển traffic sang các replica còn lại, không còn kết nối tới container đã mất.

**Giới hạn:** Compose CLI không cung cấp đầy đủ công cụ chọn/drain từng replica như hệ orchestrator chuyên dụng. Vì thế một lần `up --scale api=1` không phải phép scale down zero-downtime được bảo đảm. Với hệ thống production, cần kiến trúc load balancer/rollout phù hợp.

### 9.3. Các chế độ request cần thiết kế riêng

- **HTTP GET idempotent:** client có thể retry khi gặp lỗi kết nối theo chính sách hữu hạn.
- **POST tạo đơn/thanh toán:** retry cần idempotency key hoặc deduplication, vì server có thể đã commit trước khi mất response.
- **WebSocket/SSE/gRPC stream:** phiên giữ lâu cần cách thông báo đóng/reconnect/resume.
- **Worker queue:** ngừng nhận job mới rồi hoàn tất/ack/nack công việc đang chạy.
- **Upload lớn:** cần resume/checksum/object storage, không lưu duy nhất trong writable layer.

Đừng dùng `restart: always` làm cách “sửa” lỗi mất request khi scale down; restart policy không thay thế graceful shutdown hay state sharing.

## 10. Scale có tác động gì tới healthcheck và depends_on?

### 10.1. Mỗi API replica có healthcheck riêng

Trong lab, mỗi API chạy:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).close()"
  interval: 5s
  timeout: 4s
  retries: 3
```

`127.0.0.1` trong healthcheck là **chính container API đang được kiểm tra**, không phải replica khác hoặc Docker host. Một API có thể healthy, replica thứ hai unhealthy do lỗi file/process/resource; không nên coi toàn service đều healthy chỉ vì có ít nhất một API đang trả HTTP 200.

### 10.2. depends_on giúp startup, không giám sát suốt vòng đời

```yaml
depends_on:
  cache:
    condition: service_healthy
```

Compose chờ Redis healthy khi tạo/khởi động API theo đồ thị. Nhưng nếu Redis trở thành unhealthy sau đó, Compose **không tự dừng tất cả API**. Code ứng dụng phải có reconnect, timeout và retry an toàn trong runtime.

Nếu scale một service có dependency DB/cache, việc tăng replica có thể khiến **nhiều kết nối** tới dependency xuất hiện cùng lúc. Có thể cần giới hạn connection pool, startup jitter, readiness hợp lý và quota tài nguyên.

### 10.3. Service healthy khác end-to-end latency

Ba API cùng báo healthy không chứng minh gateway phân phối request đều hoặc p95 latency cải thiện. Cần kiểm tra:

- Số API container thực tế qua `ps`.
- Trạng thái health **của từng replica**.
- Request/giây của gateway và số request mỗi replica phục vụ.
- Latency p50/p95/p99, error rate, timeout.
- CPU/RAM thực tế, Redis latency, DB connection count.
- Kết quả kiểm thử end-to-end khi scale tăng/giảm.

Nếu throughput không tăng, hãy đo bottleneck trước khi tăng thêm `--scale api=10`.

## 11. Cân nhắc về project name, network và thao tác điều khiển

### 11.1. Project định danh ranh giới scale

```bash
docker compose -p lab-a up -d --scale api=3
docker compose -p lab-b up -d --scale api=2
```

Hai project có tập container/network riêng theo quy tắc Compose. Tuy nhiên chúng vẫn cùng dùng CPU/RAM/disk và không gian host port nếu chạy trên **cùng Engine**.

Khi dùng `-p` khác nhau, đừng nhầm API của project A và B hoặc xóa nhầm tài nguyên. Đường dẫn tên volume theo project cũng có thể khác; việc dữ liệu “mất” sau đổi project name thường do gắn **volume khác**, không phải do `--scale` tự xóa dữ liệu.

### 11.2. Docker context xác định nơi tạo replica

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose -p scale-service-lab ps
```

`docker compose up --scale` tác động vào **Engine của Docker context hiện tại**. Với Engine từ xa, file bind mount cần được hỗ trợ/hiện diện theo semantics remote host/daemon; lab giả định môi trường Docker local hoặc Desktop có cơ chế mount nguồn cục bộ tương thích.

Một Engine local Compose không tự trải container ra ba máy vật lý. Muốn multi-host orchestration, cần công cụ/quy trình khác thay vì giả định `--scale 3` nghĩa là ba host.

### 11.3. Lựa chọn replica riêng với --index

`docker compose exec`, `docker compose logs` và `docker compose port` có tùy chọn `--index` trong CLI hiện nay để chọn replica có chỉ số tương ứng.

Ví dụ:

```bash
docker compose exec --index 2 api python -c "import socket; print(socket.gethostname())"
docker compose logs --index 2 --tail 20 api
```

Với service có host port động:

```bash
docker compose port --index 2 web 80
```

**Không dùng chỉ số làm định danh bền vững** trong database, monitoring hoặc routing. Replicas có thể được recreate, index hoặc container identity thay đổi, nhất là khi thay project hoặc thay đổi cấu hình.

## 12. Chẩn đoán các lỗi scale thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Kiểm tra và cách sửa |
|---|---|---|
| `docker compose up -d --scale api=3` báo lỗi về `container_name` | Đặt tên container cố định | Bỏ `container_name`, để Compose cấp tên |
| Replica 2 báo `port is already allocated` | Mỗi replica cùng publish host port cố định | Bỏ `ports` của backend, dùng gateway hoặc host port động |
| Cả ba API chạy nhưng response chỉ thấy một hostname | Client giữ connection hoặc DNS/proxy chỉ chọn một IP | Kiểm tra `exec --index` từng replica; thiết kế LB thật |
| `docker compose ps api` chỉ thấy một container | Sai project/context, lệnh scale chưa chạy thành công, một container lỗi | Xem output `up`, `ps -a`, context và YAML |
| Replica 3 `unhealthy`, hai replica kia healthy | Lỗi riêng container, resource pressure, mount hoặc dependency | Xem `logs --index 3` và `inspect .State.Health` |
| API nhiều hơn nhưng request vẫn chậm | Redis/DB/IO là bottleneck hoặc gateway không phân phối | Đo throughput/latency/connections/tài nguyên |
| Scale lên 3 làm DB báo hết connection | Pool mỗi API làm tăng tổng connection | Giới hạn pool, cấu hình DB/proxy pool, giảm replica nếu cần |
| Scale down mất file upload | File chỉ có trong writable layer replica bị xóa | Chuyển sang shared/object storage phù hợp |
| Scale DB làm database lỗi | Cố dùng cùng PGDATA hoặc thiếu replication topology | Không scale DB kiểu stateless; thiết kế DB replication riêng |
| Sau recreate API, client báo connection reset | IP/connection cũ đã mất | Re-resolve tên service, reconnect, timeout/retry an toàn |
| `depends_on` có nhưng API vẫn lỗi vài giờ sau | Dependency mất kết nối sau startup | Retry/backoff, pool reconnect và health/monitoring |
| Scale lại khi chạy `up -d` lần sau | Số replica CLI không được ghi thành mặc định YAML | Ghi `--scale` trong script hoặc `scale: N` |
| Một máy thiếu RAM khi tăng API | Giới hạn tài nguyên host bị dùng quá mức | Kiểm tra `docker stats`, giới hạn mỗi replica và capacity |
| Nhiều API cùng dùng một named volume gây sai dữ liệu | Concurrent write không an toàn | Thiết kế storage đồng thời/transaction hoặc tách state |
| Chạy `down -v` để reset scale làm mất Redis/DB | Xóa named volume | Không dùng `-v` để sửa scale; restore backup nếu có |
| Host local không truy cập được service API | API không publish `ports` trong lab | Dùng inspector trên network; nếu cần host, thêm gateway hợp lệ |
| Lệnh `docker compose port api 8000` không có mapping | `expose` không phải `ports` | Đây là hành vi đúng; kiểm tra từ container khác |
| Scaling tưởng tự giảm theo CPU | Compose không có autoscaler mặc định trong lab | Thiết kế policy/controller ngoài hoặc thao tác rõ bằng CLI |

### 12.1. Bộ lệnh đọc trạng thái ít phá dữ liệu

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose ps api
docker compose ps -q api
docker compose logs --tail=100 api
docker stats --no-stream
```

`docker stats --no-stream` có thể hiển thị container khác trên cùng Engine; trong môi trường chia sẻ hãy lọc theo ID/project nếu cần và tránh thu thập thông tin không được phép. Với CI, ghi nhận phiên bản Compose, project name và image digest để tái hiện đúng vấn đề.

### 12.2. Điều tra theo lớp

```mermaid
flowchart TD
    Start["Scale lên 3 nhưng hệ thống lỗi"]
    Count{"Có đủ 3 container api?"}
    Config["Kiểm tra container_name,<br/>host ports, project/context"]
    Health{"Mỗi replica healthy?"}
    Logs["logs --index và<br/>inspect .State.Health"]
    Route{"Client/proxy thực sự<br/>gọi nhiều backend?"}
    DNS["Kiểm tra DNS caching,<br/>routing, connection reuse"]
    Perf{"Throughput/latency<br/>có cải thiện?"}
    Bottleneck["Đo CPU/RAM, DB/Redis,<br/>pool connections"]
    Done["Kết luận bằng metric,<br/>không chỉ số container"]
    Start --> Count
    Count -->|"Không"| Config
    Count -->|"Có"| Health
    Health -->|"Không"| Logs
    Health -->|"Có"| Route
    Route -->|"Không"| DNS
    Route -->|"Có"| Perf
    Perf -->|"Không"| Bottleneck
    Perf -->|"Có"| Done
```

Sơ đồ giúp tránh việc “cứ thêm replica” khi lỗi thật nằm ở host port, DNS, healthcheck, database hoặc connection pool.

## 13. Quy trình vận hành khi muốn tăng số API một cách có kiểm chứng

**Trước khi scale:**

1. Xác nhận đúng Docker context, project và service.
2. Kiểm tra ứng dụng có stateless hoặc state-sharing phù hợp.
3. Bỏ `container_name` và host port cố định khỏi service cần scale.
4. Đảm bảo image/mount/secrets cho **mọi replica** hợp lệ.
5. Kiểm tra dependency DB/cache có capacity và connection limits.
6. Bảo đảm gateway/client có cơ chế chọn nhiều replica, nếu mục tiêu là tăng throughput HTTP.
7. Ghi baseline latency, throughput, errors, CPU/RAM.

**Trong khi scale:**

```bash
docker compose config --quiet
docker compose up -d --scale api=3
docker compose ps api
docker compose logs --tail=50 api
```

Chờ các replica đạt trạng thái sẵn sàng qua healthcheck/test thật, rồi thực hiện request end-to-end. Không đo hiệu năng khi các replica còn `starting` và chưa nhận traffic.

**Sau khi scale:**

1. Xác nhận ba container `api` bằng `ps`, IDs và `exec --index`.
2. Kiểm tra từng health state; không chỉ nhìn một response của gateway.
3. Xem gateway/load balancer có phân phối request không.
4. Theo dõi p95/p99 latency, error rate và throughput, không chỉ CPU.
5. Theo dõi Redis/DB connections, locks, queue depth và I/O.
6. Nếu phải giảm replica, điều phối graceful shutdown/draining.
7. Ghi rõ số replica mong muốn trong script/Compose cho những lần `up` tiếp theo.
8. Không xóa volumes, secrets hoặc dữ liệu chỉ để “làm sạch” scale.

## 14. Bài tập tự kiểm tra

### Câu 1 — Một service có container_name cố định

```yaml
services:
  api:
    image: python:3.12-alpine
    container_name: api-fixed
```

Chạy `docker compose up -d --scale api=3` có hợp lệ không?

**Đáp án:** Không. `container_name` chỉ cho phép một tên/container cố định, khiến Compose không thể scale service quá một. Bỏ `container_name` để Compose tự quản lý định danh replica.

### Câu 2 — Ba container có được cùng listen port 8000 không?

Ba API container đều chạy Python server nghe `0.0.0.0:8000` **bên trong container**. Có xung đột không nếu không publish `ports`?

**Đáp án:** Không. Mỗi container có network namespace riêng và cùng cổng container là bình thường. Xung đột xuất hiện khi nhiều container cố bind **cùng host IP+port**.

### Câu 3 — Port mapping nào cản scale?

```yaml
ports:
  - "127.0.0.1:18080:8000"
```

Nếu scale `api=3` trên một Engine, lỗi nào có thể xuất hiện?

**Đáp án:** Replica thứ hai hoặc thứ ba không thể dùng lại host port `18080`, gây lỗi allocated/bind. Dùng gateway publish một cổng ổn định hoặc host port động khi có nhu cầu.

### Câu 4 — --scale có tự cân bằng tải không?

`docker compose ps api` cho thấy ba API đều healthy. Client gọi `http://api:8000/whoami` nhiều lần nhưng chỉ thấy một hostname. Có chứng minh scale thất bại không?

**Đáp án:** Không. Client có thể reuse connection hoặc chọn cùng địa chỉ DNS. Xác minh đủ ba replica bằng `ps`/`exec --index`; muốn phân phối HTTP request cần client/gateway có chiến lược load balancing đúng.

### Câu 5 — Giới hạn RAM khi tăng replica

Cấu hình `mem_limit: 256m` cho API, sau đó scale từ 1 lên 3. Giá trị đó là giới hạn tổng của cả service không?

**Đáp án:** Không. Nó thường áp dụng cho **mỗi container** theo Engine; tổng ngân sách theo mức giới hạn có thể tăng cùng số replica, còn lượng RAM thực tế tùy workload.

### Câu 6 — Có nên scale PostgreSQL dùng chung một volume?

Ba container PostgreSQL đều khai báo `db_data:/var/lib/postgresql/data`. Có tạo thành một cluster HA tự động không?

**Đáp án:** Không. Dùng chung raw data directory giữa các server PostgreSQL độc lập không phải replication và có thể phá tính toàn vẹn. DB HA cần topology, replication, leadership, failover và volume phù hợp.

### Câu 7 — Scale down có xóa named volume Redis không?

Bạn chạy `docker compose up -d --scale api=1` từ trạng thái `api=3`. Redis dùng `cache_data:/data`. Volume Redis có bị xóa theo mặc định không?

**Đáp án:** Không. Thao tác chỉ điều chỉnh số API container theo mô hình, không tự xóa named volume Redis. Tuy nhiên writable layer của replica API bị loại có thể mất.

### Câu 8 — depends_on đã đủ để chạy lâu dài chưa?

`api` phụ thuộc `cache: service_healthy` lúc startup. Sau đó Redis restart, API gặp connection reset. Có phải Compose sẽ tự reconnect Redis thay ứng dụng không?

**Đáp án:** Không. `depends_on` chủ yếu điều phối startup; ứng dụng cần timeout, reconnect và retry an toàn cho lỗi runtime.

### Câu 9 — Scale lên mà throughput không tăng

API scale từ 1 lên 4, nhưng throughput giữ nguyên và latency tăng. Nên xem gì trước?

**Đáp án:** Kiểm tra gateway có gửi traffic cho mọi replica không, rồi đo CPU/RAM, Redis/DB latency, số connection/pool, lock, I/O và retry storm. Không coi số container là bằng chứng throughput tăng.

### Câu 10 — Có nên hard-code hostname api-2?

Một service khác lưu IP của `api-2` trong config và dùng mãi. Sau recreate API, địa chỉ này còn ổn định không?

**Đáp án:** Không. IP container có thể đổi. Dùng service DNS và một cơ chế client/load balancing theo nhu cầu; tên/index replica không phải định danh bền vững cho production.

### Câu 11 — Gọi exec đúng replica

Bạn muốn kiểm tra replica thứ hai của `api`. Lệnh nào phù hợp?

**Đáp án:** `docker compose exec --index 2 api python -c "import socket; print(socket.gethostname())"`. Có thể đọc log tương ứng bằng `docker compose logs --index 2 api`.

### Câu 12 — Scale có trải container qua nhiều host không?

Docker context trỏ tới một Engine trên máy phát triển. Chạy `docker compose up -d --scale api=3` có tự tạo một replica trên mỗi máy trong cụm ba host không?

**Đáp án:** Không. Local Compose quản lý container trên Engine đích. Muốn orchestration đa host cần hạ tầng/công cụ chuyên dụng.

### Câu 13 — Một request thanh toán bị cắt khi scale down

Một replica bị dừng trong lúc đã commit DB nhưng chưa gửi response. Client retry tạo giao dịch mới. `--scale` có bảo đảm exactly-once không?

**Đáp án:** Không. Cần gateway draining, graceful shutdown, transaction/idempotency key và chính sách retry phù hợp; `--scale` chỉ điều chỉnh số container.

### Câu 14 — CLI scale và YAML scale khác nhau thế nào?

Compose file đặt `api.scale: 2` nhưng bạn chạy `docker compose up -d --scale api=5`. Lệnh nào quyết định số replica trong lần up này?

**Đáp án:** `--scale api=5` ghi đè `scale: 2` theo Docker Docs. Khi chạy các lệnh up sau đó, phải quản lý số replica mong muốn rõ ràng thay vì giả định override tạm thời là thay đổi YAML.

---

## Tài liệu tham khảo

- [Docker Docs — docker compose up: --scale SERVICE=NUM](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Compose services: container_name và scale](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Networking in Compose: service DNS và dynamic ports](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — docker compose exec: --index](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Docs — docker compose logs: --index](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose port: --index](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Docs — docker compose scale](https://docs.docker.com/reference/cli/docker/compose/scale/)
- [Docker Docs — Compose resource constraints](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Control startup order and dependency health](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Volumes và dữ liệu bền vững](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

**Ghi nhớ:** `docker compose up -d --scale api=3` yêu cầu **ba container** của **một service `api`**, không yêu cầu ba service riêng hay ba Docker hosts. Để scale được, **không đặt `container_name`**, không bắt các replica cùng dùng một **host port cố định**, và chỉ nhân bản những workload được thiết kế cho nhiều instance. Hãy kiểm chứng qua `docker compose ps api`, `exec --index` và healthcheck của từng replica; phân biệt **DNS service discovery với load balancing thực sự**, tính lại capacity của Redis/DB và giữ trạng thái quan trọng ngoài writable layer container. Khi scale down, chú ý graceful shutdown; tuyệt đối không dùng `down -v` như cách chỉnh số replica.
