# Task, số bản sao và trạng thái mong muốn

Khi chạy một container bằng `docker run`, người vận hành thường nghĩ theo mô hình “container này đang chạy hay đã dừng?”. Trong **Docker Swarm**, câu hỏi vận hành quan trọng hơn là: **service phải có bao nhiêu bản sao đang chạy, hiện có bao nhiêu, và Swarm manager đang làm gì để đưa hệ thống về trạng thái đã khai báo?**

Ví dụ, một service HTTP được cấu hình **3 replicas**. Nếu một task bị lỗi, Swarm không “hồi sinh” chính task đó; orchestrator tạo **task mới** để duy trì số bản sao mong muốn. Trong thời gian chuyển đổi, `docker service ls` có thể hiển thị `2/3`: số đang chạy chưa bằng số cần có. Đây là tín hiệu cần chẩn đoán, không phải lý do ngay lập tức xóa container hoặc sửa số replica thành 2.

Bài thuộc chương **Docker Swarm** của module Docker (mã dịch vụ `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`), kết nối kiến trúc Docker Engine, vòng đời container, mạng, volume, giới hạn tài nguyên, vận hành và khắc phục sự cố. Nội dung giải thích quan hệ **service → task → container**, cách Swarm duy trì **desired state**, hai mô hình **replicated/global**, cách đọc `docker service ls` và `docker service ps`, hành vi khi scale/update/node lỗi, và cách thực hành an toàn trên cluster riêng.

> **Phạm vi và an toàn:** Các lệnh thay đổi trạng thái cluster (`swarm init`, `service create/scale/update/rm`, `node update`) chỉ dành cho **Docker Engine/VM riêng phục vụ lab đã được phép sử dụng**. Trên Swarm thật hoặc shared Docker context, chỉ dùng những lệnh quan sát khi có quyền; không tự ý tạo cluster mới, drain node, force update hay xóa service. Ví dụ dùng Linux containers, Docker Engine Swarm mode và Bash; thao tác quản trị service phải chạy thông qua **manager node**.

## 1. Bốn khái niệm nền tảng: swarm, service, task và container

| Khái niệm | Định nghĩa | Ai quản lý và điều gì được giữ? |
| --- | --- | --- |
| **Swarm** | Cụm một hoặc nhiều Docker Engines (nodes) cùng thực hiện service workloads | Các **manager nodes** duy trì trạng thái cluster; **worker nodes** thực thi task |
| **Service** | Khai báo ứng dụng cần chạy: image, command, mode, replicas, network, resources, restart/update policy | Service có **ServiceSpec/desired state** được manager lưu và đối chiếu liên tục |
| **Task** | Đơn vị lập lịch nhỏ nhất: một lần cố gắng thực thi một container trên node | Có **task ID riêng** và lifecycle tiến **một chiều**; kết thúc rồi không trở lại chạy |
| **Container** | Tiến trình và môi trường filesystem/network thực thi task trên một Docker Engine | Trong Swarm hiện hành, **mỗi task tạo một container**; container được tạo/xóa theo task lifecycle |

**Replicated service** mô tả *muốn có N task đang chạy*. Nó không mô tả một tập N container cụ thể phải tồn tại mãi mãi. Đây là sự khác nhau giữa **khai báo ý định** và **điều khiển từng container**.

```mermaid
flowchart TD
    M["Swarm manager<br/>ServiceSpec + desired state"] --> S["Service: web<br/>mode=replicated, replicas=3"]
    S --> T1["Task: web.1<br/>ID A"]
    S --> T2["Task: web.2<br/>ID B"]
    S --> T3["Task: web.3<br/>ID C"]
    T1 --> C1["Container A trên node-1"]
    T2 --> C2["Container B trên node-2"]
    T3 --> C3["Container C trên node-2"]
    T2 -. "Nếu thất bại" .-> OLD["Task B: FAILED/SHUTDOWN<br/>lịch sử task"]
    S -. "Manager tạo task mới cho slot 2" .-> T2N["Task: web.2<br/>ID D"]
    T2N --> C2N["Container D ở node phù hợp"]
```

### 1.1. Task ID khác replica slot

Trong `docker service ps web`, tên hiển thị như `web.1`, `web.2` giúp nhận biết **slot replica** trong service. Một slot được mong muốn vẫn có thể trải qua **nhiều task ID khác nhau**:

```text
Service web, slot 2
  Task ID B → Container B → FAILED
  Task ID D → Container D → RUNNING
  [có thể có những lần thay thế khác]
```

Vì vậy, việc nhìn thấy nhiều dòng có tên `web.2` ở `docker service ps` **không nhất thiết là Swarm đang chạy nhiều bản sao của slot 2**. Một số dòng là **task lịch sử**. Phải đọc thêm **DESIRED STATE**, **CURRENT STATE**, **ERROR**, **NODE** và **task ID**.

### 1.2. Task không phải container có thể restart vô hạn

Swarm task là một **lần thực thi không quay ngược trạng thái**. Nếu task đi tới `FAILED`, `COMPLETE` hoặc `SHUTDOWN`, không có chuyện cùng task ID chuyển từ `FAILED` trở lại `RUNNING`. Tùy loại service, restart policy và desired state, manager **có thể tạo task mới** để thay thế.

Điều này khác tư duy `docker restart CONTAINER` ở Docker standalone: thao tác đó tái khởi động **cùng đối tượng container**, trong khi Swarm điều phối **service và các task thay thế**.

## 2. Desired state và reconciliation loop

**Desired state** (trạng thái mong muốn) là đặc tả mà manager chấp nhận khi người dùng tạo hoặc cập nhật service: số bản sao, image, cấu hình thực thi, tài nguyên, vị trí, restart/update policy, v.v. **Actual/current state** là điều các node và task thực tế đang báo về.

Swarm manager liên tục **reconcile** (đối chiếu và điều chỉnh): so sánh trạng thái thực tế với trạng thái đã khai báo, lập lịch task mới hoặc dừng task không còn cần, trong khả năng cluster đang có.

```mermaid
flowchart TD
    DS["Service desired state<br/>3 replicas RUNNING"] --> COMP{"So sánh với<br/>trạng thái hiện tại"}
    ACT["Worker báo task state<br/>2 RUNNING, 1 FAILED"] --> COMP
    COMP -->|"Thiếu bản sao"| NEW["Tạo task mới,<br/>chọn node phù hợp"]
    COMP -->|"Thừa bản sao"| STOP["Cho task thừa<br/>desired=SHUTDOWN"]
    COMP -->|"Đã phù hợp"| HOLD["Giữ trạng thái,<br/>tiếp tục quan sát"]
    NEW --> REPORT["Node tạo container,<br/>báo trạng thái về manager"]
    STOP --> REPORT
    REPORT --> COMP
```

**Điểm không được đánh đồng:** `desired replicas = 3` là yêu cầu được lưu; **không bảo đảm** lúc nào hệ thống cũng có ngay 3 container `RUNNING`. Scheduler cần node đủ tài nguyên, image pull thành công, network và runtime sẵn sàng, healthcheck/tiến trình hoạt động, cũng như một manager quorum để tiếp tục điều phối thay đổi.

### 2.1. Desired state có thể khác actual state hoàn toàn hợp lệ trong ngắn hạn

Một số ví dụ:

- Service vừa được tạo; tasks đang ở `NEW/ASSIGNED/PREPARING` nên cột `REPLICAS` có thể là `0/3`.
- Worker đang pull image lớn; service có thể hiện `1/3` rồi `3/3` sau một lúc.
- Node mất kết nối; task cũ chưa được xác nhận hoặc tasks mới đang được scheduler tạo.
- Update rolling từng batch; các task thuộc phiên bản mới và cũ tạm thời cùng tồn tại tùy update policy.
- Constraint đặt quá chặt hoặc memory reservation quá lớn; service có thể **kẹt ở pending** và mãi không đạt đủ replicas.

Khi actual khác desired, cần xác định đó là **độ trễ hội tụ bình thường** hay **sự cố ngăn hội tụ**. Chỉ nhìn một snapshot rồi gán nhãn lỗi là chưa đủ.

### 2.2. Những điều Swarm không tự giải quyết

Desired state và scheduler **không** thay thế:

1. Kiểm thử chất lượng/độ sẵn sàng của application; `RUNNING` không có nghĩa HTTP request hoặc transaction đã thành công.
2. Backup dữ liệu; task được tạo mới không mang theo writable layer của task cũ.
3. Đồng bộ dữ liệu giữa nodes; local named volume ở node A không tự được tái tạo nội dung trên node B.
4. High availability cho **một ứng dụng stateful không thiết kế replication**; nhiều task không đồng nghĩa dữ liệu nhất quán.
5. Capacity planning: 3 replicas trên 1 node vẫn có thể tạo điểm lỗi đơn.

## 3. Replica là gì và REPLICAS 2/3 nói lên điều gì?

Với một **replicated service**:

```text
desired replicas = 3
running task replicas hiện tại = 2
docker service ls: REPLICAS = 2/3
```

Cột `REPLICAS` trong `docker service ls` thể hiện **số task đang RUNNING / số task mong muốn** (đối với replicated services chạy lâu dài). Nó **không** phải tỉ lệ request thành công, số node đang online hay số container tồn tại trong toàn bộ lịch sử.

