# Đặt ràng buộc vị trí chạy và bảo trì node

Một cụm Docker Swarm có ba máy: một manager và hai worker. Nhóm triển khai API với ba replica và cho rằng scheduler sẽ tự đặt mỗi replica trên một máy. Sau một lần bảo trì, cả hai replica API còn hoạt động lại nằm trên cùng một worker; máy còn lại rảnh. Một nhóm khác gắn nhãn `disk=ssd` cho node chứa dữ liệu, thêm constraint cho database, rồi bật `drain` để thay ổ. Service được tạo lại trên node khác nhưng file dữ liệu không theo sang, vì volume đang dùng driver `local`. Trong trường hợp thứ ba, người vận hành tắt manager để bảo trì mà không kiểm tra quorum, khiến cluster mất khả năng điều phối.

Cả ba sự cố đều bắt nguồn từ việc nhầm lẫn giữa **vị trí mong muốn của task**, **điều kiện một node có thể nhận task**, **lifecycle của node khi bảo trì** và **vị trí dữ liệu thực tế**. Docker Swarm có scheduler, placement constraints, placement preferences và các trạng thái availability để giải quyết một phần bài toán đó. Nhưng công cụ điều phối **không tự di chuyển mọi loại dữ liệu**, không bảo đảm luôn có capacity thay thế và không tự giải quyết yêu cầu quorum, backup hoặc traffic draining của cả hệ thống.

Bài thuộc chương **Docker Swarm** của module Docker. Mục tiêu là hiểu và vận hành vị trí chạy của Swarm services một cách có bằng chứng: đặt hard constraints và soft preferences đúng ý đồ, chủ động kiểm soát tài nguyên/dữ liệu/điểm lỗi, rồi bảo trì node bằng quy trình có kiểm soát, kiểm chứng task relocation và khôi phục hoạt động mà không làm gián đoạn ngoài dự kiến.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **manager**, **worker**, **node**, **service**, **task**, **replica**, **slot** và **container** trong Swarm.
2. Đọc trạng thái node bằng `docker node ls`, `docker node inspect`, `docker node ps` và nhận ra sự khác nhau giữa **Status**, **Availability** và **Manager Status**.
3. Gắn node labels, phân biệt `node.labels` với `engine.labels`, dùng hard **placement constraints** theo role/labels/platform.
4. Dùng soft **placement preferences** kiểu `spread` và hiểu vì sao chúng không tương đương anti-affinity hoặc cam kết mỗi zone một replica.
5. Kết hợp replica count, resource reservations và `max_replicas_per_node` để bảo vệ capacity/failure domains.
6. Phân biệt tác động của `active`, `pause`, `drain`; giải thích sự khác nhau giữa **drain Swarm tasks** và **tắt máy/quản trị traffic từ load balancer**.
7. Bảo trì worker/manager an toàn khi xét tới **Raft quorum**, ingress, host-published ports và dữ liệu trên local volumes.
8. Chẩn đoán tasks `Pending`, `Rejected`, `Failed` hoặc bị tạo lại nhiều lần sau khi đổi labels/constraints hoặc drain node.
9. Thực hành trên **Swarm sandbox**: gắn nhãn hai worker, tạo một replicated service không publish port, drain node đang chạy task và xác minh task chuyển sang node còn đủ điều kiện.
10. Xây runbook và checklist có thể áp dụng vào bảo trì production mà vẫn giữ đường rollback, trạng thái dữ liệu và giám sát.

## 1. Swarm giải quyết vấn đề nào mà Compose một máy không làm?

Docker Engine có thể chạy containers trên một daemon. Docker Compose chủ yếu mô tả và quản lý tập services trên **một Engine endpoint**; nhiều replica trong Compose trên cùng host không tự tạo tính sẵn sàng cao trước sự cố host.

Docker Swarm mode bổ sung một cluster gồm nhiều Docker Engines, có **manager nodes** giữ cluster state và thực hiện orchestration, còn **worker nodes** nhận và chạy tasks được phân công.

```mermaid
flowchart TB
    U["Operator / CI"] --> M["Swarm managers: API + Raft state + scheduler"]
    M --> N1["Worker A: tasks"]
    M --> N2["Worker B: tasks"]
    M --> N3["Worker C: tasks"]
    S["Service spec: replicas + placement + resources"] --> M
    V["Volumes / external DB / secrets"] -. "Cần contract dữ liệu riêng" .-> N1
    V -. "Cần contract dữ liệu riêng" .-> N2
    V -. "Cần contract dữ liệu riêng" .-> N3
```

Một **Swarm service** là ý định: chạy bao nhiêu task, image nào, constraints gì, networks/secrets/volumes ra sao. **Task** là đơn vị được scheduler tạo và phân công; mỗi task thường tương ứng một container ở một node. Task đã kết thúc được thay bằng **task mới**, không phải di chuyển nguyên container process tới host khác.

### Từ service đến task thực tế

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Node | Một Docker Engine gia nhập Swarm | `worker-a` |
| Manager | Node giữ control plane/cluster state, có quyền quản trị Swarm | Manager leader hoặc reachable |
| Worker | Node nhận tasks nhưng không làm manager quorum | `worker-b` |
| Service | Khai báo workload mong muốn | `catalog-api`, replicas 3 |
| Task | Một lần phân công thực thi một slot của service | Task chạy trên worker A |
| Replica/slot | Một vị trí logic cần được duy trì trong replicated service | `catalog-api.1` |
| Global service | Mong muốn một task trên **mỗi node đủ điều kiện** | Node monitoring agent |
| Constraint | Điều kiện **bắt buộc** để node được chọn | `node.labels.pool==app` |
| Preference | Mong muốn phân bố **cố gắng tối ưu** | `spread=node.labels.zone` |
| Node availability | Node có nhận/giữ Swarm tasks không | `active`, `pause`, `drain` |

**Quan trọng:** Swarm bảo trì **desired state**, chứ không bảo đảm ứng dụng thật sự healthy ở tầng nghiệp vụ hoặc storage đã đồng bộ. Cần observability, tests, backup và chính sách triển khai phù hợp.

## 2. Manager, worker và manager quorum: vị trí task không đồng nghĩa vai trò control plane

Manager nodes giữ cluster state và tham gia cơ chế đồng thuận Raft. Một manager cũng **có thể chạy service tasks** khi availability là `active` và service constraints cho phép. Worker không tham gia manager quorum.

### Trạng thái manager cần hiểu

Một cluster có số manager lẻ thường phù hợp để duy trì majority:

| Số manager | Quorum tối thiểu | Số manager có thể mất kết nối mà vẫn còn quorum |
| --- | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Ví dụ cụm có ba manager: nếu hai manager offline, không còn quorum để cập nhật cluster state/scheduling như bình thường. Containers đang chạy **có thể vẫn tiếp tục hoạt động** trong điều kiện nhất định, nhưng không được xem đó là cluster khỏe.

### Vì sao drain manager không đồng nghĩa demote?

`docker node update --availability drain MANAGER` chỉ thay đổi **khả năng nhận/chạy Swarm service tasks** trên node đó. Nó **không tự biến manager thành worker**, cũng không tự loại manager khỏi Raft quorum. Trái lại, `docker node demote` thay đổi vai trò quản lý và có hệ quả quorum hoàn toàn khác.

Khi bảo trì:

- Drain service tasks trên manager nếu node có chạy workloads và bạn có đủ capacity ở nơi khác.
- **Không** cho rằng drain là bằng chứng manager có thể bị reboot mà quorum vẫn an toàn.
- Xem số manager reachable, leader/quorum và topology failure domain trước khi dừng một manager.
- Không demote, remove hoặc `--force-new-cluster` chỉ để sửa một task `Pending`.

## 3. Phải biết đang kết nối với manager nào

Các lệnh thay đổi Swarm cluster như `docker node update`, `docker service create/update` và `docker stack deploy` cần một **manager endpoint** có quyền thực hiện thao tác. Đứng trên CLI laptop không có nghĩa Docker daemon đang điều khiển nằm trên máy đó.

Kiểm tra:

```bash
docker context show
docker version
docker info --format 'node={{.Name}} swarm={{.Swarm.LocalNodeState}} control={{.Swarm.ControlAvailable}}'
docker node ls
```

- `Swarm.LocalNodeState=active` chỉ ra daemon đang tham gia Swarm.
- `Swarm.ControlAvailable=true` cho biết daemon local có khả năng control plane trong trường hợp thông thường; cluster còn cần quorum/kết nối ổn định.
- `docker node ls` thường yêu cầu manager, không chạy được từ worker endpoint.
- Context/`DOCKER_HOST` có thể khiến các lệnh trỏ tới cluster khác. Xác định cluster và change window trước mọi update.

**Không chạy `docker swarm init` trên host có Swarm thực hoặc production để “bắt đầu lab”.** `swarm init` tạo/chuyển trạng thái cluster và là thay đổi hạ tầng có tác động.

## 4. Đọc danh sách node: Status, Availability, Manager Status

```bash
docker node ls
```

Ví dụ **minh họa**, không phải output của cluster hiện tại:

```text
ID      HOSTNAME   STATUS  AVAILABILITY  MANAGER STATUS  ENGINE VERSION
...     mgr-a      Ready   Active        Leader          ...
...     worker-a   Ready   Active                        ...
...     worker-b   Ready   Active                        ...
...     worker-c   Ready   Drain                         ...
```

### Không trộn ba cột

| Cột | Phản ánh | Ví dụ | Điều **không** suy ra được |
| --- | --- | --- | --- |
| **STATUS** | Node còn kết nối/được cluster thấy ở trạng thái nào | `Ready`, `Down` | `Ready` không có nghĩa có CPU/disk/network capacity cho task |
| **AVAILABILITY** | Chính sách nhận/giữ Swarm tasks | `Active`, `Pause`, `Drain` | `Drain` không có nghĩa host tắt hay đã ra khỏi load balancer |
| **MANAGER STATUS** | Vai trò/trạng thái liên quan manager control plane | `Leader`, `Reachable`, đôi khi tình trạng mất kết nối | Không tự phản ánh health của ứng dụng |
| **ENGINE VERSION** | Engine version trên node theo cluster metadata | Một version nhất định | Không tự chứng minh mọi CVE đã vá |

Muốn hiểu một node cụ thể:

```bash
docker node inspect worker-a --pretty

docker node inspect worker-a \
  --format 'host={{.Description.Hostname}} role={{.Spec.Role}} availability={{.Spec.Availability}} state={{.Status.State}}'

docker node inspect worker-a \
  --format 'labels={{json .Spec.Labels}}'
```

