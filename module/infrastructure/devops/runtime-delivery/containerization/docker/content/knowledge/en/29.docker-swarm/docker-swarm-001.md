# Swarm mode và ranh giới với việc chạy container trên một máy

Khi chạy `docker run -d nginx` trên một Docker Engine, bạn yêu cầu **một máy** tạo **một container**. Nếu container đó thoát, bạn có thể cấu hình restart policy để daemon khởi động lại nó; nếu cả máy hỏng, Docker Engine trên máy đó không thể tự chuyển workload sang một máy khác. Khi triển khai `docker service create --replicas 3 ...` trong **Docker Swarm mode**, bạn lại mô tả một **service có trạng thái mong muốn** gồm ba bản chạy, còn một hoặc nhiều **manager** quyết định đặt các **task** trên những **node** khả dụng và tạo task thay thế khi phát hiện sai lệch.

Hai thao tác trên đều sử dụng image và Linux containers, nhưng khác nhau về **đối tượng quản lý**, **phạm vi máy**, **mặt phẳng điều phối**, **cách khôi phục** và **đường mạng**. Một Swarm **chỉ có một node** vẫn học được scheduler, services và tasks, song **không biến một host thành hệ thống high availability**. Ngược lại, một nhóm máy chỉ chạy `docker run` riêng lẻ **không tự động trở thành Swarm**.

Bài thuộc chương **Docker Swarm** của mô-đun `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` — học Docker Engine, images, containers, mạng, volumes, Dockerfile/BuildKit/Compose, kiểm soát tài nguyên và bảo mật khi triển khai. Chủ đề trực tiếp là **Swarm mode và ranh giới với việc chạy container trên một máy**, nên trọng tâm là nền tảng tư duy và cách đối chiếu thực tế, không đi sâu thành tài liệu quản trị cluster production trọn vẹn.

**Sau bài học, bạn có thể:**

- Giải thích `node`, `manager`, `worker`, `service`, `task`, `replica`, `desired state` và phân biệt chúng với container thông thường.
- So sánh `docker run`, `docker compose up`, `docker service create` và `docker stack deploy` theo phạm vi và trách nhiệm quản lý.
- Giải thích Swarm manager dùng Raft/quorum để quản lý trạng thái cluster và scheduler dùng tài nguyên/constraints để chọn node.
- Phân biệt replicated/global services, task replacement, service updates/rollback và khả năng phục hồi theo số node.
- Nêu đúng giới hạn multi-host overlay, ingress routing mesh, DNS service discovery, secrets, volumes và external load balancer.
- Thực hành trên **VM Docker Engine riêng** khi được phép, không nhầm single-node Swarm với HA, và kiểm chứng bằng `docker node/service/task` thay vì chỉ `docker ps`.

> **Lưu ý an toàn:** `docker swarm init`, `docker swarm leave`, join tokens, node drain và service deployment **thay đổi trạng thái Docker Engine/cluster thật**. Không thực hiện các lệnh thay đổi Swarm trên production, runner dùng chung hoặc máy chưa xác định owner. Các lab tạo/tháo Swarm chỉ dành cho **VM riêng, không có workload quan trọng và có quyền quản trị**; người học vẫn có thể hoàn thành phần khái niệm và lệnh đọc-only mà không tạo cluster.

## 1. Swarm mode là gì?

**Docker Swarm mode** là tính năng điều phối cluster **tích hợp trong Docker Engine** để gom **một hoặc nhiều Docker daemon** thành một Swarm và quản lý **services** qua một trạng thái mong muốn. Docker cung cấp CLI/API cho cluster membership, scheduling, service replication, rolling updates, overlay networking, service discovery và bảo mật giao tiếp giữa các node.

Trong Docker Docs hiện hành, Swarm mode được mô tả là tính năng cho **production runtime có chủ đích dùng Swarm**. Nếu chỉ muốn chạy một ứng dụng nhiều container để phát triển hoặc triển khai trên **một host** mà không cần Swarm, Docker khuyên dùng **Docker Compose**. Swarm mode khác **Classic Swarm** cũ, vốn không còn được phát triển tích cực.

### 1.1. Thuật ngữ quan trọng

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Docker Engine** | Daemon/CLI/API quản lý containers, images, networks, volumes trên một máy | Một `dockerd` chạy trên VM Linux |
| **Node** | Máy vật lý hoặc VM chạy Docker Engine và tham gia Swarm | `manager1`, `worker2` |
| **Swarm** | Cluster gồm một hoặc nhiều nodes, được manager điều phối | 3 managers + 4 workers |
| **Manager** | Node quản lý cluster state, nhận lệnh service và lập lịch tasks | `docker service create` trên manager |
| **Worker** | Node nhận và thực thi tasks được managers giao | Worker chứa container của service |
| **Service** | Khai báo về workload mong muốn: image, command, replicas, network, limits, update policy... | `web` cần 3 bản chạy |
| **Task** | Đơn vị scheduling của một service, được giao đến một node và chạy một container | `web.1` trên `worker2` |
| **Replica** | Một vị trí bản chạy trong replicated service | `web` với `replicas=3` |
| **Desired state** | Trạng thái người vận hành yêu cầu | “Luôn cần 3 tasks `RUNNING`” |
| **Actual state** | Trạng thái scheduler/worker quan sát được | Chỉ có 2 tasks đang chạy |
| **Reconciliation** | Manager cố đưa actual state về desired state bằng tạo/thay tasks | Tạo task mới khi task cũ fail |
| **Stack** | Nhóm services/networks/volumes/configs/secrets được triển khai bằng `docker stack` | Stack `shop` gồm API và cache |

**Một task không phải container “có thể di chuyển”.** Khi task được gán cho một node, nó chạy trên node đó hoặc kết thúc/thất bại; nếu cần thay, Swarm **tạo task mới** có thể chạy trên node khác. Container của task cũ **không được live-migrate** cùng memory/process state sang node mới.

### 1.2. Kiến trúc hai cấp

```mermaid
flowchart TB
    OP["Operator / CI<br/>docker service / docker stack"] --> M1
    subgraph SWARM["Docker Swarm cluster"]
      subgraph CONTROL["Manager nodes — control plane"]
        M1["Manager 1 / Leader"]
        M2["Manager 2 / Reachable"]
        M3["Manager 3 / Reachable"]
        M1 <-->|Raft| M2
        M2 <-->|Raft| M3
        M1 <-->|Raft| M3
      end
      M1 --> W1["Worker 1<br/>task web.1"]
      M1 --> W2["Worker 2<br/>task web.2"]
      M1 --> W3["Worker 3<br/>task web.3"]
    end
    CLIENT["External client"] --> LB["Ingress / load balancer"]
    LB --> W1
    LB --> W2
    LB --> W3
```

Sơ đồ có **3 managers/3 workers** để minh họa; số nodes, nhiệm vụ và đường network thực có thể khác. **Manager mặc định cũng có thể thực hiện tasks như worker** nếu availability đang `Active`; manager không nhất thiết là máy chỉ quản lý. Trong cluster lớn, có thể `Drain` managers để hạn chế workloads làm cạn tài nguyên ảnh hưởng Raft, nhưng cần có workers khác đủ sức chạy tasks.

## 2. Ranh giới với `docker run` trên một host

Ví dụ một Docker Engine:

```bash
docker run -d --name web1 \
  --restart unless-stopped \
  nginx:stable-alpine
```

Lệnh này tạo **một container cụ thể** trên daemon hiện tại. Nếu muốn ba containers, bạn cần ba lần tạo container hoặc dùng Compose service scale trên host; Docker Engine đơn lẻ không biến chúng thành một cluster đa host.

Ví dụ trong Swarm đã được init trên manager:

```bash
docker service create \
  --name web \
  --replicas 3 \
  nginx:stable-alpine
```

Lệnh này tạo một **service spec** trong cluster. Manager lập lịch các task chạy containers dựa vào các nodes khả dụng. Swarm cố duy trì ba running tasks, nhưng **không bảo đảm cả ba chạy thành công** nếu image không pull được, placement constraints không thỏa hoặc không đủ tài nguyên.

**Hai ví dụ trên là cú pháp giải thích, không nên chạy nguyên văn trên Docker host có containers/services cùng tên.** `nginx:stable-alpine` là tag động để demo; với môi trường release nên chọn image từ nguồn tin cậy và pin digest/kiểm soát cập nhật.

### 2.1. Bảng so sánh trọng tâm

| Góc nhìn | `docker run` | `docker compose up` | Swarm `docker service` / `docker stack` |
| --- | --- | --- | --- |
| Phạm vi | Container trên một Docker Engine | Project gồm nhiều containers trên Engine được chọn | Services/tasks của một hoặc nhiều Engines trong Swarm |
| Đơn vị khai báo | Container | Compose service/project | Swarm service + task template |
| Ai chọn node? | Người dùng chọn daemon/context | Docker Engine được Compose kết nối | Swarm manager scheduler |
| Replicas | Tạo nhiều containers thủ công | `--scale` trên host; phụ thuộc Compose config | Replicated/global service desired state |
| Khi container chết | Restart policy hoặc công cụ khác | Engine restart policy/Compose management | Orchestrator tạo replacement task theo service policy |
| Khi cả host mất | Không có host khác trong phạm vi | Không tự điều phối sang host khác | Có thể schedule tasks ở nodes khác **nếu cluster còn quorum/resources** |
| Mạng nội bộ | Bridge/user-defined networks cục bộ | Networks của Compose project | Overlay multi-host, service discovery, routing mesh |
| Truy cập ứng dụng | Publish port theo host mapping | `ports` theo host | Ingress routing mesh hoặc `mode=host` theo service |
| Thay đổi image/config | Recreate/update container | `compose up`/recreate | Service rolling update/rollback |
| Dữ liệu | Volumes/bind mounts trên host | Volumes của project/host | Volumes cần kiến trúc multi-node; **không tự replicate data** |
| Trạng thái cluster | Không có Raft/quorum | Không có Raft/quorum | Manager Raft state và quorum |
| Mục tiêu | Chạy/test một container | Dev và deploy project một host | Điều phối workloads có chủ đích trong cluster |

**Không đánh đồng Docker Compose với Docker Swarm.** Compose có thể khai báo `deploy:`, nhưng `docker compose up` vẫn là workflow của Compose trên Engine đã chọn. `docker stack deploy` dùng Swarm orchestrator và **không hỗ trợ mọi trường hợp của Compose Specification hiện đại**; phần stack sẽ so sánh riêng.

### 2.2. Một Docker Engine đã bật Swarm vẫn chạy được standalone container

`docker swarm init` làm Engine tham gia Swarm, nhưng không bắt buộc **mọi container về sau** đều là Swarm task. Trên cùng node:

```bash
# Standalone container, không là task của service:
docker run --rm alpine:3.23 echo standalone

# Chỉ có trên manager của Swarm đang hoạt động:
docker service ls
```

Vì vậy, thấy `Swarm: active` trong `docker info` **không có nghĩa một container do `docker run` tạo ra được scheduler/replicas/rolling update của Swarm quản lý**.

### 2.3. Khi nào không cần Swarm?

Nếu bạn có một VM chạy API + database + Redis cho môi trường nhỏ, Compose có thể đủ để mô tả cấu hình/volumes/networks, miễn là rủi ro **single-host failure** được chấp nhận và có backup/monitoring. Nếu yêu cầu chạy replicas **trên nhiều hosts**, update phân tán hoặc quản lý placement, Swarm là một lựa chọn phù hợp khi được tổ chức chấp thuận và vận hành đúng. Nếu môi trường triển khai đã dùng Kubernetes, không cần thêm Swarm chỉ để “có orchestrator”; chọn hệ thống phù hợp nền tảng đang vận hành.

## 3. Manager và worker: vai trò khác nhau

### 3.1. Manager làm gì?

Manager nodes đảm nhiệm:

1. **Cluster membership:** biết nodes nào tham gia, trạng thái và role.
2. **Raft consensus:** duy trì một cluster state nhất quán giữa managers.
3. **Scheduler:** quyết định đặt tasks lên nodes thỏa constraints/resources.
4. **Reconciliation:** tạo/thay tasks để tiến tới desired state của services.
5. **Swarm management API:** nhận lệnh `docker node`, `docker service` và `docker stack`.