| Quan sát | Diễn giải phù hợp | Hành động tiếp theo |
| --- | --- | --- |
| `3/3` | Đã có 3 task đang RUNNING theo scheduler | Vẫn kiểm tra health/app response, traffic và placement |
| `2/3` | Có 2 task RUNNING, thiếu 1 so với desired | `service ps --no-trunc` và `node ls` để tìm chỗ kẹt |
| `0/3` ngay sau create | Tasks chưa chạy hoặc cluster chưa schedule được | Quan sát tiến trình/lỗi image, node/resources |
| `0/3` kéo dài | Mất khả năng hội tụ | Kiểm tra constraints, reservations, pull/registry, node availability |
| `0/0` | Service replicated được đặt desired replicas = 0 | Đó có thể là **tạm dừng có chủ đích**, không phải lỗi |
| `3/3` nhưng khách hàng vẫn lỗi | Số lượng task đủ nhưng readiness/DB/network/app sai | Chẩn đoán app logs, service discovery, health và dependencies |

### 3.1. Replica không đồng nghĩa một node

Nếu cluster có 2 nodes đủ điều kiện và desired replicas = 4, scheduler **có thể** đặt nhiều hơn một task trên cùng node. Không suy `4 replicas` nghĩa là `4 hosts` hay `4 fault domains`.

Tính phân tán thực tế phụ thuộc tài nguyên, constraints, placement preferences, node availability và topology. Có thể dùng `--replicas-max-per-node` trên Engine hỗ trợ để hạn chế số replica trên mỗi node, nhưng nếu constraints khiến không đủ node, task sẽ không chạy đủ.

### 3.2. Scale up, scale down và scale về 0

```text
docker service scale web=5
docker service scale web=1
docker service scale web=0
```

Đây là **cú pháp minh họa, KHÔNG chạy trên cluster dùng chung**. `docker service scale SERVICE=N` cập nhật desired replica count cho **replicated services**. Lệnh có thể trả về trước khi việc điều phối hoàn toàn hội tụ; phải kiểm tra `docker service ls/ps`.

Khi scale:

- **3 → 5**: manager tạo thêm các task cho số slot cần tăng; mỗi task mới tạo container khi được node chấp nhận.
- **5 → 2**: manager cho các task dư chuyển về desired `Shutdown` rồi dừng/xóa container theo lifecycle.
- **2 → 0**: **giữ định nghĩa service**, nhưng không còn task dài hạn nào được mong muốn RUNNING; rất hữu ích khi muốn tạm ngừng một service replicated.
- **0 → 2**: tạo task mới; không “phục sinh” task ID cũ và không giữ writable layer cũ.

**Không scale database về 0 rồi tin rằng dữ liệu sẽ tự khôi phục trong image.** Phải biết dữ liệu ở volume/storage nào, stateful node placement và thủ tục backup/restore; scale chỉ điều chỉnh task count.

## 4. Đọc đúng hai cột DESIRED STATE và CURRENT STATE

`docker service ps SERVICE` cung cấp góc nhìn task chi tiết hơn `docker service ls`. Hai cột quan trọng nhất:

- **DESIRED STATE**: trạng thái manager muốn **task cụ thể** tiến tới, ví dụ `Running` hay `Shutdown`.
- **CURRENT STATE**: trạng thái task **đang thực tế ghi nhận**, ví dụ `Preparing`, `Running`, `Rejected`, `Failed`, `Shutdown`, kèm tuổi của trạng thái.

Một **ví dụ minh họa, không phải output từ cluster thật**:

```text
ID         NAME       NODE      DESIRED STATE  CURRENT STATE           ERROR
TASK_A     web.1      node-a    Running        Running 5 minutes ago
TASK_D     web.2      node-b    Running        Preparing 4 seconds ago
TASK_B      \_ web.2  node-b    Shutdown       Failed 8 seconds ago    "task exited"
TASK_C     web.3      node-a    Running        Running 3 minutes ago
```

Điểm cần đọc:

1. `web.2` có **task mới TASK_D** đang `Preparing`, vì thế nó **chưa được tính là Running**.
2. Dòng thụt `\_ web.2` là **task lịch sử TASK_B**; `Desired=Shutdown` nhưng `Current=Failed` là thông tin hợp lệ về lần thực thi cũ.
3. Khi task mới vào `Running`, tổng replicas mới đạt `3/3`; trước đó có thể là `2/3`.
4. Lịch sử có thể chứa nhiều task cho cùng một slot sau update, restart/replace hoặc drain node. **Không cộng mọi hàng của service ps để tính số replica đang chạy.**

### 4.1. Desired Shutdown, Current Running có phải lỗi?

Trong khoảng thời gian task đang dừng, manager đã đặt `Desired=Shutdown` nhưng worker **chưa dừng xong** nên `Current` có thể vẫn `Running` hoặc trạng thái chuyển tiếp. Đây có thể là tình trạng nhất thời bình thường khi scale down hoặc rolling update.

Nếu kéo dài quá grace period hoặc có lỗi worker/daemon, cần xem service events/tasks và node health. Không kết luận chỉ từ một snapshot vài giây.

### 4.2. Desired Running, Current Rejected/Failed có ý nghĩa gì?

Một task đã bị worker từ chối hoặc thất bại vẫn được ghi trong lịch sử; manager có thể tạo **task thay thế** với desired `Running`. Lỗi cụ thể thường nằm ở cột `ERROR`, ví dụ image không pull được, cấu hình mount sai hoặc tài nguyên thiếu.

Đừng coi một task cũ Failed với Desired Shutdown là **một bản sao đang phải được phục hồi bằng cùng task ID**. Hãy tìm **task mới nhất cùng slot** và xem manager có tiếp tục tạo task hay không.

### 4.3. Lệnh quan sát quan trọng

```bash
# Những lệnh đọc-only, chỉ chạy từ manager/context được cấp quyền.
docker service ls
docker service ps web
docker service ps --no-trunc web
docker service ps --filter desired-state=running web
docker service ps --format 'table {{.Name}}\t{{.Node}}\t{{.DesiredState}}\t{{.CurrentState}}\t{{.Error}}' web
```

`--no-trunc` đặc biệt hữu ích khi cần full task ID, full image reference/digest và thông báo lỗi không bị cắt. `--filter desired-state=running` lọc **desired state**, không phải chỉ các task **đang CURRENT RUNNING**. Sau khi lọc, vẫn phải đọc `CurrentState`.

## 5. Task lifecycle: một chiều và có trạng thái kết thúc

Docker Docs mô tả task trải qua các trạng thái, từ khi được manager tạo đến khi chạy và kết thúc:

| Task state | Diễn giải | Điều nên kiểm tra nếu bị kẹt |
| --- | --- | --- |
| `NEW` | Task vừa được khởi tạo | Manager/scheduler đang xử lý |
| `PENDING` | Task chờ xử lý cấp tài nguyên/điều kiện | Node availability, reservations, placement constraints |
| `ASSIGNED` | Đã được gán cho node | Node daemon/agent có nhận task không |
| `ACCEPTED` | Node chấp nhận task | Image pull, mounts/network chuẩn bị |
| `READY` | Worker sẵn sàng bắt đầu | Quy trình chuẩn bị trước khi start |
| `PREPARING` | Runtime chuẩn bị image/container/network | Image registry, volumes, driver, network |
| `STARTING` | Container đang được start | Entry point, permissions, process startup |
| `RUNNING` | Task đang thực thi | Healthcheck, app readiness, network reachability |
| `COMPLETE` | Task kết thúc thành công | Bình thường cho jobs; cần xem policy ở long-running service |
| `FAILED` | Task kết thúc lỗi | Exit code, logs, OOM, signal, config |
| `REJECTED` | Worker từ chối task | ERROR chi tiết, image/platform/mount |
| `SHUTDOWN` | Task được yêu cầu dừng | Scale down/update, node drain, service removal |
| `ORPHANED` | Node không còn liên lạc quá lâu | Node/network/manager connectivity |
| `REMOVE` | Task được yêu cầu loại bỏ do service remove/scale | Scope của thao tác quản trị |

Docker Engine API có thể hiển thị thêm `ALLOCATED` trong một số ngữ cảnh. **Không phải task nào cũng đi qua đủ mọi trạng thái theo cùng một đường**: lỗi/nhánh hủy có thể làm lifecycle kết thúc sớm.

```mermaid
flowchart LR
    NEW["NEW"] --> PEN["PENDING"]
    PEN --> ASG["ASSIGNED"]
    ASG --> ACC["ACCEPTED"]
    ACC --> PREP["PREPARING / READY"]
    PREP --> START["STARTING"]
    START --> RUN["RUNNING"]
    RUN --> COMP["COMPLETE"]
    RUN --> FAIL["FAILED"]
    RUN --> SHUT["SHUTDOWN"]
    ASG -. "Có thể" .-> REJ["REJECTED"]
    FAIL -. "Không quay lại RUNNING" .-> NEWTASK["Manager tạo task KHÁC<br/>nếu desired/restart policy yêu cầu"]
    REJ -.-> NEWTASK
```

