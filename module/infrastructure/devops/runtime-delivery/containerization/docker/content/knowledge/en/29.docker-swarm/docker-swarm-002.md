# Vai trò manager, worker, node và service

## 1. Docker Swarm giải quyết bài toán gì?

Khi chỉ có một Docker Engine, bạn có thể dùng `docker run` để tạo container và `docker compose up` để quản lý nhiều container cùng ứng dụng trên một host. Khi hệ thống cần **triển khai dịch vụ qua nhiều Docker Engines**, tự quyết định đặt container ở máy nào, duy trì số bản sao mong muốn và thay thế task khi node hỏng, cần một lớp điều phối. **Docker Swarm mode** là khả năng điều phối tích hợp trong Docker Engine nhằm tổ chức nhiều Docker hosts thành một **swarm** và quản trị các ứng dụng qua đối tượng **service**.

Ví dụ: Hệ thống có ba máy Linux đều chạy Docker Engine. Bạn muốn dịch vụ `api` luôn có bốn bản sao; khi một máy ngừng hoạt động, scheduler cần cố gắng tạo các bản sao thay thế trên những máy còn điều kiện. Thay vì SSH vào từng máy và `docker run` thủ công, bạn khai báo **desired state** của service cho manager. Swarm phân phối các task xuống những node được phép chạy, còn worker nhận nhiệm vụ và chạy container.

```mermaid
flowchart TB
    Operator["Operator / CI\nDocker CLI/API"] --> Manager["Swarm manager\nControl plane"]
    Manager --> Raft["Raft desired state\nservice specs / membership"]
    Manager --> Scheduler["Orchestrator + scheduler"]
    Scheduler --> NodeA["Node A\nmanager có thể chạy task"]
    Scheduler --> NodeB["Node B\nworker"]
    Scheduler --> NodeC["Node C\nworker"]
    NodeA --> TaskA["api task 1"]
    NodeB --> TaskB["api task 2"]
    NodeB --> TaskC["api task 3"]
    NodeC --> TaskD["api task 4"]
```

Điểm mấu chốt: **node không đồng nghĩa worker**, **manager không đồng nghĩa máy chỉ quản lý**, **service không đồng nghĩa một container**, và **task không đồng nghĩa một container sẽ sống mãi**. Một node có một role ở thời điểm hiện tại (`manager` hoặc `worker`); manager thường đồng thời có thể thực thi workload nếu availability cho phép. Một service có thể sinh ra nhiều task, mỗi task gắn với một container cụ thể ở một thời điểm.

Chủ đề này thuộc chương **Docker Swarm** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nó kết nối kiến thức Docker Engine, container lifecycle, image, networking, volumes, Compose, bảo mật chuỗi cung ứng và vận hành hệ thống bằng câu hỏi: **Ai ra quyết định, ai thực thi, và điều gì được duy trì khi một node hay container thay đổi?**

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa swarm, node, manager, worker, service, task và container; vẽ đúng quan hệ giữa chúng.
2. Phân biệt **node role**, **node availability**, **node status** và **manager status**, tránh kết luận sai từ `docker node ls`.
3. Hiểu manager giữ desired state và thực hiện điều phối dựa trên Raft quorum; worker nhận task và báo trạng thái.
4. Giải thích replicated service và global service, số replicas mong muốn và vòng đời task thay thế.
5. Dùng `docker swarm init`, `docker node ls`, `docker service create/ls/ps/inspect/scale` trong lab một node được phép.
6. Biết cách kết nạp node bằng join tokens và vì sao manager join token cần được bảo vệ đặc biệt.
7. Đánh giá scheduling constraints, placement preferences, node labels và thao tác `Active/Pause/Drain`.
8. Phân tích tác động của manager mất quorum, worker mất kết nối, image không pull được, service pending hoặc rollout lỗi.
9. Phân biệt mạng overlay/ingress/service discovery và các lưu ý về persistent data khi task chuyển node.
10. Lập checklist quản trị tối thiểu: manager quorum, quyền control plane, bảo vệ secrets, năng lực worker, cập nhật/rollback và bằng chứng kiểm chứng.

> **Phạm vi:** Nội dung áp dụng cho **Docker Engine Swarm mode** (lệnh `docker swarm`, `docker node`, `docker service`, `docker stack`). Đây không phải toàn bộ sản phẩm Kubernetes và cũng không đánh đồng `docker compose up` với triển khai Swarm. Lab ở phần sau chỉ dành cho Docker Engine/lab được phép, không chạy trên production. Các output minh họa không phải kết quả thực thi thật.

## 2. Bảy khái niệm cần phân biệt trước khi vận hành

### 2.1. Bảng thuật ngữ

| Khái niệm | Là gì? | Ai tạo/quản lý? | Đừng nhầm với |
| --- | --- | --- | --- |
| **Swarm** | Cụm các Docker Engines tham gia cùng control plane | Khởi tạo/join qua Swarm mode | Chỉ một Docker network hoặc một Compose project |
| **Node** | Một Docker Engine instance tham gia swarm, có node ID | Manager ghi nhận membership; Engine có trạng thái local | Một container, một service hoặc một máy chỉ có role worker |
| **Manager** | Node có vai trò quản lý: API điều phối, Raft state, scheduling | Manager quorum/election; operator quản trị | “Máy không bao giờ chạy container ứng dụng” |
| **Worker** | Node có vai trò thực thi task được manager phân công và báo trạng thái | Manager phân phối; worker agent thực thi | Một process bên trong service hay một task |
| **Service** | Khai báo ứng dụng **mong muốn chạy như thế nào**: image, mode, ports, replicas, mounts, networks, policies | Operator/CI tạo thông qua manager | Một container duy nhất hoặc Docker Compose project |
| **Task** | Đơn vị công việc được scheduler gán vào node; với container service thường dẫn đến một container | Swarm orchestrator tạo/thay thế theo service spec | Container ID bất biến hoặc job luôn tái sử dụng |
| **Container** | Process/runtime instance thực thi tác vụ trên Docker Engine cụ thể | Worker/manager Engine chạy theo task | Desired state của service |

**Container** được tách khỏi **task** để chỉ rõ sự khác nhau giữa đơn vị công việc do Swarm điều phối và đối tượng runtime mà Docker Engine thực thi. Khi task bị thay thế, cả task ID lẫn container ID có thể đổi.

### 2.2. Quan hệ một-nhiều trong một swarm

```mermaid
flowchart LR
    S["Swarm"] --> N1["Node M1\nmanager"]
    S --> N2["Node W1\nworker"]
    S --> N3["Node W2\nworker"]
    S --> Spec["Service api\nreplicas=3"]
    Spec --> T1["Task slot 1"]
    Spec --> T2["Task slot 2"]
    Spec --> T3["Task slot 3"]
    T1 --> C1["Container A\non M1"]
    T2 --> C2["Container B\non W1"]
    T3 --> C3["Container C\non W2"]
```

Một task có lịch sử trạng thái, và khi task thất bại Swarm có thể tạo task **thay thế** với task ID/container ID mới. Trong vận hành, service name là định danh logic; các task IDs và container IDs có thể đổi qua restart, update, rescheduling hay node failure.

**Ví dụ thực tế:** `api` có `replicas=3`; một container trên W1 crash. Manager quan sát desired state không còn được thỏa mãn, tạo task mới theo restart/update policy và điều kiện scheduling. Người dùng vẫn gọi cùng logical service (theo service discovery/published endpoint), nhưng instance thực thi mới có thể khác.

### 2.3. Control plane khác data plane

- **Control plane:** API quản trị Swarm, membership, Raft desired state, manager leader, scheduler, service specs, decisions về placement và reconciliation.
- **Execution/data plane:** Process/container đang chạy, các request ứng dụng, service traffic, network overlay/ingress, runtime volumes và host resources.

Manager thuộc control plane nhưng cũng có Docker Engine để chạy task **nếu node cho phép**. Worker chủ yếu thực thi task. Một worker không có quyền thực hiện Swarm management API như tạo service trên cụm; một operator phải gửi những lệnh đó tới manager được ủy quyền.

### 2.4. Desired state khác observed state

Ví dụ service được yêu cầu bốn replicas:

```text
Desired state:  4 task slots đang chạy
Observed state: 3 task running, 1 task pending (chưa đủ resource)
```

Service spec vẫn chứa `replicas=4`, nhưng thực tế mới có ba container hoạt động. Điều này **không tự có nghĩa scheduler lỗi**; có thể một node đang `Drain`, constraint không khớp, image không pull được, không đủ CPU/memory reservation hoặc mạng/storage chưa đáp ứng.

Để kiểm tra, cần đồng thời xem service spec, task history và node state. Đừng kết luận service đã đạt mục tiêu chỉ vì `docker service create` trả về service ID.

## 3. Manager: thành phần điều phối và lưu trạng thái cụm

### 3.1. Manager thực hiện những việc gì?

Manager node đảm nhận các chức năng chính:

1. **Nhận lệnh quản trị:** `docker service create/update/rm`, `docker node update`, `docker stack deploy` và các thao tác cluster.
2. **Duy trì desired state:** service specs, configs/secrets, node membership và các metadata được quản lý trong Swarm.
3. **Orchestration:** so desired state với tình trạng thực tế, quyết định tạo/thay task khi cần.
4. **Scheduling:** chọn các node thích hợp theo node availability, placement constraints, resources và policies.
5. **Quản lý cluster membership:** cấp/kiểm soát join token, promotion/demotion, quản trị managers.
6. **Phối hợp high availability:** các managers dùng Raft consensus để giữ trạng thái control plane nhất quán.

Manager không phải “controller chạy một vòng lệnh rồi ngừng”; desired state reconciliation diễn ra liên tục khi có thay đổi service/node/task. Một node là manager vẫn có thể chạy containers ứng dụng giống worker nếu availability đang `Active`.

### 3.2. Leader và follower managers

Một swarm có nhiều manager sử dụng Raft. Tại một thời điểm bình thường có **một leader manager** thực hiện các thao tác lãnh đạo cần thiết; các manager khác tham gia consensus và có thể tiếp nhận vai trò leader nếu được bầu khi đủ quorum.

Khi xem `docker node ls`, manager status có thể mang các giá trị như `Leader`, `Reachable` hoặc `Unavailable` tùy tình huống và phiên bản. Không được nhầm:

- **Node role = manager:** thành viên của control plane.
- **Manager status = Leader/Reachable/...:** vị thế/khả năng liên hệ trong manager set.
- **Node status = Ready/Down/...:** Docker Engine/node còn hoạt động/được thấy như thế nào.
- **Availability = Active/Pause/Drain:** scheduler có được phép đặt **task** mới/tiếp tục chạy task trên node đó không.

Một manager follower có trạng thái `Reachable` vẫn là manager, không phải worker. Manager leader bị `Drain` vẫn có thể là leader; nó chỉ không nhận workload tasks mới và các task hiện có được xử lý theo drain rules.

### 3.3. Manager có thể chạy workload hay không?

**Có, mặc định manager node thường có availability `Active` và có thể được scheduler gán task.** Đây là điểm quan trọng khi lab chỉ có một node: node duy nhất vừa là manager leader vừa thực thi tất cả tasks.

Trong production, đôi khi người vận hành chọn **dedicated managers**: đặt manager availability thành `Drain` để giảm ảnh hưởng của workload tới control plane và hạn chế attack surface. Tuy nhiên:

- `Drain` **không demote** manager thành worker.
- `Drain` không tự xóa membership hay Raft state của manager.
- Khi có ít worker hoặc thiếu resources, draining manager có thể làm replicas pending hoặc giảm capacity.
- Một manager role không tự bảo đảm high availability; cần thiết kế quorum, backup, network và tài nguyên phù hợp.