Không đồng nhất **hostname** với một định danh bất biến vĩnh viễn: node có thể rời/vào lại Swarm, hostname có thể tái sử dụng. Trong vận hành nghiêm túc, lưu **node ID**, host asset ID, cluster identity và change timestamp.

## 5. Node labels: metadata dành cho scheduler

Để Swarm placement có ý nghĩa, cần phân loại nodes theo những thuộc tính **đã được vận hành và kiểm chứng**: pool/workload type, zone, architecture, dữ liệu đặc biệt, compliance segment...

Ví dụ trong **Swarm sandbox đã được cấp quyền**:

```bash
# Lệnh thay đổi cluster: chỉ ví dụ, không chạy trên production tùy tiện.
docker node update --label-add pool=app worker-a
docker node update --label-add pool=app worker-b
docker node update --label-add zone=az-a worker-a
docker node update --label-add zone=az-b worker-b
```

Kiểm tra:

```bash
docker node inspect worker-a --format '{{json .Spec.Labels}}'
docker node inspect worker-b --format '{{json .Spec.Labels}}'
```

Label `zone=az-a` có ý nghĩa quản trị **chỉ khi** worker-a thật sự ở zone/failure domain tương ứng. Docker không tự xác minh rack, disk, compliance hoặc AZ chỉ vì bạn gắn label. Labels có thể bị sai lệch với hạ tầng thực khi VM di chuyển/đổi ổ.

### Quy tắc quản lý labels

- Đặt key/value nhất quán: `pool=app`, `zone=az-a`, `hardware=ssd`, `compliance=...` theo naming policy.
- Dùng manager-approved change process; node labels có thể làm tasks `Pending` hoặc đặt sai failure domain.
- Không lưu secrets, token hoặc thông tin người dùng trong labels.
- Không gắn `zone=az-b` để “lừa scheduler” khi node thực ở az-a.
- Khi thay phần cứng hoặc topology, có quy trình cập nhật labels và kiểm thử placement.
- Không viết đè một label đã thuộc cluster thật chỉ để chạy lab.

### Gỡ labels cũng là thay đổi cluster

```bash
# Chỉ khi đã xác minh label này thuộc thao tác thử nghiệm:
docker node update --label-rm pool worker-a
```

Nếu service đang có constraint `node.labels.pool==app` và bạn xóa label trên node, khả năng đủ điều kiện đặt task thay đổi. Không tự động suy rằng mọi task cũ sẽ chuyển ngay theo cách bạn mong đợi; hãy xem scheduler state/service update behavior và xác minh `docker service ps` sau thay đổi.

## 6. `node.labels` khác `engine.labels` ở đâu?

Swarm placement có thể dựa trên **node labels** hoặc **engine labels**, nhưng chúng có nguồn và lifecycle khác nhau.

| Loại | Cấu hình ở đâu? | Ví dụ truy cập trong constraint | Ai thường quản lý? |
| --- | --- | --- | --- |
| Node label | Metadata node trong Swarm, quản lý từ manager | `node.labels.pool==app` | Cluster operator |
| Engine label | Label của Docker Engine/daemon trên host, từ cấu hình daemon | `engine.labels.disk==ssd` | Host/daemon operator |
| Node role | Thuộc tính role trong cluster | `node.role==worker` | Swarm cluster |
| Node hostname | Hostname được scheduler thấy | `node.hostname==worker-a` | Host/VM provisioning |
| Node platform | OS và architecture của node | `node.platform.os==linux`, `node.platform.arch==amd64` | Host/Engine/runtime |

**Không hoán đổi** `node.labels.pool` và `engine.labels.pool` trong service spec. Nếu bạn dùng node label nhưng kiểm tra `docker info` engine labels để chứng minh nó tồn tại, kết luận có thể sai.

Engine label có thể yêu cầu thay đổi daemon configuration/maintenance để áp dụng theo cơ chế của phiên bản và cách cài. Đừng thay `daemon.json`/restart Engine để làm một lab placement; dùng **node labels** có phạm vi Swarm rõ ràng.

## 7. Placement constraints: điều kiện bắt buộc

Constraint trả lời: **node nào được phép nhận task?** Nếu không có node nào đáp ứng đồng thời mọi constraint, Swarm không tự bỏ qua một điều kiện để chạy tạm.

Ví dụ:

```bash
docker service create \
  --name catalog-api \
  --replicas 3 \
  --constraint 'node.role==worker' \
  --constraint 'node.labels.pool==app' \
  --constraint 'node.platform.os==linux' \
  registry.example.org/team/catalog-api:1.0
```

Đây là **minh họa cú pháp**, không phải lệnh chạy lab: registry/image phải được xác minh, có đủ tài nguyên và change plan trước khi triển khai.

Ở ví dụ trên, một node phải đồng thời là worker, có label `pool=app` và Linux. Một node manager gắn `pool=app` vẫn không đủ điều kiện do `node.role==worker`.

### Constraint cứng khác preference mềm

- **Constraint:** không đáp ứng → **không được đặt** task ở node đó.
- **Preference:** scheduler **cố gắng** phân bố theo mục tiêu, nhưng không phải giới hạn an toàn cứng.
- **Node availability:** ngay cả node đáp ứng constraint cũng không nhận task mới khi `pause` hoặc `drain`.
- **Resources:** node có thể đủ labels nhưng không đủ reservations/capacity, dẫn tới task `Pending`.

Dùng constraint để thực thi những yêu cầu không thể bỏ qua: data residency, kiến trúc CPU, node pool có chứng nhận, phần cứng/driver bắt buộc. Dùng preference cho mong muốn cân bằng không phải điều kiện compliance.

### Dùng đúng toán tử và key

Ví dụ:

```text
node.role==worker
node.hostname==worker-a
node.labels.pool==app
node.labels.zone!=az-b
node.platform.arch==amd64
engine.labels.disk==ssd
```

Hầu hết constraint phổ biến dùng so sánh bằng/không bằng theo cú pháp Swarm. **Không mặc định** parser này hỗ trợ các toán tử số học/range/regex; xem tài liệu version và kiểm tra deployment cụ thể. Đừng suy rằng bất đẳng thức `!=` tự bảo đảm một label tồn tại và đã được xác minh; nên ưu tiên điều kiện dương rõ ràng cho safety boundaries.

## 8. Kết quả tất yếu khi constraint quá chặt: tasks `Pending`

Một lỗi phổ biến:

```yaml
deploy:
  replicas: 3
  placement:
    constraints:
      - node.role == worker
      - node.labels.zone == az-c
      - node.labels.disk == nvme
```

Nếu trong cluster không có worker nào **đồng thời** ở `az-c` và được gắn `disk=nvme`, cả ba tasks không thể được đặt.

Quan sát từ manager:

```bash
docker service ps --no-trunc catalog-api
docker service inspect catalog-api --pretty
docker node ls
```

Task thường ở trạng thái `Pending` hoặc có thông báo kiểu “no suitable node”/“scheduling constraints not satisfied” tùy Engine/version. Cần đọc cột **CURRENT STATE** và **ERROR**/chi tiết khi `--no-trunc` được dùng.

### Trình tự khoanh vùng

1. Xác định service spec đang áp dụng, không chỉ file YAML vừa sửa.
2. Đọc constraints trong `docker service inspect`.
3. Đối chiếu `docker node ls`, labels thực tế, role, platform và availability.
4. Kiểm tra resource reservations, available capacity và `max_replicas_per_node`.
5. Kiểm tra node `Ready`/reachable.
6. Nếu data/mount bind có yêu cầu, xác nhận node đủ điều kiện có storage thật.
7. **Sửa nguyên nhân bằng change có phê duyệt**, không tùy tiện xóa constraint bảo mật.

**Không xóa constraint compliance để “cho chạy được ngay”.** Task `Pending` đôi khi là hành vi **đúng** của scheduler nhằm tránh chạy ở node không phù hợp.

## 9. Placement preferences: `spread` là mục tiêu phân bố mềm

Ví dụ mong muốn phân bố API qua các zone:

```bash
docker service create \
  --name catalog-api \
  --replicas 4 \
  --constraint 'node.labels.pool==app' \
  --placement-pref 'spread=node.labels.zone' \
  registry.example.org/team/catalog-api:1.0
```

Scheduler cố gắng phân bố tasks đều theo các giá trị label `zone`, **trong tập nodes đã đủ điều kiện**. Preference không biến một node sai constraint thành node hợp lệ.

### Hạn chế quan trọng của spread

- Nó **không cam kết** mỗi zone có một replica nếu không đủ nodes/resources.
- Nếu các nodes thiếu label zone, phân bố có thể không khớp topology mong muốn.
- Một zone có nhiều nodes/khả năng khác zone; không nên hiểu số replicas sẽ luôn giống nhau.
- Các tasks đã chạy không nhất thiết được rebalance ngay khi bạn thêm node mới hoặc đổi labels.
- `spread` không là một hệ thống **anti-affinity tuyệt đối** giữa hai services.
- Với yêu cầu fault tolerance nghiêm ngặt, cần kết hợp **failure-domain capacity**, constraints, limits per node, nhiều zones, app replication và khả năng routing.

### Khi nào dùng preference?

Dùng `spread=node.labels.zone` cho các services stateless cần **giảm tập trung rủi ro** trên một zone khi scheduler có nhiều lựa chọn. Không dùng preference thay cho quy định “không bao giờ chạy dữ liệu ở zone X” — trường hợp ấy cần hard constraints và chính sách hạ tầng.

## 10. `max_replicas_per_node` và yêu cầu không dồn nhiều task trên một node

Một service có nhiều replicas không đảm bảo chúng sẽ được đặt trên nhiều host. Swarm có thể đưa hơn một task của cùng service lên một node nếu constraints, resources và availability cho phép.

Trong Compose file dành cho Swarm:

```yaml
services:
  api:
    image: registry.example.org/team/api:1.0
    deploy:
      mode: replicated
      replicas: 3
      placement:
        constraints:
          - node.role == worker
          - node.labels.pool == app
        preferences:
          - spread: node.labels.zone
        max_replicas_per_node: 1
```

`max_replicas_per_node: 1` giới hạn số task của **service này** trên mỗi node theo khả năng Swarm hỗ trợ; nó giúp ngăn scheduler đặt hai replicas của service trên cùng một node.

