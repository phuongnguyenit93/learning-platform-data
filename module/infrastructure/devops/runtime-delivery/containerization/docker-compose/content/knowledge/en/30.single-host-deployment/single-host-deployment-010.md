# Xác định khi nào cần chuyển sang nền tảng điều phối khác

> **Chương:** Triển khai trên một host  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một hệ thống API, PostgreSQL, Redis, message broker và worker có thể chạy tốt bằng một file `compose.yaml` trên một máy Linux. Mỗi service có healthcheck, volume, network và restart policy. Khi nhu cầu tăng, nhóm triển khai thêm replica của worker bằng `docker compose up --scale worker=3`. Điều này **không tự biến stack thành hệ thống chịu lỗi nhiều máy**: cả ba worker vẫn chạy trên cùng Docker Engine/host. Nếu máy đó mất nguồn, Docker daemon không thể tự chuyển các container sang một host dự phòng.

Đó là lúc câu hỏi xuất hiện: **Có cần chuyển khỏi Docker Compose sang một nền tảng điều phối khác không?** Không nên trả lời chỉ bằng số container, số người dùng hay mức độ nổi tiếng của Kubernetes. Một dịch vụ nội bộ ít nhạy cảm có thể sử dụng Compose trên một host được vận hành cẩn thận trong thời gian dài. Ngược lại, một dịch vụ nhỏ nhưng có yêu cầu **không gián đoạn khi mất cả host** có thể cần nền tảng nhiều node hoặc kiến trúc được quản lý ngay từ đầu.

Quyết định đúng là so sánh **yêu cầu có thể kiểm chứng** với **khả năng thực của kiến trúc hiện tại**, tính cả chi phí và năng lực vận hành của nền tảng mới. Bài học này cung cấp tiêu chí nhận diện ngưỡng chuyển đổi, ma trận quyết định, ví dụ tình huống và một lab Compose an toàn để thấy rõ sự khác nhau giữa **scale container** với **chịu lỗi host**. Bài cũng hướng dẫn lập kế hoạch di chuyển từng bước, giữ nguyên image đã kiểm chứng, bảo vệ dữ liệu bền vững và kiểm soát rollback.

## 1. Mục tiêu học tập và điều kiện chuẩn bị

Sau bài này, bạn có thể:

1. Trình bày Docker Compose làm tốt điều gì trong một **Docker Engine/host** và những yêu cầu mà nó không tự đáp ứng.
2. Phân biệt **restart container**, **scale nhiều replica trên một host**, **failover giữa host**, **auto-scaling** và **rolling deployment**.
3. Dùng **SLO**, **RTO**, **RPO**, yêu cầu bảo trì, dự kiến tăng trưởng và khả năng chịu lỗi để xác định nhu cầu điều phối.
4. Nhận diện những giới hạn của host đơn về CPU/RAM/disk, mạng, persistent volumes, cổng host và nguồn điện.
5. Đánh giá nhu cầu scheduler đa node, service discovery/routing, probes, deployment orchestration, secrets, network policy và audit.
6. Hiểu rằng việc chuyển sang Kubernetes, Docker Swarm, Nomad, dịch vụ container được quản lý hay serverless containers đều có **chi phí và phạm vi khác nhau**; không có một đáp án mặc định.
7. Chạy lab hai service `api` và `worker`, scale worker thành ba replica, kiểm tra tất cả đang nằm trên một Docker daemon và quan sát tác động khi dừng API **thủ công**.
8. Xây dựng **decision record** có bằng chứng, tiêu chí chấp nhận và điều kiện không chuyển đổi.
9. Chuẩn bị image digest, config/secrets, healthcheck/readiness, shutdown, dữ liệu và quan sát trước khi di chuyển.
10. Lập kế hoạch proof of concept, rollout, kiểm thử host failure, migration dữ liệu và rollback với ranh giới an toàn.

**Chuẩn bị để làm lab:** Docker Engine hoặc Docker Desktop chạy Linux containers, Docker Compose V2, quyền pull `python:3.12-alpine` và một terminal:

```bash
docker compose version
docker version
docker context show
```

Chỉ chạy lab trên **Docker daemon cá nhân/được phép thử nghiệm**. Không thực hiện các thí nghiệm cắt mạng, kill daemon, reboot server, làm mất volume hoặc mô phỏng host failure trực tiếp trên máy đang phục vụ hệ thống thật. Ví dụ Bash dành cho Linux/macOS/WSL/Git Bash; PowerShell dùng cú pháp khác với một số lệnh shell.

## 2. Docker Compose giải quyết tốt những bài toán nào?

Compose khai báo một ứng dụng nhiều container dưới dạng model: services, networks, volumes, configs, secrets, healthchecks, environment, dependencies và resource constraints. Nó đặc biệt hữu ích khi toàn bộ stack được triển khai tới **một Docker Engine** với vòng đời mà nhóm có thể quản lý.

| Nhu cầu | Cơ chế Compose thường dùng | Lợi ích thực tế |
|---|---|---|
| Khởi động nhiều service liên quan | `services` và `docker compose up` | Tái tạo stack dev/test và một số hệ thống host đơn |
| Giao tiếp giữa service | Compose network, DNS theo service name | Không cần hard-code IP container |
| Lưu dữ liệu khi recreate container | Named volumes/bind mounts có quản trị | Dữ liệu tồn tại qua vòng đời container khi cấu hình đúng |
| Cấp cấu hình | `environment`, `env_file`, `configs`, `secrets` | Tách một phần code/image khỏi runtime config |
| Điều phối thứ tự startup | `depends_on` với health/completion conditions | Giảm race condition khởi động |
| Theo dõi mức sống cơ bản | `healthcheck`, `docker compose ps`, logs | Phát hiện các lỗi readiness/tiến trình ở mức service |
| Thử lại sau process exit | Docker restart policy | Tự restart trong những trường hợp container exit phù hợp |
| Scale service stateless trong một daemon | `docker compose up --scale worker=3` | Tăng số container cùng service trên host đó |
| Triển khai image đã phát hành | `image`, `pull`, `up --no-build` | Không nhất thiết build lại trên host triển khai |
| Dọn môi trường test | `docker compose down`, tùy chọn cleanup có kiểm soát | Giảm tài nguyên tồn đọng khi job kết thúc |

Những tính năng này **không hề nhỏ**. Nếu yêu cầu thực tế có thể được đáp ứng bằng chúng, còn nhóm có quy trình backup, restore, monitoring, bảo mật và host maintenance rõ ràng, thì chưa có lý do kỹ thuật bắt buộc phải chọn một nền tảng phức tạp hơn.

**Điểm giới hạn cần nói rõ:** Một lần `docker compose up` bình thường điều khiển một Docker endpoint/daemon. Việc bạn có nhiều Docker contexts hoặc chạy Compose từ máy remote **không tự tạo scheduler phân phối các replica tới nhiều host và di chuyển chúng khi host lỗi**.

## 3. Điều phối container nghĩa là gì?

“Có nhiều container” không đồng nghĩa “cần orchestration đa node”. Một **nền tảng điều phối** có thể cung cấp một hoặc nhiều khả năng sau, tùy sản phẩm, phiên bản và cách cấu hình:

- **Declarative desired state:** mô tả số instance/service mong muốn; control plane giám sát và tiến tới trạng thái đó.
- **Scheduling/placement:** chọn node còn đủ tài nguyên, đúng architecture, labels/taints/constraints và quy tắc phân tán lỗi.
- **Reconciliation:** tạo lại workload khi process, container hoặc node không còn đáp ứng yêu cầu.
- **Service routing/discovery:** cung cấp cách truy cập các replica thay đổi IP và giảm/chuyển lưu lượng khỏi instance chưa ready.
- **Rollout/rollback:** cập nhật phiên bản theo từng bước, kiểm tra readiness và có chiến lược xử lý thất bại.
- **Autoscaling:** thay số replica theo metrics/sự kiện khi có cơ chế autoscaler được triển khai.
- **Resource/policy governance:** quota, giới hạn, namespace/tenant, identity, secrets và network policy khi được hỗ trợ.
- **Operations:** audit, monitoring, admission/change controls và automation ở phạm vi fleet.

Nhưng tên gọi “orchestrator” **không tự bảo đảm** khả năng chịu lỗi, an toàn, autoscale hay zero-downtime. Ví dụ một Kubernetes cluster **chỉ có một node** vẫn là một điểm hỏng vật lý. Một cluster nhiều node nhưng chỉ có **một replica** và local-only volume vẫn có thể không giữ dịch vụ hoặc dữ liệu khi node chết.