### 3.4. Manager có phải nguồn sự thật duy nhất về trạng thái runtime?

Manager giữ **desired state** và nhận task/node status reports. Nhưng dữ liệu runtime chi tiết như application files, writable layers, local volumes, logs và host metrics tồn tại trên các node thực thi. Chỉ vì manager biết service có ba replicas không có nghĩa manager lưu bản sao dữ liệu ứng dụng từ cả ba worker.

Muốn điều tra crash trên worker, bạn có thể cần `docker service ps` tại manager, service logs (nếu logging driver hỗ trợ) và logs/metrics trên **node thực thi**. Với volumes sử dụng local driver, task chuyển máy có thể thấy dữ liệu khác hoặc không thấy data ban đầu.

### 3.5. Manager có bề mặt bảo mật cao hơn worker

Manager nắm cluster state và có quyền thay đổi deployment, secrets/configs và membership theo cơ chế Swarm. Vì vậy:

- Chỉ cấp quyền Docker API/SSH quản trị manager cho người hoặc CI được ủy quyền.
- Bảo vệ join tokens, certificates/CA và Raft state, có quy trình backup/unlock keys khi dùng autolock.
- Không gắn Docker socket manager tùy tiện vào application containers.
- Theo dõi leader changes, manager availability, quorum và audit các lệnh update/demote/drain.
- Hạn chế workload không tin cậy trên manager bằng capacity planning/Drain theo kiến trúc đã duyệt.

**Manager role là ranh giới quyền và tính sẵn sàng control plane**, không phải chỉ một cột để phân loại host trong bảng.

## 4. Worker: thực thi task và báo trạng thái, không điều phối cụm

### 4.1. Worker thực hiện những việc gì?

Worker node chạy Docker Engine và Swarm worker agent. Nó:

- Gia nhập swarm bằng **worker join token** và được manager chấp nhận theo cơ chế bảo mật Swarm.
- Nhận assignment/task specs từ manager.
- Kéo image cần thiết từ registry theo quyền/khả năng có sẵn, tạo container và chạy process.
- Báo trạng thái task/node và phản hồi các lệnh điều phối.
- Thực thi networking, filesystem mounts, cgroups và runtime constraints trên **máy worker**.

Worker không tham gia Raft consensus như manager và không có quyền xử lý các thao tác manager-only của Swarm control plane. Nó vẫn có Docker Engine API **cục bộ** để người có quyền trên host đó quan sát/quản lý containers theo chính sách, nhưng khả năng truy cập Docker socket local không đồng nghĩa đã được ủy quyền thay đổi cluster service spec.

### 4.2. Worker không tự chọn desired state của service

Nếu một service `api` được yêu cầu `replicas=4`, worker không tự quyết định tăng lên 6 hay giảm xuống 2. Manager/scheduler phân công các tasks dựa trên service spec.

Nếu operator trên worker dùng `docker stop` đối với một task container, Swarm thường nhận ra task không còn chạy và cố tạo task khác để đáp ứng desired state theo policy. Vì vậy **không dùng docker stop/rm một task container như cách chính thức để scale service**. Hãy dùng `docker service scale` hoặc `docker service update` qua manager.

### 4.3. Worker mất kết nối với manager

Một worker có thể không liên lạc được với manager vì mạng lỗi. Khi đó:

- Các containers/tasks đang chạy trên worker có thể tiếp tục hoạt động trong điều kiện local runtime vẫn khỏe.
- Manager có thể đánh dấu node `Down` và tìm cách thay task theo thông tin nó có và các node khác khả dụng.
- Trong network partition, việc xác định task/traffic thực sự đang ở đâu có thể phức tạp; **không được giả định tức thì không còn instance chạy trên node mất kết nối**.
- Khi kết nối phục hồi, Swarm cần hòa giải state, nên có thể thấy task history và các instances được thay thế.
- Phải đối chiếu service/task state tại manager với host metrics/logs và network state khi điều tra.

Không khẳng định worker mất kết nối đồng nghĩa mọi containers trên đó đã dừng. Ngược lại, worker đang chạy containers không chứng minh service vẫn có đủ quorum để thay đổi desired state.

### 4.4. Các resource constraints vẫn có hiệu lực ở worker

Node worker có CPU/RAM/disk/OS/architecture riêng. Scheduler sử dụng các thông tin resources và `reservations`/placement settings để chọn node, nhưng Docker Engine thực thi limits và chịu ảnh hưởng thực tế của host filesystem, networking và storage. Nếu image chỉ có `linux/amd64` mà worker là `linux/arm64`, task có thể lỗi pull/exec ngay cả khi manager thấy worker `Ready`.

Phân biệt rõ:

- **Node Ready:** node/agent được Swarm quan sát là sẵn sàng giao tiếp.
- **Node Active:** scheduler được phép đặt workload tasks.
- **Task Running:** process/container cụ thể đã vào trạng thái Running.
- **Ứng dụng healthy:** healthcheck, metrics và bài test nghiệp vụ đạt mục tiêu.

Bốn điều này không tương đương; cần quan sát từng tầng.

## 5. Node: role, status, availability và manager status là bốn trục khác nhau

### 5.1. Đọc `docker node ls` trên manager

Trên manager có quyền và một swarm đã khởi tạo:

```bash
docker node ls
```

Bảng giả định để giải thích các cột:

```text
ID                            HOSTNAME    STATUS  AVAILABILITY  MANAGER STATUS
m1... *                       manager-1   Ready   Active        Leader
m2...                         manager-2   Ready   Drain         Reachable
w1...                         worker-1    Ready   Active
w2...                         worker-2    Down    Active
```

Đây **không phải kết quả thực thi** của worker. Phân tích:

- `manager-1`: manager leader và được phép chạy tasks.
- `manager-2`: manager vẫn reachable trong Raft, nhưng bị `Drain` nên không phục vụ workload scheduling; nó **không biến thành worker**.
- `worker-1`: worker Ready/Active, ứng viên chạy tasks khi đáp ứng constraints.
- `worker-2`: cấu hình availability Active nhưng node status Down; **không thể** dùng Availability Active để khẳng định node đang khỏe.
- Dấu `*` thường đánh dấu node hiện tại liên quan CLI/manager khi lệnh chạy; nó không phải số replicas của service.

### 5.2. Node role: `manager` hay `worker`

Role là **trách nhiệm trong swarm**:

| Role | Có tham gia Raft manager consensus? | Có thể chạy workload task? | Thực hiện quản trị Swarm service/node? |
| --- | --- | --- | --- |
| Manager | Có | Có, nếu availability/resources cho phép | Có, theo Docker API authorization |
| Worker | Không | Có, nếu availability/resources cho phép | Không thực hiện manager-only Swarm commands |

Promotion/demotion cần người có quyền manager và phải tuân thủ chiến lược quorum. Không demote leader hoặc đa số managers tùy tiện trong production; quorum có thể mất và control plane không thể nhận updates.

### 5.3. Node status: khả năng liên lạc của node

Các trạng thái được thấy có thể gồm `Ready`, `Down` hoặc các trạng thái chuyển tiếp/unknown tùy Docker Engine và thời điểm quan sát. `Ready` nói rằng node được control plane coi là sẵn sàng; nó **không bảo đảm**:

- Disk của node còn đủ để pull image.
- Healthcheck của service healthy.
- Registry credentials/architecture phù hợp.
- Volume/network dependencies sẵn sàng.
- Node đang Active thay vì Drain.

### 5.4. Availability: `Active`, `Pause`, `Drain`

| Availability | Có nhận task mới? | Task đang chạy bị xử lý thế nào? | Dùng khi nào? |
| --- | --- | --- | --- |
| `Active` | Có, nếu scheduler chọn được | Tiếp tục theo service policy | Vận hành bình thường |
| `Pause` | Không đặt thêm task mới lên node | Tasks đang chạy thường tiếp tục, không bị drain | Tạm dừng placement mới để đánh giá năng lực |
| `Drain` | Không | Swarm dừng tasks được điều phối trên node đó và cố tạo thay thế ở node khác nếu phù hợp | Bảo trì/di chuyển workload, không muốn node phục vụ tasks |

Đặc biệt:

- `Pause` **không** giống `docker pause container`; nó là **availability của Swarm node** ảnh hưởng scheduler, không đóng băng CPU/process của containers đang chạy.
- `Drain` có thể làm tasks của **replicated và global services** trên node bị dừng/di chuyển theo semantics service. Nếu không có node đích phù hợp, service sẽ thiếu replicas hoặc pending.
- `Drain` trên một manager **không tự loại manager khỏi Raft quorum**.
- `Active` không tự khởi động lại container đã lỗi nếu policy/service không cho hoặc image/resources không phù hợp.

### 5.5. Manager status: `Leader` khác `Reachable`

Ở manager node, `MANAGER STATUS` thể hiện tình trạng vai trò trong manager consensus (ví dụ `Leader`, `Reachable`, `Unavailable`). Worker thường không có giá trị trong cột này.

Một node `Ready`, `Drain`, `Leader` là hoàn toàn có thể: manager còn sống, đang lãnh đạo, nhưng **không chạy workload tasks theo scheduling policy**. Nếu nhìn cột Drain rồi kết luận “manager hỏng” là sai; nếu nhìn Leader rồi kết luận “manager có thể nhận task mới” cũng sai.

### 5.6. Node ID khác hostname, task ID khác container ID

Hostname có thể đổi hoặc trùng tên trong hệ thống quản trị; container có thể recreate, task ID đổi; service name vẫn được giữ. Khi ghi incident:

- Lưu **node ID**/hostname để biết máy thực thi.
- Lưu **service name/ID** để biết desired state.
- Lưu **task ID**/slot/state, node và error.
- Lưu **container ID** tại worker nếu cần inspect process.
- Lưu timestamp và image digest/version.

Không dùng một hostname hoặc một container ID như khóa duy nhất của mọi lớp đối tượng.

## 6. Service và task: desired state được biến thành containers như thế nào?

### 6.1. Service là khai báo logic, không phải một container

Một **Swarm service** chứa các thuộc tính như:

- Image reference/digest sẽ chạy.
- Mode: `replicated`, `global` hoặc các biến thể job mode khi Engine hỗ trợ.
- Số replicas mong muốn nếu là replicated service.
- Command/entrypoint, environment, configs/secrets, mounts.
- Network attachments, published ports và endpoint mode.
- Resource reservations/limits, placement constraints/preferences.
- Restart policy, update configuration và rollback configuration.

Ví dụ CLI cho service có ba replicas:

```bash
docker service create \
  --name example-api \
  --replicas 3 \
  --replicas-max-per-node 2 \
  --restart-condition any \
  alpine:3.21 \
  sleep 86400
```

**Chỉ minh họa cú pháp; không thực thi trên swarm production.** `alpine:3.21` không phải HTTP API; task chỉ chạy `sleep` để dễ quan sát. `--replicas-max-per-node` có thể chỉ được hỗ trợ trong các Engine/CLI version nhất định; kiểm tra `docker service create --help`. Khi một cluster có ít node và giới hạn mỗi node quá nhỏ, số task mong muốn có thể không được lập lịch đủ.

Service spec có thể xem qua:

```bash
docker service inspect --pretty example-api
docker service inspect --format '{{json .Spec.Mode}}' example-api
```

Không suy một tên service là một container ID bất biến. Kể cả `replicas=1`, khi task chết có thể có replacement task với ID khác.

### 6.2. Replicated service

Ở **replicated mode**, bạn yêu cầu `N` bản sao, ví dụ:

```text
Service api: replicas=4
  slot api.1 -> task A -> node worker-1
  slot api.2 -> task B -> node worker-2
  slot api.3 -> task C -> node manager-1 (Active)
  slot api.4 -> task D -> node worker-2
```