**Đánh đổi:** nếu cluster chỉ có hai nodes đủ điều kiện và service yêu cầu ba replicas với tối đa một replica mỗi node, replica thứ ba sẽ không được đặt. Đây là lựa chọn **ưu tiên bất biến placement thay vì đáp ứng số lượng replica bằng mọi giá**.

### Khi muốn có ba replicas thực tế

Cần tối thiểu ba nodes **đủ mọi constraint và có capacity**, lý tưởng thuộc những failure domains phù hợp. Nếu một node drain, cần thêm node dự phòng (ví dụ ít nhất bốn nodes đủ điều kiện cho ba replicas với max per node = 1) để không mất capacity của replica.

Số node thực cần có thể nhiều hơn vì các services khác, resources reservations, node health và sự phân bố theo zone. `max_replicas_per_node` không bảo đảm mỗi replica ở một AZ nếu có hai nodes khác nhau nhưng cùng zone.

## 11. Resource reservations: scheduler dựa vào ngân sách khai báo

Swarm không chỉ nhìn labels và role. Nó còn xét **resource reservations** khi quyết định placement.

```yaml
services:
  api:
    image: registry.example.org/team/api:1.0
    deploy:
      replicas: 3
      resources:
        reservations:
          cpus: "0.25"
          memory: 128M
        limits:
          cpus: "1.00"
          memory: 512M
      placement:
        constraints:
          - node.labels.pool == app
```

- **Reservation**: lượng CPU/memory Swarm dùng để xét khả năng đặt task theo scheduler resource accounting.
- **Limit**: mức sử dụng runtime cgroup được giới hạn cho container theo backend hỗ trợ.
- Reservation **không tự bảo đảm** latency p99 tốt hoặc có đủ disk IOPS/network bandwidth.
- Limit không phải là “tài nguyên đảm bảo”; container có thể chịu CPU throttling/OOM khi vượt giới hạn.
- Swarm có thể thấy node đủ CPU/memory đã khai báo nhưng thực tế disk/database trên node không phù hợp.

Khi một task không được đặt, đọc `docker service ps --no-trunc` và resource/placement settings trước khi tăng replica hoặc xóa labels.

## 12. Replicated service và global service phản ứng khác nhau khi drain

| Thuộc tính | Replicated service | Global service |
| --- | --- | --- |
| Desired count | `replicas: N` | Một task trên mỗi node đủ điều kiện |
| Ví dụ | API, worker pool, stateless web | Node metrics/log collection agent |
| Khi drain node đang chạy task | Swarm tạo task thay thế ở node **khác đủ điều kiện** nếu có capacity | Task trên node drain bị dừng; **không thêm “task bù” vào node khác** vì global vốn một task/node |
| Khi node `active` lại | Scheduler có thể dùng node cho task mới | Global service có thể tạo lại một task cho node đủ điều kiện |
| Hard constraints | Áp dụng | Áp dụng |
| Placement preferences | Có ý nghĩa cho phân bố replicas | Mục tiêu global khác; không biến thành nhiều tasks/node |
| Data caveat | Stateful replica cần storage strategy | Agent mất local metrics/log collection trong thời gian drain nếu không có hệ thống thu thập khác |

Với node monitoring agent chạy dạng global service, `drain` làm agent trên node đó dừng trong quá trình bảo trì. Điều này có thể tạo **khoảng trống observability**; phải dùng host-level monitoring hoặc giải pháp bên ngoài để không mất khả năng xem tình trạng node khi đang cập nhật nó.

## 13. Swarm chỉ chọn vị trí task, không tự di chuyển stateful data

Giả sử một database service có:

```yaml
services:
  db:
    image: postgres:17
    volumes:
      - db_data:/var/lib/postgresql/data
    deploy:
      placement:
        constraints:
          - node.labels.storage == database
volumes:
  db_data:
```

Đây là **minh họa cấu hình chưa đủ để vận hành production**: database chưa có secrets, initialization, backup, replication, migration hay data HA plan. Và quan trọng nhất, tên `db_data` **không có nghĩa dữ liệu tự đồng bộ giữa các nodes**.

### Sự thật về local volumes trong Swarm

- Nếu volume dùng driver `local`, volume thường thuộc **node/daemon** nơi container chạy.
- Một task khác được scheduler tạo trên worker B có thể được mount tới **volume cùng tên nhưng dữ liệu khác/rỗng** trên worker B.
- Cùng tên volume trên hai hosts không phải một distributed filesystem.
- Bind mount cũng gắn path trên **host nhận task**; path ấy có thể không tồn tại hoặc chứa dữ liệu khác.
- Một số volume plugins/backends hỗ trợ lưu trữ chia sẻ; cách đảm bảo consistency/locking/replication vẫn thuộc backend và ứng dụng.
- Stateful databases cần chiến lược leader election/replication, backup, data placement, restore và hành vi khi partition, không chỉ constraint.

**Không drain database node rồi mặc định Swarm sẽ “mang database” sang node khác.** Phải xác minh architecture storage trước; nếu không có data HA, bảo trì có thể cần maintenance downtime theo runbook.

### Cảnh báo mount khi task được chuyển

Một service stateless vẫn có thể không start trên node mới nếu:

- Bind mount source path không có.
- Permission UID/GID khác.
- Secret/config hoặc plugin dependency chưa sẵn.
- Node architecture không tương thích image manifest.
- Host published port đã bị chiếm.
- Driver network/volume chưa được cấu hình.
- Resource reservation hoặc device access không đủ.

Vì vậy **Ready node ≠ ready workload**. Bằng chứng cần được thu ở cả scheduler và app health.

## 14. Availability: `active`, `pause` và `drain` có nghĩa chính xác gì?

Swarm manager duy trì **độ sẵn sàng nhận task** của một node qua `Spec.Availability`. Đây là metadata điều phối, **không trực tiếp tắt Docker daemon**, không đăng xuất node khỏi cluster và không tự thao tác load balancer bên ngoài.

| Availability | Có nhận task **mới**? | Tasks đang chạy trên node | Khi dùng |
| --- | --- | --- | --- |
| **Active** | Có, nếu constraints/resources cho phép | Tiếp tục bình thường | Node sẵn sàng phục vụ |
| **Pause** | Không phân công tasks mới cho node | **Các tasks đang chạy được giữ lại**, trừ nguyên nhân khác | Tạm ngăn workloads mới mà chưa chủ động di dời workloads hiện tại |
| **Drain** | Không | **Các Swarm service tasks được dừng và replicated tasks được tạo lại ở nodes đủ điều kiện** | Chuẩn bị bảo trì node, dỡ workloads do Swarm quản lý |

Các hành vi này áp dụng cho **Swarm service tasks**. Một container standalone được tạo bằng `docker run` trên node, hoặc một local Compose project không được triển khai như Swarm service, **không được tự động chuyển đi** khi node bị drain.

### Ví dụ thay đổi availability

```bash
# Chỉ trong maintenance window đã được duyệt:
docker node update --availability pause worker-a

# Di dời tasks Swarm để chuẩn bị bảo trì:
docker node update --availability drain worker-a

# Cho phép node nhận tasks mới sau khi kiểm tra:
docker node update --availability active worker-a
```

**Không chạy các lệnh này trên cluster production chỉ để quan sát.** `drain` là một thay đổi có thể làm dừng ứng dụng; task mới có thể không thể start nếu resources/labels/volumes không phù hợp.

### Những điều `drain` không làm

- Không tắt nguồn host, reboot kernel hay cập nhật Docker Engine.
- Không remove/demote node khỏi Swarm.
- Không tự bảo đảm manager quorum.
- Không di chuyển local volumes hoặc dữ liệu nằm trong writable layer của container cũ.
- Không di dời standalone containers/local Compose deployments.
- Không bảo đảm mọi user connection đã được drain khỏi external LB.
- Không bảo đảm running task thay thế đã **healthy và nhận traffic đúng**.
- Không bảo đảm service đạt replica count nếu không đủ nodes/capacity.

## 15. Đọc sau `drain`: old task và replacement task

Với service replicated `web` đang có một task trên worker-a, sau khi drain worker-a:

```text
Trước drain:
  web.1  task-old  Running    worker-a

Sau drain:
  web.1  task-old  Shutdown   worker-a
  web.1  task-new  Running    worker-b
```

Đây là **ví dụ kỳ vọng khi worker-b đủ điều kiện và có capacity**. Swarm tạo task mới để đáp ứng desired state; **không** “live migrate” process, heap, local disk hoặc network TCP connections từ worker-a sang worker-b.

### Các trường hợp replacement không hoàn tất

```text
web.1  task-old  Shutdown  worker-a
web.1  task-new  Pending   <chưa được gán node>
```

Có thể do:

- Worker-b `Pause`/`Drain` hoặc `Down`.
- Constraint chỉ cho phép worker-a chạy service.
- Worker-b thiếu CPU/memory reservations.
- Service đặt `max_replicas_per_node: 1` và mọi node còn lại đã có một replica.
- Không có image hỗ trợ architecture của worker-b.
- Runtime tạo container thất bại vì mount/network/plugin.
- Application cần data cũ, nhưng volume trên worker-b không có dữ liệu.

Phân biệt **scheduler chưa chọn node** với **scheduler đã chọn nhưng task bị Rejected/Failed khi runtime start**. Cả hai có thể hiện ra là service không đạt desired count, nhưng hướng giải quyết khác.

### Lệnh quan sát

```bash
docker service ls
docker service ps --no-trunc web
docker service inspect web --pretty
docker node ls
docker node ps worker-a
docker node ps worker-b
```

Các lệnh `docker node ps` và quản lý Swarm phải chạy từ manager. Lưu timestamp/container IDs trong log incident, vì một task cũ có thể sớm bị dọn khỏi lịch sử.

## 16. `active` trở lại không có nghĩa các task tự được rebalance về node cũ

Sau bảo trì, bạn đổi node từ `Drain` về `Active`. Điều đó **chỉ mở khả năng nhận các task được scheduler phân công tiếp theo**. Nó không cam kết service sẽ lập tức dời các tasks đang chạy ổn định ở node khác về node vừa mở lại.

Ví dụ service có hai replica đang trên worker-b và worker-c. Worker-a được active trở lại, nhưng Swarm có thể giữ nguyên hai tasks để tránh churn không cần thiết.

### Nếu thực sự muốn tái phân bố

