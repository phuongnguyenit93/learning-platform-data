# Giới hạn của Compose trên một máy đối với tính sẵn sàng và điều phối nhiều máy

Bạn có một ứng dụng web chạy bằng Docker Compose trên một máy chủ. Khi một container bị lỗi, cấu hình `restart: unless-stopped` có thể giúp Docker Engine khởi động lại tiến trình đó. Để tăng khả năng chịu lỗi, bạn chạy `docker compose up -d --scale api=3` và thấy ba container API đều hoạt động. Tuy nhiên, khi ổ đĩa của máy chủ hỏng, máy mất điện hoặc kết nối mạng của host bị cắt, **cả ba replica cùng mất khả năng phục vụ**. Việc tăng số lượng container **trên cùng máy** không tự biến hệ thống thành cụm có tính sẵn sàng cao.

Một nhầm lẫn khác: bạn chạy Docker CLI trên laptop, trỏ đến server A rồi triển khai Compose; sau đó trỏ đến server B và triển khai cùng file. Hai server đều có container, nhưng chúng **không tự tạo thành một cluster**, không chia sẻ DNS service, không tự đồng bộ named volume và không có bộ điều phối chuyển workload từ A sang B khi một máy mất kết nối.

Bài học thuộc chương **Vận hành Compose** của module Docker. Nó giải thích chính xác những gì Docker Compose có thể làm tốt trên một Docker Engine, những gì Compose không tự cung cấp về **high availability (HA)** và **multi-host orchestration**, cũng như những thành phần bổ sung cần có trước khi tuyên bố một dịch vụ đáp ứng mục tiêu sẵn sàng ở môi trường production.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định phạm vi quản lý của một Compose project và phân biệt **Docker CLI**, **Docker Engine**, **host**, **container**, **service** và **cluster**.
2. Giải thích vì sao nhiều replica trên cùng host không loại bỏ **single point of failure** ở cấp host, storage hoặc network.
3. Phân biệt `restart` policy, `healthcheck`, `depends_on`, `up --wait`, `--scale` và một cơ chế điều phối multi-host thực sự.
4. Đánh giá yêu cầu load balancing, service discovery, placement, rescheduling, rolling update và failover khi triển khai trên nhiều máy.
5. Hiểu giới hạn của bridge network, named/local volume, bind mount và port publishing ở phạm vi một Docker daemon.
6. So sánh Compose single-host với Docker Swarm, Kubernetes hoặc nền tảng managed container về tính sẵn sàng và phân bố workload.
7. Thực hành scale hai replica trên một host, quan sát DNS, container ID và tác động khi một replica bị dừng **mà không làm gián đoạn Docker daemon**.
8. Thiết kế checklist HA theo loại lỗi, availability target, RTO/RPO, dữ liệu bền vững, health/readiness và quy trình khôi phục.

## 1. Phạm vi cơ bản: Compose mô tả ứng dụng, không mặc định là cluster scheduler

Docker Compose đọc một hoặc nhiều file cấu hình, tạo **project model** gồm services, networks, volumes, configs và tài nguyên liên quan rồi điều khiển một **Docker Engine endpoint** theo context đang chọn.

```mermaid
flowchart TD
    C["Docker CLI + Docker Compose"] --> E["Một Docker Engine endpoint được chọn"]
    E --> S1["Container API 1"]
    E --> S2["Container API 2"]
    E --> DB["Container database"]
    E --> N["Docker networks của daemon"]
    E --> V["Volumes / storage của daemon"]
```

Với triển khai thông thường bằng `docker compose up`:

- Compose **không tự tổ chức nhiều Docker Engines thành cluster**.
- Compose không có bộ lập lịch mặc định để chọn host A/B/C khi tạo từng replica.
- Compose không tự chuyển một container đang ở host A sang host B khi A hỏng.
- Một user-defined **bridge network** thường giới hạn trong Docker Engine host của nó.
- Named volume dùng local driver thường lưu dữ liệu theo host/backend tương ứng, không tự đồng bộ giữa nhiều máy.
- `docker compose up -d` không mặc nhiên cấu hình một load balancer có health-aware failover.

**Điểm quan trọng:** Compose có thể điều khiển **Docker Engine ở xa** thông qua Docker context/SSH hoặc cấu hình CLI phù hợp. Điều đó không đổi phạm vi thành một cluster: lệnh vẫn nhắm vào endpoint/daemon đã chọn, chứ không lập lịch containers qua một tập host.

### Kiểm tra endpoint thật trước khi thao tác

```bash
docker context show
docker context ls
docker info --format 'daemon={{.Name}} operating_system={{.OperatingSystem}}'
docker compose ls
docker compose ps --all
```

Các lệnh này giúp tránh thao tác nhầm vào một daemon hoặc project khác. Với remote context, đường dẫn bind mount, cổng publish và dung lượng đĩa liên quan đến **máy chạy daemon**, không nhất thiết là máy đang gõ Docker CLI.

### Một từ “host” có thể chỉ nhiều môi trường

Trong Docker Desktop, daemon thường chạy trong môi trường Linux backend/VM; từ góc nhìn Compose, containers vẫn được tạo trên endpoint ấy. Trong CI, một runner có thể điều khiển daemon khác. Trong Docker Engine Linux native, CLI và daemon thường cùng host, nhưng điều đó chỉ là cách bố trí phổ biến, không phải điều kiện bắt buộc.

Trước khi thiết kế HA, hãy vẽ rõ **failure domain**: process, container, daemon, máy ảo/máy vật lý, ổ đĩa, switch, zone và endpoint mà người dùng thực sự truy cập.

## 2. Khái niệm: availability, resilience và failover không phải cùng một điều

**Availability (tính sẵn sàng)** hỏi: tại một thời điểm hoặc trong một khoảng đo, dịch vụ có đáp ứng yêu cầu được định nghĩa hay không? Thường được đo bằng tỉ lệ request thành công, thời gian uptime hoặc SLO cụ thể.

**Resilience (khả năng chống chịu/phục hồi)** hỏi: khi thành phần lỗi, hệ thống còn phục vụ được bao nhiêu, tự phục hồi thế nào và mất bao lâu?

**Failover (chuyển sang thành phần thay thế)** là cơ chế chuyển lưu lượng hoặc vai trò sang instance/node còn hoạt động khi một thành phần gặp sự cố.

Ví dụ:

- Docker restart một container sau khi process exit là **phục hồi tại cùng host**.
- Reverse proxy bỏ một backend unhealthy và chuyển request sang replica khỏe là **failover ở lớp traffic**.
- Scheduler chạy replica mới trên host B khi host A không còn hoạt động là **rescheduling nhiều host**.
- Database replica nhận quyền ghi sau lỗi primary là **data-plane failover**, đòi cơ chế nhất quán và chống split-brain; không được suy ra từ `docker compose up`.

Một hệ thống có thể có một trong các cơ chế trên mà thiếu các cơ chế còn lại.

### Những chỉ số cần chốt trước khi thiết kế

| Khái niệm | Câu hỏi cần trả lời | Ví dụ dùng trong thiết kế |
| --- | --- | --- |
| **SLO** | “Thành công” nghĩa là HTTP 2xx/3xx, latency hay hoàn tất giao dịch? | 99,9% request hợp lệ phục vụ trong ngưỡng thời gian |
| **RTO** | Sau sự cố tối đa bao lâu phải phục hồi dịch vụ? | Đặt mục tiêu theo nhu cầu nghiệp vụ, không đoán từ số replica |
| **RPO** | Có thể mất tối đa bao nhiêu dữ liệu đã ghi trước sự cố? | Cần xét replication/backup, không chỉ restart container |
| **Failure domain** | Mất container, host, rack hay zone thì điều gì xảy ra? | Hai replica cùng host vẫn chung rủi ro mất host |
| **Capacity headroom** | Một node mất thì node còn lại đủ CPU/RAM/I/O không? | Không đủ tài nguyên có thể khiến failover cũng lỗi |
| **Recovery owner** | Ai phát hiện, điều phối và xác nhận đã phục hồi? | Docker restart policy, external scheduler, on-call hoặc runbook |

Không đặt mục tiêu “HA” bằng số container mà không nói rõ loại lỗi cần chịu được và thời gian phục hồi mong muốn.

## 3. Một, hai hay ba container trên một máy vẫn chung điểm lỗi

Giả sử tất cả service containers nằm trên cùng một Docker Engine:

```mermaid
flowchart TB
    U["Người dùng"] --> H["Host A / Docker Engine"]
    H --> A1["API replica 1"]
    H --> A2["API replica 2"]
    H --> A3["API replica 3"]
    H --> L["Local volume / host filesystem"]
    P["Mất nguồn / ổ đĩa / NIC / daemon"] -. "Ảnh hưởng chung" .-> H
```

Ba replica có thể giúp trong một số tình huống:

- Một process chết nhưng các replica khác vẫn chạy.
- Một replica đang restart hoặc warm-up, những replica khác có thể tiếp tục xử lý.
- Phân bổ tải CPU/connection khi tài nguyên host đủ và có cơ chế phân phối request phù hợp.
- Thử nhiều phiên bản hoặc triển khai có kiểm soát **trên cùng host**, nếu có cách route traffic đúng.

Nhưng cả ba cùng phụ thuộc:

- Nguồn điện/host hoặc VM.
- Docker daemon, kernel và cgroup/network stack của host.
- Host NIC, bridge/firewall hoặc đường mạng ra người dùng.
- Cùng filesystem/đĩa hoặc storage backend nếu được bố trí như vậy.
- Bản thân host có đủ CPU/RAM/IO để chạy mọi replica.

### Bảng lỗi và giới hạn phục hồi

| Loại lỗi | Nhiều replica cùng host có thể giúp? | Điểm còn thiếu |
| --- | --- | --- |
| Process API replica 1 bị crash | **Có thể**, nếu traffic còn route tới replica khỏe | Health-aware load balancing và restart policy |
| Một container bị stop ngoài ý muốn | **Có thể**, nếu có replica khác và traffic routing thích hợp | Cần phát hiện và phục hồi replica bị mất |
| API bị lỗi cấu hình chung ở mọi replica | Thường **không** | Cần release validation/rollback và tránh lỗi đồng loạt |
| Docker daemon bị gián đoạn | Không bảo đảm | Không có scheduler chuyển containers sang host khác |
| Host mất nguồn | **Không** | Tất cả replica trên host đó đều mất |
| Ổ đĩa lưu local volume hỏng | **Không** đối với dữ liệu trên ổ đó | Backup/replication/storage fault tolerance |
| Host network interface hoặc switch lỗi | **Không** cho client không còn đường đến host | Đa host, routing/load balancer/failover |
| Cả zone/datacenter lỗi | **Không** | Phân bố qua các failure domains tương ứng |
| Dependency chung (database) lỗi | Có thể **không** | Phải có HA của dependency và degrade policy |

**Kết luận:** số replica không có ý nghĩa HA cấp host nếu scheduler, network ingress, state và các replica vẫn cùng một điểm lỗi.

## 4. Compose làm được những gì để cải thiện vận hành một host?

Compose vẫn rất hữu ích cho một môi trường production quy mô nhỏ hoặc development nếu yêu cầu được xác định đúng.

| Khả năng Compose/Engine | Giá trị thực tế | Ranh giới |
| --- | --- | --- |
| File Compose khai báo services, networks, volumes | Dễ tái tạo stack theo phiên bản và review thay đổi | Không phải cluster state store |
| `docker compose up -d` | Tạo/recreate/start services theo model | Không tự phân bổ sang nhiều Docker hosts |
| `--scale SERVICE=N` | Chạy nhiều containers của service trên daemon đó | Không loại bỏ lỗi chung của host |
| `restart: unless-stopped` / `always` | Docker Engine có thể khởi động lại container trên **cùng host** theo chính sách | Không chuyển workload tới host khác |
| `healthcheck` | Quan sát container healthy/unhealthy | Standalone Docker không tự restart chỉ do unhealthy |
| `depends_on: condition: service_healthy` | Điều phối thứ tự khởi động ban đầu | Không giám sát dependency liên tục |
| `docker compose up --wait` | Đợi running/healthy theo healthchecks đã khai báo khi hỗ trợ | Không phải gateway tự động rút instance khi lỗi |
| Networks, DNS service | Giao tiếp trong project/daemon phù hợp | Bridge không phải multi-host overlay |
| Volumes/bind mounts | Lưu trữ bền vững qua recreate ở backend tương ứng | Không tự replicate database sang node khác |
| Profiles/override files/`config` | Mô tả môi trường, kiểm soát thay đổi | Không thay deployment controller tự động |

Một Compose stack có thể đáp ứng **mục tiêu đơn giản** và được vận hành tin cậy nếu thiết kế host, dữ liệu, giám sát, backup và khôi phục phù hợp. Vấn đề là **không gắn nhãn “HA nhiều host” cho những tính năng này**.

### File Compose là ý định; Engine mới quản lý container

Sau khi gọi `docker compose up -d`, Compose CLI không nhất thiết chạy thường trú như một control plane. Docker Engine tiếp tục quản lý containers đã tạo theo những cấu hình như restart policy.

Vì vậy, chỉ ghi `restart: always` trong Compose không có nghĩa một service controller đang liên tục quan sát desired replica count rồi tạo container thay thế ở node khác. Hai mô hình này khác nhau về cơ chế điều phối.

## 5. `--scale`: nhiều bản sao trên cùng một Docker Engine

Một service có thể tăng số lượng containers:

```bash
docker compose up -d --scale api=3 api
```

Trong Compose local thông thường, lệnh tạo/duy trì số lượng container service `api` theo cấu hình mà **daemon được chọn** thực thi. Bạn có thể thấy:

```text
compose-project-api-1
compose-project-api-2
compose-project-api-3
```

Đây là tên minh họa; prefix project và tên thực tế phụ thuộc Compose configuration. Cả ba containers có thể dùng chung một user-defined bridge network, nhưng đó vẫn là network **trong phạm vi daemon host**.

### Không bắt buộc có ba container là ba đường phục vụ

Để HTTP requests thực sự được phân bố, hệ thống còn cần:

1. Một địa chỉ endpoint mà client dùng ổn định.
2. Cách tìm các replicas đang phục vụ.
3. Load balancer/reverse proxy hoặc một cơ chế client-side balancing.
4. Readiness/health policy để tránh gửi lưu lượng vào replica chưa sẵn sàng.
5. Xử lý connection draining, retry và stateful sessions.

Docker DNS trên user-defined network có thể trả về các endpoint của service theo topology hiện có. Nhưng **một bản ghi DNS hoặc nhiều IP không tự bảo đảm cân bằng tải công bằng, health-aware và không gián đoạn**. Client HTTP giữ connection lâu, DNS caching, timeout và lựa chọn backend đều ảnh hưởng kết quả.

### Cổng host cố định có thể chặn scaling

Ví dụ:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18080:8080"
```

Nếu scale nhiều replica cùng muốn publish **chính một host port 18080**, chúng có thể xung đột vì nhiều containers không thể cùng bind một host address/port theo cách thông thường.

Các cách thiết kế thay thế:

- Không publish port của từng API replica ra host; dùng ingress/reverse proxy có network chung và publish **cổng của proxy**.
- Sử dụng những host ports khác nhau hoặc cơ chế cấp port tự động nếu thực sự cần truy cập từng replica.
- Chọn nền tảng orchestrator có ingress/service routing phù hợp khi triển khai đa host.

**Đừng chọn cách publish thêm nhiều port tùy tiện rồi coi đó là HA.** Client còn phải biết địa chỉ nào sẵn sàng và chuyển khi một endpoint lỗi.

## 6. Restart policy giúp phục hồi process, không bảo vệ khỏi mất host

Trong Compose:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
```

`restart: unless-stopped` là chính sách Docker Engine cho container, không phải cơ chế đặt replica sang node khác. Khi process exit hoặc daemon/host khởi động lại theo điều kiện chính sách, Engine có thể khởi động lại container trên **cùng môi trường host**, nếu dữ liệu và tài nguyên cần thiết còn hoạt động.

### Những điều restart policy không cung cấp

- Không tạo container tương đương trên một server khác khi host mất điện.
- Không thay thế hoặc sửa database/volume hỏng.
- Không xác định ứng dụng đã sẵn sàng nhận HTTP requests.
- Không tự “sửa” một container đang chạy nhưng trả `unhealthy` khi process chính chưa thoát.
- Không bảo đảm rằng một dependency bị lỗi sẽ phục hồi chỉ vì API restart.
- Không thay thế load balancer hay chính sách phân phối traffic.

### `restart` trong Compose lại là một khái niệm khác