Swarm cố đạt con số `N` theo constraints/resources/update policy; nó **không bảo đảm tự trải đều** tasks trên mỗi node nếu không có placement policies phù hợp. Một node có thể nhận nhiều replicas nếu đủ điều kiện.

Nếu task A thất bại:

```text
api.1 task A    Failed / Shutdown / ...
api.1 task A2   Running (replacement)
```

Task slot logic có thể còn, nhưng task ID/container ID mới. Lệnh `docker service ps` có thể hiển thị cả các task cũ lẫn task hiện tại, tùy history limit; đừng cộng mọi dòng trong bảng thành “số containers đang chạy”.

### 6.3. Global service

Ở **global mode**, mục tiêu thường là **một task trên mỗi node đủ điều kiện** (theo eligibility, constraints/availability), thay vì đặt một con số replicas cố định:

```bash
# Chỉ xem cấu trúc lệnh; không deploy agent vào cluster thật khi chưa phê duyệt.
docker service create \
  --name demo-node-agent \
  --mode global \
  --constraint 'node.role==worker' \
  alpine:3.21 sleep 86400
```

Nếu có ba workers Ready/Active phù hợp, Swarm cố tạo task trên từng worker. Khi một worker mới đủ điều kiện gia nhập, global service có thể nhận thêm task. Khi node Drain hoặc không còn phù hợp, task trên đó có thể dừng. **Global service không chạy “một bản sao cho mỗi CPU” hay “một bản sao cho mỗi manager” trừ khi constraints quyết định như vậy.**

Dạng workload phổ biến là agent quan sát node, log collector hoặc thành phần cần có mặt ở từng host. Tuy nhiên, agent cũng cần giới hạn quyền truy cập Docker socket, host files và networking; chế độ `global` không tự cấp phép hoặc bảo đảm an toàn.

### 6.4. Tasks không phải object để tùy ý cập nhật tại chỗ

Task là đơn vị thực thi được điều phối từ service spec. Một task cụ thể khi thất bại thường được đánh dấu kết thúc và thay bằng task mới; **không nên nghĩ Swarm sửa task ID cũ thành task mới**.

```bash
docker service ls
docker service ps example-api
docker service ps --no-trunc example-api
docker service inspect --pretty example-api
```

Các cột của `service ps` thường cho thấy task ID/name, image, node, desired state, current state, error và ports tùy định dạng/phiên bản. `--no-trunc` hữu ích khi error text hoặc image digest bị cắt ngắn.

Một service có thể báo `REPLICAS 2/4`; đây là dấu hiệu chỉ hai trên bốn replicas mong muốn đạt trạng thái quan sát phù hợp. Hãy xem task history `Current State`/`Error` thay vì “scale thêm hai” mà chưa biết các task thiếu đang bị pending.

### 6.5. Scale khác update image và khác restart container

Để thay số replicas:

```bash
docker service scale example-api=5

# Cách tương đương về mục đích:
docker service update --replicas 5 example-api
```

Các lệnh này thay **service desired state**. Manager tạo hoặc loại bớt tasks để tiến đến số bản sao mới.

Để thay image:

```bash
# Placeholder, chỉ dùng khi đã có image hợp lệ trong registry.
docker service update \
  --image registry.example.com/team/api:2.0.0 \
  example-api
```

Swarm sẽ rollout thay đổi theo update policy, tạo replacement tasks sử dụng image mới. Image tag có thể mutable; với phát hành cần pin/ghi digest và policy pull/auth để các nodes nhận **đúng artifact**. Swarm không tự build Dockerfile từ source trên từng worker khi bạn update service image.

Còn `docker restart <container>` ở một worker chỉ can thiệp runtime instance; nó không phải phương thức thay service spec và có thể làm Swarm tạo task thay thế tùy policy.

### 6.6. Global job và replicated job không phải long-running service

Một số phiên bản Docker Engine hỗ trợ **job modes** như `replicated-job` hoặc `global-job` cho task chạy đến khi hoàn thành, khác long-running replicated/global services. Không mặc định mọi Engine có cùng support/cú pháp. Bài này tập trung hai chế độ dài hạn truyền thống vì đó là nền tảng để phân biệt manager/worker/node/service.

Nếu job mode được sử dụng, phải xét **completion semantics**, retries, concurrency và cleanup theo phiên bản, thay vì dựa vào giả định “mỗi task sẽ chạy liên tục mãi”.

## 7. Scheduler: manager chọn node như thế nào?

### 7.1. Các bước ra quyết định

Một cách nhìn giản lược:

```mermaid
flowchart TD
    Spec["Service desired state\nimage + mode + replicas"] --> Need["Còn thiếu task cần tạo?"]
    Need --> Eligible["Lọc các nodes đủ điều kiện\nReady / Active"]
    Eligible --> Constraints["Placement constraints\nrole / labels / platform"]
    Constraints --> Resources["Resource reservations\nvà điều kiện phù hợp"]
    Resources --> Pref["Placement preferences\nphân bố theo topology"]
    Pref --> Assign["Assign task đến node"]
    Assign --> Worker["Engine pull image,\ncreate/start container"]
    Worker --> Report["Task status -> manager"]
    Report --> Reconcile["Orchestrator so desired/observed"]
    Reconcile --> Need
```

Scheduler không tạo “máy ảo mới” nếu không đủ node, cũng không tự mở rộng disk hay sửa image platform. Nếu constraints khiến không có node phù hợp, task có thể ở trạng thái `Pending`/không được đặt, chứ không có một hành động tự sửa tất cả điều kiện.

### 7.2. Node role là một placement constraint có thể dùng

Giả sử cần app chỉ chạy trên workers:

```bash
docker service create \
  --name worker-only-demo \
  --constraint 'node.role==worker' \
  --replicas 2 \
  alpine:3.21 sleep 86400
```

Nhưng **lab một node manager ở mục 10 không có worker**, nên lệnh này sẽ không có node để chạy tasks. Đây là một ví dụ **chỉ áp dụng trên cluster thực sự có workers** và được cho phép.

Quan trọng: Sử dụng constraint `node.role==worker` **không biến manager thành worker**; nó chỉ lọc nơi service được đặt. Khi cần dedicated managers, dùng kết hợp node availability `Drain` trên managers (theo plan) và workers Active phù hợp.

### 7.3. Labels giúp diễn đạt topology có chủ đích

Trên manager có quyền:

```bash
# Chỉ ví dụ, không tự áp dụng lên cluster thật.
docker node update --label-add zone=az1 worker-1
docker node update --label-add workload=web worker-1
```

Service có thể yêu cầu:

```bash
docker service create \
  --name zone-demo \
  --constraint 'node.labels.workload==web' \
  --replicas 2 \
  alpine:3.21 sleep 86400
```

Nhãn `node.labels.*` do manager/operator quản trị khác với engine labels hoặc hostname. Nếu dùng labels cho security-sensitive placement, phải **kiểm soát ai được sửa labels**: người có quyền manager có thể thay đổi policies phân phối workload.

Một constraint không phù hợp sẽ làm task pending, dù worker `Ready` và còn CPU/RAM. Đừng tự bỏ placement rules bảo vệ dữ liệu hoặc residency chỉ để đủ replicas; cần hiểu lý do policy.

### 7.4. Placement preferences giúp phân bố, không thay constraints cứng

Swarm có thể hỗ trợ preference `spread` theo node label, ví dụ:

```bash
docker service create \
  --name spread-demo \
  --replicas 4 \
  --placement-pref 'spread=node.labels.zone' \
  alpine:3.21 sleep 86400
```

Ý nghĩa mong đợi: cố gắng phân bố replicas qua các nhóm zone nếu các nodes có nhãn và đủ điều kiện. **Preference là gợi ý phân bố**, không phải cam kết “mỗi zone đúng hai replicas” trong mọi điều kiện. Muốn residency/security boundary cứng, dùng constraints chính xác và kiểm tra khả năng scheduling.

### 7.5. Resource reservations và limits có mục tiêu khác nhau

Một service có thể khai báo:

```bash
docker service create \
  --name resource-demo \
  --replicas 2 \
  --reserve-cpu 0.25 \
  --reserve-memory 64M \
  --limit-cpu 1 \
  --limit-memory 256M \
  alpine:3.21 sleep 86400
```

- **Reservation:** scheduler xem đây là nhu cầu tài nguyên dành cho placement; nếu không đủ advertised capacity, task có thể pending.
- **Limit:** cgroup/runtime kiểm soát mức tiêu thụ ở node khi task chạy, phụ thuộc OS/kernel/Engine.
- Task `Running` không chứng minh process không chạm memory limit hay OOM; cần logs/metrics.
- Swarm manager không thể thay RAM vật lý của worker; nó chọn node theo khả năng và chính sách.

### 7.6. Có thể có nhiều replicas trên một node

Swarm không mặc định đồng nghĩa high availability ở cấp host. Nếu đặt `replicas=3` nhưng chỉ có **một worker**, cả ba có thể chạy trên worker đó (nếu settings cho phép). Khi worker hỏng, cả ba cùng mất. Cần có nhiều failure domains, placement, node counts và health/load-balancer phù hợp với mục tiêu HA thực sự.

**Số replicas là khả năng ứng dụng có nhiều instances, không tự là bảo đảm availability.** Có thể kết hợp `--replicas-max-per-node`, placement preferences và đa node, nhưng phải kiểm chứng số tasks Running và vị trí thật.

## 8. Raft consensus và manager quorum: điều gì xảy ra khi manager lỗi?

### 8.1. Vì sao manager cần consensus?

Nhiều managers cùng nhìn service specs/membership. Nếu hai managers tùy ý ghi hai phiên bản desired state đối lập, cụm có thể triển khai không nhất quán. Swarm dùng Raft consensus để bầu leader, đồng thuận các thay đổi control-plane quan trọng và duy trì trạng thái quản trị nhất quán.

**Raft bảo vệ consistency của cluster state**, không tự sao chép file database trong volumes hay nhân bản HTTP session của ứng dụng. Nó không thay backups của persistent data và không thay ứng dụng tự thiết kế HA.

### 8.2. Quorum là đa số managers

Với `N` manager nodes, quorum yêu cầu:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Ví dụ:

| Số managers | Quorum cần | Số managers có thể mất mà vẫn còn quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Đây là mô hình số lượng manager còn **liên lạc/đủ điều kiện** trong quorum, không bảo đảm ứng dụng không downtime khi mất một node. Quorum yêu cầu đa số, nên số managers lẻ như 3 hoặc 5 thường hiệu quả hơn số chẵn tương ứng về khả năng chịu lỗi. **Nhiều managers hơn không phải lúc nào cũng tốt hơn**: tăng overhead consensus, network requirements và complexity.

### 8.3. Mất quorum ảnh hưởng gì?

Ví dụ cluster ba managers, hai managers không thể liên lạc/đã hỏng. Một manager còn lại không còn quorum. Kết quả có thể:

- Cluster không thể nhận các thay đổi quản trị bình thường như tạo service, scale, cập nhật spec hay membership.
- Không thể điều phối/reconcile thay task theo cách bình thường khi yêu cầu manager consensus không đáp ứng.
- **Các task containers đã chạy trên nodes vẫn có thể tiếp tục chạy** nếu worker/runtime/network còn hoạt động; ứng dụng không tự động dừng toàn bộ chỉ vì control plane mất quorum.
- Khi node lỗi hoặc cần rollout, control plane bị suy giảm nên tính sẵn sàng dịch vụ có thể xấu đi.
- Muốn phục hồi cần khôi phục manager connectivity/quorum hoặc quy trình disaster recovery có rủi ro riêng; không chạy các thao tác `--force-new-cluster` tùy tiện trên production.