Sơ đồ là mô hình khái niệm. Thứ tự chính xác các trạng thái chuẩn bị có thể tùy runtime và không phải chuỗi tuyến tính bắt buộc; giá trị quan trọng là **task đã kết thúc không tự đi ngược lifecycle**. Một lần thay thế sẽ có **task ID mới**.

### 5.1. Service lâu dài khác job kết thúc thành công

Một dịch vụ web/worker **chạy lâu dài** thường mong đợi tasks ở `RUNNING`. Nếu process kết thúc bất ngờ, manager xử lý theo desired state và restart policy. Ngược lại, trong **job mode**, `COMPLETE` là **kết quả mong muốn** cho một lượt làm việc đã xong.

Vì vậy không dùng chung quy tắc “mọi task COMPLETE đều phải restart” cho cả replicated services và jobs.

## 6. Scheduler chọn node nào cho mỗi task?

Swarm scheduler nhận yêu cầu trong `ServiceSpec`, tìm những nodes đủ điều kiện rồi gán tasks theo trạng thái cluster. Có ba nhóm ràng buộc chính:

1. **Node availability/health:** node phải đủ điều kiện nhận task, không bị `Drain`, mất kết nối hoặc không sẵn sàng.
2. **Placement constraints/preferences:** bắt buộc node có labels/attributes phù hợp; preference hỗ trợ xu hướng phân bố nhưng không phải bảo đảm cứng.
3. **Resource reservations và runtime support:** CPU/memory đặt chỗ, kiến trúc platform, images, network/volume drivers và yêu cầu khả dụng thực tế.

```mermaid
flowchart TD
    SPEC["Desired: 3 replicas"] --> CHECK["Swarm scheduler"]
    CHECK --> A{"Node availability<br/>Active + Ready?"}
    A -->|"Không"| WAIT["Không gán task ở node đó"]
    A -->|"Có"| B{"Constraints / labels<br/>phù hợp?"}
    B -->|"Không"| WAIT
    B -->|"Có"| C{"Reservations<br/>đủ?"}
    C -->|"Không"| PEND["Task PENDING<br/>service chưa đủ replicas"]
    C -->|"Có"| ASSIGN["Assign task → worker"]
    ASSIGN --> EXEC["Worker tạo container<br/>báo current state"]
```

### 6.1. Constraints quá chặt có thể khiến 0/3 kéo dài

Ví dụ mẫu CLI **chỉ để phân tích**:

```text
docker service create --name example-app \
  --replicas 3 \
  --constraint 'node.labels.zone==blue' \
  --reserve-memory 2G \
  nginx:alpine
```

Nếu không có node nào mang label `zone=blue`, hoặc không node nào đủ memory **reservation**, manager **không thể gán đủ 3 tasks**. Tăng thời gian chờ hoặc chạy `docker service update --force` không sửa được sự thiếu capacity/label.

**Reservation khác limit:** `--reserve-memory` ảnh hưởng admission/scheduling; `--limit-memory` ràng buộc mức memory được phép sử dụng khi container chạy. Một task có thể được schedule nhưng chết OOM khi mức dùng vượt limit.

### 6.2. Node availability Active, Pause, Drain

| Availability | Scheduler hành xử ra sao? | Tác động tới replicas |
| --- | --- | --- |
| **Active** | Node sẵn sàng nhận tasks mới nếu đủ điều kiện | Có thể đưa service tới desired |
| **Pause** | Không nhận tasks mới; các tasks đang chạy thông thường được giữ | Giảm lựa chọn cho scale up/replacement |
| **Drain** | Không nhận tasks mới; tasks của Swarm services trên node được dừng/điều phối lại | Service có thể tạm tụt replica count nếu node khác chưa/không đủ sức |

`docker node update --availability drain NODE` là **thao tác thay đổi cluster quan trọng**, chỉ quản trị viên được phép thực hiện sau khi kiểm tra capacity, lưu trữ và kế hoạch bảo trì. Trạng thái Drain **không dừng standalone containers** tạo bằng `docker run` hoặc `docker compose up` trên node đó.

### 6.3. Không nên hiểu Swarm tự cân bằng lại mọi task khi node trở về

Sau khi đưa node từ `Drain` về `Active`, task đã được thay thế trên node khác **không nhất thiết tự chuyển về node cũ ngay**. Scheduler chủ yếu bố trí task khi cần tạo/thay thế theo desired state; không dùng việc node vừa active làm bằng chứng service sẽ được “re-balance” tức thời.

Đánh giá placement bằng `docker service ps`, `docker node ls` và cấu hình service; nếu cần thay đổi phân bố, sử dụng change plan/rolling update có kiểm soát, không force update ngẫu nhiên ở production.

## 7. Replicated, global và job modes: số bản sao không luôn có cùng nghĩa

Docker Swarm hiện hỗ trợ các **service modes**:

| Mode | Desired state là gì? | Cách tính số task | Use case phù hợp |
| --- | --- | --- | --- |
| **replicated** (mặc định) | Duy trì **N task đang chạy** | `--replicas N`; có thể scale 0 | Web/API, worker xử lý message dài hạn |
| **global** | Duy trì **một task trên mỗi node đủ điều kiện** | Tính theo số node/constraints hiện tại | Monitoring/logging agent theo node |
| **replicated-job** | Chạy **N lượt task đến khi COMPLETE** | N là tổng completions mong muốn; có giới hạn concurrency qua CLI | Batch/migration/scanning chia việc |
| **global-job** | Chạy **một task hoàn tất trên mỗi node phù hợp** | Theo số node; node mới cũng có lượt job riêng | Maintenance/checks theo node |

### 7.1. Replicated khác global

```mermaid
flowchart LR
    subgraph REPL["replicated service — replicas=3"]
      R1["node-a: task 1"]
      R2["node-b: task 2 + task 3"]
      R3["node-c: không có task"]
    end
    subgraph GLOB["global service — 3 node đủ điều kiện"]
      G1["node-a: 1 task"]
      G2["node-b: 1 task"]
      G3["node-c: 1 task"]
    end
```

**Replicated** khống chế tổng số task. **Global** khống chế một task mỗi node đủ điều kiện, không khai báo số replicas cố định. Khi một node mới được thêm và đủ điều kiện, global service sẽ cố tạo thêm task ở node đó.

`docker service scale SERVICE=N` **không áp dụng cho global services**. Nếu muốn giảm tập nodes của global service, phải xem lại placement constraints/node availability trên phạm vi được duyệt; không tìm cách buộc `--replicas` vào mode này.

### 7.2. Job mode cần phân biệt RUNNING và COMPLETE

Trong `replicated-job`, `--replicas 10` biểu thị **10 task executions cần hoàn tất**, không phải luôn cần 10 process RUNNING mãi. `--max-concurrent 2` (CLI hỗ trợ) có thể giới hạn chỉ tối đa 2 task jobs đang thực thi cùng lúc. Với `global-job`, một task được thực hiện trên mỗi node phù hợp; node mới tham gia có thể nhận một job.

Job ở trạng thái `COMPLETE` là kết quả mong muốn; job không tự restart chỉ vì đã hoàn tất. **Đừng đọc cột `REPLICAS` của job như tỷ lệ running/desired của một long-running replicated service**: các job đánh giá **completed/total** theo semantics riêng, tùy giao diện phiên bản.

### 7.3. Ví dụ lựa chọn mô hình

| Nhu cầu | Chọn mode | Vì sao |
| --- | --- | --- |
| 4 API instances phục vụ khách hàng liên tục | replicated, 4 | Tổng số bản sao rõ ràng |
| Agent xuất metrics trên tất cả worker nodes | global với constraint phù hợp | Một agent trên mỗi node |
| Chạy 20 lượt phân tích file rồi kết thúc | replicated-job | Số lượt hoàn thành cố định, không cần chạy mãi |
| Thu thập một báo cáo trạng thái ở mỗi node | global-job | Mỗi node một lượt hoàn thành |

Các mode job là phần mở rộng cần kiểm tra Engine/CLI/API version. Bài lab phía sau chỉ dùng **replicated service chạy lâu dài** để làm rõ core reconciliation.

## 8. Đọc ServiceSpec: điều chỉnh desired state ở đâu?

Với Swarm, định nghĩa service nằm trong **Swarm manager state**, không phải chỉ là một container đã chạy:

```bash
# Chỉ đọc; chạy trên manager có quyền.
docker service ls
docker service inspect --pretty SERVICE
docker service inspect --format '{{json .Spec.Mode}}' SERVICE
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec}}' SERVICE
docker service inspect --format '{{json .Spec.TaskTemplate.RestartPolicy}}' SERVICE
docker service inspect --format '{{json .Spec.TaskTemplate.Placement}}' SERVICE
docker service inspect --format '{{json .Spec.UpdateConfig}}' SERVICE
```

Các trường đáng chú ý:

- `.Spec.Mode.Replicated.Replicas` cho replicated services; `.Spec.Mode.Global` cho global mode.
- `.Spec.TaskTemplate.ContainerSpec.Image`, command/args/environment/user, mounts và healthcheck mô tả những container được task tạo.
- `.Spec.TaskTemplate.Resources` chứa limits/reservations dùng để lập lịch và kiểm soát tài nguyên.
- `.Spec.TaskTemplate.RestartPolicy` mô tả khi nào tạo task thay thế, delay và giới hạn thử lại.
- `.Spec.TaskTemplate.Placement` mô tả constraints và preferences.
- `.Spec.UpdateConfig` và `.Spec.RollbackConfig` mô tả hành vi rolling update/rollback.