### 3.1. Phân biệt năm hành vi rất dễ nhầm

| Hành vi | Câu hỏi cần trả lời | Compose host đơn |
|---|---|---|
| **Restart** | Process chết, container có thể được chạy lại không? | Có restart policy của Docker trong các điều kiện thích hợp |
| **Scale trên một host** | Có tạo thêm container `worker` cùng service không? | Có, với `--scale` trong giới hạn tài nguyên/cấu hình |
| **Reschedule giữa host** | Host A chết, workload tự được đặt sang host B không? | **Không tự có** với một Compose project trên Docker Engine host đơn |
| **Rolling update có điều tiết traffic** | Có thay replica dần, tôn trọng readiness/availability budget không? | Không có bộ điều phối rolling/traffic shift đa node tích hợp như một orchestrator chuyên dụng |
| **Autoscale** | Số replica tự đổi theo queue/CPU/RPS và capacity không? | Không có autoscaler fleet tích hợp chỉ từ `compose.yaml` |

Đôi khi một nhóm xây dựng proxy, load balancer, CI script hoặc watchdog **bên ngoài Compose** để bù một số tính năng. Khi đó phải đánh giá **toàn bộ hệ thống** gồm Compose **và các công cụ bổ sung**, không chỉ nhìn file YAML. Nếu cơ chế tự viết đã phức tạp hơn việc vận hành một nền tảng phù hợp, đó là tín hiệu nên xem xét chuyển đổi.

## 4. Dấu hiệu mạnh nhất: yêu cầu sống sót khi mất cả host

### 4.1. Restart policy không giải quyết sự cố phần cứng

```text
                LOAD BALANCER / CLIENT
                         |
                         v
            +---------------------------+
            | HOST A / Docker Engine    |
            |                           |
            | api-1   worker-1          |
            | api-2   worker-2          |
            |          worker-3         |
            | db-1 / local volume       |
            +---------------------------+
                         |
               HOST A MẤT ĐIỆN
                         |
                         v
             TẤT CẢ replicas ở A mất

        restart policy cần Docker Engine/host
        hoạt động trở lại để có tác dụng.
```

`restart: unless-stopped` hoặc `restart: always` giúp Docker khởi động lại **container trên daemon/host đó** theo policy. Nếu disk của máy hỏng, network của máy mất, host mất nguồn hoặc VM bị xóa, Docker daemon không còn điều kiện để tự khôi phục workload trên một máy khác.

**Gợi ý tiêu chí quyết định:** Nếu hệ thống có yêu cầu **tự phục vụ tiếp sau khi mất một host** mà không phải chờ người vận hành khôi phục host gốc, kiến trúc Compose đơn host **không đáp ứng** mục tiêu đó. Nên đánh giá phân tán workload sang nhiều failure domains, load balancing và điều phối/failover phù hợp.

Tuy vậy, **chuyển nền tảng chỉ là một phần của lời giải**: cơ sở dữ liệu, message broker, secrets, storage và đường mạng cũng phải có kế hoạch failover. Đặt ba API pods lên ba node vẫn không giúp ích nếu toàn bộ request bị chặn bởi một PostgreSQL duy nhất trên máy đã chết.

### 4.2. SLO, RTO và RPO là ngôn ngữ quyết định

| Khái niệm | Ý nghĩa | Cách áp dụng |
|---|---|---|
| **SLO** (Service Level Objective) | Mục tiêu đo được về chất lượng/khả dụng | Ví dụ tỷ lệ request thành công và p95 latency theo cửa sổ thời gian |
| **RTO** (Recovery Time Objective) | Thời gian mục tiêu tối đa để khôi phục dịch vụ sau sự cố | Một host hỏng có thể mất bao lâu để sửa hoặc dựng máy thay thế? |
| **RPO** (Recovery Point Objective) | Mức mất dữ liệu theo thời gian tối đa chấp nhận được | Backup/replication có cho phép mất tối đa bao nhiêu dữ liệu? |
| **Error budget** | Mức lỗi/gián đoạn có thể dùng trong giới hạn SLO | Bảo trì và rollout có làm tiêu hao quá nhanh ngân sách lỗi không? |

Ví dụ tình huống (số liệu **giả định**):

- Công cụ xem báo cáo nội bộ có thể ngừng 2 giờ sau khi host hỏng, restore từ backup ngày hôm trước được chấp nhận. Compose một host có thể là lựa chọn hợp lý nếu runbook thực sự đạt RTO/RPO đã thỏa thuận.
- API thanh toán cần phục vụ tiếp khi một máy vật lý mất nguồn, RTO 5 phút và RPO gần bằng 0 cho bản ghi giao dịch. Compose đơn host cộng local volume **không đủ**; cần kiến trúc ứng dụng, lưu trữ và hạ tầng được thiết kế/kiểm thử cho các mục tiêu đó.

RTO/RPO là **mục tiêu**, không phải lời bảo đảm đến từ việc ghi trong tài liệu. Cần thử host-loss simulation có kiểm soát, restore drill và đo kết quả thực; nền tảng mới cũng phải được chứng minh đáp ứng chúng.

### 4.3. Phân biệt khôi phục tự động với khôi phục theo runbook

Một số hệ thống **không cần** tự động reschedule. Nếu downtime vài chục phút được phép, có thể giữ Compose và đầu tư vào:

1. Golden image/VM template và infrastructure-as-code để dựng host mới.
2. Image digest đã kiểm chứng lưu trong registry.
3. Backup/snapshot có kiểm chứng restore.
4. Restore script/routine được kiểm thử định kỳ.
5. DNS/reverse proxy failover hoặc cách chuyển endpoint có kế hoạch.
6. On-call/runbook rõ ràng và monitoring báo đúng thời điểm.

Nếu quy trình thủ công này **không đạt RTO** hoặc phụ thuộc quá nhiều vào một người, đã xuất hiện khoảng trống vận hành có thể biện minh cho đầu tư vào orchestration.

## 5. Dấu hiệu về quy mô: host đơn không còn đủ tài nguyên

### 5.1. Tăng replica chưa chắc tăng capacity tổng

```yaml
services:
  worker:
    image: example/worker:demo
    mem_limit: 512m
    cpus: 0.5
```

Đây là fragment minh họa, không phải image runnable của lab. Nếu scale thành ba replica trên cùng một host:

```bash
docker compose up -d --scale worker=3
```

Docker có thể tạo ba container (nếu service có thể scale). Nhưng tất cả vẫn dùng tài nguyên từ **một host/VM** và cạnh tranh với database, cache, OS, filesystem cache, log collector và các workload khác.

| Trường hợp | Scale trong Compose có thể giúp? | Giới hạn |
|---|---|---|
| Worker xử lý nhiều message độc lập, host còn CPU/RAM | **Có thể**, tăng concurrency | Cần broker semantics, ack/idempotency và kiểm tra tổng RAM |
| Một tác vụ cần 2 GiB RAM, mỗi container chỉ có 1 GiB hard limit | **Không**, thêm replica không làm một tác vụ được 2 GiB | Phải thay task design/resource limit |
| Host A đã gần đầy RAM/disk | Thường không | Thêm replica có thể gây OOM và I/O contention |
| Cần tận dụng 5 máy Linux khác nhau | Không tự động bởi một Compose project | Cần placement/scheduler hoặc quy trình multi-host khác |
| Cần tự tăng/giảm replica theo queue depth ban đêm | Không tự động từ Compose core | Cần autoscaling/controller/automation riêng |

**Lưu ý:** `mem_limit` và `cpus` là giới hạn/điều tiết, không có nghĩa memory/CPU được cấp phát trước theo lượng đó. Capacity planning cần đo **mức dùng thực, peak, headroom, swap/I/O và sức chịu đựng của host**.

### 5.2. Khi nào cần scheduler và placement?

Một nền tảng có scheduler trở nên hữu ích khi cần:

- Tự chọn node còn đủ CPU/RAM/accelerator/GPU.
- Đặt workload vào node có architecture/driver/zone phù hợp.
- Phân tán replica qua failure domains (node/zone) để tránh cùng chết.
- Cô lập workload nhạy cảm khỏi job batch không tin cậy.
- Đưa service mới lên node khác nếu node cũ không sẵn sàng.
- Sử dụng nhiều host như **một pool capacity được quản trị**.