Mất quorum là **sự cố control plane**. Nó có thể khiến data plane đang chạy tiếp tục nhưng không thể thực hiện cập nhật và tự chữa lành đầy đủ.

### 8.4. Leader lỗi khác mất quorum

Với ba managers đang khỏe, mất leader không nhất thiết làm mất quorum: hai manager còn lại có thể bầu leader mới. Trong thời gian bầu cử, một số thao tác control plane có thể tạm gián đoạn. Nếu cả hai managers khác cũng mất liên lạc hoặc số còn lại dưới quorum, leader mới không thể được bầu theo cách bình thường.

Không suy “`MANAGER STATUS=Unavailable` của một manager” đồng nghĩa toàn swarm mất quorum; cần xem **còn bao nhiêu manager có thể liên lạc và có leader hợp lệ**.

### 8.5. Dedicated managers, phân bố failure domains và recovery

Thiết kế tham khảo production:

- Ba hoặc năm managers theo nhu cầu HA, trải qua nhiều hosts/failure domains và mạng tin cậy.
- Tránh triển khai số managers vượt mức cần thiết hoặc đặt toàn bộ managers trên cùng host/ổ đĩa/rack nếu cần chống lỗi chung.
- Quản lý certificates, join tokens, Raft encryption at rest/autolock và backup theo policy.
- Giới hạn workload trên managers khi control plane cần tài nguyên ổn định; `Drain` làm được mục đích scheduling nhưng không thay isolation/security.
- Theo dõi leader changes, nodes Down, manager quorum risk, disk và network latency.
- Có runbook duyệt cho manager promotion/demotion, thay manager hỏng và khôi phục cluster.

Một manager duy nhất **phù hợp cho lab học tập**, nhưng là điểm lỗi đơn lẻ đối với control plane. Không lấy kết quả lab một manager làm bằng chứng cụm production đã HA.

## 9. Gia nhập swarm, thay role và duy trì node availability

### 9.1. Swarm initialization và join tokens

Một Docker Engine được khởi tạo Swarm mode bằng `docker swarm init` và trở thành **manager đầu tiên/leader** khi thành công. Node mới có thể join qua token tương ứng:

- **Worker join token:** kết nạp node với role worker.
- **Manager join token:** kết nạp node vào manager set; rủi ro cao hơn vì node mới tham gia control plane/Raft.

Trên một **manager đã có quyền**, có thể đọc hướng dẫn join (đầu ra chứa tokens, cần bảo mật):

```bash
# NHẠY CẢM: có thể in token, không chia sẻ vào logs/tickets công khai.
docker swarm join-token worker
docker swarm join-token manager
```

Thực tế lệnh hướng dẫn thường có `docker swarm join --token <TOKEN> <MANAGER_ADDR>:2377`. Token cần được bảo vệ như cluster enrollment credential. Không ghi token vào Git repository, Dockerfile, chat công khai hoặc log CI. Với production, chỉ manager owner có thẩm quyền mới được phép cấp manager tokens.

### 9.2. Promotion và demotion thay role, không thay availability

Các lệnh dùng trên manager được cấp quyền:

```bash
# Cú pháp quản trị; không chạy trên production khi chưa có change plan.
docker node promote <EXISTING_WORKER_NODE>
docker node demote <EXISTING_MANAGER_NODE>

# Hoặc thay role theo cách được Docker CLI hỗ trợ:
docker node update --role manager <EXISTING_WORKER_NODE>
docker node update --role worker <EXISTING_MANAGER_NODE>
```

Promotion làm worker trở thành manager, bắt đầu tham gia control plane/Raft sau các bước tương ứng. Demotion giảm một manager thành worker, **có thể làm mất quorum** nếu thực hiện sai thời điểm. Không nhầm với `Drain`: demote thay vai trò consensus, còn Drain thay nơi scheduler được đặt workload.

Muốn thay manager hỏng, thường cần bảo toàn quorum trước khi thay đổi membership; không cố làm bừa khi cluster chỉ còn một manager reachable.

### 9.3. Thay availability để bảo trì workload

```bash
# Ví dụ trên manager: dừng nhận và di chuyển tasks khỏi node có tên thật.
docker node update --availability drain <NODE_NAME_OR_ID>

# Chặn placement mới nhưng giữ tasks đang chạy:
docker node update --availability pause <NODE_NAME_OR_ID>

# Cho phép lại scheduler đặt tasks:
docker node update --availability active <NODE_NAME_OR_ID>
```

Đây đều là **lệnh thay đổi trạng thái cluster thực sự**; không nằm trong lab chỉ đọc. Drain nên thực hiện có kế hoạch nếu service chỉ có một replica hoặc dùng node-local storage. Sau Drain, Swarm có thể tạo replacement tasks trên nodes khác nhưng **không tự di chuyển database files trong local volume** và không bảo đảm không gián đoạn.

### 9.4. Phân biệt drain với node leave/remove

- `docker node update --availability drain`: node **vẫn là thành viên** swarm; role không đổi, workload tasks được dời/dừng theo orchestration.
- `docker swarm leave`: Engine local rời khỏi swarm khi được phép; tác động membership và services tùy role.
- `docker node rm`: quản trị gỡ node ra khỏi danh sách swarm theo điều kiện/policy.
- `docker node demote`: đổi role manager→worker, vẫn là thành viên.
- `docker swarm leave --force`: có thể gây mất manager state/quorum khi dùng sai; chỉ dùng trong lab hoàn toàn mới hoặc quy trình recovery được duyệt.

Không dùng `leave --force` hoặc `node rm --force` trên production như “lệnh chữa node Down nhanh”. Cần xác minh role, quorum, task placement, data và có rollback/backup.

### 9.5. Một số cổng mạng và bảo mật cluster

Một swarm nhiều hosts cần kết nối phù hợp giữa các nodes, thường liên quan:

| Lưu lượng | Cổng thường gặp | Mục đích |
| --- | --- | --- |
| Manager control plane | TCP 2377 | Cluster management/join |
| Node communication | TCP/UDP 7946 | Node discovery/gossip |
| Overlay VXLAN data plane | UDP 4789 | Overlay network traffic |
| Published application ports | Theo service spec | Ingress/host publication |
| Registry/proxy/DNS | Theo hạ tầng | Image pull, external dependencies |

Đây là các cổng thông dụng trong Swarm mode, **không phải khuyến nghị mở ra Internet công khai**. Phải dùng firewall private network, TLS/mTLS theo cơ chế Swarm, segmentation và firewall rules chính xác cho nodes. Lưu ý port mappings/UDP encapsulation và network modes có thể khác nhau theo platform/configuration.

**Không dùng join token như cơ chế bảo mật duy nhất.** Điều khiển manager API và host access phải có RBAC/authorization phù hợp, registry credentials được cấp theo policy, certificates rotation và cơ chế audit.

## 10. Lab an toàn: một manager kiêm worker, một service có nhiều tasks

Lab này cố ý dùng **một Docker Engine mới và chỉ một swarm node**. Người học sẽ kiểm chứng trực tiếp rằng manager có thể chạy workload tasks, service là desired state, tăng replicas sinh thêm tasks và service deletion xóa task containers liên quan. Không cần mở published port, không cần tạo secrets hoặc mount volumes.

### 10.1. Điều kiện bắt buộc

- Dùng **máy ảo/host lab riêng, chưa tham gia swarm nào**, không dùng Docker host đang có workload quan trọng, không dùng manager/worker của cụm doanh nghiệp.
- Có Docker Engine Linux containers và Docker CLI/Engine hỗ trợ Swarm mode; tài khoản được phép quản trị lab Docker daemon.
- Máy có thể pull `alpine:3.21` từ registry được phê duyệt (hoặc image tương đương đã được kiểm tra); nếu offline cần chuẩn bị image theo quy trình thay vì tải từ nguồn không rõ.
- Có đủ RAM/CPU/disk để chạy ba container Alpine nhỏ.
- Nếu Docker Engine có nhiều interfaces, `docker swarm init` có thể cần `--advertise-addr` trỏ **địa chỉ riêng thực của máy lab**. Không sao chép một IP ví dụ không thuộc host.
- Không thay đổi firewall/ports trên host dùng chung. Trong lab một node này không tạo published service port.
- Nếu `docker info` cho thấy đã ở swarm `active`, **dừng lab** và không chạy `swarm init`/`leave` để làm lại từ đầu.

**Quan trọng:** `docker swarm init` thay đổi trạng thái quản trị Docker Engine, không phải lệnh quan sát. Lab phải ở môi trường disposable được ủy quyền, không phải một thao tác tự động thực hiện khi biên soạn tài liệu.

### 10.2. Kiểm tra Engine trước khi tạo swarm

```bash
docker context show
docker version

docker info --format \
  'node={{.Name}} swarm_state={{.Swarm.LocalNodeState}}'
```

Giá trị `swarm_state=inactive` (hoặc trạng thái tương đương theo Engine) cho biết node chưa tham gia swarm. Nếu `active`, không chạy phần khởi tạo; cần chọn một Engine lab khác.

Chụp thêm thông tin Engine/root filesystem khi cần điều tra:

```bash
docker info --format \
  'docker_root={{.DockerRootDir}} driver={{.Driver}}'
```

### 10.3. Khởi tạo swarm một node

Trên host lab mới:

```bash
docker swarm init
```

Nếu Docker báo không thể tự chọn địa chỉ advertise do nhiều NICs, cần xác định private IP đúng của **node lab này**, rồi dùng cú pháp:

```bash
# Thay <LAB_NODE_PRIVATE_IP> bằng địa chỉ thực, không dùng nguyên placeholder.
docker swarm init --advertise-addr <LAB_NODE_PRIVATE_IP>
```

Đừng chọn localhost làm advertise address nếu định cho node khác join qua mạng, vì worker ở máy khác không thể gọi loopback của manager. Với lab một node, không có bước worker join nên có thể dùng default interface hợp lệ do Engine chọn.

Sau init, Docker có thể in join command và worker token. **Không paste nguyên output chứa token vào issue/ticket công khai**. Không cần dùng join token trong lab này.

### 10.4. Quan sát manager node

```bash
docker node ls

docker node inspect self --pretty

docker info --format \
  'swarm_state={{.Swarm.LocalNodeState}} node_id={{.Swarm.NodeID}} control={{.Swarm.ControlAvailable}}'
```

Kỳ vọng:

- `docker node ls` hiển thị **một node**.
- Node role là `manager`, manager status thường là `Leader`.
- Availability mặc định thường `Active`.
- `ControlAvailable=true` cho biết Docker Engine đang có khả năng quản trị manager API trong điều kiện lab.
- Node không tự trở thành “worker role” chỉ vì sắp chạy workload.

Lưu ý các fields/định dạng output khác nhau theo Docker CLI version. Một số định dạng `docker info --format` yêu cầu field có sẵn trên Engine tương ứng; nếu thiếu, dùng `docker info` và `docker node ls` để kiểm chứng.

### 10.5. Tạo service có hai replicas

```bash
docker service create \
  --name swarm-role-lab \
  --replicas 2 \
  alpine:3.21 \
  sleep 86400
```

Giải thích:

- `swarm-role-lab` là **service name**, không phải container name.
- `replicas 2` yêu cầu hai task instances của service.
- Image `alpine:3.21` và command `sleep 86400` tạo hai containers nhỏ không nhận HTTP request và không cần host published port.
- Trong single-node swarm, manager có availability Active nên scheduler có thể đặt **cả hai tasks lên manager node**.
- Chỉ vì hai containers chạy trên cùng node không biến lab thành high-availability setup; mất host là mất cả hai replicas.

Kiểm chứng:

```bash
docker service ls

docker service inspect --pretty swarm-role-lab

docker service ps --no-trunc swarm-role-lab

docker node ls
```