**Chỉ nhìn container bằng `docker inspect` trên một node không đủ** để hiểu service desired state của toàn cluster. Cần đọc service specification trên manager.

### 8.1. Các lệnh nào thay đổi desired state?

| Lệnh | Tác động lên service | Lưu ý |
| --- | --- | --- |
| `docker service create` | Tạo service spec mới, scheduler tạo tasks | Chỉ chạy manager; image phải khả dụng |
| `docker service scale NAME=N` | Thay replica count trong replicated service | Có thể chưa hội tụ khi lệnh hoàn tất |
| `docker service update --replicas N` | Cũng cập nhật replica count | Có thể kết hợp các cấu hình update khác |
| `docker service update --image ...` | Thay image trong desired spec, thực hiện rollout | Task mới, image digest, rollback policy |
| `docker service update --force` | Buộc rollout/recreate service tasks dù spec khác không đổi | Dùng có chủ đích; không thay thế sửa lỗi dữ liệu |
| `docker service rollback NAME` | Trả spec về phiên bản trước được lưu cho rollback | Không phải undo của dữ liệu/migrations |
| `docker service rm NAME` | Xóa service khỏi Swarm và dừng/xóa tasks | Không dùng nhầm cho tạm ngừng; mất service spec |

Đây là **các lệnh ghi**; áp dụng trong lab riêng ở mục 11, không copy-paste tên service production.

## 9. Task failures, restart policy và “tự phục hồi”

Swarm quản lý task theo desired state **và restart policy**. Mặc định có cơ chế restart phù hợp cho long-running services; tuy nhiên các tùy chọn như `--restart-condition`, `--restart-delay`, `--restart-max-attempts` và `--restart-window` có thể làm thay đổi khi nào manager tạo task mới và bao nhiêu lần thử.

| Tình huống | Manager thường làm gì? | Điều cần cẩn trọng |
| --- | --- | --- |
| Container task crash | Ghi task failed, tạo task khác theo desired state/restart policy | Nếu app crash lặp lại, có thể thấy nhiều task history |
| Docker healthcheck thất bại | Task có thể bị đánh dấu thất bại và thay thế | Healthcheck sai khiến service lặp vô hạn dù app vẫn tốt |
| Worker node mất | Phát hiện mất node, cố bố trí task thay thế ở node đủ điều kiện | Cần quorum quản trị và đủ capacity/network |
| Node bị Drain | Shutdown tasks trên node, schedule task mới trên node Active | Không tác động standalone containers |
| Scale down | Tasks thừa nhận desired Shutdown | Đây là hành vi mong muốn, không phải crash |
| Rolling update | Tasks cũ được shutdown, tasks mới tạo theo UpdateConfig | Có thể có giai đoạn old/new cùng tồn tại |
| Restart policy `none` hoặc giới hạn attempts | Có thể không còn tiếp tục thử ở một số lỗi theo policy | Không hiểu “replicas=3” là bảo đảm tự chữa mọi lỗi |

```mermaid
sequenceDiagram
    participant O as Operator
    participant M as Swarm manager
    participant W as Worker
    O->>M: Desired: 3 replicas
    M->>W: Assign task T2 (slot 2)
    W-->>M: T2 RUNNING
    W-->>M: T2 FAILED
    M->>M: Reconcile desired vs current
    M->>W: Assign task T4 (slot 2)
    W-->>M: T4 PREPARING → RUNNING
    Note over M,W: Task T2 vẫn là lịch sử,<br/>không sống lại cùng task ID
```

### 9.1. Healthcheck và trạng thái RUNNING không phải cùng một thước đo

`RUNNING` cho biết task/container đang chạy theo runtime. Độ sẵn sàng thực tế còn phụ thuộc ứng dụng: HTTP endpoint, DB dependency, request success rate, latency và healthcheck logic. Một app có thể trả lỗi mọi request dù process vẫn còn chạy.

Mặt khác, healthcheck không phù hợp (timeout quá ngắn hoặc phụ thuộc service ngoài đang gián đoạn) có thể khiến tasks liên tục bị thay thế. Cần thiết kế startup period, retries và health endpoint bám sát tình trạng ứng dụng.

### 9.2. Replica không tự mang theo state từ task cũ

Task mới là container mới. **Writable layer** của task cũ không phải storage bền vững; nếu app ghi uploads/session/DB chỉ vào layer container, scheduler không nhân bản nội dung ấy sang task mới. Named volumes với **local driver** thường nằm trên từng node; trùng volume name trên hai nodes **không đồng nghĩa trùng dữ liệu**.

Với stateful workloads, cần storage/network/backup thiết kế riêng, placement hợp lý và phương án restore được kiểm tra. Swarm tự phục hồi **số task**, không tự tạo **data replication** hay **consistency** cho cơ sở dữ liệu.

## 10. Rolling update: khi desired image đổi thì task nào được thay?

Ngoài tăng/giảm replica count, service còn có các phần desired state như image, environment, mounts và update policy. Khi người vận hành cập nhật service, manager tạo những task mang spec mới và cho các task theo spec cũ dừng theo **rolling update policy**.

```text
# CHỈ MINH HỌA CÚ PHÁP - KHÔNG CHẠY TRÊN SHARED CLUSTER.
docker service update \
  --image example/web:2.0 \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-order stop-first \
  --update-failure-action pause \
  web
```

| Tham số | Ý nghĩa | Vấn đề vận hành |
| --- | --- | --- |
| `--update-parallelism 1` | Cập nhật tối đa 1 task trong mỗi batch | Giới hạn tác động; rollout có thể lâu |
| `--update-delay 10s` | Chờ giữa các batch cập nhật | Cho monitoring quan sát trước batch tiếp theo |
| `--update-order stop-first` | Dừng task cũ trước, sau đó tạo/chạy task mới cho slot | Tạm giảm capacity; không cần tài nguyên chạy song song |
| `--update-order start-first` | Cố chạy task mới trước khi dừng cũ | Có thể cần **capacity/port** bổ sung; không bảo đảm zero downtime |
| `--update-monitor` | Khoảng theo dõi task mới để tính thất bại rollout | Cần phù hợp thời gian startup/health |
| `--update-failure-action pause` | Tạm dừng rollout khi vượt failure threshold | Không tự sửa lỗi image hoặc dependencies |
| `--update-failure-action rollback` | Cấu hình rollback tự động khi lỗi theo policy | Rollback spec không khôi phục data migrations |
| `--update-max-failure-ratio` | Tỷ lệ failures chấp nhận trong batch/rollout | Cần kiểm tra với SLA/availability |

Không coi `REPLICAS=3/3` trong lúc rolling update là bằng chứng **cả 3 task đều đã dùng image mới**. Trong một giai đoạn, có thể có task cũ đang chạy và task mới đang được tạo. Đối chiếu **IMAGE**, **NODE**, **DESIRED/CURRENT**, task histories và `.UpdateStatus`.

### 10.1. Forced update cũng tạo task mới

```text
docker service update --force web
```

`--force` làm service tasks được triển khai lại theo update policy dù không có thay đổi khác trong spec. Đây **không phải** `docker restart` chính container cũ; task IDs/container IDs có thể đổi. Dùng có kế hoạch khi cần rollout/recreate, ví dụ để kiểm tra hành vi thay thế task trong lab. Không dùng forced update để “chữa” pending do node không đủ memory hoặc registry không truy cập được.

### 10.2. Rollback quay về service spec trước, không hoàn tác dữ liệu

```text
docker service rollback web
docker service inspect --pretty web
docker service ps --no-trunc web
```

Đây là cú pháp tham khảo, **không thực thi trên môi trường thật nếu chưa phê duyệt**. `docker service rollback` đưa service specification về phiên bản trước được manager lưu. Nếu release mới đã migration database hoặc ghi dữ liệu theo schema không tương thích, rollback container image **không tự rollback database/volume**.

### 10.3. Task history không đồng nghĩa đang chạy hai replica cho một slot

Ví dụ sau một update của `web` có 2 replicas:

```text
TASK P   web.1        image:v2   Desired Running   Current Running
TASK Q    \_ web.1    image:v1   Desired Shutdown  Current Shutdown
TASK R   web.2        image:v2   Desired Running   Current Running
TASK S    \_ web.2    image:v1   Desired Shutdown  Current Shutdown
```

Bốn hàng thể hiện **hai slot đang chạy + hai task lịch sử**, không phải bốn replicas. Lịch sử tasks bị giới hạn bởi cluster task history retention, có thể được quản lý bởi tùy chọn `--task-history-limit` của Swarm; khi lịch sử cũ bị cắt bỏ, hãy dựa thêm vào logging/metrics/audit tập trung.

## 11. Bài lab an toàn: một Swarm một node, quan sát scale và replacement

**Điều kiện:** Chỉ làm trên một **Docker Engine/VM mới, độc lập và dành riêng cho học tập**. Không dùng laptop/daemon đang chạy container có giá trị nếu việc chuyển vào Swarm mode không nằm trong kế hoạch. Không dùng shared manager, không tham gia Swarm production, không expose registry secrets hay public service ports.