Compose trên một daemon **không tự giải quyết placement nhiều host**. Có thể vận hành nhiều Compose projects trên nhiều máy bằng automation bên ngoài, nhưng lúc đó bạn đang tự xây dựng ít nhất một phần hệ thống điều phối, cần đánh giá chi phí bảo trì của nó.

### 5.3. Không chờ đến khi CPU 100% mới bắt đầu đánh giá

Ngưỡng chuyển đổi nên bắt đầu từ **dự báo nhu cầu và các ràng buộc không thể đạt**, không phải chỉ từ cảnh báo hiện tại. Nếu sắp có chiến dịch tăng tải lớn, hãy đo khả năng scale và thời gian cấp máy mới trước khi hệ thống quá tải. Tuy nhiên, không có một quy tắc phổ quát như “hơn 10 containers là phải dùng Kubernetes”.

## 6. Cập nhật phiên bản: yêu cầu zero-downtime/controlled rollout

### 6.1. Compose `up` có thể recreate container

Ví dụ:

```bash
docker compose pull api
docker compose up -d --no-build api
```

Khi image/config thay đổi, Compose có thể recreate container để áp cấu hình mới. Với một API chỉ có một replica hoặc cổng host cố định, quá trình này có thể tạo **khoảng gián đoạn**. `healthcheck` giúp quan sát khả dụng, nhưng không tự thực hiện một chiến lược rolling update, quản lý số replica khả dụng hay traffic shifting.

Đừng khẳng định mọi `docker compose up -d` đều downtime. Downtime phụ thuộc kiến trúc thực tế: reverse proxy, nhiều instance phía sau load balancer, cách stop/start, readiness và phương án chuyển traffic. Nhưng **Compose đơn thuần không cung cấp quy trình rollout đa node có budget/traffic routing tích hợp như một nền tảng điều phối chuyên dụng**.

### 6.2. Những yêu cầu rollout có thể thúc đẩy chuyển đổi

| Yêu cầu | Ví dụ | Vì sao quan trọng? |
|---|---|---|
| Giữ N instance ready | Không bao giờ xuống dưới 2 API replicas ready | Cần cập nhật có thứ tự và tính availability budget |
| Canary | 5% traffic sang image mới trước khi tăng dần | Cần traffic control và metrics |
| Blue/green | Hai phiên bản cùng chạy, đổi routing có rollback nhanh | Cần capacity và điểm chuyển lưu lượng |
| Automatic rollback | Rollout dừng/quay lại khi readiness/SLO sai | Cần integration với deployment controller/observability |
| Graceful draining | Chờ request/job đang xử lý trước khi stop | Cần app logic, load balancer và termination config |
| Change window nhỏ | Deploy nhiều lần/ngày mà gián đoạn rất thấp | Automation và safety checks mang giá trị cao |

Một reverse proxy ngoài Compose có thể tạo blue/green trên **một host**, nhưng nếu host chết thì **cả blue và green cùng mất**. Phải phân biệt **giảm gián đoạn do deploy** với **chịu lỗi phần cứng**.

### 6.3. Điều phối không thay thế thiết kế ứng dụng

Ngay cả khi nền tảng hỗ trợ rolling update:

- App cần liveness/readiness chính xác.
- Shutdown phải xử lý `SIGTERM`, đóng kết nối và ngừng nhận job mới.
- Consumer cần ack/retry/idempotency khi có message được giao lại.
- Database schema migration phải tương thích giữa hai phiên bản trong giai đoạn rollout.
- Các trạng thái phiên/giỏ hàng phải được externalize nếu nhiều replica cần chia sẻ.

Nếu ứng dụng không xử lý shutdown đúng, một nền tảng mạnh hơn vẫn có thể mất request hay tạo tác vụ trùng.

## 7. Routing, service discovery và tải giữa các replica

### 7.1. Compose DNS không tự là HTTP load balancer hoàn chỉnh

Trong network Compose, service name giúp container tìm thấy service khác. Nhưng **DNS name resolution không thay thế một gateway/reverse proxy** có kiểm tra readiness, sticky session nếu cần, circuit breaker và chiến lược chuyển lưu lượng được thiết kế.

Nếu scale một web service có:

```yaml
ports:
  - "8080:8080"
```

thì nhiều replica cùng cố bind host port 8080 có thể **xung đột**. Không nên tăng replica rồi mặc định rằng Compose sẽ tự tạo một virtual IP/ingress load balancer ở cổng host cố định.

### 7.2. Khi routing phức tạp hơn một reverse proxy

Các tín hiệu nên đánh giá nền tảng điều phối:

- Cần cân bằng tải tự động trên **nhiều host** khi instance thêm/bớt.
- Cần loại instance khỏi traffic dựa trên readiness và health liên tục.
- Cần traffic splitting/canary hoặc failover cross-zone.
- Nhiều team triển khai services độc lập với policy route/identity chung.
- Service-to-service policies, egress restrictions và certificate rotation trở nên khó vận hành bằng công cụ tự ghép.

Tuy vậy, **orchestrator không bảo đảm latency tốt hoặc failover đúng ngay khi cài đặt**. Cần cấu hình ingress/service network, TLS, health checks và đo hành vi trong fault test.

## 8. Stateful services: ranh giới khó nhất khi chuyển nền tảng

### 8.1. Host đơn thường có local volumes

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Đây là fragment về volume, **chưa runnable** vì thiếu bootstrap/credential PostgreSQL. Named volume thuận tiện cho dữ liệu bền vững khi recreate container **trên cùng host/volume backend**, nhưng nó không tự sao chép bytes sang host khác.

Khi host A chết, một scheduler có thể tạo pod/container DB trên host B, nhưng **không thể tự làm dữ liệu PostgreSQL trên local disk A xuất hiện ở B**. Phải có storage dùng được giữa node, replication database, backup/restore, hoặc managed database có cơ chế HA phù hợp.

### 8.2. RTO/RPO của dữ liệu cần kiến trúc riêng

| Thành phần | Trạng thái/dữ liệu | Điểm cần giải trước khi di chuyển |
|---|---|---|
| API stateless | Không giữ state bền trên local writable layer | Sessions, file uploads, caches có externalize chưa? |
| PostgreSQL/MySQL | Transactional data, WAL, schema | Replication, backups, failover, restore drill, migrations |
| Redis cache | Cache TTL, eviction, có thể tái tạo hay không | Phân biệt cache thuần với dữ liệu nghiệp vụ không thể mất |
| RabbitMQ/broker | Queues/messages/acks | Durability, queue topology, consumer recovery và idempotency |
| File uploads | Object/data người dùng | Object storage/replicated filesystem, quyền/retention |
| Config/secrets | Key/cert/password | Secret store/rotation, identity, CA/trust policies |

**Đừng dùng `docker compose down -v` để di chuyển hoặc rollback database.** Thao tác này có thể xóa named volumes. Chuyển môi trường cần sao lưu nhất quán, khôi phục thử, xác minh quyền và kế hoạch cutover.

### 8.3. Có thể chỉ di chuyển phần stateless

Không cần chuyển mọi service cùng lúc. Một lộ trình ít rủi ro thường là:

1. Giữ DB/broker trên dịch vụ được quản lý hoặc host đã có HA/backup riêng.
2. Di chuyển API/worker stateless sang nền tảng có scheduler.
3. Cấp secrets và network identity theo môi trường mới.
4. Kiểm thử latency, connection pooling, migrations và failover giữa node.
5. Chỉ di chuyển stateful services khi có lý do và thiết kế storage tương ứng.

Tránh “big bang migration” nếu quy trình tách tầng cho phép giảm phạm vi thay đổi.

## 9. Bảo mật và quản trị: khi nhiều team cùng vận hành

### 9.1. Một host dùng chung có nhiều rủi ro

Docker daemon có quyền rất cao trên host. Một người/CI job được phép thao tác Docker socket có thể có khả năng quản lý container khác, gắn host paths hoặc sử dụng đặc quyền vượt nhu cầu ứng dụng. Việc đặt hai Compose projects ở hai network **không tự tạo tenant isolation mạnh**.

Khi mở rộng tổ chức, nhu cầu có thể bao gồm:

- RBAC/identity phân quyền team, namespace/project hoặc môi trường.
- Approval/admission policies để cấm privileged, host mounts, tag không kiểm chứng.
- Network policies/egress controls và mTLS cho luồng nhạy cảm.
- Secrets từ manager, rotation, audit và không in qua `docker compose config`.
- Quotas, resource requests/limits và kiểm soát noisy neighbor.
- Tách build runner và production runtime để tránh dùng chung Docker socket.
- Audit ai thay image, ai deploy và ai có quyền xem log/data.

Đó có thể là lý do lớn để chuyển platform, **dù số container còn ít**. Nhưng phải xác minh sản phẩm đích thực sự hỗ trợ và tổ chức đã **cấu hình đúng** các controls đó; tên sản phẩm một mình không giải quyết security.

### 9.2. Không nhất thiết chuyển platform mới quản trị được

Với một host và một team:

- Cấp quyền Docker thật hẹp, dùng host hardening.
- Dùng GitOps/CI có phê duyệt và image digest đã được kiểm chứng.
- Tách secrets khỏi Compose file/Git.
- Review port exposure, user/root, capabilities, bind mounts và resource limits.
- Thu logs/metrics tập trung, backup/restore và audit release.
- Giữ đường rollback rõ ràng.

Các biện pháp này có thể giải quyết rất nhiều rủi ro **mà không cần** xây cluster phức tạp.

## 10. Quan sát và xử lý sự cố: cần biết gì để vận hành nhiều node?

### 10.1. Một host còn có thể quan sát trực tiếp

Trong Compose host đơn:

```bash
docker compose ps -a
docker compose logs --no-color --tail=100
docker stats --no-stream
```

Các lệnh này hữu ích cho chẩn đoán. Tuy nhiên, khi host chết, log trong writable layer/local log driver có thể không dễ truy cập. Nếu quy trình khôi phục phụ thuộc vào việc SSH vào host bị hỏng để xem log, bạn đã có rủi ro vận hành cần giải quyết ngay cả trước khi dùng cluster.

### 10.2. Multi-node không tự tạo observability

Nền tảng điều phối thêm các loại trạng thái mới: scheduling failure, node not ready, control plane, ingress/gateway, volume attach, certificate, cluster DNS và resource quota. Vì vậy cần:

- Logs, metrics, traces có correlation ID theo request.
- Node/container/service/pod readiness, restart, OOM và rollout metrics.
- Alert gắn với user-impacting SLO thay vì chỉ đếm containers.
- Dashboard, runbook/on-call và khả năng phân tích khi một node mất.
- Kiểm toán changes và cấu hình runtime thực tế.

Nếu đội ngũ chưa đủ khả năng quản lý hệ thống quan sát và vận hành này, một dịch vụ điều phối **managed** hoặc tăng cường host đơn có thể ít rủi ro tổng thể hơn việc tự vận hành cluster.

## 11. Lab an toàn: scale 3 worker vẫn chỉ là một Docker host

### 11.1. Mục tiêu và giới hạn lab

Lab có hai services dùng `python:3.12-alpine`:

- `api`: HTTP endpoint `/ready` và `/info`, publish tại `127.0.0.1:18090` trên Docker host local.
- `worker`: process Python in tên hostname container định kỳ, không publish host port, có thể scale nhiều replica.

Lab không dùng database, bind mount, named volume, secrets, host network, privileged container hoặc lệnh phá Docker daemon. Mọi container được tạo trong Compose project `compose-orchestration-decision-lab`.

**Chỉ dùng Docker daemon thử nghiệm.** Bài lab **không** thử mất điện, kill daemon hoặc xóa volume để “chứng minh” host failure. Giới hạn đó được phân tích bằng sơ đồ ở phần 4 và bảng quyết định sau lab.

### 11.2. Cấu trúc thư mục

```text
compose-orchestration-decision-lab/
  compose.yaml
```

Tạo một thư mục riêng, rồi đặt nội dung `compose.yaml` dưới đây vào đó. Không thêm `container_name` cố định hoặc cổng host cho `worker`, vì điều đó sẽ phá khả năng scale.

### 11.3. File `compose.yaml` hoàn chỉnh

```yaml
name: compose-orchestration-decision-lab

services:
  api:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -u
      - -c
      - |
        import json
        import socket
        import time
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        started = time.monotonic()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/ready":
                    payload = {"status": "ready"}
                elif self.path == "/info":
                    payload = {
                        "service": "api",
                        "container_host": socket.gethostname(),
                        "uptime_seconds": int(time.monotonic() - started),
                    }
                else:
                    self.send_error(404, "Not Found")
                    return
                data = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        print("API_STARTED", socket.gethostname(), flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready',timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    ports:
      - "127.0.0.1:18090:8080"
    restart: unless-stopped

  worker:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 96m
    command:
      - python
      - -u
      - -c
      - |
        import socket
        import time

        name = socket.gethostname()
        print("WORKER_STARTED", name, flush=True)
        while True:
            print("WORKER_ALIVE", name, flush=True)
            time.sleep(15)
    restart: unless-stopped
```

**Vì sao file này được thiết kế như vậy?**

| Chi tiết | Lý do |
|---|---|
| Cùng image Python | Không cần build application image, tập trung vào Compose runtime |
| `api` dùng port loopback 18090 | Không vô tình public HTTP demo ra mọi interface |
| `worker` không có `ports` | Có thể scale mà không đụng host-port conflict |
| Không có `container_name` | Compose có thể tạo nhiều container cùng service |
| `restart: unless-stopped` | Minh họa restart policy **trên host hiện tại**, không phải multi-host failover |
| `mem_limit` | Tránh các service demo sử dụng memory không giới hạn theo cấu hình |
| Non-root, read-only, `cap_drop` | Giảm quyền trong lab; không có mount/secret |
| API `/ready` | Minh họa readiness đơn giản của HTTP process; **không có dependency nào** để kiểm tra |
| Logs `WORKER_ALIVE` | Nhìn thấy nhiều process/replica riêng biệt |

Giới hạn CPU/memory trong YAML **không phải bảo đảm đặt trước resource**, và Docker Desktop/Engine cần hỗ trợ cgroups tương ứng. Lab không đo throughput hay availability production.

### 11.4. Kiểm tra model trước khi start

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose config --quiet
docker compose config --services
```

Kỳ vọng có `api` và `worker`. Không chạy nếu Docker context đang trỏ tới daemon production hoặc máy dùng chung không được phép thử nghiệm.

### 11.5. Khởi động một API và ba workers

```bash
docker compose up -d --scale worker=3
docker compose ps -a
docker compose logs --no-color --tail=35 worker
```

Kỳ vọng:

- Có một container `api` và ba container `worker`.
- Các workers log những hostname container khác nhau.
- Chỉ một HTTP port host được publish bởi `api`.

Kiểm tra API từ host local/Docker Desktop:

```bash
curl -fsS http://127.0.0.1:18090/ready
curl -fsS http://127.0.0.1:18090/info
```

Kỳ vọng JSON tương đương:

```json
{"status":"ready"}
```

và:

```json
{"service":"api","container_host":"<container-hostname>","uptime_seconds":12}
```

`uptime_seconds` thay đổi theo thời điểm; `<container-hostname>` chỉ là placeholder minh họa, không phải tên chính xác. Trên Windows PowerShell, có thể dùng `Invoke-RestMethod -Uri http://127.0.0.1:18090/info`.

Nếu cổng 18090 đang bận, đổi **chỉ host port** trong `compose.yaml` sang cổng loopback rảnh, chạy `config --quiet` rồi `up` lại, và đổi URL `curl` tương ứng. Không đổi sang `0.0.0.0` chỉ để xử lý xung đột cổng.

### 11.6. Xác nhận ba replica vẫn cùng một Docker daemon

```bash
docker context show
docker info --format 'engine_name={{.Name}}'
docker compose ps -q worker
docker stats --no-stream
```

Danh sách `ps -q worker` chứa ba container IDs, nhưng **các lệnh này đang làm việc với đúng một Docker Engine qua context hiện tại**. Từ đó không thể kết luận workload đã được phân tán sang ba host khác nhau. Mỗi replica có IP/hostname container riêng, nhưng vẫn phụ thuộc host/daemon đó.

Để quan sát số container mà Compose quản lý:

```bash
docker compose ps -a
docker compose logs --no-color --tail=10 worker
```

Trong stack thật, việc đánh giá phân tán failure domains cần bằng chứng từ scheduler/node placement, **không** chỉ đếm container IDs.