Một bảng trạng thái minh họa:

```text
NAME             MODE         REPLICAS  IMAGE
swarm-role-lab   replicated   2/2       alpine:3.21

SERVICE TASK       NODE        DESIRED STATE  CURRENT STATE
swarm-role-lab.1   lab-node    Running        Running
swarm-role-lab.2   lab-node    Running        Running
```

**Đây là minh họa, không phải output thật.** `REPLICAS 2/2` chỉ là kỳ vọng sau khi image pull và startup thành công. Nếu có task pending/rejected, xem `docker service ps --no-trunc swarm-role-lab` và nguyên nhân, không chỉnh permissions hoặc xóa image tùy tiện.

### 10.6. So task ID với container ID trên cùng node

Trong lab một node, CLI cũng đang nói chuyện với Docker Engine thực thi tasks, nên có thể xem containers:

```bash
docker ps \
  --filter 'label=com.docker.swarm.service.name=swarm-role-lab'
```

Sau đó, lấy container ID thật từ output. So với `docker service ps`:

- `docker service ps` mô tả task identity, slot, desired/current state và node.
- `docker ps` mô tả container runtime instance, process status, labels và image.
- Một service ID có thể gắn nhiều task IDs, mỗi task có container ID riêng.
- Nếu scale/restart/reschedule, task/container IDs có thể thay trong khi service name vẫn giữ nguyên.

Đọc nhãn container của lab nếu cần:

```bash
# Thay TEN_LAB_CONTAINER_ID bằng ID từ docker ps.
docker inspect --format '{{json .Config.Labels}}' \
  TEN_LAB_CONTAINER_ID
```

Các nhãn do Swarm gắn có thể giúp đối chiếu `com.docker.swarm.service.name`, task ID và node information tùy Engine. Đừng giả định một container xuất hiện trong `docker ps` của manager sẽ đại diện cho tasks trên **mọi workers** của cluster nhiều nodes; `docker ps` chỉ hiển thị containers của Engine đang được hỏi.

### 10.7. Scale service và quan sát desired-state reconciliation

Trên manager lab:

```bash
docker service scale swarm-role-lab=3

docker service ls
docker service ps --no-trunc swarm-role-lab
```

Kỳ vọng khi đủ tài nguyên: `REPLICAS 3/3`, ba tasks Running trên cùng node manager. Một container mới được tạo, nhưng manager role/availability **không đổi**.

Tiếp tục giảm:

```bash
docker service scale swarm-role-lab=1

docker service ls
docker service ps swarm-role-lab
```

Kỳ vọng `REPLICAS 1/1` sau khi reconciliation hoàn tất. `service ps` có thể còn lịch sử tasks đã shutdown, nên không dùng tổng số dòng để tính replicas Running.

**Quan sát cốt lõi:** Không cần `docker run` thủ công cho bản sao thứ ba, cũng không cần `docker rm` thủ công khi giảm replicas. Manager đọc **desired replicas mới** rồi phân phối task changes tới Engine.

### 10.8. Vì sao không Drain node trong lab một node?

Nếu đặt availability duy nhất của manager lab thành `Drain`, không còn node Active để chạy workload. Service có thể giảm về `0/1` hoặc tasks pending. Đây là hành vi đáng học, nhưng thao tác làm gián đoạn ứng dụng; trong lab nhập môn **không cần thực hiện**, tránh hình thành thói quen Drain một node duy nhất mà không đánh giá capacity.

Có thể giải thích bằng suy luận:

```text
Node duy nhất: manager + Ready + Active
Service desired: replicas=1
=> task có nơi để chạy

Node duy nhất: manager + Ready + Drain
Service desired: replicas=1
=> manager vẫn quản trị nhưng không có node Active để đặt task
=> service không đạt 1/1 cho tới khi có node phù hợp hoặc đổi availability
```

Nếu thực hành Drain ở bài lab riêng, phải có **ít nhất một worker phù hợp khác** hoặc chấp nhận downtime được kiểm soát và có lệnh phục hồi `docker node update --availability active ...`. Đừng đưa thao tác này vào pipeline production khi chưa có change plan.

### 10.9. Dọn lab đúng phạm vi và kết thúc Swarm mode

Khi đã ghi kết quả:

```bash
# Chỉ xóa service lab đã tạo, không xóa dịch vụ khác.
docker service rm swarm-role-lab

docker service ls
docker node ls
```

Nếu đây đúng là **Engine disposable mới** mà bạn vừa `docker swarm init`, xác nhận không có services/stacks/node thành viên khác cần giữ. Chỉ trong trường hợp đó, có thể rời Swarm mode:

```bash
# Chỉ trên single-node disposable lab do bạn tạo;
# KHÔNG dùng trên manager production hoặc cluster hiện hữu.
docker swarm leave --force
```

Với manager duy nhất, Docker thường yêu cầu `--force` để rời swarm; dùng sai có thể phá membership/control-plane state. Không “dọn sạch” bằng `docker system prune`/`volume prune` hay xóa mọi image trên daemon. Image Alpine có thể được dùng bởi workloads khác.

Nếu người học chưa được phép thay đổi state Engine, bỏ qua phần thực hành thực thi và dùng các output minh họa; không chạy lab trên production chỉ để học vai trò node.

## 11. Vận hành thực tế: bảo trì node, cập nhật service và rollback

### 11.1. Tác động khác nhau của bốn thao tác

| Thao tác | Thay gì? | Tác động cần kiểm chứng |
| --- | --- | --- |
| `docker service scale` | Replicas trong desired state | Tasks thêm/bớt, capacity và traffic |
| `docker service update --image` | Image/spec của service | Rolling update/replacement tasks, health, rollback |
| `docker node update --availability drain` | Khả năng nhận workload trên node | Tasks dừng/dời; data và downtime risk |
| `docker node promote/demote` | Vai trò Raft manager/worker | Control plane membership, quorum, quyền quản trị |
| `docker swarm leave` | Membership của Engine | Cluster availability, node removal/data plane |
| `docker node update --label-add` | Node metadata dùng scheduling | Các service constraints/preferences có thể bị ảnh hưởng |

Không thay thế các lệnh trên bằng một “docker restart” chung chung. Mỗi lệnh nhắm tới **tầng đối tượng khác nhau**.

### 11.2. Bảo trì worker có replicas đang chạy

Một runbook khái quát:

1. Chụp `docker node ls` và `docker node ps <NODE>`; biết tasks nào đang chạy tại node dự định bảo trì.
2. Kiểm tra số replicas, placement constraints/resources, local volumes và traffic; có node đích đủ điều kiện hay không?
3. Xác minh backups/replication với stateful services; Drain không tự chuyển dữ liệu local.
4. Thông báo downtime/traffic impact theo chính sách.
5. Chỉ sau phê duyệt, `docker node update --availability drain <NODE>` trên manager.
6. Quan sát `docker service ps`, service health, network/ingress và application SLO.
7. Thực hiện bảo trì host/Engine có kiểm soát.
8. Đưa node về `Active` khi sẵn sàng; **không giả định task đã bị dời tự động quay về** node cũ ngay lập tức.
9. Kiểm tra phân bố thực tế, resources, volume access và log/metrics; đóng change record.

Điểm cuối rất quan trọng: **Swarm không mặc định cân bằng lại toàn bộ replicas trở về node vừa Active chỉ để đạt phân bố đẹp**. Scheduler chủ yếu đáp ứng desired state và các sự kiện cần placement; muốn tái cân bằng có thể cần thao tác service update/rollout có kiểm soát.

### 11.3. Manager maintenance và quorum

Trước khi bảo trì một manager:

- Đếm managers còn lại và khả năng quorum sau khi node tạm mất.
- Xem `docker node ls`: ai là leader, reachable và unavailable?
- Lập kế hoạch không bảo trì nhiều managers đồng thời vượt khả năng chịu lỗi.
- Kiểm tra Raft state backup/recovery procedure và unlock keys nếu Swarm autolock.
- Cân nhắc Drain workload ở manager (nếu đang chạy app) **tách biệt** với việc dừng manager daemon.
- Chỉ tiến hành khi có điều kiện rollback hoặc recovery và được phê duyệt.

Ví dụ: swarm có ba managers, tắt một manager để bảo trì có thể vẫn giữ quorum 2/3; tắt đồng thời hai managers sẽ làm quorum không còn. **Drain một manager không bằng việc tắt manager**, nên một bảng đếm “managers drained” không phản ánh trực tiếp quorum.

### 11.4. Update policy và rollback service

Một cập nhật image service nên quy định concurrency, delay, order và failure behavior. Ví dụ **cú pháp minh họa cho service được quản trị**:

```bash
docker service update \
  --image registry.example.com/team/api:2.0.0 \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-failure-action rollback \
  example-api
```

Các ý cần hiểu:

- Service manager tạo task replacements theo update policy; không thay bytes của container cũ tại chỗ.
- `--update-parallelism 1` hạn chế số tasks update song song, giúp kiểm soát tác động.
- `--update-delay` thêm khoảng cách giữa các batches.
- `--update-failure-action rollback` yêu cầu policy xử lý khi update gặp thất bại theo điều kiện/monitor windows được cấu hình; không bảo đảm phát hiện mọi lỗi nghiệp vụ.
- Healthchecks, error-rate monitoring, smoke tests và alert vẫn cần thiết.
- Tag có thể bị ghi đè; lưu digest image đã được phê duyệt để rollback chính xác.

Tùy image/app, `start-first` update order và `stop-first` có tác động tới tài nguyên/port binding. Khi dùng published host-mode port, việc chạy song song hai tasks ở cùng node có thể xung đột port. Không bật start-first vô điều kiện.

### 11.5. Inspect service và task trước khi phán đoán update thành công

```bash
docker service ls

docker service inspect --pretty example-api

docker service ps --no-trunc example-api
```

Cần nhìn:

- Desired replicas và số Running thực tế.
- Image reference/digest mà tasks thực sự dùng.
- Tasks mới có báo `Rejected`/`Failed` vì image pull, platform, permission, network không?
- Update state/message nếu service inspect cung cấp.
- Application readiness/health, SLO và dependency metrics ngoài Swarm.

Một `docker service update` trả success ở CLI không tự chứng minh toàn bộ rollout đã xong và tất cả requests thành công; cần theo dõi reconciliation và thực thi smoke tests.

### 11.6. Docker Compose khác Docker Stack deployment

Trong Swarm, một tệp khai báo services có thể được triển khai bằng:

```bash
# Minh họa; tệp stack.yml và images phải được chuẩn bị trước.
docker stack deploy -c stack.yml demoapp
```

`docker stack deploy` làm việc với Swarm services, networks/configs/volumes theo khả năng stack deployment. Nó **không tương đương** `docker compose up` chỉ chạy containers trên một Engine; nhiều trường Compose spec có phạm vi hỗ trợ khác trong stack deployment, và `build` thường không được `stack deploy` thực thi như quy trình CI build.

Với multi-node swarm, các worker phải **pull được image đã build/push từ registry được quản trị**. Một image chỉ tồn tại local trên máy manager không đảm bảo worker khác có image đó. Trong CI/CD, build/test/push image trước, rồi deploy bằng version/digest theo release policy.

### 11.7. Đừng dùng stack remove để dọn một service lẻ

`docker stack rm demoapp` có thể xóa nhiều Swarm services/networks theo stack; `docker service rm example-api` chỉ nhắm tới một service đã chỉ định. Cả hai đều là lệnh phá hủy tài nguyên runtime và có thể gây gián đoạn. Persistent data/volumes còn cần ownership và backup review riêng.

Trong incident, **không xóa nguyên stack** để xử lý một replica pending mà chưa thu thập logs/task history và xác định nguyên nhân.