Lab dùng image Alpine và lệnh `sleep 3600` để tạo một tiến trình lâu hơn thời gian thực hành. Nó không cần HTTP, database, bind mount, named volume hay ingress. Nếu image không tải được từ registry, ghi nhận sự cố và không thay bằng image chưa tin cậy.

### 11.1. Kiểm tra daemon trước khi init

```bash
# READ-ONLY; xác nhận context đang trỏ tới Docker VM chuyên dụng.
docker context show
docker version
docker info --format 'SwarmLocalNodeState={{.Swarm.LocalNodeState}}'
docker service ls
```

Trước khi init, `SwarmLocalNodeState` có thể là `inactive`; `docker service ls` sẽ báo cần manager nếu chưa ở swarm. Nếu output cho biết daemon **đã tham gia Swarm**, **không chạy lại init**, không `swarm leave` và không coi đó là VM lab mới. Hãy dùng cách quan sát read-only ở mục 12.

Chỉ trên **VM lab chưa thuộc swarm**:

```bash
docker swarm init
docker node ls
docker info --format 'Swarm={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'
```

Nếu máy có nhiều giao diện mạng và Docker yêu cầu `--advertise-addr`, chọn **IP thuộc interface của VM lab** theo cấu hình network được duyệt; không đoán IP và không chọn interface production. Trên một node manager, Swarm có thể vừa quản lý vừa chạy service tasks. Đây là lab **không có tính sẵn sàng cao**: manager/host chết thì không có cluster khác tiếp quản.

### 11.2. Tạo replicated service 2 bản sao

Trước khi tạo, xác nhận tên `swarm-tasks-lab` chưa thuộc người khác. Trên manager của **VM lab riêng**:

```bash
docker service ls

docker service create \
  --name swarm-tasks-lab \
  --mode replicated \
  --replicas 2 \
  --restart-condition any \
  alpine:3.21 sleep 3600

docker service ls
docker service ps swarm-tasks-lab
docker service inspect --pretty swarm-tasks-lab
```

Kỳ vọng sau khi hội tụ:

```text
NAME              MODE         REPLICAS
swarm-tasks-lab   replicated   2/2
```

Hai task có thể được đặt **trên cùng node manager của VM lab**; điều đó là đúng vì ví dụ chỉ có một node. Service tạo containers trên node theo scheduler, khác với việc người vận hành phải gọi `docker run` hai lần.

Nếu `REPLICAS=0/2` hoặc `1/2` ngay sau lệnh create, xem `docker service ps --no-trunc swarm-tasks-lab`, đừng vội xóa hay tạo lại service. Nếu image pull chưa hoàn thành, các tasks có thể đang `Preparing`.

### 11.3. Ghi lại task IDs và kiểm tra containers thật

```bash
docker service ps --no-trunc swarm-tasks-lab
docker service inspect --format '{{json .Spec.Mode}}' swarm-tasks-lab

# Trên node thực thi task (VM lab đang là một node).
docker ps --filter label=com.docker.swarm.service.name=swarm-tasks-lab
```

Quan sát:

- ServiceSpec chứa desired `Replicated.Replicas=2`.
- `docker service ps` có **hai task IDs** mới, thường tên logic `swarm-tasks-lab.1` và `.2`.
- `docker ps` của node đó thấy **containers** thuộc tasks. Trên cluster nhiều node, `docker ps` chỉ nhìn **container ở Docker daemon được kết nối**, còn `docker service ps` trên manager tổng hợp tasks của cả cluster.

Ghi task IDs vào sổ lab; mục tiếp theo sẽ chứng minh **ID cũ không được sử dụng lại** khi task bị thay.

### 11.4. Scale 2 → 3 → 1 → 0 → 2

```bash
# Chỉ thay service do lab này tạo.
docker service scale swarm-tasks-lab=3
docker service ls
docker service ps swarm-tasks-lab

docker service scale swarm-tasks-lab=1
docker service ls
docker service ps swarm-tasks-lab

docker service scale swarm-tasks-lab=0
docker service ls
docker service ps swarm-tasks-lab

# Service spec vẫn tồn tại; tạo tasks mới khi tăng desired.
docker service scale swarm-tasks-lab=2
docker service ls
docker service ps --no-trunc swarm-tasks-lab
```

**Ghi nhận ở mỗi bước:**

| Lần thay đổi | Desired replicas | Cột REPLICAS kỳ vọng *sau hội tụ* | Ý nghĩa lịch sử |
| --- | --- | --- | --- |
| Vừa tạo | 2 | `2/2` | Có hai task lần đầu |
| Scale up | 3 | `3/3` | Tạo thêm task cho slot mới |
| Scale down | 1 | `1/1` | Tasks không cần nữa chuyển Shutdown |
| Scale về 0 | 0 | `0/0` | Service còn nhưng không có task running mong muốn |
| Scale lại | 2 | `2/2` | Tạo task IDs mới cho những slot đã bị dừng |

**Tại thời điểm ngay sau scale**, output có thể chưa khớp bảng; lệnh thay đổi desired state không bảo đảm tất cả tasks đã chạy xong. Không dùng `sleep 2` làm “chứng minh hội tụ” chung; quan sát `docker service ls/ps` cho tới khi đủ hoặc xác định lỗi.

### 11.5. Buộc rollout để thấy task được thay, không gây crash thật

Sau khi `swarm-tasks-lab` đã về `2/2`, chụp task IDs trước:

```bash
docker service ps --no-trunc swarm-tasks-lab

# Trên VM lab độc lập, không dùng trên production.
docker service update \
  --force \
  --update-parallelism 1 \
  --update-delay 3s \
  swarm-tasks-lab

docker service ls
docker service ps --no-trunc swarm-tasks-lab
docker service inspect --format '{{json .UpdateStatus}}' swarm-tasks-lab
```

Kỳ vọng sau khi cập nhật hoàn thành:

- Tổng `REPLICAS` trở lại `2/2`.
- **Hai replica slots** vẫn mang tên logic `swarm-tasks-lab.1/.2`.
- Các **task IDs mới** thay thế task IDs trước update; task cũ còn trong lịch sử với `Desired=Shutdown` và `Current=Shutdown`.
- Vì `update-parallelism=1`, manager cập nhật theo batch một task, dù trong thời gian ngắn số tasks RUNNING có thể giảm hoặc biến động theo update order.

Đây là cách minh họa **reconciliation + task immutability** mà không cố tình gây OOM hoặc kill tiến trình trên host. Nếu thấy Failed/Rejected, xem cột ERROR thay vì chạy lại `--force` liên tiếp.

### 11.6. Dọn service lab và xử lý swarm state an toàn

```bash
# Xác nhận đúng service lab và không còn cần lịch sử task.
docker service inspect --pretty swarm-tasks-lab
docker service rm swarm-tasks-lab
docker service ls
```

**Chỉ khi bạn chính là người đã tạo Swarm một node này trong VM dùng một lần, chắc chắn không có service hoặc node khác, và thật sự muốn đóng lab**, có thể rời Swarm theo quy trình của VM lab:

```text
# KHÔNG CHẠY TRÊN SWARM THẬT.
docker swarm leave --force
```

`--force` ở manager có thể ảnh hưởng nghiêm trọng tới cluster. Trên daemon đã tham gia Swarm từ trước hoặc bất kỳ cluster nhiều node nào, **không chạy lệnh này**; chỉ dọn service lab riêng do bạn tạo và trả lại quyền quản lý cho người sở hữu cluster.

Không dùng `docker system prune`, `docker volume prune` hay thay đổi image/containers không thuộc lab.

## 12. Quan sát Swarm thật mà không thay đổi desired state

Nếu đang làm việc trong tổ chức, bạn có thể **kiểm kê bằng các lệnh đọc-only** trên manager được cấp quyền. Mục đích là so sánh desired/current và tìm nguyên nhân khác biệt, **không sửa cluster trong bước quan sát**.

```bash
# Xác định Docker Engine/manager trước khi xem service.
docker context show
docker info --format 'SwarmState={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'
docker node ls
docker service ls

# Thay SERVICE bằng service name/ID đã xác minh chủ sở hữu.
docker service inspect --pretty SERVICE
docker service ps --no-trunc SERVICE
docker service inspect --format '{{json .UpdateStatus}}' SERVICE
```

Với một node cụ thể mà bạn được phép xem:

```bash
docker node inspect --pretty NODE_ID
docker node ps NODE_ID
```

**Khác biệt quan trọng:**

- `docker service ps SERVICE`: tập hợp tasks thuộc **service**, có thể chạy trên nhiều nodes, kèm trạng thái lịch sử.
- `docker node ps NODE_ID`: tập hợp tasks được scheduler đặt tại **node đó**.
- `docker ps` trên một Docker Engine: chỉ containers trên Engine đang kết nối, **không phải toàn bộ tasks cluster**.
- `docker service inspect`: spec mong muốn và update status của service, không phải toàn bộ per-container logs.

### 12.1. Trường hợp manager quorum không đủ

Manager nodes dùng Raft để nhất quán trạng thái cluster. Một Swarm một manager đủ cho lab, **không chịu lỗi mất manager**; cluster cần nhiều manager theo thiết kế quorum phù hợp để tiếp tục điều phối sau sự cố.