### 11.7. Thử một gián đoạn có kiểm soát — chỉ dừng service API của lab

**Không dừng hoặc kill Docker daemon/host.** Ta chỉ dừng service `api` của project lab:

```bash
docker compose stop api
docker compose ps -a
curl -i http://127.0.0.1:18090/ready
```

Kỳ vọng `curl` không kết nối được HTTP API trong lúc dừng. Đây là **thất bại có chủ đích**: một API đơn đã dừng, dù ba workers vẫn có thể chạy và in `WORKER_ALIVE`.

**Lưu ý:** Container dừng bằng thao tác thủ công không nhất thiết được restart policy tự khởi động lại ngay; Docker có quy tắc riêng cho manual stop. Không coi `restart: unless-stopped` là “cứ bị stop là tự chạy lại”.

Khôi phục:

```bash
docker compose start api
docker compose ps -a
curl -fsS http://127.0.0.1:18090/ready
```

Chờ API mở listener/healthy rồi thử lại nếu request ngay sau `start` chưa thành công. Thí nghiệm này **không mô phỏng mất host**; nó chỉ chứng minh số worker tăng lên không tự tạo thêm API instances hay cơ chế load balancing cho API.

### 11.8. Dọn project lab

```bash
docker compose down
docker compose ps -a
```

Lab không khai báo named volumes hoặc bind mounts chứa dữ liệu. `down` thông thường xóa containers/network của project; image `python:3.12-alpine` có thể được giữ trong local image cache. Không cần dùng `docker system prune` hoặc xóa Docker volumes của dự án khác.

### 11.9. Điều lab chứng minh và chưa chứng minh

| Điều đã quan sát | Kết luận |
|---|---|
| `--scale worker=3` tạo ba replicas | Compose có khả năng scale service trong một daemon |
| Worker logs có ba container hostnames | Container/process khác nhau, **không có bằng chứng về nhiều host** |
| Một API publish cổng 18090 | Chưa có routing nhiều API replicas |
| `docker compose stop api` làm HTTP tạm unavailable | API là điểm phụ thuộc riêng; thêm workers không giải quyết |
| `docker compose start api` khôi phục HTTP | Có thể phục hồi thủ công service trên host còn hoạt động |
| Không thử host mất nguồn | Chưa đo RTO/RPO hoặc failover đa host |

Bước tiếp theo không phải “kill host để chứng minh”. Hãy xác định **yêu cầu thực tế**, rồi thiết kế một fault test **có kiểm soát trong staging/cluster thử nghiệm** nếu quyết định xem xét đa node.

## 12. Ma trận quyết định: ở lại Compose hay đánh giá nền tảng khác?

### 12.1. Dùng hard requirements trước khi chấm ưu tiên

Một số yêu cầu là **điều kiện bắt buộc**, không nên bị “bù điểm” bởi chi phí thấp:

| Câu hỏi hard gate | Nếu câu trả lời là **Có** | Hệ quả |
|---|---|---|
| Workload phải tiếp tục phục vụ khi mất hoàn toàn một host, không chờ khôi phục thủ công? | Compose một host không đáp ứng độc lập | Cần kiến trúc nhiều failure domains/failover; đánh giá orchestrator hoặc managed platform |
| Một host không thể đáp ứng capacity peak và không thể nâng host phù hợp? | Phải chia workload qua nhiều host | Cần scheduler/điều phối hoặc cơ chế phân bổ host khác |
| Rollout phải bảo đảm một mức replicas ready và traffic shift theo policy mà quy trình hiện tại không đáp ứng? | Cần deployment orchestration đã được kiểm chứng | Đánh giá platform + gateway/controller phù hợp |
| Tổ chức yêu cầu multi-team tenancy/RBAC/policies/central audit mà kiến trúc hiện tại không thể đáp ứng được? | Có khoảng trống governance | Đánh giá platform hoặc dịch vụ managed có controls được xác minh |
| Host đơn và local volume không thể đáp ứng RTO/RPO của dữ liệu? | Phải thay storage/HA/backup architecture | **Giải quyết data plane**, có thể độc lập với orchestrator |

**Điểm quan trọng:** Không phải mọi câu trả lời “Có” đều dẫn tới **Kubernetes**. “Cần nhiều host” là một vấn đề kiến trúc; các giải pháp có thể là managed containers, Swarm, Nomad, Kubernetes hoặc một thiết kế VM/HA khác. Phải so sản phẩm với yêu cầu cụ thể.

### 12.2. Bảng chấm mức độ đau trong vận hành

Với các yêu cầu không phải hard gate, dùng thang:

- **0 — Đáp ứng:** Compose và quy trình hiện tại đáp ứng được, có test/bằng chứng.
- **1 — Có bất tiện:** Vẫn đáp ứng được bằng automation đơn giản, rủi ro thấp.
- **2 — Có khoảng trống đáng kể:** Cần nhiều thao tác thủ công hoặc tự viết controller khó duy trì.
- **3 — Không đáp ứng:** Không đạt SLO/security/capacity hoặc workaround thiếu tin cậy.

| Tiêu chí | Bằng chứng cần thu | Điểm 0–3 |
|---|---|---|
| Tự phục hồi sau node/host failure | Thời gian phục hồi khi host chết, restore drill | __ |
| Triển khai không gián đoạn | Release logs, downtime, lỗi p95/p99 | __ |
| Quy mô và placement | CPU/RAM peak, backlog, capacity forecast | __ |
| Tự động scale | Chênh lệch tải theo giờ, time-to-scale | __ |
| Routing/discovery/traffic control | Số replica, gateway, canary requirements | __ |
| Bảo mật/governance | RBAC, secrets, audit và exception process | __ |
| Storage/data recovery | RTO/RPO, failover, backup/restore tests | __ |
| Operational toil | Số giờ on-call, thao tác thủ công, failure frequency | __ |

**Không cộng điểm để ra một “ngưỡng vendor” mặc định**. Điểm giúp thảo luận định tính và xác định điểm cần Proof of Concept. Một **hard gate** không được đáp ứng đủ lý do để mở đánh giá, kể cả khi các mục khác đều bằng 0. Ngược lại, tổng số container cao nhưng không có gap đáng kể **không phải** lý do kỹ thuật bắt buộc di chuyển.

### 12.3. Gắn chi phí chuyển đổi với giá trị kỳ vọng

Xem xét cả:

1. **Chi phí hiện tại:** mất thời gian xử lý sự cố, downtime, người trực, automation tự viết, capacity dự phòng.
2. **Chi phí di chuyển:** sửa code, CI/CD, networking, secrets, storage, test, training và rollback.
3. **Chi phí duy trì nền tảng mới:** cluster/control plane, nâng cấp, bảo mật, monitoring, sự cố scheduler/network/volumes.
4. **Rủi ro chuyển đổi:** thay đổi topology, khác biệt runtime, dữ liệu, routing, SLO tạm thời.
5. **Giá trị nhận được:** đáp ứng hard requirements, giảm lỗi con người, tăng tốc release, tận dụng nhiều host.

Một managed platform có thể giảm toil vận hành cluster nhưng có phí dịch vụ, giới hạn sản phẩm và lock-in. Một nền tảng tự quản trị có thể linh hoạt nhưng đòi hỏi SRE/platform engineering; cần đánh giá **năng lực thực tế của đội ngũ**, không chỉ license price.

## 13. Ba tình huống quyết định minh họa

### 13.1. Công cụ nội bộ nhỏ: tiếp tục Compose

**Giả định:** Một dashboard nội bộ vài chục người dùng, API + PostgreSQL, được phép bảo trì 30 phút; hệ thống có backup ban đêm, host dự phòng có thể dựng lại trong khoảng thời gian đã được thỏa thuận. Mức mất dữ liệu cho phép đã được owner phê duyệt.

**Khuyến nghị có điều kiện:** Giữ Compose host đơn và đầu tư vào backup verification, alert, image digest, host patching, runbook restore. Không chuyển chỉ vì “production không nên dùng Compose”.

**Phải xác minh:** Khi VM bị mất, restore **thực tế** có đạt RTO/RPO không? Backup chỉ “đã chạy cron” mà chưa thử restore là bằng chứng chưa đủ.

### 13.2. Worker batch tăng nhanh: bắt đầu bằng capacity/concurrency