- Trước tiên kiểm tra service còn đạt SLO, capacity và mục tiêu failure domain.
- Xem `placement preferences`, constraints và `max_replicas_per_node` có thể thực thi ý đồ không.
- Nếu cần rollout/reconciliation có chủ đích, dùng một **service update** đã được phê duyệt và giới hạn parallelism/health observation.
- Không mặc định `docker service update --force SERVICE` là “rebalance miễn phí”: nó **buộc update/recreate tasks** theo chính sách cập nhật và có thể gây downtime hoặc mất transient state.
- Không thay đổi labels/availability liên tục chỉ để ép scheduler “đều hơn”, vì có thể tạo task churn và gây load lên image registry.

**Mục tiêu vận hành là đáp ứng desired state và SLO**, không phải mọi lần bảo trì đều phải trả tasks về đúng node cũ.

## 17. Phân biệt drain Swarm tasks với drain traffic của ingress

Swarm có **routing mesh** cho một số cách publish service ports. Khi publish bằng ingress mode, node có thể tiếp nhận request trên một published port và chuyển tới task ở **node khác**, kể cả khi nó không có task ứng dụng cục bộ.

Vì vậy việc drain tasks trên worker-a **không đồng nghĩa** worker-a không còn là một endpoint nhận traffic từ bên ngoài. Nếu host vẫn bật, network/ingress đang hoạt động và external LB còn gửi request tới IP worker-a, traffic có thể vẫn đi vào routing mesh theo cấu hình.

### Hai mô hình publish phổ biến

| Mode | Hành vi khái quát | Tác động khi bảo trì |
| --- | --- | --- |
| `mode=ingress` (routing mesh) | Published port có thể nhận ở nhiều Swarm nodes rồi route tới task | Cần xem **external LB traffic drain** và trạng thái node/network, không chỉ task placement |
| `mode=host` | Published port được bind trực tiếp trên node có task | Khi task rời node, listener/service trên node ấy thay đổi; cần điều chỉnh LB/service discovery |

**Không trộn “drain ứng dụng khỏi node” với “không ai còn kết nối tới host đó”.** Cần xác nhận các thành phần upstream: load balancer, proxy, DNS, WAF, kết nối dài, keep-alive, WebSocket và retry behavior.

### Trước khi reboot host

1. Xem external LB còn dùng node làm ingress endpoint không.
2. Nếu có, rút node theo cơ chế health/drain của LB được quản lý.
3. Đợi hoặc xử lý connections đang hoạt động theo thời gian grace.
4. Drain Swarm service tasks và kiểm tra replicas ở nodes khác đạt ready.
5. Sau đó mới bảo trì OS/Engine hoặc reboot host theo change plan.

Thứ tự cụ thể giữa drain LB và Swarm có thể thay đổi theo topology; nhưng **cả hai phạm vi phải được kiểm tra**. Với service chỉ có một task, quãng chuyển task có thể gây gián đoạn nếu không có capacity/redundancy.

## 18. Bảo trì worker: kế hoạch trước, trong và sau

Một kế hoạch bảo trì worker có thể gồm tám giai đoạn:

```mermaid
flowchart TD
    A["Inventory node, roles, service tasks, data/ports"] --> B["Đánh giá quorum, capacity và traffic"]
    B --> C["Backup, rollback, maintenance window"]
    C --> D["Rút traffic upstream khi cần"]
    D --> E["docker node update --availability drain NODE"]
    E --> F{"Tasks đã chuyển và app healthy?"}
    F -->|"Không"| G["Dừng thay đổi, xử lý capacity/placement/storage"]
    G --> F
    F -->|"Có"| H["OS/Engine maintenance / reboot theo plan"]
    H --> I["Node Ready + runtime/network/storage kiểm chứng"]
    I --> J["Set availability active + giám sát"]
    J --> K["Đưa LB trở lại, xác minh SLO và dữ liệu"]
```

### Trước khi drain

```bash
docker node ls
docker node inspect worker-a --pretty
docker node ps worker-a
docker service ls
```

Ghi:

- Node ID/hostname, role, availability, status, labels/platform/Engine version.
- Danh sách services/tasks chạy trên node, gồm cả **global services**.
- CPU/memory reservations và chỗ trống ở nodes dự phòng.
- Volumes/bind mounts, thiết bị GPU/storage plugin và dependencies cục bộ.
- Image registry access, secrets/configs, overlay network reachability.
- Published ports/ingress/LB routing.
- Các nhiệm vụ chạy ngoài Swarm: standalone Docker, cron/systemd, agent/backup jobs.
- Application RTO/RPO, readiness và backup/restore.

### Sau khi drain

Kiểm tra **desired vs actual**:

```bash
docker node ls
docker node ps worker-a
docker service ls
docker service ps --no-trunc catalog-api
```

Trong `docker service ls`, cột `REPLICAS` dạng `2/3` nghĩa là có hai tasks đang chạy so với ba mong muốn theo cách Engine báo cáo; nó **không** chứng minh hai tasks đã sẵn sàng xử lý nghiệp vụ.

Chỉ chuyển sang reboot/upgrade khi những service quan trọng đã có capacity/health phù hợp hoặc maintenance đã chấp nhận gián đoạn có kiểm soát.

### Sau khi node quay lại

1. Kiểm tra host OS/kernel/Engine/containerd/runc và service logs trên **chính node**.
2. Xác nhận Swarm node `Ready`, networking/storage/volume drivers ổn.
3. Đối chiếu labels sau bảo trì; VM mới có thể không còn hardware/zone như trước.
4. Chỉ khi đủ điều kiện mới đưa node về `Active`.
5. Ghi nhận rằng tasks có thể **không tự rebalance**; không ép update nếu không cần.
6. Phục hồi external LB/ingress theo health policy và quan sát error/latency.
7. Đóng change bằng bằng chứng task placement, data correctness và SLO.

## 19. Bảo trì manager: quorum phải được ưu tiên trước replica placement

Manager node có thể đồng thời chạy workloads và giữ Raft state. Đối với manager, có **hai cuộc kiểm tra độc lập**:

1. **Data plane:** các Swarm service tasks trên node có thể chuyển đi đâu?
2. **Control plane:** nếu manager tạm mất kết nối, cluster còn **quorum** không?

### Ví dụ với ba managers

```text
mgr-a (leader)     Ready
mgr-b (reachable)  Ready
mgr-c (reachable)  Ready
```

Nếu `mgr-c` cần reboot và cả ba đều khỏe, còn hai managers có thể duy trì quorum nếu mạng/host ổn định. Nhưng khi `mgr-b` vừa mất kết nối, reboot thêm `mgr-c` có thể làm mất quorum.

### Checklist riêng cho manager

- Đếm số managers đang healthy/reachable, leader và failure domains.
- Kiểm tra thay đổi đang diễn ra, network partition hoặc Raft warnings.
- Không bảo trì **nhiều managers cùng lúc** vượt dung sai quorum.
- Nếu manager chạy services, drain service tasks theo kế hoạch và đủ capacity.
- Giữ backup/restore/cluster recovery plan theo tài liệu Swarm và policy tổ chức.
- Không dùng `docker swarm init --force-new-cluster` như thao tác thường ngày; đây là bước recovery đặc biệt với hệ quả lớn.
- Không demote/remove manager một cách ngẫu hứng để “giải quyết placement”.
- Sau bảo trì, xác minh control plane và workloads độc lập.

**Mất quorum không nhất thiết dừng ngay mọi container đang chạy, nhưng ảnh hưởng khả năng orchestrate/update và xử lý failure.** Đây là rủi ro đặc biệt với maintenance nối tiếp khi chưa xác nhận trạng thái cụm.

## 20. Quản lý service constraints từ CLI

Nếu service đã tồn tại, Swarm cho phép sửa placement trong service spec. Đây là **thay đổi triển khai**, không phải lệnh chỉ đọc.

```bash
# Cú pháp minh họa; không chạy trên service production khi chưa phê duyệt:
docker service update \
  --constraint-add 'node.labels.pool==app' \
  catalog-api

docker service update \
  --constraint-rm 'node.labels.pool==app' \
  catalog-api
```

Để xem trạng thái thực:

```bash
docker service inspect catalog-api \
  --format '{{json .Spec.TaskTemplate.Placement}}'

docker service ps --no-trunc catalog-api
```

Khi thay service spec, scheduler có thể cần tạo lại tasks theo update policy. Đánh giá rollout impact, số replicas, service update configuration, resources/labels trước khi sửa.

### Đừng giải quyết `Pending` bằng cách xóa mọi constraint

Một service có constraint `node.labels.compliance==pci` nhưng không có node eligible sẽ không được đặt. Điều này có thể phản ánh **sai inventory** hoặc **thiếu hạ tầng đạt chuẩn**, không có nghĩa cần bỏ compliance guardrail.

Ưu tiên:

1. Xác minh labels thực sự phản ánh node/hardware/compliance.
2. Kiểm tra số node/capacity, cluster health và image platform.
3. Thêm node phù hợp hoặc chỉnh tài nguyên/replica theo phê duyệt.
4. Nếu cần degraded mode tạm thời, phải có quyết định risk owner và ghi ngoại lệ.
5. Quan sát `docker service ps --no-trunc` trước/sau để xác nhận scheduling.

## 21. Stack YAML và `docker stack deploy` cho quản trị khai báo

Một service có các yêu cầu placement rõ ràng có thể được khai báo trong một Stack file dành cho Swarm:

```yaml
services:
  api:
    image: registry.example.org/team/api@sha256:<DIGEST_DA_KIEM_CHUNG>
    networks:
      - app_net
    deploy:
      mode: replicated
      replicas: 3
      placement:
        constraints:
          - node.role == worker
          - node.labels.pool == app
        preferences:
          - spread: node.labels.zone
        max_replicas_per_node: 1
      resources:
        reservations:
          cpus: "0.25"
          memory: 128M
        limits:
          cpus: "1.00"
          memory: 512M
      update_config:
        parallelism: 1
        delay: 10s
        order: start-first
        failure_action: pause
      rollback_config:
        parallelism: 1

networks:
  app_net:
    driver: overlay
```

Đây là **ví dụ kiến trúc**, không phải Stack deploy được ngay: registry, image digest, readiness, secrets, ports, external dependencies và failure domains phải được thiết kế. Placeholder `<DIGEST_DA_KIEM_CHUNG>` không phải digest thật.

### Quy trình áp dụng đúng

```bash
# Kiểm tra model được Stack CLI đọc:
docker stack config -c stack.yml

# Thao tác triển khai — chỉ khi đã được phê duyệt:
docker stack deploy -c stack.yml product

# Kiểm tra sau khi triển khai:
docker stack services product
docker stack ps --no-trunc product
docker service inspect product_api --pretty
```