Lệnh:

```bash
docker compose restart api
```

chủ động stop/start service container đang tồn tại. Nó không tạo lại container để áp dụng image/environment mới và không tạo failover multi-host. Thuộc tính `restart:` trong YAML là **restart policy**; lệnh `docker compose restart` là **thao tác thủ công**. Đừng lẫn hai đối tượng này.

### Khi nào restart có ích?

| Sự cố | Restart trên cùng host có thể giúp? | Điều kiện |
| --- | --- | --- |
| Process crash do lỗi tạm thời | Có thể | Không lặp crash vô hạn; cần log/monitor |
| Lỗi memory transient sau khi đã xử lý nguyên nhân | Có thể | Resource đủ, không tiếp tục OOM |
| Host reboot bình thường | Có thể | Engine/container được quản lý khởi động đúng |
| Database unreachable vì firewall | Thường không | Phải sửa network/auth trước |
| Volume permission sai | Không | Phải sửa UID/GID/ACL/LSM |
| Host mất nguồn dài hạn | Không | Cần host/node khác hoặc kế hoạch DR |
| Toàn bộ network của host lỗi | Không | Cần đường mạng/địa điểm thay thế |

Nếu cần bảo đảm service còn chạy khi **host biến mất**, phải có một failure domain khác sẵn sàng phục vụ hoặc có bộ điều phối khởi động thay thế và dữ liệu/route đi theo nó.

## 7. Healthcheck là tín hiệu, không tự tạo HA

Ví dụ Compose:

```yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app", "healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 30s
```

Đây là cấu hình minh họa: image thực tế phải có lệnh `/app healthcheck` và lệnh đó phải trả đúng exit code.

Healthcheck giúp phân biệt `starting`, `healthy` và `unhealthy`. Nhưng **Docker Engine standalone không tự động restart một container chỉ vì health status chuyển sang unhealthy**. Port đã publish cũng **không bị Docker tự chặn** chỉ vì healthcheck fail.

### `depends_on` chỉ hỗ trợ giai đoạn khởi động

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

Compose có thể chờ `db` healthy trước khi khởi động `api` khi service db có healthcheck phù hợp và phiên bản Compose hỗ trợ.

Nhưng nếu DB bị mất sau khi cả stack đã chạy:

- `api` không tự được di chuyển sang host khác.
- Compose không tự dừng toàn bộ requests tới API.
- `depends_on` không tự vận hành như một controller liên tục thay thế replica.
- Ứng dụng vẫn cần timeout, bounded retries, reconnect và degrade policy.

### `up --wait` cũng không phải availability controller

```bash
docker compose up -d --wait
```

Khi được hỗ trợ, Compose chờ các services đạt trạng thái **running/healthy** theo cấu hình. Nó không tương đương với việc có một thành phần giám sát liên tục và tự đổi đường đi request sau khi lệnh CLI kết thúc.

Muốn HA thực sự cần xác định **ai đọc tín hiệu readiness**, **ai rút endpoint lỗi khỏi serving pool**, **ai thay replica đã mất**, và **ai thông báo sự cố**.

## 8. Network: một user-defined bridge không trải qua nhiều máy

Trên Docker Engine, mạng bridge được tạo bằng:

```bash
docker network create app_front
```

là một network ở **daemon host đó**. Nếu bạn chạy lệnh tương tự trên host B, mạng cùng tên `app_front` ở B **không tự là cùng một mạng Layer 2/L3** với mạng ở host A.

```mermaid
flowchart LR
    subgraph "Host A"
      A1["API A"] --- BA["bridge: app_front"]
    end
    subgraph "Host B"
      B1["API B"] --- BB["bridge: app_front"]
    end
    BA -. "Không tự kết nối vì trùng tên" .- BB
```

Hệ quả:

- Docker embedded DNS trong user-defined bridge thường có phạm vi theo network/daemon.
- Container ở host A không mặc nhiên phân giải và truy cập container ở host B qua tên Compose service.
- `ports` publish trên **host có container đó**, không tự sinh một địa chỉ toàn cluster.
- Gateway/NAT/firewall của mỗi host cần cấu hình theo network thực tế nếu thiết kế kết nối ngoài.
- Một container có nhiều network trên host A vẫn không tự kết nối thành một overlay đa host.

### Docker overlay khác bridge

Docker Engine cung cấp **overlay network** cho kịch bản nhiều hosts khi có hạ tầng hỗ trợ, điển hình là Docker Swarm. Overlay cần các node tham gia cluster, discovery/control plane, network ports, routing và policy phù hợp.

**Không thể biến hai Compose projects trên hai Docker Engines thành cluster chỉ bằng cách đổi `driver: bridge` thành `driver: overlay`** mà không triển khai hạ tầng multi-host tương ứng.

### Remote Docker context chỉ đổi nơi thực thi

Ví dụ mang tính minh họa:

```bash
docker context ls
docker --context server-a compose ps
docker --context server-b compose ps
```

Hai lệnh liệt kê trạng thái ở **hai endpoints khác nhau**. Việc chọn context không tạo một desired state chung cho server A và B. Nếu mỗi server chạy một Compose stack, cần **một cơ chế vận hành phía trên** để quản lý deployment, routing, data consistency và failover giữa chúng.

## 9. Dữ liệu: named volume cục bộ không tự HA

Vấn đề availability trở nên khó hơn khi ứng dụng có state.

Ví dụ:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Với local volume driver thông thường, `pgdata` giữ dữ liệu của PostgreSQL theo storage backend **trên host chạy daemon**. Khi recreate container trên **cùng host** với **cùng volume**, dữ liệu vẫn có thể được gắn lại. Nhưng nếu chạy Compose cùng tên volume trên host B, `pgdata` bên B **không tự chứa database của A**.

### Ba tầng “dữ liệu bền vững” dễ nhầm

| Tầng | Khả năng có thể đạt | Điều chưa được bảo đảm |
| --- | --- | --- |
| Container `down/up`, named volume còn | Dữ liệu sống qua vòng đời container trên backend đó | Không bảo vệ khỏi mất volume/host |
| Host reboot, volume storage còn | Có thể mount và đọc lại dữ liệu nếu storage hoạt động | Không có host thay thế khi máy không thể khởi động |
| Host hoặc disk hỏng | Cần backup, replication hoặc storage fault tolerance | Local volume đơn thuần không tự phục hồi |
| DB primary lỗi nhưng replica còn | Có thể failover nếu DB được triển khai replication đúng | Không có DB replication chỉ từ `--scale db=2` |

**Cảnh báo:** không scale hai container PostgreSQL độc lập rồi gắn chúng vào cùng một volume data directory để “tạo HA”. Việc nhiều tiến trình DB ghi cùng thư mục dữ liệu mà không có cơ chế cluster/lock phù hợp có thể làm hỏng dữ liệu.

### Các lựa chọn khi cần stateful HA

- Dùng một database managed service có replication, backups và failover theo hợp đồng dịch vụ.
- Triển khai database cluster đúng phần mềm/kiến trúc: replication mode, quorum, failover và fencing được kiểm chứng.
- Chọn storage backend có tính sẵn sàng theo yêu cầu, nhưng vẫn phải xử lý **application/database consistency**.
- Định nghĩa RPO/RTO và **thử khôi phục từ backup** thay vì chỉ kiểm tra có bản sao.
- Với file object hoặc upload, cân nhắc object storage/replicated storage phù hợp thay vì copy thủ công giữa hai local named volumes.

**Storage HA và application HA là hai bài toán liên quan nhưng không thể thay thế nhau.**

## 10. Điều phối nhiều máy cần thêm những năng lực nào?

Một hệ thống multi-host có mục tiêu sẵn sàng cao thường cần nhiều thành phần hợp tác:

| Năng lực | Tại sao cần? | Compose single-host có tự cung cấp? |
| --- | --- | --- |
| **Cluster membership** | Biết node nào còn sống, node nào lỗi | **Không** |
| **Scheduler/placement** | Chọn node chạy từng replica theo tài nguyên và ràng buộc | **Không** |
| **Desired state reconciliation** | Khi replica/node mất, tạo bản thay thế trên node phù hợp | **Không ở cấp cluster** |
| **Service discovery đa node** | Client tìm được endpoint service ở các node khác nhau | **Không mặc định** |
| **Ingress/load balancing** | Chuyển traffic tới instance khỏe | **Không tự tạo gateway HA** |
| **Health/readiness gates** | Không gửi request đến instance chưa sẵn sàng | Cần gateway/orchestrator tích hợp rõ |
| **Rolling updates/rollback** | Cập nhật có giới hạn gián đoạn và đường quay lại | Compose `up` không là rollout controller phân tán đầy đủ |
| **Secrets và policy đa node** | Cấp và thu hồi quyền có kiểm soát | Cần nền tảng hoặc cơ chế bên ngoài |
| **Shared/replicated storage** | Giữ dữ liệu khi một node mất | Local volumes không tự replicate |
| **Observability và alerting** | Phát hiện outage, đo SLO, báo on-call | Cần metrics/log/alerts bổ sung |
| **Control-plane HA** | Bộ điều phối vẫn hoạt động khi một control node mất | Compose CLI không có control plane cluster |

Một số ứng dụng có thể chấp nhận downtime ngắn và **khôi phục thủ công**, khi đó Compose trên một host có thể là lựa chọn hợp lý. Tuy nhiên, nếu yêu cầu là **tự động chịu lỗi máy chủ**, ít nhất scheduler/failover, ingress và stateful strategy phải được thiết kế rõ ràng.

## 11. Lab an toàn: hai replica trong một Compose project

Bài lab này chứng minh điều Compose làm tốt: scale service thành hai containers trên cùng daemon và cho một client trên cùng network truy cập service. Sau đó bạn **dừng đúng một container lab**, quan sát replica còn lại, và khôi phục bằng lệnh Compose.

Bài lab **không yêu cầu dừng Docker daemon, tắt VM, cắt mạng host hay xóa volume**. Chúng ta **không giả lập mất cả host** vì điều đó gây tác động rộng và không cần thiết để chứng minh giới hạn kiến trúc.

Yêu cầu: Docker Engine hoặc Docker Desktop hỗ trợ Linux containers; Docker Compose V2; quyền tải image `python:3.12-alpine`; shell Bash/WSL cho đoạn chọn container ID ở dưới. Lab không mở host port và không tạo named volume.

### 11.1. Tạo file `compose.yaml` riêng cho lab

Dùng thư mục trống, tạo:

```yaml
name: compose-ha-boundary-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    expose:
      - "8000"
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=1).read()"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s

  probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
```

Giải thích:

- `api` là HTTP server đơn giản, phản hồi trang danh sách từ `/tmp`; không lưu dữ liệu nghiệp vụ.
- `api` **không khai báo `ports`**, nên các replica không xung đột host port; `expose` chỉ ghi metadata cổng dùng trong network, không tự publish.
- `probe` là service dùng để tạo container one-off kiểm tra DNS/HTTP trong cùng project network.
- `restart: "no"` giúp thấy rõ trạng thái của một container bị dừng trong bài lab; production có thể chọn chính sách restart khác sau khi đánh giá.
- Healthcheck đánh giá endpoint HTTP ngay trong container, nhưng không tự tạo chính sách reschedule multi-host.

### 11.2. Xác nhận đúng project và đúng Docker context

Trước khi tạo bất kỳ container nào:

```bash
docker context show
docker compose config
docker compose config --services
docker compose ps --all
```

Nếu tên project `compose-ha-boundary-lab` đã thuộc công việc khác hoặc có containers đang tồn tại, **đổi top-level `name` và kiểm tra lại**. Không dùng lệnh xóa/prune để “dọn tên” khi chưa xác định chủ sở hữu.

### 11.3. Scale hai replica của service API

```bash
docker compose up -d --scale api=2 api
docker compose ps --all
docker compose ps -q api
```

Kết quả mong đợi: có **hai service containers API** với container IDs riêng, cùng thuộc project `compose-ha-boundary-lab` và Docker daemon/context đang chọn.

Quan sát network:

```bash
docker compose ps
docker network ls
```

Compose thường tạo một default network cho project. Tên thực tế có thể mang prefix project; không hardcode tên network nếu chưa kiểm tra.

Để xem chính xác attachments:

```bash
# Lấy một container ID từ docker compose ps -q api rồi thay vào đây.
docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'
```

**Chưa có bằng chứng HA cấp host nào ở đây**: cả hai containers đang ở một Docker Engine endpoint.

### 11.4. Kiểm tra DNS và HTTP từ một one-off container

Compose có thể cho service `probe` dùng network của project mà không cần chạy nó lâu dài:

```bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(sorted({x[4][0] for x in socket.getaddrinfo("api", 8000, type=socket.SOCK_STREAM)}))'
```

Ở môi trường có user-defined network và DNS hoạt động đúng, tên `api` có thể phân giải thành **nhiều địa chỉ IP** của các endpoints hiện hoạt. Số lượng/thứ tự IP trả về là chi tiết runtime, có thể thay đổi sau recreate và giữa các phiên bản. **Không suy rằng một DNS response nhiều IP tự tạo health-aware load balancing**.

Thử HTTP:

```bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; print(urllib.request.urlopen("http://api:8000/", timeout=3).status)'
```

Kỳ vọng nhận HTTP status `200` khi ít nhất một endpoint phục vụ được và tên service phân giải/định tuyến đúng trong lab.

Nếu container vẫn đang warm-up và request fail ở lần thử đầu, xem:

```bash
docker compose ps --all
docker compose logs --tail 30 api
```

và thử lại sau khi service healthy; không coi mọi lần TCP timeout là bằng chứng Compose không hỗ trợ networking.

### 11.5. Dừng **một** replica lab, không dừng cả Docker host

Trong Bash/WSL, chỉ khi đã xác nhận đúng project và container IDs:

```bash
ONE=$(docker compose ps -q api | head -n 1)

# Kiểm tra ID không rỗng và đúng tài nguyên lab trước khi dừng.
printf 'Chosen API container: %s\n' "$ONE"

docker stop "$ONE"
docker compose ps --all
```

Đây là **thao tác dừng một service container của lab**, không dừng Docker daemon hoặc host. Với `restart: "no"`, Docker Engine không tự khởi động lại chỉ vì container đã stop. Replica còn lại có thể vẫn phục vụ HTTP.

Thử từ one-off container mới:

```bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; print(urllib.request.urlopen("http://api:8000/", timeout=3).status)'
```

Bạn có thể nhận 200 từ replica còn hoạt động. Nếu DNS/endpoint chưa cập nhật hoặc kết nối fail tạm thời, hãy kiểm tra containers hiện có và retry sau khi đã quan sát topology thực tế. **Thành công của phép thử không chứng minh có failover khi mất host**: cả client lẫn server hiện vẫn đang phụ thuộc Docker daemon đó.

### 11.6. Khôi phục số replica bằng Compose

```bash
docker compose up -d --scale api=2 api
docker compose ps --all
```

Lệnh được người vận hành chủ động gọi để đưa project về trạng thái mong muốn ở **cùng host**. Compose có thể start lại container đã dừng hoặc tạo container theo tình huống; không suy rằng nó đang chạy một scheduler phân tán tự quan sát lỗi host khi CLI không hoạt động.

Một hệ thống có restart policy phù hợp có thể tự phục hồi process crash trên host; lab chọn `restart: "no"` để không trộn cơ chế restart với scale.

### 11.7. Dọn đúng project lab

```bash
docker compose down
```

Ví dụ không khai báo named volume và không xóa Docker images dùng chung. Không cần `docker compose down -v`, `docker system prune` hoặc dừng Docker service.

**Kết luận lab:** Compose có thể tạo nhiều replica, DNS nội bộ và thực hiện reconciliation **khi một lệnh `up` được gọi**. Nó không tự có cluster membership hay cơ chế chuyển workload sang host khác nếu cả Docker host không thể hoạt động.

## 12. Vì sao “tăng replica” không tự là zero-downtime deployment?

Một nhóm sử dụng:

```bash
docker compose up -d --scale api=2 api
```

rồi tin rằng khi cập nhật image bằng:

```bash
docker compose up -d --build api
```

Compose chắc chắn thay từng replica, giữ một replica sẵn sàng nhận request và rollback tự động nếu lỗi.

**Không thể suy ra điều đó.** Compose `up` có cơ chế create/recreate khi image hoặc configuration thay đổi, nhưng nó không mặc nhiên cung cấp đầy đủ chính sách rolling update phân tán với:

- `maxUnavailable`/`maxSurge` ở cấp nhiều node theo ngân sách sẵn sàng.
- Phát hiện lỗi rollout và rollback tự động đầy đủ.
- Điều phối load balancer rút endpoint trước khi terminate container.
- Placement để các replicas không nằm cùng failure domain.
- Duy trì desired state xuyên qua node failure.

### Một quy trình triển khai đáng tin cậy cần gì?

```text
Xác định release → kiểm tra Compose config
                  → build/pull image theo digest
                  → chuẩn bị dependencies/migrations
                  → khởi động instance mới
                  → đợi readiness thật
                  → chuyển một phần hoặc toàn bộ traffic
                  → drain instance cũ
                  → quan sát SLO/error rates
                  → rollback nếu cần
```

Có thể thực hiện một số bước thủ công bằng Compose cộng một reverse proxy và scripts trong môi trường đơn giản. Nhưng khi yêu cầu **tự động, đa host, không gián đoạn có kiểm chứng**, nên lựa chọn orchestrator hoặc nền tảng deployment hỗ trợ rõ các hành vi này.

### Healthcheck và DNS không thay thế gateway

`healthcheck` tạo trạng thái container; DNS giúp tìm endpoint. Không phải mọi reverse proxy tự động đọc Docker health status hoặc loại container unhealthy khỏi upstream. Cần kiểm tra **sản phẩm, phiên bản, dynamic discovery và policy** của gateway thực sự được sử dụng.

## 13. So sánh Compose, Swarm, Kubernetes và nền tảng managed

| Lựa chọn | Phạm vi điều phối | Khả năng liên quan HA | Chi phí/độ phức tạp phải tính |
| --- | --- | --- | --- |
| **Docker Compose trên một Engine** | Services của project trên daemon được chọn | Restart cùng host, scale local, health signal | Dễ vận hành, nhưng giới hạn ở failure domain host |
| **Compose triển khai riêng trên nhiều Engines** | Mỗi lần gọi điều khiển một endpoint; không có cluster chung | Có thể dựng nhiều bản ứng dụng **nếu thêm cơ chế ngoài** | Cần tự quản lý routing, deploy đồng bộ, state, failover |
| **Docker Swarm mode** | Cluster Docker nodes với manager/worker | Service desired state, scheduling, rescheduling, overlay/ingress theo cấu hình | Cần manager quorum, security, storage, rolling updates, vận hành cluster |
| **Kubernetes** | Cluster nodes qua control plane/scheduler/controllers | ReplicaSets/Deployments, readiness, Services, rescheduling và nhiều primitives HA | Độ phức tạp lớn hơn; phải thiết kế control plane, CNI, CSI và policies |
| **Managed container platform** | Theo khả năng và hợp đồng của nhà cung cấp | Có thể cung cấp scheduling, ingress, scaling, zone-level HA | Chi phí, giới hạn nền tảng, vendor-specific semantics, shared responsibility |

Bảng so sánh theo **tính năng có thể cấu hình**, không phải tuyên bố “bật Swarm/Kubernetes là ứng dụng tự HA”. Một database đơn lẻ với storage thiếu replication hoặc một ingress chỉ có một endpoint vẫn có thể là single point of failure trên một cluster được quản lý tốt.

### Docker Swarm cần những gì?

Docker Swarm mode cung cấp cụm managers/workers, service desired state, scheduling và mạng overlay khi được cấu hình. Ví dụ lệnh tìm hiểu (không chạy trong lab này):

```bash
docker node ls
docker service ls
docker service ps SERVICE
```

Các lệnh yêu cầu Docker Engine đang tham gia Swarm và quyền phù hợp; chúng không hoạt động như kiểm tra cluster trên một daemon Compose thông thường.

Trong Swarm, `docker stack deploy` là một workflow triển khai khác với `docker compose up`. Nó sử dụng **cách diễn giải file Compose có phạm vi hỗ trợ riêng**, không bảo đảm mọi trường và behavior của Compose V2 đều tương đương. Cần xác minh compatibility của keys, image distribution, secrets, volumes và networking trước khi chuyển hệ thống.

### Kubernetes không tiêu thụ nguyên trạng Compose file để tạo HA

Kubernetes có các đối tượng riêng như Deployment, Service, Ingress/Gateway, StatefulSet, ConfigMap/Secret, PersistentVolumeClaim và probes. Việc chuyển đổi từ Compose file sang Kubernetes manifests/Helm charts là **một quá trình thiết kế**. Công cụ chuyển đổi tự động có thể giúp tạo bản nháp nhưng không tự giải quyết storage replication, load balancing, policies hay availability targets.

### Khi nào Compose single-host vẫn hợp lý?

- Môi trường development và integration testing.
- Công cụ nội bộ, demo, lab và workload chấp nhận downtime khi host lỗi.
- Dịch vụ nhỏ có RTO cho phép **khôi phục thủ công** và backup rõ ràng.
- Thành phần được quản trị qua một VM/host nhưng có external managed database và kế hoạch DR phù hợp.

Không bắt buộc chọn orchestrator phức tạp cho mọi ứng dụng; yêu cầu sản phẩm và rủi ro kinh doanh quyết định mức đầu tư.

## 14. Kiến trúc HA nhiều host: cần thiết kế cả đường traffic lẫn dữ liệu

Một kiến trúc tham khảo gồm hai host chạy service stateless, một layer ingress và backend dữ liệu có HA riêng:

```mermaid
flowchart TB
    U["Clients / Users"] --> G["Load balancer / gateway có health checks"]
    G --> A["Host A: API replicas"]
    G --> B["Host B: API replicas"]
    A --> DB["Database cluster / managed DB HA"]
    B --> DB
    A --> OBJ["Object storage / shared state phù hợp"]
    B --> OBJ
    M["Scheduler / deployment controller"] -. "Placement / reconciliation" .-> A
    M -. "Placement / reconciliation" .-> B
```

Sơ đồ này là **mục tiêu kiến trúc**, không phải thứ tự động có sau khi tạo hai file Compose trên A và B.

Những câu hỏi cần trả lời:

1. **Ingress có HA không?** Nếu chỉ một load balancer VM, nó là một single point of failure.
2. **Các replica có nằm trên các failure domains khác nhau không?** Hai container trên cùng hypervisor hoặc cùng storage có thể cùng lỗi.
3. **Ai phát hiện host A mất?** Dùng heartbeat/cluster membership/health monitoring nào?
4. **Ai tạo replica thay thế và trên node nào?** Có đủ capacity và image/secret/network không?
5. **Client dùng endpoint nào?** Có DNS, VIP, gateway, retry và timeout phù hợp không?
6. **Session state ở đâu?** Nếu lưu RAM local trên replica, failover có thể làm mất phiên.
7. **Database có HA thật không?** Replication, quorum, failover, fencing và RPO được đảm bảo thế nào?
8. **Observability và runbook ở đâu?** Ai biết hệ thống đã phục hồi và xác nhận data consistency?
9. **Tác động của sự cố zone nào được chấp nhận?** Một vùng lỗi duy nhất có thể bao gồm nhiều VM khác nhau.

**Lưu ý:** chỉ hai host không tự bảo đảm control-plane quorum hoặc an toàn cho failover stateful. Số node và cấu trúc quorum phụ thuộc hệ thống điều phối/database; không chọn bằng một công thức chung cho mọi loại cluster.

## 15. Sẵn sàng cao cho stateless khác stateful

### Stateless services

API chỉ xử lý request và lưu state bền vững ở external service thường dễ scale/failover hơn. Khi một replica mất, load balancer có thể chuyển request sang replica khác nếu:

- Replica còn lại đã ready.
- Nó có quyền/secret để xử lý request.
- Database/cache/shared state còn reachable.
- Retry không gây tạo đơn hàng hoặc giao dịch trùng.
- Request đang chạy có chiến lược timeout/drain phù hợp.

### Stateful services

Database, queue, object store cục bộ hoặc dịch vụ chứa durable state yêu cầu thêm:

- Consistency model (synchronous/asynchronous replication).
- Kế hoạch nhận vai trò primary/leader khi lỗi.
- Quorum/fencing nếu cần, tránh **split-brain**.
- Snapshot/backup với quy trình restore đã thử.
- Quản lý storage attachment khi node bị mất mạng nhưng thực chất vẫn còn ghi được.
- RTO/RPO được đo qua kịch bản thực nghiệm.

### Anti-pattern: shared volume không có nghĩa “cluster”