Các lệnh quản lý cluster phải được thực hiện qua **manager node** hoặc Docker context trỏ manager; worker không đóng vai trò xử lý các thao tác quản trị Swarm đó.

### 3.2. Worker làm gì?

Worker nodes nhận task assignments và chạy container tasks. Worker không tham gia Raft cluster state và không tự quyết định desired service placement. Worker vẫn chạy Docker Engine và có thể chạy standalone containers **riêng trên chính node** nếu người vận hành có quyền, nhưng những containers đó không vì thế trở thành Swarm services.

### 3.3. Manager cũng có thể là worker

Khi tạo Swarm một node, node đó là **manager** và mặc định **Active**, nên scheduler có thể đặt service tasks lên nó. Trong cluster production, việc chạy workload nặng trên managers có thể gây thiếu CPU/RAM/IO làm chậm Raft hoặc mất quorum. Docker hỗ trợ `node availability=Drain` để không đặt task mới lên node và chuyển tasks cũ sang nodes đủ điều kiện.

**Bẫy một-node:** nếu chỉ có một manager và bạn đặt nó ở `Drain`, replicated service sẽ không có nơi chạy. Không thực hành `docker node update --availability drain` trong single-node lab trừ khi mục tiêu chính là quan sát Pending và đã chuẩn bị cách phục hồi.

## 4. Raft quorum: ranh giới của độ sẵn sàng điều phối

Managers dùng **Raft consensus** để thống nhất cluster state. Để ghi/duy trì quyết định quản trị khi các manager thất bại, cần đa số manager nodes còn giao tiếp được, gọi là **quorum**.