**Giả định:** Worker consume queue, có thể chạy song song; một host còn CPU/RAM nhưng backlog tăng theo giờ; các job có idempotency và retry. DB/broker là dịch vụ có quản lý riêng.

**Hành động hợp lý ban đầu:** Đo CPU/RAM/IO, scale một số replicas trong Compose, giới hạn concurrency và kiểm tra queue age/processing time. Nếu tăng trưởng dự kiến vượt một host hoặc cần tự scale theo backlog, đánh giá scheduler/managed workers.

**Không nên làm:** Chỉ tăng `--scale` thật cao trên một host mà không đo memory/OOM và throughput của DB/broker. Cũng không nên chuyển nguyên database local sang cluster mà chưa có nhu cầu.

### 13.3. API hướng khách hàng cần chịu mất host: đánh giá multi-node

**Giả định:** API có SLO cao và yêu cầu vẫn phục vụ khi một host bị hỏng; không thể chờ dựng lại máy. Dữ liệu nằm trên DB đã có HA, stateless sessions, có load balancer/TLS.

**Hành động:** Đánh giá nền tảng có multi-node placement và readiness-aware traffic, thử failure domains, rolling update, autoscale, observability và rollback. Managed orchestration hoặc cluster được vận hành tốt có thể phù hợp hơn Compose một host.

**Điều kiện chấp nhận:** Trong một bài kiểm thử node-loss **được cấp phép ở staging**, request success rate, recovery time và dữ liệu phải đạt mục tiêu. “Tạo cluster ba node” mà chưa test **không phải** bằng chứng đã có HA.

## 14. Chọn nền tảng thay thế theo nhu cầu, không theo xu hướng

Các lựa chọn dưới đây **không tương đương về cấu hình, API, quyền hay mô hình vận hành**. Cần kiểm tra khả năng hiện hành, chi phí và vùng/khu vực hỗ trợ của sản phẩm thực tế trước khi chọn.

| Hướng triển khai | Khi có thể phù hợp | Điểm phải đánh giá kỹ |
|---|---|---|
| **Compose + host automation** (systemd, IaC, CI, backup) | Một host, downtime có thể chấp nhận, ít team | Recovery khi host chết, manual rollout, shared data, bảo mật daemon |
| **Nhiều host do automation bên ngoài điều khiển Compose** | Số host nhỏ, mục tiêu được thiết kế riêng, chưa cần control plane đầy đủ | Tự phải giải scheduling, service discovery, health/failover, drift, operational toil |
| **Docker Swarm mode** | Muốn mô hình services/nodes của Docker với mức phức tạp phù hợp | Các tính năng/giới hạn, networking, rolling update, storage và lifecycle riêng; `docker stack deploy` không đồng nhất với mọi tính năng Compose |
| **Kubernetes / managed Kubernetes** | Workload/fleet lớn, cần scheduling, controllers, policy, ecosystem và deployment controls | Cluster operations, ingress, CNI, storage/CSI, RBAC, observability, developer experience, chi phí |
| **Nomad hoặc orchestrator tương đương** | Muốn scheduling đa node và có đội ngũ phù hợp với mô hình đó | Network/identity/secrets/service discovery, integration và vận hành |
| **Managed container services** (ví dụ nền tảng chạy task/service) | Cần runtime/scheduler được nhà cung cấp quản lý, muốn giảm tự vận hành node | Cloud IAM, routing, resource pricing, networking/storage, portability |
| **Serverless container application platforms** | HTTP/event workloads stateless, traffic biến thiên, giảm nhiệm vụ quản lý host | Cold starts, execution limits, request timeouts, background tasks, stateful connections, cost |

**Cần phân biệt:**

- “Docker Swarm” là **orchestration mode** khác việc chạy `docker compose up` trên một Docker Engine.
- Kubernetes không đọc mọi trường Compose YAML theo cách Docker Compose hiểu; chuyển đổi đòi hỏi mapping Services, Deployments/Jobs, ConfigMaps/Secrets, storage, probes và network policy riêng.
- Managed container services có thể không sử dụng Docker Compose làm API triển khai trực tiếp; cần chuyển model sang định dạng nền tảng.
- Nhiều host chưa đồng nghĩa nhiều **failure domains** nếu chúng cùng một máy chủ vật lý, switch, storage hoặc availability zone.
- Không nên tự host cluster đa node chỉ vì muốn tránh viết `docker compose up`; hãy chứng minh khoảng trống cần giải và tổng chi phí sở hữu.

## 15. Những gì cần chuẩn bị **trước** khi di chuyển

### 15.1. Artifact: build một lần, deploy đúng image đã kiểm chứng

Không nên lấy cùng source code đi **build lại khác nhau** trên Compose host và cluster. Một pipeline tốt:

```text
Commit / dependency locks
          |
          v
Build image một lần
          |
          v
Unit/integration/security checks
          |
          v
Registry + digest đã xác minh
          |
     +----+-------------------+
     |                        |
     v                        v
Compose staging        Platform staging
     |                        |
     +-- So hành vi/metrics --+
                 |
                 v
           Promote đúng digest
```

Một image tag mutable như `:latest` không chứng minh hai nơi chạy đúng artifact đã test. Với multi-platform index digest, các host khác kiến trúc có thể chạy platform-specific image IDs khác nhau; kiểm tra manifest/index digest và architecture theo đúng tầng.

### 15.2. Application readiness và shutdown

Trước khi di chuyển:

- Liveness phải phản ánh process còn sống, không viết phụ thuộc mạng quá nặng khiến restart vô cớ.
- Readiness phản ánh khả năng nhận traffic/job phù hợp, nhưng không có side effect nghiêm trọng.
- App phải chịu được DNS/IP thay đổi, TCP disconnect, DB/broker restart.
- `SIGTERM` và graceful shutdown xử lý request đang chạy trong thời gian cho phép.
- Không lưu session/cache/data quan trọng duy nhất trong writable layer container.
- Background workers xử lý ack/retry/idempotency và không tạo duplicate side effects.
- Có memory/CPU request/limit dựa trên đo đạc thực tế, không copy tùy tiện.

Nếu ứng dụng chưa sẵn sàng chạy nhiều replica, di chuyển sang orchestrator có thể làm lộ lỗi **concurrency và state sharing** thay vì tự khắc phục chúng.

### 15.3. Mạng và secrets

Compose DNS `db`, `cache` có ý nghĩa trong Compose network. Trên nền tảng mới có service discovery/namespace, DNS naming và firewall khác. Phải review lại:

1. Hostnames/ports nội bộ và ingress/public endpoints.
2. TLS, certificates, mTLS và network egress.
3. Secrets và identity với least privilege; không commit password vào Git.
4. RBAC và quyền deployment agents/CI.
5. Truy cập database/broker, connection limits và network policies.
6. Bind mounts: paths trên Docker host **không tự xuất hiện trên node khác**; cần image/config/secret/volume solution.

Compose local `secrets` thường cấp file; nó không tự là secret manager mã hóa/rotation tập trung. Việc chuyển nền tảng phải kiểm tra API và permission thực tế của secret backend mới.

### 15.4. Stateful migration và schema compatibility

Lập inventory về mọi named volume, external volume, bind mount, database, broker và object storage:

| Hạng mục | Câu hỏi |
|---|---|
| Dữ liệu gốc | Nơi nào là source of truth? |
| Dung lượng/thời gian copy | Cutover mất bao lâu, cần incremental sync không? |
| Consistency | Backup có bảo đảm nhất quán giao dịch không? |
| RPO | Có thể mất bao nhiêu dữ liệu khi chuyển/failback? |
| RTO | Làm sao restore nếu cluster target lỗi? |
| Schema migration | Phiên bản cũ/mới có thể chạy đồng thời không? |
| Ownership | UID/GID, ACL, SELinux/volume permissions có đổi? |
| Rollback | Có đường trở lại mà không làm mất những ghi mới không? |

**Đừng di chuyển DB bằng cách copy nóng một directory data đang được ghi mà không theo quy trình backup/replication được DB hỗ trợ.** Không giả định đổi `volumes:` trong YAML đồng nghĩa dữ liệu đã chuyển thành công.

## 16. Kế hoạch di chuyển từng bước và điều kiện chấp nhận

### 16.1. Pha A — Thu bằng chứng và khóa mục tiêu

Lập decision record:

```text
Service/system:       <định danh>
Business owner:        <chủ sở hữu>
Current topology:      Compose / Docker Engine / host / zones
SLO / RTO / RPO:      <mục tiêu đã phê duyệt>
Actual recovery:      <số liệu từ restore drill>
Peak CPU/RAM/I/O:     <metrics>
Current data stores:  <DB/volume/broker>
Gap/hard requirement: <điều chưa đáp ứng>
Candidate platforms:  <các lựa chọn>
Success criteria:     <metrics/threshold cụ thể>
Rollback owner:       <người và runbook>
```

Đây là **mẫu điền**, không phải bản cấu hình deploy. Số liệu phải được lấy từ monitoring, incident history, backup/restore và thử nghiệm, không điền theo kỳ vọng chủ quan.

### 16.2. Pha B — Proof of Concept trước, không đưa dữ liệu production vào ngay

Chọn một API/worker stateless có đủ đại diện:

1. Pull cùng image digest từ registry đã duyệt.
2. Cấu hình env/secrets/TLS/network/service discovery ở nền tảng đích.
3. Gọi health/readiness và smoke tests bằng client thật.
4. Scale replicas trên nhiều node/failure domains được cấu hình.
5. Thực hiện **node failure test đã được phê duyệt ở môi trường thử nghiệm**, đo recovery/SLO.
6. Thử rolling update, rollback, capacity exhaustion và quota behavior.
7. Thu logs/metrics/cost vận hành, so với Compose baseline.

Nếu PoC không đạt tiêu chí, dừng/mở lại kiến trúc; không tuyên bố di chuyển thành công chỉ vì `kubectl get pods` hoặc dashboard hiển thị màu xanh.

### 16.3. Pha C — Staging song song và chọn cutover

- Dùng staging với data **giả/anonymized** theo chính sách.
- Chuyển routing có kiểm soát qua reverse proxy/LB/DNS/gateway, không mở cổng public database.
- Kiểm tra request path, latency p95/p99, error rate, retry và network timeouts.
- Đối chiếu app config/secret behavior giữa Compose và nền tảng mới.
- Thử failback/rollback với những trạng thái đã phát sinh trong thời gian chạy song song.
- Đặt giới hạn traffic/concurrency, biết khi nào phải dừng canary.

Tùy loại hệ thống, chạy hai hệ song song có thể tạo **double writes, duplicate consumers hoặc tranh chấp queue**. Không mirror traffic có side effects chỉ để benchmark; phải hiểu idempotency và cách cô lập workload.

### 16.4. Pha D — Production migration và rollback

Chỉ thực hiện sau khi:

1. Có người chịu trách nhiệm quyết định Go/No-Go và quyền rollback.
2. Image digest/config/secret nguồn đã được review.
3. Dữ liệu đã có kế hoạch consistency/backup/cutover.
4. Monitoring, alerts và người trực đã sẵn sàng.
5. Tốc độ mở traffic tăng có hạn mức và ngưỡng dừng.
6. Đường rollback không phụ thuộc vào việc **xóa dữ liệu/volumes**.
7. Bằng chứng hệ mới đạt SLO/RTO/RPO quan trọng đã có từ thử nghiệm.

Trong khi rollout, giữ khả năng quay về Compose nếu kiến trúc và dữ liệu vẫn tương thích; một số migrations database là **không thể rollback tức thời**, vì vậy cần thiết kế expand/contract và phương án fail-forward.

### 16.5. Pha E — Vận hành sau chuyển đổi

Chỉ tắt host Compose cũ khi traffic và background jobs không còn phụ thuộc nó, backups/restore đã được xác nhận, secrets cũ được revoke theo quy trình và logs/artifacts được lưu đúng retention. Không chạy `docker compose down --volumes` trên production như bước cuối “dọn sạch”.

Đánh giá **người trực, chi phí, mức độ phức tạp, sự cố mới và thời gian deploy** sau vài chu kỳ vận hành để xác minh giá trị thực của quyết định.

## 17. Vẫn dùng Compose trên một host: checklist làm tốt phần có thể kiểm soát

Nếu chưa có hard requirement thúc đẩy chuyển đổi, hãy củng cố vận hành host đơn:

| Nhóm | Việc nên làm |
|---|---|
| **Host** | Patch Docker Engine/OS, giới hạn quyền Docker, firewall, SSH, giám sát disk/CPU/RAM |
| **Image** | Build một lần, test, quét, ký/xác minh provenance và deploy theo digest khi phù hợp |
| **Secrets** | Cấp runtime, không commit password vào YAML/`.env` public, có rotation |
| **Networking** | Chỉ publish cổng cần thiết, bind loopback cho admin/dev, gateway/TLS cho public endpoints |
| **Resources** | CPU/memory/PIDs limits, theo dõi OOM/IO, giữ capacity headroom |
| **Dependencies** | Healthchecks, `depends_on` cho startup, retry/reconnect ở client |
| **State** | Named volumes/managed data, backup/restore định kỳ, không xóa volume tùy tiện |
| **Lifecycle** | Graceful shutdown, restart policy đúng mục đích, thử `stop`/`up`/`down` an toàn |
| **Observability** | Logs/metrics ngoài host, alert theo SLO, runbook rõ người trực |
| **Recovery** | Image + config/IaC, provision host mới, restore drills, RTO/RPO được đo |
| **Release** | CI tests, approval, smoke test, rollback image và migration compatibility |

**Một host được vận hành tốt** có thể phù hợp hơn một cluster nhiều node không ai đủ năng lực vận hành. Mục tiêu không phải tối đa hóa công nghệ mà là đạt độ tin cậy, bảo mật và chi phí được yêu cầu.

## 18. Các sai lầm thường dẫn tới quyết định chuyển đổi kém

### 18.1. “Hơn N container là phải chuyển sang Kubernetes”

**Không có ngưỡng chung.** Số container chỉ là một tín hiệu quy mô; SLO, host failure domain, data, routing, team và chi phí vận hành mới quyết định.

### 18.2. “`docker compose up --scale worker=3` nghĩa là có ba host”

**Sai.** Ba replica được tạo trên Docker Engine được chọn. Không có multi-host scheduler tự động chỉ vì scale.

### 18.3. “`restart: always` bảo đảm dịch vụ khi máy chết”

**Sai.** Docker restart policy cần daemon/host hoạt động. Host hỏng cần restore hoặc failover sang nơi khác.

### 18.4. “Thêm ba node Kubernetes là DB local tự có HA”

**Sai.** Storage, replication, consistency và failover dữ liệu phải được thiết kế riêng. Scheduler không sao chép local PostgreSQL data directory một cách thần kỳ.

### 18.5. “Docker Compose không thể dùng production”

**Sai nếu nói tuyệt đối.** Compose có thể là lựa chọn hợp lý cho workload host đơn với yêu cầu phù hợp và vận hành chặt. Nó **không phải** nền tảng điều phối đa node tích hợp.

### 18.6. “Chuyển platform là có sẵn zero-downtime”

**Không tự động.** Readiness, capacity, traffic shift, graceful termination, DB schema compatibility và deployment strategy mới quyết định hành vi thực.

### 18.7. “Có load balancer thì mọi lỗi đều tự phục hồi”

**Sai.** Nếu mọi backend nằm trên cùng host hoặc DB độc nhất chết, LB không thể thay tài nguyên đã mất. Failure domains và stateful dependencies quyết định.

### 18.8. “Một Kubernetes cluster một node đã giải quyết single point of failure”

**Sai.** Control plane/platform API có thể phức tạp hơn trong khi failure domain vật lý vẫn là một node.

### 18.9. “Copy file Compose sang Kubernetes là xong”

**Sai.** Networking, storage, probes, Deployments/Jobs, secret injection, policies, resource requests/limits và lệnh vận hành có semantics khác. Cần review và test.

### 18.10. “Cứ chuyển tất cả stateful services sang cluster cùng một ngày”

**Rủi ro cao.** DB/broker/uploads có state, migration/replication/restore/ack semantics riêng. Ưu tiên tách stateless trước khi phù hợp và phải có plan data.

### 18.11. “Chuyển sang managed platform sẽ luôn rẻ hơn”

**Không chắc.** Phí request/CPU/memory/network/egress/storage, vận hành, lock-in và giới hạn dịch vụ thay đổi theo workload. Cần mô phỏng chi phí dựa trên usage thực và error budget.

### 18.12. “Không có SLO/RTO/RPO vẫn có thể chọn đúng nền tảng bằng cảm giác”