Tên service trong Stack thường có dạng `<stack>_<service>`, chẳng hạn `product_api`. Hãy dựa vào danh sách thực thay vì luôn đoán tên.

### Compose và Swarm không hoàn toàn giống nhau

- `docker compose up` quản lý project trên **một Engine endpoint**, không đồng nghĩa triển khai Swarm service.
- `docker stack deploy` triển khai **Swarm stack** từ Compose-format file với tập thuộc tính được hỗ trợ.
- `build:` không khiến `docker stack deploy` tự build image cho workers; image nên được build/push vào registry mà các nodes truy cập được.
- Không phải mọi trường trong Compose Specification đều được Swarm stack deploy hỗ trợ giống như local Compose V2; kiểm tra semantics theo phiên bản.
- `docker compose config` kiểm tra model của Compose CLI, nhưng không thay kiểm chứng scheduler behavior của `docker stack deploy`.
- Constraints nằm trong `deploy.placement`, không phải `nodeSelector`/`affinity` của Kubernetes.

**Cần bảo vệ registry credentials và provenance.** Nếu dùng `--with-registry-auth`, phải hiểu cơ chế phân phối thông tin xác thực tới Swarm agents và policy secrets của tổ chức; không dùng bừa để giải quyết lỗi pull image.

## 22. Rolling updates, rollback và ảnh hưởng placement

Khi image/constraints/resources thay đổi, Swarm service update có thể tạo tasks mới theo chính sách triển khai.

Ví dụ:

```yaml
deploy:
  replicas: 3
  update_config:
    parallelism: 1
    delay: 10s
    order: stop-first
    failure_action: pause
  rollback_config:
    parallelism: 1
    order: stop-first
```

Ý nghĩa:

- `parallelism: 1`: mỗi đợt cập nhật một task theo cơ chế service update.
- `delay: 10s`: độ trễ giữa các đợt.
- `stop-first`: dừng task cũ trước khi start task thay thế; có thể tạo cửa sổ giảm capacity.
- `start-first`: khởi task mới trước rồi dừng task cũ; có thể cần **capacity dư** và có hạn chế khi published port host mode, resources, storage locking hoặc max per node.
- `failure_action: pause`: dừng rollout khi cập nhật thất bại theo policy, **không tự chứng minh rollback đã diễn ra**.
- `rollback_config`: cấu hình cách rollback khi được kích hoạt hoặc tự động theo policy phù hợp.

### Placement gây update stall như thế nào?

Với ba replicas/max one per node và đúng ba eligible workers, chế độ `start-first` có thể không có node trống để đặt thêm task nếu mỗi node đã đủ một replica. Cần chọn update policy/tăng headroom hoặc thiết kế capacity trước. Không tự đổi sang `stop-first` trên production yêu cầu zero downtime mà không đánh giá số replicas và LB behavior.

### Rollback còn phụ thuộc dữ liệu

Rollback image/service spec không tự rollback **database schema, shared volume hoặc external state**. Stateful service cần migration/backup/restore plan riêng.

### Một update “thành công” chưa bảo đảm ứng dụng ready

Swarm quan sát task lifecycle và health states theo cấu hình; ứng dụng có thể chạy nhưng chưa xử lý request đúng. Cần readiness/smoke tests, logs, ingress health và SLO từ phía người dùng, không chỉ số `3/3`.

## 23. Khi node từ `Down` trở thành `Ready`: xác minh trước khi cho nhận task

Một node `Down` có thể do mất network, daemon dừng, host reboot hoặc token/certificate/infrastructure issue. Khi node quay trở lại:

- Kiểm tra host đã boot kernel/Engine version kỳ vọng.
- Xác minh storage mounts, volume plugins, network overlays, firewall/ports và hostname/node identity.
- Kiểm tra Docker daemon logs và containerd runtime health trên host.
- Xác nhận node labels còn đúng thực tế.
- Xác định node đang `Active`, `Pause` hay `Drain`; `Ready` không đồng nghĩa `Active`.
- Nếu có ảnh hưởng security/compliance, chưa cho node nhận workload nhạy cảm cho tới khi đã kiểm chứng.

Một trường hợp hữu ích: để node `Drain` trong lúc OS/Engine chưa đạt smoke tests, rồi đổi `Active` sau khi xác minh. Không ép active một node không khỏe chỉ để số nodes tăng.

## 24. Bảo mật điều phối: node labels không phải hệ thống chứng thực phần cứng

Node labels do operator quản lý. Chúng là thông tin scheduler dùng để ra quyết định nhưng **không tự chứng minh** một node có dữ liệu/TPM/encryption/compliance phù hợp.

### Những biện pháp bổ trợ

- Phân quyền **manager API** và thao tác `docker node update`; đây là quyền có thể điều khiển workload placement.
- Chỉ managers/CI đáng tin được thay labels và service placement.
- Thiết lập quy trình kiểm chứng asset/zone/OS/patch/hardware trước khi gắn nhãn compliance.
- Dùng image digest, registry provenance, vulnerability policy để tránh đặt image không tin cậy trên nodes nhạy cảm.
- Hạn chế host bind mounts, Docker socket, `--privileged`, host networking và volume/plugin permissions.
- Dùng encrypted overlay networks hoặc TLS/secrets theo threat model khi cần, không mặc định mọi traffic/data đều được mã hóa end-to-end.
- Giám sát node label changes và service updates; liên kết thay đổi với change ID/operator.
- Giữ secrets/configs/PKI và manager state theo backup/rotation policy.

**Constraint không phải network firewall.** `node.labels.pool==payments` chỉ hạn chế nơi task được scheduler đặt; nó không tự ngăn các containers khác truy cập mạng hoặc volume của workload payments. Cần isolation/authorization/encryption ở các lớp thích hợp.

## 25. Lab: tạo service thử và drain một worker trên Swarm sandbox

Bài lab được thiết kế để người học **chứng kiến scheduler thay task cũ bằng task mới trên worker khác** và hiểu vì sao cần capacity dự phòng. Thí nghiệm dùng một Alpine service chạy `sleep`, **không mở cổng**, không mount volumes, không có dữ liệu nghiệp vụ.

**Phạm vi bắt buộc:** một **Swarm sandbox độc lập, disposable**, có:

- Một manager `mgr-a` đang hoạt động và có quyền chạy Swarm commands.
- Hai worker `worker-a` và `worker-b`, đều `Ready` và `Active`.
- Cả hai workers truy cập được registry có image `alpine:3.23`; có quyền pull trước khi thử.
- Các workers **không chạy services, agents hoặc workloads nào khác cần giữ hoạt động**. `drain` tác động **mọi Swarm service tasks** trên node, không chỉ task có label lab.
- Không có node label `lab.pool` trên hai workers. Nếu có, **không ghi đè**; chọn key lab khác và sửa toàn bộ bài lab tương ứng.
- Chưa có Swarm service `placement009-demo` hoặc resources cùng tên ở cluster.
- Không có yêu cầu người dùng/cluster nào khác đang phụ thuộc các nodes này.

**Không chạy phần drain trên production hoặc cluster dùng chung**, kể cả khi tên service lab mới. Nếu không có sandbox đủ hai workers và quyền bảo trì, hãy thực hiện **chỉ các lệnh quan sát** trong phần 25.1 và đọc kết quả ví dụ; không tự tạo Swarm mới trên máy đang chạy Docker workloads.

### 25.1. Preflight chỉ đọc trên manager

```bash
docker context show
docker version
docker info --format 'swarm={{.Swarm.LocalNodeState}} manager={{.Swarm.ControlAvailable}}'

docker node ls
docker node ps worker-a
docker node ps worker-b

docker node inspect worker-a \
  --format 'role={{.Spec.Role}} availability={{.Spec.Availability}} state={{.Status.State}} labels={{json .Spec.Labels}}'

docker node inspect worker-b \
  --format 'role={{.Spec.Role}} availability={{.Spec.Availability}} state={{.Status.State}} labels={{json .Spec.Labels}}'

docker service ls --filter 'name=placement009-demo'
```

**Điều kiện go/no-go:** hai workers phải `Ready/Active`; role = `worker`; không có Swarm tasks khác cần bảo vệ; label `lab.pool` chưa tồn tại; service demo chưa tồn tại. Nếu điều kiện nào không đạt, **dừng trước khi ghi labels hoặc drain**.

Ghi lại node IDs, state và labels trước lab; nhờ vậy có căn cứ phục hồi đúng trạng thái ban đầu.

### 25.2. Gắn labels chỉ trong sandbox

```bash
docker node update --label-add lab.pool=placement009 worker-a
docker node update --label-add lab.pool=placement009 worker-b

docker node inspect worker-a --format '{{json .Spec.Labels}}'
docker node inspect worker-b --format '{{json .Spec.Labels}}'
```

Chúng ta chưa gắn label này cho manager, và service phía dưới còn yêu cầu `node.role==worker`. Vì vậy manager không đủ điều kiện nhận task.

**Đừng dựa vào label như bằng chứng an ninh:** đây chỉ là metadata phục vụ scheduler trong lab.

### 25.3. Tạo một replicated service với hard constraints

```bash
docker service create \
  --name placement009-demo \
  --label training.scope=placement009 \
  --replicas 1 \
  --constraint 'node.role==worker' \
  --constraint 'node.labels.lab.pool==placement009' \
  alpine:3.23 \
  sh -c 'while :; do sleep 60; done'
```

Lệnh tạo **một** replicated service mà task chỉ được chạy trên hai workers có label phù hợp. Nó không publish host ports, không mount Docker socket, không ghi database và không cần ingress.

Đọc task placement:

```bash
docker service ls
docker service inspect placement009-demo --pretty
docker service ps --no-trunc placement009-demo
```

Đợi task đạt `Running` hoặc xem trạng thái/ERROR nếu không đặt được. **Ghi node thực** từ cột `NODE`. Swarm có thể chọn worker-a **hoặc** worker-b; không đoán.

### 25.4. Chỉ định node sẽ drain từ kết quả thực

Trong Bash/WSL, thay chuỗi bên dưới bằng **node đang chạy task `placement009-demo.1`**, được xác minh qua `docker service ps`:

```bash
# Ví dụ nếu task đang ở worker-a. ĐỔI theo output thật.
DRAIN_NODE="worker-a"

docker node inspect "$DRAIN_NODE" \
  --format 'host={{.Description.Hostname}} availability={{.Spec.Availability}}'
docker node ps "$DRAIN_NODE"
```

Xác nhận một lần nữa node đang `Active` và không chứa workloads khác. Nếu có task nào không thuộc lab, **không drain**; điều kiện sandbox không còn đáp ứng.

Lệnh sau **làm thay đổi node availability và dừng Swarm tasks trên node đó**, chỉ thực hiện trong sandbox:

```bash
docker node update --availability drain "$DRAIN_NODE"
```

### 25.5. Quan sát task thay thế

```bash
docker node ls
docker service ps --no-trunc placement009-demo
docker service ls
```

Kết quả minh họa:

```text
NAME                   NODE       DESIRED STATE  CURRENT STATE
placement009-demo.1    worker-b   Running        Running ...
 \_ placement009-demo.1 worker-a   Shutdown       Shutdown ...
```

Output thực tùy Docker version và node scheduler đã chọn. Với ví dụ task ban đầu ở worker-a, worker-b là worker đủ điều kiện còn lại; task mới được tạo ở đó sau khi task cũ bị dừng.

**Điều phải chứng minh:**

1. Node bị drain có Availability = `Drain`.
2. Task cũ chuyển sang `Shutdown`/trạng thái lịch sử tương đương.
3. Service có task **mới**, được phân công sang worker còn `Active`, đạt `Running`.
4. Service reported desired vs running là `1/1` khi đã hội tụ.
5. Không có dữ liệu volume nào cần di chuyển trong lab này.

Nếu task `Pending`, đừng bỏ constraint. Xem `docker service ps --no-trunc`, labels của worker còn lại, availability, image pull, resource capacity và runtime error.

### 25.6. Đưa node về `Active` sau lab

```bash
docker node update --availability active "$DRAIN_NODE"
docker node ls
docker service ps --no-trunc placement009-demo
```

Lệnh `active` trả khả năng nhận task mới. Task đã chuyển sang worker còn lại **không nhất thiết tự quay về** node cũ, và đó không phải lỗi.

Không thử `docker service update --force` chỉ để chứng minh rebalance khi không có yêu cầu. Nó có thể trigger task replacement, gây churn dù không còn tác vụ lab nào khác.

## 26. Lab cleanup và kiểm chứng hậu điều kiện

**Chỉ xóa đúng service lab sau khi xác minh nhãn của chính service.**

```bash
docker service inspect placement009-demo \
  --format '{{index .Spec.Labels "training.scope"}}'
```

Kỳ vọng:

```text
placement009
```

Nếu giá trị không khớp, **không xóa**. Sau khi xác nhận service là của lab:

```bash
docker service rm placement009-demo
```

Kiểm tra service/tasks không còn thuộc demo trước khi dọn labels:

```bash
docker service ls --filter 'name=placement009-demo'
docker node ls
```

Lệnh `docker service rm` có thể trả về trước khi tất cả task containers được dọn ở workers; nếu cluster còn báo task demo, theo dõi cho tới khi ổn định thay vì xóa bừa bằng `docker rm` trên node.

Khi bảo đảm service đã được gỡ, node availability đã trở về **Active như lúc preflight**, và label `lab.pool` chỉ do lab tạo:

```bash
docker node update --label-rm lab.pool worker-a
docker node update --label-rm lab.pool worker-b

docker node inspect worker-a \
  --format 'availability={{.Spec.Availability}} labels={{json .Spec.Labels}}'

docker node inspect worker-b \
  --format 'availability={{.Spec.Availability}} labels={{json .Spec.Labels}}'
```

**Không gọi `docker node rm`, `docker swarm leave`, `docker system prune`, `docker volume prune` hoặc dọn image cache toàn cluster.** Lab không yêu cầu những hành động đó.

### Nếu lab bị gián đoạn giữa chừng

- Ghi lại các nodes đã bị đổi availability và nhãn đã tạo.
- Khôi phục availability chỉ với nodes **ban đầu là Active** theo preflight; không active một node bị drain sẵn vì bảo trì khác.
- Chỉ remove label khi nó thật sự do lab tạo và không còn service phụ thuộc.
- Nếu service vẫn tồn tại, xác minh `training.scope=placement009` trước khi gỡ.
- Nếu cluster có vấn đề ngoài phạm vi lab (quorum/network/daemon), **dừng thay đổi và báo người quản trị**; không tự reset Swarm.

### Điều lab này không chứng minh

Task relocation đơn giản không chứng minh:

- Stateful volume migration/replication.
- Zero downtime cho ứng dụng có request thật.
- External ingress traffic draining hoặc TLS/client connections.
- HA trước sự cố mất cả zone.
- Sẵn sàng qua manager mất quorum.
- Security patch/OS upgrade hoặc data restore.

Đây là một **bài quan sát scheduler**, không phải thử nghiệm failover production hoàn chỉnh.

## 27. Bài thực hành mở rộng: tạo `Pending` do constraint không có node

Tùy chọn này cũng chỉ dành cho **sandbox disposable** đã xác minh service name trống, không có ứng dụng phụ thuộc và có quyền quản trị.

```bash
docker service create \
  --name placement009-pending \
  --label training.scope=placement009 \
  --replicas 1 \
  --constraint 'node.labels.lab.pool==never-selected' \
  alpine:3.23 \
  sh -c 'while :; do sleep 60; done'

docker service ps --no-trunc placement009-pending
```

Nếu không có node nào mang label `lab.pool=never-selected`, task sẽ không được scheduler gán. Cột ERROR/CURRENT STATE cho biết lý do theo cách Engine báo cáo.

**Giá trị học tập:** chỉ một constraint sai đã đủ khiến service không đạt desired replicas dù Docker daemons vẫn khỏe. Không sửa bằng cách tùy tiện thay mọi node labels; xác định yêu cầu thực và sửa đúng nguồn.

Cleanup đúng nhãn:

```bash
docker service inspect placement009-pending \
  --format '{{index .Spec.Labels "training.scope"}}'

# Chỉ chạy nếu giá trị là placement009 và service thuộc lab:
docker service rm placement009-pending
```

Ví dụ này cũng cho thấy `Pending` không phải lúc nào là crash của ứng dụng: container có thể **chưa từng được tạo trên một worker**.

## 28. Chẩn đoán service không đạt số replica mong muốn

Giả sử `docker service ls` báo:

```text
NAME       MODE        REPLICAS
api        replicated  2/4
```

Điều này phản ánh có hai tasks đang running trong bốn mong muốn theo trạng thái Swarm, nhưng chưa đủ để kết luận nguyên nhân hoặc mức ảnh hưởng người dùng.

### Thứ tự kiểm tra

```bash
docker service inspect api --pretty
docker service ps --no-trunc api
docker node ls
```

Nếu tasks `Pending`:

- Constraints có khớp labels/role/platform của nodes còn `Active` không?
- Có node nào đang `Pause`/`Drain` hoặc `Down`?
- Resource reservations và max per node có vượt capacity không?
- Global service hay replicated service?
- Có đủ nodes sau maintenance/zone outage không?

Nếu tasks `Rejected`/`Failed`:

- Image pull/auth/manifest/architecture có lỗi không?
- Mount/volume plugin hoặc bind path có vấn đề không?
- Container entrypoint/permissions/LSM có chặn runtime không?
- Host publish port có conflict ở mode `host` không?
- Service secrets/configs và overlay network đã sẵn sàng chưa?
- App có crash sau start/OOM hoặc health issues không?

### Đọc log đúng tầng

```bash
docker service ps --no-trunc api
docker service logs --tail 100 api
```

`docker service logs` có phạm vi hỗ trợ theo logging driver và service/platform; nó có thể không truy xuất được đầy đủ log khi tasks chưa start, hoặc khi log driver/backend khác. Với lỗi runtime/daemon, đọc host journald/containerd logs **trên node được phân công**, không chỉ service logs.

### Cách triage có bằng chứng

```mermaid
flowchart TD
    A["Service replicas chưa đủ"] --> B["docker service ps --no-trunc"]
    B --> C{"Task đã được gán node chưa?"}
    C -->|"Chưa / Pending"| D["Constraints, node labels/role, availability"]
    D --> E["Reservations, max per node, node Ready"]
    C -->|"Đã gán nhưng failed"| F["Image/registry, runtime, mount/network"]
    F --> G["Host daemon logs + service logs"]
    E --> H["Sửa placement/capacity có kiểm soát"]
    G --> H
    H --> I["Xác minh desired/actual, health và SLO"]
```

Một câu như “thêm replica để Swarm tự sửa” có thể làm tình hình tệ hơn khi cluster đã thiếu capacity. Scheduler không thể tự tạo node vật lý mới nếu hạ tầng không có autoscaling riêng.

## 29. Các tình huống khó thường gặp khi thay labels và bảo trì

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh/hành động |
| --- | --- | --- |
| Tasks `Pending` sau khi thêm constraint | Không node nào có label/role đúng | `service inspect`, `node inspect`, xem thiếu nhãn hay topology |
| Task nằm ở manager dù tưởng chỉ chạy worker | Không có `node.role==worker` constraint, manager Active | Kiểm tra service placement thực và role |
| Tasks dồn vào một node | Không có giới hạn per-node; capacity và scheduler quyết định | Xem `max_replicas_per_node`, spread, node resources |
| Preference spread không cân bằng tuyệt đối | Soft preference, thiếu labels, node capacity khác | So zone/labels và placements thực tế |
| Sau drain không có replacement | Không đủ node eligible hoặc resource | `service ps --no-trunc`, reservations/availability |
| Node active lại nhưng service vẫn ở node khác | Swarm không tự rebalance ngay | Giữ nếu SLO đạt; thay đổi có kế hoạch nếu cần |
| Global service mất agent khi node drain | Một task/node, không có task bù trên node khác | Host monitoring và runbook cho gap |
| App có task Running nhưng trả 503 | Chưa ready, DB/auth lỗi, ingress | Readiness, external smoke test, app logs |
| Manager mất kết nối sau reboot | Quorum, Raft network/TLS, Engine startup | `node ls` từ manager reachable; control-plane health |
| Host reboot dù đã bật drain, client vẫn lỗi | LB vẫn route vào ingress node hoặc thiếu replicas | Kiểm tra external LB/ingress mode/network |
| Task chuyển node và DB rỗng | Local volume không đồng bộ | Inspect actual mounts, data recovery, storage plan |
| Bind mount lỗi trên worker mới | Source path/UID/permissions không tồn tại | Host path, mount metadata, node provisioning |
| Image chỉ có amd64, task fail trên arm64 | Manifest/platform không phù hợp | Node platform, image manifest, pin digest |
| Service update `start-first` đứng chờ | Không còn node capacity/port/mount compatible | `max_replicas_per_node`, update policy, reservations |
| Node `Ready` nhưng task không vào | Availability Pause/Drain hoặc constraints khác | `node ls` và `node inspect .Spec.Availability` |
| Nodes mang label compliance sai | Inventory không được xác minh, host đổi zone/disk | Asset management, label change review |
| Service deploy bằng Compose không thấy trong `docker service ls` | Dùng `docker compose up` thay vì Swarm service | Phân biệt Compose project và Stack/Service |
| Gỡ labels xong service scheduling lạ | Constraint phụ thuộc labels vừa xóa | Audit labels/placement, change history |
| Bảo trì manager làm cluster không cập nhật được | Mất Raft quorum | Quorum check, từng manager một theo plan |
| Ingress port trên node drain vẫn nhận traffic | Routing mesh vẫn hoạt động | Drain LB và xác minh node/ingress route |
| Worker không thể pull private image | Registry auth/token/CA chưa hợp lệ | Image digest/registry reachability, policy credentials |