Khi quorum bị mất, tasks đã chạy có thể tiếp tục thực thi trên workers, nhưng **không thể giả định manager vẫn lập lịch/reconcile những thay đổi mới**. Đừng cố chạy `docker service scale` nhiều lần hoặc tự khởi tạo cluster thay thế để “ép đủ replicas” trong khi chưa có kế hoạch phục hồi quorum.

### 12.2. Lịch sử task không lưu mãi mãi

`docker service ps` cho thấy những tasks lịch sử **trong phạm vi retention**. Swarm có thiết lập `task-history-limit` quản trị lượng lịch sử lưu. Khi task cũ không còn trong output, **đừng suy không có lỗi trước đó**; cần logging, metrics và audit tập trung cho điều tra lâu dài.

`docker service logs SERVICE` có thể hỗ trợ điều tra nếu log driver/config hỗ trợ; không phải mọi backend đều cung cấp service logs theo cùng cơ chế. Docker Engine worker/manager logs và ứng dụng cũng có giá trị nếu được thu thập đúng quyền.

## 13. Khi task không vào RUNNING: playbook theo từng trạng thái

Không phải mọi tình huống thiếu replicas đều là crash loop. Chọn **CurrentState gần nhất của task đang được mong muốn chạy** trước khi sửa.

| Triệu chứng | Nguyên nhân cần kiểm tra | Lệnh đọc-only / bước tiếp theo |
| --- | --- | --- |
| `0/3`, tasks `Pending` | Constraints không có node khớp, memory/CPU reservations quá cao, node Drain | `service inspect`, `node ls/inspect` |
| Tasks `Assigned` lâu | Worker không nhận/sẵn sàng, engine/agent/network manager–worker | `node ls`, `node inspect`, daemon logs |
| Tasks `Preparing` lâu | Pull image lớn, registry auth, volume/network driver | `service ps --no-trunc`, node logs/image availability |
| Tasks `Rejected` | Worker từ chối do image/mount/platform/driver/resources | Đọc **ERROR** full, so sánh node architecture và image |
| Tasks `Failed` ngay sau start | Entrypoint lỗi, permission, env/config, port, OOM, app exits | Task ERROR/exit code, logs, spec, memory limits |
| Tasks `Running` rồi `Failed` liên tục | App crash/healthcheck, dependency không sẵn sàng, resource leak | Service logs, events, healthcheck/restart policy |
| Tasks cũ `Shutdown` sau update | Rollout bình thường, task mới thay thế | So task hiện tại với update status, không gọi đó là failure |
| `3/3` nhưng requests lỗi | Tasks running không bảo đảm app readiness, ingress, DB, DNS | App health/metrics, overlay network/routing mesh |
| `1/3` sau Drain | Task đang reschedule, node còn lại không đủ capacity | Node availability, resource reservations, task placement |
| Global service thiếu task trên một node | Node không đủ điều kiện do constraints, Drain, unavailable, resources | Inspect mode/constraints/node status |
| Job task `Complete` | Công việc kết thúc thành công theo thiết kế | Đánh giá completed/total, không ép job chạy mãi |
| Manager lỗi quorum | Không duy trì được thay đổi cluster/reconciliation như mong đợi | Quorum/member health, runbook khôi phục quản trị |

### 13.1. Từng bước điều tra một lỗi 2/3 kéo dài

```mermaid
flowchart TD
    START["docker service ls: 2/3 kéo dài"] --> PS["docker service ps --no-trunc"]
    PS --> Q{"Task mong muốn Running<br/>đang ở trạng thái nào?"}
    Q -->|"Pending"| P["Check constraints, reservations,<br/>node Active/Ready"]
    Q -->|"Preparing/Assigned"| A["Check image pull, node agent,<br/>network & volume drivers"]
    Q -->|"Rejected/Failed"| F["Read ERROR + service logs,<br/>startup, permissions, OOM"]
    Q -->|"Running"| R["Kiểm tra task mới nhất,<br/>cập nhật lại service ls và health"]
    P --> FIX["Đề xuất sửa đúng root cause<br/>sau approval"]
    A --> FIX
    F --> FIX
    R --> FIX
    FIX --> VERIFY["Quan sát converge → 3/3,<br/>health và data consistency"]
```

### 13.2. Vì sao tăng replicas không phải cách chữa mọi lỗi?

Nếu `2/3` do không có node nào thỏa memory reservation, tăng desired từ 3 lên 5 có thể tạo thêm tasks **Pending**, chứ không giúp task cũ chạy. Nếu image không pull được, việc tăng replicas cũng chỉ mở rộng số task thất bại và tăng log noise.

**Sửa nguyên nhân trước**: capacity/constraints, registry, image digest/platform, storage, secrets/config hoặc ứng dụng. Khi cluster hội tụ được, mới đánh giá scale dựa trên traffic và SLO.

## 14. Swarm service/stack khác Docker Compose chạy trên một host

Cả Docker Compose lẫn Swarm có thể sử dụng YAML tương tự để mô tả ứng dụng, nhưng **vòng đời thực thi khác nhau**:

| Chủ đề | `docker compose up -d` | `docker stack deploy` / Swarm |
| --- | --- | --- |
| Đơn vị điều phối | Containers của Compose project trên Docker Engine được kết nối | **Swarm service/task** trên cluster |
| Ai duy trì desired replicas? | Compose CLI không phải bộ điều phối luôn chạy theo mô hình Swarm | Swarm manager scheduler/orchestrator |
| Placement trên nhiều nodes | Không tự lập lịch đa node | Scheduler đặt tasks trên các nodes phù hợp |
| Số bản sao | `--scale` của Compose/triển khai tương ứng | `deploy.replicas` hoặc `service scale` với replicated service |
| Rolling update/service task history | Không cung cấp cùng Swarm service/task semantics | `UpdateConfig`, `service ps` có task history |
| Networking | Compose network trên Docker Engine tương ứng | Overlay network/routing mesh/service discovery khi cấu hình phù hợp |
| Lệnh quan sát | `docker compose ps/logs` | `docker service ls/ps`, `docker stack ps`, `docker node ls` |
| Thay đổi khai báo | `compose up` so khớp containers với model | `stack deploy` cập nhật Swarm service specs |

**Không chạy `docker compose up` rồi kỳ vọng `docker service ls` có cùng những containers ấy như Swarm tasks.** Những container standalone do Compose quản lý không được Swarm scheduler tái lập nếu worker node mất.

### 14.1. Mẫu stack có replicated service

Ví dụ minh họa file `stack.yml` dành cho một cluster Swarm **đã được quản trị riêng**:

```yaml
services:
  api:
    image: nginx:1.27-alpine
    deploy:
      mode: replicated
      replicas: 3
      restart_policy:
        condition: any
      placement:
        constraints:
          - node.platform.os == linux
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: pause
    networks:
      - app-net

networks:
  app-net:
    driver: overlay
```

Đây là mô hình để học `deploy.mode`, `deploy.replicas` và `update_config`. Image tag chỉ để minh họa; khi triển khai thật nên dùng image digest đã duyệt. Swarm stack support sử dụng **tập tính năng Compose/stack tương thích với CLI/Engine đang dùng**, không phải mọi tính năng mới của Compose local đều được `docker stack deploy` hỗ trợ.

```text
# CHỈ TRIỂN KHAI nếu bạn là quản trị viên của một Swarm lab riêng.
docker stack deploy -c stack.yml demo
docker stack services demo
docker stack ps demo
docker service inspect --pretty demo_api
docker stack rm demo
```

Tên Swarm service thường được gắn prefix tên stack, ví dụ `demo_api`. Khi số replicas thay đổi, scheduler tạo/dừng tasks theo service spec; đừng gọi `docker compose up` trên file stack ở một node khác rồi nghĩ rằng nó đang cập nhật cùng service.

### 14.2. Drift giữa CLI update và stack file

Nếu người vận hành dùng `docker service scale demo_api=5`, desired replicas hiện tại của service thành 5. Nhưng file `stack.yml` vẫn có `replicas: 3`. Khi lần sau `docker stack deploy -c stack.yml demo` tái áp dụng khai báo, **desired state có thể trở lại 3**, tùy thay đổi/semantics của service spec.

Do đó phải chọn **nguồn chân lý**: IaC/stack manifest, quy trình scale khẩn cấp hay controller tự động. Nếu cần scale tạm thời qua CLI, ghi change/audit và cập nhật manifest để tránh “bị kéo về” vào lần deploy kế tiếp.

## 15. Hạ tầng thực tế: replicas, network và stateful storage

### 15.1. Có 3 replicas không đồng nghĩa có 3 vùng lỗi

Một service có `replicas=3` có thể nằm:

- Cả ba tasks trên **một node** nếu đó là node duy nhất và đủ tài nguyên.
- Hai tasks trên node A, một task trên node B.
- Mỗi task trên một node khác nhau khi topology/constraints/capacity phù hợp.

Nếu muốn chịu lỗi node, cần **số node đủ**, phân bố tasks hợp lý, không có shared single point of failure, đúng ingress/network/storage và đủ capacity để chạy tasks thay thế. Nhóm manager phải có quorum để duy trì hoạt động quản trị khi có sự cố.