## 12. Mạng, service discovery, ingress và dữ liệu khi tasks chuyển node

### 12.1. Service không chỉ là số replicas: còn có endpoint và network

Một Swarm service có thể gắn vào **overlay network**, nhờ đó tasks trên những Docker Engines khác nhau giao tiếp trong không gian mạng được quản trị bởi Swarm. Docker cung cấp các cơ chế service discovery để ứng dụng tìm logical service thay vì hard-code IP/container ID có thể đổi.

```mermaid
flowchart LR
    Client["Client request"] --> Ingress["Published port / ingress\ntrên Swarm nodes"]
    Ingress --> VIP["Service endpoint\nVIP/routing"]
    VIP --> A["Task api.1\nworker-1"]
    VIP --> B["Task api.2\nworker-2"]
    VIP --> C["Task api.3\nmanager-1 Active"]
    DB["Service db\ntrên overlay network"] <--> A
    DB <--> B
    DB <--> C
```

Sơ đồ là **khái niệm**, không phản ánh mọi gói tin hay mọi route. Overlay traffic, service VIP, routing mesh và IPVS/network implementation phụ thuộc mode/driver/platform. Những thứ cần phân biệt:

- **Service name:** định danh logic mà client nội bộ có thể dùng để phân giải/định tuyến trên mạng phù hợp.
- **Task IP:** địa chỉ của task/container; có thể đổi sau rescheduling.
- **VIP (Virtual IP):** endpoint logic thường dùng ở mode `vip` để phân phối request qua các tasks còn phục vụ.
- **DNSRR:** endpoint mode `dnsrr` cho phép trả về nhiều địa chỉ task để client/upstream load balancer xử lý theo khả năng; không đồng nghĩa VIP.
- **Published port:** cách client bên ngoài overlay tiếp cận service, khác cổng app lắng nghe trong container.

### 12.2. Publish port qua ingress routing mesh

Ví dụ **chỉ minh họa**, không thực hiện trên production:

```bash
docker service create \
  --name web-demo \
  --replicas 3 \
  --publish published=18088,target=80,protocol=tcp,mode=ingress \
  nginx:alpine
```

Với ingress routing mesh, cổng đã publish có thể được lắng nghe qua các Swarm nodes phù hợp, **kể cả node không trực tiếp chạy web task**, rồi traffic được chuyển tới task. Đây là lý do **một worker có thể tiếp nhận kết nối vào published service port nhưng không phải host đang chạy task đích**.

Lưu ý bảo mật:

- Khác `docker run -p 127.0.0.1:...` trên một host, published Swarm ingress port thường liên quan **toàn cụm**. Không mặc định chỉ mở trên loopback.
- Cần firewall/ingress policy rõ ràng, chỉ cho phép nguồn truy cập cần thiết; ví dụ này **không nằm trong lab không mở port ở mục 10**.
- Routing mesh không tự cung cấp authentication/TLS phù hợp ứng dụng; có thể cần reverse proxy/load balancer và certificates.
- Mạng overlay không tự chứng minh dữ liệu storage đã được nhân bản hoặc ứng dụng không cần sticky sessions.

### 12.3. Host publish mode khác ingress mode

Nếu service publish port với `mode=host`, cổng được mở tại nodes **có task chạy trực tiếp** theo semantics host mode, chứ không sử dụng routing mesh ingress như trên. Điều này có ý nghĩa với load balancer upstream và số replicas trên mỗi node.

Ví dụ cấu trúc:

```bash
docker service create \
  --name web-host-demo \
  --publish published=18089,target=80,mode=host \
  --replicas 2 \
  nginx:alpine
```

Nếu các replicas cố dùng cùng fixed host port trên một node, placement có thể không đặt được nhiều tasks đồng thời trên node đó do port conflict. Muốn kiểm soát external LB/availability, cần thiết kế node capacity, mode publish và health checks thích hợp.

**Đừng** suy một service có ba replicas sẽ cho bạn ba địa chỉ host khác nhau mà không xem task placement thực tế.

### 12.4. Internal service discovery không thay thế readiness

Một service name có thể phân giải và một task có thể `Running`, nhưng ứng dụng chưa chắc ready: database migration, warmup cache hoặc TLS handshake có thể chưa hoàn tất. Swarm task status/healthchecks chỉ là một lớp. Cần kiểm thử nghiệp vụ, error rates, latency và dependency readiness; với ingress/load-balancing phải cân nhắc failure windows và connection draining.

### 12.5. Named/local volumes khi task chuyển node

Giả sử `db` chạy một replica, dùng volume local `db-data` ở worker-1. Worker-1 bị Drain; scheduler tạo task mới tại worker-2. **Local volume driver không tự sao chép dữ liệu từ worker-1 sang worker-2.** Trên worker-2, một volume cùng tên có thể là dữ liệu rỗng hoặc khác hoàn toàn; ứng dụng có thể khởi động với database mới và gây **sự cố mất khả năng nhìn dữ liệu**.

```text
Trước Drain:
  worker-1: db task + local volume db-data (dữ liệu thật)
  worker-2: không có db task

Sau Drain:
  worker-1: task đã được dừng; volume cũ có thể vẫn còn trên disk
  worker-2: replacement db task + local volume db-data tại worker-2
            (KHÔNG tự nhận bytes của worker-1)
```

Đây là một trong những rủi ro lớn nhất khi hiểu “Swarm tự heal” thành “Swarm tự quản lý stateful replication”. Hướng kiến trúc cần có:

- External/cluster storage được quản trị, phù hợp latency/consistency/backup requirements.
- Replication ở tầng database/application, leader failover và data migration được test.
- Placement constraints ghim node/data locality khi cần, với tradeoff availability.
- Backup/restore và kiểm chứng recovery trước khi bảo trì.
- Quyền host filesystem/volume driver trên từng worker được kiểm soát.

Không Drain node chứa stateful service quan trọng chỉ vì có manager quorum hoặc service replicas nhiều hơn một. Quorum của **manager** không bảo đảm dữ liệu của **database replicas** nhất quán.

### 12.6. Network và volume là dependencies của task placement

Một worker có thể `Ready`/`Active` nhưng task vẫn thất bại nếu:

- Không pull được image registry; token/CA/network hoặc platform không phù hợp.
- Overlay VXLAN/gossip ports giữa nodes bị chặn.
- Node không có plugin/driver cần cho volume.
- Mount bind path không có, owner/SELinux label sai.
- Service cần secrets/configs nhưng không được mount đúng theo policy.
- App healthcheck hoặc command fail dù container tạo thành công.

Vì vậy triage phải đi từ service spec → task/node assignment → image/network/mount availability → process/health, không chỉ nhìn một cột `Ready`.

## 13. Bảo mật của manager, worker, service và toàn bộ control plane

### 13.1. Ranh giới quyền quản trị lớn nhất nằm ở manager

Trong Swarm mode, managers có thể thay cluster desired state, tạo/di chuyển workloads và quản trị secrets/configs. Người hoặc CI được cấp quyền Docker daemon manager thường có quyền rất mạnh trên cụm; một Docker socket mount vào service container **không phải quyền đọc log đơn thuần**.

Kiểm soát trọng yếu:

- Hạn chế truy cập Docker API, SSH và host login ở managers.
- Dùng secure transport/mTLS, certificate lifecycle và các chính sách mạng phù hợp.
- Không publish unauthenticated Docker daemon API ra mạng công khai.
- Không đưa manager join token vào tài liệu vận hành công khai hoặc image.
- Review các lệnh update/service/stack/node, có audit và approvals.
- Bảo vệ Raft data và quản lý backup/unlock recovery; kiểm tra quyền host/volume.

Một manager `Drain` vẫn có control-plane privileges. Câu “manager đã Drain nên không còn nguy cơ bảo mật” là sai.

### 13.2. Join tokens, certificates và node identity

Swarm có CA và cơ chế TLS giữa nodes khi triển khai theo chuẩn Engine. **Join token là một enrollment credential**, đặc biệt manager token có thể cho phép node mới xin gia nhập control plane nếu hạ tầng mạng/CA trust cho phép.

Tối thiểu:

- Chỉ cấp token tới thiết bị/nơi thực sự cần join, qua kênh an toàn.
- Xoay token khi nghi bị lộ hoặc hết vòng đời theo policy.
- Theo dõi node membership/manager count sau mỗi đợt join.
- Kiểm soát certificate rotation và hostname/node identity inventory.
- Không coi TLS và token là thay thế hoàn toàn cho host hardening, firewall và operator authorization.

Có thể dùng `docker swarm join-token --rotate worker` hoặc manager trên hệ thống hỗ trợ **khi được duyệt**, nhưng thao tác này **thay token cluster** và có thể ảnh hưởng automation join mới. Không chạy vì tò mò trên production.

### 13.3. Secrets, configs và Raft state

Swarm hỗ trợ secret/config objects để đưa dữ liệu cấu hình tới tasks được cấp theo service spec:

- **Secrets:** dành cho dữ liệu nhạy cảm, được quản trị/encrypt trong Swarm manager state theo cơ chế hệ thống; chỉ gửi đến nodes/tasks cần thiết và mount theo cách được Docker hỗ trợ.
- **Configs:** dành cho thông tin cấu hình không nhạy cảm, không nên xem như secret store.
- **Environment variables:** thuận tiện nhưng có thể lộ qua metadata/logs nếu dùng cho credentials; tránh nhét token/password vào service args/image.

Một manager backup/Raft store chứa dữ liệu nhạy cảm của cluster và cần policy bảo vệ riêng. Tránh in `docker service inspect` hoặc config output nguyên vẹn vào kênh không có quyền; output có thể chứa image refs, commands, URLs hoặc env variables.

Nếu cần **Swarm autolock**, thực hiện theo runbook được duyệt, ghi giữ unlock key an toàn trước khi thay đổi. Không bật autolock đột xuất trên manager production rồi làm mất khóa mở lại sau restart.

### 13.4. Worker có thể là điểm khởi đầu của tấn công

Worker thực thi image/container không tin cậy. Một compromised worker có thể ảnh hưởng các tasks/secrets và các endpoints mà nó được phép truy cập, ngay cả khi không có manager role. Cần:

- Image provenance, scan, pin digest và kiểm soát registry access.
- Non-root user, capabilities tối thiểu, seccomp/LSM, read-only filesystem khi phù hợp.
- Secrets chỉ cấp cho service cần dùng, không mount Docker socket rộng.
- Network segmentation và encryption/overlay policy theo threat model.
- Giới hạn CPU/RAM/PIDs, logs và node patching.
- Không mặc định trust một node chỉ vì `Ready` hoặc đã join bằng token.

**Manager/worker là vai trò điều phối**, không phải cấp độ security assurance của một application container. Mỗi service vẫn cần kiểm tra runtime permissions, data access và network flows.

### 13.5. Node labels có thể quyết định vùng chứa dữ liệu

Placement theo `node.labels.zone`/`node.labels.sensitivity` có thể bảo vệ residency hoặc phân tầng workloads. Nhưng vì managers có quyền đổi labels/service constraints, admission policy và change approval quan trọng hơn việc chỉ ghi nhãn trong tài liệu.

Với dữ liệu regulated, cần kiểm tra task thực sự đã được đặt trên node đạt điều kiện, không chỉ YAML/CLI có placement constraint. Hãy ghi node/task IDs, image digest và evidence runtime tại thời điểm deploy.

### 13.6. Service rollback phải xét cả image và state

Rollback bằng image digest cũ có thể thất bại nếu database đã migration sang schema mới. Swarm service rollback thay **deployment spec/tasks**, không tự rollback DB volumes hoặc hoàn tác external API side effects.

Một quy trình có kiểm soát cần:

1. Ghi image digest cũ/mới, service spec và rollout metadata.
2. Dùng health/readiness/SLO để quyết định thành công.
3. Có migration tương thích ngược hoặc backup/restore kế hoạch đã thử.
4. Xác minh registry còn giữ image digest rollback, tất cả workers có thể pull.
5. Kiểm tra data paths, secrets/config versions và network policy sau rollback.

## 14. Chẩn đoán Swarm theo ba tầng: manager → node → task/service

### 14.1. Runbook sáu bước

**Bước 1 — Xác nhận Docker Engine và quyền quản trị.**

```bash
docker context show
docker info --format \
  'swarm={{.Swarm.LocalNodeState}} manager={{.Swarm.ControlAvailable}}'
docker node ls
```

`docker node ls` cần gọi qua **manager**; nếu đang nói chuyện với worker, lệnh manager-only sẽ không có kết quả tương ứng. Đừng cho rằng worker đang hỏng chỉ vì CLI trên worker không cho quản trị swarm.

**Bước 2 — Phân loại sự cố control plane hay data plane.**

- Manager không có leader/quorum → khẩn cấp về **control plane**, không vội update/scale.
- Node `Down`/`Drain` hoặc network partition → vấn đề capacity/availability/communication.
- Service `2/4` và task `Rejected`/`Pending` → placement, registry, mounts, constraints hoặc process failure.
- Service `4/4` nhưng người dùng gặp HTTP 500 → xem app health/readiness/dependencies, ingress/logs/metrics.

**Bước 3 — Đọc service spec và task history.**

```bash
docker service ls
docker service inspect --pretty TEN_SERVICE
docker service ps --no-trunc TEN_SERVICE
```

Đừng chỉ xem số replicas; cột `Error`/`Current State` và node name là nơi bắt đầu tìm nguyên nhân.

**Bước 4 — Kiểm tra node và placement.**

```bash
docker node ls
docker node inspect --pretty TEN_NODE
docker node ps TEN_NODE
```

Nhìn role/status/availability/manager status, node labels, resources và constraints của service. Một node `Drain` có thể vẫn là manager reachable, và một worker `Ready` có thể không đủ resources.

**Bước 5 — Thu evidence từ node thực thi và ứng dụng.**

Tùy quyền và logging driver:

```bash
docker service logs --timestamps --tail 100 TEN_SERVICE
```

`docker service logs` có điều kiện hỗ trợ theo logging driver (thường `json-file` hoặc `journald` trong trường hợp tương thích); với remote logging driver hoặc log collector khác, phải tìm logs ở hệ thống tương ứng. Một số task đã kết thúc/container bị xóa có thể không còn logs local.

Để tìm container ID trên **node thực thi**, dùng Docker CLI vào đúng node/daemon được phép, rồi `docker ps`/`docker inspect`/`docker logs` theo container ID. Không dùng `docker ps` ở manager và kết luận nó hiển thị tất cả containers của mọi workers.

**Bước 6 — Chọn sửa đúng nguyên nhân, xác minh end-to-end.**

Ví dụ: thiếu resource → tăng capacity/điều chỉnh reservation hợp lý; image pull lỗi → sửa registry/auth/digest; constraints không khớp → review labels/node pool; stateful volume lỗi → xử lý storage/backup, không Drain bừa; mất quorum → dùng quy trình manager recovery chứ không chạy service update vô ích.

Sau sửa, kiểm tra manager quorum, task Running, node placement, health/end-to-end requests, error rate, rollback artifacts và dữ liệu. Ghi timestamp, node/service/task IDs và thay đổi đã thực hiện.

### 14.2. Bảng triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Khả năng giải thích | Bước kiểm tra đúng |
| --- | --- | --- |
| `docker node ls` báo manager-only error | CLI nói chuyện với worker hoặc chưa vào Swarm manager | `docker context show`, `docker info`, manager access |
| Node có `Role=manager` và `Availability=Drain` | Manager vẫn quản trị, workloads bị dời | `MANAGER STATUS`, `docker service ps` |
| Node `Ready` nhưng service pending | Constraints/resources/ports/image/storage chưa phù hợp | Service/task errors + node labels/resources |
| Service `0/3` trên single manager | Manager bị Drain hoặc image/task lỗi | `docker node ls`, `service ps --no-trunc` |
| Worker Down nhưng task containers còn phản hồi | Network partition/manager không thấy worker, app có thể vẫn chạy | Manager tasks + worker local Docker/logs/traffic |
| Manager leader mất nhưng service còn hoạt động | Control-plane election/quorum, data plane còn chạy | Manager count/leader/quorum, SLO |
| Ba managers mất hai | Không đủ quorum để quản trị bình thường | Khôi phục connectivity/managers theo runbook |
| Replicas 3/3 trên một node | Replicated mode không tự phân tán qua hosts | `docker service ps` + placement policies |
| Global service không có task trên manager Drain | Node không eligible, constraints hoặc mode | `docker node ls`, service mode/constraints |
| `docker service scale` thành công nhưng replicas không tăng | Pending tasks không được schedule/run | `service ps --no-trunc`, capacity/constraints |
| Container task bị stop nhưng xuất hiện container mới | Manager reconciliation tạo replacement task | Service/task IDs, restart/update policy |
| Worker không pull được private image | Registry auth/digest/platform/CA/network | Task error, registry/pull access, platform |
| Service có image local trên manager nhưng worker báo not found | Worker phải pull image từ nguồn truy cập được | Registry artifacts và digest availability |
| App truy cập DB volume trên worker khác thấy data rỗng | Local volume không migrate theo task | Volume driver/node placement, backup/replication |
| Published port kết nối được ở node không có task | Ingress routing mesh | `--publish` mode, task placement, firewall |
| `mode=host` port bind conflict | Nhiều task cùng fixed host port trên node | Task errors, service publish mode/placement |
| `service logs` không có output | Logging driver không hỗ trợ/retention hoặc app không stdout | Logging driver/collector, worker logs |
| Rollout mới báo success nhưng HTTP 500 tăng | Task Running không đồng nghĩa app healthy | Health/readiness/SLO, traces, dependency logs |
| Manager mới join khiến số manager chẵn | Quorum fault tolerance không tối ưu theo số lượng | Manager inventory/quorum planning |
| Demote sai manager làm cluster mất quorum | Membership thay đổi vượt tolerance | Manager quorum runbook, approvals |
| Thao tác `node update --availability active` nhưng task không quay về | Swarm không tự rebalance toàn bộ tasks về node mới Active | `service ps`, rollout strategy nếu thực sự cần |
| Manager token bị chia sẻ trong ticket | Enrollment credential bị lộ | Security incident/token rotation theo policy |

### 14.3. Đừng gộp trạng thái tasks với trạng thái service khỏe

Một container process `Running` nhưng ứng dụng trả 503 vẫn có thể khiến bảng `docker service ls` hiển thị đủ replicas. Ngược lại, task `Pending` là bằng chứng desired state chưa đạt, nhưng nguyên nhân có thể là constraint cứng bảo vệ dữ liệu — **không nên xóa constraint** nếu chưa được owner phê duyệt.

Cần kết hợp nhiều nguồn:

- Manager desired state: `docker service inspect`.
- Task reality: `docker service ps` và container runtime state.
- Node eligibility: `docker node ls`/`node inspect`.
- Data path: volumes, mounts, registry images, overlay/ingress.
- Application quality: health endpoints, error rates, latency, queue depth và user experience.

### 14.4. Report incident mẫu

```text
Môi trường: staging
Swarm managers: 3; reachable: 2; leader: có
Node ảnh hưởng: worker-2 / node-ID <ID>
Node status/availability: Down / Active
Service: api; desired replicas: 4; observed: 3/4
Task error: image pull auth failed on replacement
Image: registry.example.com/team/api@sha256:<DIGEST>
Evidence: service ps --no-trunc, node inspect, registry auth logs
Nguyên nhân giả thuyết: worker credential/registry access sai
Khắc phục: cập nhật cơ chế cấp registry auth theo policy
Xác minh: replicas 4/4, health OK, p95/errors trở lại baseline
Rollback: digest trước đó đã được lưu và kiểm tra khả năng pull
```

Mẫu này **không phải dữ liệu thực tế**. Không đưa join tokens, private keys, registry passwords hay full service environment vào báo cáo công khai. Nếu chưa có đủ evidence để kết luận root cause, ghi rõ “chưa xác định” và các giả thuyết cần kiểm tra tiếp.

## 15. Tình huống tự kiểm tra, bài tập và checklist vận hành Swarm

### 15.1. Tình huống A — Manager đang Drain nhưng vẫn là leader

Một swarm có ba managers. `manager-1` hiển thị `Ready / Drain / Leader`, hai manager còn lại `Ready / Active / Reachable`. Người vận hành khẳng định “Drain đã loại manager-1 khỏi consensus, vì thế cụm còn hai managers”.

**Yêu cầu:** Phản biện bằng cách phân biệt role, availability và manager status. Cần quan sát lệnh `docker node ls` nào để biết manager-1 còn là leader không? Tác động nào đến task placement, tác động nào đến Raft quorum? Nếu người vận hành muốn demote manager-1, phải chuẩn bị những gì?

**Gợi ý:** Drain chỉ xử lý khả năng chạy workload tasks; không tự demote khỏi Raft.

### 15.2. Tình huống B — Worker Ready nhưng service Pending

Service `api` yêu cầu bốn replicas với constraint `node.labels.zone==az2`. Cụm có ba worker Ready/Active, nhưng không node nào mang label `zone=az2`.

**Yêu cầu:** Vì sao Ready/Active không đủ? Phải xem `docker service ps --no-trunc`, service constraints và node labels ở đâu? Có nên xóa constraint ngay để đạt `4/4` không? Nếu zone là yêu cầu tuân thủ dữ liệu, phương án hợp lệ là gì?

**Gợi ý:** Thiếu eligible node chứ không phải manager đương nhiên bị lỗi; cần thêm node đúng zone/label theo phê duyệt.

### 15.3. Tình huống C — Hai replicas nhưng mất một host thì mất cả hai

Service `web` có `replicas=2`, cả hai task nằm trên `worker-1`. Cluster còn worker-2 nhưng không có policy spread và có constraints/resources khiến scheduler chọn worker-1.

**Yêu cầu:** Hai replicas đã tạo host-level HA chưa? Kiểm tra `service ps` và node topology; cân nhắc `replicas-max-per-node`, placement preferences, reserved resources, multiple failure domains và khả năng load balancing. Nếu task fail trên worker-1, manager sẽ làm gì và có đủ điều kiện để thay tasks không?

### 15.4. Tình huống D — Mất quorum nhưng HTTP vẫn hoạt động

Swarm có ba managers; hai managers mất kết nối. Các web tasks vẫn trả HTTP 200 qua những nodes chưa gặp lỗi. Operator thử `docker service scale` rồi gặp lỗi control plane.

**Yêu cầu:** Phân biệt data plane vẫn chạy và control plane không đủ quorum. Vì sao HTTP 200 không có nghĩa có thể update service? Cần khôi phục managers/connectivity thế nào theo runbook thay vì tự chạy `--force-new-cluster`?

### 15.5. Tình huống E — Đẩy image lên manager nhưng worker không chạy được

Image mới chỉ được `docker build -t local/api:2.0 .` trên manager. Service đặt ba replicas trên workers; task báo `No such image` hoặc pull failure.

**Yêu cầu:** Giải thích vì sao service spec không mang bytes của image từ manager sang từng worker. Thiết kế build/test/push image tới registry mà workers truy cập được; lưu image digest và kiểm tra platform/tag/auth/CA/network trên workers. So sánh với Compose local.

### 15.6. Tình huống F — Drain database node dẫn tới “mất dữ liệu”