## 30. Kế hoạch capacity trước khi drain: một phép đếm cần thiết

Giả sử một API có ba replicas, mỗi replica cần 0,5 CPU và 256 MiB memory reservation. Cluster có ba workers đều còn đúng 0,5 CPU và 256 MiB cho API.

```text
Trước drain:
worker-a: api.1  (0.5 CPU, 256 MiB)
worker-b: api.2  (0.5 CPU, 256 MiB)
worker-c: api.3  (0.5 CPU, 256 MiB)

Drain worker-a:
worker-b: không còn CPU/memory reservation trống
worker-c: không còn CPU/memory reservation trống
api.1 replacement: Pending
```

Ngay cả khi **không** đặt `max_replicas_per_node: 1`, reservation capacity có thể ngăn task thay thế. Khi có giới hạn max 1/node, thêm CPU/memory trên cùng worker-b không đủ để đặt task thứ hai nếu không thay đổi yêu cầu placement.

### Cách chuẩn bị capacity

- Có ít nhất một **eligible spare node** đúng labels/role/platform, hoặc một kế hoạch scale/temporarily reduce replicas được chấp thuận.
- Dự tính overhead của OS, daemon, logging, network, page cache và services khác.
- Đo actual resource pressure, không chỉ reservations khai báo.
- Kiểm tra disk image/volume availability và image pull time trên node dự phòng.
- Xem vùng lỗi: một worker dự phòng ở cùng rack/zone với node đang mất có thể chưa đáp ứng HA mục tiêu.
- Với update `start-first`, có thể cần capacity bổ sung **ngoài** mức steady-state replicas.

Đừng tăng replicas trước bảo trì nếu hạ tầng vốn không đủ capacity; nó có thể chỉ tạo thêm tasks Pending và kéo theo registry/network load.

## 31. Những sai lầm phổ biến

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Swarm placement constraint chỉ là gợi ý.” | **Sai** | Constraint là điều kiện bắt buộc |
| “Spread preference bảo đảm một replica mỗi AZ.” | **Sai** | Soft preference, không thay hard capacity/topology |
| “`node.labels.zone` và `engine.labels.zone` giống nhau.” | **Sai** | Metadata khác nguồn và lifecycle |
| “Một service ba replicas luôn nằm trên ba hosts.” | **Sai** | Scheduler có thể đặt nhiều replicas trên một node |
| “`max_replicas_per_node: 1` tự tạo node dự phòng.” | **Sai** | Nó có thể khiến task Pending khi thiếu nodes |
| “Node Ready thì chắc chắn nhận task.” | **Sai** | Availability, constraints, resources và runtime vẫn quan trọng |
| “`pause` dừng ngay mọi task đang chạy.” | **Sai** | Pause ngăn assignment mới, giữ existing tasks |
| “`drain` chỉ ảnh hưởng một service tôi đang xem.” | **Sai** | Drain áp dụng Swarm service tasks trên node |
| “`drain` tắt Docker daemon và reboot host.” | **Sai** | Thay availability, không tắt host |
| “`drain` di chuyển standalone containers/Compose local.” | **Sai** | Chỉ Swarm orchestration tasks |
| “`drain` live-migrate process/container.” | **Sai** | Task mới được tạo trên node khác |
| “Drain node nghĩa external LB không còn gửi request tới nó.” | **Sai** | Routing mesh/ingress và LB có vòng đời riêng |
| “Manager drain không còn tham gia Raft.” | **Sai** | Manager role/quorum độc lập availability |
| “Quorum mất thì mọi running container chắc chắn dừng ngay.” | **Sai** | Data plane có thể tiếp tục nhưng scheduling/control plane suy giảm |
| “Bật Active sau maintenance sẽ tự rebalance.” | **Không được bảo đảm** | Tasks ổn định có thể giữ nguyên vị trí |
| “`docker service update --force` hoàn toàn vô hại.” | **Sai** | Có thể recreate mọi task theo update policy |
| “Local named volume tự đồng bộ giữa workers.” | **Sai** | Volume local theo node/backend, cần storage strategy |
| “Bind mount source path giống nhau là dữ liệu giống nhau.” | **Sai** | Mỗi host có filesystem riêng |
| “Task Running là app healthy và dữ liệu chính xác.” | **Sai** | Cần health/readiness và business checks |
| “Placement constraint là tường lửa bảo mật mạng.” | **Sai** | Chỉ ràng buộc vị trí schedule task |
| “`docker compose up` tự deploy multi-node Swarm services.” | **Sai** | Compose local khác `docker stack deploy` |
| “Một constraint mới áp lên file YAML nghĩa runtime đã đổi.” | **Sai** | Phải deploy/update service spec và kiểm chứng |
| “Không có node phù hợp thì Swarm sẽ tự bỏ constraint.” | **Sai** | Task có thể Pending để bảo vệ ràng buộc |
| “Một manager cùng hai workers là HA control plane.” | **Sai** | Chỉ một manager, nếu mất nó thì mất quorum |
| “Có thêm manager mà không cần tính quorum khi reboot.” | **Sai** | Quorum phải được kiểm chứng trước mỗi thay đổi |
| “Service có 3/3 replicas là không thể downtime.” | **Sai** | Ingress, app readiness, DB, zone và SLO vẫn có thể lỗi |

## 32. Runbook mẫu: bảo trì một worker trong Swarm production

Runbook phải được điều chỉnh theo topology, hạ tầng, hệ điều hành, dữ liệu, bảo mật và yêu cầu HA của từng tổ chức. Mẫu dưới đây **không phải script để chạy tự động trên cluster chưa được khảo sát**.

```text
CHANGE_ID: SWARM_NODE_MAINTENANCE_<ID>

A. XÁC ĐỊNH PHẠM VI
   - Swarm cluster và manager endpoint: ...
   - Node ID/hostname/asset/failure domain: ...
   - Role, Status, Availability, Manager Reachability: ...
   - Swarm tasks (replicated/global) và standalone workloads: ...
   - Owner/approver/on-call contacts: ...

B. ĐÁNH GIÁ KHẢ NĂNG CHUYỂN TẢI
   - Nếu node offline: manager quorum còn đủ?
   - Nodes nào đủ constraints, labels, platform?
   - Spare CPU/memory reservations; max replicas per node?
   - Volume/bind mount/DB state có thể chuyển an toàn?
   - Image/registry, secrets/configs, storage/network plugin?
   - External LB, ingress/host publish mode, active connections?
   - SLO/RTO/RPO, backup/restore và rollback?

C. GO / NO-GO
   - Staging/canary kết quả: ...
   - Replica count và capacity dự phòng: ...
   - Maintenance window và truyền thông: ...
   - Tiêu chí dừng/rollback: ...
   - Người phê duyệt: ...

D. TRIỂN KHAI
   - Rút traffic upstream nếu topology yêu cầu.
   - Đổi node Availability=Drain trên đúng node ID.
   - Theo dõi service ps/replicas và app readiness.
   - Nếu replacement Pending/Failed: DỪNG và điều tra.
   - Chỉ bảo trì OS/Engine/host khi điều kiện đạt.

E. PHỤC HỒI
   - Host/Engine/manager state, storage/network kiểm chứng.
   - Node Ready, labels/platform/resources đúng.
   - Availability=Active sau khi có chấp thuận.
   - Đưa LB trở lại theo health policy.
   - Không ép rebalance nếu không cần.

F. ĐÓNG CHANGE
   - Desired/actual replicas và global agents kiểm tra.
   - Business health, error rate, p95/p99, SLO đạt.
   - Volumes/data integrity, logs, secrets và network.
   - Manager quorum, node health, task history ổn định.
   - Evidence, incident review, owner và follow-up.
```

### Các điều kiện phải dừng trước reboot

- Manager quorum suy giảm và node chuẩn bị reboot là manager quan trọng.
- Service không đạt số replica bắt buộc sau drain, trong khi không chấp nhận downtime.
- Stateful volume không có backup/replication hoặc đường restore phù hợp.
- Không đủ nodes eligible hoặc capacity thay thế.
- External LB vẫn route tới host mà không có phương án chuyển.
- Image/registry/network/secret/volume plugin của node thay thế chưa hoạt động.
- Chưa xác nhận đúng node ID/context hoặc chưa biết cách rollback.

Trong những tình huống ấy, đánh dấu **NO-GO** và chuyển tới người có thẩm quyền. Không tự xóa hard constraints để đạt số replicas bằng mọi giá.

## 33. Câu hỏi và bài tập tự kiểm tra

**Bài 1 — Vai trò.** Swarm có một manager và hai workers. Nếu manager mất kết nối hoàn toàn, control plane và các containers đang chạy có thể chịu hậu quả gì? Vì sao hai workers không tự thành managers?

**Bài 2 — Ba trạng thái.** `docker node ls` báo worker-a `Ready / Drain`. Node có thể nhận service task mới không? Những loại container nào vẫn có thể tồn tại trên host ấy?

**Bài 3 — Nguồn label.** Service constraint dùng `node.labels.disk==ssd` nhưng operator chỉ cấu hình `engine.labels.disk=ssd`. Vì sao task có thể `Pending`?