\[
\operatorname{quorum}(N)=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

| Số manager nodes (N) | Cần quorum | Số managers có thể mất mà vẫn còn quorum |
| --- | --- | --- |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Docker khuyến nghị **số managers lẻ** cho hiệu quả chịu lỗi; ví dụ 3 managers thường tốt hơn 2 hoặc 4 nếu cùng mục tiêu chịu một manager lỗi. Không tăng managers vô hạn vì consensus tạo thêm network/quorum overhead; tài liệu Docker khuyến nghị tối đa khoảng **7 managers**.

### 4.1. Khi mất quorum

- Những **task đã chạy** trên workers có thể tiếp tục phục vụ nếu process/network/dependencies còn.
- Swarm **không thể thực hiện quản trị và lập lịch bình thường**: thêm node, scale, update, thay/schedule task trong khi không có quorum.
- Không thể kết luận cluster đang **high availability** chỉ vì containers cũ vẫn chạy.
- Sau khi quorum phục hồi, scheduler mới có thể tiếp tục reconciliation theo điều kiện.

**Single-manager Swarm** có quorum 1/1 khi manager còn sống. Nếu node đó mất, **không có manager khác để thay thế**; tất cả workload cũng có thể mất nếu cả host mất. Single-node Swarm là môi trường học API/control-plane, **không phải kiến trúc chịu lỗi host**.

### 4.2. Phân biệt lỗi manager với lỗi worker

Giả sử có **3 managers + 3 workers**, service web muốn chạy 3 replicas:

- **Một worker mất**, manager quorum còn: scheduler có thể tạo replacement task trên workers khác đủ resources/constraints. Nếu data gắn local disk node cũ, replacement **không tự có dữ liệu cũ**.
- **Một manager mất**, còn 2/3 quorum: managers còn lại có thể bầu leader mới, điều phối tiếp; các tasks hiện có có thể vẫn phục vụ trong quá trình này.
- **Hai managers mất**, còn 1/3: không còn quorum; tasks hiện có có thể chạy nhưng không có khả năng self-heal/scheduling đầy đủ tới khi phục hồi quorum.
- **Cả host chứa database mất** mà dữ liệu chỉ ở local volume: dù manager quorum còn, replacement container trên node khác không tự phục hồi database.

### 4.3. Quorum không đồng nghĩa số replicas của service

**3 manager nodes** là số thành viên Raft; **3 replicas web** là số task mong muốn. Đây là **hai hệ đếm độc lập**. Một cluster có 3 managers vẫn có thể chạy 1, 10 hoặc 100 replicas (tùy resources); ngược lại, single-node cluster có thể chạy 3 replicas **trên cùng một host** mà không có HA khi host fail.

## 5. Service, task và container: một chuỗi không được nhầm

Giả sử một manager nhận:

```bash
# Chỉ ví dụ; không chạy trên manager production:
docker service create --name demo --replicas 3 nginx:stable-alpine
```

Swarm lưu **service spec** với desired replicas bằng 3. Manager scheduler tạo tasks như `demo.1`, `demo.2`, `demo.3`, chọn nodes, và mỗi task chạy một **container** nếu đủ điều kiện.

```mermaid
flowchart TD
    S["Service: demo<br/>desired replicas=3"] --> T1["Task demo.1<br/>node A"]
    S --> T2["Task demo.2<br/>node B"]
    S --> T3["Task demo.3<br/>node C"]
    T1 --> C1["Container ID 1"]
    T2 --> C2["Container ID 2"]
    T3 --> C3["Container ID 3"]
    C2 --> X["Container/task thất bại"]
    X --> T2B["Manager tạo replacement task<br/>có task ID mới"]
    T2B --> C2B["Container ID mới<br/>có thể trên node khác"]
```

### 5.1. Task là đơn vị scheduling có vòng đời một chiều

Theo Docker Docs, task có trạng thái như `NEW`, `PENDING`, `ASSIGNED`, `PREPARING`, `STARTING`, `RUNNING`, `COMPLETE`, `FAILED`, `SHUTDOWN` hoặc `REJECTED`. Task không được “đưa từ FAILED về RUNNING” để tái dùng nguyên phiên; orchestrator có thể tạo **task mới** theo service policy.

Lệnh quan sát trên manager:

```bash
docker service ls
docker service ps demo
docker service ps --no-trunc demo
docker service inspect --pretty demo
```

`docker service ls` cho biết service và số replicas đang chạy/desired, trong khi `docker service ps` cho thấy lịch sử **tasks**, node đích, desired/current state và lỗi. `docker ps` trên **một node** chỉ thấy containers hiện ở node đó, không phải mọi containers/tasks của cluster.

### 5.2. Reconciliation không đồng nghĩa restart đúng container cũ

Nếu task chết, manager có thể tạo task khác theo desired state và restart policy của service; việc đó **khác** `docker restart <container>` trên host. Không nên sửa/xóa container task trực tiếp bằng `docker rm -f` để “quản lý service”; scheduler có thể tạo lại task, và các thay đổi thủ công không nằm trong service spec.

**Thực hành đúng:** thay đổi **service desired state** qua `docker service update`/`scale`, hoặc định nghĩa stack và `docker stack deploy`, rồi quan sát tác động trên tasks.

### 5.3. Khi desired state và actual state khác nhau

| Desired | Actual | Cách hiểu |
| --- | --- | --- |
| 3 replicas | 3 running | Đạt số lượng đang chạy; **chưa chứng minh app healthy** |
| 3 replicas | 2 running, 1 pending | Thiếu resource/constraint/image/network hoặc node phù hợp |
| 3 replicas | 0 running | Service chưa triển khai được hoặc cluster/app có sự cố |
| 1 replica | 1 running trên một node | Không có dự phòng instance nếu node đó fail |
| 3 replicas | 3 running cùng một node | Có process redundancy, **không có host redundancy** |

**Không coi `3/3` tự động là SLA đạt**: requests, latency, data consistency và downstream services vẫn có thể lỗi. Service-level health checks và external monitoring là phần bổ sung.

## 6. Replicated và global services

Swarm có hai kiểu deployment phổ biến:

| Kiểu | Định nghĩa desired state | Ví dụ | Điều cần nhớ |
| --- | --- | --- | --- |
| **Replicated** | Một số lượng tasks cố định do người vận hành yêu cầu | 3 web replicas | Scheduler tự chọn nodes phù hợp; không bắt buộc 3 nodes khác nhau |
| **Global** | Một task trên **mỗi node phù hợp** với constraints/availability | Monitoring/host log agent | Số task thay đổi theo số nodes đủ điều kiện |

### 6.1. Replicated service

```bash
# Chỉ chạy trên Swarm lab, không chạy trên manager production:
docker service create \
  --name demo-api \
  --replicas 3 \
  nginx:stable-alpine
```

`--replicas 3` không đồng nghĩa autoscaling theo CPU. Nếu traffic tăng mà desired state vẫn 3, Swarm không tự tăng lên 4 chỉ vì CPU cao; phải có người/automation cập nhật service.

### 6.2. Global service

```bash
# Mẫu minh họa; không chạy trên cluster có workload thật:
docker service create \
  --name demo-agent \
  --mode global \
  alpine:3.23 sh -c 'while :; do sleep 3600; done'
```

Nếu Swarm có ba nodes `Active` đủ điều kiện, global service có thể có ba tasks, một mỗi node. Nếu manager được `Drain` thì nó không nhận task. Nếu node mới join, scheduler sẽ bố trí một task mới trên node đó khi có quyền/tài nguyên phù hợp.

**Không kỳ vọng một global service có ba replicas trên single-node Swarm**. Nó chỉ có một node đủ điều kiện, nên thường có một task.

### 6.3. Scheduling dùng constraints và resources

Ví dụ:

```bash
# Chỉ ví dụ: yêu cầu node có label đã đặt trước.
docker service create \
  --name reports \
  --constraint 'node.labels.role==reports' \
  --limit-memory 256m \
  --reserve-memory 128m \
  nginx:stable-alpine
```

`constraint` là **điều kiện bắt buộc**; nếu không node nào có label `role=reports`, task có thể ở `Pending`. `reservation` giúp scheduler xét tài nguyên khi đặt task, còn `limit` giới hạn runtime theo khả năng hệ thống. Labels thể hiện metadata do người quản trị node đặt, **không tự chứng minh node thực sự đạt một yêu cầu bảo mật/địa lý**.

**Placement preference** kiểu `spread=node.labels.zone` giúp phân tán tương đối theo labels, nhưng không bảo đảm mọi replica sẽ sống sót trước mọi kiểu failure. Với dịch vụ quan trọng, kiểm tra **task placement thực tế** và fault domains.

## 7. Nodes: trạng thái và availability

`docker node ls` trên manager hiển thị tình trạng nodes và manager status. Cần phân biệt:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `STATUS` | `Ready` / `Down` | Tình trạng node được Swarm quan sát |
| `AVAILABILITY` | `Active` | Scheduler có thể đặt tasks mới |
| `AVAILABILITY` | `Pause` | Không nhận tasks mới, tasks đang chạy có thể tiếp tục |
| `AVAILABILITY` | `Drain` | Ngăn task mới, Swarm dừng/chuyển tasks hiện có theo khả năng |
| `MANAGER STATUS` | `Leader` / `Reachable` | Node tham gia Raft, leader hoặc manager follower |

### 7.1. Drain không di chuyển filesystem

Giả sử một worker chứa web task và local named volume `app-data`. Nếu worker bị drain:

- Scheduler có thể thay task bằng task mới ở node khác.
- **Named volume của Docker local driver không tự theo task đi sang node đó**.
- Task mới có thể gắn một local volume cùng tên **nhưng trống** trên node mới.
- Ứng dụng có thể khởi động thành công nhưng **thiếu state** dù service `1/1`.

**Đừng dùng drain như backup/migration database.** Stateful services cần storage driver hỗ trợ multi-host, replicated database, backup/restore hoặc kiến trúc stateful scheduling cụ thể.

### 7.2. Node bất khả dụng và leader failover

Worker `Down` không có nghĩa toàn cluster dừng. Nếu còn nodes khác đủ điều kiện và manager quorum khỏe, scheduler có thể thay tasks ở nơi khác. Manager `Down` có thể làm mất quorum nếu số managers còn không đạt đa số; khi đó running tasks có thể tiếp tục nhưng thao tác quản lý/scheduling bị hạn chế.

**Một node không phải một replica.** Một node có thể chứa nhiều task containers; một service replica là một task, không phải một node; manager node là vai trò điều phối, không phải một container.

## 8. Swarm networking: overlay, service DNS và routing mesh

Một container ở host A và container ở host B không thể dựa vào **bridge network mặc định của từng host** để có cùng network L2/container DNS. Swarm hỗ trợ **overlay networks** để kết nối tasks giữa các Docker Engines tham gia cluster, và cung cấp **service discovery** để các tasks gọi nhau bằng service name.

### 8.1. Những mạng hay gặp

| Network | Driver/tầng | Vai trò |
| --- | --- | --- |
| `bridge` / user-defined bridge | Host-local | Containers ở cùng một Docker Engine |
| User-defined `overlay` | Multi-host Swarm | Services/tasks giữa nodes có thể giao tiếp |
| `ingress` | Special overlay | Routing mesh cho published service ports |
| `docker_gwbridge` | Local bridge | Gateway nối overlay với network stack của từng host |

Tạo overlay network cần Swarm hoạt động và quyền thích hợp:

```bash
# Chỉ trong Swarm lab thuộc sở hữu của bạn.
docker network create --driver overlay sw001-app-net
```

**Không nhầm:** overlay giúp **kết nối mạng**, không tự **sao chép volume**, đồng bộ database, bảo đảm app protocol hay cung cấp TLS cho mọi ứng dụng.

### 8.2. Service discovery nội bộ

Swarm cung cấp DNS nội bộ cho service names; task của service có thể phân giải `api`, `db` qua network chung. Mặc định, VIP load balancing có thể làm DNS trả **virtual IP**; chế độ DNS round-robin (`dnsrr`) là lựa chọn khác theo service endpoint configuration và có giới hạn khi dùng ingress publish.

```text
Task web.1 ở node A
       |
       +--> DNS "api" trên overlay network
                     |
                     v
                Service VIP
                     |
            +--------+--------+
            |                 |
         api.1              api.2
         node B             node C
```

Service name chỉ được giải quyết trong network/scope phù hợp; không coi đây là một public DNS domain hoặc service mesh đầy đủ.

### 8.3. Routing mesh: published port có mặt trên nodes

Theo Docker Docs, khi Swarm service publish port theo chế độ **ingress** mặc định, **bất kỳ node nào** trong Swarm có thể nhận kết nối trên published port rồi chuyển tới task đang chạy, **kể cả node nhận không đặt task đó**.

```mermaid
flowchart LR
    C["Client"] --> NA["Node A : 8080<br/>không có web task"]
    NA --> IN["Ingress routing mesh"]
    IN --> NB["Node B<br/>web.1 : 80"]
    IN --> NC["Node C<br/>web.2 : 80"]
```

Ví dụ cú pháp service:

```bash
# MINH HỌA — có thể publish trên mọi node, không chạy trên host chia sẻ:
docker service create \
  --name public-web \
  --replicas 2 \
  --publish published=8080,target=80,protocol=tcp \
  nginx:stable-alpine
```

**Cảnh báo exposure:** Swarm published ingress port thường được nhận trên **mọi node IP/interface phù hợp**, không giống cách bind `127.0.0.1:8080:80` quen thuộc ở `docker run`/Compose. Chỉ publish khi có firewall/access control, node network và authorization phù hợp; **không dùng lab publish port trên máy public/chung**.

### 8.4. Publish `mode=host` khác ingress

Swarm cho phép bypass routing mesh để task trực tiếp dùng published port trên node thực thi:

```bash
# CHỈ MINH HỌA; đặc biệt cần quản lý port conflicts trên mỗi node.
docker service create \
  --name node-web \
  --mode global \
  --publish published=18080,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

Trong `mode=host`, node **không có task** sẽ **không tự forward** về node khác. Static host port có thể xung đột nếu nhiều replicas của cùng service được đặt trên một node; cân nhắc global mode/constraints hoặc publish dynamic port tùy kiến trúc. External load balancer cần biết những nodes thực sự có tasks.

### 8.5. Cổng Swarm giữa nodes phải có chính sách mạng

Theo Docker Swarm tutorial:

| Cổng/protocol | Mục đích | Phạm vi nên cho phép |
| --- | --- | --- |
| TCP 2377 | Swarm management/cluster join | Những nodes có quyền tham gia/quản trị, không public Internet |
| TCP/UDP 7946 | Node/container network discovery | Mạng tin cậy giữa Swarm nodes |
| UDP 4789 (mặc định, có thể đổi) | VXLAN overlay data path | Chỉ giữa Swarm nodes tin cậy |
| IP protocol 50 (ESP) khi dùng encrypted overlay | Giao tiếp IPsec data path | Theo network/security policy được thiết kế |
| Published service ports | Client access | Chỉ client networks hợp lệ |

**Đặc biệt lưu ý UDP 4789:** VXLAN không tự cung cấp authentication; Docker Docs yêu cầu **không mở data path port này ở perimeter firewall tới nguồn không tin cậy**. Swarm **control-plane traffic** sử dụng mutual TLS/encryption, còn **application data-plane overlay traffic** không phải lúc nào cũng được mã hóa mặc định. Nếu cần bảo vệ đường đi untrusted, đánh giá `--opt encrypted`, chi phí performance/MTU và network policy của phiên bản được triển khai.

## 9. Bảo mật Swarm: identity, join tokens, secrets và Raft

Swarm có các cơ chế cluster security tích hợp, nhưng **không bảo đảm tất cả images, applications, Docker API clients và volumes đều an toàn**.

### 9.1. CA, node certificates và mutual TLS

Khi khởi tạo Swarm, Docker tạo **CA** cho cluster theo mặc định và cơ chế cấp/chuyển đổi certificates để nodes xác thực nhau. Giao tiếp **control/management plane** giữa Swarm nodes được xác thực và mã hóa bằng mutual TLS. Điều đó giúp hạn chế node giả mạo khi cluster quản lý services, nhưng **không phải TLS tự động giữa tất cả HTTP APIs bên trong ứng dụng**.

**Cần phân biệt:** Docker API access trên từng node và quyền quản trị host/daemon vẫn là ranh giới mạnh. Người có quyền rootful Docker socket trên manager có thể có quyền tác động tới cluster; join token chỉ là một thành phần của chính sách nhận node, không phải RBAC tinh vi cho mọi service.

### 9.2. Join tokens là credentials

Swarm dùng **worker join token** và **manager join token** để nodes mới tham gia đúng vai trò. Manager join token nhạy cảm hơn vì một node được gia nhập với quyền manager có thể tham gia quản lý cluster.

```bash
# Chỉ xem khi đã được phép quản lý Swarm; output có TOKEN BÍ MẬT:
docker swarm join-token worker
docker swarm join-token manager
```

**Không chạy những lệnh trên chỉ để chụp màn hình/tải log công khai**. Không đưa join token vào Git, ticket công khai, build args, scripts chia sẻ hoặc ảnh tài liệu. Nếu nghi token lộ, quản trị viên cần **rotate token** theo quy trình và kiểm tra nodes đã gia nhập; đổi token **không tự đuổi** nodes đã tham gia hợp lệ trước đó.

### 9.3. Raft state và secrets

Swarm managers lưu cluster state bằng Raft; Docker bảo vệ dữ liệu Raft theo cơ chế mã hóa at rest. Swarm **secrets** được lưu trong Raft log với bảo vệ phù hợp và chỉ phân phối tới nodes đang chạy tasks được cấp quyền dùng secret. Với Linux tasks, secret thường được gắn dưới dạng **file trong in-memory filesystem** (ví dụ `/run/secrets/db_password`).

```yaml
# Chỉ minh họa tư duy cấp secret cho service khi deploy Swarm:
services:
  api:
    image: example/api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    external: true
```

File minh họa không tự tạo secret và image `example/api:1.0` không phải một image lab đã xác minh. Trong Swarm, phải **tạo/đăng ký secret** qua manager hoặc triển khai stack với secret file/nguồn được hỗ trợ, rồi cấp quyền **theo từng service**. Một container/service không được phép dùng secret đó sẽ không tự có file.

**Secret không trở thành environment variable tự động.** Ứng dụng cần đọc file secret hoặc dùng biến cấu hình trỏ tới đường dẫn file. Đặt secret vào `environment:` dưới dạng giá trị gốc có thể làm rò qua metadata/logs; không coi nó tương đương Docker secret.

### 9.4. Docker configs không phải secrets

Swarm `configs` cho phép truyền dữ liệu cấu hình không nhạy cảm đến services. **Không để private keys, passwords hay tokens trong Docker config object chỉ vì nó được mount vào container**; lựa chọn `secrets`/secret manager thích hợp cho dữ liệu nhạy cảm.

### 9.5. Auto-lock, backup Raft và manager recovery

Swarm hỗ trợ **manager auto-lock** để yêu cầu unlock key khi daemon manager khởi động lại theo policy, giảm một số rủi ro khi key Raft at-rest bị truy cập trong trạng thái host tắt. **Auto-lock không ngăn admin có đặc quyền cao trên host hoặc manager đang chạy truy cập dữ liệu qua những kênh được cấp quyền**.

Mất quorum hoặc mất mọi managers không thể giải quyết bằng cách “chạy `docker swarm init` lại cho khỏe” trên host production. Recovery Raft state cần **backup phù hợp và runbook từ Docker Docs**, kiểm soát thời điểm/identity của manager còn lại; các lệnh như `docker swarm init --force-new-cluster` có khả năng **thay đổi topology/cluster identity** và chỉ dành cho quy trình disaster recovery có quyền, không phải lab nhập môn.

### 9.6. Các nguy cơ vẫn còn

- Registry/image bị đầu độc, tag mutable hoặc chạy image với đặc quyền không cần thiết.
- Node manager/worker bị chiếm, Docker API/socket bị lộ, host kernel/runtime CVE.
- Overlay data-plane chưa mã hóa trên network không tin cậy hoặc published ports mở quá rộng.
- Secret được cấp cho service/UID không cần, app lộ secret qua logs/output.
- Volume local của node chứa state cần bảo vệ nhưng không có backup/replication.
- Quorum yếu, managers đặt chung failure domain, thiếu giám sát/certificate lifecycle.

**Security baseline:** giới hạn ai quản lý Swarm, kiểm soát nodes join, tách mạng control/data, review images, non-root processes khi phù hợp, cap drop, network/mount minimization, secrets scoped, backup và monitor.

## 10. `docker compose` và `docker stack` khác mục tiêu

Một file YAML có chữ `services:` không tự quyết định runtime là Compose hay Swarm. **CLI được gọi và backend Engine/Swarm** mới xác định cách thực thi.

### 10.1. `docker compose up`

```bash
# Tạo containers của Compose project trên Docker Engine được chọn:
docker compose up -d
```

Compose đọc model, tạo project networks/volumes/containers và tương tác với Docker Engine. Nó không tự chọn nhiều Swarm nodes chỉ vì Engine đang `Swarm: active`. `docker compose up --scale web=3` có thể tạo ba containers trên **Engine đó**, không phải ba nodes cluster.

### 10.2. `docker stack deploy`

```bash
# Chỉ minh họa; cần Swarm manager và stack file tương thích:
docker stack deploy -c stack.yml shop
```

Stack command nói với Swarm manager tạo/cập nhật một nhóm **services**. Manager schedules tasks lên nodes đáp ứng constraints/resources; khi cần, workers pull image từ registry mà chúng truy cập được.

**Điểm tương thích quan trọng:** Docker Docs cho biết `docker stack deploy` sử dụng **legacy Compose file version 3** theo implementation hỗ trợ của Swarm; **Compose Specification hiện đại không hoàn toàn tương thích**. Vì thế file chạy tốt bằng `docker compose up` có thể bị bỏ qua trường hoặc báo lỗi khi `docker stack deploy`.

| Chủ đề | Compose `up` | Swarm `stack deploy` |
| --- | --- | --- |
| Runtime object | Container/Compose project | Swarm service/tasks/stack |
| `build:` | Compose có thể build local image | **Không build image cho workers**; phải build/push image riêng |
| `deploy.replicas` | Cách triển khai phụ thuộc Compose support/config | Swarm scheduler dùng desired replicas |
| `restart:` | Container restart policy được Compose áp dụng | Swarm dùng `deploy.restart_policy` theo stack model |
| `depends_on` | Compose có hỗ trợ startup ordering/conditions theo spec | Không dựa vào `depends_on` để tạo ordering/health gate trong stack |
| `container_name` | Có thể dùng trên Compose khi không scale xung đột | Không phù hợp với task replicas/stack deployment |
| `ports` | Publish trên Engine/host | Published port có ingress/host mode semantics |
| `secrets` | Có Compose local sources/semantics | Swarm secrets management/permissions |
| `networks` | Bridge/Engine networks của project | Overlay networks cho multi-node services |
| Update | Recreate containers khi Compose áp model | Swarm rolling update/rollback service spec |

**Không ép toàn bộ Compose spec hiện đại vào Stack.** Kiểm tra fields được `docker stack config`/`docker stack deploy` của phiên bản Docker hỗ trợ; xem cảnh báo unsupported options. Chức năng `build` không được stack tự làm cho toàn cluster, nên image cần được build/push có kiểm soát, tốt nhất theo digest.

### 10.3. Vì sao image phải có ở mọi node?

Trên một máy, `docker build -t myapp:local .` rồi `docker run myapp:local` hoạt động vì image nằm trong daemon local. Trong multi-node Swarm, task có thể được đặt trên **worker B** mà image local chỉ nằm trên **manager A**. Worker B không thể tự truy cập image store của A như một filesystem chung.

**Cách làm production:** build ở pipeline tin cậy, push image đến registry cho phép các nodes pull, dùng immutable digest và registry credentials scoped; kiểm tra platform architecture và network reachability của workers. Nếu manager không resolve được image tag thành digest do registry lỗi, service update có thể triển khai phiên bản không nhất quán giữa nodes nếu tag trôi; cần quan sát warning/`service ps` và ưu tiên digest.

### 10.4. Một mẫu stack rút gọn

```yaml
# stack.yml — ví dụ phù hợp phong cách Compose legacy v3
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: rollback
      restart_policy:
        condition: on-failure
      resources:
        limits:
          memory: 128M
    networks:
      - front

networks:
  front:
    driver: overlay
```

Manifest này chỉ minh họa các trường quan trọng, **không có published port** nên không tự mở dịch vụ ra mạng ngoài. Dùng image `nginx:stable-alpine` chỉ để học; release thực cần quản lý tag/digest, healthchecks, secrets và registry policy. `stack deploy` có thể đặt tên service dạng `<stack>_<service>`, như `shop_web`.

**Không coi `failure_action: rollback` là bảo đảm rollback nghiệp vụ an toàn**: một update container thất bại có thể tự rollback service spec, nhưng database migration, external side effects và dữ liệu đã ghi **không tự quay ngược**.

## 11. Swarm có tự làm ứng dụng high availability không?

**Không.** Swarm cung cấp **các cơ chế giúp giảm gián đoạn**: replicas, scheduling, service discovery, routing mesh, rolling updates và manager quorum. Để thật sự có HA, cần xét độc lập:

| Thành phần | Swarm giúp gì? | Còn cần gì? |
| --- | --- | --- |
| Process web crash | Tạo replacement task | Health/readiness đúng, retry, idempotent requests |
| Một worker host down | Có thể schedule ở worker khác | Workers dự phòng, resources, registry access |
| Manager mất | Raft leader failover nếu còn quorum | 3 hoặc 5 managers theo failure domains phù hợp |
| Cả cluster/region hỏng | Không có cluster khác theo mặc định | Disaster recovery, multi-region/cluster strategy |
| Traffic ingress | Routing mesh và service discovery | External LB/health probes, TLS, client/network resilience |
| Database state | Chạy container database | Replication, backup, restore, storage design |
| Local Docker volume | Mount trên node hiện tại | Shared/replicated storage hoặc data rehydration |
| Deploy image sai | Rolling update/rollback service spec | Gates, validation, migration/rollback strategy |
| Security incident | Một số secret/identity controls | Isolation, patching, audit, incident response |

### 11.1. Thí dụ 3 replicas trên một node

```text
Single-node Swarm:
 manager1 (cũng là worker)
    ├── web.1
    ├── web.2
    └── web.3

manager1 bị mất điện
    --> Không còn host chạy 3 replicas
    --> Không còn manager quorum 1/1
    --> Không có tự phục hồi sang node khác
```

Đây là ví dụ rõ nhất cho câu hỏi của bài: **Swarm mode có thể bật trên một máy, nhưng cơ chế phân tán và khả năng chịu lỗi host chỉ có ý nghĩa khi có nhiều failure domains thật và cấu hình đúng**.

### 11.2. Statefulness là biên giới quan trọng

Không dùng `docker service scale db=3` để suy rằng database được replicated. Đó chỉ là **ba container**; nếu chúng cùng ghi một volume không thiết kế concurrent access, có thể làm hỏng dữ liệu. Database replication, clustering, leader election, consistency và storage semantics thuộc giải pháp database/storage riêng.

Swarm điều phối **nơi và khi nào chạy container**; nó không tự quản lý **transaction replication**, schema migrations, backups hoặc khôi phục dữ liệu.

## 12. Dùng Swarm khi nào, và khi nào tiếp tục ở một host?

### Phù hợp cân nhắc Swarm khi

- Có **nhiều Docker Engine hosts** và cần điều phối service replicas/placement.
- Muốn cluster API/CLI trực tiếp trong Docker Engine và chấp nhận đầu tư vào manager quorum, overlay networking, certificates và monitoring.
- Workloads chủ yếu **stateless** hoặc đã có chiến lược lưu trữ/replication phù hợp.
- Có quy trình build/publish images tới registry mà workers truy cập được.
- Đội vận hành có quyền và kỹ năng backup Raft, bảo vệ join tokens, kiểm tra logs/events, perform rolling updates và recovery.

### Compose trên một host thường hợp lý hơn khi

- Môi trường dev/test hoặc một VM duy nhất có mức availability được chấp nhận.
- Cần nhiều services, environment, networks/volumes đơn giản nhưng **không cần cluster scheduler**.
- Chưa có đội vận hành hoặc hạ tầng để quản lý managers/quorum/overlay/security.
- Dữ liệu ứng dụng nằm trên host và không có giải pháp di chuyển/recovery đa host.

**Không biến câu hỏi này thành “Swarm luôn tốt hơn Compose” hay “Swarm đã lỗi thời nên không dùng được”.** Chọn theo yêu cầu thực tế, stack đang có, mức độ bảo trì, khả năng tuyển/đào tạo, sự phụ thuộc hệ sinh thái và mục tiêu HA/security. Docker Docs phân biệt rõ Swarm production có chủ đích và Compose cho trường hợp không cần Swarm.

## 13. Chuẩn bị thực hành: phân biệt lệnh đọc-only với thao tác cluster

Có hai nhóm thực hành:

1. **Quan sát read-only:** phù hợp trên Docker Engine được phép đọc thông tin; không thay đổi cluster.
2. **Lab single-node Swarm:** chỉ trên **Linux VM/host Docker Engine riêng, disposable, không có workloads cần giữ**, có quyền điều hành và có kế hoạch dọn tài nguyên. Lệnh `swarm init`/`leave` làm thay đổi trạng thái cluster, nên tuyệt đối không làm trên shared/production manager hoặc CI runner.

**Điều kiện lab:** Docker Engine Linux containers và CLI, quyền pull `alpine:3.23`, đủ tài nguyên cho tối đa 3 containers nhỏ, network Internet/private registry để pull image nếu cần. Tên service/network `sw001-*` chỉ là tài nguyên ví dụ: kiểm tra trước để tránh đụng tên của người khác.

### 13.1. Xem trạng thái Docker Engine hiện tại

```bash
docker context show
docker version
docker info --format 'SwarmNodeState={{.Swarm.LocalNodeState}}'
docker info --format 'ControlAvailable={{.Swarm.ControlAvailable}}'
```

Kỳ vọng trên Engine chưa bật Swarm là `SwarmNodeState=inactive`. Nếu đã `active`, **không tự rời cluster/force-new-cluster**; đây có thể là một Swarm đang được quản trị. Nếu chỉ cần đọc trên manager đã có, dùng `docker node ls` và `docker service ls` **khi được phép**, không tạo hoặc xóa gì.

### 13.2. Nếu Engine là Swarm manager, quan sát mà không thay đổi

```bash
# Chỉ trên manager và với quyền đọc trạng thái cluster:
docker node ls
docker service ls
docker info --format '{{json .Swarm}}'
```

Output `docker info .Swarm` có thể tiết lộ addresses, node IDs, cluster ID và cấu hình nội bộ; không đăng logs đầy đủ lên tài liệu công khai. Lệnh `docker node ls` chỉ hoạt động khi Engine đang tham gia Swarm và **là manager**; lỗi “not a swarm manager” là tín hiệu role/context, không tự chứng minh Swarm đã mất.

### 13.3. Kiểm kê tên lab trước khi tạo

```bash
# Chỉ đọc; 'not found' là kết quả mong đợi khi tài nguyên chưa có.
docker network inspect sw001-lab-net
docker service inspect sw001-replicas
docker service inspect sw001-global
docker inspect sw001-standalone
```

Khi Engine chưa bật Swarm, lệnh `docker service inspect` có thể lỗi vì không có manager context; đó không phải lỗi cần sửa bằng reset Docker daemon. **Nếu tên đã được dùng trong VM của người khác hoặc một lab cũ có dữ liệu cần giữ, đổi tên nhất quán trong mọi lệnh**, không xóa để ép tên trống.

## 14. Lab 1 — Khởi tạo một-node Swarm có kiểm soát

**Bước này có tác động thật lên Docker Engine.** Nếu không sở hữu VM riêng hoặc Engine đang tham gia Swarm hiện hữu, **bỏ qua Lab 1–5** và chuyển sang các bài tập tình huống/tự kiểm tra; không yêu cầu quyền root chỉ để hoàn thành bài học.

### 14.1. Trạng thái trước khi init

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
```

Chỉ khi trạng thái là `inactive` **và bạn biết chính xác VM/daemon này chỉ phục vụ lab**, có thể chạy:

```bash
# CHỈ TRÊN VM/ENGINE RIÊNG; tạo cluster identity, CA, join tokens, networks.
docker swarm init
```

Nếu host có nhiều network interfaces, Docker có thể yêu cầu `--advertise-addr`. Chỉ admin/lab owner được chọn **địa chỉ private ổn định mà nodes khác có thể reach**, ví dụ:

```bash
# CÚ PHÁP MINH HỌA, không chạy với placeholder:
# docker swarm init --advertise-addr <PRIVATE_MANAGER_IP>
```

**Không chọn bừa public IP hoặc tắt firewall để câu lệnh thành công.** Đối với một node lab, nên làm trên VM isolated, có firewall giới hạn management traffic. Nếu `swarm init` in ra worker/manager join token, **không dán token lên chat/ticket/Git**; coi như credential của cluster.

### 14.2. Kiểm tra node mới được tạo

```bash
docker info --format 'SwarmNodeState={{.Swarm.LocalNodeState}}'
docker info --format 'ControlAvailable={{.Swarm.ControlAvailable}}'
docker node ls
docker service ls
docker network ls
```

Kỳ vọng:

- `SwarmNodeState=active` và `ControlAvailable=true` trên node manager.
- `docker node ls` có **một node**, manager status `Leader`, availability `Active` nếu không thay đổi.
- `docker service ls` ban đầu trống (không có services do lab tạo).
- `docker network ls` thường có `ingress` và `docker_gwbridge` do Swarm networking tạo, bên cạnh các networks cũ.
- Cluster có một manager, vì vậy **quorum=1**; không có fault tolerance manager/host.

### 14.3. Tại sao `docker run` vẫn hoạt động?

```bash
docker run --rm alpine:3.23 sh -c 'echo hello-from-standalone; id'
docker service ls
```

Container do `docker run --rm` tạo **không xuất hiện như một Swarm service**. `docker service ls` vẫn trống, vì không có `docker service create` hoặc `docker stack deploy`.

**Kết luận Lab 1:** bật Swarm thay đổi khả năng điều phối của Engine, nhưng không tự chuyển standalone containers thành tasks; multi-host resilience cũng chưa xuất hiện.

## 15. Lab 2 — Tạo service replicas và nhận diện tasks

Trên **single-node Swarm lab vừa tạo**, kiểm tra các tên `sw001-lab-net`/`sw001-replicas` chưa được dùng.

### 15.1. Tạo overlay network riêng của lab

```bash
docker network create --driver overlay sw001-lab-net
docker network inspect sw001-lab-net
```

Network `overlay` dùng cho Swarm service tasks. Trên **một host**, lab chỉ cho thấy cách Swarm quản lý overlay; nó **không kiểm thử đường truyền VXLAN qua nhiều machines**. Không gắn network `--attachable` khi không có nhu cầu cho standalone containers join; giảm bề mặt không cần thiết.

### 15.2. Tạo service có desired replicas=2

```bash
docker service create \
  --name sw001-replicas \
  --replicas 2 \
  --network sw001-lab-net \
  --limit-memory 64m \
  alpine:3.23 \
  sh -c 'while :; do sleep 3600; done'
```

Đây là service chỉ giữ process `sh` chạy, **không mở cổng host** và không ghi dữ liệu thật. `--limit-memory 64m` là giới hạn ví dụ để nhấn mạnh capacity; nếu daemon/cgroup hạn chế, cần kiểm tra thông báo lỗi thay vì bỏ mọi giới hạn trên host chia sẻ.

### 15.3. Xem desired và actual state từ manager

```bash
docker service ls
docker service inspect --pretty sw001-replicas
docker service ps sw001-replicas
docker service ps --no-trunc sw001-replicas
```

Kỳ vọng `REPLICAS 2/2` **sau khi** cả hai tasks chạy, và có hai task slots `sw001-replicas.1` và `sw001-replicas.2` trên **cùng node lab**. Nếu chỉ 0/2 hoặc 1/2, chờ phù hợp rồi kiểm tra `CURRENT STATE` và `ERROR`; không cho rằng manager luôn đạt desired state tức thì.

### 15.4. So với `docker ps` trên node lab

```bash
docker ps --filter label=com.docker.swarm.service.name=sw001-replicas
docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

`docker ps` liệt kê **container hiện chạy tại daemon này**. Vì lab có một node, nó có thể thấy cả hai task containers. Trong **multi-node Swarm**, chạy `docker ps` trên manager A chỉ thấy containers local A; `docker service ps` trên manager mới cho cái nhìn **tasks across nodes**.

### 15.5. Đọc task spec thay vì sửa container task trực tiếp

```bash
docker service inspect sw001-replicas \
  --format '{{json .Spec.Mode}}'

docker service inspect sw001-replicas \
  --format '{{json .Spec.TaskTemplate.ContainerSpec}}'
```

Kỳ vọng ServiceSpec chứa `Replicated.Replicas=2` và TaskTemplate chỉ rõ image/command/network/resource. **Không chạy `docker update`/`docker rm -f` trực tiếp lên task containers** để đổi service; chọn `docker service update/scale`.

**Kết luận Lab 2:** bạn khai báo số replicas tại **service**, manager tạo tasks và node chạy containers; cùng 2 replicas nhưng chỉ có **một failure domain host**.

## 16. Lab 3 — Scale service, quan sát task replacement

### 16.1. Thay desired state từ 2 thành 3

```bash
docker service scale sw001-replicas=3
docker service ls
docker service ps sw001-replicas
```

Khi đủ resources, Swarm tạo task cho slot thứ ba. Không cần tạo container cụ thể bằng `docker run`. Nếu 2/3, xem `ERROR` và constraints/resources, không vội chỉnh Docker daemon settings.

### 16.2. Cố ý yêu cầu service rolling recreation

Đây là một thay đổi **service** có chủ đích; **chỉ chạy trên service lab**:

```bash
docker service update \
  --force \
  --update-parallelism 1 \
  --update-delay 2s \
  sw001-replicas
```

`--force` yêu cầu redeploy/restart task containers dù TaskTemplate không đổi, để học task lifecycle. **Không có nghĩa giữ connection/app state**, và có thể gây request failures trong production. Trong lab chỉ có process sleep nên không có dữ liệu nghiệp vụ.

### 16.3. Đọc task history sau update

```bash
docker service ps sw001-replicas
docker service ps --no-trunc sw001-replicas
docker service ls
```

Kỳ vọng thấy những tasks cũ ở trạng thái `Shutdown` và task mới `Running` cho các slots; task IDs thay đổi. Tùy lịch sử retention và thời điểm inspect, một số tasks cũ có thể không còn hiển thị. **Không hiểu `Shutdown` task cũ là lỗi**, nếu đó là hệ quả rolling update hợp lệ.

### 16.4. Câu hỏi

Một slot replica `sw001-replicas.1` xuất hiện cả task cũ và task mới trong history. Có nghĩa hai task đó cùng là một task được “hồi sinh” không? **Không.** Slot/service có định danh logic, nhưng mỗi incarnation là **task riêng**. Đây là khác biệt quan trọng với việc quản lý một container cố định qua `docker restart`.

## 17. Lab 4 — Global service trên single-node cluster

### 17.1. Tạo global service

```bash
docker service create \
  --name sw001-global \
  --mode global \
  --network sw001-lab-net \
  alpine:3.23 \
  sh -c 'while :; do sleep 3600; done'
```

### 17.2. Đối chiếu với replicated service

```bash
docker service ls
docker service ps sw001-global
docker service ps sw001-replicas
```

Trên một node `Active`, global service thường có **1/1 task**. Replicated service đặt desired là 3 nên có thể 3/3 **trên chính node đó**. Nếu sau này có worker mới đủ điều kiện join, global service có thể được xếp thêm task lên worker đó, trong khi replicated service **không tự tăng desired count** chỉ vì thêm node.

**Không thêm worker chỉ để thử một câu hỏi này nếu chưa có nhiều VM cách ly, địa chỉ private, firewall và policy join tokens**. Multi-node scenario có thể được phân tích lý thuyết ở phần sau.

## 18. Lab 5 — Standalone container và Swarm service cùng trên một Engine

### 18.1. Tạo container không thuộc Swarm service

Trên VM lab, xác nhận tên `sw001-standalone` chưa được sử dụng:

```bash
docker run -d \
  --name sw001-standalone \
  alpine:3.23 \
  sh -c 'while :; do sleep 3600; done'

docker inspect sw001-standalone \
  --format 'id={{.Id}} name={{.Name}}'

docker ps --filter name=sw001-standalone
```

Đây là **container standalone** chạy trên daemon manager đang tham gia Swarm; nó **không thuộc** `sw001-replicas` hay `sw001-global`.

### 18.2. Gỡ hai Swarm services lab

```bash
# CHỈ xóa 2 services do chính bạn tạo trong VM lab:
docker service rm sw001-replicas sw001-global

docker service ls
docker ps --filter name=sw001-standalone
```

Kỳ vọng hai services biến mất khỏi `docker service ls`, các tasks của chúng được yêu cầu shutdown/remove, **nhưng `sw001-standalone` vẫn chạy** vì service scheduler không sở hữu nó.

**Bài học:** Swarm không tự ý đưa toàn bộ standalone containers vào desired state của cluster. Ngược lại, nếu bạn `docker rm -f sw001-standalone`, Swarm **không tạo lại** nó vì nó không là service task.

### 18.3. Đối chiếu lệnh quản lý đúng đối tượng

| Mục tiêu | Lệnh tương ứng | Kết quả |
| --- | --- | --- |
| Một standalone container | `docker stop/rm/inspect` | Tác động một container trên daemon |
| Một Swarm service | `docker service update/rm/scale` | Tác động desired state, kéo theo task changes |
| Một Swarm task | `docker service ps` / `docker inspect` khi phù hợp | Quan sát task/container, **không nên chỉnh trực tiếp** |
| Một Stack | `docker stack deploy/rm/services/ps` | Quản lý nhóm services/resources của stack |
| Một Swarm node | `docker node inspect/update` | Tác động scheduling/cluster role và availability |
| Toàn Swarm | `docker swarm init/join/leave` | Thay đổi cluster membership và manager quorum |

### 18.4. Chưa dọn standalone container ngay

Giữ `sw001-standalone` đến cuối lab để kiểm tra rằng `docker stack deploy/rm` kế tiếp cũng không quản lý nó. Nếu muốn kết thúc ở đây, phần **Dọn lab** phía sau có lệnh remove chính xác container này.

## 19. Lab 6 — Triển khai Stack service trên cùng single-node Swarm

Lab này giúp thấy sự khác nhau giữa việc Compose đọc file YAML và việc **Swarm quản lý service spec** sau `docker stack deploy`. Không mở port host, không cần Dockerfile và không dùng secret thật.

### 19.1. Tạo `stack.yml` trong thư mục lab riêng

```yaml
version: "3.8"

services:
  web:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 64M
      update_config:
        parallelism: 1
        delay: 2s
        failure_action: rollback
    networks:
      - internal

networks:
  internal:
    driver: overlay
```

`version: "3.8"` ở đây nhằm tương thích **legacy version-3 stack deployment semantics**, không có nghĩa Compose V2 hiện đại cần khai báo `version` để chạy `docker compose up`. Stack có thể báo cảnh báo tùy Docker version; cần đọc CLI output, không bỏ qua unsupported options.

### 19.2. Deploy stack

```bash
# CHỈ trên manager của Swarm VM riêng, với tên chưa được dùng:
docker stack deploy -c stack.yml sw001demo

docker stack ls
docker stack services sw001demo
docker stack ps sw001demo
```

Kỳ vọng stack `sw001demo` có service `sw001demo_web` với desired replicas bằng 2; tasks chạy trên một node của lab. Network stack `sw001demo_internal` thường được tạo ở scope Swarm.

### 19.3. Đối chiếu object do Stack tạo

```bash
docker service inspect --pretty sw001demo_web
docker service ps sw001demo_web
docker service ls
docker ps --filter name=sw001-standalone
```

`docker service ps sw001demo_web` là cách xem tasks của service. `docker ps` vẫn thấy standalone container riêng của lab. **Stack không biến standalone container thành service**.

### 19.4. Gỡ stack, không động đến standalone container

```bash
docker stack rm sw001demo
docker stack ls
docker service ls
docker ps --filter name=sw001-standalone
```

Stack removal **có thể bất đồng bộ**: các tasks/networks cần thời gian để gỡ. Không lập tức xóa network hoặc cưỡng ép `docker swarm leave` trong khi Stack còn đang remove; quan sát tới khi resources của stack đã được dọn theo policy.

**Lưu ý dữ liệu:** với stack thật, external volumes, bind-mount data và backing storage không nên bị giả định sẽ mất hoặc được sao lưu chỉ vì `docker stack rm`. Bài này không khai báo volume dữ liệu.

## 20. Dọn lab đúng phạm vi — chỉ cluster một node do bạn tự tạo

**Chỉ thực hiện khi:**

1. VM/daemon thực sự **chỉ dành cho lab**, và bạn **đã tự tạo Swarm** trong Lab 1.
2. Không có team/node/service khác được add sau đó.
3. Những resources còn lại đúng tên lab; không có data/containers ngoài bài cần giữ.
4. Tất cả operations deployment/stack removal đã hoàn thành.

### 20.1. Gỡ standalone container của lab

```bash
docker inspect sw001-standalone --format '{{.Name}}'

# CHỈ dừng và xóa container sw001-standalone của lab:
docker rm -f sw001-standalone
```

Không dùng `docker rm -f $(docker ps -aq)` trên VM có resources không thuộc bài; đó là lệnh xóa ngoài phạm vi và có thể mất dữ liệu đang ghi.

### 20.2. Kiểm tra services/stacks còn không

```bash
docker service ls
docker stack ls
docker network inspect sw001-lab-net
```

Nếu còn `sw001-replicas`/`sw001-global` do lab, dùng `docker service rm` đúng tên sau khi xác minh ownership. Nếu còn `sw001demo`, hoàn tất `docker stack rm sw001demo` và kiểm tra tasks đã shutdown. Nếu thấy **services khác không rõ chủ sở hữu**, **dừng cleanup**, không rời Swarm.

### 20.3. Gỡ overlay network của lab

```bash
# Chỉ sau khi services thuộc lab không còn dùng network:
docker network rm sw001-lab-net
```

Nếu báo network is in use, chờ task cleanup hoặc kiểm tra tham chiếu thực, **không xóa network dùng chung/ingress/docker_gwbridge** để ép thành công.

### 20.4. Thoát một-node Swarm, có cảnh báo phá topology

```bash
# CHỈ CHO SWARM MỘT NODE do chính bạn init và định hủy hoàn toàn.
# KHÔNG chạy trên manager production hoặc cluster nhiều nodes.
docker swarm leave --force
```

Theo Docker Docs, `--force` trên manager **bỏ qua cảnh báo quorum**, không tự bảo đảm cluster còn healthy. Chỉ thích hợp với tình huống bạn **cố ý hủy cluster một node lab** sau khi đã gỡ services. Trên cluster có nhiều managers/workers, rời Swarm phải qua runbook demote/remove manager và duy trì quorum; không sao chép lệnh `--force` từ lab.

### 20.5. Kiểm chứng sạch

```bash
docker info --format 'SwarmNodeState={{.Swarm.LocalNodeState}}'
docker ps -a --filter name=sw001-standalone
docker network ls
```

Kỳ vọng Swarm state quay về `inactive` và container lab không còn. **Không dùng `docker system prune` hay `docker volume prune`** chỉ để dọn image cache của lab trên daemon có thể chứa resources khác; nếu muốn xóa image tải về, kiểm tra chính xác image ID/tag và ai đang sử dụng.

### Kết luận của chuỗi lab

Lab 1 minh họa bật Swarm trên một node; Lab 2–3 cho thấy desired state và task replacement; Lab 4 phân biệt global với replicated; Lab 5 đối chiếu standalone container; Lab 6 chứng minh Stack tạo Swarm services. **Không lab nào trong số đó chứng minh multi-node HA** vì chỉ có **một node thật**.

## 21. Tình huống nhiều node: điều gì thực sự thay đổi?

Hãy tưởng tượng hệ thống có 3 VM chạy Docker Engine:

```text
    manager1                   worker1                  worker2
  10.0.1.10                 10.0.1.11               10.0.1.12
      |                          |                       |
      +----------- Swarm control plane ----------------+
      |                          |                       |
  service web:               task web.1             task web.2
  desired replicas=2         nginx container        nginx container

  Client -> external LB -> any healthy ingress node
                          -> web.1 or web.2
```

Đây là **sơ đồ giả định với các private IP minh họa**, không có VM thật nào được tạo khi đọc bài. Một manager + hai workers cho khả năng **chạy workload trên nhiều hosts**, nhưng **manager vẫn là single point of management** vì quorum chỉ có một manager. Để chịu lỗi manager, thiết kế 3 managers trở lên theo fault domains thích hợp; không đặt cả ba managers trên một physical host rồi gọi là chịu lỗi host.

### 21.1. Worker1 chết, manager còn sống

Nếu service `web` cần 2 replicas, worker1 chết và worker2 còn đủ CPU/RAM/network:

1. Manager phát hiện node/task không còn healthy theo cluster state.
2. Scheduler có thể tạo **replacement task** trên worker2 hoặc node khác còn phù hợp.
3. Worker2 pull image cần thiết từ registry nếu chưa có; không được giả định có image local ở worker1.
4. Container task mới start rồi app mới sẵn sàng nếu image/app/network/config ổn.
5. Client traffic có thể bị gián đoạn trước khi replacement ready; **self-healing không đồng nghĩa zero downtime**.

Nếu app dùng một local volume của worker1, **dữ liệu không được chuyển**. Với stateful workload, phải dùng chiến lược storage/replication/backup thích hợp.

### 21.2. Manager1 chết trong cluster chỉ một manager

Workers có thể giữ **tasks hiện có**, nhưng quản lý cluster mất khả năng do không còn manager/quorum. Bạn không thể đảm bảo scale/update/replacement/failover vẫn diễn ra bình thường. Đừng so với mô hình 3 managers mà kết luận “worker mất thì vẫn tự phục hồi” khi toàn bộ control plane đã chết.

### 21.3. Ba managers ở ba failure domains

```text
manager1 [Leader]        manager2 [Reachable]        manager3 [Reachable]
   Region/AZ A              Region/AZ B                 Region/AZ C
         \                      |                         /
          \------------------ Raft ----------------------/
                       quorum = 2 of 3
```

Nếu một manager fail và hai managers còn kết nối được, cluster có thể tiếp tục quản lý. Nếu **network partition** làm chỉ một manager thấy mình, phía một-manager **không có quorum** nên không được tiếp tục ghi cluster state; các task đã chạy có thể vẫn phục vụ ở một số nodes, nhưng không có full reconciliation từ partition đó.

Quorum giúp tránh trạng thái điều phối xung đột nhưng **không tự bảo đảm application data consistency hoặc không split-brain ở database tự vận hành bên trong containers**. Cần cơ chế DB clustering riêng.

### 21.4. Node mới join không tự động cân bằng lại tất cả tasks

Docker Docs lưu ý Swarm **không di chuyển mọi task đang chạy sang node mới chỉ để “chia đều”**; làm vậy có thể gây gián đoạn không cần thiết. Các tasks mới, replacements hoặc service updates có thể được đặt ở nodes khác theo constraints/resources; nếu muốn rebalance bằng `docker service update --force` thì **tasks sẽ được redeploy**, có thể gây downtime.

Đừng xem số task ở mỗi node không bằng nhau là lỗi mặc định; xét desired state, placement policy, resources và latency.

## 22. Quy trình cập nhật service, rollback và trạng thái ứng dụng

Swarm hỗ trợ **rolling updates** và rollback ở cấp **service spec**. Đây là khác biệt quan trọng so với việc tạo container thủ công trên một host:

```mermaid
flowchart TD
    OLD["web service image A<br/>3 running tasks"] --> PLAN["Update service spec -> image B"]
    PLAN --> STEP1["Replace task 1"]
    STEP1 --> CHECK1{"Task start/monitor<br/>theo update policy?"}
    CHECK1 -->|Pass| STEP2["Replace task 2, rồi task 3"]
    CHECK1 -->|Fail| POLICY["Pause / continue / rollback<br/>theo failure_action"]
    STEP2 --> END["Desired image B<br/>3 tasks nếu thành công"]
    POLICY --> RECOVERY["Inspect service ps/update status<br/>và app health"]
```

### 22.1. CLI minh họa, không tự chạy trên service thật

```bash
# MINH HỌA: image B phải tồn tại trong registry và được verify.
docker service update \
  --image registry.example.invalid/team/web:VERSION_B \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-failure-action rollback \
  web
```

Domain `example.invalid` chỉ là placeholder, **lệnh không chạy được nguyên văn**. Khi triển khai thực, hãy ưu tiên digest được kiểm chứng, đúng platforms và registry reachable từ **mọi worker có thể nhận task**.

### 22.2. Điều gì được rollback?

Swarm có thể rollback service configuration trước đó khi update thất bại theo các chính sách được hỗ trợ. Nó **không tự đảo ngược**:

- Database schema/data migration đã commit.
- File đã bị ghi/xóa trong volume.
- Message đã gửi ra queue hoặc email/payment API.
- Request mà client đã nhận từ task mới.
- Secret đã bị lộ hoặc credential đã bị rotate ngoài hệ thống.

Do đó cần **backward-compatible migrations**, maintenance gates, deployment health criteria và rollback plan ở tầng nghiệp vụ, không chỉ `--update-failure-action rollback`.

### 22.3. Vì sao chưa chắc zero downtime dù replicas lớn hơn một?

Rolling update có thể tạo một khoảng trống khi task dừng trước khi task mới ready, khi app healthcheck không chính xác, khi ingress/network chưa điều phối xong hoặc khi DB dependency lỗi. Với stateless APIs, cần ít nhất nhiều replicas trên nhiều host, health/readiness đúng, start/stop grace, external LB probes và client retries phù hợp. Task `RUNNING` không nhất thiết đồng nghĩa **ứng dụng đã sẵn sàng nhận request**.

### 22.4. Xem trạng thái thật

```bash
# Trên manager, với service đã có và quyền được cấp:
docker service inspect --pretty web
docker service ps --no-trunc web
docker service ls
```

`docker service inspect` cho service spec/update status; `service ps` cho task history/errors. Dùng external monitoring để đo request SLO và business metrics. Đừng chỉ nhìn `docker service ls` 3/3 rồi cho rằng rolling update thành công toàn diện.

## 23. Phạm vi mạng và dữ liệu cần thiết kế trước production

### 23.1. Overlay không thay thế layer-7 proxy

Ingress routing mesh có thể chuyển TCP/UDP tới service tasks, nhưng không tự đáp ứng mọi yêu cầu về **TLS termination, WAF, sticky sessions, request auth, rate limiting, header routing hoặc global multi-region failover**. Các chức năng này tùy kiến trúc cần reverse proxy/ingress gateway/external load balancer/application logic.

### 23.2. Mở ingress port phải xét mọi node

Nếu service publish `published=443,target=8443` theo ingress, đừng chỉ kiểm tra firewall trên node có container. **Bất kỳ node nào có routing mesh phù hợp** đều có thể nhận traffic. Network policy nên xác định ingress từ client, control ports giữa nodes và overlay data path; không vô tình expose Docker daemon API hoặc 2377/4789 ra Internet.

### 23.3. Stateful workloads không tự dịch chuyển

Với `docker run` và Compose một-host, `/var/lib/postgresql/data` có thể trỏ named volume host A; đó đã là rủi ro single-host. Với Swarm, scheduler đặt DB task lên host B có thể làm **cùng tên volume xuất hiện trên host B nhưng chưa có bytes dữ liệu A**. Dùng placement constraints để ràng buộc node có storage là **một giải pháp availability có giới hạn**, không phải backup hay replication.

### 23.4. Secrets scope khác environment

Swarm secret được cấp cho **services cụ thể**, không tự thành env var. Đừng đưa token vào Stack file hoặc log; dùng file/secrets manager, rotation và RBAC/hệ thống quyền phù hợp. Nếu task đã được cấp secret và node tạm mất kết nối manager, task có thể còn truy cập secret đã được cấp cho tới khi lifecycle thay đổi; **không coi mất kết nối là cách thu hồi secret khẩn cấp**.

### 23.5. Logging và debugging trong Swarm

`docker service logs` có thể hữu ích với supported logging drivers, nhưng availability/ordering và log retention phụ thuộc configuration/cluster. Không coi mọi ứng dụng tự có centralized logging. Cần logs/metrics/traces từ tất cả nodes, clock synchronization, labels theo service/task/node và retention phù hợp.

## 24. Bảng chẩn đoán: lỗi Swarm hay lỗi container một host?

| Triệu chứng | Giả thuyết | Kiểm tra/giải pháp |
| --- | --- | --- |
| `docker service ls` báo không phải manager | Đang ở worker hoặc Engine không ở Swarm | `docker info .Swarm`, context, role |
| `docker node ls` chỉ một node | Single-node cluster, chưa join workers | Không kỳ vọng host HA; kiến trúc multi-node nếu cần |
| Service `0/3` | Pull image lỗi, scheduling constraints, insufficient resources | `docker service ps --no-trunc SERVICE` |
| Task ở `Pending` | Không node phù hợp, placement constraint không thỏa | Node labels/availability, reservations |
| 3/3 tasks cùng một node | Scheduler được phép đặt cùng host | Kiểm tra distribution/constraints/host fault domains |
| Worker chết mà service không phục hồi | Quorum mất hoặc không node đủ điều kiện | Manager quorum, node status, resources |
| Manager chết, workers vẫn phục vụ | Tasks cũ tiếp tục nhưng control plane thiếu | Phục hồi quorum đúng runbook |
| `docker ps` không thấy service task trên manager | Task đặt trên worker khác | `docker service ps` trên manager |
| `docker run` container không có trong service list | Đây là standalone container | Quản lý qua `docker container`, không phải `service` |
| `docker compose up` trên node Swarm không phân bố nodes | Compose không phải Swarm scheduler | Dùng `docker stack deploy` nếu chọn Swarm |
| `docker stack deploy` bỏ qua `build:` | Legacy Stack deployment không build image | Build/push image riêng và dùng digest/registry |
| Worker báo “No such image” | Không pull được registry hoặc image chỉ có trên manager | Registry reachability/auth/platform, pin digest |
| Published port hoạt động ở node không có task | Ingress routing mesh | Bình thường; kiểm tra exposure/firewall |
| Published port không hoạt động trên node khác | `mode=host`, firewall, overlay/network problem | Inspect service EndpointSpec/port mode |
| Containers không gọi nhau bằng service name | Không chung overlay network, DNS endpoint khác | Inspect networks/task network attachments |
| Overlay cross-host timeout | UDP 4789/7946 blocked, MTU/VXLAN/ESP issues | Network security/firewall/MTU admin checks |
| Container chạy nhưng DB trống sau reschedule | Local volume node khác hoặc data migration sai | Volume driver/host path, restore/replication |
| Không thể scale/update service | Manager quorum lỗi, manager API unavailable | `docker node ls`/Raft health, recovery |
| Task `Shutdown` xuất hiện trong history | Task bị replace do update/scale | So current/desired, không coi luôn là lỗi |
| `docker service update --force` gây gián đoạn | Tasks bị recreate | Update policy, replicas, readiness, LB |
| Stack xóa nhưng local volume vẫn có | Volume data lifecycle không tự xóa cùng task | Kiểm kê backing volume/retention, không prune mù |
| Secret không xuất hiện như env var | Swarm secret dùng file mount | Đọc `/run/secrets/...` theo ứng dụng |
| Node label đúng nhưng task vẫn không chạy | Resources/other constraints/network/image issues | `service ps --no-trunc`, node inspect |
| Docker Engine bật Swarm nhưng app một-host lỗi | Có thể chỉ là container lỗi thông thường | Debug Dockerfile, logs, env, volumes như standalone |

### Chẩn đoán theo “đơn vị nào thất bại?”

```text
Lỗi chỉ ở một container?       -> inspect container/app/network/volume.
Lỗi ở một task của service?    -> docker service ps, task status/error.
Lỗi tạo/reconcile mọi tasks?   -> manager quorum, scheduler/resources.
Lỗi liên node?                 -> overlay ports, MTU, DNS, TLS/CA.
Lỗi ứng dụng sau reschedule?   -> storage consistency, secrets, image.
Lỗi chỉ ở client ngoài?        -> ingress/host publish, LB, firewall.
```

**Không dùng `docker system prune` hay `docker swarm leave --force` như lệnh xử lý sự cố chung.** Chúng có thể phá cluster/volumes/images và che mất bằng chứng root cause.

## 25. Cây quyết định: Docker run, Compose hay Swarm?

```mermaid
flowchart TD
    START["Cần chạy workload container?"] --> MULTI{"Một hay nhiều services?"}
    MULTI -->|Một container đơn giản| RUN["docker run<br/>container trên một Engine"]
    MULTI -->|Nhiều services/cấu hình| HOSTS{"Có cần điều phối đa host?"}
    HOSTS -->|Không| COMPOSE["docker compose up<br/>project trên một Engine"]
    HOSTS -->|Có| EXIST{"Tổ chức dùng orchestrator nào?"}
    EXIST -->|Đã có Kubernetes/managed platform| PLAT["Theo nền tảng hiện có<br/>không thêm Swarm tùy tiện"]
    EXIST -->|Chọn Docker Swarm có chủ đích| READY{"Có quorum/network/storage/CI/ops?"}
    READY -->|Chưa| PLAN["Thiết kế vận hành, HA, security<br/>trước khi triển khai"]
    READY -->|Có| SWARM["docker service / stack<br/>Swarm multi-node"]
```

### 25.1. Bốn ví dụ để chọn đúng

**Ví dụ A — Bài thực hành chỉ cần thử Linux image:** `docker run --rm alpine:3.23 ...` là đủ. Không cần khởi tạo cluster, tạo CA/join tokens hoặc mở overlay network ports.

**Ví dụ B — Một VPS chạy API + Redis + PostgreSQL:** Compose giúp quản lý networks/volumes/environment. Nếu VPS hỏng, Compose **không tự dời** containers; muốn tăng HA cần database backup/replication, nhiều hosts/managed services và phương án deployment khác.

**Ví dụ C — Nhiều VM chạy web service stateless, muốn rolling updates:** Swarm có service replicas, scheduler, ingress và rolling updates. Nhưng cần manager quorum, workers, registry, firewall, health checks và CI/security policy.

**Ví dụ D — Một tổ chức đã dùng Kubernetes-managed platform:** không nên tạo Swarm thứ hai chỉ để triển khai vài containers. Đánh giá theo deployment standards hiện có, chi phí vận hành, nhân lực và yêu cầu kỹ thuật.

### 25.2. Sai lầm đánh giá công cụ bằng số command

Swarm CLI có thể ngắn hơn việc quản lý ba VMs thủ công, nhưng **độ phức tạp cluster không biến mất**: quorum, certificates, network partitions, overlay MTU, storage mobility, image provenance và failover business state vẫn cần xử lý. Ngược lại, việc một-host Compose đơn giản hơn không có nghĩa kém chất lượng nếu mục tiêu chỉ là dev/low-availability workload.

## 26. Checklist trước khi đưa service vào Swarm thật

### 26.1. Topology và control plane

- [ ] Có lý do cụ thể cần Swarm thay vì một-host Compose?
- [ ] Có sơ đồ các Docker Engine hosts, network/availability zones và fault domains?
- [ ] Manager count/quorum và phân bố failure domains được thiết kế, không chỉ một manager cho yêu cầu HA?
- [ ] Managers có địa chỉ/advertise address ổn định và network path phù hợp?
- [ ] Có plan backup Raft state, disaster recovery, certificate/CA và manager quorum?
- [ ] Node roles/availability/labels được kiểm soát; manager không bị resource starvation?
- [ ] Có giám sát nodes `Ready/Down`, Raft/quorum và service/task reconciliation?

### 26.2. Workloads và desired state

- [ ] Service spec mô tả image/command/env/resources/replicas/constraints có review?
- [ ] Tasks được phân phối qua nhiều hosts/failure domains **thật**, không chỉ 3 replicas cùng node?
- [ ] Có capacity và registry availability để replacement tasks khởi chạy khi worker fail?
- [ ] Replicated hay global mode được chọn theo mục đích?
- [ ] Có health/readiness, graceful shutdown, timeout và retry/idempotency?
- [ ] Rolling update/rollback policy có test trên staging; có xử lý database migrations?
- [ ] Biết cách xem `docker service ps --no-trunc`, `service inspect` và troubleshooting?

### 26.3. Network và bảo mật

- [ ] TCP 2377, TCP/UDP 7946, UDP 4789 và ESP nếu cần chỉ mở theo policy giữa nodes?
- [ ] Published ports, ingress vs host mode và firewall trên **mọi node liên quan** đã rõ?
- [ ] Có TLS/ingress/L7 load balancer phù hợp ngoài routing mesh?
- [ ] Có policy tách private/public networks và kiểm soát overlay encryption khi cần?
- [ ] Join tokens/manager access/daemon API/socket được bảo vệ và có rotation/response?
- [ ] Images từ registry được xác minh, quyền worker pull tối thiểu, pin digest/cập nhật theo policy?
- [ ] Secrets được cấp per service và không leak qua env/logs; configs không chứa credentials?
- [ ] Không mặc định privileged containers hoặc volumes/host mounts rộng?

### 26.4. Dữ liệu và observability

- [ ] Stateful workloads có replication, storage driver/mount design và tested restore?
- [ ] Local volume không bị giả định tự chuyển node cùng service task?
- [ ] Logging/metrics/traces có tập trung từ mọi worker; đồng bộ thời gian và retention?
- [ ] Có bên ngoài cluster kiểm tra service availability và SLO?
- [ ] Đã diễn tập manager failure, worker failure và deployment rollback trong môi trường không có dữ liệu thật?
- [ ] Có RPO/RTO và kế hoạch ứng cứu khi cluster/region hỏng?

### 26.5. Khi chỉ học trên một VM

- [ ] Biết Swarm một node **không có host-level HA**?
- [ ] Không tạo Swarm trên production/CI runner dùng chung?
- [ ] Đã xác nhận Swarm state `inactive` trước `docker swarm init`?
- [ ] Không công khai worker/manager join tokens hoặc đổi firewall tùy tiện?
- [ ] Services/networks/standalone containers có tên riêng để dọn đúng?
- [ ] Chỉ `docker swarm leave --force` khi thực sự hủy một-node lab do chính mình tạo?

## 27. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Docker Swarm mode là gì? Khác gì với một nhóm Docker Engines cùng chạy `docker run` nhưng không join Swarm?

**Câu 2.** Vì sao chạy `docker service create --replicas 3` không đồng nghĩa tạo ba Docker hosts?

**Câu 3.** Phân biệt Docker Engine, Swarm node, manager, worker, service, task và container.

**Câu 4.** Một task của `web.1` đã thất bại. Swarm “move” container đó sang node khác hay làm việc gì?

**Câu 5.** `docker ps` chạy trên manager có hiển thị containers của tất cả workers không?

**Câu 6.** Khi nào cần dùng `docker service ps` thay vì `docker ps`?

**Câu 7.** Swarm ở trạng thái `active` có tự quản lý container được tạo bởi `docker run` thành service không?

**Câu 8.** Có thể chạy `docker compose up` trên node đã bật Swarm không? Nó tự lập lịch nhiều hosts không?

**Câu 9.** `docker stack deploy` và `docker compose up` khác nhau thế nào về objects và YAML support?

**Câu 10.** Vì sao `build:` trong Stack file không thay việc build/push image riêng cho workers?

**Câu 11.** Service có 3/3 running tasks: đã chứng minh API đạt 100% availability chưa?

**Câu 12.** Một single-node Swarm có manager quorum là bao nhiêu và chịu được mất bao nhiêu manager?

**Câu 13.** Tại sao 3 managers thường tốt hơn 2 managers về fault tolerance?

**Câu 14.** Với 5 managers, cần bao nhiêu còn hoạt động để giữ quorum? Tối đa mất mấy?

**Câu 15.** Nếu cluster mất quorum nhưng workers vẫn chạy containers, điều gì xảy ra với scale/update/replacement tasks?

**Câu 16.** Trong multi-node Swarm, manager mặc định có thể nhận service tasks không? Khi nào nên `Drain` managers?

**Câu 17.** `Drain` node có tự sao chép named volume local sang node khác không?

**Câu 18.** Phân biệt replicated service với global service. Nếu có 4 nodes đủ điều kiện, global service thường có bao nhiêu tasks?

**Câu 19.** Tại sao replicated service 4 tasks không bắt buộc chạy trên 4 nodes khác nhau?

**Câu 20.** Placement constraint và placement preference có khác nhau không?

**Câu 21.** `docker service scale web=5` có nghĩa Swarm tự scale theo CPU trong tương lai không?

**Câu 22.** Trong task history, một slot `web.1` có nhiều task IDs; có phải task cũ được restart nguyên trạng không?

**Câu 23.** Overlay network giải quyết điều gì giữa Docker hosts? Nó có tạo backup/replication data không?

**Câu 24.** Swarm routing mesh cho phép kết nối vào published port ở node không chạy task đích không?

**Câu 25.** Publish `mode=host` khác ingress routing mesh thế nào?

**Câu 26.** Kể các Swarm inter-node ports/protocols cơ bản và lý do không mở UDP 4789 cho Internet.

**Câu 27.** Swarm control-plane mTLS có chứng minh traffic HTTP giữa mọi applications đã được mã hóa không?

**Câu 28.** Manager và worker join tokens có phải public metadata không?

**Câu 29.** Secret trong Swarm có tự tạo environment variable cho app không?

**Câu 30.** Vì sao ba PostgreSQL service replicas cùng ghi một local/shared volume chưa chắc là database HA?

**Câu 31.** Service rolling rollback có tự rollback database migrations và external side effects không?

**Câu 32.** `docker service update --force` làm gì; vì sao không dùng để “cân bằng lại” trên production một cách tùy tiện?

**Câu 33.** Khi worker mất và manager quorum còn, điều kiện gì phải đủ để replacement task được đặt thành công?

**Câu 34.** Vì sao việc một manager chết trong cluster chỉ có một manager khác lỗi worker chết trong cluster 3 managers?

**Câu 35.** Trong single-node lab, có nên chạy `docker node update --availability drain` rồi kỳ vọng scheduler chuyển tasks sang nơi khác không?

**Câu 36.** Khi nào `docker swarm leave --force` chấp nhận được? Vì sao không chạy nó trên manager production?

**Câu 37.** Tại sao image build local trên manager không bảo đảm worker khác chạy được task?

**Câu 38.** Vì sao thêm worker node vào Swarm không làm tất cả tasks đang chạy tự động được rebalance?

**Câu 39.** Một service publish ingress port không khai báo host IP `127.0.0.1`. Có thể kết luận port chỉ mở ở loopback node có task không?

**Câu 40.** Hãy chọn `docker run`, Compose hoặc Swarm cho ba workload: thử image đơn lẻ; API+DB trên VM dev; web stateless nhiều hosts cần rolling update. Nêu điều kiện để chọn.

### Gợi ý đáp án

1. Swarm là cluster điều phối nhiều Docker Engines bằng services/tasks/desired state; nhiều host chạy `docker run` riêng **không có shared Swarm scheduler/quorum**.
2. Replicas là số task mong muốn, scheduler có thể đặt nhiều tasks trên cùng node; không tự tạo VM/host mới.
3. Engine là daemon; node là host/VM tham gia Swarm; manager điều phối và Raft; worker chạy tasks; service là spec; task là execution unit được scheduling; container là process/runtime instance.
4. Task cũ kết thúc theo lifecycle; manager có thể **tạo task mới** và đặt trên node khác nếu đủ điều kiện, không live-migrate PID/memory.
5. Không. `docker ps` chỉ hiển thị containers local daemon; cần `docker service ps` xem tasks across nodes trên manager.
6. Khi điều tra desired/actual, node placement, task history, scheduling/replacement errors của service.
7. Không. Standalone container vẫn standalone dù Engine tham gia Swarm.
8. Có thể chạy; nó vẫn quản lý Compose project qua Engine hiện tại, không tự phân bố services trên các Swarm nodes.
9. `compose up` tạo project containers; `stack deploy` tạo Swarm services/tasks và dùng **legacy Compose v3 subset** chứ không đầy đủ Compose Specification.
10. Workers cần image qua registry hoặc store truy cập được; Stack deployment không build Dockerfile cho từng node.
11. Không. 3/3 nói về số tasks running, không đo SLO/health của ứng dụng hay phụ thuộc.
12. Quorum 1/1; mất 0 manager. Mất node đơn là mất cả quản lý và có thể mất workload.
13. Hai managers cần 2/2; ba managers chỉ cần 2/3 nên chịu được mất một manager.
14. Cần 3/5, tối đa mất 2.
15. Existing tasks có thể tiếp tục, nhưng scheduler/control plane không thể scale/update/reconcile bình thường tới khi quorum phục hồi.
16. Có, manager Active cũng là worker; Drain managers khi muốn bảo vệ Raft resources và có đủ workers khác.
17. Không. Scheduler chuyển/recreate tasks, **không di chuyển dữ liệu local volume**.
18. Replicated có desired number; global một task trên mỗi eligible node; bốn nodes phù hợp thường cho bốn tasks.
19. Scheduler có thể đặt nhiều replicas một node theo resources/constraints, không mặc nhiên spread một-một.
20. Constraint là điều kiện bắt buộc; preference là hướng phân bố tương đối nếu đáp ứng constraints.
21. Không. Đây là điều chỉnh desired replicas tại thời điểm đó, không tự động CPU autoscaling.
22. Không. Mỗi incarnation là task ID khác; service slot vẫn có tên logic.
23. Overlay cung cấp connectivity/service networking đa host; không backup/replicate volumes, databases hay files.
24. Có, theo ingress routing mesh và network policy, node nhận có thể không có local task của service.
25. Host mode chỉ publish trực tiếp trên node có task, không forward qua ingress tới node khác.
26. TCP 2377 management; TCP/UDP 7946 discovery; UDP 4789 VXLAN data path; ESP protocol 50 khi dùng encrypted overlay. VXLAN không tự authenticate packets nên chặn nguồn không tin cậy.
27. Không. mTLS bảo vệ Swarm control traffic, application data plane cần policy/encryption riêng.
28. Không. Join tokens là credentials cần hạn chế tiết lộ/rotate theo quy trình.
29. Không. Secret được mount theo cấp quyền cho service; app đọc secret file hoặc biến chỉ đường dẫn khi được cấu hình.
30. Số containers không tự tạo database replication/leader election/transaction consistency; concurrent shared writes có thể gây hỏng data.
31. Không. Swarm rollback service spec, không tự đảo ngược dữ liệu/migrations và side effects.
32. Yêu cầu redeploy tasks, có thể gây disruption; chỉ dùng có kế hoạch cho rolling updates/rebalance.
33. Managers còn quorum, có worker đủ resources/constraints, image registry accessible, network/volume/secrets/config phù hợp.
34. Một manager mất khiến cluster 1/1 mất quorum; cluster 3 managers còn 2/3 có thể tiếp tục điều phối.
35. Không. Node duy nhất Drain khiến tasks không có host eligible; không có nơi để di chuyển.
36. Chỉ khi cố ý hủy Swarm một manager lab mình tạo và đã cleanup; trong production có thể phá quorum/cluster availability.
37. Image store của manager không tự chia sẻ với workers; dùng registry/pin digest và cấp quyền pull phù hợp.
38. Swarm tránh restart/disrupt tasks chỉ để cân bằng; new/replacement tasks mới theo scheduler, hoặc force update có kế hoạch.
39. Không. Ingress có thể nhận published port trên các node phù hợp; cần kiểm soát firewall/exposure của cluster.
40. Thử một image: `docker run`. Dev VM nhiều services: Compose. Multi-host web stateless có manager quorum/network/storage/CI/monitoring: cân nhắc Swarm.

## 28. Bài tập tình huống tổng hợp

### Tình huống A — “Đã có Swarm nên máy chủ không thể chết”

Một startup bật `docker swarm init` trên **một VPS**, tạo 5 web replicas và không có VM/backup khác. VPS mất điện. Có bao nhiêu instances còn phục vụ trên hệ thống đó?

**Phân tích:** khi **host duy nhất chết**, cả 5 replicas cùng mất; manager quorum 1/1 cũng không còn. Swarm API/desired state không làm vật lý host sống lại. Cần host redundancy/HA, ingress failover và dữ liệu phù hợp.

### Tình huống B — “Service 3/3, database vẫn trắng”

Một service database có 3 tasks do scale, tất cả chạy trên nodes khác nhau. Mỗi task gắn named volume có tên logic như nhau, dùng local driver. App thấy ba databases mới tinh.

**Phân tích:** local volumes ở các nodes **không chia sẻ cùng bytes**; scale DB theo Swarm không tạo database cluster. Phải thiết kế replication, storage topology, backup/restore và data consistency đúng.

### Tình huống C — “Manager mất quorum, web vẫn trả HTTP 200”

Cluster 3 managers mất hai manager, workers còn chạy web tasks. Người vận hành nghĩ Swarm vẫn healthy vì load balancer hoạt động.

**Phân tích:** service availability hiện tại có thể còn, nhưng control-plane quorum đã mất: không schedule replacements/updates ổn định được; cần khôi phục managers theo runbook, không reset cluster bừa.

### Tình huống D — “Container chạy trên node không có published port”

Một service publish ingress port 8080; node A không có web task nhưng client vẫn kết nối 8080 ở node A được.

**Phân tích:** đó là routing mesh hoạt động đúng. Nếu muốn chỉ node có task nhận trực tiếp published port, xem `mode=host` và thiết kế external LB/constraints; không coi ingress là lỗ hổng mặc định, nhưng phải kiểm soát firewall trên mọi node.

### Tình huống E — “Dockerfile build được, Stack không deploy”

`docker compose up --build` thành công trên manager, nhưng `docker stack deploy` service pending vì workers không pull được image local.

**Phân tích:** Compose đã build image vào **Engine local**, Stack cần image truy cập được từ worker. Cần build/push lên registry, pin digest, cấp quyền pull, kiểm tra platforms và network. Không đồng nhất Compose build với Swarm cluster image distribution.

### Tình huống F — “Node mới join, service không tự phân đều”

Một Swarm chạy 8 tasks trên hai nodes; node thứ ba join nhưng chưa có task nào. Team muốn chạy `docker service update --force` trực tiếp trên app production.

**Phân tích:** Swarm không tự di chuyển tasks chỉ để cân bằng; force update **recreates tasks**, có thể làm gián đoạn. Đánh giá placement, capacity, traffic/SLO, update policy và thực hiện maintenance có phê duyệt nếu thật sự cần.

### Tình huống G — “Manager là worker hay một máy khác?”

Single-node Swarm có node manager `Active`, service 2 replicas chạy ngay trên manager. Người học cho rằng scheduler sai vì manager không được chạy ứng dụng.

**Phân tích:** manager có thể cũng nhận tasks mặc định. Chỉ khi có chiến lược manager-only và workers khác phù hợp mới `Drain` manager. Trên một-node lab, drain sẽ làm tasks thiếu nơi chạy.

## Tài liệu tham khảo chính thức

Những tài liệu sau là nguồn chính thức của Docker cho các khái niệm và lệnh trong bài. Cần kiểm tra phiên bản Docker Engine/CLI và cập nhật khi tính năng, endpoint hoặc cú pháp thay đổi:

- [Docker Docs — Swarm mode overview](https://docs.docker.com/engine/swarm/): mục tiêu, khả năng và ranh giới Swarm mode.
- [Docker Docs — Run Docker Engine in swarm mode](https://docs.docker.com/engine/swarm/swarm-mode/): `swarm init`, node leader, CA và advertise address.
- [Docker Docs — Swarm mode key concepts](https://docs.docker.com/engine/swarm/key-concepts/): service/task/node, service discovery, routing mesh.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): manager, worker, Raft và availability.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): desired state, replicated và global services.
- [Docker Docs — Swarm task states](https://docs.docker.com/engine/swarm/how-swarm-mode-works/swarm-task-states/): task lifecycle và replacement.
- [Docker Docs — Raft consensus in swarm mode](https://docs.docker.com/engine/swarm/raft/): quorum và nhất quán cluster state.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): placement, resources, update policies, rollbacks.
- [Docker Docs — Use Swarm routing mesh](https://docs.docker.com/engine/swarm/ingress/): ingress vs host publishing, external load balancers.
- [Docker Docs — Manage swarm service networks](https://docs.docker.com/engine/swarm/networking/): overlay/ingress/docker_gwbridge và data plane.
- [Docker Docs — Manage sensitive data with secrets](https://docs.docker.com/engine/swarm/secrets/): service secrets, Raft và file mounts.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): `docker stack deploy` và giới hạn legacy Compose v3.
- [Docker Docs — Administer a swarm](https://docs.docker.com/engine/swarm/admin_guide/): manager quorum, maintain/recover và manager availability.
- [Docker Docs — Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): node status/availability, Drain và labels.
- [Docker Docs — Swarm tutorial](https://docs.docker.com/engine/swarm/swarm-tutorial/): multi-node prerequisites, ports/TLS/network setup.
- [Docker Docs — `docker swarm leave`](https://docs.docker.com/reference/cli/docker/swarm/leave/): cảnh báo `--force` và tác động tới quorum.
- [Docker Docs — `docker service create`](https://docs.docker.com/reference/cli/docker/service/create/): flags replicated/global, publish, resources, constraints.
- [Docker Docs — `docker service update`](https://docs.docker.com/reference/cli/docker/service/update/): rolling updates, `--force` và rollback.
- [Docker Docs — `docker service ps`](https://docs.docker.com/reference/cli/docker/service/ps/): tasks, nodes, current state và errors.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): deploy-related model và ranh giới Compose/Swarm implementation.

**Kết luận:** **Docker Swarm mode không chỉ là “chạy nhiều container trên một máy”**. Nó đưa vào **Swarm cluster membership, manager/worker roles, Raft quorum, desired service state, task scheduling/replacement, overlay networks, service discovery và deployment policies**. Tuy nhiên, **single-node Swarm vẫn có single-host failure domain**; replicas trên cùng node không bảo vệ khỏi host outage, và local volumes không tự sao chép theo task. `docker run` quản lý container cụ thể; `docker compose up` quản lý project trên Docker Engine được chọn; `docker service`/`docker stack` quản lý services/tasks theo Swarm orchestrator. Chỉ chọn Swarm khi thật sự cần phạm vi điều phối đó và sẵn sàng vận hành quorum, network, image registry, storage, secrets, monitoring và recovery. Với môi trường một host không cần orchestration đa máy, Compose thường là điểm khởi đầu phù hợp hơn.