Một service database đơn replica dùng local named volume ở worker-1. Worker-1 bị Drain; task db mới được lập lịch trên worker-2 nhưng trả dữ liệu rỗng.

**Yêu cầu:** Giải thích sự khác biệt giữa task rescheduling và data replication. File ở worker-1 đã thật sự bị xóa chưa? Những cơ chế nào cần thiết để database có HA đúng nghĩa (replication, external storage, migration, backup/restore, placement)?

### 15.7. Tình huống G — Global service không chạy trên một manager

Service log collector ở `global` mode có placement constraint `node.role==worker`. Cụm có hai workers và hai managers; collector chỉ có hai tasks.

**Yêu cầu:** Đây là bug hay đúng spec? Vì sao global mode + role constraint cho một task trên mỗi **eligible worker** chứ không phải mỗi node toàn cụm? Nếu muốn collector quan sát managers, có nên tự gắn Docker socket manager cho service không?

### 15.8. Tình huống H — Manager token bị lộ

Một engineer đưa nguyên output `docker swarm join-token manager` vào issue công khai. Không có dấu hiệu có node lạ đã join.

**Yêu cầu:** Vì sao vẫn là một security incident? Cần thu hẹp quyền issue, xoay token theo policy, kiểm tra membership/certificates/audit và cập nhật secret-handling process như thế nào? Không coi token mã hóa mạng là phương án duy nhất để bảo vệ manager API.

### 15.9. Tình huống I — Service 3/3 nhưng API có 30% HTTP 500

`docker service ls` hiển thị `web 3/3`; người vận hành kết luận sự cố đã giải quyết. App metrics cho thấy một task vẫn lỗi dependency auth và trả 500.

**Yêu cầu:** Phân biệt Task Running, healthcheck và request-level SLO. Cần dùng `docker service ps`, logs theo task/node, HTTP smoke test, error-rate metrics và dependency audit như thế nào? Vì sao chỉ đếm replicas không đủ để release production?

### 15.10. Tình huống J — Node đã Active nhưng workload không trở lại

Sau maintenance, `worker-3` được đổi từ Drain sang Active. Các tasks đã được điều phối sang worker-1/2 không tự quay lại worker-3.

**Yêu cầu:** Đây có phải lỗi scheduler không? Vì sao Swarm không bắt buộc rebalance tự động về node cũ nếu desired replicas đã đạt? Khi cần phân bổ lại, nên dùng rollout/placement policy và kiểm tra app availability/data risk ra sao?

### 15.11. Tình huống K — Host publishing gây xung đột cổng

Service `web` publish fixed host-mode port 18089, yêu cầu ba replicas nhưng chỉ có hai nodes worker phù hợp. Scheduler báo một task không thể chạy do port đang được sử dụng.

**Yêu cầu:** Giải thích `mode=host` khác ingress routing mesh. Cần thay đổi số nodes, cách publish ports, replicas-per-node hoặc external LB ra sao để bảo đảm yêu cầu? Vì sao tăng replicas mà không xét port occupancy có thể làm Pending tasks?

### 15.12. Tình huống L — Cập nhật ảnh thành công nhưng rollback dữ liệu thất bại

Swarm tự rollback service image từ `api:2.0` về `api:1.9` sau lỗi health, nhưng migration của `api:2.0` đã thay schema database. Bản `api:1.9` không đọc được dữ liệu mới.

**Yêu cầu:** Tại sao service rollback không đồng nghĩa data rollback? Thiết kế migration tương thích ngược, backup/restore plan, release coordination, canary/rollout health gates và image digest records.

### 15.13. Câu hỏi ôn tập

1. Swarm mode khác `docker compose up` trên một Engine ở khía cạnh điều phối nào?
2. Vì sao “node” và “worker” không đồng nghĩa?
3. Manager mặc định có thể chạy workload task không?
4. Manager leader bị Drain có tiếp tục thuộc control plane không?
5. Node role khác node availability ở đâu?
6. Node status Ready có bảo đảm app healthy không?
7. `Pause` và `Drain` khác nhau thế nào với tasks đang chạy?
8. `docker node ls` thường cần thực thi qua manager hay worker?
9. `MANAGER STATUS=Reachable` có nghĩa là worker không?
10. Service khác task và container như thế nào?
11. `replicas=3` có thể tạo ba tasks trên cùng một node không?
12. Khi một task thất bại, task ID/container ID có luôn được tái sử dụng không?
13. `docker service scale` thay desired state ra sao?
14. Khi container task bị `docker stop`, manager có thể phản ứng như thế nào?
15. Global service khác replicated service theo cách chọn số tasks như thế nào?
16. Scheduler dùng constraints, preferences và reservations để làm gì?
17. `node.labels.zone` cần được ai quản trị để đáng tin?
18. Vì sao một worker Ready/Active vẫn có thể không eligible?
19. Với ba managers, quorum cần bao nhiêu và chịu được bao nhiêu manager lỗi?
20. Tại sao bốn managers không chịu được nhiều lỗi hơn ba managers theo quorum majority?
21. Khi mất quorum, các containers đã chạy có nhất thiết bị dừng ngay không?
22. Leader lỗi có luôn đồng nghĩa cụm mất quorum không?
23. `docker node demote` khác `docker node update --availability drain` ở đâu?
24. Vì sao không nên Drain một node duy nhất trong cụm đơn node đang phục vụ production?
25. Manager join token và worker join token có cùng phạm vi quyền không?
26. Có phải mọi worker tự nhận source Dockerfile/image từ local manager không?
27. Ingress routing mesh có thể phục vụ client ở node không chạy task đích không?
28. `mode=host` của published port khác `mode=ingress` ở đâu?
29. Vì sao DNS/VIP không chứng minh database state đã được chia sẻ?
30. Named volume dùng local driver có tự được chuyển khi task reschedule sang node khác không?
31. `docker service logs` có phụ thuộc logging driver không?
32. Một service báo `3/3` có chứng minh mọi request đều thành công không?
33. `docker stack deploy` có build image từ Dockerfile như CI không?
34. Khi worker mất manager connectivity, local task containers có thể tiếp tục hoạt động không?
35. Muốn chứng minh rollout thành công, cần những bằng chứng gì ngoài `service update` exit code?

### 15.14. Checklist thiết kế Swarm trước khi triển khai

**Control plane và membership**

- [ ] Xác định Docker Engine/Swarm version, node identities và role của từng node.
- [ ] Có số managers/quorum phù hợp failure domains; không đặt tất cả managers trên cùng rủi ro chung.
- [ ] Biết leader, reachable/unavailable managers, và kế hoạch recovery mất quorum.
- [ ] Manager access, join tokens, certificates/CA, firewall và Raft state backup được bảo vệ.
- [ ] Có quy trình thay manager/promotion/demotion, không thực hiện vượt quorum tolerance.
- [ ] Xem manager workload scheduling/Drain theo resource isolation và policy.

**Scheduling và workload**

- [ ] Mọi service có mode replicated/global rõ, số replicas mong muốn và giới hạn capacity.
- [ ] Node availability Active/Pause/Drain được xác nhận theo maintenance schedule.
- [ ] Placement constraints/labels/prefs phù hợp region/zone/data security requirements.
- [ ] Reservations/limits, image OS/architecture và khả năng registry pull đã được kiểm tra.
- [ ] Không chỉ dựa số replicas để khẳng định host-level HA hoặc ứng dụng healthy.
- [ ] Có health/readiness/smoke tests, update policy và rollback plan.
- [ ] Quản lý image tag/digest, registry credentials và khả năng pull trên **mọi eligible workers**.
- [ ] Task history/logs và node placement được thu thập để chẩn đoán.

**Network và storage**

- [ ] Overlay/ingress ports, TLS và firewall private network đúng policy.
- [ ] Phân biệt service VIP/DNSRR, task IP và published service port.
- [ ] Chọn ingress hay host publish mode theo load balancer/port occupancy.
- [ ] Persistent volumes có replication/backup/data locality phù hợp; không dựa vào Swarm rescheduling để chuyển dữ liệu.
- [ ] Secrets/configs chỉ được cấp tới service cần, không bake credentials vào image.
- [ ] Quan sát network loss/partition, disk pressure, image pull latency và volume driver availability.

### 15.15. Checklist khi vận hành và ứng phó sự cố

- [ ] Xác nhận đúng Docker context và chạy manager-only commands trên manager có quyền.
- [ ] Lưu service name/ID, desired/observed replicas, task IDs, container IDs, node IDs và timestamp.
- [ ] Khi pending/rejected, xem `docker service ps --no-trunc` trước khi thay replicas.
- [ ] Khi Node Down, kiểm tra connectivity, host/agent/daemon và task placement ở cả manager và node.
- [ ] Khi manager unavailable, đánh giá quorum trước khi thao tác membership.
- [ ] Trước Drain, xác minh capacity nơi đến và tính bền vững dữ liệu ở node nguồn.
- [ ] Không nghĩ Active sau Drain sẽ tự tái cân bằng hoàn toàn mọi service.
- [ ] Với update, kiểm tra image digest, rollout policy, health và khả năng rollback.
- [ ] Với stack, không dùng `stack rm` để chữa một task lỗi không rõ nguyên nhân.
- [ ] Với logs, biết giới hạn logging driver/retention và nơi lưu logs từng worker.
- [ ] Có app SLO/metrics, không coi `service ls REPLICAS 3/3` là kết luận end-to-end.
- [ ] Không công bố join tokens, private keys, Docker socket hoặc environment secrets.
- [ ] Ghi lại kết quả sau remediation và kiểm tra dịch vụ, dữ liệu, bảo mật.

### 15.16. Bảng quyết định chọn lệnh đầu tiên

| Bạn đang hỏi | Lệnh/nguồn khởi đầu | Đọc tiếp gì? |
| --- | --- | --- |
| Engine này ở swarm không? | `docker info` | `Swarm.LocalNodeState`, `ControlAvailable` |
| Ai là manager/worker/leader? | `docker node ls` | `docker node inspect`, quorum |
| Node có nhận workload không? | `docker node ls` availability | `docker node ps` và constraints |
| Service muốn chạy bao nhiêu replicas? | `docker service ls` / `inspect` | Mode, replicas, update policy |
| Tasks đang nằm ở đâu? | `docker service ps --no-trunc` | Node, current/desired state, error |
| Worker có container nào của service? | `docker ps` trên **worker đó** | `docker inspect`, logs, process metrics |
| Vì sao tasks Pending? | `service ps --no-trunc` | Constraints, node status, resources, image/registry |
| Vì sao control plane không cập nhật được? | `docker node ls`/quorum telemetry | Manager connectivity và leader state |
| Có nên Drain node để bảo trì? | `docker node ps <NODE>` | Stateful data, capacity, quorum, change plan |
| Published port kết nối tới task nào? | Service publish mode và `service ps` | Ingress/host routing, logs, proxy |
| Image đã được cập nhật thật chưa? | `docker service inspect` + `service ps` | Image digest, rollout, smoke tests |
| Ứng dụng đạt SLO chưa? | Health/metrics/traces | Dependency availability và user transactions |

**Ghi nhớ:** Trong Docker Swarm, **manager quyết định và duy trì desired state**, **worker thực thi các task**, **node là Docker Engine có role và availability riêng**, còn **service là khai báo logic sinh ra các task/container thay thế được**. Một manager vẫn có thể chạy workload khi Active; `Drain` không tự demote manager; số replicas không tự bảo đảm HA; và Raft quorum bảo vệ control plane chứ không nhân bản dữ liệu trong local volume. Khi đánh giá hệ thống, hãy nối đủ **manager quorum → node eligibility → service spec → task placement → container/runtime → ứng dụng và dữ liệu**, rồi chỉ thay cấu hình sau khi có bằng chứng và kế hoạch rollback.