**Bài 4 — Hard và soft.** Phân biệt `node.labels.zone==az-a` với `spread=node.labels.zone`. Điều nào bảo đảm task chỉ chạy ở az-a?

**Bài 5 — Max per node.** Service có ba replicas, `max_replicas_per_node: 1` nhưng chỉ có hai workers đủ điều kiện. Có nên đặt hai replicas trên worker-a để đạt `3/3`?

**Bài 6 — Pause và drain.** Worker đang chạy hai tasks. Muốn tạm ngừng giao việc mới nhưng giữ hai tasks hiện tại thì chọn availability nào? Khi nào chọn trạng thái còn lại?

**Bài 7 — Thay node label.** Một kỹ sư gỡ `pool=app` khỏi worker đang chạy API có constraint `node.labels.pool==app`. Vì sao phải lập kế hoạch và kiểm tra task history?

**Bài 8 — Local volume.** Database dùng driver `local`, task bị tạo lại trên worker khác và database trống. Có thể kết luận Docker đã xóa dữ liệu ở worker cũ không?

**Bài 9 — Manager quorum.** Cụm ba managers hiện đã có một manager `Down`. Reboot thêm một manager có giữ đủ quorum không?

**Bài 10 — Drain và ingress.** Worker đã `Drain`, không còn task API cục bộ nhưng external LB vẫn gửi request vào IP worker đó. Điều này có thể xảy ra trong mô hình publish nào?

**Bài 11 — Host publish.** Service publish port ở `mode=host`. Vì sao khi task chuyển node, nơi lắng nghe published port cũng có thể thay đổi?

**Bài 12 — Pending.** `docker service ps --no-trunc` báo no suitable node, nhưng `docker node ls` có hai workers `Ready`. Nêu ít nhất năm lý do scheduling vẫn thất bại.

**Bài 13 — Global service.** Monitoring agent dùng global mode. Drain worker-a có tạo task bù trên worker-b để giữ tổng số tasks bằng trước không?

**Bài 14 — Active.** Sau bảo trì, operator đổi worker-a về `Active`, nhưng API vẫn chạy trên worker-b/worker-c. Có nhất thiết là lỗi không? Nếu muốn dời task lại, phải đánh giá gì?

**Bài 15 — Compose và Stack.** Nhóm dev khai báo `deploy.placement.constraints` rồi chạy `docker compose up` trên laptop. Lệnh nào mới triển khai Swarm service trên nhiều nodes?

**Bài 16 — Reservations.** Replica `Pending` sau drain dù node labels đều đúng. Phân biệt reservation và limit, và cần đọc thêm metrics/cấu hình nào?

**Bài 17 — Compliance.** Operator đề nghị gắn `compliance=pci` cho mọi node để service chạy được. Tại sao phương án này nguy hiểm?

**Bài 18 — Update order.** Service có ba replicas, đúng ba eligible nodes và `max_replicas_per_node: 1`. Cập nhật image với `start-first` có thể mắc vấn đề gì?

**Bài 19 — Lab.** Service `placement009-demo` có một replica và hai eligible workers. Sau khi drain worker đang giữ task, bằng chứng nào chứng minh task replacement thành công? Những gì vẫn chưa được chứng minh về HA?

**Bài 20 — Runbook.** Một worker Swarm chạy API stateless nhưng host cũng có container standalone `docker run` và local bind mount. Drain Swarm bỏ sót những gì?

**Bài 21 — Failure domains.** Có bốn workers ở cùng một rack, mỗi worker chỉ chứa một replica. Cấu hình này có bảo đảm chịu được mất cả rack không?

**Bài 22 — Thay đổi có kiểm soát.** Tasks đang tập trung tại node không mong muốn. Một nhóm đề nghị thay labels, constraints, preferences, resource reservations và CPU limits cùng lúc. Vì sao khó kiểm chứng?

### Đáp án định hướng

1. Một manager là single point of failure cho cluster control plane; khi mất có thể không thực hiện được orchestration, dù running containers có thể vẫn hoạt động trong một số điều kiện. Workers không tự nâng quyền thành manager.
2. `Ready` là trạng thái kết nối; `Drain` không nhận/giữ Swarm service tasks. Standalone containers hoặc local Compose workloads có thể vẫn ở host.
3. `node.labels` khác `engine.labels`. Constraint đang kiểm tra một node label chưa được gắn.
4. `node.labels.zone==az-a` là hard constraint; `spread` chỉ là preference mềm.
5. Không. Nếu chỉ có hai nodes và giới hạn một task/node, service có thể đạt `2/3`, task còn lại `Pending`.
6. Chọn `Pause` để giữ tasks nhưng ngăn tasks mới. Chọn `Drain` để chủ động dừng/chuyển Swarm tasks khỏi node.
7. Label làm thay tập eligible nodes và có thể ảnh hưởng scheduling. Cần change window, ghi trước/sau, đọc `service inspect` và `service ps`; không mặc định instant rebalance.
8. Không. Local volume trên worker cũ có thể còn nhưng worker mới tạo volume trống cùng tên. Cần inspect mounts/volume backend, data path và backup.
9. Không. Ba managers cần quorum hai; nếu chỉ còn một reachable sau reboot thì mất quorum.
10. `mode=ingress` dùng routing mesh có thể nhận ở node không có task local khi host/network còn hoạt động; phải drain external LB riêng.
11. Host mode bind published port trên node có task; khi task chuyển node, LB/discovery phải cập nhật endpoint theo kiến trúc.
12. Worker có thể Pause/Drain, không khớp constraints/labels/role/platform, không đủ reservation, đạt max per node, mất image/runtime dependencies hoặc thực tế Down.
13. Không. Global service mong muốn một task/node đủ điều kiện; nó không thêm một task thứ hai lên node còn lại để bù.
14. Không. Active chỉ mở khả năng scheduling mới; muốn tái phân bố phải đánh giá update policy, downtime, data và capacity trước khi ép task replacement.
15. `docker stack deploy -c stack.yml NAME` từ manager với image đã build/push. `docker compose up` chỉ quản lý project trên một Engine endpoint.
16. Reservation dùng cho scheduling; limit là giới hạn runtime. Xem `service ps` ERROR, resource capacity, per-node cap và actual pressure.
17. Label compliance phải dựa vào asset evidence và phê duyệt; gắn nhãn sai có thể khiến workload nhạy cảm chạy trên node không đạt chuẩn.
18. Không có node trống cho task mới trước khi stop task cũ. Cần thêm eligible spare capacity hoặc chọn `stop-first` với đánh giá gián đoạn.
19. Old task Shutdown, new task Running trên eligible worker khác, service `1/1` và node Drain. Chưa chứng minh external LB failover, data HA, multi-zone hoặc zero downtime.
20. Swarm drain không tự di dời standalone containers, local data, connections của LB hoặc reboot host; cần runbook riêng cho những thành phần đó.
21. Không. Sự cố mất rack có thể mất cả bốn workers. Cần failure domains thật, zone labels chính xác, capacity và data/ingress HA.
22. Đổi nhiều biến gây task churn và làm khó biết biện pháp nào hiệu quả. Thu baseline, xác định nguyên nhân, giới hạn thay đổi, canary và xác minh/rollback theo SLO.

## Tài liệu tham khảo

- [Docker Docs – Swarm mode overview](https://docs.docker.com/engine/swarm/): kiến trúc manager/worker, service/task và orchestration.
- [Docker Docs – Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): inspect nodes, labels và node availability.
- [Docker Docs – Drain a node on the swarm](https://docs.docker.com/engine/swarm/swarm-tutorial/drain-node/): drain, thay tasks và active lại.
- [Docker Docs – Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): replicated/global, constraints, preferences, update policies.
- [Docker Docs – Raft consensus in Swarm](https://docs.docker.com/engine/swarm/raft/): manager quorum và fault tolerance.
- [Docker Docs – Swarm administration guide](https://docs.docker.com/engine/swarm/admin_guide/): quản trị và khôi phục managers.
- [Docker CLI – docker node update](https://docs.docker.com/reference/cli/docker/node/update/): `--availability` và quản lý labels.
- [Docker CLI – docker node inspect](https://docs.docker.com/reference/cli/docker/node/inspect/): metadata, labels và availability.
- [Docker CLI – docker service create](https://docs.docker.com/reference/cli/docker/service/create/): constraints và preferences.
- [Docker CLI – docker service update](https://docs.docker.com/reference/cli/docker/service/update/): thay đổi service spec.
- [Docker CLI – docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): service task history/placement.
- [Docker Docs – Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): stack khác local Compose.
- [Docker Compose – Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): placement và update policies.
- [Docker Docs – Swarm ingress routing mesh](https://docs.docker.com/engine/swarm/ingress/): ingress/host-publish và external load balancing.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): volume lifecycle và storage drivers.
- [Docker Docs – Overlay networks](https://docs.docker.com/engine/network/drivers/overlay/): liên kết các nodes và services.

## Kết luận

**Đặt ràng buộc vị trí chạy trong Docker Swarm là bài toán chính sách và năng lực hạ tầng, không chỉ là chọn node bằng tên.** Placement constraints giới hạn bắt buộc tập nodes hợp lệ; placement preferences chỉ cố gắng phân bố; resource reservations, node availability và `max_replicas_per_node` tiếp tục quyết định liệu replicas có được xếp lịch hay không. Khi cluster thiếu node phù hợp, task `Pending` có thể là kết quả **an toàn hơn** so với tự động bỏ qua constraint.

Khi bảo trì, cần phân biệt `Active`, `Pause` và `Drain`. `Drain` dừng và thay thế **Swarm service tasks**, nhưng không live-migrate process, không chuyển local volume, không xử lý standalone containers, không rút host khỏi external LB và không thay manager quorum. Node quay lại `Active` cũng không đồng nghĩa service tự rebalance. Với manager, kiểm tra quorum **trước reboot**; với stateful service, kiểm tra backup/replication/storage placement **trước chuyển task**.

Một runbook tốt luôn bắt đầu bằng inventory và quyết định go/no-go, tính capacity của các **eligible spare nodes**, bảo vệ dữ liệu, giữ đường rollback, drain traffic đúng lớp, quan sát scheduler cùng sức khỏe ứng dụng rồi mới bảo trì host. Đo kết quả bằng task placement, replica count, readiness, error/latency và tính nhất quán dữ liệu giúp vận hành Swarm dự đoán được, hạn chế rủi ro do label sai hoặc drain thiếu kế hoạch và giữ chất lượng dịch vụ qua các lần thay đổi node.