### 15.2. Routing mesh và DNS không tự chứng minh app sẵn sàng

Swarm hỗ trợ service discovery và routing mesh cho published ports theo cấu hình. Tuy nhiên:

- `RUNNING` là trạng thái task/container, không phải một hợp đồng rằng DB, cache hay API của ứng dụng đã sẵn sàng.
- Service discovery VIP/DNS có thể phân phối request giữa các tasks, nhưng người vận hành vẫn phải kiểm tra healthcheck, timeout, retries và graceful shutdown.
- Khi rollout, các task được dừng/tạo có thể khiến active connections bị gián đoạn nếu ứng dụng không drain, session không chia sẻ hoặc capacity không đủ.
- Với published port mode `host` (khác ingress routing mesh), ràng buộc host port còn ảnh hưởng placement/số task trên node.

**Không lấy cột `3/3` làm thay thế cho smoke test và application monitoring.**

### 15.3. Swarm không sao chép named volume giữa nodes

Hãy tưởng tượng service ghi vào `/data` gắn named volume local `app-data` trên worker A. Khi node A lỗi và Swarm tạo task mới trên worker B, **tên volume local trùng nhau không chứng minh nội dung dữ liệu giống nhau**.

| Thành phần lưu trạng thái | Hành vi khi task bị thay thế/di chuyển | Yêu cầu vận hành |
| --- | --- | --- |
| Container writable layer | Không tự được chuyển qua task mới | Không lưu dữ liệu cần persist ở layer |
| Named volume driver local | Phụ thuộc node chứa volume; không đồng bộ giữa nodes | Placement cố định nếu phù hợp, hoặc storage có replication |
| Bind mount host path | Tham chiếu đường dẫn trên node **được schedule**, có thể khác dữ liệu giữa nodes | Kiểm kê host path/ownership; không assume path giống là data giống |
| External/distributed volume driver | Có thể cung cấp shared/remote storage theo đặc tính driver | Kiểm tra attach modes, consistency, fencing, backup |
| Database ngoài cluster | Task mới có thể kết nối lại nếu network/secrets/config phù hợp | HA, migration và credentials được quản lý |
| Secrets/configs của Swarm | Được gắn vào tasks được cấp quyền theo service spec | Rotate/version, scope, không log giá trị |

**Scale replicas của database lên 3 không làm database tự có replication protocol hoặc leader election.** Các ứng dụng stateful phải có thiết kế dữ liệu riêng; Swarm chỉ là một thành phần điều phối container.

### 15.4. Giới hạn tài nguyên ảnh hưởng trực tiếp đến số task thực tế

Ví dụ service đòi mỗi replica reservation 1 GiB RAM. Nếu cluster chỉ còn 2 GiB khả dụng theo scheduler, desired `replicas=3` có thể chỉ hội tụ được 2 tasks. **Không sửa bằng cách bỏ memory reservation bừa**: có thể khiến workload bị OOM sau khi schedule.

Xác minh `.Spec.TaskTemplate.Resources.Reservations`, `docker node inspect`, giới hạn CPU/memory thực tế và sức khỏe node. Tách hai câu hỏi: scheduler **có thể đặt task không?** và container **chạy ổn khi đã được đặt không?**

## 16. Các hiểu nhầm thường gặp

| Nhận định sai | Giải thích đúng | Cách kiểm chứng |
| --- | --- | --- |
| “Replicas 3 nghĩa là 3 máy” | Scheduler có thể đặt nhiều tasks trên một node | `docker service ps` và cột NODE |
| “`2/3` là có 3 container, 2 cái healthy” | Là **2 task RUNNING / 3 desired** cho replicated long-running service | `docker service ls`, `service ps` |
| “Task Failed rồi manager restart task ID đó” | Task lifecycle tiến một chiều; task thay thế có ID mới | `service ps --no-trunc` |
| “Dòng Shutdown cũ là một replica cần restart” | Dòng thụt là task history; desired Shutdown có thể đúng | So task mới nhất theo slot và task ID |
| “Desired Running nghĩa là process đang Running” | Desired và Current là hai cột khác nhau | `docker service ps` |
| “Scale 0 xóa định nghĩa service” | Với replicated service, scale 0 giữ service spec | `docker service inspect` |
| “Global service cũng scale bằng replicas=3” | Global theo số nodes đủ điều kiện, không dùng `service scale` | `docker service inspect .Spec.Mode` |
| “Task COMPLETE luôn là lỗi” | Với job mode, COMPLETE là kết quả mong muốn | Xem service mode và job semantics |
| “Đã 3/3 nên application chắc chắn OK” | Không chứng minh HTTP success/readiness/data integrity | Health/metrics/smoke tests |
| “Node trở về Active là tasks tự rebalance ngay” | Scheduler không cam kết tự di chuyển task đã được đặt về node cũ | Quan sát NODE trước/sau |
| “Drain node làm dừng mọi docker run container” | Drain chỉ ảnh hưởng Swarm services, không standalone containers | `docker ps` vs `node ps` |
| “Force update giúp thiếu node trở thành đủ node” | Không tạo thêm capacity hoặc sửa constraint sai | Node/resources/placement |
| “Tăng replicas làm database có HA” | Replicas không tự sao chép dữ liệu | Storage/database architecture |
| “docker compose up là Swarm deploy” | Compose local và Swarm service/stack có vòng đời khác nhau | `docker service ls` vs `docker compose ps` |
| “Rollback image là rollback database” | Chỉ service spec trở lại; data migration không tự hoàn tác | Restore/migration plan |
| “Thấy 4 dòng service ps nghĩa 4 replicas” | Output gồm task lịch sử | Phân biệt desired/current và slot |
| “Scale command trả về nghĩa là đã hội tụ” | Scaling có thể bất đồng bộ | Theo dõi service ls/ps và app health |
| “Node còn Ready thì không thể thiếu task” | Có thể Drain, thiếu reservation hoặc constraint mismatch | Node availability/ServiceSpec |

## 17. Kịch bản phân tích: service báo 2/3 sau khi mất một node

**Giả định** cluster có ba nodes A, B, C, service `api` muốn 3 replicas; mỗi node đang chạy một task. Sau đó node B mất mạng. Thông tin này hoàn toàn là **bài toán trên giấy**, không phải khuyến nghị cố tình làm mất node.

| Thời điểm | Desired replicas | Current có thể quan sát | Diễn giải |
| --- | --- | --- | --- |
| T0 bình thường | 3 | `3/3`; tasks A, B, C RUNNING | Đã hội tụ |
| T1 B mất kết nối | 3 | Có thể hiện `2/3` sau khi manager phát hiện | Task trên B không còn được xác nhận hoạt động |
| T2 manager điều phối | 3 | Task cũ của B ghi history; task mới ASSIGNED/PREPARING trên node đủ điều kiện | Reconciliation đang diễn ra |
| T3 node khác đủ capacity | 3 | `3/3` trở lại | Task mới RUNNING, ID khác task cũ |
| T3 nếu không node nào đủ capacity | 3 | `2/3` kéo dài; task Pending | Desired được giữ nhưng scheduler chưa thể đáp ứng |

### 17.1. Ba cách nhìn, ba câu hỏi khác nhau

```bash
docker service ls
docker service ps --no-trunc api
docker node ls
```

- `service ls`: **thiếu bao nhiêu replicas?**
- `service ps`: **slot nào, task nào, node nào, Current State/ERROR gì?**
- `node ls`: **node nào Ready, Down, Drain, manager nào reachable?**

Nếu node B quay lại sau khi task thay thế đã chạy ở A hoặc C, không thể mặc định scheduler sẽ chuyển task trở lại B. Nếu task dùng dữ liệu local volume ở B, phục hồi service count **không có nghĩa** dữ liệu trên A/C đã giống dữ liệu cũ.

### 17.2. Những hành động không nên làm theo phản xạ

Không lập tức:

- Chạy `docker service rm api` để tạo lại khi chưa xem task failures.
- Tăng replicas từ 3 lên 10 khi constraints/reservations đang thiếu.
- Chạy `docker service update --force api` nhiều lần trên ứng dụng đang xử lý giao dịch.
- Drain manager khác khi quorum đã mong manh.
- Dùng `docker system prune -a --volumes` trên nodes để “dọn chỗ”, gây mất cache/dữ liệu không liên quan.

Thay vào đó, ưu tiên **quan sát → chẩn đoán node/capacity/network/storage → thiết kế thay đổi có kiểm soát → xác minh desired và app state**.

## 18. Checklist vận hành service dựa trên desired state