**Không đáng tin.** Không có tiêu chí đo được thì khó kết luận Compose đang thiếu gì hoặc nền tảng mới giải quyết được bao nhiêu. Hãy thu thập dữ liệu và xác nhận nhu cầu trước.

## 19. Bảng chẩn đoán tín hiệu: nên sửa Compose hay đánh giá điều phối?

| Triệu chứng | Chưa nên kết luận ngay | Hành động hợp lý |
|---|---|---|
| Container app restart nhiều lần | “Cần cluster” | Kiểm tra OOM, exit code, logs, health, memory leak, config |
| API chậm khi queue dài | “Cần autoscaler” | Profile DB/broker, memory, backlog, worker concurrency và capacity |
| Host port xung đột khi scale API | “Compose vô dụng” | Thiết kế reverse proxy/ingress, phân biệt host port và internal service ports |
| Deploy gián đoạn vài giây | “Phải di chuyển ngay” | Đo SLO, xem blue/green proxy đơn host có đáp ứng không |
| Host lỗi làm mất tất cả API | “Chỉ tăng replicas” | Xác định RTO, bố trí replicas qua failure domains và failover |
| Database mất dữ liệu sau lỗi host | “Scheduler sẽ giải quyết” | Sửa backup/replication/storage consistency và RPO |
| Cần thêm nhiều host vì đầy RAM | “Tăng `mem_limit`” | Capacity planning, placement/multi-node, resource governance |
| Hai team dùng chung Docker socket | “Tách Compose networks là đủ” | Quyền Docker/runner isolation, RBAC và policy |
| Mỗi rollout phải chỉnh nhiều host bằng SSH | “Thêm Bash script nữa” | Đo toil và đánh giá desired-state deployment controller |
| Cluster pilot có nhiều lỗi hơn hệ cũ | “Càng phức tạp càng hiện đại” | Review operational readiness, managed option hoặc hoãn chuyển |
| QA/dev stack tạo/xóa thường xuyên | “Cần platform đa node” | Compose profiles/project isolation/CI cleanup có thể đủ |
| Cần giữ phục vụ khi mất một availability zone | “Ba node cùng zone là đủ” | Thiết kế multi-zone, data plane HA, DNS/LB và thử zone-loss |

## 20. Checklist quyết định và tự kiểm tra

- [ ] Tôi đã ghi lại SLO, RTO, RPO và business impact của dịch vụ.
- [ ] Tôi phân biệt **process failure, container failure, host failure, zone failure** và mất data store.
- [ ] Tôi hiểu restart policy của Docker **không** tự reschedule workload sang host khác.
- [ ] Tôi biết `--scale` trên Compose host đơn không tạo nhiều failure domains.
- [ ] Tôi đã đo CPU/RAM/IO/peak, queue backlog, network và forecast capacity.
- [ ] Tôi đã thử backup/restore và biết thời gian/độ mất dữ liệu thực, không chỉ có kế hoạch trên giấy.
- [ ] Tôi biết yêu cầu uptime khi host chết có thể là **hard gate** cần kiến trúc khác.
- [ ] Tôi phân biệt rollout availability với host-level HA.
- [ ] Tôi xem xét proxy, routing, readiness, TLS và cổng host trước khi scale API.
- [ ] Tôi đánh giá data persistence, DB/broker HA, migration và RPO riêng với scheduler.
- [ ] Tôi không mặc định Kubernetes/Swarm/managed services tự làm mọi thứ an toàn.
- [ ] Tôi đã đánh giá RBAC, secrets, network policy, multi-team tenancy và audit theo nhu cầu thật.
- [ ] Tôi biết operational overhead và chi phí của cả lựa chọn hiện tại lẫn nền tảng mới.
- [ ] Tôi có decision record dựa trên bằng chứng, owner và tiêu chí Go/No-Go.
- [ ] Tôi giữ **image digest đã kiểm chứng**, tránh build lại tùy tiện khi chuyển.
- [ ] Tôi đã chuẩn bị readiness/liveness, graceful shutdown, resource limits và retry/idempotency.
- [ ] Tôi không bind source path của Docker host đơn để giả vờ đó là storage đa node.
- [ ] Tôi có kế hoạch secrets/config/TLS/network cho nền tảng đích.
- [ ] Tôi đã thử PoC với **nhiều failure domains thực**, không chỉ nhiều container IDs.
- [ ] Tôi chỉ thực hiện node failure test trong môi trường đã được phê duyệt.
- [ ] Tôi có rollout từng bước, metrics, traffic safeguards và rollback/fail-forward plan.
- [ ] Tôi không xóa named volumes để rollback hoặc cutover production.
- [ ] Nếu giữ Compose, tôi có host hardening, backups, alerts và runbook đủ để đạt mục tiêu.

**Câu hỏi tự kiểm tra**

1. Khi một Docker daemon chết, `restart: unless-stopped` có tự start container trên host khác không?
2. `docker compose up --scale worker=3` làm thay đổi điều gì và **không** thay đổi điều gì?
3. Một Kubernetes cluster một node đã giải quyết yêu cầu chịu mất host chưa? Vì sao?
4. SLO, RTO và RPO khác nhau như thế nào và liên hệ với quyết định chuyển platform ra sao?
5. Vì sao số container không phải một ngưỡng duy nhất để quyết định orchestration?
6. Khi API có host port cố định, cần thiết kế gì trước khi scale nhiều replica?
7. Chỉ có healthcheck và `depends_on` có đảm bảo backend tự reconnect khi DB mất không?
8. Vì sao load balancer không cứu được tất cả replicas nếu chúng cùng ở một host?
9. Scheduler có tự chuyển dữ liệu PostgreSQL trong local named volume sang node mới không?
10. Một API stateless và một PostgreSQL stateful có thể có chiến lược di chuyển khác nhau không?
11. Khi nào managed container services có thể hợp lý hơn việc tự vận hành cluster?
12. Vì sao kết quả `docker compose ps` hiện `running` không đủ chứng minh SLO đạt?
13. “Staging chạy một image, production build lại” tạo ra rủi ro gì khi di chuyển?
14. Vì sao rollout zero-downtime phụ thuộc cả ứng dụng, network, readiness và database schema?
15. Một hard gate về host failure nên được xử lý thế nào nếu phần lớn điểm của Compose vẫn tốt?
16. Những bằng chứng nào cần thu trước khi lập PoC với nền tảng đích?
17. Vì sao không nên bật test mất nguồn hoặc kill Docker daemon trên host production?
18. Điều gì có thể khiến cluster ba node vẫn là một failure domain duy nhất?
19. Nếu PoC platform mới không đạt RTO/SLO, nhóm nên quyết định gì?
20. Vì sao một Compose host đơn vận hành tốt vẫn có thể là phương án phù hợp cho một số hệ thống production?

## 21. Tài liệu tham khảo chính thức

- [Docker Compose — Overview](https://docs.docker.com/compose/)
- [Docker Compose — Use Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Compose CLI — up và scale](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose Specification — depends_on, healthcheck và restart](https://docs.docker.com/reference/compose-file/services/)
- [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Engine — Storage volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Swarm mode overview](https://docs.docker.com/engine/swarm/)
- [Docker Engine — Docker stack deploy](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Kubernetes — Workloads](https://kubernetes.io/docs/concepts/workloads/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Services and networking](https://kubernetes.io/docs/concepts/services-networking/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Pod disruption budgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [HashiCorp Nomad — Documentation](https://developer.hashicorp.com/nomad/docs)
- [AWS ECS — Documentation](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html)
- [Google Cloud Run — Documentation](https://cloud.google.com/run/docs)

**Ghi nhớ:** **Chỉ chuyển khỏi Compose khi có một yêu cầu quan trọng hoặc khoảng trống vận hành mà kiến trúc hiện tại không đáp ứng hợp lý**, chứ không phải vì số lượng container hay trào lưu công nghệ. Compose có thể scale và restart container **trong một Docker Engine**, nhưng không tự reschedule chúng khi **cả host** chết. Hãy dùng SLO, RTO/RPO, capacity, rollout requirements, security/governance và chi phí vận hành làm tiêu chí; đánh giá cả data plane và failure domains. Nếu cần chuyển, bắt đầu bằng PoC và image digest đã kiểm chứng, kiểm thử host failure/rollback trên môi trường được phê duyệt, di chuyển theo từng tầng và giữ một kế hoạch phục hồi dữ liệu rõ ràng.