```text
Host A: database process A ─┐
                            ├──> shared directory /data
Host B: database process B ─┘
```

Nếu ứng dụng database không thiết kế cho nhiều tiến trình ghi chung một data directory, cách này có thể gây corruption. Một network filesystem được gắn ở cả A/B **không thay thế** database replication và leader election.

**Quy tắc:** mọi dữ liệu cần sống qua node failure phải có **quyền sở hữu, replication/backup và quy trình khôi phục được kiểm chứng**. Compose không tự cung cấp những cơ chế dữ liệu này.

## 16. Availability của người dùng còn phụ thuộc gateway và đường đi end-to-end

Một container `healthy` không chứng minh service đang phục vụ thành công qua:

```text
Client → DNS → CDN/LB → Firewall → Ingress → API → DB/Queue/Cache
```

Có thể tất cả API containers đều khỏe, nhưng ingress certificate hết hạn, DNS sai hoặc database down, khiến yêu cầu thực tế thất bại.

### Phân biệt các loại health

| Lớp | Kiểm tra gì? | Dùng để làm gì? |
| --- | --- | --- |
| Process | Tiến trình còn tồn tại? | Phát hiện crash |
| Liveness | Ứng dụng còn phản hồi cơ bản? | Quyết định phục hồi process khi phù hợp |
| Readiness | Instance có thể nhận request mới? | Đưa/rút endpoint khỏi serving pool |
| Dependency | DB, cache, queue phù hợp mục tiêu? | Xác định khả năng xử lý nghiệp vụ |
| External synthetic test | Client giả lập đi qua gateway thật | Đánh giá dịch vụ nhìn từ người dùng |
| Data consistency check | Dữ liệu còn đúng sau failover? | Xác minh RPO/RTO và integrity |

Compose `healthcheck` cung cấp một health signal ở mức container. Nếu orchestrator/gateway không sử dụng tín hiệu ấy để điều khiển routing, **traffic vẫn có thể đến container chưa sẵn sàng** qua cổng publish.

### Cần thử một kịch bản lỗi có kiểm soát

Trong môi trường staging được cấp phép, kiểm tra các tình huống theo cấp độ:

- Một container exit, replica khác có phục vụ không?
- API instance mất readiness, gateway có loại nó khỏi pool không?
- Host mất network, traffic có chuyển sang host khác không?
- Một volume/storage backend lỗi, dữ liệu và backup phục hồi ra sao?
- DNS/gateway/certificate đổi, client có retry đúng không?

**Không tiến hành thử phá nguồn điện, tắt daemon production, xóa volume thật hoặc làm hỏng network chung chỉ vì muốn chứng minh HA.** Dùng staging/VM cô lập và kế hoạch kiểm thử có giới hạn tác động.

## 17. Triển khai qua nhiều host nhưng chưa có orchestrator: phải làm rõ phần “tự quản”

Một số tổ chức chọn cách chạy Compose **riêng trên từng VM** và đặt reverse proxy/load balancer bên ngoài. Đây có thể là một kiến trúc vận hành hợp lệ khi nhu cầu đơn giản, nhưng cần mô tả trung thực:

```text
VM A: docker compose up -d     VM B: docker compose up -d
                 \                 /
                  external gateway
```

Để nó hoạt động ổn định, tổ chức phải tự triển khai:

1. Automation phát hành **cùng image digest/config** tới các máy.
2. Inventory và monitoring của từng VM/daemon.
3. Cấu hình ingress route, active health checks và endpoint removal.
4. Capacity dự phòng nếu một VM mất.
5. Chính sách restart tại từng host và **khôi phục khi cả host chết**.
6. Secrets, firewall và network routes trên các hosts.
7. Shared state/session/database strategy.
8. Log aggregation, alerting và rollback.
9. Thử failover định kỳ trên staging.

Điều này là **HA được xây bằng nhiều thành phần bên ngoài Compose**, không phải tính năng multi-host scheduling tự phát sinh từ Compose.

### Nguy cơ drift

Hai VM có thể cùng file YAML nhưng khác:

- Docker Compose/Engine version.
- Shell variables, `.env` hoặc `--env-file`.
- Local image tag/digest đã kéo.
- Bind mount source path và file permissions.
- Kernel/network driver/firewall.
- Dung lượng đĩa, plugin volume, DNS.
- Config/secrets được cấp.

Vì vậy chỉ copy `compose.yaml` không đủ để đảm bảo hai instance tương đương. Nên quản trị bằng IaC, CI/CD, immutable artifacts và kiểm tra release metadata.

## 18. `deploy:` trong Compose không biến một daemon thành multi-node scheduler

Compose Specification có phần `deploy` với các thuộc tính liên quan đến replicas, placement, update/rollback và tài nguyên. Một ví dụ minh họa ý định:

```yaml
services:
  api:
    image: example/api:1.0
    deploy:
      replicas: 3
      placement:
        constraints:
          - node.role == worker
```

**Đừng suy ra rằng `docker compose up` trên một Docker Engine standalone sẽ tự tìm ba worker nodes chỉ vì file có `deploy.placement`.** Hỗ trợ/ý nghĩa của các thuộc tính `deploy` phụ thuộc backend và cách chạy; một số trường có thể được Compose local xử lý một phần, một số chỉ có ý nghĩa trong môi trường orchestrator hỗ trợ.

Để triển khai multi-host thực sự:

- Xác định platform (Swarm, Kubernetes, managed orchestrator...).
- Chuyển cấu hình theo **workflow và API được platform đó hỗ trợ**.
- Kiểm tra placement, replica distribution, rolling update, storage và ingress bằng quan sát runtime.
- Không chỉ tin rằng cú pháp YAML được parser chấp nhận có nghĩa scheduler đã hoạt động.

### `--scale` và `deploy.replicas` không chứng minh placement đa host

`docker compose up --scale api=3` có thể tạo ba containers trên daemon đang được chọn. Một cấu hình khai báo replica count cũng không tự có cross-host scheduler nếu chỉ dùng Compose local.

Muốn biết các replicas thật sự chạy ở đâu, phải có danh sách node/placements của platform, không chỉ kết quả `docker compose ps` ở một host.

## 19. Nhiều host cần thiết kế cả bảo mật và chuỗi cung ứng

Một hệ thống đa máy mở thêm các ranh giới bảo mật:

- **Image distribution:** mỗi node phải kéo đúng image/digest từ registry được tin cậy; tag mutable có thể khiến các máy chạy build khác nhau.
- **Credentials:** token registry, database và secrets phải được cấp trên từng node theo quyền tối thiểu, có rotation/revocation.
- **Control plane:** Docker socket/API là quyền quản trị rất cao; không mở TCP Docker API không có xác thực chỉ để “Compose điều khiển từ xa”.
- **Network segmentation:** chỉ mở những ports cần cho ingress, inter-node overlay và storage theo platform; dùng TLS/mTLS khi thích hợp.
- **Node trust:** attacker chiếm một node có thể tác động service và dữ liệu của node đó; cần runtime hardening, host patches và audit.
- **Backup:** bản sao image không thay thế backup dữ liệu; cần bảo vệ encryption keys, access controls và restore test.
- **Policy consistency:** cùng container nhưng khác firewall/SELinux/AppArmor/userns có thể cho hành vi khác nhau.
- **Logging:** logs/metrics cần tập trung và có giới hạn retention để phân tích host failure, không chỉ nằm trên ổ đĩa của node vừa hỏng.
- **Least privilege:** không chạy mọi service với `--privileged`, mount Docker socket hoặc dùng host networking chỉ để làm cho multi-host dễ hơn.
- **Supply-chain provenance:** build bằng BuildKit/CI có provenance/SBOM khi phù hợp, ký/xác minh artifacts theo quy trình tổ chức.

HA chỉ có ý nghĩa khi quá trình failover không mở một đường tắt phá vỡ các ranh giới bảo mật và nhất quán dữ liệu.

## 20. Checklist đánh giá trước khi chọn Compose hay orchestrator

Sử dụng checklist sau để ra quyết định kiến trúc:

| Câu hỏi | Nếu câu trả lời là “Có” | Tác động đến lựa chọn |
| --- | --- | --- |
| Dịch vụ có được phép downtime khi host lỗi không? | Có | Compose single-host có thể phù hợp với recovery plan |
| Cần tiếp tục phục vụ khi **một host biến mất**? | Có | Cần instance ở host khác và routing/failover |
| Có yêu cầu automated replacement khi node mất? | Có | Cần scheduler/controller hoặc automation tương đương |
| Cần rolling update/rollback không gián đoạn? | Có | Cần điều phối readiness, ingress và rollout |
| Có persistent database hoặc queue? | Có | Cần HA strategy riêng cho stateful services |
| Cần mở rộng qua nhiều máy hoặc nhiều zones? | Có | Cần networking/discovery/placement đa node |
| Có RTO/RPO được cam kết? | Có | Phải đo bằng thử nghiệm và thiết kế DR/replication |
| Có đội vận hành đủ năng lực quản trị cluster? | Không | Cân nhắc managed platform hoặc phạm vi đơn giản hơn |
| Sẵn sàng trả chi phí tài nguyên dự phòng? | Không | Không thể cam kết HA vượt failure domain mà không có capacity |
| Có giám sát và runbook phục hồi? | Không | Cần xây tối thiểu trước khi tuyên bố hệ thống sẵn sàng cao |

### Một lộ trình tiến hóa hợp lý

1. **Compose local ổn định:** image reproducible, healthchecks, volumes và logs đúng.
2. **Một host được quản lý tốt:** restart policy, backup, disk monitoring, bảo mật và runbook.
3. **Tách state khỏi container/host:** managed DB hoặc storage/backup có HA theo nhu cầu.
4. **Thêm ingress và nhiều instances:** thử request routing, sticky sessions và readiness.
5. **Phân tán failure domains:** nhiều nodes/zones, placement, networking và ingress phù hợp.
6. **Đưa vào orchestration/automation:** scheduling, desired state, rollout, secrets, metrics.
7. **Thử sự cố có kiểm soát:** đo RTO/RPO thật, sửa các single points of failure còn lại.

Lộ trình này không bắt buộc đi qua tất cả bước theo thứ tự cứng; lựa chọn dựa trên SLO, ngân sách và năng lực đội ngũ.

## 21. Chẩn đoán khi tưởng đã HA nhưng vẫn downtime

### Một sơ đồ phân loại

```mermaid
flowchart TD
    A["Service downtime dù có nhiều replicas"] --> B{"Các replicas nằm ở đâu?"}
    B -->|"Cùng host"| C["Kiểm tra host/daemon/network/storage shared failure"]
    B -->|"Nhiều hosts"| D["Kiểm tra gateway, node health và routing"]
    C --> E{"Host còn sống?"}
    E -->|"Không"| F["Compose single-host không có node failover"]
    E -->|"Có"| G["Health, restart policy, capacity, published ports"]
    D --> H{"Backend còn healthy/ready?"}
    H -->|"Không"| I["Scheduler/reschedule và dependency/state"]
    H -->|"Có"| J["Ingress/DNS/TLS/connection draining"]
    G --> K["Đo thời gian phục hồi và sửa chính sách"]
    I --> K
    J --> K
```

### Triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Bước tiếp theo |
| --- | --- | --- |
| `--scale api=3` nhưng host mất là toàn bộ app mất | Ba replicas trên một daemon | Thiết kế placement multi-host và external ingress |
| Container unhealthy nhưng vẫn nhận HTTP | Docker health status không tự rút published port | Gateway/readiness policy, kiểm tra từ client |
| Một replica exit, không có replacement | Restart policy chưa phù hợp hoặc không có controller | `docker inspect .HostConfig.RestartPolicy`, logs, deployment policy |
| Host reboot, service không tự lên | Engine, restart policy, dependencies, volumes, host service | Kiểm tra Engine startup, container status và boot dependencies |
| Compose project A/B trên hai máy nhưng không thấy nhau qua service name | Bridge/DNS scope local | Dùng external service discovery, overlay/ingress theo platform |
| Scale 2 báo bind port đã được sử dụng | Các replicas publish cùng fixed host port | Đưa host port về proxy hoặc cơ chế cấp port phù hợp |
| Scale DB thành 2 nhưng dữ liệu lệch nhau | Hai local volumes độc lập hoặc không có replication | Thiết kế database HA, không sửa bằng cách bind chung data dir |
| Container thay host nhưng mất uploads | File nằm ở local volume/bind mount của host trước | Object/shared storage/replication và restore |
| `up --wait` thành công nhưng client còn 503 | Probe không bao quát path/gateway/dependencies thật | End-to-end smoke test, readiness policy |
| `deploy.placement` có trong YAML nhưng mọi replica cùng node | Không có backend cluster scheduler theo ý định | Kiểm tra cách triển khai và tính năng platform |
| Load balancer gửi request tới node chết | Health/endpoint removal không được cấu hình đúng | Active checks, timeout, draining, DNS/route |
| Cả hai nodes chạy cùng tag nhưng hành vi khác | Tag mutable, biến env, image digest/config drift | Kiểm tra digest và resolved configuration |
| Failover DB gây lỗi ghi trùng | Retry không idempotent hoặc split-brain | Idempotency keys, fencing, transaction strategy |
| Monitoring báo Up nhưng người dùng lỗi | Chỉ có process liveness, chưa có synthetic test | Đo SLO ở đường client → gateway → app |
| Một zone outage vẫn làm mất cluster | All nodes/storage/control plane ở cùng zone | Phân bố failure domains theo SLO |
| Sau cluster failover hệ thống thiếu RAM/CPU | Không để headroom cho node failure | Capacity planning và thử tải khi mất node |

### Bộ lệnh quan sát trên đúng daemon

```bash
docker context show
docker info --format '{{.Name}}'
docker compose ls
docker compose ps --all
docker compose config
docker compose logs --tail 100 api
docker compose images
```

Nếu cần inspect một container cụ thể:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} status={{.State.Status}} image={{.Image}} restart={{json .HostConfig.RestartPolicy}}'

docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'
```

**Đừng tự thay `CONTAINER_ID` bằng tên service khi chưa kiểm tra số replicas.** Một service có thể có nhiều containers, và lệnh Docker inspect chỉ tác động đến những container IDs/names cụ thể.

Các lệnh có thể hiển thị metadata nhạy cảm về image, network, volumes hoặc credentials trong cấu hình; giới hạn chia sẻ log/config trong hệ thống có yêu cầu bảo mật.

## 22. Các hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Chạy `docker compose up --scale api=3` là đã có HA cấp host.” | **Sai** | Các replicas có thể cùng một host/failure domain |
| “Compose mặc định chọn host khác nếu host hiện tại hết RAM.” | **Sai** | Không có scheduler cluster mặc định |
| “Docker context server-a và server-b cùng tên project là một cluster.” | **Sai** | Context chọn endpoint quản trị riêng |
| “Docker bridge cùng tên trên hai máy là cùng network.” | **Sai** | Bridge không tự trải qua nhiều daemons |
| “Named volume cùng tên trên hai hosts tự có cùng dữ liệu.” | **Sai** | Local volumes độc lập nếu không có storage replication |
| “`restart: always` có thể hồi sinh container trên node khác.” | **Sai** | Chính sách restart của Engine tại host hiện có |
| “Docker healthcheck unhealthy tự đóng cổng publish.” | **Sai** | Cần gateway/orchestrator dùng readiness policy |
| “`depends_on` giúp dependency luôn healthy trọn vòng đời.” | **Sai** | Chủ yếu là điều kiện khởi động |
| “`up --wait` tương đương load balancer HA.” | **Sai** | Chỉ đợi trạng thái lúc triển khai |
| “`expose: 8000` tự mở port trên host.” | **Sai** | Chỉ mô tả cổng container, không publish |
| “DNS có nhiều A records thì HTTP load balancing luôn công bằng và khỏe.” | **Sai** | Cần discovery, health, connection/timeout policy |
| “Scale hai PostgreSQL containers ghi cùng local volume là DB HA.” | **Sai và nguy hiểm** | Có rủi ro corruption, thiếu replication/leader control |
| “Có Kubernetes nghĩa mọi ứng dụng tự HA.” | **Sai** | Ứng dụng, data, ingress và zones vẫn cần thiết kế |
| “`docker stack deploy` và `docker compose up` hỗ trợ mọi key giống nhau.” | **Sai** | Khác workflow/backend/compatibility |
| “Multi-host HA không cần capacity dự phòng.” | **Sai** | Node còn lại phải đủ năng lực chịu tải |
| “Backup và replica đồng nghĩa.” | **Sai** | Replica phục vụ continuity; backup phục vụ khôi phục theo RPO |
| “Không có downtime khi thử một container exit nghĩa host failover đã đạt.” | **Sai** | Chỉ chứng minh một kịch bản lỗi phạm vi nhỏ |
| “Compose single-host vô dụng trong production.” | **Sai** | Vẫn phù hợp khi rủi ro/RTO cho phép và vận hành tốt |

## 23. Bài tập và câu hỏi tự kiểm tra

**Bài 1 – Ba replica, một máy.** API được scale lên ba containers bằng `docker compose up -d --scale api=3`, tất cả ở VM A. Khi VM A mất điện, dịch vụ còn đáp ứng request được không? Cần thay đổi những thành phần nào để đáp ứng lỗi cấp host?

**Bài 2 – Health.** Container API bị đánh dấu `unhealthy` nhưng process vẫn running và port vẫn publish. Tại sao Compose không tự rút port? Gateway cần được cấu hình ra sao?

**Bài 3 – Bridge hai máy.** Host A và B cùng có network tên `back_net`, container service `api` cũng cùng tên. Tại sao hai container không tự truy cập nhau bằng DNS service name? Những loại giải pháp nào có thể nối chúng?

**Bài 4 – Restart.** `restart: unless-stopped` giúp gì khi process API crash? Điều gì xảy ra nếu cả host hỏng ổ đĩa và không thể boot? Phân biệt recovery tại host với failover sang host khác.

**Bài 5 – Data.** Một database PostgreSQL đang dùng local named volume `dbdata` ở host A. Bạn mang cùng file Compose sang host B. Dữ liệu DB có tự có ở B không? Nên làm gì nếu RPO gần bằng 0 là yêu cầu bắt buộc?

**Bài 6 – Port scale.** Service có `ports: ["18080:8080"]`. Vì sao scale hai replica trên cùng host có thể lỗi? Đề xuất thiết kế proxy/ingress phù hợp.

**Bài 7 – Deploy field.** File Compose có `deploy.replicas: 3` và `deploy.placement.constraints`. Tại sao điều đó chưa chứng minh workload được đặt trên ba nodes? Bạn kiểm tra ở đâu?

**Bài 8 – Failover app và DB.** API trên hai hosts nhưng cùng kết nối tới một PostgreSQL không có replication. Thành phần nào vẫn là single point of failure? Vì sao API HA không đồng nghĩa toàn dịch vụ HA?

**Bài 9 – RTO/RPO.** Dịch vụ cho phép gián đoạn tối đa 5 phút và mất dữ liệu tối đa 1 phút. Bạn cần đo kiểm chứng những quy trình nào ngoài `docker compose ps`?

**Bài 10 – Compose trên nhiều VM.** Team chạy `docker --context a compose up -d` và `docker --context b compose up -d`. Tại sao vẫn phải quản trị release consistency, ingress, secrets, monitoring và storage riêng?

**Bài 11 – Rollout.** Team cập nhật image bằng `docker compose up -d --build` khi có hai replicas trên một host. Có thể bảo đảm zero-downtime không? Nêu ít nhất bốn yếu tố phải kiểm tra.

**Bài 12 – Lab.** Trong bài thực hành, một replica API bị stop nhưng probe vẫn gọi HTTP 200. Điều gì đã được chứng minh, và điều gì **chưa** được chứng minh về HA?

**Bài 13 – Chọn nền tảng.** Một service nội bộ chấp nhận downtime vài giờ khi host gặp sự cố và có backup mỗi ngày. Một dịch vụ thanh toán yêu cầu chịu lỗi một availability zone. Cùng dùng Compose single-host có phù hợp cho cả hai không? Vì sao?

**Bài 14 – Security.** Tổ chức mở Docker TCP socket của mọi host cho một automation không xác thực để tự reschedule containers. Rủi ro nào phát sinh và cách kiểm soát tốt hơn?

### Đáp án định hướng

1. Không. Mất VM A là mất cả ba. Cần replicas ở host khác, gateway/health-aware routing, scheduler hoặc quy trình failover, external state/backup và capacity dự phòng.
2. Docker health status không tự chặn published port. Gateway hoặc orchestrator cần đọc readiness/active checks rồi loại endpoint lỗi khỏi pool.
3. Bridge/DNS local theo daemon. Dùng overlay/platform multi-host hoặc service discovery + routing/ingress được thiết kế.
4. Restart policy có thể khởi động lại process/container trên host theo điều kiện, không chuyển nó sang host B; host hỏng cần node khác hoặc recovery plan.
5. Không. Volume cùng tên ở B không tự có dữ liệu A. Cần replication/HA DB đúng công nghệ, test failover và đồng bộ dữ liệu theo RPO, cùng backup độc lập.
6. Hai containers tranh cùng địa chỉ/cổng host. Dùng reverse proxy publish một cổng trước replicas hoặc cơ chế ingress phù hợp.
7. Compose local không tự có cluster placement. Kiểm tra backend orchestrator thực tế, node placements, runtime replicas và support của các trường `deploy`.
8. PostgreSQL đơn lẻ là điểm lỗi chung. Phải thiết kế database HA, storage, backups và service recovery riêng.
9. Đo phát hiện lỗi, promotion/route switching, thời gian phục hồi thực, dữ liệu commit gần thời điểm lỗi, restore/replication lag và integrity.
10. Mỗi context là một daemon; các deployment không tự thành cluster. Phải có lớp điều phối, routing, storage/security/observability ngoài Compose.
11. Không bảo đảm. Cần readiness, gateway endpoint removal, connection draining, rollout concurrency, giữ đủ replicas và rollback/test.
12. Chứng minh một replica có thể phục vụ khi replica kia dừng trên cùng daemon; chưa chứng minh host/network/storage failover hay HA DB/ingress.
13. Có thể phù hợp cho service chấp nhận khôi phục thủ công, không phù hợp nếu yêu cầu chịu lỗi zone mà không có multi-zone design và orchestration.
14. Docker socket/API có đặc quyền quản trị rất cao; cần xác thực TLS/SSH/identity, hạn chế quyền/network, audit và nền tảng orchestrator được vận hành an toàn.

## Tài liệu tham khảo

- [Docker Docs – Compose overview](https://docs.docker.com/compose/): mục đích và phạm vi Docker Compose.
- [Docker Docs – Compose in production](https://docs.docker.com/compose/how-tos/production/): vận hành Compose, config và các lựa chọn triển khai.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): create/recreate/scale/wait và các flags liên quan.
- [Docker Docs – Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies của Docker Engine.
- [Docker Docs – Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): phạm vi user-defined bridge.
- [Docker Docs – Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): mạng đa host khi có hạ tầng phù hợp.
- [Docker Docs – Swarm mode services](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): service desired state và scheduling.
- [Docker Docs – Deploy a stack to a Swarm](https://docs.docker.com/engine/swarm/stack-deploy/): workflow stack deploy, lưu ý compatibility.
- [Docker Compose Specification – Deploy](https://docs.docker.com/reference/compose-file/deploy/): `deploy` và phạm vi hỗ trợ theo implementation.

## Kết luận

**Docker Compose rất hữu ích để mô tả và vận hành nhiều container trên một Docker Engine, nhưng bản thân nó không phải hệ thống điều phối cluster nhiều máy.** `--scale` có thể tạo nhiều replicas trên cùng host; `restart` policy có thể giúp phục hồi process; `healthcheck` và `up --wait` cung cấp tín hiệu và điều kiện khởi động. **Không cơ chế nào trong số đó tự loại bỏ sự cố toàn host, tự replicate local volume hoặc tự phân phối container qua nhiều nodes.**

Muốn đạt HA có ý nghĩa, phải xác định mục tiêu SLO/RTO/RPO và failure domain, rồi thiết kế đầy đủ **nhiều nơi chạy, ingress/load balancing, readiness, scheduler/desired-state reconciliation, data replication/backup, capacity dự phòng và kiểm thử khôi phục**. Docker Swarm, Kubernetes hoặc managed platform có thể cung cấp một phần những năng lực này, nhưng ứng dụng và dữ liệu vẫn cần kiến trúc phù hợp.

Với yêu cầu đơn giản, Compose single-host cùng backup, giám sát và runbook có thể là lựa chọn kinh tế, dễ bảo trì. Với yêu cầu **chịu lỗi một máy hoặc một zone**, cần kiến trúc nhiều failure domains và kiểm chứng failover thực tế thay vì chỉ đếm số container đang chạy.