| Cần kiểm tra | Câu hỏi xác minh |
| --- | --- |
| Docker context & manager | Đúng cluster chưa? CLI có đang gọi manager được cấp quyền? |
| Mode | replicated, global, replicated-job hay global-job? |
| Service desired spec | Replicas/mode, image digest, command, mounts, networks có đúng mong muốn? |
| Actual/desired | REPLICAS bao nhiêu, ở trạng thái đó bao lâu? |
| Task lifecycle | Task IDs mới/cũ, Desired/Current, ERROR, task history có hợp logic? |
| Node status | Ready/Down, Active/Pause/Drain, manager quorum và worker connectivity? |
| Placement | Constraints/preferences và max replicas per node có phù hợp? |
| Resources | Reservations đủ để schedule? Limits có gây OOM/restart? |
| Image pull | Nodes có thể truy cập registry/image digest/platform không? |
| Config & secrets | Được mount đúng tasks, version/rotation có ảnh hưởng startup? |
| Data persistence | Local/distributed volume, bind source, backup/restore và state consistency? |
| Rolling update | Parallelism/delay/order/monitor/failure-action phù hợp SLA? |
| Restart policy | Condition/max attempts/delay và healthcheck không gây vòng lặp? |
| Application health | Endpoint, traffic, latency, error rate, active connections và dependencies? |
| Observability | Service logs, task history retention, metrics/audit đã đầy đủ? |
| Thay đổi IaC/stack | Cấu hình CLI tạm thời có được phản ánh vào manifest không? |
| Rollback | Image/config trước có sẵn; database schema có tương thích? |
| Quyền thao tác | Read-only trước, change approval trước khi scale/update/drain/remove? |

**Nguyên tắc tối hậu:** Đánh giá đồng thời **(1) service desired spec**, **(2) task/worker current state** và **(3) application-level outcome**. Chỉ một trong ba chưa đủ để kết luận dịch vụ khỏe hoặc tự phục hồi thành công.

## 19. Bài tập và câu hỏi tự đánh giá

### 19.1. Bài tập lab có kiểm soát

1. Trên VM lab riêng, ghi kết quả `docker context show`, `docker info`, chỉ init Swarm nếu daemon hoàn toàn mới và được phép.
2. Tạo `swarm-tasks-lab` ở mode replicated với `--replicas 2`. Dùng `docker service ls` và `docker service ps` để quan sát `2/2`.
3. Ghi lại **task IDs**, replica slots và node names; giải thích vì sao 2 tasks có thể cùng một node.
4. Scale `2 → 3` rồi `3 → 1`. Mô tả sự thay đổi desired state và dòng task history.
5. Scale `1 → 0`. Xác minh service specification còn tồn tại dù không có task RUNNING mong muốn.
6. Scale `0 → 2`. So task IDs với trước khi scale 0 để chứng minh chúng là tasks mới.
7. Dùng `docker service update --force` **chỉ trên service lab** và so sánh task IDs, DESIRED/CURRENT và update status.
8. Từ task history, tìm một dòng `Desired=Shutdown`; phân biệt nó với một task `Current=Failed` đang chờ thay thế.
9. Trên giấy, thiết kế service global cho logging agent trên mọi node và giải thích vì sao không đặt `replicas: 3` cho global mode.
10. Trên giấy, so sánh replicated-job với service replicated khi process thoát exit code 0.
11. Giả lập bảng nodes RAM khả dụng (2 GiB, 1 GiB, 0.5 GiB) với task reservation 1 GiB. Dự đoán số tasks có thể schedule khi desired 4 và placement chưa giới hạn. Trình bày giả định về tài nguyên đã reserve.
12. Đọc ví dụ stack YAML mục 14 và mô tả điều gì có thể xảy ra khi dùng CLI scale thành 5 nhưng file IaC vẫn đặt replicas 3.
13. Phân tích node B mất trong mục 17, thiết kế checklist xác minh service/health/storage trước và sau khi B quay lại.
14. Chỉ trên VM lab mới được phép, dọn service bằng đúng tên; không chạy `swarm leave --force` trừ khi bạn sở hữu Swarm một node dùng một lần và đã xác minh scope.

### 19.2. Câu hỏi suy luận

1. Trong Docker Swarm, sự khác biệt căn bản giữa service, task và container là gì?
2. Vì sao task ID thay đổi nhưng tên slot `web.2` có thể không đổi sau crash hoặc update?
3. Vì sao một task `FAILED` không thể trở lại `RUNNING` với cùng task ID?
4. `REPLICAS=2/3` thể hiện những số nào, và không thể kết luận điều gì về application health?
5. Một task có `Desired=Running`, `Current=Preparing` có phải chắc chắn bị lỗi không?
6. Vì sao `Desired=Shutdown`, `Current=Failed` có thể là dòng lịch sử hoàn toàn bình thường?
7. `docker service ps --filter desired-state=running` có chắc chỉ trả task `Current=Running` không?
8. Tại sao scale 0 **không** xóa service specification?
9. Tại sao global mode không scale bằng `docker service scale SERVICE=3`?
10. Tại sao `replicated-job` có `COMPLETE` lại là thành công, khác long-running web service?
11. Scheduler xét những yếu tố nào trước khi assign task cho node?
12. Drain node có ảnh hưởng gì tới standalone `docker run` containers trên chính node đó?
13. Vì sao node quay về Active không làm mọi task tự động được chuyển về node đó?
14. Khi node thiếu RAM reservation, tăng desired replicas có giúp service hội tụ không?
15. `docker service update --force` có giữ task ID cũ không?
16. Vì sao `3/3` không đủ kết luận rollout image đã hoàn tất và khách hàng không bị lỗi?
17. Vì sao 3 replicas không đồng nghĩa ứng dụng chịu được mất 2 nodes?
18. Local named volume có được Swarm đồng bộ sang node khác khi task reschedule không?
19. `docker compose up` có trực tiếp tạo Swarm services và task history không?
20. Khi manager quorum bị mất, có thể giả định cluster tiếp tục thực hiện mọi thay đổi desired state không?

## 20. Tổng kết và tài liệu tham khảo

### 20.1. Tóm tắt các phân biệt cốt lõi

| Khái niệm | Cách nhớ và kiểm tra |
| --- | --- |
| **Service** | Định nghĩa desired state do manager lưu; kiểm tra bằng `docker service inspect` |
| **Replica count** | Số task chạy lâu dài được mong muốn; `service ls` hiển thị `running/desired` |
| **Task** | Một lần thực thi đơn lẻ, ID bất biến, lifecycle một chiều; xem `service ps` |
| **Replica slot** | Vị trí logic có thể được task mới dùng lại sau failure/update |
| **Container** | Tiến trình/runtime cụ thể của một task, không tự mang dữ liệu sang task mới |
| **Desired vs current** | Mục tiêu manager muốn vs trạng thái worker báo; có thể khác nhau trong lúc hội tụ |
| **Replicated vs global** | Tổng N tasks vs 1 task trên mỗi node đủ điều kiện |
| **Jobs vs services** | Jobs mong hoàn tất; long-running services mong duy trì RUNNING |
| **Reconciliation** | Tạo task mới hoặc shutdown tasks thừa để đáp ứng desired spec |
| **Placement/capacity** | Có thể giữ task Pending dù desired replicas hợp lệ |
| **Rolling update** | Task cũ → shutdown, task mới → running theo update policy; cần health/rollback |
| **Tính sẵn sàng** | Số replicas không thay thế network, storage replication, manager quorum hay app SLO |

**Kết luận:** Trong Swarm, **đừng vận hành từng container như đơn vị lâu dài**. Hãy khai báo **service desired state**, hiểu **task là một lần chạy sẽ được thay bằng task mới khi cần**, đọc chính xác **RUNNING/desired cùng lịch sử task**, rồi đánh giá liệu cluster và ứng dụng thực tế đã hội tụ hay chưa. Mục tiêu không chỉ là thấy `3/3`, mà là một dịch vụ có capacity, health, dữ liệu và khả năng phục hồi phù hợp yêu cầu.

### 20.2. Tài liệu Docker chính thức

- [Docker Docs — Swarm mode key concepts](https://docs.docker.com/engine/swarm/key-concepts/): manager/worker, service/task, desired state và orchestration.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): service spec, task/slot, replicated vs global, pending services.
- [Docker Docs — Swarm task states](https://docs.docker.com/engine/swarm/how-swarm-mode-works/swarm-task-states/): vòng đời task, state transitions và `service ps`.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): scale, scheduling, placement, updates/rollback, resources và networking.
- [Docker Docs — Swarm mode overview](https://docs.docker.com/engine/swarm/): orchestration, network/service discovery và node failure.
- [Docker CLI — docker service ls](https://docs.docker.com/reference/cli/docker/service/ls/): REPLICAS running/desired và mode.
- [Docker CLI — docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): desired/current, task history, filters và `--no-trunc`.
- [Docker CLI — docker service scale](https://docs.docker.com/reference/cli/docker/service/scale/): scale replicated service, scale 0 và giới hạn với global.
- [Docker CLI — docker service create](https://docs.docker.com/reference/cli/docker/service/create/): `--replicas`, modes, restart policy và job options.
- [Docker CLI — docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/): xem ServiceSpec và resource/placement/update config.
- [Docker CLI — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): update/force, rollout parallelism, order và rollback options.
- [Docker CLI — docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): quay về phiên bản service spec trước.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): managers, workers, quorum và availability.
- [Docker Docs — Drain a swarm node](https://docs.docker.com/engine/swarm/swarm-tutorial/drain-node/): effect lên service tasks và standalone containers.
- [Docker Compose — Deploy specification](https://docs.docker.com/reference/compose-file/deploy/): `mode`, `replicas`, job modes, `placement` và update config.
- [Docker CLI — docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/): triển khai stack thành Swarm services với Compose file tương thích.
